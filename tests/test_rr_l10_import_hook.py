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
from types import ModuleType, SimpleNamespace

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
        inherited = [entry for entry in env.get("PYTHONPATH", "").split(os.pathsep) if entry]
        env["PYTHONPATH"] = os.pathsep.join([str(mods), str(SRC_DIR), *inherited])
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


# --- CMP-4: the hook compiles the lowered AST, so code keeps authored line numbers


_LINES_MODULE = """
#@pyrolyze
# A comment block and blank lines the unparsed text would drop.

from pyrolyze.api import pyrolyze

# More comments.


@pyrolyze
def panel(label: str) -> None:
    # comment inside the component
    text = "component-line-12"
    del text


def plain():
    # comment inside a plain function

    return "plain-line-19"
"""

_LINES_PROBE = """
    import dis
    import types
    import pyrolyze
    import cmp4_lines as mod

    found = {}

    def walk(code):
        for instruction in dis.get_instructions(code):
            if isinstance(instruction.argval, str) and instruction.argval.endswith(tuple(
                f"-line-{n}" for n in range(1, 40)
            )):
                found[instruction.argval] = instruction.positions.lineno
        for const in code.co_consts:
            if isinstance(const, types.CodeType):
                walk(const)

    walk(mod.__spec__.loader.get_code(mod.__name__))
    print(sorted(found.items()))
"""


def test_cmp4_hooked_module_keeps_authored_line_numbers(run_probe) -> None:
    _write(run_probe.mods / "cmp4_lines.py", _LINES_MODULE)
    expected = "[('component-line-12', 12), ('plain-line-19', 19)]"
    assert _assert_ok(run_probe(_LINES_PROBE)).strip() == expected
    # The warm load from bytecode keeps them too.
    assert _assert_ok(run_probe(_LINES_PROBE)).strip() == expected


def test_cmp4_traceback_points_at_authored_line(run_probe) -> None:
    _write(
        run_probe.mods / "cmp4_raise.py",
        """
        #@pyrolyze
        # comment


        def boom():
            # comment

            raise ValueError("boom")
        """,
    )
    probe = """
        import traceback
        import pyrolyze
        import cmp4_raise
        try:
            cmp4_raise.boom()
        except ValueError as exc:
            print(traceback.extract_tb(exc.__traceback__)[-1].lineno)
    """
    assert _assert_ok(run_probe(probe)).strip() == "8"


# --- CMP-12: cache writes are atomic and a damaged cache never breaks an import


class _SourceDelegate:
    def __init__(self, path: Path) -> None:
        self._path = path

    def get_source(self, fullname: str) -> str:
        del fullname
        return self._path.read_text(encoding="utf-8")


def _load_with_hook(path: Path, compiler_fn) -> ModuleType:
    from pyrolyze import import_hook
    from pyrolyze.importer import BytecodeCache

    loader = import_hook._PyRolyzeLoader(
        fullname=path.stem,
        path=str(path),
        delegate=_SourceDelegate(path),  # type: ignore[arg-type]
        compiler_fn=compiler_fn,
        cache=BytecodeCache(),
    )
    module = ModuleType(path.stem)
    module.__file__ = str(path)
    loader.exec_module(module)
    return module


def _text_compiler(calls: list[str]):
    def compiler(src: str, *, module_name: str, filename: str) -> SimpleNamespace:
        del filename
        calls.append(module_name)
        return SimpleNamespace(transformed_source=src.replace("VALUE = 1", "VALUE = 42"))

    return compiler


def _hook_bytecode_files(path: Path) -> list[Path]:
    return sorted((path.parent / "__pycache__").glob(f"{path.stem}.*.pyc"))


def test_cmp12_truncated_bytecode_body_is_recompiled(monkeypatch, tmp_path: Path) -> None:
    from pyrolyze import import_hook

    monkeypatch.setattr(import_hook.kernel_loader, "active_transformer_fingerprint", lambda: "stable")
    monkeypatch.setattr(sys, "dont_write_bytecode", False)
    path = tmp_path / "cmp12_truncated.py"
    path.write_text("#@pyrolyze\nVALUE = 1\nOTHER = 'x' * 3\n", encoding="utf-8")
    calls: list[str] = []

    assert _load_with_hook(path, _text_compiler(calls)).VALUE == 42
    (pyc,) = _hook_bytecode_files(path)
    data = pyc.read_bytes()
    # A racing reader or a killed writer: the header is intact, the body is short.
    pyc.write_bytes(data[: len(data) - 8])

    assert _load_with_hook(path, _text_compiler(calls)).VALUE == 42
    assert calls == ["cmp12_truncated", "cmp12_truncated"]
    # The damaged file was replaced, so the next import is warm again.
    assert _load_with_hook(path, _text_compiler(calls)).VALUE == 42
    assert len(calls) == 2


