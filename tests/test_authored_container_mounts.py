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


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_routed_native_replacement_unmounts_old_widget_before_mount(mode: str) -> None:
    prelude = SOURCE.split("@pyrolyze\ndef heading", 1)[0]
    source = MOVE_SOURCE.removeprefix(prelude).replace(
        '    Leaf(text=f"action:{count}")',
        '''    def attach(widget):
        control["widget"] = widget
        control.setdefault("lifecycle", []).append(("mount", widget))

    def detach(widget):
        control["widget"] = None
        control["lifecycle"].append(("unmount", widget))

    call_native(leaf)(text=f"action:{count}", on_mount=attach, on_unmount=detach)''',
    )
    _run_placement_regression(mode, source, FLUSH + """
old_widget = control["widget"]
control["set_move"](True)
flush()
replacement = node.mountable.children[1].children[1]
assert replacement is not old_widget
assert control["lifecycle"] == [
    ("mount", old_widget), ("unmount", old_widget), ("mount", replacement),
], [event for event, _ in control["lifecycle"]]
assert control["widget"] is replacement
assert old_widget.disposed
""")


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


def _run_placement_regression(mode: str, source: str, script: str, driver=None) -> None:
    prelude = SOURCE.split("@pyrolyze\ndef heading", 1)[0].replace(
        "default, mount,", "MountSelector, default, keyed, mount, no_emit, use_effect,"
    )
    if driver is None:
        driver = DRIVER.split("def update(", 1)[0]
    _run_py(
        f"SOURCE = {(prelude + source)!r}\n" + driver + script,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": mode},
    )


FLUSH = '''
def flush():
    context.run_pending_invalidations()
    if not is_direct_mode():
        (element,) = context.committed_ui()
        engine.update(node, element)
'''


ROUTED_NATIVE_SOURCE = """
@pyrolyze
def wrapper() -> None:
    Box(text="outer")


@pyrolyze
def pane() -> None:
    with Box(text="pane"):
        advertise_mount("inside", target=default, expose=True)
        Leaf(text="owned")


@pyrolyze
def surface() -> None:
    with wrapper():
        with Box(text="routed"):
            advertise_mount("local", target=default)
            with pane():
                advertise_mount("page", target=mount_key("inside"), expose=True)


@pyrolyze
def app(control: dict) -> None:
    value, change = use_state("initial")
    control["change"] = change
    with surface():
        with mount(mount_key("page")):
            Leaf(text=value)
"""


@pytest.mark.parametrize("mode", ["transactional", "direct"])
@pytest.mark.parametrize("component_root", [False, True])
def test_forward_through_routed_native_child(mode: str, component_root: bool) -> None:
    source = ROUTED_NATIVE_SOURCE
    if component_root:
        source = source.replace(
            '    Box(text="outer")',
            '    host()\n\n\n@pyrolyze\ndef host() -> None:\n    Box(text="outer")',
        )
    _run_placement_regression(mode, source, FLUSH + """
def expected(value):
    pane = ["pane", [[value, []], ["owned", []]]]
    return ["outer", [["routed", [pane]]]]


assert snapshot(node.mountable) == expected("initial")
child = node.mountable.children[0].children[0].children[0]
control["change"]("updated")
flush()
assert snapshot(node.mountable) == expected("updated")
assert node.mountable.children[0].children[0].children[0] is child
""")


