# par02 — Original-vs-port parity: ELF/recompile integrity & original logic recovery (agent-54, row P02-D)

## Summary

Row **P02-D**: *"extract the candidate PKG and verify embedded ELF + 7 shader blobs
(8cfd506e / current) match declared source pins; negative control must reject stale
ELF/shaders."*

**Verdict: PASS** for the P02-D host-side verification on the canonical single-file
candidate PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` (2,784,952,320 B, sha256
`c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`):

- Extracted fresh; canonical audit **PASS 110 / 0 fail / 0 warn** (`pkg` 14, `tree` 10,
  `boot` 3, `movies` 17, `shaders` 10, `elf` 14, `eboot` 17, `labels` 11, `metadata` 14).
- Embedded ELF sha256 `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
  (8,561,560 B) and embedded `eboot.bin` sha256
  `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` (6,904,240 B) match
  the declared source pin `5ad3c14af19980e608cbaf7f840f82773c52d967` / final delivery metadata;
  `create-fself` reproduction of the SELF is byte-identical (`38ff5b9e…`).
- All **7 GNM `.sb` shader blobs** match the manifest pins, and regenerating the manifest
  from the PKG blobs yields the exact 3,059-byte CRLF manifest sha256
  `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2` (7 entries), JSON-identical
  to the stored manifest at the source pin (git blob LF sha256 `456d857f…`, CRLF-normalized
  `8cfd506e…`).
- Negative controls reject stale/tampered ELF and shader inputs: tree-level **9/9**
  controls OK (pristine 93/0 positive control + 8 rejected controls) and rebuilt-PKG
  **3/3** controls OK (each rebuilt fake PKG still validates 28/0, rejection comes from the
  ELF/shader/identity gates).
- Original-game comparison: 85/85 original movie payloads (484,012,981 B) verified from the
  original `.pak` (26/0), and all 5 original Windows PCD3D_SM5 shader files (2,138,233 B:
  3 Oodle `.pak` files + 2 raw `.ucas` files) verified from original bytes (44/0). The port's
  7 GNM PSBC/PSSL0.4 blobs (2,052 B) are disjoint from the original Windows shader data
  (SHA-256 intersection empty); they are not byte-comparable (different GPU ISA/renderer).

**Not claimed / open items:**

- **Console-PENDING:** PS4 GNM shader execution and rendered-output parity vs the original
  Windows game are not verified (no PS4 hardware on this host). The package remains a fake
  homebrew PKG, not hardware-verified.
- **6 stale evidence/doc mismatches** were found in the source pin / repo and are recorded in
  the mismatch ledger below (`docs/ps4/shaders.md`, legacy-5 scripts/README,
  `reports/evidence/p92/SHA256SUMS.txt`, stale `reports/evidence/p93/final_elf_build_info.json`,
  old split `reports/evidence/p93/release_metadata/*`, and source commit not on `origin/main`).
  They do **not** change the bytes of the canonical PKG, which agrees with its declared pins,
  but the stale in-repo artifacts should be refreshed by their owners.
- No GLSL → SPIR-V → PSBC recompile was run here: no `opengnm-psbc` / `glslangValidator`
  binary exists on this host (`Get-ChildItem work -Recurse -Include '*psbc*.exe','glslangValidator*'`
  returned nothing). The verification instead checks declared source pins ↔ stored manifest ↔
  extracted `.sb` blobs ↔ regenerated manifest.

## Canonical candidate audited

