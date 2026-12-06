# PyRolyze events: implementation plan

**Status** · Slices 1 to 5 and 7 implemented; slice 6 is design only.
Written against
the `grip-pyrolyze-wz` workspace at `pyrolyze 0.1.0rc4`, `pyrolyze-qt6 0.1.0rc3`, `pyrolyze-tk
0.1.0rc3`. It follows the [events proposal](NativeEventsProposal.md) and corrects it where the
current source differs from the rc1 wheel the proposal was written from.

Paths are relative to each member repository's root. Line numbers are as
surveyed at those versions and are a guide, not a contract.

## What the current source already does

The proposal was written from `pyrolyze-qt6 0.1.0rc1`. Since then:

| Proposal item | State at rc4 / rc3 |
| --- | --- |
| More than four Qt events | **Done by hand.** `pyrolyze_qt6/learnings.py` has 114 `UiEventLearning` entries on 39 classes. |
| Do not report the engine's own writes | **Done for Qt.** `_PySide6MountableEngine` counts engine writes per widget and the connected slot drops events during them (`engine.py`, `_engine_write`, `dispatch_unless_engine_write`). AppKit has its own. Core, Tk and DearPyGui do not. |
| Off-thread store notifications | **Done in core.** `post_if_off_render_thread` routes them through the poster given to `set_flush_poster`. |
| Thread-safe Qt poster | **Not in the library.** `pyrolyze_qt6/native_host.py` sets no poster. Examples use `QTimer.singleShot`, which is not safe from another thread. |
| Controlled props stay in sync | **Partly.** Core compares value props against the live getter on update, but not Qt properties such as `checked`, and only when an update happens. |
| Connect a signal only when handled | **Not done.** `_apply_mount_events` connects every event in the spec on every mount. |
| Native widget access (`on_mount`) | **Not done.** No hook exposes the widget. Effects run before the reconcile that creates it. |
| Pointer, key and focus events | **Not done.** Listed as separate work in [PySide6StudioClassSupportPlan.md](PySide6StudioClassSupportPlan.md). |

What is still wrong with the 114 hand-written events:

- **Coverage is whatever someone typed.** Nothing enumerates Qt signals. Item
  views (`QTableView`, `QListView`, `QTreeView`) have none.
- **No inheritance.** `_overlay_learnings` replaces events per class, so each
  subclass repeats its parent's entries.
- **Handler types are loose.** One argument is typed `[Any]`, more than one is
  `...`.
- **Payloads are inconsistent.** `clicked` passes nothing on buttons and one
  argument on `QGroupBox` and `QCalendarWidget`.
- **Signals on owned objects are unreachable**, such as a view's selection
  model.

## Rules the plan has to respect

From [AGENTS.md](../AGENTS.md) and [ApiDesignRules.md](ApiDesignRules.md):

- **Explicit registration over reflective discovery.** So the checked-in
  learnings stay the registration. Signal discovery becomes a tool that
  proposes and audits entries. It does not replace the list at build time.
- **No new enums without owner approval**, and no magic strings in their place.
  The plan adds no enum. New concepts are dataclasses.
- **Strict TDD.** Each slice below starts with the failing test.
- **No semantic change to make a test pass without consultation.** Slices 2 and
  3 change runtime semantics; their sign-off is recorded under Decisions.
- **Core stays toolkit-neutral.** Qt-specific code goes in `pyrolyze-qt6`.
- **A backend that needs a new core hook raises its floor** to the core release
  that has it, as AppKit did for rc4.

## Decisions

All four were accepted as recommended by the project owner on 2026-12-06,
with `on_mount` fired from `_mount_node` (slice 5). The core work runs as one
lane.

1. **Lazy connection (slice 2).** Is it acceptable that a signal is connected
   the first time its prop is a callable, and never before? Recommended: yes.
2. **Controlled props (slice 3).** Should a widget be pulled back to its
   declared value after a handler that did not change state? Recommended: yes,
   for the Qt USER property of each class only.
