# Final recovery verification

Core `e881f22f0ed7d7400f7c00d942d9f7865937a458` is the second combined
correction under the [approved design](AuthoredContainerMountRecoveryDesign.md).
The scope, [reference pins and procedure](AuthoredContainerMountRecoveryImplementation-Verification.md)
and the operator's deferral of equivalent advertisement recreation are
unchanged. The [second remediation plan](AuthoredContainerMountRecoveryImplementation-RemPlan-2.md)
maps the independent findings to their checks.

## Corrections

- **Code P2-5 and State P2-22**. Direct carries the prepared descendants
  of a queued wrapper into the same rejection check used for the covering
  application. The [exchange test](../tests/test_authored_mount_revisions.py)
  covers both successor outcomes, three ownership arrangements and both
  setter orders.
- **Code P2-6 and State P2-23**. A retained helper can contribute to the
  enclosing revision when its arguments change. The [placement tests](../tests/test_authored_placement_plan.py)
  exercise retained helpers on both sides of an invalid call and check
  independent menu delivery.
- **Code P2-7**. A retained root keeps its accepted position for
  projection and resolves its new placement with the proposed directive.
  The same tests check competing and independent rows in a native grid.
- **Code P2-8**. Independent final capacity failures now survive a
  separate route failure. The [rejection tests](../tests/test_authored_rejection_groups.py)
  check a duplicate central widget. The [existing recovery tests](../tests/test_authored_mount_recovery_roles.py)
  check a duplicate menu and a separate successful action.
- **State P2-24**. Transactional preparation collects independent
  invocation failures before rollback. Direct also retains multiple
  failed calls under a common owner. The rejection tests check the app
  and child ownership cases and the later correction.

Twelve of the first 32 wrapper, retained helper and grid tests failed on
the prior code. The first combined run of the 44 focused checks passed
after the corrections. The first full suite then exposed eight menu
tests expecting only the missing-route error. Under the amendment each
independent failure must be reported once. Those eight tests now require
exactly two errors in an exception group and check both diagnostics. The
other variants require a single error. All UI, effect and later recovery
assertions remain in place. The complete 32-case file passed after the
test update.

## Regression and distribution gates

Core passed 1,978 tests with seven skips and one Tix deprecation warning.
Qt passed 481, Tk passed 79 with one skip and one expected failure,
and Grip integration passed 41. The combined total was 2,579 passes.

The backend, Grip and installed-package checks ran on the same source
before the last test-only adjustment. All eight distributions passed
strict checks. All four imports resolved to installed wheels in isolation.
The packaged panel passed on Qt and Tk with Direct and Transactional.

## Performance

[Raw samples, fixture hashes and untimed counters](AuthoredContainerMountRecoveryImplementation-Samples-3.json)
use the same paired procedure as the prior rounds. Positive percentage
changes mean slower. Each comparison is relative to the mode's own
`27681d68b482717246de157cf329bd4ed6ff170f` baseline. The corrected
exchange has no successful baseline.

No pooled workload median crossed its investigation threshold. The
largest Direct increase was 4.53% on rejection, an additional 7.7
microseconds. The subsequent successful reset took 0.88% less time.
In the second of six authored pairs, the candidate was unusually slow
across the fixture, including a 0.748 ms exchange against 0.239 ms.
That pair remains in the results. The separate rejection profile shows
one recovery entry in each mode. Each participating body ran once in
Direct and twice in Transactional, as in the previous comparison.

Direct shared Grip took 1.14% longer across twelve pairs. Nine pairs
favored the prior build. The median of process medians rose 1.20%, from
30.094 to 30.456 ms. Plain bulk updates took 0.22% less time. Visible
medians increased by at most 0.36% in Direct and 0.40% in Transactional.
The table contains pooled elapsed milliseconds and individual paired
medians. Run-to-run variation limits conclusions about small differences.

### 1,000 rows

