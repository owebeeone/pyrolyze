# Recovering authored placements and queued updates

**Design amendment for review.** The operator requested a focused design
for the three [round 7 findings](AuthoredContainerMountImplementation-ReviewCheckpoint-7.md)
and no serious performance regression. This document refines
[candidate membership](AuthoredContainerMountDesign.md#candidate-membership)
and the two runtime application paths. It replaces no public rule in the
[requirements](AuthoredContainerMountRequirements.md). This review covers
Pyrolyze design documents only. Core code and tests, the compiler, Qt, Tk,
Grip and benchmark tooling supply reference evidence. Implementation and
release acceptance remain separate.

Two decisions belong at different points in the update. Before validating
placements, record which proposals can affect each other. At completion,
account for the queued revisions that the attempt took responsibility for.
A parent may run without visiting a queued child. An attachment can fail
inside a panel before the enclosing window has been checked.

## One placement decision for both modes

Use a shared, read-only planner in core alongside
[authored routing](../src/pyrolyze/runtime/authored_mounts.py). Each runtime
supplies staged emissions and accepted projections for one render root.
The planner returns groups of dependent revisions, their validated
placements or rejection, and the original diagnostics. The runtime owns
execution, resource lifetime and publication. An exception carries the
diagnostic. The attempt owns the placement information through rollback
and independent recovery.

### Capture before checking

1. Admit pending boundaries and their revisions, including descendants
   covered by an ancestor. Use the logical invocation, slot and key path
   to identify each contributor. Keep the owner of each queued change
   distinct from the enclosing component that happened to render it.
2. As each affected layout emits, record the ordered native roots at
   their insertion sites before routing caller children or validating
   nested hosts. Record the enclosing host, effective selectors including
   inherited directives, native kinds and relevant attachment arguments.
   Link each nested host to the outer contribution that introduced it.
   Map a retained host to its accepted identity. Give a new host a
   candidate identity under its owner. Treat the application root as a
   distinct host with the entry point's existing root policy.
3. Compare the accepted and proposed emissions at the enclosing slot or
   replaced subtree. Keep both sides of removals, replacements and moves,
   even across different invocation sites. A first insertion has an empty
   accepted side. Resolve its proposed roles in the actual host's ordered
   projection using the [mount engine](../src/pyrolyze/backends/mountable_engine.py).
   No previously mounted child is needed to locate the insertion.
4. Retain the full requested route, lookup scopes including misses,
   forwarding steps, anchors and enclosing placements. Record an unresolved
   request as a pending failure while collecting the other affected
   contributors. Discover additional pending boundaries until the affected
   scopes stop expanding. A provisional miss can resolve when a pending
   provider supplies its new destination. Decide validity only on the
   complete proposal.

A known outer placement survives an inner error. For example, a scroll
area may reject a second child at its own `widget` mount. Keep that cause
and the caller's selector. The same proposal may also add a status bar
to its window. Record that claim even when the scroll area appears first.
This requires collecting outer emissions before descending into validation.
Direct must pass the actual enclosing host into new nested calls even
when they lack a previous fiber. Transactional must retain those facts
outside fields that rollback restores.

### Decide what succeeds together

Use the engine's attachment identity, including host, mount point and
keyed instance values. Index pending writers by the placements they add,
remove, reorder or change, including old and new destinations. Link
contributors that compete for the same placement, change a lookup another
uses, or participate in a shared constraint. Include host-wide rules such
as Tk geometry conflicts. A move, its displaced content and all outputs
of one indivisible revision stay together. Follow links transitively.
Two readers of an unchanged destination can remain independent.

Sharing a window identifies candidates to inspect. A property-only or
effect-only revision with unchanged attachment facts can survive a
different slot's rejection. A property that requires remounting counts as
a placement change. Use the accepted owner, inputs and providers when
checking whether a covered child can run independently. If it needs a
rejected parent change, keep it with that change. Where the engine cannot
narrow a conflict, keep possible competitors together within the affected
scope. Preserve the existing missing-planning diagnostic on older hosts.
The narrow equivalent-advertisement deferral in round 5 State P2-12 stands.

Validate the proposed final sets before any native writes or publication.
Reject each failing group as a unit. Restore its accepted contributions
in the projection, then revalidate surviving groups together, including
retained content and all constraints. If restoration exposes another
dependency, merge the affected groups and recompute before applying.
Each step grows a group or excludes failed work. Preserve independent
successes and report each original failure once. Never choose an arbitrary
winner between competing additions.

[Direct](../src/pyrolyze/runtime/direct.py) reuses staged bodies, commits
only accepted frames and synchronizes each affected host with its complete
accepted set. Discard unused preparations once. A queued child that needs
different inputs after rollback uses a fresh attempt against the accepted
parent. [Transactional completion](../src/pyrolyze/runtime/context_state_lcm/render_completion.py)
can roll back a combined attempt and prepare independent groups again
under the same admitted input hold. Rebind retained host references after
each publication. Keep effects and cleanup tied to actual outcomes.
Preserve normal [runtime failure and effect timing](../docs/user/Runtime_Modes.md)
including ordinary body failures and faults after native application starts.

## Finish every admitted revision

In the [Transactional scheduler](../src/pyrolyze/runtime/context_state_lcm/render_context.py),
carry the admitted revision with each boundary taken from the queue,
including transitive entries from `take_covered`. Keep that responsibility
through queue promotion, grouping, rollback and recovery. Before publishing,
include any skipped child that might affect the same placement in the
combined decision. A later catch-up cannot repair an invalid publication.

At every reusable exit, including successful parent completion, reconcile
all admitted entries against the installed owner and committed handled
revision. Apply these checks in order.

| Observation | Disposition |
| --- | --- |
| The accepted layout retired the original instance | Release its work without transferring it to a replacement. |
| The committed handled revision covers the admitted one | Finish that revision once. Preserve any newer outstanding request. |
| An ordinary body failure prevented this revision | Keep the existing runtime's body-failure and retry behavior. |
| Placement validation rejected the group | Keep its participants dirty and apply the group retry rule below before releasing their links. |
| An installed child still has unhandled work | Return its latest outstanding revision to the normal scheduler once, merging with pending or deferred entries. |

Use the committed outcome even if a post-commit callback throws. Requeue
without incrementing the requested revision. Preserve grouping and queue
order, and drain or post outstanding work without another user event.
A queued successor may supersede earlier input. A parent visit alone
never acknowledges a child. Direct applies the same accounting to its
dirty batch and scheduled revisions, including arrivals during failure
cleanup. Keep existing retirement and quarantine behavior for unusable roots.

### A newer input can repair a rejected exchange

Suppress automatic retries of the unchanged **placement proposal**.
An attempted proposal includes each participating instance and the
revision actually used for it. During rollback, retain the failed group's
dependency links and attempted revisions through cleanup, release of
held state changes and promotion of deferred requests. Release discarded
frames and tentative resources normally. Keep only scheduling information
for the unresolved group.

Before finishing the outer operation, compare those revisions with
outstanding requests, including fresh work already queued or posted
during preparation or cleanup. If a member has newer input, transfer
the still-needed group links to its pending refresh. Include every
still-installed, unhandled participant in that dependency chain, even
when its own revision is unchanged and individually suppressed. Use
each member's latest revision. Merge overlapping requests once and
recompute dependencies against the current accepted layout before
validation. Recheck membership when the refresh runs. Exclude retired
instances and use committed output for participants already handled.
An independently queued refresh cannot run ahead of this handoff.

A changed proposal gets one attempt. If it still fails, report that
failure once and repeat the handoff check only for genuinely newer
input. With no successor, leave the group unscheduled under the existing
retry rules. Release the links once that decision or the handoff is
complete. Unrelated notifications do not restart a failed group.

For example, A owns the central label and B owns a menu. Both propose
moving to the single status slot. During preparation B changes its
request to central. If the input hold defers that change, reject the
duplicate status proposal and retain both original widgets. On release,
reconsider A's move to status alongside B's move to central. B alone
would collide with A's old label. Together the two moves are valid.

## Implementation checks

Replay the [Code](AuthoredContainerMountImplementation-ReviewCode-7.md)
and [State](AuthoredContainerMountImplementation-ReviewState-7.md)
examples in both modes, setter orders and app or nested ownership forms.

| Finding | Required observation |
| --- | --- |
| Code P2-1 | After rejection recovers an independent menu, reset parent and child together. The menu disappears and effects are `[0, 1, 0]`. Repeat with a tooltip, an already handled child, removal and a newer notification. |
| Code P2-2 and State P2-16 | Introduce a failing panel into an empty location or replace ordinary or authored content. Retain accepted widgets, withhold a conflicting central or status addition and its effect, and apply the independent menu and tooltip once. |
| Code P2-3 and State P2-17 | Overflow a group box layout or scroll area child. Retain the routed child, original diagnostic and correct outer exclusions. Verify an independent menu, a competing status bar and later valid updates. |

For Safety P2-1, force the deferred exchange above on the posted path
in both modes and queue orders. Expect one status rejection, then A at
status and B at central with one effect each, no rejected effects and
no further work on an extra drain. Repeat with B requesting a different
status widget that still conflicts. Expect one report per distinct failed
proposal and no further retry. If the newer valid input is incorporated
before validation, the intermediate rejection is unnecessary.

Check posted delivery, an extra drain and subsequent recovery. Retain
the existing first-use valid exchanges, forwarded moves, simultaneous
conflicts, empty-root policy, legacy-host, Tk geometry and Grip refresh
controls. Include an overlapping multi-host move and verify one logical
cleanup. A rejected candidate must leave its previous UI usable.

## Performance acceptance

Keep the ordinary property-update path cheap. Reuse existing dirty and
coverage information. Allocate placement records only for affected work,
reuse clean projections, and index by scope and attachment. Avoid a new
full-tree walk per revision, pairwise scans of unrelated siblings and
repeated body evaluation to discover roles. Measure body calls, planned
hosts and recovery attempts separately from timed runs.

Compare each runtime to its own clean pre-amendment implementation
`27681d68b482717246de157cf329bd4ed6ff170f`. Use the same source fixtures,
machine, interpreter, dependencies, GC and display settings. Record pins,
import paths, raw samples, medians and absolute and relative changes.
Alternate baseline and candidate in fresh serial processes, reversing
order across pairs. Keep correctness, widget identity, subscription and
teardown checks enabled on both sides.

- Repeat the [1,000-row matrix](DirectModeDesign.md#1-motivation--benchmark-provenance)
  for plain and live Grip mounts, sparse state and Grip updates, and bulk
  updates. Report Edifice alongside both modes as context.
- Time successful authored-panel property changes and placement exchanges
  with unrelated siblings. Measure rejection and recovery separately on
  equivalent successful controls. For previously failing cases verify
  correctness and report candidate cost separately.
- Use the [visible Qt latency cases](QtUpdateLatency.md) to check redraw
  impact separately from offscreen timings.

The operator considers up to **5% slower in Direct Mode** generally
acceptable. Compare each workload's median elapsed time with its Direct
baseline. Investigate a slowdown above 5%. Transactional Mode retains
the proposed investigation trigger of 10% or more against its own
baseline.

In either mode, investigate visible responsiveness loss at any percentage.
Repeat flagged comparisons in at least three matched pairs and examine
run-to-run spread and milliseconds lost. Resolve serious regressions before
implementation acceptance. This design review establishes no performance
result.
