from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from pyrolyze.api import MountDirective, UIElement
from pyrolyze.runtime._equality import values_equal
from pyrolyze.runtime.authored_mounts import (
    AUTHORED_MOUNT_ENGINE,
    AuthoredMountError,
    PlacementPlan,
    PlacementSite,
    has_exposed_mounts,
    place_authored_children,
    requested_mounts,
    route_error,
)
from pyrolyze.runtime.slot_identity import ModuleId

from .component_call_slot_context import ComponentCallSlotContextStateMgr
from .completion_lookup import _require_completion
from .context_base import PASS_TX_KEY, ContextBaseStateMgr
from .lifecycle_adapter import local_store, managed, managed_context
from .rerunnable_slot_context import RerunnableSlotContextStateMgr


@dataclass(frozen=True, slots=True)
class ContainerScopeKey:
    """Key-path segment that scopes a container helper's own slots.

    A `@pyrolyze` container helper runs on its container slot. Without this
    segment the helper's slot ids would be identical at every call site of the
    helper in the enclosing render context (RT-11). The authored `with` body
    also runs on the container slot but its slot ids are already distinct per
    call site, so it keeps the container slot's plain key path.
    """

    module_id: ModuleId
    slot_index: int


@managed_context
class ContainerSlotContextStateMgr(RerunnableSlotContextStateMgr):
    _expects_native_root: bool = local_store(default=False)
    _committed_native_root: bool = managed(
        default=False, init=False, tx_key=PASS_TX_KEY
    )
    _authored_invocation: bool = managed(default=False, init=False, tx_key=PASS_TX_KEY)
    _authored_component_name: str = managed(default="", init=False, tx_key=PASS_TX_KEY)
    _used_authored_mount_plan: bool = managed(default=False, init=False, tx_key=PASS_TX_KEY)
    # Depth of the helper's own pass scopes (every lowered `@pyrolyze` body
    # opens one); the authored `with` body runs outside them.
    _helper_scope_depth: int = local_store(default=0)

    @contextmanager
    def pass_scope(self) -> Iterator[Any]:
        with ContextBaseStateMgr.pass_scope(self) as scope:
            self._helper_scope_depth += 1
            try:
                yield scope
            finally:
                self._helper_scope_depth -= 1

    def runtime_key_path(self) -> tuple[Any, ...]:
        slot_id = self.current_slot_id()
        if self._helper_scope_depth == 0:
            return slot_id.key_path
        return slot_id.key_path + (self._helper_scope_key(),)

    def _helper_scope_key(self) -> ContainerScopeKey:
        slot_id = self.current_slot_id()
        return ContainerScopeKey(module_id=slot_id.module_id, slot_index=slot_id.slot_index)

    def _is_helper_child(self, child_slot_id: Any) -> bool:
        """Whether ``child_slot_id`` was created inside the helper's pass scope."""
        depth = len(self.current_slot_id().key_path)
        key_path = child_slot_id.key_path
        return len(key_path) > depth and key_path[depth] == self._helper_scope_key()

    def _helper_children(self) -> list[Any]:
        return [
            child
            for child_slot_id, child in self.children_state.items()
            if self._is_helper_child(child_slot_id)
        ]

    def helper_roots(self, *, ignore_empty_mounts: bool = False) -> tuple[UIElement, ...]:
        """Eligible native roots emitted by the helper body.

        The root is emitted by the helper itself or comes from one nested
        component call (or container), recursively. A root that only comes out
        of a structural slot (a keyed loop, ``mount(...)``, an app context
        override) is not a container root, as in Direct Mode.
        """
        helper_children = self._helper_children()
        if self._authored_invocation:
            elements = self._ordered_emissions(
                (entry for entry in self.own_ui_entries_state if entry.helper_output),
                self._is_helper_child,
            )
        else:
            elements = self.own_ui_state + self.child_ui(helper_children)
        if ignore_empty_mounts:
            elements = tuple(node for node in elements if not _is_empty_mount_directive(node))
        if not elements or not all(isinstance(node, UIElement) for node in elements) or not all(
            _yields_root_directly(child) for child in helper_children
        ):
            raise RuntimeError("native container helpers must emit exactly one root UIElement")
        return elements

    def helper_root(self) -> UIElement:
        roots = self.helper_roots()
        if len(roots) != 1:
            if self._authored_invocation and not self.has_app_context(AUTHORED_MOUNT_ENGINE):
                raise RuntimeError(f"{self._authored_component_name} requires a host with authored mount planning")
            raise RuntimeError("native container helpers must emit exactly one root UIElement")
        return roots[0]

    def _accepted_native_root(self) -> UIElement | None:
        accepted = self.current.ui_state
        return accepted[0] if len(accepted) == 1 and isinstance(accepted[0], UIElement) else None

    def build_committed_ui(self) -> tuple[Any, ...]:
        if not (self._expects_native_root or self._committed_native_root):
            return ContextBaseStateMgr.build_committed_ui(self)
        plan = self._authored_invocation and self.has_app_context(AUTHORED_MOUNT_ENGINE)
        if plan and _require_completion(self).defer_authored_projection(self):
            return self.current.ui_state
        roots = self.helper_roots(ignore_empty_mounts=True) if plan else (self.helper_root(),)
        if self._authored_invocation and not plan and any(
            not entry.helper_output for entry in self.own_ui_entries_state
        ):
            raise RuntimeError("native container helpers must emit exactly one root UIElement")
        if self._authored_invocation:
            body_elements = self._ordered_emissions(
                (entry for entry in self.own_ui_entries_state if not entry.helper_output),
                lambda slot_id: not self._is_helper_child(slot_id),
            )
        else:
            self._used_authored_mount_plan = False
            body_elements = self.child_ui(
                child
                for child_slot_id, child in self.children_state.items()
                if not self._is_helper_child(child_slot_id)
            )
        if plan:
            engine = self.get_app_context(AUTHORED_MOUNT_ENGINE)
            completion = _require_completion(self)
            requests = requested_mounts(body_elements)
            host = enclosing_native_host(self)
            accepted_host = host._accepted_native_root() if host is not None else None
            placement = None
            if host is not None and accepted_host is not None:
                accepted = self.current.ui_state
                if all(isinstance(node, UIElement) for node in accepted):
                    placement = PlacementPlan(
                        accepted_host, tuple(accepted), roots,
                        read_host=host._accepted_native_root,
                    )

            def note_plan() -> None:
                self._used_authored_mount_plan = True
                completion.note_authored_mount_plan(
                    self._authored_component_name, requests, host,
                )

            try:
                return place_authored_children(
                    engine,
                    roots,
                    body_elements,
                    on_plan=note_plan,
                    accepted_plan=self.current._used_authored_mount_plan,
                )
            except AuthoredMountError:
                raise
            except ValueError as error:
                roles = None
                if placement is not None and host is not None:
                    site = _placement_site(self, host)
                    roles = placement.rejected_roles(engine, site=site)
                problem = route_error(self._authored_component_name, requests, error, native_roles=roles)
                problem.invocation = _invocation_path(self)
                raise problem from error
        if self._authored_invocation and has_exposed_mounts((*roots, *body_elements)):
            raise ValueError(
                f"{self._authored_component_name} requires a host with authored mount planning"
            )
        (root,) = roots
        if not body_elements:
            return roots
        # The with-body follows any children the helper placed inside the root.
        return (
            UIElement(
                kind=root.kind,
                props=root.props,
                children=tuple(root.children) + body_elements,
                call_site_id=root.call_site_id,
                slot_id=root.slot_id,
            ),
        )


