"""Release-readiness lane L08 regressions for ``compiler/kernels/v3_14/rewrite.py``.

Every case compiles real component source, renders it several times with a
``RenderContext`` and asserts on the committed UI, so the lowering is checked by
what it does rather than by its text.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import pytest

from pyrolyze.compiler import load_transformed_namespace
from pyrolyze.runtime import RenderContext, dirtyof

_PRELUDE = """\
from contextlib import nullcontext
from typing import Callable
from pyrolyze.api import ComponentRef, PyrolyzeHandler, UIElement, call_native, keyed, pyrolyze, pyrolyze_slotted

@pyrolyze
def label(text):
    call_native(UIElement)(kind="label", props={"text": text})
"""

Pass = tuple[dict[str, bool], tuple[Any, ...]]


def _render_passes(body: str, passes: Sequence[Pass], *, component: str = "comp") -> list[list[str]]:
    namespace = load_transformed_namespace(_PRELUDE + body, module_name="rr_l08_case")
    render = namespace[component]._pyrolyze_meta._func
    ctx = RenderContext()
    seen: list[list[str]] = []
    for dirty, args in passes:
        render(ctx, dirtyof(**dirty), *args)
        seen.append([str(node.props["text"]) for node in ctx.committed_ui()])
    return seen


# CMP-1: dirt follows value binding, whatever the binding form.


def test_cmp1_if_else_branch_assignment_reaches_the_child() -> None:
    body = """
@pyrolyze
def child(first, last, formal):
    if formal:
        text = "Dr. " + last
    else:
        text = first
    label(text)

@pyrolyze
def comp(first, last, formal):
    child(first, last, formal)
"""
    seen = _render_passes(
        body,
        [
            ({"first": True, "last": True, "formal": True}, ("Ada", "Lovelace", False)),
            ({"first": True, "last": False, "formal": False}, ("Grace", "Lovelace", False)),
            ({"first": False, "last": False, "formal": True}, ("Grace", "Lovelace", True)),
        ],
    )
    assert seen == [["Ada"], ["Grace"], ["Dr. Lovelace"]]


def test_cmp1_name_assigned_in_one_branch_only_is_not_clean_afterwards() -> None:
    body = """
@pyrolyze
def comp(a, flag):
    text = "fixed"
    if flag:
        text = a
    label(text)
"""
    seen = _render_passes(
        body,
        [
            ({"a": True, "flag": True}, ("one", True)),
            ({"a": True, "flag": False}, ("two", True)),
            ({"a": False, "flag": True}, ("two", False)),
            ({"a": False, "flag": True}, ("two", True)),
        ],
    )
    assert seen == [["one"], ["two"], ["fixed"], ["two"]]


@pytest.mark.parametrize(
    ("name", "body"),
    [
        (
            "augmented assignment",
            """
@pyrolyze
def comp(a):
    total = 0
    total += a
    label(total)
""",
        ),
        (
            "tuple unpacking",
            """
@pyrolyze
def comp(a):
    pair = (a, a)
    x, y = pair
    label(y)
""",
        ),
        (
            "starred unpacking",
            """
@pyrolyze
def comp(a):
    first, *rest = [0, a]
    label(rest[0])
""",
        ),
        (
            "multi-target assignment",
            """
@pyrolyze
def comp(a):
    x = y = a
    label(y)
""",
        ),
        (
            "walrus in an if test",
            """
@pyrolyze
def comp(a):
    if (w := a + 1):
        label(w)
""",
        ),
        (
            "walrus in an expression statement",
            """
@pyrolyze
def comp(a):
    print((w := a + 1), end="")
    label(w)
""",
        ),
        (
            "with ... as",
            """
@pyrolyze
def comp(a):
    with nullcontext(a) as v:
        label(v)
""",
        ),
        (
            "nested def closure",
            """
@pyrolyze
def comp(a):
    def fmt():
        return f"v={a}"
    label(fmt())
""",
        ),
        (
            "closure over a name rebound after the def",
            """
@pyrolyze
def comp(a, b):
    x = b
    def fmt():
        return x
    x = a
    label(fmt())
""",
        ),
        (
            "subscript store",
            """
@pyrolyze
def comp(a):
    box = list((0,))
    box[0] = a
    label(box[0])
""",
        ),
        (
            "attribute store",
            """
class Box:
    value = 0

@pyrolyze
def comp(a):
    box = Box()
    box.value = a
    label(box.value)
""",
        ),
        (
            "local import shadowed later",
            """
@pyrolyze
def comp(a):
    from math import floor as f
    f = a
    label(f)
