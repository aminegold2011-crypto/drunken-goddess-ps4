# fix09 — Agent-41 helper report: independent P93-25 final `.pkg` audit + boot-logo / movie-layout original-vs-port audit

## Summary

Two deliverables on helper branch `agent-41/help-fix09`:

1. **P93-25 independent final-package audit (PASS on integrity/delivery).** I re-downloaded the public v2.1 single-file package from gofile, verified it with `verify_delivery_download.py --mode final` (73/73 checks PASS), re-ran OpenOrbis PkgTool (`validate` 28 OK / 0 FAIL, `listentries` 14 entries), extracted and re-hashed all 422 uroot files, reconciled them against the declared `package-report.json` staging (423 files, 421 common files byte-identical), independently re-parsed the packaged bundle manifest (`e74af7a2…`), 10 packs, 85 loose movie payloads, 7 shaders, PARAM.SFO, and re-derived the fSELF chain (`drunken_goddess.elf a1b86d9f…` → `repro2.oelf 8314eaeb…` / `repro2.eboot.bin 38ff5b9e…` byte-exact; alternate input path differs, proving path-dependent fSELF with exactly one embedded build-host path in `eboot.bin` at `0x65c1a9`). A single stdlib script reproduces the whole audit: **84/84 integrity checks PASS**.

2. **fix09 original-vs-port audit (OPEN GAPS in shipped v2.1 and in owner branch `28aa3efd`).** The v2.1 package is internally consistent and matches its declared metadata, but it does **not** yet satisfy the fix09 acceptance criteria:
   - `/app0/movies` (85 mp4, 118,386,369 B) is duplicated byte-for-byte at `/app0/assets/video` (85 mp4, 118,386,369 B) and `prepared_movies_manifest.json` (292,017 B) is shipped 3 times → **118,970,403 B** of pure duplicate overhead; bundle loose entries `video/movie_XX.mp4` + `validate_loose_on_mount = true` in `src/runtime/app_assets.cpp:126` are the root cause that keeps the duplicate path required.
   - Original `BCS_BootNoticeWidget::GetLocalizedLogoMovie` (`0x144e488c0`, original exe disassembled) selects JP/SC by **case-insensitive prefix**: `ja*` → JP, `zh-Hans*` → SC, exact ci `zh-CN`/`zh-SG` → SC, else EN. Port `src/gameplay/boot_sequence.cpp:132-143` is exact-only (`ja` / `zh-Hans`), so **12 of 28** tested culture codes mismatch the original (`ja-JP`, `ja_JP`, `japanese`, `jaX`, `zh-Hans-CN`, `zh-hans-cn`, `zh-CN`, `zh-cn`, `ZH-CN`, `zh-SG`, `zh-sg`, `ZH-SG` all fall back to EN in the port; original gives JP or SC).
   - `data/config/boot_config.json` `logo_media.movies` metadata hashes/bytes still describe the **original 1920×1080 High@L4.2 inputs** (`3fa30081…`/83,715,183 B EN; `d71372d4…`/83,685,215 B JP; `a9d4badb…`/53,918,832 B SC), not the packaged 720p payloads (`6badd1ba…`/20,567,661 B; `a72717ad…`/20,693,764 B; `bf404489…`/20,171,956 B). The packaged 720p logos keep the original 973 frames, 24/1 fps, 40.541667 s, 1902 AAC-LC packets 48 kHz stereo, no ctts, faststart — the **container/timing parity is intact**; only resolution/profile differ by the uniform720 policy and the boot metadata points at the original inputs.
   - Boot playback is still metadata-only: `ConvertedBootMediaPlayer` sets `payload_present = false` (`src/bootslice/boot_slice.cpp:1241`) and `play()` (`:1295-1339`) only matches a URI against 3 metadata records and runs an elapsed timer; it never opens or decodes an MP4. The shipped ELF contains **zero** `Wels*`, `avcodec_*`, `avformat_*` symbol strings, plus `PS4 decode hook factory returned null` and `DG_VIDEO_ENABLE_OPENH264=OFF…`, so neither OpenH264 nor FFmpeg software decode was compiled in (P01-E / M8 still open; console playback PENDING).

