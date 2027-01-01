# p95 — helper agent-45: merged candidate gate rerun, test-pin fix, refresh + crash-fix closure

## Summary

Helper slice (announced in `#p95`): assemble the clean merged candidate of p95
owner tip `4bf6eace` (contains `393df311` + test-pin fix `ef073ce9`) and the
p93 final delivery tip `d8d0a25f` (tag `ps4-fake-pkg-v2.1` = `35e15dee`),
independently reproduce/debug the `393df311` test-pin regression, run the exact
final gate commands, refresh the stale committed evidence bundle from real
fresh commands, verify the 15 prior p85 blockers against real outputs, and
independently re-verify the crash-fix closure for the user's interim TEST-ONLY
package `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` (2,783,248,384 B,
sha256 `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`).

**Truthful verdict: BLOCKED — NOT RELEASE_READY.** No gate run returned exit 0.
On merged candidate `32c85930`:

- Clean host Release build (658 steps) + CTest **198/198 PASS**.
- As pushed (stale p85 committed bundle, 37 files): `release_gate.py` exit 2,
  **BLOCKED, 15 blockers**, console gates 0 PASS / 12 PENDING; the rerun tool
  reports **4 stale-evidence truthfulness errors** (`ctest 144 != live 198`).
- After a fresh evidence refresh on the same source tree (`32c85930`):
  `release_gate.py` exit 2, **BLOCKED, 18 blockers**; the refreshed-bundle
  rerun is internally consistent (`truthfulness_errors=0`, `advisories=0`,
  overall `BLOCKED`). Prior-blocker closure: **1 CLOSED (B05
  no_placeholder), 14 REMAINING**.
- Refreshed gate components: PASS = evidence_integrity, no_placeholder,
  device_evaluator_machinery, signoff_truth, release_pipeline,
  p31_hardware_attempt; FAIL = host_build_tests, p29_device_markers,
  p34_performance; BLOCKED = release_artifacts, parity_original, p28_runtime,
  p30_release, docs_claims.
- **0/12 physical PS4 console gates PASS (12 PENDING, no console hardware
  run).**

**Crash report:** the fatal PS4 crash error in interim TEST package `6c411665`
is root-caused to three defects in that interim payload — (1) three missing
`/app0` boot files (`analysis/gameplay/blueprint_probe.json` `f65d1295...`,
`analysis/gameplay/extracted/event_scripts/title.json` `f393fbe3...`,
`analysis/video/video_inventory.json` `a706f8b9...`) causing tick-1
`AssetMissing: missing asset: Boot.umap` (trace `8aa089cfd8f274bd`), (2) stale
action-policy movie manifest `1df0c144...` (165,744 B) instead of uniform720
`370f53cf...` (292,017 B), (3) host-mangled shader directory literal
`C:/Program Files/Git/app0/assets/shaders` embedded in the interim ELF/eboot
(interim ELF `d6942f9a...` per agent-6 extraction; same bad-ELF lineage as the
retracted `be81fbd2...` upload) from MSYS path conversion. All three are fixed
in the canonical single-file v2.1 package `c1d9a22a...` (ELF `a1b86d9f...`,
eboot `38ff5b9e...`): my independent payload/ELF/PKG check passes 14/14 hard
checks and the freshly built host boot slice reaches title (`ticks=2482`, trace
`f476557f2ade1144`, assets 12/12); a negative control removing exactly the 3
boot pins reproduces the exact interim crash trace (`8aa089cfd8f274bd`, rc 1,
tick 1 `AssetMissing: missing asset: Boot.umap`). **NOT CLOSED:** physical PS4
console boot of `c1d9a22a` remains PENDING (no console run), the final ELF has
`DG_VIDEO_ENABLE_OPENH264=OFF`, and the package was built from `5ad3c14a` data,
not from merged candidate `32c85930`.

## Findings

### 1. Merge + test-pin fix

Branch `agent-45/help-p95` tip `32c859307e01aa3fa059b20d18bb33a2e1507e58`:

- `3aefc46c` merge `origin/agent-2/p95` @ `393df311`
- `a44f1921` sync stale gameplay-data test pins (my independent fix)
- `6fbdb851` merge `origin/agent-51/p93` @ `d8d0a25f` (includes tag
  `ps4-fake-pkg-v2.1` = `35e15dee`); only conflict `.gitattributes`, resolved
  as union of p95 lines + `reports/evidence/p93/release_metadata/** -text`
- `32c85930` merge updated owner tip `4bf6eace` (`ef073ce9` pin fix +
  truthful signoff/docs/p95 report draft)

`393df311` regression: I directly reproduced
`tests.assets.test_compile_gameplay_data` 4/22 FAIL; peers agent-3/agent-38
reproduced the C++ side (`dg_bar_runtime_tests`
`bar_runtime_load_rejects_malformed_datasets` FAIL, ctest 197/198) and I
independently located and fixed its hardcoded pin at
`tests/test_bar_runtime.cpp:496` (merged tree CTest is now 198/198 PASS). Both
failed because hardcoded old source pins (`extractedIndexSha256 6d350bec...`,
`censusSha256 abc96512...`, index `7599992a...`, fragment `d1ce65b0...`, core
pack `97069611...`, data pack bytes `733857`) no longer matched refreshed
deterministic outputs (`1163b513...`, `bd61f6a7...`, index `ce1c8587...`,
fragment `75ca8457...`, core pack `72a83936...`, data pack `733904`). My fix
`a44f1921` changed exactly the 6 pinned expectations in
`tests/assets/test_compile_gameplay_data.py` (5) and `tests/test_bar_runtime.cpp`
line 496 (`censusSha256` mutation pair); owner independently landed identical
test edits in `ef073ce9` (`git diff a44f1921 ef073ce9` on those files is
empty). Verified on merged tree:

- `python -m unittest tests.assets.test_compile_gameplay_data` -> `Ran 22
  tests ... OK`
- `python tools\assets\compile_gameplay_data.py --check` -> rc 0
- `python -m unittest tests.ps4.test_p30_release_verifier` -> `Ran 50 tests
  ... OK`
- Clean host Release build (CMake 3.31.6 / Ninja 1.13.2 / g++ 14.2.0 / C++20,
  Python 3.12.10): 658/658 steps rc 0; CTest `100% tests passed, 0 tests
  failed out of 198` (90.17 s as-pushed build; 73.89 s in refresh build;
  39.9 s cached in rerun).

### 2. Exact final gate rerun on merged tree as pushed (`32c85930`, stale bundle)

`tools/ps4/release_gate/p95_final_gate_rerun_agent4.py` (sha256 prefix
`750f870ca6af709b`), outputs copied to
`reports/evidence/p95/agent45/rerun_as_pushed/`:

| command | rc | result |
| --- | ---: | --- |
| `release_gate.py --root . --evidence-dir analysis/release_gate/final --json-out <out>/final_verdict.json --quiet --tree-label "p95 merged candidate 32c85930"` | 2 | `BLOCKED`, `release_ready=false`, `host_checks_passed=false`, 15 blockers, verdict sha256 `d5b8e9bb35640c27c2b5604fa642673dd6bbc02276b85b817d7e042e7b3b7fa0`, console 0 PASS / 12 PENDING |
| `release_truth_gate.py --root . --with-device-selftest --tree-label ... --json --out <out>/truth_gate.json` | 3 | `PENDING: 12 gate(s) documented PENDING, 0 verified PASS; truthful, not release-signed-off`; `truth_errors=[]`; doc_counts 0/12/0; static markers full+covered; device selftest 116/116 |
| `verify_p30_release.py --reference-dir analysis/bundle_v2 --json-out <out>/p30_reference_verify.json` | 0 | `[p30-verify] PASS mode=reference checks=37/37 failed=0 errors=0 warnings=0` |
| `check_wave5_no_placeholders.py --root . --strict --json-out <out>/wave5_no_placeholders.json` | 0 | `PASS`, strict=true, rules_triggered 0/10, blockers 0, warnings 0, findings 0, files_scanned 292 |
| `ctest --test-dir C:\dgps4-a45\work\p95_a45\hostbuild --output-on-failure -j 4` | 0 | 198/198 passed (96.49 s) |

- Rerun tool overall `INCONSISTENT` (harness rc 1; gate rc 2),
  `release_ready=false`, **4 truthfulness errors** all stale-evidence:
  committed `components.json` claims `ctest_total=144` / `ctest_passed=144`
  and committed `host_build_ctest.json` has `tests_total=144` /
  `tests_passed=144`, while live ctest on the candidate ran/passed 198/198.
  Advisory: live strict placeholder scan passes (0 findings) but committed
  `components.json` still marks `no_placeholder` FAIL.
- Committed bundle audit at `32c85930`: 37 tracked files, 1,085,944 B,
  `components.json` sha256 `274edaa3a974108b...`, `evidence_manifest.json`
  sha256 `e50cc314f8ab7fc7...`, committed `final_verdict.json` 25,856 B sha256
  `8f615b4d954b8572...`; it is the p85 snapshot (`analysis/release_gate/final`
  last touched by p85-era commit `df88f5dd`). Owner tip `4bf6eace` has not
  committed a refreshed bundle; owner draft `reports/tasks/p95.md` says the
  refresh is still pending.
- Git integration probes: `origin/main` =
  `71fa26fe62f4ff2fd6e7493c4dd74038e96b9e97`; `p30_in_main=false`
  (`75e58829`), `candidate_in_main=false`.
- As-pushed closure from the stale gate: **0 CLOSED / 15 REMAINING**.

### 3. Fresh evidence refresh + consistent rerun on merged tree (`32c85930`)

Ran in a detached clean worktree at `32c85930`
(`work/p95_a45/wt_refresh`):

```
python tools\ps4\release_gate\p95_refresh_final_evidence_agent4.py --repo-root . --out-dir analysis/release_gate/final --tree-label "p95 merged candidate 32c85930 (a45 independent refresh)" --build-dir C:\dgps4-a45\work\p95_a45\build_refresh --run-gate --verdict-out C:\dgps4-a45\work\p95_a45\refresh_verdict.json
```