""",
        ),
    ],
)
def test_cmp1_binding_forms_track_dirt(name: str, body: str) -> None:
    del name
    if "def comp(a, b)" in body:
        passes: list[Pass] = [({"a": True, "b": True}, (1, 0)), ({"a": True, "b": False}, (2, 0))]
    else:
        passes = [({"a": True}, (1,)), ({"a": True}, (2,))]
    seen = _render_passes(body, passes)
    assert seen[0] != seen[1], seen


def test_cmp1_star_args_child_call_sees_new_values() -> None:
    body = """
@pyrolyze
def two(x, y):
    label(f"{x}-{y}")

@pyrolyze
def comp(a, b):
    rest = tuple([])
    two(*rest, a, b)
"""
    seen = _render_passes(
        body,
        [
            ({"a": True, "b": True}, ("a1", "b1")),
            ({"a": False, "b": True}, ("a1", "b2")),
        ],
    )
    assert seen == [["a1-b1"], ["a1-b2"]]


def test_cmp1_double_star_kwargs_child_call_sees_new_values() -> None:
    body = """
@pyrolyze
def two(x, y):
    label(f"{x}-{y}")

@pyrolyze
def comp(a, b):
    kw = {"y": a}
    two(b, **kw)
"""
    seen = _render_passes(
        body,
        [
            ({"a": True, "b": True}, ("a1", "b1")),
            ({"a": True, "b": False}, ("a2", "b1")),
        ],
    )
    assert seen == [["b1-a1"], ["b1-a2"]]


def test_cmp1_double_star_kwargs_container_sees_new_values() -> None:
    body = """
@pyrolyze
def boxed(title):
    call_native(UIElement)(kind="label", props={"text": title})

@pyrolyze
def comp(a):
    kw = {"title": a}
    with boxed(**kw):
        label("inner")
"""
    seen = _render_passes(body, [({"a": True}, ("t1",)), ({"a": True}, ("t2",))])
    assert seen[0] != seen[1], seen


def test_cmp1_nested_def_event_handler_rebinds_to_the_new_closure() -> None:
    body = """

log = []

@pyrolyze
def button(text, on_press: PyrolyzeHandler[[], None]):
    call_native(UIElement)(kind="label", props={"text": text, "on_press": on_press})

@pyrolyze
def comp(a):
    def on_press():
        log.append(a)
    button("go", on_press)
"""
    namespace = load_transformed_namespace(_PRELUDE + body, module_name="rr_l08_case_handler")
    render = namespace["comp"]._pyrolyze_meta._func
    ctx = RenderContext()
    render(ctx, dirtyof(a=True), "first")
    (node,) = ctx.committed_ui()
    node.props["on_press"]()
    render(ctx, dirtyof(a=True), "second")
    (node,) = ctx.committed_ui()
    node.props["on_press"]()
    assert namespace["log"] == ["first", "second"]


def test_cmp1_unknown_locals_after_keyed_loop_are_dirty() -> None:
    body = """
@pyrolyze
def comp(items, a):
    last = "none"
    for item in keyed(items, key=lambda value: value):
        last = item
        label(item)
    label(f"{last}:{a}")
"""
    seen = _render_passes(
        body,
        [
            ({"items": True, "a": True}, (("x",), "a1")),
            ({"items": True, "a": False}, (("x", "y"), "a1")),
        ],
    )
    assert seen[1][-1] == "y:a1"


_FORWARDING_BODY = """

seen_calls = []

def record(**kwargs):
    seen_calls.append(kwargs)

@pyrolyze
def forward_kw(func: ComponentRef[...], **kwargs):
    func(**kwargs)

@pyrolyze
def forward_pos(func: ComponentRef[...], *args):
    func(*args)

@pyrolyze
def forward_plain(func: Callable[..., None], **kwargs):
    func(**kwargs)

@pyrolyze
def comp(a, b):
    forward_kw(label, text=a)
    forward_pos(label, b)
    forward_plain(record, value=a)
"""


def test_cmp1_forwarded_kwargs_and_args_reach_the_child() -> None:
    namespace = load_transformed_namespace(_PRELUDE + _FORWARDING_BODY, module_name="rr_l08_case_forwarding")
    render = namespace["comp"]._pyrolyze_meta._func
    ctx = RenderContext()
    seen: list[list[str]] = []
    for dirty, args in [
        ({"a": True, "b": True}, ("a1", "b1")),
        ({"a": True, "b": False}, ("a2", "b1")),
        ({"a": False, "b": True}, ("a2", "b2")),
    ]:
        render(ctx, dirtyof(**dirty), *args)
        seen.append([str(node.props["text"]) for node in ctx.committed_ui()])
    assert seen == [["a1", "b1"], ["a2", "b1"], ["a2", "b2"]]
    assert namespace["seen_calls"][:2] == [{"value": "a1"}, {"value": "a2"}]


def test_cmp1_double_star_kwargs_reach_a_component_with_event_handlers() -> None:
    body = """
