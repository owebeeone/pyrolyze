# Authored mount recovery implementation verification

The operator asked for implementation of the [approved recovery amendment](AuthoredContainerMountRecoveryDesign.md)
and independent review. The operator set the Direct investigation threshold
at more than 5% slower. The Transactional threshold remains 10% or more.
These observations support review of the local builds.

## Scope and revisions

| Component | Revision |
| --- | --- |
| Pyrolyze before the amendment | `27681d68b482717246de157cf329bd4ed6ff170f` |
| Pyrolyze implementation | `a2defca5b20413f41932846fc3e7009030e84cd0` |
| Qt 6 host | `ab1a870327d6d11b474c54d5529a31ac83210598` |
| Tk host | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` |
| Grip integration | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` |
| Grip Python | `f2687bd2b9a557e9b634029d5bb6190a189ffe1f` |
| Lifecycle | `e247dc9561c9480d6ef1d28079fd394f1659f515` |

Only Pyrolyze core, its tests and developer records changed. The hosts,
Grip, compiler and existing benchmark fixtures served as references.
The operator's deferral of round-five State P2-12 remains limited to
re-creation of an equivalent advertisement during property recovery.
Mid-render input may coalesce. The subsequent refresh still has to deliver
a valid final layout.

## Correctness evidence

The new placement matrix initially failed 36 of 80 variants. The separate
displaced-action case failed in both modes. The posted revision tests
reproduced lost child resets and failure to retry an exchange with the
corrected input. The following tests cover the original findings.

| Prior finding | Check |
| --- | --- |
| Code 7 P2-1 | [Covered child](../tests/test_authored_mount_revisions.py) resets a menu and a tooltip after independent recovery. Check effect history, retirement, newer input and ordinary failure. |
| Code 7 P2-2 and State 7 P2-16 | [Placement tests](../tests/test_authored_placement_plan.py) exercise empty sites and replacement of both ordinary and authored content, plus competing writers on a multi-valued action mount. |
| Code 7 P2-3 and State 7 P2-17 | The same matrix checks inner layout and scroll capacity errors, retained widgets, outer exclusions, independent menu and tooltip, reset and later success. |
| Design Safety P2-1 | Posted Qt tests force a new revision during a conflicting exchange. Check both setter orders and both modes, one error followed by a valid swap or two distinct errors, effects and extra drain. |

The multi-host test queues a state update during each of three moves
between a toolbar and a body. It checks the original setter and one
logical cleanup. The shared grouping test distinguishes keyed instances.

Full `python -B -m pytest -q -p no:cacheprovider` runs used offscreen Qt
and the source imports below. The core run emitted a Tix deprecation
warning while discovering Tk widgets.

| Suite | Passed | Skipped | Expected failures |
| --- | ---: | ---: | ---: |
| Core | 1,876 | 7 | 0 |
| Qt 6 | 481 | 0 | 0 |
| Tk | 79 | 1 | 1 |
| Grip integration | 41 | 0 | 0 |

Built four wheels and four source distributions from source snapshots.
All eight passed strict Twine checks. An isolated interpreter imported
all four installed wheels. The themed panel check passed on Qt and Tk in
both modes using those wheels.

## Performance method

Apple M3 Pro, arm64 macOS 26.6.2, CPython 3.12.12, PySide6 and Qt
6.12.0, qasync 0.28.0 and Edifice 5.0.1. GC was enabled and the
Python hash seed was zero. The pinned environment reports installed
Grip Pyrolyze metadata at 0.1.0. Module paths confirm the source
revision in the table was loaded.

Fresh serial processes alternate baseline then candidate, candidate
then baseline and so on, starting each series with the baseline. Each pair uses the same
fixture, interpreter and display settings. The prior core came from
a Git archive. The candidate came from the attached checkout. Both
imported `src/pyrolyze` from their own source tree and the same
`src/pyrolyze_qt6`, `src/grip_pyrolyze`, Grip and lifecycle sources from
the reference checkouts. Direct used `PYROLYZE_RUNTIME_MODE=direct`.
The standard worker used the default Transactional mode.
[Raw samples, counts and fixture hashes](AuthoredContainerMountRecoveryImplementation-Samples.json)
are grouped by process in run order. Each table compares pooled sample
medians in milliseconds. Positive changes mean slower. The final paired
column reports individual process medians.

- The 1,000-row real compiler matrix used offscreen Qt and Fusion.
  Widget identity, text, listener retention and teardown assertions
  stayed enabled. Edifice ran separately as a reference.
