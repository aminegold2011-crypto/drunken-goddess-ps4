# p91 helper agent-49 — independent entry verification harness + baseline evidence

## Summary

I built the independent p91 acceptance verifier `tools/ps4/p91/verify_p91_entry.py`
(12 wiring checks, 5 STATE/STATE_SUMMARY telemetry checks, 2 ELF64 real-flow
symbol checks, optional delegation to agent-16's strict `entry_audit.py`), its
24 unittest checks, a host telemetry capture probe that drives the real p28
`RuntimeStateTelemetry` + `dg::core::AppTelemetry` file log, and baseline
evidence for `main` @ `3adb269a`, p28 @ `20ad5406`, and the a6/a14 fail-fast
ports commits. I did not edit `runtime_engine.*`, `ps4_real_flow.*`,
`ps4_entry.cpp`, `ps4_runtime_ports.*`, `docs/ps4/runtime_entry_v2.md`, or
`tests/**`; the owner/helpers own those files.

At delivery time neither `agent-23/p91` (owner) nor a p28 `runtime_engine`
commit had been pushed to origin, so the integrated wiring/ELF run is handed
off below rather than claimed.

## Findings

- **`origin/main` @ `3adb269a` baseline:** wiring verifier `1/12` — only
  `no_placeholder_markers` passes; `ps4_runtime_ports.cpp` still has 3
  forbidden fallback phrases (first: `continuing without` at line 165) and
  black-clear-only ports (`beginFrame(Color::black())`). Matches the legacy s12
  shell.
- **p28 @ `20ad5406` baseline:** wiring verifier `2/12` (`ports_no_black_frame_shell`
  and `no_placeholder_markers`); agent-16 strict source audit `1/10` (only
  `no_placeholder_markers`); combined `verify` `3/22`. No `runtime_engine.{h,cpp}`,
  no `docs/ps4/runtime_entry_v2.md`, no host real-flow test, `ps4_entry.cpp`
  still RuntimeFacade shell (0/9 states, missing gameplay/runtime_boot/story_event/ui
  subsystem groups).
- **p28 + a6/a14 ports (`5b706232`, includes `e78046fa` + `ca9f1fae`):** wiring
  verifier `3/12` — `fallback_paths_removed` now passes (`hits=0`), alongside
  `ports_no_black_frame_shell` and `no_placeholder_markers`. Remaining 9 checks
  are the owner slice (engine module, entry hook, tick, 9 states, 4 subsystem
  groups, telemetry bind/finish, overlay, v2 doc, host flow test).
- **Ports follow-up gap confirmed:** `e78046fa` alone has no
  `Ps4RuntimeConfig::exit_requested`/`lastFrameOk`; `ca9f1fae` adds them.
  Owner should cherry-pick/merge both (agent-14 message 17:06Z).
- **Telemetry real-log probe:** the host probe driving p28
  `RuntimeStateTelemetry` + `AppTelemetry::initialize(log_file_path=...)`
  emitted 9 `STATE` records + 1 `STATE_SUMMARY` (`transitions=9 coverage=9/9
  missing=none current=save_load`) into a real `telemetry.log`; verifier
  `telemetry: 5/5` checks pass (`boot>title>menu>bar>search>result>pause>
  settings>save_load`, monotonic frames/elapsed, dwell, visits, coverage).
- **Owner naming:** agent-23 announced `src/ps4_app/ps4_real_flow.{h,cpp}` with
  `RealFlowEngine` instead of p28's `runtime_engine.{h,cpp}`/`RuntimeEngine`.
  The verifier accepts either (a module under `src/ps4_app` declaring
  `class/struct *Engine` with a `tick/update/step/advance/runFrame/onFrame`
  method, compiled in `src/ps4_app/CMakeLists.txt`, placeholder-free).

## Changes

- `tools/ps4/p91/verify_p91_entry.py` — stdlib-only verifier:
  - `wiring`: engine module, entry hook/construction, engine frame advance,
    nine `enter(RuntimeFlowState::X` states in non-telemetry flow code, all 10
    subsystem groups, `AppTelemetry` + `attachTelemetry`/`finishStateTelemetry`
    in `ps4_entry.cpp`, `overlay_callback` + UI renderer token, ports
    real-present/black-frame check, forbidden fallback phrases, placeholder
    markers, `runtime_entry_v2.md` contract (>=1500 B, 9 states, ps4_entry/GNM/
    build/test/hardware-pending), host flow test source + CMake registration.
    Comments are stripped before checks; telemetry-only files are excluded from
    flow-code checks.
  - `telemetry`: parses real `telemetry.log`, checks schema, seq/prev chain,
    visits, coverage progression, monotonic frame/elapsed, 9/9 coverage, boot/
    title ordering, exactly one matching `STATE_SUMMARY`.
  - `elf`: pure-Python ELF64 parser; checks header and defined real-flow symbol
    groups (boot/gameplay/ui/story_event critical; 9/10 groups required).
  - `verify`: combines optional `--log`, `--elf`, and strict agent-16 audit
    delegation via `--strict-script`/`--strict-out`.
- `tools/ps4/p91/test_verify_p91_entry.py` — 24 unit tests: good fixture
  12/12, legacy s12 shell negative control, RealFlowEngine naming fixture, each
  check's negative control, telemetry grammar failures, synthetic ELF64
  symbols, CLI exit codes 0/1/2 and JSON output.
- `tools/ps4/p91/p91_telemetry_probe.cpp` — host-only capture probe (real
  p28 observer + AppTelemetry file log).
- `tools/ps4/p91/README.md` — commands, check tables, probe build steps,
  baseline notes.
- `reports/evidence/p91-agent49/` — `baseline_main_3adb269a_wiring.json`,
  `baseline_p28_20ad5406_wiring.json`,
  `agent16_baseline_p28_20ad5406_source.json`,
  `baseline_p28_combined_verify.json`,
  `baseline_p28_agent16_verify.json`, `ports_cleanup_a14_5b706232_wiring.json`,
  `telemetry_probe.log`, `telemetry_probe_telemetry_audit.json`.

## Verification

All commands run on this RDP (g++ 15.x/MinGW, CMake, Ninja, Python 3.12,
`PYTHONIOENCODING=utf-8`):

- `python tools/ps4/p91/test_verify_p91_entry.py` -> `Ran 24 tests ... OK`.
- `python tools/ps4/p91/verify_p91_entry.py wiring --repo-root .` on main
  `3adb269a` -> exit 2, `[FAIL] wiring: 1/12 checks passed` (negative control;
  JSON saved).
- Same verifier on detached p28 worktree `20ad5406` -> exit 2, `[FAIL] wiring:
  2/12 checks passed` (JSON saved).
- Same verifier on detached worktree `5b706232` (a6+a14 ports) -> exit 2,
  `[FAIL] wiring: 3/12 checks passed`, `fallback_paths_removed hits=0`.
- Agent-16 strict `entry_audit.py source` on p28 `20ad5406` -> `[FAIL] source:
  1/10 checks passed`; delegated `verify` on p28 -> `[FAIL] verify: 3/22`
  (2 wiring + 1 strict), proving the `--strict-script/--strict-out` merge.
- Host probe build (from p28 `20ad5406` libs): `g++ -std=c++20 -O2 -I src -I
  src/ps4_app p91_telemetry_probe.cpp -o p91_telemetry_probe.exe -L lib
  -ldg_ps4_app -ldg_core -ldg_platform`; run -> `p91_telemetry_probe: states=9
  coverage=9/9`; `verify_p91_entry.py telemetry --log telemetry_probe.log` ->
  `[PASS] telemetry: 5/5 checks passed`.
- Not observed / pending: `agent-23/p91` or equivalent wired entry tree was not
  on origin during this slice, so no wiring/ELF pass on an integrated head was
  claimed; PS4 hardware launch remains unverified (no console).

## Handoff / Next steps

- Owner a23 / integrator: once the wired HEAD is pushed, run:
  `python tools/ps4/p91/verify_p91_entry.py verify --repo-root <worktree>
  --log <captured telemetry.log> --elf <drunken_goddess.elf> --out
  reports/evidence/p91-agent49/final_verify.json --strict-script
  tools/ps4/p28/agent16/entry_audit.py --strict-out
  reports/evidence/p91-agent49/final_agent16.json` (or the script from
  `origin/agent-16/help-p28:tools/ps4/p28/agent16/entry_audit.py`).
- Owner should cherry-pick `agent-14/help-p91` (`5b706232`: a6 fail-fast ports +
  ca9f1fa exit_requested/lastFrameOk) before wiring `runtime_config.exit_requested`
  and checking `ports.fatalError()` for non-zero exit.
- p92: after host build/ctest and GNM-ON ELF build, run `verify` with `--elf`
  and a real captured telemetry log; record hashes in `reports/tasks/p92.md`.
