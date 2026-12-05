# Backend Generation And Learnings

The PySide6 and tkinter generator lives only in this repository's
`pyrolyze_tools/`; run it from the pyrolyze repository root. The backend
repositories (`pyrolyze-qt6`, `pyrolyze-tk`) keep their learnings, mount
adapters and generated catalogs, plus a copy of `pyrolyze_tools/__init__.py` and
`pyrolyze_tools/generated_library_publication.py` that their build backend
imports to validate the shipped catalog (keep those copies identical to the
ones here). Dear PyGui has its own generator in the `pyrolyze-dearpygui`
repository.

## Purpose

Explain how the generated backend UI libraries are produced for:

- `PySide6`
- `tkinter`

what the backend `learnings.py` files do, and where the **DearPyGui** pipeline
fits (separate generator entry point from semantic-library extraction).

This is an operational maintainer document. It describes the current pipeline
as it exists in the repository today, including the parts that are still
transitional.


## Code Map

Primary files (this repository):

- grouped catalog generator (the command that regenerates the shipped catalogs):
  - [pyrolyze_tools/generate_grouped_native_command.py](../../pyrolyze_tools/generate_grouped_native_command.py)
  - [pyrolyze_tools/generate_grouped_qt_library.py](../../pyrolyze_tools/generate_grouped_qt_library.py)
  - [pyrolyze_tools/generate_grouped_tk_library.py](../../pyrolyze_tools/generate_grouped_tk_library.py)
  - [pyrolyze_tools/generate_grouped_native_library.py](../../pyrolyze_tools/generate_grouped_native_library.py)
  - [pyrolyze_tools/generated_library_publication.py](../../pyrolyze_tools/generated_library_publication.py)
  - [pyrolyze_tools/preserve_native_catalog.py](../../pyrolyze_tools/preserve_native_catalog.py)
- discovery and learnings overlay:
  - [pyrolyze_tools/generate_semantic_library.py](../../pyrolyze_tools/generate_semantic_library.py)
- backend model types:
  - [src/pyrolyze/backends/model.py](../../src/pyrolyze/backends/model.py)
- lazy loading of a grouped catalog:
  - [src/pyrolyze/backends/lazy_library.py](../../src/pyrolyze/backends/lazy_library.py)

In the backend repositories:

- PySide6 (`pyrolyze-qt6`): `src/pyrolyze_qt6/learnings.py`,
  `src/pyrolyze_qt6/mount_adapters.py`, the generated catalog in
  `src/pyrolyze_qt6/_generated/` and its facade
  `src/pyrolyze_qt6/generated_library.py`
- tkinter (`pyrolyze-tk`): `src/pyrolyze_tk/learnings.py`, the generated
  catalog in `src/pyrolyze_tk/_generated/` and
  `src/pyrolyze_tk/generated_library.py`
- DearPyGui (`pyrolyze-dearpygui`, separate toolchain; not
  `generate_semantic_library.py`):
  - CLI / driver: `pyrolyze_tools/generate_dearpygui_library.py`
  - emitter implementation: `pyrolyze_tools/dearpygui_emit_library.py`
  - learnings overlay: `src/pyrolyze_dearpygui/learnings.py`
  - checked-in artifact: `src/pyrolyze_dearpygui/generated_library.py`

Primary tests:

- [tests/test_generate_semantic_library_tool.py](../../tests/test_generate_semantic_library_tool.py)
- [tests/test_generated_backend_libraries.py](../../tests/test_generated_backend_libraries.py)
- [tests/test_grouped_qt_publication_command.py](../../tests/test_grouped_qt_publication_command.py)
- [tests/test_generated_library_publication.py](../../tests/test_generated_library_publication.py)
- [tests/test_rr_l35_generator.py](../../tests/test_rr_l35_generator.py)
- [tests/backends/pyside6/test_widget_engine.py](../../tests/backends/pyside6/test_widget_engine.py)
- `tests/test_dearpygui_generated_library.py` in `pyrolyze-dearpygui`


