#@pyrolyze
"""The Quick Start counter view: it reads COUNT and renders it."""

from grip_pyrolyze import use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt

from counter_model import COUNT, CounterModel


@pyrolyze
def counter(model: CounterModel) -> None:
    count = use_grip(COUNT, model.context)  # re-renders when COUNT changes
    with Qt.CQMainWindow(windowTitle="PyRolyze counter"):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQLabel(f"Clicked {count} times", objectName="count")
                Qt.CQPushButton("Click me", objectName="increment", on_clicked=model.increment)
