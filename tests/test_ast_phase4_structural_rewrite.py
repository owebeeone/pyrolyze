from __future__ import annotations

import inspect

import pytest

from pyrolyze.compiler import (
    PyRolyzeCompileError,
    emit_transformed_source,
    load_transformed_namespace,
)
from pyrolyze.runtime import RenderContext, dirtyof


def test_keyed_callbacks_keep_iteration_values_and_event_signatures() -> None:
    source = """
from pyrolyze.api import keyed, pyrolyze

rows = []
def Row(action, *, custom):
    rows.append((action, custom))

@pyrolyze
def panel(items):
    suffix = "before"
    for index, item in keyed(enumerate(items), key=lambda pair: pair[0]):
        action = lambda event, /, *, scale=2: (index, item, event * scale, suffix)
        Row(action, custom={
            "click": lambda: item,
            "explicit": lambda item=item: item,
            "defaults": lambda i=locals()["index"], *, name=item: (i, name, item),
        })
    suffix = "after"
"""
    ns = load_transformed_namespace(source, module_name="example.keyed_callbacks")
    ctx = RenderContext()
    render = ns["panel"]._pyrolyze_meta._func
    render(ctx, dirtyof(items=True), ("A", "B", "C"))
    render(ctx, dirtyof(items=True), ("X", "Y", "Z"))
    for i, (action, custom) in enumerate(ns["rows"]):
        expected = "ABCXYZ"[i]
        assert str(inspect.signature(action)) == "(event, /, *, scale=2)"
        assert str(inspect.signature(custom["click"])) == "()"
        assert custom["click"]() == expected
        assert custom["explicit"]() == expected
        assert custom["explicit"]("override") == "override"
        assert custom["defaults"]() == (i % 3, expected, expected)
        assert custom["defaults"](7, name="override") == (7, "override", expected)
        assert action(3, scale=4) == (i % 3, expected, 12, "after")
        with pytest.raises(TypeError):
            action(3, 4)
    assert len(ns["rows"]) == 6


def test_nested_keyed_callbacks_respect_lexical_scopes() -> None:
    source = """
from pyrolyze.api import keyed, pyrolyze

rows = []
@pyrolyze
def panel():
    for group in keyed(("A", "B"), key=lambda x: x):
        for item in keyed((1, 2), key=lambda x: x):
            rows.append(lambda: lambda: (group, item))
            rows.append(lambda item: (group, item, [group for group in range(item)]))
            rows.append([lambda: (group, item) for item in (99,)][0])
        for group in keyed(("x", "y"), key=lambda x: x):
            rows.append(lambda: group)
"""
    ns = load_transformed_namespace(source, module_name="example.nested_callbacks")
    ns["panel"]._pyrolyze_meta._func(RenderContext(), dirtyof())
    callbacks = iter(ns["rows"])
    for group in ("A", "B"):
        for item in (1, 2):
            assert next(callbacks)()() == (group, item)
            assert next(callbacks)(2) == (group, 2, [0, 1])
            assert next(callbacks)() == (group, 99)
        assert [next(callbacks)(), next(callbacks)()] == ["x", "y"]


def test_keyed_event_dispatch_follows_row_across_reorder() -> None:
    source = """
from pyrolyze.api import PyrolyzeHandler, UIElement, call_native, keyed, pyrolyze

log = []
@pyrolyze
def Row(*, on_change: PyrolyzeHandler[[int], None]):
    call_native(UIElement)(kind="row", props={"change": on_change})

@pyrolyze
def panel(items):
    for key, item in keyed(items, key=lambda pair: pair[0]):
        Row(on_change=lambda event: log.append((key, item, event)))
"""
    ns = load_transformed_namespace(source, module_name="example.keyed_dispatch")
    ctx = RenderContext()
    render = ns["panel"]._pyrolyze_meta._func
    render(ctx, dirtyof(items=True), ((1, "A"), (2, "B")))
    first, second = (row.props["change"] for row in ctx.committed_ui())
    first(10)
    second(20)
    render(ctx, dirtyof(items=True), ((2, "B"), (1, "C")))
    assert [row.props["change"] for row in ctx.committed_ui()] == [second, first]
    first(30)
    assert ns["log"] == [(1, "A", 10), (2, "B", 20), (1, "C", 30)]


