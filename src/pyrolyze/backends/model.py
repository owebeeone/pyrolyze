"""Shared backend model types for generated UI libraries and mountable specs."""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Any, TypeVar

from frozendict import frozendict


class AccessorKind(StrEnum):
    METHOD = "method"
    QT_PROPERTY = "qt_property"
    TK_CONFIG = "tk_config"
    PYTHON_PROPERTY = "python_property"
    DPG_CONFIG = "dpg_config"
    DPG_VALUE = "dpg_value"


class PropMode(StrEnum):
    CREATE_ONLY = "create_only"
    CREATE_ONLY_REMOUNT = "create_only_remount"
    UPDATE_ONLY = "update_only"
    CREATE_UPDATE = "create_update"
    READONLY = "readonly"


class MethodMode(StrEnum):
    CREATE_ONLY = "create_only"
    CREATE_ONLY_REMOUNT = "create_only_remount"
    UPDATE_ONLY = "update_only"
    CREATE_UPDATE = "create_update"


class EventPayloadPolicy(StrEnum):
    NONE = "none"
    FIRST_ARG = "first_arg"
    # DearPyGui item ``callback`` is ``(sender, app_data, user_data)``; use ``app_data`` only.
    SECOND_ARG = "second_arg"
    ALL_ARGS = "all_args"


class FillPolicy(StrEnum):
    RETAIN_EFFECTIVE = "retain_effective"


class MountReplayKind(StrEnum):
    NONE = "none"
    INDEX = "index"
    ANCHOR_BEFORE = "anchor_before"


class MountMutationPolicy(StrEnum):
    REPLAY_THEN_SYNC = "replay_then_sync"
    SYNC_PREFERRED = "sync_preferred"
    PLACE_ONLY = "place_only"


class ChildPolicy(StrEnum):
    NONE = "none"
    ORDERED = "ordered"
    SINGLE = "single"


@dataclass(frozen=True, slots=True)
class TypeRef:
    expr: str
    value: object | None = None


@dataclass(frozen=True, slots=True)
class UiParamSpec:
    name: str
    annotation: TypeRef | None
    default_repr: str | None = None


@dataclass(frozen=True, slots=True)
class UiPropSpec:
    name: str
    annotation: TypeRef | None
    mode: PropMode
    constructor_name: str | None = None
    setter_kind: AccessorKind | None = None
    setter_name: str | None = None
    getter_kind: AccessorKind | None = None
    getter_name: str | None = None
    affects_identity: bool = False
    # Author-facing note on the prop, for generated documentation. ``None``
    # means no note. It has no runtime effect.
    doc: str | None = None


@dataclass(frozen=True, slots=True)
class UiMethodSpec:
    name: str
    mode: MethodMode
    params: tuple[UiParamSpec, ...]
    source_props: tuple[str, ...]
    fill_policy: FillPolicy
    constructor_equivalent: bool = False


@dataclass(frozen=True, slots=True)
class UiEventSpec:
    name: str
    signal_name: str
    payload_policy: EventPayloadPolicy = EventPayloadPolicy.NONE
    # Type expressions of the arguments the handler receives; empty means untyped.
    arg_types: tuple[str, ...] = ()
    # No-argument accessors walked from the widget to the object that owns the
    # signal, for example ``("selectionModel",)``; empty means the widget itself.
    source_path: tuple[str, ...] = ()


ON_MOUNT_PROP_NAME = "on_mount"
ON_UNMOUNT_PROP_NAME = "on_unmount"


@dataclass(frozen=True, slots=True)
class UiLifecycleSpec:
    """The lifecycle handler props a widget accepts.

    The ``mount_prop`` handler is called with the mountable once its props,
    methods, events and declared children exist; the ``unmount_prop`` handler
    is called with it before it is disposed. Neither is a widget prop: both are
    admitted like event handlers and never diffed.
    """

    mount_prop: str = ON_MOUNT_PROP_NAME
    unmount_prop: str = ON_UNMOUNT_PROP_NAME


@dataclass(frozen=True, slots=True)
class MountParamSpec:
    name: str
    annotation: TypeRef | None
    keyed: bool = False
    default_repr: str | None = None
    # Author-facing note on the mount parameter, for generated documentation.
    # ``None`` means no note. It has no runtime effect.
    doc: str | None = None


class OmittedMountArgument:
    """Stands for a keyed mount parameter whose default is not a usable value.

    Catalogs record some defaults as a placeholder (``'...'``) or as source that
    cannot be evaluated (``'Qt.Corner.TopRightCorner'``). Such a parameter keeps
    this marker in the instance key and is left out of the toolkit call, so the
    toolkit applies its own default. Use the ``OMITTED_MOUNT_ARGUMENT`` instance.
    """

    __slots__ = ()

    def __repr__(self) -> str:
        return "OMITTED_MOUNT_ARGUMENT"

    def __reduce__(self) -> str:
        return "OMITTED_MOUNT_ARGUMENT"


OMITTED_MOUNT_ARGUMENT = OmittedMountArgument()


@dataclass(frozen=True, slots=True)
class MountCallShape:
    """How a single-child mount point's apply method takes its arguments.

    ``child_first``: the mounted child is the first positional argument
    (``setCornerWidget(w, corner)``); otherwise it directly follows the keyed
    values (``QFormLayout.setWidget(row, role, widget)``). Keyed values are
    always passed positionally, in parameter order. ``keyword_values``: the
    non-keyed values are passed by keyword; otherwise positionally, in parameter
    order, after the keyed values and the child.
    """

    child_first: bool = True
    keyword_values: bool = False


