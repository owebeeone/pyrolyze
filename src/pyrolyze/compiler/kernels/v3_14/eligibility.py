from __future__ import annotations

import ast

from ...diagnostics import PyRolyzeCompileError


def parse_module(
    source: str,
    *,
    module_name: str,
    filename: str | None = None,
) -> ast.Module:
    parse_name = filename or module_name
    try:
        return ast.parse(source, filename=parse_name)
    except SyntaxError as exc:
        raise PyRolyzeCompileError(
            str(exc),
            code="PYR-E-SYNTAX",
            path=parse_name,
            line=exc.lineno,
            column=exc.offset,
            node_class="SyntaxError",
        ) from exc
