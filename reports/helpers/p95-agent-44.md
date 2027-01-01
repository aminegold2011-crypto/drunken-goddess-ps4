# p95 — Agent-44 independent release-gate, PKG payload and crash-slice verification

## Summary

**Verdict: BLOCKED (NOT RELEASE_READY).** I independently re-ran the exact release gate on owner tip `2c594d427ecd8ce812937b0572227aa940326d69`: `release_gate.py` exited **2** with `release_ready=False`, `host_checks_passed=False`, **19 blockers across 13 components** (4 PASS, 5 BLOCKED, 4 FAIL), and **0/12 PS4 console gates PASS** (12 PENDING, no console hardware). Only exit 0 `RELEASE_READY` is valid sign-off; this candidate cannot be signed off.

The refreshed evidence bundle at `analysis/release_gate/final/` is internally consistent with its manifest (44/44 byte sizes and SHA-256 hashes match) and reproducible: the gate run produced the exact same 19 blockers as committed `components.json`. The four previously failing green fields improved to PASS (`no_placeholder`, `device_evaluator_machinery`, `signoff_truth`, `release_pipeline`), but host-build tests, published final artifacts, original-vs-port parity, p28/p29/p30/p31/p34 and docs claims remain unresolved.

**Review defect found in owner tip:** committed `analysis/release_gate/final_verdict.json` is still the stale p85 verdict (`sha256 8f615b4d...`, generated `2026-12-30T15:41:38Z`, tree `df88f5dd`, 15 blockers), not a refreshed verdict. `reports/tasks/p95.md` says it was refreshed and says gate results are appended below, but the committed report ends at Handoff and no refreshed verdict file is committed there. The actual gate-run verdict on `2c594d42` exists only as an untracked root worktree output (`final_verdict.json`, `sha256 76f22ef5...`, 49,817 B, generated `2027-01-01T02:03:00Z`, 19 blockers), which I preserved as evidence.

**Crash root cause (confirmed on host payload, console verification PENDING):** the fresh official download of the user's interim TEST package (`https://gofile.io/d/izfkEH6A`, `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`, 2,783,248,384 B, `sha256 6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`) is structurally a valid PKG (PkgTool 28 OK / 0 FAIL) but its payload omits all three boot prerequisites (`analysis/gameplay/blueprint_probe.json`, `analysis/gameplay/extracted/event_scripts/title.json`, `analysis/video/video_inventory.json`), carries stale 165,744 B `1df0c144...` movie manifests, and its `eboot.bin` embeds a mangled shader root `C:/Program Files/Git/app0/assets/shaders`. Running the freshly built `dg_boot_slice_cli` against the extracted interim payload fails at tick 1 with `AssetMissing: missing asset: Boot.umap` (`trace 8aa089cfd8f274bd`, assets 0/12). Removing only `blueprint_probe.json` from the canonical payload reproduces the identical error/trace.

The fresh canonical package (`https://gofile.io/d/mIkbc6ge`, 2,784,952,320 B, `sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`) contains the pins, uniform720 manifests and correct `/app0/assets/shaders`; the same boot slice reaches the title in 2,482 ticks (`ok=true`, `reached_title=true`, trace `f476557f2ade1144`, 12/12 assets, logo played) and negative controls fail on each boot pin as expected. That proves the boot-payload failure mode is fixed in the canonical payload on host, **not** that a final v2.1 package is released or console-verified: no final v2.1 PKG is published/verified, canonical `eboot.bin` still reports `OPENH264=OFF`/no `WelsCreateDecoder`, and all PS4 console gates remain PENDING.

## Findings

### 1. Release gate and bundle integrity

