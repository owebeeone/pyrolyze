"""Apply complete authored placements through the real Qt application host."""

import inspect

import pytest

from tests.test_direct_mode import _run_py

pytest.importorskip("PySide6")
native_host = pytest.importorskip("pyrolyze_qt6.native_host")

pytestmark = pytest.mark.skipif(
    "allow_empty_root" not in inspect.signature(native_host.mount_root).parameters,
    reason="requires the Qt host with authored mount planning",
)


def _run_qt(mode: str, script: str) -> None:
    _run_py(script, env_overrides={
        "PYROLYZE_RUNTIME_MODE": mode,
        "QT_QPA_PLATFORM": "offscreen",
    })


@pytest.mark.parametrize("mode", ["direct", "transactional"])
@pytest.mark.parametrize("allow_empty", [False, True])
@pytest.mark.parametrize("old_first", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
def test_wrapped_application_root_exchange_never_publishes_empty(
    mode: str, allow_empty: bool, old_first: bool, reverse: bool,
) -> None:
    calls = "outgoing(control)\n    incoming(control)" if old_first else (
        "incoming(control)\n    outgoing(control)"
    )
    source = f"""
from pyrolyze.api import advertise_mount, default, mount, mount_key, pyrolyze, use_state
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def replacement():
    with Qt.CQWidget(windowTitle="replaced"):
        with Qt.CQVBoxLayout():
            advertise_mount("body", target=default, expose=True)

@pyrolyze
def incoming(control):
    opened, set_opened = use_state(False)
    control["incoming"] = set_opened
    if opened:
        with replacement():
            with mount(mount_key("body")):
                Qt.CQLabel("routed")

@pyrolyze
def ordinary(visible):
    if visible:
        Qt.CQWidget(windowTitle="initial")

@pyrolyze
def outgoing(control):
    visible, set_visible = use_state(True)
    control["outgoing"] = set_visible
    ordinary(visible)

@pyrolyze
def app(control):
    {calls}
"""
    _run_qt(mode, f"""
from PySide6.QtWidgets import QLabel
from pyrolyze.compiler import load_transformed_namespace
from pyrolyze_qt6.native_host import NativePySide6Host, mount_root

app = load_transformed_namespace({source!r}, module_name="wrapped_application_root")["app"]
empties = []
clear_root = NativePySide6Host._clear_application_root

def record_empty(host):
    empties.append(host)
    clear_root(host)

NativePySide6Host._clear_application_root = record_empty
control = {{}}
root = mount_root(app, control, allow_empty_root={allow_empty!r})
try:
    requests = [(control["outgoing"], False), (control["incoming"], True)]
    for setter, value in reversed(requests) if {reverse!r} else requests:
        setter(value)
    root.context.run_pending_invalidations()
    root.reconcile()
    assert not root.closed and root.widget.windowTitle() == "replaced"
    assert root.widget.findChild(QLabel).text() == "routed"
    assert not empties
finally:
    root.close()
""")


@pytest.mark.parametrize("mode", ["direct", "transactional"])
@pytest.mark.parametrize("external", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
def test_app_owned_authored_exchange_applies_complete_native_roles(
    mode: str, external: bool, reverse: bool,
) -> None:
    source = f"""
from pyrolyze.api import pyrolyze, use_grip, use_state
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def panel(control):
    if {external!r} and control.pop("late", False):
        control["store"].publish(False)
    Qt.CQLabel("panel", objectName="panel")
    Qt.CQMenuBar(objectName="menu", nativeMenuBar=False)

@pyrolyze
def plain(control):
    if {external!r}:
        moved = use_grip(control["store"])
    else:
        moved, set_moved = use_state(False)
        control["plain"] = set_moved
    if moved:
        Qt.CQStatusBar(objectName="status")
    else:
        Qt.CQLabel("plain", objectName="plain")

@pyrolyze
def app(control):
    opened, set_opened = use_state(False)
    control["gate"] = set_opened
    with Qt.CQMainWindow():
        if opened:
            with panel(control):
                pass
        else:
            Qt.CQStatusBar(objectName="old")
            Qt.CQMenuBar(objectName="old menu", nativeMenuBar=False)
        plain(control)
"""
    _run_qt(mode, f"""
from pyrolyze.compiler import load_transformed_namespace
from pyrolyze.runtime import ExternalStoreRef
from pyrolyze_qt6.native_host import mount_root


class Store:
    def __init__(self):
        self.value = False
        self.listeners = []

    def ref(self):
        def subscribe(callback):
            self.listeners.append(callback)
            return lambda: self.listeners.remove(callback)
        return ExternalStoreRef(identity=self, subscribe=subscribe, get=lambda: self.value)

    def publish(self, value):
        self.value = value
        for callback in tuple(self.listeners):
            callback()


app = load_transformed_namespace({source!r}, module_name="app_owned_authored_exchange")["app"]
store = Store()
control = {{"store": store, "late": {external!r}}}
root = mount_root(app, control)
try:
    window = root.widget
    assert window.centralWidget().objectName() == "plain"
    assert window.statusBar().objectName() == "old"
    update_plain = store.publish if {external!r} else control["plain"]
    requests = [(control["gate"], True), (update_plain, True)]
    for setter, value in reversed(requests) if {reverse!r} else requests:
        setter(value)
    try:
        root.context.run_pending_invalidations()
    except ValueError as error:
        assert {external!r} and "central_widget" in str(error), str(error)
    else:
        assert not {external!r}, "later duplicate central widget was accepted"
    root.reconcile()
    assert not root.closed and root.widget is window
    assert window.centralWidget().objectName() == "panel"
    assert window.statusBar().objectName() == "status"
    assert window.menuBar().objectName() == "menu"
    control["gate"](False)
    if not {external!r}:
        update_plain(False)
    root.context.run_pending_invalidations()
    root.reconcile()
    assert root.widget is window
    assert window.centralWidget().objectName() == "plain"
    assert window.statusBar().objectName() == "old"
finally:
    root.close()
""")