## DearPyGui generation

DearPyGui uses **discovery against a dump of the installed `dearpygui` API**
(`--dump-path`) and a dedicated emitter (`dearpygui_emit_library.py`), not the
PySide6/tkinter semantic discovery pipeline above.

Typical maintainer flow, from the `pyrolyze-dearpygui` repository root:

```bash
python -m pyrolyze_tools.generate_dearpygui_library --emit
```

Author-facing helpers for a subset of kinds live in
`src/pyrolyze_dearpygui/author_ui.py` in that repository and are evolved
alongside examples.


## High-Level Pipeline

The backend generation flow is:

1. Discover backend classes.
2. Extract constructor parameters.
3. Extract writable properties and multi-argument setter methods.
4. Extract mount points where supported.
5. Load backend-specific learnings.
6. Apply learnings as an overlay.
7. Generate a `UiLibrary`-style source file.
8. Commit or regenerate the checked-in generated backend library artifact.

The important design rule is:

- discovery provides the raw candidate surface
- `learnings.py` refines that surface
- the generated library is the runtime-facing artifact


## Discovery

### Entry Points

The main entry points are:

- `discover_modules(...)`
- `discover_widget_classes(...)`
- `write_generated_library(...)`

The CLI wrapper is:

```bash
uv run python pyrolyze_tools/generate_semantic_library.py PySide6 --output-dir scratch
uv run python pyrolyze_tools/generate_semantic_library.py tkinter --output-dir scratch
```

The generator chooses default base classes by package:

- `PySide6`
  - `QWidget`
  - `QLayout`
  - `QAction`
- `tkinter`
  - `tkinter.Widget`
  - `tkinter.ttk.Widget`

This logic lives in `_default_widget_base_specs(...)` in
[generate_semantic_library.py](../../pyrolyze_tools/generate_semantic_library.py).


### What Gets Extracted

For each discovered class, the generator builds a `DiscoveredWidgetClass`
containing:

- module/class identity
- public UI-library name
- constructor parameters
- writable properties
- multi-argument setter methods
- discovered mount points
- variadic-signature omission flag
- attached learnings overlay

The raw extraction helpers are:

- `_extract_parameters(...)`
- `_extract_properties(...)`
- `_extract_multiarg_setter_methods(...)`
- `_extract_mount_points(...)`


## PySide6 Extraction

PySide6 extraction is the richer path.

### Parameters

Constructor parameters come primarily from `.pyi` stubs, not only from runtime
introspection:

- `_extract_pyside6_parameters(...)`
- `_find_stub_class(...)`
- `_extract_stub_init_overloads(...)`

This matters because PySide6 runtime signatures are often incomplete or
introspection-hostile.

### Properties

Writable properties come from Qt meta-object data:

- `_extract_qt_properties(...)`

### Multi-Argument Methods

Setter-like methods are extracted from the `.pyi` stubs:

- `_extract_pyside6_multiarg_setters(...)`

### Mount Points

PySide6 currently has explicit mount-point discovery in the generator:

- `_extract_pyside6_mount_points(...)`
- `_build_pyside6_single_mount_point(...)`
- `_build_pyside6_family_mount_point(...)`

The discovery logic is driven by hardcoded families such as:

- single attach methods
- ordered attach families
- accepted-type heuristics
- ignored ordering/context parameters

This is the current bridge between raw API discovery and the newer mountable
runtime.

Important limit:

- PySide6 mount discovery is real, but still heuristic and curated
- it is not yet the exhaustive final mount scan described in the newer
  mount-point design docs


## Tkinter Extraction

Tkinter extraction is currently much simpler.

### Parameters

Constructor parameters come from runtime `inspect.signature(...)` when
available:

- `_extract_runtime_parameters(...)`

### Multi-Argument Methods

