# pyrolyze reference docs

- **Lifecycle (users and maintainers):** declarative lifecycle fields, transaction keys, and `BindingBase` come from the `yidl-lifecycle` package; see the [yidl-lifecycle documentation](https://github.com/owebeeone/yidl-lifecycle/blob/main/docs/GettingStarted.md).
- **Spec (maintainers):** [Generated UI Library Reference Doc Spec](./Generated_UI_Library_Reference_Doc_Spec.md) — defines layout, content rules, and generator hooks so **user-facing** reference pages stay consistent.
- **Public API (users):** [Public_API_Surface.md](./Public_API_Surface.md), [Unified_Native_Methods.md](./Unified_Native_Methods.md), [Glossary.md](./Glossary.md).
- **Generated output (PySide6, users):** `generated/pyside6/entities.md` + `properties.md` — run from the pyrolyze repo root:
  `uv run python pyrolyze_tools/generate_semantic_library.py PySide6.QtWidgets --output-dir scratch --gen-docs`
  (add `--docs-out <dir>` to override the default `docs/reference/generated/pyside6`). **No `README.md`** is emitted here; the parent [generated/README.md](./generated/README.md) is edited manually (e.g. Dear PyGui uses a different tool).

Repo-wide reference material may also live under the workspace root `docs/reference/`; see the spec for how to cross-link without duplicating generated files.
