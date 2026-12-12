"""Read-only mount planning for authored containers."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any, TypeVar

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
from pyrolyze.backends.model import PropMode
from pyrolyze.backends.mounts import _validate_mount_state
from pyrolyze.runtime._equality import values_changed
from pyrolyze.runtime.app_context import AppContextKey


if TYPE_CHECKING:
    from pyrolyze.backends.mountable_engine import MountableEngine, _FlattenedMountAttachment

_Participant = TypeVar("_Participant")
AttachmentKey = tuple[object, ...]


AUTHORED_MOUNT_ENGINE = AppContextKey["MountableEngine | None"](
    debug_name="authored_mount_engine",
    factory=lambda _host: None,
)


AUTHORED_MOUNT_ROOT_LIMIT = AppContextKey[int | None](
    debug_name="authored_mount_root_limit",
    factory=lambda _host: None,
)

# A native host provides this after a successful initial mount. Its presence
# permits an empty application root, and Direct calls it after releasing one.
ON_APPLICATION_ROOT_EMPTIED = AppContextKey[Callable[[], None] | None](
    debug_name="on_application_root_emptied",
    factory=lambda _host: None,
)


@dataclass(frozen=True, slots=True)
class RejectedNativeRoles:
    """Roles a failed authored invocation can affect on a retained native host."""

    host: UIElement
    roles: frozenset[AttachmentKey]
    read_host: Callable[[], UIElement | None] | None = None


class NativeCapacityError(ValueError):
    """Retain all conflicting roles on the projected host until its owner is known."""

    def __init__(
        self, conflicts: dict[AttachmentKey, ValueError], host: UIElement, elements: tuple[UIElement, ...],
    ) -> None:
        self.reported_key = next(iter(conflicts))
        super().__init__(str(conflicts[self.reported_key]))
        self.host = host
        self.roles = frozenset(conflicts)
        self.reported_elements = elements
        self.native_roles: RejectedNativeRoles | None = None

    def reported_writers(
        self, group: Iterable[_Participant], changes: dict[_Participant, frozenset[AttachmentKey]],
    ) -> tuple[_Participant, ...]:
        """Narrow diagnostic ownership without splitting the atomic placement group."""
        return tuple(member for member in group if self.reported_key in changes[member])

    def bind_host(
        self, accepted: UIElement | None, *, read_host: Callable[[], UIElement | None] | None = None,
    ) -> None:
        if accepted is not None and accepted.kind == self.host.kind:
            self.native_roles = RejectedNativeRoles(accepted, self.roles, read_host)


class AuthoredMountError(ValueError):
    """An authored invocation could not place its contributions."""

    invocation: object | None = None
    native_roles: RejectedNativeRoles | None = None


def route_error(
    component: str,
    requests: Sequence[tuple[SlotSelector, ...] | None],
    error: ValueError,
    *,
    native_roles: RejectedNativeRoles | None = None,
) -> AuthoredMountError:
    descriptions = []
    for request in requests:
        terms = (
            "default" if request is None else " or ".join(
                f"mount_key({term.key!r})" if isinstance(term, MountKeySelector)
                else str(term.name or term.kind) if isinstance(term, MountSelector)
                else repr(term)
                for term in request
            )
        )
        if terms not in descriptions:
            descriptions.append(terms)
    selected = ", ".join(descriptions) if descriptions else "enclosing placement"
    result = AuthoredMountError(f"{component} [{selected}]: {error}")
    if native_roles is None and isinstance(error, NativeCapacityError):
        native_roles = error.native_roles
    result.native_roles = native_roles
    return result


def requested_mounts(
    nodes: tuple[EmittedNode, ...],
    inherited: tuple[SlotSelector, ...] | None = None,
) -> tuple[tuple[SlotSelector, ...] | None, ...]:
    result = []
    for node in nodes:
        if isinstance(node, MountDirective):
            result.extend(requested_mounts(node.children, node.selectors))
        elif isinstance(node, UIElement):
            result.append(inherited)
    return tuple(result)


def default_root_index(
    engine: MountableEngine,
    root_kinds: Sequence[str],
    caller_children: Sequence[UIElement],
) -> int:
    """Select a host and resolve plain caller children without native writes."""
    specs = [engine._spec_for(kind) for kind in root_kinds]
    candidates = [
        index for index, spec in enumerate(specs) if spec.default_attach_mount_point_names
    ]
    if len(candidates) != 1:
        raise ValueError("authored container default requires exactly one eligible root")
    (index,) = candidates
    for child in caller_children:
        engine._resolve_child_mount(specs[index], child, None)
    return index


def validate_public_mounts(
    engine: MountableEngine, advertisements: Sequence[PyrolyzeMountAdvertisement]
) -> None:
    defaults = 0
    prior: list[PyrolyzeMountAdvertisement] = []
    for advertisement in advertisements:
        if any(
            engine._advertisement_keys_equal(advertisement.key, other.key)
            for other in prior
        ):
            raise ValueError(f"duplicate exposed mount {advertisement.key!r}")
        prior.append(advertisement)
        defaults += advertisement.default
    if defaults > 1:
        raise ValueError("duplicate exposed default mount")


def select_public_mount(
    engine: MountableEngine,
    selectors: tuple[SlotSelector, ...] | None,
    advertisements: Sequence[PyrolyzeMountAdvertisement],
    local: Sequence[PyrolyzeMountAdvertisement] = (),
) -> PyrolyzeMountAdvertisement | None:
    if selectors is None:
        return next((mount for mount in advertisements if mount.default), None)
    for selector in selectors:
        for advertisement in (*advertisements, *local):
            if isinstance(selector, MountKeySelector):
                if engine._advertisement_matches_selector(advertisement, selector):
                    return advertisement
            elif isinstance(selector, MountSelector) and selector.kind == "default":
                if advertisement.default:
                    return advertisement
    return None


def native_selector(
    engine: MountableEngine, parent_kind: str, child: UIElement,
    selectors: tuple[SlotSelector, ...] | None,
) -> MountSelector:
    mount, values = engine._resolve_child_mount(
        engine._spec_for(parent_kind), child, selectors
    )
    return MountSelector.named(mount.name)(**values)


def asks_for_default(selectors: tuple[SlotSelector, ...] | None) -> bool:
    return selectors is None or any(
        isinstance(selector, MountSelector) and selector.kind == "default"
        for selector in selectors
    )


def resolve_forward(
    engine: MountableEngine,
    declaration: PyrolyzeMountAdvertisement,
    exposed: Sequence[PyrolyzeMountAdvertisement],
) -> tuple[PyrolyzeMountAdvertisement | None, PyrolyzeMountAdvertisement]:
    terminal = select_public_mount(engine, declaration.selectors, exposed)
    if terminal is None:
        return None, replace(declaration, forwarded=True, available=False)
    return terminal, replace(
        declaration,
        selectors=terminal.selectors,
        forwarded=True,
        available=terminal.available,
        terminal_anchor=mount_anchor(terminal),
    )


def mount_anchor(advertisement: PyrolyzeMountAdvertisement) -> Any:
    if advertisement.terminal_anchor is not None:
        return advertisement.terminal_anchor
    return advertisement.source_slot_id if advertisement.source_slot_id is not None else id(advertisement)


def is_forward_declaration(advertisement: PyrolyzeMountAdvertisement) -> bool:
    return (
        advertisement.expose
        and not advertisement.forwarded
        and bool(advertisement.selectors)
        and all(isinstance(selector, MountKeySelector) for selector in advertisement.selectors)
    )


def local_advertisements(
    children: tuple[EmittedNode, ...],
) -> tuple[PyrolyzeMountAdvertisement, ...]:
    output = []
    for child in children:
        if isinstance(child, MountDirective):
            output.extend(local_advertisements(child.children))
        elif isinstance(child, PyrolyzeMountAdvertisement):
            output.append(child)
    return tuple(output)


def has_exposed_mounts(nodes: tuple[EmittedNode, ...]) -> bool:
    return any(
        node.expose or node.sealed
        if isinstance(node, PyrolyzeMountAdvertisement)
        else has_exposed_mounts(node.children)
        for node in nodes
    )


def needs_route_plan(roots: Sequence[UIElement], children: tuple[EmittedNode, ...]) -> bool:
    def asks_for_public(nodes: tuple[EmittedNode, ...]) -> bool:
        return any(
            is_forward_declaration(node)
            if isinstance(node, PyrolyzeMountAdvertisement)
            else isinstance(node, MountDirective) and (
                any(isinstance(selector, MountKeySelector) for selector in node.selectors)
                or asks_for_public(node.children)
            )
            for node in nodes
        )

    return len(roots) != 1 or any(has_exposed_mounts(root.children) for root in roots) or asks_for_public(children)


def seal_exposed_mounts(nodes: tuple[EmittedNode, ...]) -> tuple[EmittedNode, ...]:
    def seal(node: EmittedNode) -> EmittedNode:
        if isinstance(node, PyrolyzeMountAdvertisement):
            return replace(node, expose=False, sealed=True) if node.expose else node
        children = seal_exposed_mounts(node.children)
        return node if children is node.children else replace(node, children=children)

    projected = tuple(seal(node) for node in nodes)
    return nodes if all(old is new for old, new in zip(nodes, projected, strict=True)) else projected


def fallback_selectors(
    selectors: tuple[SlotSelector, ...] | None,
) -> tuple[SlotSelector, ...] | None:
    if selectors is None:
        return None
    return tuple(selector for selector in selectors if not isinstance(selector, MountKeySelector))


def _collect_exposed(
    layout: UIElement, result: list[tuple[UIElement, PyrolyzeMountAdvertisement]]
) -> None:
    def visit(children: tuple[EmittedNode, ...]) -> None:
        for child in children:
            if isinstance(child, UIElement):
                _collect_exposed(child, result)
            elif isinstance(child, MountDirective):
                visit(child.children)
            elif child.expose:
                result.append((layout, child))

    visit(layout.children)


def same_attachment_tree(
    engine: MountableEngine, accepted: Sequence[EmittedNode], proposed: Sequence[EmittedNode],
    *,
    check_children: Callable[[UIElement, UIElement], bool | None] | None = None,
) -> bool:
    """Compare placement facts while allowing updates to existing native properties."""
    if len(accepted) != len(proposed):
        return False
    for old, new in zip(accepted, proposed, strict=True):
        if old is new:
            continue
        if isinstance(old, UIElement) and isinstance(new, UIElement):
            if (
                old.kind != new.kind or old.slot_id != new.slot_id
                or old.call_site_id != new.call_site_id
            ):
                return False
            spec = engine._spec_for(old.kind)
            for name, value in new.props.items():
                if value is MISSING:
                    continue
                prop = spec.props.get(name)
                requires_remount = (
                    name in spec.constructor_params if prop is None
                    else prop.mode is PropMode.CREATE_ONLY_REMOUNT
                )
                if requires_remount and values_changed(old.props.get(name, MISSING), value):
                    return False
            checked = None if check_children is None else check_children(old, new)
            if checked is None:
                checked = same_attachment_tree(engine, old.children, new.children, check_children=check_children)
            if not checked:
                return False
        elif isinstance(old, MountDirective) and isinstance(new, MountDirective):
            if old.selectors != new.selectors or not same_attachment_tree(
                engine, old.children, new.children, check_children=check_children,
            ):
                return False
        else:
            # Advertisement identity includes its owner and terminal anchor.
            # Keep recovery conservative if an advertisement was recomputed.
            return False
    return True


@dataclass(frozen=True, slots=True)
class PlacementSite:
    """Accepted interval, insertion anchor and other claims of this revision."""

    displaced: tuple[UIElement, ...] = ()
    before: UIElement | None = None
    adjacent: tuple[EmittedNode, ...] = ()
    selectors: tuple[SlotSelector, ...] | None = None


@dataclass(frozen=True, slots=True)
class PlacementPlan:
    """Enclosing contribution captured before caller routing or inner validation.

    Retain ordered roots and their enclosing directives independently of the
    result of placing caller children. Only resolve the rejection projection
    if validation fails. Successful preparation uses the full host projection.
    """

    host: UIElement
    accepted: tuple[UIElement, ...]
    proposed: tuple[EmittedNode, ...]
    selectors: tuple[SlotSelector, ...] | None = None
    read_host: Callable[[], UIElement | None] | None = None

    def rejected_roles(
        self, engine: MountableEngine, *, site: PlacementSite | None = None,
        host_children: tuple[EmittedNode, ...] | None = None,
    ) -> RejectedNativeRoles | None:
        if engine._has_cross_role_attachment_constraints():
            return None
        host = self.host
        contents = host.children if host_children is None else host_children
        site = site or PlacementSite()
        accepted = self.accepted + site.displaced
        proposed = self.proposed
        retained = {id(node) for node in self.accepted}
        remaining = retained | {id(node) for node in site.displaced}
        inserted = False
        selectors = self.selectors if self.selectors is not None else site.selectors

        def project(nodes: tuple[EmittedNode, ...]) -> Iterable[EmittedNode]:
            nonlocal inserted
            for node in nodes:
                if not self.accepted and node is site.before:
                    yield from insertion()
                if isinstance(node, MountDirective):
                    yield replace(node, children=tuple(project(node.children)))
                elif id(node) in remaining:
                    if id(node) in retained and not inserted:
                        # The retained interval determines order. The proposed
                        # directive overrides its old keyed destination.
                        yield from insertion()
                    remaining.remove(id(node))
                else:
                    yield node

        def insertion() -> tuple[EmittedNode, ...]:
            nonlocal inserted
            inserted = True
            return proposed if selectors is None else (MountDirective(selectors, proposed),)

        candidate = tuple(project(contents))
        if not self.accepted and site.before is None:
            candidate += insertion()
        # Other roots owned by the same revision cannot publish separately.
        # Resolve their outer attachment keys even if the call failed before
        # those roots could be routed or their children validated.
        candidate += site.adjacent
        if remaining or not inserted:
            return None
        try:
            before = _attachments_by_role(engine, replace(host, children=contents))
            after = _attachments_by_role(engine, replace(host, children=candidate))
        except (TypeError, ValueError, RuntimeError):
            return None

        def roots(nodes: Sequence[EmittedNode]) -> Iterable[UIElement]:
            for node in nodes:
                if isinstance(node, UIElement):
                    yield node
                elif isinstance(node, MountDirective):
                    yield from roots(node.children)

        proposed_ids = {id(node) for node in roots(proposed + site.adjacent)}
        accepted_ids = {id(node) for node in accepted}
        for by_role, members in ((before, accepted_ids), (after, proposed_ids)):
            resolved = {id(item.element) for items in by_role.values() for item in items}
            if not members.issubset(resolved):
                return None
        roles = frozenset(
            role
            for by_role, members in ((before, accepted_ids), (after, proposed_ids))
            for role, attachments in by_role.items()
            if any(id(item.element) in members for item in attachments)
        )
        if not roles:
            return None
        return RejectedNativeRoles(host, roles, read_host=self.read_host)


def native_role_changes(
    engine: MountableEngine, accepted_host: UIElement, proposed_host: UIElement,
) -> frozenset[AttachmentKey] | None:
    """Compare resolved child sets without assuming different roles are coupled."""
    accepted_ads = local_advertisements(accepted_host.children)
    proposed_ads = local_advertisements(proposed_host.children)
    if len(accepted_ads) != len(proposed_ads) or any(
        old is not new for old, new in zip(accepted_ads, proposed_ads, strict=True)
    ):
        return None
    try:
        before = _attachments_by_role(engine, accepted_host)
        after = _attachments_by_role(engine, proposed_host)
    except (TypeError, ValueError, RuntimeError):
        return None
    changed = set()
    for role in before.keys() | after.keys():
        accepted = before.get(role, [])
        proposed = after.get(role, [])
        if len(accepted) != len(proposed) or any(
            old.values != new.values
            or not same_attachment_tree(engine, (old.element,), (new.element,))
            for old, new in zip(accepted, proposed, strict=True)
        ):
            changed.add(role)
    return frozenset(changed)


def disjoint_recovery_roles(
    engine: MountableEngine,
    rejection: RejectedNativeRoles,
    accepted: Sequence[EmittedNode],
    proposed: Sequence[EmittedNode],
) -> tuple[UIElement, frozenset[AttachmentKey]] | None:
    """Recognize changes confined to unaffected roles on the rejected host."""
    accepted_host = rejection.host if rejection.read_host is None else rejection.read_host()
    scope: tuple[UIElement, frozenset[AttachmentKey]] | None = None

    def check_children(old: UIElement, new: UIElement) -> bool | None:
        nonlocal scope
        if old is not accepted_host:
            return None
        changes = native_role_changes(engine, old, new)
        if changes is None:
            return False
        scope = new, changes
        return True

    if not same_attachment_tree(engine, accepted, proposed, check_children=check_children):
        return None
    return scope


def recovery_role_groups(
    changes: dict[_Participant, frozenset[AttachmentKey]],
    blocked: frozenset[AttachmentKey] = frozenset(),
) -> tuple[tuple[_Participant, ...], ...]:
    """Connect writers by keyed attachment, including both sides of moves."""
    # Use an inverted index so independent siblings require no pairwise scans.
    writers: dict[AttachmentKey, list[_Participant]] = {}
    for member, keys in changes.items():
        for key in keys:
            writers.setdefault(key, []).append(member)
    visited: set[_Participant] = set()
    order = {member: index for index, member in enumerate(changes)}
    groups = []
    for member in changes:
        if member in visited:
            continue
        pending = [member]
        group = []
        conflict = False
        while pending:
            current = pending.pop()
            if current in visited:
                continue
            visited.add(current)
            group.append(current)
            for key in changes[current]:
                conflict |= key in blocked
                pending.extend(writers.pop(key, ()))
        if not conflict:
            groups.append(tuple(sorted(group, key=order.__getitem__)))
    return tuple(groups)


def _attachments_by_role(
    engine: MountableEngine, host: UIElement,
) -> dict[AttachmentKey, list[_FlattenedMountAttachment]]:
    spec = engine._spec_for(host.kind)
    inputs = engine._build_natural_mount_inputs(host.children)
    routed = engine._build_mount_advert_dag(spec, inputs)
    roles: dict[AttachmentKey, list[_FlattenedMountAttachment]] = {}
    for attachment in engine._flatten_native_mount_attachments(spec, routed):
        key = engine._mount_instance_key(attachment.mount_point, dict(attachment.values))
        roles.setdefault(key, []).append(attachment)
    return roles


def validate_attachments(
    engine: MountableEngine, element: UIElement, *, nested: bool = True
) -> None:
    spec = engine._spec_for(element.kind)
    inputs = engine._build_natural_mount_inputs(element.children)
    routed = engine._build_mount_advert_dag(spec, inputs)
    attachments = engine._flatten_native_mount_attachments(spec, routed)
    states = engine._build_mount_states_from_attachments(tuple(
        (attachment.element, attachment.element.slot_id, attachment.mount_point, attachment.values)
        for attachment in attachments
    ))
    # Keep the first diagnostic while excluding every competing role on
    # this host from recovery, even when one participant spans two roles.
    conflicts: dict[AttachmentKey, ValueError] | None = None
    for state in states.values():
        try:
            _validate_mount_state(state)
        except ValueError as error:
            if engine._has_cross_role_attachment_constraints():
                raise
            if conflicts is None:
                conflicts = {}
            conflicts.setdefault(state.instance_key, error)
    if conflicts:
        key = next(iter(conflicts))
        elements = tuple(item.value for item in states[key].objects)
        raise NativeCapacityError(conflicts, element, elements) from conflicts[key]
    engine._validate_planned_host(spec, states)
    if nested:
        for attachment in attachments:
            validate_attachments(engine, attachment.element)


def place_authored_children(
    engine: MountableEngine,
    roots: tuple[UIElement, ...],
    children: tuple[EmittedNode, ...],
    on_plan: Callable[[], None] | None = None,
    *,
    accepted_plan: bool = False,
) -> tuple[UIElement, ...]:
    exposed: list[tuple[UIElement, PyrolyzeMountAdvertisement]] = []
    for root in roots:
        _collect_exposed(root, exposed)
    ads_at_root = local_advertisements(roots[0].children) if len(roots) == 1 else ()
    if not accepted_plan and not exposed and not needs_route_plan(roots, children):
        (root,) = roots
        return (replace(root, children=root.children + children),)
    if on_plan is not None:
        on_plan()
    adverts = [advert for _, advert in exposed]
    validate_public_mounts(engine, adverts)
    caller_ads = local_advertisements(children) if len(roots) == 1 else ()
    local = tuple(
        ad for ad in (*ads_at_root, *caller_ads) if not (ad.expose or ad.sealed or ad.forwarded)
    )
    hosts = {id(advert): host for host, advert in exposed}
    hosts.update((id(advert), roots[0]) for advert in local)
    anchor_ends = {mount_anchor(advert): id(advert) for advert in (*adverts, *local)}
    root_children: dict[int, list[EmittedNode]] = {}
    anchor_children: dict[int, list[MountDirective]] = {}
    forwards: dict[int, list[PyrolyzeMountAdvertisement]] = {}

    def route(nodes: tuple[EmittedNode, ...], selectors: tuple[SlotSelector, ...] | None) -> None:
        for node in nodes:
            if isinstance(node, MountDirective):
                if any(
                    isinstance(term, MountSelector) and term.kind == "no_emit"
                    for term in node.selectors
                ):
                    if node.children:
                        raise ValueError("mount(no_emit) does not allow emitted children")
                    continue
                route(node.children, node.selectors)
            elif isinstance(node, UIElement):
                (node,) = seal_exposed_mounts((node,))
                advert = select_public_mount(engine, selectors, adverts, local)
                if advert is not None:
                    if not advert.available:
                        raise ValueError(f"exposed mount {advert.key!r} has no forwarded destination")
                    attach = native_selector(engine, hosts[id(advert)].kind, node, advert.selectors or None)
                    anchor_children.setdefault(anchor_ends[mount_anchor(advert)], []).append(
                        MountDirective((attach,), (node,))
                    )
                elif len(roots) == 1:
                    attach = native_selector(engine, roots[0].kind, node, fallback_selectors(selectors))
                    root_children.setdefault(id(roots[0]), []).append(MountDirective((attach,), (node,)))
                elif asks_for_default(selectors):
                    index = default_root_index(engine, [root.kind for root in roots], (node,))
                    root_children.setdefault(id(roots[index]), []).append(node)
                else:
                    raise ValueError(f"no exposed mount matched {selectors!r}")
            elif is_forward_declaration(node):
                terminal, forward = resolve_forward(engine, node, adverts)
                if terminal is None:
                    root_children.setdefault(id(roots[0]), []).append(forward)
                else:
                    forwards.setdefault(anchor_ends[mount_anchor(terminal)], []).append(forward)
            elif not node.expose and len(roots) == 1:
                root_children.setdefault(id(roots[0]), []).append(node)
            else:
                raise ValueError("mount advertisement has no native-local owner")

    def project(
        nodes: tuple[EmittedNode, ...], *, seal: bool = True
    ) -> tuple[EmittedNode, ...]:
        projected: list[EmittedNode] = []
        for node in nodes:
            if isinstance(node, UIElement):
                projected.append(replace(
                    node,
                    children=project(node.children) + project(tuple(root_children.get(id(node), ())), seal=False),
                ))
            elif isinstance(node, MountDirective):
                projected.append(replace(node, children=project(node.children, seal=seal)))
            else:
                projected.append(replace(node, expose=False, sealed=True) if seal and node.expose else node)
                projected.extend(anchor_children.get(id(node), ()))
                projected.extend(forwards.get(id(node), ()))
        return tuple(projected)

    route(children, None)
    result = tuple(item for item in project(roots) if isinstance(item, UIElement))
    for root in result:
        validate_attachments(engine, root)
    return result
