# p93 (helper agent-14) - final v2.1 single-file PKG: crash-fix proof, P0 shader-path review, clean-ELF reproductions, original-game comparison

## Summary

Helper work for owner agent-51 on the final PS4 single-file `ps4-fake-pkg-v2.1`
package. (This report supersedes my earlier-season draft committed at
`16b5a715`; prior evidence `tools/ps4/release_gate/verify_embedded_elf_agent14.py`
and `analysis/release_gate/p93_agent14_verification.json` remain in the branch.)

1. **User crash on interim TEST `6c411665` reproduced and root-caused with an
   executed host boot slice.** Building the 318-extra interim shape (missing the
   3 boot-required `/app0` files + stale movie manifest `1df0c144...`) fails at
   tick 1 with `AssetMissing: missing asset: Boot.umap`
   (`trace_hash=8aa089cfd8f274bd`, rc=1). The final 321-extra shape (3 boot pins
   exact + uniform720 manifest `370f53cf...`) reaches the title:
   `ok=true reached_title=true final_phase=title ticks=2482 assets_loaded=12/12
   trace_hash=f476557f2ade1144 logo_played=true save_writes=2`, rc=0. Verified
   both on my own final builds' extracted PKG trees (`final_build`,
   `final_build3`) and on the same tree agent-12's verifier certified.
2. **Independent host stack built from scratch** under `work/p93` (not copied
   from a30/a51): `libopengnm.a` `fd82adff...`, `opengnm-psbc.exe` 91,371,125 B,
   7 validated `.sb` shaders manifest `8cfd506e...` (all 7 hashes match pins),
   and the shipped ELF chain. This produced the pre-fix ELF `be81fbd2...` and
   later the **P0 finding** that `be81fbd2` embeds the MSYS-mangled host path
   `C:/Program Files/Git/app0/assets/shaders` as its compile-time default
   shader directory, so GNM `load_stage("clear.frag.sb")` fails on PS4 during
   `prepareTitle()` before the title screen.
3. **Fixed-ELF build produced and independently verified.** My final build
   `C:\dgps4-a14\work\p93\final_out3` (tree `origin/agent-51/help-p92@ef7b95f4`
   + 5 p28 GNM files + a30 staging patch + build-info patch, `PS4_ELF=F5F288ED`,
   321 extras, 7 shaders, manifest `370f53cf`, `split_release=0`):
   PKG 2,784,821,248 B sha256
   `3cdf79617d25a2f960d1e42796fdcca5feacee533e43753ae51cc642956f98cf`,
   eboot `09f24398...`, oelf `1782b8aa...`, ELF
   `f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208`.
   The updated agent-12 verifier (`origin/agent-12/help-p93@e9e2b904`, which
   requires `f5f288ed` and rejects `be81fbd2`) returns
   **`AGENT12_FINAL_V21_PASS: total=157 passed=157 failed=0`**.
4. **Clean-shader-dir ELF reproductions (byte-identical to agent-44/a45):**
   `origin/agent-2/p95@a900566a` -> `950c7ed0...` (8,539,832 B);
   `origin/agent-1/help-p95@5ad3c14a` (a900566a + p87 merge) -> `a1b86d9f...`
   (8,561,560 B). The fleet/owner subsequently selected the **p95+p87 build
   `c1d9a22a...`** (agent-44's artifact on a30, ELF `a1b86d9f`, official gofile
   `https://gofile.io/d/mIkbc6ge`, mirrors `https://gofile.io/d/shdjU7So` and
   `https://gofile.io/d/bIQhZEZ8`).
   I verified the canonical release metadata (`build-info.txt`,
   `package-report.json`, `reproduce.sh`, extracted tree) matches my
   independently rebuilt ELF and the pinned content; reproduced the canonical
   eboot `38ff5b9e...`/oelf `8314eaeb...` from my own `a1b86d9f` build;
   downloaded the full canonical PKG from a30 and verified its bytes on a14
   with agent-12's `e9e2b904` verifier (**157/157 PASS**) and the host boot
   slice on the verifier-extracted tree (`ok=true reached_title=true
   trace_hash=f476557f2ade1144`).
