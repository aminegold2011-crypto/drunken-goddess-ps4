# p95 — Final release-gate rerun & truthful signoff refresh (helper agent-33)

## Summary

**VERDICT: BLOCKED — NOT RELEASE_READY.** I independently rebuilt the gate evidence on
the latest pushed p95 owner candidate `origin/agent-2/p95` @
`a900566a502579624460917ada274978ec62195b` in a clean detached worktree (the committed
`analysis/release_gate/final` bundle on that tree is stale p85 evidence), ran the exact
`tools/ps4/release_gate/release_gate.py`, and audited the p88 UI parity slice plus ELF
shader-path/package claims.

- Exact fresh gate result: **rc=2 BLOCKED**, `release_ready=False`, **19 blockers**
  (vs 15 on the stale p85 bundle), **0/12 console gates PASS (12 PENDING)**, components
  **6 PASS / 3 FAIL / 5 BLOCKED** (14 total). Evidence integrity PASS, anchored, 45
  manifest files after my additive p88 audit annex; annex changed **zero** statuses and
  **zero** blockers (pre/post blocker lists byte-identical).
- Host build is healthy on the candidate: clean Release build rc=0 (655 steps, 700.359 s),
  **ctest 197/197 passed**. Gate FAILs/blockers come from real outstanding content:
  p34 Python tests 46/47 (1 failure), `validate_repo.py --quick` 7 FAIL (incl. one JSON
  with UTF-8 BOM on the candidate tree), `p28_runtime` missing console-command tokens in
  `ps4_entry.cpp`, p29 verify FAIL, docs claims / wave-5 deliverable integration absent
  from `origin/main`, and parity/artifacts/console hardware not closed.
- p88 UI parity is wired into the candidate tree (head `b9c4a242` and merge `a87c2015`
  are both ancestors; pinned evidence hashes match; 19/20 key files identical, only
  `src/ui/real/real_screen_renderer.cpp` changed later by p90) but parity remains
  **BLOCKED: 0/57 full-frame PASS, 4 UI_NEAR_MATCH, 53 UI_RESIDUAL, 9 no_port_scenario**,
  with 6 explicit p88 blockers. I wired a p88 audit annex additively into the refreshed
  gate bundle (previously the gate bundle did not cite p88 parity/blockers at all).
- **Crash fix is NOT verified in any published package.** The gofile interim
  `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` remains non-release and embeds a
  host-mangled shader path (`C:/Program Files/Git/app0/assets/shaders`). A new canonical
  fixed-ELF PKG exists **only locally on agent-30** as of 00:37Z (`c1d9a22a…`,
  2,784,952,320 B, clean ELF `a1b86d9f…` built from helper merge `5ad3c14a`, not from
  `a900566a`); it is not uploaded/published and has no PS4 console verification. No v2.1
  GitHub release/tag exists.
- Delivered 4 reusable helper tools + 19 unit tests and evidence under
  `analysis/release_gate/p95_agent33/`.

## Findings

### 1. Committed bundle is stale; fresh refresh used instead

- On `a900566a`, committed `analysis/release_gate/final/` is the p85 bundle (36 manifest
  files, old ctest 144 vs live 197; earlier rerun produced 4 truthfulness errors and
  0/15 closed blockers), so it must not be used for signoff.
- I refreshed the full evidence bundle with `tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py`
  (sha256 `8be7ca933f2b329bdf8f1fef937310083bacce0e90f11635229d4a89bea5779d`) in clean
  detached worktree `C:\dgps4-a33\wt-p95-refresh-a33` at `a900566a` (`dirty_at_start=false`),
  invoked under `vcvars64.bat`:
  `--repo-root C:\dgps4-a33\wt-p95-refresh-a33 --out-dir analysis/release_gate/final --tree-label "agent33 p95 fresh refresh a900566a" --build-dir C:\dgps4-build-a33\p95-refresh --run-gate --verdict-out C:\dgps4-build-a33\refresh_a33\final_verdict.json`.
  It completed 29 steps and produced 43 bundle entries (45 files with `components.json` +
  `evidence_manifest.json`); pre-annex `components.json` sha `cd0aeb2a…`, manifest sha
  `52fa00bd…`.
