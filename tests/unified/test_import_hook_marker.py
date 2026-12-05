"""Unit checks for import-hook eligibility (no ``#@pyrolyze`` in this file)."""

from __future__ import annotations

from pyrolyze.importer import should_transform


def test_pyrolyze_marker_only_first_two_lines() -> None:
    assert should_transform(module_name="m", file_path="m.py", source_text="#@pyrolyze\nimport m\n")
    assert not should_transform(
        module_name="m",
        file_path="m.py",
        source_text="import m\nimport n\n#@pyrolyze\n",
    )


def test_install_registers_at_most_once() -> None:
    import sys

    from pyrolyze.import_hook import PyRolyzeFinder, install_startup_import_hook, uninstall_import_hook

    uninstall_import_hook()
    install_startup_import_hook()
    assert sum(1 for f in sys.meta_path if isinstance(f, PyRolyzeFinder)) == 1
    install_startup_import_hook()
    assert sum(1 for f in sys.meta_path if isinstance(f, PyRolyzeFinder)) == 1
