from __future__ import annotations

"""Mountable-library extraction and code generation.

This tool currently discovers PySide6/Tkinter mountable classes and emits
`UiWidgetSpec`-backed UI libraries. The model type name is still widget-shaped
in code, but the generated surface now includes broader mountable classes and
mount-point metadata where the backend model can represent them.
"""

import argparse
import ast
import sys
from dataclasses import dataclass, replace
from functools import lru_cache
import importlib
import inspect
import keyword
import pkgutil
from pathlib import Path
import re
from typing import Any, Mapping, Sequence

from frozendict import frozendict

from pyrolyze.backends.model import (
    EventPayloadPolicy,
    FillPolicy,
    MethodMode,
    MountReplayKind,
    UiEventLearning,
    UiLifecycleSpec,
    UiMethodLearning,
    UiMountPointLearning,
    UiMountParamLearning,
    UiPropLearning,
    UiPropSpec,
    UiWidgetLearning,
)

# Every generated widget accepts the default lifecycle handler props.
_GENERATED_LIFECYCLE = UiLifecycleSpec()


@dataclass(frozen=True, slots=True)
class DiscoveredParameter:
    name: str
    kind: inspect._ParameterKind
    annotation_source: str | None
    default_source: str | None
    coerced_expression: str


@dataclass(frozen=True, slots=True)
class DiscoveredProperty:
    name: str
    type_name: str
    readable: bool
    writable: bool


@dataclass(frozen=True, slots=True)
class DiscoveredSetterMethod:
    owner_class_name: str
    name: str
    parameters: tuple[DiscoveredParameter, ...]


@dataclass(frozen=True, slots=True)
class DiscoveredMountPoint:
    name: str
    accepted_type_name: str
    params: tuple[DiscoveredParameter, ...] = ()
    keyed_param_names: frozenset[str] = frozenset()
    min_children: int = 0
    max_children: int | None = None
    apply_method_name: str | None = None
    sync_method_name: str | None = None
    place_method_name: str | None = None
    append_method_name: str | None = None
    detach_method_name: str | None = None
    replay_kind: MountReplayKind = MountReplayKind.NONE
    prefer_sync: bool = False
    default_child: bool | None = None
    default_attach_rank: int | None = None


@dataclass(frozen=True, slots=True)
class DiscoveredWidgetClass:
    module_name: str
    class_name: str
    public_name: str
    parameters: tuple[DiscoveredParameter, ...]
    properties: tuple[DiscoveredProperty, ...] = ()
    setter_methods: tuple[DiscoveredSetterMethod, ...] = ()
    mount_points: tuple[DiscoveredMountPoint, ...] = ()
    omitted_variadic_arguments: bool = False
    prop_learnings: frozendict[str, UiPropLearning] = frozendict()
    method_learnings: frozendict[str, UiMethodLearning] = frozendict()
    event_learnings: frozendict[str, UiEventLearning] = frozendict()
    mounted_type_name: str | None = None
    extra_props: frozendict[str, UiPropSpec] = frozendict()


def discover_modules(root_module_name: str) -> list[str]:
    root_module = importlib.import_module(root_module_name)
    module_names = [root_module.__name__]
    package_paths = getattr(root_module, "__path__", None)
    if package_paths is None:
        return module_names
    for module_info in pkgutil.walk_packages(package_paths, prefix=f"{root_module.__name__}."):
        if _should_skip_module(module_info.name):
            continue
        module_names.append(module_info.name)
    return sorted(set(module_names))


def discover_widget_classes(
    root_module_name: str,
    widget_base_specs: tuple[str, ...] | None = None,
) -> list[DiscoveredWidgetClass]:
    base_classes = _resolve_widget_bases(root_module_name, widget_base_specs)
    discovered: list[
        tuple[
            str,
            str,
            tuple[DiscoveredParameter, ...],
            tuple[DiscoveredProperty, ...],
            tuple[DiscoveredSetterMethod, ...],
            tuple[DiscoveredMountPoint, ...],
            bool,
        ]
    ] = []
    seen_classes: set[tuple[str, str]] = set()
    for module_name in discover_modules(root_module_name):
        try:
            module = importlib.import_module(module_name)
        except Exception:
            continue
        for _, candidate in inspect.getmembers(module, inspect.isclass):
            if candidate.__module__ != module.__name__:
                continue
            if candidate in base_classes and root_module_name.split(".", 1)[0] != "PySide6":
                continue
            if not any(issubclass(candidate, base_class) for base_class in base_classes):
                continue
            dedupe_key = (candidate.__module__, candidate.__qualname__)
            if dedupe_key in seen_classes:
                continue
            seen_classes.add(dedupe_key)
            discovered.append(
                (
                    candidate.__module__,
                    candidate.__name__,
                    _extract_parameters(root_module_name, candidate),
                    _extract_properties(root_module_name, candidate),
                    _extract_multiarg_setter_methods(root_module_name, candidate),
                    _extract_mount_points(root_module_name, candidate),
                    _has_variadic_parameters(root_module_name, candidate),
                )
            )
    ordered = sorted(discovered, key=lambda widget: (widget[1], widget[0]))
    public_names = _assign_public_names(root_module_name, [(module_name, class_name) for module_name, class_name, *_ in ordered])
    return [
        DiscoveredWidgetClass(
            module_name=module_name,
            class_name=class_name,
            public_name=public_name,
            parameters=parameters,
            properties=properties,
            setter_methods=setter_methods,
            mount_points=mount_points,
            omitted_variadic_arguments=omitted_variadic_arguments,
        )
        for (module_name, class_name, parameters, properties, setter_methods, mount_points, omitted_variadic_arguments), public_name in zip(
            ordered,
            public_names,
            strict=True,
        )
    ]


# Each toolkit's learnings overlay lives in its standalone backend distribution.
_BACKEND_LEARNINGS_MODULES: frozendict[str, str] = frozendict(
    {
        "PySide6": "pyrolyze_qt6.learnings",
        "tkinter": "pyrolyze_tk.learnings",
        "dearpygui": "pyrolyze_dearpygui.learnings",
    }
)


def load_learnings(root_module_name: str) -> frozendict[str, UiWidgetLearning]:
    """Return the backend learnings overlay for ``root_module_name``.

    A toolkit without a backend overlay has no learnings. For a toolkit with
    one, import and attribute errors propagate: generating a catalog without
    its learnings would silently drop the curated surface.
    """
    module_name = _BACKEND_LEARNINGS_MODULES.get(root_module_name.split(".", 1)[0])
    if module_name is None:
        return frozendict()
    learnings = importlib.import_module(module_name).LEARNINGS
    if isinstance(learnings, frozendict):
        return learnings
    return frozendict(learnings)


def apply_learnings(
    widgets: Sequence[DiscoveredWidgetClass],
    learnings: Mapping[str, UiWidgetLearning],
) -> list[DiscoveredWidgetClass]:
    resolved = _overlay_learnings(widgets, learnings)
    # Ordered mount ops are checked against the type the engine will mount,
    # which a learning may replace with an adapter subclass.
    return [
        replace(widget, mount_points=_usable_pyside6_mount_points(widget))
        if widget.module_name.split(".", 1)[0] == "PySide6"
        else widget
        for widget in resolved
    ]


def _overlay_learnings(
    widgets: Sequence[DiscoveredWidgetClass],
    learnings: Mapping[str, UiWidgetLearning],
) -> list[DiscoveredWidgetClass]:
    resolved: list[DiscoveredWidgetClass] = []
    for widget in widgets:
        widget_learning = _learning_for(learnings, widget.module_name, widget.class_name)
        event_learnings = _inherited_event_learnings(widget, widget_learning, learnings)
        if widget_learning is None:
            resolved.append(
                replace(widget, event_learnings=event_learnings) if event_learnings else widget
            )
            continue
        resolved.append(
            replace(
                widget,
                public_name=widget_learning.public_name or widget.public_name,
                prop_learnings=widget_learning.prop_learnings,
                method_learnings=widget_learning.method_learnings,
                event_learnings=event_learnings,
                mounted_type_name=widget_learning.mounted_type_name,
                extra_props=widget_learning.extra_props,
                mount_points=_apply_mount_point_learnings(
                    widget.mount_points,
                    widget_learning.mount_point_learnings,
                ),
            )
        )
    return resolved


def _learning_for(
    learnings: Mapping[str, UiWidgetLearning],
    module_name: str,
    class_name: str,
) -> UiWidgetLearning | None:
    """Return the learning keyed ``module:Class``, else the one keyed ``Class``."""
    widget_learning = learnings.get(f"{module_name}:{class_name}")
    if widget_learning is None:
        widget_learning = learnings.get(class_name)
    return widget_learning


def _inherited_event_learnings(
    widget: DiscoveredWidgetClass,
    widget_learning: UiWidgetLearning | None,
    learnings: Mapping[str, UiWidgetLearning],
) -> frozendict[str, UiEventLearning]:
    """Merge event learnings along the widget class's MRO, nearest class winning.

    The widget's own learning is found by its discovered module and name; each
    base class's by its ``__module__`` and ``__name__``. A widget class that
    cannot be imported keeps only its own events.
    """
    merged: dict[str, UiEventLearning] = {}
    for base in reversed(_base_classes(widget)):
        base_learning = _learning_for(learnings, base.__module__, base.__name__)
        if base_learning is not None:
            merged.update(base_learning.event_learnings)
    if widget_learning is not None:
        merged.update(widget_learning.event_learnings)
    if not merged:
        return frozendict()
    if widget_learning is not None and merged == dict(widget_learning.event_learnings):
        return widget_learning.event_learnings
    return frozendict(merged)


def _base_classes(widget: DiscoveredWidgetClass) -> tuple[type[Any], ...]:
    """Return the widget class's MRO without the class itself and ``object``."""
    try:
        widget_class = getattr(importlib.import_module(widget.module_name), widget.class_name)
    except (ImportError, AttributeError):
        return ()
    if not isinstance(widget_class, type):
        return ()
    return tuple(base for base in widget_class.__mro__[1:] if base is not object)


def _apply_mount_point_learnings(
    mount_points: Sequence[DiscoveredMountPoint],
    learnings: Mapping[str, UiMountPointLearning],
) -> tuple[DiscoveredMountPoint, ...]:
    resolved: list[DiscoveredMountPoint] = []
    for mount_point in mount_points:
        learning = learnings.get(mount_point.name)
        if learning is None:
            resolved.append(mount_point)
            continue
        if learning.enabled is False:
            continue
        keyed_param_names = set(mount_point.keyed_param_names)
        updated_params: list[DiscoveredParameter] = []
        for parameter in mount_point.params:
            param_learning = learning.param_learnings.get(parameter.name)
            if param_learning is None:
                updated_params.append(parameter)
                continue
            if param_learning.keyed is True:
                keyed_param_names.add(parameter.name)
            elif param_learning.keyed is False:
                keyed_param_names.discard(parameter.name)
            updated_params.append(
                replace(
                    parameter,
                    annotation_source=(
                        param_learning.annotation.expr
                        if param_learning.annotation is not None
                        else parameter.annotation_source
                    ),
                    default_source=(
                        param_learning.default_repr
                        if param_learning.default_repr is not None
                        else parameter.default_source
                    ),
                )
            )
        # A learning may declare a mount parameter discovery cannot see (for
        # example a ``**kw`` tab option); it is passed by keyword.
        discovered_names = {parameter.name for parameter in mount_point.params}
        for name, param_learning in learning.param_learnings.items():
            if name in discovered_names:
                continue
            if param_learning.keyed is True:
                keyed_param_names.add(name)
            updated_params.append(
                DiscoveredParameter(
                    name=name,
                    kind=inspect.Parameter.KEYWORD_ONLY,
                    annotation_source=(
                        param_learning.annotation.expr if param_learning.annotation is not None else "Any"
                    ),
                    default_source=param_learning.default_repr or "None",
                    coerced_expression=name,
                )
            )
        resolved.append(
            replace(
                mount_point,
                name=learning.public_name or mount_point.name,
                accepted_type_name=(
                    learning.accepted_produced_type.expr
                    if learning.accepted_produced_type is not None
                    else mount_point.accepted_type_name
                ),
                params=tuple(updated_params),
                keyed_param_names=frozenset(keyed_param_names),
                append_method_name=(
                    learning.append_method_name
                    if learning.append_method_name is not None
                    else mount_point.append_method_name
                ),
                replay_kind=learning.replay_kind or mount_point.replay_kind,
                prefer_sync=(
                    learning.prefer_sync
                    if learning.prefer_sync is not None
                    else mount_point.prefer_sync
                ),
                default_child=learning.default_child,
                default_attach_rank=learning.default_attach_rank,
            )
        )
    return tuple(resolved)


