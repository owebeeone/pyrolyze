# Authored container mount requirements remediation

Round 1 reviewed Pyrolyze `6cde9cf7951a53fe0b09020ec6efad775a5b029b`. Both
axes returned NO-GO. They independently found that the proposed default rule
could change a supported single-root caller's attachment.

[Consistency report](AuthoredContainerMountRequirements-ReviewConsistency.md)
and [Safety report](AuthoredContainerMountRequirements-ReviewSafety.md).

## Dispositions and closure

| Finding | Disposition | Closure check |
| --- | --- | --- |
| Consistency P2-1 and Safety P2-1 | Specify the native-local fallback for the sole native root and make `expose=False` the default. Give a matching public route precedence. | Walk the unchanged single-root named, explicit default, and plain call against an alternate native-local advert. Check the attachment and order for each and the separate exposed-default override. |
| Consistency P2-2 | Use `mount_key(...)` at every named caller site. | Trace the workspace and forwarded routes with the existing typed selector API. |
| Consistency P2-3 | Give the theme sketch a distinct portable panel callable and theme-aware elements. | Trace the same sketch and serialized theme values to the Qt and Tk bootstrap without a Tk binding in the portable source. |
| Safety P2-2 | Treat deterministically invalid proposed caller attachments as route rejection before publishing or applying the candidate invocation. Use existing backend constraints. | Trace a candidate with a valid move plus an incompatible destination, then two public keys exceeding capacity at one attachment. The old roots, placement, and child state survive and a later valid update succeeds. |
| Safety P2-3 | Specify the appearance boundary for widgets using the opt-in theme. | Mount themed and unthemed peers together, change one value, then switch presets. Only widgets using the changed theme update. |
| Consistency P3-1 | Keep the existing zero-root and structural-root admission rules. | Compare supported sibling roots against zero roots or structurally emitted roots under the same authored `with` entry point. |
| Consistency P3-2 | Put the portable demo beneath one root with a sibling-capable child layout. | Trace application-root cardinality and the three workspace roots beneath it on Qt. |
| Consistency P3-3 | Observe Pyrolyze identity or lifecycle as well as edited local state during theme changes. | Keep the same stateful routed child across the parameter edit and preset change. |
| Safety P3-1 | Use the existing paired-mode path or equivalent and observe effective attachments. | Verify the expected mode for each run and compare applied destinations, not raw emission shapes. |

One patch will amend the requirements draft. The requirements-stage check
reviews the written contract, examples, and future acceptance scenarios.
Runtime, toolkit, and test implementation remain reference-only. The
existing guide discrepancies recorded in the Consistency report are a
separate maintenance follow-up.
