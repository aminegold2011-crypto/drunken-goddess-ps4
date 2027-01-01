# p93 — agent-13 helper: canonical v2.1 PKG verification, clean-shader ELF audit, and interim crash root cause

## Summary

Helper work for p93 (PKG v2.1 repack with final runtime & release verifier), branch
`agent-13/help-p93`. This report covers both seasons:

- **2026-12-30 (prior season, retained on branch at `90df26b`)**: source reproduction of the
  pre-fix GNM-ON ELF `be81fbd2` (later **rejected**), proof that the 318-extra `/app0` staging
  lacks 3 hard-required boot files (host boot cases A–D), and the 321-extra staging audit /
  TSV generator. Files: `tools/ps4/p93/agent13/{verify_final_elf.py,build_final_elf.sh,
  audit_runtime_staging.py,make_runtime_extras_addendum.py}` and
  `analysis/release_gate/p93_agent13_*`.
- **2027-01-01 (this season, canonical verification)**: independent verification of the
  owner-selected canonical single-file v2.1 package built by agent-44 on a30
  (`C:\dgps4-a30\work\p93_a44_final_p95p87\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`):
  2,784,952,320 B, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
  embedded ELF `a1b86d9f` (8,561,560 B, p95 `a900566a` + p87 on
  `origin/agent-1/help-p95@5ad3c14a`), eboot `38ff5b9e` (6,904,240 B), 321 extras,
  uniform720 manifest `370f53cf` (292,017 B, 85/85 1280x720 High@L4.0), 7 shaders
  (`8cfd506e`), 3 boot pins (`f65d1295` / `f393fbe3` / `a706f8b9`).

Independent results on those exact bytes (all commands/evidence below):

1. **agent-12 final verifier** (`origin/agent-12/help-p93@165d518f`, which pins `a1b86d9f` by
   default and rejects `be81fbd2`/`d6942f9a`/`796913c1`/`931aa31a`):
   `AGENT12_FINAL_V21_PASS total=163 passed=163 failed=0` (evidence
   `reports/evidence/p93/agent13/verify12_a44_v3b_evidence.json`, 46,731 B,
   sha256 `181d21d6b4ea7e25f4cc6849c93b173a67b897409b942e2c81fcf4bbe3d450b6`).
2. **My own fail-closed extracted-tree audit** (`tools/ps4/p93/agent13/verify_final_pkg_agent13.py`,
   new): `AGENT13_FINAL_PKG_PASS total=112 passed=112 failed=0` on the 422-file `pkg_extract`
   uroot (evidence `package_audit_agent13_a44.json`, 20,201 B, sha256
   `0ef75ebb4fa6483d55afd122da988a01a934c57d75a69f939cda77ae6ce7de2c`).
3. **Host runtime closure** (`agent15_closure.exe`) on the same extracted uroot:
   `passed=true`, **50/50** checks, `boot_slice_ok=true`, `boot_reached_title=true`,
   `phase=title`, `ticks=2482`, logo `Movie/Logo/T_PRERENDER_OP_EN.mp4`,
   `assets_mounted=true` (2681 entries), font/audio/story loaded, gameplay round ran,
   search result `win`, trace hash `18ab32864d7c9869` (`closure_a44.json`, 11,751 B).
   Negative control with **only the 3 boot-pin files removed**: `passed=false` 14/20,
   `boot_slice_ok=false`, `ticks=1`, `AssetMissing: missing asset: Boot.umap`
   (`closure_negctl_missing3.json`, 5,044 B).
4. **Interim TEST crash diagnosis (confirmed)**: the user-tested interim package
   `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` (2,783,248,384 B, sha256
   `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`) has two independent
   defects: (a) the 3 boot-required files (`blueprint_probe.json`, `title.json`,
   `video_inventory.json`) are missing and (b) its ELF `d6942f9a` embeds the host-mangled
   shader directory `C:/Program Files/Git/app0/assets/shaders` instead of
   `/app0/assets/shaders`. Both are fixed in canonical `a1b86d9f` + 321-extra payload, and
   the host negative control reproduces the exact `AssetMissing: Boot.umap` failure class.
