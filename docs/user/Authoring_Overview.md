# Authoring Overview

PyRolyze source starts with two opt-ins:

1. module opt-in with `#@pyrolyze` on line 1 or 2, or on line 3 after a shebang
   and a coding line (golden fixtures under `tests/data/gold_src/` also carry
   the legacy first-line tag `#@pyrolyte`; see
   [../contributor/Testing_And_Goldens.md](../contributor/Testing_And_Goldens.md))
2. component opt-in with `@pyrolyze`

Typical author flow:

1. write declarative component functions
2. use `@pyrolyze_slotted` for value helpers that should rerun only when their inputs change
3. read application state from GRIP with `use_grip(...)`, and keep small
   view-only details in hooks such as `use_state(...)` (see
   [State_With_Grip.md](State_With_Grip.md))
4. emit UI through component calls, containers, generated UI libraries, or `call_native(...)`
5. use `mount(...)` when a backend requires an explicit attachment site

Minimal shape:

```python
#@pyrolyze
from pyrolyze.api import UIElement, call_native, pyrolyze


@pyrolyze
def label(text: str) -> None:
    call_native(UIElement)(kind="badge", props={"text": text, "visible": True})
```

The main rule is that source stays declarative, while the compiler lowers it to
explicit runtime operations.

## Loading compiled modules

The compiler rewrites a marked module while it is imported. `import pyrolyze`
installs the import hook, so import `pyrolyze` (or any `pyrolyze.*` module)
before importing your components; under pytest the `pyrolyze` plugin installs
it. To have every interpreter in an environment load the hook, run
`pyrolyze-import-hook-pth install` once.

Calling an `@pyrolyze` function whose module was not compiled raises
`pyrolyze.api.PyrolyzeNotCompiledError`. Its message names the cause:

- the module lacks the `#@pyrolyze` marker;
- the component is defined in the script run as `__main__`, which is never
  transformed (move it into a module and import that);
- the module was imported before the import hook was installed.

A compile error is a `PyRolyzeCompileError` reported as `path:line: CODE: message`
(for example `demo.py:6: PYR-E-MISSING-KEY: Mutable loop must use keyed(items, key=...)`).

## Running in Direct Mode

The same compiled source runs in either of PyRolyze's two runtimes.
Transactional Mode is the default. Set `PYROLYZE_RUNTIME_MODE=direct`, or call
`pyrolyze.configure_runtime(pyrolyze.DirectRuntimeMode())` before the first
`mount_root`, to use the faster Direct Mode. See
[Runtime_Modes.md](Runtime_Modes.md) for how an app sets its default.

Read next:

- [Decorators_And_Annotations.md](Decorators_And_Annotations.md)
- [Components_Containers_And_Function_Semantics.md](Components_Containers_And_Function_Semantics.md)
- [Mount_And_Mount_Points.md](Mount_And_Mount_Points.md)
