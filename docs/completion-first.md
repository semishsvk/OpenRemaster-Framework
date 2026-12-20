# Completion First — owner-approved portfolio planning, 2026-12-20

This narrowly supersedes non-Azrael **planning** weights. It complements Game First, not a second scheduler or execution authority.

| Pool | Priority | Target non-Azrael time share |
|---|---|---:|
| OpenKyrandia1 (edition K1-EN-DOS-CD subject to owner source reconciliation) | P1 | 50% |
| OpenZork (Nemesis scope only) | P2 | 25% |
| OpenCadaver | P3 | 15% |
| OpenROTH and remaining non-closed research/QA | P4 shared pool | 10% |

Framework dependency-critical work remains P0. Azrael and AzraelSequel retain their separate scope; both game lines remain paused. Ultima Underworld 1/2 and Fallout 1/2 remain closed per earlier owner scope decisions; no admission is implied by legacy catalog entries. Other Kyrandia and Zork editions are separate scopes. The pool percentages are planning time targets, not hardware reservations.

## Integration boundary

`portfolio/completion-first.json` is the approved planning configuration. The existing `planning_report(..., completion_policy=policy)` includes a non-executable `completion_first` projection, with separate planning eligibility, portfolio disposition and unknown gameplay milestone. Existing callers without the explicit policy remain unchanged; this is not live Forge/Conductor adoption. The policy rejects changed pause, production, allocation and scope guards. No runtime, job, lease, selection, queue, worker pin, release, or original media is changed.

Promotion requires independently verified, project/edition/source-bound evidence for each milestone; technical test counts or a historical checkpoint alone do not satisfy gameplay or final acceptance. The existing ORION PKS and Conductor/Governor/Forge W06 remain canonical. No automatic retry of HOLD, no new writer, no new scheduler. Native rollout needs separate owner reconciliation, tested integration and explicit activation. Production HOLD remains unchanged.

## Next review

Check the authorized local project evidence and current authoritative selection, source/owner/lease/capacity, then reconcile the exact next bounded milestone. No new game tests or builds during the owner pause. Do not select by file mtime or rank alone.
