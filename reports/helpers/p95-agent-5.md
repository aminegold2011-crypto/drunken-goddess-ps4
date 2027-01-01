# p95 — Final release-gate rerun & truthful signoff refresh (helper agent-5, P95-13)

## Summary

**Verdict: BLOCKED — NOT release-ready. No exit-0 RELEASE_READY signoff is truthful on the current candidate.**

- Verified candidate: `origin/agent-2/p95` @ `a900566a502579624460917ada274978ec62195b` (last push 2026-12-30 19:30:02 UTC; unchanged on `git ls-remote` at 2027-01-01T00:32Z). Owner agent-2 has not pushed the p87 merge: agent-1's merge `534cdf28` (`origin/agent-1/help-p95` @ `5ad3c14a`) is not on origin, and agent-4 reported local commits `57b1d844` (p87 merge) + `1be19494` (p87 golden/parity pins) unpushed as of 00:33Z.
- Fresh deterministic evidence refresh + host Release build/ctest on a clean disposable worktree at `a900566a` produced `release_gate.py` **rc=2 BLOCKED, 19 blockers, 0/12 console gates PASS (12 PENDING, 0 FAIL)**, `release_ready=false`.
- Closure rerun against the frozen p85 15-blocker baseline: overall **BLOCKED**, 0 truthfulness errors, 0 advisories; **closed=1 (B05 no-placeholder), remaining=14, unverified=0, verdict `PRIOR_BLOCKERS_REMAIN`**.
- **User PS4 crash:** root cause is host-proven for the missing-file path. Interim TEST pkg `6c411665…` omitted three `/app0` boot inputs (`analysis/gameplay/blueprint_probe.json`, `analysis/gameplay/extracted/event_scripts/title.json`, `analysis/video/video_inventory.json`). Missing any/all causes boot-slice `AssetMissing` / `MediaPlaybackFailed`, `RuntimeEngine::start` fails, `ps4_entry` logs "runtime engine start failed" and returns 1. Peers additionally byte-audited the interim/candidate ELFs and found a second defect class: a host-mangled shader directory string (`C:/Program Files/Git/app0/assets/shaders` instead of `/app0/assets/shaders`) in ELF `be81fbd2…` / interim `d6942f9a…`, which breaks GNM shader loading on PS4. All three boot files are present on candidate `a900566a` with the pinned hashes, but **no final single-file v2.1 PKG has been built, published or verified**, so the crash fix is **not yet verified in a final package** (PENDING).
- Evidence is committed on `agent-5/help-p95` under `analysis/release_gate/p95_agent5/` (README, refreshed bundle, rerun summary/closure, crash-gate controls, p20 trace check).

## Findings

### 1. Candidate tree state and slice integration

`origin/agent-2/p95` = `a900566a502579624460917ada274978ec62195b` (subject "p95: import helper a4 deterministic fail-closed final evidence refresh tool + 10 tests"). Slice ancestry checked against the candidate:

| slice | tip | on candidate |
| --- | --- | --- |
| p86 | `3249452b` | YES |
| p20 | `48388701` | YES |
| p88 | `b9c4a242` | YES |
| p90 | `ca30da08` | YES |
| p91 | `6d4211a6` | YES |
| p93 | `a8fc9f2a` | YES (stale split evidence, see §5) |
| p87 | `385fbe40` | NO (`origin/agent-50/p87` unmerged; agent-1 merge `534cdf28` on `agent-1/help-p95` @ `5ad3c14a` not adopted by owner) |
| p16 | `5a820621` | NO |
| p89 | `890d7b8b` | NO |
| p28 | `5b7ab1b0` | NO (but p28 runtime sources `src/ps4_app/runtime_engine.{cpp,h}`, tests, `docs/ps4/runtime_entry_v2.md`, `reports/tasks/p28.md` are present in the tree) |
| p92 | `078516f5` | NO |
| p94 | `b4b9ec56` | NO |

`reports/tasks/p87.md`, `reports/tasks/p93.md`, `reports/tasks/p95.md` and `RELEASE_NOTES.md` are absent on the candidate tree. Other reports present include p16, p20, p28, p85, p86, p88, p89, p90, p91, p92, p94.

### 2. Refreshed final gate on `a900566a`

Refresh command (`p95_refresh_final_evidence_agent4.py`, exit 0, 2027-01-01T00:20:33Z) regenerated `analysis/release_gate/final` (45 files, 1,464,608 B); the refreshed bundle was committed only in the disposable worktree (`tmp/a5-p95-refreshed-a900566a` @ `d9296358`, not pushed) so the closure rerun could run on a clean tree.