@pytest.mark.parametrize("mode", ["transactional", "direct"])
@pytest.mark.parametrize("key", ["inside", "local"])
def test_routed_native_child_keeps_sealed_and_local_keys_private(mode: str, key: str) -> None:
    source = ROUTED_NATIVE_SOURCE.replace('mount_key("page")', f'mount_key("{key}"), default')
    _run_placement_regression(mode, source, """
# The private key must miss and fall back to the outer root.
pane = ["pane", [["owned", []]]]
assert snapshot(node.mountable) == ["outer", [["routed", [pane]], ["initial", []]]]
""")


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_explicit_surface_seals_a_routed_caller_subtree(mode: str) -> None:
    source = ROUTED_NATIVE_SOURCE.replace(
        '    Box(text="outer")',
        '    with Box(text="outer"):\n'
        '        advertise_mount("content", target=default, default=True, expose=True)',
    ).replace('mount_key("page")', 'mount_key("page"), default')
    _run_placement_regression(mode, source, """
# A subtree attached to a public mount cannot expand the recipient's surface.
pane = ["pane", [["owned", []]]]
assert snapshot(node.mountable) == ["outer", [["routed", [pane]], ["initial", []]]]
""")


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_authored_roots_keep_native_call_order_and_caller_provenance(mode: str) -> None:
    _run_placement_regression(mode, '''
@pyrolyze
def panel() -> None:
    Leaf(text="A")
    call_native(leaf)(text="B")
    with Box(text="C"):
        advertise_mount("body", target=default, default=True, expose=True)


@pyrolyze
def app(control: dict) -> None:
    with Box(text="root"):
        with panel():
            call_native(leaf)(text="caller")
''', '''
assert snapshot(node.mountable) == ["root", [["A", []], ["B", []], ["C", [["caller", []]]]]]
''')


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_only_structural_scopes_contributing_roots_are_rejected(mode: str) -> None:
    _run_placement_regression(mode, '''
@pyrolyze
def panel(control: dict) -> None:
    items, set_items = use_state(())
    control["set_items"] = set_items
    Leaf(text="first")
    for item in keyed(items, key=lambda item: item):
        Leaf(text=item)
    Leaf(text="second")


@pyrolyze
def app(control: dict) -> None:
    with Box(text="root"):
        with panel(control):
            pass
''', FLUSH + '''
original = snapshot(node.mountable)
assert original == ["root", [["first", []], ["second", []]]]
control["set_items"](("illegal",))
writes.clear()
try:
    flush()
except (RuntimeError, ValueError):
    assert writes == []
else:
    raise AssertionError("structural root was admitted")
control["set_items"](())
flush()
assert snapshot(node.mountable) == original
''')


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_routed_native_factory_keeps_its_widget_subtree(mode: str) -> None:
    _run_placement_regression(mode, '''
def caller_tree(phase):
    return UIElement("Box", {"text": "caller"}, children=(
        UIElement("Box", {"text": "inner"}, children=(leaf(text=f"value:{phase}"),)),
    ))


@pyrolyze
def panel() -> None:
    with Box(text="panel"):
        advertise_mount("body", target=default, default=True, expose=True)


@pyrolyze
def app(control: dict) -> None:
    phase, set_phase = use_state(0)
    control["set_phase"] = set_phase
    with Box(text="root"):
        with panel():
            call_native(caller_tree)(phase)
''', FLUSH + '''
assert snapshot(node.mountable) == ["root", [["panel", [["caller", [["inner", [["value:0", []]]]]]]]]]
label = node.mountable.children[0].children[0].children[0].children[0]
control["set_phase"](1)
flush()
assert snapshot(node.mountable) == ["root", [["panel", [["caller", [["inner", [["value:1", []]]]]]]]]]
assert node.mountable.children[0].children[0].children[0].children[0] is label
''')


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_empty_mount_directives_do_not_contribute_authored_roots(mode: str) -> None:
    _run_placement_regression(mode, '''
@pyrolyze
def placeholder(show_child: bool) -> None:
    with mount(default):
        with mount(mount_key("unused")):
            if show_child:
                Leaf(text="ineligible root")


@pyrolyze
def panel(control: dict) -> None:
    phase, set_phase = use_state(0)
    control["set_phase"] = set_phase
    Leaf(text=f"first:{phase}")
    with mount(default):
        pass
    with mount(no_emit):
        pass
    placeholder(phase == 1)
    Leaf(text="second")


@pyrolyze
def app(control: dict) -> None:
    with Box(text="root"):
        with panel(control):
            pass
''', FLUSH + '''
original = snapshot(node.mountable)
assert original == ["root", [["first:0", []], ["second", []]]]
control["set_phase"](1)
writes.clear()
try:
    flush()
except (RuntimeError, ValueError) as error:
    assert "root" in str(error)
else:
    raise AssertionError("a mount directive contributed a native root")
assert writes == []
assert snapshot(node.mountable) == original
control["set_phase"](2)
flush()
assert snapshot(node.mountable) == ["root", [["first:2", []], ["second", []]]]
''')


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_public_and_local_keys_have_distinct_scopes_on_one_host(mode: str) -> None:
    _run_placement_regression(mode, '''
@pyrolyze
def panel(control: dict) -> None:
    public, set_public = use_state(True)
    control["set_public"] = set_public
    with Box(text="panel"):
        advertise_mount("same", target=default)
        Leaf(text="between anchors")
        if public:
            advertise_mount("same", target=default, expose=True)


@pyrolyze
def app(control: dict) -> None:
    with Box(text="root"):
        with panel(control):
            with mount(mount_key("same")):
                Leaf(text="caller")
''', FLUSH + '''
assert snapshot(node.mountable)[1][0][1] == [["between anchors", []], ["caller", []]]
control["set_public"](False)
flush()
assert snapshot(node.mountable)[1][0][1] == [["caller", []], ["between anchors", []]]
''')


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_last_exposure_removal_still_validates_accepted_route(mode: str) -> None:
    driver = DRIVER.split("def update(", 1)[0].replace(
        'box_spec = engine._spec_for("Box")',
        '''box_spec = engine._mountable_specs["Box"]
box_spec = replace(box_spec, default_attach_mount_point_names=())
engine._mountable_specs["Box"] = box_spec''',
    )
    _run_placement_regression(mode, '''
@pyrolyze
def panel(control: dict) -> None:
    phase, set_phase = use_state(0)
    control["set_phase"] = set_phase
    with Box(text=f"panel:{phase}"):
        if phase != 1:
            advertise_mount("body", target=MountSelector.named("children"), default=True, expose=True)


@pyrolyze
def app(control: dict) -> None:
    with panel(control):
        Leaf(text="caller")
''', '''
previous = snapshot(node.mountable)
control["set_phase"](1)
writes.clear()
try:
    context.run_pending_invalidations()
except ValueError as error:
    assert "panel" in str(error) and "default" in str(error)
else:
    raise AssertionError("an invalid fallback was published")
assert writes == []
assert snapshot(node.mountable) == previous
if not is_direct_mode():
    (element,) = context.committed_ui()
    assert element.props["text"] == "panel:0"
control["set_phase"](2)
''' + FLUSH + '''
flush()
assert snapshot(node.mountable) == ["panel:2", [["caller", []]]]
''', driver=driver)


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_nested_boundary_checks_application_root_before_writes(mode: str) -> None:
    driver = DRIVER.split("def update(", 1)[0].replace(
        "store.provide(AUTHORED_MOUNT_ENGINE, engine)",
        "from pyrolyze.runtime.authored_mounts import AUTHORED_MOUNT_ROOT_LIMIT\n"
        "store.provide(AUTHORED_MOUNT_ENGINE, engine)\n"
        "store.provide(AUTHORED_MOUNT_ROOT_LIMIT, 1)",
    )
    _run_placement_regression(mode, '''
@pyrolyze
def panel(phase: int) -> None:
    Box(text=f"panel:{phase}")
    if phase == 1:
        Leaf(text="extra")


@pyrolyze
def wrapper(control: dict) -> None:
    phase, set_phase = use_state(0)
    control["set_phase"] = set_phase
    with panel(phase):
        pass


@pyrolyze
def app(control: dict) -> None:
    wrapper(control)
''', FLUSH + '''
control["set_phase"](1)
writes.clear()
try:
    flush()
except ValueError as error:
    assert "root widget" in str(error)
else:
    raise AssertionError("an invalid app root was accepted")
assert writes == []
assert snapshot(node.mountable) == ["panel:0", []]
control["set_phase"](2)
flush()
assert snapshot(node.mountable) == ["panel:2", []]
''', driver=driver)


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_legacy_body_state_survives_first_public_route(mode: str) -> None:
    _run_placement_regression(mode, '''
@pyrolyze
def panel(control: dict) -> None:
    public, set_public = use_state(False)
    control["set_public"] = set_public
    Box(text="old")
    if public:
        with Box(text="new"):
            advertise_mount("body", target=default, default=True, expose=True)


@pyrolyze
def action(control: dict) -> None:
    count, set_count = use_state(0)
    control["set_count"] = set_count

    def effect():
        control.setdefault("effects", []).append("mount")
        return lambda: control["effects"].append("cleanup")

    use_effect(effect, deps=())
    Leaf(text=f"value:{count}")


@pyrolyze
def app(control: dict) -> None:
    with Box(text="root"):
        with panel(control):
            action(control)
''', FLUSH + '''
setter = control["set_count"]
setter(7)
flush()
assert snapshot(node.mountable) == ["root", [["old", [["value:7", []]]]]]
control["set_public"](True)
flush()
setter(8)
flush()
assert snapshot(node.mountable) == ["root", [["old", []], ["new", [["value:8", []]]]]]
assert control["effects"] == ["mount"]
context.unmount()
assert control["effects"] == ["mount", "cleanup"]
''')


