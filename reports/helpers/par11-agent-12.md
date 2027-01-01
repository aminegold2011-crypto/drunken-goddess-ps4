# par11 — P11-B independent recompute of boot pins, uniform720 prerequisites and staging hashes (agent-12 helper)

## Summary

**Verdict: PASS_WITH_NOTES — 82/82 assertions passed, 0 mismatches in P11-B scope, 5 non-blocking notes (formatting/EOL/stale repo defaults).**

I independently re-extracted the canonical single-file PKG (`c1d9a22a…`) with PkgTool, hashed every extracted file from scratch, re-carved the original movies from the original UE5 `.pak`, regenerated the shader manifest with the pinned validator, recomputed the uniform720 `pack_digest` and summary from the manifest records, and reconciled every observed value against the p93 `final_delivery.json`, `package-report.json`, `release_metadata/SHA256SUMS.txt`, `release-manifest.json`, p93 gate artifacts and p95 `official_verify.json`.

- Canonical PKG identity, 422 extracted files, 421/421 staging hashes, 321 extras / 191,388,946 B and 96 bundle assets / 2,564,321,471 B all match the p93 declared pins.
- All 3 boot pins, all 3 uniform720 manifest copies, the 85 loose movie payloads (`movies/` and `assets/video/`), the 85 fresh original movie carves, all 7 shader payloads, and the 5 `SHA256SUMS.txt` entries match.
- No package content mismatch was found. The notes are: two local PkgTool log hashes differ from p93's declared log hashes (same counts/content); the repo default `analysis/bundle/manifest.json` and `analysis/video/prepared_movies_manifest.json` are stale (v1 bundle / action-policy movies) and are **not** packaged; and `final_delivery.shader_manifest_sha256` (`8cfd506e…`) is the CRLF (3,059 B) representation of the LF Git blob (`456d857f…`, 2,954 B) — semantically identical.
- Out of P11-B scope and **not** re-verified here: embedded ELF/oelf hashes, `source_commit`, `openorbis_sha256`, and re-running the p93/p95 remote download/artifact gates (declared 160/160, 64/64 and 63/63 PASS; reconciled only).

Evidence: `reports/evidence/par11/agent12/p11b_pin_recompute.json` (78,853 B, sha256 `90d9f752570d3fc7a061444ab6dea1dc1d44a7617dbea9c7ca06b4d9eac0c949`).
Tool: `tools/ps4/par11/agent12/recompute_p11b_pins.py` (83,124 B, sha256 `85d5d2c1c32694a8cacb562a45540c365216917ae14fe6bd22da9d9b34e69e26`).

## Findings

### Inputs and refs

| Item | Value |
|---|---|
| p93 ref | `origin/agent-51/p93` @ `d8d0a25f634d0058f6997891dc3a73ffde1f6945` |
| p95 ref | `origin/agent-2/p95` @ `a520f1f10b4615923f5560f90e2937974afea171` |
| p95 pinned candidate | `2c594d427ecd8ce812937b0572227aa940326d69` — `official_verify.json` Git blob identical at both commits |
| Canonical PKG working copy | `C:\dgps4-a12\work\par11\pkgs\c1d9a22a_agent38.pkg` (copied from peer agent-38; not re-downloaded from gofile by agent-12) |
| Fresh extract root | `C:\dgps4-a12\work\par11\extract\uroot` (422 files, 2,762,823,233 B) |
| Original media source | `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak` |

### 1. PKG identity and PkgTool results

| Check | Observed | Declared (p93 / p95) | Status |
|---|---|---|---|
| Bytes | 2,784,952,320 | same (`final_delivery.bytes`, p95 `observed`/`expectations`) | MATCH |
| SHA-256 | `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` | same | MATCH |
| MD5 | `2ff15c6578807a96f54cb398f18ca41a` | same | MATCH |
| Magic | `7f434e54` | same | MATCH |
| Canonical filename | `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` | same (`name`/`filename`, p95 observed) | MATCH |
| `pkg_validate` | rc=0, 28 `[OK]`, 0 `[FAIL]` | 28 OK / 0 FAIL | MATCH (log hash note below) |
| `pkg_listentries` | rc=0, 14 entries, `PARAM_SFO` + `ICON0_PNG` present | 14 entries, both flags true | MATCH (log hash note below) |
| `pkg_extract` | rc=0, 422 files / 2,762,823,233 B | p95 422 files | MATCH |