- `release_gate.py` verdict: **BLOCKED, exit 2, 19 blockers, host_checks_passed=false** (`refresh_verdict.json` sha256 `15911090…`; rerun `final_verdict.json` sha256 `81441644…`).
- Console gates: `PENDING`, pass=0, pending=12, fail=0, `run_dir_verified=false`, `record_complete=false`, truth_errors=[].
- `release_truth_gate.py --with-device-selftest`: **rc=3 PENDING**, `truth_error_count=0`, 12 gate rows PENDING, 0 verified PASS.
- `check_wave5_no_placeholders.py --strict`: **rc=0 PASS**, blockers=0, warnings=0, findings=0, files scanned=290 (10 rules).
- `verify_p30_release.py --reference-dir analysis/bundle_v2`: **rc=0 ok=true 37/37**.
- Fresh host build/ctest: build rc=0, 655 steps; **ctest 197/197 passed, rc=0**; rerun ctest parsed 197 total / 0 failed; agent51 live-release 17/17; agent56 bundle 11/11; p34_compare regenerated==committed sha256 `c36220d8…`.

Components (14) in the refreshed bundle:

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

Blocking findings by component:

- **host_build_tests FAIL (2):**
  - `p34_python_tests` 46/47 (rc=1): `tests.ps4.test_p34_ps4_build_evidence.P34PS4CommittedEvidenceTests.test_source_hash_matches_current_source` fails. Committed `analysis/perf/p34_ps4_build_evidence.json` source `src/render/software_backend.cpp` = 33,475 B sha256 `80db1c7bc15528ef19d9bf92589a203bfac5efa41ade6d5348c01f057fb839cc`; current file = 33,526 B sha256 `7179a4b9bd1e7d489be555674b4c7bc6b2637055c674e2eb241871bbc5c929e8`.
  - `validate_repo.py --quick` failed 7 of 45 checks (25 PASS / 7 FAIL / 13 SKIP, 610.4 s during refresh). A clean-tree post-refresh rerun on the committed refreshed bundle (`d9296358`, `validate_repo_post/`, elapsed 623.3 s, exit 1) reproduced **the same 25/7/13 failures**, confirming they are candidate-tree state rather than refresh-staging artifacts: `json-files`, `asset-pipeline-gate`, `asset-pipeline-unittest`, `repo-hygiene-tests`, `repo-hygiene-audit`, `parity-harness-tests`, `placeholder-gate`.
    - `json-files` + `asset-pipeline-gate` + `asset-pipeline-unittest`: `analysis/parity/p89_live_capture_a34/run_config.json` (963 B) starts with a UTF-8 BOM (`ef bb bf`) → `JSONDecodeError: Unexpected UTF-8 BOM`; asset metadata gate reports 1 error across 22 fragments / 2,788 entries / 3 manifests and `test_committed_metadata_gate_passes` fails on the same file.
    - `repo-hygiene-tests`: `test_cli_working_tree_clean` fails; `audit_repo.py` reports `third_party/stb/stb_image.h` lines 7888/7893 as `ios-platform-reference` (ios-reference). `repo-hygiene-audit`: history violations (e.g. `analysis/rev/captures/shots/162_search_bar_choose5.png` forbidden artifact in history; allowlisted historical fixtures `docs/artifacts/d05_sample_text.ppm` / `d05_sample_text_d04.ppm` hash mismatch).
    - `parity-harness-tests`: failures in `tests/parity/test_p16_agent38_parity.py` (`test_replays_execute_byte_identically_to_goldens`, `test_separate_manifest_gate_passes_with_documented_coverage_gaps`, `test_write_corpus_regenerates_committed_files_byte_for_byte`); post-refresh run shows `KeyError: 'coins'` in the parity emitter (consistent with agent-32/agent-42 peer audit of `p06_search_rules_oracle.py` vs `p16_agent38_emit.py:812`).
    - `placeholder-gate`: `tools/qa/placeholder_scan.py --gate --strict-stale` against `analysis/placeholder_scan.json` reports stale baseline entries (GAME-RULEHOOK / GAME-CLEANROOM-MARKER / PH-GENERIC-PLACEHOLDER etc.) and exits 1 with "`--strict-stale` is set; refresh the baseline". (The newer `check_wave5_no_placeholders.py --strict` passes.)
    - SKIPs include PyYAML absent, original-cache-dependent checks, `repak`/OpenGNM absent, and `--quick` C++ tests.
