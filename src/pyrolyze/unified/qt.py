#@pyrolyze

"""Qt / PySide6 unified API (single module).

- :class:`QtUnifiedNativeLibrary` — portable ``UIElement`` builders (also used as
  ``call_native`` factories for slotted emitters).
- :data:`QtUx` — alias of that class with generated ``CQ*`` / ``mounts`` attached
  for structural ``with QtUx.CQMainWindow():`` / ``mount(QtUx.mounts.…)``.
- :class:`QtUnifiedEmitters` / :data:`UniQt` — ``@pyrolyze`` slotted controls
  (``UniQt.push_button``, …) that call ``call_native(_qt.push_button)(…)`` etc.

This file is ``#@pyrolyze``-marked because :class:`QtUnifiedEmitters` uses
``@pyrolyze`` classmethods; load it via the PyRolyze import hook (or explicit
compile) like ``generated_library.py``.
"""

from __future__ import annotations

from typing import Any

from frozendict import frozendict

from pyrolyze.api import MISSING, MissingType, UIElement, call_native, pyrolyze
from pyrolyze.backends.model import UiInterface, UiInterfaceEntry
from pyrolyze.backends.pyside6.generated_library import PySide6UiLibrary

from pyrolyze.unified.base import UnifiedNativeLibrary


class QtUnifiedNativeLibrary(UnifiedNativeLibrary):
    @property
    def backend_id(self) -> str:
        return "qt"

    @property
    def native_library_type(self) -> type[Any]:
        return PySide6UiLibrary

    def push_button(self, *, text: str = "", **props: Any) -> UIElement:
        merged = {"text": text, **props}
        return UIElement(kind="QPushButton", props=merged)

    def toggle(self, *, checked: bool = False, text: str = "", **props: Any) -> UIElement:
        merged = {"text": text, "checked": checked, **props}
        return UIElement(kind="QCheckBox", props=merged)

    def text_field(self, *, text: str = "", **props: Any) -> UIElement:
        merged = {"text": text, **props}
        return UIElement(kind="QLineEdit", props=merged)

    def int_field(
        self,
        *,
        value: int = 0,
        min_value: int | None = None,
        max_value: int | None = None,
        step: int = 1,
        **props: Any,
    ) -> UIElement:
        merged: dict[str, Any] = {"value": value, "singleStep": step, **props}
        if min_value is not None:
            merged["minimum"] = min_value
        if max_value is not None:
            merged["maximum"] = max_value
        return UIElement(kind="QSpinBox", props=merged)

    def float_field(
        self,
        *,
        value: float = 0.0,
        min_value: float | None = None,
        max_value: float | None = None,
        step: float = 0.1,
        **props: Any,
    ) -> UIElement:
        merged: dict[str, Any] = {"value": value, "singleStep": step, **props}
        if min_value is not None:
            merged["minimum"] = min_value
        if max_value is not None:
            merged["maximum"] = max_value
        return UIElement(kind="QDoubleSpinBox", props=merged)

    def combo_box(
        self,
        *,
        items: tuple[str, ...] = (),
        current_index: int = 0,
        **props: Any,
    ) -> UIElement:
        merged: dict[str, Any] = {"items": list(items), "currentIndex": current_index, **props}
        return UIElement(kind="QComboBox", props=merged)

    def slider(
        self,
        *,
        value: int = 0,
        min_value: int = 0,
        max_value: int = 100,
        **props: Any,
    ) -> UIElement:
        merged: dict[str, Any] = {
            "minimum": min_value,
            "maximum": max_value,
            "value": value,
            "orientation": "Horizontal",
            **props,
        }
        return UIElement(kind="QSlider", props=merged)

    def progress(self, *, value: float = 0.0, **props: Any) -> UIElement:
        v = max(0.0, min(1.0, value))
        merged = {"maximum": 100, "value": int(round(v * 100)), **props}
        return UIElement(kind="QProgressBar", props=merged)

    def tab_stack(self, **props: Any) -> UIElement:
        return UIElement(kind="QTabWidget", props=dict(props))

    def radio_button(self, *, text: str = "", checked: bool = False, **props: Any) -> UIElement:
        merged = {"text": text, "checked": checked, **props}
        return UIElement(kind="QRadioButton", props=merged)

    def text_area(self, *, text: str = "", read_only: bool = False, **props: Any) -> UIElement:
        merged: dict[str, Any] = {"plainText": text, "readOnly": read_only, **props}
        return UIElement(kind="QPlainTextEdit", props=merged)

    def static_text(self, *, text: str = "", **props: Any) -> UIElement:
        merged = {"text": text, **props}
        return UIElement(kind="QLabel", props=merged)

    def menu_bar(self, **props: Any) -> UIElement:
        return UIElement(kind="QMenuBar", props=dict(props))

    def tool_bar(self, *, title: str = "", **props: Any) -> UIElement:
        merged = {"title": title, **props}
        return UIElement(kind="QToolBar", props=merged)

    def separator(self, *, horizontal: bool = True, **props: Any) -> UIElement:
        shape = "HLine" if horizontal else "VLine"
        merged: dict[str, Any] = {"frameShape": shape, "frameShadow": "Sunken", **props}
        return UIElement(kind="QFrame", props=merged)

    def scroll_panel(self, **props: Any) -> UIElement:
        merged: dict[str, Any] = {"widgetResizable": True, **props}
        return UIElement(kind="QScrollArea", props=merged)

    def spacer(self, *, width: int = 0, height: int = 0, **props: Any) -> UIElement:
        merged: dict[str, Any] = dict(props)
        if width > 0:
            merged.setdefault("minimumWidth", width)
            merged.setdefault("maximumWidth", width)
        if height > 0:
            merged.setdefault("minimumHeight", height)
            merged.setdefault("maximumHeight", height)
        return UIElement(kind="QWidget", props=merged)


