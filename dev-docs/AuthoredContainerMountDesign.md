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
| Direct Mode | `_render_component_fiber()` expects one root emission for an authored container, passes the complete caller body down to it, and uses `_BodyAdoption` when that root changes. | Prepare the affected emissions before native reconciliation and match the caller's children by their existing logical identities as their native placements change. |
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

The caller's body produces a separate sequence of contributions. Walk each
logical component and structural scope to its emitted native roots,
carrying the effective selector through nested mount directives. A
component call can contribute several native roots with different selectors.
Give each native root its own placement record with its existing slot
identity, key path, originating caller sequence, and effective request.
Stop at the native boundary so the root's native children stay in its own
layout. Preserve the caller's authored context and logical state ownership
when its outputs land on different hosts. Multiple calls to the same
component get separate invocation identities and public mount surfaces.

Preserve the distinction the runtimes already use to assemble a single
authored root. Transactional Mode distinguishes helper children from the
caller body by their helper-scope slot provenance. Direct Mode collects
`slot_children` separately from the emissions of the invoked component.
Capture that origin before either path combines helper and caller output.
Native placement can then change without changing an emission's authored
owner or the caller sequence it came from.

The shared input is an ordered view of roots, advertisements, and caller
contributions keyed by stable runtime identities. Transactional Mode can
build it from candidate slot state and Direct Mode from staged emissions
plus retained fiber information. Its output is a placement for each
native contribution and the resulting ordered attachments of the affected
hosts.
The resolved output should be reusable at apply time so validation and
application agree on the selected attachment.

## Resolve routes and native attachments

Use the existing slotted `advertise_mount` entry point with the accepted
`expose` option. Omitting it has the same behavior as `expose=False` and
keeps the declaration native-local. Extend the request and retained
metadata to carry exposure and ownership. In a native container, record the
declaration's native host and insertion anchor. Today's native resolver
collects mount advertisements from the parent's inputs and stops at each
native child. The child widget's own advertisements are considered when
its children are attached. Keep that discovery rule for native-local
advertisements.

Build an authored invocation's public mount surface before placing any
incoming caller contribution. A public declaration is eligible only if
it belongs to the invocation's own layout by source provenance. An
advertisement inside an incoming frame stays with that frame and its
authored scope. Neither the frame's presence in a `with` body nor its
eventual native parent adds its advertisement to the recipient's public
surface. Use the separate helper and caller emissions above, including
for retained emissions when only the caller changes. The native-local
selector and advertisement path remains available to the legacy sole
root with its original host boundary.

When the outer component's own layout invokes a nested `with` component,
it can declare a forward in the body of that call. The forward belongs
to the outer component, identifies the selected nested invocation and
public mount key, and resolves through that invocation to the final
native anchor. For example, the outer component can forward one header
invocation's `actions` mount as `header_actions`.

```python
with header():
    advertise_mount(
        key="header_actions", target=mount_key("actions"), expose=True
    )
```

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
   Each caller body retains its emission order at a shared anchor, including
   contributions it sends there through different aliases. Merge those
   ordered bodies using the authored invocation path to the anchor. Keep
   the layout's native-local inputs in their existing order, then merge
   caller bodies from the nearest invocation outward along that path.
   This preserves today's nested ordering, where each inner caller's body
   precedes the body appended by its outer caller. Derive that order from
   the originating caller rather than the number of forwarding hops or the
   order in which runtimes prepare dirty or retained contributions.
   Distinct anchors retain their authored order around the host's own
   children. Group by resolved native attachment and its keyed parameters
   for capacity checks.

Retain provenance through the sole-root fallback so it can see the root's
native-local advertisements while keeping nested public names private
until explicitly forwarded. Reuse the engine's selector validation,
key comparison, default attachment order, and attachment identity.
The chosen host and the caller's logical identity remain separate inputs.

## Validate the proposed update

Track each accepted caller contribution with its full selector request and
the lookup scopes that could change its result. Include scopes consulted
for earlier selectors that missed and the owning invocation's eligible
root set when resolving a default. When a nested render changes an exposed
surface, a forwarded target, or a root contributed to an authored
invocation, invalidate the related lookup scopes even when the changed
node was absent from the previous winning route. Use stable invocation and
slot identities for these dependencies. Publish dependency changes with
the corresponding accepted routes and remove them when their owners retire.

### Candidate membership

The [placement recovery amendment](AuthoredContainerMountRecoveryDesign.md)
details how both modes determine dependent placements, account for covered
updates and verify performance. The [recovery design checkpoint](AuthoredContainerMountRecoveryDesign-ReviewCheckpoint.md)
records its separate acceptance and outstanding implementation checks.

