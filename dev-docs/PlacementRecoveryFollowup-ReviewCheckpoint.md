# Placement recovery implementation review

**12 December 2026.** Both [Code](PlacementRecoveryFollowup-ReviewCode-3.md)
and [State](PlacementRecoveryFollowup-ReviewState-3.md) returned **GO**
at `a87cf42f75a5ecedfe51a490e75a46611560c561`. This decision covers
the [combined implementation](PlacementRecoveryFollowup.md) and the
[diagnostic amendment](PlacementConflictDesign.md) from baseline
`6cc5f0e397f29509735fc304b8f65bd3a2acc45e`. No public API or backend
capacity policy changed. Release, packaging and publication are separate.

## Review history

| Core | Code | State | Decision |
| --- | --- | --- | --- |
| `5222a13` | [NO-GO](PlacementRecoveryFollowup-ReviewCode.md) | [NO-GO](PlacementRecoveryFollowup-ReviewState.md) | The two diagnostic and six earlier reproductions passed. Five new reports identified four defects. Both reviewers independently reproduced the retained provider reader behind a helper. [First correction](PlacementRecoveryFollowup-RemPlan.md) |
| `381090a` | [NO-GO](PlacementRecoveryFollowup-ReviewCode-2.md) | [GO](PlacementRecoveryFollowup-ReviewState-2.md) | All four corrections verified. One additional retained selector case failed under a constant mount. [Second correction](PlacementRecoveryFollowup-RemPlan-2.md) |
| `a87cf42` | [GO](PlacementRecoveryFollowup-ReviewCode-3.md) | [GO](PlacementRecoveryFollowup-ReviewState-3.md) | Both verified nested selectors through retained mounts and lexical scopes. No open findings in this review. |

The two reviewers checked the same committed code in each round, with
unchanged Qt, Tk and Grip pins listed in each report. The original
[release findings](AuthoredContainerMountRecoveryImplementation-RemPlan-3.md)
covered here are Code P2-9, P2-10 and P2-11 and State P2-25, P2-27 and
P2-28. The [subsequent diagnostic findings](TransactionalDescendantRecovery-ReviewCheckpoint.md)
are Code P2-31 and State P2-50. Both were independently verified.

## Validation

The final offscreen run used the source checkouts, disjoint pytest
partitions and the existing native fixtures. The Qt suite ran on its own.
An earlier concurrent run at `5222a13` recorded 16.18 seconds against the
15-second grid budget. The isolated Qt suites passed on both later
revisions with the original limit.

| Suite | Passed | Skipped | Expected failures |
| --- | ---: | ---: | ---: |
| Core | 2,452 | 7 | 0 |
| Qt | 481 | 0 | 0 |
| Tk | 79 | 1 | 1 |
| Grip integration | 41 | 0 | 0 |
| Total | 3,053 | 8 | 1 |

On the final revision, all 96 [diagnostic replays](PlacementRecoveryAlternatives.md)
matched their expected widgets, errors and effects. Boundary, recovery,
drain and attempt counts matched baseline in every case. All eight
awakened-writer outcomes matched the prototype. The retained Qt tests
exercise application-owned and nested exchanges, changed caller blocks,
context overrides, queued retirement, grid moves and disjoint recovery.
The reviewer probes additionally exercised nested combinations.

## Known limitations

