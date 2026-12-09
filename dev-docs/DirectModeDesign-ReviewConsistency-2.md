# Direct Mode Design — CONSISTENCY-AXIS REVIEW 2

**Review object:** `2aade2d029d733111d91996fc6555c45392c857c..b2edc925612d9c12c55ce03ad8d72ac94e71e689`, revised draft `pyrolyze/dev-docs/DirectModeDesign.md` and its developer README entry.  
**Baseline:** PyRolyze `b2edc925612d9c12c55ce03ad8d72ac94e71e689`, Qt `7a71971e1670cb9c2f9fec541a3776000c3a5c93`, Tk `e2ff461401cc4afb1bb726c7d344fc4cc6511c24`, DearPyGui `ee8b607dc453fc066e2c3101e65fa9b68be852eb`, GRIP integration `d4bd9838487e03fc90073eef7098787db7c99808`, GRIP core `aa3a9e29c0eaa2c3b2482f337ef112d7cbdfccc2`, and YIDL Lifecycle `e247dc9561c9480d6ef1d28079fd394f1659f515`.  
**Date:** 2026-12-09  
**Axis:** Consistency. Focused, independent, read-only re-verdict by the originating reviewer. This report uses the prior findings and merged first-round verdict. It uses no current-round evidence from the other axis.

**Verdict: NO-GO** — four P2 findings and both P3 findings close. P2-1, P2-2, and P2-4 remain open. I pre-commit to a focused Consistency GO on a revision that resolves these three findings as specified below.

## Prior-finding closure

| Prior finding | Disposition | Counterexample check |
|---|---|---|
| P2-1 · Paired comparison provenance | **Open** | All 21 measurements and seven ratios now match the saved cohort. The capture still cannot establish the dirty-worktree diff, the independent `~1.04 ms` run, or the claimed causal attribution. |
| P2-2 · Existing author execution contract | **Open** | The Direct wrapper and `call_native` lowering cover the published Qt call chain. The named GRIP helpers receive their declared `__pyrolyze_ctx` keyword and the returned `ExternalStoreRef` has a binding path. The public custom hook example uses an annotated `ctx` parameter and still fails under the specified exact dispatch rule. |
| P2-3 · Decoration-time diagnostic | **Closed** | §2.2 keeps the existing raising decorator for unmarked source, marked modules loaded without the hook, `__main__`, and runtime decoration. Wrong-mode and stale metadata fail at host admission before resources are allocated. Mode-specific bytecode keys keep the intended import paths distinct. |
| P2-4 · Root selection and app-context lifecycle | **Open** | §2.3 defines one startup selection and provides a pre-mount callback on a host-bound store. The Direct root is still wired to the existing Transactional flush and native close paths without specifying their mode-dependent behavior. |
| P2-5 · Author-value comparison | **Closed** | §4.5 specifies `values_equal` for positional and keyword arguments. Same-object reuse takes the identity branch. A distinct array-like value takes the guarded comparison branch, counts as changed, and causes a re-render. |
| P2-6 · Constructor-time parent resolution | **Closed** | §4.2 supplies resolved parent and mount point to constructor preparation and uses the Qt engine’s overridable mount-state application. The existing engine can release the old layout, apply the resolved replacement, and retain its placement and remount hooks. The future Tk gate explicitly covers host `master`, implicit child parenting, explicit `master`, and adverts. DearPyGui host and slot-token handling is separately gated. This closes the claimed design boundary. Each implementation gate still needs its test evidence. |
| P2-7 · Buffered commit rollback | **Closed** | Appendix A distinguishes discard before the first native write, partial publication when the second native write fails, and errors after effects can observe publication. Stronger rollback is outside current acceptance. |
| P3-1 · Effect timing | **Closed** | §5 says exactly when an effect can read the previous or updated widget value. §6 asks for an effect that observes the updated widget under Direct Mode. |
| P3-2 · Mode-specific parity tests | **Closed** | §6 separates shared author fixtures run in mode-specific subprocesses from compiler goldens, rollback checks, and Direct-specific tests. The revised site/key identity policy supplies Direct expectations without replacing Transactional compiler assertions. |

## 0. Evidence base

- `git -C pyrolyze rev-parse HEAD` returned the review SHA at the start and end. `git -C pyrolyze status --porcelain` was empty at both checkpoints. All pinned commits resolved and the four scratch files matched their original SHA-256 digests both times.
- I read the original Consistency report and merged verdict from the revised commit, the draft and README diff, and the committed revision. The source retrace covered `src/pyrolyze/api.py` lines 287–339 and 389–409, `tests/test_rr_l03_not_compiled.py` lines 25–70, `docs/user/Hooks_And_State.md` lines 58–118, `src/pyrolyze/runtime/slot_call_core.py` lines 114–144 and 239–255, the GRIP integration `src/grip_pyrolyze/core.py` lines 74–234, and core `_equality.py` lines 15–44.
- I retraced the Qt README component chain and `src/pyrolyze_qt6/native_host.py` lines 22–96 and 165–247, the Qt engine lines 74–189, core `mountable_engine.py` lines 394–455, 1011–1079, and 1498–1520, Tk `native_host.py` lines 96–131, and DearPyGui `engine.py` lines 58–102.
- I compared `QtUpdateLatency.md` lines 49–95 with the pinned `run_probe.py`, `probe_views.py`, and `results.json`, and ran read-only JSON arithmetic. The Edifice-to-probe ratios in table order were `1.4670`, `8.5238`, `2.9334`, `1.4415`, `5.3824`, `5.4706`, and `3.3944`. No benchmarks, app runs, builds, or tests were executed.

## Changed-range analysis

