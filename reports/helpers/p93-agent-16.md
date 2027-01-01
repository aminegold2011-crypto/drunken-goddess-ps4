# p93 helper (agent-16) - P93-14 package/entry provenance verifier

Row P93-14: strict entry audit + v2.1 provenance verifier on the final candidate,
cross-review of peer verifier/build outputs, PASS/FAIL details. Branch
`agent-16/help-p93`.

## Summary

Delivered `tools/ps4/p93/agent16/verify_final_v21_agent16.py` (83,314 B, 1,687
lines, stdlib-only, ASCII-only, sha256
`5e30bca83100e8c3575b714fe439f16aaa1d714889acd98b288ecbe35571f45f`): a
fail-closed verifier that re-runs OpenOrbis PkgTool.Core on the actual PKG bytes
and audits every extracted entry, the ELF, the embedded fSELF eboot, the bundle
manifest, the 85 videos, and the build-info/package-report provenance documents.
It is not a wrapper around a build log: every pin is re-derived from bytes.

Results on the shared a30 artifacts (full JSON evidence committed under
`reports/evidence/p93/agent16/`):

| case | PKG sha256 | ELF sha256 | verifier result |
|---|---|---|---|
| a44 canonical final (a30 `p93_a44_final_p95p87/out`) | `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` | `a1b86d9f...f549b7` | **PASS 108/108** |
| a59 fixed (a30 `p93_a59_final/out`) | `85696293147fe7373374c93aed914cef5e0db5ca0f3d7753214d80dc7cba57e0` | `f5f288ed...22208` | **PASS 108/108** |
| a24 fixed (a30 `p93_agent24_fixed/out`) | `6a334b321d6badcfa4aa125829d0fca527aad26ef36d21b2adb1d6ff81764823` | `f5f288ed...22208` | **FAIL 105/108** only on build-info provenance |
| a13 pre-fix negative control (a30 `p93_a13_final/build/package-work/pkg-out`) | `14681c9e05af1fd85d83b7b1274821f3b3819f062f16b126caca9472add9ad82` | `be81fbd2...9c6a8` | FAIL (expected) |

The canonical final package `c1d9a22a` (2,784,952,320 B, ELF `a1b86d9f`,
eboot `38ff5b9e`, 2,762,861,862 B staging) passes every PKG, entry, bundle,
video, ELF and eboot invariant. The pre-fix negative control is rejected on the
P0 shader-path defect at PKG, ELF and eboot level. Physical PS4 console boot
remains **PENDING** (no console available); everything below is static
machine-code and byte-level evidence.

## Findings

### 1. P0 crash root cause (machine-code proof, not just packaging)

The interim TEST-ONLY package (`6c411665`, `d6942f9a` ELF) and the first
"final" rebuild (`be81fbd2` ELF) bake the MSYS/Git-Bash-mangled path
`C:/Program Files/Git/app0/assets/shaders` into `default_ps4_shader_dir()`.
Observed in the ELFs:

- interim `d6942f9a` (7,950,664 B): mangled literal at file `0x4d892b` / va
  `0x4d492b`; `default_ps4_shader_dir` @`0x402950` (235 B); initialize
  @`0x402db0` calls it @`0x402f46`.
- pre-fix final `be81fbd2` (8,424,520 B): mangled literal at file `0x531030` /
  va `0x52d030`; default @`0x44df10` (235 B); initialize @`0x44e370` calls it
  @`0x44e506`.
- fixed `f5f288ed` (8,424,520 B): one clean NUL-wrapped `/app0/assets/shaders`
  at va `0x52fa62` (file `0x533a62`), zero host tokens; default @`0x44df10`
  (188 B) RIP-relative ref @`0x44df68`; initialize @`0x44e340` (1501 B) inlines
  the ref @`0x44e538`.
