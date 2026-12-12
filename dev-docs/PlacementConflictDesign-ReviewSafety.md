# PlacementConflictDesign — SAFETY-AXIS REVIEW

**Review object:** Draft `dev-docs/PlacementConflictDesign.md` at `07c271e9c0dd8544c41b859b856150e94b61e394`.

**Baseline:** Core `6cc5f0e397f29509735fc304b8f65bd3a2acc45e`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`.

**Date:** 12 December 2026.

**Axis:** Safety, retry interleavings and stranded diagnostics. Independent, adversarial, read-only. Nothing relies on the parallel review. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks. I pre-commit to GO if P2-1 is resolved as specified.

## 0. Evidence base

`git rev-parse` confirmed pins at entry and exit. Core status stayed clean. Inspected committed draft, linked requirements, recovery design, alternatives, descendant checkpoint and fourth reports, runtime and `tests/test_authored_rejection_groups.py:550–810`. Static review only.

## Problem, requirement provenance, and scope

The operator authorized simpler deterministic recovery, a Transactional prototype and 96 replays, then conditional Direct extension and benchmarking. P2-31 and P2-50 substantiate lost diagnostics. Separating reported keys and retry claims addresses both locally. Workspace and member rules permit core, tests and notes only. Compiler, backends, Grip and benchmark infrastructure remain references. No dependency changes or unsupported prerequisites.

## 1. Findings

### [P2-1] Discovery diffs combine a releaser and its waiter

Draft lines 21–25, 45–53 require actual writer revisions. In `src/pyrolyze/runtime/context_state_lcm/`, `render_completion.py:486–497,1227–1229,1305–1318` runs waiters before comparing the whole proposed host. `render_context.py:799–813,842–846` assigns that aggregate diff to the probing boundary. Waiters receive retry claims.

Let A release menu, admitting waiting B proposing menu and status. B competes with child C replacing retained status. The probe attributes status to A. If only A is superseded and a missing route blocks revalidation while B and C remain rejected unchanged, settling A erases their diagnostic.

Require Transactional recovery to distinguish waiter-owned changes during discovery before assigning writers. Regress this sequence in both drains, expecting one outstanding status error, then supersede B instead and check the old dispute clears.

## 2. Invariant analysis

Exact reported keys prevent central errors masking status. Weak references, retirement cleanup and scheduling independence preserve bounded retries.

## 3. Risks and next action

Amend waiter attribution before prototyping. Historical findings and equivalent advertisement remain separate.