| Mode | Case | Pairs | Prior ms | Current ms | Δ ms | Change | Pair medians, prior → current (ms) | Edifice ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| Direct | plain mount | 12 | 47.9420 | 47.9420 | +0.0000 | +0.00% | 47.615 → 48.146, 47.660 → 48.116, 48.151 → 47.609, 47.926 → 47.840, 48.052 → 47.749, 47.877 → 47.603, 47.550 → 48.171, 47.750 → 47.855, 47.931 → 47.997, 48.130 → 48.123, 49.407 → 47.855, 48.156 → 48.513 | 45.4780 |
| Direct | plain update one | 12 | 0.0595 | 0.0570 | -0.0025 | -4.20% | 0.052 → 0.050, 0.054 → 0.055, 0.056 → 0.062, 0.064 → 0.054, 0.053 → 0.059, 0.064 → 0.060, 0.060 → 0.053, 0.063 → 0.051, 0.078 → 0.051, 0.055 → 0.052, 0.059 → 0.059, 0.065 → 0.069 | 0.2010 |
| Direct | plain update all | 12 | 23.9260 | 23.8725 | -0.0535 | -0.22% | 23.849 → 23.806, 23.572 → 24.136, 23.884 → 23.957, 24.329 → 23.835, 23.561 → 23.722, 24.389 → 23.572, 23.708 → 23.774, 24.554 → 23.911, 24.243 → 23.929, 23.899 → 23.667, 23.840 → 23.820, 24.152 → 24.137 | 13.5640 |
| Direct | live mount | 12 | 101.7610 | 101.5725 | -0.1885 | -0.19% | 106.038 → 107.658, 102.535 → 101.542, 105.678 → 104.831, 100.350 → 103.156, 106.886 → 101.208, 100.786 → 103.265, 101.778 → 101.603, 101.744 → 100.479, 100.099 → 101.829, 101.391 → 100.899, 103.665 → 101.428, 101.560 → 100.836 | 91.3790 |
| Direct | live update one grip | 12 | 0.0725 | 0.0740 | +0.0015 | +2.07% | 0.089 → 0.070, 0.068 → 0.081, 0.070 → 0.073, 0.073 → 0.076, 0.070 → 0.069, 0.071 → 0.091, 0.075 → 0.074, 0.068 → 0.068, 0.072 → 0.068, 0.077 → 0.071, 0.087 → 0.096, 0.072 → 0.071 | 0.1200 |
| Direct | live update one state | 12 | 0.0520 | 0.0500 | -0.0020 | -3.85% | 0.054 → 0.048, 0.051 → 0.051, 0.051 → 0.050, 0.052 → 0.049, 0.053 → 0.049, 0.052 → 0.053, 0.053 → 0.050, 0.051 → 0.047, 0.051 → 0.048, 0.052 → 0.049, 0.053 → 0.057, 0.053 → 0.051 | 0.0800 |
| Direct | live update all shared grip | 12 | 30.1855 | 30.5300 | +0.3445 | +1.14% | 35.893 → 30.342, 29.790 → 31.628, 29.944 → 30.223, 30.082 → 35.048, 55.014 → 30.256, 29.998 → 30.621, 30.115 → 30.457, 29.877 → 30.333, 30.105 → 30.553, 30.132 → 30.734, 31.034 → 30.455, 30.033 → 30.375 | 17.6470 |
| Transactional | plain mount | 3 | 583.8110 | 582.8770 | -0.9340 | -0.16% | 581.345 → 585.944, 582.364 → 578.264, 585.709 → 582.877 | 45.4780 |
| Transactional | plain update one | 3 | 4.4530 | 4.4870 | +0.0340 | +0.76% | 4.443 → 4.462, 4.453 → 4.487, 4.494 → 4.549 | 0.2010 |
| Transactional | plain update all | 3 | 447.0820 | 448.2020 | +1.1200 | +0.25% | 447.082 → 448.202, 449.511 → 446.949, 445.869 → 455.207 | 13.5640 |
| Transactional | live mount | 3 | 1112.2910 | 1103.3710 | -8.9200 | -0.80% | 1057.295 → 1123.401, 1112.291 → 1055.533, 1126.956 → 1103.371 | 91.3790 |
| Transactional | live update one grip | 3 | 5.1340 | 4.9410 | -0.1930 | -3.76% | 4.943 → 4.896, 5.359 → 4.960, 5.394 → 4.944 | 0.1200 |
| Transactional | live update one state | 3 | 4.7490 | 4.7380 | -0.0110 | -0.23% | 4.629 → 4.749, 5.095 → 4.706, 5.894 → 4.768 | 0.0800 |
| Transactional | live update all shared grip | 3 | 922.7050 | 840.8930 | -81.8120 | -8.87% | 832.494 → 839.516, 863.552 → 836.044, 974.491 → 863.282 | 17.6470 |

### Authored placements

