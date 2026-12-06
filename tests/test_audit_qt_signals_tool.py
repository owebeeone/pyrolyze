from __future__ import annotations

from pathlib import Path

import pytest
from frozendict import frozendict

from pyrolyze.backends.model import (
    EventPayloadPolicy,
    UiEventLearning,
    UiWidgetLearning,
)

pytest.importorskip("PySide6.QtWidgets")

from pyrolyze_tools.audit_qt_signals import (  # noqa: E402
    OwnedEventLearning,
    QtSignal,
    UnmatchedEventLearning,
    audit_widgets,
    emit_missing_learnings_source,
    main,
    qt_signals,
    render_audit_report,
)
from pyrolyze_tools.generate_semantic_library import (  # noqa: E402
    DiscoveredWidgetClass,
    apply_learnings,
)


def _qt_widget(class_name: str) -> DiscoveredWidgetClass:
    return DiscoveredWidgetClass(
        module_name="PySide6.QtWidgets",
        class_name=class_name,
        public_name=f"C{class_name}",
        parameters=(),
    )


def test_qt_signals_reads_the_meta_object_and_keeps_the_longest_overload() -> None:
    from PySide6.QtWidgets import QAbstractButton

    signals = {signal.name: signal for signal in qt_signals(QAbstractButton)}

    assert signals["clicked"] == QtSignal(name="clicked", arg_types=("bool",), declaring_class="QAbstractButton")
    assert signals["pressed"] == QtSignal(name="pressed", arg_types=(), declaring_class="QAbstractButton")
    assert signals["customContextMenuRequested"].declaring_class == "QWidget"
    assert "destroyed" not in signals
    assert "objectNameChanged" not in signals


def test_qt_signals_maps_signal_parameter_types_to_pyside6_names() -> None:
    from PySide6.QtWidgets import QCheckBox, QComboBox, QMenu, QTableView

    table = {signal.name: signal.arg_types for signal in qt_signals(QTableView)}
    menu = {signal.name: signal.arg_types for signal in qt_signals(QMenu)}
    combo = {signal.name: signal.arg_types for signal in qt_signals(QComboBox)}
    check = {signal.name: signal.arg_types for signal in qt_signals(QCheckBox)}

    assert table["doubleClicked"] == ("PySide6.QtCore.QModelIndex",)
    assert table["iconSizeChanged"] == ("PySide6.QtCore.QSize",)
    assert menu["triggered"] == ("PySide6.QtGui.QAction",)
    assert combo["currentIndexChanged"] == ("int",)
    assert combo["currentTextChanged"] == ("str",)
    assert check["checkStateChanged"] == ("PySide6.QtCore.Qt.CheckState",)


def test_type_mapping_resolves_aliases_class_scoped_enums_and_other_modules() -> None:
    from PySide6.QtWidgets import QAbstractItemView, QDockWidget

    from pyrolyze_tools.audit_qt_signals import _pyside6_type_expression

    assert _pyside6_type_expression("QModelIndexList", QAbstractItemView) == (
        "list[PySide6.QtCore.QModelIndex]"
    )
    # An unqualified name the class itself scopes.
    assert _pyside6_type_expression("DockWidgetFeature", QDockWidget) == (
        "PySide6.QtWidgets.QDockWidget.DockWidgetFeature"
    )
    # A class from a PySide6 module that is loaded but not searched first.
    import PySide6.QtNetwork  # noqa: F401

    assert _pyside6_type_expression("QHostAddress", QAbstractItemView) == (
        "PySide6.QtNetwork.QHostAddress"
    )
    assert _pyside6_type_expression("QMultiMap<QString,QUrl>", QAbstractItemView) == "Any"


def test_audit_reports_learned_missing_and_unknown_signals_per_declaring_class() -> None:
    widgets = apply_learnings(
        [_qt_widget("QAbstractButton"), _qt_widget("QPushButton")],
        frozendict(
            {
                "QAbstractButton": UiWidgetLearning(
                    event_learnings=frozendict(
                        {
                            "on_clicked": UiEventLearning(
                                signal_name="clicked",
                                payload_policy=EventPayloadPolicy.FIRST_ARG,
                            ),
                            "on_bogus": UiEventLearning(signal_name="noSuchSignal"),
                            "on_owned": UiEventLearning(
                                signal_name="selectionChanged",
                                source_path=("selectionModel",),
                            ),
                        }
                    )
                ),
            }
        ),
    )

    audits = {audit.class_name: audit for audit in audit_widgets(widgets)}
    button = audits["QAbstractButton"]
    push = audits["QPushButton"]

    assert button.learned == ("clicked",)
    assert {signal.name for signal in button.missing} >= {"pressed", "released", "toggled"}
    # QWidget is not audited here, so its signals are reported on the nearest audited class.
    assert "customContextMenuRequested" in {signal.name for signal in button.missing}
    assert button.unknown == (UnmatchedEventLearning(event_name="on_bogus", signal_name="noSuchSignal"),)
    assert button.owned == (
        OwnedEventLearning(
            event_name="on_owned",
            source_path=("selectionModel",),
            signal_name="selectionChanged",
        ),
    )
    # Signals declared by an audited base are reported once, on that base.
    assert push.learned == ("clicked",)
    assert "pressed" not in {signal.name for signal in push.missing}
    assert "customContextMenuRequested" not in {signal.name for signal in push.missing}
    assert push.unknown == (UnmatchedEventLearning(event_name="on_bogus", signal_name="noSuchSignal"),)

    report = render_audit_report(audits.values())
    assert "QAbstractButton (PySide6.QtWidgets)" in report
    assert "unknown: on_bogus -> noSuchSignal" in report


