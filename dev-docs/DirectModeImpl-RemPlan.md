# Direct Mode Implementation — Remediation Plan (Round 1)

**Status:** Remediation plan for the round-1 NO-GO verdicts in
[DirectModeImpl-ReviewCode.md](DirectModeImpl-ReviewCode.md) and
[DirectModeImpl-ReviewState.md](DirectModeImpl-ReviewState.md).

**Reviewed tuple:** pyrolyze 7ccce3b, pyrolyze-qt6 e59f9b8, pyrolyze-tk
fdb274f, pyrolyze-dearpygui 00a573e.

**Remediation base:** pyrolyze 7424f35, pyrolyze-qt6 8fec5ce, pyrolyze-tk
fdb274f, pyrolyze-dearpygui 00a573e. The operator committed 7424f35 and 8fec5ce
after the review snapshot. They change value-prop handling for undeclared props
and add a `host=` option to Qt `mount_root`. They close no finding. They are
part of the object the round-2 reviewers will see.

**Shape:** one merged patch across the four repositories, not a series. Each
finding below closes only when its closure test passes on the corrected tree
and the reviewer who raised it verifies the original reproduction.

## Verdict merge

| Axis | Verdict | Blocking | Non-blocking |
| --- | --- | --- | --- |
| Code | NO-GO | 10 × P2 | 3 × P3 |
| State | NO-GO | 10 × P2 | 4 × P3 |

**Blind convergence.** Six root causes were found independently by both axes.
These are the highest-confidence findings:

| Root cause | Code | State |
| --- | --- | --- |
| Flush errors classified by shape, not origin | P2-1 | P2-3 |
| Child body error aborts the parent's reconcile | P2-2 | P2-1 |
| Resources committed before publication; mount-failure leaks | P2-3 | P2-2 |
| Invalidations during a fiber's own render are erased | P2-5 | P2-6 |
| DearPyGui off-thread setter recursion | P2-10 | P2-10 |
| `mount()` has no lifecycle guard | P2-4 | P3-1 |

No reviewer classified any finding as a new architectural root cause. Both
pre-committed to GO on a revision that resolves their P2 findings as specified.

## Dispositions

Each row is one root cause, with every finding ID it closes.

