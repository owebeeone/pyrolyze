# Validate competing replacements with their releasing parent

[Code](TransactionalDescendantRecovery-ReviewCode-2.md) reported GO on
`ee8cf88`. [State](TransactionalDescendantRecovery-ReviewState-2.md)
closed the original cases but found a provisional capacity diagnostic
when a helper also replaces a bar whose presence its parent controls.

| Finding | Disposition | Closure check |
| --- | --- | --- |
| State P2-48 | Link the retained parent back to a failed replacement group when validation confirms a capacity dependency. Let the joint retry own the outcome. | Give the helper two distinct status bars under the visibility argument. Require five diagnostics, one effect and the final replacement through repair. |

Keep coverage for an actual conflict with no retry. Recheck child removal,
handoff and effect-only controls on both delivery paths.

Both reviewers separately observed a pre-existing case where a tooltip
change on the waiting child's bar yields an extra diagnostic in four
reversed, non-nested variants. Effects and replacement survive. The same
case fails on the original baseline. Both reviewers' in-memory checks
suggest reading the current accepted host when resolving attachments.
Investigate stale host identity separately. It does not block the
requested descendant ownership correction.
