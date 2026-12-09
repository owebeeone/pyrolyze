# How PyRolyze compares

If you have used React, Jetpack Compose, SwiftUI, Svelte, SolidJS, Vue or
Edifice, you already know most of what PyRolyze does. This page maps what you
know onto PyRolyze, so you can tell which habits carry over and which do not.

It builds on [How PyRolyze works](how-it-works.md); read that first if you
have not. This page stays at the level an application developer needs. The
full comparison, written for maintainers, is in
[Reactive UI models](../../dev-docs/ReactiveUiModels.md).

## The two questions

Every reactive UI framework has to answer two questions each time your data
changes:

1. **Identity.** The UI is being described again. Which earlier state (a
   counter, a half-typed entry, a widget) belongs to which piece of it?
2. **Updates.** Something changed. Which parts of the UI have to be worked
   out again, and which can be left alone?

```mermaid
flowchart LR
    change["A value changes<br/>(a grip is set)"] --> q2["Updates:<br/>what has to run again?"]
    q2 --> q1["Identity:<br/>which old state and widgets<br/>belong to each part?"]
    q1 --> screen["Widgets on screen<br/>are patched"]
```

Frameworks differ mainly in *when* they answer: at run time, by comparing the
old and new UI, or ahead of time, in a compiler. PyRolyze does part of the
work ahead of time: it compiles each `#@pyrolyze` module when it is imported.

## Identity: which state belongs where

| Model | How a piece of UI is recognised | Weak spot | Examples |
| --- | --- | --- | --- |
| Position among siblings | Its type and its index among its siblings. Hooks are matched by the order they are called in. | Inserting or moving children shifts state onto the wrong child unless you add keys. A hook inside an `if` breaks the call order. | React, Flutter, Edifice |
| **Position in the source** | **The place in your source code where it is written, plus a key inside loops.** | **Loops still need keys when items can move.** | **Jetpack Compose, SwiftUI, PyRolyze** |
| Created once | Components run once. Only conditionals and lists need matching, and lists are matched by key, by item, or by index. | A list without keys shifts row state when items are inserted or reordered. | SolidJS, Svelte, Vue |

PyRolyze recognises each hook, child component and widget by **where it is
written in your source**, not by the order things happened to run in. In
practice:

- **A call inside an `if` is fine.** A widget, child component or hook in
  the branch has its own place, so it never takes a neighbour's widgets or
  state. While the branch is not taken, its widgets are thrown away and made
  again the next time the branch runs. Keep your state in GRIP and it is not
  affected. (If you do use the `use_state` hook, which we don't recommend, its
  value inside the `if` is thrown away too and starts again from its initial
  value.)
- **Loops are matched by key.** Every `for` in a component must use
  `keyed(items, key=...)`; a loop without it is rejected when the module is
  imported, with `PYR-E-MISSING-KEY`. When the list is reordered, each row
  keeps its own widgets, because they follow the key.
- **That includes loops that only compute a value.** `total = 0` followed by
  `for x in items: total += x` in a component body is rejected too. Use
  `sum(items)` or a comprehension, or move the loop into an ordinary helper
  function and call that.

## Updates: what runs again

| Model | How changes are found | Examples |
| --- | --- | --- |
| Re-run and compare | Run the component again, build a new tree, compare it with the old one, apply the differences. | React, Flutter, Edifice |
| Re-run what was read | Track which state each part read, and run only those parts again. | Jetpack Compose, SwiftUI (with Observation), Vue |
| Compiled dirty flags | The compiler marks what each part of the output depends on. The component function never runs again. | Svelte 3 and 4 |
| **Re-run, skip clean parts** | **Run the component again, but skip every part whose inputs have not changed.** | **PyRolyze** |
| Signals | Each value is a signal. A change re-runs only the code that read it. The component function never runs again. | SolidJS, Svelte 5 |

Here is what PyRolyze does when a value changes:

- **Only components that read the value run again.** Change a grip, and only
  the components that call `use_grip` on it run. Their parent does not.
- **Inside a component that runs, unchanged parts are skipped.** The compiler
  splits each component into **slots**: one for each call to a child
  component, each `with` block, and each keyed loop body. It also records
  which names each slot depends on. A slot whose inputs have not changed is
  not run again, so a child component that gets the same arguments as last
  time is skipped.
- **Plain Python statements run again.** Assignments, `if` tests and calls to
  ordinary helper functions in the component body run every time the
  component runs.
