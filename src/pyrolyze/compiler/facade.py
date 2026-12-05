from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from typing import Any

from .artifacts import (
    CompileArtifact,
    CompileMetadata,
    CompileWarning,
    ComponentFactory,
    ModuleTransformPlan,
    TransformFlags,
)
from .debug import build_debug_artifacts, dump_dir, write_debug_artifacts
from .diagnostics import PyRolyzeCompileError
from .kernel_loader import load_ast_kernel


def analyze_source(
    source: str,
    *,
    module_name: str,
    filename: str | None = None,
    flags: TransformFlags | None = None,
) -> ModuleTransformPlan:
    flags = flags or TransformFlags()
    kernel = load_ast_kernel()
    with _source_location(filename or module_name):
        module_ast = kernel.parse_module(source, module_name=module_name, filename=filename)
        detection = kernel.detect_module(module_ast, module_name=module_name, filename=filename)
        plan = kernel.build_transform_plan(detection, module_name=module_name)
        kernel.validate_plan(plan)
        _raise_warnings_as_errors(plan.diagnostics, path=filename or module_name, flags=flags)
    return plan


def lower_plan_to_ast(
    plan: ModuleTransformPlan,
    *,
    filename: str | None = None,
) -> Any:
    kernel = load_ast_kernel()
    with _source_location(filename or plan.filename):
        module_ast = kernel.lower_module_plan(plan)
        kernel.validate_module_ast(module_ast, module_name=plan.module_name)
        kernel.validate_provenance(plan, module_ast)
    return module_ast


def emit_transformed_source(
    source: str,
    *,
    module_name: str,
    filename: str | None = None,
    flags: TransformFlags | None = None,
) -> str:
    plan = analyze_source(source, module_name=module_name, filename=filename, flags=flags)
    module_ast = lower_plan_to_ast(plan, filename=filename)
    return load_ast_kernel().emit_source(module_ast)


def build_debug_artifacts_for_source(
    source: str,
    *,
    module_name: str,
    filename: str | None = None,
    flags: TransformFlags | None = None,
) -> Any:
    plan = analyze_source(source, module_name=module_name, filename=filename, flags=flags)
    transformed_source = emit_transformed_source(source, module_name=module_name, filename=filename, flags=flags)
    return build_debug_artifacts(plan, transformed_source)


def load_transformed_namespace(
    source: str,
    *,
    module_name: str,
    filename: str | None = None,
    globals_dict: dict[str, object] | None = None,
    flags: TransformFlags | None = None,
) -> dict[str, object]:
    plan = analyze_source(source, module_name=module_name, filename=filename, flags=flags)
    module_ast = lower_plan_to_ast(plan, filename=filename)
    namespace: dict[str, object] = {} if globals_dict is None else dict(globals_dict)
    namespace.setdefault("__name__", module_name)
    namespace.setdefault("__file__", filename or plan.filename)
    namespace.setdefault("__package__", module_name.rpartition(".")[0])
    load_ast_kernel().exec_module_ast(
        module_ast,
        filename=filename or plan.filename,
        namespace=namespace,
    )
    return namespace


def compile_source(
    source: str,
    *,
    module_name: str,
    filename: str | None = None,
    flags: TransformFlags | None = None,
) -> CompileArtifact:
    """Compile ``source`` into a reactive artifact.

    Every :class:`PyRolyzeCompileError` raised while analysing or lowering the
    module propagates to the caller with the source path and line; nothing is
    swallowed and there is no untransformed fallback.
    """
    flags = flags or TransformFlags()
    plan = analyze_source(source, module_name=module_name, filename=filename, flags=flags)
    artifact = _compile_artifact_from_plan(plan)
    transformed_source = emit_transformed_source(source, module_name=module_name, filename=filename, flags=flags)
    debug_artifacts = build_debug_artifacts(plan, transformed_source)
    artifact.source_map = debug_artifacts.source_map
    artifact.transformed_source = debug_artifacts.transformed_source
    artifact.generated_relpath = debug_artifacts.generated_relpath
    _maybe_dump_debug_artifacts(debug_artifacts, compile_artifact=artifact)
    return artifact


