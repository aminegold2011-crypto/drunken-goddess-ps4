# p93 helper agent-48: fail-closed staged PKG v2.1 verifier

`verify_staged_v21.py` (stdlib only, Python 3.10+) independently verifies a
PS4 fake-PKG v2.1 release directory and its embedded payloads against the final
integrated p92/p93 GNM-ON ELF.

## What it checks

Integrity (always blocking):

- `release-manifest.json` schema `dg.ps4-release-split/1`, package name/bytes/
  sha256/magic `7f434e54`, parts split and sizes, `SHA256SUMS.txt` coverage and
  hashes of every listed release file (never trusting the build's own logs).
- `package-report.json` is full / non-dry-run / ok, matches the release manifest
  and `build-info.txt`, and was built from the final ELF
  `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8`
  (8,424,520 B; never the superseded v2.0 `796913c1...` or rehearsal
  `abc48516...`), with fSELF eboot `4f153d1d`.
- Joins the split parts (or uses `--pkg` for the single full-file delivery),
  checks package identity, then runs OpenOrbis v0.5.4 `PkgTool.Core`:
  `pkg_validate` (28 OK / 0 FAIL, `Limit=1 Hash=25 Signature=2`),
  `pkg_listentries` (14 entries incl. `PARAM_SFO`, `ICON0_PNG`), and a fresh
  `pkg_extract` into the work dir.
- Every staged inner-PFS file in `package-report.json` is re-hashed from the
  fresh extraction (size + SHA-256); only `sce_sys/keystone` may be an extra
  extracted file. The extracted `eboot.bin` must equal the reported fSELF.
- `assets/shaders/*.sb` (7 files) are validated with
  `scripts/ps4/opengnm/validate_sb.py --target base`; the generated manifest
  must hash to `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`.

Runtime staging completeness (blocking in `runtime-complete` mode, reported as
non-blocking `WARN` in `baseline` mode):

- Required `/app0` runtime files (analysis fonts/ui/gameplay/video, data
  ui/audio/localization/config, movies manifests, assets manifest/packs/video/
  prepared manifest, shaders) exist in staging and extraction, including the
  three source-required boot inputs `analysis/gameplay/blueprint_probe.json`,
  `analysis/gameplay/extracted/event_scripts/title.json` and
  `analysis/video/video_inventory.json` (34 required paths; a17's broader
  staging audit checks the full 349-file source-derived set).
- `analysis/fonts/font_atlas_manifest.json`: 47 pages, every
  `analysis/fonts/atlas/font_atlas_NNN.r8` matches manifest bytes + SHA-256.
- `data/ui/font_manifest.json` parses; `analysis/ui/layouts/index.json` lists
  101 layout packages whose `widget_output` files exist; `screens.json`,
  `widget_inventory.json`, `ui_texture_index.json`,
  `p18_flow_bindings.json` parse.
- `analysis/gameplay/extracted/text/index.json`: 17 tables, every file exists.
- Movie manifests: the three staged copies (`movies/`, `assets/`,
  `analysis/video/prepared_movies_manifest.json`) must be identical; the
  runtime-first copy (`movies/...`, as probed by `ps4_entry.cpp
  resolve_movies_manifest`) lists 85 movies and each `/app0/movies/movie_XX.mp4`
  and `/app0/assets/video/movie_XX.mp4` must match its declared bytes + SHA-256.

## Usage

```bash
python tools/ps4/p93/agent48/verify_staged_v21.py \
  --release-dir /path/to/release \
  --work-dir /scratch/p93_a48_verify \
  --toolchain /path/to/OpenOrbis/PS4Toolchain \
  [--pkg /path/to/single/full.pkg] \
  [--elf /path/to/drunken_goddess.elf] \
  [--staging-mode runtime-complete|baseline] \
  [--json-out verify.json]
```

Exit code 0 = all blocking checks pass; 2 = any blocking check failed.
`--json-out` writes the full machine-readable report
(schema `dgps4.p93.agent48-staged-v21-verification/1`).

Unit tests: `python -m unittest discover -s tests/ps4 -p "test_verify_staged_v21_agent48.py" -v`
(13 tests).

## Note on scope

This verifies artifact integrity and the staged runtime inputs. It does not and
cannot claim PS4 console/hardware boot: on-console execution remains PENDING.
