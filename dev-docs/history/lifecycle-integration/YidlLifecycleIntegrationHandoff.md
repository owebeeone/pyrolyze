# YIDL Lifecycle Integration Handoff

> **Superseded.** This handoff describes the staged rollout before the
> compatibility retirement. Its instructions (including "do not activate the
> normal route yet") are no longer current: Lifecycle-backed completion is now
> the only runtime path. See
> [LifecycleCompatibilityRetirement.md](../../LifecycleCompatibilityRetirement.md)
> for current status. Kept as a historical record.

Updated: 2026-10-09. This is a resume guide, not a new design or an acceptance
verdict. Read repository instructions and the active contracts before changing
runtime behavior. It does not authorize runtime activation or unrelated cleanup.
Original handoff snapshots below remain historical evidence, not current status.

## Resume Point

The [pass-state checkpoint](PytoLifecyleIntegPassState.md) is implemented and
tested behind `_enable_pass_state_render`. Requests remain ordinary fields;
acknowledgment and visitation are managed by the shared render transaction.
The newest gate no longer snapshots/restores dirtiness or replays independent
notifications. Scheduled child rerenders acknowledge their owner without
revisiting siblings. Verification: 128 focused native tests pass, and 12 affected
fault/golden/resource-replay checks pass on each of Python 3.12 and 3.14 using
Python assembly. Full native regression: 1,120 passed, 20 skipped, the same two
known host-ordering failures. Aggregate review and default activation remain
pending, including the pre-existing ordinary compiled-component admission gap
documented in the checkpoint. No compiler or lifecycle-library changes were made.

The preceding cleanup is committed as `53b0ec1`; it removes redundant private
child-order snapshots. Its full regression had 1,109 passing tests, 20 skips,
and the two known host-ordering failures.

The [scope-container checkpoint](PytoLifecyleIntegContainerRouting.md) is now
committed as `a87a7ac`, behind `_enable_container_render`. It classifies
compiled/native/directive calls before slot construction, fences original-owner
execution, and rejects external mount-helper hosts before entering them.
Verification: 39 native scope/loop/compiler compatibility tests pass, plus 10
container checks on each of the Python 3.12 and 3.14 Python assembly backends.
Full native regression: 1,108 passed, 20 skipped, the same two host-ordering
failures. No compiler or library changes were needed. Common dirty/visitation
cleanup is implemented in the subsequent checkpoint above; normal activation and
aggregate review remain pending.

The keyed-loop checkpoint is committed as `053dd3c` behind
`_enable_keyed_loop_render`; see [its status](PytoLifecyleIntegKeyedLoops.md).
The operator approved explicit loop execution scopes: `break` keeps the visited
prefix provisional, body exceptions abort the shared attempt, and generator
cleanup does not infer failure. Compiler lowering and runtime wiring implement
that boundary. Verification: 82 focused native checks, 15 affected Python-backend
checks, and 14 Python 3.14 ownership checks pass. Full native regression:
1,098 passed, 20 skipped, the same two host-ordering failures. Container routing
is the subsequent checkpoint above. Aggregate review and default
activation are not authorized by this checkpoint.

I6b is committed as `583241e` on main, not pushed by this request. The
[adoption audit](PytoLifecyleIntegAdoptionAudit.md) is the next-step inventory.
KeyedLoop/LoopItem admission and transactional item selection are implemented
and tested in the committed checkpoint above. Container dispatch is implemented
in its committed checkpoint; common dirty/visitation state follows above. Do not
activate the normal route yet: the default `lcm` alias still selects the older
monolithic runtime, and the explicit decomposed route does not automatically
install the final completion gate. Aggregate review precedes adoption/deletion.

Component and override checkpoints are committed on main as `bdc149d`
(`Migrate component retirement and override publication to lifecycle`), not
pushed by that request. The following I6b checkpoint is implemented:
[directives and completion queues](PytoLifecyleIntegCompletionQueues.md).
It adds `_enable_completion_render`, managed selector publication with candidate
child validation, and captured render/expression callback delivery after accepted
graph/generation and resource completion. Failed/superseded sources do not
deliver; independent invalidations survive discard. Callback failures drain,
retain publication evidence, and quarantine reuse; incomplete registry acceptance
blocks delivery. Base owner-class-name completion dispatch is removed in favor
of compatibility-only per-state methods. Normal routing is unchanged.
Aggregate review, I7 adoption/legacy deletion, and remaining common-field audit
are still pending. Earlier checkpoint descriptions below are historical status.
I6b verification: full native **1083 passed, 2 unchanged host-ordering failures,
20 skipped**; affected Python assembly and compatibility checks **43 passed**.
The canonical directive/queue fixture and narrow failure checks pass; historical
baselines and compiler/lifecycle libraries remain unchanged.

Latest bounded extension: [override publication](PytoLifecyleIntegOverrides.md)
implements managed keys/values and stable stream delivery after accepted graph
and generation publication. Failed candidates do not emit override changes;
independent parent events remain intact. It is committed and test-gated.
Aggregate review, normal-route adoption, and compatibility deletion remain pending.
Final override verification: full native **1071 passed, 2 unchanged host-ordering
failures, 20 skipped**; broader affected Python run **53 passed**, final override
faults/golden **8 passed**. Existing Drip error policy is unchanged. No historical
baseline regeneration or compiler/lifecycle-library changes were needed.

Latest checkpoint: mount expressions were committed/pushed as `358ead7`.
The [component-selection proof](PytoLifecyleIntegComponentSelection.md) now stages
identity, schema, and child together under the shared render transaction.
It is committed, test-gated work. The same proof now stages component
replacement/retirement and detaches rejected or retired children after a known
outcome. The canonical trace exercises real subscriptions and retained snapshots.
Legacy compatibility deletion, graph/registry migration, aggregate review,
and default activation remain pending.
Retirement verification: full native **1063 passed, 2 unchanged host-ordering
failures, 20 skipped**; affected component/field-only tests and goldens **106 passed
on Python assembly**; native affected tests plus callback compatibility **114
passed**. No historical baseline regeneration or library changes.

**Leaf arguments and private plain-value slot-call invocation/binding selection
are accepted. Subscription ownership and synchronous effects are implemented
and tested behind additional proof gates, with review deferred to the aggregate
integration review. Async effects now have a separate private proof gate using
the same delivery/ownership machinery; see the
[async-effect checkpoint](PytoLifecyleIntegAsyncEffects.md). Remaining invocation/resource categories continue through
SC3/I4, not default-runtime activation.**

The async checkpoint uses the shared delivery loop and existing private owned
wrapper. Its canonical trace covers actual scheduler flushing and stale callback
fencing; faults cover synchronous completion, cancellation/cleanup failures,
weak graph lifetime, startup reentry, and token replacement. Full native evidence:
**1007 passed, 2 known placement failures, 20 skipped**; affected Python resource
tests/goldens: **27 passed**. This is tested private implementation, not normal
route activation. The subsequent mount checkpoint is described below.

The [mount advertisement checkpoint](PytoLifecyleIntegMounts.md) now implements
the next private slot-call/native-container proof. It stages immutable metadata,
validates candidate surfaces before publication, and derives accepted surfaces
from committed graph state. Native-root shape is managed; caught helper failures
retain their original cause. No library or shared legacy handler changes are
needed. Remaining invocation work includes slot-expression call-site collections;
this is not normal-route activation or admission of opaque host context managers.
Verification: **1015 passed, 2 known placement failures, 20 skipped** in the full
native suite; **51 passed** in affected Python assembly and legacy resource tests.
Implementation review remains deferred to the aggregate integration review.

The [call-site collection checkpoint](PytoLifecyleIntegCallSites.md) replaces
legacy record internals with YIDL-owned storage and transient visitation for
standalone and existing integrated expressions. Explicit context/binding
ownership remains behind a private collection adapter. The operator approved
removal of unused `replace_current()`. This is a collection-storage migration,
not outer-render expression admission: local evaluator binding completion still
needs replacement before joining the shared render decision.
Verification: full native **1020 passed, 2 known host-ordering failures,
20 skipped**; affected Python assembly tests and integration goldens **88 passed**.
No library change or historical golden regeneration was required.

The [plain-expression checkpoint](PytoLifecyleIntegExpressions.md) now implements
a separate private gate using a borrowed collection manager under the root's
pass key. Plain candidates and branch pruning follow outer publication/discard;
local evaluator and collection completion are bypassed. Resource expression
results are rejected before legacy binding. Standalone expressions retain their
own completion. The separate [subscription-expression checkpoint](PytoLifecyleIntegExpressionSubscriptions.md)
now implements subscription refresh and ownership through those collections.
The separate [synchronous-effect expression proof](PytoLifecyleIntegExpressionEffects.md)
adds inert selection and setup after collection retirement/publication.
The separate [async-effect expression proof](PytoLifecyleIntegExpressionAsyncEffects.md)
now adds async delivery, cancellation, and weak callback fencing on that path.
The separate [mount-expression proof](PytoLifecyleIntegExpressionMounts.md)
now adds candidate validation and committed UI anchors. Remaining graph/registration
work and normal-route adoption follow; all these proofs remain test-gated.
Plain-checkpoint verification: full native **1028 passed, 2 known host-ordering failures,
20 skipped**; affected Python assembly **96 passed**. The collection migration
and the plain-expression checkpoint were committed and pushed as `9ed7372`;
the subscription-, synchronous-effect-, and async-effect-expression extensions
were committed and pushed as `aa4a645`. The mount-expression extension is uncommitted.
Implementation review is deferred to the aggregate integration review.

Synchronous-effect expression verification: full native **1042 passed, 2 known
host-ordering failures, 20 skipped**; affected Python expression proofs and
characterization **43 passed**. Async/mount expression admission remains pending.

Async-effect expression verification: full native **1050 passed, 2 unchanged
host-ordering failures, 20 skipped**; affected Python expression proofs and
characterization **51 passed**. Only mount expression admission remains pending
among these resource-expression adapters; normal-route adoption is still gated.

Mount-expression verification: full native **1056 passed, 2 unchanged host-ordering
failures, 20 skipped**; affected Python expression proofs and characterization
**57 passed**. Resource-expression adapters are implemented under their proof
gates, not activated as the normal route. Remaining graph/registration migration,
aggregate review, normal adoption, and legacy deletion remain pending.

The lifecycle manager, generated guards/hooks, and canonical failure goldens are
implemented and accepted at library `4b86eec179942d96012aa4a1d92752a34cae87ef`
after independent Code/State GO/GO. Read the
[acceptance record](../../../../yidl-lifecycle/dev-docs/L0CompletionVerification.md).
Private Pyrolyze adoption and the historical probe transition have now landed
and passed Code/State GO/GO at
`b1461a1128da15c21dad482d41bd5792253904cd`; see the
[private consumer acceptance](PytoLifecyleIntegSC3-L0Consumer.md). Do not rerun
L0-1/L0-2 or private adoption as new work, and do not treat either acceptance
as live resource activation.

Callback selection is now accepted at
`6be1b8f610c13eda18a451688377370cb1dbb087` after Code/State GO/GO; read the
[callback checkpoint](PytoLifecyleIntegCallbacks.md) for exact scope, dependency
tuple, corrections, and evidence. Selection stores/callers are migrated and a
separate private handler-enabled proof passes. Keep the unactivated local-discard
compatibility adapter until its completion ownership migrates. Do not repeat
callback storage replacement or treat this as admission of other resources.

Leaf invocation values are now accepted after Code/State GO/GO at
`b188301216486aee3b43c1ecc7b7fe89307d0273`; see the
[invocation checkpoint](PytoLifecyleIntegInvocation.md). Private arguments publish
or discard as one managed record; the unactivated route retains its explicit
last-attempt compatibility adapter. That acceptance did not admit slot-call
bindings; the separate accepted scope below now admits plain values only.

Plain-value slot-call invocation and binding selection are accepted at
`050ec5bdfc36b434fd0ad4b32d99de50cc5352f0` after one bounded correction and
Code/State GO/GO. A detached candidate binding and one managed invocation record
replace manual selection stores on the separately gated private route. Accepted
reads, candidate elision, failure discard, and retry are covered; legacy immediate
selection remains explicit. External stores, effects, async effects, mounts,
graph replacement/retirement, and default routing are not admitted by this proof.
The [invocation checkpoint](PytoLifecyleIntegInvocation.md) records exact evidence
and explains the remaining completion adapters as resource-specific wiring.

The [subscription checkpoint](PytoLifecyleIntegSubscriptions.md) is implemented
behind an additional proof gate. The operator deferred separate review to the
larger integration review; this is tested implementation, not independent
acceptance. No reviewers were dispatched for this checkpoint. The operator
approved private Python-lifetime ownership wrappers around explicitly counted
resources, so keeping a value snapshot cannot delay unsubscribe. Failed candidate
wrappers release idempotently even if a traceback retains them. The source module
documents why this split is necessary. Focused native verification: **226 passed**;
affected Python assembly: **41 passed**; full default: **981 passed, 13 recorded
visitor/host-order failures, 20 skipped**. No library, shared legacy handler,
runtime-selector, or historical snapshot changes are part of this checkpoint.

The [synchronous-effect checkpoint](PytoLifecyleIntegEffects.md) is also implemented
and tested behind a separate gate, with the same deferred review obligation.
Selected requests stay inert until proven outer publication; accepted resource
replacement/removal cleans up before setup. Stable dependencies reuse an active
effect, while multiple pending requests retain the latest callback even when
dependencies match. Ordinary/system setup and cleanup failures drain independent
actions and preserve actual publication evidence. Expanded native verification:
**234 passed**; the final extended effect golden/fault run: **8 passed**; affected
Python assembly: **49 passed**. Async effects, mounts, and normal routing remain
unchanged.

The eleven recorded graph/visualization failures were traced to an incomplete
visitor-interface migration: `context_lcm.ContextBase` kept the data but lacked
`own_committed_ui`, `own_committed_ui_entries`, and `iter_children`. Restoring
those read-only methods changes no storage or transaction semantics. All five
affected test files now pass (**15 passed**). The two recorded host sibling-order
failures are separate and not addressed by this correction.

Latest combined default native regression after this correction: **1000 passed,
2 recorded host sibling-order failures, 20 skipped, 1 warning**. The remaining
failures are the retained-row ordering case in
`tests/test_generic_backend_host_surface_runtime.py` and its native PySide6
counterpart in `tests/test_pyside6_native_host.py`. No graph failures remain.
Subscription/effect implementation review is still deferred, not independently
accepted; changes remain uncommitted at this verification checkpoint.

| Area | Actual State |
| --- | --- |
| Construction | Lifecycle-based common construction, explicit manager injection, and post-construction graph attachment are implemented and accepted through I1b |
| Single render completion | SC1 owner and SC2 real field-only render wiring are implemented; the accepted SC2 proof is private and graph-gated |
| Resource routes | Accepted callback/plain-value gates plus tested subscription/synchronous-effect gates; aggregate review is deferred for the latter, while async effects, mounts, and normal-route activation remain gated |
| Callback selection | Managed callback/key and local dispatch replace four manual stores; current-only stable dispatch, owned selection/removal, failures, and compatibility are accepted in the bounded checkpoint |
| Slot-call values | Configuration is declarative; one managed invocation record publishes/discards detached plain-value selection, identity/schema, and arguments together; legacy selection remains in its explicit compatibility record |
| Resource audit | SC3 caller/writer/resource audit is recorded, not an activated migration |
| Completion contract | Library and private consumer accepted; completion evidence now drives generation independently of cleanup/reuse; historical observation retained with a separately named current target |
| Full field migration | Bounded leaf arguments and plain-value slot-call selection are accepted; I3a and remaining I3c/resource-holder migrations and snapshot/transfer deletion are unfinished; acceptance does not certify I5 membership/resource cleanup |
| Generator detour | Astichi/YIDL native materialization regressions are fixed, committed, and pushed; original YIDL goldens are unchanged |

## Goal And Chosen Semantics

The objective is to replace bespoke context-state storage, candidate/current
transfers, and snapshot restoration with lifecycle declarations and generated
transaction behavior. Context evaluation and rendering algorithms remain domain
code. Resource delivery, subscriptions, effects, cancellation, and retirement
are not automatically handled by converting their holder fields.

The operator chose one outer render completion decision:

- Nested participating renders share the outer render's manager and render key.
- Local success remains provisional; only the outer owner publishes.
- Failure of an entered child pass makes the render attempt rollback-only, even
  when a parent catches that exception.
- A successful child does not independently publish values that survive a
  subsequent failure of that same outer render attempt.
- Local entry/reset/exit is separate from transaction completion.
- Multiple keys still gate which fields are writable. One manager does not
  imply all keys are active or that multi-key completion is atomic.
- Independently accepted work outside rendering, including invalidations and
  registrations, must not be erased by failed render cleanup. Existing writer
  routes need explicit policies; do not invent a new out-of-render registration
  API from this statement.

Earlier holder-first plans preserved independent child publication. Those
clauses are superseded only as specified in the single-cohort amendment. Do
not implement an old historical golden's observation as the new render contract.

## Read In This Order

1. [Current documentation index](../../README.md), repository `AGENTS.md`, and the
   owning library's `AGENTS.md`.
2. [Single-cohort amendment](PytoLifecyleIntegSingleCohortPlan.md): current
   ownership contract and explicit supersession of older assumptions.
3. [SC3 resource audit](PytoLifecyleIntegSC3.md): concrete writers, completion
   callers, resource categories, and activation gates.
4. [SC3-L0 completion plan](PytoLifecyleIntegSC3-L0Plan.md): the accepted design
   to apply at the private-consumer checkpoint, including exact Phase F-1 supersession and stop conditions.
5. [Overall integration plan](PytoLifecyleIntegPlan.md) and
   [I3a detail](PytoLifecyleIntegI3aPlan.md), interpreted through the amendments.
6. [Lifecycle library index](../../../../yidl-lifecycle/dev-docs/README.md) and
   [implemented scope fencing](../../../../yidl-lifecycle/dev-docs/TransactionScopeOwnership.md).

For exact acceptance evidence, read only the relevant archived ledgers:
[SC2](PytoLifecyleIntegSC2-ReviewLoop.md) and
[L0 design](PytoLifecyleIntegSC3-L0Plan-ReviewLoop.md).
Their pinned revisions remain historical evidence; newer dependencies do not
automatically inherit those verdicts. Some older active-plan status text still
says draft; use the exact recorded acceptance scope rather than that label alone.

## Repository Checkpoint

### Accepted Plain-Value Slot-Call Tuple, 2026-10-08

Pyrolyze runtime/fixtures: `050ec5bdfc36b434fd0ad4b32d99de50cc5352f0`.
Dependencies are unchanged from the private-consumer table below. Both
originating reviewers closed the repeated-recognition P2 after one bounded
correction, with no new findings. Final focused native: **206 passed**; affected
Python: **29 passed**; full default: **969 passed, 13 unchanged failures,
20 skipped**. The pre-correction broader unactivated run remained **44 passed,
11 unchanged failures**, and both reviewers checked unchanged legacy traces.
Historical JSON, shared handlers, runtime selection, and dependencies are
unchanged. See the invocation checkpoint for verbatim re-verdicts and scope.
Acceptance filing is documentation-only. No push, tag, or parent-pointer update
is implied; remaining resource completion and default activation are not accepted.

### Accepted Leaf Invocation Tuple, 2026-10-08

Pyrolyze runtime/fixtures: `b188301216486aee3b43c1ecc7b7fe89307d0273`.
Dependencies are unchanged from the private-consumer table below. Both reviews
returned GO with no findings. Focused native: **167 passed**; affected Python:
**23 passed**; full default: **957 passed, 13 unchanged failures, 20 skipped**;
broader unactivated: **44 passed, 11 unchanged failures**. Historical JSON and
runtime selection are unchanged. See the invocation checkpoint for the exact
tuple, verbatim reports, compatibility boundary, and residual pre-existing risk.
Acceptance filing was documentation-only. At that tuple slot-call selection was
next; its subsequent, separately accepted plain-value scope is recorded above.

### Accepted Callback Tuple, 2026-10-08

Pyrolyze runtime/fixtures: `6be1b8f610c13eda18a451688377370cb1dbb087`.
Dependencies are the unchanged tuple in the private-consumer table below.
Code/State GO/GO followed two bounded remediation rounds; all findings closed.
Full default: **950 passed, 13 unchanged failures, 20 skipped**. Focused native:
**160 passed**; affected Python: **24 passed**. Broader unactivated: **44 passed,
11 failures**, with the three callback UI failures explicitly resolved and
remaining identities unchanged. Historical JSON and runtime selector are
unchanged. See the callback checkpoint for verbatim reports and complete scope.

### Accepted Private Consumer Tuple, 2026-10-08

| Repository | Revision |
| --- | --- |
| `pyrolyze` runtime/fixtures | `b1461a1128da15c21dad482d41bd5792253904cd` |
| `yidl-lifecycle` | `05554397d1837ecbeafa36e4685477dd5ff30fc6` (docs-only after accepted runtime `4b86eec179942d96012aa4a1d92752a34cae87ef`) |
| `yidl` | `a7cc1de7b630b55bd194940ecad83f3f1738cf8a` |
| `astichi` | `1c47f781d3804130fdd61cbee07a3b2e4529158a` (released 1.1.3) |

Code and State independently reproduced their original counterexamples and
returned GO after one combined remediation. Three P2s closed: exception
truthiness must not mask errors, captured token metadata must fence admission
with sticky rejection, and contradictory completion records must not certify
generation or reuse. No new findings. Verbatim reports and exact verification
are linked from the consumer checkpoint. Subsequent acceptance/index filing is
documentation-only. Resource routes remain blocked; no tag/push/parent-pointer
update is part of this consumer checkpoint.

### Accepted Library Tuple, 2026-10-08

| Repository | Revision |
| --- | --- |
| `yidl-lifecycle` | `4b86eec179942d96012aa4a1d92752a34cae87ef` |
| `pyrolyze` controlling plan/runtime | `ac410240fc33459da31ffcc87863f915ed7e124e` |
| `yidl` | `a7cc1de7b630b55bd194940ecad83f3f1738cf8a` |
| `astichi` | `1c47f781d3804130fdd61cbee07a3b2e4529158a` (released 1.1.3) |

Library filing/index commits immediately following this tuple were
documentation-only. The subsequent consumer tuple above separately accepts
the Pyrolyze runtime changes; this older library tuple did not certify adoption.
All three review findings closed after one bounded remediation: diagnostic
annotation cannot interrupt cleanup, public same-key validation cannot borrow
before-hook write authority, and mutated token metadata cannot relabel evidence.

### Original Handoff Snapshot, 2026-10-04

These are the checked-out and published commits inspected for this handoff,
not a replacement for the older dependency tuple pinned in the design reviews.

| Owning Repository | Branch | Commit | Relevant Change |
| --- | --- | --- | --- |
| `pyrolyze` | `lcm-resume` | `a9596b32211abcdb28fa7684fbd51696d634d98e` | Documentation consolidation; latest accepted design checkpoint remains recorded below it |
| `yidl-lifecycle` | `lcm-resume` | `371dfa530a975c27f7a6c09a7648f7f00532ab29` | Documentation consolidation; published lazy/static mutable feature is already included |
| `yidl` | `main` | `a7cc1de7b630b55bd194940ecad83f3f1738cf8a` | Empty-resource test checks executable AST, not a deferred compile carrier |
| `astichi` | `main` | `54789e883f1a687d767a799381f68d395b4c57cb` | Deferred AST/provenance and native variadic materialization fixes |

At inspection, the three library/compiler repositories were clean. Pyrolyze
already had two untracked, unrelated documents:
`dev-docs/RenderingBackendBugList.md` and
`dev-docs/RenderingBackendDiscussionReport.md`. Leave them alone.

The parent checkout is dirty, with other projects, files, and unrecorded
submodule-pointer changes. Parent pointers were deliberately not updated by
the recent pushes. Do not commit/reset the parent, switch branches, create
worktrees, or absorb unrelated changes as part of this resume. Recheck status
at the start of the next task; this table is a checkpoint, not a live inventory.
This handoff and its index link are documentation-only additions on top of the
recorded Pyrolyze baseline. Their commit does not change the runtime checkpoint
or imply implementation of the pending completion contract.

## Code Map

Paths in this table are relative to the owning repository root.

| Repository / Path | Responsibility |
| --- | --- |
| Pyrolyze: `src/pyrolyze/runtime/context_state_lcm/render_attempt.py` | Private outer attempt, identity/ownership fencing, local completion guards, rollback-only propagation |
| Pyrolyze: `src/pyrolyze/runtime/context_state_lcm/field_only_render.py` | SC2 graph-level field-only admission and real render wiring; resource routes remain blocked |
| Pyrolyze: `src/pyrolyze/runtime/context_state_lcm/callback_render.py`, `event_handler_slot_context.py` | Accepted private callback admission/completion staging and declarative selection; other resources remain gated |
| Pyrolyze: `src/pyrolyze/runtime/context_state_lcm/slot_call_render.py`, `slot_call_slot_context.py` | Accepted private plain-value admission, approved-handler binding, and managed invocation selection; legacy resource dispatch is unchanged |
| Pyrolyze: `src/pyrolyze/runtime/context_state_lcm/resource_ownership.py`, `subscription_binding.py`, `subscription_render.py` | Tested hybrid ownership and subscription completion; retained snapshots do not own resources; aggregate review deferred |
| Pyrolyze: `src/pyrolyze/runtime/context_state_lcm/effect_binding.py`, `effect_render.py` | Tested synchronous-effect selection and post-publication setup with independent failure draining; aggregate review deferred |
| Pyrolyze: `src/pyrolyze/runtime/context_state_lcm/lifecycle_adapter.py` | Construction and lifecycle integration boundary |
| Pyrolyze: `context_state_lcm/context_base.py`, `_base.py`, `slot_context.py`, `render_context.py` under `src/pyrolyze/runtime` | Common slot/pass state and orchestration to migrate in bounded later steps |
| Pyrolyze: `src/pyrolyze/runtime/context_bare_refactor_lcm.py` | Decomposed context implementation exercised by the private proof |
| Pyrolyze: `src/pyrolyze/runtime/context_lcm.py` | Older monolithic LCM implementation/reference; not proof that the decomposed path is fully activated |
| Pyrolyze: `tests/data/lcm_integration` | Historical characterization and new construction/single-cohort canonical fixtures |
| Lifecycle: `src/yidl_lifecycle/transaction_yidl.py` | Accepted manager and retained `LifecycleTransaction`/`TransactionCompletion`; original-token completion authority |
| Lifecycle: `src/yidl_lifecycle/yidl/lifecycle_core.yidl` | Core generated completion/preparation and common write boundary |
| Lifecycle: `src/yidl_lifecycle/yidl/lifecycle_managed.yidl` | Effective per-key helper and hook contributions used by the complete decorator |
| Lifecycle: `src/yidl_lifecycle/yidl/lifecycle_owned.yidl`, `lifecycle_transient.yidl` | Additional generated writers/materializing getters that must honor the same candidate-write guard |
| Lifecycle: `src/yidl_lifecycle/_generated_lifecycle_base.py` | Checked-in complete decorator artifact; regenerate from YIDL, never patch as independent authority |
| Lifecycle: `src/yidl_lifecycle/lifecycle.py` | Harvest/build boundary; class generation compiles and executes the emitted AST, not a source round-trip |

The manager now retains immutable `TransactionCompletion` on the original token
and implements the accepted L0 phase-draining/eligibility contract. The private
owner now validates that original token's completion record after return or
exception. Field-only completion certifies generation from publication evidence,
not `reuse_ready` or `first_failure`; local cleanup separately fences reuse.
Neither partial application nor lost authority permits invented undo or retry.

## Next Checkpoints

### L0-1: Manager Outcome And Failure Protocol

Completed and accepted at the library tuple above. This checklist records the
implemented obligations; do not start another manager from it.

- Add immutable, token-bound terminal completion evidence on the original
  transaction, including actual publication/discard/after-action facts and
  original failures. Nested nonfinal completion leaves evidence unset.
- Capture participants and stable commit order once. Preserve existing return
  values, nesting, per-key isolation, legacy callback compatibility, and stale
  scope fencing.
- Stop dependent preparation at its first failure, but attempt discard for all
  captured participants and drain eligible independent cleanup.
- Continue independent application after unexpected application failure; do
  not claim failed application was atomic or that already published values
  were undone. After-hook eligibility follows actual apply/discard success.
- Guard same-key reentry, membership changes, and preparation-write permission;
  preserve deterministic, contextual error aggregation.
- Pin empty entered/unentered phases, missing required callbacks, ownership
  loss, mutation-before-error, and poisoned cleanup as specified in the plan.

This is a change to the existing manager, not a new manager/cohort API. No new
marker, enum, magic phase tags, savepoint, or cross-key atomicity is authorized.

### L0-2: Generated Guards, Hooks, And Goldens

Completed and accepted at the same library tuple, including complete and
core-only generated paths. A manager-only checkpoint was insufficient:

- Implement the before-hook candidate-write window and irreversible
  hook-to-field preparation boundary in YIDL resources.
- Cover effective managed-layer helpers, not only core hook resources.
- Guard managed/owned setters and transient/thaw/factory getters that create
  working storage; an existing token/value cannot bypass the guard.
- Permit before-hook self-staging and staging of captured later/unprepared
  participants; reject writes to prepared participants and writes from
  conversion/application/after actions.
- Wrap each independently declared inherited/local after hook so one failure
  does not skip independent hooks. Keep dependent actions dependent.
- Add the canonical generated failure fixture, runtime assertions, complete
  decorator/output goldens, and human-inspection variants.

Generated guards do not intercept mutation through arbitrary retained mutable
aliases. The callback contract prohibits those out-of-window mutations; do
not add defensive copies/proxies or claim detection that does not exist.

### L0-3 And Private Consumer Adoption

Completed and accepted at the private consumer tuple above. The owner and
field-only completion path now consume actual completion evidence. The old
transaction-failure JSON is unchanged and reproducible at its pinned manager
revision; a separately named current-library target covers draining and grouped
errors. No historical observation was silently regenerated.

The accepted adoption distinguishes publication, cleanup, and reuse:

- Coherent finalized full publication commits generation tracking even when an
  after-commit hook fails; retain the error and apply the documented reuse policy.
- Coherent unpublished discard rolls back generation tracking; failed/incomplete
  cleanup does not authorize automatic reuse.
- Missing/incoherent evidence, lost authority, or partial application quarantines
  the attempt. Never claim current-value undo or a successful generation.
- Empty commit/rollback/abort retain their entered-phase semantics. Generation
  decisions must not be inferred from `first_failure` or gated only by reuse.

The two pre-adoption seven-file failures listed below have been explicitly
transitioned and resolved. Original SC1/SC2 closures, empty cases, and the
original review counterexamples were reproved; current verification is below.
No event-handler callback holder or resource route was migrated in this patch.

That consumer checkpoint alone kept resource admission blocked. The subsequent
bounded callback checkpoint now admits only its private selection proof and
migrates its stores/callers, as recorded above. Subscriptions/effects/mounts/
overrides/legacy call sites remain separate work. Subsequent bounded leaf and
plain-value slot-call checkpoints are accepted as recorded above. Remaining
invocation/resource categories are next, not automatic runtime activation or
wholesale snapshot deletion.

## Verification And Commands

Current library verification: **376 passed, 46 skipped** on each of Python
3.12/3.13/3.14 with native assembly; **118 passed** in the focused Python-backend
manager/two-canonical-golden run. Both reviewers independently reproduced and
closed original counterexamples and checked exact generated artifacts.

Current accepted consumer verification on Python 3.12.12:

- Seven-file native: **147 passed**.
- Owner/field-only/characterization Python-backend subset: **128 passed**.
- Each reviewer independently ran the 128-test subset on both backends.
- Full default native: **937 passed, 13 unchanged failures, 20 skipped, 1 warning**.
- Broader decomposed, unactivated native: **41 passed, 14 unchanged failures**.
- Historical manager reproduction matches the preserved JSON; Black/diff checks
  pass. Broad failures are recorded debt, not an activation waiver.

The pre-adoption library-only Pyrolyze seven-file run was **125 passed, two failed**:
`test_unclassified_commit_failure_is_not_rolled_back_or_retried[apply_error]`
and `test_lifecycle_failure_completion_characterization_baseline`. They are
explicit consumer-transition obligations, not unrelated test debt. They are
resolved by the separately named target and explicit prepare/apply/after outcome
tests. At that earlier library-only checkpoint full/broader Pyrolyze suites had
not been rerun; the subsequent consumer counts above are the current evidence.

Originally verified after the compiler fixes, on Python 3.12 with the local native
extension rebuilt:

| Suite | Result |
| --- | --- |
| Astichi full suite, including its Python/native test matrix | 2292 passed, 92 skipped |
| Generic YIDL full suite | 299 passed, 2 skipped |
| YIDL-lifecycle full suite | 277 passed, 46 skipped |
| Pyrolyze seven-file integration baseline, rerun for this handoff | 127 passed |

Seven former generic YIDL failures were fixed without rewriting goldens:
an empty-resource carrier assumption, deferred source-file metadata, and five
dataclasses generation cases. Native fixes resolve deferred templates, use the
immediate argument slot instead of ancestor slots, traverse comparison targets,
and expand dictionary-display spreads. The native safety check remains enabled.
These fixes do not implement or certify Pyrolyze L0/resource migration.

The recorded SC2/SC3 focused Pyrolyze baseline was 127 passing tests; it was
reproduced during handoff preparation in 5.42s against the current dependency
commits in the table above, without changing runtime code. Historical
full-default evidence was 917 passed, 13 failed, 20 skipped; broader decomposed,
unactivated evidence was 41 passed, 14 failed. Those failures are recorded
baseline debt, not blanket permission to ignore new failures. Full/broader
Pyrolyze suites were not rerun during the compiler-fix detour.

From the Pyrolyze repository root, rerun the seven-file focused baseline:

```sh
env -u PYROLYZE_CONTEXT_IMPL -u PYROLYZE_USE_CONTEXT_LCM \
  PYTHONDONTWRITEBYTECODE=1 \
  PYTHONPATH=src:../yidl-lifecycle/src:../yidl/src:../astichi/src \
  ../.venv/bin/python -m pytest -p no:cacheprovider -q --tb=short \
  tests/test_runtime_context_state_lcm_render_attempt.py \
  tests/test_runtime_context_state_lcm_field_only_render.py \
  tests/test_runtime_context_state_lcm_construction.py \
  tests/test_runtime_context_state_lcm_context_base.py \
  tests/test_runtime_context_state_lcm_slot_expr.py \
  tests/test_runtime_context_state_lcm_leaf_rerender.py \
  tests/test_lcm_integration_characterization.py
```

The existing environment discovers Pyrolyze's pytest plugin. Do not also pass
`-p pyrolyze.compiler.pytest_plugin`, which registers it twice. See the
[characterization README](../../../tests/data/lcm_integration/README.md) for inspection
commands and historical-versus-target baseline policy.

From the lifecycle repository root:

```sh
env PYTHONDONTWRITEBYTECODE=1 \
  PYTHONPATH=src:../astichi/src:../yidl/src \
  ../.venv/bin/python -m pytest tests/test_transaction_yidl.py -q

env PYTHONDONTWRITEBYTECODE=1 \
  PYTHONPATH=src:../astichi/src:../yidl/src \
  ../.venv/bin/python -m yidl_lifecycle.regenerate_lifecycle_base

# Only after intentionally changing and reviewing the YIDL source:
env PYTHONDONTWRITEBYTECODE=1 \
  PYTHONPATH=src:../astichi/src:../yidl/src \
  ../.venv/bin/python -m yidl_lifecycle.regenerate_lifecycle_base --write

env PYTHONDONTWRITEBYTECODE=1 \
  PYTHONPATH=src:../astichi/src:../yidl/src \
  ../.venv/bin/python -m pytest -q
```

Golden fixture/run/regeneration mechanics are documented in the library's
[golden README](../../../../yidl-lifecycle/tests/data/goldens/readme.md). Review
generated diffs and run runtime assertions before accepting new output.
If native source changes, rebuild from the Astichi repository root using
`../.venv/bin/python native_engine/build.py`; otherwise the existing extension
can silently exercise an older native implementation.

## Scope And Stop Conditions

- Work in the owning repositories and current branches. No new worktree,
  parallel rollout branch, tag, or parent-pointer commit is implied by this
  handoff. Commit/push and roll-build instructions require the next task's
  explicit scope.
- Do not activate resource routes, replace legacy call-site authority halfway,
  invent selective child rollback, or redesign resource/refcount lifetime while
  implementing L0.
- Generic YIDL/Astichi changes are outside the accepted L0 scope. If existing
  holes cannot express the generated boundary, stop and discuss that exact
  limitation rather than changing the compiler under the library checkpoint.
- Audit real consumers before enforcing new completion guards. A legitimate
  incompatible callback/write is a stop-and-discuss case, not permission to
  discard work silently.
- Keep historical evidence unchanged except for an explicitly reviewed
  historical-versus-current disposition. Distinguish design acceptance,
  implementation acceptance, private adoption, and live activation throughout.