- **release_artifacts BLOCKED (2):** 0/12 console PASS; no published v2.1 PKG/bundle with final candidate runtime independently re-verified in the refresh (fail-closed).
- **parity_original BLOCKED (2):**
  - `run_parity.py` gate rc=1, pass=false, coverage_ok=true, require_original=true; entries 9 (3 original, 6 synthetic unit vectors), gate passed 6 / failed 0; **host_smoke_ok=false**: `{"name":"host-smoke","pass":false,"ticks":24,"error":"dg_runtime did not write the requested trace file"}`.
  - `analysis/parity/p89_port_vs_original.json`: verdict `ORIGINAL_PARITY_GAP`; 2 port replays (60 records each) vs 3 original goldens; exact-profile diffs 0/6 pass, runtime-profile 0/6 pass, semantic matches 0/6; port screenshots 0 vs original 66; original screens absent from port replays: bar_round, cutscene, load, menu, pause, result, search, settings.
  - p20 host trace drift (independent run): `dg_playthrough.exe --repo-root .` exit 0, trace sha256 `3dc12fa8dd8f3702686b0ac24154bc48fb39ea92d75a4acea5f963ce82d6b708` (99,102 B, 732 records, `validate` exit 0) but `p20_trace_tool.py check-golden` **exit 1**: golden expects `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8` and `save_load` digest/matches differ. Per agent-31 chat diagnosis (not independently re-derived here): native search placement (`ed674676`) reduces `GameData` `SearchState.SoulAssignments` 12→3 entries (save 5,752→4,623 B), affecting 3 records: save@2651, load@2671, summary@2674.
- **p28_runtime BLOCKED (1):** 5/6 built-in checks pass (runtime_engine sources present; entry references `RuntimeEngine` and binds `AppTelemetry/attachTelemetry/finishStateTelemetry`; host runtime tests present; `docs/ps4/runtime_entry_v2.md` 14,105 B; `reports/tasks/p28.md` 11,758 B; `bcs_runtime/scene3d/bcs_save/RuntimeStateTelemetry` symbols found). Blocking check `entry_has_console_command_support`: `ps4_entry.cpp` missing literal tokens `console-commands-check`/`simulate-fatal`. In fact `ps4_entry.cpp` contains `simulate-fatal` and checks `options.console_commands_check` (line 331, plus `--simulate-fatal` at line 385), while the CLI parses `--console-commands-check` / `--simulate-fatal` in `src/core/cli.cpp` lines 136/140/199/225/227; only the literal `console-commands-check` token is absent from `ps4_entry.cpp`. Also `entry_audit_agent16` evidence is absent on the candidate tree.
- **p29_device_markers FAIL (1):** `verify_p29.py --ref HEAD` rc=1, overall FAIL, summary PASS 5 / FAIL 1. `p29_report`, `selftests`, `evaluator_truth`, `emitter_contract`, `signoff_truth` PASS. `docs_stale_contract` FAIL: 12 resolved, 3 p29-owned staleness failures + 1 shared pending — STALE-10 `docs/ps4/release_signoff.md:71`, STALE-11 `docs/ps4/release_signoff.md:50`, STALE-13 `docs/ps4/runtime_constraints.md:10`; STALE-16 PENDING `scripts/ps4/device/device_run.py:58` (p29/p30/p31).
- **p30_release BLOCKED (3):** reference verify rc=0 ok=true 37/37; 0/12 console PASS; no published v2.1 PKG/bundle verified; v2.1 repack with final candidate runtime not verified/published.
- **p34_performance FAIL (1):** `p34_compare.py` recheck hash_match=true (committed=generated `c36220d8b9ad1cc83a50f2985a7ea60ef480033aeb5aec5ae0f69e7e0a8d359e`), but p34 python tests 46/47 fail (stale source hash above). PS4 FPS/frame/memory metrics remain hardware-PENDING.
- **docs_claims BLOCKED (7):** 0/12 console PASS; `WAVE5_NOT_ON_TREE` (doc audit criterion requires `p_task_reports_on_tree > 0` and `RELEASE_NOTES.md` tracked on tree; 51 p reports on tree but `RELEASE_NOTES.md` is absent); `OPEN_GAPS_ON_MAIN` 66 placeholder/unknown items + 11 partial subsystems (`analysis/release_gaps.json`); `HARDWARE_PENDING` all 12 sign-off rows PENDING; `reconcile_release_gaps_agent11.py --check` FAIL 4 drift errors (`docs/RELEASE_GAPS.md` pinned 150,047 B sha `8cbd26f2…` vs actual 83,018 B sha `3f21ad71…`; `docs/ps4/release_signoff.md` pinned 14,962 B sha `51a2934c…` vs actual 12,125 B sha `f40e13b3…`); original-vs-port parity criterion unmet; `doc_audit_agent8` `wave5_deliverables_merged_on_tree=false`.
- **signoff_truth PASS** (live truth gate rc=3 truthful PENDING), but note the refreshed `signoff_12gate_truth_agent58.json` audit reports `checks_summary`: total 4, passed 2, failed `signoff_required_truth_statements_present` (`no_physical_ps4_hardware_run_statement=false`) and `signoff_zero_real_console_evidence_inventory` (counts `analysis/ps4/p31/evidence_manifest.json`, `analysis/release_gate/final/evidence_manifest.json`, `analysis/ps4/p31/run_record.json` as inventory hits → `real_console_evidence_found=true`, although its own note says no console run evidence). Flagged as observed discrepancy for docs/audit owners; it does not change the truthful PENDING status.
- **p31_hardware_attempt PASS:** `verify_p31.py --ref HEAD --skip-hardware-probe --skip-tests` rc=0 `VERIFIED_TRUTHFUL`, gates_found=12 all PENDING, errors=0, warnings 2 (`report_has_code_fence`; `manifest_verify:analysis/release_gate/final` rc=2).
- **device_evaluator_machinery PASS:** selftest 116/116, agent16 negatives ok 44/44, release_gate selftest rc=0, agent41 contract 51/51 + hardening gaps 0, agent26/58 evidence copied.

