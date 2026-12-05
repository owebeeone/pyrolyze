# Event Management And Scheduler

## Purpose

Explain how events, invalidations, reruns, and post-flush work in the current
runtime.

## Current implementation

The event and rerun path is runtime-driven.

Key pieces:

- `EventHandlerSlotContext`
  - stages callbacks
  - commits them after a successful pass
  - exposes a stable dispatch function
- `_InvalidationScheduler`
  - tracks queued, deferred, and active boundaries
- `RenderContext.run_pending_invalidations()`
  - drains queued invalidations
- `RenderContext.set_flush_poster(post)`
  - the host supplies `post(callback)`, which schedules `callback` on the
    render thread (for example Tk `root.after(0, ...)` or a Qt queued call).
    An invalidation posts one flush; the host runs it and then reconciles the
    committed UI into its widgets.
- post-commit callbacks
  - used by effect bindings after committed passes

Backend engines wire event props to the authored callbacks. A callback that
sets state queues an invalidation, and the flush poster runs the rerender.

### Failures and threading

- A flush that raises keeps the scheduler working: later invalidations still
  post flushes.
- An exception from an effect setup or cleanup, a store subscribe/unsubscribe,
  or a post-commit callback is raised once from the flush that ran it; the
  root stays usable. Only an internal failure that leaves the render outcome
  unknown disables the root ("render completion is not ready for reuse",
  chaining the original error).
- The thread that calls `mount()` and runs flushes is the render thread. A
  store notification from another thread is posted through the flush poster
  and applied on the render thread.
- Invalidations for boundaries that are no longer installed are dropped.
- `RenderContext.unmount()` retires the whole tree, discards pending flush
  work and drops later invalidations.

The author-facing statement of these rules is in
[../user/Hooks_And_State.md](../user/Hooks_And_State.md).

## Code map

- scheduler and render root
  - `src/pyrolyze/runtime/context_state_lcm/render_context.py`
  - `src/pyrolyze/runtime/context_state_lcm/_support.py`
- event handler contexts
  - `src/pyrolyze/runtime/context_state_lcm/event_handler_slot_context.py`
- trace support for invalidation, boundary, flush, and reconcile
  - `src/pyrolyze/runtime/trace.py`
- example host wiring
  - `examples/run_grid_app_tkinter.py`

## Primary tests

- `tests/test_context_graph_phase5a_invalidation_kernel.py`
- `tests/test_context_graph_phase8_scheduler.py`
- `tests/test_rr_l01_scheduler.py`
- `tests/test_rr_l02_completion_failure.py`
- `tests/test_rr_l03_state_during_pass.py`

## Known limitations

- source-level event boundary lowering is narrower than the runtime event model
- most user-facing event flows currently appear through backend event props

## Future proposals

- broader compiler support for explicit event-boundary lowering
- richer trace and lifecycle inspection for event commits and deactivations
