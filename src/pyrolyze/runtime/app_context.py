"""App-scoped context storage for runtime helpers and test tooling."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, Generic, TypeVar, cast

from compat_sentinel import sentinel

from .drip import Drip


T = TypeVar("T")
_APP_CONTEXT_MISSING = sentinel("_APP_CONTEXT_MISSING")


class AppContextLookup(ABC):
    @abstractmethod
    def get(self, key: AppContextKey[T]) -> T: ...

    @abstractmethod
    def has(self, key: AppContextKey[Any]) -> bool: ...

    @abstractmethod
    def resolve_drip(self, key: AppContextKey[Any]) -> Drip[object] | None: ...


@dataclass(frozen=True, slots=True, eq=False)
class AppContextKey(Generic[T]):
    debug_name: str
    factory: Callable[[object | None], T]
    close: Callable[[T], None] | None = field(default=None, compare=False, hash=False)


@dataclass(slots=True)
class AppContextStore:
    host_app: object | None = None
    _values: dict[AppContextKey[Any], object] = field(default_factory=dict, init=False)
    _creation_order: list[AppContextKey[Any]] = field(default_factory=list, init=False)
    _closed: bool = field(default=False, init=False)

    def get(self, key: AppContextKey[T]) -> T:
        if self._closed:
            raise RuntimeError("app context store is closed")
        existing = self._values.get(key, _APP_CONTEXT_MISSING)
        if existing is not _APP_CONTEXT_MISSING:
            return cast(T, existing)
        created = key.factory(self.host_app)
        self._values[key] = created
        self._creation_order.append(key)
        return created

    def provide(self, key: AppContextKey[T], value: T) -> T:
        """Store ``value`` for ``key`` instead of calling the key's factory.

        The value joins the creation order, so ``close_all()`` passes it to
        ``key.close`` like a created value. Raises ``RuntimeError`` if the
        store is closed and ``ValueError`` if ``key`` already has a value.
        """
        if self._closed:
            raise RuntimeError("app context store is closed")
        if key in self._values:
            raise ValueError(f"app context key {key.debug_name!r} already has a value")
        self._values[key] = value
        self._creation_order.append(key)
        return value

    def has(self, key: AppContextKey[Any]) -> bool:
        return key in self._values

    def close_all(self) -> None:
        """Close every value in reverse creation order, then mark the store closed.

        Every closer runs even if an earlier one raises. Afterwards the store is
        closed (a later call is a no-op) and the collected errors are raised:
        the exception itself when exactly one closer failed, otherwise an
        ``ExceptionGroup`` holding them in closing order.
        """
        if self._closed:
            return
        errors: list[Exception] = []
        try:
            for key in tuple(reversed(self._creation_order)):
                close = key.close
                if close is None:
                    continue
                try:
                    close(cast(Any, self._values[key]))
                except Exception as exc:
                    errors.append(exc)
        finally:
            self._closed = True
        if len(errors) == 1:
            raise errors[0]
        if errors:
            raise ExceptionGroup("app context store close failed", errors)


@dataclass(frozen=True, slots=True)
class EmptyAppContextLookup(AppContextLookup):
    def get(self, key: AppContextKey[T]) -> T:
        raise LookupError(f"no authored app context for key {key.debug_name!r}")

    def has(self, key: AppContextKey[Any]) -> bool:
        return False

    def resolve_drip(self, key: AppContextKey[Any]) -> Drip[object] | None:
        _ = key
        return None


# No runtime user: only two lcm override tests build one as a parent lookup.
# Not exported; move it under tests/ once those tests stop importing it here.
@dataclass(frozen=True, slots=True)
class OverlayAppContextLookup(AppContextLookup):
    parent: AppContextLookup
    drips: dict[AppContextKey[Any], Drip[object]]

    def get(self, key: AppContextKey[T]) -> T:
        drip = self.resolve_drip(key)
        if drip is None:
            raise LookupError(f"no authored app context for key {key.debug_name!r}")
        resolved = drip.get()
        if resolved is _APP_CONTEXT_MISSING:
            raise LookupError(f"no authored app context for key {key.debug_name!r}")
        return cast(T, resolved)

    def has(self, key: AppContextKey[Any]) -> bool:
        drip = self.resolve_drip(key)
        if drip is None:
            return False
        return drip.get() is not _APP_CONTEXT_MISSING

    def resolve_drip(self, key: AppContextKey[Any]) -> Drip[object] | None:
        local = self.drips.get(key)
        if local is not None:
            return local
        return self.parent.resolve_drip(key)


@dataclass(slots=True)
class GenerationTracker:
    committed_generation_id: int = 0
    active_generation_id: int | None = None

    def begin(self) -> int:
        if self.active_generation_id is None:
            self.active_generation_id = self.committed_generation_id + 1
        return self.active_generation_id

    def commit(self) -> int:
        active = self.active_generation_id
        if active is None:
            return self.committed_generation_id
        self.committed_generation_id = active
        self.active_generation_id = None
        return self.committed_generation_id

    def rollback(self) -> int:
        self.active_generation_id = None
        return self.committed_generation_id

    def current(self) -> int:
        active = self.active_generation_id
        if active is not None:
            return active
        return self.committed_generation_id


GENERATION_TRACKER_KEY = AppContextKey(
    "pyrolyze.generation",
    factory=lambda _host_app: GenerationTracker(),
)

EMPTY_APP_CONTEXT_LOOKUP: AppContextLookup = EmptyAppContextLookup()


__all__ = [
    "APP_CONTEXT_MISSING",
    "AppContextLookup",
    "AppContextKey",
    "AppContextStore",
    "EMPTY_APP_CONTEXT_LOOKUP",
    "EmptyAppContextLookup",
    "GENERATION_TRACKER_KEY",
    "GenerationTracker",
]


APP_CONTEXT_MISSING = _APP_CONTEXT_MISSING
