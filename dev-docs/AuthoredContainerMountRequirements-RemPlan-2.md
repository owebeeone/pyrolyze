# Authored container mount requirements remediation round 2

Round 2 reviewed Pyrolyze `6d4756e31d9abf2d069b5c1d85dd4b976a29d810`.
Both axes confirmed closure of the first-round blockers and independently
found a missing selector-list rule. Safety classified validation across an
independently updated forwarded host as one new architectural root cause.

[Consistency report](AuthoredContainerMountRequirements-ReviewConsistency-2.md)
and [Safety report](AuthoredContainerMountRequirements-ReviewSafety-2.md).

| Finding | Disposition | Closure check |
| --- | --- | --- |
| Consistency P2-4 and Safety P2-5 | Resolve advertised alternatives in selector order. For each term a public match precedes its sole-root local match. Maintain the existing native fallback and treat key ambiguity as distinct from alternatives. | Use an unchanged ordered or unpacked list before and after exposing routes across two roots. Check preferred, backup, neither, and both orders of a mixed local key and public default. |
| Consistency P2-5 | Define ordering by the final advertisement anchor, with capacity still measured by native attachment. | Reverse the caller order across two anchors separated by authored content. Repeat with two aliases of one anchor and confirm caller order within it. |
| Safety P2-4 | Include live forwarded bindings affected by a target update in pre-publication validation, even when the caller is clean. | Invalidate only one of two nested instances with the same name. Remove its forwarded target and confirm the committed host and stateful child survive with the original binding. Then move it to a valid host and confirm recovery and identity retention. |
| Consistency P3-1 | Make the mixed-root eligibility rule and authored guide supersession explicit. | Reject a candidate that mixes a directly emitted root with a root produced through a disallowed structural slot. The backend application-root contract still applies. |

These corrections describe observable routing outcomes. The new validation
boundary follows from the agreed specific-invocation forwarding, failed
update preservation, and recoverability. The draft leaves the validation
mechanism to implementation. The selector-list and anchor rules follow the
existing mount contract and avoid changing previously valid callers. The
authorized patch is limited to the requirements draft and review evidence.