3. **Payload policy for existing events (slice 1).** Leave the 114 as they are,
   or normalise by signal arity? Normalising breaks zero-argument `on_clicked`
   handlers on `QGroupBox` and `QCalendarWidget` callers and the pinned tests in
   `tests/test_rr_l26_qt_catalog.py`. Recommended: leave them, apply the arity
   rule to new entries only.
4. **`on_mount` naming and shape (slice 5).** Two reserved prop names on every
   widget, or a hook (`use_native`)? Recommended: props, because the widget is
   created by the engine after effects have run.

## Slice 0 · Upgrade the Workbench first

Not PyRolyze work, but it removes guesswork. `gyldan-admin` pins
`pyrolyze-qt6 0.1.0rc1`.

- Raise its pins to `pyrolyze 0.1.0rc4` and `pyrolyze-qt6 0.1.0rc3`.
- Replace native wiring that the 114 events now cover (`on_returnPressed` in
  the console, tab and splitter signals).
- Re-test whether splitters and tab widgets take declared children at rc3, and
  whether the `UiCtx` re-posting wrapper is still needed once a thread-safe
  poster is set.

Whatever remains native after this is the real requirement list for the slices
below.

## Slice 1 · Signal coverage, inheritance and typing

Repos: `pyrolyze` (generator, model), `pyrolyze-qt6` (learnings, generated
catalog, tests). Release: core rc5, then qt6 rc4.

**1a. Signal audit tool (new, `pyrolyze/pyrolyze_tools/audit_qt_signals.py`).**

- For each accepted kind, read signals from `cls.staticMetaObject` with
  `methodCount()` / `method(i)` / `methodType() == Signal`. The generator
  already uses `staticMetaObject` for properties in `_extract_qt_properties`
  (`generate_semantic_library.py`), so this follows an existing pattern.
- Report, per class: signals with a learning, signals without one, learnings
  naming a signal the class does not have. Skip `destroyed` and
  `objectNameChanged`.
- With `--emit`, print `UiEventLearning` source for the missing ones using the
  arity rule: no arguments `NONE`, one `FIRST_ARG`, more `ALL_ARGS`; for
  overloads, the one with the most arguments.
- The output is reviewed and pasted into `learnings.py`. The tool never writes
  the catalog.

**1b. Inherit event learnings through the MRO.**

- In `_overlay_learnings` (`generate_semantic_library.py`), merge
  `event_learnings` from each base class's learning, nearest class winning,
  instead of taking only the class's own.
- Then delete repeated entries from `learnings.py` in a separate commit, and
  confirm the generated catalog's event set is unchanged before adding any.

**1c. Typed handlers.**

- Add `arg_types: tuple[str, ...] = ()` to `UiEventLearning` and `UiEventSpec`
  (`pyrolyze/src/pyrolyze/backends/model.py`). Empty keeps today's output.
- `_signature_annotation_for_event` emits
  `PyrolyzeHandler[[QModelIndex], None]` when `arg_types` is set. It feeds both
  the family files and `facade.pyi`, so one change covers both.
- The audit tool fills `arg_types` from the signal signature, mapped to PySide6
  type names.

**1d. Signals on owned objects.**

- Add `source_path: tuple[str, ...] = ()` to both dataclasses. Each name is a
  no-argument accessor.
- In `PySide6WidgetEngine._connect_event_signal`, walk `source_path` from the
  widget before `getattr(target, signal_name)`.
- First entries: `on_currentRowChanged` and `on_selectionChanged` on the item
  views via `("selectionModel",)`. A view's selection model is replaced when
  its model is set, so the entry must reconnect when that happens; cover it in
  the test and decide then whether it needs `modelReset` handling.

**1e. Add the missing learnings.** Run the audit, add entries for the item
views and the other gaps it reports, regenerate.

Regeneration, from the `pyrolyze` repo root with `pyrolyze_qt6` importable:

