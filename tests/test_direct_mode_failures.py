"""Direct Mode failure semantics and resource ownership on the fake engine.

Covers DirectModeDesign §4.7: which errors retire a root, how a failing
component is isolated, and that every native widget, event registration and
effect acquired by a failed pass is released exactly once. Every scenario runs
in a Direct Mode subprocess (the mode is fixed once per process).
"""

from __future__ import annotations

from tests.test_direct_mode import FAKE_ENGINE_PREAMBLE, _run_py

_HELPERS = FAKE_ENGINE_PREAMBLE + '''
import gc

COMMON = """
#@pyrolyze
from pyrolyze.api import MISSING, UIElement, call_native, keyed, pyrolyze, use_effect, use_mount, use_state


def box(**props):
    return UIElement(kind="Box", props=props)


@pyrolyze
def CBox(text="", on_unmount=None):
    call_native(box)(text=text, on_unmount=on_unmount)
"""

_MOD_COUNTER = [0]


def load(src):
    _MOD_COUNTER[0] += 1
    return load_transformed_namespace(
        COMMON + textwrap.dedent(src), module_name=f"direct_failures_mod_{_MOD_COUNTER[0]}"
    )


def texts(widget):
    return [child.text for child in widget.children]


def tracked_engine():
    engine, disposed = build_fake_engine()
    created = []
    original = engine._create_mountable

    def track(spec, props):
        mountable = original(spec, props)
        created.append(mountable)
        return mountable

    engine._create_mountable = track
    return engine, created


def live_widgets(created):
    return [w.text for w in created if not w.disposed]


def attached(root):
    out = set()

    def walk(w):
        out.add(id(w))
        for child in w.children:
            walk(child)

    walk(root)
    return out


def orphans(created, root):
    tree = attached(root)
    return [w.text for w in created if not w.disposed and id(w) not in tree]


def expect_raise(fn, exc_type, text=None):
    try:
        fn()
    except exc_type as exc:
        if text is not None:
            assert text in str(exc), str(exc)
        return exc
    raise AssertionError(f"expected {exc_type.__name__}")
'''

_DIRECT = {"PYROLYZE_RUNTIME_MODE": "direct"}


def _run_direct(script: str) -> None:
    _run_py(script, preamble=_HELPERS, env_overrides=_DIRECT)


# ---------------------------------------------------------------------------
# R1: errors are classified by origin
# ---------------------------------------------------------------------------


def test_effect_errors_never_retire_the_root() -> None:
    _run_direct(
        """
        ns = load('''
        @pyrolyze
        def app(ctrl):
            v, set_v = use_state(0)
            ctrl["set_v"] = set_v

            def eff():
                if v in ctrl["fail_on"]:
                    raise RuntimeError(f"effect boom {v}")

            use_effect(eff, deps=(v,))
            if ctrl["second"]:
                use_effect(eff, deps=(v, 1))
            CBox(text=f"v:{v}")
        ''')

        # One failing effect: raised alone, root stays usable.
        engine, _ = build_fake_engine()
        ctx = DirectRenderContext(engine=engine)
        ctrl = {"fail_on": {1}, "second": False}
        w = ctx.mount(ns["app"], ctrl).mountable
        ctrl["set_v"](1)
        expect_raise(ctx.run_pending_invalidations, RuntimeError, "effect boom 1")
        assert not ctx.retired and not ctx._closed and not w.disposed
        assert w.text == "v:1"
        ctrl["set_v"](2)
        ctx.run_pending_invalidations()
        assert w.text == "v:2"

        # Two failing effects: raised as a group, root stays usable.
        engine, _ = build_fake_engine()
        ctx = DirectRenderContext(engine=engine)
        ctrl = {"fail_on": {1}, "second": True}
        w = ctx.mount(ns["app"], ctrl).mountable
        ctrl["set_v"](1)
        group = expect_raise(ctx.run_pending_invalidations, ExceptionGroup)
        assert [str(e) for e in group.exceptions] == ["effect boom 1", "effect boom 1"]
        assert not ctx.retired
        ctrl["set_v"](2)
        ctx.run_pending_invalidations()
        assert w.text == "v:2"
        ctx.unmount()
        """
    )


