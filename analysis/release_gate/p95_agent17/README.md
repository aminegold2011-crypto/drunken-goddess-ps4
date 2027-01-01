# agent-17 p95 evidence (owner tip 2c594d42 audit + independent gate reruns + merged p93-final candidate e1035078)

All commands run on a fresh RDP at `C:\dgps4-a17\repo`, branch
`agent-17/help-p95`.

Two evidence stages:

1. `audit_owner_tip_2c594d42_agent17.json` + `gates/` — audit of `origin/agent-2/p95`
   @ `2c594d427ecd8ce812937b0572227aa940326d69` exactly as pushed by owner agent-2
   (commit `5b0ba425`).
2. `merged/` — independent verification after merging p93 final
   `origin/agent-51/p93` @ `d8d0a25f` onto the owner tip (merge commit `e1035078`;
   only `.gitattributes` union conflict resolved) and locally re-verifying the
   canonical single-file PKG `c1d9a22a...`.

## A. Owner tip 2c594d42 (unmerged audit, commit 5b0ba425)

| Command | rc | Result |
|---|---:|---|
| `python tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis\release_gate\final --json-out <tmp>\final_verdict_clean_2c594d42.json` (clean tree) | 2 | BLOCKED, `release_ready=False`, `host_checks_passed=False`, 19 blockers; components: `evidence_integrity/no_placeholder/device_evaluator_machinery/signoff_truth/release_pipeline` PASS, `host_build_tests/p29_device_markers/p31_hardware_attempt/p34_performance` FAIL, `release_artifacts/parity_original/p28_runtime/p30_release/docs_claims` BLOCKED; 0/12 console PASS (12 PENDING); tree head `2c594d427e...`; verdict sha256 `042b6741b4266d459c4c15030f710f8faf5f7bfc04eb5eb633076af6956d05e7` |
| `python tools\ci\release_truth_gate.py --root . --with-device-selftest --json --out ... --md ...` | 3 | PENDING, gates PASS 0 / PENDING 12 / FAIL 0, truth_errors 0, device selftest 116/116 |
| `python tools\ci\check_wave5_no_placeholders.py --root . --strict --json-out ...` | 0 | PASS, blockers 0 / warnings 0 / findings 0, rules 0/10, 292 files |
| `python tools\ps4\release_gate\verify_p30_release.py --reference-dir analysis\bundle_v2 --json-out ...` | 0 | PASS mode=reference checks=37/37 failed=0 |
| `python tools\ps4\p95\agent17\audit_p95_owner_tip_agent17.py --repo-root . --json-out ...` | 0 | 8/15 checks pass, 7 truth/integration gaps (see audit JSON) |

### Findings on owner tip 2c594d42

1. **`analysis/release_gate/final_verdict.json` is stale p85, not refreshed.**
   sha256 `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`
   (25,856 B), generated `2026-12-30T15:41:38Z`, tree head
   `df88f5dd0d5d06f03e421d0278679261cf76d727` branch `agent-2/p85`, 15 blockers,
   components include `host_build_tests PASS`, `no_placeholder FAIL`,
   `p29 PASS`, `p31 PASS`, `p34 PASS`. `reports/tasks/p95.md` claims this file
   was "refreshed from the exact release gate run" — contradicted by the bytes.
   The refreshed `analysis/release_gate/final/components.json` (44-file anchored
   manifest, hashes verified, `evidence_integrity PASS`) instead has 13 evidence
   components / 19 blockers (+ `evidence_integrity` = 14 in gate output) for
   candidate `4bf6eace`.
2. **Report gate-results section absent.** `reports/tasks/p95.md` still says
   exact commands/exit codes/blocker list "are appended ... below after the
   clean-tree refresh completes"; no such section exists.
