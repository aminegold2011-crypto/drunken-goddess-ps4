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
| `--quick` | Skip the six native C++ suites; static and Python checks still run. |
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
| `asset-pipeline-gate` | `python tools/assets/check_asset_pipeline.py [--no-cpp]`: committed `dg.asset-fragment/1` / `dg.asset-manifest/1` metadata (schema, canonical paths, per-type `meta`, alignment/codec/storage/stream/deps policy), deterministic two-build comparison for runtime-generated all-types stand-ins + committed `tests/fixtures/manifest_builder/` fixtures (byte-identical manifests/packs/loose files, `--verify`, validator, independent budget/pack-index checks, deterministic repack), C++ `dgpack_probe` vs Python reader cross-check (`--no-cpp` / SKIPs without cmake/C++ toolchain), and offline x-task compiler selftests (`tests/assets/test_convert_*.py`, `tools/assets/selftest_*.py` / `*_selftest.py`). |
| `asset-pipeline-unittest` | `python tests/assets/test_check_asset_pipeline.py -v` (gate metadata/policy unit tests) |
| `build-manifest-unittest` | `python tests/assets/test_build_manifest.py -v` (18 synthetic builder/validator tests) |
| `dgpack-unittest` | `python tools/assets/test_dgpack.py --fixture-dir tests/fixtures/dgpack` |
| `dgpack-fixture-check` | `python tools/assets/make_fixture.py --check tests/fixtures/dgpack` |
| `dgpack-verify-fixture` | `python tools/assets/dgpack.py verify tests/fixtures/dgpack/sample.dgpack` |
| `manifest-builder-fixtures` | `python tools/assets/check_manifest_builder_fixtures.py --check` (10 deterministic synthetic `.bin` payloads + 8 fragments + 3 source JSONs, 21 files / 16,250 B) |
| `evidence-validator-tests` | `python tools/rev/test_validate_evidence.py -v` (39 tests: schema/source/confidence/hash validation, ledger discovery, report citation + uncited-claim warnings, strict mode, deterministic scan; optional `jsonschema` cross-check SKIPs when absent) |
| `evidence-ledgers` | `python tools/rev/validate_evidence.py check --quiet` (validates `dgps4.evidence-ledger.v1` ledgers under `analysis/**` and repo-relative artifact SHA-256 hashes; fails on malformed/duplicate ledgers and broken/malformed `[ev:...]` report citations; uncited-claim warnings are reported in the detail line but non-fatal for legacy reports) |
| `repo-hygiene-tests` | `python tools/ci/test_audit_repo.py` (unit tests + injected tree integration incl. new wave3 directories) |
| `repo-hygiene-audit` | `python tools/ci/audit_repo.py --json` (tree + full git history, requires non-shallow checkout for history) |
| `asset-manifest-selftest` | `python tools/ps4/selftest_validate_asset_manifest.py` (c08 validator, 20 checks) |
| `asset-manifest-example` | `python tools/ps4/validate_asset_manifest.py docs/ps4/examples/asset_manifest.example.json` |
| `audio-nid-verify` | `python tools/audio/verify_ps4_audio_nids.py` |
| `iostore-utoc-selftest` | `python tools/iostore/utoc_parser.py selftest` (BLAKE3-160 vectors) |
| `decompress-probe-selftest` | `python tools/ue5/decompress_probe.py self-test` (22 checks) |
| `input-manifest-unittest` | `python tools/input/test_extract_manifest.py` (real-cache tests self-skip without originals) |
| `device-helper-selftest` | `python scripts/ps4/device/selftest.py` (31 loopback checks, no PS4 needed) |

### Evidence ledger and report citation gate (p76)

`tools/rev/validate_evidence.py` (stdlib only) implements the evidence contract
documented in `docs/rev/evidence_schema.md`: schema
`docs/rev/evidence_ledger.schema.json` (`dgps4.evidence-ledger.v1`), ledger
discovery under `analysis/**` (`*.evidence.json`, `analysis/evidence/**`, or
top-level `schema: dgps4.evidence-ledger.v1`), SHA-256 verification of
repo-relative `artifact`/`artifact_sha256` pairs, and Markdown report citation
checking (`[ev:<ledger_id>#<claim_id>]`, or `[ev:<claim_id>]` with
`<!-- evidence-ledger: analysis/...evidence.json -->`). Ledger schema/semantic
errors, duplicate ledger ids and broken/malformed citations fail the
`evidence-ledgers` check. Claim-like report lines without citations
(`strong-token` and `findings-section` heuristics) are reported as warnings and
counted in the check detail; they only fail with `--strict-reports` (or
`report --strict`) while the legacy report corpus is migrated. The committed
snapshot `analysis/evidence/lint_baseline.json` (`dgps4.evidence-scan.v1`, written
by `validate_evidence.py scan --json-out ...`) records 248 legacy analysis JSON
artifacts (24 migration candidates) and per-report citation/warning stats; see
`docs/rev/evidence_schema.md` section 6 for the migration plan.

