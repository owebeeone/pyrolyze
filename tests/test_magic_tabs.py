#@pyrolyze
"""Controller-only checks for the first Magic Tabs lifecycle slice."""

import pytest

from pyrolyze.api import pyrolyze
from pyrolyze.magic_tabs import Applied, BindRequest, LayoutVariant, PaneGroup, Rejected, TabBinding, TabClosed, Unchanged, Workbench


@pyrolyze
def _content(context: object) -> None:
    pass


def test_close_before_any_view_releases_the_binding_once() -> None:
    events: list[tuple[object, ...]] = []

    def bind(request: BindRequest) -> TabBinding:
        events.append(("bind", request.tab_id, request.descriptor))
        return TabBinding("Inspector", _content, release=lambda: events.append(("release", request.tab_id)))

    def on_closed(event: TabClosed) -> None:
        events.append(("closed", event.tab_id))

    desk = Workbench(("details",), bind, on_closed=on_closed)
    result = desk.open("loan 842", region="details")
    assert isinstance(result, Applied)
    tab_id = result.tab_id
    assert tab_id is not None
    assert isinstance(desk.close(tab_id), Applied)
    assert isinstance(desk.close(tab_id), Rejected)
    desk.dispose()
    assert events == [("bind", tab_id, "loan 842"), ("release", tab_id), ("closed", tab_id)]


def test_dock_only_and_stale_floating_close_keep_the_binding() -> None:
    calls: list[BindRequest] = []

    def bind(request: BindRequest) -> TabBinding:
        calls.append(request)
        return TabBinding("Inspector", _content)

    dock_only = Workbench(("left",), bind)
    opened = dock_only.open("loan 842", region="left")
    assert isinstance(opened, Applied) and opened.tab_id is not None
    assert not dock_only.show_tab_chooser
    assert Workbench(("left",), bind, show_tab_chooser=True).show_tab_chooser
    assert isinstance(dock_only.detach(opened.tab_id), Rejected)
    assert dock_only.snapshot.regions[0].tabs[0].id == opened.tab_id

    desk = Workbench(("left", "right"), bind, allow_detach=True)
    desk.register_outlet()
    result = desk.open("loan 842", region="left")
    assert isinstance(result, Applied) and result.tab_id is not None
    tab_id = result.tab_id
    assert isinstance(desk.move(tab_id, region="right"), Applied)
    assert isinstance(desk.detach(tab_id), Applied)
    old_host = desk.snapshot.floating[0]
    assert isinstance(desk.request_window_close(old_host), Applied)
    assert isinstance(desk.detach(tab_id), Applied)
    current_host = desk.snapshot.floating[0]
    assert isinstance(desk.request_window_close(old_host), Rejected)
    assert desk.snapshot.floating == (current_host,)
    assert isinstance(desk.request_window_close(current_host), Applied)
    assert desk.snapshot.regions[1].tabs[0].id == tab_id
    assert len(calls) == 2


def test_only_current_floating_host_can_drag_back() -> None:
    from pyrolyze.magic_tabs.drag import DockDrag, PaneHit

    desk = Workbench(("main",), lambda _: TabBinding("Inspector", _content), allow_detach=True)
    desk.register_outlet()
    opened = desk.open("demo", region="main")
    assert isinstance(opened, Applied) and opened.tab_id is not None
    tab = opened.tab_id
    desk.detach(tab)
    old, = desk.presentation.floating
    drag = DockDrag(desk, old, tab)
    pane = PaneHit("main", (0, 0, 400, 300), ())
    cue = drag.resolve(pane, (200, 150))
    assert cue is not None
    desk.request_window_close(old)
    desk.detach(tab)
    assert drag.release(cue, cue) is None
    assert DockDrag(desk, old, tab).resolve(pane, (200, 150)) is None
    current, = desk.presentation.floating
    drag = DockDrag(desk, current, tab)
    cue = drag.resolve(pane, (200, 150))
    assert isinstance(drag.release(cue, cue), Applied)
    assert not desk.presentation.floating and desk.presentation.regions[0].selected == tab


