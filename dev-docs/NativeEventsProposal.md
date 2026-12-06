# PyRolyze events: a proposal

**Status** · Draft for discussion. Written from building `gyldan-admin` on
`pyrolyze 0.1.0rc3` and `pyrolyze-qt6 0.1.0rc1`, and from reading the installed
packages. Nothing here is implemented.

**Correction** · This was written from the rc1 wheel. The current source
(`pyrolyze 0.1.0rc4`, `pyrolyze-qt6 0.1.0rc3`) already has 114 hand-written Qt
events, suppresses events from the engine's own writes, and posts off-thread
store notifications through the flush poster. The
[implementation plan](NativeEventsImplementationPlan.md) states
what remains and supersedes the "Order of work" section below.

## The problem

`pyrolyze-qt6` rc1 exposes four events: `on_clicked` (QPushButton),
`on_triggered` (QAction), `on_currentTextChanged` (QComboBox) and
`on_textChanged` (QLineEdit). Everything else an application needs falls back
to native Qt. In `gyldan-admin` that produced:

| Need | What the prototype does today |
| --- | --- |
| Row double-click in a table | `view.doubleClicked.connect(...)` in a native hook run after reconcile |
| Enter in the console input | `field.returnPressed.connect(...)` in a native hook |
| Tab changed, tab close | native `QTabWidget` signals in the shell |
| Drag a tab to another area | a `QTabBar` subclass overriding mouse press and move, plus drag and drop overrides |
| Finding the widget to wire | `root.findChild(QTableView, "rows-table")` by object name |

## What already exists

The event machinery is already general. Only the list of events is short.

- `UiEventSpec(name, signal_name, payload_policy)` in
  `pyrolyze/backends/model.py` describes an event as a named signal.
- `EventPayloadPolicy` already has `NONE`, `FIRST_ARG`, `SECOND_ARG` and
  `ALL_ARGS`.
- `MountableEngine._event_dispatcher` looks the handler up at call time, so a
  new lambda on each render does not reconnect anything.
- The Qt engine's `_connect_event_signal` is `getattr(widget,
  signal_name).connect(callback)`. It works for any signal.
- The four events come from hand-written `UiEventLearning` entries in
  `pyrolyze_qt6/learnings.py`. The generator copies them into each widget spec.

So the first step needs no new runtime concept. It needs the generator to stop
depending on a hand-written list.

## Proposal: three layers

Each layer is useful without the next. Names tell the author which layer they
are using: Qt's own camelCase for toolkit signals, snake_case for portable
events.

### Layer 1 · Every toolkit signal, generated

The Qt generator reads each class's signals from its meta-object
(`QMetaObject.method(i)` with `methodType() == Signal`) and emits one event per
signal. `QTableView` reports `pressed`, `clicked`, `doubleClicked`, `activated`
and `entered`; `QLineEdit` reports `textEdited`, `returnPressed` and
`editingFinished`; `QTabBar` reports `currentChanged`, `tabCloseRequested` and
`tabMoved`.

```python
Qt.CQTableView(objectName="rows-table", on_doubleClicked=open_inspector)   # (QModelIndex)
Qt.CQLineEdit(on_returnPressed=submit, on_textEdited=set_draft)            # (), (str)
```

Rules for the generator:

- **Name.** `on_<signalName>`, unchanged from Qt. This matches the four that
  exist.
- **Payload.** `NONE` for a signal with no arguments, `ALL_ARGS` otherwise. The
  generated signature is typed from the signal:
  `on_doubleClicked: PyrolyzeHandler[[QModelIndex], None]`.
- **Overloads.** Where a signal has overloads, generate the one with the most
  arguments. A learning can override the choice.
- **Exclusions.** Skip `destroyed` and `objectNameChanged` by default. A
  learning can exclude more or rename one.
- **Learnings stay.** They become overrides (rename, payload policy, exclude)
  and stop being the source of the list.

Three runtime changes make this safe at scale:

- **Connect lazily.** `_apply_mount_events` connects every event in the spec at
  mount. With a dozen signals per widget that is wasted work. Connect a signal
  the first time its prop is a callable.
- **Do not report the reconciler's own writes.** When the engine sets `text`,
  `textChanged` fires and the handler sees a change the user did not make.
  Suppress dispatch while the engine applies props to that widget, with a
  per-widget flag checked in the dispatcher. Qt's `QSignalBlocker` is the blunt
  alternative, but it also silences signals other Qt objects rely on.
- **Reassert controlled props after a handler.** A checkable button whose
  `checked` prop does not change keeps the state the click gave it. After
  dispatching an event, mark that widget's controlled props for re-apply.

Signals on owned objects are the remaining gap: a view's selection model, a
scroll bar, a text document. Give `UiEventSpec` an optional `source_path`, a
chain of accessor names the engine walks before connecting:

```python
UiEventSpec(name="on_currentRowChanged", signal_name="currentRowChanged", source_path=("selectionModel",))
```

These are learnings, added per case. They cannot be discovered.

### Layer 2 · Portable events in the PyRolyze core

A small vocabulary that means the same thing in every backend. Components that
use only these run unchanged on Qt, tkinter and DearPyGui.

| Prop | Payload | Qt mapping |
| --- | --- | --- |
| `on_press` | none | `clicked` |
| `on_change` | new value | the widget's value signal (`textEdited`, `toggled`, `valueChanged`, …) |
| `on_submit` | none | `returnPressed`, `activated` |
| `on_activate` | item key or index | `doubleClicked`, `activated` |
| `on_focus`, `on_blur` | none | `FocusIn`, `FocusOut` |
| `on_key_down`, `on_key_up` | `KeyEvent` | `KeyPress`, `KeyRelease` |
| `on_pointer_down`, `_move`, `_up`, `_enter`, `_leave` | `PointerEvent` | mouse events |
| `on_wheel` | `WheelEvent` | `Wheel` |
| `on_context_menu` | `PointerEvent` | `customContextMenuRequested` |

The payloads are frozen dataclasses defined in the core, with no toolkit types:

```python
@dataclass(frozen=True, slots=True)
class PointerEvent:
    x: float; y: float                 # widget coordinates
    global_x: float; global_y: float
    button: str                        # "left" | "middle" | "right" | ""
    buttons: frozenset[str]
    modifiers: frozenset[str]          # "shift" | "ctrl" | "alt" | "meta"
