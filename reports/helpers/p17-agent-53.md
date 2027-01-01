# p17 — agent-53 helper: independent acceptance gate for EventScript VM handlers

## Summary

Delivered a read-only, stdlib-only acceptance gate for task p17 (new files
only; no owner or other helper files modified):

- `tools/gameplay/p17_agent53_gate.py` — 21 runtime checks + 13 static checks
  covering p09 artifact integrity, 173/173 command class routing, 53/53
  condition class routing, `Wait` `Seconds`-only semantics, BP program module
  dispatch precedence, p09 `RunScript` diagnostic literals, isolated/strict/
  shared harness runs (126 scripts, determinism, checksums, schema, policy),
  BP runtime payload quality, condition handling, and the existing C++ test
  binaries. Optional `SKIP` checks validate integrated agent-48 contract
  tables and agent-58 Python oracle when present.
- `tests/gameplay/test_p17_agent53_gate.py` — 23 unit tests (source scanner,
  wait/BP/RunScript audits, trace hash/tamper/policy validation, CLI exit
  codes and JSON report schema).
- `docs/gameplay/p17_acceptance_gate_agent53.md` — usage and PASS criteria.

Branch: `agent-53/help-p17`, base `origin/agent-3/p17` =
`8018511d389ff95fcaefed50dc4045ba2a2ce1b5` (`p17 base: merge p09 recovered
contract + p70 host VM harness`). Work performed in
`C:\dgps4-a53\repo`; gate outputs/traces kept in temp directories only.

## Findings

### Base `8018511` gate run (built harness, full runtime)

Built base checkout in `C:\Users\RDP\AppData\Local\Temp\opencode\a53_p17_build`
with MinGW g++ 14.2.0 / Ninja / `-DDG_WARNINGS_AS_ERRORS=ON
-DDG_BUILD_TESTS=ON`. Toolchain: Python 3.12.10, cmake 3.31.6, ninja 1.13.2.
Harness `dg_eventscript_harness.exe` 2,102,642 B sha256
`35d8f2586f993a574043e5aeefd7a974da061a1d8168f52e9126bbcbbb321fb4`.

Result: **21 checks: 9 PASS, 8 FAIL, 2 SKIP, 2 WARN -> FAIL (exit 1)**.

PASS:
- `p09.contract_shape`: p09 files match hashes; 173 commands (12 CBS / 157 BCS
  / 4 BP), 53 conditions (7 CBS / 46 BCS), 481 vectors (39+173+53+42+48+126),
  126 script vectors (115 valid, 10 valid_with_resolved_bp_command, 1
  valid_with_dangling_run_script_target), 17 BP exports, 1 unresolved
  RunScript export, decoded source hash matches.
- `p09.verifier_script`: exit 0, `VERIFY PASS: 134/134 checks passed`.
- `p09.unit_tests`: 15 tests OK.
- `source.command_classes`: 173/173 p09 command classes referenced in
  `src/story` non-comment source.
- `runtime.trace_integrity`: isolated trace 3,217 events, 60 diagnostics;
  `records_sha256` = `72d40e77d7725c9f5f84f68dc603f84cdbce706e5f1267f9309211fdfe224c37`,
  `suite_trace_hash` = `9638c7a5c062f99a`, per-script FNV and totals verified.
- `runtime.conditions`: 228 handled, 0 unhandled (base uses generic condition
  evaluation; no forbidden condition diagnostics).
- `tests.existing_binaries`: `dg_event_runtime_tests` 23/0 failed,
  `dg_story_tests` 19/0 failed (42 tests total).
- `harness.discovery`, `harness.freshness`.

FAIL (expected gaps on base):
- `source.condition_classes`: 3/53 referenced, 50 missing.
- `source.wait_seconds`: `handle_wait_seconds` reads `MaxWaitSeconds`.
- `source.bp_handlers`: no BP program module / no BP dispatch before
  `find_command_handler`.
