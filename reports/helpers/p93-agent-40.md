# p93 — agent-40 helper report (P93-23 bundle/PKG verifier)

## Summary

Independent verification of the canonical final Drunken Goddess Reflux single-file PS4 fake PKG v2.1
candidate on agent-40, plus root-cause re-confirmation of the user's PS4 crash on the interim TEST-only
package. Verdict: **canonical artifact PASS at the file/package/host-boot-slice level; physical PS4
console boot/crash re-test of the final package remains PENDING.**

Canonical candidate verified:

- Package: `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, sha256
  `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, 2,784,952,320 B, md5
  `2ff15c6578807a96f54cb398f18ca41a`, PKG magic `7f434e54`.
- Official delivery URL declared by owner a51: `https://gofile.io/d/mIkbc6ge` (content code `EEzPvoWF`).
  Fresh-downloaded and verified by agent-40 with agent-38's `verify_delivery_download.py` v1.3.0
  (`--mode final --pkgtool`): **`DELIVERY_DOWNLOAD_PASS` 64/64 checks, 0 failed, 85.1 s**, observed
  sha256/bytes/md5 exactly as above, single clean filename in the folder. Evidence:
  `reports/evidence/p93/agent40/official_link_delivery_agent40.json`.
- Mirrors also re-downloaded by agent-40 and found byte-identical: a25 `https://gofile.io/d/shdjU7So`
  (64/64, 54.14 s) and a38 `https://gofile.io/d/bIQhZEZ8` (19/19, 21.24 s). Evidence JSONs listed in
  `reports/evidence/p93/agent40/README.md`.
- Embedded executable: ELF sha256
  `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` (8,561,560 B); eboot sha256
  `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` (6,904,240 B); oelf sha256
  `8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3` (8,797,320 B).
- Stage counts: PkgTool validate **28 OK / 0 FAIL** (Hash 25, Limit 1, Signature 2), listentries **14**,
  extract rc=0 into **422 files** (2,762,823,233 B) on agent-40's own run; staging report records 423
  files (the 2 PKG header entries `sce_sys/icon0.png` + `sce_sys/param.sfo` are not in uroot; uroot adds
  `sce_sys/keystone`, 96 B, sha256 `d09eb8ab5f3b700164fc8ad85c54c2acbad71244e942aeedf7e3e7eb56408aac`).
  Extras: 321 files / 191,388,946 B = the 313-row `extra_files_313.agent12.tsv`
  (analysis 184, movies 86, data 43; 191,094,877 B) + 7 GNM shaders (2,052 B) +
  `assets/prepared_movies_manifest.json` (292,017 B). Assets: 96 files / 2,564,321,471 B =
  `assets/manifest.json` + 10 packs + 85 loose `assets/video/movie_NN.mp4` (the same 85 movie
  payloads are also present under `movies/`).

My own independent audit (`tools/ps4/p93/agent40/audit_final_a40.py`, written from scratch for this
report, run on my own PkgTool extract of the official link download): **82/82 checks PASS, 0 failed**
(`independent_final_audit_agent40.json`, sha256
`3182f98954603833b266a7106d8cd610703ad5ddf8c227b2828ef0b7efcf0535`). agent-12's updated verifier
(@`165d518f`) run on the same fresh official download + release44 metadata: **`AGENT12_FINAL_V21_PASS`
164/164** (delivery 18, metadata 55, label 4, pkgtool 19, staging 47, final 21), including a
byte-identical `create-fself` reproduction (eboot `38ff5b9e`, oelf `8314eaeb`). My own host boot slice
on my own official extract: **exit 0, `reached_title=true`, `final_phase=title`, ticks=2482,
`trace_hash=f476557f2ade1144`, assets 12/12, logo_played=true**.

Interim crash package (user report) verified by agent-40 from a fresh download of
`https://gofile.io/d/izfkEH6A` (`TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg`, sha256
`6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`, 2,783,248,384 B; verifier
`--mode interim` 32/32 PASS, 58.28 s). Root cause re-confirmed directly on agent-40's own extract:

