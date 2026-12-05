"""RT-13: a cleanup that raises during unmount() still leaves the root unmounted."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from pyrolyze.compiler import load_transformed_namespace
from pyrolyze.runtime import RenderContext, dirtyof

_SRC = '''
from pyrolyze.api import pyrolyze, use_effect, use_state

@pyrolyze
def panel():
    n, set_n = use_state(0)
    SETTERS["n"] = set_n
    LOG.append(("render", n))

    def setup():
        def cleanup():
            LOG.append("cleanup")
            raise ValueError("cleanup failed")

        return cleanup

    use_effect(setup, deps=())
'''


def test_failed_cleanup_during_unmount_still_retires_the_root() -> None:
    log: list[Any] = []
    setters: dict[str, Callable[[int], None]] = {}
    posted: list[Callable[[], None]] = []
    namespace = load_transformed_namespace(
        _SRC,
        module_name="tests.rr_l39.unmount_cleanup",
        globals_dict={"LOG": log, "SETTERS": setters},
    )
    panel = namespace["panel"]
    ctx = RenderContext()
    ctx.set_flush_poster(posted.append)
    ctx.mount(lambda: panel._pyrolyze_meta._func(ctx, dirtyof()))
    assert log == [("render", 0)]

    with pytest.raises(ValueError, match="cleanup failed"):
        ctx.unmount()
    assert log == [("render", 0), "cleanup"]

    # The tree was retired, so a stale setter has nothing to re-render.
    setters["n"](1)
    while posted:
        posted.pop(0)()
    ctx.run_pending_invalidations()
    assert log == [("render", 0), "cleanup"]

    # Unmounting again is a no-op and does not report the error a second time.
    ctx.unmount()
    assert log == [("render", 0), "cleanup"]
