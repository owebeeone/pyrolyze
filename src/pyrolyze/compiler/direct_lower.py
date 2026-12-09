"""Thin Direct-mode AST transform for #@pyrolyze modules.

Preserves authored line numbers and all existing #@pyrolyze diagnostics while
emitting plain CPython bytecode that takes an explicit ``__pyr_frame`` parameter
and assigns static compiler slot IDs (``site_id``) to every authored call site
and keyed loop—with zero ``SlotExpr``, ``DirtyStateContext``, or YIDL
transaction-wrapper overhead.
"""

from __future__ import annotations

import ast
import copy
from typing import Any

from .artifacts import ModuleTransformPlan

_FRAME_PARAM = "_pyr_frame"

# Pure Python builtins that cannot be components, hooks, or native emitters.
_PASSTHROUGH_BUILTINS: frozenset[str] = frozenset(
    {
        "abs",
        "all",
        "any",
        "bool",
        "bytes",
        "chr",
        "dict",
        "enumerate",
        "float",
        "frozenset",
        "getattr",
        "hasattr",
        "hash",
        "id",
        "int",
        "isinstance",
        "issubclass",
        "iter",
        "len",
        "list",
        "max",
        "min",
        "next",
        "ord",
        "range",
        "repr",
        "reversed",
        "round",
        "set",
        "setattr",
        "slice",
        "sorted",
        "str",
        "sum",
        "tuple",
        "type",
        "zip",
    }
)


def _is_pyrolyze_decorator(dec: ast.expr) -> bool:
    if isinstance(dec, ast.Name):
        return dec.id == "pyrolyze"
    if isinstance(dec, ast.Attribute):
        return dec.attr == "pyrolyze"
    return False


def _is_classmethod_decorator(dec: ast.expr) -> bool:
    return isinstance(dec, ast.Name) and dec.id == "classmethod"


def _is_call_native_call(node: ast.Call) -> ast.expr | None:
    """Return the factory expression if ``node`` is ``call_native(factory)(...)``."""
    inner = node.func
    if not isinstance(inner, ast.Call):
        return None
    target = inner.func
    is_cn = (isinstance(target, ast.Name) and target.id == "call_native") or (
        isinstance(target, ast.Attribute) and target.attr == "call_native"
    )
    if not is_cn or len(inner.args) != 1 or inner.keywords:
        return None
    return inner.args[0]


def _extract_keyed_call(expr: ast.expr) -> tuple[ast.expr, ast.expr] | None:
    """Return ``(iterable_expr, key_fn_expr)`` if ``expr`` is ``keyed(items, key=...)``."""
    if not isinstance(expr, ast.Call):
        return None
    target = expr.func
    is_keyed = (isinstance(target, ast.Name) and target.id == "keyed") or (
        isinstance(target, ast.Attribute) and target.attr == "keyed"
    )
    if not is_keyed:
        return None
    items_expr: ast.expr | None = expr.args[0] if len(expr.args) >= 1 else None
    key_expr: ast.expr | None = expr.args[1] if len(expr.args) >= 2 else None
    for kw in expr.keywords:
        if kw.arg == "items":
            items_expr = kw.value
        elif kw.arg == "key":
            key_expr = kw.value
    if items_expr is None or key_expr is None:
        return None
    return items_expr, key_expr


def _name(identifier: str, *, ctx: ast.expr_context | None = None) -> ast.Name:
    return ast.Name(id=identifier, ctx=ctx or ast.Load())


def _const(value: Any) -> ast.Constant:
    return ast.Constant(value=value)


