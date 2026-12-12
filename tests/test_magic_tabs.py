#@pyrolyze
"""Controller-only checks for the first Magic Tabs lifecycle slice."""

from pyrolyze.api import pyrolyze
from pyrolyze.magic_tabs import Applied, BindRequest, Rejected, TabBinding, TabClosed, Workbench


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
