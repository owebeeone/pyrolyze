# Authored container mount implementation — STATE-AXIS REVIEW

**Review object:** Pyrolyze `3f148324399dd48355430d30299bf229c2f4f4cd` against `dev-docs/AuthoredContainerMountRecoveryDesign.md`, design amendment with operator performance clarification, 12 December 2026.

**Baseline:** Core `c2b167be2de33e5fe5226887ad773b9d7a9d1908`. Unchanged Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip Pyrolyze `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Inspected committed diffs and clean pinned worktrees.

**Date:** 12 December 2026, Australia/Sydney.

**Axis:** State, ownership, rollback, notification delivery and retry. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — four P2 findings block.

---

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| P2-22 | Carry covered descendants | Replacement reviewer replayed wrapper exchange in both modes and orders. Valid and invalid successors passed. | Original closed |
| P2-23 | Compare retained helper inputs | Replayed both positions and setter orders. Competitor withheld and independent menu delivered. | Original closed |
| P2-24 | Collect ancestor and child failures | Replayed both orders and ownership forms. Two diagnostics, no competitor, successful correction. | Original closed |
| Safety P2-1 | Reconsider rejected exchange | Sibling successors delivered once or stopped after two failures. | Original closed |
| State 5 P2-12 | Equivalent native-local advertisement recreation prevents property-only sibling recovery | New probes use no advertisements. | Operator deferred only this case |

## Changed-range analysis

Core adds covered revision links, retained call comparisons, proposed selectors, multiple projection failures and independent capacity reporting. P2-25 and P2-27 continue the established scheduler ownership cause. P2-26 and P2-28 continue incomplete placement attribution. No new architectural cause identified.

## 0. Evidence base

Read workspace/member rules, review-loop, requirements on compatibility, design candidate membership, ownership and recovery checkpoints, round-seven plan and checkpoint, amendment, Safety report, previous State reports, merged plan and verification. Inspected `src/pyrolyze/runtime/authored_mounts.py:355–570`, `context_state_lcm/render_completion.py:1157–1246` and ranges below.

Offscreen `python -B -m pytest -q -p no:cacheprovider` passed 468 core tests across nine files, 14 Qt, ten Tk and four Grip tests. Additional transformed Qt probes used posted callbacks and extra drains. All four HEADs matched and porcelain status was empty at entry and exit.

## Problem, requirement provenance, and scope

The operator requires ordered authored roots, explicit visibility, forwarding, state continuity and delivery of valid latest layouts in both modes. Mixed interim reads are permitted. Core owns complete placement grouping, diagnostics and refresh delivery under amendment lines 69–95 and 137–163. Existing Qt calls suffice. Local core, test and record corrections fit authorization. Qt, Tk, Grip, compiler and infrastructure remain references. No external prerequisite emerged.

## 1. Findings

### [P2-25] Direct loses the covered successor during independent validation

In the valid wrapper exchange test, make right initially empty. Add a third window sibling whose setter introduces an authored menu bar with a label targeting missing `third-slot`. Queue it first, then request the exchange in either order. `direct.py:2297–2311` sends the status capacity error only to diagnostics, bypassing covered linking at lines 2220–2229. Right retries alone, collides with central and leaves both effects `[0]`. Carry the final group's rejection into handoff. Require exactly the missing route and status diagnostics, latest central, accepted status and effects `[0,1]`, `[0,2]`.

### [P2-26] Transactional subtracts a shared writer from its ancestor

Same probe. `context_state_lcm/render_context.py:673–682` subtracts the child's status role despite the ancestor also writing it. Transactional installs `rejected status`, delivers `[0,1]` for right and retains the original central label after the successor. Preserve overlapping writers through validation. Require P2-25's outcome and no rejected effect. Moving right back to sibling ownership passes both modes.

### [P2-27] Direct reprocesses an unchanged rejected batch

Disable `advance` in P2-25. Direct reports both errors twice in either order. `direct.py:2014–2041` marks only enclosing participants handled and rebuilds the dirty group when reaching the covered child. Account for consumed descendant revisions without suppressing genuinely newer work. Require each diagnostic once and unchanged widgets and effects after another drain.

### [P2-28] Context-driven adjacent output escapes exclusion

In the retained P2-23 fixture replace `adjacent(show)` with `adjacent()` inside `app_context_override[FLAG](show)` and read `use_app_context(FLAG)` inside the helper. `direct.py:2983–3024,3133–3138` and `context_state_lcm/container_slot_context.py:236–251` miss provider-driven changes. Both modes install competing status and deliver `[0,1]` in both positions and orders. Include changed provider projections. Require no status or competitor effect and preserve independent menu delivery. Removing the failure and requesting menu confirmed both outputs.

## 2. Invariant analysis

Reset, retirement, forwarding, cleanup and ordinary failure controls passed. Recomputed 40 pooled comparisons against `27681d68`. Maximum slowdowns were 4.53% Direct and 0.83% Transactional. Visible increases peaked at 0.36% and 0.40% within observed variation.

## 3. Risks and next action

The failures persist after extra drains. Keep acceptance pending and return the combined findings to the operator at the remediation limit.