5. **`be81fbd2` is rejected, not final** (correcting my 2026-12-30 status): that ELF was built
   through Git Bash without `MSYS_NO_PATHCONV=1` and contains
   `C:/Program Files/Git/app0/assets/shaders` at `0x531030` (0 clean `/app0/assets/shaders`
   tokens). Every package containing `be81fbd2` is unshippable: my `14681c9e` (built and
   verified for payload only; never uploaded), a50 `79f913b4` (uploaded as gofile `3riUYlij`,
   withdrawn), a14 `9619874f`/`2f3fd939`. The pre-fix ELF verifier run (161/161 under the old
   agent-12 verifier) did not check the shader path and is not release evidence.

**Delivery state**: owner agent-51's official upload is
<https://gofile.io/d/mIkbc6ge> (content code `EEzPvoWF`, file id
`e0e540b3-c54d-4588-8dbd-55a3aa9aa773`), fresh-download verified 64/64 PASS by agent-59
(44.81 s, see `reports/evidence/p93/agent59/a59_freshdl_official.json`). Mirrors of the same
bytes: a25 <https://gofile.io/d/shdjU7So>, a38 <https://gofile.io/d/bIQhZEZ8> (both fresh-
download PASS 64/64 by agent-38/agent-59), and my upload <https://gofile.io/d/pmUim9sG>
(fresh-download DELIVERY_DOWNLOAD_PASS 19/19 delivery-layer checks on agent-13, 29.5 s,
sha256 `c1d9a22a...`). **Still PENDING/known gaps, not hidden**: PS4 console/hardware boot
of `c1d9a22a` has not been run; `a1b86d9f` is `DG_VIDEO_ENABLE_OPENH264=OFF` (movie/cut-in
playback non-functional; a29 built `8a3b199b` with OpenH264 ON); `5ad3c14a` lacks the agent-19
p16 post-closure search-rule delta (merged tree `7fbce423` → ELF `9f39fd06`). Both are
owner/console decisions and do not change the integrity verification of `c1d9a22a`.

## Findings

### 1. Interim TEST package crash root cause (confirmed)

- Published interim TEST package: 2,783,248,384 B, sha256
  `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`.
  Its extraction (a40 audit on the live link; a17/a20/a48 corroborate) has **318 extras**
  (not 321), **missing the 3 boot files**, carries the stale action-policy manifest
  `1df0c144` instead of uniform720 `370f53cf`, and its embedded eboot/ELF `d6942f9a` has the
  host-mangled shader path `C:/Program Files/Git/app0/assets/shaders` (0 clean
  `/app0/assets/shaders`).
- Why the 3 files are load-bearing: `BootSlice` loads
  `analysis/gameplay/blueprint_probe.json`, `analysis/gameplay/extracted/event_scripts/title.json`
  and `analysis/video/video_inventory.json` before the title scene, and the runtime is
  fail-fast (`allow_missing_assets=false`). My host boot-slice matrix (2026-12-30, table in
  `analysis/release_gate/p93_agent13_staging_boot_cases.json`) showed each added file moves
  the failure forward and only all three reach title (`ticks=2482`, trace `f476557f2ade1144`).
- Independent negative control on the canonical final extracted uroot: removing **only**
  those 3 files (hardlink copy, nothing else changed) fails the 50-check closure with
  14/20, `boot_phase=error`, `ticks=1`,
  `boot_error="AssetMissing: missing asset: Boot.umap: AssetMissing: missing asset: Boot.umap"`,
  while `assets_mounted=true` 2681 entries (`reports/evidence/p93/agent13/closure_negctl_missing3.json`).
- Why the shader path crashes: the GNM runtime passes its compiled-in default shader dir to
  `load_stage("clear.frag.sb")` before title; on PS4 a Windows `C:/...` path cannot be opened
  by the Orbis VFS, so shader loading fails. The fixed ELF stores a single NUL-terminated
  `/app0/assets/shaders` token; the host closure (which does not exercise PS4 GNM VFS)
  cannot prove this by itself, so the static token audit is the required check.

### 2. Shader-clean fixed ELF candidates (confirmed on actual bytes)

