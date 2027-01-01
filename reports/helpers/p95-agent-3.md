# p95 — Final release-gate rerun & truthful signoff refresh (HELPER agent-3)

## Summary

**Verdict: BLOCKED — NOT RELEASE_READY.** I independently reran the final release
gate on p95 candidate tip `origin/agent-2/p95` =
`393df311c31d61910f020ac22d059e5ecaea4d24` (tree label
`p95 helper agent-3 candidate 393df311`), using a fresh fail-closed evidence
refresh plus direct gate commands, and I did not rubber-stamp any claim.

- Fresh `release_gate.py` on the refreshed evidence bundle exits **2 (BLOCKED)**,
  `release_ready=false`, `host_checks_passed=false`, **20 blockers**
  (`analysis/ps4/p95/agent3/gate_refreshed_exact_verdict.json`,
  `gate_refreshed_exact.log`). The committed (stale) evidence bundle also exits
  **2 (BLOCKED)**, with 15 stale blockers
  (`gate_committed_bundle_verdict.json`).
- Fresh host build compiles (`rc=0`, 658 steps) but **ctest is 197/198, 1 FAIL**
  (`#95 dg_bar_runtime_tests`, exit code 8), **p34 Python tests 46/47**, and
  `validate_repo.py --quick` reports 45 checks: 27 pass / 8 fail / 10 skipped
  (6 failures flagged unexpected by the refresh gate). The regression was
  introduced by `393df311`'s pin refresh (hardcoded old pins in tests and stale
  generated UI outputs).
- `release_truth_gate.py` exits **3 (pending)**: 12/12 console gates PENDING,
  0 PASS, 0 FAIL, 0 truth errors. `verify_p30_release.py --reference-dir
  analysis\bundle_v2` exits **0, 37/37 PASS** (host-local reference only).
  `check_wave5_no_placeholders.py --strict` exits **0, 0 findings**.
- The user PS4 crash from the interim test package (`6c411665…`) is
  root-caused and **fixed at package-content/host-closure level** in the final
  v2.1 package (`c1d9a22a…`, tag `ps4-fake-pkg-v2.1` @ `35e15dee`), which I
  cross-checked against local a44 metadata (byte-identical metadata, 3 boot pins
  present, uniform720 manifest `370f53cf…`, stale `1df0c144…` absent). However
  **no PS4 hardware run exists** (console crash closure PENDING), the final ELF
  was built with OpenH264 **OFF**, and the tag commit is **not an ancestor of**
  candidate `393df311` (it was built from `5ad3c14a` and the tag tree lacks p87
  and p16 changes). So the crash cannot be claimed console-verified, and the
  final package is not the evaluated candidate tree.

## Findings

### F1 — Exact gate results (candidate `393df311`, refreshed bundle)

| Component | Committed bundle gate | Refreshed exact gate |
|---|---|---|
| `evidence_integrity` | PASS | PASS (43 files, anchored) |
| `host_build_tests` | PASS (stale) | **FAIL** |
| `release_artifacts` | BLOCKED | BLOCKED |
| `parity_original` | BLOCKED | BLOCKED |
| `no_placeholder` | **FAIL** (stale 44+41 findings) | **PASS** (fresh, 0 findings) |
| `device_evaluator_machinery` | PASS | PASS (selftest 116/116) |
| `signoff_truth` | PASS | PASS (truthful pending 12/12) |
| `release_pipeline` | PASS | PASS |
| `p28_runtime` | BLOCKED | BLOCKED (5/6 checks) |
| `p29_device_markers` | PASS | **FAIL** (5 PASS / 1 FAIL) |
| `p30_release` | BLOCKED | BLOCKED |
| `p31_hardware_attempt` | PASS | PASS (12 gates PENDING, truthful) |
| `p34_performance` | PASS | **FAIL** (1/47 Python test) |
| `docs_claims` | BLOCKED | BLOCKED (7 blockers) |

Overall refreshed verdict: `status=BLOCKED`, `exit_code=2`,
`release_ready=false`, `host_checks_passed=false`, 20 blockers, console gates
`pass=0 pending=12 fail=0 record_complete=false run_dir_verified=false`
(generated `2027-01-01T01:14:49Z`). The full 20-blocker list is in
`gate_refreshed_exact_verdict.json` and `gate_refreshed_exact.log`.