Extract top-level counts: `analysis/` 184, `assets/` 104, `data/` 43, `movies/` 86, `sce_module/` 2, `sce_sys/` 2, `eboot.bin` 1. Extracted `eboot.bin` is 6,904,240 B, sha256 `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`, matching `final_delivery.embedded_eboot_sha256`, `package-report.app.eboot`, p95 `payload.eboot`, and the p93 staging entry.

### 2. Staging hashes and composition

| Check | Observed | Status |
|---|---|---|
| Staging planned files | 423 files, 2,762,861,862 B (sum of `staging.files`) | MATCH |
| Present extract files vs staging | **421/421** sha256+bytes matched, **0 mismatches** | MATCH |
| Staging-only header entries absent from uroot | `sce_sys/icon0.png` 38,221 B `594aa72c…a1510e`; `sce_sys/param.sfo` 504 B `f8b6ad25…a5925a` (emitted as PKG header entries) | EXPECTED |
| Extract-only auto-generated file | `sce_sys/keystone` 96 B `d09eb8ab5f3b700164fc8ad85c54c2acbad71244e942aeedf7e3e7eb56408aac` | EXPECTED |
| Byte accounting | staged 2,762,861,862 − extract 2,762,823,233 = 38,629 = 38,725 − 96 | EXPLAINED |
| Extras (analysis/data/movies/assets-shaders+manifest) | 321 files, 191,388,946 B; 321/321 sha256+bytes match; independent classification of extract yields the exact same 321-file set and byte total | MATCH |
| Extras prefix counts | analysis 184, movies 86, data 43, assets 8 | MATCH p95 |
| Bundle assets | 96 files, 2,564,321,471 B; 96/96 sha256+bytes match; kinds: manifest 1 + pack 10 + loose 85 | MATCH |
| `SHA256SUMS.txt` 5 entries | pkg + package-report.json + build-info.txt + reproduce.sh + release-manifest.json all match (5/5) | MATCH |
| `release-manifest.json` | schema `dg.ps4-release-single/1`, package sha/bytes/magic and 3 metadata file hashes/bytes self-consistent | MATCH |

### 3. Bundle manifest and reference pins

| Item | Observed | Declared | Status |
|---|---|---|---|
| Extracted `assets/manifest.json` | 1,131,680 B, sha256 `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953` | `final_delivery.bundle_manifest_sha256`, p93/p95 `analysis/bundle_v2/manifest.json`, `package-report.bundle.manifest` | MATCH |
| Build / counts | `game-bundle-v2`, 10 packs, 2681 entries (2596 packed + 85 loose) | reference.json counts | MATCH |
| Payload bytes | packs 2,444,803,422 B (10/10 verified) + loose 118,386,369 B (85/85 verified) = 2,563,189,791 B | reference.json totals / package-report budget | MATCH |
| `analysis/bundle_v2/reference.json` | 1,259 B, raw sha256 `11333767ea300b7153ba3d2e4272a03c6361a99ac2940fad1591114e7036c85c` | `final_delivery.bundle_reference_file_sha256` / `package-report.bundle.reference.reference_meta.reference_file_sha256` | MATCH |
| Reference label | `bundle-uniform720-v2` | `final_delivery.bundle_reference_label` | MATCH |
| Aux blobs | `bundle_lock.json` `f5ca5af2…`, `sha256_index.json` `aa97b981…`, `SHA256SUMS` `294a0307…` match reference.json declarations and p93/p95 blobs | reference.json `files` | MATCH |

### 4. Boot pins (3/3 match)

| Pin (inside PKG extract) | Bytes | SHA-256 (observed = p95 `want_sha256` = p93/p95 Git blob = p93 staging) | Status |
|---|---|---|---|
| `analysis/gameplay/blueprint_probe.json` | 119,926 | `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9` | MATCH |
| `analysis/gameplay/extracted/event_scripts/title.json` | 8,457 | `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d` | MATCH |
| `analysis/video/video_inventory.json` | 491,557 | `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817` | MATCH |

### 5. uniform720 prerequisites