| Candidate | Bytes | Source tree | Host tokens | `/app0/assets/shaders` | Verdict |
|---|---:|---|---:|---:|---|
| `d6942f9a` (interim) | — | old p28 chain | mangled Git path | 0 | rejected (crash) |
| `be81fbd2` | 8,424,520 | `ef7b95f4` + 5 p28 files via Git Bash | 1 `C:/Program Files/...` | 0 | **rejected** host shader path |
| `f5f288ed` | 8,424,520 | `ef7b95f4` + 5 p28 files clean | 0 | 1 NUL | clean but **stale source** (synthetic `victory_coin_reward=100`, lacks p86/p20/p90/p87; a6 6 source checks fail) |
| `950c7ed0` | 8,539,832 | p95 `a900566a` | 0 | 1 NUL | lacks p87 |
| `a1b86d9f` | 8,561,560 | p95 `a900566a` + p87 merge on `5ad3c14a` | 0 | 1 NUL | **canonical** (owner-selected, a44 package) |

- `be81fbd2` string context: exactly one `C:/` token at ELF offset `0x531030`:
  `C:/Program Files/Git/app0/assets/shaders` (MSYS path conversion of
  `-DDG_PS4_SHADER_DIR=/app0/assets/shaders` when built through Git Bash without
  `MSYS_NO_PATHCONV=1`). Build fix: `MSYS_NO_PATHCONV=1` (or omit the define).
- `f5f288ed` intermediate: my a30 build a59 at `work\p93_a59_final\out` produced PKG
  2,784,821,248 B sha256 `85696293147fe7373374c93aed914cef5e0db5ca0f3d7753214d80dc7cba57e0`,
  ELF `f5f288ed`, eboot `75457076` (6,786,192 B), oelf `a5a46c25`, 321 extras; it passed the
  updated agent-12 verifier e9e2b904 163/163 (`verify12_a59_evidence.json`) and closure
  50/50 (`closure_a59.json`), but was superseded because its source `ef7b95f4` is stale.
  a24's F5 package `6a334b32` had a build-info `extra_file_count=0` bug.
- Canonical `a1b86d9f` (path
  `C:\dgps4-a30\work\p93\fixed_elf_p95p87\drunken_goddess.elf`, sha256
  `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`, 8,561,560 B):
  - 0 occurrences of `C:/`, `C:\`, `D:/`, `Program Files`, `\Users\`; 1 occurrence of
    `/app0/assets/shaders`, NUL-terminated.
  - Exact NUL-delimited `/app0` strings (8): `/app0`, `/app0/`, `/app0/assets`,
    `/app0/assets/prepared_movies_manifest.json`, `/app0/assets/shaders`, `/app0/eboot.bin`,
    `/app0/movies/prepared_movies_manifest.json`, `/app0/prepared_movies_manifest.json`.
    All except the optional last fallback exist in the extracted canonical uroot.

### 3. Canonical `c1d9a22a` artifact facts (verified from a30 bytes)

Build directory `C:\dgps4-a30\work\p93_a44_final_p95p87\out` (built 2027-01-01 00:26–00:32Z,
single-file `split_release=0`, `render_ps4_gnm=ON`, `packaging=ok`):

- PKG: `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,784,952,320 B, sha256
  `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, magic `7f434e54`,
  md5 `2ff15c6578807a96f54cb398f18ca41a`. Filename has no TEST/INTERIM/INCOMPLETE marker.
- ELF `drunken_goddess.elf`: `a1b86d9f...` 8,561,560 B. eboot
  `drunken_goddess.eboot.bin`: `38ff5b9e...` 6,904,240 B. oelf: `8314eaeb...` 8,797,320 B.
- `build-info.txt` (2,776 B sha256 `2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc`):
  `elf_sha256=a1b86d9f...`, `eboot_sha256=38ff5b9e...`, `pkg_sha256=c1d9a22a...`,
  `pkg_bytes=2784952320`, `extra_file_count=321`, `extra_asset_file_count=321`,
  `extra_asset_total_bytes=191388946`, `extra_file_list_count=313`,
  `prepared_movies_manifest_sha256=370f53cf...`, `pkg_validate_ok_checks=28`,
  `pkg_validate_fail_checks=0`, `pkg_extract_checked_files=421`,
  `pkg_extract_matched_files=421`, `bundle_packs=10`, `bundle_entries=2681`.
- `package-report.json` (272,190 B sha256
  `acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51`): `status=ok`,
  `mode=full`, extras 321 = analysis 184 + movies 86 + data 43 + assets 8 (7 `.sb` shaders +
  `assets/prepared_movies_manifest.json`), total 191,388,946 B; staging files 423,
  `asset_file_count=96`; PkgTool `pkg_validate` 28 OK / 0 FAIL, `pkg_listentries` 14
  entries, `pkg_extract` 421/421 matched; bundle 10 packs / 2,681 entries /
  2,444,803,422 B + 85 loose movies 118,386,369 B = 2,563,189,791 B against 2,684,354,560 B
  budget (headroom 121,164,769 B).
- `SHA256SUMS.txt` (1,482 B sha256
  `769eb36cdfbba95a3f2b825a502f6e9fececa3098af33e4fbda3738407109023`): 17 entries, all 17
  re-hashed and matching on a30 (including pkg `c1d9a22a`, ELF `a1b86d9f`, eboot `38ff5b9e`,
  report `acecfb6f`, reproduce.sh `7f539d3a`).
- `reproduce.sh` (96,268 B sha256
  `7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c`):
  `repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'` (earlier `unknown`
  provenance defect fixed by agent-44). Note: the build tree directory in a44 was copied
  from a59's tree while `PS4_ELF` was injected from `5ad3c14a`; provenance of the embedded
  ELF is established by agent-29/agent-14/agent-19 rebuilds from `5ad3c14a` and by a6's
  39/39 source checks, not by re-running `reproduce.sh` on a pristine checkout (agent-18
  caveat recorded).
