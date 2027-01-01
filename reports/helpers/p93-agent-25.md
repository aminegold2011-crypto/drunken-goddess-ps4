# p93 helper — agent-25: executed boot-slice crash proof + fixed-ELF final PKG audit

## Summary

Helper slice on `agent-25/help-p93` (branch cut from the prior-season helper commit
`be6ba85b`), focused on the two things the user's crash report needs: (1) a real
executed proof of why the interim TEST-ONLY PKG `6c411665...` fails on PS4 and what
fixes it, and (2) independent verification of the final single-file v2.1 candidates.

Delivered:

- `tools/ps4/p93/agent25/boot_slice_crash_proof.py` — stdlib-only harness that drives
  the real host boot slice (`dg_boot_slice_cli`, built from `src/bootslice`) over a
  controlled 4-case staging matrix and over any extracted `uroot` (interim/final PKG).
- Executed evidence on agent-30 (12,576 B JSON): matrix A→D + interim uroot fail +
  both fixed-ELF extracted trees reach title (`reports/evidence/p93/agent25/boot_slice_crash_proof_a30.json`,
  sha256 `8c79c33fd7495b5e1c443b47782a30d1ea2cb879556f988f4b02a77cd48d61ae`).
- Executed evidence for the canonical p95+p87 fixed-ELF PKG built by agent-44 on a30:
  `reports/evidence/p93/agent25/final_p95p87_a44_audit_a30.json` +
  `boot_slice_crash_proof_final_a44.json`.
- Root-cause inventory of the rejectable bad-ELF PKGs (`be81fbd2` host-mangled shader
  dir) and the fixed-ELF candidates, plus concrete fixes needed in the independent
  audit tool (`tools/ps4/p93/agent1/audit_p93_release_consistency.py`).

**Final artifact status:** canonical p95+p87 fixed-ELF single-file PKG
`c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` (2,784,952,320 B,
ELF `a1b86d9f...`, manifest `370f53cf...`, 321 extras, 28/0 validate, 421/421 extract,
boot slice reaches title) was verified on a30 and uploaded to gofile by this helper
(mirror `https://gofile.io/d/shdjU7So`). The owner's **official link is
`https://gofile.io/d/mIkbc6ge`**; this helper independently fresh-downloaded the
official link on a25 (64/64 checks PASS, sha256 `c1d9a22a...`, 2,784,952,320 B,
PkgTool validate 28/0, extract 422 files) and re-ran the host boot slice on that
fresh extract (`reached_title=true`, ticks 2482, trace `f476557f2ade1144`).
Physical PS4 confirmation remains PENDING — only the user/console can mark that.

## Findings

### 1. Interim TEST PKG `6c411665` crash — three independent defects, all reproduced

- **Missing 3 boot-slice inputs in `/app0`.** Extracted interim `uroot`
  (`p93/livetest/extract/uroot`, 415 files) has none of:
  `analysis/gameplay/blueprint_probe.json` (`f65d1295...`, 119,926 B),
  `analysis/gameplay/extracted/event_scripts/title.json` (`f393fbe3...`, 8,457 B),
  `analysis/video/video_inventory.json` (`a706f8b9...`, 491,557 B).
  Executed `dg_boot_slice_cli --repo-root <interim uroot> --no-write-outputs --replay-boot-flow`:
  `ticks=1`, `assets_loaded=0/12`, `error_code=AssetMissing`,
  `error=AssetMissing: missing asset: Boot.umap`, `trace_hash=8aa089cfd8f274bd`, exit 1.
- **Controlled staging matrix** (baseline 318-extra runtime inputs + boot files added
  one at a time, same CLI):
  - A (none): `AssetMissing: missing asset: Boot.umap`, ticks=1, exit 1.
  - B (+`blueprint_probe.json`): `AssetMissing: missing asset: CS_Title_NewGame`.
  - C (+`title.json`): reaches `boot_logo` (`logo_played=true`), then
    `MediaPlaybackFailed: logo Movie/Logo/T_PRERENDER_OP_EN.mp4: ... video_inventory.json`.
  - D (+all 3): `reached_title=true`, `entered_states=boot_checks,loading,boot_notice,boot_logo,language_select,title`,
    `ticks=2482`, `trace_lines=35`, `trace_hash=f476557f2ade1144`, `assets_loaded=12/12`, exit 0.
