"""Hold incoming state changes while a related group is being rendered."""

from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field


@dataclass(slots=True)
class _RenderStateHold:
    owner: object
    pending: list[Callable[[], None]] = field(default_factory=list)
    active: bool = True
    inputs: dict[int, tuple[object, object, Exception | None]] = field(default_factory=dict)


_pending: ContextVar[tuple[_RenderStateHold, ...]] = ContextVar(
    "pending_render_state_changes", default=(),
)


def defer_state_change(owner: Callable[[], object], apply: Callable[[], None]) -> bool:
    active = _pending.get()
    if active:
        target = owner()
        for hold in reversed(active):
            if hold.active and hold.owner is target:
                hold.pending.append(apply)
                return True
    return False


def read_render_input(owner: object, key: object, read: Callable[[], object]) -> object:
    for hold in reversed(_pending.get()):
        if hold.active and hold.owner is owner and id(key) in hold.inputs:
            _, value, error = hold.inputs[id(key)]
            if error is not None:
                raise error
            return value
    return read()


@contextmanager
def hold_render_state(
    owner: object, inputs: Iterable[tuple[object, Callable[[], object]]] = (),
) -> Iterator[None]:
    hold = _RenderStateHold(owner)
    token = _pending.set((*_pending.get(), hold))
    errors: list[Exception] = []
    try:
        for key, read in inputs:
            if id(key) not in hold.inputs:
                try:
                    hold.inputs[id(key)] = (key, read(), None)
                except Exception as error:
                    hold.inputs[id(key)] = (key, None, error)
        yield
    except Exception as error:
        errors.append(error)
    finally:
        hold.active = False
        _pending.reset(token)
    for apply in hold.pending:
        try:
            apply()
        except Exception as error:
            errors.append(error)
    if len(errors) == 1:
        raise errors[0]
    if errors:
        raise ExceptionGroup("render and queued state changes failed", errors)
