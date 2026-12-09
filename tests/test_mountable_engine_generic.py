from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any, Callable

from frozendict import frozendict
import pytest

from pyrolyze.api import MISSING, MountDirective, MountSelector, UIElement, default
from pyrolyze.backends.model import (
    AccessorKind,
    ChildPolicy,
    EventPayloadPolicy,
    FillPolicy,
    MethodMode,
    MountPointSpec,
    PropMode,
    TypeRef,
    UiEventSpec,
    UiLifecycleSpec,
    UiMethodSpec,
    UiParamSpec,
    UiPropSpec,
    UiWidgetSpec,
)
from pyrolyze.backends.mountable_engine import MountableEngine


class _FakePlacement:
    pass


@dataclass
class _FakeRemountable:
    name: str
    parent: object | None = None
    updates: list[tuple[str, object]] | None = None

    def __post_init__(self) -> None:
        if self.updates is None:
            self.updates = []

    def set_name(self, value: str) -> None:
        self.name = value
        self.updates.append(("name", value))


@dataclass
class _FakeRangeMountable:
    minimum: int = 0
    maximum: int = 0
    range_calls: list[tuple[int, int]] | None = None

    def __post_init__(self) -> None:
        if self.range_calls is None:
            self.range_calls = []

    def setRange(self, minimum: int, maximum: int) -> None:
        self.minimum = minimum
        self.maximum = maximum
        self.range_calls.append((minimum, maximum))

    def read_minimum(self) -> int:
        return self.minimum

    def read_maximum(self) -> int:
        return self.maximum


@dataclass
class _FakeA:
    name: str
    children: list[object] = field(default_factory=list)

    def sync_children(self, children: list[object]) -> None:
        self.children = list(children)


@dataclass
class _FakeB(_FakeA):
    pass


@dataclass
class _FakeC:
    name: str


@dataclass
class _FakeD:
    name: str
    children: list[object] = field(default_factory=list)

    def sync_children(self, children: list[object]) -> None:
        self.children = list(children)


@dataclass
class _FakeY:
    name: str


@dataclass
class _FakeZ:
    name: str


@dataclass
class _FakeX(_FakeY, _FakeZ):
    pass


@dataclass
class _FakeAcceptsY:
    name: str
    children: list[object] = field(default_factory=list)

    def sync_children(self, children: list[object]) -> None:
        self.children = list(children)


@dataclass
class _FakeAcceptsZ:
    name: str
    children: list[object] = field(default_factory=list)

    def sync_children(self, children: list[object]) -> None:
        self.children = list(children)


@dataclass
class _FakeMountHost:
    name: str
    widget_children: list[object] = field(default_factory=list)
    menu_children: list[object] = field(default_factory=list)

    def sync_widgets(self, children: list[object]) -> None:
        self.widget_children = list(children)

    def sync_menus(self, children: list[object]) -> None:
        self.menu_children = list(children)


@dataclass
class _FakeMountChoice:
    name: str


def _matrix_specs() -> dict[str, UiWidgetSpec]:
    def prop_name() -> frozendict[str, UiPropSpec]:
        return frozendict(
            {
                "name": UiPropSpec(
                    name="name",
                    annotation=TypeRef("str"),
                    mode=PropMode.CREATE_UPDATE,
                    constructor_name="name",
                )
            }
        )

    child_mount_a = MountPointSpec(
        name="standard",
        accepted_produced_type=TypeRef("tests.test_mountable_engine_generic._FakeA"),
        sync_method_name="sync_children",
    )
    child_mount_c = MountPointSpec(
        name="standard",
        accepted_produced_type=TypeRef("tests.test_mountable_engine_generic._FakeC"),
        sync_method_name="sync_children",
    )
    return {
        "A": UiWidgetSpec(
            kind="A",
            mounted_type_name="tests.test_mountable_engine_generic._FakeA",
            constructor_params=frozendict({"name": UiParamSpec(name="name", annotation=TypeRef("str"))}),
            props=prop_name(),
            methods=frozendict(),
            child_policy=ChildPolicy.NONE,
            mount_points=frozendict({"standard": child_mount_a}),
            default_child_mount_point_name="standard",
            default_attach_mount_point_names=("standard",),
        ),
        "B": UiWidgetSpec(
            kind="B",
            mounted_type_name="tests.test_mountable_engine_generic._FakeB",
            constructor_params=frozendict({"name": UiParamSpec(name="name", annotation=TypeRef("str"))}),
            props=prop_name(),
            methods=frozendict(),
            child_policy=ChildPolicy.NONE,
            mount_points=frozendict({"standard": child_mount_c}),
            default_child_mount_point_name="standard",
            default_attach_mount_point_names=("standard",),
        ),
        "C": UiWidgetSpec(
            kind="C",
            mounted_type_name="tests.test_mountable_engine_generic._FakeC",
            constructor_params=frozendict({"name": UiParamSpec(name="name", annotation=TypeRef("str"))}),
            props=prop_name(),
            methods=frozendict(),
            child_policy=ChildPolicy.NONE,
        ),
        "D": UiWidgetSpec(
            kind="D",
            mounted_type_name="tests.test_mountable_engine_generic._FakeD",
            constructor_params=frozendict({"name": UiParamSpec(name="name", annotation=TypeRef("str"))}),
            props=prop_name(),
            methods=frozendict(),
            child_policy=ChildPolicy.NONE,
            mount_points=frozendict({"standard": child_mount_a}),
            default_child_mount_point_name="standard",
            default_attach_mount_point_names=("standard",),
        ),
    }


def _multi_inheritance_specs() -> dict[str, UiWidgetSpec]:
    def prop_name() -> frozendict[str, UiPropSpec]:
        return frozendict(
            {
                "name": UiPropSpec(
                    name="name",
                    annotation=TypeRef("str"),
                    mode=PropMode.CREATE_UPDATE,
                    constructor_name="name",
                )
            }
        )

    mount_y = MountPointSpec(
        name="standard",
        accepted_produced_type=TypeRef("tests.test_mountable_engine_generic._FakeY"),
        sync_method_name="sync_children",
    )
    mount_z = MountPointSpec(
        name="standard",
        accepted_produced_type=TypeRef("tests.test_mountable_engine_generic._FakeZ"),
        sync_method_name="sync_children",
    )
    return {
        "AcceptsY": UiWidgetSpec(
            kind="AcceptsY",
            mounted_type_name="tests.test_mountable_engine_generic._FakeAcceptsY",
            constructor_params=frozendict({"name": UiParamSpec(name="name", annotation=TypeRef("str"))}),
            props=prop_name(),
            methods=frozendict(),
            child_policy=ChildPolicy.NONE,
            mount_points=frozendict({"standard": mount_y}),
            default_child_mount_point_name="standard",
            default_attach_mount_point_names=("standard",),
        ),
        "AcceptsZ": UiWidgetSpec(
            kind="AcceptsZ",
            mounted_type_name="tests.test_mountable_engine_generic._FakeAcceptsZ",
            constructor_params=frozendict({"name": UiParamSpec(name="name", annotation=TypeRef("str"))}),
            props=prop_name(),
            methods=frozendict(),
            child_policy=ChildPolicy.NONE,
            mount_points=frozendict({"standard": mount_z}),
            default_child_mount_point_name="standard",
            default_attach_mount_point_names=("standard",),
        ),
        "X": UiWidgetSpec(
            kind="X",
            mounted_type_name="tests.test_mountable_engine_generic._FakeX",
            constructor_params=frozendict({"name": UiParamSpec(name="name", annotation=TypeRef("str"))}),
            props=prop_name(),
            methods=frozendict(),
            child_policy=ChildPolicy.NONE,
        ),
    }


