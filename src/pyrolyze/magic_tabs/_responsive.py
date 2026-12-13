"""Responsive placement profiles over one set of logical tabs."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from ._layout import MIN_PANE_SIZE, PaneLayout, layout_regions, pane_bounds

if TYPE_CHECKING:
    from ._workbench import Arrangement, Floating, Tab, TabId


@dataclass(frozen=True, slots=True)
class LayoutVariant:
    id: str
    layout: PaneLayout
    fallback: str
    min_width: int = 0
    min_height: int = 0

    def __post_init__(self) -> None:
        regions = layout_regions(self.layout)
        if (not self.id or not all(regions) or len(set(regions)) != len(regions)
                or self.fallback not in regions or self.min_width < 0 or self.min_height < 0):
            raise ValueError("invalid responsive layout variant")


@dataclass(frozen=True, slots=True)
class _Placement:
    region: str
    order: tuple[TabId, ...] = ()
    selected: TabId | None = None

    def without(self, tab_id: TabId) -> _Placement:
        if tab_id not in self.order:
            return self
        index = self.order.index(tab_id)
        order = self.order[:index] + self.order[index + 1:]
        selected = self.selected
        if selected == tab_id:
            selected = order[min(index, len(order) - 1)] if order else None
        return replace(self, order=order, selected=selected)

    def select(self, tab_id: TabId) -> _Placement:
        if tab_id in self.order and self.selected != tab_id:
            return replace(self, selected=tab_id)
        return self


@dataclass(slots=True)
class _Profile:
    layout: PaneLayout | None
    fallback: str
    placements: tuple[_Placement, ...]

    def knows(self, region: str) -> bool:
        return any(pane.region == region for pane in self.placements)

    def place(self, tab_id: TabId, region: str, before: TabId | None = None) -> bool:
        destination = region if self.knows(region) else self.fallback
        placements = []
        for pane in self.placements:
            pane = pane.without(tab_id)
            if pane.region == destination:
                index = pane.order.index(before) if before is not None else len(pane.order)
                pane = replace(pane, order=pane.order[:index] + (tab_id,) + pane.order[index:], selected=tab_id)
            placements.append(pane)
        updated = tuple(placements)
        changed = updated != self.placements
        self.placements = updated
        return changed

    def remove(self, tab_id: TabId) -> None:
        self.placements = tuple(pane.without(tab_id) for pane in self.placements)

    def select(self, tab_id: TabId) -> None:
        self.placements = tuple(pane.select(tab_id) for pane in self.placements)

    def with_layout(self, layout: PaneLayout) -> _Profile:
        panes = {pane.region: pane for pane in self.placements}
        return _Profile(layout, self.fallback, tuple(panes.get(name, _Placement(name)) for name in layout_regions(layout)))

    def arrangement(self, tabs: dict[TabId, Tab], floating: tuple[Floating, ...], active: TabId | None,
                    revision: int) -> Arrangement:
        from ._workbench import Arrangement, Region

        regions = tuple(Region(pane.region, tuple(tabs[tab_id] for tab_id in pane.order),
                               active if active in pane.order else pane.selected)
                        for pane in self.placements)
        return Arrangement(regions, tuple(tabs.values()), floating, active, revision, self.layout)


class ResponsiveLayouts:
    """Remember placement independently from logical tab and floating-host records."""

    def __init__(self, variants: tuple[LayoutVariant, ...], initial: Arrangement) -> None:
        if len({variant.id for variant in variants}) != len(variants):
            raise ValueError("responsive layout IDs must be unique")
        self._variants = tuple(sorted(variants, key=lambda item: (item.min_width, item.min_height), reverse=True))
        largest = self._variants[0] if self._variants else None
        if largest is not None and largest.layout != initial.docking_layout:
            raise ValueError("the largest responsive layout must match the initial layout")
        self._fallback = next((variant for variant in self._variants
                               if variant.min_width == variant.min_height == 0 and isinstance(variant.layout, str)), None)
        if self._variants and self._fallback is None:
            raise ValueError("responsive layouts need an unconditional single-pane fallback")
        self._current = _Profile(initial.layout, largest.fallback if largest else initial.regions[0].id,
                                 tuple(_Placement(pane.id) for pane in initial.regions))
        self._committed = self._current
        self._profiles = {largest.id: self._current} if largest else {}
        self._emergency: _Profile | None = None
        self._preferred: dict[TabId, str] = {}

    @property
    def enabled(self) -> bool:
        return bool(self._variants)

    def _initialized(self) -> tuple[_Profile, ...]:
        profiles = tuple(self._profiles.values()) if self._variants else (self._current,)
        return profiles if self._emergency is None else (*profiles, self._emergency)

    def knows(self, region: str) -> bool:
        return (any(profile.knows(region) for profile in self._initialized())
                or any(region in layout_regions(variant.layout) for variant in self._variants))

    def open(self, tab_id: TabId, region: str, *, place_in_current: bool = True) -> None:
        self._preferred[tab_id] = region
        for profile in self._initialized():
            if place_in_current or profile is not self._current:
                profile.place(tab_id, region)

    def remove(self, tab_id: TabId) -> None:
        for profile in self._initialized():
            profile.remove(tab_id)

    def forget(self, tab_id: TabId) -> None:
        self.remove(tab_id)
        self._preferred.pop(tab_id, None)

    def select(self, tab_id: TabId) -> None:
        for profile in self._initialized():
            profile.select(tab_id)

    def move(self, tab_id: TabId, region: str, before: TabId | None) -> bool:
        return self._current.place(tab_id, region, before)

    def split(self, layout: PaneLayout) -> None:
        edited = self._current.with_layout(layout)
        if self._current is self._emergency:
            assert self._fallback is not None
            self._profiles[self._fallback.id] = edited
        else:
            for name, profile in self._profiles.items():
                if profile is self._current:
                    self._profiles[name] = edited
                    break
        self._current = edited

    def commit_layout(self) -> None:
        self._committed = self._current

    def arrange(self, tabs: dict[TabId, Tab], floating: tuple[Floating, ...], active: TabId | None,
                revision: int, *, committed: bool = False) -> Arrangement:
        profile = self._committed if committed else self._current
        return profile.arrangement(tabs, floating, active, revision)

    def resize(self, width: int, height: int, active: TabId | None) -> bool:
        if self._fallback is None:
            return False
        variant = next((variant for variant in self._variants if self._fits(variant, width, height)), None)
        if variant is None:
            if self._emergency is None:
                self._emergency = self._seed(self._fallback.layout, self._fallback.fallback, active)
            profile = self._emergency
        else:
            profile = self._profiles.get(variant.id)
            if profile is None:
                profile = self._seed(variant.layout, variant.fallback, active)
                self._profiles[variant.id] = profile
        changed = profile is not self._current
        self._current = profile
        return changed

    def _seed(self, layout: PaneLayout, fallback: str, active: TabId | None) -> _Profile:
        panes = {name: _Placement(name) for name in layout_regions(layout)}
        for pane in self._current.placements:
            for tab_id in pane.order:
                preferred = self._preferred.get(tab_id, fallback)
                destination = preferred if preferred in panes else fallback
                target = panes[destination]
                order = (*target.order, tab_id)
                panes[destination] = replace(target, order=order, selected=order[0])
        profile = _Profile(layout, fallback, tuple(panes.values()))
        if active is not None:
            profile.select(active)
        return profile

    def _fits(self, variant: LayoutVariant, width: int, height: int) -> bool:
        saved = self._profiles.get(variant.id)
        margin = 24 if saved is self._current else 0
        if width < variant.min_width - margin or height < variant.min_height - margin:
            return False
        layout = saved.layout if saved is not None else variant.layout
        return isinstance(layout, str) or all(
            min(pane_width, pane_height) >= MIN_PANE_SIZE
            for _, _, pane_width, pane_height in pane_bounds(layout, (0, 0, width, height)).values()
        )