| Item | Value |
|---|---|
| Candidate PKG | `work\p95_agent54\gofile_dl\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` |
| PKG bytes / sha256 | 2,784,952,320 B / `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` |
| Fresh extraction | `work\par02_agent54\extract_c1d9a22a\uroot` (422 files) + `__entry_param.sfo` (1,076 B) + `__entry_icon0.png` (38,221 B, sha256 `594aa72c…a1510e`) |
| Packaged ELF | 8,561,560 B / `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` |
| Embedded `eboot.bin` | 6,904,240 B / `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` (SELF reproduced byte-identical by `create-fself`; reproduced oelf `8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3`, 8,797,320 B) |
| Embedded input path in SELF | `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf` |
| Shader token checks | ELF clean token at `0x5459b5`, 0 host-mangled, symbol `_ZN2dg6render22default_ps4_shader_dirEv`; eboot clean token at `0x5452f5`, no host-mangled token |
| 7 shader blobs | `clear.frag.sb` 240 B `be391a2b…`; `dg_2d.frag.sb` 340 B `411de9fa…`; `dg_2d.vert.sb` 228 B `7a93aa8f…`; `dg_scene3d.frag.sb` 384 B `3bde9545…`; `dg_scene3d.vert.sb` 308 B `78423400…`; `tri_static.frag.sb` 248 B `a85b5ac8…`; `tri_static.vert.sb` 304 B `dbc2c7f4…` |
| Regenerated shader manifest | 3,059 B (CRLF), sha256 `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`, 7 entries, PSSL 0.4 / GNM target base (GFX7 = 1) |
| PKG metadata | `pkg_validate` 28/0; `pkg_listentries` 14 entries; `param.sfo` CONTENT_ID `IV0000-DGOD00001_00-DRUNKENGODDESS00`, title `Drunken Goddess Reflux` v1.00; `icon0.png` 512x512 RGB |
| Movies in PKG | 3 identical `prepared_movies_manifest.json` copies sha256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`; 85/85 payloads verified (118,386,369 B) |
| Tree | 3/3 boot files, 321 extras, `keystone` 96 B (not in staging), `about/right.sprx` 102,864 B, `libc.prx` 52,800 B, `libSceFios2.prx` 52,816 B |

Evidence: `reports/evidence/par02/agent54/p02d_canonical_pkg_audit.json`.

## Findings

- **Canonical PKG identity:** `c1d9a22a…` / 2,784,952,320 B; fresh `pkg_validate` 28/0,
  14 listed entries; extracted `uroot` 422 files exactly the expected tree.
- **Embedded ELF/SELF:** ELF `a1b86d9f…` (8,561,560 B) matches the declared source pin and
  final delivery metadata; embedded `eboot.bin` `38ff5b9e…` is a clean PS4 SELF (no
  host-mangled `/app0` path) and `create-fself` reproduces it byte-identically; embedded
  input path is the canonical `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`.
- **7 shader blobs:** all 7 present, PSSL 0.4, base GFX7, stage types correct, exact pin
  sha256; manifest regenerated from PKG bytes is the exact 3,059 B CRLF manifest
  `8cfd506e…` (7 entries), JSON-identical to the stored manifest at `5ad3c14a`
  (git blob LF `456d857f…`).
- **Source pins:** source commit `5ad3c14a…` carries the 11 GLSL sources (7 GNM + 4 RADV);
  `gnm_prepare.sh` and `compile_shaders.py` list all 7 `.sb`; C++ loaders reference exactly
  the 7 names (`gnm_scene3d_ps4.cpp` 5 + `gnm_backend.cpp` 3, 11 `load_stage` sites).
- **Stale artifacts found:** 6 mismatch-ledger entries (docs/shaders.md and legacy-5
  script/README text, p92 SHA256SUMS missing 2 `.sb` lines, p93 ELF info `be81fbd2…`, p93
  release_metadata split package `50899a05…`, source commit not on `origin/main`).
- **Negative controls:** tree 9/9 and rebuilt-PKG 3/3 reject stale ELF (be81fbd2, f5f288ed),
  stale/mangled eboot SELF (a50, a24), legacy 5-shader set, missing `dg_scene3d.frag.sb`,
  tampered `clear.frag.sb` byte and stale action movie manifest, while valid PKG container
  checks stay 28/0 and unrelated gates stay green.
- **Original game:** all 5 original PCD3D_SM5 shader files recovered/verified from original
  `.pak`/`.ucas` bytes (2,138,233 B); 85/85 movies verified from original `.pak`
  (484,012,981 B); port shaders are real GNM PSBC blobs disjoint from the Windows shader
  data and not byte-comparable; console rendering parity remains PENDING.

## Source-pin verification (53 pass / 0 fail; 6 mismatches)

Script `tools/ps4/par02/agent54/source_pin_verify_agent54.py`, evidence
`reports/evidence/par02/agent54/p02d_source_pin_verification.json`. Groups:
commit 2/2, glsl_source 12/12, manifest_pin 7/7, blobs 17/17, runtime_refs 6/6,
final_delivery 9/9.

**Declared source commit** `5ad3c14af19980e608cbaf7f840f82773c52d967` resolves; it is an
ancestor of `origin/agent-2/p95` and `origin/agent-30/help-p95` but **not** of
`origin/main` (`eb38eb2d671d5b76367386ca4295f88bed61cb78`).

**GLSL sources at the pin** (`src/render/ps4/shaders/`): 11 files = 7 GNM
(`clear.frag` 430 B `21318695…`, `dg_2d.vert` 1,092 B `fe2a40fd…`, `dg_2d.frag` 615 B
`79e1135d…`, `tri_static.vert` 712 B `540a38e5…`, `tri_static.frag` 262 B `8f9c2464…`,
`dg_scene3d.vert` 2,478 B `7c6532a6…`, `dg_scene3d.frag` 1,496 B `92c9523e…`) + 4 non-GNM
RADV sources (`triangle.vert/frag`, `ui.vert/frag`). All start `#version 450`; all sizes and
sha256 match pins.

