from __future__ import annotations

from pyrolyze.backends.model import ChildPolicy, MethodMode, MountParamSpec, MountPointSpec, TypeRef
from pyrolyze.testing.hydo import HYDO_MOUNTABLE_SPECS


def test_mount_point_spec_builds_instance_keys_from_keyed_params() -> None:
    spec = MountPointSpec(
        name="corner_widget",
        accepted_produced_type=TypeRef("HydoWidget"),
        params=(
            MountParamSpec(name="corner", annotation=TypeRef("str"), keyed=True),
            MountParamSpec(name="weight", annotation=TypeRef("int"), keyed=False),
        ),
        max_children=1,
    )

    assert spec.instance_key({"corner": "top_left", "weight": 3}) == ("corner_widget", "top_left")


def test_hydo_mountable_specs_expose_standard_and_explicit_mount_points() -> None:
    window_spec = HYDO_MOUNTABLE_SPECS["HydoWindow"]
    widget_spec = HYDO_MOUNTABLE_SPECS["HydoWidget"]
    layout_spec = HYDO_MOUNTABLE_SPECS["HydoGridLayout"]
    menu_spec = HYDO_MOUNTABLE_SPECS["HydoMenu"]

    assert window_spec.child_policy is ChildPolicy.ORDERED
    assert "standard" in window_spec.mount_points
    assert "main_widget" in window_spec.mount_points
    assert "title_bar_widget" in window_spec.mount_points
    assert widget_spec.mount_points["layout"].max_children == 1
    assert widget_spec.mount_points["corner_widget"].params[0].keyed is True
    assert layout_spec.mount_points["cell_widget"].params[0].keyed is True
    assert layout_spec.mount_points["cell_widget"].params[1].keyed is True
    assert menu_spec.mount_points["menu"].max_children is None
    assert menu_spec.methods["setRange"].mode is MethodMode.CREATE_UPDATE