log = []

@pyrolyze
def button(text, on_press: PyrolyzeHandler[[], None] = None):
    call_native(UIElement)(kind="label", props={"text": text, "on_press": on_press})

@pyrolyze
def comp(a):
    kw = dict(text=a)
    button(on_press=lambda: log.append(a), **kw)
"""
    namespace = load_transformed_namespace(_PRELUDE + body, module_name="rr_l08_case_event_kw")
    render = namespace["comp"]._pyrolyze_meta._func
    ctx = RenderContext()
    texts = []
    for value in ("first", "second"):
        render(ctx, dirtyof(a=True), value)
        (node,) = ctx.committed_ui()
        texts.append(node.props["text"])
        node.props["on_press"]()
    assert texts == ["first", "second"]
    assert namespace["log"] == ["first", "second"]


# CMP-2: a bare ``return`` exits the component like ``return None``.


@pytest.mark.parametrize("spelling", ["return", "return None"])
def test_cmp2_early_return_guard_stops_the_render(spelling: str) -> None:
    body = f"""
@pyrolyze
def comp(user):
    if user is None:
        label("anonymous")
        {spelling}
    label(user.upper())
"""
    seen = _render_passes(body, [({"user": True}, ("bob",)), ({"user": True}, (None,)), ({"user": True}, ("amy",))])
    assert seen == [["BOB"], ["anonymous"], ["AMY"]]


def test_cmp2_trailing_bare_return_is_harmless() -> None:
    body = """
@pyrolyze
def comp(user):
    label(user)
    return
"""
    assert _render_passes(body, [({"user": True}, ("bob",)), ({"user": True}, ("amy",))]) == [["bob"], ["amy"]]


# CMP-9: generated names stay out of the way of class scope and user names.


def test_cmp9_keyed_loop_in_a_method_component_renders() -> None:
    body = """
class View:
    @staticmethod
    @pyrolyze
    def rows(items):
        for item in keyed(items, key=lambda value: value):
            label(item)

    @pyrolyze
    def own_rows(self, items):
        for item in keyed(items, key=lambda value: value):
            label(item)

@pyrolyze
def comp(items):
    pass
"""
    namespace = load_transformed_namespace(_PRELUDE + body, module_name="rr_l08_case_method_loop")
    view_cls = namespace["View"]
    ctx = RenderContext()
    view_cls.rows._pyrolyze_meta._func(ctx, dirtyof(items=True), ("a", "b"))
    assert [node.props["text"] for node in ctx.committed_ui()] == ["a", "b"]
    own_ctx = RenderContext()
    view_cls.own_rows._pyrolyze_meta._func(view_cls(), own_ctx, dirtyof(items=True), ("c",))
    assert [node.props["text"] for node in own_ctx.committed_ui()] == ["c"]


def test_cmp9_slot_expression_does_not_capture_a_user_variable() -> None:
    body = """
@pyrolyze_slotted
def use_thing(value):
    return value * 10

@pyrolyze
def comp(a):
    v1 = 100
    v2 = 100
    v3 = 100
    total = use_thing(a) + v1 + v2 + v3
    label(total)
"""
    seen = _render_passes(body, [({"a": True}, (1,)), ({"a": True}, (2,))])
    assert seen == [["310"], ["320"]]


def test_cmp9_slot_expression_in_a_method_component() -> None:
    body = """
@pyrolyze_slotted
def use_thing(value):
    return value * 10

class View:
    @staticmethod
    @pyrolyze
    def total(a):
        label(use_thing(a) + 1)

@pyrolyze
def comp(a):
    pass
"""
    namespace = load_transformed_namespace(_PRELUDE + body, module_name="rr_l08_case_method_slot_expr")
    ctx = RenderContext()
    render = namespace["View"].total._pyrolyze_meta._func
    render(ctx, dirtyof(a=True), 1)
    render(ctx, dirtyof(a=True), 2)
    assert [node.props["text"] for node in ctx.committed_ui()] == [21]


# CMP-8: positional-only parameters keep their defaults.


def test_cmp8_positional_only_parameters_render() -> None:
    body = """
