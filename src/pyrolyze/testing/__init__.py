"""Reusable testing helpers and fake toolkits for PyRolyze tests.

Provisional API: ``pyrolyze.testing`` and its submodules ship in the wheel so
backend packages can reuse them in their own tests, but they are not part of
PyRolyze's stable public API. They may change or be removed in any release
without a deprecation period.
"""

from .hydo import (
    HYDO_MOUNTABLE_SPECS,
    HydoAppWidget,
    HydoGridLayout,
    HydoHorizontalLayout,
    HydoLayout,
    HydoMenu,
    HydoOperation,
    HydoWidget,
    HydoWindow,
    build_demo_hierarchy,
    describe_hydo_api_surface,
    max_hydo_depth,
    walk_hydo_widgets,
)

__all__ = [
    "HYDO_MOUNTABLE_SPECS",
    "HydoAppWidget",
    "HydoGridLayout",
    "HydoHorizontalLayout",
    "HydoLayout",
    "HydoMenu",
    "HydoOperation",
    "HydoWidget",
    "HydoWindow",
    "build_demo_hierarchy",
    "describe_hydo_api_surface",
    "max_hydo_depth",
    "walk_hydo_widgets",
]