def test_native_fault_retires_whatever_errors_came_first_and_reports_all() -> None:
    _run_direct(
        """
        def _get(self):
            return self.__dict__.get("_text", "")

        def _set(self, value):
            if value == "NATIVE-BOOM":
                raise RuntimeError("native setter fault")
            self.__dict__["_text"] = value

        FakeWidget.text = property(_get, _set)

        ns = load('''
        @pyrolyze
        def Faulty(ctrl):
            v, set_v = use_state("ok")
            ctrl["set_fault"] = set_v
            CBox(text=v)

        @pyrolyze
        def Failing(ctrl):
            v, set_v = use_state(0)
            ctrl["set_body"] = set_v
            if v == 1:
                raise ValueError("body error")
            CBox(text=f"body:{v}")

        @pyrolyze
        def Other(ctrl):
            v, set_v = use_state(0)
            ctrl["set_other"] = set_v
            CBox(text=f"other:{v}")

        @pyrolyze
        def WrapFaulty(ctrl):
            with CBox(text="wrap"):
                Faulty(ctrl)

        @pyrolyze
        def WrapFailing(ctrl):
            with CBox(text="wrap"):
                Failing(ctrl)

        @pyrolyze
        def WrapOther(ctrl):
            with CBox(text="wrap"):
                Other(ctrl)

        # Flush order is by component depth: the direct child renders before
        # the wrapped ones.
        @pyrolyze
        def body_first(ctrl):
            with CBox(text="root"):
                Failing(ctrl)
                WrapFaulty(ctrl)
                WrapOther(ctrl)

        @pyrolyze
        def fault_first(ctrl):
            with CBox(text="root"):
                Faulty(ctrl)
                WrapFailing(ctrl)
                WrapOther(ctrl)
        ''')

        def check_released(engine, created):
            gc.collect()
            assert live_widgets(created) == [], live_widgets(created)
            assert not engine._event_nodes

        # Body error renders before the native fault: both reported, root retired.
        engine, created = tracked_engine()
        ctx = DirectRenderContext(engine=engine)
        ctrl = {}
        ctx.mount(ns["body_first"], ctrl)
        ctrl["set_body"](1)
        ctrl["set_fault"]("NATIVE-BOOM")
        ctrl["set_other"](1)
        group = expect_raise(ctx.run_pending_invalidations, ExceptionGroup)
        assert sorted(type(e).__name__ + ":" + str(e) for e in group.exceptions) == [
            "RuntimeError:native setter fault",
            "ValueError:body error",
        ]
        assert ctx.retired and ctx._closed and not ctx._dirty_fibers
        check_released(engine, created)
        ctrl["set_other"](2)
        ctx.run_pending_invalidations()

        # Native fault first: the flush stops at once and the root retires.
        engine, created = tracked_engine()
        ctx = DirectRenderContext(engine=engine)
        ctrl = {}
        ctx.mount(ns["fault_first"], ctrl)
        ctrl["set_fault"]("NATIVE-BOOM")
        ctrl["set_body"](1)
        ctrl["set_other"](1)
        expect_raise(ctx.run_pending_invalidations, RuntimeError, "native setter fault")
        assert ctx.retired and ctx._closed and not ctx._dirty_fibers
        check_released(engine, created)
        """
    )


# ---------------------------------------------------------------------------
# R2: each child component is an isolation boundary
# ---------------------------------------------------------------------------


def test_child_body_error_keeps_child_and_renders_later_siblings() -> None:
    _run_direct(
        """
        ns = load('''
        @pyrolyze
        def maybe_boom(n, ctrl):
            ctrl["body_runs"].append(n)
            if n == 1:
                raise RuntimeError("child body fails at n=1")
            CBox(text=f"child:{n}")

        @pyrolyze
        def app(ctrl):
            n, set_n = use_state(0)
            ctrl["set_n"] = set_n
            with CBox(text=f"P:{n}"):
                if n >= 1:
                    CBox(text=f"new:{n}")
                maybe_boom(n, ctrl)
                CBox(text=f"tail:{n}")
        ''')
        engine, created = tracked_engine()
        ctx = DirectRenderContext(engine=engine)
        ctrl = {"body_runs": []}
        root = ctx.mount(ns["app"], ctrl).mountable
        assert texts(root) == ["child:0", "tail:0"]
        ctrl["set_n"](1)
        expect_raise(ctx.run_pending_invalidations, RuntimeError, "child body fails at n=1")
        assert not ctx.retired
        assert root.text == "P:1"
        assert texts(root) == ["new:1", "child:0", "tail:1"]
        assert orphans(created, root) == []
        ctrl["set_n"](2)
        ctx.run_pending_invalidations()
        assert texts(root) == ["new:2", "child:2", "tail:2"]
        assert ctrl["body_runs"] == [0, 1, 2]
        ctx.unmount()
        assert live_widgets(created) == []
        assert not engine._event_nodes
        """
    )


