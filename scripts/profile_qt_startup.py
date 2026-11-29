"""Measure startup of the stock Qt demo through its first root-widget paint."""

from __future__ import annotations

from collections.abc import Callable
from importlib import import_module
import json
from pathlib import Path
import sys
from time import perf_counter


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    startup_started = stage_started = perf_counter()
    stages_ms: dict[str, float] = {}

    def mark(stage: str) -> None:
        nonlocal stage_started
        now = perf_counter()
        stages_ms[stage] = (now - stage_started) * 1000
        stage_started = now

    from PySide6.QtCore import QEvent, QObject, QTimer

    mark("qtcore_import")
    import_module("pyrolyze.compiler")

    mark("compiler_api_import")
    from pyrolyze.pyrolyze_native_pyside6 import create_host, reconcile_window_content

    mark("native_host_import")
    from pyrolyze.runtime import RenderContext, dirtyof

    mark("runtime_import")
    from examples import run_unified_hello_pyside6 as demo

    mark("demo_runner_import")
    component = demo._load_component()
    mark("transform_and_exec")
    host = create_host()
    mark("create_host")
    ctx = RenderContext()
    mark("create_context")

    def reconcile_host() -> None:
        reconcile_window_content(host, ctx.committed_ui())

    def post_flush(callback: Callable[[], None]) -> None:
        def flush() -> None:
            callback()
            reconcile_host()

        QTimer.singleShot(0, flush)

    first_paint: float | None = None

    class PaintWatch(QObject):
        def eventFilter(self, watched: QObject, event: QEvent) -> bool:
            nonlocal first_paint
            if event.type() == QEvent.Type.Paint and first_paint is None:
                first_paint = perf_counter()
                QTimer.singleShot(0, host.app.quit)
            return False

    try:
        ctx.set_flush_poster(post_flush)
        ctx.mount(lambda: component._pyrolyze_meta._func(ctx, dirtyof()))
        mark("lifecycle_mount")
        reconcile_host()
        mark("native_mount")
        watcher = PaintWatch()
        root_widget = host.root_widget
        if root_widget is None:
            raise RuntimeError("Qt demo did not mount a root widget")
        root_widget.installEventFilter(watcher)
        timeout = QTimer()
        timeout.setSingleShot(True)
        timeout.timeout.connect(host.app.quit)
        timeout.start(5000)
        show_started = perf_counter()
        host.exec()
        if first_paint is None:
            raise SystemExit("Qt startup probe timed out before the root widget painted")
        stages_ms["show_to_first_paint"] = (first_paint - show_started) * 1000
        print(json.dumps({
            "qt_platform": host.app.platformName(),
            "python": sys.version.split()[0],
            "first_paint_ms": round((first_paint - startup_started) * 1000, 2),
            "stages_ms": {stage: round(value, 2) for stage, value in stages_ms.items()},
        }))
    finally:
        ctx.close_app_contexts()
        host.close()


if __name__ == "__main__":
    main()