def _explicit_mount_specs() -> dict[str, UiWidgetSpec]:
    def prop_name() -> frozendict[str, UiPropSpec]:
        return frozendict(
            {
                "name": UiPropSpec(
                    name="name",
                    annotation=TypeRef("str"),
                    mode=PropMode.CREATE_UPDATE,
                    constructor_name="name",
                )
            }
        )

    shared_type = TypeRef("tests.test_mountable_engine_generic._FakeMountChoice")
    return {
        "Host": UiWidgetSpec(
            kind="Host",
            mounted_type_name="tests.test_mountable_engine_generic._FakeMountHost",
            constructor_params=frozendict({"name": UiParamSpec(name="name", annotation=TypeRef("str"))}),
            props=prop_name(),
            methods=frozendict(),
            child_policy=ChildPolicy.NONE,
            mount_points=frozendict(
                {
                    "widget": MountPointSpec(
                        name="widget",
                        accepted_produced_type=shared_type,
                        sync_method_name="sync_widgets",
                    ),
                    "menu": MountPointSpec(
                        name="menu",
                        accepted_produced_type=shared_type,
                        sync_method_name="sync_menus",
                    ),
                }
            ),
            default_child_mount_point_name="widget",
            default_attach_mount_point_names=("widget",),
        ),
        "Choice": UiWidgetSpec(
            kind="Choice",
            mounted_type_name="tests.test_mountable_engine_generic._FakeMountChoice",
            constructor_params=frozendict({"name": UiParamSpec(name="name", annotation=TypeRef("str"))}),
            props=prop_name(),
            methods=frozendict(),
            child_policy=ChildPolicy.NONE,
        ),
    }


def test_mountable_engine_uses_hooks_for_create_only_remount() -> None:
    spec = UiWidgetSpec(
        kind="FakeRemountable",
        mounted_type_name="tests.test_mountable_engine_generic._FakeRemountable",
        constructor_params=frozendict(
            {
                "name": UiParamSpec(name="name", annotation=TypeRef("str")),
                "parent": UiParamSpec(name="parent", annotation=TypeRef("object")),
            }
        ),
        props=frozendict(
            {
                "name": UiPropSpec(
                    name="name",
                    annotation=TypeRef("str"),
                    mode=PropMode.CREATE_UPDATE,
                    constructor_name="name",
                    setter_kind=None,
                ),
                "parent": UiPropSpec(
                    name="parent",
                    annotation=TypeRef("object"),
                    mode=PropMode.CREATE_ONLY_REMOUNT,
                    constructor_name="parent",
                ),
            }
        ),
        methods=frozendict(),
        child_policy=ChildPolicy.NONE,
    )
    captured: list[tuple[str, object]] = []

    engine = MountableEngine(
        {"FakeRemountable": spec},
        capture_placement=lambda mountable: _FakePlacement(),
        restore_placement=lambda mountable, placement: captured.append(("restore", placement)),
        dispose_mountable=lambda mountable: captured.append(("dispose", mountable)),
    )
    parent_a = object()
    parent_b = object()

    node = engine.mount(
        UIElement(kind="FakeRemountable", props={"name": "One", "parent": parent_a}),
        slot_id=("root", 1),
        call_site_id=11,
    )
    first_mountable = node.mountable

    updated = engine.update(
        node,
        UIElement(kind="FakeRemountable", props={"name": "One", "parent": parent_b}),
    )

    assert updated is node
    assert node.mountable is not first_mountable
    assert node.effective_props == {"name": "One", "parent": parent_b}
    assert len(captured) == 2
    assert captured[0][0] == "restore"
    assert captured[1] == ("dispose", first_mountable)


class _FakeEventValueWidget:
    """Minimal mountable with a value read via the engine ``read_current_prop_value`` hook."""

    def __init__(self, default_value: str = "") -> None:
        self._value = default_value


def test_mountable_engine_second_arg_backfills_value_when_app_data_missing() -> None:
    """DearPyGui sometimes invokes ``callback`` with no ``app_data``; read live ``value`` when possible."""

    spec = UiWidgetSpec(
        kind="FakeEventValueWidget",
        mounted_type_name="tests.test_mountable_engine_generic._FakeEventValueWidget",
        constructor_params=frozendict(
            {"value": UiParamSpec(name="value", annotation=TypeRef("str"), default_repr="''")}
        ),
        props=frozendict(
            {
                "value": UiPropSpec(
                    name="value",
                    annotation=TypeRef("str"),
                    mode=PropMode.CREATE_UPDATE,
                    constructor_name="default_value",
                    setter_kind=None,
                    getter_kind=AccessorKind.DPG_VALUE,
                ),
            }
        ),
        methods=frozendict(),
        child_policy=ChildPolicy.NONE,
        events=frozendict(
            {
                "on_change": UiEventSpec(
                    name="on_change",
                    signal_name="callback",
                    payload_policy=EventPayloadPolicy.SECOND_ARG,
                ),
            }
        ),
        mount_points=frozendict(),
        default_child_mount_point_name=None,
        default_attach_mount_point_names=(),
    )

    received: list[Any] = []

    def read_current(mountable: object, _spec: UiWidgetSpec, prop_name: str) -> object:
        if prop_name == "value":
            return getattr(mountable, "_value", MISSING)
        return MISSING

    dispatch_holder: list[Callable[..., None]] = []

    def connect_event(
        _mountable: object,
        _event_spec: UiEventSpec,
        dispatcher: Callable[..., None],
    ) -> None:
        dispatch_holder.append(dispatcher)

    engine = MountableEngine(
        {"FakeEventValueWidget": spec},
        read_current_prop_value=read_current,
        connect_event_signal=connect_event,
    )
    node = engine.mount(
        UIElement(
            kind="FakeEventValueWidget",
            props={
                "value": "live",
                "on_change": lambda v: received.append(v),
            },
        ),
        slot_id=("root", "event_value", 1),
        call_site_id=901,
    )
    dispatch = dispatch_holder[0]
    mountable = node.mountable
    assert isinstance(mountable, _FakeEventValueWidget)
    mountable._value = "from_host"

    dispatch(999)
    assert received == ["from_host"]

    dispatch(999, "typed")
    assert received[-1] == "typed"

    mountable._value = "after_none"
    dispatch(999, None)
    assert received[-1] == "after_none"


