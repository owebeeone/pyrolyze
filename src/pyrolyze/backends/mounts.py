from __future__ import annotations

import sys
from dataclasses import dataclass, field
from functools import lru_cache
from inspect import Parameter, Signature, signature
from typing import Any, Callable, Generic, Literal, Mapping, Sequence, TypeVar

from frozendict import frozendict

from .model import (
    OMITTED_MOUNT_ARGUMENT,
    MountCallShape,
    MountMutationPolicy,
    MountPointSpec,
    MountState,
)

T = TypeVar("T")

_CHILD_GEOMETRY_SYNC_METHODS = frozenset({"pack", "grid", "place"})
_CHILD_GEOMETRY_FORGET_METHODS = frozenset({"pack_forget", "grid_forget", "place_forget"})


@dataclass(frozen=True, slots=True)
class MountedRef(Generic[T]):
    """One object mounted at a mount point instance.

    ``mount_values`` carries this object's own mount parameter values (for
    example its ``pack`` options). ``None`` means "use the state's values", which
    keeps hand-built single-value states working.
    """

    node_id: object
    value: T
    mount_values: frozendict[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class MountOp(Generic[T]):
    kind: Literal["place", "detach", "clear"]
    index: int | None = None
    ref: MountedRef[T] | None = None


@dataclass(frozen=True, slots=True)
class ImmutableOrderedMountState(Generic[T]):
    revision: int
    objects: tuple[MountedRef[T], ...]
    ops: tuple[MountOp[T], ...] = ()


@dataclass(slots=True)
class OrderedMountStateBuilder(Generic[T]):
    _base: ImmutableOrderedMountState[T]
    _working: list[MountedRef[T]]
    _ops: list[MountOp[T]]

    @classmethod
    def empty(cls) -> OrderedMountStateBuilder[T]:
        return cls(
            _base=ImmutableOrderedMountState(revision=0, objects=()),
            _working=[],
            _ops=[],
        )

    @classmethod
    def from_state(cls, state: ImmutableOrderedMountState[T]) -> OrderedMountStateBuilder[T]:
        return cls(
            _base=state,
            _working=list(state.objects),
            _ops=[],
        )

    def place(self, index: int, ref: MountedRef[T]) -> None:
        self._working = [existing for existing in self._working if existing.node_id != ref.node_id]
        if index < 0:
            index = 0
        if index > len(self._working):
            index = len(self._working)
        self._working.insert(index, ref)
        self._ops.append(MountOp(kind="place", index=index, ref=ref))

    def detach(self, ref: MountedRef[T]) -> None:
        self._working = [existing for existing in self._working if existing.node_id != ref.node_id]
        self._ops.append(MountOp(kind="detach", ref=ref))

    def clear(self) -> None:
        self._working.clear()
        self._ops.append(MountOp(kind="clear"))

    def current_objects(self) -> tuple[MountedRef[T], ...]:
        return tuple(self._working)

    def build(self) -> ImmutableOrderedMountState[T]:
        return ImmutableOrderedMountState(
            revision=self._base.revision + 1,
            objects=tuple(self._working),
            ops=tuple(self._ops),
        )


@dataclass(frozen=True, slots=True)
class ResolvedMountOps:
    apply: Callable[[object, MountState], None] | None = None
    sync: Callable[[object, Sequence[MountState]], None] | None = None
    # Ordered ops take the child's mount values as ``values=`` (keyed values
    # are ignored); non-keyed ones are passed when the mount point declares them.
    place: Callable[..., None] | None = None
    place_before: Callable[..., None] | None = None
    append: Callable[..., None] | None = None
    detach: Callable[[object, object], None] | None = None


@dataclass(frozen=True, slots=True)
class MountApplierPlan:
    kind: Literal[
        "skip",
        "direct_sync",
        "incremental_ordered_replay",
        "per_instance_apply",
        "full_rebuild_fallback",
    ]


@lru_cache
def resolve_mount_ops(parent_type: type[object], mount_point: MountPointSpec) -> ResolvedMountOps:
    _require_declared_mount_methods(parent_type, mount_point)
    apply = None
    if mount_point.apply_method_name in _CHILD_GEOMETRY_SYNC_METHODS:
        method_name = mount_point.apply_method_name

        def apply(parent: object, state: MountState, *, _method_name: str = method_name) -> None:
            _apply_child_single_mount(parent, state, _method_name)
    elif mount_point.apply_method_name:
        method_name = mount_point.apply_method_name
        apply_call_shape = mount_point.apply_call_shape or _derive_apply_call_shape(
            parent_type, mount_point
        )

        def apply(
            parent: object,
            state: MountState,
            *,
            _method_name: str = method_name,
            _call_shape: MountCallShape = apply_call_shape,
        ) -> None:
            _apply_single_mount(parent, state, _method_name, _call_shape)

    sync = None
    if mount_point.sync_method_name in _CHILD_GEOMETRY_SYNC_METHODS:
        method_name = mount_point.sync_method_name
        detach_name = mount_point.detach_method_name or _child_geometry_forget_method_name(method_name)

        def sync(
            parent: object,
            states: Sequence[MountState],
            *,
            _method_name: str = method_name,
            _detach_name: str | None = detach_name,
        ) -> None:
            _sync_child_geometry_mount(parent, states, _method_name, _detach_name)
    elif mount_point.sync_method_name and hasattr(parent_type, mount_point.sync_method_name):
        method_name = mount_point.sync_method_name

        def sync(parent: object, states: Sequence[MountState], *, _method_name: str = method_name) -> None:
            for state in states:
                values = [ref.value for ref in state.objects]
                getattr(parent, _method_name)(values)

    place = None
    place_before = None
    append = None
    detach = None
    place_name, detach_name = _ordered_fallback_method_names(mount_point)
    if detach_name is None and mount_point.max_children == 1:
        detach_name = _single_mount_detach_method_name(mount_point)
    if place_name is None and mount_point.name == "standard":
        place_name = "place_child" if hasattr(parent_type, "place_child") else None
    if detach_name is None and mount_point.name == "standard":
        detach_name = "detach_child" if hasattr(parent_type, "detach_child") else None
    append_name = mount_point.append_method_name
    if append_name is None and place_name is not None:
        append_name = _ordered_append_method_name(place_name)
    append_passing: _ValuePassing = "none"
    if append_name and hasattr(parent_type, append_name):
        append_passing = _ordered_value_passing(parent_type, append_name, mount_point)

        def append(
            parent: object,
            value: object,
            *,
            values: Mapping[str, Any] | None = None,
            _method_name: str = append_name,
            _passing: _ValuePassing = append_passing,
        ) -> None:
            _call_ordered(parent, _method_name, (value,), values, _passing, mount_point)

    if place_name and hasattr(parent_type, place_name):
        call_shape = _ordered_place_call_shape(parent_type, place_name)
        place_passing = _ordered_value_passing(parent_type, place_name, mount_point)
        if call_shape == "anchor_before":
            append_method_name = append_name

            def place_before(
                parent: object,
                value: object,
                before: object | None,
                *,
                values: Mapping[str, Any] | None = None,
                _method_name: str = place_name,
                _append_method_name: str | None = append_method_name,
                _passing: _ValuePassing = place_passing,
                _append_passing: _ValuePassing = append_passing,
            ) -> None:
                if before is None and _append_method_name and hasattr(parent, _append_method_name):
                    _call_ordered(parent, _append_method_name, (value,), values, _append_passing, mount_point)
                    return
                _call_ordered(parent, _method_name, (before, value), values, _passing, mount_point)

        else:

            def place(
                parent: object,
                value: object,
                index: int,
                *,
                values: Mapping[str, Any] | None = None,
                _method_name: str = place_name,
                _call_shape: Literal["index_first", "value_first"] = call_shape,
                _passing: _ValuePassing = place_passing,
            ) -> None:
                leading = (index, value) if _call_shape == "index_first" else (value, index)
                _call_ordered(parent, _method_name, leading, values, _passing, mount_point)

    if detach_name in _CHILD_GEOMETRY_FORGET_METHODS:

        def detach(parent: object, value: object, *, _method_name: str = detach_name) -> None:
            getattr(value, _method_name)()
    elif detach_name and hasattr(parent_type, detach_name):

        def detach(parent: object, value: object, *, _method_name: str = detach_name) -> None:
            getattr(parent, _method_name)(value)

    return ResolvedMountOps(
        apply=apply,
        sync=sync,
        place=place,
        place_before=place_before,
        append=append,
        detach=detach,
    )


_ValuePassing = Literal["none", "keyword", "positional", "unknown"]


def _ordered_value_passing(
    parent_type: type[object],
    method_name: str,
    mount_point: MountPointSpec,
) -> _ValuePassing:
    """How an ordered place/append method takes the child's non-keyed values.

    ``keyword`` when some signature accepts every value by keyword (Tk's
    ``insert(pos, child, **kw)``); otherwise ``positional``, after the index and
    child, in parameter order (PySide6's ``insertTab(index, widget, label, /)``).
    ``unknown`` without any readable signature: passing a value then raises.
    """

    names = [param.name for param in mount_point.params if not param.keyed]
    if not names:
        return "none"
    signatures = _method_signatures(getattr(parent_type, method_name))
    if not signatures:
        return "unknown"
    for method_signature in signatures:
        parameters = [p for p in method_signature.parameters.values() if p.name != "self"]
        if any(p.kind is Parameter.VAR_KEYWORD for p in parameters):
            return "keyword"
        keyword_names = {
            p.name for p in parameters if p.kind in (Parameter.POSITIONAL_OR_KEYWORD, Parameter.KEYWORD_ONLY)
        }
        if set(names) <= keyword_names:
            return "keyword"
    return "positional"


def _call_ordered(
    parent: object,
    method_name: str,
    leading: tuple[object, ...],
    values: Mapping[str, Any] | None,
    passing: _ValuePassing,
    mount_point: MountPointSpec,
) -> None:
    method = getattr(parent, method_name)
    names = [param.name for param in mount_point.params if not param.keyed]
    present = {name: values[name] for name in names if values and name in values}
    if not present:
        method(*leading)
        return
    where = f"{type(parent).__qualname__}.{method_name} (mount point {mount_point.name!r})"
    if passing == "keyword":
        method(*leading, **present)
        return
    if passing == "positional":
        args: list[object] = []
        for index, name in enumerate(names):
            if name not in present:
                later = [other for other in names[index + 1 :] if other in present]
                if later:
                    raise ValueError(
                        f"{where}: mount value {later[0]!r} is passed positionally and needs "
                        f"{name!r} before it"
                    )
                break
            args.append(present[name])
        method(*leading, *args)
        return
    raise TypeError(
        f"{where} has no readable signature, so mount values {sorted(present)} cannot be passed"
    )


def _require_declared_mount_methods(parent_type: type[object], mount_point: MountPointSpec) -> None:
    """Raise when the spec names a parent method that ``parent_type`` lacks.

    Child geometry methods (``pack``, ``grid_forget``, ...) are called on the
    child, so they are not checked here. Names the resolver derives on its own
    (``place_<x>`` from ``sync_<xs>``) stay optional.
    """

    for field_name in (
        "apply_method_name",
        "sync_method_name",
        "place_method_name",
        "append_method_name",
        "detach_method_name",
    ):
        method_name = getattr(mount_point, field_name)
        if method_name is None:
            continue
        if method_name in _CHILD_GEOMETRY_SYNC_METHODS or method_name in _CHILD_GEOMETRY_FORGET_METHODS:
            continue
        if hasattr(parent_type, method_name):
            continue
        raise AttributeError(
            f"{parent_type.__module__}.{parent_type.__qualname__}: mount point "
            f"{mount_point.name!r} names method {method_name!r} ({field_name}), "
            "which the parent type does not have"
        )


def _derive_apply_call_shape(parent_type: type[object], mount_point: MountPointSpec) -> MountCallShape:
    """Read the apply method's call shape from its signature, once.

    A mount point without parameters calls ``method(child)`` and needs no
    signature. Otherwise the signatures come from ``inspect.signature`` and, for
    signature-less builtins, from the toolkit's own registry (PySide6's
    ``shibokensupport.signature``, which lists every overload). Overloads naming
    every mount parameter are preferred. In each, the child is the first
    positional parameter that is not a mount parameter; it must come first or
    directly after the keyed parameters. A ``*args`` method takes the keyed
    values first, then the child, with the other values by keyword.

    Raises ``TypeError`` when no signature can be read or the overloads do not
    agree on one shape; record ``MountPointSpec.apply_call_shape`` for such a
    method. There is no trial-and-error fallback at call time.
    """

    if not mount_point.params:
        return MountCallShape()
    method_name = mount_point.apply_method_name
    assert method_name is not None
    signatures = _method_signatures(getattr(parent_type, method_name))
    where = (
        f"{parent_type.__module__}.{parent_type.__qualname__}: mount point "
        f"{mount_point.name!r} apply method {method_name!r}"
    )
    if not signatures:
        raise TypeError(
            f"{where} has no readable signature, so its call shape is unknown; "
            "record MountPointSpec.apply_call_shape"
        )
    mount_param_names = {param.name for param in mount_point.params}
    covering = [
        candidate
        for candidate in signatures
        if mount_param_names <= {parameter.name for parameter in candidate.parameters.values()}
    ]
    shapes = {
        shape
        for candidate in (covering or signatures)
        if (shape := _call_shape_from_signature(candidate, mount_point)) is not None
    }
    if len(shapes) == 1:
        return next(iter(shapes))
    problem = "has no supported call shape" if not shapes else "has overloads with different call shapes"
    raise TypeError(
        f"{where} {problem} (signatures: {', '.join(str(candidate) for candidate in signatures)}); "
        "record MountPointSpec.apply_call_shape"
    )


def _method_signatures(method: object) -> tuple[Signature, ...]:
    """Every signature known for ``method``: its own, then the toolkit's registry.

    PySide6 builtins carry no ``__signature__``; shiboken keeps their overloads
    in ``shibokensupport.signature``, which is consulted only if the toolkit has
    already been imported.
    """

    found: list[Signature] = []
    try:
        found.append(signature(method))
    except (TypeError, ValueError):
        pass
    registry = sys.modules.get("shibokensupport.signature")
    get_signature = getattr(registry, "get_signature", None)
    if callable(get_signature):
        try:
            extra = get_signature(method)
        except Exception:  # the registry is best-effort introspection
            extra = None
        if isinstance(extra, Signature):
            found.append(extra)
        elif isinstance(extra, (list, tuple)):
            found.extend(item for item in extra if isinstance(item, Signature))
    return tuple(found)


def _call_shape_from_signature(method_signature: Signature, mount_point: MountPointSpec) -> MountCallShape | None:
    parameters = tuple(
        parameter for parameter in method_signature.parameters.values() if parameter.name != "self"
    )
    mount_param_names = {param.name for param in mount_point.params}
    keyed_names = [param.name for param in mount_point.params if param.keyed]
    positional = [
        parameter
        for parameter in parameters
        if parameter.kind in (Parameter.POSITIONAL_ONLY, Parameter.POSITIONAL_OR_KEYWORD)
    ]
    child_index = next(
        (index for index, parameter in enumerate(positional) if parameter.name not in mount_param_names),
        None,
    )
    accepts_keywords = any(parameter.kind is Parameter.VAR_KEYWORD for parameter in parameters)
    keyword_names = {
        parameter.name
        for parameter in parameters
        if parameter.kind in (Parameter.POSITIONAL_OR_KEYWORD, Parameter.KEYWORD_ONLY)
    }
    keyword_values = all(
        accepts_keywords or param.name in keyword_names
        for param in mount_point.params
        if not param.keyed
    )
    if child_index is None:
        if any(parameter.kind is Parameter.VAR_POSITIONAL for parameter in parameters):
            return MountCallShape(child_first=False, keyword_values=True)
        return None
    if child_index == 0:
        following = [parameter.name for parameter in positional[1 : 1 + len(keyed_names)]]
        if following != keyed_names:
            return None
        return MountCallShape(child_first=True, keyword_values=keyword_values)
    if [parameter.name for parameter in positional[:child_index]] != keyed_names:
        return None
    return MountCallShape(child_first=False, keyword_values=keyword_values)


def choose_mount_applier(
    *,
    mount_point: MountPointSpec,
    old_state: ImmutableOrderedMountState[Any] | None,
    new_state: ImmutableOrderedMountState[Any],
    resolved_ops: ResolvedMountOps,
) -> MountApplierPlan:
    if old_state is not None and old_state == new_state:
        return MountApplierPlan(kind="skip")

    is_ordered = mount_point.max_children is None or mount_point.max_children > 1
    has_replay = (
        (resolved_ops.place is not None or resolved_ops.place_before is not None)
        and resolved_ops.detach is not None
    )
    has_sync = resolved_ops.sync is not None
    has_apply = resolved_ops.apply is not None

    if not is_ordered:
        if has_apply:
            return MountApplierPlan(kind="per_instance_apply")
        if has_sync:
            return MountApplierPlan(kind="direct_sync")
        return MountApplierPlan(kind="full_rebuild_fallback")

    if old_state is None:
        if has_sync:
            return MountApplierPlan(kind="direct_sync")
        return MountApplierPlan(kind="full_rebuild_fallback")

    policy = mount_point.mutation_policy
    threshold = mount_point.small_delta_threshold

    if policy is MountMutationPolicy.SYNC_PREFERRED:
        if has_sync:
            return MountApplierPlan(kind="direct_sync")
        if has_replay and _is_small_replay_delta(old_state, new_state, threshold=threshold):
            return MountApplierPlan(kind="incremental_ordered_replay")
        if has_replay:
            return MountApplierPlan(kind="full_rebuild_fallback")
        return MountApplierPlan(kind="full_rebuild_fallback")

    if policy is MountMutationPolicy.PLACE_ONLY:
        if has_replay and _is_small_replay_delta(old_state, new_state, threshold=threshold):
            return MountApplierPlan(kind="incremental_ordered_replay")
        if has_replay:
            return MountApplierPlan(kind="full_rebuild_fallback")
        if has_sync:
            return MountApplierPlan(kind="direct_sync")
        return MountApplierPlan(kind="full_rebuild_fallback")

    if has_replay and _is_small_replay_delta(old_state, new_state, threshold=threshold):
        return MountApplierPlan(kind="incremental_ordered_replay")
    if has_sync:
        return MountApplierPlan(kind="direct_sync")
    if has_replay:
        return MountApplierPlan(kind="full_rebuild_fallback")
    return MountApplierPlan(kind="full_rebuild_fallback")


def apply_mount_states(
    parent: object,
    *,
    old_states: Mapping[tuple[object, ...], MountState] | None,
    new_states: Mapping[tuple[object, ...], MountState],
) -> None:
    """Move one parent's mounted children from ``old_states`` to ``new_states``.

    The states of one parent are applied together, in two passes. The first
    detaches children of changed or removed single-child instances that are no
    longer mounted anywhere on the parent; the second applies every changed
    instance. A child that moves between instances (grid cells swapping, or a
    keyed row shifting left after a deletion) is therefore never detached
    after its new instance placed it. Unchanged instances are skipped.
    """

    previous = old_states or {}
    for state in new_states.values():
        _validate_mount_state(state)
    still_mounted = {
        id(ref.value)
        for state in new_states.values()
        for ref in state.objects
    }
    changed = {
        key: state
        for key, state in new_states.items()
        if not mount_states_equal(previous.get(key), state)
    }
    removed = {key: state for key, state in previous.items() if key not in new_states}

    # Ordered mount points with a sync op (Tk ``pack``) are synced once per mount
    # point with all of its instances, because a sync forgets every child it is
    # not given.
    resync: dict[str, MountPointSpec] = {}
    for key, state in (*changed.items(), *removed.items()):
        if state.mount_point.max_children == 1:
            continue
        if resolve_mount_ops(type(parent), state.mount_point).sync is None:
            continue
        if key in removed and not any(
            other.mount_point.name == state.mount_point.name for other in new_states.values()
        ):
            continue  # the whole mount point is gone; pass 1 clears it
        resync.setdefault(state.mount_point.name, state.mount_point)

    # Pass 1: detach.
    for key, old_state in (*removed.items(), *((key, previous[key]) for key in changed if key in previous)):
        if old_state.mount_point.max_children == 1:
            _detach_single_mount(
                parent,
                old_state,
                still_mounted=still_mounted,
                instance_removed=key in removed,
            )
            continue
        if key in removed and old_state.mount_point.name not in resync:
            apply_mount_state(
                parent,
                old_state=old_state,
                new_state=MountState(
                    mount_point=old_state.mount_point,
                    instance_key=old_state.instance_key,
                    values=old_state.values,
                    objects=(),
                ),
            )

    # Pass 2: apply.
    for name, mount_point in resync.items():
        resolved = resolve_mount_ops(type(parent), mount_point)
        assert resolved.sync is not None
        resolved.sync(
            parent,
            tuple(state for state in new_states.values() if state.mount_point.name == name),
        )
    for key, state in changed.items():
        if state.mount_point.name in resync:
            continue
        if state.mount_point.max_children == 1:
            _apply_single_mount_state(parent, state)
            continue
        apply_mount_state(parent, old_state=previous.get(key), new_state=state)


def mount_states_equal(left: MountState | None, right: MountState | None) -> bool:
    """Whether two states mount the same objects, by identity, with the same values."""

    if left is None or right is None:
        return left is right
    if (
        left.mount_point != right.mount_point
        or left.instance_key != right.instance_key
        or left.values != right.values
        or len(left.objects) != len(right.objects)
    ):
        return False
    return all(
        _mounted_refs_equal(old_ref, new_ref)
        for old_ref, new_ref in zip(left.objects, right.objects, strict=True)
    )


def _mounted_refs_equal(left: object, right: object) -> bool:
    if not isinstance(left, MountedRef) or not isinstance(right, MountedRef):
        return left is right
    return (
        left.node_id == right.node_id
        and left.value is right.value
        and left.mount_values == right.mount_values
    )


def mount_values_for(state: MountState, ref: object) -> frozendict[str, Any]:
    """The mount parameter values that apply to ``ref`` within ``state``."""

    if isinstance(ref, MountedRef) and ref.mount_values is not None:
        return ref.mount_values
    return state.values


def _detach_single_mount(
    parent: object,
    old_state: MountState,
    *,
    still_mounted: set[int],
    instance_removed: bool,
) -> None:
    if not old_state.objects:
        return
    old_value = old_state.objects[0].value
    if id(old_value) in still_mounted:
        return
    resolved = resolve_mount_ops(type(parent), old_state.mount_point)
    if resolved.detach is not None:
        resolved.detach(parent, old_value)
        return
    if instance_removed and resolved.apply is not None:
        # No detach op (``setCornerWidget``-style): clear the removed instance by
        # applying no object. A changed instance is simply overwritten in pass 2.
        resolved.apply(
            parent,
            MountState(
                mount_point=old_state.mount_point,
                instance_key=old_state.instance_key,
                values=old_state.values,
                objects=(),
            ),
        )


def _apply_single_mount_state(parent: object, state: MountState) -> None:
    resolved = resolve_mount_ops(type(parent), state.mount_point)
    if resolved.apply is not None:
        resolved.apply(parent, state)
        return
    if resolved.sync is not None:
        resolved.sync(parent, (state,))
        return
    raise ValueError(f"mount point {state.mount_point.name!r} has no applicable ops")


def apply_mount_state(
    parent: object,
    *,
    old_state: MountState | None,
    new_state: MountState,
    ordered_state: ImmutableOrderedMountState[Any] | None = None,
) -> None:
    _validate_mount_state(new_state)
    resolved = resolve_mount_ops(type(parent), new_state.mount_point)

    if new_state.mount_point.max_children == 1:
        if mount_states_equal(old_state, new_state):
            return
        old_value = None if old_state is None or not old_state.objects else old_state.objects[0].value
        new_value = None if not new_state.objects else new_state.objects[0].value
        if new_value is None:
            if old_value is None:
                return
            if resolved.detach is not None:
                resolved.detach(parent, old_value)
                return
        if resolved.apply is not None:
            if old_value is not None and old_value is not new_value and resolved.detach is not None:
                resolved.detach(parent, old_value)
            resolved.apply(parent, new_state)
            return
        if resolved.sync is not None:
            resolved.sync(parent, (new_state,))
            return
        raise ValueError(f"mount point {new_state.mount_point.name!r} has no applicable ops")

    next_ordered = ordered_state or ImmutableOrderedMountState(
        revision=(1 if old_state is None else 0),
        objects=tuple(new_state.objects),
        ops=(),
    )
    previous_ordered = (
        None
        if old_state is None
        else ImmutableOrderedMountState(revision=0, objects=tuple(old_state.objects), ops=())
    )
    plan = choose_mount_applier(
        mount_point=new_state.mount_point,
        old_state=previous_ordered,
        new_state=next_ordered,
        resolved_ops=resolved,
    )

    if plan.kind == "skip":
        return
    if plan.kind == "incremental_ordered_replay":
        _replay_mount_ops(parent, previous_ordered, next_ordered, resolved, new_state)
        return
    if plan.kind == "direct_sync":
        if resolved.sync is None:
            raise ValueError("direct sync selected without sync op")
        resolved.sync(parent, (new_state,))
        return
    if plan.kind == "full_rebuild_fallback":
        _full_rebuild_ordered_mount(parent, old_state, new_state, resolved)
        return
    raise ValueError(f"unexpected mount applier plan {plan.kind!r}")


def _validate_mount_state(state: MountState) -> None:
    max_children = state.mount_point.max_children
    if max_children is not None and len(state.objects) > max_children:
        raise ValueError(
            f"mount point {state.mount_point.name!r} exceeds max_children={max_children}"
        )


def _apply_single_mount(
    parent: object,
    state: MountState,
    method_name: str,
    call_shape: MountCallShape,
) -> None:
    if len(state.objects) > 1:
        raise ValueError(f"single mount point {state.mount_point.name!r} requires at most one object")
    value = None if not state.objects else state.objects[0].value
    keyed, named = _mount_call_args(state)
    if call_shape.keyword_values:
        trailing, keywords = (), named
    else:
        trailing, keywords = tuple(named.values()), {}
    args = (value, *keyed, *trailing) if call_shape.child_first else (*keyed, value, *trailing)
    getattr(parent, method_name)(*args, **keywords)


def _apply_child_single_mount(parent: object, state: MountState, method_name: str) -> None:
    if len(state.objects) > 1:
        raise ValueError(f"single mount point {state.mount_point.name!r} requires at most one object")
    if not state.objects:
        return
    value = state.objects[0].value
    resolved_values = _mount_resolved_values(state, state.objects[0])
    if "in" not in resolved_values and "in_" not in resolved_values:
        resolved_values["in_"] = parent
    getattr(value, method_name)(**resolved_values)


def _mount_call_args(state: MountState) -> tuple[tuple[Any, ...], dict[str, Any]]:
    keyed_values = iter(state.instance_key[1:])
    args: list[Any] = []
    kwargs: dict[str, Any] = {}
    for param in state.mount_point.params:
        if param.keyed:
            value = next(keyed_values)
            if value is OMITTED_MOUNT_ARGUMENT:
                continue
        else:
            if param.name not in state.values:
                continue
            value = state.values[param.name]
        if param.keyed:
            args.append(value)
        else:
            kwargs[param.name] = value
    return tuple(args), kwargs


def _mount_resolved_values(state: MountState, ref: object | None = None) -> dict[str, Any]:
    values = state.values if ref is None else mount_values_for(state, ref)
    keyed_values = iter(state.instance_key[1:])
    resolved: dict[str, Any] = {}
    for param in state.mount_point.params:
        if param.keyed:
            value = next(keyed_values)
            if value is not OMITTED_MOUNT_ARGUMENT:
                resolved[param.name] = value
            continue
        if param.name not in values:
            continue
        resolved[param.name] = values[param.name]
    return resolved


def _sync_child_geometry_mount(
    parent: object,
    states: Sequence[MountState],
    method_name: str,
    detach_name: str | None,
) -> None:
    if method_name == "pack":
        _sync_child_pack_mount(parent, states, detach_name)
        return
    if method_name == "grid":
        _sync_child_grid_mount(parent, states, detach_name)
        return
    if detach_name is not None:
        manager_query_name = f"{method_name}_slaves"
        manager_query = getattr(parent, manager_query_name, None)
        if callable(manager_query):
            for child in tuple(manager_query()):
                getattr(child, detach_name)()
    for state in states:
        for ref in state.objects:
            resolved_values = _mount_resolved_values(state, ref)
            if "in" not in resolved_values and "in_" not in resolved_values:
                resolved_values["in_"] = parent
            getattr(ref.value, method_name)(**resolved_values)


def _sync_child_pack_mount(
    parent: object,
    states: Sequence[MountState],
    detach_name: str | None,
) -> None:
    desired = _flatten_child_geometry_entries(parent, states)
    desired_ids = {id(widget) for widget, _values in desired}
    manager_query = getattr(parent, "pack_slaves", None)
    current_children = tuple(manager_query()) if callable(manager_query) else ()
    if detach_name is not None:
        for child in current_children:
            if id(child) in desired_ids:
                continue
            if getattr(child, "winfo_manager", lambda: "")() != "pack":
                continue
            getattr(child, detach_name)()

    anchor: object | None = None
    for child, values in reversed(desired):
        if getattr(child, "winfo_manager", lambda: "")() == "pack":
            if _pack_geometry_matches(parent, child, before=anchor, values=values):
                anchor = child
                continue
            configure_values = {
                key: value
                for key, value in values.items()
                if key not in {"in", "in_"}
            }
            if anchor is not None:
                configure_values["before"] = anchor
            getattr(child, "pack_configure")(**configure_values)
        else:
            place_values = dict(values)
            if anchor is not None:
                place_values["before"] = anchor
            getattr(child, "pack")(**place_values)
        anchor = child


def _sync_child_grid_mount(
    parent: object,
    states: Sequence[MountState],
    detach_name: str | None,
) -> None:
    desired = _flatten_child_geometry_entries(parent, states)
    desired_ids = {id(widget) for widget, _values in desired}
    manager_query = getattr(parent, "grid_slaves", None)
    current_children = tuple(manager_query()) if callable(manager_query) else ()
    if detach_name is not None:
        for child in current_children:
            if id(child) in desired_ids:
                continue
            if getattr(child, "winfo_manager", lambda: "")() != "grid":
                continue
            getattr(child, detach_name)()

    for child, values in desired:
        if getattr(child, "winfo_manager", lambda: "")() == "grid":
            configure_values = {
                key: value
                for key, value in values.items()
                if key not in {"in", "in_"}
            }
            getattr(child, "grid_configure")(**configure_values)
            continue
        getattr(child, "grid")(**values)


def _flatten_child_geometry_entries(
    parent: object,
    states: Sequence[MountState],
) -> list[tuple[object, dict[str, Any]]]:
    entries: list[tuple[object, dict[str, Any]]] = []
    for state in states:
        for ref in state.objects:
            resolved_values = _mount_resolved_values(state, ref)
            if "in" not in resolved_values and "in_" not in resolved_values:
                resolved_values["in_"] = parent
            entries.append((ref.value, resolved_values))
    return entries


def _pack_geometry_matches(
    parent: object,
    child: object,
    *,
    before: object | None,
    values: Mapping[str, Any],
) -> bool:
    manager_query = getattr(parent, "pack_slaves", None)
    current_children = tuple(manager_query()) if callable(manager_query) else ()
    try:
        index = current_children.index(child)
    except ValueError:
        return False
    current_before = current_children[index + 1] if index + 1 < len(current_children) else None
    if current_before is not before:
        return False
    pack_info = getattr(child, "pack_info", None)
    if not callable(pack_info):
        return False
    current_values = pack_info()
    for key, desired in values.items():
        if key in {"in", "in_"}:
            continue
        actual = current_values.get(key)
        if isinstance(desired, bool):
            desired = int(desired)
        if str(actual) != str(desired):
            return False
    return True


def _child_geometry_forget_method_name(method_name: str) -> str | None:
    if method_name == "pack":
        return "pack_forget"
    if method_name == "grid":
        return "grid_forget"
    if method_name == "place":
        return "place_forget"
    return None


def _ordered_fallback_method_names(mount_point: MountPointSpec) -> tuple[str | None, str | None]:
    if mount_point.place_method_name is not None or mount_point.detach_method_name is not None:
        return mount_point.place_method_name, mount_point.detach_method_name
    if mount_point.sync_method_name is None or not mount_point.sync_method_name.startswith("sync_"):
        return None, None
    plural = mount_point.sync_method_name.removeprefix("sync_")
    singular = _singularize(plural)
    return f"place_{singular}", f"detach_{singular}"


def _single_mount_detach_method_name(mount_point: MountPointSpec) -> str | None:
    """The Qt layout detach that frees a single-child cell, when the spec has none.

    The resolver uses the name only if the parent type has it. Keyed (cell)
    ``setWidget`` / ``setLayout`` mounts, as on ``QFormLayout``, refuse an
    occupied cell, so they detach with ``removeWidget`` / ``removeItem``.
    Unkeyed ``setWidget`` / ``setLayout`` (``QScrollArea``, ``QWidget``) keep no
    detach op: ``QComboBox.removeItem`` and ``QToolBox.removeItem`` take an index.
    """

    apply_name = mount_point.apply_method_name
    keyed = any(param.keyed for param in mount_point.params)
    if apply_name == "addWidget" or (keyed and apply_name == "setWidget"):
        return "removeWidget"
    if apply_name == "addLayout" or (keyed and apply_name == "setLayout"):
        return "removeItem"
    return None


def _singularize(name: str) -> str:
    if name.endswith("ies"):
        return f"{name[:-3]}y"
    if name.endswith("ren"):
        return "child"
    if name.endswith("s"):
        return name[:-1]
    return name


def _ordered_place_call_shape(
    parent_type: type[object],
    method_name: str,
) -> Literal["index_first", "value_first", "anchor_before"]:
    method = getattr(parent_type, method_name)
    try:
        parameters = tuple(signature(method).parameters.values())
    except (TypeError, ValueError):
        if method_name in {"insertAction", "insertMenu"}:
            return "anchor_before"
        return "index_first"
    non_self = [parameter for parameter in parameters if parameter.name != "self"]
    if not non_self:
        return "index_first"
    first_name = non_self[0].name
    if first_name in {"index", "position", "pos"}:
        return "index_first"
    if first_name in {"before", "before_action", "before_action_ref", "anchor"}:
        return "anchor_before"
    return "value_first"


def _ordered_append_method_name(place_method_name: str) -> str | None:
    if place_method_name.startswith("insert") and len(place_method_name) > len("insert"):
        return f"add{place_method_name[len('insert'):]}"
    return None


def _is_small_replay_delta(
    old_state: ImmutableOrderedMountState[Any] | None,
    new_state: ImmutableOrderedMountState[Any],
    *,
    threshold: int | None = 8,
) -> bool:
    op_count = len(new_state.ops)
    if op_count == 0 and old_state is not None and old_state.objects != new_state.objects:
        return False
    if threshold is None:
        return True
    return op_count <= threshold


def _replay_mount_ops(
    parent: object,
    old_state: ImmutableOrderedMountState[Any] | None,
    state: ImmutableOrderedMountState[Any],
    resolved: ResolvedMountOps,
    mount_state: MountState,
) -> None:
    if (resolved.place is None and resolved.place_before is None) or resolved.detach is None:
        raise ValueError("replay selected without placement/detach ops")
    current = list(old_state.objects if old_state is not None else ())
    for op in state.ops:
        if op.kind == "clear":
            for ref in tuple(current):
                resolved.detach(parent, ref.value)
            current.clear()
            continue
        if op.kind == "detach":
            if op.ref is not None:
                current = [existing for existing in current if existing.node_id != op.ref.node_id]
                resolved.detach(parent, op.ref.value)
            continue
        if op.kind == "place":
            if op.ref is not None and op.index is not None:
                current = [existing for existing in current if existing.node_id != op.ref.node_id]
                index = max(0, min(op.index, len(current)))
                values = mount_values_for(mount_state, op.ref)
                if resolved.place_before is not None:
                    anchor = current[index].value if index < len(current) else None
                    resolved.place_before(parent, op.ref.value, anchor, values=values)
                elif resolved.place is not None:
                    resolved.place(parent, op.ref.value, index, values=values)
                current.insert(index, op.ref)


def _full_rebuild_ordered_mount(
    parent: object,
    old_state: MountState | None,
    new_state: MountState,
    resolved: ResolvedMountOps,
) -> None:
    if resolved.sync is not None:
        resolved.sync(parent, (new_state,))
        return
    if (
        resolved.place is None
        and resolved.place_before is None
        and resolved.append is None
    ) or resolved.detach is None:
        raise ValueError("ordered mount has no sync or replay ops")

    if old_state is not None:
        for ref in old_state.objects:
            resolved.detach(parent, ref.value)
    if resolved.place_before is not None:
        for ref in new_state.objects:
            resolved.place_before(parent, ref.value, None, values=mount_values_for(new_state, ref))
        return
    if resolved.append is not None and resolved.place is None:
        for ref in new_state.objects:
            resolved.append(parent, ref.value, values=mount_values_for(new_state, ref))
        return
    if resolved.place is None:
        raise ValueError("ordered mount has no index placement op")
    for index, ref in enumerate(new_state.objects):
        resolved.place(parent, ref.value, index, values=mount_values_for(new_state, ref))


__all__ = [
    "ImmutableOrderedMountState",
    "MountedRef",
    "MountApplierPlan",
    "MountOp",
    "OrderedMountStateBuilder",
    "ResolvedMountOps",
    "apply_mount_state",
    "apply_mount_states",
    "choose_mount_applier",
    "mount_states_equal",
    "mount_values_for",
    "resolve_mount_ops",
]