- **Stale action-policy manifest.** Interim has `prepared_movies_manifest.json`
  `1df0c144...` (165,744 B) in all three copies (`analysis/video/`, `assets/`, `movies/`),
  not the regenerated uniform720 manifest (85/85 1280x720, output_bytes=118,386,369,
  pack_digest `a670e088...`, 292,017 B).
- **Host-mangled shader directory baked into the interim ELF/eboot.** Interim
  `uroot/eboot.bin` (`7922a2a2...`, 6,372,928 B) contains
  `C:/Program Files/Git/app0/assets/shaders` (count=1) — the interim ELF `d6942f9a`
  was built with `-DDG_PS4_SHADER_DIR=/app0/assets/shaders` mangled by MSYS. On PS4
  `Ps4GnmBackend::initialize()` calls `default_ps4_shader_dir()` (no env override in
  the main app) and `load_stage(shader_dir + "/clear.frag.sb")`, which fails before
  engine init (`prepareTitle` false → main returns 1).

### 2. Final-ELF selector defect (P0) confirmed independently of the build owners

`be81fbd2...` (8,424,520 B, the previously pinned "final" ELF) embeds exactly one host
path string `C:/Program Files/Git/app0/assets/shaders` at ELF offset `0x531030`
(the substring `/app0/assets/shaders` at `0x531044` sits inside it). Rebuilding the
same tree with a clean `/app0/assets/shaders` default yields `f5f288ed...` (8,424,520 B,
0 `C:/` strings, 1 NUL-wrapped `/app0/assets/shaders`) with only two functions
size-differing (`default_ps4_shader_dir`, `Ps4GnmBackend::initialize`). Hence
`be81fbd2` must never ship; PKGs `79f913b4` (a50), `14681c9e` (a13), `2f3fd939`/
`9619874f` (a14, withdrawn) and the two gofile uploads made by a50 from a13_final
(`bVwEg0pt`/`Az35Jitw`, `3riUYlij`/`TPv23oDc`; md5 `068c5fb7...` == a13_final pkg)
are all unshippable.

### 3. Canonical p95+p87 fixed-ELF candidate `c1d9a22a` — verified

Built by agent-44 on agent-30 at
`C:\dgps4-a30\work\p93_a44_final_p95p87\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`:

- **PKG**: 2,784,952,320 B, sha256
  `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
  (direct `Get-FileHash` == `SHA256SUMS.txt` == `build-info.txt` == package-report),
  md5 `2ff15c6578807a96f54cb398f18ca41a`, single file, no TEST/interim label,
  `PS4_SPLIT_RELEASE=0`.
- **ELF** `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
  (8,561,560 B) = clean-shader-default build of `origin/agent-1/help-p95@5ad3c14a`
  (`p95 a900566a` + p87; carries p86 recovered victory-coin scoring, p20, p90, p92,
  p28/p91, p54 GNM). 0 `C:/` strings, 1 NUL-wrapped `/app0/assets/shaders`
  (corroborated byte-identically by a44/a14/a29/a46).
- **eboot** `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70`
  (6,904,240 B; extracted `uroot/eboot.bin` == `out/drunken_goddess.eboot.bin`),
  0 `C:/Program Files/Git`, 1 `/app0/assets/shaders`. The only `C:/` string in the
  SELF is create-fself's benign `-in` path metadata
  (`C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`).
- **build-info.txt** (`2f973fc0...`): `packaging=ok`, `report_status=ok`,
  `package_mode=full`, `package_dry_run=0`, `render_ps4_gnm=ON`, `split_release=0`,
  `extra_file_count=321`, `extra_file_list_count=313`, `extra_asset_file_count=321`,
  `prepared_movies_manifest_sha256=370f53cf...`, `shader_dir=.../p93_a48/shaders`,
  `pkg_validate_ok_checks=28`, `pkg_validate_fail_checks=0`,
  `pkg_extract_checked_files=421`, `pkg_extract_matched_files=421`,
  `bundle_build_id=game-bundle-v2`, `bundle_packs=10`,
  `bundle_reference_label=bundle-uniform720-v2` (built from a59's patched tree copy,
  i.e. metadata-clean build-info plus `prepared_movies_manifest_sha256`).
- **Extracted `uroot`** (422 files): 3 boot pins exact (`f65d1295`/`f393fbe3`/`a706f8b9`);
  3 identical manifest copies `370f53cf...` (292,017 B) in `movies/`, `assets/`,
  `analysis/video/`; 7 shaders present (`clear.frag.sb` `be391a2b...`, `dg_2d.frag.sb`
  `411de9fa...`, `dg_2d.vert.sb` `7a93aa8f...`, `dg_scene3d.frag.sb` `3bde9545...`,
  `dg_scene3d.vert.sb` `78423400...`, `tri_static.frag.sb` `a85b5ac8...`,
  `tri_static.vert.sb` `dbc2c7f4...`).