```
python -m pyrolyze_tools.generate_grouped_qt_library --maximum-kinds 4 --staging-dir <scratch>/qt --promote-to ../pyrolyze-qt6/src/pyrolyze_qt6/_generated --regenerate
```

`--regenerate` is required. Without it the accepted spec text is kept and new
events are dropped silently. Every family file changes on any regeneration
because of the `GENERATION` hash; file names and grouping do not.

**Tests first.**

- `pyrolyze/tests/test_generate_semantic_library_tool.py`: MRO merge; typed
  annotation from `arg_types`; `source_path` rendered into the spec.
- New `pyrolyze-qt6/tests/test_qt_signal_audit.py`: every event in
  `Qt.WIDGET_SPECS` names a signal that exists on the class (after walking
  `source_path`). This runs on the PySide6 floor leg of `check_release.py`, so
  a signal newer than 6.8 fails there and not at a user's mount.
- `pyrolyze-qt6/tests/test_rr_l26_qt_catalog.py`: add `on_doubleClicked` on a
  `QTableView` and a selection-model event, with exact payloads.
- Existing pinned payloads in that file must still pass unchanged.

**Risk.** Larger signatures and spec dicts raise first-use compile cost per
group, since family files go through the import hook. Measure startup with
[QtStartupProfile.md](QtStartupProfile.md)'s method before and after.

## Slice 2 · Connect only what is handled

Repo: `pyrolyze`. Decision 1 accepted.

- In `MountableEngine._apply_mount_events`
  (`src/pyrolyze/backends/mountable_engine.py`), store the callback as now, but
  call `_ensure_event_connected` only when the callback is callable.
- A later update that supplies a handler connects then. A handler removed later
  stays connected; the dispatcher already returns when the callback is `None`.
  No disconnect is added.
- `_AppKitEngine` overrides `_create_mountable` and calls `_apply_mount_events`
  itself, so it picks this up. Its connection bookkeeping is keyed by what was
  connected, so it should be unaffected, but its tests only run on macOS.

**Tests first**, in `pyrolyze/tests/test_mountable_engine_generic.py`, using the
existing fake-widget pattern with a `connect_event_signal` that records calls:

- mount with no handler connects nothing;
- update adding a handler connects once;
- swapping the handler does not reconnect (already asserted by
  `test_mountable_engine_public_event_binding_accessors`);
- removing the handler stops delivery.

The Tk tests that read `host.engine._engine._event_callbacks[...]` keep working
because the callback map is still filled.

## Slice 3 · Controlled props

Repos: `pyrolyze` (hook), `pyrolyze-qt6` (policy). Decision 2 accepted.

**3a. Qt value props.** Core already skips the "unchanged" shortcut when
`_live_value_differs` says the widget disagrees, but only for props that
`is_value_prop` accepts, and the default excludes `QT_PROPERTY` getters.

- Pass `is_value_prop` from `PySide6WidgetEngine`. A prop qualifies when it is
  the class's Qt USER property: `cls.staticMetaObject.userProperty().name()`.
  That is `checked` for buttons, `text` for `QLineEdit`, `value` for spin
  boxes, `currentText` or `currentIndex` for `QComboBox`. Cache per class.
- This costs one property read per update for one prop per widget, not one per
  prop.
- **Skip equal writes (confirmed by the owner, 2026-12-07).** The Qt engine
  does not write a USER property the widget already holds (Qt-property getter,
  same type, equal value), on any update. Without it, typing in a declared
  `QLineEdit` would lose the cursor on every flush. `QTextEdit.html` and
  `QTextBrowser.html` stay uncontrolled, because Qt normalises the HTML it
  returns.

**3b. Reassert when no update follows.** 3a only acts when an update runs. A
handler that changes no state leaves the widget on the user's value.

- Add an optional constructor argument to `MountableEngine`,
  `after_event_dispatch: Callable[[object], None] | None`, called with the
  mountable after a handler returns.
