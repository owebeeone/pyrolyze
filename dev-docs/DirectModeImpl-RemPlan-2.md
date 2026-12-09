# Direct Mode Implementation — Remediation Plan (Round 2)

**Status:** Remediation plan for the round-2 verdicts in
[DirectModeImpl-ReviewCode-2.md](DirectModeImpl-ReviewCode-2.md) (GO) and
[DirectModeImpl-ReviewState-2.md](DirectModeImpl-ReviewState-2.md) (NO-GO).
This is the second and final remediation round allowed for this object.

**Reviewed object:** pyrolyze 7424f35, pyrolyze-qt6 8fec5ce, pyrolyze-tk
fdb274f and pyrolyze-dearpygui 00a573e, plus the uncommitted round-1
remediation patch, frozen as `review-snapshot-r2`.

## Verdict merge

| Axis | Verdict | Prior findings | New |
| --- | --- | --- | --- |
| Code | GO | P2-1–P2-10 closed; P3-1–P3-3 open (deferred) | none |
| State | NO-GO | P2-1–P2-10, P3-1, P3-4 closed; P3-2, P3-3 open (deferred) | P2-11 |

No reviewer classified any finding as a new architectural root cause. The State
reviewer pre-committed to GO on a revision that resolves P2-11 as specified.

Both reviewers recommend a fresh review of the rewritten reconcile, release
and remount call graphs (R2, R3, R12). Round 3 therefore uses two fresh
reviewers, replacing the current pair. Each inherits every open finding on its
axis and re-runs the original reproductions.

## Dispositions

| ID | Finding | Disposition | Change | Closure test |
| --- | --- | --- | --- | --- |
| R16 | State P2-11 | Fix | When a dropped child's native nodes are released during reconcile, also remove them from their parent native node's `child_nodes` before any later step can fail, so a fault-path teardown of the root cannot reach them again. Keep the release exactly-once guarantee for every path: removal faulting first, removal faulting second, and creation faults. | State `r13` and `r13b` as fake-engine tests, plus the order where the first removal faults: every removed and remaining widget disposed exactly once, `on_unmount` exactly once per native object, 0 event nodes. |
| R17 | State hypothesis (Changed-range analysis) | Verify, fix if real | R12's `_recreate_natives` re-creates children from `effective_props`, which may mark previously omitted value props as declared and partly undo 7424f35 for re-created nodes. Write the test first. If it fails, re-create from the declared props and keep effective values only for what the author still declares. | A container remount under a child whose value prop was omitted: after the remount, `reassert_value_props` does not force the omitted prop back, matching the behaviour before the remount. |

## Carried, non-blocking

| Finding | Notes |
| --- | --- |
| Code P3-1 | `current_generation_id` missing on the Direct slot context. The State axis closed its equivalent (P3-2 numbering differs per axis); the Code reviewer still lists it open. Documented known issue. |
| Code P3-2, State P3-3 | No trace records from `direct.py`. |
| Code P3-3 | Test gaps: no pinning test for the `RETAIN_EFFECTIVE` skip; no Tk remount test for the R12 `master` re-implication. Adding the Tk remount test is cheap and may be done with R16. |
| Follow-up | DearPyGui tag memoization deletes a replacement at the same slot (both modes). Out of scope. |

## Gates

- The four Direct Mode test files and the four full suites pass.
- Round 3: two fresh reviewers (Code, State) on a new frozen snapshot, each
  with a closure table covering every open finding on its axis.