def test_cmp12_bytecode_is_written_through_a_temporary_file(monkeypatch, tmp_path: Path) -> None:
    from pyrolyze import import_hook

    monkeypatch.setattr(import_hook.kernel_loader, "active_transformer_fingerprint", lambda: "stable")
    monkeypatch.setattr(sys, "dont_write_bytecode", False)
    replaced: list[tuple[str, str]] = []
    real_replace = os.replace

    def spy_replace(src, dst) -> None:
        replaced.append((os.fspath(src), os.fspath(dst)))
        real_replace(src, dst)

    monkeypatch.setattr(os, "replace", spy_replace)
    path = tmp_path / "cmp12_atomic.py"
    path.write_text("#@pyrolyze\nVALUE = 1\n", encoding="utf-8")

    _load_with_hook(path, _text_compiler([]))

    (pyc,) = _hook_bytecode_files(path)
    assert [Path(dst) for _, dst in replaced] == [pyc]
    assert list(pyc.parent.glob("*.tmp")) == []


def test_cmp12_persistent_cache_put_is_atomic_and_tolerates_os_errors(tmp_path: Path) -> None:
    from pyrolyze.importer import PersistentArtifactCache

    cache = PersistentArtifactCache(cache_dir=tmp_path / "cache")
    cache.put(module_name="m", cache_key="k", payload={"a": 1})
    assert cache.get(module_name="m", cache_key="k") == {"a": 1}
    assert [p.suffix for p in (tmp_path / "cache").iterdir()] == [".pyrolyze-cache"]

    # The directory disappears (cleanup job, read-only volume): no exception.
    for entry in (tmp_path / "cache").iterdir():
        entry.unlink()
    (tmp_path / "cache").rmdir()
    (tmp_path / "cache").write_text("now a file", encoding="utf-8")
    cache.put(module_name="m", cache_key="k", payload={"a": 2})
    assert cache.get(module_name="m", cache_key="k") is None


def test_cmp12_unwritable_cache_dir_does_not_break_import_pyrolyze(run_probe, tmp_path: Path) -> None:
    blocker = tmp_path / "blocker"
    blocker.write_text("a file where the cache directory should go", encoding="utf-8")
    _write(run_probe.mods / "cmp12_cached.py", "#@pyrolyze\nVALUE = 7\n")
    probe = """
        import pyrolyze
        import cmp12_cached
        print(cmp12_cached.VALUE)
    """
    proc = run_probe(
        probe,
        extra_env={
            "PYROLYZE_ENABLE_CACHE": "1",
            "PYROLYZE_CACHE_DIR": str(blocker / "cache"),
        },
    )
    assert _assert_ok(proc).strip() == "7"


# --- CMP-7: bytecode the hook did not write never replaces the transform


_COMPONENT_MODULE = """
#@pyrolyze
from pyrolyze.api import pyrolyze


@pyrolyze
def panel() -> None:
    pass
"""

_COMPONENT_PROBE = """
    import pyrolyze
    import {name} as mod
    assert hasattr(mod.panel, "_pyrolyze_meta"), "untransformed module ran"
    print("ok")
"""


@pytest.mark.parametrize("mode", ["UNCHECKED_HASH", "CHECKED_HASH", "TIMESTAMP"])
def test_cmp7_plain_pyc_is_not_used_for_a_marked_module(run_probe, mode: str) -> None:
    name = f"cmp7_{mode.lower()}"
    module = _write(run_probe.mods / f"{name}.py", _COMPONENT_MODULE)
    # What ``compileall`` (or a reproducible build under SOURCE_DATE_EPOCH) leaves.
    compile_probe = f"""
        import py_compile
        py_compile.compile(
            {str(module)!r},
            doraise=True,
            invalidation_mode=py_compile.PycInvalidationMode.{mode},
        )
    """
    _assert_ok(run_probe(compile_probe))
    assert _assert_ok(run_probe(_COMPONENT_PROBE.format(name=name))).strip() == "ok"


