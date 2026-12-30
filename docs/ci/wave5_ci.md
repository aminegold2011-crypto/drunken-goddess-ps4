# Wave-5 CI integration (p78)

Wave-5 adds reverse-engineering/host deliverables across 48 parallel tasks
(`p37`-`p84`). This document describes the CI gates wired into the two existing
core workflows for those deliverables:

- `.github/workflows/validate-repo.yml` — new independent job `wave5-gates`
  (profile `full`, 10-minute timeout) alongside the existing `validate` job.
- `.github/workflows/build-host.yml` — a `Wave-5 host gate` step (profile
  `host`) in both `linux-gcc` and `windows-msvc`, placed right after the
  toolchain-info step and before `Configure`.

The runner is `tools/ci/wave5_gates.py` (standard library only; PyYAML is
optional and only used by the `workflow-policy` gate). It complements
`tools/ci/validate_repo.py` and `tools/ci/audit_repo.py` instead of duplicating
them: `validate_repo.py` keeps owning the 35 existing repository checks, and
`wave5_gates.py` owns the wave-5 contract (evidence, placeholders, deterministic
probes, CMake host-module reachability, compact artifacts, workflow policy).

## Jobs, profiles and runtime budgets

| Workflow | Job / step | Runner | Timeout | Command |
| --- | --- | --- | --- | --- |
| `validate-repo.yml` | `validate` (existing) | ubuntu-latest | 30 min | `tools/ci/validate_repo.py --json-out ...` (unchanged) |
| `validate-repo.yml` | `wave5-gates` (new) | ubuntu-latest | 10 min | venv (PyYAML 6.0.2) + `tools/ci/test_wave5_gates.py` + `tools/ci/wave5_gates.py run --profile full` |
| `build-host.yml` | `linux-gcc` step `Wave-5 host gate` | ubuntu-latest | 20 min job | `python3 tools/ci/wave5_gates.py run --profile host` before CMake Configure |
| `build-host.yml` | `windows-msvc` step `Wave-5 host gate` | windows-latest | 25 min job | `python tools/ci/wave5_gates.py run --profile host` before CMake Configure |

Runtime bounds inside `wave5_gates.py`:

- `evidence`: 180 s subprocess timeout when delegating to
  `tools/rev/validate_evidence.py` (p76); the built-in fallback is in-process.
- `placeholder-scan`: 180 s subprocess timeout (only when a scanner exists).
- `deterministic-probes`: 150 s per registered probe
  (`p14-parity-gate` 180 s, `p39-bar-rules-vectors` 120 s,
  `b20-token-evidence` 150 s with `--skip-artifacts` so CI never needs the
  Windows original exe; the artifact check stays a local run).
- `host-modules`, `artifact-budget`, `workflow-policy`: pure in-process scans
  (well under 1 s on the current tree).
- The `wave5-gates` job itself is capped at 10 minutes; the whole full profile
  finishes in a few seconds on the current tree (b20 probe 0.75 s) and in
  ~3 s once p76 + p14 are merged (measured on a local merge worktree). The b20
  probe runs `verify_b20_token_evidence.py --skip-artifacts` (1,141 checks,
  CI-safe without `C:\dgps4-cache\original`); running it without
  `--skip-artifacts` locally adds the shipping-exe hash/offset checks (1,200
  checks total).
- Unit tests (`tools/ci/test_wave5_gates.py`): 61 tests, ~2.0 s.

`build-host.yml` only runs the fast `host` profile (`host-modules` +
`artifact-budget`), so it adds well under 2 s to each build leg and does not
need PyYAML or a venv.

## Gates

Profiles: `full` = all six gates; `host` = `host-modules`, `artifact-budget`;
`rev` = `evidence`, `placeholder-scan`, `deterministic-probes`.

