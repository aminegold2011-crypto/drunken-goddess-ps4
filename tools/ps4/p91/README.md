# p91 independent entry verification (agent-49)

`verify_p91_entry.py` is a stdlib-only acceptance verifier for task p91 (PS4
runtime entry real-flow wiring, `ps4_entry.cpp` + `ps4_runtime_ports.*` +
`docs/ps4/runtime_entry_v2.md`). It is intentionally independent from the
agent-16 strict audit and adds p91-specific negative checks.

## Commands

```powershell
# self-tests (positive fixtures, legacy s12 shell negative control, each check)
python tools/ps4/p91/test_verify_p91_entry.py

# source/docs/test wiring contract
python tools/ps4/p91/verify_p91_entry.py wiring --repo-root .

# STATE / STATE_SUMMARY telemetry log grammar + 9/9 coverage
python tools/ps4/p91/verify_p91_entry.py telemetry --log telemetry.log

# PS4 ELF real-flow symbol groups (pure Python ELF64 parser)
python tools/ps4/p91/verify_p91_entry.py elf --elf build/bin/drunken_goddess.elf

# p95 integration-base preservation audit (8 checks)
python tools/ps4/p91/verify_p91_entry.py p95 --repo-root .

# full run, optionally delegating to agent-16 strict audit (writes its JSON)
python tools/ps4/p91/verify_p91_entry.py verify --repo-root . \
  --log telemetry.log --elf build/bin/drunken_goddess.elf --p95 \
  --out reports/evidence/p91-agent49/verify.json \
  --strict-script tools/ps4/p28/agent16/entry_audit.py \
  --strict-out reports/evidence/p91-agent49/agent16.json
```

Exit codes: `0` all checks pass, `2` at least one check failed (JSON/evidence
still written), `1` usage/IO/parse error.

## One-shot candidate runner (Windows)

`verify_candidate.ps1` runs every check against a checked-out worktree without
modifying it: verifier (`verify --p95`, optional `--log`/`--elf`), agent-16
strict audit, clang++ syntax-only (host + `DG_TARGET_PS4=1 DG_PS4_GNM=1`), and
optionally a Release CMake/Ninja build + `ctest` (the known pre-existing p95
`gameplay.scoring_ui` failure is accepted via `-ExpectedCtestFailure` and
recorded, any other failure fails the stage).

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools/ps4/p91/verify_candidate.ps1 `
  -Worktree C:\dgps4-a49-work\candidate -OutDir reports/evidence/p91-agent49 `
  -Label candidate_final -Log C:\dgps4-a49-work\telemetry.log `
  -Elf C:\dgps4-a49-work\drunken_goddess.elf `
  -StrictScript C:\dgps4-a49-work\tools\entry_audit.py `
  -BuildDir C:\dgps4-a49-work\build-candidate
```

Writes `<label>_verify.json`, `<label>_agent16.json`, `<label>_clang_syntax.txt`,
`<label>_build_ctest.txt` and `<label>_summary.json`; exit 0 only if all stages
pass. Output from the script test on f964d46c is in
`reports/evidence/p91-agent49/scripttest_a15_f964d46_*`.

## Wiring checks (12)

| check | contract |
| --- | --- |
| `runtime_engine_module` | a flow-driver module in `src/ps4_app` (`runtime_engine.{h,cpp}` or owner equivalent e.g. `ps4_real_flow.{h,cpp}`) declares a `class *Engine` + frame advance method, is compiled in `src/ps4_app/CMakeLists.txt`, no placeholder markers |
| `entry_wires_runtime_engine` | `ps4_entry.cpp` includes/names and constructs the engine type |
| `engine_frame_advance` | non-telemetry `ps4_app` flow code calls `engine.tick/update/step/advance/runFrame(` |
| `flow_states_entered_in_flow_code` | all 9 states entered via `enter(RuntimeFlowState::X` outside telemetry-only files |
| `all_subsystems_wired` | 10 groups referenced (runtime_boot, story_event, gameplay, ui, render, audio, input, video, persistence, assets) |
| `telemetry_bound_and_finished_in_entry` | `AppTelemetry` + `attachTelemetry`/`stateTelemetry(` + `finishStateTelemetry`/`.finish(` in `ps4_entry.cpp` |
| `overlay_ui_rendered` | `overlay_callback` assigned with a real UI renderer token |
| `ports_no_black_frame_shell` | `ps4_runtime_ports.cpp` has a real present/overlay path and is not `beginFrame(Color::black())` only |
| `fallback_paths_removed` | no `continuing without` / `continue without` / `fall back to` / `proceeding without` in non-telemetry flow code |
| `no_placeholder_markers` | no `placeholder`/`TODO`/`FIXME`/`not implemented`/`unimplemented` in non-comment flow code |
| `runtime_entry_v2_doc` | `docs/ps4/runtime_entry_v2.md` >= 1500 bytes, names all 9 states, mentions ps4_entry, GNM, build, test and pending/unverified/hardware |
| `host_flow_test_registered` | a real-flow host test (engine/state driver) exists under `tests/ps4_app` and is registered in its `CMakeLists.txt` |

