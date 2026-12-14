# Rendering Backend Bug List

Recorded: 2026-10-04.

This is a review backlog, not authorization to implement fixes. Lifecycle
integration remains a separate workstream. The visual-ordering fix stays deferred
until the agreed lifecycle integration checkpoint.

## Scope And Evidence

There are two author-facing rendering paths:

- Generic semantic UI, with handwritten Qt 6, Tkinter, and Dear PyGui adapters.
- Toolkit-native UI, with generated libraries and the shared mountable engine.

The generic **testing** backend is a test model, not the generic semantic UI
renderer. The unified native API is a facade over native libraries, not a third
rendering engine.

Initial evidence combined source inspection, two read-only attachment probes,
and existing failure reports. The Tk scan follow-up below adds worktree test
results. Historical timing figures elsewhere remain historical measurements.

## Backlog Summary

| Item | Classification | Evidence / status |
| --- | --- | --- |
| 1. Retained nested Qt layout loses sibling position | Correctness bug | Existing failure analysis and regression tests; user-confirmed deferred issue |
| 2. Native Tk pack sync repeatedly queries all children | Performance defect | Fixed in isolated rendering worktree; not merged |
| 3. Toolkit generators drop mount mutation policy | Descriptor/generator gap | Current model supports policy; real generators do not carry it through |
| 4. Native child reconciliation omits edit deltas | Unnecessary attachment churn | Current call shape plus Qt attachment-layer probe |
| 5. Visible native Tk remains slow | Unresolved performance investigation | Historical report; current cause and timing need remeasurement |
| 6. Native Qt catalog initializes eagerly | Deferred startup optimization | Existing requirements; no fresh startup profile |

## 1. Retained Nested Qt Layout Loses Sibling Position

After an update that changes a preceding conditional sibling, a retained bare
`QHBoxLayout` moves below a trailing label. The row's contents update correctly
and its subtree remains live, but its parent-owned visual placement is wrong.
A QWidget-wrapped row does not exhibit the same recorded failure.

Expected parent order is top label, page label, controls row, trailing label.
The recorded actual order puts the controls row after the trailing label.

Evidence and existing coverage:

- [Nested layout failure analysis](mount-surface-placement/PySide6NestedLayoutFailureAnalysis.md).
- [Native Qt regression](../tests/test_pyside6_native_host.py):
  `test_native_pyside6_conditional_nested_layout_toggle_keeps_row_above_trailing_label`.
- [Testing-backend regression](../tests/test_generic_backend_host_surface_runtime.py):
  `test_buggy_reconcile_mode_keeps_retained_nested_row_above_trailing_sibling`.
- [Recorded integration baseline](PytoLifecyleIntegI0Findings.md).

The existing [host-surface placement plan](mount-surface-placement/HostSurfacePlacementPlan.md)
and [design](mount-surface-placement/HostSurfacePlacementDesign.md) describe
placement modeling. They are not evidence that the real Qt defect is fixed.
Mixed widget/layout attachment surfaces are relevant, but the exact fix is not
established by this review.

Completion criterion: an incremental update must produce the same host sibling
order as a fresh render, retain the intended objects, and preserve the nested
row's internal order. Structural graph order alone is insufficient.

## 2. Native Tk Pack Sync Repeatedly Queries All Children

This is a Pyrolyze implementation issue, not a demonstrated Tk library bug.

In [mounts.py](../src/pyrolyze/backends/mounts.py),
`_sync_child_pack_mount` queries `pack_slaves()` initially, then calls
`_pack_geometry_matches` for every retained child. That helper queries the whole
list again, materializes a tuple, and searches it with `.index(child)`.
Consequently, even a one-child append incurs quadratic child-list work.

A synthetic parent/child probe using the real synchronization helper produced:

| Retained children before one append | Full-list queries | Child references returned across queries | Pack calls |
| ---: | ---: | ---: | ---: |
| 100 | 101 | 10,200 | 1 |
| 200 | 201 | 40,400 | 1 |
| 400 | 401 | 160,800 | 1 |

The probe used no real Tk window. These are operation counts, not application
timings. They do not prove this defect explains the entire visible-window
slowdown in item 5.

The handwritten [semantic Tk adapter](../src/pyrolyze/pyrolyze_tkinter.py) caches
pack order and avoids these repeated full-list round trips for small edits. It
still performs some Python list work; this is not a claim that its entire
reconciliation path is linear.

Fix direction: snapshot placement once per synchronization and maintain an
order/index view as actual moves occur. Preserve geometry changes, anchor
ordering, and removal behavior. Do not restore full forget/repack behavior.

Coverage location: [mount runtime tests](../tests/test_mount_point_runtime.py)
already provide fake pack objects and reorder/removal checks. Add a narrow
query-count regression there rather than a fragile timing assertion.

### Isolated Fix Verification

Implemented on branch `rendering/tk-pack-scans`, not merged or committed.
The isolated environment uses committed dependency revisions; it does not
consume the lifecycle agent's uncommitted changes.

The helper now builds a per-synchronization identity-linked order snapshot and
updates it after removals and anchored moves. It does not retain a cross-update
cache. An unanchored configure of a non-tail child can require one additional
snapshot because it need not move the child to the end. Full-list queries are
therefore bounded at two per synchronization, rather than one per retained child.
The append regression makes exactly one query:

| Retained children | Queries before / after | Child references returned before / after |
| ---: | ---: | ---: |
| 100 | 101 / 1 | 10,200 / 100 |
| 200 | 201 / 1 | 40,400 / 200 |
| 400 | 401 / 1 | 160,800 / 400 |