def test_cmp7_marked_module_imports_from_a_zip(run_probe, tmp_path: Path) -> None:
    import zipfile

    archive = tmp_path / "bundle.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("cmp7_zipped.py", textwrap.dedent(_COMPONENT_MODULE).lstrip("\n"))
    probe = f"import sys\nsys.path.insert(0, {str(archive)!r})\n" + textwrap.dedent(
        _COMPONENT_PROBE.format(name="cmp7_zipped")
    )
    assert _assert_ok(run_probe(probe)).strip() == "ok"


# --- CMP-5: cached bytecode follows the dependencies the lowering looked at


_SCREEN_MODULE = """
#@pyrolyze
from pyrolyze.api import pyrolyze
from cmp5_badge import badge


@pyrolyze
def screen() -> None:
    badge("hi")
"""

_PLAIN_BADGE = """
def badge(text: str) -> None:
    print(text)
"""

_COMPONENT_BADGE = """
#@pyrolyze
from pyrolyze.api import pyrolyze


@pyrolyze
def badge(text: str) -> None:
    pass
"""

# The names the lowered module refers to: a call to a component lowers
# differently from a call to a plain function.
_SHAPE_PROBE = """
    import types
    import pyrolyze
    import cmp5_screen as mod

    names = set()

    def walk(code):
        names.update(code.co_names)
        for const in code.co_consts:
            if isinstance(const, types.CodeType):
                walk(const)

    walk(mod.__spec__.loader.get_code(mod.__name__))
    print(sorted(names))
"""


def test_cmp5_dependency_change_recompiles_dependent_module(run_probe) -> None:
    screen = _write(run_probe.mods / "cmp5_screen.py", _SCREEN_MODULE)
    badge = _write(run_probe.mods / "cmp5_badge.py", _PLAIN_BADGE)
    plain_shape = _assert_ok(run_probe(_SHAPE_PROBE))

    # The dependency turns into a component; the dependent source is untouched.
    _write(badge, _COMPONENT_BADGE)
    warm_shape = _assert_ok(run_probe(_SHAPE_PROBE))

    probe_env_pyc = run_probe(
        "from pyrolyze.import_hook import hook_bytecode_path\n"
        f"print(hook_bytecode_path({str(screen)!r}))\n"
    )
    Path(_assert_ok(probe_env_pyc).strip()).unlink()
    cold_shape = _assert_ok(run_probe(_SHAPE_PROBE))

    assert cold_shape != plain_shape
    assert warm_shape == cold_shape


def test_cmp5_transformer_fingerprint_covers_hook_and_package_version(monkeypatch) -> None:
    from pyrolyze.compiler import kernel_loader

    compiler_dir = kernel_loader._compiler_dir()
    kernel_dir = kernel_loader._kernel_dir_for_version((3, 14), compiler_dir=compiler_dir)
    files = set(kernel_loader._fingerprint_files(compiler_dir=compiler_dir, kernel_dir=kernel_dir))
    package_dir = compiler_dir.parent
    assert {package_dir / "import_hook.py", package_dir / "importer.py"} <= files

    kernel_loader.invalidate_transformer_fingerprint_cache()
    monkeypatch.setattr(kernel_loader, "_package_version", lambda: "1.0")
    first = kernel_loader.active_transformer_fingerprint()
    kernel_loader.invalidate_transformer_fingerprint_cache()
    monkeypatch.setattr(kernel_loader, "_package_version", lambda: "2.0")
    second = kernel_loader.active_transformer_fingerprint()
    kernel_loader.invalidate_transformer_fingerprint_cache()
    assert first != second


# --- CMP-13: an installed pyrolyze stays out of the way of unrelated code


def test_cmp13_unmarked_non_utf8_module_keeps_its_syntax_error(run_probe) -> None:
    (run_probe.mods / "cmp13_latin1.py").write_bytes(b"VALUE = '\xe9'\n")
    probe = """
        {setup}
        try:
            import cmp13_latin1
        except BaseException as exc:
            print(type(exc).__name__, exc)
    """
    without_hook = _assert_ok(run_probe(probe.format(setup="pass")))
    with_hook = _assert_ok(run_probe(probe.format(setup="import pyrolyze")))
    assert without_hook.startswith("SyntaxError")
    assert with_hook == without_hook


