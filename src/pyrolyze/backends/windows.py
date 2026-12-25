"""Shared window mount specifications for native adapters."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol

from frozendict import frozendict

from .model import (
    AccessorKind,
    ChildPolicy,
    MountPointSpec,
    PropMode,
    TypeRef,
    UiLifecycleSpec,
    UiParamSpec,
    UiPropSpec,
    UiWidgetSpec,
)

WINDOW_ROOT_KIND = "window_root"
WINDOW_KIND = "managed_window"
CHILD_WINDOWS_MOUNT = "child_windows"
WINDOW_ICON_KIND = "window_icon"
WINDOW_ICON_MOUNT = "icon"


class PresentableWindow(Protocol):
    def present(self) -> None: ...


@dataclass(frozen=True, eq=False)
class WindowIconImages:
    """Mounted window icon: the same picture as image files of different sizes."""

    images: tuple[str, ...]


@dataclass(slots=True)
class WindowSet:
    """Mountable application root with no screen representation of its own."""

    windows: tuple[PresentableWindow, ...] = field(default=(), init=False)
    _shown: bool = field(default=False, init=False)

    def show(self) -> None:
        if self._shown:
            return
        self._shown = True
        for window in self.windows:
            window.present()

    def sync_windows(self, windows: Sequence[PresentableWindow]) -> None:
        # The engine disposes removed windows after updating the mount.
        previous = {id(window) for window in self.windows}
        self.windows = tuple(windows)
        if self._shown:
            for window in self.windows:
                if id(window) not in previous:
                    window.present()


def _type_ref(native_type: type) -> TypeRef:
    return TypeRef(f"{native_type.__module__}.{native_type.__qualname__}", native_type)


def make_window_specs(
    window_type: type,
    content_type: type | TypeRef,
    *,
    constructor_params: Mapping[str, UiParamSpec] | None = None,
) -> dict[str, UiWidgetSpec]:
    """Register one application root and one window type for a native engine.

    A window type with ``sync_icon`` and ``detach_icon`` methods also gets the
    icon mount point. They receive the mounted ``WindowIconImages``.
    """
    window_ref = _type_ref(window_type)
    content_ref = content_type if isinstance(content_type, TypeRef) else _type_ref(content_type)
    window_mount = MountPointSpec(
        name=CHILD_WINDOWS_MOUNT,
        accepted_produced_type=window_ref,
        sync_method_name="sync_windows",
    )
    content_mount = MountPointSpec(
        name="content",
        accepted_produced_type=content_ref,
        max_children=1,
        sync_method_name="sync_content",
        detach_method_name="detach_content",
    )
    mount_points = {"content": content_mount, CHILD_WINDOWS_MOUNT: window_mount}
    if hasattr(window_type, "sync_icon"):
        mount_points[WINDOW_ICON_MOUNT] = MountPointSpec(
            name=WINDOW_ICON_MOUNT,
            accepted_produced_type=_type_ref(WindowIconImages),
            max_children=1,
            sync_method_name="sync_icon",
            detach_method_name="detach_icon",
        )
    return {
        WINDOW_ICON_KIND: UiWidgetSpec(
            kind=WINDOW_ICON_KIND,
            mounted_type_name=_type_ref(WindowIconImages).expr,
            # Changed images replace the node, which the window then syncs.
            constructor_params=frozendict({"images": UiParamSpec("images", None)}),
            props=frozendict(),
            methods=frozendict(),
            child_policy=ChildPolicy.NONE,
        ),
        WINDOW_ROOT_KIND: UiWidgetSpec(
            kind=WINDOW_ROOT_KIND,
            mounted_type_name=_type_ref(WindowSet).expr,
            constructor_params=frozendict(),
            props=frozendict(),
            methods=frozendict(),
            child_policy=ChildPolicy.ORDERED,
            mount_points=frozendict({CHILD_WINDOWS_MOUNT: window_mount}),
            default_child_mount_point_name=CHILD_WINDOWS_MOUNT,
            default_attach_mount_point_names=(CHILD_WINDOWS_MOUNT,),
        ),
        WINDOW_KIND: UiWidgetSpec(
            kind=WINDOW_KIND,
            mounted_type_name=window_ref.expr,
            constructor_params=frozendict(constructor_params or {}),
            props=frozendict({
                name: UiPropSpec(
                    name, None, PropMode.CREATE_UPDATE,
                    setter_kind=AccessorKind.METHOD, setter_name=f"set_{name}",
                )
                for name in ("title", "min_width", "min_height", "width", "height", "center", "on_close_requested")
            }),
            methods=frozendict(),
            child_policy=ChildPolicy.ORDERED,
            mount_points=frozendict(mount_points),
            default_child_mount_point_name="content",
            default_attach_mount_point_names=("content",),
            lifecycle=UiLifecycleSpec(),
        ),
    }