- Package contains exactly 3 `prepared_movies_manifest.json` copies: `assets/prepared_movies_manifest.json`, `analysis/video/prepared_movies_manifest.json`, `movies/prepared_movies_manifest.json`. All three are byte-identical: 292,017 B, sha256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`, matching `final_delivery.prepared_movies_manifest_sha256` and p95 `payload.movie_manifests` (`semantic_ok`, `is_uniform720`, not stale).
- Manifest: schema `dgps4.prepared-movies.v1`, policy `uniform720`, 85 records with contiguous indices 0..84.
- `pack_digest_sha256` independently recomputed over ASCII lines `index\taction\tinput_sha256\toutput_sha256\toutput_bytes\n` sorted by index 0..84 = `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa` (matches manifest and p95 parsed pin).
- Recomputed summary matches manifest and p95 `movie_manifest_parsed`: inputs 85, outputs 85, passed 85, failed 0, escalated 0; actions `{transcode: 85}`; output resolutions `{1280x720: 85}`; profiles `{High@L4.0: 85}`; input_bytes 484,012,981; output_bytes 118,386,369.
- Source manifest pin: `analysis/video/extracted_manifest.json` at p93 and p95 is 401,626 B, sha256 `5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b`, matching manifest `source_manifest.sha256` (85 videos). All 85 manifest input sha256/bytes match its records.
- Output payloads: 85/85 `movies/movie_XX.mp4` match manifest output sha256/bytes and exact file set; 85/85 `assets/video/movie_XX.mp4` loose payloads match manifest output sha256/bytes and exact file set.
- Fresh ffprobe + MP4 box scan on all 85 `movies/movie_XX.mp4`: 85/85 are H.264 High@L4.0 (`level=40`) yuv420p 1280x720, AAC-LC 48 kHz stereo where the manifest declares audio (84 have audio, 1 has none), and all have `moov` before `mdat` (faststart). 0 failures.
- **Stale default gap:** p93/p95 repo default `analysis/video/prepared_movies_manifest.json` is the stale action-policy manifest (165,744 B, sha256 `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`, policy `action`, actions 18 copy / 1 remux_faststart / 66 transcode, pack_digest `0ad3fad8…`). It is **not** present in the package; the package pin is `370f53cf…`.

### 6. Original media recomputed from the original `.pak`

- Original `PUKEY_GODDESS_SHOT_TRICK-Windows.pak` is 592,471,391 B, sha256 `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb` — matches `extracted_manifest.json` source pin and `video_inventory.json` source pin.
- Fresh run of `tools/video/extract_videos.py` (with local ffprobe/ffmpeg 9.1 essentials) into `C:\dgps4-a12\work\par11\original_videos` and fresh manifest `original_extracted_manifest.json`:
  - `rc=0`, `extracted=85 bytes=484012981 duration=354.183s`
  - resolutions `{'1320x600': 1, '1920x1080': 18, '2560x1440': 66}`; profile/level `{'High@L4.2': 17, 'Main@L3.1': 1, 'Main@L4.2': 1, 'Main@L5.0': 66}`; fps `{'24/1': 75, '30/1': 10}`; audio `84 AAC LC 48000Hz 2ch`, `1 none`; ps4_actions `18 copy / 1 remux_faststart / 66 transcode`; missing/unreferenced 0.
- Re-hashed all 85 carved original files: total 85 files / 484,012,981 B; **85/85** sha256+bytes equal the uniform720 manifest `input.sha256`/`input.bytes`; **85/85** equal `analysis/video/extracted_manifest.json` movie records; **85/85** equal `analysis/video/video_inventory.json` (boot pin) movie records.
- Regenerated manifest is 396,445 B, sha256 `5533f51e07b4fea14a120cc9aaae39b36ccf8e1f53424cc9ec0ef62b201573f3`; all 85 media records match the pinned source manifest across `filename`, `category`, `pak_path`, `bytes`, `sha256`, `mp4`, `probe`, `ps4`, `ucas_reference` (0 field diffs). Volatile-only differences: `generated_utc`, out-dir `extracted_path`, omitted `decode_check` (`--no-decode-check`), `tool_versions.ffmpeg=null`.

### 7. Shaders (7 payloads + manifest regeneration)

| File (`assets/shaders/…`) | Bytes | SHA-256 (into extract = declared = p95 want) | Status |
|---|---|---|---|
| `clear.frag.sb` | 240 | `be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630` | MATCH |
| `dg_2d.frag.sb` | 340 | `411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192` | MATCH |
| `dg_2d.vert.sb` | 228 | `7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d` | MATCH |
| `dg_scene3d.frag.sb` | 384 | `3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb` | MATCH |
| `dg_scene3d.vert.sb` | 308 | `7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3` | MATCH |
| `tri_static.frag.sb` | 248 | `a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f` | MATCH |
| `tri_static.vert.sb` | 304 | `dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c` | MATCH |

- Regenerated with the pinned p95 `scripts/ps4/opengnm/validate_sb.py` (sha256 `7ebb240104cd99f3bb412f2d5a0025042bafe485f2622ad7b7af06458c9a7b15`) on the extracted shader dir: rc=0, 7 `OK` lines, `validate_sb: 7 shader binary(ies) valid for PS4 target=base (GNM target mode 1)`.
- Regenerated manifest on Windows is 3,059 B with 105 CRLF pairs, sha256 `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2` — exactly `final_delivery.shader_manifest_sha256`. Normalized to LF it is 2,954 B, sha256 `456d857f33c8ecf94d6d97a78d4cf45446190c566bc592d74c337e83b5811073` — exactly the committed `reports/evidence/p92/shader-manifest.json` (and `p92-agent54/final/` copy) blob, and JSON-semantically identical to it (7 entries, all `size`/`sha256` match extract).

### 8. Negative controls

| Control | Result |
|---|---|
| Flip last byte of a boot pin copy (`blueprint_probe.json`) | sha256 becomes `2c610562d4a236a6f666921910edc14811a29ddcc5d499edaf7b57f07b794330` ≠ pinned `f65d1295…`; detection works |
| Stale repo movie manifest (`1df0c144…`, policy `action`) vs package pin (`370f53cf…`) and policy check | rejected by both sha pin and policy |
| Mutate one record output sha256 in a uniform720 copy | recomputed `pack_digest` changes from `a670e088…` to `9c477e8b6d721642200beeaed6201fe6e533c4f33877111123e60860e8baf4f4`; detection works |
| Corrupt `Shdr` magic at offset 0x24 of a `clear.frag.sb` copy | pinned `validate_sb.py` returns rc=1, `FAIL clear.frag.sb: GNM magic 0x8d9b97ac != 0x72646853`, no manifest written |

### 9. Declared-pin reconciliation and diffs

41 reconciliation rows: **32 verified**, **1 verified_with_eol_note** (shader manifest CRLF), **5 not_recomputed_out_of_scope**, **3 declared_only_not_rerun**, **0 mismatches**.

- Not recomputed by P11-B (out of scope, owned by P13-A / release provenance): `final_delivery.embedded_elf_sha256` `a1b86d9f…`, `embedded_elf_bytes` 8,561,560, `embedded_oelf_sha256` `8314eaeb…`, `source_commit` `5ad3c14a…`, `openorbis_sha256` `3c7cd5bb…`.
- Declared remote gates reconciled but not re-run by agent-12: p93 `verify_p30_release_v21_artifact.json` 160/160 PASS (0 errors/warnings), p93 `live_release_verification_v21.json` 64/64 PASS, p95 `official_verify.json` 63/63 PASS (`DELIVERY_DOWNLOAD_PASS`; fresh gofile download of `mIkbc6ge` = `c1d9a22a…`).
- `p95 payload` consistency: `extras_total 321`, `asset_files 96`, `total_files 422`, `extras_counts {analysis:184, movies:86, data:43, assets:8}`, `eboot`, `boot_pins`, `shaders`, `movie_manifests`, and `movie_manifest_parsed` all match my independent recomputation.
- Notes (non-blocking, not package mismatches):
  1. My local `pkg_validate` log (`0ba34f98…`, 1,206 B) hash differs from p93's declared log hash (`5ce99066…`) because of PkgTool/.NET invocation formatting; counts match exactly (28 OK / 0 FAIL).
  2. My local `pkg_listentries` log (`7c4a71d5…`, 857 B) hash differs from p93's declared log hash (`9176dd00…`) for the same formatting reason; entry count 14 and `PARAM_SFO`/`ICON0_PNG` presence match.
  3. p93/p95 repo default `analysis/bundle/manifest.json` is game-bundle-v1 (`2e4720f653ec92861d2d9f07afed606812882a5b48cb08c47b95482b79afd4c8`, 2,633 entries), not the packaged game-bundle-v2 (`e74af7a2…`, 2,681 entries). Packaged manifest matches `analysis/bundle_v2/manifest.json` and extracted `assets/manifest.json`; integrators should not use the repo default path as the release pin.
  4. p93/p95 repo default `analysis/video/prepared_movies_manifest.json` is the stale action-policy manifest (`1df0c144…`), absent from the package; the package pin is uniform720 `370f53cf…`.
  5. Shader manifest sha256 in `final_delivery.json` is CRLF-specific (`8cfd506e…`); comparing it to the LF Git blob (`456d857f…`) without EOL normalization will falsely fail. Verify via CRLF-normalized bytes or regenerate with `validate_sb.py` on Windows.

## Changes

- Added `tools/ps4/par11/agent12/recompute_p11b_pins.py` — deterministic independent recompute/verify script (reads repo git refs, canonical PKG, fresh extract, carved original movies, original pak, optional local ffprobe; writes one small JSON evidence file; commits no game data).
- Added `reports/evidence/par11/agent12/p11b_pin_recompute.json` — full 82-assertion evidence, per-file pin records, reconciliation table, negative controls, notes (78,853 B).
- Added `reports/helpers/par11-agent-12.md` — this report.

No package, original, or extracted game files were committed.

## Verification

Commands run (PowerShell, repo = `C:\dgps4-a12\repo`):

```powershell
# Independent P11-B recompute (82 assertions; includes fresh original-media hash checks,
# 85 ffprobe checks, pinned validate_sb.py regeneration, and negative controls)
python tools\ps4\par11\agent12\recompute_p11b_pins.py `
  --pkg C:\dgps4-a12\work\par11\pkgs\c1d9a22a_agent38.pkg `
  --uroot C:\dgps4-a12\work\par11\extract\uroot `
  --original-videos C:\dgps4-a12\work\par11\original_videos `
  --original-pak C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak `
  --original-manifest-regen C:\dgps4-a12\work\par11\original_extracted_manifest.json `
  --ffprobe C:\dgps4-a12\work\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffprobe.exe `
  --pkg-validate-log C:\dgps4-a12\work\par11\pkg_validate.txt `
  --pkg-listentries-log C:\dgps4-a12\work\par11\pkg_listentries.txt `
  --pkg-extract-log C:\dgps4-a12\work\par11\pkg_extract.log `
  --out reports\evidence\par11\agent12\p11b_pin_recompute.json