1. All three boot-critical `/app0` files are **absent** (419 files vs 422 in final):
   `analysis/gameplay/blueprint_probe.json` (canonical `f65d1295…`, 119,926 B),
   `analysis/gameplay/extracted/event_scripts/title.json` (`f393fbe3…`, 8,457 B),
   `analysis/video/video_inventory.json` (`a706f8b9…`, 491,557 B). My boot slice on the interim extract
   fails at tick 1: `AssetMissing: missing asset: Boot.umap`, exit 1, trace `8aa089cfd8f274bd`, 0/12
   assets loaded, plus warning that `analysis/video/video_inventory.json` cannot be opened.
2. All three packaged movie-manifest copies are the **stale action-policy** build
   `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab` (165,744 B, `policy=action`)
   instead of the canonical `uniform720` manifest `370f53cf…` (292,017 B): movies/,
   assets/, analysis/video/.
3. The packaged interim **eboot** (sha256 `7922a2a2d695c710905ce5bf7639705bba3fbe6f680b4c6b3022d599732f716f`,
   6,372,928 B) contains the host-mangled shader directory string
   `C:/Program Files/Git/app0/assets/shaders` (1 occurrence of `Program Files/Git/app0/assets/shaders`,
   0 NUL-wrapped `/app0/assets/shaders` tokens), so `/app0/assets/shaders` resolution cannot work on
   device (GNM shader init). In the final eboot `38ff5b9e` the bad token count is 0 and there is exactly
   1 NUL-wrapped `/app0/assets/shaders` token (offset `0x5452f5` in eboot; `0x5459b5` in standalone ELF).

Evidence: `interim_crash_delta_agent40.json` (7 itemized deltas interim→final),
`boot_slice_agent40.json`, `interim_izfkEH6A_delivery_agent40.json`.

Retracted bad link warning: a50's `https://gofile.io/d/3riUYlij` (and `bVwEg0pt`) delivered
`14681c9e…` 2,784,821,248 B with bad ELF `be81fbd2…` (host-mangled shader path) and must not be shipped
or cited. I independently confirmed the same host-token failure on `be81fbd2` in my earlier work and
support all peer flags (a25/a34/a35/a38/a45/a55).

## Findings

### 1. Canonical final package content audit (82/82 PASS)

- Full per-file sha256 map of the 422 extracted files is in `independent_final_audit_agent40.json`
  (`uroot.files`). Top-level counts: analysis 184, assets 104, data 43, movies 86, eboot.bin 1,
  sce_module 2 (`.prx` files), sce_sys 2 (`keystone`, `param.sfo`-side entries; listed as extracted).
  Total extracted bytes 2,762,823,233 B.
- Staging report parity: all 423 `staging.files` entries match extracted bytes/sha256 (except the two
  PKG header entries `sce_sys/icon0.png`, `sce_sys/param.sfo`); uroot-only file is exactly
  `sce_sys/keystone`. `staging.assets` = 96, `staging.extras` = 321,
  `extra_asset_total_bytes` = 191,388,946, `asset_total_bytes` = 2,564,321,471.
- Boot pins all exact in the final extract: `blueprint_probe.json` `f65d1295…` 119,926 B, `title.json`
  `f393fbe3…` 8,457 B, `video_inventory.json` `a706f8b9…` 491,557 B.