- Refresh tool rc 0; replaced bundle **46 files, 1,567,659 B**;
  `components.json` sha256 `23d07b517e475c3f...`, `evidence_manifest.json`
  sha256 `9f3145e8ace1cf96...`, `refresh_run_agent4.json` sha256
  `c2729f26475b50af...`; `release_gate.py` rc 2, verdict sha256
  `4b9340fbf086c32d...` (49,529 B), **BLOCKED, 18 blockers**, console gates
  0 PASS / 12 PENDING. Selected outputs copied to
  `reports/evidence/p95/agent45/refresh/` (full bundle stays out of git in
  `work/p95_a45/wt_refresh/analysis/release_gate/final`).
- Then committed the refreshed bundle locally in a throwaway worktree
  `work/p95_a45/wt_refreshed` (temp branch `agent-45/p95-refreshed-tmp` @
  `2fc52015`, source tree identical to `32c85930`, only
  `analysis/release_gate/final/**` + `final_verdict.json` changed; NOT
  pushed) and re-ran the rerun tool against the refreshed bundle:

```
python tools\ps4\release_gate\p95_final_gate_rerun_agent4.py --repo-root . --out-dir C:\dgps4-a45\work\p95_a45\rerun_refreshed --tree-label "p95 merged candidate 32c85930 + a45 refreshed evidence" --baseline-verdict C:\dgps4-a45\work\p95_a45\p85_baseline_verdict.json --build-dir C:\dgps4-a45\work\p95_a45\build_refresh --ctest-jobs 4 --timeout 2400
```

- Result: tool rc 0, `release_gate` rc **2 BLOCKED 18 blockers** (verdict sha256
  `b7490efcdf63cf79004591be26697f354eea1d1f5341ab321951c2fc864bfdf9`),
  overall **`BLOCKED`**, `release_ready=false`, **`truthfulness_errors=0`,
  `advisories=0`**. Live cross-checks in this rerun: ctest 198/198 rc 0
  (39.9 s); truth gate rc 3 PENDING 0/12, 0 errors; p30 reference rc 0 PASS;
  strict placeholder scan rc 0 PASS; baseline p85 verdict matched (no
  drift). Outputs copied to
  `reports/evidence/p95/agent45/refreshed_rerun/`.
- Refreshed components (14):

| component | status | blockers |
| --- | --- | ---: |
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
| docs_claims | BLOCKED | 6 |

Refreshed 18 blockers and the concrete failures behind them:

