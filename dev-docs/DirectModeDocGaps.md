# Direct Mode Documentation Gaps

**Status:** Findings only. No documentation or code was changed.

**Reviewed:** `README.md`, `docs/user/`, `docs/reference/Public_API_Surface.md`,
and the runtime-related documents in `docs/design/` and `docs/contributor/`.
The generated widget references were skipped.

**Compared against:** the uncommitted single-lowering Direct Mode in
`src/pyrolyze/runtime/direct.py` and `src/pyrolyze/runtime/mode.py`, the
`mount_root` functions in `pyrolyze-qt6`, `pyrolyze-tk` and
`pyrolyze-dearpygui`, and [DirectModeDesign.md](DirectModeDesign.md)
Revision 6. Items marked **confirmed** were checked with a scratch script using
the fake engine from `tests/test_direct_mode.py`. Other items come from reading
the code.

## Summary

The PyRolyze docs do not mention Direct Mode anywhere. Every runtime
description is written for `RenderContext` and Transactional Mode. Several of
those statements are wrong under Direct Mode, and two of the differences look
like runtime defects rather than intended behavior.

| Priority | Area | Gap |
| --- | --- | --- |
| High | Selecting the mode | No user doc explains `configure_runtime`, `PYROLYZE_RUNTIME_MODE`, or which entry points honor them |
| High | README quick starts | Both examples build a `RenderContext` by hand, so they run Transactional Mode even with `PYROLYZE_RUNTIME_MODE=direct` |
| High | Failure behavior | The hooks guide's failure rules differ under Direct Mode. One case looks like a defect |
| Medium | Effect timing | Effects see updated widgets in Direct Mode and the previous widgets in Transactional Mode |
| Medium | Threading | Direct Mode marshals `use_state` setters. The docs say setters are not marshalled |
| Medium | Unmount and remount | The docs say a later `mount()` revives a root. In Direct Mode it does not |
| Medium | API reference | `DirectRenderContext` and the mode API are exported but not listed |
| Medium | Testing | No guidance on testing under Direct Mode |
| Medium | Backend authors | No guidance on what a backend needs to support Direct Mode |
| Low | Design and contributor docs | Scheduler, context graph, tracing, generation and test harness docs describe Transactional Mode only |

## Missing Material

### Selecting and using Direct Mode

No user doc covers:

- **Selection.** `pyrolyze.configure_runtime(DirectRuntimeMode())` or
  `PYROLYZE_RUNTIME_MODE=direct`. Unset, empty or `transactional` selects
  Transactional Mode. Any other value raises `ValueError`.
- **When the mode locks.** With the single lowering, the compiler no longer
  reads the mode. It locks on the first `active_runtime_mode()` or
  `is_direct_mode()` call, which in practice is the first backend `mount_root`.
  `configure_runtime` must run before that. A second call with a different
  mode raises `RuntimeError`.
- **Which entry points honor it.** Only `mount_root` in `pyrolyze-qt6`,
  `pyrolyze-tk` and `pyrolyze-dearpygui`, plus two example scripts in those
  repositories, check the mode. Code that constructs `RenderContext` directly
  always runs Transactional Mode, whatever the setting.
- **Backend scope.** All three backends route to `DirectRenderContext`. The
  AppKit backend does not.
- **The `DirectRenderContext` contract.** `mount(component, *args, **kwargs)`
  takes the component, not a callback. The component must produce exactly one
  root native widget. There is no `committed_ui()`, because widgets are patched
  directly. The other methods are `root_mounted`, `set_flush_poster`,
  `run_pending_invalidations`, `unmount` and `close_app_contexts`.
- **What stays the same.** Authored source, compiler diagnostics, hook
  identity, slotted helper caching and the bytecode cache are shared by both
  modes. Saying so explicitly would answer the first question most readers
  will ask.

**Suggestion:** add `docs/user/Runtime_Modes.md` covering the above and link it
from `README.md`, `Authoring_Overview.md` and `Hooks_And_State.md`.

## Docs That Are Wrong Or Incomplete Under Direct Mode

### README quick starts

`README.md` "Example: Qt 6" and "Example: Tkinter" wire `create_host`,
`RenderContext`, `set_flush_poster` and `reconcile_window_content` by hand.
They ignore the runtime mode and show only the Transactional host pattern.
`docs/user/GRIP_Quickstart.md` already uses `mount_root`.

**Suggestion:** switch both examples to `mount_root`, which also makes them
shorter. Alternatively, keep them and say they always run Transactional Mode.

### `docs/user/Hooks_And_State.md`

- **`use_effect` timing.** "Runs `effect` after the render commits" does not
  say when relative to native widgets. Transactional Mode runs effects during
  the flush, before the host reconciles widgets. Direct Mode runs them after
  all dirty components have rendered and patched their widgets. The Direct Mode
  design calls this an intended difference. Users need to know it.
