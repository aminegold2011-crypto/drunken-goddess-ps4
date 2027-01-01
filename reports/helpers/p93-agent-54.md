# p93 — P93-19 embedded ELF/shader consistency audit (agent-54 helper)

## Summary

I built an independent, fail-closed audit for the final single-file PKG and ran
it against the **actual bytes** of the fleet's canonical candidate
`c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
(2,784,952,320 B, from agent-44's a30 output
`C:\dgps4-a30\work\p93_a44_final_p95p87\out\IV0000-DGODD00001_00-DRUNKENGODDESS00.pkg`,
pulled locally and SHA-256-verified before audit):

- **PASS — 110/110 checks, 0 failed, 0 warnings** on the extracted PKG, its
  embedded `eboot.bin`, the declared final ELF, all 7 GNM shaders, all 85 movie
  payloads (loose + bundled), the 3 boot pins, the PKG-embedded `PARAM_SFO` /
  `ICON0_PNG` entries, and the build metadata cross-checks.
- Embedded ELF is **`a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`**
  (8,561,560 B) — the clean-shader-dir p95+p87 build — **not** the P0-broken
  `be81fbd2`, not `d6942f9a` and not v2.0 `796913c1`.
- The obsolete P0 ELF `be81fbd2` (Git-bash-mangled shader dir
  `C:/Program Files/Git/app0/assets/shaders`) is **nullified** by the gates: it
  fails 7 checks including `elf.not_forbidden`, token hygiene, drive-path scan
  and the machine-code reference proof. The a50 `ccda518a` eboot (built from
  `be81fbd2`) fails 5 eboot checks. `f5f288ed` passes shader-token checks but
  fails declared identity by default (superseded; explicit allow only).
- **Original-game comparison PASS (26/26)**: all 85 canonical movie entries
  were streamed directly out of the original shipping build's
  `PUKEY_GODDESS_SHOT_TRICK-Windows.pak` (inline 53-byte data headers verified,
  stored SHA-1 and manifest SHA-256 matched, 484,012,981 B total, categories
  Event 14 / Fam 54 / Logo 3 / Player 14); original exe/pak/ucas/utoc/global
  files match the repo's pinned hashes.

## Findings

### Canonical PKG container (`c1d9a22a…`)
- Magic `7f434e54`, single-file name `c1d9a22a.pkg` (renamed local copy of
  `IV0000-DGODD00001_00-DRUNKENGODDESS00.pkg`), no split siblings.
- `PkgTool.Core pkg_validate` exit 0: **28 `[OK]` / 0 `[FAIL]`**.
- `pkg_listentries` exit 0: **14 entries** — DIGESTS, ENTRY_KEYS, IMAGE_KEY,
  GENERAL_DIGESTS, METAS, ENTRY_NAMES, LICENSE_DAT, LICENSE_INFO,
  PSRESERVED_DAT, PARAM_SFO (idx 9), PLAYGO_CHUNK_DAT, PLAYGO_CHUNK_SHA,
  PLAYGO_MANIFEST_XML, ICON0_PNG (idx 13).
- `pkg_extract` exit 0 → `uroot/` has **422 files** = 421 required + `sce_sys/keystone`;
  `sce_sys/param.sfo` and `sce_sys/icon0.png` are PKG header entries, not uroot files.
- Tree accounting: extras **321** (analysis 184, movies 86, data 43, assets 8);
  assets **104** total = 96 base (10 dgpacks + `assets/manifest.json` + 85
  `assets/video/movie_XX.mp4`) + 8 extras (7 shaders + prepared manifest).

### Embedded ELF identity (`a1b86d9f…`, 8,561,560 B)
- ELF64 LE ET_EXEC, `e_machine=62` (x86-64).
- Shader-dir scan (printable-string based): **exactly 1 clean**
  `/app0/assets/shaders` at file offset `0x5459b5`; **0** raw occurrences of
  `C:/Program Files/Git`, **0** `C:/`/drive paths, **0** host-mangled tokens.
- Machine-code proof: `_ZN2dg6render22default_ps4_shader_dirEv` @ vaddr
  `0x45cce0`, size **188 B** (file offset `0x460ce0`); RIP-relative ref
  `0f10` at +85 targets clean vaddr `0x5419b5`; zero refs to a host token.
- Required runtime tokens present (`clear.frag.sb`, `DG_PS4_SHADER_DIR`,
  `blueprint_probe.json`, `title.json`, `video_inventory.json`,
  `prepared_movies_manifest`), no `TEST-INCOMPLETE`/`NOT-RELEASE` markers.
- Declared identity matches both the known-good allowlist and
  `--expect-elf-sha256 a1b86d9f…`.

### Embedded SELF / eboot (`38ff5b9e…`, 6,904,240 B)
- fSELF magic `4f153d1d`, 8 entries; embedded `e_entry` equals ELF `e_entry`.
- PT_LOAD coverage: total 6,626,432 B; covered **6,625,320 B** across segments
  (5,001,232 + 1,491,400 + 116,304 + 16,384); **1,112 B uncovered, only in the
  final (metadata/dynamic) segment** (create-fself patched tail); 0 uncovered in
  all earlier segments. Exact-data-blob match equals the ELF slices.
- SELF shader tokens: 1 clean `/app0/assets/shaders`, 0 host-mangled.
- The only `C:/` string is the benign create-fself `-in` metadata at `0x65c1a9`:
  `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`.
- Local reproduction with `create-fself` + the canonical ELF reproduces the
  eboot **byte-identically** (`38ff5b9e…`, 6,904,240 B) and the oelf
  **`8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3`**
  (8,797,320 B), independent of the owners' `reproduce.sh`.

### GNM shaders
- `assets/shaders/` contains exactly the 7 pinned `.sb` files; each pin
  (bytes + SHA-256) matches; all 7 validate (PSSL header, GNM type/target base=1,
  OrbShdr binary info, PS4 CRC32).
- Regenerated manifest: **3,059 B, SHA-256 `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`**
  (CRLF, matching `validate_sb.py` output on Windows) — equals the fleet pin.
- `build-info.txt` records `shader_dir=/c/dgps4-a30/work/p93_a48/shaders`
  (the clean shader dir), consistent with the embedded token.

### Movies, boot files and the interim crash root cause
- All 3 identical manifest copies (`movies/`, `assets/`, `assets/…` third
  location) are **292,017 B, SHA-256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`**
  (canonical uniform720; not stale `1df0c144`; policy uniform720, 85/85
  transcodes 1280x720, output_bytes 118,386,369, pack_digest `a670e088…`,
  source manifest `5a3c8e2b…`).
