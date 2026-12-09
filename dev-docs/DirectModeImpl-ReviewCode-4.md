# Direct Mode Implementation — CODE-AXIS RE-VERDICT, ROUND 4 (after the third and final remediation round)

**Review object:**
- **Committed bases (unchanged):** pyrolyze 7424f35, pyrolyze-qt6 8fec5ce, pyrolyze-tk fdb274f and pyrolyze-dearpygui 00a573e.
- **On top of the bases:** the uncommitted remediation patch, read from the frozen snapshot `S4=<scratchpad>/review-snapshot-r4`.
- **Previous object:** `review-snapshot-r3`, filed as `pyrolyze/dev-docs/DirectModeImpl-ReviewCode-3.md`.

**Baseline:**
- **Integrity:** the MANIFEST check prescribed by the coordinator printed nothing (rc=0) at the start and again at the end of the review.
- **Changes since r3:** found by `diff -rq` of the r3 and r4 trees, then `diff -u` of every changed file.
- **How code was run:**
  - Interpreter: `<workspace>/pyrolyze/.venv/bin/python`.
  - `PYTHONPATH=$S4/pyrolyze/src:$S4/pyrolyze-qt6/src:$S4/pyrolyze-tk/src:$S4/pyrolyze-dearpygui/src`, plus the scratch directory, with `QT_QPA_PLATFORM=offscreen` and `-p no:cacheprovider`.
  - Imports were confirmed to resolve under `$S4`.
- **Scripts:** in `<scratchpad>/review-code-r3/`. They were repointed to `$S4` through `env4.sh` and `run_suites4.sh`; their logs are the `r4*.log` files. New this round: `a5_new_container_fault.py`, `a6_dpg_failing_chain.py` and `p6_rearm_chain.py`.

**Date:** 2026-12-09
**Axis:** Code. This is the same round-3 Code reviewer, with context intact. The review is independent, adversarial and read-only. The merged plan `DirectModeImpl-RemPlan-3.md` was used as an input. I did not read the other axis's round-4 report.

**Verdict: GO** — 0 P0, 0 P1, 0 P2 open. Open P3s: P3-1, P3-2 and P3-3 (`RETAIN_EFFECTIVE` part), which are accepted deferrals, and one new P3-7. P3-4, P3-5 and P3-6 are closed. No NEW ARCHITECTURAL root cause was found.

---

## Prior-finding closure table

"Verified" means my ORIGINAL round-3 reproduction, re-run unchanged on `$S4`.

| ID | Disposition claimed | Verified on corrected tree | Status |
|---|---|---|---|
| P2-1 (R18) | Effects are due against their last run (`has_run`, `ran_deps`) | `p4_effect_lost_on_rerender.py`: SAME. Direct `set_n(1)` now gives `["cleanup n=0","eff n=1"]` and `set_n(2)` gives `["cleanup n=1","eff n=2"]`. `p5_mount_effect_lost.py`: SAME (`kid mounted` / `kid unmounted`). New paired test `test_paired_effect_runs_when_component_renders_again_in_the_same_flush` covers both. | **Closed** |
| P2-2 (R19) | Replacement built before the old subtree's `on_unmount`. Held `on_mount` fires if `after_swap` raises. `direct_release_unmounted` and `_unfired_nodes` handle nodes whose `on_mount` never fired. | `a1 ctor`: `mount 1 / unmount 1`, disposed once, `event_nodes: 0`. `a2` Direct `ctor`: no double unmount (each object 1/1), disposed once. `a2` Direct `child`: no unmount without a mount, every object paired, disposed once. Transactional `a2` output is byte-identical to r3, so the shared Transactional path is untouched as claimed. Extra probe `a5` (a new container faults before its own `on_mount`): `unpaired: []`, disposed once, `event_nodes: 0`, `unfired left: 0`. Test: `test_native_fault_in_remount_or_new_subtree_keeps_lifecycle_paired`. | **Closed** |
| P3-1 | Deferred | `current_generation_id` is still absent. It is documented as a known issue. | Open (accepted deferral) |
| P3-2 | Deferred | There are still no trace records. Documented. | Open (accepted deferral) |
| P3-3 (`RETAIN_EFFECTIVE`) | Not done (optional) | No pinning test exists. The skip is unchanged at `mountable_engine.py:872-873`. The r3 mutation result stands. | Open (P3) |
| P3-4 (R21) | DearPyGui queues flushes while mounting; `mount_root` drains after publishing | `a4 fail`: in both modes `mount_root returned; closed = False`, label `Win 0` (old UI kept, error logged by `drain`). `a4 ok`: `Win 1` in both modes. | **Closed** |
| P3-5 | Document the DearPyGui frame-loop requirement | The `mount_root` docstring (`pyrolyze-dearpygui native_host.py`) and `docs/user/Runtime_Modes.md` now say to use `host.run()` or `run_frame_callbacks()` each frame, and that `start_dearpygui()` never applies queued updates. | **Closed** |
| P3-6 | Resolve the mode before allocating a host | `a3_invalid_env_qt.py` with `PYROLYZE_RUNTIME_MODE=Direct` gives `ValueError`, and `QApplication exists: False` (in r3 it was `True`). DearPyGui resolves the mode first too (`direct = is_direct_mode()` before `create_host`). Tests: `test_qt_invalid_runtime_mode_allocates_no_host` and `test_dearpygui_invalid_runtime_mode_allocates_no_host`. | **Closed** |