- Add a public `reassert_value_props(mountable)`: for each value prop in the
  node's effective props whose live value differs, apply it through
  `_apply_props`. Keep a map from `id(mountable)` to node beside the existing
  event maps, cleared in `_forget_event_id`.
- The Qt host queues `reassert_value_props` for the next event-loop turn. It
  must not run inside the handler: writing `text` back mid-edit would move the
  cursor. A flush posted by the handler is queued first, updates the effective
  props, and the reassert then finds nothing to do.
- The write happens inside the Qt engine's `_engine_write`, so it emits no
  event.

**Tests first.**

- `pyrolyze/tests/test_rr_l11_mount_engine.py`: with the `_ValueBox` fake,
  `reassert_value_props` writes back a diverged value and leaves an equal one.
- `pyrolyze-qt6/tests/test_rr_l26_qt_catalog.py`: a checkable `QPushButton`
  with `checked=False` and a handler that changes nothing is unchecked again
  after the event loop turns; a `QLineEdit` whose handler accepts the edit
  keeps its text and cursor position.

## Slice 4 · A thread-safe poster and a root helper in `pyrolyze-qt6`

Repo: `pyrolyze-qt6`. No core change.

- Add `QtUiPoster` to `src/pyrolyze_qt6/native_host.py`: a `QObject` living on
  the application thread with a signal connected by `QueuedConnection`, and a
  `post(callback)` method. `grip-py-demo/src/grip_pyrolyze_demo/main.py`
  (`_UiFlushDispatcher`) is the working pattern to lift.
- `QtUiPoster.post` is public API for application code, not only the flush
  poster `mount_root` installs. Code outside the render context also has to
  reach the GUI thread: a store watcher that feeds a native item model, or a
  worker that writes a widget directly. Core's `post_if_off_render_thread`
  never sees those. Without a public entry point each application keeps its
  own copy of this object, as `gyldan-admin` does today (`_UiDispatcher`,
  `ui_post`).
  - Expose one poster per application, reachable without a mounted root
    (`QtUiPoster.instance()`, created on first use; it raises if no
    `QApplication` exists).
  - Add `on_ui_thread() -> bool` beside it, so a caller can run directly
    when already on the GUI thread.
  - Document that `post` is safe from any thread, runs callbacks in posting
    order, and logs and drops a callback that raises, so one failing callback
    does not stop the event loop.
  - `mount_root` uses the same instance as its flush poster. Closing a root
    stops only that root's flushes, not other callers' posts.
- Add `mount_root(component, *args)` returning an object that owns the host,
  the `RenderContext`, the poster and the reconcile-after-flush step, with
  `widget` and `close()`. Today every example and test repeats that wiring, and
  `gyldan-admin` rebuilt it as its own `Root` class.
- Switch the examples and `tests/test_pyside6_native_host.py` to it.

**Tests first**, in `tests/test_pyside6_native_host.py`: a store that notifies
from a worker thread re-renders on the GUI thread; `close()` stops delivery.
Also: a plain watcher outside any root calls `QtUiPoster.instance().post` from
a worker thread, and the callback runs on the GUI thread in posting order; a
callback that raises does not stop later ones; `on_ui_thread()` is true on the
GUI thread and false on a worker; closing one root does not stop posts from
other callers.

## Slice 5 · `on_mount` and `on_unmount`

Repos: `pyrolyze` (engine, generator), then each backend regenerates. Decision
4 accepted.

- **Author surface.** Two keyword-only props on every generated widget:
  `on_mount: PyrolyzeHandler[[QTableView], None]` and `on_unmount` likewise,
  added in `_public_parameters_for_widget`.