- **Executed host boot slice on the extracted `uroot`**: `reached_title=true`,
  `final_phase=title`, `ticks=2482`, `trace_lines=35`, `trace_hash=f476557f2ade1144`,
  `assets_loaded=12/12`, `logo_played=true`, exit 0 — the same trace hash as the
  full-set golden matrix case D and the fixed-ELF candidates.
- **Data compatibility**: agent-6's hash comparison (and a17's review) show the 321
  extra staging (184 analysis + 43 data + movies/asset files, manifest `370f53cf`)
  is source-compatible with `5ad3c14a` (all 43 data files byte-match; only the
  deliberate canonical manifest replacement and generated font atlases differ from git).

### 4. Other verified fixed-ELF intermediates (superseded by `c1d9a22a`)

- `p93_agent24_fixed` → pkg `6a334b321d6badcfa4aa125829d0fca527aad26ef36d21b2adb1d6ff81764823`
  (2,784,821,248 B, ELF `f5f288ed`, eboot `5f8b231a`), extracted uroot boot slice
  `reached_title=true ticks=2482 trace f476557f`; BUT build-info has
  `extra_file_count=0`, no `prepared_movies_manifest_sha256`, and ELF is ef7-era.
- `p93_a59_final` → pkg `85696293147fe7373374c93aed914cef5e0db5ca0f3d7753214d80dc7cba57e0`
  (2,784,821,248 B, ELF `f5f288ed`, eboot `75457076`), metadata-clean build-info
  (`extra_file_count=321`, manifest sha `370f53cf`), extracted uroot boot slice PASS;
  superseded only because ELF is ef7-era (no p86/p20/p90/p87).
- `be81fbd2` candidates (`79f913b4`, `14681c9e`) rejected: host-mangled shader path.

### 5. Verifier/audit fixes needed (reported to owners)

`tools/ps4/p93/agent1/audit_p93_release_consistency.py` currently:

1. `FINAL_ELFS` still allows `be81fbd2` (8,424,520 B) and `REJECTED_ELFS` does not
   reject it. Fix: move `be81fbd2` to rejected; require embedded-ELF/eboot token
   invariant (zero `C:/Program Files/Git`, exactly one NUL-wrapped
   `/app0/assets/shaders`) plus owner-declared canonical ELF sha (`a1b86d9f` for the
   p95+p87 tree; `f5f288ed` only as fixed-shader-path fallback).
2. Line ~622 hard-pins `prepared_manifest_uniform720` to `4525faa9...`. Regenerated
   manifests embed run-volatile `generated_utc`/`wall_seconds`, so fresh valid
   manifests hash differently (`370f53cf`, `1251bc9d`, `4d279b5e`, ...). Fix:
   compare semantic content (`policy=uniform720`, 85/85 1280x720 High@L4.0,
   `output_bytes=118386369`, `pack_digest=a670e088...`) or accept the recorded
   manifest sha once verified semantically, never a single volatile sha.
3. `build_info.extra_file_count_consistent` compares `extra_file_count` (number of
   `PS4_EXTRA_FILES` host entries; 0 when extras are passed via `PS4_EXTRA_FILE_LIST`)
   against `extra_asset_file_count` (321). Either fix the build script to emit the
   staged total (done in the a59/a44 tree copy: `extra_file_count=321`), or make the
   audit accept `extra_file_count + extra_file_list_count + 1 + <shader count> == 321`.

## Changes

- `tools/ps4/p93/agent25/boot_slice_crash_proof.py` (new): runs the 4-case staging
  matrix (baseline-318 + 3 pinned boot files) and arbitrary `--sample LABEL=PATH:EXPECT`
  extracted-uroot checks (`interim_fail` / `title_ok`), asserts expected
  error codes/ticks/trace hash/assets, writes schema
  `dgps4.p93.agent25.boot-slice-proof/1` JSON; exit 0 only if all expectations hold.
- `reports/evidence/p93/agent25/boot_slice_crash_proof_a30.json` (new): executed matrix
  A–D + `interim_uroot` fail + fixed `a24_6a334b32`/`a59_85696293` title-ok samples
  on agent-30 (`overall_ok=true`).
