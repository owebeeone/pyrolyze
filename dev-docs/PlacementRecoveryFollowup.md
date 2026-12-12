# Placement recovery follow-up

**Implementation review brief, 12 December 2026.** The operator requested
fixes and review of the six [older release findings](AuthoredContainerMountRecoveryImplementation-RemPlan-3.md)
and verification of the [conflict reporting prototype](PlacementConflictPrototype.md).
Review the combined core change from `6cc5f0e397f29509735fc304b8f65bd3a2acc45e`,
including its tests, under the [requirements](AuthoredContainerMountRequirements.md),
[recovery design](AuthoredContainerMountRecoveryDesign.md) and
[diagnostic amendment](PlacementConflictDesign.md).
Qt, Tk, Grip, compiler and performance tools remain references. Preserve
the opt-in empty-root rule, the existing mid-render notification contract
and the narrow equivalent-advertisement deferral. This package changes
neither the public API nor native capacity policy.

## Cases to challenge

| Prior finding | Required check |
| --- | --- |
| Code P2-31 and State P2-50 | Preserve the outstanding status failure through a center error and through a successful parent revision. Check both orders and both delivery paths against the 96-case table. |
| Design Safety P2-1 | Keep a newly awakened writer distinct from the component that freed capacity. Changing the writer and changing the releaser must have different consequences. |
| Code P2-9 | Traverse a retained intermediate to include pending work in the same native host. Preserve both originals on failure. Deliver a valid successor and its effects once. |
| State P2-25 and P2-27 | Include an independent invalid menu beside the exchange. Maintain retry membership after final group validation. Report each error once and leave an unchanged rejected batch at rest. |
| Code P2-10 | Account for both keyed positions of an adjacent retained directive. With a failing call at row two, row one conflicts and row three remains available. |
| State P2-28 | Change an override consumed by an adjacent helper on either side of the failure. Preserve the independent menu while excluding the competing status and effect. |
| Code P2-11 | Reverse two retained calls with new invalid caller content. Deliver both errors, then one each on isolated attempts. Recover on a valid update. |

Keep queued independent children distinct from owner-driven placement
changes. Check for partial writes, revived unrelated failures, duplicate
body execution, dropped revisions and work on the ordinary property
path. Prior separate follow-ups retain their dispositions unless evidence
links them to the requested cases.

## Implementation and reproduction

The first run on `21f8491` with the new tests failed 26 of 64 cases.
In Direct Mode a retained helper now contributes its queued descendants
at their original positions. Final capacity failures stay linked to the
accepted host. A changed caller body remains visible when a different
call fails first. Both modes include the accepted and proposed grid
positions and provider-driven output in the failed placement's footprint.

Transactional Mode revisits subscribed paths under changed overrides
only when a host provides a planner. Candidate reads share the existing
transaction. Discarding the candidate rolls back local invalidations,
leaving ordinary store revisions intact. Publication uses the existing
read receipt to avoid scheduling the same value twice.

With the matching Qt backend on the import path and the offscreen
platform selected, run the focused cases from the member root.

```sh
python -m pytest -q tests/test_authored_mount_revisions.py \
  tests/test_authored_placement_plan.py tests/test_authored_rejection_groups.py \
  -k 'exchange_through or exchange_alongside or changed_caller_bodies or provider_driven or proposed_grid_selector'
python -m pytest -q tests/test_authored_container_mounts.py -k missing_planner
```

The 64 cases passed locally. The added provider recovery assertions also
passed in all 16 permutations. The first full run exposed a compatibility
regression when looking up a missing planner installed a default entry.
Checking presence without reading the entry restored all eight planner
compatibility tests.
