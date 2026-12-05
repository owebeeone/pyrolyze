"""Find the render completion that owns a context.

Every independent root installs one completion; nested roots share their
scheduler root's. This module stays import-light so state managers can use it
without importing the completion implementation.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .render_completion import _RenderCompletion


def _nearest_render_state(context: Any) -> Any:
    resolve = getattr(context, "root_context_state_mgr", None)
    if resolve is not None:
        return resolve()
    return getattr(context, "_render_context_state_mgr", None) or context


def _completion_of(context: Any) -> _RenderCompletion | None:
    if context is None:
        return None
    root = context._render_context_state_mgr
    if root is None:
        root = context
    try:
        return root._scheduler_root_state_mgr._field_only_completion
    except AttributeError:
        return _construction_completion(root)


def _construction_completion(context: Any) -> _RenderCompletion | None:
    # Construction also accepts graph adapters without runtime context fields.
    root = _nearest_render_state(context)
    scheduler_root = getattr(root, "_scheduler_root_state_mgr", root)
    return getattr(scheduler_root, "_field_only_completion", None)


def _note_membership_change(state: Any) -> None:
    """Record that ``state`` rewrote its children or component selection."""
    completion = _completion_of(state)
    if completion is not None:
        completion.note_membership_change(state)


def _require_completion(context: Any) -> _RenderCompletion:
    """The completion of a context that belongs to a render root."""
    completion = _completion_of(context)
    if completion is None:
        raise RuntimeError("render completion is not configured")
    return completion
