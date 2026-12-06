"""Audit Qt signals against the PySide6 event learnings.

Run from the ``pyrolyze`` repository root with ``pyrolyze_qt6`` importable::

    python -m pyrolyze_tools.audit_qt_signals \\
        --accepted-catalog ../pyrolyze-qt6/src/pyrolyze_qt6/_generated
    python -m pyrolyze_tools.audit_qt_signals --emit --kind QAbstractItemView

For each audited class the report lists the signals that have a learning, the
signals without one, learnings naming a signal the class does not have, and
learnings on owned objects (``source_path``), which are not checked here.
``destroyed`` and ``objectNameChanged`` are skipped.

A signal is reported on the class that declares it when that class is audited
too, so the learning is added once and inherited through the MRO. Otherwise it
is reported on each audited class that has it.

``--emit`` prints ``UiEventLearning`` source for the missing signals, using the
arity rule: no arguments ``NONE``, one ``FIRST_ARG``, more ``ALL_ARGS``; of
overloads, the one with the most arguments. ``arg_types`` are filled from the
signal signature, mapped to PySide6 type names. The output is reviewed and
pasted into ``pyrolyze_qt6/learnings.py``. This tool never writes the catalog
or the learnings.
"""

from __future__ import annotations

import argparse
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
import importlib
from pathlib import Path
import re
import sys
from typing import Any

from frozendict import frozendict

from pyrolyze.backends.model import EventPayloadPolicy
from pyrolyze_tools.generate_semantic_library import (
    DiscoveredWidgetClass,
    _render_string_tuple,
    apply_learnings,
    discover_widget_classes,
    load_learnings,
)

ROOT_MODULE = "PySide6"

# Signals every QObject has that are not useful as widget events.
SKIPPED_SIGNALS: frozenset[str] = frozenset({"destroyed", "objectNameChanged"})

# Modules searched, after the widget's own, for a Qt class named in a signature.
_TYPE_MODULES: tuple[str, ...] = ("PySide6.QtCore", "PySide6.QtGui", "PySide6.QtWidgets")

# Qt value types whose PySide6 form is a Python builtin or typing expression.
_QT_TYPE_EXPRESSIONS: frozendict[str, str] = frozendict(
    {
        **{name: "int" for name in (
            "int", "uint", "short", "ushort", "long", "ulong", "qint8", "quint8", "qint16",
            "quint16", "qint32", "quint32", "qint64", "quint64", "qlonglong", "qulonglong",
            "qsizetype", "WId",
        )},
        **{name: "float" for name in ("double", "float", "qreal")},
        "bool": "bool",
        "QString": "str",
        "QChar": "str",
        "QStringList": "list[str]",
        "QVariant": "Any",
        "QVariantList": "list[Any]",
        "QVariantMap": "dict[str, Any]",
    }
)

# Qt typedefs spelled out as the template they stand for.
_QT_TYPE_ALIASES: frozendict[str, str] = frozendict(
    {
        "QModelIndexList": "QList<QModelIndex>",
        "QObjectList": "QList<QObject*>",
    }
)

# Used for a signature type that has no PySide6 class or builtin form.
_UNKNOWN_TYPE_EXPRESSION = "Any"

_SEQUENCE_TEMPLATE = re.compile(r"^(?:QList|QVector)<(?P<item>.+)>$")


@dataclass(frozen=True, slots=True)
class QtSignal:
    """A signal of a Qt class: its longest overload and the class that declares it."""

    name: str
    arg_types: tuple[str, ...]
    declaring_class: str

    @property
    def payload_policy(self) -> EventPayloadPolicy:
        """The arity rule: no arguments ``NONE``, one ``FIRST_ARG``, more ``ALL_ARGS``."""
        if not self.arg_types:
            return EventPayloadPolicy.NONE
        if len(self.arg_types) == 1:
            return EventPayloadPolicy.FIRST_ARG
        return EventPayloadPolicy.ALL_ARGS

    @property
    def event_name(self) -> str:
        return f"on_{self.name}"


@dataclass(frozen=True, slots=True)
class UnmatchedEventLearning:
    """A learning whose signal the class does not have."""

    event_name: str
    signal_name: str


@dataclass(frozen=True, slots=True)
class OwnedEventLearning:
    """A learning whose signal lives on an owned object; not checked statically."""

    event_name: str
    source_path: tuple[str, ...]
    signal_name: str


@dataclass(frozen=True, slots=True)
class ClassSignalAudit:
    class_name: str
    module_name: str
    learned: tuple[str, ...]
    missing: tuple[QtSignal, ...]
    unknown: tuple[UnmatchedEventLearning, ...]
    owned: tuple[OwnedEventLearning, ...]