def test_child_body_error_recovers_on_unrelated_update() -> None:
    _run_direct(
        """
        ns = load('''
        @pyrolyze
        def child(x, ctrl):
            if x == 1 and ctrl["boom"]:
                raise RuntimeError("child boom")
            CBox(text=f"child:{x}")

        @pyrolyze
        def app(ctrl):
            x, set_x = use_state(0)
            y, set_y = use_state(0)
            ctrl["set_x"] = set_x
            ctrl["set_y"] = set_y
            with CBox(text="root"):
                child(x, ctrl)
                CBox(text=f"x:{x}")
                CBox(text=f"y:{y}")
        ''')
        engine, _ = build_fake_engine()
        ctx = DirectRenderContext(engine=engine)
        ctrl = {"boom": True}
        w = ctx.mount(ns["app"], ctrl).mountable
        ctrl["set_x"](1)
        expect_raise(ctx.run_pending_invalidations, RuntimeError, "child boom")
        assert texts(w) == ["child:0", "x:1", "y:0"]
        ctrl["boom"] = False
        ctrl["set_y"](1)
        ctx.run_pending_invalidations()
        assert texts(w) == ["child:1", "x:1", "y:1"]
        ctx.unmount()
        """
    )


# ---------------------------------------------------------------------------
# R3 / R4: resources commit on publication; failed passes release them
# ---------------------------------------------------------------------------


def test_initial_mount_failure_releases_every_acquired_resource() -> None:
    _run_direct(
        """
        ns = load('''
        @pyrolyze
        def boom(ctrl):
            raise RuntimeError("child B fails")

        @pyrolyze
        def app(ctrl):
            with CBox(text="P"):
                CBox(text="A", on_unmount=lambda w: ctrl["log"].append(("unmount", w.text)))
                boom(ctrl)

        @pyrolyze
        def app_eff(ctrl):
            use_effect(lambda: ctrl["log"].append("eff") or (lambda: ctrl["log"].append("cleanup")), deps=())
            use_mount(ctrl["mount_eff"])
            with CBox(text="root-eff"):
                CBox(text="A-eff")

        @pyrolyze
        def app_two_roots(ctrl):
            CBox(text="r1")
            CBox(text="r2")
        ''')

        def mount_eff():
            raise RuntimeError("mount effect boom")

        for name, message in [
            ("app", "child B fails"),
            ("app_eff", "mount effect boom"),
            ("app_two_roots", "exactly one root native widget"),
        ]:
            engine, created = tracked_engine()
            ctx = DirectRenderContext(engine=engine)
            ctrl = {"log": [], "mount_eff": mount_eff}
            expect_raise(lambda: ctx.mount(ns[name], ctrl), Exception, message)
            assert created, name
            assert live_widgets(created) == [], (name, live_widgets(created))
            assert not engine._event_nodes, name
            assert ctx._closed and ctx.retired and ctx.root_mounted is None, name
            assert ctx._root_fiber is None, name
            if name == "app":
                assert ctrl["log"] == [("unmount", "A")], ctrl["log"]
            if name == "app_eff":
                assert ctrl["log"] == ["eff", "cleanup"], ctrl["log"]
            # The failed context is closed for good.
            expect_raise(lambda: ctx.mount(ns["app_two_roots"], ctrl), RuntimeError, "closed")
        """
    )


