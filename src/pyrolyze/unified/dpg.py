#@pyrolyze

"""Dear PyGui unified API (single module).

- :class:`DpgUnifiedNativeLibrary` — portable ``UIElement`` builders.
- :data:`DpgUx` — alias of that class (no generated ``UI_INTERFACE`` / ``mounts``
  on :class:`~pyrolyze.backends.dearpygui.generated_library.DearPyGuiUiLibrary` yet;
  structural DPG uses other entry points).
- :class:`DpgUnifiedEmitters` / :data:`UniDpg` — ``@pyrolyze`` slotted controls
  (``UniDpg.push_button``, …) via ``call_native(_dpg.…)``.

``#@pyrolyze`` is required for :class:`DpgUnifiedEmitters`; load via the PyRolyze
import hook.
"""

from __future__ import annotations

from typing import Any

from frozendict import frozendict

from pyrolyze.api import MISSING, MissingType, UIElement, call_native, pyrolyze
from pyrolyze.backends.dearpygui.generated_library import DearPyGuiUiLibrary
from pyrolyze.backends.model import UiInterface, UiInterfaceEntry

from pyrolyze.unified.base import UnifiedNativeLibrary


class DpgUnifiedNativeLibrary(UnifiedNativeLibrary):
    @property
    def backend_id(self) -> str:
        return "dpg"

    @property
    def native_library_type(self) -> type[Any]:
        return DearPyGuiUiLibrary

    def push_button(self, *, text: str = "", **props: Any) -> UIElement:
        merged = {**props}
        if text:
            merged["label"] = text
        return UIElement(kind="DpgButton", props=merged)

    def toggle(self, *, checked: bool = False, text: str = "", **props: Any) -> UIElement:
        merged = {**props}
        if text:
            merged["label"] = text
        merged["value"] = checked
        return UIElement(kind="DpgCheckbox", props=merged)

    def text_field(self, *, text: str = "", **props: Any) -> UIElement:
        merged = {**props}
        if text:
            merged["value"] = text
        return UIElement(kind="DpgInputText", props=merged)

    def int_field(
        self,
        *,
        value: int = 0,
        min_value: int | None = None,
        max_value: int | None = None,
        step: int = 1,
        **props: Any,
    ) -> UIElement:
        _ = step  # DpgInputInt has no single-step analogue in unified v1
        merged: dict[str, Any] = {"value": value, **props}
        if min_value is not None:
            merged["min_value"] = min_value
        if max_value is not None:
            merged["max_value"] = max_value
        return UIElement(kind="DpgInputInt", props=merged)

    def float_field(
        self,
        *,
        value: float = 0.0,
        min_value: float | None = None,
        max_value: float | None = None,
        step: float = 0.1,
        **props: Any,
    ) -> UIElement:
        _ = step
        merged: dict[str, Any] = {"value": value, **props}
        if min_value is not None:
            merged["min_value"] = min_value
        if max_value is not None:
            merged["max_value"] = max_value
        return UIElement(kind="DpgInputFloat", props=merged)

    def combo_box(
        self,
        *,
        items: tuple[str, ...] = (),
        current_index: int = 0,
        **props: Any,
    ) -> UIElement:
        ci = max(0, min(current_index, len(items) - 1)) if items else 0
        val = items[ci] if items else ""
        merged: dict[str, Any] = {"items": list(items), "value": val, **props}
        return UIElement(kind="DpgCombo", props=merged)

    def slider(
        self,
        *,
        value: int = 0,
        min_value: int = 0,
        max_value: int = 100,
        **props: Any,
    ) -> UIElement:
        merged: dict[str, Any] = {
            "min_value": min_value,
            "max_value": max_value,
            "value": value,
            **props,
        }
        return UIElement(kind="DpgSliderInt", props=merged)

    def progress(self, *, value: float = 0.0, **props: Any) -> UIElement:
        v = max(0.0, min(1.0, value))
        merged = {"value": v, **props}
        return UIElement(kind="DpgProgressBar", props=merged)

    def tab_stack(self, **props: Any) -> UIElement:
        return UIElement(kind="DpgTabBar", props=dict(props))

    def radio_button(self, *, text: str = "", checked: bool = False, **props: Any) -> UIElement:
        merged: dict[str, Any] = {**props}
        if text:
            merged["label"] = text
            merged["items"] = (text,)
            merged["value"] = text if checked else ""
        else:
            merged.setdefault("items", ())
            merged.setdefault("value", "")
        return UIElement(kind="DpgRadioButton", props=merged)

    def text_area(self, *, text: str = "", read_only: bool = False, **props: Any) -> UIElement:
        merged: dict[str, Any] = {
            "value": text,
            "multiline": True,
            "readonly": read_only,
            **props,
        }
        return UIElement(kind="DpgInputText", props=merged)

    def static_text(self, *, text: str = "", **props: Any) -> UIElement:
        merged: dict[str, Any] = {"default_value": text, **props}
        return UIElement(kind="DpgText", props=merged)

    def menu_bar(self, **props: Any) -> UIElement:
        return UIElement(kind="DpgMenuBar", props=dict(props))

    def tool_bar(self, *, title: str = "", **props: Any) -> UIElement:
        merged: dict[str, Any] = {"horizontal": True, **props}
        if title:
            merged["label"] = title
        return UIElement(kind="DpgGroup", props=merged)

    def separator(self, *, horizontal: bool = True, **props: Any) -> UIElement:
        _ = horizontal
        return UIElement(kind="DpgSeparator", props=dict(props))

    def scroll_panel(self, **props: Any) -> UIElement:
        merged: dict[str, Any] = {
            "width": 240,
            "height": 180,
            "horizontal_scrollbar": True,
            "no_scrollbar": False,
            **props,
        }
        return UIElement(kind="DpgChildWindow", props=merged)

    def spacer(self, *, width: int = 0, height: int = 0, **props: Any) -> UIElement:
        merged: dict[str, Any] = {"width": width, "height": height, **props}
        return UIElement(kind="DpgSpacer", props=merged)


