"""Exercise authored container mounts against mounted fake widgets."""

import json

import pytest

from tests.test_direct_mode import FAKE_ENGINE_PREAMBLE, _run_py


SOURCE = """
#@pyrolyze
from pyrolyze.api import UIElement, advertise_mount, call_native, default, mount, mount_key, pyrolyze, use_state


def box(**props):
    return UIElement(kind="Box", props=props)


def leaf(**props):
    return UIElement(kind="Leaf", props=props)


@pyrolyze
def Box(text: str) -> None:
    call_native(box)(text=text)


@pyrolyze
def Leaf(text: str) -> None:
    call_native(leaf)(text=text)


@pyrolyze
def heading(control: dict, value: str) -> None:
    control["heading_runs"].append(value)
    if value == "ambiguous":
        Box(text="competing default")
    else:
        Leaf(text=f"heading:{value}")


@pyrolyze
def panel(control: dict) -> None:
    value, set_value = use_state("first")
    control["set_value"] = set_value
    heading(control, value)
    with Box(text=f"panel:{value}"):
        Leaf(text="owned")


@pyrolyze
def app(control: dict) -> None:
    with Box(text="root"):
        with panel(control):
            Leaf(text="caller")
        Leaf(text="tail")
"""


NAMED_SOURCE = SOURCE.split("@pyrolyze\ndef heading", 1)[0] + """
@pyrolyze
def panel() -> None:
    with Box(text="toolbar"):
        with Box(text="actions"):
            advertise_mount("actions", target=default, expose=True)
            Leaf(text="owned action")
    with Box(text="main"):
        advertise_mount("body", target=default, default=True, expose=True)
        Leaf(text="owned body")


@pyrolyze
def app(control: dict) -> None:
    with Box(text="root"):
        with panel():
            Leaf(text="default child")
            with mount(mount_key("actions")):
                Leaf(text="first action")
                Leaf(text="second action")
"""


FORWARDED_SOURCE = SOURCE.split("@pyrolyze\ndef heading", 1)[0] + """
@pyrolyze
def header() -> None:
    with Box(text="header"):
        advertise_mount("actions", target=default, expose=True)
        Leaf(text="owned")


@pyrolyze
def workspace() -> None:
    with header():
        advertise_mount("extra_actions", target=mount_key("actions"), expose=True)
        advertise_mount("main_actions", target=mount_key("actions"), expose=True)
        with mount(mount_key("actions")):
            Leaf(text="inner action")
    with Box(text="body"):
        advertise_mount("body", target=default, default=True, expose=True)


@pyrolyze
def app(control: dict) -> None:
    with Box(text="root"):
        with workspace():
            Leaf(text="default child")
            with mount(mount_key("main_actions")):
                Leaf(text="first outer action")
            with mount(mount_key("extra_actions")):
                Leaf(text="second outer action")
"""


