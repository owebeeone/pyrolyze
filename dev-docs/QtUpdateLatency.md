# Qt update latency

A small change in a window of a few hundred widgets reached the screen in
about **17 ms**, and stayed under 100 ms up to roughly 4,000 widgets. A change
to every component in the window crossed 100 ms at roughly 70 components:
a 100-cell grid took 133 ms to update every value and about 195 ms to replace
every widget.

The measurements come from `scripts/profile_qt_updates.py` on macOS 26.6.2
(Apple M3 Pro) using Cocoa, CPython 3.12.12 and PySide6 6.12.1. They were taken at
PyRolyze `a11210f`, pyrolyze-qt6 `76b33ca`, grip-core-py `db739e5` and
grip-pyrolyze `d4bd983`.

## What was measured

The workload is a square grid of cells in a scroll area. Each cell is a frame
holding a label and a button, three widgets in all. Three cases were timed from
the state change to the end of the Qt event pass that repainted the window:

- **Small:** one cell's value changes.
- **Values:** every cell's value changes.
- **Swap:** every cell is replaced, alternating between the label-and-button
  cell and a checkbox-and-line-edit cell.

Each case ran in three variants that build the same widget tree:

- **state:** PyRolyze components holding values with `use_state`.
- **grip:** PyRolyze components reading one grip per cell with `use_grip`, all
  provided by one multi-atom tap.
- **raw:** hand-written PySide6 that mutates the widgets directly. It shows
  where the Qt floor is and is not a target.

## Results against a 100 ms threshold

Totals are medians. The small case has 17 samples per row and the others
have 5.

| Case | 10x10 (309 widgets) | 20x20 (1,209 widgets) | 40x40 (4,809 widgets) |
| --- | ---: | ---: | ---: |
| Small, state | 17 ms | 37 ms | 115 ms |
| Small, grip | 17 ms | 36 ms | 111 ms |
| Values, state | 133 ms | 545 ms | 2,725 ms |
| Values, grip | 131 ms | 506 ms | 2,414 ms |
| Swap to form cells, state | 194 ms | 842 ms | 5,129 ms |
| Swap to form cells, grip | 198 ms | 823 ms | 5,177 ms |
| Swap to grid cells, state | 197 ms | 899 ms | 5,782 ms |
| Swap to grid cells, grip | 201 ms | 1,077 ms | 14,851 ms |

Raw PySide6 took 8 to 11 ms for a small change at every size, 11 to 34 ms for
a value change, and 16 to 156 ms for a swap.

## Where the time goes

| Stage | Small | Values | Swap |
| --- | --- | --- | --- |
| Component rerun | About 1.4 ms, at every size | 1.1 to 1.6 ms per cell | 1.3 to 2.4 ms per cell |
| Native reconcile | About 21 µs per widget in the window | Same as small | 0.07 to 0.25 ms per replaced widget |
| Qt layout and paint | 9 to 12 ms | 11 to 36 ms (state) | 25 to 450 ms |

- **Small changes rerun one component.** The component counter recorded one
  run per small change at every size. The cost that grows with the window is
  the native reconcile: 6.5 ms, 26 ms and 104 ms at the three sizes. A profile
  of a one-cell change at 20x20 showed 1,604 `_update_node` calls, so the
  reconcile visits every mounted node.
- **Large changes are dominated by component reruns.** At 20x20 the value
  change spent 499 ms of 545 ms rerunning 401 components. A profile of that
  case had `eval` in `slot_call_core._resolve_annotation` as its top entry by
  internal time, at about 92 calls per cell, with `inspect` signature
  construction also near the top.
- **The Qt share of a small change is about one display frame.** The raw
  variant's small change ranged from 0.04 ms to 13 ms with a median near 9 ms,
  and the PyRolyze variants show the same 9 to 12 ms. The spread suggests frame
  pacing in the Cocoa backing store, which was not confirmed.
- **Swaps paint twice.** A paint-event trace of the PyRolyze swap at 10x10
  showed 566 paint events against 305 for the raw swap, in two rounds
  separated by a layout request.

## Findings outside this measurement

These are observations from the runs. None was investigated further and none
is fixed here.

| Finding | Evidence | Impact | Status |
| --- | --- | --- | --- |
| Native reconcile visits the whole tree on every flush | 21 µs per widget at all three sizes; 1,604 `_update_node` calls for a one-cell change | Sets the floor for a small change: about 100 ms at 4,800 widgets | Confirmed cost; whether a dirty-subtree reconcile is practical is not assessed |
| Annotation and signature resolution repeats on every component call | `eval` is the top profile entry in the value-change case | A share of the 1.1 to 1.6 ms per component rerun; the profile ran under cProfile, so the share is not quantified | Optimization opportunity |
| Subscribing many grips is superlinear | The grip swap back to grid cells cost 4 ms, 178 ms and 9.1 s more than the state swap at 100, 400 and 1,600 subscriptions; mounting the 40x40 grip grid took 15.3 s against 6.0 s | Only affects views that subscribe hundreds of grips at once; value updates through existing subscriptions matched `use_state` | Confirmed for one multi-atom tap providing every grip in one context; other shapes not measured |
| Occasional doubled reconcile time | Small-change maximum of 265 ms against a 115 ms median at 40x40 | Rare long frames in large windows | Hypothesis: garbage collection; not checked |

## Limits

- One machine, one synthetic layout, three sizes. The per-widget and
  per-component rates are fitted from those three points.
- The end point is the end of the Qt event pass that handled the repaint.
  Compositor presentation is outside the interval.
- The first sample of each case is discarded as warm-up. Mount time is recorded
  in the JSON output and is not analysed here.

## Reproduce

From the PyRolyze root, use an environment with `pyrolyze`, `pyrolyze-qt6` and
`grip-pyrolyze` installed and an available desktop session.

```sh
python scripts/profile_qt_updates.py --all --reps 6
python scripts/profile_qt_updates.py --variant state --size 20 --reps 6
```

`--all` runs every variant at 10, 20 and 40 cells per side in fresh processes.
It prints one JSON line with every measurement, then a Markdown table. Leave
the window visible and unobscured while it runs. The full set takes several
minutes.
