# Authored container mount requirements review checkpoint

**Status. Accepted at Pyrolyze `2d3c1a01745ccb42c46872f7fc3bd6fd5a46f40c`
after both Consistency and Safety reported GO. This accepts the requirements
draft only.**

Review completed 11 December 2026 (Australia/Sydney).

## Scope and revisions

The reviewed package is the [requirements draft](AuthoredContainerMountRequirements.md) and its
developer-docs index entry. It covers multi-root authored `with` containers,
explicit mount exposure and forwarding, and opt-in live Grip theming with
one shared schema. The original task asked for requirements and illustrative
examples, followed by a commit and the review loop. Existing runtime, tests,
Grip, and backends supplied reference evidence. The unrelated window changes
in the Pyrolyze working tree were outside the review.

| Review | Pyrolyze revision | Consistency | Safety | Disposition |
| --- | --- | --- | --- | --- |
| 1 | `6cde9cf7951a53fe0b09020ec6efad775a5b029b` | [NO-GO](AuthoredContainerMountRequirements-ReviewConsistency.md) | [NO-GO](AuthoredContainerMountRequirements-ReviewSafety.md) | [Remediation 1](AuthoredContainerMountRequirements-RemPlan.md) |
| 2 | `6d4756e31d9abf2d069b5c1d85dd4b976a29d810` | [NO-GO](AuthoredContainerMountRequirements-ReviewConsistency-2.md) | [NO-GO](AuthoredContainerMountRequirements-ReviewSafety-2.md) | [Remediation 2](AuthoredContainerMountRequirements-RemPlan-2.md) |
| 3 | `738c792d8369f4fb6175b4ec045c7b1af8083338` | [NO-GO](AuthoredContainerMountRequirements-ReviewConsistency-3.md) | [NO-GO](AuthoredContainerMountRequirements-ReviewSafety-3.md) | [Non-architectural remediation](AuthoredContainerMountRequirements-RemPlan-3.md) |
| 4 | `2d3c1a01745ccb42c46872f7fc3bd6fd5a46f40c` | [GO](AuthoredContainerMountRequirements-ReviewConsistency-4.md) | [GO](AuthoredContainerMountRequirements-ReviewSafety-4.md) | Requirements accepted |

The reference revisions were fixed across all rounds.

| Reference repository | Revision |
| --- | --- |
| Grip Pyrolyze | `dcce831e405a47e64a197e3793438287a38cbb89` |
| Pyrolyze Qt 6 | `5ab783fa59728b7de0e5f1dc11ef2a8b25e24f59` |
| Pyrolyze Tk | `bef81a99b1ba996b6f677f86743e65598ed79b8d` |

## Review outcome

The reviewers independently converged on three compatibility findings.
Existing single-root calls must retain their native-local attachment behavior.
Ordered selector alternatives must retain their priority when a component
adds roots or exposed mounts. Inferring a default chooses a root and applies
its native attachment rules separately to each child.

The other corrections define anchor order, reject determinable incompatible
attachment changes before apply, cover independently updated forwarded
hosts, and isolate theme updates from unthemed peers. Round 2 identified one
new architectural root cause at the forwarded-target validation boundary.
Both Round 3 reviewers classified the remaining corrections as
non-architectural, so the third remediation used the review loop's narrow
exception. Both reviewers confirmed closure against the same final revision.

The five Python example blocks passed syntax checks and the requirements
references resolve. Runtime and Qt 6 and Tk acceptance scenarios are
future implementation checks. The shared theme fields, provider interface,
and backend registration remain open design decisions.

## Separate reference finding

The mount reference lists `name=` and demonstrates a bare string selector.
The public signature takes `key=` and the selector validator requires typed
selectors. Copying the reference example can fail before routing. A separate
guide edit could use `mount_key(...)` and correct the documented signature.
The accepted draft uses the typed form, so the reference issue does not
block this checkpoint. [Mount reference](../docs/user/Mount_And_Mount_Points.md#advertising-mount-points-advertise_mount), [public API](../src/pyrolyze/api.py).
