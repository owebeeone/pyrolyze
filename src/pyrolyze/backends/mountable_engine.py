"""Generic spec-driven engine for generated mountable libraries."""

from __future__ import annotations

import ast
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
import importlib
from typing import Any, Callable, Iterator, Mapping

from frozendict import frozendict

from pyrolyze.api import (
    MISSING,
    EmittedNode,
    MountDirective,
    MountKeySelector,
    MountSelector,
    PyrolyzeMountAdvertisement,
    SlotSelector,
    UIElement,
)
from pyrolyze.backends.mounts import MountedRef, apply_mount_states
from pyrolyze.runtime._equality import values_changed
from pyrolyze.runtime.context_state_lcm.event_handler_slot_context import final_handler_callback
from pyrolyze.backends.model import (
    AccessorKind,
    FillPolicy,
    MethodMode,
    MountPointSpec,
    MountState,
    OMITTED_MOUNT_ARGUMENT,
    PropMode,
    TypeRef,
    UiEventSpec,
    UiMethodSpec,
    UiPropSpec,
    UiWidgetSpec,
)

_TK_CHILD_GEOMETRY_METHOD_NAMES = frozenset({"pack", "grid", "place"})
_EMPTY_FROZENDICT: frozendict[str, Any] = frozendict()


@dataclass(frozen=True, slots=True)
class MountableNodeKey:
    slot_id: Any | None
    call_site_id: int | str | None
    kind: str


@dataclass(slots=True)
class MountedMountableNode:
    key: MountableNodeKey
    element: UIElement
    spec: UiWidgetSpec
    mountable: object
    effective_props: dict[str, Any] = field(default_factory=dict)
    child_nodes: list["MountedMountableNode"] = field(default_factory=list)
    mount_states: dict[tuple[object, ...], MountState] = field(default_factory=dict)
    _child_attachments: tuple[tuple[object, Any, MountPointSpec, frozendict[str, Any]], ...] = field(
        default=(), repr=False
    )
    _child_mount_direct: bool = field(default=False, repr=False)


@dataclass(frozen=True, slots=True)
class _FlattenedMountAttachment:
    element: UIElement
    mount_point: MountPointSpec
    values: frozendict[str, Any]


@dataclass(frozen=True, slots=True)
class _NaturalMountInput:
    element: UIElement
    selectors: tuple[SlotSelector, ...] | None


@dataclass(frozen=True, slots=True)
class _NaturalMountAdvertisementAnchor:
    advertisement: PyrolyzeMountAdvertisement


@dataclass(frozen=True, slots=True)
class _AdvertProvider:
    anchor_index: int
    advertisement: PyrolyzeMountAdvertisement


@dataclass(frozen=True, slots=True)
class _SelectorRoutingResult:
    provider_anchor_index: int | None
    selectors: tuple[SlotSelector, ...] | None


@dataclass(frozen=True, slots=True)
class _PendingMountHandler:
    spec: UiWidgetSpec
    effective_props: Mapping[str, Any]
    mountable: object


@dataclass(slots=True)
class _MountHandlerHold:
    """Holds back ``on_mount`` of the next ``_mount_node`` call (a remount).

    The replacement's ``on_mount`` runs only once it has taken the old
    widget's place, after the old widget's ``on_unmount``.
    """

    pending: _PendingMountHandler | None = None