@pytest.mark.parametrize("parameter", [True, False])
def test_keyed_callback_nested_function_scope(parameter: bool) -> None:
    source = f"""
from pyrolyze.api import keyed, pyrolyze
rows = []
@pyrolyze
def panel():
    for index, item in keyed(enumerate(("A", "B")), key=lambda pair: pair[0]):
        def local({"item," if parameter else ""} original=lambda: item):
            f = lambda: (item, index, original())
            item = "after"
            return f
        rows.append(local({'"before"' if parameter else ''}))
"""
    ns = load_transformed_namespace(source, module_name="example.nested_scope")
    ns["panel"]._pyrolyze_meta._func(RenderContext(), dirtyof())
    assert [f() for f in ns["rows"]] == [("after", 0, "A"), ("after", 1, "B")]


def test_keyed_callback_pattern_scope() -> None:
    source = """
from pyrolyze.api import keyed, pyrolyze
rows = []
@pyrolyze
def panel():
    for item, tail, rest in keyed([("A", 1, 2)], key=lambda row: row[0]):
        def local():
            f = lambda: (item, tail, rest)
            match {"key": ["changed", 3], "other": 4}:
                case {"key": [item, *tail], **rest}:
                    pass
            return f
        rows.append(local())
"""
    ns = load_transformed_namespace(source, module_name="example.pattern_scope")
    ns["panel"]._pyrolyze_meta._func(RenderContext(), dirtyof())
    assert ns["rows"][0]() == ("changed", [3], {"other": 4})


def test_phase4_lowers_container_and_branching_regions() -> None:
    source = """
from pyrolyze.api import UIElement, call_native, pyrolyze

log = []

@pyrolyze
def section(title, *, accent):
    log.append(("section", title, accent))
    call_native(UIElement)(kind="section", props={"title": title, "accent": accent})

def badge(text, *, tone):
    log.append(("badge", text, tone))

@pyrolyze
def stats_panel(show_extra, count):
    with section("Stats", accent="green"):
        badge(f"Count: {count}", tone="info")
        if show_extra:
            badge("Visible", tone="success")
        else:
            badge("Hidden", tone="muted")
"""

    transformed = emit_transformed_source(
        source,
        module_name="example.phase4.stats_panel",
        filename="/virtual/example/phase4/stats_panel.py",
    )

    assert "__pyr_slot_1 = __pyr_SlotId(__pyr_module_id, 1, line_no=16, is_top_level=True)" in transformed
    assert "if (__pyr_ctx_slot_1_h := __pyr_ctx.container_call(" in transformed
    assert "with __pyr_ctx_slot_1_h as __pyr_ctx_slot_1:" in transformed
    assert "dirty_state=__pyr_dirtyof(title=False, accent=False)" in transformed
    assert "if show_extra:" in transformed
    assert "badge(f'Count: {count}', tone='info')" in transformed
    assert ".native_call(" not in transformed
    assert "__pyr_slot_2 =" not in transformed

    namespace = load_transformed_namespace(
        source,
        module_name="example.phase4.stats_panel",
        filename="/virtual/example/phase4/stats_panel.py",
    )
    panel = namespace["stats_panel"]
    ctx = RenderContext()

    panel._pyrolyze_meta._func(ctx, dirtyof(show_extra=True, count=True), False, 1)
    assert namespace["log"] == [
        ("section", "Stats", "green"),
        ("badge", "Count: 1", "info"),
        ("badge", "Hidden", "muted"),
    ]

    panel._pyrolyze_meta._func(ctx, dirtyof(show_extra=False, count=False), False, 1)
    assert namespace["log"] == [
        ("section", "Stats", "green"),
        ("badge", "Count: 1", "info"),
        ("badge", "Hidden", "muted"),
    ]

    panel._pyrolyze_meta._func(ctx, dirtyof(show_extra=True, count=False), True, 1)
    assert namespace["log"] == [
        ("section", "Stats", "green"),
        ("badge", "Count: 1", "info"),
        ("badge", "Hidden", "muted"),
        ("section", "Stats", "green"),
        ("badge", "Count: 1", "info"),
        ("badge", "Visible", "success"),
    ]


