# P13-D blocker closure vs original - audit matrix

Generated: 2027-01-01T03:12:38Z

- Release posture: **BLOCKED / NOT RELEASE_READY**
- Closure vs original: **NOT_BACKED_BY_ORIGINAL_COMPARISON**
- Original parity: **ORIGINAL_PARITY_GAP** - Port dg_runtime replays vs real original goldens: 2 port replays (60 records, 60 records), 3 source=original goldens; exact-profile diffs 0/6 pass, runtime-profile diffs 0/6 pass, semantic matches 0/6, port screenshots 0 vs original 66. Original screens absent from port replays: ['bar_round', 'cutscene', 'load', 'menu', 'pause', 'result', 'search', 'settings'].
- Checks: 30/30 passed; failed=[]

## Prior p85 blockers (B01-B15)

| ID | Component | Status at candidate | agent-17 claim | Original comparison backed | Closure type |
| --- | --- | --- | --- | --- | --- |
| P85-B01 | release_artifacts | PARTIAL | CLOSED | PARTIAL_MEDIA_PROVENANCE_ONLY | packaging/artifact |
| P85-B02 | release_artifacts | OPEN | OPEN | NONE | hardware-evidence |
| P85-B03 | parity_original | PARTIAL | PARTIAL | PARTIAL_ORIGINAL_CAPTURE_CORPUS_NO_PORT_MATCH | parity-evidence-attempt |
| P85-B04 | parity_original | CLOSED | CLOSED | NONE | tooling/enabler |
| P85-B05 | no_placeholder | CLOSED | CLOSED | NONE | scan/gate |
| P85-B06 | p28_runtime | CLOSED | CLOSED | NONE | administrative/report+tree |
| P85-B07 | p28_runtime | PARTIAL | PARTIAL | NONE | source-wiring/gate |
| P85-B08 | p28_runtime | CLOSED | CLOSED | NONE | tree-presence |
| P85-B09 | p28_runtime | CLOSED | CLOSED | NONE | tree-presence+host-tests |
| P85-B10 | p30_release | PARTIAL | PARTIAL | PARTIAL_MEDIA_PROVENANCE_ONLY | packaging/artifact |
| P85-B11 | p30_release | PARTIAL | PARTIAL | NONE | tooling/packaging |
| P85-B12 | docs_claims | OPEN | OPEN | NONE | hardware-evidence |
| P85-B13 | docs_claims | PARTIAL | PARTIAL | NONE | docs-reconciliation |
| P85-B14 | docs_claims | PARTIAL | PARTIAL | NONE | docs-reconciliation |
| P85-B15 | docs_claims | PARTIAL | PARTIAL | FAILED_ORIGINAL_PARITY_DEMONSTRATED | parity-evidence-attempt |

## p95 refreshed release gate components

| Component | Status | Original comparison backed | Blockers |
| --- | --- | --- | --- |
| evidence_integrity | PASS | NONE (hash integrity only) | 0 |
| host_build_tests | FAIL | NONE (build/pytest/validate_repo engineering gate) | 2 |
| release_artifacts | BLOCKED | NONE (artifact/console gate; media provenance is not runtime parity) | 2 |
| parity_original | BLOCKED | ATTEMPTED_AND_BLOCKED (real original comparison fails with ORIGINAL_PARITY_GAP) | 2 |
| no_placeholder | PASS | NONE (static scan; misses OPENH264=OFF null decode hook) | 0 |
| device_evaluator_machinery | PASS | NONE (evaluator selftests/machinery) | 0 |
| signoff_truth | PASS | NONE (truthfulness/pending-state check) | 0 |
| release_pipeline | PASS | NONE (host packaging preflight) | 0 |
| p28_runtime | BLOCKED | NONE (console entry token/source audit) | 1 |
| p29_device_markers | FAIL | NONE (doc/marker hygiene) | 1 |
| p30_release | BLOCKED | NONE (release artifact/console gate) | 3 |
| p31_hardware_attempt | FAIL | NONE (added-test timeout; console PENDING) | 1 |
| p34_performance | FAIL | NONE (p34 evidence source-hash mismatch; console metrics PENDING) | 1 |
| docs_claims | BLOCKED | NONE (docs reconciliation + parity-criterion blocker) | 6 |

## Mismatches / bugs