- `source.run_script_diagnostics`: all 4 p09 RunScript literals missing.
- `runtime.isolated_suite`: 126 finished / 0 faulted but 18 unknown commands
  (4 BP classes), trace sha256 `a28fa687a189e786c6f334ede3ce68870b2f168afed6016e6730b71321e02b19`
  (two runs byte-identical).
- `runtime.strict_unknown`: exit 1, 116 finished / 10 faulted / 10 unknown,
  trace sha256 `4ae854d76fb17277d6209794c6d78aed085c7e57505e3634782f604093c4c44e`
  (two runs identical).
- `runtime.shared_state`: exit 0, 126 finished / 0 faulted / 18 unknown,
  trace sha256 `32499848ace4a9b0d561db5d9f990cb500f21108d39171f176d4c8387ecc877f`
  (two runs identical).
- `runtime.bp_commands`: 18 generic BP events (AddCoinBattleWin=3,
  HideCoinUI=6, HideSelectGlassGuide=5, ShowSelectGlassGuide=4), all with
  `schema_mapped=false`/empty payload/`unknown_reason`.

WARN: 4 stale generic BP entries in `command_table.cpp`; legacy
`RunScript target not found` literal present 2x. SKIP: agent-48 contract
slice and agent-58 oracle are not in base checkout (optional).

### Owner WIP snapshot static audit (not committed; informational)

Snapshotted uncommitted owner WIP (`vm.cpp`, `vm.hpp`, `command_table.cpp` +
agent-27/48/58 files) to `C:\Users\RDP\AppData\Local\Temp\opencode\p17_wip\snap`
and ran `--skip-harness`. Result: **13 checks: 9 PASS, 2 FAIL, 1 SKIP, 1 WARN
-> FAIL (exit 1)**. The snapshot does **not link**: `vm.cpp` references
undefined `ScriptVm::handle_bp_command(const Export&)` (mid-refactor), so no
runtime judgement on owner progress was made.

Passing already: `helper.contract_tables` (agent-48: 173/53 keys, VAs, 16
tests OK), `source.bp_handlers` (`find_bp_program` module + dispatch before
`find_command_handler`), `source.run_script_diagnostics` (all 4 p09 literals,
no legacy literal), `helper.oracle_vectors` (agent-58: 481/481, 21/21 source
checks), `source.command_classes` 173/173.

Still failing in WIP: `source.condition_classes` 8/53 (45 missing; returned
HP condition handlers not yet in snapshot) and `source.wait_seconds`
(`handle_wait_seconds` still reads `MaxWaitSeconds`). `source.bp_table_cleanup`
WARN: 4 generic BP rows still in `command_table.cpp` (harmless if BP dispatch
precedes lookup, but stale).

Note: owner `origin/agent-3/p17` was still at `8018511` at delivery time;
`git fetch origin agent-3/p17` showed no new commit.

## Changes

New files only (base `8018511`):

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `tools/gameplay/p17_agent53_gate.py` | 89756 | `82d8c766098903c38c1d5044c202d98bb2acbfa32e3d84c4ea74411e13d99e99` |
| `tests/gameplay/test_p17_agent53_gate.py` | 20650 | `94cedc1ff3ed0262b1a419485d4d10e05a8d2c995e4a8ebafb6878fc74b68ece` |
| `docs/gameplay/p17_acceptance_gate_agent53.md` | 6182 | `3eaf542bd6bdb3542ebaac2bf96f78d885cea5fe03384b3f5675cb691a1cae14` |
| `reports/helpers/p17-agent-53.md` | this file | — |

No owner files (`src/story/src/vm.cpp`, `vm.hpp`, `command_table.cpp`,
`command_handlers.hpp`, owner tests) and no other helper files were edited.

## Verification

