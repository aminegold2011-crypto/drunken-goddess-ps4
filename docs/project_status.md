# Drunken Goddess Reflux PS4 port - canonical project status

Status snapshot: 2026-12-29, based on `origin/main` at commit `5409753` and a board
listing taken at `2026-12-29T10:48Z`. This document is the single source of truth for
what is verified, what is merged, which tools/formats are canonical, and what remains
open. Task reports live in [`../reports/tasks/`](../reports/tasks/).

## 1. Verified facts about the original Windows build

| Fact | Verified value | Evidence |
| --- | --- | --- |
| Engine | **Unreal Engine 5.8** (`++UE5+Release-5.8-CL-58902052` in shipping exe); packages are cooked unversioned and require a `.usmap` generated from the exe | [a01](../reports/tasks/a01.md), [a07](../reports/tasks/a07.md), [b02](../reports/tasks/b02.md) |
| Shipping exe | `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 bytes | [a01](../reports/tasks/a01.md), [tools/ue5/README.md](../tools/ue5/README.md) |
| Legacy `.pak` | **Version 12**, footer magic `0x5A6F12E1`, 592,471,391 bytes; index at offset 592,148,378 / 76,402 bytes; 4,633 entries (590,311,970 stored / 733,145,783 uncompressed); 1,592 Oodle + 3,041 stored; not encrypted; all 4,633 entry SHA-1 hashes verified | [a04](../reports/tasks/a04.md), [a06](../reports/tasks/a06.md), [analysis/pak/README.md](../analysis/pak/README.md) |
| IoStore main container | `.utoc` TOC **v8**, header `0x90`; 5,970 chunks (4,201 ExportBundleData, 1,162 BulkData, 604 ShaderCode, 2 ShaderCodeLibrary, 1 ContainerHeader); 4,201 packages; not encrypted; block BLAKE3 verified | [a02](../reports/tasks/a02.md), [a03](../reports/tasks/a03.md), [a06](../reports/tasks/a06.md), [analysis/iostore/README.md](../analysis/iostore/README.md) |
| IoStore global container | `global.utoc` / `global.ucas`: 1 `ScriptObjects` chunk, 3,485,858 bytes, no directory index | [a02](../reports/tasks/a02.md), [a03](../reports/tasks/a03.md) |
| Directory index | 5,365 indexed files (4,179 `.uasset`, 1,162 `.ubulk`, 22 `.umap`, 2 `.ushaderbytecode`); complete package/chunk map committed | [a03](../reports/tasks/a03.md) |
| Compression | Oodle + stored blocks on both container types; no container encryption. Oodle decoding requires a user-supplied runtime DLL (not committed; `--oodle-dll` / `DG_OODLE_DLL`) | [a06](../reports/tasks/a06.md), [a02](../reports/tasks/a02.md) |
| Typed cooked packages | CUE4Parse `1.2.2.202612` with `GAME_UE5_8` loaded 4,201/4,201 packages (0 failures; 4,179 `.uasset` + 22 `.umap`), 18,404 exports, 47,844 properties; generated `.usmap` SHA-256 `d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de` (not committed) | [a07](../reports/tasks/a07.md) |
| Extraction wrapper | Pinned `repak_cli 0.2.3` + `retoc_cli 0.1.5`; 4,201 packages converted to legacy with `--no-shaders`; shader-library `to-legacy` fails on UE 5.8 (`failed to fill whole buffer`) | [a01](../reports/tasks/a01.md), [tools/ue5/README.md](../tools/ue5/README.md) |
| Gameplay asset inventory | 406 DataAsset/DataTable-like rows under `/Game/Bacchus`: 257 `gameplay_data` + 149 `other_dataasset_derived`; 401 DataAsset-derived rows match a07; 5 representative assets decoded with real typed values | [b02](../reports/tasks/b02.md), [analysis/gameplay/data_assets.json](../analysis/gameplay/data_assets.json) |
| EventScript inventory | 217 cooked assets (189 `/Game/Bacchus/EventScript` + 28 related); 126 `CBS_ScriptAsset` scripts with 3,057 ordered top-level command/comment nodes, 3,364 nested subobjects | [b04](../reports/tasks/b04.md), [analysis/gameplay/event_scripts.json](../analysis/gameplay/event_scripts.json) |
| Movies | 85 MP4 files in the legacy `.pak`, 484,012,981 bytes, 354.183 s; all H.264 (`avc1`) yuv420p; 66 are 2560x1440 Main@L5.0 and need 1080p/L4.2 transcoding, 18 can be copied, 1 needs faststart remux | [e04](../reports/tasks/e04.md), [analysis/video/extracted_manifest.json](../analysis/video/extracted_manifest.json) |
| Original file hashes | Shipping exe `9c657b78...`, pak `5ce71aed...`, ucas `03a5b87e...`, utoc `6a4290fe...`, global.ucas `40c9c3bb...`, global.utoc `df13f8e8...` | [tools/ue5/README.md](../tools/ue5/README.md), [a06](../reports/tasks/a06.md) |

## 2. Work integrated on `origin/main`

28 task reports are present in `reports/tasks/` at commit `5409753`:

| Area | Tasks merged to `main` | Key deliverables / verified results |
| --- | --- | --- |
| Original extraction & format analysis | [a01](../reports/tasks/a01.md), [a02](../reports/tasks/a02.md), [a03](../reports/tasks/a03.md), [a04](../reports/tasks/a04.md), [a06](../reports/tasks/a06.md), [a07](../reports/tasks/a07.md) | `tools/ue5/` extraction wrapper + parser/probe; `tools/iostore/` TOC/package-index tools; `tools/ue5/cue4parse_probe/`; committed derived manifests under `analysis/iostore`, `analysis/pak`, `analysis/gameplay/asset_probe.json` and `tools/ue5/manifests/` |
| Gameplay data analysis | [b02](../reports/tasks/b02.md), [b04](../reports/tasks/b04.md) | `analysis/gameplay/data_assets.json` (406 rows, typed reps), `analysis/gameplay/event_scripts.json` (217 assets); `tools/gameplay/data_asset_census.py`, `tools/ue5/data_asset_dump/`, `tools/ue5/event_scripts_inventory.py` |
| PS4 platform, toolchain & CI | [c02](../reports/tasks/c02.md), [c04](../reports/tasks/c04.md), [c05](../reports/tasks/c05.md), [c06](../reports/tasks/c06.md), [c11](../reports/tasks/c11.md) | OpenGNM eval; OpenOrbis v0.5.4 host ELF->fSELF->GP4->fake-PKG pipeline (28/28 `pkg_validate`); runtime constraints baseline; renderer plan (ps4-kit RADV Vulkan primary, OpenGNM+PSBC first-light/fallback; host 10/10 checks, frame hash `0x945eafb44e6ba8ad`, PS4 frame not proven); pinned PS4 CI workflow |
| PS4 asset/audio/video/device planning | [c08](../reports/tasks/c08.md), [c09](../reports/tasks/c09.md), [c10](../reports/tasks/c10.md), [c12](../reports/tasks/c12.md) | `dg.asset-manifest/1` schema + validator (20/20 selftests); video plan (720p H.264/AAC derived pack, FFmpeg software decode, VideoOut/AudioOut); audio plan (`libSceAudioOut`, 71/71 + 10/10 NID checks); device-testing helpers (31/31 offline selftests; no hardware run) |
| Runtime C++ core (host-tested) | [d01](../reports/tasks/d01.md), [d02](../reports/tasks/d02.md), [d03](../reports/tasks/d03.md), [d04](../reports/tasks/d04.md), [d06](../reports/tasks/d06.md), [d07](../reports/tasks/d07.md), [d08](../reports/tasks/d08.md), [d09](../reports/tasks/d09.md), [d11](../reports/tasks/d11.md) | CMake skeleton + 19 CTest cases; platform abstraction (296 checks); canonical `.dgpack` v1.0 reader/tool (17,648 C++ checks, 4/4 CTest); renderer API + software/null backend (468 checks); audio mixer + WAV backend (147,751 checks); input abstraction + Steam Input manifest (35 C++ / 9 Python tests); state stack + headless loop (33 tests); save/settings persistence (19 tests / 514 checks); video abstraction + DGFV (1,118 checks) |
| Format provenance | [d12](../reports/tasks/d12.md) | Superseded prototype spec; retained at [docs/formats/converted_assets.md](formats/converted_assets.md) for provenance only |
| Video extraction | [e04](../reports/tasks/e04.md) | `tools/video/extract_videos.py`, `analysis/video/extracted_manifest.json` (85 movies, 484,012,981 bytes) |

### Board-done but not yet merged to `main` (as of snapshot)

These tasks are marked `done` on the fleet board, but their commits/reports were not on
`origin/main` at `5409753`; re-check before depending on them:

- `b08` save data, settings and persistence clues
- `b15` boot and startup sequence trace from binary/strings
- `c07` DualShock 4 mapping and PS4 input implementation plan
- `d05` 2D UI and TrueType/font atlas renderer
- `d10` localization/text formatting runtime
- `e01` texture extraction pipeline (all game textures)

## 3. Canonical formats, tools and commands

Run commands from the repository root. Original-game paths assume
`python bin\ps4-fetch.py ensure` has populated `C:\dgps4-cache\original\`. Never
commit original files or extraction outputs.

### Original extraction and container tooling

```powershell
python bin\ps4-fetch.py ensure
python tools\ue5\extract_original.py fetch-tools
python tools\ue5\extract_original.py doctor --json tools\ue5\manifests\tools.json
python tools\ue5\extract_original.py all --out-root C:\dgps4-cache\extracted\ue5
python tools\ue5\extract_original.py verify
```

- Legacy pak parser (v12): `python tools\ue5\pak_legacy_parser.py` (add `--no-write`
  to validate without rewriting `analysis/pak/`).
- Decompression/encryption probe: `python tools\ue5\decompress_probe.py probe-pak <pak>`
  and `python tools\ue5\decompress_probe.py probe-iostore <utoc> --oodle-dll <dll>`
  (`--verify-hashes` for full BLAKE3/SHA-1 verification); subcommands also include
  `extract-pak`, `extract-iostore`, `self-test`.
- IoStore TOC census: `python tools\iostore\utoc_parser.py census --paks-dir <Paks> --out-dir analysis\iostore --verify-raw-hashes`;
  selftest: `python tools\iostore\utoc_parser.py selftest`.
- Package/chunk directory index: `python tools\iostore\package_index.py` (rewrites
  `analysis/iostore/` artifacts); verifier: `python tools\iostore\verify_package_index.py`.
- Typed schema probe: `powershell -ExecutionPolicy Bypass -File tools\ue5\cue4parse_probe\run.ps1`
  (Windows + .NET 10+; writes `analysis/gameplay/asset_probe.json`).
- DataAsset census: `python tools\gameplay\data_asset_census.py --oodle-dll <dll> --out analysis\gameplay\data_assets.json`
  (optional `--probe-json` / `--typed-reps`); typed dumper:
  `dotnet run --project tools\ue5\data_asset_dump -c Release -- --paks <Paks> --out <json>`.
- EventScript inventory: `python tools\ue5\event_scripts_inventory.py --oodle-dll <dll> --output analysis\gameplay\event_scripts.json`.
- Video extraction: `python tools\video\extract_videos.py --pak <pak> --out-dir C:\dgps4-cache\analysis\video --manifest analysis\video\extracted_manifest.json`
  (use `--help` for ffprobe/manifest options).

### Canonical converted runtime asset format

- **`.dgpack` v1.0 is the canonical converted-asset container** (task `d03`):
  spec [docs/formats/dgpack.md](formats/dgpack.md), C++ reader [`src/assets/`](../src/assets/),
  Python tool [`tools/assets/dgpack.py`](../tools/assets/dgpack.py), deterministic fixture
  [`tests/fixtures/dgpack/`](../tests/fixtures/dgpack/) and tests.
- The earlier d12 chunked format ([docs/formats/converted_assets.md](formats/converted_assets.md))
  is **superseded provenance only**; do not build new code or assets against it.
- `tools/ps4/validate_asset_manifest.py` validates the `dg.asset-manifest/1` manifest
  contract defined in [docs/ps4/asset_pipeline.md](ps4/asset_pipeline.md) and
  [docs/ps4/asset_manifest.schema.json](ps4/asset_manifest.schema.json).

```powershell
python tools\assets\make_fixture.py --check tests\fixtures\dgpack
python tools\assets\test_dgpack.py --fixture-dir tests\fixtures\dgpack
python tools\assets\dgpack.py verify tests\fixtures\dgpack\sample.dgpack --json
powershell -NoProfile -ExecutionPolicy Bypass -File tools\assets\build_and_test.ps1
python tools\ps4\selftest_validate_asset_manifest.py
python tools\ps4\validate_asset_manifest.py docs\ps4\examples\asset_manifest.example.json
```

No full converted game-asset `.dgpack` bundle exists yet; extraction/conversion
tasks (for example `e02`, `e03`, `e05`, `e06`, `e07`, `e08`, `e10`, `e11`) are still
pending or in flight.

### Host runtime builds and tests

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build_host.ps1 -Clean -Config Release -CxxStandard 20
```

