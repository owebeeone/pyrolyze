# Placement recovery corrections

Both [Code](PlacementRecoveryFollowup-ReviewCode.md) and
[State](PlacementRecoveryFollowup-ReviewState.md) returned NO-GO at
`5222a134770b19bdeb4360196784d83b90d74fe3`. They verified the original
cases. Five blocking reports identify four defects. Both independently
found the retained Direct reader. This is one bounded correction to the
[review brief](PlacementRecoveryFollowup.md). The public interface,
scheduler policy, capacity rules and backend pins remain unchanged.

| Report | Disposition | Closure in `tests/test_authored_placement_plan.py` |
| --- | --- | --- |
| Code P2-32 | Follow subscriptions through clean Direct calls at the same native host. | `test_retained_wrapper_forwards_provider_placement` with Direct. Exclude the competitor and admit an independent menu in both orders and positions. |
| State P2-53 | Same correction as Code P2-32. | The Direct wrapper test also requires one valid repair, with reader effects zero then two. |
| Code P2-33 | Inspect moved directives under unchanged lexical scopes while keeping independent calls separate. | `test_retained_invocation_uses_proposed_grid_selector` with a constant override. Keep row zero, protect one and allow three. |
| State P2-51 | Record the temporary need to read a provider separately from numeric revisions. Reset on consumption and on every attempt exit. | `test_transactional_retire_queued_reader_with_override_change` in both orders. Remove the reader without its pending effect and remount cleanly. |
| State P2-52 | Follow Transactional parent stream links to the changed source. A concrete override terminates the chain. | `test_retained_wrapper_forwards_provider_placement` with Transactional fallback and menu controls, both positions and setter orders. |

The added cases reproduced the competing updates and retirement exception.
All 66 provider wrapper, grid and retirement permutations passed in an
isolated candidate before submission. Independent verification is required.

## Separate observation

In the same probe, an explicit inner `None` on Direct yielded literal
`None` on baseline `6cc5f0e` and the review revision. Transactional Mode
inherits the parent. This affects apps using that value to request inheritance.
Clarify the portable override contract and test it in both modes before
changing Direct semantics. This parity difference predates the patch and
does not block tracking changes to the providers each mode actually reads.