- The [explicit inner None difference](PlacementRecoveryFollowup-RemPlan.md#separate-observation)
  predates this work. Direct treats the value literally and Transactional
  inherits the parent value.
- The [separate route observation](PlacementConflictPrototype.md#separate-follow-up)
  still applies. Two distinct attempts can report the same invalid route.
  Clarify whether cross-attempt suppression is appropriate before changing
  diagnostic delivery. This does not suppress the independent status failure.
- The operator deferred the equivalent advertisement case. The previous
  tooltip and gate reversal observations remain separate. No changes here
  alter the agreed mid-render notification contract or empty-root flag.

## Performance

The [raw samples](PlacementRecoveryFollowup-Samples.json) follow the
[prototype method](PlacementConflictPrototype.md#method), including the same
fixtures, source dependencies, warmed samples, fresh serial processes,
offscreen checks and separate visible redraw runs. Verified the 113 tracked
source files in each input against its Git revision. The baseline is the
clean pre-prototype core specified by the
[diagnostic amendment](PlacementConflictDesign.md). These are incremental
changes against `6cc5f0e`, not cumulative figures for the entire feature.
Edifice is a reference run. Each percentage compares the mode against
its own baseline. Times are milliseconds.

| Workload | Direct (ms) | Transactional (ms) | Edifice (ms) |
| --- | ---: | ---: | ---: |
| plain mount | 48.5346 → 49.0596 (+1.1%, 6 pairs) | 616.2931 → 621.4823 (+0.8%, 3 pairs) | 45.1077 |
| plain one | 0.0653 → 0.0604 (-7.6%, 6 pairs) | 4.8618 → 4.5251 (-6.9%, 3 pairs) | 0.1311 |
| plain all | 25.5079 → 24.4559 (-4.1%, 6 pairs) | 478.3524 → 462.8234 (-3.2%, 3 pairs) | 13.1665 |
| live mount | 111.9577 → 110.7932 (-1.0%, 6 pairs) | 1119.3576 → 1129.8778 (+0.9%, 3 pairs) | 93.8295 |
| local grip | 0.0838 → 0.0773 (-7.8%, 6 pairs) | 5.3136 → 5.3210 (+0.1%, 3 pairs) | 0.1039 |
| local state | 0.0522 → 0.0502 (-4.0%, 6 pairs) | 4.9200 → 4.9428 (+0.5%, 3 pairs) | 0.0793 |
| shared grip | 31.5709 → 30.8956 (-2.1%, 6 pairs) | 781.1302 → 720.8255 (-7.7%, 3 pairs) | 16.9267 |
| property | 0.0914 → 0.0927 (+1.4%, 6 pairs) | 0.4468 → 0.4429 (-0.9%, 3 pairs) | – |
| exchange | 0.2523 → 0.2612 (+3.6%, 6 pairs) | 1.0769 → 1.0717 (-0.5%, 3 pairs) | – |
| back | 0.2890 → 0.3069 (+6.2%, 6 pairs) | 1.1259 → 1.1220 (-0.3%, 3 pairs) | – |
| reject | 0.1807 → 0.2047 (+13.3%, 6 pairs) | 1.7965 → 1.8035 (+0.4%, 3 pairs) | – |
| recover | 0.1407 → 0.1489 (+5.8%, 6 pairs) | 0.5505 → 0.5486 (-0.3%, 3 pairs) | – |
| grip small | 9.2040 → 9.2580 (+0.6%, 3 pairs) | 11.7360 → 11.7810 (+0.4%, 3 pairs) | – |
| grip swap to form | 63.1770 → 63.2100 (+0.1%, 3 pairs) | 141.2950 → 142.4400 (+0.8%, 3 pairs) | – |
| grip swap to grid | 52.8770 → 52.5380 (-0.6%, 3 pairs) | 141.9990 → 144.1360 (+1.5%, 3 pairs) | – |
| grip values | 24.0340 → 16.1230 (-32.9%, 3 pairs) | 66.5020 → 66.5430 (+0.1%, 3 pairs) | – |
| state small | 8.2760 → 8.3240 (+0.6%, 3 pairs) | 11.2010 → 11.2240 (+0.2%, 3 pairs) | – |
| state swap to form | 60.5200 → 61.1390 (+1.0%, 3 pairs) | 138.9910 → 139.2600 (+0.2%, 3 pairs) | – |
| state swap to grid | 45.9560 → 45.9970 (+0.1%, 3 pairs) | 139.4320 → 138.2530 (-0.8%, 3 pairs) | – |
| state values | 15.5640 → 15.6300 (+0.4%, 3 pairs) | 77.5920 → 77.6310 (+0.1%, 3 pairs) | – |

### Investigation of short Direct operations

The first three paired runs flagged the single-row edit, the return
exchange and the rejected placement. Three more paired offscreen
processes per arm repeated the matrix and authored workload. The pooled
recovery median also crossed 5% even though each set of three pairs was
below that threshold. The final column gives the difference between
each pair's process medians in execution order.

| Mode and workload | First three pairs | Repeat pairs | Combined | Change (ms) | Pair changes (ms) |
| --- | ---: | ---: | ---: | ---: | --- |
| Direct back | +7.49% | +2.63% | +6.18% | +0.0179 | -0.0101, +0.0381, +0.0055, +0.0020, +0.0211, +0.0055 |
| Direct reject | +10.24% | +13.46% | +13.30% | +0.0240 | -0.0141, +0.0253, +0.0044, +0.0079, +0.0302, +0.0353 |
| Direct recover | -3.14% | +2.30% | +5.79% | +0.0081 | -0.0359, +0.0224, +0.0016, +0.0020, +0.0105, +0.0038 |
| Direct plain one | +5.70% | -12.77% | -7.59% | -0.0050 | -0.0291, +0.0271, -0.0010, -0.0185, -0.0241, -0.0041 |

The largest pooled change was 0.0240 ms for a rejected placement.
To check sustained cost, three more fresh pairs kept the same authored
fixture, GC setting, checks and process ordering. Only the repetition
count changed from 25 to 253. Each process retained 250 samples per
operation after three warmups. These observations are separate in
`direct_extended` and excluded from the table above.

| Direct operation | Baseline (ms) | Reviewed (ms) | Change |
| --- | ---: | ---: | ---: |
| Property | 0.088980 | 0.088313 | −0.75% |
| Exchange | 0.241188 | 0.240500 | −0.29% |
| Return exchange | 0.284541 | 0.284500 | −0.01% |
| Rejection | 0.178375 | 0.179542 | +0.65% |
| Recovery | 0.137542 | 0.138417 | +0.64% |

**Decision.** Accepted for the scoped recovery changes. Three short
Direct medians exceeded the investigation threshold. The longer runs
showed no sustained slowdown above 1% in those operations. The plain
and shared Grip bulk updates remained within tolerance. All visible
redraw comparisons were within the agreed thresholds. Transactional
Mode's largest increase was 1.5%. These timings vary by process and
machine. Keep the short-run figures available for comparison on future
changes. No release or push was performed.
