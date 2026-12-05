# Reconciler And UI Node Model

## Purpose

Explain the frozen v1 UI node model, normalization, identity rules, and owner
reconciliation.

Generated backend libraries (`pyrolyze_qt6`, `pyrolyze_tk`,
`pyrolyze_dearpygui`) do not use this model; they are reconciled by the
spec-driven `MountableEngine` in `src/pyrolyze/backends/mountable_engine.py`
(see [UI_Libraries_And_Backend_Adapters.md](UI_Libraries_And_Backend_Adapters.md)).

## Current implementation

The V1 reconciler lives in `src/pyrolyze/runtime/mount_reconciler.py`; the
node model it works on is in `src/pyrolyze/runtime/ui_nodes.py`.

Current flow:

1. authored code emits `UIElement`
2. committed UI is normalized into `UiNodeSpec`
3. the backend reconciles an owner region
4. nodes are reused, updated, replaced, or removed by `UiNodeId`; nodes mounted
   before a failed reconcile are disposed

Important structures:

- `UiNodeDescriptorRegistry`
- `FROZEN_V1_REGISTRY`
- `UiNodeSpec`
- `UiNodeId`
- `UiOwnerCommitState`
- `UiBackendAdapter`, `UiNodeBinding`
- `reconcile_owner(...)`, `mount_subtree(...)`

These are internal names in `pyrolyze.runtime.mount_reconciler` and
`pyrolyze.runtime.ui_nodes`; they are not exported from `pyrolyze.runtime`.

The frozen v1 registry currently defines:

- `section`
- `row`
- `badge`
- `button`
- `text_field`
- `toggle`
- `select_field`

## Code map

- reconciliation
  - `src/pyrolyze/runtime/mount_reconciler.py`
- descriptors, normalization, node types
  - `src/pyrolyze/runtime/ui_nodes.py`
- remaining backend binding implementation
  - `pyrolyze_dearpygui.legacy_host` (in the `pyrolyze-dearpygui` package)

## Primary tests

- `tests/test_mount_reconciler.py`
- `tests/test_rr_l22_reconciler.py`
- `tests/test_ui_node_bindings.py`
- `tests/test_ui_reconciliation.py`
- `tests/test_context_graph_phase7_native_ui.py`

## Known limitations

- the shipped registry is intentionally small
- custom UIElement kinds are not automatic; they require descriptor and backend work

## Future proposals

- more registry kinds
- backend-independent helpers for custom kinds
- richer identity and diff policies where needed
