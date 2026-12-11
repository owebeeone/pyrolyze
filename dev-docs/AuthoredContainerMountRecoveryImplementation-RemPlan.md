# Authored recovery implementation corrections

Both independent reviews found the same four additional cases at
`600d2778d79b695cf9b952e88173f14f969207c9`. Each original round-seven
reproduction and the design successor example passed. The new failures
concern incomplete placement capture and grouping retries by scheduler
batch. State identifies the latter as a new architectural cause. The
approved [amendment](AuthoredContainerMountRecoveryDesign.md) explicitly
covers both. The correction stays in core, tests and developer records.

| Code | State | Correction | Closure test |
| --- | --- | --- | --- |
| P2-1 | P2-18 | Include the covering Direct owner when a queued child corrects a rejected exchange. | Move left state and panel into the app. In both setter orders expect one rejection then a valid exchange, or two rejected proposals with no effects. |
| P2-2 | P2-19 | Include the failing owner's adjacent contributions and displaced attachments. | Add central or status before an invalid panel. Withhold the matching competitor and allow an independent menu. |
| P2-3 | P2-20 | Collect separate Transactional route failures and exclude all competing placements. | Queue disjoint invalid panels and a third competitor in both orders. Report each failed proposal once and withhold the competitor's effect. |
| P2-4 | P2-21 | Group retries by affected attachment instances. | Correct just one of two disjoint failed panels during preparation. Deliver the correction without another error for the unchanged panel. |

Recheck the combined patch in both modes and rerun the original failures
and performance comparisons against the same pre-amendment baseline.
Keep the operator's existing deferral for equivalent advertisements.
