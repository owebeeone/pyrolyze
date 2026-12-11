# Recovery implementation verification after the first correction

The [first implementation review](AuthoredContainerMountRecoveryImplementation-RemPlan.md)
identified four additional counterexamples. The correction at
`2dd49b375c152b31fde01a10130a562203672b64` stays in core and its tests.
The [design amendment](AuthoredContainerMountRecoveryDesign.md), prior
operator decisions and [reference pins and measurement method](AuthoredContainerMountRecoveryImplementation-Verification.md)
are unchanged.

## Review findings and evidence

- **Code P2-1 and State P2-18**. The app-owned exchange failed in Direct
  for both setter orders and both successors. Direct now connects a
  covering owner to staged children by affected attachment keys. A separate
  control caught an unrelated menu change restarting the app's failure.
  [Revision tests](../tests/test_authored_mount_revisions.py) exercise both
  controls through posted Qt callbacks.
- **Code P2-2 and State P2-19**. The competing sibling was accepted in all
  16 contested variants before the correction. Both runtimes include
  adjacent native emissions in the failed owner's claims. Direct can
  finish staging new sibling calls before resolving the failure. The
  [placement matrix](../tests/test_authored_placement_plan.py) includes
  a helper that emits the adjacent status before or after the panel.
- **Code P2-3 and State P2-20**. Transactional recovery collects additional
  claims before allowing grouped changes and distinguishes failed
  invocations by their slot paths. [Rejection tests](../tests/test_authored_rejection_groups.py)
  exercise a common helper and identical error messages as well as
  distinct public keys.
- **Code P2-4 and State P2-21**. The same tests verify a disjoint
  correction cannot revive an unchanged failed proposal. Both modes
  partition retries by the attachment keys available on rejection.
  Unresolved host-wide constraints still require conservative grouping.

The first version of the rejection-group fixture failed nine of sixteen
cases. After the changes the fixture also runs the same panel call site
through distinct component owners.

## Regression and distribution checks

| Suite | Passed | Skipped | Expected failures |
| --- | ---: | ---: | ---: |
| Core | 1,942 | 7 | 0 |
| Qt | 481 | 0 | 0 |
| Tk | 79 | 1 | 1 |
| Grip integration | 41 | 0 | 0 |

The core run reported one Tk Tix deprecation warning. The same commands,
reference sources and isolated distribution checks as the first review
passed, including strict checks on eight artifacts, four imports from
installed wheels and the Grip themed panel on both native hosts in both
modes.

## Performance

The table compares elapsed milliseconds to pre-amendment core
`27681d68b482717246de157cf329bd4ed6ff170f`. Positive changes are slower.
The [raw samples and separate untimed counters](AuthoredContainerMountRecoveryImplementation-Samples-2.json)
include fixture hashes. Matched pairs alternate launch order. All samples
from the comparison are retained. The corrected exchange has candidate
timings only because the prior implementation fails that scenario.

The first six Direct matrix pairs showed an 8.19% increase for shared
Grip. After twelve pairs the pooled median increased 4.90%. Ten pairs
favored the baseline. Comparing the medians of individual runs gave
30.065 versus 30.595 ms, or 1.76% slower. This suggests a modest cost,
with substantial variation in the bulk workload.

Two Direct comparisons exceeded the 5% investigation threshold.

- Single-row Grip increased 5.70%, or 4.5 microseconds, across twelve
  pairs. Seven pairs were slower. The median of process medians rose
  3.8% from 79 to 82 microseconds. A visible Grip change in one cell
  took 0.23 ms longer, or 2.55%.
- Rejecting a conflicting placement rose 5.53% across six pairs, or
  9.3 microseconds. Untimed profiles showed one recovery entry, one run
  each of the three participating bodies in Direct and two each in
  Transactional. The following Direct reset took 2.4 microseconds less.

Neither cost appears serious at this scale. Both are above the Direct
threshold and remain visible in the table. The maximum visible increases
were 2.90% in Direct and 4.20% in Transactional. No Transactional workload
reached the 10% threshold.

### 1,000 rows