@pytest.mark.parametrize("mode", ["transactional", "direct"])
@pytest.mark.parametrize("shape", ["inline", "wrapped", "introduced"])
def test_missing_planner_preserves_enclosing_native_props(mode: str, shape: str) -> None:
    driver = DRIVER.split("def update(", 1)[0].replace("store.provide(AUTHORED_MOUNT_ENGINE, engine)", "")
    _run_placement_regression(mode, f'''
@pyrolyze
def panel(phase: int, control: dict) -> None:
    control["panel_runs"].append(phase)
    label, set_label = use_state("panel")
    control["set_label"] = set_label
    with Box(text=label):
        advertise_mount("local", target=default)
    if phase == 1:
        Leaf(text="extra")


@pyrolyze
def caller(phase: int) -> None:
    Leaf(text=f"caller:{{phase}}")


@pyrolyze
def wrapper(phase: int, control: dict) -> None:
    if phase == 0 and {shape == "introduced"!r}:
        Leaf(text="ordinary")
    else:
        with panel(phase, control):
            with mount(mount_key("local")):
                caller(phase)


@pyrolyze
def outer_wrapper(phase: int, control: dict) -> None:
    with Box(text="wrapper"):
        wrapper(phase, control)


@pyrolyze
def app(control: dict) -> None:
    phase, set_phase = use_state(0)
    control["set_phase"] = set_phase
    with Box(text=f"root:{{phase}}"):
        if {shape == "inline"!r}:
            with panel(phase, control):
                with mount(mount_key("local")):
                    caller(phase)
        else:
            outer_wrapper(phase, control)
''', FLUSH + f'''
panel = ["panel", [["caller:0", []]]]
previous = ["ordinary", []] if {shape == "introduced"!r} else panel
original = [previous] if {shape == "inline"!r} else [["wrapper", [previous]]]
assert snapshot(node.mountable) == ["root:0", original]
control["set_phase"](1)
writes.clear()
try:
    flush()
except RuntimeError as error:
    assert "mount planning" in str(error)
else:
    raise AssertionError("an unsupported mount was accepted")
assert writes == []
assert snapshot(node.mountable) == ["root:0", original]
control["set_phase"](2)
flush()
panel = ["panel", [["caller:2", []]]]
result = [panel] if {shape == "inline"!r} else [["wrapper", [panel]]]
assert snapshot(node.mountable) == ["root:2", result]
assert control["panel_runs"] == ({[1, 2] if shape == "introduced" else [0, 1, 2]!r})
control["set_label"]("panel updated")
flush()
panel[0] = "panel updated"
assert snapshot(node.mountable) == ["root:2", result]
''', driver=driver.replace('"heading_runs": []', '"heading_runs": [], "panel_runs": []'))


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_missing_planner_checks_retained_context_subscriber_before_native_writes(mode: str) -> None:
    driver = DRIVER.split("def update(", 1)[0].replace(
        "store.provide(AUTHORED_MOUNT_ENGINE, engine)", ""
    ).replace('"heading_runs": []', '"heading_runs": [], "panel_runs": []')
    prelude = SOURCE.split("@pyrolyze\ndef heading", 1)[0].replace(
        "from pyrolyze.api import UIElement",
        "from pyrolyze.runtime import AppContextKey\n"
        "from pyrolyze.api import app_context_override, use_app_context, UIElement",
    )
    source = prelude + '''
PHASE = AppContextKey(debug_name="phase", factory=lambda _host: 0)


@pyrolyze
def panel(control: dict) -> None:
    phase = use_app_context(PHASE)
    control["panel_runs"].append(phase)
    with Box(text=f"panel:{phase}"):
        advertise_mount("local", target=default)
    if phase == 1:
        Leaf(text="unsupported")


@pyrolyze
def wrapper(control: dict) -> None:
    with panel(control):
        with mount(mount_key("local")):
            Leaf(text="caller")


@pyrolyze
def app(control: dict) -> None:
    phase, set_phase = use_state(0)
    control["set_phase"] = set_phase
    with Box(text=f"root:{phase}"):
        with app_context_override[PHASE](phase):
            wrapper(control)
'''
    script = FLUSH + '''
original = snapshot(node.mountable)
assert original == ["root:0", [["panel:0", [["caller", []]]]]]
control["panel_runs"].clear()
control["set_phase"](1)
writes.clear()
try:
    flush()
except RuntimeError as error:
    assert "mount planning" in str(error)
else:
    raise AssertionError("unsupported placement was accepted")
assert writes == []
assert snapshot(node.mountable) == original
if is_direct_mode():
    assert control["panel_runs"] == [1], control["panel_runs"]
control["set_phase"](2)
flush()
assert snapshot(node.mountable) == ["root:2", [["panel:2", [["caller", []]]]]]
if is_direct_mode():
    assert control["panel_runs"] == [1, 2], control["panel_runs"]
'''
    _run_py(
        f"SOURCE = {source!r}\n" + driver + script,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": mode},
    )


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_strict_host_rejects_removing_accepted_authored_root_before_cleanup(mode: str) -> None:
    driver = DRIVER.split("def update(", 1)[0].replace(
        "store.provide(AUTHORED_MOUNT_ENGINE, engine)",
        "from pyrolyze.runtime.authored_mounts import AUTHORED_MOUNT_ROOT_LIMIT\n"
        "store.provide(AUTHORED_MOUNT_ENGINE, engine)\n"
        "store.provide(AUTHORED_MOUNT_ROOT_LIMIT, 1)",
    ).replace('"heading_runs": []', '"events": []')
    _run_placement_regression(mode, '''
def observe(events):
    events.append("mounted")
    return lambda: events.append("unmounted")


@pyrolyze
def panel(control: dict, phase: int) -> None:
    use_effect(lambda: observe(control["events"]), deps=())
    with Box(text=f"root:{phase}"):
        advertise_mount("body", target=default, expose=True)


@pyrolyze
def wrapper(control: dict) -> None:
    phase, set_phase = use_state(0)
    control["set_phase"] = set_phase
    if phase != 1:
        with panel(control, phase):
            pass


@pyrolyze
def app(control: dict) -> None:
    wrapper(control)
''', FLUSH + '''
widget = node.mountable
control["set_phase"](1)
writes.clear()
try:
    flush()
except ValueError as error:
    assert "received 0" in str(error)
else:
    raise AssertionError("strict host accepted empty authored projection")
assert writes == []
assert control["events"] == ["mounted"]
control["set_phase"](2)
flush()
assert snapshot(widget) == ["root:2", []]
context.unmount()
assert control["events"] == ["mounted", "unmounted"]
''', driver=driver)


