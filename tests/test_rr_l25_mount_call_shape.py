"""Lane L25 regression tests: single-child mount call shapes (ENG-8).

The apply method's call shape is decided once, at resolve time, from the
method's signature. Signature-less toolkit builtins (PySide6) are read through
the toolkit's own signature registry; a method whose shape cannot be read is
rejected at resolve time unless the spec records ``apply_call_shape``.
"""

from __future__ import annotations

import inspect
import os
from typing import Any

import pytest
from frozendict import frozendict

from pyrolyze.backends.model import (
    MountCallShape,
    MountParamSpec,
    MountPointSpec,
    MountState,
    TypeRef,
)
from pyrolyze.backends.mounts import MountedRef, apply_mount_state, resolve_mount_ops


class _Child:
    pass


class _SignaturelessMethod:
    """A callable without an introspectable signature, like a C builtin."""

    def __init__(self, record: list[tuple[object, ...]], child_last: bool) -> None:
        self._record = record
        self._child_last = child_last

    @property
    def __signature__(self) -> inspect.Signature:
        raise ValueError("no signature found for builtin")

    def __call__(self, *args: object) -> None:
        if len(args) != 3:
            raise TypeError(f"wrong argument count {args!r}")
        child = args[-1] if self._child_last else args[0]
        if not isinstance(child, _Child):
            raise TypeError(f"called with wrong argument types {args!r}")
        self._record.append(args)


class _SignaturelessParent:
    def __init__(self) -> None:
        self.calls: list[tuple[object, ...]] = []
        self.set_cell = _SignaturelessMethod(self.calls, child_last=True)


# ``resolve_mount_ops`` works from the type, so expose the signature-less method
# on the class as well.
_SignaturelessParent.set_cell = _SignaturelessMethod([], child_last=True)  # type: ignore[attr-defined]


class _ChildLastParent:
    def __init__(self) -> None:
        self.calls: list[tuple[object, ...]] = []

    def set_cell(self, row: int, role: str, widget: object) -> None:
        self.calls.append((row, role, widget))


class _ChildMiddleParent:
    def set_cell(self, row: int, widget: object, role: str) -> None:  # pragma: no cover - never called
        raise AssertionError("an unsupported call shape must be rejected at resolve time")


def _cell_state(*, call_shape: MountCallShape | None = None) -> tuple[MountState, _Child]:
    extra: dict[str, Any] = {} if call_shape is None else {"apply_call_shape": call_shape}
    mount_point = MountPointSpec(
        name="cell",
        accepted_produced_type=TypeRef(f"{__name__}._Child"),
        params=(
            MountParamSpec(name="row", annotation=TypeRef("int"), keyed=True),
            MountParamSpec(name="role", annotation=TypeRef("str"), keyed=True),
        ),
        max_children=1,
        apply_method_name="set_cell",
        **extra,
    )
    child = _Child()
    values = {"row": 2, "role": "field"}
    return (
        MountState(
            mount_point=mount_point,
            instance_key=mount_point.instance_key(values),
            values=frozendict(values),
            objects=(MountedRef(node_id="child", value=child),),
        ),
        child,
    )


def test_child_last_signature_is_called_child_last() -> None:
    parent = _ChildLastParent()
    state, child = _cell_state()
    apply_mount_state(parent, old_state=None, new_state=state)
    assert parent.calls == [(2, "field", child)]


def test_signatureless_method_without_recorded_shape_is_rejected_at_resolve_time() -> None:
    state, _child = _cell_state()
    with pytest.raises(TypeError, match=r"_SignaturelessParent.*'cell'.*'set_cell'.*apply_call_shape"):
        resolve_mount_ops(_SignaturelessParent, state.mount_point)


def test_signatureless_method_uses_the_recorded_child_last_shape() -> None:
    parent = _SignaturelessParent()
    state, child = _cell_state(call_shape=MountCallShape(child_first=False, keyword_values=False))
    apply_mount_state(parent, old_state=None, new_state=state)
    assert parent.calls == [(2, "field", child)]


def test_child_between_keyed_values_is_rejected_at_resolve_time() -> None:
    state, _child = _cell_state()
    with pytest.raises(TypeError, match=r"_ChildMiddleParent.*'set_cell'"):
        resolve_mount_ops(_ChildMiddleParent, state.mount_point)


