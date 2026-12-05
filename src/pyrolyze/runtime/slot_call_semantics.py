from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Callable, Generic, TypeVar

from pyrolyze.api import PyrolyzeMountAdvertisement, PyrolyzeMountAdvertisementRequest


T = TypeVar("T")


class SlotCallBindingHost(ABC):
    @abstractmethod
    def queue_slot_call_invalidation(self) -> None: ...

    @abstractmethod
    def mark_slot_call_refresh_only(self) -> None: ...

    @abstractmethod
    def publish_slot_call_mount_advertisement(
        self,
        request: PyrolyzeMountAdvertisementRequest,
    ) -> PyrolyzeMountAdvertisement: ...

    @abstractmethod
    def withdraw_slot_call_mount_advertisement(self) -> None: ...


class AsyncEffectHandle(ABC):
    @abstractmethod
    def cancel(self) -> None: ...


@dataclass(frozen=True, slots=True)
class ExternalStoreRef(Generic[T]):
    identity: object
    subscribe: Callable[[Callable[[], None]], Callable[[], None]]
    get: Callable[[], T]


@dataclass(frozen=True, slots=True)
class UseEffectRequest:
    effect_fn: Callable[[], Callable[[], None] | None]
    deps: tuple[Any, ...] | None = None


@dataclass(frozen=True, slots=True)
class UseEffectAsyncRequest:
    start: Callable[[Callable[[], None]], AsyncEffectHandle | None]
    deps: tuple[Any, ...] | None = None
    cleanup: Callable[[], None] | None = None


class SlotCallBinding:
    def exposed_value(self) -> Any:
        raise NotImplementedError

    def refresh(self) -> tuple[Any, bool] | None:
        return None

    def commit(self) -> None:
        return None

    def rollback(self) -> None:
        return None

    def deactivate(self) -> None:
        return None


@dataclass(slots=True)
class SlotValueBinding(SlotCallBinding):
    value: Any

    def exposed_value(self) -> Any:
        return self.value

    def rebind(self, value: Any) -> None:
        self.value = value


class SlotCallSemanticsHandler:
    """Classifies a slot-call result.

    The render completion that owns the slot call decides which result kinds
    it admits and builds the binding for them; only plain values are bound
    here.
    """

    def can_handle(self, result: object) -> bool:
        raise NotImplementedError

    def bind(
        self,
        host: SlotCallBindingHost,
        result: object,
        previous: SlotCallBinding | None,
    ) -> SlotCallBinding:
        raise TypeError(
            f"{type(result).__name__} slot-call results are bound by the render completion"
        )


class ExternalStoreHandler(SlotCallSemanticsHandler):
    def can_handle(self, result: object) -> bool:
        return isinstance(result, ExternalStoreRef)


class PyrolyzeMountAdvertisementHandler(SlotCallSemanticsHandler):
    def can_handle(self, result: object) -> bool:
        return isinstance(result, PyrolyzeMountAdvertisementRequest)


class SlotValueHandler(SlotCallSemanticsHandler):
    def can_handle(self, result: object) -> bool:
        return not isinstance(
            result,
            (
                ExternalStoreRef,
                PyrolyzeMountAdvertisementRequest,
                UseEffectRequest,
                UseEffectAsyncRequest,
            ),
        )

    def bind(
        self,
        host: SlotCallBindingHost,
        result: object,
        previous: SlotCallBinding | None,
    ) -> SlotCallBinding:
        if isinstance(previous, SlotValueBinding):
            previous.rebind(result)
            return previous
        return SlotValueBinding(value=result)


class UseEffectHandler(SlotCallSemanticsHandler):
    def can_handle(self, result: object) -> bool:
        return isinstance(result, UseEffectRequest)


class UseEffectAsyncHandler(SlotCallSemanticsHandler):
    def can_handle(self, result: object) -> bool:
        return isinstance(result, UseEffectAsyncRequest)


SLOT_CALL_HANDLERS: tuple[SlotCallSemanticsHandler, ...] = (
    ExternalStoreHandler(),
    PyrolyzeMountAdvertisementHandler(),
    UseEffectAsyncHandler(),
    UseEffectHandler(),
    SlotValueHandler(),
)


def select_slot_call_handler(result: object) -> SlotCallSemanticsHandler:
    matches = [handler for handler in SLOT_CALL_HANDLERS if handler.can_handle(result)]
    if len(matches) != 1:
        raise TypeError(f"slot-call result matched {len(matches)} handlers instead of exactly one")
    return matches[0]


# Retired standalone bindings. Nothing constructs these any more; the names
# remain only because ``context_lifecycle.py`` and the lcm slot contexts still
# import them (re-export and ``isinstance`` checks). Delete them once those
# imports are gone.
class ExternalStoreBinding(SlotCallBinding):
    __slots__ = ()


class UseEffectBinding(SlotCallBinding):
    __slots__ = ()


class UseEffectAsyncBinding(SlotCallBinding):
    __slots__ = ()


class PyrolyzeMountAdvertisementBinding(SlotCallBinding):
    __slots__ = ()