def test_update_failures_leave_no_orphan_widgets_or_effects() -> None:
    _run_direct(
        """
        ns = load('''
        @pyrolyze
        def child(x, ctrl):
            if x == 1 and ctrl["boom"]:
                raise RuntimeError("child boom")
            CBox(text=f"child:{x}")

        @pyrolyze
        def sub(ctrl):
            use_effect(
                lambda: ctrl["log"].append("subscribe") or (lambda: ctrl["log"].append("unsubscribe")),
                deps=(),
            )
            CBox(text="sub")

        @pyrolyze
        def app(ctrl):
            x, set_x = use_state(0)
            ctrl["set_x"] = set_x
            with CBox(text="root"):
                if x >= 1:
                    CBox(text="extra")
                    sub(ctrl)
                child(x, ctrl)
        ''')
        engine, created = tracked_engine()
        ctx = DirectRenderContext(engine=engine)
        ctrl = {"boom": True, "log": []}
        w = ctx.mount(ns["app"], ctrl).mountable
        ctrl["set_x"](1)
        expect_raise(ctx.run_pending_invalidations, RuntimeError, "child boom")
        assert orphans(created, w) == []
        ctrl["boom"] = False
        ctrl["set_x"](2)
        ctx.run_pending_invalidations()
        assert texts(w) == ["extra", "sub", "child:2"]
        assert orphans(created, w) == []
        ctx.unmount()
        assert live_widgets(created) == []
        assert not engine._event_nodes
        assert ctrl["log"] == ["subscribe", "unsubscribe"], ctrl["log"]
        """
    )


def test_native_fault_during_update_releases_unpublished_widgets() -> None:
    _run_direct(
        """
        ns = load('''
        @pyrolyze
        def Bad():
            call_native(box)(text="bad", bogus=1)

        @pyrolyze
        def Effectful(ctrl):
            use_effect(
                lambda: ctrl["log"].append("subscribe") or (lambda: ctrl["log"].append("unsubscribe")),
                deps=(),
            )
            CBox(text="effectful")

        @pyrolyze
        def app(ctrl):
            show, set_show = use_state(False)
            ctrl["set_show"] = set_show
            with CBox(text="root"):
                if show:
                    CBox(text="extra")
                    Effectful(ctrl)
                    with CBox(text="new-container"):
                        CBox(text="nested")
                        Bad()
        ''')
        engine, created = tracked_engine()
        ctx = DirectRenderContext(engine=engine)
        ctrl = {"log": []}
        ctx.mount(ns["app"], ctrl)
        ctrl["set_show"](True)
        expect_raise(ctx.run_pending_invalidations, ValueError, "unsupported prop")
        assert ctx.retired
        gc.collect()
        assert live_widgets(created) == [], live_widgets(created)
        assert not engine._event_nodes
        # The effect of the never-published component never ran.
        assert ctrl["log"] == [], ctrl["log"]
        """
    )


def test_new_child_first_render_error_is_a_body_error() -> None:
    _run_direct(
        """
        ns = load('''
        @pyrolyze
        def flaky(ctrl):
            use_effect(lambda: ctrl["log"].append("flaky-eff"), deps=())
            if ctrl["boom"]:
                raise RuntimeError("new child first-render boom")
            CBox(text="flaky-ok")

        @pyrolyze
        def app(ctrl):
            show, set_show = use_state(False)
            ctrl["set_show"] = set_show
            with CBox(text=f"show:{show}"):
                if show:
                    CBox(text="extra")
                    flaky(ctrl)
        ''')
        engine, created = tracked_engine()
        ctx = DirectRenderContext(engine=engine)
        ctrl = {"boom": True, "log": []}
        w = ctx.mount(ns["app"], ctrl).mountable
        ctrl["set_show"](True)
        expect_raise(ctx.run_pending_invalidations, RuntimeError, "new child first-render boom")
        assert not ctx.retired and not w.disposed
        assert w.text == "show:True"
        assert texts(w) == ["extra"]
        assert orphans(created, w) == []
        assert ctrl["log"] == []
        ctrl["boom"] = False
        ctrl["set_show"](False)
        ctx.run_pending_invalidations()
        ctrl["set_show"](True)
        ctx.run_pending_invalidations()
        assert texts(w) == ["extra", "flaky-ok"]
        assert ctrl["log"] == ["flaky-eff"]
        ctx.unmount()
        assert live_widgets(created) == []
        assert not engine._event_nodes
        """
    )


