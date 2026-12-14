"""Logical tabs, host placement, and binding ownership."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import NewType

from pyrolyze.api import ComponentRef
from pyrolyze.runtime import ExternalStoreRef

from ._layout import PaneGroup, PaneLayout, SplitEdge, layout_regions, replace_pane, split_group
from ._responsive import LayoutVariant, ResponsiveLayouts

TabId = NewType("TabId", int)
_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class BindRequest:
    workbench: Workbench
    tab_id: TabId
    descriptor: object


@dataclass(frozen=True, slots=True)
class TabBinding:
    """App-owned content and metadata bound for the lifetime of one tab."""

    title: str
    content: ComponentRef[[object]]
    context: object = None
    context_label: str | None = None
    release: Callable[[], None] | None = None
    detachable: bool = True


@dataclass(frozen=True, slots=True)
class Tab:
    id: TabId
    title: str
    context_label: str | None

    @property
    def mount_name(self) -> str:
        return f"magic-tabs.tab.{self.id}"


@dataclass(frozen=True, slots=True)
class Region:
    id: str
    tabs: tuple[Tab, ...] = ()
    selected: TabId | None = None


@dataclass(frozen=True, slots=True, eq=False)
class Floating:
    """A particular floating presentation of a logical tab."""

    tab: Tab
    home: str


@dataclass(frozen=True, slots=True)
class Arrangement:
    regions: tuple[Region, ...]
    tabs: tuple[Tab, ...] = ()
    floating: tuple[Floating, ...] = ()
    active: TabId | None = None
    revision: int = 0
    layout: PaneLayout | None = None

    def current_tab(self, host: Floating) -> Tab:
        """The floating host retains its original tab for the lifetime of the window."""
        return next((tab for tab in self.tabs if tab.id == host.tab.id), host.tab)

    @property
    def docking_layout(self) -> PaneLayout:
        if self.layout is not None:
            return self.layout
        regions = tuple(region.id for region in self.regions)
        return regions[0] if len(regions) == 1 else PaneGroup(regions)


@dataclass(frozen=True, slots=True)
class Applied:
    tab_id: TabId


@dataclass(frozen=True, slots=True)
class Unchanged:
    pass


@dataclass(frozen=True, slots=True)
class Rejected:
    reason: str


@dataclass(frozen=True, slots=True)
class TabClosed:
    tab_id: TabId


@dataclass(frozen=True, slots=True)
class WorkbenchDisposed(TabClosed):
    pass


type Result = Applied | Unchanged | Rejected


@dataclass(slots=True)
class _BindingLifetime:
    binding: TabBinding
    presentations: int = 0
    retired_at: int | None = None
    close_event: TabClosed | None = None


def _without(region: Region, tab_id: TabId) -> Region:
    for index, tab in enumerate(region.tabs):
        if tab.id == tab_id:
            tabs = region.tabs[:index] + region.tabs[index + 1 :]
            selected = region.selected
            if selected == tab_id:
                selected = tabs[min(index, len(tabs) - 1)].id if tabs else None
            return replace(region, tabs=tabs, selected=selected)
    return region


class Workbench:
    """Own one workbench's tabs. Make commands on the owning UI thread.

    Enable detach and register the app's owned-window outlet before floating
    a tab. Floating windows re-dock into their last region. Set
    show_tab_chooser=True to add a menu alongside multi-tab strips.
    Set closable_tabs=True for close buttons, keyboard close and native window
    close that retires the tab. Use dock() explicitly to retain the instance.
    """

    def __init__(
        self,
        region_ids: tuple[str, ...],
        bind: Callable[[BindRequest], TabBinding],
        *,
        allow_detach: bool = False,
        show_tab_chooser: bool = False,
        closable_tabs: bool = False,
        on_closed: Callable[[TabClosed], None] | None = None,
        layout: PaneLayout | None = None,
        responsive: tuple[LayoutVariant, ...] = (),
    ) -> None:
        if not region_ids or any(not region for region in region_ids) or len(set(region_ids)) != len(region_ids):
            raise ValueError("a workbench needs distinct, nonempty region IDs")
        if layout is None and responsive:
            layout = max(responsive, key=lambda item: (item.min_width, item.min_height)).layout
        if layout is not None and sorted(layout_regions(layout)) != sorted(region_ids):
            raise ValueError("the layout must contain each region exactly once")
        self._snapshot = Arrangement(tuple(Region(region) for region in region_ids), layout=layout)
        self._presentation = self._snapshot
        self._layouts = ResponsiveLayouts(responsive, self._snapshot)
        self._tabs: dict[TabId, Tab] = {}
        self._floating: tuple[Floating, ...] = ()
        self._active: TabId | None = None
        self._bind = bind
        self._allow_detach = allow_detach
        self.show_tab_chooser = show_tab_chooser
        self.closable_tabs = closable_tabs
        self._outlet: object | None = None
        self._on_closed = on_closed
        self._bindings: dict[TabId, _BindingLifetime] = {}
        self._listeners: list[Callable[[], None]] = []
        self._presentation_listeners: list[Callable[[], None]] = []
        self._presentation_source = object()
        self._next_id = 0
        self._next_split = 0
        self._view_attached = False
        self._rendered_revision = -1
        self._disposed = False
        self._disposal_pending = False
        self._pending_extent: tuple[int, int] | None = None
        self._busy = False

    @property
    def snapshot(self) -> Arrangement:
        return self._snapshot

    @property
    def presentation(self) -> Arrangement:
        """Visible layout, including any responsive projection."""
        return self._presentation

    def report_extent(self, width: int, height: int) -> None:
        """Select a responsive profile for the measured workbench area."""
        if not self._layouts.enabled or self._disposed or width <= 0 or height <= 0:
            return
        self._pending_extent = width, height
        self._release_retired()

    def open(self, descriptor: object, *, region: str) -> Applied | Rejected:
        """Bind a new tab and open it in an explicit destination region."""
        return self._run(lambda: self._open(descriptor, region))

    def _open(self, descriptor: object, region: str) -> Applied | Rejected:
        if not self._layouts.knows(region):
            return Rejected(f"unknown region {region!r}")
        self._next_id += 1
        tab_id = TabId(self._next_id)
        try:
            binding = self._bind(BindRequest(self, tab_id, descriptor))
        except Exception as error:
            return Rejected(str(error) or type(error).__name__)
        lifetime = _BindingLifetime(binding)
        if self._disposed:
            self._deliver_retirement(lifetime)
            return Rejected("workbench was disposed while binding the tab")
        self._bindings[tab_id] = lifetime
        self._tabs[tab_id] = Tab(tab_id, binding.title, binding.context_label)
        self._layouts.open(tab_id, region)
        self._active = tab_id
        self._publish()
        return Applied(tab_id)

    def rename(self, tab_id: TabId, title: str) -> Result:
        """Publish a new label without changing placement, focus or window identity."""
        def apply() -> Result:
            tab = self._tabs.get(tab_id)
            if tab is None:
                return Rejected("unknown tab")
            if tab.title == title:
                return Unchanged()
            self._tabs[tab_id] = replace(tab, title=title)
            self._publish()
            return Applied(tab_id)

        return self._run(apply)

    def tab_cycle_region(self) -> str | None:
        """Target when keyboard focus is outside the panes in the dock window."""
        state = self.presentation
        first = None
        for region in state.regions:
            if len(region.tabs) > 1:
                if region.selected == state.active:
                    return region.id
                if first is None:
                    first = region.id
        return first

    def select(self, tab_id: TabId, *, from_region: str | None = None) -> Result:
        """Activate a tab, validating the source region of native selections."""
        return self._run(lambda: self._select(tab_id, from_region))

    def _select(self, tab_id: TabId, from_region: str | None) -> Result:
        if self._tab(tab_id) is None:
            return Rejected("tab is closed")
        if from_region is not None:
            region = self._region(from_region)
            if region is None or not any(tab.id == tab_id for tab in region.tabs):
                return Rejected("tab is no longer in the sending region")

        if self._active == tab_id:
            return Unchanged()
        self._layouts.select(tab_id)
        self._active = tab_id
        self._publish()
        return Applied(tab_id)

    def move(self, tab_id: TabId, *, region: str, before: TabId | None = None) -> Result:
        """Dock a live tab at an explicit destination and optional insertion anchor."""
        return self._run(lambda: self._move(tab_id, region, before))

    def _move(self, tab_id: TabId, region: str, before: TabId | None) -> Result:
        destination = self._region(region)
        if tab_id not in self._tabs or destination is None:
            return Rejected("tab or destination region is unavailable")
        if before is not None and not any(candidate.id == before for candidate in destination.tabs):
            return Rejected("insertion anchor is unavailable")
        if before == tab_id:
            return Unchanged()
        returning = self._return_float(tab_id, place_in_current=False)
        changed = self._layouts.move(tab_id, region, before)
        if not returning and not changed and self._active == tab_id:
            return Unchanged()
        return self._commit_placement(tab_id)

    def split(self, tab_id: TabId, *, region: str, edge: SplitEdge) -> Result:
        """Insert a pane at the target edge and move the tab in one commit."""
        return self._run(lambda: self._split(tab_id, region, edge))

    def _split(self, tab_id: TabId, region: str, edge: SplitEdge) -> Result:
        if tab_id not in self._tabs or self._region(region) is None:
            return Rejected("tab or split region is unavailable")
        if edge not in ("left", "right", "above", "below"):
            return Rejected("invalid split edge")
        while True:
            self._next_split += 1
            new = f"{region}.split-{self._next_split}"
            if not self._layouts.knows(new):
                break
        layout = replace_pane(self._presentation.docking_layout, region, split_group(region, new, edge))
        self._layouts.split(layout)
        self._return_float(tab_id, place_in_current=False)
        self._layouts.move(tab_id, new, None)
        return self._commit_placement(tab_id)

    def detach(self, tab_id: TabId) -> Result:
        """Float a docked tab in the app's owned-window outlet."""
        return self._run(lambda: self._detach(tab_id))

    def _detach(self, tab_id: TabId) -> Result:
        if not self._allow_detach or self._outlet is None:
            return Rejected("workbench has no enabled floating outlet")
        for region in self._presentation.regions:
            for tab in region.tabs:
                if tab.id == tab_id:
                    if not self._binding(tab_id).detachable:
                        return Rejected("tab is protected from tear-out")
                    self._layouts.remove(tab_id)
                    self._floating = (*self._floating, Floating(tab, region.id))
                    self._active = tab_id
                    self._publish()
                    return Applied(tab_id)
        return Rejected("tab is not docked")

    def request_window_close(self, host: Floating) -> Result:
        """Respect the workbench close policy and reject superseded windows."""
        if not self.closable_tabs:
            return self.dock(host)
        if host not in self._floating:
            return Rejected("floating host is no longer current")
        return self.close(host.tab.id)

    def close_selected(self, region_id: str | None = None) -> Result:
        """Keyboard close targets only the selected tab in the focused dock."""
        if not self.closable_tabs:
            return Rejected("tab close controls are disabled")
        state = self.presentation
        for region in state.regions:
            if region.selected is not None and (
                region.id == region_id if region_id is not None else region.selected == state.active
            ):
                return self.close(region.selected)
        return Rejected("no selected docked tab")

    def dock(self, host: Floating) -> Result:
        """Return the current floating host to its home without retiring it."""
        return self._run(lambda: self._dock(host))

    def _dock(self, host: Floating) -> Result:
        if host not in self._floating:
            return Rejected("floating host is no longer current")
        self._return_float(host.tab.id)
        self._active = host.tab.id
        self._publish()
        return Applied(host.tab.id)

    def _return_float(self, tab_id: TabId, *, place_in_current: bool = True) -> bool:
        for host in self._floating:
            if host.tab.id == tab_id:
                self._floating = tuple(item for item in self._floating if item is not host)
                self._layouts.open(tab_id, host.home, place_in_current=place_in_current)
                return True
        return False

    def close(self, tab_id: TabId) -> Result:
        """Close the logical tab, retiring its binding after presentation ends."""
        return self._run(lambda: self._close(tab_id))

    def _close(self, tab_id: TabId) -> Result:
        if tab_id not in self._tabs:
            return Rejected("tab is closed")
        state = self._presentation
        regions = tuple(_without(region, tab_id) for region in state.regions)
        self._floating = tuple(host for host in self._floating if host.tab.id != tab_id)
        active = self._active
        if active == tab_id:
            previous_region = next(
                (updated for old, updated in zip(state.regions, regions) if old is not updated), None
            )
            active = previous_region.selected if previous_region is not None else None
            if active is None:
                selected = {region.id: region.selected for region in regions if region.selected is not None}
                active = next((selected[name] for name in layout_regions(state.docking_layout) if name in selected), None)
            if active is None and self._floating:
                active = self._floating[0].tab.id
        lifetime = self._bindings[tab_id]
        lifetime.retired_at = state.revision + 1
        lifetime.close_event = TabClosed(tab_id)
        self._layouts.forget(tab_id)
        if active is not None and active != self._active:
            self._layouts.select(active)
        del self._tabs[tab_id]
        self._active = active
        self._publish()
        return Applied(tab_id)

    def dispose(self) -> None:
        """End the workbench and retire its remaining bindings."""
        if self._disposed:
            return
        self._disposed = True
        self._disposal_pending = True
        self._pending_extent = None
        self._release_retired()

    def _dispose_now(self) -> None:
        self._disposal_pending = False
        for tab in self._tabs.values():
            lifetime = self._bindings[tab.id]
            lifetime.retired_at = self._snapshot.revision + 1
            lifetime.close_event = WorkbenchDisposed(tab.id)
            self._layouts.forget(tab.id)
        self._tabs.clear()
        self._floating = ()
        self._active = None
        self._layouts.commit_layout()
        self._publish(terminal=True)

    def register_outlet(self) -> Callable[[], None]:
        """Register the workbench's available outlet and return its teardown."""
        if self._outlet is not None:
            raise ValueError("a workbench can register only one floating outlet")
        token = object()
        self._outlet = token

        def unregister() -> None:
            if self._outlet is token:
                self._outlet = None

        return unregister

    def hold_presentation(self, tab_id: TabId) -> Callable[[], None]:
        """Hold a native presentation until the adapter has finished unmounting it."""
        lifetime = self._bindings[tab_id]
        lifetime.presentations += 1
        released = False

        def end_presentation() -> None:
            nonlocal released
            if not released:
                released = True
                lifetime.presentations -= 1
                self._release_retired()

        return end_presentation

    def _tab(self, tab_id: TabId) -> Tab | None:
        return self._tabs.get(tab_id)

    def _region(self, region: str) -> Region | None:
        return next((item for item in self._presentation.regions if item.id == region), None)

    def _resize_panes(self, original: Arrangement, resize: Callable[[PaneLayout], PaneLayout]) -> None:
        """Commit a completed divider gesture only against its starting profile."""
        def commit() -> None:
            if self.presentation is not original:
                return
            current = self._presentation.docking_layout
            updated = resize(current)
            if updated != current:
                self._layouts.split(updated)
                self._layouts.commit_layout()
                self._publish()

        self._run(commit)

    def _run[Outcome: Result | None](self, command: Callable[[], Outcome]) -> Outcome | Rejected:
        if self._disposed or self._busy:
            return Rejected("workbench is disposed or handling a command")
        self._busy = True
        try:
            return command()
        finally:
            self._busy = False
            self._release_retired()

    def _commit_placement(self, tab_id: TabId) -> Applied:
        self._layouts.commit_layout()
        self._active = tab_id
        self._publish()
        return Applied(tab_id)

    def _publish(self, *, terminal: bool = False) -> None:
        revision = self._snapshot.revision + 1
        self._snapshot = self._layouts.arrange(self._tabs, self._floating, self._active, revision, committed=True)
        presentation = self._layouts.arrange(self._tabs, self._floating, self._active, revision)
        self._presentation = self._snapshot if presentation == self._snapshot else presentation
        self._notify(self._listeners, terminal=terminal)
        self._notify(self._presentation_listeners, terminal=terminal)

    def _notify(self, listeners: list[Callable[[], None]], *, terminal: bool = False) -> None:
        for notify in tuple(listeners):
            if self._disposed and not terminal:
                break
            try:
                notify()
            except Exception:
                _LOGGER.exception("Magic Tabs subscriber failed")

    def _ref(self) -> ExternalStoreRef[Arrangement]:
        return ExternalStoreRef(self, self._subscribe, lambda: self._snapshot)

    def _subscribe(self, notify: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(notify)
        return lambda: self._listeners.remove(notify)

    def _presentation_ref(self) -> ExternalStoreRef[Arrangement]:
        def subscribe(notify: Callable[[], None]) -> Callable[[], None]:
            self._presentation_listeners.append(notify)
            return lambda: self._presentation_listeners.remove(notify)

        return ExternalStoreRef(self._presentation_source, subscribe, lambda: self._presentation)

    def _binding(self, tab_id: TabId) -> TabBinding:
        return self._bindings[tab_id].binding

    def _attach_view(self) -> Callable[[], None]:
        if self._view_attached:
            raise ValueError("a workbench can be rendered by only one WorkbenchView")
        self._view_attached = True
        return self._detach_view

    def _detach_view(self) -> None:
        self._view_attached = False
        self.dispose()
        self._release_retired()

    def _after_render(self, revision: int) -> None:
        self._rendered_revision = max(self._rendered_revision, revision)
        self._release_retired()

    def _ready_to_release(self, lifetime: _BindingLifetime) -> bool:
        return (
            lifetime.retired_at is not None
            and lifetime.presentations == 0
            and (not self._view_attached or self._rendered_revision >= lifetime.retired_at)
        )

    def _release_retired(self) -> None:
        if self._busy:
            return
        self._busy = True
        try:
            while True:
                if self._disposal_pending:
                    self._dispose_now()
                ready = [tab_id for tab_id, lifetime in self._bindings.items() if self._ready_to_release(lifetime)]
                if ready:
                    for tab_id in ready:
                        self._deliver_retirement(self._bindings.pop(tab_id))
                    continue
                extent, self._pending_extent = self._pending_extent, None
                if extent is None or self._disposed:
                    return
                if self._layouts.resize(*extent, self._active):
                    presentation = self._layouts.arrange(self._tabs, self._floating, self._active, self._snapshot.revision)
                    if presentation != self._presentation:
                        self._presentation = presentation
                        self._notify(self._presentation_listeners)
        finally:
            self._busy = False

    def _deliver_retirement(self, lifetime: _BindingLifetime) -> None:
        errors: list[Exception] = []
        if lifetime.binding.release is not None:
            try:
                lifetime.binding.release()
            except Exception as error:
                errors.append(error)
        if lifetime.close_event is not None and self._on_closed is not None:
            try:
                self._on_closed(lifetime.close_event)
            except Exception as error:
                errors.append(error)
        if errors:
            _LOGGER.error("Magic Tabs binding retirement failed",
                          exc_info=ExceptionGroup("Binding retirement failed", errors))
