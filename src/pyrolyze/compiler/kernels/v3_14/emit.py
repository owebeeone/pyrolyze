from __future__ import annotations

import ast
from types import CodeType
from typing import Any

from ...artifacts import ModuleTransformPlan
from .rewrite import lower_module_plan


def emit_module_ast(plan: ModuleTransformPlan) -> ast.Module:
    return lower_module_plan(plan)


def emit_source(module_ast: ast.Module) -> str:
    return ast.unparse(module_ast)


def emit_code(module_ast: ast.Module, *, filename: str) -> CodeType:
    # Lowering copies nodes between load, store and delete positions, so their
    # ``ctx`` can disagree with where they now sit; text round-trips never saw
    # this because the parser recomputes it.
    _ExpressionContextFixer().visit(module_ast)
    # ``dont_inherit``: this file's ``from __future__`` flags must not leak
    # into the compiled module.
    return compile(module_ast, filename, "exec", dont_inherit=True)


def exec_module_ast(
    module_ast: ast.Module,
    *,
    filename: str,
    namespace: dict[str, Any],
) -> None:
    exec(emit_code(module_ast, filename=filename), namespace)


_LOAD = ast.Load()
_STORE = ast.Store()
_DEL = ast.Del()


class _ExpressionContextFixer(ast.NodeVisitor):
    """Set every expression ``ctx`` to what the parser would give it, in place."""

    def generic_visit(self, node: ast.AST) -> None:
        if hasattr(node, "ctx"):
            node.ctx = _LOAD  # type: ignore[attr-defined]
        super().generic_visit(node)

    def _visit_target(self, target: ast.expr, ctx: ast.expr_context) -> None:
        self.visit(target)
        _set_target_context(target, ctx)

    def visit_Assign(self, node: ast.Assign) -> None:
        self.visit(node.value)
        for target in node.targets:
            self._visit_target(target, _STORE)

    def visit_AugAssign(self, node: ast.AugAssign) -> None:
        self.visit(node.value)
        self._visit_target(node.target, _STORE)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        self.visit(node.annotation)
        if node.value is not None:
            self.visit(node.value)
        self._visit_target(node.target, _STORE)

    def visit_Delete(self, node: ast.Delete) -> None:
        for target in node.targets:
            self._visit_target(target, _DEL)

    def _visit_for(self, node: ast.For | ast.AsyncFor) -> None:
        self.visit(node.iter)
        self._visit_target(node.target, _STORE)
        for statement in (*node.body, *node.orelse):
            self.visit(statement)

    visit_For = _visit_for
    visit_AsyncFor = _visit_for

    def visit_withitem(self, node: ast.withitem) -> None:
        self.visit(node.context_expr)
        if node.optional_vars is not None:
            self._visit_target(node.optional_vars, _STORE)

    def visit_comprehension(self, node: ast.comprehension) -> None:
        self.visit(node.iter)
        self._visit_target(node.target, _STORE)
        for condition in node.ifs:
            self.visit(condition)

    def visit_NamedExpr(self, node: ast.NamedExpr) -> None:
        self.visit(node.value)
        self._visit_target(node.target, _STORE)


def _set_target_context(target: ast.expr, ctx: ast.expr_context) -> None:
    """Mark ``target`` and the names it destructures into as ``ctx``.

    Only the bound names, attributes and subscripts take the target context;
    the objects and indices they are read from stay ``Load``.
    """

    if isinstance(target, (ast.Name, ast.Attribute, ast.Subscript)):
        target.ctx = ctx
    elif isinstance(target, (ast.Tuple, ast.List)):
        target.ctx = ctx
        for element in target.elts:
            _set_target_context(element, ctx)
    elif isinstance(target, ast.Starred):
        target.ctx = ctx
        _set_target_context(target.value, ctx)