- **M1 (HIGH) p95 refresh ran parity gate with the test binary dg_runtime_app_tests.exe instead of dg_runtime.exe**
  - Evidence: refresh_run_agent4.json parity_gate step argv --host-binary ...\p95_build_a2\bin\dg_runtime_app_tests.exe rc=1; parity_gate_agent4.json host_smoke={'error':'dg_runtime did not write the requested trace file','ticks':24}. Negative-control rerun with build-host\bin\dg_runtime_app_tests.exe reproduces exact error/rc=1. With freshly built dg_runtime.exe (sha256 42d75e571851d35ee5203bd1ee1348d4ecfb721d98ebe19c34dbf7041dfbf42a) the gate exits 0 PASS twice: host-smoke PASS ticks=24 records=41 sha256=dd7b82dbc982e3cdc775896b5d1a6b2750782122061dd6e9ce145c1924d5575d deterministic=True.
  - Fix: Refresh command must pass the dg_runtime executable (not the test executable); release_gate parity_original remains BLOCKED by the second blocker (ORIGINAL_PARITY_GAP).
- **M2 (HIGH) Top-level analysis/release_gate/final_verdict.json on p95 tip is stale p85 verdict; p95 report claims it was refreshed and promises an absent gate-results section**
  - Evidence: final_verdict.json sha256 8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304, schema dgps4.p85.release-gate-verdict.v1, generated 2026-12-30T15:41:38Z, tree head df88f5dd/branch agent-2/p85, 15 blockers; refreshed components.json generated 2027-01-01T01:17:33Z on tree 4bf6eace/agent-2/p95 has 13 components and 19 blockers; live gate rerun on 2c594d42 gives BLOCKED 19 blockers (14 components: 5 PASS/4 FAIL/5 BLOCKED). reports/tasks/p95.md has headings Summary/Findings/Changes/Verification/Handoff/Next steps only and no gate-results section.
  - Fix: Replace final_verdict.json with the live rerun output for the actual tip (my rerun evidence sha256 recorded in evidence/rerun_release_gate.json), append exact commands/exit codes/19-blocker table to p95.md, update release_signoff links.
- **M3 (HIGH) p95 owner tip carries stale p93 artifact evidence (withdrawn ELF be81fbd2 / split 50899a05) while canonical evidence lives only on p93 final**
  - Evidence: origin/agent-2/p95 @ 2c594d42: reports/evidence/p93/verify_p30_release_v21_artifact.json sha256 727998171806058635907e0085917931d0a7a7d551c8050ab786e44fa77b403b (contains be81fbd2 x5, 50899a05 x22, no c1d9a22a/a1b86d9f); final_elf_build_info.json pins ELF be81fbd2 (8,424,520 B); release_metadata/build-info.txt & release-manifest.json & SHA256SUMS.txt pin 50899a05/be81fbd2. origin/agent-51/p93 @ d8d0a25f: verify_p30_release_v21_artifact.json sha256 624cb67f8d2c..., counts 160/160 PASS, canonical c1d9a22a/a1b86d9f; release_metadata/build-info.txt sha256 2f973fc0...; reports/tasks/p93.md present.
  - Fix: Merge p93 final d8d0a25f (or re-commit canonical metadata) on the owner candidate before claiming a final candidate; re-run release_gate and artifact verification on that merged tree.
- **M4 (HIGH) Strict no-placeholder PASS misses the real OPENH264=OFF null decode hook in the canonical ELF**
  - Evidence: check_wave5_no_placeholders.py --strict rc=0 PASS (0 findings, 292 files) and W5-VIDEO-DECODE-STUB-FALLBACK patterns are only ps4-decode-hook-stub / Ps4DecodeHookStub / ps4-decode-hook-unavailable; source src/video/CMakeLists.txt defines option DG_VIDEO_ENABLE_OPENH264 default OFF; src/video/ps4_decode_hook.cpp returns 'DG_VIDEO_ENABLE_OPENH264=OFF: OpenH264 software decode hook not compiled in'; src/runtime/video_service.cpp error 'video preload failed: PS4 decode hook factory returned null'; p93 GAP-1 documents ELF a1b86d9f has WelsCreateDecoder tokens=0 and null hook error; p93 report states movie playback is not functional in the package (ON variant 8A3B199B not adopted).
  - Fix: Extend no-placeholder/readiness gate to check release CMake options and linked decode hook availability; either adopt a verified OPENH264=ON ELF or explicitly scope out PS4 video playback and record it as an open gap rather than scan-green.