# ---------------------------------------------------------------------------
# R5: removed-effect cleanups are guarded and run once
# ---------------------------------------------------------------------------


def test_removed_effect_cleanup_error_is_an_effect_error_and_runs_once() -> None:
    _run_direct(
        """
        ns = load('''
        @pyrolyze
        def app(ctrl):
            show, set_show = use_state(True)
            n, set_n = use_state(0)
            ctrl["set_show"] = set_show
            ctrl["set_n"] = set_n
            if show:
                use_effect(ctrl["mk_eff"], deps=())
            with CBox(text=f"show:{show}"):
                CBox(text=f"n:{n}")
        ''')
        calls = []

        def cleanup():
            calls.append(1)
            raise RuntimeError("cleanup boom")

        engine, _ = build_fake_engine()
        ctx = DirectRenderContext(engine=engine)
        ctrl = {"mk_eff": lambda: cleanup}
        w = ctx.mount(ns["app"], ctrl).mountable
        ctrl["set_show"](False)
        expect_raise(ctx.run_pending_invalidations, RuntimeError, "cleanup boom")
        assert not ctx.retired
        assert w.text == "show:False"
        assert len(calls) == 1
        ctrl["set_n"](1)
        ctx.run_pending_invalidations()
        assert texts(w) == ["n:1"]
        ctx.unmount()
        assert len(calls) == 1
        """
    )


# ---------------------------------------------------------------------------
# R11: mount() lifecycle guard
# ---------------------------------------------------------------------------


def test_mount_refuses_closed_or_already_mounted_context() -> None:
    _run_direct(
        """
        ns = load('''
        @pyrolyze
        def app(ctrl):
            v, set_v = use_state(0)
            ctrl["set_v"] = set_v
            use_effect(lambda: ctrl["log"].append("eff") or (lambda: ctrl["log"].append("cleanup")), deps=())
            CBox(text=f"v:{v}")
        ''')

        # Mount after unmount raises before allocating anything.
        engine, created = tracked_engine()
        ctx = DirectRenderContext(engine=engine)
        ctrl = {"log": []}
        ctx.mount(ns["app"], ctrl)
        ctx.unmount()
        before = len(created)
        expect_raise(lambda: ctx.mount(ns["app"], ctrl), RuntimeError, "closed")
        assert len(created) == before
        assert ctrl["log"] == ["eff", "cleanup"]
        assert live_widgets(created) == []

        # Mount twice raises and leaves the first tree mounted and owned.
        engine, created = tracked_engine()
        ctx = DirectRenderContext(engine=engine)
        ctrl = {"log": []}
        first = ctx.mount(ns["app"], ctrl).mountable
        expect_raise(lambda: ctx.mount(ns["app"], ctrl), RuntimeError, "already mounted")
        assert len(created) == 1
        ctrl["set_v"](3)
        ctx.run_pending_invalidations()
        assert first.text == "v:3"
        ctx.unmount()
        assert first.disposed
        assert ctrl["log"] == ["eff", "cleanup"]
        """
    )


# ---------------------------------------------------------------------------
# State P3-4: flush order is parent first
# ---------------------------------------------------------------------------


def test_flush_renders_parents_before_children_under_native_owners() -> None:
    _run_direct(
        """
        ns = load('''
        @pyrolyze
        def row(items, k, ctrl):
            v, set_v = use_state(0)
            ctrl.setdefault("renders", []).append(k)
            ctrl.setdefault("row_setters", {})[k] = set_v
            CBox(text=f"{items[k]}:{v}")

        @pyrolyze
        def list_view(ctrl):
            items, set_items = use_state({"a": "A", "b": "B"})
            ctrl["set_items"] = set_items
            with CBox(text="list"):
                for k in keyed(list(items), lambda x: x):
                    row(items, k, ctrl)

        @pyrolyze
        def app(ctrl):
            with CBox(text="root"):
                list_view(ctrl)
        ''')
        for _ in range(20):
            engine, _ = build_fake_engine()
            ctx = DirectRenderContext(engine=engine)
            ctrl = {}
            ctx.mount(ns["app"], ctrl)
            ctrl["row_setters"]["b"](1)
            ctrl["set_items"]({"a": "A"})
            ctrl["renders"] = []
            ctx.run_pending_invalidations()
            assert "b" not in ctrl["renders"], ctrl["renders"]
            ctx.unmount()
        """
    )