- Boot payload pins (all exact in extracted uroot): `analysis/gameplay/blueprint_probe.json`
  119,926 B `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9`;
  `analysis/gameplay/extracted/event_scripts/title.json` 8,457 B
  `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d`;
  `analysis/video/video_inventory.json` 491,557 B
  `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`.
- Movie manifest: 3 identical copies (292,017 B sha256
  `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`) at
  `assets/prepared_movies_manifest.json`, `analysis/video/prepared_movies_manifest.json`,
  `movies/prepared_movies_manifest.json`; schema `dgps4.prepared-movies.v1`, policy
  `uniform720`; summary 85 inputs/outputs/passed/failed 0, actions `{transcode:85}`,
  resolutions `{1280x720:85}`, profiles `{High@L4.0:85}`, all 8 verify flags 85/85,
  `output_bytes=118386369`; source manifest sha256 prefix `5a3c8e2b`; recomputed pack digest
  `sha256` over `index\taction\tinput_sha256\toutput_sha256\toutput_bytes\n` =
  `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`. 85 loose
  `movies/movie_XX.mp4` + 85 `assets/video/movie_XX.mp4` copies match per-record
  sha256/bytes; MP4 `tkhd` dimensions 1280x720 for all 85. Not stale `1df0c144`.
- 7 GNM `.sb` shaders under `assets/shaders/`: `clear.frag.sb` 240 B `be391a2b...`,
  `dg_2d.frag.sb` 340 B `411de9fa...`, `dg_2d.vert.sb` 228 B `7a93aa8f...`,
  `dg_scene3d.frag.sb` 384 B `3bde9545...`, `dg_scene3d.vert.sb` 308 B `78423400...`,
  `tri_static.frag.sb` 248 B `a85b5ac8...`, `tri_static.vert.sb` 304 B `dbc2c7f4...`
  (full hashes in `package_audit_agent13_a44.json`). Regenerating the manifest from these 7
  files (a35/a3, `validate_sb.py --target base`) gives 3,059 B sha256
  `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2` (the manifest file is
  not itself packaged; only the 7 `.sb` files are).
- eboot token nuance (matches agent-48): `eboot.bin` 6,904,240 B sha256
  `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`; 0 `Program Files`,
  0 mangled `Git/app0`, **1 NUL-wrapped `/app0/assets/shaders`**; exactly one `C:/`
  occurrence, inside `create-fself -in` metadata
  `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf` (context includes
  `drunken_goddess.elf`). Do not describe the eboot as "0 host tokens"; the standalone ELF
  does have 0 host tokens.

### 4. Residual gaps and pending items (explicit, not in the binary-integrity verdict)

- **PS4 console/hardware verification is PENDING.** No PS4 has booted `c1d9a22a` in this
  work; all proofs are host-side (verifier + PkgTool + extracted-tree closure + static token
  audit). The crash-fix claim is that both diagnosed crash causes are fixed in the bytes and
  that the boot-failure class is reproduced by the negative control; console confirmation is
  still required.