```powershell
python tools\rev\validate_evidence.py check --quiet            # same command as evidence-ledgers
python tools\rev\validate_evidence.py check --strict-reports   # promote uncited warnings to failures
python tools\rev\validate_evidence.py report reports\tasks\p76.md --strict
python tools\rev\validate_evidence.py scan --json-out analysis\evidence\lint_baseline.json
python tools\rev\validate_evidence.py hash analysis\gameplay\extracted\data\drinks.json
```

The gate is wired into `tools/ci/validate_repo.py` (`build_checks()`), so the
existing `.github/workflows/validate-repo.yml` job runs it with no workflow
edits. Ledger `verification.command` strings are never executed by CI.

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

All six require `cmake`, `ctest` and a C++ compiler on `PATH`; otherwise they
report `[SKIP]`. `--quick` skips every check in the `native` category. Build
trees live in the ignored `build/verify-repo/` directory (or `--build-dir`).

| Check | Build / test target | Coverage |
| --- | --- | --- |
| `cpp-top-level-tests` | root `CMakeLists.txt`: configure (`-DDG_CXX_STANDARD=20 -DDG_BUILD_TESTS=ON`) + build + `ctest` | All 16 wave2/wave3 module groups, 99 CTest entries, configured-standard check and CTest inventory verified via `tools/ci/host_test_inventory.py` |
| `cpp-top-level-tests-cxx17` | root `CMakeLists.txt`: configure (`-DDG_CXX_STANDARD=17 -DDG_BUILD_TESTS=ON`) + build + `ctest` | Same 16 module groups / 99 CTests built and executed under C++17 with the inventory verified |
| `cpp-audio-tests` | `src/audio`: configure + build + `ctest` | d06 mixer/WAV host tests (4 CTests) |
| `cpp-video-tests` | `tests/video`: configure + build + `ctest` | d11 DGFV codec host tests (2 CTests) |
| `cpp-save-tests` | `tools/save/run_host_tests.py --build-dir ... --config Release` | d09 persistence tests (31 tests / 1186 checks) |
| `cpp-input-tests` | `tools/input/run_tests.py --skip-python` | d07 input library C++ tests (52 tests / 2230 checks) |

The root check covers platform (d02), dgpack/assets (d03), render (d04),
ui (d05), audio (d06), input (d07), core/boot runtime (d01/d08), save (d09),
text (d10), video (d11), story, gameplay (r03/g04), replay (r07), avsync (r09)
and the integrated vertical slice. `tools/ci/host_test_inventory.py` is shared
with `.github/workflows/build-host.yml`: on both Linux GCC and Windows MSVC it
checks that `CMakeCache.txt` has the requested `DG_CXX_STANDARD` and that every
required module test is registered in CTest (16 modules, 99 tests), so a
missing `add_subdirectory` or dropped CTest fails the job before CTest runs.

Failure output printed by `validate_repo.py` is filtered to failing test /
compiler / CMake diagnostics (including MSVC `error C####`/`LNK####`, GCC
`error:`/`undefined reference`, CTest failure summaries and stage markers)
plus the tail of captured output.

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
with the pinned `actions/checkout` commit and `fetch-depth: 0` (full history is
required by the repository hygiene audit), creates a temporary venv with PyYAML
so `workflow-validator` runs, and executes `tools/ci/validate_repo.py`. On Linux
the Windows PowerShell checks are reported as `[SKIP]`, and checks that need
`C:\dgps4-cache\original` are reported as `[SKIP]`; all static, Python (including
`repo-hygiene-tests`, `repo-hygiene-audit` and `manifest-builder-fixtures`) and
native C++ checks run. `.github/workflows/build-host.yml` also runs
`tools/assets/check_asset_pipeline.py` directly in both the Linux GCC and
Windows MSVC jobs, so the asset pipeline gate is exercised even when only
`build-host` is dispatched. Each `build-host` job also runs
`tools/ci/host_test_inventory.py` before CTest to confirm the configured
`DG_CXX_STANDARD` and that all required module tests are registered.

