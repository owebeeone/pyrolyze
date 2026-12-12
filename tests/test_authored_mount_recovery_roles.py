"""Replay rejected authored routes alongside native placement updates."""

import pytest

from tests.test_authored_container_native_boundaries import _run_qt, pytestmark as pytestmark


@pytest.mark.parametrize("mode", ["direct", "transactional"])
@pytest.mark.parametrize("app_owned", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    ("competing", "competing_recovery", "central_conflict"),
    [
        pytest.param(False, False, False, id="disjoint-role"),
        pytest.param(True, False, False, id="rejected-role"),
        pytest.param(True, False, True, id="rejected-central"),
        pytest.param(False, True, False, id="competing-recovery"),
    ],
)
def test_rejected_authored_route_recovers_disjoint_native_role(
    mode: str, app_owned: bool, reverse: bool, competing: bool, competing_recovery: bool,
    central_conflict: bool,
) -> None:
    _check_recovery(mode, app_owned, reverse, competing, competing_recovery, central_conflict)


@pytest.mark.parametrize("reverse", [False, True])
def test_direct_capacity_diagnostic_names_only_writers_of_the_reported_slot(reverse: bool) -> None:
    _check_recovery("direct", False, reverse, False, True, False, linked_action=True)


def _check_recovery(
    mode: str, app_owned: bool, reverse: bool, competing: bool, competing_recovery: bool,
    central_conflict: bool, *, linked_action: bool = False,
) -> None:
    panel_kind = "CQStatusBar" if central_conflict else "CQGroupBox"
    requested_kind = "CQLabel" if central_conflict else "CQStatusBar"
    child_kind = "CQLabel" if central_conflict else "CQVBoxLayout"
    source = f"""
from pyrolyze.api import advertise_mount, mount, mount_key, pyrolyze, use_effect, use_state
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def panel(invalid):
    with Qt.{panel_kind}(objectName="panel"):
        advertise_mount("local")
    if invalid:
        Qt.{requested_kind}(objectName="panel-extra")

@pyrolyze
def owner(control, invalid=False):
    if not {app_owned!r}:
        invalid, invalidate = use_state(False)
        control["invalidate"] = invalidate
    with panel(invalid):
        with mount(mount_key("local")):
            Qt.{child_kind}(objectName="routed")

@pyrolyze
def sibling(control):
    visible, show = use_state(False)
    control["show"] = show
    use_effect(lambda: control["effects"].append(visible), deps=(visible,))
    if visible:
        if {competing!r}:
            Qt.{requested_kind}(objectName="sibling")
        else:
            Qt.CQMenuBar(objectName="sibling", nativeMenuBar=False)

@pyrolyze
def existing_action(control):
    tooltip, update = use_state("before")
    control["tooltip"] = update
    Qt.CQAction("existing", toolTip=tooltip, objectName="existing")

@pyrolyze
def conflicting_menu(control):
    visible, show = use_state(False)
    control["conflict"] = show
    if visible:
        Qt.CQMenuBar(objectName="conflict", nativeMenuBar=False)
        if {linked_action!r}:
            Qt.CQAction("linked")

@pyrolyze
def added_action(control):
    visible, show = use_state(False)
    control["action"] = show
    if visible:
        Qt.CQAction("extra", objectName="extra")

@pyrolyze
def app(control):
    invalid, invalidate = use_state(False)
    if {app_owned!r}:
        control["invalidate"] = invalidate
    with Qt.CQMainWindow():
        owner(control, invalid)
        sibling(control)
        existing_action(control)
        if {competing_recovery!r}:
            conflicting_menu(control)
            added_action(control)
"""
    _run_qt(mode, f"""
from PySide6.QtCore import QObject
from PySide6.QtWidgets import QMenuBar
from pyrolyze.compiler import load_transformed_namespace
from pyrolyze_qt6.native_host import mount_root

control = {{"effects": []}}
app = load_transformed_namespace({source!r}, module_name="rejected_authored_route")["app"]
root = mount_root(app, control)
try:
    window = root.widget
    panel = window.findChild(QObject, "panel")
    routed = panel.findChild(QObject, "routed")
    assert routed is not None
    requests = [
        (control["invalidate"], True),
        (control["show"], True),
        (control["tooltip"], "after"),
    ]
    if {competing_recovery!r}:
        requests.extend(((control["conflict"], True), (control["action"], True)))
    for setter, value in reversed(requests) if {reverse!r} else requests:
        setter(value)
    try:
        root.context.run_pending_invalidations()
    except ExceptionGroup as error:
        # The invalid route and the two independent menu writers form
        # separate failing groups. Both diagnostics must survive recovery.
        assert {competing_recovery!r} and len(error.exceptions) == 2, error
        assert all(isinstance(problem, ValueError) for problem in error.exceptions)
        messages = [str(problem) for problem in error.exceptions]
        assert sum("no exposed mount matched" in message for message in messages) == 1, messages
        assert sum("'menu_bar' exceeds max_children=1" in message for message in messages) == 1, messages
        if {linked_action!r}:
            message, = (m for m in messages if "menu_bar" in m)
            assert "conflicting_menu" in message and "sibling" in message, message
            assert "added_action" not in message, message
    except ValueError as error:
        assert not {competing_recovery!r} and "no exposed mount matched" in str(error), error
    else:
        raise AssertionError("the live authored route must be rejected")
    root.reconcile()
    root.context.run_pending_invalidations()
    root.reconcile()
    assert root.widget is window and not root.closed
    assert window.findChild(QObject, "panel") is panel and panel.findChild(QObject, "routed") is routed
    if {central_conflict!r}:
        assert window.statusBar() is panel and window.centralWidget() is None
    else:
        assert window.centralWidget() is panel and panel.layout() is routed
    actions = {{action.objectName(): action for action in window.actions()}}
    assert actions["existing"].toolTip() == "after"
    assert window.findChild(QObject, "panel-extra") is None
    if {competing!r}:
        assert window.findChild(QObject, "sibling") is None
        assert control["effects"] == [False], control["effects"]
    elif {competing_recovery!r}:
        assert window.findChild(QMenuBar, "sibling") is None
        assert window.findChild(QMenuBar, "conflict") is None
        assert ("extra" in actions) == {not linked_action!r}
        assert control["effects"] == [False], control["effects"]
    else:
        assert window.findChild(QMenuBar, "sibling") is not None
        assert control["effects"] == [False, True], control["effects"]
    if not {competing_recovery!r}:
        if {competing!r}:
            control["show"](False)
        control["invalidate"](False)
        root.context.run_pending_invalidations()
        root.reconcile()
        if {competing!r}:
            assert control["effects"] == [False]
            control["show"](True)
            root.context.run_pending_invalidations()
            root.reconcile()
        assert window.findChild(QObject, "sibling") is not None
        assert control["effects"] == [False, True]
finally:
    root.close()
""")
