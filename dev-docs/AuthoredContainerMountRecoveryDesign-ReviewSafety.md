# Authored container mount recovery design — SAFETY-AXIS REVIEW

**Review object:** `dev-docs/AuthoredContainerMountRecoveryDesign.md` and its link in `AuthoredContainerMountDesign.md` at `97eda4f3a63951c6a867c7f0198ff9e26d98ff71`, draft for review, 12 December 2026.  
**Baseline:** Pyrolyze `ef3311d1a84f5fd459b7d718ade4c650a7e40251` through the reviewed revision. Unchanged references were `pyrolyze-qt6` at `ab1a870327d6d11b474c54d5529a31ac83210598`, `pyrolyze-tk` at `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` and `grip-pyrolyze` at `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Sources read with `git show HEAD:`, `git diff` and line-numbered inspection.  
**Date:** 12 December 2026, Australia/Sydney  
**Axis:** Safety of rejection, retry, publication, lifetime and performance. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 finding blocks. I pre-commit to GO on a revision that resolves P2-1 as specified.

---

## 0. Evidence base

- All four `git rev-parse HEAD` results matched the pins at entry and exit. All four `git status --porcelain` outputs were empty both times. The incremental diff contained only the 188-line amendment and five-line link. `git diff --stat 27681d68b482717246de157cf329bd4ed6ff170f..HEAD -- src tests` was empty.
- Read workspace and member instructions, the review-loop skill, `dev-docs/README.md`, the amendment in full, `AuthoredContainerMountRequirements.md` lines 26–138 and acceptance scenarios, `AuthoredContainerMountDesign.md` lines 28–309, the ownership checkpoint, round 7 remediation plan, checkpoint and linked Code and State reports.
- Inspected `docs/user/Runtime_Modes.md` lines 182–196 and `tests/test_authored_container_native_boundaries.py` lines 107–229 and 381–493. Under `src/pyrolyze/`, inspected `hooks.py` lines 40–64, `runtime/render_state.py` lines 22–71, `runtime/direct.py` lines 1784–1800 and 1930–2221, `runtime/authored_mounts.py` lines 339–383 and 602–617, and `backends/mountable_engine.py` lines 1422–1439. Under `runtime/context_state_lcm/`, inspected `_base.py` lines 81–113, `_support.py` lines 730–842 and `render_context.py` lines 312–508.
- These are design traces against pinned reference behavior. No tests or builds ran.

## Problem, requirement provenance, and scope

The operator requires ordered multi-root placement, explicit visibility and forwarding, caller-state continuity and parity across both runtimes. A notification during preparation may supersede earlier input. Pyrolyze must deliver the refresh and apply the valid current layout. The operator also requires no serious performance regression.

Round 7 demonstrated a lost covered reset, missing proposed roles on first introduction and lost enclosing roles after inner capacity failure. A success-only queue check would leave failure exits exposed. Adding role information only to individual exception paths would still depend on which validation failed first. Recording placement before validation and reconciling admitted revisions at completion address both problems locally. Existing engine facts and the successful Transactional inner-capacity control support that approach.

Only Pyrolyze design and review documents are editable. Core implementation, tests, compiler, Qt, Tk, Grip and benchmark tooling are references. No external prerequisite or unauthorized expansion emerged. P2-1 concerns the two core schedulers’ existing delivery obligation. The equivalent-advertisement deferral remains separate.

## 1. Findings

### [P2-1] A successor to one member can strand the other half of a rejected exchange

**Location and invariant.** `AuthoredContainerMountRecoveryDesign.md` lines 110–135, especially the rejection disposition at line 125 and record release at line 134. Both schedulers own delivery of the latest valid proposal under `AuthoredContainerMountDesign.md` lines 172–194 and the operator’s notification clarification.

**Sequence.** Use two independently scheduled sibling owners under a retained Qt main window. A owns an authored central label. B owns a menu. Queue A moving to the status role and B also moving to the status role. During preparation, B issues a one-shot setter superseding its status request with a central label. The admitted input hold can defer this setter until rollback finishes, as shown in `runtime/render_state.py` lines 44–71.

1. The two status claims fail together. Both old widgets remain.
2. Under the existing per-boundary retry policy, A stays dirty and unscheduled. Only B has a fresh revision. The reference scheduler compares each boundary with its own failed revision in `render_context.py` lines 343–349 and 446–457.
3. Preparing B alone against accepted A now fails central capacity. Neither owner has another notification. The current proposal of A at status and B at central is valid, yet neither change reaches the window.

The table permits both original revisions to receive terminal rejection dispositions. “Preserve grouping” for requeued work does not say when an unchanged, suppressed member must rejoin a fresh successor after the input hold releases. The sequence loses a valid final exchange even though B’s notification was delivered.

**Correction.** Define suppression for an unchanged failed placement proposal. When a successor arrives during preparation or cleanup, carry or reconstruct the still-installed, unhandled dependencies needed to reconsider that proposal with the successor. Account for held notifications before discarding the information needed for that decision. Preserve ordinary body-failure behavior, retirement and suppression of repeated unchanged failures.

**Closure test.** Trace the sequence in the amendment and require a posted regression in both modes and setter orders. After one duplicate-status rejection, require A at status and B at central, one effect for each accepted change, no rejected effects and no further work on an extra drain. Repeat with an invalid successor and require bounded reporting without a retry loop.

## 2. Invariant analysis

- **Covered reset.** Lines 110–130 distinguish committed handling, retirement and outstanding work. A successful parent cannot consume an untouched menu reset. An already handled child avoids duplicate delivery, and a replacement cannot inherit the old instance’s request.
- **First introduction and inner overflow.** Lines 32–65 capture the enclosing host, ordered insertion, inherited selectors and displaced content before nested validation. This supplies the outer status or central claim even with no accepted invocation roots or an earlier scroll-area error. Lines 69–95 withhold competitors while allowing a disjoint menu and tooltip.
- **Overlapping moves.** Both ends of a move, all outputs of one revision and transitive conflicts stay together. Restoration requires complete revalidation before writes. Keyed attachments, Tk geometry and application-root policy remain part of that check. Legacy hosts retain the existing missing-capability diagnostic.
- **Lifetime and commit.** Lines 97–106 and 128–135 preserve staged Direct bodies, fresh attempts for changed inputs, committed outcomes after callback errors and existing native-fault handling. The accepted ownership design still governs one logical cleanup across split outputs.

## 3. Risks and next action

The affected-work indexes and clean-projection reuse address the principal fast-path risk. The proposed 10% investigation trigger leaves visible responsiveness and smaller harmful regressions in scope. The document makes no measured performance claim. Repeated recovery preparation and large overlapping groups remain implementation risks.

Amend the failed-group successor rule and add the P2-1 trace to the implementation checks, then return the revised document for focused review.
