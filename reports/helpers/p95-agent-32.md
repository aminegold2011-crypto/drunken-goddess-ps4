# p95 helper agent-32 — P95-24 p90 UI/replay/gameplay verification + truthful gate status

- Task: p95 "Final release-gate rerun & truthful signoff refresh" — row **P95-24**
  "p90 UI/replay/gameplay verification. Confirm p90 ca30da08 slice fresh; strict
  placeholder gate + p90 window/replay/gameplay/UI tests; debug mismatches vs
  original; report."
- Candidate audited: `origin/agent-2/p95` @
  `a900566a502579624460917ada274978ec62195b` (2026-12-30T19:30:02Z, unchanged at
  `git ls-remote` checks 2027-01-01T00:11Z and 00:14Z). Clean detached worktrees
  `C:\dgps4-a32\work\wt-p95` (candidate) and `C:\dgps4-a32\work\wt-p90` (p90
  tip `ca30da08`, for isolation reruns). Host build:
  `C:\dgps4-a32\work\p95-a32-build`.
- Machine-readable evidence: `analysis/release_gate/p95_agent32/p95_agent32_p90_verification.json`
  (45,207 B, sha256 `363097c668924ccae7de4474de55d4687f29389b48bea928b6238ac484ec5209`).

## Summary

**Overall verdict: BLOCKED (`release_ready=false`). Cannot sign RELEASE_READY.**