def compile_source_with_env(
    source: str,
    *,
    module_name: str,
    filename: str | None = None,
    flags: TransformFlags | None = None,
) -> CompileArtifact:
    """Compile ``source`` for the import hook; same contract as :func:`compile_source`."""
    return compile_source(
        source,
        module_name=module_name,
        filename=filename,
        flags=flags,
    )


def _compile_artifact_from_plan(
    plan: ModuleTransformPlan,
) -> CompileArtifact:
    component_records = {
        component.public_name: {
            "name": component.public_name,
            "kind": component.kind,
            "source_line": component.source_line,
            "generated_symbol": component.generated_private_name,
        }
        for component in plan.component_plans
    }
    init_components = [
        {
            "name": component.public_name,
            "kind": component.kind,
            "mount_ops": [
                "create_widgets",
                "bind_static_props",
                "create_anchors",
            ],
        }
        for component in plan.component_plans
    ]
    blocks: list[dict[str, str]] = []
    if any(component.has_if for component in plan.component_plans):
        blocks.append({"type": "SwitchBlock", "strategy": "branch_mount_patch_unmount"})
    if any(component.has_for for component in plan.component_plans):
        blocks.append({"type": "ForBlock", "reconcile": "keyed"})

    metadata = CompileMetadata(
        hooks=[hook for component in plan.component_plans for hook in component.hooks]
    )
    return CompileArtifact(
        metadata=metadata,
        init_ir={"kind": "InitGraph", "components": init_components},
        update_ir={"kind": "UpdateGraph", "blocks": blocks},
        components=component_records,
        source_map={
            "module_name": plan.module_name,
            "version": 1,
            "mappings": [
                {
                    "component": component.public_name,
                    "source_line": component.source_line,
                    "generated_symbol": component.generated_private_name,
                }
                for component in plan.component_plans
            ],
        },
        component_factory=ComponentFactory(module_name=plan.module_name),
        warnings=list(plan.diagnostics),
        non_reactive=False,
    )


def _maybe_dump_debug_artifacts(debug_artifacts: Any, *, compile_artifact: CompileArtifact) -> None:
    out_dir = dump_dir()
    if out_dir is None:
        return
    debug_artifacts.compile_artifact = _artifact_to_json_safe(compile_artifact)
    write_debug_artifacts(debug_artifacts, out_dir=out_dir, module_name=debug_artifacts.module_name)


def _artifact_to_json_safe(artifact: CompileArtifact) -> dict[str, Any]:
    return {
        "metadata": {
            "hooks": [asdict(hook) for hook in artifact.metadata.hooks],
        },
        "init_ir": artifact.init_ir,
        "update_ir": artifact.update_ir,
        "components": artifact.components,
        "source_map": artifact.source_map,
        "component_factory": (
            {
                "module_name": artifact.component_factory.module_name,
                "mode": artifact.component_factory.mode,
            }
            if isinstance(artifact.component_factory, ComponentFactory)
            else None
        ),
        "warnings": [asdict(warning) for warning in artifact.warnings],
        "non_reactive": artifact.non_reactive,
        "generated_relpath": artifact.generated_relpath,
    }


def _raise_warnings_as_errors(
    warnings: tuple[CompileWarning, ...],
    *,
    path: str,
    flags: TransformFlags,
) -> None:
    if not flags.warnings_as_errors or not warnings:
        return

    warning = warnings[0]
    raise PyRolyzeCompileError(
        f"Warning treated as error: {warning.message}",
        code=warning.code.replace("PYR-W", "PYR-E", 1),
        path=warning.path or path,
        line=warning.line,
        column=warning.column,
        node_class=warning.node_class,
        suggested_fix="fix_warning_or_disable_warnings_as_errors",
    )


@contextmanager
def _source_location(path: str) -> Iterator[None]:
    """Attribute every compile error raised inside the block to ``path``.

    Kernel stages build errors from AST nodes and know the line but not always
    the file (some record a module or component name instead).
    """
    try:
        yield
    except PyRolyzeCompileError as exc:
        exc.path = path
        raise
