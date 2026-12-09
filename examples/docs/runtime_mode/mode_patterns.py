"""Ways an application can choose PyRolyze's runtime mode.

Each function must run before the first ``mount_root`` (or any other call that
reads the mode), because the mode is fixed the first time it is read.
"""

# --8<-- [start:imports]
import argparse
import os

import pyrolyze
from pyrolyze import (
    PYROLYZE_RUNTIME_MODE_ENV,
    DirectRuntimeMode,
    TransactionalRuntimeMode,
    configure_runtime,
)
# --8<-- [end:imports]


# --8<-- [start:always_direct]
def always_direct() -> None:
    """This app always runs Direct Mode. PYROLYZE_RUNTIME_MODE is ignored."""
    configure_runtime(DirectRuntimeMode())
# --8<-- [end:always_direct]


# --8<-- [start:always_transactional]
def always_transactional() -> None:
    """This app always runs Transactional Mode. PYROLYZE_RUNTIME_MODE is ignored."""
    configure_runtime(TransactionalRuntimeMode())
# --8<-- [end:always_transactional]


# --8<-- [start:default_direct]
def default_direct() -> None:
    """Direct Mode unless PYROLYZE_RUNTIME_MODE says otherwise."""
    if PYROLYZE_RUNTIME_MODE_ENV not in os.environ:
        configure_runtime(DirectRuntimeMode())
# --8<-- [end:default_direct]


# --8<-- [start:default_transactional]
def default_transactional() -> None:
    """Transactional Mode unless PYROLYZE_RUNTIME_MODE says otherwise.

    This is also what happens if you do nothing; saying it in code makes the
    choice visible to the next reader.
    """
    if PYROLYZE_RUNTIME_MODE_ENV not in os.environ:
        configure_runtime(TransactionalRuntimeMode())
# --8<-- [end:default_transactional]


# --8<-- [start:flag]
def from_command_line(argv: list[str] | None = None) -> argparse.Namespace:
    """Choose the mode with --runtime; without the flag, the environment decides."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--runtime", choices=["direct", "transactional"])
    args = parser.parse_args(argv)
    if args.runtime == "direct":
        configure_runtime(DirectRuntimeMode())
    elif args.runtime == "transactional":
        configure_runtime(TransactionalRuntimeMode())
    return args
# --8<-- [end:flag]


# --8<-- [start:report]
def runtime_mode_name() -> str:
    """'DirectRuntimeMode' or 'TransactionalRuntimeMode'. Reading it fixes the mode."""
    return type(pyrolyze.active_runtime_mode()).__name__
# --8<-- [end:report]