DpgUx = DpgUnifiedNativeLibrary

_dpg = DpgUnifiedNativeLibrary()

_EMITTER_ENTRIES: frozendict[str, UiInterfaceEntry] = frozendict(
    {
        "push_button": UiInterfaceEntry(public_name="push_button", kind="DpgButton"),
        "text_field": UiInterfaceEntry(public_name="text_field", kind="DpgInputText"),
        "static_text": UiInterfaceEntry(public_name="static_text", kind="DpgText"),
    }
)


class DpgUnifiedEmitters:
    """Slotted unified controls; factories are :class:`DpgUnifiedNativeLibrary` methods."""

    UI_INTERFACE: UiInterface = UiInterface(
        name="DpgUnifiedEmitters",
        owner=None,
        entries=_EMITTER_ENTRIES,
    )

    @classmethod
    @pyrolyze
    def push_button(
        cls,
        *,
        text: str = "",
        objectName: str | MissingType = MISSING,
        on_clicked: Any = MISSING,
    ) -> None:
        call_native(_dpg.push_button)(text=text, objectName=objectName, on_clicked=on_clicked)

    @classmethod
    @pyrolyze
    def text_field(
        cls,
        *,
        text: str = "",
        objectName: str | MissingType = MISSING,
        on_textChanged: Any = MISSING,
    ) -> None:
        call_native(_dpg.text_field)(
            text=text,
            objectName=objectName,
            on_textChanged=on_textChanged,
        )

    @classmethod
    @pyrolyze
    def static_text(
        cls,
        *,
        text: str = "",
        objectName: str | MissingType = MISSING,
        styleSheet: str | MissingType = MISSING,
    ) -> None:
        call_native(_dpg.static_text)(
            text=text,
            objectName=objectName,
            styleSheet=styleSheet,
        )


DpgUnifiedEmitters.UI_INTERFACE = DpgUnifiedEmitters.UI_INTERFACE.bind_owner(DpgUnifiedEmitters)

UniDpg = DpgUnifiedEmitters

__all__ = [
    "DpgUnifiedEmitters",
    "DpgUnifiedNativeLibrary",
    "DpgUx",
    "UniDpg",
]