Start with the revisions already pending for one render root when
preparation begins. For work that can change authored routes or
attachments, collect pending emissions that can affect the same lookup
scopes or final host attachments. Discover them through authored
invocation ownership, the caller-body slots, root contributors, and
existing forwarding and placement dependencies. Include pending
contributors to those scopes even if no accepted request uses the
particular mount they are about to create. As prepared output reveals
another affected scope, include its pending contributors before deciding
whether to publish or apply the group. Resolve a shared route or
attachment against this complete set of participating emissions.

For example, a provider can replace the `old` mount with `new` while its
caller changes the request to `new` from the same state update. If both
renders are pending, prepare them together in either queue order. Use
retained contributions for clean callers and retained layout for clean
providers. Independent work keeps its own prepare and apply boundary.
A notification arriving during preparation can be incorporated into that
render or scheduled for a later refresh. The runtime must account for the
notification and apply the latest valid proposed layout. A superseded
intermediate layout need not be published. An invalid group uses the
existing failure and retry rule for its pending revisions and leaves
other groups eligible to complete.

### Route and attachment checks

Replay each affected request from its first term against the candidate.
An absent declaration can give way to a later alternative. If a forwarding
declaration still matches but its terminal target disappears, the
candidate fails at that term. Adding a mount and its first child together
or removing a mount and its last child together succeeds when the
proposed layout has valid destinations for the remaining requests.

Check the enclosing placement of the emitted roots and the full proposed
attachment set at each affected host, including authored children and
routed children from other keys. Reuse the mount engine's selector,
type, keyed-instance, and capacity rules as read-only preparation. Check
determinable host-level conflicts there as well, using backend attachment
facts. Tk's documented conflict between `pack` and `grid` in the same frame
is a useful concrete case. Determine during the prototype whether existing
metadata suffices or the planner needs a small backend validation hook.
When a candidate changes the effective application roots, preparation
checks them against the entry point's existing root admission policy.
The policy remains with the application host or runtime entry point that
owns it. For example, a one-to-two-root update under a single-root host
must fail during preparation, before Transactional publication or Direct
native reconciliation. The hosts should supply their existing policy as
read-only input to the same preparation that checks native attachments.
Carry the authored invocation and original selector request through
translation and native preflight. On a missing, ambiguous, or
incompatible route, report that authored context through the shared
preparation error path in both modes. If several caller routes contribute
to a capacity or host-layout conflict, identify the implicated requests
and keep the native validation details as the cause. This keeps an error
such as an incompatible child under `actions` understandable from the
caller even when the native mount has a different name.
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

The scheduler currently opens an attempt for each queued boundary.
Prototype opening one outer completion attempt for the affected group and
running its pending boundaries inside it, using the existing nested
`attempt_scope()` behavior. Validate the combined emitted changes at the
outer finish. Preserve independent attempts for other queued boundaries.

The native host currently holds the mount engine, while the Transactional
context is constructed with an app context store and reconciled later.
Prototype supplying the host's existing mount metadata and a read-only
planning entry point through that store, including its application-root
admission policy when relevant. Start with the generic host to test the
seam before settling how Qt and Tk supply it at their normal entry points.

A bare `RenderContext()` or an older host store can still project a legacy
one-root container using its existing native-local routing and ordering.
Use that path when neither the proposed nor the accepted invocation
needs the new authored routing rules. Where the new path applies, use
available backend facts first. If a required attachment or application-root
fact is unavailable, reject the candidate before publication with a
diagnostic identifying the missing planning capability. This preserves
legacy callers through both the bare API and older backends while giving
new routes the same preparation guarantee as Direct Mode.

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

Use the dirty fiber batch as the starting set for candidate membership.
Prepare the dependent fibers and their required nested emissions into
one group before committing any of their frames or patching a shared host.
Keep pending work outside the group on the existing path and retain the
normal ordering of effect delivery after native updates.

Match surviving caller fibers by their original slot identity and key
path. Use the invocation's logical slot index across all destinations.
The logical component and structural fibers retain one owner even when
their native emissions span hosts. Their native projection maps each
emitted native root to its own host and resolved placement. For routed
output, treat that projection as the source of affected native hosts
instead of using a single `parent_native` on the component or group.
Maintain the actual native parent on each emitted root. The logical
component continues to own its hooks, providers, effects, and dirty state
once.

