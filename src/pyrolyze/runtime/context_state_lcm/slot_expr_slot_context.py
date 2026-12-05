from __future__ import annotations

from typing import Any, Callable, Hashable

from .lifecycle_adapter import const, local_store, managed_context
from pyrolyze.runtime.call_site_context import CallSiteContextManager
from .completion_lookup import _require_completion
from ._base import _copy_parent_state_mgr, _copy_slot_id
from .rerunnable_slot_context import RerunnableSlotContextStateMgr


@managed_context
class SlotExprSlotContextStateMgr(RerunnableSlotContextStateMgr):
    _parent_state_mgr: Any = const(init=False, default_factory=_copy_parent_state_mgr)
    _slot_id: Any = const(init=False, default_factory=_copy_slot_id)
    _call_site_context_manager: CallSiteContextManager = local_store(
        default_factory=CallSiteContextManager,
    )
    _runtime_locals_by_slot_id: dict[Hashable, dict[str, Any]] = local_store(default_factory=dict)

    def runtime_locals(self, slot_id: Any) -> dict[str, Any]:
        return self._runtime_locals_by_slot_id.setdefault(slot_id, {})

    def append_slot_expr_post_commit_callback(self, callback: Callable[[], None]) -> None:
        self.require_active_scope()
        _require_completion(self).enqueue_post_commit(self, callback)

    def deactivate(self) -> None:
        with self.publish_write_scope():
            self._call_site_context_manager.close_all()
            self._runtime_locals_by_slot_id.clear()
            self.ui_state = ()
            super().deactivate()
