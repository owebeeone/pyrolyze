# Native backend repository split — round 1 remediation

Baseline Pyrolyze source is `10f03b703c361c2de9a57a00f8f0fecd079e1bcb`.
Round 1 reviewed an uncommitted plan snapshot with SHA-256
`051ee20d14c7e9f782ff4e4f1f63c35b819f64efc905b4b5aa4476600bd1c39e`.
The single remediation edit produced the round 2 snapshot with SHA-256
`437dc143316286a3f6f3c78d515e56f97e251c54c9285c065f4fd6273b54e55b`.

| Finding | Disposition | Closure check |
| --- | --- | --- |
| Consistency P2-1 | Phase 1 builds the unpublished, toolkit-free discovery candidate. Phase 2 consumes it. | Walk the milestones and verify ordinary resolver installs and dependency checks can happen before extraction. |
| Consistency P2-2 | Supersede the AppKit in-core packaging clauses for this split, preserving A1–A6 and optional A7. | Walk A6 using the standalone package, canonical imports, and revised installation matrix. |
| Safety P2-1 | Define the unqualified and paired upgrade paths, with separate approval for a breaking migration. | Trace both upgrades from the prior bundle through default Qt and a legacy import, including the pinned fallback. |
| Safety P2-2 | Rehearse provider-first publication and retain a staging stop condition. | Inject interruptions and verify the pinned fallback, artifact checks, and resume through final core publication. |
| Safety P3-1 | Check released dependency artifacts through the intended indexes. | Verify wheel-only resolution and record origins without editable or local candidate dependencies. |

The reviewers verify these closure checks against the revised plan. The actual
install, upgrade, and release simulations are future implementation gates.
