# Developer Documentation

Start here for current work. A plan is not proof that its implementation has
landed; use its status and the recorded acceptance scope.

## Direct Mode (Runtime Performance Proposal)

The [Direct Mode design proposal](DirectModeDesign.md) (Revision 5) specifies
an opt-in, **single-mode-per-process** Direct Mode runtime
(`DirectRuntimeMode`), selectable via `configure_runtime(...)` or the
zero-code-edit `PYROLYZE_RUNTIME_MODE=direct` CLI toggle. It retains mandatory
`#@pyrolyze` compilation with explicit local frame passing, `(site_id, key_path,
inner_ordinal)` hook identity, context-provider propagation across skipped
intermediate components, pre-mutation component-body error isolation on update,
and `MountableEngine`'s adapter-owned native seam (including child-only remounts
and shown top-level Qt root replacement). Its initial implementation scope is
Qt-first (`pyrolyze` core, `grip-pyrolyze`, `pyrolyze-qt6`), with Tk and
DearPyGui deferred to later backend-admission slices and pre-native-write
staging isolated as a non-normative research appendix. Prior review verdicts are
filed in [DirectModeDesign-ReviewVerdict.md](DirectModeDesign-ReviewVerdict.md),
[DirectModeDesign-ReviewVerdict-2.md](DirectModeDesign-ReviewVerdict-2.md), and
[DirectModeDesign-ReviewVerdict-3.md](DirectModeDesign-ReviewVerdict-3.md).
Status: revised design proposal (not implemented in production; awaiting
re-review).

[Reactive UI models](ReactiveUiModels.md) is background for this work. It
compares how React, Edifice, Compose, SwiftUI, Svelte and signal-based
frameworks track identity and apply updates, and where Transactional and Direct
Mode sit among them.

## Native Backend Repository Split

The [implementation plan](NativeBackendRepositorySplitPlan.md) describes the
split candidate, and the [review checkpoint](NativeBackendRepositorySplitPlan-ReviewCheckpoint.md)
records its plan-level review. The [local verification record](NativeBackendSplitVerification.md)
covers the candidate artifacts and upgrade rehearsal. Toolkit implementation and catalog generation
belong to the individual backend checkouts. The older loading and generation
documents below describe the pre-split locations.

## Native Library Loading

The [lazy native backend loading plan](LazyNativeBackendLoadingPlan.md) passed
independent Consistency and Safety design review after one regeneration-recovery
correction. The [review checkpoint](LazyNativeBackendLoadingPlan-ReviewCheckpoint.md)
records the exact accepted revision, verdicts and remaining slice-0 proof gates.
This is design acceptance only: no lazy loader, compiler change or performance
improvement has been implemented by this checkpoint.

The [grouped implementation plan](LazyNativeBackendLoadingImplementationPlan.md)
tracks the subsequent grouping amendment and completed Qt and Tk catalog migrations.
Both now load bounded groups on demand; timing and memory evidence are recorded
there. The amendment remains outside the historical verdicts. DearPyGui has not
been migrated.

A separate [import-hook bytecode reuse correction](ImportHookBytecodeReuse.md)
removes eager transformation before Python's warm bytecode lookup. Diagnostic
compiler artifacts remain available on demand; this does not implement widget
sharding or change the lazy-loading design's acceptance scope.

## Native Events

The [events proposal](NativeEventsProposal.md) describes toolkit signals,
portable events and toolkit escape hatches, written from building an
application on the rc1 releases. The
[implementation plan](NativeEventsImplementationPlan.md) restates what remains
against the current source and splits it into slices. Its decisions are
accepted; slices 1 to 5 and 7 are implemented, and slice 6 is design only.

## Sentinel dependency migration

The operator authorized replacing active PyRolyze-owned fixed sentinels with
published compat-sentinel 0.1.2 alongside the separate Lifecycle migration.
This changes sentinel definitions, direct dependency/lock metadata and focused
identity tests; it does not change compiler lowering, generated native libraries,
transaction policy or other member implementations. Existing annotation imports
retain the `MissingType` alias; callers use the exported `MISSING` singleton.

Standard dataclass markers and fresh operation tokens keep their required
identities. Inactive `*-old.py` snapshots are excluded from this migration and
are not claimed as migrated. Runtime regression checks exercise the active
Lifecycle integration and native adapter paths with the changed definitions.
On macOS arm64 / CPython 3.12.12 with the explicit Python backend and installed
candidate Lifecycle/YIDL/Cache wheels, the full suite passes 1,178 tests with
20 existing skips (slow bootstrap, optional dump fixtures and macOS Tk isolation).
The 11 focused sentinel checks pass, including Qt. Both package formats build,
and the installed wheel retains sentinel copy/pickle identity. The isolated
test environment includes the declared build tools for its distribution tests.

