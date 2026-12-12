# Authored container mount implementation

An authored `with` component can emit a group of sibling widgets. This
lets an application use one panel with separate destinations for a
title, ordinary content and footer actions. The [Qt and Tk walkthrough](../docs/guide/composite-panels.md)
shows how to move a counter between regions while retaining its state.

**Review status.** Both reviewers approved the placement recovery changes
at `a87cf42`. The [review record](PlacementRecoveryFollowup-ReviewCheckpoint.md)
contains the exact revisions, scope, performance data and remaining
limitations. This approval covers the reviewed core changes. It does
not establish that every package has shipped.

## What changed

| Area | Behavior |
| --- | --- |
| Composition | The parent receives sibling roots in declaration order. Each invocation owns its exposed names. Callers use `mount_key` and authors explicitly forward nested destinations. |
| Routing | Plain children use the exposed default. Otherwise single-root behavior is preserved. With multiple roots, exactly one must have native default attachment rules to infer a destination. |
| Updates | Related placements are checked together. An invalid route preserves the affected placement and reports an error. Independent changes can still succeed. A valid move can recreate a native control while retaining the caller's component state. |
| Windows | On Qt and Tk, `allow_empty_root=True` allows a running app to emit no root and later mount a new one. The first render requires one root. Application exit policy stays with the host and app. |
| Appearance | The optional [GRIP demo](../docs/guide/composite-panels.md#live-theming-with-grip) shares six appearance roles across Qt and Tk. It exercises live edits, preset changes and native defaults alongside themed controls. |

[Direct Mode](../src/pyrolyze/runtime/direct.py) prepares related calls,
including retained helpers and provider readers, before it writes widgets.
[Transactional Mode](../src/pyrolyze/runtime/context_state_lcm/render_completion.py)
checks the proposed layout before publication. Temporary context reads
leave queued revision numbers intact. Both use the
[shared placement rules](../src/pyrolyze/runtime/authored_mounts.py).
The [diagnostic design](PlacementConflictDesign.md) distinguishes which
components contributed to a conflict, which need to retry and which error
was actually delivered.

## Verification and limitations

The reviewed run passed 3,053 tests across core, Qt, Tk and the GRIP
integration, with eight skips and one expected failure. All 96 diagnostic
replays produced the expected outcomes. Direct Mode's 1,000-row median
fell from 25.51 to 24.46 ms for plain updates and from 31.57 to 30.90 ms
for shared GRIP updates against the pre-prototype baseline. Three short
operations exceeded 5% in pooled timings. Their longer checks differed
by less than 1%. See [measurements and repeat runs](PlacementRecoveryFollowup-ReviewCheckpoint.md#performance).

The [known limitations](PlacementRecoveryFollowup-ReviewCheckpoint.md#known-limitations)
include different handling of an inner `None` override, repeated route
diagnostics across attempts and the deferred equivalent-advertisement
case. The [ordered children proposal](AuthoredContainerMountCollections.md)
does not change current native capacity limits.

## Original implementation checkpoint

The following records the initial submission and its earlier timings.
See the review record above for the later corrections and measured revisions.

The operator asked to remove the one-root limit for authored `with` components
and implement the accepted design in full, including the opt-in Grip theming
demo. They approved a unique native default host as the fallback, explicit
public advertisement and forwarding, dynamic mounts, and one editable Grip
theme schema across Qt and Tk. They accepted the measured performance of the
integrated Direct Mode fast path and asked for a committed implementation
review.

The [accepted design](AuthoredContainerMountDesign.md) and
[requirements](AuthoredContainerMountRequirements.md) govern this checkpoint.
The [design acceptance record](AuthoredContainerMountDesign-Ownership-ReviewCheckpoint.md)
applies to the design.

### Package

| Repository | Baseline | Implementation checkpoint |
| --- | --- | --- |
| Pyrolyze | `f565e7199b2f3878b6ca2450c74d509e4d0e61cd` | Commit introducing this document |
| Pyrolyze Qt 6 | `677d1a569f27ecfc98720892349a0ac40a7b8621` | `ab048916ae2dcb8606630d359c7c1e96078d670d` |
| Pyrolyze Tk | `f9f7779105f74a786213375e446875656d135ad4` | `a057858c10abea54f68f818d1114694cb39fe106` |
| Grip Pyrolyze | `dcce831e405a47e64a197e3793438287a38cbb89` | `42a7c5332131a4b3578af1d0d05a7469f2921b82` |

The Pyrolyze change covers Direct and Transactional placement, the public
mount keyword, the shared mount planner, and the layout guides. The Qt
and Tk changes provide host facts through the existing root setup. The
Tk adapter validates and applies geometry-manager changes. The Grip
change contains the optional theme schema and the runnable example.

Grip core, compiler infrastructure, lifecycle libraries, other backends,
and release tooling supplied reference evidence. Package release versions,
registry publication, tags, and merges are outside this implementation
review.

### Evidence

The paired routing fixtures cover default inference, private and forwarded
names, ordering, split output and logical state, host changes, related
pending revisions, root and capacity failures, and recovery. The Tk
integration fixture covers pack and grid rejection and subsequent valid
changes. The packaged Grip example exercises theme edits, preset changes,
native appearance on an adjacent panel, and counter state in both runtime
modes on both backends.

The offscreen Qt performance matrix keeps the original 1,000-row workloads.
In the final paired runs, the plain Direct Mode bulk update took 21.20 ms
against a 21.22 ms baseline. The shared Grip update took 21.35 ms against
20.24 ms. Both studies use the same fixtures and dependency versions.

The review verdict and any remediation belong in the implementation review
record. Reviewers should test the limits of these fixtures against the full
requirements, including candidate membership and compatibility paths.
