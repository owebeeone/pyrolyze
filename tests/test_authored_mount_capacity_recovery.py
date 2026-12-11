"""Final native capacity checks must preserve independent queued placements."""

import pytest

from tests.test_authored_container_native_boundaries import _run_qt, pytestmark as pytestmark


@pytest.mark.parametrize("mode", ["direct", "transactional"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    ("central_conflict", "competing_menus", "app_owned", "panel_menu"),
    [
        pytest.param(True, False, False, False, id="central-with-exposed-route"),
        pytest.param(False, False, False, False, id="status-without-advertisements"),
        pytest.param(False, False, True, False, id="app-owned-competing-status"),
        pytest.param(False, True, False, False, id="status-and-competing-menus"),
        pytest.param(False, False, False, True, id="status-and-panel-menu"),
    ],
)
def test_native_capacity_recovers_independent_menu(
    mode: str, reverse: bool, central_conflict: bool, competing_menus: bool, app_owned: bool, panel_menu: bool,
) -> None:
    source = f"""
from pyrolyze.api import advertise_mount, mount, mount_key, pyrolyze, use_effect, use_state
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def panel(invalid):
    if {central_conflict!r}:
        with Qt.CQStatusBar(objectName="status"):
            advertise_mount("local", expose=True)
        if invalid:
            Qt.CQLabel("second central")
    else:
        Qt.CQGroupBox(objectName="central")
        Qt.CQAction("panel action")
        if invalid:
            Qt.CQStatusBar(objectName="second status")
            if {panel_menu!r}:
                Qt.CQMenuBar(objectName="panel-menu", nativeMenuBar=False)

@pyrolyze
def owner(control, invalid):
    if not {app_owned!r}:
        invalid, invalidate = use_state(False)
        control["invalidate"] = invalidate
    with panel(invalid):
        if {central_conflict!r}:
            with mount(mount_key("local")):
                Qt.CQLabel("routed", objectName="routed")

@pyrolyze
def menu(control, name):
    visible, show = use_state(False)
    control[name] = show
    use_effect(lambda: control[name + "_effects"].append(visible), deps=(visible,))
    if visible:
        Qt.CQMenuBar(objectName=name, nativeMenuBar=False)

@pyrolyze
def action(control):
    tooltip, update = use_state("before")
    control["tooltip"] = update
    Qt.CQAction("existing", toolTip=tooltip, objectName="existing")

@pyrolyze
def competing_status(control):
    visible, show = use_state(False)
    control["status"] = show
    use_effect(lambda: control["status_effects"].append(visible), deps=(visible,))
    if visible:
        Qt.CQStatusBar(objectName="competitor")

@pyrolyze
def app(control):
    invalid, invalidate = use_state(False)
    if {app_owned!r}:
        control["invalidate"] = invalidate
    with Qt.CQMainWindow():
        if {central_conflict!r}:
            Qt.CQLabel("existing", objectName="central")
        elif {app_owned!r}:
            competing_status(control)
        else:
            Qt.CQStatusBar(objectName="status")
        owner(control, invalid)
        menu(control, "menu")
        action(control)
        if {competing_menus!r}:
            menu(control, "other")
"""
    _run_qt(mode, f"""
from PySide6.QtWidgets import QLabel, QMenuBar, QStatusBar
from pyrolyze.compiler import load_transformed_namespace
from pyrolyze_qt6.native_host import mount_root

control = {{"menu_effects": [], "other_effects": [], "status_effects": []}}
app = load_transformed_namespace({source!r}, module_name="capacity_recovery")["app"]
root = mount_root(app, control)
try:
    window = root.widget
    central = window.centralWidget()
    status = None if {app_owned!r} else window.statusBar()
    routed = status.findChild(QLabel, "routed") if status is not None else None
    if {central_conflict!r}:
        assert routed is not None
    requests = [
        (control["invalidate"], True),
        (control["menu"], True),
        (control["tooltip"], "after"),
    ]
    if {app_owned!r}:
        requests.append((control["status"], True))
    if {competing_menus!r}:
        requests.append((control["other"], True))
    for setter, value in reversed(requests) if {reverse!r} else requests:
        setter(value)
    try:
        root.context.run_pending_invalidations()
    except ValueError as error:
        assert {"central_widget" if central_conflict else "status_bar"!r} in str(error), error
        assert "max_children=1" in str(error), error
    else:
        raise AssertionError("duplicate native role was accepted")
    root.reconcile()
    root.context.run_pending_invalidations()
    root.reconcile()
    assert root.widget is window and not root.closed
    assert window.centralWidget() is central
    if status is not None:
        assert window.statusBar() is status
        assert status.findChild(QLabel, "routed") is routed
    if {app_owned!r}:
        assert not window.findChildren(QStatusBar)
        assert control["status_effects"] == [False]
    actions = {{item.objectName(): item for item in window.actions()}}
    assert actions["existing"].toolTip() == "after"
    if {competing_menus or panel_menu!r}:
        assert not window.findChildren(QMenuBar)
        assert control["menu_effects"] == [False]
        if {competing_menus!r}:
            assert control["other_effects"] == [False]
    else:
        assert window.findChild(QMenuBar, "menu") is not None
        assert control["menu_effects"] == [False, True]
finally:
    root.close()
""")