**Manifest / build info pins at the pin commit:**

- `reports/evidence/p92-agent54/final/shader-manifest.json` (stored git blob 2,954 B LF
  sha256 `456d857f…`): CRLF-normalized 3,059 B sha256 `8cfd506e…`; 7 entries
  `clear.frag.sb`, `dg_2d.frag.sb`, `dg_2d.vert.sb`, `dg_scene3d.frag.sb`,
  `dg_scene3d.vert.sb`, `tri_static.frag.sb`, `tri_static.vert.sb`; target `base`,
  `gnm_target_mode` 1; JSON-identical to the regenerated manifest from PKG blobs.
- `reports/evidence/p92/build-info.txt`: `shader_manifest_sha256=8cfd506e…`,
  `shader_sb_count=7`, `shaders_console_path=/app0/assets/shaders`,
  `psbc_sha256=24ff398d…` (opengnm-psbc build pinned in `psbc-build-info.txt`).
- `reports/evidence/p92/SHA256SUMS.txt`: manifest line `8cfd506e…`; only 5 `.sb` lines (see
  mismatch ledger).
- `reports/evidence/p92-agent54/final/delivery.json`: build_info pins `8cfd506e…`, count 7.
- `reports/evidence/p93/final_elf_build_info.json`: `shaders.count=7`,
  `shaders.manifest_sha256=8cfd506e…`, files = the same 7 (ELF field is stale `be81fbd2…`,
  see mismatch ledger).

**Extracted PKG blobs vs stored manifest:** 7/7 exact file set; each blob validates as PSBC
PSSL 0.4 with stage-matching `gnm_type` (1 vertex, 2 pixel), `gnm_target=1` (base GFX7), and
all 12 stored manifest fields equal the parsed values; regenerated manifest is 3,059 B CRLF
sha256 `8cfd506e…`, 7 entries, JSON-equal to stored manifest, LF-normalized sha256
`456d857f…`.

**Runtime references at the pin** (code that consumes the 7 `.sb` names):

- `src/render/ps4/gnm_scene3d_ps4.cpp`: `clear.frag.sb`, `dg_2d.vert.sb`, `dg_2d.frag.sb`,
  `dg_scene3d.vert.sb`, `dg_scene3d.frag.sb` (5).
- `src/render/ps4/gnm_backend.cpp`: `clear.frag.sb`, `tri_static.vert.sb`,
  `tri_static.frag.sb` (3).
- Across `src/render/ps4/*` there are 11 `load_stage(... ".sb")` sites; the C++ string-literal
  set is exactly the 7 shader names.
- `src/render/ps4/scripts/compile_shaders.py` GNM list = exactly 7.
- `scripts/ps4/ci/gnm_prepare.sh` `GNM_SHADER_SET` = exactly 7
  (`clear.frag.sb dg_2d.vert.sb dg_2d.frag.sb tri_static.vert.sb tri_static.frag.sb
  dg_scene3d.vert.sb dg_scene3d.frag.sb`).
- `scripts/ps4/opengnm/validate_sb.py`: explicit `REQUIRED_SHADERS` is the legacy 5;
  `dg_scene3d.*.sb` are validated only when present via `STAGE_BY_SUFFIX` (stale script,
  recorded below).

**Final delivery metadata** (`work\p95_agent54\release_assets`, not committed):
`final_delivery.json` pins source_commit `5ad3c14a…`, PKG `c1d9a22a…` / 2,784,952,320 B,
embedded ELF `a1b86d9f…` / 8,561,560 B, eboot `38ff5b9e…`, oelf `8314eaeb…`, shader manifest
`8cfd506e…`, movie manifest `370f53cf…`, package-report file sha256 `acecfb6f…`,
release_tag `ps4-fake-pkg-v2.1`, single_file true, split_release 0. `build-info.txt` (sha256
`2f973fc0…`) and `package-report.json` (sha256 `acecfb6f…`, status `ok`, mode `full`, staging
423 files / 96 assets / 321 extras / 191,388,946 extra bytes, `pkg_validate` 28/0,
listentries 14) agree with the bytes on disk. Note: `build-info.txt` field
`pkg_report_sha256=c1d9a22a…` equals the package sha256 by design
(`scripts/ps4/ci/build-ps4-full-package.sh`, `verify_p30_release.py:643-646`); the actual
package-report file hash is `final_delivery.json:package_report_sha256=acecfb6f…` — naming
quirk, not a data mismatch.

## Negative controls

### Tree-level — `p02d_negative_controls_tree.json` (PASS 9/9 controls)

