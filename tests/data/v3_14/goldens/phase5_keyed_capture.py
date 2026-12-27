from pyrolyze.api import CallFromNonPyrolyzeContext as __pyr_CallFromNonPyrolyzeContext, ComponentMetadata as __pyr_ComponentMetadata, pyrolyze_component_ref as __pyr_component_ref
from pyrolyze.runtime import LiteralFunctionProvider as __pyr_LiteralFunctionProvider, SlotId as __pyr_SlotId, dm_from_dirty_state as __pyr_dm_from_dirty_state, dirtyof as __pyr_dirtyof, module_registry as __pyr_module_registry, slot_params as __pyr_slot_params, slot_params_dirt as __pyr_slot_params_dirt
__pyr_module_id = __pyr_module_registry.module_id(__name__)
from pyrolyze.runtime.keyed_loop_scope import keyed_loop_scope as __pyr_keyed_loop_scope
__pyr_slot_1 = __pyr_SlotId(__pyr_module_id, 1, line_no=15, is_top_level=True)
__pyr_slot_2 = __pyr_SlotId(__pyr_module_id, 2, line_no=16, is_top_level=True)
__pyr_slot_3 = __pyr_SlotId(__pyr_module_id, 3, line_no=17, is_top_level=True)
__pyr_slot_4 = __pyr_SlotId(__pyr_module_id, 4, line_no=17, is_top_level=True)
__pyr_slot_5 = __pyr_SlotId(__pyr_module_id, 5, line_no=18, is_top_level=True)
__pyr_slot_6 = __pyr_SlotId(__pyr_module_id, 6, line_no=18, is_top_level=True)
from pyrolyze.api import PyrolyzeHandler, UIElement, call_native, keyed, pyrolyze
log: list[tuple[str, int, int]] = []

def __pyr_row(__pyr_ctx, __pyr_dirty_state, on_change: PyrolyzeHandler[[int], None]):
    with __pyr_ctx.pass_scope():
        __pyr_dm = globals()['__pyr_dm_from_dirty_state'](__pyr_dirty_state)
        __pyr_ctx.call_native(UIElement, kind='row', props={'change': on_change}, __pyr_call_site_id=1)

@__pyr_component_ref(__pyr_ComponentMetadata('row', __pyr_row))
def row(on_change: PyrolyzeHandler[[int], None]) -> None:
    raise __pyr_CallFromNonPyrolyzeContext('row')

def __pyr_panel(__pyr_ctx, __pyr_dirty_state, groups: list[tuple[str, list[int]]]):
    with __pyr_ctx.pass_scope():
        __pyr_dm = globals()['__pyr_dm_from_dirty_state'](__pyr_dirty_state)
        if __pyr_dm.bind.groups or __pyr_ctx.slot_needs_execution(__pyr_slot_1):
            with __pyr_keyed_loop_scope(__pyr_ctx.keyed_loop(__pyr_slot_1, groups, key_fn=lambda pair: pair[0])) as __pyr_ctx_slot_1_k_items:
                for __pyr_ctx_slot_1_k in __pyr_ctx_slot_1_k_items:
                    with __pyr_ctx_slot_1_k.pass_scope():
                        __pyr_item_dirty, __pyr_item_value = __pyr_ctx_slot_1_k.current_value()
                        __pyr_group_dirty, __pyr_items_dirty = __pyr_item_dirty
                        group, items = __pyr_item_value
                        if not (__pyr_dm.bind.groups or (__pyr_items_dirty or __pyr_group_dirty) or __pyr_ctx_slot_1_k.visit_self_and_dirty()):
                            continue
                        if __pyr_items_dirty or __pyr_group_dirty or __pyr_ctx_slot_1_k.slot_needs_execution(__pyr_slot_2):
                            with __pyr_keyed_loop_scope(__pyr_ctx_slot_1_k.keyed_loop(__pyr_slot_2, items, key_fn=lambda value: value)) as __pyr_ctx_slot_2_k_items:
                                for __pyr_ctx_slot_2_k in __pyr_ctx_slot_2_k_items:
                                    with __pyr_ctx_slot_2_k.pass_scope():
                                        __pyr_item_dirty, item = __pyr_ctx_slot_2_k.current_value()
                                        if not (__pyr_items_dirty or (__pyr_group_dirty or __pyr_item_dirty) or __pyr_ctx_slot_2_k.visit_self_and_dirty()):
                                            continue
                                        if (__pyr_group_dirty or __pyr_item_dirty) or __pyr_ctx_slot_2_k.slot_needs_execution(__pyr_slot_3):
                                            __pyr_ctx_slot_2_k.component_call(__pyr_slot_3, row, __pyr_ctx_slot_2_k.event_handler_binding(__pyr_slot_4, dirty=__pyr_group_dirty or __pyr_item_dirty, callback=(lambda scale, group, item: lambda event, /, *, scale=scale: log.append((group, item, event * scale)))(2, group, item)), dirty_state=__pyr_dirtyof(on_change=__pyr_group_dirty or __pyr_item_dirty))
                                        else:
                                            __pyr_ctx_slot_2_k.retain_slot(__pyr_slot_3)
                                        if (__pyr_group_dirty or __pyr_item_dirty) or __pyr_ctx_slot_2_k.slot_needs_execution(__pyr_slot_5):
                                            __pyr_ctx_slot_2_k.component_call(__pyr_slot_5, row, on_change=__pyr_ctx_slot_2_k.event_handler_binding(__pyr_slot_6, dirty=__pyr_group_dirty or __pyr_item_dirty, callback=(lambda group: lambda item: log.append((group, item, 0)))(group)), dirty_state=__pyr_dirtyof(on_change=__pyr_group_dirty or __pyr_item_dirty))
                                        else:
                                            __pyr_ctx_slot_2_k.retain_slot(__pyr_slot_5)
                        else:
                            __pyr_ctx_slot_1_k.retain_slot(__pyr_slot_2)
        else:
            __pyr_ctx.retain_slot(__pyr_slot_1)

@__pyr_component_ref(__pyr_ComponentMetadata('panel', __pyr_panel))
def panel(groups: list[tuple[str, list[int]]]) -> None:
    raise __pyr_CallFromNonPyrolyzeContext('panel')