def test_mountable_engine_uses_read_hook_for_retain_effective_method_backfill() -> None:
    spec = UiWidgetSpec(
        kind="FakeRange",
        mounted_type_name="tests.test_mountable_engine_generic._FakeRangeMountable",
        constructor_params=frozendict(),
        props=frozendict(
            {
                "minimum": UiPropSpec(
                    name="minimum",
                    annotation=TypeRef("int"),
                    mode=PropMode.CREATE_UPDATE,
                    getter_kind=None,
                ),
                "maximum": UiPropSpec(
                    name="maximum",
                    annotation=TypeRef("int"),
                    mode=PropMode.CREATE_UPDATE,
                    getter_kind=None,
                ),
            }
        ),
        methods=frozendict(
            {
                "setRange": UiMethodSpec(
                    name="setRange",
                    mode=MethodMode.CREATE_UPDATE,
                    params=(
                        UiParamSpec(name="minimum", annotation=TypeRef("int")),
                        UiParamSpec(name="maximum", annotation=TypeRef("int")),
                    ),
                    source_props=("minimum", "maximum"),
                    fill_policy=FillPolicy.RETAIN_EFFECTIVE,
                    constructor_equivalent=True,
                ),
            }
        ),
        child_policy=ChildPolicy.NONE,
    )

    def read_current(mountable: object, _spec: UiWidgetSpec, prop_name: str) -> object:
        target = mountable
        if prop_name == "minimum":
            return target.read_minimum()
        if prop_name == "maximum":
            return target.read_maximum()
        return object()

    engine = MountableEngine({"FakeRange": spec}, read_current_prop_value=read_current)

    node = engine.mount(
        UIElement(kind="FakeRange", props={"minimum": 1, "maximum": 10}),
        slot_id=("root", 2),
        call_site_id=22,
    )

    updated = engine.update(
        node,
        UIElement(kind="FakeRange", props={"maximum": 12}),
    )

    assert updated is node
    assert node.effective_props == {"minimum": 1, "maximum": 12}
    assert node.mountable.range_calls == [(1, 10), (1, 12)]


def test_mountable_engine_preserves_old_tree_when_parent_kind_remount_becomes_incompatible() -> None:
    engine = MountableEngine(_matrix_specs())

    node = engine.mount(
        UIElement(
            kind="B",
            props={"name": "parent-b"},
            children=(UIElement(kind="C", props={"name": "child-c"}),),
        ),
        slot_id=("root", "matrix", 1),
        call_site_id=51,
    )

    original_mountable = node.mountable
    original_child_mountable = node.child_nodes[0].mountable

    with pytest.raises(ValueError, match="Cannot attach child kind 'C' to parent 'A'"):
        engine.update(
            node,
            UIElement(
                kind="A",
                props={"name": "parent-a"},
                children=(UIElement(kind="C", props={"name": "child-c"}),),
            ),
        )

    assert node.mountable is original_mountable
    assert isinstance(node.mountable, _FakeB)
    assert node.child_nodes[0].mountable is original_child_mountable
    assert isinstance(node.child_nodes[0].mountable, _FakeC)
    assert node.element.kind == "B"


def test_mountable_engine_preserves_old_tree_when_child_update_becomes_incompatible() -> None:
    engine = MountableEngine(_matrix_specs())

    node = engine.mount(
        UIElement(
            kind="B",
            props={"name": "parent-b"},
            children=(UIElement(kind="C", props={"name": "child-c"}),),
        ),
        slot_id=("root", "matrix", 2),
        call_site_id=52,
    )

    original_mountable = node.mountable
    original_child_mountable = node.child_nodes[0].mountable

    with pytest.raises(ValueError, match="Cannot attach child kind 'D' to parent 'B'"):
        engine.update(
            node,
            UIElement(
                kind="B",
                props={"name": "parent-b"},
                children=(UIElement(kind="D", props={"name": "child-d"}),),
            ),
        )

    assert node.mountable is original_mountable
    assert isinstance(node.mountable, _FakeB)
    assert node.child_nodes[0].mountable is original_child_mountable
    assert isinstance(node.child_nodes[0].mountable, _FakeC)
    assert node.element.children[0].kind == "C"


def test_mountable_engine_allows_child_when_new_parent_accepts_alternate_base() -> None:
    engine = MountableEngine(_multi_inheritance_specs())

    node = engine.mount(
        UIElement(
            kind="AcceptsY",
            props={"name": "parent-y"},
            children=(UIElement(kind="X", props={"name": "child-x"}),),
        ),
        slot_id=("root", "matrix", 3),
        call_site_id=53,
    )

    updated = engine.update(
        node,
        UIElement(
            kind="AcceptsZ",
            props={"name": "parent-z"},
            children=(UIElement(kind="X", props={"name": "child-x"}),),
        ),
    )

    assert updated is node
    assert isinstance(node.mountable, _FakeAcceptsZ)
    assert len(node.child_nodes) == 1
    assert isinstance(node.child_nodes[0].mountable, _FakeX)
    assert node.element.kind == "AcceptsZ"


def test_mountable_engine_flattens_nested_mount_directives_into_mount_states() -> None:
    engine = MountableEngine(_explicit_mount_specs())
    menu = MountSelector.named("menu")
    widget = MountSelector.named("widget")

    node = engine.mount(
        UIElement(
            kind="Host",
            props={"name": "host"},
            children=(
                MountDirective(
                    selectors=(menu,),
                    children=(
                        UIElement(kind="Choice", props={"name": "File"}),
                        MountDirective(
                            selectors=(widget,),
                            children=(UIElement(kind="Choice", props={"name": "Body"}),),
                        ),
                        UIElement(kind="Choice", props={"name": "Edit"}),
                    ),
                ),
            ),
        ),
        slot_id=("root", "explicit", 1),
        call_site_id=61,
    )

    host = node.mountable
    assert isinstance(host, _FakeMountHost)
    assert [child.name for child in host.menu_children] == ["File", "Edit"]
    assert [child.name for child in host.widget_children] == ["Body"]
    assert len(node.child_nodes) == 3


def test_mountable_engine_reuses_child_when_selector_changes_mount_bucket() -> None:
    engine = MountableEngine(_explicit_mount_specs())
    menu = MountSelector.named("menu")

    node = engine.mount(
        UIElement(
            kind="Host",
            props={"name": "host"},
            children=(
                MountDirective(
                    selectors=(menu,),
                    children=(UIElement(kind="Choice", props={"name": "File"}),),
                ),
            ),
        ),
        slot_id=("root", "explicit", 2),
        call_site_id=62,
    )

    host = node.mountable
    assert isinstance(host, _FakeMountHost)
    original_child = node.child_nodes[0].mountable
    assert [child.name for child in host.menu_children] == ["File"]
    assert host.widget_children == []

    engine.update(
        node,
        UIElement(
            kind="Host",
            props={"name": "host"},
            children=(
                MountDirective(
                    selectors=(default,),
                    children=(UIElement(kind="Choice", props={"name": "File"}),),
                ),
            ),
        ),
    )

    assert node.child_nodes[0].mountable is original_child
    assert [child.name for child in host.widget_children] == ["File"]
    assert host.menu_children == []


class _FakeClickable:
    """Minimal mountable with one event and no props."""


