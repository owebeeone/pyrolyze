# ImproveErrorMessagesProposal — SAFETY-AXIS REVIEW

**Review object:** `dev-docs/ImproveErrorMessagesProposal.md` (draft, 2026-12-12) and compiler messages  
**Baseline:** Pyrolyze `27354941b0fd8673e121a2844e0dd76a135c2531`, source identical to `64c8f4443c942085589e0d664a7b29404556365c`  
**Date:** 2026-12-12  
**Axis:** Unsafe repairs and recovery. Independent, adversarial, read-only. Filed verbatim by the lane owner.

**Verdict: NO-GO** — four P2 findings block adoption as written. I pre-commit to GO on a revision resolving P2-1 through P2-4 as specified.

---

## 0. Evidence base

`git rev-parse HEAD` and `git status --short` confirmed the clean tuple twice. `git diff --stat` showed only proposal and lock changes. Read the draft, `docs/guide/troubleshooting.md` 104–187, `src/pyrolyze/compiler/` diagnostics, facade, loader, v3_14 detection, validation and rewrite, plus `src/pyrolyze/import_hook.py` 95–215. `rg` inventoried 29 literal codes and diagnostic assertions across phase 3–5 and release-readiness tests. Static review only.

## Problem, requirement provenance, and scope

The user requests advice on human and LLM comprehension. Generic messages conceal distinct causes. Local wording changes are feasible. Only Pyrolyze developer documentation is editable by the lane owner. Compiler, dependencies and tests remain reference-only. No infrastructure prerequisite or measured LLM benefit established.

## 1. Findings

### [P2-1] Helper extraction loses reactive context

Draft 13–15, 54–55. Moving a `try` containing `use_state(0)` into ordinary Python loses compiler context and raises `RuntimeError` (`hooks.py` 40–47). Restrict extraction to ordinary computation. Verify repaired examples keep hooks and component calls in transformed scope.

### [P2-2] Import advice can discard guards

Draft 23–24. `detect.py` 443–486 flags entire import-only `if` and `try` blocks. Hoisting an optional import alone breaks startup without that package. Preserve guards and their dependencies. Check a guarded unavailable import still takes its fallback.

### [P2-3] Iterator truthiness misreports emptiness

Draft 52–55. `api.py` 285 accepts iterables. `if not items` misses `iter(())`. Restrict this advice to collections supporting emptiness checks and distinguish normal exhaustion from `break`. Check empty and nonempty generators and early exits.

### [P2-4] Assignment extraction defeats short-circuiting

Draft 63, `rewrite.py` 1134–1143. Hoisting `next(it)` from `result = enabled and use_state(n := next(it))` consumes input when disabled. Require preserving evaluation order and guards. Check a disabled branch leaves the iterator untouched.

## 2. Invariant analysis

Keep codes, locations, §3–4 distinctions and §8’s example. §8 reaches missing positional factories in double calls. §7 misses `obj.x = use_state(0)` because `_bound_names` raises uncoded `TypeError` before TARGET (`rewrite.py` 1203, 2468).

Keep SYNTAX, COMPILE, INVALID-PLAN, KEYED-SHAPE, FOR-TARGET, COMPONENT-CALL and override SHAPE/EMPTY/KEYWORDS. Clarify MISSING-KEY with stable unique keys, WITH-AS by helper kind, NESTED-COMPONENT and dynamic COMPONENT-PLACEMENT by enclosing scope, ASYNC-UNSUPPORTED, UNSUPPORTED-SYNTAX (`exec`, `eval`, both yields), override KEYS/ARITY with static scope and counts.

Preserve COMPONENT-RETURN-TYPE’s generated annotation and first-warning promotion (default off). Identify UNPARSE, MISSING-PROVENANCE, custom-hook NO-TRANSFORMED-SOURCE and missing-kernel `RuntimeError` as tooling failures. Keep ordinary missing-attribute behavior. No new source dumps needed.

## 3. Risks and next action

Revise the four unsafe hints first. Prioritize missing keys, context managers and uncoded assignment failures in subsequent work. Verify repairs against existing message-sensitive tests before claiming fewer retries.
