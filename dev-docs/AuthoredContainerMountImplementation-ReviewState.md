# Authored container mount implementation — STATE-AXIS REVIEW

**Review object:** Round 1 of the committed implementation checkpoint, governed by `pyrolyze/dev-docs/AuthoredContainerMountDesign.md` at `d4cf09fb5d91268320f170dabf4a3d282744218f`. The ownership review checkpoint records the design’s acceptance. Implementation acceptance is pending.

**Baseline:** I inspected `git diff <baseline>..HEAD`, read the governing documents with `git show HEAD:<path>`, and traced the pinned source with numbered lines.

| Repository | Baseline | Reviewed revision |
| --- | --- | --- |
| Pyrolyze | `f565e7199b2f3878b6ca2450c74d509e4d0e61cd` | `d4cf09fb5d91268320f170dabf4a3d282744218f` |
| Pyrolyze Qt 6 | `677d1a569f27ecfc98720892349a0ac40a7b8621` | `ab048916ae2dcb8606630d359c7c1e96078d670d` |
| Pyrolyze Tk | `f9f7779105f74a786213375e446875656d135ad4` | `a057858c10abea54f68f818d1114694cb39fe106` |
| Grip Pyrolyze | `dcce831e405a47e64a197e3793438287a38cbb89` | `42a7c5332131a4b3578af1d0d05a7469f2921b82` |

The lane owner corrected a transcription in the Tk baseline to the first parent of the reviewed Tk revision. The reviewed revisions stayed fixed.

**Date:** 12 December 2026, Australia/Sydney.

**Axis:** State. Candidate membership, validation and publication order, resource lifetime, and recovery. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P1 and six P2 findings block.

---

## 0. Evidence base

- Read the accepted requirements, the controlling design, both acceptance checkpoints, the implementation brief, and the applicable workspace and member repository instructions. The governing state requirements are in `AuthoredContainerMountRequirements.md:28–113` and `AuthoredContainerMountDesign.md:28–71,153–301`.
- Traced Direct scheduling, preflight, publication, and relocation in `runtime/direct.py:1737–1749,1922–2020,2097–2726,2869–2926,3353–3444`. Traced Transactional scheduling and projection in `runtime/context_state_lcm/render_context.py:252–348`, `container_slot_context.py:72–165`, `context_base.py:520–549`, and `render_completion.py:1118–1157,1660–1679`. Read shared routing and attachment validation in `runtime/authored_mounts.py:179–358`.
- Checked the Qt and Tk `mount_root` entry points and the Tk geometry-manager validation and application changes. Reviewed the Grip appearance schema, demo adapters, and native-host checks.
- Ran the authorized focused pytest commands with bytecode and pytest caching disabled, the four pinned source trees on `PYTHONPATH`, and Qt offscreen. Core `test_authored_container_mounts.py`, `test_direct_mode_parity.py`, and `test_direct_mode_failures.py` passed all 67 tests. Tk `test_authored_container_tk.py` passed all 6 tests. Grip `test_themed_panel.py` passed all 4 tests across the two backends and modes.
- Ran isolated inline processes using the core authored-mount fixture and fake engine with native write observation. Reproduced application-root failure, shared-host candidate membership, the first transition to public routing, removal of the final public advert, raw caller emission provenance, empty structural output, and the fallback with planning metadata omitted. Reproduced the application-root failure through Qt’s normal offscreen `mount_root` as well.
- Verified every HEAD and empty `git status --porcelain` output at entry and exit. The worktrees remained clean.

## Problem, requirement provenance, and scope

The operator authorized authored `with` components to emit ordered native siblings, expose and forward public mounts, and infer a unique default host. The request also requires dynamic destination checks, existing mount ownership, and an opt-in live Grip theme demo with common data for Qt and Tk. The observed problem is the previous one-root limit and the assumption that an authored caller’s body attaches at that root. Removing that limit makes route ownership and complete candidate validation part of the runtime’s responsibility.

The seven findings concern existing normative requirements for early validation, candidate membership, caller ownership, structural eligibility, or compatibility. The supplied engine and host policy suffice for the root and capacity probes. The same sources succeed through the other mode or queue order where noted. The older-host probe supports retaining the established native-local path and adding a capability-specific check at the new routing boundary. These findings require no new verification by Grip core, YIDL, or another backend.

The editable package comprises the Pyrolyze runtime, guides, and tests, Qt and Tk host integration, Tk geometry constraints, and the Grip Pyrolyze schema and demo. The reviewed changes stayed within those components. The workspace configuration, compiler and lifecycle dependencies, Grip core, other backends, and release infrastructure remain reference material. No outside-scope change is a prerequisite for closing these findings.

## 1. Findings

### [P1-1] Direct Mode checks nested application-root changes after applying them

**Location:** `pyrolyze/runtime/direct.py:2487–2503,2884–2917` under `src`, and `pyrolyze-qt6/src/pyrolyze_qt6/native_host.py:322–330`.

