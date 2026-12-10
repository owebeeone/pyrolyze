"""Paired-mode canonical tests: the same authored source in both runtimes.

Each scenario runs twice, once per runtime mode, each in its own subprocess
(the mode is fixed once per process). Transactional Mode renders through
``RenderContext`` and is observed through ``committed_ui()``. Direct Mode
renders through ``DirectRenderContext`` on the fake ``MountableEngine`` and is
observed through the native widgets. Both print the same observation
records, which must match each other and the expected output.
"""

from __future__ import annotations

import json
import textwrap

import pytest

from tests.test_direct_mode import FAKE_ENGINE_PREAMBLE, _run_py

# Shared driver for both modes. ``SCENARIO_SOURCE`` and ``SCENARIO_DRIVER`` are
# substituted per scenario. The driver uses only ``ns``, ``mount``, ``flush``,
# ``snap`` and ``record``, so it is identical in both modes.
_HARNESS = '''
import json
from pyrolyze.compiler import load_transformed_namespace
from pyrolyze.runtime import RenderContext, dirtyof, is_direct_mode

DIRECT = is_direct_mode()
ns = load_transformed_namespace(SCENARIO_SOURCE, module_name="paired_scenario_mod")
OUT = []
_posted = []
_state = {}


def record(label, value):
    OUT.append([label, value])


def _tree_native(w):
    return [w.text, [_tree_native(c) for c in w.children]]


def _tree_ui(e):
    return [e.props.get("text"), [_tree_ui(c) for c in (e.children or ())]]


def mount(name, *args):
    if DIRECT:
        engine, _ = build_fake_engine()
        ctx = DirectRenderContext(engine=engine)
        ctx.set_flush_poster(_posted.append)
        ctx.mount(ns[name], *args)
    else:
        ctx = RenderContext()
        ctx.set_flush_poster(_posted.append)
        meta = ns[name]._pyrolyze_meta
        ctx.mount(lambda: meta._func(ctx, dirtyof(), *args))
    _state["ctx"] = ctx


def flush():
    ctx = _state["ctx"]
    ctx.run_pending_invalidations()
    for _ in range(50):
        if not _posted:
            break
        _posted.pop(0)()
    assert not _posted, "flushes did not settle"


def snap():
    ctx = _state["ctx"]
    if DIRECT:
        return _tree_native(ctx.root_mounted.mountable)
    (root,) = ctx.committed_ui()
    return _tree_ui(root)


SCENARIO_DRIVER
print("PAIRED-OUTPUT:" + json.dumps(OUT))
'''


def _run_paired(source: str, driver: str) -> list[object]:
    """Run ``driver`` against ``source`` in both modes; return the shared output."""

    script = (
        _HARNESS.replace("SCENARIO_SOURCE", repr(textwrap.dedent(source).lstrip()))
        .replace("SCENARIO_DRIVER", textwrap.dedent(driver))
    )
    outputs: dict[str, list[object]] = {}
    for mode in ("transactional", "direct"):
        preamble = FAKE_ENGINE_PREAMBLE if mode == "direct" else ""
        result = _run_py(
            script,
            preamble=preamble,
            env_overrides={"PYROLYZE_RUNTIME_MODE": mode},
        )
        lines = [line for line in result.stdout.splitlines() if line.startswith("PAIRED-OUTPUT:")]
        assert len(lines) == 1, result.stdout
        outputs[mode] = json.loads(lines[0].removeprefix("PAIRED-OUTPUT:"))
    assert outputs["direct"] == outputs["transactional"], (
        f"modes differ:\n  transactional: {outputs['transactional']}\n  direct: {outputs['direct']}"
    )
    return outputs["direct"]


_BOX_PRELUDE = """
#@pyrolyze
from pyrolyze.api import (
    UIElement,
    app_context_override,
    call_native,
    component,
    keyed,
    pyrolyze,
    pyrolyze_slotted,
    use_app_context,
    use_effect,
    use_grip,
    use_mount,
    use_state,
)
from pyrolyze.runtime import AppContextKey, ExternalStoreRef, SlotRuntimeContext


def box(**props):
    return UIElement(kind="Box", props=props)


@pyrolyze
def CBox(text="", mode="a"):
    call_native(box)(text=text, mode=mode)
"""


