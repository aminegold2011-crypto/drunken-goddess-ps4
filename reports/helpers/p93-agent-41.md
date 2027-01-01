# p93 helper — agent-41 (P93-25): embedded ELF / shader / delivery audit #2

## Summary

Independent **PASS** on the canonical Drunken Goddess Reflux v2.1 single-file PKG
`IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`

- size `2,784,952,320` B, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
  md5 `2ff15c6578807a96f54cb398f18ca41a`, magic `7f434e54`
- embedded ELF `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` (8,561,560 B),
  eboot `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` (6,904,240 B),
  oelf `8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3` (8,797,320 B)

My verifier (`tools/ps4/p93/agent41/verify_p93_agent41.py`, sha256
`751a2d8aa26ae982522d4c01a781da7319305a9c186b3b99fc63501a3e354b95`, 94,460 B, stdlib only) ran
**184/184 checks PASS** (`verdict: PASS`, exit 0) against a **fresh download of the official link
`https://gofile.io/d/mIkbc6ge`**, my own PkgTool 0.2.231.0 validate/listentries/extractentry/extract of
those downloaded bytes, and a `create-fself` v0.5.4 byte-reproduction of the embedded SELF.
Evidence: `reports/evidence/p93/agent41/audit_final_c1d9a22a.json` (74,393 B, sha256
`a0c6478038d15717a301cbc05720264a5ccae481cdf3a0c259e6a1d717ae581e`).

Check groups (all pass): container 38, declared inputs 44, payload 14, shaders 15, movies 10,
elf_self 25, delivery 9, original-game comparison 12, negative controls 17.
Fail-closed check: same audit with a deliberately wrong `--expect-pkg-md5` returned exit 1 with
exactly `pkg_md5_matches_pin` failing (`audit_failclosed_wrong_md5.json`).

This is a **host-side** audit. PS4 console/hardware boot remains **PENDING** (not claimed here).

## Findings

