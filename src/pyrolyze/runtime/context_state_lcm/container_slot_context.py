from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from pyrolyze.runtime.slot_identity import ModuleId

from .context_base import PASS_TX_KEY, ContextBaseStateMgr
from .lifecycle_adapter import local_store, managed, managed_context
from .rerunnable_slot_context import RerunnableSlotContextStateMgr


@dataclass(frozen=True, slots=True)
class ContainerScopeKey:
    """Key-path segment that scopes a container helper's own slots.

    A `@pyrolyze` container helper runs on its container slot. Without this
    segment the helper's slot ids would be identical at every call site of the
    helper in the enclosing render context (RT-11). The authored `with` body
    also runs on the container slot but its slot ids are already distinct per
    call site, so it keeps the container slot's plain key path.
    """

    module_id: ModuleId
    slot_index: int


@managed_context
class ContainerSlotContextStateMgr(RerunnableSlotContextStateMgr):
    _expects_native_root: bool = local_store(default=False)
    _committed_native_root: bool = managed(
        default=False, init=False, tx_key=PASS_TX_KEY
    )
    # Depth of the helper's own pass scopes (every lowered `@pyrolyze` body
    # opens one); the authored `with` body runs outside them.
    _helper_scope_depth: int = local_store(default=0)

    @contextmanager
    def pass_scope(self) -> Iterator[Any]:
        with ContextBaseStateMgr.pass_scope(self) as scope:
            self._helper_scope_depth += 1
            try:
                yield scope
            finally:
                self._helper_scope_depth -= 1

    def runtime_key_path(self) -> tuple[Any, ...]:
        slot_id = self.current_slot_id()
        if self._helper_scope_depth == 0:
            return slot_id.key_path
        return slot_id.key_path + (
            ContainerScopeKey(module_id=slot_id.module_id, slot_index=slot_id.slot_index),
        )
