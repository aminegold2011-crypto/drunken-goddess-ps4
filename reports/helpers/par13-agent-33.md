# par13 — P13-A independent PKG pin / payload / original-provenance audit (agent-33)

## Summary

HELPER row **P13-A** (extract/inspect final + interim PKG; verify single-file /
bytes / sha256 / ELF / shaders / labels / extras / boot pins against declared
pins; reject stale artifacts) is complete with a real original-vs-port
comparison against `C:\dgps4-cache\original`.

**Truthful verdicts**

- **Final canonical artifact pins: PASS.** Freshly downloaded
  `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` (2,784,952,320 B, sha256
  `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, md5
  `2ff15c6578807a96f54cb398f18ca41a`, magic `7f434e54`) matches **every
  verifiable declared pin** in the p93 release metadata (`final_delivery.json`,
  `package-report.json`, `build-info.txt`, `release-manifest.json`,
  `SHA256SUMS.txt`) and extracts cleanly. Artifact/pin checks: **28/28 PASS**;
  all audit checks incl. metadata-claim checks: **49/50** (the single failure is
  a metadata mislabel, not an artifact mismatch — see findings).
- **Original-vs-port provenance: PASS.** Original UE5 exe/pak hashes, all 85
  original movie entries read directly from the original pak (484,012,981 B),
  and all 85 shipped port movies (ffprobe 9.1: 1280x720 H.264 High, duration
  delta 0.0 s vs original mixed resolutions/profiles) chain back to the
  original game bytes.
- **Interim crash package: MISMATCH_REJECTED.** Freshly downloaded
  `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` is byte-identical to the
  user-reported crashing package (2,783,248,384 B, sha256
  `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`, md5
  `b969116a7c79717b5c768f4bb501d628`). It is structurally valid to PkgTool
  (28 OK / 0 FAIL) but fails **13** declared-pin checks: 3 missing boot files,
  3 stale manifests (`1df0c144…`) whose outputs match only 66/85 shipped movies
  (19/85 mismatch), and a smaller eboot (`7922a2a2…`) with the MSYS-mangled
  shader path `C:/Program Files/Git/app0/assets/shaders`.
- **P13-A row status: PASS_WITH_CAVEATS; NOT release-ready.** No PS4 hardware
  exists in the fleet (owner p93/p95 state BLOCKED, `release_ready=false`,
  0/12 console gates PASS). Host-only pin audit cannot verify console
  install/boot. ELF/OELF exact hashes are not re-derivable from the shipped
  eboot, and the package was not rebuilt from source in this row.

Pinned inputs: declared metadata from `agent-51/p93@d8d0a25f` (metadata files
`final_delivery.json` 2,331 B `4bdaa760aa33062f…`, `package-report.json`
272,190 B `acecfb6f088d771…`, `build-info.txt` 2,776 B `2f973fc08064ad81…`,
`reproduce.sh` 96,268 B `7f539d3abfed7ecc…`); candidate repo trees audited at
`p93 d8d0a25f634d`, `p95 tip a520f1f10b46` (note: actual p95 tip is 2 commits
ahead of the earlier owner-declared `2c594d42` pin — flag for P13-C), and
`main b2ebf335ecd8`.

## Findings

### 1. Final package `c1d9a22a…` — all declared pins verified

- **Container / single-file:** one `.pkg` in its directory, no split
  companions; 2,784,952,320 B; sha256/md5/magic match `final_delivery.json`
  and `package-report.json`; label/content id/title match
  (`IV0000-DGOD00001_00-DRUNKENGODDESS00`, `DGOD00001`, `Drunken Goddess
  Reflux`, `1.00`, category `gd`).
- **PkgTool (LibOrbisPkg 0.2.231.0, `PkgTool.Core.exe` sha256
  `0e689d8f03f45a9bdeceb832398c278e4f0989a0776fcf0e240e8a86ca8d1a65`,
  toolchain tarball `3c7cd5bb…`):** `pkg_validate` 28 `[OK]` / 0 `[FAIL]` /
  0 `[WARN]`; `pkg_listentries` 14 header entries including PARAM_SFO (0x434)
  and ICON0_PNG (0x954D); `pkg_extract` rc 0 → 422 files, 2,762,823,233 B.
- **Staging reconciliation:** declared staging has 423 files /
  2,762,861,862 B. All **421/421** pinned non-header entries match the
  extracted tree (10 packs, 85 loose, 314 extras, 7 shaders, 1 app, 1
  manifest, 3 toolchain samples = 421; the 2 staging header entries are
  `sce_sys/icon0.png` and the pre-pack `sce_sys/param.sfo`). Delta 38,629 B is
  exactly pre-pack `param.sfo` 504 + `icon0.png` 38,221 − auto-added
  `sce_sys/keystone` 96; PkgTool rewrote the 504 B pre-pack SFO (`f8b6ad25…`)
  into the 1,076 B header PARAM_SFO (`f2d9feb3…`, all fields match) and added
  the 96 B keystone on extract. `build-info.txt pkg_extract_checked_files=421`
  equals staging minus the two header entries.
- **Boot pins 3/3:** `analysis/gameplay/blueprint_probe.json` 119,926 B
  `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9`;
  `analysis/gameplay/extracted/event_scripts/title.json` 8,457 B
  `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d`;
  `analysis/video/video_inventory.json` 491,557 B
  `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`.
- **Shaders 7/7:** `assets/shaders/{clear.frag,dg_2d.frag,dg_2d.vert,
  dg_scene3d.frag,dg_scene3d.vert,tri_static.frag,tri_static.vert}.sb`
  match the declared sha256/size pins (240/340/228/384/308/248/304 B). The
  `final_delivery` `shader_manifest_sha256 8cfd506e…` is the CRLF form of the
  tracked LF shader manifest `456d857f…` (2,954 B); all 7 shader entries in
  that manifest match the extracted blobs.
- **Extras 321/321:** 314 extra + 7 shader = 321 files, 191,388,946 B, all
  size+sha256 match declared pins (includes 85 `movies/movie_NN.mp4` extra
  copies; see movies below).
- **Bundle:** `assets/manifest.json` 1,131,680 B sha256 `e74af7a2…` matches
  declared bundle manifest pin; schema `dg.asset-manifest/1`, build
  `game-bundle-v2`, **10/10** packs match manifest + staging pins
  (2,444,803,422 B), **85/85** loose `assets/video/movie_NN.mp4` entries match
  manifest + staging pins (118,386,369 B), 2,681 entries (2,596 packed, 85
  loose), unique paths.
- **Movies:** three `prepared_movies_manifest.json` copies
  (`assets/`, `movies/`, `analysis/video/`) all `370f53cf…`, 292,017 B,
  policy `uniform720`, actions `{transcode: 85}`, 1280x720/85, 85 passed /
  0 failed, recomputed pack digest
  `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa` matches
  declared; active manifest output hashes match actual payload **85/85**;
  `movies/` and `assets/video/` copies are byte-identical (85 each).
- **EBoot:** `eboot.bin` 6,904,240 B sha256
  `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` matches
  declared app/eboot pin; magic `4f153d1d`; distinct values
  `\0/app0/assets/shaders\0` present, zero `C:/Program Files/Git` / drive-
  qualified `/app0` path tokens, `/app0/movies/prepared_movies_manifest.json`
  NUL-delimited token present, OPENH264/FFMPEG markers present, 1 embedded
  `\x7fELF` header magic.
- **Header SFO + icon:** SFO fields match declared metadata (`APP_TYPE=1`,
  `APP_VER=1.00`, `ATTRIBUTE=0`, `CATEGORY=gd`, `CONTENT_ID=IV0000-
  DGOD00001_00-DRUNKENGODDESS00`, `DOWNLOAD_DATA_SIZE=0`, `PUBTOOLVER=
  0x02890000`, `SYSTEM_VER=0`, `TITLE=Drunken Goddess Reflux`,
  `TITLE_ID=DGOD00001`, `VERSION=1.00`); icon0 38,221 B
  `594aa72c10f0…` matches declared.

### 2. Interim crash package `6c411665…` — rejected; root causes reproduced

Observed: 2,783,248,384 B (−1,703,936 B vs final), sha256 `6c411665…`, md5
`b969116a…`, magic `7f434e54`; identity equals the reported user-crash PKG.
PkgTool validate 28 OK / 0 FAIL and extract rc 0 (419 files, 2,761,293,162 B),
so this is **stale payload/wrong pins, not header corruption**. Mismatches
against final declared pins (13 checks):

1. **Three boot files missing (0/3):** `analysis/gameplay/blueprint_probe.json`,
   `analysis/gameplay/extracted/event_scripts/title.json`,
   `analysis/video/video_inventory.json` absent from interim tree.
2. **Three stale movie manifests (`1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`,
   165,744 B each)** in `assets/`, `movies/`, `analysis/video/` vs shipped
   uniform720 `370f53cf…`
   (292,017 B): policy `action`, actions `{copy: 18, remux_faststart: 1,
   transcode: 66}`, declared output_bytes 376,766,973 and resolutions
   `{1280x720:66, 1320x600:1, 1920x1080:18}`. Actual payload is the uniform720
   118,386,369 B set; **19/85** manifest output hashes mismatch actual payload
   (all 18 `copy` + 1 `remux_faststart`; the 66 `transcode` outputs coincide
   with final), proving the manifest is stale relative to the payload.
3. **EBoot differs:** 6,372,928 B `7922a2a2d695…` vs 6,904,240 B `38ff5b9e…`;
   contains `C:/Program Files/Git/app0/assets/shaders` (MSYS-mangled path,
   offset 0x4d7e8b), no NUL-delimited `/app0/assets/shaders` token.
4. **Tree diff final vs interim:** only-in-final = the 3 boot files; only-in-
   interim = none; changed = 3 manifests + `eboot.bin`; total byte delta
   1,530,071 = boot files 619,940 + eboot shrink 531,312 + 3 manifests shrink
   378,819. Interim staging matches **414/421** pinned entries; extras
   **315/321**; shaders 7/7, bundle packs/loose/manifest and movies payload
   copies equal final. Header SFO/icon fields match (SFO bytes differ only via
   `PUBTOOLINFO` date).

### 3. Original-vs-port provenance PASS (real original bytes, not packaging only)

- Original exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\
  Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- Original pak: `...\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak`,
  592,471,391 B, sha256 `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb`
  — matches the source pin shipped in the PKG's
  `analysis/video/video_inventory.json` (`video_inventory` itself pinned
  `a706f8b9…`).
- Read all 85 movie data ranges from the original pak (`data_offset`/
  `data_size`): **85/85** bytes hash to the inventory sha256 (484,012,981 B),
  and **85/85** final manifest `input.sha256`/`bytes` match those original
  pak bytes.
- Extracted original 85 mp4s outside the repo to `D:\work\a33_par13\
  original_movies_extract`; ffprobe 9.1: original resolutions mixed
  `{1320x600, 1920x1080, 2560x1440}`, profiles `{High, Main}`; port movies
  **85/85 = 1280x720 H.264 High**; max and mean format duration delta **0.0 s**
  across all 85 pairs (`ffprobe.exe` 110,374,912 B sha256
  `df0199f606faa88e9ad192732a7c3987acfb647663534c297772e17730611a08`).
- Final manifest pack digest recomputed `a670e088…` = declared; each port
  output matches both `movies/` and `assets/video/` copies.

### 4. Metadata / repo findings (for P13-C/D; not final-artifact pin failures)

- **Stale tracked repo default manifest:** `analysis/video/
  prepared_movies_manifest.json` is `1df0c144…`/165,744 B (action policy) at
  `main b2ebf335`, `p93 d8d0a25f`, and `p95 a520f1f1`, while the PKG payload
  ships `370f53cf…`/292,017 B uniform720. The PKG itself is correct; a rebuild
  from repo defaults would pick the stale manifest.
- **`build-info.txt pkg_report_sha256` mislabel:** value is `c1d9a22a…` (the
  PKG sha256), not package-report sha256 `acecfb6f…`. `SHA256SUMS.txt`,
  `release-manifest.json`, and `final_delivery.package_report_sha256` carry
  the correct `acecfb6f…`.
- **Source commit ancestry:** declared `source_commit 5ad3c14a…` is an
  ancestor of `p95 a520f1f1` (True) but NOT of `p93 d8d0a25f` or `main
  b2ebf335` (False).
- **Rebuild provenance:** `reproduce.sh` (96,268 B) contains 636
  `C:/dgps4-a30` tokens across 324 `work/p93` lines; `build-info.txt` says
  `compiler=unused linker=unused cmake=unused` (prebuilt ELF/OELF inputs) and
  points `prepared_movies_manifest` at an absolute a30 work path. Pins match;
  package is not reproducible from the committed repo alone.
- **ELF/OELF exact pins (a1b86d9f…/8,561,560 B, 8314eaeb…/8,797,320 B)** were
  not independently re-derived from the shipped eboot (PkgTool converts them
  to FSELF eboot); eboot pin matches and has clean path tokens. From-source
  ELF rebuild claims belong to other rows and were not re-run here.
- **Owner pin drift:** p95 tip `a520f1f1` is 2 commits ahead of earlier
  owner-declared candidate `2c594d42`; reports citing the older pin should be
  reconciled in P13-C.

### 5. Caveats / blockers

- No PS4 console available: final PKG is host-verified only. Owner p93/p95
  truth gate = 0/12 console gates PASS, `release_ready=false`. Actual console
  install/boot/play of `c1d9a22a…` (and confirmation the crash is gone on
  hardware) remains **BLOCKED/PENDING**.
- Final verdict `PASS_WITH_CAVEATS` means declared-pin/provenance audit passes;
  it does not claim release-readiness or console hardware PASS.
- Interim `izfkEH6A` link remains a known-bad crash package and must not be
  presented as a candidate.

## Changes

Branch `agent-33/help-par13` (new files only; no source/owner files edited):

- `tools/ps4/par13/agent33/audit_pkg_pins_agent33.py` (103,077 B, sha256
  `0374ff30c6bf2a7f030434877ef7e19660e96f6eceae70f66f7a1f8ea6bef5ef`) —
  independent stdlib-only audit: PKG digests, tree scans/diff, minimal SFO
  parser, eboot token scan, staging/header reconciliation, bundle/pack/loose/
  movies verification, original-pak movie byte verification, ffprobe compare,
  metadata/repo claim checks, JSON+Markdown evidence writer.
- `tests/ps4/par13/agent33/test_audit_pkg_pins_agent33.py` (10,131 B, sha256
  `edda1ca8b52ab4f35c7100d7de6455dee736a50e76ff4beb653852cc9a25170b`) — 10
  offline unit/negative-control tests (pin mismatch, missing file, MSYS eboot
  token, tampered pack digest, stale action manifest, SFO parser, listentries
  parser, diff, PKG digest).
- `reports/evidence/par13/agent33/pkg_audit_agent33.json` (574,295 B, sha256
  `562feb7ad7292e242453376d072d49356b0b811a66cc9f71ad91d16ea11052aa`) — full
  structured evidence (all checks, 423 staging pins, 321 extras, 85 movie
  rows, ffprobe rows, diff, repo checks).
- `reports/evidence/par13/agent33/pkg_audit_agent33.md` (13,175 B, sha256
  `d8faf3cb9cfce5a971be02ab85e03698f034041182024182daee98545a8c44e7`) —
  human-readable audit summary.
- `reports/evidence/par13/agent33/pkgtool_logs/{final,interim}_{validate,
  listentries,extract_log}.txt` — raw PkgTool logs (verify `final_validate.txt`
  1,206 B sha256 `0ba34f9861d22322bdbd8f29febe858083199bbb6b54f39223d374768933b3e9`,
  `final_listentries.txt` 857 B `7c4a71d558dc0c59e5880abef5b7706a72089a220495cecd824af1067d970e5b`,
  `final_extract_log.txt` 27 B `435bd7e039117a95ffda352f0eafdeebcfc4c1540408cc50a5ec803d36a0cd40`,
  `interim_validate.txt` 1,206 B `4a7f3b3a9a6c778c6e5574496761601d39de3c11a5bce3980e29a5e4d220ea5a`,
  `interim_listentries.txt` 857 B `991673292b073cc5a4c64a6cce8ed3eae1a394b75ea0e67374719fa94668f22d`,
  `interim_extract_log.txt` 27 B `435bd7e039117a95ffda352f0eafdeebcfc4c1540408cc50a5ec803d36a0cd40`).

## Verification

Tools used (all installed outside repo): Python 3.12.10;
OpenOrbis toolchain tarball `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`
→ `PkgTool.Core.exe` sha256 `0e689d8f03f45a9bdeceb832398c278e4f0989a0776fcf0e240e8a86ca8d1a65`
(run with `DOTNET_ROLL_FORWARD=Major`, `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`);
ffmpeg 9.1 essentials zip sha256 `b9bbbb3acece000cbeec994f856649354e52c773807841e78908374b24d658fd`
(`ffprobe.exe` used for 170 probes).

1. **Fresh downloads** (agent-38 reference downloader `verify_delivery_download.py`,
   `--no-pkgtool --no-payload-pins`; then independently re-hashed by my audit
   tool):
   - final `https://gofile.io/d/mIkbc6ge` → `dl_final.json`:
     `DELIVERY_DOWNLOAD_PASS` 19/19 checks, observed 2,784,952,320 B
     `c1d9a22a…`/`2ff15c65…`/`7f434e54`.
   - interim `https://gofile.io/d/izfkEH6A` → `dl_interim.json`:
     `DELIVERY_DOWNLOAD_PASS` 17/17 checks (it passed identity checks for the
     bad interim identity), observed 2,783,248,384 B `6c411665…`/`b969116a…`.
2. **PkgTool runs (mine, both packages):**
   `PkgTool.Core.exe pkg_validate <pkg>` → rc 0, 28 OK/0 FAIL (logs committed);
   `pkg_listentries` → 14 entries (log committed); `pkg_extract <pkg>
   D:\work\a33_par13\...\extract` → rc 0 (422 / 419 files; logs committed);
   `pkg_extractentry <pkg> 9 param.sfo`, `13 icon0.png` + `sfo_listentries`.
   Key outputs: final PARAM_SFO (0x434 = 1,076 B, sha `f2d9feb3…`) vs prepack
   staging 504 B `f8b6ad25…`; icon0 `594aa72c…` both; interim icon identical,
   interim SFO `5d2ecec7…` (PUBTOOLINFO `c_date=20261230` vs `20270101`).
3. **Unit/negative-control tests:**
   `python -m unittest discover -s tests/ps4/par13/agent33 -p "test_*.py" -v`
   → **Ran 10 tests … OK** (includes tampered-pin, tampered pack digest,
   stale action manifest, MSYS eboot token, bad SFO magic, missing file).
4. **Full audit command (recorded verbatim in `pkg_audit_agent33.json.argv`):**
   ```powershell
   python tools\ps4\par13\agent33\audit_pkg_pins_agent33.py `
     --final-pkg D:\work\a33_par13\final_dl\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
     --final-extract D:\work\a33_par13\final_dl\extract\uroot `
     --interim-pkg D:\work\a33_par13\interim_dl\TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg `
     --interim-extract D:\work\a33_par13\interim_dl\extract\uroot `
     --declared-dir C:\dgps4-a33\work\par13\wt_p93\reports\evidence\p93\release_metadata `
     --final-delivery C:\dgps4-a33\work\par13\wt_p93\reports\evidence\p93\final_delivery.json `
     --shader-manifest C:\dgps4-a33\work\par13\wt_p95\reports\evidence\p92\shader-manifest.json `
     --bundle-reference C:\dgps4-a33\work\par13\wt_p95\analysis\bundle_v2\reference.json `
     --final-param-sfo D:\work\a33_par13\final_dl\param.sfo --final-icon0 D:\work\a33_par13\final_dl\icon0.png `
     --interim-param-sfo D:\work\a33_par13\interim_dl\param.sfo --interim-icon0 D:\work\a33_par13\interim_dl\icon0.png `
     --final-logs-dir D:\work\a33_par13\final_dl --interim-logs-dir D:\work\a33_par13\interim_dl `
     --copy-logs-to C:\dgps4-a33\repo\reports\evidence\par13\agent33\pkgtool_logs `
     --original-pak C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak `
     --original-exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe `
     --original-extract-dir D:\work\a33_par13\original_movies_extract `
     --ffprobe D:\work\a33_par13\tools_ffmpeg\extract\ffmpeg-9.1-essentials_build\bin\ffprobe.exe `
     --repo-tree p93_final=C:\dgps4-a33\work\par13\wt_p93 `
     --repo-tree p95_tip=C:\dgps4-a33\work\par13\wt_p95 `
     --repo-tree main_b2ebf335=C:\dgps4-a33\repo `
     --json-out reports\evidence\par13\agent33\pkg_audit_agent33.json `
     --md-out reports\evidence\par13\agent33\pkg_audit_agent33.md
   ```
   Output verdict JSON: `p13a_status=PASS_WITH_CAVEATS`,
   `final_artifact_pins=PASS` (artifact checks 28/28, pin failures 0; combined
   49/50 with metadata claim failure `build_info:pkg_report_sha256…`),
   `original_comparison=PASS` (0 failures), `interim_findings=MISMATCH_REJECTED`
   (13 mismatches), `release_ready=false`.
5. **Evidence hashes:** see Changes above; JSON/MD regenerated from the final
   script sha `0374ff30…`; raw PkgTool logs copied with matching source hashes.

## Handoff / Next steps

- **P13-C (agent-19 / claims ledger):** carry forward the repo-default stale
  manifest (`1df0c144` → must be `370f53cf` on candidate/main), the
  `build-info pkg_report_sha256` mislabel, the `5ad3c14a` ancestry gap on
  p93/main, the CRLF-vs-LF shader manifest hash note, and p95 tip drift
  `2c594d42` → `a520f1f1`.
- **P13-D (blocker closure vs original):** this row adds real original-pak
  movie provenance (85/85 source-byte hashes + 85/85 port outputs + 0.0 s
  duration delta) but does not close console gates; final crash fix remains
  console-PENDING (0/12 console PASS).
- **P13-E (fresh download/mirror):** fresh official final link
  `mIkbc6ge` verified `c1d9a22a…`; mirrors `shdjU7So`/`bIQhZEZ8` were not
  re-downloaded by me (owner p93/agent-38 evidence only); interim `izfkEH6A`
  is still the known-bad `6c411665…` crash package.
- **Anyone citing P13-A:** use `pkg_audit_agent33.json` as source of truth;
  re-run the audit tool against checked-out p93 metadata + extracted trees if
  a new candidate PKG is cut; do not claim release-readiness from this host-only
  audit.
