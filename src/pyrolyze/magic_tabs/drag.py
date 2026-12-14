"""Shared docking proposals over an adapter's measured native widgets."""

from dataclasses import dataclass

from ._layout import MIN_PANE_SIZE, PaneBounds, SplitEdge, pane_bounds, split_edge_at, split_group
from ._workbench import Floating, Result, TabId, Workbench

PANE_GAP = 4
type HitBounds = tuple[float, float, float, float]


def contains(rect: HitBounds, point: tuple[float, float]) -> bool:
    x, y, width, height = rect
    return x <= point[0] < x + width and y <= point[1] < y + height


@dataclass(frozen=True, slots=True)
class TabHit:
    tab_id: TabId
    bounds: HitBounds


@dataclass(frozen=True, slots=True)
class PaneHit:
    region: str
    bounds: PaneBounds
    tabs: tuple[TabHit, ...] = ()
    strip: HitBounds | None = None
    right_to_left: bool = False
    attached_ids: tuple[TabId, ...] | None = None
    native_bounds: HitBounds | None = None


@dataclass(frozen=True, slots=True)
class DropCue:
    pane: PaneHit
    marker: PaneBounds
    token: object
    before: TabId | None = None
    edge: SplitEdge | None = None
    existing: PaneBounds | None = None
    incoming: PaneBounds | None = None
    divider: PaneBounds | None = None


def cue_strokes(cue: DropCue) -> tuple[PaneBounds, ...]:
    """Allocate disjoint required strokes for a landing cue."""
    rectangles = []
    for bounds, stroke in ((cue.existing, 1), (cue.incoming, 2)):
        if bounds is None:
            continue
        x, y, width, height = bounds
        if min(width, height) <= 2 * stroke:
            rectangles.append(bounds)
        else:
            rectangles.extend(((x, y, width, stroke), (x, y + height - stroke, width, stroke),
                               (x, y + stroke, stroke, height - 2 * stroke),
                               (x + width - stroke, y + stroke, stroke, height - 2 * stroke)))
    if cue.divider is not None:
        rectangles.append(cue.divider)
    return tuple(rectangles) or (cue.marker,)


@dataclass(frozen=True, slots=True)
class DragLabel:
    bounds: PaneBounds
    text: str
    edge: SplitEdge | None = None


@dataclass(frozen=True, slots=True)
class DragFeedback:
    badge: DragLabel
    zones: tuple[DragLabel, ...]
    active: DragLabel | None


