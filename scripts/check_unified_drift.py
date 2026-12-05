#!/usr/bin/env python3
"""Fail if deleted core modules are imported again.

Covers ``pyrolyze.backends.common`` and the legacy forwarding modules that
pointed at the backend packages (``pyrolyze_qt6``, ``pyrolyze_tk``,
``pyrolyze_dearpygui``); import those packages directly instead.

Uses AST so docstrings and comments are not false positives. Run from the
``pyrolyze`` repository root::

    uv run python scripts/check_unified_drift.py
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

_FORBIDDEN = (
    "pyrolyze.backends.common",
    "pyrolyze.backends.dearpygui",
    "pyrolyze.backends.pyside6",
    "pyrolyze.backends.tkinter",
    "pyrolyze.pyrolyze_native_dearpygui",
    "pyrolyze.pyrolyze_native_pyside6",
    "pyrolyze.pyrolyze_native_tkinter",
    "pyrolyze.unified.dpg",
    "pyrolyze.unified.qt",
    "pyrolyze.unified.qt_mounts",
    "pyrolyze.unified.tk",
)
_FORBIDDEN_SUBMODULES = {
    "pyrolyze": frozenset(
        {"pyrolyze_native_dearpygui", "pyrolyze_native_pyside6", "pyrolyze_native_tkinter"}
    ),
    "pyrolyze.backends": frozenset({"common", "dearpygui", "pyside6", "tkinter"}),
    "pyrolyze.unified": frozenset({"dpg", "qt", "qt_mounts", "tk"}),
}

REPO = Path(__file__).resolve().parents[1]


def _forbidden_module(name: str | None) -> bool:
    if not name:
        return False
    return any(name == forbidden or name.startswith(forbidden + ".") for forbidden in _FORBIDDEN)


def _scan_ast(tree: ast.AST, rel_path: Path) -> list[str]:
    bad: list[str] = []

    class Visitor(ast.NodeVisitor):
        def visit_Import(self, node: ast.Import) -> None:
            for alias in node.names:
                if _forbidden_module(alias.name):
                    bad.append(f"{rel_path}: import {alias.name!r}")
            self.generic_visit(node)

        def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
            if node.module and _forbidden_module(node.module):
                bad.append(f"{rel_path}: from {node.module} import ...")
            elif node.module in _FORBIDDEN_SUBMODULES:
                for alias in node.names:
                    if alias.name in _FORBIDDEN_SUBMODULES[node.module]:
                        bad.append(f"{rel_path}: from {node.module} import {alias.name}")
            self.generic_visit(node)

        def visit_Call(self, node: ast.Call) -> None:
            if (
                isinstance(node.func, ast.Attribute)
                and node.func.attr == "import_module"
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "importlib"
                and node.args
            ):
                arg0 = node.args[0]
                if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
                    if _forbidden_module(arg0.value):
                        bad.append(
                            f"{rel_path}: importlib.import_module({arg0.value!r})"
                        )
            self.generic_visit(node)

    Visitor().visit(tree)
    return bad


def _scan_file(path: Path) -> list[str]:
    rel = path.relative_to(REPO)
    try:
        text = path.read_text(encoding="utf-8-sig")
        tree = ast.parse(text, filename=str(path))
    except SyntaxError as exc:
        return [f"{rel}: syntax error ({exc.lineno}): {exc.msg}"]
    return _scan_ast(tree, rel)


def main() -> int:
    bad: list[str] = []
    for sub in ("src", "tests", "examples"):
        root = REPO / sub
        if not root.is_dir():
            continue
        for path in root.rglob("*.py"):
            bad.extend(_scan_file(path))
    if bad:
        print("Unified drift check failed:", file=sys.stderr)
        for line in bad:
            print(f"  {line}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
