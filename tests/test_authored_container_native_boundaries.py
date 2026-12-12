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
@pytest.mark.parametrize(("reverse", "app_owned"), [(False, False), (True, False), (False, True)])
def test_wrapped_application_root_exchange_never_publishes_empty(
    mode: str, allow_empty: bool, old_first: bool, reverse: bool, app_owned: bool,
) -> None:
    outgoing = "outgoing(control, not swapped)" if app_owned else "outgoing(control)"
    incoming = "incoming(control, swapped)" if app_owned else "incoming(control)"
    calls = (outgoing, incoming) if old_first else (incoming, outgoing)
    body = "\n    ".join(calls)
    if app_owned:
        body = 'swapped, control_setter = use_state(False)\n    control["swap"] = control_setter\n    ' + body
    source = f"""
from pyrolyze.api import advertise_mount, default, mount, mount_key, pyrolyze, use_state
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def replacement():
    with Qt.CQWidget(windowTitle="replaced"):
        with Qt.CQVBoxLayout():
            advertise_mount("body", target=default, expose=True)

@pyrolyze
def incoming(control, opened=False):
    if not {app_owned!r}:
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
def outgoing(control, visible=True):
    if not {app_owned!r}:
        visible, set_visible = use_state(True)
        control["outgoing"] = set_visible
    ordinary(visible)

@pyrolyze
def app(control):
    {body}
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
    requests = (
        [(control["swap"], True)] if {app_owned!r} else
        [(control["outgoing"], False), (control["incoming"], True)]
    )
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


@pytest.mark.parametrize("mode, external, separate, wrapped", [
    ("direct", False, False, False), ("direct", True, False, False),
    ("transactional", False, False, False), ("transactional", True, False, False),
    ("transactional", False, True, False), ("transactional", False, True, True),
])
@pytest.mark.parametrize("retained_owner", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
def test_authored_exchange_applies_complete_native_roles(
    mode: str, external: bool, separate: bool, wrapped: bool, retained_owner: bool, reverse: bool,
) -> None:
    source = f"""
from pyrolyze.api import pyrolyze, use_effect, use_grip, use_state
from pyrolyze_qt6 import PySide6UiLibrary as Qt

def observe(control):
    control["panel_lifetime"].append("mount")
    return lambda: control["panel_lifetime"].append("cleanup")

@pyrolyze
def panel(control):
    use_effect(lambda: observe(control), deps=())
    if {external!r} and control.pop("late", False):
        control["store"].publish({"latest" if retained_owner else False!r})
    changed, replace = use_state(False)
    control["replace"] = replace
    if changed:
        Qt.CQGroupBox(objectName="replacement")
    else:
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
        Qt.CQStatusBar(objectName="latest" if moved == "latest" else "status")
    else:
        Qt.CQLabel("plain", objectName="plain")

@pyrolyze
def wrapper(control):
    plain(control)

@pyrolyze
def {"window" if retained_owner else "app"}(control):
    opened, set_opened = use_state(False)
    control["gate"] = set_opened
    with Qt.CQMainWindow():
        if opened:
            with panel(control):
                pass
        else:
            Qt.CQStatusBar(objectName="old")
            Qt.CQMenuBar(objectName="old menu", nativeMenuBar=False)
        {"wrapper" if wrapped else "plain"}(control)
"""
    if retained_owner:
        source += "\n@pyrolyze\ndef app(control):\n    window(control)\n"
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
control = {{"store": store, "late": {external!r}, "panel_lifetime": []}}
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
        assert {external and not retained_owner!r} and "central_widget" in str(error), str(error)
    else:
        assert not {external and not retained_owner!r}, "later duplicate central widget was accepted"
    root.reconcile()
    assert not root.closed and root.widget is window
    assert window.centralWidget().objectName() == "panel"
    assert window.statusBar().objectName() == {"latest" if external and retained_owner else "status"!r}
    assert window.menuBar().objectName() == "menu"
    assert control["panel_lifetime"] == ["mount"]
    if not {external!r}:
        control["gate"](False)
        try:
            root.context.run_pending_invalidations()
        except ValueError as error:
            assert "status_bar" in str(error), str(error)
        else:
            raise AssertionError("invalid status placement was published")
        root.reconcile()
        assert not root.closed and root.widget is window
        assert window.centralWidget().objectName() == "panel"
        assert window.statusBar().objectName() == "status"
        assert control["panel_lifetime"] == ["mount"]
        control["gate"](True)
        root.context.run_pending_invalidations()
        root.reconcile()
        update_plain(False)
        if {separate!r}:
            try:
                root.context.run_pending_invalidations()
            except ValueError as error:
                assert "central_widget" in str(error), str(error)
            else:
                raise AssertionError("occupied central placement was accepted")
            root.reconcile()
            assert window.centralWidget().objectName() == "panel"
            assert control["panel_lifetime"] == ["mount"]
            # Changing the occupant does not free the destination.
            control["replace"](True)
            root.context.run_pending_invalidations()
            root.reconcile()
            assert window.centralWidget().objectName() == "replacement"
    if {external and retained_owner!r}:
        update_plain(False)
    control["gate"](False)
    root.context.run_pending_invalidations()
    root.reconcile()
    assert root.widget is window
    assert window.centralWidget().objectName() == "plain"
    assert window.statusBar().objectName() == "old"
    assert control["panel_lifetime"] == ["mount", "cleanup"]
finally:
    root.close()
""")