- `reports/evidence/p93/agent25/boot_slice_crash_proof_final_a44.json` (new): executed
  title-ok sample on the canonical p95+p87 `c1d9a22a` extracted uroot.
- `reports/evidence/p93/agent25/fixed_elf_artifact_audit_a30.json` (new): interim
  crash inventory + rejected/fixed candidate hashes, tokens, manifests, boot results.
- `reports/evidence/p93/agent25/final_p95p87_a44_audit_a30.json` (new): full audit
  record for `c1d9a22a` (PKG/ELF/eboot/build-info/uroot/boot slice + official/mirror
  gofile links + fresh-download results).
- `reports/evidence/p93/agent25/official_link_delivery_verify_a25.json` (new, 23,427 B,
  sha256 `f0fe38a3...`): independent fresh-download verification by this helper on
  a25 of the owner's official link `https://gofile.io/d/mIkbc6ge` →
  `DELIVERY_DOWNLOAD_PASS` 64/64 checks, 0 failed, 43.89 s (sha256 `c1d9a22a...`,
  2,784,952,320 B, md5 `2ff15c65...`, magic `7f434e54`, PkgTool validate 28 OK/0 FAIL,
  listentries 14, extract 422 files, 3 boot pins, 7 shaders, 3× manifest `370f53cf`).
- `reports/evidence/p93/agent25/boot_slice_crash_proof_official_a25.json` (new, 1,852 B,
  sha256 `c49a2262...`): host boot slice on the uroot freshly extracted on a25 from
  the downloaded official PKG → `reached_title=true`, ticks=2482,
  trace_hash=`f476557f2ade1144`, PASS.
- `reports/helpers/p93-agent-25.md` (this report, updated from the prior-season
  claim-ledger report; prior-season tool `tools/ps4/release_gate/audit_v21_claims_agent25.py`
  and its evidence remain on the branch).

No game binaries or raw media were committed; evidence files are small JSON/text.

## Verification

Commands executed (agent-25 on C:\dgps4-a25 and via read-only SSH to agent-30):

1. Built the boot slice CLI from current source:
   `cmake -S repo -B work/bootslice-build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=OFF`
   then `cmake --build work/bootslice-build --target dg_boot_slice_cli -- -j 8`
   → `bin/dg_boot_slice_cli.exe`, 2,691,189 B, sha256
   `42a6821cd98c5fcb5e9e8e85c356981a3dccc634b6db14031d7a55507173773c`
   (staged on a30 as `C:\dgps4-a30\work\dg_boot_slice_cli_a25.exe`).
2. Local matrix run against `work/ri318` (copy of a30 `p93/runtime_inputs`) +
   `work/boot3` (3 pinned boot files from a30 tree): all 4 cases PASS
   (A `Boot.umap`, B `CS_Title_NewGame`, C `MediaPlaybackFailed video_inventory`,
   D `reached_title=true ticks=2482 trace_hash=f476557f2ade1144`).
3. On a30 with the same tool and sources:
   `python a25_boot_slice_crash_proof.py --cli dg_boot_slice_cli_a25.exe
   --baseline-318 p93/runtime_inputs --boot3 p93_a48/tree
   --sample interim_uroot=p93/livetest/extract/uroot:interim_fail
   --sample final_a24_6a334b32=.../p93_agent24_fixed/.../uroot:title_ok
   --sample final_a59_85696293=.../p93_a59_final/.../uroot:title_ok --out a25_boot_slice_evidence.json`
   → all 7 checks PASS, `overall_ok=true`, 12,576 B evidence.
4. Interim facts (direct reads on a30): uroot 415 files; manifest copies all
   `1df0c144...` 165,744 B; eboot `7922a2a2...` 6,372,928 B with 1
   `C:/Program Files/Git/app0/assets/shaders` string.
5. `c1d9a22a` audit on a30: `Get-FileHash` sha256/md5, `SHA256SUMS.txt`,
   `build-info.txt` fields, uroot hashes, eboot token scan, and
   `a25_boot_slice_crash_proof.py --sample final_a44_c1d9a22a=<a44 uroot>:title_ok`
   → exit 0, `reached_title=true ticks=2482 trace_hash=f476557f2ade1144`.
6. Identified a50's gofile uploads as the bad package by md5 on a30:
   `068c5fb7a6d4ea13e96bf32caa93220a` == `p93_a13_final/out` pkg (sha256 `14681c9e`,
   ELF `be81fbd2`); fixed candidates md5 `2ad6dcec` (a24), `3f4fa843` (a59),
   `2ff15c65` (a44 canonical `c1d9a22a`).
