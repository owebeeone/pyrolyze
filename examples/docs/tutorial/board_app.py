"""Run the tutorial's counter board: python board_app.py"""

import os

import pyrolyze  # Installs the compiler's import hook before the views are imported.
from pyrolyze import PYROLYZE_RUNTIME_MODE_ENV, DirectRuntimeMode, configure_runtime
from pyrolyze_qt6.native_host import QtRoot, mount_root

from board_model import BoardModel
from board_view import board


# --8<-- [start:mode]
def choose_runtime_mode() -> None:
    """Default this app to Direct Mode; PYROLYZE_RUNTIME_MODE still overrides it."""
    if PYROLYZE_RUNTIME_MODE_ENV not in os.environ:
        configure_runtime(DirectRuntimeMode())
# --8<-- [end:mode]


def build(model: BoardModel) -> QtRoot:
    return mount_root(board, model)


# --8<-- [start:main]
def main() -> int:
    choose_runtime_mode()  # Before the first mount_root, which fixes the mode.
    model = BoardModel()
    try:
        root = build(model)
        print("PyRolyze runtime mode:", type(pyrolyze.active_runtime_mode()).__name__)
        try:
            return root.host.exec()
        finally:
            root.close()
    finally:
        model.close()
# --8<-- [end:main]


if __name__ == "__main__":
    raise SystemExit(main())