def test_disposal_from_close_callback_waits_for_callback_to_finish() -> None:
    from pyrolyze.magic_tabs import WorkbenchDisposed

    events: list[str] = []

    def bind(request: BindRequest) -> TabBinding:
        return TabBinding("Inspector", _content, release=lambda: events.append(f"release {request.tab_id}"))

    def on_closed(event: TabClosed) -> None:
        if isinstance(event, WorkbenchDisposed):
            events.append(f"disposed {event.tab_id}")
            return
        events.append("close begins")
        desk.dispose()
        assert isinstance(desk.open("late", region="details"), Rejected)
        events.append("close ends")

    desk = Workbench(("details",), bind, on_closed=on_closed)
    first = desk.open("first", region="details")
    second = desk.open("second", region="details")
    assert isinstance(first, Applied) and isinstance(second, Applied)
    assert isinstance(desk.close(first.tab_id), Applied)
    assert events == [f"release {first.tab_id}", "close begins", "close ends",
                      f"release {second.tab_id}", f"disposed {second.tab_id}"]


def test_retirement_error_keeps_successful_close_result(caplog) -> None:
    events: list[str] = []

    def release() -> None:
        events.append("release")
        raise RuntimeError("release failed")

    def bind(request: BindRequest) -> TabBinding:
        return TabBinding("Inspector", _content, release=release)

    desk = Workbench(("details",), bind, on_closed=lambda event: events.append("close"))
    result = desk.open("loan", region="details")
    assert isinstance(result, Applied)
    assert isinstance(desk.close(result.tab_id), Applied)
    assert isinstance(desk.close(result.tab_id), Rejected)
    assert events == ["release", "close"]
    assert len(caplog.records) == 1
    assert "release failed" in caplog.text


def test_edge_split_preserves_parent_allocation_and_moves_the_same_tab() -> None:
    from pyrolyze.magic_tabs import PaneGroup, pane_bounds

    calls = []

    def bind(request: BindRequest) -> TabBinding:
        calls.append(request.tab_id)
        return TabBinding("Inspector", _content)

    regions = ("left", "middle", "right")
    desk = Workbench(regions, bind, layout=PaneGroup(regions, weights=(1, 2, 1)))
    source = desk.open("edited", region="left").tab_id
    resident = desk.open("middle", region="middle").tab_id
    before = desk.snapshot
    bounds = (0, 0, 604, 303)
    original = pane_bounds(before.docking_layout, bounds, gap=4)
    assert isinstance(desk.split(source, region="middle", edge="above"), Applied)
    after = desk.snapshot
    new = next(region for region in after.regions if region.id not in original)
    target = next(region for region in after.regions if region.id == "middle")
    assert new.selected == after.active == source and target.selected == resident
    assert [tab.id for tab in after.tabs] == calls == [source, resident]
    assert after.revision == before.revision + 1
    assert isinstance(after.docking_layout, PaneGroup)
    realized = pane_bounds(after.docking_layout, bounds, gap=4)
    assert realized["left"] == original["left"] and realized["right"] == original["right"]
    x, y, width, height = original["middle"]
    split_height = (height - 4) // 2
    assert realized[new.id] == (x, y, width, split_height)
    assert realized["middle"] == (x, y + split_height + 4, width, height - split_height - 4)
    assert isinstance(desk.split(source, region="missing", edge="left"), Rejected)
    assert desk.snapshot is after


