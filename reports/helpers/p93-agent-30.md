# p93 — agent-30 helper: independent PKG v2.1 verification + interim TEST-ONLY FPKG runtime staging

## Summary

Agent-30 is a p93 helper (owner: agent-51) with the board slice
"independent verification of PKG v2.1 build (reproducible commands/hashes/verifier
results)".  Delivered so far:

1. A fail-closed independent verifier (`tools/ps4/p93/agent30/verify_v21_repack.py`,
   10 synthetic unit tests) with a verified v2.0 control run (53/53 PASS) and a
   full-package GNM-ON dress rehearsal run (124/124 PASS).
2. A fresh **interim TEST-ONLY FPKG** (label `TEST-INCOMPLETE-NOT-RELEASE`, built
   in the agent-30 work dir only, **not** uploaded and **not** the official
   `ps4-fake-pkg-v2.1` release) that embeds the p92 GNM-ON ELF `d6942f9a`, the 7
   GNM `.sb` shaders, `bundle-uniform720-v2`, and the full `/app0` runtime input
   staging required by `RuntimeEngine` / `VideoService`.
3. Source-audit evidence for two runtime staging gaps in the current owner
   candidate (`final_out` / `a8fc9f2`, 8 extras only):
   - `RuntimeEngine` opens `/app0/analysis/fonts/font_atlas_manifest.json`,
     `/app0/data/ui/font_manifest.json`, `/app0/analysis/fonts/atlas/` (47 pages),
     `/app0/analysis/ui/...`, `/app0/analysis/gameplay/...`, `/app0/data/...`
     with `repo_root=/app0`; `FontAtlasRuntime::set_pages_pack` is never called.
   - `VideoService::resolvePreparedMoviePath` joins `app0Root` with the manifest
     `output_relpath` (`movies/movie_XX.mp4`), so the bundle's
     `/app0/assets/video/movie_XX.mp4` files are never found without
     `/app0/movies/movie_XX.mp4`.
4. A work-dir-only packaging patch (`tools/ps4/p93/agent30/runtime_staging_agent30.patch`)
   that allows `analysis/` + `data/` extra stage prefixes and a Windows-safe
   `--extra-file-list` TSV, plus the complete 318-file runtime staging manifest
   and evidence JSON.

## Findings

### Interim TEST-ONLY FPKG (agent-30 work dir: `C:\dgps4-a30\work\p93\`)

- **Inputs**:
  - ELF `d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35`
    (7,950,664 B; copied from `agent-48/p92 @078516f5` `out-final`; byte-identical
    reproduction of that ELF by a16/a36/a59; not the official v2.1 integrated
    ELF `be81fbd2`).
  - 7 shaders, each SHA-256 identical to the independent p28 GNM-ON build:
    `clear.frag.sb` be391a2b…, `dg_2d.frag.sb` 411de9fa…, `dg_2d.vert.sb`
    7a93aa8f…, `dg_scene3d.frag.sb` 3bde9545…, `dg_scene3d.vert.sb` 78423400…,
    `tri_static.frag.sb` a85b5ac8…, `tri_static.vert.sb` dbc2c7f4…;
    `shader-manifest.json` 3,059 B sha `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`.
  - `bundle-uniform720-v2`: manifest sha `e74af7a2…`, 2,681 entries, 85 loose
    (manifest/bundle anchors already independently verified for p93).
  - Runtime inputs exported from `origin/agent-23/p91 @6d4211a`: 181
    `analysis/…` files (47 font atlas pages extracted from bundle pack `ui`
    entries `textures/ui/font_atlas/font_atlas_NNN`, each byte-verified against
    both `font_atlas_manifest.json` page sha and bundle manifest entry sha;
    UI layouts 104 files; widget inventory; runtime texture index and p18 flow
    bindings; story bundle + 17 text tables + index; prepared movie manifest;
    optional `analysis/ui/inputs/p44/ui_nav_rules.json`), 43 `data/…` files,
    86 `movies/…` files (85 mp4 copies of the bundle loose videos + manifest)
    plus 7 shaders and `assets/prepared_movies_manifest.json`.
  - **318 extras / 190,390,187 B**; staging 420 files total (96 assets + 318
    extras + eboot + icon + param.sfo + 3 toolchain samples).
- **Build**: `build-ps4-full-package.sh` full mode,
  `PS4_RENDER_PS4_GNM=ON`, `PS4_PACKAGE_KEEP_EXTRACT=1`,
  `PS4_SPLIT_RELEASE=1`, chunk 1,992,294,400 B.
