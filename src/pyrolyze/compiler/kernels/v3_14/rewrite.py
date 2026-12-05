from __future__ import annotations

import ast
import copy
import importlib
import importlib.util
import inspect
from dataclasses import dataclass, field
from typing import Annotated, Any, cast, get_args, get_origin, get_type_hints

from ...artifacts import ComponentTransformPlan, ModuleTransformPlan
from ...diagnostics import error_from_node
from .builders import copy_reason_location


_REACTIVE_DECORATORS = {"pyrolyze", "reactive_component"}
_SLOTTED_DECORATORS = {"pyrolyze_slotted"}
_EVENT_HANDLER_TYPES = {"PyrolyzeHandler", "PyrolyteHandler"}
_MOUNT_HELPERS = {"mount"}
_APP_CONTEXT_OVERRIDE_HELPER = "app_context_override"
_CALLABLE_KIND_COMPONENT_REF = "component_ref"
_CALLABLE_KIND_SLOT_CALLABLE = "slot_callable"
_CALLABLE_KIND_PLAIN_CALLABLE = "slot_callable"


@dataclass(slots=True)
class _LoweringShared:
    slot_index: int = 1
    call_site_index: int = 1
    hoist_slots: bool = True
    slot_declarations: list[ast.Assign] = field(default_factory=list)


@dataclass(slots=True)
class _LoweringState:
    module_name: str
    reactive_decorator_names: set[str]
    slotted_helper_names: set[str]
    top_level_component_names: set[str]
    component_param_names: dict[str, tuple[str, ...]]
    component_event_params: dict[str, frozenset[str]]
    callable_kinds: dict[str, str]
    callable_return_kinds: dict[str, str]
    legacy_container_names: set[str]
    mount_helper_names: set[str]
    event_handler_type_names: set[str]
    dirty_by_name: dict[str, ast.expr]
    in_class_scope: bool
    context_name: str
    shared: _LoweringShared
    # Every name the component binds in its own scope (parameters included,
    # method receiver excluded). A local with no recorded dirt is dirty.
    local_names: frozenset[str] = frozenset()

    def next_slot_id(self, *, reason: ast.AST) -> tuple[int, ast.expr, list[ast.stmt]]:
        slot_index = self.shared.slot_index
        self.shared.slot_index += 1
        slot_name = f"__pyr_slot_{slot_index}"
        target = ast.Name(id=slot_name, ctx=ast.Store())
        value = ast.Call(
            func=ast.Name(id="__pyr_SlotId", ctx=ast.Load()),
            args=[
                ast.Name(id="__pyr_module_id", ctx=ast.Load()),
                ast.Constant(slot_index),
            ],
            keywords=[
                ast.keyword(
                    arg="line_no",
                    value=ast.Constant(getattr(reason, "lineno", None)),
                ),
                ast.keyword(
                    arg="is_top_level",
                    value=ast.Constant(True),
                ),
            ],
        )
        assign = copy_reason_location(ast.Assign(targets=[target], value=value), reason)
        slot_ref = _support_reference(slot_name, in_class_scope=self.in_class_scope)
        if self.shared.hoist_slots:
            self.shared.slot_declarations.append(assign)
            return slot_index, slot_ref, []
        return slot_index, ast.Name(id=slot_name, ctx=ast.Load()), [assign]

    def context_ref(self) -> ast.Name:
        return ast.Name(id=self.context_name, ctx=ast.Load())

    def next_call_site_id(self, *, reason: ast.AST) -> int:
        _ = reason
        call_site_id = self.shared.call_site_index
        self.shared.call_site_index += 1
        return call_site_id

    def child(
        self,
        *,
        context_name: str | None = None,
        dirty_by_name: dict[str, ast.expr] | None = None,
    ) -> _LoweringState:
        return _LoweringState(
            module_name=self.module_name,
            reactive_decorator_names=self.reactive_decorator_names,
            slotted_helper_names=self.slotted_helper_names,
            top_level_component_names=self.top_level_component_names,
            component_param_names=self.component_param_names,
            component_event_params=self.component_event_params,
            callable_kinds=dict(self.callable_kinds),
            callable_return_kinds=self.callable_return_kinds,
            legacy_container_names=self.legacy_container_names,
            mount_helper_names=self.mount_helper_names,
            event_handler_type_names=self.event_handler_type_names,
            dirty_by_name=self.dirty_by_name if dirty_by_name is None else dirty_by_name,
            in_class_scope=self.in_class_scope,
            context_name=self.context_name if context_name is None else context_name,
            shared=self.shared,
            local_names=self.local_names,
        )


@dataclass(frozen=True, slots=True)
class _PackedNativeComponentSpec:
    factory: ast.expr
    kind_keyword: ast.keyword


@dataclass(slots=True)
class _SlotExprCallSiteSpec:
    call_id: str
    slot_id_expr: ast.expr
    slot_setup: list[ast.stmt]
    func_provider_expr: ast.expr
    args_lambda: ast.Lambda
    dirt_args_lambda: ast.Lambda


def _collect_packed_native_helper_names(body: list[ast.stmt]) -> set[str]:
    return {
        statement.name
        for statement in body
        if isinstance(statement, ast.FunctionDef) and _is_packed_native_helper(statement)
    }


def _is_packed_native_helper(function: ast.FunctionDef) -> bool:
    if function.name != "__element":
        return False
    if function.args.vararg is not None or function.args.kwarg is not None:
        return False
    if len(function.args.kwonlyargs) != 2:
        return False
    kind_arg, kwds_arg = function.args.kwonlyargs
    if kind_arg.arg != "kind" or kwds_arg.arg != "kwds":
        return False
    return _is_dict_annotation(kwds_arg.annotation)


def _is_dict_annotation(annotation: ast.expr | None) -> bool:
    if annotation is None:
        return False
    if isinstance(annotation, ast.Name):
        return annotation.id in {"dict", "Dict"}
    if isinstance(annotation, ast.Subscript):
        return _is_dict_annotation(annotation.value)
    if isinstance(annotation, ast.Attribute):
        return annotation.attr == "Dict"
    return False


def _packed_native_component_spec(
    original: ast.FunctionDef,
    *,
    packed_native_helper_names: set[str],
    qual_prefix: str,
) -> _PackedNativeComponentSpec | None:
    if len(original.body) != 1 or not isinstance(original.body[0], ast.Expr):
        return None
    call = original.body[0].value
    if not isinstance(call, ast.Call) or not _is_call_native_expr(call):
        return None
    if call.args:
        return None
    if not isinstance(call.func, ast.Call) or not call.func.args:
        return None
    factory = call.func.args[0]
    if not _is_packed_native_factory(factory, packed_native_helper_names=packed_native_helper_names):
        return None

    param_names = set(_function_parameter_names(original, qual_prefix=qual_prefix))
    kind_keyword: ast.keyword | None = None
    for keyword in call.keywords:
        if keyword.arg == "kind":
            kind_keyword = copy.deepcopy(keyword)
            continue
        if keyword.arg is None:
            return None
        if keyword.arg not in param_names:
            return None
        if not isinstance(keyword.value, ast.Name) or keyword.value.id != keyword.arg:
            return None
    if kind_keyword is None:
        return None
    return _PackedNativeComponentSpec(factory=copy.deepcopy(factory), kind_keyword=kind_keyword)


def _is_packed_native_factory(
    factory: ast.expr,
    *,
    packed_native_helper_names: set[str],
) -> bool:
    if isinstance(factory, ast.Name):
        return factory.id in packed_native_helper_names
    if isinstance(factory, ast.Attribute):
        return factory.attr in packed_native_helper_names
    return False


def _function_parameter_names(function: ast.FunctionDef, *, qual_prefix: str) -> tuple[str, ...]:
    return tuple(argument.arg for argument in _source_parameters(function, qual_prefix=qual_prefix))


def _source_parameters(function: ast.FunctionDef, *, qual_prefix: str) -> list[ast.arg]:
    """Named parameters a caller supplies: the method receiver is dropped
    from whichever positional list holds it."""
    positional = [*function.args.posonlyargs, *function.args.args]
    if _method_kind(function, qual_prefix=qual_prefix) in {"instance", "class"} and positional:
        positional = positional[1:]
    return [*positional, *function.args.kwonlyargs]


def _next_call_site_id(shared: _LoweringShared) -> int:
    call_site_id = shared.call_site_index
    shared.call_site_index += 1
    return call_site_id


def _lower_packed_native_component_body(
    original: ast.FunctionDef,
    *,
    factory: ast.expr,
    kind_keyword: ast.keyword,
    state_call_site_shared: _LoweringShared,
) -> list[ast.stmt]:
    call_site_id = _next_call_site_id(state_call_site_shared)
    lowered = ast.Expr(
        value=ast.Call(
            func=ast.Attribute(
                value=ast.Name(id="__pyr_ctx", ctx=ast.Load()),
                attr="call_native",
                ctx=ast.Load(),
            ),
            args=[copy.deepcopy(factory)],
            keywords=[
                copy.deepcopy(kind_keyword),
                ast.keyword(
                    arg="kwds",
                    value=ast.Name(id="kwds", ctx=ast.Load()),
                ),
                ast.keyword(arg="__pyr_call_site_id", value=ast.Constant(call_site_id)),
            ],
        )
    )
    return [copy_reason_location(lowered, original)]


def lower_module_plan(plan: ModuleTransformPlan) -> ast.Module:
    if not plan.component_plans:
        module_ast = copy.deepcopy(plan.module_ast)
        ast.fix_missing_locations(module_ast)
        return module_ast

    reactive_decorator_names, slotted_decorator_names, event_handler_type_names = _collect_source_api_aliases(
        plan.module_ast
    )
    mount_helper_names = _collect_mount_helper_names(plan.module_ast)
    shared = _LoweringShared(hoist_slots=True)
    component_plans = {component.public_name: component for component in plan.component_plans}
    (
        imported_slotted_names,
        imported_component_names,
        imported_component_param_names,
        imported_component_event_params,
        imported_return_kinds,
    ) = _collect_imported_annotated_symbols(plan.module_ast, package=_module_package(plan))
    slotted_helper_names = _collect_slotted_helper_names(
        plan.module_ast,
        slotted_decorator_names=slotted_decorator_names,
    )
    slotted_helper_names.update(imported_slotted_names)
    component_param_names = {
        component.public_name: _component_parameter_names(component)
        for component in plan.component_plans
    }
    component_param_names.update(imported_component_param_names)
    component_event_params = {
        component.public_name: _parameter_event_names(
            component.node,
            event_handler_type_names=event_handler_type_names,
        )
        for component in plan.component_plans
    }
    component_event_params.update(imported_component_event_params)
    for node in plan.module_ast.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        event_names = _parameter_event_names(
            node,
            event_handler_type_names=event_handler_type_names,
        )
        if event_names:
            component_param_names.setdefault(
                node.name,
                tuple(
                    argument.arg
                    for argument in [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs]
                ),
            )
            component_event_params.setdefault(node.name, event_names)
    callable_return_kinds = _collect_local_callable_return_kinds(plan.module_ast)
    callable_return_kinds.update(imported_return_kinds)
    # ``View.cell(...)`` names a method component directly; components local
    # to a function body are not reachable by a dotted name.
    top_level_component_names = {
        component.public_name
        for component in plan.component_plans
        if "<locals>" not in component.public_name.split(".")
    }
    top_level_component_names.update(imported_component_names)
    legacy_container_names = _collect_legacy_container_names(plan.module_ast)

    new_body = _rewrite_body(
        plan.module_ast.body,
        component_plans=component_plans,
        reactive_decorator_names=reactive_decorator_names,
        slotted_helper_names=slotted_helper_names,
        top_level_component_names=top_level_component_names,
        component_param_names=component_param_names,
        component_event_params=component_event_params,
        callable_return_kinds=callable_return_kinds,
        legacy_container_names=legacy_container_names,
        mount_helper_names=mount_helper_names,
        event_handler_type_names=event_handler_type_names,
        module_name=plan.module_name,
        qual_prefix="",
        in_class_scope=False,
        shared=shared,
    )
    new_body = _inject_module_scaffold(new_body, slot_declarations=shared.slot_declarations)
    module_ast = ast.Module(
        body=new_body,
        type_ignores=copy.deepcopy(plan.module_ast.type_ignores),
    )
    ast.fix_missing_locations(module_ast)
    return module_ast


def lower_component(plan: ComponentTransformPlan) -> ast.FunctionDef | ast.AsyncFunctionDef:
    if isinstance(plan.node, ast.AsyncFunctionDef):
        raise error_from_node(
            plan.node,
            code="PYR-E-ASYNC-UNSUPPORTED",
            message="Phase 03 does not yet lower async @pyrolyze functions",
            module_name=plan.public_name,
            suggested_fix="rewrite_as_sync_phase3",
        )

    private_function, _wrapper = _lower_component_definition(
        plan,
        reactive_decorator_names=set(_REACTIVE_DECORATORS),
        slotted_helper_names=set(),
        top_level_component_names=set(),
        component_param_names={plan.public_name: _component_parameter_names(plan)},
        component_event_params={
            plan.public_name: _parameter_event_names(
                plan.node,
                event_handler_type_names=set(_EVENT_HANDLER_TYPES),
            )
        },
        callable_return_kinds={},
        legacy_container_names=set(),
        mount_helper_names=set(_MOUNT_HELPERS),
        event_handler_type_names=set(_EVENT_HANDLER_TYPES),
        packed_native_helper_names=set(),
        module_name=plan.public_name,
        qual_prefix="",
        in_class_scope=False,
        shared=_LoweringShared(hoist_slots=False),
    )
    ast.fix_missing_locations(private_function)
    return private_function


def lower_statement_group(group: list[ast.stmt]) -> list[ast.stmt]:
    lowered = copy.deepcopy(group)
    for statement in lowered:
        ast.fix_missing_locations(statement)
    return lowered


