# Qt startup to first paint

The stock unified hello demo reached its first Qt root-widget paint event in a
median **446 ms** across five fresh processes on macOS using Cocoa and CPython
3.12.12. The series ranged from 430 to 553 ms and reused host caches.

| Stage | Median |
| --- | ---: |
| Import the Pyrolyze runtime | 146 ms |
| Show the window and reach first paint | 117 ms |
| Create the Qt application and host | 84 ms |
| Import QtCore and the native host | 69 ms |
| Transform and execute the demo component | 29 ms |
| Mount the lifecycle root | 1.9 ms |
| Mount native widgets | 3.4 ms |

Runtime imports and native window startup dominated this demo. A separate
import trace put the `context_lifecycle` import chain at about 55 ms, including
its dependencies. The lifecycle root mount itself took about 2 ms. The Qt
lazy-loading benchmark measures a narrower workload with Qt pre-imported.
It found an 18 ms reduction in the six-widget definition workload with the
compiler preloaded. See the
[grouped-loading benchmark notes](LazyNativeBackendLoadingImplementationPlan.md#current-qt-acceptance).

## Lifecycle code cache comparison

With YIDL Lifecycle 0.1.0 and YIDL Cache 0.1.0 from the work-zone source
checkouts, a populated cache reduced the median Pyrolyze runtime import from
1,040 ms to 132 ms, a reduction of about 909 ms using the unrounded medians.

| Lifecycle cache | Median runtime import | Cache activity per run |
| --- | ---: | --- |
| Disabled | 1,040 ms | Disabled |
| Enabled, empty | 1,081 ms | 13 misses, zero bypasses |
| Enabled, populated | 132 ms | 13 hits, zero bypasses |

Each condition used five fresh CPython 3.12.12 processes on macOS. The probe
preloaded QtCore, the compiler API, and the native host, then timed the
top-level `yidl_lifecycle` import and the subsequent `pyrolyze.runtime` import
separately. The top-level import took about 0.25 ms in all three conditions.
The 132 ms includes runtime imports and class setup with all 13 Lifecycle
entries served from cache. The comparison ends at runtime import completion.

To reproduce the comparison, set `YIDL_LIFECYCLE_CACHE_DIR` to the absolute
path of a newly created private directory (mode 0700). In fresh processes,
measure the imports above with `YIDL_LIFECYCLE_CACHE=off`, then with
`YIDL_LIFECYCLE_CACHE=on` twice against the same directory. Read
`yidl_lifecycle.lifecycle_code_cache.cache_statistics()` after the timed
imports to distinguish misses, hits, and bypasses. Use a new empty directory
for each set of measurements.

## Reproduce

From the Pyrolyze root, use a Python environment with the project dependencies
installed and an available desktop session.

```sh
for run in 1 2 3 4 5; do
    PYTHONPATH=src python scripts/profile_qt_startup.py
done

PYTHONPATH=src python -X importtime scripts/profile_qt_startup.py
```

Each process emits one JSON object with stage timings and the active Qt
platform. Compare runs with the same Qt platform and report the initial run
separately if it differs substantially. Use the import trace for attribution
and the uninstrumented runs for timings. The timer starts before the first
Qt import and ends at delivery of the first root-widget paint event.
Interpreter startup and display compositor presentation are outside that interval.