| Gate | Enforces | Absent dependency | Failure behaviour |
| --- | --- | --- | --- |
| `evidence` | Delegates to `tools/rev/validate_evidence.py check --root . --json-out <tmp> --quiet` when present (p76). Until then, built-in fallback validates every `*.evidence.json` / `analysis/evidence/*.json` against `dgps4.evidence-ledger.v1` rules (ledger_id, non-empty claims, unique ids, confidence enum, source type enum, verification.command + sha256, `next_probe` for hypothesis/unresolved) and checks every wave-5 report (`reports/tasks/p{37..84}*.md`, `reports/helpers/p{37..84}-agent-*.md`) has a concrete `## Verification` section (command/output/address/hash/code fence marker, or an explicit blocker/hypothesis note). `[ev:...]` citations are resolved when used. | `PASS` on the fallback contract (0 ledgers/0 reports on a clean tree) | `FAIL` if the validator exits non-zero or any contract problem is found |
| `placeholder-scan` | Runs the p77 no-placeholder scanner when it exists (candidates `tools/qa|ci|rev/*placeholder*.py`, then deterministic glob `tools/*/*placeholder*.py` excluding `test_*`). For p77's `tools/qa/placeholder_scan.py` it requires the committed baseline `analysis/placeholder_scan.json` (missing baseline = FAIL, no silent pass) and runs `--gate --strict-stale --baseline analysis/placeholder_scan.json` (exit 0 pass, 1 gate failure, 2 usage/baseline error; `--fail-on-any` is deliberately not used because 716 baselined findings remain). Other scanner paths are called with `--gate --root <root>`, retrying `--gate` and then no args if `--gate --root` is unrecognised; `DG_WAVE5_PLACEHOLDER_SCANNER_ARGS` pins an exact argv. | `SKIP` with explicit "p77 pending" detail | `FAIL` on non-zero exit, missing p77 baseline, or unrecognised CLI contract |
| `deterministic-probes` | Runs every registered offline probe script that exists: `tools/parity/run_parity.py gate --manifest tools/parity/goldens/manifest.json` (p14), `tools/rev/check_bar_rules_vectors.py` (p39), `tools/gameplay/verify_b20_token_evidence.py --skip-artifacts` (b20 token evidence, 1141 checks, no original exe needed). | `SKIP` with the registry listed | `FAIL` on any non-zero exit (last 6 output lines attached as problems) |
| `host-modules` | Walks `add_subdirectory(...)` transitively from the root `CMakeLists.txt` (handles quotes, comments, `${CMAKE_CURRENT_SOURCE_DIR}`, `${CMAKE_SOURCE_DIR}`, `${PROJECT_SOURCE_DIR}`) and requires every `src/*/CMakeLists.txt` and `tests/*/CMakeLists.txt` module to be reachable, so host tests for new wave-5 modules are actually built. Also imports `tools/ci/host_test_inventory.py` and requires `REQUIRED_MODULE_TESTS` (>= 20 modules, each with a module dir and tests) and `REQUIRED_CTEST_TESTS` (>= 100 CTests; currently 22 modules / 131 tests). | Always active | `FAIL` listing unwired `src/` or `tests/` modules, or a broken/shrunk inventory |
| `artifact-budget` | Compact-artifact limits for committed `analysis/`: <= 400 files, <= 120 MiB total, <= 5 MiB per file (matches `audit_repo.py`'s hard cap; current tree 269 files / 86.90 MiB / max 4.66 MiB `analysis/gameplay/event_scripts.json`). Wave-5 artifact directories (`analysis/evidence`, `analysis/rev`, `analysis/qa`, `analysis/parity`, `analysis/ci`): <= 2 MiB per file, suffix whitelist `{.json, .jsonl, .md, .txt}`, valid UTF-8, LF-only (no CR bytes), `.json` parses as JSON, `.jsonl` parses per non-empty line. | Always active | `FAIL` listing each violating path/reason |
| `workflow-policy` | Parses every `.github/workflows/*.yml` with PyYAML; requires each job to have `runs-on` and a positive `timeout-minutes` <= 30; forbids `pull_request_target`; requires `validate-repo.yml` and `build-host.yml` to have `permissions: {contents: read}`, triggers `push`/`pull_request`/`workflow_dispatch`, no `secrets.` / `PROJECT_TOKEN` / `TAILSCALE_` / `FLEET_SSH` strings, actions pinned to the reviewed SHA allow-list (`actions/checkout` `11d5960a...`, `actions/upload-artifact` `ea165f8d...`, `actions/cache*` `0057852b...`), and asserts the wave-5 wiring (`wave5-gates` job in `validate-repo.yml`, `--profile host` step in `build-host.yml`) is present. | `SKIP` when PyYAML is not installed | `FAIL` listing every policy violation |

Current conservative limits were chosen from the measured tree:

- `analysis/` is 86.90 MiB across 269 files with the largest file
  `analysis/gameplay/event_scripts.json` at 4.66 MiB. The gate allows ~30 %
  headroom (120 MiB / 400 files / 5 MiB) while still catching raw dumps or
  binary blobs.
- Wave-5 artifact directories start empty on `main`; once p76 lands they hold
  `sample_p76.evidence.json` and `lint_baseline.json` (143,781 B total, max
  138,248 B), far below the 2 MiB/file cap. The whitelist forces text JSON
  evidence instead of raw captures.

## Triggers, permissions and secrets

- `validate-repo.yml`: `push` on `main`, every `pull_request`, and
  `workflow_dispatch` (manual runs accept any branch ref). `permissions` stays
  `contents: read`; `wave5-gates` adds no permissions, no secrets and no
  write operations.
- `build-host.yml`: `push` on `main`, every `pull_request`, `workflow_dispatch`.
  `permissions: contents: read`.
- Both workflows checkout with `persist-credentials: false` and use SHA-pinned
  actions only (`actions/checkout@11d5960a...`, `actions/upload-artifact@ea165f8d...`).
- The only artifact uploaded by the new job is `wave5-ci-report`
  (`${{ runner.temp }}/wave5-ci.json`, 7-day retention) via
  `actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02` (v4.6.2).
  It contains gate ids, statuses, detail strings and problem lists — no
  environment variables, tokens or paths outside the repository.
- A Markdown summary is appended to `$GITHUB_STEP_SUMMARY` by both workflows
  (`--summary-out`).
- The `workflow-policy` gate enforces the secret-scan and pin allow-list on
  every workflow in the repo, so a future workflow that references secrets or
  an unpinned action fails CI.

## CLI reference

```text
python tools/ci/wave5_gates.py list [--json]
python tools/ci/wave5_gates.py run [--root DIR] [--profile full|host|rev]
                                   [--gate NAME ...] [--json-out FILE]
                                   [--summary-out FILE] [--verbose]
python tools/ci/wave5_gates.py selftest
python tools/ci/test_wave5_gates.py -v
```

- Exit codes: `0` no gate failed (`SKIP` allowed), `1` at least one gate
  `FAIL`, `2` usage/root error.
- JSON report schema: `dgps4.wave5-ci.v1` with
  `{schema, tool, tool_version, profile, status, summary{total,passed,failed,skipped}, gates[{id,status,detail,problems?}]}`,
  sorted keys and deterministic output (identical runs produce byte-identical
  JSON).
- `--gate NAME` may be repeated; gates run in canonical order
  `evidence, placeholder-scan, deterministic-probes, host-modules,
  artifact-budget, workflow-policy`.

## Activation checklist for dependent tasks (p76, p77, p14, p39)

The gates auto-activate from the tree; no workflow edit is required when these
land on `main`:

- **p76** (`agent-60/p76`): `tools/rev/validate_evidence.py` — `evidence` gate
  delegates to `check --root . --json-out <tmp> --quiet` and parses the
  `dgps4.evidence-check.v1` summary (`ledgers`, `claims`, `reports_scanned`,
  `errors`, `warnings`). Verified locally on a merge worktree with p76 + p14:
  `PASS ledgers=1 claims=3 reports=141 errors=0 warnings=10339`.
- **p77** (`agent-9/p77`): `tools/qa/placeholder_scan.py` +
  `analysis/placeholder_scan.json` (716 genuine baselined findings, 136
  suppressed benign, config sha256
  `117014065a6779ae8b27f00a111c41b72c79ed67fdb01d94570413649597320e`). The
  gate presence-guards **both** files, fails if the scanner is present without
  its baseline, and invokes `--gate --strict-stale --baseline
  analysis/placeholder_scan.json`. Verified locally on a merge worktree with
  p76 + p14 + p77 + p78: all 6 gates PASS
  (`WAVE5-CI: PASS gates=6 passed=6 failed=0 skipped=0`).
- **p14** (`agent-17/p14`): `tools/parity/run_parity.py gate --manifest
  tools/parity/goldens/manifest.json` — verified locally on the merge worktree:
  `PASS p14-parity-gate`, 6 synthetic golden entries replayed, mismatches=0.
- **p39** (`agent-9/p39`): `tools/rev/check_bar_rules_vectors.py` is registered
  and will run once merged.

## Adding a new gate or probe

1. Add the callable to `GATES` and `GATE_ORDER` in `tools/ci/wave5_gates.py`,
   plus `PROFILES` membership and `GATE_DESCRIPTIONS`.
2. Keep it deterministic, offline, bounded with an explicit subprocess timeout,
   and `SKIP` (with a reason) when an optional peer tool is not in the tree yet.
3. Add unit tests in `tools/ci/test_wave5_gates.py` (fixture tree in
   `tempfile.TemporaryDirectory`, no network/originals).
4. If the job's runtime budget changes, update the job `timeout-minutes` in the
   workflow (keep <= 30 to satisfy `workflow-policy`) and this document.
