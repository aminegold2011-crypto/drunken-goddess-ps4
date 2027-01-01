# p93 helper agent-48: fail-closed staged PKG v2.1 verifier and canonical single-PKG auditor

Two stdlib-only (Python 3.10+) tools:

- `verify_staged_v21.py` independently verifies a PS4 fake-PKG v2.1 split
  release directory (`release-manifest.json` + parts, or `--pkg` full file)
  and its embedded payloads against the canonical final GNM-ON ELF.
- `audit_single_pkg.py` independently audits the canonical final **single
  full `.pkg`** (agent-44 build, `PS4_SPLIT_RELEASE=0`, no release dir) against
  its build outputs (`build-info.txt`, `package-report.json`, `SHA256SUMS.txt`)
  and the source-derived inventory; see below.

## What it checks

Integrity (always blocking):

- `release-manifest.json` schema `dg.ps4-release-split/1`, package name/bytes/
  sha256/magic `7f434e54`, parts split and sizes, `SHA256SUMS.txt` coverage and
  hashes of every listed release file (never trusting the build's own logs).
- `package-report.json` is full / non-dry-run / ok, matches the release manifest
  and `build-info.txt`, and was built from the canonical final ELF
  `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
  (8,561,560 B; owner agent-51 decision 2027-01-01T00:27Z: p95 a900566a + p87;
  0 host tokens, clean `/app0/assets/shaders`), never the superseded v2.0
  `796913c1...`, rehearsal `abc48516...` or rejected `be81fbd2...` (Git-Bash
  host shader path) ELFs, with fSELF eboot `4f153d1d`.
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

## Canonical single-PKG audit (`audit_single_pkg.py`)

`audit_single_pkg.py` audits the canonical agent-44 single full PKG
(`IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,784,952,320 B, SHA-256
`c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`) without a
split release directory. It cross-checks the PKG identity/single-file rule,
embedded/report/build-info ELF `a1b86d9f...` (8,561,560 B), ELF and eboot
hygiene, `pkg_validate`/`pkg_listentries` and a fresh `pkg_extract`, then re-hashes
every extracted file and checks the derived payloads against the source
inventory and canonical staging inputs (`extra_files_313.agent12.tsv` sha256
`235801ac...`, manifest `370f53cf...`, 292,017 B):

- 422 extracted files = 321 extras (191,388,946 B) + 4 app files + 96 runtime
  tree files + 1 `sce_sys/keystone`;
- the 3 boot pins (`analysis/gameplay/blueprint_probe.json`,
  `analysis/gameplay/extracted/event_scripts/title.json`,
  `analysis/video/video_inventory.json`), 85/85 movies in `movies/` and
  `assets/video/` with every input matched to `analysis/video/video_inventory.json`
  (484,012,981 B total), 3 identical manifest copies (`370f53cf...`,
  292,017 B), 47 atlas pages, 101 UI layout packages, 17 text tables, 7 `.sb`
  shaders (manifest `8cfd506e...`), 10 packs / 2,681 entries (2,444,803,422 B);
- every 313 TSV destination present with source hash match; `build-info.txt` /
  `package-report.json` / staging accounting / SFO consistency.

Note: the packaged `eboot.bin` embeds one benign create-fself metadata path
string (`C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`); the
standalone ELF has 0 host tokens and both carry the clean NUL-terminated
`/app0/assets/shaders`. The audit asserts exactly this shape, so a packaged
eboot is not described as "0 host tokens".

Usage:

```bash
python tools/ps4/p93/agent48/audit_single_pkg.py \
  --pkg /path/to/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg \
  --work-dir /scratch/p93_a48_audit --toolbin /path/to/PS4Toolchain/bin/windows \
  --elf /path/to/drunken_goddess.elf --repo /path/to/repo \
  --tsv /path/to/extra_files_313.agent12.tsv \
  --out-dir /path/to/a44/out --json-out audit.json
```

Result on the canonical a44 PKG: **44/44 checks PASS, verdict PASS** (evidence:
`reports/evidence/p93/agent48/canonical-a44-audit.json`).

## Note on scope

These verify artifact integrity and the staged runtime inputs. They do not and
cannot claim PS4 console/hardware boot: on-console execution remains PENDING.
The canonical ELF also lacks a working OpenH264 software decoder
(`DG_VIDEO_ENABLE_OPENH264=OFF`, `PS4 decode hook factory returned null`), so
movie decode/playback on PS4 is a known release caveat, not a pass.