## Adding a check

Add a `Check(id, category, description, fn)` entry to `build_checks()` in
`tools/ci/validate_repo.py`. Each function returns a `CheckResult` with status
`PASS`, `FAIL` or `SKIP`; use `_cmd_check(...)` for subprocess checkers and
return an explicit `SKIP` reason when a prerequisite is unavailable. Keep new
checks deterministic, offline (no network/originals unless guarded by the
original-cache detection) and keep committed outputs small.

## CI repository hygiene audit (`tools/ci/audit_repo.py`)

`audit_repo.py` enforces the clean-room port's repository hygiene policy with
only the Python standard library. It audits the committed/working tree and git
history for:

- **Forbidden original game artifacts** — UE/IoStore packages, cooked assets,
  executables, audio/video/images/fonts, archives, raw frame containers, PS4
  packages and credential material (`.exe/.dll/.pak/.ucas/.utoc/.wav/.wem/
  .ogg/.mp3/.mp4/.png/.ttf/.otf/.uasset/.uexp/.ubulk/...`). A small explicit
  allowlist of deterministic synthetic fixtures/renderer goldens is permitted
  (pinned by SHA-256 and size cap).
- **Secret-like literals** — GitHub/AWS/Slack/Google/OpenAI/Anthropic/Tailscale/
  Stripe/GitLab/npm/PyPI/Docker tokens, private-key blocks, JWTs, URL-embedded
  credentials, literal bearer tokens, literal credential assignments and
  non-empty `password:` YAML input defaults. Reported values are always redacted.
- **Oversized files** — files/blobs larger than the configured threshold
  (default `5 MiB` = `5,242,880` bytes) are violations. The pre-q05 monolithic
  `analysis/extraction/manifest.jsonl` blob (10,406,847 bytes) is pinned as an
  immutable historical oversize exemption (`HISTORICAL_OVERSIZE_EXEMPTIONS`,
  exact blob SHA + path + size); its replacement is the three-part
  `manifest.part-000..002.jsonl` split whose concatenation is byte-identical.
- **iOS-port references** — flags iOS/Swift/Objective-C/Xcode project paths,
  extensions, bundle directories and strong code markers in text; explicit
  clean-room prohibition statements in docs/reports, `std::ios`, Unreal
  `engine.json` `"IOS"` metadata and `Mac/iOS` third-party comments are
  distinguished and allowed. The scanner/test sources themselves are exempt
  from self-scanning.
- **Generated/cache artifacts** — tracked `__pycache__`, `.pyc`, logs, temp/backup
  files, coverage/test results, CMake caches, `.NET` `obj/` and `bin/Debug` /
  `bin/Release` outputs, IDE/OS metadata, virtualenvs and `node_modules` are
  violations.
- **Board/report invariants** — `board/tasks.json` must have the expected
  top-level keys, unique `[a-z][0-9]{2}` task ids, required non-empty fields,
  valid area/priority/dependency references and `reports/tasks/<id>.md` report
  paths. Every present task report (`>= 900 B`, required headings, no unchecked
  `- [ ]`), helper report (`>= 400 B`, `Summary` + `Verification`) and
  non-Markdown attachment (must be referenced by a sibling report) is checked.
- **Line endings / `.gitattributes`** — the root `.gitattributes` must retain
  `* text=auto eol=lf`, `tests/fixtures/** -text`, `*.dgpack -text` and
  `*.ppm -text`; tracked text files not marked `-text`/allowlisted must be LF
  (no CR/CRLF).
- **`.gitignore` coverage** — verifies that the root `.gitignore` actually
  ignores representative paths for every forbidden extension, original dump
  directory (`original/`, `dgps4-cache/`), runtime/build/generated directory,
  credential filename pattern and cache/log artifact.
- **Wave3 directory coverage** — the JSON summary reports per-prefix file
  counts for `src/assets`, `src/audio`, `src/avsync`, `src/core`, `src/gameplay`,
  `src/host`, `src/input`, `src/platform`, `src/render`, `src/replay`,
  `src/save`, `src/slice`, `src/story`, `src/text`, `src/ui`, `src/video`,
  `tools/assets`, `tools/rendering`, `analysis/metadata`, `analysis/gameplay`,
  `tests/assets`, `tests/gameplay` and `tests/slice`; tests assert every prefix
  is non-empty and that injected forbidden artifacts in those directories are
  detected.

## Usage

Run from the repository root:

```sh
python tools/ci/audit_repo.py
```