def _rewrite_body(
    body: list[ast.stmt],
    *,
    component_plans: dict[str, ComponentTransformPlan],
    reactive_decorator_names: set[str],
    slotted_helper_names: set[str],
    top_level_component_names: set[str],
    component_param_names: dict[str, tuple[str, ...]],
    component_event_params: dict[str, frozenset[str]],
    callable_return_kinds: dict[str, str],
    legacy_container_names: set[str],
    mount_helper_names: set[str],
    event_handler_type_names: set[str],
    module_name: str,
    qual_prefix: str,
    in_class_scope: bool,
    shared: _LoweringShared,
) -> list[ast.stmt]:
    rewritten: list[ast.stmt] = []
    packed_native_helper_names = _collect_packed_native_helper_names(body)
    for statement in body:
        if isinstance(statement, ast.ClassDef):
            class_copy = copy.deepcopy(statement)
            class_prefix = _qualified_name(qual_prefix, statement.name)
            class_copy.body = _rewrite_body(
                statement.body,
                component_plans=component_plans,
                reactive_decorator_names=reactive_decorator_names,
                slotted_helper_names=slotted_helper_names,
                top_level_component_names=top_level_component_names,
                component_param_names=component_param_names,
                component_event_params=component_event_params,
                callable_return_kinds=callable_return_kinds,
                legacy_container_names=legacy_container_names,
                mount_helper_names=mount_helper_names,
                event_handler_type_names=event_handler_type_names,
                module_name=module_name,
                qual_prefix=class_prefix,
                in_class_scope=True,
                shared=shared,
            )
            rewritten.append(class_copy)
            continue

        if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
            qualified_name = _qualified_name(qual_prefix, statement.name)
            component_plan = component_plans.get(qualified_name)
            if component_plan is None:
                function_copy = copy.deepcopy(statement)
                function_copy.body = _rewrite_body(
                    statement.body,
                    component_plans=component_plans,
                    reactive_decorator_names=reactive_decorator_names,
                    slotted_helper_names=slotted_helper_names,
                    top_level_component_names=top_level_component_names,
                    component_param_names=component_param_names,
                    component_event_params=component_event_params,
                    callable_return_kinds=callable_return_kinds,
                    legacy_container_names=legacy_container_names,
                    mount_helper_names=mount_helper_names,
                    event_handler_type_names=event_handler_type_names,
                    module_name=module_name,
                    qual_prefix=f"{qualified_name}.<locals>",
                    in_class_scope=in_class_scope,
                    shared=shared,
                )
                rewritten.append(function_copy)
                continue
            private_function, wrapper = _lower_component_definition(
                component_plan,
                reactive_decorator_names=reactive_decorator_names,
                slotted_helper_names=slotted_helper_names,
                top_level_component_names=top_level_component_names,
                component_param_names=component_param_names,
                component_event_params=component_event_params,
                callable_return_kinds=callable_return_kinds,
                legacy_container_names=legacy_container_names,
                mount_helper_names=mount_helper_names,
                event_handler_type_names=event_handler_type_names,
                packed_native_helper_names=packed_native_helper_names,
                module_name=module_name,
                qual_prefix=qual_prefix,
                in_class_scope=in_class_scope,
                shared=shared,
            )
            rewritten.extend([private_function, wrapper])
            continue

        rewritten.append(copy.deepcopy(statement))

    return rewritten


def _lower_component_definition(
    plan: ComponentTransformPlan,
    *,
    reactive_decorator_names: set[str],
    slotted_helper_names: set[str],
    top_level_component_names: set[str],
    component_param_names: dict[str, tuple[str, ...]],
    component_event_params: dict[str, frozenset[str]],
    callable_return_kinds: dict[str, str],
    legacy_container_names: set[str],
    mount_helper_names: set[str],
    event_handler_type_names: set[str],
    packed_native_helper_names: set[str],
    module_name: str,
    qual_prefix: str,
    in_class_scope: bool,
    shared: _LoweringShared,
) -> tuple[ast.FunctionDef, ast.FunctionDef]:
    original = plan.node
    if isinstance(original, ast.AsyncFunctionDef):
        raise error_from_node(
            original,
            code="PYR-E-ASYNC-UNSUPPORTED",
            message="Phase 03 does not yet lower async @pyrolyze functions",
            module_name=module_name,
            suggested_fix="rewrite_as_sync_phase3",
        )

    private_function = copy.deepcopy(original)
    private_function.name = plan.generated_private_name
    private_function.decorator_list = []
    packed_native_spec = _packed_native_component_spec(
        original,
        packed_native_helper_names=packed_native_helper_names,
        qual_prefix=qual_prefix,
    )
    private_function.args = _private_args_for_component(
        original,
        qual_prefix=qual_prefix,
        packed_native=packed_native_spec is not None,
    )
    if packed_native_spec is not None:
        private_body = _lower_packed_native_component_body(
            original,
            factory=packed_native_spec.factory,
            kind_keyword=packed_native_spec.kind_keyword,
            state_call_site_shared=shared,
        )
    else:
        private_body = _lower_component_body(
            original,
            reactive_decorator_names=reactive_decorator_names,
            slotted_helper_names=slotted_helper_names,
            top_level_component_names=top_level_component_names,
            component_param_names=component_param_names,
            component_event_params=component_event_params,
            callable_return_kinds=callable_return_kinds,
            legacy_container_names=legacy_container_names,
            mount_helper_names=mount_helper_names,
            event_handler_type_names=event_handler_type_names,
            module_name=module_name,
            qual_prefix=qual_prefix,
            in_class_scope=in_class_scope,
            shared=shared,
        )
    private_function.body = [
        copy_reason_location(
            _build_pass_scope(private_body),
            original,
        )
    ]
    private_function.returns = None

    wrapper = copy.deepcopy(original)
    wrapper.decorator_list = _wrapper_decorators_for_component(
        original,
        plan,
        reactive_decorator_names=reactive_decorator_names,
        in_class_scope=in_class_scope,
        packed_kwarg_param_names=_component_parameter_names(plan) if packed_native_spec is not None else (),
    )
    wrapper.body = [
        copy_reason_location(
            ast.Raise(
                exc=ast.Call(
                    func=_support_reference(
                        "__pyr_CallFromNonPyrolyzeContext",
                        in_class_scope=bool(qual_prefix),
                    ),
                    args=[ast.Constant(plan.public_name)],
                    keywords=[],
                ),
                cause=None,
            ),
            original,
        )
    ]

    ast.copy_location(private_function, original)
    ast.copy_location(wrapper, original)
    return private_function, wrapper


def _lower_component_body(
    component: ast.FunctionDef,
    *,
    reactive_decorator_names: set[str],
    slotted_helper_names: set[str],
    top_level_component_names: set[str],
    component_param_names: dict[str, tuple[str, ...]],
    component_event_params: dict[str, frozenset[str]],
    callable_return_kinds: dict[str, str],
    legacy_container_names: set[str],
    mount_helper_names: set[str],
    event_handler_type_names: set[str],
    module_name: str,
    qual_prefix: str,
    in_class_scope: bool,
    shared: _LoweringShared,
) -> list[ast.stmt]:
    receiver_aliases = _receiver_component_aliases(
        component,
        qual_prefix=qual_prefix,
        component_names=top_level_component_names,
    )
    if receiver_aliases:
        top_level_component_names = {*top_level_component_names, *receiver_aliases}
        component_param_names = {
            **component_param_names,
            **{
                alias: component_param_names[target]
                for alias, target in receiver_aliases.items()
                if target in component_param_names
            },
        }
        component_event_params = {
            **component_event_params,
            **{
                alias: component_event_params[target]
                for alias, target in receiver_aliases.items()
                if target in component_event_params
            },
        }
    state = _LoweringState(
        module_name=module_name,
        reactive_decorator_names=reactive_decorator_names,
        slotted_helper_names=slotted_helper_names,
        top_level_component_names=top_level_component_names,
        component_param_names=component_param_names,
        component_event_params=component_event_params,
        callable_kinds=_parameter_callable_kinds(component),
        callable_return_kinds=callable_return_kinds,
        legacy_container_names=legacy_container_names,
        mount_helper_names=mount_helper_names,
        event_handler_type_names=event_handler_type_names,
        dirty_by_name=_initial_dirty_map(component, qual_prefix=qual_prefix),
        in_class_scope=in_class_scope,
        context_name="__pyr_ctx",
        shared=shared,
        local_names=_component_local_names(component, qual_prefix=qual_prefix),
    )
    body = list(component.body)
    if body and isinstance(body[-1], ast.Return) and body[-1].value is None:
        # Only a trailing bare ``return`` is a no-op; any other one exits early.
        body.pop()
    lowered = _lower_block(body, state=state)
    lowered = [_initialize_dm_statement(), *lowered]
    if not lowered:
        lowered.append(ast.Pass())
    return lowered


def _receiver_component_aliases(
    component: ast.FunctionDef,
    *,
    qual_prefix: str,
    component_names: set[str],
) -> dict[str, str]:
    """Map ``self.row`` / ``cls.row`` to the sibling method component ``View.row``."""
    if _method_kind(component, qual_prefix=qual_prefix) not in {"instance", "class"}:
        return {}
    positional = [*component.args.posonlyargs, *component.args.args]
    if not positional:
        return {}
    receiver = positional[0].arg
    member_prefix = f"{qual_prefix}."
    return {
        f"{receiver}.{name[len(member_prefix):]}": name
        for name in component_names
        if name.startswith(member_prefix) and "." not in name[len(member_prefix):]
    }


def _lower_block(
    body: list[ast.stmt],
    *,
    state: _LoweringState,
) -> list[ast.stmt]:
    lowered: list[ast.stmt] = []
    for statement in body:
        lowered.extend(_lower_statement(statement, state=state))
    return lowered


def _lower_statement(statement: ast.stmt, *, state: _LoweringState) -> list[ast.stmt]:
    if isinstance(statement, ast.Pass):
        return []
    if isinstance(statement, ast.If):
        return _lower_if(statement, state=state)
    if isinstance(statement, ast.For):
        return _lower_keyed_for(statement, state=state)
    if isinstance(statement, ast.With):
        return _lower_container_with(statement, state=state)
    if isinstance(statement, (ast.AsyncFor, ast.While, ast.AsyncWith, ast.Try, ast.Match)):
        raise error_from_node(
            statement,
            code="PYR-E-PHASE4-STRUCTURE",
            message="Phase 04 does not yet lower this control-flow form",
            module_name=state.module_name,
            suggested_fix="defer_to_later_phase",
        )
    if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)) and _is_reactive_component(
        statement,
        reactive_decorator_names=state.reactive_decorator_names,
    ):
        raise error_from_node(
            statement,
            code="PYR-E-PHASE4-NESTED-COMPONENT",
            message="Phase 04 does not yet lower nested @pyrolyze definitions",
            module_name=state.module_name,
            suggested_fix="defer_to_later_phase",
        )
    # Walrus targets bind once the statement has run, so their dirt is
    # recorded after it (before it would read the previous render's values).
    walrus_pairs = (
        []
        if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Return, ast.Raise))
        else _walrus_dirt_pairs(statement, state=state)
    )
    lowered = _lower_simple_statement(statement, state=state)
    return [*lowered, *_record_bindings(walrus_pairs, state=state, reason=statement)]


def _lower_simple_statement(statement: ast.stmt, *, state: _LoweringState) -> list[ast.stmt]:
    if isinstance(statement, ast.Assign):
        return _lower_assign(statement, state=state)
    if isinstance(statement, ast.AnnAssign):
        return _lower_ann_assign(statement, state=state)
    if isinstance(statement, ast.AugAssign):
        return _lower_aug_assign(statement, state=state)
    if isinstance(statement, ast.Delete):
        return _lower_delete(statement, state=state)
    if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call):
        return _lower_expr_call(statement, state=state)
    if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        # A nested definition is as dirty as the enclosing locals it reads.
        # The expression is evaluated where the name is used, so a closure
        # over a name rebound after the ``def`` still sees the latest dirt.
        state.dirty_by_name[statement.name] = _closure_dirty_expr(statement, state=state)
        return [copy.deepcopy(statement)]
    if isinstance(statement, (ast.Import, ast.ImportFrom)):
        for name in _scope_bound_names([statement]):
            state.dirty_by_name[name] = ast.Constant(False)
        return [copy.deepcopy(statement)]

    return [copy.deepcopy(statement)]


def _lower_if(statement: ast.If, *, state: _LoweringState) -> list[ast.stmt]:
    test_bindings = _record_bindings(
        _walrus_dirt_pairs(statement.test, state=state),
        state=state,
        reason=statement,
    )
    branch_bound = [
        name
        for name in _scope_bound_names([*statement.body, *statement.orelse])
        if name in state.local_names
    ]
    if any(name in branch_bound for name in _loaded_names([statement.test])):
        # The branches rebind what the test reads; its dirt after the ``if``
        # no longer describes the choice that was made.
        test_dirt: ast.expr = ast.Constant(True)
    else:
        test_dirt = _dirty_expr_for_value(statement.test, state.dirty_by_name, state.local_names)
    body_state = state.child(dirty_by_name=dict(state.dirty_by_name))
    orelse_state = state.child(dirty_by_name=dict(state.dirty_by_name))
    body = _lower_block(statement.body, state=body_state)
    orelse = _lower_block(statement.orelse, state=orelse_state)
    if test_bindings:
        body = [*copy.deepcopy(test_bindings), *body]
        orelse = [*copy.deepcopy(test_bindings), *orelse]
    # Either branch may have run: a name keeps every dirt it could have.
    _merge_branch_dirt(
        state.dirty_by_name,
        [body_state.dirty_by_name, orelse_state.dirty_by_name],
        local_names=state.local_names,
    )
    lowered = ast.If(
        test=copy.deepcopy(statement.test),
        body=body or [ast.Pass()],
        orelse=orelse,
    )
    # Which branch ran is itself an input: a name bound under the test is
    # dirty whenever the test is.
    control_pairs: list[tuple[str, ast.expr]] = []
    if not _is_false_expr(test_dirt):
        for name in branch_bound:
            name_dirt = _dirt_for_name(name, state.dirty_by_name, state.local_names)
            if name_dirt is not None:
                control_pairs.append((name, _or_expression([name_dirt, copy.deepcopy(test_dirt)])))
    return [
        copy_reason_location(lowered, statement),
        *_record_bindings(control_pairs, state=state, reason=statement),
    ]