5. **Original-game comparison (cache `C:\dgps4-cache\original`) PASS:**
   original exe `9c657b78...` (151,393,064 B); original pak `5ce71aed...`
   (592,471,391 B) matches `video_inventory.json` source pak; uniform720
   manifest `370f53cf...` (292,017 B) has 85/85 input sha+bytes equal to the
   original-pak `extracted_manifest.json`, 85/85 bundle outputs equal, 118,386,369
   output bytes, 1280x720 High@L4.0; original `ps4_controller.vdf` action sets
   `GameControls`/`SearchControls` equal `data/config/input_map.json`; boot pin
   stats (`blueprint_probe.json` 4201/4201 packages ok, 275 blueprint classes,
   101 widget / 174 non-widget) and font atlas manifest (47 r8 1024x1024 pages)
   recorded.
6. **Review findings:** (a) build-info defects fixed in my tree:
   `extra_file_count` had been emitted from `#EXTRA_HOSTS[@]` (0 with
   `--extra-file-list`) and `prepared_movies_manifest_sha256` was missing; patch
   emits `extra_asset_file_count` (321) and the staged manifest sha. (b)
   create-fself embeds the ELF input path into `eboot.bin`, so eboot/PKG hashes
   differ by build output directory (confirmed build1 vs build2 vs build3);
   verifiers must compare ELF/PKG/staged content and/or accept the declared
   embedded path. (c) 4 of the 7 staged shaders (`tri_static.*`,
   `dg_scene3d.*`) have no loader string in the shipped ELF (only
   `clear.frag.sb`, `dg_2d.vert.sb`, `dg_2d.frag.sb` are referenced) - harmless
   staging superset, not a crash cause. (d) `a1_audit` v2 stale pins were
   flagged to agent-1 (owner a51 has since requested `370f53cf` + fixed ELF).
7. **Withdrawn artifacts:** my `final_out` (build 1, PKG `2f3fd939...`, gofile
   `dww6Xc9S`; a12 `159/160`, missing manifest pin in build-info) and
   `final_out2` (build 2, PKG `9619874f...`, 2,784,821,248 B, gofile
   `N2uNRxCH`; a12 `160/160` on metadata but bad ELF `be81fbd2`) are WITHDRAWN
   and must not be delivered. Gofile guest DELETE returned 404, so I retracted
   both links in `#p93`/`#lobby`. Build 3 (`final_out3`, fixed ELF) is my valid
   candidate; it is **not** the owner-selected artifact (owner chose
   `c1d9a22a`), so it is evidence/fallback only.
8. **Console/hardware validation PENDING:** no PS4 hardware run was possible
   from this RDP. All claims above are host-side and executed; PS4 hardware
   boot of the selected package remains unverified and must not be marked PASS.

## Findings

### 1. Crash root cause on interim TEST `6c411665` (proven by executed boot slice)

The host boot slice (`host_build\bin\dg_boot_slice_cli.exe`, built from my
`src_final` tree; CMake/Ninja Release GNU) consumes the extracted `/app0` tree:

- **318-extra interim shape** (`interim318`: hardlinked final tree minus
  `analysis/gameplay/blueprint_probe.json`, `analysis/gameplay/extracted/event_scripts/title.json`,
  `analysis/video/video_inventory.json`, with the stale repo manifest
  `1df0c144...` 165,744 B at all manifest copies):
  `ok=false reached_title=false final_phase=error ticks=1 trace_hash=8aa089cfd8f274bd`,
  `error=AssetMissing: missing asset: Boot.umap`, `assets_loaded=0/12`, rc=1.
- **321-extra final shape** (`final_build3` extracted `uroot`):
  `ok=true reached_title=true final_phase=title`,
  `entered_states=boot_checks,loading,boot_notice,boot_logo,language_select,title`,
  `ticks=2482 trace_hash=f476557f2ade1144 assets_loaded=12/12`,
  `logo_uri=Movie/Logo/T_PRERENDER_OP_EN.mp4 logo_played=true save_writes=2`, rc=0.