Driven by `tools/ps4/par02/agent54/negative_controls_par02.py` on NTFS-hardlinked copies of
the extracted `uroot` (unlink+write for each mutation); no PKG rebuild.

| Control | Audit pass/fail | Rejected gates (failing check names) |
|---|---|---|
| `pristine_extract` (positive control) | 93 / 0 | none |
| `stale_candidate_elf_be81fbd2` | 81 / 12 | `elf.not_forbidden`, `elf.declared_identity`, `elf.shader_token.clean_exactly_one`, `elf.shader_token.no_host_mangled`, `elf.no_windows_drive_paths`, `elf.machine_code.refs_clean_shader_token`, `elf.machine_code.no_refs_to_host_token`, `eboot.embedded_elf.main_blobs_exact`, `eboot.embedded_elf.all_pt_load_covered`, `eboot.embedded_elf.entry_matches`, `metadata.build_info.elf_sha_matches_embedded`, `metadata.report.elf_sha_matches_embedded` |
| `stale_candidate_elf_f5f288ed` | 87 / 6 | `elf.declared_identity` + embeds + metadata (clean-token gates still pass) |
| `stale_embedded_eboot_a50_mangled` | 84 / 9 | `eboot.not_forbidden`, clean/host-mangled token gates, windows-path scope, embedded ELF exact/PT_LOAD/entry, metadata/report eboot sha |
| `stale_embedded_eboot_a24_clean_old_elf` | 88 / 5 | embedded ELF exact/PT_LOAD/entry, metadata/report eboot sha (clean token gates pass) |
| `legacy_5_shader_set` (delete `dg_scene3d.*.sb`) | 82 / 9 | `shaders.exact_set`, `shaders.validate_sb_7_of_7` (5/7), `shaders.manifest_sha_8cfd506e` (2,205 B `604c4ca8…`), tree counts/buckets |
| `missing_shader_dg_scene3d_frag` | 83 / 9 | same shader/tree gates (manifest 2,632 B `f8d0e2e2…`) |
| `tampered_shader_clear_frag_byte` | 91 / 2 | `shaders.pin.clear.frag.sb` (new sha `39dc4708…`), `shaders.manifest_sha_8cfd506e` (`3eec98b8…`) |
| `stale_action_movie_manifest_1df0c144` | 81 / 12 | movie manifest/payload policy gates (`action`, 376,766,973 B, 66/85 verified) + metadata manifest mismatch |

### PKG-level — `p02d_negative_controls_pkg.json` (PASS 3/3 controls)

Driven by `tools/ps4/par02/agent54/negative_controls_pkg_par02.py`: each control builds a
**real fake PKG** (2.78 GB) from a 423-file staging tree (421 files hardlinked from the
extracted canonical `uroot` minus `sce_sys/keystone` + canonical staged `sce_sys/param.sfo`
504 B `f8b6ad25…` + `sce_sys/icon0.png` 38,221 B `594aa72c…`) using
`scripts/ps4/build_pkg.py` (`create-gp4` + `PkgTool.Core.exe pkg_build`), then runs the
auditor on the PKG with the mutated PKG's own sha256/bytes as container expectations (PKG
rebuilds are not byte-reproducible due to embedded timestamps; container checks therefore
pass and rejection must come from ELF/shader/identity gates). Each scratch tree/PKG is
deleted after its control.

| Control | Rebuilt PKG (bytes / sha256) | Audit result | Failed gates | Control |
|---|---|---|---|---|
| `pkg_stale_elf_f5f288ed_self` (`eboot.bin` = stale f5f288ed SELF `5f8b231a…`, no `create-fself`) | 2,784,821,248 B / `98c740c7…` | FAIL 102 pass / 7 fail; `pkg_validate` 28/0; pkg group 14/14 | `eboot.embedded_elf.main_blobs_exact`, `eboot.embedded_elf.all_pt_load_covered`, `eboot.embedded_elf.entry_matches`, `metadata.build_info.eboot_sha_matches_embedded`, `metadata.build_info.pkg_sha_matches`, `metadata.build_info.pkg_bytes_matches`, `metadata.report.eboot_sha_matches_embedded` | OK (`expected_missing=[]`, `must_pass_failed=[]`) |
| `pkg_stale_shader_legacy5` (delete `dg_scene3d.vert.sb` + `dg_scene3d.frag.sb`) | 2,784,821,248 B / `509b7037…` | FAIL 97 / 11; `pkg_validate` 28/0; pkg group 14/14 | `tree.file_count_uroot`, `tree.required_count_421`, `tree.extras_count_321`, `tree.extras_buckets`, `tree.assets_total_104_base_96`, `tree.shaders_7_in_extras`, `shaders.exact_set`, `shaders.validate_sb_7_of_7`, `shaders.manifest_sha_8cfd506e` (2,205 B `604c4ca8…`), `metadata.build_info.pkg_sha_matches`, `metadata.build_info.pkg_bytes_matches` | OK |
| `pkg_tampered_shader_clear_frag_byte` (last byte of `clear.frag.sb` XOR 0x01; result `39dc4708…`) | 2,784,952,320 B / `de3e61bf…` (size-preserving tamper equals canonical byte size) | FAIL 107 / 3; `pkg_validate` 28/0; pkg group 14/14 | `shaders.pin.clear.frag.sb`, `shaders.manifest_sha_8cfd506e` (`3eec98b8…`), `metadata.build_info.pkg_sha_matches`; `build_info.pkg_bytes_matches` passes by coincidence and is asserted as must-pass | OK |