def test_cmp13_finder_reads_only_the_head_of_unmarked_modules(monkeypatch, tmp_path: Path) -> None:
    import importlib.machinery

    from pyrolyze.import_hook import PyRolyzeFinder

    (tmp_path / "cmp13_plain.py").write_text("VALUE = 1\n" * 1000, encoding="utf-8")
    (tmp_path / "cmp13_marked.py").write_text("#@pyrolyze\nVALUE = 1\n", encoding="utf-8")

    def no_get_source(self, fullname: str) -> str:
        raise AssertionError(f"the finder read and decoded all of {fullname}")

    monkeypatch.setattr(importlib.machinery.SourceFileLoader, "get_source", no_get_source)
    finder = PyRolyzeFinder()
    assert finder.find_spec("cmp13_plain", [str(tmp_path)]) is None
    assert finder.find_spec("cmp13_marked", [str(tmp_path)]) is not None


def test_cmp13_install_import_hook_honours_its_arguments() -> None:
    from pyrolyze import import_hook
    from pyrolyze.importer import BytecodeCache

    def custom_compiler(source: str, *, module_name: str) -> SimpleNamespace:
        return SimpleNamespace(transformed_source=source)

    cache = BytecodeCache()
    try:
        finder = import_hook.install_import_hook(compiler_fn=custom_compiler, cache=cache)
        assert finder is not None
        assert finder._compiler_fn is custom_compiler
        assert finder._cache is cache
        assert sys.meta_path[0] is finder
        assert sum(isinstance(f, import_hook.PyRolyzeFinder) for f in sys.meta_path) == 1
    finally:
        import_hook.uninstall_import_hook()
        import_hook.install_startup_import_hook()
    assert import_hook.install_import_hook()._compiler_fn is import_hook.compile_source_with_env  # type: ignore[union-attr]


def test_cmp13_install_import_hook_installs_without_an_environment_flag(monkeypatch) -> None:
    from pyrolyze import import_hook

    monkeypatch.delenv("PYROLYZE_ENABLE_IMPORT_HOOK", raising=False)
    try:
        import_hook.uninstall_import_hook()
        assert isinstance(import_hook.install_import_hook(), import_hook.PyRolyzeFinder)
    finally:
        import_hook.install_startup_import_hook()


def _site_addpackage_probe(site_dir: Path) -> str:
    return f"""
        import site, sys
        site.addpackage({str(site_dir)!r}, "pyrolyze_import_hook.pth", set())
        print(any(type(f).__name__ == "PyRolyzeFinder" for f in sys.meta_path))
    """


