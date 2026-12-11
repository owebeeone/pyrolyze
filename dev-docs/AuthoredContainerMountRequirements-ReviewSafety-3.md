# AuthoredContainerMountRequirements — SAFETY-AXIS REVIEW

**Review object:** Round 3 draft `dev-docs/AuthoredContainerMountRequirements.md` and its index entry in `dev-docs/README.md` at `738c792d8369f4fb6175b4ec045c7b1af8083338`.  
**Baseline:** `pyrolyze` `738c792d8369f4fb6175b4ec045c7b1af8083338`, `grip-pyrolyze` `dcce831e405a47e64a197e3793438287a38cbb89`, `pyrolyze-qt6` `5ab783fa59728b7de0e5f1dc11ef2a8b25e24f59`, `pyrolyze-tk` `bef81a99b1ba996b6f677f86743e65598ed79b8d`. Evidence came from pinned Git objects.  
**Date:** 2026-12-11, Australia/Sydney.  
**Axis:** Safety of routing, compatibility, recovery, and opt-in theming. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on its current-round work. Filed verbatim by the lane owner.

**Verdict: NO-GO** — the two Round 2 blockers are closed and the four earlier closures hold. Two P2 findings block this revision. I pre-commit to GO on a revision that resolves P2-6 and P2-7 as specified.

---

## Prior-finding closure table

I replaced the earlier Safety reviewer and re-traced the original counterexamples against the revised draft.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| P2-1 | Preserve sole-root native-local routing and explicit exposure precedence. | With a native-local default advert targeting an alternate attachment, a named request and `mount(default)` still use the advert and its anchor. An unqualified child uses the ordinary attachment. An exposed default takes precedence for both default forms. Draft lines 43–64, 88–97, 313–317 and 322–325. | Closed |
| P2-2 | Reject known type and aggregate capacity failures before publishing or applying changes. | A candidate moving one host and pointing another unique route at a type-incompatible attachment is rejected. Two keys overfilling a capacity-one attachment are also rejected. Both retain the previous placements and caller state for recovery. Draft lines 65–76 and 333–338. | Closed |
| P2-3 | Isolate theme changes from unthemed and differently themed peers. | A shared ttk-style mutation that changes the unthemed copy now violates the behavior clause and fails the concurrent-peer scenario after either a Grip edit or preset replacement. The scenario also checks retained caller state and placement. Draft lines 117–132 and 346–353. | Closed |
| P3-1 | Verify both active modes and observe effective attachments. | The generic harness still constructs `RenderContext` regardless of the environment flag. The cited paired harness selects distinct contexts and the draft requires checking both the active mode and actual attachment. Draft lines 308–311. | Closed |
| P2-4 | Include live forwarding dependencies in the target invocation's pre-publication check. | With two headers exposing `actions`, only the chosen header becomes dirty and removes its target. Its candidate must consider the outer caller's still-live forwarded button, even with the workspace and caller clean. It rejects the update, retains the original host and child, and permits a later valid move with the same child identity. Draft lines 43–49, 65–78 and 339–345. | Closed |
| P2-5 | Preserve advertised alternative order through the one-root to multi-root transition. | An unchanged `(preferred, backup)` list, including a splat, selects `preferred` with both adverts present and `backup` when only it is present. With neither, it diagnoses the missing route. On one root, reversing the order of a native-local named selector and an exposed default reverses the winning term. Draft lines 57–64 and 354–360. | Closed |

## Changed-range analysis

The revised draft specifies eligible root placement, ordered selector lookup, validation of live forwarded bindings, and ordering by the final advertisement anchor. It adds matching acceptance scenarios and retains the index entry. P2-6 is a validation rule clarification at the candidate boundary already defined by the draft. P2-7 is a compatibility clarification for the newly explicit native inference rule. Neither is a new architectural root cause. They leave ownership, the candidate publication boundary, and dependency interfaces in place.

## 0. Evidence base

- All four `git rev-parse HEAD` values matched the pins at entry and exit. Compared `6d4756e31d9abf2d069b5c1d85dd4b976a29d810..738c792d8369f4fb6175b4ec045c7b1af8083338` for the draft. `git show --stat` listed the draft and three review evidence files. The scoped `git show --check` found no whitespace errors. The draft index entry at `dev-docs/README.md:275` matched at both revisions.
- Read the workspace and pinned member instructions, the revised draft, `AuthoredContainerMountRequirements-RemPlan-2.md`, and prior Safety reports. Checked `docs/guide/components.md:317–394`, `docs/user/Mount_And_Mount_Points.md:14–73,113–197`, `docs/guide/state.md:273–398,512–524,626–646,773–777`, `docs/user/Runtime_Modes.md:133–196`, and the rules in `dev-docs/ApiDesignRules.md` and `dev-docs/SemanticUiLibraryDesignRules.md`.
- Traced native lookup, validation and ordering through `src/pyrolyze/backends/mountable_engine.py:479–540,1448–1557,1616–1683,1861–1907` and `src/pyrolyze/backends/mounts.py:533–563,761–796`. Checked the authored root and native-failure paths in `src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:74–123` and `src/pyrolyze/runtime/direct.py:1818–1843,1857–1878,1999–2047,2846–2851`. Checked the paired harness and independent update cases in `tests/test_direct_mode_parity.py:1–105,715–879`.
- Checked Tk's geometry-manager restriction in `docs/guide/troubleshooting.md:586–605`, Tk `src/pyrolyze_tk/_generated/family_746b696e7465722e74746b_0003.py:72–117`, Qt `src/pyrolyze_qt6/_generated/family_507953696465362e517457696467657473_0006.py:763–798`, and Grip `src/grip_pyrolyze/core.py:162–234`. Checked the Tk per-widget style parameter in `family_746b696e7465722e74746b_0002.py:296–334` and Qt's widget stylesheet application in `examples/studio/run_studio.py:34–48`. All counterexamples were traced from text and source. No tests, builds, or toolkit processes ran.

