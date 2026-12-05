"""Offline grouped Qt generation; promotion requires exclusive maintenance.

Run from the ``pyrolyze`` repository root with the backend importable::

    python -m pyrolyze_tools.generate_grouped_qt_library --maximum-kinds 4 --staging-dir <scratch> \\
        --promote-to ../pyrolyze-qt6/src/pyrolyze_qt6/_generated --regenerate
"""

from __future__ import annotations

from collections.abc import Sequence

from pyrolyze_tools.generate_grouped_native_command import main as generate_grouped


def main(argv: Sequence[str] | None = None) -> int:
    return generate_grouped(argv, root_module="PySide6",
                            command_module="pyrolyze_tools.generate_grouped_qt_library")


if __name__ == "__main__":
    raise SystemExit(main())
