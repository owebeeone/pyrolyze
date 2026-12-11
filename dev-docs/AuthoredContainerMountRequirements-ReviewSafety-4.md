# AuthoredContainerMountRequirements — SAFETY-AXIS REVIEW

**Review object:** Round 4 re-verdict on `dev-docs/AuthoredContainerMountRequirements.md` and its draft index entry in `dev-docs/README.md` at Pyrolyze `2d3c1a01745ccb42c46872f7fc3bd6fd5a46f40c`.  
**Baseline:** `pyrolyze` `2d3c1a01745ccb42c46872f7fc3bd6fd5a46f40c`, `grip-pyrolyze` `dcce831e405a47e64a197e3793438287a38cbb89`, `pyrolyze-qt6` `5ab783fa59728b7de0e5f1dc11ef2a8b25e24f59`, `pyrolyze-tk` `bef81a99b1ba996b6f677f86743e65598ed79b8d`. Evidence came from pinned Git objects.  
**Date:** 2026-12-11, Australia/Sydney.  
**Axis:** Safety of routing, compatibility, and update recovery. Independent, adversarial, read-only. Current-round peer work was outside the evidence base.

**Verdict: GO** — both open Safety findings are closed. The changed range produced no new findings.

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| P2-6 | Validate determinable conflicts within a host's final attachment set before publishing or applying the candidate. | Re-traced a packed child and a gridded child in separate Tk frames. Moving the gridded route into the packed frame passes each attachment's independent type and capacity checks but violates Tk's constraint on the combined attachments. Draft lines 70–82 now require rejection before candidate changes are published or applied. Scenario 6 at lines 341–350 requires both modes to retain the original placements and caller state and recover on a later valid placement. | Closed |
| P2-7 | Infer the unique root, then resolve its native default per child. | Re-traced the container with Qt-style `layout` and `action` defaults beside a default-less leaf. The unique root is selected once. The layout child uses `layout` and the action child uses `action` through the existing child-type resolver. Draft lines 50–58 and scenario 3 at lines 328–335 cover both unqualified children and an explicit `mount(default)` reaching inference. An exposed default still takes precedence. | Closed |

## Changed-range analysis

The diff adds per-child native resolution on the inferred root, validation of determinable conflicts in a host's final attachments, and an explicit distinction between an absent forwarding declaration and a selected declaration whose target has disappeared. Scenarios 3, 6, and 7 exercise those changes. Each correction uses the existing selector, attachment, or candidate-validation boundary. No new architectural root cause emerged.

## 0. Evidence base

- `git rev-parse HEAD` matched all four pins at entry and exit. Inspected `git diff 738c792d8369f4fb6175b4ec045c7b1af8083338..2d3c1a01745ccb42c46872f7fc3bd6fd5a46f40c -- dev-docs/AuthoredContainerMountRequirements.md`, the pinned `AuthoredContainerMountRequirements-RemPlan-3.md`, and the index at `dev-docs/README.md:275`. `git show --stat` listed the draft and three prior-round evidence files. The scoped `git show --check` found no whitespace errors.
- Checked Tk's documented geometry conflict in `docs/guide/troubleshooting.md:586–605`, both mounts in Tk's `src/pyrolyze_tk/_generated/family_746b696e7465722e74746b_0003.py:72–117`, and the mode-specific consequences of native apply failure in `docs/user/Runtime_Modes.md:184–189`.
- Checked native default resolution in `src/pyrolyze/backends/mountable_engine.py:1861–1907`, the typed Qt defaults in `src/pyrolyze_qt6/_generated/family_507953696465362e517457696467657473_0006.py:763–798`, native alternative lookup in `mountable_engine.py:1522–1558`, and the independently updated helper and recovery baseline in `tests/test_direct_mode_parity.py:775–829`. Verification was by source and contract trace. No tests, builds, or toolkit processes ran.

## Problem, requirement provenance, and scope

The operator requested an authored `with` component with several roots and explicit routes for the title accessory, header actions, body, and footer. The pinned component guide still records the current one-widget restriction at `docs/guide/components.md:317–321,361–369`. The agreed behavior includes explicit nested forwarding, an explicit exposed default ahead of unique-root inference, and optional Grip-driven live theming with a shared schema.

Pyrolyze owns both invariants examined here. Its candidate validator must preserve a committed invocation when the proposed attachments are deterministically incompatible. Its route resolver must preserve the selected root's native child-type rules when inferring the default. The documented Tk conflict and the actual Qt default table supply concrete necessity evidence. Existing mount specifications and per-child resolution provide a supported route. The determinate Tk conflict can be checked against the proposed host attachments at the candidate boundary. The draft does not make a new verification component or dependency change a prerequisite.

The authorized package remains the Pyrolyze requirements, its index, and review evidence. Runtime, implementation tests, Grip, Qt, Tk, and adjacent windows work remain reference-only for this checkpoint. Theme schema and registration decisions remain open. The previously recorded guide example that passes a string to `mount(...)` remains an independent documentation follow-up outside this package.

## 2. Invariant analysis

- A dirty nested header that withdraws the terminal target of a still-declared forward rejects the candidate even when the clean caller supplied a viable backup. The original binding and child survive and can recover at a valid new host. Removing the outer declaration itself allows ordered fallback. The distinction preserves the earlier forwarded-update and selector-order closures. Draft lines 59–82, 351–360 and 369–375.
- The per-child inference rule preserves the one-root native-local fallback. An explicit `mount(default)` on an unchanged sole root can still select a local default advert and its anchor, while a plain child uses ordinary attachment when no exposed default applies. Draft lines 50–69, 94–107 and 319–323.
- Checking the final host attachments keeps type and aggregate capacity checks and applies the geometry restriction only where the incompatible mounts would coexist. Separate valid hosts remain admissible. Unexpected native apply failures still follow the existing mode contract. Draft lines 70–90 and 341–350.
- The changed range leaves the concurrent themed and unthemed peer scenario intact. It still requires live parameter edits and preset swaps, retained routed-child state and placement, and application of supported fields when a backend skips an unsupported field. Draft lines 123–138 and 361–368.

## 3. Risks and next action

The requirements scenarios still need execution during implementation, including the Tk rejection and recovery case in both modes and live theme isolation on both toolkits. Accept the requirements checkpoint on the pinned tuple once the lane owner has both axis verdicts.
