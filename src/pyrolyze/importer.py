"""Import-discovery and cache helpers for transformed module artifacts."""

from __future__ import annotations

import codecs
import hashlib
import os
import pickle
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence



def compute_source_fingerprint(
    source: str,
    *,
    mtime: int | float,
    python_magic: str,
    transformer_fingerprint: str,
) -> str:
    payload = f"{python_magic}|{mtime}|{transformer_fingerprint}|{source}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()



def write_bytes_atomic(path: str | os.PathLike[str], data: bytes) -> None:
    """Write ``data`` to ``path`` so readers see the old file or the whole new one.

    A plain write lets a concurrent reader (pytest-xdist, two app launches) or a
    killed writer leave a file with a valid header and a short body.
    """

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f"{target.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        with open(temporary, "wb") as stream:
            stream.write(data)
        os.replace(temporary, target)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise



# The ``#@pyrolyze`` marker sits on line 1 or 2, or on line 3 after a shebang
# and a PEP 263 coding line (which must themselves be lines 1 and 2).
MARKER_WINDOW_LINES = 3
_MARKER = b"#@pyrolyze"
_UTF8_BOM = codecs.BOM_UTF8
# PEP 263's coding declaration, as ``tokenize`` matches it.
_CODING_LINE_RE = re.compile(rb"^[ \t\f]*#.*?coding[:=][ \t]*[-\w.]+")


def source_head_has_pyrolyze_marker(head_lines: Sequence[bytes]) -> bool:
    """Whether the first lines of a module, as raw bytes, carry the marker.

    Works on bytes so the import hook can decide without reading or decoding
    the whole of every module on ``sys.path``.
    """

    window = list(head_lines[:MARKER_WINDOW_LINES])
    if window and window[0].startswith(_UTF8_BOM):
        window[0] = window[0][len(_UTF8_BOM):]
    if any(line.strip() == _MARKER for line in window[:2]):
        return True
    return (
        len(window) == 3
        and window[0].startswith(b"#!")
        and _CODING_LINE_RE.match(window[1]) is not None
        and window[2].strip() == _MARKER
    )


def read_source_head(path: str | os.PathLike[str]) -> list[bytes]:
    """Read just the lines :func:`source_head_has_pyrolyze_marker` looks at."""

    with open(path, "rb") as stream:
        return [stream.readline(_HEAD_LINE_LIMIT) for _ in range(MARKER_WINDOW_LINES)]


# A marker line is short; never read an unbounded line from a large file.
_HEAD_LINE_LIMIT = 4096


def should_transform(
    *,
    module_name: str,
    file_path: str,
    source_text: str,
) -> bool:
    """Enable transformation when the source opts in with '#@pyrolyze'."""
    del module_name, file_path  # reserved for future filters
    head = source_text.splitlines()[:MARKER_WINDOW_LINES]
    return source_head_has_pyrolyze_marker([line.encode("utf-8", "surrogatepass") for line in head])


@dataclass(slots=True)
class BytecodeCache:
    """In-memory cache keyed by module name and cache key."""

    _entries: dict[str, tuple[str, Any]] = field(default_factory=dict)

    def put(self, *, module_name: str, cache_key: str, payload: Any) -> None:
        self._entries[module_name] = (cache_key, payload)

    def get(self, *, module_name: str, cache_key: str) -> Any | None:
        record = self._entries.get(module_name)
        if record is None:
            return None

        stored_key, payload = record
        if stored_key != cache_key:
            return None

        return payload


@dataclass(slots=True)
class PersistentArtifactCache:
    """Disk-backed cache for transformed artifacts keyed by module and cache key."""

    cache_dir: str | Path
    _root: Path = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._root = Path(self.cache_dir)
        self._root.mkdir(parents=True, exist_ok=True)

    def put(self, *, module_name: str, cache_key: str, payload: Any) -> None:
        cache_path = self._module_cache_path(module_name)
        record = {
            "cache_key": cache_key,
            "payload": payload,
        }
        try:
            write_bytes_atomic(cache_path, pickle.dumps(record))
        except OSError:
            # The cache is an optimisation; a failed write only costs a recompile.
            return

    def get(self, *, module_name: str, cache_key: str) -> Any | None:
        cache_path = self._module_cache_path(module_name)
        if not cache_path.exists():
            return None

        try:
            with cache_path.open("rb") as fh:
                record = pickle.load(fh)
        except Exception:
            return None

        if not isinstance(record, dict):
            return None

        if record.get("cache_key") != cache_key:
            return None

        return record.get("payload")

    def _module_cache_path(self, module_name: str) -> Path:
        safe_name = (
            module_name.replace(".", "__")
            .replace("/", "_")
            .replace("\\", "_")
            .replace(":", "_")
        )
        digest = hashlib.sha1(module_name.encode("utf-8")).hexdigest()[:10]
        return self._root / f"{safe_name}.{digest}.pyrolyze-cache"


__all__ = [
    "MARKER_WINDOW_LINES",
    "BytecodeCache",
    "PersistentArtifactCache",
    "compute_source_fingerprint",
    "read_source_head",
    "should_transform",
    "source_head_has_pyrolyze_marker",
    "write_bytes_atomic",
]