- The authored case used an offscreen main window with an authored
  label and action, a menu and an unrelated action. Change the unrelated
  tooltip, exchange label and menu for status and central, reverse,
  reject two status bars, then restore both inputs. Each measurement
  includes dispatch and three event drains. Check retained identities,
  central content, roles, diagnostics and closure. Discard three warmups
  and keep 22 repetitions per process.
- Untimed profiling of that case showed one run per participating body
  on a successful exchange and one host plan in both modes. Direct
  attachment validations fell from seven to five. Transactional stayed
  at seven. Rejection entered recovery once per mode. Direct reused the
  three staged bodies. Transactional ran each twice including probing.
- [Visible Qt](../scripts/profile_qt_updates.py) used Cocoa with a 10 by
  10 grid and six repetitions of the large cases. The script drops
  warmups and measures through the repaint event pass.
- The corrected exchange times include a forced error, successor and
  eight event drains. The prior build fails correctness here, so only
  the candidate is timed. Twelve samples follow three warmups per mode.

## Investigation and limits

The first implementation, `21afea8`, exceeded the Direct threshold on
the six-pair plain single-row and shared Grip updates. They rose from
0.057 to 0.066 ms and from 30.754 to 32.802 ms, respectively. A focused
test demonstrated that even an unchanged native leaf with no children
entered nested preparation. The follow-up skips that work for a matched
leaf with unchanged selectors, no provider update and no authored history.
Shared-host attempts retain their preparation. All Direct measurements
were repeated. The Transactional path did not change in that follow-up,
so its measurements and the Edifice reference carry forward.

The first six pairs after the leaf change gave conflicting signals on
shared Grip. Pooled samples favored the candidate but comparing typical
process medians showed a 7.70% slowdown. We ran six more pairs and kept
all twelve. Nine pairs had a slower candidate. The median of the twelve
process medians increased from 30.052 to 30.905 ms (2.84%). Pooling
every update gave 31.377 versus 31.035 ms (1.09% faster). Both measures
are now inside the threshold. The spread makes the direction of a small
change uncertain.

Only Direct rejection crossed the investigation threshold in the final
pooled comparisons. The initial three pairs showed an 8.3% increase.
Across all six it took 0.1802 ms versus 0.1687 ms, an increase of 6.8%
or 11.5 microseconds. All six pairs were slower, with one unusually slow
candidate run across the fixture. The failure path now groups competing
writers by native instance and retains attempted revisions until cleanup
releases any new input. The profile shows one recovery entry and no
additional body calls. The following successful reset cost 0.1361 ms,
down from 0.1377 ms. I consider the measured cost on a rejected proposal
small enough for review. It remains above 5%.

Visible Direct medians ranged from 1.56% faster to 2.86% slower across
the eight cases. The largest slowdown was the state grid value update
at 0.47 ms. No Transactional workload crossed its 10% threshold.
The visible measurements cover a 100-cell grid on one machine. They
cannot establish responsiveness for every window size or device.

### 1,000 rows

