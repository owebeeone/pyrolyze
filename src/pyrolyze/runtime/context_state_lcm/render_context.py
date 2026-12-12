from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from threading import get_ident
from typing import Any, Callable
from weakref import ref

from .lifecycle_adapter import TransactionManager
from pyrolyze.api import MountDirective, UIElement
from pyrolyze.runtime.authored_mounts import (
    AUTHORED_MOUNT_ENGINE, AttachmentKey, AuthoredMountError, NativeCapacityError, RejectedNativeRoles,
    _attachments_by_role, recovery_role_groups, seal_exposed_mounts,
)
from pyrolyze.runtime.render_state import hold_render_state
from pyrolyze.runtime.slot_kinds import ContextKind
from pyrolyze.runtime.trace import TraceChannel, emit_trace, trace_enabled

from .context_base import ContextBaseStateMgr
from .context_base import PASS_TX_KEY
from .slot_context import SlotContextStateMgr
from .container_slot_context import ContainerSlotContextStateMgr, enclosing_native_host
from .component_call_slot_context import ComponentCallSlotContextStateMgr
from .completion_lookup import _completion_of, _require_completion
from ._support import DuplicateMountAdvertisementError, MountAdvertisementContextError, _InvalidationScheduler, _resolve_mount_advertisement_owner


class _ProjectionFailures(AuthoredMountError):
    """Keep independent invocation errors and their writers across rollback."""

    def __init__(self, problems: list[tuple[RenderContextStateMgr, AuthoredMountError]]) -> None:
        super().__init__("\n".join(str(problem) for _, problem in problems))
        self.problems = problems
        self.native_roles = problems[0][1].native_roles


class _DependentPlacement(Exception):
    """A recovery attempt changes attachments and must stay with its group."""

    def __init__(self, roles: frozenset[AttachmentKey] = frozenset()) -> None:
        super().__init__("recovery changes native attachments")
        self.roles = roles


@dataclass(frozen=True, slots=True)
class _PlacementRecovery:
    rejection: RejectedNativeRoles | None
    allowed_roles: frozenset[AttachmentKey] = frozenset()
    group: tuple[RenderContextStateMgr, ...] = ()
    waiters: dict[RenderContextStateMgr, int] = field(default_factory=dict, compare=False)
    writers: set[RenderContextStateMgr] = field(default_factory=set, compare=False)

    def capture_writers(self, error: NativeCapacityError) -> None:
        """Disambiguate a probe that also ran waiters, before staged roots roll back."""
        contested = {id(node) for node in error.reported_elements}
        owners: dict[int, RenderContextStateMgr] = {}
        for member in (*self.group, *self.waiters):
            roots = list(member.ui_state)
            while roots:
                node = roots.pop()
                if isinstance(node, MountDirective):
                    roots.extend(node.children)
                elif id(node) in contested:
                    previous = owners.get(id(node))
                    if previous is None or previous._is_ancestor_boundary_of(member):
                        owners[id(node)] = member
        if contested == owners.keys():
            self.writers.update(owners.values())


@dataclass(frozen=True, slots=True)
class _PendingCapacityConflict:
    """One reported placement and its writers, independent of retry dependencies."""

    writers: frozenset[tuple[ref[RenderContextStateMgr], int]]
    host_slot: object
    key: AttachmentKey
    message: str = field(compare=False)

    def reported_in(
        self, admitted: dict[RenderContextStateMgr, int], errors: list[Exception],
    ) -> bool:
        return all(
            (writer := weak()) is not None and admitted.get(writer) == revision
            for weak, revision in self.writers
        ) and any(
            isinstance(cause := error.__cause__, NativeCapacityError)
            and cause.host.slot_id == self.host_slot
            and cause.reported_key == self.key
            for error in errors
        )


