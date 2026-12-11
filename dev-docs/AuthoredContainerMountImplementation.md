# Authored container mount implementation

**Status. Implementation checkpoint for independent Code and State review.**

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

## Package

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

## Evidence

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