def _lower_container_with(statement: ast.With, *, state: _LoweringState) -> list[ast.stmt]:
    if len(statement.items) != 1:
        raise error_from_node(
            statement,
            code="PYR-E-PHASE4-WITH-SHAPE",
            message="Phase 04 only supports single-item with statements in render scope",
            module_name=state.module_name,
            suggested_fix="split_with_items",
        )

    item = statement.items[0]
    if item.optional_vars is not None:
        if isinstance(item.context_expr, ast.Call) and _is_pyrolyze_sensitive_call(item.context_expr, state=state):
            raise error_from_node(
                statement,
                code="PYR-E-PHASE4-WITH-AS",
                message="'with ... as ...' is ordinary Python context-manager syntax and cannot target PyRolyze helpers",
                module_name=state.module_name,
                suggested_fix="remove_as_or_use_plain_context_manager",
            )
        context_dirt = _dirty_expr_for_value(item.context_expr, state.dirty_by_name, state.local_names)
        as_pairs = [
            *_walrus_dirt_pairs(item.context_expr, state=state),
            *_target_dirt_pairs(item.optional_vars, None, context_dirt, state=state),
        ]
        as_bindings = _record_bindings(as_pairs, state=state, reason=statement)
        lowered = copy.deepcopy(statement)
        lowered.body = [*as_bindings, *_lower_block(statement.body, state=state)]
        return [copy_reason_location(lowered, statement)]
    if not isinstance(item.context_expr, ast.Call):
        raise error_from_node(
            statement,
            code="PYR-E-PHASE4-WITH-SHAPE",
            message="'with expr:' without 'as' is reserved for PyRolyze container syntax",
            module_name=state.module_name,
            suggested_fix="use_container_helper_without_as",
        )

    slot_index, slot_name, slot_setup = state.next_slot_id(reason=statement)
    context_expr = cast(ast.Call, item.context_expr)
    if _is_app_context_override_call(context_expr):
        return _lower_app_context_override_with(
            statement,
            slot_index=slot_index,
            slot_name=slot_name,
            slot_setup=slot_setup,
            call=context_expr,
            state=state,
        )
    if not _is_container_candidate_call(context_expr, state=state):
        raise error_from_node(
            statement,
            code="PYR-E-PHASE4-WITH-CONTAINER",
            message="'with expr:' without 'as' is reserved for PyRolyze container syntax",
            module_name=state.module_name,
            suggested_fix="use_plain_context_manager_with_as",
    )
    container_ctx_name = _context_name_for_slot(slot_index)
    container_handle_name = f"{container_ctx_name}_h"
    pre_body_dirt = dict(state.dirty_by_name)
    child_state = state.child(context_name=container_ctx_name)
    lowered_body = _lower_block(statement.body, state=child_state)
    call_name = _call_name(context_expr)
    param_names = state.component_param_names.get(call_name) if call_name is not None else None
    event_param_names = state.component_event_params.get(call_name, frozenset()) if call_name is not None else frozenset()
    dirty_keywords: list[ast.keyword] = []
    extra_dirty_keywords: list[ast.keyword] = []
    if param_names is not None:
        dirty_keywords = _param_dirty_keywords(context_expr, param_names, state=state)
    else:
        extra_dirty_keywords = [
            ast.keyword(arg="_pyr_param_names", value=ast.Constant(None)),
            ast.keyword(
                arg="_pyr_args_dirty",
                value=ast.Tuple(
                    elts=[_dirty_expr_for_value(arg, state.dirty_by_name, state.local_names) for arg in context_expr.args],
                    ctx=ast.Load(),
                ),
            ),
            ast.keyword(
                arg="_pyr_kwargs_dirty",
                value=ast.Dict(
                    keys=[ast.Constant(keyword.arg) for keyword in context_expr.keywords if keyword.arg is not None],
                    values=[
                        _dirty_expr_for_value(keyword.value, state.dirty_by_name, state.local_names)
                        for keyword in context_expr.keywords
                        if keyword.arg is not None
                    ],
                ),
            ),
        ]

    event_slot_setup, lowered_args, lowered_keywords = _lower_eventful_call_arguments(
        args=list(context_expr.args),
        keywords=list(context_expr.keywords),
        param_names=param_names,
        event_param_names=event_param_names,
        state=state,
        reason=statement,
    )
    container_call_expr = ast.Call(
        func=ast.Attribute(
            value=state.context_ref(),
            attr="container_call",
            ctx=ast.Load(),
        ),
        args=[
            slot_name,
            copy.deepcopy(context_expr.func),
            *lowered_args,
        ],
        keywords=[
            *lowered_keywords,
            ast.keyword(
                arg="dirty_state",
                value=ast.Call(
                    func=_support_reference("__pyr_dirtyof", in_class_scope=state.in_class_scope),
                    args=[],
                    keywords=dirty_keywords,
                ),
            ),
            *extra_dirty_keywords,
        ],
    )
    container_with = ast.With(
        items=[
            ast.withitem(
                context_expr=ast.Name(id=container_handle_name, ctx=ast.Load()),
                optional_vars=ast.Name(id=container_ctx_name, ctx=ast.Store()),
            )
        ],
        body=lowered_body or [ast.Pass()],
    )
    guard = _or_expression(
        [
            _dirty_expr_for_value(context_expr, state.dirty_by_name, state.local_names),
            _dirty_expr_for_statements(statement.body, pre_body_dirt, state.local_names),
            ast.Call(
                func=ast.Attribute(
                    value=state.context_ref(),
                    attr="slot_needs_execution",
                    ctx=ast.Load(),
                ),
                args=[slot_name],
                keywords=[],
            ),
        ]
    )
    lowered = ast.If(
        test=guard,
        body=[
            ast.If(
                test=ast.NamedExpr(
                    target=ast.Name(id=container_handle_name, ctx=ast.Store()),
                    value=container_call_expr,
                ),
                body=[container_with],
                orelse=[],
            )
        ],
        orelse=_retain_slot(state, slot_name),
    )
    return [*slot_setup, *event_slot_setup, copy_reason_location(lowered, statement)]


def _lower_mount_with(
    statement: ast.With,
    *,
    slot_index: int,
    slot_name: ast.expr,
    slot_setup: list[ast.stmt],
    call: ast.Call,
    state: _LoweringState,
) -> list[ast.stmt]:
    if call.keywords:
        raise error_from_node(
            statement,
            code="PYR-E-MOUNT-KEYWORDS",
            message="mount(...) accepts selector terms as positional arguments only",
            module_name=state.module_name,
            suggested_fix="pass_selector_values_positionally",
        )

    mount_ctx_name = _context_name_for_slot(slot_index)
    pre_body_dirt = dict(state.dirty_by_name)
    child_state = state.child(context_name=mount_ctx_name)
    lowered_body = _lower_block(statement.body, state=child_state)
    directive_with = ast.With(
        items=[
            ast.withitem(
                context_expr=ast.Call(
                    func=ast.Attribute(
                        value=state.context_ref(),
                        attr="open_directive",
                        ctx=ast.Load(),
                    ),
                    args=[
                        slot_name,
                        _support_reference(
                            "__pyr_validate_mount_selectors",
                            in_class_scope=state.in_class_scope,
                        ),
                        *copy.deepcopy(call.args),
                    ],
                    keywords=[],
                ),
                optional_vars=ast.Name(id=mount_ctx_name, ctx=ast.Store()),
            )
        ],
        body=lowered_body or [ast.Pass()],
    )
    guard = _or_expression(
        [
            _dirty_expr_for_value(call, state.dirty_by_name, state.local_names),
            _dirty_expr_for_statements(statement.body, pre_body_dirt, state.local_names),
            ast.Call(
                func=ast.Attribute(
                    value=state.context_ref(),
                    attr="slot_needs_execution",
                    ctx=ast.Load(),
                ),
                args=[slot_name],
                keywords=[],
            ),
        ]
    )
    lowered = ast.If(test=guard, body=[directive_with], orelse=_retain_slot(state, slot_name))
    return [*slot_setup, copy_reason_location(lowered, statement)]


def _lower_app_context_override_with(
    statement: ast.With,
    *,
    slot_index: int,
    slot_name: ast.expr,
    slot_setup: list[ast.stmt],
    call: ast.Call,
    state: _LoweringState,
) -> list[ast.stmt]:
    if call.keywords:
        raise error_from_node(
            statement,
            code="PYR-E-APP-CONTEXT-OVERRIDE-KEYWORDS",
            message="app_context_override[...] accepts override values as positional arguments only",
            module_name=state.module_name,
            suggested_fix="pass_override_values_positionally",
        )

    keys = _app_context_override_key_exprs(call, state=state, error_node=statement)
    has_starred_args = any(isinstance(arg, ast.Starred) for arg in call.args)
    if not has_starred_args and len(call.args) != len(keys):
        raise error_from_node(
            statement,
            code="PYR-E-APP-CONTEXT-OVERRIDE-ARITY",
            message="app_context_override[...] requires the same number of values as fixed keys",
            module_name=state.module_name,
            suggested_fix="match_override_key_value_arity",
        )

    override_ctx_name = _context_name_for_slot(slot_index)
    pre_body_dirt = dict(state.dirty_by_name)
    child_state = state.child(context_name=override_ctx_name)
    lowered_body = _lower_block(statement.body, state=child_state)
    keys_tuple = ast.Tuple(elts=[copy.deepcopy(key) for key in keys], ctx=ast.Load())
    override_with = ast.With(
        items=[
            ast.withitem(
                context_expr=ast.Call(
                    func=ast.Attribute(
                        value=state.context_ref(),
                        attr="open_app_context_override",
                        ctx=ast.Load(),
                    ),
                    args=[
                        slot_name,
                        keys_tuple,
                        *copy.deepcopy(call.args),
                    ],
                    keywords=[],
                ),
                optional_vars=ast.Name(id=override_ctx_name, ctx=ast.Store()),
            )
        ],
        body=lowered_body or [ast.Pass()],
    )
    guard = _or_expression(
        [
            _dirty_expr_for_value(call, state.dirty_by_name, state.local_names),
            _dirty_expr_for_statements(statement.body, pre_body_dirt, state.local_names),
            ast.Call(
                func=ast.Attribute(
                    value=state.context_ref(),
                    attr="slot_needs_execution",
                    ctx=ast.Load(),
                ),
                args=[slot_name],
                keywords=[],
            ),
        ]
    )
    lowered = ast.If(test=guard, body=[override_with], orelse=_retain_slot(state, slot_name))
    return [*slot_setup, copy_reason_location(lowered, statement)]


def _lower_keyed_for(statement: ast.For, *, state: _LoweringState) -> list[ast.stmt]:
    if statement.orelse:
        raise error_from_node(
            statement,
            code="PYR-E-PHASE4-FOR-ELSE",
            message="Phase 04 does not yet lower for-else in render scope",
            module_name=state.module_name,
            suggested_fix="remove_for_else",
        )
    if not _is_keyed_call(statement.iter):
        raise error_from_node(
            statement,
            code="PYR-E-MISSING-KEY",
            message="Mutable loop must use keyed(items, key=...)",
            module_name=state.module_name,
            suggested_fix="use_keyed_loop",
        )

    iter_call = cast(ast.Call, statement.iter)
    if not iter_call.args:
        raise error_from_node(
            statement,
            code="PYR-E-PHASE4-KEYED-SHAPE",
            message="keyed(...) must receive the iterable as its first argument",
            module_name=state.module_name,
            suggested_fix="pass_items_to_keyed",
        )
    key_arg = _keyed_key_arg(iter_call)
    if key_arg is None:
        raise error_from_node(
            statement,
            code="PYR-E-MISSING-KEY",
            message="Mutable loop must use keyed(items, key=...)",
            module_name=state.module_name,
            suggested_fix="use_keyed_loop",
        )

    slot_index, slot_name, slot_setup = state.next_slot_id(reason=statement)
    item_ctx_name = _keyed_context_name_for_slot(slot_index)
    loop_dirty_by_name = {
        **state.dirty_by_name,
        **_dirty_state_bindings(statement.target, module_name=state.module_name, reason=statement),
    }
    loop_state = state.child(
        context_name=item_ctx_name,
        dirty_by_name=dict(loop_dirty_by_name),
    )
    lowered_body = _lower_block(statement.body, state=loop_state)
    current_assignments = _build_loop_current_assignments(
        statement.target,
        item_ctx_name=item_ctx_name,
        module_name=state.module_name,
        reason=statement,
    )
    item_guard = _or_expression(
        [
            _dirty_expr_for_value(iter_call.args[0], state.dirty_by_name, state.local_names),
            _dirty_expr_for_value(key_arg, state.dirty_by_name, state.local_names),
            _dirty_expr_for_statements(statement.body, loop_dirty_by_name, state.local_names),
            ast.Call(
                func=ast.Attribute(
                    value=ast.Name(id=item_ctx_name, ctx=ast.Load()),
                    attr="visit_self_and_dirty",
                    ctx=ast.Load(),
                ),
                args=[],
                keywords=[],
            ),
        ]
    )
    loop_for = ast.For(
        target=ast.Name(id=item_ctx_name, ctx=ast.Store()),
        iter=ast.Call(
            func=ast.Attribute(
                value=state.context_ref(),
                attr="keyed_loop",
                ctx=ast.Load(),
            ),
            args=[slot_name, copy.deepcopy(iter_call.args[0])],
            keywords=[ast.keyword(arg="key_fn", value=copy.deepcopy(key_arg))],
        ),
        body=[
            ast.With(
                items=[
                    ast.withitem(
                        context_expr=ast.Call(
                            func=ast.Attribute(
                                value=ast.Name(id=item_ctx_name, ctx=ast.Load()),
                                attr="pass_scope",
                                ctx=ast.Load(),
                            ),
                            args=[],
                            keywords=[],
                        ),
                        optional_vars=None,
                    )
                ],
                body=[
                    *current_assignments,
                    ast.If(
                        test=ast.UnaryOp(op=ast.Not(), operand=item_guard),
                        body=[ast.Continue()],
                        orelse=[],
                    ),
                    *lowered_body,
                ],
            )
        ],
        orelse=[],
    )
    guard = _or_expression(
        [
            _dirty_expr_for_value(iter_call.args[0], state.dirty_by_name, state.local_names),
            _dirty_expr_for_value(key_arg, state.dirty_by_name, state.local_names),
            _dirty_expr_for_statements(
                statement.body,
                state.dirty_by_name,
                state.local_names,
                also_bound=tuple(_bound_names(statement.target)),
            ),
            ast.Call(
                func=ast.Attribute(
                    value=state.context_ref(),
                    attr="slot_needs_execution",
                    ctx=ast.Load(),
                ),
                args=[slot_name],
                keywords=[],
            ),
        ]
    )
    loop_items_name = f"{item_ctx_name}_items"
    loop_scope = ast.With(
        items=[
            ast.withitem(
                context_expr=ast.Call(
                    func=_support_reference("__pyr_keyed_loop_scope", in_class_scope=state.in_class_scope),
                    args=[loop_for.iter],
                    keywords=[],
                ),
                optional_vars=ast.Name(id=loop_items_name, ctx=ast.Store()),
            )
        ],
        body=[loop_for],
    )
    loop_for.iter = ast.Name(id=loop_items_name, ctx=ast.Load())
    lowered = ast.If(test=guard, body=[loop_scope], orelse=_retain_slot(state, slot_name))
    return [*slot_setup, copy_reason_location(lowered, statement)]


def _lower_assign(statement: ast.Assign, *, state: _LoweringState) -> list[ast.stmt]:
    if len(statement.targets) != 1:
        return _lower_plain_assign(statement, state=state)

    target = statement.targets[0]
    if _contains_slot_expr_call(statement.value, state=state):
        if _contains_unsupported_slot_expr_form(statement.value, state=state):
            raise error_from_node(
                statement.value,
                code="PYR-E-PHASEC-SLOT-EXPR-FORM",
                message="slot-bearing expressions do not support walrus operators or comprehensions in Phase C",
                module_name=state.module_name,
                suggested_fix="simplify_slot_expression",
            )
        return _lower_slot_expr_assign(statement, target=target, value=statement.value, state=state)
    if isinstance(statement.value, ast.Call) and _is_slotted_helper_call(statement.value, state=state):
        return _lower_slotted_assign(statement, target=target, call=statement.value, state=state)

    _update_callable_kind_from_assignment(target, statement.value, state=state)
    return _lower_plain_assign(statement, state=state)


def _lower_plain_assign(statement: ast.Assign, *, state: _LoweringState) -> list[ast.stmt]:
    value_dirt = _dirty_expr_for_value(statement.value, state.dirty_by_name, state.local_names)
    pairs: list[tuple[str, ast.expr]] = []
    for target in statement.targets:
        pairs.extend(_target_dirt_pairs(target, statement.value, value_dirt, state=state))
    lowered: list[ast.stmt] = [copy.deepcopy(statement)]
    ast.copy_location(lowered[0], statement)
    lowered.extend(_record_bindings(pairs, state=state, reason=statement))
    return lowered


def _lower_aug_assign(statement: ast.AugAssign, *, state: _LoweringState) -> list[ast.stmt]:
    value_dirt = _dirty_expr_for_value(statement.value, state.dirty_by_name, state.local_names)
    if isinstance(statement.target, ast.Name):
        pairs = [
            (
                statement.target.id,
                _or_expression(
                    [
                        _dirt_for_name(statement.target.id, state.dirty_by_name, state.local_names)
                        or ast.Constant(False),
                        value_dirt,
                    ]
                ),
            )
        ]
    else:
        pairs = _target_dirt_pairs(statement.target, None, value_dirt, state=state)
    return [copy.deepcopy(statement), *_record_bindings(pairs, state=state, reason=statement)]