DRIVER = '''
import json
from dataclasses import replace
from pyrolyze.backends.lazy_library import DirectWidgetDescriptor
from pyrolyze.runtime import RenderContext, dirtyof, is_direct_mode
from pyrolyze.runtime.authored_mounts import AUTHORED_MOUNT_ENGINE

engine, disposed = build_fake_engine()
box_spec = engine._spec_for("Box")
leaf_spec = replace(
    box_spec, kind="Leaf", child_policy=ChildPolicy.NONE,
    mount_points=frozendict(), default_attach_mount_point_names=(),
)
engine._mountable_specs["Leaf"] = leaf_spec

ns = load_transformed_namespace(SOURCE, module_name="authored_mount_probe")
for name, spec in (("Box", box_spec), ("Leaf", leaf_spec)):
    ns[name]._pyrolyze_direct_widget = DirectWidgetDescriptor(
        kind=spec.kind, spec=spec, pos_param_names=("text",),
    )

writes = []
original_setattr = FakeWidget.__setattr__


def record_setattr(widget, name, value):
    if name in {"text", "children", "disposed"}:
        writes.append(name)
    original_setattr(widget, name, value)


FakeWidget.__setattr__ = record_setattr
control = {"heading_runs": []}
store = AppContextStore()
store.provide(AUTHORED_MOUNT_ENGINE, engine)
if is_direct_mode():
    context = DirectRenderContext(engine=engine, app_context_store=store)
    node = context.mount(ns["app"], control)
else:
    context = RenderContext(app_context_store=store)
    meta = ns["app"]._pyrolyze_meta
    context.mount(lambda: meta._func(context, dirtyof(), control))
    (element,) = context.committed_ui()
    node = engine.mount(element)


def snapshot(widget):
    return [widget.text, [snapshot(child) for child in widget.children]]


def update(value, *, reject=False):
    control["set_value"](value)
    writes.clear()
    previous = snapshot(node.mountable)
    try:
        context.run_pending_invalidations()
    except ValueError as exc:
        assert reject, str(exc)
        assert "panel [default]" in str(exc)
        assert "authored container default requires exactly one eligible root" in str(exc)
        assert not writes, writes
        assert snapshot(node.mountable) == previous
        if not is_direct_mode():
            (element,) = context.committed_ui()
            assert element.children[0].props["text"] == previous[1][0][0]
        return previous
    assert not reject, "invalid layout was accepted"
    if not is_direct_mode():
        (element,) = context.committed_ui()
        engine.update(node, element)
    return snapshot(node.mountable)


observations = [
    snapshot(node.mountable),
    update("second"),
    update("ambiguous", reject=True),
    update("recovered"),
]
assert control["heading_runs"] == ["first", "second", "ambiguous", "recovered"]
print("PROBE:" + json.dumps(observations))
'''


def _tree(value: str) -> list:
    return [
        "root",
        [
            [f"heading:{value}", []],
            [f"panel:{value}", [["owned", []], ["caller", []]]],
            ["tail", []],
        ],
    ]


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_authored_container_infers_default_and_recovers(mode: str) -> None:
    result = _run_py(
        f"SOURCE = {SOURCE!r}\n" + DRIVER,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": mode},
    )
    [line] = [line for line in result.stdout.splitlines() if line.startswith("PROBE:")]
    assert json.loads(line.removeprefix("PROBE:")) == [
        _tree("first"), _tree("second"), _tree("second"), _tree("recovered"),
    ]


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_authored_container_exposes_nested_and_default_mounts(mode: str) -> None:
    driver = DRIVER.split("def update(", 1)[0] + """
print("PROBE:" + json.dumps(snapshot(node.mountable)))
"""
    result = _run_py(
        f"SOURCE = {NAMED_SOURCE!r}\n" + driver,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": mode},
    )
    [line] = [line for line in result.stdout.splitlines() if line.startswith("PROBE:")]
    assert json.loads(line.removeprefix("PROBE:")) == [
        "root",
        [
            ["toolbar", [["actions", [
                ["first action", []], ["second action", []], ["owned action", []],
            ]]]],
            ["main", [["default child", []], ["owned body", []]]],
        ],
    ]


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_authored_container_forwards_aliases_in_caller_order(mode: str) -> None:
    driver = DRIVER.split("def update(", 1)[0] + """
print("PROBE:" + json.dumps(snapshot(node.mountable)))
"""
    result = _run_py(
        f"SOURCE = {FORWARDED_SOURCE!r}\n" + driver,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": mode},
    )
    [line] = [line for line in result.stdout.splitlines() if line.startswith("PROBE:")]
    assert json.loads(line.removeprefix("PROBE:")) == [
        "root",
        [
            ["header", [
                ["inner action", []], ["first outer action", []],
                ["second outer action", []], ["owned", []],
            ]],
            ["body", [["default child", []]]],
        ],
    ]


COMPONENT_SOURCE = NAMED_SOURCE.replace(
    "@pyrolyze\ndef app",
    '''@pyrolyze
def action(control: dict) -> None:
    count, set_count = use_state(0)
    control["set_count"] = set_count
    Leaf(text=f"action:{count}")


@pyrolyze
def app''',
).replace('Leaf(text="first action")', 'action(control)')


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_routed_component_retains_state(mode: str) -> None:
    driver = DRIVER.split("def update(", 1)[0] + """
control["set_count"](1)
context.run_pending_invalidations()
if not is_direct_mode():
    (element,) = context.committed_ui()
    engine.update(node, element)
print("PROBE:" + json.dumps(snapshot(node.mountable)))
"""
    result = _run_py(
        f"SOURCE = {COMPONENT_SOURCE!r}\n" + driver,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": mode},
    )
    [line] = [line for line in result.stdout.splitlines() if line.startswith("PROBE:")]
    assert json.loads(line.removeprefix("PROBE:"))[1][0] == [
        "toolbar", [["actions", [["action:1", []], ["second action", []], ["owned action", []]]]],
    ]


