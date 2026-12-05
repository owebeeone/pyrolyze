from __future__ import annotations

from threading import get_ident
from typing import Any, Callable

from .lifecycle_adapter import TransactionManager
from pyrolyze.runtime.slot_kinds import ContextKind
from pyrolyze.runtime.trace import TraceChannel, emit_trace, trace_enabled

from ._base import USE_OWNER
from .context_base import ContextBaseStateMgr
from .context_base import PASS_TX_KEY
from .field_only_render import _field_only_completion
from ._support import DuplicateMountAdvertisementError, MountAdvertisementContextError, REFRACTOR_RUNTIME, _InvalidationScheduler, _resolve_mount_advertisement_owner


class RenderContextStateMgr(ContextBaseStateMgr):
    def __init__(
        self,
        owner: Any,
        *,
        owner_slot_state_mgr: Any | None = None,
        scheduler_root_state_mgr: Any | None = None,
        app_context_store: Any | None = None,
        authored_app_context_lookup: Any | None = None,
        scheduler: Any | None = None,
        **kwargs: Any,
    ) -> None:
        shared_completion = (
            None if scheduler_root_state_mgr is None else _field_only_completion(scheduler_root_state_mgr)
        )
        owner_completion = _field_only_completion(owner_slot_state_mgr)
        if owner_completion is not None and (
            shared_completion is not owner_completion
            or scheduler_root_state_mgr is not owner_completion.root
        ):
            owner_completion.reject("nested render scheduler ownership does not match")
        if shared_completion is not None:
            from pyrolyze.runtime.context_lifecycle import RenderContext
            from pyrolyze.runtime.context_lifecycle import ComponentCallSlotContext
            from .component_call_slot_context import ComponentCallSlotContextStateMgr

            if (
                type(self) is not RenderContext
                or owner is not self
                or type(owner_slot_state_mgr) is not ComponentCallSlotContext
                or _field_only_completion(owner_slot_state_mgr) is not shared_completion
                or owner_slot_state_mgr._parent_state_mgr.children_state.get(
                    owner_slot_state_mgr.current_slot_id()
                ) is not owner_slot_state_mgr
            ):
                shared_completion.reject("nested render requires an owned component")
            if owner_slot_state_mgr._child_context_state_mgr is not None:
                shared_completion.reject("owned render already has a child")
        super().__init__(
            owner=owner,
            transaction_manager=(
                shared_completion.root._transaction_manager if shared_completion is not None
                else TransactionManager(tx_keys={PASS_TX_KEY})
            ),
            render_context_state_mgr=None,
            **kwargs,
        )
        self._slots_by_id: dict[Any, Any] = {}
        self._field_only_completion = None
        self._mount_advertisements_by_slot: dict[Any, Any] = {}
        self._owner_slot_state_mgr = owner_slot_state_mgr
        self._mounted_callback: Callable[[], None] | None = None
        # Set by unmount() on a root; cleared by the next mount().
        self._unmounted = False
        self._flush_poster: Callable[[Callable[[], None]], None] | None = None
        self._flush_posted = False
        self._flush_running = False
        # Thread that mounts and flushes; meaningful on the scheduler root.
        self._render_thread_id: int | None = None
        if scheduler_root_state_mgr is None:
            self._scheduler_root_state_mgr = self
            self._scheduler = scheduler if scheduler is not None else _InvalidationScheduler()
            self._app_context_store = app_context_store
            self._authored_app_context_lookup = authored_app_context_lookup
        else:
            self._scheduler_root_state_mgr = scheduler_root_state_mgr
            self._scheduler = scheduler_root_state_mgr._scheduler
            self._app_context_store = scheduler_root_state_mgr._app_context_store
            self._authored_app_context_lookup = (
                scheduler_root_state_mgr._authored_app_context_lookup
                if authored_app_context_lookup is None
                else authored_app_context_lookup
            )
        if shared_completion is not None:
            shared_completion.note_render_root(self)

    def _require_owned_render(self) -> None:
        completion = _field_only_completion(self)
        owner_slot = self._owner_slot_state_mgr
        if (
            completion is not None
            and owner_slot is not None
            and owner_slot._child_context_state_mgr is not self
        ):
            completion.reject("owned render is not the component's installed child")

    def context_kind(self) -> Any:
        return self._context_kind

    def register_slot(self, slot: Any) -> None:
        self.register_slot_state_mgr(slot)

    def register_slot_state_mgr(self, slot_state_mgr: Any) -> None:
        completion = _field_only_completion(self)
        if completion is not None:
            owner = completion.active
            assert owner is not None
            next_slots = dict(self._slots_by_id)
            next_slots[slot_state_mgr.current_slot_id()] = slot_state_mgr
            owner._require_open()
            owner._require_identity()
            completion.note_render_root(self)
            self._slots_by_id = next_slots
            return
        self._slots_by_id[slot_state_mgr.current_slot_id()] = slot_state_mgr

    def unregister_slot(self, slot_id: Any) -> None:
        completion = _field_only_completion(self)
        if completion is not None:
            completion.note_render_root(self)
        self._slots_by_id.pop(slot_id, None)

    def get_registered_slot(self, slot_id: Any) -> Any | None:
        slot_state_mgr = self._slots_by_id.get(slot_id)
        if slot_state_mgr is None:
            return None
        return slot_state_mgr.owner

    def clear_registered_slots(self) -> None:
        completion = _field_only_completion(self)
        if completion is not None:
            completion.note_render_root(self)
        self._slots_by_id.clear()

    def mount(self, boundary_facade: Any = USE_OWNER, callback: Callable[[], None] | None = None) -> None:
        self._require_owned_render()
        boundary_facade = self._resolve_owner_arg(boundary_facade)
        if callback is None:
            raise RuntimeError("mount callback is required")
        self._mounted_callback = callback
        self._unmounted = False
        scheduler_root = self._scheduler_root_state_mgr
        scheduler_root._render_thread_id = get_ident()
        # A mount is a render in progress: a flush pumped from inside it (a
        # mount-time effect that runs the host event loop) must wait for it.
        was_running = scheduler_root._flush_running
        scheduler_root._flush_running = True
        try:
            self._run_boundary(boundary_facade)
        finally:
            scheduler_root._flush_running = was_running
            if not was_running:
                scheduler_root._post_flush_if_needed(was_pending=False)

    def unmount(self, boundary_facade: Any = USE_OWNER) -> None:
        """Retire the whole mounted tree now, without waiting for garbage collection.

        Runs one empty render pass through the normal completion path, so every
        component, effect cleanup, ``use_unmount`` callback and subscription is
        retired exactly as conditional removal would retire it. Pending flush
        work is discarded and later invalidations are dropped. Calling it again,
        or on a root that was never mounted, does nothing. If retirement raises,
        the tree stays mounted and the error propagates.
        """
        if self._owner_slot_state_mgr is not None:
            raise RuntimeError("only a root render context can be unmounted")
        boundary_facade = self._resolve_owner_arg(boundary_facade)
        callback = self._mounted_callback
        if callback is None:
            return
        if self._flush_running:
            raise RuntimeError("cannot unmount a render context while it is rendering")

        def retire_all() -> None:
            with self.pass_scope():
                pass

        self._mounted_callback = retire_all
        self._flush_running = True
        try:
            self._run_boundary(boundary_facade)
        except BaseException:
            self._mounted_callback = callback
            raise
        finally:
            self._flush_running = False
        self._mounted_callback = None
        self._unmounted = True
        scheduler = self._scheduler
        for boundary in (*scheduler.queue, *scheduler.deferred):
            scheduler.remove(boundary)

    def _run_boundary(self, boundary_facade: Any = USE_OWNER) -> None:
        completion = _field_only_completion(self)
        if completion is None:
            raise RuntimeError("render completion is not configured")
        with completion.attempt_scope():
            self._run_field_only_boundary(boundary_facade)

    def _run_field_only_boundary(self, boundary_facade: Any) -> None:
        self._require_owned_render()
        boundary_facade = self._resolve_owner_arg(boundary_facade)
        callback = self._mounted_callback
        if callback is None:
            raise RuntimeError("render context is not mounted")
        pass_state = self._pass_state_completion()
        owner_slot = self._owner_slot_state_mgr
        if pass_state is not None:
            self._capture_pass_revision()
            if owner_slot is not None:
                owner_slot._capture_pass_revision()
        self._scheduler.enter_active(boundary_facade)
        if trace_enabled(TraceChannel.BOUNDARY):
            emit_trace(
                TraceChannel.BOUNDARY,
                "start",
                boundary=self._debug_boundary_id(),
                queued=tuple(boundary._debug_boundary_id() for boundary in self._scheduler.queue),
            )
        try:
            callback()
            if pass_state is not None:
                self._invoke_dirty = False
                if owner_slot is not None:
                    # A scheduled child rerender need not revisit its parent.
                    owner_slot._invoke_dirty = False
        except BaseException:
            if trace_enabled(TraceChannel.BOUNDARY):
                emit_trace(TraceChannel.BOUNDARY, "error", boundary=self._debug_boundary_id())
            raise
        finally:
            self._scheduler.exit_active(boundary_facade)
            if trace_enabled(TraceChannel.BOUNDARY):
                emit_trace(TraceChannel.BOUNDARY, "end", boundary=self._debug_boundary_id())

    def pass_scope(self) -> Any:
        return super().pass_scope()

    def set_flush_poster(self, post: Callable[[Callable[[], None]], None]) -> None:
        self._scheduler_root_state_mgr._flush_poster = post

    def post_if_off_render_thread(self, callback: Callable[[], None]) -> bool:
        """Post ``callback`` to the render thread when called from any other thread.

        Render state is not thread-safe. A store that notifies from its own
        thread would otherwise mark it dirty while the render thread flushes,
        which can lose the refresh for good. Returns False, leaving the caller
        to act directly, on the render thread or when no flush poster is set.
        """
        scheduler_root = self._scheduler_root_state_mgr
        post = scheduler_root._flush_poster
        render_thread_id = scheduler_root._render_thread_id
        if post is None or render_thread_id is None or render_thread_id == get_ident():
            return False
        post(callback)
        return True

    def run_pending_invalidations(self) -> None:
        scheduler_root = self._scheduler_root_state_mgr
        scheduler = scheduler_root._scheduler
        if scheduler_root._flush_running:
            return None
        if trace_enabled(TraceChannel.FLUSH):
            emit_trace(
                TraceChannel.FLUSH,
                "start",
                queued=tuple(boundary._debug_boundary_id() for boundary in scheduler.queue),
            )
        scheduler_root._render_thread_id = get_ident()
        scheduler_root._flush_posted = False
        scheduler_root._flush_running = True
        try:
            while True:
                boundary = scheduler.pop_next()
                if boundary is None:
                    break
                if not boundary._is_installed_boundary():
                    continue
                # A boundary that raises is not re-queued: it keeps its dirty
                # marks and reruns on its next invalidation, so a component
                # that keeps failing cannot turn the flush into a busy loop.
                boundary._run_boundary()
        finally:
            scheduler_root._flush_running = False
            # Re-post on every exit, so work queued behind a failed boundary
            # (and every later update) still gets a flush.
            scheduler_root._post_flush_if_needed(was_pending=False)
        if trace_enabled(TraceChannel.FLUSH):
            emit_trace(
                TraceChannel.FLUSH,
                "end",
                queued=tuple(boundary._debug_boundary_id() for boundary in scheduler_root._scheduler.queue),
            )
        return None

    def begin_pass(self) -> None:
        super().begin_pass()



    def debug_children_of(self, slot_id: Any = None) -> tuple[Any, ...]:
        if slot_id is None:
            children = self.current.children_state if _field_only_completion(self) is not None else self.children_state
        else:
            slot = self._published_slot(slot_id)
            if slot is None:
                return ()
            children = slot.children_by_slot_id()
        return tuple(children.keys())

    def debug_is_active(self, slot_id: Any) -> bool:
        return self._published_slot(slot_id) is not None

    def _published_slot(self, slot_id: Any) -> Any | None:
        if _field_only_completion(self) is None:
            return self.get_registered_slot(slot_id)

        def find(parent: ContextBaseStateMgr) -> Any | None:
            for child_id, child in parent.current.children_state.items():
                if child_id == slot_id:
                    return child.owner
                if isinstance(child, ContextBaseStateMgr):
                    found = find(child)
                    if found is not None:
                        return found
            return None

        return find(self)

    def debug_pending_boundaries(self) -> tuple[Any, ...]:
        scheduler_root = self._scheduler_root_state_mgr
        return tuple(boundary._debug_boundary_id() for boundary in scheduler_root._scheduler.queue)

    def debug_mount_advertisements(self) -> tuple[Any, ...]:
        completion = _field_only_completion(self)
        if completion is not None:
            return completion.committed_mount_advertisements(self)
        return tuple(self._mount_advertisements_by_slot.values())

    def debug_ui(self, slot_id: Any = None) -> tuple[Any, ...]:
        if slot_id is None:
            return self.committed_ui()
        else:
            slot = self._published_slot(slot_id)
            if slot is None:
                return ()
            return slot.committed_ui()

    def committed_ui(self) -> tuple[Any, ...]:
        return super().committed_ui()

    def refresh_committed_ui_from_children(self) -> None:
        self._require_owned_render()
        self.ui_state = self.build_committed_ui()
        owner_slot_state_mgr = self._owner_slot_state_mgr
        if owner_slot_state_mgr is None:
            return
        owner_slot_state_mgr.ui_state = self.ui_state
        owner_slot_state_mgr._parent_state_mgr.refresh_committed_ui_from_children()

    def walk_context_graph(self, boundary_facade: Any = USE_OWNER, listener: object | None = None) -> None:
        boundary_facade = self._resolve_owner_arg(boundary_facade)
        if listener is None:
            raise RuntimeError("listener is required")
        if REFRACTOR_RUNTIME.walk_context_graph is None:
            raise RuntimeError("context graph walker is not configured")
        REFRACTOR_RUNTIME.walk_context_graph(boundary_facade, listener)

    def close_app_contexts(self) -> None:
        self._scheduler_root_state_mgr._app_context_store.close_all()

    def _debug_boundary_id(self) -> Any:
        if self._owner_slot_state_mgr is None:
            return None
        return self._owner_slot_state_mgr.current_slot_id()

    def _is_ancestor_boundary_of(self, other: Any) -> bool:
        current_state_mgr = other
        while current_state_mgr is not None:
            if current_state_mgr is self:
                return True
            owner_slot_state_mgr = getattr(current_state_mgr, "_owner_slot_state_mgr", None)
            current_state_mgr = (
                owner_slot_state_mgr._render_context_state_mgr
                if owner_slot_state_mgr is not None
                else None
            )
        return False

    def _remove_from_scheduler(self, boundary_facade: Any = USE_OWNER) -> None:
        boundary_facade = self._resolve_owner_arg(boundary_facade)
        self._scheduler.remove(boundary_facade)


    def _post_flush_if_needed(self, *, was_pending: bool) -> None:
        scheduler_root = self._scheduler_root_state_mgr
        if scheduler_root._flush_poster is None:
            return
        if was_pending or not scheduler_root._scheduler.has_pending_work():
            return
        if scheduler_root._flush_posted or scheduler_root._flush_running:
            return
        scheduler_root._flush_posted = True
        scheduler_root._flush_poster(lambda: scheduler_root._run_posted_flush())

    def _run_posted_flush(self) -> None:
        # The posted callback is consumed even when it finds a render already
        # running; that render re-posts any remaining work when it finishes.
        self._flush_posted = False
        self.run_pending_invalidations()


    def _is_installed_boundary(self) -> bool:
        """Whether this render is still mounted where its owner slot installed it.

        Retirement detaches a component's child render (clearing its mount
        callback) and removes it from the scheduler, and ``unmount()`` retires
        a root; work requested afterwards, such as a ``use_state`` setter fired
        by a timer after unmount, has nothing left to render.
        """
        owner_slot = self._owner_slot_state_mgr
        if owner_slot is None:
            return not self._unmounted
        return self._mounted_callback is not None and owner_slot._child_context_state_mgr is self

    @staticmethod
    def _invalidation_boundary_of(slot_state_mgr: Any) -> Any:
        current = slot_state_mgr._parent_state_mgr
        while current is not None:
            if current.context_kind() in {
                ContextKind.RENDER_ROOT,
                ContextKind.COMPONENT_RENDER,
            }:
                return current
            current = current._parent_state_mgr
        return slot_state_mgr._render_context_state_mgr

    def queue_invalidation_from(self, slot: object, *, include_source: bool = True) -> None:
        slot_state_mgr = slot
        if not self._invalidation_boundary_of(slot_state_mgr)._is_installed_boundary():
            if trace_enabled(TraceChannel.INVALIDATION):
                emit_trace(
                    TraceChannel.INVALIDATION,
                    "dropped",
                    source_slot=slot_state_mgr.current_slot_id(),
                )
            return
        boundary_state_mgr = slot_state_mgr._render_context_state_mgr
        completion = _field_only_completion(self)
        note_invalidation = getattr(completion, "note_invalidation", None)
        scheduler_root = boundary_state_mgr._scheduler_root_state_mgr
        was_pending = scheduler_root._scheduler.has_pending_work()
        if include_source:
            slot_state_mgr._invoke_dirty = True
            if note_invalidation is not None:
                note_invalidation(slot_state_mgr)

        current = slot_state_mgr._parent_state_mgr
        dirty_contexts = 0
        while current is not None:
            dirty_contexts += 1
            current._invoke_dirty = True
            if note_invalidation is not None:
                note_invalidation(current)
            current_state_mgr = current
            if current_state_mgr.context_kind() in {
                ContextKind.RENDER_ROOT,
                ContextKind.COMPONENT_RENDER,
            }:
                boundary_state_mgr = current_state_mgr
                break
            current = current._parent_state_mgr

        owner_slot_state_mgr = boundary_state_mgr._owner_slot_state_mgr
        if owner_slot_state_mgr is not None:
            owner_slot_state_mgr._invoke_dirty = True
            if note_invalidation is not None:
                note_invalidation(owner_slot_state_mgr)

        boundary_state_mgr._scheduler.request(boundary_state_mgr.owner)
        scheduler_root._post_flush_if_needed(was_pending=was_pending)
        if trace_enabled(TraceChannel.INVALIDATION):
            emit_trace(
                TraceChannel.INVALIDATION,
                "queued",
                source_slot=slot_state_mgr.current_slot_id(),
                boundary=boundary_state_mgr._debug_boundary_id(),
                owner_slot=owner_slot_state_mgr.current_slot_id() if owner_slot_state_mgr is not None else None,
                include_source=include_source,
                dirty_contexts=dirty_contexts,
                queued=tuple(item._debug_boundary_id() for item in boundary_state_mgr._scheduler.queue),
            )

    def enqueue_post_commit(self, callback: Callable[[], None]) -> None:
        completion = _field_only_completion(self)
        if completion is None:
            raise RuntimeError("render completion is not configured")
        completion.enqueue_post_commit(self, callback)

    def publish_mount_advertisement(self, slot: Any, request: Any) -> Any:
        slot_state_mgr = slot
        parent = _resolve_mount_advertisement_owner(slot_state_mgr._parent_state_mgr)
        if parent is None:
            raise MountAdvertisementContextError("advertise_mount() requires a native container owner")
        if not (parent._expects_native_root or parent._committed_native_root):
            raise MountAdvertisementContextError(
                "advertise_mount() requires a native container node owner"
            )
        mount_owner_id = parent.current_slot_id()
        if mount_owner_id is None:
            raise MountAdvertisementContextError(
                "advertise_mount() could not resolve a container slot owner"
            )
        from pyrolyze.api import PyrolyzeMountAdvertisement

        return PyrolyzeMountAdvertisement(
            key=request.key,
            selectors=request.selectors,
            default=request.default,
            source_slot_id=slot_state_mgr.current_slot_id(),
            surface_owner_id=mount_owner_id,
            mount_owner_id=mount_owner_id,
        )

    def withdraw_mount_advertisement(self, slot_id: Any) -> None:
        if slot_id not in self._mount_advertisements_by_slot:
            return
        next_entries = dict(self._mount_advertisements_by_slot)
        next_entries.pop(slot_id, None)
        self._mount_advertisements_by_slot = next_entries

    def _validate_mount_advertisement_surface(
        self,
        advertisements_by_slot: dict[Any, Any],
        *,
        surface_owner_id: Any,
    ) -> None:
        surface_entries = [
            advertisement
            for advertisement in advertisements_by_slot.values()
            if advertisement.surface_owner_id == surface_owner_id
        ]
        seen_keys: list[object] = []
        seen_default = False
        for advertisement in surface_entries:
            if any(advertisement.key == existing_key for existing_key in seen_keys):
                raise DuplicateMountAdvertisementError(
                    f"duplicate mount advertisement key {advertisement.key!r}"
                )
            seen_keys.append(advertisement.key)
            if advertisement.default:
                if seen_default:
                    raise DuplicateMountAdvertisementError(
                        "duplicate default mount advertisement"
                    )
                seen_default = True
