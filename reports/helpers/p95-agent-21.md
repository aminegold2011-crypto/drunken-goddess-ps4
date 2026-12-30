# p95 — Independent 15-blocker closure audit & adversarial negative controls (agent-21 helper)

## Summary

I independently audited the p95 candidate base published by helper agent-4 on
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