def test_paired_set_state_during_render_is_applied() -> None:
    """R6: a state change made while the component renders is rendered."""

    source = _BOX_PRELUDE + """
@pyrolyze
def derived(ctrl):
    n, set_n = use_state(0)
    seen, set_seen = use_state(0)
    ctrl["set_n"] = set_n
    if seen != n:
        set_seen(n)
    CBox(text=f"n={n} seen={seen}")


@pyrolyze
def bump(ctrl):
    x, set_x = use_state(0)
    ctrl["set_x"] = set_x
    if x == 1:
        set_x(2)
    CBox(text=f"x:{x}")
"""
    driver = """
ctrl = {}
mount("derived", ctrl)
ctrl["set_n"](5)
flush()
record("derived", snap())

ctrl = {}
mount("bump", ctrl)
ctrl["set_x"](1)
flush()
record("bump", snap())
"""
    assert _run_paired(source, driver) == [
        ["derived", ["n=5 seen=5", []]],
        ["bump", ["x:2", []]],
    ]


def test_paired_store_change_while_subscribing_is_rendered() -> None:
    """R7: a store that publishes on subscribe renders its live value, on mount and on rebind."""

    source = _BOX_PRELUDE + """
class ActivatingStore:
    # Like a lazily activated source: publishes a value when first subscribed.
    def __init__(self, name):
        self.name = name
        self.value = "inactive"
        self.listeners = []

    def ref(self):
        def subscribe(fn):
            self.listeners.append(fn)
            if self.value == "inactive":
                self.value = "live-" + self.name
                for listener in list(self.listeners):
                    listener()
            return lambda: self.listeners.remove(fn) if fn in self.listeners else None

        return ExternalStoreRef(identity=self, subscribe=subscribe, get=lambda: self.value)


@pyrolyze
def app(stores, ctrl):
    idx, set_idx = use_state(0)
    ctrl["set_idx"] = set_idx
    v = use_grip(stores[idx])
    CBox(text=f"v:{v}")
"""
    driver = """
ctrl = {}
mount("app", (ns["ActivatingStore"]("s1"), ns["ActivatingStore"]("s2")), ctrl)
flush()
record("mount", snap())
ctrl["set_idx"](1)
flush()
record("rebind", snap())
"""
    assert _run_paired(source, driver) == [
        ["mount", ["v:live-s1", []]],
        ["rebind", ["v:live-s2", []]],
    ]


def test_paired_container_remount_preserves_descendant_state() -> None:
    """R12: remounting a native container keeps the state of the components inside it."""

    source = _BOX_PRELUDE + """
@pyrolyze
def Counter(label, ctrl):
    n, set_n = use_state(0)
    ctrl["set_" + label] = set_n
    CBox(text=f"{label}:{n}")


@pyrolyze
def app(ctrl):
    mode, set_mode = use_state("a")
    ctrl["set_mode"] = set_mode
    with CBox(text="root"):
        with CBox(text="panel", mode=mode):
            Counter("c1", ctrl)
            with CBox(text="inner"):
                Counter("c2", ctrl)
"""
    driver = """
ctrl = {}
mount("app", ctrl)
ctrl["set_c1"](5)
ctrl["set_c2"](7)
flush()
record("before", snap())
ctrl["set_mode"]("b")
flush()
record("remounted", snap())
ctrl["set_c1"](6)
flush()
record("after", snap())
"""
    assert _run_paired(source, driver) == [
        ["before", ["root", [["panel", [["c1:5", []], ["inner", [["c2:7", []]]]]]]]],
        ["remounted", ["root", [["panel", [["c1:5", []], ["inner", [["c2:7", []]]]]]]]],
        ["after", ["root", [["panel", [["c1:6", []], ["inner", [["c2:7", []]]]]]]]],
    ]