## Telemetry checks (5)

`state_records_present` (schema of all 10 fields), `state_sequence_consistent`
(seq, prev chain, no repeated state, visits, coverage progression, monotonic
frame/elapsed), `state_coverage_9_of_9`, `state_order_boot_title_first`,
`state_summary_consistent` (exactly one STATE_SUMMARY matching transitions,
coverage, missing=none, current).

## ELF checks (2)

ELF64 header (ET_DYN, EM_X86_64, entry != 0) and defined-symbol groups:
boot, gameplay, ui and story_event are critical; at least 9/10 groups required.

## p95 base preservation checks (8)

For the integrated head built on the p95 base (`44401792`), guards against
regressing p29 device markers or dropping p28 modules when copying p28
`ps4_app` files wholesale:

| check | contract |
| --- | --- |
| `device_markers_module` | `src/ps4_app/device_markers.{h,cpp}` exist, `device_markers.cpp` compiled in `src/ps4_app/CMakeLists.txt`, formatters + `sanitize_marker_reason` present |
| `device_markers_in_entry_and_ports` | `ps4_entry.cpp` and `ps4_runtime_ports.cpp` include `ps4_app/device_markers.h`; ports uses all 5 marker formatters (`audio/pad/video/saves/cleanup`) |
| `device_markers_tests_registered` | `tests/ps4_app/test_device_markers.cpp` exists and is in `tests/ps4_app/CMakeLists.txt` |
| `p29_console_commands_hook` | `ps4_entry.cpp` keeps `run_console_commands_check_cli` + `console_commands_check` (p29 gate 9) |
| `p29_simulate_fatal_hook` | `ps4_entry.cpp` keeps `simulate_fatal`, `fatalError`, `kSimulatedFatalMessage` (p29 gate 8) |
| `p29_memory_telemetry_hooks` | `ps4_entry.cpp` keeps `measure_file_bytes`, `executablePath`, `set_memory_usage`, `log_memory_snapshot` |
| `p28_telemetry_replay_modules` | `runtime_state_telemetry.{h,cpp}` and `replay_runtime_input.{hpp,cpp}` exist and are compiled |
| `p28_platform_tests_registered` | `test_runtime_state_telemetry.cpp`, `test_replay_runtime_input.cpp`, `test_runtime_engine.cpp`, `test_runtime_real_flow.cpp` exist and are registered |

## Candidate results (2026-12-30)

- `agent-15/help-p91` @ `f964d46c` (p95 base + additive p28 RuntimeEngine,
  tests, telemetry/replay, merged fail-fast ports preserving device markers):
  `wiring 9/12`, `p95 8/8`, agent-16 strict source `7/10`; only remaining
  failures are the owner slice (`entry_wires_runtime_engine`,
  `telemetry_bound_and_finished_in_entry`, `runtime_entry_v2_doc` /
  `entry_real_engine_hook`, `telemetry_bound_in_entry`).
- `agent-15/help-p91` @ `dc04093e` (ports/telemetry only, no engine):
  `wiring 3/12`, `p95 7/8` (engine tests missing).
- p95 base `44401792`: `p95 6/8` (p28 modules/tests absent), `wiring 1/12`.

## Host telemetry capture probe

`p91_telemetry_probe.cpp` is a small host-only program that drives the real
`RuntimeStateTelemetry` + `dg::core::AppTelemetry` file log through the nine
canonical states and emits `STATE`/`STATE_SUMMARY` lines into a real
`telemetry.log`. After a host build tree exists (for example
`build-host` with `lib/libdg_ps4_app.a`, `libdg_core.a`, `libdg_platform.a`):

```powershell
g++ -std=c++20 -O2 -I repo/src -I repo/src/ps4_app \
  repo/tools/ps4/p91/p91_telemetry_probe.cpp -o build-host/p91_telemetry_probe.exe \
  -L build-host/lib -ldg_ps4_app -ldg_core -ldg_platform
.\build-host\p91_telemetry_probe.exe telemetry.log
python repo/tools/ps4/p91/verify_p91_entry.py telemetry --log telemetry.log
```

Captured evidence from the p28 observer implementation (20ad5406):
`reports/evidence/p91-agent49/telemetry_probe.log` and
`telemetry_probe_telemetry_audit.json` (5/5 checks).

## Baseline

On `origin/main` @ `3adb269a` the tool reports `1/12` wiring checks (only
`no_placeholder_markers` passes) — matching the strict agent-16 source audit
score on the legacy s12 shell.