- canonical `a1b86d9f` (8,561,560 B, p95+p87 build `5ad3c14a`): ELF64 LE
  ET_DYN x86-64, entry `0xb9b98`; 4 PT_LOADs: RX file `0x4000` va 0 fsz
  `0x4c5010` fl `0x5`; RO file `0x4c9010` va `0x4c5010` fsz `0x16c1c8` fl
  `0x4`; RW file `0x638000` va `0x634000`; RW file `0x658000` va `0x654000`.
  One clean NUL-wrapped `/app0/assets/shaders` at file `0x5459b5` / va
  `0x5419b5`; `default_ps4_shader_dir` @`0x45cce0` (188 B) ref @`0x45cd38`;
  `Ps4GnmBackend::initialize` @`0x45d110` (1501 B) inlined ref @`0x45d308`;
  `DG_PS4_SHADER_DIR` string count 1; zero host tokens; DT_NEEDED exactly
  `libkernel.so, libScePad.so, libSceAudioOut.so, libSceUserService.so,
  libSceGnmDriver.so, libSceVideoOut.so`; marker symbol counts
  createPs4GcmBackend 1, Ps4GnmBackend 24, Ps4GnmDevice 24, Ps4VideoPresenter
  20, Ps4VideoPresentation 10, RuntimeStateTelemetry 12.

A bare `count("/app0/assets/shaders") == 1` check is **not sufficient**: the
mangled host literal still contains that substring once. The decisive
verifier invariants are zero host-path tokens (`C:/`, `Program Files`,
`Git/app0`, ...), exactly one NUL-wrapped clean literal, and a RIP-relative
reference to that literal from `default_ps4_shader_dir` (called or inlined by
`Ps4GnmBackend::initialize`). The product fix is to wrap the CMake configure in
`MSYS2_ARG_CONV_EXCL=*` / `MSYS_NO_PATHCONV=1` so `-DDG_PS4_SHADER_DIR=
/app0/assets/shaders` is not path-converted (verified by agent-14 and
independently reproduced clean-vs-mangled by agent-29).

Mechanism (confirmed statically): `Ps4GnmBackend::initialize` ->
`Ps4GnmDevice::load_stage` fopen of the non-existent host path fails ->
`prepareTitle` returns false -> `ps4_entry.cpp` main returns 1. The bootstrap
material additionally needed the 3 boot pins (below); the interim package
lacked them and shipped the stale action-policy video manifest. That PS4
firmware turns the non-zero exit into the observed error dialog is the
expected manifestation; the exact dialog text was not observable on hardware
(no console) and is marked PENDING.

### 2. Canonical a44 package PASS (108/108)

