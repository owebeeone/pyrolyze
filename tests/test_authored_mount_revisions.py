"""Exercise admission, rejection and supersession through posted Qt callbacks."""

import pytest

from tests.test_authored_container_native_boundaries import _run_qt, pytestmark as pytestmark


def _run_posted(mode: str, reverse: bool, source: str, checks: str) -> None:
    _run_qt(mode, f"""
import logging
from PySide6.QtWidgets import QMenuBar, QStatusBar
from pyrolyze.compiler import load_transformed_namespace
from pyrolyze_qt6.native_host import mount_root

errors = []
def record(error):
    if isinstance(error, BaseExceptionGroup):
        for cause in error.exceptions:
            record(cause)
    else:
        errors.append(str(error))

class Capture(logging.Handler):
    def emit(self, record_):
        if record_.exc_info:
            record(record_.exc_info[1])

logging.getLogger("pyrolyze_qt6.native_host").addHandler(Capture())
control = {{"left": [], "right": [], "advance": True}}
app = load_transformed_namespace({source!r}, module_name="authored_revision")["app"]
root = mount_root(app, control)
window = root.widget

def drain():
    for _ in range(12):
        root.host.app.processEvents()
    assert root.widget is window and not root.closed

def request(value):
    setters = (control["set_left"], control["set_right"])
    for setter in reversed(setters) if {reverse!r} else setters:
        setter(value)
    drain()

try:
{checks}
finally:
    root.close()
""")


