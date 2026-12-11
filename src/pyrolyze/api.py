"""Public source-level API: what PyRolyze authors and generated code import."""

from __future__ import annotations

from dataclasses import dataclass, field, replace as dataclass_replace
import inspect
import linecache
from typing import Annotated, Any, Callable, Generic, Iterable, Literal, ParamSpec, Protocol, TypeVar, cast

from compat_sentinel import sentinel
from frozendict import frozendict

from .backends.model import UiInterface

T = TypeVar("T")
P = ParamSpec("P")
R = TypeVar("R")

# This module is the author-facing source contract that examples and transformed
# source import from; it is intentionally separate from runtime implementation.

@dataclass(frozen=True, slots=True)
class KeyedIterable(Generic[T]):
    """Wrapper used by declarative source to signal keyed iteration semantics."""

    items: Iterable[T]
    key: Callable[[T], Any]


@dataclass(frozen=True, slots=True)
class UIElement:
    """Placeholder UI node returned by declarative widget stubs."""

    kind: str
    props: dict[str, Any]
    children: tuple["EmittedNode", ...] = ()
    call_site_id: int | str | None = field(default=None, compare=False)
    slot_id: Any | None = field(default=None, compare=False)


# Retain the annotation name imported by generated UI libraries.
MissingType = sentinel
MISSING = sentinel("MISSING")


class CallFromNonPyrolyzeContext(RuntimeError):
    """Raised when a source-surface ref is called outside component execution."""


class PyrolyzeNotCompiledError(RuntimeError):
    """Raised when ``@pyrolyze`` runs on a function the compiler did not transform.

    The compiler rewrites ``@pyrolyze`` functions while it imports a module,
    so reaching the plain ``pyrolyze`` decorator means the module was not
    transformed. The message names the likely cause.
    """


@dataclass(frozen=True, slots=True)
class ComponentMetadata(Generic[P]):
    """Metadata attached to public component-ref symbols."""

    name: str
    _func: Callable[..., None]
    param_names: tuple[str, ...] = ()
    packed_kwargs: bool = False
    packed_kwarg_param_names: tuple[str, ...] = ()


class ComponentRef(Protocol[P]):
    """Callable typing surface for component refs exposed to user code."""

    _pyrolyze_meta: ComponentMetadata[P]

    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> None: ...


_PYROLYZE_INTRINSIC_CAST = "_pyrolyze_intrinsic_cast"


@dataclass(frozen=True, slots=True)
class PyrolyzeEventParam:
    """Marker attached to event-boundary callback parameters."""


@dataclass(frozen=True, slots=True)
class PyrolyzeSlottedParam:
    """Marker attached to slotted-helper callable annotations."""


class SlotSelector:
    """Base class for immutable runtime mount selector values."""

    __slots__ = ()


@dataclass(frozen=True, slots=True)
class MountSelector(SlotSelector):
    """Immutable selector value naming a mount point for ``mount(...)``."""

    kind: Literal["named", "default", "no_emit"]
    name: str | None
    values: frozendict[str, Any] = field(default_factory=frozendict)

    @classmethod
    def named(cls, name: str) -> "MountSelector":
        return cls(kind="named", name=name)

    @classmethod
    def default_selector(cls) -> "MountSelector":
        return cls(kind="default", name="default")

    @classmethod
    def no_emit_selector(cls) -> "MountSelector":
        return cls(kind="no_emit", name=None)

    def __call__(self, /, **values: Any) -> "MountSelector":
        if self.kind != "named":
            raise TypeError(f"{self.kind} selector does not accept parameters")
        if not values:
            return self
        return MountSelector(kind=self.kind, name=self.name, values=frozendict(values))


@dataclass(frozen=True, slots=True)
class MountKeySelector(SlotSelector):
    """Public selector family used for advertised mount routing."""

    key: object
    values: frozendict[str, Any] = field(default_factory=frozendict)

    def __call__(self, /, **values: Any) -> "MountKeySelector":
        if not values:
            return self
        return MountKeySelector(key=self.key, values=frozendict(values))