**No regression of round-1/2 closures:**
- The prior reproductions were re-run on `$S4` with unchanged results: `r1` (disposed `A`, `P`; 0 event nodes), `r2` (no orphans), `r4b` (mount guard), `r10` (both orders retire and report), `r12` (`seen=5`), `r7` (`in-container:dark`), `r8` (`c1:5` kept across remount) and `r9` (`n=0`).
- The paired probes `p1`, `p2` and `p3` are SAME.

## Changed-range analysis

**Files changed since r3:**
- `pyrolyze`: `runtime/direct.py`, `backends/mountable_engine.py`, `docs/user/Runtime_Modes.md`, and the tests `test_direct_mode_failures.py` and `test_direct_mode_parity.py`.
- `pyrolyze-qt6`: `native_host.py` and `test_direct_mode_qt.py`.
- `pyrolyze-dearpygui`: `native_host.py` and `test_direct_mode_dearpygui.py`.
- `pyrolyze-tk`: unchanged.
- New dev-docs: the round-3 reports and RemPlan-3.

**Mapping to dispositions:** every hunk maps to R18–R22, P3-5 or P3-6. Nothing outside the dispositions was found.

**R18 (`direct.py` `_EffectEntry`, effect staging, `_run_pending_effects`):**
- `needs_run = deps is None or not old.has_run or old.ran_deps is None or values_changed(old.ran_deps, deps)`.
- `has_run` and `ran_deps` carry forward and are set when the effect runs.
- Cleanup ownership stays single: the cleanup is copied forward, and the old entry is replaced at commit.
- A→B→A within one flush now correctly runs nothing, because the net deps are unchanged.

**R19 (`mountable_engine.direct_remount_node`, new `direct_release_unmounted`; `direct.py` `_unfired_nodes`, `_fire_on_mount`, `_release_native`):**
- **Ordering change on the Direct success path:** the replacement is now constructed before the old subtree's `on_unmount`. Handler order is then old `on_unmount` → swap → `after_swap` → replacement `on_mount`. I find this acceptable: pairing per object is preserved, and Transactional `_remount_node` is unchanged.
- **`_unfired_nodes`:** keyed by `id(node)`, holds the node itself, and checks identity (`get(id) is node`). It is cleared on teardown and on a failed mount. Stale entries are possible only on fault paths and cannot be misattributed.
- **Residual edge, not reproduced (a hypothesis):** if `_capture_placement`/`_replace_node_mountable` itself raised after the replacement was created, the replacement node would be registered but owned by no fiber. This would need a faulting placement hook, and I could not find one in the three backends.

