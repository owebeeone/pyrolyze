"""CRUFT-22: the core generator carries the backend-copy improvements.

Kind pinning from an accepted catalog, informational ``generated_with``
inventory entries, and mount parameters that only a learning can declare.
"""

from __future__ import annotations

import inspect
import json
from pathlib import Path

import pytest
from frozendict import frozendict

from pyrolyze.backends.model import TypeRef, UiMountParamLearning, UiMountPointLearning, UiWidgetLearning
from pyrolyze_tools.generate_grouped_native_command import generation_environment
from pyrolyze_tools.generate_grouped_native_library import generate_grouped_library_sources, write_grouped_library
from pyrolyze_tools.generate_semantic_library import (
    DiscoveredMountPoint,
    DiscoveredParameter,
    DiscoveredWidgetClass,
    apply_learnings,
)
from pyrolyze_tools.preserve_native_catalog import catalog_kind_names, catalog_source_from_groups

_WIDGETS = tuple(DiscoveredWidgetClass("builtins", name, f"C{name}", ()) for name in ("Button", "Row"))
_FAMILIES = {"CButton": "controls", "CRow": "controls"}


def test_accepted_kind_names_are_read_and_pinned(tmp_path: Path) -> None:
    root = tmp_path / "generated"
    write_grouped_library("builtins", _WIDGETS, families=_FAMILIES, maximum_kinds=1, output_dir=root)
    accepted = catalog_kind_names(catalog_source_from_groups(root))
    assert set(accepted) == {"CButton", "CRow"}

    pinned = generate_grouped_library_sources(
        "builtins", _WIDGETS, families=_FAMILIES, maximum_kinds=1,
        pinned_kinds={**accepted, "CButton": "pinned_button"},
    )
    index = pinned["index.py"]
    assert "'pinned_button'" in index
    assert f"'{accepted['CRow']}'" in index


def test_environment_is_recorded_but_not_part_of_the_identity() -> None:
    plain = generate_grouped_library_sources("builtins", _WIDGETS, families=_FAMILIES, maximum_kinds=1)
    recorded = generate_grouped_library_sources(
        "builtins", _WIDGETS, families=_FAMILIES, maximum_kinds=1,
        environment={"python": "3.14.0", "toolkit": "1.0"},
    )
    assert {name: source for name, source in recorded.items() if name != "inventory.json"} == {
        name: source for name, source in plain.items() if name != "inventory.json"
    }
    assert "generated_with" not in json.loads(plain["inventory.json"])
    inventory = json.loads(recorded["inventory.json"])
    assert inventory["generated_with"] == {"python": "3.14.0", "toolkit": "1.0"}
    assert {key: value for key, value in inventory.items() if key != "generated_with"} == json.loads(
        plain["inventory.json"]
    )


def test_generation_environment_records_the_tk_binding() -> None:
    tkinter = pytest.importorskip("tkinter")
    try:
        environment = generation_environment("tkinter")
    except tkinter.TclError as exc:  # as the Tk backend tests: a broken Tcl install skips
        pytest.skip(f"Tcl interpreter unavailable: {exc}")
    assert set(environment) == {"python", "tk"}


def test_generation_environment_records_the_pyside6_binding() -> None:
    pyside6 = pytest.importorskip("PySide6")
    environment = generation_environment("PySide6")
    assert set(environment) == {"python", "PySide6"}
    assert environment["PySide6"] == pyside6.__version__


def test_learning_adds_a_mount_parameter_discovery_cannot_see() -> None:
    page = DiscoveredParameter("page", inspect.Parameter.POSITIONAL_OR_KEYWORD, "object", None, "page")
    widget = DiscoveredWidgetClass(
        "builtins", "Tabs", "CTabs", (),
        mount_points=(DiscoveredMountPoint("tab", "object", params=(page,), append_method_name="add"),),
    )
    learning = UiWidgetLearning(mount_point_learnings=frozendict({
        "tab": UiMountPointLearning(param_learnings=frozendict({
            "text": UiMountParamLearning(keyed=True, annotation=TypeRef("str"), default_repr="''"),
            "page": UiMountParamLearning(annotation=TypeRef("Page")),
        })),
    }))

    (resolved,) = apply_learnings((widget,), {"Tabs": learning})
    (mount_point,) = resolved.mount_points
    assert [parameter.name for parameter in mount_point.params] == ["page", "text"]
    page_param, text_param = mount_point.params
    assert page_param.annotation_source == "Page"
    assert text_param.kind is inspect.Parameter.KEYWORD_ONLY
    assert (text_param.annotation_source, text_param.default_source) == ("str", "''")
    assert mount_point.keyed_param_names == frozenset({"text"})
