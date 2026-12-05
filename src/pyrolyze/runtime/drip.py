"""Minimal value stream behind authored app-context reads (internal).

Provenance: a trimmed copy of grip-core's ``Drip``
(``grip-py/src/grip_core/core/drip.py``), cut down to the part the runtime
uses: ``get``, ``next``, ``subscribe_priority`` (and ``has_subscribers`` for
inspection). The queued, async and cross-thread delivery modes are not
copied. This is not ``grip_core.Drip`` and is not part of the public API; the
runtime drives it from the render thread only.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Generic, Literal, TypeVar

T = TypeVar("T")

ElidePolicy = Literal["ts", "equality"]
ErrorPolicy = Literal["log", "raise"]
Subscriber = Callable[[T | None], None]

_SCALAR_TYPES = (type(None), bool, int, float, str, bytes)
_LOGGER = logging.getLogger(__name__)


class Drip(Generic[T]):
    """Holds a value and notifies synchronous subscribers when it changes.

    ``elide_policy`` decides when ``next`` is a no-op: ``"ts"`` skips equal
    scalars and the identical object; ``"equality"`` skips values that
    compare equal; an error raised by that comparison propagates. With
    ``error_policy="log"`` a subscriber that raises is logged and delivery
    continues; with ``"raise"`` the error propagates.
    """

    __slots__ = ("__weakref__", "_elide_policy", "_error_policy", "_subscribers", "_value")

    def __init__(
        self,
        initial: T | None = None,
        *,
        error_policy: ErrorPolicy = "log",
        elide_policy: ElidePolicy = "ts",
    ) -> None:
        if error_policy not in {"log", "raise"}:
            raise ValueError(f"Unsupported error_policy: {error_policy!r}")
        if elide_policy not in {"ts", "equality"}:
            raise ValueError(f"Unsupported elide_policy: {elide_policy!r}")
        self._value: T | None = initial
        self._error_policy: ErrorPolicy = error_policy
        self._elide_policy: ElidePolicy = elide_policy
        self._subscribers: dict[Subscriber[T], None] = {}

    def get(self) -> T | None:
        return self._value

    def next(self, value: T | None) -> None:
        if self._is_same_value(self._value, value):
            return
        self._value = value
        self._notify(tuple(self._subscribers), value)

    def subscribe_priority(self, fn: Subscriber[T]) -> Callable[[], None]:
        """Subscribe ``fn``, call it with the current value, return an unsubscriber."""
        self._subscribers[fn] = None
        self._notify((fn,), self._value)

        def unsubscribe() -> None:
            self._subscribers.pop(fn, None)

        return unsubscribe

    def has_subscribers(self) -> bool:
        return bool(self._subscribers)

    def _notify(self, subscribers: tuple[Subscriber[T], ...], value: T | None) -> None:
        for fn in subscribers:
            try:
                fn(value)
            except Exception:
                if self._error_policy == "raise":
                    raise
                _LOGGER.exception("Drip callback raised")

    def _is_same_value(self, old: T | None, new: T | None) -> bool:
        if self._elide_policy == "equality":
            return bool(old == new)
        if isinstance(old, _SCALAR_TYPES) and isinstance(new, _SCALAR_TYPES):
            return old == new
        return old is new
