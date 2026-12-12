"""Offscreen experiment with two independent status-bar contributors.

Run as a script in a fresh process per mode. Uses private engine seams solely
for this probe. No installed package or production registration is modified.
"""

from __future__ import annotations

import logging
import os
import sys
from collections.abc import Mapping
from dataclasses import replace
from typing import Any
from unittest.mock import patch

from frozendict import frozendict
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QMainWindow, QStatusBar
from shiboken6 import isValid

from pyrolyze.backends.model import MountPointSpec, MountState
from pyrolyze.backends.mountable_engine import MountedMountableNode
from pyrolyze.compiler import load_transformed_namespace
from pyrolyze_qt6 import engine as qt_engine
from pyrolyze_qt6.native_host import NativePySide6Host, create_host, mount_root

Key = tuple[object, ...]
Attachment = tuple[object, Any, MountPointSpec, frozendict[str, Any]]


class PriorityProbe(qt_engine._PySide6MountableEngine):
    def _selector_values_satisfy_mount_point(
        self, mount_point: MountPointSpec, values: Mapping[str, Any]
    ) -> bool:
        if mount_point.apply_method_name == "setStatusBar" and "priority" in values:
            return values.keys() == {"priority"} and type(values["priority"]) is int
        return super()._selector_values_satisfy_mount_point(mount_point, values)

    def _build_mount_states_from_attachments(
        self, attachments: tuple[Attachment, ...]
    ) -> dict[Key, MountState]:
        # The engine keeps all raw attachments for subsequent reranking.
        # Both planning and application project the same physical winner.
        states = super()._build_mount_states_from_attachments(attachments)
        for key, state in states.items():
            if state.mount_point.apply_method_name != "setStatusBar":
                continue
            winner = max(state.objects, key=lambda ref: ref.mount_values.get("priority", 0))
            states[key] = replace(
                state, values=frozendict(), objects=(replace(winner, mount_values=frozendict()),)
            )
        return states

    def _apply_child_mount_states(
        self,
        parent: object,
        child_nodes: list[MountedMountableNode],
        mount_states: Mapping[Key, MountState],
        old_mount_states: Mapping[Key, MountState] | None,
    ) -> None:
        key = ("status_bar",)
        old = (old_mount_states or {}).get(key)
        new = mount_states.get(key)
        before = old.objects[0].value if old else None
        after = new.objects[0].value if new else None
        changed = isinstance(parent, QMainWindow) and before is not after
        if changed and before is not None and isValid(before):
            # Qt can delete the previous bar on replacement.
            before.hide()
            before.setParent(None)
        super()._apply_child_mount_states(parent, child_nodes, mount_states, old_mount_states)
        if changed and after is not None:
            after.show()


def experimental_host() -> NativePySide6Host:
    with patch.object(qt_engine, "_PySide6MountableEngine", PriorityProbe):
        return create_host()


SOURCE = """
from pyrolyze.api import mount, pyrolyze, use_state
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def contribution(ctrl, name, initial):
    priority, change = use_state(initial)
    ctrl[name] = change
    if priority is not None:
        with mount(Qt.mounts.status_bar(priority=priority)):
            with Qt.CQStatusBar(objectName=name):
                Qt.CQLabel(name)

@pyrolyze
def app(ctrl):
    with Qt.CQMainWindow():
        Qt.CQLabel("body")
        contribution(ctrl, "first", 0)
        contribution(ctrl, "second", 10)
"""


def exercise(reverse: bool) -> None:
    ctrl: dict[str, Any] = {}
    host = experimental_host()
    app = load_transformed_namespace(SOURCE, module_name="priority_probe")["app"]
    root = mount_root(app, ctrl, host=host)
    window = root.widget
    body = window.centralWidget()
    host.show()

    def check(expected: str | None) -> QStatusBar | None:
        for _ in range(6):
            host.app.processEvents()
            host.app.sendPostedEvents(None, QEvent.DeferredDelete)
        assert root.widget is window and not root.closed
        assert window.centralWidget() is body
        bars = window.findChildren(QStatusBar)
        assert [bar.objectName() for bar in bars] == ([] if expected is None else [expected])
        if not bars:
            return None
        assert bars[0] is window.statusBar() and bars[0].isVisible()
        return bars[0]

    def pair(first: int, second: int) -> None:
        edits = [("first", first), ("second", second)]
        for name, value in reversed(edits) if reverse else edits:
            ctrl[name](value)

    try:
        second = check("second")
        assert second is not None
        second.showMessage("retained")
        pair(5, 5)
        first = check("first")
        assert first is not None and not second.isVisible()
        assert second.currentMessage() == "retained"
        second.showMessage("updated while hidden")
        pair(-3, -1)
        assert check("second") is second
        assert second.currentMessage() == "updated while hidden" and not first.isVisible()
        ctrl["second"](None)
        assert check("first") is first
        assert not isValid(second)
        ctrl["first"](None)
        check(None)
        assert not isValid(first)
        ctrl["second"](0)
        revived = check("second")
        assert revived is not None and revived is not second
        ctrl["first"](10)
        active = check("first")
        assert active is not None and not revived.isVisible()
    finally:
        root.close()
    host.app.sendPostedEvents(None, QEvent.DeferredDelete)
    assert not isValid(active) and not isValid(revived)


ROUTED = """
from pyrolyze.api import advertise_mount, mount, mount_key, pyrolyze, use_state
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def window():
    with Qt.CQMainWindow():
        advertise_mount("base", target=Qt.mounts.status_bar, expose=True)
        advertise_mount("alert", target=Qt.mounts.status_bar(priority=10), expose=True)

@pyrolyze
def app(ctrl):
    show, update = use_state(True)
    ctrl["alert"] = update
    with window():
        with mount(mount_key("base")):
            Qt.CQStatusBar(objectName="base")
        if show:
            with mount(mount_key("alert")):
                Qt.CQStatusBar(objectName="alert")
"""