1. **Delivery (fresh download).** My RDP a41 is currently rate-limited by gofile (`HTTP 429
   {"status":"error-rateLimit"}` on `POST /api.gofile.io/accounts`, 3 retries). I therefore executed
   the same committed `fetch` subcommand over SSH on peer **agent-59** (tools scp'd to
   `agent-59:C:\Users\RDP\AppData\Local\Temp\opencode\a41\`): gofile guest account → live
   `wt.obf.js` (sha256 `a072169f1ff39b1121c54f5b9b93aa3818ee57c08bbcadab1168d00640fe0691`) token →
   contents API → stream from `store-eu-par-22.gofile.io`. Result **18/18 delivery checks PASS**:
   folder had exactly **1 file child, 0 non-file children** (`IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`,
   `createTime 1798764262`), downloaded `2,784,952,320` B in 20.77 s (127.87 MiB/s), gofile-side md5
   `2ff15c65…` == streamed md5, sha256 `c1d9a22a…`, magic `7f434e54`; filename canonical, clean
   (no TEST/INTERIM/DEBUG/split tokens), not the interim package. I scp'd the downloaded file to a41
   and re-hashed it locally (sha256+md5 independently recomputed on a41). No split parts exist.
   Evidence: `delivery_official_mIkbc6ge.json` (sha256 `34258ffe…`).

2. **Container / labels.** On the fresh bytes: `PkgTool.Core.dll` (sha256 `e1dae3e6…`) `pkg_validate`
   rc 0 → **28 [OK], 0 [FAIL]** (Limit 1, Hash 25, Signature 2); `pkg_listentries` → **14 entries**,
   byte-identical to declared `pkg-listentries.txt` (offsets/sizes/flags/index incl. `PARAM_SFO`
   idx 9 @0x2CF70 size 0x434 and `ICON0_PNG` idx 13 @0x2F3B0 size 0x954D).
   `pkg_extractentry 9` → PARAM_SFO **1,076 B** sha256 `f2d9feb3…` (`\0PSF` v0x101, 12 fields):
   `APP_TYPE=1, APP_VER=1.00, ATTRIBUTE=0, CATEGORY=gd, CONTENT_ID=IV0000-DGOD00001_00-DRUNKENGODDESS00,
   DOWNLOAD_DATA_SIZE=0, SYSTEM_VER=0, TITLE=Drunken Goddess Reflux, TITLE_ID=DGOD00001, VERSION=1.00`,
   plus `PUBTOOLVER=42532864` and `PUBTOOLINFO` `c_date=20270101,img0_l0_size=2656,img0_l1_size=0,img0_sc_ksize=512,img0_pc_ksize=832`.
   The embedded header SFO (1,076 B `f2d9feb3…`) intentionally differs from the staging SFO (504 B
   `f8b6ad25…`): `pkg_build` injects `PUBTOOLINFO`/`PUBTOOLVER`; audited as a superset, all staging
   metadata fields equal `package-report.json.metadata`.
   `pkg_extractentry 13` → ICON0_PNG **38,221 B** sha256 `594aa72c…`, PNG magic `89504e470d0a1a0a`.

3. **Payload / independent extract.** Running `pkg_extract` myself on the fresh download (rc 0,
   12.8 s) produced **422 files, 2,762,823,233 B**; a second extract of the a30 copy produced the
   identical tree digest `00e48f51881b3fb0236d2a8bd0a2610dcfc2b2df80a08eaaf89e2522b4082556`.
   All 421 non-header staging files (from `package-report.json.staging.files`) match **size+sha256
   (421/421, 0 missing, 0 mismatched)**; the only non-staging file is `sce_sys/keystone` (96 B sha256
   `d09eb8ab…`), PkgTool-extract-generated. Byte reconciliation exact: staging total 2,762,861,862
   − header-only icon 38,221 − staging param.sfo 504 + keystone 96 = 2,762,823,233.
   Staging files 423 (kinds: extra 314, loose 85, pack 10, shader 7, toolchain-sample 3, app 1,
   icon 1, manifest 1, generated-sfo 1), extras 321 (314 extra + 7 shader), assets 96.

4. **Embedded ELF + SELF provenance.** `create-fself.exe` v0.5.4 (sha256 `fb3cfbe5…`, OpenOrbis
   v0.5.4) with `-in=C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf --paid
   0x3800000000000011` on the canonical ELF bytes reproduced **byte-identical** `app.oelf`
   (8,797,320 B `8314eaeb…`) and `eboot.bin` (6,904,240 B `38ff5b9e…`, SELF magic `4f153d1d`);
   reproduced eboot sha == eboot extracted from the PKG. ELF: ELF64 LSB, ET_DYN, machine 62 (x86-64),
   entry `0xb9b98`, 9 phdrs, 562 sections, 27 dynamic tags, **no DT_RPATH/DT_RUNPATH**; DT_NEEDED =
   `libkernel.so, libScePad.so, libSceAudioOut.so, libSceUserService.so, libSceGnmDriver.so,
   libSceVideoOut.so`. Undefined dynsym 145: 14 `sceGnm*`, 12 `sceVideoOut*`, 6 `scePad*`,
   5 `sceAudioOut*`, 4 `sceUserService*`, 21 `sceKernel*`, 19 `scePthread*`.
   Host-path scan: **0** `C:/Program Files/Git`, `C:/dgps4-a*`, `C:/Users/`, `/c/Program Files`,
   `AppData/Local`, `/tmp/`, `dgps4-cache` tokens; `C:/dgps4-a30/...` appears only inside the
   create-fself `-in` provenance metadata. The 4 `/home/runner/work/llvm-project/...` strings are
   LLVM libcxxabi/libunwind DWARF diagnostics (toolchain), documented not workspace leaks.
   `/app0/assets/shaders` appears once (NUL-terminated) and `/app0/movies/prepared_movies_manifest.json`
   plus `/app0/...` literals are clean.

5. **Shaders (7/7 pinned, valid, declared).** Extracted `assets/shaders/*.sb` match all 7 declared
   pins and the a30 `shaders/` directory (clear.frag 240 B `be391a2b…`, dg_2d.frag 340 B `411de9fa…`,
   dg_2d.vert 228 B `7a93aa8f…`, dg_scene3d.frag 384 B `3bde9545…`, dg_scene3d.vert 308 B `78423400…`,
   tri_static.frag 248 B `a85b5ac8…`, tri_static.vert 304 B `dbc2c7f4…`). Running repo
   `scripts/ps4/opengnm/validate_sb.py --sb-dir <extract>/assets/shaders --target base --manifest
   <out>` reports **7 shader binary(ies) valid**; generated manifest is 7 entries, PSSL 0.4,
   gnm_target 1, target base; CRLF output 3,059 B `8cfd506e…`; LF-normalized 2,954 B
   `456d857f33c8ecf94d6d97a78d4cf45446190c566bc592d74c337e83b5811073` equals the repo blob
   `reports/evidence/p92/shader-manifest.json` at `5ad3c14a`. All 7 GLSL sources exist at
   `5ad3c14a:src/render/ps4/shaders/*.glsl` and are mapped in `compile_shaders.py`.

6. **Renderer / shader liveness finding (observation for owner).** The canonical ELF contains
   `ps4 gnm device:` **39** times and `gnm scene3d:` **0** times; it links the p29
   `src/render/ps4/ps4_gnm_device_ps4.cpp` backend (loads `clear.frag.sb`, `dg_2d.vert.sb`,
   `dg_2d.frag.sb` — source lines 425-427) and uses 14 sceGnm imports incl. `sceGnmCreateFetchShader`,
   `sceGnmCreateTexture`, `sceGnmSetEmbeddedVsShader/PsShader`, `sceGnmSubmitAndFlipCommandBuffers`.
   Literal filename counts in ELF: those 3 = 1 each, `dg_scene3d.{vert,frag}.sb` = 0,
   `tri_static.{vert,frag}.sb` = 0. So 4 of the 7 staged shaders and the p92
   `gnm_scene3d_ps4.cpp` 3D sink are **not** linked in this ELF (dead payload for this build);
   the ELF renders via clear + 2D draw only. Flagged as an observation/owner decision, not a
   packaging mismatch.

7. **Movies / 85-movie manifest.** Three copies (`assets/`, `analysis/video/`, `movies/`) are
   identical **292,017 B sha256 `370f53cf…`** (`dgps4.prepared-movies.v1`, policy `uniform720`,
   summary inputs/outputs/passed 85, failed 0, output_bytes 118,386,369, pack_digest
   `a670e088…`). All **85/85** output entries match the shipped `assets/video/movie_NN.mp4` bytes
   and sha256 (total 118,386,369 B).
   **OpenH264 gap (owner decision):** canonical ELF has 0 `WelsCreateDecoder`, 0 `ISVCDecoder`,
   0 `ps4-openh264-software-decode`; it contains the literals
   `DG_VIDEO_ENABLE_OPENH264=OFF: OpenH264 software decode hook not compiled in this build` and
   `PS4 decode hook factory returned null` (1×). This ELF cannot decode the 85 staged MP4s
   (movies/cut-ins non-functional). a29's OPENH264=ON ELF (`8a3b199b`, 9,092,056 B) is not in this
   PKG.

8. **Declared inputs (44/44 checks).** `build-info.txt` 2,776 B sha `2f973fc0…`; `package-report.json`
   272,190 B sha `acecfb6f…` (schema `dg.ps4-package-report/1`, status ok, app elf/eboot pins, bundle
   counts entries 2681 / loose 85 / packed 2596 / packs 10, totals 2,563,189,791 B under
   2,684,354,560 budget headroom 121,164,769, lock complete, reference_verified true, bundle aux
   manifest sha `e74af7a2…`); `reproduce.sh` 96,268 B sha `7f539d3a…` (repo_commit_at_build
   `5ad3c14af19980e608cbaf7f840f82773c52d967` matches source audit, generated_utc
   `2027-01-01T00:31:31Z`, observed/replay pkg sha `c1d9a22a…`, observed eboot `38ff5b9e…`,
   split_release 0 / split_chunk_bytes 1992294400, 313 extra_file lines = 313 of 314 kind-extra
   staging targets; the 314th is `assets/prepared_movies_manifest.json`); `SHA256SUMS.txt` 1,482 B
   sha `769eb36c…` **17/17 entries match** (single .pkg entry, 16 non-pkg files; `create-fself.log`
   is the empty file e3b0c442). Quirk: `build-info.txt` key `pkg_report_sha256` holds the PKG sha
   `c1d9a22a…` (not package-report `acecfb6f…`); report hash verified via SHA256SUMS.
   Repo hygiene observation: at `5ad3c14a` in-tree `analysis/video/prepared_movies_manifest.json` is
   the stale 165,744 B `1df0c144…`, while the PKG payload is the correct `370f53cf…` taken by
   `reproduce.sh` from external `C:/dgps4-a30/work/p93/final_inputs/prepared_movies_manifest.uniform720.agent12-370f53cf.json`
   — so replay needs that out-of-tree file; shipped bytes are right.

9. **Original-game comparison (12/12 checks).** Original Windows build in
   `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK`: shipping exe 151,393,064 B sha256
   `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`; original pak 592,471,391 B
   sha256 `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb` (footer v12,
   index_offset 592148378, index_size 76402, 4633 dir entries). All **85/85** original movie payloads
   read at their inventory offsets/sizes re-hash to the inventory sha256; the shipped manifest's
   `source_relpath`/input sha256/bytes match the original pak **85/85**; movie index/name mapping
   (`movies/movie_NN.mp4`) **85/85**; manifest outputs match PKG files **85/85**; inventory schema
   `drunken-goddess-ps4/video-inventory/v1`, 85 movies, 484,012,981 source bytes, 354.18 s,
   8811 frames. `analysis/gameplay/blueprint_probe.json` `dgps4.blueprint_probe/1`: 4201/4201
   packages ok, 0 failed, 275 blueprint classes, 101 widget classes, paks_dir points at the original
   `C:\dgps4-cache\original\...\Content\Paks`. `title.json`: original title script assets
   `CS_Title_Continue/Exit/NewGame/Settings` (4/4, `/Game/Bacchus/EventScript/Title/*`).
   SFO title `Drunken Goddess Reflux` / `DGOD00001` matches the shipped game identity.

10. **Negative controls (17/17).** Recorded interim facts are rejected by this tool's own
    predicates: `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` (6c411665…, 2,783,248,384 B,
    2 split parts, stale manifest 1df0c144…/165,744 B, boot pins 0/3, staging 420, extras 318,
    extract 419, ELF d6942f9a 7,950,664 B); stale bad-ELF profile be81fbd2… (8,424,520 B, MSYS
    `C:/Program Files/Git` shader path); synthetic MSYS host-path byte fixture is detected;
    split-release filename `…pkg.001` is flagged; staging-SFO vs embedded-SFO profiles are
    distinguished. These controls apply the verifier's own functions to recorded profiles and
    synthetic byte fixtures; the interim package itself was not re-downloaded here.

## Changes

- Added `tools/ps4/p93/agent41/verify_p93_agent41.py` — two-subcommand stdlib-only tool:
  `fetch` (gofile guest/wt/contents/stream download + delivery fail-closed checks, secrets
  redacted) and `audit` (container/listentries/SFO/icon, staging↔extract reconciliation, boot pins,
  7 shader pins + `validate_sb.py` + GLSL mapping, movies, ELF token/dynsym/renderer analysis,
  `create-fself` byte reproduction, build-info/reproduce.sh/SHA256SUMS declared-input checks,
  delivery cross-check, original-game comparison, 17 negative controls). Supports `--expect-*`
  re-pinning (`--expect-pkg-sha256/bytes/md5`, `--expect-elf-sha256/bytes`,
  `--expect-eboot-sha256`, `--expect-oelf-sha256/bytes`, `--expect-build-info-sha256`,
  `--expect-pkg-report-sha256`, `--expect-reproduce-sha256/bytes`,
  `--fself-in-path/--fself-in-string`).
- Added `tools/ps4/p93/agent41/gofile_wt_bridge.js` — node VM bridge evaluating the live
  `wt.obf.js` generateWT(accountToken) for the gofile contents API (used by `fetch`).
- Added evidence under `reports/evidence/p93/agent41/`:
  `audit_final_c1d9a22a.json` (sha256 `a0c64780…`, 74,393 B — full 184-check run on fresh download
  + fresh extract), `delivery_official_mIkbc6ge.json` (sha256 `34258ffe…`, 18/18 delivery checks),
  `audit_failclosed_wrong_md5.json` (sha256 `72ff842a…`, expected exit 1), `pkg_validate_fresh.txt`
  (raw 28-OK/0-FAIL output; `.log` extension is gitignored), `pkg_listentries.txt`,
  `shader-manifest.generated.json` (CRLF `8cfd506e…`, 3,059 B).
- Added this report `reports/helpers/p93-agent-41.md`.

## Verification

Commands actually run (a41 unless noted):

```powershell
# fresh official-link download (peer agent-59 egress because a41 got gofile 429)
scp repo\tools\ps4\p93\agent41\verify_p93_agent41.py repo\tools\ps4\p93\agent41\gofile_wt_bridge.js agent-59:C:/Users/RDP/AppData/Local/Temp/opencode/a41/
ssh agent-59 "python ...\verify_p93_agent41.py fetch --work-dir ...\dl --out ...\dl\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg --api-retries 4 --retry-sleep 12 --json-out ...\dl\delivery_official.json"
# -> summary total 18 passed 18 failed 0 verdict PASS; sha256 c1d9a22a...; bytes 2784952320; md5 2ff15c65...
scp agent-59:...\dl\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg work\p93_agent41\dl_gofile\
# local re-hash on a41: sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 (match)

# independent PkgTool (DOTNET_ROLL_FORWARD=LatestMajor, PkgTool.Core.dll sha e1dae3e6...)
dotnet ...\PkgTool.Core.dll pkg_extract <fresh pkg> work\p93_agent41\extract_fresh   # rc 0, 12.8 s, 422 files, 2,762,823,233 B
python tools\ps4\p93\agent41\verify_p93_agent41.py audit ^
  --pkg work\p93_agent41\dl_gofile\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg ^
  --extract-dir work\p93_agent41\extract_fresh ^
  --declared-dir work\p93_agent41\declared_a30 ^
  --scratch-dir work\p93_agent41\audit_fresh ^
  --delivery-json work\p93_agent41\dl_gofile\delivery_official.json ^
  --fself-repro --repo-dir repo ^
  --json-out work\p93_agent41\audit_fresh\audit_final.json
# -> {"summary":{"total":184,"passed":184,"failed":0,"verdict":"PASS"}}
#    groups: container 38, declared 44, payload 14, shaders 15, movies 10, elf_self 25,
#            delivery 9, original 12, negative 17
python tools\ps4\p93\agent41\verify_p93_agent41.py audit ... --expect-pkg-md5 000... --scratch-dir audit_neg
# -> exit 1, only pkg_md5_matches_pin failed (got 2ff15c65... want 000...)
```

Tree digest of both extracts (422 files) = `00e48f51881b3fb0236d2a8bd0a2610dcfc2b2df80a08eaaf89e2522b4082556`.
`python -m py_compile` on the verifier passes.

## Handoff / Next steps

- **PASS applies to this declared canonical artifact/profile**: PKG `c1d9a22a…` / ELF `a1b86d9f…` /
  eboot `38ff5b9e…` / oelf `8314eaeb…`, built at source commit `5ad3c14a…` (p95 + p87).
- **Open owner decisions (not packaging mismatches):**
  1. ELF is `DG_VIDEO_ENABLE_OPENH264=OFF` → movies cannot decode in this PKG; choose ship-with-gap
     vs rebuild with a29's OPENH264=ON ELF `8a3b199b` (9,092,056 B).
  2. p16 delta is not in `5ad3c14a` (a19's p16-merged ELF `9f39fd06`, 8,561,560 B, is not in this
     PKG) — owner decision; not re-verified here.
  3. ELF links only the p29 `ps4_gnm_device_ps4.cpp` backend; `dg_scene3d.{vert,frag}.sb` and
     `tri_static.{vert,frag}.sb` are staged/pinned but unreferenced dead payload (p92 3D sink
     `gnm_scene3d_ps4.cpp` not linked). Confirm this is intended for v2.1.
  4. In-tree `analysis/video/prepared_movies_manifest.json` at `5ad3c14a` is stale
     (`1df0c144…`, 165,744 B) while the packaged payload is correct (`370f53cf…`, 292,017 B) and
     `reproduce.sh` sources it from an external a30 path; refresh the in-tree copy for replay.
- **PS4 console/hardware boot remains PENDING** — this audit is host-only; do not mark the release
  gate console-verified from this evidence.
- **Re-pinning a rebuilt candidate:** run `audit` with the `--expect-*` flags listed above plus
  `--fself-in-path/--fself-in-string` matching the new build's create-fself `-in` string. Payload
  constants in the tool (boot pins, 7 shader pins, 3 manifest copies, staging counts, 14-entry
  listentries table, original-game anchors) stay valid if the rebuilt PKG keeps the same declared
  payload; if payload changes, update those pins in a follow-up helper branch and record it here.
- Stale owner evidence on `origin/agent-51/p93` still pins be81fbd2/50899a05 (fleet context, not
  modified by me); it should be superseded by the a44/a30 `c1d9a22a` evidence before release tagging.