Per-control auditor JSON is kept as `p02d_pkg_neg_<id>.json`; combined summary
`summary = {verdict: PASS, controls: 3, controls_ok: 3, controls_valid_pkg_28_0: 3,
all_rejected_with_expected_gates: true}`.

## Original-game comparison

Original Windows shipping build on this host: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK`
(exe `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B;
pak `5ce71aed…`, 592,471,391 B; ucas `03a5b87e…`, 390,163,568 B; utoc `6a4290fe…`, 849,459 B;
global.ucas `40c9c3bb…`, 3,485,872 B; global.utoc `df13f8e8…`, 842 B — all re-hashed and
matching the repo pins).

- **Movies** (`p02d_original_comparison_movies.json`, PASS 26/0): 85/85 original
  `Content/Bacchus/Movie/**.mp4` payloads read from the original `.pak` verify against the
  canonical `prepared_movies_manifest.json` (`370f53cf…`): 484,012,981 B total, categories
  Event 14 / Fam 54 / Logo 3 / Player 14; inline pak data headers and SHA-1/SHA-256 payload
  checks all match. Repo video analysis pins also match.
- **Shaders** (`p02d_original_comparison_shaders.json`, PASS 44/0): all 5 original
  PCD3D_SM5 shader files were recovered and verified from original bytes:
  - Oodle-decompressed from the original `.pak` using the original exe's statically linked
    Oodle (`tools/extract_pak_oodle.load_oodle`; `pefile 2024.8.26` installed via pip):
    `Engine/GlobalShaderCache-PCD3D_SM5.bin` 1,931,865 B `a50bf3ce…` (sha1 `421d48d2…`),
    `ShaderTypeInfo-Global-PCD3D_SM5-PCD3D_SM5.stinfo` 47,360 B `98ebe9a2…` (sha1
    `33dbbeb5…`), `ShaderTypeInfo-PUKEY_GODDESS_SHOT_TRICK-PCD3D_SM5-PCD3D_SM5.stinfo`
    13,824 B `bbc245ac…` (sha1 `a132bba2…`).
  - Read raw from the original `.ucas` (IoStore `ShaderCodeLibrary` chunks):
    `ShaderArchive-Global-PCD3D_SM5-PCD3D_SM5.ushaderbytecode` 107,656 B `86b94f98…` at
    offset 0 (sha1 `bb401374…`), and
    `ShaderArchive-PUKEY_GODDESS_SHOT_TRICK-PCD3D_SM5-PCD3D_SM5.ushaderbytecode` 37,528 B
    `c48f1a85…` at offset 108,544 (sha1 `3f259b62…`).
  - All 5 match `analysis/rendering/render_sources.json`, `analysis/metadata/shipped_files.json`,
    `analysis/iostore/summary.json` and the extraction manifest records (sizes, sha256, sha1,
    entry/block offsets, Oodle/block metadata).
  - Port side: 7 GNM PSBC PSSL 0.4 `.sb` blobs (2,052 B) validated, manifest `8cfd506e…`.
    Original 5 files total 2,138,233 B. SHA-256 intersection is empty; the PKG tree (422
    files) contains no hash matching the 11 original pins (6 containers + 5 shader files) and
    no forbidden Windows binary extensions (`.exe/.dll/.pak/.ucas/.utoc/.ushaderbytecode/
    .stinfo/.pdb/.lib`).
  - Honest classification: **not byte-comparable** — original is UE5.8 Windows D3D11 SM5
    (`PCD3D_SM5`) shader cache/type-info/libraries, port is PS4 Orbis GNM PSBC PSSL 0.4.
    Rendering behavior/output parity is **PENDING console verification**. Original
    `DefaultEngine.ini` renderer settings recorded in the evidence (`Substrate=True`,
    `Nanite=False`, `RayTracingProxies=False`, `VirtualShadowMaps=0`, `AllowStaticLighting=False`,
    `AntiAliasingMethod=1`, `MotionBlur=False`, `CustomDepth=3`, `AutoExposure.Method=0`).

