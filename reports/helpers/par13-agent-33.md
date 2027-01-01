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

---

# Round 2 (helper round dispatched after par13 was already marked done) - mirrors byte-verified, eboot FSELF/embedded ELF audit, owner-report audit

Branch `agent-33/help-par13`, round-2 merge commit `b9360d45` (merges
`origin/agent-2/p95` @ `a520f1f1` into round-1 `e0a65128`), based on
`origin/main` `b2ebf335` lineage. No main, owner, or other-agent files were
modified; all added files are under `tools/ps4/par13/agent33/`,
`tests/ps4/par13/agent33/`, `reports/evidence/par13/agent33/r2_*`, and this
report.

## Round 2 Summary

Round 1 closed P13-A pins and left three limitations that round 2 attacks with
new evidence rather than re-running the same checks:

| Round-2 item | Result | Evidence |
| --- | --- | --- |
| P13-E mirrors (`shdjU7So` agent-25, `bIQhZEZ8` agent-38) were metadata-only in the owner report | **CLOSED (byte-verified)**: both mirrors re-downloaded to disk, sha256/md5/size identical to official `c1d9a22a…` / `2,784,952,320 B`; agent-25 mirror copy additionally extracted with PkgTool and passed 53/53 payload pins | `r2_mirror_verify.json`, `r2_delivery/*.json`, `r2_pkgtool_logs/` |
| P13-A caveat: declared `elf_sha256`/`oelf_sha256` not re-derived from shipped `eboot.bin` | **NARROWED (structural proof)**: FSELF dissected (8 entries, 4 zero-digest meta + 4 plain data entries); embedded ELF header + 9 phdrs parsed; 4 wrapped-segment sha256 pinned; exact ELF/OELF hashes proven non-derivable because section headers (35,968 B) and non-wrapped bytes (total 1,908,544 B) are stripped by `create-fself` | `r2_eboot_embedding.json` (23/23 checks PASS) |
| P13-C owner report `reports/tasks/par13.md` claims not independently audited | **AUDITED**: 13/13 invariants hold, 8 findings recorded - new factual error **C1** (owner says agent-33 branch/report was not pushed; it existed 83 s before the owner commit) + M1/M2/M3/M4/M5/M7/M10 reconfirmed on tree | `r2_owner_report_audit.json`, `audit_owner_report_agent33.py` |

Overall release truth is unchanged: **NOT RELEASE_READY**. 0/12 console gates
PASS (all PENDING, no PS4 hardware in fleet), `release_gate.py` remains
BLOCKED, and the original-vs-port parity gaps (M13) are still open. Round 2
does not remove any blocker; it removes a delivery-verification caveat and
adds independent evidence + one owner-report correction.

## Round 2 Changes

- Added `tools/ps4/par13/agent33/audit_eboot_self_agent33.py` (FSELF header /
  entry table / embedded ELF header+phdrs / wrapped-segment sha256 / token
  region mapping / fresh-extract pin re-check against `docs/ps4/shaders.md`
  and `analysis/release_gate/p95_owner/official_verify.json`).
- Added `tools/ps4/par13/agent33/audit_owner_report_agent33.py` (git/timestamp/
  tree/ledger audit of the owner report's factual claims; emits findings with
  severity `owner-report-factual-error`, `report-claim-contradicted`,
  `ledger-mismatch-confirmed`).
- Added `tools/ps4/par13/agent33/consolidate_mirror_runs_agent33.py` (folds raw
  `verify_delivery_download.py` v1.3.0 runs; enforces official/mirror byte
  identity and payload pins).
- Added `tests/ps4/par13/agent33/test_round2_tools_agent33.py` (10 offline
  unit/negative-control tests for the three tools; 20 tests total with round-1
  tests, all OK).
- Added evidence under `reports/evidence/par13/agent33/`:
  `r2_eboot_embedding.json` (28,324 B), `r2_mirror_verify.json` (16,594 B),
  `r2_owner_report_audit.json` (15,621 B), `r2_delivery/` (5 raw verifier JSONs,
  59,952 B), `r2_pkgtool_logs/` (validate/listentries/extract logs, 2,090 B).