- Identity: filename `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, magic
  `7f434e54`, 2,784,952,320 B, sha256 `c1d9a22a...f755`, no split siblings, no
  TEST/INTERIM label, not in the known-bad PKG list (interim `6c411665`, pre-fix
  `14681c9e`/`79f913b4`/..., v2.0 `9fa31ab5`).
- Fresh PkgTool.Core: `pkg_validate` 28 OK / 0 FAIL (Hash 25, Limit 1,
  Signature 2); `pkg_listentries` 14 entries with the exact required set;
  `pkg_extract` rc0 -> 422 regular files, 2,762,823,233 B (the report's 423
  staging entries sum to 2,762,861,862 B = uroot - 96 B keystone + 38,725 B
  header-only `param.sfo`/`icon0.png`); `pkg_extractentry`
  ICON0_PNG 38,221 B sha256 `594aa72c...510e` with PNG magic; PARAM_SFO header
  entry 1,076 B sha256 `f2d9feb3...af2a` (see finding 4).
- Strict entry audit: 101 derived-core files (eboot.bin, assets/manifest.json,
  10 packs, 85 `assets/video/movie_XX.mp4`, 3 toolchain prx, 96 B
  `sce_sys/keystone`) + 321 extras (191,388,946 B; analysis 184, movies 86,
  data 43, assets 8) = 422. Extras catalog sha256 over sorted
  `path<TAB>bytes<TAB>sha256` lines is
  `25ae8640adf7931c305cdfe653cdc8d9b8649955e2ad19d3dac5be886fb70dee`
  (identical in a24/a59/a44 reports). 3 boot pins: blueprint_probe
  `f65d1295` (119,926 B), `analysis/gameplay/extracted/event_scripts/title.json`
  `f393fbe3` (8,457 B; not the UI title.json), video_inventory `a706f8b9`
  (491,557 B). 7 shaders pinned; I independently ran
  `repo/scripts/ps4/opengnm/validate_sb.py --sb-dir work/p93/shaders --target
  base` on the a44 staged shader blobs: 7/7 valid (stage 1/2, target 1, CRCs
  `0xeb175efc`, `0x1fd77411`, `0xe5383e57`, `0x169ca031`, `0x6fd7c30e`,
  `0x05ed0bb7`, `0x95bb75e0`) and all 7 sha256 equal the PKG pins.
- Bundle/media provenance: `assets/manifest.json` sha256 `e74af7a2...4953`
  (1,131,680 B); 10 packs exactly match pinned sha256+bytes (pack_bytes
  2,444,803,422); 2681 entries (2596 packed, 85 loose); loose bytes 118,386,369;
  total 2,563,189,791; budget 2,684,354,560; headroom 121,164,769; 85
  `movies/movie_XX.mp4` copies byte-identical to `assets/video/movie_XX.mp4`.
- Prepared-movies manifest: 3 byte-identical copies
  (`movies/`, `assets/`, `analysis/video/`), 292,017 B, sha256
  `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`, not the
  stale 165,744 B `1df0c144` revision. Parsed and recomputed: 85/85 uniform720
  1280x720 H.264 High@L4.0 yuv420p, 85/85 verify flags ok, output_bytes
  118,386,369, pack digest recomputed `a670e088...eaaa`, inputs 484,012,981 B
  matching packaged `video_inventory.json` 85/85 (sha+size), declared source
  manifest `extracted_manifest.json` `5a3c8e2b` (see finding 5).
- MP4 independent box check (no ffprobe/manifest trust): 85/85 first top-level
  box `ftyp`, `moov` before `mdat` (faststart), `tkhd` dims 1280x720, identical
  to the `assets/video` copy.
- eboot (`38ff5b9e`, 6,904,240 B, fSELF magic `4f153d1d`): embeds both
  non-writable PT_LOAD segments of the ELF byte-identically at delta -0x6c0
  (RX at `0x3940`, RO at `0x4c8950`); exactly one NUL-wrapped clean shader
  token; zero `Program Files`/`Git/app0`; the single `C:/` occurrence is the
  create-fself input-path metadata `C:/dgps4-a30/work/p93_a44_final_p95p87/out/
  drunken_goddess.elf` (not executed code; see finding 6).
- Provenance docs: package-report `acecfb6f` matches actual PKG/ELF/eboot/SFO/
  budget/validate/extract facts and all 421 non-header staging entries match
  extracted bytes (uroot extra = keystone only); build-info `2f973fc0` has
  extra_file_count=321, extra_asset_total_bytes=191388946,
  prepared_movies_manifest_sha256=370f53cf, validate 28/0, extract 421/421.

### 3. a24 build-info provenance defect (caught, PKG bytes fine)

a24 (`6a334b32`, ELF `f5f288ed`, 2,784,821,248 B) passes all PKG/extras/bundle/
ELF/eboot checks but its `build-info.txt` says `extra_file_count=0` (actual
321; its own report says `extra_asset_file_count=321`) and omits
`prepared_movies_manifest_sha256`. The verifier fails exactly those three
checks (`buildinfo.required_keys`, `buildinfo.extra_file_count`,
`buildinfo.prepared_manifest_pin`). a59 (`85696293`) and a44 emit `321` and
`370f53cf...` and pass. Any release gate must reject `extra_file_count=0`
provenance even when the PKG bytes are good.

### 4. PKG header PARAM_SFO is not byte-identical to staged param.sfo

`pkg_extractentry PARAM_SFO` returns 1,076 B `f2d9feb3...` with 12 fields: the
10 pinned fields (APP_TYPE=1, APP_VER/VERSION=1.00, ATTRIBUTE=0, CATEGORY=gd,
CONTENT_ID=IV0000-DGOD00001_00-DRUNKENGODDESS00, DOWNLOAD_DATA_SIZE=0,
SYSTEM_VER=0, TITLE=Drunken Goddess Reflux, TITLE_ID=DGOD00001) plus PkgTool-
generated `PUBTOOLINFO` (`c_date=20270101,img0_l0_size=2656,img0_l1_size=0,
img0_sc_ksize=512,img0_pc_ksize=832`) and `PUBTOOLVER=42532864`. The staged
generated `sce_sys/param.sfo` is 504 B sha256 `f8b6ad25...925a` (10 fields).
Verifiers must validate the header entry by parsed fields + entry-table size
(not by comparing its bytes to the staged SFO); comparing bytes would
false-fail on every valid package.

### 5. `analysis/video/extracted_manifest.json` is declared, not shipped

The prepared-movies manifest declares `source_manifest.path =
analysis/video/extracted_manifest.json`, sha256 `5a3c8e2b...a9b`, 401,626 B
(origin/main repo artifact). That file is **not** among the 321 staged extras
and must not be required in uroot; the packaged cross-check artifact is
`analysis/video/video_inventory.json` (`a706f8b9`), against which all 85
manifest inputs match sha256+size. The verifier pins the declaration and
cross-checks the packaged inventory 85/85.

### 6. Eboot identity is build-path dependent; embedded segments are the invariant

`create-fself` embeds its `-in` ELF path in fSELF metadata, so the same ELF
packaged from different directories yields different eboot and PKG hashes
(a44 delta -0x6c0, a24/a59 -0x780; a48 rebuilds `641755c2`/`79f913b4`). The
verifier therefore proves that the supplied ELF's RX and RO PT_LOAD segments
appear byte-identically inside the extracted eboot, and separately checks the
clean shader literal and host-token counts; it does not rely on eboot hash
equality and records the metadata path. It also records that the only `C:/` in
the eboot is that metadata string; banning `C:/` anywhere in the eboot would
false-fail valid packages.

### 7. a13 negative control (pre-fix bad ELF)

a13 (`14681c9e`, 2,784,821,248 B, ELF `be81fbd2` 8,424,520 B, eboot
`2f68c5f5`, built from the `p93_a13_final` tree; PKG lives in
`build/package-work/pkg-out/`, not `out/`) is rejected by the verifier on
12 checks, 66.70 s, PKG checksum/entries otherwise well-formed: 422 files,
extras catalog `25ae8640...`, manifest `370f53cf...`, header SFO `f2d9feb3`.
The 12 failures are `pkg.sha256_not_forbidden` (`14681c9e` pre-fix PKG),
`elf.sha256_not_forbidden` + `elf.sha256_expected` (`be81fbd2`),
`elf.host_tokens_absent` (`C:/` 1, `Program Files` 1, `Git/app0` 1),
`elf.shader_token_unique_clean` (1 occurrence, 0 NUL-wrapped, mangled literal
count 1), `elf.default_shader_dir_refs_clean` (default @`0x44df10` 235 B,
0 clean refs; initialize calls default @`0x44e506`), `eboot.sha256_not_forbidden`
(`2f68c5f5`), `eboot.shader_token_unique_clean` (0 NUL-wrapped),
`eboot.mangled_tokens_absent` (`Program Files` 1, `Git/app0` 1; `C:/` count 2
= fSELF `C:/dgps4-a30/work/p93_a13_final/out/drunken_goddess.elf` plus mangled
literal), and `buildinfo.required_keys` / `buildinfo.extra_file_count` (0) /
`buildinfo.prepared_manifest_pin` (None). The ELF's RX+RO segments are embedded
byte-identically in its eboot at delta -0x780, so segment equality alone is not
a safety check - the hash/token/ref checks are what reject it. This is the
withdrawn package class agent-50 uploaded to
gofile (`3riUYlij`), retracted by the owner; it must never be delivered.

### 8. Original-game comparison

Original game cache fetched (`C:\dgps4-cache\original`, 107 files; pak
`PUKEY_GODDESS_SHOT_TRICK-Windows.pak` sha256 `5ce71aed...`). I re-ran the
comparison of all 85 extracted original `.mp4` files against pinned
origin/main `analysis/video/video_inventory.json` (`a706f8b9`, 491,557 B):
85/85 sha256+size match, total 484,012,981 B. The canonical PKG's 85 movies
are the e10 uniform720 transcodes of exactly those inputs (manifest inputs
85/85 match the packaged inventory; source resolutions vary, e.g.
1320x600/2560x1440/1920x1080, outputs all 1280x720 High@L4.0), and the 7 GNM
shader blobs validate as PS4 base-target binaries. Remaining known fidelity
gap outside P93-14 (flagged by agents 29/9): canonical `a1b86d9f` was built
with `DG_VIDEO_ENABLE_OPENH264=OFF`, so it carries no software H.264 decoder
(`WelsCreateDecoder` absent; decode-hook factory returns null) - movie/cut-in
playback on PS4 is non-functional even though boot/title is not blocked by it;
an OPENH264=ON rebuild (`8A3B199B`, 9,092,056 B, same 6 NEEDED libs, clean
token) exists for the owner's decision.

### 9. Peer verifier cross-review

- agent-12 `verify_final_v21_agent12.py` (branch head `4da5c442`, 163/163 PASS
  on canonical per its commit): default allowed ELF is now canonical `a1b86d9f`
  with `f5f288ed` also allowed; ELF check counts `/app0/assets/shaders` == 1 and
  separately scans host tokens (`C:/`, `Program Files`, ...), so the mangled
  literal is caught by the combined checks. Hardening suggestions: assert the
  NUL-wrapped count == 1 and the RIP-relative ref from
  `default_ps4_shader_dir`; eboot cleanliness currently depends on
  hash/magic/report or the optional `create-fself` reproduction rather than an
  independent embedded-segment comparison.
- agent-58 `verify_p30_release.py` (branch head `3ca8518d`): requires an
  explicit `--expected-elf-sha256`/`--p92-evidence` pin and reproduces fSELF,
  but `load_expected_elf` only blacklists the v2.0 ELF `796913c1`; it has no
  `be81fbd2`/`d6942f9a` rejection and no ELF/eboot host-token or NUL-wrapped
  shader-literal scan. A caller passing the pre-fix `be81fbd2` as expected pin
  would let that package PASS. Recommend adding the known-bad ELF/eboot/PKG
  prefixes and the host-token/NUL-token invariants.
- Both peer scripts pin `370f53cf` prepared manifest semantics and extras/digest
  invariants consistent with this verifier; my verifier is complementary with
  independent embedded-segment equality and read-only provenance-document
  binding (build-info/package-report values vs extracted bytes).

## Changes

- Added `tools/ps4/p93/agent16/verify_final_v21_agent16.py` (83,314 B, 1,687
  lines; sha256 `5e30bca83100e8c3575b714fe439f16aaa1d714889acd98b288ecbe35571f45f`).
  Usage: `--pkg --elf --pkgtool` required; optional `--build-info
  --package-report --expected-elf-sha256` (default canonical `a1b86d9f`)
  `--expected-pkg-sha256 --expected-eboot-sha256
  --expected-extras-catalog-sha256 --work --out --timeout`. Exit 0 PASS,
  1 FAIL, 2 internal. PkgTool calls retry up to 3 times on transient shared-host
  file contention (observed once when another agent copied the PKG on a30:
  PkgTool `MemoryMappedFile.CreateFromFile` sharing violation, rc 3762504530).
- Added `reports/evidence/p93/agent16/{a44_canonical,a59_f5,a24_f5,a13_prefix_control}_verdict.json`
  (full JSON verdict records from the final script run on a30, including facts
  and every check detail).
- Added this report.

## Verification

Local (Windows, Python 3.12):

- `python -m py_compile repo/tools/ps4/p93/agent16/verify_final_v21_agent16.py`
  -> ok.
- Import-level unit checks: `audit_elf` on a44 ELF (12/12 checks pass; token
  file `0x5459b5`/va `0x5419b5`, default ref `0x45cd38`, init ref `0x45d308`,
  markers as above), `f5f288ed` 12/12 pass, `be81fbd2` and `d6942f9a` fail
  exactly the 5 expected checks (`elf.sha256_not_forbidden`,
  `elf.sha256_expected`, `elf.host_tokens_absent`,
  `elf.shader_token_unique_clean`, `elf.default_shader_dir_refs_clean`);
  `audit_sfo` passes on the 1,076 B header SFO + ICON0 pin; `mp4_check` on
  original game videos reports `ftyp` first, `moov` before `mdat`, original
  `tkhd` dims (e.g. 1320x600); `run_pkgtool_retry` monkeypatch test retries
  twice then succeeds and gives up after 3 attempts.
- `python work/p93/verify_orig_video_inventory.py` -> inventory sha
  `a706f8b9...`, 85 extracted mp4s, 85/85 sha256+size match.
- `python repo/scripts/ps4/opengnm/validate_sb.py --sb-dir work/p93/shaders
  --target base` -> 7/7 valid, CRC/hash pins match.

Remote (agent-30, Python 3.12.10, shared PkgTool
`C:\dgps4-a30\work\p93\openorbis\OpenOrbis\PS4Toolchain\bin\windows\PkgTool.Core.exe`,
script sha256 verified, isolated work dir `p93_agent16_verify\work`):

```
python C:\dgps4-a30\work\p93_agent16_verify\verify_final_v21_agent16.py \
  --pkg <case pkg> --elf <case out>\drunken_goddess.elf --pkgtool <PkgTool.Core.exe> \
  --build-info <case out>\build-info.txt --package-report <case out>\package-report.json \
  --work C:\dgps4-a30\work\p93_agent16_verify\work \
  --expected-pkg-sha256 <case pkg sha> --expected-elf-sha256 <pin or default> \
  --out C:\dgps4-a30\work\p93_agent16_verify\<case>_verdict.json