| Mode | Case | Pairs | Prior ms | Current ms | Δ ms | Change | Pair medians, prior → current (ms) | Edifice ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| Direct | plain mount | 12 | 47.9315 | 48.2885 | +0.3570 | +0.74% | 47.593 → 48.127, 47.617 → 47.686, 48.012 → 48.417, 47.840 → 48.222, 47.908 → 49.963, 47.947 → 48.272, 48.243 → 49.411, 47.662 → 48.505, 47.927 → 48.265, 48.195 → 48.774, 47.733 → 48.254, 48.086 → 48.164 | 45.0120 |
| Direct | plain update one | 12 | 0.0565 | 0.0580 | +0.0015 | +2.65% | 0.056 → 0.050, 0.051 → 0.051, 0.060 → 0.051, 0.056 → 0.053, 0.052 → 0.080, 0.061 → 0.061, 0.057 → 0.074, 0.052 → 0.053, 0.055 → 0.053, 0.058 → 0.051, 0.057 → 0.066, 0.051 → 0.054 | 0.1310 |
| Direct | plain update all | 12 | 23.7605 | 23.9070 | +0.1465 | +0.62% | 23.848 → 23.958, 23.546 → 23.709, 23.750 → 23.721, 23.978 → 23.692, 23.607 → 24.351, 23.685 → 23.765, 23.904 → 35.032, 23.549 → 23.839, 23.570 → 24.589, 23.934 → 23.934, 23.855 → 24.216, 23.732 → 23.775 | 13.1120 |
| Direct | live mount | 12 | 101.9695 | 102.7620 | +0.7925 | +0.78% | 102.508 → 101.734, 100.998 → 101.922, 101.953 → 102.517, 102.996 → 109.016, 101.207 → 107.518, 101.986 → 109.920, 102.222 → 101.650, 101.126 → 105.626, 104.610 → 102.109, 100.650 → 103.737, 100.276 → 103.007, 102.016 → 99.926 | 90.3370 |
| Direct | live update one grip | 12 | 0.0790 | 0.0835 | +0.0045 | +5.70% | 0.081 → 0.070, 0.082 → 0.069, 0.071 → 0.083, 0.073 → 0.112, 0.080 → 0.099, 0.070 → 0.075, 0.084 → 0.084, 0.084 → 0.087, 0.069 → 0.092, 0.079 → 0.069, 0.067 → 0.067, 0.079 → 0.081 | 0.1010 |
| Direct | live update one state | 12 | 0.0510 | 0.0510 | +0.0000 | +0.00% | 0.053 → 0.048, 0.051 → 0.048, 0.050 → 0.052, 0.051 → 0.062, 0.052 → 0.053, 0.050 → 0.049, 0.052 → 0.049, 0.058 → 0.051, 0.050 → 0.054, 0.053 → 0.052, 0.054 → 0.049, 0.051 → 0.051 | 0.0780 |
| Direct | live update all shared grip | 12 | 30.1650 | 31.6445 | +1.4795 | +4.90% | 30.342 → 30.285, 29.826 → 30.257, 30.220 → 33.431, 30.046 → 40.932, 31.980 → 33.340, 29.883 → 30.927, 30.062 → 30.145, 35.813 → 30.169, 30.067 → 30.489, 29.889 → 30.700, 29.881 → 30.429, 30.110 → 39.465 | 16.7770 |
| Transactional | plain mount | 3 | 582.7370 | 589.4240 | +6.6870 | +1.15% | 586.476 → 579.540, 579.057 → 610.403, 584.513 → 589.424 | 45.0120 |
| Transactional | plain update one | 3 | 4.4750 | 4.5100 | +0.0350 | +0.78% | 4.956 → 4.456, 4.465 → 4.516, 4.456 → 4.510 | 0.1310 |
| Transactional | plain update all | 3 | 449.7480 | 447.7830 | -1.9650 | -0.44% | 451.497 → 447.783, 443.825 → 449.760, 450.489 → 445.888 | 13.1120 |
| Transactional | live mount | 3 | 1069.6630 | 1067.2360 | -2.4270 | -0.23% | 1069.663 → 1054.341, 1145.794 → 1067.236, 1061.539 → 1109.169 | 90.3370 |
| Transactional | live update one grip | 3 | 4.9370 | 4.9300 | -0.0070 | -0.14% | 4.999 → 4.897, 4.937 → 4.965, 4.908 → 4.805 | 0.1010 |
| Transactional | live update one state | 3 | 4.7350 | 4.7390 | +0.0040 | +0.08% | 4.792 → 4.730, 4.687 → 4.794, 4.735 → 4.708 | 0.0780 |
| Transactional | live update all shared grip | 3 | 869.2000 | 843.9940 | -25.2060 | -2.90% | 932.318 → 843.994, 869.200 → 843.980, 859.272 → 850.404 | 16.7770 |

### Authored placements