# output: P11-B recompute verdict=PASS_WITH_NOTES assertions=82 passed=82 failed=0   (rc=0)
#         evidence=...\reports\evidence\par11\agent12\p11b_pin_recompute.json bytes=78853

# Fresh original-media carve (used by the verifier above)
python C:\dgps4-a12\work\par11\inputs\extract_videos.py `
  --out-dir C:\dgps4-a12\work\par11\original_videos `
  --manifest C:\dgps4-a12\work\par11\original_extracted_manifest.json `
  --ffprobe C:\dgps4-a12\work\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffprobe.exe `
  --ffmpeg C:\dgps4-a12\work\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe --no-decode-check
# output: rc=0; extracted=85 bytes=484012981 duration=354.183s; missing_referenced=0 extracted_unreferenced=0

# PkgTool re-extraction was done with PkgTool.Core.exe (LibOrbisPkg 0.2.231.0) from the local OpenOrbis toolchain
# (pkg_validate rc=0 28 OK / 0 FAIL; pkg_listentries rc=0 14 entries; pkg_extract rc=0 422 files).
```

Verifier assertion distribution (all 82 ok): refs 1, declared 3, pinsource 10, pkg 5, pkgtool 4, extract 2, staging 6, extras 5, assets 3, bundle 7, boot_pin(s) 4, movies 14, original 6, shaders 5, neg 4, release 2, reconcile 1. Evidence JSON re-read after the run confirms `verdict=PASS_WITH_NOTES`, `assertions_failed=0`, `mismatches=[]`, `notes_count=5`.

## Handoff / Next steps

- **P11-B result for the par11 audit:** boot pins (3/3), uniform720 prerequisites (manifest copies, pack_digest, summary, source-manifest pin, 85 input hashes vs fresh original carves, 85 output payloads + ffprobe, 7 shader payloads + validator regeneration) and staging hashes (421/421 present files, 321 extras, 96 bundle assets, 5 SHA256SUMS entries) all **match** the p93/p95 declared pins; **0 diffs in scope**.
- Suggested integrator actions: cite this report/evidence in the P11-B row; note the stale repo defaults (`analysis/bundle/manifest.json` v1, `analysis/video/prepared_movies_manifest.json` action policy) and CRLF sha nuance so no downstream verifier treats them as package defects; leave ELF/oelf/source_commit/openorbis pins and remote gate re-runs to P13-A / p95 ownership.
- Branch: `agent-12/help-par11`; evidence committed under `reports/evidence/par11/agent12/`; report under `reports/helpers/par11-agent-12.md`.