@pytest.mark.parametrize(
    ("mode", "dependent"),
    [("direct", False), ("transactional", False), ("transactional", True)],
)
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("application", [False, True])
def test_rejected_parent_preserves_queued_child(
    mode: str, dependent: bool, reverse: bool, application: bool,
) -> None:
    source = f"""
from pyrolyze.api import advertise_mount, default, mount, mount_key, pyrolyze, use_effect, use_state
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def panel(invalid):
    with Qt.CQGroupBox(objectName="panel"):
        advertise_mount("local", target=default, expose={application!r})
    if invalid:
        Qt.CQMenuBar(nativeMenuBar=False)

@pyrolyze
def sibling(control):
    text, set_text = use_state("before")
    control["update"] = set_text
    use_effect(lambda: control["effects"].append(text), deps=(text,))
    if {dependent!r} and text == "after":
        if {application!r}:
            Qt.CQWidget(objectName="competing")
            Qt.CQWidget(objectName="another")
        else:
            Qt.CQLabel(text, objectName="competing central widget")
    elif not {application!r}:
        Qt.CQStatusBar(toolTip=text, objectName="status")

@pyrolyze
def app(control):
    invalid, set_invalid = use_state(False)
    control["invalidate"] = set_invalid
    if {application!r}:
        if not invalid:
            with panel(False):
                pass
        sibling(control)
    else:
        with Qt.CQMainWindow():
            with panel(invalid):
                with mount(mount_key("local")):
                    Qt.CQVBoxLayout()
            sibling(control)
"""
    if application:
        diagnostic = "received 2" if dependent else "received 0"
    else:
        diagnostic = "no exposed mount matched"
    expected = ["before"] if dependent else ["before", "after"]
    _run_qt(mode, f"""
import logging
from pyrolyze.compiler import load_transformed_namespace
from pyrolyze_qt6.native_host import mount_root

errors = []

class CaptureErrors(logging.Handler):
    def emit(self, record):
        if record.exc_info:
            errors.append(record.exc_info[1])

logger = logging.getLogger("pyrolyze_qt6.native_host")
logger.addHandler(CaptureErrors())
control = {{"effects": []}}
app = load_transformed_namespace({source!r}, module_name="rejected_parent_qt")["app"]
root = mount_root(app, control)
try:
    window = root.widget
    status = None if {application!r} else window.statusBar()
    requests = [(control["invalidate"], True), (control["update"], "after")]
    for setter, value in reversed(requests) if {reverse!r} else requests:
        setter(value)
    for _ in range(8):
        root.host.app.processEvents()
    assert root.widget is window and not root.closed
    assert len(errors) == 1, errors
    assert {diagnostic!r} in str(errors[0])
    assert control["effects"] == {expected!r}, control["effects"]
    if status is not None:
        assert window.statusBar() is status and status.toolTip() == {expected[-1]!r}
        assert window.centralWidget().objectName() == "panel"
finally:
    root.close()
""")