def qt_signals(widget_class: type[Any]) -> tuple[QtSignal, ...]:
    """Return the class's signals from ``staticMetaObject``, sorted by name.

    Inherited signals are included. Of overloads, the one with the most
    arguments is kept. ``destroyed`` and ``objectNameChanged`` are skipped.
    """
    return tuple(
        signal for signal in _all_qt_signals(widget_class) if signal.name not in SKIPPED_SIGNALS
    )


def audit_widgets(widgets: Sequence[DiscoveredWidgetClass]) -> tuple[ClassSignalAudit, ...]:
    """Audit each widget's learned events, already MRO-merged, against its signals."""
    audited_names = frozenset(widget.class_name for widget in widgets)
    audits: list[ClassSignalAudit] = []
    for widget in widgets:
        widget_class = _import_widget_class(widget)
        if widget_class is None:
            continue
        audits.append(_audit_widget(widget, widget_class, audited_names))
    return tuple(audits)


def render_audit_report(audits: Iterable[ClassSignalAudit]) -> str:
    lines: list[str] = []
    missing_total = 0
    unknown_total = 0
    for audit in audits:
        missing_total += len(audit.missing)
        unknown_total += len(audit.unknown)
        lines.append(f"{audit.class_name} ({audit.module_name})")
        lines.append(f"  learned: {', '.join(audit.learned) or '-'}")
        lines.append(
            "  missing: "
            + (", ".join(f"{signal.name}({', '.join(signal.arg_types)})" for signal in audit.missing) or "-")
        )
        for unmatched in audit.unknown:
            lines.append(f"  unknown: {unmatched.event_name} -> {unmatched.signal_name}")
        for owned in audit.owned:
            lines.append(
                f"  owned, not checked: {owned.event_name} -> "
                f"{'.'.join((*owned.source_path, owned.signal_name))}"
            )
    lines.append(f"missing signals: {missing_total}; learnings naming unknown signals: {unknown_total}")
    return "\n".join(lines) + "\n"


def emit_missing_learnings_source(audits: Iterable[ClassSignalAudit]) -> str:
    """Return ``"Class": UiWidgetLearning(...)`` entries for the missing signals.

    The entries are mapping items for ``LEARNINGS``. Merge them by hand into a
    class's existing entry.
    """
    lines: list[str] = []
    for audit in audits:
        if not audit.missing:
            continue
        lines.extend(
            [
                f'"{audit.class_name}": UiWidgetLearning(',
                "    event_learnings=frozendict(",
                "        {",
            ]
        )
        for signal in audit.missing:
            lines.extend(
                [
                    f'            "{signal.event_name}": UiEventLearning(',
                    f'                signal_name="{signal.name}",',
                    f"                payload_policy=EventPayloadPolicy.{signal.payload_policy.name},",
                ]
            )
            if signal.arg_types:
                lines.append(f"                arg_types={_render_string_tuple(signal.arg_types)},")
            lines.append("            ),")
        lines.extend(
            [
                "        }",
                "    )",
                "),",
            ]
        )
    return "\n".join(lines) + ("\n" if lines else "")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--emit",
        action="store_true",
        help="Print UiEventLearning source for the missing signals instead of the report.",
    )
    parser.add_argument(
        "--kind",
        action="append",
        default=[],
        help="Print only this class (repeatable). The whole set is still audited.",
    )
    parser.add_argument(
        "--accepted-catalog",
        type=Path,
        help="Grouped catalog directory; audit only the kinds it accepts.",
    )
    args = parser.parse_args(argv)
    widgets = apply_learnings(discover_widget_classes(ROOT_MODULE), load_learnings(ROOT_MODULE))
    if args.accepted_catalog is not None:
        from pyrolyze_tools.preserve_native_catalog import (
            catalog_public_names,
            catalog_source_from_groups,
        )

        accepted = catalog_public_names(catalog_source_from_groups(args.accepted_catalog))
        widgets = [widget for widget in widgets if widget.public_name in accepted]
    audits = audit_widgets(widgets)
    if args.kind:
        selected = frozenset(args.kind)
        audits = tuple(audit for audit in audits if audit.class_name in selected)
    if args.emit:
        print(emit_missing_learnings_source(audits), end="")
    else:
        print(render_audit_report(audits), end="")
    return 0


def _audit_widget(
    widget: DiscoveredWidgetClass,
    widget_class: type[Any],
    audited_names: frozenset[str],
) -> ClassSignalAudit:
    all_signals = {signal.name: signal for signal in _all_qt_signals(widget_class)}
    class_chain = _meta_class_chain(widget_class)
    learned_signals: set[str] = set()
    unknown: list[UnmatchedEventLearning] = []
    owned: list[OwnedEventLearning] = []
    for event_name in sorted(widget.event_learnings):
        learning = widget.event_learnings[event_name]
        if learning.source_path:
            owned.append(
                OwnedEventLearning(
                    event_name=event_name,
                    source_path=learning.source_path,
                    signal_name=learning.signal_name,
                )
            )
        elif learning.signal_name in all_signals:
            learned_signals.add(learning.signal_name)
        else:
            unknown.append(
                UnmatchedEventLearning(event_name=event_name, signal_name=learning.signal_name)
            )
    missing = tuple(
        signal
        for signal in qt_signals(widget_class)
        if signal.name not in learned_signals
        and not _reported_on_audited_base(signal, class_chain, audited_names)
    )
    return ClassSignalAudit(
        class_name=widget.class_name,
        module_name=widget.module_name,
        learned=tuple(sorted(learned_signals)),
        missing=missing,
        unknown=tuple(unknown),
        owned=tuple(owned),
    )


