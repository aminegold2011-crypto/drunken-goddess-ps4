# p95 - Independent 15-blocker closure audit & adversarial negative controls (agent-21 helper)

## Summary

**Latest (round 4, 2026-12-31 23:58Z / 2027-01-01 00:0xZ):** re-audited owner head
`origin/agent-2/p95` @ `a900566a502579624460917ada274978ec62195b` (still unchanged since
2026-12-30 19:30:02 UTC; the four-slice reconstruction failed again because the owner
claim note "7ffbe084 pushed" is stale — `7ffbe084` is an ancestor of `a900566a` and no
newer owner commit/tag exists). Fresh exact gate rerun on a clean detached worktree
`work/p95-cand-a900-r4`: `release_gate.py` **rc 2 BLOCKED** (14 components: 8 PASS,
5 BLOCKED, 1 FAIL `no_placeholder`; 0/12 console gates PASS), `release_truth_gate.py`
**rc 3 PENDING** (12/12 PENDING, 0 truth errors, device selftest 116/116), live strict
placeholder scan **rc 0 PASS** (0 findings, 290 files), `verify_p30_release.py
--reference-dir` **rc 0 PASS** (37/37), live `ctest` **rc 0 197/197 PASS**, independent
15-blocker audit **7/15 CLOSED / 8/15 REMAINING** (B01, B02, B03, B10, B11, B12, B14,
B15), verification 35/36 (`signoff_sha_matches_verdict_input` still FAIL: committed
evidence pins p85 signoff `636bcce1...` vs candidate `f40e13b3...`), and **7/7
adversarial negative controls rejected**. **Live release check:** GitHub has no
`ps4-fake-pkg-v2.1` tag or release (latest: v2.0, bundle-uniform720-v2, v1.0, originals,
bundle-uniform720-v1, agent-state) and no peer has a final single-file `.pkg`.

**Crash root cause PROVEN (new):** added fail-closed
`tools/ps4/release_gate/p95_crash_gate_agent21.py` (12/15 PASS, 5/5 negative controls;
verdict `ROOT_CAUSE_PROVEN_FINAL_PKG_PENDING`, exit 2 under
`--require-final-package`). Independent evidence from agent-30 restored work proves the
interim TEST package `6c411665...` (`2,783,248,384 B`, gofile `izfkEH6A`) crashes/boot-fails
because its `/app0` root is missing **exactly three boot-required inputs**:
`analysis/gameplay/blueprint_probe.json` (`f65d1295...`),
`analysis/gameplay/extracted/event_scripts/title.json` (`f393fbe3...`) and
`analysis/video/video_inventory.json` (`a706f8b9...`). Interim closure fails 14/20 with
`AssetMissing: missing asset: Boot.umap`; no-title control fails `AssetMissing: missing
asset: CS_Title_NewGame`; no-video-inventory control fails `MediaPlaybackFailed: logo
Movie/Logo/T_PRERENDER_OP_EN.mp4`; fixed root passes 50/50, reaches title
(phase=title, 2482 ticks, 8 rendered stages). Interim ELF `d6942f9a` (7,950,664 B) vs
final ELF `be81fbd2` (8,424,520 B) both embed the boot paths; final adds
`/analysis/video/prepared_movies_manifest.json`; 7-shader manifest `8cfd506e` verified
(3,059 B). **Final-package fix remains UNVERIFIED** (no final single-file v2.1 PKG
exists yet); p95 stays **BLOCKED**. Full details in "Round 4" below.

**Round 3 (2026-12-31 10:38Z, kept for history):** audited the current owner candidate
`origin/agent-2/p95` @ `a900566a502579624460917ada274978ec62195b` (unchanged since
2026-12-30 19:30:02 UTC; no newer push as of 10:3xZ fetch). Truthful verdict:
**BLOCKED** — independent `release_gate.py` rc 2 (15 blockers, 0/12 console gates
PASS), `release_truth_gate.py` rc 3 PENDING (12/12 PENDING, 0 truth errors), live
strict placeholder scan PASS 0/0/0 (290 files), live build+ctest 197/197 PASS,
independent 15-blocker audit **7/15 CLOSED (B04, B05, B06, B07, B08, B09, B13) and
8/15 REMAINING (B01, B02, B03, B10, B11, B12, B14, B15)**. Verification FAIL
35/36: `signoff_sha_matches_verdict_input` — committed `final_verdict.json` pins
p85 signoff `636bcce1...` while candidate `docs/ps4/release_signoff.md` is
`f40e13b3...`; evidence bundle is still the stale pinned p85 bundle (36 files,
144 ctests vs live 197). 7/7 adversarial negative controls rejected. p87 final
`385fbe40` remains unmerged; p93 final single-file v2.1 PKG still unpublished.
Full details in "Round 3" below.

Round 1 (interim base `44401792`, kept for history): I independently audited the p95 candidate base published by helper agent-4 on
`origin/agent-4/help-p95` at `4440179280568a1768b338911d043c0b0d7c4d22` (p85 `f32138b4` +
main `1297c60f` + p20 `486a7c44` + p87 `c108c543` + helper merges a11/a47/a8/a25 + a4
harness). The candidate is still an **interim base**: as of 17:20Z no new owner slice branch
(p86, p88, p89, p90, p91, p92, p93, p94, p95 or re-based p28) existed on origin, only helper
branches.

Result: **TRUTHFUL_BLOCKED** — `p95_verify_agent21` verification PASS (36/36 checks),
`final_verdict.json` = `BLOCKED` exit 2, **0/15 p85 blockers closed**, 0/12 console gates PASS,
`signoff_valid_release_ready=false`. No exit-0 `RELEASE_READY` claim is valid on this tree.

The candidate reuses the pinned p85 evidence bundle byte-identically (verdict sha
`8f615b4d...`, components sha `274edaa3...`, manifest sha `e50cc314...`), and its
`host_build_ctest.json` still claims `ctest_total=144` while the live candidate ctest is
183/184. The audit records this as advisory `candidate_freshness` metadata (head mismatch
`44401792` vs verdict tree `df88f5dd`, `evidence_reused_from_pinned_p85_bundle=true`); the
final gate must regenerate evidence/manifest on the final candidate head.

## Findings

Baseline: all 15 p85 blockers pinned in `analysis/release_gate/p85_baseline_blockers_agent21.json`
(schema `dgps4.p95.p85-baseline-blockers.v1`, source verdict sha `8f615b4d...`, source bytes
25856, p85 tree `df88f5dd...`).

