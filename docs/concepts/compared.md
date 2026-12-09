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
    change["A value changes<br/>(a grip, use_state)"] --> q2["Updates:<br/>what has to run again?"]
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

- **A hook inside an `if` is fine.** It has its own place, so it never takes
  a neighbour's state. While the branch is not taken, its state is thrown
  away, and the next time the branch runs it starts again from its initial
  value. A hook written after the `if` keeps its value either way.
- **Loops are matched by key.** Every `for` in a component must use
  `keyed(items, key=...)`; a loop without it is rejected when the module is
  imported, with `PYR-E-MISSING-KEY`. When the list is reordered, each row
  keeps its own widgets and its own hook state, because they follow the key.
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
  time is skipped. One exception today: in Transactional Mode, a child of the
  top-level component (the one you pass to `mount_root`) that receives that
  component's arguments runs again whenever the top-level component runs.
  Direct Mode skips it.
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
from pyrolyze.api import pyrolyze, use_state
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

COUNT: Grip[int] = define_grip("WhoRuns.Count", 0)


class CounterModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.count_tap = create_atom_value_tap(COUNT, initial=0)
        self.grok.main_home_context.register_tap(self.count_tap)

    def increment(self) -> None:
        self.count_tap.update(lambda n: n + 1)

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
    dark, set_dark = use_state(False)
    count_label()
    toolbar(lambda: model.increment())
    Qt.CQCheckBox("Dark", checked=dark, on_toggled=set_dark)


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
| Tick **Dark** | `panel runs` | `panel` owns the `dark` state, so it runs. `count_label` and `toolbar` are skipped. |

Look at the last row. `panel` builds a brand-new `lambda` each time it runs,
yet `toolbar` is skipped: a new lambda does not count as a changed input by
itself. In React you would reach for `useCallback` and
`memo` to get this; in PyRolyze you do not need to. (The top-level exception
above is about arguments, not lambdas: it does not apply here, because
`toolbar` is a child of `panel`, not of `app`.)

## The closest relative: Jetpack Compose

If you know one framework on this list, Compose is the best guide to
PyRolyze.

- **Identity comes from the source.** Like Compose's positional memoization
  and SwiftUI's structural identity, PyRolyze knows where each call is
  written. That is why hooks may sit inside `if` blocks, and why only loops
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
lines in either. One difference in skipping is the top-level exception
described earlier: in Transactional Mode, children of the top-level component
that receive its arguments run again whenever it runs. Otherwise the modes
differ in how changes reach the native widgets, and so in what an effect sees.
In Transactional Mode, all the changes from one update are collected first
and then applied to the widgets together; this is called a **transaction**.

| | Transactional Mode (default) | Direct Mode |
| --- | --- | --- |
| How widgets change | All changes from the update are collected, then applied to the widgets together. | Widgets are patched as each component renders. |
| A `use_effect` on an update sees | the widgets as they were **before** this update | the widgets **after** this update |

## What this means for you

- **Always key your loops, with a stable id.** `keyed(tasks, key=lambda t: t.id)`
  keeps each row's widgets and hook state attached to the right item when the
  list is sorted, filtered or reordered. Keys must be unique within a loop.
- **Hooks in `if` blocks are allowed.** Unlike React, a hook inside an `if`
  does not disturb the hooks around it. Just remember that its state resets
  when the branch is not taken and then comes back. If the value must survive,
  keep it in GRIP, or in a hook outside the `if`.
- **Pass lambdas freely.** A new lambda does not by itself make a child
  component run again. There is no `useCallback` to remember. The one
  exception is the top-level case above, and it applies to any argument, not
  just lambdas.
- **Keep the component body cheap.** Assignments and plain helper calls run
  every time the component runs. Put slow work in your model or a GRIP
  [function tap](../guide/state.md#derived-values), or mark a pure helper
  `@pyrolyze_slotted` (`from pyrolyze.api import pyrolyze_slotted`; see
  [Helper functions](../guide/components.md#helper-functions)) so it is called
  again only when its arguments change. Never change state from the body.
- **Read state where it is shown.** Because only components that read a grip
  run again, reading a grip in a small child component instead of the whole
  page keeps updates small.
- **Effects run after the body, never during it.** If an effect needs the
  updated native widget, read it in Direct Mode, or read your state instead
  of the widget.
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