def test_resize_projects_tabs_then_restores_wide_profile_without_a_commit() -> None:
    from pyrolyze.magic_tabs import LayoutVariant, PaneGroup

    wide = PaneGroup(("left", "right"))
    variants = (LayoutVariant("wide", wide, "right", min_width=600), LayoutVariant("narrow", "single", "single"))
    desk = Workbench(("left", "right"), lambda request: TabBinding(str(request.descriptor), _content),
                     responsive=variants, allow_detach=True)
    desk.register_outlet()
    left = desk.open("Left", region="left").tab_id
    right = desk.open("Right", region="right").tab_id
    detail = desk.open("Details", region="right").tab_id
    desk.detach(detail)
    desk.split(left, region="right", edge="above")
    wide_state = desk.snapshot
    commits = []
    unsubscribe = desk._ref().subscribe(lambda: commits.append(desk.snapshot))
    try:
        desk.report_extent(300, 400)
        assert desk.snapshot is wide_state and commits == []
        single, = desk.presentation.regions
        assert single.id == "single" and {tab.id for tab in single.tabs} == {left, right}
        assert single.selected == left and desk.presentation.floating == wide_state.floating
        assert isinstance(desk.select(right, from_region="single"), Applied)
        assert desk.snapshot.docking_layout == wide_state.docking_layout
        assert tuple(region.tabs for region in desk.snapshot.regions) == tuple(region.tabs for region in wide_state.regions)
        assert desk.snapshot.active == desk.presentation.active == right
        desk.close(left)
        fresh = desk.open("New", region="left").tab_id
        desk.report_extent(1000, 400)
        assert desk.presentation.docking_layout == wide_state.docking_layout
        regions = {region.id: tuple(tab.id for tab in region.tabs) for region in desk.presentation.regions}
        assert regions["left"] == (fresh,) and regions["right"] == (right,)
        assert all(left not in tabs for tabs in regions.values())
        assert desk.presentation.active == fresh and desk.presentation.floating == wide_state.floating
        assert len(commits) == 3
        desk.report_extent(280, 400)
        assert isinstance(desk.request_window_close(wide_state.floating[0]), Applied)
        assert any(tab.id == detail for tab in desk.presentation.regions[0].tabs)
    finally:
        unsubscribe()


def test_adapter_drop_requires_the_current_painted_target() -> None:
    from pyrolyze.magic_tabs.drag import DockDrag, PaneHit, TabHit

    desk = Workbench(("left", "right"), lambda _request: TabBinding("Inspector", _content))
    moving = desk.open("moving", region="left").tab_id
    first = desk.open("first", region="right").tab_id
    second = desk.open("second", region="right").tab_id
    target = PaneHit("right", (200, 0, 200, 200), (
        TabHit(first, (200, 0, 60, 24)), TabHit(second, (260, 0, 60, 24)),
    ), (200, 0, 200, 24))
    before = desk.snapshot
    drag = DockDrag(desk, "left", moving)
    proposal = drag.resolve(target, (206, 10))
    assert proposal is not None and proposal.before == first
    assert drag.release(proposal, drag.resolve(target, (312, 10))) is None
    assert desk.snapshot is before
    replacement = DockDrag(desk, "left", moving)
    assert replacement.release(proposal, replacement.resolve(target, (206, 10))) is None
    assert desk.snapshot is before
    drag = DockDrag(desk, "left", moving)
    proposal = drag.resolve(target, (206, 10))
    assert isinstance(drag.release(proposal, drag.resolve(target, (206, 10))), Applied)
    assert drag.release(proposal, proposal) is None
    assert tuple(tab.id for tab in desk.presentation.regions[1].tabs) == (moving, first, second)


def test_clipped_strip_uses_only_visible_insertion_anchors() -> None:
    from pyrolyze.magic_tabs.drag import DockDrag, PaneHit, TabHit

    desk = Workbench(("left", "right"), lambda _: TabBinding("Inspector", _content))
    moving = desk.open("moving", region="left").tab_id
    first = desk.open("first", region="right").tab_id
    hidden = desk.open("hidden", region="right").tab_id
    pane = PaneHit("right", (200, 0, 200, 200), (TabHit(first, (200, 0, 60, 24)),),
                   (200, 0, 200, 24), attached_ids=(first, hidden))
    drag = DockDrag(desk, "left", moving)
    cue = drag.resolve(pane, (206, 10))
    assert cue is not None and cue.before == first
    assert drag.resolve(pane, (254, 10)) is None
    cue = drag.resolve(pane, (396, 100))
    assert cue is not None and cue.edge == "right"
    assert cue.existing == (200, 0, 98, 200)
    assert cue.divider == (298, 0, 4, 200)
    assert cue.incoming == (302, 0, 98, 200)


