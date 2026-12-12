# Placement recovery follow-up — STATE-AXIS REVIEW 2

**Review object:** Pyrolyze `381090af70f640e403082514d215d0724b56dbed`, `dev-docs/PlacementRecoveryFollowup-RemPlan.md`.

**Baseline:** Core `5222a134770b19bdeb4360196784d83b90d74fe3`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`.

**Date:** 12 December 2026.

**Axis:** State, rollback, notification ordering and retry legality. Independent, adversarial, read-only. Nothing relies on the parallel review. Filed verbatim by the lane owner.

**Verdict: GO** — all three State findings closed. No new findings.

---

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| P2-51 | Separate candidate reads from revisions | Both original setter orders removed the queued reader without error. Remount succeeded. | Closed |
| P2-52 | Follow transparent parent streams | Original unwrapped proxy passed both positions and orders. | Closed |
| P2-53 | Include retained Direct readers | Original bridge passed both positions and orders, including repair. | Closed |

## Changed-range analysis

Inspected the committed correction. Numeric revisions, provider dependency traversal and adjacent directive collection changed within the dispositions. No new architectural root identified.

## 0. Evidence base

Clean pins matched at entry and exit. Offscreen pytest passed 26 cases in `tests/test_authored_placement_plan.py` selected by `retained_wrapper_forwards or transactional_retire`. Independently replayed original probes in memory.

## Problem, requirement provenance, and scope

The operator requested deterministic recovery and diagnostic corrections. The recovery design requires preserving competing placements, independent updates and queued revisions. Local runtime fixes, tests and records address these failures within authorization. Compiler, backend, Grip and infrastructure changes remain unnecessary.

## 2. Invariant analysis

`context_state_lcm/render_completion.py:1154–1171,1318–1322` clears temporary marks after rollback. Two transparent proxies forwarded changes. Concrete shadowing admitted the independent status in both orders. A mid-render notification reached its latest value before retirement. Rejected readers delivered no effect and valid repair delivered `[0,2]`.

## 3. Risks and next action

The separately recorded Direct `None` behavior remains outside this correction. Merge the State verdict with the remaining acceptance evidence.