def test_phase4_lowers_keyed_loops_and_reuses_item_contexts_on_reorder() -> None:
    source = """
from pyrolyze.api import keyed, pyrolyze, pyrolyze_slotted

log = []

def identity_key(value):
    return value

@pyrolyze_slotted
def use_value(item):
    log.append(("use_value", item))
    return item.upper()

def badge(text, *, tone):
    log.append(("badge", text, tone))

@pyrolyze
def values_panel(items):
    for item in keyed(items, key=identity_key):
        value = use_value(item)
        badge(value, tone="neutral")
"""

    transformed = emit_transformed_source(
        source,
        module_name="example.phase4.values_panel",
        filename="/virtual/example/phase4/values_panel.py",
    )

    assert "keyed_loop(" in transformed
    assert "with __pyr_ctx_slot_1_k.pass_scope():" in transformed
    assert "current_value()" in transformed
    assert "visit_self_and_dirty()" in transformed
    assert ".slot_expr(" in transformed
    assert ".slot_call(" in transformed

    namespace = load_transformed_namespace(
        source,
        module_name="example.phase4.values_panel",
        filename="/virtual/example/phase4/values_panel.py",
    )
    panel = namespace["values_panel"]
    ctx = RenderContext()

    panel._pyrolyze_meta._func(ctx, dirtyof(items=True), ["a", "b"])
    assert namespace["log"] == [
        ("use_value", "a"),
        ("badge", "A", "neutral"),
        ("use_value", "b"),
        ("badge", "B", "neutral"),
    ]

    namespace["log"].clear()
    panel._pyrolyze_meta._func(ctx, dirtyof(items=True), ["b", "a"])
    assert namespace["log"] == [
        ("badge", "B", "neutral"),
        ("badge", "A", "neutral"),
    ]


def test_phase4_lowers_nested_keyed_loops_and_nested_containers() -> None:
    source = """
from pyrolyze.api import UIElement, call_native, keyed, pyrolyze

log = []

@pyrolyze
def row(title):
    log.append(("row", title))
    call_native(UIElement)(kind="row", props={"title": title})

def button(label, *, value):
    log.append(("button", label, value))

@pyrolyze
def grid_panel(labels, values):
    for label in keyed(labels, key=lambda x: x):
        with row(label):
            for value in keyed(values, key=lambda x: x):
                with row(f"{label}:{value}"):
                    button(f"{label}:{value}", value=value)
"""

    transformed = emit_transformed_source(
        source,
        module_name="example.phase4.grid_panel",
        filename="/virtual/example/phase4/grid_panel.py",
    )

    assert transformed.count("keyed_loop(") == 2
    assert transformed.count("container_call(") == 2
    assert "with __pyr_keyed_loop_scope(__pyr_ctx.keyed_loop(__pyr_slot_1, labels, key_fn=lambda x: x)) as __pyr_ctx_slot_1_k_items:" in transformed
    assert "for __pyr_ctx_slot_1_k in __pyr_ctx_slot_1_k_items:" in transformed
    assert "with __pyr_ctx_slot_1_k.pass_scope():" in transformed
    assert "__pyr_label_dirty, label = __pyr_ctx_slot_1_k.current_value()" in transformed
    assert "if (__pyr_ctx_slot_2_h := __pyr_ctx_slot_1_k.container_call(__pyr_slot_2, row, label, dirty_state=__pyr_dirtyof(title=__pyr_label_dirty))):" in transformed
    assert "with __pyr_ctx_slot_2_h as __pyr_ctx_slot_2:" in transformed
    assert "with __pyr_keyed_loop_scope(__pyr_ctx_slot_2.keyed_loop(__pyr_slot_3, values, key_fn=lambda x: x)) as __pyr_ctx_slot_3_k_items:" in transformed
    assert "with __pyr_ctx_slot_3_k.pass_scope():" in transformed
    assert "__pyr_value_dirty, value = __pyr_ctx_slot_3_k.current_value()" in transformed
    assert "if (__pyr_ctx_slot_4_h := __pyr_ctx_slot_3_k.container_call(__pyr_slot_4, row, f'{label}:{value}', dirty_state=__pyr_dirtyof(title=__pyr_label_dirty or __pyr_value_dirty))):" in transformed
    assert "with __pyr_ctx_slot_4_h as __pyr_ctx_slot_4:" in transformed
    assert "_item.current_value(" not in transformed
    assert "button(f'{label}:{value}', value=value)" in transformed

    namespace = load_transformed_namespace(
        source,
        module_name="example.phase4.grid_panel",
        filename="/virtual/example/phase4/grid_panel.py",
    )
    panel = namespace["grid_panel"]
    ctx = RenderContext()

    panel._pyrolyze_meta._func(ctx, dirtyof(labels=True, values=True), ["a", "b"], [1, 2])
    assert namespace["log"] == [
        ("row", "a"),
        ("row", "a:1"),
        ("button", "a:1", 1),
        ("row", "a:2"),
        ("button", "a:2", 2),
        ("row", "b"),
        ("row", "b:1"),
        ("button", "b:1", 1),
        ("row", "b:2"),
        ("button", "b:2", 2),
    ]


