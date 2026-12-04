"""Compatibility package for the former generated backend import path."""

from pyrolyze.backends._compat import load_backend_module

_backend = load_backend_module("pyrolyze_qt6._generated")


def __getattr__(name: str) -> object:
    return getattr(_backend, name)
