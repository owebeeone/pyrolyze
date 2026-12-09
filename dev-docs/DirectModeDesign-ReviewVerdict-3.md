# Direct Mode design review verdict, revision 3

**Decision** NO-GO on the focused draft review.  
**Reviewed checkpoint** `63f8e2a01f7fc709c3c384cb9aeb1751befddbc5`  
**Date** 2026-12-09  
**Review evidence** [Revision 3 proposal](DirectModeDesign.md) · [Previous verdict](DirectModeDesign-ReviewVerdict-2.md)

The original reviewers independently rechecked their findings against the
author’s revision. Six of the seven earlier blockers closed. One Qt host
compatibility issue remains, independently identified by both reviewers.

| Axis | Verdict | Prior findings closed | Remaining finding |
| --- | --- | --- | --- |
| [Consistency](DirectModeDesign-ReviewConsistency-3.md) | NO-GO | P2-1 benchmark provenance and P2-2 annotated context injection | P2-4, narrowed to Qt presentation after a top-level remount |
| [Safety](DirectModeDesign-ReviewSafety-3.md) | NO-GO | P2-1 callback isolation, P2-2 stale subscription delivery, P2-5 child-only remount, P2-7 acquisition-time cleanup, and P3-1 benchmark provenance | P2-10, the same top-level Qt presentation issue |

## Remaining blocker

When Direct Mode replaces an already visible top-level widget, the specified Qt
host handoff updates the widget reference and retires the old widget. The new
widget stays hidden. The existing Qt host reapplies visibility and shows attached
window chrome when the host has already been shown. A change to the constructor
flags of a shown main window exercises this path.

The Qt host owns that presentation behavior. Specify that Direct root
replacement preserves the host’s shown state and attached chrome while keeping
one teardown owner. The design’s Qt verification gate should cover a shown
replacement that stays visible, an unshown replacement that stays hidden, and
one retirement of the old widget. Closing the remounted root should still leave
a peer root able to receive updates. This is a bounded correction to the
existing host contract and requires no new dependency.

## Review boundary

Both reviewers verified the same pinned design and source references and
reproduced the saved benchmark table from the captured artifact. The root
remount finding is a static trace against the proposed Direct route and the
current Qt host. The review covers the draft and its prior findings. Runtime
implementation, measured production performance, and the Qt verification gate
remain future work.