def test_paired_override_change_reaches_reads_inside_containers() -> None:
    """R13: an override change reaches reads at the top level, inside a container, and in a loop."""

    source = _BOX_PRELUDE + """
THEME = AppContextKey(debug_name="theme", factory=lambda _h: "default")


@pyrolyze
def reader(items):
    with CBox(text="reader"):
        top = use_app_context(THEME)
        CBox(text=f"top:{top}")
        with CBox(text="inner"):
            nested = use_app_context(THEME)
            CBox(text=f"in-container:{nested}")
        for it in keyed(items, lambda x: x):
            looped = use_app_context(THEME)
            CBox(text=f"in-loop-{it}:{looped}")


@pyrolyze
def app(ctrl):
    theme, set_theme = use_state("light")
    ctrl["set_theme"] = set_theme
    with CBox(text="root"):
        with app_context_override[THEME](theme):
            reader(("a",))
"""
    driver = """
def leaves(tree, out):
    text, children = tree
    if not children:
        out.append(text)
    for child in children:
        leaves(child, out)
    return out


ctrl = {}
mount("app", ctrl)
record("mount", leaves(snap(), []))
ctrl["set_theme"]("dark")
flush()
record("dark", leaves(snap(), []))
"""
    assert _run_paired(source, driver) == [
        ["mount", ["top:light", "in-container:light", "in-loop-a:light"]],
        ["dark", ["top:dark", "in-container:dark", "in-loop-a:dark"]],
    ]


def test_paired_stale_custom_hook_setter_is_inert() -> None:
    """R14: a setter from a retired custom-hook slot does not write into its replacement."""

    source = _BOX_PRELUDE + """
@pyrolyze_slotted
def use_counter(*, ctx: SlotRuntimeContext = None):
    n, set_n = use_state(0, __pyrolyze_ctx=ctx)
    return n, set_n


@pyrolyze
def app(ctrl):
    show, set_show = use_state(True)
    ctrl["set_show"] = set_show
    label = "hidden"
    if show:
        n, set_n = use_counter()
        ctrl.setdefault("setters", []).append(set_n)
        label = f"n={n}"
    CBox(text=label)
"""
    driver = """
ctrl = {}
mount("app", ctrl)
stale_setter = ctrl["setters"][0]
stale_setter(3)
flush()
record("live setter", snap())
ctrl["set_show"](False)
flush()
ctrl["set_show"](True)
flush()
record("re-shown", snap())
stale_setter(42)
flush()
record("after stale setter", snap())
ctrl["setters"][-1](5)
flush()
record("current setter", snap())
"""
    assert _run_paired(source, driver) == [
        ["live setter", ["n=3", []]],
        ["re-shown", ["n=0", []]],
        ["after stale setter", ["n=0", []]],
        ["current setter", ["n=5", []]],
    ]


def test_paired_authored_container_must_emit_one_native_root() -> None:
    """R15: an authored container's root may come from one nested component call."""

    source = _BOX_PRELUDE + """
@pyrolyze
def Panel(title=""):
    CBox(text=f"panel:{title}")


@pyrolyze
def app():
    with CBox(text="root"):
        with Panel(title="t"):
            CBox(text="inner")
"""
    driver = """
try:
    mount("app")
except RuntimeError as exc:
    record("error", str(exc))
else:
    record("mounted", snap())
"""
    assert _run_paired(source, driver) == [
        ["mounted", ["root", [["panel:t", [["inner", []]]]]]],
    ]