Setter-like methods are extracted from runtime functions:

- `_extract_tkinter_multiarg_setters(...)`

### Mount Points

Current state:

- `_extract_mount_points(...)` returns mount points only for `PySide6`
- `tkinter` mount-point extraction is not implemented in the generator today

So the checked-in Tkinter generated library is useful for:

- constructor params
- public prop surface
- method-learnings-driven grouped methods

but not yet for a real discovered mount-point surface.


## Tkinter: What Is Already Decided

For `tkinter`, the following points should be treated as current repository
truth, not open design questions:

- `TkinterUiLibrary` generation is breadth-first discovery over `tkinter` and
  `tkinter.ttk`, shaped by `pyrolyze_tk.learnings`.
- `tkinter.tix` is not part of the catalog (Python 3.13 removed it).
- Value widgets (`pyrolyze_tk.value_widgets`) expose content and variable
  values through methods, so the generated `text` / `checked` props take plain
  values; indexed widgets (`pyrolyze_tk.indexed_widgets`) make notebook and
  paned-window index placement append consistently on Tk 8.6 and 9.
- Tk mount points come from learnings (`UiMountPointLearning`), since
  discovery cannot see Tk's geometry managers.


## Tkinter: Remaining Decisions

### 1. Event policy

Tk does not have a Qt-style signal model, so event generation must stay
explicit.

Current practical rule:

- generated tkinter event props are driven by explicit learnings
- callback-like config parameters discovered at runtime do not automatically
  become event props

What still needs deciding is which further tkinter callback/config names are
promoted into generated event props and which stay as ordinary config or
callable props.


## Learnings

`learnings.py` is the authoritative manual overlay for a backend.

The generator loads it with:

- `load_learnings(...)`
- `apply_learnings(...)`

The learnings model is defined in
[model.py](../../src/pyrolyze/backends/model.py):

- `UiWidgetLearning`
- `UiPropLearning`
- `UiMethodLearning`
- `UiEventLearning`
- `UiMountPointLearning` (with `UiMountParamLearning`)

What each one does:

- `UiWidgetLearning`
  - backend-local override bucket for one class
  - may rename the public emitted callable via `public_name`
  - may mount an adapter subclass instead of the discovered class via
    `mounted_type_name`
  - carries mount point learnings in `mount_point_learnings`
- `UiPropLearning`
  - can hide a prop from the public generated signature
  - can override signature annotation
  - can override signature default representation
- `UiMethodLearning`
  - maps a multi-argument setter to synthetic source props
  - chooses `FillPolicy`
  - chooses `MethodMode`
  - marks whether the method is constructor-equivalent
- `UiEventLearning`
  - maps public event prop name to a backend signal name
  - sets event payload policy
- `UiMountPointLearning`
  - declares or reshapes a mount point, including parameters discovery cannot
    see

### What Learnings Are Not

`learnings.py` is not supposed to replace discovery.

It should:

- rename
- hide
- group
- signal-map
- fill-policy-map

It should not become the only source of truth for the backend surface.

That distinction matters even more now that the newer mount-point work expects:

- exhaustive backend discovery
- learnings as an overlay


## PySide6 Learnings State

Current PySide6 learnings are substantial.

They do a lot of real work:

- grouped setter-method mapping
- fill-policy selection
- constructor-equivalent marking
- event wiring
- selected public signature shaping

There are also helper functions in the generator for producing initial PySide6
learnings:

- `infer_pyside6_learnings(...)`
- `generate_pyside6_learnings_source(...)`

Important caveat:

- those helpers are currently helper/test utilities
- they are not the normal CLI generation path


## Tkinter Learnings State

Tkinter learnings live in `pyrolyze_tk.learnings` (in `pyrolyze-tk`). They are
much smaller than the PySide6 set: hidden props, value props backed by
`pyrolyze_tk.value_widgets`, events, and the mount points for Tk's geometry
managers and containers. Most of the surface still comes from raw discovery.


