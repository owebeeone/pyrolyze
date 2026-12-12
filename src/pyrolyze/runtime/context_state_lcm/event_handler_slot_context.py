from __future__ import annotations

from types import BuiltinMethodType, MethodType, MethodWrapperType
from typing import Any, Callable

from .context_base import PASS_TX_KEY
from .completion_lookup import _note_membership_change, _require_completion
from .lifecycle_adapter import local_store, managed, managed_context
from .slot_context import SlotContextStateMgr
from ._support import PendingEventHandlerBinding, _BOUND_METHOD_SELF_MISSING


def _callback_key(callback: Callable[..., Any]) -> object:
    receiver = getattr(callback, "__self__", _BOUND_METHOD_SELF_MISSING)
    function = getattr(callback, "__func__", None)
    if receiver is not _BOUND_METHOD_SELF_MISSING and callable(function):
        return ("bound_method", id(receiver), function)
    return callback


@managed_context
class EventHandlerSlotContextStateMgr(SlotContextStateMgr):
    _callback: Callable[..., Any] | None = managed(
        default=None, init=False, compare="identity", tx_key=PASS_TX_KEY
    )
    _callback_key: object | None = managed(
        default=None, init=False, compare="identity", tx_key=PASS_TX_KEY
    )
    # The callback selected when the handler retired. Event dispatch never
    # reads it; only ``EventHandlerDispatch.final_callback`` does.
    _retired_callback: Callable[..., Any] | None = managed(
        default=None, init=False, compare="identity", tx_key=PASS_TX_KEY
    )
    _dispatch: EventHandlerDispatch | None = local_store(default=None)

    def stage_callback(
        self, *, callback: Callable[..., Any], dirty: bool
    ) -> Callable[..., None]:
        completion = _require_completion(self)
        if completion.active is None or completion._completing:
            completion.reject("callback selection requires an active render execution")
        with completion.attempt_scope():
            owner = completion.active
            assert owner is not None
            owner._require_open()
            owner._require_identity()
            callback_key = _callback_key(callback)
            current = self.current
            select = bool(
                dirty
                or self._callback is None
                or current._callback is None
                or current._callback_key != callback_key
            )
            # Callback properties/equality may execute user code and replace authority.
            if owner is not None:
                owner._require_open()
                owner._require_identity()
                if completion.active is not owner or completion._completing:
                    completion.reject("callback selection lost its render owner")
            if select:
                self._callback = callback
                self._callback_key = callback_key
            return self._dispatch_callable()

    def _stage_retirement(self) -> None:
        callback = self._callback
        if callback is not None:
            self._retired_callback = callback
        self._callback = None
        self._callback_key = None

    def deactivate(self) -> None:
        completion = _require_completion(self)
        completion.require_retirement_allowed(self)
        with self._deactivate_write_scope():
            assert completion.active is not None
            completion.active._require_identity()
            self._stage_retirement()
            parent = self._parent_state_mgr
            children = dict(parent.children_state)
            if children.get(self._slot_id) is self:
                children.pop(self._slot_id)
                _note_membership_change(parent)
                parent.children_state = children

    def _dispatch_callable(self) -> EventHandlerDispatch:
        if self._dispatch is None:
            self._dispatch = EventHandlerDispatch(self)
        return self._dispatch


class EventHandlerDispatch:
    """The stable callable a slot-wrapped ``PyrolyzeHandler`` argument becomes.

    Calling it delivers to the handler's committed callback and raises once the
    handler has retired. ``final_callback`` serves a lifecycle handler
    (``on_unmount``) of a widget removed in the same render that retired the
    handler: the render commits before the host disposes the widget.
    """

    __slots__ = ("_handler", "__weakref__")

    def __init__(self, handler: EventHandlerSlotContextStateMgr) -> None:
        self._handler = handler

    def __call__(self, *args: Any, **kwargs: Any) -> None:
        callback = self._handler.current._callback
        if callback is None:
            raise RuntimeError("event handler is inactive")
        callback(*args, **kwargs)

    def _matches_binding(self, owner: Any, binding: PendingEventHandlerBinding) -> bool:
        """Compare a resolved call without staging or retiring any handlers."""
        handler = self._handler
        if owner.current.children_state.get(binding.slot_id) is not handler:
            return False
        accepted = handler.current._callback
        if accepted is None:
            return False
        if accepted is binding.callback:
            return True
        # Attribute lookup can produce a fresh bound method on every call.
        if isinstance(accepted, (BuiltinMethodType, MethodWrapperType)):
            # These have no __func__. Restrict equality to native method
            # objects so user-defined callable equality cannot alias handlers.
            return (
                type(accepted) is type(binding.callback)
                and accepted.__self__ is binding.callback.__self__
                and accepted == binding.callback
            )
        return (
            isinstance(accepted, MethodType) and isinstance(binding.callback, MethodType)
            and accepted.__self__ is binding.callback.__self__
            and accepted.__func__ is binding.callback.__func__
        )

    def final_callback(self) -> Callable[..., Any] | None:
        """The committed callback, or the last one selected before retirement.

        A handler forwarded through components holds another component's
        dispatch; that one resolves the same way, down to the user callback.
        """

        return final_handler_callback(self)


def final_handler_callback(handler: Callable[..., Any]) -> Callable[..., Any] | None:
    """Resolve ``handler`` for a final lifecycle call on a widget being disposed.

    A slot-wrapped handler resolves to its committed callback, or to the one it
    held when it retired, repeatedly while that is itself slot-wrapped (a
    handler forwarded through components); any other callable is returned
    unchanged.
    """

    seen: set[int] = set()
    callback: Callable[..., Any] | None = handler
    while isinstance(callback, EventHandlerDispatch):
        if id(callback) in seen:
            return None
        seen.add(id(callback))
        current = callback._handler.current
        callback = current._callback
        if callback is None:
            callback = current._retired_callback
    return callback
