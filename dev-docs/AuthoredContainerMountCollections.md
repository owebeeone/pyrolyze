# Ordered children at authored mount points

**Design proposal, 12 December 2026.** The operator wants mount points to
accept multiple contributions, with the backend choosing their presentation.
An unresolved request must still fail loudly. This document proposes how to
apply those decisions to the [requirements](AuthoredContainerMountRequirements.md)
and [recovery design](AuthoredContainerMountRecoveryDesign.md). It changes no
runtime or backend. The [implementation verdict](AuthoredContainerMountRecoveryImplementation-ReviewCheckpoint.md)
remains NO-GO.

## Author experience

An editor contributes “Online” and a separate save indicator contributes
“Saved”. Both appear in the status area. Removing the save indicator leaves
“Online” in place. Neither contributor needs to know who else is present.

This example runs today. It makes the proposed Qt presentation explicit so
the caller can use one name across two blocks. The same pattern lets the
default body accept several children.

```python
#@pyrolyze
from pyrolyze.api import advertise_mount, mount, mount_key, pyrolyze
from pyrolyze_qt6 import PySide6UiLibrary as Qt


@pyrolyze
def workspace():
    with Qt.CQMainWindow():
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                advertise_mount("body", target=Qt.mounts.widget, expose=True, default=True)
        with Qt.CQStatusBar():
            with Qt.CQWidget():
                with Qt.CQHBoxLayout():
                    advertise_mount("status", target=Qt.mounts.widget, expose=True)


@pyrolyze
def app():
    with workspace():
        Qt.CQLabel("Editor")
        Qt.CQLabel("Preview")
        with mount(mount_key("status")):
            Qt.CQLabel("Online")
        with mount(mount_key("status")):
            Qt.CQLabel("Saved")
```

The additional behaviour proposed here matters when components independently
emit **whole status bars** to the same window. They don't share an explicit
row like the example. Today the second bar fails the window's capacity check.
For that case the operator asked to try priority selection. A row of
indicators can still appear inside the selected bar. A simple reactive
window status string remains a separate idea outside this experiment.

## Priority on a single visible destination

The [isolated Qt probe](probes/status_priority.py) gives a background status
and a temporary alert access to one physical window attachment. The following
target syntax works in the probe only.

```python
@pyrolyze
def window():
    with Qt.CQMainWindow():
        advertise_mount("base", target=Qt.mounts.status_bar, expose=True)
        advertise_mount("alert", target=Qt.mounts.status_bar(priority=10), expose=True)
```

- Register selection on the destination for its lifetime. Each contribution
  has a signed integer priority, defaulting to zero. Highest wins. For ties
  the probe takes the first in resolved attachment order. This uses existing
  deterministic ordering, independent of the order state setters arrive.
- First resolve every route and check compatibility, including hidden
  candidates. A missing name still fails. Priority cannot choose between
  ambiguous declarations. It never changes selector fallback order or
  becomes part of the attachment key.
- Keep all accepted contributors mounted. Only the winner occupies the
  physical setter. Losing visibility preserves local state, subscriptions
  and effects. Hidden work still consumes resources. Explicit removal
  retires the contributor normally. Recompute on insertion, removal,
  reorder or priority change. Clear the setter when the list is empty.
- An initial experiment enabled selection only while an explicit priority
  was present. Removing the alert then left two unranked contributors and
  both modes rejected the fallback. A stable destination policy fixed that
  case. Apply the policy only to opted-in single destinations. Ordinary
  ordered mounts continue to show every child.
- Keep the raw contributions through recovery. Select the physical winner
  from the surviving list again after rejecting an owner. Pass only the
  original native arguments to the setter. In Qt, detach the previous
  bar before replacement so the toolkit cannot delete a retained candidate.

The probe uses a private engine subclass scoped to a test host. It tests
native selectors and priorities on advertisement targets. Per-caller
priority through arbitrary forwarding, deliberate visibility overrides,
focus and the cost of inactive contributors remain unverified. There is
no change to the installed API or the ordinary Qt or Tk host.

### Reproducing the priority experiment

Use the [reviewed Qt and core environment](AuthoredContainerMountRecoveryImplementation-Verification-3.md)
with both packages importable. Run from the core repository in separate
processes. The script defaults to offscreen Qt.

