"""The same authored window tree exercises both runtimes without a GUI toolkit."""

import pytest

from tests.test_direct_mode import _run_py


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_window_set_reconciles_siblings_and_owned_windows(mode: str) -> None:
    _run_py(
        '''
        from pyrolyze.backends.mountable_engine import MountableEngine
        from pyrolyze.backends.windows import make_window_specs
        from pyrolyze.compiler import load_transformed_namespace
        from pyrolyze.runtime import DirectRenderContext, RenderContext, dirtyof, is_direct_mode

        class TestWindow:
            def __init__(self):
                self.presented = 0
                self.children = []
                self.callback = None
                self.center_changes = []
                self.minimum_widths = []
                self.minimum_heights = []

            def present(self):
                self.presented += 1

            def sync_windows(self, windows):
                self.children = windows

            def sync_content(self, children):
                pass

            def set_title(self, title):
                self.title = title

            def set_width(self, width):
                pass

            def set_height(self, height):
                pass

            def set_min_width(self, width):
                self.minimum_widths.append(width)

            def set_min_height(self, height):
                self.minimum_heights.append(height)

            def set_center(self, center):
                self.center_changes.append(center)

            def set_on_close_requested(self, callback):
                self.callback = callback

        source = """
        from pyrolyze.api import mount, pyrolyze, use_state
        from pyrolyze.windows import Window, WindowRoot, child_windows

        @pyrolyze
        def app(controls):
            inspector_open, set_inspector = use_state(True)
            preview_open, set_preview = use_state(False)
            center, set_center = use_state(True)
            min_width, set_min_width = use_state(320)
            controls["preview"] = set_preview
            controls["center"] = set_center
            controls["min_width"] = set_min_width
            with WindowRoot():
                with Window("Document", min_width=min_width, min_height=200, center=center):
                    with mount(child_windows):
                        if inspector_open:
                            Window("Inspector", on_close_requested=lambda: set_inspector(False))
                if preview_open:
                    Window("Preview")
        """
        import textwrap

        app = load_transformed_namespace(textwrap.dedent(source), module_name="window_scenario")["app"]
        disposed, pending, controls = [], [], {}
        engine = MountableEngine(make_window_specs(TestWindow, str), dispose_mountable=disposed.append)
        direct = is_direct_mode()
        if direct:
            ctx = DirectRenderContext(engine=engine)
            ctx.set_flush_poster(pending.append)
            node = ctx.mount(app, controls)
        else:
            ctx = RenderContext()
            ctx.set_flush_poster(pending.append)
            ctx.mount(lambda: app._pyrolyze_meta._func(ctx, dirtyof(), controls))
            node = engine.mount(ctx.committed_ui()[0])

        def flush():
            while pending:
                pending.pop(0)()
            if not direct:
                engine.update(node, ctx.committed_ui()[0])

        windows = node.mountable
        document, = windows.windows
        inspector, = document.children
        assert inspector.title == "Inspector"
        assert document.presented == 0
        assert document.center_changes == [True]
        assert document.minimum_widths == [320] and document.minimum_heights == [200]
        windows.show()
        assert document.presented == 1
        controls["preview"](True)
        flush()
        assert windows.windows[0] is document
        assert [(window.title, window.presented) for window in windows.windows] == [
            ("Document", 1), ("Preview", 1),
        ]
        assert document.center_changes == [True]
        controls["center"](False)
        flush()
        controls["center"](True)
        flush()
        assert document.center_changes == [True, False, True]
        controls["min_width"](0)
        flush()
        assert document.minimum_widths == [320, 0] and document.minimum_heights == [200]
        inspector.callback()
        assert document.children == [inspector]
        flush()
        assert document.children == []
        assert inspector in disposed
        assert document not in disposed
        ctx.unmount()
        if not direct:
            engine.unmount(node)
        ''',
        env_overrides={"PYROLYZE_RUNTIME_MODE": mode},
    )


@pytest.mark.parametrize("mode", ["transactional", "direct"])
def test_window_icon_mounts_changes_and_leaves_with_its_node(mode: str) -> None:
    _run_py(
        '''
        import textwrap
        from pyrolyze.backends.mountable_engine import MountableEngine
        from pyrolyze.backends.windows import WINDOW_KIND, make_window_specs
        from pyrolyze.compiler import load_transformed_namespace
        from pyrolyze.runtime import DirectRenderContext, RenderContext, dirtyof, is_direct_mode

        class PlainWindow:
            def present(self): pass
            def sync_windows(self, windows): pass
            def sync_content(self, children): pass
            def __getattr__(self, name):
                if name.startswith("set_"):
                    return lambda value: None
                raise AttributeError(name)

        class IconWindow(PlainWindow):
            icons = ()
            def sync_icon(self, icons):
                self.mounted = icons
                self.icons = [icon.images for icon in icons]
            def detach_icon(self, icon):
                if icon in self.mounted:
                    self.sync_icon([])

        # A toolkit without window icons simply has no such mount point.
        assert "icon" not in make_window_specs(PlainWindow, str)[WINDOW_KIND].mount_points

        source = """
        from pathlib import Path
        from pyrolyze.api import mount, pyrolyze, use_state
        from pyrolyze.windows import Window, WindowIcon, WindowRoot, window_icon

        @pyrolyze
        def app(controls):
            images, set_images = use_state((Path("a.png"), "b.png"))
            controls["images"] = set_images
            with WindowRoot():
                with Window("Document"):
                    if images:
                        with mount(window_icon):
                            WindowIcon(images)
        """
        app = load_transformed_namespace(textwrap.dedent(source), module_name="icon_scenario")["app"]
        pending, controls = [], {}
        engine = MountableEngine(make_window_specs(IconWindow, str))
        direct = is_direct_mode()
        if direct:
            ctx = DirectRenderContext(engine=engine)
            ctx.set_flush_poster(pending.append)
            node = ctx.mount(app, controls)
        else:
            ctx = RenderContext()
            ctx.set_flush_poster(pending.append)
            ctx.mount(lambda: app._pyrolyze_meta._func(ctx, dirtyof(), controls))
            node = engine.mount(ctx.committed_ui()[0])

        def flush():
            while pending:
                pending.pop(0)()
            if not direct:
                engine.update(node, ctx.committed_ui()[0])

        window, = node.mountable.windows
        assert window.icons == [("a.png", "b.png")]
        controls["images"](("c.png",))
        flush()
        assert node.mountable.windows == (window,) and window.icons == [("c.png",)]
        controls["images"](())
        flush()
        assert window.icons == []
        controls["images"](("d.png",))
        flush()
        assert window.icons == [("d.png",)]
        ctx.unmount()
        if not direct:
            engine.unmount(node)
        ''',
        env_overrides={"PYROLYZE_RUNTIME_MODE": mode},
    )
