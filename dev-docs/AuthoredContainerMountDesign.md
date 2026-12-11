# Authored container mount design

Status — draft for discussion.

The [accepted requirements][requirements] define the behavior of multi-root
authored `with` components. This draft proposes one route resolver for
Direct and Transactional Mode, with each runtime retaining its own render
and native application path. The [review checkpoint][checkpoint] records
the requirements revision.

The deliverable here is the design for Pyrolyze's authored-container,
routing, and preparation changes. Current runtime and compiler code, Grip,
the native backends, and test infrastructure are references for this draft.
The workspace panel is the first example. Its header, body, and footer are
siblings, and callers can add content to each through the same `with` block.

## Where the single-root assumption lives

| Path | Current behavior | Proposed change |
| --- | --- | --- |
| Transactional Mode | `ContainerSlotContextStateMgr.helper_root()` identifies one root and `build_committed_ui()` appends the caller's body to it. | Collect the eligible roots in order and stage the caller contributions separately until routing is complete. |
| Direct Mode | `_render_fiber()` expects one root emission for an authored container, passes the complete caller body down to it, and uses `_BodyAdoption` when that root changes. | Prepare the affected emissions before native reconciliation and match the caller's children by their existing logical identities as their native placements change. |
| Mount engine | The native advert router matches selectors and inserts children at anchors within a native host. The engine then resolves mounts and applies attachments. | Reuse the engine's resolution rules for the final native attachments and expose the necessary checks during candidate preparation. |

The [Transactional container code][tx-container], [Direct runtime][direct],
and [mount engine][engine] show the current boundaries.

## Collect roots and caller content separately

Keep the authored invocation as the logical owner. Its render produces an
ordered sequence of eligible native roots. A root produced by a nested
component contributes that component's eligible roots in place. Preserve
the origin of each emission while descending through component calls so a
structural slot that contributed a root still triggers the existing
eligibility check, even in a mixed sequence. Stop traversal at each native
root. Its native children belong to that root's layout. The enclosing
parent receives the resulting siblings in their original order under its
own attachment and cardinality rules.

Select this path through the existing authored-container call
classification, including passed authored components. Generated native
`with` containers use their own native admission path. A backend's
application-root entry point still owns application-root admission.

The caller's body produces a separate sequence of contributions. Each
contribution carries its existing slot identity, key path, and effective
selector request. Use the runtime's existing rules to obtain those
selectors, including nested mount directives. Preserve the caller's
authored context and state ownership when placing a contribution under a
different native host. Multiple calls to the same component get separate
invocation identities and public mount surfaces.

The shared input is an ordered view of roots, advertisements, and caller
contributions keyed by stable runtime identities. Transactional Mode can
build it from candidate slot state and Direct Mode from staged emissions
plus retained fiber information. Its output is a placement for each
contribution and the resulting ordered attachments of the affected hosts.
The resolved output should be reusable at apply time so validation and
application agree on the selected attachment.

## Resolve routes and native attachments

Use the existing slotted `advertise_mount` entry point with the accepted
`expose=True` option. Extend the advertisement request and retained
metadata to carry exposure and ownership. In a native container, record the
declaration's native host and insertion anchor. The enclosing authored
invocation publishes that declaration to its callers when exposure is
enabled. In the caller body of a nested authored `with` invocation, an
exposed forwarding declaration records that specific nested invocation and
its public mount selector. The declaration itself provides a name on the
outer invocation. It resolves to the final native anchor through the
forwarding chain.

The compiler already lowers `with` calls and slotted helpers and carries
call-site identity. Start with those existing forms and retain ownership
through the two runtime paths. Confirm that the existing metadata also
identifies the invocation in the passed-`ComponentRef` case. Backend
registration continues to supply native widget and mount specifications.
The authoring API uses public keys and selectors throughout.

For each contribution, resolve its route in this order.

1. For plain children, use the exposed default when one is declared. For
   explicit selectors, try advertised alternatives in the caller's order.
   For each term, use the invocation's public match first, then a
   native-local match when the sole-root fallback applies. The public
   default matches the `default` term. An absent declaration lets the
   next term run. An ambiguous match or a selected forward with an invalid
   terminal target rejects the candidate.
2. If no advertisement selects the destination, use existing native
   attachment or selector fallback for a sole root. In a multi-root
   invocation, resolve a remaining default request only when exactly one
   root offers native implicit default rules. Choose the root once and
   let the backend's existing type-based default resolver choose the
   attachment for each child under it. A named-only caller can use the
   invocation without requesting any default.
3. Translate the selected route to the effective native host and attachment.
   Contributions arriving at one anchor retain caller order, including
   contributions from different aliases. Distinct anchors retain their
   authored order around the host's own children. Group by resolved native
   attachment and its keyed parameters for capacity checks. This lets
   separate anchors share one attachment while preserving insertion order.

Retain provenance through the sole-root fallback so it can see the root's
native-local advertisements while keeping nested public names private
until explicitly forwarded. Reuse the engine's selector validation,
key comparison, default attachment order, and attachment identity.
The chosen host and the caller's logical identity remain separate inputs.

## Validate the proposed update

Track each accepted caller route and the declarations and hosts it depends
on. A nested component can change its exposed destination on its own.
Start from the changed invocation or host, follow the affected bindings
back through forwarding to their live callers, and use the previously
accepted contributions for callers that have no new render. Base the check
on stable invocation and slot identities. The draft proposes an index of
these dependencies alongside the accepted routing view. Each runtime
publishes its updates to that view only with the corresponding placement
changes and drops entries when their owners retire.