```sh
PYROLYZE_RUNTIME_MODE=direct python -B dev-docs/probes/status_priority.py
PYROLYZE_RUNTIME_MODE=transactional python -B dev-docs/probes/status_priority.py
```

Both modes passed higher-priority selection, equal priorities in either
setter order, negative priorities, fallback with two unranked contributors,
retained messages, removal and recreation, and disposal of the visible and
hidden bars. Advertised routes passed. Missing names and boolean priorities
failed as expected. An ordinary host still rejected two complete bars.

Append `--recovery` to repeat the nested exchange with a third component
requesting a missing menu mount. Add `--reverse` for the other setter order.
Direct reached the latest central widget and first bar in both orders,
reporting the missing route once. **Transactional failed in both orders on core `3f14832`.**
It retained the original central widget, displayed the second bar and
reported a central-widget capacity error alongside the missing route.
Priority resolved the status conflict but left the ownership failure
reproducible.

With the local Transactional recovery correction, both modes reach the
latest central widget and the first bar, reporting the missing menu route
once in either order. The [native regression tests](../tests/test_authored_rejection_groups.py)
also exercise a strict window without the experimental priority policy.
They distinguish shared writes, corrected input, a child that alone can
recover and two independent changes that can both recover. These results
are local verification. The previous independent verdict still stands.

## What becomes plural

1. Resolve each request within its invocation using the [existing selector
   and forwarding rules](AuthoredContainerMountDesign.md). A selector still
   chooses one destination. Multiple children at that destination are valid.
   Two declarations that make the lookup ambiguous still fail. Exhausted
   alternatives, a selected broken forward and incompatible child types
   fail before native writes, naming the container and requested selectors.
2. Gather all contributions to each resolved attachment, including retained
   children, implicit native defaults and aliases arriving through forwards.
   Keep distinct anchors in layout order, then inner before outer callers
   and emission order within a caller. Setter order cannot affect the result.
   Keep each child's identity and owner separate from its list position.
3. Have the backend plan how to present the complete ordered list. A native
   ordered attachment already provides this operation. For a single native
   setter, either select a winner under the registered priority policy or
   compose the list in a private host under a layout policy. Validate
   capacity against that physical result.
   Do this for direct native siblings too, since independently emitted
   status bars can reach the window without using a public name.
4. For an unsupported combination, report the specific constraint before
   applying. Keep incompatible geometry managers, ambiguous grid positions,
   incompatible types, missing planning support and app root policy under
   their existing rules. No implicit winner, discarded children or silent
   fallback to the body. Each additional kind of single setter needs a
   deliberate presentation rule before its physical limit can be relaxed.

This narrows the capacity rejection in requirements scenario 6 to physical
conflicts that remain after selection or composition. Keep scenario 10's ordering checks.
The policy for complete status bars and the vertical body layout below are
recommendations. A menu bar, scroll viewport or grid cell needs its own
decision. This proposal gives none of them an arbitrary stacking order.

## Backend responsibilities

| Destination | Proposed presentation | Compatibility check |
| --- | --- | --- |
| Qt window status | Select one complete bar by priority. Use a horizontal row for multiple indicators inside a bar. | Existing status-bar selectors still require a bar. Use a public row like the example for labels. Check messages, visibility, size grips and handlers on the real controls. |
| Qt central content | Place several compatible widgets in a private widget with a vertical layout in emission order. | Existing single-widget windows still expose the original central widget. Check sizing, focus, tab order and ownership through transitions. |
| Tk status and body | Use a frame with children packed left for status and top for body. | Preserve the frame's geometry manager. Reject mixing pack and grid on the same parent. |

**Transition rules for the proposed central content layout.** With zero contributions
clear the attachment. With one, install the original object directly. With
two or more, reuse the private host for as long as the list remains plural.
On promotion or collapse detach survivors from the outgoing owner before
Qt can destroy them. Restore order and intended visibility after reparenting.
The window's
native accessor returns the private host only while plural. Public callbacks
still receive their own contributed widgets. Keep the application's close
policy and empty-root flag unchanged.