MOVE_SOURCE = COMPONENT_SOURCE.replace(
    "def panel() -> None:",
    '''def panel(control: dict) -> None:
    move, set_move = use_state(False)
    control["set_move"] = set_move''',
).replace(
    '            advertise_mount("actions", target=default, expose=True)',
    '            if not move:\n                advertise_mount("actions", target=default, expose=True)',
).replace(
    '        advertise_mount("body", target=default, default=True, expose=True)',
    '''        advertise_mount("body", target=default, default=True, expose=True)
        if move:
            advertise_mount("actions", target=default, expose=True)''',
).replace('with panel():', 'with panel(control):')


@pytest.mark.parametrize("mode", ["transactional", "direct"])
@pytest.mark.parametrize("wrap_native", [False, True])
def test_routed_component_keeps_state_when_mount_moves(mode: str, wrap_native: bool) -> None:
    source = MOVE_SOURCE
    if wrap_native:
        source = source.replace(
            "                action(control)",
            '                with Box(text="action frame"):\n                    action(control)',
        )
    driver = DRIVER.split("def update(", 1)[0] + """
def flush():
    context.run_pending_invalidations()
    if not is_direct_mode():
        (element,) = context.committed_ui()
        engine.update(node, element)


control["set_count"](1)
flush()
count_setter = control["set_count"]
control["set_move"](True)
flush()
count_setter(2)
flush()
print("PROBE:" + json.dumps(snapshot(node.mountable)))
"""
    result = _run_py(
        f"SOURCE = {source!r}\n" + driver,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": mode},
    )
    [line] = [line for line in result.stdout.splitlines() if line.startswith("PROBE:")]
    child = ["action:2", []]
    if wrap_native:
        child = ["action frame", [child]]
    assert json.loads(line.removeprefix("PROBE:")) == [
        "root",
        [
            ["toolbar", [["actions", [["owned action", []]]]]],
            ["main", [["default child", []], child, ["second action", []], ["owned body", []]]],
        ],
    ]


SPLIT_SOURCE = COMPONENT_SOURCE.replace(
    '    Leaf(text=f"action:{count}")',
    '''    with mount(mount_key("actions")):
        Leaf(text=f"action:{count}")
    Leaf(text=f"body:{count}")''',
).replace(
    '''            with mount(mount_key("actions")):
                action(control)
                Leaf(text="second action")''',
    '''            action(control)''',
)


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_caller_component_routes_two_outputs_with_one_state(mode: str) -> None:
    driver = DRIVER.split("def update(", 1)[0] + """
control["set_count"](3)
context.run_pending_invalidations()
if not is_direct_mode():
    (element,) = context.committed_ui()
    engine.update(node, element)
print("PROBE:" + json.dumps(snapshot(node.mountable)))
"""
    result = _run_py(
        f"SOURCE = {SPLIT_SOURCE!r}\n" + driver,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": mode},
    )
    [line] = [line for line in result.stdout.splitlines() if line.startswith("PROBE:")]
    assert json.loads(line.removeprefix("PROBE:"))[1] == [
        ["toolbar", [["actions", [["action:3", []], ["owned action", []]]]]],
        ["main", [["default child", []], ["body:3", []], ["owned body", []]]],
    ]


CONSTRAINT_SOURCE = SOURCE.split("@pyrolyze\ndef heading", 1)[0] + """
@pyrolyze
def panel(control: dict) -> None:
    value, set_value = use_state(False)
    control["set_value"] = set_value
    Box(text="first")
    if value:
        Leaf(text="second")


@pyrolyze
def app(control: dict) -> None:
    with panel(control):
        pass
"""