def test_mountable_engine_public_event_binding_accessors() -> None:
    """Backends that defer native events or disconnect signals themselves use
    ``current_event_callback`` / ``forget_events`` instead of engine internals."""

    spec = UiWidgetSpec(
        kind="FakeClickable",
        mounted_type_name="tests.test_mountable_engine_generic._FakeClickable",
        constructor_params=frozendict(),
        props=frozendict(),
        methods=frozendict(),
        child_policy=ChildPolicy.NONE,
        events=frozendict(
            {
                "on_click": UiEventSpec(
                    name="on_click",
                    signal_name="clicked",
                    payload_policy=EventPayloadPolicy.NONE,
                ),
            }
        ),
        mount_points=frozendict(),
        default_child_mount_point_name=None,
        default_attach_mount_point_names=(),
    )
    connected: list[object] = []

    def connect_event(mountable: object, _spec: UiEventSpec, _dispatch: Callable[..., None]) -> None:
        connected.append(mountable)

    engine = MountableEngine({"FakeClickable": spec}, connect_event_signal=connect_event)

    def first() -> None:
        return None

    def second() -> None:
        return None

    def mount(handler: Callable[[], None]) -> Any:
        return engine.mount(
            UIElement(kind="FakeClickable", props={"on_click": handler}),
            slot_id=("root", "clickable", 1),
            call_site_id=902,
        )

    node = mount(first)
    widget = node.mountable
    assert engine.has_event_bindings()
    assert engine.current_event_callback(widget, "on_click") is first
    assert engine.current_event_callback(widget, "no_such_event") is None
    assert engine.current_event_callback(_FakeClickable(), "on_click") is None

    engine.update(node, UIElement(kind="FakeClickable", props={"on_click": second}))
    assert engine.current_event_callback(widget, "on_click") is second
    assert connected == [widget]  # updating a handler does not reconnect

    engine.forget_events(widget)
    assert engine.current_event_callback(widget, "on_click") is None
    assert not engine.has_event_bindings()

    other = mount(first).mountable
    assert connected == [widget, other]
    engine.forget_events()
    assert engine.current_event_callback(other, "on_click") is None
    assert not engine.has_event_bindings()


def _lazy_clickable_spec() -> UiWidgetSpec:
    return UiWidgetSpec(
        kind="FakeClickable",
        mounted_type_name="tests.test_mountable_engine_generic._FakeClickable",
        constructor_params=frozendict(),
        props=frozendict(),
        methods=frozendict(),
        child_policy=ChildPolicy.NONE,
        events=frozendict(
            {
                "on_click": UiEventSpec(
                    name="on_click",
                    signal_name="clicked",
                    payload_policy=EventPayloadPolicy.NONE,
                ),
            }
        ),
        mount_points=frozendict(),
        default_child_mount_point_name=None,
        default_attach_mount_point_names=(),
    )


@dataclass
class _ConnectRecorder:
    calls: list[tuple[object, str]] = field(default_factory=list)
    dispatchers: list[Callable[..., None]] = field(default_factory=list)

    def __call__(
        self,
        mountable: object,
        event_spec: UiEventSpec,
        dispatcher: Callable[..., None],
    ) -> None:
        self.calls.append((mountable, event_spec.name))
        self.dispatchers.append(dispatcher)


def _clickable(props: dict[str, object]) -> UIElement:
    return UIElement(kind="FakeClickable", props=props)


def _mount_clickable(engine: MountableEngine, props: dict[str, object]) -> Any:
    return engine.mount(
        _clickable(props),
        slot_id=("root", "lazy_clickable", 1),
        call_site_id=903,
    )


def test_mountable_engine_mount_without_handler_connects_nothing() -> None:
    recorder = _ConnectRecorder()
    engine = MountableEngine({"FakeClickable": _lazy_clickable_spec()}, connect_event_signal=recorder)

    node = _mount_clickable(engine, {})

    assert recorder.calls == []
    assert engine.current_event_callback(node.mountable, "on_click") is None


def test_mountable_engine_update_adding_handler_connects_once() -> None:
    recorder = _ConnectRecorder()
    engine = MountableEngine({"FakeClickable": _lazy_clickable_spec()}, connect_event_signal=recorder)
    received: list[str] = []

    node = _mount_clickable(engine, {})
    widget = node.mountable

    def handler() -> None:
        received.append("clicked")

    engine.update(node, _clickable({"on_click": handler}))
    engine.update(node, _clickable({"on_click": handler}))

    assert recorder.calls == [(widget, "on_click")]
    recorder.dispatchers[0]()
    assert received == ["clicked"]


def test_mountable_engine_swapping_handler_does_not_reconnect() -> None:
    recorder = _ConnectRecorder()
    engine = MountableEngine({"FakeClickable": _lazy_clickable_spec()}, connect_event_signal=recorder)
    received: list[str] = []

    node = _mount_clickable(engine, {"on_click": lambda: received.append("first")})
    widget = node.mountable
    engine.update(node, _clickable({"on_click": lambda: received.append("second")}))

    assert recorder.calls == [(widget, "on_click")]
    recorder.dispatchers[0]()
    assert received == ["second"]


def test_mountable_engine_refreshes_handler_on_reused_element() -> None:
    recorder = _ConnectRecorder()
    engine = MountableEngine({"FakeClickable": _lazy_clickable_spec()}, connect_event_signal=recorder)
    received: list[str] = []
    element = _clickable({"on_click": lambda: received.append("first")})
    node = engine.mount(element)

    element.props["on_click"] = lambda: received.append("second")
    engine.update(node, element)

    assert recorder.calls == [(node.mountable, "on_click")]
    recorder.dispatchers[0]()
    assert received == ["second"]


def test_mountable_engine_removing_handler_stops_delivery() -> None:
    recorder = _ConnectRecorder()
    engine = MountableEngine({"FakeClickable": _lazy_clickable_spec()}, connect_event_signal=recorder)
    received: list[str] = []

    node = _mount_clickable(engine, {"on_click": lambda: received.append("clicked")})
    widget = node.mountable
    # An omitted prop keeps its effective value; ``None`` removes the handler.
    engine.update(node, _clickable({"on_click": None}))

    assert recorder.calls == [(widget, "on_click")]
    assert engine.current_event_callback(widget, "on_click") is None
    recorder.dispatchers[0]()
    assert received == []


@dataclass
class _FakeLifecycleWidget:
    """Mountable with a value prop, an event and children, for lifecycle order."""

    name: str
    generation: int = 0
    children: list[object] = field(default_factory=list)

    def set_name(self, value: str) -> None:
        self.name = value

    def sync_children(self, children: list[object]) -> None:
        self.children = list(children)


