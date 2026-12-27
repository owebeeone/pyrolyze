# Keyed capture acceptance

**Accepted** at PyRolyze `8054e970b9591fb8e437ff7057728f3bff6406d1` and GWZ `5dd9bf4fa54261d8d9806e3e8bff6eab88ff080b` after [Code](KeyedCapture-ReviewCode-3.md) and [Consistency](KeyedCapture-ReviewConsistency-3.md) both returned GO. Scope is the compiled keyed-loop lambda contract in [How it works](../docs/concepts/how-it-works.md), including the user-requested [typed fixture](../tests/data/gold_src/phase5_keyed_capture.py) and [kernel output](../tests/data/v3_14/goldens/phase5_keyed_capture.py).

The operator requested pushing the initial checkpoint before review. Both blind axes identified the same P2 nested-scope defect there. [Round one](KeyedCapture-RemPlan.md) fixed parameter and assignment shadowing. Code identified a remaining pattern-binding variant during recheck. [Round two](KeyedCapture-RemPlan-2.md) closed it. No open findings or known post-acceptance escapes. Existing dirty tracking may conservatively refresh a shadowed input.

## Evidence

- Before review, Python 3.12 full suite had 2,403 passes, 50 skips and 21 documentation failures. All 21 passed with local Tk available.
- Replayed the original 50 node IDs with pytest skip reporting. 45 lacked Tk and 2 lacked Dear PyGui. All 47 passed in 11.77 seconds with provider sources available. Two unconditional slow bootstrap skips passed in 1.76 seconds with their module marker lifted for that run only. One signature block is intentionally excluded from parsing.
- Final revision passed 72 focused cases including all compiler goldens. The broader final pytest selection (test_ast_*, test_context_graph*, test_direct_mode*, test_compiler*) passed 211 with only the two marked bootstrap skips. These counts overlap. Unrelated full backend suites were not repeated after remediation.
- The acceptance commit adds only the final reviews and this record. Markdown report hard breaks are preserved verbatim.
