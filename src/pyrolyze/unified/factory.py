"""Resolve ``UnifiedNativeLibrary`` from env var or explicit backend id."""

from __future__ import annotations

import os
from importlib.metadata import entry_points

from pyrolyze.unified._constants import (
    DEFAULT_UNIFIED_BACKEND,
    PYROLYZE_UNIFIED_BACKEND_ENV,
)
from pyrolyze.unified.base import UnifiedNativeLibrary


def _normalize_backend_key(raw: str) -> str:
    return raw.strip().lower()


def get_unified_native_library(*, backend: str | None = None) -> UnifiedNativeLibrary:
    """Return the unified library for the given or configured backend.

    Reads :data:`PYROLYZE_UNIFIED_BACKEND_ENV` when ``backend`` is omitted.
    Default is :data:`DEFAULT_UNIFIED_BACKEND` (``qt``).

    Imports only the selected backend implementation (avoids loading PySide6
    when only Tk/DPG is needed).
    """
    if backend is not None:
        key = _normalize_backend_key(backend)
    else:
        raw = os.environ.get(PYROLYZE_UNIFIED_BACKEND_ENV, DEFAULT_UNIFIED_BACKEND)
        key = _normalize_backend_key(raw)

    providers = tuple(entry_points(group="pyrolyze.backends", name=key))
    if len(providers) > 1:
        names = sorted(
            provider.dist.metadata["Name"] if provider.dist else provider.value
            for provider in providers
        )
        raise ValueError(f"multiple providers for unified backend {key!r}: {', '.join(names)}")
    if providers:
        return providers[0].load()()

    packages = {"qt": "pyrolyze-qt6", "tk": "pyrolyze-tk", "dpg": "pyrolyze-dearpygui"}
    if key in packages:
        raise ImportError(f"unified backend {key!r} is unavailable; install {packages[key]}")
    known = ", ".join(sorted(packages))
    raise ValueError(f"unknown unified backend {key!r} (expected one of: {known})")