def _lower_ann_assign(statement: ast.AnnAssign, *, state: _LoweringState) -> list[ast.stmt]:
    if isinstance(statement.target, ast.Name):
        callable_kind = _callable_kind_from_annotation(statement.annotation)
        if callable_kind is not None:
            state.callable_kinds[statement.target.id] = callable_kind

    if statement.value is None:
        return [copy.deepcopy(statement)]

    synthetic_assign = ast.Assign(
        targets=[copy.deepcopy(statement.target)],
        value=copy.deepcopy(statement.value),
    )
    ast.copy_location(synthetic_assign, statement)
    return _lower_assign(synthetic_assign, state=state)


def _lower_slotted_assign(
    statement: ast.Assign,
    *,
    target: ast.expr,
    call: ast.Call,
    state: _LoweringState,
) -> list[ast.stmt]:
    _slot_index, slot_name, slot_setup = state.next_slot_id(reason=statement)
    call_expr = ast.Call(
        func=ast.Attribute(value=state.context_ref(), attr="call_plain", ctx=ast.Load()),
        args=[slot_name, copy.deepcopy(call.func), *[copy.deepcopy(arg) for arg in call.args]],
        keywords=[copy.deepcopy(keyword) for keyword in call.keywords],
    )

    names = _bound_names(target)
    if len(names) == 1 and isinstance(target, ast.Name):
        lowered_assign = ast.Assign(
            targets=[
                ast.Tuple(
                    elts=[
                        _dm_bind_store_target(target.id),
                        ast.Name(id=target.id, ctx=ast.Store()),
                    ],
                    ctx=ast.Store(),
                )
            ],
            value=call_expr,
        )
        state.dirty_by_name[target.id] = _dm_bind_attr(target.id)
    elif isinstance(target, ast.Tuple) and all(isinstance(element, ast.Name) for element in target.elts):
        dirty_tuple = ast.Tuple(
            elts=[_dm_bind_store_target(name) for name in names],
            ctx=ast.Store(),
        )
        value_tuple = ast.Tuple(
            elts=[ast.Name(id=name, ctx=ast.Store()) for name in names],
            ctx=ast.Store(),
        )
        call_expr.keywords.append(
            ast.keyword(
                arg="result_shape",
                value=ast.Tuple(
                    elts=[ast.Constant("tuple"), ast.Constant(len(names))],
                    ctx=ast.Load(),
                ),
            )
        )
        lowered_assign = ast.Assign(
            targets=[ast.Tuple(elts=[dirty_tuple, value_tuple], ctx=ast.Store())],
            value=call_expr,
        )
        for name in names:
            state.dirty_by_name[name] = _dm_bind_attr(name)
    else:
        raise error_from_node(
            statement,
            code="PYR-E-PHASE3-DESTRUCTURE",
            message="Phase 03 only supports name and tuple-name slotted assignments",
            module_name=state.module_name,
            suggested_fix="simplify_assignment_shape",
        )

    return [
        *slot_setup,
        copy_reason_location(lowered_assign, statement),
    ]


def _lower_slot_expr_assign(
    statement: ast.Assign,
    *,
    target: ast.expr,
    value: ast.expr,
    state: _LoweringState,
) -> list[ast.stmt]:
    names = _bound_names(target)
    if not names:
        raise error_from_node(
            statement,
            code="PYR-E-PHASEC-SLOT-EXPR-TARGET",
            message="Phase C slot-expression lowering requires name or tuple-name assignment targets",
            module_name=state.module_name,
            suggested_fix="simplify_assignment_shape",
        )

    _slot_expr_slot_index, slot_expr_slot_id_expr, slot_expr_slot_setup = state.next_slot_id(reason=value)
    call_sites: list[_SlotExprCallSiteSpec] = []
    value_expr, dirty_expr = _transform_slot_expr(value, state=state, call_sites=call_sites)
    lambda_names = tuple(call_site.call_id for call_site in call_sites)
    slot_expr_expr: ast.expr = ast.Call(
        func=ast.Attribute(value=state.context_ref(), attr="slot_expr", ctx=ast.Load()),
        args=[
            copy.deepcopy(slot_expr_slot_id_expr),
            _lambda_with_names(lambda_names, value_expr),
            _lambda_with_names(lambda_names, dirty_expr),
        ],
        keywords=[],
    )

    slot_setup: list[ast.stmt] = [*slot_expr_slot_setup]
    for call_site in call_sites:
        slot_setup.extend(call_site.slot_setup)
        slot_expr_expr = ast.Call(
            func=ast.Attribute(value=slot_expr_expr, attr="slot_call", ctx=ast.Load()),
            args=[
                ast.Constant(call_site.call_id),
                call_site.func_provider_expr,
                call_site.args_lambda,
                call_site.dirt_args_lambda,
            ],
            keywords=[ast.keyword(arg="slot_id", value=copy.deepcopy(call_site.slot_id_expr))],
        )

    slot_expr_expr = ast.Call(
        func=ast.Attribute(value=slot_expr_expr, attr="apply_dirt_sink", ctx=ast.Load()),
        args=[ast.Name(id="__pyr_dm", ctx=ast.Load())],
        keywords=[],
    )
    slot_expr_expr = ast.Call(
        func=ast.Attribute(value=slot_expr_expr, attr="evaluate", ctx=ast.Load()),
        args=[ast.Constant(name) for name in names],
        keywords=[],
    )
    lowered_assign = ast.Assign(
        targets=[copy.deepcopy(target)],
        value=slot_expr_expr,
    )
    for name in names:
        state.dirty_by_name[name] = _dm_bind_attr(name)
    return [*slot_setup, copy_reason_location(lowered_assign, statement)]


def _transform_slot_expr(
    value: ast.expr,
    *,
    state: _LoweringState,
    call_sites: list[_SlotExprCallSiteSpec],
) -> tuple[ast.expr, ast.expr]:
    if isinstance(value, ast.Call) and _is_slotted_helper_call(value, state=state):
        return _extract_slot_expr_call_site(value, state=state, call_sites=call_sites)
    if isinstance(value, ast.BoolOp):
        transformed = [_transform_slot_expr(node, state=state, call_sites=call_sites) for node in value.values]
        return (
            ast.BoolOp(op=copy.deepcopy(value.op), values=[item[0] for item in transformed]),
            _or_expression([item[1] for item in transformed]),
        )
    if isinstance(value, ast.BinOp):
        left_value, left_dirty = _transform_slot_expr(value.left, state=state, call_sites=call_sites)
        right_value, right_dirty = _transform_slot_expr(value.right, state=state, call_sites=call_sites)
        return (
            ast.BinOp(left=left_value, op=copy.deepcopy(value.op), right=right_value),
            _or_expression([left_dirty, right_dirty]),
        )
    if isinstance(value, ast.UnaryOp):
        operand_value, operand_dirty = _transform_slot_expr(value.operand, state=state, call_sites=call_sites)
        return (
            ast.UnaryOp(op=copy.deepcopy(value.op), operand=operand_value),
            operand_dirty,
        )
    if isinstance(value, ast.IfExp):
        test_value, test_dirty = _transform_slot_expr(value.test, state=state, call_sites=call_sites)
        body_value, body_dirty = _transform_slot_expr(value.body, state=state, call_sites=call_sites)
        orelse_value, orelse_dirty = _transform_slot_expr(value.orelse, state=state, call_sites=call_sites)
        return (
            ast.IfExp(
                test=test_value,
                body=body_value,
                orelse=orelse_value,
            ),
            _or_expression(
                [
                    test_dirty,
                    ast.IfExp(
                        test=copy.deepcopy(test_value),
                        body=body_dirty,
                        orelse=orelse_dirty,
                    ),
                ]
            ),
        )
    if isinstance(value, ast.Call):
        func_value, func_dirty = _transform_slot_expr(value.func, state=state, call_sites=call_sites)
        arg_pairs = [_transform_slot_expr(arg, state=state, call_sites=call_sites) for arg in value.args]
        kw_pairs = [
            (
                keyword.arg,
                *_transform_slot_expr(keyword.value, state=state, call_sites=call_sites),
            )
            for keyword in value.keywords
        ]
        return (
            ast.Call(
                func=func_value,
                args=[pair[0] for pair in arg_pairs],
                keywords=[ast.keyword(arg=arg, value=value_expr) for arg, value_expr, _dirty in kw_pairs],
            ),
            _or_expression([func_dirty, *[pair[1] for pair in arg_pairs], *[dirty for _arg, _value, dirty in kw_pairs]]),
        )
    if isinstance(value, ast.Tuple):
        transformed = [_transform_slot_expr(node, state=state, call_sites=call_sites) for node in value.elts]
        return (
            ast.Tuple(elts=[item[0] for item in transformed], ctx=ast.Load()),
            ast.Tuple(elts=[item[1] for item in transformed], ctx=ast.Load()),
        )
    if isinstance(value, ast.List):
        transformed = [_transform_slot_expr(node, state=state, call_sites=call_sites) for node in value.elts]
        return (
            ast.List(elts=[item[0] for item in transformed], ctx=ast.Load()),
            ast.List(elts=[item[1] for item in transformed], ctx=ast.Load()),
        )
    if isinstance(value, ast.Dict):
        key_pairs = [
            _transform_slot_expr(cast(ast.expr, key), state=state, call_sites=call_sites) if key is not None else (None, ast.Constant(False))
            for key in value.keys
        ]
        value_pairs = [_transform_slot_expr(node, state=state, call_sites=call_sites) for node in value.values]
        return (
            ast.Dict(
                keys=[pair[0] if pair[0] is not None else None for pair in key_pairs],
                values=[pair[0] for pair in value_pairs],
            ),
            ast.Dict(
                keys=[pair[0] if pair[0] is not None else None for pair in key_pairs],
                values=[pair[1] for pair in value_pairs],
            ),
        )
    return (copy.deepcopy(value), _dirty_expr_for_value(value, state.dirty_by_name, state.local_names))


def _extract_slot_expr_call_site(
    call: ast.Call,
    *,
    state: _LoweringState,
    call_sites: list[_SlotExprCallSiteSpec],
) -> tuple[ast.expr, ast.expr]:
    arg_pairs = [_transform_slot_expr(arg, state=state, call_sites=call_sites) for arg in call.args]
    kw_pairs = [
        (
            keyword.arg,
            *_transform_slot_expr(keyword.value, state=state, call_sites=call_sites),
        )
        for keyword in call.keywords
    ]
    call_index = state.next_call_site_id(reason=call)
    # The runtime matches evaluator lambda parameters to call ids by name.
    # The compiler-reserved prefix keeps them from capturing user names, and
    # the trailing dunder keeps class bodies from mangling the parameters.
    call_id = f"__pyr_v{call_index}__"
    _slot_index, slot_id_expr, slot_setup = state.next_slot_id(reason=call)
    dependency_names = tuple(existing.call_id for existing in call_sites)
    call_sites.append(
        _SlotExprCallSiteSpec(
            call_id=call_id,
            slot_id_expr=slot_id_expr,
            slot_setup=slot_setup,
            func_provider_expr=ast.Call(
                func=_support_reference("__pyr_LiteralFunctionProvider", in_class_scope=state.in_class_scope),
                args=[copy.deepcopy(call.func)],
                keywords=[],
            ),
            args_lambda=_lambda_with_names(
                dependency_names,
                ast.Call(
                    func=_support_reference("__pyr_slot_params", in_class_scope=state.in_class_scope),
                    args=[pair[0] for pair in arg_pairs],
                    keywords=[ast.keyword(arg=arg, value=value_expr) for arg, value_expr, _dirty in kw_pairs],
                ),
            ),
            dirt_args_lambda=_lambda_with_names(
                dependency_names,
                ast.Call(
                    func=_support_reference("__pyr_slot_params_dirt", in_class_scope=state.in_class_scope),
                    args=[
                        _spread_positional_dirt(value_expr, dirty_expr)
                        for value_expr, dirty_expr in arg_pairs
                    ],
                    keywords=[
                        ast.keyword(
                            arg=arg,
                            value=dirty_expr if arg is not None else _spread_keyword_dirt(value_expr, dirty_expr),
                        )
                        for arg, value_expr, dirty_expr in kw_pairs
                    ],
                ),
            ),
        )
    )
    evaluator_ref = ast.Name(id=call_id, ctx=ast.Load())
    return (
        ast.Call(func=ast.Attribute(value=copy.deepcopy(evaluator_ref), attr="eval", ctx=ast.Load()), args=[], keywords=[]),
        ast.Call(func=ast.Attribute(value=evaluator_ref, attr="dirty", ctx=ast.Load()), args=[], keywords=[]),
    )


def _spread_positional_dirt(value_expr: ast.expr, dirty_expr: ast.expr) -> ast.expr:
    """Give every element of ``*items`` its own dirt slot.

    The runtime pairs dirt with arguments by position, so one flag for a
    spread would shift every later argument onto the wrong flag.
    """
    if not isinstance(value_expr, ast.Starred):
        return dirty_expr
    return ast.Starred(
        value=ast.ListComp(
            elt=dirty_expr,
            generators=[
                ast.comprehension(
                    target=ast.Name(id="__pyr_spread_item", ctx=ast.Store()),
                    iter=copy.deepcopy(value_expr.value),
                    ifs=[],
                    is_async=0,
                )
            ],
        ),
        ctx=ast.Load(),
    )


def _spread_keyword_dirt(value_expr: ast.expr, dirty_expr: ast.expr) -> ast.expr:
    """Dirt for ``**mapping``: the same keys, each carrying the mapping's dirt."""
    return ast.Call(
        func=ast.Attribute(value=ast.Name(id="dict", ctx=ast.Load()), attr="fromkeys", ctx=ast.Load()),
        args=[copy.deepcopy(value_expr), dirty_expr],
        keywords=[],
    )


def _lambda_with_names(names: tuple[str, ...], body: ast.expr) -> ast.Lambda:
    return ast.Lambda(
        args=ast.arguments(
            posonlyargs=[],
            args=[ast.arg(arg=name) for name in names],
            vararg=None,
            kwonlyargs=[],
            kw_defaults=[],
            kwarg=None,
            defaults=[],
        ),
        body=body,
    )


def _contains_slot_expr_call(value: ast.AST, *, state: _LoweringState) -> bool:
    return any(isinstance(node, ast.Call) and _is_slotted_helper_call(node, state=state) for node in ast.walk(value))


def _contains_unsupported_slot_expr_form(value: ast.AST, *, state: _LoweringState) -> bool:
    if not _contains_slot_expr_call(value, state=state):
        return False
    return any(isinstance(node, (ast.NamedExpr, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)) for node in ast.walk(value))


def _is_simple_slotted_helper_call(call: ast.Call, *, state: _LoweringState) -> bool:
    if not _is_slotted_helper_call(call, state=state):
        return False
    for arg in call.args:
        if _contains_slot_expr_call(arg, state=state):
            return False
    for keyword in call.keywords:
        if _contains_slot_expr_call(keyword.value, state=state):
            return False
    return True