- External tools used (not committed): OpenOrbis PS4 Toolchain v0.5.4
  `toolchain-llvm-18.tar.gz` sha256
  `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`
  (matches `docs/ps4/shaders.md`), extracted `PkgTool.Core.exe` 159,744 B
  sha256 `0e689d8f03f45a9bdeceb832398c278e4f0989a0776fcf0e240e8a86ca8d1a65`
  (= doc pin), `PkgTool version 0.2.231.0`; verifier
  `work\par13\dl\verify_delivery_download.py` v1.3.0 sha256
  `3358b6f84baa8fb366960366ad47c61fe0e6a2e63565279a9552e1f69985aace`
  (agent-38 commit `f1f11ec6`).

## Round 2 Findings

### R2-1. Delivery re-download and mirror byte verification (P13-E)

All three gofile links were freshly downloaded to disk on this RDP and hashed
(sha256 + md5 + size), then two copies were extracted with PkgTool.Core.exe and
pinned. Consolidated result: `[mirror-verify] PASS checks=7 passed=7 failed=0`.

| Link | Raw download run | Local + PkgTool run | sha256 / md5 / bytes |
| --- | --- | --- | --- |
| official `https://gofile.io/d/mIkbc6ge` | `DELIVERY_DOWNLOAD_PASS 19/19`, 17.02 s (03:35:34Z) | `DELIVERY_DOWNLOAD_PASS 53/53`, 33.79 s (03:40:32Z), payload pins all OK | `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` / `2ff15c6578807a96f54cb398f18ca41a` / 2,784,952,320 |
| agent-25 mirror `https://gofile.io/d/shdjU7So` | `DELIVERY_DOWNLOAD_PASS 19/19`, 18.04 s (03:45:30Z) | `DELIVERY_DOWNLOAD_PASS 53/53`, 39.34 s (03:39:41Z), payload pins all OK | identical (byte-identical file on disk) |
| agent-38 mirror `https://gofile.io/d/bIQhZEZ8` | `DELIVERY_DOWNLOAD_PASS 19/19`, 17.2 s (03:35:17Z) | not extracted (raw byte identity only; honest limitation) | identical |