@pytest.mark.parametrize(
    ("invocation", "children"),
    [
        pytest.param('component(frame, title, suffix="!")', [], id="call"),
        pytest.param(
            'with component(frame, title, suffix="!"):\n        CBox(text="Caller content")',
            [["Caller content", []]],
            id="with",
        ),
    ],
)
def test_paired_explicit_component_cast(invocation: str, children: list[object]) -> None:
    source = _BOX_PRELUDE + f"""
@pyrolyze
def Panel(title, *, suffix):
    CBox(text=title + suffix)


@pyrolyze
def Show(frame, title):
    {invocation}


@pyrolyze
def app(ctrl):
    title, set_title = use_state("Settings")
    visible, set_visible = use_state(True)
    ctrl.update(set_title=set_title, set_visible=set_visible)
    with CBox(text="root"):
        Show(Panel if visible else None, title)
"""
    driver = """
ctrl = {}
mount("app", ctrl)
record("mounted", snap())
ctrl["set_title"]("Preferences")
flush()
record("updated", snap())
ctrl["set_visible"](False)
flush()
record("absent", snap())
ctrl["set_visible"](True)
flush()
record("restored", snap())
"""
    assert _run_paired(source, driver) == [
        ["mounted", ["root", [["Settings!", children]]]],
        ["updated", ["root", [["Preferences!", children]]]],
        ["absent", ["root", []]],
        ["restored", ["root", [["Preferences!", children]]]],
    ]


def test_paired_authored_container_without_exactly_one_root_raises() -> None:
    """R15b: an authored container whose body yields zero or two native roots raises."""

    source = _BOX_PRELUDE + """
@pyrolyze
def Nothing():
    use_state(0)


@pyrolyze
def EmptyPanel():
    Nothing()


@pyrolyze
def TwinPanel():
    CBox(text="one")
    CBox(text="two")


@pyrolyze
def empty_app():
    with CBox(text="root"):
        with EmptyPanel():
            CBox(text="inner")


@pyrolyze
def twin_app():
    with CBox(text="root"):
        with TwinPanel():
            CBox(text="inner")
"""
    driver = """
for name in ("empty_app", "twin_app"):
    try:
        mount(name)
    except RuntimeError as exc:
        record(name, str(exc))
    else:
        record(name, snap())
"""
    assert _run_paired(source, driver) == [
        ["empty_app", "native container helpers must emit exactly one root UIElement"],
        ["twin_app", "native container helpers must emit exactly one root UIElement"],
    ]


_PANEL_SOURCE = _BOX_PRELUDE + """
@pyrolyze
def Panel(title, ctrl):
    n, set_n = use_state(0)
    ctrl["set_panel_n"] = set_n
    ctrl["log"].append(f"panel:{title}:{n}")
    with CBox(text=f"panel:{title}:{n}"):
        CBox(text="header")


@pyrolyze
def Item(label, ctrl):
    v, set_v = use_state(0)
    ctrl["set_item_" + label] = set_v
    CBox(text=f"{label}:{v}")


@pyrolyze
def app(ctrl):
    title, set_title = use_state("t")
    body, set_body = use_state("b0")
    extra, set_extra = use_state(False)
    items, set_items = use_state(("x", "y"))
    ctrl.update(set_title=set_title, set_body=set_body, set_extra=set_extra, set_items=set_items)
    with CBox(text="root"):
        with Panel(title, ctrl):
            CBox(text=body)
            if extra:
                CBox(text="extra")
            for it in keyed(items, lambda x: x):
                Item(it, ctrl)
        CBox(text="tail")
"""