class MountableEngine:
    def __init__(
        self,
        mountable_specs: Mapping[str, UiWidgetSpec],
        *,
        read_current_prop_value: Callable[[object, UiWidgetSpec, str], Any] | None = None,
        connect_event_signal: Callable[[object, UiEventSpec, Callable[..., None]], None] | None = None,
        capture_placement: Callable[[object], object | None] | None = None,
        restore_placement: Callable[[object, object | None], None] | None = None,
        dispose_mountable: Callable[[object], None] | None = None,
        is_value_prop: Callable[[object, UiWidgetSpec, UiPropSpec], bool] | None = None,
        after_event_dispatch: Callable[[object], None] | None = None,
    ):
        """``is_value_prop`` says which props hold a value the user can change in
        the widget. For those, an update whose prop equals the last applied value
        still re-applies it when the live getter (``read_current_prop_value``)
        disagrees, so a rejected or clamped user edit is reverted. The default
        treats props read through an adapter method or Python property
        (``AccessorKind.METHOD`` / ``PYTHON_PROPERTY`` getters) as value props.

        ``after_event_dispatch`` is called with the mountable after an event
        handler returns. A backend can use it to schedule
        ``reassert_value_props`` for a handler that changed no state.
        """
        self._mountable_specs = mountable_specs
        self._resolved_specs: dict[str, UiWidgetSpec] = {}
        self._default_mount_point_cache: dict[tuple[str, str], MountPointSpec] = {}
        self._is_value_prop = is_value_prop or _default_is_value_prop
        self._mountable_types: dict[str, type[object]] = {}
        self._read_current_prop_value = read_current_prop_value
        self._connect_event_signal = connect_event_signal
        self._capture_placement = capture_placement
        self._restore_placement = restore_placement
        self._dispose_mountable = dispose_mountable
        self._after_event_dispatch = after_event_dispatch
        # Event bookkeeping is keyed by ``id(mountable)``; ``_event_mountables``
        # holds the mountable itself, so an id is never reused while it has
        # entries, and every lookup checks that the id still names that object.
        self._event_callbacks: dict[int, dict[str, Callable[..., None] | None]] = {}
        self._event_widget_specs: dict[int, UiWidgetSpec] = {}
        self._connected_events: set[tuple[int, str]] = set()
        self._event_mountables: dict[int, object] = {}
        # The node that currently holds each mountable, for
        # ``reassert_value_props``; lookups check ``node.mountable`` too.
        self._event_nodes: dict[int, MountedMountableNode] = {}
        # One frame per ``_mount_children`` call: mountables replaced in place
        # whose disposal waits until that parent has re-applied its mount states.
        self._deferred_disposals: list[list[object]] = []
        # Lifecycle handler errors of the outermost ``mount`` / ``update``. They
        # never abort the tree change; they are raised once it is committed.
        self._handler_errors: list[Exception] | None = None
        self._mount_handler_hold: _MountHandlerHold | None = None

    def mount(
        self,
        element: UIElement,
        *,
        slot_id: Any | None = None,
        call_site_id: int | str | None = None,
    ) -> MountedMountableNode:
        with self._collecting_handler_errors():
            spec = self._spec_for(element.kind)
            effective_props = self._initial_effective_props(spec, element)
            return self._mount_node(
                element=element,
                spec=spec,
                effective_props=effective_props,
                key=MountableNodeKey(
                    slot_id=slot_id if slot_id is not None else element.slot_id,
                    call_site_id=call_site_id if call_site_id is not None else element.call_site_id,
                    kind=element.kind,
                ),
            )

    def update(
        self,
        node: MountedMountableNode,
        element: UIElement,
        *,
        slot_id: Any | None = None,
        call_site_id: int | str | None = None,
    ) -> MountedMountableNode:
        if self._handler_errors is not None:
            # The outer operation already collects errors in lifecycle order.
            return self._update_node(node, element, slot_id=slot_id, call_site_id=call_site_id)
        with self._collecting_handler_errors():
            return self._update_node(node, element, slot_id=slot_id, call_site_id=call_site_id)

    def unmount(self, node: MountedMountableNode) -> None:
        """Tear down ``node``: run its subtree's ``on_unmount``, then dispose it.

        For a host closing a mounted root, or dropping one before mounting a
        new root. Handlers run parent first, before any disposal, as for a
        child removed by ``update``. A raising handler does not stop the
        teardown; the errors are raised once the whole subtree is disposed.
        The caller detaches the root widget from its native parent, if any.
        """

        with self._operation_scope(), self._collecting_handler_errors():
            self._unmount_node_subtree(node)
            self._dispose_node_subtree(node)

    # ----------------------------------------------------------------- Direct seam

    @contextmanager
    def direct_defer_disposals(self) -> Iterator[None]:
        """Defer native widget disposal until the enclosing reconciliation exits."""
        self._deferred_disposals.append([])
        try:
            yield
        finally:
            self._dispose_deferred(self._deferred_disposals.pop())

    @contextmanager
    def direct_collect_lifecycle_errors(self, errors: list[Exception]) -> Iterator[None]:
        """Collect ``on_mount``/``on_unmount`` handler errors into ``errors`` instead of raising.

        Direct Mode reports a raising lifecycle handler like a raising effect:
        the native operation it came from completed, so it must not be mistaken
        for a native fault. Operations inside the scope still raise every other
        error. Inside an enclosing collector, handler errors go to that one.
        """
        if self._handler_errors is not None:
            yield
            return
        self._handler_errors = errors
        try:
            yield
        finally:
            self._handler_errors = None

    def direct_is_live(self, node: MountedMountableNode) -> bool:
        """Return True while ``node`` holds a native object this engine has not released."""
        return self._event_nodes.get(id(node.mountable)) is node

    @contextmanager
    def _operation_scope(self) -> Iterator[None]:
        """Backend-overridable scope wrapping Direct Mode native operations."""
        yield

    @contextmanager
    def _node_scope(self, slot_id: Any | None) -> Iterator[None]:
        """Backend-overridable per-node scope for Direct Mode node creation."""
        _ = slot_id
        yield

    def direct_create_node(
        self,
        kind: str,
        props: Mapping[str, Any],
        *,
        slot_id: Any | None = None,
        call_site_id: int | str | None = None,
        parent: object | None = None,
        mount_point: MountPointSpec | None = None,
        fire_on_mount: bool = True,
    ) -> MountedMountableNode:
        """Create one native node via adapter-owned hooks without mounting children."""
        with self._operation_scope(), self._collecting_handler_errors():
            spec = self._spec_for(kind)
            element = UIElement(kind=kind, props=dict(props), slot_id=slot_id, call_site_id=call_site_id)
            if parent is not None and mount_point is not None:
                element = self._with_implicit_parent_constructor_props(
                    element, parent=parent, mount_point=mount_point
                )
            effective_props = self._initial_effective_props(spec, element)
            key = MountableNodeKey(slot_id=slot_id, call_site_id=call_site_id, kind=kind)
            hold = self._mount_handler_hold
            self._mount_handler_hold = None
            with self._node_scope(slot_id):
                mountable = self._create_mountable(spec, effective_props)
            node = MountedMountableNode(
                key=key,
                element=element,
                spec=spec,
                mountable=mountable,
                effective_props=dict(effective_props),
                child_nodes=[],
                mount_states={},
                _child_attachments=(),
            )
            self._event_nodes[id(mountable)] = node
            if hold is not None:
                hold.pending = _PendingMountHandler(
                    spec=spec, effective_props=dict(effective_props), mountable=mountable
                )
            elif fire_on_mount:
                self._call_on_mount(spec, effective_props, mountable)
            return node

    def direct_fire_on_mount(self, node: MountedMountableNode) -> None:
        """Fire ``on_mount`` for a node created with ``fire_on_mount=False``."""
        with self._operation_scope(), self._collecting_handler_errors():
            self._call_on_mount(node.spec, node.effective_props, node.mountable)

    def direct_would_remount(
        self,
        node: MountedMountableNode,
        kind: str,
        next_props: Mapping[str, Any],
    ) -> bool:
        """Return True if patching ``node`` with ``(kind, next_props)`` requires remount."""
        spec = self._spec_for(kind)
        if spec.kind != node.spec.kind:
            return True
        effective = node.effective_props
        for name, value in next_props.items():
            if value is MISSING:
                continue
            prop = spec.props.get(name)
            if prop is None:
                if name in spec.constructor_params and values_changed(effective.get(name, MISSING), value):
                    return True
                continue
            if prop.mode is PropMode.CREATE_ONLY_REMOUNT and values_changed(effective.get(name, MISSING), value):
                return True
        return False

    def direct_patch_props(
        self,
        node: MountedMountableNode,
        kind: str,
        next_props: Mapping[str, Any],
    ) -> bool:
        """Patch sparse props on ``node`` via adapter-owned hooks.

        Returns ``True`` when the update requires remounting (widget kind changed
        or a constructor/``CREATE_ONLY_REMOUNT`` prop changed) without mutating
        the old native object.
        """
        with self._operation_scope(), self._collecting_handler_errors():
            spec = self._spec_for(kind)
            if spec.kind != node.spec.kind:
                return True
            next_effective = dict(node.effective_props)
            changed_props: dict[str, Any] = {}
            remount_required = False
            lifecycle_names = _lifecycle_prop_names(spec)
            for name, value in next_props.items():
                if value is MISSING:
                    continue
                if name in lifecycle_names:
                    next_effective[name] = value
                    continue
                if name in spec.events:
                    if values_changed(next_effective.get(name, MISSING), value):
                        next_effective[name] = value
                        changed_props[name] = value
                    continue
                prop = spec.props.get(name)
                if prop is None:
                    if name not in spec.constructor_params:
                        raise ValueError(
                            f"unsupported prop {name!r} for mountable kind {spec.kind!r}"
                        )
                    if not values_changed(next_effective.get(name, MISSING), value):
                        continue
                    next_effective[name] = value
                    changed_props[name] = value
                    remount_required = True
                    continue
                if prop.mode is PropMode.READONLY:
                    raise ValueError(f"readonly prop {name!r} may not be updated")
                if prop.mode is PropMode.CREATE_ONLY:
                    continue
                if not values_changed(next_effective.get(name, MISSING), value) and not self._live_value_differs(
                    node.mountable, spec, prop, value
                ):
                    continue
                next_effective[name] = value
                changed_props[name] = value
                if prop.mode is PropMode.CREATE_ONLY_REMOUNT:
                    remount_required = True

            if remount_required:
                for name in lifecycle_names:
                    if name in next_effective:
                        node.effective_props[name] = next_effective[name]
                return True

            if changed_props:
                self._apply_changed_props(node.mountable, spec, changed_props)
                self._apply_changed_methods(node.mountable, spec, next_effective, changed_props)
                if any(name in spec.events for name in changed_props):
                    self._apply_mount_events(node.mountable, spec, next_effective)
            node.effective_props = next_effective
            node.element = UIElement(
                kind=kind,
                props=dict(next_props),
                slot_id=node.key.slot_id,
                call_site_id=node.key.call_site_id,
            )
            return False

    def direct_remount_node(
        self,
        node: MountedMountableNode,
        kind: str,
        next_props: Mapping[str, Any],
        *,
        parent: object | None = None,
        mount_point: MountPointSpec | None = None,
        after_swap: Callable[[MountedMountableNode], None] | None = None,
    ) -> MountedMountableNode:
        """Replace ``node``'s native object in place with deferred disposal of the old object.

        Lifecycle stays paired per native object on failure:

        - The replacement is built before the old subtree's ``on_unmount``
          handlers run, so a replacement that cannot be built leaves the old
          subtree untouched and still owned by ``node``.
        - The replacement's ``on_mount`` is held until ``after_swap`` has
          run; if ``after_swap`` raises, it fires before the error propagates,
          so a later teardown's ``on_unmount`` has a matching ``on_mount``.
        """
        with self._operation_scope(), self._collecting_handler_errors():
            self._deferred_disposals.append([])
            try:
                hold = _MountHandlerHold()
                self._mount_handler_hold = hold
                remount_props: Mapping[str, Any] = next_props
                if kind == node.spec.kind:
                    merged = dict(node.effective_props)
                    for k, v in next_props.items():
                        if v is not MISSING:
                            merged[k] = v
                    remount_props = merged
                try:
                    replacement = self.direct_create_node(
                        kind,
                        remount_props,
                        slot_id=node.key.slot_id,
                        call_site_id=node.key.call_site_id,
                        parent=parent,
                        mount_point=mount_point,
                        fire_on_mount=False,
                    )
                finally:
                    self._mount_handler_hold = None
                self._unmount_node_subtree(node)
                self._replace_node_mountable(node, replacement)
                pending = hold.pending
                try:
                    if after_swap is not None:
                        after_swap(node)
                finally:
                    if pending is not None:
                        self._call_on_mount(pending.spec, pending.effective_props, pending.mountable)
                return node
            finally:
                self._dispose_deferred(self._deferred_disposals.pop())

    def direct_release_unmounted(self, node: MountedMountableNode) -> None:
        """Release ``node`` whose ``on_mount`` never fired.

        Its own ``on_unmount`` does not run; the subtrees attached under it
        (whose ``on_mount`` handlers did fire) unmount as usual. Then the whole
        subtree is disposed.
        """
        with self._operation_scope(), self._collecting_handler_errors():
            for child in node.child_nodes:
                self._unmount_node_subtree(child)
            self._dispose_node_subtree(node)

    def direct_sync_children(
        self,
        parent_node: MountedMountableNode,
        entries: list[tuple[MountedMountableNode | PyrolyzeMountAdvertisement, tuple[SlotSelector, ...] | None]],
    ) -> None:
        """Synchronize ``parent_node``'s native child attachments via adapter-owned hooks."""
        with self._operation_scope(), self._collecting_handler_errors():
            parent = parent_node.mountable
            parent_spec = parent_node.spec
            if not entries and not parent_node.mount_states and not parent_node.child_nodes:
                return
            has_adverts = any(isinstance(item, PyrolyzeMountAdvertisement) for item, _ in entries)
            if has_adverts:
                # Reuse MountableEngine's exact mount-advertisement DAG router.
                node_by_el_id: dict[int, MountedMountableNode] = {}
                mount_inputs: list[object] = []
                for item, selectors in entries:
                    if isinstance(item, PyrolyzeMountAdvertisement) and (
                        item.expose or item.sealed or item.forwarded
                    ):
                        continue
                    if isinstance(item, PyrolyzeMountAdvertisement):
                        mount_inputs.append(_NaturalMountAdvertisementAnchor(advertisement=item))
                    else:
                        el = item.element
                        node_by_el_id[id(el)] = item
                        mount_inputs.append(_NaturalMountInput(element=el, selectors=selectors))
                routed = self._build_mount_advert_dag(parent_spec, mount_inputs)
                ordered_nodes: list[MountedMountableNode] = []
                attachments_list: list[tuple[object, Any, MountPointSpec, frozendict[str, Any]]] = []
                for routed_input in routed:
                    child_node = node_by_el_id[id(routed_input.element)]
                    mp, vals = self._resolve_child_mount(
                        parent_spec, routed_input.element, routed_input.selectors
                    )
                    frozen_vals = frozendict(vals) if vals else _EMPTY_FROZENDICT
                    ordered_nodes.append(child_node)
                    attachments_list.append((child_node.mountable, child_node.key.slot_id, mp, frozen_vals))
            else:
                ordered_nodes = []
                attachments_list = []
                for item, selectors in entries:
                    assert isinstance(item, MountedMountableNode)
                    if selectors is None:
                        mp = self._default_mount_point_for_child(parent_spec, item.spec)
                        frozen_vals = _EMPTY_FROZENDICT
                    else:
                        mp, vals = self._resolve_child_mount(parent_spec, item.element, selectors)
                        frozen_vals = frozendict(vals) if vals else _EMPTY_FROZENDICT
                    ordered_nodes.append(item)
                    attachments_list.append((item.mountable, item.key.slot_id, mp, frozen_vals))

            child_attachments = tuple(attachments_list)
            old_mount_states = parent_node.mount_states
            old_attachments = parent_node._child_attachments
            if (
                bool(old_mount_states) == bool(child_attachments)
                and _same_child_attachments(old_attachments, child_attachments)
            ):
                parent_node.child_nodes = ordered_nodes
                return
            mount_states = self._build_mount_states_from_attachments(child_attachments)
            self._apply_child_mount_states(parent, ordered_nodes, mount_states, old_mount_states)
            parent_node.child_nodes = ordered_nodes
            parent_node.mount_states = mount_states
            parent_node._child_attachments = child_attachments

    def _update_node(
        self,
        node: MountedMountableNode,
        element: UIElement,
        *,
        slot_id: Any | None,
        call_site_id: int | str | None,
    ) -> MountedMountableNode:
        spec = self._spec_for(element.kind)
        next_key = MountableNodeKey(
            slot_id=slot_id if slot_id is not None else node.key.slot_id,
            call_site_id=call_site_id if call_site_id is not None else node.key.call_site_id,
            kind=element.kind,
        )

        if spec.kind != node.spec.kind:
            def remount() -> MountedMountableNode:
                return self.mount(
                    element,
                    slot_id=next_key.slot_id,
                    call_site_id=next_key.call_site_id,
                )

            self._remount_node(node, remount)
            return node

        next_effective = dict(node.effective_props)
        changed_props: dict[str, Any] = {}
        remount_required = False
        for name, value in element.props.items():
            if value is MISSING:
                continue
            if name in _lifecycle_prop_names(spec):
                next_effective[name] = value
                continue
            if name in spec.events:
                next_effective[name] = value
                changed_props[name] = value
                continue
            prop = spec.props.get(name)
            if prop is None:
                if name not in spec.constructor_params:
                    raise ValueError(
                        f"unsupported prop {name!r} for mountable kind {spec.kind!r}"
                    )
                if next_effective.get(name, MISSING) == value:
                    continue
                next_effective[name] = value
                changed_props[name] = value
                remount_required = True
                continue
            if prop.mode is PropMode.READONLY:
                raise ValueError(f"readonly prop {name!r} may not be updated")
            if prop.mode is PropMode.CREATE_ONLY:
                continue
            if next_effective.get(name, MISSING) == value and not self._live_value_differs(
                node.mountable, spec, prop, value
            ):
                continue
            next_effective[name] = value
            changed_props[name] = value
            if prop.mode is PropMode.CREATE_ONLY_REMOUNT:
                remount_required = True

        if remount_required:
            # The old widget gets the latest ``on_unmount``, this update's included.
            for name in _lifecycle_prop_names(spec):
                if name in next_effective:
                    node.effective_props[name] = next_effective[name]
            self._remount_node(
                node,
                lambda: self._mount_node(
                    element=element,
                    spec=spec,
                    effective_props=next_effective,
                    key=next_key,
                ),
            )
            return node

        self._apply_changed_props(node.mountable, spec, changed_props)
        self._apply_changed_methods(node.mountable, spec, next_effective, changed_props)
        self._apply_mount_events(node.mountable, spec, next_effective)
        (
            child_nodes,
            mount_states,
            child_attachments,
            child_mount_direct,
        ) = self._mount_children(
            node.mountable,
            spec,
            element.children,
            parent_slot_id=next_key.slot_id,
            old_children=node.element.children,
            old_parent_slot_id=node.key.slot_id,
            old_child_nodes=node.child_nodes,
            old_mount_states=node.mount_states,
            old_child_attachments=node._child_attachments,
            old_child_mount_direct=node._child_mount_direct,
        )
        node.child_nodes = child_nodes
        node.mount_states = mount_states
        node.key = next_key
        node.element = element
        node._child_attachments = child_attachments
        node._child_mount_direct = child_mount_direct
        node.spec = spec
        node.effective_props = next_effective
        return node

    def _live_value_differs(
        self,
        mountable: object,
        spec: UiWidgetSpec,
        prop: UiPropSpec,
        value: Any,
    ) -> bool:
        if self._read_current_prop_value is None:
            return False
        if prop.getter_kind is None or prop.setter_kind is None:
            return False
        if prop.mode not in {PropMode.CREATE_UPDATE, PropMode.UPDATE_ONLY}:
            return False
        if not self._is_value_prop(mountable, spec, prop):
            return False
        live = self._read_current_prop_value(mountable, spec, prop.name)
        if live is MISSING:
            return False
        try:
            return not bool(live == value)
        except Exception:
            return True

    def _mount_node(
        self,
        *,
        element: UIElement,
        spec: UiWidgetSpec,
        effective_props: Mapping[str, Any],
        key: MountableNodeKey,
    ) -> MountedMountableNode:
        # Taken on entry, so only this node's ``on_mount`` is held, not its children's.
        hold = self._mount_handler_hold
        self._mount_handler_hold = None
        mountable = self._create_mountable(spec, effective_props)
        (
            child_nodes,
            mount_states,
            child_attachments,
            child_mount_direct,
        ) = self._mount_children(
            mountable,
            spec,
            element.children,
            parent_slot_id=key.slot_id,
        )
        node = MountedMountableNode(
            key=key,
            element=element,
            spec=spec,
            mountable=mountable,
            effective_props=dict(effective_props),
            child_nodes=child_nodes,
            mount_states=mount_states,
            _child_attachments=child_attachments,
            _child_mount_direct=child_mount_direct,
        )
        self._event_nodes[id(mountable)] = node
        # Called here, not in ``_create_mountable``: backends override that.
        # The node is complete first, so a raising handler leaves it mounted.
        if hold is not None:
            hold.pending = _PendingMountHandler(
                spec=spec, effective_props=dict(effective_props), mountable=mountable
            )
        else:
            self._call_on_mount(spec, effective_props, mountable)
        return node

    def _remount_node(
        self,
        node: MountedMountableNode,
        mount_replacement: Callable[[], MountedMountableNode],
    ) -> None:
        """Replace ``node``'s mountable: unmount the old subtree, then mount the new one.

        ``on_unmount`` runs on the old widget and its subtree before the
        replacement is built. The replacement's own ``on_mount`` runs after it
        has taken the old widget's place and placement.
        """

        self._unmount_node_subtree(node)
        hold = _MountHandlerHold()
        self._mount_handler_hold = hold
        try:
            replacement = mount_replacement()
        finally:
            self._mount_handler_hold = None
        self._replace_node_mountable(node, replacement)
        pending = hold.pending
        if pending is not None:
            self._call_on_mount(pending.spec, pending.effective_props, pending.mountable)

    def _replace_node_mountable(
        self,
        node: MountedMountableNode,
        replacement: MountedMountableNode,
    ) -> None:
        """Swap ``replacement``'s mountable and subtree into ``node``.

        The caller has already run the old subtree's ``on_unmount`` handlers.
        The old children were not reused by the replacement, so their subtrees
        are disposed. The old mountable is disposed only after the parent has
        re-applied its mount states (which still name it), or at once when
        ``node`` is a root.
        """

        old_mountable = node.mountable
        old_children = node.child_nodes
        placement = (
            None if self._capture_placement is None else self._capture_placement(old_mountable)
        )
        node.key = replacement.key
        node.element = replacement.element
        node.spec = replacement.spec
        node.mountable = replacement.mountable
        node.effective_props = replacement.effective_props
        node.child_nodes = replacement.child_nodes
        node.mount_states = replacement.mount_states
        node._child_attachments = replacement._child_attachments
        node._child_mount_direct = replacement._child_mount_direct
        self._event_nodes[id(node.mountable)] = node
        if self._restore_placement is not None:
            self._restore_placement(node.mountable, placement)
        for child in old_children:
            self._dispose_node_subtree(child)
        self._forget_mountable_events(old_mountable)
        if self._deferred_disposals:
            self._deferred_disposals[-1].append(old_mountable)
        elif self._dispose_mountable is not None:
            self._dispose_mountable(old_mountable)

    def _spec_for(self, kind: str) -> UiWidgetSpec:
        spec = self._resolved_specs.get(kind)
        if spec is not None:
            return spec
        spec = self._mountable_specs.get(kind)
        if spec is None:
            raise ValueError(f"unsupported mountable kind {kind!r}")
        self._resolved_specs[kind] = spec
        return spec

    def _initial_effective_props(self, spec: UiWidgetSpec, element: UIElement) -> dict[str, Any]:
        effective: dict[str, Any] = {}
        for name, value in element.props.items():
            if value is MISSING:
                continue
            if name in spec.events or name in _lifecycle_prop_names(spec):
                effective[name] = value
                continue
            prop = spec.props.get(name)
            if prop is None:
                if name not in spec.constructor_params:
                    raise ValueError(
                        f"unsupported prop {name!r} for mountable kind {spec.kind!r}"
                    )
                effective[name] = value
                continue
            if prop.mode is PropMode.READONLY:
                raise ValueError(f"readonly prop {name!r} may not be mounted")
            effective[name] = value
        return effective

    def _create_mountable(self, spec: UiWidgetSpec, effective_props: Mapping[str, Any]) -> object:
        mountable_type = self._mountable_type_for(spec)
        constructor_args: list[Any] = []
        constructor_kwargs: dict[str, Any] = {}
        method_backed_source_props = _method_backed_source_props(spec)
        for name in spec.constructor_params:
            if name not in effective_props:
                continue
            value = effective_props[name]
            prop = spec.props.get(name)
            constructor_name = name if prop is None else prop.constructor_name
            if constructor_name is None:
                continue
            if name in method_backed_source_props:
                continue
            if _is_positional_constructor_name(constructor_name):
                position = _constructor_position(constructor_name)
                while len(constructor_args) <= position:
                    constructor_args.append(MISSING)
                constructor_args[position] = value
                continue
            constructor_kwargs[constructor_name] = value
        mountable = mountable_type(
            *[value for value in constructor_args if value is not MISSING],
            **constructor_kwargs,
        )
        try:
            self._apply_mount_props(mountable, spec, effective_props)
            self._apply_mount_methods(mountable, spec, effective_props)
            self._apply_mount_events(mountable, spec, effective_props)
        except BaseException:
            self._forget_mountable_events(mountable)
            if self._dispose_mountable is not None:
                self._dispose_mountable(mountable)
            raise
        return mountable

    def _mountable_type_for(self, spec: UiWidgetSpec) -> type[object]:
        resolved = self._mountable_types.get(spec.mounted_type_name)
        if resolved is not None:
            return resolved
        module_name, _, attr_name = spec.mounted_type_name.rpartition(".")
        module = importlib.import_module(module_name)
        resolved = getattr(module, attr_name)
        if not isinstance(resolved, type):
            raise TypeError(f"{spec.mounted_type_name!r} is not a type")
        self._mountable_types[spec.mounted_type_name] = resolved
        return resolved

    def _apply_mount_props(
        self,
        mountable: object,
        spec: UiWidgetSpec,
        effective_props: Mapping[str, Any],
    ) -> None:
        method_backed_source_props = _method_backed_source_props(spec)
        pending: list[tuple[UiPropSpec, Any]] = []
        for name, value in effective_props.items():
            if name in method_backed_source_props:
                continue
            prop = spec.props.get(name)
            if prop is None or prop.setter_kind is None:
                continue
            if prop.mode in {PropMode.CREATE_UPDATE, PropMode.UPDATE_ONLY}:
                pending.append((prop, value))
            elif prop.mode in {PropMode.CREATE_ONLY, PropMode.CREATE_ONLY_REMOUNT} and prop.constructor_name is None:
                pending.append((prop, value))
        self._apply_props(mountable, pending)

    def _apply_mount_methods(
        self,
        mountable: object,
        spec: UiWidgetSpec,
        effective_props: Mapping[str, Any],
    ) -> None:
        for method in spec.methods.values():
            if method.mode not in {
                MethodMode.CREATE_ONLY,
                MethodMode.CREATE_ONLY_REMOUNT,
                MethodMode.CREATE_UPDATE,
            }:
                continue
            if method.source_props and not any(p in effective_props for p in method.source_props):
                continue
            resolved = self._resolve_method_args(mountable, spec, effective_props, method)
            if resolved is None:
                continue
            args, _ = resolved
            self._apply_method(mountable, method, args)

    def _apply_changed_props(
        self,
        mountable: object,
        spec: UiWidgetSpec,
        changed_props: Mapping[str, Any],
    ) -> None:
        if not changed_props:
            return
        method_backed_source_props = _method_backed_source_props(spec)
        pending: list[tuple[UiPropSpec, Any]] = []
        for name, value in changed_props.items():
            if name in method_backed_source_props:
                continue
            prop = spec.props.get(name)
            if prop is None or prop.setter_kind is None:
                continue
            if prop.mode not in {PropMode.CREATE_UPDATE, PropMode.UPDATE_ONLY}:
                continue
            pending.append((prop, value))
        self._apply_props(mountable, pending)

    def _apply_props(self, mountable: object, pending: list[tuple[UiPropSpec, Any]]) -> None:
        """Apply props; Tk config options go in one call per setter, before the rest.

        Tk validates some options against each other (``from`` and ``to``), so they
        must be configured together; value methods then see the final configuration.
        """
        tk_batches: dict[str, dict[str, Any]] = {}
        rest: list[tuple[UiPropSpec, Any]] = []
        for prop, value in pending:
            if prop.setter_kind is AccessorKind.TK_CONFIG:
                if prop.setter_name is None:
                    raise ValueError(f"missing setter_name for tk_config prop {prop.name!r}")
                tk_batches.setdefault(prop.setter_name, {})[prop.name] = value
            else:
                rest.append((prop, value))
        for setter_name, options in tk_batches.items():
            getattr(mountable, setter_name)(**options)
        for prop, value in rest:
            self._apply_prop(mountable, prop, value)

    def _apply_changed_methods(
        self,
        mountable: object,
        spec: UiWidgetSpec,
        effective_props: dict[str, Any],
        changed_props: Mapping[str, Any],
    ) -> None:
        if not changed_props:
            return
        changed_names = set(changed_props)
        for method in spec.methods.values():
            if method.mode not in {MethodMode.CREATE_UPDATE, MethodMode.UPDATE_ONLY}:
                continue
            if not changed_names.intersection(method.source_props):
                continue
            resolved = self._resolve_method_args(mountable, spec, effective_props, method)
            if resolved is None:
                continue
            args, backfilled = resolved
            if backfilled:
                effective_props.update(backfilled)
            self._apply_method(mountable, method, args)

    def current_event_callback(
        self,
        mountable: object,
        event_name: str,
    ) -> Callable[..., None] | None:
        """Return the handler bound to ``event_name`` on ``mountable`` now.

        For backends whose ``_event_dispatcher`` defers delivery: resolve the
        handler when the event is delivered, not when it was connected. Returns
        ``None`` once ``mountable`` was disposed, replaced or forgotten.
        """

        if self._event_mountables.get(id(mountable)) is not mountable:
            return None
        return self._event_callbacks.get(id(mountable), {}).get(event_name)

    def reassert_value_props(self, mountable: object) -> None:
        """Write back each value prop whose live value left the declared one.

        For a handler that changed no state, so no update follows: the widget
        is returned to the node's effective props. Value props are those that
        ``is_value_prop`` accepts; equal values are left alone. Does nothing
        for a mountable the engine no longer tracks.
        """

        node = self._event_nodes.get(id(mountable))
        if node is None or node.mountable is not mountable:
            return
        spec = node.spec
        method_backed_source_props = _method_backed_source_props(spec)
        declared_props = node.element.props
        pending: list[tuple[UiPropSpec, Any]] = []
        for name, value in node.effective_props.items():
            if declared_props.get(name, MISSING) is MISSING:
                continue
            if name in method_backed_source_props:
                continue
            prop = spec.props.get(name)
            if prop is None:
                continue
            if self._live_value_differs(mountable, spec, prop, value):
                pending.append((prop, value))
        self._apply_props(mountable, pending)

    def forget_events(self, mountable: object | None = None) -> None:
        """Drop the event bookkeeping of ``mountable``, or of every mountable.

        Backends call this when they disconnect native signals themselves, so a
        later mount of the same object connects its events again.
        """

        if mountable is not None:
            self._forget_mountable_events(mountable)
            return
        self._event_mountables.clear()
        self._event_callbacks.clear()
        self._event_widget_specs.clear()
        self._event_nodes.clear()
        self._connected_events.clear()

    def has_event_bindings(self) -> bool:
        """Return whether any mountable still has event bookkeeping."""

        return bool(self._event_mountables or self._event_callbacks or self._connected_events)

    def _apply_mount_events(
        self,
        mountable: object,
        spec: UiWidgetSpec,
        effective_props: Mapping[str, Any],
    ) -> None:
        if not spec.events:
            return
        if self._event_mountables.get(id(mountable)) is not mountable:
            self._forget_event_id(id(mountable))
            self._event_mountables[id(mountable)] = mountable
        callbacks = self._event_callbacks.setdefault(id(mountable), {})
        for event_name, event_spec in spec.events.items():
            callback = effective_props.get(event_name)
            if not callable(callback):
                # Connect lazily: a signal is connected the first time its
                # handler is callable. A handler removed later stays
                # connected; the dispatcher returns while the callback is None.
                callbacks[event_name] = None
                continue
            callbacks[event_name] = callback
            self._ensure_event_connected(mountable, event_spec)
        self._event_widget_specs[id(mountable)] = spec

    def _ensure_event_connected(
        self,
        mountable: object,
        event_spec: UiEventSpec,
    ) -> None:
        if self._connect_event_signal is None:
            return
        event_key = (id(mountable), event_spec.name)
        if event_key in self._connected_events:
            return
        self._connect_event_signal(
            mountable,
            event_spec,
            self._event_dispatcher(mountable, event_spec),
        )
        self._connected_events.add(event_key)

    def _event_dispatcher(
        self,
        mountable: object,
        event_spec: UiEventSpec,
    ) -> Callable[..., None]:
        def dispatch(*args: Any) -> None:
            if self._event_mountables.get(id(mountable)) is not mountable:
                return
            callback = self._event_callbacks.get(id(mountable), {}).get(event_spec.name)
            if callback is None:
                return
            self._invoke_event_callback(mountable, event_spec, callback, args)
            if self._after_event_dispatch is not None:
                self._after_event_dispatch(mountable)

        return dispatch

    def _invoke_event_callback(
        self,
        mountable: object,
        event_spec: UiEventSpec,
        callback: Callable[..., None],
        args: tuple[Any, ...],
    ) -> None:
        if event_spec.payload_policy.value == "none":
            callback()
            return
        if event_spec.payload_policy.value == "first_arg":
            callback(args[0] if args else None)
            return
        if event_spec.payload_policy.value == "second_arg":
            payload: Any = args[1] if len(args) > 1 else None
            if payload is None and self._read_current_prop_value is not None:
                wspec = self._event_widget_specs.get(id(mountable))
                value_prop = None if wspec is None else wspec.props.get("value")
                if value_prop is not None and value_prop.getter_kind is not None:
                    read = self._read_current_prop_value(mountable, wspec, "value")
                    if read is not MISSING:
                        payload = read
            callback(payload)
            return
        callback(*args)

    def _resolve_method_args(
        self,
        mountable: object,
        spec: UiWidgetSpec,
        effective_props: Mapping[str, Any],
        method: UiMethodSpec,
    ) -> tuple[tuple[Any, ...], dict[str, Any]] | None:
        args: list[Any] = []
        backfilled: dict[str, Any] = {}
        for source_prop in method.source_props:
            if source_prop not in effective_props:
                if method.fill_policy is FillPolicy.RETAIN_EFFECTIVE:
                    if self._read_current_prop_value is None:
                        return None
                    value = self._read_current_prop_value(mountable, spec, source_prop)
                    if value is MISSING:
                        return None
                    backfilled[source_prop] = value
                    args.append(value)
                    continue
                return None
            args.append(effective_props[source_prop])
        return (tuple(args), backfilled)

    def _apply_prop(self, mountable: object, prop: UiPropSpec, value: Any) -> None:
        if prop.setter_kind is AccessorKind.PYTHON_PROPERTY:
            setattr(mountable, prop.setter_name or prop.name, value)
            return
        if prop.setter_kind is AccessorKind.METHOD:
            if prop.setter_name is None:
                raise ValueError(f"missing setter_name for method prop {prop.name!r}")
            getattr(mountable, prop.setter_name)(value)
            return
        if prop.setter_kind is AccessorKind.QT_PROPERTY:
            setter = getattr(mountable, "setProperty", None)
            if not callable(setter):
                raise NotImplementedError(
                    f"{type(mountable).__name__} does not support qt_property updates"
                )
            setter(prop.name, value)
            return
        if prop.setter_kind is AccessorKind.TK_CONFIG:
            if prop.setter_name is None:
                raise ValueError(f"missing setter_name for tk_config prop {prop.name!r}")
            getattr(mountable, prop.setter_name)(**{prop.name: value})
            return
        if prop.setter_kind is AccessorKind.DPG_CONFIG:
            setter_name = prop.setter_name or prop.name
            getattr(mountable, "apply_dpg_config_key")(setter_name, value)
            return
        if prop.setter_kind is AccessorKind.DPG_VALUE:
            getattr(mountable, "apply_dpg_value")(value)
            return
        raise NotImplementedError(f"unsupported setter kind {prop.setter_kind!r}")

    def _apply_method(self, mountable: object, method: UiMethodSpec, args: tuple[Any, ...]) -> None:
        for method_name in (method.name, _camel_to_snake(method.name)):
            if hasattr(mountable, method_name):
                getattr(mountable, method_name)(*args)
                return
        raise AttributeError(f"{type(mountable).__name__} has no method for spec {method.name!r}")

    def _mount_children(
        self,
        parent: object,
        spec: UiWidgetSpec,
        children: tuple[EmittedNode, ...],
        *,
        parent_slot_id: Any | None,
        old_children: tuple[EmittedNode, ...] | None = None,
        old_parent_slot_id: Any | None = None,
        old_child_nodes: list[MountedMountableNode] | None = None,
        old_mount_states: Mapping[tuple[object, ...], MountState] | None = None,
        old_child_attachments: tuple[tuple[object, Any, MountPointSpec, frozendict[str, Any]], ...] | None = None,
        old_child_mount_direct: bool = False,
    ) -> tuple[
        list[MountedMountableNode],
        dict[tuple[object, ...], MountState],
        tuple[tuple[object, Any, MountPointSpec, frozendict[str, Any]], ...],
        bool,
    ]:
        if not children and not old_mount_states and not old_child_nodes:
            return [], {}, (), True
        self._deferred_disposals.append([])
        try:
            return self._mount_children_in_frame(
                parent,
                spec,
                children,
                parent_slot_id=parent_slot_id,
                old_children=old_children,
                old_parent_slot_id=old_parent_slot_id,
                old_child_nodes=old_child_nodes,
                old_mount_states=old_mount_states,
                old_child_attachments=old_child_attachments,
                old_child_mount_direct=old_child_mount_direct,
            )
        finally:
            self._dispose_deferred(self._deferred_disposals.pop())

    def _try_incremental_mount_children(
        self,
        parent: object,
        spec: UiWidgetSpec,
        children: tuple[EmittedNode, ...],
        *,
        parent_slot_id: Any | None,
        old_children: tuple[EmittedNode, ...] | None,
        old_parent_slot_id: Any | None,
        old_child_nodes: list[MountedMountableNode] | None,
        old_mount_states: Mapping[tuple[object, ...], MountState] | None,
        old_child_attachments: tuple[tuple[object, Any, MountPointSpec, frozendict[str, Any]], ...] | None,
        old_child_mount_direct: bool,
    ) -> (
        tuple[
            list[MountedMountableNode],
            dict[tuple[object, ...], MountState],
            tuple[tuple[object, Any, MountPointSpec, frozendict[str, Any]], ...],
            bool,
        ]
        | None
    ):
        if (
            not old_child_mount_direct
            or old_children is None
            or old_child_nodes is None
            or old_mount_states is None
            or old_child_attachments is None
            or old_parent_slot_id != parent_slot_id
            or not children
            or len(children) != len(old_children)
            or len(children) != len(old_child_nodes)
            or len(children) != len(old_child_attachments)
        ):
            return None

        prepared: list[tuple[UIElement, MountPointSpec, frozendict[str, Any]]] = []
        for idx, entry in enumerate(children):
            extracted = _extract_direct_child_entry(entry)
            if extracted is None:
                return None
            raw_child, selectors = extracted
            old_node = old_child_nodes[idx]
            if (
                (raw_child.slot_id is None and raw_child.call_site_id is None)
                or raw_child.slot_id != old_node.element.slot_id
                or raw_child.call_site_id != old_node.element.call_site_id
            ):
                return None
            if entry is old_children[idx]:
                _, _, mount_point, frozen_values = old_child_attachments[idx]
            else:
                mount_point, values = self._resolve_child_mount(spec, raw_child, selectors)
                frozen_values = frozendict(values) if values else _EMPTY_FROZENDICT
            child = self._with_implicit_parent_constructor_props(raw_child, parent=parent, mount_point=mount_point)
            prepared.append((child, mount_point, frozen_values))

        # Retained entries can carry edited props. Update each child in order so
        # earlier lifecycle handlers run before later controlled values are checked.
        next_child_nodes: list[MountedMountableNode] = []
        next_attachments_list: list[tuple[object, Any, MountPointSpec, frozendict[str, Any]]] | None = None
        for idx, (child, mount_point, frozen_values) in enumerate(prepared):
            updated_node = self.update(
                old_child_nodes[idx],
                child,
                slot_id=_resolved_child_slot_id(child, parent_slot_id, idx),
                call_site_id=child.call_site_id,
            )
            next_child_nodes.append(updated_node)
            old_m, old_slot, old_mp, old_vals = old_child_attachments[idx]
            if (
                old_m is not updated_node.mountable
                or old_slot != updated_node.key.slot_id
                or old_mp != mount_point
                or old_vals != frozen_values
            ):
                if next_attachments_list is None:
                    next_attachments_list = list(old_child_attachments)
                next_attachments_list[idx] = (
                    updated_node.mountable,
                    updated_node.key.slot_id,
                    mount_point,
                    frozen_values,
                )

        if next_attachments_list is None and bool(old_mount_states) == bool(old_child_attachments):
            child_attachments = old_child_attachments
            mount_states = dict(old_mount_states)
        else:
            child_attachments = (
                old_child_attachments if next_attachments_list is None else tuple(next_attachments_list)
            )
            mount_states = self._build_mount_states_from_attachments(child_attachments)
        # Backends can compare live geometry even when authored mounts are equal.
        self._apply_child_mount_states(parent, next_child_nodes, mount_states, old_mount_states)
        return next_child_nodes, mount_states, child_attachments, True

    def _mount_children_in_frame(
        self,
        parent: object,
        spec: UiWidgetSpec,
        children: tuple[EmittedNode, ...],
        *,
        parent_slot_id: Any | None,
        old_children: tuple[EmittedNode, ...] | None,
        old_parent_slot_id: Any | None,
        old_child_nodes: list[MountedMountableNode] | None,
        old_mount_states: Mapping[tuple[object, ...], MountState] | None,
        old_child_attachments: tuple[tuple[object, Any, MountPointSpec, frozendict[str, Any]], ...] | None,
        old_child_mount_direct: bool,
    ) -> tuple[
        list[MountedMountableNode],
        dict[tuple[object, ...], MountState],
        tuple[tuple[object, Any, MountPointSpec, frozendict[str, Any]], ...],
        bool,
    ]:
        incremental = self._try_incremental_mount_children(
            parent,
            spec,
            children,
            parent_slot_id=parent_slot_id,
            old_children=old_children,
            old_parent_slot_id=old_parent_slot_id,
            old_child_nodes=old_child_nodes,
            old_mount_states=old_mount_states,
            old_child_attachments=old_child_attachments,
            old_child_mount_direct=old_child_mount_direct,
        )
        if incremental is not None:
            return incremental

        natural_inputs = self._build_natural_mount_inputs(children)
        routed_inputs = self._build_mount_advert_dag(spec, natural_inputs)
        flattened_children = self._flatten_native_mount_attachments(spec, routed_inputs)
        reusable_children = _child_node_pool(old_child_nodes or [])
        matched_children: list[tuple[UIElement, Any, int | str | None, MountedMountableNode | None]] = []
        for index, attachment in enumerate(flattened_children):
            child = self._with_implicit_parent_constructor_props(
                attachment.element, parent=parent, mount_point=attachment.mount_point
            )
            child_slot_id = _resolved_child_slot_id(child, parent_slot_id, index)
            child_call_site_id = child.call_site_id
            current = _take_reusable_child(
                reusable_children, child, call_site_id=child_call_site_id
            )
            matched_children.append((child, child_slot_id, child_call_site_id, current))
        removed_children = _remaining_reusable_children(reusable_children)
        # Removed children are unmounted before any new child mounts.
        for removed_child in removed_children:
            self._unmount_node_subtree(removed_child)
        child_nodes: list[MountedMountableNode] = []
        for child, child_slot_id, child_call_site_id, current in matched_children:
            if current is None:
                child_nodes.append(
                    self.mount(
                        child,
                        slot_id=child_slot_id,
                        call_site_id=child_call_site_id,
                    )
                )
                continue
            child_nodes.append(
                self.update(
                    current,
                    child,
                    slot_id=child_slot_id,
                    call_site_id=child_call_site_id,
                )
            )
        child_attachments = tuple(
            (child_node.mountable, child_node.key.slot_id, attachment.mount_point, attachment.values)
            for child_node, attachment in zip(child_nodes, flattened_children, strict=True)
        )
        if (
            old_mount_states is not None
            and not removed_children
            and old_child_attachments is not None
            and bool(old_mount_states) == bool(child_attachments)
            and _same_child_attachments(old_child_attachments, child_attachments)
        ):
            mount_states = dict(old_mount_states)
        else:
            mount_states = self._build_mount_states(child_nodes, flattened_children)
        self._apply_child_mount_states(parent, child_nodes, mount_states, old_mount_states)
        for removed_child in removed_children:
            self._dispose_node_subtree(removed_child)
        child_mount_direct = (
            len(children) == len(child_nodes) == len(child_attachments)
            and all(_extract_direct_child_entry(entry) is not None for entry in children)
        )
        return child_nodes, mount_states, child_attachments, child_mount_direct

    def _apply_child_mount_states(
        self,
        parent: object,
        child_nodes: list[MountedMountableNode],
        mount_states: Mapping[tuple[object, ...], MountState],
        old_mount_states: Mapping[tuple[object, ...], MountState] | None,
    ) -> None:
        apply_mount_states(parent, old_states=old_mount_states, new_states=mount_states)

    def _validate_planned_host(
        self, spec: UiWidgetSpec, states: Mapping[tuple[object, ...], MountState]
    ) -> None:
        """Check backend-wide attachment constraints using candidate data only."""

    def _has_shared_attachment_constraints(self, kind: str) -> bool:
        """Whether one boundary can change the validity of a sibling attachment."""
        spec = self._spec_for(kind)
        return (
            self._has_cross_role_attachment_constraints()
            or any(
                point.min_children or point.max_children is not None
                for point in spec.mount_points.values()
            )
        )

    def _has_cross_role_attachment_constraints(self) -> bool:
        return type(self)._validate_planned_host is not MountableEngine._validate_planned_host

    def _build_natural_mount_inputs(
        self,
        children: tuple[EmittedNode, ...],
        *,
        selectors: tuple[SlotSelector, ...] | None = None,
    ) -> list[object]:
        inputs: list[object] = []
        for child in children:
            if isinstance(child, PyrolyzeMountAdvertisement):
                if not (child.expose or child.sealed or child.forwarded):
                    inputs.append(_NaturalMountAdvertisementAnchor(advertisement=child))
                continue
            if isinstance(child, MountDirective):
                directive_selectors = child.selectors
                if any(
                    isinstance(selector, MountSelector) and selector.kind == "no_emit"
                    for selector in directive_selectors
                ):
                    if child.children:
                        raise RuntimeError("mount(no_emit) does not allow emitted children")
                    continue
                inputs.extend(
                    self._build_natural_mount_inputs(
                        child.children,
                        selectors=directive_selectors,
                    )
                )
                continue
            inputs.append(_NaturalMountInput(element=child, selectors=selectors))
        return inputs

    def _build_mount_advert_dag(
        self,
        _parent_spec: UiWidgetSpec,
        mount_inputs: list[object],
    ) -> list[_NaturalMountInput]:
        providers: list[_AdvertProvider] = []
        for index, mount_input in enumerate(mount_inputs):
            if isinstance(mount_input, _NaturalMountAdvertisementAnchor):
                self._validate_advert_provider(
                    mount_input.advertisement,
                    providers,
                )
                providers.append(
                    _AdvertProvider(
                        anchor_index=index,
                        advertisement=mount_input.advertisement,
                    )
                )

        if not providers:
            return [
                mount_input
                for mount_input in mount_inputs
                if isinstance(mount_input, _NaturalMountInput)
            ]

        routed_buckets: dict[int, list[_NaturalMountInput]] = {
            provider.anchor_index: [] for provider in providers
        }
        resolved_entries: list[_NaturalMountInput | _NaturalMountAdvertisementAnchor | None] = []
        for mount_input in mount_inputs:
            if isinstance(mount_input, _NaturalMountAdvertisementAnchor):
                resolved_entries.append(mount_input)
                continue
            routing = self._route_mount_input_selectors(mount_input.selectors, providers)
            if routing.provider_anchor_index is not None:
                routed_buckets[routing.provider_anchor_index].append(
                    _NaturalMountInput(
                        element=mount_input.element,
                        selectors=routing.selectors,
                    )
                )
                resolved_entries.append(None)
                continue
            resolved_entries.append(
                _NaturalMountInput(
                    element=mount_input.element,
                    selectors=routing.selectors,
                )
            )

        routed_inputs: list[_NaturalMountInput] = []
        for index, entry in enumerate(resolved_entries):
            if entry is None:
                continue
            if isinstance(entry, _NaturalMountAdvertisementAnchor):
                routed_inputs.extend(routed_buckets.get(index, ()))
                continue
            routed_inputs.append(entry)
        return routed_inputs

    def _validate_advert_provider(
        self,
        advertisement: PyrolyzeMountAdvertisement,
        providers: list[_AdvertProvider],
    ) -> None:
        if any(
            self._advertisement_keys_equal(provider.advertisement.key, advertisement.key)
            for provider in providers
        ):
            raise ValueError(f"duplicate mount advertisement key {advertisement.key!r}")
        if advertisement.default and any(provider.advertisement.default for provider in providers):
            raise ValueError("duplicate default mount advertisement")

    def _route_mount_input_selectors(
        self,
        selectors: tuple[SlotSelector, ...] | None,
        providers: list[_AdvertProvider],
    ) -> _SelectorRoutingResult:
        if selectors is None:
            return _SelectorRoutingResult(provider_anchor_index=None, selectors=None)

        native_fallback: list[SlotSelector] = []
        saw_advert_selector = False
        for selector in selectors:
            if isinstance(selector, MountKeySelector):
                saw_advert_selector = True
                provider = self._provider_for_selector(selector, providers)
                if provider is not None:
                    return _SelectorRoutingResult(
                        provider_anchor_index=provider.anchor_index,
                        selectors=provider.advertisement.selectors,
                    )
                continue
            if isinstance(selector, MountSelector) and selector.kind == "default":
                provider = self._default_provider(providers)
                if provider is not None:
                    return _SelectorRoutingResult(
                        provider_anchor_index=provider.anchor_index,
                        selectors=provider.advertisement.selectors,
                    )
            native_fallback.append(selector)

        if native_fallback:
            return _SelectorRoutingResult(
                provider_anchor_index=None,
                selectors=tuple(native_fallback),
            )
        if saw_advert_selector:
            raise ValueError(f"no advertised mount matched selectors {selectors!r}")
        return _SelectorRoutingResult(provider_anchor_index=None, selectors=selectors)

    def _provider_for_selector(
        self,
        selector: MountKeySelector,
        providers: list[_AdvertProvider],
    ) -> _AdvertProvider | None:
        for provider in providers:
            if self._advertisement_matches_selector(provider.advertisement, selector):
                return provider
        return None

    def _default_provider(self, providers: list[_AdvertProvider]) -> _AdvertProvider | None:
        for provider in providers:
            if provider.advertisement.default:
                return provider
        return None

    def _advertisement_matches_selector(
        self,
        advertisement: PyrolyzeMountAdvertisement,
        selector: MountKeySelector,
    ) -> bool:
        key = advertisement.key
        if isinstance(key, MountKeySelector):
            return key.key == selector.key
        return key == selector.key

    def _advertisement_keys_equal(self, left: object, right: object) -> bool:
        if isinstance(left, MountKeySelector) and isinstance(right, MountKeySelector):
            return left.key == right.key
        if isinstance(left, MountKeySelector):
            return left.key == right
        if isinstance(right, MountKeySelector):
            return left == right.key
        return left == right

    def _flatten_native_mount_attachments(
        self,
        parent_spec: UiWidgetSpec,
        mount_inputs: list[_NaturalMountInput],
    ) -> list[_FlattenedMountAttachment]:
        attachments: list[_FlattenedMountAttachment] = []
        for mount_input in mount_inputs:
            mount_point, values = self._resolve_child_mount(
                parent_spec,
                mount_input.element,
                mount_input.selectors,
            )
            attachments.append(
                _FlattenedMountAttachment(
                    element=mount_input.element,
                    mount_point=mount_point,
                    values=frozendict(values) if values else _EMPTY_FROZENDICT,
                )
            )
        return attachments

    def _resolve_child_mount(
        self,
        parent_spec: UiWidgetSpec,
        child: UIElement,
        selectors: tuple[SlotSelector, ...] | None,
    ) -> tuple[MountPointSpec, dict[str, Any]]:
        child_spec = self._spec_for(child.kind)
        if selectors is None:
            mount_point = self._default_mount_point_for_child(parent_spec, child_spec)
            return mount_point, {}
        child_type = self._mountable_type_for(child_spec)
        for selector in selectors:
            resolved = self._resolve_selector_mount_point(
                parent_spec,
                child_type,
                selector,
            )
            if resolved is not None:
                return resolved
        raise ValueError(
            self._format_selector_attach_error(
                parent_spec,
                child_spec,
                selectors,
            )
        )

    def _resolve_selector_mount_point(
        self,
        parent_spec: UiWidgetSpec,
        child_type: type[object],
        selector: SlotSelector,
    ) -> tuple[MountPointSpec, dict[str, Any]] | None:
        if not isinstance(selector, MountSelector):
            raise TypeError("mount selectors must currently be MountSelector values")
        if selector.kind == "no_emit":
            raise RuntimeError("mount(no_emit) does not allow emitted children")
        if selector.kind == "default":
            mount_point = self._try_default_mount_point_for_child(parent_spec, child_type)
            if mount_point is None:
                return None
            return mount_point, {}
        if selector.kind != "named" or selector.name is None:
            return None
        mount_point = parent_spec.mount_points.get(selector.name)
        if mount_point is None:
            return None
        if not self._mount_point_accepts_child(mount_point, child_type):
            return None
        values = dict(selector.values)
        if not self._selector_values_satisfy_mount_point(mount_point, values):
            return None
        return mount_point, values

    def _selector_values_satisfy_mount_point(
        self,
        mount_point: MountPointSpec,
        values: Mapping[str, Any],
    ) -> bool:
        param_names = {param.name for param in mount_point.params}
        if any(name not in param_names for name in values):
            return False
        for param in mount_point.params:
            if param.name in values:
                continue
            if param.default_repr is None:
                return False
        return True

    def _unmount_node_subtree(self, node: MountedMountableNode) -> None:
        """Call ``on_unmount`` on ``node``, then on its subtree, before any disposal.

        Each node's handler runs before its children's, so it still sees the
        subtree whole.
        """

        self._call_on_unmount(node.spec, node.effective_props, node.mountable)
        for child in node.child_nodes:
            self._unmount_node_subtree(child)

    def _dispose_node_subtree(self, node: MountedMountableNode) -> None:
        """Dispose ``node``'s subtree; its ``on_unmount`` handlers have already run."""

        mountable = node.mountable
        for child in node.child_nodes:
            self._dispose_node_subtree(child)
        self._forget_mountable_events(mountable)
        if self._deferred_disposals:
            self._deferred_disposals[-1].append(mountable)
        elif self._dispose_mountable is not None:
            self._dispose_mountable(mountable)

    @contextmanager
    def _collecting_handler_errors(self) -> Iterator[None]:
        """Collect lifecycle handler errors until the outermost operation ends.

        The outermost ``mount`` / ``update`` raises them after its tree change
        is complete: the error itself when one handler failed, otherwise an
        ``ExceptionGroup`` in call order.
        """

        if self._handler_errors is not None:
            yield
            return
        errors: list[Exception] = []
        self._handler_errors = errors
        try:
            yield
        finally:
            self._handler_errors = None
        if len(errors) == 1:
            raise errors[0]
        if errors:
            raise ExceptionGroup("mountable lifecycle handlers failed", errors)

    def _call_lifecycle_handler(self, handler: object, mountable: object) -> None:
        if not callable(handler):
            return
        if self._handler_errors is None:
            handler(mountable)
            return
        try:
            handler(mountable)
        except Exception as exc:
            self._handler_errors.append(exc)

    def _call_on_mount(
        self,
        spec: UiWidgetSpec,
        effective_props: Mapping[str, Any],
        mountable: object,
    ) -> None:
        if spec.lifecycle is not None:
            self._call_lifecycle_handler(effective_props.get(spec.lifecycle.mount_prop), mountable)

    def _call_on_unmount(
        self,
        spec: UiWidgetSpec,
        effective_props: Mapping[str, Any],
        mountable: object,
    ) -> None:
        if spec.lifecycle is None:
            return
        handler = effective_props.get(spec.lifecycle.unmount_prop)
        if callable(handler):
            # The render that removed this widget has already committed and may
            # have retired a slot-wrapped handler; call the callback it held.
            handler = final_handler_callback(handler)
        self._call_lifecycle_handler(handler, mountable)

    def _forget_mountable_events(self, mountable: object) -> None:
        """Drop the event bookkeeping of ``mountable``."""

        key = id(mountable)
        if self._event_mountables.get(key, mountable) is not mountable:
            return  # the id now names a live object that registered after it
        self._forget_event_id(key)

    def _forget_event_id(self, key: int) -> None:
        self._event_mountables.pop(key, None)
        self._event_nodes.pop(key, None)
        callbacks = self._event_callbacks.pop(key, None) or {}
        spec = self._event_widget_specs.pop(key, None)
        for event_name in (*callbacks, *(() if spec is None else spec.events)):
            self._connected_events.discard((key, event_name))

    def _dispose_deferred(self, mountables: list[object]) -> None:
        if self._dispose_mountable is None:
            return
        for mountable in mountables:
            self._dispose_mountable(mountable)

    def _build_mount_states(
        self,
        child_nodes: list[MountedMountableNode],
        attachments: list[_FlattenedMountAttachment],
    ) -> dict[tuple[object, ...], MountState]:
        return self._build_mount_states_from_attachments(
            tuple(
                (child.mountable, child.key.slot_id, attachment.mount_point, attachment.values)
                for child, attachment in zip(child_nodes, attachments, strict=True)
            )
        )

    def _build_mount_states_from_attachments(
        self,
        attachments: tuple[tuple[object, Any, MountPointSpec, frozendict[str, Any]], ...],
    ) -> dict[tuple[object, ...], MountState]:
        grouped: dict[tuple[object, ...], dict[str, Any]] = {}
        for index, (mountable, slot_id, mount_point, frozen_values) in enumerate(attachments):
            values = dict(frozen_values)
            instance_key = self._mount_instance_key(mount_point, values)
            bucket = grouped.setdefault(
                instance_key,
                {
                    "mount_point": mount_point,
                    "values": values,
                    "objects": [],
                },
            )
            # Instances group children by keyed params only; each child keeps
            # its own non-keyed values (``pack`` options). The state's
            # ``values`` stay those of its first child.
            bucket["objects"].append(
                MountedRef(
                    node_id=slot_id if slot_id is not None else index,
                    value=mountable,
                    mount_values=frozen_values,
                )
            )

        return {
            instance_key: MountState(
                mount_point=bucket["mount_point"],
                instance_key=instance_key,
                values=frozendict(bucket["values"]),
                objects=tuple(bucket["objects"]),
            )
            for instance_key, bucket in grouped.items()
        }

    def _with_implicit_parent_constructor_props(
        self,
        element: UIElement,
        *,
        parent: object,
        mount_point: MountPointSpec,
    ) -> UIElement:
        spec = self._spec_for(element.kind)
        if "master" in element.props:
            return element
        if "master" not in spec.constructor_params:
            return element
        geometry_method_names = {
            mount_point.apply_method_name,
            mount_point.sync_method_name,
            mount_point.place_method_name,
            mount_point.append_method_name,
        }
        if not geometry_method_names & _TK_CHILD_GEOMETRY_METHOD_NAMES:
            return element
        next_props = dict(element.props)
        next_props["master"] = parent
        return replace(element, props=next_props)

    def _default_mount_point_for_child(
        self,
        parent_spec: UiWidgetSpec,
        child_spec: UiWidgetSpec,
    ) -> MountPointSpec:
        cache_key = (parent_spec.kind, child_spec.kind)
        cached = self._default_mount_point_cache.get(cache_key)
        if cached is not None:
            return cached
        child_type = self._mountable_type_for(child_spec)
        mount_point = self._try_default_mount_point_for_child(parent_spec, child_type)
        if mount_point is not None:
            self._default_mount_point_cache[cache_key] = mount_point
            return mount_point
        default_mount_points = [
            mount_point
            for mount_name in parent_spec.default_attach_mount_point_names
            if (mount_point := parent_spec.mount_points.get(mount_name)) is not None
        ]
        compatible_explicit_mount_points = [
            mount_point
            for mount_point in parent_spec.mount_points.values()
            if mount_point.name not in parent_spec.default_attach_mount_point_names
            and self._mount_point_accepts_child(mount_point, child_type)
        ]
        raise ValueError(
            self._format_unspecified_attach_error(
                parent_spec,
                child_spec,
                default_mount_points=default_mount_points,
                compatible_explicit_mount_points=compatible_explicit_mount_points,
            )
        )

    def _try_default_mount_point_for_child(
        self,
        parent_spec: UiWidgetSpec,
        child_type: type[object],
    ) -> MountPointSpec | None:
        for mount_name in parent_spec.default_attach_mount_point_names:
            mount_point = parent_spec.mount_points.get(mount_name)
            if mount_point is None:
                continue
            if not self._mount_point_accepts_child(mount_point, child_type):
                continue
            return mount_point
        return None

    def _mount_instance_key(
        self,
        mount_point: MountPointSpec,
        values: dict[str, Any],
    ) -> tuple[object, ...]:
        resolved_values = dict(values)
        for param in mount_point.params:
            if not param.keyed or param.name in resolved_values:
                continue
            if param.default_repr is None:
                raise ValueError(
                    f"mount point {mount_point.name!r} requires keyed parameter {param.name!r}"
                )
            resolved_values[param.name] = self._mount_param_default_value(param.default_repr)
        return mount_point.instance_key(resolved_values)

    def _mount_param_default_value(self, default_repr: str) -> Any:
        """The value of an omitted keyed parameter, or ``OMITTED_MOUNT_ARGUMENT``.

        A placeholder (``...``) or unevaluable default is never passed to the
        toolkit; the argument is left out so the toolkit's own default applies.
        """

        try:
            value = ast.literal_eval(default_repr)
        except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
            return OMITTED_MOUNT_ARGUMENT
        if value is Ellipsis:
            return OMITTED_MOUNT_ARGUMENT
        return value

    def _mount_point_accepts_child(
        self,
        mount_point: MountPointSpec,
        child_type: type[object],
    ) -> bool:
        accepted_type = self._resolve_type_ref(mount_point.accepted_produced_type)
        return accepted_type is not None and issubclass(child_type, accepted_type)

    def _format_unspecified_attach_error(
        self,
        parent_spec: UiWidgetSpec,
        child_spec: UiWidgetSpec,
        *,
        default_mount_points: list[MountPointSpec],
        compatible_explicit_mount_points: list[MountPointSpec],
    ) -> str:
        prefix = (
            f"Cannot attach child kind {child_spec.kind!r} to parent {parent_spec.kind!r} "
            "without an explicit mount."
        )
        if default_mount_points:
            default_summary = ", ".join(
                self._format_mount_point_summary(mount_point) for mount_point in default_mount_points
            )
            if compatible_explicit_mount_points:
                explicit_summary = ", ".join(
                    self._format_mount_point_summary(mount_point)
                    for mount_point in compatible_explicit_mount_points
                )
                return (
                    f"{prefix} Default attach mount points are: {default_summary}. "
                    f"This child is supported, but explicit mount is required. "
                    f"Compatible explicit mount points: {explicit_summary}."
                )
            return (
                f"{prefix} Default attach mount points are: {default_summary}. "
                "No compatible explicit mount points were found."
            )
        if compatible_explicit_mount_points:
            explicit_summary = ", ".join(
                self._format_mount_point_summary(mount_point)
                for mount_point in compatible_explicit_mount_points
            )
            return (
                f"{prefix} {parent_spec.kind!r} has no default attach mount point. "
                f"This child is supported, but explicit mount is required. "
                f"Compatible explicit mount points: {explicit_summary}."
            )
        available_mount_points = ", ".join(
            self._format_mount_point_summary(mount_point)
            for mount_point in parent_spec.mount_points.values()
        ) or "none"
        return (
            f"{prefix} {parent_spec.kind!r} has no compatible default attach mount point, "
            f"and no explicit mount point accepts {child_spec.kind!r}. "
            f"Available mount points: {available_mount_points}."
        )

    def _format_selector_attach_error(
        self,
        parent_spec: UiWidgetSpec,
        child_spec: UiWidgetSpec,
        selectors: tuple[SlotSelector, ...],
    ) -> str:
        selector_summary = ", ".join(self._format_selector(selector) for selector in selectors)
        compatible_mount_points = [
            mount_point
            for mount_point in parent_spec.mount_points.values()
            if self._mount_point_accepts_child(
                mount_point,
                self._mountable_type_for(child_spec),
            )
        ]
        if compatible_mount_points:
            available = ", ".join(
                self._format_mount_point_summary(mount_point)
                for mount_point in compatible_mount_points
            )
            return (
                f"Cannot attach child kind {child_spec.kind!r} to parent {parent_spec.kind!r} "
                f"using selectors [{selector_summary}]. Compatible mount points are: {available}."
            )
        return (
            f"Cannot attach child kind {child_spec.kind!r} to parent {parent_spec.kind!r} "
            f"using selectors [{selector_summary}]; no compatible mount points were found."
        )

    def _format_selector(self, selector: SlotSelector) -> str:
        if not isinstance(selector, MountSelector):
            return type(selector).__name__
        if selector.kind == "named":
            if selector.values:
                args = ", ".join(f"{name}={value!r}" for name, value in selector.values.items())
                return f"{selector.name}({args})"
            return selector.name or "named"
        return selector.kind

    def _format_mount_point_summary(self, mount_point: MountPointSpec) -> str:
        details = [f"accepts {mount_point.accepted_produced_type.expr}"]
        keyed_params = [param.name for param in mount_point.params if param.keyed]
        required_params = [
            param.name for param in mount_point.params if not param.keyed and param.default_repr is None
        ]
        if keyed_params:
            details.append(f"keyed params: {', '.join(keyed_params)}")
        if required_params:
            details.append(f"required params: {', '.join(required_params)}")
        return f"{mount_point.name} ({'; '.join(details)})"

    def _resolve_type_ref(self, type_ref: TypeRef) -> type[object] | None:
        expr = type_ref.expr.strip()
        if not expr or "|" in expr:
            return None
        spec = self._mountable_specs.get(expr)
        if spec is not None:
            return self._mountable_type_for(spec)
        resolved = self._mountable_types.get(expr)
        if resolved is not None:
            return resolved
        module_name, _, attr_name = expr.rpartition(".")
        if not module_name or not attr_name:
            return None
        module = importlib.import_module(module_name)
        resolved = getattr(module, attr_name)
        if not isinstance(resolved, type):
            return None
        self._mountable_types[expr] = resolved
        return resolved


