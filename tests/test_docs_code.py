"""Check that the code in the user documentation works as written.

The site pages under ``docs/`` show their code inline. These tests read the
``python`` blocks from those pages and:

- parse every block, and compile every complete ``#@pyrolyze`` module;
- run every complete app (a ``#@pyrolyze`` block with a ``main()``) headless,
  once in each runtime mode;
- write out the files of the Testing guide's example project and run its tests;
- check the runtime-mode recipes in ``examples/docs/runtime_mode/``, which the
  Runtime Modes page includes.

The runtime mode is fixed per process, so everything that renders runs in a
child process.
"""

from __future__ import annotations

import ast
import os
import re
import subprocess
import sys
import textwrap
from dataclasses import dataclass
from pathlib import Path

import pytest

pytest.importorskip("grip_pyrolyze")
pytest.importorskip("pyrolyze_qt6")

from pyrolyze.compiler import PyRolyzeCompileError, compile_source  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
DOCS = REPO / "docs"
MODES = ("transactional", "direct")

# The pages a user reads. Internals (design/, contributor/) and generated
# reference pages are not checked here.
_PAGE_GLOBS = ("index.md", "getting-started/*.md", "guide/*.md", "concepts/*.md", "user/*.md")

# Blocks that show something deliberately wrong: (page, error code expected).
EXPECTED_COMPILE_ERRORS = {
    ("guide/troubleshooting.md", "PYR-E-IMPORT-PRELUDE"),
}

# Blocks that are not Python source, such as a call signature: (page, first line prefix).
NOT_SOURCE = {
    ("user/Native_UI_And_UIElement.md", "UIElement(kind: str"),
}

_FENCE = re.compile(r"^(?P<indent> *)```python[^\n]*\n(?P<body>.*?)^(?P=indent)```", re.M | re.S)


@dataclass(frozen=True)
class Block:
    page: str
    line: int
    source: str
    # The file the page tells the reader to save this block as, if any.
    module: str | None = None

    @property
    def first_line(self) -> str:
        return self.source.strip().splitlines()[0] if self.source.strip() else ""

    @property
    def is_module(self) -> bool:
        return self.source.lstrip().startswith("#@pyrolyze")

    @property
    def is_app(self) -> bool:
        return self.is_module and re.search(r"^def main\(", self.source, re.M) is not None

    @property
    def id(self) -> str:
        return f"{self.page}:{self.line}"


def _pages() -> list[Path]:
    pages: list[Path] = []
    for pattern in _PAGE_GLOBS:
        pages.extend(sorted(DOCS.glob(pattern)))
    return pages


# "Save it as `name.py`" just after a block, or "... `name.py`:" just before it.
_SAVED_AFTER = re.compile(r"\A\s*(?:\S.*?\s)?[Ss]ave (?:it|this) as `(\w+)\.py`")
_NAMED_BEFORE = re.compile(r"`(\w+)\.py`[^`\n]*:\s*\Z")


def _module_name(text: str, start: int, end: int) -> str | None:
    following = text[end:].lstrip("\n").split("\n\n", 1)[0]
    match = _SAVED_AFTER.match(following)
    if match is not None:
        return match.group(1)
    preceding = text[:start].rstrip().rsplit("\n\n", 1)[-1]
    match = _NAMED_BEFORE.search(preceding)
    return match.group(1) if match is not None else None


def _blocks() -> list[Block]:
    blocks: list[Block] = []
    for path in _pages():
        text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
        for match in _FENCE.finditer(text):
            source = textwrap.dedent(match.group("body"))
            if "--8<--" in source:
                continue  # included from a file; that file is tested directly
            line = text.count("\n", 0, match.start()) + 1
            module = _module_name(text, match.start(), match.end())
            blocks.append(Block(path.relative_to(DOCS).as_posix(), line, source, module))
    return blocks


BLOCKS = _blocks()
APPS = [block for block in BLOCKS if block.is_app]