class _DirectBodyRewriter(ast.NodeTransformer):
    """Rewrite one ``@pyrolyze`` function body to pass ``__pyr_frame`` explicitly.

    Stops at nested ``def`` / ``async def`` / ``lambda`` / ``class`` definitions
    so callbacks and local helper functions stay plain Python and never see or
    capture ``__pyr_frame``.
    """

    def __init__(self, next_site_id: list[int]) -> None:
        self._next_site_id = next_site_id

    def _alloc_site(self) -> int:
        site_id = self._next_site_id[0]
        self._next_site_id[0] = site_id + 1
        return site_id

    # Do NOT transform nested function/lambda/class bodies.
    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.AST:
        return node

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> ast.AST:
        return node

    def visit_Lambda(self, node: ast.Lambda) -> ast.AST:
        return node

    def visit_ClassDef(self, node: ast.ClassDef) -> ast.AST:
        return node

    def visit_For(self, node: ast.For) -> ast.AST:
        extracted = _extract_keyed_call(node.iter)
        if extracted is not None:
            items_expr, key_expr = extracted
            loop_site = self._alloc_site()
            new_items = self.visit(items_expr)
            new_key = self.visit(key_expr)
            node.iter = ast.copy_location(
                ast.Call(
                    func=_name("_pyr_direct_keyed"),
                    args=[_name(_FRAME_PARAM), _const(loop_site), new_items, new_key],
                    keywords=[],
                ),
                node.iter,
            )
        else:
            node.iter = self.visit(node.iter)
        node.target = self.visit(node.target)
        node.body = [self.visit(stmt) for stmt in node.body]
        node.orelse = [self.visit(stmt) for stmt in node.orelse]
        return node

    def visit_With(self, node: ast.With) -> ast.AST:
        for item in node.items:
            ctx_expr = item.context_expr
            if isinstance(ctx_expr, ast.Call):
                factory = _is_call_native_call(ctx_expr)
                site_id = self._alloc_site()
                if factory is not None:
                    new_factory = self.visit(factory)
                    new_args = [self.visit(a) for a in ctx_expr.args]
                    new_kws = [
                        ast.keyword(arg=kw.arg, value=self.visit(kw.value))
                        for kw in ctx_expr.keywords
                    ]
                    item.context_expr = ast.copy_location(
                        ast.Call(
                            func=_name("_pyr_direct_native_container"),
                            args=[_name(_FRAME_PARAM), _const(site_id), new_factory, *new_args],
                            keywords=new_kws,
                        ),
                        ctx_expr,
                    )
                else:
                    new_func = self.visit(ctx_expr.func)
                    new_args = [self.visit(a) for a in ctx_expr.args]
                    new_kws = [
                        ast.keyword(arg=kw.arg, value=self.visit(kw.value))
                        for kw in ctx_expr.keywords
                    ]
                    item.context_expr = ast.copy_location(
                        ast.Call(
                            func=_name("_pyr_direct_with"),
                            args=[_name(_FRAME_PARAM), _const(site_id), new_func, *new_args],
                            keywords=new_kws,
                        ),
                        ctx_expr,
                    )
            else:
                item.context_expr = self.visit(ctx_expr)
        node.body = [self.visit(stmt) for stmt in node.body]
        return node

    def visit_Call(self, node: ast.Call) -> ast.AST:
        factory = _is_call_native_call(node)
        if factory is not None:
            site_id = self._alloc_site()
            new_factory = self.visit(factory)
            new_args = [self.visit(a) for a in node.args]
            new_kws = [
                ast.keyword(arg=kw.arg, value=self.visit(kw.value))
                for kw in node.keywords
            ]
            return ast.copy_location(
                ast.Call(
                    func=_name("_pyr_direct_call_native"),
                    args=[_name(_FRAME_PARAM), _const(site_id), new_factory, *new_args],
                    keywords=new_kws,
                ),
                node,
            )

        # Pure builtins never participate in Direct dispatch.
        if isinstance(node.func, ast.Name) and node.func.id in _PASSTHROUGH_BUILTINS:
            node.args = [self.visit(a) for a in node.args]
            node.keywords = [
                ast.keyword(arg=kw.arg, value=self.visit(kw.value))
                for kw in node.keywords
            ]
            return node

        site_id = self._alloc_site()
        new_func = self.visit(node.func)
        new_args = [self.visit(a) for a in node.args]
        new_kws = [
            ast.keyword(arg=kw.arg, value=self.visit(kw.value))
            for kw in node.keywords
        ]
        return ast.copy_location(
            ast.Call(
                func=_name("_pyr_direct_call"),
                args=[_name(_FRAME_PARAM), _const(site_id), new_func, *new_args],
                keywords=new_kws,
            ),
            node,
        )


def _direct_header_imports() -> list[ast.stmt]:
    return [
        ast.ImportFrom(
            module="pyrolyze.api",
            names=[
                ast.alias(name="CallFromNonPyrolyzeContext", asname="_pyr_CallFromNonPyrolyzeContext"),
                ast.alias(name="ComponentMetadata", asname="_pyr_ComponentMetadata"),
                ast.alias(name="pyrolyze_component_ref", asname="_pyr_component_ref"),
            ],
            level=0,
        ),
        ast.ImportFrom(
            module="pyrolyze.runtime.direct",
            names=[
                ast.alias(name="direct_call", asname="_pyr_direct_call"),
                ast.alias(name="direct_call_native", asname="_pyr_direct_call_native"),
                ast.alias(name="direct_keyed", asname="_pyr_direct_keyed"),
                ast.alias(name="direct_native_container", asname="_pyr_direct_native_container"),
                ast.alias(name="direct_with", asname="_pyr_direct_with"),
            ],
            level=0,
        ),
    ]


