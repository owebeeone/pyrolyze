"""Exercise the narrow authored mount probe against mounted fake widgets."""

import json

import pytest

from tests.test_direct_mode import FAKE_ENGINE_PREAMBLE, _run_py


SOURCE = """
#@pyrolyze
from pyrolyze.api import UIElement, call_native, pyrolyze, use_state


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


DRIVER = '''
import json
from dataclasses import replace
from pyrolyze.backends.lazy_library import DirectWidgetDescriptor
from pyrolyze.runtime import RenderContext, dirtyof, is_direct_mode
from pyrolyze.runtime._authored_mount_probe import AUTHORED_MOUNT_PROBE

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
store.provide(AUTHORED_MOUNT_PROBE, engine)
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
        assert str(exc) == "probe default requires exactly one eligible root"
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
def test_authored_mount_probe(mode: str) -> None:
    result = _run_py(
        f"SOURCE = {SOURCE!r}\n" + DRIVER,
        preamble=FAKE_ENGINE_PREAMBLE,
        env_overrides={"PYROLYZE_RUNTIME_MODE": mode},
    )
    [line] = [line for line in result.stdout.splitlines() if line.startswith("PROBE:")]
    assert json.loads(line.removeprefix("PROBE:")) == [
        _tree("first"), _tree("second"), _tree("second"), _tree("recovered"),
    ]