## Lifecycle Integration

Lifecycle-backed completion is the only public runtime path. The
[compatibility retirement record](LifecycleCompatibilityRetirement.md) describes
removed engines, selectors, duplicate storage, local completion, and the current
coverage mapping. It takes precedence over historical rollout instructions.
The [adoption audit](history/lifecycle-integration/PytoLifecyleIntegAdoptionAudit.md) records the adoption work
that preceded retirement.

### Historical Checkpoints

The staged-rollout plans and checkpoints are archived under
[history/lifecycle-integration](history/README.md). The summaries below describe
their original staged acceptance limits. Private activation helpers and old
runtime selectors mentioned there are retired; these summaries do not describe
current runtime availability, and statements below that work "remains pending"
or "remains gated" are as of each checkpoint.

The [adoption audit](history/lifecycle-integration/PytoLifecyleIntegAdoptionAudit.md) inventories remaining
holders and includes the active handwritten-lowering removal project. That
cleanup uses compiled fixtures and thin observers to prevent test/runtime drift.
The audit also records confirmed gates after I6b. Keyed-loop selection is committed and
container routing is committed behind a private gate. The
[pass-state checkpoint](history/lifecycle-integration/PytoLifecyleIntegPassState.md) now implements managed
visitation and invalidation acknowledgment behind `_enable_pass_state_render`.
The compiled site-selection correction separates dirty lookup from clean
retention and null-selection removal; it is implemented and tested.
Aggregate review's caught-preparation failure boundary is corrected in `0f88db2`.
The adoption audit now records a real UI trial and the opt-in `lifecycle` selector
for automatic root completion. Small native UI interactions pass; normal-route
adoption remains blocked by the recorded consumer, rebinding, and scaling gaps.
The [override read acknowledgment note](history/lifecycle-integration/PytoLifecyleIntegOverrideReadAcknowledgment.md)
records the bounded redundant-publication notification correction and its test
matrix; runtime implementation is now present on the opt-in candidate. The lightweight
[Safety draft review](history/lifecycle-integration/PytoLifecyleIntegOverrideReadAcknowledgment-ReviewSafety.md)
reported GO with no findings on the hash-recorded draft. This is readiness for
bounded implementation, not runtime acceptance or default activation. Actual
verification is recorded in the adoption audit.

The [container routing checkpoint](history/lifecycle-integration/PytoLifecyleIntegContainerRouting.md) classifies
supported compiled/native/directive scope calls before constructing their slots.
It is committed as `a87a7ac` and tested behind its own private gate.
Normal routing and arbitrary external context-manager admission are unchanged.

The [keyed-loop checkpoint](history/lifecycle-integration/PytoLifecyleIntegKeyedLoops.md) now implements managed
item selection and original-owner iteration behind another proof gate. The
approved compiler execution scope distinguishes successful `break` from body
failure; normal routing and unrelated container admission remain unchanged.

The [directive and completion queues checkpoint](history/lifecycle-integration/PytoLifecyleIntegCompletionQueues.md)
migrates directive selectors and captures render/expression callback batches
until accepted outer completion. It removes base class-name completion dispatch
without activating normal routing. Aggregate review and adoption remain pending.

The [override publication checkpoint](history/lifecycle-integration/PytoLifecyleIntegOverrides.md) adds managed
lexical override selection and post-publication stream delivery behind its own
proof gate.

The [component selection checkpoint](history/lifecycle-integration/PytoLifecyleIntegComponentSelection.md)
adds managed identity/schema/child selection and component replacement/retirement
under the single outer decision. Normal-route adoption remains gated.

Library completion evidence is accepted at lifecycle
`4b86eec179942d96012aa4a1d92752a34cae87ef`. The **private Pyrolyze consumer**
and historical probe transition are now accepted after Code/State GO/GO at
`b1461a1128da15c21dad482d41bd5792253904cd`; see the
[consumer checkpoint](history/lifecycle-integration/PytoLifecyleIntegSC3-L0Consumer.md) for its exact tuple,
review reports, and verification. The SC2 field-only gate remains private;
other resource routes are not activated. The
[bounded callback-selection implementation](history/lifecycle-integration/PytoLifecyleIntegCallbacks.md)
is accepted after Code/State GO/GO at
`6be1b8f610c13eda18a451688377370cb1dbb087`. It migrates selection stores and
callers and adds a separate private handler-enabled proof, not live holder
replacement. Bounded I3c invocation-value migration continues; other resource
categories and default-runtime activation remain gated.

