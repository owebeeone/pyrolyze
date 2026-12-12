# ImproveErrorMessagesProposal — Consistency-AXIS REVIEW

**Review object:** `dev-docs/ImproveErrorMessagesProposal.md` (draft) and compiler messages  
**Baseline:** `pyrolyze` at `27354941b0fd8673e121a2844e0dd76a135c2531`, clean at both checks. `git diff --stat` against `64c8f4443c942085589e0d664a7b29404556365c` showed only the proposal and lockfile.  
**Date:** 2026-12-12  
**Axis:** Consistency and diagnostic usability. Independent, adversarial, read-only. The other axis runs in parallel. Filed verbatim by the lane owner.

**Verdict: NO-GO** — three P2 findings block adoption as written. I pre-commit to GO on a revision resolving P2-1 through P2-3 as specified.

---

## 0. Evidence base

Read `docs/guide/troubleshooting.md` lines 22–187 before draft lines 1–79 via `git show HEAD:`. Read `src/pyrolyze/compiler/` diagnostics, facade, loader, validation and `kernels/v3_14/` detection and rewriting, plus `src/pyrolyze/import_hook.py` lines 95–215. `rg` and read-only Python AST inspection found 29 distinct literal codes including the default and warning. All nine current quotations match. No builds or tests run.

## Problem, requirement provenance, and scope

The user requested advice for people and LLMs. Generic messages obscure the failing construct. Reliable repairs matter more than extra prose. Only developer documentation is editable by the lane owner. Source, tests and dependencies are reference-only. Local wording corrections suffice for draft acceptance.

## 1. Findings

### [P2-1] §2 can remove an import guard

`detect.py` lines 443–486 diagnoses whole import-only `if` and `try` blocks. After a constant, `if TYPE_CHECKING:` guarding an optional import triggers line 23’s “Move this import”. Hoisting the import alone can break startup. Tell readers to preserve the enclosing guard and its dependencies. Check direct, type-only and fallback imports with the optional package absent.

### [P2-2] §6 can make conditional work unconditional

Line 63 advises extracting `:=`. In `result = enabled and (x := use_state(expensive()))`, extraction evaluates `expensive()` even when disabled. `rewrite.py` lines 1134–1143 and 1470–1507 inspect the whole expression. Require preserving evaluation order and conditions. Check both flag values, both emission sites and mixed comprehension/walrus cases.

### [P2-3] §7 misses ordinary invalid targets

`rewrite.py` lines 1203–1211 and 2460–2468 raise uncoded `TypeError` for `obj.value = use_state(0)` before the quoted diagnostic. An empty tuple reaches the code. Document this distinction and propose separate normalization following lines 2505–2515. Check attribute, subscript, list and empty-tuple targets for code and location. Implementation requires separate authorization.

## 2. Invariant analysis

**Surface walkthrough.** Extracting `try` into `parse_price` works. Splitting `with` and binding ordinary managers works. Keep §8’s example, specifying a positional factory. Only nested calls reach that check (`rewrite.py` lines 1700–1716, 2631–2632). Preserve location formatting and update wording assertions in `tests/test_ast_phase{3,4,5}*`.

**Remaining codes, by suffix.** Prioritize `MISSING-KEY` (plain loop versus missing selector), `UNSUPPORTED-SYNTAX` (retain exec/eval/yield variants), `ASYNC-UNSUPPORTED`, `NESTED-COMPONENT` and `WITH-AS` with valid alternatives. Keep `SYNTAX`, `COMPONENT-PLACEMENT`, `FOR-TARGET`, `KEYED-SHAPE`, `COMPONENT-CALL`, all five `APP-CONTEXT-OVERRIDE` variants and dynamic `COMPONENT-RETURN-TYPE` including first-warning promotion (`facade.py` lines 200–218). Keep `COMPILE`, `INVALID-PLAN` and hook `NO-TRANSFORMED-SOURCE`. Identify `UNPARSE`, `MISSING-PROVENANCE` and uncoded missing-kernel `RuntimeError` as compiler or installation problems.

## 3. Risks and next action

Proceed with a revised proposal prioritizing accurate repairs and `MISSING-KEY`. LLM improvement remains unmeasured. Compare first-attempt fixes on representative failures before claiming gains.
