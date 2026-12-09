# Reactive UI Models

**Status:** Background reference. It places PyRolyze's two runtime modes among
other reactive UI frameworks. It proposes nothing.

Every reactive UI framework answers two questions:

1. **Identity:** when the UI is rebuilt, which earlier piece of state does each
   component, hook and native widget belong to?
2. **Updates:** when state changes, how does the framework find the parts of
   the UI that must change?

The frameworks below differ mainly in when they answer each question: at run
time by comparing trees, or ahead of time in a compiler.

## Identity

| Model | How identity is decided | Weak spot | Examples |
| --- | --- | --- | --- |
| **Position among siblings** | Element type plus its index among its siblings. In hook-based frameworks, hooks are matched by call order within a component (Flutter instead attaches `State` objects directly to `Element` nodes). | Inserting or moving children shifts state onto the wrong child unless the author adds keys. In hook-based frameworks, a hook inside an `if` breaks the call order. | React, Preact, Inferno, Flutter, Edifice, ReactPy, Dioxus |
| **Position in the source** | Encoded by the compiler (via call-site IDs or static return types), plus a key inside loops. | Loops still need keys when items can move. | Jetpack Compose ("positional memoization"), SwiftUI ("structural identity"), PyRolyze |
| **Created once** | Components run once. Identity matters only at dynamic boundaries (conditionals and lists), where lists are matched by key or by item. | Lists need a key or item reference to keep row state. | SolidJS, Leptos, Svelte 5, Vue (`setup()` runs once; template VNodes reconcile by sibling position) |

## Updates

| Model | How changes are found | Granularity | Examples |
| --- | --- | --- | --- |
| **Re-run and compare** | Re-run the component, build a new tree, compare it with the previous tree, apply differences. | Whole component, then per widget | React, Preact, Flutter, Edifice |
| **Re-run what was read** | Track which state each piece of UI read. Re-run only those pieces and reconcile their results (via input checks, view checks, or hinted tree diffs), skipping unchanged subtrees. | Restart scope, component, or view body | Jetpack Compose, SwiftUI with Observation, Vue (with compiler-hinted VDOM diffing), Angular signals |
| **Compiled dirty flags** | The compiler marks which variables each part of the output depends on. Changing a variable sets a dirty bit, and only dependent parts update. | Statement or binding | Svelte 3 and 4, PyRolyze (Transactional Mode and proposed Direct Mode) |
| **Signals** | Each value is a signal. Reading it subscribes the code that read it, and a change re-runs only that code. There is no tree comparison. | Single binding | SolidJS, Leptos, Svelte 5, Vue Vapor mode |

## Edifice

Edifice follows React closely.

- **Identity:** children are matched by element class and position, or by an
  explicit key. Hook state is a per-element list matched by call order.
- **Updates:** a state change re-runs the component and its changed subtree,
  compares old and new props, and builds a list of Qt commands. The commands
  are applied after the whole subtree has rendered. Effects run after that.

## PyRolyze Transactional Mode

This is PyRolyze's default runtime.

- **Identity:** a compile-time slot ID for each call site, plus the key path
  inside `keyed(...)` loops. A hook inside an `if` keeps its own state, and a
  hook inside a keyed loop follows its row when rows are reordered.
- **Updates:** the compiler tracks which variables each statement depends on
  (`SlotExpr` and the `DM` dirty-state context). When a component re-runs, only
  statements whose inputs changed are evaluated again. Slotted helpers are
  cached by input, and a child call is skipped when its inputs are clean, even
  if an argument is a new lambda.
- **Commit:** changes go through a YIDL transaction and are then reconciled
  into native widgets. A render failure before reconciliation rolls back.

In terms of the tables, Transactional Mode has **Compose-style identity** and
**compiled dirty-flag updates** similar to Svelte 3, with a transactional
commit that none of the others have. The measured cost is in the commit and
native reconciliation (see [QtUpdateLatency.md](QtUpdateLatency.md)).

## PyRolyze Direct Mode

This is a proposal: see [DirectModeDesign.md](DirectModeDesign.md). It now
runs on the same compiled output as Transactional Mode. The runtime supplies a
different implementation of the compiled `__pyr_ctx` protocol
(`pyrolyze/runtime/direct.py`), so both modes share one lowering, one set of
compiler checks and one bytecode cache.

- **Identity:** unchanged. Hooks are keyed by the compiled slot ID, the key
  path inside `keyed(...)` loops and the order within the call.
- **Updates:** the same compiled statement-level dirty tracking as
  Transactional Mode. A state setter, a store or GRIP notification, or a
  changed context value marks the slot dirty and schedules its component. When
  the component re-runs, only statements whose inputs changed are evaluated
  again. Slotted helpers are cached by input, and a child call is skipped when
  its inputs are clean, even if an argument is a new lambda.
- **Commit:** native widgets are patched directly through the backend engine.
  There is no YIDL transaction and no whole-tree native reconcile.

So Direct Mode keeps **both halves of Transactional Mode's model**:
source-position identity and compiled dirty flags. What it removes is the
commit layer. The expected speed comes from dropping the transaction and the
whole-tree native reconcile, not from a different update model.

## Regeneration

Regeneration is the cycle that runs after state changes: how the change is
recorded, when the work runs, what runs again, in what order, and when the
native UI and effects see the result.