def test_mount_point_without_params_needs_no_signature() -> None:
    class Parent:
        set_only = _SignaturelessMethod([], child_last=False)

    mount_point = MountPointSpec(
        name="only",
        accepted_produced_type=TypeRef(f"{__name__}._Child"),
        max_children=1,
        apply_method_name="set_only",
    )
    assert resolve_mount_ops(Parent, mount_point).apply is not None


# ------------------------------------------------------------------ PySide6


@pytest.fixture(scope="module")
def qapp() -> Any:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    widgets = pytest.importorskip("PySide6.QtWidgets")
    return widgets.QApplication.instance() or widgets.QApplication([])


def _qt_state(mount_point: MountPointSpec, values: dict[str, object], child: object) -> MountState:
    return MountState(
        mount_point=mount_point,
        instance_key=mount_point.instance_key(values),
        values=frozendict(values),
        objects=(MountedRef(node_id="child", value=child),),
    )


def test_qt_form_layout_set_widget_is_child_last(qapp: Any) -> None:
    from PySide6.QtWidgets import QFormLayout, QLabel, QWidget

    host = QWidget()
    layout = QFormLayout(host)
    mount_point = MountPointSpec(
        name="widget",
        accepted_produced_type=TypeRef("PySide6.QtWidgets.QWidget"),
        params=(
            MountParamSpec(name="row", annotation=TypeRef("int"), keyed=True),
            MountParamSpec(
                name="role",
                annotation=TypeRef("PySide6.QtWidgets.QFormLayout.ItemRole"),
                keyed=True,
            ),
        ),
        max_children=1,
        apply_method_name="setWidget",
    )
    label = QLabel("name")
    state = _qt_state(mount_point, {"row": 0, "role": QFormLayout.ItemRole.FieldRole}, label)
    apply_mount_state(layout, old_state=None, new_state=state)
    assert layout.itemAt(0, QFormLayout.ItemRole.FieldRole).widget() is label


def test_qt_form_layout_cell_replacement_frees_the_cell_first(qapp: Any) -> None:
    # QFormLayout.setWidget refuses an occupied cell, so the replaced widget must
    # be detached (removeWidget) before the new one is set.
    from PySide6.QtWidgets import QFormLayout, QLabel, QWidget

    from pyrolyze.backends.mounts import apply_mount_states

    host = QWidget()
    layout = QFormLayout(host)
    mount_point = MountPointSpec(
        name="widget",
        accepted_produced_type=TypeRef("PySide6.QtWidgets.QWidget"),
        params=(
            MountParamSpec(name="row", annotation=TypeRef("int"), keyed=True),
            MountParamSpec(
                name="role",
                annotation=TypeRef("PySide6.QtWidgets.QFormLayout.ItemRole"),
                keyed=True,
            ),
        ),
        max_children=1,
        apply_method_name="setWidget",
    )
    values = {"row": 0, "role": QFormLayout.ItemRole.FieldRole}
    first, second = QLabel("first"), QLabel("second")
    old = _qt_state(mount_point, values, first)
    new = _qt_state(mount_point, values, second)
    apply_mount_states(layout, old_states=None, new_states={old.instance_key: old})
    apply_mount_states(layout, old_states={old.instance_key: old}, new_states={new.instance_key: new})
    assert layout.itemAt(0, QFormLayout.ItemRole.FieldRole).widget() is second


def test_qt_grid_layout_add_widget_is_child_first(qapp: Any) -> None:
    from PySide6.QtWidgets import QGridLayout, QLabel, QWidget

    host = QWidget()
    layout = QGridLayout(host)
    mount_point = MountPointSpec(
        name="widget",
        accepted_produced_type=TypeRef("PySide6.QtWidgets.QWidget"),
        params=(
            MountParamSpec(name="row", annotation=TypeRef("int"), keyed=True),
            MountParamSpec(name="column", annotation=TypeRef("int"), keyed=True),
            MountParamSpec(name="rowSpan", annotation=TypeRef("int")),
            MountParamSpec(name="columnSpan", annotation=TypeRef("int")),
        ),
        max_children=1,
        apply_method_name="addWidget",
        detach_method_name="removeWidget",
    )
    label = QLabel("cell")
    state = _qt_state(mount_point, {"row": 1, "column": 2, "rowSpan": 1, "columnSpan": 1}, label)
    apply_mount_state(layout, old_state=None, new_state=state)
    assert layout.itemAtPosition(1, 2).widget() is label
