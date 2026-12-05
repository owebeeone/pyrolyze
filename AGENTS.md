# AGENTS

## Scope
This file defines repository-specific coding instructions for `pyrolyze`.

## Developer Documentation
- Start with `dev-docs/README.md` for current plans and their precedence.
- `dev-docs/history/` preserves completed checkpoints, superseded designs, and
  review evidence. Do not treat archived instructions as current authority.
- Preserve archived verdicts/revisions when moving files; update current links
  and record any still-pending obligation in the active plan.

## Design Rules
- Prefer `@dataclass` for classes that primarily hold state.
- Do not introduce enums without explicit project-owner approval. Do not work
  around this with magic strings, magic integers, sentinel strings, or other
  passive tags when the concept has semantics. Semantic concepts should be
  represented by objects/classes that can own behavior, validation, lowering,
  and documentation.
- Keep transport clients small and explicit; protocol conversion should be easy to inspect.
- Keep type annotations complete and precise so IDE inference remains strong.
- Organize modules by cohesive responsibility and change boundary.
- Keep generic/shared modules limited to neutral abstractions, stable data carriers, and utilities that are genuinely shared across subsystems.
- Keep subsystem-specific concrete implementations with the subsystem that owns their behavior.
- Promote a concrete implementation into a shared module only when there is clear multi-consumer reuse or it defines a stable cross-cutting concept.
- Split modules when doing so improves change isolation, testing, or architectural clarity; do not split so aggressively that closely related behavior becomes scattered across tiny files.
- Plans do not override sound architectural separation. If implementation reveals that a planned module boundary is wrong or overly coupled, stop widening the mistake, update the plan/docs, and adopt the cleaner boundary instead.

## Paths in version control
- Do not store absolute filesystem paths in any committed file; use paths relative to this repository (the `pyrolyze` submodule root). If a path would cross into a parent monorepo checkout, truncate to the closest submodule root instead of embedding machine-specific prefixes.
- Do not treat `scratch/` as a stable dependency location for committed code, tests, or docs. Use it only for exploratory or generated work that is intentionally not part of the supported checked-in surface.
- If a checked-in test can optionally use a scratch asset, it must skip cleanly when that asset is absent rather than failing the suite.

## PyRolyze Source Rules
- In hand-written PyRolyze source, never write compiler-internal names such as `__pyr_*`.
- `__pyr_*` symbols are compiler-emitted implementation details only.
- Hand-written PyRolyze examples, UI libraries, and helper surfaces must use public source forms such as `@pyrolyze`, `call_native(...)`, `PyrolyzeHandler[...]`, and public function/class names.
- If a source example or proposed library API requires `__pyr_*` names, rewrite it into author-facing PyRolyze source form instead of showing lowered code.
- Preserve the distinction between:
  - author-facing reactive callables
  - registration/manifests/descriptors
  - internal runtime/helper utilities
- Do not introduce a second public callable surface for the same semantic element unless explicitly requested.
- Before proposing a PyRolyze API shape, identify:
  1. the author-facing callable surface
  2. the registration/manifest surface
  3. the runtime-only helper surface
- If one proposal mixes those layers, rewrite it before presenting it.
- Preserve explicit semantic coercions at API boundaries. Do not remove conversions such as `bool(...)`, `int(...)`, or `tuple(...)` when they are part of the intended source/runtime contract.
- See `dev-docs/ApiDesignRules.md` for generic API design rules.
- See `dev-docs/SemanticUiLibraryDesignRules.md` for semantic UI library rules.
- See `dev-docs/PackageStructureRules.md` for package and example layout rules.

## Development Process (TDD)
Use a strict red/green/refactor workflow for all behavior changes.

1. Red: Add or update tests first to express the expected behavior, then run the smallest relevant test target and confirm it fails.
2. Green: Implement the minimal code change required to make the failing test pass.
3. Refactor: Improve structure and readability while preserving behavior.
4. Verify targeted scope: Re-run the focused test subset.
5. Verify full regression: Run the full test suite before finalizing.

