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

# full run, optionally delegating to agent-16 strict audit (writes its JSON)
python tools/ps4/p91/verify_p91_entry.py verify --repo-root . \
  --log telemetry.log --elf build/bin/drunken_goddess.elf \
  --out reports/evidence/p91-agent49/verify.json \
  --strict-script tools/ps4/p28/agent16/entry_audit.py \
  --strict-out reports/evidence/p91-agent49/agent16.json
```

Exit codes: `0` all checks pass, `2` at least one check failed (JSON/evidence
still written), `1` usage/IO/parse error.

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
