# UE5 original extraction toolchain (`tools/ue5/`)

Clean-room, reproducible inspection/extraction wrapper for the shipped Windows build in
`C:\dgps4-cache\original` (game root `PUKEY_GODDESS_SHOT_TRICK`). Built only from the original
Windows game files and public open-source tooling; no iOS-port input is used.

The wrapper is a single stdlib-only Python 3.10+ script:

- `tools/ue5/extract_original.py` — pinned tool fetcher, checksum/version reporter, package/chunk
  lister, loose-file extractor, raw IoStore chunk extractor, and Zen→legacy cooked-asset converter.
- `tools/ue5/extract_all.py` — complete verified extraction runner (task `a13`): extracts all 5,365
  indexed IoStore files + 605 unindexed main chunks + 1 global ScriptObjects chunk (BLAKE3-160
  verified) and all 4,633 pak entries (SHA-1 raw-stored-bytes verified), with deterministic
  manifest/summary published under `analysis/extraction/` (see that directory's `README.md`).
- `tools/ue5/manifests/inventory.json` — committed small summary of packages/chunks (5,962 bytes).
- `tools/ue5/manifests/tools.json` — committed tool versions/checksums and original file hashes
  (5,587 bytes).

Task-specific inspection tools live beside the wrapper. In particular,
`tools/ue5/zen_inspect.py` (task `a08`) is a standalone, stdlib-only UE 5.8
IoStore/Zen header inspector (`--summary`, `--list`, `--package`, `--container-header`,
`--verify-all`); its verified byte layouts are documented in
`docs/formats/zen_assets.md`.

No tool binaries, originals, or extracted assets are committed. The wrapper refuses to write
extraction output inside the git repository; outputs default to `C:\dgps4-cache\extracted\ue5`.

## Quick start (exact commands, Windows PowerShell)

Run from the repository root (`C:\dgps4-a1\repo` on agent-1):

```powershell
# 0) Populate the original cache if missing (never commit originals)
python bin\ps4-fetch.py ensure

# 1) Fetch/verify pinned tools (idempotent) and report versions + SHA-256 checksums
python tools\ue5\extract_original.py fetch-tools
python tools\ue5\extract_original.py doctor --json tools\ue5\manifests\tools.json

# 2) List packages/chunks; writes full listings + summary to cache, small manifest to repo
python tools\ue5\extract_original.py list `
  --out-dir C:\dgps4-cache\extracted\ue5\inventory `
  --manifest tools\ue5\manifests\inventory.json

# 3) Extract all loose non-package files (pak entries + loose original-tree files)
python tools\ue5\extract_original.py extract-loose --out C:\dgps4-cache\extracted\ue5\loose

# 4) Extract cooked assets
#   4a) raw IoStore chunks as stored (Zen .uasset/.umap + .ubulk + .ushaderbytecode)
python tools\ue5\extract_original.py extract-chunks --out C:\dgps4-cache\extracted\ue5\chunks
#   4b) Zen -> legacy cooked packages (--no-shaders; see limitations)
python tools\ue5\extract_original.py extract-cooked --out C:\dgps4-cache\extracted\ue5\legacy

# Optional: all steps in one command (45.6 s observed on agent-1; add --force to replace existing)
python tools\ue5\extract_original.py all --out-root C:\dgps4-cache\extracted\ue5

# Optional: verify IoStore containers with retoc
python tools\ue5\extract_original.py verify
```

Other useful invocations:

```powershell
python tools\ue5\extract_original.py doctor --tools-only
python tools\ue5\extract_original.py extract-cooked --dry-run --filter DA_SkillItemV2_0010 `
  --out C:\dgps4-cache\extracted\ue5\legacy_dry
python tools\ue5\extract_original.py extract-cooked --out C:\dgps4-cache\extracted\ue5\legacy --force
```

Global options go **before** the subcommand: `--original DIR`, `--tools-dir DIR`,
`--downloads-dir DIR`, `--repak-bin PATH`, `--retoc-bin PATH`. Environment overrides:
`DG_ORIGINAL_DIR`, `DG_UE5_TOOLS`, `DG_UE5_EXTRACTED`.

## Subcommands

| Command | What it does | Output |
|---|---|---|
| `fetch-tools [--offline]` | Downloads pinned repak/retoc archives (or uses cached archives), verifies archive SHA-256, extracts, verifies binary SHA-256. | `<tools-dir>/repak-v0.2.3/`, `<tools-dir>/retoc-v0.1.5/`, archives in `<tools-dir>/downloads/` |
| `doctor [--tools-only] [--json PATH]` | Prints/runs tool `--version`, hashes tool binaries, cached archives, runtime Oodle libs, and original containers/exe. Exit 1 on missing/mismatched pins or originals. | stdout, optional JSON (no absolute host paths) |
| `list [--out-dir DIR] [--manifest PATH]` | Runs `repak info/list` and `retoc info/list --size --path` on main + global containers; writes full listings and a summary JSON. | `<out>/pak_entries.txt`, `<out>/iostore_main_chunks.tsv` (5,970 rows), `<out>/iostore_global_chunks.tsv` (1 row), inventory JSON |
| `extract-loose [--out DIR] [--force] [--only pak\|tree]` | `repak unpack` of the main `.pak` (all 4,633 entries) plus copy of loose original-tree files (102 files; skips `.pak/.ucas/.utoc` and the `.dgps4-core-ready-v1` marker). | `<out>/pak/`, `<out>/tree/`, `<out>/manifest.tsv` |
| `extract-chunks [--out DIR] [--force] [--only main\|global]` | `retoc unpack` on main `.utoc` and `global.utoc`. | `<out>/main/` (5,365 files), `<out>/global/` (0 files), `<out>/manifest.tsv` |
| `extract-cooked [--out DIR] [--force] [--filter S] [--version V] [--with-shaders] [--no-script-objects] [--dry-run]` | `retoc to-legacy --version UE5_7 --no-shaders <Content/Paks dir> <out>`; converts Zen packages to legacy `.uasset/.uexp/.umap/.ubulk` + `scriptobjects.bin`. `--version` defaults to `UE5_7` (highest supported by retoc 0.1.5). | `<out>/`, `<out>/manifest.tsv` |
| `verify` | `retoc verify` on main and global `.utoc`. | `verified` per container |
| `all [--out-root DIR] [--force]` | Runs `fetch-tools`, `list`, `extract-loose`, `extract-chunks`, `extract-cooked` in order. | `<out-root>/{inventory,loose,chunks,legacy}` |

Every extraction writes `manifest.tsv` (`path<TAB>size<TAB>sha256`, sorted, UTF-8) in its output
directory. Extraction commands refuse a non-empty output directory unless `--force` is passed, and
always refuse output paths inside `repo/`.

## Full verified extraction (`extract_all.py`, task a13)

`tools/ue5/extract_all.py` is the standalone end-to-end runner for the whole original build. It
requires a compatible Oodle runtime DLL for compressed blocks (`--oodle-dll PATH` or `DG_OODLE_DLL`;
never committed) and optionally uses the native `blake3` Python package when importable (pure-Python
BLAKE3 fallback otherwise; native is strongly recommended for 1.3 GB of IoStore data).

```powershell
$env:PYTHONPATH = "C:\dgps4-cache\tools\pylibs"   # directory holding optional native blake3
python tools\ue5\extract_all.py `
  --oodle-dll C:\dgps4-cache\tools\oodle\extracted\bin\oodle-data-shared.dll `
  --out C:\dgps4-cache\extracted\full `
  --publish-dir analysis\extraction
```

Output layout under `--out` (default `C:\dgps4-cache\extracted\full`): `pak/` (4,633 entries at
their pak-relative paths), `iostore/` (5,365 directory-index files at their pak-relative paths),
`iostore_unindexed/main/` (605 chunks named `<toc_index:04d>_<chunk_id>_<chunk_type>.bin`),
`iostore_unindexed/global/` (1 chunk), plus `manifest.jsonl` and `summary.json`. The `--publish-dir`
copies only the byte-identical small manifest (10,406,847 B) and summary (7,294 B) for committing;
all extracted game payloads stay in the cache. Observed full run: 10,604 files, 2,050,992,390 bytes,
5,971/5,971 IoStore BLAKE3-160 matches, 4,633/4,633 pak SHA-1 matches (0 failures/mismatches),
~28 s with native `blake3`. Additional details and manifest schema are in
`analysis/extraction/README.md`.

## Tool evaluation and pinned versions

| Tool | Version / license | Role | Why chosen / evaluation |
|---|---|---|---|
| [`repak_cli`](https://github.com/trumank/repak) | `0.2.3`, MIT OR Apache-2.0 | Legacy `.pak` info/list/unpack | Scriptable CLI, reads this V11/Oodle pak, releases include official `sha256.sum` and Windows/Linux x86_64 binaries. Verified: `info`, `list`, `get`, full `unpack` (4,633 files). |
| [`retoc_cli`](https://github.com/trumank/retoc) | `0.1.5`, MIT | IoStore `.utoc/.ucas` info/list/verify/unpack/to-legacy | Clean CLI; reads the UE5.8 IoStore containers (Oodle, encrypted=false) and is the only evaluated CLI that converts Zen→legacy. Caveat: `to-legacy` shader libraries fail on UE5.8 (below); `--no-shaders` succeeds for packages. |
| [CUE4Parse](https://github.com/FabianFG/CUE4Parse) | `1.2.2.202612`, Apache-2.0 | Evaluated only, **not integrated** | Releases ship .NET DLL libraries (`CUE4Parse.dll`, `CUE4Parse-Conversion.dll`), no standalone CLI project; integrating/writing a .NET probe is task `a07` scope. Evaluation DLLs were downloaded to cache only (hashes below); not committed or used by the wrapper. |
| [FModel](https://github.com/4sval/FModel) | `nov-2026`, GPL-3.0 | Not used | GUI explorer; unsuitable for scriptable Windows/Linux CI. |

Pinned release artifacts (all SHA-256s verified against upstream `sha256.sum` and freshly extracted
binaries):

| Tool | Platform | Archive | Archive bytes | Archive SHA-256 | Binary | Binary bytes | Binary SHA-256 |
|---|---|---|---|---|---|---|---|
| repak 0.2.3 | windows-x86_64 | `repak_cli-x86_64-pc-windows-msvc.zip` | 2,022,374 | `6720d602144d75df477a99d5bedb6ea780997546afc335901d4937cafeaa73fa` | `repak.exe` | 4,541,952 | `fcd538e5994b9bb833622d425ae346f4e0692f02d4b0025114a559f9b6286022` |
| repak 0.2.3 | linux-x86_64 | `repak_cli-x86_64-unknown-linux-gnu.tar.xz` | 1,838,060 | `933bdb8e26f34e8fd70ea50201efca39df041de58aa83b1cd6eb83da124a2046` | `repak` | 5,901,808 | `fce30661c951ce56fd2507a44a1e03637e3ea06a1b7cc8035bd62c0b37dd9457` |
| retoc 0.1.5 | windows-x86_64 | `retoc_cli-x86_64-pc-windows-msvc.zip` | 2,854,438 | `cc036b06ad3bdcf7003690b00d82719980c374e48a95bf0654f9959148d263aa` | `retoc.exe` | 7,097,344 | `a145f3557ec60b163ed1b78b2f380232d2753fa30350c8013c98e171db3ae7e7` |
| retoc 0.1.5 | linux-x86_64 | `retoc_cli-x86_64-unknown-linux-gnu.tar.xz` | 16,457,584 | `3c309a4aea0c6d0a5c6ee31b1d1b32768eb86ac67e3a1890d677eabe6ce26b36` | `retoc` | 96,565,120 | `aa649cd8751a212ee946fa9c27f883770a9d67ca8d5f0b0c76ad856f44cf5eab` |

Release URL base: `https://github.com/trumank/<repo>/releases/download/<tag>/<archive>`.

Runtime Oodle library: on Windows both tools self-extract `oo2core_9_win64.dll` next to their
executable at runtime (not present in the upstream archives): **637,952 bytes, SHA-256
`6f5d41a7892ea6b2db420f2458dad2f84a63901c9a93ce9497337b16c195f457`** (identical for repak and
retoc). The tool directory must therefore be writable. On Linux the upstream tarballs contain no
Oodle shared library; Linux binaries were not executed on this Windows host (tar.xz extraction and
binary hashes were verified in Python). Running on Linux CI is an explicit follow-up.

CUE4Parse evaluation DLLs (downloaded for comparison only, cached under
`C:\dgps4-cache\tools\ue5\evaluation\cue4parse\`): `CUE4Parse.dll` 4,469,760 bytes SHA-256
`adc704af1e188e13d178b51cdef45737a574f199112d22e47f373e5099d77d7b`; `CUE4Parse-Conversion.dll`
1,513,472 bytes SHA-256 `0d84c53b8fea7394b7e0a6698015031be378e1027bde29ab6ab269a0369e9ade`.

## Observed results on the shipped build (confirmed)

Original inputs (`tools/ue5/manifests/tools.json` was generated by `doctor --json` on 2026-12-29):

| File (under `C:\dgps4-cache\original\`) | Bytes | SHA-256 |
|---|---|---|
| `PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak` | 592,471,391 | `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb` |
| `PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas` | 390,163,568 | `03a5b87ed0fb7629b01eb1ec83505112cb2949485d56c89b75fd157a1b198d4b` |
| `PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.utoc` | 849,459 | `6a4290fe24af158daa1630ae76bb4a34b855ae01df088b4e911c7aec40ba89e0` |
| `PUKEY_GODDESS_SHOT_TRICK/Content/Paks/global.ucas` | 3,485,872 | `40c9c3bb050cf4eaf2c863e80603dae1b67347465b276fccf5de6bcacef17412` |
| `PUKEY_GODDESS_SHOT_TRICK/Content/Paks/global.utoc` | 842 | `df13f8e852adcf1deefc024e1507c7e576e9f81c246750a4428d9696ff2d6ada` |
| `PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` | 151,393,064 | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` |

### 1. Pak (`repak info/list`)

- 4,633 entries, **0 cooked package entries** (no `.uasset/.umap/.uexp/.ubulk` in the `.pak`).
- `version: V11`, `version major: Fnv64BugFix`, mount `../../../`, `encrypted index: false`,
  `compression: Oodle`, `path hash seed: 0C0D6196`.
- Top-level entries: `Engine` 4,495; `PUKEY_GODDESS_SHOT_TRICK` 138.
- Extensions: `.res` 3438 (Engine ICU `icudt64l`), `.png` 429, `.svg` 345, `.uplugin` 132,
  `.mp4` 85, `.ini` 70, `.locres` 49, `.ufont` 32, `.ttf` 15, `.brk` 12, `.dict` 5, `.icu` 4,
  `.locmeta` 4, `.nrm` 3, `.tps` 3, `.bin` 2, `.stinfo` 2, `.cfu`/`.upluginmanifest`/`.uproject` 1 each.

### 2. IoStore main container (`PUKEY_GODDESS_SHOT_TRICK-Windows.utoc`)

- `container_id: FIoContainerId(d974a3e09175fabc)`, flags `Compressed | Indexed`, TOC version
  `ReplaceIoChunkHashWithIoHash`, header version `Some(SoftPackageReferencesOffset)`,
  compression `[Oodle]`, mount `../../../`.
- **5,970 chunks, 4,201 packages**, listed chunk bytes 1,314,360,749:

| Chunk type | Count | Listed bytes |
|---|---|---|
| `ExportBundleData` | 4,201 | 930,148,641 |
| `BulkData` | 1,162 | 378,507,436 |
| `ShaderCode` | 604 | 5,408,848 |
| `ShaderCodeLibrary` | 2 | 145,184 |
| `ContainerHeader` | 1 | 150,640 |

- Path roots: `PUKEY_GODDESS_SHOT_TRICK` 4,976, `Engine` 389, `(no path)` 605 (604 ShaderCode + 1
  ContainerHeader). Chunks with a path: 5,365. Extensions among those: `.uasset` 4,179,
  `.ubulk` 1,162, `.umap` 22, `.ushaderbytecode` 2.
- Global container (`global.utoc`): 1 chunk, 0 packages — `ScriptObjects`, 3,485,858 bytes,
  `container_id ffffffffffffffff`, no compression.
- `retoc verify`: `verified` for both main and global containers (exit 0).

### 3. Extraction outputs produced by the wrapper

| Step | Output dir | Files | Bytes | Breakdown |
|---|---|---|---|---|
| `extract-loose` | `C:\dgps4-cache\extracted\ue5\loose` | 4,735 | 941,557,302 | `pak/` 4,633 files / 733,145,783 bytes; `tree/` 102 files / 208,411,519 bytes (5 containers + 1 marker skipped) |
| `extract-chunks` | `...\chunks` | 5,365 | 1,308,801,261 | `main/`: `.uasset` 4,179, `.ubulk` 1,162, `.umap` 22, `.ushaderbytecode` 2; `global/`: 0 files |
| `extract-cooked` (default `--version UE5_7 --no-shaders`) | `...\legacy` | 9,565 | 1,315,242,608 | `.uexp` 4,201, `.uasset` 4,179, `.ubulk` 1,162, `.umap` 22, `scriptobjects.bin` 1 (3,485,858 bytes); groups: `Engine` 747, `PUKEY_GODDESS_SHOT_TRICK` 8,817, root 1 |

- `extract-chunks` bytes equal the sum of `ExportBundleData` + `BulkData` + `ShaderCodeLibrary`
  listed bytes (930,148,641 + 378,507,436 + 145,184 = 1,308,801,261). The 604 `ShaderCode` chunks
  and 1 `ContainerHeader` chunk are not materialised as files by `retoc unpack`.
- Raw Zen package magic observed in `chunks/main/.../DA_SkillItemV2_0010.uasset`: `00 00 00 00`
  (Zen package, not legacy). Legacy converted magic in `legacy/.../DA_SkillItemV2_0010.uasset`:
  `c1 83 2a 9e f7 ff ff ff` (`C1 83 2A 9E`, 3,838 bytes + 484-byte `.uexp`).
- `all --out-root C:\dgps4-cache\extracted\ue5 --force` completed all 5 steps in **45.6 s** with
  exit code 0. `list` regenerated byte-identical `inventory.json` (SHA-256
  `5a9c9879a36f21c31d8085f792416a730317079e03b0cb0c39ec4a41bc70e5bf`).

## Findings: version mismatch and limitations

### Engine version evidence conflicts with the task brief (confirmed observation; needs a05 confirmation)

- The shipping executable contains UTF-16LE strings `++UE5+Release-5.8` and
  `++UE5+Release-5.8-CL-58902052`. This contradicts the brief's "UE5.5.6" and
  `docs/PROJECT_CONTEXT.md`'s "UE 5.5.x family; exact version to be confirmed by a05".
- IoStore headers (`ReplaceIoChunkHashWithIoHash`, `SoftPackageReferencesOffset`) are consistent
  with UE 5.6+ heuristics in retoc 0.1.5 (which maps that header version to a UE 5.6 package
  version); retoc 0.1.5 has no `UE5_8` enum (highest is `UE5_7`).
- The wrapper therefore does not assume 5.5.6. `extract-cooked` defaults to explicit
  `--version UE5_7`, the highest version retoc 0.1.5 supports, as a best-effort reader for this
  UE 5.8 build. Exact engine version confirmation remains with `a05`.
- The `.pak` reports `version: V11` via repak 0.2.3, while `docs/PROJECT_CONTEXT.md` mentions
  footer version 12. This is recorded as an observed tool-output discrepancy for `a05`/format
  owners; it does not block extraction because repak reads the pak fully (4,633/4,633 files).

### `retoc to-legacy` shader conversion fails on this build (confirmed blocker, upstream open)

- Full conversion **without** `--no-shaders` (via wrapper `extract-cooked --with-shaders`):
  retoc logs `info: : Extracted 4201 (0 failed) legacy assets ...`, then fails with
  `Error: failed to fill whole buffer`, exit code 1 (wrapper exits 2 and writes no manifest),
  leaving 9,564 files (no `scriptobjects.bin`).
- With `--filter DA_SkillItemV2_0010 --with-shaders`, retoc reports `Extracted 0 shader code
  libraries` and exits 0 because the filter skips shader libraries; this does not mean shader
  conversion works.
- Root cause (upstream, confirmed in retoc issue #72 and source/PRs): UE 5.8 narrowed
  `FFilePackageStoreEntry::ShaderMapHashes` elements from 20-byte `FSHAHash` to 8 bytes without
  bumping the container header version. Open upstream work: issue #72, PR #75 (`UE5_8` engine
  version), PR #86 (detect 8-byte shader map hashes). Building retoc master commit `885a8dae`
  locally still reproduced `failed to fill whole buffer` with shaders enabled and yielded 0/1 on
  single-`.utoc` dry runs. No pinned release supports UE5.8 shader library conversion as of
  2026-12-29.
- Workaround implemented: `extract-cooked` passes `--no-shaders` by default and still converts all
  4,201 packages (0 failed). Raw shader-library files are available from `extract-chunks`
  (`ShaderArchive-Global-PCD3D_SM5-PCD3D_SM5.ushaderbytecode` 107,656 bytes and
  `ShaderArchive-PUKEY_GODDESS_SHOT_TRICK-PCD3D_SM5-PCD3D_SM5.ushaderbytecode` 37,528 bytes).

### `to-legacy` input must be the Paks directory, not a single `.utoc`

- Passing only `PUKEY_GODDESS_SHOT_TRICK-Windows.utoc` makes retoc fail to resolve the
  ScriptObjects chunk (which lives in `global.utoc`), e.g. `Extracted 0 (4201 failed)` in probes.
- Passing the `Content/Paks` directory lets retoc load both containers and succeeds for assets:
  `Extracted 4201 (0 failed)` and `scriptobjects.bin` is written. The wrapper always passes the
  directory.

### Legacy conversion is best-effort, not validated against a UE5.8 editor

- `extract-cooked` uses retoc 0.1.5's UE5.7 package-version reader on UE5.8 data. Output has
  legacy package magic `C1 83 2A 9E` and readable names/data for sampled assets (e.g.
  `DA_SkillItemV2_0010` 3,838-byte `.uasset` + 484-byte `.uexp`), but UE5.8-only package
  semantics are not independently validated by a UE5.8 tool. Downstream tasks (`a05`/`a07`) should
  validate with CUE4Parse or a UE5.8-aware retoc PR before relying on structural details.
- `global.utoc` yields 0 files with `retoc unpack`; its ScriptObjects chunk is materialised as
  `scriptobjects.bin` by `extract-cooked` when `--no-script-objects` is not passed.

### Linux CI not executed here

- `fetch-tools` supports `linux-x86_64` using pinned tarballs; extraction of both Linux tarballs
  and resulting binary SHA-256s were verified in Python on this host, but the Linux binaries were
  not run. Unknown: whether Linux repak/retoc require an externally supplied Oodle shared library.
  Follow-up: run `fetch-tools`, `doctor`, `list`, `verify`, `extract-chunks` on a Linux runner and
  document/provide Oodle library handling if needed.

## Handoff / next steps

- Full listings for peers are in `C:\dgps4-cache\extracted\ue5\inventory\` (`iostore_main_chunks.tsv`
  with 5,970 rows, `iostore_global_chunks.tsv`, `pak_entries.txt`); the committed
  `tools/ue5/manifests/inventory.json` holds counts, byte totals, histograms and samples.
- Extracted artifacts (never commit): `...\loose`, `...\chunks\main` (raw Zen packages + bulk +
  shader bytes), `...\legacy` (legacy packages + `scriptobjects.bin`); each has a `manifest.tsv`.
- Suggested next work: `a05` reconcile engine/pak version evidence; `a07` run CUE4Parse against
  raw chunks / legacy output; CI owners test Linux path and, once retoc PRs #75/#86 merge, bump
  `TOOLS` pins in `extract_original.py` and README and remove the `--no-shaders` default.
