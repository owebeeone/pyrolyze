# Authored container mount implementation — CODE-AXIS REVIEW

**Review object:** Authored container mount implementation, round 2, settled candidate. `pyrolyze/dev-docs/AuthoredContainerMountDesign.md` at the candidate revision is the accepted controlling design and retains its draft heading. The implementation is at the review gate.  
**Date:** 12 December 2026, Australia/Sydney  
**Axis:** Code and Surface. Independent, adversarial, read-only review of runtime contracts, call paths, compatibility, and author-facing documentation. The other axis runs in parallel. Nothing here relies on its current-round findings. Filed verbatim by the lane owner.

| Repository | Baseline | Reviewed HEAD |
| --- | --- | --- |
| `pyrolyze` | `f565e7199b2f3878b6ca2450c74d509e4d0e61cd` | `d73e0ddba09dadce09583146b98bd36d51881e8e` |
| `pyrolyze-qt6` | `677d1a569f27ecfc98720892349a0ac40a7b8621` | `5080c0e7305b93208a6f763854b9c01aa080833b` |
| `pyrolyze-tk` | `f9f7779105f74a786213375e446875656d135ad4` | `a057858c10abea54f68f818d1114694cb39fe106` |
| `grip-pyrolyze` | `dcce831e405a47e64a197e3793438287a38cbb89` | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` |

**Verdict: NO-GO** — One P0, two P1, and two P2 findings block. One P3 is nonblocking. The review identifies one new architectural root cause. The remaining architectural failures continue previously filed roots.

---

## 0. Evidence base

- Verified `git rev-parse HEAD` and empty `git status --porcelain` at the start and end in all four worktrees. Reviewed the pinned baseline and remediation diffs, used `git show HEAD:` for controlling documents and prior findings, and read source with line numbers in the verified worktrees.
- Read the layout and composition guides, public mount reference, and Grip demo guide before the design and code. Read the accepted requirements, design, ownership and requirements checkpoints, implementation brief, prior Code review, and merged remediation plan. Consulted the filed round-one State findings for architectural root accounting.
- Traced `pyrolyze/src/pyrolyze/runtime/direct.py:1109–1138,1738–1753,1923–2052,2130–2213,2273–2599,2630–2818`; `runtime/authored_mounts.py:76–175,249–360`; Transactional root collection and scheduler in `runtime/context_state_lcm/container_slot_context.py:86–189`, `render_context.py:253–381`, `_support.py:712–756`, and `render_completion.py:1119–1159,1662–1681`; and native lookup in `backends/mountable_engine.py:1427–1603`. Traced the normal integration through `pyrolyze-qt6/src/pyrolyze_qt6/native_host.py:278–353`, `pyrolyze-tk/src/pyrolyze_tk/native_host.py:333–402` and `engine.py:49–82`, and Grip’s `examples/themed_panel`, `src/grip_pyrolyze/appearance.py`, and `tests/test_themed_panel.py`.
- Ran the authorized focused suites using the four worktrees on `PYTHONPATH`, `QT_QPA_PLATFORM=offscreen`, `PYTHONDONTWRITEBYTECODE=1`, `python -B`, and pytest with the cache provider disabled. Core authored mounts, Direct parity and failures, and context graph tests gave **145 passed**. Qt authored container tests gave **8 passed**, Tk authored container tests **6 passed**, and Grip themed panel tests **4 passed**.
- Reran counterexamples in separate Direct and Transactional processes through real Qt `mount_root`, using `load_transformed_namespace`, queued setters, `run_pending_invalidations()`, and native inspection. Also mounted the exact two layout guide examples and ran the Grip demo’s `--help`. The findings below specify the failing source shapes and observed results.
- Supplied logs record full runs of 1,595 core passes, 479 Qt passes, and 77 Tk passes. The supplied `round-2-grip-pyrolyze-full.log` contains two earlier Tk failures from looking up a frame’s `font`. The pinned code reads the frame’s background separately, and my four-case rerun passed. I did not rerun the full Grip suite. Supplied package evidence records eight passing Twine checks, candidate wheel imports, and all four older-core backend smoke runs against PyRolyze 0.1.2.

## Problem, requirement provenance, and scope

The operator asked to remove the one-root limit for authored `with` components while preserving native placement and the existing ownership boundary. The accepted behavior includes sibling emission order, explicit public exposure and invocation-specific forwarding, fallback to one eligible native host, validation of dynamic routes and enclosing placements before mutation, and mode parity. The operator also requested one opt-in live Grip theme schema for Qt and Tk, with unsupported fields left to the toolkit. The existing native hosts already support sibling attachment within eligible parents, as demonstrated by the native guide examples and the corrected main-window role swap.

Authorized changes cover the Pyrolyze runtime, guides, and tests, Qt and Tk host integration, Tk geometry constraints, and the Grip Pyrolyze schema and demo. Grip core, YIDL, other backends, workspace configuration, and interpreter packaging are reference-only. Release decisions and further performance tuning are deferred. The blocking failures have responsible components in the Pyrolyze runtime. Available engine and host facts suffice to reproduce and validate them. The evidence establishes no need for an independent native adapter check, a backend API change, or a dependency upgrade.

**Separate infrastructure follow-up.** The supplied official Tk release-check log fails at Tcl initialization. The interpreter expects Tcl 9.0.3 and loads a 9.0.4 script. The mismatch prevents that environment from running the check. Repeat the release check with a matching interpreter and Tcl installation. The focused native Tk tests succeeded, and the mismatch does not establish an implementation defect.

## Prior-finding closure

| Original ID | Original axis | Rerun and evidence | Disposition |
| --- | --- | --- | --- |
| P1-1 | Code | Reran the real `QMainWindow` central/status-role swap in both queue orders and both modes. It now swaps roles on the same window. Each sole change rejects and preserves both roles. The original finding’s independent-work check still fails in Transactional when the invalid authored update consumes an unrelated pending label update. A valid combined update on first authored admission also still depends on queue order. | **OPEN** |
| P2-1 | Code | Disabled the exposed grid-cell default while leaving its caller label alive. Both modes now reject during preparation with `panel [default]` and retain the same grid and label. Transactional committed UI remains equal to the previous projection. Removing the caller and destination together succeeds. | **CLOSED** |
| P2-2 | Code | Mounted public and native-local `same` advertisements on one Qt layout with a label between their anchors. The caller starts after the intervening label, moves before it when public exposure disappears, and retains that placement when a duplicate public key is rejected. Both modes agree. | **CLOSED** |
| P2-3 | Code | Through Qt, interleaved generated `A`, raw `call_native` leaf `B`, and generated `C`. The native layout gives `A, B, C` in both modes. The focused raw caller leaf also passes. P0-1 concerns a distinct loss of the raw node’s subtree. | **CLOSED** |
| P2-4 | Code | Reran the original nested component with an empty keyed loop between legal roots. Both modes mount it, reject a nonempty structural root, keep the accepted placement, and recover when the loop empties. P2-6 concerns a distinct empty mount-directive representation in Transactional. | **CLOSED** |
| P3-1 | Code | The reference now uses `key` and typed `mount_key(...)`, distinguishes native-local and exposed ownership, and links to a forwarding example. The corrected native-local grid and authored examples mounted in both modes. | **CLOSED** |
| P3-2 | Code | Suppressed only Qt’s planning registration at the normal host entry point. Both modes now diagnose direct multi-root and exposed calls as requiring a host with authored mount planning. A legacy native-local named call still attaches. P2-5 records the older-host prewrite failure that continues the separate round-one State finding. | **CLOSED** |
| P3-3 | Code | Reran all four Grip demo tests. The revised check inspects the native body background, routed counter button appearance, shared body and content order, unthemed peer, and one counter lifetime through state change, theme edit, preset change, and cleanup. | **CLOSED** |

## 1. Findings

### [P0-1] Direct Mode silently drops the subtree of a raw routed caller

**Location:** `pyrolyze/src/pyrolyze/runtime/direct.py:1124–1135`, compared with Transactional `context_state_lcm/context_base.py:541–570`.

The **Collect roots and caller content separately** contract preserves a routed native root’s own layout. The documented `UIElement` constructor accepts `children`. Through Qt `mount_root`, have a panel expose a default on its `QVBoxLayout`, and call `call_native(caller_tree)()` in its caller body. Have the factory return a `QWidget` whose children contain a `QVBoxLayout` and a label. Both mounts succeed. Transactional shows the nested label. Direct places the `QWidget` at the requested destination but `widget.layout()` is `None`, silently omitting the entire subtree.

The new gate permits raw authored caller emissions when planning is available, while `_DirectScopeCtx.call_native()` still constructs an emission with `children=[]`. The baseline rejected this raw caller form, so the change introduces successful false composition on the newly supported path.

Preserve the returned native subtree when translating the raw emission into Direct’s existing emission tree, including stable child identity and the children used by preflight. Add a paired native regression that inspects a routed factory’s nested layout and label at mount and after a rerender.

**Architectural classification:** New, non-architectural. The existing Direct emission tree already represents native descendants. The defect is loss of data when constructing that tree.

### [P1-1] Transactional candidate membership still depends on the accepted tree

**Location:** `pyrolyze/src/pyrolyze/runtime/context_state_lcm/render_context.py:253–283,322–349` and `_support.py:723–742`.

The scheduler must prepare all pending contributors to an affected attachment together and leave independent work eligible after rejection. See **Candidate membership** and **Route and attachment checks**. Transactional admission uses accepted authored ancestry and `_host_has_authored_roots()`. A host receiving its first authored invocation has neither signal.

Mount a `QMainWindow` with two ordinary child components. `gate()` initially emits nothing. `plain()` initially emits the central `QLabel`. Queue `gate` to introduce `with panel(): pass`, where `panel` emits a central `QLabel` and `QMenuBar`. Also queue `plain` to remove its label. The final proposal has exactly one central widget. Transactional rejects gate-first with `panel [enclosing placement]: mount point 'central_widget' exceeds max_children=1`. Plain-first succeeds. This is the same shared-membership failure as round-one Code P1-1 on first admission.

The existing isolation requirement also remains open. Add an independently stateful label in a separate sibling `QWidget` to the original role-swap fixture. Queue a panel-only invalid update and the label update in either order. Transactional collapses the queue to the application boundary and consumes the label’s pending work. The label stays `before` after rejection and a second flush. In Direct it updates to `after`. The plain-only invalid update permits the separate label update in both modes.

Close membership over the pending revisions implicated by the prepared output, including first admission. Preserve independent pending work when a coalesced ancestor fails authored attachment preparation. Extend the original native fixture with the new-admission pair and the separate-host update, with both queue orders.

**Architectural classification:** Existing round-one shared candidate membership and isolation root. The original successful swap now passes.

### [P1-2] Direct Mode sends a new authored placement to the native engine without checking its existing parent

**Location:** `pyrolyze/src/pyrolyze/runtime/direct.py:1930–1956,2520–2542,2562–2592,2737–2740`; retirement reaches `pyrolyze-qt6/src/pyrolyze_qt6/native_host.py:327–330`.

The **Route and attachment checks** contract requires enclosing placement validation before Direct commits staged state or writes native widgets. In the same `QMainWindow` setup as P1-1, queue only `gate` to introduce the two authored roots. The existing ordinary central label stays live. Transactional rejects in preparation and leaves the previous window usable. Direct reaches native `central_widget` capacity validation, raises `ValueError`, and retires the root. `root.widget` is `None` after the exception.

This fails with one pending revision. The nested prepared call skips independent enclosing validation. Its ordinary wrapper validates the new roots’ descendants and checks application-root admission when relevant. It never builds the changed attachment set of the wrapper’s existing native parent. The shared-host branch does not run for this first admission. The capacity violation is determinable before native work with the existing engine facts.

Project the wrapper’s new contributions, including those with no prior native entry, into the established native parent’s candidate attachment set before applying. Add a native regression for the sole invalid revision that observes zero native writes, the same live root and central widget, and successful recovery on a later valid revision.

**Architectural classification:** New. This is an enclosing native-parent preflight gap with a single participating revision. Round-one application-root admission concerns a different boundary and policy.

### [P2-5] Direct Mode detects missing planning after an ordinary ancestor has patched

**Location:** `pyrolyze/src/pyrolyze/runtime/direct.py:2503–2507,2570–2573,2711–2715,2749–2750`.

The design’s older-host compatibility rule keeps legacy native-local routing and requires a missing planning capability to reject before the affected candidate writes. On the normal Qt host, suppress only planning registration. Mount an outer `QWidget` titled `outer:False`. It calls an ordinary component that owns an inner widget and renders `with panel(increase):` with a working native-local route. Change one outer state value that sets the title to `outer:True` and makes the nested panel emit a second root.

Both modes report `panel requires a host with authored mount planning`. Direct has already changed the same outer widget to `outer:True`. Transactional retains `outer:False`. Direct’s enclosing check depends on a local authored-call marker, and capability-only projection skips ordinary component calls. The updated legacy diagnostic works when the authored invocation is directly visible to the enclosing frame.

Carry capability admission through the affected ordinary call path before applying enclosing props. Extend the no-metadata test with the ordinary wrapper, the preceding property change, and a subsequent valid update. Assert the previous properties and native-local placement after rejection.

**Architectural classification:** Existing round-one State P2-6 missing-capability prewrite boundary. The ordinary wrapper shows that the remediation’s reach remains incomplete. It adds no new architectural root to the count.

### [P2-6] Transactional Mode treats empty mount directives as structural roots

**Location:** `pyrolyze/src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:94–105,178–189`; compare `pyrolyze/src/pyrolyze/runtime/direct.py:2153–2161`.

The requirements’ **Multiple roots** clause rejects a disallowed structural slot when it contributes a native root. Under `QVBoxLayout`, mount an authored panel that emits label `A`, then `with mount(default): pass`, then label `B`. Direct mounts the two labels in order. Transactional raises `native container helpers must emit exactly one root UIElement`. Empty `mount(no_emit)` and empty `mount(mount_key("nothing"))` show the same divergence.

Transactional treats the retained directive record itself as emitted UI and then fails the root-kind test. Check whether the structural directive contains a native root before applying the eligibility rule. Add a paired case for an empty directive between two legal roots and a nonempty directive in the same position. Verify that the second case still rejects before publication.

**Architectural classification:** New, non-architectural. This is a local eligibility predicate for a retained structural record. The original empty-keyed Direct failure is closed.

### [P3-4] The composition guide still introduces an exactly-one-widget requirement

`pyrolyze/docs/guide/components.md:317–321` introduces authored `with` usage as available when the component makes exactly one widget. The same section at `365–372` permits several siblings, and the rule table at `416` requires at least one eligible root. The introduction can cause a reader to add the native wrapper the feature allows them to remove. Introduce the example as the single-root case, then verify the opening description and table agree with the multi-root example.

**Architectural classification:** New, non-architectural documentation issue.

## 2. Invariant analysis

- **Scoped exposure and exact selectors.** A real Qt probe called a passed `ComponentRef` twice under separate forwards. Each outer route reached its own invocation. `mount_key("RIGHT"), mount_key("left")` fell through to `left`. Both implementations placed each inner caller child before its outer caller child. Ordinary nested calls and authored `with` calls hid an unforwarded key in both modes.
- **Anchor order and ownership.** Same-anchor aliases kept caller emission order. Public and native-local matching chose their respective anchors on the same host. The focused split-output and native-wrapper move tests retained caller state. A declared forward losing its terminal target rejected even with a usable later selector.
- **Validation and recovery.** Paired capacity, default-host inference, last-exposure removal, and installed application-root tests passed. Tk’s normal host rejected mixed `pack` and `grid` on one frame and recovered to valid layouts. Qt and Tk supply planning facts before the initial render. Their adapters already provide the facts needed by the failed runtime cases.
- **Grip context and appearance.** Both normal host entry points run `configure_store` before rendering. `ThemeModel` installs the Grip session there, the authored caller reads the live value, and the portable panel passes resolved appearances to both adapters. The adjacent unthemed panel passes `None`. Tk applies the supported button font size and leaves button colors to the toolkit.

## Surface

The layout guide’s native-local example uses `advertise_mount(key, target=...)` in a native grid. `mount(mount_key(key))` picks the named cell. `default=True` there serves `mount(default)`, while unqualified children follow the grid’s ordinary native rules. The authored example uses `expose=True` to publish a named destination on a component invocation. Its exposed `default=True` routes the unqualified label to the body. Its `with header():` body forwards the header’s public `actions` key as `header_actions`, sending the button through that particular invocation. Both exact guide examples mounted and had the documented attachments in both modes. The composition guide’s contradictory opening is P3-4.

The Grip guide takes the reader from installing a matching PyRolyze checkout and native backend to `python -m examples.themed_panel qt` or `python -m examples.themed_panel tk`. The CLI takes one required backend. By default it opens the native loop. `--check` exercises the demo and exits. The guide shows the runtime environment override, and the source closes the root and Grip session. The adjacent `panel(widgets, None)` example shows how an author opts out.

## 3. Risks and next action

Keep the implementation gate closed and apply the bounded review-loop disposition to the existing and newly demonstrated architectural roots before any further patch. A later pinned review must establish that invalid proposals leave accepted widgets and bindings usable, independent valid work can complete, and routed raw subtrees appear in both modes. Native widget reuse and focus during a host move remain toolkit-dependent.