Owner branch `origin/agent-1/fix09` is still at `28aa3efd` and only contains the canonical `prepared_movies_manifest.json` (`370f53cf…`), `prepare_movies.py` determinism, `build_movie_pack.py` and test updates — none of the single-layout packaging/runtime changes or boot-logo selector/decoder fixes are in it yet.

## Findings

### A. Final v2.1 package identity and delivery (PASS)

| Item | Observed |
|---|---|
| Package | `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,784,952,320 B, magic `7f434e54` |
| SHA-256 | `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` |
| MD5 | `2ff15c6578807a96f54cb398f18ca41a` |
| Download audit | `verify_delivery_download.py --mode final`: verdict `DELIVERY_DOWNLOAD_PASS`, 73/73 checks |
| PkgTool | `validate`: 28 `[OK]` / 0 FAIL (incl. header/content/game/param/PFS/body digests + 2 signatures); `listentries`: 14 entries |
| uroot | 422 files, 2,762,823,233 B (analysis 184, assets 104, data 43, movies 86, sce_module 2, sce_sys 2, eboot.bin 1) |
| Staging reconciliation | Declared staging 423 files; 421 common files match byte-exact; staged-only `sce_sys/icon0.png` (matches PKG ICON0 entry, 38,221 B) + generated `sce_sys/param.sfo` (504 B `f8b6ad25…`); package-only `sce_sys/keystone` (96 B `d09eb8ab…`) |
| PKG PARAM.SFO | 1,076 B `f2d9feb3…`, 12 keys: `TITLE_ID=DGOD00001`, `TITLE=Drunken Goddess Reflux`, `APP_VER=VERSION=1.00`, `CONTENT_ID=IV0000-DGOD00001_00-DRUNKENGODDESS00`, `APP_TYPE=1`, `CATEGORY=gd`, `PUBTOOLVER=42532864`, `PUBTOOLINFO=c_date=20270101,img0_l0_size=2656,…` |
| Playgo entries | `playgo_manifest.xml` 368 B `b4d0036b…`, `playgo_chunk.dat` 416 B |
| Source commit | `5ad3c14af19980e608cbaf7f840f82773c52d967` (in declared `final_delivery.json` / `reproduce.sh`) |
| Single-file flags | `reproduce.sh`: `PS4_PACKAGE_MODE='full'`, `PS4_SPLIT_RELEASE='0'`; `final_delivery.json`: `single_file=true`, `split_release="0"`; 0 secret-pattern hits |

Staging kinds: 314 extra, 85 loose, 10 pack, 7 shader, 3 toolchain-sample, 1 app, 1 icon, 1 manifest, 1 generated-sfo = 423. Extras prefixes: analysis 184, movies 86, data 43, assets 8.

### B. fSELF provenance and non-hermetic eboot (PASS integrity; disclosure finding)

- Declared ELF `C:\dgps4-a41\work\p93\declared\drunken_goddess.elf`: 8,561,560 B, `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`, ELF64 x86-64 ET_DYN, entry `0xb9b98`, 9 phdrs / 562 shdrs, 0 `C:/` or `C:\` or `dgps4-` strings, 0 secret hits; only toolchain/other `src/*` strings (`src/DwarfInstructions.h`, `src/DwarfParser.h`, `src/cxa_demangle.cpp`, `src/demangle/ItaniumDemangle.h`, `src/gameplay/bar_rules.cpp`, `src/render/ps4/ps4_gcm_hooks.cpp`, `src/render/ps4/ps4_vulkan_hooks.cpp`) — no runtime/boot source-path leak.
- Reproducing `create-fself` from the original declared path `C:\dgps4-a30\work\p93_a44_final_p95p87\out\drunken_goddess.elf` yields `repro2.oelf` 8,797,320 B `8314eaeb…` and `repro2.eboot.bin` 6,904,240 B `38ff5b9e…`, **byte-identical** to packaged `eboot.bin` and declared oelf. Re-running from `C:\dgps4-a41\work\p93\declared\drunken_goddess.elf` yields different `repro.oelf 91bd3156…` / `repro.eboot.bin 65fd2dff…`.
- Cause: `eboot.bin` embeds the build-host input path `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf` at byte offset `0x65c1a9` (one occurrence; `dgps4-` count 1 in eboot vs 0 in ELF). `create-fself` is not path-hermetic; the package's eboot can only be reproduced bit-exact from the original build path (or with the path scrubbed/relocated). No secret leak, but it is a reproducibility/disclosure note for P93 owners.

### C. Bundle / shaders / declared metadata

- `assets/manifest.json` in package = declared `bundle_manifest.json`: 1,131,680 B `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953`, schema `dg.asset-manifest/1`, 10 packs, 2,681 entries inclusive of 85 loose entries. Declared `bundle_reference.json`: 1,259 B `11333767…`, label `bundle-uniform720-v2`, build_id `game-bundle-v2`, budget 2,684,354,560.
- All 10 pack files match manifest sha/bytes; pack bytes 2,444,803,422. All 85 loose payloads match sha/bytes; loose bytes 118,386,369. Total 2,563,189,791 B, headroom 121,164,769 B (compliant). Loose paths are `video/movie_00.mp4` … `video/movie_84.mp4`, i.e. resolved under `/app0/assets/video` by the mount/registry path.
- 7 shaders (`assets/shaders/*.sb`) match `shader-manifest.json` sha/size in both uroot and staging: `clear.frag.sb` 240 B `be391a2b…`, `dg_2d.frag.sb` 340 B `411de9fa…`, `dg_2d.vert.sb` 228 B `7a93aa8f…`, `dg_scene3d.frag.sb` 384 B `3bde9545…`, `dg_scene3d.vert.sb` 308 B `78423400…`, `tri_static.frag.sb` 248 B `a85b5ac8…`, `tri_static.vert.sb` 304 B `dbc2c7f4…`.
- Shader-manifest pin nuance: declared build-time hash `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2` (3,059 B) is the **CRLF** form; the committed git copy in `reports/evidence/p92/shader-manifest.json` is LF-normalized (2,954 B, `456d857f…`). Re-expanding LF→CRLF reproduces `8cfd506e…` at 3,059 B, so content and declared hash are consistent; the git copy lacks a `-text` pin while `release-manifest.json`/`.gitattributes` only pin `reports/evidence/p93/release_metadata/**`. Recorded as an `evidence_notes` check (0/1), not an integrity failure.

### D. Movie layout duplication and prepared manifest (integrity PASS, fix09 layout OPEN)

- `prepared_movies_manifest.json` is present 3× at `assets/prepared_movies_manifest.json`, `analysis/video/prepared_movies_manifest.json`, `movies/prepared_movies_manifest.json`; all three are 292,017 B `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` (the stale `1df0c144…` manifest is absent from the package). 2 redundant copies = 584,034 B.
- Manifest schema `dgps4.prepared-movies.v1`, task `e10`, policy `uniform720`, output prefix `/app0/movies`, names `movie_00..84.mp4`; 85 entries index 0..84, all `action=transcode`; summary inputs 85 / outputs 85 / passed 85 / failed 0 / escalated 0; input_bytes 484,012,981 → output_bytes 118,386,369; 1280x720 ×85; High@L4.0 ×85; `pack_digest_sha256=a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa` (independently recomputed from `index\taction\tinput_sha\toutput_sha\tbytes\n` lines → matches); wall_seconds 14.341.
- Both `movies/movie_XX.mp4` (85 files, 118,386,369 B) and `assets/video/movie_XX.mp4` (85 files, 118,386,369 B) exist and are byte-identical pair-for-pair (85/85). Every manifest output sha/size matches both directories.
- **Duplicate payload + manifest overhead = 118,386,369 + 584,034 = 118,970,403 B** in the shipped package and in declared staging (`staging.assets`: 10 packs + 85 loose + 1 manifest; `staging.extras`: 86 under `movies/`, 8 under `assets/`, incl. `assets/prepared_movies_manifest.json`).
- Root cause to fix for single-layout: bundle manifest still declares 85 loose entries `video/movie_XX.mp4` (under `/app0/assets`), and `src/runtime/app_assets.cpp:126` sets `options.validate_loose_on_mount = true`, so removing `/app0/assets/video` breaks loose-on-mount validation unless the bundle manifest relocates the loose entries to `../movies/` (or `movies/...`) or the runtime/validator accepts `/app0/movies` as the loose root. `scripts/ps4/package_full.py` in p95 explicitly stages `assets/video/*.mp4  # every manifest loose entry` and `ALLOWED_EXTRA_STAGE_PREFIXES = ("assets/", "movies/")`; the fix09 owner branch does not touch either file.
- In-tree main manifest (`c51e2131`, this helper's base): 165,744 B `1df0c144…` (stale). Owner branch `origin/agent-1/fix09` @ `28aa3efd`: 292,017 B `370f53cf…` (canonical) but touches only `.gitattributes`, `analysis/release_gaps.json`, `analysis/video/prepared_movies_manifest.json`, `analysis/video/video_fragment*.json`, `tests/assets/test_build_movie_pack.py`, `tools/ps4/{build_movie_pack.py,prepare_movies.py}`.

### E. Boot logo original-vs-port comparison

**Original exe (read-only cache)** `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`: 151,393,064 B, `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`.

- Function `BCS_BootNoticeWidget::GetLocalizedLogoMovie`: VA `0x144e488c0`, RVA `0x4e488c0`, file offset `0x4e47ec0`, 0x15b bytes, bytes sha256 `e203c0894651d0707ec5467483ebe5c3ab105f9fd9c46e330d1d14c6846df220`. Disassembly in `reports/evidence/fix09/agent41/original_logo_selector_0x144e488c0_disasm_agent41.txt` (generated by `tools/ps4/p93/agent41/disasm_original_logo_selector.py`, capstone).
- Decoded rule: call `0x14117b870` with (`r9d=1`, `"ja"`, len 2) → on true, load `[rdi+0x348]` (JP); else call with (`r9d=1`, `"zh-Hans"`, len 7) → on true load `[rdi+0x358]` (SC); else `0x1411a8eb0` full comparison vs `"zh-CN"` then `"zh-SG"` → on match load `[rdi+0x358]` (SC); else load `[rdi+0x350]` (EN). If selected JP/SC pointer is null, falls back to EN. `0x14117b870` dispatches `r9d==1` to `0x1411a9210` (ASCII-ci n-compare, uses lowercase table `0x14693a280`); `0x1411a8eb0` is full ASCII-ci equality. UTF-16 literals verified: `"ja"` @ `0x14719cfd4`, `"zh-Hans"` @ `0x14793aac0`, `"zh-CN"` @ `0x14793db88`, `"zh-SG"` @ `0x14793db98`, empty FString @ `0x146922a20`.
- Original logo payloads parsed directly from the original `.pak` (`video_inventory.json` data offsets; all 85 manifest input slices re-hashed from pak and matched):

| Logo | pak data offset | bytes | sha256 | ISO-BMFF video | audio | boxes |
|---|---|---|---|---|---|---|
| `T_PRERENDER_OP_EN` | 292,827,189 | 83,715,183 | `3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423` | 1920×1080 avc1 High@L4.2 (`0164002a`), 973 frames, 24/1 fps, 40.541667 s, no ctts | mp4a AAC 2 ch 48 kHz, 1902 packets, 40.576 s | ftyp(mp42), moov, uuid, free, mdat |
| `T_PRERENDER_OP_JP` | 376,543,285 | 83,685,215 | `d71372d4e483d77fd1582645b803f3b211ab374acb88a4b33c1e3f9bb267ca57` | same | same | same |
| `T_PRERENDER_OP_SC` | 460,228,661 | 53,918,832 | `a9d4badb1d4dcdb2698e224b5076de2b89723ca939bb36353a4e62d1b98f8d0a` | same | same | same |

`movie_seconds` of the original files is 40.576 s (mvhd timescale 90000, duration 3,651,840); the video media is 973 frames @ 24 fps = 40.541667 s, matching `boot_config.json` `logo_media.movie_duration_seconds` and `timing_seconds.logo_fallback_duration_seconds` (40.541667). All 85 packaged outputs were parsed with the same independent ISO-BMFF parser: all 1280×720 High@L4.0, faststart, 0 ctts, frames/fps/duration equal manifest outputs.

- **Packaged 720p logos** (`movies/movie_68/69/70.mp4`, duplicated under `assets/video`): 1280×720 High@L4.0, 973 frames, 24/1 fps, 40.541667 s, no ctts, faststart, mp4a 2 ch 48 kHz 1902 packets, movie_seconds 40.541667, boxes `ftyp, moov, free, mdat` (no uuid box). Sizes/hashes: EN 20,567,661 B `6badd1bab26d38f4eab30940a8072e08a762934caefb61b3c0c20e00cfbfce05`; JP 20,693,764 B `a72717add20866128a0219047f292f5e34e5db8504f56dc6d4716647060aa974`; SC 20,171,956 B `bf4044890a1fde39b86eb8e1f38105e112997eb3736e4539171bbbe66e0b600a`.
- **Language selector matrix** (28 inputs): original rule vs port source (`boot_sequence.cpp:136-139`, exact ci) match on 16/28; mismatches: `ja-JP`, `ja_JP`, `japanese`, `jaX` (original JP, port EN) and `zh-Hans-CN`, `zh-hans-cn`, `zh-CN`, `zh-cn`, `ZH-CN`, `zh-SG`, `zh-sg`, `ZH-SG` (original SC, port EN). `data/config/boot_config.json` `logo_variant_for_language` has only 15 canonical codes (`ja`→JP, `zh-Hans`→SC, rest EN) — it encodes the exact-only UI texture switch (`WB_Title_Logo.Update Image`, `NotEqual_StriStri`), not the original boot-movie prefix rule.
- **boot_config stale metadata**: `logo_media.movies.{EN,JP,SC}` bytes/sha256 still equal the original 1080p inputs (table above), while the packaged files are 720p (table above): `match=false` for all three. `logo_media.movie_duration_seconds` = 40.541667, `notice_timeline.total_seconds` = 5.5 (fade_in 0.5, hold 4.5, fade_out 0.5), `timing_seconds` fade_in 0.25 / hold 0.75 / splash 0.1 / load_timeout 10.0 / logo_fallback 40.541667 — these timing constants match the original duration evidence.

### F. Boot playback runtime and decoder (OPEN, console PENDING)

- `src/bootslice/boot_slice.cpp:1241-1244`: `ConvertedBootMediaPlayer` sets `info.payload_present = false`, detail `"metadata verified from video_inventory.json + boot_config.json; MP4 payload is original media and not committed"`.
- `src/bootslice/boot_slice.cpp:1295-1339`: `play()` validates `metadata_ok`, finds a matching metadata URI among the 3 entries, sets `duration` from metadata/fallback, `elapsed=0`, `status=Playing`; `update()` (from `:1341`) advances elapsed time. No file open, no demux, no decode, no texture upload.
- `src/runtime/video_service.cpp:318-322`: PS4 preload calls `dg::video::createPs4VideoDecodeHook()`; if null → error `"video preload failed: PS4 decode hook factory returned null"`. Shipped p95 `src/video/ps4_decode_hook.cpp:98-115` returns `nullptr` when neither software/hardware backend is compiled; `ps4_openh264_hook.cpp:544-547` and `ps4_ffmpeg_hook.cpp:659-662` return `nullptr`/`false` when their macros are off.
- Shipped declared ELF token evidence (ELF and eboot agree): `WelsCreateDecoder` 0, `Wels` 0, `avcodec_` 0, `avformat_` 0, `avcodec_open2` 0, `avformat_open_input` 0, `FFmpeg avcodec_open2 failed` 0, `FFmpeg avformat_open_input failed` 0; `PS4 decode hook factory returned null` 1; `DG_VIDEO_ENABLE_OPENH264=OFF…` 1; `no software decoder (FFmpeg or OpenH264) is built` 1; `PS4 decode hook open failed` 1. Conclusion: **no real software decoder is linked in the final v2.1 ELF**; boot logo/video playback on PS4 cannot decode any frame in this build. This is the P01-E/M8 blocker already tracked — fix09 must not claim boot logo playback parity is closed on console.

## Changes

Only new files added on `agent-41/help-fix09` (no edits to product code, board, other agents' reports, or original game artifacts):

- `tools/ps4/p93/agent41/audit_p93_final_pkg.py` — self-contained stdlib audit script (PE/SELF/ELF checks, ISO-BMFF box parser, PARAM.SFO parser, original-pak slice re-hash, bundle/shaders/manifests/staging reconciliation, fSELF repro comparison, ELF/eboot token scan, original exe literal/function checks, language matrix, fix09 parity checks). Exit 0 when integrity passes; `--strict` also requires fix09 parity checks (currently exits 1 due to the 12 open gaps).
- `tools/ps4/p93/agent41/disasm_original_logo_selector.py` — capstone-based extractor/disassembler for `0x144e488c0` + helpers `0x14117b870`, `0x1411a9210`, `0x1411a8eb0` from the original exe cache.
- `tools/ps4/p93/agent41/write_fix09_evidence.py` — derives the compact fix09 evidence JSON from the audit JSON (stdlib only).
- `reports/evidence/p93/agent41/` — `agent41_p93_final_audit.json` (58,397 B, 99 checks), `agent41_delivery_download.json` (25,294 B), `agent41_pkg_validate.txt`, `agent41_pkg_listentries.txt`, and `declared/` byte-exact copies of p95 release metadata (`release-manifest.json`, `package-report.json`, `build-info.txt`, `reproduce.sh`, `SHA256SUMS.txt`, `bundle_manifest.json`, `bundle_reference.json`, `shader-manifest.json`, `final_delivery.json`).
- `reports/evidence/fix09/agent41/` — `original_logo_selector_0x144e488c0_disasm_agent41.txt` (8,449 B), `boot_logo_parity_agent41.json` (24,931 B).

## Verification

All commands run on this RDP (agent-41) on 2027-01-01; original files read only from `C:\dgps4-cache\original`, final package/extracts kept under `D:\work\p93_agent41\`.

```powershell
# fresh gofile download + declared metadata check (mode final)
python tools\ps4\verify_delivery_download.py --mode final --out D:\work\p93_agent41\delivery\...
# -> verdict DELIVERY_DOWNLOAD_PASS, 73/73 checks, pkg sha256 c1d9a22a..., 2,784,952,320 B
# PkgTool.Core.exe validate / listentries ($env:DOTNET_ROLL_FORWARD='Major'; $env:DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1')
# -> 28 [OK] / 0 FAIL; 14 entries
# create-fself repro from original path vs alternate path under D:\work\p93_agent41\repro\
# -> repro2.oelf 8314eaeb... (8,797,320 B), repro2.eboot.bin 38ff5b9e... (6,904,240 B) byte-exact
#    repro.oelf 91bd3156... / repro.eboot.bin 65fd2dff... different (path-dependent)

cd C:\dgps4-a41\repo
python tools\ps4\p93\agent41\audit_p93_final_pkg.py
# -> verdict=PASS_INTEGRITY fix09_parity=OPEN_GAPS checks=86/99 integrity_failed=0 parity_failed=12
#    out=reports\evidence\p93\agent41\agent41_p93_final_audit.json bytes=58397
python tools\ps4\p93\agent41\audit_p93_final_pkg.py --strict --out <temp>
# -> same verdict, exit code 1 (strict fails on the 12 open fix09 parity gaps)
python tools\ps4\p93\agent41\disasm_original_logo_selector.py
# -> wrote reports\evidence\fix09\agent41\original_logo_selector_0x144e488c0_disasm_agent41.txt (8449 B)
#    function_sha256=e203c0894651d0707ec5467483ebe5c3ab105f9fd9c46e330d1d14c6846df220
python tools\ps4\p93\agent41\write_fix09_evidence.py
# -> wrote reports\evidence\fix09\agent41\boot_logo_parity_agent41.json (24931 B) parity_failed=12/14 mismatch_codes=12
```

Check breakdown in `agent41_p93_final_audit.json` (`sha256 e9589a9b4af5e3b652992b139d5792675f80f850d859167b5ff356347b80bc9b`): `integrity` 84/84 PASS; `evidence_notes` 0/1 (shader-manifest git LF vs build CRLF); `fix09_parity` 2/14 PASS, 12 FAIL:
`single_app0_movies_layout`, `no_duplicate_loose_movies_in_staging`, `single_prepared_manifest_copy`, `bundle_manifest_no_loose_video_entries`, `in_tree_prepared_manifest_canonical`, `boot_logo_language_rule_matches_original`, `boot_config_logo_map_covers_original_culture_variants`, `packaged_logo_payload_matches_original_encoding`, `boot_config_logo_hashes_match_packaged_payloads`, `boot_media_player_opens_decodes_packaged_mp4`, `package_elf_has_real_ps4_video_decoder`, `runtime_validate_loose_on_mount_disabled`.
The 2 passing parity checks are `packaged_logo_duration_frames_fps_match_original` (973 f / 24-1 fps / 40.541667 s / AAC stereo 48 kHz / faststart / no ctts preserved in the 720p outputs) and `boot_logo_timing_matches_original` (40.541667 s fallback + 5.5 s notice timeline).

Evidence file hashes: `boot_logo_parity_agent41.json 37c998b69f5355dec7905d21e7dcdaa7760aabdc14bcbf866f7420c292f3f33b`; `original_logo_selector_0x144e488c0_disasm_agent41.txt 1f832aa43c727d773b651b745b7c944dd232e2de96a73a816854ea32338f7ecb`; `agent41_delivery_download.json e8a607f7357daba617769a2998638ebfedd644f1cf9849d91dc100a2e8278563`.

## Handoff / Next steps

For fix09 owner (agent-1) — concrete items still missing from `28aa3efd`:

1. **Single `/app0/movies` layout:** drop the 85 `assets/video/movie_XX.mp4` loose entries + `assets/prepared_movies_manifest.json` + duplicate `analysis/...`/`assets/...` manifest copies from staging/package (keep one manifest location agreed with runtime lookup, canonical `370f53cf…`). Update `analysis/bundle_v2` manifest/reference/lock (loose entries must resolve under `/app0/movies`, e.g. relpath `../movies/movie_XX.mp4` or relocate loose root), rerun `bundle_v2` budget checks, and update `scripts/ps4/package_full.py` staging projection (p95 still stages `assets/video/*.mp4`). Then either backport the `validate_loose_on_mount = false`/loose-root change (p95 `src/runtime/app_assets.cpp:126`, `asset_registry.{h,cpp}`) or make the registry resolve loose entries against `/app0/movies`; add a test proving boot flow lookup of `movie_68/69/70.mp4` under `/app0/movies` with `/app0/assets/video` absent. Expected saving: 118,970,403 B (118,386,369 payload + 584,034 manifest copies).
2. **Boot logo language selector:** replace exact-only `logo_variant_for_language` with the original `GetLocalizedLogoMovie` rule (ci prefix `ja`→JP, ci prefix `zh-Hans`→SC, ci equal `zh-CN`/`zh-SG`→SC, else EN, null JP/SC→EN); update `data/config/boot_config.json` map/docs and tests with the 28-code matrix (or at least the 12 mismatch codes above; a22 already drafted a candidate on `agent-22/help-fix09`).
3. **Boot config media metadata:** either point `logo_media.movies` at the packaged 720p outputs (bytes/sha256/resolution/profile of `movie_68/69/70.mp4`) or explicitly split original-source metadata vs packaged-output metadata (`video_inventory.json` stays original-only), and update `ConvertedBootMediaPlayer` validation accordingly so the config does not claim 1080p hashes for 720p files. Keep the 40.541667 s / 5.5 s timing constants.
4. **Real boot decode / playback (P01-E/M8):** `ConvertedBootMediaPlayer` must open the packaged `/app0/movies/movie_XX.mp4` and drive the PS4 video decode path with real frame presentation. Build the PS4 ELF with a real decoder (`DG_VIDEO_ENABLE_OPENH264=ON` via `scripts/ps4/ci/build-openh264.sh` or FFmpeg ON) and verify the ELF contains `Wels*`/`avcodec_*` and no longer embeds only the null-factory path; until then, boot logo playback parity is **console PENDING**, not closed.
5. **Release hygiene:** canonicalize the in-tree manifest on main (`370f53cf…`), pin build-time shader-manifest bytes (or record CRLF/LF hash explicitly in `release-manifest.json`/`.gitattributes`), and note the non-hermetic `eboot.bin` embedded input path at `0x65c1a9` (`create-fself` reproducibility only from the original build path; consider a deterministic build-root scrub before final release).

For P93/p95 owners: the v2.1 package integrity chain is verified independently (84/84 checks, `agent41_p93_final_audit.json`); if a new package is cut after fix09, re-run `python tools/ps4/p93/agent41/audit_p93_final_pkg.py --strict` with updated expected hashes and it should reach `fix09_parity=PASS` once items 1–4 are actually in the shipped payload.