The author surface remains `advertise_mount`, `mount` and existing widget
calls. Backend registration should associate a presentation strategy with
the precise host and attachment. Keep physical limits in the native specs.
[Mount application](../src/pyrolyze/backends/mounts.py) uses those limits
to choose between single setters and ordered insertion. Removing a limit
alone would select the wrong application path. The runtime needs the
strategy's planned attachment, constraints and contributor identities.
Only the adapter creates and retires private native objects. They introduce
no authored component, public advertisement, state slot or effect.

## Recovery with ordered lists

Use one record per affected attachment throughout preparation, rejection
and retry. Capture the accepted and proposed contributions, both placement
keys for moves, owners, covered queued revisions and provider inputs before
validating descendants. A child and ancestor can both write the same
attachment. Retain both links even when an intermediate call can skip its
body. Recompute only affected attachments and keep the ordinary unchanged
leaf path.

An append to a composable list alone creates no capacity conflict. If one
owner also requests a missing mount, restore that owner's accepted
contribution. Replan the surviving list and apply an independent addition
when it still resolves and passes all constraints. If the addition depends
on a destination created by the failed owner, reject them together. Retain
the dependencies of rejected exchanges for any newer input. Consume each
covered revision once, report each independent failure once and process a
later valid revision even when it arrives during preparation. Effects run
only for accepted work.

## What changes in the seven review cases

The [original reproductions](AuthoredContainerMountRecoveryImplementation-RemPlan-3.md)
remain the controls for hosts with hard constraints. None is closed by a
design proposal.

| Findings | Expected result with status priority | Remaining proof |
| --- | --- | --- |
| Code P2-9 | Both bars can contribute behind a skipped helper. Only the winner is visible. | Verify the final order and a later move. Use a genuinely exclusive destination to verify all-or-nothing rejection through the same helper. |
| State P2-25 and P2-26 | The separate missing menu route still fails. The first bar wins the tie. The local Transactional correction passes the probe in both orders. | Check the latest central and surviving bar, effects and nested ownership in both modes. Repeat with an exclusive attachment to force the original retry. |
| State P2-27 | Only the missing route remains an error when both bars participate in selection. | A further drain must never repeat that error or an effect. Retain the two-error control on an exclusive attachment. |
| State P2-28 | An independent bar can now survive the provider owner's missing route if it passes revalidation. | Exclude the rejected owner's contribution and effect. Verify provider-driven exclusion on an exclusive attachment and independent menu delivery. |
| Code P2-10 | A moved grid directive still requires both placement keys. | Keep the row-one exclusion and row-three independence checks. |
| Code P2-11 | Both missing names still fail. | Report each once in either declaration order, then reset successfully. |

## Feasibility checks and next evidence

Using the [reviewed pins](AuthoredContainerMountRecoveryImplementation-Verification.md)
for Qt and Tk and core `3f14832`, the following inline probes ran in Direct
and Transactional modes. Qt ran offscreen. These were experiments with
existing calls, without an automatic composition implementation.

- The example above displayed both body labels and both status labels in
  order. Requesting an unknown name raised an authored mount error.
  Two bare status bars still failed the window's single setter limit.
- After showing the window, update keyed children through empty, A, A+B,
  B+A, A, empty. Check visibility and horizontal order after event delivery
  and retain A's original object. The nested Qt horizontal layout passed
  for labels and complete bars. Tk passed for a left-packed label row.
- **Separate Qt finding.** Sending labels straight to the existing status
  bar widget attachment hid A when B arrived. Both were hidden after
  reordering. Complete bars also hid A on addition. This blocks relying
  on direct insertion for the suggested row. The nested layout passed.
  Investigate visibility after native removal and reinsertion separately
  before changing the existing Qt path. The cause remains unconfirmed.
- A native Qt experiment detached one bar, installed a shared bar with two
  child bars, then restored the second as the sole bar. Both messages were
  retained while shared and the survivor remained visible after deferred
  deletion. This checks basic ownership only.

A follow-up implementation would need explicit scope for the Qt adapter.
First exercise priority changes and fallback with the original setters,
message handling, hidden children, focus, cleanup and later corrections.
Repeat both setter orders, empty and nonempty transitions, aliasing and
failed updates on a shown host. Preserve strict cases on a backend without
a selection or composition rule. Rerun the [matched performance matrix](AuthoredContainerMountRecoveryImplementation-Verification-3.md)
including the new transitions. Investigate Direct above 5% and Transactional
at 10% or more. Existing timings cover the earlier implementation only.