@pytest.mark.parametrize("mode", ["direct", "transactional"])
def test_grip_notification_during_render_refreshes_current_value(mode: str) -> None:
    pytest.importorskip("grip_core")
    pytest.importorskip("grip_pyrolyze")
    _run_qt(mode, """
from time import monotonic, sleep

from grip_core import GripRegistry, Grok, create_atom_value_tap
from grip_pyrolyze import install_grip_session
from pyrolyze.compiler import load_transformed_namespace
from pyrolyze_qt6.native_host import mount_root

source = '''
from grip_pyrolyze import use_grip
from pyrolyze.api import pyrolyze, use_state
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def app(control):
    value = use_grip(control["grip"])
    trigger, set_trigger = use_state(False)
    control["start"] = set_trigger
    control["reads"].append(value)
    if trigger and control.pop("publish", False):
        control["tap"].set("new")
    Qt.CQLabel(value)
'''
registry = GripRegistry()
grip = registry.add("AuthoredMounts.PostedRefresh", "old")
grok = Grok(registry=registry)
tap = create_atom_value_tap(grip, initial="old")
grok.main_home_context.register_tap(tap)
control = {"grip": grip, "tap": tap, "reads": [], "publish": True}
app = load_transformed_namespace(source, module_name="grip_posted_refresh")["app"]
root = mount_root(app, control, configure_store=lambda store: install_grip_session(store, grok))
try:
    widget = root.widget
    assert widget.text() == "old"
    control["start"](True)
    deadline = monotonic() + 2.0
    while widget.text() != "new" and monotonic() < deadline:
        root.host.app.processEvents()
        sleep(0.005)
    assert root.widget is widget
    assert widget.text() == "new", control["reads"]
    assert control["reads"][-1] == "new"
finally:
    root.close()
    grok.close()
""")


