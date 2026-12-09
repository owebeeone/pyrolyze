"""Test the tutorial's model without a UI: call intents, read grips."""

import time

from board_model import COUNTERS, TOTAL, BoardModel


# --8<-- [start:test]
def test_counters_and_total() -> None:
    model = BoardModel()
    try:
        model.add_counter()
        model.add_counter()
        model.change(2, 5)

        counters = model.grok.query(COUNTERS, model.context).get()
        assert [(c.name, c.value) for c in counters] == [("Counter 1", 0), ("Counter 2", 5)]

        # TOTAL is derived on GRIP's worker thread: wait for it with a deadline.
        total = model.grok.query(TOTAL, model.context)
        deadline = time.monotonic() + 5
        while total.get() != 5 and time.monotonic() < deadline:
            time.sleep(0.01)
        assert total.get() == 5
    finally:
        model.close()
# --8<-- [end:test]
