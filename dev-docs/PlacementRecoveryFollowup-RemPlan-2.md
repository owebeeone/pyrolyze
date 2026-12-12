# Nested directive correction

The [State review](PlacementRecoveryFollowup-ReviewState-2.md) approved
`381090af70f640e403082514d215d0724b56dbed`. The
[Code review](PlacementRecoveryFollowup-ReviewCode-2.md) verified its
two original corrections and found one remaining selector omission.

| Report | Disposition | Closure |
| --- | --- | --- |
| Code P2-34 | Traverse retained directives as well as override scopes when collecting owner-driven placements. Retain the enclosing selector on the collected slice. Keep independent component calls and native boundaries separate. | Run `test_retained_invocation_uses_proposed_grid_selector` with the outer directive at row four and a moved inner selector. Block row one and allow row three while preserving the original widget, in both positions, orders and modes. |

The original revision failed all four competing Transactional variants.
The candidate passed all 28 Transactional grid cases in isolation.
Return the combined revision to both reviewers for verification.
No backend policy or public interface changed.
