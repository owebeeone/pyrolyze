"""QT-5 (generator half): tab, toolbar and splitter child mounts; placeholder defaults."""

from __future__ import annotations

from dataclasses import replace
import importlib
from pathlib import Path
import sys

import pytest
from frozendict import frozendict

pytest.importorskip("PySide6")
pytest.importorskip("pyrolyze_qt6")

from pyrolyze.api import UIElement
from pyrolyze.backends.model import MountPointSpec, TypeRef, UiWidgetLearning
from pyrolyze.backends.mounts import resolve_mount_ops
from pyrolyze_tools.generate_grouped_native_library import write_grouped_library
from pyrolyze_tools.generate_semantic_library import (
    DiscoveredMountPoint,
    DiscoveredWidgetClass,
    _infer_default_attach_mount_point_names,
    _infer_default_child_mount_point_name,
    apply_learnings,
    discover_widget_classes,
    load_learnings,
)

_ADAPTERS = '''
from PySide6.QtWidgets import QSplitter, QTabWidget, QToolBar


class SplitterMount(QSplitter):
    def removeWidget(self, widget):
        widget.hide()
        widget.setParent(None)


class ToolBarMount(QToolBar):
    def removeWidget(self, widget):
        for action in self.actions():
            if self.widgetForAction(action) is widget:
                self.removeAction(action)
        widget.setParent(None)


class TabMount(QTabWidget):
    def addTab(self, widget):
        return super().addTab(widget, widget.windowTitle())

    def insertTab(self, index, widget):
        return super().insertTab(index, widget, widget.windowTitle())

    def removeTab(self, widget):
        super().removeTab(self.indexOf(widget))
'''

_ADAPTED = {"QSplitter": "SplitterMount", "QToolBar": "ToolBarMount", "QTabWidget": "TabMount"}


@pytest.fixture(scope="module")
def qt_widgets() -> list[DiscoveredWidgetClass]:
    return discover_widget_classes("PySide6")


def _by_class(widgets: list[DiscoveredWidgetClass]) -> dict[str, DiscoveredWidgetClass]:
    return {widget.class_name: widget for widget in widgets if widget.module_name == "PySide6.QtWidgets"}


def _spec(mount_point: DiscoveredMountPoint) -> MountPointSpec:
    return MountPointSpec(
        name=mount_point.name,
        accepted_produced_type=TypeRef(mount_point.accepted_type_name),
        max_children=mount_point.max_children,
        apply_method_name=mount_point.apply_method_name,
        sync_method_name=mount_point.sync_method_name,
        place_method_name=mount_point.place_method_name,
        append_method_name=mount_point.append_method_name,
        detach_method_name=mount_point.detach_method_name,
        replay_kind=mount_point.replay_kind,
    )


def _mounted_type(widget: DiscoveredWidgetClass) -> type:
    name = widget.mounted_type_name or f"{widget.module_name}.{widget.class_name}"
    module_name, _, attribute = name.rpartition(".")
    return getattr(importlib.import_module(module_name), attribute)


def test_every_generated_ordered_mount_has_usable_ops(qt_widgets: list[DiscoveredWidgetClass]) -> None:
    unusable = []
    for widget in apply_learnings(qt_widgets, load_learnings("PySide6")):
        mounted_type = _mounted_type(widget)
        for mount_point in widget.mount_points:
            if mount_point.max_children == 1:
                continue
            for name in (mount_point.place_method_name, mount_point.append_method_name,
                         mount_point.detach_method_name):
                if name is not None and not hasattr(mounted_type, name):
                    unusable.append(f"{widget.class_name}.{mount_point.name}: {name}")
            ops = resolve_mount_ops(mounted_type, _spec(mount_point))
            if ops.detach is None or (ops.place is None and ops.place_before is None and ops.append is None):
                unusable.append(f"{widget.class_name}.{mount_point.name}: no replay ops")
    assert unusable == []


def test_toolbar_insert_widget_is_not_an_index_placement(qt_widgets: list[DiscoveredWidgetClass]) -> None:
    # QToolBar.insertWidget(before: QAction, widget) cannot take an index.
    for widget in apply_learnings(qt_widgets, load_learnings("PySide6")):
        if widget.class_name == "QToolBar":
            assert all(mount_point.place_method_name != "insertWidget" for mount_point in widget.mount_points)


def test_keyed_placeholder_defaults_never_make_a_default_attach(qt_widgets: list[DiscoveredWidgetClass]) -> None:
    widgets = _by_class(apply_learnings(qt_widgets, load_learnings("PySide6")))
    assert "corner_widget" not in _infer_default_attach_mount_point_names("PySide6", widgets["QTabWidget"].mount_points)
    for widget in widgets.values():
        attachable = set(_infer_default_attach_mount_point_names("PySide6", widget.mount_points))
        for mount_point in widget.mount_points:
            if any(param.name in mount_point.keyed_param_names and param.default_source == "..."
                   for param in mount_point.params):
                assert mount_point.name not in attachable, (widget.class_name, mount_point.name)


