"""Narrow checks for attribution before rollback and settlement after a retry."""

from dataclasses import dataclass
from types import SimpleNamespace
from typing import cast
from weakref import ref

import pytest

from pyrolyze.api import UIElement
from pyrolyze.runtime.authored_mounts import NativeCapacityError
from pyrolyze.runtime.context_state_lcm.render_context import (
    RenderContextStateMgr, _PendingCapacityConflict, _PlacementRecovery, _settle_capacity,
)


@dataclass(eq=False)
class _StagedOutput:
    ui_state: tuple[UIElement, ...]
    _owner_slot_state_mgr: SimpleNamespace | None = None
    _is_ancestor_boundary_of = RenderContextStateMgr._is_ancestor_boundary_of


def _boundary(*roots: UIElement) -> RenderContextStateMgr:
    return cast(RenderContextStateMgr, _StagedOutput(roots))


@pytest.mark.parametrize("supersede_writer", [False, True])
def test_releasing_menu_does_not_own_awakened_status_writer(supersede_writer: bool) -> None:
    menu, left, right = (UIElement(kind, {}) for kind in ("menu", "left", "right"))
    host = UIElement("window", {}, (menu, left, right), slot_id=42)
    releaser = _boundary(menu, left)
    waiter = _boundary(menu, left)
    waiter._owner_slot_state_mgr = SimpleNamespace(_render_context_state_mgr=releaser)
    competitor = _boundary(right)
    role = ("status",)
    recovery = _PlacementRecovery(None, frozenset({role}), (releaser, competitor))
    recovery.waiters[waiter] = 2
    error = NativeCapacityError({role: ValueError("status")}, host, (left, right))
    recovery.capture_writers(error)
    assert recovery.writers == {waiter, competitor}
    failed = {id(w): (w, 2) for w in (releaser, waiter, competitor)}
    issue = _PendingCapacityConflict(
        frozenset((ref(w), 2) for w in recovery.writers), 42, role, "status",
    )
    failures = [ValueError("missing route")]
    changed = waiter if supersede_writer else releaser
    failed[id(changed)] = (changed, 3)
    assert not _settle_capacity([issue], [], failed, {}, failures)
    assert [str(e) for e in failures] == (
        ["missing route"] if supersede_writer else ["missing route", "status"]
    )


def test_retired_writer_and_repeated_retry() -> None:
    writer = _boundary()
    issue = _PendingCapacityConflict(frozenset({(ref(writer), 2)}), 42, ("status",), "status")
    failures = []
    failed = {id(writer): (writer, 2)}
    assert _settle_capacity([issue, issue], [], failed, {id(writer): writer}, failures) == [issue]
    del failed, writer
    assert not _settle_capacity([issue], [], {}, {}, failures)
    assert not failures


def test_unrelated_attempt_reporting_same_slot_does_not_discharge_other_writers() -> None:
    writer = _boundary()
    key = ("toolbar", "left")
    issue = _PendingCapacityConflict(frozenset({(ref(writer), 2)}), 42, key, "older")
    error = ValueError("another group")
    error.__cause__ = NativeCapacityError({key: error}, UIElement("window", {}, slot_id=42), ())
    assert issue.reported_in({writer: 2}, [error])
    assert not issue.reported_in({_boundary(): 2}, [error])
    assert not issue.reported_in({writer: 3}, [error])
    failures = [error]
    assert not _settle_capacity([issue], [], {id(writer): (writer, 2)}, {}, failures)
    assert [str(e) for e in failures] == ["another group", "older"]

@pytest.mark.parametrize("other_host", [False, True])
def test_diagnostic_identity_includes_host_and_reported_key(other_host: bool) -> None:
    writer = _boundary()
    left, right = ("toolbar", "left"), ("toolbar", "right")
    issue = _PendingCapacityConflict(frozenset({(ref(writer), 2)}), 42, left, "left")
    host = UIElement("window", {}, slot_id=43 if other_host else 42)
    keys = (left, right) if other_host else (right, left)
    error = ValueError("capacity exceeded")
    error.__cause__ = NativeCapacityError({key: ValueError("full") for key in keys}, host, ())
    assert error.__cause__.roles == {left, right}
    assert not issue.reported_in({writer: 2}, [error])