def infer_pyside6_learnings(
    widgets: Sequence[DiscoveredWidgetClass],
) -> frozendict[str, UiWidgetLearning]:
    learned_widgets: dict[str, UiWidgetLearning] = {}
    for widget in widgets:
        method_learnings: dict[str, UiMethodLearning] = {}
        for method in widget.setter_methods:
            learned = _infer_pyside6_method_learning(widget, method)
            if learned is None:
                continue
            method_learnings[method.name] = learned
        if method_learnings:
            learned_widgets[widget.class_name] = UiWidgetLearning(
                method_learnings=frozendict(method_learnings)
            )
    return frozendict(learned_widgets)


_PYSIDE6_BLOCKED_METHOD_NAMES = frozenset(
    {
        "setParent",
        "setTabOrder",
        "setIndexWidget",
        "setItemDelegate",
        "setItemDelegateForColumn",
        "setItemDelegateForRow",
        "setCellWidget",
        "setItemWidget",
        "setCornerWidget",
        "setMenu",
        "setLayout",
        "setModel",
        "setModelColumn",
        "setSelectionModel",
        "setRootModelIndex",
        "setHidden",
        "setViewport",
        "setCentralWidget",
        "setWidget",
    }
)

_PYSIDE6_BLOCKED_TYPE_FRAGMENTS = (
    "QWidget",
    "QLayout",
    "QModelIndex",
    "QPersistentModelIndex",
    "QAbstractItemModel",
    "QItemSelectionModel",
    "QAbstractItemDelegate",
    "QCompleter",
    "QValidator",
    "QMenu",
    "QAction",
)

_PYSIDE6_DIRECT_METHOD_PROP_CANDIDATES = {
    "setRange": ("minimum", "maximum"),
    "setMinimumSize": ("minimumWidth", "minimumHeight"),
    "setMaximumSize": ("maximumWidth", "maximumHeight"),
}

_PYSIDE6_FALLBACK_PARAM_NAME_MAP = {
    "w": "width",
    "h": "height",
    "min": "minimum",
    "max": "maximum",
    "minw": "min_width",
    "minh": "min_height",
    "maxw": "max_width",
    "maxh": "max_height",
    "f": "flag",
}

_PYSIDE6_MOUNT_TYPE_QUALIFIERS = {
    "QAction": "PySide6.QtGui.QAction",
    "QLayout": "PySide6.QtWidgets.QLayout",
    "QMenu": "PySide6.QtWidgets.QMenu",
    "QMenuBar": "PySide6.QtWidgets.QMenuBar",
    "QStatusBar": "PySide6.QtWidgets.QStatusBar",
    "QWidget": "PySide6.QtWidgets.QWidget",
}

_PYSIDE6_SINGLE_MOUNT_METHODS = {
    "setCentralWidget": ("central_widget", "PySide6.QtWidgets.QWidget"),
    "setCornerWidget": ("corner_widget", "PySide6.QtWidgets.QWidget"),
    "setLayout": ("layout", None),
    "setMenu": ("menu", "PySide6.QtWidgets.QMenu"),
    "setMenuBar": ("menu_bar", "PySide6.QtWidgets.QMenuBar"),
    "setMenuWidget": ("menu_widget", "PySide6.QtWidgets.QWidget"),
    "setStatusBar": ("status_bar", "PySide6.QtWidgets.QStatusBar"),
    "setTitleBarWidget": ("title_bar_widget", "PySide6.QtWidgets.QWidget"),
    "setViewport": ("viewport", "PySide6.QtWidgets.QWidget"),
    "setWidget": ("widget", None),
}

_PYSIDE6_ORDERED_MOUNT_FAMILIES = (
    ("action", "addAction", "insertAction", "removeAction", "PySide6.QtGui.QAction"),
    ("layout", "addLayout", "insertLayout", "removeItem", "PySide6.QtWidgets.QLayout"),
    ("tab", "addTab", "insertTab", "removeTab", "PySide6.QtWidgets.QWidget"),
    ("widget", "addWidget", "insertWidget", "removeWidget", "PySide6.QtWidgets.QWidget"),
)

# Ordered placement passes only the child (and an index or anchor), never mount
# params, so these families take none; the mounted type supplies the rest
# (for example a tab label).
_PYSIDE6_PARAMLESS_MOUNT_FAMILIES = frozenset({"tab"})

_PYSIDE6_KEYED_MOUNT_PARAM_NAMES = frozenset(
    {
        "area",
        "column",
        "corner",
        "position",
        "role",
        "row",
        "section",
        "side",
    }
)

_PYSIDE6_IGNORED_ORDERING_PARAM_NAMES = frozenset({"before", "index", "pos", "position"})


def _infer_pyside6_method_learning(
    widget: DiscoveredWidgetClass,
    method: DiscoveredSetterMethod,
) -> UiMethodLearning | None:
    if method.name in _PYSIDE6_BLOCKED_METHOD_NAMES:
        return None
    if _pyside6_method_uses_blocked_types(method):
        return None
    source_props, constructor_equivalent = _infer_pyside6_source_props(widget, method)
    return UiMethodLearning(
        source_props=source_props,
        fill_policy=FillPolicy.RETAIN_EFFECTIVE,
        mode=MethodMode.CREATE_UPDATE,
        constructor_equivalent=constructor_equivalent,
    )


def _pyside6_method_uses_blocked_types(method: DiscoveredSetterMethod) -> bool:
    for parameter in method.parameters:
        if parameter.name.startswith("arg__"):
            return True
        annotation_source = parameter.annotation_source or ""
        if any(fragment in annotation_source for fragment in _PYSIDE6_BLOCKED_TYPE_FRAGMENTS):
            return True
    return False


def _infer_pyside6_source_props(
    widget: DiscoveredWidgetClass,
    method: DiscoveredSetterMethod,
) -> tuple[tuple[str, ...], bool]:
    direct = _infer_pyside6_direct_source_props(widget, method)
    if direct is not None:
        return direct, True
    return _default_pyside6_source_props(method), False


def _infer_pyside6_direct_source_props(
    widget: DiscoveredWidgetClass,
    method: DiscoveredSetterMethod,
) -> tuple[str, ...] | None:
    author_settable_names = _pyside6_author_settable_names(widget)
    candidate = _PYSIDE6_DIRECT_METHOD_PROP_CANDIDATES.get(method.name)
    if candidate is None:
        return None
    if len(candidate) != len(method.parameters):
        return None
    if all(name in author_settable_names for name in candidate):
        return candidate
    return None


def _pyside6_author_settable_names(widget: DiscoveredWidgetClass) -> set[str]:
    author_settable = {parameter.name for parameter in widget.parameters}
    author_settable.update(prop.name for prop in widget.properties if prop.writable)
    return author_settable


def _pyside6_author_settable_names_from_class(widget_class: type[Any]) -> set[str]:
    return {
        prop.name
        for prop in _extract_qt_properties(widget_class)
        if prop.writable
    }


def _infer_pyside6_prefixed_source_props(
    method: DiscoveredSetterMethod,
) -> tuple[str, ...]:
    prefix = _to_snake_case(method.name[3:] or method.name)
    return tuple(
        f"{prefix}_{_normalized_pyside6_method_param_name(parameter.name)}"
        for parameter in method.parameters
    )


def _default_source_props_for_method(
    package_name: str,
    widget: DiscoveredWidgetClass,
    method: DiscoveredSetterMethod,
) -> tuple[str, ...]:
    if package_name == "PySide6":
        return _default_pyside6_source_props_for_widget(widget, method)
    if package_name == "tkinter":
        return _default_tkinter_source_props(method)
    return tuple(parameter.name for parameter in method.parameters)


def _default_pyside6_source_props_for_widget(
    widget: DiscoveredWidgetClass,
    method: DiscoveredSetterMethod,
) -> tuple[str, ...]:
    direct = _infer_pyside6_direct_source_props(widget, method)
    if direct is not None:
        return direct
    return _default_pyside6_source_props(method)


def _default_pyside6_source_props(
    method: DiscoveredSetterMethod,
) -> tuple[str, ...]:
    if len(method.parameters) == 1:
        return (_default_pyside6_single_arg_source_prop(method),)
    return _infer_pyside6_prefixed_source_props(method)


def _default_tkinter_source_props(
    method: DiscoveredSetterMethod,
) -> tuple[str, ...]:
    if len(method.parameters) == 1:
        return (_default_tkinter_single_arg_source_prop(method),)
    return tuple(parameter.name for parameter in method.parameters)


def _default_pyside6_single_arg_source_prop(
    method: DiscoveredSetterMethod,
) -> str:
    if method.name.startswith("set") and len(method.name) > 3:
        suffix = method.name[3:]
        return suffix[:1].lower() + suffix[1:]
    if method.parameters:
        return method.parameters[0].name
    return method.name


def _default_tkinter_single_arg_source_prop(
    method: DiscoveredSetterMethod,
) -> str:
    if method.name == "set" and method.parameters:
        return _to_snake_case(method.parameters[0].name)
    if method.name.startswith("set") and len(method.name) > 3:
        return _to_snake_case(method.name[3:])
    if method.parameters:
        return _to_snake_case(method.parameters[0].name)
    return _to_snake_case(method.name)


def _is_viable_pyside6_single_arg_setter(
    widget_class: type[Any],
    method: DiscoveredSetterMethod,
    author_settable_names: set[str],
    property_names: set[str],
) -> bool:
    source_prop = _default_pyside6_single_arg_source_prop(method)
    if source_prop in property_names:
        return False
    if source_prop in author_settable_names:
        return True
    getter_candidates = (
        source_prop,
        f"is{_to_pascal_case(source_prop)}",
    )
    return any(callable(getattr(widget_class, getter_name, None)) for getter_name in getter_candidates)


def _to_pascal_case(name: str) -> str:
    if "_" in name:
        return "".join(part[:1].upper() + part[1:] for part in name.split("_") if part)
    return name[:1].upper() + name[1:]


def _normalized_pyside6_method_param_name(name: str) -> str:
    return _PYSIDE6_FALLBACK_PARAM_NAME_MAP.get(name, _to_snake_case(name))


