"""PyRolyze: reactive Python UI components compiled at import time."""

from .bootstrap_compiler_import_hook import apply as _bootstrap_compiler_import_hook

_bootstrap_compiler_import_hook()

from .api import (
    DirectRuntimeMode,
    PYROLYZE_RUNTIME_MODE_ENV,
    TransactionalRuntimeMode,
    active_runtime_mode,
    configure_runtime,
    pyrolyze,
)
from .compiler import (
    CompileArtifact,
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
    "CompileMetadata",
    "CompileWarning",
    "DirectRuntimeMode",
    "HookRecord",
    "PYROLYZE_RUNTIME_MODE_ENV",
    "PyRolyzeCompileError",
    "TransactionalRuntimeMode",
    "TransformFlags",
    "active_runtime_mode",
    "compile_source",
    "compile_source_with_env",
    "configure_runtime",
    "pyrolyze",
]