def test_blocks_were_found() -> None:
    assert len(BLOCKS) > 100
    assert len(APPS) > 20


@pytest.mark.parametrize("block", BLOCKS, ids=lambda b: b.id)
def test_block_parses(block: Block) -> None:
    if any(block.page == page and block.first_line.startswith(prefix) for page, prefix in NOT_SOURCE):
        pytest.skip("not Python source")
    ast.parse(block.source, filename=block.id)


def test_pyrolyze_modules_compile() -> None:
    """Every complete ``#@pyrolyze`` block compiles, except the deliberate errors."""
    failures: list[str] = []
    seen_expected: set[tuple[str, str]] = set()
    for block in BLOCKS:
        if not block.is_module:
            continue
        try:
            compile_source(block.source, module_name="doc_block", filename=block.id)
        except PyRolyzeCompileError as error:
            codes = {code for page, code in EXPECTED_COMPILE_ERRORS if page == block.page and code in str(error)}
            if codes:
                seen_expected.update((block.page, code) for code in codes)
            else:
                failures.append(f"{block.id}: {error}")
    assert not failures, "\n".join(failures)
    assert seen_expected == EXPECTED_COMPILE_ERRORS, "a deliberate error example no longer fails as described"


def _child_env(mode: str | None) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items() if key != "PYROLYZE_RUNTIME_MODE"}
    env["QT_QPA_PLATFORM"] = "offscreen"
    if mode is not None:
        env["PYROLYZE_RUNTIME_MODE"] = mode
    return env


def _tk_available() -> bool:
    probe = subprocess.run(
        [sys.executable, "-c", "import tkinter; tkinter.Tk().destroy()"],
        capture_output=True,
        timeout=60,
    )
    return probe.returncode == 0


# Runs one docs app: the event loop is replaced by a short pump, so main()
# mounts the app, shows it, processes events for a moment and returns.
_APP_RUNNER = textwrap.dedent(
    """
    import sys, time
    import pyrolyze

    def _pump(step):
        deadline = time.monotonic() + 0.3
        while time.monotonic() < deadline:
            step()
            time.sleep(0.01)

    if sys.argv[1] == "qt":
        from pyrolyze_qt6.native_host import NativePySide6Host

        def _exec(self):
            self.show()
            _pump(self.app.processEvents)
            return 0

        NativePySide6Host.exec = _exec
    else:
        from pyrolyze_tk.native_host import NativeTkinterHost

        def _run(self):
            self.show()
            _pump(self.root.update)
            return 0

        NativeTkinterHost.run = _run

    import importlib

    app = importlib.import_module(sys.argv[2])
    sys.argv = sys.argv[:1]
    result = app.main()
    assert result in (0, None), f"main() returned {result!r}"
    print("mode", type(pyrolyze.active_runtime_mode()).__name__)
    """
)


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("block", APPS, ids=lambda b: b.id)
def test_app_runs(block: Block, mode: str, tmp_path: Path) -> None:
    backend = "tk" if "pyrolyze_tk" in block.source else "qt"
    if backend == "tk" and not _tk_available():
        pytest.skip("Tk needs a display")
    # Write the page's other named files too: an app may import a model the
    # page defined earlier, as a reader following the page would have saved it.
    for other in BLOCKS:
        if other.page == block.page and other.module is not None and other is not block:
            (tmp_path / f"{other.module}.py").write_text(other.source, encoding="utf-8")
    module = block.module or "doc_app"
    (tmp_path / f"{module}.py").write_text(block.source, encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-c", _APP_RUNNER, backend, module],
        cwd=tmp_path,
        env=_child_env(mode),
        capture_output=True,
        text=True,
        timeout=120,
    )
    output = f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    assert result.returncode == 0, output
    assert "Traceback" not in result.stderr, output
    expected = "DirectRuntimeMode" if mode == "direct" else "TransactionalRuntimeMode"
    assert f"mode {expected}" in result.stdout, output


