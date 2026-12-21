"""Direct Mode (non-transactional, fiber-anchored) runtime for PyRolyze.

Executes the SINGLE existing PyRolyze compiler lowering
(``__pyr_<name>(__pyr_ctx, __pyr_dirty_state, *args)``) by implementing the
compiled ``__pyr_ctx`` protocol directly onto lightweight fiber objects backed
by ``MountableEngine.direct_*`` — with zero YIDL lifecycle or transaction
wrappers.

Preserves all Revision 5/6 safety & semantic guarantees:
- Single unified compiler lowering & single ``.pyrolyze.pyc`` cache
- Exact statement-level dirty skipping, ``@pyrolyze_slotted`` memoization, and
  stable ``event_handler_binding`` callback identity for unchanged inline lambdas
- Compiler-assigned ``(slot_id, key_path)`` hook identity (supports conditional
  hooks, ``keyed(...)`` loops, and custom hooks forwarding ``SlotRuntimeContext``)
- ``_ContextProvider`` subscriber propagation across skipped intermediate components
- Pre-mutation component-body error isolation on update (old UI stays live and
  recovers on the next update)
- Fenced external-store subscription delivery on surviving fibers
- Single-active-operation flush serialization & deferred teardown on ``close()``
- Adapter-owned native creation, prop patching, remount propagation,
  ``on_root_replaced`` root presentation, and single-owner teardown.
"""

from __future__ import annotations

from collections.abc import Generator, Iterator
from contextlib import AbstractContextManager, contextmanager, nullcontext
from dataclasses import dataclass, field, replace
import inspect
from threading import get_ident
from typing import Any, Callable, Iterable, Mapping

from pyrolyze.api import (
    MISSING,
    _PYROLYZE_INTRINSIC_CAST,
    ComponentMetadata,
    EmittedNode,
    MountDirective,
    MountKeySelector,
    MountSelector,
    PyrolyzeMountAdvertisement,
    PyrolyzeMountAdvertisementRequest,
    SlotSelector,
    UIElement,
    _resolve_intrinsic_cast_call,
    mount as _mount_fn,
    validate_mount_selectors,
)
from pyrolyze.backends.lazy_library import DirectWidgetDescriptor
from pyrolyze.backends.mountable_engine import MountableEngine, MountedMountableNode
from pyrolyze.runtime.authored_mounts import (
    AUTHORED_MOUNT_ENGINE,
    AttachmentKey,
    ON_APPLICATION_ROOT_EMPTIED,
    AuthoredMountError,
    NativeCapacityError,
    PlacementPlan,
    PlacementSite,
    asks_for_default,
    default_root_index,
    fallback_selectors,
    is_forward_declaration,
    mount_anchor,
    native_role_changes,
    native_selector,
    recovery_role_groups,
    resolve_forward,
    route_error,
    select_public_mount,
    validate_attachments,
    validate_public_mounts,
)
from pyrolyze.runtime._equality import values_changed, values_equal
from pyrolyze.runtime.app_context import AppContextKey, AppContextStore, _NativePropKey
from pyrolyze.runtime.drip import Drip
from pyrolyze.runtime.render_state import defer_state_change, hold_render_state, read_render_input
from pyrolyze.runtime.context import (
    DuplicateKeyError,
    ExternalStoreRef,
    SlotRuntimeContext,
    UseEffectRequest,
    dirtyof,
)
from pyrolyze.runtime.context_state_lcm._support import (
    build_function_arg_dirty_map,
    dirtyof_values,
    pack_function_args,
)
from pyrolyze.runtime.slot_call_core import runtime_context_param_name
from pyrolyze.runtime.slot_expr import Args, LiteralFunctionProvider

_CTX_PARAM_CACHE_ATTR = "_pyrolyze_direct_ctx_param"
_CLEAN_DIRTY_CACHE_ATTR = "_pyrolyze_direct_clean_dirty_state"
_BUILTIN_USE_STATE: Any = None
_EMPTY_DIRTY_STATE = dirtyof()
_NO_RENDER_SCOPE = nullcontext()
# Key, inside each slot-locals map, of the token naming the slot instance that
# owns the map. Copies made for later renders of the same instance keep it; a
# slot retired and later re-created starts a new token.
_LOCALS_LINEAGE: Any = object()
# Dirty-slot marker added when a provider a fiber read changed or went away. It
# turns off the retained-subscription fast path for the fiber's next render.
_PROVIDER_DIRTY: Any = ("_provider_dirty",)


def _clean_dirty_state_for_fiber(fiber: _ComponentFiber) -> Any:
    fn = fiber.meta._func
    cached = getattr(fn, _CLEAN_DIRTY_CACHE_ATTR, None)
    if cached is not None:
        return cached
    skip = 3 if fiber.is_classmethod_owner is not None else 2
    params = list(inspect.signature(fn).parameters.values())[skip:]
    names = {p.name: False for p in params if p.name}
    if fiber.meta.param_names:
        for name in fiber.meta.param_names:
            names[name] = False
    clean = dirtyof_values(names) if names else _EMPTY_DIRTY_STATE
    setattr(fn, _CLEAN_DIRTY_CACHE_ATTR, clean)
    return clean


def _merge_dirty_states(prev: Any, cur: Any) -> Any:
    if prev is None:
        return cur
    pv = getattr(prev, "values", None)
    cv = getattr(cur, "values", None)
    if not isinstance(pv, dict) or not isinstance(cv, dict) or not pv or not cv:
        return _EMPTY_DIRTY_STATE
    return dirtyof_values({k: (pv.get(k, True) or cv.get(k, True)) for k in (pv.keys() | cv.keys())})

KeyPath = tuple[tuple[Any, Any], ...]
SlotKey = tuple[Any, KeyPath]


def _get_builtin_use_state() -> Any:
    global _BUILTIN_USE_STATE
    if _BUILTIN_USE_STATE is None:
        from pyrolyze.hooks import use_state

        _BUILTIN_USE_STATE = use_state
    return _BUILTIN_USE_STATE


class _NoopCM:
    __slots__ = ()

    def __enter__(self) -> None:
        return None

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None


_NOOP_CM = _NoopCM()


# ---------------------------------------------------------------------------
# Hooks, Providers, Subscriptions & Resource Accounting
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class _StateHook:
    slot_key: SlotKey
    value: Any
    fiber: _ComponentFiber
    runtime: DirectRenderContext
    setter: Callable[[Any], None] = field(init=False)

    def __post_init__(self) -> None:
        def _set(next_value: Any) -> None:
            if self.runtime._closed or self.fiber.unmounted:
                return
            if self.runtime.post_if_off_render_thread(lambda: _set(next_value)):
                return
            if defer_state_change(lambda: self.runtime, lambda: _set(next_value)):
                return
            resolved = next_value(self.value) if callable(next_value) else next_value
            if values_changed(self.value, resolved):
                self.value = resolved
                self.fiber.dirty_slots.add(self.slot_key)
                self.runtime._schedule_dirty(self.fiber)

        self.setter = _set


@dataclass(slots=True)
class _SubscriptionHook:
    slot_key: SlotKey
    identity: Any
    get: Callable[[], Any]
    unsubscribe: Callable[[], None]
    last_value: Any
    read_providers: frozenset[_ContextProvider] = frozenset()
    active: bool = True

    def deactivate_and_unsubscribe(self) -> None:
        if not self.active:
            return
        self.active = False
        self.unsubscribe()


@dataclass(slots=True)
class _CachedCallHook:
    last_value: Any


@dataclass(slots=True)
class _EffectEntry:
    effect_fn: Callable[[], Callable[[], None] | None]
    deps: tuple[Any, ...] | None
    cleanup: Callable[[], None] | None = None
    needs_run: bool = True
    # Deps of the last run (meaningful once ``has_run``). A fiber can render
    # several times in one flush and effects run once after it, so whether an
    # effect is due is decided against its last run, not its last render.
    ran_deps: Any = None
    has_run: bool = False


@dataclass(slots=True, eq=False)
class _ContextProvider:
    key: AppContextKey[Any]
    value: Any
    native_sources: tuple[Drip[object], ...] = ()
    subscribers: set[_ComponentFiber] = field(default_factory=set)
    active: bool = True


@dataclass(slots=True)
class _AttemptResourceLog:
    """Errors collected during one operation (a mount or a flush), by origin.

    Resources are owned structurally rather than logged: a native node or
    component fiber is committed when its owner publishes it into
    ``child_fibers``. Until then the code that created it releases it when the
    pass unwinds (``_reconcile_children`` and ``_mount_emitted_item``), so a
    failed pass leaves nothing behind for the log to roll back.

    - ``body_errors``: component bodies that raised. The component keeps its
      old UI and the root stays usable.
    - ``effect_errors``: effects, effect cleanups, unsubscribes, store reads
      and widget lifecycle handlers. The root stays usable.
    - ``teardown_errors``: errors raised while releasing resources after a
      failure. Reported with the failure that caused the release.

    A native fault is not collected here: it propagates as ``_NativeFault`` and
    retires the root.
    """

    body_errors: list[Exception] = field(default_factory=list)
    effect_errors: list[Exception] = field(default_factory=list)
    teardown_errors: list[Exception] = field(default_factory=list)


class _NativeFault(Exception):
    """An error raised by a native operation; native state is uncertain.

    Raised for any error from a ``MountableEngine`` ``direct_*`` call,
    ``engine.unmount``, child synchronisation, value reassertion or the host's
    ``on_root_replaced`` callback. Only a native fault retires a root.
    """

    __slots__ = ("original",)

    def __init__(self, original: Exception) -> None:
        super().__init__(str(original))
        self.original = original


class _MissingAuthoredMountPlanning(RuntimeError):
    """An enclosing update needs authored mounting on an unsupported host."""


def _raise_collected(errors: list[Exception], message: str) -> None:
    if len(errors) == 1:
        raise errors[0]
    if errors:
        raise ExceptionGroup(message, errors)


# ---------------------------------------------------------------------------
# Emission & Fiber Nodes
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class _NativeEmit:
    slot_id: Any
    key_path: KeyPath
    kind: str
    props: dict[str, Any]
    children: list[_EmitItem]
    mount_selectors: tuple[SlotSelector, ...] | None
    call_site_id: int | str | None = None
    # Set on an authored container's root when the with-body may still live
    # under a previous root: a new root fiber adopts it from there.
    body_adoption: _BodyAdoption | None = None
    previous: _NativeFiber | None = None
    route_owner: _ComponentFiber | None = None
    relocation: _RoutedMove | None = None
    # Native placement ownership and public mount visibility are independent.
    seals_mounts: bool = False


@dataclass(slots=True)
class _ComponentEmit:
    slot_id: Any
    key_path: KeyPath
    meta: ComponentMetadata[Any]
    args: tuple[Any, ...]
    kwargs: dict[str, Any]
    dirty_state: Any
    mount_selectors: tuple[SlotSelector, ...] | None
    providers: dict[AppContextKey[Any], _ContextProvider]
    is_classmethod_owner: Any = None
    slot_children: list[_EmitItem] | None = None
    # The native fiber that hosted ``slot_children`` before this render.
    body_host: _NativeFiber | None = None
    prepared_root: _PreparedRoot | None = None
    prepared_error: _BodyExecutionError | None = None
    route_owner: _ComponentFiber | None = None
    relocation: _RoutedMove | None = None
    authored_requests: list[tuple[SlotSelector, ...] | None] | None = None


@dataclass(slots=True)
class _GroupEmit:
    """Transparent structural slot (``mount(...)``, ``app_context_override``, ``keyed_loop``)."""

    slot_id: Any
    key_path: KeyPath
    children: list[_EmitItem]
    mount_selectors: tuple[SlotSelector, ...] | None = None


@dataclass(slots=True)
class _MountAdvertEmit:
    slot_id: Any
    key_path: KeyPath
    advertisement: PyrolyzeMountAdvertisement


@dataclass(slots=True)
class _RetainEmit:
    slot_id: Any
    key_path: KeyPath


_EmitItem = _NativeEmit | _ComponentEmit | _GroupEmit | _MountAdvertEmit | _RetainEmit


def _native_tree_emission(
    node: EmittedNode,
    slot_id: Any,
    key_path: KeyPath,
    selectors: tuple[SlotSelector, ...] | None = None,
    call_site_id: int | str | None = None,
) -> _NativeEmit | _GroupEmit | _MountAdvertEmit:
    if isinstance(node, PyrolyzeMountAdvertisement):
        return _MountAdvertEmit(slot_id, key_path, node)
    children = []
    for position, child in enumerate(node.children):
        identity = child.source_slot_id if isinstance(child, PyrolyzeMountAdvertisement) else child.slot_id
        child_slot = ("native_child", position) if identity is None else ("native_child_key", identity)
        children.append(_native_tree_emission(child, child_slot, key_path))
    if isinstance(node, MountDirective):
        return _GroupEmit(slot_id, key_path, children, node.selectors)
    return _NativeEmit(
        slot_id=slot_id,
        key_path=key_path,
        kind=node.kind,
        props={name: value for name, value in node.props.items() if value is not MISSING},
        children=children,
        mount_selectors=selectors,
        call_site_id=node.call_site_id if call_site_id is None else call_site_id,
    )


@dataclass(slots=True, frozen=True)
class _BodyAdoption:
    """A with-body whose fibers live under ``host``, the container's previous root.

    When the helper's root becomes a different native fiber, the body fibers
    keyed in ``keys`` move to it with their state and effects, as they do in
    Transactional Mode, instead of being dropped with the old root.
    """

    host: _NativeFiber
    keys: frozenset[tuple[Any, KeyPath]]


@dataclass(slots=True)
class _PreparedRoot:
    fiber: _ComponentFiber
    steps: Generator[list[_EmitItem], None, bool]
    emitted: list[_EmitItem]
    roots: list[_NativeEmit] = field(default_factory=list)
    authored_requests: list[tuple[SlotSelector, ...] | None] | None = None


_SitePath = tuple["_OwnerFiber | None", list["_EmitItem"], "_EmitItem"]


@dataclass(slots=True)
class _PendingRejection:
    error: AuthoredMountError
    plan: PlacementPlan
    host: _NativeFiber
    path: tuple[_SitePath, ...]


@dataclass(slots=True)
class _MountPreparation:
    # The path exists only during nested preparation. Resolve the interval
    # lazily, so ordinary updates never scan sibling lists for placement data.
    path: list[_SitePath] = field(default_factory=list)
    failed: list[_PendingRejection] | None = None
    covered: list[_PreparedRoot] | None = None
    pending: frozenset[_ComponentFiber] = frozenset()
    changed_providers: set[_ContextProvider] = field(default_factory=set)
    prepared_subscribers: dict[_ContextProvider, set[_ComponentFiber]] = field(default_factory=dict)
    retained_components: list[tuple[_ComponentFiber, _ComponentEmit]] = field(default_factory=list)
    affected_hosts: set[_NativeFiber | None] = field(default_factory=set)


@dataclass(slots=True)
class _RoutedMove:
    fiber: _ComponentFiber | _NativeFiber
    previous_owner: _OwnerFiber
    detached: bool = False


@dataclass(slots=True, eq=False)
class _NativeFiber:
    slot_id: Any
    key_path: KeyPath
    kind: str
    mounted: MountedMountableNode
    mount_selectors: tuple[SlotSelector, ...] | None
    parent_native: _NativeFiber | None
    # Component depth carried through native owners, so flush order is parent first.
    depth: int
    child_fibers: list[_ChildFiber] = field(default_factory=list)
    child_by_key: dict[tuple[Any, KeyPath], _ChildFiber] = field(default_factory=dict)
    full_path: tuple[Any, ...] = ()
    has_value_props: bool = False
    subtree_has_value_props: bool = False
    route_owner: _ComponentFiber | None = None
    authored_roots_seen: bool = False


@dataclass(slots=True, eq=False)
class _GroupFiber:
    slot_id: Any
    key_path: KeyPath
    mount_selectors: tuple[SlotSelector, ...] | None
    parent_native: _NativeFiber | None
    depth: int
    child_fibers: list[_ChildFiber] = field(default_factory=list)
    child_by_key: dict[tuple[Any, KeyPath], _ChildFiber] = field(default_factory=dict)
    full_path: tuple[Any, ...] = ()
    subtree_has_value_props: bool = False


@dataclass(slots=True, eq=False)
class _AdvertFiber:
    slot_id: Any
    key_path: KeyPath
    advertisement: PyrolyzeMountAdvertisement


@dataclass(slots=True, eq=False)
class _ComponentFiber:
    slot_id: Any
    key_path: KeyPath
    meta: ComponentMetadata[Any]
    args: tuple[Any, ...]
    kwargs: dict[str, Any]
    depth: int
    mount_selectors: tuple[SlotSelector, ...] | None
    providers: dict[AppContextKey[Any], _ContextProvider]
    parent_native: _NativeFiber | None
    is_classmethod_owner: Any = None
    hooks: dict[SlotKey, Any] = field(default_factory=dict)
    slot_locals: dict[SlotKey, dict[str, Any]] = field(default_factory=dict)
    effects: dict[SlotKey, _EffectEntry] = field(default_factory=dict)
    event_handlers: dict[SlotKey, Callable[..., Any]] = field(default_factory=dict)
    context_providers: dict[tuple[Any, KeyPath, AppContextKey[Any]], _ContextProvider] = field(
        default_factory=dict
    )
    subscribed_providers: set[_ContextProvider] = field(default_factory=set)
    dirty_slots: set[SlotKey] = field(default_factory=set)
    pending_dirty_state: Any = None
    scheduled_revision: int = 0
    hook_enclosing_slots: dict[SlotKey, tuple[Any, ...]] = field(default_factory=dict)
    keyed_prev_values: dict[SlotKey, dict[Any, Any]] = field(default_factory=dict)
    child_fibers: list[_ChildFiber] = field(default_factory=list)
    child_by_key: dict[tuple[Any, KeyPath], _ChildFiber] = field(default_factory=dict)
    full_path: tuple[Any, ...] = ()
    subtree_has_value_props: bool = False
    dirty: bool = True
    unmounted: bool = False
    # The caller's with-body when this fiber renders as an authored container,
    # kept so a render of its own (state, store) re-attaches the same body.
    body_children: list[_EmitItem] | None = None
    route_owner: _ComponentFiber | None = None
    layout_dependency: _ComponentFiber | None = None
    uses_authored_routing: bool = False


_ChildFiber = _ComponentFiber | _NativeFiber | _GroupFiber | _AdvertFiber
_OwnerFiber = _ComponentFiber | _NativeFiber | _GroupFiber


# ---------------------------------------------------------------------------
# Per-render Staging Frame & SlotRuntimeContext Adapter
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class _RenderAttemptFrame:
    """Per-body staged mutations (committed only if the component body returns cleanly)."""

    runtime: DirectRenderContext
    fiber: _ComponentFiber
    attempt: _AttemptResourceLog
    # The fiber's dirty slots at body entry. Invalidations that arrive while the
    # body runs go to ``fiber.dirty_slots`` and survive the commit.
    dirty_slots: set[SlotKey] = field(default_factory=set)
    dirty_enclosing_slots: frozenset[Any] = frozenset()
    has_authored_call: bool = False
    staged_hooks: dict[SlotKey, Any] | None = None
    staged_hook_enclosing: dict[SlotKey, tuple[Any, ...]] | None = None
    staged_slot_locals: dict[SlotKey, dict[str, Any]] | None = None
    staged_effects: dict[SlotKey, _EffectEntry] | None = None
    staged_event_handlers: dict[SlotKey, Callable[..., Any]] | None = None
    staged_providers: dict[tuple[Any, KeyPath, AppContextKey[Any]], _ContextProvider] | None = None
    staged_provider_updates: list[tuple[_ContextProvider, Any]] | None = None
    staged_keyed_prev_values: dict[SlotKey, dict[Any, Any]] | None = None
    tentative_subscriptions: list[_SubscriptionHook] | None = None
    replaced_subscriptions: list[_SubscriptionHook] | None = None
    visited_hook_keys: set[SlotKey] | None = None
    visited_slot_local_keys: set[SlotKey] | None = None
    visited_effect_keys: set[SlotKey] | None = None
    visited_event_handler_keys: set[SlotKey] | None = None
    visited_provider_keys: set[tuple[Any, KeyPath, AppContextKey[Any]]] | None = None
    read_providers: set[_ContextProvider] | None = None
    # New values (and read providers) of retained subscriptions. Committed with
    # the body, so a body that raises leaves ``last_value`` as last rendered and
    # its retry still sees the change as dirty.
    staged_subscription_values: list[tuple[_SubscriptionHook, Any, frozenset[_ContextProvider] | None]] | None = None
    committed: bool = False

    def stage_subscription_value(
        self,
        entry: _SubscriptionHook,
        value: Any,
        read_providers: frozenset[_ContextProvider] | None,
    ) -> None:
        if self.staged_subscription_values is None:
            self.staged_subscription_values = [(entry, value, read_providers)]
        else:
            self.staged_subscription_values.append((entry, value, read_providers))

    def stage_hook(self, key: SlotKey, value: Any) -> None:
        if self.staged_hooks is None:
            self.staged_hooks = {key: value}
        else:
            self.staged_hooks[key] = value

    def visit_hook(self, key: SlotKey) -> None:
        if self.visited_hook_keys is None:
            self.visited_hook_keys = {key}
        else:
            self.visited_hook_keys.add(key)

    def add_read_provider(self, prov: _ContextProvider) -> None:
        if self.read_providers is None:
            self.read_providers = {prov}
        else:
            self.read_providers.add(prov)

    def get_slot_locals_for_read(self, slot_key: SlotKey) -> dict[str, Any]:
        if self.staged_slot_locals is not None:
            staged = self.staged_slot_locals.get(slot_key)
            if staged is not None:
                return staged
        existing = self.fiber.slot_locals.get(slot_key)
        # A copy keeps its source's lineage; a fresh map starts a new one.
        copy_map = dict(existing) if existing is not None else {_LOCALS_LINEAGE: object()}
        if self.staged_slot_locals is None:
            self.staged_slot_locals = {slot_key: copy_map}
        else:
            self.staged_slot_locals[slot_key] = copy_map
        return copy_map


class _DirectSlotProxy:
    __slots__ = ("slot_id", "_runtime_locals", "invoke_dirty")

    def __init__(self, slot_id: Any, locals_map: dict[str, Any] | None) -> None:
        self.slot_id = slot_id
        self._runtime_locals = locals_map
        self.invoke_dirty = False