@pyrolyze
def child(a="A", /, b="B", *args, c, d="D", **kw):
    label(f"{a}{b}{c}{d}{len(args)}{len(kw)}")

@pyrolyze
def comp(x):
    child(c=x)
    child(x, c="c")
    child(x, x, 1, 2, c="c", d=x, e=3)
"""
    seen = _render_passes(body, [({"x": True}, ("1",)), ({"x": True}, ("2",))])
    assert seen == [["AB1D00", "1BcD00", "11c121"], ["AB2D00", "2BcD00", "22c221"]]


def test_cmp8_positional_only_receiver_of_a_method_component() -> None:
    body = """
class View:
    @pyrolyze
    def row(self, text="T", /):
        label(text)

@pyrolyze
def comp(x):
    pass
"""
    namespace = load_transformed_namespace(_PRELUDE + body, module_name="rr_l08_case_posonly_method")
    view_cls = namespace["View"]
    ctx = RenderContext()
    view_cls.row._pyrolyze_meta._func(view_cls(), ctx, dirtyof(text=True), "hi")
    assert [node.props["text"] for node in ctx.committed_ui()] == ["hi"]


# CMP-6: component calls through relative imports, module attributes and
# method receivers.

_WIDGETS_SOURCE = """\
from pyrolyze.api import UIElement, call_native, pyrolyze

@pyrolyze
def badge(text):
    call_native(UIElement)(kind="label", props={"text": "badge:" + text})
"""


@pytest.fixture
def widgets_package(monkeypatch: pytest.MonkeyPatch) -> str:
    import types

    package_name = "rr_l08_pkg"
    package = types.ModuleType(package_name)
    package.__path__ = []
    widgets = types.ModuleType(f"{package_name}.widgets")
    widgets.__dict__.update(
        load_transformed_namespace(_WIDGETS_SOURCE, module_name=f"{package_name}.widgets")
    )
    package.widgets = widgets
    monkeypatch.setitem(__import__("sys").modules, package_name, package)
    monkeypatch.setitem(__import__("sys").modules, f"{package_name}.widgets", widgets)
    return package_name


@pytest.mark.parametrize(
    ("import_line", "call"),
    [
        ("from rr_l08_pkg.widgets import badge", "badge(text)"),
        ("from .widgets import badge", "badge(text)"),
        ("from . import widgets", "widgets.badge(text)"),
        ("from rr_l08_pkg import widgets", "widgets.badge(text)"),
        ("import rr_l08_pkg.widgets as widgets", "widgets.badge(text)"),
        ("import rr_l08_pkg.widgets", "rr_l08_pkg.widgets.badge(text)"),
    ],
)
def test_cmp6_imported_component_spellings_render(widgets_package: str, import_line: str, call: str) -> None:
    source = f"""\
from pyrolyze.api import pyrolyze
{import_line}

@pyrolyze
def comp(text):
    {call}
"""
    namespace = load_transformed_namespace(source, module_name=f"{widgets_package}.main")
    render = namespace["comp"]._pyrolyze_meta._func
    ctx = RenderContext()
    render(ctx, dirtyof(text=True), "one")
    render(ctx, dirtyof(text=True), "two")
    assert [node.props["text"] for node in ctx.committed_ui()] == ["badge:two"]


def test_cmp6_method_components_called_through_self_and_class() -> None:
    body = """
class View:
    @pyrolyze
    def row(self, text):
        label("row:" + text)

    @staticmethod
    @pyrolyze
    def cell(text):
        label("cell:" + text)

    @classmethod
    @pyrolyze
    def head(cls, text):
        label("head:" + text)

    @pyrolyze
    def body(self, text):
        self.row(text)
        View.cell(text)
        self.cell(text)
        self.head(text)

    @classmethod
    @pyrolyze
    def table(cls, text):
        cls.head(text)
        cls.cell(text)

@pyrolyze
def comp(text):
    pass
"""
    namespace = load_transformed_namespace(_PRELUDE + body, module_name="rr_l08_case_methods")
    view_cls = namespace["View"]
    ctx = RenderContext()
    for text in ("a", "b"):
        view_cls.body._pyrolyze_meta._func(view_cls(), ctx, dirtyof(text=True), text)
    assert [node.props["text"] for node in ctx.committed_ui()] == ["row:b", "cell:b", "cell:b", "head:b"]
    table_ctx = RenderContext()
    view_cls.table._pyrolyze_meta._func(view_cls, table_ctx, dirtyof(text=True), "t")
    assert [node.props["text"] for node in table_ctx.committed_ui()] == ["head:t", "cell:t"]
