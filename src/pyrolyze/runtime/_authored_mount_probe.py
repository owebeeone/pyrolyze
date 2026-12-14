"""Opt-in fixtures for the authored mount feasibility worktree."""

from collections.abc import Sequence

from pyrolyze.api import UIElement
from pyrolyze.backends.mountable_engine import MountableEngine
from pyrolyze.runtime.app_context import AppContextKey


AUTHORED_MOUNT_PROBE = AppContextKey[MountableEngine | None](
    debug_name="authored_mount_probe",
    factory=lambda _host: None,
)


def default_root_index(
    engine: MountableEngine,
    root_kinds: Sequence[str],
    caller_children: Sequence[UIElement],
) -> int:
    """Select a host and resolve plain fixture children without native writes."""
    specs = [engine._spec_for(kind) for kind in root_kinds]
    candidates = [
        index for index, spec in enumerate(specs) if spec.default_attach_mount_point_names
    ]
    if len(candidates) != 1:
        raise ValueError("probe default requires exactly one eligible root")
    (index,) = candidates
    for child in caller_children:
        engine._resolve_child_mount(specs[index], child, None)
    return index