**Invariant and owner:** Direct preparation must check the candidate’s effective application roots against the entry point’s policy before publishing frames or writing native state. See design lines 197–223. `_preflight_enclosing_layout()` checks cardinality only when the dirty fiber is the literal application root. An ordinary component can sit between that root and the authored invocation while emitting directly into the application-root position.

**Reproduction and impact:** Have `app()` call an ordinary stateful `wrapper()`, which renders `with panel(phase): pass`. The panel emits one widget at phases 0 and 2, and two at phase 1. Under Qt `mount_root`, setting phase 1 in Direct Mode produces `DirectRenderContext requires exactly one root native widget; received 2` and closes the root. Phase 2 cannot recover it. The fake engine records native writes and disposals before retirement. Transactional Mode reports an authored planning error, leaves phase 0 visible, and reaches phase 2 on the same root.

**Correction and closure:** Compute the candidate’s effective root set when a participating nested boundary contributes at application-root level. Use the existing root policy during preparation. Add a paired native-host regression asserting zero native writes, an open host, preserved root identity and caller state after phase 1, and recovery at phase 2.

### [P2-1] Candidate grouping omits ordinary contributors to an affected attachment

**Location:** `pyrolyze/src/pyrolyze/runtime/direct.py:1929–1949` and `pyrolyze/src/pyrolyze/runtime/context_state_lcm/render_context.py:252–266,305–327`.

**Invariant and owner:** Both schedulers must include already-pending contributors that can affect the same final native attachment. See design lines 165–186 and 272–275. Direct grouping considers dirty fibers with `body_children`. Transactional grouping requires a shared authored scope. An ordinary sibling sharing the same native attachment can fall outside both tests.

**Reproduction and impact:** Put an authored panel emitting one root and an ordinary component emitting one root under the same `max_children=2` attachment. Queue changes that make the panel emit two roots and the ordinary component emit zero. Use separate ordinary wrappers for their boundaries, with the ordinary contributor deeper for Direct scheduling. Transactional Mode rejects the expansion when it queues first and accepts the final set in the opposite order. Direct Mode rejects the expansion in both setter orders in this fixture. The ordinary removal still goes through, leaving only the panel’s original root. The required final state has two panel roots and is valid in both modes.

**Correction and closure:** Include pending contributors through shared affected attachment identity, even when a contributor is ordinary. Validate the combined proposal before applying either revision. Add a paired regression that observes `[panel, extra]` with both queue orders, and verifies rejection without partial publication when the combined proposal exceeds capacity.

### [P2-2] The first Direct routing plan misses existing legacy caller fibers

**Location:** `pyrolyze/src/pyrolyze/runtime/direct.py:2142–2158,2181–2196,2359–2370,2693–2708,3439–3444`.

**Invariant and owner:** Direct Mode must keep the caller’s logical identity, state, and effect lifetime when a surviving destination moves, including when a legacy invocation first adopts public routing. See requirements lines 104–113 and design lines 278–298. Planning searches prior caller fibers by a `route_owner` marker that the legacy single-root path never assigned.

**Reproduction and impact:** Mount a single-root panel with a plain stateful `action()` caller child. Set the child’s count to 7. Update the panel to emit a second frame with an exposed default on it, leaving the first frame in place. Transactional Mode moves the child with count 7 and its original effect lifetime. Direct Mode prepares a different logical fiber and then asserts at `item.prepared_root.fiber is fiber` when reconciliation matches the actual existing child. The valid update fails to move it.

**Correction and closure:** Match the legacy body’s existing slots when entering planned routing, before creating prepared fibers or changing native ownership. Add a paired test that retains the old setter, moves the child, updates it to 8 at its new host, observes one effect setup, and observes one cleanup on removal.

### [P2-3] Transactional preflight stops when the candidate removes its last public advert

**Location:** `pyrolyze/src/pyrolyze/runtime/authored_mounts.py:268–282`, `pyrolyze/src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:108–129`, and `pyrolyze/src/pyrolyze/runtime/context_state_lcm/render_completion.py:1147–1155`.

**Invariant and owner:** Transactional Mode must validate attachment changes while either the accepted or proposed invocation requires authored planning. See design lines 197–235 and 251–259. The candidate’s sole-root fast path returns before registering a plan, with no check of the accepted invocation’s routing state.

**Reproduction and impact:** Mount a single-root panel with an exposed advert and one native-local child under `max_children=1`. In a single update, remove the last public advert, add a second child, and change the host text. Transactional flushing succeeds, and `committed_ui()` contains the new host text and both children. Native application then rejects capacity after patching the host text. Direct Mode rejects before any writes. The Transactional runtime has accepted a tree the native host cannot realize.

**Correction and closure:** Carry accepted planning status into completion and validate the transition out of public routing before publication. Add a paired regression checking the committed element and mounted widget before and after rejection, then recovering to a valid non-public layout.

