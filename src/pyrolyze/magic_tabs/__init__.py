"""Toolkit-independent tab state, lifetime, and authoring surface."""

from ._view import FloatingOutlet, WorkbenchView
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
    "Region",
    "Rejected",
    "Result",
    "Tab",
    "TabBinding",
    "TabClosed",
    "TabId",
    "Unchanged",
    "Workbench",
    "WorkbenchDisposed",
    "WorkbenchView",
]
