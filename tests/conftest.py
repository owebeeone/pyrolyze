"""Skip backend integration tests when the split-out backend packages are absent.

The core suite runs alone (for example in the release check, which installs only
the built core wheel); with the dev dependency group installed every test runs.
"""

from __future__ import annotations

from importlib.util import find_spec

import pytest

QT6 = "pyrolyze_qt6"
TK = "pyrolyze_tk"
DEARPYGUI = "pyrolyze_dearpygui"


def _missing(*modules: str) -> list[str]:
    return [module for module in modules if find_spec(module) is None]


# Modules that import a backend at load time cannot be collected without it.
_BACKEND_MODULES: dict[str, tuple[str, ...]] = {
    "backends/tkinter/test_tkinter_widget_engine.py": (TK,),
    "test_examples_grid_app.py": (TK,),
    "test_generate_semantic_library_tool.py": (QT6,),
    "unified/test_phase5_behavior_smoke.py": (QT6, TK, DEARPYGUI),
    "unified/test_phase5_emitter_matrix.py": (QT6, TK, DEARPYGUI),
    "unified/test_phase5_mount_routing.py": (QT6, TK, DEARPYGUI),
    "unified/test_phase6_app_context.py": (QT6, TK, DEARPYGUI),
    "unified/test_unified_native_library.py": (QT6, TK, DEARPYGUI),
}

collect_ignore = [path for path, modules in _BACKEND_MODULES.items() if _missing(*modules)]


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "requires_backends(*modules): skip unless these backend packages are installed",
    )


def pytest_runtest_setup(item: pytest.Item) -> None:
    for marker in item.iter_markers(name="requires_backends"):
        missing = _missing(*marker.args)
        if missing:
            pytest.skip(f"backend package(s) not installed: {', '.join(missing)}")