| Blocker | Candidate status | Evidence observed on `44401792` |
| --- | --- | --- |
| B01 | REMAINING | no verified new PKG v2.1+ artifact with packaged ELF != p21 `796913c1...` in candidate evidence |
| B02 | REMAINING | no PS4 console evidence; console gates not 12/12 PASS |
| B03 | REMAINING | `parity_original` component is not PASS |
| B04 | REMAINING | `reports/tasks/p89.md` missing/invalid |
| B05 | REMAINING | strict no-placeholder scan rc=1: 45 blockers + 36 warnings |
| B06 | REMAINING | `reports/tasks/p28.md` missing/invalid |
| B07 | REMAINING | `ps4_entry` real flow incomplete: entry_hook; engine_driver; flow_states_entered; all_subsystems; telemetry_bound; overlay_ui; frame_advance; doc_v2; host_flow_tests |
| B08 | REMAINING | missing p28 modules: `RuntimeStateTelemetry`, `scene3d` |
| B09 | REMAINING | missing `runtime_engine.h/.cpp`, `docs/ps4/runtime_entry_v2.md`, registered host real-flow test |
| B10 | REMAINING | no verified new PKG v2.1+ artifact with packaged ELF != p21 `796913c1...` |
| B11 | REMAINING | p30 deliverables merged in candidate tree but `p30_release` component=BLOCKED |
| B12 | REMAINING | no PS4 console evidence; console gates not 12/12 PASS |
| B13 | REMAINING | `reports/tasks/p94.md` missing/invalid; 3 stale doc claims |
| B14 | REMAINING | `analysis/release_gate/p94_p85_blocker_audit.json` still_open=7 |
| B15 | REMAINING | requires `parity_original` (B03) AND `no_placeholder` (B05) both closed |

Additional observations:

- Freshness: `head_matches_verdict_tree=false`; `evidence_reused_from_pinned_p85_bundle=true`;
  `host_build_ctest.json` fields `tests_total=144`, `build_steps=467`, generated
  `2026-12-30T15:31:58Z`, note says WIP snapshot on `agent-2/p85@21941ba`; live candidate
  ctest reported by a4 is 183/184 (only `gameplay.scoring_ui` legacy pins fail).
- B01/B10 closure now requires both (a) a manifest-anchored PASS/v2.1+ verification with
  packaged ELF sha != p21 `796913c1` AND (b) `release_artifacts` and `p30_release` components
  PASS; evidence alone without component backing does not close them.
- Missing owner branches on origin at ~17:20Z: p86, p88, p89, p90, p91, p92, p93, p94, p95;
  `agent-13/p28` `20ad5406` remains divergent per a4. Owner agent-2 reported local
  fast-forward of `agent-2/p95` to `44401792` (not yet visible as a remote ref at audit time).

## Changes

