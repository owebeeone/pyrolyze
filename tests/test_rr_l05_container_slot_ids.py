"""RT-11: a `@pyrolyze` container helper that owns slots can be used at several
call sites of one component, and inside a keyed loop, without slot-id clashes."""

from __future__ import annotations

from typing import Any

from pyrolyze.compiler import load_transformed_namespace
from pyrolyze.runtime import RenderContext, dirtyof


SOURCE = """
from pyrolyze.api import UIElement, call_native, keyed, pyrolyze, use_state

setters = {}

@pyrolyze
def card(title):
    opened, set_opened = use_state(0)
    setters[title] = set_opened
    call_native(UIElement)(kind="card", props={"title": title, "opened": opened})

@pyrolyze
def label(text):
    call_native(UIElement)(kind="text", props={"text": text})

@pyrolyze
def panel():
    keys, set_keys = use_state(("x", "y"))
    setters["panel"] = set_keys
    with card("a"):
        label(0)
    with card("b"):
        label(1)
    for key in keyed(keys, key=lambda item: item):
        with card("loop-" + key):
            label(key)
        with card("loop2-" + key):
            label(key + "!")
"""


def _project(nodes: tuple[Any, ...]) -> list[Any]:
    return [
        (node.props["title"], node.props["opened"], [child.props["text"] for child in node.children])
        for node in nodes
    ]


def _render() -> tuple[RenderContext, dict[str, Any]]:
    namespace = load_transformed_namespace(SOURCE, module_name="rr_l05_container_slot_ids")
    ctx = RenderContext()
    ctx.mount(lambda: namespace["panel"]._pyrolyze_meta._func(ctx, dirtyof()))
    return ctx, namespace


def test_container_helper_with_state_renders_at_every_call_site() -> None:
    ctx, _ = _render()

    assert _project(ctx.committed_ui()) == [
        ("a", 0, [0]),
        ("b", 0, [1]),
        ("loop-x", 0, ["x"]),
        ("loop2-x", 0, ["x!"]),
        ("loop-y", 0, ["y"]),
        ("loop2-y", 0, ["y!"]),
    ]


def test_container_helper_state_is_independent_per_call_site_across_rerenders() -> None:
    ctx, namespace = _render()
    setters = namespace["setters"]
    first_setters = dict(setters)

    setters["b"](5)
    ctx.run_pending_invalidations()
    assert _project(ctx.committed_ui()) == [
        ("a", 0, [0]),
        ("b", 5, [1]),
        ("loop-x", 0, ["x"]),
        ("loop2-x", 0, ["x!"]),
        ("loop-y", 0, ["y"]),
        ("loop2-y", 0, ["y!"]),
    ]

    setters["loop-y"](7)
    setters["a"](2)
    ctx.run_pending_invalidations()
    assert _project(ctx.committed_ui()) == [
        ("a", 2, [0]),
        ("b", 5, [1]),
        ("loop-x", 0, ["x"]),
        ("loop2-x", 0, ["x!"]),
        ("loop-y", 7, ["y"]),
        ("loop2-y", 0, ["y!"]),
    ]
    # Setters are stable per call site: rerenders keep each slot's identity.
    for title, setter in first_setters.items():
        if title == "panel":
            continue
        assert setters[title] is setter, title


def test_container_helper_state_follows_loop_keys_on_reorder() -> None:
    ctx, namespace = _render()
    namespace["setters"]["loop2-x"](3)
    ctx.run_pending_invalidations()

    namespace["setters"]["panel"](("y", "x"))
    namespace["setters"]["a"](1)
    ctx.run_pending_invalidations()
    assert _project(ctx.committed_ui()) == [
        ("a", 1, [0]),
        ("b", 0, [1]),
        ("loop-y", 0, ["y"]),
        ("loop2-y", 0, ["y!"]),
        ("loop-x", 0, ["x"]),
        ("loop2-x", 3, ["x!"]),
    ]