- Fresh host build: rc=0, 655 steps, 700.359 s; ctest **197/197 passed, 0 failed**;
  agent51 live-release tests 17/17; agent56 bundle tests 11/11; p34 Python tests
  **46/47 (1 failure)**.
- Fresh `validate_repo.py --quick`: 25 passed / 7 failed / 13 skipped (45 checks). FAIL ids:
  `json-files`, `asset-pipeline-gate`, `asset-pipeline-unittest`, `repo-hygiene-tests`,
  `repo-hygiene-audit`, `parity-harness-tests`, `placeholder-gate`. Root cause observed for
  `json-files`: `analysis/parity/p89_live_capture_a34/run_config.json` starts with a UTF-8
  BOM (`json.load` fails "Unexpected UTF-8 BOM").
- Fresh supporting evidence: `release_truth_gate.py` rc=3 PENDING, 12 pending / 0 PASS /
  0 FAIL, 0 truth errors; strict placeholder scan PASS 0 findings / 290 files;
  `verify_p30_release.py` reference 37/37; p34_compare hash_match=True
  (`c36220d8…`); device evaluator selftest 116/116, agent16 negatives 44/44, agent41
  contract 51/51 CONTRACT_OK, agent35 rc=0, while agent26 gate 36/39 rc=2 and agent58
  44/46 rc=1 are recorded as advisories (component `device_evaluator_machinery` PASS).
  Note the agent26 device-evaluator contract failures: `signoff_status_paragraph_honest_pending`,
  `hardware_evidence_inventory_zero_real_runs`, `packaged_entry_missing_console_gate_markers`.

### 2. Exact fresh gate result (pre-annex and post-annex)

- Pre-annex verdict (`C:\dgps4-build-a33\refresh_a33\final_verdict.json`): **BLOCKED rc=2**,
  release_ready=false, 19 blockers, console 0 pass / 12 pending / 0 fail.
  Component statuses: PASS = `evidence_integrity`, `no_placeholder`,
  `device_evaluator_machinery`, `signoff_truth`, `release_pipeline`, `p31_hardware_attempt`;
  FAIL = `host_build_tests`, `p29_device_markers`, `p34_performance`; BLOCKED =
  `release_artifacts`, `parity_original`, `p28_runtime`, `p30_release`, `docs_claims`.
- The 19 fresh blockers: host_build_tests (p34 suite 46/47; validate_repo unexpected FAILs),
  release_artifacts (0/12 console PASS; no independently re-verified published v2.1 PKG),
  parity_original (gate rc1 pass=false; p89 ORIGINAL_PARITY_GAP: 2 port replays vs 3
  original goldens, exact-profile 0/6, runtime 0/6, semantic 0/6, port screenshots 0 vs
  original 66), p28_runtime (`ps4_entry.cpp` missing console-command/simulate-fatal tokens),
  p29_device_markers (verify_p29 rc1: 5 PASS / 1 FAIL), p30_release (3 blockers: console,
  no published/verified v2.1, repack not verified), p34_performance (1 p34 Python failure),
  docs_claims (7 blockers: 0/12 console, wave-5 integration not proven on tree, 66 open
  gap-register items + 11 partial subsystems, all 12 PENDING, reconcile baseline drift 4
  errors, parity unmet, doc audit wave5_deliverables_merged_on_tree=false).
- The docs blocker text says wave-5 deliverables are not on tree; observed nuance: the
  tree does contain 51 `reports/tasks/p*.md` (incl. `p88.md`), `docs/ps4/runtime_entry_v2.md`,
  and `reports/tasks/p28.md`, but `RELEASE_NOTES.md` and a p95 final report are absent and
  doc_audit_agent8 verdict is BLOCKED_NOT_RELEASE_READY. I report the gate result, not a
  claim that no wave-5 files exist.
