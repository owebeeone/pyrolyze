"""The render completion: one outer decision for every context in a render.

A scheduler root owns one ``_RenderCompletion``; nested component renders share
it. Every pass in a render stages into one transaction, and the completion
decides the outcome once: publish the candidate graph or discard it. Around that
decision it stages retirement of contexts that left the graph, validates mount
surfaces, and afterwards delivers domain actions in a fixed order (subscription
and resource release, effect setup, expression retirement, component detach,
post-commit callbacks). Domain actions never undo a known outcome; their errors
are raised once and leave the root reusable. Only an uncertain outcome
quarantines the root.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, ClassVar, Protocol, cast

from yidl_lifecycle.bindings import BindingBase
from yidl_lifecycle.bindings_refcount import BindingBase as RefCountedBindingBase

from pyrolyze.api import PyrolyzeMountAdvertisement, PyrolyzeMountAdvertisementRequest, SlotSelector, UIElement
from pyrolyze.runtime.authored_mounts import (
    AUTHORED_MOUNT_ENGINE,
    AUTHORED_MOUNT_ROOT_LIMIT,
    ON_APPLICATION_ROOT_EMPTIED,
    AttachmentKey,
    AuthoredMountError,
    NativeCapacityError,
    disjoint_recovery_roles,
    _attachments_by_role,
    route_error,
    same_attachment_tree,
    validate_attachments,
)
from pyrolyze.runtime.call_site_context import CallSiteContextManager
from pyrolyze.runtime.call_site_ownership import _CallSiteCollection
from pyrolyze.runtime.drip import Drip
from pyrolyze.runtime.slot_call_semantics import (
    ExternalStoreHandler,
    ExternalStoreRef,
    PyrolyzeMountAdvertisementHandler,
    SlotCallBinding,
    SlotCallSemanticsHandler,
    SlotValueBinding,
    SlotValueHandler,
    UseEffectAsyncHandler,
    UseEffectAsyncRequest,
    UseEffectHandler,
    UseEffectRequest,
    select_slot_call_handler,
)
from pyrolyze.runtime.slot_identity import SlotIdPath
from ._support import (
    PUBLIC_CONTEXTS,
    _ContainerCallHandle,
    _DirectiveCallHandle,
    _KeyedLoopIterable,
    _MountContainerCallHandle,
    _NativeContainerCallHandle,
    _PyrolyzeContainerCallHandle,
    _RuntimeCallSite,
    _clean_dirty_state,
    _component_call_key,
    _container_runtime_context_param_name,
    _native_context_param_name,
    _resolve_runtime_component_func,
    _resolve_runtime_site_call,
    _unwrap,
)
from .app_context_override_slot_context import (
    AppContextOverrideSlotContextStateMgr,
    _CommittedAppContextOverrideKeyState,
)
from .async_effect_binding import _AsyncEffectBinding
from .completion_lookup import _completion_of, _nearest_render_state
from .component_call_slot_context import (
    ComponentCallSlotContextStateMgr,
    _ComponentSelection,
)
from .context_base import PASS_TX_KEY, ContextBaseStateMgr
from .container_slot_context import ContainerSlotContextStateMgr, enclosing_native_host
from .effect_binding import _EffectBinding
from .event_handler_slot_context import EventHandlerSlotContextStateMgr
from .expression_execution import (
    RenderCallSitePassContext,
    _ExpressionExecution,
    _ExpressionResourceCallSiteBinding,
    _ExpressionResourceHost,
)
from .mount_binding import _MountAdvertisementBinding
from .override_lookup import _OverrideRead, _OverrideSelection
from .render_attempt import _LocalRenderScope, _RenderAttempt, _raise_with_cleanup
from .render_context import RenderContextStateMgr, _DependentPlacement, _PlacementRecovery, _ProjectionFailures
from .resource_ownership import _ResourceOwner
from .slot_call_slot_context import SlotCallSlotContextStateMgr
from .slot_expr_slot_context import SlotExprSlotContextStateMgr
from .subscription_binding import _SubscriptionBinding

if TYPE_CHECKING:
    from ._base import StateMgrBase


def _graph_states(
    root: RenderContextStateMgr, *, current: bool, render_local: bool = False
) -> tuple[StateMgrBase, ...]:
    return _graph_states_many((root,), current=current, render_local=render_local)


def _graph_states_many(
    roots: Iterable[ContextBaseStateMgr], *, current: bool, render_local: bool = False
) -> tuple[StateMgrBase, ...]:
    return _graph_states_counted(roots, current=current, render_local=render_local)[0]


def _graph_states_counted(
    roots: Iterable[ContextBaseStateMgr], *, current: bool, render_local: bool = False
) -> tuple[tuple[StateMgrBase, ...], int]:
    """Walk ``roots`` in order; also return how many states the first root reached."""
    states: list[StateMgrBase] = []
    first_count: int | None = None
    visited: set[int] = set()

    def visit(state: Any) -> None:
        if (
            render_local
            and isinstance(state, RenderContextStateMgr)
            and state is not root
        ):
            return
        if id(state) in visited:
            return
        visited.add(id(state))
        states.append(state)
        if isinstance(state, ContextBaseStateMgr):
            facade = state.current if current else state
            for child in facade.children_state.values():
                visit(child)
        if isinstance(state, ComponentCallSlotContextStateMgr):
            facade = state.current if current else state
            nested = facade._child_context_state_mgr
            if nested is not None:
                visit(nested)

    # Nested roots overlap. Share visitation only within this traversal/view;
    # later staging and publication can change which descendants are reachable.
    for root in roots:
        visit(root)
        if first_count is None:
            first_count = len(states)
    return tuple(states), first_count or 0


def _require_fresh_render_root(root: RenderContextStateMgr) -> None:
    if (
        type(root) is not PUBLIC_CONTEXTS.render_context
        or root.owner is not root
        or root._scheduler_root_state_mgr is not root
        or root._owner_slot_state_mgr is not None
    ):
        raise RuntimeError(
            "a render completion requires an exact scheduler root: "
            "a RenderContext (not a subclass) with no owner slot"
        )
    if (
        root._slots_by_id
        or root.children_state
        or root._mounted_callback is not None
        or root._transaction_manager.active_transaction_for(PASS_TX_KEY) is not None
        or _completion_of(root) is not None
        or getattr(root, "_has_entered_pass", False)
    ):
        raise RuntimeError("a render completion requires a fresh, unmounted graph")


class _EffectDeliveryResource(Protocol):
    cleanup_failure: BaseException | None

    def start(self) -> None: ...


@dataclass(frozen=True, slots=True)
class _KeyedLoopExecution:
    completion: _RenderCompletion
    owner: _RenderAttempt

    def require_active(self) -> None:
        self.owner._require_open()
        self.owner._require_identity()
        if self.completion.active is not self.owner or self.completion._completing:
            raise RuntimeError("original keyed-loop render is no longer active")

    @contextmanager
    def scope(self, context: ContextBaseStateMgr) -> Iterator[_LocalRenderScope]:
        self.require_active()
        if self.owner.is_scope_active(context):
            self.completion.reject("recursive keyed-loop iteration is not admitted")
        # No attempt_scope across a suspended yield: the outer owner must still
        # finish, aborting any unexited loop rather than deferring publication.
        with self.owner.scope(
            context,
            manager=context._transaction_manager,
            on_enter=lambda: self.completion._enter_context(context),
            on_exit=context._end_field_only_pass,
            on_abort=context._abort_field_only_pass,
        ) as scope:
            yield scope


@dataclass(eq=False, slots=True)
class _CompletionSnapshots:
    """Views shared by the phases of one completion.

    The accepted (current) view cannot change until publication, and staging
    only edits contexts that already left the candidate graph, so each result
    is computed once before publication (or once after it).
    """

    accepted: tuple[StateMgrBase, ...] | None = None
    published: tuple[StateMgrBase, ...] | None = None
    removed: tuple[StateMgrBase, ...] | None = None
    paths: dict[tuple[bool, int], tuple[int, ...]] = field(default_factory=dict)
    child_indexes: dict[tuple[bool, int], dict[int, int]] = field(default_factory=dict)
    reachable: dict[tuple[bool, int], bool] = field(default_factory=dict)


_SLOT_CALL_HANDLER_TYPES: tuple[type[Any], ...] = (
    SlotValueHandler,
    ExternalStoreHandler,
    UseEffectHandler,
    UseEffectAsyncHandler,
    PyrolyzeMountAdvertisementHandler,
)


def _admitted_slot_types() -> frozenset[type[Any]]:
    public = PUBLIC_CONTEXTS
    return frozenset(
        {
            public.slot_context,
            public.leaf,
            public.component_call,
            public.event_handler,
            public.slot_call,
            public.container,
            public.slot_expr,
            public.app_context_override,
            public.directive,
            public.keyed_loop,
            public.loop_item,
        }
    )


@dataclass(eq=False, slots=True, weakref_slot=True)
class _RenderCompletion:
    # Read by an integration golden that pins the absence of separate
    # invalidation bookkeeping; notifications are tracked by revisions.
    _invalidated_states: ClassVar[MappingProxyType[int, Any]] = MappingProxyType({})

    root: RenderContextStateMgr
    active: _RenderAttempt | None = field(default=None, init=False)
    last: _RenderAttempt | None = field(default=None, init=False)
    contexts: list[ContextBaseStateMgr] = field(default_factory=list, init=False)
    render_roots: list[RenderContextStateMgr] = field(default_factory=list, init=False)
    _completing: bool = field(default=False, init=False)
    _in_completion: bool = field(default=False, init=False)
    # Last error reported by a post-outcome action (effect setup/cleanup, store
    # subscribe/unsubscribe, post-commit callback, retirement). Diagnostic only:
    # it is raised once by the completion that observed it and does not block
    # the next render, because publication/rollback is already known (RT-4, D1).
    _cleanup_failure: BaseException | None = field(default=None, init=False)
    # Set only when the completion's own finalization (generation, field pass
    # clearing, registry) failed, so graph state is uncertain. Blocks reuse.
    _quarantine_cause: BaseException | None = field(default=None, init=False)
    _execution_depth: int = field(default=0, init=False)
    _completion_requested: bool = field(default=False, init=False)
    _slot_types: frozenset[type[Any]] | None = field(default=None, init=False)
    owned_handler_passes: list[ComponentCallSlotContextStateMgr] = field(
        default_factory=list, init=False
    )
    _new_resource_owners: dict[int, _ResourceOwner] = field(
        default_factory=dict, init=False
    )
    _resource_cleanup_errors: list[BaseException] = field(
        default_factory=list, init=False
    )
    _expression_states: dict[int, SlotExprSlotContextStateMgr] = field(
        default_factory=dict, init=False
    )
    _expression_collections: dict[int, _CallSiteCollection] = field(
        default_factory=dict, init=False
    )
    _evaluating_states: set[int] = field(default_factory=set, init=False)
    _expression_resource_bindings: dict[int, _ExpressionResourceCallSiteBinding] = (
        field(default_factory=dict, init=False)
    )
    _notification_hosts: dict[int, _ExpressionResourceHost] = field(
        default_factory=dict, init=False
    )
    _child_roots: dict[int, RenderContextStateMgr] = field(
        default_factory=dict, init=False
    )
    _overrides: dict[int, AppContextOverrideSlotContextStateMgr] = field(
        default_factory=dict, init=False
    )
    _callbacks: list[tuple[ContextBaseStateMgr, Callable[[], None]]] = field(
        default_factory=list, init=False
    )
    _publication_ready: bool = field(default=False, init=False)
    _authored_mount_plans: dict[str, tuple[tuple[SlotSelector, ...] | None, ...]] = field(
        default_factory=dict, init=False
    )
    # Rejected capacity belongs to the host, even when a clean intermediate
    # call keeps the blocked child out of the next parent traversal.
    _capacity_waiters: dict[RenderContextStateMgr, frozenset[AttachmentKey]] = field(
        default_factory=dict, init=False
    )
    _override_paths: list[StateMgrBase] = field(default_factory=list, init=False)
    _override_reads: set[int] = field(default_factory=set, init=False)
    _authored_projections: dict[int, ContextBaseStateMgr] = field(default_factory=dict, init=False)
    authored_hosts: dict[int, ContextBaseStateMgr | None] = field(default_factory=dict, init=False)
    authored_invocations_seen: bool = field(default=False, init=False)
    _projecting_authored: ContextBaseStateMgr | None = field(default=None, init=False)
    _snapshots: _CompletionSnapshots = field(
        default_factory=_CompletionSnapshots, init=False
    )
    # What the active render touched. The completion works from these instead
    # of walking the whole graph, so its cost follows the rendered subtree.
    _membership_changed: dict[int, Any] = field(default_factory=dict, init=False)
    _new_states: dict[int, Any] = field(default_factory=dict, init=False)
    _selected_slot_calls: dict[int, SlotCallSlotContextStateMgr] = field(
        default_factory=dict, init=False
    )
    _evaluated_expressions: dict[int, SlotExprSlotContextStateMgr] = field(
        default_factory=dict, init=False
    )
    # Every override context in the graph (including unpublished candidates).
    _override_registry: dict[int, AppContextOverrideSlotContextStateMgr] = field(
        default_factory=dict, init=False
    )
    # An effect whose replaced resource failed cleanup does not start in that
    # completion; the next completion re-scans the whole graph to start it.
    _effects_full_scan: bool = field(default=False, init=False)
    _expression_effects_full_scan: bool = field(default=False, init=False)

    # ----------------------------------------------------------------- admission

    def reject(self, message: str, *, cause: BaseException | None = None) -> None:
        error = RuntimeError(message)
        error.__cause__ = cause
        if self.active is not None:
            self.active.fail(error)
        raise error

    def require_slot_type(self, slot_type: type[Any]) -> None:
        slot_types = self._slot_types
        if slot_types is None:
            slot_types = self._slot_types = _admitted_slot_types()
        if slot_type not in slot_types:
            self.reject(f"{slot_type.__name__} cannot be used as a render slot")

    def require_slot_call_result(self, result: Any) -> SlotCallSemanticsHandler:
        handler = select_slot_call_handler(result)
        if type(handler) not in _SLOT_CALL_HANDLER_TYPES:
            self.reject("external resource slot-call result is not admitted")
        return handler

    def require_expression_handler(self, handler: SlotCallSemanticsHandler) -> None:
        if type(handler) not in _SLOT_CALL_HANDLER_TYPES:
            self.reject("resource expression results are not admitted")

    def require_resource_owner(self) -> None:
        if self.active is None or self._completing:
            self.reject("resource selection requires an active render")
        self.active._require_open()
        self.active._require_identity()

    def require_retirement_allowed(self, context: Any) -> None:
        self.require_resource_owner()
        if _completion_of(context) is not self:
            self.reject("component retirement belongs to a different render")

    def require_attachment(
        self, parent: ContextBaseStateMgr, render: RenderContextStateMgr, slot_id: Any
    ) -> None:
        if self.active is None:
            self.reject("slot construction requires an active render execution")
        self.active._require_open()
        self.active._require_identity()
        if (
            slot_id in parent.children_state
            or slot_id in parent.current.children_state
            or slot_id in render._slots_by_id
        ):
            self.reject(f"slot {slot_id!r} already exists in this render")

    def require_container_host(self, host: object) -> None:
        self.require_resource_owner()
        if type(host) is not _DirectiveCallHandle:
            self.reject("mount helpers must return the runtime's directive scope")

    def note_render_root(self, render: RenderContextStateMgr) -> None:
        if self.active is not None and render not in self.render_roots:
            self.render_roots.append(render)

    def note_membership_change(self, state: Any) -> None:
        if self.active is not None:
            self._membership_changed.setdefault(id(state), state)

    def note_new_state(self, state: Any) -> None:
        if self.active is not None:
            self._new_states.setdefault(id(state), state)
            if isinstance(state, AppContextOverrideSlotContextStateMgr):
                self._override_registry.setdefault(id(state), state)

    def note_slot_call_selection(self, state: SlotCallSlotContextStateMgr) -> None:
        self._selected_slot_calls.setdefault(id(state), state)

    def note_owned_event_handler_pass(
        self, context: ComponentCallSlotContextStateMgr
    ) -> None:
        if self.active is None or self._completing:
            self.reject("owned-handler selection requires an active render execution")
        self.active._require_open()
        self.active._require_identity()
        if context not in self.owned_handler_passes:
            self.owned_handler_passes.append(context)

    # ------------------------------------------------------------ render scopes

    def _start(self) -> None:
        if self._completing:
            self.reject("render completion is in progress")
        # Quarantine only when the previous outcome is uncertain: its publication
        # evidence is missing/incoherent, or completion bookkeeping failed. Errors
        # from effects, subscriptions and callbacks after a known outcome were
        # already raised once and leave the root reusable.
        if self._quarantine_cause is not None:
            self.reject(
                "render completion is not ready for reuse",
                cause=self._quarantine_cause,
            )
        if self.last is not None and not self.last.reuse_ready:
            self.reject(
                "render completion is not ready for reuse",
                cause=self.last.first_failure,
            )
        tracker = self.root.get_app_context(self.root._generation_tracker_key)
        if tracker.active_generation_id is not None:
            self.reject("render generation is already active")
        owner = _RenderAttempt.start(self.root._transaction_manager, PASS_TX_KEY)
        self.active = owner
        self.contexts = []
        self.render_roots = [self.root]
        self._execution_depth = 0
        self._completion_requested = False
        self._publication_ready = False
        self._authored_mount_plans.clear()
        self.authored_hosts.clear()
        try:
            tracker.begin()
        except BaseException as error:
            owner.fail(error)
            self._complete(error)
            raise

    @contextmanager
    def attempt_scope(self, *, recovery: _PlacementRecovery | None = None) -> Iterator[None]:
        outer = self.active is None
        if outer:
            self._start()
        elif self._completing:
            self.reject("render completion is in progress")
        assert self.active is not None
        owner = self.active
        error: BaseException | None = None
        self._execution_depth += 1
        try:
            owner._require_open()
            owner._require_identity()
            yield
            # Recovery probes and surviving groups must see the same moves
            # as ordinary attempts before comparing and validating placements.
            if outer and self._capacity_waiters and owner.first_failure is None:
                self._reconsider_capacity(recovery)
        except BaseException as caught:
            error = caught
            owner.fail(caught)
            raise
        finally:
            if outer:
                self._completion_requested = True
            self._execution_depth -= 1
            if self._execution_depth == 0 and self._completion_requested:
                self._complete(error, recovery=recovery)

    @contextmanager
    def pass_scope(self, context: ContextBaseStateMgr) -> Iterator[None]:
        _nearest_render_state(context)._require_owned_render()
        with self.attempt_scope():
            if context.is_scope_active():
                scope = getattr(context, "_field_only_local_scope", None)
                if scope is not None:
                    scope._require_active()
                yield
                return
            assert self.active is not None
            scope = self.active.scope(
                context,
                manager=context._transaction_manager,
                on_enter=lambda: self._enter_context(context),
                on_exit=context._end_field_only_pass,
                on_abort=context._abort_field_only_pass,
            )
            try:
                with scope:
                    context._field_only_local_scope = scope
                    context._field_only_outer_pass = False
                    yield
            finally:
                context._field_only_local_scope = None
                context._field_only_outer_pass = False

    def _enter_context(self, context: ContextBaseStateMgr) -> None:
        if context not in self.contexts:
            self.contexts.append(context)
        context._begin_field_only_pass()

    def begin_pass(self, context: ContextBaseStateMgr) -> None:
        _nearest_render_state(context)._require_owned_render()
        outer = self.active is None
        if outer:
            self._start()
        elif self._completing:
            self.reject("render completion is in progress")
        assert self.active is not None
        owner = self.active
        try:
            scope = owner.begin_scope(
                context,
                manager=context._transaction_manager,
                on_enter=lambda: self._enter_context(context),
                on_exit=context._end_field_only_pass,
                on_abort=context._abort_field_only_pass,
            )
        except BaseException as error:
            if outer:
                self._complete(error)
            raise
        context._field_only_local_scope = scope
        context._field_only_outer_pass = outer

    def finish_pass(
        self, context: ContextBaseStateMgr, error: BaseException | None = None
    ) -> None:
        scope: _LocalRenderScope | None = getattr(
            context, "_field_only_local_scope", None
        )
        if scope is None:
            self.reject("local render scope is not active")
        scope._require_active()
        outer = context._field_only_outer_pass
        caught: BaseException | None = error
        try:
            if error is None:
                scope.finish()
            else:
                scope.abort(error)
        except BaseException as failure:
            caught = failure
            raise
        finally:
            context._field_only_local_scope = None
            context._field_only_outer_pass = False
            if outer:
                self._completion_requested = True
                if self._execution_depth == 0:
                    self._complete(caught)

    # -------------------------------------------------------- slot-call results

    def bind_slot_call_result(
        self,
        handler: SlotCallSemanticsHandler,
        host: Any,
        result: Any,
        previous: SlotCallBinding | None,
    ) -> SlotCallBinding:
        if type(handler) is PyrolyzeMountAdvertisementHandler:
            return _MountAdvertisementBinding.bind(
                self, host, cast(PyrolyzeMountAdvertisementRequest, result)
            )
        if type(handler) is UseEffectAsyncHandler:
            return _AsyncEffectBinding.bind(
                self, host, cast(UseEffectAsyncRequest, result), previous
            )
        if type(handler) is UseEffectHandler:
            return _EffectBinding.bind(self, cast(UseEffectRequest, result), previous)
        self.require_resource_owner()
        if type(handler) is ExternalStoreHandler:
            return _SubscriptionBinding.bind(
                self, host, cast(ExternalStoreRef[Any], result), previous
            )
        detached = (
            SlotValueBinding(previous.exposed_value())
            if type(previous) is SlotValueBinding
            else None
        )
        return handler.bind(host, result, detached)

    def refresh_slot_call_selection(
        self,
        binding: SlotCallBinding,
    ) -> tuple[SlotCallBinding, bool] | None:
        if type(binding) is _SubscriptionBinding:
            return binding.refreshed(self)
        return None

    def resource_for(self, binding: SlotCallBinding) -> RefCountedBindingBase | None:
        if type(binding) in (_AsyncEffectBinding, _EffectBinding, _SubscriptionBinding):
            return binding.resource
        return None

    def delivery_resource_for(
        self, binding: SlotCallBinding | None
    ) -> _EffectDeliveryResource | None:
        if type(binding) in (_AsyncEffectBinding, _EffectBinding):
            return binding.resource
        return None

    def resource_owner_for(
        self, binding: SlotCallBinding, previous: BindingBase | None
    ) -> BindingBase | None:
        resource = self.resource_for(binding)
        if resource is None:
            return None
        if type(previous) is _ResourceOwner and previous.resource is resource:
            return previous
        return self._new_resource_owners[id(resource)]

    def discard_unstaged_selection(self, binding: SlotCallBinding, state: Any) -> None:
        resource = self.resource_for(binding)
        if resource is None:
            return
        owner = self._new_resource_owners.get(id(resource))
        if (
            owner is None
            or owner is state.current._binding_owner
            or owner is state._binding_owner
        ):
            return
        # A comparison/projection can lose the original token before any field
        # owns this wrapper. Its cleanup is safe even with unknown publication;
        # do not release a wrapper that made it into current or working storage.
        self.release_resource(owner)
        self._new_resource_owners.pop(id(resource))

    def note_new_resource(self, owner: _ResourceOwner) -> None:
        assert owner.resource is not None
        self._new_resource_owners[id(owner.resource)] = owner

    def release_resource(self, owner: _ResourceOwner) -> None:
        completing = self._completing
        self._completing = True
        try:
            owner.release()
        finally:
            self._completing = completing

    def note_resource_cleanup_error(self, error: BaseException) -> None:
        self._resource_cleanup_errors.append(error)
        self._cleanup_failure = error

    def enqueue_post_commit(
        self, source: ContextBaseStateMgr, callback: Callable[[], None]
    ) -> None:
        self.require_resource_owner()
        self._callbacks.append((source, callback))

    # ------------------------------------------------------- mount advertisements

    def _advertisements_for(
        self,
        render: RenderContextStateMgr,
        *,
        current: bool,
        states: Iterable[Any] | None = None,
    ) -> dict[Any, PyrolyzeMountAdvertisement]:
        if states is None:
            states = _graph_states(render, current=current, render_local=True)
        states = tuple(states)
        entries: dict[Any, PyrolyzeMountAdvertisement] = {}
        for state in states:
            if (
                not isinstance(state, SlotCallSlotContextStateMgr)
                or state._render_context_state_mgr is not render
            ):
                continue
            facade = state.current if current else state
            binding = facade._invocation.binding
            if type(binding) is _MountAdvertisementBinding:
                entries[state.current_slot_id()] = binding.advertisement
        # Expression advertisements use scoped keys so separate expression
        # collections cannot overwrite each other.
        for state in states:
            if (
                not isinstance(state, SlotExprSlotContextStateMgr)
                or state._render_context_state_mgr is not render
            ):
                continue
            context = state._call_site_context_manager._pass_context
            collection = context.current.contexts if current else context.contexts
            for slot_id, call_site in collection.contexts.items():
                wrapped = call_site.binding
                if (
                    wrapped is not None
                    and type(wrapped.binding) is _MountAdvertisementBinding
                ):
                    entries[SlotIdPath((state.current_slot_id(), slot_id))] = (
                        wrapped.binding.advertisement
                    )
        return entries

    def committed_mount_advertisements(
        self, render: RenderContextStateMgr
    ) -> tuple[PyrolyzeMountAdvertisement, ...]:
        return tuple(self._advertisements_for(render, current=True).values())

    # -------------------------------------------------------------- expressions

    def expression_execution(
        self, state: SlotExprSlotContextStateMgr
    ) -> _ExpressionExecution:
        self.require_resource_owner()
        manager = state._call_site_context_manager
        if manager._owns_transaction:
            if manager.iter_current() or manager._active_transaction is not None:
                self.reject("cannot adopt an existing independent expression pass")
            context = RenderCallSitePassContext(
                transaction_manager=state._transaction_manager
            )
            manager = CallSiteContextManager._for_render_pass(
                context, state._transaction_manager, PASS_TX_KEY
            )
            state._call_site_context_manager = manager
        self._expression_states[id(state)] = state
        self._evaluated_expressions.setdefault(id(state), state)
        self.remember_collections(state)
        assert self.active is not None
        return _ExpressionExecution(self, state, self.active)

    def remember_collections(self, state: SlotExprSlotContextStateMgr) -> None:
        context = state._call_site_context_manager._pass_context
        for collection in (context.current.contexts, context.contexts):
            self._expression_collections[id(collection)] = collection

    def _expression_effects(
        self, states: Iterable[Any]
    ) -> Iterator[tuple[tuple[int, Any], _EffectDeliveryResource]]:
        for state in states:
            if not isinstance(state, SlotExprSlotContextStateMgr):
                continue
            collection = state._call_site_context_manager._pass_context.current.contexts
            for slot_id, context in collection.contexts.items():
                wrapped = context.binding
                if wrapped is None:
                    continue
                resource = self.delivery_resource_for(wrapped.binding)
                if resource is not None:
                    yield (id(state), slot_id), resource

    # ------------------------------------------------- keyed loops and containers

    def keyed_loop(
        self,
        context: ContextBaseStateMgr,
        slot_id: Any,
        values: Any,
        key_fn: Callable[[Any], Any],
    ) -> _KeyedLoopIterable[Any]:
        self.require_resource_owner()
        assert self.active is not None
        owner = self.active
        with self.attempt_scope():
            raw_values, _ = _unwrap(values)
            normalized = tuple(raw_values)
            owner._require_open()
            owner._require_identity()
            slot = context.ensure_slot(slot_id, PUBLIC_CONTEXTS.keyed_loop)
            owner._require_identity()
            return _KeyedLoopIterable(
                owner_state_mgr=slot,
                values=normalized,
                key_fn=key_fn,
                execution=_KeyedLoopExecution(self, owner),
            )

    def _require_original(self, owner: _RenderAttempt) -> None:
        owner._require_open()
        owner._require_identity()
        if self.active is not owner or self._completing:
            error = RuntimeError("original container render is no longer active")
            owner.fail(error)
            raise error

    @contextmanager
    def _scope_handle(
        self, owner: _RenderAttempt, handle: AbstractContextManager[Any]
    ) -> Iterator[Any]:
        # Check before attempt_scope: a stale handle must not start a new render.
        self._require_original(owner)
        with self.attempt_scope():
            with handle as slot:
                self._require_original(owner)
                yield slot
                self._require_original(owner)

    def container_call(
        self,
        context: ContextBaseStateMgr,
        slot_id: Any,
        container_fn: Callable[..., Any],
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
        *,
        dirty_state: Any,
        param_names: tuple[str, ...] | None,
        args_dirty: tuple[Any, ...] | None,
        kwargs_dirty: dict[str, Any] | None,
    ) -> AbstractContextManager[Any] | None:
        self.require_resource_owner()
        assert self.active is not None
        owner = self.active
        with self.attempt_scope():
            site = _RuntimeCallSite(context.resolve_slot_id(slot_id), context)
            self._require_original(owner)
            func, raw_args, raw_kwargs, metadata = _resolve_runtime_site_call(
                site, container_fn, args, kwargs
            )
            self._require_original(owner)
            if func is None:
                context.omit_resolved_slot(site.slot_id)
                return None
            handle: (
                _ContainerCallHandle
                | _MountContainerCallHandle
                | _NativeContainerCallHandle
                | _PyrolyzeContainerCallHandle
            )
            mount_param = _container_runtime_context_param_name(func)
            if mount_param is not None:
                handle = _MountContainerCallHandle(
                    slot=None,
                    container_fn=func,
                    args=raw_args,
                    kwargs=raw_kwargs,
                    context_param=mount_param,
                )
                slot_type = PUBLIC_CONTEXTS.directive
            else:
                component, receiver = _component_call_key(func)
                runtime_func = _resolve_runtime_component_func(
                    getattr(component, "_func", None)
                )
                if component is not None and runtime_func is not None:
                    handle = _PyrolyzeContainerCallHandle(
                        slot=None,
                        component_name=component.name,
                        authored=getattr(getattr(func, "__func__", func), "_pyrolyze_direct_widget", None) is None,
                        runtime_func=runtime_func,
                        bound_receiver=receiver,
                        args=raw_args,
                        kwargs=raw_kwargs,
                        dirty_state=dirty_state or _clean_dirty_state(None),
                        param_names=tuple(getattr(component, "param_names", ())),
                        dynamic_param_names=param_names,
                        dynamic_args_dirty=args_dirty,
                        dynamic_kwargs_dirty=kwargs_dirty,
                        packed_kwargs=bool(getattr(component, "packed_kwargs", False)),
                        packed_kwarg_param_names=tuple(
                            getattr(component, "packed_kwarg_param_names", ())
                        ),
                    )
                else:
                    native_param = _native_context_param_name(func)
                    if native_param is None:
                        handle = _ContainerCallHandle(
                            slot=None,
                            container_fn=func,
                            args=raw_args,
                            kwargs=raw_kwargs,
                            require_original=lambda: self._require_original(owner),
                        )
                    else:
                        handle = _NativeContainerCallHandle(
                            slot=None,
                            container_fn=func,
                            args=raw_args,
                            kwargs=raw_kwargs,
                            context_param=native_param,
                        )
                slot_type = PUBLIC_CONTEXTS.container
            self._require_original(owner)
            slot = context.ensure_resolved_slot(site.slot_id, slot_type)
            self._require_original(owner)
            slot._site_metadata = metadata
            handle.slot = slot
            return self._scope_handle(owner, handle)

    # ------------------------------------------------------------- graph views

    def _reachable(self, state: Any, *, current: bool) -> bool:
        """Whether ``state`` hangs off the scheduler root in the given view."""
        root = self.root
        if not self._in_completion:
            while state is not root:
                if isinstance(state, RenderContextStateMgr):
                    owner = state._owner_slot_state_mgr
                    if owner is None:
                        return False
                    view = owner.current if current else owner
                    if view._child_context_state_mgr is not state:
                        return False
                    state = owner
                else:
                    parent = state._parent_state_mgr
                    if not isinstance(parent, ContextBaseStateMgr):
                        return False
                    view = parent.current if current else parent
                    if view.children_state.get(state._slot_id) is not state:
                        return False
                    state = parent
            return True

        cache = self._snapshots.reachable
        chain: list[int] = []
        outcome = True
        while state is not root:
            state_id = id(state)
            cached = cache.get((current, state_id))
            if cached is not None:
                outcome = cached
                break
            chain.append(state_id)
            if isinstance(state, RenderContextStateMgr):
                owner = state._owner_slot_state_mgr
                if owner is None:
                    outcome = False
                    break
                view = owner.current if current else owner
                if view._child_context_state_mgr is not state:
                    outcome = False
                    break
                state = owner
            else:
                parent = state._parent_state_mgr
                if not isinstance(parent, ContextBaseStateMgr):
                    outcome = False
                    break
                view = parent.current if current else parent
                if view.children_state.get(state._slot_id) is not state:
                    outcome = False
                    break
                state = parent
        for visited_id in chain:
            cache[(current, visited_id)] = outcome
        return outcome

    def _child_index(self, parent: ContextBaseStateMgr, *, current: bool) -> dict[int, int]:
        indexes = self._snapshots.child_indexes
        key = (current, id(parent))
        index = indexes.get(key)
        if index is None:
            view = parent.current if current else parent
            index = indexes[key] = {
                id(child): position
                for position, child in enumerate(view.children_state.values())
            }
        return index

    def _graph_path(self, state: Any, *, current: bool) -> tuple[int, ...] | None:
        """Position of ``state`` in a depth-first walk of one view, or None."""
        paths = self._snapshots.paths
        chain: list[tuple[Any, int]] = []
        while state is not self.root:
            cached = paths.get((current, id(state)))
            if cached is not None:
                break
            if isinstance(state, RenderContextStateMgr):
                owner = state._owner_slot_state_mgr
                if owner is None:
                    return None
                view = owner.current if current else owner
                if view._child_context_state_mgr is not state:
                    return None
                # The walk visits a component's own children before its render.
                chain.append((state, len(view.children_state)))
                state = owner
            else:
                parent = state._parent_state_mgr
                if not isinstance(parent, ContextBaseStateMgr):
                    return None
                position = self._child_index(parent, current=current).get(id(state))
                if position is None:
                    return None
                chain.append((state, position))
                state = parent
        path = () if state is self.root else paths[(current, id(state))]
        for node, position in reversed(chain):
            path = path + (position,)
            paths[(current, id(node))] = path
        return path

    def _in_graph_order(self, states: Iterable[Any]) -> list[Any]:
        """Order states as one walk of the accepted view, then of the candidate."""
        ordered = list(states)
        if len(ordered) < 2:
            return ordered

        def key(item: tuple[int, Any]) -> tuple[int, tuple[int, ...]]:
            sequence, state = item
            path = self._graph_path(state, current=True)
            if path is not None:
                return (0, path)
            path = self._graph_path(state, current=False)
            if path is not None:
                return (1, path)
            return (2, (sequence,))

        return [state for _, state in sorted(enumerate(ordered), key=key)]

    def _touched_parents(self) -> dict[int, Any]:
        """Contexts whose children or component selection this render rewrote."""
        parents: dict[int, Any] = {}
        for context in self.contexts:
            parents.setdefault(id(context), context)
        for context in self.owned_handler_passes:
            parents.setdefault(id(context), context)
        parents.update(self._membership_changed)
        return parents

    def _removed_states(self) -> tuple[StateMgrBase, ...]:
        """States the candidate graph drops, in accepted-graph walk order.

        A context's parent never changes, so a context leaves the graph only
        when a touched parent drops it; its whole accepted subtree leaves with
        it. New contexts that did not make it into the candidate graph, and
        render roots that are not attached, are included too.
        """
        snapshots = self._snapshots
        if snapshots.removed is not None:
            return snapshots.removed
        dropped: list[tuple[Any, int, Any]] = []
        for parent in self._touched_parents().values():
            if not self._reachable(parent, current=True):
                # Either new (nothing accepted below it) or under a dropped
                # ancestor whose accepted subtree is collected below.
                continue
            accepted_children: tuple[Any, ...] = ()
            if isinstance(parent, ContextBaseStateMgr):
                accepted_children = tuple(parent.current.children_state.values())
                kept = {id(child) for child in parent.children_state.values()}
                for position, child in enumerate(accepted_children):
                    if id(child) not in kept:
                        dropped.append((parent, position, child))
            if isinstance(parent, ComponentCallSlotContextStateMgr):
                nested = parent.current._child_context_state_mgr
                if nested is not None and parent._child_context_state_mgr is not nested:
                    dropped.append((parent, len(accepted_children), nested))
        if len({id(parent) for parent, _, _ in dropped}) > 1:
            dropped.sort(
                key=lambda entry: (
                    self._graph_path(entry[0], current=True) or ()
                )
                + (entry[1],)
            )
        removed: list[Any] = []
        visited: set[int] = set()

        def collect(state: Any, check: bool) -> None:
            if id(state) in visited:
                return
            visited.add(id(state))
            if not check or not self._reachable(state, current=False):
                removed.append(state)
            if isinstance(state, ContextBaseStateMgr):
                for child in state.current.children_state.values():
                    collect(child, check)
            if isinstance(state, ComponentCallSlotContextStateMgr):
                nested = state.current._child_context_state_mgr
                if nested is not None:
                    collect(nested, check)

        for _, _, child in dropped:
            if id(child) not in visited and not self._reachable(child, current=False):
                collect(child, False)
        for render in self.render_roots:
            if render is not self.root and not self._reachable(render, current=True):
                collect(render, True)
        for state in self._new_states.values():
            if id(state) not in visited:
                visited.add(id(state))
                if not self._reachable(state, current=False):
                    removed.append(state)
        snapshots.removed = tuple(removed)
        return snapshots.removed

    def _affected_renders(self) -> list[RenderContextStateMgr]:
        """Renders whose local membership this render may have changed."""
        renders: dict[int, RenderContextStateMgr] = {}
        for render in self.render_roots:
            # The root is always listed; it counts only when touched below.
            if render is not self.root:
                renders.setdefault(id(render), render)
        for context in self._touched_parents().values():
            render = _nearest_render_state(context)
            renders.setdefault(id(render), render)
        return list(renders.values())

    def _accepted_root_states(self) -> tuple[StateMgrBase, ...]:
        """The whole accepted graph; used only by the full effect re-scan."""
        snapshots = self._snapshots
        if snapshots.accepted is None:
            snapshots.accepted = _graph_states(self.root, current=True)
        return snapshots.accepted

    def _published_states(self) -> tuple[StateMgrBase, ...]:
        """The whole published graph; used only by the full effect re-scan."""
        snapshots = self._snapshots
        if snapshots.published is None:
            snapshots.published = _graph_states(self.root, current=True)
        return snapshots.published

    @staticmethod
    def _subscriptions(roots: Iterable[ContextBaseStateMgr]) -> Iterator[tuple[StateMgrBase, _SubscriptionBinding]]:
        for state in _graph_states_many(roots, current=True):
            if isinstance(state, SlotCallSlotContextStateMgr):
                bindings = (state._binding,)
            elif isinstance(state, SlotExprSlotContextStateMgr):
                bindings = (
                    context.binding.binding
                    for context in state._call_site_context_manager.iter_current()
                    if context.binding is not None
                )
            else:
                continue
            for binding in bindings:
                if type(binding) is _SubscriptionBinding:
                    yield state, binding

    def prepare_override_readers(self, scope: ContextBaseStateMgr, changed: set[object]) -> None:
        """Read changed overrides before validating the proposed native layout."""
        if not self.root.has_app_context(AUTHORED_MOUNT_ENGINE):
            return
        for state, binding in self._subscriptions((scope,)):
            if not isinstance(binding.ref.get, _OverrideRead) or not binding.ref.get.source.depends_on(changed):
                continue
            self._override_reads.add(id(binding))
            # Revisit the path through otherwise skippable calls. This is
            # candidate work, never a published notification or retry request.
            while state is not None and state is not scope:
                if state._candidate_read:
                    break
                self._override_paths.append(state)
                state._candidate_read = True
                state = state._parent_state_mgr or getattr(state, "_owner_slot_state_mgr", None)

    def existing_render_inputs(
        self, roots: Iterable[RenderContextStateMgr],
    ) -> Iterator[tuple[object, Callable[[], object]]]:
        for _, binding in self._subscriptions(roots):
            if not isinstance(binding.ref.get, _OverrideRead):
                read = (
                    binding.ref.get if binding.resource.revision != binding.revision
                    else lambda binding=binding: binding.value
                )
                yield binding.resource, read

    # --------------------------------------------------------------- completion

    def defer_authored_projection(self, context: ContextBaseStateMgr) -> bool:
        self.authored_invocations_seen = True
        self.root._scheduler.remember_covered = True
        if context is self._projecting_authored:
            return False
        self._authored_projections[id(context)] = context
        return True

    def record_capacity_rejection(
        self, child: RenderContextStateMgr, error: AuthoredMountError,
        claims: frozenset[AttachmentKey] | None,
    ) -> None:
        self._capacity_waiters.pop(child, None)
        failed = error.native_roles
        if failed is None or not isinstance(error.__cause__, NativeCapacityError):
            return
        host = enclosing_native_host(child)
        if host is None or host._accepted_native_root() is not failed.host:
            return
        roles = failed.roles if claims is None else failed.roles & claims
        if roles:
            self._capacity_waiters[child] = roles

    def release_capacity_waiter(self, child: RenderContextStateMgr) -> None:
        self._capacity_waiters.pop(child, None)

    def _reconsider_capacity(self, recovery: _PlacementRecovery | None) -> None:
        # Resolve the proposed hosts after all siblings ran. Admit affected
        # children together before final validation, once each per attempt.
        engine = self.root.get_app_context(AUTHORED_MOUNT_ENGINE)
        # One admitted move may free the next destination. Removing each
        # admitted child bounds the loop even for cyclic exchanges.
        remaining = self._capacity_waiters.copy()
        while remaining:
            self._prepare_authored_projections()
            freed: dict[ContainerSlotContextStateMgr, set[AttachmentKey]] = {}
            affected: list[tuple[RenderContextStateMgr, ContainerSlotContextStateMgr]] = []
            for child, roles in remaining.items():
                if not child._has_unresolved_placement() or not child._invoke_dirty:
                    continue
                host = enclosing_native_host(child)
                if host is None or len(host.ui_state) != 1:
                    continue
                if host not in freed:
                    before = host._accepted_native_root()
                    after = host.ui_state[0]
                    if before is None or before is after or not isinstance(after, UIElement):
                        continue
                    # Replacing an occupant or editing its props leaves the
                    # same capacity. Compare counts per keyed destination.
                    try:
                        old = _attachments_by_role(engine, before)
                        new = _attachments_by_role(engine, after)
                    except (TypeError, ValueError, RuntimeError):
                        # The normal validation pass owns routing diagnostics.
                        continue
                    freed[host] = {
                        key for key, items in old.items() if len(items) > len(new.get(key, ()))
                    }
                if not roles.isdisjoint(freed[host]):
                    affected.append((child, host))
            if not affected:
                break
            for child, host in affected:
                del remaining[child]
                if child._invoke_dirty and self._reachable(child, current=False):
                    self.note_authored_mount_plan("capacity retry", (), host)
                    if recovery is not None:
                        recovery.waiters[child] = child._requested_revision
                    child._run_boundary()

    def _prepare_authored_projections(self) -> None:
        if not self._authored_projections:
            return
        problems = []
        blocked = set()
        while self._authored_projections:
            paths = [
                (path, context)
                for context in self._authored_projections.values()
                if (path := self._graph_path(context, current=False)) is not None
            ]
            self._authored_projections.clear()
            for path, context in sorted(paths, key=lambda pair: len(pair[0]), reverse=True):
                self._authored_projections.pop(id(context), None)
                if path in blocked:
                    continue
                self._projecting_authored = context
                try:
                    context.refresh_committed_ui_from_children()
                except AuthoredMountError as error:
                    # Keep collecting independent placements before rollback.
                    # An enclosing call depends on this missing projection.
                    problems.append((_nearest_render_state(context), error))
                    blocked.update(path[:depth] for depth in range(len(path) + 1))
                finally:
                    self._projecting_authored = None
        if len(problems) == 1:
            raise problems[0][1]
        if problems:
            raise _ProjectionFailures(problems)

    def _complete(
        self, propagating: BaseException | None, *, recovery: _PlacementRecovery | None = None,
    ) -> None:
        self._snapshots = _CompletionSnapshots()
        self._in_completion = True
        try:
            owner = self.active
            assert owner is not None
            preparation_error = None
            if owner.first_failure is None and propagating is None:
                try:
                    self._prepare_authored_projections()
                    self._note_departing_authored_hosts()
                    if recovery is not None:
                        self._validate_recovered_attachments(recovery)
                    if (
                        not self.root._retiring_root and not self._authored_mount_plans
                        and self.authored_invocations_seen
                        and self._invalid_root_count(len(self.root.ui_state))
                        and self._had_authored_application_root()
                    ):
                        self.note_authored_mount_plan("application host", (), None)
                    if self._authored_mount_plans:
                        self._validate_authored_mount_plan()
                except BaseException as error:
                    owner.fail(error)
                    preparation_error = error
            self._complete_post_commit(preparation_error or propagating)
            if preparation_error is not None:
                raise preparation_error
        finally:
            for state in self._override_paths:
                state._candidate_read = False
            self._override_paths.clear()
            self._override_reads.clear()
            self._authored_projections.clear()
            if self._capacity_waiters and owner.published:
                for child in tuple(self._capacity_waiters):
                    if not child._is_installed_boundary() or not child._has_unresolved_placement():
                        del self._capacity_waiters[child]
            self._in_completion = False
            self._snapshots = _CompletionSnapshots()
            self._membership_changed = {}
            self._new_states = {}
            self._selected_slot_calls = {}
            self._evaluated_expressions = {}

    def _validate_recovered_attachments(self, recovery: _PlacementRecovery) -> None:
        engine = self.root.get_app_context(AUTHORED_MOUNT_ENGINE)
        before = self.root.current.ui_state
        after = self.root.ui_state
        if same_attachment_tree(engine, before, after):
            return
        if recovery.rejection is None:
            raise _DependentPlacement
        candidate = disjoint_recovery_roles(engine, recovery.rejection, before, after)
        if candidate is None:
            raise _DependentPlacement
        host, roles = candidate
        if not roles or not roles.issubset(recovery.allowed_roles):
            raise _DependentPlacement(roles)
        try:
            validate_attachments(engine, host)
        except NativeCapacityError as error:
            if recovery.waiters:
                recovery.capture_writers(error)
            raise route_error(", ".join(self._authored_mount_plans) or host.kind, (), error) from error
        except (TypeError, ValueError, RuntimeError) as error:
            raise _DependentPlacement from error

    def _complete_post_commit(self, propagating: BaseException | None) -> None:
        # Post-commit callbacks run last and observe only the accepted graph.
        assert self.active is not None
        owner = self.active
        self._publication_ready = False
        callbacks = tuple(self._callbacks)
        failure: BaseException | None = None
        try:
            self._complete_overrides(propagating)
        except BaseException as error:
            failure = error
        errors: list[BaseException] = []
        self._completing = True
        try:
            if owner.published is False or self._publication_ready:
                self._callbacks.clear()
            if self._publication_ready:
                # Resource retirement/setup has drained; callbacks observe the
                # accepted graph/generation, never local or failed candidates.
                for source, callback in callbacks:
                    if not self._reachable(source, current=True):
                        continue
                    try:
                        callback()
                    except BaseException as error:
                        errors.append(error)
                        self._cleanup_failure = error
        finally:
            self._completing = False
        # Unknown publication keeps the captured list as quarantined evidence.
        if errors:
            primary = failure if failure is not None else propagating
            if primary is not None:
                _raise_with_cleanup(primary, errors)
            if len(errors) == 1:
                raise errors[0]
            raise BaseExceptionGroup("post-commit delivery failed", errors)
        if failure is not None:
            raise failure

    def _complete_overrides(self, propagating: BaseException | None) -> None:
        # Overrides removed from the candidate graph drop their selection.
        assert self.active is not None
        owner = self.active
        if self._override_registry:
            for state in self._in_graph_order(self._override_registry.values()):
                self._overrides.setdefault(id(state), state)
        if owner.first_failure is None and not owner._scopes:
            try:
                owner._require_identity()
                for state in self._overrides.values():
                    if not self._reachable(state, current=False):
                        state._override = _OverrideSelection()
                owner._require_identity()
            except BaseException as error:
                owner.fail(error)
                if propagating is None:
                    propagating = error
        self._complete_components(propagating)

    def _complete_components(self, propagating: BaseException | None) -> None:
        # Stage component retirement before publication; detach only known orphans.
        assert self.active is not None
        owner = self.active
        for render in self.render_roots:
            if render is not self.root:
                self._child_roots[id(render)] = render
        removed = self._removed_states()
        for state in removed:
            if isinstance(state, RenderContextStateMgr) and state is not self.root:
                self._child_roots[id(state)] = state
        failure: BaseException | None = None
        self._completing = True
        try:
            if owner.first_failure is None and not owner._scopes:
                owner._require_identity()
                # Removal is data staging, not recursive deactivate(): existing
                # resource adapters see the old/current graph and drain owners.
                for state in removed:
                    if isinstance(state, ComponentCallSlotContextStateMgr):
                        state._selection = _ComponentSelection()
                        state._call_pending_dirty_state = None
                    if isinstance(state, ContextBaseStateMgr):
                        state.children_state = {}
                        state.own_ui_state = ()
                        state.own_ui_entries_state = ()
                        state.ui_state = ()
                owner._require_identity()
        except BaseException as error:
            owner.fail(error)
            failure = error
            if propagating is None:
                propagating = error
        try:
            self._complete_expression_effects(propagating)
        except BaseException as error:
            failure = error
        errors: list[BaseException] = []
        self._completing = True
        try:
            if owner.published is not None:
                roots, self._child_roots = self._child_roots, {}
                for render in roots.values():
                    if self._reachable(render, current=True):
                        continue
                    # Also detach failed/superseded candidates retained by a
                    # traceback. Never infer retirement from Python lifetime.
                    render._mounted_callback = None
                    render._slots_by_id.clear()
                    try:
                        render._remove_from_scheduler()
                    except BaseException as error:
                        errors.append(error)
                        self._cleanup_failure = error
            # Unknown publication retains roots as quarantined evidence.
        finally:
            self._completing = False
        if errors:
            primary = failure if failure is not None else propagating
            if primary is not None:
                _raise_with_cleanup(primary, errors)
            if len(errors) == 1:
                raise errors[0]
            raise BaseExceptionGroup("component retirement failed", errors)
        if failure is not None:
            raise failure

    def _complete_expression_effects(self, propagating: BaseException | None) -> None:
        # Expression effects start after publication, like slot-call effects.
        owner = self.active
        assert owner is not None
        full_scan = self._expression_effects_full_scan
        if full_scan:
            scanned: tuple[Any, ...] = self._accepted_root_states()
        else:
            scanned = tuple(self._evaluated_expressions.values())
        previous = dict(self._expression_effects(scanned))
        failure: BaseException | None = None
        try:
            self._complete_expression_resources(propagating)
        except BaseException as error:
            failure = error
        errors: list[BaseException] = []
        self._completing = True
        try:
            if owner.published is True:
                if full_scan:
                    published: Iterable[Any] = self._published_states()
                else:
                    published = (
                        state
                        for state in scanned
                        if self._reachable(state, current=True)
                    )
                deferred = False
                for identity, resource in tuple(self._expression_effects(published)):
                    old = previous.get(identity)
                    if old is not None and old.cleanup_failure is not None:
                        deferred = True
                        continue
                    try:
                        resource.start()
                    except BaseException as error:
                        errors.append(error)
                        self._cleanup_failure = error
                self._expression_effects_full_scan = deferred
        finally:
            self._completing = False
        if errors:
            if failure is not None:
                _raise_with_cleanup(failure, errors)
            if len(errors) == 1:
                raise errors[0]
            raise BaseExceptionGroup("expression effect delivery failed", errors)
        if failure is not None:
            raise failure

    def _complete_expression_resources(
        self, propagating: BaseException | None
    ) -> None:
        # Release expression resource wrappers no published call site retains.
        owner = self.active
        assert owner is not None
        states = dict(self._expression_states)
        failure: BaseException | None = None
        try:
            self._complete_expressions(propagating)
        except BaseException as error:
            failure = error
        self._completing = True
        try:
            if owner.published is not None:
                retained = {
                    id(context.binding)
                    for state in states.values()
                    for context in state._call_site_context_manager.iter_current()
                }
                for identity, binding in self._expression_resource_bindings.items():
                    if identity not in retained:
                        self.release_resource(binding.resource_owner)
                self._expression_resource_bindings.clear()
                self._notification_hosts.clear()
        finally:
            self._completing = False
        errors, self._resource_cleanup_errors = self._resource_cleanup_errors, []
        if errors:
            if failure is not None:
                _raise_with_cleanup(failure, errors)
            if len(errors) == 1:
                raise errors[0]
            raise BaseExceptionGroup("expression subscription cleanup failed", errors)
        if failure is not None:
            raise failure

    def _complete_expressions(self, propagating: BaseException | None) -> None:
        # Retire collections of expressions removed from the candidate graph.
        assert self.active is not None
        owner = self.active
        failure: BaseException | None = None
        self._completing = True
        try:
            removed = [
                state
                for state in self._removed_states()
                if isinstance(state, SlotExprSlotContextStateMgr)
            ]
            removed_ids = {id(state) for state in removed}
            known = {id(state): state for state in removed}
            known.update(self._expression_states)
            self._expression_states = known
            if owner.first_failure is None and not owner._scopes:
                owner._require_identity()
                for identity, state in known.items():
                    self.remember_collections(state)
                    if identity in removed_ids:
                        state._call_site_context_manager._replace_collection({})
                        owner._require_identity()
                        self.remember_collections(state)
        except BaseException as error:
            owner.fail(error)
            failure = error
            if propagating is None:
                propagating = error
        try:
            self._complete_mounts(propagating)
        except BaseException as error:
            failure = error
        errors: list[BaseException] = []
        self._completing = True
        try:
            if owner.published is not None:
                retained = {
                    id(state._call_site_context_manager._pass_context.current.contexts)
                    for state in self._expression_states.values()
                }
                for identity, collection in self._expression_collections.items():
                    if identity not in retained:
                        try:
                            collection.release()
                        except BaseException as error:
                            errors.append(error)
                            self._cleanup_failure = error
                self._expression_collections.clear()
                self._expression_states.clear()
            # Unknown publication preserves ownership evidence for quarantine.
        finally:
            self._completing = False
        primary = failure if failure is not None else propagating
        if errors:
            if primary is not None:
                _raise_with_cleanup(primary, errors)
            if len(errors) == 1:
                raise errors[0]
            raise BaseExceptionGroup("expression retirement failed", errors)
        if failure is not None:
            raise failure

    def _complete_mounts(self, propagating: BaseException | None) -> None:
        # Validate the mount surfaces of renders this render changed, before
        # the shared outer publication. Untouched renders were validated when
        # they last published.
        assert self.active is not None
        owner = self.active
        self._completing = True
        preparation_error: BaseException | None = None
        try:
            if owner.first_failure is None and not owner._scopes:
                owner._require_identity()
                affected = {id(render): render for render in self._affected_renders()}
                ordered = [
                    render
                    for render in self.render_roots
                    if affected.pop(id(render), None) is not None
                ]
                ordered.extend(affected.values())
                for render in ordered:
                    if not render._has_mount_advertisements:
                        continue
                    entries = self._advertisements_for(render, current=False)
                    for surface in {
                        advert.surface_owner_id for advert in entries.values()
                    }:
                        render._validate_mount_advertisement_surface(
                            entries, surface_owner_id=surface
                        )
                        # Key equality may execute user code and replace the
                        # transaction. Validate only for the original owner.
                        owner._require_open()
                        owner._require_identity()
        except BaseException as error:
            owner.fail(error)
            preparation_error = error
            if propagating is None:
                propagating = error
        self._complete_effects(propagating)
        if preparation_error is not None:
            raise preparation_error

    def _complete_effects(self, propagating: BaseException | None) -> None:
        # Start effects on the outer decision, never on provisional outcomes.
        assert self.active is not None
        owner = self.active
        full_scan = self._effects_full_scan
        if full_scan:
            scanned: tuple[Any, ...] = tuple(
                state
                for state in self._accepted_root_states()
                if isinstance(state, SlotCallSlotContextStateMgr)
            )
        else:
            scanned = tuple(self._selected_slot_calls.values())
        previous = {
            id(state): resource
            for state in scanned
            if (
                resource := self.delivery_resource_for(
                    state.current._invocation.binding
                )
            )
            is not None
        }
        failure: BaseException | None = None
        try:
            self._complete_subscriptions(propagating)
        except BaseException as error:
            failure = error
        errors: list[BaseException] = []
        self._completing = True
        try:
            # Publication and generation are already finalized. Never start
            # provisional/uncertain effects, and never undo published fields
            # because setup fails. Drain independent actions, preserving errors.
            if owner.published is True:
                if full_scan:
                    published: Iterable[Any] = self._published_states()
                else:
                    # Only contexts that selected a binding in this render can
                    # hold an effect that has not started.
                    published = (
                        state
                        for state in scanned
                        if self._reachable(state, current=True)
                    )
                deferred = False
                for state in published:
                    if not isinstance(state, SlotCallSlotContextStateMgr):
                        continue
                    binding = state.current._invocation.binding
                    resource = self.delivery_resource_for(binding)
                    if resource is None:
                        continue
                    old = previous.get(id(state))
                    if old is not None and old.cleanup_failure is not None:
                        # A replacement does not start after its predecessor's
                        # cleanup fails; that must not suppress other slots.
                        # The next completion starts it.
                        deferred = True
                        continue
                    try:
                        resource.start()
                    except BaseException as error:
                        errors.append(error)
                        self._cleanup_failure = error
                self._effects_full_scan = deferred
        finally:
            self._completing = False
        if errors:
            if failure is not None:
                _raise_with_cleanup(failure, errors)
            if len(errors) == 1:
                raise errors[0]
            raise BaseExceptionGroup("effect delivery failed", errors)
        if failure is not None:
            raise failure

    def _complete_subscriptions(self, propagating: BaseException | None) -> None:
        # Stage slot-call retirement; release resources nothing retained.
        assert self.active is not None
        owner = self.active
        removed = [
            state
            for state in self._removed_states()
            if isinstance(state, SlotCallSlotContextStateMgr)
        ]
        failure: BaseException | None = None
        try:
            if owner.first_failure is None and not owner._scopes:
                owner._require_identity()
                for state in removed:
                    state._stage_slot_call_retirement()
        except BaseException as error:
            owner.fail(error)
            if propagating is None:
                propagating = error
            failure = error
        try:
            self._complete_callbacks(propagating)
        except BaseException as error:
            failure = error
        self._completing = True
        try:
            if owner.published is not None:
                # A new resource owner can only be held by a context that
                # selected a binding in this render.
                retained = {
                    id(state.current._binding_owner)
                    for state in (*self._selected_slot_calls.values(), *removed)
                }
                pending, self._new_resource_owners = self._new_resource_owners, {}
                for subscription in pending.values():
                    if not owner.published or id(subscription) not in retained:
                        self.release_resource(subscription)
                pending.clear()
        finally:
            self._completing = False
        # Unknown publication retains handles as quarantined evidence, not undo.
        errors, self._resource_cleanup_errors = (
            self._resource_cleanup_errors,
            [],
        )
        if errors:
            primary = failure if failure is not None else propagating
            if primary is not None:
                _raise_with_cleanup(primary, errors)
            if len(errors) == 1:
                raise errors[0]
            raise BaseExceptionGroup("resource cleanup failed", errors)
        if failure is not None:
            raise failure

    def _complete_callbacks(self, propagating: BaseException | None) -> None:
        # Stage retirement of event handlers that left the candidate graph.
        assert self.active is not None
        owner = self.active
        self._completing = True
        preparation_error: BaseException | None = None
        try:
            if owner.first_failure is None and not owner._scopes:
                owner._require_identity()
                retiring: dict[int, EventHandlerSlotContextStateMgr] = {
                    id(state): state
                    for state in self._removed_states()
                    if isinstance(state, EventHandlerSlotContextStateMgr)
                }
                for state in self.owned_handler_passes:
                    children = state.children_state
                    retained = {
                        slot_id: child
                        for slot_id, child in children.items()
                        if not isinstance(child, EventHandlerSlotContextStateMgr)
                        or child._seen_in_pass
                    }
                    if len(retained) != len(children):
                        for slot_id, child in children.items():
                            if slot_id not in retained:
                                retiring.setdefault(id(child), child)
                        state.children_state = retained
                # Removal is staged before participant capture, never applied by
                # this adapter. Include new handlers omitted before acceptance.
                for handler in retiring.values():
                    handler._stage_retirement()
        except BaseException as error:
            owner.fail(error)
            preparation_error = error
            if propagating is None:
                propagating = error
        try:
            self._complete_outcome(propagating)
        finally:
            self.owned_handler_passes.clear()
        if preparation_error is not None:
            raise preparation_error

    def note_authored_mount_plan(
        self, name: str, requests: tuple[tuple[SlotSelector, ...] | None, ...],
        host: ContextBaseStateMgr | None,
    ) -> None:
        self._authored_mount_plans[name] = self._authored_mount_plans.get(name, ()) + requests
        self.authored_hosts[id(host)] = host

    def _note_departing_authored_hosts(self) -> None:
        if (
            not self.authored_invocations_seen or not self._membership_changed
            or self.root._retiring_root
        ):
            return
        for state in self._removed_states():
            if not isinstance(state, ContainerSlotContextStateMgr) or not state.current._used_authored_mount_plan:
                continue
            host = enclosing_native_host(state)
            if host is not None and self._reachable(host, current=False):
                self.note_authored_mount_plan(state.current._authored_component_name, (), host)

    def _validate_authored_mount_plan(self) -> None:
        engine = self.root.get_app_context(AUTHORED_MOUNT_ENGINE)
        elements = self.root.ui_state
        try:
            if self._invalid_root_count(len(elements)):
                limit = self.root.get_app_context(AUTHORED_MOUNT_ROOT_LIMIT)
                raise ValueError(f"application host requires {limit} root widget; received {len(elements)}")
            for element in elements:
                if isinstance(element, UIElement):
                    validate_attachments(engine, element)
        except ValueError as error:
            if isinstance(error, NativeCapacityError):
                for host in self.authored_hosts.values():
                    if not isinstance(host, ContainerSlotContextStateMgr):
                        continue
                    if any(element is error.host for element in host.ui_state):
                        # Earlier independent recoveries can replace the
                        # committed projection before the next group runs.
                        error.bind_host(host._accepted_native_root(), read_host=host._accepted_native_root)
                        break
            requests = tuple(
                request for terms in self._authored_mount_plans.values() for request in terms
            )
            raise route_error(", ".join(self._authored_mount_plans), requests, error) from error

    def _invalid_root_count(self, count: int) -> bool:
        limit = self.root.get_app_context(AUTHORED_MOUNT_ROOT_LIMIT)
        if limit is None or count == limit:
            return False
        return not (
            count == 0
            and self.root.has_app_context(ON_APPLICATION_ROOT_EMPTIED)
            and self.root.get_app_context(ON_APPLICATION_ROOT_EMPTIED) is not None
        )

    def _had_authored_application_root(self) -> bool:
        accepted = self.root.current.ui_state
        return bool(accepted) and any(
            isinstance(state, ContainerSlotContextStateMgr)
            and state.current._used_authored_mount_plan
            and any(element is root for element in state.current.ui_state for root in accepted)
            for state in self._accepted_root_states()
        )

    def _complete_outcome(self, propagating: BaseException | None) -> None:
        # Decide publication, then generation, pass state and the registry.
        assert self.active is not None
        owner = self.active
        self._completing = True
        failure: BaseException | None = None
        delivery_failure: BaseException | None = None
        try:
            owner.finish(propagating)
        except BaseException as error:
            failure = error
        finally:
            self.last = owner
            self._snapshots.reachable.clear()
            try:
                published = owner.published
                if published is not None:
                    tracker = self.root.get_app_context(
                        self.root._generation_tracker_key
                    )
                    # Generation records actual value publication, not readiness
                    # for another attempt or success of after actions/cache cleanup.
                    if published:
                        tracker.commit()
                    else:
                        tracker.rollback()
                    for context in self.contexts:
                        context._clear_field_only_pass(published=published)
                    self._reconcile_registry()
                    try:
                        self._after_publication(published)
                    except BaseException as error:
                        # Domain delivery after a known outcome: report once.
                        delivery_failure = error
                        self._cleanup_failure = error
            except BaseException as error:
                # Finalization itself failed; graph state is uncertain.
                self._cleanup_failure = error
                self._quarantine_cause = error
                primary = failure if failure is not None else propagating
                if primary is not None:
                    _raise_with_cleanup(primary, [error])
                raise
            finally:
                for context in self.contexts:
                    context._field_only_local_scope = None
                    context._field_only_outer_pass = False
                self.active = None
                self.contexts = []
                self.render_roots = []
                self._completing = False
                self._completion_requested = False
        if delivery_failure is not None:
            primary = failure if failure is not None else propagating
            if primary is not None:
                _raise_with_cleanup(primary, [delivery_failure])
            raise delivery_failure
        if failure is not None:
            raise failure

    def _after_publication(self, published: bool) -> None:
        """Domain delivery after fields, generation, and graph caches."""
        # A later observer failure must not suppress independent callbacks.
        self._publication_ready = published
        errors: list[BaseException] = []
        deliveries: list[
            tuple[
                _CommittedAppContextOverrideKeyState, Any,
                Drip[object] | None, tuple[object, ...] | None,
            ]
        ] = []
        pending, self._overrides = self._overrides, {}
        for identity, state in pending.items():
            retained = self._reachable(state, current=True)
            if not retained:
                self._override_registry.pop(identity, None)
            selection = state.current._override
            for key, key_state in tuple(state._committed_key_states.items()):
                try:
                    if not retained or key not in selection.keys:
                        key_state.deactivate()
                        state._committed_key_states.pop(key, None)
                    elif published:
                        # Existing parent callbacks must use this accepted
                        # selection before any stream in the batch delivers.
                        key_state._provenance = selection.provenance()
                        value = selection.values[selection.keys.index(key)]
                        parent_drip = (
                            state._parent_state_mgr.effective_authored_app_context_lookup().resolve_drip(
                                key
                            )
                            if value is None
                            else None
                        )
                        # Detach stale/removed links across the entire batch
                        # before a parent update can reach a now-concrete child.
                        if (
                            value is not None
                            or key_state.parent_drip is not parent_drip
                        ):
                            key_state.deactivate()
                        deliveries.append(
                            (key_state, value, parent_drip, key_state._provenance)
                        )
                except BaseException as error:
                    errors.append(error)
                    self._cleanup_failure = error
        for key_state, value, parent_drip, provenance in deliveries:
            try:
                if value is None:
                    key_state.sync_parent(parent_drip, provenance)
                else:
                    key_state.sync_value(value, provenance)
            except BaseException as error:
                errors.append(error)
                self._cleanup_failure = error
        if errors:
            if len(errors) == 1:
                raise errors[0]
            raise BaseExceptionGroup("override publication failed", errors)

    def _reconcile_registry(self) -> None:
        # Registrations are a cache of each render's current local membership,
        # not resource lifetime. Only renders this render touched can change.
        for render in self._affected_renders():
            if (
                render._owner_slot_state_mgr is not None
                and not self._reachable(render, current=True)
            ):
                # Cancel only orphan scheduler bookkeeping, not resource lifetime.
                render._remove_from_scheduler()
            slots = render._slots_by_id
            slots.clear()

            def visit(parent: Any) -> None:
                if not isinstance(parent, ContextBaseStateMgr):
                    return
                for slot_id, child in parent.current.children_state.items():
                    slots[slot_id] = child
                    visit(child)

            visit(render)
