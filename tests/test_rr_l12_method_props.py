"""QT-1 (generator half): every method source prop has a setter-less UiPropSpec."""

from __future__ import annotations

import ast
import importlib
import inspect
from pathlib import Path
import sys

import pytest
from frozendict import frozendict

from pyrolyze.backends.model import FillPolicy, MethodMode, UiMethodLearning, UiPropLearning
from pyrolyze_tools import generate_grouped_native_command as command
from pyrolyze_tools.generate_grouped_native_library import generate_grouped_library_sources, write_grouped_library
from pyrolyze_tools.generate_semantic_library import (
    DiscoveredParameter,
    DiscoveredSetterMethod,
    DiscoveredWidgetClass,
    _assign_kind_names,
    _generate_library_source,
    apply_learnings,
    discover_widget_classes,
    load_learnings,
)


def _int_param(name: str) -> DiscoveredParameter:
    return DiscoveredParameter(name, inspect.Parameter.POSITIONAL_OR_KEYWORD, "int", None, f"int({name})")


def _geometry_widget(name: str = "Panel") -> DiscoveredWidgetClass:
    return DiscoveredWidgetClass(
        "fakewidgets", name, f"C{name}", (),
        setter_methods=(DiscoveredSetterMethod(name, "setGeometry", (_int_param("x"), _int_param("y"))),),
        method_learnings=frozendict({
            "setGeometry": UiMethodLearning(
                source_props=("geometry_x", "geometry_y"),
                fill_policy=FillPolicy.RETAIN_EFFECTIVE,
                mode=MethodMode.CREATE_UPDATE,
            ),
        }),
    )


def _spec_problems(sources: dict[str, str]) -> list[str]:
    """Method source props that name neither a prop nor a constructor param."""
    problems: list[str] = []
    for name, source in sources.items():
        if not name.startswith("family_") or not name.endswith(".py"):
            continue
        library = next(node for node in ast.parse(source).body if isinstance(node, ast.ClassDef))
        specs = next(node for node in library.body if isinstance(node, ast.AnnAssign)
                     and isinstance(node.target, ast.Name) and node.target.id == "WIDGET_SPECS")
        for kind, spec in zip(specs.value.args[0].keys, specs.value.args[0].values, strict=True):
            fields = {keyword.arg: keyword.value for keyword in spec.keywords}
            declared = {ast.literal_eval(key) for key in fields["props"].args[0].keys}
            declared |= {ast.literal_eval(key) for key in fields["constructor_params"].args[0].keys}
            for method in fields["methods"].args[0].values:
                method_fields = {keyword.arg: keyword.value for keyword in method.keywords}
                for prop in ast.literal_eval(method_fields["source_props"]):
                    if prop not in declared:
                        problems.append(f"{ast.literal_eval(kind)}:{prop}")
    return problems


def _accepted_source_without_method_props(widget: DiscoveredWidgetClass) -> str:
    """An accepted catalog emitted before method source props got prop specs."""
    source = _generate_library_source("fakewidgets", (widget,), _assign_kind_names("fakewidgets", (widget,)))
    kept = [line for line in source.splitlines(keepends=True) if '"geometry_' not in line or "UiPropSpec" not in line]
    return "".join(kept)


def test_fresh_emission_declares_every_method_source_prop() -> None:
    widget = _geometry_widget()
    sources = generate_grouped_library_sources(
        "fakewidgets", (widget,), families={"CPanel": "controls"}, maximum_kinds=1
    )
    assert _spec_problems(sources) == []
    assert 'UiPropSpec(name="geometry_x", annotation=TypeRef(expr=\'int\'), mode=PropMode.CREATE_UPDATE' in "".join(sources.values())


def test_preserving_an_accepted_catalog_rejects_undeclared_method_source_props() -> None:
    widget = _geometry_widget()
    accepted = _accepted_source_without_method_props(widget)
    with pytest.raises(ValueError, match=r"Panel\.setGeometry: geometry_x, geometry_y"):
        generate_grouped_library_sources(
            "fakewidgets", (widget,), families={"CPanel": "controls"}, maximum_kinds=1,
            accepted_source=accepted,
        )