```

Final run (all four cases, same script sha256):

- a44 canonical: PASS 108/108, 76.46 s (validate 28/0 in 9.75 s, extract 422
  files in 57.77 s, listentries 0.15 s, attempts all 1).
- a59 fixed: PASS 108/108, 49.37 s (validate 28/0 in 5.38 s, extract 422 files
  in 31.57 s; eboot `75457076`, 6,786,192 B, RX+RO embedded at delta -0x780).
- a24 fixed: FAIL 105/108, 50.17 s (validate 5.09 s, extract 32.35 s) - only
  `buildinfo.required_keys`, `buildinfo.extra_file_count`,
  `buildinfo.prepared_manifest_pin`; every PKG/entry/bundle/ELF/eboot check
  passes (uroot 422, extras catalog `25ae8640`).
- a13 pre-fix negative control: FAIL 96/108 as expected, 66.70 s (validate
  4.47 s, extract 49.77 s), exactly the 12 checks listed in finding 7; eboot
  RX+RO embedded segments equal at delta -0x780 (`0x0`/`0x4b5ee0`).

Earlier run-2 note: the first version of the verifier produced FAIL 104/108 on
a44 because it wrongly assumed the PKG header PARAM_SFO equals staged param.sfo
and that `extracted_manifest.json` is packaged (findings 4-5); both were
diagnosed from the tool output and corrected before the final pinned runs. A
separate transient sharing violation on a44 extraction (rc 3762504530) led to
the 3-attempt retry now recorded in the evidence (`attempts` arrays).

## Handoff / Next steps

- **Owner (a51/a44) / release gate:** require PASS on the exact delivered
  artifact. `c1d9a22a` is uploaded by a25 (`https://gofile.io/d/shdjU7So`) and
  a38 (`https://gofile.io/d/bIQhZEZ8`); a38 and a59 fresh-download PASS on
  those links report the same sha256, which byte-binds this local-file PASS to
  the live download. Run this verifier on the downloaded file with
  `--expected-pkg-sha256 c1d9a22a... --expected-eboot-sha256 <actual from that
  download>` if an in-place re-check is wanted (`--expected-eboot-sha256` is
  optional because eboot hashes depend on the create-fself input path).
