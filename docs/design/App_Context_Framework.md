# App Context Framework

## Purpose

Explain app-scoped values and generation tracking.

## Current implementation

The app-context framework lives in `src/pyrolyze/runtime/app_context.py`.

It provides:

- `AppContextKey[T]`
  - identity-based key
  - `factory`
  - optional `close`
- `AppContextStore`
  - lazy initialization through each key's `factory`
  - `provide(key, value)` to supply a key's value instead of calling its factory
    (raises if the key already has a value or the store is closed)
  - `close_all()` closes values in reverse creation order; every closer runs
    even if an earlier one raises, and the errors are raised afterwards (one
    exception, or an `ExceptionGroup`)
- `GenerationTracker`
  - begin/commit/rollback generation ids

`RenderContext` owns one shared app-context store per scheduler root. Runtime
contexts and plain-call runtime contexts can read from that store through:

- `get_app_context(...)`
- `has_app_context(...)`
- `current_generation_id()`

This keeps generation tracking optional and app-scoped rather than making it a
hardwired global requirement. Pass a store as
`RenderContext(app_context_store=...)`; `RenderContext.close_app_contexts()`
closes it.

Authored code reads keys with `use_app_context(key)` (an `ExternalStoreRef`)
and overrides them for a lexical subtree with
`with app_context_override[KEY_A, KEY_B](value_a, value_b):`. Overrides nest;
a read resolves against the nearest enclosing override for that key.

## Code map

- app-context definitions
  - `src/pyrolyze/runtime/app_context.py`
- runtime integration
  - `src/pyrolyze/runtime/context.py`

## Primary tests

- `tests/test_app_context_framework.py`
- `tests/test_visitor_context_graph.py`
- `tests/test_visitor_context_graph_integrated.py`

## Known limitations

- app-context close semantics are simple and root-scoped

## Future proposals

- broader library-facing helpers around app-scoped values
