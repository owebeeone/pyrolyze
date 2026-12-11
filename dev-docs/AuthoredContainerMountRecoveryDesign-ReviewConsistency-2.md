# Authored container mount recovery design — CONSISTENCY-AXIS REVIEW

**Review object:** `dev-docs/AuthoredContainerMountRecoveryDesign.md` and its link from `AuthoredContainerMountDesign.md` at Pyrolyze `656513957e906868e09f28bc69cbeb5e0bd64667`. Draft amendment, focused second review, 12 December 2026.  
**Baseline:** Pyrolyze `97eda4f3a63951c6a867c7f0198ff9e26d98ff71`. Unchanged references were `pyrolyze-qt6` at `ab1a870327d6d11b474c54d5529a31ac83210598`, `pyrolyze-tk` at `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` and `grip-pyrolyze` at `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Inspected with `git diff` and line-numbered file reads.  
**Date:** 12 December 2026, Australia/Sydney  
**Axis:** Consistency with the controlling contracts, prior dispositions and acceptance evidence. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: GO** — Safety P2-1 closes at design level. No new findings.

---

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Safety P2-1 | Retain failed placement dependencies through deferred input release and reconsider the group when one member advances. | Retraced A moving from central to status and B moving from menu to status, followed by B's deferred central request. Lines 139–157 retain A's unchanged, unhandled revision and join it to B's successor before either can run independently. The recomputed proposal frees central for B and puts A at status. A different status request from B instead produces one further rejection. Without newer input, lines 159–163 stop automatic retries. Lines 184–190 require both posted controls, both orders and both modes. | Closed in design. |

## Changed-range analysis

The diff contains the two prior reports, the merged remediation plan and amendments to the revision dispositions, failed-group handoff and implementation checks. The base-design link and performance section are unchanged. The revision stays within the accepted Safety disposition. No new architectural root cause emerged.

## 0. Evidence base

- All four HEADs matched the supplied tuple and all four `git status --porcelain` outputs were empty at entry and exit. The diff from performance baseline `27681d68b482717246de157cf329bd4ed6ff170f` still contains documentation changes only.
- Read the amendment in full, both prior design reports and `AuthoredContainerMountRecoveryDesign-RemPlan.md`. Rechecked the requirements lines 70–113, base design lines 153–231 and `docs/user/Runtime_Modes.md:182–196` against the prior review's ownership and round-seven evidence.
- Retraced `src/pyrolyze/hooks.py:40–70`, `runtime/render_state.py:22–71`, `runtime/direct.py:1784–1800,1988–2038,3237–3251`, and `runtime/context_state_lcm/{render_context.py:336–350,387–431,445–485,_support.py:800–841}`. No code, tests or benchmarks ran.

## Problem, requirement provenance, and scope

The operator requires ordered multi-root placement, explicit routing and forwarding, state continuity, parity and delivery of the latest valid proposal even when input changes during preparation. Round seven exposed lost covered work and incomplete placement recovery. The prior Safety counterexample showed that rescheduling only the member with newer input could still strand a valid exchange.

The two schedulers own that delivery obligation under the base design's candidate membership rule. Retaining only the unresolved group's scheduling information through input release is a localized remedy. Existing engine facts and scheduler identities suffice. No additional backend guarantee, dependency or infrastructure prerequisite was introduced.

The authorized changes remain Pyrolyze design and review documents. Runtime, tests, compiler, Qt, Tk, Grip and benchmark tooling remain references.

## 2. Invariant analysis

- **Successful parent completion.** Lines 110–135 still require disposition of covered, installed children against committed handled revisions. The grouped reset retains its `[0, 1, 0]` acceptance check.
- **First introduction and inner overflow.** Lines 32–95 retain proposed and displaced placements before nested checks. The original competing-role exclusions and independent menu and tooltip controls remain at lines 174–182.
- **Retry and lifetime.** The revised rule separates ordinary body failure from placement rejection. It excludes retired instances, uses committed output for handled members, releases tentative resources and prevents unrelated notifications from restarting failed groups. Early incorporation of valid newer input remains permitted.
- **Compatibility and performance.** Existing keyed placement, Tk geometry, root admission, forwarding, legacy-host and logical cleanup obligations remain intact. The seven offscreen workloads and visible Qt checks remain feasible. The 10% investigation trigger remains a proposed working default under the operator's qualitative performance requirement.

## 3. Risks and next action

Implementation must demonstrate the handoff on the posted path, including invalid successors and extra drains. The earlier observation about retaining raw visible Qt measurements remains applicable. This review establishes no implementation or performance result.

Record the focused design verdict in the merged checkpoint.