def test_emission_rejects_a_hidden_method_source_prop() -> None:
    widget = _geometry_widget()
    hidden = DiscoveredWidgetClass(**{
        **{field: getattr(widget, field) for field in widget.__dataclass_fields__},
        "prop_learnings": frozendict({"geometry_y": UiPropLearning(public=False)}),
    })
    with pytest.raises(ValueError, match="geometry_y"):
        generate_grouped_library_sources("fakewidgets", (hidden,), families={"CPanel": "controls"}, maximum_kinds=1)


def test_regenerate_keeps_accepted_names_but_emits_fresh_specs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    widget = _geometry_widget()
    extra = _geometry_widget("Extra")
    accepted = tmp_path / "accepted.py"
    accepted.write_text(_accepted_source_without_method_props(widget))
    monkeypatch.setattr(command, "discover_widget_classes", lambda root: [widget, extra])
    monkeypatch.setattr(command, "load_learnings", lambda root: frozendict())
    # ``fakewidgets`` is not importable unless another test left it on sys.path.
    monkeypatch.setattr(command, "generation_environment", lambda root: {"python": "3.14.0", "fakewidgets": "1.0"})
    staging = tmp_path / "stage"
    command.main(["--maximum-kinds", "4", "--staging-dir", str(staging), "--accepted-source", str(accepted),
                  "--regenerate"], root_module="fakewidgets", command_module="unused")
    sources = {path.name: path.read_text() for path in staging.iterdir()}
    assert _spec_problems(sources) == []
    assert "CPanel" in sources["facade.pyi"] and "CExtra" not in sources["facade.pyi"]


def test_generated_qt_method_props_mount(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("PySide6")
    pytest.importorskip("pyrolyze_qt6")
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from pyrolyze.api import UIElement
    from pyrolyze_qt6.engine import PySide6WidgetEngine

    wanted = {"QWidget", "QVBoxLayout", "QPushButton"}
    widgets = [widget for widget in apply_learnings(discover_widget_classes("PySide6"), load_learnings("PySide6"))
               if widget.class_name in wanted]
    package = tmp_path / "qt1_fixture_catalog"
    write_grouped_library("PySide6", widgets, families={widget.public_name: "fixture" for widget in widgets},
                          maximum_kinds=4, output_dir=package)
    monkeypatch.syspath_prepend(str(tmp_path))
    # Another test may have left the import hook uninstalled; the shards need it.
    from pyrolyze import import_hook

    if not any(isinstance(finder, import_hook.PyRolyzeFinder) for finder in sys.meta_path):
        monkeypatch.setattr(sys, "meta_path", list(sys.meta_path))
        monkeypatch.setattr(import_hook, "_INSTALLED_FINDER", import_hook._INSTALLED_FINDER)
        import_hook.install_startup_import_hook()
    index = importlib.import_module("qt1_fixture_catalog.index")
    specs = {}
    for kind, entry in index.ENTRIES.items():
        specs[kind] = getattr(importlib.import_module(f"qt1_fixture_catalog.{entry.module_name}"),
                              entry.class_name).WIDGET_SPECS[kind]
    engine = PySide6WidgetEngine(specs)
    layout = UIElement(kind="QVBoxLayout", props=dict(
        contents_margins_left=1, contents_margins_top=2, contents_margins_right=3, contents_margins_bottom=4))
    page = engine.mount(UIElement(kind="QWidget", props={}, children=(layout,)))
    margins = page.widget.layout().contentsMargins()
    assert (margins.left(), margins.top(), margins.right(), margins.bottom()) == (1, 2, 3, 4)
    button = engine.mount(UIElement(kind="QPushButton", props=dict(fixed_size_width=80, fixed_size_height=30)))
    assert (button.widget.width(), button.widget.height()) == (80, 30)
    for name in [name for name in sys.modules if name.startswith("qt1_fixture_catalog")]:
        monkeypatch.delitem(sys.modules, name)