def test_emit_uses_the_arity_rule_and_renders_pasteable_learnings() -> None:
    widgets = apply_learnings(
        [_qt_widget("QAbstractButton"), _qt_widget("QTableView")],
        frozendict(
            {
                "QAbstractButton": UiWidgetLearning(
                    event_learnings=frozendict(
                        {"on_clicked": UiEventLearning(signal_name="clicked")}
                    )
                ),
            }
        ),
    )

    source = emit_missing_learnings_source(audit_widgets(widgets))
    namespace: dict[str, object] = {
        "EventPayloadPolicy": EventPayloadPolicy,
        "UiEventLearning": UiEventLearning,
        "UiWidgetLearning": UiWidgetLearning,
        "frozendict": frozendict,
    }
    emitted = eval("{" + source + "}", namespace)
    button_events = emitted["QAbstractButton"].event_learnings
    table_events = emitted["QTableView"].event_learnings

    assert "on_clicked" not in button_events
    assert button_events["on_pressed"] == UiEventLearning(
        signal_name="pressed",
        payload_policy=EventPayloadPolicy.NONE,
    )
    assert button_events["on_toggled"] == UiEventLearning(
        signal_name="toggled",
        payload_policy=EventPayloadPolicy.FIRST_ARG,
        arg_types=("bool",),
    )
    assert table_events["on_doubleClicked"] == UiEventLearning(
        signal_name="doubleClicked",
        payload_policy=EventPayloadPolicy.FIRST_ARG,
        arg_types=("PySide6.QtCore.QModelIndex",),
    )
    assert "on_destroyed" not in table_events


def test_emit_uses_all_args_for_signals_with_several_arguments() -> None:
    widgets = [_qt_widget("QCalendarWidget")]

    source = emit_missing_learnings_source(audit_widgets(widgets))
    namespace: dict[str, object] = {
        "EventPayloadPolicy": EventPayloadPolicy,
        "UiEventLearning": UiEventLearning,
        "UiWidgetLearning": UiWidgetLearning,
        "frozendict": frozendict,
    }
    events = eval("{" + source + "}", namespace)["QCalendarWidget"].event_learnings

    assert events["on_currentPageChanged"] == UiEventLearning(
        signal_name="currentPageChanged",
        payload_policy=EventPayloadPolicy.ALL_ARGS,
        arg_types=("int", "int"),
    )


def test_main_prints_the_report_for_selected_kinds(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--kind", "QTableView"]) == 0
    report = capsys.readouterr().out

    assert "QTableView (PySide6.QtWidgets)" in report
    assert "QPushButton" not in report


def test_main_limits_the_audit_to_the_accepted_catalog(
    capsys: pytest.CaptureFixture[str],
) -> None:
    import pyrolyze_qt6

    catalog = Path(pyrolyze_qt6.__file__).parent / "_generated"
    if not (catalog / "index.py").exists():
        pytest.skip("the accepted pyrolyze-qt6 catalog is not on disk")

    assert main(["--accepted-catalog", str(catalog)]) == 0
    report = capsys.readouterr().out

    assert "QTableView (PySide6.QtWidgets)" in report
    # Discovered but not accepted into the catalog.
    assert "QAxWidget" not in report


def test_main_emit_prints_learning_source(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import pyrolyze_tools.audit_qt_signals as audit

    # Audit against learnings without the QAbstractItemView entry, so the test
    # does not depend on which signals the live learnings already cover.
    live = audit.load_learnings(audit.ROOT_MODULE)
    monkeypatch.setattr(
        audit,
        "load_learnings",
        lambda _root: frozendict({k: v for k, v in live.items() if k != "QAbstractItemView"}),
    )
    # The whole accepted catalog is audited; --kind only selects what is printed.
    # doubleClicked is declared by QAbstractItemView, so it is proposed there.
    assert main(["--emit", "--kind", "QAbstractItemView", "--kind", "QTableView"]) == 0
    source = capsys.readouterr().out

    assert '"QAbstractItemView": UiWidgetLearning(' in source
    assert '"on_doubleClicked": UiEventLearning(' in source
    assert source.count('"on_doubleClicked": UiEventLearning(') == 1