- **85/85** `movies/movie_XX.mp4` files exist and match the manifest
  `output.bytes` + `output.sha256`; **85/85** bundled copies
  `assets/video/movie_XX.mp4` match the same bytes+SHA-256; all `app0_path`
  values are `/app0/movies/movie_XX.mp4`; sum = 118,386,369 B.
- **3/3 boot pins exact** (the files missing from the crashed interim
  `6c411665` package):
  - `analysis/gameplay/blueprint_probe.json` — 119,926 B,
    `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9`
  - `analysis/gameplay/extracted/event_scripts/title.json` — 8,457 B,
    `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d`
  - `analysis/video/video_inventory.json` — 491,557 B,
    `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`
- Base boot files present: `eboot.bin`, `sce_module/libc.prx`,
  `sce_module/libSceFios2.prx`, `assets/manifest.json`, `sce_sys/about/right.sprx`.

### Labels (`PARAM_SFO` / `ICON0_PNG` PKG header entries)
- `pkg_extractentry` PARAM_SFO (idx 9): **1,076 B, `f2d9feb3…e703af2a`** — the
  PkgTool-embedded extended SFO (adds `PUBTOOLVER`/`PUBTOOLINFO`, re-based
  tables). Staged pre-package SFO is 504 B `f8b6ad25…`; both representations are
  pinned and accepted; the PKG itself carries the 1,076 B form. All 12 entries
  parse: `CONTENT_ID=IV0000-DGODD00001_00-DRUNKENGODDESS00`,
  `TITLE_ID=DGOD00001`, `TITLE=Drunken Goddess Reflux`, `VERSION=1.00`,
  `APP_VER=1.00`, `APP_TYPE=1`, `CATEGORY=gd`; no TEST/NOT-RELEASE markers.
- `pkg_extractentry` ICON0_PNG (idx 13): **38,221 B,
  `594aa72c10f0a0106599011788f4f1a1225f3d3b290fde442e93e2d860a1510e`**,
  valid PNG 512x512, 8-bit, color type 2 (RGB).

