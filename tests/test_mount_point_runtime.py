from __future__ import annotations

from dataclasses import replace

import pytest
from frozendict import frozendict

from pyrolyze.backends.mounts import (
    ImmutableOrderedMountState,
    MountOp,
    MountedRef,
    OrderedMountStateBuilder,
    apply_mount_state,
    choose_mount_applier,
    resolve_mount_ops,
)
from pyrolyze.backends.model import (
    MountMutationPolicy,
    MountParamSpec,
    MountPointSpec,
    MountReplayKind,
    MountState,
    TypeRef,
)
from pyrolyze.testing.hydo import (
    HYDO_MOUNTABLE_SPECS,
    HydoGridLayout,
    HydoMenu,
    HydoWidget,
    HydoWindow,
)


def _ordered_state(*mountables: object, revision: int = 1) -> ImmutableOrderedMountState[object]:
    refs = tuple(MountedRef(node_id=("node", index), value=value) for index, value in enumerate(mountables))
    return ImmutableOrderedMountState(revision=revision, objects=refs)


class _AnchorOrderedParent:
    def __init__(self) -> None:
        self.actions: list[object] = []
        self.operations: list[tuple[str, tuple[object, ...]]] = []

    def addAction(self, action: object) -> None:
        self.actions.append(action)
        self.operations.append(("addAction", (action,)))

    def insertAction(self, before: object, action: object) -> None:
        index = self.actions.index(before)
        if action in self.actions:
            self.actions.remove(action)
            index = self.actions.index(before)
        self.actions.insert(index, action)
        self.operations.append(("insertAction", (before, action)))

    def removeAction(self, action: object) -> None:
        if action in self.actions:
            self.actions.remove(action)
        self.operations.append(("removeAction", (action,)))


class _AppendOnlyParent:
    def __init__(self) -> None:
        self.children: list[object] = []
        self.operations: list[tuple[str, tuple[object, ...]]] = []

    def add(self, child: object) -> None:
        self.children.append(child)
        self.operations.append(("add", (child,)))

    def remove(self, child: object) -> None:
        if child in self.children:
            self.children.remove(child)
        self.operations.append(("remove", (child,)))


class _FakePackParent:
    def __init__(self) -> None:
        self.children: list[_FakePackChild] = []
        self.pack_slaves_calls = 0
        self.pack_slaves_child_count = 0

    def pack_slaves(self) -> tuple[_FakePackChild, ...]:
        self.pack_slaves_calls += 1
        self.pack_slaves_child_count += len(self.children)
        return tuple(self.children)


class _FakePackChild:
    def __init__(self, name: str) -> None:
        self.name = name
        self.parent: _FakePackParent | None = None
        self.manager = ""
        self.pack_kwargs: dict[str, object] = {}
        self.operations: list[tuple[str, dict[str, object]]] = []

    def winfo_manager(self) -> str:
        return self.manager

    def pack(self, **kwargs: object) -> None:
        self.operations.append(("pack", dict(kwargs)))
        self._apply_pack(kwargs)

    def pack_configure(self, **kwargs: object) -> None:
        self.operations.append(("pack_configure", dict(kwargs)))
        self._apply_pack(kwargs)

    def pack_forget(self) -> None:
        self.operations.append(("pack_forget", {}))
        if self.parent is not None and self in self.parent.children:
            self.parent.children.remove(self)
        self.parent = None
        self.manager = ""
        self.pack_kwargs = {}

    def pack_info(self) -> dict[str, object]:
        return dict(self.pack_kwargs)

    def _apply_pack(self, kwargs: dict[str, object]) -> None:
        values = dict(kwargs)
        parent = values.pop("in_", values.pop("in", self.parent))
        before = values.pop("before", None)
        after = values.pop("after", None)
        if not isinstance(parent, _FakePackParent):
            raise TypeError(f"expected _FakePackParent, got {type(parent).__name__}")
        if self.parent is not None and self in self.parent.children:
            self.parent.children.remove(self)
        self.parent = parent
        self.manager = "pack"
        self.pack_kwargs = values
        if before is not None:
            index = parent.children.index(before)
        elif after is not None:
            index = parent.children.index(after) + 1
        else:
            index = len(parent.children)
        parent.children.insert(index, self)


