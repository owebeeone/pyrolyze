# Direct Mode Design — SAFETY-AXIS REVIEW, REVISION 3

**Review object:** `dev-docs/DirectModeDesign.md` and its developer README entry at PyRolyze `63f8e2a01f7fc709c3c384cb9aeb1751befddbc5`, compared with `b2edc925612d9c12c55ce03ad8d72ac94e71e689`.  
**Date:** 2026-12-09  
**Axis:** Safety. Independent, read-only closure review by the original reviewer. No current-round evidence from the parallel axis was used.

**Verdict: NO-GO** — The four prior Safety blockers and the benchmark provenance finding close. One bounded P2 remains in revision 3’s new top-level remount route. I pre-commit to GO on a focused revision that resolves P2-10 as specified.

## Prior-finding closure

| Finding | Disposition | Static retrace |
| --- | --- | --- |
| P2-1 · Foreign callback can borrow the active frame | **Closed** | Root A pumps Qt with active key, mount, and override scopes. An application-owned timer callback calling the public component wrapper gets `CallFromNonPyrolyzeContext`. Only transformed calls pass A’s explicit frame. A nested `mount_root(B)` allocates B’s frame without modifying A’s, including when B raises. `dev-docs/DirectModeDesign.md:125–134, 166–181` and `src/pyrolyze/compiler/kernels/v3_14/rewrite.py:500–523`. |
| P2-2 · Retired subscription can still schedule work | **Closed** | GRIP can snapshot S1 before unsubscribe and deliver later. The rebind deactivates S1 before unsubscribe and selects S2 in the same live fiber. S1’s queued delivery fails the entry checks. S2 passes and schedules normally. The active-operation and deferred-close rules remain in place. `dev-docs/DirectModeDesign.md:209–226` and `grip-py` `src/grip_core/core/drip.py:113–127`. |
| P2-5 · Child-only remount misses a clean parent | **Closed for the prior counterexample** | Changing a `CQBoxLayout` direction in an independently dirty child finds its nearest native parent and sends the Qt adapter both the old and replacement mount states. Qt releases the installed layout, attaches the new layout, and the Direct route then delivers replacement `on_mount` and drains deferred disposal. The Qt disposer skips an object the adapter has already deleted. The new top-level branch has a separate closure defect, P2-10. `dev-docs/DirectModeDesign.md:183–207`, `src/pyrolyze/backends/mountable_engine.py:418–455`, and `pyrolyze-qt6` `src/pyrolyze_qt6/engine.py:89–118, 469–532`. |
| P2-7 · Failure between raw construction and node return | **Closed** | The creation helper takes ownership immediately after raw construction. When the second event connector raises, the local guard clears event bookkeeping and disposes the raw object. The outer journal never receives a completed node for it and can still retire other completed siblings and subscriptions. `dev-docs/DirectModeDesign.md:245–258` and `src/pyrolyze/backends/mountable_engine.py:488–517, 696–735, 1427–1441`. |
| P3-1 · Unsupported benchmark attribution | **Closed** | All 21 timing cells and seven rounded ratios match the saved cohort. The revised text labels exact revisions, worktree state, package versions, and the source of the sparse timing difference as unverified by the artifact. It identifies the imported plain-list timing helper and treats production parity as a hypothesis. `dev-docs/DirectModeDesign.md:13–38` and `scratch/direct-mode-probe/run_probe.py:45–96, 101–113, 142–185, 201–224`. |

## 0. Evidence base

PyRolyze HEAD matched `63f8e2a01f7fc709c3c384cb9aeb1751befddbc5` and `git status --porcelain` was empty before and after review. I read the pinned previous Safety report, workspace and member instructions, revised design, developer README, and the changed range for the two authored documents. I used pinned `git show` and `git grep` to retrace the cited code. The following reference objects resolved at both checks.

| Reference | Commit |
| --- | --- |
| `pyrolyze-qt6` | `7a71971e1670cb9c2f9fec541a3776000c3a5c93` |
| `pyrolyze-tk` | `e2ff461401cc4afb1bb726c7d344fc4cc6511c24` |
| `pyrolyze-dearpygui` | `ee8b607dc453fc066e2c3101e65fa9b68be852eb` |
| `grip-pyrolyze` | `d4bd9838487e03fc90073eef7098787db7c99808` |
| `grip-py` | `aa3a9e29c0eaa2c3b2482f337ef112d7cbdfccc2` |
| `yidl-lifecycle` | `e247dc9561c9480d6ef1d28079fd394f1659f515` |

The SHA-256 values for `scratch/direct-mode-probe/direct_runtime.py`, `probe_views.py`, `run_probe.py`, and `results.json` matched the supplied hashes at both checks. A read-only Python calculation verified the table against `results.json`. The runtime cases are static source traces. No files were changed and no tests, builds, or benchmarks were run.

## Problem, requirement provenance, and scope

The operator authorized a focused design iteration for faster sparse and bulk rendering while preserving existing behavior. The proposal, developer README, and review evidence are the deliverables. Runtime and member repositories, rollout, and the scratch benchmark remain reference-only. The saved offscreen measurements motivate investigation. Production performance and backend behavior remain future verification work.

Revision 3 specifies explicit invocation scope, subscription fencing, native-parent synchronization, and cleanup ownership at acquisition. It also gives `QtRoot` a distinct Direct flush route. The remaining defect concerns that changed route and can be corrected using the existing Qt host presentation operation. It introduces no new architectural root or dependency prerequisite.

## 1. Remaining finding

### [P2-10] A shown Qt window disappears on a top-level Direct remount

**Location:** `dev-docs/DirectModeDesign.md:85–91, 189–202`. **Classification:** New bounded host integration finding in the revised remount path.

The Qt host owns keeping a shown window visible across root replacement. Show a root through the existing host entry point, then trigger a root-kind remount, for example from `QWidget` to `QMainWindow` with ordinary visibility defaults. The Direct flush skips `reconcile_window_content`. Its replacement callback updates `root_node` and `root_widget`, after which disposal hides the old window. Neither assigning the new widget nor restoring native parent placement shows the replacement top-level window. The pinned Transactional route explicitly shows the replacement and its attached chrome when `host._shown` is true. `pyrolyze-qt6` `src/pyrolyze_qt6/native_host.py:29–35, 69–104` and `src/pyrolyze_qt6/engine.py:432–462, 515–532`.

**Correction and closure:** Specify that the Qt host reapplies its shown state and attached chrome when the Direct replacement is published. The draft trace should show that a previously shown root stays visible and an unshown root stays unshown. Carry both cases into the existing Qt remount gate.

## 2. Invariant analysis

The original child-only remount now reaches its native parent without relying on a parent component rerender. The top-level case has no native parent, so the adapter callback must preserve host presentation as well as the node reference. The existing Qt host already supplies that operation.

The foreign callback, retired subscription, and partial event-registration sequences now reach explicit ownership checks or cleanup. Their closure is at the design level. The implementation gates in the draft remain responsible for executing those cases.

## 3. Risks and next action

Correct the top-level Qt presentation handoff in the draft and retrace P2-10. No runtime or backend change is needed to close this documentation review.