Root CMake currently builds the skeleton (`dg_core`), platform layer (`src/platform/`),
asset reader (`src/assets/`), renderer (`src/render/`) and core state stack (`src/`).
Standalone module test entry points (pending root CMake integration via `i01`):

```powershell
python tools\input\run_tests.py
python tools\save\run_host_tests.py --clean
python tools\video\dgfv.py --help
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build_core_state.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build_video_host.ps1
```

Audio (`src/audio/`): configure/build standalone with CMake/Ninja; see
[docs/audio/PS4_AUDIO_BACKEND.md](audio/PS4_AUDIO_BACKEND.md) and
[d06](../reports/tasks/d06.md). Renderer host helper: `scripts/build_render_host.ps1`.

### PS4 CI, packaging and device helpers

- PS4 CI uses **OpenOrbis v0.5.4** (`OPENORBIS_VERSION: "v0.5.4"`, archive SHA-256
  `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`) in
  [`.github/workflows/build-ps4.yml`](../.github/workflows/build-ps4.yml), with
  `scripts/ps4/ci/install-openorbis-ci.sh`, `scripts/ps4/ci/build-ps4-samples.sh` and
  `scripts/ps4/ci/validate-workflow.py` (requires PyYAML).
- Packaging: [docs/ps4/packaging.md](ps4/packaging.md), `scripts/ps4/build_pkg.py`
  (`sfo`, `gp4`, `package` subcommands).
