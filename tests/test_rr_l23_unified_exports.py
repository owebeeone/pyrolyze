"""ENG-9: ``pyrolyze.unified`` must not depend on any backend package."""

from __future__ import annotations

import subprocess
import sys
import textwrap


def test_unified_star_import_works_without_backend_packages() -> None:
    code = textwrap.dedent(
        """
        import importlib.abc
        import sys

        BLOCKED = ("pyrolyze_qt6", "pyrolyze_tk", "pyrolyze_dearpygui")


        class BlockBackends(importlib.abc.MetaPathFinder):
            def find_spec(self, name, path=None, target=None):
                if name.partition(".")[0] in BLOCKED:
                    raise ModuleNotFoundError(f"No module named {name!r}", name=name)
                return None


        sys.meta_path.insert(0, BlockBackends())

        namespace = {}
        exec("from pyrolyze.unified import *", namespace)
        import pyrolyze.unified as unified

        assert "get_unified_native_library" in namespace
        for name in ("QtUx", "QtUnifiedNativeLibrary", "TkUnifiedNativeLibrary", "DpgUnifiedNativeLibrary"):
            assert name not in unified.__all__, name
            assert not hasattr(unified, name), name
        assert not any(module.partition(".")[0] in BLOCKED for module in sys.modules)
        print("ok")
        """
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert proc.stdout.strip() == "ok"