@dataclass(frozen=True, slots=True)
class MountPointSpec:
    name: str
    accepted_produced_type: TypeRef
    params: tuple[MountParamSpec, ...] = ()
    min_children: int = 0
    max_children: int | None = None
    apply_method_name: str | None = None
    sync_method_name: str | None = None
    place_method_name: str | None = None
    append_method_name: str | None = None
    detach_method_name: str | None = None
    replay_kind: MountReplayKind = MountReplayKind.NONE
    prefer_sync: bool = False
    mutation_policy: MountMutationPolicy = MountMutationPolicy.REPLAY_THEN_SYNC
    small_delta_threshold: int | None = 8
    # ``None``: derive the shape at resolve time from the apply method's
    # signature (or the toolkit's signature registry for builtins); resolving
    # fails if no single shape can be read.
    apply_call_shape: MountCallShape | None = None

    def instance_key(self, values: dict[str, Any]) -> tuple[object, ...]:
        return (self.name, *(values[param.name] for param in self.params if param.keyed))


T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class MountState:
    mount_point: MountPointSpec
    instance_key: tuple[object, ...]
    values: frozendict[str, Any]
    objects: tuple[Any, ...]


@dataclass(frozen=True, slots=True)
class UiWidgetSpec:
    kind: str
    mounted_type_name: str
    constructor_params: frozendict[str, UiParamSpec]
    props: frozendict[str, UiPropSpec]
    methods: frozendict[str, UiMethodSpec]
    child_policy: ChildPolicy
    events: frozendict[str, UiEventSpec] = frozendict()
    mount_points: frozendict[str, MountPointSpec] = frozendict()
    default_child_mount_point_name: str | None = None
    default_attach_mount_point_names: tuple[str, ...] = ()
    # ``None`` means the widget accepts no lifecycle handler props.
    lifecycle: UiLifecycleSpec | None = None


@dataclass(frozen=True, slots=True)
class UiPropLearning:
    public: bool | None = None
    signature_annotation: TypeRef | None = None
    signature_default_repr: str | None = None


@dataclass(frozen=True, slots=True)
class UiMethodLearning:
    source_props: tuple[str, ...] | None = None
    fill_policy: FillPolicy | None = None
    mode: MethodMode | None = None
    constructor_equivalent: bool | None = None


@dataclass(frozen=True, slots=True)
class UiEventLearning:
    signal_name: str
    payload_policy: EventPayloadPolicy = EventPayloadPolicy.NONE
    # See ``UiEventSpec.arg_types`` and ``UiEventSpec.source_path``.
    arg_types: tuple[str, ...] = ()
    source_path: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class UiMountParamLearning:
    keyed: bool | None = None
    annotation: TypeRef | None = None
    default_repr: str | None = None


@dataclass(frozen=True, slots=True)
class UiMountPointLearning:
    public_name: str | None = None
    enabled: bool | None = None
    accepted_produced_type: TypeRef | None = None
    param_learnings: frozendict[str, UiMountParamLearning] = frozendict()
    default_child: bool | None = None
    default_attach_rank: int | None = None
    replay_kind: MountReplayKind | None = None
    append_method_name: str | None = None
    prefer_sync: bool | None = None
    mutation_policy: MountMutationPolicy | None = None
    small_delta_threshold: int | None = None


@dataclass(frozen=True, slots=True)
class UiWidgetLearning:
    public_name: str | None = None
    prop_learnings: frozendict[str, UiPropLearning] = frozendict()
    method_learnings: frozendict[str, UiMethodLearning] = frozendict()
    event_learnings: frozendict[str, UiEventLearning] = frozendict()
    mount_point_learnings: frozendict[str, UiMountPointLearning] = frozendict()
    # Mount this importable type instead of the discovered class (for example, a
    # backend adapter subclass that exposes the methods ``extra_props`` call).
    mounted_type_name: str | None = None
    # Props that discovery cannot see, declared in full by the learning.
    extra_props: frozendict[str, UiPropSpec] = frozendict()


@dataclass(frozen=True, slots=True)
class UiInterfaceEntry:
    public_name: str
    kind: str


@dataclass(frozen=True, slots=True)
class UiInterface:
    name: str
    owner: type[Any] | None
    entries: frozendict[str, UiInterfaceEntry]

    def bind_owner(self, owner: type[Any]) -> UiInterface:
        return replace(self, owner=owner)

    def build_element(self, public_name: str, /, **props: Any) -> Any:
        from pyrolyze.api import UIElement

        entry = self.entries[public_name]
        return UIElement(kind=entry.kind, props=dict(props))


__all__ = [
    "AccessorKind",
    "ChildPolicy",
    "EventPayloadPolicy",
    "FillPolicy",
    "MethodMode",
    "MountMutationPolicy",
    "MountReplayKind",
    "UiMountParamLearning",
    "UiMountPointLearning",
    "MountParamSpec",
    "MountPointSpec",
    "MountCallShape",
    "MountState",
    "OMITTED_MOUNT_ARGUMENT",
    "ON_MOUNT_PROP_NAME",
    "ON_UNMOUNT_PROP_NAME",
    "OmittedMountArgument",
    "PropMode",
    "TypeRef",
    "UiEventLearning",
    "UiEventSpec",
    "UiInterface",
    "UiInterfaceEntry",
    "UiLifecycleSpec",
    "UiMethodLearning",
    "UiMethodSpec",
    "UiParamSpec",
    "UiPropLearning",
    "UiPropSpec",
    "UiWidgetLearning",
    "UiWidgetSpec",
]