def _badge_bounds(point: tuple[float, float], viewport: PaneBounds, text: str,
                  zones: tuple[DragLabel, ...]) -> PaneBounds:
    """Keep the title near the pointer without hiding the docking targets."""
    x, y, w, h = viewport
    px, py = map(round, point)
    width, height = min(w, 28 + len(text) * 8), min(h, 28)
    left = px + 14 if px + 14 + width <= x + w else px - 14 - width
    left = max(x, min(left, x + w - width))
    choices = [py + 16, py - height - 16]
    if zones:
        choices.extend((max(z.bounds[1] + z.bounds[3] for z in zones) + 6,
                        min(z.bounds[1] for z in zones) - height - 6))
    for top in sorted(choices, key=lambda t: abs(t + height // 2 - py)):
        if y <= top <= y + h - height and not any(
            left < a + c and a < left + width and top < b + d and b < top + height
            for a, b, c, d in (zone.bounds for zone in zones)
        ):
            return left, top, width, height
    return left, max(y, min(py + 16, y + h - height)), width, height


class DockDrag:
    """Resolve and consume one drag against a specific workbench projection."""

    def __init__(self, workbench: Workbench, source: str | Floating, tab_id: TabId) -> None:
        self.workbench = workbench
        self.source = source
        self.tab_id = tab_id
        self.arrangement = workbench.presentation
        self._token = object()
        self._ended = False
        if isinstance(source, Floating):
            # A second tear-off of the same tab belongs to a different window.
            self._attached = source in self.arrangement.floating and source.tab.id == tab_id
        else:
            self._attached = any(region.id == source and any(tab.id == tab_id for tab in region.tabs)
                                 for region in self.arrangement.regions)

    def zones(self, pane: PaneHit) -> tuple[DragLabel, ...]:
        """Use the same targets for painting and hit testing, below the tab strip."""
        x, y, width, height = pane.bounds
        top = max(y, round(pane.strip[1] + pane.strip[3])) if pane.strip else y
        available = y + height - top
        if width < 32 or available < 20:
            return ()
        attached = pane.attached_ids if pane.attached_ids is not None else tuple(t.tab_id for t in pane.tabs)
        horizontal = bool(attached) and width >= 2 * MIN_PANE_SIZE + PANE_GAP and height >= MIN_PANE_SIZE
        vertical = bool(attached) and height >= 2 * MIN_PANE_SIZE + PANE_GAP and width >= MIN_PANE_SIZE
        cell_w = min(86, (width - 8) // (3 if horizontal else 1) - 4)
        cell_h = min(32, available // (3 if vertical else 1) - 4)
        cx = x + (width - cell_w) // 2
        cy = max(y + (height - cell_h) // 2, top + (cell_h + 4 if vertical else 0))
        zones = []

        def add(edge: SplitEdge | None, dx: int, dy: int, text: str, compact: str) -> None:
            bounds = cx + dx * (cell_w + 4), cy + dy * (cell_h + 4), cell_w, cell_h
            zones.append(DragLabel(bounds, text if cell_w >= 70 else compact, edge))

        if pane.region != self.source:
            add(None, 0, 0, "Join tabs" if attached else "Move here", "Join" if cell_w >= 36 else "+")
        if horizontal:
            add("left", -1, 0, "← Left", "←")
            add("right", 1, 0, "Right →", "→")
        if vertical:
            add("above", 0, -1, "↑ Above", "↑")
            add("below", 0, 1, "↓ Below", "↓")
        return tuple(zones)

    def feedback(self, pane: PaneHit | None, point: tuple[float, float], viewport: PaneBounds,
                 cue: DropCue | None) -> DragFeedback:
        zones = self.zones(pane) if pane is not None else ()
        active = next((zone for zone in zones if cue is not None and cue.incoming is not None
                       and zone.edge == cue.edge), None)
        title = next(tab.title for tab in self.arrangement.tabs if tab.id == self.tab_id)
        text = "⠿  " + (title if len(title) <= 24 else title[:23] + "…")
        return DragFeedback(DragLabel(_badge_bounds(point, viewport, text, zones), text), zones, active)

    def resolve(self, pane: PaneHit, point: tuple[float, float], *, strip_hit: bool | None = None) -> DropCue | None:
        hit_bounds = pane.native_bounds if pane.native_bounds is not None else pane.bounds
        if (self._ended or not self._attached or self.workbench.presentation is not self.arrangement
                or not contains(hit_bounds, point)):
            return None
        region = next((region for region in self.arrangement.regions if region.id == pane.region), None)
        measured = tuple(tab.tab_id for tab in pane.tabs)
        attached = pane.attached_ids if pane.attached_ids is not None else measured
        if region is None or tuple(tab.id for tab in region.tabs) != attached:
            return None
        measured_set = set(measured)
        if tuple(tab_id for tab_id in attached if tab_id in measured_set) != measured:
            return None
        if not attached:
            return DropCue(pane, pane.bounds, self._token, incoming=pane.bounds)
        if strip_hit is None:
            strip_hit = pane.strip is not None and contains(pane.strip, point)
        if strip_hit:
            if pane.strip is None:
                return None
            return self._insertion(pane, attached, pane.strip, point[0])
        zone = next((item for item in self.zones(pane) if contains(item.bounds, point)), None)
        if zone is not None and zone.edge is None:
            return DropCue(pane, pane.bounds, self._token, incoming=pane.bounds)
        edge = zone.edge if zone else split_edge_at(hit_bounds, point, gap=PANE_GAP)
        if edge is not None:
            layout = split_group("existing", "incoming", edge)
            bounds = pane_bounds(layout, pane.bounds, gap=PANE_GAP)
            x, y, width, height = bounds[layout.children[0]]
            divider = (x, y + height, width, PANE_GAP) if layout.vertical else (x + width, y, PANE_GAP, height)
            return DropCue(pane, pane.bounds, self._token, edge=edge, existing=bounds["existing"], incoming=bounds["incoming"],
                           divider=divider)
        return None

    def _insertion(self, pane: PaneHit, attached: tuple[TabId, ...], strip: HitBounds, mouse_x: float) -> DropCue | None:
        slots = pane.tabs
        if not slots:
            return None
        rtl = pane.right_to_left
        index = len(slots)
        for position, tab in enumerate(slots):
            x, _, width, _ = tab.bounds
            midpoint = x + (width / 2 if pane.native_bounds is not None else width // 2)
            if (mouse_x < midpoint) != rtl:
                index = position
                break
        before = slots[index].tab_id if index < len(slots) else None
        if before is None and slots[-1].tab_id != attached[-1]:
            return None
        position = attached.index(before) if before is not None else len(attached)
        if pane.region == self.source and self.tab_id in attached[max(0, position - 1):position + 1]:
            return None
        x, _, width, _ = slots[min(index, len(slots) - 1)].bounds
        if rtl != (index == len(slots)):
            x += width
        strip_x, strip_y, strip_width, strip_height = strip
        if not strip_x <= x <= strip_x + strip_width:
            return None
        return DropCue(pane, (round(x) - 1, round(strip_y), 3, round(strip_height)), self._token, before=before)

    def release(self, painted: DropCue | None, current: DropCue | None) -> Result | None:
        live = not self._ended and self.workbench.presentation is self.arrangement
        self._ended = True
        if live and painted is not None and painted.token is self._token and painted == current:
            if painted.edge is not None:
                return self.workbench.split(self.tab_id, region=painted.pane.region, edge=painted.edge)
            return self.workbench.move(self.tab_id, region=painted.pane.region, before=painted.before)
        return None