# ---------------------------------------------------------------------------
# R16: a native fault part way through removals releases nothing twice
# ---------------------------------------------------------------------------


def test_native_fault_during_removal_or_creation_releases_each_object_once() -> None:
    _run_direct(
        """
        import collections

        ns = load('''
        @pyrolyze
        def leaf(name, ctrl):
            use_effect(
                lambda: ctrl["log"].append("eff:" + name) or (lambda: ctrl["log"].append("clean:" + name)),
                deps=(),
            )
            CBox(text=name, on_unmount=lambda w: ctrl["log"].append("unmount:" + w.text))

        @pyrolyze
        def app(ctrl):
            items, set_items = use_state(["a", "b", "c"])
            ctrl["set_items"] = set_items
            with CBox(text="root"):
                for k in keyed(items, lambda x: x):
                    leaf(k, ctrl)
                    call_native(box)(text="n-" + k, on_unmount=lambda w: ctrl["log"].append("unmount:" + w.text))
        ''')

        def scenario(new_items, *, fault_on_unmount_call=None, fault_on_create_text=None):
            engine, created = tracked_engine()
            dispose_counts = collections.Counter()
            original_dispose = engine._dispose_mountable

            def counting_dispose(mountable):
                dispose_counts[id(mountable)] += 1
                original_dispose(mountable)

            engine._dispose_mountable = counting_dispose
            ctx = DirectRenderContext(engine=engine)
            ctrl = {"log": []}
            ctx.mount(ns["app"], ctrl)
            calls = {"n": 0}
            original_unmount = engine.unmount
            original_create = engine.direct_create_node

            def faulty_unmount(node):
                calls["n"] += 1
                if calls["n"] == fault_on_unmount_call:
                    raise RuntimeError("injected unmount fault")
                return original_unmount(node)

            def faulty_create(kind, props, **kwargs):
                if props.get("text") == fault_on_create_text:
                    raise RuntimeError("injected create fault")
                return original_create(kind, props, **kwargs)

            engine.unmount = faulty_unmount
            engine.direct_create_node = faulty_create
            ctrl["set_items"](list(new_items))
            expect_raise(ctx.run_pending_invalidations, RuntimeError, "injected")
            assert ctx.retired_on_fault
            gc.collect()
            label = (new_items, fault_on_unmount_call, fault_on_create_text)
            assert live_widgets(created) == [], (label, live_widgets(created))
            assert not engine._event_nodes, label
            assert [w.text for w in created if dispose_counts[id(w)] != 1] == [], (
                label,
                {w.text: dispose_counts[id(w)] for w in created},
            )
            unmounts = collections.Counter(x for x in ctrl["log"] if x.startswith("unmount:"))
            assert [k for k, n in unmounts.items() if n != 1] == [], (label, unmounts)
            effects = collections.Counter(x.split(":", 1)[1] for x in ctrl["log"] if x.startswith("eff:"))
            cleanups = collections.Counter(x.split(":", 1)[1] for x in ctrl["log"] if x.startswith("clean:"))
            assert effects == cleanups, (label, effects, cleanups)

        scenario(["d"], fault_on_unmount_call=1)
        scenario(["d"], fault_on_unmount_call=2)
        scenario(["d"], fault_on_unmount_call=3)
        scenario(["a", "d", "e", "f"], fault_on_create_text="e")
        scenario(["d", "e"], fault_on_create_text="n-e")
        """
    )


# ---------------------------------------------------------------------------
# R17: container remount keeps omitted value props undeclared
# ---------------------------------------------------------------------------


