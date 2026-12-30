# p93 agent-30 — independent PKG v2.1 repack verification

`verify_v21_repack.py` is the deterministic, fail-closed checker for the p93
helper slice *independent verification of PKG v2.1 build (reproducible
commands/hashes/verifier results)*.

It does **not** rebuild or trust the owner's release by itself. Two independent
halves are exercised and then cross-checked:

1. **Independent rebuild** on this agent's own work dir from a clean worktree of
   the packaging tree commit, the final p92 GNM-ON runtime ELF, the 7-shader
   GNM `.sb` directory + `shader-manifest.json`, the versioned reference bundle
   `bundle-uniform720-v2` (re-downloaded from GitHub and re-verified), OpenOrbis
   v0.5.4 + glslang 16.7.0 + locally built `opengnm-psbc`:
   ```bash
   OO_PS4_TOOLCHAIN=<openorbis/PS4Toolchain> \
   OPENORBIS_VERSION=v0.5.4 \
   OPENORBIS_SHA256=3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526 \
   PS4_PACKAGE_MODE=full PS4_PACKAGE_DRY_RUN=0 \
   PS4_RENDER_PS4_GNM=ON PS4_PACKAGE_KEEP_EXTRACT=1 \
   PS4_CONTENT_ID=IV0000-DGOD00001_00-DRUNKENGODDESS00 \
   PS4_TITLE_ID=DGOD00001 PS4_TITLE='Drunken Goddess Reflux' PS4_VERSION=1.00 \
   PS4_SPLIT_RELEASE=1 PS4_SPLIT_CHUNK_BYTES=1992294400 \
   PS4_ELF=<final p92 ELF> \
   PS4_BUNDLE_DIR=<verified bundle-uniform720-v2> \
   PS4_REFERENCE_DIR=<tree>/analysis/bundle_v2 \
   PS4_SHADER_DIR=<dir with the 7 .sb shaders> \
   PS4_PREPARED_MOVIES_MANIFEST=<tree>/analysis/video/prepared_movies_manifest.json \
   PS4_OUT_DIR=<out> PS4_BUILD_ROOT=<scratch> PYTHON=<python> \
   bash scripts/ps4/ci/build-ps4-full-package.sh
   ```
   (extract kept at `<scratch>/package-work/extract/uroot`).

2. **Published v2.1 release**: fresh download of all 7 `ps4-fake-pkg-v2.1`
   GitHub release assets (GitHub `digest: sha256:...` checked against local
   bytes), `scripts/ps4/release_split.py join` of the two `<2 GiB` parts,
   `PkgTool.Core pkg_validate` (28 OK / 0 FAIL), `pkg_listentries` (14 entries
   incl. `PARAM_SFO` + `ICON0_PNG`), `PkgTool.Core pkg_extract`
   (108 staged files hash-matched + generated `sce_sys/keystone`), owner
   `release-manifest.json` / `package-report.json` / `build-info.txt` /
   `reproduce.sh` consistency, and `tools/ps4/release_gate/verify_p30_release.py`
   (artifact mode, `--release-dir ... --reference-dir ... --full-pkg ...`).

3. **Deterministic cross-check**: embedded ELF/eboot identity, shader extras
   (7 `.sb` + `prepared_movies_manifest.json`), staged file hash set (110
   entries), bundle manifest/counts/totals, and the note that PKG bytes/hash
   differ across runs because `create-gp4`/`PkgTool` embed timestamps.

## Usage

```bash
python tools/ps4/p93/agent30/verify_v21_repack.py v20-control \
  --assets-dir <v2.0 release dir> --joined-pkg <v2.0 joined pkg> \
  --extract-dir <v2.0 pkg_extract dir> --reference-dir analysis/bundle_v2 \
  --pkgtool <OpenOrbis>/bin/windows/PkgTool.Core.exe \
  --p30-verifier tools/ps4/release_gate/verify_p30_release.py \
  --json-out <evidence.json>

python tools/ps4/p93/agent30/verify_v21_repack.py v21-verify \
  --elf <final p92 ELF> --expected-elf-sha256 <sha> --expected-elf-bytes <n> \
  --shader-manifest <p92 shader-manifest.json> --shader-dir <7-sb dir> \
  --reference-dir analysis/bundle_v2 --bundle-dir <bundle-uniform720-v2> \
  --independent-out <indep out> --independent-extract <indep extract/uroot> \
  --owner-assets-dir <v2.1 release dir> --owner-joined-pkg <joined pkg> \
  --owner-extract <owner pkg_extract dir> --owner-release-json <GitHub release API JSON> \
  --owner-tree-commit <commit recorded in reproduce.sh> \
  --pkgtool <OpenOrbis>/bin/windows/PkgTool.Core.exe \
  --p30-verifier <tree>/tools/ps4/release_gate/verify_p30_release.py \
  [--live-verifier-json <a58 live verifier JSON>] \
  --json-out <evidence.json>
```

Exit codes: `0` all checks PASS, `2` at least one FAIL (fail-closed), `1`
usage/IO error. Tests: `python tests/ps4/test_verify_v21_repack_agent30.py -v`
(10 synthetic tests, no original game content).

## Interim TEST-ONLY FPKG runtime staging (agent-30)

- `collect_interim.py` — rebuilds `interim_evidence.json` from the agent-30
  work dir (`C:\dgps4-a30\work\p93`): package-report/build-info anchors, kept
  extract hashes, 47 atlas pages, 85 movie copies, split join.
- `verify_interim_extract.py` — independent hash audit of a fresh
  `PkgTool.Core pkg_extract` tree against `package-report.json` plus runtime
  required paths (`--report`, `--extract`, `--json`).
- `runtime_staging_agent30.patch` — work-dir patch for `ff5790b`
  `package_full.py` / `build-ps4-full-package.sh` / `write_reproduce.py`
  allowing `analysis/` + `data/` extra prefixes and `--extra-file-list` TSV.
- Evidence: `analysis/release_gate/p93_agent30_interim_evidence.json`,
  `analysis/release_gate/p93_agent30_interim_staging_manifest.json`.