@pytest.mark.parametrize("mode", ["transactional", "direct"])
@pytest.mark.parametrize("reverse", [True, False])
def test_application_root_swap_holds_external_input_and_keeps_independent_work(
    mode: str, reverse: bool,
) -> None:
    prelude = SOURCE.split("@pyrolyze\ndef heading", 1)[0].replace(
        "from pyrolyze.api import UIElement",
        "from pyrolyze.runtime import ExternalStoreRef\n"
        "from pyrolyze.api import UIElement, use_grip, use_effect",
    )
    source = prelude + '''
class Feed:
    def __init__(self):
        self.value = True
        self.listeners = []

    def ref(self):
        def subscribe(callback):
            self.listeners.append(callback)
            return lambda: self.listeners.remove(callback)
        return ExternalStoreRef(identity=self, subscribe=subscribe, get=lambda: self.value)

    def publish(self, value):
        self.value = value
        for callback in tuple(self.listeners):
            callback()


@pyrolyze
def panel(label: str) -> None:
    with Box(text=label):
        advertise_mount("body", target=default, expose=True)


@pyrolyze
def outgoing(control: dict) -> None:
    shown = use_grip(control["feed"])
    if shown:
        with panel("old"):
            pass


@pyrolyze
def incoming(control: dict) -> None:
    shown, set_shown = use_state(False)
    control["show"] = set_shown
    if shown:
        if control.pop("late", False):
            control["feed"].publish(True)
        with panel("new"):
            pass


@pyrolyze
def independent(control: dict) -> None:
    count, count_to = use_state(0)
    control["count"] = count_to
    use_effect(lambda: control["events"].append(count), deps=(count,))


@pyrolyze
def app(control: dict) -> None:
    outgoing(control)
    incoming(control)
    independent(control)
'''
    driver = DRIVER.split("def update(", 1)[0].replace(
        "store.provide(AUTHORED_MOUNT_ENGINE, engine)",
        "from pyrolyze.runtime.authored_mounts import AUTHORED_MOUNT_ROOT_LIMIT\n"
        "store.provide(AUTHORED_MOUNT_ENGINE, engine)\n"
        "store.provide(AUTHORED_MOUNT_ROOT_LIMIT, 1)",
    ).replace('"heading_runs": []', '"feed": ns["Feed"](), "events": []')
    script = f'''
control["late"] = True
requests = [(control["show"], True), (control["feed"].publish, False), (control["count"], 1)]
for setter, value in reversed(requests) if {reverse!r} else requests:
    setter(value)
try:
    context.run_pending_invalidations()
except ValueError as error:
    assert "received 2" in str(error)
else:
    raise AssertionError("later two-root proposal was accepted")
if is_direct_mode():
    mounted = context.root_mounted
else:
    (element,) = context.committed_ui()
    engine.update(node, element)
    mounted = node
assert snapshot(mounted.mountable) == ["new", []]
assert control["events"] == [0, 1]
'''
    _run_py(
        f"SOURCE = {source!r}\n" + driver + script,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": mode},
    )


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_wrapped_invalid_route_preserves_enclosing_props(mode: str) -> None:
    _run_placement_regression(mode, '''
@pyrolyze
def panel(phase: int) -> None:
    with Box(text="panel"):
        advertise_mount("local", target=default)
    if phase == 1:
        Leaf(text="extra")


@pyrolyze
def wrapper(phase: int) -> None:
    with panel(phase):
        with mount(mount_key("local")):
            Leaf(text=f"caller:{phase}")


@pyrolyze
def intermediate(phase: int) -> None:
    wrapper(phase)


@pyrolyze
def app(control: dict) -> None:
    phase, set_phase = use_state(0)
    control["set_phase"] = set_phase
    with Box(text=f"root:{phase}"):
        intermediate(phase)
''', FLUSH + '''
original = ["root:0", [["panel", [["caller:0", []]]]]]
assert snapshot(node.mountable) == original
control["set_phase"](1)
writes.clear()
try:
    flush()
except ValueError as error:
    assert "no exposed mount matched" in str(error)
else:
    raise AssertionError("invalid wrapped route was accepted")
assert writes == [] and snapshot(node.mountable) == original
control["set_phase"](2)
flush()
assert snapshot(node.mountable) == ["root:2", [["panel", [["caller:2", []]]]]]
''')


