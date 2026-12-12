# Improve PyRolyze error messages

These eight compiler diagnostics in PyRolyze 0.1.4 are the first ones I'd
revise. Keep the error codes and source locations. Where several mistakes
share a code, show the message that matches the author's code.

## 1. Unsupported control flow · `PYR-E-PHASE4-STRUCTURE`

**Current** — `PyRolyze does not support this control-flow form in render scope`

| Statement | Suggested message |
| --- | --- |
| `try` | You can't use `try` directly inside a component. Move the exception handling into an ordinary Python function and call it from the component. |
| `while` | You can't use `while` directly inside a component. For repeated UI elements, use `for item in keyed(items, key=...)`. For computation, move the loop into a helper function. |
| `match` | You can't use `match` directly inside a component. Use `if` and `elif` to choose what to display, or put the pattern matching in a helper function. |
| `async for` | A component can't read an asynchronous stream with `async for`. Read the stream in an async function and update the state the component displays. |
| `async with` | A component can't use `async with`. Manage the resource in an async function and pass the result to the component. |

## 2. Import after executable code · `PYR-E-IMPORT-PRELUDE`

**Current** — `Reactive modules require a top-of-file import prelude before executable code`

**Suggested** — Move this import to the top of the module, before constants,
function definitions and other executable statements.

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

**Suggested** — A component's `for` loop can't have an `else` clause. If you
want to show an empty list message, use a separate `if not items:` check.
For logic that depends on whether the loop reached `break`, move the loop
into a helper function.

## 6. Complex expression with a reactive call · `PYR-E-PHASEC-SLOT-EXPR-FORM`

**Current** — `PyRolyze does not support walrus operators or comprehensions in slot-bearing expressions`

| Expression | Suggested message |
| --- | --- |
| Assignment with `:=` | This expression combines a reactive call with `:=`. Move the assignment to a separate statement and use the resulting variable here. |
| Comprehension or generator expression | This expression combines a reactive call with a comprehension or generator expression. Separate the two. If each item needs its own reactive call, use a keyed `for` loop. |

## 7. Assigning the result of a reactive call · `PYR-E-PHASEC-SLOT-EXPR-TARGET`

**Current** — `PyRolyze does not support this assignment target for a slot-bearing expression; assign to a name or a tuple of names`

**Suggested** — Assign the result of this reactive call to a local variable
or unpack it into local variables, as in `count, set_count = use_state(0)`.

## 8. Incorrect native call · `PYR-E-PHASE7-CALL-NATIVE`

**Current** — `call_native(...) lowering requires call_native(factory)(...) shape`

**Suggested** — Pass the widget factory to `call_native`, then call the result
with the widget arguments. For example, write
`call_native(UIElement)(kind="label", props={"text": "Hello"})`.
