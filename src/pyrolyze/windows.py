#@pyrolyze
"""Author top-level and owned windows with a shared PyRolyze API."""

from collections.abc import Callable, Sequence
from os import PathLike, fspath

from pyrolyze.api import MISSING, UIElement, MissingType, MountSelector, call_native, pyrolyze
from pyrolyze.backends.windows import (
    CHILD_WINDOWS_MOUNT, WINDOW_ICON_KIND, WINDOW_ICON_MOUNT, WINDOW_KIND, WINDOW_ROOT_KIND,
)

child_windows = MountSelector.named(CHILD_WINDOWS_MOUNT)
window_icon = MountSelector.named(WINDOW_ICON_MOUNT)


@pyrolyze
def WindowRoot() -> None:
    """Own the application's top-level windows."""
    call_native(UIElement)(kind=WINDOW_ROOT_KIND, props={})


@pyrolyze
def WindowIcon(images: Sequence[str | PathLike[str]]) -> None:
    """Give a window its icon. Use it inside ``mount(window_icon)``.

    ``images`` are files of one picture at different sizes. PNG works with
    every toolkit. Owned windows show the icon of their owner unless they
    mount their own. macOS has no window icons, so there it sets the
    application's Dock icon.
    """
    call_native(UIElement)(kind=WINDOW_ICON_KIND, props={"images": tuple(fspath(path) for path in images)})


@pyrolyze
def Window(
    title: str,
    *,
    width: int = 480,
    height: int = 320,
    min_width: int | MissingType = MISSING,
    min_height: int | MissingType = MISSING,
    center: bool = False,
    on_close_requested: Callable[[], None] | None = None,
    on_mount: Callable[[object], None] | None = None,
    on_unmount: Callable[[object], None] | None = None,
) -> None:
    """Render a window with optional state-driven close handling.

    A close request calls the supplied action and keeps the window open.
    Remove the window from the rendered tree to approve closing. Omitting
    the action enables immediate native close. Use ``mount(child_windows)``
    for owned windows, ``mount(window_icon)`` for a ``WindowIcon`` and the
    default mount for the content widget.

    Set ``center=True`` to center the window on presentation. Changing it
    from false to true centers an existing window again.
    ``min_width`` and ``min_height`` constrain the content size. Set either
    to zero to clear the corresponding authored limit.
    """
    call_native(UIElement)(kind=WINDOW_KIND, props={
        "title": title,
        "min_width": max(0, min_width) if min_width is not MISSING else MISSING,
        "min_height": max(0, min_height) if min_height is not MISSING else MISSING,
        "width": width,
        "height": height,
        "center": center,
        "on_close_requested": on_close_requested,
        "on_mount": on_mount,
        "on_unmount": on_unmount,
    })