## Problem, requirement provenance, and scope

The operator requested multiple authored roots and public destinations for title accessories, header actions, body, and footer. Both pinned runtimes enforce the documented single-root admission rule for authored `with` calls. The agreed behavior includes explicit exposure and forwarding, an explicit default ahead of inference from a unique native-default root, and optional live Grip theming with one schema across backends. The draft's illustrative examples meet the demonstration scope.

The authorized package covers the requirements, its index, and review evidence. Runtime and test implementation, Grip, native backends, and adjacent windows work served as references. P2-6 preserves recoverable rejection for a documented invalid candidate that the existing type and capacity checks alone allow. Pyrolyze's candidate validator owns that outcome. P2-7 preserves native child-type resolution after Pyrolyze selects the unique eligible root. Existing mount metadata and the native resolver supply concrete routes for these corrections. Neither finding requires an independent check by Grip or a toolkit, or a dependency change for draft acceptance.

The prior review identified a separate guide defect at `docs/user/Mount_And_Mount_Points.md:195–197`. Its `mount("body")` example supplies a string that `src/pyrolyze/api.py:175–186` rejects. Using `mount_key("body")` in the guide would repair the copied example. The draft already uses the typed selector, so this guide defect does not block the package.

## 1. Findings

### [P2-6] A known conflict between two valid attachments can enter native apply

**Location and invariant.** Draft lines 65–76 and scenario 6. Pyrolyze's candidate validator must preserve the committed invocation when its resolved composition is deterministically incompatible. The preflight names child type and capacity, including aggregate capacity within one attachment. It leaves compatibility between distinct attachments on the same host uncovered.

**State sequence and impact.** Mount two `CTtkFrame` hosts. Route one caller child to a `pack` advert on the first frame and another to `grid(row=0, column=0)` on the second. Update only the composite so the grid advert moves to the first frame. Both routes remain unique. Each accepts its child type and meets its own capacity. The resulting frame contains packed and gridded children, which Tk rejects as documented in `docs/guide/troubleshooting.md:586–605`. The pinned frame spec exposes both methods, and `src/pyrolyze/backends/mounts.py:549–551,761–766` validates capacity per mount state. A conforming implementation limited to the named checks can reach native apply, where the current mode contracts disable the Transactional root or retire the Direct root. The caller can lose a functioning UI because of a predictable internal host move.

**Correction and closure.** Include documented, determinable incompatibilities among a host's final attachments in the same candidate rejection rule. Add the two-frame mount and merge to scenario 6. In both modes, verify that the merge is diagnosed before attachment changes, the old hosts and stateful children remain in place, and a subsequent valid placement recovers. Keep the existing mode rules for unexpected native faults.

### [P2-7] The inferred root can have several child-type-specific native defaults

**Location and invariant.** Draft lines 50–64 and 322–325. The agreed uniqueness rule counts roots. After Pyrolyze identifies the unique default-bearing root, its native default resolution still depends on the child's produced type. “Use that attachment directly” assumes the selected root supplies one concrete mount point.

**State sequence and impact.** Consider an enclosing parent that accepts a container root and a leaf sibling. Give the container root ordered native defaults for layout and action children, as the pinned Qt `QGroupBox` spec does. The leaf has no default. With only the container root, an unqualified layout and action attach to their respective native destinations. Add the leaf sibling and leave the caller unchanged. The container is still the unique default-bearing root, but choosing one concrete attachment for the invocation rejects either the layout or the action. The example with a Tk frame and one native default does not expose the ambiguity. The native resolver already iterates the root's defaults and picks the first compatible mount point for each child. `src/pyrolyze/backends/mountable_engine.py:1861–1907`.

**Correction and closure.** Infer the root once, then apply its existing generated default resolution per child. Preserve the bypass of native-local advertisements for this inferred path. Extend scenario 3 with a default-less leaf sibling and a container with two native defaults accepting distinct child types. Check unqualified children and `mount(default)` in both modes and verify that both reach their respective attachments.

## 2. Invariant analysis

- Repeated invocation names remain isolated. A missing target in one header cannot borrow a same-named advert from its sibling. Transitive forwarding follows the chosen invocation and the revised validation rule covers a target that changes independently.
- A conditional default can move to a new valid target. If the exposed default disappears, inference is available only when the root criterion holds. A remaining caller request without a valid destination rejects the candidate. Ordinary child removal applies when the caller removes the request.
- Two aliases of one final anchor retain caller emission order within that anchor. Separate anchors keep their relative position around authored content. Capacity is counted by effective native attachment, including when different keys reach it.
- A valid host move preserves Pyrolyze child identity and state. Toolkit instance reuse remains backend-dependent. The draft distinguishes retained caller state from toolkit state that can be lost during recreation.
- A Grip parameter edit can publish an updated value and a preset can replace the value through the same scoped subscription. The draft requires both operations to change appearance only for peers that use that theme, including routed children, while preserving their identity, state, placement and order. The backend may skip an unsupported field while applying supported fields. These outcomes are testable with the schema and registration decisions open.

## 3. Risks and next action

Toolkit verification remains necessary for host moves, appearance updates, and theme isolation when implemented. Revise the two requirements clauses and their acceptance scenarios, then re-pin the draft for focused re-verdict.