- **M5 (HIGH) Two original-logic WARNs in p95_agent1 crossreview are real original-vs-port wiring gaps not tracked as gate blockers**
  - Evidence: Rerun of tools/gameplay/p95_agent1_original_crossreview.py rc=0 verdict PASS 14 PASS/2 WARN/0 FAIL. WARN code.level_advance_and_rule_change_cost_wiring: ctx.game_level_index writes in main_game_session.cpp=0 (stays 1; levels 2-5 reroll bases/skill tables/alcohol caps/level-5 modifiers unreachable; PayFamRuleChangeCost never called; counts check_level_advance=0, pay_fam_rule_change_cost=0). WARN code.reroll_cost_rule_multiplier_layer: handle_reroll stacks fam_session_spend_cost (MultiplyCostCoin) after native GetRerollCost; ctx.price_scale never written from active_fam_rule_id (stays 1.0), native writer of +0x39c not proven, nonexistent scale composition differs by intermediate floor.
  - Fix: Wire recovered level-advance and rule-change-cost APIs into main_game_session/playthrough per p87/scoring recovered call sites; prove native priceScale (+0x39c) composition from original exe or replace the layered multiply with the exact original order; add differential checks against original exe probes.
- **M6 (BLOCKER) Original-vs-port parity remains an explicit gap: 0/6 exact, 0/6 runtime, 0/6 semantic, 0 port screenshots vs 66 original shots**
  - Evidence: p89_port_compare.py rerun rc=0 output verdict ORIGINAL_PARITY_GAP, summary matches committed file: 2 port replays (60 records each), 3 source=original goldens (gate=false loaded-only), exact-profile diffs 0/6, runtime-profile 0/6, semantic 0/6, port screenshots 0 vs original 66 curated shots; port replays only screens boot/title/gameplay; summary render_backend='null', assets_status='none', audio_missing_assets=2; 8 original screens absent (bar_round, cutscene, load, menu, pause, result, search, settings); replay tick cap 1,000,000 truncates p02 (300,000 ms probe vs 3,532,767 ms original capture).
  - Fix: Add parity emitter/screenshot capture to dg_runtime using real render/audio backend, remove replay cap for p02, reach all original screens, and iterate diffs against original goldens; gate must treat originals as gateable references once emitter exists.
- **M7 (MEDIUM) Media provenance 85/85 is real but is not gameplay/video playback parity; canonical manifest is not on either release tip**
  - Evidence: compare_original_game.py (agent-17) rerun rc=0 AGENT17_ORIGINAL_COMPARE_PASS checks=21/21 originals=85 bytes=484012981 uniform720 in=85/85 out=85/85 pack_digest=a670e0887376326a; manifest used is origin/agent-12/help-p93 reports/evidence/p93/agent12/prepared_movies_manifest.uniform720.json (292,017 B sha256 370f53cf...). Both origin/agent-2/p95 and origin/agent-51/p93 track analysis/video/prepared_movies_manifest.json = 165,744 B sha256 1df0c144... (action policy). Outputs only checked for transcode invariants (1280x720 High@L4.0, frames/duration, pack digest), not decoded frames/audio vs original.
  - Fix: Commit 370f53cf as the tracked default manifest + build pin; add frame/audio decode parity checks (or console playback evidence) against original movies; keep input-provenance as a separate evidence line from parity.
- **M8 (MEDIUM) Fresh-build gate reruns differ from p95 refresh on two engineering checks (p28/p29/p34/p31 still failing truthfully)**
  - Evidence: Independent reruns on 2c594d42: clean Release build rc=0 658 steps, CTest 198/198 PASS; p34 Python suite 46/47 (FAIL test_source_hash_matches_current_source 80db1c7b vs 7179a4b9 in software_backend.cpp); verify_p29 rc=1 FAIL (PASS 5/FAIL 1: 3 stale doc lines release_signoff.md:57/78, runtime_constraints.md:10 + STALE-16 pending); parity gate with correct binary PASS; truth gate rc=3 12/12 PENDING 0 errors; strict placeholders PASS 0/292.
  - Fix: Fix stale p34 evidence source hash, stale p29 doc lines, p31 added-tests timeout, and validate_repo --quick failures; never report gate PASS without re-running on the exact tree and correct binaries.

## p93 residual gaps