## Generated Output

The generated backend library is a class namespace with:

- `UI_INTERFACE`
- `MOUNTABLE_SPECS`
- generated `C...` author-facing callables

The relevant model types are:

- `UiWidgetSpec`
- `MountPointSpec`
- `UiInterface`

Current naming note:

- runtime code still uses some historical `UiWidget*` names
- the newer design docs refer to the same direction as `MountableSpec`


## Inspecting Raw Discovery

`write_generated_library(...)` (and the `generate_semantic_library.py` CLI)
writes raw semantic-library source from discovery plus learnings. It is useful
for inspection; it is not how the shipped catalogs are produced.

```bash
uv run python pyrolyze_tools/generate_semantic_library.py PySide6 --output-dir scratch
uv run python pyrolyze_tools/generate_semantic_library.py tkinter --output-dir scratch
```


## Regenerating The Shipped Catalogs

The shipped catalogs are grouped packages (`_generated/` with an `index.py`,
per-family modules, a `facade.py`/`facade.pyi` and an `inventory.json`)
produced by the grouped command. Run it from the pyrolyze repository root in an
environment where the backend package is importable (its learnings and mount
adapters are read from it):

```bash
python -m pyrolyze_tools.generate_grouped_qt_library --maximum-kinds 4 \
    --staging-dir <scratch>/qt --promote-to ../pyrolyze-qt6/src/pyrolyze_qt6/_generated --regenerate
python -m pyrolyze_tools.generate_grouped_tk_library --maximum-kinds 4 \
    --staging-dir <scratch>/tk --promote-to ../pyrolyze-tk/src/pyrolyze_tk/_generated --regenerate
```

- The catalog is written into a fresh `--staging-dir`. With `--promote-to` the
  generation runs in a worker process and the staged tree then replaces the
  catalog through a recoverable promotion; nothing else may import or build
  that catalog meanwhile.
- An accepted catalog (`--accepted-catalog`, defaulting to `--promote-to` when
  it exists, or `--accepted-source`) fixes the public names and their kind
  names. Without `--regenerate` its spec text is preserved verbatim; with
  `--regenerate` specs and callables are emitted afresh from discovery.
- `--recover --promote-to <catalog>` finishes or rolls back an interrupted
  promotion and exits.
- `inventory.json` records the generating Python and toolkit versions under
  `generated_with`; they are informational and not part of the generation
  identity.
- A learning's `mounted_type_name` mounts an adapter subclass (for example
  `pyrolyze_qt6.mount_adapters.QTabWidgetMount`) instead of the discovered
  class, and its mount point learnings may declare parameters that discovery
  cannot see.


## What To Change When A Backend Surface Is Wrong

If the generated backend surface is wrong, debug in this order:

1. Raw discovery wrong
   - inspect discovery helper logic first
2. Raw discovery right, public surface wrong
   - inspect `learnings.py`
3. Generated catalog stale
   - regenerate with the grouped command (`--regenerate`)
4. Runtime behavior wrong with correct generated metadata
   - inspect the engine/mount runtime, not the generator

This order matters. It avoids smuggling runtime fixes into `learnings.py`.


## Current Gaps

The important current gaps are:

- PySide6 mount discovery is still heuristic, not yet exhaustive
- tkinter event promotion policy is not yet fully settled in generated metadata
- the Tkinter generated surface is still breadth-first, not curated
- model/runtime naming still mixes older `UiWidget*` names with newer
  `Mountable*` design terminology


## Related Docs

- [UI_Libraries_And_Backend_Adapters.md](../design/UI_Libraries_And_Backend_Adapters.md)
- [MountPointComponentDesign.md](../../dev-docs/MountPointComponentDesign.md)
- [MountableSpecModel.md](../../dev-docs/MountableSpecModel.md)
- [MountableTestingPlan.md](../../dev-docs/MountableTestingPlan.md)
