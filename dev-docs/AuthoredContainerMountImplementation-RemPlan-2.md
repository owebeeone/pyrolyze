# Authored container mount implementation continuation

The operator reopened the implementation review after the
[round 2 stop](AuthoredContainerMountImplementation-ReviewCheckpoint.md).
They authorized the four remaining corrections, the earlier local
corrections, and an independent review of the committed package. They
also approved an explicit flag for empty application roots after startup.

Pyrolyze core owns native-tree conversion, read-only placement checks,
and both runtime preparation boundaries. Qt and Tk changes implement the
authorized flag on their native entry points and exercise it through the
event loop. Grip, other backends, the compiler, and external dependencies
are reference-only for this continuation. The accepted
[requirements](AuthoredContainerMountRequirements.md) and
[design](AuthoredContainerMountDesign.md) govern the implementation.

| Earlier findings | Disposition | Closure evidence to rerun |
| --- | --- | --- |
| Code P0-1 | Preserve raw factory descendants during Direct emission, including nested native selectors and stable child slots. | Mount the routed raw Qt widget with a layout and label. Change the label and check that its native instance survives. |
| Code P1-2 | Validate the enclosing native attachment set from the candidate, even when the changed boundary formerly emitted nothing. | Introduce authored roots at a full host. Reject the lone invalid update before native writes and recover on the existing host. |
| Code P1-1, State P1-3 | Group co-pending contributors at a constrained native host before first authored admission. Recover covered Transactional descendants on distinct native hosts after an authored rejection. | Re-run first-use and established capacity exchanges in both orders. Reject a bad pair. Verify that an unrelated pending render can complete even after an ancestor coalesced it. |
| State P2-7 | Hold state setter updates that arrive during grouped preparation and deliver them after deciding the current candidate. | Queue a valid pair, call a setter during preparation, and check that the first pair succeeds before the later overflow fails. Probe other invalidation inputs and retained dependencies. |
| State P1-2 | Honor the user-approved opt-in to zero application roots after startup. Existing flag-off behavior remains the compatibility baseline. | Use timers to exercise 1 → 0 → 1 on Qt and Tk on one live render context. Confirm one teardown, the same original setter, startup cardinality, and flag-off behavior. |
| Code P2-5, State P2-6 | Prepare the older-host proposal through ordinary wrappers and retained context subscribers. Preserve ordinary child failure isolation. | Disable planning and replay the wrapped case, first-use case, and context-provider update on Qt. Reject without changing the title, then recover. Check single Direct execution and ordinary error isolation. |
| Code P2-6 | Ignore empty mount directive records when determining authored roots in Transactional Mode. | Test empty and nested empty directives around two valid roots, then emit a real root into the directive and verify rejection before writes. |
| Code P3-4 | Present the first guide example as the single-widget case. | Read the composition example and the multi-root rules together. |

The independent reviewers inherit the prior open findings on their
respective axes. This continuation changes the preparation boundary and
the opt-in host contract, so review the new commit tuple with fresh
contexts. Both reports must verify the original counterexamples and
state any remaining defects.
