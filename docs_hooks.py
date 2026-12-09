"""MkDocs hooks for the PyRolyze documentation site.

The Markdown under ``docs/`` is also read on GitHub, where relative links to
files outside ``docs/`` (source, tests, examples) work. On the built site those
files do not exist, so links that leave ``docs/`` are rewritten to the same file
on GitHub.
"""

from __future__ import annotations

import os
import posixpath
import re

REPO_BLOB = "https://github.com/owebeeone/pyrolyze/blob/main/"
REPO_TREE = "https://github.com/owebeeone/pyrolyze/tree/main/"

# [text](target) or [text](target "title"), skipping images' leading "!".
_LINK = re.compile(r"(?<!!)\[(?P<text>[^\]]*)\]\((?P<target>[^)\s]+)(?P<title>\s+\"[^\"]*\")?\)")
_FENCE = re.compile(r"^(```|~~~)")


def _rewrite(target: str, page_dir: str) -> str | None:
    if "://" in target or target.startswith(("#", "mailto:", "/")):
        return None
    path, _, anchor = target.partition("#")
    if not path:
        return None
    # Path relative to the repository root, with "docs/" as the docs root.
    resolved = posixpath.normpath(posixpath.join("docs", page_dir, path))
    if resolved == "docs" or resolved.startswith("docs/"):
        # Inside docs/, but reached by climbing out and back in
        # ("../../docs/x.md"): give MkDocs a plain relative link.
        if posixpath.normpath(posixpath.join(page_dir, path)).startswith(".."):
            relative = posixpath.relpath(resolved[len("docs/"):], page_dir or ".")
            return relative + (f"#{anchor}" if anchor else "")
        return None
    if resolved.startswith(".."):
        return None
    base = REPO_TREE if path.endswith("/") or "." not in posixpath.basename(resolved) else REPO_BLOB
    return base + resolved + (f"#{anchor}" if anchor else "")


def on_page_markdown(markdown: str, page, config, files) -> str:  # noqa: ANN001 - MkDocs hook signature
    page_dir = posixpath.dirname(page.file.src_uri)
    out: list[str] = []
    in_fence = False
    for line in markdown.splitlines(keepends=True):
        if _FENCE.match(line.lstrip()):
            in_fence = not in_fence
            out.append(line)
            continue
        if in_fence:
            out.append(line)
            continue

        def replace(match: re.Match[str]) -> str:
            new = _rewrite(match.group("target"), page_dir)
            if new is None:
                return match.group(0)
            return f"[{match.group('text')}]({new}{match.group('title') or ''})"

        out.append(_LINK.sub(replace, line))
    return "".join(out)


__all__ = ["on_page_markdown"]

if os.environ.get("PYROLYZE_DOCS_HOOK_SELFTEST"):
    assert _rewrite("../../src/a.py", "design") == REPO_BLOB + "src/a.py"
    assert _rewrite("../Install.md", "user") is None
    assert _rewrite("../examples/docs/", "") == REPO_TREE + "examples/docs"
    assert _rewrite("../../docs/contributor/B.md", "design") == "../contributor/B.md"
