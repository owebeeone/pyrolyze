# Placement recovery follow-up — CODE-AXIS REVIEW

**Review object:** Pyrolyze `5222a134770b19bdeb4360196784d83b90d74fe3`, implementation brief `dev-docs/PlacementRecoveryFollowup.md`.

**Baseline:** Core `6cc5f0e397f29509735fc304b8f65bd3a2acc45e`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read pinned worktrees and `git diff`.

**Date:** 12 December 2026, Sydney

**Axis:** Code, interfaces, call paths and compatibility. Independent, adversarial, read-only. Nothing relies on the parallel review. Filed verbatim by the lane owner.

**Verdict: NO-GO** — two P2 findings block acceptance.

---

## Prior-finding closure table

Replacement reviewer replayed the originals.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| P2-31 | Match reported key | Seven errors including three central and one status through repair, both drains | Closed |
| P2-9 | Traverse retained helper | Both setter orders, valid, invalid and absent successors preserved expected widgets and effects | Closed |
| P2-10 | Protect both grid positions | Both emission and setter orders excluded row one and allowed three | Original closed |
| P2-11 | Inspect caller blocks | Both declaration orders reported both errors, isolated errors and successful reset | Closed |

## Changed-range analysis

Core separates diagnostic writers from retries and extends retained preparation and placement capture. Both findings continue incomplete adjacent placement capture. No new architectural root cause identified.

## 0. Evidence base

Pins matched at entry and exit. Read requirements §§ Author-visible Behavior and Compatibility, recovery design lines 30–136, diagnostic amendment and prior reports. Offscreen in-memory replay passed all 96 table cases. Focused pytest passed 16 diagnostic, writer and missing-planner checks. Stopped a redundant broader run after 132 passes.

## Problem, requirement provenance, and scope

The operator requested deterministic ownership, two lost diagnostics and six earlier corrections. Core owns atomic rejection and independent success. Localized traversal can preserve these guarantees without rejecting the entire host. Runtime, tests and notes stayed authorized. Compiler, toolkits and Grip remain references. No infrastructure prerequisite arose.

## 1. Findings

### [P2-32] Direct overlooks subscribers behind retained helpers

`src/pyrolyze/runtime/direct.py:3004–3023,3057,3177–3181` checks only the immediate component’s subscriptions. In `tests/test_authored_placement_plan.py`’s provider fixture, rename `adjacent(control)`’s definition to `inner(control)` and add a decorated `adjacent(control)` calling only `inner(control)`. All four competing Direct variants installed a status bar and ran effects `[0,1]`. Transactional and independent menu controls passed. Carry descendant provider contributions through retained wrappers before skipping or attributing calls. Regress both orders, positions, menu and recovery.

### [P2-33] Transactional loses a moved selector under a constant override

`src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:248–265` skips an unchanged override’s entire contribution. In the same file’s grid test, wrap only the moving label’s `with mount(...)` block in `with app_context_override[KEY](1):` using a fresh `AppContextKey`. All four Transactional row-one variants installed the competitor and ran `[0,1]`. Passing `move` instead restored exclusion. Inspect nested owner-driven selectors through unchanged scopes without absorbing independent child work. Regress both orders and positions, preserving row zero and allowing row three.

## 2. Invariant analysis

A second retained intermediate and combining the intermediate with an invalid menu preserved exchange outcomes. Direct passed the constant-scope grid controls. Both modes preserved independent menu delivery through the added helper.

## 3. Risks and next action

Correct both placement omissions together and replay the original and nested cases. Performance remains separately assessed.
