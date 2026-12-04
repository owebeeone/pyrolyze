# Native backend split local verification

Core and the four backend distributions currently use the local candidate
version `0.0.0+backends.split`. The backend wheels pin that candidate core
exactly. Select publishable versions and verify compatible ranges before
publication. The public upgrade policy remains a release decision.

## Installed artifacts

Built the core and each backend as a source distribution and rebuilt the
wheel from the source distribution. Tested core alone, each backend
individually, and all backends together in clean CPython 3.12 environments.
The resolver used wheel artifacts and released transitive dependencies.
Dependency consistency checks passed. Core imported its runtime and compiled
source without importing Qt, Tk, DearPyGui, or AppKit. Selecting an installed
backend loaded only its own toolkit when its native facade was used.
Legacy module imports resolved to the canonical backend modules.

Core reported the package to install when a backend was absent. The Tk host
reported missing Tcl/Tk with a simulated missing standard-library extension.
AppKit displayed a real native window in its isolated install. Simulated
unsupported-platform and absent-Cocoa imports returned the documented
activation diagnostics.

## Cutover rehearsal

A local staged wheel directory exposed the bundled core first, then the
matching split provider wheels one at a time. After each interrupted
provider-first stage, verified artifact hashes, confirmed the existing
bundled Qt install still worked, and confirmed the newly staged provider was
unresolvable without its matching core. After adding the split core,
upgrading core alone issued an actionable diagnostic for default Qt and
legacy imports. Installing the tested Qt/core pair restored both. A clean
environment could still install the pinned bundled fallback.

Core and Qt wheel paths were disjoint. The upgraded installation no longer
resolved legacy generated Qt groups as bundled implementations. The core
build also rejects unexpected generated directories left by old build caches.
Use a clean build or build the source distribution and rebuild its wheel.

## Regression and measurements

Passed on macOS arm64 and CPython 3.12.12. The Qt and DearPyGui regression
environments used PySide6 6.10.2 and DearPyGui 2.2.

| Suite | Passed | Skipped |
| --- | ---: | ---: |
| Core, including integration tests | 1,104 | 6 |
| Qt 6 | 30 | 0 |
| Tk | 15 | 0 |
| DearPyGui | 36 | 14 |
| AppKit, including A1 Grip fixtures | 52 | 1 |
| Grip Py Demo | 22 | 0 |

The core suite includes the stale-catalog packaging check. Native toolkit
enumeration showed a long import pause in both the archived baseline and the
split regression run. The core suite completed with the longer runtime.

The archived bundled core wheel was 753 KiB. The split core was 286 KiB
before toolkit dependencies, which are now selected separately.
Using the [Qt profiling probe](QtStartupProfile.md) with the same Qt version
and warmed Lifecycle caches, median first paint was 437 ms bundled and
436 ms split across three measured processes each. This sample shows similar
startup for an application that uses Qt.

The Grip Py Demo now imports Qt directly from its backend package. In a
clean demo environment on Python 3.12, the installed console entry point
mounted and exited on a Qt timer. Python 3.15 can fail in the existing
compiler import loader before reaching Qt due to an importlib callback
signature mismatch. That loader is outside the package split.

AppKit measurements, tested behavior, and the remaining manual IME check are
recorded in its repository at `dev-docs/AppKitSplitCandidate.md`. Public
publication, release-index promotion, and platform release acceptance remain
separate from the local rehearsal.
