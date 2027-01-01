# par14 — P14-C crash/final readiness check (agent-5 helper)

## Summary

Agent-5 helper on row **P14-C** ("Crash/final readiness check: verify user crash-fix
evidence and final package readiness claims; confirm truthful or list gaps") of
`par14` (owner agent-21). Branch `agent-5/help-par14`, based on `origin/main`
`eb38eb2d`; latest fetched refs used for the audit: `origin/main`
`b2ebf335ecd81101451d895c05157fc30f6a312b`, `origin/agent-51/p93`
`d8d0a25f634d0058f6997891dc3a73ffde1f6945`, `origin/agent-2/p95`
`a520f1f10b4615923f5560f90e2937974afea171`, release tag `ps4-fake-pkg-v2.1`
`35e15deebadc136b9ad76ed51be3d407c6d2afa2`, declared ELF source `5ad3c14a`.

**Verdict: artifact integrity and host crash-fix reproduction PASS; final release
readiness is BLOCKED (truthfully NOT RELEASE_READY).** The canonical package
`IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` was freshly downloaded by me from
`https://gofile.io/d/mIkbc6ge` and verified as `2,784,952,320` B, sha256
`c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, md5
`2ff15c6578807a96f54cb398f18ca41a`, magic `7f434e54`. It passes `pkg_validate`
(28 OK / 0 FAIL), extracts to 422 files, and 421/421 staged PFS files match the
pinned package-report hashes/bytes. The 3 boot pins are present in the actual
extracted PKG with exact hashes, and all 3 copies of the uniform720 manifest are
`370f53cf...` (no stale `1df0c144...`). With a host boot-slice binary I built
myself, the extracted canonical payload reaches title (`ok=true`,
`reached_title=true`, `ticks=2482`, `trace_hash=f476557f2ade1144`,
`assets_loaded=12/12`, `logo_played=true`, rc 0), and sequential removal of the 3
pins reproduces `Boot.umap` -> `CS_Title_NewGame` -> `MediaPlaybackFailed` -> title.

However, **no PS4 console run exists** (0/12 hardware gates PASS, 12 PENDING), so
the user's console crash is not confirmed fixed on hardware. The shipped eboot
still has `DG_VIDEO_ENABLE_OPENH264=OFF` (PS4 movie decode hook returns null), so
all movie playback (including the boot logo) is non-functional/unknown on console.
The "refreshed p95 final verdict" cited in `reports/tasks/p95.md` and
`docs/ps4/release_signoff.md` is mispointed: `analysis/release_gate/final_verdict.json`
is unchanged since p85 (`f32138b4`, tree `df88f5dd`, 15 blockers, 2026-12-30),
the refreshed results exist only in `analysis/release_gate/final/components.json`
(tree `4bf6eace`, 13 components, 19 blockers), and `truth_gate.json` audited the
pre-tip signoff doc on a dirty tree. Several release-metadata/reproducibility
mismatches are listed below. The original Windows game is a UE5.8 pak/ucas/utoc
build (exe `9c657b78...`, pak `5ce71aed...`); the port boots from 3 analysis JSON
pins derived from original assets plus the PS4 eboot, so the host boot slice is a
port-internal conformance test, not a console/original-runtime proof.

Evidence: `reports/evidence/par14/agent-5/` (`pkg_verification.json`,
`boot_slice_reproduction.json`, `final_readiness_audit.json`,
`original_vs_port.json`, raw boot-case logs, PkgTool logs, audit scripts).

## Findings

### 1. Independent artifact verification (canonical PKG)

| Check | Observed | Result |
| --- | --- | --- |
| Fresh download from official link (gofile guest account + `wt.obf.js` `generateWT` + contents API + `Cookie: accountToken`) | HTTP 200, content-length 2,784,952,320, `application/x-xar`, host `store-eu-par-22.gofile.io`, 22.9 s | PASS |
| Bytes / sha256 / md5 / magic | 2,784,952,320 / `c1d9a22a...` / `2ff15c65...` / `7f434e54` | PASS (matches p93/p95 pins) |
| PkgTool validate (self-built LibOrbisPkg master `92a4e7f`, .NET 8) | rc 0, 28 `[OK]`, 0 FAIL | PASS (cross-tool agreement with p93's OpenOrbis PkgTool.Core 28/0) |
| PkgTool listentries / extract | rc 0, 14 entries; extract rc 0, 422 files, 2,762,823,233 B (`analysis` 184, `assets` 104, `data` 43, `movies` 86, `sce_module` 2, `sce_sys` 2, `eboot.bin` 1) | PASS |
| Extract vs `package-report.json` staging | 421/421 PFS files match sha256+bytes, 0 mismatches; report staging 423 files includes 2 header entries not in PFS extract; PFS extract has `sce_sys/keystone` (96 B) not in staging list | PASS with header-entry caveat (G4) |
| 3 boot pins in actual PKG extract | `blueprint_probe.json` 119,926 B `f65d1295...`; `title.json` 8,457 B `f393fbe3...`; `video_inventory.json` 491,557 B `a706f8b9...` | 3/3 PASS |
| uniform720 manifest (3 copies: `assets/`, `analysis/video/`, `movies/`) | all `370f53cf...`, 292,017 B, policy `uniform720`, 85/85 outputs, 1280x720, input 484,012,981 B, output 118,386,369 B; recomputed pack digest `a670e088...` matches; 85/85 movie files hash/size-match manifest outputs; 0 files equal stale `1df0c144...` | PASS |
| Shaders / movies | 7/7 `assets/shaders/*.sb` match report; 85 `movies/*.mp4` + 85 `assets/video/*.mp4` | PASS |
| eboot.bin | 6,904,240 B, sha256 `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`; 0 `C:/Program Files/Git`; 1 `/app0/assets/shaders`; 1 benign build path `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`; explicit OpenH264 OFF marker present | PASS for interim crash-path fix; video decode gap (G2) |

### 2. User crash-fix reproduction (host boot slice, canonical extraction)

Binary: `work/par14-build/bin/dg_boot_slice_cli.exe`, 1,157,120 B, sha256
`96fec497dba36471b778ab552cebd1ab76fa712022314d7f93ab4cf9174fa896`, built by me
with MSVC 19.44 (VS2022 Enterprise) + Ninja, Release, C++20, `DG_BUILD_TESTS=OFF`,
target `dg_boot_slice_cli`, from `work/p93-candidate` (`d8d0a25f`).
Positive run root = `D:/par14-pkg/uroot/uroot` (actual extracted canonical PKG).
Negative runs root = `D:/par14-pkg/stage_neg` (hardlink clone of the same
extraction, 422 links) with pins removed/restored sequentially.

| Case | rc | Result |
| --- | --- | --- |
| Positive, canonical extract | 0 | `ok=true`, `reached_title=true`, `phase=title`, `ticks=2482`, `trace_hash=f476557f2ade1144`, `assets_loaded=12/12`, `logo_played=true`, `save_writes=2` |
| A: minus all 3 pins | 1 | `AssetMissing: missing asset: Boot.umap`, `ticks=1`, `trace_hash=8aa089cfd8f274bd` |
| B: + `blueprint_probe.json` | 1 | `AssetMissing: missing asset: CS_Title_NewGame`, `ticks=1`, `trace_hash=7a16c07247bdba74` |
| C: + `title.json` | 1 | `MediaPlaybackFailed: logo Movie/Logo/T_PRERENDER_OP_EN.mp4: load analysis/video/video_inventory.json: cannot open file: D:/par14-pkg/stage_neg/analysis/video/video_inventory.json`, `ticks=48`, `trace_hash=64d1893ede686459` |
| D: + `video_inventory.json` | 0 | Identical to positive (`f476557f2ade1144`, 2482 ticks, 12/12 assets) |

**Path-dependent failure hash (new minor finding):** Case C's trace hash depends on
the absolute `--repo-root` embedded in the error line: owner a13 recorded
`3d29bc5c0239dd7a` (`C:/dgps4-a13/work/p93_runtime_bp`), my earlier copy
`C:/dgps4-a5/work/par14-stage` gave `722e267851b102ce`, and canonical hardlink stage
`D:/par14-pkg/stage_neg` gave `64d1893ede686459`. Positive and cases A/B hashes are
path-independent. So `agent13/staging_boot_cases.json`'s Case C trace hash is not
portable across hosts, though the failure classification reproduces exactly.

**Scope limit:** `logo_played=true` comes from `ConvertedBootMediaPlayer`
`play_calls()>0` (line 2265 of `boot_slice.cpp`); it validates the catalog/manifest
entry, not real MP4 decode. My host build also has `DG_VIDEO_ENABLE_FFMPEG=OFF`.
The host boot slice therefore proves the missing-pin/staging crash chain, not PS4
decode or on-console boot.

### 3. Final-readiness claims audit — confirmed vs gaps

**Truthful/confirmed claims:** canonical sha/bytes/md5/magic/validate/extract
results; 3 boot pins present; uniform720 manifest replaced stale policy; 7 real
shaders; clean `/app0/assets/shaders` default and absence of the interim
`C:/Program Files/Git` shader defect; p93/p95 reports explicitly state
BLOCKED/console-PENDING/OpenH264 OFF and document the stale repo manifest and
non-adoption of successor ELFs. `SHA256SUMS.txt` matches all 4 listed metadata
files. GitHub release `ps4-fake-pkg-v2.1` is published (2027-01-01T01:00:42Z,
tag `35e15dee`, 8 metadata assets; 5 exact sha matches repo-local files, 3 are
CRLF-upload variants that reproduce the GitHub asset sha256 after LF->CRLF and
are JSON-equal; the PKG itself is not attached to the GitHub release).

| ID | Gap / mismatch (claim vs observed) |
| --- | --- |
| G1 | **Console crash-fix verification missing.** p93/p95 state console PENDING; all 12 release-signoff gates are PENDING (0 PASS/0 FAIL). Host-only evidence cannot confirm the user's PS4 crash is gone. |
| G2 | **PS4 movie decode non-functional in shipped eboot.** eboot contains `DG_VIDEO_ENABLE_OPENH264=OFF: OpenH264 software decode hook not compiled in this build.` and `video preload failed: PS4 decode hook factory returned null` (no `WelsCreateDecoder` symbols); p93/p95 reports admit OpenH264 OFF. p93 claims a9/a3 found no PS4 app path calls preload/play before title, but all runtime movie playback (boot logo, Fam/Event/Player movies) is a functional parity gap until an OpenH264-ON build is embedded. Host `logo_played=true` is metadata-only. |
| G3 | **Refreshed p95 verdict mispointed/stale.** `reports/tasks/p95.md` (147 lines; ends at Handoff, its promised "gate-results section below" is absent) and `docs/ps4/release_signoff.md` cite `analysis/release_gate/final_verdict.json` as the p95-refreshed verdict, but at `a520f1f1` that file is unchanged since `f32138b4` (p85 tree `df88f5dd`, generated 2026-12-30T15:41:38Z, 14 components, 15 blockers). Refreshed results exist only in `analysis/release_gate/final/components.json`: tree_label `p95-owner-4bf6eace`, generated 2027-01-01T01:17:33Z, 13 components = 4 PASS (`no_placeholder`, `device_evaluator_machinery`, `signoff_truth`, `release_pipeline`), 4 FAIL (`host_build_tests`, `p29_device_markers`, `p31_hardware_attempt`, `p34_performance`), 5 BLOCKED (`release_artifacts`, `parity_original`, `p28_runtime`, `p30_release`, `docs_claims`), 19 blockers. `final/truth_gate.json` was generated on dirty tree `4bf6eace` with signoff_sha256 `159693ab...` = release_signoff at `4bf6eace` (14,840 B), not final tip `a520f1f1` (signoff `fa7b77aa...`, 16,218 B). Verdict remains BLOCKED either way, but the cited evidence is not from the final tip. |
| G4 | **package-report param.sfo header mismatch.** Report staging lists `sce_sys/param.sfo` 504 B sha `f8b6ad25...`, but actual PKG entry 9 `PARAM_SFO` is 1,076 B sha `f2d9feb3...` (valid `\0PSF` with correct TITLE `Drunken Goddess Reflux`, CONTENT_ID, TITLE_ID `DGOD00001`, VERSION `1.00`, PUBTOOLINFO). The report's `pkg_extract` 421/421 validation excludes header entries. `ICON0_PNG` entry 13 matches report (38,221 B `594aa72c...`). PFS extract also adds `sce_sys/keystone` (96 B) not in staging. Artifact valid; report/validation coverage misleading. |
| G5 | **Metadata/reproducibility defects.** `build-info.txt` field `pkg_report_sha256=c1d9a22a...` holds the PKG sha, not package-report sha `acecfb6f...`. `extra_file_count=321` vs `extra_file_list_count=313`; `reproduce.sh` has 313 `extra_file_at_build` rows = 312 unique absolute host paths (`C:/dgps4-a30/work/p93/...`), 0 repo-relative, 0 shader rows, duplicate manifest path, 0 rows matching the 321 staging extras paths. Repo-tracked `analysis/video/prepared_movies_manifest.json` is stale `1df0c144...` (165,744 B) on `origin/main`, p95, p93, `5ad3c14a`, and tag `35e15dee`, whereas the canonical PKG carries `370f53cf...` (292,017 B); a rebuild from repo defaults re-embeds the stale manifest. p93 report acknowledges the external-input gap truthfully, but the release is not reproducible from the repo. |
| G6 | **Provenance/tag. ** Tag `ps4-fake-pkg-v2.1` (`35e15dee`) is NOT a descendant of declared ELF source `5ad3c14a` (ancestry false; `35e15dee` is an ancestor of p93 `d8d0a25f`; `5ad3c14a` is an ancestor of p95 `a520f1f1`). Tag v2.1 contains `reports/tasks/p93.md` but not `p95.md`; `origin/main` lacks both p93/p95 reports and wave-5 integration. eboot retains one host path `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf` (offset 0x65c1a9, benign provenance; not the shader crash path). The embedded ELF clean-rebuild claim was not independently re-built by me (no Orbis toolchain used). |
| G7 | **Unresolved repo/doc gaps.** `docs/RELEASE_NOTES.md` exists on `a520f1f1` (24,118 B sha `9210c374...`) but root `RELEASE_NOTES.md` is absent on p95/main/tag. p95 lists p16 delta `7fbce423` not adopted, `compile_story.py --check` failure, p34 source pin stale, BOM in `p89_live_capture_a34/run_config.json`; I did not re-run those, and local clone does not have the `7fbce423` object fetched. `docs_claims` has 6 open blockers in refreshed components.json. |
| G8 | **Trace hash portability (minor).** Case C failure trace hash depends on `--repo-root` absolute path (3 values across 3 hosts); see §2. Positive/A/B hashes are stable. |

### 4. Original game vs port (crash/boot comparison)

Original cache `C:/dgps4-cache/original` (never committed): Shipping exe
151,393,064 B sha256 `9c657b78...`; `Windows.pak` 592,471,391 B sha256
`5ce71aed...`; `Windows.ucas` 390,163,568 B sha256 `03a5b87e...`; `Windows.utoc`
849,459 B; `global.ucas` 3,485,872 B; `global.utoc` 842 B. The pak hash matches
`analysis/video/video_inventory.json` source pin, and the exe hash matches the
p95 report pin.

Original boot markers observed in the cache: exe ASCII `HasPlayedBootFlow`
@0x784a058, `ShouldPlayBootFlow` @0x784a480, `NeedsFirstLanguageSelect`
@0x79290d0, `-language` @0x807b52e; `Windows.utoc` ASCII `Boot.umap`
@0x9b88c, `BP_GameMode_Boot` @0x8c00a, `WB_Boot` @0xa4cf4,
`WB_LanguageSelect` @0x8c199, `WB_Title` @0x8d5e8, `CS_Title_NewGame`
@0x910bd, `T_PRERENDER_OP_EN` @0x921c3; `global.ucas` ASCII
`BCS_BootFlowSubsystem` @0x8ac72, `BCS_SystemSaveGame` @0x9292c,
`HasPlayedBootFlow` @0x8ac87; `Windows.ucas` `WB_Title` @0x350c9fe,
`CS_Title_NewGame` @0x3464a44, `T_PRERENDER_OP_EN` @0x3464d37. Original logo
`T_PRERENDER_OP_EN.mp4` is in the `Logo` category of the pak (pak data size
83,715,183 B; 3 logo movies total 221,319,230 B; all 85 movies 484,012,981 B).

Port package replaces the UE pak/ucas/utoc runtime with a 6,904,240 B PS4 SELF
`eboot.bin` (embedded ELF `a1b86d9f...`, 8,561,560 B) plus PFS content; its 3
boot pins are analysis artifacts derived from original assets (they do not exist
in the original game). The crash chain uses original-like IDs (`Boot.umap`,
`CS_Title_NewGame`, `Movie/Logo/T_PRERENDER_OP_EN.mp4`), and the canonical
uniform720 payload is 85/85 1280x720 transcodes (118,386,369 B) from the original
85 movies; manifest files hash-match. Thus original content identity for the
converted movies is confirmed, but boot verification is a port-internal JSON
contract; PS4 runtime/console equivalence (including logo/movie decode) remains
PENDING and unproven on hardware.

## Changes

- Added `reports/helpers/par14-agent-5.md` (this report).
- Added `reports/evidence/par14/agent-5/`: `pkg_verification.json`,
  `boot_slice_reproduction.json`, `final_readiness_audit.json`,
  `original_vs_port.json`; `boot_case_{A_minus_all3,B_plus_blueprint,C_plus_title,D_plus_video_inventory,positive_canonical_extract}.txt`;
  raw logs `pkg_validate.out`, `pkg_listentries.out`, `audit_uroot2.out`,
  `inspect_eboot.out`, `build_pkg_evidence.out`, `inspect_final2.out`; audit
  scripts `audit_uroot2.py`, `build_pkg_evidence.py`, `build_audit_evidence.py`,
  `inspect_eboot.py`, `inspect_final2.py`.
- No product source changes. No original game binaries/media were committed.

## Verification

Commands run (all Windows PowerShell / Python 3.12 / Node 22 / .NET 8):

1. Gofile fresh download: `node gofile_download.js mIkbc6ge D:\par14-pkg\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
   (guest account POST `https://api.gofile.io/accounts`, contents
   `mIkbc6ge`, `generateWT` from `/js/wt.obf.js`, download with
   `Cookie: accountToken=...`). Output: `http 200 cl 2784952320 ct
   application/x-xar finalhost store-eu-par-22.gofile.io`, `bytes=2784952320
   sha256=c1d9a22a... md5=2ff15c65... elapsed_s=22.9`.
2. `PkgTool.exe pkg_validate <pkg>` rc 0, 28 `[OK]`, 0 FAIL;
   `pkg_listentries` rc 0, 14 entries; `pkg_extract <pkg> D:\par14-pkg\uroot` rc
   0, 422 files / 2,762,823,233 B; `pkg_extractentry <pkg> 9 param_sfo.bin`
   -> 1,076 B `f2d9feb3...`; entry 13 `icon0_png.bin` -> 38,221 B `594aa72c...`.
3. `python audit_uroot2.py` (canonical extract root): `match: 421 mismatch: 0`,
   3 boot pins PASS, 3 manifest copies PASS370, 0 stale manifest files, shaders
   7, movies 85+85, eboot 6,904,240 B `38ff5b9e...`, tokens `C:/Program Files/Git
   count=0`, `/app0/assets/shaders count=1`, `C:/dgps4- count=1`,
   `OpenH264`/`OPENH264` present, `PS4 decode hook factory returned null count=1`.
4. Boot slice on canonical extract: `dg_boot_slice_cli.exe --repo-root
   D:\par14-pkg\uroot\uroot --no-write-outputs --replay-boot-flow --max-ticks
   12000` rc 0, output as §2. Negative cases A/B/C/D rc 1/1/1/0 with the exact
   errors/trace hashes in §2 (raw logs committed).
5. Git/ref audits: ancestry (`git merge-base --is-ancestor`): `5ad3c14a` ->
   `35e15dee` false, `5ad3c14a` -> `a520f1f1` true, `35e15dee` -> `d8d0a25f`
   true, `5ad3c14a` -> `d8d0a25f` false, `d8d0a25f` -> `origin/main` false;
   manifest blob hashes across 5 refs all `1df0c144...` 165,744 B; p95
   components/final_verdict/truth_gate parses as listed in G3; release_metadata
   hashes and reproduce.sh row counts as listed in G5.
6. GitHub API `GET /repos/aminegold2011-crypto/drunken-goddess-ps4/releases/tags/ps4-fake-pkg-v2.1`:
   published `01/01/2027 01:00:42`, tag `35e15dee`, 8 assets; downloaded
   `final_delivery.json` equals local JSON after CRLF normalization (sha matches
   GitHub digest `c0cc0e1b...`).
7. Original cache hashes and ASCII token scan via Python (`inspect_final2.py`):
   sizes/hashes and offsets in §4; `video_inventory.json` logo entry
   `T_PRERENDER_OP_EN.mp4` 83,715,183 B Logo category.
8. Not run: physical PS4 console (none), OpenOrbis PkgTool.Core v0.5.4 (I used
   self-built LibOrbisPkg master `92a4e7f`), Orbis ELF rebuild (no toolchain),
   p16/p20/p34/compile_story re-runs (peer/owner-reported, not independently
   reproduced here).

## Handoff / Next steps

1. **Do not sign RELEASE_READY.** Keep p14/p95 truthful verdict BLOCKED and
   console-PENDING; the user crash fix is host-verified only.
2. On-console PS4 run of `c1d9a22a` (install/boot + crash re-test + all 12
   release_signoff gates) is required before claiming the user crash is fixed.
3. Resolve PS4 movie decode: embed an OpenH264-ON (or other real) decoder build
   and repack/re-verify; note the host boot slice cannot test decode.
4. Regenerate the final gate on the clean final tip and actually update
   `analysis/release_gate/final_verdict.json` / `truth_gate.json` (or correct
   the report/signoff pointers); append the missing p95 gate-results section.
5. Fix release metadata: package-report `param.sfo` header entry hash/coverage,
   `pkg_report_sha256` field semantics, and make `reproduce.sh` repo-relative with
   all 321 extras (including 7 shaders) from in-repo files; commit the canonical
   `370f53cf...` manifest and update repo defaults so rebuilds are self-contained.
6. Merge p93/p95 reports (and any approved fix) to `main` only after signoff;
   update tag provenance so it descends from the declared source, and include
   the p16 post-closure delta `7fbce423` in the next verified build.
7. Normalize `--repo-root` absolute paths in boot-slice failure errors (or
   exclude them from trace hashes) so negative-case trace pins are portable.