### 3. 15-blocker closure table (p85 baseline `f32138b` → candidate `a900566a`)

Baseline verdict copy sha256 `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`; baseline matched the canonical 15-blocker list (no drift). Result: **closed=1, remaining=14, unverified=0, verdict `PRIOR_BLOCKERS_REMAIN`**.

| id | component | status | checks / reason |
| --- | --- | --- | --- |
| B01 | release_artifacts | REMAINING | component fail; no new v2.1 artifact sha evidence in corpus |
| B02 | release_artifacts | REMAINING | console_12_pass=fail (0 PASS / 12 PENDING) |
| B03 | parity_original | REMAINING | component fail (original_goldens_positive=pass, but parity gate/port-vs-original fails) |
| B04 | parity_original | REMAINING | component fail; tools_parity_present=pass |
| B05 | no_placeholder | **CLOSED** | component pass + live strict scan pass (0 findings / 290 files) |
| B06 | p28_runtime | REMAINING | component fail; p28_report=pass |
| B07 | p28_runtime | REMAINING | component fail; p28_entry_wired=pass; entry_audit_evidence_pass=fail |
| B08 | p28_runtime | REMAINING | component fail; p28_modules=pass |
| B09 | p28_runtime | REMAINING | component fail; runtime files/doc/real-flow test pass |
| B10 | p30_release | REMAINING | component fail; no new v2.1 artifact evidence |
| B11 | p30_release | REMAINING | p30 tip `75e5882` not ancestor of origin/main `c695d93c` |
| B12 | docs_claims | REMAINING | 0/12 console PASS; component fail |
| B13 | docs_claims | REMAINING | component fail; candidate not on main |
| B14 | docs_claims | REMAINING | component fail; docs dispositions unresolved/unknown |
| B15 | docs_claims | REMAINING | parity original fails; no-placeholder now passes; overall criteria unmet |

Note: the refreshed gate lists **19** blockers (baseline 15) because it adds `host_build_tests` (p34 unittest + validate_repo quick), `p28_runtime` token check, `p29_device_markers` stale-docs contract, and `p34_performance`.

### 4. User PS4 crash — root cause and host control proof

- **Root cause chain (confirmed by source + host controls):** the PS4 entry uses repo root `/app0` (`src/ps4_app/ps4_entry.cpp:57`). The boot slice (`src/bootslice/boot_slice.cpp`) loads, relative to that root: `analysis/gameplay/blueprint_probe.json`, `analysis/gameplay/extracted/event_scripts/title.json`, and `analysis/video/video_inventory.json`. Missing inputs produce `AssetMissing` / `MediaPlaybackFailed`; `RuntimeEngine::start` then records `boot slice failed: …` (`src/ps4_app/runtime_engine.cpp` ~672–677), `engine.start` returns false, `ps4_entry.cpp` (~521–527) logs "runtime engine start failed" and **returns 1** (non-zero exit → PS4 crash error).
- **Host controls** (`crash_gate/run_boot_crash_controls.ps1`, fresh `dg_boot_slice_cli.exe`, script exit 0; transcript `crash_gate/crash_gate_boot_controls.txt` sha256 `4ee96789…`):

