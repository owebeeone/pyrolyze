"""Independent invalid placements on the same Qt window retain separate ownership."""

import pytest

from tests.test_authored_mount_revisions import _run_posted, pytestmark as pytestmark


@pytest.mark.parametrize("mode", ["direct", "transactional"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("case", ["central", "menu", "successor", "same-name", "capacity"])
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
        if {case == "capacity"!r}:
            with panel(False):
                pass
        else:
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
    assert len(errors) == 2, errors
    if {case == "capacity"!r}:
        assert sum("no exposed mount matched" in e and "local" in e for e in errors) == 1, errors
        assert sum("central_widget" in e and "exceeds" in e for e in errors) == 1, errors
    else:
        assert all("no exposed mount matched" in e for e in errors), errors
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


@pytest.mark.parametrize("mode", ["direct", "transactional"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("single_owner", [False, True])
def test_two_failed_invocations_under_one_queued_ancestor(
    mode: str, reverse: bool, single_owner: bool,
) -> None:
    source = f"""
from pyrolyze.api import mount, mount_key, pyrolyze, use_effect, use_state
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def status():
    Qt.CQStatusBar()

@pyrolyze
def box():
    Qt.CQGroupBox()

@pyrolyze
def child(control, phase):
    if not {single_owner!r}:
        phase, update = use_state(0)
        control["set_right"] = update
    use_effect(lambda: control["right"].append(phase), deps=(phase,))
    if phase == 1:
        with box():
            with mount(mount_key("box-slot")):
                Qt.CQVBoxLayout()
    elif phase == 2:
        Qt.CQGroupBox(objectName="accepted")

@pyrolyze
def competitor(control):
    active, update = use_state(0)
    control["compete"] = update
    use_effect(lambda: control.setdefault("effects", []).append(active), deps=(active,))
    if active:
        Qt.CQStatusBar(objectName="competitor")

@pyrolyze
def app(control):
    value, update = use_state(0)
    control["set_left"] = update
    use_effect(lambda: control["left"].append(value), deps=(value,))
    with Qt.CQMainWindow():
        if value == 1:
            with status():
                with mount(mount_key("status-slot")):
                    Qt.CQLabel("unroutable")
        child(control, value if {single_owner!r} else 0)
        competitor(control)
"""
    _run_posted(mode, reverse, source, f"""
    updates = [control["set_left"], control["compete"]]
    if not {single_owner!r}:
        updates.insert(1, control["set_right"])
    for update in reversed(updates) if {reverse!r} else updates:
        update(1)
    drain()
    assert len(errors) == 2, (errors, control)
    assert sum("status-slot" in e for e in errors) == 1 and sum("box-slot" in e for e in errors) == 1, errors
    assert not window.findChildren(QStatusBar) and window.centralWidget() is None
    assert control["effects"] == control["left"] == control["right"] == [0], control
    if {single_owner!r}:
        control["compete"](0)
    control[{"set_left" if single_owner else "set_right"!r}](2)
    drain()
    assert window.centralWidget().objectName() == "accepted"
    assert not window.findChildren(QStatusBar)
    drain()
    assert len(errors) == 2 and control["effects"] == [0] and control["right"] == [0, 2], (errors, control)
""")


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("case", [
    "shared", "corrected", "child-only", "independent",
    "actions", "swap-action", "correct-action", "blocked-child", "retry-child",
    "equal-actions", "equal-child-only", "equal-retry-child", "parent-successor", "changed-input",
    "tuple-equal", "raising-equality", "builtin-actions", "builtin-retry-child",
    "event-actions", "event-retry-child", "bound-actions", "nested-corrected", "blocked-menu",
])
def test_transactional_recovery_distinguishes_shared_and_child_only_placements(
    reverse: bool, case: str,
) -> None:
    """A failed menu route forces recovery of a parent and its queued child."""
    computed = case.startswith("equal-")
    parent_successor = case == "parent-successor"
    changed_input = case == "changed-input"
    bound = case == "bound-actions"
    builtin = case.startswith("builtin-")
    event = builtin or bound or case.startswith("event-")
    nested = case == "nested-corrected"
    replacement = case in ("tuple-equal", "raising-equality")
    raises = case == "raising-equality"
    blocked_menu = case == "blocked-menu" or replacement
    if computed or event or nested:
        case = case.split("-", 1)[1]
    if blocked_menu:
        case = "correct-action"
    if parent_successor:
        case = "blocked-child"
    if changed_input:
        case = "independent"
    urgent = "active == 2" if computed else "active == 1" if changed_input else "False"
    handler = ", on_click=click" if event else ""
    if bound:
        handler = ", on_click=(second if active >= 2 else first).click"
    if builtin:
        handler = ", on_click=(second if active >= 2 else first).clear"
    source = f"""
from pyrolyze.api import PyrolyzeHandler, mount, mount_key, pyrolyze, use_effect, use_state
from pyrolyze_qt6 import PySide6UiLibrary as Qt

class Receiver:
    def __init__(self):
        self.calls = 0

    def click(self):
        self.calls += 1

class Replacement(Receiver):
    def __call__(self):
        self.click()

    def __eq__(self, other):
        if {raises!r}:
            return other.active
        return isinstance(other, tuple)

first, second = {"([1], [1])" if builtin else "(Receiver(), Receiver())"}
changed = Replacement()

def click():
    pass

@pyrolyze
def menu():
    Qt.CQMenuBar(nativeMenuBar=False)

@pyrolyze
def unrelated(control):
    invalid, update = use_state(False)
    control["invalidate"] = update
    if invalid:
        with menu():
            with mount(mount_key("third-slot")):
                Qt.CQLabel("bad")

@pyrolyze
def panel(active):
    if active:
        if {case in ("child-only", "actions", "retry-child")!r}:
            Qt.CQMenuBar(nativeMenuBar=False)
        elif {case in ("independent", "blocked-child")!r}:
            Qt.CQAction("extra")
        else:
            Qt.CQStatusBar(objectName="parent")
    else:
        Qt.CQLabel("original")
    Qt.CQAction("action")

@pyrolyze
def child(control, urgent{", *, on_click: PyrolyzeHandler[[], None]" if event else ""}):
    phase, update = use_state(0)
    control["set_right"] = update
    use_effect(lambda: control["right"].append(phase), deps=(phase,))
    if phase == 1:
        if {case in ("corrected", "correct-action", "retry-child")!r} and control.pop("advance", False):
            update(2)
        if {case == "blocked-child"!r}:
            Qt.CQMenuBar(nativeMenuBar=False)
        elif {case == "actions"!r}:
            Qt.CQAction("urgent" if urgent else "child action"{", on_triggered=on_click" if event else ""})
        else:
            Qt.CQStatusBar(objectName="selected" if urgent else "child")
    elif phase == 2 and {case != "retry-child"!r}:
        Qt.CQLabel("latest")

@pyrolyze
def additional(control{", *, on_click: PyrolyzeHandler[[], None]" if replacement else ""}):
    active, update = use_state(0)
    control["extra"] = update
    use_effect(lambda: control.setdefault("effects", []).append(active), deps=(active,))
    if active:
        if {blocked_menu!r}:
            {"Qt.CQAction('replacement', on_triggered=on_click)" if replacement else ""}
            Qt.CQMenuBar(nativeMenuBar=False)
        else:
            Qt.CQAction("additional")

@pyrolyze
def parent(control):
    active, update = use_state(0)
    control["set_left"] = update
    use_effect(lambda: control["left"].append(active), deps=(active,))
    if {nested or blocked_menu!r}:
        ticker, tick = use_state(0)
        control["tick"] = tick
        use_effect(lambda: control.setdefault("ticks", []).append(ticker), deps=(ticker,))
    if {parent_successor!r} and active == 1:
        update(2)
    with panel(active):
        pass
    child(control, {urgent}{handler})
    {"unrelated(control)" if nested else ""}
    if {case in ("actions", "swap-action", "correct-action")!r}:
        additional(control{", on_click=changed if ticker else first.click" if replacement else ""})

@pyrolyze
def app(control):
    control["receivers"] = (first, second)
    control["replacement"] = changed
    with Qt.CQMainWindow():
        if {case == "retry-child"!r}:
            Qt.CQStatusBar(objectName="incumbent")
        parent(control)
        {"" if nested else "unrelated(control)"}
"""
    _run_posted("transactional", reverse, source, f"""
    original = window.centralWidget()
    incumbent = window.findChild(QStatusBar, "incumbent")
    control["invalidate"](True)
    updates = [(control["set_left"], 1), (control["set_right"], {2 if case == "swap-action" else 1})]
    if "extra" in control:
        updates.append((control["extra"], 1))
    for update, value in reversed(updates) if {reverse!r} else updates:
        update(value)
    drain()
    drain()
    assert sum("third-slot" in e for e in errors) == 1, errors
    assert not window.findChildren(QMenuBar)
    actions = [action.text() for action in window.actions()]
    if "extra" in control:
        assert control["effects"] == {[0] if blocked_menu else [0, 1]}, control
    if {case == "actions"!r}:
        assert actions == ["action", "child action", "additional"], actions
        assert len(errors) == 1 and window.centralWidget() is original
        assert control["left"] == [0] and control["right"] == [0, 1], control
        if {bound or builtin!r}:
            first, second = control["receivers"]
            def dispatch():
                window.actions()[1].trigger()
                if {builtin!r}:
                    cleared = not first, not second
                    first[:] = second[:] = [1]
                    return cleared
                delivered = bool(first.calls), bool(second.calls)
                first.calls = second.calls = 0
                return delivered
            assert dispatch() == (True, False)
            # A rejected handler replacement cannot change the live action.
            control["invalidate"](False)
            drain()
            control["invalidate"](True)
            control["set_left"](2)
            drain()
            assert dispatch() == (True, False)
            assert len(errors) == 2, errors
            control["invalidate"](False)
            control["set_left"](3)
            drain()
            assert dispatch() == (False, True)
            assert len(errors) == 2, errors
    elif {case == "blocked-child"!r}:
        assert len(errors) == 1 and actions == ["extra", "action"], (errors, actions)
        assert window.centralWidget() is None
        assert control["left"][-1] == {2 if parent_successor else 1} and control["right"] == [0], control
        control["set_right"](2)
        drain()
        assert window.centralWidget().text() == "latest"
        assert control["right"] == [0, 2] and len(errors) == 1, (control, errors)
    elif {case == "retry-child"!r}:
        assert len(errors) == 2 and sum("status_bar" in e for e in errors) == 1, errors
        assert window.centralWidget() is original and window.statusBar() is incumbent
        assert control["left"] == [0] and control["right"] == [0, 2], control
    elif {case in ("child-only", "independent")!r}:
        assert len(errors) == 1, errors
        assert window.statusBar().objectName() == {"selected" if changed_input else "child"!r}
        assert control["right"] == [0, 1], control
        if {case == "independent"!r}:
            assert window.centralWidget() is None and control["left"] == [0, 1], control
            assert actions == ["extra", "action"]
        else:
            assert window.centralWidget() is original and control["left"] == [0], control
    else:
        conflicts = {int(case != "swap-action")}
        assert len(errors) == 1 + conflicts and sum("status_bar" in e for e in errors) == conflicts, errors
        if "extra" in control:
            assert actions == {["action"] if blocked_menu else ["action", "additional"]}
        if {case != "shared"!r}:
            assert window.centralWidget().text() == "latest"
            assert window.statusBar().objectName() == "parent"
            assert control["left"] == [0, 1] and control["right"] == [0, 2], control
            if {blocked_menu or nested!r}:
                control["tick"](1)
                drain()
                drain()
                assert control["ticks"] == [0, 1] and len(errors) == 2, (control, errors)
                if {replacement!r}:
                    assert len(window.findChildren(QMenuBar)) == 1
                    assert control["effects"] == [0, 1]
                    window.actions()[-1].trigger()
                    assert control["replacement"].calls == 1
                else:
                    assert not window.findChildren(QMenuBar)
            if {blocked_menu and not replacement!r}:
                assert control["effects"] == [0]
                control["extra"](2)
                drain()
                assert control["effects"] == [0, 2] and len(window.findChildren(QMenuBar)) == 1
                assert len(errors) == 2, errors
            if {nested!r}:
                control["invalidate"](False)
                drain()
                control["invalidate"](True)
                drain()
                assert sum("third-slot" in e for e in errors) == 2, errors
        else:
            assert window.centralWidget() is original and not window.findChildren(QStatusBar)
            assert control["left"] == control["right"] == [0], control
""")


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("nested", [False, True])
@pytest.mark.parametrize("case", [
    "plain", "collision", "withdraw", "ticker", "route", "both",
    "route-status", "both-status", "route-label", "both-label",
])
def test_transactional_capacity_during_independent_recovery(
    reverse: bool, nested: bool, case: str,
) -> None:
    """A missing menu route must not strand a newly eligible central widget."""
    _check_capacity_recovery(reverse, nested, case)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("nested", [False, True])
@pytest.mark.parametrize("case", ["route-status", "both-status", "route-label", "both-label"])
@pytest.mark.parametrize("wrapper_index", [1, 2])
@pytest.mark.parametrize("replace_status", [False, True], ids=["effect", "replacement"])
def test_transactional_capacity_with_queued_wrapper(
    reverse: bool, nested: bool, case: str, wrapper_index: int, replace_status: bool,
) -> None:
    """An independent wrapper update must not cause a second menu error."""
    _check_capacity_recovery(reverse, nested, case, wrapper_index, replace_status)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("nested", [False, True])
@pytest.mark.parametrize("wrapper_index", [1, 2])
@pytest.mark.parametrize("case, action", [
    ("route-label", False), ("route-label", True), ("route-status", True),
])
def test_transactional_independent_wrapper_placement(
    reverse: bool, nested: bool, wrapper_index: int, case: str, action: bool,
) -> None:
    """A blocked child without a successor must not strand a disjoint placement."""
    _check_capacity_recovery(
        reverse, nested, case, wrapper_index, independent=True, add_action=action,
    )


def test_transactional_wrapper_can_append_to_retained_actions() -> None:
    _check_capacity_recovery(
        False, False, "route-label", 1, independent=True, add_action=True, prior_action=True,
    )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("nested", [False, True])
@pytest.mark.parametrize("wrapper_index", [1, 2])
@pytest.mark.parametrize("case", ["route-label", "both-label"])
def test_transactional_capacity_with_owner_status(
    reverse: bool, nested: bool, wrapper_index: int, case: str,
) -> None:
    """A bar retained by the releasing owner also occupies the slot during rollback."""
    _check_capacity_recovery(
        reverse, nested, case, wrapper_index, replace_status=True, owner_status=True,
    )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("nested", [False, True])
@pytest.mark.parametrize("wrapper_index", [1, 2])
@pytest.mark.parametrize("separate_child, replace", [
    (False, True), (False, False), (True, True),
], ids=["replace", "remove", "handoff"])
def test_transactional_capacity_with_independent_descendant(
    reverse: bool, nested: bool, wrapper_index: int, separate_child: bool, replace: bool,
) -> None:
    """An independently scheduled descendant controls its own accepted bar."""
    _check_capacity_recovery(
        reverse, nested, "route-label", wrapper_index, replace_status=replace,
        independent=True, nested_wrapper=not separate_child, withdraw_bar=separate_child,
    )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("nested", [False, True])
@pytest.mark.parametrize("wrapper_index", [1, 2])
@pytest.mark.parametrize("case", ["route-label", "both-label"])
@pytest.mark.parametrize("owner, pass_visible", [
    (True, False), (True, True), (False, False),
], ids=["conditional", "argument", "waiter"])
def test_transactional_capacity_with_effect_only_descendant(
    reverse: bool, nested: bool, wrapper_index: int, case: str, owner: bool, pass_visible: bool,
) -> None:
    """The parent still controls the slot when the child only updates an effect."""
    _check_capacity_recovery(
        reverse, nested, case, wrapper_index, replace_status=True,
        owner_status=owner, helper_effect=True, pass_visible=pass_visible,
    )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("nested", [False, True])
@pytest.mark.parametrize("wrapper_index", [1, 2])
@pytest.mark.parametrize("case", ["route-label", "both-label"])
def test_transactional_capacity_with_competing_descendant(
    reverse: bool, nested: bool, wrapper_index: int, case: str,
) -> None:
    """Visibility from the parent resolves two otherwise competing replacements."""
    _check_capacity_recovery(
        reverse, nested, case, wrapper_index, replace_status=True, owner_status=True,
        helper_effect=True, pass_visible=True, helper_replaces=True,
    )


def test_transactional_capacity_without_parent_retry() -> None:
    _check_capacity_recovery(
        False, False, "route-label", 1, replace_status=True, owner_status=True,
        helper_effect=True, pass_visible=True, helper_replaces=True, independent=True,
    )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("nested", [False, True])
@pytest.mark.parametrize("wrapper_index", [1, 2])
@pytest.mark.parametrize("case", ["route-label", "both-label"])
@pytest.mark.parametrize("blocked_retry", [False, True])
def test_transactional_capacity_with_persistent_conflict(
    reverse: bool, nested: bool, wrapper_index: int, case: str, blocked_retry: bool,
) -> None:
    """A retry must account for an unresolved conflict even if another route fails first."""
    _check_capacity_recovery(
        reverse, nested, case, wrapper_index, replace_status=True, owner_status=True,
        helper_effect=True, pass_visible=True, helper_replaces=True,
        persistent=True, blocked_retry=blocked_retry,
    )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("wrapper_index", [1, 2])
@pytest.mark.parametrize("case", ["route-label", "both-label"])
@pytest.mark.parametrize("nested,central_first", [(False, True), (False, False), (True, False)])
def test_transactional_status_conflict_survives_unrelated_retry(
    reverse: bool, wrapper_index: int, case: str, nested: bool, central_first: bool,
) -> None:
    """Neither a central diagnostic nor a successful parent settles the two bar writers."""
    _check_capacity_recovery(
        reverse, nested, case, wrapper_index, replace_status=True, owner_status=True,
        helper_effect=True, pass_visible=True, helper_replaces=True, persistent=True,
        blocked_retry=True, central_first=central_first, recover_parent=not central_first,
    )


def _check_capacity_recovery(
    reverse: bool, nested: bool, case: str, wrapper_index: int | None = None,
    replace_status: bool = False, *, independent: bool = False, add_action: bool = False,
    prior_action: bool = False, owner_status: bool = False,
    nested_wrapper: bool = False, withdraw_bar: bool = False,
    helper_effect: bool = False, pass_visible: bool = False, helper_replaces: bool = False,
    persistent: bool = False, blocked_retry: bool = False,
    central_first: bool = False, recover_parent: bool = False,
) -> None:
    case, _, extra = case.partition("-")
    competing = case != "plain"
    unresolved = persistent or (helper_replaces and independent)
    expected_errors = (5 if extra else 4 if competing else 2) + int(unresolved) + int(blocked_retry)
    withdraw = case not in ("plain", "collision")
    ticker = case in ("ticker", "both")
    route_failure = case in ("route", "both")
    source = f"""
from pyrolyze.api import mount, mount_key, pyrolyze, use_effect, use_state
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def panel():
    Qt.CQLabel("panel")
    if {not add_action!r}:
        Qt.CQAction("panel action")

@pyrolyze
def helper(control, visible):
    ticked, update = use_state(False)
    control["helper"] = update
    use_effect(lambda: control.setdefault("helper_ticks", []).append(ticked), deps=(ticked,))
    if visible or ({persistent!r} and ticked):
        if {helper_replaces!r} and ticked:
            Qt.CQStatusBar(objectName="ticked")
        else:
            Qt.CQStatusBar(objectName="original")

@pyrolyze
def plain(control):
    moved, update = use_state(False)
    control["move"] = update
    use_effect(lambda: control["left"].append(moved), deps=(moved,))
    if moved:
        Qt.CQLabel("plain")
    elif {not owner_status and (not independent or add_action)!r}:
        if {helper_effect!r}:
            helper(control, True)
        else:
            Qt.CQStatusBar(objectName="original")
        if {prior_action!r}:
            Qt.CQAction("prior")

@pyrolyze
def extra_panel():
    if {extra == "status"!r}:
        Qt.CQStatusBar()
    else:
        Qt.CQLabel("extra")

@pyrolyze
def competitor(control):
    moved, update = use_state(False)
    control["compete"] = update
    use_effect(lambda: control["right"].append(moved), deps=(moved,))
    if moved == 1:
        if control.get("withdraw", False):
            if {not independent!r}:
                control.pop("withdraw")
                update(2)
            if {ticker!r}:
                control["tick"](False)
            if {route_failure!r}:
                with panel():
                    with mount(mount_key("other-slot")):
                        Qt.CQLabel("nested")
                if {bool(extra)!r}:
                    with extra_panel():
                        with mount(mount_key("extra-slot")):
                            Qt.CQLabel("nested extra")
            else:
                Qt.CQLabel("competitor")
        else:
            Qt.CQLabel("competitor")
    elif moved == 2 and {central_first!r}:
        Qt.CQLabel("still competing")
    elif moved == 2 and {blocked_retry!r}:
        with {"menu" if recover_parent else "panel"}():
            with mount(mount_key("new-slot")):
                Qt.CQLabel("blocked retry")

@pyrolyze
def wrapper(control):
    value, update = use_state(False)
    control["wrap"] = update
    use_effect(lambda: control.setdefault("wrapper", []).append(value), deps=(value,))
    if value:
        if {add_action!r}:
            Qt.CQAction("independent")
        elif {replace_status or (independent and not nested_wrapper)!r}:
            Qt.CQStatusBar(objectName="replacement")
    elif {nested_wrapper!r}:
        Qt.CQStatusBar(objectName="original")
    competitor(control)

@pyrolyze
def status_child(control):
    visible, update = use_state(True)
    control["hide"] = update
    use_effect(lambda: control.setdefault("visibility", []).append(visible), deps=(visible,))
    if visible:
        Qt.CQStatusBar(objectName="original")

@pyrolyze
def owner(control):
    visible, update = use_state(True)
    control["gate"] = update
    if {pass_visible!r}:
        helper(control, {"True" if recover_parent else "visible"})
    if visible:
        if {owner_status and not pass_visible!r}:
            if {helper_effect!r}:
                helper(control, True)
            else:
                Qt.CQStatusBar(objectName="original")
        with panel():
            pass
    if {nested!r}:
        plain(control)
    if {nested_wrapper!r}:
        wrapper(control)
    if {withdraw_bar!r}:
        status_child(control)

@pyrolyze
def menu():
    Qt.CQMenuBar(nativeMenuBar=False)

@pyrolyze
def unrelated(control):
    invalid, update = use_state(False)
    control["invalidate"] = update
    if invalid:
        with menu():
            with mount(mount_key("third-slot")):
                Qt.CQLabel("bad")

@pyrolyze
def app(control):
    if {ticker!r}:
        value, tick = use_state(True)
        control["tick"] = tick
        use_effect(lambda: control.setdefault("ticks", []).append(value), deps=(value,))
    with Qt.CQMainWindow():
        if {central_first!r}:
            plain(control)
        owner(control)
        if not {nested or central_first!r}:
            plain(control)
        if {wrapper_index is not None and not nested_wrapper!r}:
            wrapper(control)
        elif {competing and not nested_wrapper!r}:
            competitor(control)
        unrelated(control)
"""
    _run_posted("transactional", reverse, source, f"""
    original = window.centralWidget()
    status = window.statusBar() if {not independent or add_action!r} else None
    if {nested_wrapper or withdraw_bar!r}:
        assert window.statusBar().objectName() == "original"
    control["move"](True)
    drain()
    assert len(errors) == 1 and "central_widget" in errors[0], errors
    if {competing!r}:
        control["compete"](True)
        drain()
        assert len(errors) == 2 and "central_widget" in errors[1], errors
    assert window.centralWidget() is original and control["left"] == [False]
    control["withdraw"] = {withdraw!r}
    updates = [(control["gate"], False), (control["invalidate"], True)]
    if {wrapper_index is not None!r}:
        updates.insert({wrapper_index!r}, (control["wrap"], True))
    if {withdraw_bar!r}:
        updates.insert(1, (control["hide"], False))
    if {helper_effect!r}:
        updates.insert(1, (control["helper"], True))
    for update, value in reversed(updates) if {reverse!r} else updates:
        update(value)
    drain()
    drain()
    if {wrapper_index is not None and not unresolved!r}:
        assert control["wrapper"] == [False, True], control
    assert sum("third-slot" in error for error in errors) == 1, errors
    if {competing!r}:
        assert len(errors) == {expected_errors}, errors
        assert sum("central_widget" in e for e in errors) == {2 if route_failure and not central_first else 3}, errors
        assert sum("other-slot" in e for e in errors) == {int(route_failure)}, errors
        assert sum("extra-slot" in e for e in errors) == {int(bool(extra))}, errors
    # Qt also defers disposal of an implicit empty status bar.
    from PySide6.QtCore import QCoreApplication, QEvent
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    if {unresolved!r}:
        for repair in (False, True):
            if repair:
                control["invalidate"](False)
                drain()
            if {recover_parent!r}:
                assert window.centralWidget().text() == "plain"
            else:
                assert window.centralWidget() is original
            assert window.statusBar().objectName() == "original"
            assert control["wrapper"] == control["helper_ticks"] == [False], control
            assert control["left"] == {[False, True] if recover_parent else [False]!r}, control
            assert control["right"] == {[False, 2] if persistent and not blocked_retry else [False]!r}, control
            assert len(errors) == {expected_errors} and sum("status_bar" in e for e in errors) == 1, errors
            assert sum("new-slot" in e for e in errors) == {int(blocked_retry and not central_first)}, errors
    elif {independent!r}:
        def check_independent():
            assert window.centralWidget() is original
            assert control["wrapper"] == [False, True] and control["left"] == control["right"] == [False], control
            if {add_action!r}:
                assert window.statusBar() is status
                *previous, action = window.actions()
                assert [a.text() for a in previous] == {["prior"] if prior_action else []!r}
                assert action.text() == "independent"
                return action
            if {withdraw_bar!r}:
                assert control["visibility"] == [True, False], control
            if {nested_wrapper and not replace_status!r}:
                assert not window.findChildren(QStatusBar)
                return None
            bar, = window.findChildren(QStatusBar)
            assert bar.objectName() == "replacement" and window.statusBar() is bar
            return bar
        added = check_independent()
        control["invalidate"](False)
        drain()
        assert len(errors) == {expected_errors} and check_independent() is added, (errors, control)
    elif {competing and not withdraw!r}:
        assert window.centralWidget() is original and window.statusBar() is status
        assert control["left"] == control["right"] == [False], control
    else:
        assert len(errors) == {expected_errors}, errors
        assert window.centralWidget() is not None and window.centralWidget().text() == "plain", control
        assert control["left"] == [False, True], control
        if {replace_status!r}:
            replacement, = window.findChildren(QStatusBar)
            assert replacement.objectName() == "replacement" and window.statusBar() is replacement
        else:
            assert not window.findChildren(QStatusBar)
        control["invalidate"](False)
        drain()
        assert len(errors) == {expected_errors} and control["left"] == [False, True], (errors, control)
        if {replace_status!r}:
            assert window.statusBar() is replacement
        if {withdraw!r}:
            assert control["right"] == [False, 2], control
        if {wrapper_index is not None!r}:
            assert control["wrapper"] == [False, True], control
        if {helper_effect!r}:
            assert control["helper_ticks"] == [False, True], control
        if {ticker!r}:
            assert control["ticks"] == [True, False], control
""")


@pytest.mark.parametrize("mode", ["direct", "transactional"])
@pytest.mark.parametrize("reverse", [False, True])
def test_changed_caller_bodies_under_retained_calls(mode: str, reverse: bool) -> None:
    status = """
        with status():
            if value in (1, 2):
                with mount(mount_key("status-slot")):
                    Qt.CQLabel("bad")"""
    box = """
        with box():
            if value in (1, 3):
                with mount(mount_key("box-slot")):
                    Qt.CQVBoxLayout()"""
    source = """
from pyrolyze.api import mount, mount_key, pyrolyze, use_state
from pyrolyze_qt6 import PySide6UiLibrary as Qt

@pyrolyze
def status():
    Qt.CQStatusBar()

@pyrolyze
def box():
    Qt.CQGroupBox()

@pyrolyze
def app(control):
    value, update = use_state(0)
    control["change"] = update
    with Qt.CQMainWindow(windowTitle=str(value)):
""" + (box + status if reverse else status + box)
    _run_posted(mode, reverse, source, """
    center, bar = window.centralWidget(), window.statusBar()
    for value, expected in [(1, ["status-slot", "box-slot"]), (2, ["status-slot"]), (3, ["box-slot"]), (4, [])]:
        errors.clear()
        control["change"](value)
        drain()
        assert len(errors) == len(expected), errors
        assert all(sum(name in error for error in errors) == 1 for name in expected), errors
        assert window.windowTitle() == ("4" if value == 4 else "0")
        assert window.centralWidget() is center and window.statusBar() is bar
""")
