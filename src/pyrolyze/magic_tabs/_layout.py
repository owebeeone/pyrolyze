"""Toolkit-independent pane layout and integer allocation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


type PaneLayout = str | PaneGroup
type PaneBounds = tuple[int, int, int, int]
type SplitEdge = Literal["left", "right", "above", "below"]
MIN_PANE_SIZE = 64


@dataclass(frozen=True, slots=True)
class PaneGroup:
    """Place two or more regions or groups across or down an allocation."""

    children: tuple[PaneLayout, ...]
    vertical: bool = False
    weights: tuple[int, ...] | None = None

    def __post_init__(self) -> None:
        if len(self.children) < 2:
            raise ValueError("a pane group needs at least two children")
        if self.weights is not None and (len(self.weights) != len(self.children) or min(self.weights) <= 0):
            raise ValueError("a pane group needs one positive weight per child")


def layout_regions(layout: PaneLayout) -> tuple[str, ...]:
    if isinstance(layout, str):
        return (layout,)
    return tuple(region for child in layout.children for region in layout_regions(child))


def split_group(original: str, new: str, edge: SplitEdge) -> PaneGroup:
    children = (new, original) if edge in ("left", "above") else (original, new)
    return PaneGroup(children, vertical=edge in ("above", "below"))


def replace_pane(layout: PaneLayout, region: str, replacement: PaneGroup) -> PaneLayout:
    if isinstance(layout, str):
        return replacement if layout == region else layout
    return PaneGroup(tuple(replace_pane(child, region, replacement) for child in layout.children),
                     layout.vertical, layout.weights)


def split_edge_at(bounds: tuple[float, float, float, float], point: tuple[float, float], *, gap: int = 4) -> SplitEdge | None:
    """Find the nearest eligible edge inside a pane."""
    x, y, width, height = bounds
    px, py = point
    if not (x <= px < x + width and y <= py < y + height) or min(width, height) < MIN_PANE_SIZE:
        return None
    candidates: tuple[tuple[SplitEdge, float, float], ...] = (
        ("left", px - x, width), ("right", max(0, x + width - 1 - px), width),
        ("above", py - y, height), ("below", max(0, y + height - 1 - py), height),
    )
    eligible = [(edge, distance) for edge, distance, span in candidates
                if span >= 2 * MIN_PANE_SIZE + gap and 0 <= distance < 24]
    return min(eligible, key=lambda item: item[1])[0] if eligible else None


def pane_bounds(layout: PaneLayout, bounds: PaneBounds, *, gap: int = 4) -> dict[str, PaneBounds]:
    """Allocate sibling shares, including gaps and integer rounding."""
    panes: dict[str, PaneBounds] = {}

    def allocate(node: PaneLayout, rect: PaneBounds) -> None:
        if isinstance(node, str):
            panes[node] = rect
            return
        x, y, width, height = rect
        count = len(node.children)
        span = height if node.vertical else width
        spacing = min(gap, span // (count - 1))
        available = span - spacing * (count - 1)
        weights = node.weights or (1,) * count
        total = sum(weights)
        used = 0
        for index, (child, weight) in enumerate(zip(node.children, weights, strict=True)):
            start = available * used // total
            used += weight
            length = available * used // total - start
            offset = start + index * spacing
            child_bounds = (x, y + offset, width, length) if node.vertical else (x + offset, y, length, height)
            allocate(child, child_bounds)

    allocate(layout, bounds)
    return panes
