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

Generated backend libraries (`pyrolyze_qt6`, `pyrolyze_tk`,
`pyrolyze_dearpygui`) define their own kinds, one per generated component, and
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