_WIDE = PaneGroup(("left", "right"))
_RESPONSIVE = (LayoutVariant("wide", _WIDE, "right", min_width=600), LayoutVariant("narrow", "single", "single"))


def test_responsive_selection_reaches_dormant_panes() -> None:
    desk = Workbench(("left", "right"), lambda _: TabBinding("Inspector", _content), responsive=_RESPONSIVE)
    left = desk.open("left", region="left").tab_id
    desk.open("other left", region="left")
    right = desk.open("right", region="right").tab_id
    wide = desk.snapshot
    desk.report_extent(300, 240)
    desk.select(left, from_region="single")
    desk.select(right, from_region="single")
    committed = desk.snapshot
    assert committed.revision == wide.revision + 2
    assert committed.layout == wide.layout
    assert tuple(pane.tabs for pane in committed.regions) == tuple(pane.tabs for pane in wide.regions)
    desk.report_extent(680, 240)
    assert desk.snapshot is committed
    assert tuple(pane.selected for pane in desk.presentation.regions) == (left, right)


def test_responsive_close_preserves_the_committed_placements() -> None:
    desk = Workbench(("left", "right"), lambda _: TabBinding("Inspector", _content), responsive=_RESPONSIVE)
    left = desk.open("left", region="left").tab_id
    closed = desk.open("closed", region="right").tab_id
    right = desk.open("right", region="right").tab_id
    wide = desk.snapshot
    desk.report_extent(300, 240)
    assert isinstance(desk.close(closed), Applied)
    committed = desk.snapshot
    assert committed.revision == wide.revision + 1
    assert committed.docking_layout == wide.docking_layout
    assert {pane.id: tuple(tab.id for tab in pane.tabs) for pane in committed.regions} == {
        "left": (left,), "right": (right,),
    }
    assert tuple(pane.id for pane in desk.presentation.regions) == ("single",)
    assert {tab.id for tab in desk.presentation.regions[0].tabs} == {left, right}
    assert committed.active == desk.presentation.active == right
    desk.report_extent(680, 240)
    assert desk.snapshot is committed and desk.presentation.regions == committed.regions


def test_collapsed_close_remembers_the_chosen_fallback_in_the_wide_pane() -> None:
    desk = Workbench(("left", "right"), lambda _: TabBinding("Inspector", _content), responsive=_RESPONSIVE)
    first = desk.open("left", region="left").tab_id
    closing = desk.open("closing", region="left").tab_id
    next_tab = desk.open("next", region="right").tab_id
    desk.open("other right", region="right")
    desk.select(closing)
    desk.report_extent(390, 300)
    desk.close(closing)
    committed = desk.snapshot
    assert committed.active == next_tab and committed.regions[1].selected == next_tab
    assert isinstance(desk.select(next_tab, from_region="single"), Unchanged)
    assert desk.snapshot is committed
    desk.select(first, from_region="single")
    desk.report_extent(680, 300)
    assert desk.presentation.regions[1].selected == next_tab


@pytest.mark.parametrize("detach_width,close_width,wide_home", [(680, 390, "left"), (390, 680, "right")])
def test_responsive_float_returns_by_home_or_profile_fallback(detach_width, close_width, wide_home) -> None:
    desk = Workbench(("left", "right"), lambda _: TabBinding("Inspector", _content), responsive=_RESPONSIVE,
                     allow_detach=True)
    desk.register_outlet()
    a = desk.open("first", region="left").tab_id
    b = desk.open("floating", region="left").tab_id
    c = desk.open("right", region="right").tab_id
    desk.report_extent(detach_width, 300)
    extra = desk.open("new", region="left").tab_id
    assert tuple(tab.id for tab in desk.snapshot.regions[0].tabs) == (a, b, extra)
    binding = desk._binding(b)
    desk.detach(b)
    detached = desk.snapshot
    host, = detached.floating
    assert host.home == ("single" if detach_width < 600 else "left")
    assert tuple(tuple(tab.id for tab in pane.tabs) for pane in detached.regions) == ((a, extra), (c,))
    desk.report_extent(close_width, 300)
    assert isinstance(desk.request_window_close(host), Applied)
    returned = desk.snapshot
    assert returned.revision == detached.revision + 1 and not returned.floating
    assert next(pane.id for pane in returned.regions if any(tab.id == b for tab in pane.tabs)) == wide_home
    assert desk._binding(b) is binding
    desk.detach(b)
    next_host, = desk.snapshot.floating
    assert next_host is not host
    assert isinstance(desk.request_window_close(host), Rejected)
    # Moving to the same destination as the host's return still consumes the host and commits.
    destination = "single" if close_width < 600 else wide_home
    assert isinstance(desk.move(b, region=destination), Applied)
    assert not desk.snapshot.floating and desk._binding(b) is binding


