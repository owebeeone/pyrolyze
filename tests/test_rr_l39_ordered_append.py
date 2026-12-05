"""TK-2: ordered placement at the end uses the append method.

Tk 8.6's ``ttk.Notebook.insert(pos, child)`` rejects ``pos`` equal to the
number of managed tabs ("Slave index 0 out of bounds" on an empty notebook);
Tk 9 accepts it. Placing a new child at the end therefore goes through the
mount point's append method (``Notebook.add``) when one exists.
"""

from __future__ import annotations

from frozendict import frozendict

from pyrolyze.backends.model import MountParamSpec, MountPointSpec, MountState, TypeRef
from pyrolyze.backends.mounts import (
    ImmutableOrderedMountState,
    MountedRef,
    OrderedMountStateBuilder,
    apply_mount_state,
)


class _Child:
    def __init__(self, name: str) -> None:
        self.name = name

    def __repr__(self) -> str:
        return self.name


class _Tk86Notebook:
    """``insert`` accepts only an index of a tab it already manages, like Tk 8.6."""

    def __init__(self) -> None:
        self.children: list[tuple[_Child, dict[str, object]]] = []

    def insert(self, pos: int, child: _Child, **kw: object) -> None:
        managed = [entry[0] for entry in self.children]
        if not 0 <= pos < len(managed):
            raise ValueError(f"Slave index {pos} out of bounds")
        if child in managed:
            self.children = [entry for entry in self.children if entry[0] is not child]
        self.children.insert(pos, (child, kw))

    def add(self, child: _Child, **kw: object) -> None:
        self.children.append((child, kw))

    def forget(self, child: _Child) -> None:
        self.children = [entry for entry in self.children if entry[0] is not child]


_TAB = MountPointSpec(
    name="tab",
    accepted_produced_type=TypeRef(f"{__name__}._Child"),
    params=(MountParamSpec(name="text", annotation=TypeRef("str"), default_repr="''"),),
    max_children=None,
    place_method_name="insert",
    append_method_name="add",
    detach_method_name="forget",
)


def _ref(index: int, child: _Child, text: str) -> MountedRef[_Child]:
    return MountedRef(node_id=index, value=child, mount_values=frozendict({"text": text}))


def _state(*refs: MountedRef[_Child]) -> MountState:
    return MountState(
        mount_point=_TAB,
        instance_key=(_TAB.name,),
        values=frozendict(),
        objects=refs,
    )


def _texts(notebook: _Tk86Notebook) -> list[tuple[str, object]]:
    return [(child.name, kw.get("text")) for child, kw in notebook.children]


def test_full_rebuild_appends_each_new_tab() -> None:
    notebook = _Tk86Notebook()
    a, b = _Child("a"), _Child("b")
    first = _state(_ref(0, a, "One"), _ref(1, b, "Two"))
    apply_mount_state(notebook, old_state=None, new_state=first)
    assert _texts(notebook) == [("a", "One"), ("b", "Two")]

    reordered = _state(_ref(1, b, "Two"), _ref(0, a, "Uno"))
    apply_mount_state(notebook, old_state=first, new_state=reordered)
    assert _texts(notebook) == [("b", "Two"), ("a", "Uno")]


def test_replay_appends_a_new_tab_at_the_end_and_still_moves_existing_tabs() -> None:
    notebook = _Tk86Notebook()
    a, b, c = _Child("a"), _Child("b"), _Child("c")
    ref_a, ref_b, ref_c = _ref(0, a, "A"), _ref(1, b, "B"), _ref(2, c, "C")
    first = _state(ref_a, ref_b)
    apply_mount_state(notebook, old_state=None, new_state=first)

    builder = OrderedMountStateBuilder.from_state(
        ImmutableOrderedMountState(revision=1, objects=(ref_a, ref_b))
    )
    builder.place(2, ref_c)
    builder.place(0, ref_b)
    ordered = builder.build()
    apply_mount_state(
        notebook,
        old_state=first,
        new_state=_state(*ordered.objects),
        ordered_state=ordered,
    )
    assert _texts(notebook) == [("b", "B"), ("a", "A"), ("c", "C")]