## Stale evidence / mismatch ledger (6 entries from source-pin verification)

These are recorded in `p02d_source_pin_verification.json:mismatches`; none changes the
canonical PKG bytes, which agree with the declared pins.

1. **`docs_ps4_shaders_md_stale_5_shaders_9_glsl`** — `docs/ps4/shaders.md` at `5ad3c14a`
   (and on `origin/main`) says "compiles all 9 GLSL sources … emits the 5 GNM `.sb` binaries"
   with the 5-file GNM set; actual tree has 11 GLSL (7 GNM + 4 RADV) and 7 `.sb` (adds
   `dg_scene3d.vert.sb` + `dg_scene3d.frag.sb`). Documentation stale only.
2. **`stale_legacy_5_shader_scripts_and_readme`** — at `5ad3c14a`,
   `scripts/ps4/ci/build-ps4-gnm.sh` loops only the legacy 5 `.sb` (lines 303 and 634);
   `scripts/ps4/opengnm/validate_sb.py` `REQUIRED_SHADERS` explicitly lists only the legacy 5;
   `src/render/ps4/README.md` lines 13, 185 and 196 still say 5 GNM `.sb` files. The canonical
   build path (`scripts/ps4/ci/gnm_prepare.sh` `GNM_SHADER_SET` = 7 and
   `compile_shaders.py` GNM list = 7) is correct.
3. **`p92_sha256sums_missing_2_sb_lines`** — `reports/evidence/p92/SHA256SUMS.txt` at the
   pin lists the manifest line `8cfd506e…` but only 5 `.sb` lines (missing
   `dg_scene3d.vert.sb` and `dg_scene3d.frag.sb`); the 5 listed hashes match their pins.
4. **`p93_final_elf_build_info_stale_elf_be81fbd2`** — `reports/evidence/p93/final_elf_build_info.json`
   at the pin records the obsolete ELF `be81fbd2…` (MSYS-mangled `/app0` host token) while its
   shader fields (count 7, manifest `8cfd506e…`) are current. Canonical ELF is `a1b86d9f…`
   per `final_delivery.json`/PKG.
5. **`p93_release_metadata_stale_split_pkg_50899a05`** — `reports/evidence/p93/release_metadata/*`
   at the pin documents an older split package `50899a05…` (split_release=1, old ELF/eboot/oelf);
   canonical single-file PKG `c1d9a22a…` metadata lives in `work\p95_agent54\release_assets`
   (and on the p95 branches), not in those in-repo files.
6. **`source_commit_not_on_main`** — source commit `5ad3c14a…` is not an ancestor of
   `origin/main` (`eb38eb2d…`); it is contained only in `origin/agent-2/p95` and
   `origin/agent-30/help-p95`. Canonical provenance currently rests on those branches plus the
   work `final_delivery.json`.

Out of scope / not re-tested here: release tag provenance (`ps4-fake-pkg-v2.1`) and console
hardware checks are covered by other par02/p95 rows; I did not re-run them.

## Changes

Added (all on branch `agent-54/help-par02`):

- `tools/ps4/par02/agent54/audit_embedded_elf_shaders_agent54.py` — PKG/tree auditor
  (extraction, embedded ELF/SELF matching, 7-shader validation/manifest regen, movies/boot/
  labels/tree/metadata checks; 1,715 lines).
- `tools/ps4/par02/agent54/test_audit_agent54.py` — 18 unit tests for the auditor
  (synthetic ELF/SELF fixtures).
- `tools/ps4/par02/agent54/negative_controls_par02.py` — tree-level negative controls (9).
- `tools/ps4/par02/agent54/negative_controls_pkg_par02.py` — PKG-level negative controls (3;
  rebuilds real fake PKGs with `scripts/ps4/build_pkg.py`).
- `tools/ps4/par02/agent54/source_pin_verify_agent54.py` — source-pin / manifest / delivery
  verification + 6-entry mismatch ledger.
- `tools/ps4/par02/agent54/compare_original_agent54.py` — original-vs-port movie payload
  comparison (85/85).
- `tools/ps4/par02/agent54/compare_original_shaders_agent54.py` — original shader data
  verification (3 Oodle `.pak` files + 2 `.ucas` files) and port GNM shader comparison.
- `reports/evidence/par02/agent54/p02d_canonical_pkg_audit.json` — canonical PKG audit (110/0).
- `reports/evidence/par02/agent54/p02d_negative_controls_tree.json` — tree controls (9/9).
- `reports/evidence/par02/agent54/p02d_negative_controls_pkg.json` + 3
  `p02d_pkg_neg_*.json` — PKG controls (3/3).