- Gate command on detached worktree at `2c594d42`: `python tools/ps4/release_gate/release_gate.py --evidence-dir analysis/release_gate/final --json-out final_verdict.json` -> **rc 2 BLOCKED**; `release_ready=False`, `host_checks_passed=False`; console gates 0/12 PASS, 12 PENDING, 0 FAIL; evidence integrity PASS (44 files, anchored).
- `analysis/release_gate/final/evidence_manifest.json` (schema `dgps4.p85.evidence-manifest.v1`, generated `2027-01-01T01:17:33Z`) lists 44 files; **44/44 sizes and SHA-256 hashes verified**, 0 missing, 0 mismatches. Only extras not in the manifest are `components.json` and `evidence_manifest.json` themselves.
- `components.json` is 50,792 B, `sha256 4fda8ec01d2bcc67fb05ee389cc424e3697c50c413671c05198f917caacef120`, generated `2027-01-01T01:17:33Z`; its recorded candidate tree is `4bf6eace09bed2e67c4a5e47717a58f98bb63a49` (branch `agent-2/p95`), and commit `2c594d42` changes only files under `analysis/release_gate/`. Recomputed gate blockers equal committed blockers exactly (**19 = 19**, identical component IDs and text).
- Refresh provenance matches: `refresh_run_agent4.json` records tool `tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py` `sha256 8be7ca93...`, equal to the tool in the tree; argv included `--tree-label p95-owner-4bf6eace --p31-full-tests`.
- Current 19 blockers by component: `host_build_tests` FAIL 2; `release_artifacts` BLOCKED 2; `parity_original` BLOCKED 2; `p28_runtime` BLOCKED 1; `p29_device_markers` FAIL 1; `p30_release` BLOCKED 3; `p31_hardware_attempt` FAIL 1; `p34_performance` FAIL 1; `docs_claims` BLOCKED 6. PASS with zero blockers: `evidence_integrity`, `no_placeholder`, `device_evaluator_machinery`, `signoff_truth`, `release_pipeline`.

### 2. Stale committed verdict and report claim mismatch

- `analysis/release_gate/final_verdict.json` on `2c594d42` is 25,856 B, `sha256 8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`, schema `dgps4.p85.release-gate-verdict.v1`, generated `2026-12-30T15:41:38Z`, tree `df88f5dd` (`agent-2/p85`), **15 blockers**. It is byte-identical to the stale p85 snapshot, not a 19-blocker p95 gate run.
- `reports/tasks/p95.md` claims `analysis/release_gate/final_verdict.json` was refreshed from the exact release gate run and gate results were appended below; neither is true of the committed file (the report ends at `## Handoff / Next steps`). The owner's conclusion `BLOCKED` is truthful, but the committed verdict artifact is stale and the report must be corrected/superseded when the final gate is rerun.

### 3. Exact commands other than release_gate

- `python tools/ci/release_truth_gate.py --with-device-selftest` -> **rc 3 PENDING**: 12 gates documented PENDING, 0 verified PASS, truthful not release-signed-off (exit 3 is the truthful pending result, not a PASS).
- `python tools/ps4/release_gate/verify_p30_release.py --reference-dir analysis/bundle_v2` -> **rc 0 PASS** `mode=reference checks=37/37 failed=0 errors=0 warnings=0`. This is reference metadata only, not verification of a published final-runtime PKG.
- `python tools/ci/check_wave5_no_placeholders.py --strict` -> **rc 0 PASS**, `blockers=0 warnings=0 findings=0 rules_triggered=0/10 files_scanned=292 strict=True`.
- Fresh host Release build: `scripts/build_host.ps1 -Config Release -CxxStandard 20 -Generator Ninja -BuildDir C:\dgps4-a44\work\p95_a44_build` with CMake 3.31.6, Ninja 1.13.2, g++ 14.2.0 (MinGW) -> **build rc 0, 658 steps; CTest rc 0, 198/198 passed, 0 failed, 77.13 s**. `dg_boot_slice_cli.exe` built (`sha256 c07623cd...`).
- Independent Python suites on `2c594d42`: `test_p34_*.py` **46/47, rc 1**; failing test `test_source_hash_matches_current_source`: committed `80db1c7bc15528ef19d9bf92589a203bfac5efa41ade6d5348c01f057fb839cc` != current `7179a4b9bd1e7d489be555674b4c7bc6b2637055c674e2eb241871bbc5c929e8`. `test_live_release_verifier_agent51.py` 17/17 rc 0; `test_verify_bundle_release_agent56.py` 11/11 rc 0.
- Committed owner `validate_repo_quick.json`: 45 total, 27 PASS, 8 FAIL, 10 SKIP, 601.327 s. Gate turns 6 unexpected failures into blockers: `json-files`, `asset-pipeline-gate`, `asset-pipeline-unittest`, `ui-recovery-validate`, `parity-harness-tests`, `placeholder-gate` (the two `repo-hygiene-*` failures are not counted as unexpected). I did not re-run the 10-minute `validate_repo` suite; I independently reproduced the p34 failure and standalone strict placeholder PASS.