def generate_pyside6_learnings_source(
    learnings: Mapping[str, UiWidgetLearning],
) -> str:
    lines = [
        '"""Manual learnings for the PySide6 backend extraction pipeline."""',
        "",
        "from __future__ import annotations",
        "",
        "from frozendict import frozendict",
        "",
        "from pyrolyze.backends.model import EventPayloadPolicy, FillPolicy, MethodMode, MountReplayKind, UiEventLearning, UiMethodLearning, UiMountPointLearning, UiMountParamLearning, UiPropLearning, TypeRef, UiWidgetLearning",
        "",
        "LEARNINGS: frozendict[str, UiWidgetLearning] = frozendict(",
        "    {",
    ]
    for widget_name in sorted(learnings):
        widget_learning = learnings[widget_name]
        lines.extend(
            [
                f'        "{widget_name}": UiWidgetLearning(',
                "            prop_learnings=frozendict(",
                "                {",
            ]
        )
        for prop_name in sorted(widget_learning.prop_learnings):
            learning = widget_learning.prop_learnings[prop_name]
            lines.extend(
                [
                    f'                    "{prop_name}": UiPropLearning(',
                    f"                        public={learning.public!r},",
                    f"                        signature_annotation={_render_type_ref(learning.signature_annotation.expr) if learning.signature_annotation is not None else 'None'},",
                    f"                        signature_default_repr={learning.signature_default_repr!r},",
                    "                    ),",
                ]
            )
        lines.extend(
            [
                "                }",
                "            ),",
                "            method_learnings=frozendict(",
                "                {",
            ]
        )
        for method_name in sorted(widget_learning.method_learnings):
            learning = widget_learning.method_learnings[method_name]
            lines.extend(
                [
                    f'                    "{method_name}": UiMethodLearning(',
                    f"                        source_props={_render_string_tuple(learning.source_props or ())},",
                    f"                        fill_policy=FillPolicy.{(learning.fill_policy or FillPolicy.RETAIN_EFFECTIVE).name},",
                    f"                        mode=MethodMode.{(learning.mode or MethodMode.CREATE_UPDATE).name},",
                    f"                        constructor_equivalent={(learning.constructor_equivalent if learning.constructor_equivalent is not None else False)!r},",
                    "                    ),",
                ]
            )
        lines.extend(
            [
                "                }",
                "            ),",
                "            event_learnings=frozendict(",
                "                {",
            ]
        )
        for event_name in sorted(widget_learning.event_learnings):
            learning = widget_learning.event_learnings[event_name]
            lines.extend(
                [
                    f'                    "{event_name}": UiEventLearning(',
                    f'                        signal_name="{learning.signal_name}",',
                    f"                        payload_policy=EventPayloadPolicy.{learning.payload_policy.name},",
                    *_render_optional_event_fields(learning, "                        "),
                    "                    ),",
                ]
            )
        lines.extend(
            [
                "                }",
                "            ),",
                "            mount_point_learnings=frozendict(",
                "                {",
            ]
        )
        for mount_name in sorted(widget_learning.mount_point_learnings):
            learning = widget_learning.mount_point_learnings[mount_name]
            lines.extend(
                [
                    f'                    "{mount_name}": UiMountPointLearning(',
                    f"                        public_name={learning.public_name!r},",
                    f"                        enabled={learning.enabled!r},",
                    f"                        accepted_produced_type={_render_type_ref(learning.accepted_produced_type.expr) if learning.accepted_produced_type is not None else 'None'},",
                    "                        param_learnings=frozendict(",
                    "                            {",
                ]
            )
            for param_name in sorted(learning.param_learnings):
                param_learning = learning.param_learnings[param_name]
                lines.extend(
                    [
                        f'                                "{param_name}": UiMountParamLearning(',
                        f"                                    keyed={param_learning.keyed!r},",
                        f"                                    annotation={_render_type_ref(param_learning.annotation.expr) if param_learning.annotation is not None else 'None'},",
                        f"                                    default_repr={param_learning.default_repr!r},",
                        "                                ),",
                    ]
                )
            lines.extend(
                [
                    "                            }",
                    "                        ),",
                    f"                        default_child={learning.default_child!r},",
                    f"                        default_attach_rank={learning.default_attach_rank!r},",
                    f"                        replay_kind={f'MountReplayKind.{learning.replay_kind.name}' if learning.replay_kind is not None else 'None'},",
                    f"                        append_method_name={learning.append_method_name!r},",
                    f"                        prefer_sync={learning.prefer_sync!r},",
                    "                    ),",
                ]
            )
        lines.extend(
            [
                "                }",
                "            )",
                "        ),",
            ]
        )
    lines.extend(
        [
            "    }",
            ")",
            "",
        ]
    )
    return "\n".join(lines)


def generate_library_source(
    root_module_name: str,
    widgets: Sequence[DiscoveredWidgetClass],
) -> str:
    return _generate_library_source(root_module_name, widgets, _assign_kind_names(root_module_name, widgets))


def _generate_library_source(
    root_module_name: str,
    widgets: Sequence[DiscoveredWidgetClass],
    kind_names: Mapping[tuple[str, str], str],
) -> str:
    package_name = root_module_name.split(".", 1)[0]
    class_name = _library_class_name(package_name)
    lines = [
        "#@pyrolyze",
        "",
        '"""Generated UI interface stubs for discovered widgets."""',
        "",
        "from __future__ import annotations",
        "",
        f"import {package_name}",
        *(["from pyrolyze import motion as _motion"] if any("motion" in w.extra_props for w in widgets) else []),
        "",
        "from typing import Any, ClassVar",
        "",
        "from frozendict import frozendict",
        "",
        "from pyrolyze.api import MISSING, MissingType, MountSelector, PyrolyzeHandler, UIElement, call_native, pyrolyze, ui_interface",
        "from pyrolyze.backends.model import (",
        "    AccessorKind,",
        "    ChildPolicy,",
        "    EventPayloadPolicy,",
        "    FillPolicy,",
        "    MethodMode,",
        "    MountReplayKind,",
        "    MountParamSpec,",
        "    MountPointSpec,",
        "    PropMode,",
        "    TypeRef,",
        "    UiEventSpec,",
        "    UiInterface,",
        "    UiInterfaceEntry,",
        "    UiLifecycleSpec,",
        "    UiMethodSpec,",
        "    UiParamSpec,",
        "    UiPropSpec,",
        "    UiWidgetSpec,",
        ")",
        "",
        "",
        "@ui_interface",
        f"class {class_name}:",
        f'    ROOT_MODULE: ClassVar[str] = "{root_module_name}"',
        "",
        "    UI_INTERFACE: ClassVar[UiInterface] = UiInterface(",
        f'        name="{class_name}",',
        "        owner=None,",
        "        entries=frozendict({",
    ]
    lines.extend(_render_ui_interface_entries(widgets, kind_names))
    lines.extend(
        [
            "        }),",
            "    )",
            "",
            "    WIDGET_SPECS: ClassVar[frozendict[str, UiWidgetSpec]] = frozendict({",
        ]
    )
    lines.extend(_render_widget_specs(root_module_name, widgets, kind_names))
    lines.extend(
        [
            "    })",
        ]
    )
    lines.extend(_render_mount_selectors(widgets))
    if package_name == "PySide6" and any(widget.properties for widget in widgets):
        lines.extend(
            [
                "",
                '    QT_PROPERTY_GETTER: ClassVar[str] = "property"',
                '    QT_PROPERTY_SETTER: ClassVar[str] = "setProperty"',
            ]
        )
    lines.extend(
        [
            "",
            "    @classmethod",
            "    # NOTE: a trailing `kwds` parameter enables PyRolyze's tail kwds optimization.",
            "    # The compiler lowers matching wrappers so only actually passed arguments",
            "    # are forwarded into `UIElement.props`. See",
            "    # docs/design/Packed_Kwds_UI_Interface_Optimization.md.",
            "    def __element(cls, *, kind: str, kwds: dict[str, Any]) -> UIElement:",
            "        return UIElement(kind=kind, props=dict(kwds))",
        ]
    )
    for widget in widgets:
        lines.extend(_render_widget_method(package_name, widget, kind_names))
    return "\n".join(lines) + "\n"


def _render_ui_interface_entries(
    widgets: Sequence[DiscoveredWidgetClass],
    kind_names: Mapping[tuple[str, str], str],
) -> list[str]:
    return [
        f'            "{widget.public_name}": UiInterfaceEntry(public_name="{widget.public_name}", kind="{kind_names[(widget.module_name, widget.class_name)]}"),'
        for widget in widgets
    ]


def _render_mount_selectors(widgets: Sequence[DiscoveredWidgetClass]) -> list[str]:
    names = sorted(
        {
            mount_point.name
            for widget in widgets
            for mount_point in widget.mount_points
            if mount_point.name.isidentifier()
        }
    )
    lines = ["", "    class mounts:"]
    if not names:
        lines.append("        pass")
        return lines
    for name in names:
        lines.append(f'        {name} = MountSelector.named("{name}")')
    return lines


def _render_widget_specs(
    root_module_name: str,
    widgets: Sequence[DiscoveredWidgetClass],
    kind_names: Mapping[tuple[str, str], str],
) -> list[str]:
    package_name = root_module_name.split(".", 1)[0]
    lines: list[str] = []
    for widget in widgets:
        lines.extend(_render_single_widget_spec(package_name, widget, kind_names))
    return lines


def _render_single_widget_spec(
    package_name: str,
    widget: DiscoveredWidgetClass,
    kind_names: Mapping[tuple[str, str], str],
) -> list[str]:
    default_child_mount_point_name = _infer_default_child_mount_point_name(package_name, widget.mount_points)
    default_attach_mount_point_names = _infer_default_attach_mount_point_names(package_name, widget.mount_points)
    kind_name = kind_names[(widget.module_name, widget.class_name)]
    lines = [
        f'        "{kind_name}": UiWidgetSpec(',
        f'            kind="{kind_name}",',
        f'            mounted_type_name="{widget.mounted_type_name or f"{widget.module_name}.{widget.class_name}"}",',
        "            constructor_params=frozendict({",
    ]
    lines.extend(_render_constructor_params(widget.parameters))
    lines.extend(
        [
            "            }),",
            "            props=frozendict({",
        ]
    )
    lines.extend(_render_widget_props(package_name, widget))
    lines.extend(
        [
            "            }),",
            "            methods=frozendict({",
        ]
    )
    lines.extend(_render_widget_methods(package_name, widget))
    lines.extend(
        [
            "            }),",
            "            events=frozendict({",
        ]
    )
    lines.extend(_render_widget_events(widget.event_learnings))
    lines.extend(
        [
            "            }),",
            "            mount_points=frozendict({",
        ]
    )
    lines.extend(_render_mount_points(widget.mount_points))
    lines.extend(
        [
            "            }),",
            f"            default_child_mount_point_name={default_child_mount_point_name!r},",
            f"            default_attach_mount_point_names={default_attach_mount_point_names!r},",
            "            child_policy=ChildPolicy.NONE,",
            "            lifecycle=UiLifecycleSpec(),",
            "        ),",
        ]
    )
    return lines


def _render_constructor_params(parameters: Sequence[DiscoveredParameter]) -> list[str]:
    return [
        (
            f'                "{parameter.name}": UiParamSpec('
            f'name="{parameter.name}", annotation={_render_type_ref(parameter.annotation_source)}, '
            f"default_repr={parameter.default_source!r}),"
        )
        for parameter in parameters
    ]