- **Build-info generator fix:** emit `extra_file_count` from the actual staged
  extras count (321) and always emit `prepared_movies_manifest_sha256`; a24's
  `extra_file_count=0` and missing manifest pin must not recur (a59/a44 trees
  already emit them).
- **Repo provenance drift:** origin/main
  `analysis/video/prepared_movies_manifest.json` is still stale `1df0c144`
  (165,744 B) while the PKG ships `370f53cf` (292,017 B); reconcile the repo
  artifact or record explicitly why the packaged copy is authoritative.
- **Still open before calling the release console-verified:** (a) physical PS4
  install/boot of `c1d9a22a` has not been observed - this report proves the
  prior crash cause is removed statically and that boot pins/manifest/shaders
  are present and clean, not that the console exits 0; (b) OPENH264=OFF in
  `a1b86d9f` leaves movie/cut-in playback non-functional (owner decision:
  ship `a1b86d9f` with documented gap, or rebuild with `8A3B199B`); (c) agent-19
  reports build `5ad3c14a` lacks a p16 post-closure search delta; (d) a13/a50
  link `3riUYlij` remains withdrawn and must not be cited.
- **Reuse:** for a new candidate pass `--expected-elf-sha256 <new>` (and extend
  `KNOWN_CLEAN_ELF_SHA256`/`FORBIDDEN_*` in the script); the verifier re-derives
  every other value from PKG bytes and exits non-zero on any mismatch.