def test_first_profile_visit_follows_live_order_and_emergency_edits_survive_resize() -> None:
    desk = Workbench(("left", "right"), lambda _: TabBinding("Inspector", _content), responsive=_RESPONSIVE)
    a = desk.open("A", region="left").tab_id
    b = desk.open("B", region="left").tab_id
    c = desk.open("C", region="right").tab_id
    desk.move(b, region="left", before=a)
    wide = desk.snapshot
    desk.report_extent(300, 240)
    assert desk.snapshot is wide and tuple(tab.id for tab in desk.presentation.regions[0].tabs) == (b, a, c)
    desk.split(c, region="single", edge="right")
    split = desk.presentation.docking_layout
    desk.report_extent(90, 300)
    assert isinstance(desk.move(b, region="single", before=c), Applied)
    committed = desk.snapshot
    placements = committed.regions
    desk.report_extent(680, 300)
    assert desk.presentation.regions[0].tabs == wide.regions[0].tabs
    desk.report_extent(300, 300)
    assert desk.presentation.docking_layout == split
    desk.report_extent(90, 300)
    assert desk.snapshot is committed and desk.presentation.regions == placements


def test_reselect_on_first_profile_visit_preserves_both_feeds() -> None:
    desk = Workbench(("left", "right"), lambda _: TabBinding("Inspector", _content), responsive=_RESPONSIVE)
    first = desk.open("first", region="left").tab_id
    second = desk.open("second", region="left").tab_id
    desk.report_extent(390, 300)
    snapshot, presentation = desk.snapshot, desk.presentation
    committed, shown = [], []
    desk._ref().subscribe(lambda: committed.append(desk.snapshot))
    desk._presentation_ref().subscribe(lambda: shown.append(desk.presentation))
    assert presentation.regions[0].selected == second
    assert isinstance(desk.select(second, from_region="single"), Unchanged)
    assert desk.snapshot is snapshot and desk.presentation is presentation
    assert committed == shown == []
    assert isinstance(desk.select(first, from_region="single"), Applied)
    assert len(committed) == len(shown) == 1


@pytest.mark.parametrize("split", [False, True])
def test_explicit_float_placement_does_not_select_in_the_former_home(split) -> None:
    desk = Workbench(("left", "right"), lambda _: TabBinding("Inspector", _content), responsive=_RESPONSIVE,
                     allow_detach=True)
    desk.register_outlet()
    a = desk.open("A", region="left").tab_id
    c = desk.open("C", region="left").tab_id
    floating = desk.open("floating", region="left").tab_id
    desk.open("resident", region="right")
    desk.report_extent(390, 300)
    desk.report_extent(680, 300)
    desk.detach(floating)
    host, = desk.snapshot.floating
    binding = desk._binding(floating)
    desk.select(a, from_region="left")
    before = desk.snapshot
    result = desk.split(floating, region="right", edge="right") if split else desk.move(floating, region="right")
    assert isinstance(result, Applied)
    assert desk.snapshot.revision == before.revision + 1
    assert desk.snapshot.regions[0].selected == a
    assert tuple(tab.id for tab in desk.snapshot.regions[0].tabs) == (a, c)
    assert desk._binding(floating) is binding
    assert isinstance(desk.request_window_close(host), Rejected)
    desk.report_extent(390, 300)
    assert desk.presentation.regions[0].tabs[-1].id == floating