def _lifecycle_spec() -> UiWidgetSpec:
    return UiWidgetSpec(
        kind="Lifecycle",
        mounted_type_name="tests.test_mountable_engine_generic._FakeLifecycleWidget",
        constructor_params=frozendict(
            {
                "name": UiParamSpec(name="name", annotation=TypeRef("str")),
                "generation": UiParamSpec(name="generation", annotation=TypeRef("int"), default_repr="0"),
            }
        ),
        props=frozendict(
            {
                "name": UiPropSpec(
                    name="name",
                    annotation=TypeRef("str"),
                    mode=PropMode.CREATE_UPDATE,
                    constructor_name="name",
                    setter_kind=AccessorKind.METHOD,
                    setter_name="set_name",
                ),
                "generation": UiPropSpec(
                    name="generation",
                    annotation=TypeRef("int"),
                    mode=PropMode.CREATE_ONLY_REMOUNT,
                    constructor_name="generation",
                ),
            }
        ),
        methods=frozendict(),
        child_policy=ChildPolicy.NONE,
        events=frozendict(
            {
                "on_click": UiEventSpec(
                    name="on_click",
                    signal_name="clicked",
                    payload_policy=EventPayloadPolicy.NONE,
                ),
            }
        ),
        mount_points=frozendict(
            {
                "standard": MountPointSpec(
                    name="standard",
                    accepted_produced_type=TypeRef("tests.test_mountable_engine_generic._FakeLifecycleWidget"),
                    sync_method_name="sync_children",
                )
            }
        ),
        default_child_mount_point_name="standard",
        default_attach_mount_point_names=("standard",),
        lifecycle=UiLifecycleSpec(),
    )


@dataclass
class _LifecycleLog:
    entries: list[tuple[str, str]] = field(default_factory=list)

    def mount(self, label: str) -> Callable[[object], None]:
        return lambda mountable: self.entries.append(("mount", f"{label}:{mountable.name}"))

    def unmount(self, label: str) -> Callable[[object], None]:
        return lambda mountable: self.entries.append(("unmount", f"{label}:{mountable.name}"))


def _lifecycle_engine(log: _LifecycleLog, **kwargs: Any) -> MountableEngine:
    return MountableEngine(
        {"Lifecycle": _lifecycle_spec()},
        dispose_mountable=lambda mountable: log.entries.append(("dispose", mountable.name)),
        **kwargs,
    )


def _lifecycle(props: dict[str, object], *children: UIElement) -> UIElement:
    return UIElement(kind="Lifecycle", props=props, children=children)


def test_mountable_engine_updates_controlled_siblings_in_source_order() -> None:
    spec = _lifecycle_spec()
    name_prop = replace(spec.props["name"], getter_kind=AccessorKind.PYTHON_PROPERTY, getter_name="name")
    spec = replace(spec, props=frozendict({**spec.props, "name": name_prop}))
    engine = MountableEngine({spec.kind: spec}, read_current_prop_value=lambda widget, _spec, name: getattr(widget, name))

    def child(name: str, **props: object) -> UIElement:
        return replace(_lifecycle({"name": name, **props}), slot_id=name)

    left, right = child("left"), child("right")
    node = engine.mount(_lifecycle({"name": "root"}, left, right))
    right_widget = node.child_nodes[1].mountable
    assert isinstance(right_widget, _FakeLifecycleWidget)

    def on_mount(_widget: object) -> None:
        right_widget.name = "changed by sibling mount"

    engine.update(node, _lifecycle({"name": "root"}, child("left", generation=1, on_mount=on_mount), right))

    assert node.child_nodes[1].mountable is right_widget
    assert right_widget.name == "right"


def test_on_mount_runs_after_props_events_and_children() -> None:
    recorder = _ConnectRecorder()
    engine = _lifecycle_engine(_LifecycleLog(), connect_event_signal=recorder)
    seen: list[tuple[object, ...]] = []

    def on_mount(widget: _FakeLifecycleWidget) -> None:
        seen.append(
            (
                widget.name,
                [child.name for child in widget.children],
                recorder.calls == [(widget, "on_click")],
            )
        )

    def on_child_mount(widget: _FakeLifecycleWidget) -> None:
        seen.append((widget.name, "child"))

    node = engine.mount(
        _lifecycle(
            {"name": "parent", "on_click": lambda: None, "on_mount": on_mount},
            _lifecycle({"name": "leaf", "on_mount": on_child_mount}),
        ),
        slot_id=("root", "lifecycle", 1),
        call_site_id=910,
    )

    assert seen == [("leaf", "child"), ("parent", ["leaf"], True)]
    assert "on_mount" not in {prop.name for prop in node.spec.props.values()}


def test_lifecycle_handler_change_does_not_rerun_on_mount_and_only_latest_unmount_runs() -> None:
    log = _LifecycleLog()
    engine = _lifecycle_engine(log)
    node = engine.mount(
        _lifecycle(
            {"name": "parent"},
            _lifecycle({"name": "leaf", "on_mount": log.mount("first"), "on_unmount": log.unmount("first")}),
        ),
        slot_id=("root", "lifecycle", 2),
        call_site_id=911,
    )
    leaf = node.child_nodes[0].mountable

    engine.update(
        node,
        _lifecycle(
            {"name": "parent"},
            _lifecycle({"name": "leaf", "on_mount": log.mount("second"), "on_unmount": log.unmount("second")}),
        ),
    )

    assert node.child_nodes[0].mountable is leaf
    assert log.entries == [("mount", "first:leaf")]

    engine.update(node, _lifecycle({"name": "parent"}))

    assert log.entries == [("mount", "first:leaf"), ("unmount", "second:leaf"), ("dispose", "leaf")]


def test_lifecycle_props_are_not_diffed_as_props() -> None:
    log = _LifecycleLog()
    engine = _lifecycle_engine(log)
    node = engine.mount(
        _lifecycle({"name": "one", "on_mount": log.mount("first")}),
        slot_id=("root", "lifecycle", 3),
        call_site_id=912,
    )
    widget = node.mountable

    engine.update(node, _lifecycle({"name": "one", "on_mount": log.mount("second")}))

    assert node.mountable is widget
    assert log.entries == [("mount", "first:one")]


def test_remount_unmounts_the_old_widget_and_mounts_the_new_one() -> None:
    log = _LifecycleLog()
    engine = _lifecycle_engine(log)
    node = engine.mount(
        _lifecycle({"name": "w", "on_mount": log.mount("first"), "on_unmount": log.unmount("first")}),
        slot_id=("root", "lifecycle", 4),
        call_site_id=913,
    )
    old = node.mountable

    engine.update(
        node,
        _lifecycle(
            {
                "name": "w",
                "generation": 1,
                "on_mount": log.mount("second"),
                "on_unmount": log.unmount("second"),
            }
        ),
    )

    assert node.mountable is not old
    assert node.mountable.generation == 1
    assert log.entries == [
        ("mount", "first:w"),
        ("unmount", "second:w"),
        ("dispose", "w"),
        ("mount", "second:w"),
    ]


def test_kind_change_unmounts_the_old_widget_with_its_own_handler() -> None:
    log = _LifecycleLog()
    specs = {"Lifecycle": _lifecycle_spec(), "Other": replace(_lifecycle_spec(), kind="Other")}
    engine = MountableEngine(
        specs,
        dispose_mountable=lambda mountable: log.entries.append(("dispose", mountable.name)),
    )
    node = engine.mount(
        _lifecycle({"name": "w", "on_unmount": log.unmount("old")}),
        slot_id=("root", "lifecycle", 5),
        call_site_id=914,
    )

    engine.update(node, UIElement(kind="Other", props={"name": "w", "on_mount": log.mount("new")}))

    assert log.entries == [("unmount", "old:w"), ("dispose", "w"), ("mount", "new:w")]


