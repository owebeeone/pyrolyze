"""Unified native UI facade with runtime backend selection.

Backend implementations live in their own packages (``pyrolyze_qt6.unified``,
``pyrolyze_tk.unified``, ``pyrolyze_dearpygui.unified``); import them from
there or select one with :func:`get_unified_native_library`.
"""

from __future__ import annotations

from importlib import import_module
from typing import Any

from . import mount_keys
from pyrolyze.unified._constants import (
    DEFAULT_UNIFIED_BACKEND,
    PYROLYZE_UNIFIED_BACKEND_ENV,
    UNIFIED_NATIVE_API_VERSION,
)
from pyrolyze.unified.base import UnifiedNativeLibrary

__all__ = [
    "DEFAULT_UNIFIED_BACKEND",
    "PYROLYZE_UNIFIED_BACKEND_ENV",
    "UNIFIED_NATIVE_API_VERSION",
    "UnifiedNativeLibrary",
    "context_keys",
    "get_unified_native_library",
    "mount_keys",
]


def __getattr__(name: str) -> Any:
    if name == "get_unified_native_library":
        from pyrolyze.unified.factory import get_unified_native_library

        return get_unified_native_library
    if name == "context_keys":
        # ``from pyrolyze.unified import context_keys`` would re-enter this hook
        # through ``hasattr`` and recurse; import the submodule by name.
        return import_module("pyrolyze.unified.context_keys")
    msg = f"module {__name__!r} has no attribute {name!r}"
    raise AttributeError(msg)
