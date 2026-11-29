# Pyrolyze native backend repository split

This plan proposes changes to the core Pyrolyze repository and four backend
repositories. The current backends, AppKit plan, work-zone configuration,
YIDL Lifecycle, YIDL Cache, and toolkit dependencies provide reference context.
Work-zone infrastructure and dependency source changes are outside this plan.

## Repository and dependency boundaries

| Repository and distribution | Import package | Owns |
| --- | --- | --- |
| `pyrolyze` | `pyrolyze` | Compiler, runtime and Lifecycle integration, backend-neutral mount and reconciliation contracts, unified interfaces and backend selection |
| `pyrolyze-qt6` | `pyrolyze_qt6` | PySide6 dependency, Qt host and engine, unified Qt adapter and mounts, generated catalog and its tooling |
| `pyrolyze-tk` | `pyrolyze_tk` | Tk host and engine, unified Tk adapter, generated catalog and its tooling, Tcl/Tk availability checks |
| `pyrolyze-dearpygui` | `pyrolyze_dearpygui` | DearPyGui dependency, host and engine, unified adapter, generated catalog and author surface |
| `pyrolyze-appkit` | `pyrolyze_appkit` | New macOS host, engine, generated catalog and macOS-specific dependencies for the [first AppKit milestone](AppKitNativeBackendPlan.md#a6-distribution-and-first-milestone-acceptance) |

Each backend depends on a compatible core version and owns its toolkit
requirements, tests, and examples. Core has no mandatory dependency on any
backend distribution or GUI toolkit. Backend distributions use distinct
top-level import packages so independently installed wheels own disjoint files.

Keep the current unified selectors `qt`, `tk`, and `dpg`, including the
configured default. Discover providers via Python package entry points. Read
entry-point metadata without importing providers and load only the selected
one. Use `pyrolyze.backends` as the proposed entry-point group and the normalized
selector as the entry-point name. A provider entry point resolves to a
zero-argument factory returning the existing `UnifiedNativeLibrary` interface.
Reject duplicate providers for the selected key deterministically and name the
conflicting distributions. Preserve explicit selector precedence over the
environment variable and the Qt default. A missing known backend should identify its distribution to install.
Distinguish that case from an unknown selector or an error importing an
installed provider. AppKit can ship its native API first. Register a unified
provider only when that surface has its own acceptance coverage.

Preserve the existing public toolkit-specific imports through core-owned lazy
shims for the migration. Resolve those imports to the canonical backend
implementation and check callable identity, legacy aliases, and compiler
recognition of generated names. Inventory public paths before writing shims.
Retire them only through a separate compatibility decision.

## Extraction map

For each existing backend, move implementation from the current source paths
below into the matching import package. Update internal imports to use the
backend's canonical paths. Keep the core shims as one-way forwards.

| Backend | Catalog and engine | Host and adapter modules to inventory |
| --- | --- | --- |
| Qt | `backends/pyside6/` | `pyrolyze_native_pyside6.py`, `pyrolyze_pyside6.py`, `unified/qt.py`, `unified/qt_mounts.py` |
| Tk | `backends/tkinter/` | `pyrolyze_native_tkinter.py`, `pyrolyze_tkinter.py`, `unified/tk.py` |
| DearPyGui | `backends/dearpygui/` | `pyrolyze_native_dearpygui.py`, `pyrolyze_dearpygui.py`, `unified/dpg.py` |

Include `unified/__init__.py` re-exports, generated stubs, and legacy
submodule imports in the compatibility inventory. Keep the legacy
`runtime/ui_nodes.py` backend IDs where callers depend on them. Its type
labels need no GUI import. Treat changing that legacy model as a separate
decision. Start with the existing compiler import and annotation resolution.
Only change compiler code if an installed-package fixture demonstrates a gap.

## Phase 1 — Core can run without GUI toolkits

1. Inventory toolkit imports, including legacy host modules, unified adapters,
   and runtime helpers such as `runtime/ui_nodes.py`. Record which contracts
   core owns and which entry points need compatibility coverage.
2. Implement entry-point discovery and build a separately versioned,
   unpublished core wheel with toolkit-free runtime metadata. Install it
   alone and with one small wheel-based test provider using ordinary
   dependency resolution and run `pip check`. Inspect the installed
   distributions and import trace. Leave the published bundled release
   available until Phase 3. Phase 2 consumes this candidate wheel.
   Prove discovery in that isolated install with the test provider.
   Verify that core imports and compiles without GUI dependencies, selecting a
   provider imports only that provider, and a missing provider gets an
   actionable error. Use wheel installs in separate virtual environments, with
   package metadata checked alongside the import trace. Finish the provider
   fixture with tests for duplicate providers, exceptions from installed
   providers, and selector precedence.
3. Define the minimum versioned backend contract from those checks. Preserve
   backend-neutral mount and loader reuse. Remove mandatory toolkit
   dependencies at the coordinated artifact cutover, after the replacement
   providers pass their installed-package checks.

## Phase 2 — Existing backends build independently

Use a thin vertical slice as the first step for each backend. Build a wheel
and sdist containing a real generated widget and a native host smoke test
before moving the full catalog. Then land independent steps for the catalog,
host, unified adapter, and compatibility coverage. Each backend can use
the same core candidate wheel. Coordinate edits to core shims and dependency
metadata in Phase 3 so extraction work does not overlap there.

1. Extract Qt 6, including its unified mounts and native host. Move the generated
   inventory and archive checks with the catalog. Verify the wheel and sdist,
   first-use group loading, and a stock native example.
2. Extract Tk in parallel against the core contract. Move its generated
   inventory and archive checks. Verify a fresh install and the stock example,
   including the diagnostic on a Python installation without Tcl/Tk.
3. Extract DearPyGui in parallel against the core contract. Keep the current
   catalog behavior and verify its author API and native runner from an
   installed artifact. Track lazy loading as a separate change.

Test the existing Qt/Tk build-hook path in a standalone backend source
distribution before choosing how to share the validator. Keep the current
inventory and stale-artifact protections. The current publication validator only imports standard-library modules.
Package it alongside the standalone backend's build hook for the feasibility
test and rebuild the wheel from an unpacked sdist with tooling available via
declared build requirements. Keep source inventory and wheel/sdist hash
validation at each backend boundary. Evaluate a shared build dependency
only if the standalone build demonstrates a need for it.

## Phase 3 — Release core and the extracted backends

1. Promote the Phase 1 discovery and toolkit-free metadata in the final
   core candidate. Complete compatibility shims and remove Qt/Tk
   generated-directory requirements from core. Move backend-specific test dependencies and examples with
   the extracted code. Keep core's no-GUI regression tests in core.
2. Build a candidate artifact set and install core alone, then core with each
   backend individually and all backends together. Check dependency resolution,
   legacy imports, missing-backend diagnostics, and lack of toolkit imports on
   core-only startup. Use separate clean environments.
3. Verify that selecting each backend loads only its own toolkit. Run the Qt
   [startup probe](QtStartupProfile.md) before and after extraction on the same
   cache state. Record install footprint and first paint separately.
4. Validate the full candidate set through an isolated artifact index. Give
   backend wheels explicit tested core version bounds. Check that an existing
   bundled install can upgrade to split core plus its chosen backend without
   overlapping wheel paths or retaining stale bundled modules. Verify the
   previous supported install set can be restored in a clean environment.
5. Establish the upgrade policy before public release. An unqualified
   core-only upgrade removes bundled GUI providers. It must produce the
   actionable missing-provider diagnostic for default Qt and legacy imports.
   A GUI user should install the exact tested core/backend pair in one resolver
   transaction. Document both pinned install commands and the pinned prior
   bundle fallback. Require explicit compatibility approval before adopting
   that breaking upgrade policy. Test both the unqualified and documented
   paired upgrade from the previous supported bundle through default Qt
   selection and a legacy import.
6. Rehearse publication to an isolated index. Test provider-first publication
   with final core published last. Provider metadata must require the new
   compatible core line and must not cause an existing supported install to
   resolve an unusable pair. If the target index cannot support that sequence,
   keep the split release staged pending an approved visibility mechanism.
   Inject interruption after each publication step. Abort progression on
   missing or mismatched artifacts, confirm the pinned bundled fallback on
   the partially updated index, and resume only after verifying the already
   published artifacts and the remaining versions and hashes. Do not replace
   published artifacts. Verify all supported combinations after cutover.
7. Before public publication, repeat wheel-only dependency resolution without
   a checkout, editables, or local dependency candidates. Use the intended
   indexes and released dependency artifacts, then record versions and
   origins. A missing published prerequisite is a release finding for
   separate disposition.

## Phase 4 — AppKit ships its first milestone

1. Develop AppKit against the same core contract once Phase 1 is accepted.
   It can proceed independently of the existing extractions.
2. Apply the native A1–A6 milestone requirements, with A7 remaining optional.
   The repository-scope exclusion in the AppKit plan and its in-core paths
   and core optional extra in the integration, packaging, and A6 sections
   are superseded for this split. Put the native host, catalog, examples,
   and tests in `pyrolyze-appkit`. Use
   `pyrolyze_appkit.generated_library.AppKitUiLibrary` as the canonical
   author path and declare macOS-specific requirements in the backend wheel.
   Replace the core-extra test with core-only, core plus AppKit on macOS, and
   unsupported-platform install or activation checks. Pass the five-class
   milestone from the installed backend, including dependency diagnostics and
   evidence that unrelated backends stay unloaded.

Each step should aim for fewer than 500 lines of hand-edited code. Split larger
extractions by catalog, host, adapter, and compatibility work so the steps can
be reviewed independently. Generated catalog moves should retain regeneration
and archive verification evidence.

## Review loop

### Pass 1 — Source and compatibility

- **Finding:** Discovery alone leaves toolkit-specific imports through unified
  re-exports, legacy hosts, and generated catalogs. The plan now inventories
  those paths and tests both canonical and shim imports for matching identity,
  signatures, and compiler metadata.
- **Finding:** The compiler resolves imported aliases and referenced members
  during lowering. A smoke test that only imports a backend misses that path.
  Before cutover, compile and mount the same stock example through both import
  paths and confirm unrelated lazy groups remain unloaded.

### Pass 2 — Packaging, sequencing, and scope

- **Finding:** The current core build requires Qt and Tk generated inventories.
  The plan moves those requirements at cutover and first proves a standalone
  sdist can rebuild through the current validator. This keeps a new build
  infrastructure dependency optional.
- **Finding:** Core and backend wheels need a coordinated migration for existing
  installations. The plan adds an isolated index, compatible version bounds,
  a bundled-to-split upgrade check, and a recovery check.
- **Scope decision:** The requested separation is of backend repos and toolkit
  dependencies. Lifecycle cache behavior, toolkit startup optimization, and
  DearPyGui lazy loading are follow-ups. The existing profile supplies a
  comparison method. No first-paint target gates extraction.

The revised plan is ready to start with the Phase 1 feasibility fixture. The
review checked the current source and build paths. Installed-package,
compatibility, and upgrade gates remain implementation acceptance checks.