class _DirectSlotContext:
    """Lightweight ``SlotRuntimeContext`` injected into hooks/helpers."""

    __slots__ = ("_frame", "_scope", "_slot_key", "_fiber", "_runtime", "slot", "_lineage")

    def __init__(self, frame: _RenderAttemptFrame, scope: _DirectScopeCtx, slot_key: SlotKey) -> None:
        self._frame = frame
        self._scope = scope
        self._slot_key = slot_key
        self._fiber = frame.fiber
        self._runtime = frame.runtime
        self.slot = _DirectSlotProxy(slot_id=slot_key, locals_map=None)
        existing = frame.fiber.slot_locals.get(slot_key)
        # The slot instance this context belongs to. Bound when the context
        # first touches its locals if the slot has none yet.
        self._lineage: object | None = None if existing is None else existing.get(_LOCALS_LINEAGE)

    def _ensure_staged_locals(self) -> dict[str, Any]:
        staged = self.slot._runtime_locals
        if staged is None:
            if self._frame.visited_slot_local_keys is None:
                self._frame.visited_slot_local_keys = {self._slot_key}
            else:
                self._frame.visited_slot_local_keys.add(self._slot_key)
            staged = self._frame.get_slot_locals_for_read(self._slot_key)
            self.slot._runtime_locals = staged
            self._lineage = staged.get(_LOCALS_LINEAGE)
        return staged

    def _slot_retired(self) -> bool:
        """True once the slot instance this context was created for has been retired.

        A retired conditional or loop slot that is later re-created at the same
        key is a new instance; late callbacks from the old one must not touch it.
        """
        if not self._frame.committed or self._lineage is None:
            return False
        live = self._fiber.slot_locals.get(self._slot_key)
        return live is None or live.get(_LOCALS_LINEAGE) is not self._lineage

    def _live_locals(self) -> dict[str, Any]:
        if not self._frame.committed:
            return self._ensure_staged_locals()
        if self._slot_retired():
            # Reads see the retired instance's last values; writes go nowhere live.
            stale = self.slot._runtime_locals
            if stale is None:
                stale = {}
                self.slot._runtime_locals = stale
            return stale
        live = self._fiber.slot_locals.get(self._slot_key)
        if live is not None:
            return live
        return self._ensure_staged_locals()

    def get_or_init_local(self, key: str, factory: Callable[[], Any]) -> Any:
        locals_map = self._live_locals()
        if key not in locals_map:
            locals_map[key] = factory()
        return locals_map[key]

    def get_local(self, key: str, default: object | None = None) -> object | None:
        return self._live_locals().get(key, default)

    def set_local(self, key: str, value: object) -> None:
        self._live_locals()[key] = value

    def _defer_state_change(self, apply: Callable[[], None]) -> bool:
        return defer_state_change(lambda: self._runtime, apply)

    def invalidate(self) -> None:
        if self._runtime._closed or self._fiber.unmounted:
            return
        if self._runtime.post_if_off_render_thread(self.invalidate):
            return
        if self._runtime._closed or self._fiber.unmounted or self._slot_retired():
            return
        self._fiber.dirty_slots.add(self._slot_key)
        self._runtime._schedule_dirty(self._fiber)

    def stable_local_id(self, key: str) -> tuple[Any, str]:
        return (self._slot_key, key)

    def get_app_context(self, key: AppContextKey[Any]) -> Any:
        return self._runtime.app_context_store.get(key)

    def has_app_context(self, key: AppContextKey[Any]) -> bool:
        return self._runtime.app_context_store.has(key)

    def get_authored_app_context(self, key: AppContextKey[Any]) -> Any:
        provider = self._scope.providers.get(key)
        if provider is None:
            raise LookupError(f"no authored app context for key {key.debug_name!r}")
        self._frame.add_read_provider(provider)
        return provider.value

    def has_authored_app_context(self, key: AppContextKey[Any]) -> bool:
        provider = self._scope.providers.get(key)
        if provider is not None:
            self._frame.add_read_provider(provider)
            return True
        return False

    def authored_app_context_ref(self, key: AppContextKey[Any]) -> ExternalStoreRef[Any]:
        provider = self._scope.providers.get(key)
        if provider is None:
            raise LookupError(f"no authored app context for key {key.debug_name!r}")
        self._frame.add_read_provider(provider)
        # Provider subscriber invalidation already marks this fiber dirty on value change.
        return ExternalStoreRef(
            identity=provider,
            subscribe=lambda _listener: (lambda: None),
            get=lambda: provider.value,
        )

    def current_slot_id(self) -> Any:
        return self._slot_key


# ---------------------------------------------------------------------------
# Direct __pyr_ctx Protocol (Matches Existing Lowering Verbatim)
# ---------------------------------------------------------------------------


def _build_sparse_widget_props(
    desc: DirectWidgetDescriptor,
    args: tuple[Any, ...],
    kwargs: dict[str, Any],
) -> dict[str, Any]:
    if not args:
        return {k: v for k, v in kwargs.items() if v is not MISSING}
    props = {k: v for k, v in kwargs.items() if v is not MISSING}
    for name, val in zip(desc.pos_param_names, args):
        if val is not MISSING:
            props[name] = val
    return props


def _args_any_dirty(dirt_args: Args[Any]) -> bool:
    for v in dirt_args.args:
        if v:
            return True
    for v in dirt_args.kwds.values():
        if v:
            return True
    return False


class _DirectSlotCallHandle:
    __slots__ = ("_value", "_dirty")

    def __init__(self, value: Any, dirty: bool) -> None:
        self._value = value
        self._dirty = dirty

    def eval(self) -> Any:
        return self._value

    def dirty(self) -> bool:
        return self._dirty


class _DirectSlotExpr:
    """Lightweight fluent builder matching the existing lowering's ``slot_expr``."""

    __slots__ = (
        "_scope",
        "_eval_fn",
        "_dirty_fn",
        "_dm",
        "_single_var",
        "_single_handle",
        "_handles",
    )

    def __init__(
        self,
        scope: _DirectScopeCtx,
        eval_fn: Callable[..., Any],
        dirty_fn: Callable[..., Any],
    ) -> None:
        self._scope = scope
        self._eval_fn = eval_fn
        self._dirty_fn = dirty_fn
        self._dm: Any = None
        self._single_var: str | None = None
        self._single_handle: _DirectSlotCallHandle | None = None
        self._handles: dict[str, _DirectSlotCallHandle] | None = None

    def _invoke_provider_builder(
        self,
        builder: Callable[..., Any],
        _label: str,
        *,
        callable_only: bool = False,
    ) -> Any:
        del callable_only
        if self._handles is not None:
            return builder(**self._handles)
        if self._single_handle is not None:
            return builder(**{self._single_var or "__pyr_v1__": self._single_handle})
        return builder()

    def slot_call(
        self,
        var_name: str,
        provider: Any,
        params_fn: Callable[[], Args[Any]],
        params_dirt_fn: Callable[[], Args[Any]],
        *,
        slot_id: Any,
    ) -> _DirectSlotExpr:
        scope = self._scope
        frame = scope.frame
        fiber = frame.fiber
        runtime = frame.runtime
        slot_key: SlotKey = (slot_id, scope.key_path)
        frame.visit_hook(slot_key)
        if scope.enclosing_slots:
            if frame.staged_hook_enclosing is None:
                frame.staged_hook_enclosing = {slot_key: scope.enclosing_slots}
            else:
                frame.staged_hook_enclosing[slot_key] = scope.enclosing_slots

        if isinstance(provider, LiteralFunctionProvider):
            callee = provider.func
            fn_dirty = False
        else:
            callee = provider.get_func(self)
            fn_dirty = bool(provider.get_dirty(self))

        existing = None if frame.staged_hooks is None else frame.staged_hooks.get(slot_key)
        if existing is None:
            existing = fiber.hooks.get(slot_key)

        dirty_slots = frame.dirty_slots
        # Fast path 1: built-in use_state(initial)
        if callee is _get_builtin_use_state():
            if isinstance(existing, _StateHook):
                is_dirty = slot_key in dirty_slots
                handle = _DirectSlotCallHandle((existing.value, existing.setter), is_dirty)
            else:
                params = params_fn()
                if params.kwds or len(params.args) != 1:
                    # Fallback to general SlotRuntimeContext injection for non-standard kwargs.
                    handle = self._eval_general_slot_call(
                        callee, slot_key, params, existing, fn_dirty=True, params_dirty=True
                    )
                else:
                    hook = _StateHook(
                        slot_key=slot_key,
                        value=params.args[0],
                        fiber=fiber,
                        runtime=runtime,
                    )
                    frame.stage_hook(slot_key, hook)
                    handle = _DirectSlotCallHandle((hook.value, hook.setter), True)
        # Fast path 2: retained ExternalStoreRef subscription (e.g., use_grip) when params didn't change
        elif (
            isinstance(existing, _SubscriptionHook)
            and existing.active
            and not fn_dirty
            and not _args_any_dirty(params_dirt_fn())
            and _PROVIDER_DIRTY not in dirty_slots
        ):
            if existing.read_providers:
                if frame.read_providers is None:
                    frame.read_providers = set(existing.read_providers)
                else:
                    frame.read_providers.update(existing.read_providers)
            if slot_key in dirty_slots:
                new_val = read_render_input(runtime, existing, existing.get)
                is_dirty = values_changed(existing.last_value, new_val)
                frame.stage_subscription_value(existing, new_val, None)
                handle = _DirectSlotCallHandle(new_val, is_dirty)
            else:
                handle = _DirectSlotCallHandle(existing.last_value, False)
        else:
            params_dirty = fn_dirty or _args_any_dirty(params_dirt_fn())
            if (
                isinstance(existing, _CachedCallHook)
                and not params_dirty
                and slot_key not in dirty_slots
                and slot_key not in fiber.slot_locals
                and slot_key not in fiber.effects
            ):
                handle = _DirectSlotCallHandle(existing.last_value, False)
            else:
                params = params_fn()
                handle = self._eval_general_slot_call(
                    callee, slot_key, params, existing, fn_dirty=fn_dirty, params_dirty=params_dirty
                )

        if self._single_handle is None and self._handles is None:
            self._single_var = var_name
            self._single_handle = handle
        else:
            if self._handles is None:
                assert self._single_var is not None and self._single_handle is not None
                self._handles = {self._single_var: self._single_handle}
                self._single_var = None
                self._single_handle = None
            self._handles[var_name] = handle
        return self

    def _eval_general_slot_call(
        self,
        callee: Any,
        slot_key: SlotKey,
        params: Args[Any],
        existing: Any,
        *,
        fn_dirty: bool,
        params_dirty: bool,
    ) -> _DirectSlotCallHandle:
        del fn_dirty, params_dirty
        scope = self._scope
        frame = scope.frame
        fiber = frame.fiber
        runtime = frame.runtime

        param_name = runtime_context_param_name(
            callee,
            cache_attr_name=_CTX_PARAM_CACHE_ATTR,
            runtime_context_annotation=SlotRuntimeContext,
        )
        # Record the providers this call reads on its own, even when an earlier
        # slot of the same body already read them: provider changes mark the
        # reading slots dirty by these sets.
        outer_reads = frame.read_providers
        frame.read_providers = None
        try:
            if param_name is not None and param_name not in params.kwds:
                kwds = dict(params.kwds)
                kwds[param_name] = _DirectSlotContext(frame, scope, slot_key)
                result = callee(*params.args, **kwds)
            else:
                result = callee(*params.args, **params.kwds)
        finally:
            call_reads = frame.read_providers
            if outer_reads is None:
                frame.read_providers = call_reads
            else:
                if call_reads:
                    outer_reads.update(call_reads)
                frame.read_providers = outer_reads
        call_read_providers = frozenset(call_reads) if call_reads else frozenset()

        if isinstance(result, ExternalStoreRef):
            if (
                isinstance(existing, _SubscriptionHook)
                and existing.identity is result.identity
                and existing.active
            ):
                new_val = read_render_input(runtime, existing, result.get)
                is_dirty = values_changed(existing.last_value, new_val)
                frame.stage_subscription_value(existing, new_val, call_read_providers or None)
                return _DirectSlotCallHandle(new_val, is_dirty)

            def on_change() -> None:
                if runtime._closed or fiber.unmounted or not entry.active:
                    return
                if runtime.post_if_off_render_thread(on_change):
                    return
                if defer_state_change(lambda: runtime, on_change):
                    return
                if runtime._closed or fiber.unmounted or not entry.active:
                    return
                if fiber.hooks.get(slot_key) is not entry:
                    return
                fiber.dirty_slots.add(slot_key)
                runtime._schedule_dirty(fiber)

            # A delivery during subscribe() is fenced out (the entry is not yet
            # committed); the commit re-reads the store and reschedules if needed.
            cur_val = result.get()
            entry = _SubscriptionHook(
                slot_key=slot_key,
                identity=result.identity,
                get=result.get,
                unsubscribe=lambda: None,
                last_value=cur_val,
                read_providers=call_read_providers,
                active=True,
            )
            entry.unsubscribe = result.subscribe(on_change)
            if frame.tentative_subscriptions is None:
                frame.tentative_subscriptions = [entry]
            else:
                frame.tentative_subscriptions.append(entry)
            if isinstance(existing, _SubscriptionHook) and existing.active:
                if frame.replaced_subscriptions is None:
                    frame.replaced_subscriptions = [existing]
                else:
                    frame.replaced_subscriptions.append(existing)
            frame.stage_hook(slot_key, entry)
            return _DirectSlotCallHandle(cur_val, True)

        if isinstance(result, UseEffectRequest):
            if frame.visited_effect_keys is None:
                frame.visited_effect_keys = {slot_key}
            else:
                frame.visited_effect_keys.add(slot_key)
            old_eff = fiber.effects.get(slot_key)
            if old_eff is None:
                eff_entry = _EffectEntry(
                    effect_fn=result.effect_fn, deps=result.deps, cleanup=None, needs_run=True
                )
            else:
                # Compare with the deps of the last run: an earlier render in
                # this flush may have scheduled work that has not run yet.
                needs_run = (
                    result.deps is None
                    or not old_eff.has_run
                    or old_eff.ran_deps is None
                    or values_changed(old_eff.ran_deps, result.deps)
                )
                eff_entry = _EffectEntry(
                    effect_fn=result.effect_fn,
                    deps=result.deps,
                    cleanup=old_eff.cleanup,
                    needs_run=needs_run,
                    ran_deps=old_eff.ran_deps,
                    has_run=old_eff.has_run,
                )
            if frame.staged_effects is None:
                frame.staged_effects = {slot_key: eff_entry}
            else:
                frame.staged_effects[slot_key] = eff_entry
            return _DirectSlotCallHandle(None, False)

        if isinstance(result, PyrolyzeMountAdvertisementRequest):
            advert = PyrolyzeMountAdvertisement(
                key=result.key,
                selectors=result.selectors,
                default=result.default,
                source_slot_id=(id(frame.fiber), slot_key),
                surface_owner_id=id(frame.fiber),
                expose=result.expose,
            )
            scope.emit_target.append(
                _MountAdvertEmit(slot_id=slot_key[0], key_path=scope.key_path, advertisement=advert)
            )
            return _DirectSlotCallHandle(advert, True)

        is_dirty = (
            not isinstance(existing, _CachedCallHook)
            or values_changed(existing.last_value, result)
            or slot_key in frame.dirty_slots
        )
        frame.stage_hook(slot_key, _CachedCallHook(last_value=result))
        return _DirectSlotCallHandle(result, is_dirty)

    def apply_dirt_sink(self, dm: Any) -> _DirectSlotExpr:
        self._dm = dm
        return self

    def evaluate(self, *target_names: str) -> Any:
        if self._single_handle is not None:
            val = self._eval_fn(self._single_handle)
            is_dirty = bool(self._dirty_fn(self._single_handle))
        elif self._handles is not None:
            val = self._eval_fn(**self._handles)
            is_dirty = bool(self._dirty_fn(**self._handles))
        else:
            val = self._eval_fn()
            is_dirty = bool(self._dirty_fn())
        if self._dm is not None and target_names:
            bind = self._dm.bind
            for name in target_names:
                setattr(bind, name, is_dirty)
        return val


