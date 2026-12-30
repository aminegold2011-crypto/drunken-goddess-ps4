# p95 blocker closure audit (agent-27)

- Baseline: `origin/agent-2/p85` verdict sha256 `9f076ad3a822903d66f10d79409eb9bcdb1db0835186f7c74394562c7f3535da` (15 blockers)
- Candidate: head `f32138b4f01e1ce838db38ff289ba395c95d1103` tree `ace4dd5c549fd24d627f152de90e747cceb964a5` dirty=False
- Fresh release_gate exit `2` status `BLOCKED` blockers `15`
- Placeholder strict scan: exit `1` summary `{'status': 'FAIL', 'blockers': 44, 'warnings': 41, 'findings': 85, 'rules_triggered': 10, 'rules_total': 10, 'files_scanned': 213}`
- Closure: **0 CLOSED / 2 PARTIAL / 13 OPEN** (15 not closed)
- Recommended verdict: **BLOCKED** (RELEASE_READY permitted=false)

| # | Component | Status | Evidence / note | Baseline blocker |
| --- | --- | --- | --- | --- |
| B01 | `release_artifacts` | OPEN | no published v2.1 PKG with final runtime proof | published PKG v2 embeds p21 GNM-ON ELF 796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c (4,212,768 B) with zero p29 device-marker emitters and no p28 runtime: v2.1 repack required |
| B02 | `release_artifacts` | OPEN | 0/12 console gates PASS; all PENDING/no verified PS4 run dir | 0/12 console hardware sign-off gates PASS (all PENDING; no PS4 console run) |
| B03 | `parity_original` | OPEN | 0 source=original goldens / no port-vs-original parity report in candidate tree | 0 original golden traces / 0 real original-vs-port screenshot pairs; only synthetic fixtures pass |
| B04 | `parity_original` | OPEN | p14 tool present=False; original cache present=True on audit host | p14 parity tool not merged into candidate tree; original game cache not present on this host |
| B05 | `no_placeholder` | OPEN | strict scan exit=1 blockers=44 warnings=41 findings=85 rules=10/10 (baseline 44/41/85 10/10) | 44 blocker + 41 warning wave-5 placeholder/stub findings remain (85 total, 10/10 rules triggered) |
| B06 | `p28_runtime` | PARTIAL | candidate p28 report=False; upstream p28 report=True | origin/agent-13/p28 @ 20ad5406c6 is WIP with no reports/tasks/p28.md |
| B07 | `p28_runtime` | PARTIAL | entry wiring incomplete | ps4_entry.cpp on owner branch does not wire RuntimeEngine / real-flow host driver; entry audit remains 2/10 source (boot/gameplay/ui/story_event real-flow symbols missing) |
| B08 | `p28_runtime` | OPEN | 0/4 modules present in candidate: {'RuntimeStateTelemetry': False, 'bcs_runtime': False, 'bcs_save': False, 'runtime_engine': False, 'scene3d': False} | p28 recovered runtime modules (RuntimeStateTelemetry, bcs_runtime, scene3d, bcs_save) are on owner branch only and absent from the p85 candidate tree |
| B09 | `p28_runtime` | OPEN | runtime_engine=False docs=False host_tests=[] | no runtime_engine.* or docs/ps4/runtime_entry_v2.md on owner branch; agent-9 host test exists only on agent-9/help-p28 and is not integrated |
| B10 | `p30_release` | OPEN | no published v2.1 PKG with final runtime proof | v2.1 repack with final p29+p28 runtime required (published PKG embeds p21 ELF 796913c1) |
| B11 | `p30_release` | OPEN | main=f585f5dc9a8c41484d01be2769638dcebfec9efd p30_ancestor_of_main=False main_has_p30_report=False | agent-4/p30 @75e5882 unmerged into main 4d32e97 |
| B12 | `docs_claims` | OPEN | 0/12 console gates PASS; all PENDING/no verified PS4 run dir | 0/12 console gates PASS; 12 PENDING with no PS4 hardware evidence |
| B13 | `docs_claims` | OPEN | p94 report candidate=False main=f585f5dc9a8c41484d01be2769638dcebfec9efd main_has_p94=False main_cleanroom_docs=['docs/ps4/release_signoff.md', 'docs/ps4/real_port_plan.md', 'docs/ps4/packaging.md'] | canonical docs/register reconciliation is branch-local; origin/main 4d32e97 (b4cdd43c + 2 fleet doc commits) retains stale wave-4 claims |
| B14 | `docs_claims` | OPEN | dispositions={'hardware_pending': 6, 'partially_addressed_on_branch': 37, 'resolved_on_branch': 9, 'still_open': 7, 'verified_documented_limitation': 7}; baseline={'still_open': 7, 'partially_addressed_on_branch': 37, 'resolved_on_branch': 9, 'hardware_pending': 6, 'verified_documented_limitation': 7}; p94 report=False | 66-items dispositions: 37 partially addressed, 7 still open, 9 resolved on branch only, 6 hardware pending |
| B15 | `docs_claims` | OPEN | parity_closed=False; no_placeholder_closed=False | wave-5 parity vs original and no-placeholder criteria unmet |