@pytest.mark.parametrize("mode", ["transactional", "direct"])
@pytest.mark.parametrize("reverse", [True, False])
def test_ordinary_body_error_preserves_pending_sibling_on_constrained_host(
    mode: str, reverse: bool,
) -> None:
    driver = DRIVER.split("def update(", 1)[0].replace(
        'box_spec = engine._spec_for("Box")',
        '''box_spec = engine._mountable_specs["Box"]
box_spec = replace(box_spec, mount_points=frozendict({
    **box_spec.mount_points,
    "children": replace(box_spec.mount_points["children"], max_children=2),
}))
engine._mountable_specs["Box"] = box_spec''',
    )
    _run_placement_regression(mode, '''
@pyrolyze
def flaky(control: dict) -> None:
    fails, fail = use_state(False)
    control["fail"] = fail
    if fails:
        raise RuntimeError("ordinary body failed")
    Leaf(text="kept")


@pyrolyze
def independent(control: dict) -> None:
    label, set_label = use_state("before")
    control["set_label"] = set_label
    Leaf(text=label)


@pyrolyze
def app(control: dict) -> None:
    with Box(text="root"):
        flaky(control)
        independent(control)
''', FLUSH + f'''
requests = [(control["fail"], True), (control["set_label"], "after")]
for setter, value in reversed(requests) if {reverse!r} else requests:
    setter(value)
try:
    flush()
except RuntimeError as error:
    assert str(error) == "ordinary body failed"
    if not is_direct_mode():
        (element,) = context.committed_ui()
        engine.update(node, element)
else:
    raise AssertionError("ordinary body error was swallowed")
assert snapshot(node.mountable) == ["root", [["kept", []], ["after", []]]]
''', driver=driver)


