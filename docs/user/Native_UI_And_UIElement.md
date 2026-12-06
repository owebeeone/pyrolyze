# Native UI And UIElement

PyRolyze lets authored code emit native-style UI nodes through `call_native(...)`
and `UIElement`.

For generated native backend libraries, explicit attachment-site selection uses
`mount(...)` and backend-provided `mounts.*` selectors. See
[Mount_And_Mount_Points.md](Mount_And_Mount_Points.md).

## `UIElement`

`UIElement` is the current source-level UI node container:

```python
UIElement(kind: str, props: dict[str, Any], children: tuple[UIElement, ...] = ())
```

## `call_native(...)`

Use it inside `@pyrolyze` bodies:

```python
call_native(UIElement)(kind="badge", props={"text": text, "visible": True})
```

Current runtime contract:

- return `UIElement` to emit one node
- return `None` to emit nothing
- anything else is an error

## Kinds

The generated Qt and Tkinter libraries (`pyrolyze_qt6`, `pyrolyze_tk`)
define their own kinds, one per generated component, and
reconcile them with the shared mountable engine.

The semantic v1 reconciler (`src/pyrolyze/runtime/mount_reconciler.py`) knows
this frozen set of normalized kinds:

- `section`
- `row`
- `badge`
- `button`
- `text_field`
- `toggle`
- `select_field`

Custom kinds require reconciler and backend work. See
[Building_A_UI_Library.md](Building_A_UI_Library.md).

## Native widget lifecycle callbacks

Pass `on_mount` or `on_unmount` to a generated widget when you need its
native toolkit object. For example, in a Qt component:

```python
Qt.CQLineEdit(text="Edit me", on_mount=lambda widget: widget.selectAll())
```

- `on_mount(widget)` runs after the engine sets up the widget, connects its
  events and mounts its declared children. A later update can replace the
  callback without running it again for the same widget.
- `on_unmount(widget)` runs before disposal, while the toolkit object still
  exists. The engine calls the parent's handler before the children's handlers.
- A replacement unmounts the old widget before mounting the new one.
  Callback errors are reported after the engine completes the tree change.

Use [component hooks](Hooks_And_State.md) for component-owned resources such
as subscriptions.