def test_split_in_emergency_projection_edits_the_fallback_profile() -> None:
    from pyrolyze.magic_tabs.drag import DockDrag, PaneHit

    desk = Workbench(("left", "right"), lambda _: TabBinding("Inspector", _content), responsive=_RESPONSIVE)
    a = desk.open("a", region="left").tab_id
    b = desk.open("b", region="right").tab_id
    bindings = desk._binding(a), desk._binding(b)
    desk.report_extent(300, 240)
    assert isinstance(desk.split(b, region="single", edge="right"), Applied)
    desk.report_extent(90, 300)
    assert desk.presentation.docking_layout == "single"
    before = desk.snapshot
    drag = DockDrag(desk, "single", b)
    target = PaneHit("single", (0, 0, 90, 300), attached_ids=(a, b))
    cue = drag.resolve(target, (45, 296))
    assert cue is not None and cue.edge == "below"
    assert isinstance(drag.release(cue, cue), Applied)
    committed = desk.snapshot
    assert committed.revision == before.revision + 1
    assert committed.docking_layout == PaneGroup(("single", "single.split-2"), vertical=True)
    for width, height, layout in ((90, 300, committed.docking_layout), (90, 301, committed.docking_layout),
                                  (90, 90, "single"), (680, 301, _WIDE), (90, 301, committed.docking_layout),
                                  (300, 301, committed.docking_layout)):
        desk.report_extent(width, height)
        assert desk.snapshot is committed and desk.presentation.docking_layout == layout
        assert desk.presentation.active == b and desk._binding(b) is bindings[1]
        assert desk._binding(a) is bindings[0]


def test_responsive_fallback_survives_a_split_in_the_narrow_profile() -> None:
    with pytest.raises(ValueError, match="single-pane"):
        Workbench(("left", "right"), lambda _: TabBinding("Inspector", _content),
                  responsive=(LayoutVariant("always", _WIDE, "right"),))

    desk = Workbench(("left", "right"), lambda _: TabBinding("Inspector", _content), responsive=_RESPONSIVE)
    a = desk.open("a", region="left").tab_id
    b = desk.open("b", region="right").tab_id
    wide = desk.snapshot
    desk.report_extent(700, 40)
    assert desk.snapshot is wide and desk.presentation.docking_layout == "single"
    desk.report_extent(300, 240)
    assert isinstance(desk.split(b, region="single", edge="right"), Applied)
    split = desk.snapshot
    bindings = desk._binding(a), desk._binding(b)
    for width in (90, 300, 680, 90, 300):
        desk.report_extent(width, 240)
        expected = "single" if width == 90 else _WIDE if width == 680 else split.docking_layout
        assert desk.presentation.docking_layout == expected
        assert desk.presentation.active == b and desk.snapshot is split
        assert sorted(tab.id for pane in desk.presentation.regions for tab in pane.tabs) == [a, b]
    assert desk._binding(a) is bindings[0] and desk._binding(b) is bindings[1]


@pytest.mark.parametrize("dispose", [False, True])
def test_extent_reported_from_an_abandoned_bind_is_handled_after_it_unwinds(dispose) -> None:
    released = []

    def bind(request: BindRequest) -> TabBinding:
        if request.descriptor == "late":
            desk.report_extent(660, 400)
            desk.report_extent(390, 400)
            assert desk.presentation.docking_layout == _WIDE
            if dispose:
                desk.dispose()
            raise ValueError("rejected bind")
        return TabBinding("Inspector", _content, release=lambda: released.append(request.tab_id))

    desk = Workbench(("left", "right"), bind, responsive=_RESPONSIVE)
    first = desk.open("first", region="left").tab_id
    before = desk.snapshot
    seen = []
    desk._presentation_ref().subscribe(lambda: seen.append(desk.presentation))
    assert isinstance(desk.open("late", region="left"), Rejected)
    assert len(seen) == 1
    if dispose:
        assert seen[0].tabs == () and released == [first]
    else:
        assert desk.snapshot is before and seen[0].docking_layout == "single"
        assert seen[0].active == first and released == []


