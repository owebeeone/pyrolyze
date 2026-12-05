from __future__ import annotations

import ast
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass(frozen=True, slots=True)
class HookRecord:
    name: str
    line: int
    column: int
    component: str


@dataclass(slots=True)
class CompileMetadata:
    hooks: list[HookRecord] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class CompileWarning:
    code: str
    message: str
    path: str | None = None
    line: int | None = None
    column: int | None = None
    node_class: str | None = None


@dataclass(frozen=True, slots=True)
class TransformFlags:
    warnings_as_errors: bool = False


@dataclass(frozen=True, slots=True)
class ComponentFactory:
    module_name: str

    def __call__(self, component_name: str, **props: Any) -> dict[str, Any]:
        return {
            "component": component_name,
            "module": self.module_name,
            "props": props,
        }


@dataclass(slots=True)
class CompileArtifact:
    metadata: CompileMetadata
    components: dict[str, Any]
    source_map: dict[str, Any]
    component_factory: Callable[..., Any]
    warnings: list[CompileWarning] = field(default_factory=list)
    transformed_source: str | None = None
    generated_relpath: str | None = None


@dataclass(frozen=True, slots=True)
class ComponentDetection:
    name: str
    node: ast.FunctionDef | ast.AsyncFunctionDef
    hooks: tuple[HookRecord, ...]


@dataclass(frozen=True, slots=True)
class DetectionResult:
    module_name: str
    filename: str
    module_ast: ast.Module
    components: tuple[ComponentDetection, ...]
    diagnostics: tuple[CompileWarning, ...] = ()


@dataclass(frozen=True, slots=True)
class ProvenanceRecord:
    generated_symbol: str
    source_line: int
    source_column: int
    reason: str


@dataclass(frozen=True, slots=True)
class ComponentTransformPlan:
    public_name: str
    generated_private_name: str
    node: ast.FunctionDef | ast.AsyncFunctionDef
    hooks: tuple[HookRecord, ...]
    kind: str
    source_line: int


@dataclass(frozen=True, slots=True)
class ModuleTransformPlan:
    module_name: str
    filename: str
    module_ast: ast.Module
    component_plans: tuple[ComponentTransformPlan, ...]
    diagnostics: tuple[CompileWarning, ...]
    provenance_records: tuple[ProvenanceRecord, ...]


@dataclass(slots=True)
class DebugArtifacts:
    version: int
    module_name: str
    source_filename: str
    generated_relpath: str
    transformed_source: str
    provenance: list[dict[str, Any]]
    source_map: dict[str, Any]
    diagnostics: list[dict[str, Any]]
    compile_artifact: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "module_name": self.module_name,
            "source_filename": self.source_filename,
            "generated_relpath": self.generated_relpath,
            "provenance": self.provenance,
            "source_map": self.source_map,
            "diagnostics": self.diagnostics,
            "compile_artifact": self.compile_artifact,
        }