def _invocation_path(state: Any) -> tuple[Any, ...]:
    # Slot ids include keys, but a helper can be called by multiple owners.
    path = []
    while state is not None:
        if getattr(state, "_parent_state_mgr", None) is None:
            state = getattr(state, "_owner_slot_state_mgr", None)
        else:
            path.append(state.current_slot_id())
            state = state._parent_state_mgr
    return tuple(reversed(path))


def _placement_site(state: Any, host: ContainerSlotContextStateMgr) -> PlacementSite:
    from .app_context_override_slot_context import AppContextOverrideSlotContextStateMgr
    from .directive_slot_context import DirectiveSlotContextStateMgr

    def roots(nodes: tuple[Any, ...]) -> Iterator[UIElement]:
        for node in nodes:
            if isinstance(node, UIElement):
                yield node
            elif isinstance(node, MountDirective):
                yield from roots(node.children)

    displaced = []
    adjacent = []
    before = None
    selectors = None

    def collect_adjacent(parent: ContextBaseStateMgr, excluded: Any) -> None:
        start = len(adjacent)
        current = parent.current
        for slot, child in current.children_state.items():
            if slot not in parent.children_state and isinstance(child, ContextBaseStateMgr):
                displaced.extend(roots(child.current.ui_state))
        for slot, child in parent.children_state.items():
            if child is excluded or not isinstance(child, ContextBaseStateMgr):
                continue
            previous = current.children_state.get(slot)
            if previous is child:
                # Retained calls with unchanged inputs own their own dirty
                # revisions. Only attribute owner-driven changes to this site.
                if child.current.ui_state is child.ui_state:
                    continue
                if isinstance(child, DirectiveSlotContextStateMgr):
                    changed = child.pending_selectors() != child._committed_selectors
                elif isinstance(child, AppContextOverrideSlotContextStateMgr):
                    changed = not values_equal(child._committed_values, child._override.values)
                elif isinstance(child, ComponentCallSlotContextStateMgr):
                    changed = any(
                        not values_equal(getattr(child.current, name), getattr(child, name))
                        for name in ("_call_args", "_call_kwargs", "_call_author_args", "_call_author_kwargs")
                    )
                else:
                    changed = False
                if not changed:
                    # Transparent scopes can contain moved directives even
                    # when their own inputs stayed the same. Stop at calls
                    # with independent revisions and at native boundaries.
                    if isinstance(child, (DirectiveSlotContextStateMgr, AppContextOverrideSlotContextStateMgr)):
                        collect_adjacent(child, None)
                    continue
                displaced.extend(roots(child.current.ui_state))
            adjacent.extend(node for node in child.ui_state if isinstance(node, (UIElement, MountDirective)))

        old_slots = {
            entry.element.slot_id for entry in current.own_ui_entries_state if isinstance(entry.element, UIElement)
        }
        adjacent.extend(
            entry.element for entry in parent.own_ui_entries_state
            if isinstance(entry.element, UIElement) and entry.element.slot_id not in old_slots
        )
        kept = {entry.element.slot_id for entry in parent.own_ui_entries_state if isinstance(entry.element, UIElement)}
        displaced.extend(
            entry.element for entry in current.own_ui_entries_state
            if isinstance(entry.element, UIElement) and entry.element.slot_id not in kept
        )
        if isinstance(parent, DirectiveSlotContextStateMgr) and len(adjacent) > start:
            adjacent[start:] = [MountDirective(parent.pending_selectors(), tuple(adjacent[start:]))]

    while state is not None and state is not host:
        if selectors is None and isinstance(state, DirectiveSlotContextStateMgr):
            selectors = state.pending_selectors()
        parent = getattr(state, "_parent_state_mgr", None)
        if parent is None:
            state = getattr(state, "_owner_slot_state_mgr", None)
            continue
        collect_adjacent(parent, state)
        if before is None:
            following = False
            for child in parent.children_state.values():
                if child is state:
                    following = True
                elif following and isinstance(child, ContextBaseStateMgr):
                    before = next((node for node in child.current.ui_state if isinstance(node, UIElement)), None)
                    if before is not None:
                        break
        state = parent
    return PlacementSite(tuple(displaced), before, tuple(adjacent), selectors)


def enclosing_native_host(context: Any) -> ContainerSlotContextStateMgr | None:
    """Return the nearest enclosing native container slot in the render graph."""
    state = context
    while state is not None:
        parent = getattr(state, "_parent_state_mgr", None)
        state = parent if parent is not None else getattr(state, "_owner_slot_state_mgr", None)
        if (
            isinstance(state, ContainerSlotContextStateMgr)
            and state.current._committed_native_root
            and not state.current._authored_invocation
        ):
            return state
    return None


def _is_empty_mount_directive(node: object) -> bool:
    return isinstance(node, MountDirective) and all(
        _is_empty_mount_directive(child) for child in node.children
    )


def _yields_root_directly(child: Any) -> bool:
    """Whether ``child``'s UI, if any, is emitted directly or by component calls."""
    if all(_is_empty_mount_directive(node) for node in ContextBaseStateMgr.child_ui((child,))):
        return True
    if isinstance(child, ContainerSlotContextStateMgr):
        return True
    if isinstance(child, ComponentCallSlotContextStateMgr):
        # The called component's body runs in its own child context.
        body = child._child_context_state_mgr
        return body is None or all(
            _yields_root_directly(c) for c in body.children_state.values()
        )
    return False