- **"When an effect or subscription fails".** It says the UI keeps what the
  render committed, later updates keep working and the context stays usable.
  - **Confirmed:** in Direct Mode, a single effect that raises during an update
    retires the root. The next update is ignored and the UI stays as it was.
    The flush raises a lone error directly, and the handler retires the root
    for any error that is not a body error or an `ExceptionGroup`. With two or
    more failures the errors are grouped and the root survives. This
    contradicts the guide and the design, which both say effect failures leave
    the root usable. It looks like a runtime defect.
  - Body failures: in Direct Mode, a component body that raises during an update
    keeps the old UI and keeps its pending dirty state, so it catches up when
    next invalidated. Other dirty components in the flush still render. This
    matches Transactional Mode in effect but is not documented.
  - Native failures: Direct Mode retires the root after a failure while native
    widgets are being changed. Transactional Mode's equivalent is the
    `RuntimeError("render completion is not ready for reuse")` described in
    the guide. Direct Mode raises the original error and then ignores later
    updates.
- **"Threading".** It says `use_state` setters are not marshalled. In Direct
  Mode, a setter called off the render thread re-posts itself through the flush
  poster when one is set. Store notifications are marshalled in both modes.
- **Unmount.** It says a later `mount()` makes the root live again.
  - **Confirmed:** in Direct Mode, `mount()` after `unmount()` returns
    normally, but the context stays closed, so updates are ignored. Either
    `mount()` should reopen the context or raise, or the docs should say a new
    `DirectRenderContext` is needed. As it stands, the silent no-op looks like
    a defect.

### `docs/reference/Public_API_Surface.md`

- The `pyrolyze.runtime` section lists `RenderContext` as the render root and
  omits `DirectRenderContext`, `DirectRuntimeMode`,
  `TransactionalRuntimeMode`, `configure_runtime`, `active_runtime_mode` and
  `is_direct_mode`. All are exported.
- The top-level `pyrolyze` package also exports `configure_runtime`,
  `DirectRuntimeMode`, `TransactionalRuntimeMode` and `active_runtime_mode`.
- `PYROLYZE_RUNTIME_MODE` is not listed with the other environment variables.

### `docs/user/Testing_Pyrolyze_Code.md`

Nothing says that the mode is fixed per process, so Direct Mode tests need
their own process or an explicit selection before any mount. The pattern in
`tests/test_direct_mode.py` (one subprocess per scenario with
`PYROLYZE_RUNTIME_MODE=direct`, plus a fake engine) is not described. It also
doesn't say which test layers apply to Direct Mode: compiler goldens are shared,
while runtime context-graph tests are Transactional only.

### `docs/user/Building_A_UI_Library.md`

It describes the host as reconciling "a `RenderContext`'s committed UI".
Backend authors are not told what Direct Mode needs:

- a `mount_root` branch that builds a `DirectRenderContext` on the backend's
  `MountableEngine`
- an `on_root_replaced` callback for top-level remounts
- clearing the host's root node before host close, because
  `DirectRenderContext.unmount()` owns native teardown
- engine overrides such as Tk's `direct_create_node` where construction needs
  host context

## Design And Contributor Docs

These describe internals, so they can wait, but they currently read as if
Transactional Mode were the only runtime.

- **`docs/design/Architecture.md`** and
  **`docs/design/Runtime_Context_Graph.md`:** only the `RenderContext`, commit
  and committed-UI path. A short section or a link to the Direct Mode design
  would orient readers.
- **`docs/design/Event_Management_And_Scheduler.md`:** describes
  `_InvalidationScheduler` and the flush-then-reconcile cycle. Direct Mode
  sorts dirty components by depth, patches during the flush, and posts one more
  flush for requests that arrive mid-flush.
- **`docs/design/App_Context_Framework.md`:** generation tracking
  (`current_generation_id()`) exists on Transactional slot contexts. The Direct
  slot context has no `current_generation_id`, so code calling it would fail
  under Direct Mode. Found by reading the code, not run.
- **`docs/design/Reconciler_And_UI_Node_Model.md`** and
  **`docs/user/Native_UI_And_UIElement.md`:** the semantic v1 kinds reconciled
  by `mount_reconciler.py` are not handled by `DirectRenderContext`, which
  works only through a `MountableEngine`. Unverified whether any current
  Direct Mode host can reach them.
- **`docs/contributor/Tracing_And_Debugging.md`:** `direct.py` emits no trace
  records, so `PYROLYZE_TRACE` channels such as `flush` and `reconcile` show
  nothing in Direct Mode.
- **`docs/contributor/Generic_Backend_Testing.md`:** `PyroRenderHarness` wraps
  `RenderContext` only. There is no Direct Mode harness.
- **`docs/design/Loader_And_Import_Hook.md`:** still correct. Both modes share
  one cache key, so no change is needed.

## Design Document Drift

[DirectModeDesign.md](DirectModeDesign.md) Revision 6 is being edited. Two
statements no longer match the code:

- Section 2.1 says the mode locks at the first `#@pyrolyze` transformation.
  The compiler no longer reads the mode, so it locks at the first mode query,
  normally the first `mount_root`.
- The backend scope says Qt first, with Tk and DearPyGui deferred. All three
  backends already route to `DirectRenderContext`.

## Runtime Defects Found

These were found while checking the docs. They are outside this review's scope
and are listed so they are not lost.

1. **One failing effect retires the root.** Confirmed. Expected: the root stays
   usable, as with two or more failures. Suggested test: a single effect raising
   during an update, followed by an update that must render.
2. **`mount()` after `unmount()` is a silent no-op.** Confirmed. Expected:
   reopen the context or raise a clear error.
3. **No `current_generation_id` on the Direct slot context.** From reading the
   code. Expected: implement it or document it as unsupported.