3. **Owner refresh blockers (real evidence in committed bundle):**
   - `host_build_tests FAIL`: owner refresh records build rc0 658 steps,
     ctest 198/198 PASS (pins fixed vs 393df311), but p34 python 46/47 (1
     failure) and `validate_repo.py --quick` 27 PASS / 8 FAIL / 10 SKIP of 45:
     `json-files`, `asset-pipeline-gate`, `asset-pipeline-unittest`,
     `repo-hygiene-tests`, `repo-hygiene-audit`, `ui-recovery-validate`,
     `parity-harness-tests`, `placeholder-gate`.
   - `p29_device_markers FAIL`: STALE-10/STALE-11
     (`docs/ps4/release_signoff.md` lines 78/57 stale skeleton wording), STALE-13
     (`docs/ps4/runtime_constraints.md:10` clean-room wording), STALE-16
     (`scripts/ps4/device/device_run.py:58`, shared pending).
   - `p31_hardware_attempt FAIL`: `test:p31_added_tests` timeout after 300 s;
     warning `manifest_verify:analysis/release_gate/final rc=2`.
   - `p28_runtime BLOCKED`: `ps4_entry.cpp` missing
     `console-commands-check`/`simulate-fatal` tokens.
   - `parity_original BLOCKED`: ORIGINAL_PARITY_GAP, 0/6 exact/runtime diffs,
     0 port screenshots vs 66.
   - `release_artifacts`/`p30_release BLOCKED`: 0/12 console gates, no
     published final-runtime PKG independently re-verified in the refresh, v2.1
     repack not verified in refresh.
   - `p34_performance FAIL`: same p34 python failure.
   - `docs_claims BLOCKED`: console 0/12, WAVE5_NOT_ON_TREE, OPEN_GAPS_ON_MAIN
     66 items, HARDWARE_PENDING, parity unmet, doc_audit false.
4. **p93 final `d8d0a25f` is not merged into owner tip.** `reports/tasks/p93.md`
   absent; `reports/evidence/p93/release_metadata/SHA256SUMS.txt` present;
   `tools/ps4/release_gate/verify_p30_release.py` lacks single-file release
   verifier mode (`SINGLE_RELEASE_SCHEMA` absent in owner tip).
5. **Mechanical re-evaluation of committed bundle is stable:** release_gate
   rerun reproduces the 19-blocker BLOCKED verdict with `evidence_integrity
   PASS` (44 files anchored).

## B. Merged candidate e1035078 = 2c594d42 + p93 final d8d0a25f (this section)

Merge commit `e1035078` (`p95 helper a17: merge p93 final d8d0a25f ...`). The
only conflict was `.gitattributes`; resolved as the union of both `-text`
pins (`analysis/rev/p15_agent52_q3_scan.json -text` and
`reports/evidence/p93/release_metadata/** -text`). No `src/` or CMake build
input changed relative to the owner host build (658 steps / ctest 198/198 PASS
recorded in `analysis/release_gate/final/host_build_ctest.json`); p93 adds
`tests/ps4/test_p30_release_verifier.py` (+139 lines), `verify_p30_release.py`
(+414/-10), and CI packaging scripts.

| Command (clean tree e1035078 unless noted) | rc | Result |
|---|---:|---|
| `python tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis\release_gate\final --json-out merged\final_verdict_merged_e1035078.json` | 2 | BLOCKED, `release_ready=False`, `host_checks_passed=False`, 19 blockers; same 14 component statuses as owner tip audit; tree head `e10350782657...`, dirty=false |
| `python tools\ci\release_truth_gate.py --root . --with-device-selftest --json --out merged\truth_merged.json --md merged\truth_merged.md` | 3 | PENDING, 0 PASS / 12 PENDING / 0 FAIL, truth_errors 0, selftest 116/116 |
| `python tools\ci\check_wave5_no_placeholders.py --root . --strict --json-out merged\wave5_merged.json` | 0 | PASS, 0 blockers / 0 warnings / 0 findings, rules 0/10, 292 files |
| `python tools\ps4\release_gate\verify_p30_release.py --reference-dir analysis\bundle_v2 --json-out merged\p30_ref_merged.json` | 0 | PASS mode=reference checks=37/37 failed=0 |
| `python tools\ps4\release_gate\verify_p30_release.py --release-dir <stage> --reference-dir analysis\bundle_v2 --full-pkg <pkg> --expected-sha256 c1d9a22a... --expected-bytes 2784952320 --expected-label bundle-uniform720-v2 --expected-bundle-packs 10 --expected-bundle-entries 2681 --expected-bundle-loose 85 --expected-bundle-pack-bytes 2444803422 --expected-bundle-loose-bytes 118386369 --expected-bundle-total-bytes 2563189791 --json-out merged\p30_single_release_a17_merged.json --verbose` | 0 | PASS mode=release checks=160/160 failed=0 errors=0 warnings=0 on hardlinked canonical PKG + committed p93 final metadata |
| `python -m unittest discover -s tests\ps4 -p "test_p30_release_verifier.py" -v` | 0 | 50 tests OK |
| `python tests\assets\test_compile_gameplay_data.py` | 0 | 22 tests OK |
| `PkgTool.Core.exe pkg_validate <canonical pkg>` | 0 | 28 `[OK]` / 0 `[FAIL]` |
| `PkgTool.Core.exe pkg_listentries <canonical pkg>` | 0 | 14 entries |
| `PkgTool.Core.exe pkg_extract <canonical pkg> local_uroot` | 0 | 422 files / 2,762,823,233 B |
| `python tools\ps4\p93\agent17\verify_pkg_payload_agent17.py --uroot ...\local_uroot\uroot --out merged\p93_payload_verify_a17_merged.json` | 0 | `AGENT17_PAYLOAD_PASS: analysis+data=227 movies=85/85 dims={'(1280, 720)': 85} pack_digest_match=True shaders=7/7 eboot=38ff5b9ef7352b13 clean_shader_nul=1 mangled=0 host_tokens={'C:/': 1, 'dgps4-a': 1}` |
| `python tools\ps4\p93\agent17\compare_original_game.py --repo-root . --original-hashes tools\ps4\p93\agent17\original_inputs\original_movie_hashes_a22.txt --uniform720-manifest <uroot>\movies\prepared_movies_manifest.json --boot-config data\config\boot_config.json --out merged\p93_original_compare_a17_merged.json` | 0 | `AGENT17_ORIGINAL_COMPARE_PASS checks=21/21 originals=85 bytes=484012981 uniform720 in=85/85 out=85/85 pack_digest=a670e0887376326a` |
| `python tools\ps4\p93\agent17\verify_app0_runtime_staging.py --source-root . --prepared-movies-manifest <uroot>\movies\prepared_movies_manifest.json --extract-root <uroot> --omit-file-lists --out merged\p93_staging_verify_a17_merged.json --quiet` | 0 | PASS required 349/349, extract files 422 |