def _rewrite_component_def(
    fn_node: ast.FunctionDef,
    *,
    is_classmethod: bool,
    next_site_id: list[int],
) -> list[ast.stmt]:
    """Emit ``_pyr_direct_<name>`` + public guard wrapper for one ``@pyrolyze`` def."""
    pub_name = fn_node.name
    direct_name = f"_pyr_direct_{pub_name}"

    remaining_decorators = [
        d
        for d in fn_node.decorator_list
        if not _is_pyrolyze_decorator(d) and not _is_classmethod_decorator(d)
    ]

    # Build __pyr_direct_<name>(__pyr_frame, *authored_args) or (cls, __pyr_frame, *authored_args)
    direct_args = copy.deepcopy(fn_node.args)
    frame_arg = ast.arg(arg=_FRAME_PARAM)
    if is_classmethod:
        if direct_args.posonlyargs:
            direct_args.posonlyargs.insert(1, frame_arg)
        elif direct_args.args:
            direct_args.args.insert(1, frame_arg)
        else:
            direct_args.args.insert(0, frame_arg)
    else:
        if direct_args.posonlyargs:
            direct_args.posonlyargs.insert(0, frame_arg)
        else:
            direct_args.args.insert(0, frame_arg)

    rewriter = _DirectBodyRewriter(next_site_id)
    new_body = [rewriter.visit(copy.deepcopy(stmt)) for stmt in fn_node.body]

    direct_def = ast.copy_location(
        ast.FunctionDef(
            name=direct_name,
            args=direct_args,
            body=new_body,
            decorator_list=[],
            returns=None,
            type_params=[],
        ),
        fn_node,
    )

    # Public wrapper ALWAYS raises CallFromNonPyrolyzeContext and holds ComponentMetadata.
    meta_call = ast.Call(
        func=_name("_pyr_ComponentMetadata"),
        args=[_const(pub_name), _const(None)],
        keywords=[ast.keyword(arg="direct_func", value=_name(direct_name))],
    )
    comp_ref_dec = ast.Call(
        func=_name("_pyr_component_ref"),
        args=[meta_call],
        keywords=[],
    )
    wrapper_decorators: list[ast.expr] = []
    if is_classmethod:
        wrapper_decorators.append(_name("classmethod"))
    wrapper_decorators.extend(remaining_decorators)
    wrapper_decorators.append(comp_ref_dec)

    raise_stmt = ast.Raise(
        exc=ast.Call(
            func=_name("_pyr_CallFromNonPyrolyzeContext"),
            args=[_const(pub_name)],
            keywords=[],
        ),
        cause=None,
    )
    wrapper_def = ast.copy_location(
        ast.FunctionDef(
            name=pub_name,
            args=copy.deepcopy(fn_node.args),
            body=[raise_stmt],
            decorator_list=wrapper_decorators,
            returns=copy.deepcopy(fn_node.returns),
            type_params=copy.deepcopy(fn_node.type_params),
        ),
        fn_node,
    )
    return [direct_def, wrapper_def]


def _rewrite_stmt_list(stmts: list[ast.stmt], next_site_id: list[int]) -> list[ast.stmt]:
    out: list[ast.stmt] = []
    for stmt in stmts:
        if isinstance(stmt, ast.FunctionDef) and any(
            _is_pyrolyze_decorator(d) for d in stmt.decorator_list
        ):
            is_cm = any(_is_classmethod_decorator(d) for d in stmt.decorator_list)
            out.extend(_rewrite_component_def(stmt, is_classmethod=is_cm, next_site_id=next_site_id))
            continue
        if isinstance(stmt, ast.ClassDef):
            stmt_copy = copy.deepcopy(stmt)
            stmt_copy.body = _rewrite_stmt_list(stmt_copy.body, next_site_id)
            out.append(stmt_copy)
            continue
        out.append(copy.deepcopy(stmt))
    return out


def lower_plan_to_direct_ast(plan: ModuleTransformPlan) -> ast.Module:
    """Lower an already-analyzed/validated ``ModuleTransformPlan`` to Direct Mode AST."""
    module_ast = copy.deepcopy(plan.module_ast)
    next_site_id = [1]

    # Preserve module docstring and `from __future__` imports at the very top.
    insert_at = 0
    if (
        module_ast.body
        and isinstance(module_ast.body[0], ast.Expr)
        and isinstance(module_ast.body[0].value, ast.Constant)
        and isinstance(module_ast.body[0].value.value, str)
    ):
        insert_at = 1
    while (
        insert_at < len(module_ast.body)
        and isinstance(module_ast.body[insert_at], ast.ImportFrom)
        and module_ast.body[insert_at].module == "__future__"
    ):
        insert_at += 1

    prefix = [copy.deepcopy(s) for s in module_ast.body[:insert_at]]
    rest = _rewrite_stmt_list(module_ast.body[insert_at:], next_site_id)

    new_module = ast.Module(
        body=[*prefix, *_direct_header_imports(), *rest],
        type_ignores=list(module_ast.type_ignores),
    )
    ast.fix_missing_locations(new_module)
    return new_module


__all__ = ["lower_plan_to_direct_ast"]