Concrete blockers:
- **host_build_tests**: `host ctest failed rc=1 failed=1/198`; `p34_python_tests
  not OK rc=1 ran=47 failures=1 errors=0`; `validate_repo.py --quick unexpected
  failures: ['json-files', 'asset-pipeline-gate', 'asset-pipeline-unittest',
  'ui-recovery-validate', 'parity-harness-tests', 'placeholder-gate']`
  (`refreshed_host_build_ctest.json`,
  `refreshed_validate_repo_quick_summary.json`, `direct_ctest_393df311.log`,
  `p34_python_failure.log`).
- **p29_device_markers**: `verify_p29.py --ref HEAD` rc=1, overall FAIL, 5
  PASS / 1 FAIL. Failing check `docs_stale_contract`: 12 resolved, 3 p29-owned
  staleness failures (`STALE-10 docs/ps4/release_signoff.md:71`, `STALE-11
  docs/ps4/release_signoff.md:50`, `STALE-13
  docs/ps4/runtime_constraints.md:10`) and 1 shared-owner pending (`STALE-16
  scripts/ps4/device/device_run.py:58`) (`refreshed_p29_failing_check.json`).
- **p28_runtime**: `entry_has_console_command_support` — `src/ps4_app/ps4_entry.cpp`
  lacks `console-commands-check` / `simulate-fatal` tokens; agent-16 entry audit
  absent (`refreshed_p28_runtime_audit.json`).
- **parity_original**: parity gate rc=1 `pass=false coverage_ok=true
  require_original=true gate_entries_passed=6 gate_entries_failed=0
  host_smoke_ok=false`; `analysis/parity/p89_port_vs_original.json` verdict
  `ORIGINAL_PARITY_GAP` — exact-profile diffs 0/6, runtime-profile diffs 0/6,
  semantic matches 0/6, port screenshots 0 vs original 66
  (`refreshed_parity_audit.json`).
- **release_artifacts / p30_release**: fail-closed because the refresh did not
  re-download published assets; host-local `verify_p30_release.py` reference
  mode PASS 37/37 (`refreshed_p30_reference_verify.json`,
  `refreshed_release_artifacts_status.json`).
- **docs_claims** (7 blockers): `WAVE5_NOT_ON_TREE`; `OPEN_GAPS_ON_MAIN`
  (66 placeholder/unknown items, 11 partial subsystems);
  `HARDWARE_PENDING` (12/12 PENDING); `reconcile_release_gaps_agent11.py
  --check` drift (e.g. `docs/RELEASE_GAPS.md` pinned 150,047 B vs actual 83,018
  B, sha `8cbd26f2…` vs `3f21ad71…`); parity unmet; doc audit
  `wave5_deliverables_merged_on_tree=false`.
- **truth gate**: `status=pending`, `exit_code=3`, 0 PASS / 12 PENDING / 0 FAIL,
  `truth_error_count=0`, static markers all covered
  (`refreshed_truth_gate.json`). Pending gates: boot, gnm_firstlight, ui_2d,
  audio, video, pad, saves, telemetry_fatal, console_commands, cleanup,
  evidence_manifest, workflow_evaluation/evaluation.

### F2 — New regressions introduced by `393df311` (with verified remediation)

`393df311` changed 26 files (`data/gameplay/*.json` + `gameplay_fragment.json`)
to refresh source pins; it did not run ctest or the asset/UI tests.

