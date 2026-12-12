# TransactionalWrapperRecovery — CODE-AXIS REVIEW

**Review object:** Pyrolyze `fb3697a7ed6b2ab5c8bac45ca772335809c27324`, DRAFT `dev-docs/TransactionalWrapperRecovery.md`.

**Baseline:** Core `a8cd26271dbe6defa6ac4d4382919390bb24f941`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diff and pinned worktrees.

**Date:** 12 December 2026, Sydney.

**Axis:** Code, ownership, call paths and compatibility. Independent, adversarial, read-only. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks.

---

## Prior-finding closure table

Replayed both ownership arrangements and setter orders with posted and synchronous drains.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code P2-21 | Reconsider nested child | Central delivered once | Closed |
| State P2-39 | Reconsider sibling | Same through repair | Closed |
| Code P2-22 | Transfer withdrawal | Both effects delivered | Closed |
| State P2-40 | Preserve sibling dependency | Four errors | Closed |
| Code P2-23 | Preserve route claims | Single extra route passes | Closed |
| State P2-41 | Defer covering refresh | Ticker passes | Closed |
| Code P2-24 | Preserve aggregate claims | Status variant passes | Closed |
| State P2-42 | Same | Label variant passes | Closed |
| Code P2-25 | Retain both owners | Middle wrapper setter, five errors | Original closed |
| State P2-43 | Same | Appended true-to-false setter passes | Original closed |

## Changed-range analysis

The scheduler adds discovery-owner claims alongside writer claims. Tests and records follow scope. P2-26 extends this same local attribution defect. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins matched at entry and exit. Read prior reports, draft, `render_completion.py:1186–1260` and `render_context.py:469–736`. Offscreen pytest passed 72 capacity and 32 native cases. In-memory probes passed 72 synchronous controls and 32 reversed-boolean and 32 deeper-wrapper variants per delivery method.

## Problem, requirement provenance, and scope

The operator authorized fixing duplicate menu diagnostics, regressions, commit and review. Transactional core owns linked retries under `dev-docs/AuthoredContainerMountRecoveryDesign.md:67–163`. Qt, Tk and Grip remain references. No dependency changes are needed.

## 1. Findings

### [P2-26] A wrapper’s placement probe overwrites its acquired retry dependencies

In `tests/test_authored_rejection_groups.py:517–521`, emit `Qt.CQStatusBar(objectName="new")` when `value` is true before calling `competitor`. Use `route-label`, forward setters, wrapper index 1. Plain vacates status for central.

`src/pyrolyze/runtime/context_state_lcm/render_context.py:726–735` replaces the wrapper’s central/action claims with status and groups only the isolated changes. The newly narrowed retry at lines 554–560 excludes the wrapper. Both children finish, but the wrapper stays `[False]` and its status bar remains absent through menu repair. Eight of 32 cases per delivery method lose the update. Baseline delivered all 32.

Union the acquired claims with discovered changes and use those combined dependencies for blocked-group selection. Regress all 32 asserting the new status bar, one wrapper update, both child effects and five diagnostics. This in-memory correction passed both delivery methods.

## 2. Invariant analysis

Union alone restored delivery but retained a spurious status-capacity diagnostic. Combined grouping prevented that premature attempt.

## 3. Risks and next action

Correct P2-26 locally and repeat the focused gate. Wider release findings remain separate.
