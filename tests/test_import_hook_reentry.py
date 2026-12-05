"""The import hook must not re-enter itself while it reads a module's source.

The stdlib's ``get_source`` decodes with ``decode_source``, which runs
``import tokenize``. When ``tokenize`` is not loaded yet, that import passes back
through the hook, which reads ``tokenize``'s own source, which imports
``tokenize`` again, until ``RecursionError``. Python 3.15 hits this on
``import pyrolyze`` because the stdlib now imports ``tokenize`` lazily; older
versions only get away with it because something has always loaded ``tokenize``
first.

The finder now reads only the first lines of a module as bytes, but loading a
marked module still decodes its source, so the check imports one: decoding
pulls ``tokenize`` in through the hook while the hook is busy.

The check runs in a fresh interpreter with ``tokenize`` dropped from
``sys.modules``, which reproduces the 3.15 state on any version. Doing that in
the test process instead would also re-run other import hooks already installed
there (PySide6's, for one), which break on a half-imported ``tokenize``.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

_PROBE = """
import sys
from pyrolyze.import_hook import PyRolyzeFinder

sys.modules.pop("tokenize", None)
finder = PyRolyzeFinder()
sys.meta_path.insert(0, finder)
spec = finder.find_spec("reentry_probe", [sys.argv[1]])
assert spec is not None, "the #@pyrolyze probe module was not claimed"
sys.path.insert(0, sys.argv[1])
import reentry_probe
assert reentry_probe.VALUE == 1
assert "tokenize" in sys.modules
print("ok")
"""


def test_find_spec_does_not_reenter_while_reading_source(tmp_path: Path) -> None:
    (tmp_path / "reentry_probe.py").write_text("#@pyrolyze\nVALUE = 1\n", encoding="utf-8")

    proc = subprocess.run(
        [sys.executable, "-c", _PROBE, str(tmp_path)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert proc.returncode == 0, proc.stderr[-2000:]
    assert proc.stdout.strip() == "ok"