def test_paired_authored_container_with_nested_root_rerenders() -> None:
    """R15c: the with-body follows the helper's own children and every re-render path is kept."""

    driver = """
def step(label, action):
    action()
    flush()
    record(label, snap())


ctrl = {"log": []}
mount("app", ctrl)
record("mount", snap())
step("helper props", lambda: ctrl["set_title"]("t2"))
step("body change", lambda: ctrl["set_body"]("b1"))
step("extra on", lambda: ctrl["set_extra"](True))
step("reorder", lambda: ctrl["set_items"](("y", "z", "x")))
step("item state", lambda: ctrl["set_item_y"](3))
step("helper state", lambda: ctrl["set_panel_n"](1))
step("extra off", lambda: ctrl["set_extra"](False))
step("drop item", lambda: ctrl["set_items"](("z",)))
"""

    def tree(title: str, n: int, body: list[object]) -> list[object]:
        return ["root", [[f"panel:{title}:{n}", [["header", []], *body]], ["tail", []]]]

    def leaf(text: str) -> list[object]:
        return [text, []]

    assert _run_paired(_PANEL_SOURCE, driver) == [
        ["mount", tree("t", 0, [leaf("b0"), leaf("x:0"), leaf("y:0")])],
        ["helper props", tree("t2", 0, [leaf("b0"), leaf("x:0"), leaf("y:0")])],
        ["body change", tree("t2", 0, [leaf("b1"), leaf("x:0"), leaf("y:0")])],
        ["extra on", tree("t2", 0, [leaf("b1"), leaf("extra"), leaf("x:0"), leaf("y:0")])],
        ["reorder", tree("t2", 0, [leaf("b1"), leaf("extra"), leaf("y:0"), leaf("z:0"), leaf("x:0")])],
        ["item state", tree("t2", 0, [leaf("b1"), leaf("extra"), leaf("y:3"), leaf("z:0"), leaf("x:0")])],
        ["helper state", tree("t2", 1, [leaf("b1"), leaf("extra"), leaf("y:3"), leaf("z:0"), leaf("x:0")])],
        ["extra off", tree("t2", 1, [leaf("b1"), leaf("y:3"), leaf("z:0"), leaf("x:0")])],
        ["drop item", tree("t2", 1, [leaf("b1"), leaf("z:0")])],
    ]


def test_paired_nested_authored_containers_toggle() -> None:
    """R15d: an authored container rooted in another authored container, toggled by an if."""

    source = _BOX_PRELUDE + """
@pyrolyze
def Panel(title):
    with CBox(text=f"panel:{title}"):
        CBox(text="header")


@pyrolyze
def Section(title):
    with Panel(title=f"sec:{title}"):
        CBox(text="sec-header")


@pyrolyze
def app(ctrl):
    show, set_show = use_state(True)
    label, set_label = use_state("a")
    ctrl.update(set_show=set_show, set_label=set_label)
    with CBox(text="root"):
        if show:
            with Section(title=label):
                with Panel(title="inner"):
                    CBox(text=label)
        CBox(text="tail")
"""
    driver = """
def step(label, action):
    action()
    flush()
    record(label, snap())


ctrl = {}
mount("app", ctrl)
record("mount", snap())
step("label", lambda: ctrl["set_label"]("b"))
step("hide", lambda: ctrl["set_show"](False))
step("show", lambda: ctrl["set_show"](True))
"""

    def tree(label: str) -> list[object]:
        inner = ["panel:inner", [["header", []], [label, []]]]
        section = [f"panel:sec:{label}", [["header", []], ["sec-header", []], inner]]
        return ["root", [section, ["tail", []]]]

    assert _run_paired(source, driver) == [
        ["mount", tree("a")],
        ["label", tree("b")],
        ["hide", ["root", [["tail", []]]]],
        ["show", tree("b")],
    ]


def test_paired_authored_container_failure_keeps_committed_ui() -> None:
    """R15e: a raising helper or with-body leaves the committed container UI in place."""

    source = _BOX_PRELUDE + """
@pyrolyze
def Panel(title, ctrl):
    if title == "bad" and ctrl["boom"]:
        raise RuntimeError("helper boom")
    with CBox(text=f"panel:{title}"):
        CBox(text="header")


@pyrolyze
def app(ctrl):
    title, set_title = use_state("t")
    body, set_body = use_state("b")
    ctrl.update(set_title=set_title, set_body=set_body)
    with CBox(text="root"):
        with Panel(title, ctrl):
            if body == "bad" and ctrl["boom"]:
                raise RuntimeError("body boom")
            CBox(text=body)
"""
    driver = """
def attempt(label, action):
    action()
    try:
        flush()
    except RuntimeError as exc:
        record(label, [str(exc), snap()])
    else:
        record(label, ["ok", snap()])


ctrl = {"boom": True}
mount("app", ctrl)
attempt("body raises", lambda: ctrl["set_body"]("bad"))
ctrl["boom"] = False
attempt("body recovers", lambda: ctrl["set_body"]("b2"))
ctrl["boom"] = True
attempt("helper raises", lambda: ctrl["set_title"]("bad"))
ctrl["boom"] = False
attempt("helper recovers", lambda: ctrl["set_title"]("t2"))
"""

    def tree(title: str, body: str) -> list[object]:
        return ["root", [[f"panel:{title}", [["header", []], [body, []]]]]]

    assert _run_paired(source, driver) == [
        ["body raises", ["body boom", tree("t", "b")]],
        ["body recovers", ["ok", tree("t", "b2")]],
        ["helper raises", ["helper boom", tree("t", "b2")]],
        ["helper recovers", ["ok", tree("t2", "b2")]],
    ]