### [P2-4] Transactional Mode collects raw caller emissions as helper roots

**Location:** `pyrolyze/src/pyrolyze/runtime/context_state_lcm/context_base.py:520–549` and `pyrolyze/src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:85–116`. The Direct comparison is `pyrolyze/src/pyrolyze/runtime/direct.py:1108–1136,1287–1321`.

**Invariant and owner:** The Transactional container must keep the helper’s own layout and the caller’s contributions separate before routing. See design lines 28–62. `call_native()` appends a caller-side element to the container slot’s own UI entries. `helper_roots()` treats all of that slot’s own UI as helper output.

**Reproduction and impact:** Place `with panel(): call_native(leaf)(text="caller")` under a sibling-capable root. Let the panel emit one body frame with an exposed default. Direct Mode places the leaf inside the body. Transactional Mode accepts and mounts the leaf as a sibling before the panel, leaving the advertised body empty. This bypasses the caller’s intended destination and the receiving body’s attachment checks.

**Correction and closure:** Preserve helper-versus-caller provenance for direct UI entries as well as child slots, and feed caller entries through placement. Add a paired fixture using the public `call_native` form and assert that the enclosing host sees only the panel’s roots and the caller leaf appears once under the exposed default.

### [P2-5] Direct root collection rejects an empty structural slot

**Location:** `pyrolyze/src/pyrolyze/runtime/direct.py:2107–2129,2637–2643`. The Transactional comparison is `pyrolyze/src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:153–165`.

**Invariant and owner:** An authored invocation must reject a disallowed structural slot that contributes a root. Eligible roots alongside an empty structural slot remain valid. See requirements lines 28–38 and design lines 28–38. Direct root collection rejects the structural emission record without checking whether it contributes native output.

**Reproduction and impact:** In a panel helper, emit a native widget, iterate an initially empty `keyed(...)` loop whose body would emit a leaf, and emit a second native widget. Put the panel under a sibling-capable host. Transactional Mode mounts the two roots and later rejects making the loop nonempty before writes. Direct Mode rejects the initial empty-loop layout with `authored roots must be native widgets or components`.

**Correction and closure:** Check whether a structural scope contributes a root before rejecting it. Exercise empty, nonempty, and empty-again keyed output alongside eligible roots in both modes. Assert ordered placement, no writes on the invalid update, and recovery.

### [P2-6] Older-host fallback can patch Direct native state before detecting unavailable planning

**Location:** `pyrolyze/src/pyrolyze/runtime/direct.py:2560,2622–2660,3468–3530` and `pyrolyze/src/pyrolyze/runtime/context_state_lcm/_support.py:692–698`.

**Invariant and owner:** A legacy single-root call must keep native-local behavior on older hosts. A candidate requiring unavailable planning must fail before publication or native writes, with a diagnostic identifying the missing capability. See design lines 220–223 and 251–259. The Transactional branch calls the legacy single-root check. In Direct Mode the absence of metadata also prevents enclosing preparation, so the enclosing native node can patch before the child check runs.

**Reproduction and impact:** Omit `AUTHORED_MOUNT_ENGINE`. Mount `root:0` around a one-root authored panel with a named native-local mount and an attached child. Update the app so the enclosing widget becomes `root:1` and the panel emits a second root. Both modes raise the legacy exactly-one-root error. Transactional Mode keeps `root:0`. Direct Mode patches it to `root:1` before rejecting the panel. Both can later reach a valid `root:2`, but neither diagnostic tells the author that the host needs planning support.

**Correction and closure:** Preserve legacy admission for supported calls and identify a newly required planning capability before applying the affected Direct candidate. Add a paired no-metadata fixture checking legacy named placement, the capability diagnostic, zero writes and retained committed output on rejection, and recovery.

## 2. Invariant analysis

- A simultaneous provider rename and selector update on one invocation succeeded in both modes and both setter orders. The related fixture for swapping two routed callers across capacity-limited hosts also passed. The counterexample in P2-1 requires an ordinary contributor to the same attachment.
- Removing the terminal target of a still-declared forward rejected even with a later selector available, left the last native placement intact, and recovered after restoration. The checked split-output and existing-host move tests preserved caller state. P2-2 occurs when the accepted body has never used a routing plan.
- The native Tk fixture rejected a mixed `pack` and `grid` candidate, retained the old widgets, and then applied all-grid and all-pack changes. The Grip demo checks passed in both modes on both backends, including the routed counter, the live heading edit and preset change, and the unthemed peer.
- The state boundary here is in-memory runtime and native publication. The affected package adds no persisted state format or filesystem transaction. The concrete recovery failures came from applying or publishing before the effective layout had passed validation.

## 3. Risks and next action

The focused suites did not exhaust every prepared subscription and effect interleaving or native failure after application starts. Those remain verification limits. Remediate the seven findings in the reviewed components, then rerun the counterexamples against a newly pinned tuple before proceeding to release preparation.