The [bounded invocation checkpoint](history/lifecycle-integration/PytoLifecyleIntegInvocation.md) accepts leaf
arguments after Code/State GO/GO at `b188301216486aee3b43c1ecc7b7fe89307d0273`
and records the legacy last-attempt compatibility adapter. Slot-call invocation
values plus plain-value binding selection are also accepted after Code/State
GO/GO at `050ec5bdfc36b434fd0ad4b32d99de50cc5352f0`, after one bounded correction.
Effects, external stores, and mount bindings remain gated on the new private
route; their existing runtime routes are unchanged. Remaining invocation/resource
categories continue through SC3/I4, not automatic activation or completion of
all I3c work.

The [subscription checkpoint](history/lifecycle-integration/PytoLifecyleIntegSubscriptions.md) adds a separate
subscription-enabled proof. Its hybrid ownership is operator-approved: lifecycle
owns private Python-lifetime wrappers, while those wrappers retain/release the
explicitly reference-counted subscription resources. Value snapshots do not retain
ownership. The operator deferred separate review to the larger integration review;
the checkpoint is implemented/tested, not independently accepted. This does not activate normal
rendering, async effects, or mounts. Synchronous effects are admitted only by
the separate checkpoint below.

The [synchronous-effect checkpoint](history/lifecycle-integration/PytoLifecyleIntegEffects.md) extends that
proof with inert candidate resources and post-publication setup. It preserves
stable-dependency reuse, cleanup-before-replacement, and no setup on rollback;
multiple pending requests select the latest callback. It is implemented/tested,
with separate review deferred to the aggregate integration review. Async
effects, mounts, and default-runtime activation remain gated.

The [async-effect checkpoint](history/lifecycle-integration/PytoLifecyleIntegAsyncEffects.md) extends the proof
with cancellable operations, weak completion callbacks, and teardown fencing.
It reuses the synchronous delivery loop and private resource wrapper; shared
legacy handlers, mount admission, and normal routing remain unchanged.

The [mount checkpoint](history/lifecycle-integration/PytoLifecyleIntegMounts.md) adds a separate native-container
and slot-call advertisement proof. Candidate surfaces validate before publication;
accepted surfaces derive from committed selections. Slot-expression collections,
opaque host context managers, structural directives, and normal routing are not
activated by this checkpoint.

The [call-site collection checkpoint](history/lifecycle-integration/PytoLifecyleIntegCallSites.md) replaces
legacy lifecycle records with YIDL-owned collection storage and transient
visitation, preserving explicit binding ownership. The unused `replace_current()`
escape is removed. Expression binding completion and admission to the private
outer-render route remain separate work; this is not normal-route activation.

The [plain-expression checkpoint](history/lifecycle-integration/PytoLifecyleIntegExpressions.md) now adds a
separate shared-render proof: detached value selection and visitation pruning
publish/discard only with the outer owner. Standalone completion is retained;
resource-bearing expressions remain excluded pending their adapters.

The [subscription-expression checkpoint](history/lifecycle-integration/PytoLifecyleIntegExpressionSubscriptions.md)
adds a separate proof with detached refresh snapshots and explicit resource
ownership through lifecycle-owned collections. Effect/async/mount expressions
and normal-route activation remain gated; aggregate implementation review is
still deferred.

The [synchronous-effect expression checkpoint](history/lifecycle-integration/PytoLifecyleIntegExpressionEffects.md)
adds inert candidate effects and post-publication delivery after collection
retirement. Async-effect/mount expressions and normal-route activation remain
gated, with aggregate review still deferred.

The [async-effect expression checkpoint](history/lifecycle-integration/PytoLifecyleIntegExpressionAsyncEffects.md)
reuses the same ownership/delivery path with stable weak notification hosts,
cancellation, and callback fencing. Mount expressions and normal-route adoption
remain pending; aggregate review is still deferred.

The [mount-expression checkpoint](history/lifecycle-integration/PytoLifecyleIntegExpressionMounts.md) adds
candidate surface validation and committed UI anchors for expression selections.
The resource-expression adapters are implemented behind their proof gates;
remaining graph/registration work, aggregate review, and normal adoption continue.

The superseded [resume handoff](history/lifecycle-integration/YidlLifecycleIntegrationHandoff.md)
records the repository checkpoint, published compiler fixes, and verification
commands at the time; its next steps are not current instructions.

The staged rollout was planned in these archived documents:

