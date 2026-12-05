"""Release-readiness regressions for the ``#@pyrolyze`` import hook (lane L10).

Most checks import marked modules in a fresh interpreter with bytecode writing
on, so they exercise the hook's real cold and warm paths. ``PYTHONDONTWRITEBYTECODE``
is removed from the child's environment and ``PYTHONPYCACHEPREFIX`` points at a
per-session scratch directory, so no bytecode lands in the repository.
"""

from __future__ import annotations

import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from pyrolyze.compiler.facade import load_transformed_namespace

SRC_DIR = Path(__file__).resolve().parents[1] / "src"


@pytest.fixture(scope="session")
def pycache_prefix(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("pycache_prefix")


@pytest.fixture
def run_probe(tmp_path: Path, pycache_prefix: Path):
    """Run ``code`` in a child interpreter with ``tmp_path / "mods"`` importable."""

    mods = tmp_path / "mods"
    mods.mkdir(exist_ok=True)

    def run(code: str, *, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        env = dict(os.environ)
        env.pop("PYTHONDONTWRITEBYTECODE", None)
        env["PYTHONPYCACHEPREFIX"] = str(pycache_prefix)
        env["PYTHONPATH"] = os.pathsep.join([str(mods), str(SRC_DIR)])
        env["PYTHONUTF8"] = "1"
        if extra_env:
            env.update(extra_env)
        return subprocess.run(
            [sys.executable, "-c", textwrap.dedent(code)],
            capture_output=True,
            text=True,
            check=False,
            env=env,
            cwd=str(tmp_path),
        )

    run.mods = mods  # type: ignore[attr-defined]
    return run


def _write(path: Path, text: str) -> Path:
    path.write_text(textwrap.dedent(text).lstrip("\n"), encoding="utf-8")
    return path


def _assert_ok(proc: subprocess.CompletedProcess[str]) -> str:
    assert proc.returncode == 0, (proc.stdout + proc.stderr)[-4000:]
    return proc.stdout


# --- CMP-11: marked modules must not inherit ``from __future__ import annotations``


_ANNOTATED_MODULE = """
#@pyrolyze
import dataclasses


def helper(x: int) -> str:
    return str(x)


@dataclasses.dataclass
class Record:
    value: int
"""


def test_cmp11_hooked_module_keeps_runtime_annotations(run_probe) -> None:
    _write(run_probe.mods / "cmp11_annotated.py", _ANNOTATED_MODULE)
    probe = """
        import dataclasses
        import pyrolyze
        import cmp11_annotated as mod
        assert mod.helper.__annotations__ == {"x": int, "return": str}, mod.helper.__annotations__
        assert dataclasses.fields(mod.Record)[0].type is int, dataclasses.fields(mod.Record)[0].type
        print("ok")
    """
    # Twice: the cold compile and the warm load from bytecode.
    assert _assert_ok(run_probe(probe)).strip() == "ok"
    assert _assert_ok(run_probe(probe)).strip() == "ok"


def test_cmp11_kernel_emit_keeps_runtime_annotations(tmp_path: Path) -> None:
    source = textwrap.dedent(_ANNOTATED_MODULE).lstrip("\n")
    namespace = load_transformed_namespace(
        source,
        module_name="cmp11_namespace",
        filename=str(tmp_path / "cmp11_namespace.py"),
    )
    assert namespace["helper"].__annotations__ == {"x": int, "return": str}  # type: ignore[attr-defined]
