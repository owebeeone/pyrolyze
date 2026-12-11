# Authored container mount recovery design — SAFETY-AXIS REVIEW

**Review object:** `dev-docs/AuthoredContainerMountRecoveryDesign.md` and its link in `AuthoredContainerMountDesign.md` at `656513957e906868e09f28bc69cbeb5e0bd64667`, revised draft, 12 December 2026.  
**Baseline:** Pyrolyze `97eda4f3a63951c6a867c7f0198ff9e26d98ff71`. Unchanged references were `pyrolyze-qt6` at `ab1a870327d6d11b474c54d5529a31ac83210598`, `pyrolyze-tk` at `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` and `grip-pyrolyze` at `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Inspected with `git show HEAD:` and `git diff`.  
**Date:** 12 December 2026, Australia/Sydney  
**Axis:** Safety of failed placement groups, successor delivery and bounded retry. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: GO** — Safety P2-1 is closed at design level. No new findings.

---

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Safety P2-1 | Retain failed placement dependencies through deferred notification delivery and reconsider the changed proposal together. | Retraced both queue orders. A and B both request status. Rejection preserves A’s central label and B’s menu. When B’s deferred central request arrives, lines 139–157 require unchanged A to join B before either refresh can run. Together A takes status and B takes central. A second conflicting status request instead gets one more rejection and then stops under lines 159–163. | Closed for design |

## Changed-range analysis

The range adds the two prior reports and remediation plan and revises the recovery amendment. Lines 125–126 separate ordinary body failures from placement rejection. Lines 137–170 define the retry decision and lines 184–190 specify the closure checks. The main design link is unchanged. No change falls outside the disposition. No new architectural root cause emerged.

## 0. Evidence base

- All four `git rev-parse HEAD` results matched the requested pins at entry and exit. Every `git status --porcelain` was empty. The design-only `git diff --check` passed.
- Read the prior Safety report, remediation plan and revised amendment in full. Rechecked `AuthoredContainerMountDesign.md` lines 165–231, `AuthoredContainerMountRequirements.md` lines 70–114 and `docs/user/Runtime_Modes.md` lines 182–192 against the unchanged ownership and round 7 evidence reviewed in round one.
- Rechecked held setter release in `src/pyrolyze/runtime/render_state.py` lines 22–71 and deferred queue promotion in `src/pyrolyze/runtime/context_state_lcm/_support.py` lines 800–841. These were design traces. No tests or builds ran.

## Problem, requirement provenance, and scope

The operator requires Pyrolyze to deliver a valid current layout after supersession in both modes, preserve caller state and avoid serious performance regressions. Round 7 exposed lost covered work and missing outer placements. The first draft also allowed a fresh sibling revision to run alone against a stale conflicting placement. Retrying only the notified sibling cannot complete that exchange. Retaining scheduling information through the handoff addresses the failure within the existing core scheduling boundary.

Only Pyrolyze design and review documents changed. Core code, tests, compiler, tooling, Qt, Tk and Grip remain references. No external prerequisite, scope expansion or additional backend guarantee is needed.

## 2. Invariant analysis

- The revised rule compares attempted revisions after held changes and deferred requests are released. An already queued refresh cannot overtake the handoff. Input incorporated before validation can skip the intermediate rejection.
- A failed successor gets one report. Without genuinely newer input the group remains unscheduled. Unrelated work cannot restart it. Overlapping requests merge once, and membership is checked again against the accepted layout. Retired instances and committed work cannot be replayed as unresolved participants.
- Only scheduling information survives rollback. Discarded frames and tentative resources follow normal cleanup. Covered resets, independent menu recovery, complete attachment validation, staged Direct body reuse and ordinary body-failure behavior retain their prior protections.

## 3. Risks and next action

Posted delivery, effect counts and costs under large overlapping groups still require implementation evidence. The proposed 10% investigation trigger remains a working default. No performance result follows from this review.

Accept the revised recovery design on the Safety axis and carry the posted valid and invalid successor checks into implementation verification.