## Test-Led Semantics Guardrail
- Do not change public API semantics, runtime semantics, or mount semantics merely to make a test pass without user consultation.
- If a red test reveals that the desired behavior would require a real semantic change rather than a bug fix or missing coverage, stop and ask before implementing it.
- It is acceptable to tighten tests, fix test assumptions, or fix correctness bugs that clearly match the existing design intent.
- It is not acceptable to quietly redefine semantics to satisfy a convenient test expectation.

## Roll-Build Method
- When the user asks for a phased rollout using the roll-build method, start from a clean git tree and tag that point before implementation begins.
- Use the requested start tag name when one is given. If none is given, ask or use a clearly scoped phase-start tag name.
- An **unqualified** “roll-build” (no phase or stopping point named) means: run **all** phases for that plan **in sequence**, committing and tagging each completed phase as below, and **continue** into the next phase without stopping for chat. Pause or ask the user only when this section, **When To Push Back On Roll-Build**, or **Test-Led Semantics Guardrail** says to (e.g. no more phases, material ambiguity, design assumptions broken, a red test implies a real semantic change that needs a decision, or persistent bug cycles).
- Implement one phase at a time.
- After a phase is complete, only commit and tag it if:
  - the phase goal is actually met
  - focused verification passes
  - the remaining ambiguities are minor and non-blocking
- Tag completed phases using the naming scheme the user requested. If a phase is only partially complete, use an explicit partial tag name rather than pretending the phase is done.
- If there are no more phases, or if confidence drops because of material ambiguity or instability, stop and wait instead of forcing the next phase.
- If work starts cycling on the same persistent bug or bug family, stop, report the cycle clearly, and ask for direction.

## When To Push Back On Roll-Build
- Push back when the next phase has too many unresolved ambiguities to produce a trustworthy checkpoint.
- Push back when the requested phase is too large or too coupled to complete safely as one checkpoint.
- Push back when implementation reveals facts that materially break the current design or plan assumptions.
- Push back when the resulting checkpoint would be misleadingly partial, unstable, or hard to recover from.

## Test Framework Selection
- For new end-to-end PyRolyze tests that exercise authored component code, dynamic mount behavior, advert routing, or rerender graph changes, prefer the generic backend framework in `pyrolyze.testing.generic_backend` when it keeps the test clearer than ad hoc scaffolding.
- Keep narrow compiler golden tests and tiny runtime unit tests on simpler direct scaffolding when that remains clearer.
- **`@pyrolyze` under pytest:** installing the package registers a **pytest11** plugin (`pyrolyze`) that installs the import hook (`pyrolyze.import_hook`), so on-disk modules marked with `#@pyrolyze` (line 1 or 2, or line 3 after a shebang and coding line) are compiled; disable it with `pytest -p no:pyrolyze`. Outside pytest, `import pyrolyze` installs the hook; to have it before any import, run `uv run pyrolyze-import-hook-pth install` once per venv (writes a guarded `pyrolyze_import_hook.pth` under `site-packages`; remove with `pyrolyze-import-hook-pth remove`). Calling `@pyrolyze` in a module that was not transformed raises `pyrolyze.api.PyrolyzeNotCompiledError`. Tests that build **dynamic** source (f-strings, generated module names) should keep `pyrolyze.compiler.load_transformed_namespace` (see `dev-docs/UnifiedMountBasedNativeApi.md` § Tests). Shared helpers for this repository's tests live in `tests/testsupport/`; `pyrolyze.testing` is a provisional API shipped for backend packages' tests.

## Test Commands
- Focused tests: `uv run --with pytest --with pytest-cov pytest <test-path> -q`
- Full suite: `uv run --with pytest --with pytest-cov pytest -q`

<!-- gearu:agents:start -->
## Releases

- This repository uses [Gearu](https://owebeeone.github.io/gearu/) for release
  preparation.
- Read `RELEASE.md` before planning or performing a release.
- `gearu plan VERSION` and `gearu plan --bump LEVEL` are read-only. Do not run
  `gearu release`, push a release tag, or create a GitHub Release unless the
  user explicitly requests it.
- Never move or reuse a release tag. Correct released content with a new version.
- Never publish directly to PyPI, crates.io, or npm from a local checkout.
  Registry publication belongs in the repository's release workflow.
<!-- gearu:agents:end -->