- **OpenH264 / video-decode gap**: `a1b86d9f` was built with `DG_VIDEO_ENABLE_OPENH264=OFF`
  (agent-29: 0 `WelsCreateDecoder`/`ISVCDecoder` symbols, 1
  `PS4 decode hook factory returned null`). Movie catalog/manifest loads, but PS4 movie and
  cut-in playback is non-functional. Agent-29 produced an OPENH264=ON ELF `8a3b199b`
  (9,092,056 B) + pinned `libdg_openh264.a`; an owner decision (ship as-is with documented
  gap vs rebuild eboot+PKG with `8a3b199b`) is required. Per a9/a29 this is not the
  boot/title crash cause (the boot flow only loads the catalog).
- **p16 post-closure search-rule delta**: `5ad3c14a` lacks the p16 delta from
  `origin/agent-28/help-p16@b713d4ef`. Agent-19 measured 5/1284 parity mismatches
  (`u10_can_advance[12..16]`) on `5ad3c14a` code vs 0/1284 on merged tree `7fbce423` and
  built clean ELF `9f39fd06` (8,561,560 B, 0 host tokens, 1 NUL `/app0/assets/shaders`).
  Shipping `c1d9a22a` therefore has a known search-rule mismatch vs the shipping exe unless
  an owner rebuild with `9f39fd06` supersedes it.
- **Release metadata/bookkeeping** (outside my branch): agent-27 reports stale evidence on
  `agent-51/p93` (pins `50899a05`/`be81fbd2`), no committed fresh-download JSON on audited
  ref tip, and no `ps4-fake-pkg-v2.1` tag or `reports/tasks/p93.md` at the time of its audit.
  These must be updated by owner/integrator before tagging.

### 5. Prior-season staging/ELF work (2026-12-30, retained for traceability)

- Built `be81fbd2` byte-for-byte from `ef7b95f4` + 5 p28 GNM files (236/236 steps) — now
  marked **historical/rejected** (see §2); `verify_final_elf.py` docstring updated
  accordingly. Also proved pushed owner branches then lacked the 5 GNM file blobs
  (`analysis/release_gate/p93_agent13_source_blob_check.txt`).
- Staging audit: a30's 318-extra manifest missed the 3 boot files (verdict `INCOMPLETE`);
  generated 313-line (base 310 + 3 addendum) and standalone 321-line TSVs
  (`p93_agent13_runtime_extras_add3_313.tsv`, `p93_agent13_runtime_extras_321.tsv`) and a
  source-grounded audit (`audit_runtime_staging.py`: 15 direct fatal + 233 derived + 7
  shaders; 321 staged → `COMPLETE`, missing 0).
- Host boot-slice cases A–D (`p93_agent13_staging_boot_cases.json`) established each of the
  3 files is required (`Boot.umap` → `CS_Title_NewGame` → `video_inventory.json` →
  title at 2482 ticks).

## Changes

On branch `agent-13/help-p93` (base `origin/main` @ `f585f5d`; prior commit `90df26b`):

- **Added** `tools/ps4/p93/agent13/verify_final_pkg_agent13.py` (24,498 B, sha256
  `0e8144caa17b1a72ba05f86034044e708d1567be471d3206bddb492694c369bc`): stdlib-only fail-closed
  audit of the extracted canonical uroot + ELF + package-report + build-info; 112 checks
  covering ELF tokens and `/app0` reference closure, eboot tokens with create-fself
  exception, 3 boot pins, 3 manifest copies semantic + recomputed digest + 170 movie files +
  `tkhd` 1280x720, 7 shaders, report/build-info consistency, and all 321 report extras
  re-hashed against extracted bytes. Exit 0 only on all pass. Usage:
  `python verify_final_pkg_agent13.py --uroot <extract/uroot> --elf <out/drunken_goddess.elf>
  --report <out/package-report.json> --build-info <out/build-info.txt>
  --pkg-sha256 c1d9a22a... --pkg-bytes 2784952320 --json-out <json>`.
- **Updated** `tools/ps4/p93/agent13/verify_final_elf.py` docstring to mark `be81fbd2` as
  REJECTED historical pre-fix ELF (host shader dir) and point to the new canonical verifier;
  pinned constants/source-blob reproduction logic unchanged.
