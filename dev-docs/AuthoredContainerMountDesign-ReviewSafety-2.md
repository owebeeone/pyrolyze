# AuthoredContainerMountDesign — SAFETY-AXIS REVIEW

**Review object:** `dev-docs/AuthoredContainerMountDesign.md` and its developer-docs index entry at `f62ccb6a759090f3af1fd336c43900544d28ab1d`, draft design gate.

**Baseline:** `pyrolyze` `f62ccb6a759090f3af1fd336c43900544d28ab1d`, `grip-pyrolyze` `dcce831e405a47e64a197e3793438287a38cbb89`, `pyrolyze-qt6` `677d1a569f27ecfc98720892349a0ac40a7b8621`, and `pyrolyze-tk` `f9f7779105f74a786213375e446875656d135ad4`. Repository sources were read with `git show` and `git grep` at those pins.

**Date:** 11 December 2026 (Australia/Sydney).

**Axis:** Safety of rejection, recovery, and native mutation boundaries. Independent, adversarial, read-only. The other axis runs in parallel. This report uses independent evidence and is filed verbatim by the lane owner.

**Verdict: NO-GO** — One new P2 finding blocks. All three prior Safety findings close at the design gate. I pre-commit to GO on a revision that resolves P2-4 as specified.

---

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| P2-1 | Track lookup scopes, earlier misses, and the relevant root set. | The clean caller's inferred default depends on the owning invocation's root set. Independently turning leaf B into a second default-capable root invalidates that scope and rejects before apply. An earlier missing selector is tracked, so the same clean caller follows backup → primary → backup on declaration changes. A still-matching broken forward rejects at its selected term. `dev-docs/AuthoredContainerMountDesign.md:119–141,259–265`. | Closed |
| P2-2 | Apply the entry point's existing application-root policy in preparation. | The one-to-two-root sequence now fails before either Transactional publication or Direct reconciliation. The old root stays live, and a later valid one-root update can apply. Qt and Tk own the cardinality check today. The design brings that policy into preparation. `dev-docs/AuthoredContainerMountDesign.md:151–161,246–252`. | Closed |
| P2-3 | Preserve legacy projection without a planner and reject new candidates missing required facts. | A bare or old store keeps the native-local named, explicit-default, and unqualified behavior. The engine routes explicit defaults through the native advert and leaves unqualified selectors unset. A new multi-root candidate requiring unavailable facts fails before publication, so the eligible legacy state and retry path survive. `dev-docs/AuthoredContainerMountDesign.md:183–191,246–252`, `src/pyrolyze/backends/mountable_engine.py:1522–1558`. | Closed |

## Changed-range analysis

The range from `0e9570a446271eb5271f7daf7c69769a06724e34` adds lookup-scope invalidation, pre-publication root admission, a no-planner compatibility path, and corresponding evidence scenarios. It also clarifies exposure defaults and typed forwarding, corrects the Direct function name, and identifies future guide edits. These changes match the remediation dispositions. The revised preparation boundary exposes one **new architectural root cause** in P2-4. Lookup invalidation identifies requests to replay, while the draft leaves membership of their joint candidate undefined.

## 0. Evidence base

- Verified all four `HEAD` values at entry and exit. Inspected the changed range, commit statistics, and `git show --check` for the draft and remediation plan. The whitespace check reported no errors. No writes, builds, or tests were run.
- Read the draft, index entry at `dev-docs/README.md:274–277`, prior Safety report, remediation plan, accepted requirements and checkpoint, workspace and repository instructions, and review-loop skill. Checked the authoring and registration rules, mount reference at `docs/user/Mount_And_Mount_Points.md:113–181`, component guide at `docs/guide/components.md:317–369,403–411`, runtime mode rules at `docs/user/Runtime_Modes.md:160–196`, and prior mount and Direct designs.
- Traced pinned root collection, candidate completion, scheduler boundaries, Direct body staging and adoption, mount engine routing and apply order, Qt and Tk host admission, and Grip's authored context and subscription path. Relevant locations are cited below.

## Problem, requirement provenance, and scope

The operator requested a design for one authored `with` invocation that emits ordered sibling roots, routes caller content in both modes, and retains caller state through placement changes. Ordinary conditional renders can add or remove a mount and its content. A live request that loses its route uses the existing rejection rule. The observed limitation is the one-root check in `src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:74–108` and `src/pyrolyze/runtime/direct.py:1992–2009`. The accepted requirements authorize the routing, recovery, and theme behavior. `dev-docs/AuthoredContainerMountRequirements.md:28–113,115–144`.

