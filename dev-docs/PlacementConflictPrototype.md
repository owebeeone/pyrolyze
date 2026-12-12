# Placement conflict prototype

**12 December 2026. Prototype evidence only.** The operator requested
a simpler diagnostic decision, then an experiment and a conditional
Direct extension. Both [design reviewers](PlacementConflictDesign-ReviewCheckpoint.md)
approved the revised amendment. Their verdicts cover the design only.
The last [implementation review](TransactionalDescendantRecovery-ReviewCheckpoint.md)
remains open pending independent verification.

## What changed

The [validator](../src/pyrolyze/runtime/authored_mounts.py) retains the
key and elements for the first error it will show. All conflicting keys
still protect the layout. [Direct](../src/pyrolyze/runtime/direct.py)
uses the reported key to name writers in a failed recovery group.
An action connected through a second writer stays in the atomic group
without being blamed for a menu collision.

[Transactional completion](../src/pyrolyze/runtime/context_state_lcm/render_completion.py)
captures ownership before rollback when a waiter also ran. The
[scheduler](../src/pyrolyze/runtime/context_state_lcm/render_context.py)
checks actual error delivery within the admitted retry. It settles
remaining disputes in one place using weak writer references, their
admitted revisions and the host and attachment keys. A parent can
trigger a retry without acquiring ownership of a child's error.

This simplifies one decision. It reduces the main drain from 318 to
302 lines and removes separate fresh and carried retry decisions. The
runtime as a whole grows by 57 lines, including the new waiter check.
There is no second scheduler. Further extraction should depend on
demonstrated duplication. No backend, compiler, Grip, benchmark fixture
or public interface was changed.

## Correctness evidence

- The [two reported regressions](../tests/test_authored_rejection_groups.py)
  failed in all 24 posted variants on baseline. Both cases pass on the
  prototype. The [Direct diagnostic](../tests/test_authored_mount_recovery_roles.py)
  failed in both orders before narrowing writer names and passed afterwards.
- All 96 entries in the [original replay table](PlacementRecoveryAlternatives.md)
  matched expectations after repair, including 48 previously missing
  status diagnostics. A temporary harness replayed the baseline Qt fixture
  with posted events and synchronous reconciliation. It compared effects,
  central content, status name and errors through menu repair. Counts of
  boundary entries, drain calls, recovery entries and local attempts
  matched the baseline in every row. Counts are separate from timings.
- [Mechanics tests](../tests/test_placement_diagnostics.py) cover overlapping
  staged roots, retirement, revision replacement, repeated retries and
  same-key reports from unrelated groups. In a separate offscreen Qt
  probe, a wrapper freed menu and woke a component adding menu and status.
  Another child replaced status. With validation blocked, changing just
  the wrapper preserved the outstanding status error. Changing the waiter
  retired that old error. Both orders and both drains agreed in eight runs.

### Separate follow-up

In that last probe the unrelated failed route also repeated on the
baseline and prototype. To reproduce, start from the non-nested persistent
blocked retry, make the wrapper withdraw menu, let the waiting menu
writer also supply status, and direct the unrelated missing `third-slot`
request to the panel. The same missing route appeared on each of two
attempts. The extra report can obscure the independent cause. Check the
admitted revisions before deciding whether cross-attempt deduplication
is warranted. This does not prevent testing the status dispute. No
route suppression change was made. The previous checkpoint's separate
tooltip, gate reversal and release findings keep their dispositions.


## Verification and measurements

