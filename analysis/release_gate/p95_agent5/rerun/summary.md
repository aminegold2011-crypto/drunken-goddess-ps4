# p95 final gate rerun (agent-4 helper)

- generated_utc: `2027-01-01T00:22:40Z`
- tool: `tools/ps4/release_gate/p95_final_gate_rerun_agent4.py` schema `dgps4.p95.final-gate-rerun.v1`
- candidate tree: head `d92963582b3be53ba3096a738db6a49c9b6a2121` branch `tmp/a5-p95-refreshed-a900566a` dirty `False`
- release_gate: returncode `2` status `BLOCKED` blockers `19` verdict_sha256 `8144164401d399e064ab399c5aa9229bc38c78e392703274f0ce382d9914c4d2`
- overall: `BLOCKED` release_ready `False` truthfulness_errors `0`

## Commands

| step | returncode | duration_s | stdout sha256 | stderr sha256 |
| --- | ---: | ---: | --- | --- |
| release_gate | 2 | 0.328 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| release_truth_gate | 3 | 16.813 | `a800eb76a1f76699fd734750647928a6114eeac9ea3657985ceb747c6d10154f` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| verify_p30_release_ref | 0 | 0.14 | `e104da25f8d043968d2eda8ed51326a4f0c19d49c57c3a086c86b83bccfc6da7` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| check_wave5_no_placeholders_strict | 0 | 0.453 | `8c13d70e9747a12bf67acb1ad0f405218fd2e7cce9dafdf936c248e37a83dadf` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| ctest | 0 | 24.984 | `e861a791f7de5c61a3adb444b4b4df51f1c7a2b47cdcedb6533e666a1ffbb49c` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |

## Components

| component | status | blockers |
| --- | --- | --- |
| evidence_integrity | PASS | 0 |
| host_build_tests | FAIL | 2 |
| release_artifacts | BLOCKED | 2 |
| parity_original | BLOCKED | 2 |
| no_placeholder | PASS | 0 |
| device_evaluator_machinery | PASS | 0 |
| signoff_truth | PASS | 0 |
| release_pipeline | PASS | 0 |
| p28_runtime | BLOCKED | 1 |
| p29_device_markers | FAIL | 1 |
| p30_release | BLOCKED | 3 |
| p31_hardware_attempt | PASS | 0 |
| p34_performance | FAIL | 1 |
| docs_claims | BLOCKED | 7 |

## 15 p85 blocker closure table

closed=1 remaining=14 unverified=0 verdict=`PRIOR_BLOCKERS_REMAIN`

| id | component | status | checks | prior blocker |
| --- | --- | --- | --- | --- |
| B01 | [release_artifacts] | REMAINING | component:release_artifacts=fail; new_artifact_evidence=unknown | [release_artifacts] published PKG v2 embeds p21 GNM-ON ELF 796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c (4,212,768 B) with zero p29 device-m |
| B02 | [release_artifacts] | REMAINING | console_12_pass=fail | [release_artifacts] 0/12 console hardware sign-off gates PASS (all PENDING; no PS4 console run) |
| B03 | [parity_original] | REMAINING | component:parity_original=fail; original_goldens_positive=pass | [parity_original] 0 original golden traces / 0 real original-vs-port screenshot pairs; only synthetic fixtures pass |
| B04 | [parity_original] | REMAINING | component:parity_original=fail; original_goldens_positive=pass; tools_parity_present=pass | [parity_original] p14 parity tool not merged into candidate tree; original game cache not present on this host |
| B05 | [no_placeholder] | CLOSED | component:no_placeholder=pass; live_placeholder_strict=pass | [no_placeholder] 44 blocker + 41 warning wave-5 placeholder/stub findings remain (85 total, 10/10 rules triggered) |
| B06 | [p28_runtime] | REMAINING | component:p28_runtime=fail; p28_report=pass | [p28_runtime] origin/agent-13/p28 @ 20ad5406c6 is WIP with no reports/tasks/p28.md |
| B07 | [p28_runtime] | REMAINING | component:p28_runtime=fail; p28_entry_wired=pass; entry_audit_evidence_pass=fail | [p28_runtime] ps4_entry.cpp on owner branch does not wire RuntimeEngine / real-flow host driver; entry audit remains 2/10 source (boot/gameplay/ui/story_event r |
| B08 | [p28_runtime] | REMAINING | component:p28_runtime=fail; p28_modules=pass | [p28_runtime] p28 recovered runtime modules (RuntimeStateTelemetry, bcs_runtime, scene3d, bcs_save) are on owner branch only and absent from the p85 candidate t |
| B09 | [p28_runtime] | REMAINING | component:p28_runtime=fail; p28_runtime_engine_files=pass; p28_runtime_entry_doc=pass; p28_real_flow_test=pass | [p28_runtime] no runtime_engine.* or docs/ps4/runtime_entry_v2.md on owner branch; agent-9 host test exists only on agent-9/help-p28 and is not integrated |
| B10 | [p30_release] | REMAINING | component:p30_release=fail; new_artifact_evidence=unknown | [p30_release] v2.1 repack with final p29+p28 runtime required (published PKG embeds p21 ELF 796913c1) |
| B11 | [p30_release] | REMAINING | p30_in_main=fail | [p30_release] agent-4/p30 @75e5882 unmerged into main 4d32e97 |
| B12 | [docs_claims] | REMAINING | console_12_pass=fail; component:docs_claims=fail | [docs_claims] 0/12 console gates PASS; 12 PENDING with no PS4 hardware evidence |
| B13 | [docs_claims] | REMAINING | component:docs_claims=fail; candidate_on_main=fail | [docs_claims] canonical docs/register reconciliation is branch-local; origin/main 4d32e97 (b4cdd43c + 2 fleet doc commits) retains stale wave-4 claims |
| B14 | [docs_claims] | REMAINING | component:docs_claims=fail; docs_dispositions_resolved=unknown | [docs_claims] 66-items dispositions: 37 partially addressed, 7 still open, 9 resolved on branch only, 6 hardware pending |
| B15 | [docs_claims] | REMAINING | component:parity_original=fail; original_goldens_positive=pass; component:no_placeholder=pass; live_placeholder_strict=pass | [docs_claims] wave-5 parity vs original and no-placeholder criteria unmet |

