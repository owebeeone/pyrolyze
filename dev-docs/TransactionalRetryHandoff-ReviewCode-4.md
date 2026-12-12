# TransactionalRetryHandoff — CODE-AXIS REVIEW

**Review object:** Pyrolyze `07801f9903552cbee787a6c4c0aad61e41582d1c`, DRAFT `dev-docs/TransactionalRetryHandoff.md`.

**Baseline:** Core `6100f9482ccfc53e5184c8910e0c3923a7c4a3d6`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diffs and pinned worktrees.

**Date:** 12 December 2026, Australia/Sydney.

**Axis:** Code, ownership, call paths and compatibility. Independent, adversarial, read-only. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks.

---

## Prior-finding closure table

Replayed original cases in both orders.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code P2-15 | Match bindings | Actions and retry diagnostics pass | Closed |
| State P2-33 | Retain nested failures | Both child positions pass | Closed |
| Code P2-16 | Recognize native methods | Actions, retry and nested calls pass | Closed |
| State P2-35 | Same correction | Replacement and rollback pass | Closed |
| State P2-34 | Retain rejected revision | Ticker, fresh input and retirement pass | Closed |
| Code P2-17 | Reconsider capacity | External exchanges pass | Original closed |
| State P2-36 | Same correction | Local and wrapped exchanges pass | Original closed |
| Code P2-18 | Compare method identity | Both callable replacements dispatch | Closed |
| Code P2-19 | Iterate eligibility | Both moves and effects succeed | Closed |
| State P2-37 | Same correction | Rotation succeeds | Closed |
| Code P2-20 | Register validation | Remaining menu conflict rejects before effects, later release succeeds | Closed |
| State P2-38 | Same correction | Both central waiters reject together | Closed |

## Changed-range analysis

Since `31ba9b7`, completion iterates a shrinking waiter collection and registers affected hosts. Tests and records follow the merged plan. P2-21 extends the existing capacity handoff defect through independent recovery. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins verified at entry and exit. Read `TransactionalRetryHandoff-RemPlan-3.md`, prior reports, changed range and recovery amendment. Inspected `src/pyrolyze/runtime/context_state_lcm/render_completion.py:470–495,1184–1225,1301–1320` and `render_context.py:639–691`.

Offscreen pytest passed 109 rejection/revision tests and 32 native exchange/reconsideration tests. Additional in-memory Qt probes used explicit and posted drains.

## Problem, requirement provenance, and scope

The operator requested both recovery corrections, regression tests, commit and review. The amendment requires independent delivery and transitive placement decisions. Transactional core owns both. Runtime, tests and records fit authorization. Qt, Tk and Grip remain references. A local control established feasibility without dependency changes.

## 1. Findings

### [P2-21] Independent recovery excludes newly eligible capacity waiters

`render_completion.py:484–485` excludes every `recovery` attempt. `render_context.py:650–656,681–690` executes both independent probes and successful groups through that excluded path.

Under `CQMainWindow`, let `owner` emit an optional authored central panel followed by `plain(control)` at status. Place `unrelated(control)` beside `owner`, using the rejection fixture’s missing `third-slot` menu.

First reject `plain` moving to central. Then remove the panel and invalidate the unrelated menu together. Both setter orders leave central empty, status retained and `plain` effects `[False]` after extra drains. The central and missing-route errors each report once.

Allowing reconsideration during recovery in memory restores central and effects `[False, True]` in both orders. Include eligible waiters in independent placement discovery and final validation. Regress both posted orders with those effects, accepted central and unchanged diagnostics.

## 2. Invariant analysis

The bounded loop handles ordinary chains, rotations and residual collisions. An independent recovery can still publish the capacity release without its eligible participant.

## 3. Risks and next action

Return P2-21 for operator disposition at the remediation limit. Historical release findings and the advertisement deferral remain separate.