@pytest.mark.parametrize("mode", ["transactional", "direct"])
@pytest.mark.parametrize("application_root", [True, False])
def test_authored_candidate_preserves_previous_placement_on_capacity_failure(
    mode: str, application_root: bool
) -> None:
    source = CONSTRAINT_SOURCE
    driver = DRIVER.split("def update(", 1)[0]
    driver = driver.replace(
        'from pyrolyze.runtime.authored_mounts import AUTHORED_MOUNT_ENGINE',
        'from pyrolyze.runtime.authored_mounts import AUTHORED_MOUNT_ENGINE, AUTHORED_MOUNT_ROOT_LIMIT',
    )
    if application_root:
        driver = driver.replace(
            'store.provide(AUTHORED_MOUNT_ENGINE, engine)',
            'store.provide(AUTHORED_MOUNT_ENGINE, engine)\nstore.provide(AUTHORED_MOUNT_ROOT_LIMIT, 1)',
        )
        error_text = "application host requires 1 root widget"
    else:
        source = source.replace(
            '''    with panel(control):
        pass''',
            '''    with Box(text="root"):
        with panel(control):
            pass''',
        )
        driver = driver.replace(
            'box_spec = engine._spec_for("Box")',
            '''box_spec = engine._mountable_specs["Box"]
box_spec = replace(box_spec, mount_points=frozendict({
    **box_spec.mount_points,
    "children": replace(box_spec.mount_points["children"], max_children=1),
}))
engine._mountable_specs["Box"] = box_spec''',
        )
        error_text = "max_children=1"
    driver += f"""
previous = snapshot(node.mountable)
control["set_value"](True)
writes.clear()
try:
    context.run_pending_invalidations()
except ValueError as error:
    assert "panel" in str(error)
    assert {error_text!r} in str(error), str(error)
else:
    raise AssertionError("invalid roots were accepted")
assert not writes, writes
assert snapshot(node.mountable) == previous
control["set_value"](False)
context.run_pending_invalidations()
if not is_direct_mode():
    (element,) = context.committed_ui()
    engine.update(node, element)
assert snapshot(node.mountable) == previous
"""
    _run_py(
        f"SOURCE = {source!r}\n" + driver,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": mode},
    )


SWAP_SOURCE = SOURCE.split("@pyrolyze\ndef heading", 1)[0] + """
@pyrolyze
def panel() -> None:
    with Box(text="left"):
        advertise_mount("left", target=default, expose=True)
    with Box(text="right"):
        advertise_mount("right", target=default, expose=True)


@pyrolyze
def item(control: dict, name: str, initial: str) -> None:
    key, set_key = use_state(initial)
    control[name] = set_key
    with mount(mount_key(key)):
        Leaf(text=name)


@pyrolyze
def app(control: dict) -> None:
    with Box(text="root"):
        with panel():
            item(control, "a", "left")
            item(control, "b", "right")
"""