1. **host_build_tests FAIL** (2): (a) `p34_python_tests` 46/47 rc 1 —
   `tests.ps4.test_p34_ps4_build_evidence.P34PS4CommittedEvidenceTests.test_source_hash_matches_current_source`
   fails: current source hash `80db1c7bc15528ef19d9bf92589a203bfac5efa41ade6d5348c01f057fb839cc`
   != committed p34 evidence `7179a4b9bd1e7d489be555674b4c7bc6b2637055c674e2eb241871bbc5c929e8`
   (stale p34 source pin after merged runtime changes; I reproduced it
   directly: `python -m unittest tests.ps4.test_p34_compare
   tests.ps4.test_p34_ps4_build_evidence tests.ps4.test_p34_resolution_budget`
   -> Ran 47 tests, FAILED failures=1). `p34_compare.py` recheck itself
   matches committed JSON (`hash_match=True`, sha256 `c36220d8b9ad1cc8...`).
   (b) `validate_repo.py --quick` unexpected failures 6 of 45 (24 passed,
   8 failed incl. 2 known hygiene ids, 13 skipped, 501.0 s):
   - `json-files`, `asset-pipeline-gate`, `asset-pipeline-unittest`: all
     three caused by `analysis/parity/p89_live_capture_a34/run_config.json`
     starting with UTF-8 BOM (bytes EF BB BF; introduced by owner candidate
     commit `ed674676`); metadata gate cannot parse it.
   - `ui-recovery-validate`: 32/33 checks; FAIL `determinism-build`:
     `tests/ui/goldens/screen_trees.json` expected sha256
     `cf3ce81b4265e93ff7811fc5d8d3109d868253cc50484c7db6282a0108b9f0b6`
     != on-disk `abe9336b317e97569414d53ea2c69a02d5866482...`.
   - `parity-harness-tests`: 309 tests, 4 failed, 4 skipped (135.4 s):
     `tests/parity/test_p16_agent38_host.py::test_fam_binding_when_recovered_runtime_is_merged`
     rc 1; `tests/parity/test_p16_agent38_parity.py::test_replays_execute_byte_identically_to_goldens`
     (`159be26820b3d330...` != golden `0a69921fcd303de6...`),
     `::test_separate_manifest_gate_passes_with_documented_coverage_gaps`
     rc 1, `::test_write_corpus_regenerates_committed_files_byte_for_byte`
     (`KeyError: 'coins'` at `tools/parity/p16_agent38_emit.py:812`
     `build_search_flow`). These are real p16 parity-corpus regressions after
     the recovered runtime merge.
   - `placeholder-gate`: legacy validate_repo placeholder check fails with
     `--strict-stale` STALE entries ("ERROR: --strict-stale is set; refresh
     the baseline") while the live strict wave-5 scan PASSES 0 findings —
     the old baseline file needs refresh.
   - 2 known/advisory hygiene failures (`repo-hygiene-tests`,
     `repo-hygiene-audit`, allowlisted as KNOWN_HYGIENE_FAILURES in the
     refresh tool): working-tree audit flags `third_party/stb/stb_image.h`
     lines 7888/7893 ("iPhone" changelog text) under the repo
     `ios-platform-reference` rule (vendored stb header added from p28
     20ad5406 in `1daaf77f`) and `reports/evidence/p93/agent59/a59_a30_copy_verify_fast.json`
     has CRLF endings (256 CR in 5,029 B, added by p93 `35e15dee`); history
     audit flags forbidden PNGs in old history
     (`analysis/rev/captures/shots/*.png`) and allowlisted historical
     synthetic fixture hash mismatches (`docs/artifacts/d05_sample_text*.ppm`).
2. **release_artifacts BLOCKED / p30_release BLOCKED** (2+3 blockers):
   refresh tool is fail-closed here — "0/12 console hardware sign-off gates
   PASS", "no published v2.1 PKG/bundle with final candidate runtime was
   independently re-verified in this refresh (live GitHub asset re-download
   not performed)", "v2.1 repack with final candidate runtime not
   verified/published in this refresh". Note the refresh tool does not
   ingest the independently verified canonical v2.1 artifact evidence (see
   section 5); and `c1d9a22a` was built from `5ad3c14a` data, not from the
   merged candidate `32c85930`.
3. **parity_original BLOCKED** (2): parity gate rc 1 `pass=false`
   (`require_original=true`, `coverage_ok=true`, `gate_entries_passed=6`,
   `gate_entries_failed=0`, `host_smoke_ok=false`; manifest 9 entries = 3
   original + 6 synthetic); `analysis/parity/p89_port_vs_original.json`
   verdict `ORIGINAL_PARITY_GAP`: 2 port replays (60 records each) vs 3
   original goldens; exact-profile diffs 0/6 pass, runtime-profile diffs 0/6
   pass, semantic matches 0/6, port screenshots 0 vs original 66 (missing
   imported original screens e.g. `bar_round`, cutscene scenes).
4. **p28_runtime BLOCKED** (1): refreshed source audit is 5/6 checks OK
   (`runtime_engine_sources`, `entry_references_runtime_engine`,
   `entry_binds_state_telemetry`, `host_runtime_tests`, `runtime_entry_doc`
   14,105 B no missing states); sole blocker is
   `entry_has_console_command_support`: "ps4_entry.cpp missing
   console-commands-check/simulate-fatal tokens". This is a token-spelling
   false negative in the refresh tool: `ps4_entry.cpp` uses
   `options.console_commands_check` (line 331), `simulate-fatal` is present
   (line 385), and `--console-commands-check` is parsed in `src/core/cli.cpp:140`
   (documented in `docs/architecture/telemetry.md:271` and
   `docs/ps4/device_testing.md:153`). Additionally
   `tools/ps4/p28/agent16/entry_audit.py` is NOT on the merged tree, so the
   agent16 entry audit was not run (`entry_audit_agent16: null` in
   `p28_runtime_audit.json`) and no 10/10 entry-audit evidence exists.
5. **p29_device_markers FAIL** (1): fresh `verify_p29.py --ref HEAD` rc 1,
   overall FAIL, summary `{"PASS": 5, "FAIL": 1, "PENDING": 0, "SKIP": 0,
   "BLOCKED": 0}`. Failed check `docs_stale_contract` (12 resolved; 3 p29
   failures + 1 shared pending): `docs/ps4/release_signoff.md:78` still has
   "runtime skeleton in `src/main.cpp`" (STALE-10), line 57 has "skeleton or
   full-startup profile as planned" (STALE-11),
   `docs/ps4/runtime_constraints.md:10` still says "Clean-room PS4 port
   baseline" (STALE-13); shared pending STALE-16 `scripts/ps4/device/device_run.py:58`
   `DEFAULT_TITLE_ID = "DGOD00001"`.
6. **p34_performance FAIL** (1): p34 python tests 46/47 (same stale source
   hash pin as host_build_tests); `p34_compare` recheck hash_match True.
7. **docs_claims BLOCKED** (6): 0/12 console gates PASS; `WAVE5_NOT_ON_TREE`
   from `doc_audit_agent8` (`wave5_deliverables_merged_on_tree=false`);
   `OPEN_GAPS_ON_MAIN` 66 registered items/11 partial subsystems;
   `HARDWARE_PENDING`; parity criterion unmet; wave5_deliverables false.
   - Important nuance: in `tools/ps4/release_gate/doc_claim_audit_agent8.py`
     lines 964-965 the wave-5 check is `len(p_task_reports_on_tree) > 0 and
     RELEASE_NOTES.md tracked`. On this tree p_task_reports_on_tree is
     non-empty (includes p28-p34, p85, p95 etc.), `docs/ps4/runtime_entry_v2.md`
     and all other expected paths are tracked, and only `RELEASE_NOTES.md`
     is absent/untracked — so the blocker text ("no p*.md wave-5 reports,
     docs/ps4/runtime_entry_v2.md, RELEASE_NOTES.md or wave-5 release-gate
     evidence are present") is misleading; adding a real `RELEASE_NOTES.md`
     flips that boolean.
   - `reconcile_release_gaps_agent11.py --check` rc 0 json parsed; summary
     `items_by_disposition`: hardware_pending 6, partially_addressed_on_branch
     37, resolved_on_branch 9, still_open 7, verified_documented_limitation 7;
     `blockers_by_disposition`: hardware_pending 1, partially_addressed_on_branch
     6, still_open 1; hardware 0 pass/12 pending.
8. **device_evaluator_machinery PASS** with advisories: device selftest
   116/116; agent16 negatives 44/44; release_gate selftest rc 0; agent41
   51/51 contract + 11 hardening probes OK; agent35 rc 0; agent26 36/39
   (failed_ids `signoff_status_paragraph_honest_pending`,
   `hardware_evidence_inventory_zero_real_runs`,
   `packaged_entry_missing_console_gate_markers`); agent58 44/46
   (failed_ids `signoff_required_truth_statements_present`,
   `signoff_zero_real_console_evidence_inventory`).
9. **signoff_truth PASS**: truth gate rc 3, `PENDING`, 0 verified PASS / 12
   PENDING / 0 FAIL, truth_errors 0, static markers all full and covered.
10. **p31_hardware_attempt PASS**: verify_p31 rc 0 `VERIFIED_TRUTHFUL`, 12
    gates PENDING, 0 errors, 2 warnings, hardware_status
    `PENDING_NO_CONSOLE_EVIDENCE`.
11. **release_pipeline PASS**: 5 pipeline scripts hashed, bundle reference
    verify rc 0 ok, tests ok, p30 reference ok.

### 4. 15 prior p85 blockers — closure truth table

Baseline: `analysis/release_gate/p94_p85_blocker_audit.json` / p85 verdict
(15 blockers). Columns: status from the as-pushed rerun (stale committed
bundle, 0 closed/15 remaining) and from the refreshed-bundle rerun on the same
source tree `32c85930` (1 closed/14 remaining/0 unverified), plus fresh
evidence notes.

| id | prior p85 blocker (short) | as-pushed | refreshed | fresh evidence / note |
| --- | --- | --- | --- | --- |
| B01 | release_artifacts: published PKG v2 embeds p21 ELF 796913c1; v2.1 repack required | REMAINING | REMAINING | canonical v2.1 PKG `c1d9a22a` / ELF `a1b86d9f` independently verified (section 5; p93 committed verify 160/160), but refresh tool does not ingest artifact evidence and `c1d9a22a` is built from `5ad3c14a` data, not candidate `32c85930`; refreshed blocker is "no published v2.1 PKG/bundle with final candidate runtime ... re-verified in this refresh" |
| B02 | release_artifacts: 0/12 console hardware gates PASS | REMAINING | REMAINING | 0 PASS / 12 PENDING in both gate runs; no PS4 console run |
| B03 | parity_original: 0 original golden traces / 0 original-vs-port screenshot pairs | REMAINING | REMAINING | refreshed parity gate rc 1 `host_smoke_ok=false`; p89 `ORIGINAL_PARITY_GAP`: exact-profile 0/6, runtime-profile 0/6, semantic 0/6, port screenshots 0 vs original 66; refreshed closure sub-check `original_goldens_positive=pass` |
| B04 | parity_original: p14 parity tool unmerged; original cache absent | REMAINING | REMAINING | closure sub-check `tools_parity_present=pass` (`tools/parity/goldens.py`, `tests/parity/test_parity.py` on tree); component still BLOCKED because parity gate not passing; original game cache `C:/dgps4-cache/original` absent on this RDP |
| B05 | no_placeholder: 85 findings (44 blocker + 41 warning) | REMAINING | **CLOSED** | refreshed `no_placeholder` PASS: strict scan rc 0, 0 blockers, 0 warnings, 0 findings, 0/10 rules, 292 files; live strict scan PASS; only row that flips CLOSED |
| B06 | p28_runtime: p28 WIP with no report | REMAINING | REMAINING | closure sub-check `p28_report=pass` (`reports/tasks/p28.md` 11,758 B); component BLOCKED by the p28 token false negative |
| B07 | p28_runtime: entry not wired (2/10 source) | REMAINING | REMAINING | closure sub-checks `p28_entry_wired=pass` (`ps4_entry.cpp` 21,405 B contains RuntimeEngine), `entry_audit_evidence_pass=fail` (no PASS/10-of-10 audit artifact; `tools/ps4/p28/agent16/entry_audit.py` absent; `entry_audit_agent16=null`) |
| B08 | p28_runtime: p28 modules absent | REMAINING | REMAINING | closure sub-check `p28_modules=pass`: RuntimeStateTelemetry(7 files), bcs_runtime(4), scene3d(8), bcs_save(8) |
| B09 | p28_runtime: no runtime_engine.* / runtime_entry_v2.md; agent-9 test not integrated | REMAINING | REMAINING | closure sub-checks pass: `runtime_engine.{h,cpp}`; `docs/ps4/runtime_entry_v2.md` 14,105 B; `test_entry_real_flow.cpp`, `test_runtime_entry_flow.cpp`, `test_runtime_real_flow.cpp` on tree |
| B10 | p30_release: v2.1 repack with final p29+p28 runtime required | REMAINING | REMAINING | same as B01; refresh tool p30_release fail-closed BLOCKED |
| B11 | p30_release: p30 `75e5882` unmerged into main | REMAINING | REMAINING | `75e58829e1b0` not ancestor of `origin/main` `71fa26fe62f4` |
| B12 | docs_claims: 0/12 console gates PASS documented | REMAINING | REMAINING | truth gate rc 3 `PENDING` 0 pass/12 pending; docs console_gates 0/12 |
| B13 | docs_claims: reconciliation branch-local; origin/main stale | REMAINING | REMAINING | candidate `32c85930` not ancestor of `origin/main` `71fa26fe62f4`; docs_claims BLOCKED (6 blockers; `WAVE5_NOT_ON_TREE` triggered solely by absent `RELEASE_NOTES.md`) |
| B14 | docs_claims: 66-items dispositions (37 partial, 7 open, 9 branch-only, 6 hw pending) | REMAINING | REMAINING | reconcile rc 0; items_by_disposition hardware_pending 6 / partially_addressed_on_branch 37 / resolved_on_branch 9 / still_open 7 / verified_documented_limitation 7; closure sub-check `docs_dispositions_resolved=unknown` (refreshed docs component has no `details` disposition counts) |
| B15 | docs_claims: wave-5 parity + no-placeholder criteria unmet | REMAINING | REMAINING | no_placeholder now PASS but parity_original still BLOCKED -> REMAINING |

Closure tool verdicts: as-pushed `PRIOR_BLOCKERS_REMAIN` (closed 0 / remaining
15 / unverified 0); refreshed `PRIOR_BLOCKERS_REMAIN` (closed 1 / remaining
14 / unverified 0).

### 5. User crash report — interim `6c411665` vs canonical final `c1d9a22a`

Interim TEST-ONLY package (fleet evidence from independent extractions; peer
agents 6/14/15/17/23/30/42/49/53): payload missing the 3 boot pins, carried
action-policy manifest `1df0c144...` (165,744 B, not uniform720), and embedded
ELF/eboot (`d6942f9a...` per agent-6; rejected a50 upload lineage
`be81fbd2...`) containing host shader path
`C:/Program Files/Git/app0/assets/shaders`; boot slice failed tick 1
`AssetMissing: missing asset: Boot.umap`, trace `8aa089cfd8f274bd`.

Independent verification on the canonical final package (freshly re-run this
session; local copy of official download in
`work/p93_agent45/official_dl/`):

- `python tools/ps4/p95/agent45/verify_crash_closure_agent45.py --uroot
  <extract>/uroot --pkg <official pkg> --json-out
  reports/evidence/p95/agent45/crash_closure/crash_closure_agent45.json`
  -> **PASS 14/14** hard checks:
  - PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`: 2,784,952,320 B, sha256
    `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
    (download page https://gofile.io/d/mIkbc6ge, mirrors shdjU7So /
    bIQhZEZ8; tag `ps4-fake-pkg-v2.1` @ `35e15dee`; metadata in
    `reports/evidence/p93/release_metadata/`; committed p93 artifact verifier
    `reports/evidence/p93/verify_p30_release_v21_artifact.json` PASS 160/160).
  - Extracted uroot 422 files; boot pins present:
    `f65d1295f700...` (`analysis/gameplay/blueprint_probe.json`),
    `f393fbe3eca5...` (`analysis/gameplay/extracted/event_scripts/title.json`),
    `a706f8b9012a...` (`analysis/video/video_inventory.json`).
  - `assets/prepared_movies_manifest.json`: 292,017 B, sha256
    `370f53cf05afeefb...`, `policy=uniform720`, 85 videos; 0 JSON files in
    payload reference stale digest `1df0c144`.
  - `eboot.bin`: 6,904,240 B, sha256 `38ff5b9ef7352b13...`, 0 occurrences of
    `C:/Program Files/Git/app0/assets/shaders`, exactly 1 literal
    `/app0/assets/shaders` (ELF `a1b86d9f9535428e...`, 8,561,560 B, clean
    rebuild of `5ad3c14a` verified in my previous p93 helper season).
- Boot slice with freshly built `dg_boot_slice_cli.exe` (from this session's
  clean build):
  - positive on extracted canonical uroot: rc 0, `ok=true`,
    `reached_title=true`, `final_phase=title`, `ticks=2482`,
    `trace_hash=f476557f2ade1144`, `assets_loaded=12/12`, `logo_played=true`
    (`crash_closure/positive_boot_slice.log`).
  - negative control: hardlink clone of the same uroot minus exactly the 3
    boot pins (422 -> 419 files): rc 1, `ok=false`, `final_phase=error`,
    `ticks=1`, `trace_hash=8aa089cfd8f274bd`, `error_code=AssetMissing`,
    `error=AssetMissing: missing asset: Boot.umap`
    (`crash_closure/negative_boot_slice.log`) — identical crash signature to
    the interim package failure.
- Original-game comparison: `C:/dgps4-cache/original` is NOT present on this
  replacement RDP (`Test-Path` false; cache is not restored across RDPs), so
  I did not re-run extractions from originals here. Committed peer evidence
  against the original shipping build: original
  `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` 151,393,064 B sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`;
  original pak/ucas/utoc anchors `Boot.umap`, `CS_Title_NewGame`,
  `T_PRERENDER_OP_EN`, `T_EVENT_010_090`; original movie inventory inputs ->
  uniform720 manifest 85/85; shipped movies 170/170 match manifest outputs;
  7 shader `.sb` match; original exe U10 gate disassembly at
  `0x144e08212..0x144e08241` matches canonical ELF `a1b86d9f` semantics (U10
  audit PASS 21/21, agent-33 evidence
  `reports/evidence/p93/agent33/p16_delta_elf_exe_audit.json`; original
  extraction evidence from agent-23/agent-15/agent-5 committed under
  `reports/evidence/p93/`). My own re-verification covers payload/ELF/PKG
  bytes, the local canonical PKG hash, and the fresh boot-slice positive and
  negative controls.
- Honest open residuals (NOT fixed in the canonical package):
  1. **PS4 console boot/crash re-test of `c1d9a22a` is PENDING** — all 12
     hardware gates remain PENDING; host boot slice is not hardware evidence.
  2. ELF `a1b86d9f` built with `DG_VIDEO_ENABLE_OPENH264=OFF` (movie decode
     hook null; not on boot/title path). OPENH264=ON variants `8a3b199b`
     (agent-29) / combined `881542f9` (agent-19) exist but were not adopted.
  3. p16 post-closure source delta not in build source `5ad3c14a`; agent-33
     audit shows canonical ELF U10 gate semantically equivalent to original
     exe and the linked delta only `native_can_advance_challenge` —
     source/provenance consistency gap, not a canonical-ELF runtime mismatch.
  4. Repo default `analysis/video/prepared_movies_manifest.json` at branch tip
     is still stale `1df0c144...` (165,744 B); the package's `370f53cf...`
     came from an external agent-30 override. A repo-default rebuild would
     re-embed the stale manifest.
  5. Package provenance: PKG `c1d9a22a` was packaged from `5ad3c14a` data +
     prebuilt ELF; it is not a from-source rebuild of merged candidate
     `32c85930`.
  6. Retracted bad-ELF upload https://gofile.io/d/3riUYlij (`14681c9e...`,
     bad-ELF lineage `be81fbd2...`) must not be distributed.

## Changes

- `tests/assets/test_compile_gameplay_data.py`, `tests/test_bar_runtime.cpp`:
  synced 6 stale pinned hash expectations to refreshed deterministic outputs
  (commit `a44f1921`; identical to owner `ef073ce9` on test files).
- Merge commits on helper branch `agent-45/help-p95`: `3aefc46c`, `6fbdb851`,
  `32c85930`.
- `tools/ps4/p95/agent45/verify_crash_closure_agent45.py`: deterministic
  independent payload/ELF/PKG crash-closure checker (14 checks; exit 0 only on
  all-pass).
- `reports/evidence/p95/agent45/rerun_as_pushed/`: rerun tool outputs on the
  as-pushed tree (`summary.md`, `p95_rerun_summary.json`,
  `p95_blocker_closure.json`, `final_verdict.json`, `truth_gate.json`,
  `p30_reference_verify.json`, `wave5_no_placeholders.json`,
  `host_build_ctest_full.log`, `rerun_console.log`).
- `reports/evidence/p95/agent45/refresh/`: selected outputs of the fresh
  evidence refresh (`components.json`, `final_verdict.json` (refresh verdict),
  `evidence_manifest.json`, `refresh_run_agent4.json`, `host_build_ctest.json`,
  `validate_repo_quick.json`, `truth_gate.json`, `wave5_no_placeholders.json`,
  `p28_runtime_audit.json`, `parity_audit_agent4.json`,
  `parity_gate_agent4.json`, `docs_claims_audit_agent4.json`,
  `p34_compare_recheck_agent4.json`, `release_artifacts_status_agent4.json`,
  `p30_reference_verify.json`, `p29_failure_extract.json`,
  `p34_python_failure_extract.json`, `refresh_console.log`). The full 46-file
  refreshed bundle stays out of git in
  `work/p95_a45/wt_refresh/analysis/release_gate/final`. Copied evidence text
  files under `reports/evidence/p95/agent45/` were normalized CRLF -> LF to
  satisfy repo hygiene; raw unnormalized outputs remain in `work/p95_a45/`.
- `reports/evidence/p95/agent45/refreshed_rerun/`: exact rerun of the final
  gate commands against the refreshed bundle on the same source tree
  (`summary.md`, `p95_rerun_summary.json`, `p95_blocker_closure.json`,
  `final_verdict.json`, `truth_gate.json`, `p30_reference_verify.json`,
  `wave5_no_placeholders.json`, `ctest.stdout.txt`, `rerun_console.log`).
- `reports/evidence/p95/agent45/crash_closure/`:
  `crash_closure_agent45.json` + positive/negative boot-slice logs.
- `reports/helpers/p95-agent-45.md`: this report.
- Not modified: `analysis/release_gate/final/**` and other owners' reports on
  this branch; refreshed bundle was only committed on a local throwaway branch
  (`agent-45/p95-refreshed-tmp` @ `2fc52015`, not pushed) for the clean-tree
  rerun.

## Verification

- Merged candidate tree at `32c859307e01aa3fa059b20d18bb33a2e1507e58`; clean
  working tree at each gate run (`git status --porcelain` empty before/after).
- Tool hashes (sha256 prefix): `release_gate.py` `ed806a66007abdd2`;
  `release_truth_gate.py` `da68813ad8baaeea`; `verify_p30_release.py`
  `0a05092b8b6745d5`; `check_wave5_no_placeholders.py` `910d193ea77498c2`;
  `p95_final_gate_rerun_agent4.py` `750f870ca6af709b`;
  `p95_refresh_final_evidence_agent4.py` `8be7ca933f2b329b`;
  `verify_crash_closure_agent45.py` `e4e11ac4e6490783`.
- Raw outputs and exact stdout sha256 values in
  `reports/evidence/p95/agent45/**`; refreshed verdict sha256
  `4b9340fbf086c32d...` (refresh run) and `b7490efcdf63cf79...` (rerun with
  temp commit), both 18 blockers rc 2 BLOCKED.
- Negative controls: stale-evidence detection (4 truthfulness errors from the
  as-pushed rerun; 0 after refresh); 3-boot-pin-removed hardlink clone fails
  `AssetMissing: missing asset: Boot.umap` tick 1 trace `8aa089cfd8f274bd`;
  refreshed-bundle rerun truthfulness_errors 0.
- No hardware/console claim: 12/12 console gates PENDING; `release_gate.py`
  exit 2 on the refreshed candidate; **no RELEASE_READY**.

## Handoff / Next steps

1. **Owner agent-2 / integrator (candidate fixes before any final signoff):**
   - Commit a genuinely refreshed `analysis/release_gate/final` +
     `final_verdict.json` on `agent-2/p95` (current tip `4bf6eace` carries the
     stale p85 bundle; as-pushed gate reports 4 stale-evidence errors). Do not
     silently change component statuses: the refreshed truth is 18 blockers
     and `host_build_tests` FAIL until the items below are fixed.
   - Fix real tree defects reported by the refresh: UTF-8 BOM in
     `analysis/parity/p89_live_capture_a34/run_config.json` (owner commit
     `ed674676`, breaks `json-files`, `asset-pipeline-gate`,
     `asset-pipeline-unittest`); CRLF -> LF in
     `reports/evidence/p93/agent59/a59_a30_copy_verify_fast.json` (p93
     `35e15dee`); split/allowlist the vendored stb changelog "iPhone" lines in
     `tools/ci/audit_repo.py` (`third_party/stb/stb_image.h:7888,7893`);
     refresh `tests/ui/goldens/screen_trees.json` expected hash
     (`cf3ce81b...` vs on-disk `abe9336b...`) in the p18 UI validator; refresh
     the legacy placeholder baseline used by validate_repo `placeholder-gate`;
     refresh p34 committed source hash (`7179a4b9...` -> `80db1c7b...`) after
     the source stabilises; fix the 4 p16 parity harness failures
     (`test_p16_agent38_host.py`/`test_p16_agent38_parity.py`, emit
     `KeyError: 'coins'`); add a real tracked `RELEASE_NOTES.md` (flips
     doc_audit `wave5_deliverables_merged_on_tree`); clean p29 STALE-10/11/13
     doc wording (`docs/ps4/release_signoff.md:57,78`,
     `docs/ps4/runtime_constraints.md:10`).
   - Fix refresh-tool false negatives or document them: p28
     `entry_has_console_command_support` token check (source uses
     `console_commands_check` + `src/core/cli.cpp:140
     --console-commands-check`); merge/run `tools/ps4/p28/agent16/entry_audit.py`
     and commit a PASS entry-audit evidence artifact; wire independently
     verified v2.1 artifact evidence into `release_artifacts`/`p30_release`
     (agent-40) or keep fail-closed and cite this report; expose disposition
     counts in the refreshed docs_claims details so closure B14 is
     evaluable.
2. **Artifact follow-up (new build required):** decide OPENH264 ON ELF
   (`8a3b199b`/`881542f9`) and p16 delta inclusion (`9f39fd06`), commit the
   canonical `uniform720` manifest `370f53cf...` as the repo default
   (current tracked `analysis/video/prepared_movies_manifest.json` is still
   stale `1df0c144...`), rebuild from the final source tip, re-run
   p30/live/agent-12 verification + boot-slice + console tests.
3. **Console QA:** install canonical `c1d9a22a...` from
   https://gofile.io/d/mIkbc6ge (mirrors `shdjU7So`, `bIQhZEZ8`) on PS4,
   confirm the crash is gone and boot reaches title, then run the 12
   `device_run.py` gates. Do not sign any gate without console evidence.
4. **Main integration:** `origin/main` (`71fa26fe`) still lacks p30/p93/p95
   and p95 `75e58829`; coordinate an integrator merge only after refreshed
   evidence and truthful sign-off/handoff are in place (B11/B13).
5. Keep B05 closure in mind: live strict wave-5 placeholder scan is PASS
   (0 findings / 292 files, was 85 findings at p85); any report still quoting
   85 findings must be refreshed.