def _lower_expr_call(statement: ast.Expr, *, state: _LoweringState) -> list[ast.stmt]:
    call = statement.value
    if _is_call_native_expr(call):
        return _lower_call_native_expr(statement, call=call, state=state)
    if _is_slotted_helper_call(call, state=state):
        return _lower_slotted_expr_call(statement, call=call, state=state)

    call_name = _call_name(call)
    if call_name is not None and _callable_kind_for_name(call_name, state=state) == _CALLABLE_KIND_COMPONENT_REF:
        return _lower_component_expr_call(statement, call=call, state=state)

    return [copy_reason_location(ast.Expr(value=copy.deepcopy(call)), statement)]


def _lower_slotted_expr_call(
    statement: ast.Expr,
    *,
    call: ast.Call,
    state: _LoweringState,
) -> list[ast.stmt]:
    if _contains_unsupported_slot_expr_form(call, state=state):
        raise error_from_node(
            call,
            code="PYR-E-PHASEC-SLOT-EXPR-FORM",
            message="slot-bearing expressions do not support walrus operators or comprehensions in Phase C",
            module_name=state.module_name,
            suggested_fix="simplify_slot_expression",
        )
    _slot_expr_slot_index, slot_expr_slot_id_expr, slot_expr_slot_setup = state.next_slot_id(reason=call)
    call_sites: list[_SlotExprCallSiteSpec] = []
    value_expr, dirty_expr = _transform_slot_expr(call, state=state, call_sites=call_sites)
    lambda_names = tuple(call_site.call_id for call_site in call_sites)
    slot_expr_expr: ast.expr = ast.Call(
        func=ast.Attribute(value=state.context_ref(), attr="slot_expr", ctx=ast.Load()),
        args=[
            copy.deepcopy(slot_expr_slot_id_expr),
            _lambda_with_names(lambda_names, value_expr),
            _lambda_with_names(lambda_names, dirty_expr),
        ],
        keywords=[],
    )
    slot_setup: list[ast.stmt] = [*slot_expr_slot_setup]
    for call_site in call_sites:
        slot_setup.extend(call_site.slot_setup)
        slot_expr_expr = ast.Call(
            func=ast.Attribute(value=slot_expr_expr, attr="slot_call", ctx=ast.Load()),
            args=[
                ast.Constant(call_site.call_id),
                call_site.func_provider_expr,
                call_site.args_lambda,
                call_site.dirt_args_lambda,
            ],
            keywords=[ast.keyword(arg="slot_id", value=copy.deepcopy(call_site.slot_id_expr))],
        )
    slot_expr_expr = ast.Call(
        func=ast.Attribute(value=slot_expr_expr, attr="apply_dirt_sink", ctx=ast.Load()),
        args=[ast.Name(id="__pyr_dm", ctx=ast.Load())],
        keywords=[],
    )
    slot_expr_expr = ast.Call(
        func=ast.Attribute(value=slot_expr_expr, attr="evaluate", ctx=ast.Load()),
        args=[],
        keywords=[],
    )
    lowered = ast.Expr(value=slot_expr_expr)
    return [*slot_setup, copy_reason_location(lowered, statement)]


def _lower_component_expr_call(
    statement: ast.Expr,
    *,
    call: ast.Call,
    state: _LoweringState,
) -> list[ast.stmt]:
    call_name = _call_name(call)
    if call_name is None:
        raise error_from_node(
            statement,
            code="PYR-E-PHASE5-COMPONENT-CALL",
            message="Phase 05 direct component lowering requires a named component ref",
            module_name=state.module_name,
            suggested_fix="call_named_component_ref",
        )

    param_names = state.component_param_names.get(call_name)
    event_param_names = state.component_event_params.get(call_name, frozenset())

    _slot_index, slot_name, slot_setup = state.next_slot_id(reason=statement)
    dirty_keywords: list[ast.keyword] = []
    extra_dirty_keywords: list[ast.keyword] = []
    if param_names is not None:
        dirty_keywords = _param_dirty_keywords(call, param_names, state=state)
    else:
        extra_dirty_keywords = [
            ast.keyword(arg="_pyr_param_names", value=ast.Constant(None)),
            ast.keyword(
                arg="_pyr_args_dirty",
                value=ast.Tuple(
                    elts=[_dirty_expr_for_value(arg, state.dirty_by_name, state.local_names) for arg in call.args],
                    ctx=ast.Load(),
                ),
            ),
            ast.keyword(
                arg="_pyr_kwargs_dirty",
                value=ast.Dict(
                    keys=[ast.Constant(keyword.arg) for keyword in call.keywords if keyword.arg is not None],
                    values=[
                        _dirty_expr_for_value(keyword.value, state.dirty_by_name, state.local_names)
                        for keyword in call.keywords
                        if keyword.arg is not None
                    ],
                ),
            ),
        ]

    event_slot_setup, lowered_args, lowered_keywords = _lower_eventful_call_arguments(
        args=list(call.args),
        keywords=list(call.keywords),
        param_names=param_names,
        event_param_names=event_param_names,
        state=state,
        reason=statement,
    )
    component_call = ast.Expr(
        value=ast.Call(
            func=ast.Attribute(
                value=state.context_ref(),
                attr="component_call",
                ctx=ast.Load(),
            ),
            args=[slot_name, copy.deepcopy(call.func), *lowered_args],
            keywords=[
                *lowered_keywords,
                ast.keyword(
                    arg="dirty_state",
                    value=ast.Call(
                        func=_support_reference("__pyr_dirtyof", in_class_scope=state.in_class_scope),
                        args=[],
                        keywords=dirty_keywords,
                    ),
                ),
                *extra_dirty_keywords,
            ],
        )
    )
    guard = _or_expression(
        [
            _dirty_expr_for_value(call.func, state.dirty_by_name, state.local_names),
            *[_dirty_expr_for_value(arg, state.dirty_by_name, state.local_names) for arg in call.args],
            *[_dirty_expr_for_value(keyword.value, state.dirty_by_name, state.local_names) for keyword in call.keywords],
            ast.Call(
                func=ast.Attribute(
                    value=state.context_ref(),
                    attr="slot_needs_execution",
                    ctx=ast.Load(),
                ),
                args=[slot_name],
                keywords=[],
            ),
        ]
    )
    lowered = ast.If(test=guard, body=[component_call], orelse=_retain_slot(state, slot_name))
    return [*slot_setup, *event_slot_setup, copy_reason_location(lowered, statement)]


def _param_dirty_keywords(
    call: ast.Call,
    param_names: tuple[str, ...],
    *,
    state: _LoweringState,
) -> list[ast.keyword]:
    """Map each argument's dirt onto the parameter it fills.

    From the first ``*args`` on, positions are only known at run time, and
    ``**kwargs`` can fill any parameter, so every parameter not given
    explicitly takes the dirt of all spread arguments.
    """
    dirty_keywords: list[ast.keyword] = []
    covered: set[str] = set()
    spread_dirt: list[ast.expr] = []
    # Surplus positionals go to ``*args``; they must not land on a
    # keyword-only name that is also passed by keyword.
    keyword_names = {keyword.arg for keyword in call.keywords if keyword.arg is not None}
    for index, arg in enumerate(call.args):
        arg_dirt = _dirty_expr_for_value(arg, state.dirty_by_name, state.local_names)
        if spread_dirt or isinstance(arg, ast.Starred):
            spread_dirt.append(arg_dirt)
            continue
        if index < len(param_names) and param_names[index] not in keyword_names:
            covered.add(param_names[index])
            dirty_keywords.append(ast.keyword(arg=param_names[index], value=arg_dirt))
    for keyword in call.keywords:
        keyword_dirt = _dirty_expr_for_value(keyword.value, state.dirty_by_name, state.local_names)
        if keyword.arg is None:
            spread_dirt.append(keyword_dirt)
            continue
        covered.add(keyword.arg)
        dirty_keywords.append(ast.keyword(arg=keyword.arg, value=keyword_dirt))
    if spread_dirt:
        merged = _or_expression(spread_dirt)
        for param_name in param_names:
            if param_name not in covered:
                dirty_keywords.append(ast.keyword(arg=param_name, value=copy.deepcopy(merged)))
    return dirty_keywords


def _retain_slot(state: _LoweringState, slot_name: ast.expr) -> list[ast.stmt]:
    return [
        ast.Expr(
            value=ast.Call(
                func=ast.Attribute(
                    value=state.context_ref(), attr="retain_slot", ctx=ast.Load()
                ),
                args=[copy.deepcopy(slot_name)],
                keywords=[],
            )
        )
    ]


def _lower_call_native_expr(
    statement: ast.Expr,
    *,
    call: ast.Call,
    state: _LoweringState,
) -> list[ast.stmt]:
    if not isinstance(call.func, ast.Call) or _call_name(call.func) != "call_native" or not call.func.args:
        raise error_from_node(
            statement,
            code="PYR-E-PHASE7-CALL-NATIVE",
            message="call_native(...) lowering requires call_native(factory)(...) shape",
            module_name=state.module_name,
            suggested_fix="use_call_native_factory_call",
        )

    call_site_id = state.next_call_site_id(reason=statement)
    factory = call.func.args[0]
    factory_name = _call_qualified_name(factory)
    # Native factories execute here, so handlers belong to this context rather
    # than being deferred for attachment to a child component.
    event_slot_setup, lowered_args, lowered_keywords = _lower_eventful_call_arguments(
        args=list(call.args),
        keywords=list(call.keywords),
        param_names=state.component_param_names.get(factory_name),
        event_param_names=state.component_event_params.get(factory_name, frozenset()),
        state=state,
        reason=statement,
        defer_binding=False,
    )
    lowered = ast.Expr(
        value=ast.Call(
            func=ast.Attribute(
                value=state.context_ref(),
                attr="call_native",
                ctx=ast.Load(),
            ),
            args=[copy.deepcopy(factory), *lowered_args],
            keywords=[
                *lowered_keywords,
                ast.keyword(arg="__pyr_call_site_id", value=ast.Constant(call_site_id)),
            ],
        )
    )
    return [*event_slot_setup, copy_reason_location(lowered, statement)]


def _lower_delete(statement: ast.Delete, *, state: _LoweringState) -> list[ast.stmt]:
    lowered: list[ast.stmt] = [copy.deepcopy(statement)]
    for target in statement.targets:
        if isinstance(target, ast.Name):
            lowered.append(
                copy_reason_location(
                    ast.Delete(targets=[_dm_bind_store_target(target.id)]),
                    statement,
                )
            )
            state.dirty_by_name[target.id] = ast.Constant(False)
    return lowered


def _inject_module_scaffold(
    body: list[ast.stmt],
    *,
    slot_declarations: list[ast.Assign],
) -> list[ast.stmt]:
    if not body:
        return body

    insert_at = 1 if _is_module_docstring(body[0]) else 0
    while insert_at < len(body) and _is_future_import(body[insert_at]):
        insert_at += 1
    api_names = [
        ast.alias(name="CallFromNonPyrolyzeContext", asname="__pyr_CallFromNonPyrolyzeContext"),
        ast.alias(name="ComponentMetadata", asname="__pyr_ComponentMetadata"),
        ast.alias(name="pyrolyze_component_ref", asname="__pyr_component_ref"),
    ]
    if _body_uses_support_name(body, "__pyr_validate_mount_selectors"):
        api_names.append(
            ast.alias(name="validate_mount_selectors", asname="__pyr_validate_mount_selectors")
        )
    scaffold = [
        ast.ImportFrom(
            module="pyrolyze.api",
            names=api_names,
            level=0,
        ),
        ast.ImportFrom(
            module="pyrolyze.runtime",
            names=[
                ast.alias(name="LiteralFunctionProvider", asname="__pyr_LiteralFunctionProvider"),
                ast.alias(name="SlotId", asname="__pyr_SlotId"),
                ast.alias(name="dm_from_dirty_state", asname="__pyr_dm_from_dirty_state"),
                ast.alias(name="dirtyof", asname="__pyr_dirtyof"),
                ast.alias(name="module_registry", asname="__pyr_module_registry"),
                ast.alias(name="slot_params", asname="__pyr_slot_params"),
                ast.alias(name="slot_params_dirt", asname="__pyr_slot_params_dirt"),
            ],
            level=0,
        ),
        ast.Assign(
            targets=[ast.Name(id="__pyr_module_id", ctx=ast.Store())],
            value=ast.Call(
                func=ast.Attribute(
                    value=ast.Name(id="__pyr_module_registry", ctx=ast.Load()),
                    attr="module_id",
                    ctx=ast.Load(),
                ),
                args=[ast.Name(id="__name__", ctx=ast.Load())],
                keywords=[],
            ),
        ),
    ]
    if _body_uses_support_name(body, "__pyr_keyed_loop_scope"):
        scaffold.append(
            ast.ImportFrom(
                module="pyrolyze.runtime.keyed_loop_scope",
                names=[ast.alias(name="keyed_loop_scope", asname="__pyr_keyed_loop_scope")],
                level=0,
            )
        )
    return [*body[:insert_at], *scaffold, *slot_declarations, *body[insert_at:]]


def _body_uses_support_name(body: list[ast.stmt], name: str) -> bool:
    for statement in body:
        for node in ast.walk(statement):
            if isinstance(node, ast.Name) and node.id == name:
                return True
            if isinstance(node, ast.Constant) and node.value == name:
                return True
    return False


def _is_future_import(statement: ast.stmt) -> bool:
    return isinstance(statement, ast.ImportFrom) and statement.module == "__future__"


def _private_args_for_component(
    original: ast.FunctionDef,
    *,
    qual_prefix: str,
    packed_native: bool,
) -> ast.arguments:
    ctx_arg = ast.arg(arg="__pyr_ctx")
    dirty_arg = ast.arg(arg="__pyr_dirty_state")
    method_kind = _method_kind(original, qual_prefix=qual_prefix)
    if packed_native:
        args = ast.arguments(
            posonlyargs=[],
            args=[],
            vararg=None,
            kwonlyargs=[],
            kw_defaults=[],
            kwarg=ast.arg(arg="kwds"),
            defaults=[],
        )
        positional = [*original.args.posonlyargs, *original.args.args]
        if method_kind in {"instance", "class"} and positional:
            args.args = [copy.deepcopy(positional[0]), ctx_arg, dirty_arg]
        else:
            args.args = [ctx_arg, dirty_arg]
        return args

    args = copy.deepcopy(original.args)
    # Insert after the receiver, at the head of whichever positional list
    # holds it. Defaults align from the end, so they stay on their names.
    has_receiver = method_kind in {"instance", "class"} and bool(args.posonlyargs or args.args)
    if args.posonlyargs:
        head = args.posonlyargs[:1] if has_receiver else []
        args.posonlyargs = [*head, ctx_arg, dirty_arg, *args.posonlyargs[len(head):]]
    else:
        head = args.args[:1] if has_receiver else []
        args.args = [*head, ctx_arg, dirty_arg, *args.args[len(head):]]
    return args