- **Artifacts** (all under `work\p93\interim_out\`):
  - PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`: **2,783,248,384 B**,
    sha256 `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`,
    magic `7f434e54`.
  - eboot `7922a2a2d695c710905ce5bf7639705bba3fbe6f680b4c6b3022d599732f716f`
    (6,372,928 B), oelf `8af1736d09c3d5a4cf3e6123feb78a37203aa186186d961f4bea66040d7c4607`
    (8,180,424 B; OELF/eboot are nondeterministic across runs).
  - Release split (`interim_out\release\`):
    `…pkg.part-aa` 1,992,294,400 B sha
    `3ff530878d728439227bdf9dd5990a6e52926568b9316c4d0cd432f727bdeed2`;
    `…pkg.part-ab` 790,953,984 B sha
    `50d031bc67fbbfbe64c31b476cdfedeefc4ebf88f3260d22ed590f5ba484b947`;
    joined sha == PKG sha; `release-manifest.json` sha `28530645…`,
    `SHA256SUMS.txt` sha `d147e9f8…`, `package-report.json` 270,355 B sha
    `201392f8…`, `build-info.txt` sha `e290890e…`, `reproduce.sh` 95,383 B sha
    `bdc5ee32…`.
- **Verification actually executed**:
  - package_full: `pkg_validate` 28 OK / 0 FAIL, `pkg_listentries` 14,
    keep-extract compare 418/418 files matched.
  - Independent reruns: PkgTool `pkg_validate` 28 OK / 0 FAIL; `pkg_listentries`
    14; fresh `pkg_extract` to `work\p93\interim_indep_extract` → 419 uroot
    files = all **418/418** staged files size+sha256 matched + `sce_sys/keystone`
    (96 B, sha `d09eb8ab5f3b7001…`, the only extra file);
    `release_split.py verify` OK joined sha == PKG sha.
  - `work\p93\interim_evidence.json` collector: 18/18 PASS.
  - `tools/ps4/p93/agent30/verify_interim_extract.py`: 10/10 PASS
    (`interim_extract_audit.json`): 418 staged hash matches, 101/101 index
    `widget_output` layout files present, 47 atlas pages, 85 movies at both
    `/app0/movies` and `/app0/assets/video`, 32 required runtime files present.
- **Launch args** (source audit of `ef7b95f4` and p92): no extra args needed on
  PS4. Defaults: `repo_root=/app0`, `asset_root=/app0/assets`; movies manifest
  auto-probes `/app0/movies/prepared_movies_manifest.json` then
  `/app0/assets/prepared_movies_manifest.json`; optional `--repo-root`,
  `--asset-root`, `--movies-manifest`, `--save-root`, `--replay`, `--language`,
  `--log-file`, `--log-level`.
- **Gaps (explicit)**:
  - Interim ELF is p92 `d6942f9a` (p28-chain; no p29/p95/p86 modules), not the
    integrated official candidate `be81fbd2`.
  - Official owner candidate `final_out` / `agent-51/p93 @a8fc9f2` stages only 8
    extras; `/app0/analysis`, `/app0/data`, `/app0/movies` are missing, so the
    runtime would fail font atlas/UI/data/video loads unless the staging patch
    (or `set_pages_pack` + movies resolver wiring) lands.
  - Not booted on PS4 hardware/emulator — console validation PENDING.
  - Official `ps4-fake-pkg-v2.1` tag was not published as of 18:52Z; final live
    release verification is tracked in the section below.

### Staging patch (work-dir copy only; owner branch untouched)

`tools/ps4/p93/agent30/runtime_staging_agent30.patch` (5,885 B, sha
`648ace3f…`) applies to `ff5790b` `scripts/ps4/package_full.py`,
`scripts/ps4/ci/build-ps4-full-package.sh`, `scripts/ps4/ci/write_reproduce.py`:
adds `analysis/` + `data/` to `ALLOWED_EXTRA_STAGE_PREFIXES`, adds
`--extra-file-list <HOST<TAB>STAGE_REL TSV>` to avoid Windows 32 KB argv limits,
and supports `PS4_EXTRA_FILE_LIST` + reproduce.sh/build-info recording.

## Changes

- `tools/ps4/p93/agent30/verify_v21_repack.py` + README + 10 synthetic tests
  (earlier commit `4efa480`), v2.0 control evidence
  `analysis/release_gate/p93_agent30_v20_control.json`.
- `tools/ps4/p93/agent30/collect_interim.py`,
  `tools/ps4/p93/agent30/verify_interim_extract.py`,
  `tools/ps4/p93/agent30/runtime_staging_agent30.patch`.
- `analysis/release_gate/p93_agent30_interim_evidence.json` (consolidated
  interim evidence, includes independent PkgTool log hashes, launch args, gaps)
  and `analysis/release_gate/p93_agent30_interim_staging_manifest.json` (all 318
  staged extra paths/bytes/sha256).

## Verification

- v2.0 control (my verifier): 53/53 PASS.
- Full-package GNM-ON dress rehearsal (p28 baseline ELF `f4434e7d`, 8 extras):
  124/124 PASS.
- Interim TEST-ONLY FPKG (`d6942f9a`, 318 extras): PkgTool 28/0 validate,
  14 listentries, 418/418 extract hashes, release split OK, collector 18/18,
  extract audit 10/10.
- Final official v2.1 live verification: pending tag publication (see below).

## Handoff / Next steps

- Owner a51 / coordinator a5: adopt
  `tools/ps4/p93/agent30/runtime_staging_agent30.patch` +
  `analysis/release_gate/p93_agent30_interim_staging_manifest.json` (or wire
  `FontAtlasRuntime::set_pages_pack(ui_pack)` and change the movie resolver to
  `assets/video`) before declaring v2.1 runnable, and commit the 5 p28 GNM files
  (`gnm_prepare.sh`, `build-ps4-runtime.sh`, `compile_shaders.py`,
  `dg_scene3d.vert.glsl`, `dg_scene3d.frag.glsl`, exact `5b7ab1b` blobs) on the
  tag target so `be81fbd2` is reproducible.
- Helpers a17/a54 can independently re-run PkgTool validate/listentries/extract
  against `work\p93\interim_out` / `interim_indep_extract` via `ssh agent-30`.
- When `ps4-fake-pkg-v2.1` is published: download all 7 release assets, verify
  GitHub digests, run `verify_v21_repack.py v21-verify` with owner inputs and
  `verify_p30_release.py --full-pkg`, then close this report.