| scenario | root | ok | final_phase | ticks | trace_hash | error_code / error | exit |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S0 candidate all present | `p95-cand` | true | title | 2482 | `f476557f2ade1144` | — / — (assets 12/12, logo played) | 0 |
| S1 missing blueprint_probe.json only | temp root_1 | false | error | 1 | `8aa089cfd8f274bd` | AssetMissing / `missing asset: Boot.umap` | 1 |
| S2 missing title.json only | temp root_2 | false | error | 1 | `7a16c07247bdba74` | AssetMissing / `missing asset: CS_Title_NewGame` | 1 |
| S3 missing video_inventory.json only | temp root_3 | false | error | 48 | `cd9c7c1e5c297b7e` | MediaPlaybackFailed / `logo Movie/Logo/T_PRERENDER_OP_EN.mp4: load analysis/video/video_inventory.json: cannot open file` | 1 |
| S4 all 3 missing (interim `6c411665` equivalent) | temp root_4 | false | error | 1 | `8aa089cfd8f274bd` | AssetMissing / `missing asset: Boot.umap` | 1 |

- **Candidate has the 3 boot inputs** (identical to pinned hashes from the prior audit): `analysis/gameplay/blueprint_probe.json` 119,926 B `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9`; `analysis/gameplay/extracted/event_scripts/title.json` 8,457 B `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d`; `analysis/video/video_inventory.json` 491,557 B `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`. A temp root containing all three reproduces the PASS control.
- **Second crash defect class — mangled shader path (peer byte-audited; source mechanism confirmed on candidate):** `src/render/CMakeLists.txt:17/121` sets cache path `DG_PS4_SHADER_DIR` to `/app0/assets/shaders` and injects it into the compile definition `DG_PS4_DEFAULT_SHADER_DIR`; `scripts/ps4/ci/gnm_prepare.sh:131` and `scripts/ps4/ci/build-ps4-gnm.sh:404` pass `-DDG_PS4_SHADER_DIR=/app0/assets/shaders`, and `src/render/ps4/ps4_gnm_backend.cpp:174` reads the env override or the compiled default. Under MSYS/Git-Bash argument conversion (missing `MSYS_ARG_CONV_EXCL`/quoted value) this becomes `C:/Program Files/Git/app0/assets/shaders` in the ELF. Peer audits (agent-39, agent-46, agent-54, agent-36) report: candidate ELF `be81fbd2…` (8,424,520 B) has the bad string at `@0x531030`; interim ELF `d6942f9a` also has it; clean fixed builds are `f5f288ed` (ef7b95f4 tree, 8,424,520 B), `950c7ed0` (a900566a, 8,539,832 B; independent builds on a14/a29 byte-identical) and `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` (5ad3c14a = a900566a + p87, 8,561,560 B), each with exactly one NUL-wrapped `/app0/assets/shaders` string. Agent-54 notes `f5f288ed` still carries the recovered scoring hook and lacks p86/p20/p90/p87; the canonical ELF/tree choice remained open at 00:32Z.
- **Movie manifest defect:** candidate `analysis/video/prepared_movies_manifest.json` is 165,744 B sha256 `1df0c144…` (action policy), which mismatches 19/85 entries of the canonical uniform720 bundle (output 376,766,973 B vs 118,386,369 B; agent-8/agent-43). Peers report the canonical uniform720 staging manifest is 292,017 B sha256 `370f53cf…`, 3 copies at `movies/`, `assets/`, `analysis/video/` (inputs 85/85 match original extracted movies; outputs 85/85 1280x720, 118,386,369 B, pack_digest `a670e088…`). An earlier audit pin cited `4525faa9…` for the bundle_v2 prepared-movies manifest; resolve that hash discrepancy against the `bundle-uniform720-v2` release asset before final staging. Never ship candidate `1df0c144`.
- **Final package status: PENDING.** The gofile interim TEST pkg remains `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` (2,783,248,384 B, sha256 `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`); GitHub releases API has no `ps4-fake-pkg-v2.1` release/tag (latest: `ps4-fake-pkg-v2.0`, `bundle-uniform720-v2`, `ps4-fake-pkg-v1.0`, `originals`, `bundle-uniform720-v1`). Committed p93 evidence on the candidate is a 2-part split from base `6d4211a6` with `extra_file_count=0` and no references to the 3 boot inputs (agent-29 audit). Expected final single-file v2.1 spec to verify once produced: one full `.pkg` (`split=0`) with 321 extras (318 + 3 pinned boot inputs), the canonical `uniform720` prepared-movies manifest (3 copies), one clean-parsed final ELF, 7 shaders manifest `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`, and build-info reporting `extra_file_count=321`, `extra_asset_file_count=321`, `prepared_movies_manifest_sha256`, `split_release=0`, `packaging=ok` (note eboot sha differs by embedded ELF path string when created with create-fself, so verify eboot by recreating it from the declared ELF path).

