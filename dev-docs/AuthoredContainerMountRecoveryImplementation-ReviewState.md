# Authored container mount implementation — STATE-AXIS REVIEW

**Review object:** Pyrolyze `600d2778d79b695cf9b952e88173f14f969207c9`, implementation against `dev-docs/AuthoredContainerMountRecoveryDesign.md`, design amendment with the operator’s performance clarification, 12 December 2026.

**Baseline:** Core `27681d68b482717246de157cf329bd4ed6ff170f`. Unchanged Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip Pyrolyze `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Inspected committed diffs and clean pinned worktrees.

**Date:** 12 December 2026, Australia/Sydney.

**Axis:** State, rejection, notification delivery and restart legality. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — four P2 findings block.

---

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| State 7 P2-16 | Capture first-use claims | Replayed insertion and ordinary/authored replacements, both owners, orders and modes. Retention, tooltip, menu and competitor checks passed. | Original closed |
| State 7 P2-17 | Preserve outer claims through inner overflow | Replayed scroll and layout overflow across the same matrix, including diagnostics, effects and later valid updates. | Original closed |
| Safety P2-1 | Reconsider rejected exchange | Both sibling orders and modes delivered the valid successor once or stopped after two invalid proposals. | Original closed, see P2-18 |
| Code 7 P2-1 | Reconcile covered children | Replayed menu and tooltip resets, retirement and newer input. | Closed |
| State 5 P2-12 | Equivalent native-local advertisement recreation | Identity comparison remains at `authored_mounts.py:440–445`. New probes use no advertisements. | Operator deferred only this case |

## Changed-range analysis

Core adds invocation projections, keyed recovery grouping, covered-revision accounting, retry lists and a Direct leaf shortcut. The shared planner still derives exclusions from individual errors. P2-19 and P2-20 continue the established incomplete-placement cause. **New architectural root cause** for P2-18 and P2-21 is representing rejected dependencies by scheduler batches, which can omit a participant or join independent failures.

## 0. Evidence base

Read workspace/member rules, review-loop, requirements and design on compatibility and candidate membership, both design checkpoints, round-seven State report, plan and checkpoint, Safety report, amendment and verification. Inspected `src/pyrolyze/runtime/` files cited below, plus `authored_mounts.py:340–561` and `docs/user/Runtime_Modes.md:182–196`.

Offscreen `python -B -m pytest -q -p no:cacheprovider` passed 366 tests across all eight specified core files, 14 Qt, six Tk authored and four Grip themed tests. Ran additional in-memory transformed Qt probes through posted callbacks and extra drains. Four HEADs matched and porcelain status was empty at entry and exit.

## Problem, requirement provenance, and scope

The operator requires ordered authored roots, explicit destinations, forwarding, state continuity and valid latest layouts in both modes. The amendment requires core to preserve dependent claims through rollback and retry. Mixed interim reads are allowed. Existing Qt facts suffice for the probes. Local core scheduling and placement corrections fit authorization alongside core tests and records. Qt, Tk, Grip and infrastructure remain references. No external prerequisite emerged.

## 1. Findings

### [P2-18] Direct omits the app owner from successor handoff

`direct.py:1980–2050,2128–2198` records rejected revisions only through shared preparation. Move `left`’s state, effect and `with panel(phase)` into `app` in the successor test. Keep `right` unchanged. Both orders produced status then central capacity errors, original label/menu and effects `[0]` on both sides. Transactional correctly delivered `[0,1]` and `[0,2]`. Under amendment lines 137–157, retain app and child links through hold release. Require one rejection, corrected exchange and stable extra drain in both orders.

### [P2-19] A failing call loses adjacent output from its own revision

`direct.py:3199–3236` and `context_state_lcm/container_slot_context.py:147–183` capture invocation roots alone. From an empty window, one owner adds a status bar followed by an authored group box requesting an absent key for a vertical layout. Another adds a competing status. Both modes and orders installed the competitor and delivered `[0,1]`. Amendment lines 69–95 require indivisible output. Capture all changed placements of the failed owner. Require neither status nor effect, with an independent menu control.

### [P2-20] Transactional discards subsequent placement failures

`context_state_lcm/render_context.py:427–451,591–621` suppresses further authored errors and blocks only the first error’s roles. Queue separate authored status/label and group-box/layout owners requesting absent keys, then a central label. Status first published the competing central label and effect. Reversing the failing owners withheld it. Only one error surfaced. Collect all failed claims before deciding survivors. Require both diagnostics once and no competitor in either order under lines 88–95.

### [P2-21] Unrelated successors restart unchanged failures

`direct.py:2045–2050,2198` and `render_context.py:468–518` retry unresolved batches. Remove the central competitor from P2-20. Have the group-box owner schedule its own valid bare group box during preparation. Direct reported status, group box, status. Transactional with status first reported status twice. Both installed the correction. Partition retry records by dependency under lines 159–163. Require one diagnostic per failed proposal and no unchanged retry.

## 2. Invariant analysis

A throwing recovered menu effect still permitted reset to `[0,1,0]` in both modes. Ordinary failure and multi-host cleanup controls passed. Recomputed 40 pooled comparisons. Only Direct rejection crossed threshold, investigated over six pairs at +6.80% or 11.5 microseconds. No performance blocker established.

## 3. Risks and next action

These are deterministic in-memory failures. Keep acceptance pending and address the four reproductions together under the review limit.