| Document | Purpose |
| --- | --- |
| [Integration plan](history/lifecycle-integration/PytoLifecyleIntegPlan.md) | Overall migration, remaining categories, and deletion obligations |
| [Single-cohort amendment](history/lifecycle-integration/PytoLifecyleIntegSingleCohortPlan.md) | Current outer render ownership and exact supersession of earlier completion assumptions |
| [SC3 audit](history/lifecycle-integration/PytoLifecyleIntegSC3.md) | Actual resource/writer routes and the gates before activation |
| [L0 completion contract](history/lifecycle-integration/PytoLifecyleIntegSC3-L0Plan.md) | Accepted library/consumer contract and verification boundaries |
| [Private consumer acceptance](history/lifecycle-integration/PytoLifecyleIntegSC3-L0Consumer.md) | Exact accepted tuple, review closures, and next adapter gate |
| [Callback selection](history/lifecycle-integration/PytoLifecyleIntegCallbacks.md) | Bounded implementation contract, verification, and implementation-review status |
| [Invocation values](history/lifecycle-integration/PytoLifecyleIntegInvocation.md) | Accepted leaf/plain-value slot-call migrations, completion-adapter meaning, and remaining invocation/resource gates |
| [Subscription completion](history/lifecycle-integration/PytoLifecyleIntegSubscriptions.md) | Tested subscription proof, private-wrapper ownership rationale, cleanup timeline, and deferred aggregate-review obligation |
| [Synchronous effects](history/lifecycle-integration/PytoLifecyleIntegEffects.md) | Tested effect proof, post-publication delivery, cleanup/failure behavior, and deferred aggregate-review obligation |
| [Async effects](history/lifecycle-integration/PytoLifecyleIntegAsyncEffects.md) | Async proof, cancellation/cleanup, weak callbacks, and remaining activation gates |
| [Mount advertisements](history/lifecycle-integration/PytoLifecyleIntegMounts.md) | Detached selection, native-container shape, candidate validation, and committed surfaces |
| [I3a field migration detail](history/lifecycle-integration/PytoLifecyleIntegI3aPlan.md) | Remaining common-field migration; read through the single-cohort amendment |

Those plans, closed checkpoint evidence and review campaigns are in
[history/lifecycle-integration](history/README.md). They preserve earlier
revisions and acceptance limits; they do not override the
[compatibility retirement record](LifecycleCompatibilityRetirement.md) or
certify later implementation.

## Standing Rules

- [API design](ApiDesignRules.md)
- [Semantic UI design](SemanticUiLibraryDesignRules.md)
- [Package structure](PackageStructureRules.md)
- [Repository instructions](../AGENTS.md)

## Other Work

Other subsystem documents remain in place where completion or supersession has
not been established. In particular, the mount/surface, backend, widget, and
developer-tool work is not declared complete by this cleanup.

- [Mount/surface placement](mount-surface-placement/HostSurfacePlacementDesign.md)
- [Authored container mount requirements](AuthoredContainerMountRequirements.md)
  ([review checkpoint](AuthoredContainerMountRequirements-ReviewCheckpoint.md),
  [design](AuthoredContainerMountDesign.md),
  [design acceptance](AuthoredContainerMountDesign-Ownership-ReviewCheckpoint.md))
  - [Implementation summary and current evidence](AuthoredContainerMountImplementation.md)
  - [Earlier recovery implementation review and findings](AuthoredContainerMountRecoveryImplementation-ReviewCheckpoint.md)
  - [Ordered children at authored mount points](AuthoredContainerMountCollections.md) (design proposal)
  - [Transactional recovery and priority experiment review](TransactionalMountRecovery-ReviewCheckpoint.md)
  - [Transactional event arguments and nested retries review](TransactionalRetryHandoff-ReviewCheckpoint.md)
  - [Transactional recovery of newly available slots](TransactionalCapacityRecovery-ReviewCheckpoint.md)
  - [Transactional recovery with a queued wrapper](TransactionalWrapperRecovery-ReviewCheckpoint.md)
  - [Transactional recovery of queued descendants](TransactionalDescendantRecovery-ReviewCheckpoint.md)
  - [Simpler placement recovery](PlacementRecoveryAlternatives.md) (alternatives and recommendation)
  - [Deterministic placement conflict reporting](PlacementConflictDesign.md) ([design review](PlacementConflictDesign-ReviewCheckpoint.md))
  - [Placement conflict prototype and performance](PlacementConflictPrototype.md)
  - [Placement recovery follow-up](PlacementRecoveryFollowup.md) ([review and performance](PlacementRecoveryFollowup-ReviewCheckpoint.md))
- [Mount/style expansion](mount-style-expansion/ContainerStyleGeneratorDesign.md)
- [Widget reconciliation](widget-reconcile/README.md)
- [Developer-documentation tool](active/dev-docs-tool/README.md)
- [Unified native API](UnifiedMountBasedNativeApi.md)

## Maintenance

Keep current contracts and unfinished plans discoverable here. Move completed
plans, superseded designs, review prompts/reports, and checkpoint evidence into
`history/`, grouped by subject. Preserve historical evidence and repair current
links; do not rewrite an old verdict or silently change its pinned revision.

Archiving a document does not cancel an unfulfilled implementation obligation.
Record that obligation in the current plan before moving its original proposal.