def test_paired_authored_container_root_switch_keeps_body() -> None:
    """R15f: the with-body, its state and its effects survive a helper that changes its root."""

    source = _BOX_PRELUDE + """
@pyrolyze
def A(t):
    with CBox(text=f"A:{t}"):
        CBox(text="a-hdr")


@pyrolyze
def B(t):
    CBox(text=f"B:{t}")


@pyrolyze
def Leaf(label, ctrl):
    v, set_v = use_state(0)
    ctrl["set_" + label] = set_v

    def eff():
        ctrl["log"].append("mount")
        return lambda: ctrl["log"].append("unmount")

    use_effect(eff, deps=())
    CBox(text=f"{label}:{v}")


@pyrolyze
def Switch(f, ctrl):
    own, set_own = use_state(None)
    ctrl["set_own"] = set_own
    pick = f if own is None else own
    if pick == "a":
        A("x")
    elif pick == "b":
        B("x")
    else:
        call_native(box)(text="direct")


@pyrolyze
def app(ctrl):
    f, set_f = use_state("a")
    body, set_body = use_state("b0")
    ctrl.update(set_f=set_f, set_body=set_body)
    with CBox(text="root"):
        with Switch(f, ctrl):
            Leaf("leaf", ctrl)
            CBox(text=body)
        CBox(text="tail")
"""
    driver = """
def step(label, action):
    action()
    flush()
    record(label, [snap(), list(ctrl["log"])])
    ctrl["log"].clear()


ctrl = {"log": []}
mount("app", ctrl)
record("mount", [snap(), list(ctrl["log"])])
ctrl["log"].clear()
step("leaf state", lambda: ctrl["set_leaf"](1))
step("caller picks b", lambda: ctrl["set_f"]("b"))
step("leaf state 2", lambda: ctrl["set_leaf"](2))
step("body change", lambda: ctrl["set_body"]("b1"))
step("helper picks direct", lambda: ctrl["set_own"]("direct"))
step("leaf state 3", lambda: ctrl["set_leaf"](3))
step("helper picks a", lambda: ctrl["set_own"]("a"))
step("helper defers to caller", lambda: ctrl["set_own"](None))
step("body change 2", lambda: ctrl["set_body"]("b2"))
"""

    def tree(root: str, body: list[str], hdr: bool = False) -> list[object]:
        children = [[text, []] for text in (["a-hdr"] if hdr else []) + body]
        return ["root", [[root, children], ["tail", []]]]

    assert _run_paired(source, driver) == [
        ["mount", [tree("A:x", ["leaf:0", "b0"], hdr=True), ["mount"]]],
        ["leaf state", [tree("A:x", ["leaf:1", "b0"], hdr=True), []]],
        ["caller picks b", [tree("B:x", ["leaf:1", "b0"]), []]],
        ["leaf state 2", [tree("B:x", ["leaf:2", "b0"]), []]],
        ["body change", [tree("B:x", ["leaf:2", "b1"]), []]],
        ["helper picks direct", [tree("direct", ["leaf:2", "b1"]), []]],
        ["leaf state 3", [tree("direct", ["leaf:3", "b1"]), []]],
        ["helper picks a", [tree("A:x", ["leaf:3", "b1"], hdr=True), []]],
        ["helper defers to caller", [tree("B:x", ["leaf:3", "b1"]), []]],
        ["body change 2", [tree("B:x", ["leaf:3", "b2"]), []]],
    ]