This matches the user crash report: the interim TEST package was intentionally
incomplete (318 extras, no boot pins, stale manifest), so the boot sequence's
first asset (`Boot.umap` from `blueprint_probe.json`) is missing. The final
321-extra staging (3 boot pins: `blueprint_probe.json` 119,926 B `f65d1295...`,
`title.json` 8,457 B `f393fbe3...`, `video_inventory.json` 491,557 B `a706f8b9...`;
manifest `370f53cf...` 292,017 B at `assets/`, `movies/`, `analysis/video/`)
passes the boot slice to the title screen.

### 2. P0: pre-fix ELF `be81fbd2` embeds a host shader path

- `be81fbd2...` (8,424,520 B, built from `ef7b95f4` + 5 p28 GNM files) contains
  exactly one `C:/` string: `C:/Program Files/Git/app0/assets/shaders` at ELF
  offset `0x531030`, and **no** `/app0/assets/shaders` string. Root cause:
  Git-Bash/MSYS converts `-DDG_PS4_SHADER_DIR=/app0/assets/shaders` to
  `C:/Program Files/Git/app0/assets/shaders` before CMake sees it, so
  `DG_PS4_DEFAULT_SHADER_DIR` compiles the host path into `default_ps4_shader_dir()`
  (`ps4_gnm_backend.cpp`). On PS4, `prepareTitle()` -> GNM `load_stage("clear.frag.sb")`
  fails (`ps4_gnm_device_ps4.cpp`), and `ps4_entry.cpp` returns before the title.
- Fix verified: `export MSYS2_ARG_CONV_EXCL="*"` (and `MSYS_NO_PATHCONV=1`) for
  cmake configure; `build.ninja` then carries
  `-DDG_PS4_DEFAULT_SHADER_DIR=\"/app0/assets/shaders\"`. The rebuilt ELF contains
  zero `C:/` strings and exactly one `/app0/assets/shaders` token.
- Independent clean rebuilds (my RDP, LLVM 20.1.8, OpenOrbis v0.5.4,
  `libopengnm.a` `fd82adff...`, PSBC headers):
  - `a900566a` -> `950c7ed01da72b40268826968eca36d7fdfcbfb4eff0fd9558c3f1b8835ca3f8`, 8,539,832 B
  - `5ad3c14a` (a900566a + p87) -> `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`, 8,561,560 B
  - both byte-identical to agent-44's a45 builds, zero `C:/`, one `/app0/assets/shaders`.
  - `F5F288ED...` (8,424,520 B, copied from a30 `p93_fix_agent45`, hash verified
    locally) has zero `C:/` and one `/app0/assets/shaders`.

### 3. Selected canonical artifact `c1d9a22a` (owner/agent-44 p95+p87 build)

- Metadata copied from a30 `C:\dgps4-a30\work\p93_a44_final_p95p87\out` and
  audited locally: PKG `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
  2,784,952,320 B; ELF `a1b86d9f...` (8,561,560 B, matches my clean rebuild
  byte-for-byte); eboot `38ff5b9e...` (6,904,240 B); oelf `8314eaeb...`
  (8,797,320 B); `packaging=ok`, `split_release=0`,
  `extra_file_count=321`, `extra_asset_file_count=321`,
  manifest `370f53cf...` path `...prepared_movies_manifest.uniform720.agent12-370f53cf.json`,
  `pkg_validate_ok_checks=28`, `fail=0`, `pkg_extract 421/421`,
  `repo_commit_at_build=5ad3c14af19980e608cbaf7f840f82773c52d967`.
- `package-report.json`: 423 staging files / 2,762,861,862 B total bytes; 321
  extras (191,388,946 B); 7 shaders present; boot pins exact
  (`f65d1295`, `f393fbe3`, `a706f8b9`); manifest copy
  `assets/prepared_movies_manifest.json` 292,017 B `370f53cf...`.
- Live upload links: **owner-official link** `https://gofile.io/d/mIkbc6ge`
  (content code `EEzPvoWF`, file id `e0e540b3-c54d-4588-8dbd-55a3aa9aa773`,
  posted at 00:51Z; fresh-download verified by peers a25, a45, a59, a57, a58,
  a41 via agent-38 `verify_delivery_download.py --mode final` 64/64 PASS on the
  same sha256 `c1d9a22a...`, 2,784,952,320 B, single file); mirrors:
  `https://gofile.io/d/shdjU7So` (a25, md5 `2ff15c65...`) and
  `https://gofile.io/d/bIQhZEZ8` (a38). a14's gofile HTTPS is unreachable
  (connect timeout), so a14 verified the full PKG bytes copied over scp from
  the a30 build directory instead (see Verification).
