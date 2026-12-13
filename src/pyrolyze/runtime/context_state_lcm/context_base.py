from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Callable, Iterable, Iterator, TYPE_CHECKING, TypeVar

from pyrolyze.runtime.authored_mounts import AUTHORED_MOUNT_ENGINE
from pyrolyze.api import MISSING, UIElement
from .lifecycle_adapter import PASS_TX_KEY, const, managed, managed_context
from pyrolyze.runtime.app_context import APP_CONTEXT_MISSING, EMPTY_APP_CONTEXT_LOOKUP
from pyrolyze.runtime.slot_kinds import ContextKind
from pyrolyze.runtime.slot_call_semantics import ExternalStoreRef
from pyrolyze.runtime.slot_expr import SlotExpr
from ._base import StateMgrBase, _resolve_render_context_state_mgr_initvar
from .completion_lookup import _completion_of, _note_membership_change, _require_completion
from ._support import PUBLIC_CONTEXTS, PendingEventHandlerBinding, SlotOwnershipError, _AppContextOverrideHandle, _CommittedUiEntry, _ContextSlotExprHost, _DirectiveCallHandle, _RuntimeCallSite, _component_call_key, _native_emission_slot_identity, _resolve_runtime_component_func, _resolve_runtime_site_call, _unwrap, _unwrap_native_value


T = TypeVar("T")
if TYPE_CHECKING:
    from pyrolyze.runtime.app_context import AppContextKey, GenerationTracker


def _default_generation_tracker_key(self: ContextBaseStateMgr) -> Any:
    return type(self.owner)._generation_tracker_key_const


def _default_owner_type_name(self: ContextBaseStateMgr) -> str:
    return type(self.owner).__name__


