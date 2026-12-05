"""The PyRolyze loader must accept the stdlib ``SourceLoader`` call shapes.

From Python 3.15, ``SourceLoader.get_code`` calls
``self.source_to_code(data, path, fullname)``; earlier versions pass only
``data`` and ``path``.
"""

from __future__ import annotations

import types
from pathlib import Path

from pyrolyze.import_hook import PyRolyzeFinder


def test_source_to_code_accepts_fullname_positionally(tmp_path: Path) -> None:
    module_path = tmp_path / "protocol_probe.py"
    module_path.write_text("#@pyrolyze\nVALUE = 1\n", encoding="utf-8")
    spec = PyRolyzeFinder().find_spec("protocol_probe", [str(tmp_path)])
    assert spec is not None and spec.loader is not None

    code = spec.loader.source_to_code(  # type: ignore[attr-defined]
        module_path.read_bytes(),
        str(module_path),
        "protocol_probe",
    )

    assert isinstance(code, types.CodeType)
