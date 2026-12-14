# Corrections to the proposed compiler messages

The [consistency](ImproveErrorMessagesProposal-ReviewConsistency.md) and
[safety](ImproveErrorMessagesProposal-ReviewSafety.md) reviews rejected the
wording at `27354941b0fd8673e121a2844e0dd76a135c2531`. The seven findings
describe five distinct problems. Accept all seven as documentation corrections.
Reviewers judge the revised text against these cases. The compiler stays at
its 0.1.4 behavior.

| Finding | Disposition | Closure check |
| --- | --- | --- |
| Consistency P2-1 | §2 preserves import guards and prerequisites. | Move a late import and a type-only block. The type-only dependency can remain absent. |
| Consistency P2-2 | §6 preserves conditions and evaluation order for both call sites. | In a guarded expression, the expensive initializer runs only when enabled. Check standalone and assigned calls and a mixed expression. |
| Consistency P2-3 | §7 distinguishes the actual exception paths from a proposed diagnostic change. | Check the code, path and line for an empty tuple and confirm the absence of those fields on attribute, subscript and list errors. |
| Safety P2-1 | §§1 and 5 limit ordinary helpers to ordinary computation. | Extract conversion and leave the hook and child component inside compiled code. |
| Safety P2-2 | §2 preserves a whole fallback block. | With the optional package absent the fallback still imports. |
| Safety P2-3 | §5 distinguishes normal exhaustion from emptiness. | Check zero and one yielded items and an early break. No reliance on iterator truthiness. |
| Safety P2-4 | §6 keeps conditional reads inside the branch. | Disabled code leaves the iterator untouched. Enabled code consumes exactly one item. |

Scope remains a usability recommendation. A later implementation would need
regressions for any changed diagnostics, including existing message assertions.
Other messages are evaluated in the review record.

## Check results before re-review

I used an isolated Pyrolyze 0.1.4 installation on Python 3.12. These checks
exercise the current compiler and sample repairs. They do not measure LLM
success or test a modified compiler.

- `emit_transformed_source` rejected a late direct import, a type-only import
  and a fallback block at line 3. Loading the corrected modules preserved
  both the skipped import and the fallback to `math`.
- The same API rejected the empty tuple with the documented code at line 4
  and the other three targets with an uncoded `TypeError`. Local tuple
  unpacking compiled.
- Assigned and standalone calls with `:=`, including calls that also used a
  comprehension, raised the expected error. Mounting the corrected component
  with the guard off consumed zero items and ran zero initializers. With it
  on, each ran once. In both cases a compiled child received the hook's
  initial value from the ordinary parsing helper.
- A helper using a real Python loop gave normal exhaustion for empty and
  one-item generators and skipped the loop's `else` after an early break.