- Device testing: [docs/ps4/device_testing.md](ps4/device_testing.md),
  `scripts/ps4/device/` (`ps4_probe.py`, `ps4_payload.py`, `ps4_ftp.py`,
  `ps4_log_capture.py`, `ps4debug_probe.py`, `evidence_manifest.py`);
  offline selftest: `python scripts\ps4\device\selftest.py`.
- Renderer plan: [docs/ps4/renderer_plan.md](ps4/renderer_plan.md) (task `c06`).
- Audio plan: [docs/ps4/audio_backend.md](ps4/audio_backend.md) and
  [docs/audio/PS4_AUDIO_BACKEND.md](audio/PS4_AUDIO_BACKEND.md) (tasks `c10`, `d06`).
- Video plan: [docs/ps4/video_playback.md](ps4/video_playback.md) (task `c09`).
- Input: [docs/input_architecture.md](input_architecture.md),
  [docs/input_ps4_hookup.md](input_ps4_hookup.md), `data/input/steaminput_manifest.json`.
- Persistence: [docs/architecture/persistence.md](architecture/persistence.md).
- Platform: [docs/architecture/platform.md](architecture/platform.md).

## 4. Open blockers and next tasks

### Verified blockers / gaps

- **No physical PS4 test console is available** in the fleet. Therefore: PS4
  first-frame rendering is not proven (`c06`), fake-PKG install/launch is unverified
  (`c04`), PS4 hardware telemetry/services are unrun (`c12`), and PS4 video/audio
  output behavior is unverified (`c09`, `c10`). Test steps and confirmation items are
  documented in [docs/ps4/device_testing.md](ps4/device_testing.md).