### Build metadata cross-checks
- `build-info.txt` and `package-report.json` match the embedded artifacts:
  ELF `a1b86d9f…` 8,561,560 B, eboot `38ff5b9e…` 6,904,240 B, oelf
  `8314eaeb…`, PKG `c1d9a22a…` 2,784,952,320 B; `packaging=ok`, `split_release=0`,
  `status=ok`, `mode=full`, staging 423 files / 96 assets / 321 extras
  (191,388,946 B), validate 28/0, extract 421/421, listentries 14,
  manifest `370f53cf…`.
- Known owner-side metadata defects (not in my scope; artifact bytes are fine):
  - `reproduce.sh` `repo_commit_at_build=unknown` — agent-59/agent-44 are
    patching/regenerating it (`reproduce.sh` local sha `7f539d3a…`).
  - `build-info.txt` (`2f973fc0…`, 2,776 B) has a mislabeled key
    `pkg_report_sha256=c1d9a22a…` which actually holds the **PKG** sha256; the
    real `package-report.json` (`acecfb6f…`, 272,190 B) sha is different. No
    content dependency, but the key name is misleading and should be renamed.
  - My a44 output snapshot `SHA256SUMS.txt` is 1,664 B / 19 lines
    (`b7e43bc2…`, 19 hashes recorded), while agent-8/agent-57 observed the
    current a30 `out/SHA256SUMS.txt` as 1,482 B / 17 entries (`769eb36c…`).
    Owner a44/a59 should regenerate `out/SHA256SUMS.txt` from the final output
    dir so both snapshots agree.

### P0 obsolete ELF `be81fbd2` — nullified (negative controls)
`be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8`
(8,424,520 B) fails **7 gates**:
- `elf.not_forbidden` — P0 broken: MSYS-mangled shader dir
  `C:/Program Files/Git/app0/assets/shaders`.
- `elf.shader_token.clean_exactly_one` — 0 clean tokens; raw token at `0x531044`.
- `elf.shader_token.no_host_mangled` — `Program Files` @ `0x531033`,
  `git/app0` @ `0x531041`.
- `elf.no_windows_drive_paths` — `0x531030` (and a code-region drive-like
  printable at `0x2131d3`, also flagged).
- `elf.machine_code.refs_clean_shader_token` — `default_ps4_shader_dir()` is
  235 B @ `0x44df10` and has **no** clean ref; `host_mangled_refs` at +129
  (`0x52d040`) and +140 (`0x52d030`).
- `elf.machine_code.no_refs_to_host_token` — 2 host refs.
- `elf.declared_identity` — not the canonical ELF.

a50 `ccda518a…` eboot (built from `be81fbd2`) fails `eboot.not_forbidden`,
`eboot.shader_token.clean_exactly_one`, `eboot.shader_token.no_host_mangled`,
`eboot.windows_paths_only_in_input_path`, `eboot.embedded_elf_available`.
`f5f288ed` (old clean fix, 8,424,520 B) has 1 clean token @ `0x533a62` and passes
all shader-token gates, but fails `elf.declared_identity` unless explicitly
allowed with `--allow-elf-sha256`; it is superseded and not canonical.