| ID | Findings | Disposition | Change | Closure test |
| --- | --- | --- | --- | --- |
| R1 | Code P2-1, State P2-3 | Fix | Classify flush errors by origin. Native operations (`direct_*` engine calls, `engine.unmount`, `_sync_native_parent`, `on_root_replaced`) raise or are wrapped as an internal native-fault type. Only a native fault retires the root, whatever body errors came first. Effect and cleanup errors never retire. Every collected error is reported: alone if one, else in an `ExceptionGroup`. On retirement, release attempt resources. | Single failing effect: root usable, next update renders. Body error plus native fault in both invalidation orders: root retired, both errors reported, no leak. |
| R2 | Code P2-2, State P2-1 | Fix | Make each child component the isolation boundary in `_reconcile_children`. A matched child whose body raises is retained unchanged. The error is recorded, and the remaining siblings and `_sync_native_parent` still run. Errors are raised after the owner's reconcile completes. | Code `r2` shape and State `r1` shape: later siblings render, the failed child keeps its old UI, the error is still raised, and after one unrelated update the UI matches state (`['child:1','x:1','y:1']`). |
| R3 | Code P2-3, State P2-2 | Fix | Commit a node or component fiber to the attempt only when its owner publishes it into `child_fibers`. New component fibers are recorded in the attempt so their effects can be cleaned up. On any failure, unmount everything created in the pass and not yet published. On initial-mount failure (including the root-count check and mount-time effect failure), unmount the whole tree, close the context and do not publish `_root_fiber`. | Code `r1`, `r11`; State `r1b`, `r1c`, `r5` (three variants), `r6b`: no undisposed widget, `engine._event_nodes` empty, every effect has a matching cleanup, a failed mount leaves a closed context. |
| R4 | State P2-5 | Fix | A new child whose first render raises during an update is a body error, not a fault. Only the root mount propagates raw. The partly mounted child is unwound (R3). | State `r6`: root not retired, UI unchanged; after the cause is removed and the flag toggled, the child mounts. |
| R5 | State P2-4 | Fix | Retire removed-effect cleanups in the post-commit effect pass, or wrap each. Clear the entry and set `cleanup = None` before calling. Collect errors into the flush's effect errors. | State `r3` removed-effect case: UI shows `show:False`, root usable, cleanup called exactly once. |
| R6 | Code P2-5, State P2-6 | Fix | Snapshot the fiber's dirty slots at body entry. At commit, clear only those. If new dirt arrived during the body, keep the fiber dirty and scheduled. | Code `r12` and State `r10`, paired with Transactional: identical output (`seen=5`, `x:2`). |
| R7 | State P2-7 | Fix | After committing a new subscription, re-read the store. If the value differs from the rendered value, mark the slot dirty and schedule. | State `r12`: `v:live` on mount and after a rebind, matching Transactional. |
| R8 | State P2-8 | Fix | `DirectRenderContext` notifies its host on fault retirement (an `on_retired` callback) and exposes a public `retired` flag. `QtRoot`, `TkRoot` and `DpgRoot` run their close path when notified: close app contexts, clear `root_node`, close the host. | State `r7` for Qt, Tk and DearPyGui: after a forced native fault, the root is closed, the store is closed and `host.root_node is None`. |
| R9 | State P2-9 | Fix | `TkRoot._poll` reschedules in `finally`. `drain` catches each flush's error, reports it through Tk's callback-exception hook, and continues. | State `r9`: poll re-armed, the queued worker write is delivered in order, final UI matches the last write. |
| R10 | Code P2-10, State P2-10 | Fix | `DpgRoot.post_flush` marshals to the DearPyGui render thread with a thread-safe queue drained by the frame loop, running synchronously only on the render thread. `post_if_off_render_thread` must not re-post from inside a posted callback. | Code `r3` and State `r8`: the worker setter returns, and the update is applied on the next render-thread drain. |
| R11 | Code P2-4, State P3-1 | Fix | `DirectRenderContext.mount()` raises `RuntimeError` when the context is closed, retired or already has a root, before allocating anything. | Code `r4` cases (b) and (c), State `r4`: both raise and nothing leaks. |
| R12 | Code P2-6 | Fix | Preserve the descendant fiber tree across a native container remount. Re-create or re-attach only native objects, keeping component fibers and their hooks, and reconcile against the existing children. | Code `r8` paired with Transactional (`c1:5` survives), plus a Qt `CQBoxLayout.direction` flip under a stateful child. |
| R13 | Code P2-7 | Fix | Record which hook slot keys read each provider. On provider change or removal, add those keys to the subscriber's dirty slots so enclosing container scopes re-run. | Code `r7` paired with Transactional: `in-container:dark`. |
| R14 | Code P2-8 | Fix | Bind each slot context to the committed locals map it was created for. Writes and invalidations from a context whose map was retired are ignored. | Code `r9` paired with Transactional: `n=0`. |
| R15 | Code P2-9 | Fix | When an authored container receives slot children but does not emit exactly one native root, raise the Transactional diagnostic `native container helpers must emit exactly one root UIElement`. | Code `r6`: Direct raises the same error as Transactional. |

## Non-blocking findings

Filed, not part of this patch:

| Finding | Notes |
| --- | --- |
| Code P3-1, State P3-2 | `current_generation_id` missing on the Direct slot context. Documented in Runtime_Modes "Known issues". |
| Code P3-2, State P3-3 | No trace records from `direct.py`. Documented as a mode difference. |
| Code P3-3 | `_apply_mount_methods` skip of `RETAIN_EFFECTIVE` methods lacks a pinning test. |
| State P3-4 | Fiber depth under native owners is not tree depth, so flush order is not strictly parent-first. Becomes cheap to fix alongside R2; may be folded in only if it falls out of that change. |

## Out-of-scope follow-up

- DearPyGui tag memoization makes a kind swap at one call site delete its own
  replacement (Code §3, `r13`). Pre-existing, affects Transactional too, does
  not block this deliverable.

## Tests

- Land the reviewers' reproductions as regression tests. Prefer paired-mode
  canonical tests (same source, one subprocess per mode, identical output) for
  R6, R7, R12, R13, R14 and R15, per the workspace test-shape rule. Use the
  fake engine for R1–R5 and R11, and one test per backend for R8–R10.
- Gates: the four Direct Mode test files and the full suites of pyrolyze,
  pyrolyze-qt6, pyrolyze-tk and pyrolyze-dearpygui must pass.
- End-user docs: once R1 and R11 land, remove the matching entries from
  `docs/user/Runtime_Modes.md` "Known issues" and the effect-failure caveat in
  `docs/user/Hooks_And_State.md`.

## Round 2

The same two reviewers re-verdict their own findings against the corrected
tuple, with this plan and the diff since the reviewed revision. R2, R3 and R12
change the reconcile and resource-commit paths. If the reviewers judge that the
change alters a previously reviewed call graph, round 2 uses fresh reviewers
who inherit every open finding on their axis.
