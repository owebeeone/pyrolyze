from __future__ import annotations

from typing import Any, Self

from pyrolyze.runtime.slot_kinds import ContextKind
from ._base import StateMgrBase
from .completion_lookup import _note_membership_change, _require_completion
from .context_base import ContextBaseStateMgr


class SlotContextStateMgr(StateMgrBase):
    @classmethod
    def create(cls, owner: Any, **kwargs: Any) -> Self:
        state = super().create(owner=owner, **kwargs)
        state.attach_to_graph()
        return state

    def attach_to_graph(self) -> None:
        self._render_context_state_mgr.register_slot_state_mgr(self)
        self._parent_state_mgr.register_child_state_mgr(self._slot_id, self)

    def current_slot_id(self) -> Any:
        return self._slot_id

    def current_generation_id(self) -> int:
        return self._render_context_state_mgr.current_generation_id()

    def context_kind(self) -> ContextKind:
        return self._context_kind

    def visit_self_and_dirty(self) -> bool:
        self.require_active_scope()
        return self._invoke_dirty

    def _deactivate_write_scope(self) -> Any:
        if isinstance(self, ContextBaseStateMgr):
            return self.publish_write_scope()
        return self._render_context_state_mgr.publish_write_scope()

    def deactivate(self) -> None:
        _require_completion(self).require_retirement_allowed(self)
        with self._deactivate_write_scope():
            children = self.children_state if isinstance(self, ContextBaseStateMgr) else self.children_by_slot_id()
            for child_state_mgr in list(children.values()):
                child_state_mgr.deactivate()
            _note_membership_change(self)
            self.children_state = {}

            self._render_context_state_mgr.unregister_slot(self._slot_id)
            parent_children = dict(self._parent_state_mgr.children_state)
            if parent_children.get(self._slot_id) is self:
                parent_children.pop(self._slot_id, None)
                _note_membership_change(self._parent_state_mgr)
                self._parent_state_mgr.children_state = parent_children