def _extract_direct_child_entry(
    entry: EmittedNode,
) -> tuple[UIElement, tuple[SlotSelector, ...] | None] | None:
    if isinstance(entry, UIElement):
        return entry, None
    if isinstance(entry, MountDirective) and len(entry.children) == 1:
        child = entry.children[0]
        if not isinstance(child, UIElement):
            return None
        for selector in entry.selectors:
            if isinstance(selector, MountKeySelector):
                return None
            if isinstance(selector, MountSelector) and selector.kind == "no_emit":
                return None
        return child, entry.selectors
    return None


def _default_is_value_prop(_mountable: object, _spec: UiWidgetSpec, prop: UiPropSpec) -> bool:
    return prop.getter_kind in {AccessorKind.METHOD, AccessorKind.PYTHON_PROPERTY}


def _lifecycle_prop_names(spec: UiWidgetSpec) -> tuple[str, ...]:
    lifecycle = spec.lifecycle
    if lifecycle is None:
        return ()
    return (lifecycle.mount_prop, lifecycle.unmount_prop)


def _method_backed_source_props(spec: UiWidgetSpec) -> set[str]:
    names: set[str] = set()
    for method in spec.methods.values():
        if not method.constructor_equivalent:
            continue
        names.update(method.source_props)
    return names


