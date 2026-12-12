"""Logical tabs, host placement, and binding ownership."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import NewType

from pyrolyze.api import ComponentRef
from pyrolyze.runtime import ExternalStoreRef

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
    a tab. Floating windows re-dock into their last region.
    """

    def __init__(
        self,
        region_ids: tuple[str, ...],
        bind: Callable[[BindRequest], TabBinding],
        *,
        allow_detach: bool = False,
        on_closed: Callable[[TabClosed], None] | None = None,
    ) -> None:
        if not region_ids or any(not region for region in region_ids) or len(set(region_ids)) != len(region_ids):
            raise ValueError("a workbench needs distinct, nonempty region IDs")
        self._snapshot = Arrangement(tuple(Region(region) for region in region_ids))
        self._bind = bind
        self._allow_detach = allow_detach
        self._outlet: object | None = None
        self._on_closed = on_closed
        self._bindings: dict[TabId, _BindingLifetime] = {}
        self._listeners: list[Callable[[], None]] = []
        self._next_id = 0
        self._view_attached = False
        self._rendered_revision = -1
        self._disposed = False
        self._disposal_pending = False
        self._busy = False

    @property
    def snapshot(self) -> Arrangement:
        return self._snapshot

    def open(self, descriptor: object, *, region: str) -> Applied | Rejected:
        """Bind a new tab and open it in an explicit destination region."""
        return self._run(lambda: self._open(descriptor, region))

    def _open(self, descriptor: object, region: str) -> Applied | Rejected:
        if self._region(region) is None:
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
        tab = Tab(tab_id, binding.title, binding.context_label)
        state = replace(self._snapshot, tabs=(*self._snapshot.tabs, tab))
        self._publish(self._place(state, tab, region, before=None))
        return Applied(tab_id)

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
        regions = tuple(
            replace(region, selected=tab_id) if any(tab.id == tab_id for tab in region.tabs) else region
            for region in self._snapshot.regions
        )
        return self._change(tab_id, replace(self._snapshot, regions=regions, active=tab_id))

    def move(self, tab_id: TabId, *, region: str, before: TabId | None = None) -> Result:
        """Dock a live tab at an explicit destination and optional insertion anchor."""
        return self._run(lambda: self._move(tab_id, region, before))

    def _move(self, tab_id: TabId, region: str, before: TabId | None) -> Result:
        tab = self._tab(tab_id)
        destination = self._region(region)
        if tab is None or destination is None:
            return Rejected("tab or destination region is unavailable")
        if before is not None and not any(candidate.id == before for candidate in destination.tabs):
            return Rejected("insertion anchor is unavailable")
        if before == tab_id:
            return Unchanged()
        return self._change(tab_id, self._place(self._snapshot, tab, region, before))

    def detach(self, tab_id: TabId) -> Result:
        """Float a docked tab in the app's owned-window outlet."""
        return self._run(lambda: self._detach(tab_id))

    def _detach(self, tab_id: TabId) -> Result:
        if not self._allow_detach or self._outlet is None:
            return Rejected("workbench has no enabled floating outlet")
        for region in self._snapshot.regions:
            for tab in region.tabs:
                if tab.id == tab_id:
                    state = self._snapshot
                    regions = tuple(_without(item, tab_id) for item in state.regions)
                    return self._change(tab_id, replace(
                        state, regions=regions, floating=(*state.floating, Floating(tab, region.id)), active=tab_id
                    ))
        return Rejected("tab is not docked")

    def request_window_close(self, host: Floating) -> Result:
        """Re-dock only if the close request belongs to the current floating host."""
        return self._run(lambda: self._close_window(host))

    def _close_window(self, host: Floating) -> Result:
        if host not in self._snapshot.floating:
            return Rejected("floating host is no longer current")
        return self._move(host.tab.id, host.home, None)

    def close(self, tab_id: TabId) -> Result:
        """Close the logical tab, retiring its binding after presentation ends."""
        return self._run(lambda: self._close(tab_id))

    def _close(self, tab_id: TabId) -> Result:
        if self._tab(tab_id) is None:
            return Rejected("tab is closed")
        state = self._snapshot
        regions = tuple(_without(region, tab_id) for region in state.regions)
        floating = tuple(host for host in state.floating if host.tab.id != tab_id)
        active = state.active
        if active == tab_id:
            previous_region = next(
                (updated for old, updated in zip(state.regions, regions) if old is not updated), None
            )
            active = previous_region.selected if previous_region is not None else None
            if active is None:
                active = next((region.selected for region in regions if region.selected is not None), None)
            if active is None and floating:
                active = floating[0].tab.id
        lifetime = self._bindings[tab_id]
        lifetime.retired_at = state.revision + 1
        lifetime.close_event = TabClosed(tab_id)
        self._publish(replace(
            state, regions=regions, tabs=tuple(tab for tab in state.tabs if tab.id != tab_id),
            floating=floating, active=active,
        ))
        return Applied(tab_id)

    def dispose(self) -> None:
        """End the workbench and retire its remaining bindings."""
        if self._disposed:
            return
        self._disposed = True
        self._disposal_pending = True
        self._release_retired()

    def _dispose_now(self) -> None:
        self._disposal_pending = False
        for tab in self._snapshot.tabs:
            lifetime = self._bindings[tab.id]
            lifetime.retired_at = self._snapshot.revision + 1
            lifetime.close_event = WorkbenchDisposed(tab.id)
        self._publish(Arrangement(tuple(Region(region.id) for region in self._snapshot.regions)))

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
        return next((tab for tab in self._snapshot.tabs if tab.id == tab_id), None)

    def _region(self, region: str) -> Region | None:
        return next((item for item in self._snapshot.regions if item.id == region), None)

    @staticmethod
    def _place(state: Arrangement, tab: Tab, region_id: str, before: TabId | None) -> Arrangement:
        regions = []
        for item in state.regions:
            region = _without(item, tab.id)
            if region.id == region_id:
                index = next((i for i, other in enumerate(region.tabs) if other.id == before), len(region.tabs))
                region = replace(region, tabs=(*region.tabs[:index], tab, *region.tabs[index:]), selected=tab.id)
            regions.append(region)
        return replace(state, regions=tuple(regions), active=tab.id,
                       floating=tuple(host for host in state.floating if host.tab.id != tab.id))

    def _run[Outcome: Result](self, command: Callable[[], Outcome]) -> Outcome | Rejected:
        if self._disposed or self._busy:
            return Rejected("workbench is disposed or handling a command")
        self._busy = True
        try:
            return command()
        finally:
            self._busy = False
            self._release_retired()

    def _change(self, tab_id: TabId, state: Arrangement) -> Applied | Unchanged:
        if state == self._snapshot:
            return Unchanged()
        self._publish(state)
        return Applied(tab_id)

    def _publish(self, state: Arrangement) -> None:
        self._snapshot = replace(state, revision=self._snapshot.revision + 1)
        for notify in tuple(self._listeners):
            notify()

    def _ref(self) -> ExternalStoreRef[Arrangement]:
        return ExternalStoreRef(self, self._subscribe, lambda: self._snapshot)

    def _subscribe(self, notify: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(notify)
        return lambda: self._listeners.remove(notify)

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
                if not ready:
                    return
                for tab_id in ready:
                    self._deliver_retirement(self._bindings.pop(tab_id))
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