| Mode | Case | Pairs | Prior ms | Current ms | Δ ms | Change | Pair medians, prior → current (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Direct | property | 6 | 0.0876 | 0.0892 | +0.0016 | +1.83% | 0.080 → 0.089, 0.081 → 0.089, 0.088 → 0.089, 0.084 → 0.089, 0.088 → 0.090, 0.089 → 0.088 |
| Direct | exchange | 6 | 0.2429 | 0.2399 | -0.0030 | -1.25% | 0.242 → 0.239, 0.242 → 0.240, 0.243 → 0.239, 0.244 → 0.240, 0.243 → 0.244, 0.244 → 0.236 |
| Direct | exchange back | 6 | 0.2883 | 0.2889 | +0.0006 | +0.21% | 0.287 → 0.284, 0.289 → 0.289, 0.291 → 0.285, 0.288 → 0.288, 0.288 → 0.294, 0.288 → 0.286 |
| Direct | reject | 6 | 0.1687 | 0.1780 | +0.0093 | +5.53% | 0.168 → 0.176, 0.169 → 0.175, 0.169 → 0.178, 0.169 → 0.180, 0.170 → 0.181, 0.168 → 0.177 |
| Direct | recover | 6 | 0.1378 | 0.1354 | -0.0024 | -1.71% | 0.137 → 0.134, 0.139 → 0.135, 0.137 → 0.136, 0.138 → 0.136, 0.139 → 0.140, 0.133 → 0.131 |
| Transactional | property | 3 | 0.4361 | 0.4386 | +0.0025 | +0.57% | 0.435 → 0.439, 0.439 → 0.439, 0.436 → 0.434 |
| Transactional | exchange | 3 | 1.0582 | 1.0686 | +0.0104 | +0.98% | 1.055 → 1.079, 1.063 → 1.070, 1.061 → 1.058 |
| Transactional | exchange back | 3 | 1.1136 | 1.1198 | +0.0062 | +0.56% | 1.106 → 1.131, 1.118 → 1.121, 1.112 → 1.109 |
| Transactional | reject | 3 | 1.7541 | 1.7710 | +0.0169 | +0.96% | 1.750 → 1.774, 1.768 → 1.779, 1.756 → 1.756 |
| Transactional | recover | 3 | 0.5439 | 0.5424 | -0.0016 | -0.29% | 0.541 → 0.543, 0.548 → 0.543, 0.543 → 0.542 |

### Visible Qt with state

| Mode | Case | Pairs | Prior ms | Current ms | Δ ms | Change | Pair medians, prior → current (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Direct | small | 3 | 8.3782 | 8.4147 | +0.0365 | +0.44% | 8.378 → 8.240, 8.464 → 8.415, 8.358 → 8.742 |
| Direct | values | 3 | 16.5021 | 16.9806 | +0.4785 | +2.90% | 16.388 → 16.981, 17.758 → 16.963, 16.502 → 17.324 |
| Direct | swap to form | 3 | 61.2735 | 60.4308 | -0.8428 | -1.38% | 75.752 → 60.273, 61.274 → 60.567, 60.887 → 60.672 |
| Direct | swap to grid | 3 | 46.4931 | 45.9336 | -0.5595 | -1.20% | 46.632 → 45.903, 46.493 → 45.954, 45.901 → 45.948 |
| Transactional | small | 3 | 11.4525 | 11.2589 | -0.1936 | -1.69% | 11.471 → 11.280, 11.194 → 11.259, 11.452 → 11.181 |
| Transactional | values | 3 | 76.5253 | 77.0906 | +0.5653 | +0.74% | 76.243 → 76.222, 76.668 → 77.227, 76.525 → 76.207 |
| Transactional | swap to form | 3 | 138.8733 | 141.1363 | +2.2630 | +1.63% | 138.280 → 141.136, 139.272 → 157.521, 138.873 → 139.042 |
| Transactional | swap to grid | 3 | 138.7597 | 144.5860 | +5.8263 | +4.20% | 137.804 → 138.426, 138.760 → 148.029, 142.767 → 137.752 |

### Visible Qt with Grip

| Mode | Case | Pairs | Prior ms | Current ms | Δ ms | Change | Pair medians, prior → current (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Direct | small | 3 | 9.0062 | 9.2360 | +0.2298 | +2.55% | 9.026 → 9.236, 9.006 → 9.208, 8.971 → 9.242 |
| Direct | values | 3 | 16.1212 | 16.1701 | +0.0490 | +0.30% | 16.017 → 16.007, 16.303 → 16.256, 16.121 → 16.170 |
| Direct | swap to form | 3 | 63.9526 | 63.8071 | -0.1455 | -0.23% | 63.783 → 63.170, 63.782 → 63.807, 63.974 → 64.137 |
| Direct | swap to grid | 3 | 52.4127 | 52.4027 | -0.0100 | -0.02% | 52.282 → 52.140, 52.682 → 52.403, 52.596 → 52.439 |
| Transactional | small | 3 | 11.7665 | 11.8450 | +0.0785 | +0.67% | 11.801 → 12.789, 11.767 → 11.959, 11.605 → 11.838 |
| Transactional | values | 3 | 65.8134 | 65.8645 | +0.0510 | +0.08% | 67.554 → 72.466, 65.813 → 65.717, 65.551 → 65.864 |
| Transactional | swap to form | 3 | 141.8413 | 141.8544 | +0.0131 | +0.01% | 144.520 → 147.749, 141.142 → 141.341, 141.741 → 141.680 |
| Transactional | swap to grid | 3 | 143.3919 | 146.0316 | +2.6397 | +1.84% | 143.683 → 146.032, 142.392 → 147.792, 141.722 → 145.238 |

### Corrected exchange

- Direct took 0.476 ms.
- Transactional took 3.183 ms.