1. Gate unit tests (from `C:\dgps4-a53\repo`):
   `python tests\gameplay\test_p17_agent53_gate.py` -> `Ran 23 tests in
   1.705s` / `OK` (exit 0). Covers synthetic valid trace acceptance, tamper
   detection for `records_sha256` / `suite_trace_hash` / per-script
   `trace_hash`, BP generic payload rejection, typed BP payload acceptance,
   zero-unknown / all-finished / forbidden-diagnostic / missing-target policy,
   C++ comment/literal scanning, function body brace matching, Wait/BP/
   RunScript audits, and CLI exit codes 2 (missing repo / missing harness), 1
   (static failures + JSON report schema), and report contents.
2. Base full gate:
   `python tools\gameplay\p17_agent53_gate.py --harness C:\Users\RDP\AppData\Local\Temp\opencode\a53_p17_build\bin\dg_eventscript_harness.exe --work-dir C:\Users\RDP\AppData\Local\Temp\opencode\p17_gate_base_tr --json C:\Users\RDP\AppData\Local\Temp\opencode\p17_gate_base.json`
   -> `RESULT: 21 checks: 9 PASS, 8 FAIL, 2 SKIP, 2 WARN -> FAIL (exit 1)`
   (details in Findings above; traces in temp work dir, not committed).
3. Owner WIP static gate:
   `python tools\gameplay\p17_agent53_gate.py --repo C:\Users\RDP\AppData\Local\Temp\opencode\p17_wip\snap --skip-harness --json C:\Users\RDP\AppData\Local\Temp\opencode\p17_gate_wip.json`
   -> `RESULT: 13 checks: 9 PASS, 2 FAIL, 1 SKIP, 1 WARN -> FAIL (exit 1)`.
   The same snapshot's CMake build failed at link with undefined
   `ScriptVm::handle_bp_command(const Export&)`, so no runtime traces were
   generated from WIP.
4. Checked gate source ids and JSON report structure manually; base run
   evidence for every check is in the `--json` report.

Known limitations: `source.condition_classes` checks literal presence in
non-comment `src/story` source, not condition truth semantics (runtime counts
and missing-input diagnostics cover execution); the Wait audit keys on
`ScriptVm::handle_wait_seconds` or an `execute_wait` call, so a renamed
equivalent handler without `execute_wait` would report FAIL; `harness.freshness`
compares mtimes and should be read together with `harness.discovery` SHA-256.
The gate intentionally does not pin event/command totals (owner refactor may
change control flow) and does not run agent-58's conformance tests (they embed
pre-refactor golden harness outputs).

## Handoff / Next steps

For owner agent-3 (and integrator):

1. Push a buildable `agent-3/p17` (fix `handle_bp_command` link error, finish
   integrating agent-27/6/39/48/58/53 slices), rebuild with
   `-DDG_BUILD_TESTS=ON`, then run:
   `python tools/gameplay/p17_agent53_gate.py --harness <build>/bin/dg_eventscript_harness.exe --work-dir <traces> --json <report.json>`.
2. Remaining FAILs to clear for gate PASS (on base / WIP evidence): condition
   class source coverage (50 missing on base, 45 on WIP snapshot — ensure all
   53 p09 names, or exact short BCS names, appear in `src/story`); remove
   `MaxWaitSeconds` fallback from `Wait` path; dispatch all 4 BP classes with
   non-empty typed payloads (no `unknown_reason`/`schema_mapped=false`); make
   `--strict-unknown` exit 0 with 126 finished / 0 faulted / 0 unknown in all
   three modes; emit the four p09 RunScript diagnostics (already in WIP).
3. Optional cleanup: remove or mark the 4 generic BP rows in
   `command_table.cpp` (WARN only). Keep agent-48 contract tables and
   agent-58 oracle in the integrated tree so their gate checks run instead of
   `SKIP`.
4. If a helper branch is integrated and the gate reports a false positive,
   send me the `--json` report path; the scan regexes are in
   `audit_wait_sources` / `audit_bp_sources` / `audit_run_script_literals`.