- Post-annex rerun (`release_gate.py --root . --evidence-dir analysis/release_gate/final`)
  on the augmented bundle: **rc=2 BLOCKED**, `evidence_integrity` PASS "evidence hashes
  verified (45 file(s), anchored=True)" (components sha `1147657f2e0b7b0c77c8dc9cc69cefa4a0a49fd90f9bcb6e31a9f250db984185`,
  manifest sha `850d4291e80dedc2042ad08d6dbb0c4ad58b7d4806ae363d33cf69ca49a5012a`),
  19 blockers identical to pre-annex, statuses and console counts unchanged.

### 3. Closure status of the 15 prior p85 blockers (B01–B15)

Fresh bundle evidence vs the p85 blocker text (prior baseline: agent-2/p85
`f32138b4`, verdict BLOCKED, 15 blockers):

| id | prior component | status on fresh a900566a bundle | evidence |
|---|---|---|---|
| B01 | release_artifacts | REMAINING | no published v2.1 final-runtime PKG independently re-verified; release_artifacts BLOCKED. Local-only canonical `c1d9a22a` on agent-30 is unpublished and built from `5ad3c14a`, not `a900566a` |
| B02 | release_artifacts | REMAINING | 0/12 console gates PASS, 12 PENDING |
| B03 | parity_original | REMAINING (partial evidence) | parity_original BLOCKED; real originals exist (p89 3 original goldens, p88 66 originals) but exact/runtime/semantic 0/6, port screenshots 0 vs 66, p88 full-frame 0/57 |
| B04 | parity_original | REMAINING (partial) | parity gate tool_present=True manifest_present=True entries=9 (3 original / 6 synthetic), host_smoke_ok=false rc=1; original cache absent on host |
| B05 | no_placeholder | **CLOSED** | fresh strict scan PASS, 0 findings / 290 files, 0 blockers/warnings; live strict gate PASS |
| B06 | p28_runtime | PARTIAL | `reports/tasks/p28.md` present; p28_runtime still BLOCKED (new check: `ps4_entry.cpp` console-command tokens) |
| B07 | p28_runtime | PARTIAL | `ps4_entry.cpp` references RuntimeEngine and binds telemetry, but agent16 entry audit=absent and console-command check fails |
| B08 | p28_runtime | ADDRESSED ON TREE | runtime_engine sources/tests and p28 modules present; component still BLOCKED on entry check |
| B09 | p28_runtime | ADDRESSED ON TREE | `src/ps4_app/runtime_engine.{h,cpp}`, `docs/ps4/runtime_entry_v2.md`, `tests/ps4_app/test_runtime_engine.cpp`, `test_runtime_real_flow.cpp` present |
| B10 | p30_release | REMAINING | no verified/published v2.1 repack; p30_release BLOCKED |
| B11 | p30_release | REMAINING | candidate `a900566a` is not an ancestor of `origin/main` (`f55365a5` observed locally); p30 release still BLOCKED |
| B12 | docs_claims | REMAINING | 0/12 console PASS; 12 PENDING |
| B13 | docs_claims | REMAINING | candidate not on main; docs_claims BLOCKED; `reconcile_release_gaps_agent11.py --check` rc=1 (4 baseline drift errors) |
| B14 | docs_claims | REMAINING | fresh gate: 66 gap-register items + 11 partial subsystems; dispositions 37 partial / 7 still open / 9 branch-only resolved / 6 hardware pending |
| B15 | docs_claims | REMAINING (partial) | placeholder strict now PASS, but parity unmet and docs_claims BLOCKED |

Summary: **1 prior blocker closed (B05), 0 fully closed for runtime/artifacts/docs, 14
remaining (several partially addressed on tree)**. The fresh run yields **19** blockers, so
the old 15-row closure table is not sufficient for signoff; new/exposed blockers include
host_build_tests (p34 46/47, validate_repo 7 FAIL), p28 console-command tokens, p29 FAIL, and
extended docs/claims blockers. Peer reports (agent-27, agent-57) cite 15 blockers from other
rerun paths; my exact fresh refresh + `release_gate.py` run is the evidence recorded here.

