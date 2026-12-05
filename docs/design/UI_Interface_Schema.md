# UI Interface Schema

## Purpose

Describe the runtime schema for `UiInterface` and `UiInterfaceEntry`, and make
clear which UI-interface families currently exist in the repository.


## Short answer

There is no shared "common" UI-interface class: the semantic v1 helpers
(`section`, `row`, `button`, ...) are plain functions in `pyrolyze.ui`.

Today there are four relevant UI-interface or backend-library families:

- `PySide6UiLibrary`
  - generated native PySide6 surface
  - shipped in the `pyrolyze-qt6` distribution as `pyrolyze_qt6.generated_library`
- `TkinterUiLibrary`
  - generated native tkinter surface
  - shipped in the `pyrolyze-tk` distribution as `pyrolyze_tk.generated_library`
- **DearPyGui**
  - checked-in generated mount/widget spec catalog in the `pyrolyze-dearpygui`
    distribution (`pyrolyze_dearpygui.generated_library`), plus author helpers in
    `pyrolyze_dearpygui.author_ui` (`DearPyGuiC` / `DearPyGuiUiLibrary` naming
    as in that module)
  - runtime adapter: `pyrolyze_dearpygui.legacy_host` (semantic v1 kinds
    such as `section` / `row`; the Qt and Tk packages no longer have one)
- `HydoUiLibrary`
  - testing-only fake toolkit surface
  - not currently shipped as a real backend package


## Code map

Schema types:

- [src/pyrolyze/backends/model.py](../../src/pyrolyze/backends/model.py)

Backend UI interfaces (each in its own distribution, not in core):

- `pyrolyze_qt6.generated_library` (`pyrolyze-qt6`)
- `pyrolyze_tk.generated_library` (`pyrolyze-tk`)
- `pyrolyze_dearpygui.generated_library` and `pyrolyze_dearpygui.author_ui`
  (`pyrolyze-dearpygui`)

Testing-only fake toolkit:

- [src/pyrolyze/testing/hydo.py](../../src/pyrolyze/testing/hydo.py)
- [pyrolyze_tools/generate_hydo_library.py](../../pyrolyze_tools/generate_hydo_library.py)
  (generates `HydoUiLibrary`; nothing generated is checked in)

Related generation docs:

- [docs/contributor/Backend_Generation_And_Learnings.md](../../docs/contributor/Backend_Generation_And_Learnings.md)


## Schema

The current runtime schema is defined in
[model.py](../../src/pyrolyze/backends/model.py):

```python
@dataclass(frozen=True, slots=True)
class UiInterfaceEntry:
    public_name: str
    kind: str


@dataclass(frozen=True, slots=True)
class UiInterface:
    name: str
    owner: type[Any] | None
    entries: frozendict[str, UiInterfaceEntry]

    def bind_owner(self, owner: type[Any]) -> UiInterface: ...
    def build_element(self, public_name: str, /, **props: Any) -> Any: ...
```

The intended meaning is:

- `UiInterface.name`
  - human-readable library/interface name
  - examples: `PySide6UiLibrary`, `TkinterUiLibrary`
- `UiInterface.owner`
  - the class that owns the interface
  - usually set by `@ui_interface`
- `UiInterface.entries`
  - public callable surface for that library
  - key is the authored/public name
  - value tells PyRolyze which `UIElement.kind` to emit

- `UiInterfaceEntry.public_name`
  - the public authored name
  - examples: `CQPushButton`, `CButton`
- `UiInterfaceEntry.kind`
  - the emitted/native kind string that downstream runtime and backend code
    resolve


## What `@ui_interface` does

The `@ui_interface` decorator binds a `UiInterface` manifest onto a class and
sets the interface owner.

The result is a class that provides:

- `UI_INTERFACE`
  - structured manifest for compiler/runtime use
- public component methods or functions
  - examples: `PySide6UiLibrary.CQPushButton`, `TkinterUiLibrary.CButton`

Those public callables are the authored entry points, while `UI_INTERFACE`
provides the explicit schema that tools and runtime code can inspect.


## Current interface families

### `PySide6UiLibrary`

Location:

- `pyrolyze_qt6.generated_library` in the `pyrolyze-qt6` distribution

Purpose:

- generated native PySide6 callable surface
- carries:
  - `UI_INTERFACE`
  - `WIDGET_SPECS`
  - mount-point metadata


### `TkinterUiLibrary`

Location:

- `pyrolyze_tk.generated_library` in the `pyrolyze-tk` distribution

Purpose:

- generated native tkinter callable surface
- carries:
  - `UI_INTERFACE`
  - `WIDGET_SPECS`
  - `mounts.*` selector artifacts
  - discovered mount-point metadata for supported families


### DearPyGui

Locations (all in the `pyrolyze-dearpygui` distribution):

- `pyrolyze_dearpygui.generated_library`
  — large checked-in generated catalog of `UiWidgetSpec` / mount metadata for
  DearPyGui factory items.
- `pyrolyze_dearpygui.author_ui`
  — typed `UIElement` emitters for common DearPyGui kinds used in examples.
- `pyrolyze_dearpygui.learnings`
  — hand-maintained overlay for generation, analogous to other backends.

Purpose:

- Unlike `PySide6UiLibrary` / `TkinterUiLibrary`, the checked-in DearPyGui
  artifact is primarily spec-oriented; author-facing convenience lives in
  `author_ui.py` and in native-kind examples (see `examples/grid_app_dearpygui.py`
  in `pyrolyze-dearpygui`).
- The `pyrolyze_dearpygui.legacy_host` adapter still consumes the **semantic v1**
  `UIElement` kinds (reconciled by `pyrolyze.runtime.mount_reconciler`); the Qt
  and Tk packages dropped their semantic v1 hosts.


### `HydoUiLibrary`

Current status:

- conceptually part of the same family
- used as the fake/test toolkit interface
- not currently shipped as `src/pyrolyze/backends/hydo/`

Current locations:

- [src/pyrolyze/testing/hydo.py](../../src/pyrolyze/testing/hydo.py)
- [pyrolyze_tools/generate_hydo_library.py](../../pyrolyze_tools/generate_hydo_library.py)
  (generates `HydoUiLibrary`; nothing generated is checked in)

So the repository currently has:

- backend UI interfaces for PySide6, tkinter and DearPyGui, each shipped in
  its own distribution (`pyrolyze-qt6`, `pyrolyze-tk`, `pyrolyze-dearpygui`)
- one testing-only UI interface (`Hydo`) for fake-platform verification


## Minimal example

Conceptually, a library class looks like this:

```python
@ui_interface
class ExampleUiLibrary:
    UI_INTERFACE = UiInterface(
        name="ExampleUiLibrary",
        owner=None,
        entries=frozendict(
            {
                "CExampleButton": UiInterfaceEntry(
                    public_name="CExampleButton",
                    kind="ExampleButton",
                ),
            }
        ),
    )
```

And the manifest is used like this:

```python
element = ExampleUiLibrary.UI_INTERFACE.build_element(
    "CExampleButton",
    text="Save",
)

assert element.kind == "ExampleButton"
```


## Relationship to widget specs and mount specs

`UiInterface` is only the entry-point manifest.

For native backends, that manifest normally sits beside richer backend schema:

- `UiWidgetSpec`
- `MountPointSpec`
- `MountState`

So the usual stack is:

1. `UiInterface`
   - how source names map to emitted/native kinds
2. `UiWidgetSpec`
   - constructor/prop/method/event/mount metadata for each kind
3. backend engine
   - creates and updates native objects from those specs

This separation is deliberate:

- `UiInterface` answers “what can source code call?”
- widget/mount specs answer “how does that kind behave at runtime?”


## Current limitations

- `HydoUiLibrary` is not yet promoted to a real shipped backend package.
- DearPyGui coverage is split between generated specs, `author_ui.py`, and
  example code; it does not yet mirror the single `*UiLibrary` + `UI_INTERFACE`
  shape of PySide6/tkinter end to end.
- The broad design docs still contain some older terminology and transition
  history.
- `TkinterUiLibrary` generation is still less complete than `PySide6UiLibrary`,
  but it now exposes real `mounts.*` selector artifacts and discovered
  mount-point metadata for the supported families in the checked-in backend.


## Tests

Current regression coverage:

- [tests/test_generated_backend_libraries.py](../../tests/test_generated_backend_libraries.py)

That test verifies that `PySide6UiLibrary` and
`TkinterUiLibrary` import cleanly and expose real `UiInterface` manifests.

DearPyGui is covered separately in the `pyrolyze-dearpygui` repository (for
example `tests/test_dearpygui_generated_library.py` and
`tests/test_pyrolyze_native_dearpygui.py` there) because its checked-in artifact is
not the same `UiLibrary` class shape as PySide6/tkinter.