def _anchor_mount_point() -> MountPointSpec:
    return MountPointSpec(
        name="action",
        accepted_produced_type=TypeRef("Action"),
        max_children=None,
        place_method_name="insertAction",
        detach_method_name="removeAction",
    )


def _append_only_mount_point() -> MountPointSpec:
    return MountPointSpec(
        name="pane",
        accepted_produced_type=TypeRef("Pane"),
        max_children=None,
        append_method_name="add",
        detach_method_name="remove",
        replay_kind=MountReplayKind.INDEX,
    )


def _tk_pack_mount_point() -> MountPointSpec:
    return MountPointSpec(
        name="pack",
        accepted_produced_type=TypeRef("tkinter.Widget"),
        params=(
            MountParamSpec(name="side", annotation=TypeRef("str")),
            MountParamSpec(name="fill", annotation=TypeRef("str")),
        ),
        max_children=None,
        sync_method_name="pack",
        append_method_name="pack",
        detach_method_name="pack_forget",
        prefer_sync=True,
    )


def test_ordered_mount_state_builder_builds_immutable_state_with_ops() -> None:
    first = MountedRef(node_id=("node", 1), value=HydoWidget(name="first"))
    second = MountedRef(node_id=("node", 2), value=HydoWidget(name="second"))

    builder = OrderedMountStateBuilder.empty()
    builder.place(0, first)
    builder.place(1, second)
    state = builder.build()

    assert state.revision == 1
    assert state.objects == (first, second)
    assert state.ops == (
        MountOp(kind="place", index=0, ref=first),
        MountOp(kind="place", index=1, ref=second),
    )


def test_resolve_mount_ops_discovers_sync_and_replay_for_hydo_standard_mount() -> None:
    standard_mount = HYDO_MOUNTABLE_SPECS["HydoWidget"].mount_points["standard"]

    ops = resolve_mount_ops(HydoWidget, standard_mount)

    assert ops.sync is not None
    assert ops.place is not None
    assert ops.detach is not None
    assert resolve_mount_ops(HydoWidget, standard_mount) is ops


def test_resolve_mount_ops_discovers_anchor_replay_for_before_style_mounts() -> None:
    ops = resolve_mount_ops(_AnchorOrderedParent, _anchor_mount_point())

    assert ops.place is None
    assert ops.place_before is not None
    assert ops.detach is not None


def test_choose_mount_applier_prefers_incremental_replay_for_small_ordered_delta() -> None:
    standard_mount = HYDO_MOUNTABLE_SPECS["HydoWidget"].mount_points["standard"]
    old_state = _ordered_state(HydoWidget(name="a"), HydoWidget(name="b"), revision=1)

    builder = OrderedMountStateBuilder.from_state(old_state)
    moved = old_state.objects[1]
    builder.place(0, moved)
    new_state = builder.build()

    plan = choose_mount_applier(
        mount_point=standard_mount,
        old_state=old_state,
        new_state=new_state,
        resolved_ops=resolve_mount_ops(HydoWidget, standard_mount),
    )

    assert plan.kind == "incremental_ordered_replay"


def test_choose_mount_applier_prefers_full_rebuild_for_large_replay_only_delta() -> None:
    mount_point = _anchor_mount_point()
    old_state = _ordered_state("a", "b", "c", "d", "e", "f", "g", "h", "i", revision=1)

    builder = OrderedMountStateBuilder.from_state(old_state)
    for _ in range(9):
        builder.place(0, old_state.objects[-1])
    new_state = builder.build()

    plan = choose_mount_applier(
        mount_point=mount_point,
        old_state=old_state,
        new_state=new_state,
        resolved_ops=resolve_mount_ops(_AnchorOrderedParent, mount_point),
    )

    assert plan.kind == "full_rebuild_fallback"


