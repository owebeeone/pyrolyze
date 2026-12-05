"""Lane L25: ordered mount points pass each child's non-keyed mount values.

Titled Tk notebook tabs (``Notebook.insert(pos, child, text=...)``) and Qt tabs
(``QTabWidget.insertTab(index, widget, label)``) need the mount instance's
values on the ordered place/append call, not just the child.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from typing import Any

import pytest
from frozendict import frozendict

from pyrolyze.backends.model import MountParamSpec, MountPointSpec, MountState, TypeRef
from pyrolyze.backends.mounts import MountedRef, apply_mount_state, resolve_mount_ops


class _Child:
    def __init__(self, name: str) -> None:
        self.name = name

    def __repr__(self) -> str:
        return self.name


class _KeywordParent:
    """Tk-shaped: ``insert(pos, child, **kw)``, ``add(child, **kw)``."""

    def __init__(self) -> None:
        self.children: list[tuple[_Child, dict[str, object]]] = []

    def insert(self, pos: int, child: _Child, **kw: object) -> None:
        self.children.insert(pos, (child, kw))

    def add(self, child: _Child, **kw: object) -> None:
        self.children.append((child, kw))

    def forget(self, child: _Child) -> None:
        self.children = [entry for entry in self.children if entry[0] is not child]


class _PositionalParent:
    """Qt-shaped: ``insertTab(index, widget, label, /)``, ``addTab(widget, label, /)``."""

    def __init__(self) -> None:
        self.children: list[tuple[_Child, tuple[object, ...]]] = []

    def insertTab(self, index: int, widget: _Child, label: str, /) -> None:  # noqa: N802
        self.children.insert(index, (widget, (label,)))

    def addTab(self, widget: _Child, label: str, /) -> None:  # noqa: N802
        self.children.append((widget, (label,)))

    def removeTab_widget(self, widget: _Child) -> None:  # noqa: N802
        self.children = [entry for entry in self.children if entry[0] is not widget]


def _tab_point(
    *,
    place: str,
    append: str,
    detach: str,
    params: tuple[MountParamSpec, ...] = (
        MountParamSpec(name="text", annotation=TypeRef("str"), default_repr="''"),
    ),
) -> MountPointSpec:
    return MountPointSpec(
        name="tab",
        accepted_produced_type=TypeRef(f"{__name__}._Child"),
        params=params,
        max_children=None,
        place_method_name=place,
        append_method_name=append,
        detach_method_name=detach,
    )


def _state(mount_point: MountPointSpec, *children: tuple[Any, dict[str, object]]) -> MountState:
    return MountState(
        mount_point=mount_point,
        instance_key=(mount_point.name,),
        values=frozendict(children[0][1] if children else {}),
        objects=tuple(
            MountedRef(node_id=index, value=child, mount_values=frozendict(values))
            for index, (child, values) in enumerate(children)
        ),
    )


def test_keyword_place_passes_each_childs_values() -> None:
    parent = _KeywordParent()
    mount_point = _tab_point(place="insert", append="add", detach="forget")
    a, b = _Child("a"), _Child("b")
    apply_mount_state(
        parent,
        old_state=None,
        new_state=_state(mount_point, (a, {"text": "A"}), (b, {"text": "B"})),
    )
    assert parent.children == [(a, {"text": "A"}), (b, {"text": "B"})]


def test_changed_values_are_reapplied() -> None:
    parent = _KeywordParent()
    mount_point = _tab_point(place="insert", append="add", detach="forget")
    a = _Child("a")
    first = _state(mount_point, (a, {"text": "A"}))
    apply_mount_state(parent, old_state=None, new_state=first)
    apply_mount_state(parent, old_state=first, new_state=_state(mount_point, (a, {"text": "A2"})))
    assert parent.children == [(a, {"text": "A2"})]


def test_omitted_values_are_not_passed() -> None:
    parent = _KeywordParent()
    mount_point = _tab_point(place="insert", append="add", detach="forget")
    a = _Child("a")
    apply_mount_state(parent, old_state=None, new_state=_state(mount_point, (a, {})))
    assert parent.children == [(a, {})]


def test_positional_only_place_and_append_pass_values_after_the_child() -> None:
    parent = _PositionalParent()
    mount_point = _tab_point(place="insertTab", append="addTab", detach="removeTab_widget")
    ops = resolve_mount_ops(_PositionalParent, mount_point)
    a, b, c = _Child("a"), _Child("b"), _Child("c")
    assert ops.place is not None and ops.append is not None
    ops.append(parent, a, values={"text": "A"})
    ops.place(parent, b, 0, values={"text": "B"})
    assert parent.children == [(b, ("B",)), (a, ("A",))]

    parent = _PositionalParent()
    apply_mount_state(
        parent,
        old_state=None,
        new_state=_state(mount_point, (c, {"text": "C"})),
    )
    assert parent.children == [(c, ("C",))]


def test_positional_gap_is_an_error_naming_the_parameter() -> None:
    parent = _PositionalParent()
    mount_point = _tab_point(
        place="insertTab",
        append="addTab",
        detach="removeTab_widget",
        params=(
            MountParamSpec(name="text", annotation=TypeRef("str"), default_repr="''"),
            MountParamSpec(name="icon", annotation=TypeRef("object"), default_repr="None"),
        ),
    )
    ops = resolve_mount_ops(_PositionalParent, mount_point)
    assert ops.append is not None
    with pytest.raises(ValueError, match=r"'icon'.*'text'"):
        ops.append(parent, _Child("a"), values={"icon": object()})


# ----------------------------------------------------------------------- Tk


@pytest.fixture(scope="module")
def tk_root() -> Iterator[Any]:
    tkinter = pytest.importorskip("tkinter")
    try:
        root = tkinter.Tk()
    except Exception as exc:  # pragma: no cover - depends on the machine
        pytest.skip(f"Tk root unavailable: {exc}")
    root.withdraw()
    yield root
    root.destroy()


def test_tk_notebook_tabs_get_their_titles(tk_root: Any) -> None:
    from tkinter import ttk

    notebook = ttk.Notebook(tk_root)
    mount_point = _tab_point(place="insert", append="add", detach="forget")
    first, second = ttk.Frame(notebook), ttk.Frame(notebook)
    state = _state(mount_point, (first, {"text": "One"}), (second, {"text": "Two"}))
    apply_mount_state(notebook, old_state=None, new_state=state)
    assert [notebook.tab(tab, "text") for tab in notebook.tabs()] == ["One", "Two"]

    renamed = _state(mount_point, (second, {"text": "Two"}), (first, {"text": "Uno"}))
    apply_mount_state(notebook, old_state=state, new_state=renamed)
    assert [notebook.tab(tab, "text") for tab in notebook.tabs()] == ["Two", "Uno"]
    notebook.destroy()


# ----------------------------------------------------------------------- Qt


def test_qt_tab_widget_insert_and_add_tab_take_the_label() -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    widgets = pytest.importorskip("PySide6.QtWidgets")
    _app = widgets.QApplication.instance() or widgets.QApplication([])

    tabs = widgets.QTabWidget()
    mount_point = _tab_point(
        place="insertTab",
        append="addTab",
        detach="removeTab",
        params=(MountParamSpec(name="label", annotation=TypeRef("str"), default_repr="''"),),
    )
    ops = resolve_mount_ops(widgets.QTabWidget, mount_point)
    assert ops.place is not None and ops.append is not None
    ops.append(tabs, widgets.QWidget(), values={"label": "Second"})
    ops.place(tabs, widgets.QWidget(), 0, values={"label": "First"})
    assert [tabs.tabText(index) for index in range(tabs.count())] == ["First", "Second"]