def test_disposing_a_subtree_unmounts_each_node_before_its_disposal() -> None:
    log = _LifecycleLog()
    engine = _lifecycle_engine(log)
    node = engine.mount(
        _lifecycle(
            {"name": "root"},
            _lifecycle(
                {"name": "branch", "on_unmount": log.unmount("u")},
                _lifecycle({"name": "leaf", "on_unmount": log.unmount("u")}),
            ),
        ),
        slot_id=("root", "lifecycle", 6),
        call_site_id=915,
    )

    engine.update(node, _lifecycle({"name": "root"}))

    assert log.entries == [
        ("unmount", "u:branch"),
        ("unmount", "u:leaf"),
        ("dispose", "leaf"),
        ("dispose", "branch"),
    ]


def test_raising_on_mount_leaves_the_node_fully_mounted() -> None:
    recorder = _ConnectRecorder()
    engine = _lifecycle_engine(_LifecycleLog(), connect_event_signal=recorder)
    mounted: list[_FakeLifecycleWidget] = []
    clicks: list[str] = []

    def on_mount(widget: _FakeLifecycleWidget) -> None:
        mounted.append(widget)
        raise RuntimeError("on_mount failed")

    with pytest.raises(RuntimeError, match="on_mount failed"):
        engine.mount(
            _lifecycle(
                {"name": "w", "on_click": lambda: clicks.append("click"), "on_mount": on_mount},
                _lifecycle({"name": "leaf"}),
            ),
            slot_id=("root", "lifecycle", 7),
            call_site_id=916,
        )

    (widget,) = mounted
    assert [child.name for child in widget.children] == ["leaf"]
    assert recorder.calls == [(widget, "on_click")]
    recorder.dispatchers[0]()
    assert clicks == ["click"]


def test_raising_on_unmount_still_disposes_the_widget() -> None:
    log = _LifecycleLog()
    engine = _lifecycle_engine(log)

    def on_unmount(_widget: _FakeLifecycleWidget) -> None:
        raise RuntimeError("on_unmount failed")

    node = engine.mount(
        _lifecycle({"name": "root"}, _lifecycle({"name": "leaf", "on_unmount": on_unmount})),
        slot_id=("root", "lifecycle", 8),
        call_site_id=917,
    )
    leaf = node.child_nodes[0].mountable

    with pytest.raises(RuntimeError, match="on_unmount failed"):
        engine.update(node, _lifecycle({"name": "root"}))

    assert log.entries == [("dispose", "leaf")]
    assert engine.current_event_callback(leaf, "on_click") is None


@dataclass
class _WidgetRef:
    """The usual ref pattern: ``on_mount`` stores the widget, ``on_unmount`` clears it."""

    widget: object | None = None

    def on_mount(self, widget: object) -> None:
        self.widget = widget

    def on_unmount(self, _widget: object) -> None:
        self.widget = None


def test_remount_leaves_a_ref_pointing_at_the_live_widget() -> None:
    ref = _WidgetRef()
    engine = _lifecycle_engine(_LifecycleLog())
    props = {"name": "w", "on_mount": ref.on_mount, "on_unmount": ref.on_unmount}
    node = engine.mount(_lifecycle(props), slot_id=("root", "lifecycle", 11), call_site_id=920)

    engine.update(node, _lifecycle({**props, "generation": 1}))

    assert ref.widget is node.mountable


def test_remount_unmounts_the_old_subtree_before_mounting_the_new_one() -> None:
    log = _LifecycleLog()
    engine = _lifecycle_engine(log)
    node = engine.mount(
        _lifecycle(
            {"name": "w", "on_mount": log.mount("m"), "on_unmount": log.unmount("u")},
            _lifecycle({"name": "leaf", "on_mount": log.mount("m"), "on_unmount": log.unmount("u")}),
        ),
        slot_id=("root", "lifecycle", 12),
        call_site_id=921,
    )
    log.entries.clear()

    engine.update(
        node,
        _lifecycle(
            {"name": "w", "generation": 1, "on_mount": log.mount("m"), "on_unmount": log.unmount("u")},
            _lifecycle({"name": "leaf", "on_mount": log.mount("m"), "on_unmount": log.unmount("u")}),
        ),
    )

    assert log.entries == [
        ("unmount", "u:w"),
        ("unmount", "u:leaf"),
        ("mount", "m:leaf"),
        ("dispose", "leaf"),
        ("dispose", "w"),
        ("mount", "m:w"),
    ]


def test_root_remount_calls_on_mount_after_placement_is_restored() -> None:
    events: list[str] = []
    engine = MountableEngine(
        {"Lifecycle": _lifecycle_spec()},
        capture_placement=lambda _widget: "placement",
        restore_placement=lambda widget, _placement: events.append(f"restore:{widget.generation}"),
    )
    node = engine.mount(
        _lifecycle({"name": "w", "on_mount": lambda widget: events.append(f"mount:{widget.generation}")}),
        slot_id=("root", "lifecycle", 13),
        call_site_id=922,
    )

    engine.update(
        node,
        _lifecycle(
            {"name": "w", "generation": 1, "on_mount": lambda widget: events.append(f"mount:{widget.generation}")}
        ),
    )

    assert events == ["mount:0", "restore:1", "mount:1"]


def test_swapping_siblings_leaves_a_ref_pointing_at_the_live_widget() -> None:
    ref = _WidgetRef()
    engine = _lifecycle_engine(_LifecycleLog())

    def child(name: str, call_site_id: int) -> UIElement:
        return UIElement(
            kind="Lifecycle",
            props={"name": name, "on_mount": ref.on_mount, "on_unmount": ref.on_unmount},
            call_site_id=call_site_id,
        )

    node = engine.mount(
        _lifecycle({"name": "root"}, child("a", 1)),
        slot_id=("root", "lifecycle", 14),
        call_site_id=923,
    )

    engine.update(node, _lifecycle({"name": "root"}, child("b", 2)))

    assert [child_node.mountable.name for child_node in node.child_nodes] == ["b"]
    assert ref.widget is node.child_nodes[0].mountable


def test_raising_on_unmount_still_commits_the_parent_and_disposes_every_removed_child() -> None:
    log = _LifecycleLog()
    engine = _lifecycle_engine(log)

    def on_unmount(_widget: _FakeLifecycleWidget) -> None:
        raise RuntimeError("on_unmount failed")

    node = engine.mount(
        _lifecycle(
            {"name": "root"},
            _lifecycle({"name": "a", "on_unmount": on_unmount}),
            _lifecycle({"name": "b", "on_unmount": log.unmount("u")}),
        ),
        slot_id=("root", "lifecycle", 15),
        call_site_id=924,
    )
    old_a = node.child_nodes[0].mountable

    with pytest.raises(RuntimeError, match="on_unmount failed"):
        engine.update(node, _lifecycle({"name": "root"}))

    assert log.entries == [("unmount", "u:b"), ("dispose", "a"), ("dispose", "b")]
    assert node.child_nodes == []
    assert node.mount_states == {}
    assert node.mountable.children == []

    engine.update(node, _lifecycle({"name": "root"}, _lifecycle({"name": "a", "on_mount": log.mount("m")})))

    assert node.child_nodes[0].mountable is not old_a
    assert log.entries[-1] == ("mount", "m:a")
    assert node.mountable.children == [node.child_nodes[0].mountable]