def test_phase4_lowers_destructured_keyed_targets_with_structured_dirty_projection() -> None:
    source = """
from pyrolyze.api import keyed, pyrolyze

log = []

def button(label, *, value):
    log.append((label, value))

@pyrolyze
def list_render(items):
    for (index, (x, y)) in keyed(enumerate(items), key=lambda element: element[0]):
        button(f"{index}:{x}", value=y)
"""

    transformed = emit_transformed_source(
        source,
        module_name="example.phase4.list_render",
        filename="/virtual/example/phase4/list_render.py",
    )

    assert "with __pyr_keyed_loop_scope(__pyr_ctx.keyed_loop(__pyr_slot_1, enumerate(items), key_fn=lambda element: element[0])) as __pyr_ctx_slot_1_k_items:" in transformed
    assert "with __pyr_ctx_slot_1_k.pass_scope():" in transformed
    assert "__pyr_item_dirty, __pyr_item_value = __pyr_ctx_slot_1_k.current_value()" in transformed
    assert "__pyr_index_dirty, (__pyr_x_dirty, __pyr_y_dirty) = __pyr_item_dirty" in transformed
    assert "index, (x, y) = __pyr_item_value" in transformed
    assert "visit_self_and_dirty()" in transformed

    namespace = load_transformed_namespace(
        source,
        module_name="example.phase4.list_render",
        filename="/virtual/example/phase4/list_render.py",
    )
    panel = namespace["list_render"]
    ctx = RenderContext()

    panel._pyrolyze_meta._func(ctx, dirtyof(items=True), [("a", "A"), ("b", "B")])
    assert namespace["log"] == [("0:a", "A"), ("1:b", "B")]


def test_phase4_preserves_plain_python_with_as_context_managers() -> None:
    source = """
from contextlib import contextmanager

from pyrolyze.api import pyrolyze

log = []

@contextmanager
def openfoo(name):
    log.append(("enter", name))
    try:
        yield name.upper()
    finally:
        log.append(("exit", name))

def record(value):
    log.append(("record", value))

@pyrolyze
def panel(name):
    with openfoo(name) as current:
        record(current)
"""

    transformed = emit_transformed_source(
        source,
        module_name="example.phase4.with_as_plain",
        filename="/virtual/example/phase4/with_as_plain.py",
    )

    assert "with openfoo(name) as current:" in transformed
    assert ".container_call(" not in transformed

    namespace = load_transformed_namespace(
        source,
        module_name="example.phase4.with_as_plain",
        filename="/virtual/example/phase4/with_as_plain.py",
    )
    panel = namespace["panel"]
    ctx = RenderContext()
    panel._pyrolyze_meta._func(ctx, dirtyof(name=True), "hello")

    assert namespace["log"] == [
        ("enter", "hello"),
        ("record", "HELLO"),
        ("exit", "hello"),
    ]


def test_phase4_still_rejects_non_keyed_render_loops() -> None:
    source = """
from pyrolyze.api import pyrolyze

def badge(text):
    return text

@pyrolyze
def bad_panel(items):
    for item in items:
        badge(item)
"""

    with pytest.raises(
        PyRolyzeCompileError,
        match="Mutable loop must use keyed\\(items, key=\\.\\.\\.\\)",
    ):
        emit_transformed_source(
            source,
            module_name="example.phase4.bad_panel",
            filename="/virtual/example/phase4/bad_panel.py",
        )


def test_phase4_lowers_app_context_override_with_guarded_scope() -> None:
    source = """
from pyrolyze.api import app_context_override, pyrolyze

THEME_KEY: object = object()
LOCALE_KEY: object = object()

def badge(text: str) -> None:
    print(text)

@pyrolyze
def panel(theme: str, locale: str, show: bool) -> None:
    with app_context_override[THEME_KEY, LOCALE_KEY](theme, locale):
        badge("body")
        if show:
            badge("extra")
"""

    transformed = emit_transformed_source(
        source,
        module_name="example.phase4.app_context_override",
        filename="/virtual/example/phase4/app_context_override.py",
    )

    assert "open_app_context_override(" in transformed
    assert "slot_needs_execution(__pyr_slot_1)" in transformed
    assert "retain_slot(__pyr_slot_1)" in transformed
    assert "with __pyr_ctx.open_app_context_override(__pyr_slot_1, (THEME_KEY, LOCALE_KEY), theme, locale) as __pyr_ctx_slot_1:" in transformed
    assert "if (__pyr_dm.bind.theme or __pyr_dm.bind.locale) or __pyr_dm.bind.show or __pyr_ctx.slot_needs_execution(__pyr_slot_1):" in transformed
    assert "badge('body')" in transformed
    assert "badge('extra')" in transformed