### 4. Fresh PKG download, PkgTool extraction and payload audit

- PkgTool version 0.2.231.0 (LibOrbisPkg 0.2.231.0).
- **Canonical** fresh gofile download (`mIkbc6ge`): `sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, 2,784,952,320 B, md5 `2ff15c6578807a96f54cb398f18ca41a`, magic `7f434e54`; download helper 18/18 PASS. PkgTool `pkg_validate` **rc0, 28 OK / 0 FAIL**; `pkg_listentries` rc0, 14 entries; `pkg_extract` rc0 -> **422 files, 2,762,823,233 B**.
- **Interim TEST** fresh gofile download (`izfkEH6A`): downloaded name `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`, **2,783,248,384 B**, **`sha256 6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`**, md5 `b969116a7c79717b5c768f4bb501d628` (matches user crash artifact). The peer fetch helper returned rc1 with 5 expected "not interim/final label" checks failing, not download corruption. PkgTool `pkg_validate` **rc0, 28 OK / 0 FAIL**; `pkg_extract` rc0 -> **419 files, 2,761,293,162 B**.
- Canonical extracted payload contains exactly the three expected boot pins with matching hashes: `blueprint_probe.json` 119,926 B `f65d1295...`; `title.json` 8,457 B `f393fbe3...`; `video_inventory.json` 491,557 B `a706f8b9...`. Interim extracted payload has **none of the three**.
- All three canonical prepared-movie manifest copies (`analysis/video/`, `assets/`, `movies/`) are 292,017 B `sha256 370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`; all three interim copies are 165,744 B stale `sha256 1df0c144...`. The candidate source tree at `2c594d42` also still tracks the stale 165,744 B `analysis/video/prepared_movies_manifest.json` (`1df0c144...`), distinct from the packaged uniform720 manifest.
- Canonical payload has 7 shaders under `assets/shaders/` (each contains NUL, none contains `Program Files`). Canonical `eboot.bin` (6,904,240 B, `sha256 38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`, SELF magic `4f153d1d`) embeds `/app0/assets/shaders` NUL-terminated at `0x5452f5`; 0 `Program Files`, 0 `C:/Program Files/Git`. Interim `eboot.bin` (6,372,928 B, `sha256 7922a2a2d695c710905ce5bf7639705bba3fbe6f680b4c6b3022d599732f716f`) embeds **`C:/Program Files/Git/app0/assets/shaders`** at `0x4d7e8e`.
- Both eboots contain the `DG_VIDEO_ENABLE_OPENH264=OFF` diagnostic string and 0 `WelsCreateDecoder`; canonical therefore still lacks the OpenH264 software-decode path. No standalone ELF exists in the extracted uroot; the ELF is embedded inside the SELF `eboot.bin`.

### 5. Boot-slice differential (crash root cause)

Command: `verify_p95_agent44.py boot --cli <fresh dg_boot_slice_cli.exe> --canon-root <canon_uroot> --interim-root <interim_uroot> --scratch <scratch>`. All hardware-free host simulation on the freshly built binary; PS4 console run remains PENDING.

| Case | rc | ok | reached_title | ticks | trace hash | error | assets |
|---|---:|---|---|---:|---|---|---|
| canonical full payload | 0 | true | true | 2482 | `f476557f2ade1144` | none | 12/12 |
| canonical minus all 3 boot pins | 1 | false | false | 1 | `8aa089cfd8f274bd` | `AssetMissing: missing asset: Boot.umap` | 0/12 |
| canonical minus `blueprint_probe.json` | 1 | false | false | 1 | `8aa089cfd8f274bd` | `AssetMissing: missing asset: Boot.umap` | 0/12 |
| canonical minus `title.json` | 1 | false | false | 1 | `7a16c07247bdba74` | `AssetMissing: missing asset: CS_Title_NewGame` | 0/12 |
| canonical minus `video_inventory.json` | 1 | false | false | 48 | `66195b6d09e85c03` | `MediaPlaybackFailed: logo Movie/Logo/T_PRERENDER_OP_EN.mp4 ... cannot open video_inventory.json` | 12/12 |
| **interim `6c411665` full payload** | **1** | **false** | **false** | **1** | **`8aa089cfd8f274bd`** | **`AssetMissing: missing asset: Boot.umap`** | **0/12** |

Canonical full run entered `boot_checks,loading,boot_notice,boot_logo,language_select,title`; logo `Movie/Logo/T_PRERENDER_OP_EN.mp4` played/finished (duration 40.541667 s); error empty. All three pins were restored after negative controls (0 `.a44_moved` files left). This reproduces the interim boot failure from missing boot pins and independently proves all three canonical pins are load-bearing.

### 6. Comparison against original UE5 game cache

Compared extracted payload/manifest/evidence against `C:\dgps4-cache\original` (no original binaries copied into git):

- Original `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`: 151,393,064 B, `sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` (pin match).
- Original `Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak`: 592,471,391 B, `sha256 5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb` (matches `video_inventory.json` source anchor).
- Re-hashed all 85 original movie payloads at inventory offsets: **85/85 SHA-256 and byte counts match**, total **484,012,981 B** = inventory total.
- Canonical packaged `video_inventory.json` lists 85 movies with that same pak hash/size; canonical `prepared_movies_manifest.json` records 85/85 transcode outputs matching input hashes/sizes, **85/85 packaged output files match manifest SHA-256/size**, total output 118,386,369 B, all 85 marked 1280x720 High@L4.0, and the recomputed pack digest equals `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa` (`0` input mismatches vs inventory).
- Canonical `blueprint_probe.json` is derived from the original pak directory (`paks_dir C:\dgps4-cache\original\...`, 4,201 packages scanned, 4,201 OK, 0 failed, 275 entries, 272 under `/Game/`). Canonical `title.json` has 4 `CBS_ScriptAsset` entries: `CS_Title_Continue`, `CS_Title_Exit`, `CS_Title_NewGame`, `CS_Title_Settings`.
- Parity against original reference remains unmet on the candidate: `analysis/parity/p89_port_vs_original.json` verdict `ORIGINAL_PARITY_GAP`; 2 port replays (60 records each) vs 3 original goldens; exact-profile diffs 0/6, runtime-profile diffs 0/6, semantic matches 0/6, port screenshots 0 vs original 66; missing port screens `bar_round, cutscene, load, menu, pause, result, search, settings`.

### 7. Prior p85 15-blocker closure audit (statuses on `2c594d42`)

| # | p85 blocker (short) | Status on candidate | Evidence |
|---:|---|---|---|
| 1 | Published PKG v2 embeds p21 GNM-ON ELF `796913c1`, no p29/p28 runtime | **OPEN** | gate `release_artifacts`: no published final-runtime v2.1 PKG independently verified |
| 2 | 0/12 console gates PASS | **OPEN** | 0/12 PASS, all 12 PENDING; no hardware |
| 3 | 0 original goldens / 0 real screenshot pairs; only synthetic pass | **OPEN** | p89 `ORIGINAL_PARITY_GAP`; 0/6 diffs, 0 port screenshots |
| 4 | p14 parity tool not merged; original cache absent on host | **CLOSED as stated** | parity tool/manifest present; original cache available here; `host_smoke_ok=false` remains under #3 |
| 5 | 85 wave-5 placeholder findings | **CLOSED** | strict checker rc0, 0 findings / 0 rules / 292 files |
| 6 | p28 branch WIP with no `reports/tasks/p28.md` | **CLOSED** | `reports/tasks/p28.md` present |
| 7 | `ps4_entry.cpp` lacks RuntimeEngine/real-flow; entry audit 2/10 | **IMPROVED / PARTIAL** | `RuntimeEngine` + telemetry wired; runtime tests present; p28 component still BLOCKED on missing `console-commands-check`/`simulate-fatal` tokens and absent `tools/ps4/p28/agent16/entry_audit.py` |
| 8 | p28 modules absent from candidate tree | **CLOSED** | `runtime_engine.*`, `bcs_runtime.*`, scene3d, `bcs_save.*` present |
| 9 | no runtime_engine.* / runtime_entry_v2.md; agent-9 host test absent | **CLOSED for source/docs** | both files + `tests/ps4_app/test_runtime_{engine,real_flow}.cpp` present (`docs/ps4/runtime_entry_v2.md` 14,105 B) |
| 10 | v2.1 repack with final p29+p28 runtime required | **OPEN** | no published v2.1 final-runtime artifact verified |
| 11 | agent-4/p30 `75e5882` unmerged | **OPEN** | `git merge-base --is-ancestor 75e5882 2c594d42` false |
| 12 | 0/12 console gates PASS (docs) | **OPEN** | 12 PENDING, 0 PASS |
| 13 | canonical docs/register reconciliation branch-local vs main | **OPEN** | `tip_is_ancestor_of_main=false`; not merged to `origin/main` |
| 14 | 66-item dispositions (37 partial, 7 open, etc.) | **OPEN** | gate `docs_claims` still cites `analysis/release_gaps.json`: 66 items, 11 partial subsystems |
| 15 | parity vs original and no-placeholder criteria unmet | **PARTIAL** | no-placeholder now PASS; original parity still fails (0/6, 0 screenshots) |

Tally: 6 closed (or closed for stated condition), 1 improved/partial + 1 partial, 7 open. Therefore no sign-off.

Additional doc-audit finding: `doc_claim_audit_agent8.py` computes `wave5_deliverables_merged_on_tree` as `p_task_reports_on_tree > 0 AND RELEASE_NOTES.md tracked`. `RELEASE_NOTES.md` is absent on the candidate, and 53 `p*.md` reports are present (including p85-p92, p94, p95; `reports/tasks/p93.md` absent). The blocker text saying "no p*.md wave-5 reports, docs/ps4/runtime_entry_v2.md ... are present" is overbroad/inaccurate; the real failure is missing `RELEASE_NOTES.md` and unmerged tree, and the blocker itself remains valid.

### 8. Lineage and release honesty

- Owner tip `2c594d42` is not an ancestor of `origin/main`; p30 commit `75e5882` and p16 commit `7fbce423` are not ancestors of the tip.
- Tag `ps4-fake-pkg-v2.1` resolves to `35e15deebadc136b9ad76ed51be3d407c6d2afa2` (1,588 tree files vs candidate 2,837) and does **not** contain declared source `5ad3c14a` (merge base `a8fc9f2a`).
- Canonical package still reports `OPENH264=OFF`, lacks a published final-runtime v2.1 package, and has no console verification. Final package delivery/crash closure on PS4 is therefore **not verified**.

## Changes

Added on `agent-44/help-p95` (based on main `71fa26fe`), nothing committed to main and no owner code edited:

- `tools/ps4/p95/agent44/verify_p95_agent44.py` (24,142 B, `sha256 d1e0a52e...`): deterministic verifier with `bundle`, `payload`, and `boot` subcommands for manifest/gate consistency, stale verdict detection, PKG payload/original-cache audit, and boot-slice positive/negative/interim differential.
- `reports/evidence/p95/agent44/` (small derived evidence only): `bundle_audit.json`, `payload_audit.json`, `boot_slice_differential.json`, `host_build_a44.json`, `final_verdict_gate_run.json`, `release_gate_exact.txt`, `truth_gate.txt`, `p30_reference.{txt,json}`, `placeholders_strict.txt`, `canon_pkg_download.json`, `canon_pkg_validate.txt`, `canon_pkg_listentries.txt`, `canon_pkg_extract.txt`, `interim_pkg_download.json`, `interim_pkg_validate.txt`, `interim_pkg_extract.txt`, `p34_python_tests_a44.txt`, `agent51_python_tests_a44.txt`, `agent56_python_tests_a44.txt`, `pkgtool_version.txt`.
- This helper report.

No original game binaries, PKG files, media, secrets or tokens are added. Evidence contains only hashes, counts and command outputs.

## Verification

- Exact gate command reproduced rc 2 BLOCKED, 19 blockers, console 0/12 PASS; committed bundle manifest 44/44 verified; committed `components.json` blockers == gate-run blockers (19/19).
- Stale `analysis/release_gate/final_verdict.json` detected by hash `8f615b4d...` vs gate output `76f22ef5...`.
- `release_truth_gate.py --with-device-selftest` rc 3 PENDING 12/12; `verify_p30_release.py --reference-dir analysis/bundle_v2` rc 0 37/37 PASS; `check_wave5_no_placeholders.py --strict` rc 0 PASS 0/292.
- Fresh Release build + CTest: rc 0, 658 steps, **198/198 tests passed**. Independent Python suites: p34 46/47 (known stale source-hash pin), agent51 17/17, agent56 11/11.
- Fresh official downloads: canonical `c1d9a22a...` 2,784,952,320 B and interim `6c411665...` 2,783,248,384 B sha256 matched user report; both PkgTool 28/0; extractions 422 files/2,762,823,233 B and 419 files/2,761,293,162 B.
- Boot differential: canonical full rc 0 title 2482 ticks `f476557f2ade1144` 12/12 assets; 3 pins removed rc 1 `AssetMissing: Boot.umap` `8aa089cfd8f274bd`; interim full rc 1 same trace/error; all three boot pins individually tested.
- Original cache comparison: original exe/pak hashes exact; 85/85 movie payload hashes at inventory offsets; canonical 85/85 packaged outputs vs uniform720 manifest; 85/85 1280x720 High@L4.0; pack digest `a670e088...` recomputed match.
- Truthful verdict recorded as **BLOCKED**; console gates are PENDING and not claimed PASS.

## Handoff / Next steps

1. Correct the p95 owner report/artifact mismatch: commit the real gate-run `analysis/release_gate/final_verdict.json` (19 blockers at `2c594d42` or newer) or stop claiming it is refreshed; remove the promise of an appended gate-results section that is not present.
2. Publish and verify a final v2.1 PKG built from the final evidenced tip (with corrected boot pins, uniform720 manifests, `/app0/assets/shaders`, and an explicit OpenH264 decode decision) and record its hash/provenance; canonical `c1d9a22a` boot-fixes the interim crash on host but still has `OPENH264=OFF` and is not a verified final release.
3. Run the 12 PS4 console gates on real hardware (including boot/crash re-test of the interim failure and final PKG); until then console remains 0/12 PENDING and no `RELEASE_READY` signoff is possible.
4. Close remaining host blockers: p34 source-hash pin, `validate_repo --quick` 6 unexpected failures, p28 entry console-command support (and agent16 entry auditor), p29 5/1 FAIL, p30 final artifact, p31 300 s timeout, original-vs-port parity (0/6, 0 screenshots), `RELEASE_NOTES.md`, p93 report, merge-to-main lineage, and docs/gap-register reconciliation.
5. Re-run `release_gate.py --evidence-dir analysis/release_gate/final --json-out final_verdict.json`, `release_truth_gate.py --with-device-selftest`, `verify_p30_release.py`, strict placeholder gate, and CTest on the final tree; only exit 0 with all console gates evidenced PASS is sign-off.