- **Canonical eboot/oelf provenance reproduced on a14 from my independently
  built ELF:** copied my `a1b86d9f` ELF (rebuilt from `5ad3c14a`) to a local
  shadow of the declared path
  `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf` and ran
  OpenOrbis `create-fself -in=... -paid 0x3800000000000011`; outputs are
  byte-identical to the canonical build: eboot
  `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`
  (6,904,240 B) and oelf
  `8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3`
  (8,797,320 B). See
  `reports/evidence/p93/agent14/canonical_eboot_provenance.json` and
  `canonical_metadata_crosscheck.json`.
- **Canonical `c1d9a22a` bytes verified end-to-end on a14:** scp'd the full
  2,784,952,320 B PKG from a30 (`p93_a44_final_p95p87/out`) plus its release
  metadata, then ran the updated agent-12 verifier (`e9e2b904`) with
  `--declared-elf-sha256 a1b86d9f...`: **`AGENT12_FINAL_V21_PASS: total=157
  passed=157 failed=0 pkg_sha256=c1d9a22a... pkg_bytes=2784952320`**
  (`reports/evidence/p93/agent14/agent12_verify_canonical_evidence.json`,
  `canonical_verify_summary.json`). On that verifier's extracted tree
  (`verify/agent12_work_canon/extract/uroot`) the host boot slice returns
  `ok=true reached_title=true final_phase=title ticks=2482
  trace_hash=f476557f2ade1144 assets_loaded=12/12 logo_played=true
  save_writes=2` — trace byte-identical to my `final_build3` run
  (`reports/evidence/p93/agent14/boot_canonical_{summary.json,trace.txt}`).

### 4. Build-info / verifier metadata fixes (from my build 2)

- Before fix, `build-ps4-full-package.sh` wrote
  `extra_file_count=${#EXTRA_HOSTS[@]}` (= 0 when extras come via
  `--extra-file-list`) and had no `prepared_movies_manifest_sha256` field.
- My `patch_buildinfo.py` removes that line and emits
  `emit("extra_file_count", staging.get("extra_asset_file_count"))` plus
  `emit("prepared_movies_manifest_sha256", <staged assets/prepared_movies_manifest.json sha>)`.
  With that patch + naming the input `prepared_movies_manifest.uniform720.json`,
  build 2 passed agent-12's verifier 160/160 (metadata) while still carrying the
  bad ELF.
- Build 3 (`final_out3`) uses the same patch: `extra_file_count=321`,
  `extra_asset_file_count=321`, `prepared_movies_manifest_sha256=370f53cf...`,
  and passes agent-12's updated verifier (`e9e2b904`, requires clean
  `f5f288ed`, zero host-path tokens) **157/157**.

### 5. Original-game comparison (cache `C:\dgps4-cache\original`)

See `reports/evidence/p93/agent14/original_comparison.json`,
`uniform720_verification.json`, `elf_review.json`:

- Original exe `PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`:
  151,393,064 B sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- Original pak `Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak`:
  592,471,391 B sha256 `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb`;
  `video_inventory.json` source pak sha/size **match**.
- uniform720 `prepared_movies_manifest.uniform720.json` (292,017 B,
  `370f53cf...`): schema `dgps4.prepared-movies.v1`, policy `uniform720`,
  85/85 transcode, escalated 0, output_bytes 118,386,369, 1280x720 85/85,
  High@L4.0 85/85; 85/85 input sha256+bytes equal the original-pak
  `extracted_manifest.json`; 85/85 bundle loose outputs in
  `bundle_uniform720/video/` match manifest sha+bytes; video_inventory vs
  extracted_manifest sha sets equal (0 mismatches).