class _DirectScopeCtx:
    """Implements the compiled ``__pyr_ctx`` interface onto a ``_RenderAttemptFrame``."""

    __slots__ = (
        "frame",
        "emit_target",
        "key_path",
        "mount_selectors",
        "providers",
        "existing_owner",
        "depth",
        "enclosing_slots",
        "hosts_body",
        "authored_body",
    )

    def __init__(
        self,
        frame: _RenderAttemptFrame,
        emit_target: list[_EmitItem],
        key_path: KeyPath,
        mount_selectors: tuple[SlotSelector, ...] | None,
        providers: dict[AppContextKey[Any], _ContextProvider],
        existing_owner: _OwnerFiber | None,
        depth: int,
        enclosing_slots: tuple[Any, ...] = (),
        *,
        hosts_body: bool = False,
        authored_body: bool = False,
    ) -> None:
        self.frame = frame
        self.emit_target = emit_target
        self.key_path = key_path
        self.mount_selectors = mount_selectors
        self.providers = providers
        self.existing_owner = existing_owner
        self.depth = depth
        self.enclosing_slots = enclosing_slots
        # The top-level scope of an authored container helper: its root must
        # be emitted (not retained) so the caller's with-body can attach to it.
        self.hosts_body = hosts_body
        # The with-body of an authored container: as in Transactional Mode, a
        # raw call_native here would be a second root of the helper.
        self.authored_body = authored_body

    def _mark_body_entered(self) -> None:
        pass

    def pass_scope(self) -> Any:
        return _NOOP_CM

    def slot_expr(
        self,
        expr_slot_id: Any,
        eval_fn: Callable[..., Any],
        dirty_fn: Callable[..., Any],
    ) -> _DirectSlotExpr:
        del expr_slot_id
        self._mark_body_entered()
        return _DirectSlotExpr(self, eval_fn, dirty_fn)

    def slot_needs_execution(self, slot_id: Any) -> bool:
        self._mark_body_entered()
        if self.hosts_body or slot_id in self.frame.dirty_enclosing_slots:
            return True
        if self.existing_owner is None:
            return True
        ch = self.existing_owner.child_by_key.get((slot_id, self.key_path))
        if ch is None:
            return True
        if isinstance(ch, _ComponentFiber):
            return ch.dirty
        return False

    def retain_slot(self, slot_id: Any) -> None:
        self._mark_body_entered()
        self.emit_target.append(_RetainEmit(slot_id=slot_id, key_path=self.key_path))

    def event_handler_binding(
        self,
        slot_id: Any,
        *,
        dirty: bool,
        callback: Callable[..., Any],
    ) -> Callable[..., Any]:
        self._mark_body_entered()
        frame = self.frame
        slot_key: SlotKey = (slot_id, self.key_path)
        if frame.visited_event_handler_keys is None:
            frame.visited_event_handler_keys = {slot_key}
        else:
            frame.visited_event_handler_keys.add(slot_key)
        existing = None if frame.staged_event_handlers is None else frame.staged_event_handlers.get(slot_key)
        if existing is None:
            existing = frame.fiber.event_handlers.get(slot_key)
        if existing is not None and not dirty:
            return existing
        if frame.staged_event_handlers is None:
            frame.staged_event_handlers = {slot_key: callback}
        else:
            frame.staged_event_handlers[slot_key] = callback
        return callback

    def _widget_props(
        self, desc: DirectWidgetDescriptor, args: tuple[Any, ...], kwargs: dict[str, Any]
    ) -> dict[str, Any]:
        props = _build_sparse_widget_props(desc, args, kwargs)
        if "motion" in props:
            from pyrolyze.motion import _validate_motion
            _validate_motion(desc.spec, props["motion"])
        if self.providers:
            for key, provider in self.providers.items():
                if isinstance(key, _NativePropKey) and key.prop_name in desc.spec.props:
                    props[key.prop_name] = key.bind(props.get(key.prop_name, MISSING), provider.native_sources)
        return props

    def call_native(
        self,
        factory: Callable[..., Any],
        *args: Any,
        **kwargs: Any,
    ) -> None:
        self._mark_body_entered()
        call_site_id = kwargs.pop("__pyr_call_site_id", None)
        result = factory(*args, **kwargs)
        if result is None:
            return None
        if not isinstance(result, UIElement):
            raise TypeError(
                f"call_native factory must return UIElement or None; got {type(result).__name__}"
            )
        if self.authored_body and not self.frame.runtime.app_context_store.has(AUTHORED_MOUNT_ENGINE):
            raise RuntimeError("native container helpers must emit exactly one root UIElement")
        slot_id = ("native_call", call_site_id) if result.slot_id is None else result.slot_id
        self.emit_target.append(
            _native_tree_emission(result, slot_id, self.key_path, self.mount_selectors, call_site_id)
        )
        return None

    def component_call(
        self,
        slot_id: Any,
        callee: Any,
        *args: Any,
        dirty_state: Any = None,
        _pyr_param_names: tuple[str, ...] | None = None,
        _pyr_args_dirty: tuple[Any, ...] | None = None,
        _pyr_kwargs_dirty: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        self._mark_body_entered()
        is_cast = getattr(callee, _PYROLYZE_INTRINSIC_CAST, False)
        if is_cast:
            callee, args, kwargs = _resolve_intrinsic_cast_call(callee, args, kwargs)
        if callee is None:
            return None
        raw_fn = getattr(callee, "__func__", callee)
        widget_desc = getattr(raw_fn, "_pyrolyze_direct_widget", None)
        if widget_desc is not None:
            props = self._widget_props(widget_desc, args, kwargs)
            self.emit_target.append(
                _NativeEmit(
                    slot_id=slot_id,
                    key_path=self.key_path,
                    kind=widget_desc.kind,
                    props=props,
                    children=[],
                    mount_selectors=self.mount_selectors,
                )
            )
            return

        meta = getattr(callee, "_pyrolyze_meta", None)
        if isinstance(meta, ComponentMetadata):
            # Cast-site dirt can be keyed to component()'s signature rather than the target's.
            resolved_dirty = _EMPTY_DIRTY_STATE if is_cast else _resolve_call_dirty_state(
                meta, dirty_state, _pyr_param_names, _pyr_args_dirty, _pyr_kwargs_dirty
            )
            self.emit_target.append(
                _ComponentEmit(
                    slot_id=slot_id,
                    key_path=self.key_path,
                    meta=meta,
                    args=args,
                    kwargs=kwargs,
                    dirty_state=resolved_dirty,
                    mount_selectors=self.mount_selectors,
                    providers=self.providers,
                    is_classmethod_owner=getattr(callee, "__self__", None),
                )
            )
            return
        raise RuntimeError(f"unsupported component_call target {callee!r}")

    def container_call(
        self,
        slot_id: Any,
        callee: Any,
        *args: Any,
        dirty_state: Any = None,
        _pyr_param_names: tuple[str, ...] | None = None,
        _pyr_args_dirty: tuple[Any, ...] | None = None,
        _pyr_kwargs_dirty: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> _ScopeWrapperCM | None:
        self._mark_body_entered()
        is_cast = getattr(callee, _PYROLYZE_INTRINSIC_CAST, False)
        if is_cast:
            callee, args, kwargs = _resolve_intrinsic_cast_call(callee, args, kwargs)
        if callee is None:
            return None
        # 1. mount(*selectors)
        if callee is _mount_fn:
            if kwargs:
                raise TypeError("mount() does not accept keyword arguments")
            selectors = validate_mount_selectors(*args)
            group = _GroupEmit(
                slot_id=slot_id,
                key_path=self.key_path,
                children=[],
                mount_selectors=selectors,
            )
            self.emit_target.append(group)
            existing_grp: _GroupFiber | None = None
            if self.existing_owner is not None:
                found = self.existing_owner.child_by_key.get((slot_id, self.key_path))
                if isinstance(found, _GroupFiber):
                    existing_grp = found
            return _ScopeWrapperCM(
                _DirectScopeCtx(
                    self.frame,
                    group.children,
                    self.key_path,
                    None,  # selectors live on group itself
                    self.providers,
                    existing_grp,
                    self.depth,
                    (*self.enclosing_slots, slot_id),
                    hosts_body=self.hosts_body,
                )
            )

        # 2. Generated catalog container widget (e.g., Qt.CQWidget, Qt.CQVBoxLayout)
        raw_fn = getattr(callee, "__func__", callee)
        widget_desc = getattr(raw_fn, "_pyrolyze_direct_widget", None)
        if widget_desc is not None:
            props = self._widget_props(widget_desc, args, kwargs)
            item = _NativeEmit(
                slot_id=slot_id,
                key_path=self.key_path,
                kind=widget_desc.kind,
                props=props,
                children=[],
                mount_selectors=self.mount_selectors,
            )
            self.emit_target.append(item)
            existing_nf: _NativeFiber | None = None
            if self.existing_owner is not None:
                found = self.existing_owner.child_by_key.get((slot_id, self.key_path))
                if isinstance(found, _NativeFiber):
                    item.previous = found
                    if not self.frame.runtime.engine.direct_would_remount(
                        found.mounted, widget_desc.kind, props
                    ):
                        existing_nf = found
            return _ScopeWrapperCM(
                _DirectScopeCtx(
                    self.frame,
                    item.children,
                    self.key_path,
                    None,  # mount selectors consumed by container itself
                    self.providers,
                    existing_nf,
                    self.depth,
                    (*self.enclosing_slots, slot_id),
                    hosts_body=self.hosts_body,
                )
            )

        # 3. Authored @pyrolyze container component (e.g., CBox calling call_native)
        meta = getattr(callee, "_pyrolyze_meta", None)
        if isinstance(meta, ComponentMetadata):
            self.frame.has_authored_call = True
            resolved_dirty = _EMPTY_DIRTY_STATE if is_cast else _resolve_call_dirty_state(
                meta, dirty_state, _pyr_param_names, _pyr_args_dirty, _pyr_kwargs_dirty
            )
            slot_children: list[_EmitItem] = []
            # The with-body runs against the container's current root; the
            # helper renders afterwards and may pick another root (adopted).
            existing_child_owner: _NativeFiber | None = None
            if self.existing_owner is not None:
                found = self.existing_owner.child_by_key.get((slot_id, self.key_path))
                if isinstance(found, _ComponentFiber):
                    existing_child_owner = _container_root_native(found)
            self.emit_target.append(
                _ComponentEmit(
                    slot_id=slot_id,
                    key_path=self.key_path,
                    meta=meta,
                    args=args,
                    kwargs=kwargs,
                    dirty_state=resolved_dirty,
                    mount_selectors=self.mount_selectors,
                    providers=self.providers,
                    is_classmethod_owner=getattr(callee, "__self__", None),
                    slot_children=slot_children,
                    body_host=existing_child_owner,
                )
            )
            return _ScopeWrapperCM(
                _DirectScopeCtx(
                    self.frame,
                    slot_children,
                    self.key_path,
                    None,
                    self.providers,
                    existing_child_owner,
                    self.depth,
                    (*self.enclosing_slots, slot_id),
                    hosts_body=self.frame.runtime.app_context_store.has(AUTHORED_MOUNT_ENGINE),
                    authored_body=True,
                )
            )
        raise RuntimeError(f"unsupported container_call target {callee!r}")

    def open_app_context_override(
        self,
        slot_id: Any,
        keys: tuple[Any, ...],
        *values: Any,
    ) -> _ScopeWrapperCM:
        self._mark_body_entered()
        if len(keys) != len(values):
            raise TypeError(
                f"app_context_override expected {len(keys)} values; received {len(values)}"
            )
        frame = self.frame
        fiber = frame.fiber
        next_providers = dict(self.providers)
        for key, next_val in zip(keys, values, strict=True):
            if isinstance(key, _NativePropKey):
                key.validate(next_val)
            prov_key = (slot_id, self.key_path, key)
            if frame.visited_provider_keys is None:
                frame.visited_provider_keys = {prov_key}
            else:
                frame.visited_provider_keys.add(prov_key)
            existing = fiber.context_providers.get(prov_key)
            if existing is not None and existing.key is key:
                provider = existing
                if values_changed(provider.value, next_val):
                    if frame.staged_provider_updates is None:
                        frame.staged_provider_updates = [(provider, next_val)]
                    else:
                        frame.staged_provider_updates.append((provider, next_val))
                    provider.value = next_val
            else:
                provider = _ContextProvider(key=key, value=next_val)
                if isinstance(key, _NativePropKey):
                    parent = self.providers.get(key)
                    outer = parent.native_sources if parent is not None else ()
                    provider.native_sources = (*outer, Drip(initial=next_val, elide_policy="equality"))
            if frame.staged_providers is None:
                frame.staged_providers = {prov_key: provider}
            else:
                frame.staged_providers[prov_key] = provider
            next_providers[key] = provider

        group = _GroupEmit(
            slot_id=slot_id,
            key_path=self.key_path,
            children=[],
            mount_selectors=None,
        )
        self.emit_target.append(group)
        existing_grp: _GroupFiber | None = None
        if self.existing_owner is not None:
            found = self.existing_owner.child_by_key.get((slot_id, self.key_path))
            if isinstance(found, _GroupFiber):
                existing_grp = found
        return _ScopeWrapperCM(
            _DirectScopeCtx(
                frame,
                group.children,
                self.key_path,
                self.mount_selectors,
                next_providers,
                existing_grp,
                self.depth,
                (*self.enclosing_slots, slot_id),
                hosts_body=self.hosts_body,
            )
        )

    def keyed_loop(
        self,
        slot_id: Any,
        items: Iterable[Any],
        *,
        key_fn: Callable[[Any], Any],
    ) -> list[_DirectKeyedIterCtx]:
        self._mark_body_entered()
        frame = self.frame
        loop_key: SlotKey = (slot_id, self.key_path)
        prev_vals = frame.fiber.keyed_prev_values.get(loop_key)
        next_vals: dict[Any, Any] = {}

        loop_group = _GroupEmit(
            slot_id=slot_id,
            key_path=self.key_path,
            children=[],
            mount_selectors=None,
        )
        self.emit_target.append(loop_group)
        existing_loop_grp: _GroupFiber | None = None
        if self.existing_owner is not None:
            found = self.existing_owner.child_by_key.get((slot_id, self.key_path))
            if isinstance(found, _GroupFiber):
                existing_loop_grp = found

        out: list[_DirectKeyedIterCtx] = []
        seen: set[Any] = set()
        for item in items:
            k = key_fn(item)
            if k in seen:
                raise DuplicateKeyError(f"duplicate key {k!r} in keyed loop")
            seen.add(k)
            next_vals[k] = item
            if prev_vals is None or k not in prev_vals:
                val_dirty = _keyed_item_dirty(None, item, has_prev=False)
            else:
                val_dirty = _keyed_item_dirty(prev_vals[k], item, has_prev=True)
            iter_key_path = (*self.key_path, (slot_id, k))
            existing_iter_grp: _GroupFiber | None = None
            if existing_loop_grp is not None:
                found_iter = existing_loop_grp.child_by_key.get((slot_id, iter_key_path))
                if isinstance(found_iter, _GroupFiber):
                    existing_iter_grp = found_iter
            out.append(
                _DirectKeyedIterCtx(
                    frame=frame,
                    loop_emit_target=loop_group.children,
                    loop_slot_id=slot_id,
                    key_path=iter_key_path,
                    mount_selectors=self.mount_selectors,
                    providers=self.providers,
                    existing_owner=existing_iter_grp,
                    depth=self.depth,
                    enclosing_slots=(*self.enclosing_slots, slot_id),
                    item_value=item,
                    item_dirty=val_dirty,
                    hosts_body=self.hosts_body,
                )
            )
        if frame.staged_keyed_prev_values is None:
            frame.staged_keyed_prev_values = {loop_key: next_vals}
        else:
            frame.staged_keyed_prev_values[loop_key] = next_vals
        return out


class _DirectKeyedIterCtx(_DirectScopeCtx):
    __slots__ = (
        "_loop_emit_target",
        "_loop_slot_id",
        "_item_value",
        "_item_dirty",
        "_iter_group",
        "_skipped_candidate",
        "_body_entered",
    )

    def __init__(
        self,
        *,
        frame: _RenderAttemptFrame,
        loop_emit_target: list[_EmitItem],
        loop_slot_id: Any,
        key_path: KeyPath,
        mount_selectors: tuple[SlotSelector, ...] | None,
        providers: dict[AppContextKey[Any], _ContextProvider],
        existing_owner: _GroupFiber | None,
        depth: int,
        enclosing_slots: tuple[Any, ...],
        item_value: Any,
        item_dirty: bool,
        hosts_body: bool,
    ) -> None:
        iter_group = _GroupEmit(
            slot_id=loop_slot_id,
            key_path=key_path,
            children=[],
            mount_selectors=None,
        )
        super().__init__(
            frame,
            iter_group.children,
            key_path,
            mount_selectors,
            providers,
            existing_owner,
            depth,
            enclosing_slots,
            hosts_body=hosts_body,
        )
        self._loop_emit_target = loop_emit_target
        self._loop_slot_id = loop_slot_id
        self._item_value = item_value
        self._item_dirty = item_dirty
        self._iter_group = iter_group
        self._skipped_candidate = False
        self._body_entered = False

    def _mark_body_entered(self) -> None:
        self._body_entered = True

    def pass_scope(self) -> _KeyedIterPassCM:
        return _KeyedIterPassCM(self)

    def current_value(self) -> tuple[bool, Any]:
        return self._item_dirty, self._item_value

    def visit_self_and_dirty(self) -> bool:
        self._skipped_candidate = True
        if self.hosts_body or _any_dirty_tree(self._item_dirty) or self.existing_owner is None:
            return True
        # Check if any hook/slot directly inside this keyed iteration was invalidated.
        prefix = self.key_path
        plen = len(prefix)
        for sk in self.frame.dirty_slots:
            if isinstance(sk, tuple) and len(sk) == 2:
                kp = sk[1]
                if isinstance(kp, tuple) and len(kp) >= plen and kp[:plen] == prefix:
                    return True
        return False

    def _finish_iter(self) -> None:
        if self._skipped_candidate and not self._body_entered and self.existing_owner is not None:
            # The lowered loop took ``continue`` without running the iteration body:
            # retain the existing iteration group and preserve its hooks!
            self._preserve_iter_hooks()
            self._loop_emit_target.append(
                _RetainEmit(slot_id=self._loop_slot_id, key_path=self.key_path)
            )
        else:
            self._loop_emit_target.append(self._iter_group)

    def _preserve_iter_hooks(self) -> None:
        prefix = self.key_path
        plen = len(prefix)
        frame = self.frame
        fiber = frame.fiber
        if fiber.hooks:
            for hk in fiber.hooks:
                if len(hk[1]) >= plen and hk[1][:plen] == prefix:
                    frame.visit_hook(hk)
        if fiber.slot_locals:
            for slk in fiber.slot_locals:
                if len(slk[1]) >= plen and slk[1][:plen] == prefix:
                    if frame.visited_slot_local_keys is None:
                        frame.visited_slot_local_keys = {slk}
                    else:
                        frame.visited_slot_local_keys.add(slk)
        if fiber.effects:
            for ek in fiber.effects:
                if len(ek[1]) >= plen and ek[1][:plen] == prefix:
                    if frame.visited_effect_keys is None:
                        frame.visited_effect_keys = {ek}
                    else:
                        frame.visited_effect_keys.add(ek)
        if fiber.event_handlers:
            for ehk in fiber.event_handlers:
                if len(ehk[1]) >= plen and ehk[1][:plen] == prefix:
                    if frame.visited_event_handler_keys is None:
                        frame.visited_event_handler_keys = {ehk}
                    else:
                        frame.visited_event_handler_keys.add(ehk)
        if fiber.context_providers:
            for pk in fiber.context_providers:
                if len(pk[1]) >= plen and pk[1][:plen] == prefix:
                    if frame.visited_provider_keys is None:
                        frame.visited_provider_keys = {pk}
                    else:
                        frame.visited_provider_keys.add(pk)


class _KeyedIterPassCM:
    __slots__ = ("_iter_ctx",)

    def __init__(self, iter_ctx: _DirectKeyedIterCtx) -> None:
        self._iter_ctx = iter_ctx

    def __enter__(self) -> None:
        return None

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if exc_type is None:
            self._iter_ctx._finish_iter()
        return None


class _ScopeWrapperCM:
    __slots__ = ("_child_scope",)

    def __init__(self, child_scope: _DirectScopeCtx) -> None:
        self._child_scope = child_scope

    def __enter__(self) -> _DirectScopeCtx:
        return self._child_scope

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None


def _resolve_call_dirty_state(
    meta: ComponentMetadata[Any],
    dirty_state: Any,
    param_names: tuple[str, ...] | None,
    args_dirty: tuple[Any, ...] | None,
    kwargs_dirty: dict[str, Any] | None,
) -> Any:
    if dirty_state is not None and getattr(dirty_state, "values", None):
        return dirty_state
    effective_param_names = param_names or meta.param_names
    if effective_param_names and (args_dirty or kwargs_dirty):
        return dirtyof_values(
            build_function_arg_dirty_map(
                effective_param_names,
                args_dirty or (),
                kwargs_dirty or {},
            )
        )
    return dirty_state if dirty_state is not None else _EMPTY_DIRTY_STATE


# ---------------------------------------------------------------------------
# DirectRenderContext
# ---------------------------------------------------------------------------


class DirectRenderContext:
    """Single-root Direct Mode render context executing the unified lowering.

    Failure semantics (DirectModeDesign §4.7):

    - A component body that raises during an update keeps its hooks, children
      and widgets. Each child component is its own isolation boundary, so the
      rest of the flush still renders. The error is raised after the flush.
    - Effects, effect cleanups, unsubscribes and widget lifecycle handlers that
      raise never retire the root. Their errors are raised after the flush.
    - An error from a native operation (a native fault) retires the root: the
      tree is torn down, the host is told through ``on_retired``, and every
      error collected by the flush is raised.
    - A failed ``mount()`` releases everything it acquired and closes the
      context.
    """

    def __init__(
        self,
        *,
        engine: MountableEngine,
        app_context_store: AppContextStore | None = None,
        on_root_replaced: Callable[[MountedMountableNode], None] | None = None,
        on_retired: Callable[[], None] | None = None,
    ) -> None:
        self.engine = engine
        self.app_context_store = app_context_store or AppContextStore()
        self._on_root_replaced = on_root_replaced
        self._on_retired = on_retired
        self._flush_poster: Callable[[Callable[[], None]], None] | None = None
        self._render_thread_id: int | None = get_ident()
        self._root_fiber: _ComponentFiber | None = None
        self._root_mounted: MountedMountableNode | None = None
        self._dirty_fibers: set[_ComponentFiber] = set()
        self._flush_posted = False
        self._active_operation_depth = 0
        self._rearm_flush = False
        self._closed = False
        self._retired = False
        self._retired_on_fault = False
        self._mounting_root = False
        self._pending_effect_fibers: list[_ComponentFiber] = []
        self._posted_callback_threads: set[int] = set()
        # Native nodes created with their ``on_mount`` held (it fires after
        # their children) that have not fired it yet. Releasing one skips its
        # ``on_unmount``, keeping the two paired per native object.
        self._unfired_nodes: dict[int, MountedMountableNode] = {}
        self._deferred_native_syncs: dict[_NativeFiber | None, bool] = {}

    @property
    def root_mounted(self) -> MountedMountableNode | None:
        return self._root_mounted

    @property
    def retired(self) -> bool:
        """True once the tree is torn down: after ``unmount()``, a failed mount or a native fault."""
        return self._retired

    @property
    def retired_on_fault(self) -> bool:
        """True when a native fault retired the root."""
        return self._retired_on_fault

    def set_flush_poster(self, post: Callable[[Callable[[], None]], None]) -> None:
        self._flush_poster = post

    def set_on_retired(self, callback: Callable[[], None] | None) -> None:
        """Set the callback run after a native fault retires the root.

        Hosts use it to run their close path: close app contexts, drop the root
        node and close the window. It runs on the render thread, inside the
        failing flush, after the tree has been torn down.
        """
        self._on_retired = callback

    def post_if_off_render_thread(self, callback: Callable[[], None]) -> bool:
        """Post ``callback`` to the render thread when called from another thread.

        Returns False, and posts nothing, on the render thread and inside a
        posted callback: a poster that runs callbacks synchronously on the
        posting thread must not make a posted callback post itself again.
        """
        post = self._flush_poster
        if post is None or self._render_thread_id is None:
            return False
        thread_id = get_ident()
        posted_threads = self._posted_callback_threads
        if thread_id == self._render_thread_id or thread_id in posted_threads:
            return False

        def run_posted() -> None:
            runner = get_ident()
            nested = runner in posted_threads
            posted_threads.add(runner)
            try:
                callback()
            finally:
                if not nested:
                    posted_threads.discard(runner)

        post(run_posted)
        return True

    def _schedule_dirty(self, fiber: _ComponentFiber) -> None:
        if self._closed or self._retired_on_fault or fiber.unmounted:
            return
        fiber.dirty = True
        boundary = fiber.route_owner or fiber.layout_dependency
        while boundary is not None:
            fiber = boundary
            fiber.dirty = True
            boundary = fiber.route_owner or fiber.layout_dependency
        fiber.scheduled_revision += 1
        self._dirty_fibers.add(fiber)
        if self._active_operation_depth > 0:
            self._rearm_flush = True
            return
        if self._flush_poster is not None and not self._flush_posted:
            self._flush_posted = True
            self._flush_poster(self.run_pending_invalidations)

    def mount(self, component: Any, *args: Any, **kwargs: Any) -> MountedMountableNode:
        meta = getattr(component, "_pyrolyze_meta", None)
        if not isinstance(meta, ComponentMetadata) or meta._func is None:
            raise RuntimeError(
                f"component {getattr(component, '__name__', repr(component))} "
                "was not compiled by PyRolyze"
            )
        if self._closed or self._retired:
            raise RuntimeError(
                "DirectRenderContext is closed; create a new DirectRenderContext to mount again"
            )
        if self._root_fiber is not None or self._mounting_root:
            raise RuntimeError("DirectRenderContext is already mounted; it holds a single root")
        cm_owner = getattr(component, "__self__", None)
        self._render_thread_id = get_ident()
        self._active_operation_depth += 1
        self._mounting_root = True
        attempt = _AttemptResourceLog()
        root = _ComponentFiber(
            slot_id=0,
            key_path=(),
            meta=meta,
            args=args,
            kwargs=kwargs,
            depth=0,
            mount_selectors=None,
            providers={},
            parent_native=None,
            is_classmethod_owner=cm_owner,
            full_path=("root",),
        )
        failures: list[Exception] = []
        lifecycle_errors: list[Exception] = []
        try:
            try:
                with self.engine.direct_collect_lifecycle_errors(lifecycle_errors):
                    self._render_component_fiber(
                        root,
                        dirty_state=_EMPTY_DIRTY_STATE,
                        attempt=attempt,
                        is_initial=True,
                        slot_children=None,
                    )
                    native_nodes = self._root_native_nodes(root)
                    if len(native_nodes) != 1:
                        raise ValueError(
                            "DirectRenderContext requires exactly one root native widget; "
                            f"received {len(native_nodes)}"
                        )
            except _NativeFault as fault:
                failures.append(fault.original)
            except Exception as exc:
                failures.append(exc)
            except BaseException:
                self._discard_failed_mount(root, attempt)
                raise
            failures.extend(lifecycle_errors)
            failures.extend(attempt.effect_errors)
            if not failures:
                self._mounting_root = False
                self._root_fiber = root
                self._root_mounted = native_nodes[0]
                # A mount-time effect failure fails the mount.
                failures.extend(self._run_pending_effects(collect_errors=True))
            if failures:
                self._discard_failed_mount(root, attempt)
                _raise_collected([*failures, *attempt.teardown_errors], "direct mount failures")
            assert self._root_mounted is not None
            return self._root_mounted
        finally:
            self._mounting_root = False
            self._active_operation_depth -= 1
            self._finish_operation()

    def _discard_failed_mount(self, root: _ComponentFiber, attempt: _AttemptResourceLog) -> None:
        """Release everything a failed ``mount()`` acquired and close the context."""
        self._closed = True
        self._retired = True
        self._rearm_flush = False
        self._root_fiber = None
        self._root_mounted = None
        self._dirty_fibers.clear()
        self._pending_effect_fibers.clear()
        attempt.teardown_errors.extend(self._release_fiber(root))
        self._unfired_nodes.clear()

    def _root_native_nodes(self, root: _ComponentFiber) -> list[MountedMountableNode]:
        return [
            item
            for item, _ in self._collect_native_entries(root.child_fibers, None)
            if isinstance(item, MountedMountableNode)
        ]

    def _finish_operation(self) -> None:
        """Run deferred teardown or re-post a flush once the outermost operation ends."""
        if self._active_operation_depth != 0:
            return
        if self._closed:
            if not self._retired:
                self.unmount()
        elif self._rearm_flush:
            self._rearm_flush = False
            if self._flush_poster is not None and not self._flush_posted and self._dirty_fibers:
                self._flush_posted = True
                self._flush_poster(self.run_pending_invalidations)

    def run_pending_invalidations(self) -> None:
        self._flush_posted = False
        if self._closed or self._retired_on_fault or not self._dirty_fibers:
            return
        if self._active_operation_depth > 0:
            self._rearm_flush = True
            return
        # Work re-armed by a pass (an effect that sets state, for example) runs
        # in the next pass of this loop instead of going back through the
        # flush poster, so a poster that runs flushes synchronously (DearPyGui
        # on its render thread) never nests one flush inside another.
        while not (self._closed or self._retired_on_fault) and self._dirty_fibers:
            self._rearm_flush = False
            self._flush_pass()

    def _flush_pass(self) -> None:
        self._render_thread_id = get_ident()
        self._active_operation_depth += 1
        attempt = _AttemptResourceLog()
        fault: Exception | None = None
        unexpected: Exception | None = None
        lifecycle_errors: list[Exception] = []
        try:
            try:
                with self.engine.direct_defer_disposals():
                    with self.engine.direct_collect_lifecycle_errors(lifecycle_errors):
                        try:
                            self._render_dirty_fibers(attempt)
                        except _NativeFault:
                            raise
                        except Exception as exc:
                            # Not from a native operation: report it, but do
                            # not retire the root.
                            unexpected = exc
            except _NativeFault as exc:
                fault = exc.original
            except Exception as exc:
                # Raised by the deferred native disposal itself.
                fault = exc
            attempt.effect_errors.extend(lifecycle_errors)
            if fault is not None:
                self._fault_retire(attempt)
            else:
                attempt.effect_errors.extend(self._run_pending_effects(collect_errors=True))
            errors: list[Exception] = [*attempt.body_errors]
            if fault is not None:
                errors.append(fault)
            if unexpected is not None:
                errors.append(unexpected)
            errors.extend(attempt.effect_errors)
            errors.extend(attempt.teardown_errors)
            _raise_collected(errors, "direct flush failures")
        except BaseException:
            # The loop in ``run_pending_invalidations`` stops here, so hand any
            # re-armed work to the poster.
            self._active_operation_depth -= 1
            self._finish_operation()
            raise
        self._active_operation_depth -= 1
        if self._closed and not self._retired:
            self.unmount()

    def _render_dirty_fibers(self, attempt: _AttemptResourceLog) -> None:
        while self._dirty_fibers:
            if len(self._dirty_fibers) == 1:
                batch = [self._dirty_fibers.pop()]
            else:
                batch = sorted(self._dirty_fibers, key=lambda f: f.depth)
                self._dirty_fibers.clear()
            shared_hosts: dict[_NativeFiber | None, list[_ComponentFiber]] = {}
            can_plan_mounts = self.app_context_store.has(AUTHORED_MOUNT_ENGINE)
            if can_plan_mounts:
                for fiber in batch:
                    if fiber is not self._root_fiber:
                        shared_hosts.setdefault(fiber.parent_native, []).append(fiber)
                shared_hosts = {
                    host: group for host, group in shared_hosts.items()
                    if self._needs_shared_preparation(host, group)
                }
            # An enclosing attempt can reject before queued children run.
            # Carry its exclusions only through this snapshot of the queue.
            batch_error_start = len(attempt.body_errors)
            handled: set[_ComponentFiber] = set()
            rejected: list[dict[_ComponentFiber, int]] = []
            for fiber in batch:
                if self._closed:
                    return
                # Re-armed fibers belong to the next snapshot of the dirty set.
                if (
                    fiber.unmounted or not fiber.dirty or fiber in handled
                    or fiber in self._dirty_fibers
                ):
                    continue
                try:
                    parent = fiber.parent_native
                    group = [
                        candidate for candidate in shared_hosts.get(parent, ())
                        if candidate.dirty and not candidate.unmounted and candidate not in self._dirty_fibers
                    ]
                    inherited = []
                    if parent is not None and len(attempt.body_errors) > batch_error_start:
                        inherited = [
                            error for error in attempt.body_errors[batch_error_start:]
                            if isinstance(error, AuthoredMountError)
                            and error.native_roles is not None
                            and error.native_roles.host is parent.mounted.element
                        ]
                        if inherited and not group:
                            group = [fiber]
                    if group and fiber is not self._root_fiber:
                        owner = self._root_fiber if parent is None else parent
                        assert owner is not None
                        pending = set(group)
                        participants = self._enclosing_participants(owner.child_fibers, pending)
                        handled.update(participants)
                        covered = frozenset(pending.difference(participants))
                        first_rejection = len(rejected)
                        with hold_render_state(self, self._existing_render_inputs(participants)):
                            self._render_shared_mount_host(parent, participants, attempt, inherited, rejected, covered)
                        # A covered rejection consumes that revision in this batch.
                        # Newer input still reopens the linked group below.
                        for revisions in rejected[first_rejection:]:
                            handled.update(revisions)
                    else:
                        input_scope = (
                            hold_render_state(self, self._existing_render_inputs((fiber,)))
                            if can_plan_mounts and fiber is self._root_fiber and len(batch) > 1
                            else _NO_RENDER_SCOPE
                        )
                        with input_scope:
                            self._render_component_fiber(
                                fiber,
                                dirty_state=_clean_dirty_state_for_fiber(fiber),
                                attempt=attempt,
                                is_initial=False,
                                slot_children=None,
                            )
                except _BodyExecutionError as wrapped:
                    attempt.body_errors.append(wrapped.original)
                    if wrapped.rejected:
                        rejected.append(wrapped.rejected)

            # Leaving the input hold delivers notifications queued during
            # preparation and cleanup. Only a newer input reopens a rejection.
            for revisions in rejected:
                if any(f in self._dirty_fibers and f.scheduled_revision > revision
                       for f, revision in revisions.items()):
                    self._dirty_fibers.update(f for f in revisions if f.dirty and not f.unmounted)

    def _needs_shared_preparation(
        self, host: _NativeFiber | None, group: list[_ComponentFiber],
    ) -> bool:
        if host is None:
            # The application host is one attachment with no native parent.
            return len(group) > 1
        return host.authored_roots_seen or (
            len(group) > 1 and (
                self.engine._has_shared_attachment_constraints(host.kind)
                or any(self._contributes_authored_roots(item) for item in group)
            )
        )

    @staticmethod
    def _contributes_authored_roots(fiber: _ComponentFiber | _GroupFiber) -> bool:
        if isinstance(fiber, _ComponentFiber) and fiber.body_children is not None:
            return True
        return any(
            DirectRenderContext._contributes_authored_roots(child)
            for child in fiber.child_fibers
            if isinstance(child, (_ComponentFiber, _GroupFiber))
        )

    @staticmethod
    def _has_accepted_authored_root(fiber: _ComponentFiber | _GroupFiber) -> bool:
        if isinstance(fiber, _ComponentFiber) and fiber.uses_authored_routing:
            return True
        return any(
            DirectRenderContext._has_accepted_authored_root(child)
            for child in fiber.child_fibers
            if isinstance(child, (_ComponentFiber, _GroupFiber))
        )

    @staticmethod
    def _existing_render_inputs(
        children: Iterable[_ChildFiber],
    ) -> Iterable[tuple[object, Callable[[], object]]]:
        for fiber in children:
            if isinstance(fiber, _AdvertFiber):
                continue
            if isinstance(fiber, _ComponentFiber):
                for slot, hook in fiber.hooks.items():
                    if (
                        isinstance(hook, _SubscriptionHook)
                        and hook.active
                        and not isinstance(hook.identity, _ContextProvider)
                    ):
                        read = hook.get if slot in fiber.dirty_slots else lambda hook=hook: hook.last_value
                        yield hook, read
            yield from DirectRenderContext._existing_render_inputs(fiber.child_fibers)

    @staticmethod
    def _enclosing_participants(
        children: list[_ChildFiber], pending: set[_ComponentFiber]
    ) -> list[_ComponentFiber]:
        participants = []
        for child in children:
            if isinstance(child, _ComponentFiber) and child in pending:
                participants.append(child)
            elif isinstance(child, (_ComponentFiber, _GroupFiber)):
                participants.extend(DirectRenderContext._enclosing_participants(child.child_fibers, pending))
        return participants

    def _render_shared_mount_host(
        self,
        host: _NativeFiber | None,
        group: list[_ComponentFiber],
        attempt: _AttemptResourceLog,
        inherited: list[AuthoredMountError],
        rejected: list[dict[_ComponentFiber, int]],
        pending: frozenset[_ComponentFiber],
    ) -> None:
        stages: dict[_ComponentFiber, Generator[list[_EmitItem], None, bool]] = {}
        prepared: list[_PreparedRoot] = []
        proposals: dict[_ComponentFiber, tuple[EmittedNode, ...]] = {}
        neutral_candidates: dict[_ComponentFiber, list[_EmitItem]] = {}
        placement_errors: list[AuthoredMountError] = []
        covered: dict[_ComponentFiber, list[_PreparedRoot]] = {}
        revisions = {fiber: fiber.scheduled_revision for fiber in group}
        claims: dict[_ComponentFiber, frozenset[AttachmentKey]] = {}
        try:
            for fiber in group:
                preparation = _MountPreparation(pending=pending)
                steps = self._component_render_steps(
                    fiber,
                    dirty_state=_clean_dirty_state_for_fiber(fiber),
                    attempt=attempt,
                    is_initial=False,
                    slot_children=None,
                    shared_host=True,
                    mount_preparation=preparation,
                )
                try:
                    emitted = next(steps)
                except _BodyExecutionError as failure:
                    if isinstance(failure.original, _MissingAuthoredMountPlanning):
                        raise
                    if isinstance(failure.original, AuthoredMountError):
                        placement_errors.append(failure.original)
                        rejection = failure.original.native_roles
                        if rejection is not None and host is not None and rejection.host is host.mounted.element:
                            claims[fiber] = rejection.roles
                    else:
                        # An ordinary failure leaves its accepted contribution in place.
                        revisions.pop(fiber)
                        attempt.body_errors.append(failure.original)
                    continue
                if preparation.covered:
                    covered[fiber] = preparation.covered
                stages[fiber] = steps
                # Retained helpers have no emitted call tree. Substitute the
                # staged children at their original positions in the projection.
                retained = self._retained_proposals(preparation, attempt)
                proposals[fiber] = self._project_candidate(
                    fiber, emitted, fiber, attempt, prepared, reuse_prepared=True, retained=retained,
                )
                if not preparation.changed_providers:
                    neutral_candidates[fiber] = emitted

            if not placement_errors and not inherited:
                try:
                    if host is None:
                        assert self._root_fiber is not None
                        roots = self._proposed_attachments(self._root_fiber.child_fibers, proposals)
                        count = _native_element_count(roots)
                        if count != 1 and not (count == 0 and self._allows_empty_root()):
                            raise ValueError(f"application host requires 1 root widget; received {count}")
                    else:
                        self._validate_enclosing_attachments(host, proposals)
                except ValueError as error:
                    name = ", ".join(dict.fromkeys(fiber.meta.name for fiber in group))
                    problem = route_error(name, [fiber.mount_selectors for fiber in group], error)
                    problem.__cause__ = error
                    placement_errors.append(problem)

            attempt.body_errors.extend(placement_errors)
            # Inherited failures already have a diagnostic.
            placement_errors.extend(inherited)
            accepted = list(stages)
            if placement_errors:
                survivors = {
                    fiber for fiber, emitted in neutral_candidates.items()
                    if self._keeps_attachments(fiber, emitted)
                }
                if host is not None:
                    changes = {
                        fiber: proposals[fiber] for fiber in neutral_candidates.keys() - survivors
                    }
                    survivors.update(self._recover_disjoint_roles(host, changes, placement_errors, claims, attempt))
                # Discard the rejected preparation before committing the survivors.
                accepted = []
                for fiber, steps in stages.items():
                    if fiber in survivors:
                        accepted.append(fiber)
                        revisions.pop(fiber)
                    else:
                        if fiber in covered:
                            for problem in placement_errors:
                                linked = self._covered_rejection(
                                    fiber, revisions[fiber], problem, covered[fiber], attempt,
                                )
                                if linked:
                                    revisions.update(linked)
                                    if fiber in claims:
                                        for child in linked:
                                            claims[child] = claims[fiber]
                        steps.close()
                if revisions.keys() <= claims.keys():
                    for related in recovery_role_groups({member: claims[member] for member in revisions}):
                        rejected.append({member: revisions[member] for member in related})
                else:
                    # Host-wide rules cannot be partitioned by mount keys.
                    rejected.append(revisions)
            with self._defer_native_syncs({host}):
                for fiber in accepted:
                    self._apply_component_render(stages[fiber])
                if host is None:
                    self._sync_application_root()
        finally:
            for steps in stages.values():
                steps.close()
            for preparation in prepared:
                preparation.steps.close()

    def _covered_rejection(
        self, owner: _ComponentFiber, revision: int, error: AuthoredMountError,
        plans: list[_PreparedRoot], attempt: _AttemptResourceLog,
    ) -> dict[_ComponentFiber, int] | None:
        """Link the covering revision to staged children writing the failed slots."""
        rejection = error.native_roles
        if rejection is None:
            return None
        claims = {owner: rejection.roles}
        for plan in plans:
            child = plan.fiber
            host = child.parent_native
            if not child.dirty or host is None or host.mounted.element is not rejection.host:
                continue
            nodes = self._project_candidate(
                child, plan.emitted, child, attempt, [], reuse_prepared=True,
            )
            before = replace(rejection.host, children=tuple(self._proposed_attachments(host.child_fibers, {})))
            after = replace(before, children=tuple(self._proposed_attachments(host.child_fibers, {child: nodes})))
            changed = native_role_changes(self.engine, before, after)
            if changed is None or changed:
                claims[child] = rejection.roles if changed is None else changed
        if len(claims) == 1:
            return None
        linked = next(group for group in recovery_role_groups(claims) if owner in group)
        return {member: revision if member is owner else member.scheduled_revision for member in linked}

    def _recover_disjoint_roles(
        self, host: _NativeFiber, proposals: dict[_ComponentFiber, tuple[EmittedNode, ...]],
        errors: list[AuthoredMountError],
        claims: dict[_ComponentFiber, frozenset[AttachmentKey]],
        attempt: _AttemptResourceLog,
    ) -> set[_ComponentFiber]:
        blocked = set()
        for error in errors:
            rejection = error.native_roles
            if rejection is None or rejection.host is not host.mounted.element:
                return set()
            blocked.update(rejection.roles)
        accepted = replace(host.mounted.element, children=tuple(self._proposed_attachments(host.child_fibers, {})))
        disjoint = {}
        for fiber, nodes in proposals.items():
            proposed = replace(accepted, children=tuple(self._proposed_attachments(host.child_fibers, {fiber: nodes})))
            roles = native_role_changes(self.engine, accepted, proposed)
            if roles:
                disjoint[fiber] = roles
                claims[fiber] = roles

        recovered = set()
        for group in recovery_role_groups(disjoint, frozenset(blocked)):
            projected = tuple(self._proposed_attachments(host.child_fibers, {fiber: proposals[fiber] for fiber in group}))
            try:
                validate_attachments(self.engine, replace(accepted, children=projected))
            except NativeCapacityError as error:
                # This is a final disjoint proposal, independent of the
                # original failure. Preserve its own capacity diagnostic.
                error.bind_host(host.mounted.element)
                writers = error.reported_writers(group, disjoint) or group
                problem = route_error(
                    ", ".join(dict.fromkeys(fiber.meta.name for fiber in writers)),
                    [fiber.mount_selectors for fiber in writers], error,
                )
                problem.__cause__ = error
                attempt.body_errors.append(problem)
                errors.append(problem)
                continue
            except (TypeError, ValueError, RuntimeError):
                continue
            recovered.update(group)
        if recovered:
            try:
                self._validate_enclosing_attachments(host, {fiber: proposals[fiber] for fiber in recovered})
            except (TypeError, ValueError, RuntimeError):
                # Restoring accepted contributions can expose a shared rule.
                return set()
        return recovered

    def _keeps_attachments(self, owner: _OwnerFiber, emitted: list[_EmitItem]) -> bool:
        """Recognize prepared work that can apply against the accepted placement."""
        if len(owner.child_fibers) != len(emitted):
            return False
        for child, item in zip(owner.child_fibers, emitted, strict=True):
            if (child.slot_id, child.key_path) != (item.slot_id, item.key_path):
                return False
            if isinstance(item, _RetainEmit):
                continue
            if isinstance(item, _MountAdvertEmit):
                if not isinstance(child, _AdvertFiber) or child.advertisement is not item.advertisement:
                    return False
                continue
            if (
                isinstance(child, _AdvertFiber) or not _compatible_fiber(child, item)
                or child.mount_selectors != item.mount_selectors
            ):
                return False
            if isinstance(item, _ComponentEmit):
                assert isinstance(child, _ComponentFiber)
                if item.relocation is not None or item.prepared_error is not None:
                    return False
                if item.prepared_root is not None and (
                    item.prepared_root.fiber is not child
                    or not self._keeps_attachments(child, item.prepared_root.emitted)
                ):
                    return False
            elif isinstance(item, _NativeEmit):
                assert isinstance(child, _NativeFiber)
                if (
                    item.relocation is not None or item.body_adoption is not None
                    or self.engine.direct_would_remount(child.mounted, item.kind, item.props)
                    or not self._keeps_attachments(child, item.children)
                ):
                    return False
            else:
                assert isinstance(item, _GroupEmit) and isinstance(child, _GroupFiber)
                if not self._keeps_attachments(child, item.children):
                    return False
        return True

    def _validate_enclosing_attachments(
        self, host: _NativeFiber, proposals: dict[_ComponentFiber, tuple[EmittedNode, ...]]
    ) -> None:
        accepted = host.mounted.element
        proposed = replace(accepted, children=tuple(self._proposed_attachments(host.child_fibers, proposals)))
        try:
            validate_attachments(self.engine, proposed, nested=False)
        except NativeCapacityError as error:
            error.bind_host(accepted)
            raise

    @staticmethod
    def _proposed_attachments(
        fibers: list[_ChildFiber], proposals: dict[_ComponentFiber, tuple[EmittedNode, ...]],
        selectors: tuple[SlotSelector, ...] | None = None,
    ) -> Iterable[EmittedNode]:
        def attachments(
            children: list[_ChildFiber], inherited: tuple[SlotSelector, ...] | None
        ) -> Iterable[EmittedNode]:
            for child in children:
                if isinstance(child, _AdvertFiber):
                    yield child.advertisement
                    continue
                selectors = child.mount_selectors if child.mount_selectors is not None else inherited
                if isinstance(child, _ComponentFiber) and child in proposals:
                    nodes = proposals[child]
                    if selectors is None:
                        yield from nodes
                    else:
                        yield MountDirective(selectors, nodes)
                elif isinstance(child, _NativeFiber):
                    yield _with_mount_selector(child.mounted.element, selectors)
                else:
                    yield from attachments(child.child_fibers, selectors)

        return attachments(fibers, selectors)

    def _fault_retire(self, attempt: _AttemptResourceLog) -> None:
        """Retire the root after a native fault and tell the host.

        Called by the flush once its render pass has unwound, so the teardown
        runs even though the flush is still the active operation.
        """
        self._retired_on_fault = True
        self._closed = True
        self._rearm_flush = False
        self._dirty_fibers.clear()
        self._pending_effect_fibers.clear()
        if not self._retired:
            attempt.teardown_errors.extend(self._teardown())
        callback = self._on_retired
        if callback is not None:
            try:
                callback()
            except Exception as exc:
                attempt.teardown_errors.append(exc)

    def unmount(self) -> None:
        """Sole owner of Direct Mode fiber, effect, subscription, and native teardown."""
        self._closed = True
        self._dirty_fibers.clear()
        self._rearm_flush = False
        if self._retired:
            return
        if self._active_operation_depth > 0:
            return
        _raise_collected(self._teardown(), "direct unmount errors")

    def _teardown(self) -> list[Exception]:
        self._retired = True
        self._pending_effect_fibers.clear()
        root = self._root_fiber
        self._root_fiber = None
        self._root_mounted = None
        errors = [] if root is None else self._release_fiber(root)
        self._unfired_nodes.clear()
        return errors

    def close_app_contexts(self) -> None:
        self.app_context_store.close_all()

    # ----------------------------------------------------------------- Fiber rendering

    def _render_component_fiber(
        self,
        fiber: _ComponentFiber,
        *,
        dirty_state: Any,
        attempt: _AttemptResourceLog,
        is_initial: bool,
        slot_children: list[_EmitItem] | None,
        body_host: _NativeFiber | None = None,
    ) -> bool:
        steps = self._component_render_steps(
            fiber,
            dirty_state=dirty_state,
            attempt=attempt,
            is_initial=is_initial,
            slot_children=slot_children,
            body_host=body_host,
        )
        next(steps)
        return self._apply_component_render(steps)

    @staticmethod
    def _apply_component_render(steps: Generator[list[_EmitItem], None, bool]) -> bool:
        try:
            next(steps)
        except StopIteration as completed:
            return completed.value
        raise AssertionError("component render suspended twice")

    def _prepare_container_roots(
        self,
        fiber: _ComponentFiber,
        emitted: list[_EmitItem],
        attempt: _AttemptResourceLog,
        prepared_children: list[_PreparedRoot],
        *,
        existing: _OwnerFiber | None,
        structural: bool = False,
    ) -> list[_NativeEmit]:
        """Prepare component calls and return each root in emission order."""
        roots: list[_NativeEmit] = []
        for item in emitted:
            key = (item.slot_id, item.key_path)
            previous = None if existing is None else existing.child_by_key.get(key)
            if isinstance(item, _NativeEmit):
                if isinstance(previous, _NativeFiber):
                    item.previous = previous
                roots.append(item)
            elif isinstance(item, _ComponentEmit):
                prepared = self._prepare_mounted_call(
                    fiber, item, previous, attempt, prepared_children, structural=structural
                )
                roots.extend(prepared.roots)
            elif isinstance(item, _GroupEmit):
                nested = self._prepare_container_roots(
                    fiber, item.children, attempt, prepared_children,
                    existing=previous if isinstance(previous, _GroupFiber) else None,
                    structural=True,
                )
                if nested and not structural:
                    raise ValueError("authored roots must be native widgets or components")
                roots.extend(nested)
            elif not structural:
                raise ValueError("authored roots must be native widgets or components")
        return roots

    def _prepare_mounted_call(
        self,
        fiber: _ComponentFiber,
        item: _ComponentEmit,
        previous: _ChildFiber | None,
        attempt: _AttemptResourceLog,
        prepared_children: list[_PreparedRoot],
        *,
        structural: bool,
    ) -> _PreparedRoot:
        if item.prepared_root is not None:
            return item.prepared_root
        try:
            prepared = self._stage_mounted_call(
                fiber, item, previous, attempt, prepared_children, parent_native=fiber.parent_native,
            )
        except _BodyExecutionError as error:
            raise error.original from error
        prepared.roots = self._prepare_container_roots(
            prepared.fiber, prepared.emitted, attempt, prepared_children,
            existing=prepared.fiber, structural=structural,
        )
        return prepared

    def _stage_mounted_call(
        self,
        fiber: _ComponentFiber,
        item: _ComponentEmit,
        previous: _ChildFiber | None,
        attempt: _AttemptResourceLog,
        prepared_children: list[_PreparedRoot],
        *,
        parent_native: _NativeFiber | None,
        mount_preparation: _MountPreparation | None = None,
    ) -> _PreparedRoot:
        if item.route_owner is fiber:
            located = self._find_caller_child(fiber, (item.slot_id, item.key_path))
            if located is not None:
                _, previous = located
        is_initial = not isinstance(previous, _ComponentFiber) or not _compatible_fiber(previous, item)
        if is_initial:
            child_fiber = self._new_component_fiber(
                item,
                depth=fiber.depth + 1,
                parent_native=parent_native,
                child_path=(fiber.full_path, item.slot_id, item.key_path),
            )
        else:
            assert isinstance(previous, _ComponentFiber)
            child_fiber = previous
        steps = self._component_render_steps(
            child_fiber,
            dirty_state=_EMPTY_DIRTY_STATE if is_initial and mount_preparation is not None else item.dirty_state,
            attempt=attempt,
            is_initial=is_initial,
            slot_children=item.slot_children,
            body_host=item.body_host,
            prepared_call=item,
            mount_preparation=mount_preparation,
        )
        nested = next(steps)
        prepared = _PreparedRoot(child_fiber, steps, nested, authored_requests=item.authored_requests)
        prepared_children.append(prepared)
        item.prepared_root = prepared
        return prepared

    def _find_caller_child(
        self, fiber: _ComponentFiber, key: tuple[Any, KeyPath]
    ) -> tuple[_OwnerFiber, _ComponentFiber | _NativeFiber] | None:
        routed = self._find_routed_child(fiber, key, fiber)
        if routed is not None or fiber.uses_authored_routing or fiber.body_children is None:
            return routed

        root = _container_root_native(fiber)
        if root is None:
            return None
        slot_id, _ = key
        path = slot_id[1] if isinstance(slot_id, tuple) and slot_id[0] == "routed" else (key,)

        def body_child(owner: _OwnerFiber) -> tuple[_OwnerFiber, _ChildFiber] | None:
            child = owner.child_by_key.get(path[0])
            if child is not None:
                return owner, child
            for child in owner.child_fibers:
                if isinstance(child, _GroupFiber):
                    found = body_child(child)
                    if found is not None:
                        return found
            return None

        located = body_child(root)
        if located is None:
            return None
        owner, child = located
        for segment in path[1:]:
            if isinstance(child, _AdvertFiber):
                return None
            owner = child
            child = owner.child_by_key.get(segment)
            if child is None:
                return None
        if isinstance(child, (_ComponentFiber, _NativeFiber)):
            return owner, child
        return None

    def _find_routed_child(
        self, parent: _OwnerFiber, key: tuple[Any, KeyPath], owner: _ComponentFiber
    ) -> tuple[_OwnerFiber, _ComponentFiber | _NativeFiber] | None:
        for child in parent.child_fibers:
            if isinstance(child, _AdvertFiber):
                continue
            if (
                isinstance(child, (_ComponentFiber, _NativeFiber))
                and child.route_owner is owner
                and (child.slot_id, child.key_path) == key
            ):
                return parent, child
            found = self._find_routed_child(child, key, owner)
            if found is not None:
                return found
        return None

    def _route_prepared_container(
        self,
        fiber: _ComponentFiber,
        roots: list[_NativeEmit],
        slot_children: list[_EmitItem],
        attempt: _AttemptResourceLog,
        prepared_children: list[_PreparedRoot],
        moves: list[_RoutedMove],
        requests: list[tuple[SlotSelector, ...] | None],
    ) -> None:
        anchors: list[tuple[_NativeEmit, _OwnerFiber | None, list[_EmitItem], _MountAdvertEmit]] = []

        has_surface = len(roots) != 1

        def collect(
            host: _NativeEmit, entries: list[_EmitItem], previous: _OwnerFiber | None,
            *, sole_root: bool,
        ) -> None:
            nonlocal has_surface
            for entry in entries:
                prior = None if previous is None else previous.child_by_key.get((entry.slot_id, entry.key_path))
                if isinstance(entry, _NativeEmit) and not entry.seals_mounts:
                    collect(entry, entry.children, entry.previous, sole_root=False)
                elif isinstance(entry, _GroupEmit):
                    old_group = prior if isinstance(prior, _GroupFiber) else None
                    collect(host, entry.children, old_group, sole_root=sole_root)
                elif isinstance(entry, _ComponentEmit) and entry.route_owner is None:
                    prepared = self._prepare_mounted_call(
                        fiber, entry, prior, attempt, prepared_children, structural=True
                    )
                    for root in prepared.roots:
                        collect(root, root.children, root.previous, sole_root=False)
                elif isinstance(entry, _MountAdvertEmit):
                    ad = entry.advertisement
                    if ad.expose or ad.sealed:
                        has_surface = True
                    if ad.expose and ad.surface_owner_id == id(fiber):
                        anchors.append((host, previous, entries, entry))
                    elif sole_root and not (ad.expose or ad.sealed or ad.forwarded):
                        anchors.append((host, previous, entries, entry))

        def caller_adverts(entries: list[_EmitItem]) -> Iterable[_MountAdvertEmit]:
            for entry in entries:
                if isinstance(entry, _GroupEmit):
                    yield from caller_adverts(entry.children)
                elif isinstance(entry, _MountAdvertEmit):
                    if not (entry.advertisement.expose or entry.advertisement.sealed or entry.advertisement.forwarded):
                        yield entry

        for root in roots:
            collect(root, root.children, root.previous, sole_root=len(roots) == 1)
        if len(roots) == 1:
            root = roots[0]
            anchors.extend((root, root.previous, root.children, entry) for entry in caller_adverts(slot_children))
        adverts = [entry.advertisement for _, _, _, entry in anchors if entry.advertisement.expose]
        local = [entry.advertisement for _, _, _, entry in anchors if not entry.advertisement.expose]
        destinations = {id(entry.advertisement): host for host, _, _, entry in anchors}
        ends = {mount_anchor(entry.advertisement): (entry, previous) for _, previous, _, entry in anchors}
        validate_public_mounts(self.engine, adverts)
        anchored: dict[int, list[_EmitItem]] = {}
        forwards: dict[int, list[_MountAdvertEmit]] = {}

        def claim(output: _ComponentEmit | _NativeEmit, destination: _OwnerFiber | None) -> None:
            located = self._find_caller_child(fiber, (output.slot_id, output.key_path))
            if located is not None:
                owner, prior = located
                if _compatible_fiber(prior, output):
                    if isinstance(output, _NativeEmit):
                        assert isinstance(prior, _NativeFiber)
                        output.previous = prior
                    if owner is not destination or prior.slot_id != output.slot_id:
                        move = _RoutedMove(prior, owner)
                        output.relocation = move
                        moves.append(move)

        # Match needs_route_plan and seal_exposed_mounts. A plain one-root
        # wrapper still owns placement, but must pass through its caller's
        # forwards. Routed component records stay opaque: their native roots
        # have already been projected at the physical destinations.
        seal_body = has_surface or self._has_public_request(slot_children)

        def place(node: _NativeEmit, selectors: tuple[SlotSelector, ...] | None) -> None:
            requests.append(selectors)
            output = replace(node, mount_selectors=selectors, route_owner=fiber, seals_mounts=seal_body)
            advertisement = select_public_mount(self.engine, selectors, adverts, local)
            element = UIElement(kind=node.kind, props=node.props)
            if advertisement is not None:
                if not advertisement.available:
                    raise ValueError(f"exposed mount {advertisement.key!r} has no forwarded destination")
                host = destinations[id(advertisement)]
                target = native_selector(
                    self.engine, host.kind, element, advertisement.selectors or None
                )
                output.mount_selectors = (target,)
                anchor, owner = ends[mount_anchor(advertisement)]
                claim(output, owner)
                anchored.setdefault(id(anchor), []).append(output)
            elif len(roots) == 1:
                target = native_selector(
                    self.engine, roots[0].kind, element, fallback_selectors(selectors)
                )
                output.mount_selectors = (target,)
                claim(output, roots[0].previous)
                roots[0].children.append(output)
            elif asks_for_default(selectors):
                index = default_root_index(self.engine, [root.kind for root in roots], (element,))
                output.mount_selectors = None
                claim(output, roots[index].previous)
                roots[index].children.append(output)
            else:
                raise ValueError(f"no exposed mount matched {selectors!r}")

        def project_caller_roots(
            emissions: list[_EmitItem],
            inherited: tuple[SlotSelector, ...] | None,
            path: tuple[Any, ...],
        ) -> None:
            # Preserve the logical component and structural fibers. Native
            # roots reconcile independently under their resolved hosts.
            logical = []
            for item in emissions:
                selectors = item.mount_selectors if isinstance(item, (_NativeEmit, _ComponentEmit, _GroupEmit)) else None
                if selectors is None:
                    selectors = inherited
                item_path = (*path, (item.slot_id, item.key_path))
                if isinstance(item, _NativeEmit):
                    place(replace(item, slot_id=("routed", item_path)), selectors)
                    continue
                if isinstance(item, _GroupEmit):
                    if any(
                        isinstance(term, MountSelector) and term.kind == "no_emit"
                        for term in selectors or ()
                    ):
                        if item.children:
                            raise ValueError("mount(no_emit) does not allow emitted children")
                        continue
                    project_caller_roots(item.children, selectors, item_path)
                elif isinstance(item, _ComponentEmit):
                    assert item.prepared_root is not None
                    project_caller_roots(item.prepared_root.emitted, selectors, item_path)
                logical.append(item)
            emissions[:] = logical

        def route(items: list[_EmitItem], inherited: tuple[SlotSelector, ...] | None) -> None:
            for item in items:
                selectors = item.mount_selectors if isinstance(item, (_NativeEmit, _ComponentEmit, _GroupEmit)) else None
                if selectors is None:
                    selectors = inherited
                if isinstance(item, _GroupEmit):
                    if any(
                        isinstance(term, MountSelector) and term.kind == "no_emit"
                        for term in selectors or ()
                    ):
                        if item.children:
                            raise ValueError("mount(no_emit) does not allow emitted children")
                        continue
                    route(item.children, selectors)
                elif isinstance(item, _MountAdvertEmit):
                    if is_forward_declaration(item.advertisement):
                        terminal, forward = resolve_forward(self.engine, item.advertisement, adverts)
                        output = replace(item, advertisement=forward)
                        if terminal is None:
                            roots[0].children.append(output)
                        else:
                            anchor, _ = ends[mount_anchor(terminal)]
                            forwards.setdefault(id(anchor), []).append(output)
                    elif len(roots) == 1:
                        roots[0].children.append(item)
                    else:
                        raise ValueError("mount advertisement has no native-local owner")
                elif isinstance(item, _NativeEmit):
                    place(item, selectors)
                elif isinstance(item, _ComponentEmit):
                    output = replace(item, mount_selectors=None, route_owner=fiber)
                    self._prepare_container_roots(
                        fiber, [output], attempt, prepared_children,
                        existing=fiber, structural=True,
                    )
                    assert output.prepared_root is not None
                    project_caller_roots(
                        output.prepared_root.emitted, selectors, ((item.slot_id, item.key_path),)
                    )
                    claim(output, roots[0].previous)
                    roots[0].children.append(output)
                else:
                    raise ValueError("authored route could not prepare a retained caller child")

        route(slot_children, None)
        for _, _, entries, entry in reversed(anchors):
            index = next(index for index, candidate in enumerate(entries) if candidate is entry)
            if entry.advertisement.expose:
                entry.advertisement = replace(entry.advertisement, expose=False, sealed=True)
            entries[index + 1:index + 1] = [
                *anchored.get(id(entry), ()),
                *forwards.get(id(entry), ()),
            ]

    def _project_candidate(
        self,
        fiber: _ComponentFiber,
        entries: list[_EmitItem],
        previous: _OwnerFiber | None,
        attempt: _AttemptResourceLog,
        prepared_children: list[_PreparedRoot],
        *,
        capability_only: bool = False,
        reuse_prepared: bool = False,
        projected_hosts: dict[int, UIElement] | None = None,
        retained: dict[_ComponentFiber, tuple[EmittedNode, ...]] | None = None,
    ) -> tuple[EmittedNode, ...]:
        def project(
            entries: list[_EmitItem],
            existing: _OwnerFiber | None,
            selectors: tuple[SlotSelector, ...] | None = None,
            adoption: _BodyAdoption | None = None,
        ) -> Iterable[EmittedNode]:
            for entry in entries:
                key = (entry.slot_id, entry.key_path)
                previous = None if existing is None else existing.child_by_key.get(key)
                if previous is None and adoption is not None and key in adoption.keys:
                    previous = adoption.host.child_by_key.get(key)
                if isinstance(entry, _MountAdvertEmit):
                    yield entry.advertisement
                elif isinstance(entry, _RetainEmit):
                    if retained and previous is not None:
                        yield from self._proposed_attachments([previous], retained, selectors)
                    elif previous is not None:
                        for node, effective in self._collect_native_entries([previous], selectors):
                            yield node if isinstance(node, PyrolyzeMountAdvertisement) else _with_mount_selector(node.element, effective)
                else:
                    effective = entry.mount_selectors if entry.mount_selectors is not None else selectors
                    if isinstance(entry, _NativeEmit):
                        matched = previous if isinstance(previous, _NativeFiber) else entry.previous
                        candidate = UIElement(
                            kind=entry.kind,
                            props=entry.props,
                            children=tuple(project(
                                entry.children,
                                matched,
                                adoption=entry.body_adoption,
                            )),
                            slot_id=key,
                        )
                        if projected_hosts is not None and matched is not None:
                            projected_hosts[id(candidate)] = matched.mounted.element
                        yield _with_mount_selector(candidate, effective)
                    elif isinstance(entry, _GroupEmit):
                        yield from project(
                            entry.children, previous if isinstance(previous, _GroupFiber) else None,
                            effective,
                        )
                    elif reuse_prepared and entry.prepared_root is None:
                        if retained and isinstance(previous, _ComponentFiber):
                            yield from self._proposed_attachments(previous.child_fibers, retained, effective)
                        elif isinstance(previous, _ComponentFiber):
                            for node, inherited in self._collect_native_entries([previous], effective):
                                yield (
                                    node if isinstance(node, PyrolyzeMountAdvertisement)
                                    else _with_mount_selector(node.element, inherited)
                                )
                    elif not capability_only or entry.slot_children is not None:
                        prepared = self._prepare_mounted_call(
                            fiber, entry, previous, attempt, prepared_children, structural=True
                        )
                        yield from project(prepared.emitted, prepared.fiber, effective)

        return tuple(project(entries, previous))

    def _preflight_authored_roots(
        self,
        fiber: _ComponentFiber,
        roots: list[_NativeEmit],
        attempt: _AttemptResourceLog,
        prepared_children: list[_PreparedRoot],
        *,
        independent: bool,
    ) -> None:
        for root in roots:
            children = self._project_candidate(
                fiber, root.children, root.previous, attempt, prepared_children
            )
            element = UIElement(root.kind, root.props, children)
            validate_attachments(self.engine, element)

        if not independent:
            return
        prior = self._collect_native_entries(fiber.child_fibers, fiber.mount_selectors)
        old = {id(node) for node, _ in prior}
        parent = fiber.parent_native
        if parent is None:
            if self._root_fiber is None and len(roots) != 1:
                raise ValueError(f"application host requires 1 root widget; received {len(roots)}")
            if self._root_fiber is not None:
                current_count = len(self._root_native_nodes(self._root_fiber))
                count = current_count - len(prior) + len(roots)
                if count != 1 and not (count == 0 and self._allows_empty_root()):
                    raise ValueError(f"application host requires 1 root widget; received {count}")
            return
        if not old:
            return
        attachments = []
        inserted = False
        for node, selectors in self._collect_native_entries(parent.child_fibers, None):
            if id(node) in old:
                if not inserted:
                    attachments.extend(
                        _with_mount_selector(
                            UIElement(kind=root.kind, props=root.props),
                            root.mount_selectors if root.mount_selectors is not None else selectors,
                        )
                        for root in roots
                    )
                    inserted = True
                continue
            attachments.append(node if isinstance(node, PyrolyzeMountAdvertisement) else _with_mount_selector(node.element, selectors))
        validate_attachments(
            self.engine, replace(parent.mounted.element, children=tuple(attachments)), nested=False
        )

    def _preflight_enclosing_layout(
        self,
        fiber: _ComponentFiber,
        emitted: list[_EmitItem],
        attempt: _AttemptResourceLog,
        prepared_children: list[_PreparedRoot],
        *,
        validate_parent: bool,
        reuse_prepared: bool = False,
        check_accepted_placement: bool = False,
    ) -> None:
        projected_hosts: dict[int, UIElement] = {}
        try:
            nodes = self._project_candidate(
                fiber, emitted, fiber, attempt, prepared_children,
                capability_only=not self.app_context_store.has(AUTHORED_MOUNT_ENGINE),
                reuse_prepared=reuse_prepared,
                projected_hosts=projected_hosts,
            )
            plans = [plan for plan in prepared_children if plan.authored_requests is not None]
            if not plans and not check_accepted_placement:
                return
            elements = tuple(node for node in nodes if isinstance(node, UIElement))
            if fiber.parent_native is None and validate_parent:
                count = _native_element_count(nodes)
                if self._root_fiber is not None:
                    count += len(self._root_native_nodes(self._root_fiber)) - len(self._root_native_nodes(fiber))
                needs_root = self._root_fiber is not None or fiber.full_path == ("root",)
                if count > 1 or (count == 0 and needs_root and not self._allows_empty_root()):
                    raise ValueError(f"application host requires 1 root widget; received {count}")
            elif fiber.parent_native is not None and validate_parent:
                self._validate_enclosing_attachments(fiber.parent_native, {fiber: nodes})
            for element in elements:
                validate_attachments(self.engine, element)
        except AuthoredMountError:
            raise
        except ValueError as error:
            if isinstance(error, NativeCapacityError) and error.native_roles is None:
                # A nested capacity error names a projected host. Queued
                # descendants still refer to its accepted native element.
                error.bind_host(projected_hosts.get(id(error.host)))
            plans = [plan for plan in prepared_children if plan.authored_requests is not None]
            requests = [request for plan in plans for request in plan.authored_requests or ()]
            names = ", ".join(dict.fromkeys(plan.fiber.meta.name for plan in plans))
            raise route_error(names or fiber.meta.name, requests, error) from error

    @staticmethod
    def _reads_changed_provider(old: _ChildFiber, providers: set[_ContextProvider]) -> bool:
        if isinstance(old, _ComponentFiber) and old.subscribed_providers & providers:
            return True
        return isinstance(old, (_ComponentFiber, _GroupFiber)) and any(
            DirectRenderContext._reads_changed_provider(child, providers) for child in old.child_fibers
        )

    @staticmethod
    def _owner_changed_call(
        old: _ChildFiber | None, item: _EmitItem, providers: set[_ContextProvider],
    ) -> bool:
        """Separate new owner inputs from an independently scheduled child."""
        if providers and old is not None and isinstance(item, (_RetainEmit, _ComponentEmit)):
            if DirectRenderContext._reads_changed_provider(old, providers):
                return True
        if isinstance(item, _GroupEmit) and isinstance(old, _GroupFiber):
            return old.mount_selectors != item.mount_selectors or any(
                DirectRenderContext._owner_changed_call(
                    old.child_by_key.get((child.slot_id, child.key_path)), child, providers,
                ) for child in item.children
            )
        if not isinstance(item, _ComponentEmit):
            return False
        return (
            not isinstance(old, _ComponentFiber) or not _compatible_fiber(old, item)
            or not values_equal(old.args, item.args) or not values_equal(old.kwargs, item.kwargs)
            or old.mount_selectors != item.mount_selectors
            or (item.slot_children is not None and not values_equal(old.body_children, item.slot_children))
        )

    def _retained_proposals(
        self, preparation: _MountPreparation, attempt: _AttemptResourceLog,
    ) -> dict[_ComponentFiber, tuple[EmittedNode, ...]] | None:
        if not preparation.retained_components:
            return None
        retained = {}
        for child, entry in reversed(preparation.retained_components):
            if entry.prepared_root is not None:
                retained[child] = self._project_candidate(
                    child, entry.prepared_root.emitted, child, attempt, [], reuse_prepared=True, retained=retained,
                )
        return retained

    def _placement_site(
        self, path: tuple[_SitePath, ...], preparation: _MountPreparation,
        fiber: _ComponentFiber, attempt: _AttemptResourceLog,
    ) -> PlacementSite:
        displaced = []
        adjacent = []
        before = None
        selectors = None
        retained = self._retained_proposals(preparation, attempt)
        providers = preparation.changed_providers
        for owner, entries, target in reversed(path):
            if selectors is None:
                selectors = target.mount_selectors
            for item in entries:
                if item is target:
                    continue
                old = None if owner is None else owner.child_by_key.get((item.slot_id, item.key_path))
                if not isinstance(item, _NativeEmit):
                    if old is None or self._owner_changed_call(old, item, providers):
                        adjacent.extend(self._project_candidate(
                            fiber, [item], owner, attempt, [], reuse_prepared=True, retained=retained,
                        ))
                        if old is not None:
                            displaced.extend(
                                node.element for node, _ in self._collect_native_entries([old], None)
                                if isinstance(node, MountedMountableNode)
                            )
                    continue
                if not isinstance(old, _NativeFiber) or old.kind != item.kind or old.mount_selectors != item.mount_selectors:
                    adjacent.append(_with_mount_selector(
                        UIElement(kind=item.kind, props=item.props), item.mount_selectors,
                    ))
                    if isinstance(old, _NativeFiber):
                        displaced.append(old.mounted.element)
            if owner is None:
                continue
            keys = {(item.slot_id, item.key_path) for item in entries}
            removed = [child for key, child in owner.child_by_key.items() if key not in keys]
            displaced.extend(
                node.element for node, _ in self._collect_native_entries(removed, None)
                if isinstance(node, MountedMountableNode)
            )
            if before is None:
                following = False
                for item in entries:
                    if item is target:
                        following = True
                    elif following:
                        old = owner.child_by_key.get((item.slot_id, item.key_path))
                        if old is not None:
                            before = next((
                                node.element for node, _ in self._collect_native_entries([old], None)
                                if isinstance(node, MountedMountableNode)
                            ), None)
                            if before is not None:
                                break
            if isinstance(owner, _NativeFiber):
                break
        return PlacementSite(tuple(displaced), before, tuple(adjacent), selectors)

    def _prepare_nested_mounts(
        self,
        fiber: _ComponentFiber,
        emitted: list[_EmitItem],
        attempt: _AttemptResourceLog,
        prepared_children: list[_PreparedRoot],
        mount_preparation: _MountPreparation,
    ) -> None:
        """Prepare changed calls through ordinary wrappers before native writes."""
        def stage(
            entry: _ComponentEmit, previous: _ChildFiber | None, native_host: _NativeFiber | None,
            at_application_host: bool,
        ) -> None:
            try:
                prepared = entry.prepared_root or self._stage_mounted_call(
                    fiber, entry, previous, attempt, prepared_children,
                    parent_native=native_host, mount_preparation=mount_preparation,
                )
            except _BodyExecutionError as failure:
                if mount_preparation.failed and mount_preparation.failed[-1].error is failure.original:
                    # Finish collecting adjacent emissions before resolving
                    # this owner's failed placement. No frame will be applied.
                    return
                if isinstance(failure.original, (AuthoredMountError, _MissingAuthoredMountPlanning)):
                    raise failure.original from failure
                # Report the ordinary error at the child boundary on apply.
                entry.prepared_error = failure
                if isinstance(previous, _ComponentFiber) and _compatible_fiber(previous, entry):
                    for child in previous.child_fibers:
                        visit_retained(child)
            else:
                if prepared.authored_requests is not None and (native_host is not None or at_application_host):
                    mount_preparation.affected_hosts.add(native_host)
                visit(
                    prepared.fiber, prepared.emitted,
                    native_host=native_host, at_application_host=at_application_host,
                )

        def visit_retained(child: _ChildFiber) -> None:
            if isinstance(child, _AdvertFiber) or not (
                mount_preparation.pending or mount_preparation.changed_providers
            ):
                return
            if isinstance(child, _ComponentFiber) and (
                child in mount_preparation.pending
                or child.subscribed_providers & mount_preparation.changed_providers
            ):
                entry = _ComponentEmit(
                    slot_id=child.slot_id,
                    key_path=child.key_path,
                    meta=child.meta,
                    args=child.args,
                    kwargs=child.kwargs,
                    dirty_state=_clean_dirty_state_for_fiber(child),
                    mount_selectors=child.mount_selectors,
                    providers=child.providers,
                    is_classmethod_owner=child.is_classmethod_owner,
                )
                mount_preparation.retained_components.append((child, entry))
                stage(entry, child, child.parent_native, child.parent_native is None)
                return
            for nested in child.child_fibers:
                visit_retained(nested)

        def visit(
            owner: _OwnerFiber | None,
            entries: list[_EmitItem],
            adoption: _BodyAdoption | None = None,
            *,
            native_host: _NativeFiber | None,
            at_application_host: bool,
        ) -> None:
            for entry in entries:
                key = (entry.slot_id, entry.key_path)
                previous = None if owner is None else owner.child_by_key.get(key)
                if previous is None and adoption is not None and key in adoption.keys:
                    previous = adoption.host.child_by_key.get(key)
                if (
                    mount_preparation.failed and not isinstance(entry, _GroupEmit)
                    and not self._owner_changed_call(previous, entry, mount_preparation.changed_providers)
                ):
                    # Existing, independently dirty owners get their own attempt.
                    continue
                if isinstance(entry, _NativeEmit):
                    matched_host = previous if isinstance(previous, _NativeFiber) else entry.previous
                    if matched_host is not None and matched_host.authored_roots_seen:
                        # Removing the last authored contribution still changes
                        # the same native attachment set as introducing it.
                        mount_preparation.affected_hosts.add(matched_host)
                    visit(
                        matched_host,
                        entry.children,
                        entry.body_adoption,
                        native_host=matched_host,
                        at_application_host=False,
                    )
                elif isinstance(entry, _GroupEmit):
                    mount_preparation.path.append((owner, entries, entry))
                    visit(
                        previous if isinstance(previous, _GroupFiber) else None,
                        entry.children,
                        native_host=native_host,
                        at_application_host=at_application_host,
                    )
                    mount_preparation.path.pop()
                elif isinstance(entry, _RetainEmit) and previous is not None:
                    visit_retained(previous)
                elif isinstance(entry, _ComponentEmit):
                    if (
                        isinstance(previous, _ComponentFiber)
                        and _compatible_fiber(previous, entry)
                        and not _component_needs_render(previous, entry)
                        and not previous.subscribed_providers & mount_preparation.changed_providers
                    ):
                        for child in previous.child_fibers:
                            visit_retained(child)
                    else:
                        mount_preparation.path.append((owner, entries, entry))
                        stage(entry, previous, native_host, at_application_host)
                        mount_preparation.path.pop()

        visit(
            fiber, emitted, native_host=fiber.parent_native,
            at_application_host=fiber.parent_native is None,
        )

        if mount_preparation.failed:
            first = mount_preparation.failed[0].error
            for failure in mount_preparation.failed:
                roles = failure.plan.rejected_roles(
                    self.engine, host_children=tuple(self._proposed_attachments(failure.host.child_fibers, {})),
                    site=self._placement_site(failure.path, mount_preparation, fiber, attempt),
                )
                failure.error.native_roles = roles
                if failure.error is not first:
                    attempt.body_errors.append(failure.error)
                    if roles is not None and first.native_roles is not None and first.native_roles.host is roles.host:
                        first.native_roles = replace(roles, roles=first.native_roles.roles | roles.roles)
            raise first

    @staticmethod
    def _has_exposure(entries: list[_EmitItem]) -> bool:
        for entry in entries:
            if isinstance(entry, _MountAdvertEmit) and entry.advertisement.expose:
                return True
            if isinstance(entry, (_NativeEmit, _GroupEmit)) and DirectRenderContext._has_exposure(entry.children):
                return True
            if isinstance(entry, _ComponentEmit) and entry.slot_children and DirectRenderContext._has_exposure(entry.slot_children):
                return True
        return False

    @staticmethod
    def _has_public_request(entries: list[_EmitItem]) -> bool:
        for entry in entries:
            if isinstance(entry, _MountAdvertEmit) and is_forward_declaration(entry.advertisement):
                return True
            if isinstance(entry, _GroupEmit):
                if any(isinstance(term, MountKeySelector) for term in entry.mount_selectors or ()):
                    return True
                if DirectRenderContext._has_public_request(entry.children):
                    return True
        return False

    def _component_render_steps(
        self,
        fiber: _ComponentFiber,
        *,
        dirty_state: Any,
        attempt: _AttemptResourceLog,
        is_initial: bool,
        slot_children: list[_EmitItem] | None,
        body_host: _NativeFiber | None = None,
        prepared_call: _ComponentEmit | None = None,
        shared_host: bool = False,
        mount_preparation: _MountPreparation | None = None,
    ) -> Generator[list[_EmitItem], None, bool]:
        """Expose body output before applying it. Return whether native roots changed.

        ``slot_children`` is the caller's with-body when ``fiber`` renders as an
        authored container; ``body_host`` is the native fiber that held that
        body before this render, when ``fiber`` itself is new.

        A body that raises leaves the fiber's committed state untouched. It
        raises the original exception while the root is being mounted, and
        ``_BodyExecutionError`` otherwise.
        """
        emitted: list[_EmitItem] = []
        prepared_children: list[_PreparedRoot] = []
        moves: list[_RoutedMove] = []
        requests: list[tuple[SlotSelector, ...] | None] | None = None
        routed_body = False
        check_accepted_root = False
        prepare_mounts = self.app_context_store.has(AUTHORED_MOUNT_ENGINE)
        owns_preparation = (
            (not self._mounting_root or prepare_mounts) and prepared_call is None
        )
        # Take the dirt this render consumes. Invalidations made while the body
        # runs (a setter called during render, a store that notifies at once)
        # collect in a fresh set and keep the fiber scheduled after the commit.
        entry_revision = fiber.scheduled_revision
        entry_dirty_slots = fiber.dirty_slots
        fiber.dirty_slots = set()
        render_dirty_slots = entry_dirty_slots
        if mount_preparation is not None:
            updated_providers = fiber.subscribed_providers & mount_preparation.changed_providers
            if updated_providers:
                render_dirty_slots = entry_dirty_slots | {_PROVIDER_DIRTY}
                for key, hook in fiber.hooks.items():
                    if isinstance(hook, _SubscriptionHook) and hook.read_providers & updated_providers:
                        render_dirty_slots.add(key)
                for provider in updated_providers:
                    mount_preparation.prepared_subscribers.setdefault(provider, set()).add(fiber)
        dirty_enclosing: set[Any] = set()
        if render_dirty_slots and fiber.hook_enclosing_slots:
            for sk in render_dirty_slots:
                enc = fiber.hook_enclosing_slots.get(sk)
                if enc:
                    dirty_enclosing.update(enc)
        frame = _RenderAttemptFrame(
            runtime=self,
            fiber=fiber,
            attempt=attempt,
            dirty_slots=render_dirty_slots,
            dirty_enclosing_slots=frozenset(dirty_enclosing) if dirty_enclosing else frozenset(),
        )
        if slot_children is None:
            slot_children = fiber.body_children
        elif not prepare_mounts and prepared_call is None:
            # Kept even if this render raises: the caller committed this body,
            # so a later render of the helper's own attaches it, not an older one.
            fiber.body_children = slot_children
        raw_body = slot_children
        if slot_children is not None:
            slot_children = _copy_body_emissions(slot_children)
        if body_host is None and not is_initial and slot_children is not None:
            body_host = _container_root_native(fiber)
        scope = _DirectScopeCtx(
            frame=frame,
            emit_target=emitted,
            key_path=(),
            mount_selectors=None,
            providers=fiber.providers if prepared_call is None else prepared_call.providers,
            existing_owner=None if is_initial else fiber,
            depth=fiber.depth,
            hosts_body=slot_children is not None or (prepared_call is not None and prepare_mounts),
        )
        prev_provider_values = (
            {id(p): (p, p.value) for p in fiber.context_providers.values()}
            if fiber.context_providers
            else None
        )
        effective_dirty_state = _merge_dirty_states(fiber.pending_dirty_state, dirty_state)
        args = fiber.args if prepared_call is None else prepared_call.args
        kwargs = fiber.kwargs if prepared_call is None else prepared_call.kwargs
        try:
            meta = fiber.meta
            if meta.packed_kwargs:
                packed = pack_function_args(
                    meta.packed_kwarg_param_names, args, kwargs
                )
                if fiber.is_classmethod_owner is not None:
                    meta._func(fiber.is_classmethod_owner, scope, effective_dirty_state, **packed)
                else:
                    meta._func(scope, effective_dirty_state, **packed)
            elif fiber.is_classmethod_owner is not None:
                meta._func(fiber.is_classmethod_owner, scope, effective_dirty_state, *args, **kwargs)
            else:
                meta._func(scope, effective_dirty_state, *args, **kwargs)
            if slot_children is not None and not prepare_mounts:
                if self._has_exposure(emitted) or self._has_exposure(slot_children) or (
                    len(emitted) > 1 and all(isinstance(item, (_NativeEmit, _ComponentEmit)) for item in emitted)
                ):
                    raise _MissingAuthoredMountPlanning(
                        f"{fiber.meta.name} requires a host with authored mount planning"
                    )
            if (
                slot_children is not None
                and prepare_mounts
                and (
                    fiber.uses_authored_routing
                    or len(emitted) > 1
                    or self._has_public_request(slot_children)
                    or (len(emitted) == 1 and isinstance(emitted[0], _ComponentEmit))
                    or self._has_exposure(emitted)
                    or self._has_exposure(slot_children)
                )
            ):
                roots = self._prepare_container_roots(
                    fiber, emitted, attempt, prepared_children, existing=fiber
                )
                if not roots:
                    raise ValueError("authored container must emit a native root")
                requests = []
                host = fiber.parent_native
                placement = None
                if host is not None:
                    placement = PlacementPlan(
                        host.mounted.element,
                        tuple(
                            node.element for node, _ in self._collect_native_entries(fiber.child_fibers, None)
                            if isinstance(node, MountedMountableNode)
                        ),
                        tuple(
                            _with_mount_selector(UIElement(kind=root.kind, props=root.props), root.mount_selectors)
                            for root in roots
                        ),
                        fiber.mount_selectors,
                    )
                try:
                    self._route_prepared_container(
                        fiber, roots, slot_children, attempt, prepared_children, moves, requests
                    )
                    self._preflight_authored_roots(
                        fiber, roots, attempt, prepared_children,
                        independent=prepared_call is None and not shared_host,
                    )
                except ValueError as error:
                    problem = error if isinstance(error, AuthoredMountError) else route_error(
                        fiber.meta.name, requests, error,
                    )
                    if placement is not None and host is not None and problem.native_roles is None:
                        if mount_preparation is not None and mount_preparation.path:
                            if mount_preparation.failed is None:
                                mount_preparation.failed = []
                            mount_preparation.failed.append(_PendingRejection(
                                problem, placement, host, tuple(mount_preparation.path),
                            ))
                        else:
                            problem.native_roles = placement.rejected_roles(
                                self.engine, host_children=tuple(self._proposed_attachments(host.child_fibers, {})),
                            )
                    if problem is error:
                        raise
                    raise problem from error
                routed_body = True
            elif slot_children is not None and not (
                len(emitted) == 1 and isinstance(emitted[0], (_NativeEmit, _ComponentEmit))
            ):
                # Same diagnostic as Transactional Mode: the caller's children
                # have no single native root to attach to. A nested component
                # root is checked the same way when it renders with them.
                raise RuntimeError("native container helpers must emit exactly one root UIElement")
            elif (
                slot_children is None and frame.has_authored_call and (prepare_mounts or self._mounting_root)
                and not owns_preparation and mount_preparation is None
            ):
                self._preflight_enclosing_layout(
                    fiber, emitted, attempt, prepared_children,
                    validate_parent=not shared_host and prepared_call is None,
                )
            if prepared_call is not None:
                prepared_call.authored_requests = requests
            if slot_children is not None and not routed_body:
                # Attach the caller body before checking the nested legacy layout.
                root = emitted[0]
                if isinstance(root, _NativeEmit):
                    root.children = [*root.children, *slot_children]
                    if body_host is not None:
                        root.body_adoption = _BodyAdoption(
                            host=body_host,
                            keys=frozenset((item.slot_id, item.key_path) for item in slot_children),
                        )
                else:
                    assert isinstance(root, _ComponentEmit)
                    root.slot_children = [*(root.slot_children or ()), *slot_children]
                    root.body_host = body_host
            if owns_preparation and mount_preparation is None:
                # A retained native leaf has no nested placement to prepare.
                # Shared hosts provide their own preparation and still validate
                # the complete attachment set before applying any changes.
                if (
                    not is_initial and fiber.parent_native is not None
                    and slot_children is None and not frame.has_authored_call
                    and not frame.staged_provider_updates
                    and len(emitted) == len(fiber.child_fibers) == 1
                    and isinstance(leaf := emitted[0], _NativeEmit) and not leaf.children
                    and isinstance(old := fiber.child_fibers[0], _NativeFiber)
                    and not old.child_fibers and not old.authored_roots_seen
                    and old.slot_id == leaf.slot_id and old.key_path == leaf.key_path
                    and old.kind == leaf.kind and old.mount_selectors == leaf.mount_selectors
                ):
                    owns_preparation = False
                else:
                    mount_preparation = _MountPreparation()
            if mount_preparation is not None and frame.staged_provider_updates:
                mount_preparation.changed_providers.update(
                    provider for provider, _ in frame.staged_provider_updates if provider.subscribers
                )
            if owns_preparation:
                assert mount_preparation is not None
                self._prepare_nested_mounts(fiber, emitted, attempt, prepared_children, mount_preparation)
                if shared_host:
                    mount_preparation.covered = prepared_children
                check_accepted_root = (
                    prepare_mounts and self._root_fiber is not None and fiber.parent_native is None
                    and not shared_host and self._has_accepted_authored_root(self._root_fiber)
                )
                check_accepted_host = bool(mount_preparation.affected_hosts)
                if check_accepted_root or check_accepted_host or frame.has_authored_call or (
                    prepare_mounts and any(child.authored_requests is not None for child in prepared_children)
                ):
                    self._preflight_enclosing_layout(
                        fiber, emitted, attempt, prepared_children,
                        validate_parent=not shared_host, reuse_prepared=True,
                        check_accepted_placement=check_accepted_root or check_accepted_host,
                    )
        except (Exception, GeneratorExit) as exc:
            rejected = None
            if isinstance(exc, AuthoredMountError) and prepared_children and owns_preparation:
                rejected = self._covered_rejection(fiber, entry_revision, exc, prepared_children, attempt)
            for prepared in prepared_children:
                prepared.steps.close()
            if frame.tentative_subscriptions:
                for sub in frame.tentative_subscriptions:
                    _call_collecting(sub.deactivate_and_unsubscribe, attempt.effect_errors)
            if prev_provider_values:
                for prov, old_val in prev_provider_values.values():
                    prov.value = old_val
            # Keep the dirt this render consumed, and any that arrived while it ran.
            entry_dirty_slots |= fiber.dirty_slots
            fiber.dirty_slots = entry_dirty_slots
            if isinstance(exc, GeneratorExit):
                raise
            error = exc
            if requests is not None and isinstance(exc, ValueError) and not isinstance(exc, AuthoredMountError):
                error = route_error(fiber.meta.name, requests, exc)
                error.__cause__ = exc
            if self._mounting_root:
                if error is exc:
                    raise
                raise error
            if not is_initial and raw_body is not None and isinstance(error, _MissingAuthoredMountPlanning):
                # An independently retried legacy helper still needs its latest
                # caller body. The requested emissions remain unapplied.
                fiber.body_children = raw_body
            if not is_initial and (prepared_call is None or mount_preparation is None):
                # Suppress retries of this failed revision only. A notification
                # during preparation may already have queued a valid successor.
                fiber.dirty = True
                fiber.pending_dirty_state = effective_dirty_state
                if fiber.scheduled_revision == entry_revision:
                    self._dirty_fibers.discard(fiber)
            raise _BodyExecutionError(error, rejected) from error

        try:
            yield emitted
        except GeneratorExit:
            for prepared in prepared_children:
                prepared.steps.close()
            if frame.tentative_subscriptions:
                for sub in frame.tentative_subscriptions:
                    _call_collecting(sub.deactivate_and_unsubscribe, attempt.effect_errors)
            if prev_provider_values:
                for prov, old_val in prev_provider_values.values():
                    prov.value = old_val
            fiber.dirty_slots |= entry_dirty_slots
            raise

        if slot_children is not None:
            fiber.body_children = raw_body
            fiber.uses_authored_routing = routed_body
            if routed_body and fiber.parent_native is not None:
                fiber.parent_native.authored_roots_seen = True

        # Body succeeded: commit staged hooks, slot locals, effects, handlers, and providers.
        fiber.pending_dirty_state = None
        if frame.staged_subscription_values:
            for sub_entry, sub_value, sub_providers in frame.staged_subscription_values:
                sub_entry.last_value = sub_value
                if sub_providers:
                    sub_entry.read_providers = sub_providers
        effect_errors = attempt.effect_errors
        if frame.replaced_subscriptions:
            for old_sub in frame.replaced_subscriptions:
                _call_collecting(old_sub.deactivate_and_unsubscribe, effect_errors)

        if fiber.hooks:
            visited_hk = frame.visited_hook_keys
            if visited_hk is None:
                for old_val in fiber.hooks.values():
                    if isinstance(old_val, _SubscriptionHook):
                        _call_collecting(old_val.deactivate_and_unsubscribe, effect_errors)
                fiber.hooks.clear()
                fiber.hook_enclosing_slots.clear()
            elif len(visited_hk) != len(fiber.hooks) or not visited_hk.issuperset(fiber.hooks):
                for hk in list(fiber.hooks):
                    if hk not in visited_hk:
                        old_val = fiber.hooks.pop(hk)
                        fiber.hook_enclosing_slots.pop(hk, None)
                        if isinstance(old_val, _SubscriptionHook):
                            _call_collecting(old_val.deactivate_and_unsubscribe, effect_errors)
        if frame.staged_hooks:
            fiber.hooks.update(frame.staged_hooks)
        if frame.staged_hook_enclosing:
            fiber.hook_enclosing_slots.update(frame.staged_hook_enclosing)

        if frame.tentative_subscriptions:
            # A store that notified while being subscribed was fenced out: the
            # entry was not committed yet. Re-read it now and render again if
            # the value moved.
            for new_sub in frame.tentative_subscriptions:
                if not new_sub.active or fiber.hooks.get(new_sub.slot_key) is not new_sub:
                    continue
                try:
                    current = new_sub.get()
                except Exception as exc:
                    effect_errors.append(exc)
                    continue
                if values_changed(new_sub.last_value, current):
                    fiber.dirty_slots.add(new_sub.slot_key)

        if fiber.slot_locals:
            visited_slk = frame.visited_slot_local_keys
            if visited_slk is None:
                fiber.slot_locals.clear()
            else:
                for slk in list(fiber.slot_locals):
                    if slk not in visited_slk:
                        fiber.slot_locals.pop(slk, None)
        if frame.staged_slot_locals:
            fiber.slot_locals.update(frame.staged_slot_locals)
        frame.committed = True

        if fiber.event_handlers:
            visited_ehk = frame.visited_event_handler_keys
            if visited_ehk is None:
                fiber.event_handlers.clear()
            else:
                for ehk in list(fiber.event_handlers):
                    if ehk not in visited_ehk:
                        fiber.event_handlers.pop(ehk, None)
        if frame.staged_event_handlers:
            fiber.event_handlers.update(frame.staged_event_handlers)

        if frame.staged_keyed_prev_values:
            fiber.keyed_prev_values.update(frame.staged_keyed_prev_values)

        if fiber.effects:
            # Retire removed effects. Each entry is removed and its cleanup
            # cleared before the cleanup runs, so a raising cleanup runs once
            # and is reported as an effect error.
            visited_ek = frame.visited_effect_keys
            for ek in list(fiber.effects):
                if visited_ek is None or ek not in visited_ek:
                    old_eff = fiber.effects.pop(ek)
                    cleanup = old_eff.cleanup
                    old_eff.cleanup = None
                    if cleanup is not None:
                        _call_collecting(cleanup, effect_errors)
        if frame.staged_effects:
            fiber.effects.update(frame.staged_effects)
            if any(e.needs_run for e in fiber.effects.values()):
                self._pending_effect_fibers.append(fiber)

        if fiber.subscribed_providers or frame.read_providers:
            read_provs = frame.read_providers
            if read_provs is None:
                for old_prov in list(fiber.subscribed_providers):
                    old_prov.subscribers.discard(fiber)
                fiber.subscribed_providers.clear()
            else:
                for old_prov in list(fiber.subscribed_providers):
                    if old_prov not in read_provs:
                        old_prov.subscribers.discard(fiber)
                        fiber.subscribed_providers.discard(old_prov)
                for new_prov in read_provs:
                    if new_prov not in fiber.subscribed_providers:
                        new_prov.subscribers.add(fiber)
                        fiber.subscribed_providers.add(new_prov)

        if fiber.context_providers:
            visited_pk = frame.visited_provider_keys
            for pk in list(fiber.context_providers):
                if visited_pk is None or pk not in visited_pk:
                    removed_prov = fiber.context_providers.pop(pk)
                    removed_prov.active = False
                    self._mark_provider_subscribers(removed_prov)
                    removed_prov.subscribers.clear()
        if frame.staged_providers:
            fiber.context_providers.update(frame.staged_providers)
        if frame.staged_provider_updates:
            for updated_prov, _new_val in frame.staged_provider_updates:
                if updated_prov.native_sources:
                    updated_prov.native_sources[-1].next(_new_val)
                prepared = None if mount_preparation is None else mount_preparation.prepared_subscribers.get(updated_prov)
                self._mark_provider_subscribers(updated_prov, prepared=prepared)

        if fiber.dirty_slots:
            # New dirt arrived during the body or the commit: render again.
            self._schedule_dirty(fiber)
        else:
            fiber.dirty = False

        # Ultra-fast leaf path: single direct _NativeFiber child (e.g., row -> CQLabel)
        # avoids collecting/comparing two native entry lists on every prop-only update!
        single_leaf_nf = (
            fiber.child_fibers[0]
            if not is_initial
            and fiber.parent_native is not None
            and len(fiber.child_fibers) == 1
            and isinstance(fiber.child_fibers[0], _NativeFiber)
            else None
        )
        prev_root_snapshot = (
            None
            if single_leaf_nf is not None or is_initial or fiber.parent_native is None
            else self._collect_native_entries(fiber.child_fibers, fiber.mount_selectors)
        )
        try:
            if routed_body:
                for prepared in prepared_children:
                    if prepared.fiber.route_owner is None:
                        prepared.fiber.layout_dependency = fiber
            if moves:
                self._detach_routed_moves(moves)
            sync_scope: AbstractContextManager[None] = _NO_RENDER_SCOPE
            enclosing_hosts: set[_NativeFiber | None] = {
                plan.fiber.parent_native for plan in prepared_children
                if plan.authored_requests is not None and plan.fiber.parent_native is not None
            }
            if owns_preparation and mount_preparation is not None:
                enclosing_hosts.update(mount_preparation.affected_hosts)
                if (
                    not is_initial and fiber.parent_native is None
                    and (check_accepted_root or routed_body or any(
                        plan.authored_requests is not None for plan in prepared_children
                    ))
                ):
                    enclosing_hosts.add(None)
            if enclosing_hosts:
                sync_scope = self._defer_native_syncs(enclosing_hosts)
            with sync_scope:
                structure_changed = self._reconcile_children(
                    fiber,
                    emitted,
                    parent_native=fiber.parent_native,
                    attempt=attempt,
                    is_initial=is_initial,
                )
                if owns_preparation and mount_preparation is not None:
                    for child, entry in mount_preparation.retained_components:
                        if not child.unmounted:
                            self._update_child_component(child, entry, attempt=attempt)
        finally:
            for prepared in prepared_children:
                prepared.steps.close()
            for move in moves:
                if move.detached:
                    attempt.teardown_errors.extend(self._release_fiber(move.fiber))
        fiber.subtree_has_value_props = _any_child_has_value_props(fiber.child_fibers)
        if not is_initial and fiber.parent_native is not None:
            if single_leaf_nf is not None:
                if structure_changed or len(fiber.child_fibers) != 1 or fiber.child_fibers[0] is not single_leaf_nf:
                    self._sync_native_parent(fiber.parent_native)
                    return True
                return False
            next_root_snapshot = self._collect_native_entries(fiber.child_fibers, fiber.mount_selectors)
            if structure_changed or _entries_differ(prev_root_snapshot, next_root_snapshot):
                self._sync_native_parent(fiber.parent_native)
                return True
        elif not is_initial and not shared_host and fiber.parent_native is None and self._root_fiber is not None:
            return self._sync_application_root() or structure_changed
        return structure_changed

    def _sync_application_root(self) -> bool:
        if None in self._deferred_native_syncs:
            self._deferred_native_syncs[None] = True
            return False
        assert self._root_fiber is not None
        native_nodes = self._root_native_nodes(self._root_fiber)
        if len(native_nodes) != 1 and not (not native_nodes and self._allows_empty_root()):
            raise _NativeFault(ValueError(
                "DirectRenderContext requires exactly one root native widget; "
                f"received {len(native_nodes)}"
            ))
        next_root = native_nodes[0] if native_nodes else None
        if next_root is self._root_mounted:
            return False
        self._root_mounted = next_root
        try:
            if next_root is None:
                on_empty = self.app_context_store.get(ON_APPLICATION_ROOT_EMPTIED)
                assert on_empty is not None
                on_empty()
            elif self._on_root_replaced is not None:
                self._on_root_replaced(next_root)
        except Exception as exc:
            raise _NativeFault(exc) from exc
        return True

    def _allows_empty_root(self) -> bool:
        return (
            self._root_fiber is not None
            and self.app_context_store.has(ON_APPLICATION_ROOT_EMPTIED)
            and self.app_context_store.get(ON_APPLICATION_ROOT_EMPTIED) is not None
        )

    def _mark_provider_subscribers(
        self, prov: _ContextProvider, *, prepared: set[_ComponentFiber] | None = None
    ) -> None:
        """Mark every fiber that read ``prov`` dirty after it changed or went away.

        Besides the fiber-wide marker, the hook slots that read ``prov`` are
        marked, so container scopes enclosing those reads re-run instead of
        being retained.
        """
        for sub in list(prov.subscribers):
            if sub.unmounted or (prepared is not None and sub in prepared):
                continue
            slots = sub.dirty_slots
            slots.add(_PROVIDER_DIRTY)
            for hook_key, hook in sub.hooks.items():
                if isinstance(hook, _SubscriptionHook) and prov in hook.read_providers:
                    slots.add(hook_key)
            self._schedule_dirty(sub)

    def _reconcile_children(
        self,
        owner: _OwnerFiber,
        emitted: list[_EmitItem],
        *,
        parent_native: _NativeFiber | None,
        attempt: _AttemptResourceLog,
        is_initial: bool,
    ) -> bool:
        """Reconcile ``owner``'s children against ``emitted``.

        Each child component is an isolation boundary: a matched child whose
        body raises keeps its old UI, and a new child whose first render
        raises is released and skipped. Both are recorded as body errors and
        the remaining siblings still reconcile. Children created by this call
        are committed when they are published into ``owner.child_fibers``; if
        anything else escapes before that, they are released before it
        propagates.
        """
        old_children = owner.child_fibers
        next_depth = owner.depth + 1 if isinstance(owner, _ComponentFiber) else owner.depth

        # Ultra-fast path: single-child match (e.g., leaf row -> CQLabel).
        if len(emitted) == 1 and len(old_children) == 1:
            item = emitted[0]
            existing = old_children[0]
            if isinstance(item, _RetainEmit):
                self._reassert_fiber_value_props(existing)
                return False
            if (
                isinstance(item, _NativeEmit)
                and isinstance(existing, _NativeFiber)
                and existing.slot_id == item.slot_id
                and existing.key_path == item.key_path
            ):
                remounted = self._update_native_fiber(existing, item, attempt=attempt)
                sel_changed = existing.mount_selectors != item.mount_selectors
                existing.mount_selectors = item.mount_selectors
                changed = remounted or sel_changed
                if changed and isinstance(owner, _NativeFiber):
                    self._sync_native_parent(owner)
                return changed
            if (
                isinstance(item, _ComponentEmit)
                and isinstance(existing, _ComponentFiber)
                and existing.meta._func is item.meta._func
                and existing.slot_id == item.slot_id
                and existing.key_path == item.key_path
            ):
                sel_changed = existing.mount_selectors != item.mount_selectors
                existing.mount_selectors = item.mount_selectors
                existing.providers = item.providers
                child_struct = self._update_child_component(existing, item, attempt=attempt)
                changed = child_struct or sel_changed
                if changed and isinstance(owner, _NativeFiber):
                    self._sync_native_parent(owner)
                return changed
            if (
                isinstance(item, _GroupEmit)
                and isinstance(existing, _GroupFiber)
                and existing.slot_id == item.slot_id
                and existing.key_path == item.key_path
            ):
                sel_changed = existing.mount_selectors != item.mount_selectors
                existing.mount_selectors = item.mount_selectors
                grp_struct = self._reconcile_children(
                    existing,
                    item.children,
                    parent_native=parent_native,
                    attempt=attempt,
                    is_initial=False,
                )
                existing.subtree_has_value_props = _any_child_has_value_props(existing.child_fibers)
                changed = grp_struct or sel_changed
                if changed and isinstance(owner, _NativeFiber):
                    self._sync_native_parent(owner)
                return changed

        # Initial mount fast path (no previous children).
        if not old_children:
            new_children: list[_ChildFiber] = []
            by_key: dict[tuple[Any, KeyPath], _ChildFiber] = {}
            try:
                for item in emitted:
                    if isinstance(item, _RetainEmit):
                        continue
                    ch = self._mount_child(
                        item,
                        depth=next_depth,
                        owner_path=owner.full_path,
                        parent_native=parent_native,
                        attempt=attempt,
                        is_initial=is_initial,
                    )
                    if ch is None:
                        continue
                    new_children.append(ch)
                    by_key[(ch.slot_id, ch.key_path)] = ch
            except BaseException:
                self._discard_children(new_children, attempt)
                raise
            owner.child_fibers = new_children
            owner.child_by_key = by_key
            if isinstance(owner, _NativeFiber) and new_children:
                self._sync_native_parent(owner)
            return bool(new_children)

        # General keyed + slot_id matching.
        old_map = owner.child_by_key
        reused: set[int] = set()
        next_children: list[_ChildFiber] = []
        next_by_key: dict[tuple[Any, KeyPath], _ChildFiber] = {}
        created: list[_ChildFiber] = []
        structure_changed = len(emitted) != len(old_children)

        try:
            for idx, item in enumerate(emitted):
                key = (item.slot_id, item.key_path)
                matched = old_map.get(key)
                if isinstance(item, _RetainEmit):
                    if matched is None:
                        continue
                    reused.add(id(matched))
                    if not structure_changed and old_children[idx] is not matched:
                        structure_changed = True
                    self._reassert_fiber_value_props(matched)
                    next_children.append(matched)
                    next_by_key[key] = matched
                    continue

                if matched is not None and id(matched) not in reused and _compatible_fiber(matched, item):
                    reused.add(id(matched))
                    if not structure_changed and old_children[idx] is not matched:
                        structure_changed = True
                    if isinstance(item, _ComponentEmit):
                        assert isinstance(matched, _ComponentFiber)
                        if matched.mount_selectors != item.mount_selectors:
                            structure_changed = True
                            matched.mount_selectors = item.mount_selectors
                        matched.providers = item.providers
                        if self._update_child_component(matched, item, attempt=attempt):
                            structure_changed = True
                    elif isinstance(item, _NativeEmit):
                        assert isinstance(matched, _NativeFiber)
                        if matched.mount_selectors != item.mount_selectors:
                            structure_changed = True
                            matched.mount_selectors = item.mount_selectors
                        if self._update_native_fiber(matched, item, attempt=attempt):
                            structure_changed = True
                    elif isinstance(item, _GroupEmit):
                        assert isinstance(matched, _GroupFiber)
                        if matched.mount_selectors != item.mount_selectors:
                            structure_changed = True
                            matched.mount_selectors = item.mount_selectors
                        if self._reconcile_children(
                            matched,
                            item.children,
                            parent_native=parent_native,
                            attempt=attempt,
                            is_initial=False,
                        ):
                            structure_changed = True
                        matched.subtree_has_value_props = _any_child_has_value_props(matched.child_fibers)
                    else:
                        assert isinstance(item, _MountAdvertEmit) and isinstance(matched, _AdvertFiber)
                        if matched.advertisement != item.advertisement:
                            structure_changed = True
                            matched.advertisement = item.advertisement
                    next_children.append(matched)
                    next_by_key[key] = matched
                else:
                    structure_changed = True
                    ch = self._mount_child(
                        item,
                        depth=next_depth,
                        owner_path=owner.full_path,
                        parent_native=parent_native,
                        attempt=attempt,
                        is_initial=False,
                    )
                    if ch is None:
                        continue
                    created.append(ch)
                    next_children.append(ch)
                    next_by_key[key] = ch

            # Remove dropped children before publishing, so a fault part way
            # through leaves each one either still owned by ``owner`` or gone.
            for ch in old_children:
                if id(ch) not in reused:
                    structure_changed = True
                    self._unmount_child_fiber(ch, attempt, parent_native)
        except BaseException:
            self._discard_children(created, attempt)
            raise

        owner.child_fibers = next_children
        owner.child_by_key = next_by_key
        if isinstance(owner, _NativeFiber) and structure_changed:
            self._sync_native_parent(owner)
        return structure_changed

    def _mount_child(
        self,
        item: _NativeEmit | _ComponentEmit | _GroupEmit | _MountAdvertEmit,
        *,
        depth: int,
        owner_path: tuple[Any, ...],
        parent_native: _NativeFiber | None,
        attempt: _AttemptResourceLog,
        is_initial: bool,
    ) -> _ChildFiber | None:
        """Mount a new child; ``None`` when its first render raised (recorded as a body error)."""
        try:
            return self._mount_emitted_item(
                item,
                depth=depth,
                owner_path=owner_path,
                parent_native=parent_native,
                attempt=attempt,
                is_initial=is_initial,
            )
        except _BodyExecutionError as wrapped:
            attempt.body_errors.append(wrapped.original)
            return None

    def _update_child_component(
        self,
        fiber: _ComponentFiber,
        item: _ComponentEmit,
        *,
        attempt: _AttemptResourceLog,
    ) -> bool:
        """Update a matched child; a body error keeps it as is and is recorded."""
        try:
            return self._update_component_fiber(fiber, item, attempt=attempt)
        except _BodyExecutionError as wrapped:
            attempt.body_errors.append(wrapped.original)
            return False

    def _discard_children(self, children: list[_ChildFiber], attempt: _AttemptResourceLog) -> None:
        """Release children created by a pass that is unwinding."""
        for ch in reversed(children):
            attempt.teardown_errors.extend(self._release_fiber(ch))

    @staticmethod
    def _new_component_fiber(
        item: _ComponentEmit,
        *,
        depth: int,
        parent_native: _NativeFiber | None,
        child_path: tuple[Any, ...],
    ) -> _ComponentFiber:
        return _ComponentFiber(
            slot_id=item.slot_id,
            key_path=item.key_path,
            meta=item.meta,
            args=item.args,
            kwargs=item.kwargs,
            depth=depth,
            mount_selectors=item.mount_selectors,
            providers=item.providers,
            parent_native=parent_native,
            is_classmethod_owner=item.is_classmethod_owner,
            full_path=child_path,
            route_owner=item.route_owner,
        )

    def _mount_emitted_item(
        self,
        item: _NativeEmit | _ComponentEmit | _GroupEmit | _MountAdvertEmit,
        *,
        depth: int,
        owner_path: tuple[Any, ...],
        parent_native: _NativeFiber | None,
        attempt: _AttemptResourceLog,
        is_initial: bool,
    ) -> _ChildFiber:
        """Create the fiber (and native nodes) for ``item``.

        On failure everything created here is released before the error
        propagates; the caller owns the result only once it returns.
        """
        child_path = (owner_path, item.slot_id, item.key_path)
        if isinstance(item, _ComponentEmit):
            if item.prepared_error is not None:
                raise item.prepared_error
            prepared = item.prepared_root
            cf = (
                self._new_component_fiber(
                    item, depth=depth, parent_native=parent_native, child_path=child_path
                )
                if prepared is None
                else prepared.fiber
            )
            try:
                if prepared is None:
                    self._render_component_fiber(
                        cf,
                        dirty_state=_EMPTY_DIRTY_STATE,
                        attempt=attempt,
                        is_initial=True,
                        slot_children=item.slot_children,
                        body_host=item.body_host,
                    )
                else:
                    if item.relocation is not None and item.relocation.detached:
                        assert parent_native is not None
                        self._attach_routed_move(item.relocation, item.mount_selectors, parent_native, depth)
                        cf.args = item.args
                        cf.kwargs = item.kwargs
                        cf.providers = item.providers
                    else:
                        cf.parent_native = parent_native
                        cf.depth = depth
                        cf.full_path = child_path
                    cf.route_owner = item.route_owner
                    self._apply_component_render(prepared.steps)
            except BaseException:
                attempt.teardown_errors.extend(self._release_fiber(cf))
                raise
            return cf

        if isinstance(item, _GroupEmit):
            gf = _GroupFiber(
                slot_id=item.slot_id,
                key_path=item.key_path,
                mount_selectors=item.mount_selectors,
                parent_native=parent_native,
                depth=depth,
                full_path=child_path,
            )
            if item.children:
                self._reconcile_children(
                    gf,
                    item.children,
                    parent_native=parent_native,
                    attempt=attempt,
                    is_initial=is_initial,
                )
                gf.subtree_has_value_props = _any_child_has_value_props(gf.child_fibers)
            return gf

        if isinstance(item, _MountAdvertEmit):
            return _AdvertFiber(
                slot_id=item.slot_id,
                key_path=item.key_path,
                advertisement=item.advertisement,
            )

        if item.relocation is not None and item.relocation.detached:
            assert parent_native is not None
            nf = item.relocation.fiber
            assert isinstance(nf, _NativeFiber)
            try:
                self._attach_routed_move(item.relocation, item.mount_selectors, parent_native, depth)
                nf.slot_id = item.slot_id
                nf.key_path = item.key_path
                self._update_native_fiber(nf, item, attempt=attempt)
            except BaseException:
                attempt.teardown_errors.extend(self._release_fiber(nf))
                raise
            return nf

        slot_id = child_path
        parent_obj = None if parent_native is None else parent_native.mounted.mountable
        mp = self._resolve_mount_point_for_create(parent_native, item.kind, item.mount_selectors)
        try:
            mounted = self.engine.direct_create_node(
                item.kind,
                item.props,
                slot_id=slot_id,
                call_site_id=item.call_site_id,
                parent=parent_obj,
                mount_point=mp,
                fire_on_mount=False,
            )
        except Exception as exc:
            raise _NativeFault(exc) from exc
        self._unfired_nodes[id(mounted)] = mounted
        has_vp = self._node_has_value_props(mounted)
        nf = _NativeFiber(
            slot_id=item.slot_id,
            key_path=item.key_path,
            kind=item.kind,
            mounted=mounted,
            mount_selectors=item.mount_selectors,
            parent_native=parent_native,
            depth=depth,
            full_path=child_path,
            has_value_props=has_vp,
            subtree_has_value_props=has_vp,
            route_owner=item.route_owner,
        )
        try:
            if item.body_adoption is not None:
                self._adopt_body(nf, item.body_adoption)
            if item.children:
                self._reconcile_children(
                    nf,
                    item.children,
                    parent_native=nf,
                    attempt=attempt,
                    is_initial=is_initial,
                )
                nf.subtree_has_value_props = has_vp or _any_child_has_value_props(nf.child_fibers)
            self._fire_on_mount(mounted)
        except BaseException:
            attempt.teardown_errors.extend(self._release_fiber(nf))
            raise
        return nf

    def _detach_routed_moves(self, moves: list[_RoutedMove]) -> None:
        old_hosts: set[_NativeFiber] = set()
        for move in moves:
            moving = move.fiber
            old_host = moving.parent_native
            if old_host is None:
                continue
            previous_owner = move.previous_owner
            previous_owner.child_fibers.remove(moving)
            del previous_owner.child_by_key[(moving.slot_id, moving.key_path)]
            nodes = {id(node) for node in self._live_native_roots([moving])}
            old_host.mounted.child_nodes = [
                node for node in old_host.mounted.child_nodes if id(node) not in nodes
            ]
            move.detached = True
            old_hosts.add(old_host)
        for host in old_hosts:
            self._sync_native_parent(host)

    def _attach_routed_move(
        self,
        move: _RoutedMove,
        selectors: tuple[SlotSelector, ...] | None,
        host: _NativeFiber,
        depth: int,
    ) -> None:
        moving = move.fiber
        old_host = moving.parent_native
        assert old_host is not None
        move.detached = False  # The mounting path owns cleanup from here.
        _rehome_fiber(moving, host, depth - moving.depth)
        moving.mount_selectors = selectors
        if host is old_host:
            return
        # Old on_unmount handlers must clear shared refs before replacement
        # on_mount handlers set them. The flush still defers native disposal.
        for node in self._live_native_roots([moving]):
            try:
                self._release_native(node)
            except Exception as exc:
                raise _NativeFault(exc) from exc
        self._recreate_natives([moving], host, old_host.mounted.mountable)

    def _adopt_body(self, nf: _NativeFiber, adoption: _BodyAdoption) -> None:
        """Move a with-body's fibers from the container's previous root into ``nf``.

        The fibers keep their state, hooks and effects. Their native objects
        are replaced under ``nf`` as on a container remount. Reconciliation
        then matches the with-body's emits against the retained fibers.
        """
        host = adoption.host
        moved = [
            ch
            for ch in host.child_fibers
            if (ch.slot_id, ch.key_path) in adoption.keys
        ]
        if not moved:
            return
        old_roots = self._live_native_roots(moved)
        moved_ids = {id(ch) for ch in moved}
        host.child_fibers = [ch for ch in host.child_fibers if id(ch) not in moved_ids]
        for ch in moved:
            del host.child_by_key[(ch.slot_id, ch.key_path)]
        dropped = {id(node) for node in old_roots}
        host.mounted.child_nodes = [n for n in host.mounted.child_nodes if id(n) not in dropped]
        depth_delta = nf.depth - host.depth
        for ch in moved:
            _rehome_fiber(ch, nf, depth_delta)
        nf.child_fibers = moved
        nf.child_by_key = {(ch.slot_id, ch.key_path): ch for ch in moved}
        for node in old_roots:
            try:
                self._release_native(node)
            except Exception as exc:
                raise _NativeFault(exc) from exc
        self._recreate_natives(moved, nf, host.mounted.mountable)
        self._sync_native_parent(nf)

    def _update_component_fiber(
        self,
        fiber: _ComponentFiber,
        item: _ComponentEmit,
        *,
        attempt: _AttemptResourceLog,
    ) -> bool:
        if item.prepared_error is not None:
            fiber.args = item.args
            fiber.kwargs = item.kwargs
            if item.slot_children is not None:
                fiber.body_children = item.slot_children
            fiber.dirty = True
            fiber.pending_dirty_state = _merge_dirty_states(fiber.pending_dirty_state, item.dirty_state)
            self._dirty_fibers.discard(fiber)
            raise item.prepared_error
        if item.prepared_root is not None:
            assert item.prepared_root.fiber is fiber
            fiber.route_owner = item.route_owner
            fiber.args = item.args
            fiber.kwargs = item.kwargs
            return self._apply_component_render(item.prepared_root.steps)
        if not _component_needs_render(fiber, item):
            self._reassert_fiber_value_props(fiber)
            return False
        # The new arguments are kept even if the body raises: the fiber stays
        # dirty with its pending dirt, so its next render (from the parent or
        # its own invalidation) uses them.
        fiber.args = item.args
        fiber.kwargs = item.kwargs
        return self._render_component_fiber(
            fiber,
            dirty_state=item.dirty_state if item.dirty_state is not None else _EMPTY_DIRTY_STATE,
            attempt=attempt,
            is_initial=False,
            slot_children=item.slot_children,
        )

    def _update_native_fiber(
        self,
        nf: _NativeFiber,
        item: _NativeEmit,
        *,
        attempt: _AttemptResourceLog,
    ) -> bool:
        nf.route_owner = item.route_owner
        try:
            needs_remount = self.engine.direct_patch_props(nf.mounted, item.kind, item.props)
        except Exception as exc:
            raise _NativeFault(exc) from exc
        if needs_remount:
            nf.kind = item.kind
            parent_nf = nf.parent_native
            parent_obj = None if parent_nf is None else parent_nf.mounted.mountable
            eff_sel = item.mount_selectors if item.mount_selectors is not None else nf.mount_selectors
            mp = self._resolve_mount_point_for_create(parent_nf, item.kind, eff_sel)
            old_mountable = nf.mounted.mountable

            def after_swap(replaced_node: MountedMountableNode) -> None:
                if nf.child_fibers:
                    # The engine disposed the old container's native subtree.
                    # Keep every descendant fiber, so component hooks and state
                    # survive, and re-create only the native objects.
                    self._recreate_native_children(nf, old_mountable)
                if item.children or nf.child_fibers:
                    self._reconcile_children(
                        nf, item.children, parent_native=nf, attempt=attempt, is_initial=False
                    )
                if parent_nf is not None:
                    self._sync_native_parent(parent_nf)
                else:
                    self._root_mounted = replaced_node
                    if self._on_root_replaced is not None:
                        try:
                            self._on_root_replaced(replaced_node)
                        except Exception as exc:
                            raise _NativeFault(exc) from exc

            try:
                self.engine.direct_remount_node(
                    nf.mounted,
                    item.kind,
                    item.props,
                    parent=parent_obj,
                    mount_point=mp,
                    after_swap=after_swap,
                )
            except _NativeFault:
                raise
            except Exception as exc:
                raise _NativeFault(exc) from exc
            nf.has_value_props = self._node_has_value_props(nf.mounted)
            nf.subtree_has_value_props = nf.has_value_props or _any_child_has_value_props(nf.child_fibers)
            return True

        nf.has_value_props = self._node_has_value_props(nf.mounted)
        if item.children or nf.child_fibers:
            self._reconcile_children(
                nf,
                item.children,
                parent_native=nf,
                attempt=attempt,
                is_initial=False,
            )
        nf.subtree_has_value_props = nf.has_value_props or _any_child_has_value_props(nf.child_fibers)
        return False

    def _recreate_native_children(self, owner: _NativeFiber, old_owner_obj: object) -> None:
        """Re-create the native objects of ``owner``'s descendants under its new object."""
        self._recreate_natives(owner.child_fibers, owner, old_owner_obj)
        self._sync_native_parent(owner)

    def _recreate_natives(
        self,
        fibers: list[_ChildFiber],
        parent_native: _NativeFiber,
        old_parent_obj: object,
    ) -> None:
        for ch in fibers:
            if isinstance(ch, _NativeFiber):
                old_node = ch.mounted
                old_obj = old_node.mountable
                # Re-create from the node's effective props. A ``master`` that was
                # implied by the old parent (Tk) is implied again by the new one.
                props = {
                    name: value
                    for name, value in old_node.effective_props.items()
                    if not (name == "master" and value is old_parent_obj)
                }
                mp = self._resolve_mount_point_for_create(parent_native, ch.kind, ch.mount_selectors)
                try:
                    ch.mounted = self.engine.direct_create_node(
                        ch.kind,
                        props,
                        slot_id=old_node.key.slot_id,
                        call_site_id=old_node.key.call_site_id,
                        parent=parent_native.mounted.mountable,
                        mount_point=mp,
                        fire_on_mount=False,
                    )
                except Exception as exc:
                    raise _NativeFault(exc) from exc
                self._unfired_nodes[id(ch.mounted)] = ch.mounted
                # Built from the effective props so the widget looks the same,
                # but only the props the author declared stay declared: a value
                # prop the author has since omitted must not be reasserted.
                declared = old_node.element.props
                new_element = ch.mounted.element
                ch.mounted.element = replace(
                    new_element,
                    props={
                        name: value
                        for name, value in new_element.props.items()
                        if name in declared or (name == "master" and name not in props)
                    },
                )
                ch.has_value_props = self._node_has_value_props(ch.mounted)
                if ch.child_fibers:
                    self._recreate_natives(ch.child_fibers, ch, old_obj)
                    self._sync_native_parent(ch)
                self._fire_on_mount(ch.mounted)
            elif isinstance(ch, (_ComponentFiber, _GroupFiber)):
                self._recreate_natives(ch.child_fibers, parent_native, old_parent_obj)

    def _resolve_mount_point_for_create(
        self,
        parent_native: _NativeFiber | None,
        kind: str,
        selectors: tuple[SlotSelector, ...] | None,
    ) -> Any:
        if parent_native is None:
            return None
        try:
            if selectors is None:
                return self.engine._default_mount_point_for_child(
                    parent_native.mounted.spec,
                    self.engine._spec_for(kind),
                )
            mp, _ = self.engine._resolve_child_mount(
                parent_native.mounted.spec,
                UIElement(kind=kind, props={}),
                selectors,
            )
            return mp
        except Exception:
            return None

    def _collect_native_entries(
        self,
        fibers: list[_ChildFiber],
        inherited_selectors: tuple[SlotSelector, ...] | None,
    ) -> list[tuple[MountedMountableNode | PyrolyzeMountAdvertisement, tuple[SlotSelector, ...] | None]]:
        out: list[tuple[MountedMountableNode | PyrolyzeMountAdvertisement, tuple[SlotSelector, ...] | None]] = []
        self._collect_native_entries_into(fibers, inherited_selectors, out)
        return out

    def _collect_native_entries_into(
        self,
        fibers: list[_ChildFiber],
        inherited_selectors: tuple[SlotSelector, ...] | None,
        out: list[tuple[MountedMountableNode | PyrolyzeMountAdvertisement, tuple[SlotSelector, ...] | None]],
    ) -> None:
        for ch in fibers:
            if isinstance(ch, _AdvertFiber):
                out.append((ch.advertisement, None))
            elif isinstance(ch, _NativeFiber):
                eff = ch.mount_selectors if ch.mount_selectors is not None else inherited_selectors
                out.append((ch.mounted, eff))
            else:
                eff = ch.mount_selectors if ch.mount_selectors is not None else inherited_selectors
                self._collect_native_entries_into(ch.child_fibers, eff, out)

    @contextmanager
    def _defer_native_syncs(self, hosts: Iterable[_NativeFiber | None]) -> Iterator[None]:
        """Hold attachment syncs until apply completes. None is the application host."""
        owned = set(hosts).difference(self._deferred_native_syncs)
        self._deferred_native_syncs.update(dict.fromkeys(owned, False))
        try:
            yield
        except BaseException:
            for host in owned:
                del self._deferred_native_syncs[host]
            raise
        else:
            pending = [host for host in owned if self._deferred_native_syncs.pop(host)]
            for host in pending:
                if host is None:
                    self._sync_application_root()
                else:
                    self._sync_native_parent(host)

    def _sync_native_parent(self, parent_nf: _NativeFiber) -> None:
        if parent_nf in self._deferred_native_syncs:
            self._deferred_native_syncs[parent_nf] = True
            return
        entries = self._collect_native_entries(parent_nf.child_fibers, None)
        try:
            self.engine.direct_sync_children(parent_nf.mounted, entries)
        except Exception as exc:
            raise _NativeFault(exc) from exc

    def _node_has_value_props(self, node: MountedMountableNode) -> bool:
        spec = node.spec
        mountable = node.mountable
        declared = node.element.props
        for name in node.effective_props:
            if declared.get(name, MISSING) is MISSING:
                continue
            prop = spec.props.get(name)
            if prop is not None and self.engine._is_value_prop(mountable, spec, prop):
                return True
        return False

    def _reassert_fiber_value_props(self, fiber: _ChildFiber) -> None:
        if isinstance(fiber, _NativeFiber):
            if not fiber.subtree_has_value_props:
                return
            if fiber.has_value_props:
                try:
                    self.engine.reassert_value_props(fiber.mounted.mountable)
                except Exception as exc:
                    raise _NativeFault(exc) from exc
            for ch in fiber.child_fibers:
                self._reassert_fiber_value_props(ch)
        elif isinstance(fiber, (_ComponentFiber, _GroupFiber)):
            if not fiber.subtree_has_value_props:
                return
            for ch in fiber.child_fibers:
                self._reassert_fiber_value_props(ch)

    def _unmount_child_fiber(
        self,
        ch: _ChildFiber,
        attempt: _AttemptResourceLog,
        parent_native: _NativeFiber | None,
    ) -> None:
        """Remove a published child during reconciliation.

        Cleanup errors are effect errors; an error from the native unmount is
        a native fault.

        The child's native nodes are detached from their parent node's
        ``child_nodes`` before they are released. The parent is resynced only
        after every dropped child is gone, so without this a fault part way
        through would let the root teardown reach an already released node
        through the parent and release it again. A node whose release raised
        before it completed is still live and still owned by its fiber, so the
        teardown releases it through ``_live_native_roots`` instead.
        """
        attempt.effect_errors.extend(self._unmount_fiber_subscriptions_and_effects(ch))
        roots = self._live_native_roots([ch])
        if parent_native is not None and roots:
            parent_node = parent_native.mounted
            dropped = {id(node) for node in roots}
            parent_node.child_nodes = [n for n in parent_node.child_nodes if id(n) not in dropped]
        for node in roots:
            try:
                self._release_native(node)
            except Exception as exc:
                raise _NativeFault(exc) from exc

    def _release_fiber(self, fiber: _ChildFiber) -> list[Exception]:
        """Tear down ``fiber``'s subtree (fibers and live native nodes); return the errors."""
        errors = self._unmount_fiber_subscriptions_and_effects(fiber)
        for node in self._live_native_roots([fiber]):
            try:
                self._release_native(node)
            except Exception as exc:
                errors.append(exc)
        return errors

    def _fire_on_mount(self, node: MountedMountableNode) -> None:
        try:
            self.engine.direct_fire_on_mount(node)
        except Exception as exc:
            raise _NativeFault(exc) from exc
        self._unfired_nodes.pop(id(node), None)

    def _release_native(self, node: MountedMountableNode) -> None:
        """Release ``node`` and its subtree; skip its ``on_unmount`` if its ``on_mount`` never fired."""
        if self._unfired_nodes.get(id(node)) is node:
            del self._unfired_nodes[id(node)]
            self.engine.direct_release_unmounted(node)
        else:
            self.engine.unmount(node)

    def _live_native_roots(self, fibers: list[_ChildFiber]) -> list[MountedMountableNode]:
        """Return the topmost live native nodes owned by ``fibers``' subtrees.

        A node attached under a node already returned is covered by its
        ``engine.unmount``. A node the native tree does not reach (published but
        not yet synced into its parent when a pass failed) is returned on its
        own. Nodes the engine has already released are skipped, so each node
        is released exactly once.
        """
        roots: list[MountedMountableNode] = []
        covered: set[int] = set()
        is_live = self.engine.direct_is_live

        def cover(node: MountedMountableNode) -> None:
            stack = [node]
            while stack:
                current = stack.pop()
                covered.add(id(current))
                stack.extend(current.child_nodes)

        def walk(children: list[_ChildFiber]) -> None:
            for ch in children:
                if isinstance(ch, _NativeFiber):
                    node = ch.mounted
                    if id(node) not in covered and is_live(node):
                        roots.append(node)
                        cover(node)
                    walk(ch.child_fibers)
                elif isinstance(ch, (_ComponentFiber, _GroupFiber)):
                    walk(ch.child_fibers)

        walk(fibers)
        return roots

    def _unmount_fiber_subscriptions_and_effects(self, node: _ChildFiber) -> list[Exception]:
        errors: list[Exception] = []
        if isinstance(node, _ComponentFiber):
            node.unmounted = True
            for ch in node.child_fibers:
                errors.extend(self._unmount_fiber_subscriptions_and_effects(ch))
            for prov in list(node.subscribed_providers):
                prov.subscribers.discard(node)
            node.subscribed_providers.clear()
            for prov in node.context_providers.values():
                prov.active = False
                prov.subscribers.clear()
            node.context_providers.clear()
            for eff in node.effects.values():
                if eff.cleanup is not None:
                    cleanup = eff.cleanup
                    eff.cleanup = None
                    _call_collecting(cleanup, errors)
            node.effects.clear()
            for val in node.hooks.values():
                if isinstance(val, _SubscriptionHook):
                    _call_collecting(val.deactivate_and_unsubscribe, errors)
            node.hooks.clear()
            node.slot_locals.clear()
            node.event_handlers.clear()
            node.keyed_prev_values.clear()
        elif isinstance(node, (_NativeFiber, _GroupFiber)):
            for ch in node.child_fibers:
                errors.extend(self._unmount_fiber_subscriptions_and_effects(ch))
        return errors

    def _run_pending_effects(self, *, collect_errors: bool = False) -> list[Exception]:
        errors: list[Exception] = []
        while self._pending_effect_fibers:
            fibers = self._pending_effect_fibers
            self._pending_effect_fibers = []
            for fiber in fibers:
                if fiber.unmounted or self._closed:
                    continue
                for eff in list(fiber.effects.values()):
                    if not eff.needs_run:
                        continue
                    eff.needs_run = False
                    if eff.cleanup is not None:
                        cleanup = eff.cleanup
                        eff.cleanup = None
                        _call_collecting(cleanup, errors)
                    eff.has_run = True
                    eff.ran_deps = eff.deps
                    try:
                        cleanup = eff.effect_fn()
                        eff.cleanup = cleanup if callable(cleanup) else None
                    except Exception as exc:
                        errors.append(exc)
        if not collect_errors:
            _raise_collected(errors, "direct effect errors")
        return errors


def _call_collecting(fn: Callable[[], Any], errors: list[Exception]) -> None:
    try:
        fn()
    except Exception as exc:
        errors.append(exc)


class _BodyExecutionError(Exception):
    __slots__ = ("original", "rejected")

    def __init__(
        self, original: Exception, rejected: dict[_ComponentFiber, int] | None = None,
    ) -> None:
        super().__init__(str(original))
        self.original = original
        self.rejected = rejected


def _keyed_item_dirty(prev: Any, cur: Any, *, has_prev: bool) -> Any:
    if isinstance(cur, tuple):
        if has_prev and isinstance(prev, tuple) and len(prev) == len(cur):
            return tuple(_keyed_item_dirty(p, c, has_prev=True) for p, c in zip(prev, cur, strict=True))
        return tuple(_keyed_item_dirty(None, c, has_prev=False) for c in cur)
    if not has_prev:
        return True
    return values_changed(prev, cur)


def _any_dirty_tree(dirt: Any) -> bool:
    if isinstance(dirt, tuple):
        return any(_any_dirty_tree(x) for x in dirt)
    return bool(dirt)


def _copy_body_emissions(entries: list[_EmitItem]) -> list[_EmitItem]:
    """Give each candidate its own placement fields and prepared-call slots."""
    result: list[_EmitItem] = []
    for item in entries:
        if isinstance(item, (_NativeEmit, _GroupEmit)):
            result.append(replace(item, children=_copy_body_emissions(item.children)))
        elif isinstance(item, _ComponentEmit) and item.slot_children is not None:
            result.append(replace(item, slot_children=_copy_body_emissions(item.slot_children)))
        else:
            result.append(replace(item))
    return result


def _native_element_count(nodes: Iterable[EmittedNode]) -> int:
    return sum(
        1 if isinstance(node, UIElement) else _native_element_count(node.children)
        if isinstance(node, MountDirective) else 0
        for node in nodes
    )


def _with_mount_selector(
    node: UIElement, selectors: tuple[SlotSelector, ...] | None
) -> EmittedNode:
    return node if selectors is None else MountDirective(selectors, (node,))


def _component_needs_render(fiber: _ComponentFiber, item: _ComponentEmit) -> bool:
    return (
        fiber.dirty
        or fiber.pending_dirty_state is not None
        or bool(fiber.dirty_slots)
        or item.slot_children is not None
        or not values_equal(fiber.args, item.args)
        or not values_equal(fiber.kwargs, item.kwargs)
    )


def _compatible_fiber(existing: _ChildFiber, item: _EmitItem) -> bool:
    if isinstance(item, _ComponentEmit):
        return isinstance(existing, _ComponentFiber) and existing.meta._func is item.meta._func
    if isinstance(item, _NativeEmit):
        return isinstance(existing, _NativeFiber)
    if isinstance(item, _GroupEmit):
        return isinstance(existing, _GroupFiber)
    if isinstance(item, _MountAdvertEmit):
        return isinstance(existing, _AdvertFiber)
    return False


def _container_root_native(fiber: _ComponentFiber) -> _NativeFiber | None:
    """The native root of an authored container, through nested component roots."""
    node: _ChildFiber = fiber
    while isinstance(node, _ComponentFiber) and len(node.child_fibers) == 1:
        node = node.child_fibers[0]
    return node if isinstance(node, _NativeFiber) else None


def _rehome_fiber(fiber: _ChildFiber, parent_native: _NativeFiber, depth_delta: int) -> None:
    """Point ``fiber``'s subtree at its new native parent and depth."""
    if isinstance(fiber, _AdvertFiber):
        return
    fiber.parent_native = parent_native
    fiber.depth += depth_delta
    for ch in fiber.child_fibers:
        if isinstance(fiber, _NativeFiber):
            # Below a moved native fiber the native parent stays; only depths shift.
            _shift_depth(ch, depth_delta)
        else:
            _rehome_fiber(ch, parent_native, depth_delta)


def _shift_depth(fiber: _ChildFiber, depth_delta: int) -> None:
    if isinstance(fiber, _AdvertFiber):
        return
    fiber.depth += depth_delta
    for ch in fiber.child_fibers:
        _shift_depth(ch, depth_delta)


def _any_child_has_value_props(children: list[_ChildFiber]) -> bool:
    for ch in children:
        if isinstance(ch, (_NativeFiber, _ComponentFiber, _GroupFiber)) and ch.subtree_has_value_props:
            return True
    return False


def _entries_differ(
    old: list[tuple[MountedMountableNode | PyrolyzeMountAdvertisement, tuple[SlotSelector, ...] | None]] | None,
    new: list[tuple[MountedMountableNode | PyrolyzeMountAdvertisement, tuple[SlotSelector, ...] | None]],
) -> bool:
    if old is None or len(old) != len(new):
        return True
    for (o_item, o_sel), (n_item, n_sel) in zip(old, new, strict=True):
        if o_sel != n_sel:
            return True
        if isinstance(o_item, MountedMountableNode) and isinstance(n_item, MountedMountableNode):
            if o_item.mountable is not n_item.mountable:
                return True
        elif o_item != n_item:
            return True
    return False


__all__ = ["DirectRenderContext"]