**R20 (other axis): read, not judged in depth.**
- Retained-subscription `last_value` and `read_providers` are now staged and committed with the body.
- `p1`, `p2` and the State-axis paired test pass.

**R21 (`direct.py` `run_pending_invalidations` / `_flush_pass`; DearPyGui `DpgRoot._mounting` and `mount_root` drain):**
- **Classification:**
  - Only `_NativeFault`, or an error raised by deferred native disposal, retires the root.
  - Any other exception escaping the render pass is reported without retiring (`unexpected`). Test: `test_non_native_error_escaping_the_render_pass_does_not_retire`.
  - My r3 audit found no non-native escape route, so this only changes behaviour in a hypothetical case. It narrows retirement, which matches the RemPlan text.
- **Drafter-disclosed deviation (re-armed chains run within one flush call on Qt and Tk):**
  - I judged it against Transactional with `p6_rearm_chain.py`, a 50-step effect→setState chain followed by a single `run_pending_invalidations()` call.
  - Both modes finish at `n:50` with 0 posts left. Transactional already runs the whole chain in one call.
  - The deviation therefore restores parity, and I accept it.
  - An unbounded chain blocks the event loop in both modes equally.
- **Exception path:** `_finish_operation` re-posts leftover work. On DearPyGui's synchronous poster this can nest flushes; see the new P3-7.

**R22 (other axis):** `NativeDearPyGuiHost.closed`, and `run()` stops after a close. The two new DearPyGui tests pass. I did not judge it further.

**P3-5 and P3-6:** documentation and ordering changes as described in the closure table.

**New architectural root cause?** None. All changes are local corrections inside existing mechanisms.

**Test and suite evidence on `$S4`:** all four full suites exit rc=0 and match the drafter's figures.

| Repo | Direct Mode test files (`r4dm_*.log`) | Full suite (`r4suite_*.log`) |
|---|---|---|
| pyrolyze | 32 passed | 1274 passed, 6 skipped |
| pyrolyze-qt6 | 7 passed | 466 passed |
| pyrolyze-tk | 6 passed | 68 passed, 1 skipped, 1 xfailed |
| pyrolyze-dearpygui | 13 passed | 54 passed, 14 skipped |

## 0. Evidence base

**Closure reproductions:** `p4`, `p5`, `a1`, `a2` (`ctor` and `child`, both modes), `a3` and `a4` (both modes), re-run on `$S4`.

**New probes:**

| Script | Purpose |
|---|---|
| `a5` | New container that faults before its own `on_mount` |
| `p6` | Re-armed chain in one call, paired across modes |
| `a6` | DearPyGui chain where every pass raises |

**Regression re-runs:** `r1`, `r2`, `r4b`, `r10`, `r12`, `r7`, `r8`, `r9`, `p1`, `p2` and `p3`.

**Cited code (`$S4`):**
- `mountable_engine.py`: `direct_remount_node`, `direct_release_unmounted`.
- `direct.py`: `_EffectEntry`, the effect staging block, `_run_pending_effects`, `run_pending_invalidations` / `_flush_pass`, `_release_native`, `_fire_on_mount`.
- `pyrolyze-dearpygui/native_host.py`: `DpgRoot.post_flush`, `mount_root`, `NativeDearPyGuiHost.run` / `close`.
- `pyrolyze-qt6/native_host.py`: `mount_root`.

## Problem, requirement provenance, and scope

- **Requested outcome (unchanged):** an opt-in Direct Mode on the same lowering, preserving authored-source behaviour, with the stated failure promises, on Qt, Tk and DearPyGui. The Transactional default does not regress.
- **Remedies against findings:**
  - R18 and R19 address P2-1 and P2-2 locally, as specified.
  - R21 resolves P3-4 inside DearPyGui `mount_root` and `DpgRoot`.
  - R21's Direct flush loop is justified by the State finding it closes, and it matches Transactional behaviour (`p6`).
