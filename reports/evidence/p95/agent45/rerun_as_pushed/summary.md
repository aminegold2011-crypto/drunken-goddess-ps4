# p95 final gate rerun (agent-4 helper)

- generated_utc: `2027-01-01T01:34:35Z`
- tool: `tools/ps4/release_gate/p95_final_gate_rerun_agent4.py` schema `dgps4.p95.final-gate-rerun.v1`
- candidate tree: head `32c859307e01aa3fa059b20d18bb33a2e1507e58` branch `agent-45/help-p95` dirty `False`
- release_gate: returncode `2` status `BLOCKED` blockers `15` verdict_sha256 `d5b8e9bb35640c27c2b5604fa642673dd6bbc02276b85b817d7e042e7b3b7fa0`
- overall: `INCONSISTENT` release_ready `False` truthfulness_errors `4`

## Commands

| step | returncode | duration_s | stdout sha256 | stderr sha256 |
| --- | ---: | ---: | --- | --- |
| release_gate | 2 | 0.36 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| release_truth_gate | 3 | 19.031 | `cf19176155bd6e133dd245f1cc1ece60fee28cba9eb2494757ae92520bd275a1` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| verify_p30_release_ref | 0 | 0.141 | `e104da25f8d043968d2eda8ed51326a4f0c19d49c57c3a086c86b83bccfc6da7` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| check_wave5_no_placeholders_strict | 0 | 0.437 | `5d5830a79fd930af6646c74db9d6ab51c66843f5b74c20bffcf6ba947a5db6f1` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| ctest | 0 | 96.687 | `05510f8cff8b47eae94e5250e2d8cd5a28e05e157497daae20da5c65c5f06362` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |

## Components

| component | status | blockers |
| --- | --- | --- |
| evidence_integrity | PASS | 0 |
| host_build_tests | PASS | 0 |
| release_artifacts | BLOCKED | 2 |
| parity_original | BLOCKED | 2 |
| no_placeholder | FAIL | 1 |
| device_evaluator_machinery | PASS | 0 |
| signoff_truth | PASS | 0 |
| release_pipeline | PASS | 0 |
| p28_runtime | BLOCKED | 4 |
| p29_device_markers | PASS | 0 |
| p30_release | BLOCKED | 2 |
| p31_hardware_attempt | PASS | 0 |
| p34_performance | PASS | 0 |
| docs_claims | BLOCKED | 4 |

## 15 p85 blocker closure table

closed=0 remaining=15 unverified=0 verdict=`PRIOR_BLOCKERS_REMAIN`

| id | component | status | checks | prior blocker |
| --- | --- | --- | --- | --- |
| B01 | [release_artifacts] | REMAINING | component:release_artifacts=fail; new_artifact_evidence=fail | [release_artifacts] published PKG v2 embeds p21 GNM-ON ELF 796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c (4,212,768 B) with zero p29 device-m |
| B02 | [release_artifacts] | REMAINING | console_12_pass=fail | [release_artifacts] 0/12 console hardware sign-off gates PASS (all PENDING; no PS4 console run) |
| B03 | [parity_original] | REMAINING | component:parity_original=fail; original_goldens_positive=fail | [parity_original] 0 original golden traces / 0 real original-vs-port screenshot pairs; only synthetic fixtures pass |
| B04 | [parity_original] | REMAINING | component:parity_original=fail; original_goldens_positive=fail; tools_parity_present=pass | [parity_original] p14 parity tool not merged into candidate tree; original game cache not present on this host |
| B05 | [no_placeholder] | REMAINING | component:no_placeholder=fail; live_placeholder_strict=pass | [no_placeholder] 44 blocker + 41 warning wave-5 placeholder/stub findings remain (85 total, 10/10 rules triggered) |
| B06 | [p28_runtime] | REMAINING | component:p28_runtime=fail; p28_report=pass | [p28_runtime] origin/agent-13/p28 @ 20ad5406c6 is WIP with no reports/tasks/p28.md |
| B07 | [p28_runtime] | REMAINING | component:p28_runtime=fail; p28_entry_wired=pass; entry_audit_evidence_pass=fail | [p28_runtime] ps4_entry.cpp on owner branch does not wire RuntimeEngine / real-flow host driver; entry audit remains 2/10 source (boot/gameplay/ui/story_event r |
| B08 | [p28_runtime] | REMAINING | component:p28_runtime=fail; p28_modules=pass | [p28_runtime] p28 recovered runtime modules (RuntimeStateTelemetry, bcs_runtime, scene3d, bcs_save) are on owner branch only and absent from the p85 candidate t |
| B09 | [p28_runtime] | REMAINING | component:p28_runtime=fail; p28_runtime_engine_files=pass; p28_runtime_entry_doc=pass; p28_real_flow_test=pass | [p28_runtime] no runtime_engine.* or docs/ps4/runtime_entry_v2.md on owner branch; agent-9 host test exists only on agent-9/help-p28 and is not integrated |
| B10 | [p30_release] | REMAINING | component:p30_release=fail; new_artifact_evidence=fail | [p30_release] v2.1 repack with final p29+p28 runtime required (published PKG embeds p21 ELF 796913c1) |
| B11 | [p30_release] | REMAINING | p30_in_main=fail | [p30_release] agent-4/p30 @75e5882 unmerged into main 4d32e97 |
| B12 | [docs_claims] | REMAINING | console_12_pass=fail; component:docs_claims=fail | [docs_claims] 0/12 console gates PASS; 12 PENDING with no PS4 hardware evidence |
| B13 | [docs_claims] | REMAINING | component:docs_claims=fail; candidate_on_main=fail | [docs_claims] canonical docs/register reconciliation is branch-local; origin/main 4d32e97 (b4cdd43c + 2 fleet doc commits) retains stale wave-4 claims |
| B14 | [docs_claims] | REMAINING | component:docs_claims=fail; docs_dispositions_resolved=fail | [docs_claims] 66-items dispositions: 37 partially addressed, 7 still open, 9 resolved on branch only, 6 hardware pending |
| B15 | [docs_claims] | REMAINING | component:parity_original=fail; original_goldens_positive=fail; component:no_placeholder=fail; live_placeholder_strict=pass | [docs_claims] wave-5 parity vs original and no-placeholder criteria unmet |

## Truthfulness errors

- STALE host_build_tests evidence: components.json claims ctest_total=144 but live ctest on candidate ran 198 test(s) (regenerate analysis/release_gate/final evidence for this candidate)
- STALE host_build_tests evidence: components.json claims ctest_passed=144 but live ctest passed 198/198
- STALE evidence file host_build_ctest.json: tests_total=144 != live ctest total=198 on candidate tree
- STALE evidence file host_build_ctest.json: tests_passed=144 != live ctest passed=198

## Advisories

- live strict placeholder scan now passes (rc=0, 0 findings) but components.json still marks no_placeholder FAIL

