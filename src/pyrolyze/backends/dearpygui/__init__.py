"""Compatibility import for the standalone backend."""

from pyrolyze.backends._compat import load_backend_module

_backend = load_backend_module("pyrolyze_dearpygui")

__all__ = getattr(_backend, "__all__", ())

def __getattr__(name: str):
    return getattr(_backend, name)