def test_choose_mount_applier_uses_mount_point_small_delta_threshold() -> None:
    standard_mount = HYDO_MOUNTABLE_SPECS["HydoWidget"].mount_points["standard"]
    tuned_mount = replace(
        standard_mount,
        mutation_policy=MountMutationPolicy.REPLAY_THEN_SYNC,
        small_delta_threshold=1,
    )
    old_state = _ordered_state(HydoWidget(name="a"), HydoWidget(name="b"), revision=1)

    builder = OrderedMountStateBuilder.from_state(old_state)
    moved = old_state.objects[1]
    builder.place(0, moved)
    builder.place(1, old_state.objects[0])
    new_state = builder.build()

    plan = choose_mount_applier(
        mount_point=tuned_mount,
        old_state=old_state,
        new_state=new_state,
        resolved_ops=resolve_mount_ops(HydoWidget, tuned_mount),
    )

    assert plan.kind == "direct_sync"


def test_choose_mount_applier_can_prefer_sync_even_for_small_replay_delta() -> None:
    standard_mount = HYDO_MOUNTABLE_SPECS["HydoWidget"].mount_points["standard"]
    sync_preferred_mount = replace(
        standard_mount,
        mutation_policy=MountMutationPolicy.SYNC_PREFERRED,
    )
    old_state = _ordered_state(HydoWidget(name="a"), HydoWidget(name="b"), revision=1)

    builder = OrderedMountStateBuilder.from_state(old_state)
    moved = old_state.objects[1]
    builder.place(0, moved)
    new_state = builder.build()

    plan = choose_mount_applier(
        mount_point=sync_preferred_mount,
        old_state=old_state,
        new_state=new_state,
        resolved_ops=resolve_mount_ops(HydoWidget, sync_preferred_mount),
    )

    assert plan.kind == "direct_sync"


def test_apply_mount_state_uses_sync_for_initial_standard_mount() -> None:
    parent = HydoWidget(name="parent")
    standard_mount = HYDO_MOUNTABLE_SPECS["HydoWidget"].mount_points["standard"]
    first = HydoWidget(name="first")
    second = HydoWidget(name="second")

    state = MountState(
        mount_point=standard_mount,
        instance_key=standard_mount.instance_key({}),
        values=frozendict(),
        objects=_ordered_state(first, second).objects,
    )

    apply_mount_state(parent, old_state=None, new_state=state)

    assert [child.name for child in parent.children] == ["first", "second"]
    assert parent.operations[-1].method == "sync_children"


def test_apply_mount_state_replays_small_standard_delta_with_place_api() -> None:
    parent = HydoWidget(name="parent")
    standard_mount = HYDO_MOUNTABLE_SPECS["HydoWidget"].mount_points["standard"]
    first = HydoWidget(name="first")
    second = HydoWidget(name="second")
    third = HydoWidget(name="third")

    old_order = _ordered_state(first, second, revision=1)
    old_state = MountState(
        mount_point=standard_mount,
        instance_key=standard_mount.instance_key({}),
        values=frozendict(),
        objects=old_order.objects,
    )
    apply_mount_state(parent, old_state=None, new_state=old_state)

    builder = OrderedMountStateBuilder.from_state(old_order)
    builder.place(0, old_order.objects[1])
    builder.place(2, MountedRef(node_id=("node", 3), value=third))
    new_order = builder.build()
    new_state = MountState(
        mount_point=standard_mount,
        instance_key=standard_mount.instance_key({}),
        values=frozendict(),
        objects=new_order.objects,
    )

    apply_mount_state(parent, old_state=old_state, new_state=new_state, ordered_state=new_order)

    assert [child.name for child in parent.children] == ["second", "first", "third"]
    assert [op.method for op in parent.operations[-2:]] == ["place_child", "place_child"]