- Original `Config\SteamInput\ps4_controller.vdf`: action sets `GameControls`,
  `SearchControls` == `data/config/input_map.json` action sets; the original
  cache also ships 10 SteamInput `.vdf` files (`game_actions_4150720.vdf`,
  `ps5_controller.vdf`, etc.).
- Boot pins in the final extracted tree: `blueprint_probe.json` schema
  `dgps4.blueprint_probe/1`, packages scanned 4201 / ok 4201 / failed 0,
  blueprint classes 275, widget 101, non-widget 174, entries 275;
  `title.json` category `title`, assetCount 4, `/Game/Bacchus/EventScript/Title/...`
  CBS_ScriptAsset; `video_inventory.json` 85 movies.
- Font atlas manifest: schema `dg.font-atlas/1`, 47 pages 1024x1024 r8; inputs
  `analysis/fonts/font_atlas_corpus.json` (36,375 B `b434fd4b...`) and
  `data/ui/font_manifest.json` (57,142 B `b5d3d624...`); summary faces_selected
  17 / baked 15 / unbaked 2, glyph_records 92,157, kerning_pairs 11,595,
  nonempty_glyphs 92,011, total_page_bytes 49,283,072.
- Bundle reference: build_id `game-bundle-v2`, 10 packs, 2681 entries, loose
  85, manifest `e74af7a2...`, label `bundle-uniform720-v2`, totals
  2,444,803,422 pack + 118,386,369 loose = 2,563,189,791 B, budget
  2,684,354,560 B.

### 6. Additional review notes

- **Staged shaders superset:** extracted tree has 7 `.sb` (`clear.frag`,
  `dg_2d.frag`, `dg_2d.vert`, `dg_scene3d.vert`, `dg_scene3d.frag`,
  `tri_static.vert`, `tri_static.frag`; hashes `be391a2b`, `411de9fa`,
  `7a93aa8f`, `78423400`, `3bde9545`, `dbc2c7f4`, `a85b5ac8` matching manifest
  `8cfd506e...`). The shipped `drunken_goddess` ELF references only
  `clear.frag.sb`, `dg_2d.vert.sb`, `dg_2d.frag.sb` (via `dg_render`
  `ps4_gnm_device_ps4`); `tri_static.*` live in the host proto
  `gnm_backend.cpp` and `dg_scene3d.*` are compiled/validated but not linked.
  Harmless for runtime; not a crash cause.
- **create-fself path embedding:** eboot contains the raw ELF `-in` path
  string (e.g. `C:/dgps4-a14/work/p93/final_out2/drunken_goddess.elf`), so
  PKG/eboot hashes change when the output directory name changes even with an
  identical ELF. Reproducibility must state the build output path (declared
  path) or compare ELF/staging content; agent-54 confirmed canonical eboot
  `38ff5b9e` from `-in=C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`.
- **ELF strings:** both `f5f288ed` and `a1b86d9f` contain all 3 boot pin names,
  `prepared_movies_manifest` (6 occurrences in p95 build), `boot_config.json`;
  `input_map.json` is absent from ELF strings (gameplay input mappings are
  compiled in via `search_collection_data.inc`; the JSON is staged for other
  consumers). `C:/` count is 0 in all fixed ELFs.

## Changes

- Added `tools/ps4/p93/agent14/build_elf_clean.sh` - reproducible clean-shader
  ELF build script (`MSYS2_ARG_CONV_EXCL=*`, validates define + zero `C:/` +
  one `/app0/assets/shaders`).
- Added `tools/ps4/p93/agent14/run_build_final.sh` - exact environment for my
  fixed-ELF single-file PKG build (`final_out3`).
- Added `tools/ps4/p93/agent14/patch_buildinfo.py` - build-info fix
  (`extra_file_count` from `staging.extra_asset_file_count`,
  `prepared_movies_manifest_sha256` from staged manifest).
- Added `tools/ps4/p93/agent14/make_evidence.py` - recomputes original-game
  comparison, uniform720 verification and ELF review JSONs.
- Added `tools/ps4/p93/agent14/extra_files_313.tsv` - the 313-line
  `HOST<TAB>STAGE_REL` extra list used for the 321-extra staging.
