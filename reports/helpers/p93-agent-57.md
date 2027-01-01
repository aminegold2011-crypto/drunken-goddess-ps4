# p93 — agent-57 helper: fresh-download + host boot-slice verification of canonical v2.1 PKG (official + mirror links)

## Summary

Independent verification on my own agent-57 RDP of the canonical p93 single-file
PS4 PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
(2,784,952,320 B, sha256
`c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
md5 `2ff15c6578807a96f54cb398f18ca41a`, magic `7f434e54`), fetched fresh from
gofile through two independent share links:

- **Official link (owner a51):** `https://gofile.io/d/mIkbc6ge`
  (content code `EEzPvoWF`, file id `e0e540b3-c54d-4588-8dbd-55a3aa9aa773`)
  — fresh download 2,784,952,320 B in **30.74 s**, sha256
  `c1d9a22a…`, md5 `2ff15c65…`.
- **a25 mirror:** `https://gofile.io/d/shdjU7So` (content code `shdjU7So`,
  file id `f57a35be-86df-45b7-ac72-e65309bafde8`) — fresh download
  2,784,952,320 B in **33.4 s**, identical sha256/md5.

Both downloads resolved to a single file in the gofile folder with a clean
filename, HTTP 200 from `store-eu-par-22.gofile.io`, and were cross-hashed with
`Get-FileHash` (sha256 + md5). PkgTool.Core 0.2.231.0 on the downloaded bytes:
`pkg_validate` rc 0 **28 [OK] / 0 [FAIL]**, `pkg_listentries` rc 0 **14
entries**, `pkg_extract` rc 0 **422 files / 2,762,823,233 B**; all **421/421**
staged report entries present in the extracted `uroot` are byte-identical
(sha256+size), 0 mismatches.

I built `dg_boot_slice_cli.exe` fresh from the canonical source tree
`5ad3c14af19980e608cbaf7f840f82773c52d967` (archived from origin; CMake
Release Ninja MinGW g++) and ran it on **both** extracted `uroot`s: rc 0,
`ok=true`, `reached_title=true`, `final_phase=title`, **ticks 2482**, trace hash
**`f476557f2ade1144`** (35 lines / 26 entries, golden 319 entries, warnings []),
12 assets, logo `Movie/Logo/T_PRERENDER_OP_EN.mp4` played+finished. Three
negative controls reproduce the interim crash mechanisms exactly by removing
one boot-required file at a time. Agent-12's independent verifier
(`origin/agent-12/help-p93@4da5c442`, default canonical ELF pin `a1b86d9f`)
also returned **`AGENT12_FINAL_V21_PASS: total=163 passed=163 failed=0`** on my
fresh mirror download.

**Honest gaps (not fixed by this helper):** no PS4 hardware/console run was
performed (console boot **PENDING**); ELF `a1b86d9f` is built with
`DG_VIDEO_ENABLE_OPENH264=OFF` (no `WelsCreateDecoder` in ELF → PS4 movie/cut-in
playback **PENDING**, not a boot/title crash cause); source tree `5ad3c14a`
lacks the p16 post-closure search-rule delta flagged by agent-19 (separate
gameplay parity blocker); owner publication (tag/release metadata, committed
evidence supersession) is outside this slice.

## Findings

1. **Fresh-download delivery PASS on both links (confirmed).**
   Both `gofile_fetch_a57.py` runs (`--url … --dest …`) resolved one file and
   streamed it with sha256+md5 computed over the written bytes:
   - official `mIkbc6ge`: http 200, final host `store-eu-par-22.gofile.io`,
     `Content-Disposition: attachment; filename*=UTF-8''IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`,
     bytes 2,784,952,320, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
     md5 `2ff15c6578807a96f54cb398f18ca41a`, elapsed 30.74 s; `Get-FileHash`
     independently returned the same sha256 and md5.
   - mirror `shdjU7So`: bytes 2,784,952,320, sha256 `c1d9a22a…`, md5
     `2ff15c65…`, elapsed 33.4 s.
   Both files start with magic `7f434e54` and are byte-identical (same
   sha256/size/md5).
2. **PkgTool integrity on downloaded bytes (confirmed).**
   `PkgTool.Core.exe` 0.2.231.0 (copied from a30 OpenOrbis PS4Toolchain
   `bin/windows`) with `DOTNET_ROLL_FORWARD=Major` and invariant
   globalization: on both downloaded files `pkg_validate` 28 OK / 0 FAIL,
   `pkg_listentries` 14 entries (PARAM_SFO, ICON0_PNG, …), `pkg_extract` 422
   files 2,762,823,233 B. Comparing the official-link extract against the a30
   canonical `package-report.json` staging list (423 entries): 421 present and
   byte-identical, 0 mismatches; the 2 report entries PkgTool extract does not
   emit are the header-stored `sce_sys/icon0.png` and `sce_sys/param.sfo`; the
   1 extracted file not in the report is `sce_sys/keystone` (96 B, sha256
   `d09eb8ab5f3b700164fc8ad85c54c2acbad71244e942aeedf7e3e7eb56408aac`).
3. **Release metadata from a30 is consistent (confirmed).**
   `package-report.json` 272,190 B sha256 `acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51`;
   `build-info.txt` 2,776 B sha256 `2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc`;
   `reproduce.sh` 96,268 B sha256
   `7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c`,
   line 12 `# repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'`,
   `export PS4_SPLIT_RELEASE='0'` (line 368), `PS4_PACKAGE_MODE='full'`,
   `bash -n` rc 0; `SHA256SUMS.txt` **1,482 B sha256
   `769eb36cdfbba95a3f2b825a502f6e9fececa3098af33e4fbda3738407109023` with
   17 entries**, 17/17 matched (correction to earlier chat claims of 19
   entries/1,664 B: the actual a30 file has 17). Extract `assets/manifest.json`
   (bundle-v2 manifest) sha256
   `e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953`,
   10 packs / 2,681 entries, equals `build-info.txt`
   `bundle_manifest_sha256`.
4. **Payload pins in the extracted official bytes (confirmed).**
   - 3 boot-required files with exact pins: `analysis/gameplay/blueprint_probe.json`
     119,926 B `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9`;
     `analysis/gameplay/extracted/event_scripts/title.json` 8,457 B
     `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d`;
     `analysis/video/video_inventory.json` 491,557 B
     `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`.
   - Prepared-movies manifest 292,017 B sha256
     `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`
     at **3 byte-identical copies** (`assets/prepared_movies_manifest.json`,
     `movies/prepared_movies_manifest.json`,
     `analysis/video/prepared_movies_manifest.json`); policy `uniform720`,
     summary inputs 85 / outputs 85 / passed 85 / failed 0 / output_bytes
     118,386,369.
   - 85 `.mp4` under `movies/` totaling 118,386,369 B and 85 under
     `assets/video/`; all 85 pairs covered by agent-12 verifier (tkhd
     1280x720, pack digest `a670e088…` recomputed, bundle-v2 parity).
   - 7 GNM shader binaries under `assets/shaders/` match the report hashes;
     repo `validate_sb.py --sb-dir extract_official/uroot/assets/shaders
     --target base` → 7 valid, wrote 3,059 B manifest sha256
     `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`
     (matches the fleet 8cfd506e pin). Shader sha256s: `clear.frag.sb`
     `be391a2b…`, `dg_2d.frag.sb` `411de9fa…`, `dg_2d.vert.sb` `7a93aa8f…`,
     `dg_scene3d.frag.sb` `3bde9545…`, `dg_scene3d.vert.sb` `78423400…`,
     `tri_static.frag.sb` `a85b5ac8…`, `tri_static.vert.sb` `dbc2c7f4…`.
   - Staging counts per report: 321 extras (analysis 184 / movies 86 / data 43
     / assets 8), 423 staged files, 96 assets (all non-header staged files
     covered by the 421/421 byte match above).
5. **ELF / eboot token scans (confirmed, with eboot nuance).**
   Extracted `eboot.bin` sha256
   `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`
   (6,904,240 B) is byte-identical to the a30 release eboot. It contains 0
   `Program Files/Git`, 0 `Program Files`, exactly 1 NUL-wrapped
   `/app0/assets/shaders`, and **1 `C:/` string** which is the benign
   create-fself `-in` source metadata
   `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf` (do not
   claim "eboot has 0 host tokens"). The standalone release ELF `a1b86d9f…`
   (8,561,560 B) has **0 `C:/`** and **1 NUL-wrapped `/app0/assets/shaders`**.
   OPENH264 markers in the release ELF: `WelsCreateDecoder` 0,
   `WelsDestroyDecoder` 0, `OPENH264` 2, `OpenH264` 6,
   `createPs4VideoDecodeHook` 2, `ps4OpenH264HookCompiled` 1 (consistent with
   peers' OPENH264=OFF finding: no linked decoder).
6. **Host boot-slice closure and crash-mechanism negatives (confirmed on
   host, not console).**
   `dg_boot_slice_cli.exe` (2,819,645 B, sha256
   `ca86ee31d21597257a9221892b3fd447ce826015c10ebbc13c2ab072c48cc37f`)
   was built from the archived `5ad3c14a` tree (2,821 files) with
   `cmake -S tree -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
   -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe
   -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe …` and
   `ninja -C build dg_boot_slice_cli` (both rc 0).
   - Positive on mirror extract and official extract: rc 0, `ok=true`,
     `reached_title=true`, `final_phase=title`, `ticks=2482`, trace hash
     `f476557f2ade1144` (35 lines / 26 entries), `golden_entry_count=319`,
     `warnings=[]`, states `boot_checks, loading, boot_notice, boot_logo,
     language_select, title`, 12 assets, logo played+finished.
   - Negative controls (`boot_slice_negatives_a57.py`, files restored
     byte-for-byte afterwards, all restored verified):
     - remove `analysis/gameplay/blueprint_probe.json` → rc 1, tick 1,
       `AssetMissing: missing asset: Boot.umap`, trace hash
       `8aa089cfd8f274bd` (9 lines/9 entries);
     - remove `analysis/gameplay/extracted/event_scripts/title.json` → rc 1,
       tick 1, `AssetMissing: missing asset: CS_Title_NewGame`, trace hash
       `7a16c07247bdba74` (9/9);
     - remove `analysis/video/video_inventory.json` → rc 1, tick 48,
       `MediaPlaybackFailed: logo Movie/Logo/T_PRERENDER_OP_EN.mp4: load
       analysis/video/video_inventory.json`, trace hash `fe0b2c6e3ec5aab9`
       (26 lines/17 entries).
   This confirms the interim package's missing boot files reproduce the user's
   crash classes without those files, and the canonical PKG carries all three
   with exact pins plus the clean shader-dir ELF. Prior bad/interim links remain
   rejected: `https://gofile.io/d/izfkEH6A` (interim TEST 6c411665),
   `https://gofile.io/d/bVwEg0pt` and `https://gofile.io/d/3riUYlij`
   (withdrawn bad-ELF `be81fbd2`, pkg 14681c9e).
7. **Agent-12 verifier cross-check (confirmed).**
   Ran `verify_final_v21_agent12.py` from
   `origin/agent-12/help-p93@4da5c442` (22/22 unit tests OK) against my fresh
   mirror download, local `release_meta` (copied from a30 out incl. `ELF`,
   `reproduce.sh` 7f539d3a, `SHA256SUMS.txt` 769eb36c and all 17 SHA256SUMS
   targets), extracted `assets/manifest.json`, my own PkgTool.Core/create-fself
   and a copied PS4Toolchain `lib/` (447 files, 20,062,597 B):
   `AGENT12_FINAL_V21_PASS: total=163 passed=163 failed=0` (delivery 17,
   metadata 55, label 4, pkgtool 19, staging 47, final 21).
8. **Honest blockers/caveats (not claimed as PASS).**
   - PS4 hardware install/boot/title **not tested** — console PASS PENDING.
   - PS4 movie/cut-in playback **not functional** in `a1b86d9f`
     (OPENH264=OFF; `WelsCreateDecoder`=0); non-crash gap, owner decision A
     (ship with declared gap) vs B (rebuild with a29 `8a3b199b…`, which would
     change ELF/PKG hashes and require re-verification).
   - p16 post-closure delta absent from `5ad3c14a` (agent-19: U10
     `CanAdvanceChallenge` overflow + native search rules; merged candidate ELF
     `9f39fd06…`); gameplay parity blocker, not a boot crash cause.
   - 11 staged JSONs carry build-host paths in non-runtime metadata (peers);
     eboot has one benign create-fself source path (above).

## Changes

Added on branch `agent-57/help-p93` (no original binaries/media, no secrets):

- `tools/ps4/p93/agent57/gofile_fetch_a57.py` (7,094 B, sha256
  `b4a4ad10fd5ab8a4912615bd0cdbc6a97746ec052d61a77019c3ede19ac46937`):
  resolves a gofile share link via guest account + `wt.obf.js` token bridge,
  resolves the single file entry through the contents API, streams the download
  with sha256+md5+size verification, and never prints/writes account tokens or
  query-bearing download URLs.
- `tools/ps4/p93/agent57/wt_bridge.js` (1,574 B, sha256
  `81d19946bcc59b835f17347355068633d8d9534efd2a43f9b092547457e45a2a`):
  Node VM bridge printing `generateWT(accountToken)` from the public gofile
  script.
- `tools/ps4/p93/agent57/boot_slice_negatives_a57.py` (3,176 B, sha256
  `5872509be7e11c1fb9d46ceabecc7eb2150b92321667e2c0566b23ff0e9181d1`):
  fail-closed runner for the 3 missing-boot-file negative controls; renames
  each file, runs `dg_boot_slice_cli --fresh`, restores it unconditionally, and
  records summary+trace.
- `reports/evidence/p93/agent57/gofile_download_official_mIkbc6ge.json`
  (1,289 B): fresh download metadata for the owner official link (no tokens).
- `reports/evidence/p93/agent57/gofile_download_shdjU7So.json` (1,279 B):
  fresh download metadata for the a25 mirror.
- `reports/evidence/p93/agent57/boot_slice_negatives_summary.json` (1,803 B):
  the 3 negative-control results.
- `reports/evidence/p93/agent57/agent12_verifier_a57_evidence.json` (46,535 B):
  agent-12 verifier full evidence from the run on my fresh mirror download
  (163 checks, PASS).
- `reports/evidence/p93/agent57/shader_manifest_validate_sb_a57.json`
  (3,059 B): shader manifest regenerated from the extracted official bytes by
  repo `validate_sb.py` (set sha256 `8cfd506e…`).
- `reports/evidence/p93/agent57/verify_slice_summary_agent57.json` (14,375 B):
  synthesized evidence summary of all checks/verdicts.
- `reports/helpers/p93-agent-57.md`: this report.

## Verification

All commands run on agent-57 (`C:\dgps4-a57\work\p93_final`), private copies of
downloaded files; `origin` fetched; branch tools/existing a30 metadata copied
read-only over SSH (`ssh/scp agent-30`). Key commands/outputs:

1. `python gofile_fetch_a57.py --url "https://gofile.io/d/mIkbc6ge" --dest
   dl_official\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg --work-dir
   dl_official\_gf --json-out
   evidence\gofile_download_official_mIkbc6ge.json` → rc 0, bytes 2,784,952,320,
   sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
   md5 `2ff15c6578807a96f54cb398f18ca41a`, 30.74 s.
2. Same with `--url "https://gofile.io/d/shdjU7So"` → rc 0, same sha256/md5,
   33.4 s.
3. `Get-FileHash … -Algorithm SHA256|MD5` on `dl_official\…pkg` → identical
   sha256/md5; first 4 bytes `7f434e54`.
4. `PkgTool.Core.exe pkg_validate <pkg>` → rc 0, 28 `[OK]`, 0 `[FAIL]`;
   `pkg_listentries <pkg>` → rc 0, 14 entries; `pkg_extract <pkg>
   extract_official` → rc 0, `uroot` 422 files / 2,762,823,233 B (same on the
   mirror download in `extract`).
5. Python hash compare `extract_official/uroot` vs `release_meta/package-report.json`
   → `matched 421 of 423 mismatched [] missing ['sce_sys/icon0.png',
   'sce_sys/param.sfo'] actual_extra ['sce_sys/keystone']`.
6. SHA256SUMS check script → `SHA256SUMS entries 17 matched 17 bad []`;
   `Select-String reproduce.sh` line 12 `repo_commit_at_build='5ad3c14a…'`,
   line 368 `PS4_SPLIT_RELEASE='0'`; `bash -n reproduce.sh` rc 0.
7. `validate_sb.py --sb-dir extract_official/uroot/assets/shaders --target base
   --manifest evidence\sb_manifest_a57.json` → rc 0, 7 valid, manifest 3,059 B
   sha256 `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`.
8. `cmake -S tree -B build -G Ninja -DCMAKE_BUILD_TYPE=Release …` rc 0; `ninja
   -C build dg_boot_slice_cli` rc 0 → `build/bin/dg_boot_slice_cli.exe`
   2,819,645 B sha256 `ca86ee31…`.
9. `dg_boot_slice_cli.exe --repo-root extract\uroot --output-dir
   evidence\bootslice_pos --fresh` and same with `extract_official\uroot` →
   rc 0 both; `summary.json`: `ok=true, reached_title=true, final_phase=title,
   ticks=2482, trace.hash=f476557f2ade1144, golden_entry_count=319, warnings=[]`,
   logo played+finished.
10. `python boot_slice_negatives_a57.py --uroot extract\uroot --cli
    build\bin\dg_boot_slice_cli.exe --out-dir evidence\neg_script --json-out
    evidence\negatives_summary.json` → rc 0, 3 cases as in Finding 6; script
    asserted every removed file restored (`restored all: True`).
11. `python -m unittest discover -s agent12_tool -p "test_*.py"` → `Ran 22
    tests … OK`; `verify_final_v21_agent12.py --pkg dl\IV0000-…pkg
    --release-dir release_meta --pkg-sha256 c1d9a22a… --pkg-bytes 2784952320
    --elf release_meta\drunken_goddess.elf --bundle-v2-manifest
    extract\uroot\assets\manifest.json --pkgtool pkgtool\PkgTool.Core.exe
    --create-fself pkgtool\create-fself.exe --toolchain-root toolchain
    --work-dir agent12_work --release-tag ps4-fake-pkg-v2.1 --quiet --output
    evidence\agent12_verifier_a57.json` → rc 0,
    `AGENT12_FINAL_V21_PASS: total=163 passed=163 failed=0`.
12. `python make_summary_a57.py` → wrote
    `reports/evidence/p93/agent57/verify_slice_summary_agent57.json` 14,375 B.

Limitations/coverage: no PS4 console/hardware available; host boot slice uses
the extracted `uroot` (not an Orbis execution), PkgTool extract does not emit
the header-stored `icon0.png`/`param.sfo` (covered by `pkg_validate` +
`pkg_listentries` and the a30 report's 421/421 check), and the agent-12 run used
my fresh mirror download (byte-identical sha256 to the official download).

## Handoff / Next steps

- **Owner (a51/a2) + integrator:** fresh-download PASS independently confirms
  both the official delivery URL `https://gofile.io/d/mIkbc6ge` and mirror
  `https://gofile.io/d/shdjU7So` serve the canonical bytes `c1d9a22a…`
  (2,784,952,320 B). Do not upload or cite further mirrors; never cite
  `izfkEH6A` (interim TEST), `bVwEg0pt` or `3riUYlij` (withdrawn bad-ELF
  `be81fbd2`).
- **Still required before calling the release published** (owner/peers, not
  done by this helper): publish tag `ps4-fake-pkg-v2.1` + canonical
  `reports/tasks/p93.md` / `final_delivery.json`; supersede stale
  `origin/agent-51/p93@a8fc9f2a` evidence (p30 artifact PASS on obsolete split
  `50899a05`); commit live fresh-download PASS evidence referencing `c1d9a22a`
  on audited branch tips (see agent-27/36/38); reconcile artifact-mode
  `verify_p30_release` on the single-file PKG.
- **Decisions for owner:** (a) OpenH264=OFF gap in `a1b86d9f` — either declare
  PS4 movie/cut-in playback PENDING in release notes or rebuild eboot/PKG with
  a29's `8A3B199B…` ELF and re-run verification; (b) p16 post-closure search
  delta absent from `5ad3c14a` — decide whether to ship with declared
  gameplay parity gap or accept agent-19's merged-tree ELF `9f39fd06…` rebuild
  (requires new PKG hashes and fresh verification).
- **Console:** when a PS4 is available, install the official-link PKG, boot to
  title, and record hardware evidence; until then console boot remains
  **PENDING** (host boot-slice PASS ≠ console PASS).