def test_apply_mount_state_uses_full_rebuild_for_initial_anchor_mount() -> None:
    parent = _AnchorOrderedParent()
    mount_point = _anchor_mount_point()
    first = "first"
    second = "second"
    state = MountState(
        mount_point=mount_point,
        instance_key=mount_point.instance_key({}),
        values=frozendict(),
        objects=_ordered_state(first, second).objects,
    )

    apply_mount_state(parent, old_state=None, new_state=state)

    assert parent.actions == [first, second]
    assert [name for name, _ in parent.operations] == ["addAction", "addAction"]


def test_apply_mount_state_uses_append_only_full_rebuild_when_insert_is_unavailable() -> None:
    parent = _AppendOnlyParent()
    mount_point = _append_only_mount_point()
    first = "first"
    second = "second"

    state = MountState(
        mount_point=mount_point,
        instance_key=mount_point.instance_key({}),
        values=frozendict(),
        objects=_ordered_state(first, second).objects,
    )

    apply_mount_state(parent, old_state=None, new_state=state)

    assert parent.children == [first, second]
    assert parent.operations == [("add", (first,)), ("add", (second,))]


def test_apply_mount_state_rebuilds_append_only_mounts_in_new_order() -> None:
    parent = _AppendOnlyParent()
    mount_point = _append_only_mount_point()
    first = "first"
    second = "second"
    third = "third"

    old_state = MountState(
        mount_point=mount_point,
        instance_key=mount_point.instance_key({}),
        values=frozendict(),
        objects=_ordered_state(first, second).objects,
    )
    apply_mount_state(parent, old_state=None, new_state=old_state)
    parent.operations.clear()

    new_state = MountState(
        mount_point=mount_point,
        instance_key=mount_point.instance_key({}),
        values=frozendict(),
        objects=_ordered_state(third, first).objects,
    )

    apply_mount_state(parent, old_state=old_state, new_state=new_state)

    assert parent.children == [third, first]
    assert parent.operations == [
        ("remove", (first,)),
        ("remove", (second,)),
        ("add", (third,)),
        ("add", (first,)),
    ]


def test_apply_mount_state_replays_small_anchor_delta_with_place_before() -> None:
    parent = _AnchorOrderedParent()
    mount_point = _anchor_mount_point()
    first = "first"
    second = "second"
    third = "third"

    old_order = _ordered_state(first, second, third, revision=1)
    old_state = MountState(
        mount_point=mount_point,
        instance_key=mount_point.instance_key({}),
        values=frozendict(),
        objects=old_order.objects,
    )
    apply_mount_state(parent, old_state=None, new_state=old_state)
    parent.operations.clear()

    builder = OrderedMountStateBuilder.from_state(old_order)
    builder.place(0, old_order.objects[2])
    new_order = builder.build()
    new_state = MountState(
        mount_point=mount_point,
        instance_key=mount_point.instance_key({}),
        values=frozendict(),
        objects=new_order.objects,
    )

    apply_mount_state(parent, old_state=old_state, new_state=new_state, ordered_state=new_order)

    assert parent.actions == [third, first, second]
    assert parent.operations == [("insertAction", (first, third))]


def test_apply_mount_state_handles_keyed_single_mount() -> None:
    parent = HydoWidget(name="parent")
    mount_point = HYDO_MOUNTABLE_SPECS["HydoWidget"].mount_points["corner_widget"]
    child = HydoMenu(name="menu")

    state = MountState(
        mount_point=mount_point,
        instance_key=mount_point.instance_key({"corner": "top_left"}),
        values=frozendict({"corner": "top_left"}),
        objects=(MountedRef(node_id=("node", 1), value=child),),
    )

    apply_mount_state(parent, old_state=None, new_state=state)

    assert parent.corner_widgets["top_left"] is child
    assert parent.operations[-1].method == "set_corner_widget"


