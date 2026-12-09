"""State for the tutorial's counter board. All application state lives in GRIP."""

from dataclasses import dataclass, replace

from grip_core import Grip, Grok, create_atom_value_tap, create_function_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip


# --8<-- [start:grips]
@dataclass(frozen=True)
class Counter:
    id: int
    name: str
    value: int = 0


# The list of counters, and their total. Grips name values; taps provide them.
COUNTERS: Grip[tuple[Counter, ...]] = define_grip("Tutorial.Counters", ())
TOTAL: Grip[int] = define_grip("Tutorial.Total", value_type=int)
# --8<-- [end:grips]


class BoardModel:
    """Owns the GRIP graph and every change to it. Views call its methods."""

    # --8<-- [start:taps]
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        home = self.grok.main_home_context
        self._counters = create_atom_value_tap(COUNTERS, initial=())
        home.register_tap(self._counters)
        # TOTAL is derived: GRIP recomputes it whenever COUNTERS changes.
        home.register_tap(
            create_function_tap(
                provides=[TOTAL],
                home_param_grips=[COUNTERS],
                compute=lambda args: {
                    TOTAL: sum(counter.value for counter in args.get_home_param(COUNTERS) or ()),
                },
            )
        )
        self._next_id = 1
    # --8<-- [end:taps]

    @property
    def context(self):
        return self.grok.main_presentation_context

    # --8<-- [start:intents]
    def add_counter(self) -> None:
        counter = Counter(id=self._next_id, name=f"Counter {self._next_id}")
        self._next_id += 1
        self._counters.update(lambda counters: (*counters, counter))

    def change(self, counter_id: int, delta: int) -> None:
        self._counters.update(
            lambda counters: tuple(
                replace(c, value=c.value + delta) if c.id == counter_id else c for c in counters
            )
        )

    def remove(self, counter_id: int) -> None:
        self._counters.update(lambda counters: tuple(c for c in counters if c.id != counter_id))
    # --8<-- [end:intents]

    def close(self) -> None:
        self.grok.close()
