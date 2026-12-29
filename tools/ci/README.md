# Unified repository verification (`tools/ci/validate_repo.py`)

`validate_repo.py` is the single host-runnable quality gate for this repository.
It runs every committed checker/test that works without original game files,
validates repository-wide invariants (Python syntax, JSON, Markdown reports,
workflow invariants, fleet PowerShell scripts), and skips checks that need
originals, Windows, PowerShell or optional third-party packages with an explicit
`[SKIP]` reason. It exits non-zero only when a check reports `[FAIL]`.

## Usage

From the repository root (or anywhere via the wrappers):

```powershell
python tools\ci\validate_repo.py                    # full suite (static + Python + native C++)
python tools\ci\validate_repo.py --quick            # skip native C++ CMake/CTest suites
python tools\ci\validate_repo.py --list             # list check ids/categories
python tools\ci\validate_repo.py --json-out build\verify-repo\report.json
```

```powershell
pwsh -NoProfile -File tools\ci\validate_repo.ps1
powershell -ExecutionPolicy Bypass -File tools\ci\validate_repo.ps1 --quick
```

```sh
sh tools/ci/validate_repo.sh
sh tools/ci/validate_repo.sh --quick
```

Options:

| Option | Effect |
| --- | --- |
| `--root DIR` | Repository root override (default: two levels above the script). |
| `--quick` | Skip the five native C++ suites; static and Python checks still run. |
| `--build-dir DIR` | Directory for native build trees (default: `<root>/build/verify-repo`). |
| `--clean` | Delete the build directory before running native suites. |
| `--json-out FILE` | Write machine-readable results (`dgps4.validate-repo.v1`). |
| `-v`, `--verbose` | Print captured output (last 20 lines) for passing checks too. |
| `--list` | List all check ids, categories and descriptions, then exit. |

Exit codes: `0` when no check failed (expected `SKIP`s are allowed), `1` when any
check failed, `2` for an invalid `--root`.

## Checks

### Static and repository-wide gates

| Check | What it verifies |
| --- | --- |
| `py-compile` | `py_compile` (via `py_compile.compile`, temp `.pyc` outside the repo) on every `.py` file in the repository: `tools/`, `scripts/`, `agent-kit/`, `src/render/ps4/scripts/` (build/out/cache dirs excluded). |
| `json-files` | Every `.json` and `.jsonl` file in the repository (tracked or untracked, excluding `build/`, `out/`, cache and VCS directories) parses as UTF-8 JSON; JSONL record counts are reported. Includes `analysis/**` artifacts, manifests, schemas and `board/tasks.json`. |
| `markdown-reports` | Report gate on `reports/tasks/*.md` (>= 900 bytes, headings `## Summary`, `## Findings`, `## Changes`, `## Verification`, `## Handoff / Next steps`, no unchecked `- [ ]`) and `reports/helpers/*.md` (>= 400 bytes, `## Summary` + `## Verification`, no unchecked boxes); extends the delivery gate in `agent-kit/bin/fleet-board.py` with the two extra headings required by `AGENTS.md`. |
| `workflow-validator` | `scripts/ps4/ci/validate-workflow.py` on `.github/workflows/build-ps4.yml`. SKIPs when PyYAML is not installed (`pip install pyyaml`); the CI job installs PyYAML in a venv. |
| `ps-scripts-pwsh` | `scripts/windows-rdp/validate-scripts.ps1` under PowerShell 7 (`pwsh`): parses all 9 fleet `.ps1` scripts, compiles `agent-kit` helpers and validates `board/tasks.json`. SKIPs when `pwsh` is absent. |
| `ps-scripts-winps51` | Same script under Windows PowerShell 5.1 with `-SkipPython`. SKIPs on non-Windows hosts. |

### Python checkers and self-tests (no originals required)

| Check | Command / coverage |
| --- | --- |
| `dgpack-unittest` | `python tools/assets/test_dgpack.py --fixture-dir tests/fixtures/dgpack` |
| `dgpack-fixture-check` | `python tools/assets/make_fixture.py --check tests/fixtures/dgpack` |
| `dgpack-verify-fixture` | `python tools/assets/dgpack.py verify tests/fixtures/dgpack/sample.dgpack` |
| `asset-manifest-selftest` | `python tools/ps4/selftest_validate_asset_manifest.py` (c08 validator, 20 checks) |
| `asset-manifest-example` | `python tools/ps4/validate_asset_manifest.py docs/ps4/examples/asset_manifest.example.json` |
| `audio-nid-verify` | `python tools/audio/verify_ps4_audio_nids.py` |
| `iostore-utoc-selftest` | `python tools/iostore/utoc_parser.py selftest` (BLAKE3-160 vectors) |
| `decompress-probe-selftest` | `python tools/ue5/decompress_probe.py self-test` (22 checks) |
| `input-manifest-unittest` | `python tools/input/test_extract_manifest.py` (real-cache tests self-skip without originals) |
| `device-helper-selftest` | `python scripts/ps4/device/selftest.py` (31 loopback checks, no PS4 needed) |

