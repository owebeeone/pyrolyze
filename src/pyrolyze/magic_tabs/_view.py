#@pyrolyze
"""Authoring surface for an adapter-composed workbench."""

from pyrolyze.api import ComponentRef, keyed, mount, mount_key, pyrolyze, use_effect, use_grip

from ._workbench import Arrangement, Workbench

workbench_icon = mount_key("workbench.icon")


@pyrolyze
def WorkbenchView(workbench: Workbench, surface: ComponentRef[[Workbench, Arrangement]],
                  icon: ComponentRef[[]] | None = None) -> None:
    """Render a stable logical component for each tab in the supplied surface.

    The surface exposes each tab's current mount, in a docked pane or an
    app-owned floating window. Moving the mount preserves the authored view.

    ``icon`` renders a ``WindowIcon`` in the window. The surface must then
    advertise ``workbench_icon`` with ``window_icon`` as its target.
    """
    for attachment in keyed((workbench,), key=lambda item: item):
        _AttachedWorkbench(attachment, surface, icon)


@pyrolyze
def FloatingOutlet(workbench: Workbench) -> None:
    """Register availability in the app's mounted child-window outlet.

    Compose floating windows beside this registration. Keep the outlet
    available until its floating tabs have re-docked or closed.
    """
    use_effect(workbench.register_outlet, deps=(workbench,))


@pyrolyze
def _AttachedWorkbench(workbench: Workbench, surface: ComponentRef[[Workbench, Arrangement]],
                       icon: ComponentRef[[]] | None) -> None:
    arrangement = use_grip(workbench._presentation_ref())
    use_effect(workbench._attach_view, deps=(workbench,))
    use_effect(lambda: workbench._after_render(arrangement.revision), deps=(workbench, arrangement.revision))
    with surface(workbench, arrangement):
        if icon is not None:
            with mount(workbench_icon):
                icon()
        for tab in keyed(arrangement.tabs, key=lambda tab: tab.id):
            binding = workbench._binding(tab.id)
            content: ComponentRef[[object]] = binding.content
            with mount(mount_key(tab.mount_name)):
                content(binding.context)
