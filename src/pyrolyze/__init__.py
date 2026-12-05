"""PyRolyze: reactive Python UI components compiled at import time."""

from .bootstrap_compiler_import_hook import apply as _bootstrap_compiler_import_hook

_bootstrap_compiler_import_hook()

from .api import pyrolyze
from .compiler import (
    CompileArtifact,
    ComponentFactory,
    CompileMetadata,
    CompileWarning,
    HookRecord,
    PyRolyzeCompileError,
    TransformFlags,
    compile_source,
    compile_source_with_env,
)

__all__ = [
    "CompileArtifact",
    "ComponentFactory",
    "CompileMetadata",
    "CompileWarning",
    "HookRecord",
    "PyRolyzeCompileError",
    "TransformFlags",
    "compile_source",
    "compile_source_with_env",
    "pyrolyze",
]
