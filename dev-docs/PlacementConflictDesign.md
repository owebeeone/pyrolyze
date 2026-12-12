# Deterministic placement conflict reporting

**Draft for independent review, 12 December 2026.** The operator requested
a simpler recovery method, design review, a Transactional prototype and
the [96 replays](PlacementRecoveryAlternatives.md). Extend the useful
parts to Direct and run the performance matrix if the prototype works
and removes complexity. Work is limited to Pyrolyze core, its tests
and developer notes. Backends, compiler, Grip, Edifice and benchmark
infrastructure are references. No public API or presentation policy changes.

This refines the diagnostic step of the [recovery design](AuthoredContainerMountRecoveryDesign.md)
under the [mount requirements](AuthoredContainerMountRequirements.md).
The [latest review](TransactionalDescendantRecovery-ReviewCheckpoint.md)
found two ways a confirmed status error can vanish. For identical
admitted changes and declaration order, reversing setter order or using
posted delivery should preserve the resulting layout, effects and
diagnostic counts. This does not freeze mid-render state or reorder events.

## Three questions, three sources of evidence

1. Which revisions changed this placement? Use the individual host diffs
   already used for grouping. For the reported attachment select the
   admitted writers whose changes include that exact keyed role. A
   revision spanning roles stays atomic. An ancestor that can withdraw
   retained output participates as a writer only for its own changes.
2. Who must retry? Keep the scheduler's existing transitive claims,
   including withdrawal parents and waiters. Use the full set of failed
   roles to protect layout. Adding a retry link must never add a writer
   to an existing diagnostic.
3. What did we report? At validation preserve the first failing
   attachment key alongside the complete failed set. Keep today's
   first-error message and chaining. Only an error selected for delivery
   for the same retained host and exact reported key can stand in for
   a pending conflict in that joint retry. A concurrent center failure
   containing status in its protected set cannot do so.

### When discovery wakes another component

A single probe can include several writers. Use its aggregate diff for
grouping. For diagnostic ownership, identify the contributions to the
reported key on the projected host before rollback. When a waiter ran,
associate each contested attachment with the boundary that emitted it,
using the staged output roots and the existing admitted waiter records.
Prefer the innermost independently admitted contributor when roots overlap.
Exclude a releaser that contributed only to a different key. Preserve
the waiter’s own admitted revision. If projection obscures that mapping,
report the confirmed error immediately rather than giving a guessed owner
the power to clear it. Limit this inspection to disputed groups with
waiters. Do not evaluate any component again to attribute a failure.

If A frees menu, B wakes and adds menu and status, and C replaces status,
the status writers are B and C. A still participates in the retry. With
a missing route blocking validation, superseding A leaves one outstanding
status error. Superseding B clears the old dispute. Test both outcomes
under posted and synchronous delivery.

## One decision at the end of a drain

Use one rule for fresh provisional disputes and previously deferred ones.
A provisional dispute arises only where recovery already defers a capacity
error against a retained parent's output. Keep the original failure on
immediate delivery. Across drains carry just the host slot, reported key,
weak writer references with admitted revisions and diagnostic text. Use
the existing root-local lifetime and retirement cleanup. Never retain
staged widgets or traceback chains. For a retry use the admitted revision
from failure accounting, including a rediscovered waiter. A new request
while rendering leaves the admitted revision in force for that drain.

- Settle the old dispute when a writer publishes, retires or is superseded
  on the next attempt. Fresh conflicts on new proposals stand independently.
  Parent success alone cannot settle a child dispute.
- For still-failed writers of the same revisions, match a delivered
  diagnostic only within their retry on the same host and reported key.
  If the same dispute recurs provisionally, coalesce it once. Separate
  disputes on other hosts or subsequent revisions remain reportable.
- Defer only while all unresolved writers are scheduled together for
  another attempt. Otherwise emit once, even when another route prevented
  revalidation. This decision never schedules work. Preserve the existing
  reconcile-before-report ordering for posted delivery and synchronous
  error grouping.

Keep scheduling, publication, validation order and independent recovery
unchanged. Replace the role-subset match and parallel settlement paths.
Use a small testable decision on existing facts. Avoid an event log,
a full-tree traversal, or a second source of scheduling truth.

## Proof and limits

First reproduce Code P2-31 and State P2-50 on the current fixture, then
require the entire table in the alternatives note including effects,
one status error for unresolved disputes and none after a valid withdrawal.
Exercise both drains, order variants, and menu repair. Test separate
keys, supersession and retirement. Run focused and full regressions.

Require a single decision site, removal of the parent-as-writer inference
and no additional ordinary-row traversal before extending. Direct has
no deferred capacity queue. Share the validator distinction and the
actual writer selection where it simplifies Direct's existing role
grouping. Preserve its immediate delivery and staged output. Avoid
introducing a parallel retry mechanism. Exercise Direct's own independent
group failures and successful swaps. Apply the performance checks in the
recovery design against the clean pre-prototype baseline, including the
5% Direct and 10% Transactional investigation thresholds.

Earlier unrelated findings and the explicitly deferred equivalent
advertisement case retain their dispositions. This review decides whether
to prototype this design. It cannot establish release acceptance.