Deliverables are the Pyrolyze design, index, and review evidence. Remediation is confined to the design. Runtime, compiler, tests, requirements, Grip, and backend repositories are reference-only. Existing mount resolution and completion provide concrete starting points. P2-4 can be corrected at the runtime's affected-placement boundary using jointly staged inputs or an equivalent dependency-local approach. The planner seam remains feasibility work, and the correction requires no independent backend verification or application-wide transaction.

## 1. Findings

### [P2-4] The preparation boundary can split one valid dependent update

**Location:** `dev-docs/AuthoredContainerMountDesign.md:121–141,165–174,193–202`. The runtime preparer must evaluate the changed mount surface and its changed caller content together when one update changes both. The draft promises that result when both are already part of a candidate, but gives no rule for including independently queued renders whose attachment changes depend on each other. The draft's dynamic add/remove rule and the accepted checks for affected routes and retained placement govern this boundary. `dev-docs/AuthoredContainerMountRequirements.md:59–82,104–113`.

Start with one exposed `old` mount and a caller contribution selecting `old`. One reactive value change dirties two separate component boundaries before the drain while their common enclosing invocation stays clean. The provider removes `old` and exposes `new`. The caller changes its selector to `new`. The combined final layout is valid. Provider-first replay rejects the retained `old` request, and caller-first replay rejects `new` against the retained surface. Keeping both current scheduling boundaries can reject both halves and leave the previous layout indefinitely. Transactional drains one attempt per boundary and does not requeue a failed revision. Direct renders dirty fibers one at a time and likewise defers a failed body's retry to a later invalidation. `src/pyrolyze/runtime/context_state_lcm/render_context.py:195–197,274–313`, `src/pyrolyze/runtime/direct.py:1857–1878,2010–2028`.

Require preparation to include already-pending dependent emissions that affect the same route or attachment decision before deciding publication or native apply. Bound the decision to the affected placements and let independent work complete. The closure scenario queues both renders from one value change, exercises both queue orders in both modes, and checks that the jointly valid candidate applies with the surviving caller's state. Repeat with either side dirty alone and verify rejection preserves the old layout, bindings, and state.

## 2. Invariant analysis

- The original clean-caller, broken-forward, single-root admission, and no-planner attacks are addressed by the revised text. The failure-path distinction is explicit. Preparation rejects before publication or native writes. Actual native faults still follow each runtime's documented disable or retirement behavior. `dev-docs/AuthoredContainerMountDesign.md:119–191`, `docs/user/Runtime_Modes.md:182–192`.
- Effective capacity includes authored and retained occupants sharing a native attachment across aliases. The engine already groups keyed instances and checks capacity. The draft assigns Tk conflict facts and the detach/attach sequence for valid transitions to the prototype. `dev-docs/AuthoredContainerMountDesign.md:106–117,143–150,204–216`, `src/pyrolyze/backends/mountable_engine.py:1800–1835,1909–1938`, `src/pyrolyze/backends/mounts.py:533–617,761–766`.
- A valid move claims the surviving logical caller before retiring its source host. Direct adoption already separates state and hooks from native recreation, and actual removal still runs teardown. Transactional effects start only after publication. Controlled props, native callbacks, and attachment order remain implementation evidence for the move prototype. `src/pyrolyze/runtime/direct.py:2607–2641,2741–2796,2882–3001`, `src/pyrolyze/runtime/context_state_lcm/render_completion.py:1435–1501`.
- Theme lookup follows authored scope across routing. Grip already provides scoped overrides and reactive subscriptions. The draft confines styling to opted-in widgets and permits unsupported fields to retain toolkit appearance. `dev-docs/AuthoredContainerMountDesign.md:218–234`, `grip-pyrolyze` `src/grip_pyrolyze/core.py:162–195`.

## 3. Risks and next action

The mount reference still lists `name=` and demonstrates a bare string selector. Copying it can fail before routing. The requirements checkpoint records the separate guide correction, and the draft's typed forwarding example works independently of that edit. `dev-docs/AuthoredContainerMountRequirements-ReviewCheckpoint.md:55–62`.

Revise the draft to define the affected candidate boundary, then retrace P2-4 at the revised pin.
