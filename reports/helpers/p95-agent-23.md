# p95 — Final release-gate rerun & truthful signoff refresh (helper agent-23)

## Summary

Independent helper verification for p95 (owner agent-2, candidate tip `393df311c31d61910f020ac22d059e5ecaea4d24`, origin/main `71fa26fe62f4ff2fd6e7493c4dd74038e96b9e97`). I re-ran the exact five release-gate commands on a clean detached worktree at `393df311`, re-ran the same commands on the `ps4-fake-pkg-v2.1` release tree (`35e15deebadc136b9ad76ed51be3d407c6d2afa2`), did a clean host build + CTest and asset unittest on `393df311`, audited tag provenance against its declared `source_commit 5ad3c14af19980e608cbaf7f840f82773c52d967`, re-evaluated all 15 p85 blockers, re-ran the interim-PKG crash-chain boot-slice matrix + ELF token scan, and re-ran the byte compare of the final-shape payload against the original Windows game.

**Truthful verdict: BLOCKED (host-side), console PENDING — not RELEASE_READY, not release-signed-off.**

- Exact `release_gate.py` on `393df311`: **rc 2, BLOCKED**, `release_ready=false`, **15 blockers**, 12/12 console gates PENDING (0 PASS / 0 FAIL), 14 components (8 PASS / 5 BLOCKED / 1 FAIL).
- Exact `release_truth_gate.py` on `393df311`: **rc 3, pending**, `release_ready=false`, `release_signed_off=false`, 12 PENDING / 0 PASS / 0 FAIL, 0 truth errors.
- `verify_p30_release.py --reference-dir analysis/bundle_v2`: **rc 0, PASS 37/37**. `--release-dir reports/evidence/p93/release_metadata` on `393df311`: **rc 1, FAIL 35/45** (candidate still carries old split-release metadata `50899a05…`, not v2.1). Same command on tag `35e15dee`: **92/99**, failing only the uncommitted `.pkg` presence/hash/magic and derived sums/report cross-checks.
- `check_wave5_no_placeholders.py --strict` live on `393df311`: **rc 0, PASS**, 0 blockers / 0 warnings / 0 findings, 292 files scanned, 0/10 rules triggered.
- Clean host build on `393df311`: **rc 1**, CTest **197/198** — `#95 dg_bar_runtime_tests` fails on a stale `censusSha256` pin. `test_compile_gameplay_data.py`: **18/22** (4 stale hash pins).
- **Why the gate still reports stale blockers:** `393df311:analysis/release_gate/final/components.json` (26,192 B, sha256 `274edaa3a974108b4792cd674be97f60e43a30e5d452bde04a0be6e1f831f937`, `generated_utc 2026-12-30T15:41:38Z`) is **byte-identical to the p85 baseline snapshot**. `release_gate.py` reads that committed evidence directory rather than re-evaluating the live tree, so its 15 blockers (p21 ELF `796913c1`, p28 WIP, 85 placeholder findings, 0 original golden traces, "p30 unmerged into main 4d32e97") describe the p85 snapshot, not live `393df311`.
- **Tag `ps4-fake-pkg-v2.1` provenance has 8 defects** (10/18 checks OK): the tag tree is *not* the declared `source_commit 5ad3c14a` (1,512 changed paths vs the merge-base `a8fc9f2a`; 294 `src/` paths changed including 163 deletions), lacks the gate tools/evidence, and its in-tree `prepared_movies_manifest.json` is stale (`1df0c144…`, 165,744 B) vs the canonical embedded `370f53cf…` (292,017 B). Details in Findings.
- **Crash-fix closure:** interim TEST PKG `6c411665…` crash shape is reproduced host-side (missing 3 `/app0` boot pins → `AssetMissing: missing asset: Boot.umap`, exit 1, trace `8aa089cfd8f274bd`; interim ELF `be81fbd2` has an MSYS-mangled `C:/Program Files/Git/app0/assets/shaders` token). The final-shape payload reaches title host-side (exit 0, 2,482 ticks, 12/12 assets, trace `f476557f2ade1144`) and canonical ELF `a1b86d9f` is clean (NUL `/app0/assets/shaders`). **Physical PS4 console boot of the final package remains unverified/PENDING** — no console evidence exists on this host.
- **Original-game compare:** original exe/pak/ucas/utoc hashes and boot anchors match pins; 85/85 original pak movie byte ranges match the uniform720 manifest inputs (484,012,981 B read); 170/170 shipped movie copies match manifest outputs (236,772,738 B checked, 0 mismatches).
- No big-team split row was assigned to a23 for p95 (a23's split row was P93-06 on p93, completed earlier). I self-selected a non-duplicating slice (independent clean-tree gate rerun, tag provenance, 15-blocker closure, crash closure + original compare) and left owner/helper merge and test-pin fixes to the assigned agents.

## Findings

### 1. Exact gate rerun on candidate `393df311` (clean worktree `work\wt-a23-p95`, dirty before/after = 0)

| step | command (cwd = clean worktree) | rc | result |
| --- | --- | ---: | --- |
| release_gate | `python tools/ps4/release_gate/release_gate.py --root . --evidence-dir analysis/release_gate/final --json-out …\final_verdict.json --tree-label p95_393df311_a23` | 2 | BLOCKED; 15 blockers; 12 console PENDING; 8 PASS / 5 BLOCKED / 1 FAIL components |
| release_truth_gate | `python tools/ci/release_truth_gate.py --root . --with-device-selftest --json --out …\truth_gate.json` | 3 | pending; 12 PENDING; 0 truth errors; `release_signed_off=false` |
| verify_p30_reference | `python tools/ps4/release_gate/verify_p30_release.py --reference-dir analysis/bundle_v2 --json --json-out …\p30_reference.json` | 0 | PASS 37/37 (`bundle-uniform720-v2`, 2,681 entries, 10 packs, 85 loose) |
| verify_p30_artifact | `python tools/ps4/release_gate/verify_p30_release.py --release-dir reports/evidence/p93/release_metadata --json --json-out …\p30_artifact.json` | 1 | FAIL 35/45; candidate metadata is the old split `50899a05…` (2 parts, 2,578,644,992 B full), `package-report.json` missing |
| no_placeholders_strict | `python tools/ci/check_wave5_no_placeholders.py --root . --strict --json-out …\wave5_no_placeholders.json` | 0 | PASS; strict=true; 0 findings; 292 files scanned |

Component statuses from `final_verdict.json`: PASS `evidence_integrity`, `host_build_tests`, `device_evaluator_machinery`, `signoff_truth`, `release_pipeline`, `p29_device_markers`, `p31_hardware_attempt`, `p34_performance`; BLOCKED `release_artifacts(2)`, `parity_original(2)`, `p28_runtime(4)`, `p30_release(2)`, `docs_claims(4)`; FAIL `no_placeholder(1)`.

The rerun outputs confirm the gate evaluates the **committed evidence snapshot** (`analysis/release_gate/final/components.json` sha `274edaa3…` = p85 baseline, generated `2026-12-30T15:41:38Z`), not the live tree. Live `393df311` already contains `reports/tasks/p28.md`, `docs/ps4/runtime_entry_v2.md`, `src/ps4_app/runtime_engine.{cpp,h}`, `src/ps4_app/ps4_entry.cpp` includes `runtime_engine.h` and references `RuntimeEngine`, `tools/parity/goldens.py` + original capture goldens, and passes the strict placeholder scan. Re-running the gate on `393df311` without first refreshing `analysis/release_gate/final` will always reproduce the p85 snapshot blockers.

### 2. Tag `ps4-fake-pkg-v2.1` (`35e15dee`, commit object, not annotated tag) — provenance defects

`tools/ps4/p95/agent23/audit_v21_tag_provenance_agent23.py` → 10/18 OK, 8 failed checks, verdict `PROVENANCE_DEFECTS`:

- `provenance.declared_source_is_ancestor_of_tag`: `5ad3c14a` is **not** an ancestor of `35e15dee` (merge-base `a8fc9f2a99a2a44a6eb0f12235395ec40e551abf`, 2026-12-30 18:39:05 UTC). `5ad3c14a` *is* an ancestor of candidate `393df311`; tag is not an ancestor of `393df311`.
- `tree.tag_equals_declared_source`: 1,512 paths differ (A22 / D1,255 / M235; +19,824 / −1,795,203): `src` 294 (A3/D163/M128), `tools` 272, `reports` 235, `analysis` 398, `tests` 196, `docs` 85. Tag deletes `reports/tasks/p02.md` … `p92.md` and adds `p93.md`.
- `tree.tag_contains_declared_slices`: missing from tag but present in `5ad3c14a`: `src/gameplay/fam_skill_runtime.cpp`, `fam_skill_runtime_data.inc`, `native_script_effects.cpp`, `game_menu_flow.cpp`, `src/ps4_app/runtime_engine.cpp`, `src/boot_harness/boot_harness.cpp`, `src/playthrough/playthrough.cpp`, `src/event_runtime/src/trace_harness.cpp`, `reports/tasks/p28.md`, `p85.md`, `p87.md`, `p88.md`, `p90.md`, `p91.md`, `p92.md`.
- `tag.gate_tools_present`: tag tree lacks `tools/ps4/release_gate/release_gate.py`, `verify_p29.py`, `tools/ci/release_truth_gate.py`, `tools/ci/check_wave5_no_placeholders.py`, and `analysis/release_gate/final/{components.json,evidence_manifest.json,final_verdict.json}`. Running the exact gate commands in a clean tag worktree fails rc 2 with Python file-not-found; only `verify_p30_release.py --reference-dir` runs (PASS 37/37) and `--release-dir reports/evidence/p93/release_metadata` returns FAIL 7/99 (92 pass).
- `tree.prepared_manifest_matches_embedded`: `analysis/video/prepared_movies_manifest.json` on `5ad3c14a`, tag and `393df311` is the same stale 165,744 B file `1df0c14414401366c59c44a4c5a43f14fa69e60f9571e…`; the canonical v2.1 PKG embeds `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` (292,017 B, uniform720, 85 videos, 1280×720, output 118,386,369 B) at 6 staging entries (`assets/…`, `analysis/video/…`, `movies/…` under both `extras` and `files` groups). The tag's `package-report.json` (sha `acecfb6f…`) lists 3+ of these `370f53cf` paths, while 421 staging source paths point at `C:\dgps4-a30\…`.
- `tag.build_info_pkg_report_sha_key_truthful`: `build-info.txt` (sha `2f973fc0…`) sets `pkg_report_sha256 = c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, which is the **PKG sha256**, not the actual package-report sha256 `acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51`.
- `tag.reproduce_defaults_self_contained`: `reproduce.sh` (sha `7f539d3a…`) has 636 `dgps4-a30` occurrences; defaults `PS4_SHADER_DIR=C:/dgps4-a30/work/p93_a48/shaders`, `PS4_PREPARED_MOVIES_MANIFEST=C:/dgps4-a30/work/p93/final_inputs/prepared_movies_manifest.uniform720.agent12-370f53cf.json`, `PS4_BUNDLE_DIR` required from env; `build-info.txt` records external keys `toolchain_root`, `bundle_dir`, `shader_dir`, `prepared_movies_manifest`, `extra_file_list`, `bundle_manifest_validator` under `/c/dgps4-a30/…`.
- `tag.p93_report_claims_source_5ad3c14a`: `reports/tasks/p93.md` (15,995 B, sha `81b0ab33610e1fd1d8ee0a7193a5e1153fc4339a0ce7375af6d999371efc82be`) claims a clean git-archive rebuild of `5ad3c14a`, which the tag tree does not contain.

Passed provenance checks confirm the **tag metadata is internally self-consistent**: `final_delivery.json` pins PKG `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` (2,784,952,320 B), ELF `a1b86d9f…` (8,561,560 B), eboot `38ff5b9e…`, manifest `370f53cf…` (292,017 B), `source_commit 5ad3c14a`, `extra_file_count` 321, `split_release` 0, package-report `acecfb6f…`, build-info `2f973fc0…`, `reproduce.sh` `7f539d3a…`, release-manifest `73240031…`.

Canonical artifact delivery evidence on the tag records fresh-download verification by peers: `reports/evidence/p93/agent59/a59_freshdl_official.json` (`DELIVERY_DOWNLOAD_PASS`, gofile page `https://gofile.io/d/mIkbc6ge`, 64/64 checks) and `reports/evidence/p93/live_release_verification_v21.json` (`PASS`, 64/64, sha `c1d9a22a…`, 2,784,952,320 B). **Agent-23 did not freshly download `c1d9a22a` from gofile on this host** (earlier attempt timed out with `WinError 10060`); this report relies on peer fresh-download records plus local content pins only.

### 3. 15-blocker closure re-evaluation (`tools/ps4/p95/agent23/blocker_closure_audit_agent23.py`)

Against the p85 baseline (`analysis/release_gate/p95_agent4/baseline/p95_blocker_closure.json`, 0 closed / 15 remaining) on live `393df311` + tag + fresh outputs: **5 CLOSED (live tree), 6 PARTIAL, 4 OPEN**; overall **PRIOR_BLOCKERS_REMAIN**, consistent with the BLOCKED gate.

| id | component | status | basis (key evidence) |
| --- | --- | --- | --- |
| B01 | release_artifacts | PARTIAL | v2.1 canonical PKG pins exist only on tag `35e15dee`; `393df311` has 0 refs to `c1d9a22a`, still old split metadata (`50899a05…`, FAIL 35/45), committed gate evidence is the p85 snapshot, tag provenance has 8 defects. |
| B02 | release_artifacts | OPEN | 0/12 console hardware gates PASS (12 PENDING, no PS4 run; truth gate rc 3). |
| B03 | parity_original | PARTIAL | Live tree has 3 original WARP capture goldens (`p02.full_flow`, `p49.boot_title`, `p49.late_flow`) + original capture files, but 0 committed real original-vs-port screenshot-pair PASS results; committed gate snapshot still says 0 original golden traces. |
| B04 | parity_original | CLOSED | Live tree has `tools/parity/goldens.py`, `goldens/manifest.json`, `tests/parity/test_import_original_capture.py`, `reports/tasks/p14.md`; original cache exists on this host with verified pins. (Parity outcome remains PARTIAL under B03/B15.) |
| B05 | no_placeholder | CLOSED | Live strict scan PASS 0 findings / 292 files (rules 10, triggered 0); committed snapshot still holds the p85 85 findings. |
| B06 | p28_runtime | CLOSED | `reports/tasks/p28.md` present on `393df311`; committed gate snapshot still lists it missing. |
| B07 | p28_runtime | PARTIAL | `ps4_entry.cpp` wires `RuntimeEngine` (`runtime_engine.h`, `RuntimeEngine` refs); 4/4 PS4 runtime flow CTest suites pass; refreshed 10/10 entry-audit evidence not committed (gate still p85 2/10). |
| B08 | p28_runtime | CLOSED | `runtime_state_telemetry.*`, `bcs_runtime.cpp`, `bcs_save.cpp`, `scene3d.h`, `gnm_scene3d.cpp` present; related CTest suites pass (`dg_ps4_state_telemetry_tests`, `dg_save_bcs_tests`, `dg_save_bcs_tests_ps4sim`, `dg_ps4_runtime_engine_tests`). |
| B09 | p28_runtime | CLOSED | `runtime_engine.*`, `docs/ps4/runtime_entry_v2.md` and real-flow tests present and pass (`dg_ps4_entry_real_flow_tests`, `dg_ps4_runtime_entry_flow_tests`, `dg_ps4_runtime_real_flow_tests`, `dg_playthrough_tests`, `dg_playthrough_cli`). Console PENDING. |
| B10 | p30_release | PARTIAL | v2.1 repack exists as canonical `c1d9a22a` on tag (ELF `a1b86d9f`, 321 extras, uniform720) but is not in `393df311`, tag provenance defective, no console proof. |
| B11 | p30_release | OPEN | `agent-4/p30 @ 75e5882` is not an ancestor of `origin/main` `71fa26fe` or `393df311`. |
| B12 | docs_claims | OPEN | 0/12 console gates PASS; 12 PENDING, no PS4 evidence (truth gate rc 3). |
| B13 | docs_claims | PARTIAL | Reconciliation files exist on `393df311` but are absent from `origin/main` `71fa26fe`; candidate signoff docs still describe p85 snapshot (p28 WIP, v2.1 pending) and origin/main signoff predates p95. |
| B14 | docs_claims | OPEN | Dispositions unchanged: 9 `resolved_on_branch`, 37 `partially_addressed_on_branch`, 7 `verified_documented_limitation`, 6 `hardware_pending`, 7 `still_open` (66 items, 8 top blockers); reconciliation snapshot is p85-era (`snapshot` pinned in JSON). |
| B15 | docs_claims | PARTIAL | No-placeholder passes live; parity vs original still lacks original-vs-port screenshot-pair PASS evidence and console gates are 0/12 PASS. |

### 4. Clean host build and Python asset tests on `393df311`

- Command: `pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/build_host.ps1 -Clean -Config Release -CxxStandard 20 -Generator Ninja -BuildDir C:\dgps4-a23\work\build-a23-p95` → **exit 1**; build reached step 658/658, CTest `99% tests passed, 1 tests failed out of 198` (75.57 s). Failure: `#95 dg_bar_runtime_tests` — `tests/test_bar_runtime.cpp:247: mutation target not found in config: "censusSha256":"abc965127d999ae11dd3b26e654b642bb343886c458656b8f21dd0e5c5df63ba"` (7 tests, 6 passed). All watched runtime/save/playthrough tests pass (registry in `build_summary_393df311.json`). This reproduces the regression peer agents reported against `5ad3c14a` (which claimed 198/198); consistent with a stale test/config pin rather than a code failure, fix owned by the test-pin helpers.
- Command: `python -m unittest discover -s tests/assets -p "test_compile_gameplay_data.py" -v` → **exit 1**, `Ran 22 tests … FAILED (failures=4)`: `test_envelopes_and_source_hashes`, `test_fragment_entries_match_payloads_and_index`, `test_index_matches_payloads_and_sources`, `test_build_manifest_with_real_payloads` (hash pins differ from refreshed extracted index/census). Logs summarized in `build_summary_393df311.json`.

### 5. Crash-fix closure for the user-reported interim TEST PKG crash (`6c411665…`)

Final-shape payload = local extract under `work\` (422 files, 2,762,823,233 B; boot pins `blueprint_probe.json` `f65d1295…` 119,926 B, `title.json` `f393fbe3…` 8,457 B, `video_inventory.json` `a706f8b9…` 491,557 B, manifest `370f53cf…`; eboot `0d435234…`). CLI = freshly built `work\build-a23-p95\bin\dg_boot_slice_cli.exe` (2,819,645 B, sha256 `337c1ffcae094eef631322139421eea4dc8a0034eda75651144b33ee6c2cd2d0`).

| case | exit | phase / ticks | error | trace hash | assets |
| --- | ---: | --- | --- | --- | --- |
| full_uroot | 0 | title / 2,482 | — | `f476557f2ade1144` | 12/12 |
| minus_3_boot_files (interim shape) | 1 | error / 1 | `AssetMissing: missing asset: Boot.umap` | `8aa089cfd8f274bd` | 0/12 |
| plus_blueprint_probe only | 1 | error / 1 | `AssetMissing` (`CS_Title_NewGame`) | `7a16c07247bdba74` | 0/12 |
| plus_title_json (video_inventory absent) | 1 | error / 48 | `MediaPlaybackFailed` | `7bc2d5531429033a` | 12/12 |
| restored_all_3_boot_files | 0 | title / 2,482 | — | `f476557f2ade1144` | 12/12 |

ELF token scan:
- Interim `be81fbd2` (`work\a30xfer\drunken_goddess.elf`, 8,424,520 B): `C:/` = 1, `Program Files/Git` = 1, NUL-terminated `/app0/assets/shaders` = 0 → mangled host/Git-Bash shader path.
- Canonical `a1b86d9f` (`work\elfs\fixed_a1b86d9f.elf`, 8,561,560 B) and the local rebuild `work\final_build\out\drunken_goddess.elf`: identical, `C:/` = 0, `Program Files/Git` = 0, NUL `/app0/assets/shaders` = 1 → clean. `p95_950c7ed0.elf` (8,539,832 B) and `fixed_f5f288ed.elf` (8,424,520 B) also clean.

Local artifact facts (distinguished from canonical): `work\final_build\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` is **2,784,952,320 B**, sha256 `ef46de0348d2bfc944677f74f1bf0444035d00765e466e35333711dff3f99be9` — a **local rebuild**, **not** canonical `c1d9a22a…`. It shares the canonical ELF `a1b86d9f…` and payload pins but has eboot `0d435234fc02046a…` (6,904,240 B) vs canonical eboot `38ff5b9e…`, and its build-info records `extra_file_count=0`. Therefore boot-slice and original-byte results above are **local-extract** evidence; canonical artifact acceptance rests on tag metadata (`tag_verify_p30_artifact_35e15dee.json`) and peer fresh-download PASS records (`a59_freshdl_official.json`, `live_release_verification_v21.json`), not on a claim that agent-23 downloaded `c1d9a22a`.

Closure judgment: the two interim crash causes are **root-caused and closed host-side** — (a) missing 3 `/app0` boot files (`AssetMissing: Boot.umap`), (b) interim ELF mangled shader path (`C:/Program Files/Git/...`). Final-shape host boot reaches title (`exit 0`, trace `f476557f2ade1144`), and canonical ELF `a1b86d9f` is clean. **Console closure is PENDING**: no physical PS4 run of the final PKG exists. Residual non-crash issues remain documented elsewhere: `OPENH264=OFF` in the ELF (movie decode stub; the title boot-slice host path exercises video inventory/title loop and reports `MediaPlaybackFailed` when video_inventory is removed, so real movie playback on console is unverified) and PS4 audio unwired (p95/p93 audio track); these are not claimed fixed here.

### 6. Original-game byte compare (`orig_bytes_check_agent23.py`, exit 0)

- Original `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK`: exe `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` (151,393,064 B); `pak` `5ce71aed…` (592,471,391 B); `ucas` `03a5b87e…` (390,163,568 B); `utoc` `6a4290fe…` (849,459 B). Boot anchors present: `utoc` `Boot.umap`=1, `CS_Title_NewGame`=1, `T_PRERENDER_OP_EN`=1, `T_EVENT_010_090`=1; `pak` `T_PRERENDER_OP_EN`=1.
- Movies: 85/85 original pak byte ranges match sha256 of uniform720 manifest inputs (484,012,981 B read); `video_inventory` vs uniform720 inputs match 85; shipped movie copies 170/170 match manifest outputs (236,772,738 B checked, 0 mismatches).

### 7. Documentation/signoff consistency

- `docs/ps4/release_signoff.md` on `393df311` still carries the p85-era statements (p28 WIP, v2.1 repack pending); `origin/main` (`71fa26fe`) has no `docs/ps4/release_gaps_wave5_reconciliation.md` or `analysis/release_gaps_wave5.json`. Wave-5 reconciliation exists only on the p95 branch (`393df311`), with dispositions unchanged (B13/B14).
- `docs/ps4/release_gaps_wave5_reconciliation.md` on `393df311` records pinned hashes for `docs/RELEASE_GAPS.md` (150,047 B, `8cbd26f2…`), `docs/ps4/release_signoff.md` (14,962 B, `51a2934c…`), `tools/ci/check_release_gaps.py` (26,350 B, `cbbb2ad8…`) — all `match`.
- No verified PS4 hardware evidence exists, so any RELEASE_READY/signed-off wording would be false; truth gate (`rc 3`) confirms `release_signed_off=false`.

## Changes

All work is on branch `agent-23/help-p95` (created from `origin/main` `71fa26fe`); no existing files modified, only new files added:

- `tools/ps4/p95/agent23/audit_v21_tag_provenance_agent23.py` — 18-check tag provenance/reproducibility audit (stdlib only). Exit 1 on defects.
- `tools/ps4/p95/agent23/crash_closure_agent23.py` — boot-slice matrix over final-shape / interim-shape clones, ELF host-token scans, local artifact facts.
- `tools/ps4/p95/agent23/orig_bytes_check_agent23.py` — original-game byte compare (carried over from `agent-23/help-p93` and re-run here).
- `tools/ps4/p95/agent23/collect_build_summary_agent23.py` — parses clean build/CTest and unittest logs into JSON.
- `tools/ps4/p95/agent23/blocker_closure_audit_agent23.py` — 15-row p85 blocker re-evaluation against fresh rerun outputs/tree/tag.
- `tools/ps4/p95/agent23/README.md` — tool usage + exact commands.
- `reports/evidence/p95/agent23/` — 12 evidence JSONs, 20 raw stdout/stderr captures under `raw/`, and `README.md` (33 files, 274,649 B total):
  - `gate_rerun_summary_agent23.json`, `final_verdict_393df311.json`, `truth_gate_393df311.json`, `verify_p30_reference_393df311.json`, `verify_p30_artifact_393df311.json`, `wave5_no_placeholders_393df311.json`, `tag_verify_p30_artifact_35e15dee.json`
  - `provenance_audit_agent23.json`, `blocker_closure_agent23.json`, `crash_closure_agent23.json`, `orig_bytes_check_agent23.json`, `build_summary_393df311.json`
- `reports/helpers/p95-agent-23.md` — this report.

No original binaries, raw media, large logs, or secrets were committed; evidence JSONs contain derived hashes/counts and small command outputs only.

## Verification

- `python tools/ps4/p95/agent23/audit_v21_tag_provenance_agent23.py --repo C:\dgps4-a23\repo --out C:\dgps4-a23\work\p95_a23_rerun\provenance_audit.json` → rc 1, 10/18 OK, 8 defects, `PROVENANCE_DEFECTS` (copied to `reports/evidence/p95/agent23/provenance_audit_agent23.json`, sha256 `29b879bb458117b1…`).
- `python tools/ps4/p95/agent23/crash_closure_agent23.py --work-dir C:\dgps4-a23\work --cli C:\dgps4-a23\work\build-a23-p95\bin\dg_boot_slice_cli.exe --out …\crash_closure_agent23.json` → rc 0; matrix as in Findings §5 (copy sha256 `39efb4b03c1b5c33…`).
- `python tools/ps4/p95/agent23/orig_bytes_check_agent23.py --original-dir C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK --work-dir C:\dgps4-a23\work --out …\orig_bytes_check_agent23.json` → rc 0 (copy sha256 `0bccad9ceafcb1ec…`).
- `python tools/ps4/p95/agent23/collect_build_summary_agent23.py --build-log C:\dgps4-a23\work\build-a23-p95.log --build-exit 1 --unittest-log …\test_compile_gameplay_data_393df311.log --unittest-exit 1 --out …\build_summary_393df311.json` → rc 0; CTest 197/198 (#95), unittest 18/22 (4 stale pins) (copy sha256 `c5be11f0d46498d1…`).
- `python tools/ps4/p95/agent23/blocker_closure_audit_agent23.py --repo C:\dgps4-a23\repo --inputs-dir C:\dgps4-a23\work\p95_a23_rerun --out …\blocker_closure_agent23.json` → rc 0; 15 rows: 5 CLOSED / 6 PARTIAL / 4 OPEN, verdict `PRIOR_BLOCKERS_REMAIN` (copy sha256 `13a25d79f10d122e…`).
- Exact gate commands on `393df311` and tag `35e15dee` rerun from clean detached worktrees (`work\wt-a23-p95`, `work\wt-a23-tag`); worktree status clean before and after; raw stdout/stderr under `reports/evidence/p95/agent23/raw/`; command/rc/hash table in `gate_rerun_summary_agent23.json`.
- `git status --porcelain` before delivery: only new untracked `tools/ps4/p95/` and `reports/evidence/p95/` (plus this report once added); branch `agent-23/help-p95` based on `origin/main` `71fa26fe`.

Confirmed vs hypothesis:
- **Confirmed by direct observation:** all rc/verdicts, hashes, counts, diff stats, ELF token counts, boot-slice traces, original byte compares, ctest/unittest failures, tag/tree file presence (all from real commands on this host, outputs in evidence dir).
- **Not independently confirmed here:** freshness/validity of peer fresh-download claims for canonical `c1d9a22a` from gofile (agent-23 download timed out; metadata/PASS JSONs inspected only); physical PS4 behavior of final package (PENDING); whether a refreshed evidence bundle on a later candidate resolves the stale gate blockers (untested on any newer commit, since `393df311` is the pinned candidate tip).

## Handoff / Next steps

1. **Owner agent-2 / evidence refresh (P95-12/13):** regenerate and commit `analysis/release_gate/final` on the candidate with the current gate tools so `components.json`/`final_verdict.json` reflect the live tree (p28 runtime files, parity goldens, strict placeholders 0/292), then rerun the exact `release_gate.py` command and re-evaluate B01/B03/B05/B07/B09/B15. Do not publish any RELEASE_READY until exit 0 and all console gates PASS.
2. **Fix the two observed test-pin regressions on `393df311`** (owned by test-pin helpers already active in fleet): `tests/test_bar_runtime.cpp` stale `censusSha256` pin (`abc96512…`) and the 4 stale hash pins in `tests/assets/test_compile_gameplay_data.py`; re-run clean build + CTest (expect 198/198) and asset unittests (expect 22/22).
3. **Resolve tag provenance defects before calling v2.1 reproducible:** either create a v2.1 tag/commit containing the declared source slices and gate tools (ANCESTOR-consistent with `5ad3c14a` or a newly declared source commit), commit the uniform720 manifest `370f53cf…` in-tree instead of stale `1df0c144…`, fix `build-info.txt` `pkg_report_sha256` to `acecfb6f…`, replace `C:/dgps4-a30/...` defaults in `reproduce.sh` with in-tree/parameterized paths, and correct `reports/tasks/p93.md`'s clean-archive-rebuild claim. Otherwise re-declare the true `source_commit` for the tag.
4. **Bring v2.1 metadata into the candidate tree** (or merge the tag/commit that contains it) so `verify_p30_release.py --release-dir` on the candidate passes 45/45 and gate `release_artifacts`/`p30_release` see `c1d9a22a`/ELF `a1b86d9f`; merge `agent-4/p30 @ 75e5882` so B11 clears.
5. **Parity/evidence closure (B03/B13/B14):** commit real original-vs-port screenshot-pair PASS results for the 3 original capture goldens, refresh signoff/reconciliation docs from p85-era text, merge reconciliation to `main` through the integrator, and refresh disposition counts.
6. **Physical PS4 console run (blocking B02/B12 and RELEASE_READY):** install canonical `c1d9a22a` PKG on PS4, capture boot-to-title + gameplay + video/audio + save + telemetry evidence via the device harness, fill all 12 console gates, and rerun `release_truth_gate.py` expecting exit 0. Until then the truthful verdict remains **BLOCKED / PENDING_CONSOLE**.
7. **Optional follow-ups:** fresh-download `https://gofile.io/d/mIkbc6ge` on a second host to confirm canonical `c1d9a22a` independently (agent-23 VM timed out), and verify the movie decode (`OPENH264=OFF`) and audio wiring on device.