Core baseline `6cc5f0e397f29509735fc304b8f65bd3a2acc45e` and prototype
`21f84917c4161ef61f93d743e51d03003089c0a4` use the same Qt, Tk, Grip
integration, Grip Python and lifecycle references as the
[previous measurements](AuthoredContainerMountRecoveryImplementation-Verification.md#scope-and-revisions).
These results isolate the incremental prototype. Earlier changes since
`27681d6` are outside this comparison.

The full offscreen run used disjoint pytest partitions and the referenced
source checkouts. It passed 2,336 core, 481 Qt, 79 Tk and 41 Grip tests.
Seven core tests and one Tk test skipped. One Tk case had an expected
failure. Discovery reported the Tix deprecation warning. Two additional
key and host checks were added to the focused mechanics rerun. All six
mechanics cases passed. The runtime was unchanged.

### Method

The [sample file](PlacementConflictPrototype-Samples.json) groups timings
by paired process. Python 3.12.12, PySide6 6.12.0, qasync 0.28.0 and
Edifice 5.0.1 ran with GC enabled and hash seed zero. Runs alternate
baseline and candidate order in fresh serial processes. The matrix
verified the core import from the selected snapshot and used the same
reference paths for both arms. Edifice provides a single reference run.

- Offscreen Qt Fusion used the 1,000-label and four-pane live Grip
  fixtures with the public `mount_root` entry point. Each process kept
  five plain mounts, one live mount and eight updates per case. First
  two edits were warmups. Checks include text, retained native identities,
  listener counts and subscription cleanup. Sparse updates affect one row.
- The authored sample changed a sibling tooltip, exchanged the panel's
  central label for status while a menu became central, exchanged back,
  rejected competing bars and recovered. Each sample includes three
  event drains. The checks require one error, retained central content
  on rejection and a live window with the same independent action.
  Each process kept 22 rounds after three warmups.
- [Visible Qt](../scripts/profile_qt_updates.py) used Cocoa, a 10 by 10
  grid and six repetitions. Visible entries are medians across process
  medians through repaint. Other entries pool samples. Each pair compares
  the same runtime against itself.

## Remaining review work

The two target diagnostics pass locally. Independent reviewers have yet
to verify the implementation. Six earlier items from the
[release review](TransactionalMountRecovery-ReviewCheckpoint.md)
still need the [recorded counterexamples](AuthoredContainerMountRecoveryImplementation-RemPlan-3.md)
checked against a candidate revision. These are historical dispositions,
not a claim of six fresh reproductions.

| Scope | Finding | What remains to verify |
| --- | --- | --- |
| Direct | Code P2-9 | Queued descendants behind unchanged helpers participate in the exchange. |
| Direct | Code P2-11 | Two failing caller bodies both report their missing destinations. |
| Direct | State P2-25 | A later valid exchange survives an unrelated failure. |
| Direct | State P2-27 | No repeated errors or rejected effects appear on an extra drain. |
| Both | Code P2-10 | Retained grid moves protect old and new positions and leave other rows available. |
| Both | State P2-28 | Context-dependent placements block the actual competitor while letting the independent menu through. |

### Results for the prototype commit

The largest increase across three matched pairs was 2.16% in Direct
and 1.36% in Transactional. Neither reached its investigation threshold.
The ordinary bulk changes were under 0.1 ms in Direct. Short operations
show process variation, so percentage improvements alone provide little
evidence of a speedup. These figures apply only to the prototype commit.

| Workload | Direct (ms) | Transactional (ms) | Edifice (ms) |
| --- | ---: | ---: | ---: |
| plain mount | 48.8040 → 48.7693 (-0.1%, 3 pairs) | 623.1958 → 620.7170 (-0.4%, 3 pairs) | 45.9192 |
| plain one | 0.0540 → 0.0552 (+2.2%, 3 pairs) | 4.5968 → 4.6333 (+0.8%, 3 pairs) | 0.1585 |
| plain all | 24.2306 → 24.3177 (+0.4%, 3 pairs) | 465.7585 → 471.1597 (+1.2%, 3 pairs) | 13.5689 |
| live mount | 110.4950 → 110.7885 (+0.3%, 3 pairs) | 1134.9654 → 1150.3731 (+1.4%, 3 pairs) | 94.4127 |
| local grip | 0.0699 → 0.0677 (-3.1%, 3 pairs) | 5.3475 → 5.2964 (-1.0%, 3 pairs) | 0.0925 |
| local state | 0.0493 → 0.0484 (-1.8%, 3 pairs) | 4.9903 → 4.9199 (-1.4%, 3 pairs) | 0.0779 |
| shared grip | 30.5735 → 30.6108 (+0.1%, 3 pairs) | 744.6810 → 733.8093 (-1.5%, 3 pairs) | 16.7310 |
| property | 0.1132 → 0.0930 (-17.8%, 3 pairs) | 0.4397 → 0.4435 (+0.9%, 3 pairs) | – |
| exchange | 0.3368 → 0.3010 (-10.6%, 3 pairs) | 1.0585 → 1.0694 (+1.0%, 3 pairs) | – |
| back | 0.3875 → 0.2926 (-24.5%, 3 pairs) | 1.1106 → 1.1151 (+0.4%, 3 pairs) | – |
| reject | 0.2395 → 0.2246 (-6.2%, 3 pairs) | 1.7808 → 1.7890 (+0.5%, 3 pairs) | – |
| recover | 0.1952 → 0.1910 (-2.2%, 3 pairs) | 0.5404 → 0.5436 (+0.6%, 3 pairs) | – |
| grip small | 9.1920 → 9.2320 (+0.4%, 3 pairs) | 12.2470 → 11.6710 (-4.7%, 3 pairs) | – |
| grip swap to form | 63.1910 → 63.1070 (-0.1%, 3 pairs) | 141.5320 → 141.4790 (-0.0%, 3 pairs) | – |
| grip swap to grid | 52.7140 → 52.7470 (+0.1%, 3 pairs) | 147.6280 → 142.6710 (-3.4%, 3 pairs) | – |
| grip values | 24.0200 → 23.9270 (-0.4%, 3 pairs) | 67.8990 → 66.4120 (-2.2%, 3 pairs) | – |
| state small | 8.2370 → 8.1910 (-0.6%, 3 pairs) | 11.4250 → 11.3030 (-1.1%, 3 pairs) | – |
| state swap to form | 61.6410 → 60.5750 (-1.7%, 3 pairs) | 140.0530 → 139.5210 (-0.4%, 3 pairs) | – |
| state swap to grid | 45.9180 → 45.9220 (+0.0%, 3 pairs) | 140.3900 → 138.4480 (-1.4%, 3 pairs) | – |
| state values | 15.4780 → 15.6050 (+0.8%, 3 pairs) | 78.6890 → 77.9390 (-1.0%, 3 pairs) | – |
