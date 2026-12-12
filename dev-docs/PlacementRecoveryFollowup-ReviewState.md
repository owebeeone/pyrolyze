# Placement recovery follow-up — STATE-AXIS REVIEW

**Review object:** Pyrolyze `5222a134770b19bdeb4360196784d83b90d74fe3`, `dev-docs/PlacementRecoveryFollowup.md`, implementation review.

**Baseline:** Core `6cc5f0e397f29509735fc304b8f65bd3a2acc45e`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Inspected committed diff and pinned worktrees.

**Date:** 12 December 2026.

**Axis:** State, rollback, notification ordering and retry legality. Independent, adversarial, read-only. Nothing relies on the parallel review. Filed verbatim by the lane owner.

**Verdict: NO-GO** — three P2 findings block.

---

## Prior-finding closure table

Replacement reviewer replayed the original cases.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| P2-50 | Separate writers from parents | 32 parent recoveries, seven errors each | Closed |
| P2-25 | Link final rejection | Latest center and accepted status, effects once | Closed |
| P2-27 | Consume covered revisions | Both errors once after extra drain | Closed |
| P2-28 | Include provider-driven placement | Original 16 permutations passed | Original closed, variants below |
| Design Safety P2-1 | Attribute awakened writer | Eight replays, only writer supersession cleared provisional status | Closed |

## Changed-range analysis

Diagnostic settlement and covered handoff held. P2-51 is a new local revision-accounting defect. P2-52/53 continue incomplete provider attribution. No new architectural root identified.

## 0. Evidence base

Clean HEADs matched at entry and exit. Offscreen pytest passed 30 targeted tests. Stopped a broader overlapping run after 162 passes. In-memory Qt probes passed all 96 alternatives replays across both drains and 12 intermediate exchanges beside invalid menus.

## Problem, requirement provenance, and scope

The operator requested deterministic diagnostics and six recovery corrections. `AuthoredContainerMountRequirements.md:70–82` and `AuthoredContainerMountRecoveryDesign.md:69–99,109–163` require core to preserve competing placements and account for retired children. Local runtime and regression corrections suffice. Backends, Grip, compiler and infrastructure remain references.

## 1. Findings

### [P2-51] Transactional retirement compares an invalidated revision with an integer

In `tests/test_authored_placement_plan.py:305–412`, give `adjacent` local state exposing `refresh`, emit an unconditional central label and call it only when `show != 2` inside the override. Queue `refresh(1)` and `set_left(2)` together. Either order leaves the stale label after another drain. `context_state_lcm/_base.py:101` writes `None`, which `render_context.py:541` compares before checking reachability. Preserve numeric revision accounting through candidate invalidation. Require successful removal without errors in both orders.

### [P2-52] Transactional misses transparent override readers

Nest `adjacent(control)` inside `app_context_override[FLAG](None)` under the existing override. `context_state_lcm/render_completion.py:1159` matches only the outer source. `override_lookup.py:164` returns the inner proxy. Follow effective forwarding dependencies while respecting concrete shadows.

### [P2-53] Direct misses provider contributions through clean calls

Insert a retained `@pyrolyze` bridge calling `adjacent(control)` beneath the override. `direct.py:3008–3022,3057,3178` checks the bridge’s own subscriptions. Include affected descendants in preparation and attribution.

Both variants installed competing status and effects `[0,1]` in both positions and orders. Regress each requiring no status, effects `[0]`, independent menu delivery and successful repair.

## 2. Invariant analysis

Extra drains confirmed both leaks. Valid repair delivered `[0,2]`. A retained Transactional reader’s mid-render local update reached its latest value.

## 3. Risks and next action

Separately, Direct reads literal `None` in the proxy variant (`direct.py:1391–1427`). Investigate existing context parity independently. This does not block the requested fixes. Return P2-51–53 for bounded correction and replay.