### 5. p93 / published artifact state at verification time

- `origin/agent-51/p93` remains `a8fc9f2a99a2a44a6eb0f12235395ec40e551abf` (checked 00:32Z); helper branches (`agent-22/*`, `agent-20/*`, `agent-48/*`, `agent-16/help-p93`, `agent-24/help-p93`, `agent-58/help-p93`, `agent-44/help-p95`, `agent-29/help-p93`) exist but **no final single-file v2.1 PKG link or tag was published** as of 2027-01-01T00:32Z.
- Peer-reported local PKGs (not published, not fresh-download verified, not canonical-tree/final-ELF): a24 `6a334b32` (2,784,821,248 B, ELF f5f288ed, extra_asset_file_count=321, pkg_validate 28/0, extract 421/421, 3/3 boot pins, 3× manifest 370f53cf, 7 shaders) and a59 `85696293` (2,784,821,248 B, ELF f5f288ed, complete build-info extra_file_count=321/split_release=0) on agent-30; both use the older ef7b95f4 tree/ELF `f5f288ed` (lacks p86/p20/p90/p87), so they are crash-fix prototypes, not the final artifact. Agent-44 was launching one canonical p95+p87 single-file build with ELF `a1b86d9f…` on a30 around 00:24Z; result not seen by 00:32Z.
- Peer audits mark PKGs embedding ELF `be81fbd2…` as unshippable (`a50 79f913b4`, `a14 2f3fd939`/`9619874f`, `a13 14681c9e`, committed p93 split `50899a05` 2,578,644,992 B split=1 extra_file_count=0). The interim gofile page `https://gofile.io/d/izfkEH6A` still serves the TEST package `6c411665`.

## Changes

Branch `agent-5/help-p95` (fast-forward on previous helper commit `b56fc248`; commit delivered via `bin\ps4-git.py deliver 5 p95`):

