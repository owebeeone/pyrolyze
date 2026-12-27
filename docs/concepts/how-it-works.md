# How PyRolyze works

You can build apps without reading this page. Read it when you want to know
why a widget kept its state, why a component ran again, or how to keep a
large screen fast. It explains the reactive model in the order things
happen: when your module is imported, when the window first appears, and
every time your data changes.

## The short version

- You write ordinary Python functions that describe the screen.
- When the module is imported, PyRolyze compiles those functions. Every call
  in a component gets a fixed identity: its place in your source code.
- When data changes, PyRolyze runs the components that read it again. Inside
  them, it skips every part whose inputs did not change.
- The real Qt or Tk widgets are kept and updated in place. New widgets are
  normally made only when an `if` branch switches or a list item comes or
  goes. A few props that Qt can only set when a widget is created (for
  example a combo box's `items`) also replace the widget when they change.

## From your code to real widgets

```mermaid
flowchart LR
    src["Your module<br/>#@pyrolyze at the top"] --> imp["python -m app<br/>imports it"]
    imp --> compile["PyRolyze compiles it<br/>each call site gets an identity<br/>each part records what it reads"]
    compile --> mount["mount_root(...)<br/>first render"]
    mount --> native["Real Qt or Tk widgets<br/>on screen"]
```

**Import.** The `#@pyrolyze` comment on line 1 or 2 tells PyRolyze to compile
the module when Python imports it. That is why you start apps with
`python -m app` and not `python app.py`
(see [Your first app](../getting-started/first-app.md)). The compiled result
is cached in `__pycache__` next to Python's own bytecode, so later imports
skip the work. Mistakes that the compiler can see, such as a `for` loop
without `keyed(...)`, are reported here, with the file and line, for example:

```text
nokey.py:7: PYR-E-MISSING-KEY: Mutable loop must use keyed(items, key=...)
```

**Identity.** While compiling, PyRolyze gives every widget call, child
component call, `with` block, loop and hook in a component a fixed identity
based on where it is in your source. It also records which names each of them
uses. You do not see any of this; your code reads the same as before.

**First render.** `mount_root(page, ...)` runs your top component once. Each
widget call creates a real `QLabel`, `QPushButton` or Tk widget, and PyRolyze
remembers each widget under the identity of the call that created it. Your
state is not stored here: it lives in grips.

**Every render after that** matches calls to what already exists by identity.
A label call finds the label that same call made last time, so PyRolyze
changes its text instead of making a new one.

## What happens when data changes

```mermaid
flowchart TD
    change["A grip changes<br/>(a click, a timer,<br/>a grip set by a worker thread)"] --> mark["The components that read it<br/>are marked to run"]
    mark --> sched["An update is scheduled<br/>on the UI thread"]
    sched --> run["Those components run again<br/>unchanged parts are skipped"]
    run --> apply["Native widgets are updated in place"]
    apply --> idle["Wait for the next change"]
    idle --> change
```

Step by step:

1. **Something changes.** A tap is `set` from an event handler, a function
   tap computes a new value, or a background load, stream or timer in a tap
   delivers a value. We recommend keeping **all** your state in GRIP taps, so
   this is the only kind of change your app needs (see
   [Why we recommend GRIP for all state](../guide/state.md#why-we-recommend-grip-for-all-state)).
2. **The readers are marked.** Every component that read that grip with
   `use_grip` is marked as needing to run.
3. **An update is scheduled.** Nothing redraws straight away. PyRolyze posts
   one update to the UI thread, even when a grip was set from a worker
   thread. Changes that arrive before that update runs are handled together,
   in one pass.
4. **The components run again.** Only marked components run, not the whole
   tree. A component that reads nothing that changed is not called. Inside a
   component that does run, the parts whose inputs did not change (call them
   **clean** parts) are skipped (more on this
   [below](#what-running-again-costs)).
5. **Widgets are updated.** Labels get new text, rows move, branches appear or
   disappear. Widgets that did not change are not touched.
6. **Effects run (only if you use `use_effect`).** If a component that ran uses `use_effect`, its effect
   functions (as their `deps=` allow) run on the UI thread. Exactly when,
   relative to step 5, depends on the
   [runtime mode](#two-ways-to-apply-changes). We don't recommend
   `use_effect`: put loading, subscriptions and timers in taps instead (see
   [Instead of `use_state` and `use_effect`](../guide/state.md#instead-of-use_state-and-use_effect)).

So if you change a grip, only the components that read it run again, and only
the labels that use it change.

You can set a grip from any thread, including a worker thread (see
[Runtime modes](../user/Runtime_Modes.md)). The `use_state` hook, which we
don't recommend, is different: call its setter only from the UI thread.

A value computed by a function tap arrives a moment after its inputs change,
so it can cause a second, small update right after the first. Don't rely on
the derived value appearing in the same pass.

### See it for yourself

This program prints a line every time a component body runs. `page` reads two
grips and passes one to each child. Save it as `what_reruns.py` and run
`python -m what_reruns`:

```python
#@pyrolyze
import time

from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

NAME: Grip[str] = define_grip("Demo.Name", "")
COUNT: Grip[int] = define_grip("Demo.Count", 0)


def note(what: str) -> str:
    print("  ran:", what)
    return what


@pyrolyze
def name_label(name: str) -> None:
    _ = note("name_label")
    Qt.CQLabel(f"Hello, {name}")


@pyrolyze
def count_label(count: int, on_reset) -> None:
    _ = note("count_label")
    Qt.CQLabel(f"Count: {count}")


@pyrolyze
def page() -> None:
    name = use_grip(NAME)
    count = use_grip(COUNT)
    _ = note("page")
    with Qt.CQWidget():
        with Qt.CQVBoxLayout():
            name_label(name)
            count_label(count, lambda: print("reset"))  # a new lambda on every run


def settle(app) -> None:
    """Give Qt and GRIP a moment to deliver pending updates."""
    deadline = time.monotonic() + 0.3
    while time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)


def main() -> None:
    grok = Grok(GRIP_DEFAULT_REGISTRY)
    name_tap = create_atom_value_tap(NAME, initial="Ada")
    count_tap = create_atom_value_tap(COUNT, initial=0)
    grok.main_home_context.register_tap(name_tap)
    grok.main_home_context.register_tap(count_tap)
    print("first render:")
    root = mount_root(page, configure_store=lambda store: install_grip_session(store, grok))
    try:
        print("COUNT changes:")
        count_tap.set(1)
        settle(root.host.app)
        print("NAME changes:")
        name_tap.set("Grace")
        settle(root.host.app)
    finally:
        root.close()
        grok.close()


if __name__ == "__main__":
    main()
```

It prints:

```text
first render:
  ran: page
  ran: name_label
  ran: count_label
COUNT changes:
  ran: page
  ran: count_label
NAME changes:
  ran: page
  ran: name_label
```

What this shows:

- `page` runs on every change, because it reads both grips.
- When `COUNT` changes, `name_label` is skipped: its argument `name` did not
  change.
- When `NAME` changes, `count_label` is skipped, even though `page` passes it
  a brand-new `lambda` each time. More on that in the next section.
- If `count_label` read `COUNT` itself with `use_grip` instead of taking it
  as an argument, only `count_label` would run when `COUNT` changed; `page`
  would not run at all.

`settle` gives Qt a moment to deliver the update; the app's event loop does
this for you, and [Testing your UI](../guide/testing.md) has the same helper.

## Identity rules that matter in practice

Because identity comes from the place in the source, a few things behave
differently from what you may expect if you know other frameworks.

| You write | What happens |
| --- | --- |
| The same component called on two lines | Two separate instances, each with its own widgets. |
| A widget, component or hook inside an `if` | Safe. It never takes another call's widgets or state. Its widgets are made again each time the branch turns off and back on. |
| `for item in keyed(items, key=...)` | Each row's widgets belong to its key. Reorder the list and the existing widgets move with their rows. |
| A new `lambda` passed to a child on every run | Does not by itself make the child run again. |

### Keys follow the row

Inside a loop, the place in the source is the same for every row, so
PyRolyze needs one more piece of identity: the key. That is why every `for`
in a component must use `keyed(items, key=...)`. When the list is reordered,
PyRolyze matches old and new rows by key and moves the existing widgets. Use
a key that is stable and unique, such as a record id.

Inside a compiled keyed loop, a lambda captures the current references of
the loop variables it uses. For example, `on_change=lambda event: save(item, event)`
keeps that row's `item` even when invoked after rendering. This also works
for callbacks assigned to locals, nested loops and unpacked targets. Lambda
parameters and comprehension targets shadow loop names as usual. Other
closure variables keep Python's normal late binding. Capturing a reference
doesn't freeze a mutable object's contents.

### A branch that turns off loses its widgets, not your state

Everything inside an `if` has its own identity, so turning the branch on and
off never shifts widgets between calls. While the branch is off, its widgets
are destroyed; when it comes back, they are made again. Your state is not
affected, because it lives in grips, outside the component.

This program shows both rules. The click counts are kept in GRIP: one for
each row, and one for a button inside an `if`. Save it as `identity_demo.py`
and run `python -m identity_demo`:

```python
#@pyrolyze
import time

from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session, use_grip
from pyrolyze.api import keyed, pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root
from PySide6.QtWidgets import QLabel, QPushButton

ITEMS: Grip[tuple[str, ...]] = define_grip("Identity.Items", ())
CLICKS: Grip[dict] = define_grip("Identity.Clicks", {})
SHOW_EXTRA: Grip[bool] = define_grip("Identity.ShowExtra", True)
EXTRA: Grip[int] = define_grip("Identity.Extra", 0)


class Model:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.items_tap = create_atom_value_tap(ITEMS, initial=("milk", "eggs"))
        self.clicks_tap = create_atom_value_tap(CLICKS, initial={})
        self.show_tap = create_atom_value_tap(SHOW_EXTRA, initial=True)
        self.extra_tap = create_atom_value_tap(EXTRA, initial=0)
        for tap in (self.items_tap, self.clicks_tap, self.show_tap, self.extra_tap):
            self.grok.main_home_context.register_tap(tap)

    def click(self, item: str) -> None:
        self.clicks_tap.update(lambda c: {**c, item: c.get(item, 0) + 1})

    def click_extra(self) -> None:
        self.extra_tap.update(lambda n: n + 1)


@pyrolyze
def row(model: Model, item: str) -> None:
    clicks = use_grip(CLICKS)
    with Qt.CQWidget():
        with Qt.CQHBoxLayout():
            Qt.CQLabel(f"{item}: {clicks.get(item, 0)}", objectName=f"label:{item}")
            Qt.CQPushButton("+1", objectName=f"inc:{item}", on_clicked=lambda: model.click(item))


@pyrolyze
def page(model: Model) -> None:
    items = use_grip(ITEMS)
    show_extra = use_grip(SHOW_EXTRA)
    extra = use_grip(EXTRA)
    with Qt.CQWidget():
        with Qt.CQVBoxLayout():
            for item in keyed(items, key=lambda i: i):
                row(model, item)
            if show_extra:
                Qt.CQPushButton(  # a widget inside an if
                    f"extra: {extra}", objectName="extra", on_clicked=model.click_extra
                )


def settle(app) -> None:
    """Give Qt and GRIP a moment to deliver pending updates."""
    deadline = time.monotonic() + 0.3
    while time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)


def main() -> None:
    model = Model()
    root = mount_root(
        page, model, configure_store=lambda store: install_grip_session(store, model.grok)
    )
    app = root.host.app

    def find(kind, name):
        return root.widget.findChild(kind, name)

    def rows():
        layout = root.widget.layout()
        widgets = [layout.itemAt(i).widget() for i in range(layout.count())]
        return [w.findChild(QLabel).text() for w in widgets if w.findChild(QLabel)]

    def click(name, times=1):
        for _ in range(times):
            find(QPushButton, name).click()
        settle(app)

    try:
        click("inc:milk", times=2)
        milk_label = find(QLabel, "label:milk")
        print("before:", rows())
        model.items_tap.set(("eggs", "milk"))  # reorder the list
        settle(app)
        print("after: ", rows())
        print("same QLabel for milk:", find(QLabel, "label:milk") is milk_label)

        click("extra", times=2)
        extra_button = find(QPushButton, "extra")
        print(extra_button.text())
        model.show_tap.set(False)  # turn the branch off ...
        settle(app)
        model.show_tap.set(True)  # ... and on again
        settle(app)
        print(find(QPushButton, "extra").text())
        print("same QPushButton:", find(QPushButton, "extra") is extra_button)
    finally:
        root.close()
        model.grok.close()


if __name__ == "__main__":
    main()
```

It prints:

```text
before: ['milk: 2', 'eggs: 0']
after:  ['eggs: 0', 'milk: 2']
same QLabel for milk: True
extra: 2
extra: 2
same QPushButton: False
```

- The list is reversed, and "milk" still shows 2 clicks. It is the same
  `QLabel` object, moved to its new place.
- After the `if` turns off and on, the button is a new `QPushButton`, but it
  still shows 2, because the count is in a grip.

If you use the `use_state` hook (we don't recommend it), know that its value
belongs to the place where it is written. A `use_state` inside an `if` is
thrown away while the branch is off, and starts again from its initial value
when the branch comes back. In a grip, the value survives. This is one more
reason to [keep all state in GRIP](../guide/state.md#why-we-recommend-grip-for-all-state).

### New lambdas do not force a re-run

PyRolyze decides whether to run a child by looking at the values the call
uses, not at whether each argument is a new object. A `lambda` written inline
counts as unchanged when the names it uses are unchanged. In `what_reruns.py`,
`lambda: print("reset")` uses nothing, so `count_label` is skipped.

If a lambda uses a value that did change, such as
`lambda: print("hello", name)` after `name` changes, the child runs again and
receives the new lambda. Handlers never keep a stale value, and you do not
need `functools.partial` or a memo hook to avoid extra work.

## What "running again" costs

When a component runs again, PyRolyze calls your function again, but it does
not redo every line. Each widget call, child component call, `with` block and
keyed loop is a **slot**: a part PyRolyze can skip on its own.

| In a component body | When the component runs again |
| --- | --- |
| Assignments such as `x = ...`, including calls to plain helper functions | Always run |
| `if` and `elif` tests | Always run |
| Widget and child component calls (slots) | Skipped when the values they use are unchanged. Their arguments are not even evaluated. |
| `with` blocks (slots) | Skipped, with everything inside, when the values they use are unchanged |
| Keyed loops of widgets or components (slots) | Skipped when the items and the values the body uses are unchanged |
| `@pyrolyze_slotted` helpers | Called again only when their arguments change (write the call as its own assignment) |

What this means when you write components:

- **Keep the body cheap.** Assignments and `if` tests run on every update of
  the component, whatever changed. A slow helper called in an assignment runs
  every time too.
- **Put heavy work in GRIP.** A function tap computes a value only when its
  inputs change, not when a component that reads it runs again. Filtering,
  sorting and formatting a big list belong there; the component then reads
  the result with `use_grip`. See
  [Derived values](../guide/state.md#derived-values).
- **For small per-component calculations,** mark the helper
  `@pyrolyze_slotted` and call it as its own assignment
  (`short = initials(name)`), as shown in
  [Components](../guide/components.md#helper-functions).
- **Read state where it is used.** A component that reads a grip runs
  whenever that grip changes. Reading a fast-changing grip in a small child,
  instead of in a big parent, keeps each update small.
- **No side effects in the body.** It can run at any time. Change state in
  event handlers and model methods, and put loading, subscriptions and timers
  in taps.

## Two ways to apply changes

PyRolyze has two runtime modes. Everything above is the same in both: the same
compiled code, the same identities, the same skipping. They differ only in how
an update reaches the native widgets.

| | Transactional Mode (default) | Direct Mode |
| --- | --- | --- |
| How widgets change | The update is recorded first, then compared with the existing widgets and applied. This comparison is called **reconciling**. | Widgets are patched as each component runs. |
| When something goes wrong while widgets are being changed | The root is disabled and later updates fail. | The root is torn down and `mount_root` closes its host; create a new root. |
| When effects run | Before the widgets are updated. On an update, an effect still sees the previous widget values. | After all changed components have patched their widgets. An effect sees the updated widgets. |
| Speed | Fine for most apps | Much faster for large trees and frequent updates |
| Status | Stable | New and provisional: it may change in a later 0.1.x release |

In both modes, if a component raises while it runs, the screen keeps what it
showed before, the error is reported, and the component runs again on the next
change.

Transactional Mode is all or nothing: an update that fails part way is rolled
back, and the widgets (and any `use_state` values, if you use them) stay as
they were. Direct Mode is quicker because it skips that bookkeeping
and patches widgets as it goes.

Pick a mode once per process, before the first `mount_root`:

```bash
PYROLYZE_RUNTIME_MODE=direct python -m app
```

[Runtime modes](../user/Runtime_Modes.md) has the details, including how to
choose the mode in code and how to test in both.

## How this compares with other frameworks

If you have used another reactive UI framework, this may help you place
PyRolyze:

- **Like React**, a component is a function that runs again when the data it
  reads changes. Unlike React, we recommend you don't keep state in hooks
  (`use_state`, `use_effect`) at all: keep it in GRIP taps, which any
  component can read.
- **Like Jetpack Compose and SwiftUI**, identity comes from the place in the
  source, not from call order, which is why a call inside an `if` is safe.
  Loops still need keys.
- **Unlike SolidJS or Svelte 5**, components do run again; PyRolyze makes that
  cheap by skipping the clean parts instead of avoiding the re-run.
- **Unlike any of them**, Transactional Mode commits each update as a
  transaction that can be rolled back.

For a side-by-side comparison of identity and update models across these
frameworks, see the maintainer note
[Reactive UI models](../../dev-docs/ReactiveUiModels.md).

**Next:** [Runtime modes](../user/Runtime_Modes.md)