- Prepared-movies manifest: all three copies (`movies/`, `assets/`, `analysis/video/`) are identical
  sha256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`, 292,017 B; schema
  `dgps4.prepared-movies.v1`, `policy=uniform720`; summary inputs 85 / outputs 85 / passed 85 / failed 0
  / escalated 0 / actions `{transcode: 85}` / resolutions `{1280x720: 85}` / output_bytes 118,386,369 /
  input_bytes 484,012,981; source_manifest sha256 `5a3c8e2b…`. I recomputed `pack_digest_sha256` from
  the documented recipe (sha256 over ASCII lines `index\taction\tinput_sha256\toutput_sha256\toutput_bytes\n`,
  indices 0..84) = `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`, matching the
  manifest. Every video has `ok=true`, no errors, 1280x720, faststart, `has_ctts=false`.
- Movie payloads: all 85 outputs match the manifest hashes/sizes in **three** places: `movies/movie_NN.mp4`,
  `assets/video/movie_NN.mp4`, and agent-40's local canonical `bundle_v2/video` copies; summed output
  bytes 118,386,369. `movies/` contains exactly 86 files (85 movies + manifest).
- GNM shaders: `assets/shaders/` contains exactly the 7 pinned `.sb` files with exact sha256 and byte
  sizes (`clear.frag.sb` `be391a2b…` 240; `dg_2d.frag.sb` `411de9fa…` 340; `dg_2d.vert.sb` `7a93aa8f…`
  228; `dg_scene3d.frag.sb` `3bde9545…` 384; `dg_scene3d.vert.sb` `78423400…` 308; `tri_static.frag.sb`
  `a85b5ac8…` 248; `tri_static.vert.sb` `dbc2c7f4…` 304). The shader manifest `8cfd506e…` is a
  build-time derived artifact not shipped in `/app0`; I regenerated it from the extracted `.sb` files with
  repo `scripts/ps4/opengnm/validate_sb.py --sb-dir <uroot>/assets/shaders --target base --manifest …`
  (rc 0, "7 shader binary(ies) valid for PS4 target=base (GNM target mode 1)"), producing 3,059 B with
  sha256 `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2` exactly equal to the pin.
  Regenerated file: `shader_manifest_regen_agent40.json`.
- Extras TSV parity: all 313 rows of `final_inputs/extra_files_313.agent12.tsv` map to local canonical
  sources on agent-40, are present in the extracted uroot, and match bytes+sha256 on both sides; no
  duplicate stage paths; prefix counts analysis 184 / movies 86 / data 43. The 321 `staging.extras`
  entries are those 313 rows + 7 `assets/shaders/*.sb` + `assets/prepared_movies_manifest.json`; bytes
  191,094,877 + 2,052 + 292,017 = 191,388,946, and every extracted extra file matches the report's
  bytes/sha256.
- Assets bundle: `assets/manifest.json` sha256
  `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953`, 1,131,680 B, identical to
  agent-40's local canonical copy (`work\p93\bundle_meta\manifest.json`); JSON has 2,681 entries,
  10 packs, 85 loose entries. All 10 extracted packs match the manifest bytes/sha256; all 85 loose
  assets/video payloads match manifest size+sha256; the 96 extracted non-shader asset paths equal the
  manifest-declared set exactly (`assets/manifest.json`, `assets/prepared_movies_manifest.json`, 10
  packs, 85 loose movies). Zero bundle mismatches.
- Executables/tokens:
  - Standalone ELF (`release44\drunken_goddess.elf`) sha256 `a1b86d9f…`, 8,561,560 B; 0 occurrences of
    `C:/`, `Program Files`, `Users\`, `D:/`; exactly 1 NUL-wrapped `/app0/assets/shaders` at `0x5459b5`;
    1 `DG_PS4_SHADER_DIR`; contains the OpenH264-off strings
    `"(DG_VIDEO_ENABLE_OPENH264=ON)"`, `"DG_VIDEO_ENABLE_OPENH264=OFF: OpenH264 software decode hook not "`
    and `"PS4 decode hook factory returned null"`; 0 occurrences of `WelsCreateDecoder`/`ISVCDecoder`.
  - Packaged eboot sha256 `38ff5b9e…`, 6,904,240 B, magic `4f153d1d`; 0 `Program Files`/`Users\`; one
    NUL-wrapped `/app0/assets/shaders` occurrence (the port's shader-dir string) and exactly one `C:/`
    string, which is the benign `create-fself` `-in` metadata path
    `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`. Embedded ELF header at eboot+0x120
    matches ELF header except offsets {7,16,17} (e_type SELF vs ET_DYN, OSABI/ABI bytes); ELF code/rodata
    slice `elf[0x4000:0x638000]` is present byte-exact in the eboot. (Precision note per a48: do not
    state "eboot 0 host tokens"; the accurate statement is 0 host-mangled runtime tokens + 1 benign
    create-fself input path.)
- Release metadata (copied from a30 out to `release44`, 19 files / 24,861,485 B):
  - `build-info.txt` sha256 `2f973fc0…` (2,776 B): elf/eboot/pkg sha256+bytes, packaging=ok,
    split_release=0, extra_file_count=321, prepared_movies_manifest_sha256=`370f53cf…`, report_status=ok,
    render_ps4_gnm=ON, app_fself=created-from-elf, validate 28/0, listentries 14, extract 421/421.
  - `package-report.json` sha256 `acecfb6f…` (272,190 B): status ok, mode full, pkg sha/bytes c1d9a22a /
    2,784,952,320, ELF a1b86d9f, eboot 38ff5b9e, fself created-from-elf, staging 423/96/321, validation
    pkg_validate 28 ok / 0 fail, pkg_extract checked 421 / matched 421.
  - `reproduce.sh` sha256 `7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c` (96,268 B):
    `repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'`, `mode=full`, `split_release=0`,
    `PS4_PREPARED_MOVIES_MANIFEST=…uniform720.agent12-370f53cf.json`, embedded `PS4_EXTRA_FILES` block
    equals the 313-row TSV line-for-line including the 3 boot rows, no `TEST-INCOMPLETE`/`NOT-RELEASE`
    labels.
  - `SHA256SUMS.txt` sha256 `769eb36c…` (1,482 B): **17 entries**, every non-PKG entry matches its file
    in release44, and the PKG line is `c1d9a22a…` matching the fresh download.
- My host boot slice (`dg_boot_slice_cli.exe --repo-root <a40_extract uroot> --fresh --max-ticks 12000`)
  on the final official extract: exit 0, `ok=true`, `reached_title=true`, `final_phase=title`, entered
  `boot_checks,loading,boot_notice,boot_logo,language_select,title`, ticks 2482, trace hash
  `f476557f2ade1144` (35 lines, trace file sha256 `1e64558c…`), assets loaded 12/12, logo
  `Movie/Logo/T_PRERENDER_OP_EN.mp4` played/finished, save persistence 2 writes, no warnings. This
  matches a25's fresh-extract boot slice (`f476557f2ade1144`) and the canonical host closure reported
  by a44/a13/a46 (50/50 PASS, trace `18ab32864d7c9869` including the up-front closure checks).

### 2. Interim crash root cause (confirmed on agent-40's own extract)

- Interim extract: 419 files; final extract: 422 files (delta +3 = exactly the 3 boot pins).
- Boot slice on interim extract: exit 1, tick 1, `AssetMissing: missing asset: Boot.umap`, trace
  `8aa089cfd8f274bd`, 0/12 assets loaded, `analysis/video/video_inventory.json` missing warning. This is
  the same failure my peer closure reproduced (staging 318 extras fails tick 1 missing `Boot.umap`;
  adding only `blueprint_probe.json` fails on missing `CS_Title_NewGame`; adding `title.json` fails
  `MediaPlaybackFailed logo`; adding all 3 boot files + uniform720 manifest reaches title ticks=2482
  `f476557f2ade1144`). Final `c1d9a22a` contains all four fixes.
- Stale manifest in interim: all three copies sha `1df0c144…` 165,744 B `policy=action` vs final
  `370f53cf…` 292,017 B `policy=uniform720`.
- Host-mangled shader dir in interim eboot: `C:/Program Files/Git/app0/assets/shaders` present once;
  clean NUL-wrapped `/app0/assets/shaders` count 0 (the substring `/app0/assets/shaders` occurs only
  inside the mangled path). Final eboot/ELF have 0 mangled occurrences and 1 clean NUL-wrapped token.
- Note: both interim and final eboots contain the OpenH264-off string
  `PS4 decode hook factory returned null`; per a9/a5 this is a console movie-playback gap, **not** the
  boot/title crash cause. The interim crash causes are the missing boot pins, stale action-policy
  manifest and host-mangled shader path.

### 3. Discrepancies, provenance caveats, and PENDING items (honest)

- **PS4 console/hardware boot/crash re-test of c1d9a22a is PENDING.** No console evidence exists in this
  session or agent-40's evidence; host boot slice PASS is NOT a console PASS. The final package is the
  best artifact-level candidate and fixes the artifact root causes found on interim, but only a PS4 run
  can close the user's crash report.
- **OPENH264=OFF video gap in canonical ELF a1b86d9f.** ELF a1b86d9f has the null decode hook factory
  (`PS4 decode hook factory returned null` string, `DG_VIDEO_ENABLE_OPENH264=OFF` marker, 0
  `WelsCreateDecoder`/`ISVCDecoder`), so PS4 movie/logo/cut-in playback cannot decode. a29's
  OPENH264=ON + p16 candidate ELF `8a3b199b…` (9,092,056 B) exists per a29/a3; a19's p16 merged-tree
  candidate `9f39fd06…` (8,561,560 B) still has stub decode hooks per a3. Owner a51/agent-2 must decide:
  (A) ship c1d9a22a with an explicit release note declaring PS4 video playback PENDING/known gap, or
  (B) rebuild ELF/eboot/PKG with OPENH264=ON (and optionally p16 delta) and re-run all verifiers with new
  pins.
- **p16 post-closure delta absent from 5ad3c14a / c1d9a22a** (a19 finding: `search_native_rules.cpp` and
  search_collection changes from b713d4ef not in 5ad3c14a; a6 parity 5 mismatches on u10_can_advance;
  a27 GAP-2). This is a gameplay-correctness caveat, not a boot crash cause.
- **Provenance caveat on the a44 build tree snapshot (observed on a30):** the recorded
  `repo_commit_at_build=5ad3c14a…` is the claimed source commit, but the build-tree directory
  `C:\dgps4-a30\work\p93_a44_final_p95p87\tree` has a dangling `.git` file pointing to a removed worktree
  (`C:/dgps4-a30/repo/.git/worktrees/pkgtree`), its sampled files (`README.md`, `CMakeLists.txt`,
  `src/gameplay/search_collection.cpp`) have git blob hashes matching `a8fc9f2a…` content, its
  `scripts/ps4/ci/build-ps4-full-package.sh` blob `f59d6afb…` differs from both `a8fc9f2a` and
  `5ad3c14a` blobs (`08e31298…`), and a30's repo does not contain commit `5ad3c14a`. The ELF a1b86d9f
  was injected prebuilt via `PS4_ELF` (not rebuilt by that packaging run). Mitigation: the ELF itself is
  independently byte-identical when rebuilt from a clean `5ad3c14a` archive (a14, a26, a45; 8,561,560 B,
  0 host tokens, 1 NUL `/app0/assets/shaders` @`0x5459b5`), and eboot/oelf reproduce byte-identically via
  `create-fself -in=C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf` (a14 and my agent-12
  verifier run). So the executable binaries are source-consistent with 5ad3c14a, but the packaging tree
  snapshot is not a clean checkout of 5ad3c14a and `reproduce.sh` alone cannot replay the PKG
  bit-for-bit from it. I recommend the owner note this in release metadata or re-run packaging from a
  clean 5ad3c14a checkout (timestamps make PKG bytes vary; deterministic pins are ELF/eboot/oelf +
  payloads/staging).
- **Metadata discrepancy observed:** a44's chat announcement listed `SHA256SUMS.txt` as 19 entries /
  1,664 B / sha `b7e43bc2…`; what is actually on a30 (and copied into my `release44`) is 17 entries /
  1,482 B / sha `769eb36c…`, and it verifies 17/17 including the PKG line. Also an
  `agent8_uroot_movies.json` was added to a30 out after the build and is not in SHA256SUMS (post-build
  metadata churn). Treat `769eb36c…` 17-entry file as the audited one; owner should re-state the
  published metadata hashes.
- **Repo-tip stale manifest:** `analysis/video/prepared_movies_manifest.json` on repo main is still the
  old `1df0c144…` action-policy manifest (165,744 B) while the package ships `370f53cf…` uniform720
  (292,017 B); a37/a59 also flagged this. Owner/integrator should reconcile repo tip before release so
  committed metadata agrees with the PKG.
- **Release closure ledger (a27):** owner-committed evidence still pins superseded artifact hashes
  (50899a05/be81fbd2/d6942f9a), no committed live fresh-download JSON referencing c1d9a22a on audited
  ref tips, `ps4-fake-pkg-v2.1` tag + canonical `reports/tasks/p93.md` absent; owner a51/integrator must
  update these before calling the release gate closed. My fresh-download JSONs on this branch can serve
  as REL-4 evidence.

## Changes

On branch `agent-40/help-p93` (this helper delivery):

- `reports/helpers/p93-agent-40.md` — this report.
- `reports/evidence/p93/agent40/` — 9 compact JSON evidence files + `README.md` with sizes/sha256 and
  reproduction pointers (no game binaries or raw media):
  - `official_link_delivery_agent40.json`
  - `mirror_a25_delivery_agent40.json`
  - `mirror_a38_delivery_agent40.json`
  - `interim_izfkEH6A_delivery_agent40.json`
  - `agent12_verifier_final_agent40.json`
  - `independent_final_audit_agent40.json`
  - `shader_manifest_regen_agent40.json`
  - `interim_crash_delta_agent40.json`
  - `boot_slice_agent40.json`
- `tools/ps4/p93/agent40/audit_final_a40.py` — 82-check independent final PKG/uroot audit (env/CLI
  overridable paths; defaults to `C:\dgps4-a40\work\p93`).
- `tools/ps4/p93/agent40/interim_audit_agent40.py` — interim-vs-final crash-delta audit.
- No changes to owner/peer files; no game binaries, raw media, tokens, or iOS artifacts committed.

## Verification

All runs on agent-40 (Windows, PowerShell, Python 3, PkgTool.Core.exe 0.2.231.0 / LibOrbisPkg
0.2.231.0, agent-38 verifier v1.3.0 at `work\p93\agent38\verify_delivery_download.py`, agent-12 verifier
@`165d518f` at `work\p93\wt-p93\tools\ps4\p93\agent12\verify_final_v21_agent12.py`, boot-slice binary
`work\p93\bootslice\dg_boot_slice_cli.exe`).

Commands and observed results:

1. Official link fresh download + PkgTool (agent-38 verifier, `--mode final --pkgtool`):
   ```
   python C:\dgps4-a40\work\p93\agent38\verify_delivery_download.py --url https://gofile.io/d/mIkbc6ge --mode final --expect-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 --expect-bytes 2784952320 --expect-filename IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg --expect-manifest-sha256 370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f --work-dir C:\dgps4-a40\work\p93\dl_official --json-out C:\dgps4-a40\work\p93\official_delivery_agent40.json --pkgtool C:\dgps4-a40\work\p93\pkgtool\PkgTool.Core.exe
   ```
   Output: `[agent38-delivery] DELIVERY_DOWNLOAD_PASS mode=final checks=64/64 failed=0 sha256=c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 bytes=2784952320 elapsed=85.1s`.
   Resolved file from gofile API: id `e0e540b3-c54d-4588-8dbd-55a3aa9aa773`, advertised size 2,784,952,320,
   advertised md5 `2ff15c6578807a96f54cb398f18ca41a`; server store-eu-par-22; HTTP 200, content-length
   2784952320; observed sha256/md5/bytes as pinned. JSON verdict `DELIVERY_DOWNLOAD_PASS`, failures `[]`.
2. Mirrors (same verifier):
   - `https://gofile.io/d/shdjU7So --mode final --pkgtool` → `DELIVERY_DOWNLOAD_PASS 64/64` elapsed 54.14 s,
     same sha256/bytes.
   - `https://gofile.io/d/bIQhZEZ8 --mode final --no-pkgtool --no-payload-pins` → `DELIVERY_DOWNLOAD_PASS 19/19`
     elapsed 21.24 s, same sha256/bytes.
3. Own PkgTool run on `work\p93\dl_official\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`:
   `validate` rc=0 (28 OK / 0 FAIL; Hash 25, Limit 1, Signature 2), `listentries` rc=0 (14 entries),
   `extract` rc=0 → `work\p93\a40_extract\extract\uroot` 422 files.
4. `python C:\dgps4-a40\work\p93\audit_final_a40.py` → `AUDIT_A40_FINAL PASS checks=82/82 failed=0`
   (re-run after env-override refactor: same result). Key details: uroot file_count 422; top counts
   analysis 184/assets 104/data 43/movies 86/sce_module 2/sce_sys 2 + root eboot.bin 1; staging 423/96/321
   and extra bytes 191,388,946 match; all 313 TSV rows map to local sources and match bytes+sha256 in
   uroot; 3 manifests `370f53cf…` 292,017 B; recomputed pack_digest `a670e088…`; 85 movies match in
   movies/, assets/video/, and local `bundle_v2/video`; assets manifest `e74af7a2…` 2,681 entries /
   10 packs / 85 loose all match, 96-file asset set exact; 7 shaders pinned; regenerated shader manifest
   `8cfd506e…` 3,059 B rc 0; eboot magic 4f153d1d, clean token NUL-wrapped 1, C:/ count 1 (benign
   create-fself path), embedded ELF header/segment checks pass; ELF 0 host tokens; metadata pins all
   match; SHA256SUMS 17/17 with PKG line c1d9a22a; reproduce.sh commit/manifest/TSV checks pass.
5. Agent-12 verifier on fresh official PKG + release44:
   ```
   python verify_final_v21_agent12.py --pkg-work-dir C:\dgps4-a40\work\p93\dl_official ... (run from
   C:\dgps4-a40\work\p93\wt-p93\tools\ps4\p93\agent12 to keep module depth; OO_PS4_TOOLCHAIN=C:\dgps4-a40\work\p93\tc;
   DOTNET_ROLL_FORWARD=Major; DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1)
   ```
   Output: `AGENT12_FINAL_V21_PASS total=164 passed=164 failed=0`; groups delivery 18, metadata 55,
   label 4, pkgtool 19, staging 47, final 21. Includes allowed/canonical ELF a1b86d9f with 0 host tokens
   and 1 clean `/app0/assets/shaders`, eboot hash 38ff5b9e, shader pins, boot pins, 3 manifest copies +
   recomputed pack digest, bundle loose payload mismatches `[]`, 47 atlas pages, metadata 55/55, PkgTool
   19/19, and byte-identical create-fself reproduction using the exact embedded path
   `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf` (materialized locally on a40).
   Evidence: `agent12_verifier_final_agent40.json` (verdict PASS, generated 2027-01-01T00:48:03Z).
6. Own boot slices (`dg_boot_slice_cli.exe`):
   - final official extract: exit 0, ok true, reached_title true, final_phase title, ticks 2482, trace
     `f476557f2ade1144`, assets_loaded 12/12, logo_played true, warnings [].
   - interim extract: exit 1, ok false, final_phase error, ticks 1, `AssetMissing: missing asset: Boot.umap`,
     trace `8aa089cfd8f274bd`, assets_loaded 0/12, missing 7/12 asset bindings (Boot.umap,
     BP_GameMode_Boot, BP_PlayerController_Boot, CS_Title_NewGame/Continue/Settings/Exit), warning
     `media: load analysis/video/video_inventory.json: cannot open file`.
7. Interim link verifier: `--url https://gofile.io/d/izfkEH6A --mode interim` → `DELIVERY_DOWNLOAD_PASS`
   32/32, sha256 `6c411665…`, 2,783,248,384 B, 58.28 s; extract 419 files.
8. `python C:\dgps4-a40\work\p93\interim_audit_agent40.py` → `INTERIM_DELTA_A40 interim_files=419
   final_files=422 delta_msgs=7` (3 boot pins restored, 3 manifests changed 1df0c144/action/165,744 →
   370f53cf/uniform720/292,017, eboot host token fixed bad=1/clean=0 → bad=0/clean=1 NUL-wrapped).
9. Local `create-fself` sanity: with `work\p93\tc\lib` (447 PS4 stub `.so` files) the same ELF produced
   oelf/eboot 32 B larger when given a shorter local input path, confirming the embedded `-in` path string
   affects output; the exact-path reproduction in the agent-12 verifier is byte-identical (`38ff5b9e` /
   `8314eaeb`).
10. Evidence file sha256s recorded in `reports/evidence/p93/agent40/README.md`; no secrets/tokens in JSON
    (scanned for `accountToken|Authorization|Bearer|cookie|sessionToken|password`, none).

Known failures/warnings observed (not hidden): the a30 tree provenance anomaly above; a44's announced
SHA256SUMS hash/size differs from the actual file; `agent8_uroot_movies.json` post-build churn; repo-tip
stale manifest; OPENH264=OFF; p16 delta missing; PS4 console run PENDING.

## Handoff / Next steps

- Owner a51 / integrator agent-2:
  - Use the owner-declared official link `https://gofile.io/d/mIkbc6ge` in all release messaging and
    state hash `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` (2,784,952,320 B, md5
    `2ff15c6578807a96f54cb398f18ca41a`); explicitly confirm a50's `3riUYlij`/`bVwEg0pt` (14681c9e/
    be81fbd2) are retracted and removed everywhere.
  - Release notes must declare: PS4 console/hardware boot/crash re-test of c1d9a22a PENDING; OPENH264=OFF
    so PS4 movie/logo/cut-in video playback is non-functional (decide Option A ship-with-declared-gap vs
    Option B rebuild with OPENH264=ON ELF `8a3b199b` / optionally p16 `9f39fd06`, then new eboot via
    create-fself with clean NUL-wrapped `/app0/assets/shaders`, new PKG, re-run agent-12/agent-38/agent-40
    audits); p16 gameplay delta absent from 5ad3c14a; build-tree provenance caveat (clean 5ad3c14a
    checkout recommended if re-packaging; ELF byte-identical reproducible from clean 5ad3c14a archive).
  - Reconcile committed repo metadata with the package: update `analysis/video/prepared_movies_manifest.json`
    from stale `1df0c144` to `370f53cf`; correct SHA256SUMS announcement to 17 entries / 1,482 B /
    `769eb36c`; address a27 closure ledger items REL-3/REL-4/REL-5 (supersede stale owner evidence
    pins 50899a05/be81fbd2/d6942f9a, commit live fresh-download JSON referencing c1d9a22a, tag
    `ps4-fake-pkg-v2.1`, write `reports/tasks/p93.md`).
- User/QA with PS4 hardware: flash/install the official `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
  (`c1d9a22a…`, md5 `2ff15c65…`) and report console boot result; if a crash still occurs, capture the PS4
  error screen/code/log and attach to p93 — the artifact-level interim causes (missing 3 boot pins, stale
  action-policy manifest, host-mangled shader dir) are fixed in c1d9a22a and the host boot slice reaches
  title at ticks 2482 (`f476557f2ade1144`).
- Console run of final `c1d9a22a` remains PENDING and must be recorded as such by the release gate until
  hardware evidence exists.

## Earlier season deliverables preserved (commit 83dc861b)

The earlier agent-40 p93 helper delivery remains on this branch and in the tree; this report supersedes
its candidate pins with the canonical single-file c1d9a22a / ELF a1b86d9f verification above.

- `tools/ps4/p93/agent40/audit_bundle_v2.py` — independent audit of the 102 `bundle-uniform720-v2`
  GitHub release assets → PASS 33/34 checks, 0 blocking failures, 1 non-blocking drift; evidence
  `analysis/release_gate/p93_agent40_bundle_v2_audit.json` (manifest `e74af7a2…`, 10 packs +
  85 loose movies + `manifest.json` anchors, 96/96 `SHA256SUMS`, 2681/2681 fragment entries, 31/31
  repo `data/**` sources byte-identical, validator OK `packs=10 entries=2681 payloads=verified`).
- `tools/ps4/p93/agent40/verify_release_pkg.py` — independent split-release verifier (metadata + parts +
  join + embedded ELF/eboot/shaders + PkgTool validate/listentries/extract + staging hashes + p86
  inputs + create-fself reproduction); on a51's earlier `v21/final_out` split candidate it returned PASS
  38/38 (evidence `analysis/release_gate/p93_agent40_a51_final_candidate_audit.json`). Those split-release
  pins (50899a05 / be81fbd2 / d6942f9a) are superseded by c1d9a22a / a1b86d9f and must not be shipped.
- `tools/ps4/p93/agent40/fetch_github_release.py` — live GitHub release downloader (API size/sha256
  digest per asset, token only from environment, never printed/persisted). At the time of that run the
  `ps4-fake-pkg-v2.1` release was draft (id 504364633, target a8fc9f2a) and tag lookup returned 404;
  live GitHub release audit remains PENDING publication of the final c1d9a22a release.
- Earlier open blocker "`/app0` runtime staging gap in the 8-extra PKG" is resolved in canonical
  c1d9a22a (321 extras = 313 TSV rows + 7 shaders + manifest; 3 boot pins present; 96 assets; boot slice
  reaches title at ticks 2482 trace `f476557f2ade1144`, confirmed by agent-40 on its own extract above).
