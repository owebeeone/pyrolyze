# Authored container mount implementation — CODE-AXIS REVIEW

**Review object:** Pyrolyze `c2b167be2de33e5fe5226887ad773b9d7a9d1908` against `dev-docs/AuthoredContainerMountRecoveryDesign.md`, draft amendment including operator clarification, 12 December 2026.

**Baseline:** Core `600d2778d79b695cf9b952e88173f14f969207c9`. Unchanged Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read pinned worktrees and `git diff`.

**Date:** 12 December 2026, Australia/Sydney

**Axis:** Code and Surface. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — four P2 findings block acceptance.

---

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| P2-1 | Include covering app | Both orders and modes exchanged successfully or rejected twice without effects. | Original closed |
| P2-2 | Include adjacent placements | Private `local` with preceding central withheld the competitor and allowed the menu across owners, modes and orders. | Original closed |
| P2-3 | Collect distinct failures | Both private routes diagnosed once, central and menu competitors withheld in either order and mode. | Original closed |
| P2-4 | Partition retries | Resetting B during preparation left one report per original failure in both modes and orders. | Original closed |
| Safety P2-1 | Preserve successor dependencies | Sibling valid and invalid successors passed both orders and modes. | Original closed |

## Changed-range analysis

Core adds adjacent emissions, deferred Direct rejection, invocation paths and retry grouping. P2-5 continues the known retry-membership cause. P2-6 and P2-7 continue incomplete placement capture. P2-8 is a bounded gap in reporting recovery failures. No new architectural cause identified.

## 0. Evidence base

- All four pins and clean porcelain statuses verified at entry and exit. No source or test changes since `2dd49b37`.
- Read requirements on compatibility and errors, design candidate membership and attachment checks, ownership and recovery checkpoints, round-seven plan and checkpoint, Safety successor review, prior Code report, remediation plan, amendment and verification.
- Inspected runtime ranges below and `authored_mounts.py:443–562`. Offscreen `python -B -m pytest -q -p no:cacheprovider` passed 432 focused core, 14 Qt, 10 Tk and four Grip tests. Additional transformed-source Qt probes used posted callbacks and extra drains.

## Problem, requirement provenance, and scope

The operator requires ordered multi-root routing, forwarding, visibility, state continuity and valid latest delivery across modes. Supersession permits intermediate reads. The amendment requires preserving competing placements and reporting each original failure once. The observed failures are core responsibilities. Existing attachment facts and scheduling records support local corrections. Only core, tests and review records changed. No external prerequisite emerged. The equivalent-advertisement deferral is unaffected.

## 1. Findings

### [P2-5] Direct loses covered children during shared-host handoff

`direct.py:2034–2040,2119–2144,2188–2222`. In the app-owned successor test, move left state, panel and `right(control)` into `wrapper(control)` under the app’s window. Only the wrapper enters the shared revision map. Both orders reject valid central against the original widget, leaving effects `[0]`. The invalid successor installs `still rejected` with `[0,2]`. Transactional passes. Preserve covered revisions through shared-host rejection. Regress both successors and orders against the original assertions.

### [P2-6] Retained adjacent helpers lose new contributions

`direct.py:2976–2983,3091–3095` and `context_state_lcm/container_slot_context.py:235–244`. In `_check_adjacent`, always call `adjacent(show)` and conditionally emit status inside it. Keep the missing-route panel conditional. Both modes and orders install competing status and run `[0,1]` whether the helper precedes or follows the panel. Compare retained helper emissions against accepted output. Require no status and `[0]`, preserving independent menu recovery.

### [P2-7] Retained invocations reuse obsolete enclosing selectors

`authored_mounts.py:380–402`. Under `CQGridLayout`, move a retained authored group box from row zero to one while adding a layout through `mount_key("missing")`. Queue a sibling label at row one, same column and unit spans. Both modes and orders publish the label with its effect. Removing the missing request correctly rejects duplicate capacity. Project retained roots with proposed directives and keep both keys. Regress row-one exclusion and row-three independence.

### [P2-8] Independent capacity failure disappears behind route rejection

`direct.py:2282–2287`, `context_state_lcm/render_completion.py:1225–1228` and `render_context.py:616–617`. In the rejection-groups central case, replace B’s invalid invocation with `with panel(False): pass`. B and C alone report central capacity. Adding A’s unrelated missing route suppresses that diagnostic in both modes and orders. Preserve final disjoint-group validation failures separately from provisional dependency checks. Require both diagnostics once and no rejected effects.

## 2. Invariant analysis

Recomputed pooled medians confirm Direct sparse Grip rose 5.70% and rejection 5.53%, investigated over twelve and six pairs respectively. Visible maxima were 2.90% Direct and 4.20% Transactional. No serious performance blocker emerged.

## Surface

Both layout guide examples mounted and closed in both modes. Forwarding, defaults, empty-root opt-in and themed-panel lifecycle matched the guides and demos.

## 3. Risks and next action

Keep acceptance open. Extend the combined correction and regression matrix to the four cases above.