1. **ctest #95 `dg_bar_runtime_tests` FAIL**: `FAIL
   ./tests/test_bar_runtime.cpp:247: mutation target not found in config:
   "censusSha256":"abc96512…"`; 6/7 subtests pass. Cause: hardcoded old pin at
   `tests/test_bar_runtime.cpp:496`; new `data/gameplay/config.json` pins
   `source.censusSha256=bd61f6a7…`, `extractedIndexSha256=1163b513…`. Direct
   full ctest after reverting fixes: **197/198, rc=8** (`direct_ctest_393df311.log`).
2. **Asset Python tests 4/22 FAIL** (`tests/assets/test_compile_gameplay_data.py`):
   four old pins/expectations (`6d350bec…`, `abc96512…`, `7599992a…`,
   `d1ce65b0…`, `97069611…`). Baseline `5ad3c14a` has a different failure set
   (5 failures of 22, including `test_check_cli_succeeds` drift); candidate tip
   makes `compile_gameplay_data.py --check` pass (**rc=0**, "check ok: 25
   datasets, index, and fragment match expected bytes (index ce1c8587cbdf,
   fragment 75ca8457adcf)") while baseline is **rc=1 dataset drift**
   (`compile_gameplay_check_candidate_393df311.log`,
   `compile_gameplay_check_baseline_5ad3c14a.log`).
3. **`validate_ui_recovery.py` 32/33 FAIL** (`determinism-build` mismatch
   `screen_trees.json` expected `cf3ce81b…`, on disk `abe9336b…`). Baseline
   `5ad3c14a` PASS 33/33. Cause: `tips.json` pin refresh changes UI generator
   input digest.

**Remediation verified on the candidate tree** (`proposed_test_pin_fix_full.diff`):
update the hardcoded pins in `tests/test_bar_runtime.cpp` (1 line) and
`tests/assets/test_compile_gameplay_data.py` (6 lines, including data pack bytes
`733904`), and regenerate UI outputs with `tools\ui\build_recovered_ui_flow.py`
+ `tools\ui\render_recovered_ui_flow_doc.py`. Results: `dg_bar_runtime_tests`
targeted ctest **1/1 PASS** (`fix_verification_bar_ctest.log`); asset tests
**22/22 OK** (`fix_verification_compile_gameplay_tests.log`); UI validator
**33/33 PASS** (`fix_verification_ui_regen.log`,
`fix_verification_ui_validate.log`). The worktree was then reverted to the clean
`393df311` state and the full ctest re-run confirmed 197/198 (no candidate
changes were made by agent-3). Baseline-vs-candidate comparisons are in
`regression_baseline_comparison.json`.

**Pre-existing failures exposed by the fresh refresh (not caused by `393df311`):**
`test_p34_ps4_build_evidence.test_source_hash_matches_current_source` fails on
both `5ad3c14a` and `393df311`: `analysis/perf/p34_ps4_build_evidence.json`
records `src/render/software_backend.cpp` sha256 `80db1c7b…` / 33,475 B, actual
is `7179a4b9…` / 33,526 B (`p34_python_failure.log`); parity p16 unit suites fail
4/18 on baseline too; `analysis/parity/p89_live_capture_a34/run_config.json`
has a UTF-8 BOM on both trees (breaks `json-files`, `asset-pipeline-gate`,
`asset-pipeline-unittest`); `placeholder_scan.py --gate --strict-stale` fails on
both because its baseline is stale.

### F3 — U10 logic mismatch vs original exe (independent disassembly + probe)

Disassembled the original shipping exe
(`…\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`) at file
offset `0x4e07770`, VA `0x144e08170`; key U10 sequence at
`0x144e08212..0x144e0823f` (`u10_orig_exe_disasm.txt`): 32-bit `inc eax` wrap of
`win+1`, signed `< 1` fail, sign-extended `win+1 + rounds` in 64-bit, compared
against sign-extended `required_wins`. Candidate `393df311`
`src/gameplay/search_collection.cpp` blob `92c5a480…` gives
`overflow_sum_win2147483646_r2_req10 cpp=1 native=0 MISMATCH` (3 other vectors
MATCH) (`u10_probe.cpp`, `u10_probe_candidate_393df311.txt`,
`u10_evidence.json`). The p16 post-closure tree `7fbce423`
(`search_collection.cpp` blob `5227ec73…`, adds `search_native_rules.{h,cpp}`)
gives 4/4 MATCH (`u10_probe_fixed_7fbce423.txt`,
`u10_fixed_delta_search_collection.diff`). Neither `393df311` nor the v2.1 tag
tree contains the p16 delta; the p93 report admits this as a residual gap.

### F4 — P95-30 original-logic cross-review rerun

`python tools\gameplay\p95_agent1_original_crossreview.py --root .` on
`393df311`: **rc=0, verdict PASS, 14 PASS / 2 WARN / 0 FAIL** (stale-pin FAILs
from the prior run are fixed) (`crossreview_393df311.json`). Remaining WARNs:
the session never advances `game_level_index`; `MultiplyCostCoin` is stacked
after native `GetRerollCost` instead of using `price_scale` at `+0x39c`.

### F5 — Gameplay data provenance drift between artifact stage and candidate tip

`uroot_stage_gameplay_compare.txt`: canonical a44 extracted payload stage
`data/gameplay` equals `5ad3c14a` on **26/26** dataset blobs, but matches
`393df311` on only **1/26** (`r03_bundle.json`, unchanged). `gameplay_pin_drift.json`:
after stripping embedded `source`/`sha256` pins, **25/26** datasets are
semantically equal between `5ad3c14a` and `393df311`; only `diagnostics.json`
differs and solely in its embedded census/extracted pin values. Net: game data
content is unchanged, but the final v2.1 PKG stage carries the old source pins
(its `compile_gameplay_data --check` on `5ad3c14a` fails rc=1 drift), while the
candidate tip carries the new pins and passes `--check` but breaks the old
hardcoded tests/UI goldens. The artifact stage and the candidate tree must be
reconciled and rebuilt.

### F6 — Release tag `ps4-fake-pkg-v2.1` (@ `35e15dee`) discovered; unmerged and not the candidate

- Tag `refs/tags/ps4-fake-pkg-v2.1` -> commit
  `35e15deebadc136b9ad76ed51be3d407c6d2afa2` (agent-51, Fri Jan 1 00:59:59 2027
  +0000). `origin/agent-51/p93` is at `d8d0a25f…` (adds report documenting gaps).
  The tag **is not an ancestor of** `393df311`; merge-base is
  `a8fc9f2a99a2a44a6eb0f12235395ec40e551abf`. The tag tree lacks both
  `src/gameplay/p87_agent43_fam_level_state.cpp` and
  `src/gameplay/search_native_rules.cpp`. Tag `verify_p30_release.py` is 1,954
  lines (candidate 1,556) and its test file 882 lines (candidate 743)
  (`v21_tag_and_package_evidence.json`).
- Tag `final_delivery.json` / committed evidence: single-file PKG
  `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,784,952,320 B, sha256
  `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, md5
  `2ff15c6578807a96f54cb398f18ca41a`, embedded ELF
  `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
  (8,561,560 B), eboot `38ff5b9e…`, 321 extra asset files; committed
  `verify_p30_release_v21_artifact.json` **160/160 PASS** and
  `live_release_verification_v21.json` **64/64 PASS** (committed tag evidence
  only — agent-3 did not re-download/extract the 2.78 GB PKG).
