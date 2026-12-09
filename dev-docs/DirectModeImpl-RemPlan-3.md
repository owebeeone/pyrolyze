# Direct Mode Implementation — Remediation Plan (Round 3)

**Status:** Remediation plan for the round-3 verdicts of the fresh reviewers,
[DirectModeImpl-ReviewCode-3.md](DirectModeImpl-ReviewCode-3.md) (NO-GO) and
[DirectModeImpl-ReviewState-3.md](DirectModeImpl-ReviewState-3.md) (NO-GO).

**Cap status:** two remediation rounds have run. Both round-3 reviewers state
that none of their findings is a new architectural root cause, so a third round
confined to non-architectural corrections is permitted. Any architectural root
cause found while reviewing this round stops the lane for an operator decision
(redesign or accept).

**Reviewed object:** pyrolyze 7424f35, pyrolyze-qt6 8fec5ce, pyrolyze-tk
fdb274f and pyrolyze-dearpygui 00a573e, plus the uncommitted remediation patch,
frozen as `review-snapshot-r3`.

## Verdict merge

| Axis | Verdict | Prior findings | New blocking | New non-blocking |
| --- | --- | --- | --- | --- |
| Code (fresh) | NO-GO | All round-1/2 P2s closed, no regression; P3-3 Tk part closed | P2-1, P2-2 | P3-4, P3-5, P3-6 |
| State (fresh) | NO-GO | P2-11 and R17 closed; all earlier closures re-run, no regression | P2-12, P2-13, P2-14, P2-15 | P3-5, P3-6 |

**Blind convergence:** remount lifecycle pairing. Code P2-2 and State P2-12
(double `on_unmount` when a remount's replacement construction faults) and
State P3-5 (`on_unmount` without `on_mount` on fault paths) describe the same
root cause from both axes.

**Related:** State P2-14 (re-armed flushes nest on DearPyGui's synchronous
poster) and Code P3-4 (a re-armed flush during `mount()` escapes `mount_root`
on DearPyGui) share the synchronous-poster mechanism.

## Dispositions

| ID | Findings | Disposition | Change | Closure test |
| --- | --- | --- | --- | --- |
| R18 | Code P2-1 | Fix | An effect entry carries pending work forward: `needs_run` stays true if the previous entry had not yet run, and deps are compared against the deps of the last run, not the last render. Cleanup ownership stays single. | Code `p4` (derived state plus `use_effect`) and `p5` (`use_mount` in a new child that sets state on first render) as paired canonical tests: identical logs in both modes. |
| R19 | Code P2-2, State P2-12, State P3-5 | Fix | Make a native remount lifecycle-atomic and keep `on_mount`/`on_unmount` paired per native object. If the replacement cannot be created after the old subtree's `on_unmount` ran, retire the old subtree there (forget events, dispose once) so teardown skips it, or create the replacement before running the old subtree's `on_unmount`. If `after_swap` fails, either fire the held replacement `on_mount` before re-raising or release the replacement without its `on_unmount`. Apply the same rule to a newly mounted container that faults before its own `on_mount` fires. Transactional output must not change. | Code `a1`, `a2` (`ctor`, `child`) and State `n2`, `n2b` as fake-engine tests: for every native object, `on_unmount` count ≤ 1 and equal to its `on_mount` count, dispose exactly once, 0 event nodes. |
| R20 | State P2-13 | Fix | A retained store subscription must not commit `last_value` during the body. Stage it in the frame and commit only when the body succeeds, or treat a slot already in `frame.dirty_slots` as dirty on the retained path, as the cached-call path does. | State `n4` as a paired test: `inner-v:1` in both modes after a body error and an unrelated update. |
| R21 | State P2-14, Code P3-4 | Fix | Never nest a re-armed flush inside an active operation. Re-armed work runs after the outermost operation returns: iterate in `run_pending_invalidations` while re-armed dirt remains, or have `DpgRoot.post_flush` queue while a flush or mount is active and drain afterwards. A flush re-armed during `mount()` must not make `mount_root` fail: its body errors follow normal update rules after the root is published. Only errors that came through `_NativeFault` retire the root; any other escaping exception from the render pass is reported without retiring. | State `n5`/`n5b` (400-step effect→setState chain on DearPyGui and a synchronous fake poster): Direct ends at `Win 400`, not retired, nested depth ≤ 2. Code `a4`: DearPyGui `mount_root` returns a live root in both modes when a mount-time update raises. |
| R22 | State P2-15 | Fix | `NativeDearPyGuiHost.run` ends when the host is closed inside the loop: check a closed or started flag after `run_frame_callbacks()` and before every `is_dearpygui_running()` and `render_dearpygui_frame()` call. | Monkeypatch `is_dearpygui_running`/`render_dearpygui_frame` to fail if called after `stop()`. Drive (a) a native fault in a queued flush and (b) `root.close()` from inside a frame: `run()` returns normally. |

## Non-blocking

| Finding | Disposition |
| --- | --- |
| Code P3-5 (DearPyGui `mount_root` needs `host.run()` or `run_frame_callbacks()`) | Fix if cheap: state the requirement in the `mount_root` docstring and in `docs/user/Runtime_Modes.md`. |
| Code P3-6 (Qt and DearPyGui allocate the host before resolving the mode) | Fix if cheap: resolve the mode before creating the host, as Tk does. Test: an invalid `PYROLYZE_RUNTIME_MODE` leaves no host allocated. |
| Code P3-3 (`RETAIN_EFFECTIVE` skip unpinned) | Optional: one generic-engine pinning test. |
| State P3-6 (`keyed_prev_values` growth) | Deferred. Memory growth under outer-key churn; correctness unaffected. |
| `current_generation_id`, trace records | Deferred, documented. |
| DearPyGui tag memoization | Out-of-scope follow-up, both modes. |

## Gates

- The four Direct Mode test files and the four full suites pass.
- Re-verdict by the same round-3 reviewers (context intact), each closing its
  own findings by re-running the original reproductions on a new frozen
  snapshot.