@pytest.mark.parametrize("mode", ["transactional", "direct"])
@pytest.mark.parametrize("reverse", [True, False])
def test_rejected_authored_parent_leaves_independent_pending_host_eligible(
    mode: str, reverse: bool,
) -> None:
    driver = DRIVER.split("def update(", 1)[0].replace(
        'box_spec = engine._spec_for("Box")',
        '''box_spec = engine._mountable_specs["Box"]
box_spec = replace(box_spec, mount_points=frozendict({
    **box_spec.mount_points,
    "children": replace(box_spec.mount_points["children"], max_children=2),
}))
engine._mountable_specs["Box"] = box_spec''',
    )
    _run_placement_regression(mode, '''
@pyrolyze
def panel(control: dict) -> None:
    expanded, set_expanded = use_state(False)
    control["set_expanded"] = set_expanded
    Leaf(text="panel")
    if expanded:
        Leaf(text="extra")


@pyrolyze
def independent(control: dict) -> None:
    label, set_label = use_state("before")
    control["set_label"] = set_label
    Leaf(text=label)


@pyrolyze
def app(control: dict) -> None:
    with Box(text="root"):
        with Box(text="limited"):
            with panel(control):
                pass
            Leaf(text="retained")
        with Box(text="other"):
            independent(control)
''', FLUSH + f'''
requests = [(control["set_expanded"], True), (control["set_label"], "after")]
for setter, value in reversed(requests) if {reverse!r} else requests:
    setter(value)
try:
    flush()
except ValueError as error:
    assert "max_children=2" in str(error)
    if not is_direct_mode():
        (element,) = context.committed_ui()
        engine.update(node, element)
else:
    raise AssertionError("invalid authored layout was accepted")
assert snapshot(node.mountable) == [
    "root", [["limited", [["panel", []], ["retained", []]]], ["other", [["after", []]]]],
]
''', driver=driver)


