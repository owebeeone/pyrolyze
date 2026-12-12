# TransactionalRetryHandoff — STATE-AXIS REVIEW

**Review object:** Pyrolyze `07801f9903552cbee787a6c4c0aad61e41582d1c`, draft `dev-docs/TransactionalRetryHandoff.md`.

**Baseline:** Previous core `31ba9b7a434f06c634bb155de5d091c330ccbab5`, original `6100f9482ccfc53e5184c8910e0c3923a7c4a3d6`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diffs and pinned worktrees.

**Date:** 12 December 2026, Australia/Sydney.

**Axis:** State, retry eligibility and publication. Independent, adversarial, read-only. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks.

---

## Prior-finding closure table

Replayed original counterexamples in both orders.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| State P2-33 | Retain nested rejection | Both child positions, correct exchange and diagnostics | Closed |
| Code P2-15 | Match pending bindings | Three actions and distinct retry errors | Closed |
| State P2-34 | Preserve suppression | Ticker, fresh input and retirement pass | Closed |
| State P2-35 | Recognize native methods | Receiver rollback and replacement pass | Closed |
| Code P2-16 | Same correction | Fresh `list.clear` passes | Closed |
| State P2-36 | Reconsider capacity | Local and wrapped exchanges pass | Original closed |
| Code P2-17 | Same correction | External exchanges pass | Closed |
| Code P2-18 | Compare method identity | Both callable replacements dispatch | Closed |
| State P2-37 | Follow dependencies | Rotation completes with both effects once | Closed |
| Code P2-19 | Same correction | Removing panel completes chain | Closed |
| State P2-38 | Register validation | Both competing waiters roll back | Closed |
| Code P2-20 | Same correction | Partial release rejects, complete release succeeds | Closed |

## Changed-range analysis

The final patch iterates capacity checks and registers affected hosts for validation. Tests and records follow the plan. P2-39 extends the existing capacity handoff failure through an excluded call path. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins verified at entry and exit. Read `TransactionalRetryHandoff-RemPlan-3.md`, prior reports and revised diff. Inspected `render_completion.py:469–495,1166–1225` and `render_context.py:415–475,591–691` under `src/pyrolyze/runtime/context_state_lcm/`.

Offscreen pytest passed 32 native cases and 109 rejection/revision cases. Additional in-memory probes exercised posted and synchronous delivery.

## Problem, requirement provenance, and scope

The operator authorized both recovery fixes. “Decide what succeeds together” requires independent valid work to survive unrelated failure. Transactional core owns this decision. Runtime, tests and records fit scope. Local controls required no dependency changes.

## 1. Findings

### [P2-39] Independent recovery skips capacity reconsideration

`render_completion.py:484–485` excludes every recovery attempt, including successful independent publication from `render_context.py:650–690`.

Under `CQMainWindow`, use siblings `gate`, `plain` and `bad`. Gate emits an authored central label. Reject plain’s status-to-central move. Then remove the panel while bad introduces the `third-slot` missing menu route, in either setter order.

Both paths report the route failure and remove central. Plain remains at status with effects `[False]` through extra drains and correcting bad. Tracing confirmed successful recovery publication with one outstanding waiter. The occupancy decrease is now lost. Allowing reconsideration during recovery in memory restored plain and `[False, True]` in both orders.

Include affected waiters when computing and validating surviving recovery groups. Regress both orders requiring central delivery, one effect, one diagnostic per original failure and no repeated work.

## 2. Invariant analysis

Each iteration consumes an eligible child or terminates. Validation rejects competing moves before effects. Fresh arguments and retirement survived posted handoff.

## 3. Risks and next action

Return P2-39 for disposition at the remediation limit. Historical release findings remain separate.