def _camel_to_snake(name: str) -> str:
    chars: list[str] = []
    for index, char in enumerate(name):
        if char.isupper() and index > 0:
            chars.append("_")
        chars.append(char.lower())
    return "".join(chars)


def _child_slot_id(parent_slot_id: Any | None, index: int) -> Any:
    if parent_slot_id is None:
        return (index,)
    if isinstance(parent_slot_id, tuple):
        return (*parent_slot_id, index)
    return (parent_slot_id, index)


def _resolved_child_slot_id(child: UIElement, parent_slot_id: Any | None, index: int) -> Any:
    if child.slot_id is not None:
        return child.slot_id
    return _child_slot_id(parent_slot_id, index)


@dataclass(slots=True)
class _ReusableChildPool:
    explicit: dict[tuple[Any | None, int | str | None], list[MountedMountableNode]]
    implicit: list[MountedMountableNode]


def _child_node_pool(child_nodes: list[MountedMountableNode]) -> _ReusableChildPool:
    explicit: dict[tuple[Any | None, int | str | None], list[MountedMountableNode]] = {}
    implicit: list[MountedMountableNode] = []
    for child_node in child_nodes:
        element_slot_id = child_node.element.slot_id
        element_call_site_id = child_node.element.call_site_id
        if element_slot_id is None and element_call_site_id is None:
            implicit.append(child_node)
            continue
        key = (element_slot_id, element_call_site_id)
        explicit.setdefault(key, []).append(child_node)
    return _ReusableChildPool(explicit=explicit, implicit=implicit)


