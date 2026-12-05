from __future__ import annotations

import ast


def copy_reason_location(node: ast.AST, reason: ast.AST) -> ast.AST:
    return ast.copy_location(node, reason)