def test_phase4_rejects_app_context_override_with_as_in_render_scope() -> None:
    source = """
from pyrolyze.api import app_context_override, pyrolyze

THEME_KEY: object = object()

@pyrolyze
def panel(theme: str) -> None:
    with app_context_override[THEME_KEY](theme) as current:
        print(current)
"""

    with pytest.raises(PyRolyzeCompileError, match="ordinary Python"):
        emit_transformed_source(
            source,
            module_name="example.phase4.bad_app_context_override_as",
            filename="/virtual/example/phase4/bad_app_context_override_as.py",
        )


def test_phase4_rejects_computed_app_context_override_keys() -> None:
    source = """
from pyrolyze.api import app_context_override, pyrolyze

def build_key() -> object:
    return object()

@pyrolyze
def panel(theme: str) -> None:
    with app_context_override[build_key()](theme):
        print(theme)
"""

    with pytest.raises(PyRolyzeCompileError, match="requires static key references"):
        emit_transformed_source(
            source,
            module_name="example.phase4.bad_app_context_override_keys",
            filename="/virtual/example/phase4/bad_app_context_override_keys.py",
        )


def test_phase4_rejects_app_context_override_arity_mismatch_without_splat() -> None:
    source = """
from pyrolyze.api import app_context_override, pyrolyze

THEME_KEY: object = object()
LOCALE_KEY: object = object()

@pyrolyze
def panel(theme: str) -> None:
    with app_context_override[THEME_KEY, LOCALE_KEY](theme):
        print(theme)
"""

    with pytest.raises(PyRolyzeCompileError, match="same number of values as fixed keys"):
        emit_transformed_source(
            source,
            module_name="example.phase4.bad_app_context_override_arity",
            filename="/virtual/example/phase4/bad_app_context_override_arity.py",
        )


def test_phase4_rejects_with_as_in_render_scope() -> None:
    source = """
from pyrolyze.api import pyrolyze
from pyrolyze.api import call_native, UIElement

@pyrolyze
def row(name):
    call_native(UIElement)(kind="row", props={"name": name})

@pyrolyze
def bad_panel():
    with row("outer") as current:
        print(current)
"""

    with pytest.raises(PyRolyzeCompileError, match="ordinary Python"):
        emit_transformed_source(
            source,
            module_name="example.phase4.bad_with_as",
            filename="/virtual/example/phase4/bad_with_as.py",
        )


def test_phase4_rejects_plain_python_with_without_as_in_render_scope() -> None:
    source = """
from pyrolyze.api import pyrolyze

def openfoo(name):
    return name

@pyrolyze
def bad_panel(name):
    with openfoo(name):
        print(name)
"""

    with pytest.raises(PyRolyzeCompileError, match="reserved for PyRolyze container syntax"):
        emit_transformed_source(
            source,
            module_name="example.phase4.bad_plain_with",
            filename="/virtual/example/phase4/bad_plain_with.py",
        )


def test_phase4_rejects_legacy_contextmanager_container_syntax() -> None:
    source = """
from contextlib import contextmanager

from pyrolyze.api import pyrolyze

@contextmanager
def row(name):
    yield

@pyrolyze
def bad_panel(name):
    with row(name):
        print(name)
"""

    with pytest.raises(PyRolyzeCompileError, match="reserved for PyRolyze container syntax"):
        emit_transformed_source(
            source,
            module_name="example.phase4.legacy_contextmanager",
            filename="/virtual/example/phase4/legacy_contextmanager.py",
        )


def test_phase4_allows_use_state_inside_keyed_loop() -> None:
    source = """
from pyrolyze.api import keyed, pyrolyze, use_state

def button(label, *, on):
    return (label, on)

@pyrolyze
def panel(items):
    for item in keyed(items, key=lambda x: x):
        on, set_on = use_state(False)
        button(item, on=on)
"""

    transformed = emit_transformed_source(
        source,
        module_name="example.phase4.loop_use_state",
        filename="/virtual/example/phase4/loop_use_state.py",
    )

    assert ".slot_expr(" in transformed
    assert "use_state" in transformed
    assert ".slot_call(" in transformed
    assert ".evaluate('on', 'set_on')" in transformed or '.evaluate("on", "set_on")' in transformed