def test_paired_authored_container_helper_render_after_failed_body_update() -> None:
    """R15g: a helper's own render after a failed update attaches the caller's latest body."""

    source = _BOX_PRELUDE + """
@pyrolyze
def Inner(ctrl):
    n, set_n = use_state(1)
    ctrl["set_inner"] = set_n
    if n >= 1:
        CBox(text="inner0")
    if n >= 2:
        CBox(text="inner1")


@pyrolyze
def Panel(ctrl):
    with Inner(ctrl):
        CBox(text="ph")


@pyrolyze
def app(ctrl):
    b, set_b = use_state("b0")
    ctrl["set_b"] = set_b
    with CBox(text="root"):
        with Panel(ctrl):
            CBox(text=b)
"""
    driver = """
def attempt(label, action):
    action()
    try:
        flush()
    except RuntimeError as exc:
        record(label, [str(exc), snap()])
    else:
        record(label, ["ok", snap()])


ctrl = {}
mount("app", ctrl)
attempt("two roots", lambda: ctrl["set_inner"](2))
attempt("body while broken", lambda: ctrl["set_b"]("b2"))
attempt("one root", lambda: ctrl["set_inner"](1))
"""
    error = "native container helpers must emit exactly one root UIElement"

    def tree(body: str) -> list[object]:
        return ["root", [["inner0", [["ph", []], [body, []]]]]]

    assert _run_paired(source, driver) == [
        ["two roots", [error, tree("b0")]],
        ["body while broken", [error, tree("b0")]],
        ["one root", ["ok", tree("b2")]],
    ]


def test_paired_authored_container_root_from_structural_slot_raises() -> None:
    """R15h: a root that comes out of a keyed loop or a context override is not a container root."""

    source = _BOX_PRELUDE + """
THEME = AppContextKey(debug_name="theme", factory=lambda _h: "default")


@pyrolyze
def KeyedPanel():
    for k in keyed(("only",), lambda x: x):
        CBox(text="panel-" + k)


@pyrolyze
def OverridePanel():
    with app_context_override[THEME]("dark"):
        CBox(text="panel")


@pyrolyze
def NestedKeyedPanel():
    KeyedPanel()


@pyrolyze
def keyed_app():
    with CBox(text="root"):
        with KeyedPanel():
            CBox(text="inner")


@pyrolyze
def override_app():
    with CBox(text="root"):
        with OverridePanel():
            CBox(text="inner")


@pyrolyze
def nested_keyed_app():
    with CBox(text="root"):
        with NestedKeyedPanel():
            CBox(text="inner")
"""
    driver = """
for name in ("keyed_app", "override_app", "nested_keyed_app"):
    try:
        mount(name)
    except RuntimeError as exc:
        record(name, str(exc))
    else:
        record(name, snap())
"""
    error = "native container helpers must emit exactly one root UIElement"
    assert _run_paired(source, driver) == [
        ["keyed_app", error],
        ["override_app", error],
        ["nested_keyed_app", error],
    ]


def test_paired_authored_container_body_rejects_raw_call_native() -> None:
    """R15i: a raw call_native written directly in an authored container's with-body raises."""

    source = _BOX_PRELUDE + """
@pyrolyze
def NativePanel():
    call_native(box)(text="panel")


@pyrolyze
def NestedPanel():
    CBox(text="panel")


@pyrolyze
def native_app():
    with CBox(text="root"):
        with NativePanel():
            call_native(box)(text="raw")


@pyrolyze
def nested_app():
    with CBox(text="root"):
        with NestedPanel():
            call_native(box)(text="raw")

"""
    driver = """
for name in ("native_app", "nested_app"):
    try:
        mount(name)
    except RuntimeError as exc:
        record(name, str(exc))
    else:
        record(name, snap())
"""
    error = "native container helpers must emit exactly one root UIElement"
    assert _run_paired(source, driver) == [
        ["native_app", error],
        ["nested_app", error],
    ]


