# par13 — Original-vs-port parity: PKG, embedding, delivery & release truth

Owner: agent-19 (branch `agent-19/par13`).
Pinned candidate: `origin/agent-2/p95` @ `a520f1f10b4615923f5560f90e2937974afea171`
(worktree `C:\dgps4-a19\work\wt-par13-v2`, clean; parent `ee2d4d54` merges p93 `d8d0a25f`).
Pinned artifact: `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,784,952,320 B,
sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
freshly downloaded from `https://gofile.io/d/mIkbc6ge` on 2027-01-01.
Original pins (live re-hash over SSH on agent-17 after this RDP's cache restore, matching
agent-17's committed facts and this owner's earlier local hash run):
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` 151,393,064 B sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`;
`PUKEY_GODDESS_SHOT_TRICK-Windows.pak` 592,471,391 B sha256
`5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb`.

Helper deliverables verified on their branches:
- agent-17 P13-D: `reports/helpers/par13-agent-17.md` + `reports/evidence/par13/agent17/*.json` @ `0512cc76`.
- agent-35 P13-D: `reports/helpers/par13-agent-35.md` + `reports/evidence/par13/agent35/*` @ `53576168`.
- agent-33 (P13-A): no `agent-33/help-par13` branch or report was pushed at cutoff; the owner covered P13-A directly.

## Summary

Truthful overall verdict: **NOT RELEASE_READY / MISMATCH** — the final single-file PKG and its
embedded payload, shaders, labels, extras and boot pins are clean and re-verified, but the
release gates are blocked, the committed release-gate verdict/bundle are stale, six ledger
mismatches are open, and the p85 blocker closures are not backed by original-vs-port comparison.

| Row | Verdict | One-line truth |
| --- | --- | --- |
| P13-A Extract/inspect final + interim PKG | **PASS** (final) / **MISMATCH** (interim rejected) | Final PKG extract audit 19/19 checks PASS (422 files, 2,762,823,233 B, 3 boot pins, 7 shaders, 3 uniform720 manifests, eboot 38ff5b9e…, labels APP_VER 1.00). Interim `izfkEH6A` extract audit fails 10/19 checks (stale 1df0c144 manifest, host-path shader token, 3 boot pins absent, eboot 7922a2a2…) → rejected. |
| P13-B Gate/ctest/placeholder truth | **BLOCKED** | `release_gate.py` live on `a520f1f1`: exit 2, 19 blockers, 14 components (5 PASS/4 FAIL/5 BLOCKED); `release_truth_gate.py` exit 3 PENDING 12/12, 0 verified PASS, 0 truth errors, device selftest 116/116; strict placeholder scan rc=0 0 findings/292 files; clean host build rc=0 + ctest 198/198; `verify_p30_release` reference 37/37, curated artifact 160/160, as-downloaded GH release 159/160 FAIL. |
| P13-C Claims/docs/hash ledger | **MISMATCH** | 6 open ledger mismatches (M1–M4, M6, M7) + eboot host path (M8) + stale p34 pin (M9) + stale bundle (M10); p95 report claims a refreshed `final_verdict.json` that is the stale p85 verdict. |
| P13-D Blocker closure vs original | **BLOCKED** | 0/15 p85 blockers are original-comparison-backed (agent-17: 6 closed/7 partial/2 open; agent-35: 5 closed/8 partial/2 open, all non-original). p89 port compare `ORIGINAL_PARITY_GAP` 0/6 exact, 0/6 runtime, 0/6 semantic, 0 screenshots vs 66 original; crossreview 14 PASS/2 WARN/0 FAIL; media provenance 85/85 PASS; 0/12 console gates PASS (all PENDING, no PS4 hardware). |
| P13-E Fresh download/mirror | **PASS** (official; mirrors metadata-only) | Final gofile fresh download `DELIVERY_DOWNLOAD_PASS 76/76`, sha256 `c1d9a22a…`, md5 `2ff15c65…`, 68.96 s. Mirrors agent-25 `shdjU7So` and agent-38 `bIQhZEZ8` advertise the identical name/bytes/md5 (metadata only, not re-downloaded). |

## Findings

### P13-A — PKG extract/inspect (final vs interim)

Commands (tools in `tools/ps4/par13/`; fresh PKG downloads in `work\par13\final_dl_c` and `work\par13\interim_dl_c`):