### Original-cache-dependent verifiers (skip if the cache is absent)

These run automatically when the files are present (for example on a fleet
worker with `C:\dgps4-cache\original`); in CI they report `[SKIP]` with the
missing prerequisite and do not fail the run.

| Check | Command | Prerequisite |
| --- | --- | --- |
| `steaminput-manifest-check` | `extract_steaminput_manifest.py --steaminput-dir <dir> --check` | original `Config/SteamInput/game_actions_4150720.vdf` |
| `iostore-package-index-verify` | `verify_package_index.py --paks-dir <paks>` | original main + global `.utoc/.ucas` |
| `pak-legacy-parse` | `pak_legacy_parser.py --pak <pak> --no-write` | original `PUKEY_GODDESS_SHOT_TRICK-Windows.pak` |
| `video-extract-verify` | `extract_videos.py --verify-only --no-decode-check --out-dir <dir>` | extracted video cache (`C:\dgps4-cache\analysis\video` or `$DGPS4_CACHE/analysis/video`) |
| `video-repak-crosscheck` | `verify_with_repak.py --pak <pak>` | `pip install repak` + original `.pak` |
| `opengnm-evaluate` | `evaluate_opengnm.py --cache-dir <cache>` | cloned third-party OpenGNM repos (`DG_THIRD_PARTY_DIR`) |

`DG_ORIGINAL_CACHE` overrides the default original-cache root
(`C:\dgps4-cache\original`).

### Native C++ host suites

All five require `cmake`, `ctest` and a C++ compiler on `PATH`; otherwise they
report `[SKIP]`. `--quick` skips them. Build trees live in the ignored
`build/verify-repo/` directory (or `--build-dir`).

| Check | Build / test target | Coverage |
| --- | --- | --- |
| `cpp-top-level-tests` | root `CMakeLists.txt`: configure + build + `ctest` | 31 CTest entries: core/state (d01/d08), platform (d02), dgpack (d03), renderer (d04) |
| `cpp-audio-tests` | `src/audio`: configure + build + `ctest` | d06 mixer/WAV host tests (1 CTest, 11 internal tests) |
| `cpp-video-tests` | `tests/video`: configure + build + `ctest` | d11 DGFV codec host tests (1 CTest, 1118 checks) |
| `cpp-save-tests` | `tools/save/run_host_tests.py --build-dir ... --config Release` | d09 persistence tests (1 CTest + direct run, 19 tests / 514 checks) |
| `cpp-input-tests` | `tools/input/run_tests.py --skip-python` | d07 input library C++ tests (35 tests / 1507 checks) |

`tools/input/test_extract_manifest.py` (Python) is run separately as
`input-manifest-unittest`; the input runner is invoked with `--skip-python` to
avoid duplicating it.

## Not run (generators / external tooling)

The following committed tools are generators or require external tools/game
data and are intentionally not part of the automated gate:

- `tools/assets/dgpack.py pack/extract`, `tools/assets/make_fixture.py` without
  `--check` (the checked-in fixture and `--check` mode are verified).
- `tools/gameplay/data_asset_census.py` (needs original containers + an Oodle
  runtime DLL), `tools/iostore/package_index.py` (writes `analysis/iostore/`),
  `tools/ps4/collect_runtime_inputs.py`, `tools/ue5/extract_original.py`
  (downloads repak/retoc and extracts originals), `tools/ue5/event_scripts_inventory.py`,
  `tools/video/extract_videos.py` without `--verify-only`, `scripts/ps4/build_pkg.py`
  (needs OpenOrbis tools), `scripts/ps4/opengnm/evaluate_opengnm.py` with
  `--clone-missing` (network), `scripts/fleet/gen-windows-rdp-workflow.py`
  (writes workflow files), and `tools/video/dgfv.py` (format tool exercised by
  the C++ video suite).
- PS4 hardware/toolchain build (`scripts/ps4/ci/build-ps4-samples.sh` in
  `.github/workflows/build-ps4.yml`) requires the OpenOrbis Linux toolchain and
  stays in that workflow.

## CI

`.github/workflows/validate-repo.yml` runs this gate on `ubuntu-latest` for
pushes to `main`, pull requests and manual dispatches. It checks out the repo
with the pinned `actions/checkout` commit, creates a temporary venv with PyYAML
so `workflow-validator` runs, and executes `tools/ci/validate_repo.py`. On Linux
the Windows PowerShell checks are reported as `[SKIP]`, and checks that need
`C:\dgps4-cache\original` are reported as `[SKIP]`; all static, Python and native
C++ checks run.

## Adding a check

Add a `Check(id, category, description, fn)` entry to `build_checks()` in
`tools/ci/validate_repo.py`. Each function returns a `CheckResult` with status
`PASS`, `FAIL` or `SKIP`; use `_cmd_check(...)` for subprocess checkers and
return an explicit `SKIP` reason when a prerequisite is unavailable. Keep new
checks deterministic, offline (no network/originals unless guarded by the
original-cache detection) and keep committed outputs small.
