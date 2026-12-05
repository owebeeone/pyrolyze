"""Plain-expression evaluation under the outer render decision.

The borrowed call-site collection manager stages only; it never completes the
shared transaction. Each call-site binding that holds an external resource owns
a private wrapper around one explicit resource reference, so collection
retirement releases it even if a public snapshot survives. Notification targets
retain only weak graph links. Mount advertisements are candidate data, not
external resources: the collection and its managed UI anchors publish together.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
import weakref

from pyrolyze.runtime.call_site_context import (
    CallSiteContextManager,
    CallSitePassContext,
)
from pyrolyze.runtime.call_site_ownership import _CallSiteCollection
from pyrolyze.runtime.slot_call_semantics import (
    ExternalStoreHandler,
    SlotCallBinding,
    SlotCallBindingHost,
    UseEffectAsyncHandler,
    select_slot_call_handler,
)
from pyrolyze.runtime.slot_expr import _SlotExprCallSiteBinding
from ._support import _ContextSlotExprHost
from .async_effect_binding import _AsyncEffectBinding
from .context_base import PASS_TX_KEY
from .lifecycle_adapter import managed_context, owned, transient
from .mount_binding import _MountAdvertisementBinding
from .render_attempt import _RenderAttempt
from .resource_ownership import _ResourceOwner
from .slot_expr_slot_context import SlotExprSlotContextStateMgr
from .subscription_binding import _SubscriptionBinding

if TYPE_CHECKING:
    from .render_completion import _RenderCompletion


@managed_context
class RenderCallSitePassContext(CallSitePassContext):
    contexts: _CallSiteCollection = owned(
        default_factory=_CallSiteCollection,
        compare="identity",
        tx_key=PASS_TX_KEY,
    )
    visited: frozenset[Any] = transient(default_factory=frozenset, tx_key=PASS_TX_KEY)


@dataclass(eq=False, slots=True, weakref_slot=True)
class _ExpressionResourceHost:
    state_ref: weakref.ReferenceType[SlotExprSlotContextStateMgr]
    slot_id: Any

    def _published_slot_call_binding(self) -> SlotCallBinding | None:
        state = self.state_ref()
        if state is None:
            return None
        context = state._call_site_context_manager.get_current(self.slot_id)
        if context is None or context.is_closed or context.binding is None:
            return None
        return context.binding.binding

    def queue_slot_call_invalidation(self) -> None:
        state = self.state_ref()
        if state is None:
            return
        manager = state._call_site_context_manager
        for context in (
            manager.get_current(self.slot_id),
            manager.get_visible(self.slot_id),
        ):
            if context is not None and not context.is_closed:
                context.mark_invoke_dirty()
        _ContextSlotExprHost(state, self.slot_id).queue_slot_call_invalidation()

    def mark_slot_call_refresh_only(self) -> None:
        state = self.state_ref()
        if state is None:
            return
        manager = state._call_site_context_manager
        for context in (
            manager.get_current(self.slot_id),
            manager.get_visible(self.slot_id),
        ):
            if context is not None and not context.is_closed:
                context.mark_invoke_get()
        _ContextSlotExprHost(state, self.slot_id).mark_slot_call_refresh_only()


@dataclass(eq=False, slots=True)
class _ExpressionResourceCallSiteBinding(_SlotExprCallSiteBinding):
    resource_owner: _ResourceOwner
    notification_host: _ExpressionResourceHost | None
    completion_ref: weakref.ReferenceType[_RenderCompletion]

    def _close(self) -> None:
        completion = self.completion_ref()
        if completion is None:
            self.resource_owner.release()
        else:
            completion.release_resource(self.resource_owner)


@dataclass(eq=False, slots=True)
class _ExpressionExecution:
    completion: _RenderCompletion
    state: SlotExprSlotContextStateMgr
    owner: _RenderAttempt

    def require_active(self) -> None:
        self.owner._require_open()
        self.owner._require_identity()
        if self.completion.active is not self.owner or self.completion._completing:
            raise RuntimeError("original expression render is no longer active")

    @contextmanager
    def scope(self, manager: CallSiteContextManager) -> Iterator[None]:
        self.require_active()
        with self.completion.pass_scope(self.state):
            if manager is not self.state._call_site_context_manager:
                self.completion.reject("shared expression uses a different collection")
            identity = id(self.state)
            if identity in self.completion._evaluating_states:
                self.completion.reject(
                    "recursive expression evaluation is not admitted"
                )
            self.completion._evaluating_states.add(identity)
            try:
                yield
            finally:
                self.completion._evaluating_states.discard(identity)
                self.completion.remember_collections(self.state)

    def bind_result(
        self, host: SlotCallBindingHost, result: Any, previous: SlotCallBinding | None
    ) -> SlotCallBinding:
        self.require_active()
        handler = select_slot_call_handler(result)
        self.require_active()
        self.completion.require_expression_handler(handler)
        if type(handler) in (ExternalStoreHandler, UseEffectAsyncHandler):
            target = (
                previous.resource.host_ref()
                if type(previous) in (_SubscriptionBinding, _AsyncEffectBinding)
                else None
            )
            if target is None:
                target = _ExpressionResourceHost(weakref.ref(self.state), host.slot_id)
            binding = self.completion.bind_slot_call_result(
                handler, target, result, previous
            )
            self.require_active()
            # Kept through wrapping, including a failing value projection.
            self.completion._notification_hosts[id(binding)] = target
            return binding
        binding = self.completion.bind_slot_call_result(handler, host, result, previous)
        self.require_active()
        return binding

    def finish_evaluation(self) -> None:
        self.require_active()
        self.state._call_site_context_manager._prepare_pass()
        self.require_active()
        collection = self.state._call_site_context_manager._pass_context.contexts
        anchors = tuple(
            context.binding.binding.advertisement
            for context in collection.contexts.values()
            if context.binding is not None
            and type(context.binding.binding) is _MountAdvertisementBinding
        )
        self.require_active()
        self.state.own_ui_state = anchors
        self.require_active()

    def wrap_binding(self, binding: SlotCallBinding) -> _SlotExprCallSiteBinding:
        self.require_active()
        resource = self.completion.resource_for(binding)
        if resource is None:
            self.require_active()
            return _SlotExprCallSiteBinding(binding=binding)
        target = (
            binding.resource.host_ref()
            if type(binding) in (_SubscriptionBinding, _AsyncEffectBinding)
            else None
        )
        wrapper = _ExpressionResourceCallSiteBinding(
            binding=binding,
            resource_owner=_ResourceOwner.retain(resource),
            notification_host=target,
            completion_ref=weakref.ref(self.completion),
        )
        self.completion._expression_resource_bindings[id(wrapper)] = wrapper
        return wrapper

    def refresh_binding(
        self, binding: _SlotExprCallSiteBinding
    ) -> tuple[_SlotExprCallSiteBinding, bool] | None:
        self.require_active()
        refreshed = self.completion.refresh_slot_call_selection(binding.binding)
        self.require_active()
        if refreshed is None:
            return None
        selected, dirty = refreshed
        return self.wrap_binding(selected), dirty