def _register_structural_component_refs(cls: type[QtUnifiedNativeLibrary]) -> None:
    """Attach generated ``PySide6UiLibrary`` ``with CQ*`` helpers to the unified class."""

    native = PySide6UiLibrary
    cls.UI_INTERFACE = native.UI_INTERFACE.bind_owner(cls)
    cls.mounts = native.mounts
    for public_name in native.UI_INTERFACE.entries:
        setattr(cls, public_name, getattr(native, public_name))


_register_structural_component_refs(QtUnifiedNativeLibrary)

QtUx = QtUnifiedNativeLibrary

_qt = QtUnifiedNativeLibrary()

_EMITTER_ENTRIES: frozendict[str, UiInterfaceEntry] = frozendict(
    {
        "push_button": UiInterfaceEntry(public_name="push_button", kind="QPushButton"),
        "text_field": UiInterfaceEntry(public_name="text_field", kind="QLineEdit"),
        "static_text": UiInterfaceEntry(public_name="static_text", kind="QLabel"),
    }
)


class QtUnifiedEmitters:
    """Slotted unified controls; factories are :class:`QtUnifiedNativeLibrary` methods."""

    UI_INTERFACE: UiInterface = UiInterface(
        name="QtUnifiedEmitters",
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
        call_native(_qt.push_button)(text=text, objectName=objectName, on_clicked=on_clicked)

    @classmethod
    @pyrolyze
    def text_field(
        cls,
        *,
        text: str = "",
        objectName: str | MissingType = MISSING,
        on_textChanged: Any = MISSING,
    ) -> None:
        call_native(_qt.text_field)(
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
        call_native(_qt.static_text)(
            text=text,
            objectName=objectName,
            styleSheet=styleSheet,
        )


QtUnifiedEmitters.UI_INTERFACE = QtUnifiedEmitters.UI_INTERFACE.bind_owner(QtUnifiedEmitters)

UniQt = QtUnifiedEmitters

__all__ = [
    "QtUnifiedEmitters",
    "QtUnifiedNativeLibrary",
    "QtUx",
    "UniQt",
]
