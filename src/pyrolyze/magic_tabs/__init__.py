"""Toolkit-independent tab state, lifetime, and authoring surface."""

from ._layout import PaneBounds, PaneGroup, PaneLayout, SplitEdge, pane_bounds, split_edge_at, split_group
from ._choice import tab_choice_labels
from ._responsive import LayoutVariant
from ._view import FloatingOutlet, WorkbenchView, workbench_icon
from ._workbench import (
    Applied,
    Arrangement,
    BindRequest,
    Floating,
    Region,
    Rejected,
    Result,
    Tab,
    TabBinding,
    TabClosed,
    TabId,
    Unchanged,
    Workbench,
    WorkbenchDisposed,
)

__all__ = [
    "Applied",
    "Arrangement",
    "BindRequest",
    "Floating",
    "FloatingOutlet",
    "LayoutVariant",
    "PaneBounds",
    "PaneGroup",
    "PaneLayout",
    "Region",
    "Rejected",
    "Result",
    "SplitEdge",
    "Tab",
    "TabBinding",
    "TabClosed",
    "TabId",
    "Unchanged",
    "Workbench",
    "WorkbenchDisposed",
    "WorkbenchView",
    "pane_bounds",
    "split_edge_at",
    "split_group",
    "tab_choice_labels",
    "workbench_icon",
]