def exercise_defaults() -> None:
    # Two unranked contributors must retain a fallback after the last
    # explicitly ranked alert leaves. Enable ranking at the host.
    source = ROUTED.replace(
        '        if show:',
        '        with mount(mount_key("base")):\n'
        '            Qt.CQStatusBar(objectName="other")\n'
        '        if show:',
    )
    app = load_transformed_namespace(source, module_name="priority_defaults")["app"]
    ctrl: dict[str, Any] = {}
    host = experimental_host()
    root = mount_root(app, ctrl, host=host)
    try:
        host.show()
        assert root.widget.statusBar().objectName() == "alert"
        ctrl["alert"](False)
        for _ in range(6):
            host.app.processEvents()
        assert not root.closed and root.widget.statusBar().objectName() == "base"
    finally:
        root.close()

    # No policy on an ordinary host. Capacity is still enforced.
    plain = ROUTED.replace('status_bar(priority=10)', 'status_bar')
    app = load_transformed_namespace(plain, module_name="priority_plain")["app"]
    try:
        unexpected = mount_root(app, {}, host=create_host())
    except ValueError as error:
        assert "max_children=1" in str(error), error
    else:
        unexpected.close()
        raise AssertionError("unexpected implicit priority on ordinary host")


def exercise_routes() -> None:
    host = experimental_host()
    ctrl: dict[str, Any] = {}
    app = load_transformed_namespace(ROUTED, module_name="advertised_priority")["app"]
    root = mount_root(app, ctrl, host=host)
    try:
        host.show()
        for show in (True, False, True):
            ctrl["alert"](show)
            for _ in range(6):
                host.app.processEvents()
                host.app.sendPostedEvents(None, QEvent.DeferredDelete)
            bar = root.widget.statusBar()
            assert bar.objectName() == ("alert" if show else "base")
            assert bar.isVisible()
    finally:
        root.close()

    for variant, expected in (
        (ROUTED.replace('mount_key("base")', 'mount_key("missing")'), "missing"),
        (ROUTED.replace('status_bar(priority=10)', 'status_bar(priority=True)'), "priority"),
    ):
        invalid = load_transformed_namespace(variant, module_name="invalid_priority")["app"]
        try:
            unexpected = mount_root(invalid, {}, host=experimental_host())
        except (ValueError, RuntimeError) as error:
            assert expected in str(error), error
        else:
            unexpected.close()
            raise AssertionError(f"missing diagnostic for {expected}")


EXCHANGE = """
from pyrolyze.api import mount, mount_key, pyrolyze, use_state
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def menu():
    Qt.CQMenuBar(nativeMenuBar=False)

@pyrolyze
def third(ctrl):
    bad, update = use_state(False)
    ctrl["third"] = update
    if bad:
        with menu():
            with mount(mount_key("third-slot")):
                Qt.CQLabel("bad")

@pyrolyze
def panel(active):
    if active:
        Qt.CQStatusBar(objectName="first")
    else:
        Qt.CQLabel("original")
    Qt.CQAction("action")

@pyrolyze
def right(ctrl):
    phase, update = use_state(0)
    ctrl["right"] = update
    if phase == 1:
        if ctrl.pop("advance", False):
            update(2)
        Qt.CQStatusBar(objectName="second")
    elif phase == 2:
        Qt.CQLabel("latest")

@pyrolyze
def left(ctrl):
    active, update = use_state(False)
    ctrl["left"] = update
    with panel(active):
        pass
    right(ctrl)

@pyrolyze
def app(ctrl):
    with Qt.CQMainWindow():
        left(ctrl)
        third(ctrl)
"""


class Diagnostics(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.messages: list[str] = []

    def collect(self, error: BaseException) -> None:
        if isinstance(error, BaseExceptionGroup):
            for cause in error.exceptions:
                self.collect(cause)
        else:
            self.messages.append(str(error))

    def emit(self, record: logging.LogRecord) -> None:
        if record.exc_info and record.exc_info[1] is not None:
            self.collect(record.exc_info[1])


def check_recovery(reverse: bool) -> None:
    """Additional acceptance test. Reproduces the Transactional failure on core 3f14832."""
    host = experimental_host()
    ctrl: dict[str, Any] = {"advance": True}
    app = load_transformed_namespace(EXCHANGE, module_name="priority_exchange")["app"]
    root = mount_root(app, ctrl, host=host)
    window = root.widget
    logger = logging.getLogger("pyrolyze_qt6.native_host")
    errors = Diagnostics()
    logger.addHandler(errors)
    try:
        host.show()
        ctrl["third"](True)
        edits = [("left", True), ("right", 1)]
        for name, value in reversed(edits) if reverse else edits:
            ctrl[name](value)
        for _ in range(18):
            host.app.processEvents()
            host.app.sendPostedEvents(None, QEvent.DeferredDelete)
        assert not root.closed and root.widget is window
        result = (window.centralWidget().text(), window.statusBar().objectName())
        assert result == ("latest", "first"), (result, errors.messages)
        assert len(errors.messages) == 1 and "third-slot" in errors.messages[0], errors.messages
    finally:
        logger.removeHandler(errors)
        root.close()


if __name__ == "__main__":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    exercise_defaults()
    exercise_routes()
    for reverse in (False, True):
        exercise(reverse)
    print(os.environ.get("PYROLYZE_RUNTIME_MODE", "default"), "priority checks passed")
    if "--recovery" in sys.argv:
        check_recovery(reverse="--reverse" in sys.argv)
        print("recovery passed")