- Local a44 metadata (`work\incoming\a44`) is byte-identical to the tag's
  committed release metadata: `package-report.json` sha256
  `acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51`
  (272,190 B), `build-info.txt` sha256
  `2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc`
  (2,776 B). `build-info` records `package_mode=full`, `split_release=0`,
  `prepared_movies_manifest_sha256=370f53cf…`, `extra_file_count=321`,
  `extra_file_list_count=313`, `pkg_validate` 28 OK / 0 fail, `pkg_extract`
  421/421 matched, 14 listentries.
- Local a44 package-report staging (`423` files = 96 assets + 321 extras + app
  entries) **contains all 3 boot-required pins** with expected hashes:
  `analysis/gameplay/blueprint_probe.json` 119,926 B `f65d1295…`,
  `analysis/gameplay/extracted/event_scripts/title.json` 8,457 B
  `f393fbe3…`, `analysis/video/video_inventory.json` 491,557 B `a706f8b9…`.
  The uniform720 manifest sha256 `370f53cf…` is present in staging; the stale
  action-policy manifest `1df0c144…` does not appear in the package report.
- Local a44 ELF (`drunken_goddess.elf`, 8,561,560 B, sha256 `a1b86d9f…`) scan:
  `welscreatedecoder` 0, `avcodec` 0, `libdg_openh264` 0, `C:/Program Files/Git`
  0, `C:/` strings 0, `/app0/assets/shaders` 1 (clean app0 path), `PS4 decode
  hook factory returned null` 1. This matches the p93 report: **OpenH264 OFF**
  in the final ELF (movies are catalogued but cannot decode on console; ON
  variant `8a3b199b…`/9,092,056 B from agent-29 and combined `881542f9` were
  not adopted). The p93 report also records the tracked default
  `analysis/video/prepared_movies_manifest.json` is still stale `1df0c144…`
  (final PKG carries `370f53cf…` only via an external override + external
  313-row TSV), and that the post-p16 successor PKG `515bfc8f` (ELF `9f39fd06`)
  was not adopted. Rebuilding from repo defaults would re-embed the stale
  manifest.

### F7 — User PS4 crash closure status (truthful)