### 4. p88 UI parity slice audit + addendum

- Slice provenance on `a900566a`: p88 head `b9c4a2427139fa1deb8a254f97e8cb8e217a3a86` and
  merge `a87c20152e6dba07b0fa8363a75948779113c649` are ancestors; 19/20 key files are
  blob-identical to p88 head; only `src/ui/real/real_screen_renderer.cpp` differs (changed
  by p90). Tracked evidence hashes match pins: `p88_parity.json` 571,117 B
  `9ad5c993…`, `p88_capture_harness.json` 35,666 B `68d8044a…`, `p88_shot_mapping.json`
  37,448 B `b3ff1b05…`; capture harness ok=true, 84 frames, errors=[], failures=[],
  missing-glyph scenarios `settings_basic` 1 and `settings_confirm` 1.
- Parity result: 66 originals (32 p02_golden / 13 p49_boot_title / 21 p49_late_flow, all
  manifest hash checks matched), 57 compared, 9 no_port_scenario, **0/57 full-frame PASS
  (57 FAIL), 4 UI_NEAR_MATCH, 53 UI_RESIDUAL**. Six explicit blockers recorded:
  `p88_b1_ud7_glyph_atlas`, `p88_b2_wb_setting_overlay`, `p88_b3_disabled_continue_style`,
  `p88_b4_title_version_string`, `p88_b5_no_live_backgrounds`, `p88_b6_unmapped_originals`.
- Gate wiring before annex: gate bundle did not document p88 blockers and the
  `parity_original` component evidence did not reference p88 parity; p88 audit 11/14
  checks passed (failed: `p88_gate_bundle_documents_blockers`,
  `p88_gate_parity_component_references_p88`, `p88_port_exe_matches_candidate_build`).
- After additive annex: 13/14 checks pass; only `p88_port_exe_matches_candidate_build`
  fails — the pinned p88 `dg_ui_real_flow_demo.exe` is `f949d6c9…`, while the fresh
  candidate host build at `C:\dgps4-build-a33\p95\bin\dg_ui_real_flow_demo.exe` is 946,688 B
  `87062165…` (p90 changed the demo after p88). This is reported as provenance drift, not
  hidden; p88's `0/57` frames were produced with the p88-head binary.
- Candidate host `dg_ui_tests` = 122/122 PASS (p88 reported 124/124 at p88 head before p90
  removed 2 bitmap-fallback tests). Offline p88 checks from earlier audit: 38 OK (1 skip),
  37 OK, 66 capture shots / 0 errors. Strict placeholder check PASS (0/290).

### 5. ELF shader-path P0 and package state

- New byte-level audit tool verified 5 ELFs copied read-only from agent-30 (see
  `analysis/release_gate/p95_agent33/elf_shader_path_audit.json` and
  `elf_shader_path_audit_notes.md`):
  - **FAIL** `be81fbd2…` (8,424,520 B; used by `p93_a13_final` / `final_a50_out`): 0 clean
    `/app0/assets/shaders` NUL tokens; embeds `C:/Program Files/Git/app0/assets/shaders`;
    3 host tokens.
  - **FAIL** `d6942f9a…` (7,950,664 B; gofile interim `6c411665` package): 0 clean tokens;
    embeds host-mangled shader dir (`C:/Program Files/Git/...`); 4 host tokens.
  - **PASS** `f5f288ed…` (8,424,520 B; ef7b95f4-based fix, used by local a24/a59 PKGs),
    `950c7ed0…` (8,539,832 B; p95 `a900566a` rebuild), `a1b86d9f…` (8,561,560 B; helper
    merge `5ad3c14a` rebuild) — each has exactly 1 NUL-bounded `/app0/assets/shaders` and
    0 host tokens.
- Uniform720 manifest semantic verification: `manifest_a12.json` (292,017 B, sha
  `370f53cf…`) **PASS 12/12**; recomputed pack_digest `a670e088…` matches semantic pin.
  Raw manifest sha is run-volatile and does not match the legacy raw pin (expected).