@pytest.mark.parametrize("mode", ["transactional", "direct"])
@pytest.mark.parametrize("reverse", [True, False])
def test_authored_candidate_swaps_two_pending_caller_routes(mode: str, reverse: bool) -> None:
    driver = DRIVER.split("def update(", 1)[0].replace(
        'box_spec = engine._spec_for("Box")',
        '''box_spec = engine._spec_for("Box")
host_spec = replace(box_spec, kind="Host", mount_points=frozendict({
    **box_spec.mount_points,
    "children": replace(box_spec.mount_points["children"], max_children=1),
}))
engine._mountable_specs["Host"] = host_spec''',
    ).replace(
        '(("Box", box_spec), ("Leaf", leaf_spec))',
        '(("Box", box_spec), ("Leaf", leaf_spec), ("Host", host_spec))',
    )
    source = SWAP_SOURCE.replace(
        '@pyrolyze\ndef panel',
        '''def host(**props):
    return UIElement(kind="Host", props=props)


@pyrolyze
def Host(text: str) -> None:
    call_native(host)(text=text)


@pyrolyze
def panel''',
    ).replace('with Box(text="left"):', 'with Host(text="left"):').replace(
        'with Box(text="right"):', 'with Host(text="right"):',
    )
    driver += f"""
def flush():
    context.run_pending_invalidations()
    if not is_direct_mode():
        (element,) = context.committed_ui()
        engine.update(node, element)


updates = [("a", "right"), ("b", "left")]
for item, destination in reversed(updates) if {reverse!r} else updates:
    control[item](destination)
flush()
print("PROBE:" + json.dumps(snapshot(node.mountable)))
"""
    result = _run_py(
        f"SOURCE = {source!r}\n" + driver,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": mode},
    )
    [line] = [line for line in result.stdout.splitlines() if line.startswith("PROBE:")]
    assert json.loads(line.removeprefix("PROBE:")) == [
        "root", [["left", [["b", []]]], ["right", [["a", []]]]],
    ]


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_invalid_enclosing_update_does_not_patch_parent(mode: str) -> None:
    source = CONSTRAINT_SOURCE.replace(
        '''def panel(control: dict) -> None:
    value, set_value = use_state(False)
    control["set_value"] = set_value''',
        '''def panel(value: bool) -> None:''',
    ).replace(
        '''    with panel(control):
        pass''',
        '''    value, set_value = use_state(False)
    control["set_value"] = set_value
    with Box(text=f"root:{value}"):
        with panel(value):
            pass''',
    )
    driver = DRIVER.split("def update(", 1)[0].replace(
        'box_spec = engine._spec_for("Box")',
        '''box_spec = engine._mountable_specs["Box"]
box_spec = replace(box_spec, mount_points=frozendict({
    **box_spec.mount_points,
    "children": replace(box_spec.mount_points["children"], max_children=1),
}))
engine._mountable_specs["Box"] = box_spec''',
    )
    driver += """
control["set_value"](True)
writes.clear()
try:
    context.run_pending_invalidations()
except ValueError as error:
    assert "panel" in str(error) and "max_children=1" in str(error)
else:
    raise AssertionError("too many children were admitted")
assert not writes, writes
assert snapshot(node.mountable) == ["root:False", [["first", []]]]
"""
    _run_py(
        f"SOURCE = {source!r}\n" + driver,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": mode},
    )


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_authored_siblings_share_one_enclosing_capacity_check(mode: str) -> None:
    source = CONSTRAINT_SOURCE.replace(
        '''def panel(control: dict) -> None:
    value, set_value = use_state(False)
    control["set_value"] = set_value
    Box(text="first")
    if value:
        Leaf(text="second")''',
        '''def panel(control: dict, name: str, expanded: bool) -> None:
    value, set_value = use_state(expanded)
    control[name] = set_value
    Box(text=name)
    if value:
        Leaf(text=name + ":extra")''',
    ).replace(
        '''    with panel(control):
        pass''',
        '''    with Box(text="root"):
        with panel(control, "left", False):
            pass
        with panel(control, "right", True):
            pass''',
    )
    driver = DRIVER.split("def update(", 1)[0].replace(
        'box_spec = engine._spec_for("Box")',
        '''box_spec = engine._mountable_specs["Box"]
box_spec = replace(box_spec, mount_points=frozendict({
    **box_spec.mount_points,
    "children": replace(box_spec.mount_points["children"], max_children=3),
}))
engine._mountable_specs["Box"] = box_spec''',
    )
    driver += """
control["left"](True)
control["right"](False)
context.run_pending_invalidations()
if not is_direct_mode():
    (element,) = context.committed_ui()
    engine.update(node, element)
assert snapshot(node.mountable) == ["root", [["left", []], ["left:extra", []], ["right", []]]]
"""
    _run_py(
        f"SOURCE = {source!r}\n" + driver,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": mode},
    )


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_exposed_mount_of_child_invocation_is_private_without_forward(mode: str) -> None:
    source = FORWARDED_SOURCE.split("@pyrolyze\ndef workspace", 1)[0] + """
@pyrolyze
def workspace() -> None:
    with header():
        pass


@pyrolyze
def app(control: dict) -> None:
    with Box(text="root"):
        with workspace():
            with mount(mount_key("actions")):
                Leaf(text="outside")
"""
    driver = DRIVER.split("if is_direct_mode():", 1)[0] + """
try:
    if is_direct_mode():
        context = DirectRenderContext(engine=engine, app_context_store=store)
        context.mount(ns["app"], control)
    else:
        context = RenderContext(app_context_store=store)
        context.mount(lambda: ns["app"]._pyrolyze_meta._func(context, dirtyof(), control))
except ValueError as error:
    assert "workspace" in str(error) and "actions" in str(error)
else:
    raise AssertionError("a nested component's private key was visible")
"""
    _run_py(
        f"SOURCE = {source!r}\n" + driver,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": mode},
    )


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_broken_forward_keeps_its_priority_over_a_fallback(mode: str) -> None:
    source = FORWARDED_SOURCE.replace(
        '''def header() -> None:
    with Box(text="header"):
        advertise_mount("actions", target=default, expose=True)''',
        '''def header(control: dict) -> None:
    shown, set_shown = use_state(True)
    control["set_shown"] = set_shown
    with Box(text="header"):
        if shown:
            advertise_mount("actions", target=default, expose=True)''',
    ).replace(
        '''def workspace() -> None:
    with header():''',
        '''def workspace(control: dict) -> None:
    with header(control):''',
    ).replace(
        '''        with mount(mount_key("actions")):
            Leaf(text="inner action")
''',
        '',
    ).replace(
        '''        with workspace():''',
        '''        with workspace(control):''',
    ).replace('with mount(mount_key("main_actions")):', 'with mount(mount_key("main_actions"), default):')
    driver = DRIVER.split("def update(", 1)[0] + """
previous = snapshot(node.mountable)
control["set_shown"](False)
writes.clear()
try:
    context.run_pending_invalidations()
except ValueError as error:
    assert "workspace" in str(error) and "main_actions" in str(error)
    assert "no forwarded destination" in str(error)
else:
    raise AssertionError("a broken forwarding declaration was skipped")
assert not writes, writes
assert snapshot(node.mountable) == previous
control["set_shown"](True)
context.run_pending_invalidations()
if not is_direct_mode():
    (element,) = context.committed_ui()
    engine.update(node, element)
assert snapshot(node.mountable) == previous
"""
    _run_py(
        f"SOURCE = {source!r}\n" + driver,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": mode},
    )


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_legacy_single_root_body_can_advertise_a_native_local_mount(mode: str) -> None:
    source = SOURCE.split("@pyrolyze\ndef heading", 1)[0] + """
@pyrolyze
def panel() -> None:
    with Box(text="panel"):
        Leaf(text="owned")


@pyrolyze
def app(control: dict) -> None:
    with Box(text="root"):
        with panel():
            with mount(mount_key("local")):
                Leaf(text="first")
            Leaf(text="before anchor")
            advertise_mount("local", target=default)
            Leaf(text="after anchor")
            with mount(mount_key("local")):
                Leaf(text="second")
"""
    driver = DRIVER.split("def update(", 1)[0] + """
assert snapshot(node.mountable) == [
    "root", [["panel", [
        ["owned", []], ["before anchor", []], ["first", []], ["second", []], ["after anchor", []],
    ]]],
]
"""
    _run_py(
        f"SOURCE = {source!r}\n" + driver,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": mode},
    )


def test_direct_native_render_skips_authored_sync_deferral() -> None:
    source = SOURCE.split("@pyrolyze\ndef heading", 1)[0] + """
@pyrolyze
def app(control: dict) -> None:
    value, set_value = use_state("first")
    control["set_value"] = set_value
    with Box(text="root"):
        Leaf(text=value)
"""
    driver = DRIVER.split("if is_direct_mode():", 1)[0] + """
def unexpected_deferral(self, hosts):
    raise AssertionError("a native-only render entered authored sync deferral")

DirectRenderContext._defer_native_syncs = unexpected_deferral
context = DirectRenderContext(engine=engine, app_context_store=store)
node = context.mount(ns["app"], control)
control["set_value"]("second")
context.run_pending_invalidations()
assert node.mountable.children[0].text == "second"
"""
    _run_py(
        f"SOURCE = {source!r}\n" + driver,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": "direct"},
    )
