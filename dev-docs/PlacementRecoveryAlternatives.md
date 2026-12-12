# Simpler placement recovery

**Decision note, 12 December 2026. Proposed for discussion.** The operator
asked for a comparison of simpler long-term approaches. This analysis
leaves Pyrolyze, its tests, Qt, Tk and Grip unchanged. The latest
[implementation review](TransactionalDescendantRecovery-ReviewCheckpoint.md)
remains NO-GO.

## Recommendation

Make the outcome depend on the accepted layout and the proposed changes
in declaration order. For the same inputs, changing the order of scheduler
callbacks should preserve the layout, effects and set of errors. Start by
separating three questions in Transactional Mode.

1. **Who changed this slot?** These revisions can compete for it.
2. **Who must run again?** A parent can withdraw a child, so the parent
   may need to run even when it made no competing change.
3. **Which error did we report?** A check can find two conflicts and
   deliver just one diagnostic.

For example, two children each propose a status bar. Their parent also
controls the center of the window. The parent can recover the center while
both children still fail. Keep the original bar, publish the recovered
center and report the outstanding status conflict once. If the parent
actually withdraws one bar and validation accepts the replacement, there
is no outstanding status conflict.

The [recovery design](AuthoredContainerMountRecoveryDesign.md) already
calls for one read-only placement decision. The concrete gap is that
the scheduler reconstructs parts of that decision from the results of
retries. Give it an explicit outcome for each disputed placement. Keep
native writes, component execution and effect delivery in each runtime.

## Why the latest fixes keep exposing another case

[Attachment validation](../src/pyrolyze/runtime/authored_mounts.py)
collects every competing attachment key to protect the layout. It uses
the first failure for the exception message.
[Transactional scheduling](../src/pyrolyze/runtime/context_state_lcm/render_context.py)
uses the whole key set in `_PendingCapacityConflict.matches`. A message
about the center can therefore count as delivery of the status error.
Separately, `_recover_independent_placements` adds a parent to the retry
participants. A successful parent then counts toward clearing the
children's outstanding conflict. Both shortcuts lose information.

I replayed the [capacity fixture](../tests/test_authored_rejection_groups.py)
on Transactional Qt offscreen at `6cc5f0e` (runtime from `d20313b`).
A temporary harness varied the fixture in memory and recorded diagnostics,
central content, status identity and effects through menu repair. Each
row covers both setter orders, two wrapper positions, two ancestor
update variants and both posted and synchronous delivery. The parent
case also varies nesting. Counts include the earlier setup errors.

| Scenario | Runs | Center and bar after repair | Status errors seen / expected | Total seen / expected per run |
| --- | ---: | --- | --- | --- |
| [P2-31](TransactionalDescendantRecovery-ReviewCode-4.md), center reported first | 16 | Panel, original | 0 / 1 | 6 / 7 |
| [P2-50](TransactionalDescendantRecovery-ReviewState-4.md), parent succeeds | 32 | Plain, original | 0 / 1 | 6 / 7 |
| Retry blocked by a missing route | 16 | Panel, original | 1 / 1 | 7 / 7 |
| Retry confirms the competing bars | 16 | Panel, original | 1 / 1 | 6 / 6 |
| Withdrawal makes replacement valid | 16 | Plain, replacement | 0 / 0 | 5 / 5 |

The same center appears in the second and fifth rows, with opposite
diagnostic obligations. The first and fourth rows have the same visible
result, yet the first loses a diagnostic. All 96 replays agreed within
their row. These observations show a reproducible classification error.
They do not establish scheduler randomness, Direct Mode behavior or
performance. The reviewers tested their two candidate corrections in
isolation. A combined revision still needs verification.

## Alternatives

| Approach | What becomes simpler | Cost and counterexample |
| --- | --- | --- |
| Apply both focused patches | Smallest change for the two known failures. Track the reported key and exclude retry-only parents from the writer set. | Leaves separate branches to infer outcomes across drains. Use these fixes as the first test of the proposed separation. |
| Reject the whole window on any error | One rollback decision per host. | Would discard valid center, menu and effect updates. Requires changing the [independent recovery requirement](AuthoredContainerMountRequirements.md). |
| Rerender only the latest state | Fewer intermediate attempts. | A permanently missing menu target can still block a valid swap. A fresh notification alone cannot decide which work survived. |
| Use [collections or priority](AuthoredContainerMountCollections.md) | Converts some capacity disputes into ordinary presentation decisions. | Changes which children appear and requires a lifecycle policy for displaced children. Missing names, provider changes and Tk geometry conflicts remain. |
| **Decide each affected placement explicitly** | Both modes can use one rule for dependency groups and diagnostics. Preserves the current caller contract. | Requires stable identities through retries and careful handling of retained children. Limit work to affected scopes and replace existing inference as each step lands. |

One combined exception per rejected group could be easier to read if it
listed every cause. It would still require identifying which conflicts
survived and which were already reported. Keep the public error format
stable during the first experiment.

## Smallest useful experiment

Start with a pure decision function over the pending conflict and the
observed result of a retry. Identify a dispute by logical host, keyed
attachment and competing invocation revisions. Preserve the same identity
across retries. A new proposal on the same slot can raise its own error.
Store the original diagnostic as data without retaining widgets or
tracebacks. Capture the key actually reported alongside the full set of
keys needed to protect the layout.

| Evidence about that dispute | Action |
| --- | --- |
| Validation accepts the corrected placement or the disputed proposal is withdrawn, retired or superseded | Clear the old dispute. Check any new proposal independently. |
| The same dispute has already been reported | Suppress a duplicate. |
| A joint retry can still settle it | Carry it to that retry, including any parent needed to withdraw content. |
| Both writers remain rejected and no retry remains, even if another error prevented rechecking the slot | Report the outstanding conflict once. |

An unrelated success or error provides no evidence for clearing the
dispute. Replay the table above against this function before changing
publication. Require it to replace the role-subset and participant-success
tests. If it needs another set of exceptions for particular component
shapes, revisit what the validator records.

Then use the same explicit placement facts in both modes where they
overlap. Build on `PlacementPlan` and the existing attachment keys.

- Record old and proposed destinations, failed lookups and forwarding
  dependencies before validation. Keep moves and one revision's outputs
  together. Include covered descendants and host-wide constraints.
- Validate the full proposed layout for each affected host. Restore the
  accepted contributions of rejected groups and recheck the survivors
  together before native writes. If restoration reveals a dependency,
  merge the affected groups or exclude rejected work. Every repeat must
  make progress.
- Let [Direct](../src/pyrolyze/runtime/direct.py) reuse prepared output and
  [Transactional](../src/pyrolyze/runtime/context_state_lcm/render_completion.py)
  retry under corrected parent inputs when necessary. Account for every
  admitted revision. Fire effects once on publication. A new Grip
  notification during rendering must still schedule a refresh. This
  proposal adds no requirement to freeze all intermediate reads.

Keep this incremental. Stop after the diagnostic change if the next
extraction would only duplicate the existing runtime decisions. Before
sharing more code, demonstrate the same decision on paired fixtures for
valid swaps, missing routes, independent updates, retained state and
host-wide constraints. Preserve the ordinary row fast path. Compare
sparse and bulk updates on 1,000 plain and Grip rows against each mode's
own clean baseline, with Edifice for context. Measure recovery separately.
Investigate Direct slowdowns above 5% and Transactional slowdowns of 10%
or more under the existing design. No timings were collected here.

The [earlier implementation findings](TransactionalMountRecovery-ReviewCheckpoint.md)
and deferred equivalent-advertisement case remain separate. Passing the
two diagnostic cases alone would not establish release readiness.
