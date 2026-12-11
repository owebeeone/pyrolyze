# Authored container mount implementation — STATE-AXIS REVIEW

**Review object:** Pyrolyze `c2b167be2de33e5fe5226887ad773b9d7a9d1908` against `dev-docs/AuthoredContainerMountRecoveryDesign.md`, design amendment with operator performance clarification, 12 December 2026.

**Baseline:** Core `600d2778d79b695cf9b952e88173f14f969207c9`. Unchanged Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip Pyrolyze `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Inspected committed diffs and clean pinned worktrees.

**Date:** 12 December 2026, Australia/Sydney.

**Axis:** State, rollback, ownership, notification delivery and retry. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — three P2 findings block.

---

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| P2-18 | Link covering app and child | Replacement reviewer replayed both orders and successors. One rejection then exchange or two bounded failures. | Original closed, see P2-22 |
| P2-19 | Capture adjacent outputs | Replayed status before missing group-box route, both modes and orders. Competitor withheld, independent menu accepted. | Original closed, see P2-23 |
| P2-20 | Collect separate failures | Replayed bare status and group-box failures with competing central label. Both diagnostics, no competitor. | Original closed, see P2-24 |
| P2-21 | Partition retries | Removed competitor and corrected group box during preparation. Two diagnostics total, effects `[0,2]` only for corrected owner. | Closed |
| Safety P2-1 | Retry rejected exchange | Sibling exchange and invalid successor passed both orders and modes. | Original closed |
| State 5 P2-12 | Equivalent native-local advertisement recreation prevents property-only sibling recovery | New probes use no advertisements. | Operator deferred only this case |

## Changed-range analysis

Core adds adjacent placement capture, invocation paths, role-based retry groups and Direct covering-owner links. P2-22 continues the established scheduler ownership cause. P2-23 and P2-24 continue incomplete placement capture through distinct paths. No new architectural cause identified.

## 0. Evidence base

Read workspace and member rules, review-loop, requirements on compatibility and state, design candidate membership, ownership and recovery checkpoints, round-seven plan and checkpoint, recovery amendment, Safety report, prior State report, merged plan and verification. Inspected `src/pyrolyze/runtime/authored_mounts.py:351–569` and runtime ranges below.

Offscreen `python -B -m pytest -q -p no:cacheprovider` passed 432 tests across all nine specified core files, 14 Qt, 10 Tk and four Grip tests. Additional transformed Qt probes used posted callbacks, both setter orders and extra drains. Four HEADs matched and porcelain status was empty at entry and exit.

## Problem, requirement provenance, and scope

The operator requires ordered authored roots, explicit destinations, forwarding, state continuity and delivery of valid latest layouts in both modes. Mixed interim reads are permitted. Core owns placement and refresh delivery under amendment lines 69–95 and 137–163. Existing Qt metadata sufficed. Local corrections in core, tests and records fit authorization. Qt, Tk, Grip, compiler and infrastructure remain references. No external prerequisite emerged.

## 1. Findings

### [P2-22] Direct drops a covered descendant from shared-host retries

`direct.py:2118–2144,2179–2222` stops participant discovery at a pending ancestor and records only enclosing revisions. In the valid sibling successor fixture, move `right(control)` into `left` after `with panel(phase)`. Direct reported status then central capacity errors and retained the original label with both effects `[0]`. Transactional delivered `[0,1]` and `[0,2]`. Carry covered descendant revisions through shared validation rejection and hold release. Require one rejection, latest central label, accepted status and stable extra drain.

### [P2-23] Retained adjacent helpers lose changed output

`direct.py:2976–2983,3088–3095` and `context_state_lcm/container_slot_context.py:231–244` omit retained helper calls from adjacent claims. In the app-owned adjacency fixture always call `adjacent(show)` and conditionally emit status inside it. Place it before or after the invalid panel. Both modes installed the competing status and delivered `[0,1]`. Compare retained helper projections under changed owner inputs. Require no status or competitor effect and preserve the independent menu control.

### [P2-24] Transactional child rejection obscures the app’s separate failed placement

`context_state_lcm/render_completion.py:1156–1169` stops at the deeper failure. `render_context.py:582–640` replays the ancestor through that same failure. In the bare P2-20 probe move left state and invalid status invocation into `app`, keep the invalid group-box child and compete for status. Only the child diagnostic appeared. The competitor installed with `[0,1]` and remained after correcting the child. Direct withheld it. Capture both invocation claims before rollback. Require both diagnostics once and no competing status or effect.

## 2. Invariant analysis

Covered reset, retirement, forwarding, multi-host cleanup and ordinary failure controls passed. Recomputed 40 pooled comparisons against `27681d68`. Direct sparse Grip and rejection exceeded 5% at 5.70% and 5.53%, investigated at 4.5 and 9.3 microseconds. Visible increases peaked at 2.90% Direct and 4.20% Transactional. No performance blocker established.

## 3. Risks and next action

The three deterministic failures survive extra drains. Keep acceptance pending and address the ownership variants together within the review limit.