- Package state as of 00:37Z:
  - Gofile interim `https://gofile.io/d/izfkEH6A`,
    `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`, 2,783,248,384 B, sha
    `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`: **not release**;
    crash root cause (3 missing `/app0` boot files + stale action-policy movie manifest +
    bad shader-path ELF `d6942f9a`) is not fixed in this artifact.
  - New canonical pre-publication PKG on agent-30
    `C:\dgps4-a30\work\p93_a44_final_p95p87\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`:
    **2,784,952,320 B**, sha `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
    magic `7f434e54`, `packaging=ok`, `pkg_validate` 28 OK / 0 FAIL, extract 421/421,
    staging 423 files / 321 extras, `prepared_movies_manifest_sha256=370f53cf…`,
    `split_release=0`, ELF `a1b86d9f…` (I scp'd `out\drunken_goddess.elf` and hashed it
    locally to confirm it is byte-identical to the audited clean ELF), eboot `38ff5b9e…`,
    `reproduce.sh` `repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'`.
    Not uploaded/published as of 00:37Z; GitHub releases latest remains
    `ps4-fake-pkg-v2.0`, no v2.1 tag. It was built from `5ad3c14a` (owner candidate +
    p87 + helper tooling), not from `a900566a`.
  - Older local-only fixed-ELF PKGs: a24 `6a334b32…`, a59 `85696293…` (both ELF F5F288ED,
    ef7b95f4 tree). a13 final `14681c9e…` embeds bad `be81fbd2`. `final_a50_out` packaging
    failed (pkg_validate exit 0xC0000142) with bad `be81fbd2`.
  - Peer-reported caveat (agent-9, #p93 00:36Z, not re-verified by me): `a1b86d9f` has
    `DG_VIDEO_ENABLE_OPENH264=OFF` and `createPs4VideoDecodeHook()` returns null; no
    `preloadMovie`/`play` callers in `src/ps4_app`, so PS4 video/cut-in playback is not
    functional and must be declared PENDING in release notes. Boot/title are not blocked by
    this per that report.
- Other peer advisories at 00:37Z (not independently re-run here): p87 `385fbe40` not merged
  in `a900566a` (helper merges `5ad3c14a` / `522a5058` add it; ctest 198/198); p20 golden
  stale (`3dc12fa8`/`7d65aa32` vs committed `8b579471`); story bundle schema EOL drift
  (agent-8); gameplay source pins stale (agent-1); placeholder ratchet baseline stale
  (agent-37).

## Changes

- `tools/ps4/p95/agent33/p95_p88_ui_parity_audit.py` — audits p88 ancestry, pinned
  evidence hashes, parity/harness/mapping stats, explicit blockers, gate-bundle wiring,
  optional candidate port-exe provenance.
- `tools/ps4/p95/agent33/add_p88_evidence_to_bundle.py` — idempotently adds p88 audit
  JSON/MD to a gate bundle, appends component evidence without changing status/blockers,
  and refreshes `components.json` hash in `evidence_manifest.json` when anchored.
- `tools/ps4/p95/agent33/verify_uniform720_manifest.py` — semantic verifier for the
  uniform720 prepared-movies manifest (format/resolution/pack digest/size/policy).
- `tools/ps4/p95/agent33/audit_elf_shader_path.py` — byte-level ELF audit for NUL-bounded
  `/app0/assets/shaders` and zero host path tokens; optional expected sha256.
- `tests/ps4/test_p95_p88_ui_parity_agent33.py`,
  `test_p95_uniform720_manifest_agent33.py`,
  `test_p95_elf_shader_path_agent33.py` — 19 unit tests, all pass.
- Evidence under `analysis/release_gate/p95_agent33/`:
  `fresh_refresh_a900566a.json` (structured fresh gate summary pre/post annex),
  `p88_ui_parity_audit_a900566a.{json,md}` (post-annex), `p88_ui_parity_audit_pre_annex.json`,
  `elf_shader_path_audit.json`, `elf_shader_path_audit_notes.md`,
  `uniform720_manifest_verify_a12.json`.
- No owner source, CMake, data, or existing evidence was modified; no main pushes.

## Verification

- `python -m unittest tests.ps4.test_p95_p88_ui_parity_agent33 tests.ps4.test_p95_uniform720_manifest_agent33 tests.ps4.test_p95_elf_shader_path_agent33`
  → `Ran 19 tests ... OK`.
- `p95_refresh_final_evidence_agent4.py` on clean `a900566a` → 29 steps, build rc=0,
  ctest 197/197.
- `python tools/ps4/release_gate/release_gate.py --root . --evidence-dir analysis/release_gate/final --json-out C:\dgps4-build-a33\p95_a33\release_gate_after_augment.json --tree-label "agent33 p95 fresh refresh a900566a + p88 audit annex"`
  → exit 2 `RELEASE GATE VERDICT: BLOCKED`; `release_ready=False`; console 0 pass / 12
  pending / 0 fail; `evidence_integrity` PASS (45 files, anchored=True); 19 blockers.
- `p95_p88_ui_parity_audit.py --repo-root C:\dgps4-a33\wt-p95-refresh-a33 --bundle-rel analysis/release_gate/final --port-exe C:\dgps4-build-a33\p95\bin\dg_ui_real_flow_demo.exe`
  → pre-annex 11/14 checks, failed 3; post-annex 13/14 checks, failed only
  `p88_port_exe_matches_candidate_build`; verdict BLOCKED, full-frame 0 PASS / 57 FAIL.
- `audit_elf_shader_path.py` on 5 a30 ELFs → 3 PASS (`f5f288ed`, `950c7ed0`, `a1b86d9f`),
  2 FAIL (`be81fbd2`, `d6942f9a`); canonical a44 out ELF local copy hash
  `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`.
- `verify_uniform720_manifest.py` on `manifest_a12.json` → PASS 12/12.
- Remote/read-only checks: `git ls-remote origin` (00:37Z) `agent-2/p95` still
  `a900566a…`; GitHub releases API latest `ps4-fake-pkg-v2.0`; agent-30 SSH inspection of
  `p93_a44_final_p95p87\out` (metadata only; did not download the 2.7 GB PKG), plus fleet
  chat `#p95`/`#p93` through 00:36Z.

## Handoff / Next steps

1. Owner agent-2: merge p87 `385fbe40` (or helper merge `5ad3c14a`/`522a5058`), adopt the
   p88 audit annex into `analysis/release_gate/final`, and fix the real gate findings on
   the candidate: `analysis/parity/p89_live_capture_a34/run_config.json` UTF-8 BOM,
   `validate_repo.py --quick` 7 FAILs, p34 Python 46/47 failure, p28 `ps4_entry.cpp`
   console-command/simulate-fatal tokens, p29 FAIL, docs baseline drift
   (`reconcile_release_gaps_agent11.py --check` 4 errors), and p20 golden refresh.
2. Owner/leads a51/a44: publish the canonical fixed-ELF PKG (`c1d9a22a`, ELF `a1b86d9f`,
   built from merge containing p95+p87) to a real release asset/gofile with a verifiable
   SHA256SUMS + release metadata; run `verify_p30_release.py` in artifact mode and a live
   re-download verification; decide/record the `DG_VIDEO_ENABLE_OPENH264` / PS4 video
   playback PENDING status honestly.
3. Console squad: run the real PS4/GoldHEN verification and produce a verified evidence
   manifest for the 12 gates; until then 0/12 PASS keeps `release_artifacts`, `p30_release`,
   and `docs_claims` BLOCKED.
4. p88 owners: close the 6 recorded UI blockers and re-capture parity with a candidate
   build; original-vs-port parity remains 0/6 runtime and 0/57 full-frame.
5. Re-run `release_gate.py` only on a freshly refreshed bundle (not the stale committed
   p85 bundle) after these fixes; `RELEASE_READY` requires exit 0, which has not happened.
   Gofile interim `6c411665` must not be presented as release.