def _wrapper_decorators_for_component(
    original: ast.FunctionDef,
    plan: ComponentTransformPlan,
    *,
    reactive_decorator_names: set[str],
    in_class_scope: bool,
    packed_kwarg_param_names: tuple[str, ...],
) -> list[ast.expr]:
    remaining = [
        copy.deepcopy(decorator)
        for decorator in original.decorator_list
        if _decorator_name(decorator) not in reactive_decorator_names
    ]
    remaining.append(
        ast.Call(
            func=_support_reference("__pyr_component_ref", in_class_scope=in_class_scope),
            args=[
                ast.Call(
                    func=_support_reference("__pyr_ComponentMetadata", in_class_scope=in_class_scope),
                    args=[
                        ast.Constant(plan.public_name),
                        ast.Name(id=plan.generated_private_name, ctx=ast.Load()),
                    ],
                    keywords=[
                        *(
                            [
                                ast.keyword(arg="packed_kwargs", value=ast.Constant(True)),
                                ast.keyword(
                                    arg="packed_kwarg_param_names",
                                    value=ast.Tuple(
                                        elts=[ast.Constant(name) for name in packed_kwarg_param_names],
                                        ctx=ast.Load(),
                                    ),
                                ),
                            ]
                            if packed_kwarg_param_names
                            else []
                        )
                    ],
                )
            ],
            keywords=[],
        )
    )
    return remaining


def _build_pass_scope(body: list[ast.stmt]) -> ast.With:
    return ast.With(
        items=[
            ast.withitem(
                context_expr=ast.Call(
                    func=ast.Attribute(value=ast.Name(id="__pyr_ctx", ctx=ast.Load()), attr="pass_scope", ctx=ast.Load()),
                    args=[],
                    keywords=[],
                ),
                optional_vars=None,
            )
        ],
        body=body,
    )


def _initial_dirty_map(
    component: ast.FunctionDef,
    *,
    qual_prefix: str,
) -> dict[str, ast.expr]:
    return {
        argument.arg: _dm_bind_attr(argument.arg)
        for argument in _source_parameters(component, qual_prefix=qual_prefix)
    }


def _dm_bind_attr(name: str) -> ast.Attribute:
    return ast.Attribute(
        value=ast.Attribute(
            value=ast.Name(id="__pyr_dm", ctx=ast.Load()),
            attr="bind",
            ctx=ast.Load(),
        ),
        attr=name,
        ctx=ast.Load(),
    )


def _dm_bind_store_target(name: str) -> ast.Attribute:
    return ast.Attribute(
        value=ast.Attribute(
            value=ast.Name(id="__pyr_dm", ctx=ast.Load()),
            attr="bind",
            ctx=ast.Load(),
        ),
        attr=name,
        ctx=ast.Store(),
    )


def _initialize_dm_statement() -> ast.Assign:
    return ast.Assign(
        targets=[ast.Name(id="__pyr_dm", ctx=ast.Store())],
        value=ast.Call(
            func=_runtime_global_name("__pyr_dm_from_dirty_state"),
            args=[ast.Name(id="__pyr_dirty_state", ctx=ast.Load())],
            keywords=[],
        ),
    )


def _runtime_global_name(name: str) -> ast.Subscript:
    return ast.Subscript(
        value=ast.Call(
            func=ast.Name(id="globals", ctx=ast.Load()),
            args=[],
            keywords=[],
        ),
        slice=ast.Constant(name),
        ctx=ast.Load(),
    )


def _component_parameter_names(component: ComponentTransformPlan) -> tuple[str, ...]:
    qual_prefix = component.public_name.rpartition(".")[0]
    return _function_parameter_names(component.node, qual_prefix=qual_prefix)


def _parameter_callable_kinds(component: ast.FunctionDef) -> dict[str, str]:
    return {
        argument.arg: callable_kind
        for argument in [*component.args.posonlyargs, *component.args.args, *component.args.kwonlyargs]
        if (callable_kind := _callable_kind_from_annotation(argument.annotation)) is not None
    }


def _parameter_event_names(
    component: ast.FunctionDef | ast.AsyncFunctionDef,
    *,
    event_handler_type_names: set[str],
) -> frozenset[str]:
    return frozenset(
        argument.arg
        for argument in [*component.args.posonlyargs, *component.args.args, *component.args.kwonlyargs]
        if _annotation_contains_event_handler(
            argument.annotation,
            event_handler_type_names=event_handler_type_names,
        )
    )


def _collect_local_callable_return_kinds(module_ast: ast.Module) -> dict[str, str]:
    kinds: dict[str, str] = {}
    for node in ast.walk(module_ast):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        callable_kind = _callable_kind_from_annotation(node.returns)
        if callable_kind is not None:
            kinds[node.name] = callable_kind
    return kinds


def _collect_legacy_container_names(module_ast: ast.Module) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(module_ast):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if any(_decorator_name(decorator) == "contextmanager" for decorator in node.decorator_list):
            names.add(node.name)
    return names


def _dirty_expr_for_value(
    value: ast.AST,
    dirty_by_name: dict[str, ast.expr],
    local_names: frozenset[str],
) -> ast.expr:
    if isinstance(value, ast.Tuple):
        return ast.Tuple(
            elts=[_dirty_expr_for_value(element, dirty_by_name, local_names) for element in value.elts],
            ctx=ast.Load(),
        )
    if isinstance(value, ast.List):
        return ast.List(
            elts=[_dirty_expr_for_value(element, dirty_by_name, local_names) for element in value.elts],
            ctx=ast.Load(),
        )
    if isinstance(value, ast.Dict):
        return ast.Dict(
            keys=[copy.deepcopy(key) if key is not None else None for key in value.keys],
            values=[_dirty_expr_for_value(element, dirty_by_name, local_names) for element in value.values],
        )
    return _dirty_expr_for_names(_loaded_names([value]), dirty_by_name, local_names)


def _dirty_expr_for_statements(
    statements: list[ast.stmt],
    dirty_by_name: dict[str, ast.expr],
    local_names: frozenset[str],
    *,
    also_bound: tuple[str, ...] = (),
) -> ast.expr:
    # Names the block binds itself take their dirt from what it reads, so
    # only the ones already tracked outside the block contribute.
    bound_inside = {*_scope_bound_names(statements), *also_bound} - set(dirty_by_name)
    names = [name for name in _loaded_names(statements) if name not in bound_inside]
    return _dirty_expr_for_names(names, dirty_by_name, local_names)


def _dirty_expr_for_names(
    names: list[str],
    dirty_by_name: dict[str, ast.expr],
    local_names: frozenset[str],
) -> ast.expr:
    dirty_parts: list[ast.expr] = []
    for name in names:
        dirty_expr = _dirt_for_name(name, dirty_by_name, local_names)
        if dirty_expr is not None:
            dirty_parts.append(dirty_expr)
    return _or_expression(dirty_parts)


def _loaded_names(nodes: list[ast.AST]) -> list[str]:
    names: list[str] = []
    seen: set[str] = set()
    for root in nodes:
        for node in ast.walk(root):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id not in seen:
                seen.add(node.id)
                names.append(node.id)
    return names


def _dirt_for_name(
    name: str,
    dirty_by_name: dict[str, ast.expr],
    local_names: frozenset[str],
) -> ast.expr | None:
    dirty_expr = dirty_by_name.get(name)
    if dirty_expr is not None:
        return copy.deepcopy(dirty_expr)
    if name in local_names:
        return _unknown_local_dirt(name)
    return None


def _unknown_local_dirt(name: str) -> ast.expr:
    # ``__pyr_dm.bind.<name>`` reads as True until something records it;
    # private names raise instead, so they are plainly dirty.
    if name.startswith("_"):
        return ast.Constant(True)
    return _dm_bind_attr(name)


def _record_bindings(
    pairs: list[tuple[str, ast.expr]],
    *,
    state: _LoweringState,
    reason: ast.AST,
) -> list[ast.stmt]:
    """Store the dirt of freshly bound names in ``__pyr_dm.bind``.

    Several names are stored by one tuple assignment so every dirt value is
    read before any of them is overwritten (``x, y = y, x``).
    """
    if not pairs:
        return []
    for name, _dirty_expr in pairs:
        state.dirty_by_name[name] = _dm_bind_attr(name)
    if len(pairs) == 1:
        name, dirty_expr = pairs[0]
        binding = ast.Assign(targets=[_dm_bind_store_target(name)], value=dirty_expr)
    else:
        binding = ast.Assign(
            targets=[
                ast.Tuple(
                    elts=[_dm_bind_store_target(name) for name, _dirty_expr in pairs],
                    ctx=ast.Store(),
                )
            ],
            value=ast.Tuple(elts=[dirty_expr for _name, dirty_expr in pairs], ctx=ast.Load()),
        )
    return [copy_reason_location(binding, reason)]


def _target_dirt_pairs(
    target: ast.expr,
    value: ast.expr | None,
    value_dirt: ast.expr,
    *,
    state: _LoweringState,
) -> list[tuple[str, ast.expr]]:
    if isinstance(target, ast.Name):
        return [(target.id, copy.deepcopy(value_dirt))]
    if isinstance(target, ast.Starred):
        return _target_dirt_pairs(target.value, None, value_dirt, state=state)
    if isinstance(target, (ast.Tuple, ast.List)):
        if (
            isinstance(value, (ast.Tuple, ast.List))
            and len(value.elts) == len(target.elts)
            and not any(isinstance(node, ast.Starred) for node in [*target.elts, *value.elts])
        ):
            pairs: list[tuple[str, ast.expr]] = []
            for element_target, element_value in zip(target.elts, value.elts):
                pairs.extend(
                    _target_dirt_pairs(
                        element_target,
                        element_value,
                        _dirty_expr_for_value(element_value, state.dirty_by_name, state.local_names),
                        state=state,
                    )
                )
            return pairs
        pairs = []
        for element_target in target.elts:
            pairs.extend(_target_dirt_pairs(element_target, None, value_dirt, state=state))
        return pairs
    if isinstance(target, (ast.Attribute, ast.Subscript)):
        # Storing into an object changes the local that holds it.
        root = target
        parts: list[ast.expr] = [value_dirt]
        while isinstance(root, (ast.Attribute, ast.Subscript)):
            if isinstance(root, ast.Subscript):
                parts.append(_dirty_expr_for_value(root.slice, state.dirty_by_name, state.local_names))
            root = root.value
        if not isinstance(root, ast.Name) or root.id not in state.local_names:
            return []
        root_dirt = _dirt_for_name(root.id, state.dirty_by_name, state.local_names) or ast.Constant(False)
        return [(root.id, _or_expression([root_dirt, *[copy.deepcopy(part) for part in parts]]))]
    return []


def _walrus_dirt_pairs(node: ast.AST, *, state: _LoweringState) -> list[tuple[str, ast.expr]]:
    pairs: list[tuple[str, ast.expr]] = []
    for named in _scope_walrus_nodes(node):
        if isinstance(named.target, ast.Name):
            pairs.append(
                (
                    named.target.id,
                    _dirty_expr_for_value(named.value, state.dirty_by_name, state.local_names),
                )
            )
    return pairs