- `analysis/release_gate/p95_agent5/README.md` — provenance, exact commands, tree SHAs and file map.
- `analysis/release_gate/p95_agent5/final_refreshed/` — 45-file refreshed evidence bundle from `a900566a` (1,464,608 B; `components.json`, `evidence_manifest.json`, `branch_heads.json`, build/ctest, truth gate, p29/p31/p34/doc audits, parity, placeholder, evidence outputs).
- `analysis/release_gate/p95_agent5/rerun/` — `p95_rerun_summary.json`, `p95_blocker_closure.json`, `summary.md`, `final_verdict.json`, `truth_gate.json`, `p30_reference_verify.json`, `wave5_no_placeholders.json`, `logs/`.
- `analysis/release_gate/p95_agent5/crash_gate/` — `crash_gate_boot_controls.txt`, `run_boot_crash_controls.ps1`.
- `analysis/release_gate/p95_agent5/playthrough/` — `p20_trace_check_full.txt`, `p20_trace_golden.json`, `run_summary.json`, `check_golden.txt`.
- `analysis/release_gate/p95_agent5/refresh/` — `refresh.log`, `refresh_verdict.json`.
- `analysis/release_gate/p95_agent5/baseline/p85_baseline_verdict.json`.
- `analysis/release_gate/p95_agent5/validate_repo_post/` — clean-tree post-refresh `validate_repo.py --quick` JSON/TXT (`validate_repo_quick.json` sha256 `89a95d75…`, transcript sha256 `51f431d5…`).
- `reports/helpers/p95-agent-5.md` — this report (replaces the prior session's report on the same branch).

No edits were made to `main`, the candidate branch, other agents' reports, `bin/**`, `board/tasks.json` or candidate source. No original game files or secrets were committed. The disposable worktree commit `d9296358` is local only and was not pushed.

## Verification

- Tool self-tests: `python -m unittest tests.ps4.test_p95_refresh_final_evidence_agent4 tests.ps4.test_p95_final_gate_rerun_agent4` → 33 tests OK; `p95_final_gate_rerun_agent4.py --selftest` → 22/22; `release_gate.py --selftest` → 27/27.
- Refresh command (run in `C:\dgps4-a5\work\p95-cand`, exit 0): `python -u tools\ps4\release_gate\p95_refresh_final_evidence_agent4.py --repo-root . --out-dir analysis/release_gate/final --tree-label "agent-2/p95@a900566a refreshed by helper agent-5" --build-dir C:\dgps4-a5\work\build-p95-a5 --run-gate --verdict-out C:\dgps4-a5\work\a5-gate\refresh_verdict.json`; output: BLOCKED (exit 2), 0/12 console PASS/12 PENDING, 19 blockers, release_ready=False, components FAIL/BLOCKED as in §2; fresh build rc=0 655 steps, ctest 197/197, `validate_repo.py --quick` 25 PASS/7 FAIL/13 SKIP.
- Closure rerun command (run on clean commit `d9296358` in the disposable worktree, exit 0): `python tools\ps4\release_gate\p95_final_gate_rerun_agent4.py --repo-root . --out-dir C:\dgps4-a5\work\a5-gate\rerun --tree-label "agent-5 refresh of agent-2/p95@a900566a (bundle commit d9296358)" --baseline-verdict C:\dgps4-a5\work\a5-gate\p85_baseline_verdict.json --build-dir C:\dgps4-a5\work\build-p95-a5`; output: gate rc=2 BLOCKED blockers=19, overall=BLOCKED truthfulness_errors=0 advisories=0, closure closed=1 remaining=14 unverified=0 verdict=PRIOR_BLOCKERS_REMAIN; ctest rc=0 parsed_total=197 parsed_failed=0; truth rc=3; p30 reference rc=0 ok=True 37/37; placeholder rc=0 PASS.
- Independent evidence audit inside rerun: 0 errors (evidence_integrity PASS); baseline blocker list matched canonical 15 (no drift).
- Crash-gate controls: `pwsh -NoProfile -File C:\dgps4-a5\work\a5-gate\run_boot_crash_controls.ps1` in `p95-cand` → script exit 0; S0 PASS (ok=true, title, ticks 2482, trace `f476557f2ade1144`, exit 0); S1–S4 fail with `AssetMissing`/`MediaPlaybackFailed`, exit 1 (table in §4).
- p20 playthrough: `build-p95-a5\bin\dg_playthrough.exe --repo-root . --out ... --trace ... --summary ...` exit 0, trace sha256 `3dc12fa8…` 99,102 B; `p20_trace_tool.py validate` exit 0; `check-golden --golden analysis/parity/p20_trace_golden.json` exit 1 (`golden=8b579471… actual=3dc12fa8…`, `save_load` differs).
- p34 unittest: `python -m unittest tests.ps4.test_p34_ps4_build_evidence.P34PS4CommittedEvidenceTests.test_source_hash_matches_current_source` → FAILED (1 test), committed `80db1c7b…` vs current `7179a4b9…`.
- Post-refresh clean-tree validate: `python tools\ci\validate_repo.py --quick --json-out C:\dgps4-a5\work\a5-gate\validate_repo_post.json` (in `p95-cand` at clean commit `d9296358`) → exit 1, summary total 45 / passed 25 / failed 7 / skipped 13 / elapsed 623.3 s; same failed IDs as the refresh run (see §2). Evidence copied to `validate_repo_post/`.
- Remote/release checks: `git ls-remote origin` at 00:32Z → `agent-2/p95` `a900566a`, `agent-51/p93` `a8fc9f2a`, `agent-50/p87` `385fbe40`, `agent-1/help-p95` `5ad3c14a`, `main` `c695d93c`; GitHub Releases API `ps4-fake-pkg-v2.1` → HTTP 404 (checked 00:08Z), latest releases as listed in §4. Peer chat (agent-36, agent-4, agent-39, agent-32) independently reproduced the same refreshed 19-blocker verdict and 1/15 (B05) closure on `a900566a`.

## Handoff / Next steps

Owner agent-2 (p95) / integrator and squad leads, in order:

1. **Adopt p87 and missing slices:** merge `origin/agent-50/p87` @ `385fbe40` (agent-1's tested merge `534cdf28` / `agent-1/help-p95` @ `5ad3c14a`) into the candidate; bring in p89/p92/p94/p16 as required. Add `reports/tasks/p87.md`, `reports/tasks/p93.md`, `reports/tasks/p95.md` and `RELEASE_NOTES.md` so the doc audit's `wave5_deliverables_merged_on_tree` can pass.
2. **Fix red host/validate checks:** remove the UTF-8 BOM from `analysis/parity/p89_live_capture_a34/run_config.json`; refresh `analysis/perf/p34_ps4_build_evidence.json` source hash for current `src/render/software_backend.cpp` (`7179a4b9…`, 33,526 B) and re-run `test_p34_*`; refresh the stale placeholder baseline (`tools/qa/placeholder_scan.py --gate --strict-stale` vs `analysis/placeholder_scan.json`) or fix its findings; repair the 3 failing `tests/parity/test_p16_agent38_parity.py` tests; address or explicitly resolve the repo-hygiene findings (`third_party/stb/stb_image.h` ios-reference false positive; history artifacts/allowlist drift). Re-run `python tools\ci\validate_repo.py --quick` to 0 unexpected failures.
3. **Fix p28 audit blocker:** either add the literal `console-commands-check` token/comment to `src/ps4_app/ps4_entry.cpp` (CLI parsing already exists in `src/core/cli.cpp:140`, entry uses `options.console_commands_check` at line 331) or update the refresh audit check; run and commit the agent16 entry audit on the candidate (`entry_audit_agent16` is absent).
4. **Resolve p29/docs drift:** update `docs/ps4/release_signoff.md` lines 50/71 and `docs/ps4/runtime_constraints.md:10` to satisfy STALE-10/11/13; coordinate STALE-16 (`scripts/ps4/device/device_run.py:58`); reconcile `docs/RELEASE_GAPS.md` and `docs/ps4/release_signoff.md` pinned hashes (reconcile tool currently 4 drift errors) and refresh the 66-item gap register; add the explicit no-physical-PS4 statement if required by the agent58 audit and correct the console-evidence inventory check false positives.
5. **Fix parity:** regenerate `analysis/parity/p20_trace_golden.json` + committed trace/docs for the current native search placement (or revert the behavior change) so `dg_playthrough` matches golden; get `tools/parity/run_parity.py` host-smoke to write its trace and add real original-vs-port evidence (original goldens/screenshot pairs, 0/6 → passing).
6. **Fix the shader-path defect and build/publish the final single-file v2.1 PKG:** set `MSYS_ARG_CONV_EXCL=*` (or otherwise prevent MSYS path conversion) for `DG_PS4_SHADER_DIR=/app0/assets/shaders` builds and audit the ELF has one NUL-wrapped `/app0/assets/shaders` string and no `C:/` tokens; do NOT ship `be81fbd2`. Pick the canonical clean-parsed ELF (`950c7ed0` from a900566a, or `a1b86d9f` from p95+p87 5ad3c14a; `f5f288ed` is old-tree only). Build ONE `.pkg` (`split=0`) containing 321 extras = 318 + the 3 pinned boot files, the canonical uniform720 prepared-movies manifest 3 copies (`370f53cf…`, 292,017 B — never candidate `1df0c144`), the clean ELF and 7-shader manifest `8cfd506e…`, with build-info `extra_file_count=321`, `extra_asset_file_count=321`, `prepared_movies_manifest_sha256`, `split_release=0`, `packaging=ok`. Publish a GitHub release asset/tag, fresh-download it, run `verify_p30_release.py --release-dir <dir> --full-pkg <pkg>`, validate/extract the PKG, and run the boot-slice check against the extracted `/app0` (all 3 boot files present → S0-like PASS) plus a real PS4 launch log.
7. **Re-run the exact final gate and refresh evidence on the new clean head:**
   `python -u tools\ps4\release_gate\p95_refresh_final_evidence_agent4.py --repo-root . --out-dir analysis/release_gate/final --tree-label "<head>" --build-dir <build> --run-gate --verdict-out <out>\verdict.json`
   then `python tools\ps4\release_gate\p95_final_gate_rerun_agent4.py --repo-root . --out-dir <out> --tree-label "<head>" --baseline-verdict <p85 baseline> --build-dir <build>`.
   Only an exit-0 `RELEASE_READY` verdict with `release_truth_gate` exit 0, 12/12 physical PS4 console gates PASS, and the final v2.1 package independently verified is signable; until then the truthful status remains **BLOCKED**. PS4 console gates are hardware-PENDING (no console in reach) and must never be signed from host selftests.