Apply the existing body-adoption idea per native emission. Claim a
surviving output before detaching it or retiring its old host. A backend
can reuse or recreate that output's native subtree as its parent rules
allow. Other outputs of the same caller can stay under their existing
hosts. An independent rerender of the caller prepares the placement
changes for all its affected outputs together. When the caller is
removed, detach all its native outputs and run its logical cleanup once.
When only a host changes, retire or recreate the affected native
subtree under the existing adapter lifecycle. A rejected candidate
retains the accepted caller emissions, projection, and logical state.
Verify moves between two existing hosts and away from a replaced host,
including the adapter's detach/attach order for valid changes on a
surviving host.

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
   Exercise legacy named, explicit-default, and plain children via a bare
   Transactional context and an older host store. Try a newly routed
   candidate that requires unavailable planning facts and verify early
   rejection and recovery. In both modes, change a top-level authored call
   from one admitted root to two under a single-root host, then return to
   one. The invalid attempt must leave the last committed and native root
   usable.
2. **Add exposed mounts and retention.** Exercise the workspace panel,
   explicit and inferred defaults, anchor order, scoped repeated and passed
   invocations, and an independently rerendered forwarding target.
   Validate a legitimate host move and a rejected move with the same
   stateful caller child. Include changes that affect different hosts in
   the same update and confirm that unrelated work can still complete.
   Queue a provider renaming a mount and its caller changing the selector
   from the same state update. Test both queue orders and both modes. The
   group succeeds with the same stateful child. Either change by itself
   rejects and preserves the committed placement and state. Also check
   type and aggregate capacity failures after route selection. Both modes
   report the authored container and implicated selector requests, retain
   the last placements, and recover on a valid update.
   With a clean caller, add and remove the first choice in a selector list
   and observe backup, primary, then backup placement with the same child.
   Repeat the removal by breaking the terminal target of a still-declared
   forward and verify rejection. For a separate inferred-default case,
   turn a sibling leaf into a second default-capable root while leaving
   the caller clean. The update must reject the resulting ambiguity
   before any placement changes, and the prior layout must recover.
   Verify ownership in both modes with a panel that exposes only `body`.
   A caller switches its frame from `body` to `actions` while that frame,
   or a second caller-supplied frame, exposes `actions` in its own scope.
   Both cases must reject before publication or native writes and keep
   the accepted placement and caller state. Then expose `actions` from
   the panel's own layout and verify that the same frame can move there.
   As a positive forwarding case, let the panel's layout and its outside
   caller both supply two children to the same header anchor through a
   direct key and a forward. Check that the inner pair precedes the outer
   pair at initial mount and after either caller rerenders independently,
   with each pair in its own emission order and child identities intact.
   Use one stateful caller component with separately selected label and
   button outputs. Move the button to a different host while the caller
   is clean, then rerender the caller so both outputs update. Reject a
   subsequent invalid move and finally unmount the caller. In both modes
   check correct placement and updates for both outputs, no move for the
   unaffected output, and one logical state and effect lifetime with
   one cleanup.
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

When the feature is implemented, update the authored `with` single-widget
examples and module rule in the [component guide][components], and extend
the [mount reference][mount-reference] to describe authored exposure and
typed forwarding alongside native-local advertisements.
Update the nearest-native-owner descriptions in the [transform model][model]
and the [comprehensive backend guide][shape] with the same distinction.
Their neighboring selector rules also need to cover plain children using
an exposed default and rejection when a matching forward loses its target.
In the [layout walkthrough][layout], identify the existing example as
native-local and show authored exposure, typed mount keys, and the exposed
default for ordinary caller children.

[requirements]: AuthoredContainerMountRequirements.md
[checkpoint]: AuthoredContainerMountRequirements-ReviewCheckpoint.md
[tx-container]: ../src/pyrolyze/runtime/context_state_lcm/container_slot_context.py
[direct]: ../src/pyrolyze/runtime/direct.py
[engine]: ../src/pyrolyze/backends/mountable_engine.py
[modes]: ../docs/user/Runtime_Modes.md
[paired]: ../tests/test_direct_mode_parity.py
[components]: ../docs/guide/components.md#your-own-with-containers
[mount-reference]: ../docs/user/Mount_And_Mount_Points.md#advertising-mount-points-advertise_mount
[model]: ../docs/design/Pyrolyze_Transform_And_Structural_Model.md
[shape]: ../docs/contributor/Comprehensive_Backend_And_Shape_Visualization.md
[layout]: ../docs/guide/layout-and-mount-points.md#your-own-layout-component-with-named-places