Audit the tree and history of a specific ref without checking it out:

```sh
python tools/ci/audit_repo.py --ref origin/main --history-ref origin/main
```

Useful options:

```text
--root PATH                 repository root (default: parent of tools/ci)
--ref REF                   audit tree at git ref instead of working tree
--history-ref REF           history ref to audit (default: HEAD in a git repo)
--skip-history              audit only the tree
--max-file-bytes N          size threshold in bytes
--max-file-mib N            size threshold in MiB (overrides --max-file-bytes)
--strict-history-secrets    make historical secret warnings fatal
--show-allowlist            print allowlist paths with synthetic provenance
--json                      machine-readable output (secret values never included)
```

Exit codes: `0` = PASS, `1` = hygiene violations, `2` = usage/git error.

## CI usage

The check needs no third-party packages and no original game files. Checkout
full history so the history audit sees more than the synthetic shallow clone
(if the clone is shallow the tool prints a note and scans what is available):

```yaml
jobs:
  repo-hygiene:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4.4.0
        with:
          fetch-depth: 0
          persist-credentials: false
      - name: Repository hygiene audit (system python3 3.8+; stdlib only)
        run: python3 tools/ci/audit_repo.py --ref origin/main --history-ref origin/main
```

Local pre-push check (fast; skips history):

```sh
python tools/ci/audit_repo.py --skip-history
python tools/ci/test_audit_repo.py
```

## Allowlist policy and current synthetic entries

The allowlist lives in `ALLOWED_FIXTURES` inside `audit_repo.py`. Every entry is
an explicit repository-relative path with:

- a pinned `sha256` of the exact fixture bytes (tampering/replacement fails),
- a `max_bytes` sanity cap,
- `reason` and `generator` fields documenting synthetic provenance.

There are currently **28 allowlisted paths** (27 in the current tree + 1
historical):

- `tests/fixtures/dgpack/sample.dgpack` — synthetic `.dgpack` v1.0 pack built
  by `tools/assets/make_fixture.py` from 13 synthetic payloads.
- `tests/fixtures/dgpack/source/**` (11 `.bin` files: audio `beep_pcm16.bin`,
  font atlas `synthetic_glyphs.bin`, misc `empty*.bin`, `mixed_8k_*.bin`,
  `random_2k.bin`, `repetitive_48k.bin`, textures `checker_rgba.bin`,
  `gradient_r8.bin`, video `intro_rgb24.bin`) — deterministic bytes emitted by
  `tools/assets/make_fixture.py` (DGFIX headers / SHA-256 counters / patterns).
- `tests/render/golden/{triangle_32x32,quad_64x48,textured_32x32}.ppm` —
  procedural CPU-renderer golden frames emitted by
  `dg_render_tests --emit-golden` from synthetic scenes in
  `tests/render/test_renderer.cpp`.
- `docs/artifacts/{d05_sample_text,d05_sample_text_d04}.ppm` — two 960x540
  P6 sample frames rendered by `dg_ui_text_demo` from synthetic UI strings and
  host/embedded system fonts (not extracted game images), documented in
  `docs/architecture/ui_text.md` and `reports/tasks/d05.md`.
- `tests/fixtures/manifest_builder/source/**/*.bin` (10 files) — tiny
  deterministic synthetic manifest-builder source payloads from task e11:
  eight arithmetic byte patterns `(a + d*i) & 0xFF` of 64..2048 bytes, a
  627-byte repeating ASCII glyph-atlas label, and a 300-byte LCG high-byte
  probe. Reproduced/verified by
  `tools/assets/check_manifest_builder_fixtures.py --check`; the accompanying
  3 source JSONs and 8 fragment JSONs contain no binary payloads.
- `tests/assets/fixtures/synthetic.dgpack` (**historical only**, removed from
  the current tree) — superseded deterministic synthetic prototype fixture
  added in commit `31c7c56` by `tests/assets/synthetic_fixture.py`; allowlisted
  so the immutable history audit passes without a force-push.

Adding a new binary fixture/golden requires an explicit entry with its SHA-256,
size cap and synthetic generator rationale. Original game files are never
allowlisted.

## History secret warnings

Current-tree secret hits are always fatal. Historical blobs are immutable under
the fleet's no-force-push rule, so secret-like hits in historical blobs are
reported as advisory warnings by default (`--strict-history-secrets` makes them
fatal). Any current-tree occurrence must be removed/rotated immediately; the
baseline audit found and removed a committed default RDP password from
`.github/workflows/windows-rdp.yml` and its generator template.