| Mode | Case | Pairs | Prior ms | Current ms | Δ ms | Change | Pair medians, prior → current (ms) | Edifice ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| Direct | plain mount | 12 | 47.9605 | 48.1490 | +0.1885 | +0.39% | 49.834 → 48.268, 47.954 → 48.496, 47.679 → 47.829, 48.171 → 47.926, 49.626 → 48.969, 48.103 → 50.165, 47.932 → 47.854, 48.264 → 53.094, 47.967 → 48.265, 47.482 → 47.876, 47.437 → 47.626, 49.161 → 48.149 | 45.1500 |
| Direct | plain update one | 12 | 0.0655 | 0.0570 | -0.0085 | -12.98% | 0.053 → 0.057, 0.060 → 0.058, 0.057 → 0.055, 0.051 → 0.060, 0.078 → 0.054, 0.060 → 0.054, 0.068 → 0.053, 0.069 → 0.093, 0.104 → 0.050, 0.052 → 0.061, 0.054 → 0.054, 0.096 → 0.062 | 0.1340 |
| Direct | plain update all | 12 | 24.2230 | 23.9475 | -0.2755 | -1.14% | 23.948 → 23.943, 23.995 → 24.356, 23.550 → 23.776, 23.868 → 23.828, 26.002 → 24.111, 24.018 → 23.729, 24.948 → 23.768, 24.393 → 35.158, 30.908 → 23.783, 23.542 → 24.509, 23.762 → 23.628, 26.580 → 23.855 | 13.3630 |
| Direct | live mount | 12 | 104.9675 | 101.9985 | -2.9690 | -2.83% | 104.368 → 103.216, 105.567 → 103.433, 101.281 → 102.175, 100.961 → 101.151, 109.106 → 102.662, 101.233 → 100.297, 113.763 → 102.627, 110.368 → 101.822, 101.785 → 101.150, 111.703 → 102.489, 102.102 → 101.660, 106.852 → 100.654 | 97.0450 |
| Direct | live update one grip | 12 | 0.0870 | 0.0785 | -0.0085 | -9.77% | 0.074 → 0.105, 0.070 → 0.071, 0.068 → 0.087, 0.111 → 0.106, 0.169 → 0.075, 0.074 → 0.073, 0.068 → 0.067, 0.069 → 0.073, 0.085 → 0.100, 0.087 → 0.079, 0.069 → 0.094, 0.092 → 0.067 | 0.0930 |
| Direct | live update one state | 12 | 0.0540 | 0.0510 | -0.0030 | -5.56% | 0.054 → 0.061, 0.051 → 0.051, 0.050 → 0.051, 0.057 → 0.059, 0.076 → 0.049, 0.055 → 0.049, 0.049 → 0.051, 0.050 → 0.049, 0.052 → 0.053, 0.054 → 0.051, 0.051 → 0.053, 0.054 → 0.050 | 0.0780 |
| Direct | live update all shared grip | 12 | 31.3770 | 31.0345 | -0.3425 | -1.09% | 39.274 → 32.706, 30.038 → 32.867, 29.898 → 33.351, 30.820 → 34.823, 46.920 → 30.369, 30.065 → 30.339, 29.652 → 30.127, 29.692 → 30.054, 29.849 → 30.956, 30.662 → 30.854, 29.974 → 31.050, 31.778 → 30.434 | 16.7470 |
| Transactional | plain mount | 3 | 580.1370 | 585.1490 | +5.0120 | +0.86% | 583.797 → 586.714, 582.591 → 579.253, 578.622 → 595.822 | 45.1500 |
| Transactional | plain update one | 3 | 4.4970 | 4.4620 | -0.0350 | -0.78% | 4.569 → 4.462, 4.495 → 4.410, 4.422 → 4.470 | 0.1340 |
| Transactional | plain update all | 3 | 446.0250 | 446.8710 | +0.8460 | +0.19% | 444.461 → 450.831, 452.199 → 445.826, 445.647 → 446.871 | 13.3630 |
| Transactional | live mount | 3 | 1066.4140 | 1060.0110 | -6.4030 | -0.60% | 1069.852 → 1060.011, 1066.414 → 1057.137, 1052.972 → 1091.117 | 97.0450 |
| Transactional | live update one grip | 3 | 5.0070 | 4.9060 | -0.1010 | -2.02% | 5.260 → 4.949, 5.007 → 4.891, 4.988 → 4.963 | 0.0930 |
| Transactional | live update one state | 3 | 4.7730 | 4.6960 | -0.0770 | -1.61% | 4.773 → 4.675, 4.838 → 4.679, 4.752 → 4.759 | 0.0780 |
| Transactional | live update all shared grip | 3 | 887.7550 | 882.7950 | -4.9600 | -0.56% | 929.259 → 845.700, 887.755 → 842.559, 850.253 → 914.852 | 16.7470 |

### Authored placements

