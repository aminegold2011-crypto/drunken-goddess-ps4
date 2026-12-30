# p17 acceptance gate (agent-53 helper slice)

Independent, read-only acceptance gate for task **p17 — Implement exact
EventScript VM handlers and execute all 126 scripts**.

- Tool: `tools/gameplay/p17_agent53_gate.py` (stdlib-only Python 3.9+)
- Unit tests: `tests/gameplay/test_p17_agent53_gate.py`
- Owner files are never modified; the gate only reads source/analysis/test
  artifacts and writes JSONL traces to a temp or `--work-dir` directory.

## Usage

```powershell
# Full gate against a checkout + built harness (auto-discovers build/bin):
python tools/gameplay/p17_agent53_gate.py `
  --repo C:\path\to\repo `
  --harness C:\path\to\build\bin\dg_eventscript_harness.exe `
  --work-dir C:\path\to\traces `
  --json C:\path\to\report.json

# Static/contract checks only (no harness):
python tools/gameplay/p17_agent53_gate.py --repo C:\path\to\repo --skip-harness

# Gate unit tests:
python tests/gameplay/test_p17_agent53_gate.py
```

Exit codes: `0` no FAIL, `1` at least one FAIL, `2` usage error (missing
`--repo`, missing explicit `--harness`, ...). `--strict` promotes required
(non-optional) `SKIP` checks to `FAIL`. Optional helper-slice checks
(`helper.contract_tables`, `helper.oracle_vectors`) report `SKIP` when the
corresponding helper branch is not present in the checkout.

## Checks

| Check id | What must hold |
| --- | --- |
| `p09.contract_shape` | SHA-256 of `analysis/gameplay/eventscript_vm_recovered.json`, `docs/gameplay/eventscript_vm_recovered.md`, `tests/vectors/eventscript_vm_vectors.json` matches the integrated p09 artifacts; 173 commands (12 CBS / 157 BCS / 4 BP), 53 conditions (7 CBS / 46 BCS), 41 used / 12 unused, 481 vectors (39+173+53+42+48+126), 126 script vectors (115 valid, 10 valid_with_resolved_bp_command, 1 valid_with_dangling_run_script_target), 17 BP exports, 1 unresolved RunScript export, 4 BP classes resolved with steps, decoded-source hash matches. |
| `p09.verifier_script` | `tools/gameplay/verify_eventscript_vm_recovered.py` exits 0 with `VERIFY PASS: N/N`. |
| `p09.unit_tests` | `tests/gameplay/test_eventscript_vm_recovered.py` exits 0 and prints `OK`. |
| `helper.contract_tables` | Optional (agent-48): `analysis/gameplay/eventscript_handler_contract.json` schema `dgps4.eventscript_handler_contract/1`, 173/53 keys equal p09, execute/evaluate VAs equal p09, 4 used BP classes resolved with steps, missing target `Search/CS_Serach_ConfirmFinishSearch#44 -> /Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00`, 153 RunScript exports / 152 resolved, and `test_eventscript_handler_contract.py` passes. |
| `source.command_classes` | All 173 p09 command class names appear as C++ string literals in non-comment source under `src/story`. |
| `source.condition_classes` | All 53 p09 condition classes appear as literals in `src/story` (full `BCS_ChobiCondition_X` or exact short `"X"` for BCS; full name for CBS). Comments are ignored. |
| `source.wait_seconds` | `ScriptVm::handle_wait_seconds` (body parsed by brace matching) does not read `MaxWaitSeconds`; it reads `Seconds` or calls `recovered::execute_wait`, and any `execute_wait` definition also reads `Seconds` and not `MaxWaitSeconds`. |
| `source.bp_handlers` | One `src/story` source combines `find_bp_program` with all 4 BP class literals (BP program module); `vm.cpp` references `find_bp_program`/`execute_bp_program` before `find_command_handler` in dispatch order. |
| `source.bp_table_cleanup` | WARN if stale generic `"unknown", false` BP entries remain in `command_table.cpp` (dead once BP dispatch precedes table lookup). |
| `source.run_script_diagnostics` | All four p09 RunScript diagnostic literals are present in source (`the script asset could not be resolved`, `the target script is not compiled: `, `the target script is already running further up the call chain`, `the target script is the one that started this run`). |
| `source.run_script_legacy_diagnostic` | WARN if the legacy `RunScript target not found` literal is still present. |
| `helper.oracle_vectors` | Optional (agent-58): `tools/gameplay/recovered_oracle.py --vectors` exits 0 with 481/481 vectors (39/173/53/42/48/126), 21/21 source checks. |
| `harness.discovery` | Locate harness via `--harness`, `--build-dir`, `DG_EVENTSCRIPT_HARNESS`, `build/bin`, or `build*/bin`; record SHA-256. |
| `harness.freshness` | Harness and C++ test binaries are not older than the newest `src/story`/`src/event_runtime` source or `analysis/gameplay/story_bundle.json`. |
| `runtime.trace_integrity` | Isolated trace parses as `dgps4.eventscript_trace/1`; `records_sha256` equals SHA-256 over all pre-suite lines; `suite_trace_hash` and per-script `trace_hash` equal FNV-1a (offset `1469598103934665603`, prime `1099511628211`, 64-bit) over event+diagnostic lines; 126 `script_summary` records; summary totals match recomputed values; bundle SHA-256 matches `analysis/gameplay/story_bundle.json`. |
| `runtime.isolated_suite` | Default isolated mode run twice is byte-identical (SHA-256), exit 0, 126 finished, 0 faulted, 0 unknown, status `Finished`, no `first_error`, conditions handled >= 1/unhandled 0, no forbidden diagnostic keywords (`unknown command class`, `command class not in decoded handler catalog`, `unknown condition class`, `not implemented`, `unimplemented`, `placeholder`, `stub command`), missing targets only `CS_EVENT_060_00`. Event/command totals are not pinned because owner refactors may legitimately change control flow. |
| `runtime.strict_unknown` | `--strict-unknown` run twice is byte-identical, exit 0, 126 finished, 0 faulted, 0 unknown. |
| `runtime.shared_state` | `--shared-state` run twice is byte-identical, exit 0, 126 finished, 0 faulted, 0 unknown. |
| `runtime.bp_commands` | All 4 `BP_ChobiCommand_*_C` classes appear in isolated trace events; every BP event payload is non-empty, has no `unknown_reason`, and does not have `schema_mapped: false`. |
| `runtime.conditions` | Isolated trace has `conditions_unhandled == 0` and no forbidden condition diagnostics (missing-input diagnostics such as `ArgBool key not set` are allowed). |
| `tests.existing_binaries` | `dg_event_runtime_tests` and `dg_story_tests` exit 0 with `0 failed`. |