def test_raising_on_unmount_in_a_subtree_still_disposes_the_whole_subtree() -> None:
    log = _LifecycleLog()
    engine = _lifecycle_engine(log)

    def on_unmount(widget: _FakeLifecycleWidget) -> None:
        raise RuntimeError(f"on_unmount failed: {widget.name}")

    node = engine.mount(
        _lifecycle(
            {"name": "root"},
            _lifecycle(
                {"name": "branch", "on_unmount": on_unmount},
                _lifecycle({"name": "x", "on_unmount": on_unmount}),
                _lifecycle({"name": "y", "on_unmount": log.unmount("u")}),
            ),
        ),
        slot_id=("root", "lifecycle", 16),
        call_site_id=925,
    )

    with pytest.raises(ExceptionGroup) as raised:
        engine.update(node, _lifecycle({"name": "root"}))

    assert [str(error) for error in raised.value.exceptions] == [
        "on_unmount failed: branch",
        "on_unmount failed: x",
    ]
    assert log.entries == [
        ("unmount", "u:y"),
        ("dispose", "x"),
        ("dispose", "y"),
        ("dispose", "branch"),
    ]
    assert node.child_nodes == []


def test_raising_on_mount_of_an_added_child_still_commits_the_parent() -> None:
    engine = _lifecycle_engine(_LifecycleLog())
    node = engine.mount(_lifecycle({"name": "root"}), slot_id=("root", "lifecycle", 17), call_site_id=926)

    def on_mount(_widget: _FakeLifecycleWidget) -> None:
        raise RuntimeError("on_mount failed")

    with pytest.raises(RuntimeError, match="on_mount failed"):
        engine.update(node, _lifecycle({"name": "root"}, _lifecycle({"name": "c", "on_mount": on_mount})))

    (child,) = node.child_nodes
    assert node.mountable.children == [child.mountable]

    engine.update(node, _lifecycle({"name": "root"}, _lifecycle({"name": "c"})))

    assert node.child_nodes == [child]


class _SelfBuildingEngine(MountableEngine):
    """Builds its widgets itself and never calls the base ``_create_mountable``."""

    def _create_mountable(self, spec: UiWidgetSpec, effective_props: Any) -> object:
        return _FakeLifecycleWidget(name=f"built:{effective_props['name']}")


def test_on_mount_reaches_an_engine_that_overrides_create_mountable() -> None:
    log = _LifecycleLog()
    engine = _SelfBuildingEngine({"Lifecycle": _lifecycle_spec()})

    node = engine.mount(
        _lifecycle({"name": "w", "on_mount": log.mount("m")}),
        slot_id=("root", "lifecycle", 9),
        call_site_id=918,
    )

    assert node.mountable.name == "built:w"
    assert log.entries == [("mount", "m:built:w")]


def test_lifecycle_props_are_rejected_without_a_lifecycle_spec() -> None:
    engine = MountableEngine({"Lifecycle": replace(_lifecycle_spec(), lifecycle=None)})

    with pytest.raises(ValueError, match="unsupported prop 'on_mount'"):
        engine.mount(
            _lifecycle({"name": "w", "on_mount": lambda _widget: None}),
            slot_id=("root", "lifecycle", 10),
            call_site_id=919,
        )


_RENDERED_LIFECYCLE_SOURCE = '''
from typing import Any
from pyrolyze.api import MISSING, MissingType, PyrolyzeHandler, UIElement, call_native, pyrolyze, use_state

calls = []
setters = {}


def _element(**kwds: Any) -> UIElement:
    return UIElement(kind="Lifecycle", props=kwds)


@pyrolyze
def Box(
    name: str,
    *,
    generation: int | MissingType = MISSING,
    on_mount: PyrolyzeHandler[[Any], None] | MissingType = MISSING,
    on_unmount: PyrolyzeHandler[[Any], None] | MissingType = MISSING,
) -> None:
    call_native(_element)(name=name, generation=generation, on_mount=on_mount, on_unmount=on_unmount)


@pyrolyze
def app() -> None:
    shown, set_shown = use_state(True)
    tick, set_tick = use_state(0)
    generation, set_generation = use_state(0)
    setters["shown"] = set_shown
    setters["tick"] = set_tick
    setters["generation"] = set_generation
    with Box(
        "root",
        on_mount=lambda widget: calls.append(("mount", tick, widget)),
        on_unmount=lambda widget: calls.append(("unmount", tick, widget)),
    ):
        if shown:
            Box(
                "leaf",
                generation=generation,
                on_mount=lambda widget: calls.append(("mount", tick, widget)),
                on_unmount=lambda widget: calls.append(("unmount", tick, widget)),
            )
'''


@dataclass
class _RenderedLifecycleHost:
    """A ``RenderContext`` reconciled into a lifecycle engine after every flush."""

    ctx: Any
    engine: MountableEngine
    namespace: dict[str, Any]
    disposed: list[object]
    pending: list[Callable[[], None]] = field(default_factory=list)
    root: Any = None

    @property
    def calls(self) -> list[tuple[str, int, object]]:
        return self.namespace["calls"]

    def set(self, name: str, value: object) -> None:
        self.namespace["setters"][name](value)
        while self.pending:
            self.pending.pop(0)()
        self.reconcile()

    def reconcile(self) -> None:
        (element,) = self.ctx.committed_ui()
        if self.root is None:
            self.root = self.engine.mount(element)
        else:
            self.engine.update(self.root, element)


def _render_lifecycle_host(
    source: str = _RENDERED_LIFECYCLE_SOURCE, name: str = "mountable_engine_rendered_lifecycle"
) -> _RenderedLifecycleHost:
    from pyrolyze.compiler import load_transformed_namespace
    from pyrolyze.runtime import RenderContext, dirtyof

    namespace = load_transformed_namespace(
        source,
        module_name=f"tests.{name}",
        filename=f"/virtual/tests/{name}.py",
    )
    disposed: list[object] = []
    engine = MountableEngine({"Lifecycle": _lifecycle_spec()}, dispose_mountable=disposed.append)
    ctx = RenderContext()
    host = _RenderedLifecycleHost(ctx=ctx, engine=engine, namespace=namespace, disposed=disposed)
    ctx.set_flush_poster(host.pending.append)
    app = namespace["app"]
    ctx.mount(lambda: app._pyrolyze_meta._func(ctx, dirtyof()))
    host.reconcile()
    return host


def test_rendered_child_removal_calls_the_latest_on_unmount_once_with_the_widget() -> None:
    host = _render_lifecycle_host()
    root = host.root.mountable
    (leaf_node,) = host.root.child_nodes
    leaf = leaf_node.mountable
    assert host.calls == [("mount", 0, leaf), ("mount", 0, root)]

    host.set("tick", 1)
    host.set("shown", False)

    assert host.calls[2:] == [("unmount", 1, leaf)]
    assert host.disposed == [leaf]
    assert root.children == []


