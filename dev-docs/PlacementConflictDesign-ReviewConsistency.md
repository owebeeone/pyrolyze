# PlacementConflictDesign — CONSISTENCY-AXIS REVIEW

**Review object:** DRAFT `dev-docs/PlacementConflictDesign.md` at `07c271e9c0dd8544c41b859b856150e94b61e394`

**Baseline:** Pyrolyze `6cc5f0e397f29509735fc304b8f65bd3a2acc45e`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`.

**Date:** 12 December 2026

**Axis:** Consistency with controlling requirements, runtime evidence and prototype gates. Independent, adversarial, read-only. Nothing relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: GO** — zero findings. This verdict covers the design for prototyping only.

---

## 0. Evidence base

`git rev-parse` confirmed all pins at entry and exit. Core `git status --short` was empty both times. `git show --stat HEAD` showed documentation changes only. Read workspace and member instructions, developer index, draft lines 1–87, alternatives, descendant checkpoint and fourth-round reports. Inspected committed runtime and fixture sources with `rg` and `sed`. No tests ran.

## Problem, requirement provenance, and scope

The operator authorized a small amendment, independent review, Transactional prototype and 96 replays, with Direct and benchmarks conditional on correctness and simplification. P2-31 and P2-50 lose a confirmed status error through separate inference mistakes. `AuthoredContainerMountRecoveryDesign.md:86–100,137–163` assigns failure accounting and retry handoff to core. Existing validation and scheduler records support a local correction. Both isolated probes restored their cases. No dependency or infrastructure prerequisite emerged. Core, tests and notes are authorized. Compiler, backends, Grip, Edifice and benchmark infrastructure remain references.

## 2. Invariant analysis

`authored_mounts.py:552–566` retains every failed role while displaying the first. Draft lines 21–35 preserve exclusion while distinguishing delivery. `render_context.py:611–638,818–864` exposes separate writer diffs and inherited claims. Restricting settlement to actual writers preserves withdrawal retries and prevents unrelated parent success from erasing failure.

The five replay rows total 96. Their differing error counts distinguish blocked retries, confirmed conflicts and valid withdrawals despite identical visible outcomes. `direct.py:2276–2320` already validates staged groups and reports failures immediately.

## 3. Risks and next action

Reproduce both failures before implementing the single settlement decision. Verify rediscovered waiter revisions and all five rows. Keep incremental prototype timings separate from the earlier recovery design’s historical baseline. Prior unrelated findings and equivalent-advertisement deferral remain unchanged.
