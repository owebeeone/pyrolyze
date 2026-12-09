"""Process-wide runtime mode selection (Transactional vs. Direct Mode)."""

from __future__ import annotations

from dataclasses import dataclass
import os
from threading import RLock

PYROLYZE_RUNTIME_MODE_ENV = "PYROLYZE_RUNTIME_MODE"


@dataclass(frozen=True, slots=True)
class TransactionalRuntimeMode:
    """Default YIDL-backed transactional execution mode."""

    cache_tag: str = "transactional"


@dataclass(frozen=True, slots=True)
class DirectRuntimeMode:
    """Opt-in fiber-anchored direct execution mode."""

    cache_tag: str = "direct"


RuntimeMode = TransactionalRuntimeMode | DirectRuntimeMode

_DEFAULT_TRANSACTIONAL = TransactionalRuntimeMode()
_DEFAULT_DIRECT = DirectRuntimeMode()

_mode_lock = RLock()
_locked_mode: RuntimeMode | None = None


def _resolve_mode_from_env() -> RuntimeMode:
    raw = os.environ.get(PYROLYZE_RUNTIME_MODE_ENV)
    if raw is None:
        return _DEFAULT_TRANSACTIONAL
    normalized = raw.strip()
    if normalized == "" or normalized == "transactional":
        return _DEFAULT_TRANSACTIONAL
    if normalized == "direct":
        return _DEFAULT_DIRECT
    raise ValueError(
        f"unsupported {PYROLYZE_RUNTIME_MODE_ENV}={raw!r}; "
        "expected 'transactional', 'direct', or unset"
    )


def configure_runtime(mode: RuntimeMode) -> RuntimeMode:
    """Configure and lock the process-wide runtime mode before first import/mount.

    Calling with the already-locked mode type is an idempotent no-op.
    Calling with a different mode after lock raises ``RuntimeError``.
    """
    global _locked_mode
    if not isinstance(mode, (TransactionalRuntimeMode, DirectRuntimeMode)):
        raise TypeError(
            "configure_runtime() expects TransactionalRuntimeMode() or DirectRuntimeMode()"
        )
    with _mode_lock:
        if _locked_mode is not None:
            if type(_locked_mode) is type(mode):
                return _locked_mode
            raise RuntimeError(
                f"pyrolyze runtime mode is already locked to {type(_locked_mode).__name__}; "
                f"cannot switch to {type(mode).__name__} in the same process"
            )
        _locked_mode = mode
        return _locked_mode


def active_runtime_mode() -> RuntimeMode:
    """Return the locked process-wide runtime mode, resolving from env on first call."""
    global _locked_mode
    mode = _locked_mode
    if mode is not None:
        return mode
    with _mode_lock:
        if _locked_mode is None:
            _locked_mode = _resolve_mode_from_env()
        return _locked_mode


def is_direct_mode() -> bool:
    """Fast check for whether Direct Mode is active in this process."""
    return isinstance(active_runtime_mode(), DirectRuntimeMode)


def _reset_runtime_mode_for_tests() -> None:
    """Reset the process mode lock (strictly for isolated unit tests)."""
    global _locked_mode
    with _mode_lock:
        _locked_mode = None


__all__ = [
    "DirectRuntimeMode",
    "PYROLYZE_RUNTIME_MODE_ENV",
    "RuntimeMode",
    "TransactionalRuntimeMode",
    "active_runtime_mode",
    "configure_runtime",
    "is_direct_mode",
]
