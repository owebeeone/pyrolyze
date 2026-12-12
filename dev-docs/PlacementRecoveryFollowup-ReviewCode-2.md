# Placement recovery follow-up — CODE-AXIS REVIEW 2

**Review object:** Pyrolyze `381090af70f640e403082514d215d0724b56dbed`, `dev-docs/PlacementRecoveryFollowup-RemPlan.md`.

**Baseline:** Core `5222a134770b19bdeb4360196784d83b90d74fe3`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`.

**Date:** 12 December 2026, Sydney

**Axis:** Code and compatibility. Independent, adversarial, read-only. Nothing relies on the parallel review. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks.

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| P2-32 | Follow retained subscribers | Both orders and positions excluded competing status, allowed menu and delivered repair effects `[0,2]` | Closed |
| P2-33 | Traverse constant override | Both orders and positions protected rows zero and one while allowing three | Original closed |

## Changed-range analysis

The diff extends provider traversal, separates candidate reads from revisions and recurses through unchanged overrides. P2-34 continues incomplete selector capture. No new architectural cause identified.

## 0. Evidence base

All pins matched before and after. Read the remediation plan and changed runtime and tests. Focused offscreen pytest passed 28 cases.

## Problem, requirement provenance, and scope

The operator requested deterministic core recovery. Recovery design lines 30–96 require effective selectors and complete placement groups. Core, tests and notes remain authorized. No external prerequisite arose.

## 1. Findings

### [P2-34] Unchanged outer directive hides a moved inner selector

`src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:248–265` skips an unchanged directive’s descendants. In `tests/test_authored_placement_plan.py:448`, replace `app_context_override[KEY](1)` with `mount(Qt.mounts.widget(row=4, column=0, rowSpan=1, columnSpan=1))`. All four Transactional row-one variants installed the competitor and ran `[0,1]`. Recurse through stable directives while preserving effective selectors and independent ownership. Regress both orders and positions.

## 2. Invariant analysis

Disabling the missing request correctly rejected duplicate capacity in all four controls. Direct passed all eight variants. Transactional allowed row three.

## 3. Risks and next action

Correct P2-34 locally and repeat both nested scope controls.
