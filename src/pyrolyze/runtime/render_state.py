"""Hold incoming state changes while a related group is being rendered."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field


@dataclass(slots=True)
class _RenderStateHold:
    owner: object
    pending: list[Callable[[], None]] = field(default_factory=list)
    active: bool = True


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


@contextmanager
def hold_render_state(owner: object) -> Iterator[None]:
    hold = _RenderStateHold(owner)
    token = _pending.set((*_pending.get(), hold))
    errors: list[Exception] = []
    try:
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