@pytest.mark.parametrize("mode", ["transactional", "direct"])
@pytest.mark.parametrize("reverse", [True, False])
@pytest.mark.parametrize("scenario", ["installed", "first-use", "empty-before", "late-state"])
def test_pending_ordinary_sibling_participates_in_authored_capacity(
    mode: str, reverse: bool, scenario: str,
) -> None:
    driver = DRIVER.split("def update(", 1)[0].replace(
        'box_spec = engine._spec_for("Box")',
        '''box_spec = engine._mountable_specs["Box"]
box_spec = replace(box_spec, mount_points=frozendict({
    **box_spec.mount_points,
    "children": replace(box_spec.mount_points["children"], max_children=2),
}))
engine._mountable_specs["Box"] = box_spec''',
    )
    _run_placement_regression(mode, f'''
@pyrolyze
def panel(control: dict, expanded: bool) -> None:
    Leaf(text="panel")
    if expanded:
        if control.pop("queue_late", False):
            control["set_shown"](True)
        Leaf(text="extra")


@pyrolyze
def authored(control: dict) -> None:
    expanded, set_expanded = use_state(False)
    control["set_expanded"] = set_expanded
    if expanded or {scenario not in {"first-use", "empty-before"}!r}:
        with panel(control, expanded):
            pass
    elif {scenario != "empty-before"!r}:
        Leaf(text="panel")


@pyrolyze
def plain(control: dict) -> None:
    shown, set_shown = use_state(True)
    control["set_shown"] = set_shown
    if shown:
        Leaf(text="plain")


@pyrolyze
def ordinary(control: dict) -> None:
    plain(control)


@pyrolyze
def app(control: dict) -> None:
    with Box(text="root"):
        authored(control)
        ordinary(control)
''', FLUSH + f'''
before = ["root", [["plain", []]]] if {scenario == "empty-before"!r} else ["root", [["panel", []], ["plain", []]]]
if {scenario in {"first-use", "empty-before"}!r}:
    control["set_expanded"](True)
    writes.clear()
    try:
        flush()
    except ValueError as error:
        assert "max_children=2" in str(error)
    else:
        raise AssertionError("invalid first authored placement was accepted")
    assert writes == [] and snapshot(node.mountable) == before
    control["set_expanded"](False)
    flush()
if {scenario == "late-state"!r}:
    control["queue_late"] = True
requests = [(control["set_expanded"], True), (control["set_shown"], False)]
for setter, value in reversed(requests) if {reverse!r} else requests:
    setter(value)
if {scenario == "late-state"!r}:
    try:
        flush()
    except ValueError as error:
        assert "max_children=2" in str(error)
        if not is_direct_mode():
            (element,) = context.committed_ui()
            engine.update(node, element)
    else:
        raise AssertionError("the later invalid update was not handled")
else:
    flush()
assert snapshot(node.mountable) == ["root", [["panel", []], ["extra", []]]]
if {scenario != "late-state"!r}:
    control["set_shown"](True)
    writes.clear()
    try:
        flush()
    except ValueError as error:
        assert "max_children=2" in str(error)
    else:
        raise AssertionError("an invalid attachment set was accepted")
    assert writes == []
    assert snapshot(node.mountable) == ["root", [["panel", []], ["extra", []]]]
''', driver=driver)