def test_paired_effect_runs_when_component_renders_again_in_the_same_flush() -> None:
    """R18: an effect whose deps changed still runs when its component re-renders in the flush."""

    source = _BOX_PRELUDE + """
@pyrolyze
def derived(ctrl):
    n, set_n = use_state(0)
    m, set_m = use_state(0)
    ctrl["set_n"] = set_n
    if n != m:
        set_m(n)
    use_effect(lambda: ctrl["log"].append(f"eff n={n}") or (lambda: ctrl["log"].append(f"cleanup n={n}")), deps=(n,))
    CBox(text=f"{n}:{m}")


@pyrolyze
def kid(ctrl):
    ready, set_ready = use_state(False)
    if not ready:
        set_ready(True)
    use_mount(lambda: ctrl["log"].append("kid mounted") or (lambda: ctrl["log"].append("kid unmounted")))
    CBox(text=f"kid ready={ready}")


@pyrolyze
def parent(ctrl):
    show, set_show = use_state(False)
    ctrl["set_show"] = set_show
    with CBox(text="root"):
        if show:
            kid(ctrl)
"""
    driver = """
def step(label, action):
    ctrl["log"].clear()
    action()
    flush()
    record(label, [snap(), list(ctrl["log"])])


ctrl = {"log": []}
mount("derived", ctrl)
flush()
record("derived mount", [snap(), list(ctrl["log"])])
step("set_n(1)", lambda: ctrl["set_n"](1))
step("set_n(2)", lambda: ctrl["set_n"](2))

ctrl = {"log": []}
mount("parent", ctrl)
step("show kid", lambda: ctrl["set_show"](True))
step("hide kid", lambda: ctrl["set_show"](False))
"""
    assert _run_paired(source, driver) == [
        ["derived mount", [["0:0", []], ["eff n=0"]]],
        ["set_n(1)", [["1:1", []], ["cleanup n=0", "eff n=1"]]],
        ["set_n(2)", [["2:2", []], ["cleanup n=1", "eff n=2"]]],
        ["show kid", [["root", [["kid ready=True", []]]], ["kid mounted"]]],
        ["hide kid", [["root", []], ["kid unmounted"]]],
    ]


def test_paired_store_change_survives_a_failed_render() -> None:
    """R20: a store change read by a body that then raises is still rendered on recovery."""

    source = _BOX_PRELUDE + """
class Store:
    def __init__(self):
        self.value = 0
        self.listeners = []

    def set(self, value):
        self.value = value
        for listener in list(self.listeners):
            listener()

    def ref(self):
        def subscribe(fn):
            self.listeners.append(fn)
            return lambda: self.listeners.remove(fn) if fn in self.listeners else None

        return ExternalStoreRef(identity=self, subscribe=subscribe, get=lambda: self.value)


@pyrolyze
def inner(v):
    with CBox(text="inner"):
        CBox(text=f"inner-v:{v}")


@pyrolyze
def app(store, ctrl):
    v = use_grip(store.ref())
    u, set_u = use_state(0)
    ctrl["set_u"] = set_u
    if v == 1 and ctrl["boom"]:
        raise RuntimeError("transient body error")
    with CBox(text="root"):
        CBox(text=f"v:{v} u:{u}")
        inner(v)
"""
    driver = """
store = ns["Store"]()
ctrl = {"boom": True}
mount("app", store, ctrl)
store.set(1)
try:
    flush()
except RuntimeError as exc:
    record("error", str(exc))
record("after failed render", snap())
ctrl["boom"] = False
ctrl["set_u"](1)
flush()
record("after unrelated update", snap())
"""
    assert _run_paired(source, driver) == [
        ["error", "transient body error"],
        ["after failed render", ["root", [["v:0 u:0", []], ["inner", [["inner-v:0", []]]]]]],
        ["after unrelated update", ["root", [["v:1 u:1", []], ["inner", [["inner-v:1", []]]]]]],
    ]