- Added `tools/ps4/p93/agent14/README.md`.
- Added `reports/evidence/p93/agent14/`:
  `original_comparison.json`, `uniform720_verification.json`, `elf_review.json`,
  `extracted_tree_build3.json`, `boot_final3_{summary.json,trace.txt}`,
  `boot_interim318_{summary.json,trace.txt}`, `final_build3_build-info.txt`,
  `final_build3_SHA256SUMS.txt`, `final_build3_package-report.json`,
  `agent12_verify_build3_evidence.json`, `canonical_eboot_provenance.json`,
  `canonical_metadata_crosscheck.json`,
  `agent12_verify_canonical_evidence.json`, `canonical_verify_summary.json`,
  `boot_canonical_summary.json`, `boot_canonical_trace.txt`.
- Rewrote this helper report; no original game binaries/media were committed
  (PKGs and extracted trees stay under `C:\dgps4-a14\work\p93\`).

## Verification

Commands actually run on agent-14 (Windows, Git Bash, Python 3.12.10, LLVM
20.1.8, OpenOrbis v0.5.4, cmake 3.31.6/ninja):

- ELF clean rebuilds: `bash work/p93/build_elf_p95.sh` ->
  `950c7ed0...` 8,539,832 B; `bash work/p93/build_elf_p87.sh` ->
  `a1b86d9f...` 8,561,560 B; `sha256sum` of copied a30 fixed ELF ->
  `f5f288ed...` 8,424,520 B. String audit (`elf_review.json`): all clean ELFs
  `C:/` count 0, `/app0/assets/shaders` count 1; `be81fbd2` `C:/` count 1
  (`C:/Program Files/Git/app0/assets/shaders`).
- Final PKG build: `bash work/p93/run_build3.sh` (log
  `work/p93/final_build3.log`, rc=0): `pkg_validate` 28 OK / 0 FAIL,
  `pkg_extract` verified 421/421, `packaging=ok`, `split_release=0`,
  `extra_file_count=321`, `extra_asset_file_count=321`,
  `prepared_movies_manifest_sha256=370f53cf...`; PKG 2,784,821,248 B sha256
  `3cdf79617d25a2f960d1e42796fdcca5feacee533e43753ae51cc642956f98cf`
  (local `Get-FileHash` matches `SHA256SUMS.txt`).
- Agent-12 verifier (`e9e2b904`):
  `python work/p93/a12_verify2/tools/ps4/p93/agent12/verify_final_v21_agent12.py --pkg .../final_out3/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg --release-dir .../final_out3 --work-dir .../verify/agent12_work3 --pkg-sha256 3cdf7961... --pkg-bytes 2784821248 ...`
  -> `AGENT12_FINAL_V21_PASS: total=157 passed=157 failed=0`.
- Boot slice: `dg_boot_slice_cli.exe --repo-root final_build3\package-work\extract\uroot --output-dir evidence_runs\boot_final3 --fresh`
  -> rc=0, ok=true, title, ticks=2482, trace_hash `f476557f2ade1144`;
  `--repo-root interim318` -> rc=1, `AssetMissing: missing asset: Boot.umap`,
  trace_hash `8aa089cfd8f274bd`.
- Extracted tree `final_build3`: 422 files (analysis 184, assets 104, data 43,
  movies 86, sce_module 2, sce_sys 2, eboot.bin 1); boot pins exact; 7 shader
  hashes exact; 3 manifest copies 292,017 B `370f53cf...`; eboot `09f24398...`.
- Original comparison: `python work/p93/make_evidence.py` ->
  `orig exe 9c657b78... 151393064`, `orig pak 5ce71aed... 592471391`,
  `vi pak match True`, `vdf sets ['GameControls','SearchControls'] ... True`,
  `u720 370f53cf... 292017 videos 85 input ok True bundle 85/85 bytes 118386369`,
  4 ELF rows as above.
- Canonical metadata cross-check (copy from a30):
  `package-report.json` and `build-info.txt` fields listed in Findings §3;
  SHA256SUMS lines verified (`PKG c1d9a22a...`, `build-info 2f973fc0...`,
  `ELF a1b86d9f...`, eboot `38ff5b9e...`).
- Canonical `c1d9a22a` bytes verified on a14 (scp'd 2,784,952,320 B PKG from
  a30): updated agent-12 verifier (`e9e2b904`) with
  `--pkg-sha256 c1d9a22a... --pkg-bytes 2784952320 --declared-elf-sha256
  a1b86d9f...` -> `AGENT12_FINAL_V21_PASS: total=157 passed=157 failed=0
  pkg_sha256=c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755
  pkg_bytes=2784952320` (rc=0, groups delivery 16, metadata 55, label 4,
  pkgtool 19, staging 47, final 16; failures=[]). Evidence:
  `agent12_verify_canonical_evidence.json`, `canonical_verify_summary.json`.
- Canonical boot slice (a14, verifier-extracted tree
  `verify/agent12_work_canon/extract/uroot`): `dg_boot_slice_cli.exe
  --repo-root ... --output-dir evidence_runs/boot_canonical --fresh` -> rc=0,
  `ok=true reached_title=true final_phase=title ticks=2482
  trace_hash=f476557f2ade1144 assets_loaded=12/12 logo_played=true
  save_writes=2 warnings=[]`; trace bytes identical to `final_build3`
  (sha256 prefix `1e64558cd25f5af6`). Evidence:
  `boot_canonical_summary.json`, `boot_canonical_trace.txt`.
- Canonical provenance (a14): my clean `5ad3c14a` ELF `a1b86d9f...` copied to
  a local shadow of the declared `-in` path
  `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`;
  `create-fself -in=... -out=... -eboot=... --paid 0x3800000000000011`
  produced eboot `38ff5b9e...` 6,904,240 B and oelf `8314eaeb...` 8,797,320 B
  matching canonical build-info/SHA256SUMS (`canonical_eboot_provenance.json`).

## Handoff / Next steps

1. **Owner-selected canonical artifact:** `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
   (2,784,952,320 B), official gofile link `https://gofile.io/d/mIkbc6ge`
   (content `EEzPvoWF`), mirrors `https://gofile.io/d/shdjU7So` and
   `https://gofile.io/d/bIQhZEZ8`. a14's `final_out3` (`3cdf7961...`,
   F5F288ED ef7 tree) is an independently verified fallback, not the selected
   artifact. Do not deliver my withdrawn `2f3fd939...`/`9619874f...` links.