| Mode | Case | Pairs | Prior ms | Current ms | Δ ms | Change | Pair medians, prior → current (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Direct | property | 6 | 0.0880 | 0.0878 | -0.0002 | -0.21% | 0.088 → 0.080, 0.088 → 0.130, 0.083 → 0.081, 0.089 → 0.088, 0.088 → 0.082, 0.086 → 0.084 |
| Direct | exchange | 6 | 0.2425 | 0.2428 | +0.0003 | +0.12% | 0.243 → 0.240, 0.243 → 0.395, 0.242 → 0.237, 0.242 → 0.245, 0.242 → 0.242, 0.242 → 0.240 |
| Direct | exchange back | 6 | 0.2878 | 0.2906 | +0.0028 | +0.98% | 0.290 → 0.286, 0.287 → 0.489, 0.287 → 0.284, 0.294 → 0.295, 0.287 → 0.287, 0.285 → 0.288 |
| Direct | reject | 6 | 0.1687 | 0.1802 | +0.0115 | +6.80% | 0.168 → 0.177, 0.169 → 0.337, 0.170 → 0.175, 0.170 → 0.191, 0.167 → 0.177, 0.169 → 0.179 |
| Direct | recover | 6 | 0.1377 | 0.1361 | -0.0017 | -1.21% | 0.137 → 0.136, 0.138 → 0.212, 0.139 → 0.135, 0.138 → 0.135, 0.136 → 0.135, 0.138 → 0.136 |
| Transactional | property | 3 | 0.4377 | 0.4381 | +0.0004 | +0.10% | 0.441 → 0.434, 0.432 → 0.447, 0.438 → 0.440 |
| Transactional | exchange | 3 | 1.0600 | 1.0778 | +0.0178 | +1.68% | 1.068 → 1.059, 1.059 → 1.111, 1.060 → 1.072 |
| Transactional | exchange back | 3 | 1.1143 | 1.1296 | +0.0153 | +1.37% | 1.121 → 1.107, 1.108 → 1.181, 1.114 → 1.130 |
| Transactional | reject | 3 | 1.7643 | 1.7680 | +0.0036 | +0.21% | 1.771 → 1.760, 1.762 → 1.788, 1.764 → 1.768 |
| Transactional | recover | 3 | 0.5437 | 0.5453 | +0.0016 | +0.30% | 0.550 → 0.543, 0.542 → 0.585, 0.541 → 0.546 |

### Visible Qt with state

| Mode | Case | Pairs | Prior ms | Current ms | Δ ms | Change | Pair medians, prior → current (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Direct | small | 3 | 8.2690 | 8.2860 | +0.0170 | +0.21% | 8.558 → 8.305, 8.246 → 8.266, 8.269 → 8.286 |
| Direct | values | 3 | 16.3918 | 16.8612 | +0.4695 | +2.86% | 16.392 → 16.901, 16.377 → 16.861, 16.458 → 16.834 |
| Direct | swap to form | 3 | 60.8268 | 60.5174 | -0.3094 | -0.51% | 60.827 → 60.653, 61.150 → 60.501, 60.555 → 60.490 |
| Direct | swap to grid | 3 | 45.9788 | 45.8135 | -0.1652 | -0.36% | 45.981 → 45.900, 46.026 → 45.776, 45.973 → 45.814 |
| Transactional | small | 3 | 11.3817 | 11.3162 | -0.0655 | -0.58% | 11.382 → 11.316, 11.567 → 11.497, 11.228 → 11.310 |
| Transactional | values | 3 | 76.1583 | 76.5839 | +0.4256 | +0.56% | 76.083 → 76.039, 76.579 → 76.665, 76.158 → 76.091 |
| Transactional | swap to form | 3 | 139.3209 | 138.9304 | -0.3905 | -0.28% | 143.226 → 138.465, 139.154 → 139.391, 138.906 → 138.771 |
| Transactional | swap to grid | 3 | 138.7509 | 140.8028 | +2.0520 | +1.48% | 145.341 → 143.434, 138.036 → 140.803, 138.751 → 137.853 |

### Visible Qt with Grip

| Mode | Case | Pairs | Prior ms | Current ms | Δ ms | Change | Pair medians, prior → current (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Direct | small | 3 | 9.1896 | 9.2313 | +0.0418 | +0.45% | 9.181 → 9.231, 9.328 → 9.243, 9.312 → 9.231 |
| Direct | values | 3 | 16.0910 | 15.9482 | -0.1427 | -0.89% | 16.091 → 16.031, 16.011 → 15.948, 16.274 → 15.916 |
| Direct | swap to form | 3 | 64.8394 | 63.8294 | -1.0100 | -1.56% | 64.839 → 64.948, 63.846 → 63.514, 64.936 → 63.619 |
| Direct | swap to grid | 3 | 52.9042 | 52.6199 | -0.2842 | -0.54% | 52.473 → 53.952, 52.442 → 52.452, 53.651 → 52.365 |
| Transactional | small | 3 | 11.7849 | 11.7603 | -0.0246 | -0.21% | 11.862 → 11.760, 11.777 → 11.817, 11.785 → 11.644 |
| Transactional | values | 3 | 65.9412 | 66.5338 | +0.5925 | +0.90% | 65.941 → 67.136, 65.820 → 66.534, 65.955 → 65.854 |
| Transactional | swap to form | 3 | 141.2273 | 142.0473 | +0.8200 | +0.58% | 141.004 → 142.047, 141.201 → 142.412, 141.541 → 141.786 |
| Transactional | swap to grid | 3 | 142.4996 | 147.7823 | +5.2827 | +3.71% | 142.713 → 143.096, 142.500 → 142.607, 142.271 → 152.346 |

### Corrected exchange

- Direct took 0.501 ms.
- Transactional took 3.428 ms.
