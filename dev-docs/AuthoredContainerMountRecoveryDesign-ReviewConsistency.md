# Authored container mount recovery design — CONSISTENCY-AXIS REVIEW

**Review object:** Pyrolyze `dev-docs/AuthoredContainerMountRecoveryDesign.md` and its link from `AuthoredContainerMountDesign.md` at `97eda4f3a63951c6a867c7f0198ff9e26d98ff71`. Draft amendment for review, 12 December 2026.  
**Baseline:** Pinned worktrees inspected with `git diff`, `rg` and line-numbered file reads.

| Repository | Baseline | Reviewed HEAD |
| --- | --- | --- |
| `pyrolyze` | `ef3311d1a84f5fd459b7d718ade4c650a7e40251` | `97eda4f3a63951c6a867c7f0198ff9e26d98ff71` |
| `pyrolyze-qt6` | `ab1a870327d6d11b474c54d5529a31ac83210598` | `ab1a870327d6d11b474c54d5529a31ac83210598` |
| `pyrolyze-tk` | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` |
| `grip-pyrolyze` | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` |

**Date:** 12 December 2026, Australia/Sydney  
**Axis:** Internal consistency, controlling contracts, runtime boundaries and feasibility of acceptance evidence. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: GO** — no findings. This accepts the design amendment only.

---

## 0. Evidence base

- Verified all four HEADs and empty `git status --porcelain` output at entry and exit. The incremental diff contains the 188-line amendment and five added lines linking it from the base design. The diff from the proposed performance baseline `27681d68b482717246de157cf329bd4ed6ff170f` contains documentation changes only.
- Read the workspace and member instructions, review-loop skill, `dev-docs/README.md`, amendment lines 1–188, requirements lines 34–144 and 312–380, base design lines 28–309 and 329–408, ownership acceptance, round-seven remediation plan and checkpoint, Code report lines 59–134 and State report lines 22–36 and 58–98.
- Traced `src/pyrolyze/runtime/authored_mounts.py:50–105,339–415,493–522`, `direct.py:1970–2051,3115–3255`, `render_state.py:22–71` and `context_state_lcm/{_base.py:81–113,_support.py:716–841,render_context.py:151–160,312–545,render_completion.py:1124–1250,1743–1766}`.
- Checked `src/pyrolyze/backends/mountable_engine.py:1422–1470,1824–1859,1933–1947`, Tk `engine.py:49–74`, Qt `native_host.py:234–264`, `tests/test_authored_mount_capacity_recovery.py`, `docs/user/Runtime_Modes.md:182–196`, `dev-docs/DirectModeDesign.md:14–53`, `dev-docs/QtUpdateLatency.md:9–112` and `scripts/profile_qt_updates.py:206–290,305–430`. No tests, builds or benchmarks ran.

## Problem, requirement provenance, and scope

The operator requested ordered multi-root authored containers, explicit visibility and forwarding, caller-state continuity and parity across both modes. The current directive asks for a focused recovery design and no serious performance regression. Round seven established that a successful parent can lose a queued reset, a new invocation can lack enclosing placement information, and inner rejection can discard known outer claims.

The accepted design's candidate membership and attachment checks already require complete dependent decisions and continued eligibility of independent work. A local exception-handler repair would leave first insertion dependent on accepted roots. A success-only queue repair would leave promotion and rollback paths unaccounted for. A shared read-only placement decision and runtime-owned revision accounting address both gaps using existing host metadata and scheduler identities.

Only Pyrolyze design and review documents are editable here. Runtime, tests, compiler, Qt, Tk, Grip and benchmark tooling remain reference-only. No added dependency, infrastructure change or independent backend verification requirement is established. The proposed 10% investigation trigger is explicitly a working default. The operator supplied no numerical acceptance threshold.

## 2. Invariant analysis

| Attack | Result |
| --- | --- |
| Code P2-1, simultaneous reset | Amendment lines 108–135 require disposition of every admitted revision on successful completion as well as failure. A surviving child at requested revision 3 and committed revision 2 returns to scheduling without incrementing its revision. A handled or retired instance does not receive duplicate work. Lines 145 and 149 require the original effect history and an extra drain. |
| Code P2-2 and State P2-16, first use | Lines 32–56 capture the actual enclosing host, insertion site, selectors and displaced output even with an empty accepted side. Lines 69–95 link competing central or status additions while retaining independent menu and tooltip eligibility. This covers both ordinary and authored replacement sites. |
| Code P2-3 and State P2-17, nested rejection | Lines 58–65 require outer claims before descending into inner validation. A scroll-area overflow therefore retains the proposed status claim and inner diagnostic. The group-box overflow leaves the independent menu eligible. Lines 139–153 incorporate both original reports and the subsequent recovery checks. |
| Compatibility and lifecycle | The amendment preserves engine-defined keyed attachment identity, host-wide geometry checks, accepted projections, one logical owner across multiple outputs, legacy planning diagnostics and existing application-root policy. The fresh Direct attempt at lines 99–101 concerns changed inputs after rollback. It does not require reevaluating the same staged body to discover roles. |
| Supersession and retry | Lines 123–135 distinguish a fresh request from an unchanged failed revision and use committed outcomes after callback faults. The operator's notification clarification remains intact. The equivalent-advertisement deferral stays confined to its identified case. No accepted public clause requires replacement. |
| Performance | The seven offscreen workloads and visible Qt cases have documented fixtures and timing boundaries. Fresh serial processes respect process-wide runtime selection. Comparing each mode against its own baseline avoids treating historical prototype numbers or Edifice as acceptance thresholds. Previously incorrect cases receive separate candidate costs. |

## 3. Risks and next action

The design establishes no measured performance result. The visible Qt profiler currently summarizes samples before emitting JSON (`scripts/profile_qt_updates.py:346–392`). Future evidence collection should retain individual observations alongside those summaries to satisfy amendment lines 166–167. This is a collection detail for the later benchmark exercise and does not block the design.

Record this design verdict in the merged checkpoint. Implementation and performance acceptance remain pending separate authorization and verification.
