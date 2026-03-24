"""Minimal PySide6 example using ``QtUx`` (structural) + ``UniQt`` (slotted controls).

``UniQt.push_button`` / ``UniQt.static_text`` wrap the unified native library and
emit via ``call_native`` only inside compiled library code — no author
``call_native(UIElement)``.

**Run this through the compiler** (do not execute this file directly — the
``@pyrolyze`` stub will fail). From the ``pyrolyze`` repo root::

    uv run python examples/run_unified_hello_pyside6.py
"""

from __future__ import annotations

from PySide6.QtWidgets import QBoxLayout

from pyrolyze.api import pyrolyze
from pyrolyze.unified.qt import QtUx, UniQt


@pyrolyze
def unified_hello_pyside6() -> None:
    with QtUx.CQMainWindow(
        windowTitle="PyRolyze — unified hello",
        minimumWidth=360,
        minimumHeight=200,
    ):
        with QtUx.CQWidget(objectName="central_widget"):
            with QtUx.CQBoxLayout(QBoxLayout.Direction.TopToBottom):
                UniQt.static_text(
                    text="Button below is emitted via UniQt → UnifiedNativeLibrary → QPushButton",
                    objectName="unified:hint",
                )
                UniQt.push_button(
                    text="Hello (unified)",
                    objectName="unified:hello:button",
                )


if __name__ == "__main__":
    raise SystemExit(
        "Run examples/run_unified_hello_pyside6.py instead "
        "(this module must be compiler-transformed)."
    )