def test_container_remount_keeps_omitted_value_props_undeclared() -> None:
    _run_direct(
        """
        ns = load('''
        @pyrolyze
        def Panel(mode="a"):
            call_native(box)(text="panel", mode=mode)

        @pyrolyze
        def Field(declare):
            call_native(box)(text=("typed" if declare else MISSING))

        @pyrolyze
        def ModeField(declare, mode):
            call_native(box)(text=("typed" if declare else MISSING))

        @pyrolyze
        def app(ctrl):
            mode, set_mode = use_state("a")
            declare, set_declare = use_state(True)
            ctrl["set_mode"] = set_mode
            ctrl["set_declare"] = set_declare
            with Panel(mode=mode):
                # Renders again with the remount, so its reconcile re-patches it.
                ModeField(declare, mode)
                # Retained across the remount: re-created but not re-patched.
                Field(declare)
        ''')
        engine, _ = build_fake_engine()
        # Let the engine read live widget values, so reassertion is observable.
        engine._read_current_prop_value = lambda mountable, spec, name: getattr(mountable, name, MISSING)
        ctx = DirectRenderContext(engine=engine)
        ctrl = {}
        root = ctx.mount(ns["app"], ctrl).mountable
        # A declared value prop is forced back.
        for child in root.children:
            child.text = "user"
            engine.reassert_value_props(child)
            assert child.text == "typed"
        ctrl["set_declare"](False)
        ctx.run_pending_invalidations()

        # Before the remount: the omitted prop is not forced back.
        for child in root.children:
            child.text = "user"
            engine.reassert_value_props(child)
            assert child.text == "user"

        ctrl["set_mode"]("b")
        ctx.run_pending_invalidations()
        root = ctx.root_mounted.mountable
        assert root.mode == "b"
        assert len(root.children) == 2
        for index, child in enumerate(root.children):
            # The re-created widget keeps the last effective value ...
            assert child.text == "typed", (index, child.text)
            # ... and the prop stays undeclared, as before the remount.
            child.text = "user"
            engine.reassert_value_props(child)
            assert child.text == "user", (index, child.text)
        ctx.unmount()
        """
    )


# ---------------------------------------------------------------------------
# R19: lifecycle pairing on remount and new-subtree faults
# ---------------------------------------------------------------------------

_LIFECYCLE_SOURCE = '''
@pyrolyze
def kid(name, ctrl):
    call_native(box)(text=name, on_mount=ctrl["mk"]("m"), on_unmount=ctrl["mk"]("u"))

@pyrolyze
def CB(text="", mode="a", on_mount=None, on_unmount=None):
    call_native(box)(text=text, mode=mode, on_mount=on_mount, on_unmount=on_unmount)

@pyrolyze
def remount_app(ctrl):
    flag, set_flag = use_state(False)
    ctrl["set_flag"] = set_flag
    with CB(text="outer", on_mount=ctrl["mk"]("m"), on_unmount=ctrl["mk"]("u")):
        with CB(text="cont", mode=("b" if flag else "a"), on_mount=ctrl["mk"]("m"), on_unmount=ctrl["mk"]("u")):
            kid("k1", ctrl)
            kid("k2", ctrl)

@pyrolyze
def subtree_app(ctrl):
    flag, set_flag = use_state(False)
    ctrl["set_flag"] = set_flag
    with CB(text="outer", on_mount=ctrl["mk"]("m"), on_unmount=ctrl["mk"]("u")):
        if flag:
            with CB(text="cont", on_mount=ctrl["mk"]("m"), on_unmount=ctrl["mk"]("u")):
                kid("k1", ctrl)
                kid("k2", ctrl)

@pyrolyze
def root_remount_app(ctrl):
    flag, set_flag = use_state(False)
    ctrl["set_flag"] = set_flag
    call_native(box)(text="root", mode=("b" if flag else "a"), on_mount=ctrl["mk"]("m"), on_unmount=ctrl["mk"]("u"))
'''


