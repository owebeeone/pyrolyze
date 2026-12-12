# Include the releasing component in the occupancy check

The [State reviewer](TransactionalWrapperRecovery-ReviewState-3.md)
reported GO on `665c553`. The [Code reviewer](TransactionalWrapperRecovery-ReviewCode-3.md)
verified all earlier cases but reproduced a premature capacity error
when the releasing component owns the original status bar. Both found
no new architectural cause. The final local correction keeps the same
grouping, attachment lookup and validation boundaries.

| Finding | Disposition | Closure test |
| --- | --- | --- |
| Code P2-28 | Include the discovery owner's committed output alongside that of the admitted children. | Move the original bar into the releasing component. Check both label variants, orders and ownership arrangements for five errors, one replacement and stable effects through repair. |

Repeat the free slot and action controls, posted and synchronous.
