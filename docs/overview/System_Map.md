# System Map

This is the current package shape.

```mermaid
flowchart TD
    A["Author Source<br/>#@pyrolyze + @pyrolyze"] --> B["Compiler Facade<br/>src/pyrolyze/compiler/facade.py"]
    B --> C["Kernel Loader<br/>select exact or fallback AST kernel"]
    C --> D["Versioned Kernel<br/>src/pyrolyze/compiler/kernels/v3_14/"]
    D --> E["Transformed Python / AST / Debug Artifacts"]
    E --> F["Runtime Context Graph<br/>src/pyrolyze/runtime/context.py"]
    F --> G["Committed UI<br/>UIElement tuples"]
    G --> H["Mountable Engine<br/>src/pyrolyze/backends/mountable_engine.py"]
    H --> I["Backend Packages<br/>pyrolyze_qt6 / pyrolyze_tk / pyrolyze_dearpygui"]

    F --> J["App Context Store<br/>Generation tracking, app-scoped values"]
    F --> K["Visitor Tools<br/>Committed graph capture and diff"]
    B --> L["Golden Tests and Version Harness<br/>tests/"]
    M["Import Hook<br/>src/pyrolyze/import_hook.py"] --> B
    M --> N["Bytecode Cache<br/>__pycache__/name.tag.pyrolyze.pyc"]
```

## Main pieces

- Source API
  - `src/pyrolyze/api.py`
  - `src/pyrolyze/hooks.py`
- Compiler
  - `src/pyrolyze/compiler/`
- Runtime
  - `src/pyrolyze/runtime/`
  - `src/pyrolyze/visitor.py`
- Backend core (spec model, mount helpers, shared engine)
  - `src/pyrolyze/backends/`
  - `src/pyrolyze/runtime/mount_reconciler.py` (semantic v1 kinds)
- Portable widget API
  - `src/pyrolyze/unified/` (`get_unified_native_library(backend=...)`)
- Backend packages (separate repositories and distributions)
  - `pyrolyze-qt6` (`pyrolyze_qt6`)
  - `pyrolyze-tk` (`pyrolyze_tk`)
  - `pyrolyze-dearpygui` (`pyrolyze_dearpygui`)
- Generator tools
  - `pyrolyze_tools/`
- Examples
  - `examples/grid_app_tkinter.py`
  - `examples/run_grid_app_tkinter.py`
- Tests
  - `tests/`

## Read next

- [../design/Architecture.md](../design/Architecture.md)
- [../user/Authoring_Overview.md](../user/Authoring_Overview.md)
- [../contributor/Versioned_Test_Runs.md](../contributor/Versioned_Test_Runs.md)
