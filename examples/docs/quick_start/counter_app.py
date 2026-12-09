"""Run the Quick Start counter: python counter_app.py"""

import pyrolyze  # Installs the compiler's import hook before the view is imported.
from pyrolyze_qt6.native_host import QtRoot, mount_root

from counter_model import CounterModel
from counter_view import counter


def build(model: CounterModel) -> QtRoot:
    return mount_root(counter, model)


def main() -> int:
    model = CounterModel()
    try:
        root = build(model)
        print("PyRolyze runtime mode:", type(pyrolyze.active_runtime_mode()).__name__)
        try:
            return root.host.exec()
        finally:
            root.close()
    finally:
        model.close()


if __name__ == "__main__":
    raise SystemExit(main())
