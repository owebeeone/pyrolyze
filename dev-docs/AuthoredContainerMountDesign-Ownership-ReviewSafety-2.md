# AuthoredContainerMountDesign — SAFETY-AXIS REVIEW

**Review object:** `dev-docs/AuthoredContainerMountDesign.md` and its index entry at `599482ee613776bb0387a432afbbd90f3251a7d3`, draft design gate.  
**Baseline:** Pyrolyze `599482ee613776bb0387a432afbbd90f3251a7d3`, Grip Pyrolyze `dcce831e405a47e64a197e3793438287a38cbb89`, Qt 6 `677d1a569f27ecfc98720892349a0ac40a7b8621`, and Tk `f9f7779105f74a786213375e446875656d135ad4`. Sources were read from pinned Git objects.  
**Date:** 11 December 2026, Australia/Sydney.  
**Axis:** Safety of independently updated caller lifetimes, native placements, and candidate rejection. Independent, adversarial, and read-only. I am the fresh same-axis reviewer. The other axis ran in parallel and nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: GO** — P2-6 closes at the design gate. No new findings or architectural root causes.

---

## Prior-finding closure table

| ID | Disposition | Original sequence traced | Status |
| --- | --- | --- | --- |
| Safety P2-6 | Keep one logical caller and independently project each native emission. | A toolbar emits a label and button into one host. A clean toolbar’s button moves alone, the toolbar rerenders and updates both hosts, a later invalid move preserves the accepted projection, and removal detaches both outputs and runs logical cleanup once. `dev-docs/AuthoredContainerMountDesign.md:45–71,261–301,369–375` | Closed |
| Consistency P3-1 | Include the layout walkthrough in the implementation-time guide changes. | The existing `ComponentRef` example keeps its native-local meaning. The draft calls for typed mount keys, explicit exposure, and the plain-child exposed-default case. `dev-docs/AuthoredContainerMountDesign.md:390–400`, `docs/guide/layout-and-mount-points.md:578–651` | Closed |
| Safety P2-5 | Discover public providers from the owning layout and explicit forwards. | An incoming frame and a second caller-supplied frame each fail to supply the recipient’s `actions` route, including with retained inputs. The panel’s own declaration or explicit forward can supply it. `dev-docs/AuthoredContainerMountDesign.md:75–101,358–368` | Remains closed |
| Safety P2-4 | Prepare pending changes that share a route or attachment together. | Provider and caller rename `old` to `new` in both queue orders. The combined group is valid, either change alone rejects, and unrelated work remains eligible. `dev-docs/AuthoredContainerMountDesign.md:165–195,272–276,344–350` | Remains closed |
| Safety P2-1 | Replay retained requests from their first selector. | An earlier match appears and disappears, selecting backup → primary → backup. A still-declared forward with a lost terminal target rejects. A second default-capable root invalidates the inferred default. `dev-docs/AuthoredContainerMountDesign.md:117–132,153–163,188–195,351–357` | Remains closed |
| Safety P2-2 | Check the entry point’s existing root admission during preparation. | An exactly-one-root host rejects a one-to-two-root update before publication or native writes and can later accept a valid one-root update. `dev-docs/AuthoredContainerMountDesign.md:197–211,334–337` | Remains closed |
| Safety P2-3 | Preserve legacy projection without host planning support. | Bare and older Transactional contexts preserve sole-root named and explicit-default anchors and plain attachment. A new route needing unavailable planning facts rejects before publication. `dev-docs/AuthoredContainerMountDesign.md:117–132,147–151,251–259,331–334` | Remains closed |

## Changed-range analysis

The range `6b7f10da61c90a9211fdef25f76df6b920809460..599482ee613776bb0387a432afbbd90f3251a7d3` changes caller collection and Direct application to operate per native emission, while preserving one logical owner and an explicit native traversal boundary. It adds the paired move, rerender, rejection, and retirement trace and names the layout guide update. The changes preserve public mount provenance, shared-anchor order, and candidate grouping. `dev-docs/AuthoredContainerMountDesign.md:45–71,75–101,133–151,165–195,278–301,358–400`

## 0. Evidence base

- Verified all four HEADs at entry and exit. Inspected the exact design diff, commit statistics, and the unchanged index entry at `dev-docs/README.md:274–278`. The requested `git show --check` reported no whitespace errors. No builds, runtime tests, or writes were performed.
- Read the draft, originating Safety report, ownership remediation plan, accepted requirements and checkpoints, workspace and repository instructions, and review-loop skill. Cross-checked `dev-docs/ApiDesignRules.md:48–83`, `dev-docs/SemanticUiLibraryDesignRules.md:14–71`, `dev-docs/MountAdvertsDagBuilder.md:90–157,284–374`, `dev-docs/DirectModeDesign.md:225–324`, `docs/user/Runtime_Modes.md:160–196`, `docs/user/Mount_And_Mount_Points.md:59–181`, and `docs/guide/components.md:317–411`.
- Traced the pinned runtime, mount engine, paired fixtures, normal Qt and Tk host entry points, and Grip context lookup. The specific paths and lines are cited below.