The regression was red against the original helper. The fixed path inserts only
the new child, without repacking retained children. A separate real-Tk probe
checked all 24 four-child reorder permutations against both desired order and
the original helper's behavior.

The review follow-up preserves the original configure-every-child fallback when
`pack_slaves` is missing or noncallable; no order cache is used in that case.
Both capability cases have regression coverage. A persistent real-Tk test now
protects the unanchored-configure refresh and final sibling order. An in-memory
mutation check confirmed that disabling the refresh makes that test fail.

Focused verification, from the repository root after installing test dependencies:

```sh
env -u PYTHONPATH QT_QPA_PLATFORM=offscreen uv run --no-sync pytest \
  tests/test_mount_point_runtime.py \
  tests/backends/tkinter/test_tkinter_widget_engine.py \
  tests/test_examples_grid_app_tkinter.py -q
```

Result: **32 passed**. Full-suite command:

```sh
env -u PYTHONPATH QT_QPA_PLATFORM=offscreen uv run --no-sync pytest -q
```

Result: **860 passed, 13 failed, 20 skipped**. All 13 failing tests were rerun
with the original Tk synchronization helper and failed there too: eleven
visitor/export failures and the two visual-ordering regressions. They remain
outside this fix. Passing withdrawn-window tests does not establish that the
historical shown-window slowdown in item 5 is resolved.

## 3. Toolkit Generators Drop Mount Mutation Policy

The API definition already describes attachment operations and runtime policy;
the missing work is carrying that policy through the real generators.

- [Backend model](../src/pyrolyze/backends/model.py): `MountPointSpec` and
  `UiMountPointLearning` include `mutation_policy` and `small_delta_threshold`.
- [Runtime planner](../src/pyrolyze/backends/mounts.py): `choose_mount_applier`
  consumes those settings, but does not consult the older `prefer_sync` flag.
- [Qt/Tk generator](../pyrolyze_tools/generate_semantic_library.py):
  `DiscoveredMountPoint`, learning application, and mount-spec emission do not
  propagate the newer policy and threshold.
- [Dear PyGui emitter](../pyrolyze_tools/dearpygui_emit_library.py) likewise does
  not propagate those settings when constructing/emitting mount specs.
- [Testing backend](../src/pyrolyze/testing/generic_backend/engine.py) does
  propagate policy, including translating legacy sync preference. Test models
  can therefore express behavior absent from real generated descriptors.

This gap does not by itself establish the cause of item 2: a sync-only Tk pack
mount still needs an efficient synchronization implementation.

Completion criterion: explicit learning policy/threshold settings survive into
generated mount descriptors and select the intended planner behavior. Decide
and document legacy `prefer_sync` compatibility rather than silently changing
defaults. Existing rationale is in [MountableSpecModel](MountableSpecModel.md)
and [ContainerStyleGeneratorDesign](mount-style-expansion/ContainerStyleGeneratorDesign.md).

## 4. Native Child Reconciliation Omits Edit Deltas

[MountableEngine._mount_children](../src/pyrolyze/backends/mountable_engine.py)
reuses matching children but supplies only old/new mount states to
`apply_mount_state`, not the ordered edit log. The
[semantic reconciler](../src/pyrolyze/runtime/mount_reconciler.py) supplies that
log. Native replay-only mounts can consequently fall back to detaching and
reattaching the complete list for a small change.

A read-only Qt attachment-layer probe appended one widget to a layout containing
100 widgets:

| Input supplied to the shared attachment helper | Removals | Insertions |
| --- | ---: | ---: |
| Old/new states only, matching the native call shape | 100 | 101 |
| Same desired state with a single ordered append edit | 0 | 1 |

Both ended with 101 widgets. This measures attachment calls, not full-render
timings or Qt-internal complexity. Reattachment is also not the same as
destroying/recreating widget objects or rebuilding their subtrees.

Fix direction: preserve an ordered edit representation through native child
reconciliation, using the existing planner. Keep replacement, prop updates, and
attachment changes distinct. Do not assume this alone fixes mixed-surface
placement in item 1.

Completion criterion: a small native append/reorder uses bounded attachment
operations when the backend supports them, while unsupported cases retain a
correct fallback. Use canonical backend reconciliation coverage for host order
and identity, with narrow helper tests for operation counts.

## 5. Visible Native Tk Slowdown Needs Remeasurement

[The existing Tk performance report](PerfResgressionTkinterAnalysis.md) records
a large gap between the native and semantic paths for a shown 20-by-20 grid.
Earlier full forget/repack churn and incorrect implicit widget parentage were
already fixed; do not list those as still-open bugs.

The historical withdrawn-window timings improved, but the shown native window
still exceeded the report's timeout. That outcome was not reproduced during
this review. Remaining time must be separated into render, reconcile/mount,
and Tk event-pump/layout work before attributing it to one mechanism.

Existing regression:
[test_examples_grid_app_tkinter.py](../tests/test_examples_grid_app_tkinter.py),
`test_native_tkinter_grid_app_large_layout_toggle_stays_within_time_budget`.
Use supported examples/tests for reproduction; exploratory scratch scripts are
not a stable prerequisite.

## 6. Eager Native Qt Catalog Startup Is Deferred

The generated native Qt module eagerly constructs a large widget catalog.
On-demand loading remains useful, but is separate from reconciliation correctness
and attachment strategy. No fresh startup numbers were collected here.

Follow [LazyLoadingOptimizationRequirements](LazyLoadingOptimizationRequirements.md).
Lazy dictionary lookup inside the same eagerly loaded/transformed large module
does not automatically eliminate module startup cost.

Agreed sequencing: retain this as a later checkpoint after reconciliation work,
before further native catalog expansion. Preserve callable signatures and stable
cached widget definitions when introducing lazy realization.