@dataclass(frozen=True, slots=True)
class MountDirective:
    """Retained structural mount-selection node emitted by transformed source."""

    selectors: tuple[SlotSelector, ...]
    children: tuple["EmittedNode", ...] = ()
    slot_id: Any | None = field(default=None, compare=False)


@dataclass(frozen=True, slots=True)
class PyrolyzeMountAdvertisementRequest:
    """Plain-call carrier describing one advertised public mount entry."""

    key: object
    selectors: tuple[SlotSelector, ...] = ()
    default: bool = False
    expose: bool = False


@dataclass(frozen=True, slots=True)
class PyrolyzeMountAdvertisement:
    """Committed mount advert published by one slotted advert call site."""

    key: object
    selectors: tuple[SlotSelector, ...] = ()
    default: bool = False
    source_slot_id: Any | None = field(default=None, compare=False)
    surface_owner_id: Any | None = field(default=None, compare=False)
    mount_owner_id: Any | None = field(default=None, compare=False)
    expose: bool = False
    forwarded: bool = False
    sealed: bool = False
    available: bool = True
    terminal_anchor: Any | None = field(default=None, compare=False)


EmittedNode = UIElement | MountDirective | PyrolyzeMountAdvertisement


default = MountSelector.default_selector()
no_emit = MountSelector.no_emit_selector()


def validate_mount_selectors(*selectors: SlotSelector) -> tuple[SlotSelector, ...]:
    """Validate the selector list passed to ``mount(...)``."""

    if not selectors:
        raise ValueError("mount selector list cannot be empty")
    for selector in selectors:
        if not isinstance(selector, SlotSelector):
            raise TypeError("mount selector terms must be SlotSelector values")
    if any(isinstance(selector, MountSelector) and selector.kind == "no_emit" for selector in selectors):
        if len(selectors) != 1:
            raise ValueError("no_emit must be the sole mount selector term")
    return selectors


def pyrolyze_intrinsic_ref(fn: Callable[P, None]) -> ComponentRef[P]:
    setattr(fn, "_pyrolyze_meta", ComponentMetadata(fn.__name__, fn))
    return cast(ComponentRef[P], fn)


def pyrolyze_intrinsic_component_cast(fn: Callable[..., T]) -> Callable[..., T]:
    setattr(fn, _PYROLYZE_INTRINSIC_CAST, True)
    return pyrolyze_intrinsic_ref(fn)


def pyrolyze_intrinsic_slotted_cast(fn: Callable[..., T]) -> Callable[..., T]:
    setattr(fn, _PYROLYZE_INTRINSIC_CAST, True)
    setattr(fn, "_pyrolyze_slotted", True)
    return fn


def _resolve_intrinsic_cast_call(
    func: Any,
    args: tuple[Any, ...],
    kwargs: dict[str, Any],
) -> tuple[Any | None, tuple[Any, ...], dict[str, Any]]:
    current_func = func
    current_args = args
    current_kwargs = dict(kwargs)
    while getattr(current_func, _PYROLYZE_INTRINSIC_CAST, False):
        if not current_args:
            return None, (), current_kwargs
        current_func = current_args[0]
        current_args = tuple(current_args[1:])
    return current_func, current_args, current_kwargs


@pyrolyze_intrinsic_ref
def mount(
    *selectors: SlotSelector,
    runtime: "ContainerCallRuntimeContext" = None,
) -> object:
    validate_mount_selectors(*selectors)
    if runtime is None:
        raise CallFromNonPyrolyzeContext(
            "mount() may only be used inside a transformed @pyrolyze function"
        )
    return runtime.open_directive(*selectors)


@pyrolyze_intrinsic_component_cast
def component(func: Callable[P, R] | None, *args: P.args, **kwargs: P.kwargs) -> R:
    _ = (func, args, kwargs)
    raise CallFromNonPyrolyzeContext(
        "component() may only be used inside a transformed @pyrolyze function"
    )


