from __future__ import annotations

import hashlib
import importlib
from functools import lru_cache
import re
import sys
from pathlib import Path
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from .kernel_api import AstKernel


_VERSION_DIR_RE = re.compile(r"^v(?P<major>\d+)_(?P<minor>\d+)$")
TRANSFORMER_CACHE_SCHEMA = 1
# Package modules outside ``compiler/`` whose code shapes the cached bytecode.
_PACKAGE_FINGERPRINT_FILES = ("import_hook.py", "importer.py")


def load_ast_kernel(version_info: tuple[int, int] | None = None) -> AstKernel:
    major_minor = version_info or (sys.version_info.major, sys.version_info.minor)
    selected = select_kernel_version(major_minor)
    module_name = f"{__package__}.kernels.v{selected[0]}_{selected[1]}.kernel"
    return cast("AstKernel", importlib.import_module(module_name))


def active_transformer_fingerprint(version_info: tuple[int, int] | None = None) -> str:
    from ..runtime.mode import active_runtime_mode

    major_minor = version_info or (sys.version_info.major, sys.version_info.minor)
    selected = select_kernel_version(major_minor)
    mode = active_runtime_mode()
    source_state_token = _transformer_source_state_token(selected)
    transform_hash = _transform_hash_for_selected_kernel(selected, source_state_token)
    if mode.cache_tag == "transactional":
        return (
            f"cache_schema={TRANSFORMER_CACHE_SCHEMA};"
            f"kernel=v{selected[0]}_{selected[1]};"
            f"transform_hash={transform_hash}"
        )
    return (
        f"cache_schema={TRANSFORMER_CACHE_SCHEMA};"
        f"kernel=v{selected[0]}_{selected[1]};"
        f"mode={mode.cache_tag};"
        f"transform_hash={transform_hash}"
    )


def select_kernel_version(
    version_info: tuple[int, int],
    *,
    available_versions: list[tuple[int, int]] | None = None,
) -> tuple[int, int]:
    versions = available_versions if available_versions is not None else _available_kernel_versions()
    if not versions:
        raise RuntimeError("No AST compiler kernels are available.")
    if version_info in versions:
        return version_info
    # A kernel may use syntax and AST nodes newer than the interpreter has, so
    # fall back to the newest kernel the interpreter is at least as new as.
    # Only an interpreter older than every kernel gets the oldest one.
    not_newer = [version for version in versions if version <= version_info]
    if not_newer:
        return max(not_newer)
    return min(versions)


def _available_kernel_versions() -> list[tuple[int, int]]:
    kernels_dir = Path(__file__).with_name("kernels")
    versions: list[tuple[int, int]] = []
    if not kernels_dir.exists():
        return versions
    for entry in kernels_dir.iterdir():
        if not entry.is_dir():
            continue
        match = _VERSION_DIR_RE.match(entry.name)
        if match is None:
            continue
        versions.append((int(match.group("major")), int(match.group("minor"))))
    versions.sort()
    return versions


@lru_cache(maxsize=None)
def _transform_hash_for_selected_kernel(
    version: tuple[int, int],
    source_state_token: str,
) -> str:
    del source_state_token
    compiler_dir = _compiler_dir()
    kernel_dir = _kernel_dir_for_version(version, compiler_dir=compiler_dir)

    digest = hashlib.sha256()
    digest.update(f"schema:{TRANSFORMER_CACHE_SCHEMA}".encode("utf-8"))
    digest.update(f"kernel:v{version[0]}_{version[1]}".encode("utf-8"))
    digest.update(f"version:{_package_version()}".encode("utf-8"))

    for path in _fingerprint_files(compiler_dir=compiler_dir, kernel_dir=kernel_dir):
        try:
            payload = path.read_bytes()
        except OSError:
            payload = b"<missing>"
        digest.update(str(path.relative_to(compiler_dir.parent)).encode("utf-8"))
        digest.update(b"\0")
        digest.update(payload)
        digest.update(b"\0")

    return digest.hexdigest()[:16]


def _transformer_source_state_token(version: tuple[int, int]) -> str:
    compiler_dir = _compiler_dir()
    kernel_dir = _kernel_dir_for_version(version, compiler_dir=compiler_dir)
    digest = hashlib.sha256()
    digest.update(f"schema:{TRANSFORMER_CACHE_SCHEMA}".encode("utf-8"))
    digest.update(f"kernel:v{version[0]}_{version[1]}".encode("utf-8"))
    for path in _fingerprint_files(compiler_dir=compiler_dir, kernel_dir=kernel_dir):
        relative = str(path.relative_to(compiler_dir.parent))
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        try:
            stat = path.stat()
        except OSError:
            digest.update(b"<missing>\0")
            continue
        digest.update(str(stat.st_mtime_ns).encode("utf-8"))
        digest.update(b":")
        digest.update(str(stat.st_size).encode("utf-8"))
        digest.update(b"\0")
    return digest.hexdigest()[:16]


def _package_version() -> str:
    """The installed ``pyrolyze`` distribution's version, or ``""`` if unknown."""

    from importlib import metadata

    try:
        return metadata.version("pyrolyze")
    except metadata.PackageNotFoundError:
        return ""


def invalidate_transformer_fingerprint_cache() -> None:
    _transform_hash_for_selected_kernel.cache_clear()


def _compiler_dir() -> Path:
    return Path(__file__).resolve().parent


def _kernel_dir_for_version(
    version: tuple[int, int],
    *,
    compiler_dir: Path,
) -> Path:
    return compiler_dir / "kernels" / f"v{version[0]}_{version[1]}"


def _fingerprint_files(*, compiler_dir: Path, kernel_dir: Path) -> list[Path]:
    shared_files = [
        path
        for path in compiler_dir.glob("*.py")
        if path.is_file()
    ]
    package_files = [compiler_dir.parent / name for name in _PACKAGE_FINGERPRINT_FILES]
    kernel_files = [
        path
        for path in kernel_dir.rglob("*.py")
        if path.is_file() and "__pycache__" not in path.parts
    ]
    return sorted([*shared_files, *package_files, *kernel_files])