@pytest.mark.parametrize("feed", ["projection", "commit"])
def test_disposal_stops_live_notifications_and_delivers_terminal_state(feed) -> None:
    released = []

    def bind(request: BindRequest) -> TabBinding:
        return TabBinding("Inspector", _content, release=lambda: released.append(request.tab_id))

    desk = Workbench(("left", "right"), bind, responsive=_RESPONSIVE)
    first = desk.open("first", region="left").tab_id
    seen = []

    def dispose() -> None:
        desk.dispose()
        assert isinstance(desk.select(first), Rejected)

    initiating = desk._presentation_ref() if feed == "projection" else desk._ref()
    initiating.subscribe(dispose)
    desk._presentation_ref().subscribe(lambda: seen.append(desk.presentation.tabs))
    if feed == "projection":
        desk.report_extent(390, 400)
        assert released == [first]
    else:
        second = desk.open("second", region="right").tab_id
        assert released == [first, second]
    assert seen == [()]


def test_per_tab_tear_out_policy_and_floating_close_follow_layout_order() -> None:
    desk = Workbench(("left", "right"), lambda request: TabBinding(
        str(request.descriptor), _content, detachable=request.descriptor != "protected"
    ), allow_detach=True, layout=PaneGroup(("right", "left")))
    desk.register_outlet()
    a = desk.open("protected", region="left").tab_id
    b = desk.open("right", region="right").tab_id
    floating = desk.open("floating", region="left").tab_id
    binding = desk._binding(floating)
    before = desk.snapshot
    assert isinstance(desk.detach(a), Rejected)
    assert desk.snapshot is before
    assert isinstance(desk.detach(floating), Applied)
    assert isinstance(desk.request_window_close(desk.snapshot.floating[0]), Applied)
    assert desk._binding(floating) is binding
    assert isinstance(desk.detach(floating), Applied)
    assert isinstance(desk.close(floating), Applied)
    assert desk.snapshot.active == b


def test_splitter_nested_live_preview_and_commit() -> None:
    from pyrolyze.magic_tabs.splitters import Splitters

    layout = PaneGroup(("a", PaneGroup(("b", "c"), vertical=True), "d"), weights=(1, 2, 1))
    desk = Workbench(("a", "b", "c", "d"), lambda req: TabBinding("Test", _content), layout=layout)
    desk.open("data", region="b")
    before = desk.snapshot
    controls = Splitters(desk)
    rect = (0, 0, 808, 404)
    bounds = controls.layout(rect)
    assert bounds["b"] == (204, 0, 400, 200)
    index = next(i for i, item in enumerate(controls.handles) if item.vertical)
    controls.begin(index, (300, 201))
    controls.move((300, 901))
    live = controls.layout(rect)
    assert live["c"] == (204, 340, 400, 64)
    assert live["a"] == bounds["a"] and live["d"] == bounds["d"]
    assert desk.snapshot is before
    controls.release()
    assert controls.layout(rect) == live
    assert desk.snapshot.active == before.active and desk.snapshot.tabs == before.tabs
    assert desk.snapshot.revision == before.revision + 1
    assert controls.layout((0, 0, 808, 804))["c"][3] == 128


def test_splitter_cancels_on_stale_geometry_or_changed_workbench() -> None:
    from pyrolyze.magic_tabs.splitters import Splitters

    desk = Workbench(("left", "right"), lambda req: TabBinding("Test", _content))
    controls = Splitters(desk)
    rect = (0, 0, 604, 200)
    for change in ("resize", "open", "cancel"):
        controls.layout(rect)
        controls.begin(0, (302, 20))
        controls.move((470, 20))
        if change == "resize":
            controls.layout((0, 0, 420, 200))
        elif change == "open":
            desk.open("data", region="right")
        else:
            controls.cancel()
        controls.release()
        assert controls.layout(rect)["left"][2] == 300


