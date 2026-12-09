# Direct Mode Implementation — Review Checkpoint

**Status:** **accepted at bases pyrolyze 7424f35, pyrolyze-qt6 8fec5ce,
pyrolyze-tk fdb274f and pyrolyze-dearpygui 00a573e plus the uncommitted
remediation patch frozen as `review-snapshot-r4`, after
[DirectModeImpl-ReviewCode-4.md](DirectModeImpl-ReviewCode-4.md) and
[DirectModeImpl-ReviewState-4.md](DirectModeImpl-ReviewState-4.md) reported
GO; this accepts the Direct Mode runtime and its Qt, Tk and DearPyGui
integration only.** The patch is not yet committed. The live working trees were
checked against the snapshot manifest after the verdicts and match it, apart
from this checkpoint and the two round-4 reports.

## Object

| Repository | Reviewed range |
| --- | --- |
| pyrolyze | `fa55b4e..7424f35` plus the remediation patch (`runtime/direct.py`, `backends/mountable_engine.py`, two new test files, `docs/user/Runtime_Modes.md`, `docs/user/Hooks_And_State.md`) |
| pyrolyze-qt6 | `7a71971..8fec5ce` plus the patch (`native_host.py`, `tests/test_direct_mode_qt.py`) |
| pyrolyze-tk | `e2ff461..fdb274f` plus the patch (`native_host.py`, `tests/test_direct_mode_tk.py`) |
| pyrolyze-dearpygui | `ee8b607..00a573e` plus the patch (`native_host.py`, `tests/test_direct_mode_dearpygui.py`) |

Controlling design: [DirectModeDesign.md](DirectModeDesign.md) (Revision 6).

## Rounds

| Round | Reviewers | Code | State | Plan |
| --- | --- | --- | --- | --- |
| 1 | Original pair | NO-GO, 10 × P2 | NO-GO, 10 × P2 | [RemPlan](DirectModeImpl-RemPlan.md), R1–R15 |
| 2 | Same pair | GO | NO-GO, 1 × P2 | [RemPlan-2](DirectModeImpl-RemPlan-2.md), R16–R17 |
| 3 | Fresh pair (replaced) | NO-GO, 2 × P2 | NO-GO, 4 × P2 | [RemPlan-3](DirectModeImpl-RemPlan-3.md), R18–R22 |
| 4 | Round-3 pair | GO | GO | — |

Three remediation rounds ran. The third was permitted because every round-3
finding was classified non-architectural by its reviewer. No reviewer found a
new architectural root cause in any round.

## Defects by discovery

| Round found | Blocking | Notable classes |
| --- | --- | --- |
| 1 | 20 P2 (6 root causes found blind by both axes) | flush error classification, child-error isolation, resource ownership on failure, lost updates, DearPyGui threading, mount guard |
| 2 | 1 P2 | double release on a removal fault |
| 3 | 6 P2 (1 root cause found blind by both axes) | lost effects on same-flush re-render, remount lifecycle pairing, stale subscription value, nested synchronous flushes, DearPyGui frame-loop crash |
| 4 | 0 | — |

Each later round found defects in code the previous round rewrote. All were
closed by re-running the original reproductions.

## Evidence at acceptance

| Repository | Direct Mode test files | Full suite |
| --- | --- | --- |
| pyrolyze | 32 passed | 1274 passed, 6 skipped |
| pyrolyze-qt6 | 7 passed | 466 passed |
| pyrolyze-tk | 6 passed | 68 passed, 1 skipped, 1 xfailed |
| pyrolyze-dearpygui | 13 passed | 54 passed, 14 skipped |

## Open, non-blocking

| Item | Source | Notes |
| --- | --- | --- |
| DearPyGui: a long chain of flush passes that each re-arm and raise still nests synchronous flushes until `RecursionError` | Code P3-7, State P3-7 (found blind by both axes) | **Fixed after acceptance (P3, outside the reviewed object).** `DpgRoot.post_flush` now queues a flush posted while another is running, and `drain` runs it. Tests `test_dearpygui_raising_effect_chain_does_not_nest_flushes_{direct,transactional}` were red before the fix in both modes and pass now. DearPyGui suite 56 passed, 14 skipped. The State reviewer's `n7b` reproduction now ends with the root open and not retired in Direct. This change has not been re-reviewed. |
| `current_generation_id` missing on the Direct slot context | Code P3-1 | Documented known issue. |
| No trace records from `direct.py` | Code P3-2 | Documented mode difference. |
| `RETAIN_EFFECTIVE` skip in `_apply_mount_methods` has no pinning test | Code P3-3 | Shared-engine behaviour; one generic-engine test. |
| `keyed_prev_values` grows under outer-key churn | State P3-6 | Memory only. |
| DearPyGui tag memoization deletes a replacement at the same slot | Out of scope | Pre-existing, both modes. |
| AppKit host does not register `on_retired` | Out of scope | `pyrolyze-appkit` was reference-only. |

## Residual risks recorded by reviewers

- A non-native exception escaping mid-reconcile is reported without retiring;
  no reachable trigger was found.
- A faulting placement hook during remount could leave an unowned replacement
  node; no backend hook faults there today.
- Closing a root from a non-render thread while idle tears down off-thread; no
  thread-safety is claimed for that call.

## Filing note

The review reports are filed verbatim except for one mechanical change made
before commit: the absolute scratchpad and workspace path prefixes were
replaced with `<scratchpad>` and `<workspace>`, because repository rules forbid
absolute filesystem paths in committed files. No other text was changed.