def _render_widget_props(package_name: str, widget: DiscoveredWidgetClass) -> list[str]:
    constructor_params = {parameter.name: parameter for parameter in widget.parameters}
    properties = {prop.name: prop for prop in widget.properties}
    prop_names = tuple(dict.fromkeys([*constructor_params, *properties]))
    lines: list[str] = []
    for prop_name in prop_names:
        learning = widget.prop_learnings.get(prop_name)
        if learning is not None and learning.public is False:
            continue
        parameter = constructor_params.get(prop_name)
        discovered_property = properties.get(prop_name)
        annotation_source = (
            parameter.annotation_source
            if parameter is not None
            else discovered_property.type_name if discovered_property is not None else None
        )
        lines.append(
            f'                "{prop_name}": UiPropSpec('
            f'name="{prop_name}", '
            f"annotation={_render_type_ref(annotation_source)}, "
            f"mode={_render_prop_mode(parameter is not None, discovered_property)}, "
            f"constructor_name={repr(parameter.name) if parameter is not None else 'None'}, "
            f"setter_kind={_render_setter_kind(package_name, discovered_property)}, "
            f"setter_name={_render_setter_name(package_name, discovered_property)}, "
            f"getter_kind={_render_getter_kind(package_name, discovered_property)}, "
            f"getter_name={_render_getter_name(package_name, discovered_property)}, "
            f"affects_identity={_render_affects_identity(parameter is not None, discovered_property)}),"
        )
    for method in widget.setter_methods:
        learning = widget.method_learnings.get(method.name)
        source_props = (
            learning.source_props
            if learning is not None and learning.source_props is not None
            else _default_source_props_for_method(package_name, widget, method)
        )
        mode = (
            learning.mode
            if learning is not None and learning.mode is not None
            else MethodMode.CREATE_UPDATE
        )
        if len(source_props) != len(method.parameters):
            raise ValueError(
                f"{widget.class_name}.{method.name} maps {len(method.parameters)} parameters "
                f"to source props {source_props!r}"
            )
        # The engine admits a source prop only when it is declared, so every
        # method source prop gets a setter-less UiPropSpec (QT-1).
        for index, name in enumerate(source_props):
            prop_learning = widget.prop_learnings.get(name)
            if prop_learning is not None and prop_learning.public is False:
                raise ValueError(
                    f"{widget.class_name}.{method.name} source prop {name!r} is hidden by a prop learning"
                )
            if name in prop_names:
                continue
            parameter = method.parameters[index]
            lines.append(
                f'                "{name}": UiPropSpec(name="{name}", '
                f'annotation={_render_type_ref(parameter.annotation_source)}, '
                f'mode=PropMode.{mode.name}, affects_identity={mode is MethodMode.CREATE_ONLY_REMOUNT!r}),'
            )
            prop_names = (*prop_names, name)
    for name, extra in widget.extra_props.items():
        if name in prop_names or extra.name != name:
            raise ValueError(f"extra prop {name!r} on {widget.class_name} clashes or is misnamed")
        lines.append(_render_extra_prop_spec(extra))
    return lines


def _render_extra_prop_spec(prop: UiPropSpec) -> str:
    def accessor(kind: object) -> str:
        return "None" if kind is None else f"AccessorKind.{kind.name}"

    annotation = _render_type_ref(prop.annotation.expr) if prop.annotation is not None else "None"
    if prop.name == "motion" and prop.annotation and prop.annotation.expr.startswith("_motion."):
        expr = prop.annotation.expr
        annotation = f"TypeRef(expr={expr!r}, value={expr})"
    return (
        f'                "{prop.name}": UiPropSpec(name="{prop.name}", '
        f"annotation={annotation}, "
        f"mode=PropMode.{prop.mode.name}, "
        f"constructor_name={prop.constructor_name!r}, "
        f"setter_kind={accessor(prop.setter_kind)}, "
        f"setter_name={prop.setter_name!r}, "
        f"getter_kind={accessor(prop.getter_kind)}, "
        f"getter_name={prop.getter_name!r}, "
        f"affects_identity={prop.affects_identity!r}),"
    )


def _infer_default_child_mount_point_name(
    package_name: str,
    mount_points: Sequence[DiscoveredMountPoint],
) -> str | None:
    learned_defaults = sorted(
        (mount_point for mount_point in mount_points if mount_point.default_child is True),
        key=lambda mount_point: (
            mount_point.default_attach_rank if mount_point.default_attach_rank is not None else 0,
            mount_point.name,
        ),
    )
    if learned_defaults:
        return learned_defaults[0].name
    available = {mount_point.name for mount_point in mount_points}
    for candidate in _default_child_mount_priority(package_name):
        if candidate in available:
            return candidate
    return next(iter(available), None)


def _infer_default_attach_mount_point_names(
    package_name: str,
    mount_points: Sequence[DiscoveredMountPoint],
) -> tuple[str, ...]:
    candidate_mounts = [
        mount_point
        for mount_point in mount_points
        if _mount_point_supports_unspecified_attach(mount_point)
    ]
    candidate_names = {mount_point.name for mount_point in candidate_mounts}
    ranked_mounts = sorted(
        (
            mount_point
            for mount_point in candidate_mounts
            if mount_point.default_attach_rank is not None
        ),
        key=lambda mount_point: (mount_point.default_attach_rank, mount_point.name),
    )
    ranked_names = [mount_point.name for mount_point in ranked_mounts]
    remaining = candidate_names.difference(ranked_names)
    ordered = [
        candidate
        for candidate in _default_attach_mount_priority(package_name)
        if candidate in remaining
    ]
    extras = sorted(remaining.difference(ordered))
    return tuple([*ranked_names, *ordered, *extras])


# A stub default of `...` says the toolkit has a default it does not expose.
# It is not a value: an omitted param must be left out of the call, which a
# keyed param (part of the mount instance key) cannot be.
_PLACEHOLDER_DEFAULT_SOURCE = "..."


def _mount_point_supports_unspecified_attach(mount_point: DiscoveredMountPoint) -> bool:
    for param in mount_point.params:
        if param.kind not in {
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
            inspect.Parameter.KEYWORD_ONLY,
        }:
            return False
        if param.default_source is None:
            return False
        if param.default_source == _PLACEHOLDER_DEFAULT_SOURCE and param.name in mount_point.keyed_param_names:
            return False
    return True


def _default_child_mount_priority(package_name: str) -> tuple[str, ...]:
    if package_name == "PySide6":
        return (
            "standard",
            "tab",
            "layout",
            "widget",
            "central_widget",
            "menu",
            "action",
            "menu_bar",
            "status_bar",
            "viewport",
            "title_bar_widget",
            "menu_widget",
            "corner_widget",
        )
    return (
        "pack",
        "pane",
        "tab",
        "standard",
        "widget",
        "layout",
        "menu",
        "action",
    )


def _default_attach_mount_priority(package_name: str) -> tuple[str, ...]:
    if package_name == "PySide6":
        return (
            "standard",
            "tab",
            "menu_bar",
            "status_bar",
            "title_bar_widget",
            "widget",
            "viewport",
            "layout",
            "central_widget",
            "menu",
            "action",
            "menu_widget",
            "corner_widget",
        )
    return (
        "pack",
        "pane",
        "tab",
        "standard",
        "widget",
        "layout",
        "menu",
        "action",
    )


def _render_widget_methods(
    package_name: str,
    widget: DiscoveredWidgetClass,
) -> list[str]:
    lines: list[str] = []
    for method in widget.setter_methods:
        learning = widget.method_learnings.get(method.name)
        source_props = (
            learning.source_props
            if learning is not None and learning.source_props is not None
            else _default_source_props_for_method(package_name, widget, method)
        )
        fill_policy = (
            learning.fill_policy
            if learning is not None and learning.fill_policy is not None
            else FillPolicy.RETAIN_EFFECTIVE
        )
        mode = (
            learning.mode
            if learning is not None and learning.mode is not None
            else MethodMode.CREATE_UPDATE
        )
        constructor_equivalent = (
            learning.constructor_equivalent
            if learning is not None and learning.constructor_equivalent is not None
            else False
        )
        lines.append(f'                "{method.name}": UiMethodSpec(')
        lines.append(f'                    name="{method.name}",')
        lines.append(f"                    mode=MethodMode.{mode.name},")
        lines.append("                    params=(")
        for parameter in method.parameters:
            lines.append(
                "                        "
                f'UiParamSpec(name="{parameter.name}", annotation={_render_type_ref(parameter.annotation_source)}, '
                f"default_repr={parameter.default_source!r}),"
            )
        lines.append("                    ),")
        lines.append(
            "                    "
            f"source_props={_render_string_tuple(source_props)},"
        )
        lines.append(f"                    fill_policy=FillPolicy.{fill_policy.name},")
        lines.append(f"                    constructor_equivalent={constructor_equivalent!r},")
        lines.append("                ),")
    return lines


def _render_mount_points(mount_points: Sequence[DiscoveredMountPoint]) -> list[str]:
    lines: list[str] = []
    for mount_point in mount_points:
        lines.append(f'                "{mount_point.name}": MountPointSpec(')
        lines.append(f'                    name="{mount_point.name}",')
        lines.append(
            "                    "
            f"accepted_produced_type={_render_type_ref(mount_point.accepted_type_name)},"
        )
        lines.append("                    params=(")
        for parameter in mount_point.params:
            keyed = parameter.name in mount_point.keyed_param_names
            lines.append(
                "                        "
                f'MountParamSpec(name="{parameter.name}", annotation={_render_type_ref(parameter.annotation_source)}, '
                f"keyed={keyed!r}, default_repr={parameter.default_source!r}),"
            )
        lines.extend(
            [
                "                    ),",
                f"                    min_children={mount_point.min_children!r},",
                f"                    max_children={mount_point.max_children!r},",
                f"                    apply_method_name={mount_point.apply_method_name!r},",
                f"                    sync_method_name={mount_point.sync_method_name!r},",
                f"                    place_method_name={mount_point.place_method_name!r},",
                f"                    append_method_name={mount_point.append_method_name!r},",
                f"                    detach_method_name={mount_point.detach_method_name!r},",
                f"                    replay_kind=MountReplayKind.{mount_point.replay_kind.name},",
                f"                    prefer_sync={mount_point.prefer_sync!r},",
                "                ),",
            ]
        )
    return lines


def _render_widget_events(
    event_learnings: Mapping[str, UiEventLearning],
) -> list[str]:
    lines: list[str] = []
    for event_name in sorted(event_learnings):
        learning = event_learnings[event_name]
        lines.extend(
            [
                f'                "{event_name}": UiEventSpec(',
                f'                    name="{event_name}",',
                f'                    signal_name="{learning.signal_name}",',
                f"                    payload_policy=EventPayloadPolicy.{learning.payload_policy.name},",
                *_render_optional_event_fields(learning, "                    "),
                "                ),",
            ]
        )
    return lines


def _render_optional_event_fields(learning: UiEventLearning, indent: str) -> list[str]:
    """Render ``arg_types`` and ``source_path`` only when set, keeping older output stable."""
    lines: list[str] = []
    if learning.arg_types:
        lines.append(f"{indent}arg_types={_render_string_tuple(learning.arg_types)},")
    if learning.source_path:
        lines.append(f"{indent}source_path={_render_string_tuple(learning.source_path)},")
    return lines