def test_apply_mount_state_handles_keyed_single_mount_with_non_keyed_values() -> None:
    parent = HydoGridLayout(name="grid")
    mount_point = HYDO_MOUNTABLE_SPECS["HydoGridLayout"].mount_points["cell_widget"]
    child = HydoWidget(name="cell")

    state = MountState(
        mount_point=mount_point,
        instance_key=mount_point.instance_key({"row": 2, "column": 3, "row_span": 1, "column_span": 2}),
        values=frozendict({"row": 2, "column": 3, "row_span": 1, "column_span": 2}),
        objects=(MountedRef(node_id=("node", 1), value=child),),
    )

    apply_mount_state(parent, old_state=None, new_state=state)

    assert parent.cells[(2, 3)] is child
    assert parent.operations[-1].method == "set_cell_widget"
    assert parent.operations[-1].kwargs == (("column_span", 2), ("row_span", 1))


def test_apply_mount_state_enforces_single_mount_limits() -> None:
    parent = HydoWindow(name="window")
    mount_point = HYDO_MOUNTABLE_SPECS["HydoWindow"].mount_points["main_widget"]

    state = MountState(
        mount_point=mount_point,
        instance_key=mount_point.instance_key({}),
        values=frozendict(),
        objects=(
            MountedRef(node_id=("node", 1), value=HydoWidget(name="first")),
            MountedRef(node_id=("node", 2), value=HydoWidget(name="second")),
        ),
    )

    try:
        apply_mount_state(parent, old_state=None, new_state=state)
    except ValueError as exc:
        assert "max_children" in str(exc)
    else:
        raise AssertionError("expected single-mount validation failure")


@pytest.mark.parametrize("retained_count", (100, 200, 400))
def test_apply_mount_state_appends_tk_pack_child_with_one_order_query(retained_count: int) -> None:
    parent = _FakePackParent()
    mount_point = _tk_pack_mount_point()
    retained = tuple(_FakePackChild(f"child_{index}") for index in range(retained_count))
    old_order = _ordered_state(*retained)
    old_state = MountState(
        mount_point=mount_point,
        instance_key=mount_point.instance_key({}),
        values=frozendict({"side": "left", "fill": "x"}),
        objects=old_order.objects,
    )
    apply_mount_state(parent, old_state=None, new_state=old_state)
    parent.pack_slaves_calls = 0
    parent.pack_slaves_child_count = 0
    for child in retained:
        child.operations.clear()

    appended = _FakePackChild("appended")
    builder = OrderedMountStateBuilder.from_state(old_order)
    builder.place(retained_count, MountedRef(node_id=("node", retained_count), value=appended))
    new_order = builder.build()
    new_state = replace(old_state, objects=new_order.objects)

    apply_mount_state(parent, old_state=old_state, new_state=new_state, ordered_state=new_order)

    assert parent.pack_slaves_calls == 1
    assert parent.pack_slaves_child_count == retained_count
    assert parent.children == [*retained, appended]
    assert [op[0] for op in appended.operations] == ["pack"]
    assert all(child.operations == [] for child in retained)


@pytest.mark.parametrize("attribute_exists", (False, True))
def test_apply_mount_state_handles_pack_parent_without_order_query(
    monkeypatch: pytest.MonkeyPatch,
    attribute_exists: bool,
) -> None:
    parent = _FakePackParent()
    mount_point = _tk_pack_mount_point()
    children = tuple(_FakePackChild(name) for name in ("first", "second"))
    for child in children:
        child.pack(in_=parent, side="left", fill="x")
    if attribute_exists:
        monkeypatch.setattr(_FakePackParent, "pack_slaves", None)
    else:
        monkeypatch.delattr(_FakePackParent, "pack_slaves")
    state = MountState(
        mount_point=mount_point,
        instance_key=mount_point.instance_key({}),
        values=frozendict({"side": "left", "fill": "x"}),
        objects=_ordered_state(*children).objects,
    )

    apply_mount_state(parent, old_state=None, new_state=state)

    assert parent.children == list(children)
    assert parent.pack_slaves_calls == 0