def _settle_capacity(
    pending: list[_PendingCapacityConflict],
    provisional: list[tuple[set[RenderContextStateMgr], AuthoredMountError]],
    failed: dict[int, tuple[RenderContextStateMgr, int]],
    retries: dict[int, RenderContextStateMgr],
    failures: list[Exception],
) -> list[_PendingCapacityConflict]:
    """Resolve each dispute once using the admitted revisions, even if newer inputs arrived."""
    outstanding: dict[_PendingCapacityConflict, AuthoredMountError | None] = {}
    for issue in pending:
        if all(
            (writer := weak()) is not None and failed.get(id(writer)) == (writer, revision)
            for weak, revision in issue.writers
        ):
            outstanding[issue] = None
    for writers, error in provisional:
        cause = error.__cause__
        assert isinstance(cause, NativeCapacityError)
        if not writers or any(id(writer) not in failed for writer in writers):
            failures.append(error)
            continue
        revisions = frozenset((ref(writer), failed[id(writer)][1]) for writer in writers)
        issue = _PendingCapacityConflict(revisions, cause.host.slot_id, cause.reported_key, str(error))
        outstanding[issue] = error

    deferred = []
    for issue, original in outstanding.items():
        if all(id(weak()) in retries for weak, _ in issue.writers):
            deferred.append(issue)
        else:
            failures.append(original or AuthoredMountError(issue.message))
    return deferred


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
            None if scheduler_root_state_mgr is None else _completion_of(scheduler_root_state_mgr)
        )
        owner_completion = _completion_of(owner_slot_state_mgr)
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
                or _completion_of(owner_slot_state_mgr) is not shared_completion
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
        self._has_mount_advertisements = False
        self._owner_slot_state_mgr = owner_slot_state_mgr
        # Scheduler metadata belongs to this installed call. It survives a
        # failed attempt without retaining any other boundary or staged UI.
        self._rejected_placement_revision: int | None = None
        self._mounted_callback: Callable[[], None] | None = None
        # Set by unmount() on a root; cleared by the next mount().
        self._unmounted = False
        self._retiring_root = False
        self._flush_poster: Callable[[Callable[[], None]], None] | None = None
        self._flush_posted = False
        self._flush_running = False
        # Thread that mounts and flushes; meaningful on the scheduler root.
        self._render_thread_id: int | None = None
        if scheduler_root_state_mgr is None:
            self._scheduler_root_state_mgr = self
            self._pending_capacity: list[_PendingCapacityConflict] = []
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
        completion = _completion_of(self)
        owner_slot = self._owner_slot_state_mgr
        if (
            completion is not None
            and owner_slot is not None
            and owner_slot._child_context_state_mgr is not self
        ):
            completion.reject("owned render is not the component's installed child")

    def context_kind(self) -> Any:
        return self._context_kind

    def register_slot_state_mgr(self, slot_state_mgr: Any) -> None:
        completion = _require_completion(self)
        owner = completion.active
        assert owner is not None
        next_slots = dict(self._slots_by_id)
        next_slots[slot_state_mgr.current_slot_id()] = slot_state_mgr
        owner._require_open()
        owner._require_identity()
        completion.note_render_root(self)
        self._slots_by_id = next_slots
        completion.note_new_state(slot_state_mgr)

    def unregister_slot(self, slot_id: Any) -> None:
        _require_completion(self).note_render_root(self)
        self._slots_by_id.pop(slot_id, None)

    def get_registered_slot(self, slot_id: Any) -> Any | None:
        slot_state_mgr = self._slots_by_id.get(slot_id)
        if slot_state_mgr is None:
            return None
        return slot_state_mgr.owner

    def mount(self, callback: Callable[[], None]) -> None:
        self._require_owned_render()
        self._mounted_callback = callback
        self._unmounted = False
        scheduler_root = self._scheduler_root_state_mgr
        scheduler_root._render_thread_id = get_ident()
        if self is scheduler_root and self.has_app_context(AUTHORED_MOUNT_ENGINE):
            # A covered subscriber can share an attachment with the first
            # authored invocation, so keep its queue membership from startup.
            scheduler_root._scheduler.remember_covered = True
        # A mount is a render in progress: a flush pumped from inside it (a
        # mount-time effect that runs the host event loop) must wait for it.
        was_running = scheduler_root._flush_running
        scheduler_root._flush_running = True
        try:
            self._run_boundary()
        finally:
            scheduler_root._flush_running = was_running
            if not was_running:
                scheduler_root._post_flush_if_needed(was_pending=False)

    def unmount(self) -> None:
        """Retire the whole mounted tree now, without waiting for garbage collection.

        Runs one empty render pass through the normal completion path, so every
        component, effect cleanup, ``use_unmount`` callback and subscription is
        retired exactly as conditional removal would retire it. Pending flush
        work is discarded and later invalidations are dropped. Calling it again,
        or on a root that was never mounted, does nothing.

        If an action after publication raises (an effect cleanup or
        ``use_unmount`` callback, for example), the tree is already retired: the
        root is still marked unmounted and the error propagates once. Only when
        the empty pass itself is not published does the tree stay mounted.
        """
        if self._owner_slot_state_mgr is not None:
            raise RuntimeError("only a root render context can be unmounted")
        callback = self._mounted_callback
        if callback is None:
            return
        if self._flush_running:
            raise RuntimeError("cannot unmount a render context while it is rendering")

        def retire_all() -> None:
            with self.pass_scope():
                pass

        completion = self._field_only_completion
        previous_attempt = None if completion is None else completion.last
        self._mounted_callback = retire_all
        self._retiring_root = True
        self._flush_running = True
        try:
            self._run_boundary()
        except BaseException:
            last = None if completion is None else completion.last
            if last is not None and last is not previous_attempt and last.published is True:
                # Retirement published; only an after-publication action failed.
                self._retire_unmounted()
            else:
                self._mounted_callback = callback
            raise
        finally:
            self._flush_running = False
            self._retiring_root = False
        self._retire_unmounted()

    def _retire_unmounted(self) -> None:
        self._mounted_callback = None
        self._unmounted = True
        self._pending_capacity.clear()
        scheduler = self._scheduler
        for boundary in (*scheduler.queue, *scheduler.deferred):
            scheduler.remove(boundary)

    def _run_boundary(self) -> None:
        with _require_completion(self).attempt_scope():
            self._run_field_only_boundary()

    def _run_field_only_boundary(self) -> None:
        self._require_owned_render()
        callback = self._mounted_callback
        if callback is None:
            raise RuntimeError("render context is not mounted")
        owner_slot = self._owner_slot_state_mgr
        self._capture_pass_revision()
        if owner_slot is not None:
            owner_slot._capture_pass_revision()
        self._scheduler.enter_active(self)
        if trace_enabled(TraceChannel.BOUNDARY):
            emit_trace(
                TraceChannel.BOUNDARY,
                "start",
                boundary=self._debug_boundary_id(),
                queued=tuple(boundary._debug_boundary_id() for boundary in self._scheduler.queue),
            )
        try:
            callback()
            self._invoke_dirty = False
            if owner_slot is not None:
                # A scheduled child rerender need not revisit its parent.
                owner_slot._invoke_dirty = False
        except BaseException:
            if trace_enabled(TraceChannel.BOUNDARY):
                emit_trace(TraceChannel.BOUNDARY, "error", boundary=self._debug_boundary_id())
            raise
        finally:
            self._scheduler.exit_active(self)
            if trace_enabled(TraceChannel.BOUNDARY):
                emit_trace(TraceChannel.BOUNDARY, "end", boundary=self._debug_boundary_id())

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

    def _authored_mount_scopes(self) -> tuple[set[int], ContainerSlotContextStateMgr | None]:
        scopes = set()
        host = None
        state = self._owner_slot_state_mgr
        while state is not None:
            if isinstance(state, ContainerSlotContextStateMgr):
                if state.current._authored_invocation:
                    scopes.add(id(state))
                elif state.current._committed_native_root:
                    if host is None:
                        host = state
                    if scopes:
                        scopes.add(id(state))
                        break
            parent = getattr(state, "_parent_state_mgr", None)
            if parent is None:
                parent = getattr(state, "_owner_slot_state_mgr", None)
            state = parent
        return scopes, host

    @staticmethod
    def _host_has_authored_roots(host: ContainerSlotContextStateMgr) -> bool:
        def authored(state: ContextBaseStateMgr | SlotContextStateMgr) -> bool:
            # Event bindings share the host's slot table but own no UI children.
            if not isinstance(state, ContextBaseStateMgr):
                return False
            if isinstance(state, ContainerSlotContextStateMgr) and state.current._committed_native_root:
                return state.current._authored_invocation
            if isinstance(state, ComponentCallSlotContextStateMgr):
                render = state.current._child_context_state_mgr
                return render is not None and authored(render)
            return any(authored(child) for child in state.current.children_state.values())

        return any(authored(child) for child in host.current.children_state.values())

    def run_pending_invalidations(self) -> None:
        self._drain_pending_invalidations(posted=False)

    def _drain_pending_invalidations(self, *, posted: bool) -> None:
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
        completion = _require_completion(scheduler_root)
        scheduler_root._render_thread_id = get_ident()
        scheduler_root._flush_posted = False
        scheduler_root._flush_running = True
        failures: list[Exception] = []
        failed_revisions: dict[int, tuple[Any, int]] = {}
        rejected_calls: set[int] = set()
        retries: dict[int, Any] = {}
        rejected_groups: list[list[tuple[RenderContextStateMgr, int]]] = []
        provisional: list[tuple[set[RenderContextStateMgr], AuthoredMountError]] = []
        reusable = True
        published = False

        def covers_successor(ancestor: RenderContextStateMgr) -> bool:
            return any(
                member._requested_revision > attempted
                and member.current._handled_revision < attempted
                and member._is_installed_boundary()
                and ancestor._is_ancestor_boundary_of(member)
                for rejected in rejected_groups for member, attempted in rejected
            )

        try:
            while True:
                boundary = scheduler.pop_next()
                if boundary is None:
                    break
                covered = list(scheduler.take_covered(boundary))
                revision = boundary._requested_revision
                identity = id(boundary)
                failed = failed_revisions.get(identity)
                if rejected_groups and covers_successor(boundary):
                    # The ancestor and all its covered requests belong in
                    # the next flush, after the failed moves are linked.
                    retries[identity] = boundary
                    retries.update((id(child), child) for child in covered)
                    continue
                if failed is not None or not boundary._is_installed_boundary():
                    if failed is not None and revision != failed[1]:
                        retries[identity] = boundary
                    for child in covered:
                        if child._is_installed_boundary() and child._invoke_dirty:
                            scheduler.request(child)
                    continue
                group = [(boundary, revision)]
                shared_host = False
                engine = (
                    self.get_app_context(AUTHORED_MOUNT_ENGINE)
                    if self.has_app_context(AUTHORED_MOUNT_ENGINE)
                    else None
                )
                if engine is not None:
                    scopes, host = boundary._authored_mount_scopes()
                    shared_host = (
                        completion.authored_invocations_seen
                        and host is not None
                        and self._host_has_authored_roots(host)
                    )
                    can_share_host = shared_host or (
                        host is not None and any(
                            isinstance(element, UIElement)
                            and engine._has_shared_attachment_constraints(element.kind)
                            for element in host.current.ui_state
                        )
                    ) or (
                        host is None and boundary is not scheduler_root
                    )
                    if scopes or can_share_host:
                        for pending in scheduler.queue:
                            if id(pending) in failed_revisions or not pending._is_installed_boundary():
                                continue
                            if rejected_groups and covers_successor(pending):
                                continue
                            pending_scopes, pending_host = pending._authored_mount_scopes()
                            shares_host = can_share_host and host is pending_host
                            if scopes & pending_scopes or shares_host:
                                group.append((pending, pending._requested_revision))
                                covered.extend(scheduler.take_covered(pending))
                                scheduler.remove(pending)
                                shared_host = shared_host or shares_host
                admitted_children = [(child, child._requested_revision) for child in covered] if covered else ()
                failure_start = len(failures)
                previous = completion.last
                body_failure = None
                recovered: set[RenderContextStateMgr] = set()
                reconsidered: dict[RenderContextStateMgr, int] = {}
                claims = None
                separate_hosts: tuple[RenderContextStateMgr, ...] | None = None
                try:
                    # A boundary that raises is not re-queued at the same
                    # revision: it keeps its dirty marks and reruns on its next
                    # invalidation, so a component that keeps failing cannot
                    # turn the flush into a busy loop.
                    if (
                        len(group) == 1 and not shared_host and not rejected_calls
                        and not (covered and engine is not None)
                    ):
                        boundary._run_boundary()
                    else:
                        inputs = completion.existing_render_inputs(participant for participant, _ in group)
                        with hold_render_state(scheduler_root, inputs):
                            try:
                                with completion.attempt_scope():
                                    if rejected_calls:
                                        # A newer parent input cannot consume an
                                        # unrelated rejected child during this drain.
                                        assert completion.active is not None
                                        completion.active.retain_call = rejected_calls.__contains__
                                    if shared_host:
                                        completion.note_authored_mount_plan("shared native host", (), host)
                                    for participant, _ in group:
                                        if participant._is_installed_boundary():
                                            try:
                                                participant._run_boundary()
                                            except Exception:
                                                body_failure = participant
                                                raise
                                    # An ancestor can return to its accepted output and
                                    # skip a child that changed independently. Include
                                    # that child's placement before validating the host.
                                    for child, admitted in admitted_children:
                                        if (
                                            child._handled_revision < admitted
                                            and child._is_installed_boundary()
                                            and completion._reachable(child, current=False)
                                        ):
                                            try:
                                                child._run_boundary()
                                            except Exception:
                                                body_failure = child
                                                raise
                            except AuthoredMountError as rejection:
                                rejected = completion.last
                                if (
                                    rejected is not None and rejected is not previous
                                    and rejected.reuse_ready and rejected.published is False
                                    and completion._quarantine_cause is None
                                ):
                                    # Covered entries were dequeued with the ancestor.
                                    # Try them against accepted output while their
                                    # original inputs are still held.
                                    separate_hosts = self._independent_hosts(covered, completion.authored_hosts)
                                    separate = set(separate_hosts)
                                    candidates = [
                                        participant for participant, _ in group if participant is not body_failure
                                    ]
                                    candidates.extend(
                                        child for child in covered if child not in separate and child is not body_failure
                                    )
                                    recovered, claims = self._recover_independent_placements(
                                        candidates,
                                        rejection,
                                        failures,
                                        rejected_calls,
                                        reconsidered,
                                        provisional,
                                    )
                                    if body_failure is not None and rejection.native_roles is not None:
                                        claims[body_failure] = rejection.native_roles.roles
                                    published |= bool(recovered)
                                raise
                except Exception as error:
                    finished = completion.last
                    if (
                        finished is previous
                        or finished is None
                        or not finished.reuse_ready
                        or finished.published is None
                        or completion._quarantine_cause is not None
                    ):
                        reusable = False
                        if failures:
                            raise ExceptionGroup("render failures", [*failures, error]) from None
                        raise
                    if isinstance(error, _ProjectionFailures):
                        failures.extend(problem for _, problem in error.problems)
                    else:
                        failures.append(error)
                    if isinstance(error, AuthoredMountError) and separate_hosts is None and finished.published is False:
                        separate_hosts = self._independent_hosts(covered, completion.authored_hosts)
                    unresolved = []
                    independent = set(separate_hosts or ())
                    admitted = (*group, *admitted_children, *reconsidered.items())
                    if scheduler_root._pending_capacity:
                        # Only this joint retry can discharge its outstanding errors.
                        revisions = dict(admitted)
                        reports = failures[failure_start:]
                        scheduler_root._pending_capacity[:] = [
                            issue for issue in scheduler_root._pending_capacity
                            if not issue.reported_in(revisions, reports)
                        ]
                    for participant, attempted_revision in admitted:
                        if (
                            participant in recovered
                            or not participant._is_installed_boundary()
                            or participant.current._handled_revision >= attempted_revision
                        ):
                            continue
                        if participant in independent or (separate_hosts is None and finished.published):
                            # Unconsumed children are accounted for below.
                            continue
                        if (
                            body_failure is not None and not isinstance(error, AuthoredMountError)
                            and not body_failure._is_ancestor_boundary_of(participant)
                            and not participant._is_ancestor_boundary_of(body_failure)
                        ):
                            # The other boundaries can prepare against the failed
                            # participant's accepted output.
                            scheduler.request(participant)
                            continue
                        failed_revisions[id(participant)] = (participant, attempted_revision)
                        if separate_hosts is not None:
                            unresolved.append((participant, attempted_revision))
                            if participant._owner_slot_state_mgr is not None:
                                rejected_calls.add(id(participant._owner_slot_state_mgr))
                                participant._rejected_placement_revision = attempted_revision
                                # A reconsidered child already owns a capacity
                                # rejection. The unrelated route error that
                                # initiated recovery must not replace it.
                                if participant not in reconsidered:
                                    completion.record_capacity_rejection(
                                        participant, error, claims.get(participant) if claims else None,
                                    )
                    if unresolved:
                        # A shared host admitted these proposals, but a newer
                        # input should revive only its placement dependencies.
                        if claims and all(claims.get(member) for member, _ in unresolved):
                            revisions = dict(unresolved)
                            for linked in recovery_role_groups({member: claims[member] for member in revisions}):
                                rejected_groups.append([(member, revisions[member]) for member in linked])
                        else:
                            # Unknown constraints keep the affected batch together.
                            rejected_groups.append(unresolved)
                    published |= finished.published
                else:
                    finished = completion.last
                    if finished is not previous and finished is not None and finished.published is True:
                        published = True
                # A successful parent visit alone does not discharge a
                # covered request. Preserve later work even after post-commit
                # exceptions, without creating a new revision.
                for child, _ in admitted_children:
                    if (
                        child._is_installed_boundary() and child._invoke_dirty
                        and id(child) not in failed_revisions
                    ):
                        scheduler.request(child)
            # Hold failed links until deferred changes and cleanup have
            # run. A newer revision can repair an exchange only if the
            # remaining participants are reconsidered alongside it.
            for rejected_group in rejected_groups:
                outstanding = [
                    (member, attempted) for member, attempted in rejected_group
                    if member._is_installed_boundary() and member._invoke_dirty
                    and member.current._handled_revision < attempted
                ]
                if any(member._requested_revision > attempted for member, attempted in outstanding):
                    retries.update((id(member), member) for member, _ in outstanding)
            if provisional or scheduler_root._pending_capacity:
                scheduler_root._pending_capacity = _settle_capacity(
                    scheduler_root._pending_capacity, provisional, failed_revisions, retries, failures,
                )
            if failures:
                def report_failures() -> None:
                    if len(failures) == 1:
                        raise failures[0]
                    raise ExceptionGroup("render failures", failures)

                if posted and published and scheduler_root._flush_poster is not None:
                    # Let the host reconcile this commit, then report before a retry runs.
                    scheduler_root._flush_poster(report_failures)
                else:
                    report_failures()
        finally:
            for boundary in retries.values():
                if boundary._is_installed_boundary() and boundary._invoke_dirty:
                    # All participants in a jointly retried exchange must
                    # rerun, even those whose own revision did not change.
                    boundary._rejected_placement_revision = None
                    completion.release_capacity_waiter(boundary)
                    scheduler.request(boundary)
            scheduler_root._flush_running = False
            if reusable and completion._quarantine_cause is None:
                scheduler_root._post_flush_if_needed(was_pending=False)
        if trace_enabled(TraceChannel.FLUSH):
            emit_trace(
                TraceChannel.FLUSH,
                "end",
                queued=tuple(boundary._debug_boundary_id() for boundary in scheduler_root._scheduler.queue),
            )
        return None

    def _recover_independent_placements(
        self,
        boundaries: list[RenderContextStateMgr],
        rejection: AuthoredMountError,
        failures: list[Exception],
        rejected_calls: set[int],
        reconsidered: dict[RenderContextStateMgr, int],
        provisional: list[tuple[set[RenderContextStateMgr], AuthoredMountError]],
    ) -> tuple[set[RenderContextStateMgr], dict[RenderContextStateMgr, frozenset[AttachmentKey]]]:
        """Recover independent work and retain placement claims for successor scheduling."""
        completion = _require_completion(self._scheduler_root_state_mgr)
        published = set()
        changes = {}
        claims = {}
        blocked: set[AttachmentKey] = set()
        reported = set()
        unknown_claim = False
        # Each recovery probe needs just its own writers. Leave independently
        # queued calls on their accepted output unless the parent changes
        # their inputs. A group replays its own dirty children normally.
        owners = set(boundaries)
        queued_slots = rejected_calls | {
            id(boundary._owner_slot_state_mgr) for boundary in boundaries
            if boundary._owner_slot_state_mgr is not None
        }

        def record(
            error: AuthoredMountError, discovery_owner: RenderContextStateMgr | None = None,
        ) -> None:
            nonlocal unknown_claim
            problems = error.problems if isinstance(error, _ProjectionFailures) else [(discovery_owner, error)]
            for writer, problem in problems:
                if problem.invocation not in reported and error is not rejection:
                    failures.append(problem)
                reported.add(problem.invocation)
                if problem.native_roles is None:
                    unknown_claim = True
                    continue
                roles = problem.native_roles.roles
                blocked.update(roles)
                # A helper can have its own render without its own request.
                # Charge its claim to the nearest admitted owner.
                while writer is not None and writer not in owners:
                    slot = writer._owner_slot_state_mgr
                    writer = slot._render_context_state_mgr if slot is not None else None
                if writer is not None:
                    claims[writer] = claims.get(writer, frozenset()) | roles
                # An independently queued ancestor can own the projection,
                # while the boundary that freed capacity owns the retry.
                if discovery_owner is not None and discovery_owner is not writer:
                    claims[discovery_owner] = claims.get(discovery_owner, frozenset()) | roles

        retained: list[tuple[AttachmentKey, RenderContextStateMgr, list[RenderContextStateMgr]]] = []

        def retain_occupants(
            discovery_owner: RenderContextStateMgr, recovery: _PlacementRecovery,
        ) -> None:
            nonlocal unknown_claim
            # Failed projection can precede the host diff. Include the full
            # destinations restored by rolling back the owner and its waiters.
            if not recovery.waiters or recovery.rejection is None:
                return
            # A parent's committed output includes its descendants' roots.
            # Keep the rollback owner and the other candidates separately
            # until every probe has identified its actual placement changes.
            occupants: dict[int, RenderContextStateMgr] = {}
            candidates: dict[int, list[RenderContextStateMgr]] = {}
            failed = {discovery_owner, *recovery.waiters}
            for participant in owners | failed:
                pending = list(participant.committed_ui())
                while pending:
                    node = pending.pop()
                    if isinstance(node, MountDirective):
                        pending.extend(node.children)
                    elif isinstance(node, UIElement):
                        if participant not in failed:
                            candidates.setdefault(id(node), []).append(participant)
                            continue
                        previous = occupants.get(id(node))
                        if previous is None or previous._is_ancestor_boundary_of(participant):
                            occupants[id(node)] = participant
            if not occupants:
                return
            engine = self.get_app_context(AUTHORED_MOUNT_ENGINE)
            try:
                accepted = _attachments_by_role(engine, recovery.rejection.host)
            except (TypeError, ValueError, RuntimeError):
                unknown_claim = True
                return
            for key, attachments in accepted.items():
                capacity = attachments[0].mount_point.max_children
                if capacity is None or len(attachments) < capacity:
                    continue
                for attachment in attachments:
                    occupant = occupants.get(id(attachment.element))
                    if occupant is not None:
                        retained.append((key, occupant, candidates.get(id(attachment.element), [])))

        record(rejection)
        shared_slots: dict[AttachmentKey, set[RenderContextStateMgr]] = {}

        def attempt(
            group: tuple[RenderContextStateMgr, ...], recovery: _PlacementRecovery,
        ) -> frozenset[AttachmentKey]:
            attempted = [
                boundary for boundary in group
                if boundary._is_installed_boundary() and boundary._invoke_dirty
            ]
            if not attempted:
                return frozenset()
            previous = completion.last
            try:
                with completion.attempt_scope(recovery=recovery):
                    assert completion.active is not None
                    admitted = {id(boundary._owner_slot_state_mgr) for boundary in attempted}
                    completion.active.retain_call = lambda key: key in queued_slots and key not in admitted
                    for boundary in attempted:
                        if boundary._is_installed_boundary() and boundary._invoke_dirty:
                            boundary._run_boundary()
            except Exception as error:
                finished = completion.last
                if (
                    finished is None or finished is previous or not finished.reuse_ready
                    or finished.published is None or completion._quarantine_cause is not None
                ):
                    raise ExceptionGroup("placement and recovery failed", [rejection, error]) from None
                if finished.published:
                    published.update(attempted)
                else:
                    # Discovery can admit a waiter absent from the queue.
                    # Keep its original revision and the group's roles through
                    # rollback, until the input hold has released successors.
                    roles = recovery.allowed_roles
                    if isinstance(error, _DependentPlacement):
                        roles = error.roles
                    elif not roles and isinstance(error, AuthoredMountError) and error.native_roles:
                        # Discovery can fail inside the waiter before the
                        # host diff yields a group. Keep the known route.
                        roles = error.native_roles.roles
                    for child, revision in recovery.waiters.items():
                        if child not in owners:
                            reconsidered.setdefault(child, revision)
                            claims[child] = claims.get(child, frozenset()) | roles
                if isinstance(error, _DependentPlacement):
                    return error.roles
                if isinstance(error, AuthoredMountError):
                    if recovery.allowed_roles:
                        cause = error.__cause__
                        if (
                            isinstance(cause, NativeCapacityError)
                            and recovery.rejection is not None
                            and cause.host.slot_id == recovery.rejection.host.slot_id
                            and cause.roles and cause.roles.issubset(shared_slots)
                        ):
                            # The child changed the slot, but only its parent
                            # can withdraw it. Restore that link for a joint retry.
                            for key in cause.roles:
                                for parent in shared_slots[key]:
                                    claims[parent] = claims.get(parent, frozenset()) | {key}
                            writers = recovery.writers if recovery.waiters else set(
                                cause.reported_writers(attempted, changes)
                            )
                            provisional.append((writers, error))
                        else:
                            failures.append(error)
                    else:
                        record(error, attempted[0])
                        retain_occupants(attempted[0], recovery)
                else:
                    failures.append(error)
            else:
                published.update(attempted)
            return frozenset()

        for boundary in boundaries:
            roles = attempt((boundary,), _PlacementRecovery(rejection.native_roles))
            if roles:
                changes[boundary] = roles
                claims[boundary] = claims.get(boundary, frozenset()) | roles
        if unknown_claim:
            return published, {}
        for key, occupant, candidates in retained:
            # An effect or a move in another slot leaves this slot under
            # the failed parent's control.
            if any(
                key in changes.get(child, ()) and occupant._is_ancestor_boundary_of(child)
                for child in candidates
            ):
                shared_slots.setdefault(key, set()).add(occupant)
                continue
            blocked.add(key)
            claims[occupant] = claims.get(occupant, frozenset()) | {key}
        # Retry links include inherited claims. Only actual placement
        # changes compete with blocked slots in the current attempt.
        for group in recovery_role_groups(changes, frozenset(blocked)):
            roles = frozenset(role for boundary in group for role in changes[boundary])
            attempt(group, _PlacementRecovery(rejection.native_roles, roles, group))
        return published, claims

    @staticmethod
    def _independent_hosts(
        covered: list[RenderContextStateMgr],
        affected: dict[int, ContextBaseStateMgr | None],
    ) -> tuple[RenderContextStateMgr, ...]:
        if not affected or id(None) in affected:
            return ()

        def containing_hosts(host: ContextBaseStateMgr | None) -> Iterator[int]:
            while host is not None:
                yield id(host)
                host = enclosing_native_host(host)

        enclosing_affected = {identity for host in affected.values() for identity in containing_hosts(host)}
        independent = []
        for boundary in covered:
            if not boundary._is_installed_boundary() or not boundary._invoke_dirty:
                continue
            host = enclosing_native_host(boundary)
            if host is not None and id(host) not in enclosing_affected and all(
                identity not in affected for identity in containing_hosts(host)
            ):
                independent.append(boundary)
        return tuple(independent)

    def debug_children_of(self, slot_id: Any = None) -> tuple[Any, ...]:
        if slot_id is None:
            children = self.current.children_state
        else:
            slot = self._published_slot(slot_id)
            if slot is None:
                return ()
            children = slot.children_by_slot_id()
        return tuple(children.keys())

    def debug_is_active(self, slot_id: Any) -> bool:
        return self._published_slot(slot_id) is not None

    def _published_slot(self, slot_id: Any) -> Any | None:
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
        return _require_completion(self).committed_mount_advertisements(self)

    def debug_ui(self, slot_id: Any = None) -> tuple[Any, ...]:
        if slot_id is None:
            return self.committed_ui()
        else:
            slot = self._published_slot(slot_id)
            if slot is None:
                return ()
            return slot.committed_ui()

    def refresh_committed_ui_from_children(self) -> None:
        self._require_owned_render()
        self.ui_state = self.build_committed_ui()
        owner_slot_state_mgr = self._owner_slot_state_mgr
        if owner_slot_state_mgr is None:
            return
        owner_slot_state_mgr.ui_state = self.component_exported_ui()
        owner_slot_state_mgr._parent_state_mgr.refresh_committed_ui_from_children()

    def component_exported_ui(self) -> tuple[Any, ...]:
        if self.has_app_context(AUTHORED_MOUNT_ENGINE):
            return seal_exposed_mounts(self.ui_state)
        return self.ui_state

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

    def _remove_from_scheduler(self) -> None:
        self._scheduler.remove(self)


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
        self._drain_pending_invalidations(posted=True)


    def _has_unresolved_placement(self) -> bool:
        rejected = self._rejected_placement_revision
        return (
            rejected is not None and rejected == self._requested_revision
            and self.current._handled_revision < rejected
        )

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
        scheduler_root = boundary_state_mgr._scheduler_root_state_mgr
        was_pending = scheduler_root._scheduler.has_pending_work()
        if include_source:
            slot_state_mgr._invoke_dirty = True

        current = slot_state_mgr._parent_state_mgr
        dirty_contexts = 0
        while current is not None:
            dirty_contexts += 1
            current._invoke_dirty = True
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

        boundary_state_mgr._scheduler.request(boundary_state_mgr)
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
        _require_completion(self).enqueue_post_commit(self, callback)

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

        self._has_mount_advertisements = True
        return PyrolyzeMountAdvertisement(
            key=request.key,
            selectors=request.selectors,
            default=request.default,
            source_slot_id=slot_state_mgr.current_slot_id(),
            surface_owner_id=mount_owner_id,
            mount_owner_id=mount_owner_id,
            expose=request.expose,
        )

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
        seen_keys: list[tuple[bool, object]] = []
        defaults: set[bool] = set()
        for advertisement in surface_entries:
            if any((advertisement.expose, advertisement.key) == prior for prior in seen_keys):
                raise DuplicateMountAdvertisementError(
                    f"duplicate mount advertisement key {advertisement.key!r}"
                )
            seen_keys.append((advertisement.expose, advertisement.key))
            if advertisement.default:
                if advertisement.expose in defaults:
                    raise DuplicateMountAdvertisementError(
                        "duplicate default mount advertisement"
                    )
                defaults.add(advertisement.expose)