def test_cmp13_pth_line_is_silent_when_pyrolyze_is_gone(tmp_path: Path) -> None:
    from pyrolyze.pyrolyze_tools.import_hook_pth import PTH_FILENAME, PTH_LINE

    (tmp_path / PTH_FILENAME).write_text(PTH_LINE, encoding="utf-8")
    env = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"}
    # -I -S: neither the repository nor site-packages is importable.
    proc = subprocess.run(
        [sys.executable, "-I", "-S", "-c", textwrap.dedent(_site_addpackage_probe(tmp_path))],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stderr == ""
    assert proc.stdout.strip() == "False"


def test_cmp13_pth_line_installs_the_hook(run_probe, tmp_path: Path) -> None:
    from pyrolyze.pyrolyze_tools.import_hook_pth import PTH_FILENAME, PTH_LINE

    (tmp_path / PTH_FILENAME).write_text(PTH_LINE, encoding="utf-8")
    proc = run_probe(_site_addpackage_probe(tmp_path))
    assert _assert_ok(proc).strip() == "True"
    assert proc.stderr == ""


def test_cmp13_pth_install_and_remove(monkeypatch, tmp_path: Path, capsys) -> None:
    from pyrolyze.pyrolyze_tools import import_hook_pth

    monkeypatch.setattr(import_hook_pth, "_purelib", lambda: tmp_path / "purelib")
    monkeypatch.setattr(import_hook_pth, "_require_venv", lambda: None)
    target = tmp_path / "purelib" / import_hook_pth.PTH_FILENAME

    assert import_hook_pth.main(["install"]) == 0
    assert target.read_text(encoding="utf-8") == import_hook_pth.PTH_LINE
    assert import_hook_pth.main(["remove"]) == 0
    assert not target.exists()
    assert import_hook_pth.main(["remove"]) == 1
    capsys.readouterr()


# --- CMP-14: kernel selection never hands an interpreter a newer kernel


@pytest.mark.parametrize(
    ("interpreter", "available", "expected"),
    [
        ((3, 13), [(3, 12), (3, 14)], (3, 12)),
        ((3, 15), [(3, 12), (3, 14), (3, 16)], (3, 14)),
        ((3, 99), [(3, 12), (3, 14)], (3, 14)),
        # Older than every kernel: the oldest one is the closest match.
        ((3, 12), [(3, 14), (3, 16)], (3, 14)),
    ],
)
def test_cmp14_kernel_fallback_is_newest_not_newer_than_interpreter(
    interpreter: tuple[int, int],
    available: list[tuple[int, int]],
    expected: tuple[int, int],
) -> None:
    from pyrolyze.compiler import kernel_loader

    assert kernel_loader.select_kernel_version(interpreter, available_versions=available) == expected


# --- CMP-3 (hook half): a failed transform raises; it never runs the raw source


def test_cmp3_compile_error_propagates_from_import(run_probe) -> None:
    # Async components are not lowered: whatever the facade does with that
    # error, the import must fail with it rather than run the raw module.
    _write(
        run_probe.mods / "cmp3_async.py",
        """
        #@pyrolyze
        from pyrolyze.api import pyrolyze


        @pyrolyze
        def fine() -> None:
            pass


        @pyrolyze
        async def not_supported() -> None:
            pass
        """,
    )
    probe = """
        import pyrolyze
        from pyrolyze.compiler import PyRolyzeCompileError
        try:
            import cmp3_async
        except PyRolyzeCompileError as exc:
            print("compile error", exc.code)
        else:
            print("imported")
    """
    out = _assert_ok(run_probe(probe)).strip()
    assert out.startswith("compile error PYR-E-"), out


def test_cmp3_missing_transformed_source_raises_instead_of_running_raw(
    monkeypatch, tmp_path: Path
) -> None:
    from pyrolyze import import_hook
    from pyrolyze.compiler import PyRolyzeCompileError

    monkeypatch.setattr(import_hook.kernel_loader, "active_transformer_fingerprint", lambda: "stable")
    path = tmp_path / "cmp3_untransformed.py"
    path.write_text("#@pyrolyze\nRAN = True\n", encoding="utf-8")

    def compiler_without_output(src: str, *, module_name: str, filename: str) -> SimpleNamespace:
        del src, module_name, filename
        return SimpleNamespace(transformed_source=None)

    with pytest.raises(PyRolyzeCompileError) as excinfo:
        _load_with_hook(path, compiler_without_output)
    assert excinfo.value.path == str(path)


@pytest.mark.parametrize(
    "head",
    [
        "#!/usr/bin/env python\n# -*- coding: utf-8 -*-\n#@pyrolyze\n",
        "#!/usr/bin/env python\n# vim: set fileencoding=utf-8 :\n#@pyrolyze\n",
    ],
)
def test_cmp3_marker_after_shebang_and_coding_line(run_probe, head: str) -> None:
    (run_probe.mods / "cmp3_line3.py").write_text(
        head + textwrap.dedent(_COMPONENT_MODULE).split("\n", 1)[1],
        encoding="utf-8",
    )
    assert _assert_ok(run_probe(_COMPONENT_PROBE.format(name="cmp3_line3"))).strip() == "ok"


@pytest.mark.parametrize(
    ("head", "marked"),
    [
        (b"#@pyrolyze\n", True),
        (b"\xef\xbb\xbf#@pyrolyze\n", True),
        (b"# comment\n#@pyrolyze\n", True),
        (b"#!/usr/bin/env python\n#@pyrolyze\n", True),
        (b"# coding: utf-8\n#@pyrolyze\n", True),
        (b"#!/usr/bin/env python\n# coding: latin-1\n#@pyrolyze\n", True),
        # Line 3 only after a shebang and a coding line, as PEP 263 places them.
        (b"#!/usr/bin/env python\n# a comment\n#@pyrolyze\n", False),
        (b"# coding: utf-8\n#!/usr/bin/env python\n#@pyrolyze\n", False),
        (b"import a\nimport b\n#@pyrolyze\n", False),
        (b"x = 1  #@pyrolyze\n", False),
    ],
)
def test_cmp3_marker_window(head: bytes, marked: bool) -> None:
    from pyrolyze.importer import should_transform, source_head_has_pyrolyze_marker

    assert source_head_has_pyrolyze_marker(head.splitlines(keepends=True)) is marked
    text = head.decode("utf-8-sig")
    assert should_transform(module_name="m", file_path="m.py", source_text=text) is marked