| Mode | Case | Pairs | Prior ms | Current ms | Δ ms | Change | Pair medians, prior → current (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Direct | property | 6 | 0.0878 | 0.0895 | +0.0017 | +1.92% | 0.088 → 0.088, 0.080 → 0.242, 0.089 → 0.088, 0.088 → 0.081, 0.087 → 0.082, 0.088 → 0.091 |
| Direct | exchange | 6 | 0.2416 | 0.2422 | +0.0007 | +0.28% | 0.240 → 0.238, 0.239 → 0.748, 0.243 → 0.241, 0.244 → 0.240, 0.243 → 0.239, 0.241 → 0.241 |
| Direct | exchange back | 6 | 0.2863 | 0.2896 | +0.0033 | +1.14% | 0.285 → 0.283, 0.284 → 0.965, 0.287 → 0.287, 0.290 → 0.286, 0.285 → 0.284, 0.286 → 0.287 |
| Direct | reject | 6 | 0.1692 | 0.1769 | +0.0077 | +4.53% | 0.166 → 0.172, 0.168 → 0.533, 0.168 → 0.177, 0.170 → 0.175, 0.171 → 0.174, 0.169 → 0.178 |
| Direct | recover | 6 | 0.1369 | 0.1357 | -0.0012 | -0.88% | 0.136 → 0.135, 0.129 → 0.415, 0.137 → 0.137, 0.138 → 0.135, 0.138 → 0.135, 0.137 → 0.133 |
| Transactional | property | 3 | 0.4389 | 0.4330 | -0.0060 | -1.36% | 0.440 → 0.436, 0.441 → 0.437, 0.438 → 0.431 |
| Transactional | exchange | 3 | 1.0698 | 1.0625 | -0.0073 | -0.68% | 1.105 → 1.070, 1.068 → 1.067, 1.061 → 1.060 |
| Transactional | exchange back | 3 | 1.1199 | 1.1152 | -0.0047 | -0.42% | 1.128 → 1.119, 1.119 → 1.118, 1.115 → 1.111 |
| Transactional | reject | 3 | 1.7605 | 1.7751 | +0.0146 | +0.83% | 1.776 → 1.780, 1.758 → 1.779, 1.750 → 1.771 |
| Transactional | recover | 3 | 0.5443 | 0.5420 | -0.0023 | -0.42% | 0.549 → 0.538, 0.544 → 0.545, 0.542 → 0.543 |

### Visible Qt with state

| Mode | Case | Pairs | Prior ms | Current ms | Δ ms | Change | Pair medians, prior → current (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Direct | small | 3 | 8.3101 | 8.2639 | -0.0462 | -0.56% | 8.330 → 8.264, 8.304 → 8.262, 8.310 → 8.600 |
| Direct | values | 3 | 16.4088 | 15.5962 | -0.8125 | -4.95% | 16.515 → 15.596, 16.409 → 15.736, 16.340 → 15.501 |
| Direct | swap to form | 3 | 60.6799 | 60.5525 | -0.1273 | -0.21% | 60.680 → 60.495, 61.091 → 60.553, 60.391 → 61.112 |
| Direct | swap to grid | 3 | 45.9962 | 45.8461 | -0.1500 | -0.33% | 45.787 → 45.935, 45.996 → 46.035, 46.126 → 45.681 |
| Transactional | small | 3 | 11.4709 | 11.4015 | -0.0694 | -0.61% | 11.471 → 12.358, 11.849 → 11.123, 11.192 → 11.401 |
| Transactional | values | 3 | 77.0048 | 77.2054 | +0.2005 | +0.26% | 77.475 → 78.447, 75.785 → 77.136, 76.816 → 76.487 |
| Transactional | swap to form | 3 | 139.7528 | 139.2715 | -0.4813 | -0.34% | 139.753 → 139.916, 140.049 → 139.595, 139.550 → 139.247 |
| Transactional | swap to grid | 3 | 138.4912 | 139.0504 | +0.5592 | +0.40% | 138.491 → 138.913, 138.540 → 138.928, 138.352 → 139.909 |

### Visible Qt with Grip

| Mode | Case | Pairs | Prior ms | Current ms | Δ ms | Change | Pair medians, prior → current (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Direct | small | 3 | 9.1245 | 9.1510 | +0.0265 | +0.29% | 9.062 → 9.144, 9.165 → 9.151, 9.124 → 9.219 |
| Direct | values | 3 | 16.0783 | 16.0095 | -0.0688 | -0.43% | 15.981 → 16.035, 16.156 → 15.927, 16.078 → 16.009 |
| Direct | swap to form | 3 | 63.7269 | 63.5948 | -0.1321 | -0.21% | 63.727 → 63.135, 64.358 → 64.247, 63.636 → 63.269 |
| Direct | swap to grid | 3 | 52.4050 | 52.5932 | +0.1882 | +0.36% | 52.505 → 52.405, 52.211 → 52.856, 52.169 → 52.537 |
| Transactional | small | 3 | 11.8171 | 11.8508 | +0.0337 | +0.28% | 11.797 → 11.891, 11.934 → 11.851, 11.941 → 11.810 |
| Transactional | values | 3 | 66.0578 | 66.2047 | +0.1469 | +0.22% | 66.050 → 65.706, 66.058 → 66.205, 66.076 → 66.455 |
| Transactional | swap to form | 3 | 142.1351 | 141.3715 | -0.7636 | -0.54% | 141.168 → 140.267, 141.357 → 142.942, 144.942 → 141.780 |
| Transactional | swap to grid | 3 | 144.2164 | 143.3173 | -0.8992 | -0.62% | 143.563 → 141.802, 142.638 → 158.500, 144.324 → 143.317 |

### Corrected exchange

- Direct took 0.563 ms.
- Transactional took 3.162 ms.