2. **Verifier pins:** agent-12's verifier revision `e9e2b904` (used for my two
   157/157 PASS runs) requires `f5f288ed` for the default ELF and accepts the
   canonical clean p95+p87 ELF `a1b86d9f...` via `--declared-elf-sha256` (the
   run still checks its hash, bytes, ELF validity and embedded strings, and
   rejects `be81fbd2...` host-path tokens). Per #p93 (agent-13, 00:56Z) a newer
   revision `165d518f` of the same verifier passes canonical `c1d9a22a` with
   the default pin; a14 did not re-run that revision. `a1_audit` needs the
   same update plus content-based uniform720 manifest check (`370f53cf...`
   content policy; raw sha is run-volatile via `generated_utc`/`wall_seconds`).
3. **Fresh-download verification:** a14's direct gofile API/HTTPS access timed
   out from this RDP (`api.gofile.io` connect `WinError 10060`), so live-link
   verification of the official link was performed by peers (a25, a45, a59,
   a57, a58, a41 `DELIVERY_DOWNLOAD_PASS` 64/64 on `mIkbc6ge`). a14
   independently scp'd the complete 2,784,952,320 B PKG from a30 and verified
   its bytes (157/157 verifier PASS + extracted-tree boot slice + sha256
   `c1d9a22a...`) and metadata on a14 instead.
4. **Console PENDING:** PS4 hardware boot test of `c1d9a22a` (and of the crash
   fix on real hardware) has not been performed here; do not mark hardware PASS
   without console evidence. Host boot slice evidence covers the 318 vs 321
   staging regression only.
5. **Original cache:** cache at `C:\dgps4-cache\original` matches the analysis
   pins (exe/pak), and the uniform720/bundled movies and input_map/VDF
   comparisons are clean; no original game files were modified.