@pytest.mark.parametrize("mode", ["direct", "transactional"])
@pytest.mark.parametrize("nested", [False, True])
@pytest.mark.parametrize("source_kind", ["state", "store", "grip"])
def test_notification_to_rejected_owner_renders_latest(
    mode: str, nested: bool, source_kind: str,
) -> None:
    if source_kind == "grip":
        pytest.importorskip("grip_core")
        pytest.importorskip("grip_pyrolyze")
    read = (
        'phase, control_set = use_state(0)\n    control["publish"] = control_set'
        if source_kind == "state" else 'phase = use_grip(control["value"])'
    )
    source = f"""
from pyrolyze.api import advertise_mount, mount, mount_key, pyrolyze, use_state, use_effect
from {"grip_pyrolyze" if source_kind == "grip" else "pyrolyze.api"} import use_grip
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def panel(phase):
    if {source_kind == "store"!r}:
        with Qt.CQStatusBar(objectName="fixed"):
            advertise_mount("local")
        if phase == 1:
            Qt.CQLabel("extra")
    else:
        Qt.CQLabel(str(phase), objectName="phase")
        Qt.CQMenuBar(nativeMenuBar=False)
        if phase == 1:
            Qt.CQStatusBar(objectName="duplicate")

@pyrolyze
def {"window" if nested else "app"}(control):
    {read}
    control["reads"].append(phase)
    use_effect(lambda: control["effects"].append(phase), deps=(phase,))
    if phase == 1 and control.pop("advance", False):
        control["publish"](2)
    with Qt.CQMainWindow(windowTitle=str(phase)):
        with panel(phase):
            if {source_kind == "store"!r}:
                with mount(mount_key("local")):
                    Qt.CQLabel(str(phase), objectName="phase")
        if {source_kind != "store"!r}:
            Qt.CQStatusBar(objectName="fixed")
"""
    if nested:
        source += "\n@pyrolyze\ndef app(control):\n    window(control)\n"
    _run_qt(mode, f"""
import logging
from PySide6.QtWidgets import QLabel
from pyrolyze.compiler import load_transformed_namespace
from pyrolyze.runtime import ExternalStoreRef
from pyrolyze_qt6.native_host import mount_root

class Store:
    def __init__(self):
        self.value = 0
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

errors = []
class Capture(logging.Handler):
    def emit(self, record):
        if record.exc_info:
            errors.append(str(record.exc_info[1]))

logging.getLogger("pyrolyze_qt6.native_host").addHandler(Capture())
control = {{"reads": [], "effects": [], "advance": True}}
options = {{}}
if {source_kind == "grip"!r}:
    from grip_core import GripRegistry, Grok, create_atom_value_tap
    from grip_pyrolyze import install_grip_session
    registry = GripRegistry()
    value = registry.add("AuthoredMounts.OwnerRefresh", 0)
    grok = Grok(registry=registry)
    tap = create_atom_value_tap(value, initial=0)
    grok.main_home_context.register_tap(tap)
    control.update(value=value, publish=tap.set)
    options["configure_store"] = lambda store: install_grip_session(store, grok)
elif {source_kind == "store"!r}:
    store = Store()
    control.update(value=store, publish=store.publish)
app = load_transformed_namespace({source!r}, module_name="rejected_owner_refresh")["app"]
root = mount_root(app, control, **options)
try:
    window = root.widget
    status = window.statusBar()
    for expected_errors in (1, 2):
        control["publish"](1)
        for _ in range(12):
            root.host.app.processEvents()
        assert len(errors) == expected_errors, errors
        assert {"no exposed mount matched" if source_kind == "store" else "status_bar"!r} in errors[-1], errors
        assert root.widget is window and window.statusBar() is status
        assert window.windowTitle() == window.findChild(QLabel, "phase").text() == "2", control["reads"]
        assert control["effects"] == [0, 2], control["effects"]
    assert control["reads"] == [0, 1, 2, 1], control["reads"]
finally:
    root.close()
    if {source_kind == "grip"!r}:
        grok.close()
""")


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("case", ["chain", "rotation", "collision", "partial"])
def test_transactional_rechecks_freed_native_slots_before_publication(case: str, reverse: bool) -> None:
    """Individually rejected moves can become viable together after a later change."""
    source = f"""
from pyrolyze.api import pyrolyze, use_effect, use_state
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def panel(phase):
    if phase == 0:
        Qt.CQLabel("initial", objectName="initial")
    elif {case == "rotation"!r}:
        Qt.CQMenuBar(objectName="rotated", nativeMenuBar=False)
    else:
        Qt.CQAction("done")
    if {case == "rotation"!r}:
        Qt.CQAction("fixed")

@pyrolyze
def first(control):
    moved, update = use_state(False)
    control["first"] = update
    use_effect(lambda: control["a"].append(moved), deps=(moved,))
    if moved:
        Qt.CQLabel("first", objectName="first")
        if {case == "partial"!r}:
            Qt.CQMenuBar(objectName="first menu", nativeMenuBar=False)
    else:
        Qt.CQStatusBar(objectName="initial status")

@pyrolyze
def second(control):
    moved, update = use_state(False)
    control["second"] = update
    use_effect(lambda: control["b"].append(moved), deps=(moved,))
    if not moved:
        Qt.CQMenuBar(objectName="initial menu", nativeMenuBar=False)
    elif {case == "collision"!r}:
        Qt.CQLabel("second")
    else:
        Qt.CQStatusBar(objectName="second")

@pyrolyze
def wrapper(control):
    first(control)
    if {case != "partial"!r}:
        second(control)

@pyrolyze
def app(control):
    phase, update = use_state(0)
    control["gate"] = update
    with Qt.CQMainWindow():
        with panel(phase):
            pass
        if {case == "partial" and reverse!r} and phase < 2:
            Qt.CQMenuBar(objectName="initial menu", nativeMenuBar=False)
        wrapper(control)
        if {case == "partial" and not reverse!r} and phase < 2:
            Qt.CQMenuBar(objectName="initial menu", nativeMenuBar=False)
"""
    _run_qt("transactional", f"""
from pyrolyze.compiler import load_transformed_namespace
from pyrolyze_qt6.native_host import mount_root

app = load_transformed_namespace({source!r}, module_name="capacity_recheck")["app"]
control = {{"a": [], "b": []}}
root = mount_root(app, control)
try:
    window = root.widget
    original = window.centralWidget(), window.statusBar(), window.menuBar()

    def rejected(role):
        try:
            root.context.run_pending_invalidations()
        except ValueError as error:
            assert role in str(error), str(error)
        else:
            raise AssertionError(("expected rejection", role, control))
        root.reconcile()
        root.context.run_pending_invalidations()
        root.reconcile()
        assert (window.centralWidget(), window.statusBar(), window.menuBar()) == original
        assert control["a"] == [False] and True not in control["b"], control

    requests = [("first", "central_widget")]
    if {case != "partial"!r}:
        requests.append(("second", {"central_widget" if case == "collision" else "status_bar"!r}))
    for name, role in reversed(requests) if {reverse!r} else requests:
        control[name](True)
        rejected(role)
    control["gate"](1)
    if {case == "collision"!r}:
        rejected("central_widget")
    else:
        if {case == "partial"!r}:
            rejected("menu_bar")
            control["gate"](2)
        root.context.run_pending_invalidations()
        root.reconcile()
        root.context.run_pending_invalidations()
        root.reconcile()
        assert window.centralWidget().objectName() == "first"
        assert control["a"] == [False, True], control
        if {case == "partial"!r}:
            assert window.menuBar().objectName() == "first menu"
        else:
            assert control["b"] == [False, True], control
            assert window.statusBar().objectName() == "second"
            if {case == "rotation"!r}:
                assert window.menuBar().objectName() == "rotated"
finally:
    root.close()
""")