- `reports/evidence/par02/agent54/p02d_source_pin_verification.json` — source pins (53/0, 6 mismatches).
- `reports/evidence/par02/agent54/p02d_original_comparison_movies.json` — 26/0.
- `reports/evidence/par02/agent54/p02d_original_comparison_shaders.json` — 44/0.
- `reports/helpers/par02-agent-54.md` — this report.

No original game binaries or raw media were committed: only scripts and small JSON evidence.

## Verification

Commands run from `C:\dgps4-a54\repo` (Python 3.12.10; `pefile 2024.8.26` installed via
`python -m pip install pefile` for Oodle mapping; `PkgTool.Core.exe` / `create-gp4.exe` /
`create-fself.exe` from `work\p93_agent54\toolchain\windows`):

```powershell
# 1. Unit tests of the auditor
python tools\ps4\par02\agent54\test_audit_agent54.py
# -> Ran 18 tests ... OK

# 2. Canonical PKG audit (fresh extraction)
python tools\ps4\par02\agent54\audit_embedded_elf_shaders_agent54.py `
  --pkg work\p95_agent54\gofile_dl\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg `
  --pkgtool work\p93_agent54\toolchain\windows\PkgTool.Core.exe `
  --create-fself work\p93_agent54\toolchain\windows\create-fself.exe `
  --elf work\p93_agent54\a44_canonical_small\drunken_goddess.elf `
  --build-info work\p95_agent54\release_assets\build-info.txt `
  --package-report work\p95_agent54\release_assets\package-report.json `
  --expect-pkg-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 `
  --expect-pkg-bytes 2784952320 `
  --expect-elf-sha256 a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7 `
  --repro-mirror --extract-dir work\par02_agent54\extract_c1d9a22a `
  --json reports\evidence\par02\agent54\p02d_canonical_pkg_audit.json
# -> EXIT=0; PASS 110 pass / 0 fail / 0 warn

# 3. Tree-level negative controls
python tools\ps4\par02\agent54\negative_controls_par02.py `
  --json reports\evidence\par02\agent54\p02d_negative_controls_tree.json
# -> PASS 9/9 controls ok (8 rejected non-pristine)

# 4. PKG-level negative controls (real rebuilt fake PKGs)
python tools\ps4\par02\agent54\negative_controls_pkg_par02.py `
  --json reports\evidence\par02\agent54\p02d_negative_controls_pkg.json
# -> PASS 3/3 controls as expected (each PKG validate 28/0)

# 5. Source-pin verification
python tools\ps4\par02\agent54\source_pin_verify_agent54.py `
  --json reports\evidence\par02\agent54\p02d_source_pin_verification.json
# -> PASS (53 pass, 0 fail; 6 documented stale-evidence/doc mismatches)

# 6. Original-game comparisons
python tools\ps4\par02\agent54\compare_original_agent54.py `
  --original-root C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK `
  --repo C:\dgps4-a54\repo `
  --manifest work\par02_agent54\extract_c1d9a22a\uroot\movies\prepared_movies_manifest.json `
  --json reports\evidence\par02\agent54\p02d_original_comparison_movies.json
# -> PASS (26 pass, 0 fail); 85/85 original pak payloads, 484012981 bytes

python tools\ps4\par02\agent54\compare_original_shaders_agent54.py `
  --json reports\evidence\par02\agent54\p02d_original_comparison_shaders.json
