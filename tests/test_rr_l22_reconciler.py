"""Release-readiness lane L22: one V1 reconciler (CRUFT-8) that cleans up after
a failed reconcile (RT-17)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

import pytest

import pyrolyze.runtime as runtime
from pyrolyze.runtime import mount_reconciler, ui_nodes
from pyrolyze.runtime.context import ModuleRegistry, SlotId
from pyrolyze.runtime.ui_nodes import (
    UiBackendAdapter,
    UiNode,
    UiNodeId,
    UiNodeSpec,
    UiOwnerCommitState,
)


module_registry = ModuleRegistry()
_MODULE_ID = module_registry.module_id("tests.rr_l22_reconciler")
_OWNER_SLOT = SlotId(_MODULE_ID, 1, line_no=10)

_RECONCILER_NAMES = ("mount_subtree", "reconcile_children", "reconcile_owner", "remount_owner_region")


def _node_id(index: int) -> UiNodeId:
    return UiNodeId(owner_slot_id=_OWNER_SLOT, region_index=index)


def _badge(index: int, text: str = "Ready") -> UiNodeSpec:
    return UiNodeSpec(
        node_id=_node_id(index),
        kind="badge",
        props={"text": text, "tone": None, "visible": True},
    )


def _section(index: int, *children: UiNodeSpec, title: str = "S") -> UiNodeSpec:
    return UiNodeSpec(
        node_id=_node_id(index),
        kind="section",
        props={"title": title, "accent": None, "visible": True},
        children=children,
    )


@dataclass(eq=False)
class _Binding:
    spec: UiNodeSpec
    log: list[tuple[Any, ...]]
    attached: list[UiNode] = field(default_factory=list)
    disposed: bool = False

    def update_props(
        self,
        next_spec: UiNodeSpec,
        *,
        changed_props: dict[str, Any],
        changed_events: dict[str, Callable[..., None] | None],
    ) -> None:
        self.log.append(("update", next_spec.node_id.region_index, tuple(sorted(changed_props))))
        self.spec = next_spec

    def place_child(self, child: UiNode, index: int) -> None:
        self.log.append(("place", self.spec.node_id.region_index, child.spec.node_id.region_index, index))
        if child in self.attached:
            self.attached.remove(child)
        self.attached.insert(index, child)

    def detach_child(self, child: UiNode) -> None:
        self.log.append(("detach", self.spec.node_id.region_index, child.spec.node_id.region_index))
        if child in self.attached:
            self.attached.remove(child)

    def dispose(self) -> None:
        self.log.append(("dispose", self.spec.node_id.region_index))
        self.disposed = True


@dataclass
class _Backend(UiBackendAdapter):
    backend_id: str = "fake"
    fail_for: set[int] = field(default_factory=set)
    fail_budget: int = 0
    log: list[tuple[Any, ...]] = field(default_factory=list)
    bindings: list[_Binding] = field(default_factory=list)

    def create_binding(self, spec: UiNodeSpec, *, parent_binding: Any | None) -> _Binding:
        index = spec.node_id.region_index
        if index in self.fail_for and self.fail_budget > 0:
            self.fail_budget -= 1
            raise RuntimeError(f"create_binding failed for {index}")
        self.log.append(("create", index))
        binding = _Binding(spec=spec, log=self.log)
        self.bindings.append(binding)
        return binding

    def can_reuse(self, current: UiNode, next_spec: UiNodeSpec) -> bool:
        return True

    def assert_ui_thread(self) -> None:
        return None

    def post_to_ui(self, callback: Callable[[], None]) -> None:
        callback()

    def live_indices(self) -> list[int]:
        return sorted(b.spec.node_id.region_index for b in self.bindings if not b.disposed)


def _tree_indices(nodes: list[UiNode]) -> list[int]:
    out: list[int] = []
    for node in nodes:
        out.append(node.spec.node_id.region_index)
        out.extend(_tree_indices(node.children))
    return sorted(out)


def _root_binding(backend: _Backend) -> _Binding:
    return _Binding(spec=_section(0), log=backend.log)


# --- CRUFT-8 -----------------------------------------------------------------


@pytest.mark.parametrize("name", _RECONCILER_NAMES)
def test_reconciler_names_resolve_to_the_single_implementation(name: str) -> None:
    implementation = getattr(mount_reconciler, name)
    assert getattr(ui_nodes, name) is implementation
    assert not hasattr(runtime, name)  # CRUFT-10: not part of pyrolyze.runtime
    namespace: dict[str, Any] = {}
    exec(f"from pyrolyze.runtime.ui_nodes import {name}", namespace)
    assert namespace[name] is implementation


def test_ui_nodes_rejects_unknown_attributes() -> None:
    with pytest.raises(AttributeError):
        getattr(ui_nodes, "no_such_reconciler_name")


@pytest.mark.parametrize("name", ["_can_reuse_node", "BackendId"])
def test_ui_nodes_drops_private_and_unused_names(name: str) -> None:
    assert name not in ui_nodes.__all__
    assert not hasattr(ui_nodes, name)


def _run_scenario(reconcile: Callable[..., None]) -> tuple[list[tuple[Any, ...]], list[int]]:
    backend = _Backend()
    root = _root_binding(backend)
    owner = UiOwnerCommitState(owner_id="owner")
    steps: tuple[tuple[UiNodeSpec, ...], ...] = (
        (_badge(1), _section(2, _badge(3), _badge(4)), _badge(5)),
        (_badge(5), _section(2, _badge(4), _badge(3, text="x")), _badge(6)),
        (_section(2, _badge(4)),),
        (),
    )
    for specs in steps:
        reconcile(owner, specs, backend=backend, parent_binding=root)
    return backend.log, backend.live_indices()


def test_public_entry_points_behave_identically() -> None:
    public_log, public_live = _run_scenario(ui_nodes.reconcile_owner)
    backend_log, backend_live = _run_scenario(mount_reconciler.reconcile_owner)
    assert public_log == backend_log
    assert public_live == backend_live == []


# --- RT-17 -------------------------------------------------------------------


def test_failed_create_binding_does_not_leak_bindings_across_retries() -> None:
    backend = _Backend()
    root = _root_binding(backend)
    owner = UiOwnerCommitState(owner_id="owner")
    ui_nodes.reconcile_owner(owner, (_badge(1),), backend=backend, parent_binding=root)

    next_specs = (_badge(1), _badge(3), _badge(2), _badge(4))
    backend.fail_for = {2}
    backend.fail_budget = 1
    with pytest.raises(RuntimeError, match="failed for 2"):
        ui_nodes.reconcile_owner(owner, next_specs, backend=backend, parent_binding=root)
    assert backend.live_indices() == [1]
    assert _tree_indices(owner.mounted_nodes) == [1]

    for _ in range(2):
        ui_nodes.reconcile_owner(owner, next_specs, backend=backend, parent_binding=root)
        assert backend.live_indices() == _tree_indices(owner.mounted_nodes) == [1, 2, 3, 4]
        assert [n.spec.node_id.region_index for n in root.attached] == [1, 3, 2, 4]


def test_failed_nested_create_disposes_partially_mounted_subtree() -> None:
    backend = _Backend()
    root = _root_binding(backend)
    owner = UiOwnerCommitState(owner_id="owner")
    ui_nodes.reconcile_owner(owner, (_badge(1),), backend=backend, parent_binding=root)

    next_specs = (_badge(1), _section(2, _badge(3), _badge(4), _badge(5)))
    backend.fail_for = {5}
    backend.fail_budget = 1
    with pytest.raises(RuntimeError, match="failed for 5"):
        ui_nodes.reconcile_owner(owner, next_specs, backend=backend, parent_binding=root)
    assert backend.live_indices() == [1]

    ui_nodes.reconcile_owner(owner, next_specs, backend=backend, parent_binding=root)
    assert backend.live_indices() == _tree_indices(owner.mounted_nodes) == [1, 2, 3, 4, 5]


def test_failed_reconcile_disposes_replacement_nodes_and_keeps_previous_nodes() -> None:
    @dataclass
    class _NoReuseBackend(_Backend):
        def can_reuse(self, current: UiNode, next_spec: UiNodeSpec) -> bool:
            return False

    backend = _NoReuseBackend()
    root = _root_binding(backend)
    owner = UiOwnerCommitState(owner_id="owner")
    ui_nodes.reconcile_owner(owner, (_badge(1), _badge(2)), backend=backend, parent_binding=root)
    previous = list(owner.mounted_nodes)

    backend.fail_for = {2}
    backend.fail_budget = 1
    with pytest.raises(RuntimeError, match="failed for 2"):
        ui_nodes.reconcile_owner(
            owner, (_badge(1, text="n"), _badge(2, text="n")), backend=backend, parent_binding=root
        )
    assert owner.mounted_nodes == previous
    assert not any(node.binding.disposed for node in previous)  # type: ignore[attr-defined]
    assert backend.live_indices() == [1, 2]
    assert len([b for b in backend.bindings if not b.disposed]) == 2