def test_rendered_remount_unmounts_the_old_widget_and_mounts_the_new_one() -> None:
    host = _render_lifecycle_host()
    (old_node,) = host.root.child_nodes
    old_leaf = old_node.mountable

    host.set("generation", 1)

    (new_node,) = host.root.child_nodes
    new_leaf = new_node.mountable
    assert new_leaf is not old_leaf
    assert host.calls[2:] == [("unmount", 0, old_leaf), ("mount", 0, new_leaf)]
    assert host.disposed == [old_leaf]


def test_rendered_root_close_unmounts_the_tree_after_the_render_context_retires() -> None:
    host = _render_lifecycle_host()
    root = host.root.mountable
    (leaf_node,) = host.root.child_nodes
    leaf = leaf_node.mountable
    host.set("tick", 1)

    host.ctx.unmount()
    host.engine.unmount(host.root)

    assert host.calls[2:] == [("unmount", 1, root), ("unmount", 1, leaf)]
    assert host.disposed == [leaf, root]
    assert host.engine.current_event_callback(root, "on_click") is None


_FORWARDED_LIFECYCLE_SOURCE = '''
from typing import Any
from pyrolyze.api import MISSING, MissingType, PyrolyzeHandler, UIElement, call_native, pyrolyze, use_state

calls = []
setters = {}


def _element(**kwds: Any) -> UIElement:
    return UIElement(kind="Lifecycle", props=kwds)


@pyrolyze
def Box(name: str, *, on_unmount: PyrolyzeHandler[[Any], None] | MissingType = MISSING) -> None:
    call_native(_element)(name=name, on_unmount=on_unmount)


@pyrolyze
def Middle(name: str, *, on_unmount: PyrolyzeHandler[[Any], None] | MissingType = MISSING) -> None:
    Box(name, on_unmount=on_unmount)


@pyrolyze
def Outer(name: str, *, on_unmount: PyrolyzeHandler[[Any], None] | MissingType = MISSING) -> None:
    Middle(name, on_unmount=on_unmount)


@pyrolyze
def app() -> None:
    shown, set_shown = use_state(True)
    tick, set_tick = use_state(0)
    setters["shown"] = set_shown
    setters["tick"] = set_tick
    with Box("root"):
        if shown:
            Outer("leaf", on_unmount=lambda widget: calls.append(("unmount", tick, widget)))
'''


def test_rendered_child_removal_calls_an_on_unmount_forwarded_through_components() -> None:
    host = _render_lifecycle_host(_FORWARDED_LIFECYCLE_SOURCE, "mountable_engine_forwarded_lifecycle")
    (leaf_node,) = host.root.child_nodes
    leaf = leaf_node.mountable

    host.set("tick", 1)
    host.set("shown", False)

    assert host.calls == [("unmount", 1, leaf)]
    assert host.disposed == [leaf]


def test_rendered_root_close_calls_an_on_unmount_forwarded_through_components() -> None:
    host = _render_lifecycle_host(_FORWARDED_LIFECYCLE_SOURCE, "mountable_engine_forwarded_lifecycle_close")
    root = host.root.mountable
    (leaf_node,) = host.root.child_nodes
    leaf = leaf_node.mountable
    host.set("tick", 1)

    host.ctx.unmount()
    host.engine.unmount(host.root)

    assert host.calls == [("unmount", 1, leaf)]
    assert host.disposed == [leaf, root]


def test_rendered_event_handler_of_a_live_widget_stops_after_it_is_dropped() -> None:
    from pyrolyze.compiler import load_transformed_namespace
    from pyrolyze.runtime import RenderContext, dirtyof

    namespace = load_transformed_namespace(
        """
from typing import Any
from pyrolyze.api import MISSING, MissingType, PyrolyzeHandler, UIElement, call_native, pyrolyze, use_state

clicks = []
setters = {}


def _element(**kwds: Any) -> UIElement:
    return UIElement(kind="Lifecycle", props=kwds)


@pyrolyze
def Box(name: str, *, on_click: PyrolyzeHandler[[], None] | MissingType = MISSING) -> None:
    call_native(_element)(name=name, on_click=on_click)


@pyrolyze
def app() -> None:
    armed, set_armed = use_state(True)
    setters["armed"] = set_armed
    if armed:
        Box("w", on_click=lambda: clicks.append("click"))
    else:
        Box("w")
""",
        module_name="tests.mountable_engine_rendered_event_retirement",
        filename="/virtual/tests/mountable_engine_rendered_event_retirement.py",
    )
    engine = MountableEngine({"Lifecycle": _lifecycle_spec()})
    ctx = RenderContext()
    pending: list[Callable[[], None]] = []
    ctx.set_flush_poster(pending.append)
    app = namespace["app"]
    ctx.mount(lambda: app._pyrolyze_meta._func(ctx, dirtyof()))
    node = engine.mount(ctx.committed_ui()[0])
    handler = engine.current_event_callback(node.mountable, "on_click")
    handler()

    namespace["setters"]["armed"](False)
    while pending:
        pending.pop(0)()
    engine.update(node, ctx.committed_ui()[0])

    assert namespace["clicks"] == ["click"]
    with pytest.raises(RuntimeError, match="event handler is inactive"):
        engine.current_event_callback(node.mountable, "on_click")()


def test_unmount_runs_on_unmount_parent_first_then_disposes_the_subtree() -> None:
    log = _LifecycleLog()
    engine = _lifecycle_engine(log)
    node = engine.mount(
        _lifecycle(
            {"name": "root", "on_unmount": log.unmount("u")},
            _lifecycle({"name": "leaf", "on_unmount": log.unmount("u")}),
        ),
        slot_id=("root", "lifecycle", 30),
        call_site_id=930,
    )

    engine.unmount(node)

    assert log.entries == [
        ("unmount", "u:root"),
        ("unmount", "u:leaf"),
        ("dispose", "leaf"),
        ("dispose", "root"),
    ]


def test_unmount_raises_handler_errors_after_the_whole_subtree_is_disposed() -> None:
    log = _LifecycleLog()
    engine = _lifecycle_engine(log)

    def fail(label: str) -> Callable[[object], None]:
        def on_unmount(_widget: object) -> None:
            raise RuntimeError(f"on_unmount failed: {label}")

        return on_unmount

    node = engine.mount(
        _lifecycle(
            {"name": "root", "on_unmount": fail("root")},
            _lifecycle({"name": "a", "on_unmount": fail("a")}),
            _lifecycle({"name": "b", "on_unmount": log.unmount("u")}),
        ),
        slot_id=("root", "lifecycle", 31),
        call_site_id=931,
    )

    with pytest.raises(ExceptionGroup) as raised:
        engine.unmount(node)

    assert [str(error) for error in raised.value.exceptions] == [
        "on_unmount failed: root",
        "on_unmount failed: a",
    ]
    assert log.entries == [
        ("unmount", "u:b"),
        ("dispose", "a"),
        ("dispose", "b"),
        ("dispose", "root"),
    ]