@pyrolyze_intrinsic_slotted_cast
def slotted(func: Callable[P, R] | None, *args: P.args, **kwargs: P.kwargs) -> R:
    _ = (func, args, kwargs)
    raise CallFromNonPyrolyzeContext(
        "slotted() may only be used inside a transformed @pyrolyze function"
    )


class _AppContextOverrideSpecialForm:
    def __getitem__(self, key_spec: object) -> Callable[..., object]:
        _ = key_spec

        def call(*args: Any, **kwargs: Any) -> object:
            _ = (args, kwargs)
            raise CallFromNonPyrolyzeContext(
                "app_context_override[...] may only be used inside a transformed @pyrolyze function"
            )

        return call


app_context_override = _AppContextOverrideSpecialForm()


def mount_key(key: object) -> MountKeySelector:
    return MountKeySelector(key=key)


def _normalize_mount_advertisement_selectors(
    *selectors: SlotSelector,
) -> tuple[SlotSelector, ...]:
    if not selectors:
        return ()
    return validate_mount_selectors(*selectors)



def keyed(items: Iterable[T], key: Callable[[T], Any]) -> KeyedIterable[T]:
    return KeyedIterable(items=items, key=key)



_PYROLYZE_MARKER = "#@pyrolyze"


def _has_pyrolyze_marker(filename: str) -> bool | None:
    """Whether ``filename`` carries the marker in its first two lines; ``None`` if unreadable."""
    lines = [linecache.getline(filename, line_no) for line_no in (1, 2)]
    if not any(lines):
        return None
    return any(line.strip() == _PYROLYZE_MARKER for line in lines)


def _not_compiled_message(fn: Callable[..., Any]) -> str:
    name = getattr(fn, "__qualname__", None) or getattr(fn, "__name__", None) or repr(fn)
    module_name = getattr(fn, "__module__", None)
    code = getattr(fn, "__code__", None)
    filename = getattr(code, "co_filename", None)
    fn_globals = getattr(fn, "__globals__", None)
    subject = f"@pyrolyze function {name!r}"
    if module_name == "__main__":
        return (
            f"{subject} is defined in the __main__ script, which pyrolyze never transforms: "
            "the compiler only rewrites modules as they are imported. Move the components "
            f"into a module whose first two lines include {_PYROLYZE_MARKER!r} and import it "
            "from the script."
        )
    where = f"module {module_name!r}" + (f" ({filename})" if filename else "")
    if isinstance(fn_globals, dict) and "__pyr_module_id" in fn_globals:
        return (
            f"{subject} in {where} was not rewritten by the compiler. Its module was "
            "transformed, so pyrolyze() was called at run time or on a function the "
            "compiler does not rewrite; apply @pyrolyze as a decorator on a module-level "
            "or class-level function."
        )
    has_marker = None if not filename else _has_pyrolyze_marker(filename)
    if has_marker is False:
        return (
            f"{subject} is in {where}, which the compiler did not transform because it lacks "
            f"the {_PYROLYZE_MARKER!r} marker. Add {_PYROLYZE_MARKER!r} as one of the first two "
            "lines of the module."
        )
    return (
        f"{subject} is in {where}, which was imported without the pyrolyze import hook, so "
        "it was not transformed. Run `import pyrolyze` before importing this module, or "
        "install the hook once per environment with `pyrolyze-import-hook-pth install` "
        "(under pytest the pyrolyze plugin installs it)."
    )


def pyrolyze(fn: Callable[..., T]) -> Callable[..., T]:
    """Mark a reactive component.

    The compiler replaces this decorator when it transforms a ``#@pyrolyze``
    module; reaching this stub means the module was not transformed, and
    :class:`PyrolyzeNotCompiledError` says why.
    """
    raise PyrolyzeNotCompiledError(_not_compiled_message(fn))


