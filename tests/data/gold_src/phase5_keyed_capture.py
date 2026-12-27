#@pyrolyte
#@pyrolyze
from pyrolyze.api import PyrolyzeHandler, UIElement, call_native, keyed, pyrolyze

log: list[tuple[str, int, int]] = []


@pyrolyze
def row(on_change: PyrolyzeHandler[[int], None]) -> None:
    call_native(UIElement)(kind="row", props={"change": on_change})


@pyrolyze
def panel(groups: list[tuple[str, list[int]]]) -> None:
    for group, items in keyed(groups, key=lambda pair: pair[0]):
        for item in keyed(items, key=lambda value: value):
            row(lambda event, /, *, scale=2: log.append((group, item, event * scale)))
            row(on_change=lambda item: log.append((group, item, 0)))