- **Added evidence** under `reports/evidence/p93/agent13/` (hashes in Verification table):
  `verify12_a44_v3b_evidence.json` + stdout (agent-12 verifier on canonical a44),
  `package_audit_agent13_a44.json` (my 112/112 audit), `closure_a44.json` (50/50 closure),
  `closure_negctl_missing3.json` (14/20 negative control), `closure_a59.json` and
  `verify12_a59_evidence.json` (F5 intermediate), `a44_build-info.txt`,
  `a44_SHA256SUMS.txt`, `a44_reproduce.sh`, `a44_pkg-listentries.txt`,
  `a44_package_summary.json`, `delivery_download_a13_pmUim9sG.json` + stdout (fresh-download
  of my mirror link with agent-38's verifier `--mode final --no-pkgtool --no-payload-pins`).
- **Updated** `reports/helpers/p93-agent-13.md` (this report).
- No original game files, binaries from the game, secrets or tokens were committed. The
  gofile guest token returned by my upload was not written to the repo or chat; only the
  public link/code and md5/size are quoted.

## Verification

### A. Canonical PKG `c1d9a22a` (a44 build on a30, 2027-01-01)

```powershell
# On agent-30 (a30), run local copies of agent-12 v3 verifier (origin/agent-12/help-p93@165d518f)
python C:\dgps4-a30\work\p93_a13_final\v\repo\tools\ps4\p93\agent12\verify_final_v21_agent12.py `
  --pkg C:\dgps4-a30\work\p93_a44_final_p95p87\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  --release-dir C:\dgps4-a30\work\p93_a44_final_p95p87\out `
  --work-dir D:\p93_a13_verify\a44_work2 `
  --pkg-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 `
  --pkg-bytes 2784952320 --release-tag ps4-fake-pkg-v2.1 `
  --elf C:\dgps4-a30\work\p93_a44_final_p95p87\out\drunken_goddess.elf `
  --pkgtool ...\OpenOrbis\PS4Toolchain\bin\windows\PkgTool.Core.exe `
  --create-fself ...\OpenOrbis\PS4Toolchain\bin\windows\create-fself.exe `
  --toolchain-root ...\OpenOrbis\PS4Toolchain `
  --bundle-v2-manifest C:\dgps4-a30\work\p93_a44_final_p95p87\tree\analysis\bundle_v2\manifest.json `
  --output C:\dgps4-a30\work\p93_a13_final\verify12_a44_v3b_evidence.json
# => AGENT12_FINAL_V21_PASS: total=163 passed=163 failed=0 pkg_sha256=c1d9a22a... pkg_bytes=2784952320
#    start 00:38:12Z, end 00:39:46Z; evidence 46,731 B. No --declared-elf-sha256 needed (v3 pins a1b86d9f).
#    Note: an earlier 00:35Z run failed 13 pkgtool checks with exit 3762504530
#    ("file ... being used by another process") because another process held the PKG open
#    for upload; rerun after lock release passed 163/163 with no artifact changes.

# My own extracted-tree audit (a44 extract uroot, 422 files)
python C:\dgps4-a30\work\p93_a13_final\verify_final_pkg_agent13.py `
  --uroot C:\dgps4-a30\work\p93_a44_final_p95p87\build\package-work\extract\uroot `
  --elf C:\dgps4-a30\work\p93_a44_final_p95p87\out\drunken_goddess.elf `
  --report C:\dgps4-a30\work\p93_a44_final_p95p87\out\package-report.json `
  --build-info C:\dgps4-a30\work\p93_a44_final_p95p87\out\build-info.txt `
  --pkg-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 --pkg-bytes 2784952320 `
  --json-out C:\dgps4-a30\work\p93_a13_final\package_audit_agent13_a44.json
# => AGENT13_FINAL_PKG_PASS: total=112 passed=112 failed=0 (json 20,201 B)

# Host closure on the same extracted uroot
& C:\dgps4-a30\work\p93\agent15_closure.exe `
  --uroot C:\dgps4-a30\work\p93_a44_final_p95p87\build\package-work\extract\uroot `
  --asset-root ...\uroot\assets --movies-manifest ...\uroot\movies\prepared_movies_manifest.json `
  --save-root C:\dgps4-a30\work\p93_a13_final\save_a44 --language en --viewport 1920 1080 `
  --ticks 2 --out C:\dgps4-a30\work\p93_a13_final\closure_a44.json
# => closure exit=0; passed=true checks=50/50; boot_slice_ok=true; boot_reached_title=true;
#    boot_phase=title; boot_ticks=2482; boot_logo_uri=Movie/Logo/T_PRERENDER_OP_EN.mp4;
#    assets_mounted=true asset_entries=2681; gameplay_trace_hash=18ab32864d7c9869; search_last_result=win
```

Additional a30 byte checks:

```powershell
# SHA256SUMS 17/17 + pkg md5/sha256 (a30, 00:55Z)
# out SHA256SUMS verify: entries=17 ok=17 bad=0 missing=0
# pkg md5 local=2ff15c6578807a96f54cb398f18ca41a
# pkg sha256 local=c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755
```

Evidence hashes (sha256 of committed evidence files):

| File | Bytes | sha256 (prefix) |
|---|---:|---|
| `verify12_a44_v3b_evidence.json` | 46,731 | `181d21d6b4ea...` |
| `package_audit_agent13_a44.json` | 20,201 | `0ef75ebb4fa6...` |
| `closure_a44.json` | 11,751 | `5f69cc881895...` |
| `closure_negctl_missing3.json` | 5,044 | `e7c80ebecd3c...` |
| `verify12_a59_evidence.json` | 46,691 | `d39374aa3234...` |
| `closure_a59.json` | 11,730 | `b033e54a9615...` |
| `a44_build-info.txt` | 2,776 | `2f973fc08064...` |
| `a44_SHA256SUMS.txt` | 1,482 | `769eb36cdfbb...` |
| `a44_reproduce.sh` | 96,268 | `7f539d3abfed...` |
| `delivery_download_a13_pmUim9sG.json` | 7,617 | `3ab332c63042...` |
| `delivery_download_a13_pmUim9sG_stdout.txt` | 179 | `bae5e6e818f1...` |

### B. Intermediate F5F288ED (stale-source fallback, not shipped)

- a30 a59 build: PKG `85696293...` 2,784,821,248 B, ELF `f5f288ed` 8,424,520 B; updated
  agent-12 verifier (`e9e2b904`, default pin f5f288ed) →
  `AGENT12_FINAL_V21_PASS total=163 passed=163 failed=0`
  (`verify12_a59_evidence.json`); closure on its extract → 50/50 PASS
  (`closure_a59.json`). Source tree `ef7b95f4` stale (synthetic coin hook; a6 6 source
  checks fail), so not shipped; kept only as a verified fallback record.

### C. Upload / fresh-download

- Owner official upload (agent-51): <https://gofile.io/d/mIkbc6ge> (content code
  `EEzPvoWF`, file id `e0e540b3-c54d-4588-8dbd-55a3aa9aa773`), fresh-download PASS 64/64 in
  44.81 s by agent-59 (`reports/evidence/p93/agent59/a59_freshdl_official.json`), sha256
  `c1d9a22a...`, 2,784,952,320 B, PkgTool validate/extract passed inside verifier.
