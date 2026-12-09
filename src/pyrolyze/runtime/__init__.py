"""Supported runtime surface.

``__all__`` lists what generated code, UI libraries, integrations and the
documentation rely on: the names lowered modules import, the render root and
its identity types, the hook runtime-context and slot-call carrier types, app
context keys and stores, the errors the runtime raises to authors, call
wrapping, and tracing. Everything else lives in the ``pyrolyze.runtime.*``
submodules and is internal.
"""

from .app_context import AppContextKey, AppContextStore
from .context import (
    AppContextOverrideStructureError,
    ContainerCallRuntimeContext,
    DuplicateKeyError,
    DuplicateMountAdvertisementError,
    ExternalStoreRef,
    ModuleId,
    ModuleRegistry,
    MountAdvertisementContextError,
    PlainCallRuntimeContext,
    RenderContext,
    SlotId,
    SlotIdPath,
    SlotOwnershipError,
    SlotRuntimeContext,
    UseEffectAsyncRequest,
    UseEffectRequest,
    dirtyof,
    module_registry,
)
from .direct import DirectRenderContext
from .dirt import dm_from_dirty_state
from .mode import (
    DirectRuntimeMode,
    PYROLYZE_RUNTIME_MODE_ENV,
    TransactionalRuntimeMode,
    active_runtime_mode,
    configure_runtime,
    is_direct_mode,
)
from .pyro_call import (
    PyrolyzeComponentWrap,
    PyrolyzeSlottedWrap,
    PyrolyzeWrap,
    ResolvedPyrolyzeCall,
    RuntimeSiteMetadata,
)
from .slot_expr import LiteralFunctionProvider, slot_params, slot_params_dirt
from .trace import (
    TraceChannel,
    TraceRecord,
    TraceSink,
    configure_trace,
    configure_trace_from_env,
    disable_trace,
    emit_trace,
    enable_trace,
    reset_trace,
    trace_enabled,
)

# Not supported surface: ``UseEffectAsyncRequest`` (imported above) stays
# importable here so string annotations naming it resolve against this
# namespace. The V1 reconciler types live in ``pyrolyze.runtime.ui_nodes``.

__all__ = [
    # Imported by compiler-generated modules.
    "LiteralFunctionProvider",
    "SlotId",
    "dirtyof",
    "dm_from_dirty_state",
    "module_registry",
    "slot_params",
    "slot_params_dirt",
    # Render root and identity.
    "DirectRenderContext",
    "DirectRuntimeMode",
    "ModuleId",
    "ModuleRegistry",
    "PYROLYZE_RUNTIME_MODE_ENV",
    "RenderContext",
    "SlotIdPath",
    "TransactionalRuntimeMode",
    "active_runtime_mode",
    "configure_runtime",
    "is_direct_mode",
    # Hook runtime context and slot-call carriers.
    "ContainerCallRuntimeContext",
    "ExternalStoreRef",
    "PlainCallRuntimeContext",
    "SlotRuntimeContext",
    "UseEffectRequest",
    # App context.
    "AppContextKey",
    "AppContextStore",
    # Errors raised to authors.
    "AppContextOverrideStructureError",
    "DuplicateKeyError",
    "DuplicateMountAdvertisementError",
    "MountAdvertisementContextError",
    "SlotOwnershipError",
    # Call wrapping.
    "PyrolyzeComponentWrap",
    "PyrolyzeSlottedWrap",
    "PyrolyzeWrap",
    "ResolvedPyrolyzeCall",
    "RuntimeSiteMetadata",
    # Tracing.
    "TraceChannel",
    "TraceRecord",
    "TraceSink",
    "configure_trace",
    "configure_trace_from_env",
    "disable_trace",
    "emit_trace",
    "enable_trace",
    "reset_trace",
    "trace_enabled",
]
