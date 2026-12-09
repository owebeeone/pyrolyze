"""State for the Quick Start counter: one grip, the tap that holds it, one intent."""

from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip

# A grip names a value. Define each grip once, at import time.
COUNT: Grip[int] = define_grip("QuickStart.Count", 0)


class CounterModel:
    """Owns the GRIP graph. The view reads from it; events call its methods."""

    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        # A tap provides a grip's value. An atom tap holds a value you can set.
        self._count = create_atom_value_tap(COUNT, initial=0)
        self.grok.main_home_context.register_tap(self._count)

    @property
    def context(self):
        """The context views read from."""
        return self.grok.main_presentation_context

    def increment(self) -> None:
        self._count.update(lambda n: n + 1)

    def close(self) -> None:
        self.grok.close()
