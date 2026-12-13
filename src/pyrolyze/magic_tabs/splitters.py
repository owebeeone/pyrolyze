"""Shared divider measurements and live preview for native Magic Tabs surfaces."""

from __future__ import annotations

from dataclasses import dataclass, replace
from math import gcd
from typing import TYPE_CHECKING

from ._layout import MIN_PANE_SIZE, PaneBounds, PaneGroup, PaneLayout, layout_regions, pane_bounds
from .drag import PANE_GAP

if TYPE_CHECKING:
    from ._workbench import Arrangement, Workbench


type Point = tuple[float, float]


@dataclass(frozen=True, slots=True)
class Divider:
    bounds: PaneBounds
    vertical: bool  # Children stack vertically, so this handle moves up and down.
    anchors: tuple[str, ...]
    sizes: tuple[int, ...]
    index: int

    def resize(self, layout: PaneLayout, delta: int) -> PaneLayout:
        """Locate the same siblings even if the view suppressed empty regions."""
        if not isinstance(layout, PaneGroup) or not delta:
            return layout
        groups = tuple(layout_regions(child) for child in layout.children)
        positions = tuple(i for i, names in enumerate(groups) if any(a in names for a in self.anchors))
        if len(positions) == 1:
            i = positions[0]
            children = list(layout.children)
            children[i] = self.resize(children[i], delta)
            return replace(layout, children=tuple(children))
        if len(positions) != len(self.anchors):
            return layout
        sizes = list(self.sizes)
        sizes[self.index] += delta
        sizes[self.index + 1] -= delta
        if min(sizes) <= 0:
            return layout
        # Preserve the relative share of any temporarily hidden siblings.
        weights = layout.weights or (1,) * len(groups)
        total = sum(weights[i] for i in positions)
        updated = [weight * sum(sizes) for weight in weights]
        for position, size in zip(positions, sizes, strict=True):
            updated[position] = total * size
        divisor = gcd(*updated)
        return replace(layout, weights=tuple(value // divisor for value in updated))


def _measure(layout: PaneLayout, panes: dict[str, PaneBounds], handles: list[Divider]) -> PaneBounds:
    if isinstance(layout, str):
        return panes[layout]
    children = [_measure(child, panes, handles) for child in layout.children]
    x, y = children[0][:2]
    last_x, last_y, w, h = children[-1]
    width, height = last_x + w - x, last_y + h - y
    axis = int(layout.vertical)
    sizes = tuple(child[axis + 2] for child in children)
    anchors = tuple(layout_regions(child)[0] for child in layout.children)
    for i, child in enumerate(children[:-1]):
        edge = child[axis] + sizes[i]
        gap = children[i + 1][axis] - edge
        rect = (x, edge, width, gap) if layout.vertical else (edge, y, gap, height)
        handles.append(Divider(rect, layout.vertical, anchors, sizes, i))
    return x, y, width, height


@dataclass(slots=True)
class _Drag:
    state: Arrangement
    handle: Divider
    origin: Point
    delta: int = 0

    def preview(self, bounds: PaneBounds, delta: int) -> dict[str, PaneBounds]:
        layout = self.handle.resize(self.state.docking_layout, delta)
        return pane_bounds(layout, bounds, gap=PANE_GAP)

    def move(self, point: Point, bounds: PaneBounds) -> None:
        axis = int(self.handle.vertical)
        change = round(point[axis] - self.origin[axis])
        sign = 1 if change >= 0 else -1
        shrinking = self.handle.index + (change > 0)
        limit = max(0, self.handle.sizes[shrinking] - MIN_PANE_SIZE)
        # A nested group may need more room than one leaf. Find the closest
        # legal position without changing proportions inside the group.
        low, high = 0, min(abs(change), limit)
        while low < high:
            mid = (low + high + 1) // 2
            panes = self.preview(bounds, sign * mid)
            if all(rect[axis + 2] >= MIN_PANE_SIZE for rect in panes.values()):
                low = mid
            else:
                high = mid - 1
        self.delta = sign * low


class Splitters:
    """One native surface. Motion changes geometry only, release publishes once."""

    def __init__(self, workbench: Workbench) -> None:
        self.workbench = workbench
        self.handles: list[Divider] = []
        self._bounds: PaneBounds = (0, 0, 0, 0)
        self._state: Arrangement | None = None
        self._drag: _Drag | None = None

    @property
    def active(self) -> bool:
        return self._drag is not None

    def layout(self, bounds: PaneBounds) -> dict[str, PaneBounds]:
        state = self.workbench.presentation
        if bounds != self._bounds or state is not self._state:
            self.cancel()
        self._bounds, self._state = bounds, state
        if self._drag is None:
            panes = pane_bounds(state.docking_layout, bounds, gap=PANE_GAP)
        else:
            panes = self._drag.preview(bounds, self._drag.delta)
        self.handles.clear()
        _measure(state.docking_layout, panes, self.handles)
        return panes

    def begin(self, index: int, point: Point) -> None:
        self.cancel()
        if self._state is self.workbench.presentation and 0 <= index < len(self.handles):
            self._drag = _Drag(self._state, self.handles[index], point)

    def move(self, point: Point) -> None:
        if self._drag is not None:
            self._drag.move(point, self._bounds)

    def cancel(self) -> None:
        self._drag = None

    def release(self) -> None:
        drag, self._drag = self._drag, None
        if drag is not None and drag.delta:
            self.workbench._resize_panes(drag.state, lambda layout: drag.handle.resize(layout, drag.delta))