- **Engine.** Call `on_mount(mountable)` in `MountableEngine._mount_node`,
  after `_create_mountable` returns and after `_mount_children`, so the
  widget's props, methods, events and declared children all exist. Do not put
  the call inside `_create_mountable`: backends override that method.
  `_AppKitEngine._create_mountable` (`pyrolyze-appkit`,
  `src/pyrolyze_appkit/native_host.py`) builds the widget itself and never
  calls the base method, so a call placed there would never reach AppKit.
  `DpgMountableEngine` overrides `_mount_node` but delegates to the base
  method, so it is covered. Before disposal in
  `_dispose_node_subtree` and `_replace_node_mountable`, call
  `on_unmount(mountable)`. A remount calls unmount on the old widget and mount
  on the new one. The names are admitted in `update` the way event names are,
  and are never diffed as props.
- **Spec.** Represent them as a `UiLifecycleSpec` dataclass on `UiWidgetSpec`,
  not as events with a special signal name, to stay inside the no-magic-string
  rule.
- A handler change after mount does not re-run `on_mount`. Only the latest
  `on_unmount` is called.
- **Order and errors (confirmed by the owner, 2026-12-07).** On a remount or kind
  change, `on_unmount` runs on the old widget and its subtree (parent first)
  before the replacement is built, and the replacement's `on_mount` runs after
  it has taken the old widget's place. Removed children are unmounted before a
  new sibling mounts. A raising `on_mount` or `on_unmount` does not abort the
  tree change: the outermost `mount` or `update` raises the collected errors
  (one as itself, several as an `ExceptionGroup`) after the tree is committed. Host
  close in Qt, Tk and AppKit follows the same rule.
- **A dropped `on_unmount` (confirmed).** When a live widget stops declaring
  `on_unmount`, the prop keeps its effective value like any omitted prop, so
  the widget still gets the last handler it had.
- **Retired handlers.** The render that removes a widget commits, and retires
  its slot-wrapped handlers, before the host reconciles and the engine
  disposes the widget. Calling a retired handler still raises, so events stop
  at commit; the engine calls `on_unmount` through
  `EventHandlerDispatch.final_callback`, the callback the handler held when it
  retired.
- **Root teardown.** `MountableEngine.unmount(node)` runs the subtree's
  `on_unmount` (parent first) and disposes it, raising collected handler
  errors afterwards like `update`. Hosts use it to close a root.

**Tests first**, in `pyrolyze/tests/test_mountable_engine_generic.py`: order
relative to props, events and children; remount; child disposal; a handler
that raises does not leave the node half-mounted; an engine subclass that
overrides `_create_mountable` without calling the base method still gets
`on_mount`.

This removes `findChild` by object name and the bind-once guard in
`gyldan-admin`'s table and console.

## Slice 6 · Pointer, key, focus and drag events (design first)

Not planned in detail. It needs a design note in this directory settling:

- the portable vocabulary and the payload dataclasses in core;
- how a spec marks an event as delivered by something other than a signal,
  without an enum (a delivery object per event is the likely shape);
- the Qt delivery: one `QObject` event filter owned by the engine, installed
  per widget on first use;
- Tk (`bind` sequences already work through `signal_name="bind:<seq>"`) and
  DearPyGui mappings;
- drag payloads and drop acceptance.

Slices 1 to 5 do not depend on it. Tab dragging in `gyldan-admin` stays native
until it lands.

## Slice 7 · Other backends

Repos: `pyrolyze-tk`, `pyrolyze-dearpygui`, `pyrolyze-appkit`. Starts once the
core rc5 changes are merged. The three repos are independent of each other
and of `pyrolyze-qt6`, so each can run in parallel with the Qt work of
slices 1e and 3.

Slices 1 and 4 are Qt-only and slice 6 is design-only, so none of them changes
these repos. Slices 2, 3 and 5 reach them through the core engine:

