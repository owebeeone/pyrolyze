"""Entry-point selection independent of any native toolkit installation."""

from importlib.metadata import EntryPoint

import pytest

from pyrolyze.unified import factory


def test_selects_only_explicit_provider(monkeypatch):
    calls: list[str] = []

    def providers(*, group: str, name: str) -> tuple[EntryPoint, ...]:
        assert group == "pyrolyze.backends"
        calls.append(name)
        return (EntryPoint(name, "builtins:object", group),)

    monkeypatch.setenv("PYROLYZE_UNIFIED_BACKEND", "dpg")
    monkeypatch.setattr(factory, "entry_points", providers)
    assert type(factory.get_unified_native_library(backend=" TK ")) is object
    assert calls == ["tk"]


def test_missing_provider_names_installable_package(monkeypatch):
    monkeypatch.setattr(factory, "entry_points", lambda **_: ())
    monkeypatch.delenv("PYROLYZE_UNIFIED_BACKEND", raising=False)
    with pytest.raises(ImportError, match="install pyrolyze-qt6"):
        factory.get_unified_native_library()


def test_duplicate_providers_fail_before_loading(monkeypatch):
    monkeypatch.setattr(
        factory,
        "entry_points",
        lambda **_: (
            EntryPoint("qt", "missing_a:provider", "pyrolyze.backends"),
            EntryPoint("qt", "missing_b:provider", "pyrolyze.backends"),
        ),
    )
    with pytest.raises(ValueError, match="multiple providers.*missing_a.*missing_b"):
        factory.get_unified_native_library(backend="qt")


def test_installed_provider_import_error_is_preserved(monkeypatch):
    monkeypatch.setattr(
        factory, "entry_points",
        lambda **_: (EntryPoint("tk", "missing_provider:make", "pyrolyze.backends"),),
    )
    with pytest.raises(ModuleNotFoundError, match="missing_provider"):
        factory.get_unified_native_library(backend="tk")
