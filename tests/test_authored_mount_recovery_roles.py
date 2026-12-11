"""Replay rejected authored routes alongside native placement updates."""

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pyrolyze_qt6")

from tests.test_authored_container_native_boundaries import _run_qt


@pytest.mark.parametrize("mode", ["direct", "transactional"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    ("competing", "competing_recovery"),
    [
        pytest.param(False, False, id="disjoint-role"),
        pytest.param(True, False, id="rejected-role"),
        pytest.param(False, True, id="competing-recovery"),
    ],
)
def test_rejected_authored_route_recovers_disjoint_native_role(
    mode: str, reverse: bool, competing: bool, competing_recovery: bool,
) -> None:
    source = f"""
from pyrolyze.api import advertise_mount, mount, mount_key, pyrolyze, use_effect, use_state
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def panel(invalid):
    with Qt.CQGroupBox(objectName="panel"):
        advertise_mount("local")
    if invalid:
        Qt.CQStatusBar(objectName="panel-status")

@pyrolyze
def owner(control):
    invalid, invalidate = use_state(False)
    control["invalidate"] = invalidate
    with panel(invalid):
        with mount(mount_key("local")):
            Qt.CQVBoxLayout(objectName="routed")

@pyrolyze
def sibling(control):
    visible, show = use_state(False)
    control["show"] = show
    use_effect(lambda: control["effects"].append(visible), deps=(visible,))
    if visible:
        if {competing!r}:
            Qt.CQStatusBar(objectName="sibling")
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

@pyrolyze
def added_action(control):
    visible, show = use_state(False)
    control["action"] = show
    if visible:
        Qt.CQAction("extra", objectName="extra")

@pyrolyze
def app(control):
    with Qt.CQMainWindow():
        owner(control)
        sibling(control)
        existing_action(control)
        if {competing_recovery!r}:
            conflicting_menu(control)
            added_action(control)
"""
    _run_qt(mode, f"""
from PySide6.QtWidgets import QMenuBar, QStatusBar
from pyrolyze.compiler import load_transformed_namespace
from pyrolyze_qt6.native_host import mount_root

control = {{"effects": []}}
app = load_transformed_namespace({source!r}, module_name="rejected_authored_route")["app"]
root = mount_root(app, control)
try:
    window = root.widget
    central = window.centralWidget()
    routed = central.layout()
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
    except ValueError as error:
        assert "no exposed mount matched" in str(error), error
    else:
        raise AssertionError("the live authored route must be rejected")
    root.reconcile()
    root.context.run_pending_invalidations()
    root.reconcile()
    assert root.widget is window and not root.closed
    assert window.centralWidget() is central and central.layout() is routed
    actions = {{action.objectName(): action for action in window.actions()}}
    assert actions["existing"].toolTip() == "after"
    assert window.findChild(QStatusBar, "panel-status") is None
    if {competing!r}:
        assert window.findChild(QStatusBar, "sibling") is None
        assert control["effects"] == [False], control["effects"]
    elif {competing_recovery!r}:
        assert window.findChild(QMenuBar, "sibling") is None
        assert window.findChild(QMenuBar, "conflict") is None
        assert "extra" in actions
        assert control["effects"] == [False], control["effects"]
    else:
        assert window.findChild(QMenuBar, "sibling") is not None
        assert control["effects"] == [False, True], control["effects"]
finally:
    root.close()
""")