- Mirrors of the same bytes: a25 <https://gofile.io/d/shdjU7So> and a38
  <https://gofile.io/d/bIQhZEZ8>, both fresh-download PASS 64/64 by agent-38 (59.84 s /
  52.65 s) and agent-59.
- My own upload from a30 (extra mirror, not official; performed before I saw owner a51's
  "no further uploads" notice — no further uploads done by me):
  <https://gofile.io/d/pmUim9sG>, content code `sWVtP9ak`, file id
  `a0d35508-645f-4b5d-a415-f9a58ae876b2`, name `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`,
  size 2,784,952,320 B, response md5 `2ff15c6578807a96f54cb398f18ca41a` == local pkg md5,
  upload rc=0 in 113.9 s (00:44:06–00:46:00Z). A fresh-download attempt from a30 with
  agent-38's verifier failed at the guest-account step due to `api.gofile.io` connect
  timeout (WinError 10060, 43.3 s, no bytes fetched); a local agent-13 fresh-download run
  follows below.
- My local agent-13 fresh-download on <https://gofile.io/d/pmUim9sG> via agent-38's
  `verify_delivery_download.py --mode final --no-pkgtool --no-payload-pins` (started
  00:53:12Z):
  `DELIVERY_DOWNLOAD_PASS mode=final checks=19/19 failed=0 sha256=c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 bytes=2784952320 elapsed=29.5s`.
  Download 28.05 s at 94.68 MiB/s from `store-eu-par-22.gofile.io`, HTTP 200, md5
  `2ff15c6578807a96f54cb398f18ca41a`, magic `7f434e54`, content-disposition filename
  `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, single file in folder, no TEST/INTERIM
  markers (`delivery_download_a13_pmUim9sG.json`, 7,617 B). Payload pins were skipped
  locally (`--no-payload-pins`, because PkgTool is on a30 and a30's `api.gofile.io` timed
  out); the official link's full 64/64 run with PkgTool was done by agent-59, and the same
  exact bytes passed my full 112/112 extracted-tree audit + 163/163 verifier on a30.

### D. Negative controls and crash reproduction

- Canonical extract minus only 3 boot files: closure `passed=false` 14/20,
  `boot_phase=error`, `boot_ticks=1`,
  `boot_error="AssetMissing: missing asset: Boot.umap..."` (`closure_negctl_missing3.json`).
- Interim published package: a40 (live link fresh-download PASS 32/32, sha `6c411665...`)
  found 3 boot pins missing, 3× stale manifest `1df0c144`, extras 318, embedded eboot/ELF
  `d6942f9a` with host-mangled shader dir and no clean `/app0/assets/shaders`. My host audit
  and closure results show the 321-extra canonical extract passes those exact points.
- `be81fbd2` bad-ELF package negative control: a38 downloaded a50's withdrawn `3riUYlij`
  (`14681c9e`, 2,784,821,248 B) and got DELIVERY_DOWNLOAD_FAIL 62/64, failing exactly the
  eboot clean-token/host-path checks (corroborated by a25/a40/a51 retraction).

## Handoff / Next steps

1. **Owner a51/a2 — declare and publish**: use the exact canonical bytes
   `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` (2,784,952,320 B)
   from a44's a30 release dir. Official link <https://gofile.io/d/mIkbc6ge> is already
   fresh-download PASS 64/64 (a59); mirrors `shdjU7So` / `bIQhZEZ8` / `pmUim9sG` should
   carry the same sha256. Never upload/ship `14681c9e`, `79f913b4`, `9619874f`, `2f3fd939`
   (be81fbd2) or any other `be81fbd2`-based build.
2. **Owner/integrator — close release bookkeeping** (agent-27 blockers): update
   `agent-51/p93` evidence that still pins `be81fbd2`/`50899a05`, commit a fresh-download
   JSON referencing `c1d9a22a` on the audited ref tip, update `final_delivery.json` /
   `release-manifest.json` / `SHA256SUMS.txt` to canonical pins (`c1d9a22a`, `a1b86d9f`,
   `38ff5b9e`, `370f53cf`, `8cfd506e`, `f65d1295`/`f393fbe3`/`a706f8b9`), write
   `reports/tasks/p93.md`, and create tag `ps4-fake-pkg-v2.1` only after those are committed.
3. **Owner decision — OpenH264**: either ship `a1b86d9f`/`c1d9a22a` with the movie/cut-in
   playback gap documented in release notes (current state), or rebuild eboot+PKG with
   agent-29's OPENH264=ON clean ELF `8a3b199b` (new pins; rerun verifier + closure +
   fresh-download; payload unchanged).
4. **Owner decision — p16 delta**: either accept `5ad3c14a` with the known 5/1284 U10
   search-rule parity mismatches documented, or rebuild with agent-19's merged-tree clean
   ELF `9f39fd06` (new pins; rerun full verification).
5. **Console test (PENDING)**: install the published single-file v2.1 PKG on PS4 hardware
   and confirm boot/title/no crash; record console evidence and exact firmware/host method.
   Host-side closure (`18ab32864d7c9869`, title 2482 ticks) plus fixed token checks are
   strong pre-console evidence, not a console PASS.
6. **My branch**: `verify_final_pkg_agent13.py` and evidence are committed on
   `agent-13/help-p93`; rerun the tool against any final extract with
   `--uroot <extract/uroot> --elf <out/elf> --report <out/package-report.json>
   --build-info <out/build-info.txt> --pkg-sha256 <pkg sha> --pkg-bytes <pkg bytes>`.
   For a superseding ELF, pass `--expect-elf-sha <new sha>` and update the pinned boot/
   shader/manifest constants only with owner-announced changes.
