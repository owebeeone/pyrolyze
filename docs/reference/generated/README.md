# Generated UI reference (multi-backend)

This folder holds **machine-generated** Markdown per toolkit. The generated
libraries themselves ship in the backend packages (`pyrolyze_qt6`,
`pyrolyze_tk`, `pyrolyze_dearpygui`).

| Backend   | Generator | Output |
|-----------|-----------|--------|
| **PySide6** | `pyrolyze_tools/generate_semantic_library.py PySide6.QtWidgets … --gen-docs` (pyrolyze repo) | `pyside6/entities.md`, `pyside6/properties.md` |
| **Tkinter** | `pyrolyze_tools/generate_semantic_library.py tkinter` or `tkinter.ttk` … `--gen-docs` (pyrolyze repo) | `tkinter/entities.md`, `tkinter/properties.md` |
| **Dear PyGui** | `pyrolyze_tools/generate_dearpygui_library.py --gen-docs` (pyrolyze-dearpygui repo) | `dearpygui/entities.md`, `dearpygui/properties.md` |

Regenerate the PySide6 docs from the pyrolyze repository root. `--output-dir`
is where the tool writes its `<package>.py` scratch library (the checked-in
libraries come from the grouped generators; see
[../../contributor/Backend_Generation_And_Learnings.md](../../contributor/Backend_Generation_And_Learnings.md)):

```bash
uv run python pyrolyze_tools/generate_semantic_library.py PySide6.QtWidgets \
  --output-dir scratch \
  --gen-docs
```

Tkinter (classic + ttk share one output folder unless you pass `--docs-out` per run):

```bash
uv run python pyrolyze_tools/generate_semantic_library.py tkinter \
  --output-dir scratch \
  --gen-docs
```

Dear PyGui (from the checked-in `DearPyGuiUiLibrary.WIDGET_SPECS`), run from
the pyrolyze-dearpygui repository root. The tool loads the DearPyGui API dump
first (`--dump-path`, default `scratch/dpg/dearpygui_api_dump.py` there). Pass
`--docs-out` with this folder's `dearpygui/` directory, since the default is
that repository's own `docs/reference/generated/dearpygui`:

```bash
uv run python pyrolyze_tools/generate_dearpygui_library.py --gen-docs \
  --docs-out ../pyrolyze/docs/reference/generated/dearpygui
```

See [Generated UI Library Reference Doc Spec](../Generated_UI_Library_Reference_Doc_Spec.md).