```
python tools\ps4\par13\audit_pkg_extract.py --extract-root C:\dgps4-a19\work\par13\final_dl_c\extract\uroot \
  --pkg C:\dgps4-a19\work\par13\final_dl_c\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg \
  --pkgtool C:\dgps4-a19\work\p93_tools\PS4Toolchain\bin\windows\PkgTool.Core.exe \
  --pkg-report C:\dgps4-a19\work\par13\gh_release_v21\package-report.json \
  --json-out C:\dgps4-a19\work\par13\evidence\p13a_extract_final_v2_a19.json
```

- Final (`p13a_extract_final_v2_a19.json`): `[par13-extract-audit] PASS files=422 bytes=2762823233 checks=19 failed=0`, rc=0.
  - Top-level counts: `.`=1, `analysis`=184, `assets`=104, `data`=43, `movies`=86, `sce_module`=2, `sce_sys`=2; `assets` split `.`=2, `packs`=10, `shaders`=7, `video`=85.
  - Packaging extras/asset files computed 321/96 equals package-report staging (`file_count` 423, `total_bytes` 2,762,861,862, `asset_file_count` 96, `extra_asset_file_count` 321).
  - Boot pins exact (3/3): `analysis/gameplay/blueprint_probe.json` 119,926 B `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9`; `analysis/gameplay/extracted/event_scripts/title.json` 8,457 B `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d`; `analysis/video/video_inventory.json` 491,557 B `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`.
  - Shaders exact (7/7): `clear.frag.sb` 240 B `be391a2b…`, `dg_2d.frag.sb` 340 B `411de9fa…`, `dg_2d.vert.sb` 228 B `7a93aa8f…`, `dg_scene3d.frag.sb` 384 B `3bde9545…`, `dg_scene3d.vert.sb` 308 B `78423400…`, `tri_static.frag.sb` 248 B `a85b5ac8…`, `tri_static.vert.sb` 304 B `dbc2c7f4…`.
  - Manifests (3/3, `movies/`, `assets/`, `analysis/video/`): 292,017 B each, sha256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`, policy `uniform720`, inputs 85, outputs 85, passed 85, `pack_digest_sha256` `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa` (input 484,012,981 B → output 118,386,369 B).
  - Embedded `eboot.bin`: 6,904,240 B sha256 `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`; tokens `/app0/assets/shaders` = 1, `C:/Program Files/Git` = 0, `C:/dgps4-a` = 1 (`C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf` → M8).
  - Embedded PARAM_SFO (entry 9): 1,076 B sha256 `f2d9feb375ac29d17de815b426f2325c1c28d2ffdd0c861a5259d4a6e703af2a`; parsed fields: `TITLE=Drunken Goddess Reflux`, `TITLE_ID=DGOD00001`, `CONTENT_ID=IV0000-DGOD00001_00-DRUNKENGODDESS00`, `APP_VER=1.00`, `VERSION=1.00`, `CATEGORY=gd`, `APP_TYPE=01000000`, `PUBTOOLINFO=c_date=20270101,img0_l0_size=2656,img0_l1_size=0,img0_sc_ksize=512,img0_pc_ksize=832`. Note: package-report `sfo.sha256` `f8b6ad25…` is the staged SFO file, not the embedded entry (N1).
- Interim (`p13a_extract_interim_v2_a19.json`, `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`, 2,783,248,384 B): `MISMATCH files=419 bytes=2761293162 checks=19 failed=10`, rc=1 — extras 318 vs report 321; eboot 6,372,928 B `7922a2a2d695c710905ce5bf7639705bba3fbe6f680b4c6b3022d599732f716f` with `C:/Program Files/Git/app0/assets/shaders` (1) and `C:/dgps4-a30/work/p93/interim_out/drunken_goddess.elf`; 3 boot pins absent; all 3 manifests stale 165,744 B `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`. This is correct rejection of the interim package matching the user's crash report.

### P13-B — Release gate, truth gate, placeholder scan, p30 verifier, host build/ctest

All rerun on clean `wt-par13-v2` @ `a520f1f1` (unless noted), outputs in `reports/evidence/par13/`:

- `python tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis\release_gate\final --json-out <out> --quiet`: rc=2, verdict **BLOCKED**, 19 blockers, 14 components — PASS 5 (`evidence_integrity`, `no_placeholder`, `device_evaluator_machinery`, `signoff_truth`, `release_pipeline`), FAIL 4 (`host_build_tests`, `p29_device_markers`, `p31_hardware_attempt`, `p34_performance`), BLOCKED 5 (`release_artifacts`, `parity_original`, `p28_runtime`, `p30_release`, `docs_claims`). `--selftest` rc=0 27/27 checks.
- `release_truth_gate.py --root . --with-device-selftest --json --out <out>`: rc=3, status pending, 12/12 documented PENDING, 0 verified PASS, 0 truth errors, device selftest 116/116.
- `check_wave5_no_placeholders.py --root . --strict --json-out <out>`: rc=0 PASS, blockers 0, warnings 0, findings 0, rules_triggered 0/10, files_scanned 292. Caveat: rules grep stub identifiers only and are blind to `DG_VIDEO_ENABLE_OPENH264=OFF` (M11).
- `python tools\ps4\release_gate\verify_p29.py --repo . --ref HEAD`: rc=0 **PASS_WITH_PENDING** (PASS 5, FAIL 0, PENDING 1 shared-owner `docs_stale_contract` 15 resolved / 1 shared pending). Committed bundle's `final/p29_verify.json` is stale FAIL (M10).
- `verify_p30_release.py --reference-dir analysis\bundle_v2`: **37/37 PASS** rc=0. Artifact mode on curated dir (PKG + package-report.json, build-info.txt, reproduce.sh, release-manifest.json, SHA256SUMS.txt): **160/160 PASS** rc=0. Artifact mode on the complete as-downloaded GitHub v2.1 release dir (9 assets): **FAIL 159/160**, `release.dir.contents: extras=['final_delivery.json', 'live_release_verification_v21.json', 'verify_p30_release_v21_artifact.json'] missing=[]` (M6).
- Host build `scripts/build_host.ps1 -Clean -Config Release -CxxStandard 20 -Generator Ninja -BuildDir work\par13\build-v2`: BUILD_RC=0; `ctest --test-dir work\par13\build-v2 -C Release --output-on-failure`: CTEST_RC=0, **198/198 tests passed** in 65.05 s (`p13b_v2_ctest.txt`, `p13b_v2_build_ctest_summary.txt`).
- p34 Python tests `python -m unittest discover -s tests/ps4 -p "test_p34_*.py" -v`: 47 tests, **1 failure** rc=1 (`test_source_hash_matches_current_source`: committed source pin `80db1c7b…` vs current `src/render/software_backend.cpp` `7179a4b9…`) → M9. agent51 tests 17/17 OK; agent56 tests 11/11 OK.

### P13-C — Claims / docs / hash ledger vs real artifacts

`python tools\ps4\par13\ledger_audit.py --repo work\wt-par13-v2 --rev HEAD --release-dir work\par13\gh_release_v21 --pkg work\par13\final_dl_c\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg --out p13c_ledger_v2_a19.json` → `MISMATCH head=a520f1f1 mismatches=6`.

- `analysis/release_gate/final_verdict.json` @ `a520f1f1`: 25,856 B sha `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`, schema `dgps4.p85.release-gate-verdict.v1`, generated 2026-12-30T15:41:38Z, tree `df88f5dd…`, 14 components / 15 blockers — stale p85 verdict (M1). `reports/tasks/p95.md` twice claims it was refreshed (M2).
- `analysis/release_gate/final/components.json` 50,792 B `4fda8ec0…` generated 2027-01-01T01:17:33Z, 13 components / 0 blockers; `refresh_run_agent4.json` 21,836 B `42ac4b9c…` tree `4bf6eace09bed2e67c4a5e47717a58f98bb63a49` (3 commits stale vs `a520f1f1`) (M10).
- `analysis/video/prepared_movies_manifest.json` @ HEAD is 165,744 B `1df0c144…`, shipped is 292,017 B `370f53cf…` (M3, fix09).
- `build-info.txt` `pkg_report_sha256=c1d9a22a…` equals the PKG sha256, not `package-report.json` sha256 `acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51` (272,190 B) → mislabeled field (M4). `SHA256SUMS.txt` verifies all 5 listed entries (PKG, package-report.json, build-info.txt, reproduce.sh, release-manifest.json).
- GitHub release v2.1 assets: 9 files, `release-manifest.json` lists package + 3 metadata; `SHA256SUMS`, `final_delivery.json`, `live_release_verification_v21.json`, `release-manifest.json`, `verify_p30_release_v21_artifact.json` are not manifest `files` entries (M6). Committed p93 evidence copies vs GitHub asset copies differ only CRLF/LF (normalized-equal): `final_delivery.json` 2,331 B `4bdaa760…` vs 2,383 B `c0cc0e1b…`; `live_release_verification_v21.json` 14,358 B `aa60cfe6…` vs 14,826 B `d3caf85c…`; `verify_p30_release_v21_artifact.json` 37,201 B `624cb67f…` vs 38,239 B `18245bd2…` (N3).
- p95 report claims interim ELF `be81fbd2…` and mentions withdrawn upload `3riUYlij`; the fresh official interim eboot is `7922a2a2…` (M5). p95 fresh-download says 63/63 (older verifier) vs our 76/76 on the same artifact sha (N2).
- Provenance: tag `ps4-fake-pkg-v2.1` = `35e15deebadc136b9ad76ed51be3d407c6d2afa2` (p93 artifact commit), does not contain declared build source `5ad3c14a` (`src_in_tag=false`); `src_in_p93_head=false`, `tag_in_p93_head=true`; `reproduce.sh` 96,268 B `7f539d3a…` contains 636 `dgps4-a30` paths and `repo_commit_at_build=5ad3c14af19980e608cbaf7f840f82773c52d967` (M7, fix11). p95 candidate head is `a520f1f1`, p93 head `d8d0a25f`, main moved to `b4908bf5` (local branch base `b2ebf335`).

### P13-D — Blocker closure backed by original-vs-port comparison

- Original binaries re-hashed live (agent-17 SSH): exe `9c657b78…` 151,393,064 B, pak `5ce71aed…` 592,471,391 B; `video_inventory.json` declares the same pak sha (`pak_sha_matches_video_inventory=true`).
- `tools/gameplay/p95_agent1_original_crossreview.py` on `a520f1f1`: rc=0, **14 PASS / 2 WARN / 0 FAIL** (`p13d_crossreview_v2_a19.txt`). WARNs are real original-logic wiring gaps: `game_level_index` never advances in session (levels 2–5 unreachable, `PayFamRuleChangeCost` never called); `MultiplyCostCoin` layered after native `GetRerollCost` (`price_scale` never written).
- `tools/parity_audit/p89_port_compare.py` / committed `analysis/parity/p89_port_vs_original.json`: verdict **ORIGINAL_PARITY_GAP** — 2 port replays (60 records each) vs 3 source=original goldens (all `gate=false`, reference-only); exact-profile diffs 0/6 pass, runtime-profile 0/6 pass, semantic 0/6, port screenshots 0 vs 66 original; port screens reach only boot/title/gameplay, 8 original screens missing (`bar_round, cutscene, load, menu, pause, result, search, settings`); `render_backend=null`, `assets_status=none`, `audio_missing_assets=2`. agent-35 independently reran against a fresh `dg_runtime.exe` and reproduced the same verdict/summary; the refresh's parity-gate `host_smoke` failure was caused by running `dg_runtime_app_tests.exe` (agent-35 M1), while with real `dg_runtime.exe` the gate's host-smoke passes but original parity remains gap.
- Media: `check_video_parity.py` on the fresh final extract = **PASS** (`p13d_video_parity_v2_a19.json`): policy uniform720, inputs vs original inventory 85/85, outputs vs shipped files 85/85, recomputed pack digest equals declared `a670e088…`; both `/app0/movies` and `/app0/assets/video` carry 85 mp4 / 118,386,369 B each (duplicate layout, M12). Limitation: encode invariants/digests, not decoded frames/audio vs original.
- p85 15 blockers: agent-17 closure file 6 CLOSED/7 PARTIAL/2 OPEN; agent-35 independent matrix 5 CLOSED/8 PARTIAL/2 OPEN, **0/15 original-comparison-backed** (closures are tooling, scan, report/tree presence, host build/tests). B02/B12 console hardware OPEN.
- Other parity mismatches still open on this candidate: P02-C scoring 23/129 MISMATCH (fix03); recovered EventScript VM not wired to production (par02); p93 GAP-1 ELF built with `DG_VIDEO_ENABLE_OPENH264=OFF` (null decode hook, canonical ELF `a1b86d9f…` 8,561,560 B; fix05); GAP-2 p16 delta `7fbce423` absent.
- Console: 0/12 hardware sign-off gates PASS (all PENDING); no PS4 console exists in the fleet, so hardware PASS cannot be claimed.

### P13-E — Fresh download and mirrors

- Final: `verify_delivery_download.py --mode final --url https://gofile.io/d/mIkbc6ge ...` → `DELIVERY_DOWNLOAD_PASS mode=final checks=76/76 failed=0 sha256=c1d9a22a… bytes=2784952320 elapsed=68.96s` (`p13e_freshdl_final_v2_a19.json/.log`); observed magic `7f434e54`, md5 `2ff15c6578807a96f54cb398f18ca41a`, resolved file id `e0e540b3-c54d-4588-8dbd-55a3aa9aa773`, server `store-eu-par-22.gofile.io`.
- Interim: `DELIVERY_DOWNLOAD_PASS mode=interim checks=32/32 failed=0 sha256=6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191 bytes=2783248384 elapsed=122.04s` — download valid, payload rejected by P13-A audit (stale).
- Mirror metadata (`p13e_mirrors_v2_a19.json`): agent-25 `https://gofile.io/d/shdjU7So` id `f57a35be-86df-45b7-ac72-e65309bafde8` and agent-38 `https://gofile.io/d/bIQhZEZ8` id `119d3ec0-dd6d-4ffd-b2ec-b0240d536818` both advertise `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, size 2,784,952,320, md5 `2ff15c6578807a96f54cb398f18ca41a`, identical to the official page. Mirror files were not re-downloaded (metadata-only limitation); byte verification rests on the official fresh download.

### Mismatch ledger (rule 9 disposition)

| ID | Mismatch | Status | Owner / next action |
| --- | --- | --- | --- |
| M1 | `analysis/release_gate/final_verdict.json` stale p85 verdict (sha `8f615b4d…`, tree `df88f5dd…`, 15 blockers) instead of refreshed candidate verdict | OPEN | p95 owner / fix11: regenerate verdict on candidate and commit |
| M2 | `reports/tasks/p95.md` claims refreshed evidence bundle/final gate verdict; promised gate-results section missing | OPEN | p95 owner: correct report to match artifacts |
| M3 | In-tree `analysis/video/prepared_movies_manifest.json` stale `1df0c144…` vs shipped `370f53cf…` | OPEN | fix09 |
| M4 | `build-info.txt` `pkg_report_sha256` mislabeled (holds PKG sha `c1d9a22a…`, not package-report sha `acecfb6f…`) | OPEN | p93 packaging / fix11 |
| M5 | p95 report cites interim ELF `be81fbd2…` / withdrawn upload; official interim eboot is `7922a2a2…` | OPEN | p95 owner / docs |
| M6 | GitHub release as-downloaded (9 assets) fails `verify_p30_release` artifact 159/160, `release.dir.contents` extras = 3 evidence JSONs; release manifest omits 5 assets | OPEN | release curation / p30 owner / fix11 |
| M7 | Tag `ps4-fake-pkg-v2.1` (`35e15dee`) does not contain declared source `5ad3c14a`; main/tag/candidate divergence; `reproduce.sh` has 636 `dgps4-a30` paths | OPEN | fix11 |
| M8 | Final eboot embeds host build path `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf` | OPEN | fix11 (eboot build path) |
| M9 | p34 committed evidence source pin `80db1c7b…` != current `7179a4b9…`; 1/47 p34 tests fail; release_gate `host_build_tests` FAIL | OPEN | p34 owner / fix task (regenerate needs PS4 build artifacts) |
| M10 | Committed gate bundle stale: `final/p29_verify.json` FAIL vs live PASS_WITH_PENDING; `components.json` 13 comps/0 blockers/tree `4bf6eace…` vs live 14 comps/19 blockers on `a520f1f1` | OPEN | p95 owner / fix11 |
| M11 | Strict placeholder scan PASS is blind to `DG_VIDEO_ENABLE_OPENH264=OFF` null decode hook in canonical ELF `a1b86d9f…` | OPEN | fix05 + extend scan rules |
| M12 | Duplicate movie layout `/app0/movies` + `/app0/assets/video` (85+85 mp4, 118,386,369 B each) | OPEN | fix09 |
| M13 | Original-port parity gap: p89 0/6 exact, 0/6 runtime, 0/6 semantic, 0 vs 66 screenshots; gameplay wiring WARNs (level advance, reroll cost multiplier); P02-C scoring 23/129 MISMATCH | OPEN / BLOCKED | fix03/fix04/parity owners; cannot gate until real |
| M14 | Console hardware 0/12 gates PASS (all PENDING) | BLOCKED | requires real PS4 hardware verification |

Informational notes: N1 embedded PARAM_SFO entry sha `f2d9feb3…` vs package-report staged SFO `f8b6ad25…` (fields correct); N2 p95 63/63 vs owner 76/76 fresh-download check count (verifier version drift, same artifact sha); N3 p93 committed evidence JSONs vs GitHub assets differ only CRLF/LF; N4 interim download passes download integrity but payload is stale (rejected).

## Changes

- Added `tools/ps4/par13/audit_pkg_extract.py` (extract/pin/shard/manifest/eboot/SFO audit; PSF parse fixed to read entry index at offset 20), `tools/ps4/par13/check_video_parity.py` (fresh extract vs original video inventory + shipped outputs), `tools/ps4/par13/ledger_audit.py` (docs/claims/hash-ledger/provenance audit).
- Committed curated evidence under `reports/evidence/par13/` (~398 KB): fresh PKG download audit JSONs/logs, extract audits for final and interim, gate/truth/placeholder/p29/p30/ctest/p34 outputs, ledger audit JSON, video parity JSON, original hash logs, crossreview output, mirror metadata.
- No candidate source or release artifacts were modified on this branch: every confirmed mismatch is owned by an existing fix/owner track (fix09/fix11/fix05/p34/p95/p93); fixes remain OPEN until re-run verified.

## Verification

- P13-A: `audit_pkg_extract.py` final rc=0 `PASS … checks=19 failed=0`; interim rc=1 `MISMATCH … failed=10`; SFO fields parses 12 keys correctly (`TITLE_ID DGOD00001`, `APP_VER 1.00`); 3/3 boot pins, 7/7 shader blobs, 3/3 manifests, eboot tokens verified from the freshly downloaded PKG.
- P13-B: release_gate rc=2 BLOCKED (19 blockers/14 components), selftest 27/27; truth_gate rc=3 PENDING 12/12, 0 truth errors, device selftest 116/116; placeholders rc=0 PASS 0 findings 292 files; verify_p29 rc=0 PASS_WITH_PENDING 5 PASS/0 FAIL/1 PENDING; verify_p30 reference 37/37 PASS, curated 160/160 PASS, as-downloaded 159/160 FAIL; host build rc=0, ctest 198/198 PASS; p34 47 tests 1 fail, agent51 17 OK, agent56 11 OK.
- P13-C: `ledger_audit.py` `MISMATCH head=a520f1f1 mismatches=6`; SHA256SUMS 5/5 entries match; ledger facts cross-checked against `git show` at `a520f1f1` and the 8 GitHub v2.1 assets + downloaded PKG.
- P13-D: original exe/pak sha256 re-hashed live via agent-17 SSH; crossreview rc=0 14/2/0; video parity PASS 85/85 in/out; p89 `ORIGINAL_PARITY_GAP` (0/6 exact, 0/6 runtime, 0 semantic, 0/66 screenshots); helper agent-17 report/evidence @ `0512cc76` and helper agent-35 report/evidence @ `53576168` reviewed (0/15 original-backed closures).
- P13-E: fresh final download `DELIVERY_DOWNLOAD_PASS 76/76` sha `c1d9a22a…` (68.96 s); fresh interim download 32/32 sha `6c411665…` (122.04 s, payload rejected); mirror metadata pages match official name/size/md5.

## Handoff / Next steps

1. fix11 / p93 / p95 owners: refresh and commit `analysis/release_gate/final_verdict.json` + bundle on the real candidate, fix p95 report claims (M1, M2, M5, M10), fix `build-info.txt` `pkg_report_sha256` (M4), rebuild/republish release with curated asset set + updated manifest/SHA256SUMS (M6), align tag/main/declared source and remove host build path/tool paths from eboot/reproduce outputs (M7, M8).
2. fix09: replace tracked movie manifest with uniform720 `370f53cf…` and remove duplicate `/app0/assets/video` layout (M3, M12); re-run `audit_pkg_extract.py` and `check_video_parity.py` after rebuild.
3. p34 owner: regenerate committed build evidence with real PS4 build artifacts (or correct the evidence truthfully) so p34 tests pass and `host_build_tests` stops failing (M9).
4. fix05: enable real OpenH264 decode in the PS4 ELF, rebuild and repackage; extend `check_wave5_no_placeholders.py` to flag `DG_VIDEO_ENABLE_OPENH264=OFF`/null decode hook (M11).
5. Parity/gameplay owners: close `ORIGINAL_PARITY_GAP` and P02-C scoring mismatches (fix03/fix04, gameplay level-advance and reroll-cost wiring WARNs) with real port-vs-original comparisons; console hardware gates stay BLOCKED until a PS4 run exists (M13, M14).
6. Re-run `par13` evidence tools (`audit_pkg_extract.py`, `ledger_audit.py`, `check_video_parity.py`, release gates) against the next candidate after fixes; do not close par13 mismatch rows without verified reruns.
