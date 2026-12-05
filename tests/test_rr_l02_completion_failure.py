"""RT-4: a failed effect/subscription action must not disable the root.

Policy (owner decision D1): after a render whose publication outcome is known
(published or cleanly rolled back), an error from an effect setup or cleanup,
a store subscribe/unsubscribe, or a post-commit callback is raised once and the
root stays usable. Only a render whose publication is uncertain quarantines the
root, and the quarantine rejection chains the original failure.
"""

from __future__ import annotations

from typing import Any, Callable

import pytest

from pyrolyze.compiler import load_transformed_namespace
from pyrolyze.runtime import ExternalStoreRef, RenderContext, dirtyof
from pyrolyze.runtime.context_state_lcm.context_base import PASS_TX_KEY


def _texts(ctx: RenderContext) -> list[Any]:
    return [element.props["value"] for element in ctx.committed_ui()]


def _mount(source: str, module: str, globals_dict: dict[str, Any]) -> RenderContext:
    namespace = load_transformed_namespace(
        source, module_name=module, globals_dict=globals_dict
    )
    render = namespace["panel"]._pyrolyze_meta._func
    ctx = RenderContext()
    ctx.mount(lambda: render(ctx, dirtyof()))
    return ctx


def _flush(ctx: RenderContext, box: dict[str, Any], value: int) -> BaseException | None:
    box["set"](value)
    try:
        ctx.run_pending_invalidations()
    except BaseException as error:  # noqa: BLE001 - the test inspects it
        return error
    return None


def test_raising_effect_setup_is_reported_once_and_root_stays_usable() -> None:
    box: dict[str, Any] = {}
    events: list[str] = []
    cause = ValueError("transient failure in effect setup")

    def effect_for(count: int) -> Callable[[], Callable[[], None] | None]:
        def effect() -> Callable[[], None] | None:
            events.append(f"setup {count}")
            if count == 1:
                raise cause
            return lambda: events.append(f"cleanup {count}")

        return effect

    ctx = _mount(
        """
from pyrolyze.api import UIElement, call_native, pyrolyze, use_effect, use_state

@pyrolyze
def panel():
    count, set_count = use_state(0)
    BOX["set"] = set_count
    use_effect(EFFECT_FOR(count), deps=[count])
    call_native(UIElement)(kind="text", props={"value": count})
""",
        "tests.rr_l02.effect_setup",
        {"BOX": box, "EFFECT_FOR": effect_for},
    )
    assert _texts(ctx) == [0]

    assert _flush(ctx, box, 1) is cause
    # Field publication is kept; the failed setup is not undone.
    assert _texts(ctx) == [1]

    assert _flush(ctx, box, 2) is None
    assert _texts(ctx) == [2]
    assert _flush(ctx, box, 3) is None
    assert _texts(ctx) == [3]
    assert events == [
        "setup 0",
        "cleanup 0",
        "setup 1",
        "setup 2",
        "cleanup 2",
        "setup 3",
    ]


def test_raising_effect_cleanup_is_reported_once_and_root_stays_usable() -> None:
    box: dict[str, Any] = {}
    events: list[str] = []
    cause = RuntimeError("cleanup failed")

    def effect_for(count: int) -> Callable[[], Callable[[], None]]:
        def effect() -> Callable[[], None]:
            events.append(f"setup {count}")

            def cleanup() -> None:
                events.append(f"cleanup {count}")
                if count == 0:
                    raise cause

            return cleanup

        return effect

    ctx = _mount(
        """
from pyrolyze.api import UIElement, call_native, pyrolyze, use_effect, use_state

@pyrolyze
def panel():
    count, set_count = use_state(0)
    BOX["set"] = set_count
    use_effect(EFFECT_FOR(count), deps=[count])
    call_native(UIElement)(kind="text", props={"value": count})
""",
        "tests.rr_l02.effect_cleanup",
        {"BOX": box, "EFFECT_FOR": effect_for},
    )
    assert _flush(ctx, box, 1) is cause
    assert _texts(ctx) == [1]
    # The replacement whose own prior cleanup failed is skipped (legacy order).
    assert events == ["setup 0", "cleanup 0"]

    assert _flush(ctx, box, 2) is None
    assert _texts(ctx) == [2]
    assert _flush(ctx, box, 3) is None
    assert _texts(ctx) == [3]
    assert events == ["setup 0", "cleanup 0", "setup 2", "cleanup 2", "setup 3"]


def test_store_subscribe_without_cleanup_rolls_back_and_root_stays_usable() -> None:
    box: dict[str, Any] = {}
    events: list[str] = []

    def store(name: str, *, valid: bool) -> ExternalStoreRef[str]:
        def subscribe(callback: Callable[[], None]) -> Any:
            events.append(f"subscribe {name}")
            if not valid:
                return None
            return lambda: events.append(f"unsubscribe {name}")

        return ExternalStoreRef(name, subscribe, lambda: name)

    stores = {
        0: store("first", valid=True),
        1: store("broken", valid=False),
        2: store("second", valid=True),
    }

    ctx = _mount(
        """
from pyrolyze.api import UIElement, call_native, pyrolyze, use_grip, use_state

@pyrolyze
def panel():
    count, set_count = use_state(0)
    BOX["set"] = set_count
    value = use_grip(STORES[count])
    call_native(UIElement)(kind="text", props={"value": value})
""",
        "tests.rr_l02.store_subscribe",
        {"BOX": box, "STORES": stores},
    )
    assert _texts(ctx) == ["first"]

    error = _flush(ctx, box, 1)
    assert error is not None
    causes = [error, error.__cause__, error.__context__]
    if isinstance(error, BaseExceptionGroup):
        causes.extend(error.exceptions)
    assert any(
        isinstance(item, TypeError) and "cleanup callable" in str(item)
        for item in causes
    ), repr(error)
    # The attempt rolled back cleanly: the previous selection stays published.
    assert _texts(ctx) == ["first"]

    assert _flush(ctx, box, 2) is None
    assert _texts(ctx) == ["second"]
    assert events == [
        "subscribe first",
        "subscribe broken",
        "subscribe second",
        "unsubscribe first",
    ]


def test_uncertain_publication_still_quarantines_with_chained_cause() -> None:
    ctx = RenderContext()
    manager = ctx._transaction_manager
    with pytest.raises(RuntimeError, match="missing or replaced") as first:
        with ctx.pass_scope():
            manager.rollback(PASS_TX_KEY)
            manager.begin(PASS_TX_KEY)
    assert ctx._field_only_completion.last.published is None
    with pytest.raises(RuntimeError, match="not ready for reuse") as rejected:
        with ctx.pass_scope():
            pytest.fail("quarantined root entered")
    assert rejected.value.__cause__ is not None
    assert rejected.value.__cause__ is first.value
    manager.rollback(PASS_TX_KEY)
