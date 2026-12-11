#@pyrolyze
"""Author top-level and owned windows with a shared PyRolyze API."""

from collections.abc import Callable

from pyrolyze.api import UIElement, MountSelector, call_native, pyrolyze
from pyrolyze.backends.windows import CHILD_WINDOWS_MOUNT, WINDOW_KIND, WINDOW_ROOT_KIND

child_windows = MountSelector.named(CHILD_WINDOWS_MOUNT)


@pyrolyze
def WindowRoot() -> None:
    """Own the application's top-level windows."""
    call_native(UIElement)(kind=WINDOW_ROOT_KIND, props={})


@pyrolyze
def Window(
    title: str,
    *,
    width: int = 480,
    height: int = 320,
    center: bool = False,
    on_close_requested: Callable[[], None] | None = None,
    on_mount: Callable[[object], None] | None = None,
    on_unmount: Callable[[object], None] | None = None,
) -> None:
    """Render a window with optional state-driven close handling.

    A close request calls the supplied action and keeps the window open.
    Remove the window from the rendered tree to approve closing. Omitting
    the action enables immediate native close. Use ``mount(child_windows)``
    for owned windows and the default mount for the content widget.

    Set ``center=True`` to center the window on presentation. Changing it
    from false to true centers an existing window again.
    """
    call_native(UIElement)(kind=WINDOW_KIND, props={
        "title": title,
        "width": width,
        "height": height,
        "center": center,
        "on_close_requested": on_close_requested,
        "on_mount": on_mount,
        "on_unmount": on_unmount,
    })