Per the interim package analysis recorded in p93 commit `35e15dee` /
`d8d0a25f` (`reports/tasks/p93.md`): the interim package
`TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` (sha256 `6c411665…`)
extracted 415/421 files, had 318/321 extras, was missing the 3 boot pins above,
and carried the stale `1df0c144…` movie manifest; the host boot slice failed
`AssetMissing: Boot.umap`, and adding the 3 pins reached title (12/12 checks,
2,482 ticks). The final a44 uroot closure evidence reports 50/50 checks, boot
reaches title, and the negative control missing 3 pins fails `Boot.umap`.

Independent checks I actually performed: local a44 metadata hashes equal the tag
metadata; all 3 pins are in the package report's staged files with exact
hashes; uniform720 `370f53cf…` is present and stale `1df0c144…` absent; the
final ELF matches `a1b86d9f…` and has a clean `/app0/assets/shaders` path. I did
**not** re-download or extract the 2.78 GB PKG, and **no PS4 hardware boot/title
run of the final package exists** (all 12 console gates PENDING). The user crash
is therefore fixed at package-content/host-closure level per matching metadata
and committed evidence, but **PS4 console confirmation remains PENDING**; and
the final v2.1 package is built from `5ad3c14a`, not the evaluated candidate
`393df311`, so it does not satisfy "verified in the final candidate" either.

## Changes

Added helper evidence bundle `analysis/ps4/p95/agent3/` (32 small JSON/text
files, no original game binaries/media) and this report. No changes to
production code, tests, or the p95 owner branch were committed by agent-3; the
proposed test/UI fix was verified then reverted.

Evidence files (all referenced above):

