# Placement recovery follow-up — STATE-AXIS REVIEW 3

**Review object:** Pyrolyze `a87cf42f75a5ecedfe51a490e75a46611560c561`, `dev-docs/PlacementRecoveryFollowup-RemPlan-2.md`.

**Baseline:** Core `381090af70f640e403082514d215d0724b56dbed`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`.

**Date:** 12 December 2026.

**Axis:** State, selector ownership and rollback. Independent, adversarial, read-only. Nothing relies on the parallel review. Filed verbatim by the lane owner.

**Verdict: GO** — no open State findings.

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| P2-51 | Separate candidate reads from revisions | Queued retirement and remount passed both orders | Closed |
| P2-52 | Follow transparent overrides | Original proxy and wrapped reader passed both positions and orders | Closed |
| P2-53 | Include retained Direct readers | Wrapper exclusion, menu and repair passed | Closed |
| Code P2-34 | Preserve nested selectors | All eight Transactional directive cases passed | Verified |

## Changed-range analysis

`src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:234–294` traverses retained directive and override scopes, preserving the enclosing selector around newly collected contributions. Independent calls and native boundaries remain separate. No new architectural root identified.

## 0. Evidence base

Clean pins matched at entry and exit. Inspected the committed diff. Offscreen pytest passed 34 targeted cases in `tests/test_authored_placement_plan.py`. Twelve additional in-memory variants passed.

## Problem, requirement provenance, and scope

The operator requested deterministic placement ownership and recovery. The recovery design requires protecting proposed and accepted destinations while admitting independent changes. This localized core correction addresses the omission within authorization. Backends, compiler, Grip and infrastructure remain references.

## 2. Invariant analysis

With an additional transparent override between directives, row one remained protected and row four available. Extra drains preserved the original widget and expected effects. The enclosing directive did not acquire the inner writer’s destination.

## 3. Risks and next action

The separately recorded Direct `None` behavior remains outside this correction. Merge this State verdict with the remaining acceptance evidence.