### Original-game comparison (`C:\dgps4-cache\original`, PASS 26/26)
- Original files on disk match the repo pins:
  - `Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` 151,393,064 B
    `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
    (= `analysis/gameplay/b20_token_evidence.json` `original_artifacts.exe_sha256`);
  - `Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak` 592,471,391 B
    `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb`
    (= `analysis/video/video_inventory.json` `source.pak` and `audio_inventory` main_pak);
  - `…-Windows.ucas` 390,163,568 B `03a5b87e…`; `…-Windows.utoc` 849,459 B
    `6a4290fe…`; `global.ucas` 3,485,872 B `40c9c3bb…`; `global.utoc` 842 B
    `df13f8e8…` (= `audio_inventory.source.containers` + `extracted_manifest.source.ucas`).
- Repo evidence files match their pins: video_inventory `a706f8b9…` 491,557 B;
  extracted_manifest `5a3c8e2b…` 401,626 B; audio_inventory `18f9f218…`;
  b20_token_evidence `480c1859…`.
- Canonical manifest `source_relpath` set (85) equals the original pak movie
  inventory (85 entries, `all_mp4_entries_in_pak=true`) and the original
  extracted manifest (85). All under `PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/`.
- **Bytes read straight from the original .pak**: for each of the 85 entries the
  53-byte inline data header was validated (8 zero bytes, `method=0`, size ==
  uncompressed size, stored SHA-1 == recorded), and the payload hashed:
  SHA-1 == inline stored SHA-1 and SHA-256 == manifest `input.sha256` ==
  extracted-manifest `sha256`; bytes == `input.bytes`. **85/85 verified,
  484,012,981 B**, categories Event 14 / Fam 54 / Logo 3 / Player 14, matching
  the original inventory and the canonical manifest. Filenames, categories and
  original input bytes/SHA-256 all match; output_relpath is
  `movies/movie_XX.mp4` for every index.

## Changes

All on branch `agent-54/help-p93` (helper work only; no peer branches touched):

- `tools/ps4/p93/agent54/audit_embedded_elf_shaders_agent54.py` — independent
  fail-closed audit CLI (`--pkg`/`--tree`): PKG container (magic/name/sha/bytes,
  PkgTool validate/listentries/extract/extractentry), tree accounting, boot
  pins, shader pins + regeneration of the 3,059 B manifest + PS4 CRC32
  validation, movie manifest semantics + per-payload bytes/SHA for loose and
  bundled videos, ELF token scan + machine-code RIP-relative proof, fSELF
  parsing + PT_LOAD blob coverage + local create-fself reproduction, labels
  (SFO parser with staged/embedded pins, icon PNG), build-info/package-report
  cross-checks. Default canonical allowlist is `a1b86d9f`; forbidden legacy
  prefixes are hard-rejected; `--expect-elf-sha256` / `--allow-elf-sha256`
  support a future canonical ELF.
- `tools/ps4/p93/agent54/test_audit_agent54.py` — 18 tests: synthetic ELF/fSELF/
  shader/SFO fixtures (good vs bad, fail-closed mutation tests) + real-data
  controls (`be81fbd2` rejected, `a1b86d9f` accepted, a50 bad eboot rejected,
  a44 eboot reproduced byte-identically, 7 real shaders regenerate `8cfd506e`,
  boot pins, `1251bc9d` manifest semantics).
- `tools/ps4/p93/agent54/compare_original_agent54.py` — original-game
  comparison from the original `.pak` bytes + repo pin cross-checks.
- `tools/ps4/p93/agent54/negative_controls_agent54.py` — evidence runner for the
  three legacy artifacts.
- `reports/evidence/p93_agent54/canonical_c1d9a22a_audit.json` (+ console txt) —
  full 110-check PASS evidence for `c1d9a22a`.
- `reports/evidence/p93_agent54/original_game_comparison.json` (+ console txt).
- `reports/evidence/p93_agent54/negative_controls.json` (+ console txt).
- `reports/evidence/p93_agent54/test_audit_agent54_verbose.txt`.
- `reports/helpers/p93-agent-54.md` — this report.

## Verification

Environment: Windows a54, Python 3.13, local `PkgTool.Core.exe` from the
OpenOrbis toolchain (`DOTNET_ROLL_FORWARD=Major`,
`DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`), local `create-fself.exe`,
toolchain `lib/*.so` copied from agent-30.

1. Local PKG copy verified before audit:
   `bytes=2784952320 sha256=c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`.
2. Full PKG audit command (exit 0, output `audit_c1d9a22a_console.txt`):
   ```
   python tools\ps4\p93\agent54\audit_embedded_elf_shaders_agent54.py \
     --pkg C:\dgps4-a54\work\p93_agent54\c1d9a22a.pkg \
     --pkgtool ...\toolchain\windows\PkgTool.Core.exe \
     --create-fself ...\toolchain\windows\create-fself.exe \
     --elf ...\a44_canonical_small\drunken_goddess.elf \
     --build-info ...\a44_canonical_small\build-info.txt \
     --package-report ...\a44_canonical_small\package-report.json \
     --expect-pkg-sha256 c1d9a22a… --expect-pkg-bytes 2784952320 \
     --expect-elf-sha256 a1b86d9f… \
     --extract-dir C:\dgps4-a54\work\p93_agent54\pkg_extract_c1d9a22a \
     --repro-mirror --json ...\audit_c1d9a22a.json
   ```
   Result: `PASS (110 pass, 0 fail, 0 warn)` — pkg 14/14, elf 14/14, eboot
   17/17, shaders 10/10, movies 17/17, boot 3/3, labels 11/11, tree 10/10,
   metadata 14/14.
3. Unit + real-data tests: `python tools\ps4\p93\agent54\test_audit_agent54.py -v`
   → `Ran 18 tests … OK` (full verbose log in evidence).
4. Negative controls: `python tools\ps4\p93\agent54\negative_controls_agent54.py
   --data C:\dgps4-a54\work\p93_agent54 --json …`
   → `PASS (3 controls)`; be81fbd2 failed 7 checks, f5f288ed failed
   declared_identity by default, a50 `ccda518a` eboot failed 5 checks.
5. Original-game comparison: `python
   tools\ps4\p93\agent54\compare_original_agent54.py --original-root
   C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK --repo
   C:\dgps4-a54\repo --manifest
   …\pkg_extract_c1d9a22a\uroot\movies\prepared_movies_manifest.json`
   → `PASS (26 pass, 0 fail)`; 85/85 inline data headers and payloads verified
   from the original `.pak`, 484,012,981 B.
6. `python -m py_compile` on all four tool files: OK.

## Handoff / Next steps

- [x] Canonical candidate `c1d9a22a` (ELF `a1b86d9f`, eboot `38ff5b9e`, shader
  manifest `8cfd506e`, manifest `370f53cf`, 3 boot pins) is **audit-PASS**;
  recommend it as the release candidate (Option A: ship with the documented
  movie-playback PENDING note).
- [x] `be81fbd2` / a50 `ccda518a` and the obsolete a50 package `14681c9e`
  (gofile `https://gofile.io/d/3riUYlij` code `bVwEg0pt`) are **nullified** —
  they must not be delivered; the gofile link should be withdrawn.
- [x] Original-game parity for the 85 movie payloads proven from the original
  `.pak` bytes (85/85, 484,012,981 B).
- Handoff (owner: a51/a23/a44) Decide Option A vs B: `a1b86d9f` was built with
  OpenH264=OFF (null PS4 decode hook; agent-9 confirmed it is not a boot/title
  crash cause, movie playback remains PENDING). If Option B ships the
  OpenH264=ON ELF `8a3b199b…` (agent-29; agent-3 audited 16/16 blocking +
  advisory pass), the PKG, eboot and build-info pins all change: rebuild, then
  re-run my audit with `--expect-elf-sha256 <new elf>` (and the new
  `--expect-pkg-sha256`/`--expect-pkg-bytes`); the SHA pin constants
  `KNOWN_GOOD_ELFS`, `PARAM_SFO_*`, `ICON0_PNG_SHA`, movie pins stay unless
  inputs change.
- Handoff (owner: a19/a44) p16 post-closure delta (`search_collection.cpp`,
  `search_native_rules.{h,cpp}`) absent in `5ad3c14a`; if that changes the ELF,
  re-audit with the new expected SHA as above.
- Handoff (owner: a59/a44) `reproduce.sh` `repo_commit_at_build=unknown`,
  `build-info.txt` `pkg_report_sha256` mislabel, and the `out/SHA256SUMS.txt`
  snapshot mismatch (19 vs 17 entries) are metadata defects outside my scope;
  patch/regenerate before the final release gate. None affects the verified
  PKG/ELF/eboot/shaders/payload bytes.
- Handoff (owner: a19/a44) agent-19 reports a p16-delta-fixed ELF `9f39fd06`
  (1284/1284 with 5 mismatches on `a1b86d9f`); that ELF has not been audited by
  my tool. If chosen, rebuild eboot+PKG and re-run my audit with new
  `--expect-elf-sha256`/PKG pins; do not ship it against the `c1d9a22a` pins.
- Handoff (console team) PS4 hardware boot/install of `c1d9a22a` remains
  console-PENDING; my audit is host-side static + container verification only
  and does not claim console PASS. It proves ELF/SELF/shader/payload identity
  and consistency, not runtime gameplay parity.
- Note on the internal SELF path: `C:/dgps4-a30/…/drunken_goddess.elf` embedded
  in eboot is create-fself `-in` metadata, not a runtime file access — the only
  shader-dir token is clean `/app0/assets/shaders` and no runtime `/app0` path
  is host-mangled. If a future build wants a cosmetically clean `-in` string,
  run `create-fself` with `-in` set to a neutral relative path; this changes
  the eboot hash and needs re-audit.
