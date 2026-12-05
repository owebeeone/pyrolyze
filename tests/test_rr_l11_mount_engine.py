"""Release-readiness regressions for the generic mount engine (lane L11).

Each test reproduces a case from the ``ENG`` items of the release-readiness
list on real Tk (withdrawn root) and real PySide6 (offscreen), plus a fake
toolkit where the toolkit cannot show the defect directly.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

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
