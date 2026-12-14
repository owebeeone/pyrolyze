"""Portable panel descriptions and lazy discovery of native desktop providers.

A provider is a module implementing the desktop surface, panel mount, native
event loop and window placement hooks. Providers are loaded only on mount.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from importlib import import_module
from importlib.metadata import entry_points
from types import ModuleType
from typing import Any, Protocol

from .magic_tabs import Floating

DEFAULT_DESKTOP_BACKEND = "qt6"


def load_desktop_backend(name: str) -> ModuleType:
    """Use an installed provider or the conventional source checkout module."""
    if not name.isidentifier():
        raise ValueError("invalid desktop backend name")
    providers = tuple(entry_points(group="pyrolyze.desktop", name=name))
    if len(providers) > 1:
        raise ValueError(f"multiple desktop providers for {name!r}")
    if providers:
        return providers[0].load()
    return import_module(f"pyrolyze_{name}.extensions.desktop")


@dataclass(frozen=True)
class PanelItem:
    id: str
    kind: str
    label: str
    action: Callable[..., Any] | None = None
    value: object = None
    enabled: bool = True
    row: str = ""
    weight: float = 1.0
    image: Any = None


class PanelBinding(Protocol):
    """Host-supplied content and actions, independent of native widgets."""

    shell: Any
    kind: str

    def items(self) -> list[PanelItem]: ...
    def invoke(self, item: PanelItem, *args: Any) -> None: ...
    def accessible(self, item: PanelItem) -> str: ...
    def floating_host(self) -> Floating | None: ...


class PanelSurface:
    """Only the form layout is shared. Magic Tabs owns native page placement."""

    def __init__(self, widget: Any, mount: PanelBinding) -> None:
        self.widget, self.mount = widget, mount
        self.shell = mount.shell
        self.kind = mount.kind
        self.controls: dict[str, Any] = {}
        self.items: dict[str, PanelItem] = {}
        self.last: tuple[Any, ...] | None = None
        self.float_header: Any = None
        self.floating: Floating | None = None
        self.header_height = 0

    def invoke(self, key: str, *args: Any) -> None:
        item = self.items.get(key)
        if (
            item
            and item.enabled
            and item.action
            and id(self.widget) in self.shell.views
        ):
            self.mount.invoke(item, *args)

    def accessible(self, item: PanelItem) -> str:
        return self.mount.accessible(item)

    def is_child(self) -> bool:
        bar = next((v for v in self.shell.views.values() if v.kind == "bar"), None)
        return (
            bar is not None
            and self.window() is not None
            and self.window() != bar.window()
        )

    def refresh(self) -> None:
        appearance = self.shell.appearance
        floating = self.mount.floating_host() if self.is_child() else None
        self.a = appearance
        self.t = appearance.palette
        self.bg = self.t.panel if self.kind == "rail" else self.t.window
        width = self.shell.rail_width() if self.kind == "rail" else self.width()
        key = (
            self.shell.revision,
            floating,
            width,
            self.viewport_height(),
            appearance,
            self.shell.image_version,
        )
        if key == self.last:
            return
        self.last = key
        if self.floating is not floating:
            if self.float_header is not None:
                self.remove_header()
                self.float_header = None
            self.floating = floating
            if floating is not None:
                self.float_header = self.create_header()
                self.shell.docking.bind_floating(self.float_header, floating)
        self.header_height = round(32 * appearance.zoom) if floating else 0
        if floating:
            self.header_text = f"⠿   {floating.tab.title}   ·   Drag to dock"
        try:
            rows = self.mount.items()
        except Exception:
            self.shell.render_error(self.kind)
            rows = [PanelItem("error", "hint", "This tool could not render.")]
            self.last = (self.shell.revision, *key[1:])
        self.items = {item.id: item for item in rows}
        for name in set(self.controls) - self.items.keys():
            self.remove(self.controls.pop(name))
        z = appearance.zoom
        font = 15 * z * appearance.font_scale / 10
        gap = max(3, round(8 * z))
        pad = round(14 * z)
        total = max(1, width - 2 * pad - (13 if self.kind == "rail" else 0))
        y = pad
        self.begin(width)
        groups: list[list[PanelItem]] = []
        for item in rows:
            if groups and item.row and item.row == groups[-1][0].row:
                groups[-1].append(item)
            else:
                groups.append([item])
        for group in groups:
            if group[0].kind == "card" and total < 2 * (74 * z + 7 * font):
                lanes = [[item] for item in group]
            elif group[0].kind == "label" and len(group) == 4 and total < 14 * font:
                lanes = [group[:1], group[1:]]
            else:
                lanes = [group]
            for lane in lanes:
                available = total - gap * (len(lane) - 1)
                weight = sum(i.weight for i in lane)
                x = pad
                h = 0
                for item in lane:
                    w = max(1, round(available * item.weight / weight))
                    size = max(
                        9,
                        round(
                            font
                            * {"heading": 1.08, "hint": 0.8, "card": 0.82}.get(
                                item.kind, 0.88
                            )
                        ),
                    )
                    height = max(
                        round((52 if item.kind == "card" else 32) * z), size + 12
                    )
                    if item.kind == "hint":
                        height = max(
                            height,
                            round(
                                size * 1.5 * (1 + len(item.label) * size * 0.58 // w)
                            ),
                        )
                    if item.kind == "heading":
                        y += round(4 * z)
                    h = max(h, height)
                    self.put(item, (x, y, w, height), size)
                    x += w + gap
                y += h + gap
        self.end(y + pad)

    def window(self) -> Any:
        raise NotImplementedError

    def width(self) -> int:
        raise NotImplementedError

    def viewport_height(self) -> int:
        raise NotImplementedError

    def begin(self, width: int) -> None:
        raise NotImplementedError

    def put(self, item: PanelItem, box: tuple[int, int, int, int], size: int) -> None:
        raise NotImplementedError

    def end(self, height: int) -> None:
        raise NotImplementedError

    def remove(self, control: Any) -> None:
        raise NotImplementedError

    def create_header(self) -> Any:
        raise NotImplementedError

    def remove_header(self) -> None:
        raise NotImplementedError