- **Changes that reach Transactional Mode:**
  - DearPyGui `DpgRoot._mounting` and drain-after-mount, and `run()`/`close()` closing. These are new interfaces inside the object, and both modes behave the same.
  - Qt/DearPyGui mode resolution before host allocation is ordering only.
  - The shared Transactional remount path is deliberately untouched (`a2` Transactional output is unchanged).
- **Scope:** every change traces to RemPlan-3. No unauthorized expansion, unsupported prerequisite or new engine surface beyond `direct_release_unmounted`, a Direct-only seam needed for R19, was found.

## 1. Findings

No open P0, P1 or P2.

### [P3-7] NEW — DearPyGui: consecutive failing flush passes nest synchronous flushes until `RecursionError`

- **Location:**
  - `direct.py` `_flush_pass`, exception path: `_finish_operation()` re-posts leftover work.
  - `pyrolyze-dearpygui/native_host.py` `DpgRoot.post_flush`: runs at once on the render thread when not mounting, including while `_flush_depth > 0`.
- **Mechanism:**
  1. A pass raises.
  2. Its leftover dirt is posted.
  3. DearPyGui runs that flush synchronously inside the outer `_run_flush`.
  4. If the next pass also raises, this repeats, one stack level per pass.
- **Reproduction:** `a6_dpg_failing_chain.py 400`. Every effect both sets state and raises.
  - Direct: `max nested flush depth 165`, the setter raises `RecursionError`, and the UI stops at `Win 164` (the root is not closed).
  - With limit 5: depth 5, `Win 5`.
  - Transactional, the same script: depth 139, `ExceptionGroup`, root disabled at `Win 0`. So Direct is strictly better than the default here.
- **Consequence:** this needs a pathological author pattern (an effect that raises and re-sets state on every pass, for 150+ passes). It is bounded to the DearPyGui render thread, and the root stays usable afterwards. Hence P3.
- **Correction:** in `DpgRoot.post_flush`, queue while `_flush_depth > 0` and drain after the outer flush returns. Alternatively, leave leftover dirt for the next drain instead of re-posting on the exception path.
- **Test:** `a6` with limit 400 finishes at `Win 400`, with nested depth ≤ 2, in Direct.

### [P3-1] `current_generation_id()` missing on the Direct slot context (carried, accepted deferral)

### [P3-2] No trace records from `direct.py` (carried, accepted deferral)

### [P3-3] `RETAIN_EFFECTIVE` skip in `_apply_mount_methods` unpinned (carried)

- **Location:** `mountable_engine.py:872-873`.
- **Correction:** one generic-engine pinning test, as specified in round 3.

## 2. Invariant analysis

- **Effect scheduling across re-renders in one flush:** holds (`p4`, `p5`, new paired test).
- **Lifecycle pairing and release exactly once on native faults:** holds for remount construction failure, `after_swap` failure, new-subtree failure, and the removal and creation faults covered earlier (`a1`, `a2`, `a5`, R16 tests). Every object has `on_mount` = `on_unmount` ≤ 1, is disposed once, and leaves 0 event nodes.
- **Failure classification:** only native faults retire the root, independent of order (`r10`). Non-native escapes are reported without retiring.
- **Re-armed work:** runs in the same flush call, matching Transactional (`p6`). DearPyGui mount-time updates no longer fail `mount_root` (`a4`). Deep nesting remains only for chains of failing passes (P3-7).
- **Authored-source parity:** holds on every paired probe (`p1`–`p6`, `r7`, `r8`, `r9`, `r12`).
- **Transactional non-regression:** all four full suites pass. Transactional output of the shared remount path is unchanged.

## 3. Risks and next action

- **Verdict GO.** Both blocking findings are closed by re-running my original reproductions, and no regression was found.
- **Remaining non-blocking items:** P3-1, P3-2, P3-3 and P3-7. P3-3 and P3-7 are each a single small change plus one test.
- **Disclosed residual risk (hypothesis):** a faulting placement hook during `_replace_node_mountable` could leave an unowned replacement node. No backend hook faults there today.
- **Carried out-of-scope follow-up:** DearPyGui tag memoization (both modes).