def test_apply_mount_state_refreshes_pack_order_after_unanchored_configure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tkinter = pytest.importorskip("tkinter")
    try:
        root = tkinter.Tk()
    except tkinter.TclError as exc:
        pytest.skip(f"Tk root unavailable: {exc}")
    root.withdraw()
    try:
        parent = tkinter.Frame(root)
        children = tuple(tkinter.Frame(parent) for _ in range(3))
        for child in children:
            child.pack(side="left", fill="x")
        query_order = parent.pack_slaves
        snapshots: list[tuple[object, ...]] = []

        def record_order() -> tuple[object, ...]:
            order = tuple(query_order())
            snapshots.append(order)
            return order

        monkeypatch.setattr(parent, "pack_slaves", record_order)
        mount_point = _tk_pack_mount_point()
        state = MountState(
            mount_point=mount_point,
            instance_key=mount_point.instance_key({}),
            values=frozendict({"side": "left", "fill": "x"}),
            objects=_ordered_state(*reversed(children)).objects,
        )

        apply_mount_state(parent, old_state=None, new_state=state)

        assert snapshots == [children, children]
        assert tuple(query_order()) == tuple(reversed(children))
    finally:
        root.destroy()


def test_apply_mount_state_reorders_tk_pack_mount_without_full_forget_rebuild() -> None:
    parent = _FakePackParent()
    mount_point = _tk_pack_mount_point()
    first = _FakePackChild("first")
    second = _FakePackChild("second")

    old_order = ImmutableOrderedMountState(
        revision=1,
        objects=(
            MountedRef(node_id=("node", 1), value=first),
            MountedRef(node_id=("node", 2), value=second),
        ),
    )
    old_state = MountState(
        mount_point=mount_point,
        instance_key=mount_point.instance_key({}),
        values=frozendict({"side": "left", "fill": "x"}),
        objects=old_order.objects,
    )
    apply_mount_state(parent, old_state=None, new_state=old_state)
    assert [child.name for child in parent.children] == ["first", "second"]
    first.operations.clear()
    second.operations.clear()

    builder = OrderedMountStateBuilder.from_state(old_order)
    builder.place(0, old_order.objects[1])
    new_order = builder.build()
    new_state = MountState(
        mount_point=mount_point,
        instance_key=mount_point.instance_key({}),
        values=frozendict({"side": "left", "fill": "x"}),
        objects=new_order.objects,
    )

    apply_mount_state(parent, old_state=old_state, new_state=new_state, ordered_state=new_order)

    assert [child.name for child in parent.children] == ["second", "first"]
    assert [op[0] for op in first.operations] == ["pack_configure"]
    assert second.operations == []


def test_apply_mount_state_detaches_removed_tk_pack_child_without_repacking_survivors() -> None:
    parent = _FakePackParent()
    mount_point = _tk_pack_mount_point()
    first = _FakePackChild("first")
    second = _FakePackChild("second")
    third = _FakePackChild("third")

    old_order = ImmutableOrderedMountState(
        revision=1,
        objects=(
            MountedRef(node_id=("node", 1), value=first),
            MountedRef(node_id=("node", 2), value=second),
            MountedRef(node_id=("node", 3), value=third),
        ),
    )
    old_state = MountState(
        mount_point=mount_point,
        instance_key=mount_point.instance_key({}),
        values=frozendict({"side": "left", "fill": "x"}),
        objects=old_order.objects,
    )
    apply_mount_state(parent, old_state=None, new_state=old_state)
    first.operations.clear()
    second.operations.clear()
    third.operations.clear()

    new_order = ImmutableOrderedMountState(
        revision=2,
        objects=(
            old_order.objects[1],
            old_order.objects[2],
        ),
    )
    new_state = MountState(
        mount_point=mount_point,
        instance_key=mount_point.instance_key({}),
        values=frozendict({"side": "left", "fill": "x"}),
        objects=new_order.objects,
    )

    apply_mount_state(parent, old_state=old_state, new_state=new_state, ordered_state=new_order)

    assert [child.name for child in parent.children] == ["second", "third"]
    assert [op[0] for op in first.operations] == ["pack_forget"]
    assert second.operations == []
    assert third.operations == []
