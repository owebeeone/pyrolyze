# AuthoredContainerMountRequirements — CONSISTENCY-AXIS REVIEW

**Review object:** `dev-docs/AuthoredContainerMountRequirements.md` and its draft index entry in `dev-docs/README.md` at Pyrolyze `2d3c1a01745ccb42c46872f7fc3bd6fd5a46f40c`.  
**Baseline:** Pyrolyze `2d3c1a01745ccb42c46872f7fc3bd6fd5a46f40c`, Grip Pyrolyze `dcce831e405a47e64a197e3793438287a38cbb89`, Pyrolyze Qt 6 `5ab783fa59728b7de0e5f1dc11ef2a8b25e24f59`, and Pyrolyze Tk `bef81a99b1ba996b6f677f86743e65598ed79b8d`.  
**Date:** 2026-12-11 Australia/Sydney.  
**Axis:** Focused Consistency re-review of default inference, forwarded selector resolution, and candidate validation. Independent, adversarial, read-only. This verdict relies on evidence from this review alone.

**Verdict: GO** — P2-6 and P2-7 close on their original counterexamples. No new findings or architectural root causes were found.

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| P2-6 | Infer the unique native host and resolve its default attachment separately for each child. | Re-traced a leaf sibling and one root with distinct defaults for menu and content children. Both child types use their respective native attachments, for unqualified children and explicit `mount(default)`. An exposed default still has precedence. Draft lines 50–58, 67–69, 328–335. | Closed |
| P2-7 | A still-declared forward matches its selector even when its terminal target disappears. | Re-traced a clean caller with `(primary, backup)` while only the target invocation rerenders. The surviving `primary` declaration matches and its missing target rejects the candidate. The old host, child, and binding survive with or without `backup`. An absent outer declaration still falls through. Draft lines 59–82, 351–360, 369–375. | Closed |

## Changed-range analysis

The scoped diff from `738c792d8369f4fb6175b4ec045c7b1af8083338` implements all three dispositions in RemPlan-3. It clarifies per-child native default selection, distinguishes an absent declaration from a declared forward with a missing terminal target, and includes known conflicts in a host’s final attachment set in the existing pre-apply check. Scenarios 3, 6, and 7 directly exercise those changes. The index remains a draft entry.

The earlier mixed local-key and exposed-default case still resolves the first matching term in either order. The sole-root fallback still preserves the native-local advert anchor and ordinary unqualified attachment. Capacity remains an attachment property and insertion order remains an anchor property. The new host conflict check operates at the candidate validation boundary already established by the draft. No new architectural root cause was found.

## 0. Evidence base

- Initial and final `git rev-parse HEAD` checks matched all four pins. I inspected the scoped diff, pinned draft and index, pinned RemPlan-3, and `git show --stat`. Scoped `git show --check` passed. Tests and builds were outside this read-only review.
- I traced native defaults against `docs/guide/layout-and-mount-points.md:121–137` and `src/pyrolyze/backends/mountable_engine.py:1861–1907`. I checked the selector rule against the existing advert-resolution order at `src/pyrolyze/backends/mountable_engine.py:1522–1558`.
- I checked the new host conflict against `docs/guide/troubleshooting.md:586–605`, Tk’s generated `CTtkFrame` mount metadata in `src/pyrolyze_tk/_generated/family_746b696e7465722e74746b_0003.py:72–119`, and native failure behavior in `docs/user/Runtime_Modes.md:182–196`.

## Problem, requirement provenance, and scope

The operator requested that one authored `with` component emit a multi-level widget with stable mounts for caller content. The pinned runtime’s authored one-root gate is the concrete limitation. Using passed content callables can populate native hosts today, but leaves the requested inline `with` composition unmet. The agreed requirements cover explicit publication, specific-invocation forwarding, and a default inferred from the sole root offering native default rules. Optional live Grip theming with common appearance data remains part of the draft.

The corrections preserve those requirements within the authored-container resolver. The pinned engine already selects ordinary defaults by child type. The current source exposes both Tk attachment kinds in frame metadata, and the troubleshooting guide documents the failure when `pack` and `grid` share one frame. With separate hosts both routes are valid. Moving the gridded child into the packed frame makes the final set invalid even though each attachment passes its own type and capacity checks. Pre-apply rejection protects the agreed retention and recovery behavior. The candidate resolver owns this check using the known host constraint.

The editable scope is the Pyrolyze requirements package and review evidence. Runtime, implementation tests, Grip, Qt, and Tk are reference-only. The revision adds no dependency or implementation prerequisite to requirements acceptance.

## 2. Invariant analysis

- **Default inference.** A unique host may offer several compatible native default attachments. Per-child resolution retains the backend’s normal preference order. If no root qualifies uniquely, the draft still permits named-only composition.
- **Forwarded routing.** Removing a declaration leaves later selectors eligible. Removing the terminal target of a selected forward rejects the update before publication, even when the caller and intermediate forwarding components remain clean. Restoring the selected key at a valid host permits recovery with the same Pyrolyze child state.
- **Host validation.** The final attachment set is the relevant input for the Tk conflict. A candidate combining the two geometry managers fails before either route changes. Unexpected native failures retain the documented mode-specific handling.

## Surface

Authors still publish with `advertise_mount(..., expose=True)`, select named mounts with `mount_key(...)`, and forward from a specific nested `with` invocation. An unqualified child or `mount(default)` uses the inferred host’s normal rules for its own type when no public default matches. In an ordered selector list, a genuinely absent advert permits fallback. A selected forward with a missing terminal target produces a diagnostic and preserves the committed placement.

The theme walkthrough is unchanged. The portable example opts in through the app-owned Grip value and the illustrative theme scope. Mounting the unscoped portable dashboard uses ordinary toolkit styling.

## 3. Risks and next action

Accept the pinned draft for requirements. Future implementation evidence must exercise both runtime modes, the Tk conflict and recovery, and native theme updates on Qt and Tk. The shared theme field set and provider design remain open.
