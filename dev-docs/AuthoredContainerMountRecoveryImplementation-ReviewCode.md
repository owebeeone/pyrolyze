# Authored container mount implementation — CODE-AXIS REVIEW

**Review object:** Pyrolyze `600d2778d79b695cf9b952e88173f14f969207c9`, implementation against `dev-docs/AuthoredContainerMountRecoveryDesign.md`, draft amendment with operator clarification, 12 December 2026.  
**Baseline:** Core `27681d68b482717246de157cf329bd4ed6ff170f`. Unchanged Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Inspected pinned worktrees and `git diff`.  
**Date:** 12 December 2026, Australia/Sydney  
**Axis:** Code and Surface, including placement ownership, scheduling and compatibility. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — four P2 findings block acceptance.

---

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code 7 P2-1 | Account for covered revisions | Both orders and modes removed the menu or restored the tooltip with effects `[0,1,0]`. | Closed |
| Code 7 P2-2 | Capture first insertion | Both owners, orders and modes withheld competing central content and installed an independent menu. | Original closed |
| Code 7 P2-3 | Preserve outer roles through nested failure | Group-box overflow retained the vertical layout, diagnosed once and allowed menu installation, removal and re-addition across variants. | Closed |
| Design Safety P2-1 | Retry rejected exchanges together | Sibling-owner valid and invalid successors passed both orders and modes. | Original closed, see P2-1 |

## Changed-range analysis

Core adds placement projections, keyed writer grouping, covered-revision accounting, successor retries and a Direct leaf shortcut. The implementation still derives exclusions from individual errors and retries from scheduling batches. P2-1 and P2-4 continue the scheduler membership problem. P2-2 and P2-3 continue incomplete placement provenance. These are architectural gaps against the approved amendment. I found no new architectural cause beyond those two boundaries.

## 0. Evidence base

- All four pins matched and porcelain statuses were empty at entry and exit. Implementation `a2defca5` through HEAD had no source or test differences.
- Read requirements on errors and compatibility, design candidate membership and attachment checks, both design checkpoints, round-seven Code report, plan and checkpoint, Safety successor review, amendment, verification and raw samples.
- Inspected `src/pyrolyze/runtime/` locations below, `authored_mounts.py:436–560` and `backends/mountable_engine.py:1933–1947`.
- Offscreen `python -B -m pytest -q -p no:cacheprovider` passed all eight focused core files (366), Qt (14), Tk (10) and Grip (4). Additional transformed-source Qt probes used posted events, explicit drains and reconciliation.

## Problem, requirement provenance, and scope

The operator requested ordered multi-root placement, explicit visibility, forwarding, continuity and parity. The amendment addresses missing enclosing claims and lost revisions. Supersession permits intermediate reads but requires valid final delivery. Only core, tests and records changed. Existing engine facts and supported hosts suffice. No dependency or infrastructure prerequisite emerged. The equivalent-advertisement deferral remains separate.

## 1. Findings

### [P2-1] Direct excludes covering owners from successor handoff

`direct.py:1982–2050,2128–2198` records rejected revisions only through shared-host preparation. Move the left state and `with panel(phase)` from the successor test into `app`, keeping `right(control)` under its window. Both orders reject duplicate status, then reject the corrected central label against the old central widget. Both effects stay `[0]`. An invalid successor instead installs `still rejected` and delivers `[0,2]`. Transactional handles both correctly. Direct must carry the covering owner through handoff. Regress both variants and orders, requiring the valid exchange or two bounded rejections with unchanged widgets.

### [P2-2] A failing invocation omits other outputs of its owning revision

`authored_mounts.py:349–433`, `direct.py:3199–3238`, `context_state_lcm/container_slot_context.py:148–184`. In the first-insertion case, let the panel emit status with private `local` plus an action. Have its owner emit the central label immediately before invoking the panel under the same invalid flag. Both modes, owners and orders install the competing sibling central label and run its effect despite the route failure. Capture every placement changed by the indivisible revision. Regress this arrangement with central withheld and an independent menu allowed.

### [P2-3] Transactional discards subsequent placement failures during recovery

`context_state_lcm/render_context.py:591–622` suppresses additional `AuthoredMountError` instances and blocks only the original roles. Queue A introducing invalid status/action roots requesting `local`, B introducing invalid central/menu roots requesting `private`, then C adding central or menu. Only A is diagnosed and C commits. Reverse order diagnoses only B and withholds C. Direct reports both and withholds C. Collect all failed claims before publication. Require both diagnostics once and no C effect in either order.

### [P2-4] Unrelated successors restart unchanged rejected proposals

`direct.py:2047–2050,2198` and `context_state_lcm/render_context.py:468–493,511–518` retain all unresolved participants together. Repeat P2-3 without C and have B reset itself once during preparation. Direct reports A twice in both orders. Transactional reports A twice in A-first order. Partition retries by actual dependency links. Regress both orders requiring one report per original failure and no retry of A.

## 2. Invariant analysis

Keyed grouping, moved-child lifetime and legacy controls passed. Recomputed pooled medians confirm Direct rejection rose 6.8%, or 11.5 microseconds, investigated over six pairs. Visible slowdowns peaked at 2.86% Direct and 3.71% Transactional. No serious performance blocker emerged.

## Surface

Both layout guide examples ran in both modes. Named forwarding, defaults, `mount_root` and `close()` matched the guides. Empty-root policy and Grip opt-in remain documented. No surface change emerged.

## 3. Risks and next action

Keep acceptance open. Record the four counterexamples and require complete placement and retry membership before re-review.