- **PS4 CI workflow has not executed on a real runner**: `workflow_dispatch` needs the
  workflow on the default branch and runner concurrency was saturated (`c11`). Host
  proof of the pinned toolchain/pipeline exists (`c04`, `c11`), but no hosted
  `build-ps4.yml` run has completed.
- **Shader/PSBC path is incomplete**: `retoc to-legacy` cannot convert UE 5.8 shader
  libraries (`a01`), PSBC was not built on the Windows host (`c06`), OpenGNM host
  tests had 4 failing suites (`c06`), and `.sb` emission is scripted but unrun.
- **Actual converted assets are not yet built**: only the `.dgpack` v1.0 reader/tool
  and synthetic fixtures are verified (`d03`); full texture/audio/localization/data
  conversion and a real `.dgpack` game bundle await the extraction/pipeline tasks.
  Only 5 representative DataAssets have typed dumps so far (`b02`).
- **Derived PS4 movie pack is not yet built**: e04 extracted and inventoried all 85
  originals; the 720p H.264/AAC derived pack and manifest are pending (`e10`), as is
  the PS4 video decode/render backend (`s05`).
- **Root CMake does not yet build audio/input/save/video libraries**; integration into
  the root build and Linux host CI is tracked by `i01`.
- **Documentation follow-up**: [docs/ps4/runtime_constraints.md](ps4/runtime_constraints.md)
  line 3 still mentions the earlier engine-version assumption; it was intentionally
  left untouched in `e12` and should be corrected by its owner/next integrator.

### Board next work (snapshot `2026-12-29T10:48Z`)

Board totals: 89 tasks - 34 done, 44 claimed/in progress, 11 open. Open tasks ready for
claiming: `g01`-`g05` (gameplay rules, scoring/difficulty, search mode, Fam/trick
runtime, audio cue controller), `r01`-`r03`, `r05`, `r06` (runtime vertical slice,
EventScript VM, gameplay data/rules, localization runtime, UI runtime), `s06` (PS4
renderer backend). Claimed/in-flight work includes the remaining `a*`, `b*`, `c01`,
`c03`, `e*`, `i01`, `i02`, `q01`, `q02`, `r04`, `r07`, `r09`, `s02`-`s05`, `s07` and
`g06` tasks. Check the live board with `python bin\fleet-board.py list --json`.
