from pyrolyze.api import CallFromNonPyrolyzeContext as __pyr_CallFromNonPyrolyzeContext, ComponentMetadata as __pyr_ComponentMetadata, pyrolyze_component_ref as __pyr_component_ref
from pyrolyze.runtime import LiteralFunctionProvider as __pyr_LiteralFunctionProvider, SlotId as __pyr_SlotId, dm_from_dirty_state as __pyr_dm_from_dirty_state, dirtyof as __pyr_dirtyof, module_registry as __pyr_module_registry, slot_params as __pyr_slot_params, slot_params_dirt as __pyr_slot_params_dirt
__pyr_module_id = __pyr_module_registry.module_id(__name__)
from pyrolyze.api import UIElement, call_native, pyrolyze

def Label(*, text: str) -> UIElement:
    return UIElement(kind='Label', props={'text': text})

def __pyr_label_panel(__pyr_ctx, __pyr_dirty_state, text: str):
    with __pyr_ctx.pass_scope():
        __pyr_dm = globals()['__pyr_dm_from_dirty_state'](__pyr_dirty_state)
        __pyr_ctx.call_native(Label, text=text, __pyr_call_site_id=1)

@__pyr_component_ref(__pyr_ComponentMetadata('label_panel', __pyr_label_panel))
def label_panel(text: str) -> None:
    raise __pyr_CallFromNonPyrolyzeContext('label_panel')