# -> PASS (44 pass, 0 fail); 5 original PCD3D_SM5 files 2,138,233 B; 7 port GNM .sb 2,052 B;
#    SHA-256 intersection empty
```

### Fresh-session re-verification (2027-01-01T03:15Z, agent-54 fresh RDP after free-limit replacement)

On a fresh RDP (session `ses_d30cec41…`, run 53077766766) the checkpoint restored `work\par02_agent54`
and `work\p93_agent54` but **not** `C:\dgps4-cache` and **not** the 2.78 GB canonical PKG file itself.
Re-verification of the restored artifacts (no re-download; evidence committed with this report):

- Restored canonical PKG/ELF identities re-hashed: ELF `work\p93_agent54\a44_canonical_small\drunken_goddess.elf`
  = `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` (8,561,560 B); extracted
  `uroot\eboot.bin` = `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` (6,904,240 B);
  extracted `__entry_param.sfo` = `f2d9feb375ac29d17de815b426f2325c1c28d2ffdd0c861a5259d4a6e703af2a`
  (1,076 B); `__entry_icon0.png` = `594aa72c10f0a0106599011788f4f1a1225f3d3b290fde442e93e2d860a1510e`
  (38,221 B); `sce_sys/keystone` = `d09eb8ab5f3b700164fc8ad85c54c2acbad71244e942aeedf7e3e7eb56408aac`
  (96 B). `work\p95_agent54\release_assets\package-report.json` re-hashed (see evidence JSON).
- **Restore gap (not a candidate defect):** the fresh-RDP checkpoint restored 418 of 422 `uroot` files;
  the 4 files absent are exactly the 4 large `.dgpack` archives (>100 MB) -
  `assets/packs/audio_bgm.dgpack` 566,989,288 B, `assets/packs/audio_voice.dgpack` 358,782,048 B,
  `assets/packs/textures.dgpack` 1,064,824,576 B, `assets/packs/misc.dgpack` 251,166,996 B.
  The fail-closed auditor run in tree mode on the partial restore returned
  `FAIL (90 pass / 2 fail)` with exactly `tree.file_count_staged` (required=417 want=423) and
  `tree.assets_total_104_base_96` (assets=100 base=92 want 104/96) - i.e. it correctly rejects the
  incomplete tree; all 90 ELF/eboot/shaders/movies/boot/labels/metadata checks still pass
  (`reports/evidence/par02/agent54/p02d_fresh_session_tree_audit_partial.json`).
- **Restored-file hash verification vs staged manifest:** `tools/ps4/par02/agent54/reverify_restore_agent54.py`
  re-hashed every restored file against the 423 `staging.files` entries of `package-report.json`:
  **418/423 matched (417 uroot files + `sce_sys/icon0.png`), 4 missing (exactly the 4 large packs
  above), 1 mismatch = `sce_sys/param.sfo`** (`reports/evidence/par02/agent54/p02d_fresh_session_restore_reverify.json`).
  (The 423 staged entries are the 421 required uroot files + `param.sfo` + `icon0.png`; `keystone`
  is not staged and was checked separately at 96 B `d09eb8ab…`.)
- **Independently reproduced `param.sfo` reporting mismatch (also found by a5 P14-C):** the
  `p95_agent54\release_assets\package-report.json` `staging.files`/`package.sfo` record the
  pre-PKG-build generated SFO (504 B, sha256 `f8b6ad254decbdbdddb9cf96baa23f2a96b72efa62ca31181c2f80a991a5925a`)
  while the actual PKG `PARAM_SFO` entry (extracted `__entry_param.sfo`) is 1,076 B sha256
  `f2d9feb375ac29d17de815b426f2325c1c28d2ffdd0c861a5259d4a6e703af2a`. This is a **reporting
  mismatch in package-report.json**, not a PKG byte defect: the canonical PKG is unchanged
  (`c1d9a22a…`), the extracted SFO carries the right CONTENT_ID/TITLE (`IV0000-DGOD00001_00-DRUNKENGODDESS00`
  / `Drunken Goddess Reflux`), and the p95 owner/packaging report should record the final SFO
  entry hash (`f2d9feb3…`, 1,076 B) instead of the generated staging SFO (`f8b6ad25…`, 504 B).
- `C:\dgps4-cache\original` is absent on the fresh RDP; the original-game evidence JSONs in this
  report were produced from the original cache in the prior session (02:19-02:43Z) and are committed
  unchanged; no original-comparison number was re-measured here.

## Handoff / Next steps

- **p95 owner / integrator (`package-report.json` accuracy):** record the final PKG PARAM_SFO entry
  (1,076 B `f2d9feb3…`) instead of the 504 B generated staging SFO (`f8b6ad25…`) in
  `work\p95_agent54\release_assets\package-report.json` (`staging.files` and `package.sfo`); confirmed
  independently of a5 P14-C in this session.
- **Owners/integrator (docs & evidence cleanup):** refresh the 6 stale items in the mismatch
  ledger — `docs/ps4/shaders.md` (7 GNM `.sb` / 11 GLSL), `README.md` + legacy 5-shader loops
  in `build-ps4-gnm.sh` / `validate_sb.py`, `reports/evidence/p92/SHA256SUMS.txt` (add the 2
  `dg_scene3d.*.sb` lines), `reports/evidence/p93/final_elf_build_info.json` (canonical ELF
  `a1b86d9f…`), `reports/evidence/p93/release_metadata/*` (single-file `c1d9a22a…`), and land
  the canonical source commit `5ad3c14a…` (or an equivalent) on `main`.
- **Console/CI:** run on PS4 hardware or the Linux PS4 CI to confirm GNM shader execution and
  rendered output vs the original Windows game (console-PENDING in this report and in
  `p95`); `pkg_validate` 28/0 is a fake-PKG format check, not a boot guarantee.
- **Re-run recipe:** scripts above are deterministic apart from rebuilt-PKG timestamps;
  the canonical audit expects the exact PKG `c1d9a22a…` / 2,784,952,320 B and will reject
  anything else.