def _scope_walrus_nodes(node: ast.AST) -> list[ast.NamedExpr]:
    found: list[ast.NamedExpr] = []
    pending: list[ast.AST] = [node]
    while pending:
        current = pending.pop()
        if isinstance(current, ast.NamedExpr):
            found.append(current)
        for child in ast.iter_child_nodes(current):
            if isinstance(child, (ast.Lambda, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            if isinstance(current, (ast.If, ast.With, ast.For)) and isinstance(child, ast.stmt):
                continue
            pending.append(child)
    found.reverse()
    return found


def _merge_branch_dirt(
    target: dict[str, ast.expr],
    branches: list[dict[str, ast.expr]],
    *,
    local_names: frozenset[str],
) -> None:
    names: list[str] = []
    for branch in branches:
        for name in branch:
            if name not in names:
                names.append(name)
    for name in names:
        candidates: list[ast.expr] = []
        dumps: list[str] = []
        for branch in branches:
            candidate = branch.get(name)
            if candidate is None:
                candidate = _unknown_local_dirt(name) if name in local_names else ast.Constant(True)
            dumped = ast.dump(candidate)
            if dumped not in dumps:
                dumps.append(dumped)
                candidates.append(candidate)
        if len(candidates) == 1:
            target[name] = candidates[0]
        elif any(_is_true_expr(candidate) for candidate in candidates):
            target[name] = ast.Constant(True)
        else:
            target[name] = _or_expression([copy.deepcopy(candidate) for candidate in candidates])


def _closure_dirty_expr(
    definition: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef,
    *,
    state: _LoweringState,
) -> ast.expr:
    own_names: set[str] = {definition.name}
    if isinstance(definition, (ast.FunctionDef, ast.AsyncFunctionDef)):
        arguments = definition.args
        own_names.update(
            argument.arg
            for argument in [
                *arguments.posonlyargs,
                *arguments.args,
                *arguments.kwonlyargs,
                *([arguments.vararg] if arguments.vararg is not None else []),
                *([arguments.kwarg] if arguments.kwarg is not None else []),
            ]
        )
    own_names.update(_scope_bound_names(definition.body))
    free_names = [name for name in _loaded_names([definition]) if name not in own_names]
    return _dirty_expr_for_names(free_names, state.dirty_by_name, state.local_names)


class _ScopeBinderCollector(ast.NodeVisitor):
    """Collect the names a block binds in its own function scope."""

    def __init__(self) -> None:
        self.names: list[str] = []
        self.declared_outside: set[str] = set()

    def _add(self, name: str) -> None:
        if name not in self.names:
            self.names.append(name)

    def visit_Name(self, node: ast.Name) -> None:
        if isinstance(node.ctx, (ast.Store, ast.Del)):
            self._add(node.id)

    def _visit_definition_header(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        self._add(node.name)
        for decorator in node.decorator_list:
            self.visit(decorator)
        for default in [*node.args.defaults, *[d for d in node.args.kw_defaults if d is not None]]:
            self.visit(default)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_definition_header(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_definition_header(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self._add(node.name)
        for expression in [*node.decorator_list, *node.bases, *[keyword.value for keyword in node.keywords]]:
            self.visit(expression)

    def visit_Lambda(self, node: ast.Lambda) -> None:
        for default in [*node.args.defaults, *[d for d in node.args.kw_defaults if d is not None]]:
            self.visit(default)

    def _visit_comprehension(self, node: ast.AST) -> None:
        # Comprehension variables are private; only walrus targets leak.
        for named in _scope_walrus_nodes(node):
            if isinstance(named.target, ast.Name):
                self._add(named.target.id)

    def visit_ListComp(self, node: ast.ListComp) -> None:
        self._visit_comprehension(node)

    def visit_SetComp(self, node: ast.SetComp) -> None:
        self._visit_comprehension(node)

    def visit_DictComp(self, node: ast.DictComp) -> None:
        self._visit_comprehension(node)

    def visit_GeneratorExp(self, node: ast.GeneratorExp) -> None:
        self._visit_comprehension(node)

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            self._add(alias.asname or alias.name.split(".")[0])

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        for alias in node.names:
            if alias.name != "*":
                self._add(alias.asname or alias.name)

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        if node.name is not None:
            self._add(node.name)
        self.generic_visit(node)

    def visit_Global(self, node: ast.Global) -> None:
        self.declared_outside.update(node.names)

    def visit_Nonlocal(self, node: ast.Nonlocal) -> None:
        self.declared_outside.update(node.names)


def _scope_bound_names(statements: list[ast.stmt]) -> list[str]:
    collector = _ScopeBinderCollector()
    for statement in statements:
        collector.visit(statement)
    return [name for name in collector.names if name not in collector.declared_outside]


def _component_local_names(component: ast.FunctionDef, *, qual_prefix: str) -> frozenset[str]:
    arguments = component.args
    # The receiver is the component's identity, not a reactive input.
    names = {
        argument.arg
        for argument in [
            *_source_parameters(component, qual_prefix=qual_prefix),
            *([arguments.vararg] if arguments.vararg is not None else []),
            *([arguments.kwarg] if arguments.kwarg is not None else []),
        ]
    }
    collector = _ScopeBinderCollector()
    for statement in component.body:
        collector.visit(statement)
    names.update(collector.names)
    return frozenset(names - collector.declared_outside)


def _event_handler_expression(
    callback: ast.expr,
    *,
    slot_ref: ast.expr,
    state: _LoweringState,
    defer_binding: bool = True,
) -> ast.expr:
    return ast.Call(
        func=ast.Attribute(
            value=state.context_ref(),
            attr="event_handler_binding" if defer_binding else "event_handler",
            ctx=ast.Load(),
        ),
        args=[slot_ref],
        keywords=[
            ast.keyword(
                arg="dirty",
                value=_dirty_expr_for_value(callback, state.dirty_by_name, state.local_names),
            ),
            ast.keyword(arg="callback", value=copy.deepcopy(callback)),
        ],
    )


def _lower_eventful_call_arguments(
    *,
    args: list[ast.expr],
    keywords: list[ast.keyword],
    param_names: tuple[str, ...] | None,
    event_param_names: frozenset[str],
    state: _LoweringState,
    reason: ast.AST,
    defer_binding: bool = True,
) -> tuple[list[ast.stmt], list[ast.expr], list[ast.keyword]]:
    if not event_param_names or param_names is None:
        return [], [copy.deepcopy(arg) for arg in args], [copy.deepcopy(keyword) for keyword in keywords]

    slot_setup: list[ast.stmt] = []
    lowered_args: list[ast.expr] = []
    for index, arg in enumerate(args):
        param_name = param_names[index] if index < len(param_names) else None
        if param_name is not None and param_name in event_param_names and not _is_none_literal(arg):
            _event_slot_index, event_slot_ref, event_slot_setup = state.next_slot_id(reason=reason)
            slot_setup.extend(event_slot_setup)
            lowered_args.append(
                copy_reason_location(
                    _event_handler_expression(
                        arg,
                        slot_ref=event_slot_ref,
                        state=state,
                        defer_binding=defer_binding,
                    ),
                    arg,
                )
            )
        else:
            lowered_args.append(copy.deepcopy(arg))

    lowered_keywords: list[ast.keyword] = []
    for keyword in keywords:
        if keyword.arg is not None and keyword.arg in event_param_names and not _is_none_literal(keyword.value):
            _event_slot_index, event_slot_ref, event_slot_setup = state.next_slot_id(reason=reason)
            slot_setup.extend(event_slot_setup)
            lowered_keywords.append(
                ast.keyword(
                    arg=keyword.arg,
                    value=copy_reason_location(
                        _event_handler_expression(
                            keyword.value,
                            slot_ref=event_slot_ref,
                            state=state,
                            defer_binding=defer_binding,
                        ),
                        keyword.value,
                    ),
                )
            )
            continue
        lowered_keywords.append(copy.deepcopy(keyword))

    return slot_setup, lowered_args, lowered_keywords


def _or_expression(expressions: list[ast.expr]) -> ast.expr:
    filtered = [expression for expression in expressions if not _is_false_expr(expression)]
    if not filtered:
        return ast.Constant(False)
    if len(filtered) == 1:
        return filtered[0]
    return ast.BoolOp(op=ast.Or(), values=filtered)


def _bound_names(target: ast.expr) -> list[str]:
    if isinstance(target, ast.Name):
        return [target.id]
    if isinstance(target, ast.Tuple):
        names: list[str] = []
        for element in target.elts:
            names.extend(_bound_names(element))
        return names
    raise TypeError("unsupported assignment target")


def _bound_target_store(target: ast.expr, *, module_name: str, reason: ast.AST) -> ast.expr:
    if isinstance(target, ast.Name):
        return ast.Name(id=target.id, ctx=ast.Store())
    if isinstance(target, ast.Tuple):
        return ast.Tuple(
            elts=[_bound_target_store(element, module_name=module_name, reason=reason) for element in target.elts],
            ctx=ast.Store(),
        )
    raise error_from_node(
        reason,
        code="PYR-E-PHASE4-FOR-TARGET",
        message="Phase 04 only supports name and tuple destructuring targets in keyed loops",
        module_name=module_name,
        suggested_fix="simplify_loop_target",
    )


def _dirty_target_store(target: ast.expr, *, module_name: str, reason: ast.AST) -> ast.expr:
    if isinstance(target, ast.Name):
        return ast.Name(id=_dirty_name_for(target.id), ctx=ast.Store())
    if isinstance(target, ast.Tuple):
        return ast.Tuple(
            elts=[_dirty_target_store(element, module_name=module_name, reason=reason) for element in target.elts],
            ctx=ast.Store(),
        )
    raise error_from_node(
        reason,
        code="PYR-E-PHASE4-FOR-TARGET",
        message="Phase 04 only supports name and tuple destructuring targets in keyed loops",
        module_name=module_name,
        suggested_fix="simplify_loop_target",
    )


def _dirty_state_bindings(target: ast.expr, *, module_name: str, reason: ast.AST) -> dict[str, ast.expr]:
    try:
        names = _bound_names(target)
    except TypeError:
        raise error_from_node(
            reason,
            code="PYR-E-PHASE4-FOR-TARGET",
            message="Phase 04 only supports name and tuple destructuring targets in keyed loops",
            module_name=module_name,
            suggested_fix="simplify_loop_target",
        ) from None
    return {name: ast.Name(id=_dirty_name_for(name), ctx=ast.Load()) for name in names}


def _build_loop_current_assignments(
    target: ast.expr,
    *,
    item_ctx_name: str,
    module_name: str,
    reason: ast.AST,
) -> list[ast.stmt]:
    current_value = ast.Call(
        func=ast.Attribute(
            value=ast.Name(id=item_ctx_name, ctx=ast.Load()),
            attr="current_value",
            ctx=ast.Load(),
        ),
        args=[],
        keywords=[],
    )
    if isinstance(target, ast.Name):
        return [
            copy_reason_location(
                ast.Assign(
                    targets=[
                        ast.Tuple(
                            elts=[
                                ast.Name(id=_dirty_name_for(target.id), ctx=ast.Store()),
                                ast.Name(id=target.id, ctx=ast.Store()),
                            ],
                            ctx=ast.Store(),
                        )
                    ],
                    value=current_value,
                ),
                reason,
            )
        ]

    return [
        copy_reason_location(
            ast.Assign(
                targets=[
                    ast.Tuple(
                        elts=[
                            ast.Name(id="__pyr_item_dirty", ctx=ast.Store()),
                            ast.Name(id="__pyr_item_value", ctx=ast.Store()),
                        ],
                        ctx=ast.Store(),
                    )
                ],
                value=current_value,
            ),
            reason,
        ),
        copy_reason_location(
            ast.Assign(
                targets=[_dirty_target_store(target, module_name=module_name, reason=reason)],
                value=ast.Name(id="__pyr_item_dirty", ctx=ast.Load()),
            ),
            reason,
        ),
        copy_reason_location(
            ast.Assign(
                targets=[_bound_target_store(target, module_name=module_name, reason=reason)],
                value=ast.Name(id="__pyr_item_value", ctx=ast.Load()),
            ),
            reason,
        ),
    ]


def _dirty_name_for(name: str) -> str:
    return f"__pyr_{name}_dirty"


def _context_name_for_slot(slot_index: int) -> str:
    return f"__pyr_ctx_slot_{slot_index}"


def _keyed_context_name_for_slot(slot_index: int) -> str:
    return f"__pyr_ctx_slot_{slot_index}_k"


def _is_false_expr(expression: ast.expr) -> bool:
    return isinstance(expression, ast.Constant) and expression.value is False


def _is_true_expr(expression: ast.expr) -> bool:
    return isinstance(expression, ast.Constant) and expression.value is True


def _is_none_literal(expression: ast.AST) -> bool:
    return isinstance(expression, ast.Constant) and expression.value is None


def _collect_slotted_helper_names(
    module_ast: ast.Module,
    *,
    slotted_decorator_names: set[str],
) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(module_ast):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and _is_pyrolyze_slotted(
            node,
            slotted_decorator_names=slotted_decorator_names,
        ):
            names.add(node.name)
    return names


def _is_slotted_helper_call(call: ast.Call, *, state: _LoweringState) -> bool:
    call_name = _call_name(call)
    return call_name is not None and _callable_kind_for_name(call_name, state=state) == _CALLABLE_KIND_SLOT_CALLABLE


def _is_call_native_expr(call: ast.Call) -> bool:
    return isinstance(call.func, ast.Call) and _call_name(call.func) == "call_native"


def _is_keyed_call(node: ast.AST) -> bool:
    return isinstance(node, ast.Call) and _call_name(node) == "keyed"


def _keyed_key_arg(node: ast.Call) -> ast.expr | None:
    for keyword in node.keywords:
        if keyword.arg == "key":
            return keyword.value
    if len(node.args) >= 2:
        return node.args[1]
    return None


def _method_kind(node: ast.FunctionDef, *, qual_prefix: str) -> str:
    if not _in_class_scope(qual_prefix):
        return "top_level"
    decorator_names = {_decorator_name(decorator) for decorator in node.decorator_list}
    if "staticmethod" in decorator_names:
        return "static"
    if "classmethod" in decorator_names:
        return "class"
    return "instance"


def _qualified_name(prefix: str, name: str) -> str:
    if not prefix:
        return name
    return f"{prefix}.{name}"


def _is_module_docstring(statement: ast.stmt) -> bool:
    return isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Constant) and isinstance(statement.value.value, str)


def _is_reactive_component(
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    *,
    reactive_decorator_names: set[str],
) -> bool:
    return any(_decorator_name(decorator) in reactive_decorator_names for decorator in node.decorator_list)


def _is_pyrolyze_slotted(
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    *,
    slotted_decorator_names: set[str],
) -> bool:
    return any(_decorator_name(decorator) in slotted_decorator_names for decorator in node.decorator_list)


def _in_class_scope(qual_prefix: str) -> bool:
    return bool(qual_prefix) and "<locals>" not in qual_prefix.split(".")


def _collect_source_api_aliases(module_ast: ast.Module) -> tuple[set[str], set[str], set[str]]:
    reactive = set(_REACTIVE_DECORATORS)
    slotted = set(_SLOTTED_DECORATORS)
    event_handlers = set(_EVENT_HANDLER_TYPES)
    for statement in module_ast.body:
        if not isinstance(statement, ast.ImportFrom) or statement.module != "pyrolyze.api":
            continue
        for alias in statement.names:
            local_name = alias.asname or alias.name
            if alias.name in _REACTIVE_DECORATORS:
                reactive.add(local_name)
            if alias.name in _SLOTTED_DECORATORS:
                slotted.add(local_name)
            if alias.name in _EVENT_HANDLER_TYPES:
                event_handlers.add(local_name)
    return reactive, slotted, event_handlers


def _collect_mount_helper_names(module_ast: ast.Module) -> set[str]:
    mount_names = set(_MOUNT_HELPERS)
    for statement in module_ast.body:
        if not isinstance(statement, ast.ImportFrom) or statement.module != "pyrolyze.api":
            continue
        for alias in statement.names:
            if alias.name in _MOUNT_HELPERS:
                mount_names.add(alias.asname or alias.name)
    return mount_names


def _collect_imported_annotated_symbols(
    module_ast: ast.Module,
    *,
    package: str | None = None,
) -> tuple[set[str], set[str], dict[str, tuple[str, ...]], dict[str, frozenset[str]], dict[str, str]]:
    collected = _ImportedSymbols()

    # Manifest enumeration must not realize unused lazy definitions. Include
    # member-value references and nested bodies, not just direct call targets.
    referenced_members: dict[str, set[str]] = {}
    referenced_chains: set[str] = set()
    for node in ast.walk(module_ast):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            referenced_members.setdefault(node.value.id, set()).add(node.attr)
        if isinstance(node, ast.Attribute):
            chain = _call_qualified_name(node)
            if chain is not None:
                referenced_chains.add(chain)

    chain_roots = {chain.partition(".")[0] for chain in referenced_chains}
    imported_modules: dict[str, Any] = {}
    for statement in module_ast.body:
        if isinstance(statement, ast.Import):
            for alias in statement.names:
                # Import only what the module reaches through attributes.
                if (alias.asname or alias.name.split(".")[0]) not in chain_roots:
                    continue
                if alias.asname is not None:
                    imported = _import_module_or_none(alias.name)
                    local_name = alias.asname
                else:
                    # ``import a.b`` binds ``a``; ``a.b.c`` is reached through it.
                    if _import_module_or_none(alias.name) is None:
                        continue
                    local_name = alias.name.split(".")[0]
                    imported = _import_module_or_none(local_name)
                if imported is not None:
                    imported_modules[local_name] = imported
            continue
        if not isinstance(statement, ast.ImportFrom):
            continue
        source_module = _resolve_import_from_module(statement, package=package)
        if source_module is None:
            continue
        imported_module = _import_module_or_none(source_module)
        if imported_module is None:
            continue

        for alias in statement.names:
            if alias.name == "*":
                continue
            imported_value = getattr(imported_module, alias.name, None)
            if imported_value is None:
                # ``from pkg import submodule`` imports the submodule.
                imported_value = _import_module_or_none(f"{source_module}.{alias.name}")
            if imported_value is None:
                continue

            local_name = alias.asname or alias.name
            if inspect.ismodule(imported_value):
                imported_modules[local_name] = imported_value
                continue
            _record_imported_symbol(
                local_name,
                imported_value,
                referenced_members=referenced_members,
                collected=collected,
            )

    # Components reached as module attributes: ``widgets.badge(...)``.
    for chain in sorted(referenced_chains):
        root, _, rest = chain.partition(".")
        value = imported_modules.get(root)
        if value is None or not rest:
            continue
        for part in rest.split("."):
            value = getattr(value, part, None) if inspect.ismodule(value) else None
            if value is None:
                break
        if value is None or inspect.ismodule(value):
            continue
        _record_imported_symbol(chain, value, referenced_members={}, collected=collected)

    return (
        collected.slotted_names,
        collected.component_names,
        collected.component_param_names,
        collected.component_event_params,
        collected.return_kinds,
    )


@dataclass(slots=True)
class _ImportedSymbols:
    slotted_names: set[str] = field(default_factory=set)
    component_names: set[str] = field(default_factory=set)
    component_param_names: dict[str, tuple[str, ...]] = field(default_factory=dict)
    component_event_params: dict[str, frozenset[str]] = field(default_factory=dict)
    return_kinds: dict[str, str] = field(default_factory=dict)


def _import_module_or_none(name: str) -> Any:
    try:
        return importlib.import_module(name)
    except Exception:
        return None


def _resolve_import_from_module(statement: ast.ImportFrom, *, package: str | None) -> str | None:
    if statement.level == 0:
        return statement.module
    if not package:
        return None
    relative = "." * statement.level + (statement.module or "")
    try:
        return importlib.util.resolve_name(relative, package)
    except (ImportError, ValueError):
        return None


def _module_package(plan: ModuleTransformPlan) -> str:
    filename = plan.filename.replace("\\", "/")
    if filename.rpartition("/")[2] == "__init__.py":
        return plan.module_name
    return plan.module_name.rpartition(".")[0]


def _record_imported_symbol(
    local_name: str,
    imported_value: Any,
    *,
    referenced_members: dict[str, set[str]],
    collected: _ImportedSymbols,
) -> None:
    slotted_names = collected.slotted_names
    component_names = collected.component_names
    component_param_names = collected.component_param_names
    component_event_params = collected.component_event_params
    return_kinds = collected.return_kinds
    resolved_hints = _resolve_runtime_type_hints(imported_value)
    if getattr(imported_value, "_pyrolyze_slotted", False) or _is_slot_backed_imported_helper(
        imported_value,
        resolved_hints=resolved_hints,
    ):
        slotted_names.add(local_name)

    if getattr(imported_value, "_pyrolyze_meta", None) is None:
        callable_kind = _callable_kind_from_runtime_annotation(
            resolved_hints.get(
                "return",
                getattr(imported_value, "__annotations__", {}).get("return", inspect.Signature.empty),
            )
        )
        if callable_kind is not None:
            return_kinds[local_name] = callable_kind
        if any(_runtime_annotation_is_event_handler(hint) for hint in resolved_hints.values()):
            try:
                signature = inspect.signature(imported_value)
            except (TypeError, ValueError):
                signature = None
            if signature is not None:
                parameters = tuple(
                    parameter for parameter in signature.parameters.values()
                    if parameter.kind in {
                        inspect.Parameter.POSITIONAL_ONLY,
                        inspect.Parameter.POSITIONAL_OR_KEYWORD,
                        inspect.Parameter.KEYWORD_ONLY,
                    }
                )
                component_param_names[local_name] = tuple(parameter.name for parameter in parameters)
                component_event_params[local_name] = frozenset(
                    parameter.name for parameter in parameters
                    if _runtime_annotation_is_event_handler(
                        resolved_hints.get(parameter.name, parameter.annotation)
                    )
                )
    else:
        component_names.add(local_name)
        try:
            signature = inspect.signature(imported_value)
        except (TypeError, ValueError):
            signature = None

        if signature is not None:
            component_param_names[local_name] = tuple(
                parameter.name
                for parameter in signature.parameters.values()
                if parameter.kind
                in {
                    inspect.Parameter.POSITIONAL_ONLY,
                    inspect.Parameter.POSITIONAL_OR_KEYWORD,
                    inspect.Parameter.KEYWORD_ONLY,
                }
                and not _is_component_runtime_context_annotation(
                    resolved_hints.get(parameter.name, parameter.annotation)
                )
            )
            component_event_params[local_name] = frozenset(
                parameter.name
                for parameter in signature.parameters.values()
                if parameter.kind
                in {
                    inspect.Parameter.POSITIONAL_ONLY,
                    inspect.Parameter.POSITIONAL_OR_KEYWORD,
                    inspect.Parameter.KEYWORD_ONLY,
                }
                and not _is_component_runtime_context_annotation(
                    resolved_hints.get(parameter.name, parameter.annotation)
                )
                and _runtime_annotation_is_event_handler(
                    resolved_hints.get(parameter.name, parameter.annotation)
                )
            )

    if inspect.isclass(imported_value):
        ui_interface = getattr(imported_value, "UI_INTERFACE", None)
        if ui_interface is not None:
            for public_name in sorted(referenced_members.get(local_name, ())):
                if public_name not in ui_interface.entries:
                    continue
                attribute_value = getattr(imported_value, public_name, None)
                if attribute_value is None:
                    continue
                qualified_name = f"{local_name}.{public_name}"
                component_names.add(qualified_name)
                try:
                    attribute_signature = inspect.signature(attribute_value)
                except (TypeError, ValueError):
                    continue
                attribute_hints = _resolve_runtime_type_hints(attribute_value)
                param_names = tuple(
                    parameter.name
                    for parameter in attribute_signature.parameters.values()
                    if parameter.kind
                    in {
                        inspect.Parameter.POSITIONAL_ONLY,
                        inspect.Parameter.POSITIONAL_OR_KEYWORD,
                        inspect.Parameter.KEYWORD_ONLY,
                    }
                )
                event_names = frozenset(
                    parameter.name
                    for parameter in attribute_signature.parameters.values()
                    if parameter.kind
                    in {
                        inspect.Parameter.POSITIONAL_ONLY,
                        inspect.Parameter.POSITIONAL_OR_KEYWORD,
                        inspect.Parameter.KEYWORD_ONLY,
                    }
                    and _runtime_annotation_is_event_handler(
                        attribute_hints.get(parameter.name, parameter.annotation)
                    )
                )
                component_param_names[qualified_name] = param_names
                component_event_params[qualified_name] = event_names



def _resolve_runtime_type_hints(value: Any) -> dict[str, Any]:
    module = inspect.getmodule(value)
    globalns: dict[str, Any] = {}
    if module is not None:
        globalns.update(vars(module))
    for module_name in ("pyrolyze.runtime", "pyrolyze.api"):
        try:
            globalns.update(vars(importlib.import_module(module_name)))
        except Exception:
            continue
    try:
        return get_type_hints(value, globalns=globalns, include_extras=True)
    except Exception:
        return {}


def _is_slot_backed_imported_helper(
    imported_value: Any,
    *,
    resolved_hints: dict[str, Any],
) -> bool:
    try:
        signature = inspect.signature(imported_value)
    except (TypeError, ValueError):
        signature = None

    if signature is not None:
        for parameter in signature.parameters.values():
            annotation = resolved_hints.get(parameter.name, parameter.annotation)
            if _is_slot_runtime_context_annotation(annotation):
                return True

    return _is_slot_call_carrier_annotation(
        resolved_hints.get(
            "return",
            getattr(imported_value, "__annotations__", {}).get("return", inspect.Signature.empty),
        )
    )


def _is_slot_runtime_context_annotation(annotation: Any) -> bool:
    return _runtime_annotation_matches(annotation, {"SlotRuntimeContext"})


def _is_component_runtime_context_annotation(annotation: Any) -> bool:
    return _runtime_annotation_matches(annotation, {"ContainerCallRuntimeContext"})


def _is_slot_call_carrier_annotation(annotation: Any) -> bool:
    return _runtime_annotation_matches(
        annotation,
        {
            "ExternalStoreRef",
            "PyrolyzeMountAdvertisementRequest",
            "UseEffectRequest",
            "UseEffectAsyncRequest",
        },
    )


def _runtime_annotation_matches(annotation: Any, type_names: set[str]) -> bool:
    if annotation is None or annotation is inspect.Signature.empty:
        return False
    if isinstance(annotation, str):
        return any(name in annotation for name in type_names)
    if getattr(annotation, "__name__", None) in type_names:
        return True
    origin = get_origin(annotation)
    if origin is not None:
        if getattr(origin, "__name__", None) in type_names:
            return True
        if origin is Annotated:
            args = get_args(annotation)
            return bool(args) and _runtime_annotation_matches(args[0], type_names)
    return any(name in repr(annotation) for name in type_names)


def _runtime_annotation_is_event_handler(annotation: Any) -> bool:
    return _runtime_annotation_matches(
        annotation,
        {
            "PyrolyzeHandler",
            "PyrolyteHandler",
            "PyrolyzeEventParam",
        },
    )


def _annotation_contains_event_handler(
    annotation: ast.AST | None,
    *,
    event_handler_type_names: set[str],
) -> bool:
    if annotation is None:
        return False
    for node in ast.walk(annotation):
        if isinstance(node, ast.Name) and node.id in event_handler_type_names:
            return True
        if isinstance(node, ast.Attribute) and node.attr in _EVENT_HANDLER_TYPES:
            return True
    return False


def _callable_kind_for_name(name: str, *, state: _LoweringState) -> str | None:
    if name in state.top_level_component_names:
        return _CALLABLE_KIND_COMPONENT_REF
    if name in state.slotted_helper_names:
        return _CALLABLE_KIND_SLOT_CALLABLE
    return state.callable_kinds.get(name)


def _is_pyrolyze_sensitive_call(call: ast.Call, *, state: _LoweringState) -> bool:
    if _is_app_context_override_call(call):
        return True
    call_name = _call_name(call)
    if call_name is None:
        return False
    callable_kind = _callable_kind_for_name(call_name, state=state)
    return callable_kind in {_CALLABLE_KIND_COMPONENT_REF, _CALLABLE_KIND_SLOT_CALLABLE}


def _is_container_candidate_call(call: ast.Call, *, state: _LoweringState) -> bool:
    call_name = _call_name(call)
    if call_name is None:
        return False
    return _callable_kind_for_name(call_name, state=state) == _CALLABLE_KIND_COMPONENT_REF


def _is_mount_call(call: ast.Call, *, state: _LoweringState) -> bool:
    call_name = _call_name(call)
    return call_name is not None and call_name in state.mount_helper_names


def _is_app_context_override_call(call: ast.Call) -> bool:
    if not isinstance(call.func, ast.Subscript):
        return False
    return _call_qualified_name(call.func.value) == _APP_CONTEXT_OVERRIDE_HELPER


def _app_context_override_key_exprs(
    call: ast.Call,
    *,
    state: _LoweringState,
    error_node: ast.AST,
) -> tuple[ast.expr, ...]:
    if not isinstance(call.func, ast.Subscript):
        raise error_from_node(
            error_node,
            code="PYR-E-APP-CONTEXT-OVERRIDE-SHAPE",
            message="app_context_override must be subscripted with one or more fixed keys",
            module_name=state.module_name,
            suggested_fix="use_app_context_override_with_fixed_keys",
        )
    slice_node = call.func.slice
    raw_keys = tuple(slice_node.elts) if isinstance(slice_node, ast.Tuple) else (slice_node,)
    if not raw_keys:
        raise error_from_node(
            error_node,
            code="PYR-E-APP-CONTEXT-OVERRIDE-EMPTY",
            message="app_context_override[...] requires at least one fixed key",
            module_name=state.module_name,
            suggested_fix="provide_one_or_more_fixed_keys",
        )
    invalid = next((expr for expr in raw_keys if not _is_static_app_context_key_expr(expr, state=state)), None)
    if invalid is not None:
        raise error_from_node(
            invalid,
            code="PYR-E-APP-CONTEXT-OVERRIDE-KEYS",
            message="app_context_override[...] requires static key references like NAME, module.NAME, or Class.NAME",
            module_name=state.module_name,
            suggested_fix="replace_computed_key_with_static_reference",
        )
    return cast(tuple[ast.expr, ...], raw_keys)


def _is_static_app_context_key_expr(expr: ast.expr, *, state: _LoweringState) -> bool:
    if isinstance(expr, ast.Name):
        return expr.id not in state.dirty_by_name
    if isinstance(expr, ast.Attribute):
        return _is_static_app_context_key_expr(cast(ast.expr, expr.value), state=state)
    return False


def _update_callable_kind_from_assignment(target: ast.expr, value: ast.AST, *, state: _LoweringState) -> None:
    if not isinstance(target, ast.Name):
        return
    if isinstance(value, ast.Name):
        callable_kind = state.callable_kinds.get(value.id)
        if callable_kind is not None:
            state.callable_kinds[target.id] = callable_kind
        return
    if isinstance(value, ast.Call):
        call_name = _call_name(value)
        if call_name is None:
            return
        callable_kind = state.callable_return_kinds.get(call_name)
        if callable_kind is not None:
            state.callable_kinds[target.id] = callable_kind


def _callable_kind_from_annotation(annotation: ast.AST | None) -> str | None:
    if annotation is None:
        return None
    saw_callable = False
    for node in ast.walk(annotation):
        if isinstance(node, ast.Name):
            if node.id == "SlotCallable":
                return _CALLABLE_KIND_SLOT_CALLABLE
            if node.id == "ComponentRef":
                return _CALLABLE_KIND_COMPONENT_REF
            if node.id == "Callable":
                saw_callable = True
        if isinstance(node, ast.Attribute):
            if node.attr == "SlotCallable":
                return _CALLABLE_KIND_SLOT_CALLABLE
            if node.attr == "ComponentRef":
                return _CALLABLE_KIND_COMPONENT_REF
            if node.attr == "Callable":
                saw_callable = True
    if saw_callable:
        return _CALLABLE_KIND_PLAIN_CALLABLE
    return None


def _callable_kind_from_runtime_annotation(annotation: Any) -> str | None:
    if annotation in {None, inspect.Signature.empty}:
        return None
    if isinstance(annotation, str):
        compact = annotation.replace(" ", "")
        if "SlotCallable[" in compact or "PyrolyzeSlottedParam" in compact:
            return _CALLABLE_KIND_SLOT_CALLABLE
        if "ComponentRef[" in compact or compact.endswith(".ComponentRef"):
            return _CALLABLE_KIND_COMPONENT_REF
        if compact in {"Callable", "typing.Callable", "collections.abc.Callable"} or compact.startswith(
            ("Callable[", "typing.Callable[", "collections.abc.Callable[")
        ):
            return _CALLABLE_KIND_PLAIN_CALLABLE
        return None

    origin = get_origin(annotation)
    if origin is not None:
        origin_name = getattr(origin, "__name__", None)
        if origin_name == "ComponentRef":
            return _CALLABLE_KIND_COMPONENT_REF
        if origin_name == "Callable":
            return _CALLABLE_KIND_PLAIN_CALLABLE
        if str(origin) in {"typing.Callable", "collections.abc.Callable"}:
            return _CALLABLE_KIND_PLAIN_CALLABLE
        if str(origin) == "typing.Annotated":
            args = get_args(annotation)
            if args:
                extras = args[1:]
                if any(type(extra).__name__ == "PyrolyzeSlottedParam" for extra in extras):
                    return _CALLABLE_KIND_SLOT_CALLABLE
                return _callable_kind_from_runtime_annotation(args[0])
    text = repr(annotation)
    if text.startswith("typing.Callable") or text.startswith("collections.abc.Callable"):
        return _CALLABLE_KIND_PLAIN_CALLABLE
    if "SlotCallable" in text or "PyrolyzeSlottedParam" in text:
        return _CALLABLE_KIND_SLOT_CALLABLE
    if text.startswith("ComponentRef") or ".ComponentRef" in text:
        return _CALLABLE_KIND_COMPONENT_REF
    return None


def _decorator_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _call_name(node: ast.AST) -> str | None:
    if not isinstance(node, ast.Call):
        return None
    return _call_qualified_name(node.func)


def _call_qualified_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _call_qualified_name(node.value)
        if parent is None:
            return None
        return f"{parent}.{node.attr}"
    return None


def _support_reference(name: str, *, in_class_scope: bool) -> ast.expr:
    if not in_class_scope:
        return ast.Name(id=name, ctx=ast.Load())
    return ast.Subscript(
        value=ast.Call(func=ast.Name(id="globals", ctx=ast.Load()), args=[], keywords=[]),
        slice=ast.Constant(name),
        ctx=ast.Load(),
    )