@pytest.fixture
def adapted_catalog(qt_widgets: list[DiscoveredWidgetClass], tmp_path: Path,
                    monkeypatch: pytest.MonkeyPatch) -> dict[str, object]:
    (tmp_path / "rr_l12_qt_adapters.py").write_text(_ADAPTERS)
    monkeypatch.syspath_prepend(str(tmp_path))
    learnings = dict(load_learnings("PySide6"))
    for class_name, adapter in _ADAPTED.items():
        learnings[class_name] = replace(learnings.get(class_name, UiWidgetLearning()),
                                        mounted_type_name=f"rr_l12_qt_adapters.{adapter}")
    wanted = {*_ADAPTED, "QWidget", "QPushButton"}
    widgets = [widget for widget in apply_learnings(qt_widgets, frozendict(learnings))
               if widget.module_name == "PySide6.QtWidgets" and widget.class_name in wanted]
    write_grouped_library("PySide6", widgets, families={widget.public_name: "fixture" for widget in widgets},
                          maximum_kinds=8, output_dir=tmp_path / "qt5_fixture_catalog")
    from pyrolyze import import_hook

    if not any(isinstance(finder, import_hook.PyRolyzeFinder) for finder in sys.meta_path):
        monkeypatch.setattr(sys, "meta_path", list(sys.meta_path))
        monkeypatch.setattr(import_hook, "_INSTALLED_FINDER", import_hook._INSTALLED_FINDER)
        import_hook.install_startup_import_hook()
    index = importlib.import_module("qt5_fixture_catalog.index")
    specs = {
        kind: getattr(importlib.import_module(f"qt5_fixture_catalog.{entry.module_name}"),
                      entry.class_name).WIDGET_SPECS[kind]
        for kind, entry in index.ENTRIES.items()
    }
    yield {"specs": specs, "widgets": _by_class(widgets)}
    for name in [name for name in sys.modules if name.startswith(("qt5_fixture_catalog", "rr_l12_qt_adapters"))]:
        monkeypatch.delitem(sys.modules, name)


def test_adapter_mounted_types_supply_tab_toolbar_and_splitter_ops(adapted_catalog: dict[str, object]) -> None:
    widgets = adapted_catalog["widgets"]
    mounts = {name: {mount_point.name: mount_point for mount_point in widgets[name].mount_points}
              for name in _ADAPTED}
    assert mounts["QTabWidget"]["tab"].place_method_name == "insertTab"
    assert mounts["QTabWidget"]["tab"].detach_method_name == "removeTab"
    assert _infer_default_child_mount_point_name("PySide6", widgets["QTabWidget"].mount_points) == "tab"
    assert _infer_default_attach_mount_point_names("PySide6", widgets["QTabWidget"].mount_points)[0] == "tab"
    assert mounts["QSplitter"]["widget"].detach_method_name == "removeWidget"
    assert mounts["QSplitter"]["widget"].place_method_name == "insertWidget"
    assert mounts["QToolBar"]["widget"].detach_method_name == "removeWidget"
    assert mounts["QToolBar"]["widget"].append_method_name == "addWidget"


def _button(text: str) -> UIElement:
    return UIElement(kind="QPushButton", props={"text": text}, call_site_id=f"b{text}")


def _page(title: str) -> UIElement:
    return UIElement(kind="QWidget", props={"windowTitle": title}, call_site_id=f"p{title}")


def test_adapted_children_mount_reorder_and_detach(adapted_catalog: dict[str, object],
                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from pyrolyze_qt6.engine import PySide6WidgetEngine

    engine = PySide6WidgetEngine(adapted_catalog["specs"])

    splitter = engine.mount(UIElement(kind="QSplitter", props={}, children=(_button("1"), _button("2"), _button("3"))))
    texts = lambda: [splitter.widget.widget(i).text() for i in range(splitter.widget.count())]  # noqa: E731
    assert texts() == ["1", "2", "3"]
    engine.update(splitter, UIElement(kind="QSplitter", props={}, children=(_button("3"), _button("1"))))
    assert [splitter.widget.widget(i).text() for i in range(splitter.widget.count()) if splitter.widget.widget(i).parent()
            is splitter.widget] == ["3", "1"]

    toolbar = engine.mount(UIElement(kind="QToolBar", props={}, children=(_button("a"), _button("b"))))
    labels = lambda: [toolbar.widget.widgetForAction(action).text() for action in toolbar.widget.actions()]  # noqa: E731
    assert labels() == ["a", "b"]
    engine.update(toolbar, UIElement(kind="QToolBar", props={}, children=(_button("b"),)))
    assert labels() == ["b"]

    tabs = engine.mount(UIElement(kind="QTabWidget", props={}, children=(_page("A"), _page("B"))))
    titles = lambda: [tabs.widget.tabText(i) for i in range(tabs.widget.count())]  # noqa: E731
    assert titles() == ["A", "B"]
    engine.update(tabs, UIElement(kind="QTabWidget", props={}, children=(_page("B"),)))
    assert titles() == ["B"]
