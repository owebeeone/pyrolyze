# Recovery findings for operator disposition

All seven findings against `3f14832` remain open. These are proposed closure
checks for a follow-up design decision. No third correction has been applied.
See the [Code](AuthoredContainerMountRecoveryImplementation-ReviewCode-3.md)
and [State](AuthoredContainerMountRecoveryImplementation-ReviewState-3.md)
reports for exact reproductions. Use both setter orders and both modes as
controls, then drain pending work again to detect late effects.

| Finding | Proposed disposition | Closure test |
| --- | --- | --- |
| Code P2-9 | Include queued descendants through unchanged intermediate calls. | Insert a clean helper in the wrapper exchange. Keep both originals when the successor is invalid or absent and deliver a valid exchange once. |
| Code P2-10 | Record both the old and proposed grid positions for retained adjacent directives. | Move the adjacent label from row zero to one while row two fails. Exclude a row-one competitor and allow row three in either emission order. |
| Code P2-11 | Include changed caller bodies in failure collection even with unchanged helper arguments. | Reverse the two failing blocks. Report both missing slots once, then check a single failure and successful reset. |
| State P2-25 | Link Direct's final capacity rejection to the covered retry. | Combine the initially empty right side, failing third menu and corrected exchange. Expect one missing route and one capacity error, latest central, accepted status and effects [0,1] and [0,2]. |
| State P2-26 | Retain every Transactional writer when ancestor and child share a role. | Repeat the corrected exchange with nested writers. Require the same final widgets and effects as P2-25 and no rejected status effect. |
| State P2-27 | Mark covered revisions consumed while preserving later work. | Suppress the correction in P2-25. Each diagnostic appears once and the original widgets and effects survive another drain. |
| State P2-28 | Attribute context-driven adjacent output to the enclosing change. | Read the override inside the retained helper in both positions. Exclude the competing status and effect while delivering the independent menu. |
