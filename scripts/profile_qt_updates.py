"""Measure Qt update latency for small and large UI changes.

The workload is a square grid of cells in a scroll area. Each case is timed
from the state change to the end of the Qt event pass that repainted the
window. Three variants build the same widget tree:

- ``state``: PyRolyze components holding values with ``use_state``.
- ``grip``: PyRolyze components reading values with ``use_grip``.
- ``raw``: hand-written PySide6 that mutates the widgets directly.

The cases are ``small`` (one cell's value), ``values`` (every cell's value)
and a swap of every cell between the grid widgets and form widgets.

Run one variant and size, or pass ``--all`` to run every combination in fresh
processes and print a Markdown table.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
import json
import statistics
import subprocess
import sys
from time import perf_counter
from typing import Any

from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QWidget,
)
from shiboken6 import getCppPointer

VARIANTS = ("raw", "state", "grip")
CASES = ("small", "values", "swap_to_form", "swap_to_grid")
SETTLE_TIMEOUT_S = 2.0
# A child layout request can post a further window repaint one pass later, so
# the loop counts as quiet only after this many passes without window activity.
QUIET_PASSES = 3

COMPONENT_SOURCE = '''
from pyrolyze.api import keyed, mount, pyrolyze, use_state
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
GRIP_IMPORT

PROBE = {"runs": 0, "setters": {}, "grips": None, "grip_ctx": None}


@pyrolyze
def state_cell(row: int, col: int, generation: int) -> None:
    count, set_count = use_state(0)
    PROBE["runs"] += 1
    PROBE["setters"][(row, col)] = set_count
    with Qt.CQFrame():
        with Qt.CQHBoxLayout():
            Qt.CQLabel(f"{generation}:{count}")
            Qt.CQPushButton("+", on_clicked=lambda: set_count(lambda n: n + 1))


@pyrolyze
def grip_cell(row: int, col: int) -> None:
    value = use_grip(PROBE["grips"][(row, col)], PROBE["grip_ctx"])
    PROBE["runs"] += 1
    with Qt.CQFrame():
        with Qt.CQHBoxLayout():
            Qt.CQLabel(f"{value}")
            Qt.CQPushButton("+")


@pyrolyze
def form_cell(row: int, col: int) -> None:
    PROBE["runs"] += 1
    with Qt.CQFrame():
        with Qt.CQHBoxLayout():
            Qt.CQCheckBox(f"r{row}")
            Qt.CQLineEdit(f"c{col}")


@pyrolyze
def app(size: int, from_grip: bool) -> None:
    generation, set_generation = use_state(0)
    form, set_form = use_state(False)
    PROBE["runs"] += 1
    PROBE["set_generation"] = set_generation
    PROBE["set_form"] = set_form
    with Qt.CQMainWindow(windowTitle="PyRolyze update latency", minimumWidth=900, minimumHeight=600):
        with Qt.CQScrollArea(widgetResizable=True):
            with Qt.CQWidget():
                with Qt.CQGridLayout():
                    for row in keyed(range(size), key=lambda value: value):
                        for col in keyed(range(size), key=lambda value: value):
                            with mount(Qt.mounts.widget(row=row, column=col, rowSpan=1, columnSpan=1)):
                                if form:
                                    form_cell(row, col)
                                elif from_grip:
                                    grip_cell(row, col)
                                else:
                                    state_cell(row, col, generation)
'''


class ActivityWatch(QObject):
    """Counts repaint and layout requests delivered to the top-level window."""

    def __init__(self) -> None:
        super().__init__()
        self.count = 0

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() in (QEvent.Type.UpdateRequest, QEvent.Type.LayoutRequest):
            self.count += 1
        return False


class Bench:
    """One mounted variant: triggers for each case and its timing hooks."""

    window: QWidget
    python_ms: dict[str, float]

    def __init__(self, size: int) -> None:
        self.size = size
        self.python_ms = {}
        self.tick = 0

    def pending(self) -> bool:
        return False

    def runs(self) -> int | None:
        return None

    def reset_runs(self) -> None:
        return None

    def close(self) -> None:
        self.window.close()


class RawBench(Bench):
    def __init__(self, size: int) -> None:
        super().__init__(size)
        self.window = QMainWindow()
        self.window.setWindowTitle("Raw PySide6 update latency")
        self.window.setMinimumSize(900, 600)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.window.setCentralWidget(self.scroll)
        self.labels: dict[tuple[int, int], QLabel] = {}
        self.form = False
        self._build()
        self.window.show()

    def _build(self) -> None:
        content = QWidget()
        grid = QGridLayout(content)
        self.labels.clear()
        for row in range(self.size):
            for col in range(self.size):
                frame = QFrame()
                box = QHBoxLayout(frame)
                if self.form:
                    box.addWidget(QCheckBox(f"r{row}"))
                    box.addWidget(QLineEdit(f"c{col}"))
                else:
                    label = QLabel("0:0")
                    self.labels[(row, col)] = label
                    box.addWidget(label)
                    box.addWidget(QPushButton("+"))
                grid.addWidget(frame, row, col, 1, 1)
        self.scroll.setWidget(content)

    def _timed(self, mutate: Callable[[], None]) -> None:
        started = perf_counter()
        mutate()
        self.python_ms["mutate"] = (perf_counter() - started) * 1000

    def small(self, cell: tuple[int, int]) -> None:
        self.tick += 1
        self._timed(lambda: self.labels[cell].setText(f"0:{self.tick}"))

    def values(self) -> None:
        self.tick += 1

        def mutate() -> None:
            for label in self.labels.values():
                label.setText(f"{self.tick}:0")

        self._timed(mutate)

    def swap(self) -> None:
        self.form = not self.form
        self._timed(self._build)


class PyrolyzeBench(Bench):
    def __init__(self, size: int, *, from_grip: bool) -> None:
        super().__init__(size)
        import pyrolyze  # noqa: F401  (enables the import hook)
        from pyrolyze.compiler import load_transformed_namespace
        from pyrolyze_qt6.native_host import mount_root

        # The compiler recognises use_grip by its import, so the state variant
        # gets a stand-in and runs without grip-pyrolyze installed.
        grip_import = "from grip_pyrolyze import use_grip" if from_grip else "use_grip = None"
        source = COMPONENT_SOURCE.replace("GRIP_IMPORT", grip_import)
        namespace = load_transformed_namespace(source, module_name="profile_qt_updates_ui")
        self.probe: dict[str, Any] = namespace["PROBE"]
        self.from_grip = from_grip
        self.posted = 0
        self.flushed = 0
        self.grok: Any = None
        if from_grip:
            self._install_grips()
        self.root = mount_root(namespace["app"], size, from_grip)
        self.root.context.set_flush_poster(self._post_flush)
        self.root.host.show()
        window = self.root.widget
        if window is None:
            raise RuntimeError("the benchmark component did not mount a root widget")
        self.window = window

    def _install_grips(self) -> None:
        from grip_core import Grok, create_multi_atom_value_tap
        from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip

        cells = [(row, col) for row in range(self.size) for col in range(self.size)]
        grips = {cell: define_grip(f"UpdateLatency.Cell.{cell[0]}.{cell[1]}", 0) for cell in cells}
        self.tap = create_multi_atom_value_tap({grip: 0 for grip in grips.values()})
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.grok.main_home_context.register_tap(self.tap)
        self.probe.update(grips=grips, grip_ctx=self.grok.main_presentation_context)

    def _post_flush(self, flush: Callable[[], None]) -> None:
        """Mirror ``QtRoot.post_flush`` with the two stages timed."""
        self.posted += 1

        def run() -> None:
            started = perf_counter()
            flush()
            rendered = perf_counter()
            self.root.reconcile()
            reconciled = perf_counter()
            self.python_ms["rerun"] = self.python_ms.get("rerun", 0.0) + (rendered - started) * 1000
            self.python_ms["reconcile"] = self.python_ms.get("reconcile", 0.0) + (reconciled - rendered) * 1000
            self.flushed += 1

        self.root.poster.post(run)

    def pending(self) -> bool:
        return self.flushed < self.posted

    def runs(self) -> int | None:
        return int(self.probe["runs"])

    def reset_runs(self) -> None:
        self.probe["runs"] = 0

    def small(self, cell: tuple[int, int]) -> None:
        self.tick += 1
        if self.from_grip:
            self.tap.set(self.probe["grips"][cell], self.tick)
        else:
            self.probe["setters"][cell](self.tick)

    def values(self) -> None:
        self.tick += 1
        if self.from_grip:
            for grip in self.probe["grips"].values():
                self.tap.set(grip, self.tick)
        else:
            self.probe["set_generation"](self.tick)

    def swap(self) -> None:
        self.probe["set_form"](lambda current: not current)

    def close(self) -> None:
        self.root.close()
        if self.grok is not None:
            self.grok.close()


def settle(app: QApplication, bench: Bench, watch: ActivityWatch) -> float | None:
    """Pump events until the pending change has repainted and the loop is quiet.

    Returns the end time of the last event pass that delivered a repaint or
    layout request to the window after the change was applied, or ``None`` when
    no such request arrived before the timeout.
    """
    deadline = perf_counter() + SETTLE_TIMEOUT_S
    painted_at: float | None = None
    quiet = 0
    while True:
        before = watch.count
        was_pending = bench.pending()
        app.processEvents()
        now = perf_counter()
        if was_pending:
            deadline = now + SETTLE_TIMEOUT_S  # The timeout covers Qt only.
        if bench.pending():
            continue
        if watch.count != before:
            painted_at = now
            quiet = 0
            continue
        quiet += 1
        if (painted_at is not None and quiet >= QUIET_PASSES) or now > deadline:
            return painted_at


def widget_pointers(window: QWidget) -> set[int]:
    return {getCppPointer(widget)[0] for widget in window.findChildren(QWidget)}


def run_case(app: QApplication, bench: Bench, watch: ActivityWatch, trigger: Callable[[], None]) -> dict[str, Any]:
    before = widget_pointers(bench.window)
    bench.python_ms = {}
    bench.reset_runs()
    started = perf_counter()
    trigger()
    painted_at = settle(app, bench, watch)
    if painted_at is None:
        raise SystemExit("the window did not repaint after the change")
    total_ms = (painted_at - started) * 1000
    after = widget_pointers(bench.window)
    return {
        "total_ms": total_ms,
        "qt_ms": total_ms - sum(bench.python_ms.values()),
        **bench.python_ms,
        "runs": bench.runs(),
        "created": len(after - before),
        "destroyed": len(before - after),
    }


def summarize(samples: list[dict[str, Any]]) -> dict[str, Any]:
    summary: dict[str, Any] = {"samples": len(samples)}
    for key in samples[0]:
        values = [sample[key] for sample in samples]
        if values[0] is None:
            continue
        median = statistics.median(values)
        summary[key] = round(median, 3) if key.endswith("_ms") or key in ("rerun", "reconcile", "mutate") else median
    totals = sorted(sample["total_ms"] for sample in samples)
    summary["total_min_ms"] = round(totals[0], 3)
    summary["total_max_ms"] = round(totals[-1], 3)
    return summary


def run_one(variant: str, size: int, reps: int) -> dict[str, Any]:
    app = QApplication.instance() or QApplication(sys.argv[:1])
    mount_started = perf_counter()
    bench: Bench = RawBench(size) if variant == "raw" else PyrolyzeBench(size, from_grip=variant == "grip")
    watch = ActivityWatch()
    try:
        bench.window.installEventFilter(watch)
        settle(app, bench, watch)
        mount_ms = (perf_counter() - mount_started) * 1000
        cells = [((index * 7) % size, (index * 3) % size) for index in range(reps * 3)]
        triggers: dict[str, list[Callable[[], None]]] = {
            "small": [lambda cell=cell: bench.small(cell) for cell in cells],
            "values": [bench.values] * reps,
            "swap": [bench.swap] * (reps * 2),
        }
        results: dict[str, Any] = {}
        for case, case_triggers in triggers.items():
            samples = [run_case(app, bench, watch, trigger) for trigger in case_triggers]
            if case == "swap":
                # Swaps alternate direction; the first of each warms caches.
                results["swap_to_form"] = summarize(samples[2::2])
                results["swap_to_grid"] = summarize(samples[3::2])
            else:
                results[case] = summarize(samples[1:])
        return {
            "variant": variant,
            "size": size,
            "widgets": len(widget_pointers(bench.window)),
            "qt_platform": app.platformName(),
            "python": sys.version.split()[0],
            "mount_ms": round(mount_ms, 1),
            "cases": results,
        }
    finally:
        bench.close()


def run_all(sizes: list[int], reps: int) -> None:
    rows = []
    for size in sizes:
        for variant in VARIANTS:
            command = [sys.executable, __file__, "--variant", variant, "--size", str(size), "--reps", str(reps)]
            completed = subprocess.run(command, capture_output=True, text=True, check=False)
            if completed.returncode != 0:
                raise SystemExit(f"{variant} at {size} failed:\n{completed.stderr}")
            rows.append(json.loads(completed.stdout.strip().splitlines()[-1]))
    print(json.dumps(rows))
    print()
    print("| Grid | Variant | Case | Total | Python | Qt | Components run | Widgets created |")
    print("| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |")
    for row in rows:
        for case in CASES:
            result = row["cases"][case]
            python_ms = result["total_ms"] - result["qt_ms"]
            print(
                f"| {row['size']}x{row['size']} | {row['variant']} | {case} | {result['total_ms']:.2f} ms "
                f"| {python_ms:.2f} ms | {result['qt_ms']:.2f} ms | {result.get('runs', '-')} | {result['created']} |"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--variant", choices=VARIANTS, default="state")
    parser.add_argument("--size", type=int, default=20, help="cells per side of the grid")
    parser.add_argument("--reps", type=int, default=10, help="timed repetitions of each large case")
    parser.add_argument("--all", action="store_true", help="run every variant at 10, 20 and 40 cells per side")
    args = parser.parse_args()
    if args.all:
        run_all([10, 20, 40], args.reps)
    else:
        print(json.dumps(run_one(args.variant, args.size, args.reps)))


if __name__ == "__main__":
    main()