### Local canonical PKG re-verification (agent-17, fresh download copy from agent-41 mirror of gofile `mIkbc6ge`)

- Local copy sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
  2,784,952,320 B, md5 `2ff15c6578807a96f54cb398f18ca41a` (exact match to owner pin).
- Embedded ELF `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`,
  eboot `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`;
  1 clean NUL `/app0/assets/shaders`, 0 mangled host shader paths; only benign
  create-fself host tokens `C:/` x1, `dgps4-a` x1.
- 3 boot pins present byte-exact in repo and in extracted PKG:
  - `analysis/gameplay/blueprint_probe.json` 119,926 B `f65d1295...f7754a92f9`
  - `analysis/gameplay/extracted/event_scripts/title.json` 8,457 B `f393fbe3...a03756d`
  - `analysis/video/video_inventory.json` 491,557 B `a706f8b9...86080817`
- uniform720 manifest `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`,
  292,017 B, present identically at `movies/`, `assets/`, `analysis/video/`
  in the PKG (3/3 copies); 85/85 movie payload sizes+sha256 match the manifest,
  all 85 outputs 1280x720, recomputed pack digest
  `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`; 85/85
  inputs match the original shipping movie table (484,012,981 B).
- **In-tree default manifest is still stale:**
  `analysis/video/prepared_movies_manifest.json` 165,744 B sha256
  `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab` (policy
  `action`) instead of uniform720 `370f53cf`. Source manifest
  `analysis/video/extracted_manifest.json` 401,626 B sha256
  `5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b`.
- **Tag provenance gap:** tag `ps4-fake-pkg-v2.1` -> commit
  `35e15deebadc136b9ad76ed51be3d407c6d2afa2` is NOT a descendant of declared
  build source `5ad3c14af19980e608cbaf7f840f82773c52d967` (merge-base
  `a8fc9f2a99a2a44a6eb0f12235395ec40e551abf`); 1,512 paths differ; tag tree
  1,588 files vs declared source tree 2,821 files.

## Files

- `gates/final_verdict_clean_2c594d42.json` + `.txt` — owner-tip clean rerun.
- `gates/release_truth_gate.{json,md,txt}`, `gates/wave5_no_placeholders.{json,txt}`,
  `gates/p30_reference.{json,txt}` — owner-tip independent gate outputs.
- `audit_owner_tip_2c594d42_agent17.json` — structured audit (15 checks, 7 gaps).
- `merged/` — merged-candidate e1035078 gate outputs, local PKG extract logs,
  payload/original/staging verifications, pins JSON, verifier test logs.
- `blocker_closure_p85_15_agent17.json` — P85-B01..B15 status on e1035078
  (6 CLOSED / 7 PARTIAL / 2 OPEN; verdict BLOCKED).
- `analysis/release_gate/p93_agent17_*`, `reports/helpers/p93-agent-17.md`,
  `tools/ps4/p93/agent17/**` — imported from `origin/agent-17/help-p93`
  @ `32aae23a` (P93-04 boot/movie/original-media verification artifacts).
