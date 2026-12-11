"""Independent invalid placements on the same Qt window retain separate ownership."""

import pytest

from tests.test_authored_mount_revisions import _run_posted, pytestmark as pytestmark


@pytest.mark.parametrize("mode", ["direct", "transactional"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("case", ["central", "menu", "successor", "same-name"])
def test_independent_failures_keep_their_claims_and_retry_only_changed_inputs(
    mode: str, reverse: bool, case: str,
) -> None:
    successor = case in ("successor", "same-name")
    left_key = "private" if case == "same-name" else "local"
    source = f"""
from pyrolyze.api import mount, mount_key, pyrolyze, use_effect, use_state
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def panel(status):
    if status:
        Qt.CQStatusBar(objectName="status")
        Qt.CQAction("action")
    else:
        Qt.CQGroupBox(objectName="central")
        Qt.CQMenuBar(objectName="menu", nativeMenuBar=False)

@pyrolyze
def invalid(status, key):
    with panel(status):
        with mount(mount_key(key)):
            if status:
                Qt.CQLabel("unroutable")
            else:
                Qt.CQVBoxLayout()

@pyrolyze
def left(control):
    phase, update = use_state(0)
    control["set_left"] = update
    use_effect(lambda: control["left"].append(phase), deps=(phase,))
    if phase == 1:
        invalid(True, {left_key!r})

@pyrolyze
def right(control):
    phase, update = use_state(0)
    control["set_right"] = update
    use_effect(lambda: control["right"].append(phase), deps=(phase,))
    if phase == 1:
        if {successor!r} and control.pop("advance", False):
            update(2)
        invalid(False, "private")
    elif phase == 2:
        Qt.CQGroupBox(objectName="accepted")

@pyrolyze
def competitor(control):
    active, update = use_state(0)
    control["compete"] = update
    use_effect(lambda: control.setdefault("effects", []).append(active), deps=(active,))
    if active:
        if {case == "menu"!r}:
            Qt.CQMenuBar(objectName="competing menu", nativeMenuBar=False)
        else:
            Qt.CQLabel("competing central")

@pyrolyze
def app(control):
    with Qt.CQMainWindow():
        left(control)
        right(control)
        competitor(control)
"""
    _run_posted(mode, reverse, source, f"""
    changes = [control["set_left"], control["set_right"]]
    if not {successor!r}:
        changes.append(control["compete"])
    for update in reversed(changes) if {reverse!r} else changes:
        update(1)
    drain()
    assert len(errors) == 2 and all("no exposed mount matched" in e for e in errors), errors
    if {case != "same-name"!r}:
        assert sum("local" in e for e in errors) == 1 and sum("private" in e for e in errors) == 1, errors
    assert control["effects"] == [0] and control["left"] == [0], control
    assert not window.findChildren(QStatusBar) and not window.findChildren(QMenuBar)
    assert control["right"] == {[0, 2] if successor else [0]}, control
    if not {successor!r}:
        assert window.centralWidget() is None
        control["compete"](0)
        control["set_right"](2)
        drain()
    assert window.centralWidget().objectName() == "accepted"
    drain()
    assert len(errors) == 2 and control["right"] == [0, 2], (errors, control)
    assert control["effects"] == [0] and control["left"] == [0], control
""")