@pytest.mark.parametrize("mode", ["direct", "transactional"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("menu", [False, True])
def test_covered_child_resets_with_recovered_parent(mode: str, reverse: bool, menu: bool) -> None:
    source = f"""
from pyrolyze.api import advertise_mount, mount, mount_key, pyrolyze, use_effect, use_state
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def panel(invalid):
    with Qt.CQStatusBar(objectName="panel"):
        advertise_mount("local", expose={menu!r})
    if invalid == 1:
        Qt.CQLabel("duplicate central")

@pyrolyze
def sibling(control):
    value, update = use_state(0)
    control["set_right"] = update
    use_effect(lambda: control["right"].append(value), deps=(value,))
    if value == 3:
        update(4)
    if {menu!r}:
        if value:
            Qt.CQMenuBar(objectName="menu", nativeMenuBar=False)
    else:
        Qt.CQLabel("existing", toolTip=str(value))

@pyrolyze
def app(control):
    invalid, update = use_state(0)
    control["set_left"] = update
    with Qt.CQMainWindow():
        if {menu!r}:
            Qt.CQLabel("existing")
        with panel(invalid):
            with mount(mount_key("local")):
                Qt.CQLabel("routed")
        if invalid != 2:
            sibling(control)
"""
    _run_posted(mode, reverse, source, f"""
    central = window.centralWidget()
    status = window.statusBar()
    request(1)
    assert len(errors) == 1 and {"central_widget" if menu else "no exposed mount matched"!r} in errors[0], errors
    assert control["right"] == [0, 1], control
    if {menu!r}:
        assert window.findChild(QMenuBar, "menu") is not None
    else:
        assert central.toolTip() == "1"
    request(0)
    assert control["right"] == [0, 1, 0], control
    assert window.centralWidget() is central and window.statusBar() is status
    if {menu!r}:
        assert window.findChild(QMenuBar, "menu") is None
    else:
        assert central.toolTip() == "0"
    drain()
    assert len(errors) == 1 and control["right"] == [0, 1, 0], (errors, control)

    # A covered child consumed during parent traversal can enqueue a
    # subsequent update. Removing the child discards only its remaining work.
    request(3)
    # The newer value may supersede 3 before effects run.
    delivered = list(control["right"])
    assert delivered in ([0, 1, 0, 3, 4], [0, 1, 0, 4]), (errors, control)
    request(2)
    drain()
    assert control["right"] == delivered and len(errors) == 1, (errors, control)
    assert window.findChild(QMenuBar, "menu") is None
""")


@pytest.mark.parametrize("mode", ["direct", "transactional"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("valid", [False, True])
@pytest.mark.parametrize("owner", ["siblings", "app", "wrapper"])
def test_superseding_placement_reconsiders_its_rejected_group(
    mode: str, reverse: bool, valid: bool, owner: str,
) -> None:
    _check_exchange(mode, reverse, valid, owner)


@pytest.mark.parametrize("mode", ["direct", "transactional"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("advance,valid", [(True, True), (True, False), (False, False)])
def test_exchange_through_unchanged_helper(mode: str, reverse: bool, advance: bool, valid: bool) -> None:
    _check_exchange(mode, reverse, valid, "intermediate", advance=advance)


@pytest.mark.parametrize("mode", ["direct", "transactional"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("advance", [False, True])
def test_exchange_alongside_invalid_menu(mode: str, reverse: bool, advance: bool) -> None:
    _check_exchange(mode, reverse, advance, "wrapper", third=True, advance=advance)


def _check_exchange(
    mode: str, reverse: bool, valid: bool, owner: str, *, third: bool = False, advance: bool = True,
) -> None:
    source = f"""
from pyrolyze.api import pyrolyze, use_state, use_effect, mount, mount_key
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def panel(phase):
    if phase:
        Qt.CQStatusBar(objectName="accepted status")
    else:
        Qt.CQLabel("original")
    Qt.CQAction("panel action")

@pyrolyze
def left(control):
    phase, update = use_state(0)
    control["set_left"] = update
    use_effect(lambda: control["left"].append(phase), deps=(phase,))
    with panel(phase):
        pass

@pyrolyze
def right(control):
    phase, update = use_state(0)
    control["set_right"] = update
    use_effect(lambda: control["right"].append(phase), deps=(phase,))
    if phase == 0:
        if not {third!r}:
            Qt.CQMenuBar(objectName="menu", nativeMenuBar=False)
    elif phase == 1:
        if control.pop("advance", False):
            update(2)
        Qt.CQStatusBar(objectName="rejected status")
    elif {valid!r}:
        Qt.CQLabel("latest")
    else:
        Qt.CQStatusBar(objectName="still rejected")

@pyrolyze
def intermediate(control):
    right(control)

@pyrolyze
def menu():
    Qt.CQMenuBar(nativeMenuBar=False)

@pyrolyze
def unrelated(control):
    bad, update = use_state(False)
    control["invalidate"] = update
    if bad:
        with menu():
            with mount(mount_key("third-slot")):
                Qt.CQLabel("missing")

@pyrolyze
def app(control):
    with Qt.CQMainWindow():
        left(control)
        right(control)
        if {third!r}:
            unrelated(control)
"""
    if owner in ("wrapper", "intermediate"):
        source = source.replace("        left(control)\n        right(control)", "        left(control)")
        source = source.replace("        pass\n", f"        pass\n    {'intermediate' if owner == 'intermediate' else 'right'}(control)\n", 1)
    if owner == "app":
        source = source.split("@pyrolyze\ndef app", 1)[0] + """
@pyrolyze
def app(control):
    phase, update = use_state(0)
    control["set_left"] = update
    use_effect(lambda: control["left"].append(phase), deps=(phase,))
    with Qt.CQMainWindow():
        with panel(phase):
            pass
        right(control)
"""
    _run_posted(mode, reverse, source, f"""
    original = window.centralWidget()
    menu = window.findChild(QMenuBar, "menu")
    control["advance"] = {advance!r}
    if {third!r}:
        control["invalidate"](True)
    request(1)
    assert sum("status_bar" in e for e in errors) == {1 if valid or not advance else 2}, (errors, control)
    assert sum("third-slot" in e for e in errors) == {int(third)}, (errors, control)
    if {valid!r}:
        assert window.centralWidget().text() == "latest", control
        assert window.statusBar().objectName() == "accepted status"
        assert not window.findChildren(QMenuBar)
    else:
        assert window.centralWidget() is original
        assert window.findChild(QMenuBar, "menu") is menu
        assert not window.findChildren(QStatusBar)
    drain()
    assert len(errors) == {(1 if valid or not advance else 2) + int(third)}, errors
    assert control["left"] == {[0, 1] if valid else [0]}, control
    assert control["right"] == {[0, 2] if valid else [0]}, control
""")


def test_transactional_covered_body_failure_is_not_retried_during_recovery() -> None:
    source = """
from pyrolyze.api import pyrolyze, use_state
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def child(control, parent):
    value, update = use_state(0)
    control["set_right"] = update
    if value == 1:
        raise RuntimeError("child failed")
    Qt.CQLabel(str(parent + value))

@pyrolyze
def app(control):
    value, update = use_state(0)
    control["set_left"] = update
    with Qt.CQMainWindow():
        child(control, value)
"""
    _run_posted("transactional", False, source, """
    request(1)
    assert errors == ["child failed"], errors
    assert window.centralWidget().text() == "0"
    request(2)
    assert errors == ["child failed"], errors
    assert window.centralWidget().text() == "4"
""")


@pytest.mark.parametrize("mode", ["direct", "transactional"])
def test_independent_notification_does_not_restart_covering_failure(mode: str) -> None:
    source = """
from pyrolyze.api import pyrolyze, use_state, use_effect
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def panel(phase):
    Qt.CQStatusBar()
    Qt.CQAction("attached")
    if phase:
        Qt.CQLabel("second")

@pyrolyze
def right(control):
    phase, update = use_state(0)
    control["set_right"] = update
    use_effect(lambda: control["right"].append(phase), deps=(phase,))
    if phase:
        if phase == 1 and control.pop("advance", False):
            update(2)
        Qt.CQMenuBar(objectName=str(phase), nativeMenuBar=False)

@pyrolyze
def app(control):
    phase, update = use_state(0)
    control["set_left"] = update
    with Qt.CQMainWindow():
        Qt.CQLabel("retained")
        with panel(phase):
            pass
        right(control)
"""
    _run_posted(mode, False, source, """
    label = window.centralWidget()
    request(1)
    drain()
    assert len(errors) == 1 and "central_widget" in errors[0], (errors, control)
    assert window.centralWidget() is label and window.findChild(QMenuBar, "2")
    assert control["right"] in ([0, 2], [0, 1, 2])
""")


def test_transactional_host_scan_skips_handler_before_authored_siblings() -> None:
    source = """
from pyrolyze.api import advertise_mount, default, pyrolyze, use_state
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def panel():
    Qt.CQLabel("Header")
    with Qt.CQVBoxLayout():
        advertise_mount("body", target=default, default=True, expose=True)

@pyrolyze
def title(control):
    text, set_text = use_state("first")
    control["rename"] = set_text
    Qt.CQLabel(text, objectName="title")

@pyrolyze
def app(control):
    with Qt.CQWidget():
        with Qt.CQVBoxLayout(on_mount=lambda layout: control.update(layout=layout)):
            title(control)
            with panel():
                Qt.CQLabel("Body")
"""
    _run_posted("transactional", False, source, """
    from PySide6.QtWidgets import QLabel
    control["rename"]("second")
    drain()
    assert not errors, errors
    assert window.layout() is control["layout"]
    assert window.findChild(QLabel, "title").text() == "second"
""")
