"""Resolve legacy import paths after moving implementations to backend wheels."""

from importlib import import_module
import sys
from types import ModuleType


def load_backend_module(path: str) -> ModuleType:
    package = path.partition(".")[0]
    try:
        return import_module(path)
    except ModuleNotFoundError as error:
        if error.name != package:
            raise
        distribution = package.replace("_", "-")
        raise ModuleNotFoundError(
            f"backend {distribution!r} is unavailable; install {distribution}",
            name=package,
        ) from error


def forward_backend_module(alias: str, path: str) -> None:
    sys.modules[alias] = load_backend_module(path)