@managed_context
class ContextBaseStateMgr(StateMgrBase):
    _render_context_state_mgr: Any = const(
        init=False,
        default_factory=_resolve_render_context_state_mgr_initvar,
    )
    _generation_tracker_key: AppContextKey[GenerationTracker] = const(
        default_factory=_default_generation_tracker_key,
        allow_self_factory=True,
    )
    _owner_type_name: str = const(
        default_factory=_default_owner_type_name,
        allow_self_factory=True,
    )
    children_state: dict[Any, Any] = managed(
        default_factory=dict,
        compare="identity",
        tx_key=PASS_TX_KEY,
    )
    ui_state: tuple[Any, ...] = managed(default_factory=tuple, tx_key=PASS_TX_KEY)
    own_ui_state: tuple[Any, ...] = managed(default_factory=tuple, tx_key=PASS_TX_KEY)
    own_ui_entries_state: tuple[_CommittedUiEntry, ...] = managed(
        default_factory=tuple,
        tx_key=PASS_TX_KEY,
    )

    # All managed graph fields publish through the shared outer completion.

    def root_context_state_mgr(self) -> Any:
        if self._render_context_state_mgr is None:
            return self
        return self._render_context_state_mgr

    def children_by_slot_id(self) -> dict[Any, Any]:
        return self.current.children_state

    def iter_children(self) -> tuple[Any, ...]:
        return tuple(child_state_mgr.owner for child_state_mgr in self.children_by_slot_id().values())

    def committed_ui(self) -> tuple[Any, ...]:
        return self.current.ui_state

    def own_committed_ui(self) -> tuple[Any, ...]:
        return self.current.own_ui_state

    def own_committed_ui_entries(self) -> tuple[Any, ...]:
        return self.current.own_ui_entries_state

    def parent_context(self) -> Any | None:
        parent_state_mgr = getattr(self, "_parent_state_mgr", None)
        return None if parent_state_mgr is None else parent_state_mgr.owner

    def get_app_context(self, key: Any) -> Any:
        root_context_state_mgr = self.root_context_state_mgr()._scheduler_root_state_mgr
        return root_context_state_mgr._app_context_store.get(key)

    def has_app_context(self, key: Any) -> bool:
        root_context_state_mgr = self.root_context_state_mgr()._scheduler_root_state_mgr
        return root_context_state_mgr._app_context_store.has(key)

    def get_authored_app_context(self, key: Any) -> Any:
        return self.effective_authored_app_context_lookup().get(key)

    def has_authored_app_context(self, key: Any) -> bool:
        return self.effective_authored_app_context_lookup().has(key)

    def authored_app_context_ref(self, key: Any) -> Any:
        lookup = self.effective_authored_app_context_lookup()
        drip = lookup.resolve_drip(key)
        if drip is None or drip.get() is APP_CONTEXT_MISSING:
            raise LookupError(f"no authored app context for key {key.debug_name!r}")

        def subscribe(listener: Callable[[], None]) -> Callable[[], None]:
            initialized = False

            def on_change(_value: object | None) -> None:
                nonlocal initialized
                if not initialized:
                    initialized = True
                    return
                listener()

            return drip.subscribe_priority(on_change)

        def get() -> Any:
            current = drip.get()
            if current is APP_CONTEXT_MISSING:
                raise LookupError(f"no authored app context for key {key.debug_name!r}")
            return current

        from .override_lookup import _OverrideDrip, _OverrideRead

        return ExternalStoreRef(
            identity=drip,
            subscribe=subscribe,
            get=_OverrideRead(drip) if isinstance(drip, _OverrideDrip) else get,
        )

    def current_generation_id(self) -> int:
        tracker = self.get_app_context(self._generation_tracker_key)
        return tracker.current()

    def current_slot_id(self) -> Any:
        if self.context_kind() in {ContextKind.RENDER_ROOT, ContextKind.COMPONENT_RENDER}:
            return None
        return self._slot_id

    def context_kind(self) -> ContextKind:
        return self._context_kind

    def pass_scope(self) -> Any:
        return _require_completion(self).pass_scope(self)

    def require_active_scope(self) -> None:
        if not self.is_scope_active():
            raise RuntimeError("scope is not active")

    def is_scope_active(self) -> bool:
        completion = _completion_of(self)
        return (
            completion is not None
            and completion.active is not None
            and completion.active.is_scope_active(self)
        )

    @contextmanager
    def publish_write_scope(self) -> Iterator[None]:
        completion = _require_completion(self)
        self.root_context_state_mgr()._require_owned_render()
        with completion.attempt_scope():
            completion.note_render_root(self.root_context_state_mgr())
            yield

    def register_child_state_mgr(self, slot_id: Any, child_state_mgr: Any) -> None:
        owner = _require_completion(self).active
        next_children = dict(self.children_state)
        next_children[slot_id] = child_state_mgr
        if owner is not None:
            owner._require_open()
            owner._require_identity()
        _note_membership_change(self)
        self.children_state = next_children

    def begin_pass(self) -> None:
        self._has_entered_pass = True
        _require_completion(self).begin_pass(self)

    def end_pass(self) -> None:
        _require_completion(self).finish_pass(self)

    def rollback_pass(self, cause: BaseException | None = None) -> None:
        _require_completion(self).finish_pass(
            self, cause or RuntimeError("local render pass aborted")
        )

    def _begin_field_only_pass(self) -> None:
        self._has_entered_pass = True
        children = self.children_state
        # Admission inventory only: never used to restore managed membership.
        self._field_only_prior_children = tuple(children.items())
        self._capture_pass_revision()
        self.own_ui_entries_state = ()
        self.own_ui_state = ()
        for child in children.values():
            child._seen_in_pass = False
        self.children_state = {}

    def _end_field_only_pass(self) -> None:
        self.require_active_scope()
        completion = _require_completion(self)
        prior = self._field_only_prior_children + tuple(self.current.children_state.items())
        for slot_id, child in prior:
            if (
                self.children_state.get(slot_id) is not child or not child._seen_in_pass
            ):
                completion.require_retirement_allowed(child)
        for child in self.children_state.values():
            if not child._seen_in_pass:
                completion.require_retirement_allowed(child)
        self.children_state = {
            slot_id: child for slot_id, child in self.children_state.items() if child._seen_in_pass
        }
        if hasattr(self, "_expects_native_root"):
            self._committed_native_root = self._expects_native_root
        self.ui_state = self.build_committed_ui()
        for child in self.children_state.values():
            child._invoke_dirty = False
        self._invoke_dirty = False

    def _abort_field_only_pass(self) -> None:
        # Lifecycle discards candidate maps/values once, at the outer boundary.
        return None

    def _clear_field_only_pass(self, *, published: bool) -> None:
        self._field_only_prior_children = ()
        self._field_only_local_scope = None
        self._field_only_outer_pass = False

    def runtime_key_path(self) -> tuple[Any, ...]:
        owner_kind = self.context_kind()
        if owner_kind is ContextKind.RENDER_ROOT:
            return ()
        if owner_kind is ContextKind.COMPONENT_RENDER:
            return self._owner_slot_state_mgr.current_slot_id().key_path
        return self.current_slot_id().key_path

    def resolve_slot_id(self, slot_id: Any) -> Any:
        runtime_key_path = self.runtime_key_path()
        return type(slot_id)(
            module_id=slot_id.module_id,
            slot_index=slot_id.slot_index,
            key_path=runtime_key_path + slot_id.key_path,
            line_no=slot_id.line_no,
            is_top_level=slot_id.is_top_level,
        )

    def ensure_slot(
        self,
        slot_id: Any,
        slot_type: type[T],
    ) -> T:
        return self.ensure_resolved_slot(self.resolve_slot_id(slot_id), slot_type)

    def ensure_resolved_slot(
        self,
        slot_id: Any,
        slot_type: type[T],
    ) -> T:
        completion = _require_completion(self)
        owner = completion.active
        completion.require_slot_type(slot_type)
        root_context_state_mgr = self.root_context_state_mgr()
        root_context = root_context_state_mgr.owner
        existing = root_context_state_mgr.get_registered_slot(slot_id)
        if owner is not None:
            owner._require_open()
            owner._require_identity()
        if existing is not None and existing._parent_state_mgr is not self:
            raise SlotOwnershipError(
                f"slot {slot_id!r} is owned by {type(existing._parent_state_mgr.owner).__name__}, "
                f"not {self._owner_type_name}"
            )
        if existing is not None and not isinstance(existing, slot_type):
            completion.reject(
                f"slot {slot_id!r} already holds a {type(existing).__name__}, "
                f"not a {slot_type.__name__}; a slot keeps its type"
            )
        if existing is None:
            slot = slot_type(render_context=root_context, parent=self, slot_id=slot_id)
            existing = slot
        next_children = dict(self.children_state)
        next_children[slot_id] = existing
        if owner is not None:
            # Key hashing/equality can execute user code even after selection.
            owner._require_open()
            owner._require_identity()
        _note_membership_change(self)
        self.children_state = next_children
        existing._seen_in_pass = True
        existing._capture_pass_revision()
        return existing

    def materialize_pending_event_handler(
        self,
        binding: PendingEventHandlerBinding,
    ) -> Callable[..., None]:
        slot = self.ensure_resolved_slot(
            binding.slot_id,
            PUBLIC_CONTEXTS.event_handler,
        )
        return slot.stage_callback(callback=binding.callback, dirty=binding.dirty)

    def build_committed_ui(self) -> tuple[Any, ...]:
        if self.own_ui_entries_state and self.children_state and self.has_app_context(AUTHORED_MOUNT_ENGINE):
            return self._ordered_emissions(self.own_ui_entries_state, None)
        return self.own_ui_state + self.child_ui(self.children_state.values())

    def _ordered_emissions(
        self, own_entries: Iterable[_CommittedUiEntry], select_child: Callable[[Any], bool] | None
    ) -> tuple[Any, ...]:
        """Merge native calls with child slots in their original emission order."""
        ordered: list[Any] = []
        entries = iter(own_entries)
        entry = next(entries, None)
        for position, (slot_id, child) in enumerate(self.children_state.items()):
            while entry is not None and entry.child_position <= position:
                ordered.append(entry.element)
                entry = next(entries, None)
            if select_child is None or select_child(slot_id):
                ordered.extend(self.child_ui((child,)))
        if entry is not None:
            ordered.append(entry.element)
        ordered.extend(entry.element for entry in entries)
        return tuple(ordered)

    @staticmethod
    def child_ui(children: Iterable[Any]) -> tuple[Any, ...]:
        """Concatenate the committed UI of ``children`` in order."""
        return tuple(
            element
            for child_state_mgr in children
            for element in (
                child_state_mgr.ui_state
                if isinstance(child_state_mgr, ContextBaseStateMgr)
                else child_state_mgr.committed_ui()
            )
        )

    def refresh_committed_ui_from_children(self) -> None:
        self.ui_state = self.build_committed_ui()
        parent_state_mgr = getattr(self, "_parent_state_mgr", None)
        if parent_state_mgr is not None:
            parent_state_mgr.refresh_committed_ui_from_children()

    def effective_authored_app_context_lookup(self) -> Any:
        if self.context_kind() in {
            ContextKind.RENDER_ROOT,
            ContextKind.COMPONENT_RENDER,
        }:
            return self._authored_app_context_lookup
        parent_state_mgr = getattr(self, "_parent_state_mgr", None)
        if parent_state_mgr is not None:
            return parent_state_mgr.effective_authored_app_context_lookup()
        return EMPTY_APP_CONTEXT_LOOKUP

    def slot_expr(
        self,
        slot_id: Any,
        value_lambda: Callable[..., Any],
        dirty_lambda: Callable[..., Any],
    ) -> Any:
        self.require_active_scope()
        expr_slot = self.ensure_slot(slot_id, PUBLIC_CONTEXTS.slot_expr)
        execution = _require_completion(self).expression_execution(expr_slot)
        expression = (
            SlotExpr(value_lambda, dirty_lambda)
            .apply_slot_context(self)
            .apply_host_factory(
                lambda call_site_slot_id: _ContextSlotExprHost(
                    expr_slot,
                    expr_slot._resolve_slot_id(call_site_slot_id),
                )
            )
            .apply_call_site_context_manager(expr_slot.call_site_context_manager)
            .apply_runtime_locals_provider(expr_slot.runtime_locals)
        )
        expression.execution = execution
        return expression

    def omit_resolved_slot(self, slot_id: Any) -> None:
        self.require_active_scope()
        owner = _require_completion(self).active
        slot = self.root_context_state_mgr().get_registered_slot(slot_id)
        if slot is not None and slot._parent_state_mgr is not self:
            raise SlotOwnershipError(f"slot {slot_id!r} belongs to another context")
        next_children = dict(self.children_state)
        next_children.pop(slot_id, None)
        if owner is not None:
            owner._require_open()
            owner._require_identity()
        self.require_active_scope()
        _note_membership_change(self)
        self.children_state = next_children

    def slot_needs_execution(self, slot_id: Any) -> bool:
        # A predicate must not allocate a placeholder or retain an old selection.
        self.require_active_scope()
        owner = _require_completion(self).active
        resolved = self.resolve_slot_id(slot_id)
        slot = self.root_context_state_mgr().get_registered_slot(resolved)
        if owner is not None:
            owner._require_open()
            owner._require_identity()
        if slot is not None and slot._parent_state_mgr is not self:
            raise SlotOwnershipError(f"slot {resolved!r} belongs to another context")
        self.require_active_scope()
        return slot is None or slot.invoke_dirty

    def retain_slot(self, slot_id: Any) -> None:
        self.require_active_scope()
        owner = _require_completion(self).active
        resolved = self.resolve_slot_id(slot_id)
        slot = self.root_context_state_mgr().get_registered_slot(resolved)
        if owner is not None:
            owner._require_open()
            owner._require_identity()
        if slot is None:
            raise RuntimeError("cannot retain a missing slot")
        self.ensure_resolved_slot(resolved, type(slot))
        # No execution occurred: acknowledge only work already handled.
        slot._pass_requested_revision = slot._handled_revision

    def keyed_loop(
        self,
        slot_id: Any,
        values: list[T],
        *,
        key_fn: Callable[[T], Any],
    ) -> Any:
        self.require_active_scope()
        return _require_completion(self).keyed_loop(self, slot_id, values, key_fn)

    def container_call(
        self,
        slot_id: Any,
        container_fn: Callable[..., Any],
        *args: Any,
        dirty_state: Any = None,
        _pyr_param_names: tuple[str, ...] | None = None,
        _pyr_args_dirty: tuple[Any, ...] | None = None,
        _pyr_kwargs_dirty: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> Any:
        self.require_active_scope()
        return _require_completion(self).container_call(
            self, slot_id, container_fn, args, kwargs,
            dirty_state=dirty_state, param_names=_pyr_param_names,
            args_dirty=_pyr_args_dirty, kwargs_dirty=_pyr_kwargs_dirty,
        )

    def open_directive(
        self,
        slot_id: Any,
        directive_fn: Callable[..., Any],
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        self.require_active_scope()
        slot = self.ensure_slot(slot_id, PUBLIC_CONTEXTS.directive)
        return _DirectiveCallHandle(slot=slot, directive_fn=directive_fn, args=args, kwargs=kwargs)

    def open_app_context_override(
        self,
        slot_id: Any,
        keys: tuple[Any, ...],
        *values: Any,
    ) -> Any:
        self.require_active_scope()
        slot = self.ensure_slot(slot_id, PUBLIC_CONTEXTS.app_context_override)
        return _AppContextOverrideHandle(slot=slot, keys=keys, values=values)

    def component_call(
        self,
        slot_id: Any,
        component: Callable[..., Any],
        *args: Any,
        dirty_state: Any = None,
        _pyr_param_names: tuple[str, ...] | None = None,
        _pyr_args_dirty: tuple[Any, ...] | None = None,
        _pyr_kwargs_dirty: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> Any:
        self.require_active_scope()
        completion = _require_completion(self)
        with completion.attempt_scope():
            owner = completion.active
            site = _RuntimeCallSite(
                self.resolve_slot_id(slot_id), self
            )
            raw_component, raw_args, raw_kwargs, site_metadata = _resolve_runtime_site_call(
                site,
                component,
                args,
                kwargs,
            )
            if owner is not None:
                owner._require_open()
                owner._require_identity()
            if raw_component is None:
                self.omit_resolved_slot(site.slot_id)
                return None
            unwrapped_component, _ = _unwrap(raw_component)
            metadata, _ = _component_call_key(unwrapped_component)
            runtime_func = _resolve_runtime_component_func(getattr(metadata, "_func", None))
            if metadata is None or runtime_func is None:
                raise TypeError("component_call expects a ComponentRef with _pyrolyze_meta._func")
            slot = self.ensure_resolved_slot(
                site.slot_id, PUBLIC_CONTEXTS.component_call
            )
            slot.site_metadata = site_metadata
            slot.invoke(
                raw_component,
                raw_args,
                raw_kwargs,
                dirty_state=dirty_state,
                _pyr_param_names=_pyr_param_names,
                _pyr_args_dirty=_pyr_args_dirty,
                _pyr_kwargs_dirty=_pyr_kwargs_dirty,
            )
            return None

    def event_handler(
        self,
        slot_id: Any,
        *,
        dirty: bool,
        callback: Callable[..., Any],
    ) -> Any:
        self.require_active_scope()
        slot = self.ensure_slot(slot_id, PUBLIC_CONTEXTS.event_handler)
        return slot.stage_callback(callback=callback, dirty=dirty)

    def event_handler_binding(self, slot_id: Any, *, dirty: bool, callback: Callable[..., Any]) -> Any:
        self.require_active_scope()
        return PendingEventHandlerBinding(
            slot_id=self.resolve_slot_id(slot_id),
            dirty=dirty,
            callback=callback,
        )

    def call_native(self, factory: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        self.require_active_scope()
        raw_args = tuple(_unwrap_native_value(arg) for arg in args)
        raw_kwargs = {key: _unwrap_native_value(value) for key, value in kwargs.items()}
        call_site_id = raw_kwargs.pop("__pyr_call_site_id", None)
        result = factory(*raw_args, **raw_kwargs)
        if result is None:
            return None
        if isinstance(result, UIElement):
            lookup = self.effective_authored_app_context_lookup()
            if lookup is not EMPTY_APP_CONTEXT_LOOKUP or "motion" in result.props:
                from .override_lookup import _OverrideLookup
                specs = getattr(getattr(factory, "__self__", None), "WIDGET_SPECS", None)
                spec = specs.get(result.kind) if specs is not None else None
                if spec is not None and result.props.get("motion", MISSING) is not MISSING:
                    from pyrolyze.motion import _validate_motion
                    _validate_motion(spec, result.props["motion"])
                if spec is not None and isinstance(lookup, _OverrideLookup):
                    for key, sources in lookup.native_sources().items():
                        if key.prop_name in spec.props:
                            result.props[key.prop_name] = key.bind(result.props.get(key.prop_name, MISSING), sources)
            source_slot_id = _native_emission_slot_identity(self)
            normalized_call_site_id = result.call_site_id if call_site_id is None else call_site_id
            normalized_slot_id = result.slot_id if result.slot_id is not None else source_slot_id
            if result.call_site_id != normalized_call_site_id or result.slot_id != normalized_slot_id:
                result = UIElement(
                    kind=result.kind,
                    props=result.props,
                    children=result.children,
                    call_site_id=normalized_call_site_id,
                    slot_id=normalized_slot_id,
                )
            next_entries = self.own_ui_entries_state + (
                _CommittedUiEntry(
                    generation_id=self.current_generation_id(),
                    element=result,
                    child_position=len(self.children_state),
                    helper_output=bool(getattr(self, "_helper_scope_depth", 0)),
                ),
            )
            self.own_ui_entries_state = next_entries
            self.own_ui_state = tuple(entry.element for entry in next_entries)
            self.ui_state = self.build_committed_ui()
            return None
        raise TypeError("call_native factory must return UIElement or None")