## Problem, requirement provenance, and scope

The operator asked for one authored `with` invocation that can emit sibling roots and route caller children in both modes. Mounts can appear and disappear through ordinary conditional rendering, with live invalid routes following the existing failure rule. The current single-root checks and Direct whole-body adoption explain the design change. The accepted requirements govern visibility, placement, update rejection, state retention, and opt-in reactive theming. `dev-docs/AuthoredContainerMountRequirements.md:28–144`, `src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:74–108`, `src/pyrolyze/runtime/direct.py:1990–2009,2607–2641`

The editable package is the Pyrolyze design, index, and review evidence. The requirements, implementation, tests, Grip, Qt, and Tk supplied reference evidence. Existing Direct emission collection and native recreation, Transactional completion, and the host-owned root checks provide concrete starting points for the proposed seams. The correction stays within the runtime placement design and introduces no independent verifier or unsupported dependency prerequisite. `src/pyrolyze/runtime/direct.py:2746–2849`, `src/pyrolyze/runtime/context_state_lcm/render_completion.py:442–465,1394–1433`, Qt 6 `src/pyrolyze_qt6/native_host.py:102–115`, Tk `src/pyrolyze_tk/native_host.py:171–184`

## 2. Invariant analysis

- **One caller lifetime survives independent placement.** With `left` and `right` initially in host A, the accepted projection holds two entries owned by one toolbar. A provider-only update changes `right` to host B and claims the surviving button before detachment. An independent toolbar rerender prepares updates for both destinations from that projection. If the next move is incompatible, the accepted roots, projections, and bindings stay live. A later valid update can use the retained identities. Removing the toolbar detaches both outputs and cleans up the single logical owner. Existing Direct code shows the exact single-`parent_native` assumption the design replaces, and the recreation path already uses effective widget props. `dev-docs/AuthoredContainerMountDesign.md:220–236,261–301,369–375`, `src/pyrolyze/runtime/direct.py:2173–2205,2746–2794,2882–2911,2972–3000`
- **Local discovery stops at native child boundaries.** If the moved output is itself a native container, its native-local advert and children stay in its layout, including when its native subtree is recreated. A sibling in either destination cannot select that advert. A clean routed child still occupies its accepted attachment when the destination’s own children update independently. Preparation checks the resulting host inputs together. `dev-docs/AuthoredContainerMountDesign.md:45–54,75–94,165–177,197–204`, `src/pyrolyze/runtime/direct.py:2821–2849`, `src/pyrolyze/backends/mountable_engine.py:1418–1507`
- **Failures preserve the right boundary.** A clean caller whose selected forward loses its terminal target still rejects at that term. Adding the first caller with its mount or removing the last caller with its mount can succeed as one valid group. Alias capacity overflow and a Tk frame’s final mixed `pack`/`grid` set reject before native application. Effects retain their documented mode-specific timing. Unexpected toolkit faults after application starts follow the existing recovery rules. `dev-docs/AuthoredContainerMountDesign.md:153–223,227–276`, `src/pyrolyze/backends/mountable_engine.py:1800–1835,1909–1923`, `docs/guide/troubleshooting.md:586–603`, `docs/user/Runtime_Modes.md:182–196`
- **Theme scope follows the authored caller.** Moving an output leaves its authored Grip lookup intact. Edits and presets apply to the widgets using that theme, unsupported fields retain toolkit appearance, and route selection remains independent of styling. `dev-docs/AuthoredContainerMountDesign.md:303–319,376–382`, Grip Pyrolyze `src/grip_pyrolyze/core.py:162–218`

## 3. Risks and next action

Direct group staging before the first native write and the Transactional read-only host planning seam remain implementation feasibility checks. The previously recorded mount-reference discrepancy is separate. Its `name=` and bare-string examples can fail before routing, and correcting them to `key=` and `mount_key(...)` is independent of this design gate. `dev-docs/AuthoredContainerMountDesign.md:323–337,384–388`, `dev-docs/AuthoredContainerMountRequirements-ReviewCheckpoint.md:55–62`, `src/pyrolyze/api.py:364–386`

File this verdict against the pinned draft for the lane owner’s design-gate disposition.