```

A handler returns `True` to consume the event. Anything else lets the toolkit
continue, so adding a handler never removes default behaviour by accident.

In the core, `UiEventSpec` gains a `kind`: `signal` (layer 1), `value`,
`pointer`, `key`, `focus`. The backend decides how to deliver each kind. For
Qt, signal-backed kinds connect as in layer 1. Pointer, key and focus kinds use
**one shared event filter** owned by the engine, installed on a widget the
first time it has such a handler and removed when the last one goes. The filter
translates the `QEvent` to the dataclass and calls the dispatcher. This is the
"generic signal handling" on the Qt side: the adapter owns the mapping, and a
widget subclass is never needed to see a mouse event.

Drag and drop is the same idea with a payload:

```python
Qt.CQLabel(text, on_drag_start=lambda: DragPayload("tab", tab_id))
with Area(on_drop=lambda drop: move_tab(drop.payload.value, role, drop.position)):
    ...
```

`on_drag_start` returns a `DragPayload(kind, value)` or `None`. The backend
starts the toolkit drag after its own drag threshold. `accepts_drop=("tab",)`
declares which kinds a target takes, and `on_drag_enter`, `on_drag_leave` and
`on_drop` report the rest. In Qt this is `QDrag` with a private MIME type,
`setAcceptDrops` and the same event filter. This would replace the two classes
`gyldan-admin` added for tab dragging.

### Layer 3 · Toolkit-specific escape hatches

PyRolyze should not try to model everything. Two props keep the rest
reachable without leaving the component:

- **`on_native`.** A mapping from a toolkit event type to a handler that
  receives the toolkit's own event object. Qt only, delivered by the same
  event filter:

  ```python
  Qt.CQWidget(on_native={QEvent.Type.Resize: on_resize})
  ```

- **`on_mount` and `on_unmount`.** Called with the native widget after it is
  created and before it is destroyed. This is the supported way to attach an
  item model, an input validator or anything else that is not a prop:

  ```python
  Qt.CQTableView(on_mount=attach_rows_model, on_unmount=release_rows_model)
  ```

  It replaces `findChild` by object name and the "run after every reconcile,
  guard with a property" pattern in `gyldan-admin`.

## Threading belongs to the backend

Not an event feature, but the same adapter boundary. A change delivered off the
UI thread can stall the scheduler, so `gyldan-admin` re-posts every grip
notification through a wrapper. The core should define a two-method dispatcher
the backend implements:

```python
class UiDispatcher(Protocol):
    def on_ui_thread(self) -> bool: ...
    def post(self, callback: Callable[[], None]) -> None: ...
```

The scheduler routes every external-store notification through it. The Qt
backend implements `post` with a queued signal on an object living on the
application thread. Applications then need no wrapper.

## What `gyldan-admin` would become

| Today (native) | With the proposal |
| --- | --- |
| `view.doubleClicked.connect(inspect)` | `on_doubleClicked=inspect` (layer 1) or `on_activate` (layer 2) |
| `field.returnPressed.connect(submit)` | `on_returnPressed=submit` or `on_submit` |
| `findChild` plus a `rowsBound` guard | `on_mount=attach_rows_model` |
| `_AreaBar` and `_Area` subclasses | `on_drag_start` and `on_drop` |
| `UiCtx` re-posting wrapper | removed |

The item model itself stays native. A table of thousands of rows should not be
declared as widgets, and a model is data, not an event.

## Order of work

1. **Layer 1.** Generator change, lazy connect, suppression of the engine's own
   writes. Small, and it removes most of the native wiring by itself.
2. **`on_mount` and `on_unmount`.** Small. Removes the lookup-by-name pattern.
3. **UI dispatcher in the Qt backend.**
4. **Layer 2 signal-backed events** (`on_press`, `on_change`, `on_submit`,
   `on_activate`), then pointer, key and focus through the event filter.
5. **Drag and drop**, then `on_native`.

## Open questions

- Does the generator run against live PySide6 classes, where the meta-object is
  available, or against stubs? Signal discovery needs the former.
- Should a layer 2 `on_change` on a text field mean "the user edited it"
  (`textEdited`) in every backend? The proposal assumes yes, and leaves
  `on_textChanged` for callers who want programmatic changes too.
- Which widgets get which layer 2 events? A per-widget table in learnings is
  the obvious place, but it is the same hand-maintenance layer 1 removes.
- Containers that cannot hold declared children (splitters, tab widgets, docks)
  are a separate gap. Tab and splitter signals from layer 1 are of little use
  until those containers can be declared.