For the affected scope, combine proposed emissions with retained inputs.
Evaluate the proposed declarations and caller content together when both
are part of the update. For example, adding a mount and its first child
together, or removing a mount and its last child together, produces a
valid candidate. For a mount that disappears while still selected, report
the container and the requested selector through the normal render error
path. A later valid update can recover.

Check the enclosing placement of the emitted roots and the full proposed
attachment set at each affected host, including authored children and
routed children from other keys. Reuse the mount engine's selector,
type, keyed-instance, and capacity rules as read-only preparation. Check
determinable host-level conflicts there as well, using backend attachment
facts. Tk's documented conflict between `pack` and `grid` in the same frame
is a useful concrete case. Determine during the prototype whether existing
metadata suffices or the planner needs a small backend validation hook.
Reject invalid candidates before publishing runtime changes or mutating
native widgets. Discard candidate bindings and resources through the
runtime's existing failure path. After native application starts,
unexpected toolkit failures follow the existing [runtime mode rules][modes].

## Apply through each runtime

**Transactional Mode.** Retain route information in Lifecycle candidate
state alongside the emitted UI. Extend the existing mount preparation in
`_RenderCompletion._complete_mounts()`, which already validates native
advert surfaces before publication. Run routing and attachment checks
against candidate data and committed contributions for untouched callers.
Compute the affected portions of the projected UI before completion
publishes fields, routes, and resolved roots. Keep caller slots under their
original authored owner and place each contribution once in the projected
UI. The native reconciler then receives the accepted UI at the usual
boundary.

The native host currently holds the mount engine, while the Transactional
context is constructed with an app context store and reconciled later.
Prototype supplying the host's existing mount metadata and a read-only
planning entry point through that store. Start with the generic host to test
the seam. This is the main integration detail to prove before settling
how Qt and Tk supply the same capability through their normal entry points.

**Direct Mode.** Prepare the affected authored container, its caller
contributions, and any affected forwarded routes before committing the
staged frames or running native reconciliation. Keep scope to the
participating invocations and affected placements. Reuse retained facts
for clean fibers. A nested component emission can require running its
body to discover a native kind or advertisement. Keep that staged result
for application so its body runs once. The current body staging succeeds
before recursive reconciliation, and `direct_sync_children()` receives
already mounted entries. Moving these particular checks ahead of both
steps is the main Direct feasibility question.

Match surviving caller fibers by their original slot identity and key
path before retiring their previous hosts. When the caller body runs again,
look up its existing fibers through the invocation's logical slot index
across all destinations instead of using one old native root as the lookup
owner. Use the existing body-adoption behavior as a starting point and
verify moves between two already-mounted hosts as well as moves away from
a replaced host. Claim the moved fiber before retiring the source host so
it has one logical owner and one native placement. A backend can reuse a
native widget when its parent rules allow it or recreate its native
representation while retaining the Pyrolyze child's state, subscriptions,
and effects. Apply the accepted placements through the existing adapter
operations. In both modes, verify that the adapter's detach/attach order
also permits a valid change of attachment kind on a surviving host.

## Grip theming

The initial themed panel uses the same composite layout and public routes.
An app opts in through `grip-pyrolyze`. Grip owns the active theme value
and its edits and preset replacements. Theme-aware widgets read the
current value in their authored theme scope. The caller's theme-aware
children keep that context when routed to panel hosts.

Use one portable appearance schema, with roles for the panel regions,
headings, text, and buttons. Each backend maps the fields it supports to
native widget properties or scoped styling. Unsupported fields use that
toolkit's normal appearance for those aspects. The same app can mount a
themed panel beside an unthemed one. Theme changes apply to the opted-in
widgets while the routed child's state and placement are retained. The
exact field set, provider, and backend registration stay open for the
theming design. Root collection and routing can be verified before those
choices are made.

## Implementation sequence and evidence

1. **Prove root collection and the validation seam.** Use a generic
   authored fixture that emits a leaf and a container with distinct native
   defaults for different child types. Use the same source in both modes.
   Observe emission order, actual attachment, legacy single-root behavior,
   and parity on the rejection of zero or structurally emitted roots.
   In Direct Mode, prove that collecting a nested component's candidate
   output needs only one execution of its body. Check that a prop-only
   update outside the affected placements stays on the current fast path.
2. **Add exposed mounts and retention.** Exercise the workspace panel,
   explicit and inferred defaults, anchor order, scoped repeated and passed
   invocations, and an independently rerendered forwarding target.
   Validate a legitimate host move and a rejected move with the same
   stateful caller child. Include changes that affect different hosts in
   the same update and confirm that unrelated work can still complete.
3. **Verify native placement and appearance.** Use the [paired-mode
   tests][paired] as a model and observe mounted attachments in both
   modes. Run the Tk geometry conflict and recovery case through its normal
   host entry point. Use the same portable panel and Grip theme data on
   Qt and Tk to show one field edit, a preset change, and isolation from
   unthemed peers. Check the child's Pyrolyze identity and edited local
   state. Observe native widget reuse and focus as toolkit behavior.

The major implementation risks are preparing enough of the Direct fiber
tree before its first native write, and supplying the Transactional context
with the same attachment facts its native host uses. The first fixture
should demonstrate both before choosing a new engine interface or a
broader staging mechanism.

[requirements]: AuthoredContainerMountRequirements.md
[checkpoint]: AuthoredContainerMountRequirements-ReviewCheckpoint.md
[tx-container]: ../src/pyrolyze/runtime/context_state_lcm/container_slot_context.py
[direct]: ../src/pyrolyze/runtime/direct.py
[engine]: ../src/pyrolyze/backends/mountable_engine.py
[modes]: ../docs/user/Runtime_Modes.md
[paired]: ../tests/test_direct_mode_parity.py