def test_native_fault_in_remount_or_new_subtree_keeps_lifecycle_paired() -> None:
    _run_direct(
        """
        import collections

        ns = load(LIFECYCLE_SOURCE)

        def scenario(app, method, nth):
            engine, created = tracked_engine()
            dispose_counts = collections.Counter()
            original_dispose = engine._dispose_mountable

            def counting_dispose(mountable):
                dispose_counts[id(mountable)] += 1
                original_dispose(mountable)

            engine._dispose_mountable = counting_dispose
            log = []
            ctrl = {"mk": lambda event: (lambda w, *a: log.append((event, id(w))))}
            ctx = DirectRenderContext(engine=engine, on_root_replaced=lambda node: None)
            ctx.mount(ns[app], ctrl)
            calls = {"n": 0}
            original = getattr(engine, method)

            def faulty(*args, **kwargs):
                calls["n"] += 1
                if calls["n"] == nth:
                    raise RuntimeError(f"injected {method}")
                return original(*args, **kwargs)

            setattr(engine, method, faulty)
            ctrl["set_flag"](True)
            try:
                ctx.run_pending_invalidations()
            except RuntimeError as exc:
                assert "injected" in str(exc), exc
            if not ctx.retired:
                ctx.unmount()
            gc.collect()
            mounts = collections.Counter(i for event, i in log if event == "m")
            unmounts = collections.Counter(i for event, i in log if event == "u")
            label = (app, method, nth)
            problems = []
            for w in created:
                i = id(w)
                if dispose_counts[i] != 1:
                    problems.append(f"{w.text}/{w.mode} disposed x{dispose_counts[i]}")
                if unmounts[i] > 1:
                    problems.append(f"{w.text}/{w.mode} on_unmount x{unmounts[i]}")
                if unmounts[i] != mounts[i]:
                    problems.append(f"{w.text}/{w.mode} on_mount x{mounts[i]} on_unmount x{unmounts[i]}")
            assert problems == [], (label, problems)
            assert not engine._event_nodes, label

        for nth in (1, 2, 3, 999):
            scenario("remount_app", "direct_create_node", nth)
            scenario("subtree_app", "direct_create_node", nth)
            scenario("root_remount_app", "direct_create_node", nth)
        for method in ("direct_sync_children", "direct_fire_on_mount"):
            for nth in (1, 2):
                scenario("remount_app", method, nth)
                scenario("subtree_app", method, nth)
        """.replace("LIFECYCLE_SOURCE", repr(_LIFECYCLE_SOURCE))
    )


# ---------------------------------------------------------------------------
# R21: re-armed flushes do not nest; only native faults retire
# ---------------------------------------------------------------------------


def test_synchronous_poster_runs_effect_chains_without_nesting() -> None:
    _run_direct(
        """
        ns = load('''
        @pyrolyze
        def app(ctrl):
            n, set_n = use_state(0)
            ctrl["set_n"] = set_n
            use_effect(lambda: (set_n(n + 1) if n < ctrl["limit"] else None), deps=(n,))
            CBox(text=f"n:{n}")
        ''')
        engine, _ = build_fake_engine()
        ctx = DirectRenderContext(engine=engine)
        depth = {"cur": 0, "max": 0}

        def poster(flush):
            depth["cur"] += 1
            depth["max"] = max(depth["max"], depth["cur"])
            try:
                flush()
            finally:
                depth["cur"] -= 1

        ctx.set_flush_poster(poster)
        ctrl = {"limit": 400}
        ctx.mount(ns["app"], ctrl)
        assert ctx.root_mounted.mountable.text == "n:400"
        assert not ctx.retired
        assert depth["max"] <= 2, depth
        ctx.unmount()
        """
    )


def test_non_native_error_escaping_the_render_pass_does_not_retire() -> None:
    _run_direct(
        """
        ns = load('''
        @pyrolyze
        def app(ctrl):
            v, set_v = use_state(0)
            ctrl["set_v"] = set_v
            with CBox(text="root"):
                CBox(text=f"v:{v}")
        ''')
        engine, _ = build_fake_engine()
        ctx = DirectRenderContext(engine=engine)
        ctrl = {}
        root = ctx.mount(ns["app"], ctrl).mountable
        original = ctx._render_dirty_fibers
        state = {"armed": True}

        def broken(attempt):
            if state["armed"]:
                state["armed"] = False
                raise KeyError("internal bookkeeping error")
            return original(attempt)

        ctx._render_dirty_fibers = broken
        ctrl["set_v"](1)
        expect_raise(ctx.run_pending_invalidations, KeyError, "internal bookkeeping error")
        assert not ctx.retired and not ctx.retired_on_fault
        ctrl["set_v"](2)
        ctx.run_pending_invalidations()
        assert texts(root) == ["v:2"]
        ctx.unmount()
        """
    )