- **Widgets are kept.** A label whose text changed is the same `QLabel` with
  new text. Widgets are created or destroyed only when an `if` branch
  switches or a keyed item comes or goes.

### See it for yourself

This app prints a line each time a component body runs. Save it as
`who_runs.py` and run `python -m who_runs`:

```python
#@pyrolyze
from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

COUNT: Grip[int] = define_grip("WhoRuns.Count", 0)
DARK: Grip[bool] = define_grip("WhoRuns.Dark", False)


class CounterModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.count_tap = create_atom_value_tap(COUNT, initial=0)
        self.dark_tap = create_atom_value_tap(DARK, initial=False)
        self.grok.main_home_context.register_tap(self.count_tap)
        self.grok.main_home_context.register_tap(self.dark_tap)

    def increment(self) -> None:
        self.count_tap.update(lambda n: n + 1)

    def set_dark(self, dark: bool) -> None:
        self.dark_tap.set(dark)

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def count_label() -> None:
    print("count_label runs")
    count = use_grip(COUNT)
    Qt.CQLabel(f"Count: {count}")


@pyrolyze
def toolbar(on_add) -> None:
    print("toolbar runs")
    Qt.CQPushButton("+1", on_clicked=on_add)


@pyrolyze
def panel(model: CounterModel) -> None:
    print("panel runs")
    dark = use_grip(DARK)
    count_label()
    toolbar(lambda: model.increment())
    Qt.CQCheckBox("Dark", checked=dark, on_toggled=model.set_dark)


@pyrolyze
def app(model: CounterModel) -> None:
    with Qt.CQMainWindow(windowTitle="Who runs?", minimumWidth=260):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                panel(model)


def main() -> int:
    model = CounterModel()
    root = mount_root(
        app,
        model,
        configure_store=lambda store: install_grip_session(store, model.grok),
    )
    try:
        return root.host.exec()
    finally:
        root.close()
        model.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

What you see in the terminal:

| You do | Lines printed | Why |
| --- | --- | --- |
| Start the app | `panel runs`, `count_label runs`, `toolbar runs` | Everything runs once to build the window. |
| Click **+1** | `count_label runs` | Only `count_label` reads `COUNT`. `panel` and `toolbar` do not run. |
| Tick **Dark** | `panel runs` | `panel` reads `DARK`, so it runs. `count_label` and `toolbar` are skipped. |

Look at the last row. `panel` builds a brand-new `lambda` each time it runs,
yet `toolbar` is skipped: a new lambda does not count as a changed input by
itself. In React you would reach for `useCallback` and
`memo` to get this; in PyRolyze you do not need to.

Notice too that no component holds state. In React, `dark` would be a
`useState` in `panel`. Here it is a grip with a tap in the model, like
`COUNT`. Any other component could read or change it, and a test could set it
directly. We recommend this for all state: see
[Why we recommend GRIP for all state](../guide/state.md#why-we-recommend-grip-for-all-state).

## From React hooks to GRIP

If you come from React, these are the habits to change:

| In React you use | In PyRolyze we recommend | Instead of |
| --- | --- | --- |
| `useState` | A grip and an atom tap; read it with `use_grip`, change it from an event handler or model method | `use_state` (not recommended) |
| `useMemo` for a derived value | A function tap | computing it in the component body |
| `useEffect` to fetch data | An async tap (`create_async_tap`) | `use_effect` (not recommended) |
| `useEffect` with cleanup for a subscription or timer | A stream tap (`create_async_stream_multi_tap`); cleanup goes in the `finally:` of the async generator you give it | `use_effect` (not recommended) |
| Context and providers for mock data | Register a mock tap instead of the real one | changing the view code |

`use_state`, `use_effect`, `use_mount` and `use_unmount` are still part of
the API, but we don't recommend them. Each one ties state or side effects to one
component's place in the tree. [Instead of `use_state` and `use_effect`](../guide/state.md#instead-of-use_state-and-use_effect)
shows the GRIP version of each common case.

## The closest relative: Jetpack Compose

If you know one framework on this list, Compose is the best guide to
PyRolyze.

- **Identity comes from the source.** Like Compose's positional memoization
  and SwiftUI's structural identity, PyRolyze knows where each call is
  written. That is why a call may sit inside an `if` block, and why only loops
  need keys.
- **Components run again, but clean parts are skipped.** Compose re-runs the
  scopes that read changed state and skips calls whose parameters are
  unchanged. PyRolyze does the same, one slot at a time. Unlike Svelte and
  SolidJS, your component function really does run again, so plain Python in
  it stays simple: no special reactive syntax.
- **Native widgets, not a DOM.** There is no browser page underneath.
  PyRolyze updates real Qt or Tk widgets in place.

**Edifice** also drives Qt from Python, but it follows React: children are
matched by position among siblings (or by key), hooks by call order, and a
state change re-runs the component and compares old and new props.

## Two runtime modes, one model

PyRolyze has two runtimes, described in [Runtime modes](../user/Runtime_Modes.md).
Both recognise state the same way, and the example above prints the same
lines in either. The modes
differ in how changes reach the native widgets, and so in what an effect sees.
In Transactional Mode, all the changes from one update are collected first
and then applied to the widgets together; this is called a **transaction**.

| | Transactional Mode (default) | Direct Mode |
| --- | --- | --- |
| How widgets change | All changes from the update are collected, then applied to the widgets together. | Widgets are patched as each component renders. |
| A `use_effect` (not recommended) on an update sees | the widgets as they were **before** this update | the widgets **after** this update |

## What this means for you

- **Keep all state in GRIP.** Don't use `use_state` or `use_effect`. Put
  values, derived values, loading, subscriptions and timers in taps; your
  components only read grips and call tap setters or model methods. Then any
  view can use any state, and you can swap in mock data without touching the
  view (see
  [Why we recommend GRIP for all state](../guide/state.md#why-we-recommend-grip-for-all-state)).
- **Always key your loops, with a stable id.** `keyed(tasks, key=lambda t: t.id)`
  keeps each row's widgets attached to the right item when the list is
  sorted, filtered or reordered. Keys must be unique within a loop.
- **`if` blocks are allowed anywhere.** Unlike React, a call inside an `if`
  does not disturb the calls around it. Its widgets are made again when the
  branch is not taken and then comes back; state in GRIP is not affected.
- **Pass lambdas freely.** A new lambda does not by itself make a child
  component run again. There is no `useCallback` to remember.
- **Keep the component body cheap.** Assignments and plain helper calls run
  every time the component runs. Put slow work in your model or a GRIP
  [function tap](../guide/state.md#derived-values), or mark a pure helper
  `@pyrolyze_slotted` (`from pyrolyze.api import pyrolyze_slotted`; see
  [Helper functions](../guide/components.md#helper-functions)) so it is called
  again only when its arguments change. Never change state from the body.
- **Read state where it is shown.** Because only components that read a grip
  run again, reading a grip in a small child component instead of the whole
  page keeps updates small.
- **Side effects belong in taps, not in components.** Put loading in an async
  tap, and subscriptions and timers in a stream tap. A stream tap starts when
  a component first reads its grips and stops after the last reader goes
  away, so you don't need `use_effect` to set up or clean up.
- **Updates are batched.** Several changes made in one event handler cause one
  re-run, on the next turn of the event loop, not one per change. Tests should
  wait for the new text rather than check straight away (see
  [Testing your UI](../guide/testing.md)).

## Summary

| Framework | Identity | Updates | How the screen changes |
| --- | --- | --- | --- |
| React, Edifice | Position among siblings, optional keys | Re-run and compare | Apply changes after render |
| Flutter | Type and position, optional keys | Rebuild and compare | Apply changes after build |
| Jetpack Compose | Source position, `key()` in loops | Re-run scopes that read changed state | Apply changes after recomposition |
| SwiftUI | Source structure, explicit IDs in `ForEach` | Re-evaluate bodies whose dependencies changed | Framework-managed |
| Svelte 3 and 4 | Component setup runs once; `{#each}` by key or by index | Compiled dirty flags | Direct DOM updates |
| SolidJS, Svelte 5 | Run once; lists by key, item, or index | Signals | Direct DOM updates |
| Vue | `setup()` runs once, template nodes by sibling position, optional keys | Re-run components that read changed state, with compiler-hinted tree comparison | DOM patched during the flush |
| **PyRolyze Transactional** | **Source position, `keyed(...)`** | **Re-run the component; skip clean slots** | **Changes collected, then applied to native widgets together** |
| **PyRolyze Direct** | **Source position, `keyed(...)`** | **Re-run the component; skip clean slots** | **Native widgets patched directly** |

For the detailed version, including how each framework schedules its work and
handles failures, read
[Reactive UI models](../../dev-docs/ReactiveUiModels.md).

**Next:** [Runtime modes](../user/Runtime_Modes.md)