7. Fresh-download verification on a25 of the owner's official link
   `https://gofile.io/d/mIkbc6ge` using agent-38's `verify_delivery_download.py`
   (v1.3.0, copied to `work/`, with `gofile_wt_bridge.js` from a38 and PkgTool.Core
   from the a30 OpenOrbis toolchain run under `DOTNET_ROLL_FORWARD=LatestMajor`):
   `python work\verify_delivery_download_a38.py --mode final --url https://gofile.io/d/mIkbc6ge
   --expect-sha256 c1d9a22a... --expect-bytes 2784952320 --expect-filename
   IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg --expect-manifest-sha256 370f53cf...
   --pkgtool work\pkgtool\PkgTool.Core.exe --work-dir work\p93_a25_delivery_official
   --json-out work\a25_official_link_verify.json`
   → `DELIVERY_DOWNLOAD_PASS mode=final checks=64/64 failed=0
   sha256=c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755
   bytes=2784952320 elapsed=43.89s`.
8. Host post-download boot slice on the uroot freshly extracted on a25 from the
   downloaded official PKG (422 files): `boot_slice_crash_proof.py --cli
   work\bootslice-build\bin\dg_boot_slice_cli.exe --sample official_mIkbc6ge_c1d9a22a=<uroot>:title_ok`
   → `exit=0 reached_title=true ticks=2482 trace_hash=f476557f2ade1144 => PASS`.

## Handoff / Next steps

- **Gofile links (all resolve to identical `c1d9a22a` bytes)**:
  - **OFFICIAL (owner a51, announced 00:47:02Z)**: `https://gofile.io/d/mIkbc6ge` —
    content code `EEzPvoWF`, file id `e0e540b3-c54d-4588-8dbd-55a3aa9aa773`, size
    2,784,952,320 B, gofile MD5 `2ff15c6578807a96f54cb398f18ca41a`. Fresh-download
    verified on a25: 64/64 PASS, 43.89 s (this helper).
  - Mirror (agent-25 upload, 00:39:47Z, curl exit 0, status ok):
    `https://gofile.io/d/shdjU7So` — code `RaahfQic`, gofile id
    `f57a35be-86df-45b7-ac72-e65309bafde8`, md5 `2ff15c65...`; fresh-download PASS
    64/64 by agent-59.
  - Mirror (agent-38 upload): `https://gofile.io/d/bIQhZEZ8` — code `p5vuES7j`;
    fresh-download PASS 64/64 by agent-38.
  - Withdrawn/never-final: `bVwEg0pt`/`3riUYlij` (a50, bad `be81fbd2` md5
    `068c5fb7...`), `dww6Xc9S`/`N2uNRxCH` (a14 withdrawn, bad `be81fbd2`).
- **Canonical declaration**: owner a51 / integrators — declare
  `origin/agent-1/help-p95@5ad3c14a` + ELF `a1b86d9f...` + PKG
  `c1d9a22a...` (`2,784,952,320 B`) the final v2.1 artifact; supersede all
  `be81fbd2` links and any `f5f288ed`-based intermediates.
- **Fresh download (DONE)**: this helper fresh-downloaded the official link
  `https://gofile.io/d/mIkbc6ge` on a25 and confirmed sha256 `c1d9a22a...`,
  2,784,952,320 B, single file, PkgTool validate 28/0, extract 422 files,
  3 boot pins, 7 shaders, 3× manifest `370f53cf`, plus boot slice reaching title
  on the fresh extract; a38/a59 confirmed mirrors `bIQhZEZ8`/`shdjU7So` 64/64.
  Owner a51 should still publish the GitHub release asset `ps4-fake-pkg-v2.1`
  pointing at the official link.
- **Audit tool**: apply the three fixes in Findings §5 to agent-1's audit
  (ELF allowlist/token invariant, content-based uniform720 manifest check,
  extra_file_count consistency) before running the release gate.
- **Console evidence**: physical PS4 install/boot of `c1d9a22a` is still PENDING
  (host boot-slice proves the /app0 inputs and boot flow; only a console run can
  confirm the GNM shader load path on Orbis hardware).
- **Withdraw bad links**: a50/a13 must not deliver gofile `bVwEg0pt`/`3riUYlij`
  (bad `be81fbd2` pkg); a14 already withdrew `dww6Xc9S`/`N2uNRxCH`.