The revision replaces a per-root selector and raw Python body with startup mode selection and mode-specific compilation. It narrows initial backend admission to Qt and places pre-write staging in a research appendix. It retains the old decorator diagnostic, supplies an adapter-owned attachment seam, and corrects the saved cohort’s numbers. The remaining issues concern the provenance attached to those numbers, the calling convention of one author form the draft promises to preserve, and the Qt wrapper that connects a Direct context to the native host.

## Problem, requirement provenance, and scope

The requested outcome is a reviewed design for faster sparse and bulk rendering that preserves the supported existing behavior it claims to share. The tracked Qt study supports the sparse traversal and bulk component costs. The saved offscreen cohort supports the narrower synthetic widget-update comparison. Neither provides a production Direct result.

The operator requested focused document closure by the existing reviewers. Proposed changes to core execution, Qt, GRIP, and later backends remain future implementation work. The remaining blockers can be resolved in the draft using the existing evidence and call contracts. They require no new dependency changes, benchmark run, or broader review gate.

## 1. Findings

### [P2-1] The corrected table still asserts an unrecorded run identity and cause

**Location and invariant.** `DirectModeDesign.md` lines 15–24. The design owns traceability of benchmark claims to evidence.

**Remaining counterexample.** `results.json` identifies arms and the PyRolyze import file, and records elapsed values. It contains no worktree diff, revision, version manifest, or capture for the separately cited `~1.04 ms`. `run_probe.py` lines 165–184 and 201–224 show how a workspace path is recorded without recording its source state. The same path can refer to different clean or dirty checkouts. The capture therefore supports neither the specific removal of `_source_element` as the measured cause nor the claimed clean-commit comparison. The documented interpreter and library versions may describe the historical environment, but the saved cohort does not verify them. The tracked study measures bulk component reruns and profiles annotation lookup. It does not attribute their dominant shares to the precise mechanisms named at line 15.

**Correction and closure.** Bounded. Retain the corrected table and qualify the worktree attribution, versions, and separately cited measurement according to their evidence. Remove the causal attribution or identify the recorded source comparison that supports it. State that the offscreen timer does not measure repaint latency. Verify each claim against the runner, saved capture, or separately cited evidence.

### [P2-2] Direct helper injection still changes the documented keyword contract

**Location and invariant.** `DirectModeDesign.md` lines 112–124 and 239. The proposed transformation owns compatibility with existing annotated custom hook parameters.

**Remaining counterexample.** `docs/user/Hooks_And_State.md` lines 89–118 documents `use_toggle(False)` with a keyword-only `ctx: SlotRuntimeContext`. Current `runtime_context_param_name` uses the annotated parameter’s actual name, and `call_with_optional_runtime_context` supplies that name when the caller has not provided it (`slot_call_core.py` lines 114–144 and 239–255). The Direct rule says to pass `__pyrolyze_ctx` and makes a named exception for `advertise_mount(runtime=...)`. Applied to `use_toggle(False)`, that exact rule calls `use_toggle(False, __pyrolyze_ctx=...)` and raises `TypeError` before either state hook executes. The shown GRIP helper works because it happens to use the hard-coded name.

**Correction and closure.** This is the existing author-execution root narrowed to a bounded correction within the revised architecture. Specify name-based injection from the annotated parameter and preserve an explicitly supplied value under the same rules as the existing runtime. Trace the unchanged `use_toggle` example through `ctx=...` and its two forwarded state calls, as well as the existing GRIP and advert keywords.

### [P2-4] Qt root setup does not define the Direct flush and native close boundary

**Location and invariant.** `DirectModeDesign.md` lines 83–93, 217–228, and 242. The Qt root wrapper and native host own the division of flush and teardown work. The proposed choice of context must still give a plain or GRIP app a working mount, update, and close path.

**Remaining counterexample.** Follow §2.3 literally and bind a `DirectRenderContext` to `QtRoot.post_flush`. An update runs the Direct flush, which already patches native widgets under §5. At the pin, `QtRoot.post_flush` then calls `reconcile()`, which invokes `context.committed_ui()` and reconciles a Transactional `UIElement` tree (`native_host.py` lines 173–203). The draft gives no Direct route around that call. The close trace also puts a Direct-created engine node in `host.root_node` and then calls `host.close()`. At the pin the host sends a `MountedWidgetNode` wrapper to `PySide6WidgetEngine.unmount`, which accesses `node._mountable_node`; §4.2 creates a core `MountedMountableNode`. Even if the node is wrapped, the Direct runtime already disposes native nodes on its retirement path, so the trace needs to designate which layer owns that teardown.

**Correction and closure.** Bounded. State how `QtRoot` dispatches after a Direct flush, which representation the host holds for Direct, and which component alone retires native nodes on Direct close. Trace one button click and repeated close through both modes, then close one of two Direct roots and follow an update on the peer. In the same walkthrough, use a `configure_store` example returning `None`, matching its declared callback type. `install_grip_session` itself returns a session.

## 2. Invariant analysis

Mandatory compilation now preserves the established decoration-time failure paths while the proposed host check handles stale compiled metadata. The guarded comparator covers both argument containers without evaluating ambiguous equality as truth. The Qt mount-state hook demonstrably reaches layout replacement and box-layout reconciliation, and the draft makes Tk and DearPyGui admission contingent on their own native preparation. The research appendix also correctly limits what can be discarded once observers can see a native mutation.

## 3. Risks and next action

The next document patch can close the three remaining blockers by qualifying the historical measurements, preserving annotation-based helper injection, and spelling out the Qt root’s Direct flush and retirement path. The performance and backend gates remain future implementation checks.