- **GAP-1 (OPEN) Final ELF a1b86d9f built with DG_VIDEO_ENABLE_OPENH264=OFF (null decode hook)** - p93 report Residual gap #1 and closure ledger GAP-1 (agent-27): openh264_off_marker present, WelsCreateDecoder tokens=0, null decode hook error present; source src/video/CMakeLists.txt option default OFF, src/video/ps4_decode_hook.cpp renders off/unavailable, src/runtime/video_service.cpp reports 'PS4 decode hook factory returned null'. ON variant 8A3B199B (9,092,056 B) not embedded.
- **GAP-2 (OPEN) p16 post-closure delta 7fbce423 absent from canonical source 5ad3c14a** - closure ledger GAP-2: search_native_rules.{h,cpp} absent from canonical source; search_collection blob differs from agent-28/help-p16 b713d4ef (p16 delta commit 7fbce423 exists in repo, merges U10 overflow fix per exe 0x144e08170 and U11/U18/U19 search rules).
- **CR-4 / console gates (OPEN) Physical PS4 console boot/crash verification pending; 0/12 gates** - p93 closure ledger CR-4 OPEN with console_evidence=[]; release_truth_gate rerun rc=3 12/12 PENDING; release_gate 0/12 PASS.
- **GAP-4 (OPEN) Repo default movie manifest stale (1df0c144) on p95 and p93 tips** - analysis/video/prepared_movies_manifest.json on origin/agent-2/p95 and origin/agent-51/p93 is 165,744 B sha 1df0c144 (action policy); shipped canonical manifest 370f53cf (292,017 B, uniform720) exists only in package payload and on helper branch origin/agent-12/help-p93 (extracted and hashed for the original-compare rerun).
- **PROV-1 (OPEN) Artifact/tag provenance gap and stale p93 metadata on p95 owner tip** - Declared ELF source 5ad3c14a; tag ps4-fake-pkg-v2.1 = 35e15dee is not a descendant (merge-base a8fc9f2a; 1,512 paths differ; tag tree lacks tools/ps4/release_gate) per agent-12/agent-17/closure ledger. On origin/agent-2/p95 @ 2c594d42, reports/evidence/p93/{verify_p30_release_v21_artifact.json,final_elf_build_info.json,release_metadata/*} still pin withdrawn split artifact 50899a05 / bad ELF be81fbd2, not canonical c1d9a22a/a1b86d9f; canonical evidence is on origin/agent-51/p93 @ d8d0a25f.
- **HOST-ONLY (NOTE) p93 host runtime closure (50/50) and boot slice are host asset-load checks, not original-vs-port comparison** - agent-13 closure_a44.json: 50/50 checks PASS on extracted package uroot (18 UI screens, 126 story scripts, 85 movies, boot reaches title ticks=2482); negative control minus 3 boot pins fails 14/20 with AssetMissing Boot.umap. p95 owner boot-slice positive/negative similarly host-level. These verify crash-fix asset/pin structure in extracted package (cited evidence; not independently re-extracted by P13-D).

## Audit checks

- [PASS] `original_crossreview_rerun`: verdict=PASS counts={"fail": 0, "pass": 14, "total": 16, "warn": 2}
- [PASS] `original_exe_identity_in_crossreview`: size=151393064 sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082
- [PASS] `original_crossreview_matches_committed_counts`: committed=PASS/{"fail": 0, "pass": 14, "total": 16, "warn": 2} rerun=PASS/{"fail": 0, "pass": 14, "total": 16, "warn": 2}
- [PASS] `original_crossreview_two_warns_present`: WARN ids: code.level_advance_and_rule_change_cost_wiring, code.reroll_cost_rule_multiplier_layer
- [PASS] `original_compare_rerun_21_21`: verdict=PASS passed=21/21 bad=[]
- [PASS] `original_compare_85_originals_bytes`: count=85 bytes=484012981
- [PASS] `original_compare_uniform720_pin`: uniform720 manifest sha256 370f53cf... (292017 B) confirmed by rerun
- [PASS] `original_compare_inputs_outputs_85`: pack_digest=a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa
- [PASS] `p89_rerun_original_parity_gap`: Port dg_runtime replays vs real original goldens: 2 port replays (60 records, 60 records), 3 source=original goldens; exact-profile diffs 0/6 pass, runtime-profile diffs 0/6 pass, semantic matches 0/6, port screenshots 0 vs original 66. Original screens absent from port replays: ['bar_round', 'cutscene', 'load', 'menu', 'pause', 'result', 'search', 'settings'].
- [PASS] `p89_rerun_port_replays_null_backend_no_shots`: 2 replay traces 60 records each; screens boot/title/gameplay; render_backend=null; audio_missing_assets=2
- [PASS] `p89_rerun_missing_8_screens`: missing_port_screens=['bar_round', 'cutscene', 'load', 'menu', 'pause', 'result', 'search', 'settings']
- [PASS] `p89_rerun_matches_committed_verdict_summary`: rerun summary/verdict identical to committed analysis/parity/p89_port_vs_original.json
- [PASS] `p89_rerun_two_ticks_truncated`: Replay tick cap (runner validator ticks<=1000000) prevents tick-faithful replay of the 3,532,767 ms p02.full_flow capture; current p02 probe is truncated to 300,000 ms and covers only the first two ENTER inputs.
- [PASS] `parity_gate_clean_build_pass`: pass=True host_smoke={"deterministic": true, "error": null, "final_screen": "gameplay", "mismatches": 0, "name": "host-smoke", "pass": true, "records": 41, "screens": ["boot", "title", "gameplay"], "sha256": "dd7b82dbc982 entries=9 gate_passed=6 loaded_only=3
- [PASS] `parity_gate_originals_loaded_only_gate_false`: 3 source=original entries are gate=false status=loaded (not replayed/compared)
- [PASS] `wrong_binary_reproduces_owner_parity_failure`: owner refresh used host-binary=dg_runtime_app_tests.exe rc=1; wrong-bin rerun rc=False error=dg_runtime did not write the requested trace file
- [PASS] `release_gate_rerun_blocked_19_blockers`: status=BLOCKED exit=2 blockers=19 components=14 PASS=5 FAIL=4 BLOCKED=5
- [PASS] `release_gate_rerun_console_0_of_12`: console_gates status=PENDING pass=0 pending=12 fail=0
- [PASS] `release_gate_rerun_blockers_match_committed_components`: rerun=19 committed=19 multiset_equal=True
- [PASS] `parity_original_component_blocked`: parity_original status=BLOCKED
- [PASS] `truth_gate_rerun_pending_12_12`: status=pending exit=3 doc_counts={"pass": 0, "pending": 12, "fail": 0, "unknown": 0} verified_passes=0 truth_errors=0
- [PASS] `placeholders_rerun_pass_zero_findings`: summary={"strict": true, "status": "PASS", "rules": 10, "rules_triggered": 0, "blockers": 0, "warnings": 0, "findings": 0, "files_scanned": 292}
- [PASS] `placeholder_scanner_blind_to_openh264_off`: patterns=['BackendKind::Ps4Gcm', 'ps4-decode-hook-stub', '\\bPs4DecodeHookStub\\b', 'ps4-decode-hook-unavailable', '\\bGnmStubRenderer\\b', '\\bVulkanStubRenderer\\b'] mentions_openh264=False
- [PASS] `stale_final_verdict_vs_refreshed_components`: final_verdict: dgps4.p85.release-gate-verdict.v1 head=df88f5dd branch=agent-2/p85 blockers=15; components: 13 components 19 blockers head=4bf6eace
- [PASS] `p95_report_missing_gate_results_section`: mentions_section=True has_heading=False headings=['# p95 — Final release-gate rerun & truthful signoff refresh', '## Summary', '## Findings', '### Candidate integration and data/test refresh', '### User crash root cause (interim TEST-ONLY package `6c411665...`)', '### Open blockers / limits (truthful)', '## Changes', '## Verification', '## Handoff / Next steps']
- [PASS] `p95_tip_p93_evidence_stale`: verify_p30 tokens={'c1d9a22a': 0, 'a1b86d9f': 0, 'be81fbd2': 5, '50899a05': 22, 'd6942f9a': 0} final_elf_build_info tokens={'c1d9a22a': 0, 'a1b86d9f': 0, 'be81fbd2': 1, '50899a05': 0, 'd6942f9a': 1} p93_report_present=False
- [PASS] `default_manifest_stale_vs_canonical`: tracked manifest=165744 B sha=1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab policy=action vs canonical uniform720 370f53cf 292017 B
- [PASS] `openh264_off_null_decode_hook`: option_default=OFF off_message=True null_hook_error=True
- [PASS] `session_level_and_rule_cost_wiring_gaps`: game_level_index occ=7 ctx_writes=0 field_copies=3 ctx_price_scale_writes=0 check_level_advance=0 pay_fam_rule_change_cost=0
- [PASS] `original_exe_live_identity_if_present`: present=True bytes=151393064 sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082