def _testing_guide_project(directory: Path) -> list[str]:
    """Write out the Testing guide's files, as a reader following it would.

    A block that starts with a ``# name.py`` comment starts that file. A block
    without one continues the last test file, except pytest hooks, which the
    guide adds to ``conftest.py``.
    """
    files: dict[str, str] = {}
    last_test_file: str | None = None
    for block in BLOCKS:
        if block.page != "guide/testing.md":
            continue
        lines = block.source.splitlines()
        header_index = 1 if lines and lines[0].startswith("#@pyrolyze") else 0
        header = re.fullmatch(r"# (\w+\.py)", lines[header_index]) if len(lines) > header_index else None
        if header is not None:
            name = header.group(1)
            files[name] = block.source
            if name.startswith("test_"):
                last_test_file = name
        elif re.match(r"def pytest_\w+\(", block.first_line):
            files["conftest.py"] += "\n\n" + block.source
        else:
            assert last_test_file is not None, f"{block.id} has no file to continue"
            files[last_test_file] += "\n\n" + block.source
    for name, source in files.items():
        (directory / name).write_text(source, encoding="utf-8")
    return sorted(files)


@pytest.mark.parametrize("mode", MODES)
def test_testing_guide_project_passes(mode: str, tmp_path: Path) -> None:
    names = _testing_guide_project(tmp_path)
    assert {"conftest.py", "counter_model.py", "counter_view.py", "test_counter_view.py"} <= set(names)
    if not _tk_available():
        (tmp_path / "test_tk_counter_view.py").unlink(missing_ok=True)
    env = _child_env(mode)
    env.pop("QT_QPA_PLATFORM")  # the guide's conftest.py sets it
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "--rootdir", str(tmp_path)],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    expected = "DirectRuntimeMode" if mode == "direct" else "TransactionalRuntimeMode"
    assert f"pyrolyze runtime mode: {expected}" in result.stdout


_RECIPES = REPO / "examples" / "docs" / "runtime_mode"


def _run_recipe(script: str, mode: str | None) -> str:
    result = subprocess.run(
        [sys.executable, "-c", "from mode_patterns import *\n" + textwrap.dedent(script)],
        cwd=_RECIPES,
        env=_child_env(mode),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    return result.stdout


@pytest.mark.parametrize(
    ("recipe", "env_mode", "expected"),
    [
        ("always_direct()", None, "DirectRuntimeMode"),
        ("always_direct()", "transactional", "DirectRuntimeMode"),
        ("always_transactional()", "direct", "TransactionalRuntimeMode"),
        ("default_direct()", None, "DirectRuntimeMode"),
        ("default_direct()", "transactional", "TransactionalRuntimeMode"),
        ("default_transactional()", None, "TransactionalRuntimeMode"),
        ("default_transactional()", "direct", "DirectRuntimeMode"),
        ("from_command_line(['--runtime', 'direct'])", "transactional", "DirectRuntimeMode"),
        ("from_command_line(['--runtime', 'transactional'])", None, "TransactionalRuntimeMode"),
        ("from_command_line([])", "direct", "DirectRuntimeMode"),
        ("from_command_line([])", None, "TransactionalRuntimeMode"),
        ("None", "", "TransactionalRuntimeMode"),
    ],
)
def test_runtime_mode_recipe(recipe: str, env_mode: str | None, expected: str) -> None:
    out = _run_recipe(f"{recipe}\nprint('mode', runtime_mode_name())", env_mode)
    assert f"mode {expected}" in out


def test_runtime_mode_change_after_first_read_is_refused() -> None:
    _run_recipe(
        """
        assert runtime_mode_name() == "TransactionalRuntimeMode"
        always_transactional()  # same mode: allowed, does nothing
        try:
            always_direct()
        except RuntimeError:
            pass
        else:
            raise AssertionError("switching mode after it was read should raise")
        """,
        None,
    )
