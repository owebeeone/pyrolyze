# Transactional mount recovery review checkpoint

**12 December 2026 · NO-GO for the Transactional correction and broader release.
GO for the isolated priority experiment only.** The two independent reviewers
examined the same final core revision `6490ce9c32859446d68eca75fbc329d4f6a7ea0e`.
The branch remains local. The experiment has no production registration.
No runtime implementation was accepted by this review.

## Scope

The [operator brief and correction](TransactionalMountRecovery.md) cover
Transactional core, its tests and the [priority experiment](AuthoredContainerMountCollections.md).
The base is `cf536d6a4daefc42e7c59fcc8fbcc4f9521df133`. The unchanged
reference revisions are Qt `ab1a870327d6d11b474c54d5529a31ac83210598`,
Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` and Grip integration
`c09765e1df7ae6ac168c51bbedd87c6000a20c57`.

## Review history

| Core commit | Independent reports | Merged decision |
| --- | --- | --- |
| `4c99ee820d6841ebb2fb8c1a44da2f13065776ee` | [Code](TransactionalMountRecovery-ReviewCode.md), [State](TransactionalMountRecovery-ReviewState.md) | Original State P2-26 closed. Both reviewers found that parent replay could consume independent child work. Four findings led to the [first correction](TransactionalMountRecovery-RemPlan.md). |
| `f74fa2df9b4ff04494d6391b93366c63b12c7fd5` | [Code](TransactionalMountRecovery-ReviewCode-2.md), [State](TransactionalMountRecovery-ReviewState-2.md) | Four closed. Both independently found equivalent argument values bypassing retention. State also found revival of an unrelated rejected child. Three IDs led to the [second correction](TransactionalMountRecovery-RemPlan-2.md). |
| `6490ce9c32859446d68eca75fbc329d4f6a7ea0e` | [Code](TransactionalMountRecovery-ReviewCode-3.md), [State](TransactionalMountRecovery-ReviewState-3.md) | Both confirmed all prior focused cases closed. Two distinct P2 failures remain, each independently reproduced in both setter orders on the ordinary host. |

Fresh reviewers replaced the previous pair after each change to the
execution path. Neither final reviewer identified a new architectural
cause. Both remaining blockers violate the existing requirement that
unrelated errors preserve valid work and that each failure is reported
once. No additional adapter, compiler or infrastructure requirement emerged.

## Disposition at the remediation limit

Two correction rounds are complete. The following cases require a decision
on further work. They concern the same ownership and scheduling design.
No third patch was applied.

| Finding | Observed failure | Recommended correction and closure check |
| --- | --- | --- |
| Code P2-15 | An unchanged event callback arrives as a pending binding and compares unequal to its committed dispatcher. Two independent actions disappear. | Compare the callback's effective binding and owner across both representations without publishing pending state. Check all three actions, both child effects and one missing-menu error. Repeat the retry case and verify genuine handler changes and rollback. |
| State P2-33 | A posted retry forgets which nested child already failed. It repeats the menu error and loses the latest central widget. | Carry the failed revision and its owning call into the scheduled retry. Verify both orders and extra drains with the latest central widget, parent status, one error per failure and no rejected effects. Exercise a blocked menu, fresh input, changed arguments and retirement. |

The [previous review](AuthoredContainerMountRecoveryImplementation-ReviewCheckpoint.md)
has six additional open release blockers. Code P2-9, Code P2-11, State
P2-25 and State P2-27 concern Direct. Code P2-10 and State P2-28 affect
both modes. The separate State 5 P2-12 deferral remains unchanged.

## Verification

The final core test partitions passed 144, 165, 153 and 1,544 tests.
Qt passed 481, Tk passed 79 and Grip integration passed 41. Total
**2,607 passed**, eight skips, one expected failure and a Tix deprecation
warning. Both reviewers also ran the 91 focused tests and all four
priority recovery variants. Their additional probes exposed the two
remaining failures. The timing matrix predates this correction. No
performance or release approval is implied.
