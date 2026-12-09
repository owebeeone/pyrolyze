#@pyrolyze
"""Views for the tutorial's counter board. They read grips and call model methods."""

from functools import partial

from grip_pyrolyze import use_grip
from pyrolyze.api import keyed, pyrolyze, use_state
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt

from board_model import COUNTERS, TOTAL, BoardModel, Counter


# --8<-- [start:row]
@pyrolyze
def counter_row(model: BoardModel, counter: Counter, compact: bool) -> None:
    with Qt.CQWidget():
        with Qt.CQHBoxLayout():
            Qt.CQLabel(f"{counter.name}: {counter.value}", objectName=f"value:{counter.id}")
            if not compact:
                Qt.CQPushButton("+", objectName=f"inc:{counter.id}",
                                on_clicked=partial(model.change, counter.id, 1))
                Qt.CQPushButton("-", objectName=f"dec:{counter.id}",
                                on_clicked=partial(model.change, counter.id, -1))
                Qt.CQPushButton("Remove", objectName=f"remove:{counter.id}",
                                on_clicked=partial(model.remove, counter.id))
# --8<-- [end:row]


# --8<-- [start:board]
@pyrolyze
def board(model: BoardModel) -> None:
    counters = use_grip(COUNTERS, model.context)
    total = use_grip(TOTAL, model.context)
    # Whether the rows show their buttons is a detail of this view, not
    # application state, so it is local state rather than a grip.
    compact, set_compact = use_state(False)

    with Qt.CQMainWindow(windowTitle="Counter board"):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                # TOTAL arrives shortly after COUNTERS changes; show "-" until then.
                Qt.CQLabel(f"Total: {'-' if total is None else total}", objectName="total")
                for counter in keyed(counters, key=lambda c: c.id):
                    counter_row(model, counter, compact)
                with Qt.CQWidget():
                    with Qt.CQHBoxLayout():
                        Qt.CQPushButton("Add counter", objectName="add", on_clicked=model.add_counter)
                        Qt.CQPushButton("Show buttons" if compact else "Compact view",
                                        objectName="compact",
                                        on_clicked=lambda: set_compact(lambda c: not c))
# --8<-- [end:board]
