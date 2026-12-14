# Improve PyRolyze error messages

These eight compiler diagnostics in PyRolyze 0.1.4 are the first ones I'd
revise. Keep the error codes and source locations. Where several mistakes
share a code, show the message that matches the author's code.

## 1. Unsupported control flow · `PYR-E-PHASE4-STRUCTURE`

**Current** — `PyRolyze does not support this control-flow form in render scope`

| Statement | Suggested message |
| --- | --- |
| `try` | Components can't contain `try` directly. Handle exceptions from ordinary computation in a helper function. Keep hooks and child components in the component. |
| `while` | Components can't contain `while` directly. For repeated UI, use a keyed `for` loop with stable, unique keys. Move only ordinary computation into a helper. |
| `match` | Components can't contain `match` directly. Use `if` and `elif` to select the UI. A helper can match ordinary data and return the choice. |
| `async for` | A component can't read an asynchronous stream with `async for`. Read the stream in an async function and update the state the component displays. |
| `async with` | A component can't use `async with`. Manage the resource in an async function and pass the result to the component. |

## 2. Import after executable code · `PYR-E-IMPORT-PRELUDE`

**Current** — `Reactive modules require a top-of-file import prelude before executable code`

**Suggested** — Put imports before executable statements. Keep a guarded
import inside its entire `if` or `try` block, including any fallback. Make
sure the names used by the guard and imports are available first.

If a guard needs a computed value, suggest moving the dependent import logic
to an ordinary helper module where that order can be preserved.

## 3. Invalid `with` statement · `PYR-E-PHASE4-WITH-SHAPE`

**Current** — `PyRolyze does not support with statements with more than one item in render scope`

**Suggested** — Use one item per `with` statement inside a component. Split
these items into nested `with` blocks in the same order.

**Current** — `'with expr:' without 'as' is reserved for PyRolyze container syntax`

**Suggested** — For a PyRolyze container, call it with parentheses, as in
`with panel():`. For an ordinary Python context manager, use an `as` target,
as in `with lock as _:`.

## 4. Unrecognised container call · `PYR-E-PHASE4-WITH-CONTAINER`

**Current** — `'with expr:' without 'as' is reserved for PyRolyze container syntax`

**Suggested** — PyRolyze doesn't recognise this call as a container. If you
intended a component, check its import and `@pyrolyze` decorator. For an
ordinary Python context manager, use `with open(path) as file:` or a similar
`as` binding.

## 5. Loop with an `else` clause · `PYR-E-PHASE4-FOR-ELSE`

**Current** — `PyRolyze does not support for-else in render scope`

**Suggested** — A component's `for` loop can't have an `else` clause. Python
runs that clause on normal exhaustion, even for nonempty input, and skips
it after `break`. Preserve that distinction. A helper can compute the
outcome from ordinary data. Keep hooks and UI calls in the component.

Only suggest `if not items` for an empty-state UI backed by a collection
such as a list. For a one-pass iterator, track whether the loop saw an item.

## 6. Complex expression with a reactive call · `PYR-E-PHASEC-SLOT-EXPR-FORM`

**Current** — `PyRolyze does not support walrus operators or comprehensions in slot-bearing expressions`

| Expression | Suggested message |
| --- | --- |
| Assignment with `:=` | This expression combines a reactive call with `:=`. Use a separate assignment at the same point in the evaluation order. Keep it inside the same condition, using an explicit `if` if needed. |
| Comprehension or generator expression | Separate the reactive call from the comprehension or generator. Preserve conditions, evaluation order and lazy reads. For repeated rendering, use a keyed `for` loop with stable, unique keys. |

Apply the same guidance to assignments and standalone calls. When both
forms occur, identify both. For example, in
`result = enabled and use_state(n := next(it))`, keep both `n = next(it)` and
`use_state(n)` inside `if enabled:` so disabled code consumes nothing.

## 7. Assigning the result of a reactive call · `PYR-E-PHASEC-SLOT-EXPR-TARGET`

**Current** — `PyRolyze does not support this assignment target for a slot-bearing expression; assign to a name or a tuple of names`

**Suggested** — Assign the result of this reactive call to a local variable
or unpack it into local variables, as in `count, set_count = use_state(0)`.

**Coverage gap in 0.1.4** — `() = use_state(0)` reaches this diagnostic.
An attribute, subscript or list target instead raises
`TypeError("unsupported assignment target")` without a PyRolyze error code
or source location. A separate compiler change could translate that exception
at the reactive assignment into this same diagnostic, pointing at the target.
Rewording alone only helps callers who already receive the diagnostic.

## 8. Incorrect native call · `PYR-E-PHASE7-CALL-NATIVE`

**Current** — `call_native(...) lowering requires call_native(factory)(...) shape`

**Suggested** — Pass the widget factory as the first positional argument to
`call_native`, then call the result
with the widget arguments. For example, write
`call_native(UIElement)(kind="label", props={"text": "Hello"})`.

This check catches double calls such as `call_native()(kind="label")`.
It doesn't diagnose a single `call_native(UIElement)` call.