def test_splitter_preserves_nested_minimum_and_responsive_profile() -> None:
    from pyrolyze.magic_tabs.splitters import Splitters

    wide = PaneGroup(("main", PaneGroup(("first", "second"))))
    desk = Workbench(("main", "first", "second"), lambda req: TabBinding("Test", _content), responsive=(
        LayoutVariant("wide", wide, "main", min_width=600),
        LayoutVariant("single", "main", "main"),
    ))
    controls = Splitters(desk)
    rect = (0, 0, 804, 400)
    controls.layout(rect)
    index = next(i for i, h in enumerate(controls.handles) if h.bounds[0] == 400)
    controls.begin(index, (401, 100))
    controls.move((2000, 100))
    controls.release()
    final = controls.layout(rect)
    assert [final[name][2] for name in ("main", "first", "second")] == [668, 64, 64]
    desk.report_extent(450, 400)
    assert controls.layout((0, 0, 450, 400)) == {"main": (0, 0, 450, 400)}
    assert not controls.handles
    desk.report_extent(804, 400)
    assert controls.layout(rect) == final


def test_drag_guides_offer_only_available_actions_and_follow_pointer() -> None:
    from pyrolyze.magic_tabs.drag import DockDrag, PaneHit, TabHit, contains

    desk = Workbench(("left", "right"), lambda req: TabBinding(req.descriptor, _content))
    moving = desk.open("Calculator", region="left").tab_id
    other = desk.open("Resident", region="right").tab_id
    drag = DockDrag(desk, "left", moving)
    target = PaneHit("right", (-400, -500, 400, 320), (TabHit(other, (-400, -500, 80, 24)),),
                     (-400, -500, 400, 24))
    before = desk.snapshot
    zones = drag.zones(target)
    assert {zone.edge for zone in zones} == {None, "above", "below", "left", "right"}
    for zone in zones:
        x, y, w, h = zone.bounds
        point = x + w // 2, y + h // 2
        cue = drag.resolve(target, point)
        assert cue is not None and cue.edge == zone.edge
        feedback = drag.feedback(target, point, target.bounds, cue)
        assert feedback.active == zone and "Calculator" in feedback.badge.text
        assert not contains(feedback.badge.bounds, point)
    assert desk.snapshot is before
    small = PaneHit("right", (0, 0, 100, 100), attached_ids=(other,))
    assert [zone.edge for zone in drag.zones(small)] == [None]
    home = PaneHit("left", (0, 0, 300, 300), attached_ids=(moving,))
    assert all(zone.edge is not None for zone in drag.zones(home))
    join = drag.resolve(target, (-200, -340))
    assert join is not None and join.edge is None and join.incoming == target.bounds
    assert isinstance(drag.release(join, join), Applied)
    assert tuple(tab.id for tab in desk.presentation.regions[1].tabs) == (other, moving)


def test_keyboard_target_for_window_focus_outside_panes() -> None:
    desk = Workbench(("left", "right"), lambda _: TabBinding("Document", _content))
    assert desk.tab_cycle_region() is None
    for side in ("left", "left", "right"):
        desk.open("doc", region=side)
    assert desk.tab_cycle_region() == "left"
    desk.open("doc", region="right")
    assert desk.tab_cycle_region() == "right"
    desk.dispose()


def test_closable_tabs_keep_dock_distinct_from_close_and_reject_stale_windows() -> None:
    releases: list[str] = []
    desk = Workbench(("left", "right"), lambda req: TabBinding("Doc", _content,
                     release=lambda: releases.append(str(req.descriptor))),
                     allow_detach=True, closable_tabs=True)
    desk.register_outlet()
    first = desk.open("first", region="left")
    second = desk.open("second", region="right")
    assert isinstance(first, Applied) and first.tab_id is not None
    assert isinstance(second, Applied) and second.tab_id is not None
    desk.detach(first.tab_id)
    old, = desk.presentation.floating
    assert isinstance(desk.dock(old), Applied)
    assert not releases
    desk.detach(first.tab_id)
    current, = desk.presentation.floating
    assert isinstance(desk.request_window_close(old), Rejected)
    assert isinstance(desk.request_window_close(current), Applied)
    assert not desk.presentation.floating and releases == ["first"]
    assert desk.presentation.active == second.tab_id
    assert isinstance(desk.close_selected("left"), Rejected)
    assert isinstance(desk.close_selected(), Applied)
    assert releases == ["first", "second"]
    desk.dispose()
