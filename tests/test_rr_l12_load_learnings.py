"""ENG-5: the generator loads backend learnings directly and never hides failures."""

from __future__ import annotations

import builtins
import sys
from pathlib import Path

import pytest
from frozendict import frozendict

from pyrolyze_tools import generate_semantic_library as generator


_BACKEND_LEARNINGS = {
    "PySide6": "pyrolyze_qt6.learnings",
    "PySide6.QtWidgets": "pyrolyze_qt6.learnings",
    "tkinter": "pyrolyze_tk.learnings",
    "tkinter.ttk": "pyrolyze_tk.learnings",
    "dearpygui": "pyrolyze_dearpygui.learnings",
}


def _block_forwarders(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make the legacy ``pyrolyze.backends.<toolkit>.learnings`` stubs unimportable."""
    for name in list(sys.modules):
        if name.startswith("pyrolyze.backends.") and name.endswith(".learnings"):
            monkeypatch.delitem(sys.modules, name)
    real_import = builtins.__import__

    def guarded(name: str, *args: object, **kwargs: object) -> object:
        if name.startswith("pyrolyze.backends.") and name.endswith(".learnings"):
            raise ImportError(f"forwarder {name} removed")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded)
    real_import_module = generator.importlib.import_module

    def guarded_import_module(name: str, package: str | None = None) -> object:
        if name.startswith("pyrolyze.backends.") and name.endswith(".learnings"):
            raise ImportError(f"forwarder {name} removed")
        return real_import_module(name, package)

    monkeypatch.setattr(generator.importlib, "import_module", guarded_import_module)


@pytest.mark.parametrize("root_module", sorted(_BACKEND_LEARNINGS))
def test_load_learnings_reads_the_backend_module_without_forwarders(
    root_module: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip(_BACKEND_LEARNINGS[root_module].split(".")[0])
    expected = __import__(_BACKEND_LEARNINGS[root_module], fromlist=["LEARNINGS"]).LEARNINGS
    _block_forwarders(monkeypatch)
    learnings = generator.load_learnings(root_module)
    assert learnings == expected
    assert len(learnings) > 0


@pytest.mark.parametrize("root_module", ("PySide6", "tkinter", "dearpygui"))
def test_load_learnings_propagates_backend_import_errors(
    root_module: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    module_name = _BACKEND_LEARNINGS[root_module]
    pytest.importorskip(module_name.split(".")[0])
    monkeypatch.setitem(sys.modules, module_name, None)  # import raises ImportError
    with pytest.raises(ImportError):
        generator.load_learnings(root_module)


def test_load_learnings_rejects_a_backend_module_without_learnings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import types

    pytest.importorskip("pyrolyze_tk")
    monkeypatch.setitem(sys.modules, "pyrolyze_tk.learnings", types.ModuleType("pyrolyze_tk.learnings"))
    with pytest.raises(AttributeError):
        generator.load_learnings("tkinter")


def test_load_learnings_has_no_overlay_for_toolkits_without_a_backend() -> None:
    assert generator.load_learnings("fakewidgets") == frozendict()


def test_gen_docs_fails_before_generating_when_the_docs_writer_is_unavailable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "pyrolyze_tools.ui_library_reference_docs", None)

    def must_not_discover(*args: object, **kwargs: object) -> object:
        raise AssertionError("generation started before --gen-docs was validated")

    monkeypatch.setattr(generator, "discover_widget_classes", must_not_discover)
    with pytest.raises(SystemExit) as raised:
        generator.main(["tkinter", "--gen-docs", "--output-dir", str(tmp_path)])
    assert raised.value.code == 2
    assert list(tmp_path.iterdir()) == []