def _same_child_attachments(
    previous: tuple[tuple[object, Any, MountPointSpec, frozendict[str, Any]], ...],
    current: tuple[tuple[object, Any, MountPointSpec, frozendict[str, Any]], ...],
) -> bool:
    if len(previous) != len(current):
        return False
    for (old_m, old_slot, old_mp, old_vals), (new_m, new_slot, new_mp, new_vals) in zip(
        previous, current, strict=True
    ):
        if (
            old_m is not new_m
            or old_slot != new_slot
            or old_mp != new_mp
            or old_vals != new_vals
        ):
            return False
    return True


def _take_reusable_child(
    pool: _ReusableChildPool,
    child: UIElement,
    *,
    call_site_id: int | str | None,
) -> MountedMountableNode | None:
    if child.slot_id is not None or call_site_id is not None:
        bucket = pool.explicit.get((child.slot_id, call_site_id))
        if bucket:
            return bucket.pop(0)
        bucket = pool.explicit.get((child.slot_id, None))
        if bucket:
            return bucket.pop(0)
    for index, existing in enumerate(pool.implicit):
        if existing.element == child:
            return pool.implicit.pop(index)
    if pool.implicit:
        return pool.implicit.pop(0)
    return None


def _remaining_reusable_children(
    pool: _ReusableChildPool,
) -> list[MountedMountableNode]:
    remaining = list(pool.implicit)
    for bucket in pool.explicit.values():
        remaining.extend(bucket)
    return remaining


def _is_positional_constructor_name(name: str) -> bool:
    return name.startswith("arg__")


def _constructor_position(name: str) -> int:
    return int(name.removeprefix("arg__")) - 1


__all__ = ["MountableEngine", "MountedMountableNode", "MountableNodeKey"]
