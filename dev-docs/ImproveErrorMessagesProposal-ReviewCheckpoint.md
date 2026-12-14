# Compiler diagnostics review · 12 December 2026

**GO for the revised wording proposal.** Start with control flow and
keyed loops, where one message masks several distinct errors. Preserve
the code, path and line so existing tools can still identify each failure.
Treat the assignment exception as a separate diagnostic bug. No compiler,
runtime, test or dependency changes were requested or made.

## Decision record

| Revision | Consistency | Safety | Result |
| --- | --- | --- | --- |
| `27354941b0fd8673e121a2844e0dd76a135c2531` | [NO-GO](ImproveErrorMessagesProposal-ReviewConsistency.md) | [NO-GO](ImproveErrorMessagesProposal-ReviewSafety.md) | Seven P2 findings across five problems |
| `736e8c95dcb21200a64309be947139c30b9fb13c` | [GO](ImproveErrorMessagesProposal-ReviewConsistency-2.md) | [GO](ImproveErrorMessagesProposal-ReviewSafety-2.md) | All seven closed after one [revision and focused checks](ImproveErrorMessagesProposal-RemPlan.md) |

Both reviewers independently identified the risk of losing import guards
and changing conditional evaluation. Both also found that some assignment
targets bypass the coded diagnostic. The [proposal](ImproveErrorMessagesProposal.md)
was accepted at the second revision for guidance only. The two reviews used
the same compiler source as release `64c8f4443c942085589e0d664a7b29404556365c`.

One nonblocking example clarification followed acceptance. I added
`result =` to the §6 example as requested in Consistency P3-1. On the
published 0.1.4 compiler, the expression alone produced no diagnostic.
The assignment produced `PYR-E-PHASEC-SLOT-EXPR-FORM` at the expected line.
This changes the reproduction only. The suggested messages remain as reviewed.

## What to do with the rest

The 0.1.4 [compiler](../src/pyrolyze/compiler/) defines 27 distinct literal
`PYR-E-` codes, including the default. The [import hook](../src/pyrolyze/import_hook.py)
adds one. There is also a warning that can become an error. Codes count
categories, so one code can have several messages. The table covers the
other 19 compiler codes, grouped by recommendation. It omits the common
`PYR-E-` prefix.

| Codes | Recommendation |
| --- | --- |
| `MISSING-KEY` | **First addition.** A plain `for` needs a keyed iterable. If the loop already uses `keyed(items)`, tell the author to add the missing key function to that call. Both need stable keys unique among siblings. |
| `PHASE4-WITH-AS` | Distinguish a container from a hook. Remove `as` for a recognised container. For `use_state`, show tuple assignment. |
| `PHASE4-NESTED-COMPONENT`, `ASYNC-UNSUPPORTED` | Point to the component by name. Suggest a module-level child with explicit arguments, or a synchronous component reading state updated by async work, respectively. |
| `UNSUPPORTED-SYNTAX` | Retain the specific offending form. For `yield` and `yield from`, suggest preparing data separately. For `exec` and `eval`, suggest explicit control flow. |
| `COMPONENT-PLACEMENT`, `SYNTAX`, `PHASE4-FOR-TARGET`, `PHASE4-KEYED-SHAPE`, `PHASE5-COMPONENT-CALL` | Keep. Preserve the enclosing statement and component names, Python syntax details and existing concrete fixes. |
| `APP-CONTEXT-OVERRIDE-SHAPE`, `APP-CONTEXT-OVERRIDE-EMPTY`, `APP-CONTEXT-OVERRIDE-KEYWORDS`, `APP-CONTEXT-OVERRIDE-KEYS`, `APP-CONTEXT-OVERRIDE-ARITY` | Keep the rules and examples. Adding expected and supplied counts where statically known is optional. |
| `COMPILE`, `INVALID-PLAN` | Keep the fallback and missing module name diagnostics. |
| `UNPARSE`, `MISSING-PROVENANCE` | Identify compiler failures so an agent doesn't rewrite valid UI code on speculation. |

Keep the generated annotation in `PYR-W-COMPONENT-RETURN-TYPE` and the
first warning's location when promoted to `PYR-E-COMPONENT-RETURN-TYPE`.
Label `PYR-E-NO-TRANSFORMED-SOURCE` and the uncoded missing-kernel
`RuntimeError` as tooling failures. Preserve ordinary Python attribute errors.
The separate uncoded assignment error is covered in proposal §7.

### A concrete example for a coding agent

Today both `for item in items` and `for item in keyed(items)` can return
“Mutable loop must use keyed(items, key=...)”. Even a tuple literal triggers
the first case. The useful edit depends on which expression the user wrote.

- Plain loop — “Wrap the iterable in `keyed(...)`. Choose a stable key unique
  to each item, such as `keyed(items, key=lambda item: item.id)` if IDs are unique.”
- Already keyed — “Add a key function to this `keyed` call. Use a stable,
  unique value for each item.”

Retain the code and location for tools. Use the actual syntax at the error
site to select the hint. In particular, the internal suggestion
`defer_to_later_phase` gives an agent no repair to make.

## How to measure the benefit

Give fresh sessions the same broken snippets, project context and tool budget
with either the current or proposed diagnostic. Record first-edit success,
retries and silent behavior changes. A repair must compile and pass a behavioral
check, such as preserving selection after a list reorder or leaving an iterator
untouched on a disabled branch. Report results per error family. The review verified
compiler behavior on examples. The effect on model success rates is unknown.
