# PlacementConflictDesign — CONSISTENCY-AXIS REVIEW 2

**Review object:** Revised DRAFT `dev-docs/PlacementConflictDesign.md` at `c9b17e9c954265246e49fbc65de7faad714a6d22`

**Baseline:** Prior draft `07c271e9c0dd8544c41b859b856150e94b61e394`, core `6cc5f0e397f29509735fc304b8f65bd3a2acc45e`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`.

**Date:** 12 December 2026

**Axis:** Consistency. Independent, adversarial, read-only. Nothing relies on the parallel verdict. Filed verbatim by the lane owner.

**Verdict: GO** — zero findings. Design approval for prototyping only.

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Consistency | No prior findings | Original diagnostic and replay requirements remain intact | GO |
| Safety P2-1 | Separate awakened waiter contributions | Retraced A/B/C against revised lines 39–55 | Consistent on this axis |

## Changed-range analysis

The draft adds waiter attribution before rollback, a fallback for unavailable ownership, and both supersession controls. It permits inspection of disputed groups with waiters while retaining the full-tree and ordinary-row traversal restrictions. No new architectural root cause identified.

## 0. Evidence base

`git rev-parse` confirmed all pins at entry and exit. Core status was clean. Read the remediation plan, `git diff 07c271e..HEAD -- dev-docs/PlacementConflictDesign.md`, revised draft and relevant scheduler paths. No tests ran.

## Problem, requirement provenance, and scope

The operator authorized simpler deterministic reporting, prototype and replay evidence within core, tests and notes. `render_completion.py:1186–1229,1305–1324` shows why aggregate diffs alone cannot distinguish the releaser from a rediscovered writer. Existing staged output and admitted revisions support localized attribution. No dependency changes or new prerequisite arose. Workspace boundaries and reference-only components remain unchanged.

## 2. Invariant analysis

B and C own status. A remains eligible for the joint retry under `AuthoredContainerMountRecoveryDesign.md:137–163`. A’s supersession leaves one diagnostic when revalidation is blocked. B’s supersession retires the old dispute. Both outcomes agree with revised lines 69–80.

## 3. Risks and next action

Prototype both supersession controls alongside the 96 replays. Verify attribution before rollback without extra component execution or ordinary-row traversal. Prior unrelated findings remain separate.
