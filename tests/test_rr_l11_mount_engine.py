"""Release-readiness regressions for the generic mount engine (lane L11).

Each test reproduces a case from the ``ENG`` items of the release-readiness
list on real Tk (withdrawn root) and real PySide6 (offscreen), plus a fake
toolkit where the toolkit cannot show the defect directly.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from dataclasses import dataclass, field
from typing import Any, Iterator

import pytest

from pyrolyze.api import MountDirective, MountSelector, UIElement
from pyrolyze.backends.mountable_engine import MountableEngine
from pyrolyze.testing.hydo import HYDO_MOUNTABLE_SPECS, HydoGridLayout

pytestmark = pytest.mark.requires_backends("pyrolyze_qt6", "pyrolyze_tk")


def E(kind: str, slot: object, *children: object, **props: Any) -> UIElement:
    return UIElement(kind, props, children=children, slot_id=slot)


def M(name: str, child: object, **values: Any) -> MountDirective:
    return MountDirective(selectors=(MountSelector.named(name)(**values),), children=(child,))


# --------------------------------------------------------------------------- Tk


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


@pytest.fixture()
def tk(tk_root: Any) -> Any:
    from pyrolyze_tk.engine import TkinterWidgetEngine
    from pyrolyze_tk.generated_library import TkinterUiLibrary

    return TkinterWidgetEngine(TkinterUiLibrary.WIDGET_SPECS)


def _tk_label(text: str) -> UIElement:
    return E("tkinter_Label", text, text=text)


def _tk_grid_cells(frame: Any) -> dict[tuple[int, int], str]:
    return {
        (int(child.grid_info()["row"]), int(child.grid_info()["column"])): str(child.cget("text"))
        for child in frame.grid_slaves()
    }


# --------------------------------------------------------------------------- Qt


@pytest.fixture(scope="module")
def qapp() -> Any:
    pytest.importorskip("PySide6.QtWidgets")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


@pytest.fixture()
def qt(qapp: Any) -> Any:
    from pyrolyze_qt6.engine import PySide6WidgetEngine
    from pyrolyze_qt6.generated_library import PySide6UiLibrary

    return PySide6WidgetEngine(PySide6UiLibrary.WIDGET_SPECS)


def _qt_button(text: str) -> UIElement:
    return E("QPushButton", text, text=text)


def _qt_grid_cells(layout: Any) -> dict[tuple[int, int], str]:
    return {
        tuple(layout.getItemPosition(index)[:2]): layout.itemAt(index).widget().text()
        for index in range(layout.count())
    }


def _qt_cell(child: UIElement, row: int, column: int) -> MountDirective:
    return M("widget", child, row=row, column=column, rowSpan=1, columnSpan=1)


def test_qt_updates_props_in_a_retained_subtree(qt: Any) -> None:
    label = E("QLabel", "label", text="before")
    layout = E("QVBoxLayout", "layout", label)
    node = qt.mount(E("QWidget", "root", layout))
    try:
        widget = node.widget.layout().itemAt(0).widget()
        label.props["text"] = "after"

        qt.update(node, E("QWidget", "root", layout))

        assert node.widget.layout().itemAt(0).widget() is widget
        assert widget.text() == "after"
    finally:
        qt.unmount(node)


@pytest.mark.parametrize("reuse_layout", [False, True])
def test_qt_restores_live_box_layout_order(qt: Any, reuse_layout: bool) -> None:
    def box(first_text: str) -> UIElement:
        return E("QVBoxLayout", "layout", E("QLabel", "first", text=first_text), E("QLabel", "second", text="second"))

    layout_element = box("first")
    node = qt.mount(E("QWidget", "root", layout_element))
    try:
        layout = node.widget.layout()
        first = layout.itemAt(0).widget()
        second = layout.itemAt(1).widget()
        layout.insertWidget(1, first)
        assert layout.itemAt(0).widget() is second
        next_layout = layout_element if reuse_layout else box("updated")

        qt.update(node, E("QWidget", "root", next_layout))

        assert layout.itemAt(0).widget() is first
        assert layout.itemAt(1).widget() is second
        assert first.text() == ("first" if reuse_layout else "updated")
    finally:
        qt.unmount(node)


# ===================================================================== ENG-2


def test_eng2_tk_grid_cells_swap(tk: Any, tk_root: Any) -> None:
    def tree(a: str, b: str) -> UIElement:
        return E(
            "tkinter_Frame",
            "f",
            M("grid", _tk_label(a), row=0, column=0),
            M("grid", _tk_label(b), row=0, column=1),
            master=tk_root,
        )

    node = tk.mount(tree("A", "B"))
    tk.update(node, tree("B", "A"))
    assert _tk_grid_cells(node.widget) == {(0, 0): "B", (0, 1): "A"}


def test_eng2_tk_grid_row_shifts_left_after_deletion(tk: Any, tk_root: Any) -> None:
    def tree(*names: str) -> UIElement:
        return E(
            "tkinter_Frame",
            "f",
            *(M("grid", _tk_label(name), row=0, column=index) for index, name in enumerate(names)),
            master=tk_root,
        )

    node = tk.mount(tree("A", "B", "C"))
    tk.update(node, tree("B", "C"))
    assert _tk_grid_cells(node.widget) == {(0, 0): "B", (0, 1): "C"}


def test_eng2_qt_grid_cells_swap(qt: Any) -> None:
    def tree(a: str, b: str) -> UIElement:
        return E(
            "QWidget",
            "root",
            E("QGridLayout", "grid", _qt_cell(_qt_button(a), 0, 0), _qt_cell(_qt_button(b), 0, 1)),
        )

    node = qt.mount(tree("A", "B"))
    qt.update(node, tree("B", "A"))
    assert _qt_grid_cells(node.widget.layout()) == {(0, 0): "B", (0, 1): "A"}


def test_eng2_qt_grid_row_shifts_left_after_deletion(qt: Any) -> None:
    def tree(*names: str) -> UIElement:
        return E(
            "QWidget",
            "root",
            E(
                "QGridLayout",
                "grid",
                *(_qt_cell(_qt_button(name), 0, index) for index, name in enumerate(names)),
            ),
        )

    node = qt.mount(tree("A", "B", "C"))
    qt.update(node, tree("B", "C"))
    assert _qt_grid_cells(node.widget.layout()) == {(0, 0): "B", (0, 1): "C"}


def test_eng2_unchanged_single_mounts_are_not_reapplied() -> None:
    engine = MountableEngine(HYDO_MOUNTABLE_SPECS)

    def cell(name: str, row: int, column: int) -> MountDirective:
        return M(
            "cell_widget",
            E("HydoWidget", name, name=name),
            row=row,
            column=column,
            row_span=1,
            column_span=1,
        )

    def tree(*cells: MountDirective) -> UIElement:
        return E("HydoGridLayout", "grid", *cells, name="grid")

    node = engine.mount(tree(cell("a", 0, 0), cell("b", 0, 1)))
    grid = node.mountable
    assert isinstance(grid, HydoGridLayout)
    grid.operations.clear()

    engine.update(node, tree(cell("a", 0, 0), cell("b", 0, 1)))
    assert [op.method for op in grid.operations] == []

    engine.update(node, tree(cell("a", 0, 0), cell("c", 0, 1)))
    assert [op.method for op in grid.operations] == ["set_cell_widget"]


# ===================================================================== ENG-1


def _pack_layout(frame: Any) -> list[tuple[str, str, str, int]]:
    return [
        (
            str(child.cget("text")),
            str(child.pack_info()["side"]),
            str(child.pack_info()["fill"]),
            int(child.pack_info()["expand"]),
        )
        for child in frame.pack_slaves()
    ]


def test_eng1_tk_pack_options_are_per_child(tk: Any, tk_root: Any) -> None:
    node = tk.mount(
        E(
            "tkinter_Frame",
            "f",
            M("pack", _tk_label("header"), side="top", fill="x"),
            M("pack", _tk_label("body"), side="left", fill="both", expand=True),
            master=tk_root,
        )
    )
    assert _pack_layout(node.widget) == [("header", "top", "x", 0), ("body", "left", "both", 1)]


def test_eng1_tk_pack_option_change_is_applied(tk: Any, tk_root: Any) -> None:
    def tree(side: str) -> UIElement:
        return E("tkinter_Frame", "f", M("pack", _tk_label("a"), side=side), master=tk_root)

    node = tk.mount(tree("left"))
    tk.update(node, tree("right"))
    assert [side for _text, side, _fill, _expand in _pack_layout(node.widget)] == ["right"]


def test_eng1_tk_pack_children_keep_order_and_options_across_updates(tk: Any, tk_root: Any) -> None:
    def tree(*children: tuple[str, str]) -> UIElement:
        return E(
            "tkinter_Frame",
            "f",
            *(M("pack", _tk_label(text), side=side) for text, side in children),
            master=tk_root,
        )

    node = tk.mount(tree(("a", "top"), ("b", "left"), ("c", "top")))
    tk.update(node, tree(("c", "top"), ("a", "bottom"), ("b", "left")))
    assert [(text, side) for text, side, _fill, _expand in _pack_layout(node.widget)] == [
        ("c", "top"),
        ("a", "bottom"),
        ("b", "left"),
    ]
    tk.update(node, tree(("a", "bottom")))
    assert [(text, side) for text, side, _fill, _expand in _pack_layout(node.widget)] == [("a", "bottom")]


def test_eng1_tk_grid_app_example_second_frame_fills_and_expands() -> None:
    pytest.importorskip("tkinter")
    from pathlib import Path
    from runpy import run_path

    runner = Path(__file__).resolve().parents[1] / "examples" / "run_grid_app_tkinter.py"
    host, ctx = run_path(str(runner))["build_app_host"]()
    try:
        header_frame, grid_frame = host.root_widget.pack_slaves()
        header_info = header_frame.pack_info()
        grid_info = grid_frame.pack_info()
        assert (str(header_info["fill"]), int(header_info["expand"])) == ("x", 0)
        assert (str(grid_info["fill"]), int(grid_info["expand"])) == ("both", 1)
    finally:
        ctx.close_app_contexts()
        host.close()


# ===================================================================== ENG-3


def test_eng3_tk_create_only_remount_inside_grid_cell(tk: Any, tk_root: Any) -> None:
    import tkinter

    variable = tkinter.StringVar(tk_root, "a")

    def tree(value: str) -> UIElement:
        return E(
            "tkinter_Frame",
            "f",
            M("grid", E("tkinter_OptionMenu", "om", variable=variable, value=value), row=0, column=0),
            master=tk_root,
        )

    node = tk.mount(tree("a"))
    first = node.widget.grid_slaves()[0]
    tk.update(node, tree("b"))
    (menu,) = node.widget.grid_slaves()
    assert menu is not first
    assert not first.winfo_exists()
    assert (int(menu.grid_info()["row"]), int(menu.grid_info()["column"])) == (0, 0)


def test_eng3_tk_container_replaced_in_place_then_identical_rerender(tk: Any, tk_root: Any) -> None:
    def tree(kind: str) -> UIElement:
        return E(
            "tkinter_Frame",
            "f",
            E(kind, "panel", M("grid", _tk_label("x"), row=0, column=0)),
            master=tk_root,
        )

    node = tk.mount(tree("tkinter_Frame"))
    tk.update(node, tree("tkinter_LabelFrame"))
    tk.update(node, tree("tkinter_LabelFrame"))
    (panel,) = node.widget.pack_slaves()
    assert panel.winfo_class() == "Labelframe"
    assert [str(label.cget("text")) for label in panel.grid_slaves()] == ["x"]


def test_eng3_qt_container_flips_keep_clicks_and_callbacks(qt: Any, qapp: Any) -> None:
    clicks: list[str] = []
    names = ("a", "b", "c", "d")

    def tree(kind: str) -> UIElement:
        return E(
            "QWidget",
            "root",
            E(
                "QVBoxLayout",
                "outer",
                E(
                    kind,
                    "box",
                    E(
                        "QVBoxLayout",
                        "inner",
                        *(
                            E("QPushButton", name, text=name, on_clicked=lambda _checked=False, n=name: clicks.append(n))
                            for name in names
                        ),
                    ),
                ),
            ),
        )

    node = qt.mount(tree("QGroupBox"))
    flips = 60
    for index in range(flips):
        qt.update(node, tree("QFrame" if index % 2 == 0 else "QGroupBox"))
        qapp.processEvents()
        box = node.widget.layout().itemAt(0).widget()
        buttons = [box.layout().itemAt(i).widget() for i in range(box.layout().count())]
        assert [button.text() for button in buttons] == list(names)
        for button in buttons:
            button.click()
    assert len(clicks) == flips * len(names)
    engine = qt._engine
    # QT-2 gave the live container (QGroupBox/QFrame) events of its own, so it
    # may hold one bookkeeping entry; nothing from the flipped-away containers
    # or their old buttons may remain.
    tracked_widgets = {key if isinstance(key, int) else key[0] for key in engine._event_callbacks}
    connected_widgets = {widget_id for widget_id, _event in engine._connected_events}
    assert len(tracked_widgets) <= len(names) + 1
    assert len(connected_widgets) <= len(names) + 1


# ===================================================================== ENG-4


def test_eng4_qt_tab_widget_corner_widget_without_corner(qt: Any) -> None:
    node = qt.mount(E("QTabWidget", "tabs", M("corner_widget", _qt_button("+"))))
    corner = node.widget.cornerWidget()
    assert corner is not None and corner.text() == "+"


def test_eng4_qt_tab_widget_plain_child_becomes_a_tab(qt: Any) -> None:
    # QT-5 made `tab` the QTabWidget default child mount, so a plain child is a
    # page rather than the corner widget; the corner placeholder is never passed.
    node = qt.mount(E("QTabWidget", "tabs", _qt_button("+")))
    assert node.widget.count() == 1
    assert node.widget.widget(0).text() == "+"
    assert node.widget.cornerWidget() is None


class _CornerHost:
    def __init__(self) -> None:
        self.calls: list[tuple[object, ...]] = []

    def set_corner(self, widget: object, corner: object = "default-corner") -> None:
        self.calls.append((widget, corner))


class _CornerChild:
    pass


@pytest.mark.parametrize("default_repr", ["...", "Qt.Corner.TopRightCorner"])
def test_eng4_placeholder_keyed_default_is_omitted_from_the_call(default_repr: str) -> None:
    from frozendict import frozendict

    from pyrolyze.backends.model import (
        ChildPolicy,
        MountParamSpec,
        MountPointSpec,
        TypeRef,
        UiWidgetSpec,
    )

    module = __name__
    specs = {
        "Host": UiWidgetSpec(
            kind="Host",
            mounted_type_name=f"{module}._CornerHost",
            constructor_params=frozendict(),
            props=frozendict(),
            methods=frozendict(),
            child_policy=ChildPolicy.SINGLE,
            mount_points=frozendict(
                {
                    "corner": MountPointSpec(
                        name="corner",
                        accepted_produced_type=TypeRef(f"{module}._CornerChild"),
                        params=(
                            MountParamSpec(
                                name="corner",
                                annotation=TypeRef("object"),
                                keyed=True,
                                default_repr=default_repr,
                            ),
                        ),
                        max_children=1,
                        apply_method_name="set_corner",
                    )
                }
            ),
            default_attach_mount_point_names=("corner",),
        ),
        "Child": UiWidgetSpec(
            kind="Child",
            mounted_type_name=f"{module}._CornerChild",
            constructor_params=frozendict(),
            props=frozendict(),
            methods=frozendict(),
            child_policy=ChildPolicy.NONE,
        ),
    }
    engine = MountableEngine(specs)
    node = engine.mount(E("Host", "host", E("Child", "child")))
    (child_node,) = node.child_nodes
    assert node.mountable.calls == [(child_node.mountable, "default-corner")]


# ===================================================================== ENG-7


def test_eng7_tk_checkbutton_rerender_restores_rejected_user_toggle(tk: Any, tk_root: Any) -> None:
    def tree() -> UIElement:
        return E("tkinter_Frame", "f", E("ttk_Checkbutton", "check", text="on", checked=False), master=tk_root)

    node = tk.mount(tree())
    (check,) = node.widget.pack_slaves()
    check.invoke()
    assert check.get_checked() is True
    tk.update(node, tree())
    assert check.get_checked() is False


def test_eng7_tk_entry_rerender_restores_rejected_user_text(tk: Any, tk_root: Any) -> None:
    def tree() -> UIElement:
        return E("tkinter_Frame", "f", E("ttk_Entry", "entry", text="12"), master=tk_root)

    node = tk.mount(tree())
    (entry,) = node.widget.pack_slaves()
    entry.insert("end", "x")
    tk.update(node, tree())
    assert entry.get() == "12"


@dataclass
class _ValueBox:
    value: int = 0
    label: str = ""
    sets: list[tuple[str, object]] = field(default_factory=list)

    def set_value(self, value: int) -> None:
        self.sets.append(("value", value))
        self.value = value

    def get_value(self) -> int:
        return self.value

    def set_label(self, value: str) -> None:
        self.sets.append(("label", value))
        self.label = value

    def get_label(self) -> str:
        return self.label


def _value_box_specs(*, events: Any = None) -> dict[str, Any]:
    from frozendict import frozendict

    from pyrolyze.backends.model import AccessorKind, ChildPolicy, PropMode, TypeRef, UiPropSpec, UiWidgetSpec

    def prop(name: str, getter_kind: AccessorKind) -> UiPropSpec:
        return UiPropSpec(
            name=name,
            annotation=TypeRef("object"),
            mode=PropMode.CREATE_UPDATE,
            setter_kind=AccessorKind.METHOD,
            setter_name=f"set_{name}",
            getter_kind=getter_kind,
            getter_name=f"get_{name}",
        )

    return {
        "ValueBox": UiWidgetSpec(
            kind="ValueBox",
            mounted_type_name=f"{__name__}._ValueBox",
            constructor_params=frozendict(),
            props=frozendict({"value": prop("value", AccessorKind.METHOD), "label": prop("label", AccessorKind.METHOD)}),
            methods=frozendict(),
            child_policy=ChildPolicy.NONE,
            events=frozendict(events or {}),
        )
    }


def _read_method_getter(mountable: object, spec: Any, name: str) -> object:
    return getattr(mountable, spec.props[name].getter_name)()


def test_eng7_value_props_are_compared_against_the_live_getter() -> None:
    engine = MountableEngine(_value_box_specs(), read_current_prop_value=_read_method_getter)
    node = engine.mount(E("ValueBox", "box", value=1, label="a"))
    box = node.mountable
    box.sets.clear()

    engine.update(node, E("ValueBox", "box", value=1, label="a"))
    assert box.sets == []

    box.value = 5  # the user edits the widget; the app keeps value=1
    engine.update(node, E("ValueBox", "box", value=1, label="a"))
    assert box.sets == [("value", 1)]
    assert box.value == 1


def test_eng7_is_value_prop_hook_limits_live_comparison() -> None:
    engine = MountableEngine(
        _value_box_specs(),
        read_current_prop_value=_read_method_getter,
        is_value_prop=lambda _mountable, _spec, prop: prop.name == "value",
    )
    node = engine.mount(E("ValueBox", "box", value=1, label="a"))
    box = node.mountable
    box.sets.clear()
    box.value = 5
    box.label = "edited"
    engine.update(node, E("ValueBox", "box", value=1, label="a"))
    assert box.sets == [("value", 1)]
    assert box.label == "edited"


def _value_only(_mountable: object, _spec: Any, prop: Any) -> bool:
    return prop.name == "value"


def test_reassert_value_props_writes_back_a_diverged_value_and_leaves_an_equal_one() -> None:
    engine = MountableEngine(
        _value_box_specs(),
        read_current_prop_value=_read_method_getter,
        is_value_prop=_value_only,
    )
    node = engine.mount(E("ValueBox", "box", value=1, label="a"))
    box = node.mountable
    box.sets.clear()

    engine.reassert_value_props(box)
    assert box.sets == []

    box.value = 5  # the user edits the widget; no update follows
    box.label = "edited"  # not a value prop, so it is left alone
    engine.reassert_value_props(box)
    assert box.sets == [("value", 1)]
    assert box.value == 1
    assert box.label == "edited"


def test_reassert_value_props_uses_the_effective_props_of_the_last_update() -> None:
    engine = MountableEngine(
        _value_box_specs(),
        read_current_prop_value=_read_method_getter,
        is_value_prop=_value_only,
    )
    node = engine.mount(E("ValueBox", "box", value=1, label="a"))
    engine.update(node, E("ValueBox", "box", value=7, label="a"))
    box = node.mountable
    box.sets.clear()

    engine.reassert_value_props(box)
    assert box.sets == []
    box.value = 5
    engine.reassert_value_props(box)
    assert box.sets == [("value", 7)]


def test_reassert_value_props_ignores_a_forgotten_or_unknown_mountable() -> None:
    engine = MountableEngine(
        _value_box_specs(),
        read_current_prop_value=_read_method_getter,
        is_value_prop=_value_only,
    )
    node = engine.mount(E("ValueBox", "box", value=1, label="a"))
    box = node.mountable
    box.sets.clear()
    box.value = 5

    engine.forget_events(box)
    engine.reassert_value_props(box)
    engine.reassert_value_props(_ValueBox())
    assert box.sets == []


def _value_box_event_specs() -> dict[str, Any]:
    from pyrolyze.backends.model import EventPayloadPolicy, UiEventSpec

    return _value_box_specs(
        events={
            "on_change": UiEventSpec(
                name="on_change",
                signal_name="changed",
                payload_policy=EventPayloadPolicy.FIRST_ARG,
            )
        }
    )


def test_after_event_dispatch_is_called_with_the_mountable_after_the_handler_returns() -> None:
    order: list[object] = []
    dispatchers: dict[str, Any] = {}

    def connect(_mountable: object, event_spec: Any, dispatch: Any) -> None:
        dispatchers[event_spec.name] = dispatch

    engine = MountableEngine(
        _value_box_event_specs(),
        read_current_prop_value=_read_method_getter,
        connect_event_signal=connect,
        after_event_dispatch=lambda mountable: order.append(("after", mountable)),
    )
    node = engine.mount(
        E("ValueBox", "box", value=1, label="a", on_change=lambda value: order.append(("handler", value)))
    )

    dispatchers["on_change"](5)
    assert order == [("handler", 5), ("after", node.mountable)]


def test_after_event_dispatch_is_not_called_without_a_handler() -> None:
    calls: list[object] = []
    dispatchers: dict[str, Any] = {}

    def connect(_mountable: object, event_spec: Any, dispatch: Any) -> None:
        dispatchers[event_spec.name] = dispatch

    engine = MountableEngine(
        _value_box_event_specs(),
        connect_event_signal=connect,
        after_event_dispatch=calls.append,
    )
    node = engine.mount(E("ValueBox", "box", value=1, label="a", on_change=lambda _value: None))
    engine.update(node, E("ValueBox", "box", value=1, label="a", on_change=None))

    dispatchers["on_change"](5)
    assert calls == []


def test_reassert_value_props_follows_a_remounted_node() -> None:
    from dataclasses import replace

    from frozendict import frozendict

    from pyrolyze.backends.model import PropMode

    specs = _value_box_specs()
    spec = specs["ValueBox"]
    label = replace(spec.props["label"], mode=PropMode.CREATE_ONLY_REMOUNT)
    specs["ValueBox"] = replace(spec, props=frozendict({**spec.props, "label": label}))
    engine = MountableEngine(specs, read_current_prop_value=_read_method_getter, is_value_prop=_value_only)
    node = engine.mount(E("ValueBox", "box", value=1, label="a"))
    old_box = node.mountable
    engine.update(node, E("ValueBox", "box", value=2, label="b"))
    new_box = node.mountable
    assert new_box is not old_box
    new_box.sets.clear()
    old_box.sets.clear()

    new_box.value = 9
    engine.reassert_value_props(new_box)
    assert new_box.sets == [("value", 2)]
    old_box.value = 9
    engine.reassert_value_props(old_box)
    assert old_box.sets == []


# ===================================================================== ENG-8


class _ShapeChild:
    pass


class _ShapeParent:
    def __init__(self) -> None:
        self.calls: list[tuple[tuple[object, ...], dict[str, object]]] = []

    def set_child_first(self, widget: object, corner: object = None) -> None:
        self.calls.append(((widget, corner), {}))

    def set_raising(self, widget: object, corner: object = None) -> None:
        self.calls.append(((widget, corner), {}))
        raise TypeError("raised inside set_raising")

    def set_any(self, *args: object, **kwargs: object) -> None:
        self.calls.append((args, kwargs))


def _shape_state(method_name: str, *, call_shape: Any = None, values: dict[str, object] | None = None) -> Any:
    from frozendict import frozendict

    from pyrolyze.backends.model import MountParamSpec, MountPointSpec, MountState, TypeRef
    from pyrolyze.backends.mounts import MountedRef

    extra = {} if call_shape is None else {"apply_call_shape": call_shape}
    mount_point = MountPointSpec(
        name=f"mp_{method_name}",
        accepted_produced_type=TypeRef(f"{__name__}._ShapeChild"),
        params=(
            MountParamSpec(name="corner", annotation=TypeRef("object"), keyed=True),
            MountParamSpec(name="span", annotation=TypeRef("int"), default_repr="1"),
        ),
        max_children=1,
        apply_method_name=method_name,
        **extra,
    )
    child = _ShapeChild()
    values = {"corner": "top"} if values is None else values
    return (
        MountState(
            mount_point=mount_point,
            instance_key=mount_point.instance_key(values),
            values=frozendict(values),
            objects=(MountedRef(node_id="child", value=child),),
        ),
        child,
    )


def test_eng8_call_shape_comes_from_the_signature_not_trial_and_error() -> None:
    from pyrolyze.backends.mounts import apply_mount_state

    parent = _ShapeParent()
    state, child = _shape_state("set_child_first")
    apply_mount_state(parent, old_state=None, new_state=state)
    assert parent.calls == [((child, "top"), {})]


def test_eng8_error_raised_inside_the_mount_method_is_not_retried() -> None:
    from pyrolyze.backends.mounts import apply_mount_state

    parent = _ShapeParent()
    state, _child = _shape_state("set_raising")
    with pytest.raises(TypeError, match="raised inside set_raising"):
        apply_mount_state(parent, old_state=None, new_state=state)
    assert len(parent.calls) == 1


def test_eng8_recorded_call_shape_is_used() -> None:
    from pyrolyze.backends.model import MountCallShape
    from pyrolyze.backends.mounts import apply_mount_state

    parent = _ShapeParent()
    state, child = _shape_state(
        "set_any",
        call_shape=MountCallShape(child_first=True, keyword_values=False),
        values={"corner": "top", "span": 2},
    )
    apply_mount_state(parent, old_state=None, new_state=state)
    assert parent.calls == [((child, "top", 2), {})]


def test_eng8_missing_declared_mount_method_is_named_at_resolve_time() -> None:
    from pyrolyze.backends.mounts import resolve_mount_ops

    state, _child = _shape_state("set_missing")
    with pytest.raises(AttributeError, match=r"_ShapeParent.*mp_set_missing.*set_missing"):
        resolve_mount_ops(_ShapeParent, state.mount_point)


def test_retained_uielement_subtrees_reassert_live_value_props(qt: Any) -> None:
    from PySide6.QtWidgets import QLabel, QLineEdit

    def make_row(index: int, text: str) -> UIElement:
        return E(
            "QFrame",
            f"frame:{index}",
            M(
                "layout",
                E(
                    "QHBoxLayout",
                    f"hbox:{index}",
                    M("widget", E("QLabel", f"lbl:{index}", text=text, objectName=f"lbl:{index}")),
                ),
            ),
        )

    rows = [make_row(i, f"row-{i}-v1") for i in range(20)]
    editor_el = E("QLineEdit", "editor", text="kept", objectName="editor")

    def make_tree(current_rows: list[UIElement]) -> UIElement:
        children = [*(M("widget", r) for r in current_rows), M("widget", editor_el)]
        return E("QWidget", "root", M("layout", E("QVBoxLayout", "vbox", *children)))

    node = qt.mount(make_tree(rows))
    try:
        root_widget = node.widget
        lbl7 = root_widget.findChild(QLabel, "lbl:7")
        lbl0 = root_widget.findChild(QLabel, "lbl:0")
        editor = root_widget.findChild(QLineEdit, "editor")
        assert lbl7.text() == "row-7-v1" and editor.text() == "kept"

        # Simulate live user edit on an unchanged UIElement subtree
        editor.setText("user-diverged")
        assert editor.text() == "user-diverged"

        next_rows = list(rows)
        next_rows[7] = make_row(7, "row-7-v2")
        qt.update(node, make_tree(next_rows))

        assert lbl7.text() == "row-7-v2"
        assert root_widget.findChild(QLabel, "lbl:7") is lbl7
        assert root_widget.findChild(QLabel, "lbl:0") is lbl0
        assert root_widget.findChild(QLineEdit, "editor") is editor
        # Live value prop on unchanged UIElement must still be reasserted
        assert editor.text() == "kept"
    finally:
        qt.unmount(node)


def test_in_place_child_remount_reapplies_parent_mount_states(qt: Any) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QSplitter

    # QSplitter orientation in constructor vs remount/replacement of child kind
    tree1 = E(
        "QWidget",
        "root",
        M(
            "layout",
            E(
                "QVBoxLayout",
                "vbox",
                M("widget", E("QLabel", "slot-a", text="as-label", objectName="slot-a")),
                M("widget", E("QLabel", "slot-b", text="stay", objectName="slot-b")),
            ),
        ),
    )
    node = qt.mount(tree1)
    try:
        # Replace slot-a's widget kind in place (remounts node.mountable!) while keeping slot-b identical
        slot_b_el = tree1.children[0].children[0].children[1].children[0]
        tree2 = E(
            "QWidget",
            "root",
            M(
                "layout",
                E(
                    "QVBoxLayout",
                    "vbox",
                    M("widget", E("QPushButton", "slot-a", text="as-button", objectName="slot-a")),
                    M("widget", slot_b_el),
                ),
            ),
        )
        qt.update(node, tree2)
        layout = node.widget.layout()
        assert layout.count() == 2
        assert type(layout.itemAt(0).widget()).__name__ == "QPushButton"
        assert layout.itemAt(0).widget().text() == "as-button"
        assert layout.itemAt(1).widget().text() == "stay"
    finally:
        qt.unmount(node)


def test_incremental_container_update_skips_unchanged_sibling_mount_resolution(
    qt: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from PySide6.QtWidgets import QLabel, QLineEdit

    rows = [E("QLabel", f"row:{i}", text=f"r{i}-v1", objectName=f"row:{i}") for i in range(40)]
    editor_el = E("QLineEdit", "editor", text="kept", objectName="editor")

    def make_tree(current_rows: list[UIElement], *, spacing: int = 0) -> UIElement:
        return E(
            "QWidget",
            "root",
            E("QVBoxLayout", "vbox", *current_rows, editor_el, spacing=spacing),
        )

    node = qt.mount(make_tree(rows))
    try:
        root_widget = node.widget
        lbl17 = root_widget.findChild(QLabel, "row:17")
        lbl0 = root_widget.findChild(QLabel, "row:0")
        editor = root_widget.findChild(QLineEdit, "editor")
        assert lbl17.text() == "r17-v1" and editor.text() == "kept"

        editor.setText("user-edit")
        assert editor.text() == "user-edit"

        resolved_children: list[Any] = []
        mount_state_rebuilds: list[object] = []
        engine = qt._engine
        orig_resolve = type(engine)._resolve_child_mount
        orig_build = type(engine)._build_mount_states_from_attachments

        def count_resolve(self_eng: Any, parent_spec: Any, child: UIElement, selectors: Any) -> Any:
            resolved_children.append(child.slot_id)
            return orig_resolve(self_eng, parent_spec, child, selectors)

        def count_build(self_eng: Any, attachments: Any) -> Any:
            mount_state_rebuilds.append(attachments)
            return orig_build(self_eng, attachments)

        monkeypatch.setattr(type(engine), "_resolve_child_mount", count_resolve)
        monkeypatch.setattr(type(engine), "_build_mount_states_from_attachments", count_build)

        # 1. Update 1 of 41 children: only the dirty spine (vbox + row:17) resolves mounts.
        next_rows = list(rows)
        next_rows[17] = E("QLabel", "row:17", text="r17-v2", objectName="row:17")
        qt.update(node, make_tree(next_rows))

        assert lbl17.text() == "r17-v2"
        assert root_widget.findChild(QLabel, "row:17") is lbl17
        assert root_widget.findChild(QLabel, "row:0") is lbl0
        assert root_widget.findChild(QLineEdit, "editor") is editor
        assert editor.text() == "kept"
        assert resolved_children == ["vbox", "row:17"]
        assert mount_state_rebuilds == []

        # 2. Update only a container prop while keeping all 41 children identical.
        resolved_children.clear()
        editor.setText("user-edit-2")
        qt.update(node, make_tree(next_rows, spacing=6))
        assert root_widget.layout().spacing() == 6
        assert editor.text() == "kept"
        assert resolved_children == ["vbox"]
        assert mount_state_rebuilds == []
    finally:
        qt.unmount(node)


def test_incremental_grid_directive_update_handles_prop_move_and_remount(
    qt: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from PySide6.QtWidgets import QLabel, QPushButton

    cells = [
        _qt_cell(E("QLabel", f"cell:{i}", text=f"c{i}-v1", objectName=f"cell:{i}"), i // 4, i % 4)
        for i in range(12)
    ]

    def make_tree(current_cells: list[MountDirective]) -> UIElement:
        return E("QWidget", "root", E("QGridLayout", "grid", *current_cells))

    node = qt.mount(make_tree(cells))
    try:
        root_widget = node.widget
        layout = root_widget.layout()
        lbl5 = root_widget.findChild(QLabel, "cell:5")
        assert lbl5.text() == "c5-v1"

        resolved_children: list[Any] = []
        mount_state_rebuilds: list[object] = []
        engine = qt._engine
        orig_resolve = type(engine)._resolve_child_mount
        orig_build = type(engine)._build_mount_states_from_attachments

        def count_resolve(self_eng: Any, parent_spec: Any, child: UIElement, selectors: Any) -> Any:
            resolved_children.append(child.slot_id)
            return orig_resolve(self_eng, parent_spec, child, selectors)

        def count_build(self_eng: Any, attachments: Any) -> Any:
            mount_state_rebuilds.append(attachments)
            return orig_build(self_eng, attachments)

        monkeypatch.setattr(type(engine), "_resolve_child_mount", count_resolve)
        monkeypatch.setattr(type(engine), "_build_mount_states_from_attachments", count_build)

        # 1. Update cell:5 text without rebuilding the layout's mount states.
        cells_v2 = list(cells)
        cells_v2[5] = _qt_cell(E("QLabel", "cell:5", text="c5-v2", objectName="cell:5"), 1, 1)
        qt.update(node, make_tree(cells_v2))
        assert lbl5.text() == "c5-v2"
        assert root_widget.findChild(QLabel, "cell:5") is lbl5
        assert resolved_children == ["grid", "cell:5"]
        assert mount_state_rebuilds == []

        # 2. Move cell:11 to a new grid coordinate while keeping its inner UIElement identical.
        resolved_children.clear()
        cells_v3 = list(cells_v2)
        same_inner = cells_v2[11].children[0]
        cells_v3[11] = _qt_cell(same_inner, 4, 0)
        qt.update(node, make_tree(cells_v3))
        assert resolved_children == ["grid", "cell:11"]
        assert len(mount_state_rebuilds) == 1
        assert _qt_grid_cells(layout)[(4, 0)] == "c11-v1"

        # 3. Replace cell:2 kind in place (QLabel -> QPushButton) with same slot_id: reapplies layout.
        resolved_children.clear()
        mount_state_rebuilds.clear()
        cells_v4 = list(cells_v3)
        cells_v4[2] = _qt_cell(
            E("QPushButton", "cell:2", text="btn-2", objectName="cell:2"), 0, 2
        )
        qt.update(node, make_tree(cells_v4))
        assert resolved_children == ["grid", "cell:2"]
        assert len(mount_state_rebuilds) == 1
        btn2 = root_widget.findChild(QPushButton, "cell:2")
        assert btn2 is not None and btn2.text() == "btn-2"
        assert _qt_grid_cells(layout)[(0, 2)] == "btn-2"
    finally:
        qt.unmount(node)


def test_incremental_container_update_falls_back_cleanly_on_reorder_and_invalid_child(
    qt: Any,
) -> None:
    from PySide6.QtWidgets import QLabel

    a = E("QLabel", "a", text="A", objectName="a")
    b = E("QLabel", "b", text="B", objectName="b")
    c = E("QLabel", "c", text="C", objectName="c")

    def make_tree(*children: UIElement) -> UIElement:
        return E("QWidget", "root", E("QVBoxLayout", "vbox", *children))

    node = qt.mount(make_tree(a, b, c))
    try:
        layout = node.widget.layout()
        lbl_a = node.widget.findChild(QLabel, "a")
        lbl_b = node.widget.findChild(QLabel, "b")

        # Swap two keyed siblings: must fall back and preserve widget identities in new order.
        qt.update(node, make_tree(b, a, c))
        assert [layout.itemAt(i).widget().text() for i in range(layout.count())] == ["B", "A", "C"]
        assert layout.itemAt(0).widget() is lbl_b
        assert layout.itemAt(1).widget() is lbl_a

        # Invalid child kind must fail before mutating the other siblings.
        with pytest.raises(ValueError):
            qt.update(node, make_tree(b, E("QLabel", "a", text="A-changed", objectName="a"), E("QAction", "c")))
        assert lbl_a.text() == "A"
    finally:
        qt.unmount(node)
