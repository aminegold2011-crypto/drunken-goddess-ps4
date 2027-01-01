# p93 — agent-60 helper: independent canonical v2.1 PKG verification, clean ELF rebuild and boot-slice proof

## Summary

Helper slice on p93 (branch `agent-60/help-p93`): independently verify the canonical fixed
single-file PKG v2.1 built by agent-44 and uploaded by agent-25
(`IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,784,952,320 B, sha256
`c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`), prove the two
user-reported crash root causes are absent, prove the embedded ELF is a byte-reproducible
build from source, and prove the extracted payload boots to title on the host boot-slice
runtime (with a negative control that reproduces the interim crash shape).

Outcome — canonical v2.1 **PASSES all 62 independent fail-closed checks** (fresh download
from the authoritative gofile link, fresh PkgTool extract, payload/manifest/bundle checks,
ELF/eboot token scan, embedded-ELF proof, negative controls):

- Fresh download: 67/67 checks, sha256 `c1d9a22a...`, 2,784,952,320 B, md5 `2ff15c6578807a96f54cb398f18ca41a`.
- My verifier: **62/62 PASS** (`PASS checks=62/62 failed=0 elapsed=33.16s`).
- Clean rebuild from `5ad3c14a` (clean worktree, OpenOrbis v0.5.4, OpenGNM, clang 20.1.8,
  `DG_RENDER_PS4_GNM=ON`, `DG_PS4_SHADER_DIR=/app0/assets/shaders`) produced an ELF **byte-identical**
  to the canonical pin `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
  (8,561,560 B).
- Host boot-slice on the freshly extracted uroot: `ok=true reached_title=true ticks=2482
  trace_hash=f476557f2ade1144 assets=12/12 logo_played=true`.
- Negative control (remove the 3 `/app0` boot files): `ok=false ticks=1
  error_code=AssetMissing error="AssetMissing: missing asset: Boot.umap" trace=8aa089cfd8f274bd`
  — exactly the interim-PKG failure shape.
- Not verified / open: PS4 console hardware boot is **console-PENDING** (no PS4 hardware);
  canonical ELF is compiled with `DG_VIDEO_ENABLE_OPENH264=OFF` (movie decode gap, not a
  boot/title crash cause — owner decision pending); `build-info.txt` does not record a source
  commit (byte-identical rebuild from `5ad3c14a` independently closes that provenance gap).

## Findings

### 1. Canonical identity (fresh re-download, not trusted from prior evidence)

`work/a60-pkg/verify_delivery_download.py` (agent-38 v1.3.0) against the authoritative link
`https://gofile.io/d/shdjU7So` (code `RaahfQic`), downloading to `work/a60-pkg/delivery/`:

- `DELIVERY_DOWNLOAD_PASS mode=final checks=67/67 failed=0 sha256=c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 bytes=2784952320 elapsed=47.16s`
- Download: HTTP 200, host `store-eu-par-22.gofile.io`, `content_type=application/x-xar`,
  `last_modified=Fri, 01 Jan 2027 00:39:47 GMT`, md5 `2ff15c6578807a96f54cb398f18ca41a`, magic `7f434e54`.
- PkgTool.Core 0.2.231.0: `pkg_validate` 28 OK / 0 FAIL, `pkg_listentries` 14 entries,
  fresh `pkg_extract` 422 files.
- Evidence: `reports/evidence/p93/agent60/a60_fresh_download_delivery.json` (+ `a60_fresh_download_delivery_output.txt`).

### 2. Both crash root causes are absent from the canonical PKG (fail-closed proof)

User-crash interim `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` (2,783,248,384 B, sha256
`6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`, ELF `d6942f9a...`) had:

1. **Host-mangled default shader dir** `C:/Program Files/Git/app0/assets/shaders` in the ELF
   (GNM `load_stage` shader dir fails) instead of console `/app0/assets/shaders`.
2. **Missing 3 `/app0` boot files** (`blueprint_probe.json`, `title.json`,
   `video_inventory.json`), causing `AssetMissing Boot.umap`.

Measured token scan on the canonical ELF `a1b86d9f` and extracted eboot `38ff5b9e` vs rejected
controls `d6942f9a` (interim) and `be81fbd2` (bad fixed attempt):

| binary | sha256 (12) | NUL-wrapped `/app0/assets/shaders` | plain substring | `Program Files` | drive-letter path tokens |
|---|---|---|---|---|---|
| canonical ELF `a1b86d9f.elf` | `a1b86d9f9535` | **1** (at `0x5459b5`) | 1 | 0 | 0 |
| canonical eboot | `38ff5b9ef735` | **1** (at `0x5452f5`) | 1 | 0 | 1 (only the create-fself `-in` path at `0x65c1a9`: `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`) |
| control `d6942f9a.elf` | `d6942f9ad438` | **0** | **1 (fooled!)** | 1 | 2 |
| control `d6942f9a.eboot.bin` | `7922a2a2d695` | **0** | **1 (fooled!)** | 1 | 3 |
| control `be81fbd2.elf` | `be81fbd26f89` | **0** | **1 (fooled!)** | 1 | 1 |
| control `be81fbd2.eboot.bin` | `2f68c5f5cb12` | **0** | **1 (fooled!)** | 1 | 2 |

Key insight: a plain substring count of `/app0/assets/shaders` is **1 for both the clean and
the mangled binary** (the host prefix still contains the substring). My verifier therefore
requires the token to be NUL-bounded on both sides, requires `plain == NUL-wrapped ==
NUL-bounded == 1`, bans `Program Files` / `Git/app0`, requires `DG_PS4_SHADER_DIR` present,
and enforces a drive-letter token allowlist (none in ELF; only the exact create-fself input
path in eboot). Machine-code coincidences such as the 2 bytes `F:\` followed by non-path
bytes in the canonical ELF are not classified as a drive path because the regex requires a
path character after the slash (covered by unit tests).

Boot files present in canonical uroot (all 3 pinned, byte-exact):

- `analysis/gameplay/blueprint_probe.json` — 119,926 B, `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9`
- `analysis/gameplay/extracted/event_scripts/title.json` — 8,457 B, `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d`
- `analysis/video/video_inventory.json` — 491,557 B, `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`

### 3. Embedded-ELF proof (eboot is fSELF, not the ELF)

The canonical ELF has 4 file-backed `PT_LOAD` segments; each is embedded in the extracted
`eboot.bin` as follows (`verify_embedded_elf()`):

| PT_LOAD | ELF offset | filesz | eboot offset | proof |
|---|---|---|---|---|
| 0 | `0x4000` | 5,001,232 | `0x3940` | full byte-exact |
| 1 | `0x4c9010` | 1,491,400 | `0x4c8950` | full byte-exact |
| 2 | `0x638000` | 116,304 | `0x637a60` | full byte-exact |
| 3 | `0x658000` | 17,496 | `0x657a60` | first `0x4000` bytes byte-exact; trailing ORBI block (`5000000000000000 4f524249`) re-emitted by create-fself at `+0x4020` |

Matched 6,625,332 of 6,626,432 segment bytes; the remaining bytes are the create-fself fSELF
metadata replacing the ELF tail. eboot sha256 `38ff5b9e...` (6,904,240 B, magic `4f153d1d`)
matches the a44 pin and embeds the exact create-fself input path string, so the eboot is
proven to wrap `a1b86d9f` (not merely hash-matched).

### 4. Clean rebuild from source is byte-identical to the canonical ELF pin

- Source worktree: `work/a60-src/5ad3c14a` (detached `git worktree add` of `5ad3c14a`,
  `git status --porcelain` empty).
- Toolchain: OpenOrbis v0.5.4 subset (`include/`, `lib/`, `bin/windows`, `link.x` copied from
  a30) + OpenGNM headers, `libopengnm.a` 440,932 B sha256
  `fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f` (opengnm commit
  `4b295ca54c82c83acf308d1c646a2dfa9ae57350`), clang/clang++/ld.lld 20.1.8, CMake 3.31.6,
  Ninja 1.13.2.
- Configure: `cmake -S .../5ad3c14a -B .../a60-rebuild/build -G Ninja
  -DCMAKE_TOOLCHAIN_FILE=.../cmake/toolchains/ps4.cmake -DPS4_TOOLCHAIN=C:/dgps4-a60/work/a60-oo
  -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=OFF -DDG_RENDER_PS4_GNM=ON
  -DDG_OPENGNM_INCLUDE_DIR=C:/dgps4-a60/work/a60-oo/include
  -DDG_OPENORBIS_INCLUDE_DIR=C:/dgps4-a60/work/a60-oo/include
  -DDG_OPENGNM_LIBRARY=C:/dgps4-a60/work/a60-pkg/libopengnm.a
  -DDG_PS4_SHADER_DIR=/app0/assets/shaders`
- Build: `cmake --build .../a60-rebuild/build --target drunken_goddess --parallel 16`
  -> exit 0, `work/a60-rebuild/build/bin/drunken_goddess` 8,561,560 B sha256
  `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`, **byte-identical** to
  `work/a60-pkg/canon_a1b86d9f.elf`.
- Logs: configure sha256 `0b99c5583a7d40a4e3680f0a65d68abce1ea918c237cc302c0bf26e53405f204`
  (1,766 B), build sha256 `538a4d1cf3f27cbd745cdf1ac8f2d343cafa5f94ddb1be952682e6a6d0cbfe3a` (22,040 B).
- Configure output confirms `dg_video: FFmpeg development files not found ... the FFmpeg
  software decode hook is not compiled ... pass -DDG_VIDEO_ENABLE_OPENH264=ON for the
  in-tree OpenH264 hook` — i.e. the canonical build's `DG_VIDEO_ENABLE_OPENH264=OFF` gap is
  reproduced from source; it is not a boot crash cause.
- Evidence: `reports/evidence/p93/agent60/a60_clean_rebuild.json`.

### 5. Payload, manifests, shaders, bundle (all verified from the fresh extract)

- Extracted uroot: 422 files, prefix counts `analysis=184 assets=104 data=43 eboot.bin=1
  movies=86 sce_module=2 sce_sys=2`.
- 417 payload files (`analysis/`, `assets/`, `data/`, `movies/`) verified per-file bytes +
  sha256 against `tools/ps4/p93/agent60/expected_payload_417.tsv` (sha256
  `b31a4dd3f9e65347caec677566e46871f5be708b3731d3924cac2feb4ed33caf`), total 2,755,710,417 B.
  The same 417 rows equal my earlier staged-payload hash list
  (`work/a60-ps/a59_stage_extras_hashes.txt`; content identical, listing order differs).
- Extras set (analysis + data + movies + 7 shaders + prepared manifest) = 321 files,
  191,388,946 B == a44 build-info `extra_asset_file_count=321` / `extra_asset_total_bytes=191388946`.
  Note: the separate `extras catalog sha256 25ae8640...` quoted in a44 evidence could not be
  reproduced because its hashing format is not documented in the evidence I hold; I verify
  the documented count/bytes pins plus my own catalog digest recorded in
  `a60_verify_result.json` (`payload.extras_catalog_a60`).
- Uniform720 manifest: 3 copies byte-identical, sha256
  `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` (292,017 B) at
  `assets/`, `analysis/video/`, `movies/`; `schema=dgps4.prepared-movies.v1`,
  `policy=uniform720`, 85/85 videos 1280x720 h264/yuv420p, `failed=0`,
  per-video index/relpaths/`ok=true`/`errors=[]`; recomputed `pack_digest`
  `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa` == manifest summary.
- 170 movie payloads verified byte+sha256 against manifest outputs: `movies/movie_00..84.mp4`
  (86 files with manifest) and `assets/video/movie_00..84.mp4`.
- 7 shaders pinned individually (`clear.frag.sb`, `dg_2d.frag.sb`, `dg_2d.vert.sb`,
  `dg_scene3d.frag.sb`, `dg_scene3d.vert.sb`, `tri_static.frag.sb`, `tri_static.vert.sb`;
  bytes+sha256 from a44 evidence); shader set manifest hash `8cfd506e...` not relied on
  (format undocumented) — individual pins verified instead.
- Bundle manifest `assets/manifest.json` sha256
  `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953` (1,131,680 B):
  build `game-bundle-v2`, 10 packs all hash-verified = 2,444,803,422 B, 2,681 entries,
  85 loose entries all hash-verified = 118,386,369 B, total 2,563,189,791 B <= 2,684,354,560 B
  budget (headroom 121,164,769 B).
- Support files: `sce_sys/keystone` (96 B), `sce_sys/about/right.sprx` (102,864 B),
  `sce_module/libc.prx` (52,800 B), `sce_module/libSceFios2.prx` (52,816 B) pinned & verified.

### 6. Payload vs source (5ad3c14a) and runtime literal-path audit

- `data/`: 43/43 payload files byte-identical in git at both `ef7b95f4` and `5ad3c14a`.
- `analysis/`: 184 files = 136 byte-identical in git + 47 generated font atlas pages
  (`analysis/fonts/atlas/font_atlas_000..046.r8`) + 1 intended diff
  (`analysis/video/prepared_movies_manifest.json` staged uniform720 `370f53cf` 292,017 B vs
  repo action manifest `1df0c144` 165,744 B; corroborates agent-11/agent-12).
- `assets/` (104) and `movies/` (86) are generated artifacts (bundle-v2 packs/videos,
  shaders, prepared movies, manifest copies) — not in git by design; all hash-verified.
- Static scan of source-literal runtime paths at `5ad3c14a`: 64 distinct literals; 31 present
  in the 321-extra payload; 33 absent, classified as: 10 directory prefixes / `#include`
  path strings / printf pattern (`analysis/fonts/atlas`, `analysis/gameplay/extracted/text`,
  `analysis/ui/layouts`, `analysis/ui/layouts/widgets/Bacchus/Art/UI/`, `analysis/ui/runtime/`,
  `data/models/materials/`, `movies/movie_XX.mp4`, `assets/{asset_registry,dgpack,sha256}.h`),
  11 host tooling/test/demo/audit/playthrough strings (`perf_harness_main.cpp`,
  `test_ui_*.cpp`, `ps4_scene3d_main.cpp`, `loc_ui/audit_main.cpp`, `playthrough.cpp`,
  `slice/vertical_slice.cpp` fixture, `fam_asset_catalog.cpp` prefix), 11 `EvidenceRef`
  provenance metadata strings in `scoring.cpp`/`search_collection.cpp` (not file loads), and
  1 real load not in payload: `analysis/ui/runtime/ui_layouts_bundle.json`
  (`src/ui/screens/screen_manager.cpp:290`) — `ScreenManager` is referenced only by its own
  source and `src/ui/tests/test_ui_screens.cpp`, not by the PS4 RuntimeEngine/PS4 entry.
  Detailed flow that IS loaded by PS4 (`ui_catalog.cpp`, `runtime_engine.cpp`) is fully staged.
- Evidence: `reports/evidence/p93/agent60/a60_payload_source_audit.json`.

### 7. Host boot-slice proof on the freshly extracted canonical uroot

Tool: host `work/build-a60-p95/bin/dg_boot_slice_cli.exe` (existing a60 p95 build; unmodified).

- Positive (`--repo-root work/a60-verify/extract/uroot --fresh --max-ticks 12000`):
  `ok=true reached_title=true final_phase=title ticks=2482 trace_hash=f476557f2ade1144
  assets_loaded=12/12 logo_uri=Movie/Logo/T_PRERENDER_OP_EN.mp4 logo_played=true
  save_writes=2 error_code=` (empty).
- Negative control (same uroot with the 3 boot files moved away, then restored and re-hashed):
  `ok=false reached_title=false final_phase=error ticks=1 trace_hash=8aa089cfd8f274bd
  assets_loaded=0/12 error_code=AssetMissing error=AssetMissing: missing asset: Boot.umap`.
- Restored file hashes equal the 3 pins above.
- Evidence: `a60_bootslice_fresh_summary.json`, `a60_bootslice_negctl_summary.json`.

### 8. Rejected artifacts (flagged so no one cites them as release)

- Interim TEST-ONLY `6c411665...` (ELF `d6942f9a...`): host-mangled shader path + missing 3
  boot files; both root causes reproduced by controls.
- a50 gofile `https://gofile.io/d/3riUYlij` = `14681c9e...` (2,784,821,248 B, ELF `be81fbd2...`):
  rejected bad ELF (negative control fails the same token scan).
- a24/a59 candidates embedding `F5F288ED`: non-canonical stale ELF; not verified as release.

## Changes

Added (only tools/evidence/report; no source, data, or original-game files touched):

- `tools/ps4/p93/agent60/verify_canonical_v21_a60.py` (40,036 B, sha256
  `a658b6b996733f8e220fe714d0e3e25254d7bcdd78267fae8432957b9414af48`) — independent
  fail-closed verifier: package pins, PkgTool validate/listentries/extract, 417-file payload
  pins, boot/support/shader pins, manifest/uniform720/pack-digest semantics, bundle budget,
  eboot/ELF token scan, embedded-ELF PT_LOAD proof, negative controls. Exit 0 only if all
  checks pass (exit 2 otherwise).
- `tools/ps4/p93/agent60/test_verify_canonical_v21_a60.py` (15,300 B, sha256
  `b3860fa07466a5ba0d12984b17c9fd7a333d7c16d6e5fb005e73c7a339fdced8`) — 24 unit/regression
  tests (token scanner incl. the "plain substring fooled" case, synthetic embedded proof with
  corruption negatives, expected payload manifest, local real-artifact tests, and a
  fail-closed mutation of the real canonical eboot).
- `tools/ps4/p93/agent60/expected_payload_417.tsv` (47,456 B, sha256
  `b31a4dd3f9e65347caec677566e46871f5be708b3731d3924cac2feb4ed33caf`) — sorted
  `relpath<TAB>bytes<TAB>sha256` for all 417 payload files, pinned in the verifier.
- `reports/evidence/p93/agent60/a60_verify_result.json` (57,839 B, sha256
  `40ec6421b7f81ea7ff6f18e006957c93e9dbf293b5f68cc78f81b363bdc4e8bd`) — full 62/62 PASS run.
- `reports/evidence/p93/agent60/a60_fresh_download_delivery.json` (23,984 B, sha256
  `4264e2fd4b13d50308cf7e733cc5a48530d107ee4a26ff6c1e6f87516c432b3b`) + `a60_fresh_download_delivery_output.txt`
  (180 B, sha256 `473b3b0319a1f7e4bd9ee38fa9ad73cdaf293ed8614be899680db26b53ccd2ea`; `.log`-named
  original renamed because repo `.gitignore` ignores `*.log`) — live gofile download, 67/67 PASS.
- `reports/evidence/p93/agent60/a60_clean_rebuild.json` (5,295 B, sha256
  `5ce658af27e0113404c6f1c996377cc160e6b86dfc51fc859777397df29873f9`) — clean byte-identical
  ELF rebuild from `5ad3c14a`.
- `reports/evidence/p93/agent60/a60_bootslice_fresh_summary.json` (17,714 B, sha256
  `f76a703dc051b4da7e16ed74e0c0fd0c3febdb679970c159d2a2314f497d4f6d`) and
  `a60_bootslice_negctl_summary.json` (7,282 B, sha256
  `f9a6ef2b075e47e489bb18c467ec0032874f782ed93ca4211fcb20927d53d668`).
- `reports/evidence/p93/agent60/a60_payload_source_audit.json` (4,143 B, sha256
  `f62e6d2ce7a9c8ce2a6a2b81e0a2232bf7d1d8596584d5d6ba66b8b723fe8c79`).
- `reports/helpers/p93-agent-60.md` (this report).

## Verification

All commands run from `C:\dgps4-a60` on Windows (Python 3.12.10, clang 20.1.8, CMake 3.31.6,
Ninja 1.13.2). Evidence files are under `reports/evidence/p93/agent60/`.

1. Unit + local-artifact tests:

   ```
   python -m unittest discover -s repo\tools\ps4\p93\agent60 -p "test_*.py" -v
   ```
   Result: `Ran 24 tests in 0.534s — OK`.
   Includes: host-mangled string rejected although plain `/app0/assets/shaders` count is 1;
   missing NUL boundary rejected; `Program Files` banned; arbitrary drive token rejected in
   ELF; eboot accepts only the exact create-fself input path; synthetic embed proof passes
   and every corruption negative raises; canonical real artifacts pass with shader token
   positions `0x5459b5` (ELF) / `0x5452f5` (eboot) and eboot drive token at `0x65c1a9`;
   `d6942f9a.*`/`be81fbd2.*` controls rejected; mutation of the real canonical eboot to the
   mangled shader path rejected (plain=1, NUL-wrapped=0).

2. Fresh download from the authoritative gofile link:

   ```
   python work\a60-pkg\verify_delivery_download.py --url https://gofile.io/d/shdjU7So --mode final \
     --expect-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 \
     --expect-bytes 2784952320 --expect-filename IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg \
     --pkgtool C:/dgps4-a60/work/a60-pkg/pkgtool/PkgTool.Core.exe \
     --work-dir C:/dgps4-a60/work/a60-pkg/delivery --json-out C:/dgps4-a60/work/a60-pkg/fresh_delivery_a60.json \
     --expect-extract-files 422 --expect-validate-ok 28 --expect-listentries 14
   ```
   Result: `DELIVERY_DOWNLOAD_PASS mode=final checks=67/67 failed=0 sha256=c1d9a22a... bytes=2784952320 elapsed=47.16s`.

3. Independent fail-closed verifier on the freshly downloaded PKG (fresh extract under
   `work/a60-verify/extract/uroot`; canonical ELF from a30 copy `work/a60-pkg/canon_a1b86d9f.elf`;
   controls `work/a60-pkg/controls/`):

   ```
   python repo\tools\ps4\p93\agent60\verify_canonical_v21_a60.py \
     --pkg C:/dgps4-a60/work/a60-pkg/delivery/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg \
     --elf C:/dgps4-a60/work/a60-pkg/canon_a1b86d9f.elf \
     --pkgtool C:/dgps4-a60/work/a60-pkg/pkgtool/PkgTool.Core.exe \
     --work-dir C:/dgps4-a60/work/a60-verify \
     --controls-dir C:/dgps4-a60/work/a60-pkg/controls \
     --json-out C:/dgps4-a60/work/a60-verify/a60_verify_result.json
   ```
   Result: `[a60-v21] PASS checks=62/62 failed=0 elapsed=33.16s` (exit 0). Checks include
   pkg sha256/bytes/md5/magic, filename clean, validate 28 OK/0 FAIL, listentries 14,
   extract 422, prefix counts, 417/417 payload bytes+sha256, extras 321/191,388,946 B,
   3 boot pins, 4 support pins, 7 shader pins, 3 identical manifests 370f53cf, 85/85
   uniform720 + pack digest a670e088, 170 movie payloads, bundle 10 packs/2681 entries/85
   loose/budget, eboot pins + token scan, ELF pins + token scan, embedded proof
   (6,625,332/6,626,432 segment bytes), and 4 negative controls rejected.

4. Clean ELF rebuild (byte-identical): commands in Finding 4; result exit 0, ELF 8,561,560 B
   sha256 `a1b86d9f...` identical to canonical pin (`a60_clean_rebuild.json`:
   `byte_identical_to_canonical: true`, `sha256_equals_pin: true`).

5. Host boot-slice on the fresh extract:

   ```
   work\build-a60-p95\bin\dg_boot_slice_cli.exe --repo-root work\a60-verify\extract\uroot \
     --output-dir work\a60-bootslice\fresh --fresh --max-ticks 12000
   ```
   -> `ok=true reached_title=true ticks=2482 trace_hash=f476557f2ade1144 assets_loaded=12/12 logo_played=true`.
   Negative control (3 boot files moved, same command with `negctl` output dir, then restored):
   -> `ok=false ticks=1 trace_hash=8aa089cfd8f274bd error=AssetMissing: missing asset: Boot.umap`.

6. Re-verification of staged list vs fresh extract: 417 rows equal
   `work/a60-ps/a59_stage_extras_hashes.txt` by set and hashes (ordering-only difference).

## Handoff / Next steps

- **Canonical release candidate is verified on my slice:** `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
  (2,784,952,320 B, sha256 `c1d9a22a...`), ELF `a1b86d9f...` (byte-reproducible from
  `5ad3c14a`), eboot `38ff5b9e...`, payload 422 extracted files / 417 verified. Owner a51/a2
  and reviewers can cite `reports/evidence/p93/agent60/a60_verify_result.json` and re-run the
  verifier command in Verification step 3 (exit 0 = PASS, exit 2 = FAIL).
- **Remaining gaps to track (not resolved by this helper slice):**
  1. PS4 console hardware boot test — **console-PENDING** (no PS4 hardware available).
  2. `DG_VIDEO_ENABLE_OPENH264=OFF` in the canonical ELF: movie decode hook returns null on
     the PS4 app path (`createPs4VideoDecodeHook`); boot/title does not depend on it (host
     boot-slice reaches title with `logo_played=true` via the data-driven video model), but
     real in-game movie playback on console remains a functional gap/owner decision
     (agent-29's OPENH264=ON build `8A3B199B` is not the canonical ELF).
  3. `build-info.txt` has no source commit field; the byte-identical rebuild from `5ad3c14a`
     is the provenance evidence (agent-12 cross-review; my `a60_clean_rebuild.json`).
  4. The `extras catalog sha256 25ae8640...` string in a44 evidence has no documented hash
     format; I pinned count/bytes and my own 321-file catalog digest instead. If the owner
     wants that exact digest, publish its hash recipe.
  5. Do not cite interim `6c411665...` or a50 `3riUYlij`/`14681c9e...` (bad ELF `be81fbd2`);
     both are rejected by the controls in my verifier.
- **Next command if re-checking on another host:**
  `python tools/ps4/p93/agent60/verify_canonical_v21_a60.py --pkg <pkg> --elf <a1b86d9f elf> --pkgtool <PkgTool.Core.exe> --work-dir <fresh dir> --json-out <out.json>` (add `--controls-dir` when controls are present).