| File | Contents |
|---|---|
| `gate_refreshed_exact_verdict.json` | Exact `release_gate.py` JSON output on refreshed bundle (BLOCKED rc=2, 20 blockers) |
| `gate_refreshed_exact.log` | Exact `release_gate.py` console output |
| `gate_committed_bundle_verdict.json` | Gate output on committed (stale) evidence bundle (BLOCKED rc=2, 15 blockers) |
| `refreshed_truth_gate.json` | Fresh `release_truth_gate.py` output (rc=3, 12/12 PENDING, 0 truth errors) |
| `refreshed_p30_reference_verify.json` | Fresh P30 reference verification (PASS 37/37) |
| `refreshed_placeholders_strict.json` | Fresh wave-5 strict placeholder scan (PASS, 0 findings, 292 files) |
| `refreshed_host_build_ctest.json` | Refresh host build + ctest + Python test results |
| `refreshed_validate_repo_quick_summary.json` | `validate_repo.py --quick` 45-check summary and failure detail |
| `refreshed_p29_failing_check.json` | p29 FAIL check extract (3 stale docs + 1 shared pending) |
| `refreshed_parity_audit.json` | Parity audit (gate fail, ORIGINAL_PARITY_GAP) |
| `refreshed_p28_runtime_audit.json` | p28 runtime audit (missing console command tokens) |
| `refreshed_release_artifacts_status.json` | Release artifacts status (BLOCKED fail-closed) |
| `direct_ctest_393df311.log` | Direct ctest full run on clean `393df311` build (197/198, #95 fail, rc=8) |
| `p34_python_failure.log` | Direct 47-test p34 Python run (1 failure: stale software_backend hash) |
| `proposed_test_pin_fix_full.diff` | Verified owner fix diff for pin-refresh test/UI breakage |
| `fix_verification_bar_ctest.log` | `dg_bar_runtime_tests` PASS after proposed test fix |
| `fix_verification_compile_gameplay_tests.log` | Asset Python tests 22/22 OK after proposed fix |
| `fix_verification_ui_regen.log` | UI generator regeneration output on candidate |
| `fix_verification_ui_validate.log` | UI validator 33/33 PASS after regeneration |
| `regression_baseline_comparison.json` | Baseline `5ad3c14a` vs candidate `393df311` test comparisons |
| `compile_gameplay_check_baseline_5ad3c14a.log` | Baseline `compile_gameplay_data.py --check` rc=1 drift |
| `compile_gameplay_check_candidate_393df311.log` | Candidate `--check` rc=0 ok (index ce1c8587, fragment 75ca8457) |
| `gameplay_pin_drift.json` | Per-dataset semantic/pin drift between `5ad3c14a` and `393df311` |
| `uroot_stage_gameplay_compare.txt` | Canonical a44 stage vs `5ad3c14a`/`393df311` blob comparison (26/26 vs 1/26) |
| `crossreview_393df311.json` | P95-30 original-logic cross-review rerun (14 PASS / 2 WARN / 0 FAIL) |
| `u10_evidence.json` | U10 original-exe/probe summary (exe hash, VAs, blob hashes, results) |
| `u10_orig_exe_disasm.txt` | Original shipping exe disassembly window `0x144e08170..` |
| `u10_probe.cpp` | Probe source comparing candidate C++ vs native semantics |
| `u10_probe_candidate_393df311.txt` | Candidate probe output (one MISMATCH) |
| `u10_probe_fixed_7fbce423.txt` | Fixed p16 probe output (4/4 MATCH) |
| `u10_fixed_delta_search_collection.diff` | `393df311..7fbce423` search_collection.cpp delta |
| `v21_tag_and_package_evidence.json` | Tag v2.1 refs/ancestry/tree checks, metadata parity, boot pins, ELF scan, crash assessment |

## Verification

Commands run from clean worktrees `work\wt_p95a3` (`393df311`) and
`work\wt_5ad3` (`5ad3c14a`), plus `repo` at `71fa26fe` (main) for refs:

1. Refresh (agent-4 fail-closed tool) — **rc=0**, inner gate **rc=2**:
   `python -X utf8 tools\ps4\release_gate\p95_refresh_final_evidence_agent4.py
   --repo-root C:\dgps4-a3\work\wt_p95a3 --out-dir analysis/release_gate/final
   --tree-label "p95 helper agent-3 candidate 393df311" --build-dir
   C:\dgps4-a3\work\build_p95a3 --run-gate --verdict-out
   C:\dgps4-a3\work\p95a3_out\gate_refreshed.json`
   (rebuilt host: build rc=0, 658 steps, 488.4 s; ctest 197/198; 43 evidence
   files anchored).
2. Exact gate — **rc=2 BLOCKED**:
   `python -X utf8 tools\ps4\release_gate\release_gate.py --root .
   --evidence-dir analysis\release_gate\final --json-out
   C:\dgps4-a3\work\p95a3_out\final_verdict.json --tree-label "p95 helper
   agent-3 candidate 393df311 refreshed"`
   (`final_verdict.json` sha256
   `1d94c5bb5ce0f6522bdfe320fa41ed1a47ec07375af6316f57e322644c1df5d7`).
3. `python -X utf8 tools\ci\release_truth_gate.py --root . --out
   C:\...\truth_gate_refreshed.json --md C:\...\truth_gate_refreshed.md` —
   **rc=3**, status pending, 12/12 console gates PENDING, truth errors 0
   (sha256 `30060b1418b471e7…`).
4. `python -X utf8 tools\ps4\release_gate\verify_p30_release.py
   --reference-dir analysis\bundle_v2 --json-out C:\...\p30_ref_refreshed.json`
   — **rc=0**, `[p30-verify] PASS mode=reference checks=37/37 failed=0
   errors=0 warnings=0` (sha256 `9861e60766ccc79e…`).
5. `python -X utf8 tools\ci\check_wave5_no_placeholders.py --root . --strict
   --json-out C:\...\placeholders_strict_refreshed.json` — **rc=0**,
   `Summary: status=PASS blockers=0 warnings=0 findings=0 rules_triggered=0/10
   files_scanned=292 strict=True` (sha256 `a0d6cbb85f6409db…`).
6. Direct ctest: `cmake --build C:\dgps4-a3\work\build_p95a3 --target
   dg_bar_runtime_tests` + `ctest --test-dir C:\dgps4-a3\work\build_p95a3 -C
   Release --output-on-failure` — **rc=8**, 197/198, 99% tests passed, 1 failed
   (#95 `dg_bar_runtime_tests`), log sha256 `52ac810b4dcd0969…`.
7. p34 direct Python suite — rc=1, 47 tests, 1 failure; p34 compare recheck
   hash match (`c36220d8b9ad1cc8…` committed == generated).
8. Proposed fix verification (applied to worktree, then reverted):
   `dg_bar_runtime_tests` 1/1 PASS; `test_compile_gameplay_data` 22/22 OK; UI
   `validate_ui_recovery.py` 33/33 PASS after `build_recovered_ui_flow.py` +
   `render_recovered_ui_flow_doc.py`. Full ctest after revert 197/198.
9. Baseline comparisons on `5ad3c14a` (separate worktree): `test_compile_gameplay_data`
   failed 5/22; `compile_gameplay_data --check` rc=1 drift; p34 suite failed
   1/47 (same test); UI validator 33/33 PASS; parity p16 suites failed 4/18;
   placeholder gate strict-stale rc=1.
10. U10 probe: compiled `u10_probe.cpp` against candidate and fixed
    `search_collection.{h,cpp}`; candidate one MISMATCH, fixed 4/4 MATCH;
    original exe window disassembled with objdump (`disasm_u10.py`).
11. Cross-review rerun: `python -X utf8
    tools\gameplay\p95_agent1_original_crossreview.py --root . --json-out
    C:\...\crossreview_393df311.json` — rc=0, PASS 14/2/0 (sha256
    `11c9fa0bb127cf20…`).
12. Cross-check tag metadata: `git show 35e15dee:reports/evidence/p93/release_metadata/{package-report.json,build-info.txt}`
    compared byte-for-byte with local a44 files — equal (`acecfb6f…`,
    `2f973fc0…`); local ELF byte scan produced counts recorded in
    `v21_tag_and_package_evidence.json`.

## Handoff / Next steps

Owner (`agent-2`) and integrator must keep p95 **BLOCKED / NOT RELEASE_READY**
until the following are done and the refresh gate reruns clean:

1. Fix the pin-refresh regressions: apply `proposed_test_pin_fix_full.diff`
   (or equivalent test assertions), regenerate UI outputs + doc, and add
   `test_bar_runtime`/asset/UI tests to the owner's pin-refresh checklist.
2. Adopt the final v2.1 release work: merge tag commit `35e15dee` (or branch
   `agent-51/p93` @ `d8d0a25f`) into the final candidate so the new single-file
   `verify_p30_release.py` and release evidence are present; resolve the
   provenance mismatch (tag tree lacks p87/p16 while artifact source_commit is
   `5ad3c14a`), and reconcile `data/gameplay` pins between the canonical stage
   and the candidate tree before rebuilding the PKG.
3. Adopt p16 delta `7fbce423` (`b713d4ef`): U10 wrap/64-bit fix verified against
   the original exe, plus `search_native_rules` U11/U18/U19; re-run the p16
   parity suites (currently 4/18 fail on baseline).
4. Build a final ELF with OpenH264 ON (or another real video decode path) and
   verify movies; commit the canonical uniform720 manifest `370f53cf…` + 313-row
   extra-file TSV into the repo and pin them as build defaults (remove reliance
   on external overrides; stale repo default `1df0c144…` would regress rebuild).
5. Fix remaining refreshed blockers: regenerate
   `analysis/perf/p34_ps4_build_evidence.json` against actual
   `src/render/software_backend.cpp` (`7179a4b9…`/33,526 B); fix p29 stale doc
   anchors (`release_signoff.md:50,71`, `runtime_constraints.md:10`) and shared
   `device_run.py:58`; add `console-commands-check`/`simulate-fatal` tokens to
   `src/ps4_app/ps4_entry.cpp` (p28); resolve `ORIGINAL_PARITY_GAP` (p89
   original-vs-port replays/screenshots); fix BOM in
   `analysis/parity/p89_live_capture_a34/run_config.json`; refresh stale
   placeholder scan baseline; merge wave-5 deliverables to main and reconcile
   `docs/RELEASE_GAPS.md` baseline drift.
6. Produce and publish a final PKG from the reconciled candidate, run the tag's
   single-file P30 verifier (160+ checks) and a fresh live download verifier
   (not only committed tag evidence), then run the **12 PS4 console gates on
   real hardware** (boot/GNM/UI/audio/video/pad/saves/telemetry/commands/
   cleanup/evidence/workflow). The user's crash closure must be confirmed on
   console; until then crash closure remains PENDING and the final package must
   not be signed off `RELEASE_READY`.
7. Rerun `p95_refresh_final_evidence_agent4.py` + exact `release_gate.py`,
   `release_truth_gate.py`, `verify_p30_release.py`,
   `check_wave5_no_placeholders.py --strict`, and ctest; only exit 0 with 0
   blockers and truthful PASS evidence supports `RELEASE_READY`.