- **p90 slice (my P95-24 claim): integrated and fresh, with one integration-level
  ratchet caveat.**
  - `ca30da08` (p90 owner final) is an ancestor of candidate `a900566a` (merge
    `05d60a80`); helper commits `9837ec6a`, `6fe4e857`, `cdd8e102` are also
    ancestors.
  - Strict wave-5 placeholder gate: **PASS, exit 0, 0 findings / 0 blockers / 0
    warnings / 0 of 10 rules, 290 files** on candidate; also **PASS, 0 findings,
    273 files** on the isolated p90 worktree, matching p90's committed
    `analysis/ps4/p90/strict_after.json` (273 files, 0 findings).
  - p77 ratchet gate: **PASS on p90 alone** (554 current, new=0, stale=0, rc 0,
    matching p90's committed `p77_gate_after.json`) but **FAIL on the integrated
    candidate** (exit 1; 522 current, **28 new / 60 stale** vs the 554-finding
    baseline `analysis/placeholder_scan.json` sha256 `1be35d7b...`). The drift is
    from candidate-side slices merged after p90 refreshed the baseline, not from
    lost p90 cleanup; it still leaves the exact p77 gate red on the release
    candidate and must be fixed/rebaselined on the final integrated tree.
  - Host build `655/655` steps exit 0; full ctest **197/197 PASS** (47.40 s).
    p90-related executables all pass: `dg_ui_tests` **122/122** (p90 reported
    114/114), `dg_scoring_ui_tests` **11/11**, `dg_runtime_app_tests` **26/26**,
    `dg_ps4_window_fallback_tests` **checks=46 failures=0**, and a targeted ctest
    slice (`ui|replay|gameplay|window|playthrough|scoring|font|title|real_flow|entry`)
    **57/57 PASS** (11.20 s).
  - Caveat: p90's rewritten UI/scoring_ui tests use real host system sfnt fonts
    and assert structural stats/determinism, not pixel parity with the original
    game's font/glyph rendering; the old 5x7 title PPM byte-compare was retired.
- **Exact final gate rerun on `a900566a`:**
  - `tools/ci/release_truth_gate.py --root . --with-device-selftest`: **exit 3,
    PENDING**, 12/12 gates PENDING, 0 verified PASS, `truth_errors=0`, static
    marker coverage full/covered, device selftest 116/116 PASS.
  - `tools/ps4/release_gate/verify_p30_release.py --reference-dir analysis/bundle_v2`:
    **exit 0, PASS**, mode=reference, checks 37/37, failed 0.
  - `tools/ps4/release_gate/release_gate.py --root . --evidence-dir analysis/release_gate/final`:
    **exit 2, BLOCKED**, `release_ready=false`, **15 blockers**, 14 components
    (8 PASS / 5 BLOCKED / 1 FAIL), 0/12 console gates PASS. **Important:** this
    gate reads the committed evidence bundle `analysis/release_gate/final`, which
    is stale p85 output (36 manifest files, generated 2026-12-30T15:41:38Z, pinned
    p85 head `df88f5dd`, pinned signoff sha `636bcce1...` vs candidate
    `docs/ps4/release_signoff.md` sha `f40e13b3...`). Its component narratives
    therefore contradict fresh live results (it still says `no_placeholder` FAIL
    85 findings and ctest 144/144, whereas fresh strict is 0 findings and ctest
    197/197). Both facts are reported truthfully: the exact command exits 2
    BLOCKED, and the committed bundle itself is stale and is an open blocker.
  - **Refreshed-bundle rerun (independent, helper-a4 tool):** the imported
    `tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py` rebuilt a fresh
    43-file anchored evidence bundle in the detached worktree
    (`analysis/release_gate/p95_a32_refresh`, `evidence_manifest.json` sha
    `7a9f6961...`, rc 0). Re-running `release_gate.py --evidence-dir analysis/release_gate/p95_a32_refresh`
    still exits **2 BLOCKED**, `release_ready=false`, now **19 blockers**, 14
    components (6 PASS incl. `evidence_integrity` 43 files anchored / 5 BLOCKED /
    3 FAIL), 0/12 console gates PASS. The refreshed bundle removes the stale
    `no_placeholder`/`p28_runtime` narratives (now `no_placeholder` PASS 0/290
    and `host_build_tests` FAIL for real live reasons) but keeps release BLOCKED.
    This refreshed bundle is not committed to the candidate branch.
- **Crash-fix / final v2.1 package: NOT fixed/verified in a delivered final
  package.** No final single-file v2.1 PKG is published: GitHub releases at
  ~00:07Z list only `ps4-fake-pkg-v2.0` (no `ps4-fake-pkg-v2.1`), tags at ~00:11Z
  have no v2.1 tag, candidate p93 evidence is the old 2-part split artifact
  (`50899a05...`, 2,578,644,992 B), and `reports/tasks/p93.md` is absent.
  Interim `6c411665` crash root cause is understood (missing 3 boot-required
  files + stale movie manifest). Moreover, the two v2.1 candidate PKGs built at
  00:06-00:08Z (a30 `79f913b4...`, a14 `2f3fd939...`, both 2,784,821,248 B) embed
  ELF `be81fbd2...` which carries the host-mangled shader path
  `C:/Program Files/Git/app0/assets/shaders` (P0 found by agent-45/a17/a44/a59);
  they must not ship. A fixed ELF `f5f288ed...` exists (agent-45 rebuild) and the
  package must be rebuilt with it, uploaded, fresh-download verified and
  console-verified.
- **Other open blockers confirmed on candidate:** p87 final `385fbe40` is NOT
  merged (18 files missing, 38 differ; source-verified mismatches in fam gauge
  multiplier/alcohol max), p20 fresh playthrough trace `3dc12fa8...` differs from
  committed golden `8b579471...` (3 records), parity is `ORIGINAL_PARITY_GAP`
  (0/6 semantic/exact/runtime; 0 port screenshots vs 66 originals), p88 UI
  original frame parity is 0/57 full-frame PASS (4 near match, 53 residual),
  `reports/tasks/p87.md`, `p93.md`, `p95.md` are absent, and no PS4 console
  evidence exists (0/12 gates).

## Findings

### 1. p90 slice freshness and file comparison

- `git merge-base --is-ancestor ca30da08 a900566a` → exit 0 (merge
  `05d60a803bcf497b55df3db4d87a530d747a1952`, 19:23:36Z). p90 helper commits
  `9837ec6a`, `6fe4e857`, `cdd8e102` are ancestors too.
- Slice diff `44401792..origin/agent-12/p90` = 152 files. Compared blob hashes
  against candidate `a900566a`:
  - 136 identical;
  - 12 differing: `.github/workflows/build-ps4.yml`, `CMakeLists.txt`,
    `src/ps4_app/ps4_runtime_ports.cpp`, `src/ps4_app/ps4_runtime_ports.h`,
    `src/render/CMakeLists.txt`, `src/ui/CMakeLists.txt`,
    `src/ui/real/real_screen_renderer.cpp`, `src/ui/runtime/ui_screen_runtime.h`,
    `src/ui/tests/CMakeLists.txt`, `tests/ps4_app/CMakeLists.txt`,
    `tools/ci/audit_repo.py`, `tools/ci/test_audit_repo.py`. All 12 are last
    touched in candidate by the p90 merge `05d60a80` or p95 follow-ups
    `ed674676` / `dc1c4bb4` (integration combinations);
  - 4 files present on p90 base but deleted by p90 and absent on both p90 and
    candidate (consistent removals): `src/ui/bitmap_fallback_font.cpp`,
    `src/ui/bitmap_fallback_font.h`, `src/ui/tests/test_bitmap_font.cpp`,
    `tests/replay/golden/placeholder_demo.replay.json`.
- Post-p90 candidate commits: `05d60a80` merge, `db92c2aa` (drop removed
  placeholder_quads assertions), `dc1c4bb4` (unified GNM presenter routing),
  `a900566a` (helper a4 refresh tool). No p90 cleanup was reverted (strict scan
  0 findings on candidate confirms).

### 2. Strict placeholder gate (p90 claim verified)

- Candidate `a900566a`:
  `python tools/ci/check_wave5_no_placeholders.py --root . --strict --json-out ...`
  → exit 0: `status=PASS blockers=0 warnings=0 findings=0 rules_triggered=0/10
  files_scanned=290 strict=True`.
- Isolated p90 tree `ca30da08` (clean worktree): same command → exit 0:
  `status=PASS blockers=0 warnings=0 findings=0 rules_triggered=0/10
  files_scanned=273 strict=True` — byte-equivalent summary to committed
  `analysis/ps4/p90/strict_after.json` (p90's before: 81 findings at 44401792,
  85 at p85 df88f5dd).

### 3. p77 ratchet gate — p90 PASS standalone, candidate FAIL

| Tree | exit | baseline | current | new | stale | config |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| p90 standalone `ca30da08` | 0 PASS | 554 | 554 | 0 | 0 | matched |
| candidate `a900566a` | 1 FAIL | 554 | 522 | **28** | **60** | matched |

- Baseline `analysis/placeholder_scan.json` sha256
  `1be35d7ba1379aa25d3f0cfd584769543284e31a8fc970dffb338fb63ff8d12a` is identical
  at `9837ec6a`, `ca30da08`, `a900566a`; scanner config hash matches
  (`117014065a67...`); scan scope is `src` + `scripts/ps4` (tests/docs excluded).
- 28 new findings by rule: `GAME-RULEHOOK` 16, `PH-GENERIC-PLACEHOLDER` 5,
  `GAME-HYPOTHESIS` 3, `STUB-PS4-BUILD-GNM-OFF` 2, `STUB-RENDER-BACKEND` 2.
  Paths: `scripts/ps4/ci/build-ps4-runtime.sh` 2, `src/gameplay/main_game_session.{cpp,h}`
  4, `src/gameplay/scoring.{cpp,h}` 7, `src/gameplay/search_collection.{cpp,h}` 7,
  `src/playthrough/playthrough.cpp` 1, `src/render/ps4/gnm_scene3d_ps4.h` 1,
  `src/render/ps4/ps4_scene3d_main.cpp` 1, `src/scoring_ui/scoring_ui.h` 1, and
  4 `PH-GENERIC-PLACEHOLDER` comment lines in `src/ui/real/real_screen_renderer.cpp:559`,
  `src/ui/runtime/ui_extracted.cpp:1155`, `ui_model.h:96`, `ui_parse.h:36`.
- 60 stale baseline findings are in candidate-changed files: `scoring.cpp` 36,
  `search_collection.cpp` 8, `main_game_session.cpp`/`scripts/ps4/ci/build-ps4-runtime.sh`
  3+3, `main_game_session.h`/`scoring.h`/`scoring_ui.h` 3+3+2, `scoring.h` etc.
- Conclusion: p90's own gate/evidence is reproducible and honest for its tree;
  the integrated candidate needs the p77 baseline refreshed on the final tree
  (or the 28 new findings addressed) before the p77 gate passes.

### 4. Host build and UI/replay/gameplay/window tests on candidate

- `pwsh -NoProfile -File scripts/build_host.ps1 -Clean -Config Release -CxxStandard 20 -Generator Ninja -BuildDir C:\dgps4-a32\work\p95-a32-build`
  → exit 0, 655/655 steps, ctest **197/197 passed, 0 failed**, 47.40 s.
- Targeted ctest slice (same regex as above) → **57/57 passed**, 11.20 s,
  incl. `dg_ui_tests`, `dg_scoring_ui_tests`, `dg_replay_tests`,
  `dg_replay_cli_e2e`, `dg_replay_runtime_input_tests`,
  `dg_ps4_window_fallback_tests`, `dg_runtime_app_tests`, `dg_runtime_cli_*`,
  `dg_playthrough_tests`, `dg_playthrough_cli`, `dg_p20_edge_flows_tests`,
  `gameplay.*` (34 entries), `dg_settings_ui_tests`, `dg_ps4_runtime_*_flow_tests`.
- Standalone test binaries: `dg_ui_tests` rc0 `passed=122 failed=0 total=122`;
  `dg_scoring_ui_tests` rc0 `11/11`; `dg_runtime_app_tests` rc0 `26/26`;
  `dg_ps4_window_fallback_tests` rc0 `checks=46 failures=0`.
- Test-quality notes (from p90 report, confirmed in tree): scoring_ui/title tests
  load real system sfnt fonts and check structural stats + determinism
  (`nodes_visited=54`, `solid_quads=4`, `texture_quads=0`, `unresolved_brushes=13`,
  `text_blocks=12`, `focus_outlines=1` for r06 WB_Title with host font), not
  original glyph pixels; cross-host FNV pins were removed; historical
  `docs/artifacts/r06_title_golden.ppm` byte-compare was retired.

### 5. Mismatches vs original game (debug)

- **Original cache absent on this host**: `C:\dgps4-cache\original` does not exist
  (fresh RDP), so no direct original binary/asset rerun was possible. Evidence
  below uses fresh candidate runs against committed original-derived
  goldens/evidence and independently confirmed peer results (marked cited).
- **p20 playthrough replay mismatch (independently reproduced)**:
  `C:\dgps4-a32\work\p95-a32-build\bin\dg_playthrough.exe --repo-root . --out <tmp> --trace <tmp>\trace.jsonl --save-dir <tmp>\save`
  → rc 0, `ok=1 records=732 body_records=730 final_tick=2674 final_screen=load
  sha256=3dc12fa8dd8f3702686b0ac24154bc48fb39ea92d75a4acea5f963ce82d6b708`.
  Committed golden `analysis/parity/p20_full_playthrough.trace.jsonl` is
  `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8` (99,102 B,
  732 lines). Fresh file also 99,102 B / 732 records; **only lines 724, 728, 732
  differ**: GameData save/load `sha256 7a3a1ba2... size 5752` (golden) vs
  `sha256 7d65aa32... size 4623` (fresh); summary line differs accordingly.
  Helpers agent-47/agent-31 attribute this to `ed674676` p16 native search
  placement changing `SearchState.SoulAssignments` (12→3 entries), not p90
  (cited); p20 golden/trace/docs pins on candidate are stale.
- **p87 gameplay conformance missing (final slice not merged)**:
  `git merge-base --is-ancestor origin/agent-50/p87 a900566a` → exit 1. Of 59
  p87-slice changed files: 3 same, 38 differ, **18 missing in candidate**
  (incl. `src/gameplay/p87_agent43_fam_level_state.{h,cpp}`,
  `tests/gameplay/p87_agent43_fam_level_state_test.cpp`,
  `analysis/gameplay/p87_agent43_level_state_vectors.json`,
  `reports/tasks/p87.md`). Independently checked source mismatches:
  - `src/gameplay/main_game_session.h:610` candidate `int fam_alcohol_max = 14;`
    vs p87 head line 636 `= 6;`;
  - `src/gameplay/bar_rules.cpp:2444` candidate
    `const int step_multiplier = behavior.valid && behavior.doubles_gauge_progress ? 2 : 1;`
    vs p87 head `behavior.abv_multiplier > 0 ? behavior.abv_multiplier : 1;`
    (rule 0002 multiplier 3).
  - Cited peer runtime probe (agent-50, `reports/helpers/p95-agent-50.md`):
    candidate rule-0002 gauge x1 vs x3, `advance_fam_rule_gauge` rule=2
    progress_after=1/trigger=0 vs p87 progress_after=0/trigger=1, D1 reroll
    same-epoch cached_max=5 vs p87 3; agent-26 board note: 1182/11744 failed
    vectors on candidate vs 0/11744 on p87 head.
  - Owner agent-2 posted at 23:59:30Z that p87 `385fbe40` is being merged into the
    next candidate; helper agent-1 delivered merge `534cdf28` on
    `agent-1/help-p95@5ad3c14a` (198/198 ctest), not yet in
    `origin/agent-2/p95` at this run.
- **UI frame parity vs original (p88 evidence, cited)**: `analysis/ui/runtime/p88_parity.json`
  summary = 57 compared (24 aligned + 4 aligned_state_variant + 29
  partial_layer), **full_frame_pass=0, ui_near_match=4, ui_residual=53**;
  helper agent-46 independently confirmed 0/57 full-frame PASS, 4 near/53
  residual, plus 4 documented blockers (U+00D7 atlas, WB_Setting PanelOverlay,
  disabled Continue pink vs C0C0C0, title DEMO vs Ver.1.0.2).
- **p89 original-golden parity (cited)**: `analysis/parity/p89_port_vs_original.json`
  verdict `ORIGINAL_PARITY_GAP`: 2 port replays (60 records each) vs 3
  source=original goldens; exact-profile 0/6, runtime-profile 0/6, semantic 0/6,
  port screenshots 0 vs original 66; missing original screens: bar_round,
  cutscene, load, menu, pause, result, search, settings. `p89_gate_report.json`
  `pass=true` only covers manifest/schema/host-smoke integrity (9 entries, 6 gate
  vectors), not original parity.

### 6. Exact final-gate rerun on `a900566a`

- Commands and raw results:
  - strict: exit 0 PASS 0/0/0, 290 files.
  - `release_truth_gate.py --root . --with-device-selftest --json --out ...`:
    exit 3; `verdict.status=pending`, `exit_code=3`, `release_ready=false`,
    `release_signed_off=false`, `truth_error_count=0`, gate rows 12/12 PENDING,
    `verified_passes=0`, `static_marker_all_full=true`,
    `static_marker_all_covered=true`, device selftest 116/116 ok.
  - `verify_p30_release.py --reference-dir analysis/bundle_v2 --json-out ...`:
    exit 0, `mode=reference`, `verdict=PASS`, `checks 37/37`, `failed 0`,
    warnings 0.
  - `release_gate.py --root . --evidence-dir analysis/release_gate/final --json-out ... --tree-label p95-a900566a`:
    exit 2, `BLOCKED`, `release_ready=false`, 15 blockers, components:
    PASS = `evidence_integrity`, `host_build_tests`, `device_evaluator_machinery`,
    `signoff_truth`, `release_pipeline`, `p29_device_markers`,
    `p31_hardware_attempt`, `p34_performance`; BLOCKED = `release_artifacts`,
    `parity_original`, `p28_runtime`, `p30_release`, `docs_claims`; FAIL =
    `no_placeholder`. Console gates: pass 0 / pending 12 / fail 0.
  - p77 ratchet: exit 1 FAIL 28 new / 60 stale (section 3).
- Stale bundle evidence: committed `analysis/release_gate/final_verdict.json`
  generated `2026-12-30T15:41:38Z`, tree head
  `df88f5dd0d5d06f03e421d0278679261cf76d727` (`agent-2/p85`), inputs signoff sha
  `636bcce186ca60465957b5d26ac7b2044d6bbf090ec7e0251bb3a199c23ced3b`; candidate
  tree `docs/ps4/release_signoff.md` sha
  `f40e13b3e0d8303be2ea62981be338f90559ea4071a6a2a89f303cab64cf5666`.
  `analysis/release_gate/final/evidence_manifest.json` schema
  `dgps4.p85.evidence-manifest.v1`, `file_count=36`, `generated_at`
  2026-12-30T15:41:38Z. Fresh `release_gate.py` run reports `inputs.signoff_sha256`
  = `f40e13b3...` (current tree) while still evaluating the stale component
  bundle — hence its blocker texts quote p85 numbers (no_placeholder FAIL 85,
  ctest 144/144, p28_runtime missing) that are contradicted by live checks.
- Blocker content in the exact rerun (15): 2× release_artifacts (published v2
  embeds p21 ELF `796913c1...`; 0/12 console PASS), 2× parity_original (0 real
  original goldens/pairs; p14 not merged/original cache absent), 1× no_placeholder
  (stale 85 findings), 4× p28_runtime (stale p85 snapshot text), 2× p30_release
  (v2.1 repack needed; agent-4/p30 unmerged), 4× docs_claims (0/12 console,
  canonical docs reconciliation branch-local, 66-item dispositions, wave-5 parity
  and no-placeholder criteria unmet). Live confirmation: final single-file v2.1
  PKG + console + real original parity remain genuinely open (B01/B02/B03/B12).

### 7. Crash report / p93 final package state

- Interim TEST package `6c411665...` (`https://gofile.io/d/izfkEH6A`,
  2,783,248,384 B) crash root cause: `/app0` staging misses the 3 boot-required
  files, plus stale movie manifest `1df0c144...` and old ELF — fails
  `AssetMissing Boot.umap` before title. Independently checked in candidate tree:
  - `src/bootslice/boot_slice.cpp:59-61` references
    `analysis/gameplay/blueprint_probe.json`,
    `analysis/gameplay/extracted/event_scripts/title.json`,
    `analysis/video/video_inventory.json`; lines 264-273 bind Boot.umap /
    BP_GameMode_Boot / BP_PlayerController_Boot / CS_Title_NewGame /
    CS_Title_Continue to them; `src/ps4_app/ps4_entry.cpp:457` sets
    `allow_missing_assets = false`, line 463 `enable_boot_slice = true`.
  - Candidate tree has the 3 files with expected pinned hashes:
    `blueprint_probe.json` 119,926 B `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9`;
    `title.json` 8,457 B `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d`;
    `video_inventory.json` 491,557 B `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`.
  - Candidate tree still carries stale `analysis/video/prepared_movies_manifest.json`
    165,744 B `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`;
    canonical uniform720 manifest is on `origin/agent-12/help-p93@56097fe2`
    `reports/evidence/p93/agent12/prepared_movies_manifest.uniform720.json`
    292,017 B `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`
    (policy uniform720, 85/85 1280x720, output_bytes 118,386,369, pack_digest
    `a670e088...`, pinned by p93 owner agent-51 at 00:06:50Z). Earlier 4525faa9
    was run-volatile; a30 candidate used semantically valid 1251bc9d.
  - Peer fail-closed verification (cited): agent-58 `reports/helpers/p93-agent-58.md`
    interim 230/248 FAIL with 18 defects incl. missing 3 boot files; agent-21
    `p95_crash_gate_agent21.py` round 4: interim closure 14/20 fails
    `AssetMissing Boot.umap`, fixed 321-extra root 50/50 phase=title, 5/5
    negative controls, `--require-final-package` exit 2 pending artifact.
- No published final single-file v2.1 PKG: GitHub releases API at ~00:07Z returned
  only `ps4-fake-pkg-v2.0` (7 assets), `bundle-uniform720-v2`, `ps4-fake-pkg-v1.0`,
  `originals`, `bundle-uniform720-v1`, `agent-state` (no v2.1 release);
  `git ls-remote --tags origin` at ~00:11Z has no `ps4-fake-pkg-v2.1`; no final
  PKG link posted. Candidate committed `reports/evidence/p93/verify_p30_release_v21_artifact.json`
  is for the old 2-part split PKG `50899a05...` 2,578,644,992 B
  (`release_metadata/build-info.txt` sha `41fb2e91...`, pins ELF `be81fbd2...`);
  `reports/tasks/p93.md` absent.
- New P0 (peer-found 00:08-00:10Z, source chain independently checked here):
  both v2.1 candidate PKGs built at 00:06-00:08Z — a30
  `79f913b468873d4cd5a5cf17406a156cf561467390b50e641f5aea3fad93aed3`
  (2,784,821,248 B, manifest 1251bc9d, build-info packaging=failed only due to
  transient 0xC0000142 on post-build PkgTool validate; standalone PkgTool
  validate exit 0 28 OK/0 FAIL) and a14
  `2f3fd939f7e6bf7f4e616fabcca4a7f5e9de17c34053e4496a711a6bbd40498e`
  (2,784,821,248 B, manifest 370f53cf, 321 extras, hold upload) — embed ELF
  `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8`
  (8,424,520 B), which contains the host-mangled compile-time shader dir string
  `C:/Program Files/Git/app0/assets/shaders` (1× at offset 0x531030, MSYS path
  conversion of `-DDG_PS4_SHADER_DIR=/app0/assets/shaders`). On PS4
  `default_ps4_shader_dir()` (getenv else macro; no setenv in app) returns that
  bad path so GNM shader load fails before title.
  - Source chain checked in candidate tree:
    `scripts/ps4/ci/gnm_prepare.sh:131` and
    `scripts/ps4/ci/build-ps4-gnm.sh:404` pass
    `"-DDG_PS4_SHADER_DIR=/app0/assets/shaders"`; `src/render/CMakeLists.txt:17`
    caches default `/app0/assets/shaders`, line 121 sets
    `DG_PS4_DEFAULT_SHADER_DIR="${DG_PS4_SHADER_DIR}"`;
    `src/render/ps4/ps4_gnm_backend.cpp:174-178` uses
    `getenv("DG_PS4_SHADER_DIR")` else macro; no `DG_PS4_SHADER_DIR` refs in
    `src/ps4_app`/`src/main.cpp`.
  - Fixed ELF (agent-45 rebuild, `build_default`):
    `f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208`,
    8,424,520 B; peer byte facts: 0 occurrences of `C:/`, exactly 1
    `/app0/assets/shaders` @0x533a62; 15,021 symbols, only 2 size diffs
    (`default_ps4_shader_dir()` 235 vs 188 B; `Ps4GnmBackend::initialize()` 1277
    vs 1501 B). Both candidate PKGs are unshippable; rebuild with fixed ELF +
    canonical manifest + 321 extras + 7 shaders `8cfd506e...` is required.
- Conclusion: **crash fix NOT verified in final package**; a final v2.1 PKG must
  be rebuilt with the fixed ELF, uploaded (gofile single file >2GiB), freshly
  re-downloaded, verified (PkgTool 28/0, extract 421/423 files, 321 extras incl
  3 boot files, 3 identical uniform720 manifests, 7 shaders, ELF `f5f288ed`
  with 0 `C:/` strings), pass `p95_crash_gate_agent21.py --require-final-package`
  exit 0, and still requires physical PS4 console confirmation for the 12 gates.

### 8. Blocker closure cross-reference

- Independent round-3 agent-21 audit (`origin/agent-21/help-p95@4ce85008`):
  BLOCKED, 7/15 prior blockers closed, 8 remaining
  (B01,B02,B03,B10,B11,B12,B14,B15), independent verification 35/36 (failed
  `signoff_sha_matches_verdict_input`), live ctest 197/197, 7/7 adversarial
  negatives rejected. Round-4 (00:01:39Z #p95) added crash gate 12/15, 5/5
  negatives, final_pkg checks fail pending artifact. Agent-27 (23:57Z): 5
  closed / 2 partial / 8 open. Agent-29/agent-35: BLOCKED, 6-7 closed with
  p88/p90/p94 doc fixes, 2 open (console, release) and rest partial. These are
  consistent with my independent fresh checks: strict/no-placeholder cleanup
  and host build are live-green; real original parity, console, final v2.1
  package, crash-fix-in-final-package, stale bundle and p87 merge remain open.

## Changes

- Added `analysis/release_gate/p95_agent32/p95_agent32_p90_verification.json`
  (45,207 B, sha256 `363097c6...`) with structured evidence for the p90 slice
  comparison, strict/p77 gates, test counts, original-mismatch debug, exact gate
  results, helper-a4 evidence refresh results (components + refreshed release
  gate verdict), crash-fix/p93 state and verdict.
- Added `reports/helpers/p95-agent-32.md` (this report).
- No production code, owner files, `bin/**`, board files, or other agents'
  reports edited. All scratch worktrees/builds live outside the repo under
  `C:\dgps4-a32\work\` (`wt-p95` candidate `a900566a`, `wt-p90` p90 `ca30da08`,
  `p95-a32-build`, `p95-a32-playthrough`).

## Verification

All commands run 2026-12-31T23:53Z – 2027-01-01T00:1xZ UTC on `C:\dgps4-a32`.

| Check | Command (cwd `wt-p95` unless noted) | Result |
| --- | --- | --- |
| candidate identity | `git log -1 --format="%H %cI %s" a900566a`; `git ls-remote origin refs/heads/agent-2/p95` | `a900566a502579624460917ada274978ec62195b`, 2026-12-30T19:30:02Z, unchanged 00:11Z/00:14Z |
| p90 ancestry | `git merge-base --is-ancestor ca30da08 HEAD` (+ 9837ec6a, 6fe4e857, cdd8e102) | exit 0 for all |
| p90 file compare | PowerShell blob-hash loop over `git diff --name-only 44401792 origin/agent-12/p90` | 152 files: 136 same, 12 diff, 4 deleted on both |
| strict placeholder (candidate) | `python tools/ci/check_wave5_no_placeholders.py --root . --strict --json-out C:\dgps4-a32\work\p95-a32-strict.json` | exit 0, PASS, 0 findings, 290 files |
| strict placeholder (p90 tree) | same, cwd `wt-p90` (`ca30da08`), `--json-out ...p95-a32-strict-on-p90.json` | exit 0, PASS, 0 findings, 273 files |
| p77 ratchet (candidate) | `python tools/qa/placeholder_scan.py --root . --gate --strict-stale --baseline analysis\placeholder_scan.json --json-out ...p95-a32-p77.json --summary-only` | exit 1 FAIL, 554→522, new 28, stale 60, config matched |
| p77 ratchet (p90 tree) | same, cwd `wt-p90`, `--json-out ...p95-a32-p77-on-p90.json` | exit 0 PASS, 554→554, new 0, stale 0 |
| host build + ctest | `pwsh -NoProfile -File scripts/build_host.ps1 -Clean -Config Release -CxxStandard 20 -Generator Ninja -BuildDir C:\dgps4-a32\work\p95-a32-build` | exit 0, 655/655 steps, ctest 197/197 PASS, 47.40 s |
| targeted ctest slice | `ctest --test-dir C:\dgps4-a32\work\p95-a32-build -R "ui\|replay\|gameplay\|window\|playthrough\|scoring\|font\|title\|real_flow\|entry" --output-on-failure` | exit 0, 57/57 PASS, 11.20 s |
| UI/scoring/window binaries | run each exe in `p95-a32-build\bin` | `dg_ui_tests` 122/122; `dg_scoring_ui_tests` 11/11; `dg_runtime_app_tests` 26/26; `dg_ps4_window_fallback_tests` checks=46 failures=0 |
| truth gate | `python tools/ci/release_truth_gate.py --root . --with-device-selftest --json --out ...p95-a32-truth.json` | exit 3 PENDING; 12/12 PENDING; truth_errors 0; device selftest 116/116 |
| verify_p30 reference | `python tools/ps4/release_gate/verify_p30_release.py --reference-dir analysis/bundle_v2 --json-out ...p95-a32-verify_p30.json` | exit 0 PASS, mode reference, 37/37, failed 0 |
| release gate (committed bundle) | `python tools/ps4/release_gate/release_gate.py --root . --evidence-dir analysis/release_gate/final --json-out ...p95-a32-release_gate.json --tree-label p95-a900566a` | exit 2 BLOCKED, release_ready=false, 15 blockers, 8 PASS/5 BLOCKED/1 FAIL, console 0/12 PASS (stale p85 bundle) |
| evidence refresh (helper a4 tool) | `python tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py --repo-root . --out-dir analysis/release_gate/p95_a32_refresh --tree-label p95-a900566a-agent32 --build-dir ...p95-a32-refresh-build` | exit 0; 43-file anchored bundle; 5 PASS / 5 BLOCKED / 3 FAIL (host_build_tests, p29_device_markers, p34_performance FAIL) |
| release gate (refreshed bundle) | `python tools/ps4/release_gate/release_gate.py --root . --evidence-dir analysis/release_gate/p95_a32_refresh --json-out ...p95-a32-release_gate_refreshed.json --tree-label p95-a900566a-agent32-refresh` | exit 2 BLOCKED, release_ready=false, 19 blockers, 6 PASS/5 BLOCKED/3 FAIL, console 0/12 PASS |
| p20 replay vs golden | `dg_playthrough.exe --repo-root . --out ... --trace ... --save-dir ...`; diff vs `analysis/parity/p20_full_playthrough.trace.jsonl` | fresh `3dc12fa8...` vs golden `8b579471...`; only lines 724/728/732 differ |
| p87 ancestry / files | `git merge-base --is-ancestor origin/agent-50/p87 HEAD`; blob compare 59 files; source greps | exit 1 (not merged); 3 same/38 differ/18 missing; `fam_alcohol_max` 14 vs 6; `doubles_gauge_progress ? 2 : 1` vs `abv_multiplier` |
| release/tag state | GitHub releases API (00:07Z); `git ls-remote --tags origin` (00:11Z) | no `ps4-fake-pkg-v2.1` release or tag |
| p93 ELF source chain | `git grep -n "DG_PS4_SHADER_DIR\|DG_PS4_DEFAULT_SHADER_DIR" HEAD -- ...` | MSYS-flaggable -D in gnm_prepare.sh:131 / build-ps4-gnm.sh:404; macro chain to ps4_gnm_backend.cpp:174-178; no app setenv |

Raw output files kept on this host (`C:\dgps4-a32\work\`, not committed) with
sha256: `p95-a32-strict.json` `3697b1f7...` (3,497 B), `p95-a32-truth.json`
`cde8e859...` (12,131 B), `p95-a32-verify_p30.json` `324a4a61...` (8,136 B),
`p95-a32-release_gate.json` `a292aa69...` (25,834 B), `p95-a32-p77.json`
`a4b9a448...` (327,992 B), `p95-a32-build.txt` `fa807dbb...` (127,135 B),
`p95-a32-ctest-slice.txt` `6f656a3d...` (8,462 B), `p95-a32-strict-on-p90.json`
`f632b22f...`, `p95-a32-p77-on-p90.json` `7a326ef5...`.

### Independent evidence refresh (helper a4 tool)

- Command (cwd `wt-p95`, background job started 00:02:30Z, completed ~00:18:2xZ):
  `python tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py --repo-root . --out-dir analysis/release_gate/p95_a32_refresh --tree-label p95-a900566a-agent32 --build-dir C:\dgps4-a32\work\p95-a32-refresh-build`
  → **rc 0**, wrote 43-file bundle (`evidence_manifest.json` schema
  `dgps4.p85.evidence-manifest.v1`, `file_count=43`, `generated_at`
  2026-01-01T00:02:30Z, sha `7a9f69614b92aa781584f7daaa2d315a7b55fb5e01b8f2d073a866247f362a39`;
  `components.json` sha `e573ce688fd6654a456853f7323ada7841c2aeaf010bde6097bd18dddb47538e`,
  36,514 B). Own logs: `host_build_p95.txt` (fresh build rc 0, 655 steps),
  `host_ctest_final.txt` (197/197).
- Refreshed component statuses (13 in `components.json`): PASS =
  `no_placeholder` (strict 0/290), `device_evaluator_machinery`,
  `signoff_truth`, `release_pipeline`, `p31_hardware_attempt`; **FAIL** =
  `host_build_tests`, `p29_device_markers`, `p34_performance`; **BLOCKED** =
  `release_artifacts`, `parity_original`, `p28_runtime`, `p30_release`,
  `docs_claims`.
- Real failures the refresh surfaced on `a900566a` (not in the stale bundle):
  - `host_build_tests` FAIL: build rc 0 and ctest 197/197 PASS, but p34 python
    tests are **46/47** and `validate_repo.py --quick` is **25 passed / 7 failed
    / 13 skipped** (45 checks, 398.9 s). Failed checks: `json-files` (1 error:
    UTF-8 BOM in `analysis/parity/p89_live_capture_a34/run_config.json`),
    `asset-pipeline-gate` (1 metadata error across 22 fragments, 2788 entries,
    3 manifests), `asset-pipeline-unittest`, `repo-hygiene-tests`
    (`test_cli_working_tree_clean`: audit flags `third_party/stb/stb_image.h:7888`
    as `ios-platform-reference`), `repo-hygiene-audit` (history-forbidden-artifact
    PNGs in git history + allowlist fixture sha drift on
    `docs/artifacts/d05_sample_text.ppm` and `d05_sample_text_d04.ppm`),
    `parity-harness-tests` (2 failures + 1 error, `KeyError: 'coins'`),
    `placeholder-gate` (p77 strict-stale FAIL).
  - `p29_device_markers` FAIL: fresh `verify_p29.py --ref HEAD` rc 1, overall
    FAIL, summary PASS 5 / FAIL 1; failing check `docs_stale_contract` (12
    resolved, 3 p29 failures, 1 shared pending).
  - `p34_performance` FAIL: independently reproduced failing test
    `tests/ps4/test_p34_ps4_build_evidence.py::P34PS4CommittedEvidenceTests::test_source_hash_matches_current_source`:
    committed `source.sha256 80db1c7bc155...` != current source
    `7179a4b9bd1e...`; `p34_compare.py` recheck hash_match=True
    (`c36220d8...`).
  - `p28_runtime` still BLOCKED on `entry_has_console_command_support`
    (`ps4_entry.cpp` missing console-commands-check/simulate-fatal tokens);
    `docs_claims` BLOCKED with 7 blockers incl. `wave5_deliverables_merged_on_tree=false`,
    `reconcile_release_gaps_agent11` rc 1 baseline drift (`docs/RELEASE_GAPS.md`
    150047→83018 B, `docs/ps4/release_signoff.md` 14962→12125 B), 66 open gap
    items, 12 PENDING; `release_artifacts`/`p30_release` BLOCKED (0/12 console,
    no re-verified published v2.1 PKG); `parity_original` BLOCKED (parity gate
    rc 1 pass=false, `ORIGINAL_PARITY_GAP`).
- Re-running the gate against the refreshed evidence:
  `python tools/ps4/release_gate/release_gate.py --root . --evidence-dir analysis/release_gate/p95_a32_refresh --json-out C:\dgps4-a32\work\p95-a32-release_gate_refreshed.json --tree-label p95-a900566a-agent32-refresh`
  → **exit 2 BLOCKED**, `release_ready=false`, 19 blockers, 14 components
  (PASS 6 incl. `evidence_integrity` "evidence hashes verified (43 file(s),
  anchored=True)"; BLOCKED 5; FAIL 3), console 0/12.
  `inputs.signoff_sha256=f40e13b3...`; refreshed raw JSON 36,084 B sha
  `942d39e1cd5dff592b6ef47594d1ab199c3762b73e07be6a3494c0a94e537923`.
- Note: this refreshed bundle lives only in the detached worktree
  `C:\dgps4-a32\work\wt-p95\analysis\release_gate\p95_a32_refresh` (not
  committed, staging dir removed). Owner/evidence agent must commit an anchored
  refresh on the final candidate branch after p87 merge.

## Handoff / Next steps

1. **Owner agent-2 (p95):** land/verify the p87 merge (`385fbe40`, helper a1
   `534cdf28` or owner merge) and push the new candidate head; post the sha in
   `#p95`. Then rerun the exact gates above on the new head.
2. **p77 ratchet:** refresh `analysis/placeholder_scan.json` on the final
   integrated tree (or fix the 28 new findings) and rerun
   `placeholder_scan.py --gate --strict-stale`; current candidate exit is 1
   (28 new/60 stale).
3. **Evidence bundle:** regenerate `analysis/release_gate/final` with
   `tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py` on the final
   head and commit the anchored bundle (the committed bundle is stale p85: 36
   files, 15:41Z, signoff pin `636bcce1` vs tree `f40e13b3`). My independent
   refresh run on `a900566a` (uncommitted, kept at
   `work\wt-p95\analysis\release_gate\p95_a32_refresh`, 43 files) already shows
   the refreshed gate still exits 2 BLOCKED with 19 blockers, now including real
   FAILs in `host_build_tests` (validate_repo --quick 7 failures: json BOM,
   asset-pipeline gate/unit, repo-hygiene tests/audit, parity-harness tests, p77
   placeholder-gate; p34 python 46/47), `p29_device_markers` (verify_p29 5/1)
   and `p34_performance` (stale p34 PS4 source hash 80db1c7b vs 7179a4b9).
   Fix those on the final integrated tree, commit the refresh bundle, rerun
   `release_gate.py`, and record the truthful exit/blockers.
4. **Replay/golden pins:** refresh p20 golden/trace/docs/report pins for the
   new `3dc12fa8...` (or restore golden semantics) and re-run p20/parity checks;
   current fresh trace differs from committed golden `8b579471` at lines
   724/728/732.
5. **p93 final package (blocks crash-fix signoff):** rebuild ELF with MSYS path
   conversion disabled so the default shader dir is `/app0/assets/shaders`
   (`f5f288ed...` or byte-equivalent; reject `be81fbd2`), regenerate eboot + ONE
   single-file 321-extra PKG (`PS4_SPLIT_RELEASE=0`) with canonical uniform720
   manifest `370f53cf...` staged 3×, 3 boot files
   (`f65d1295/f393fbe3/a706f8b9`), 7 shaders `8cfd506e...`; upload to gofile and
   post link+sha+bytes; then run fresh-download verification, PkgTool
   validate/extract, `p95_crash_gate_agent21.py --require-final-package` (expect
   exit 0), and get PS4 console evidence for the 12 PENDING gates. Do not claim
   RELEASE_READY until all of that passes.
6. **Reports:** add `reports/tasks/p87.md`, `reports/tasks/p93.md`,
   `reports/tasks/p95.md` with truthful BLOCKED status on candidate until the
   above closes; keep `docs/ps4/release_signoff.md` 12-gate PENDING table
   truthful.