def ui_interface(cls: type[T]) -> type[T]:
    manifest = getattr(cls, "UI_INTERFACE", None)
    if isinstance(manifest, UiInterface):
        setattr(cls, "UI_INTERFACE", manifest.bind_owner(cls))
    else:
        setattr(
            cls,
            "UI_INTERFACE",
            UiInterface(
                name=cls.__name__,
                owner=cls,
                entries=frozendict(),
            ),
        )
    return cls


def pyrolyze_slotted(fn: Callable[..., T]) -> Callable[..., T]:
    setattr(fn, "_pyrolyze_slotted", True)
    return fn


@pyrolyze_slotted
def advertise_mount(
    key: object | None = None,
    *selectors: SlotSelector,
    target: SlotSelector | None = None,
    default: bool = False,
    expose: bool = False,
    runtime: "SlotRuntimeContext" = None,
) -> PyrolyzeMountAdvertisementRequest:
    """Advertise a native-local mount, with optional exposure to authored callers."""

    _ = runtime
    if key is None:
        raise TypeError("advertise_mount() requires a key")
    if selectors and target is not None:
        raise TypeError("advertise_mount() received both positional selectors and target")
    resolved_selectors = selectors
    if target is not None:
        resolved_selectors = (target,)
    return PyrolyzeMountAdvertisementRequest(
        key=key,
        selectors=_normalize_mount_advertisement_selectors(*resolved_selectors),
        default=bool(default),
        expose=bool(expose),
    )


def pyrolyze_component_ref(
    meta: ComponentMetadata[P],
) -> Callable[[Callable[P, None]], ComponentRef[P]]:
    def decorate(fn: Callable[P, None]) -> ComponentRef[P]:
        param_names = meta.param_names
        if not param_names:
            signature = inspect.signature(fn)
            param_names = tuple(signature.parameters)
        setattr(fn, "_pyrolyze_meta", dataclass_replace(meta, param_names=param_names))
        return cast(ComponentRef[P], fn)

    return decorate


def call_native(factory: Callable[P, UIElement | None]) -> Callable[P, None]:
    def emit(*args: P.args, **kwargs: P.kwargs) -> None:
        raise CallFromNonPyrolyzeContext(
            "call_native() may only be used inside a transformed @pyrolyze function"
        )

    return cast(Callable[P, None], emit)


type PyrolyzeHandler[**P, T] = Annotated[Callable[P, T], PyrolyzeEventParam()]
type SlotCallable[**P, T] = Annotated[Callable[P, T], PyrolyzeSlottedParam()]


from .hooks import use_app_context, use_effect, use_grip, use_memo, use_mount, use_state, use_unmount
from .runtime.mode import (
    DirectRuntimeMode,
    PYROLYZE_RUNTIME_MODE_ENV,
    TransactionalRuntimeMode,
    active_runtime_mode,
    configure_runtime,
)


__all__ = [
    "CallFromNonPyrolyzeContext",
    "ComponentMetadata",
    "ComponentRef",
    "DirectRuntimeMode",
    "KeyedIterable",
    "MISSING",
    "MissingType",
    "MountDirective",
    "MountKeySelector",
    "MountSelector",
    "PYROLYZE_RUNTIME_MODE_ENV",
    "PyrolyzeHandler",
    "PyrolyzeMountAdvertisement",
    "PyrolyzeMountAdvertisementRequest",
    "PyrolyzeNotCompiledError",
    "SlotCallable",
    "SlotSelector",
    "TransactionalRuntimeMode",
    "UIElement",
    "active_runtime_mode",
    "advertise_mount",
    "app_context_override",
    "call_native",
    "component",
    "configure_runtime",
    "default",
    "keyed",
    "mount",
    "mount_key",
    "no_emit",
    "pyrolyze",
    "pyrolyze_component_ref",
    "pyrolyze_slotted",
    "slotted",
    "ui_interface",
    "use_app_context",
    "use_effect",
    "use_grip",
    "use_memo",
    "use_mount",
    "use_state",
    "use_unmount",
    "validate_mount_selectors",
]