| Framework | Change recorded as | When the work runs | What runs again, in what order | Native changes and effects |
| --- | --- | --- | --- | --- |
| React | State update queued on the component | Batched, then rendered by the scheduler. Concurrent rendering can pause and discard a render. | Updated components and their children, parent first. `memo` skips children with equal props. | DOM changes apply in one commit. `useLayoutEffect` runs before paint, and `useEffect` runs after the browser paints. |
| Edifice | State updater queued on the element | On the next render request | Each requested component and its changed subtree. Each one is rendered separately. | Qt commands apply after that subtree renders. Effects run after all commands. |
| Flutter | `setState` marks the element dirty | Next frame | Dirty elements, sorted by depth so parents build first | Layout and paint follow the build in the same frame |
| Jetpack Compose | Snapshot state write invalidates the scopes that read it | Next frame | Invalidated restart scopes. Composables with stable, unchanged parameters are skipped. A composition can be discarded before it is applied. | Changes apply after composition succeeds. Side effects run only then. |
| SwiftUI | State change invalidates dependent views | Before the next frame | Bodies of invalidated views, then a comparison of the new view values | Framework applies changes. `onChange` and similar run after the update. |
| Svelte 3 and 4 | Compiled assignment sets a dirty bit | Next microtask | Each dirty component's compiled update function, in order. It touches only nodes whose bits are set. | DOM changes happen during the update. `afterUpdate` runs after it. |
| SolidJS | Signal write | At once, or at the end of a batch | Only effects and bindings that read the signal. Component functions never run again. | DOM changes happen inside those effects |
| Svelte 5 | Signal write | Next microtask, unless `flushSync()` forces it at once | Only effects and bindings that read the signal. Component functions never run again. | DOM changes happen inside those effects |
| Vue | Reactive write queues the component's update job | Next microtask, de-duplicated and sorted so parents run first | Each queued component's render and virtual DOM comparison | DOM patched during the flush. `nextTick` and post-flush watchers run after. |
| PyRolyze Transactional | Setter or notification invalidates the slot and its boundary | On the posted flush (`set_flush_poster`), or by calling `run_pending_invalidations` | Queued boundaries in first-in, first-out order. A queued ancestor covers its queued descendants. Inside each boundary, only statements whose inputs are dirty run. | Changes commit through a transaction. Effects run during the flush. Native widgets are reconciled after it. |
| PyRolyze Direct (proposed) | Setter, notification or context change marks the slot dirty and schedules its component | On the posted flush. Requests that arrive mid-flush trigger one more flush. | Dirty components sorted by depth so parents run first. Inside each component, only statements whose inputs are dirty run. | Native widgets are patched as each component is reconciled. Effects run once all dirty components have rendered. |

Points worth noting:

- **Ordering parents first is common.** Flutter, Vue and Direct Mode sort by
  depth, and React and Compose reach the same order by walking the tree. A
  parent may pass new arguments to a child or remove it, so rendering the
  child first wastes the work. Transactional Mode gets the same effect by
  letting a queued ancestor cover its descendants.
- **Discarding work is not the same as rolling back.** React and Compose can
  throw away a render because nothing native has changed yet. Edifice renders a
  subtree before applying its commands for the same reason. Transactional
  Mode goes further and also restores hook and slot state. Direct Mode, as
  proposed, backs out per component: a body that raises leaves its committed
  hooks, children and widgets unchanged, and its new subscriptions and context
  values are undone. Once native patching has started there is no rollback,
  and a native failure retires the root.
- **When effects see the UI differs.** Direct Mode runs effects after native
  patching, so an effect sees the updated widgets. Transactional Mode runs
  them before native reconciliation, so on an update an effect still sees the
  previous widget state. The Direct Mode design records this as a deliberate
  difference.
- **Failures.** In both modes, other dirty components in the same flush still
  render when one component's body raises, and the errors are raised together
  after the flush. Transactional Mode keeps a failed boundary's dirty marks and
  runs it again on its next invalidation. The Direct Mode runtime clears the
  failed component's dirty marks, so it runs again only when something
  invalidates it again.

## Summary

| Framework | Identity | Updates | Commit |
| --- | --- | --- | --- |
| React, Edifice | Position among siblings, optional keys | Re-run and compare | Apply changes after render |
| Flutter | Type and position, optional keys | Rebuild and compare | Apply changes after build |
| Jetpack Compose | Source position, `key()` in loops | Re-run scopes that read changed state | Apply changes after recomposition |
| SwiftUI | Source structure, explicit IDs in `ForEach` | Re-evaluate bodies whose dependencies changed | Framework-managed |
| Svelte 3 and 4 | Compiled template, keyed `each` | Compiled dirty flags | Direct DOM updates |
| SolidJS, Svelte 5 | Run once, keyed lists | Signals | Direct DOM updates |
| Vue | `setup()` runs once, template nodes by sibling position, optional keys | Re-run components that read changed state, with compiler-hinted tree comparison | DOM patched during the flush |
| PyRolyze Transactional | Source position, `keyed(...)` | Compiled per-statement dirty tracking | Transaction, then native reconcile |
| PyRolyze Direct (proposed) | Source position, `keyed(...)` | Compiled per-statement dirty tracking | Direct native patching |

Framework descriptions outside PyRolyze and Edifice are summaries from general
knowledge and were not checked against each project's current source.
Edifice's description was checked against the Edifice 5.0.1 source used in
the Direct Mode benchmark. The PyRolyze behaviors were checked against the
current runtime.