def write_generated_library(
    root_module_name: str,
    widgets: Sequence[DiscoveredWidgetClass],
    *,
    output_dir: Path,
    output_name: str | None = None,
    learnings: Mapping[str, UiWidgetLearning] | None = None,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    package_name = root_module_name.split(".", 1)[0]
    output_file = output_dir / (output_name or f"{package_name.lower()}.py")
    resolved_widgets = apply_learnings(widgets, learnings or load_learnings(root_module_name))
    output_file.write_text(generate_library_source(root_module_name, resolved_widgets))
    return output_file


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate a semantic-library source file from discovered widget classes.",
    )
    parser.add_argument("module", help="Root module or package to inspect.")
    parser.add_argument(
        "--widget-base",
        dest="widget_bases",
        action="append",
        default=None,
        help="Base widget class in module:Class form. May be provided multiple times.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path.cwd(),
        help="Directory to place the generated <package>.py file.",
    )
    parser.add_argument(
        "--gen-docs",
        action="store_true",
        help="Also emit entities.md and properties.md (PySide6 or tkinter). README is not generated.",
    )
    parser.add_argument(
        "--docs-out",
        type=Path,
        default=None,
        help=(
            "Directory for reference Markdown (defaults: "
            "…/generated/pyside6 or …/generated/tkinter by root module)."
        ),
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    _docs_root_pkg = Path(__file__).resolve().parents[1]
    _gen_docs_roots = {"PySide6": "pyside6", "tkinter": "tkinter"}
    root_mod = args.module.split(".", 1)[0]
    write_reference_docs = None
    if args.gen_docs:
        if root_mod not in _gen_docs_roots:
            parser.error(
                "--gen-docs requires MODULE under PySide6.* or tkinter.* "
                "(e.g. PySide6.QtWidgets, tkinter, tkinter.ttk)"
            )
        # The reference-docs writer ships only with the core pyrolyze checkout;
        # resolve it before generating anything.
        try:
            docs_module = importlib.import_module("pyrolyze_tools.ui_library_reference_docs")
        except ImportError:
            parser.error(
                "--gen-docs needs pyrolyze_tools.ui_library_reference_docs, which is only "
                "in the core pyrolyze checkout; run the generator from there"
            )
        write_reference_docs = getattr(docs_module, f"write_{_gen_docs_roots[root_mod]}_reference_docs")
    widgets = discover_widget_classes(
        args.module,
        widget_base_specs=tuple(args.widget_bases) if args.widget_bases else None,
    )
    write_generated_library(args.module, widgets, output_dir=args.output_dir)
    if write_reference_docs is not None:
        resolved = apply_learnings(widgets, load_learnings(args.module))
        docs_out = args.docs_out or (
            _docs_root_pkg / "docs" / "reference" / "generated" / _gen_docs_roots[root_mod]
        )
        write_reference_docs(args.module, resolved, docs_out)
    return 0


def _resolve_widget_bases(
    root_module_name: str,
    widget_base_specs: tuple[str, ...] | None,
) -> tuple[type[Any], ...]:
    specs = widget_base_specs or _default_widget_base_specs(root_module_name)
    resolved: list[type[Any]] = []
    for spec in specs:
        module_name, separator, attribute_name = spec.partition(":")
        if not separator:
            raise ValueError(f"Invalid widget base spec {spec!r}; expected module:Class")
        module = importlib.import_module(module_name)
        resolved.append(getattr(module, attribute_name))
    return tuple(resolved)


def _default_widget_base_specs(root_module_name: str) -> tuple[str, ...]:
    package_name = root_module_name.split(".", 1)[0]
    if package_name == "PySide6":
        return (
            "PySide6.QtWidgets:QWidget",
            "PySide6.QtWidgets:QLayout",
            "PySide6.QtGui:QAction",
        )
    if package_name == "tkinter":
        return ("tkinter:Widget", "tkinter.ttk:Widget")
    raise ValueError(
        "widget_base_specs is required for non-standard packages; "
        "no default widget base is known for "
        f"{root_module_name!r}"
    )


def _extract_parameters(
    root_module_name: str,
    widget_class: type[Any],
) -> tuple[DiscoveredParameter, ...]:
    package_name = root_module_name.split(".", 1)[0]
    if package_name == "PySide6":
        parameters = _extract_pyside6_parameters(widget_class)
        if parameters:
            return parameters
    return _extract_runtime_parameters(widget_class)


def _extract_properties(
    root_module_name: str,
    widget_class: type[Any],
) -> tuple[DiscoveredProperty, ...]:
    package_name = root_module_name.split(".", 1)[0]
    if package_name == "PySide6":
        return _extract_qt_properties(widget_class)
    if package_name == "tkinter":
        return _extract_tkinter_properties(widget_class)
    return ()


def _extract_runtime_parameters(widget_class: type[Any]) -> tuple[DiscoveredParameter, ...]:
    signature = _widget_signature(widget_class)
    parameters: list[DiscoveredParameter] = []
    for parameter in signature.parameters.values():
        if parameter.name in {"self", "cls"}:
            continue
        if parameter.kind in {
            inspect.Parameter.VAR_POSITIONAL,
            inspect.Parameter.VAR_KEYWORD,
        }:
            continue
        annotation_source = _annotation_source(parameter.annotation)
        default_source = None
        if parameter.default is not inspect.Parameter.empty:
            default_source = repr(parameter.default)
        parameters.append(
            DiscoveredParameter(
                name=parameter.name,
                kind=parameter.kind,
                annotation_source=annotation_source,
                default_source=default_source,
                coerced_expression=_coerce_expression(
                    parameter.name,
                    annotation_source,
                    default_source,
                ),
            )
        )
    return tuple(parameters)


def _extract_pyside6_parameters(widget_class: type[Any]) -> tuple[DiscoveredParameter, ...]:
    class_node = _find_stub_class(widget_class.__module__, widget_class.__name__)
    if class_node is None:
        return ()
    overloads = _extract_stub_init_overloads(class_node)
    if not overloads:
        return ()
    base_parameters = max(overloads, key=len)
    merged: dict[str, DiscoveredParameter] = {param.name: param for param in base_parameters}
    order = [param.name for param in base_parameters]
    for overload in overloads:
        for parameter in overload:
            if parameter.name not in merged:
                merged[parameter.name] = parameter
                order.append(parameter.name)
    return tuple(merged[name] for name in order)


def _extract_qt_properties(widget_class: type[Any]) -> tuple[DiscoveredProperty, ...]:
    meta_object = getattr(widget_class, "staticMetaObject", None)
    if meta_object is None:
        return ()
    properties: dict[str, DiscoveredProperty] = {}
    for index in range(meta_object.propertyCount()):
        prop = meta_object.property(index)
        name = prop.name()
        properties[name] = DiscoveredProperty(
            name=name,
            type_name=prop.typeName(),
            readable=bool(prop.isReadable()),
            writable=bool(prop.isWritable()),
        )
    return tuple(properties[name] for name in sorted(properties))


def _extract_multiarg_setter_methods(
    root_module_name: str,
    widget_class: type[Any],
) -> tuple[DiscoveredSetterMethod, ...]:
    package_name = root_module_name.split(".", 1)[0]
    if package_name == "PySide6":
        return _extract_pyside6_setters(widget_class)
    if package_name == "tkinter":
        return _extract_tkinter_setters(widget_class)
    return ()


def _extract_mount_points(
    root_module_name: str,
    widget_class: type[Any],
) -> tuple[DiscoveredMountPoint, ...]:
    package_name = root_module_name.split(".", 1)[0]
    if package_name == "PySide6":
        return _extract_pyside6_mount_points(widget_class)
    if package_name == "tkinter":
        return _extract_tkinter_mount_points(widget_class)
    return ()


def _has_variadic_parameters(
    root_module_name: str,
    widget_class: type[Any],
) -> bool:
    package_name = root_module_name.split(".", 1)[0]
    if package_name == "PySide6" and _extract_pyside6_parameters(widget_class):
        return False
    signature = _widget_signature(widget_class)
    return any(
        parameter.kind in {
            inspect.Parameter.VAR_POSITIONAL,
            inspect.Parameter.VAR_KEYWORD,
        }
        for parameter in signature.parameters.values()
    )


def _widget_signature(widget_class: type[Any]) -> inspect.Signature:
    try:
        return inspect.signature(widget_class)
    except (TypeError, ValueError):
        return inspect.signature(widget_class.__init__)


def _extract_pyside6_mount_points(
    widget_class: type[Any],
) -> tuple[DiscoveredMountPoint, ...]:
    named_methods = _extract_pyside6_named_methods(
        widget_class,
        tuple(
            {
                *tuple(_PYSIDE6_SINGLE_MOUNT_METHODS),
                *(family[1] for family in _PYSIDE6_ORDERED_MOUNT_FAMILIES),
                *(family[2] for family in _PYSIDE6_ORDERED_MOUNT_FAMILIES if family[2] is not None),
            }
        ),
    )
    discovered: dict[str, DiscoveredMountPoint] = {}
    for method_name, (mount_name, accepted_type_name) in _PYSIDE6_SINGLE_MOUNT_METHODS.items():
        parameters = named_methods.get(method_name)
        if parameters is None:
            continue
        mount_point = _build_pyside6_single_mount_point(
            method_name,
            mount_name,
            accepted_type_name,
            parameters,
        )
        if mount_point is not None:
            discovered.setdefault(mount_point.name, mount_point)
    for family_name, add_name, insert_name, detach_name, accepted_type_name in _PYSIDE6_ORDERED_MOUNT_FAMILIES:
        preferred_name = insert_name if insert_name in named_methods else add_name
        parameters = named_methods.get(preferred_name)
        if parameters is None:
            continue
        mount_point = _build_pyside6_family_mount_point(
            family_name=family_name,
            preferred_method_name=preferred_name,
            add_method_name=add_name,
            insert_method_name=insert_name,
            detach_method_name=detach_name,
            accepted_type_name=accepted_type_name,
            parameters=parameters,
        )
        if mount_point is not None:
            discovered.setdefault(mount_point.name, mount_point)
    return tuple(discovered[name] for name in sorted(discovered))


_TKINTER_ORDERED_MOUNT_FAMILIES: tuple[
    tuple[str, str, str, str, str | None, tuple[str, ...]],
    ...,
] = (
    ("tkinter.ttk", "Notebook", "tab", "add", "insert", ("forget",)),
    ("tkinter.ttk", "Panedwindow", "pane", "add", "insert", ("forget", "remove")),
    ("tkinter", "PanedWindow", "pane", "add", None, ("remove", "forget")),
)

_TKINTER_DEFAULT_PACK_CONTAINERS: frozenset[tuple[str, str]] = frozenset(
    {
        ("tkinter", "Frame"),
        ("tkinter.ttk", "Frame"),
        ("tkinter", "LabelFrame"),
        ("tkinter.ttk", "Labelframe"),
    }
)


def _tkinter_pack_mount_params() -> tuple[DiscoveredParameter, ...]:
    return (
        DiscoveredParameter(
            name="side",
            kind=inspect.Parameter.KEYWORD_ONLY,
            annotation_source="Any",
            default_source="None",
            coerced_expression="side",
        ),
        DiscoveredParameter(
            name="fill",
            kind=inspect.Parameter.KEYWORD_ONLY,
            annotation_source="Any",
            default_source="None",
            coerced_expression="fill",
        ),
        DiscoveredParameter(
            name="expand",
            kind=inspect.Parameter.KEYWORD_ONLY,
            annotation_source="Any",
            default_source="None",
            coerced_expression="expand",
        ),
        DiscoveredParameter(
            name="padx",
            kind=inspect.Parameter.KEYWORD_ONLY,
            annotation_source="Any",
            default_source="None",
            coerced_expression="padx",
        ),
        DiscoveredParameter(
            name="pady",
            kind=inspect.Parameter.KEYWORD_ONLY,
            annotation_source="Any",
            default_source="None",
            coerced_expression="pady",
        ),
    )


def _tkinter_grid_mount_params() -> tuple[DiscoveredParameter, ...]:
    return (
        DiscoveredParameter(
            name="row",
            kind=inspect.Parameter.KEYWORD_ONLY,
            annotation_source="int",
            default_source=None,
            coerced_expression="int(row)",
        ),
        DiscoveredParameter(
            name="column",
            kind=inspect.Parameter.KEYWORD_ONLY,
            annotation_source="int",
            default_source=None,
            coerced_expression="int(column)",
        ),
        DiscoveredParameter(
            name="rowspan",
            kind=inspect.Parameter.KEYWORD_ONLY,
            annotation_source="int",
            default_source="1",
            coerced_expression="int(rowspan)",
        ),
        DiscoveredParameter(
            name="columnspan",
            kind=inspect.Parameter.KEYWORD_ONLY,
            annotation_source="int",
            default_source="1",
            coerced_expression="int(columnspan)",
        ),
        DiscoveredParameter(
            name="sticky",
            kind=inspect.Parameter.KEYWORD_ONLY,
            annotation_source="Any",
            default_source="None",
            coerced_expression="sticky",
        ),
        DiscoveredParameter(
            name="padx",
            kind=inspect.Parameter.KEYWORD_ONLY,
            annotation_source="Any",
            default_source="None",
            coerced_expression="padx",
        ),
        DiscoveredParameter(
            name="pady",
            kind=inspect.Parameter.KEYWORD_ONLY,
            annotation_source="Any",
            default_source="None",
            coerced_expression="pady",
        ),
    )


def _extract_tkinter_mount_points(
    widget_class: type[Any],
) -> tuple[DiscoveredMountPoint, ...]:
    for module_name, class_name, mount_name, add_name, insert_name, detach_names in _TKINTER_ORDERED_MOUNT_FAMILIES:
        if widget_class.__module__ != module_name or widget_class.__name__ != class_name:
            continue
        if not hasattr(widget_class, add_name):
            return ()
        if insert_name is not None and not hasattr(widget_class, insert_name):
            return ()
        detach_name = next((name for name in detach_names if hasattr(widget_class, name)), None)
        if detach_name is None:
            return ()
        return (
            DiscoveredMountPoint(
                name=mount_name,
                accepted_type_name="tkinter.Widget",
                max_children=None,
                place_method_name=insert_name,
                append_method_name=add_name,
                detach_method_name=detach_name,
                replay_kind=MountReplayKind.INDEX,
                default_child=True,
                default_attach_rank=0,
            ),
        )
    if (widget_class.__module__, widget_class.__name__) in _TKINTER_DEFAULT_PACK_CONTAINERS:
        return (
            DiscoveredMountPoint(
                name="pack",
                accepted_type_name="tkinter.Widget",
                params=_tkinter_pack_mount_params(),
                max_children=None,
                sync_method_name="pack",
                append_method_name="pack",
                detach_method_name="pack_forget",
                prefer_sync=True,
                default_child=True,
                default_attach_rank=0,
            ),
            DiscoveredMountPoint(
                name="grid",
                accepted_type_name="tkinter.Widget",
                params=_tkinter_grid_mount_params(),
                keyed_param_names=frozenset({"row", "column"}),
                max_children=1,
                apply_method_name="grid",
                detach_method_name="grid_forget",
            ),
        )
    return ()


def _build_pyside6_single_mount_point(
    method_name: str,
    mount_name: str,
    accepted_type_name: str | None,
    parameters: tuple[DiscoveredParameter, ...],
) -> DiscoveredMountPoint | None:
    object_parameter = _find_mount_object_parameter(parameters, accepted_type_name)
    if object_parameter is None:
        return None
    mount_params = tuple(
        parameter
        for parameter in parameters
        if parameter.name != object_parameter.name and parameter.name not in _PYSIDE6_IGNORED_ORDERING_PARAM_NAMES
    )
    return DiscoveredMountPoint(
        name=mount_name,
        accepted_type_name=accepted_type_name or _normalized_mount_type_name(object_parameter.annotation_source),
        params=mount_params,
        keyed_param_names=frozenset(
            parameter.name
            for parameter in mount_params
            if parameter.name in _PYSIDE6_KEYED_MOUNT_PARAM_NAMES
        ),
        max_children=1,
        apply_method_name=method_name,
    )


def _build_pyside6_family_mount_point(
    *,
    family_name: str,
    preferred_method_name: str,
    add_method_name: str,
    insert_method_name: str | None,
    detach_method_name: str,
    accepted_type_name: str,
    parameters: tuple[DiscoveredParameter, ...],
) -> DiscoveredMountPoint | None:
    object_parameter = _find_mount_object_parameter(parameters, accepted_type_name)
    if object_parameter is None:
        return None
    contextual_params = tuple(
        parameter
        for parameter in parameters
        if parameter.name != object_parameter.name and parameter.name not in _PYSIDE6_IGNORED_ORDERING_PARAM_NAMES
    )
    if family_name in _PYSIDE6_PARAMLESS_MOUNT_FAMILIES:
        contextual_params = ()
    if any(parameter.name in {"row", "column"} for parameter in contextual_params):
        return DiscoveredMountPoint(
            name=family_name,
            accepted_type_name=accepted_type_name,
            params=contextual_params,
            keyed_param_names=frozenset(
                parameter.name
                for parameter in contextual_params
                if parameter.name in _PYSIDE6_KEYED_MOUNT_PARAM_NAMES
            ),
            max_children=1,
            apply_method_name=add_method_name,
            detach_method_name=detach_method_name,
            prefer_sync=True,
        )
    if preferred_method_name != insert_method_name:
        return None
    replay_kind = (
        MountReplayKind.ANCHOR_BEFORE
        if preferred_method_name == "insertAction"
        else MountReplayKind.INDEX
    )
    return DiscoveredMountPoint(
        name=family_name,
        accepted_type_name=accepted_type_name,
        params=contextual_params,
        keyed_param_names=frozenset(
            parameter.name
            for parameter in contextual_params
            if parameter.name in _PYSIDE6_KEYED_MOUNT_PARAM_NAMES
        ),
        max_children=None,
        place_method_name=preferred_method_name,
        append_method_name=add_method_name,
        detach_method_name=detach_method_name,
        replay_kind=replay_kind,
    )


def _find_mount_object_parameter(
    parameters: Sequence[DiscoveredParameter],
    accepted_type_name: str | None,
) -> DiscoveredParameter | None:
    target_fragments = (
        (accepted_type_name.split(".")[-1],)
        if accepted_type_name is not None
        else tuple(_PYSIDE6_MOUNT_TYPE_QUALIFIERS)
    )
    for parameter in parameters:
        if parameter.name in _PYSIDE6_IGNORED_ORDERING_PARAM_NAMES:
            continue
        annotation_source = parameter.annotation_source or ""
        if any(fragment in annotation_source for fragment in target_fragments):
            return parameter
    if accepted_type_name is not None and len(parameters) == 1:
        return parameters[0]
    return None


def _usable_pyside6_mount_points(widget: DiscoveredWidgetClass) -> tuple[DiscoveredMountPoint, ...]:
    """Keep ordered mount ops only when the mounted type can be called the engine's way.

    The engine calls ``append(child)``, ``detach(child)`` and either
    ``place(index, child)`` or, for anchor replay, ``place(before, child)``.
    Discovery names candidates by family; a candidate the mounted type lacks,
    or whose signature needs other arguments (``QToolBar.insertWidget`` takes a
    ``QAction`` anchor, ``QTabWidget.insertTab`` a label, ``removeTab`` an
    index), is dropped. An ordered mount left without detach, or without both
    place and append, cannot mount a child and is not emitted.
    """
    mounted_type = _import_mounted_type(widget)
    usable: list[DiscoveredMountPoint] = []
    for mount_point in widget.mount_points:
        if mount_point.max_children == 1:
            usable.append(mount_point)
            continue
        accepted = mount_point.accepted_type_name
        anchor = mount_point.replay_kind is MountReplayKind.ANCHOR_BEFORE
        place = (
            mount_point.place_method_name
            if _mount_method_accepts(mounted_type, mount_point.place_method_name, accepted,
                                     shape="anchor" if anchor else "index")
            else None
        )
        append = (
            mount_point.append_method_name
            if _mount_method_accepts(mounted_type, mount_point.append_method_name, accepted, shape="child")
            else None
        )
        detach = (
            mount_point.detach_method_name
            if _mount_method_accepts(mounted_type, mount_point.detach_method_name, accepted, shape="child")
            else None
        )
        if detach is None or (place is None and append is None):
            continue
        usable.append(
            replace(
                mount_point,
                place_method_name=place,
                append_method_name=append,
                detach_method_name=detach,
                replay_kind=mount_point.replay_kind if place is not None else MountReplayKind.NONE,
            )
        )
    return tuple(usable)


def _import_mounted_type(widget: DiscoveredWidgetClass) -> type[Any]:
    if widget.mounted_type_name is None:
        return getattr(importlib.import_module(widget.module_name), widget.class_name)
    module_name, _, attribute_name = widget.mounted_type_name.rpartition(".")
    mounted_type = getattr(importlib.import_module(module_name), attribute_name)
    if not isinstance(mounted_type, type):
        raise TypeError(f"mounted type {widget.mounted_type_name!r} is not a class")
    return mounted_type


def _mount_method_accepts(
    mounted_type: type[Any],
    method_name: str | None,
    accepted_type_name: str,
    *,
    shape: str,
) -> bool:
    """Whether some overload of ``method_name`` takes exactly the engine's arguments.

    ``shape`` is ``"child"`` (the child alone), ``"index"`` (an index, then the
    child) or ``"anchor"`` (a sibling anchor, then the child).
    """
    if method_name is None:
        return False
    for overload in _mount_method_overloads(mounted_type, method_name):
        required = [parameter for parameter in overload if parameter.default_source is None]
        if shape == "child":
            if len(required) == 1 and _mount_param_accepts(required[0], accepted_type_name):
                return True
        elif len(required) == 2 and _mount_param_accepts(required[1], accepted_type_name):
            first = required[0]
            if shape == "anchor" and _mount_param_accepts(first, accepted_type_name):
                return True
            if shape == "index" and (
                first.name in {"index", "position", "pos"}
                or (first.annotation_source or "").split(".")[-1] == "int"
            ):
                return True
    return False


def _mount_method_overloads(
    mounted_type: type[Any],
    method_name: str,
) -> list[tuple[DiscoveredParameter, ...]]:
    for owner in mounted_type.__mro__:
        if method_name not in vars(owner):
            continue
        if getattr(owner, "__module__", "").startswith("PySide6."):
            class_node = _find_stub_class(owner.__module__, owner.__name__)
            if class_node is None:
                return []
            return [
                _ast_method_parameters_to_discovered(node.args)
                for node in class_node.body
                if isinstance(node, ast.FunctionDef) and node.name == method_name
            ]
        try:
            signature = inspect.signature(vars(owner)[method_name])
        except (TypeError, ValueError):
            return []
        return [_signature_method_parameters_to_discovered(signature)]
    return []


def _mount_param_accepts(parameter: DiscoveredParameter, accepted_type_name: str) -> bool:
    annotation = parameter.annotation_source
    if annotation is None or annotation in {"Any", "object", "typing.Any"}:
        return True
    return accepted_type_name.split(".")[-1] in annotation


def _extract_pyside6_named_methods(
    widget_class: type[Any],
    method_names: tuple[str, ...],
) -> dict[str, tuple[DiscoveredParameter, ...]]:
    discovered: dict[str, tuple[DiscoveredParameter, ...]] = {}
    wanted = set(method_names)
    for base_class in widget_class.__mro__:
        if not getattr(base_class, "__module__", "").startswith("PySide6."):
            continue
        class_node = _find_stub_class(base_class.__module__, base_class.__name__)
        if class_node is None:
            continue
        grouped: dict[str, list[tuple[DiscoveredParameter, ...]]] = {}
        for node in class_node.body:
            if not isinstance(node, ast.FunctionDef):
                continue
            if node.name not in wanted:
                continue
            grouped.setdefault(node.name, []).append(_ast_method_parameters_to_discovered(node.args))
        for method_name, overloads in grouped.items():
            if method_name in discovered:
                continue
            discovered[method_name] = max(overloads, key=_parameter_specificity)
    return discovered


def _normalized_mount_type_name(annotation_source: str | None) -> str:
    if annotation_source is None:
        return "object"
    for fragment, qualified_name in _PYSIDE6_MOUNT_TYPE_QUALIFIERS.items():
        if fragment in annotation_source:
            return qualified_name
    return annotation_source


@lru_cache(maxsize=None)
def _load_stub_module_ast(module_name: str) -> ast.Module | None:
    module = importlib.import_module(module_name)
    module_path = Path(getattr(module, "__file__", ""))
    stub_path = module_path.parent / f"{module_path.name.split('.', 1)[0]}.pyi"
    if not stub_path.exists():
        return None
    return ast.parse(stub_path.read_text())


def _find_stub_class(module_name: str, class_name: str) -> ast.ClassDef | None:
    module_ast = _load_stub_module_ast(module_name)
    if module_ast is None:
        return None
    for node in module_ast.body:
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            return node
    return None


def _extract_stub_init_overloads(class_node: ast.ClassDef) -> list[tuple[DiscoveredParameter, ...]]:
    overloads: list[tuple[DiscoveredParameter, ...]] = []
    for node in class_node.body:
        if isinstance(node, ast.FunctionDef) and node.name == "__init__":
            overloads.append(_ast_parameters_to_discovered(node.args))
    return overloads


def _extract_pyside6_setters(
    widget_class: type[Any],
) -> tuple[DiscoveredSetterMethod, ...]:
    discovered: dict[str, DiscoveredSetterMethod] = {}
    author_settable_names = _pyside6_author_settable_names_from_class(widget_class)
    property_names = {prop.name for prop in _extract_qt_properties(widget_class)}
    for base_class in widget_class.__mro__:
        if not getattr(base_class, "__module__", "").startswith("PySide6."):
            continue
        class_node = _find_stub_class(base_class.__module__, base_class.__name__)
        if class_node is None:
            continue
        grouped: dict[str, list[tuple[DiscoveredParameter, ...]]] = {}
        for node in class_node.body:
            if not isinstance(node, ast.FunctionDef):
                continue
            if not node.name.startswith("set"):
                continue
            if node.name == "setProperty":
                continue
            if node.name in _PYSIDE6_BLOCKED_METHOD_NAMES:
                continue
            if node.name in _PYSIDE6_SINGLE_MOUNT_METHODS:
                continue
            parameters = _ast_method_parameters_to_discovered(node.args)
            if not _is_supported_setter_method(parameters, has_var_keyword=node.args.kwarg is not None):
                continue
            method = DiscoveredSetterMethod(
                owner_class_name=base_class.__name__,
                name=node.name,
                parameters=parameters,
            )
            if _pyside6_method_uses_blocked_types(method):
                continue
            if len(parameters) == 1 and not _is_viable_pyside6_single_arg_setter(
                widget_class,
                method,
                author_settable_names,
                property_names,
            ):
                continue
            grouped.setdefault(node.name, []).append(parameters)
        for method_name, overloads in grouped.items():
            if method_name in discovered:
                continue
            parameters = max(overloads, key=_parameter_specificity)
            discovered[method_name] = DiscoveredSetterMethod(
                owner_class_name=base_class.__name__,
                name=method_name,
                parameters=parameters,
            )
    if widget_class.__name__ == "QComboBox":
        # Options are additive in Qt; learnings make population remount-only.
        for name, parameters in _extract_pyside6_named_methods(
            widget_class, ("addItems", "setCurrentText")
        ).items():
            discovered[name] = DiscoveredSetterMethod(
                owner_class_name=widget_class.__name__, name=name, parameters=parameters
            )
    return tuple(discovered[name] for name in sorted(discovered))


def _extract_tkinter_setters(
    widget_class: type[Any],
) -> tuple[DiscoveredSetterMethod, ...]:
    discovered: dict[str, DiscoveredSetterMethod] = {}
    for base_class in widget_class.__mro__:
        if not getattr(base_class, "__module__", "").startswith("tkinter"):
            continue
        for method_name, function in inspect.getmembers(base_class, inspect.isfunction):
            if not method_name.startswith("set"):
                continue
            if method_name == "setvar":
                continue
            try:
                signature = inspect.signature(function)
            except (TypeError, ValueError):
                continue
            parameters = _signature_method_parameters_to_discovered(signature)
            has_var_keyword = any(
                parameter.kind == inspect.Parameter.VAR_KEYWORD
                for parameter in signature.parameters.values()
            )
            if not _is_supported_setter_method(parameters, has_var_keyword=has_var_keyword):
                continue
            discovered.setdefault(
                method_name,
                DiscoveredSetterMethod(
                    owner_class_name=base_class.__name__,
                    name=method_name,
                    parameters=parameters,
                ),
            )
    return tuple(discovered[name] for name in sorted(discovered))


_TKINTER_BLOCKED_CONFIG_OPTION_NAMES = frozenset(
    {
        "class",
        "cnf",
        "container",
        "use",
    }
)


def _create_tkinter_probe_root() -> object | None:
    import tkinter as tk

    try:
        root = tk.Tk()
    except Exception:
        return None
    root.withdraw()
    return root


def _destroy_tkinter_probe_root(root: object) -> None:
    try:
        import tkinter as tk
    except Exception:
        tk = None
    try:
        destroy = getattr(root, "destroy", None)
        if callable(destroy):
            destroy()
    except Exception:
        pass
    if tk is not None and getattr(tk, "_default_root", None) is root:
        tk._default_root = None


def _extract_tkinter_properties(
    widget_class: type[Any],
) -> tuple[DiscoveredProperty, ...]:
    probe = _instantiate_tkinter_probe_widget(widget_class)
    if probe is None:
        return ()
    root, widget = probe
    try:
        try:
            config = widget.configure()
        except Exception:
            return ()
        properties: dict[str, DiscoveredProperty] = {}
        for option_name in sorted(config):
            if not _is_supported_tkinter_config_option(option_name):
                continue
            # Keyword options (``from``) use tkinter's trailing-underscore spelling;
            # configure(from_=...) maps it back to the Tk option.
            prop_name = f"{option_name}_" if keyword.iskeyword(option_name) else option_name
            properties[prop_name] = DiscoveredProperty(
                name=prop_name,
                type_name="Any",
                readable=callable(getattr(widget, "cget", None)),
                writable=True,
            )
        return tuple(properties[name] for name in sorted(properties))
    finally:
        _destroy_tkinter_probe_widget(widget, root)


def _instantiate_tkinter_probe_widget(widget_class: type[Any]) -> tuple[object, object] | None:
    root = _create_tkinter_probe_root()
    if root is None:
        return None
    attempts = (
        ((root,), {}),
        ((), {"master": root}),
    )
    for args, kwargs in attempts:
        try:
            return root, widget_class(*args, **kwargs)
        except Exception:
            continue
    _destroy_tkinter_probe_root(root)
    return None


def _destroy_tkinter_probe_widget(widget: object, root: object) -> None:
    destroy = getattr(widget, "destroy", None)
    if callable(destroy):
        try:
            destroy()
        except Exception:
            pass
    _destroy_tkinter_probe_root(root)


def _is_supported_tkinter_config_option(option_name: str) -> bool:
    if option_name in _TKINTER_BLOCKED_CONFIG_OPTION_NAMES:
        return False
    return option_name.isidentifier()


def _ast_parameters_to_discovered(args: ast.arguments) -> tuple[DiscoveredParameter, ...]:
    parameters: list[DiscoveredParameter] = []
    positional = [*args.posonlyargs, *args.args]
    positional_defaults = [None] * (len(positional) - len(args.defaults)) + list(args.defaults)
    for argument, default in zip(positional, positional_defaults):
        if argument.arg == "self":
            continue
        annotation_source = ast.unparse(argument.annotation) if argument.annotation is not None else None
        default_source = ast.unparse(default) if default is not None else None
        parameters.append(
            DiscoveredParameter(
                name=argument.arg,
                kind=inspect.Parameter.POSITIONAL_OR_KEYWORD,
                annotation_source=annotation_source,
                default_source=default_source,
                coerced_expression=_coerce_expression(
                    argument.arg,
                    annotation_source,
                    default_source,
                ),
            )
        )
    for argument, default in zip(args.kwonlyargs, args.kw_defaults):
        annotation_source = ast.unparse(argument.annotation) if argument.annotation is not None else None
        default_source = ast.unparse(default) if default is not None else None
        parameters.append(
            DiscoveredParameter(
                name=argument.arg,
                kind=inspect.Parameter.KEYWORD_ONLY,
                annotation_source=annotation_source,
                default_source=default_source,
                coerced_expression=_coerce_expression(
                    argument.arg,
                    annotation_source,
                    default_source,
                ),
            )
        )
    return tuple(parameters)


def _ast_method_parameters_to_discovered(args: ast.arguments) -> tuple[DiscoveredParameter, ...]:
    parameters = _ast_parameters_to_discovered(args)
    return tuple(parameter for parameter in parameters if parameter.name != "cls")


def _signature_method_parameters_to_discovered(
    signature: inspect.Signature,
) -> tuple[DiscoveredParameter, ...]:
    parameters: list[DiscoveredParameter] = []
    for parameter in signature.parameters.values():
        if parameter.name in {"self", "cls"}:
            continue
        if parameter.kind in {
            inspect.Parameter.VAR_POSITIONAL,
            inspect.Parameter.VAR_KEYWORD,
        }:
            continue
        annotation_source = _annotation_source(parameter.annotation)
        default_source = None
        if parameter.default is not inspect.Parameter.empty:
            default_source = repr(parameter.default)
        parameters.append(
            DiscoveredParameter(
                name=parameter.name,
                kind=parameter.kind,
                annotation_source=annotation_source,
                default_source=default_source,
                coerced_expression=_coerce_expression(
                    parameter.name,
                    annotation_source,
                    default_source,
                ),
            )
        )
    return tuple(parameters)


def _is_supported_setter_method(
    parameters: Sequence[DiscoveredParameter],
    *,
    has_var_keyword: bool,
) -> bool:
    return len(parameters) >= 1 or has_var_keyword


def _parameter_specificity(parameters: Sequence[DiscoveredParameter]) -> int:
    return sum(1 for parameter in parameters if parameter.default_source is None)


def _annotation_source(annotation: Any) -> str | None:
    if annotation is inspect.Parameter.empty:
        return None
    if isinstance(annotation, str):
        return annotation
    if annotation is None:
        return "None"
    if getattr(annotation, "__module__", "") == "builtins" and hasattr(annotation, "__name__"):
        return annotation.__name__
    return repr(annotation).replace("typing.", "")


def _coerce_expression(
    name: str,
    annotation_source: str | None,
    default_source: str | None,
) -> str:
    annotation_name = annotation_source or ""
    if annotation_name == "bool" or annotation_name.startswith("bool |") or default_source in {"True", "False"}:
        return f"bool({name})"
    if annotation_name == "int" or annotation_name.startswith("int |"):
        return f"int({name})"
    if annotation_name.startswith("tuple"):
        return f"tuple({name})"
    return name


def _render_widget_method(
    package_name: str,
    widget: DiscoveredWidgetClass,
    kind_names: Mapping[tuple[str, str], str],
) -> list[str]:
    public_parameters = _public_parameters_for_widget(package_name, widget)
    signature_lines = _render_signature_lines(public_parameters)
    prop_lines = _render_prop_lines(public_parameters)
    kind_name = kind_names[(widget.module_name, widget.class_name)]
    lines = [
        "",
        "    @classmethod",
        "    @pyrolyze",
    ]
    if widget.omitted_variadic_arguments:
        lines.append(
            f"    # NOTE: original signature for {widget.class_name} includes omitted variadic arguments"
        )
    lines.append(f"    def {widget.public_name}(")
    lines.extend(signature_lines)
    lines.extend(
        [
            "    ) -> None:",
            "        call_native(cls.__element)(",
            f'            kind="{kind_name}",',
        ]
    )
    lines.extend(prop_lines)
    lines.extend(["        )"])
    return lines


def _assign_kind_names(
    root_module_name: str,
    widgets: Sequence[DiscoveredWidgetClass],
) -> dict[tuple[str, str], str]:
    class_counts: dict[str, int] = {}
    for widget in widgets:
        class_counts[widget.class_name] = class_counts.get(widget.class_name, 0) + 1

    kind_names: dict[tuple[str, str], str] = {}
    for widget in widgets:
        key = (widget.module_name, widget.class_name)
        if class_counts[widget.class_name] == 1:
            kind_names[key] = widget.class_name
            continue
        module_fragment = _kind_module_fragment(root_module_name, widget.module_name)
        kind_names[key] = f"{module_fragment}_{widget.class_name}"
    return kind_names


def _kind_module_fragment(root_module_name: str, module_name: str) -> str:
    if module_name == root_module_name:
        fragment = root_module_name.split(".")[-1]
    elif module_name.startswith(f"{root_module_name}."):
        fragment = module_name[len(root_module_name) + 1 :]
    else:
        fragment = module_name
    sanitized = re.sub(r"[^0-9A-Za-z_]+", "_", fragment).strip("_")
    return sanitized or "backend"


def _render_signature_lines(parameters: Sequence[DiscoveredParameter]) -> list[str]:
    lines = ["        cls,"]
    saw_keyword_only = False
    for parameter in parameters:
        if parameter.kind == inspect.Parameter.KEYWORD_ONLY and not saw_keyword_only:
            lines.append("        *,")
            saw_keyword_only = True
        part = f"        {parameter.name}"
        if parameter.annotation_source is not None:
            part += f": {parameter.annotation_source}"
        if parameter.default_source is not None:
            part += f" = {parameter.default_source}"
        part += ","
        lines.append(part)
    return lines


def _render_prop_lines(parameters: Sequence[DiscoveredParameter]) -> list[str]:
    return [
        f"            {parameter.name}={parameter.name},"
        for parameter in parameters
    ]


def _public_parameters_for_widget(
    package_name: str,
    widget: DiscoveredWidgetClass,
) -> tuple[DiscoveredParameter, ...]:
    parameters: list[DiscoveredParameter] = []
    for parameter in widget.parameters:
        learning = widget.prop_learnings.get(parameter.name)
        if learning is not None and learning.public is False:
            continue
        parameters.append(_apply_parameter_learning(parameter, learning))
    known_names = {parameter.name for parameter in parameters}
    for prop in widget.properties:
        learning = widget.prop_learnings.get(prop.name)
        if learning is not None and learning.public is False:
            continue
        if not prop.writable or prop.name in known_names:
            continue
        parameters.append(
            DiscoveredParameter(
                name=prop.name,
                kind=inspect.Parameter.KEYWORD_ONLY,
                annotation_source=(
                    learning.signature_annotation.expr
                    if learning is not None and learning.signature_annotation is not None
                    else _signature_annotation_for_property(package_name, prop)
                ),
                default_source=(
                    learning.signature_default_repr
                    if learning is not None and learning.signature_default_repr is not None
                    else "MISSING"
                ),
                coerced_expression=prop.name,
            )
        )
        known_names.add(prop.name)
    for name, extra in widget.extra_props.items():
        if name in known_names or extra.setter_kind is None:
            continue
        parameters.append(
            DiscoveredParameter(
                name=name,
                kind=inspect.Parameter.KEYWORD_ONLY,
                annotation_source=_signature_annotation_for_omittable(
                    extra.annotation.expr if extra.annotation is not None else None
                ),
                default_source="MISSING",
                coerced_expression=name,
            )
        )
        known_names.add(name)
    for method in widget.setter_methods:
        learning = widget.method_learnings.get(method.name)
        source_props = (
            learning.source_props
            if learning is not None and learning.source_props is not None
            else _default_source_props_for_method(package_name, widget, method)
        )
        for index, source_prop in enumerate(source_props):
            prop_learning = widget.prop_learnings.get(source_prop)
            if prop_learning is not None and prop_learning.public is False:
                continue
            if source_prop in known_names:
                continue
            method_parameter = method.parameters[index] if index < len(method.parameters) else None
            parameters.append(
                DiscoveredParameter(
                    name=source_prop,
                    kind=inspect.Parameter.KEYWORD_ONLY,
                    annotation_source=(
                        prop_learning.signature_annotation.expr
                        if prop_learning is not None and prop_learning.signature_annotation is not None
                        else _signature_annotation_for_omittable(
                            method_parameter.annotation_source if method_parameter is not None else None
                        )
                    ),
                    default_source=(
                        prop_learning.signature_default_repr
                        if prop_learning is not None and prop_learning.signature_default_repr is not None
                        else "MISSING"
                    ),
                    coerced_expression=source_prop,
                )
            )
            known_names.add(source_prop)
    for event_name in sorted(widget.event_learnings):
        if event_name in known_names:
            continue
        learning = widget.event_learnings[event_name]
        parameters.append(
            DiscoveredParameter(
                name=event_name,
                kind=inspect.Parameter.KEYWORD_ONLY,
                annotation_source=_signature_annotation_for_event(learning),
                default_source="MISSING",
                coerced_expression=event_name,
            )
        )
        known_names.add(event_name)
    lifecycle_annotation = _signature_annotation_for_lifecycle(package_name, widget)
    for lifecycle_name in (_GENERATED_LIFECYCLE.mount_prop, _GENERATED_LIFECYCLE.unmount_prop):
        if lifecycle_name in known_names:
            continue
        parameters.append(
            DiscoveredParameter(
                name=lifecycle_name,
                kind=inspect.Parameter.KEYWORD_ONLY,
                annotation_source=lifecycle_annotation,
                default_source="MISSING",
                coerced_expression=lifecycle_name,
            )
        )
        known_names.add(lifecycle_name)
    return tuple(parameters)


def _signature_annotation_for_lifecycle(package_name: str, widget: DiscoveredWidgetClass) -> str:
    """Type the handler by the mountable it receives.

    A mounted type outside ``package_name`` is not imported by the generated
    module, so its handler takes ``Any``.
    """
    mounted_type_name = widget.mounted_type_name or f"{widget.module_name}.{widget.class_name}"
    if mounted_type_name.split(".", 1)[0] != package_name:
        mounted_type_name = "Any"
    return f"PyrolyzeHandler[[{mounted_type_name}], None] | MissingType"


def _signature_annotation_for_event(learning: UiEventLearning) -> str:
    if learning.arg_types:
        return f"PyrolyzeHandler[[{', '.join(learning.arg_types)}], None] | MissingType"
    if learning.payload_policy is EventPayloadPolicy.NONE:
        return "PyrolyzeHandler[[], None] | MissingType"
    if learning.payload_policy is EventPayloadPolicy.FIRST_ARG:
        return "PyrolyzeHandler[[Any], None] | MissingType"
    return "PyrolyzeHandler[..., None] | MissingType"


def _apply_parameter_learning(
    parameter: DiscoveredParameter,
    learning: UiPropLearning | None,
) -> DiscoveredParameter:
    if learning is None:
        return parameter
    return DiscoveredParameter(
        name=parameter.name,
        kind=parameter.kind,
        annotation_source=(
            learning.signature_annotation.expr
            if learning.signature_annotation is not None
            else parameter.annotation_source
        ),
        default_source=(
            learning.signature_default_repr
            if learning.signature_default_repr is not None
            else parameter.default_source
        ),
        coerced_expression=parameter.coerced_expression,
    )


def _signature_annotation_for_property(
    package_name: str,
    prop: DiscoveredProperty,
) -> str:
    if package_name == "PySide6":
        return f"{_qt_property_python_type(prop.type_name)} | MissingType"
    return "Any | MissingType"


def _signature_annotation_for_omittable(annotation_source: str | None) -> str:
    if annotation_source is None:
        return "Any | MissingType"
    if "MissingType" in annotation_source:
        return annotation_source
    return f"{annotation_source} | MissingType"


def _qt_property_python_type(type_name: str) -> str:
    mapping = {
        "bool": "bool",
        "int": "int",
        "double": "float",
        "QString": "str",
    }
    return mapping.get(type_name, "Any")


def _render_type_ref(annotation_source: str | None) -> str:
    if annotation_source is None:
        return "None"
    return f'TypeRef(expr={annotation_source!r})'


def _render_string_tuple(values: tuple[str, ...]) -> str:
    if not values:
        return "()"
    rendered = ", ".join(f'"{value}"' for value in values)
    if len(values) == 1:
        rendered += ","
    return f"({rendered})"


def _render_prop_mode(
    has_constructor_parameter: bool,
    discovered_property: DiscoveredProperty | None,
) -> str:
    if discovered_property is None:
        return "PropMode.CREATE_ONLY_REMOUNT"
    if discovered_property.writable:
        return "PropMode.CREATE_UPDATE"
    if has_constructor_parameter:
        return "PropMode.CREATE_ONLY_REMOUNT"
    return "PropMode.READONLY"


def _render_setter_kind(
    package_name: str,
    discovered_property: DiscoveredProperty | None,
) -> str:
    if discovered_property is None or not discovered_property.writable:
        return "None"
    if package_name == "PySide6":
        return "AccessorKind.QT_PROPERTY"
    if package_name == "tkinter":
        return "AccessorKind.TK_CONFIG"
    return "AccessorKind.METHOD"


def _render_setter_name(
    package_name: str,
    discovered_property: DiscoveredProperty | None,
) -> str:
    if discovered_property is None or not discovered_property.writable:
        return "None"
    if package_name == "PySide6":
        return '"setProperty"'
    if package_name == "tkinter":
        return '"configure"'
    return "None"


def _render_getter_kind(
    package_name: str,
    discovered_property: DiscoveredProperty | None,
) -> str:
    if discovered_property is None or not discovered_property.readable:
        return "None"
    if package_name == "PySide6":
        return "AccessorKind.QT_PROPERTY"
    if package_name == "tkinter":
        return "AccessorKind.TK_CONFIG"
    return "AccessorKind.METHOD"


def _render_getter_name(
    package_name: str,
    discovered_property: DiscoveredProperty | None,
) -> str:
    if discovered_property is None or not discovered_property.readable:
        return "None"
    if package_name == "PySide6":
        return '"property"'
    if package_name == "tkinter":
        return '"cget"'
    return "None"


def _render_affects_identity(
    has_constructor_parameter: bool,
    discovered_property: DiscoveredProperty | None,
) -> str:
    if discovered_property is None:
        return "True" if has_constructor_parameter else "False"
    if discovered_property.writable:
        return "False"
    return "True" if has_constructor_parameter else "False"


def _to_snake_case(name: str) -> str:
    step_one = re.sub(r"(.)([A-Z][a-z]+)", r"\1_\2", name)
    return re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", step_one).lower()


def _should_skip_module(module_name: str) -> bool:
    return module_name.endswith(".__main__")


def _library_class_name(package_name: str) -> str:
    if package_name == "PySide6":
        return "PySide6UiLibrary"
    if package_name == "tkinter":
        return "TkinterUiLibrary"
    return f"{package_name.capitalize()}UiLibrary"


def _assign_public_names(
    root_module_name: str,
    widgets: Sequence[tuple[str, str]],
) -> tuple[str, ...]:
    package_name = root_module_name.split(".", 1)[0]
    base_names = [f"C{class_name}" for _, class_name in widgets]
    counts: dict[str, int] = {}
    for base_name in base_names:
        counts[base_name] = counts.get(base_name, 0) + 1
    resolved: list[str] = []
    used: set[str] = set()
    for (module_name, class_name), base_name in zip(widgets, base_names, strict=True):
        if counts[base_name] == 1 and base_name not in used:
            resolved_name = base_name
        else:
            module_suffix = _module_suffix_name(package_name, module_name)
            resolved_name = f"C{module_suffix}{class_name}" if module_suffix else base_name
            collision_index = 2
            while resolved_name in used:
                resolved_name = f"C{module_suffix}{class_name}{collision_index}"
                collision_index += 1
        used.add(resolved_name)
        resolved.append(resolved_name)
    return tuple(resolved)


def _module_suffix_name(package_name: str, module_name: str) -> str:
    segments = module_name.split(".")
    if segments and segments[0] == package_name:
        segments = segments[1:]
    if not segments:
        return ""
    return "".join(_capitalize_segment(segment) for segment in segments)


def _capitalize_segment(segment: str) -> str:
    parts = [part for part in re.split(r"[^a-zA-Z0-9]+", segment) if part]
    return "".join(part[:1].upper() + part[1:] for part in parts)


if __name__ == "__main__":
    # Allow `python pyrolyze_tools/generate_semantic_library.py` (cwd = package root);
    # otherwise `pyrolyze_tools` is not on sys.path.
    _pkg_root = Path(__file__).resolve().parent.parent
    if str(_pkg_root) not in sys.path:
        sys.path.insert(0, str(_pkg_root))
    raise SystemExit(main())