def _reported_on_audited_base(
    signal: QtSignal,
    class_chain: tuple[str, ...],
    audited_names: frozenset[str],
) -> bool:
    """True when an audited base, up to the declaring class, reports the signal instead."""
    if signal.declaring_class not in class_chain:
        return False
    declaring_index = class_chain.index(signal.declaring_class)
    return any(name in audited_names for name in class_chain[1 : declaring_index + 1])


def _all_qt_signals(widget_class: type[Any]) -> tuple[QtSignal, ...]:
    from PySide6.QtCore import QMetaMethod

    meta_object = getattr(widget_class, "staticMetaObject", None)
    if meta_object is None:
        return ()
    longest: dict[str, QtSignal] = {}
    for index in range(meta_object.methodCount()):
        method = meta_object.method(index)
        if method.methodType() != QMetaMethod.MethodType.Signal:
            continue
        name = bytes(method.name().data()).decode()
        arg_types = tuple(
            _pyside6_type_expression(bytes(type_name.data()).decode(), widget_class)
            for type_name in method.parameterTypes()
        )
        current = longest.get(name)
        if current is None or len(arg_types) > len(current.arg_types):
            longest[name] = QtSignal(
                name=name,
                arg_types=arg_types,
                declaring_class=_declaring_class_name(meta_object, index),
            )
    return tuple(longest[name] for name in sorted(longest))


def _declaring_class_name(meta_object: Any, method_index: int) -> str:
    declaring = meta_object
    while declaring.methodOffset() > method_index:
        declaring = declaring.superClass()
    return str(declaring.className())


def _meta_class_chain(widget_class: type[Any]) -> tuple[str, ...]:
    names: list[str] = []
    meta_object = getattr(widget_class, "staticMetaObject", None)
    while meta_object is not None:
        names.append(str(meta_object.className()))
        meta_object = meta_object.superClass()
    return tuple(names)


def _pyside6_type_expression(qt_type_name: str, widget_class: type[Any]) -> str:
    """Map a normalized Qt signature type to a PySide6 type expression."""
    type_name = qt_type_name.removesuffix("*").strip()
    type_name = _QT_TYPE_ALIASES.get(type_name, type_name)
    builtin = _QT_TYPE_EXPRESSIONS.get(type_name)
    if builtin is not None:
        return builtin
    sequence = _SEQUENCE_TEMPLATE.match(type_name)
    if sequence is not None:
        return f"list[{_pyside6_type_expression(sequence.group('item'), widget_class)}]"
    parts = tuple(type_name.split("::"))
    if not all(part.isidentifier() for part in parts):
        return _UNKNOWN_TYPE_EXPRESSION
    for owner in widget_class.__mro__:
        if _resolve_type(owner, parts) is not None:
            return ".".join((owner.__module__, owner.__qualname__, *parts))
    for module_name in _type_search_modules(widget_class):
        if _resolve_type(sys.modules[module_name], parts) is not None:
            return ".".join((module_name, *parts))
    return _UNKNOWN_TYPE_EXPRESSION


def _resolve_type(scope: object, parts: tuple[str, ...]) -> type[Any] | None:
    value: object = scope
    for part in parts:
        value = getattr(value, part, None)
        if value is None:
            return None
    return value if isinstance(value, type) else None


def _type_search_modules(widget_class: type[Any]) -> tuple[str, ...]:
    """The widget's module, then QtCore, QtGui, QtWidgets, then other loaded PySide6 modules."""
    for module_name in _TYPE_MODULES:
        importlib.import_module(module_name)
    preferred = (widget_class.__module__, *_TYPE_MODULES)
    loaded = sorted(
        name
        for name in tuple(sys.modules)
        if name.startswith(f"{ROOT_MODULE}.Qt") and "." not in name.removeprefix(f"{ROOT_MODULE}.")
    )
    ordered = dict.fromkeys((*preferred, *loaded))
    return tuple(name for name in ordered if name in sys.modules)


def _import_widget_class(widget: DiscoveredWidgetClass) -> type[Any] | None:
    try:
        widget_class = getattr(importlib.import_module(widget.module_name), widget.class_name)
    except (ImportError, AttributeError):
        return None
    if not isinstance(widget_class, type) or getattr(widget_class, "staticMetaObject", None) is None:
        return None
    return widget_class


if __name__ == "__main__":
    raise SystemExit(main())
