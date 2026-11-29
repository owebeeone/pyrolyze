# Native backend repository split review checkpoint

**Status: Accepted at the round 2 draft digest below after Consistency and
Safety both reported GO. This accepts the implementation plan only.**

Pyrolyze source baseline: `10f03b703c361c2de9a57a00f8f0fecd079e1bcb`.
The [plan](NativeBackendRepositorySplitPlan.md) is uncommitted. The review loop
used hash-recorded draft snapshots in place of committed checkpoints.
Other working-tree changes were outside the review.

| Round | Draft SHA-256 | Consistency | Safety |
| --- | --- | --- | --- |
| 1 | `051ee20d14c7e9f782ff4e4f1f63c35b819f64efc905b4b5aa4476600bd1c39e` | [NO-GO](NativeBackendRepositorySplitPlan-ReviewConsistency.md) | [NO-GO](NativeBackendRepositorySplitPlan-ReviewSafety.md) |
| 2 | `437dc143316286a3f6f3c78d515e56f97e251c54c9285c065f4fd6273b54e55b` | [GO](NativeBackendRepositorySplitPlan-ReviewConsistency-2.md) | [GO](NativeBackendRepositorySplitPlan-ReviewSafety-2.md) |

Both reviewers independently identified the conflict between the existing
AppKit in-core packaging and the standalone repo. The Consistency review
also blocked on the Phase 1 wheel sequence. The Safety review blocked on
ordinary bundled-user upgrades and interrupted publication. The
[remediation plan](NativeBackendRepositorySplitPlan-RemPlan.md) records the
corrections. Each reviewer verified closure against the same revised draft.

The Phase 1 isolated-wheel proof, runtime and artifact tests, and release
rehearsals remain pending. The plan requires separate approval for the
proposed breaking upgrade behavior before public release.