- Payload pins from the fresh agent-25 mirror extract (independent second
  extract, not the owner's output): 422 files, 2,762,823,233 B; top-level
  `eboot.bin` 1 + `analysis` 184 + `assets` 104 (96 asset + 8 extras) + `data`
  43 + `movies` 86 + `sce_module` 2 + `sce_sys` 2; 3/3 boot pins, 7/7 shader
  `.sb`, 3/3 uniform720 manifests (292,017 B, sha256 `370f53cf…`, inputs/outputs/
  passed 85, failed 0, pack digest `a670e088…`), eboot 6,904,240 B sha256
  `38ff5b9e…`, extras 321 / asset files 96. PkgTool `pkg_validate`,
  `pkg_listentries`, `pkg_extract` all rc=0 (14 entries; logs in
  `r2_pkgtool_logs/`).
- This closes the owner's P13-E "mirrors metadata-only, not re-downloaded"
  limitation. The owner's wording was accurate about its own process, not an
  error; the mirrors are now proven byte-identical, not just metadata-equal.
- Verifier check-count note: owner ran a newer/different verifier revision
  (`76/76`), round 1 used download mode with payload pins, round 2 found
  v1.3.0 = `19/19` download and `53/53` local+payload; same artifact sha256, so
  this is verifier check-count drift, not a content disagreement.

### R2-2. Shipped `eboot.bin` FSELF / embedded ELF audit (P13-A caveat)

`audit_eboot_self_agent33.py` on the fresh extract (`r2_eboot_embedding.json`,
`[eboot-self-audit] PASS checks=23 passed=23 failed=0`):

- Container: FSELF magic `4f153d1d`, version 0, mode 1, endian 1, attribs
  `0x12`, key_type `0x101` (fake SELF), header_size `0x3d0`, meta_size `0x3d0`
  (`= 8*80 + 80 + 0x100`, matching OpenOrbis `make_fself.py`), file_size
  6,904,240, 8 entries, flags `0x22` (2 signed blocks). 4 digest-only meta
  entries (indices 0,2,4,6; `has_digests=1`, no blocks) each point to its
  paired data entry; 4 data entries (indices 1,3,5,7; block size `0x4000`) map
  to wrapped ELF phdrs in order **0, 1, 2, 8**. All entries are plain
  (`encrypted=0`, `compressed=0`, `signed=1`), meta digest areas are all zero
  (expected for an unsigned fake SELF), entries are 16-byte aligned,
  non-overlapping, and the last data entry ends exactly at EOF.
- Embedded ELF at eboot offset `0x120`: ELF64 LE, `e_type=0xfe10`,
  `e_machine=0x3e`, entry `0xb9b98`, phoff `0x40`, phnum 9, shentsize 64,
  shnum 562, shstrndx 560, `e_shoff=0x821718`. Declared pins check out:
  `e_shoff + 562*64 = 0x82a398 = 8,561,560 = elf_bytes`; max segment end
  `0x863c88 = 8,797,320 = oelf_bytes` (phdr 8 `PT_SCE_DYNLIBDATA` offset
  `0x82a398` filesz `0x398f0`); eboot bytes/sha256 `38ff5b9e…` match.
- Wrapped segment sha256 now pinned directly from shipped `eboot.bin` (SELF
  data entry -> ELF phdr):
  - phdr 0 `PT_LOAD` 6,504,448 B (elf off `0x4000`, self off 14656):
    `54bcec59ddeca91b4cb78dc99410722a424da4ab58296d7308fcda4d32c23079`
  - phdr 1 `PT_SCE_RELRO` 147,456 B (elf off `0x638000`, self off 6519392):
    `5cbbcd56edce4db081c411c3c0996436a9e4d9500023ef1b204a8cffd6bf7bc4`
  - phdr 2 `PT_LOAD` 1,112 B (elf off `0x65c000`, self off 6666880):
    `41e251afc501c301d8209ab0ff7d7dfbca6301b8622bb64c1bf53fbc727f2ae5`
  - phdr 8 `PT_SCE_DYNLIBDATA` 235,760 B (elf off `0x82a398`, self off
    6668480, OELF tail): `7c72077f80f629125640550f49a06b648c40d060615dfa852c5354c59345a251`
- Derivability boundary (truthful caveat closure): reconstructed loaded view
  sha256 `7477fdbbd53835b41b16a4d86dc6348c5dfb2de3e0e7a54f5fc1c620104ef631`
  differs from declared `elf_sha256` (`a1b86d9f…`) and `oelf_sha256`
  (`8314eaeb…`). `create-fself` strips the section header table (offset
  8,525,592..8,561,560, 35,968 B) and the non-wrapped ELF bytes (covered
  6,888,776 B of 8,797,320 B; uncovered 1,908,544 B = 16,384 B below `0x4000`
  + 1,892,160 B gap `0x65c458..0x82a398`). Therefore exact full-file ELF/OELF
  hashes cannot be recomputed from `eboot.bin` alone; they stay build-info
  provenance pins, while every byte of the 4 wrapped segments is pinned above.
- Token checks: `/app0/assets/shaders` = 1 hit at eboot `0x5452f5`, inside data
  segment for phdr 0 (reconstructed elf offset 5,527,989), NUL-delimited token
  is exactly `/app0/assets/shaders`; `C:/Program Files/Git` = 0 hits;
  `C:/dgps4-a` = 1 hit at eboot `0x65c1a9` inside phdr 8
  `PT_SCE_DYNLIBDATA` (reconstructed elf offset 8,561,793 = OELF tail after
  `elf_bytes`), string
  `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`. This
  refines M8: the host build path is embedded once in the shipped eboot (in
  the OELF-only dynlibdata segment), not in the canonical ELF prefix; M8 stays
  OPEN for fix11/rebuild.

### R2-3. Independent audit of the owner's consolidated report (P13-C)

`audit_owner_report_agent33.py --owner-report <(git show origin/agent-19/par13:reports/tasks/par13.md)`
-> `[owner-report-audit] PASS checks=13 passed=13 failed=0 findings=8
contradictions=3 mismatches_confirmed=5`. Owner report: 23,001 B, sha256
`fbef9f4ba822bd129257d587e52c5dc2d0f7c8d015476c1be67b635764d5e8b5`
(git blob `5aa5f1d4…`), commit `a8f17d36` at `2027-01-01T03:25:35Z`.

- **C1 (NEW, owner-report factual error, CONFIRMED):** the owner report states
  "agent-33 (P13-A): no `agent-33/help-par13` branch or report was pushed at
  cutoff; the owner covered P13-A directly." In fact `origin/agent-33/help-par13`
  = `e0a65128` at `2027-01-01T03:24:12Z` - 83 seconds *before* the owner
  commit - containing `reports/helpers/par13-agent-33.md` 20,251 B sha256
  `bde5b9294721060f6f23df29e0c69d70872e4c6054f0e90d9ef66120946f684e` (git blob
  `e7612651…`, required headings present, no unchecked boxes), and helper-done
  was recorded at 03:27:27Z. The owner's P13-A numbers reproduce independently
  in round 2 (422 files, 2,762,823,233 B, same boot/shaders/manifest/eboot
  pins), but the claim that the helper branch/report did not exist at cutoff is
  false and should not be cited as provenance for P13-A work.
- **Reconfirmed open ledger/report mismatches (no change):**
  - **M1**: `analysis/release_gate/final_verdict.json` 25,856 B sha
    `8f615b4d…`, schema `dgps4.p85.release-gate-verdict.v1`, generated
    `2026-12-30T15:41:38Z`, tree head `df88f5dd…`, status BLOCKED exit 2, 15
    blockers - not candidate `a520f1f1`.
  - **M10**: `analysis/release_gate/final/components.json` 50,792 B sha
    `4fda8ec0…`, generated `2027-01-01T01:17:33Z`, 13 components, candidate
    tree `4bf6eace…` (not `a520f1f1`).
  - **M3**: in-tree `analysis/video/prepared_movies_manifest.json` 165,744 B
    sha `1df0c144…`; shipped/extracted uniform720 manifest 292,017 B sha
    `370f53cf…` (3 copies).
  - **M4**: `build-info.txt` `pkg_report_sha256=c1d9a22a…` equals the PKG
    sha256; actual `package-report.json` 272,190 B sha `acecfb6f…`.
  - **M7**: `reproduce.sh` 96,268 B sha `7f539d3a…`, 636 `dgps4-a30`
    occurrences, header `repo_commit_at_build='5ad3c14a…'`; `5ad3c14a` is not
    an ancestor of tag `ps4-fake-pkg-v2.1` (`35e15dee…`), which is in p93 head
    `d8d0a25f…`.
  - **M2**: `reports/tasks/p95.md` 9,759 B sha `a4d20011…` claims a refreshed
    `final_verdict.json` twice and says "Exact final gate commands/exit codes
    and refreshed blocker list are appended in the gate-results section below"
    - no heading matching `gate.?results` exists (headings end at
    `## Handoff / Next steps`), and the committed verdict is the stale M1 file.
  - **M5**: p95.md mentions interim ELF `be81fbd2` twice and withdrawn upload
    `3riUYlij`; never mentions `7922a2a2`, the official interim `eboot.bin`
    sha256 (`7922a2a2d695c710905ce5bf7639705bba3fbe6f680b4c6b3022d599732f716f`)
    from round-1 evidence.
- **Candidate-pin ancestry verified:** `origin/agent-2/p95` =
  `a520f1f10b4615923f5560f90e2937974afea171`, parent `ee2d4d54…`,
  `origin/agent-51/p93` = `d8d0a25f…` is an ancestor of `a520f1f1`; owner
  report mentions candidate `a520f1f1`, PKG sha `c1d9a22a…` and
  `2,784,952,320`.

## Round 2 Verification

Commands (from `C:\dgps4-a33`, all exit code 0):

```
python repo\tools\ps4\par13\agent33\audit_eboot_self_agent33.py ^
  --eboot work\par13\final_extract\uroot\eboot.bin ^
  --extract-root work\par13\final_extract\uroot ^
  --build-info repo\reports\evidence\p93\release_metadata\build-info.txt ^
  --official-verify repo\analysis\release_gate\p95_owner\official_verify.json ^
  --json-out repo\reports\evidence\par13\agent33\r2_eboot_embedding.json
-> [eboot-self-audit] PASS checks=23 passed=23 failed=0 failures=[]

python repo\tools\ps4\par13\agent33\consolidate_mirror_runs_agent33.py ^
  --run official.download=repo\reports\evidence\par13\agent33\r2_delivery\official_download.json ^
  --run official.local=repo\reports\evidence\par13\agent33\r2_delivery\official_local.json ^
  --run agent25.download=repo\reports\evidence\par13\agent33\r2_delivery\agent25_download.json ^
  --run agent25.local=repo\reports\evidence\par13\agent33\r2_delivery\agent25_local.json ^
  --run agent38.download=repo\reports\evidence\par13\agent33\r2_delivery\agent38_download.json ^
  --json-out repo\reports\evidence\par13\agent33\r2_mirror_verify.json
-> [mirror-verify] PASS checks=7 passed=7 failed=0 mirrors=['agent25', 'agent38']

python repo\tools\ps4\par13\agent33\audit_owner_report_agent33.py ^
  --repo repo --root repo --owner-report work\par13\owner_par13.md ^
  --round1-evidence repo\reports\evidence\par13\agent33\pkg_audit_agent33.json ^
  --json-out repo\reports\evidence\par13\agent33\r2_owner_report_audit.json
-> [owner-report-audit] PASS checks=13 passed=13 failed=0 findings=8 contradictions=3 mismatches_confirmed=5

python -m unittest discover -s tests/ps4/par13/agent33 -p "test_*.py" -v
-> Ran 20 tests ... OK (10 round-1 + 10 round-2 tests)
```

Raw delivery runs (verifier v1.3.0) produced:
`DELIVERY_DOWNLOAD_PASS mode=final checks=19/19 failed=0 sha256=c1d9a22a… bytes=2784952320`
for official (17.02 s), agent-25 mirror (18.04 s), agent-38 mirror (17.2 s);
`DELIVERY_DOWNLOAD_PASS mode=final checks=53/53 failed=0 sha256=c1d9a22a… bytes=2784952320`
for the local+PkgTool runs of the official copy (33.79 s) and agent-25 mirror
copy (39.34 s).

## Round 2 Handoff / Next steps

1. **agent-19 / par13 owner:** correct the C1 sentence in
   `reports/tasks/par13.md` (agent-33 P13-A branch `e0a65128` and report
   sha256 `bde5b929…` existed before the owner commit) when par13 is next
   touched; the P13-A/B/C/D/E numeric findings were otherwise independently
   reproducible.
2. **P13-E citation:** mirrors `shdjU7So` and `bIQhZEZ8` can now be cited as
   byte-verified (`c1d9a22a…`), not metadata-only; official link re-verified
   byte-identical on 2027-01-01. Keep the honest note that only the official
   copy and the agent-25 mirror copy were extracted with PkgTool (agent-38
   mirror raw byte identity only).
3. **M8 / fix11:** the host path
   `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf` is embedded
   exactly once in `eboot.bin` inside the OELF-only `PT_SCE_DYNLIBDATA` segment
   (eboot `0x65c1a9`, reconstructed ELF offset 8,561,793); a rebuild with
   portable source paths removes it. The clean shader token `/app0/assets/shaders`
   and absence of `C:/Program Files/Git` in the final eboot are confirmed.
4. **Release truth unchanged:** 0/12 console gates PASS (no PS4 hardware),
   release_gate BLOCKED, M1-M14 remain open/blocked as in the owner ledger;
   nothing in round 2 is console evidence or a release-readiness claim.
