"""The position of a failed authored call must not decide which siblings survive."""

import pytest

from tests.test_authored_container_native_boundaries import _run_qt, pytestmark as pytestmark


@pytest.mark.parametrize("mode", ["direct", "transactional"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("app_owned", [False, True])
@pytest.mark.parametrize("compete", [False, True])
@pytest.mark.parametrize("case", ["insert", "replace", "replace-call", "scroll", "layouts"])
def test_failed_placement_preserves_outer_claims(
    mode: str, reverse: bool, app_owned: bool, compete: bool, case: str,
) -> None:
    first = case in ("insert", "replace", "replace-call")
    scroll = case == "scroll"
    diagnostic = "no exposed mount matched" if first else (
        "'widget' exceeds" if scroll else "'layout' exceeds"
    )
    source = f"""
from pyrolyze.api import advertise_mount, default, mount, mount_key, pyrolyze, use_effect, use_state
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def panel(invalid):
    if {scroll!r}:
        with Qt.CQScrollArea(objectName="box"):
            advertise_mount("local", target=default, expose=True)
    else:
        with Qt.CQGroupBox(objectName="box"):
            if {not first!r}:
                advertise_mount("local", target=default, expose=True)
                if invalid:
                    Qt.CQHBoxLayout()
    if invalid:
        Qt.CQStatusBar(objectName="panel-status")

@pyrolyze
def owner(control, invalid):
    if not {app_owned!r}:
        invalid, invalidate = use_state(False)
        control["invalidate"] = invalidate
    if invalid or {not first!r}:
        with panel(invalid):
            with mount(mount_key("local")):
                if {scroll!r}:
                    Qt.CQLabel("original", objectName="child")
                    if invalid:
                        Qt.CQLabel("second")
                else:
                    Qt.CQVBoxLayout(objectName="child")
    elif {case == "replace"!r}:
        with Qt.CQGroupBox(objectName="box"):
            Qt.CQVBoxLayout(objectName="child")
    elif {case == "replace-call"!r}:
        with panel(False):
            Qt.CQVBoxLayout(objectName="child")

@pyrolyze
def sibling(control):
    visible, show = use_state(False)
    control["show"] = show
    use_effect(lambda: control["effects"].append(visible), deps=(visible,))
    if visible:
        if {compete!r}:
            Qt.CQStatusBar(objectName="sibling")
        else:
            Qt.CQMenuBar(objectName="sibling", nativeMenuBar=False)

@pyrolyze
def action(control):
    text, update = use_state("old")
    control["update"] = update
    Qt.CQAction("existing", toolTip=text)

@pyrolyze
def app(control):
    invalid, invalidate = use_state(False)
    if {app_owned!r}:
        control["invalidate"] = invalidate
    with Qt.CQMainWindow():
        owner(control, invalid)
        sibling(control)
        action(control)
"""
    _run_qt(mode, f"""
import logging
from PySide6.QtCore import QObject
from pyrolyze.compiler import load_transformed_namespace
from pyrolyze_qt6.native_host import mount_root

class Capture(logging.Handler):
    def emit(self, record):
        if record.exc_info:
            errors.append(str(record.exc_info[1]))

logging.getLogger("pyrolyze_qt6.native_host").addHandler(Capture())
errors = []
control = {{"effects": []}}
app = load_transformed_namespace({source!r}, module_name="placement_plan")["app"]
root = mount_root(app, control)
def drain():
    for _ in range(8):
        root.host.app.processEvents()
    root.context.run_pending_invalidations()
    root.reconcile()
try:
    window = root.widget
    central = window.centralWidget()
    child = window.findChild(QObject, "child")
    assert (child is None) == {case == "insert"!r}
    requests = [(control["invalidate"], True), (control["show"], True), (control["update"], "new")]
    for setter, value in reversed(requests) if {reverse!r} else requests:
        setter(value)
    drain()
    assert len(errors) == 1 and {diagnostic!r} in errors[0], errors
    assert root.widget is window and not root.closed
    assert window.centralWidget() is central and window.findChild(QObject, "child") is child
    assert window.findChild(QObject, "panel-status") is None
    assert window.actions()[0].toolTip() == "new"
    assert (window.findChild(QObject, "sibling") is None) == {compete!r}, control["effects"]
    assert control["effects"] == {[False] if compete else [False, True]!r}
    control["show"](False)
    control["invalidate"](False)
    drain()
    assert window.findChild(QObject, "sibling") is None
    assert control["effects"] == {[False] if compete else [False, True, False]!r}
    control["show"](True)
    drain()
    assert window.findChild(QObject, "sibling") is not None
    assert len(errors) == 1, errors
finally:
    root.close()
""")


def test_conflict_excludes_transitive_writers_only_in_same_keyed_instance() -> None:
    from pyrolyze.runtime.authored_mounts import recovery_role_groups

    first, second = ("cell", 1), ("cell", 2)
    shared = ("status",)
    changes = {
        "move": frozenset((first, shared)),
        "dependent": frozenset((shared,)),
        "other": frozenset((second,)),
    }
    assert recovery_role_groups(changes, frozenset((first,))) == (("other",),)


@pytest.mark.parametrize("mode", ["direct", "transactional"])
def test_displaced_placement_stays_with_failed_replacement(mode: str) -> None:
    # Actions are multi-valued. Capacity alone cannot identify a writer
    # competing with the rejected removal of an earlier action.
    source = """
from pyrolyze.api import pyrolyze, mount, mount_key, use_state, use_effect
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def panel():
    Qt.CQGroupBox()

@pyrolyze
def owner(control):
    change, update = use_state(0)
    control["set_left"] = update
    if change:
        with panel():
            with mount(mount_key("missing")):
                Qt.CQVBoxLayout()
    else:
        Qt.CQAction("original")

@pyrolyze
def sibling(control):
    add, update = use_state(0)
    control["set_right"] = update
    use_effect(lambda: control["right"].append(add), deps=(add,))
    if add:
        Qt.CQAction("competing")

@pyrolyze
def app(control):
    with Qt.CQMainWindow():
        owner(control)
        sibling(control)
"""
    from tests.test_authored_mount_revisions import _run_posted

    _run_posted(mode, False, source, """
    original = window.actions()[0]
    request(1)
    assert len(errors) == 1 and "missing" in errors[0], errors
    assert window.actions() == [original], control
    assert control["right"] == [0]
""")


@pytest.mark.parametrize("mode", ["direct", "transactional"])
@pytest.mark.parametrize("reverse", [False, True])
def test_queued_child_moves_between_hosts_with_one_lifetime(mode: str, reverse: bool) -> None:
    import json

    from tests.test_authored_container_mounts import DRIVER, MOVE_SOURCE
    from tests.test_direct_mode import FAKE_ENGINE_PREAMBLE, _run_py

    source = MOVE_SOURCE.replace("use_state", "use_state, use_effect", 1).replace(
        "    count, set_count = use_state(0)",
        """    def install():
        control["lifetime"].append("mount")
        return lambda: control["lifetime"].append("cleanup")
    use_effect(install, deps=())
    count, set_count = use_state(0)""",
    )
    driver = DRIVER.split("def update(", 1)[0].replace(
        'control = {"heading_runs": []}', 'control = {"heading_runs": [], "lifetime": []}',
    ) + f"""
update = control["set_count"]
for n, move in enumerate((True, False, True), 1):
    requests = [(control["set_move"], move), (update, n)]
    for setter, value in reversed(requests) if {reverse!r} else requests:
        setter(value)
    context.run_pending_invalidations()
    if not is_direct_mode():
        engine.update(node, context.committed_ui()[0])
    toolbar, main = snapshot(node.mountable)[1]
    expected = "action:" + str(n)
    assert (main if move else toolbar[1][0])[1][int(move)][0] == expected, (toolbar, main)
    assert control["lifetime"] == ["mount"]
context.unmount()
print("LIFETIME:" + json.dumps(control["lifetime"]))
"""
    result = _run_py(
        f"SOURCE = {source!r}\n" + driver,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": mode},
    )
    [line] = [line for line in result.stdout.splitlines() if line.startswith("LIFETIME:")]
    assert json.loads(line.removeprefix("LIFETIME:")) == ["mount", "cleanup"]


def test_direct_property_only_leaf_skips_nested_mount_preparation() -> None:
    from tests.test_authored_container_mounts import DRIVER, SOURCE
    from tests.test_direct_mode import FAKE_ENGINE_PREAMBLE, _run_py

    source = SOURCE.split("@pyrolyze\ndef heading", 1)[0] + """
@pyrolyze
def row(control):
    text, update = use_state("before")
    control["update"] = update
    Leaf(text=text)

@pyrolyze
def app(control):
    with Box(text="host"):
        row(control)
"""
    driver = DRIVER.split("def update(", 1)[0] + """
def unexpected_nested_preparation(*args, **kwargs):
    raise AssertionError("unchanged leaf entered nested mount preparation")

DirectRenderContext._prepare_nested_mounts = unexpected_nested_preparation
child = node.mountable.children[0]
control["update"]("after")
context.run_pending_invalidations()
assert node.mountable.children[0] is child and child.text == "after"
context.unmount()
"""
    _run_py(
        f"SOURCE = {source!r}\n" + driver,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": "direct"},
    )


@pytest.mark.parametrize("mode", ["direct", "transactional"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("app_owned", [False, True])
@pytest.mark.parametrize("central", [False, True])
@pytest.mark.parametrize("compete", [False, True])
def test_adjacent_output_belongs_to_failed_owner(
    mode: str, reverse: bool, app_owned: bool, central: bool, compete: bool,
) -> None:
    _check_adjacent(mode, reverse, app_owned, central, compete)


@pytest.mark.parametrize("mode", ["direct", "transactional"])
@pytest.mark.parametrize("after", [True, False])
@pytest.mark.parametrize("compete", [True, False])
@pytest.mark.parametrize("retained", [False, True])
def test_adjacent_component_shares_owner_placement(
    mode: str, after: bool, compete: bool, retained: bool,
) -> None:
    _check_adjacent(mode, False, True, False, compete, after=after, retained=retained)


@pytest.mark.parametrize("mode", ["direct", "transactional"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("after", [False, True])
@pytest.mark.parametrize("compete", [False, True])
def test_provider_driven_adjacent_output(mode: str, reverse: bool, after: bool, compete: bool) -> None:
    _check_adjacent(mode, reverse, True, False, compete, after=after, retained=True, provider=True)


@pytest.mark.parametrize(("mode", "fallback"), [("direct", False), ("transactional", False), ("transactional", True)])
@pytest.mark.parametrize("after", [False, True])
@pytest.mark.parametrize("compete", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
def test_retained_wrapper_forwards_provider_placement(
    mode: str, fallback: bool, after: bool, compete: bool, reverse: bool,
) -> None:
    _check_adjacent(
        mode, reverse, True, False, compete, after=after, retained=True, provider=True,
        wrapped=True, fallback=fallback,
    )


def _check_adjacent(
    mode: str, reverse: bool, app_owned: bool, central: bool, compete: bool, *, after: bool | None = None,
    retained: bool = False, provider: bool = False, wrapped: bool = False, fallback: bool = False,
) -> None:
    from tests.test_authored_mount_revisions import _run_posted

    source = f"""
from pyrolyze.api import pyrolyze, use_state, use_effect, mount, mount_key
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def panel():
    if {central!r}:
        Qt.CQStatusBar()
        Qt.CQAction("attached")
    else:
        Qt.CQGroupBox()

@pyrolyze
def sibling(control):
    show, update = use_state(0)
    control["set_right"] = update
    use_effect(lambda: control["right"].append(show), deps=(show,))
    if show:
        if not {compete!r}:
            Qt.CQMenuBar(nativeMenuBar=False)
        elif {central!r}:
            Qt.CQLabel("competitor")
        else:
            Qt.CQStatusBar()

@pyrolyze
def owner(control):
    show, update = use_state(0)
    control["set_left"] = update
    if show:
        if {central!r}:
            Qt.CQLabel("adjacent")
        else:
            Qt.CQStatusBar()
        with panel():
            with mount(mount_key("missing")):
                Qt.CQVBoxLayout()
"""
    if after is not None:
        head, remaining = source.split('        if False:\n            Qt.CQLabel("adjacent")')
        remaining = remaining.split("        with panel():", 1)[1]
        call = "        adjacent()\n"
        source = head + ("" if after else call) + "        with panel():" + remaining + (call if after else "")
        source = source.replace("@pyrolyze\ndef owner", """@pyrolyze
def adjacent():
    Qt.CQStatusBar()

@pyrolyze
def owner""")
    if app_owned:
        from textwrap import indent

        source = source.replace("def owner(control):", "def app(control):")
        head, body = source.rsplit("    if show:", 1)
        source = head + "    with Qt.CQMainWindow():\n" + indent("    if show:" + body, "    ")
        source += "        sibling(control)\n"
    else:
        source += """
@pyrolyze
def app(control):
    with Qt.CQMainWindow():
        owner(control)
        sibling(control)
"""
    if retained:
        source = source.replace("            adjacent()\n", "")
        source = source.replace("def adjacent():\n    Qt.CQStatusBar()", """def adjacent(active):
    if active:
        Qt.CQStatusBar()""")
        anchor = "        sibling(control)" if after else "        if show:"
        source = source.replace(anchor, "        adjacent(show)\n" + anchor)
    if provider:
        source = """
from pyrolyze.api import app_context_override, use_app_context
from pyrolyze.runtime import AppContextKey
""" + source.replace("@pyrolyze", 'FLAG = AppContextKey(debug_name="flag", factory=lambda _host: 0)\n\n@pyrolyze', 1)
        source = source.replace("adjacent(active):\n    if active:", "adjacent():\n    active = use_app_context(FLAG)\n    if active:").replace(
            "        adjacent(show)", "        with app_context_override[FLAG](show):\n            adjacent()"
        )
        source = source.replace("        if show:\n            with panel():", "        if show == 1:\n            with panel():")
        source = source.replace("adjacent()", "adjacent(control)").replace(
            "    active = use_app_context(FLAG)",
            "    active = use_app_context(FLAG)\n    use_effect(lambda: control['left'].append(active), deps=(active,))",
        )
        if wrapped:
            call = "    adjacent(control)"
            if fallback:
                call = "    with app_context_override[FLAG](None):\n        adjacent(control)"
            source = source.replace("            adjacent(control)", "            intermediate(control)").replace(
                "@pyrolyze\ndef app", f"@pyrolyze\ndef intermediate(control):\n{call}\n\n@pyrolyze\ndef app",
            )
    recovery = """
    assert control["left"] == [0], control
    control["set_right"](0)
    control["set_left"](2)
    drain()
    assert len(errors) == 1, errors
    assert len(window.findChildren(QStatusBar)) == 1 and not window.findChildren(QMenuBar)
    assert control["left"] == [0, 2], control
""" if provider else ""
    _run_posted(mode, reverse, source, f"""
    request(1)
    assert len(errors) == 1 and "missing" in errors[0], errors
    assert window.centralWidget() is None and not window.findChildren(QStatusBar), control
    assert bool(window.findChildren(QMenuBar)) == {not compete!r}
    assert control["right"] == {[0] if compete else [0, 1]!r}, control
""" + recovery)


@pytest.mark.parametrize("mode", ["direct", "transactional"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("row", [1, 3])
@pytest.mark.parametrize(("adjacent_first", "scope"), [
    (None, None), (False, None), (True, None), (False, "override"), (True, "override"),
    (False, "directive"), (True, "directive"),
])
def test_retained_invocation_uses_proposed_grid_selector(
    mode: str, reverse: bool, row: int, adjacent_first: bool | None, scope: str | None,
) -> None:
    from tests.test_authored_mount_revisions import _run_posted

    adjacent = """    with mount(Qt.mounts.widget(row=move, column=0, rowSpan=1, columnSpan=1)):
        Qt.CQLabel("moving")
"""
    if scope:
        from textwrap import indent

        wrapper = (
            "app_context_override[KEY](1)" if scope == "override"
            else "mount(Qt.mounts.widget(row=4, column=0, rowSpan=1, columnSpan=1))"
        )
        adjacent = f"    with {wrapper}:\n" + indent(adjacent, "    ")
    source = f"""
from pyrolyze.api import pyrolyze, mount, mount_key, use_state, use_effect
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def panel():
    Qt.CQGroupBox(objectName="panel")

@pyrolyze
def left(control):
    move, update = use_state(0)
    control["set_left"] = update
{adjacent if adjacent_first else ""}    with mount(Qt.mounts.widget(row={"move" if adjacent_first is None else 2}, column=0, rowSpan=1, columnSpan=1)):
        with panel():
            if move:
                with mount(mount_key("missing")):
                    Qt.CQVBoxLayout()
{adjacent if adjacent_first is False else ""}
@pyrolyze
def right(control):
    show, update = use_state(0)
    control["set_right"] = update
    use_effect(lambda: control["right"].append(show), deps=(show,))
    if show:
        with mount(Qt.mounts.widget(row={row}, column=0, rowSpan=1, columnSpan=1)):
            Qt.CQLabel("competitor")

@pyrolyze
def app(control):
    with Qt.CQMainWindow():
        with Qt.CQWidget():
            with Qt.CQGridLayout():
                left(control)
                right(control)
"""
    if scope == "override":
        source = """
from pyrolyze.api import app_context_override
from pyrolyze.runtime import AppContextKey
""" + source.replace("@pyrolyze", 'KEY = AppContextKey(debug_name="constant", factory=lambda _host: 0)\n\n@pyrolyze', 1)
    _run_posted(mode, reverse, source, f"""
    grid = window.centralWidget().layout()
    box = grid.itemAtPosition(0, 0).widget()
    request(1)
    assert len(errors) == 1 and "missing" in errors[0], errors
    assert grid.itemAtPosition(0, 0).widget() is box
    assert (grid.itemAtPosition({row}, 0) is None) == {row == 1!r}, control
    assert control["right"] == {[0] if row == 1 else [0, 1]!r}, control
""")

@pytest.mark.parametrize("reverse", [False, True])
def test_transactional_retire_queued_reader_with_override_change(reverse: bool) -> None:
    from tests.test_authored_mount_revisions import _run_posted

    source = """
from pyrolyze.api import app_context_override, pyrolyze, use_app_context, use_state, use_effect
from pyrolyze.runtime import AppContextKey
from pyrolyze_qt6 import PySide6UiLibrary as Qt
KEY = AppContextKey(debug_name="flag", factory=lambda _host: 0)

@pyrolyze
def reader(control):
    value, refresh = use_state(0)
    control["set_right"] = refresh
    active = use_app_context(KEY)
    use_effect(lambda: control["right"].append(value), deps=(value,))
    Qt.CQLabel("reader")

@pyrolyze
def app(control):
    show, update = use_state(0)
    control["set_left"] = update
    with Qt.CQMainWindow():
        with app_context_override[KEY](show):
            if show != 2:
                reader(control)
"""
    _run_posted("transactional", reverse, source, """
    assert window.centralWidget().text() == "reader"
    request(2)
    drain()
    assert errors == [], errors
    assert window.centralWidget() is None and control["right"] == [0], control
    control["set_left"](3)
    drain()
    assert not errors and window.centralWidget().text() == "reader"
    assert control["right"] == [0, 0], control
""")
