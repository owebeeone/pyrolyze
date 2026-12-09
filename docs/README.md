# PyRolyze Docs

This docs tree describes the `pyrolyze` package. PyRolyze 0.1.0 supports Qt 6
(`pyrolyze-qt6`) and Tkinter (`pyrolyze-tk`) as separate backend packages.
AppKit and Dear PyGui are works in progress.

The published site is at <https://owebeeone.github.io/pyrolyze/>. New users
should start with its home page ([index.md](index.md)),
[getting-started/installation.md](getting-started/installation.md) and the
[guide](guide/components.md).

The rest of this tree is organized by reader and task:

- [overview/What_Is_PyRolyze.md](overview/What_Is_PyRolyze.md)
  - quick orientation
  - what the package does now
  - where to start
- [overview/System_Map.md](overview/System_Map.md)
  - one-page system map
  - component relationships
- [design/Architecture.md](design/Architecture.md)
  - implementation-facing architecture
  - compiler, runtime, backends, tests
- [design/Pyrolyze_Transform_And_Structural_Model.md](design/Pyrolyze_Transform_And_Structural_Model.md)
  - detailed structural meaning of authored `@pyrolyze` code
  - compiler/runtime forms, mount, advert, and app-context override
- [design/UI_Interface_Schema.md](design/UI_Interface_Schema.md)
  - `UiInterface` and `UiInterfaceEntry`
  - PySide6, tkinter, DearPyGui, and Hydo interface families
- [user/README.md](user/README.md)
  - authoring guide entry point
  - decorators, annotations, hooks, native UI, testing
- [user/Runtime_Modes.md](user/Runtime_Modes.md)
  - Transactional Mode (the default) and Direct Mode
  - choosing a mode, and how the two behave differently
- [contributor/README.md](contributor/README.md)
  - maintainer workflows
  - goldens, versioned test runs, AST kernels, tracing
- [reference/Public_API_Surface.md](reference/Public_API_Surface.md)
  - the supported public names of `pyrolyze`, `pyrolyze.api`,
    `pyrolyze.runtime` and `pyrolyze.compiler`
- [reference/Glossary.md](reference/Glossary.md)
  - stable terms and quick lookup
- [yidl-lifecycle documentation](https://github.com/owebeeone/yidl-lifecycle/blob/main/docs/GettingStarted.md)
  - declarative state lifecycle, transaction keys, bindings, and rollback
    patterns now live in the `yidl-lifecycle` package

Recommended reading order:

1. [overview/What_Is_PyRolyze.md](overview/What_Is_PyRolyze.md)
2. [overview/System_Map.md](overview/System_Map.md)
3. [user/Authoring_Overview.md](user/Authoring_Overview.md) for source authors
4. [user/Mount_And_Mount_Points.md](user/Mount_And_Mount_Points.md) for explicit backend attachment
5. [design/Pyrolyze_Transform_And_Structural_Model.md](design/Pyrolyze_Transform_And_Structural_Model.md)
6. [design/Architecture.md](design/Architecture.md) for maintainers
7. [contributor/Versioned_Test_Runs.md](contributor/Versioned_Test_Runs.md) for AST and version work

For a short note on how this tree is maintained, see
[DocumentationPlan.md](DocumentationPlan.md).