@pytest.mark.parametrize("mode", ["transactional", "direct"])
@pytest.mark.parametrize("invalid", [False, True])
def test_startup_checks_wrapped_authored_route_before_native_creation(
    mode: str, invalid: bool,
) -> None:
    driver = DRIVER.split("def update(", 1)[0]
    before, mount_code = driver.split("if is_direct_mode():", 1)
    mount_code, snapshot_code = mount_code.split("\n\ndef snapshot(", 1)
    driver = before + f'''
control["invalid"] = {invalid!r}
control["runs"] = []
def start():
''' + "".join(
        f"    {line}\n" for line in ("if is_direct_mode():" + mount_code).splitlines()
    ) + '''
    return node, context


def snapshot(''' + snapshot_code
    _run_placement_regression(mode, '''
@pyrolyze
def panel(control: dict) -> None:
    control["runs"].append("panel")
    with Box(text="panel"):
        advertise_mount("local", target=default)
    if control["invalid"]:
        Leaf(text="extra")


@pyrolyze
def caller(control: dict) -> None:
    control["runs"].append("caller")
    with panel(control):
        with mount(mount_key("local")):
            Leaf(text="caller content")


@pyrolyze
def wrapper(control: dict) -> None:
    control["runs"].append("wrapper")
    caller(control)


def observed_leaf(control, **props):
    return UIElement(kind="Leaf", props={
        **props,
        "on_mount": lambda widget: control["events"].append("mount"),
        "on_unmount": lambda widget: control["events"].append("unmount"),
    })


@pyrolyze
def ObservedLeaf(control: dict) -> None:
    call_native(observed_leaf)(control, text="first")


@pyrolyze
def app(control: dict) -> None:
    control["runs"].append("app")
    with Box(text="root"):
        ObservedLeaf(control)
        wrapper(control)
''', '''
control["events"] = []
try:
    node, context = start()
except ValueError as error:
    assert control["invalid"]
    assert "no exposed mount matched" in str(error)
    assert writes == [] and control["events"] == [], (writes, control["events"])
else:
    assert not control["invalid"]
    assert snapshot(node.mountable) == [
        "root", [["first", []], ["panel", [["caller content", []]]]],
    ], snapshot(node.mountable)
    if is_direct_mode():
        assert control["events"] == ["mount"], control["events"]
assert control["runs"] == ["app", "wrapper", "caller", "panel"], control["runs"]
''', driver=driver)


@pytest.mark.parametrize("mode", ["transactional", "direct"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("application", [False, True])
@pytest.mark.parametrize("changes_attachment", [False, True])
def test_rejected_placement_preserves_work_that_keeps_its_attachments(
    mode: str, reverse: bool, application: bool, changes_attachment: bool,
) -> None:
    driver = DRIVER.split("def update(", 1)[0].replace(
        "store.provide(AUTHORED_MOUNT_ENGINE, engine)",
        "from pyrolyze.runtime.authored_mounts import AUTHORED_MOUNT_ROOT_LIMIT\n"
        "store.provide(AUTHORED_MOUNT_ENGINE, engine)\n"
        "store.provide(AUTHORED_MOUNT_ROOT_LIMIT, 1)",
    ).replace('"heading_runs": []', '"effects": []')
    source = f'''
@pyrolyze
def panel(invalid: bool) -> None:
    with Box(text="panel"):
        advertise_mount("local", target=default)
    if invalid:
        Leaf(text="extra")


@pyrolyze
def layout(control: dict) -> None:
    invalid, set_invalid = use_state(False)
    control["invalidate_layout"] = set_invalid
    if {application!r}:
        if not invalid:
            with panel(False):
                pass
    else:
        with panel(invalid):
            with mount(mount_key("local")):
                Leaf(text="routed")


@pyrolyze
def sibling(control: dict) -> None:
    label, set_label = use_state("before")
    control["set_label"] = set_label
    use_effect(lambda: control["effects"].append(label), deps=(label,))
    if {changes_attachment!r} and label == "after":
        Box(text=label)
        if {application!r}:
            Leaf(text="competing root")
    elif not {application!r}:
        Leaf(text=label)


@pyrolyze
def app(control: dict) -> None:
    if {application!r}:
        layout(control)
        sibling(control)
    else:
        with Box(text="root"):
            layout(control)
            sibling(control)
'''
    if application:
        diagnostic = "received 2" if changes_attachment else "received 0"
        expected = ["panel", []]
    else:
        diagnostic = "no exposed mount matched"
        label = "before" if changes_attachment else "after"
        expected = ["root", [["panel", [["routed", []]]], [label, []]]]
    effects = ["before"] if changes_attachment else ["before", "after"]
    script = f'''
requests = [(control["invalidate_layout"], True), (control["set_label"], "after")]
for setter, value in reversed(requests) if {reverse!r} else requests:
    setter(value)
try:
    flush()
except ValueError as error:
    assert {diagnostic!r} in str(error)
    if not is_direct_mode():
        (element,) = context.committed_ui()
        engine.update(node, element)
else:
    raise AssertionError("invalid placement was accepted")
flush()
assert control["effects"] == {effects!r}
assert snapshot(node.mountable) == {expected!r}
'''
    _run_placement_regression(mode, source, FLUSH + script, driver=driver)