| Repo | Engine relationship | Slice 2 (lazy connect) | Slice 3b (reassert) | Slice 5 (lifecycle) |
| --- | --- | --- | --- | --- |
| `pyrolyze-tk` | wraps a `MountableEngine` (`engine.py`), no overrides | inherited | not wired; Tk does not opt in | inherited from `_mount_node` |
| `pyrolyze-dearpygui` | `DpgMountableEngine` subclass, no override of the touched methods | inherited | not wired | inherited from `_mount_node` |
| `pyrolyze-appkit` | overrides `_create_mountable`, `_event_dispatcher`, `_apply_prop`, `update` | inherited: its `_create_mountable` calls `_apply_mount_events` | not wired; its `update` already re-applies `checked` and `value` | inherited from `_mount_node`, because the call is outside `_create_mountable` |

Work per repo:

- **All three.** Raise the floor to `pyrolyze>=0.1.0rc5,<0.2`, because the
  regenerated catalog uses `UiLifecycleSpec`. Regenerate the catalog so every
  widget has `on_mount` and `on_unmount`, then run the full suite.
- **`pyrolyze-tk`.** Regenerate `src/pyrolyze_tk/_generated/`. The tests that
  read `host.engine._engine._event_callbacks[...]` must pass unchanged under
  slice 2.
- **`pyrolyze-dearpygui`.** The catalog is the single checked-in
  `generated_library.py`, produced by `generate_dearpygui_library --emit`.
  Confirm that generator emits the lifecycle props. If it does not use
  `_public_parameters_for_widget`, add them there: a test first, then a small
  generator change.
- **`pyrolyze-appkit`.** Regenerate `_generated/` (and
  `_curated_generation.py` if it lists public parameters). Add one test that an
  AppKit widget receives `on_mount` after its props and events are applied, and
  `on_unmount` before disposal. Slices 2, 3 and 5 need a macOS run of the full
  suite before AppKit's first release.
- **macOS gate waived for core rc5 (owner, 2026-12-07).** `pyrolyze-appkit`
  has never been published, so no installed AppKit can meet core rc5 untested.
  The rc3 releases of `pyrolyze-qt6` and `pyrolyze-tk` pass the core suite
  against the rc5 wheel. The macOS run gates the AppKit release instead.

Not in scope: Tk and DearPyGui still do not suppress events caused by the
engine's own writes (see the table at the top). That stays a known gap.

**Tests first.** The lifecycle test in each repo uses its existing host
harness: mount a widget with `on_mount` and `on_unmount` recorders, update it,
remove it, and assert one call each, in order.

## Release order

1. `pyrolyze 0.1.0rc5`: model fields (1c, 1d), generator changes (1a, 1b), lazy
   connect (2), the dispatch hook and `reassert_value_props` (3b), lifecycle
   props (5).
2. `pyrolyze-qt6 0.1.0rc4`, floor `pyrolyze>=0.1.0rc5`: learnings and
   regenerated catalog (1e), `source_path` walk (1d), `is_value_prop` and
   reassert scheduling (3), poster and root helper (4).
3. `pyrolyze-tk`, `pyrolyze-dearpygui`, `pyrolyze-appkit` (slice 7), each with
   floor `pyrolyze>=0.1.0rc5` and its own release. AppKit overrides several
   private engine methods (`_create_mountable`, `_event_dispatcher`,
   `_apply_prop`, `update`), so slices 2, 3 and 5 need a macOS run before the
   AppKit release (the gate on core rc5 is waived; see slice 7).

Slices 1 to 5 can start now. Slice 7 waits on the merged core changes.

## Verification

- Per slice: the focused tests named above, then each repo's full suite
  (`uv run --with pytest --with pytest-cov pytest -q` in `pyrolyze`).
- `scripts/check_release.py` in `pyrolyze-qt6`, including the PySide6 6.8 floor
  leg, after regeneration.
- `pyrolyze_build_backend.py` admits the regenerated catalog (inventory hashes
  match, no pending promotion).
- End to end: upgrade `gyldan-admin` to the new releases and delete, in turn,
  the console and table native hooks, the `Root` class, the `UiCtx` wrapper,
  and `_UiDispatcher` with `ui_post` (replaced by `QtUiPoster.post`).
  Its 25 tests must pass after each deletion.
