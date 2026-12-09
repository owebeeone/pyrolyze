"""MkDocs hook: point links that leave ``docs/`` at the files on GitHub.

The docs link to source files, tests and dev-docs with relative paths that work
when browsing the repository. On the built site those files do not exist, so
this hook rewrites such links to their ``blob/main`` URL.
"""

from __future__ import annotations

import posixpath
import re

_REPO_BLOB = "https://github.com/owebeeone/pyrolyze/blob/main/"
_LINK = re.compile(r"(\]\()([^)\s]+)(\))")


def on_page_markdown(markdown, page, config, files):
    page_dir = posixpath.dirname(page.file.src_uri)

    def rewrite(match: re.Match[str]) -> str:
        target = match.group(2)
        if "://" in target or target.startswith(("#", "mailto:", "/")):
            return match.group(0)
        path, sep, anchor = target.partition("#")
        repo_path = posixpath.normpath(posixpath.join("docs", page_dir, path))
        if repo_path.startswith("docs/"):
            # A link that climbs out of docs/ and back in: make it relative.
            if path.startswith("../") and not posixpath.normpath(posixpath.join(page_dir, path)).startswith(".."):
                return match.group(0)
            relative = posixpath.relpath(repo_path[len("docs/"):], page_dir or ".")
            return f"{match.group(1)}{relative}{sep}{anchor}{match.group(3)}"
        if repo_path.startswith(".."):
            return match.group(0)
        return f"{match.group(1)}{_REPO_BLOB}{repo_path}{sep}{anchor}{match.group(3)}"

    return _LINK.sub(rewrite, markdown)
