"""Unified native UI facade (Qt, Tkinter, Dear PyGui) with runtime backend selection."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from . import mount_keys
from pyrolyze.unified._constants import (
    DEFAULT_UNIFIED_BACKEND,
    PYROLYZE_UNIFIED_BACKEND_ENV,
    UNIFIED_NATIVE_API_VERSION,
)
from pyrolyze.unified.base import UnifiedNativeLibrary

if TYPE_CHECKING:
    from pyrolyze.unified.dpg import DpgUnifiedEmitters, DpgUnifiedNativeLibrary
    from pyrolyze.unified.qt import QtUnifiedEmitters, QtUnifiedNativeLibrary
    from pyrolyze.unified.tk import TkUnifiedEmitters, TkUnifiedNativeLibrary

__all__ = [
    "DEFAULT_UNIFIED_BACKEND",
    "DpgUnifiedEmitters",
    "DpgUnifiedNativeLibrary",
    "DpgUx",
    "PYROLYZE_UNIFIED_BACKEND_ENV",
    "QtUnifiedEmitters",
    "QtUx",
    "QtUnifiedNativeLibrary",
    "TkUnifiedEmitters",
    "TkUnifiedNativeLibrary",
    "TkUx",
    "UNIFIED_NATIVE_API_VERSION",
    "UniDpg",
    "UniQt",
    "UniTk",
    "UnifiedNativeLibrary",
    "context_keys",
    "get_unified_native_library",
    "mount_keys",
    "qt_mount_target",
]


def __getattr__(name: str) -> Any:
    if name == "DpgUnifiedNativeLibrary":
        from pyrolyze.unified.dpg import DpgUnifiedNativeLibrary

        return DpgUnifiedNativeLibrary
    if name == "QtUnifiedNativeLibrary":
        from pyrolyze.unified.qt import QtUnifiedNativeLibrary

        return QtUnifiedNativeLibrary
    if name == "QtUx":
        from pyrolyze.unified.qt import QtUx

        return QtUx
    if name in ("UniQt", "QtUnifiedEmitters"):
        from pyrolyze.unified.qt import QtUnifiedEmitters, UniQt

        return UniQt if name == "UniQt" else QtUnifiedEmitters
    if name == "qt_mount_target":
        from pyrolyze.unified.qt_mounts import qt_mount_target

        return qt_mount_target
    if name == "TkUnifiedNativeLibrary":
        from pyrolyze.unified.tk import TkUnifiedNativeLibrary

        return TkUnifiedNativeLibrary
    if name == "TkUx":
        from pyrolyze.unified.tk import TkUx

        return TkUx
    if name in ("UniTk", "TkUnifiedEmitters"):
        from pyrolyze.unified.tk import TkUnifiedEmitters, UniTk

        return UniTk if name == "UniTk" else TkUnifiedEmitters
    if name == "DpgUx":
        from pyrolyze.unified.dpg import DpgUx

        return DpgUx
    if name in ("UniDpg", "DpgUnifiedEmitters"):
        from pyrolyze.unified.dpg import DpgUnifiedEmitters, UniDpg

        return UniDpg if name == "UniDpg" else DpgUnifiedEmitters
    if name == "get_unified_native_library":
        from pyrolyze.unified.factory import get_unified_native_library

        return get_unified_native_library
    if name == "context_keys":
        from pyrolyze.unified import context_keys as context_keys_module

        return context_keys_module
    msg = f"module {__name__!r} has no attribute {name!r}"
    raise AttributeError(msg)
