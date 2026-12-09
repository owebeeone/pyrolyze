"""Behavioral tests for Direct Mode (DirectRuntimeMode).

Every Direct Mode scenario runs in an isolated subprocess with
``PYROLYZE_RUNTIME_MODE=direct`` (or explicit ``configure_runtime``) to respect
the single-mode-per-process contract without perturbing the default
Transactional Mode pytest process.
"""

from __future__ import annotations

import os
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Mapping

import pytest


def _run_py(
    script: str,
    *,
    preamble: str = "",
    env_overrides: Mapping[str, str | None] | None = None,
    cwd: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env.pop("PYROLYZE_RUNTIME_MODE", None)
    if env_overrides:
        for key, value in env_overrides.items():
            if value is None:
                env.pop(key, None)
            else:
                env[key] = value
    full_script = f"{textwrap.dedent(preamble)}\n{textwrap.dedent(script)}" if preamble else textwrap.dedent(script)
    result = subprocess.run(
        [sys.executable, "-c", full_script],
        env=env,
        cwd=str(cwd) if cwd is not None else None,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise AssertionError(
            f"subprocess failed (rc={result.returncode}):\n"
            f"--- stdout ---\n{result.stdout}\n"
            f"--- stderr ---\n{result.stderr}"
        )
    return result


# ---------------------------------------------------------------------------
# 1. Runtime mode selection, CLI env toggle, lock immutability & cache keys
# ---------------------------------------------------------------------------


def test_runtime_mode_selection_env_and_lock() -> None:
    # Default mode is transactional.
    _run_py(
        """
        import pyrolyze
        from pyrolyze.runtime import DirectRuntimeMode, TransactionalRuntimeMode, active_runtime_mode, is_direct_mode
        assert isinstance(active_runtime_mode(), TransactionalRuntimeMode)
        assert not is_direct_mode()
        # Re-configuring with same mode is idempotent; different mode raises RuntimeError.
        pyrolyze.configure_runtime(TransactionalRuntimeMode())
        try:
            pyrolyze.configure_runtime(DirectRuntimeMode())
        except RuntimeError:
            pass
        else:
            raise AssertionError("expected RuntimeError on mode switch after lock")
        """
    )

    # PYROLYZE_RUNTIME_MODE=direct activates DirectRuntimeMode.
    _run_py(
        """
        import pyrolyze
        from pyrolyze.runtime import DirectRuntimeMode, TransactionalRuntimeMode, active_runtime_mode, is_direct_mode
        assert isinstance(active_runtime_mode(), DirectRuntimeMode)
        assert is_direct_mode()
        pyrolyze.configure_runtime(DirectRuntimeMode())
        try:
            pyrolyze.configure_runtime(TransactionalRuntimeMode())
        except RuntimeError:
            pass
        else:
            raise AssertionError("expected RuntimeError on mode switch after lock")
        """,
        env_overrides={"PYROLYZE_RUNTIME_MODE": "direct"},
    )

    # Explicit configure_runtime(DirectRuntimeMode()) before lock works without env var.
    _run_py(
        """
        import pyrolyze
        from pyrolyze.runtime import DirectRuntimeMode, is_direct_mode
        pyrolyze.configure_runtime(DirectRuntimeMode())
        assert is_direct_mode()
        """
    )

    # Invalid PYROLYZE_RUNTIME_MODE raises ValueError.
    _run_py(
        """
        from pyrolyze.runtime import active_runtime_mode
        try:
            active_runtime_mode()
        except ValueError as exc:
            assert "PYROLYZE_RUNTIME_MODE" in str(exc)
        else:
            raise AssertionError("expected ValueError for bogus PYROLYZE_RUNTIME_MODE")
        """,
        env_overrides={"PYROLYZE_RUNTIME_MODE": "bogus"},
    )


def test_direct_mode_unified_fingerprint_and_compile_diagnostics() -> None:
    res_tx = _run_py(
        """
        from pyrolyze.compiler.kernel_loader import active_transformer_fingerprint
        print(active_transformer_fingerprint())
        """
    )
    res_direct = _run_py(
        """
        from pyrolyze.compiler.kernel_loader import active_transformer_fingerprint
        print(active_transformer_fingerprint())
        """,
        env_overrides={"PYROLYZE_RUNTIME_MODE": "direct"},
    )
    # Unified lowering: single .pyrolyze.pyc cache shared across both runtime modes.
    assert res_tx.stdout.strip() == res_direct.stdout.strip()

    # Unmarked module and unkeyed mutable loop diagnostics still fire in Direct Mode.
    _run_py(
        """
        from pyrolyze.api import PyrolyzeNotCompiledError, pyrolyze
        from pyrolyze.compiler import PyRolyzeCompileError, analyze_source
        import textwrap

        def plain_fn():
            pass

        try:
            pyrolyze(plain_fn)
        except PyrolyzeNotCompiledError:
            pass
        else:
            raise AssertionError("expected PyrolyzeNotCompiledError")

        bad_loop = textwrap.dedent('''
            #@pyrolyze
            from pyrolyze.api import pyrolyze, use_state

            @pyrolyze
            def bad(items):
                for item in items:
                    v, set_v = use_state(item)
        ''').lstrip()
        try:
            analyze_source(bad_loop, module_name="bad_loop_mod")
        except PyRolyzeCompileError:
            pass
        else:
            raise AssertionError("expected PyRolyzeCompileError for unkeyed mutable loop")
        """,
        env_overrides={"PYROLYZE_RUNTIME_MODE": "direct"},
    )


# ---------------------------------------------------------------------------
# 2. Core Direct Mode semantics on a minimal MountableEngine (no Qt required)
# ---------------------------------------------------------------------------

FAKE_ENGINE_PREAMBLE = """
from dataclasses import dataclass, field
import textwrap
from typing import Any, Callable

from pyrolyze.api import (
    MISSING,
    CallFromNonPyrolyzeContext,
    UIElement,
    advertise_mount,
    app_context_override,
    call_native,
    keyed,
    mount,
    pyrolyze,
    use_app_context,
    use_effect,
    use_grip,
    use_memo,
    use_mount,
    use_state,
    use_unmount,
)
from frozendict import frozendict
from pyrolyze.backends.model import (
    AccessorKind,
    ChildPolicy,
    EventPayloadPolicy,
    MountPointSpec,
    PropMode,
    TypeRef,
    UiEventSpec,
    UiLifecycleSpec,
    UiParamSpec,
    UiPropSpec,
    UiWidgetSpec,
)
from pyrolyze.backends.mountable_engine import MountableEngine
from pyrolyze.compiler import load_transformed_namespace
from pyrolyze.runtime import (
    AppContextKey,
    AppContextStore,
    DirectRenderContext,
    DuplicateKeyError,
    ExternalStoreRef,
    SlotRuntimeContext,
)


class FakeWidget:
    def __init__(self, *, text: str = "", mode: str = "a", on_mount=None, on_unmount=None) -> None:
        self.text = text
        self.mode = mode
        self.children: list[Any] = []
        self.named_children: dict[str, list[Any]] = {}
        self.disposed = False
        self.events: dict[str, Callable[..., Any]] = {}

    def sync_children(self, items: tuple[Any, ...]) -> None:
        self.children = list(items)

    def sync_header(self, items: tuple[Any, ...]) -> None:
        self.named_children["header"] = list(items)


def build_fake_engine(*, fail_on_event: str | None = None):
    disposed: list[FakeWidget] = []

    def connect(mountable: FakeWidget, event_spec: UiEventSpec, dispatch: Callable[..., None]) -> None:
        if fail_on_event is not None and event_spec.name == fail_on_event:
            raise RuntimeError(f"boom connecting {event_spec.name}")
        mountable.events[event_spec.name] = dispatch

    def dispose(mountable: FakeWidget) -> None:
        mountable.disposed = True
        disposed.append(mountable)

    type_name = f"{FakeWidget.__module__}.{FakeWidget.__qualname__}"
    type_ref = TypeRef(expr=type_name)
    spec = UiWidgetSpec(
        kind="Box",
        mounted_type_name=type_name,
        constructor_params=frozendict(
            {
                "mode": UiParamSpec(
                    name="mode",
                    annotation=TypeRef(expr="str"),
                    default_repr="'a'",
                )
            }
        ),
        props=frozendict(
            {
                "text": UiPropSpec(
                    name="text",
                    annotation=TypeRef(expr="str"),
                    mode=PropMode.CREATE_UPDATE,
                    getter_kind=AccessorKind.PYTHON_PROPERTY,
                    getter_name="text",
                    setter_kind=AccessorKind.PYTHON_PROPERTY,
                    setter_name="text",
                ),
                "mode": UiPropSpec(
                    name="mode",
                    annotation=TypeRef(expr="str"),
                    mode=PropMode.CREATE_ONLY_REMOUNT,
                    constructor_name="mode",
                    getter_kind=AccessorKind.PYTHON_PROPERTY,
                    getter_name="mode",
                    setter_kind=AccessorKind.PYTHON_PROPERTY,
                    setter_name="mode",
                ),
            }
        ),
        methods=frozendict(),
        child_policy=ChildPolicy.ORDERED,
        events=frozendict(
            {
                "on_click": UiEventSpec(
                    name="on_click",
                    signal_name="click",
                    payload_policy=EventPayloadPolicy.NONE,
                ),
                "on_edit": UiEventSpec(
                    name="on_edit",
                    signal_name="edit",
                    payload_policy=EventPayloadPolicy.FIRST_ARG,
                ),
            }
        ),
        mount_points=frozendict(
            {
                "children": MountPointSpec(
                    name="children",
                    accepted_produced_type=type_ref,
                    sync_method_name="sync_children",
                ),
                "header": MountPointSpec(
                    name="header",
                    accepted_produced_type=type_ref,
                    sync_method_name="sync_header",
                ),
            }
        ),
        default_attach_mount_point_names=("children",),
        lifecycle=UiLifecycleSpec(mount_prop="on_mount", unmount_prop="on_unmount"),
    )
    engine = MountableEngine(
        {"Box": spec},
        connect_event_signal=connect,
        dispose_mountable=dispose,
    )
    return engine, disposed
"""


def test_direct_hooks_conditional_keyed_custom_and_effects() -> None:
    _run_py(
        """
        SOURCE = textwrap.dedent('''
            #@pyrolyze
            from pyrolyze.api import UIElement, call_native, keyed, pyrolyze, pyrolyze_slotted, use_effect, use_memo, use_state, use_unmount
            from pyrolyze.runtime import SlotRuntimeContext

            @pyrolyze_slotted
            def use_toggle(initial: bool, *, ctx: SlotRuntimeContext = None):
                on, set_on = use_state(initial, __pyrolyze_ctx=ctx)
                toggles, set_toggles = use_state(0, __pyrolyze_ctx=ctx)
                def flip():
                    set_on(lambda v: not v)
                    set_toggles(lambda n: n + 1)
                return on, toggles, flip

            def box(**props):
                return UIElement(kind="Box", props=props)

            @pyrolyze
            def CBox(text=""):
                call_native(box)(text=text)

            @pyrolyze
            def app(ctrl):
                show_extra, set_show_extra = use_state(True)
                items, set_items = use_state(["a", "b"])
                on, toggles, flip = use_toggle(False)
                memo_val = use_memo(lambda: f"memo:{len(items)}", deps=(len(items),))
                ctrl["set_show_extra"] = set_show_extra
                ctrl["set_items"] = set_items
                ctrl["flip"] = flip

                if show_extra:
                    extra, set_extra = use_state("X0")
                    ctrl["set_extra"] = set_extra
                else:
                    extra = "hidden"

                use_effect(lambda: ctrl["effects"].append(f"eff:{extra}:{on}:{toggles}") or (lambda: ctrl["cleanups"].append(f"clean:{extra}")), deps=(extra, on, toggles))
                use_unmount(lambda: ctrl["unmounts"].append(f"unmount:{toggles}"))

                with CBox(text=f"root:{extra}:{on}:{toggles}:{memo_val}"):
                    for item in keyed(items, lambda x: x):
                        val, set_val = use_state(f"{item}:0")
                        ctrl.setdefault("item_setters", {})[item] = set_val
                        CBox(text=val)
        ''').lstrip()
        ns = load_transformed_namespace(SOURCE, module_name="direct_hooks_mod")
        engine, disposed = build_fake_engine()
        ctx = DirectRenderContext(engine=engine)
        ctrl = {"effects": [], "cleanups": [], "unmounts": []}
        root_node = ctx.mount(ns["app"], ctrl)
        root_w = root_node.mountable
        assert root_w.text == "root:X0:False:0:memo:2"
        assert [c.text for c in root_w.children] == ["a:0", "b:0"]
        assert ctrl["effects"] == ["eff:X0:False:0"]

        # Custom hook use_toggle updates BOTH internal use_state slots cleanly.
        ctrl["flip"]()
        ctx.run_pending_invalidations()
        assert root_w.text == "root:X0:True:1:memo:2"
        assert ctrl["cleanups"] == ["clean:X0"]
        assert ctrl["effects"][-1] == "eff:X0:True:1"

        # Update keyed-loop item state, then reorder items: state follows its key!
        ctrl["item_setters"]["b"]("b:99")
        ctx.run_pending_invalidations()
        assert [c.text for c in root_w.children] == ["a:0", "b:99"]
        orig_a, orig_b = root_w.children[0], root_w.children[1]
        ctrl["set_items"](["b", "a"])
        ctx.run_pending_invalidations()
        assert [c.text for c in root_w.children] == ["b:99", "a:0"]
        assert root_w.children[0] is orig_b and root_w.children[1] is orig_a

        # Hide conditional hook, then show it again: retired hook resets to initial "X0".
        ctrl["set_extra"]("X1")
        ctx.run_pending_invalidations()
        assert "root:X1:" in root_w.text
        ctrl["set_show_extra"](False)
        ctx.run_pending_invalidations()
        assert "root:hidden:" in root_w.text
        ctrl["set_show_extra"](True)
        ctx.run_pending_invalidations()
        assert "root:X0:" in root_w.text

        # Unmount fires latest use_unmount cleanup and disposes widgets.
        ctx.unmount()
        assert ctrl["unmounts"] == ["unmount:1"]
        assert root_w.disposed
        """,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": "direct"},
    )


def test_direct_nested_keyed_duplicate_key_and_provider_propagation() -> None:
    _run_py(
        """
        SOURCE = textwrap.dedent('''
            #@pyrolyze
            from pyrolyze.api import UIElement, app_context_override, call_native, keyed, pyrolyze, use_app_context, use_state

            THEME_KEY = None

            def box(**props):
                return UIElement(kind="Box", props=props)

            @pyrolyze
            def CBox(text=""):
                call_native(box)(text=text)

            @pyrolyze
            def leaf(log):
                log["leaf_renders"] += 1
                theme = use_app_context(THEME_KEY)
                CBox(text=f"theme:{theme}")

            @pyrolyze
            def middle(static_label, log):
                log["middle_renders"] += 1
                with CBox(text=static_label):
                    leaf(log)

            @pyrolyze
            def nested_app(ctrl, log):
                theme, set_theme = use_state("light")
                teams, set_teams = use_state([("t1", ["m1", "m2"]), ("t2", ["m3"])])
                ctrl["set_theme"] = set_theme
                ctrl["set_teams"] = set_teams
                with app_context_override[THEME_KEY](theme):
                    with CBox(text="container"):
                        middle("static", log)
                        for tname, members in keyed(teams, lambda t: t[0]):
                            for m in keyed(members, lambda x: x):
                                mv, set_mv = use_state(f"{tname}:{m}")
                                ctrl.setdefault("member_setters", {})[(tname, m)] = set_mv
                                CBox(text=mv)
        ''').lstrip()
        theme_key = AppContextKey(debug_name="theme", factory=lambda _h: "default")
        ns = load_transformed_namespace(SOURCE, module_name="direct_prov_mod")
        ns["THEME_KEY"] = theme_key
        engine, _ = build_fake_engine()
        ctx = DirectRenderContext(engine=engine)
        ctrl = {}
        log = {"middle_renders": 0, "leaf_renders": 0}
        root_node = ctx.mount(ns["nested_app"], ctrl, log)
        root_w = root_node.mountable
        assert root_w.children[0].children[0].text == "theme:light"
        assert log["middle_renders"] == 1 and log["leaf_renders"] == 1

        # Changing override notifies leaf even though middle props are unchanged (middle skipped!).
        ctrl["set_theme"]("dark")
        ctx.run_pending_invalidations()
        assert root_w.children[0].children[0].text == "theme:dark"
        assert log["middle_renders"] == 1
        assert log["leaf_renders"] == 2

        # Outer keyed reorder preserves inner keyed state.
        ctrl["member_setters"][("t2", "m3")]("t2:m3:edited")
        ctx.run_pending_invalidations()
        ctrl["set_teams"]([("t2", ["m3"]), ("t1", ["m1", "m2"])])
        ctx.run_pending_invalidations()
        assert [c.text for c in root_w.children[1:]] == ["t2:m3:edited", "t1:m1", "t1:m2"]

        # Duplicate key in keyed loop raises DuplicateKeyError WITHOUT corrupting live UI.
        ctrl["set_teams"]([("dup", ["a"]), ("dup", ["b"])])
        try:
            ctx.run_pending_invalidations()
        except DuplicateKeyError:
            pass
        else:
            raise AssertionError("expected DuplicateKeyError")
        assert [c.text for c in root_w.children[1:]] == ["t2:m3:edited", "t1:m1", "t1:m2"]

        # Recovery works on next update!
        ctrl["set_teams"]([("t1", ["m1"])])
        ctx.run_pending_invalidations()
        assert [c.text for c in root_w.children[1:]] == ["t1:m1"]
        ctx.unmount()
        """,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": "direct"},
    )


def test_direct_error_isolation_fenced_subs_foreign_call_and_raw_cleanup() -> None:
    _run_py(
        """
        class Arr:
            def __init__(self, v: int) -> None:
                self.v = v
            def __eq__(self, other: object) -> object:
                class _Mask:
                    def __bool__(self) -> bool:
                        raise ValueError("ambiguous truth value")
                return _Mask()

        class FakeStore:
            def __init__(self, initial: str) -> None:
                self.value = initial
                self.listeners: list[Callable[[], None]] = []
            def ref(self) -> ExternalStoreRef[str]:
                def subscribe(fn: Callable[[], None]) -> Callable[[], None]:
                    self.listeners.append(fn)
                    return lambda: self.listeners.remove(fn) if fn in self.listeners else None
                return ExternalStoreRef(identity=self, subscribe=subscribe, get=lambda: self.value)
            def set(self, v: str) -> None:
                self.value = v
                for fn in list(self.listeners):
                    fn()

        SOURCE = textwrap.dedent('''
            #@pyrolyze
            from pyrolyze.api import MountKeySelector, MountSelector, UIElement, advertise_mount, call_native, mount, pyrolyze, use_grip, use_state

            HDR_KEY = object()

            def box(**props):
                return UIElement(kind="Box", props=props)

            @pyrolyze
            def CBox(text=""):
                call_native(box)(text=text)

            @pyrolyze
            def probe_child(arr_val, log):
                log["arr_renders"] += 1
                CBox(text=f"arr:{arr_val.v}")

            @pyrolyze
            def root_app(ctrl, s1, s2, log):
                use_second, set_use_second = use_state(False)
                should_fail, set_should_fail = use_state(False)
                arr_val, set_arr_val = use_state(ctrl["arr1"])
                ctrl["set_use_second"] = set_use_second
                ctrl["set_should_fail"] = set_should_fail
                ctrl["set_arr_val"] = set_arr_val

                # Calling a public @pyrolyze wrapper directly MUST raise CallFromNonPyrolyzeContext!
                if ctrl.get("try_foreign_call"):
                    probe_child(arr_val, log)  # normal compiled call OK
                    ctrl["foreign_fn"](arr_val, log)  # indirect plain python call to wrapper -> blocked!

                val = use_grip(s2 if use_second else s1)
                if should_fail:
                    raise RuntimeError("transient body error")

                with CBox(text=f"val:{val}"):
                    advertise_mount(HDR_KEY, MountSelector(kind="named", name="header"))
                    with mount(MountKeySelector(key=HDR_KEY)):
                        CBox(text="in-header")
                    probe_child(arr_val, log)
        ''').lstrip()
        ns = load_transformed_namespace(SOURCE, module_name="direct_safety_mod")
        engine, disposed = build_fake_engine()
        ctx = DirectRenderContext(engine=engine)
        s1 = FakeStore("v1")
        s2 = FakeStore("v2")
        ctrl = {"arr1": Arr(1), "foreign_fn": lambda a, l: ns["probe_child"](a, l)}
        log = {"arr_renders": 0}
        root_node = ctx.mount(ns["root_app"], ctrl, s1, s2, log)
        root_w = root_node.mountable
        assert root_w.text == "val:v1"
        assert len(s1.listeners) == 1 and len(s2.listeners) == 0
        # advertise_mount routed the header child!
        assert len(root_w.named_children.get("header", [])) == 1
        assert root_w.named_children["header"][0].text == "in-header"

        # Array-like prop equality triggers re-render cleanly without ValueError.
        ctrl["set_arr_val"](Arr(2))
        ctx.run_pending_invalidations()
        assert root_w.children[0].text == "arr:2"

        # Fenced subscription delivery: capture s1's listener, rebind to s2, fire stale s1 listener!
        stale_s1_listener = s1.listeners[0]
        ctrl["set_use_second"](True)
        ctx.run_pending_invalidations()
        assert root_w.text == "val:v2"
        assert len(s1.listeners) == 0 and len(s2.listeners) == 1
        stale_s1_listener()
        assert not ctx._dirty_fibers

        # Component-body exception during update keeps old UI live & allows recovery!
        ctrl["set_should_fail"](True)
        try:
            ctx.run_pending_invalidations()
        except RuntimeError as exc:
            assert "transient body error" in str(exc)
        else:
            raise AssertionError("expected RuntimeError")
        assert not ctx._closed and not ctx._retired_on_fault
        assert root_w.text == "val:v2"
        # Recover on next update!
        ctrl["set_should_fail"](False)
        s2.set("v2-recovered")
        ctx.run_pending_invalidations()
        assert root_w.text == "val:v2-recovered"

        # Foreign callback calling public @pyrolyze wrapper raises CallFromNonPyrolyzeContext.
        ctrl["try_foreign_call"] = True
        s2.set("v2-foreign")
        try:
            ctx.run_pending_invalidations()
        except CallFromNonPyrolyzeContext:
            pass
        else:
            raise AssertionError("expected CallFromNonPyrolyzeContext")
        ctrl["try_foreign_call"] = False

        # Flush reentry: state change from inside effect / nested flush schedules cleanly.
        ctx.unmount()
        assert len(s2.listeners) == 0

        # Raw-object acquisition cleanup guard: 2nd event connector raises -> disposed once & clean bookkeeping.
        bad_engine, bad_disposed = build_fake_engine(fail_on_event="on_edit")
        try:
            bad_engine.direct_create_node(
                "Box",
                {"text": "x", "on_click": lambda: None, "on_edit": lambda _v: None},
            )
        except RuntimeError as exc:
            assert "boom connecting on_edit" in str(exc)
        else:
            raise AssertionError("expected RuntimeError from event connector")
        assert len(bad_disposed) == 1
        assert bad_disposed[0].disposed
        assert not bad_engine.has_event_bindings()
        """,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": "direct"},
    )


def test_direct_nested_mount_and_flush_reentry_and_deferred_close() -> None:
    _run_py(
        """
        SOURCE = textwrap.dedent('''
            #@pyrolyze
            from pyrolyze.api import UIElement, call_native, pyrolyze, use_effect, use_state

            def box(**props):
                return UIElement(kind="Box", props=props)

            @pyrolyze
            def inner_app(should_raise):
                if should_raise:
                    raise ValueError("inner boom")
                call_native(box)(text="inner-ok")

            @pyrolyze
            def outer_app(ctrl):
                val, set_val = use_state(0)
                ctrl["set_val"] = set_val

                def on_eff():
                    ctrl["seen"].append(val)
                    if val == 1:
                        # Reentrant flush request + nested mount of failing and healthy Direct roots!
                        nested_engine, nested_disposed = ctrl["build_engine"]()
                        nested_ctx = ctrl["DirectRenderContext"](engine=nested_engine)
                        try:
                            nested_ctx.mount(inner_app, True)
                        except ValueError:
                            pass
                        nested_ctx2 = ctrl["DirectRenderContext"](engine=nested_engine)
                        n = nested_ctx2.mount(inner_app, False)
                        assert n.mountable.text == "inner-ok"
                        nested_ctx2.unmount()
                        set_val(2)
                        ctrl["ctx"].run_pending_invalidations()  # reentrant call defers via _rearm_flush!
                    elif val == 3:
                        # Close during active flush defers cleanly until outermost flush returns.
                        ctrl["ctx"].unmount()

                use_effect(on_eff, deps=(val,))
                call_native(box)(text=f"outer:{val}")
        ''').lstrip()
        ns = load_transformed_namespace(SOURCE, module_name="direct_reentry_mod")
        engine, disposed = build_fake_engine()
        posted = []
        ctx = DirectRenderContext(engine=engine)
        ctx.set_flush_poster(posted.append)
        ctrl = {
            "seen": [],
            "ctx": ctx,
            "build_engine": build_fake_engine,
            "DirectRenderContext": DirectRenderContext,
        }
        root_node = ctx.mount(ns["outer_app"], ctrl)
        assert root_node.mountable.text == "outer:0"
        assert ctrl["seen"] == [0]

        # Trigger val=1 -> effect sets val=2 and calls run_pending_invalidations reentrantly!
        ctrl["set_val"](1)
        while posted:
            posted.pop(0)()
        assert root_node.mountable.text == "outer:2"
        assert ctrl["seen"] == [0, 1, 2]

        # Trigger val=3 -> effect calls unmount() during active flush; retires cleanly once!
        ctrl["set_val"](3)
        while posted:
            posted.pop(0)()
        assert ctx._closed and ctx._retired
        assert root_node.mountable.disposed
        """,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": "direct"},
    )


def test_direct_slotted_memoization_and_inline_lambda_stability() -> None:
    _run_py(
        """
        SOURCE = textwrap.dedent('''
            #@pyrolyze
            from pyrolyze.api import UIElement, call_native, pyrolyze, pyrolyze_slotted, use_state

            def box(**props):
                return UIElement(kind="Box", props=props)

            @pyrolyze
            def CBox(text="", on_click=None):
                call_native(box)(text=text, on_click=on_click)

            @pyrolyze_slotted
            def expensive_helper(x, log):
                log["helper_calls"] += 1
                return f"computed:{x}"

            @pyrolyze
            def child_button(label, on_click, log):
                log["child_renders"] += 1
                CBox(text=label, on_click=on_click)

            @pyrolyze
            def parent_app(ctrl, clicks, log):
                unrelated, set_unrelated = use_state(0)
                key_val, set_key_val = use_state("A")
                ctrl["set_unrelated"] = set_unrelated
                ctrl["set_key_val"] = set_key_val
                derived = expensive_helper(key_val, log)
                with CBox(text=f"{unrelated}:{derived}"):
                    child_button("fixed", lambda: clicks.append(key_val), log)
        ''').lstrip()
        ns = load_transformed_namespace(SOURCE, module_name="direct_slotted_mod")
        engine, _ = build_fake_engine()
        ctx = DirectRenderContext(engine=engine)
        ctrl = {}
        clicks = []
        log = {"helper_calls": 0, "child_renders": 0}
        root_node = ctx.mount(ns["parent_app"], ctrl, clicks, log)
        root_w = root_node.mountable
        assert root_w.text == "0:computed:A"
        assert log["helper_calls"] == 1 and log["child_renders"] == 1

        # Changing unrelated state skips BOTH expensive_helper AND child_button (inline lambda stays stable!).
        ctrl["set_unrelated"](1)
        ctx.run_pending_invalidations()
        assert root_w.text == "1:computed:A"
        assert log["helper_calls"] == 1
        assert log["child_renders"] == 1

        # Changing key_val re-runs helper AND updates child's lambda closure!
        ctrl["set_key_val"]("B")
        ctx.run_pending_invalidations()
        assert root_w.text == "1:computed:B"
        assert log["helper_calls"] == 2
        assert log["child_renders"] == 2
        root_w.children[0].events["on_click"]()
        assert clicks == ["B"]
        ctx.unmount()
        """,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": "direct"},
    )


def test_direct_failed_body_keeps_pending_statement_dirt() -> None:
    # A body that raises during an update must not lose the dirt of the inputs
    # that changed before it raised. A later update caused by another input
    # must still re-run the statements that depend on the earlier change.
    _run_py(
        """
        SOURCE = textwrap.dedent('''
            #@pyrolyze
            from pyrolyze.api import UIElement, call_native, pyrolyze, use_state

            def box(**props):
                return UIElement(kind="Box", props=props)

            @pyrolyze
            def CBox(text=""):
                call_native(box)(text=text)

            @pyrolyze
            def app(ctrl):
                a, set_a = use_state(0)
                b, set_b = use_state(0)
                ctrl["set_a"] = set_a
                ctrl["set_b"] = set_b
                if a == 1 and ctrl["boom"]:
                    raise RuntimeError("transient body error")
                with CBox(text="root"):
                    CBox(text=f"a:{a}")
                    CBox(text=f"b:{b}")
        ''').lstrip()
        ns = load_transformed_namespace(SOURCE, module_name="direct_failed_dirt_mod")
        engine, _ = build_fake_engine()
        ctx = DirectRenderContext(engine=engine)
        ctrl = {"boom": True}
        root_w = ctx.mount(ns["app"], ctrl).mountable
        assert [child.text for child in root_w.children] == ["a:0", "b:0"]

        # The update that changes a fails, so the old UI stays.
        ctrl["set_a"](1)
        try:
            ctx.run_pending_invalidations()
        except RuntimeError as exc:
            assert "transient body error" in str(exc)
        else:
            raise AssertionError("expected RuntimeError")
        assert not ctx._closed and not ctx._retired_on_fault
        assert [child.text for child in root_w.children] == ["a:0", "b:0"]

        # The cause goes away without invalidating anything. An update to b
        # must also show the earlier change to a.
        ctrl["boom"] = False
        ctrl["set_b"](1)
        ctx.run_pending_invalidations()
        assert [child.text for child in root_w.children] == ["a:1", "b:1"], [
            child.text for child in root_w.children
        ]
        ctx.unmount()
        """,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": "direct"},
    )