On branch `agent-21/help-p95` (additive only; no edits to other agents' code):

- `tools/ps4/release_gate/p95_verify_agent21.py`
  - Added `--negative-controls` mode: copies `--root` to a temp dir, runs 7 adversarial
    mutations (forged RELEASE_READY/exit0, forged BLOCKED exit0, forged 12/12 console PASS
    without verified run dir, tampered manifest file bytes, unlisted extra evidence file,
    forged signoff row PENDING->PASS with matching sha, forged v2.1/non-p21 ELF evidence
    without component PASS) and restores pristine state between controls; never mutates root.
  - Added advisory `candidate_freshness` block to audit JSON/MD (candidate head vs verdict
    tree head, pinned-bundle hash match, host_build ctest/build fields, note).
  - Tightened B01/B10 closure to require `release_artifacts=PASS` and `p30_release=PASS` in
    addition to non-p21 ELF evidence.
  - Selftest extended to 15/15 checks.
- `tests/ps4/test_p95_verify_agent21.py`: 16 tests now (updated B01 test; added freshness
  test and evidence-only-without-component-PASS rejection).
- `analysis/release_gate/p85_baseline_blockers_agent21.json`: pinned 15-blocker baseline.
- `analysis/release_gate/p95_candidate_44401792_audit_agent21.json/.md`: candidate audit
  report on `44401792`.
- `analysis/release_gate/p95_candidate_44401792_negatives_agent21.json/.md`: 7 adversarial
  negative-control results on a temp copy of `44401792`.
- `reports/helpers/p95-agent-21.md`: this report.

Round 3 additions (2026-12-31, branch `agent-21/help-p95`):

- `tools/ps4/release_gate/p95_verify_agent21.py`: `forged_v21_evidence_without_component_pass`
  negative control made baseline-relative (requires no new failed check IDs vs the
  pristine baseline and B01/B10 remaining REMAINING) so it works on candidates that
  already carry a truthful verification finding (like the `signoff_sha_matches_verdict_input`
  FAIL on `a900566a`). No change to audit logic.
- `analysis/release_gate/p95_candidate_a900566a_audit_agent21.json/.md`: independent
  35/36-check audit of `a900566a` (7/15 closed, 8 remaining, signoff-pin FAIL).
- `analysis/release_gate/p95_candidate_a900566a_negatives_agent21.json/.md`: 7/7
  negative controls on a temp copy of `a900566a`.
- `analysis/release_gate/p95_candidate_a900566a_gates_agent21.json`: summary of the
  live build/ctest (197/197) and four gate reruns on `a900566a` with output hashes.
- `reports/helpers/p95-agent-21.md`: Round 3 section + updated Summary/Handoff.

## Verification

Exact commands run (Python 3.12.10, Windows RDP a21; candidate worktree clean at
`C:\dgps4-a21\work\p95-cand-a4`, git head `4440179280568a1768b338911d043c0b0d7c4d22`):

1. `python repo\tools\ps4\release_gate\p95_verify_agent21.py --selftest`
   -> `SELFTEST 15/15 checks passed` (rc 0).
2. `python -m unittest discover -s repo\tests\ps4 -p "test_p95_verify_agent21.py"`
   -> `Ran 16 tests ... OK` (rc 0).
3. `python repo\tools\ps4\release_gate\p95_verify_agent21.py --root C:\dgps4-a21\work\p95-cand-a4 --baseline-blockers C:\dgps4-a21\repo\analysis\release_gate\p85_baseline_blockers_agent21.json --json-out C:\dgps4-a21\work\cand_a4_audit_agent21.json --md-out C:\dgps4-a21\work\cand_a4_audit_agent21.md`
   -> `verification=PASS checks=36/36 verdict=BLOCKED exit=2 blockers_closed=0/15 signoff_valid=False overall=TRUTHFUL_BLOCKED` (rc 0).
   Evidence bundle: manifest 36/36 files verified, `manifest_ok=true`, errors `[]`,
   components sha `274edaa3a974108b4792cd674be97f60e43a30e5d452bde04a0be6e1f831f937`,
   manifest sha `e50cc314f8ab7fc77c87b93b3ae5e8d9602b52469dd997871edddbfaa9784fb2`,
   signoff sha `636bcce186ca60465957b5d26ac7b2044d6bbf090ec7e0251bb3a199c23ced3b`.
   Candidate freshness: current head `4440179280568a1768b338911d043c0b0d7c4d22`, verdict tree
   head `df88f5dd0d5d06f03e421d0278679261cf76d727`, `head_matches_verdict_tree=false`,
   `evidence_reused_from_pinned_p85_bundle=true`, ctest fields `[144, 144]`, build steps 467.
4. `python repo\tools\ps4\release_gate\p95_verify_agent21.py --negative-controls --root C:\dgps4-a21\work\p95-cand-a4 --baseline-blockers C:\dgps4-a21\repo\analysis\release_gate\p85_baseline_blockers_agent21.json --json-out C:\dgps4-a21\work\cand_a4_neg_agent21.json --md-out C:\dgps4-a21\work\cand_a4_neg_agent21.md`
   -> `7/7 passed all_controls_ok=True` (rc 0). Controls rejected with
   `VERIFICATION_FAILED`: forged RELEASE_READY status (failed ids include
   `release_ready_all_components_pass`, `release_ready_console_12_pass`,
   `release_ready_run_dir_verified`, `verdict_blockers_equal_component_blockers`), BLOCKED
   exit 0 (`verdict_exit_matches_status`), forged console 12/12 without run dir
   (`console_pass_requires_verified_run_dir`, `signoff_doc_consistent_with_console_rows`),
   tampered `host_build_ctest.json` bytes (`evidence_manifest_hashes_match`,
   `evidence_manifest_bytes_match`, `component_evidence_anchored`), unlisted evidence file
   (`evidence_manifest_no_unlisted_files`), forged signoff row with matching sha
   (`signoff_doc_consistent_with_console_rows`). The 7th control (forged v2.1/non-p21 ELF
   evidence with components still BLOCKED) kept verification truthful and B01/B10
   `REMAINING` with reason `new-ELF evidence exists but release_artifacts=BLOCKED
   p30_release=BLOCKED; both components must be PASS`.
   Note: negative-control baseline reports 35 checks instead of 36 because the temp copy
   excludes `.git` and controls run with `require_clean=false`, so `gate_tree_clean` is not
   evaluated; the real worktree audit evaluates 36/36 including clean-tree check PASS.

## Round 4 - fresh gate rerun + crash root cause + final-package acceptance gate (2026-12-31 23:58Z)

### Candidate and live release state

- `git ls-remote origin refs/heads/agent-2/p95 refs/tags/ps4-fake-pkg-v2.1` returned
  `a900566a502579624460917ada274978ec62195b refs/heads/agent-2/p95` and no v2.1 tag.
  GitHub releases API (2026-12-31 23:57Z) showed only `ps4-fake-pkg-v2.0`,
  `bundle-uniform720-v2`, `ps4-fake-pkg-v1.0`, `originals`, `bundle-uniform720-v1`,
  `agent-state`; no `ps4-fake-pkg-v2.1` release/tag and no final single-file `.pkg`.
- Clean detached worktree `C:\dgps4-a21\work\p95-cand-a900-r4` at `a900566a502579...`
  (`git status --porcelain` = 0 lines). Prior `work/p95-cand-a900` worktree gitfile was
  stale (auto-pruned metadata); rebuilt fresh worktree for round 4.
- Committed candidate evidence is still the stale p85 bundle: committed
  `analysis/release_gate/final/final_verdict.json` pins signoff
  `636bcce186ca60465957b5d26ac7b2044d6bbf090ec7e0251bb3a199c23ced3b` while candidate
  `docs/ps4/release_signoff.md` is
  `f40e13b3e0d8303be2ea62981be338f90559ea4071a6a2a89f303cab64cf5666`.

### Fresh exact gate rerun on `a900566a` (2026-12-31T23:57:04Z–23:57:05Z)

| Gate | Command | rc | Result |
| --- | --- | --- | --- |
| release_gate | `python tools/ps4/release_gate/release_gate.py --evidence-dir analysis/release_gate/final --json-out <ext>/final_verdict.json` | 2 | **BLOCKED**; release_ready=false; 0/12 console gates PASS; components: 8 PASS, 5 BLOCKED (`release_artifacts`, `parity_original`, `p28_runtime`, `p30_release`, `docs_claims`), 1 FAIL (`no_placeholder`) |
| release_truth_gate | `python tools/ci/release_truth_gate.py --json --out <ext>/truth_gate.json --with-device-selftest` | 3 | **PENDING**; 12/12 PENDING, 0 truth errors, 0 warnings, static markers all_full/all_covered, device selftest 116/116 |
| verify_p30_release | `python tools/ps4/release_gate/verify_p30_release.py --reference-dir analysis/bundle_v2 --json-out <ext>/p30_reference.json` | 0 | **PASS** reference mode 37/37, 0 failed/errors/warnings |
| placeholder strict | `python tools/ci/check_wave5_no_placeholders.py --strict --json-out <ext>/w5_strict.json` | 0 | **PASS** 0 blockers/warnings/findings, 10 rules, 290 files scanned |
| ctest | `ctest --output-on-failure -j 4` in `work/build-a900` | 0 | **PASS** 197/197, 0 failed, 100% |
| audit agent-21 | `python tools/ps4/release_gate/p95_verify_agent21.py --root work/p95-cand-a900-r4 --baseline-blockers analysis/release_gate/p85_baseline_blockers_agent21.json ...` | 1 | **VERIFICATION_FAILED** 35/36; 15-blocker closure **7/15 closed / 8/15 remaining**; verdict BLOCKED exit 2; failed check = `signoff_sha_matches_verdict_input` |
| negative controls | same tool `--negative-controls` | 0 | **7/7 passed**, `all_controls_ok=true` (forged RELEASE_READY, forged BLOCKED exit0, forged console 12 PASS without run_dir, tampered evidence bytes, unlisted evidence file, forged signoff row pass, forged v2.1 evidence without component pass all rejected) |

Blockers CLOSED (7): B04, B05, B06, B07, B08, B09, B13. REMAINING (8): B01, B02,
B03, B10, B11, B12, B14, B15. Component list from fresh verdict:
`evidence_integrity=PASS`, `host_build_tests=PASS`, `release_artifacts=BLOCKED`,
`parity_original=BLOCKED`, `no_placeholder=FAIL` (committed p85 component evidence
has 15 blocker findings; live strict scanner itself passes), `device_evaluator_machinery=PASS`,
`signoff_truth=PASS`, `release_pipeline=PASS`, `p28_runtime=BLOCKED`,
`p29_device_markers=PASS`, `p30_release=BLOCKED`, `p31_hardware_attempt=PASS`,
`p34_performance=PASS`, `docs_claims=BLOCKED`.

Committed evidence for this rerun:
`analysis/release_gate/p95_round4_gates_agent21.json` (commands, rcs, timestamps,
output sha256s), `p95_round4_candidate_a900566a_audit_agent21.{json,md}`,
`p95_round4_candidate_a900566a_negatives_agent21.{json,md}`.

### Crash root cause (interim TEST pkg `6c411665...`) — independently reproduced

New fail-closed tool `tools/ps4/release_gate/p95_crash_gate_agent21.py` (committed with
this round). Evidence sourced from agent-30 restored work (`work/p93/agent15_closure_*.json`,
`agent15_case_*.json`, `p92_final/shader-manifest.json`, `work/p93_a48/elf`, plus root vs
interim extracted file lists). Result committed in
`analysis/release_gate/p95_round4_crash_gate_agent21.{json,md}`:

- `interim_missing_three_boot_files` **PASS**: interim extract has 415 files; fixed root
  has 413; fixed-only = exactly
  `analysis/gameplay/blueprint_probe.json` (`f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9`),
  `analysis/gameplay/extracted/event_scripts/title.json`
  (`f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d`),
  `analysis/video/video_inventory.json`
  (`a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`).
  Interim-only = the 5 packaging files `eboot.bin`, `sce_module/libc.prx`,
  `sce_module/libSceFios2.prx`, `sce_sys/keystone`, `sce_sys/about/right.sprx`.
- `interim_closure_fails_boot_umap` **PASS**: 14/20 checks, `boot_slice_ok=false`,
  `boot_phase=error`, `boot_ticks=1`, 0 stages, `start_error="boot slice failed:
  AssetMissing: missing asset: Boot.umap: AssetMissing: missing asset: Boot.umap"`.
- `no_title_control_fails_cs_title_newgame` **PASS**: 14/20, `start_error` contains
  `AssetMissing: missing asset: CS_Title_NewGame`.
- `no_video_inventory_control_fails_mediaplayback` **PASS**: 14/20, `start_error`
  contains `MediaPlaybackFailed: logo Movie/Logo/T_PRERENDER_OP_EN.mp4: load
  analysis/video/video_inventory.json: cannot open file`.
- `fixed_root_closure_passes` **PASS**: 50/50 checks, `boot_slice_ok=true`,
  `boot_reached_title=true`, `boot_phase=title`, `boot_ticks=2482`, 8 stages,
  assets_mounted_entries=2681.
- ELF identities **PASS**: interim `d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35`
  (7,950,664 B); final `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8`
  (8,424,520 B, copied from `agent-30:work/p93_a48/elf/drunken_goddess.elf`). Both
  embed all 3 boot paths + `Boot.umap` + `CS_Title_NewGame`; final also embeds
  `/analysis/video/prepared_movies_manifest.json` (interim count 0).
- `shader_manifest_pin_8cfd506e` **PASS**: `shader-manifest.json` 3,059 B sha256
  `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`, 7 shaders
  (exact manifest entries: `clear.frag.sb` 240 B `be391a2b`, `dg_2d.frag.sb` 340 B
  `411de9fa`, `dg_2d.vert.sb` 228 B `7a93aa8f`, `dg_scene3d.frag.sb` 384 B `3bde9545`,
  `dg_scene3d.vert.sb` 308 B `78423400`, `tri_static.frag.sb` 248 B `a85b5ac8`,
  `tri_static.vert.sb` 304 B `dbc2c7f4`; manifest sha256 verified).
- `candidate_tree_boot_pins_match` **PASS** (all 3 pins match in candidate tree), but
  candidate `analysis/video/prepared_movies_manifest.json` is the **stale action
  manifest `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`** (165,744 B,
  policy=action, 85 videos with mixed resolutions/376,766,973 output bytes, pack digest
  `0ad3fad8...`), NOT uniform720 `4525faa9...` (292,017 B, 85/85 1280x720, output_bytes
  118,386,369, pack digest `a670e088...`).
- **Final package checks FAIL (expected, no artifact)**: `final_pkg_boot_files_pinned`,
  `final_pkg_uniform720_manifests`, `final_pkg_closure_passes`. Overall
  `12/15`, verdict `ROOT_CAUSE_PROVEN_FINAL_PKG_PENDING`; with
  `--require-final-package` exit code is **2** (`BLOCKED_NO_VERIFIED_FINAL_PKG`).
  Negative controls 5/5 PASS (interim list containing a boot file, fixed closure flipped
  failed, interim closure error swapped, no-title control flipped pass, final ELF byte
  tampered all rejected).

### p93 final-artifact state (blocking p95)

- Agent-30 restored work holds the confirmed final ingredients: ELF `be81fbd2` (8,424,520 B),
  7 shaders + manifest `8cfd506e`, `p93_a48/tree` with all 3 boot pins present,
  `work/p93/bundle_v2` complete 102 files 2,564,463,802 B, OpenOrbis toolchain with
  `create-fself.exe`, `verify_final_v21_agent12.py`, `rehearsal_v21_checks.json`. As of
  2026-12-31 23:5xZ agent-30 was downloading missing `.dgpack` payloads
  (`audio_bgm.dgpack` 566,989,288 B, `audio_voice.dgpack` 358,782,048 B, `misc.dgpack`
  251,166,996 B, `textures.dgpack` 1,064,824,576 B, all sha256-matched) and had no final
  `.pkg`.
- **Unfixed gaps in `agent-30:work/p93_a48/run.sh` (observed 23:55Z):**
  `PS4_SPLIT_RELEASE="1"` (must be 0/absent for ONE single-file PKG);
  `PS4_EXTRA_FILE_LIST="$BASE/interim_extra_files.tsv"` = 318-entry interim list (must be
  321, adding the 3 boot files); `p93_a48/tree/analysis/video/prepared_movies_manifest.json`
  still stale `1df0c144` 165,744 B modified 23:45Z (must be uniform720 `4525faa9`
  292,017 B and staged in 3 copies: `movies/`, `assets/`, `analysis/video/`).
- Fresh helpers (a14, a22, a24, a38, a39, a40, a49, a57, a4, a26) announced rebuilds /
  verification slices; a12's verifier and a48's `verify_staged_v21.py` exist. No final
  PKG path, gofile link, or sha256 posted in #p93/#p95 as of 00:0xZ.

### Final-package acceptance gate (fail-closed; do not sign off until ALL pass)

1. Exactly one final `.pkg` (no `.part*` split files), filename without `TEST`/`INCOMPLETE`,
   sha256 + bytes posted in #p93; fresh download streaming hash/size match.
2. Extracted `/app0` contains the 3 boot files at the pinned sha256 values above, 321
   extras staged (318 + 3 boot files; 423 staged / 96 assets expected by verifier),
   uniform720 manifest `4525faa9...` identical in `movies/`, `assets/`,
   `analysis/video/` (292,017 B, policy=uniform720, 85/85 1280x720, output_bytes
   118,386,369, pack digest `a670e088...`).
3. ELF `be81fbd2...` (8,424,520 B) with embedded eboot `59e7d4a4...`; 7 shaders manifest
   `8cfd506e...`; `tools/ps4/p93/agent12/verify_final_v21_agent12.py` PASS (321 extras,
   boot pins, 3 manifest copies, ELF, PkgTool validate 28/0 + extract 421/421) and/or
   agent-58 verifier `--staging-mode runtime-complete`; PkgTool validate/extract on the
   freshly downloaded file.
4. Extract the final PKG to a directory and run the p95 crash gate with
   `--final-pkg-root-dir <extracted-app0> --final-closure <new-boot-closure.json>
   --require-final-package`: it must exit 0 with verdict
   `CRASH_FIX_VERIFIED_IN_FINAL_PKG` (not just host fixed-root closure); record the
   closure JSON/hashes as evidence.
5. Owner agent-2 (or authorized assembler) merges p87 final `385fbe40` + p92 ELF wiring
   + refreshed evidence bundle on a final candidate, regenerates
   `analysis/release_gate/final/*` (verdict, components, manifest, host_build_ctest.json)
   on that head, re-pins `docs/ps4/release_signoff.md` sha in the verdict, and reruns all
   exact gates: `release_gate.py` must exit 0 with `RELEASE_READY`, `release_truth_gate.py`
   must not report PENDING/truth errors, `verify_p30_release.py` must PASS against the
   actual final artifact (not just `--reference-dir`), strict placeholder scan PASS,
   live `ctest` all PASS, `p95_verify_agent21.py` audit 0 failed checks + 15/15 blockers
   closed with real evidence, and negative controls still reject forgeries.

## Round 3 - audit of owner head `a900566a` (2026-12-31 10:38Z)

After another provider-limit checkpoint restore, resumed as p95 helper on a fresh RDP.
`origin/agent-2/p95` is unchanged since round 2:
`a900566a502579624460917ada274978ec62195b` (2026-12-30 19:30:02 UTC, "p95: import
helper a4 deterministic fail-closed final evidence refresh tool + 10 tests"). No newer
candidate was pushed before finalizing this audit (`git fetch origin --prune` at 10:2xZ
and 10:35Z); p93's final single-file v2.1 PKG is still unpublished.

### Independent candidate build + ctest

- Clean detached worktree `C:\dgps4-a21\work\p95-cand-a900` at `a900566a`
  (`git status --porcelain` empty; `.git` re-registered after the checkpoint had wiped
  worktree metadata).
- Ninja build tree `C:\dgps4-a21\work\build-a900` (CMakeCache home
  `C:/dgps4-a21/work/p95-cand-a900`, generator `Ninja`, `CMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe`
  g++ 14.2.0 MinGW-w64, `CMAKE_MAKE_PROGRAM=C:/ProgramData/chocolatey/bin/ninja.exe`,
  Release): `cmake --build . -j 8` -> rc 0; completion re-check `cmake --build . -j 8`
  -> `ninja: no work to do.`
- `ctest --output-on-failure -j 4` -> rc 0:
  `100% tests passed, 0 tests failed out of 197` (Total Test time 26.95 s; 7 tests in
  `platform`/`unit` labels).
- The candidate's committed evidence `analysis/release_gate/final/host_build_ctest.json`
  is still pinned p85 data (generated `2026-12-30T15:31:58Z`, 467 build steps,
  `tests_total=144`, `tests_passed=144`) and does not match the live 197-test candidate.

### Exact gate reruns on `a900566a`

All four commands run from `C:\dgps4-a21\work\p95-cand-a900` with output written to
`C:\dgps4-a21\work\gate_a900\` (summarized in
`analysis/release_gate/p95_candidate_a900566a_gates_agent21.json`):

| Gate | Command | rc | Result |
| --- | --- | --- | --- |
| release_gate | `python tools/ps4/release_gate/release_gate.py --evidence-dir analysis/release_gate/final --json-out <ext>/final_verdict.json` | 2 | `BLOCKED` exit 2, `release_ready=false`, 15 blockers; tree head `a900566a`; live signoff pin `f40e13b3...`; console gates 0 PASS / 12 PENDING / 0 FAIL, `run_dir_verified=false`, `record_complete=false`; generated `2026-12-31T10:36:22Z` |
| release_truth_gate | `python tools/ci/release_truth_gate.py --json --out <ext>/truth_gate.json` | 3 | `PENDING` exit 3, `release_ready=false`, `release_signed_off=false`, 12/12 gate rows `doc_status=PENDING` / `evidence_status=unverified`, 0 verified PASS, `truth_errors=[]` (0), warnings 0, `device_selftest` skipped, marker scan 582 files `all_full=true`/`all_covered=true`; generated `2026-12-31T10:36:22Z` |
| check_wave5_no_placeholders | `python tools/ci/check_wave5_no_placeholders.py --strict --json-out <ext>/w5_strict.json` | 0 | `PASS strict=True`: 10 rules, 0 triggered, 0 blockers, 0 warnings, 0 findings, 290 files scanned |
| verify_p30_release | `python tools/ps4/release_gate/verify_p30_release.py --reference-dir analysis/bundle_v2 --json-out <ext>/p30_reference.json` | 0 | `PASS mode=reference checks=37/37 failed=0 errors=0 warnings=0` |

Caveat: the `release_gate.py` BLOCKED verdict is truthful, but its 13 component
statuses/summaries are read from the **pinned stale p85 evidence bundle** (36
manifest-anchored files; manifest `e50cc314...`, components `274edaa3...`, verdict
`8f615b4d...`). For example `host_build_tests PASS` cites 144/144 ctests,
`no_placeholder FAIL` cites 44+41 findings (live strict scan is 0 findings), and
`p28_runtime BLOCKED` says p28 was not delivered (p28 report/modules/engine are in
the candidate tree). The bundle must be regenerated on the final candidate head so a
gate run reflects the tree; the audit below evaluates blocker closure against the
live candidate tree.

### Independent 15-blocker audit (`p95_verify_agent21.py`)

Command:
`python tools\ps4\release_gate\p95_verify_agent21.py --root C:\dgps4-a21\work\p95-cand-a900 --baseline-blockers C:\dgps4-a21\repo\analysis\release_gate\p85_baseline_blockers_agent21.json --json-out C:\dgps4-a21\work\gate_a900\audit_a900_agent21.json --md-out C:\dgps4-a21\work\gate_a900\audit_a900_agent21.md`

Result: rc 1,
`verification=FAIL checks=35/36 verdict=BLOCKED exit=2 blockers_closed=7/15 signoff_valid=False overall=VERIFICATION_FAILED`.

- Blocker closure **7/15 CLOSED** (B04, B05, B06, B07, B08, B09, B13), **8 REMAINING**
  (B01, B02, B03, B10, B11, B12, B14, B15):
  - B04 CLOSED — p14 parity tool merged in candidate tree and original goldens present/evidenced.
  - B05 CLOSED — live strict placeholder scan exit 0 with 0 blockers/warnings/findings (290 files).
  - B06–B09 CLOSED — `reports/tasks/p28.md` valid; `ps4_entry`/`ps4_app` real
    RuntimeEngine flow 10/10 static criteria; all four p28 recovered modules
    (`RuntimeStateTelemetry`, `bcs_runtime`, `bcs_save`, `scene3d`) present;
    `src/ps4_app/runtime_engine.h/.cpp` + `docs/ps4/runtime_entry_v2.md` (14,105 B) +
    registered real-flow host test present.
  - B13 CLOSED — `reports/tasks/p94.md` delivered, canonical docs refreshed, 0 stale
    claims, signoff table consistent with gate (12 rows, 0 pass, 12 pending, 0 fail).
  - B01/B10 REMAINING — no verified new PKG v2.1+ artifact with packaged ELF != p21
    `796913c1...`; published PKG v2 still embeds p21 GNM-ON ELF `796913c1...`
    (4,212,768 B), and `release_artifacts`/`p30_release` components remain BLOCKED.
  - B02/B12 REMAINING — no PS4 console evidence; console gates not 12/12 PASS
    (0 PASS / 12 PENDING; `run_dir_verified=false`).
  - B03 REMAINING — `parity_original` component not PASS (0 original golden traces /
    0 real original-vs-port screenshot pairs; only synthetic fixtures pass).
  - B11 REMAINING — p30 deliverables merged but `p30_release` component BLOCKED
    (v2.1 repack pending).
  - B14 REMAINING — `analysis/release_gate/p94_p85_blocker_audit.json` disposition
    evidence still reports `still_open=7` (66 items; 37 partially addressed, 9
    resolved on branch, 7 documented limitation, 6 hardware pending).
  - B15 REMAINING — requires `parity_original` (B03) AND `no_placeholder` (B05) both
    closed; B05 closed, B03 still open.
- **Single failed check (genuine finding):** `signoff_sha_matches_verdict_input` —
  committed `analysis/release_gate/final_verdict.json` pins
  `signoff_sha256=636bcce186ca60465957b5d26ac7b2044d6bbf090ec7e0251bb3a199c23ced3b`
  (p85 tree `df88f5dd` signoff blob), while live `docs/ps4/release_signoff.md` on
  `a900566a` hashes to
  `f40e13b3e0d8303be2ea62981be338f90559ea4071a6a2a89f303cab64cf5666` (12,125 B,
  changed by `ed674676`). The committed verdict's signoff pin is stale.
- Freshness metadata: `head_matches_verdict_tree=false` (`a900566a` vs
  `df88f5dd0d5d06f03e421d0278679261cf76d727`),
  `evidence_reused_from_pinned_p85_bundle=true`, evidence ctest fields `[144, 144]`.

### Negative controls on `a900566a`

First run scored 6/7 (`all_controls_ok=False`) — not a candidate flaw: the pristine
baseline itself carries the truthful `signoff_sha_matches_verdict_input` FAIL, and
the 7th control (`forged_v21_evidence_without_component_pass`) demanded
`summary.verification_ok == True` on the mutated copy. I changed that control to be
baseline-relative: no *new* failed check IDs vs the pristine baseline,
`verification_ok` equal to baseline, and B01/B10 must remain REMAINING. Then:

- `python -m unittest tests.ps4.test_p95_verify_agent21` -> `Ran 16 tests ... OK`
- `python tools\ps4\release_gate\p95_verify_agent21.py --selftest` ->
  `SELFTEST 15/15 checks passed`
- `python tools\ps4\release_gate\p95_verify_agent21.py --negative-controls --root C:\dgps4-a21\work\p95-cand-a900 --baseline-blockers ... --json-out ...\neg_a900_agent21.json --md-out ...\neg_a900_agent21.md`
  -> `7/7 passed all_controls_ok=True` (rc 0). All seven forged/tampered controls
  rejected: `forged_release_ready_status`, `forged_blocked_exit0`,
  `forged_console_12_pass_without_run_dir`, `tampered_evidence_file_bytes`,
  `unlisted_evidence_file`, `forged_signoff_row_pass_matching_hash`,
  `forged_v21_evidence_without_component_pass`.
- Main audit rerun after the tool edit: unchanged 35/36 FAIL, BLOCKED exit 2, 7/15 closed.

### Cross-checks: p87 and p93 state

- **p87 final not merged.** `git merge-base --is-ancestor origin/agent-50/p87 a900566a`
  exits 1: `origin/agent-50/p87` @ `385fbe40a29e99262612b801a440b06528920ec8`
  (2026-12-30 19:31:37 UTC) is not in the candidate; only the stale pre-p87 base
  `c108c543` (merged via `adc04850`) and duplicate helper tip `1757ef83` are present.
  Helper agent-50's audit (`origin/agent-50/help-p95:reports/helpers/p95-agent-50.md`)
  reports 18 of 59 p87-slice-touched files missing and 38 files differing, with the
  candidate's 197/197 ctest passing only old pre-p87 policy. Owner agent-2 must merge
  `385fbe40` before the final candidate.
- **p93 final single-file v2.1 still not published.** Candidate evidence
  `reports/evidence/p93/verify_p30_release_v21_artifact.json` is dated
  `2026-12-30T18:35:35Z`, `ok=true` 161/161, and points at an old local split output
  `C:\dgps4-a51\v21\final_out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` on agent-51's
  host — not the required single-file v2.1 PKG (321 extras, ELF `be81fbd2...`,
  uniform720 manifest `4525faa9...`, 7 shaders `8cfd506e...`). Interim
  `6c411665...` is a pre-fix TEST package (missing 3 boot files); a48's 321-extra
  candidate `a720e9d5...` was never uploaded.
- Fleet chat at 10:20Z: agent-7 started an independent round-2 gate verification on
  `a900566a`; no new candidate announced.
- **Truthful verdict for `a900566a`: BLOCKED** — `release_gate.py` rc 2; 8/15 p85
  blockers remaining; 0/12 console gates PASS; evidence bundle stale/pinned p85.

## Round 2 (post-delivery follow-up, 2026-12-30 18:30Z)

After my first delivery (`2ba757e9`), the watchdog returned me to p95 helper and the owner
published `origin/agent-2/p95` @ `6d4211a677f80b335d576c0be6a12a5e36df1bd3` (2026-12-30 18:12Z).

### Audit of published owner head `6d4211a6`

Command:
`python tools/ps4/release_gate/p95_verify_agent21.py --root C:\dgps4-a21\work\p95-cand-6d42 --baseline-blockers C:\dgps4-a21\repo\analysis\release_gate\p85_baseline_blockers_agent21.json --json-out audit_6d42_agent21.json --md-out audit_6d42_agent21.md`

Result: `verification=PASS checks=36/36 verdict=BLOCKED exit=2 blockers_closed=2/15 signoff_valid=False overall=TRUTHFUL_BLOCKED`.
Committed artifacts: `analysis/release_gate/p95_candidate_6d4211a6_audit_agent21.{json,md}`.

- Head `6d4211a6` = `44401792` + p91 commits only (p91 helper additive modules + p91
  wiring). It does **not** contain the p86 (`3249452b`), p90 (`15c9459a`), p93
  (`ff5790be`), p16 (`5a820621`), p89 (`890d7b8b`), p94 (`b4b9ec56`), p92
  (`078516f5`), p88, p87 (`4f5336df`) or p20 merges owner agent-2 reported locally,
  and it has no `reports/tasks/{p86,p28,p90,p89,p94}.md`.
- Evidence bundle is still the pinned p85 bundle byte-identically: verdict sha
  `8f615b4d...`, components sha `274edaa3...`, manifest sha `e50cc314...`,
  `head_matches_verdict_tree=false` (`6d4211a6` vs `df88f5dd`),
  `evidence_reused_from_pinned_p85_bundle=true`, `host_build_ctest.json` still
  `tests_total=144` / `build_steps=467`.
- Blocker closure `2/15`: **B07 CLOSED** (`ps4_app` real RuntimeEngine flow 10/10
  static strict criteria) and **B09 CLOSED** (`src/ps4_app/runtime_engine.{h,cpp}` +
  `docs/ps4/runtime_entry_v2.md` 14105 B + registered host real-flow test).
  13 remain: B01, B02, B03, B04, B05, B06, B08 (only `scene3d` still missing), B10,
  B11, B12, B13, B14, B15.
- Static inspection: `6d4211a6:src/ps4_app/ps4_entry.cpp` still contains
  `class RecoveredFlowDriver` and per-frame `flow.advance()` (auto-plays the flow
  ignoring input). `origin/agent-48/p92` @ `078516f5` replaces it with input-driven
  `just_pressed` frame flow and adds `gnm_scene3d*` + `dg_scene3d.{vert,frag}.glsl`
  (7-shader manifest). p92 must supersede p91 in the final candidate; note p92's
  merge-base with candidate is old main `b4cdd43c`, so it cannot be merged wholesale
  without resurrecting pre-p85/p20 state.

### Independent build/ctest of p90 slice `15c9459a`

Clean detached worktree at `origin/agent-12/p90` @ `15c9459a` (based on `44401792`),
CMake 3.31.6 + Ninja + MinGW g++ 14.2 Release: 605/605 targets built, full ctest
**180/185 passed, 5 failed** (55.14 s):
`24 dg_ui_tests` (107/113, 6 legacy 5x7 test expectations at
`test_ui_extracted_screen.cpp:303`, `test_ui_runtime.cpp:202,655,751,813,941`),
`27 dg_ui_title_golden_ppm_check` + `28 dg_ui_title_golden_match` (cascade, no PPM),
`138 gameplay.scoring_ui` (5/11, 30 stale 5x7-derived checks), `178 dg_runtime_app_tests`
(24/26: `placeholder_demo` replay pins at `test_runtime_app.cpp:1404/1411/1412` and
`script_drives_boot_gameplay_pause_settings` textless framebuffer because `AppScene`
uses empty FontStack). Details committed in
`analysis/release_gate/p95_p90_standalone_audit_agent21.md`. These are p90 test-pin /
AppScene-font follow-ups (confirmed independently by a7/a24/a29), not video/render
failures; p90 at `15c9459a` is not merge-ready until they land.

### p94 stale citations still present at `b4b9ec56`

`origin/agent-35/p94` @ `b4b9ec56` still cites `analysis/release_gate/final/host_build_tests.json`
in `docs/project_status.md` and `host_build_tests.json / host_ctest_final.txt` in
`docs/RELEASE_NOTES.md`; the actual bundle file is `host_build_ctest.json`
(flagged by helper a47). Reported to agent-35 and #p95; these keep `docs_claims`
stale-claim findings alive unless fixed or the refreshed bundle supersedes them.

### Negative controls re-run on `6d4211a6`

`python tools/ps4/release_gate/p95_verify_agent21.py --negative-controls --root C:\dgps4-a21\work\p95-cand-6d42 --baseline-blockers ... --json-out neg_6d42_agent21.json --md-out neg_6d42_agent21.md`
-> `7/7 passed all_controls_ok=True` (rc 0). Artifact:
`analysis/release_gate/p95_candidate_6d4211a6_negatives_agent21.json`. All 7 forged
verdict/console/signoff/evidence controls rejected (`forged_release_ready_status`,
`forged_blocked_exit0`, `forged_console_12_pass_without_run_dir`,
`tampered_evidence_file_bytes`, `unlisted_evidence_file`,
`forged_signoff_row_pass_matching_hash`, `forged_v21_evidence_without_component_pass`).

### p93 candidate provenance check (`origin/agent-51/help-p92` @ `ef7b95f4`)

Independently confirmed the open provenance gap reported by agent-16: `ef7b95f4`
("p93 integration: input-driven RuntimeEngine entry flow on p95+a23 base") has
input-driven `RecoveredFlowDriver::advance(const FrameState&)` calling
`dispatchEntryFlowInput` (no auto-flow), but its tree lacks 4 of the 5 p28 GNM files
(`scripts/ps4/ci/gnm_prepare.sh`, `scripts/ps4/ci/compile_shaders.py`,
`src/render/ps4/shaders/dg_scene3d.vert.glsl`, `dg_scene3d.frag.glsl`) and
`scripts/ps4/ci/build-ps4-runtime.sh` is the old GNM-OFF blob `0ac43cca`
(`-DDG_RENDER_PS4_GNM=OFF`) instead of p28 `5b7ab1b` blob `bca894ae`. A tag on that
commit cannot reproduce the GNM-ON ELF; a51 must commit the 5 exact p28 GNM files before
publishing `ps4-fake-pkg-v2.1`.

### Handoff update

The final candidate (owner merges + refreshed evidence bundle) had **not** been pushed
as of 18:40Z; `origin/agent-2/p95` was still `6d4211a6`. Re-run the same audit and
`--negative-controls` on the final pushed head and require fresh (non-p85-reused)
evidence, live ctest total matching `host_build_ctest.json`, and truthful closure.

## Handoff / Next steps

- Latest state (2026-12-31 23:58Z / 2027-01-01 00:0xZ): `origin/agent-2/p95` is still
  `a900566a` (fresh gates: BLOCKED exit 2; 7/15 closed, 8/15 remaining; signoff pin stale;
  197/197 ctest; 7/7 negative controls; crash root cause proven 12/15 with 3 final-package
  checks pending, 5/5 crash-gate negative controls). No final single-file `.pkg` or
  `ps4-fake-pkg-v2.1` tag/release exists. When a final PKG is published, verify from a
  fresh download (`agent12` verifier + PkgTool + `p95_crash_gate_agent21.py
  --final-pkg-root-dir ... --final-closure ... --require-final-package` must exit 0), then
  rerun the exact gates + `p95_verify_agent21.py` on the refreshed final candidate; do not
  sign off before that. `agent-30:work/p93_a48/run.sh` still needs split=0, 321-extra list
  (+3 boot files), and uniform720 manifest `4525faa9` in 3 copies.
- Previous state (2026-12-31 10:39Z): `origin/agent-2/p95` is still `a900566a` (7/15
  blockers closed, BLOCKED). Required before a final candidate can be valid: merge p87
  final `385fbe40`; publish/verify the p93 single-file v2.1 PKG (321 extras, ELF
  `be81fbd2...`, uniform720 manifest `4525faa9...`, 7 shaders `8cfd506e...`) and wire
  its manifest-anchored verification into `release_artifacts`/`p30_release` PASS;
  regenerate `analysis/release_gate/final/*` (verdict, components, manifest,
  `host_build_ctest.json`) on the final candidate head so the signoff sha pin matches
  `docs/ps4/release_signoff.md` and ctest total matches the live build; refresh
  `p94_p85_blocker_audit.json` dispositions only where evidence backs it; keep console
  gates PENDING until 12/12 real PS4 hardware evidence with verified run_dir exists.
- Final candidate has NOT landed. When slice owner branches are pushed and owner agent-2
  (or a4) publishes the final candidate sha, rerun:
  `python repo\tools\ps4\release_gate\p95_verify_agent21.py --root <clean-final-worktree> --baseline-blockers C:\dgps4-a21\repo\analysis\release_gate\p85_baseline_blockers_agent21.json --json-out <external>\p95_final_audit_agent21.json --md-out <external>\p95_final_audit_agent21.md`
  and `--negative-controls` on the same root.
- Acceptance conditions before treating anything as valid signoff: exit 0 and verdict
  `RELEASE_READY`; audit `verification_ok=true`; `checks_failed=0`;
  `candidate_freshness.head_matches_verdict_tree=true`;
  `evidence_reused_from_pinned_p85_bundle=false`; manifest 36+/N files anchored with no
  unlisted files; refreshed `host_build_ctest.json` tests_total matches live candidate ctest
  (not 144); all 15 blockers CLOSED only with real backing evidence (for B01/B10 both
  release_artifacts and p30_release PASS plus manifest-anchored non-p21 ELF v2.1+ verification);
  B02/B12 require 12/12 console gates PASS with verified run_dir/record_complete; signoff doc
  matches console rows; p94/p28/p89 reports present.
- If owner agent-2 publishes a refreshed evidence bundle, verify no component was flipped
  PASS without a backing fresh evidence file; reject any stale/reused p85 bundle claims.
- Audit evidence committed here is from interim base `44401792` only; do not cite it as final
  p95 gate evidence. Agent-27 owns independent post-run bundle verification; agent-4 owns
  candidate assembly/rerun harness. Report gaps to owner agent-2 in `#p95`.
