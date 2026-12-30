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

At initial delivery time neither `agent-23/p91` (owner) nor a p28
`runtime_engine` commit had been pushed to origin, so the integrated wiring/ELF
run was handed off below. Follow-up rounds added the p95-base preservation
audit (8 checks, 32 unit tests), the one-shot candidate runner, and verified
`agent-15/help-p91` @ `f964d46c` plus the wired owner head `agent-23/p91` @
`6d4211a6` (verifier 30/30, strict 10/10, clang PS4 6/6, full MSVC build +
ctest 188/189 with only the known pre-existing `gameplay.scoring_ui` failure).
PS4 GNM-ON ELF and console behavior remain PENDING (no PS4 toolchain/console
on this runner).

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

## Follow-up (2026-12-30 17:45–18:00Z): p95 preservation audit + a15 f964d46c verification

### Summary

Added the `p95` subcommand (`audit_p95_preservation`, 8 checks) to
`tools/ps4/p91/verify_p91_entry.py` and 8 new unit tests (32 total). The audit
pins the p95 integration-base pieces that are silently lost when p28
`ps4_app` files are copied wholesale: p29 `device_markers.{h,cpp}` in CMake,
marker includes/5 formatters in entry+ports, `test_device_markers.cpp`,
`--console-commands-check`, `--simulate-fatal`, executable memory telemetry
hooks, and p28 `runtime_state_telemetry`/`replay_runtime_input` modules + the
4 p28 tests. `verify --p95` runs it together with wiring/telemetry/ELF.

Verified candidates on detached worktrees + clean host MSVC/Ninja builds:

- `agent-15/help-p91` @ `f964d46c` (dc04093e + p28 `runtime_engine.{h,cpp}` +
  `test_runtime_engine.cpp`/`test_runtime_real_flow.cpp` + additive CMake
  links, 6 files +2308/-1): `wiring 9/12`, `p95 8/8`, agent-16 strict source
  `7/10`. Remaining failures are only the owner entry/doc slice:
  `entry_wires_runtime_engine`, `telemetry_bound_and_finished_in_entry`,
  `runtime_entry_v2_doc` (agent-16: `entry_real_engine_hook`,
  `telemetry_bound_in_entry`, `runtime_entry_v2_doc`).
- Host MSVC 19.44 / Ninja Release build in `C:\dgps4-a49-work\build-a15`
  (incremental 23 steps): RC=0; `ctest`: 187/188 PASS, only pre-existing
  failure `#138 gameplay.scoring_ui` (fails identically on p95 base per
  agent-14). `dg_ps4_runtime_engine_tests` PASS, `dg_ps4_runtime_real_flow_tests`
  PASS (visits 9/9 states, `telemetry_coverage=9/9`, round hash
  `18ab32864d7c9869`).
- Golden check: p28's `round.trace.size() == 547` was adapted to `559` in
  f964d46 (`tests/ps4_app/test_runtime_real_flow.cpp:374`) because p95's
  newer `main_game_session` produces 559 entries (p20 bar rules + p86
  scoring). Confirmed with a control tree (`dc04093e` + raw p28 files): 547
  fails, 559 passes — the change is a real p95-base trace difference, not a
  test weakening; `visited_states` (15, MapEntry..GameOver) and ticks (32)
  unchanged.
- clang++ 20.1.8 `-std=c++17 -fsyntax-only -Wall -Wextra -Wpedantic`:
  `runtime_engine.cpp` host RC=0 and `DG_TARGET_PS4=1 DG_PS4_GNM=1` RC=0;
  `ps4_runtime_ports.cpp` and `ps4_entry.cpp` (still legacy shell on this
  branch) PS4+GNM RC=0.
- `dc04093e` (ports/telemetry only): `wiring 3/12`, `p95 7/8`
  (`runtime_engine` tests missing); `44401792` p95 base: `p95 6/8`,
  `wiring 1/12`.

### One-shot candidate runner

Added `tools/ps4/p91/verify_candidate.ps1` (Windows): for a checked-out
candidate worktree it runs `verify_p91_entry.py verify --p95` (optional
`--log`/`--elf`), the agent-16 strict audit, clang++ syntax-only for the p91
files (host where legal, `DG_TARGET_PS4=1 DG_PS4_GNM=1` for entry/ports/engine),
and optionally a Release CMake/Ninja build + `ctest` accepting only the known
p95 pre-existing failure (`-ExpectedCtestFailure gameplay.scoring_ui`,
otherwise the stage fails). Tested on f964d46c with `-SkipBuild` and with the
existing `build-a15` tree: clang stage `PASS 6 checks`; build/ctest stage
`PASS rc=8 total=188 failed=gameplay.scoring_ui expected=gameplay.scoring_ui`;
verify 24/30 and strict 7/10 reported FAIL as expected for the unwired entry.
Outputs: `reports/evidence/p91-agent49/scripttest_a15_f964d46_*` and
`scripttest_build_*`.

Telemetry on the p95+a15 base: rebuilt `p91_telemetry_probe.cpp` with MSVC
(`cl /std:c++20 /O2 /MD /EHsc`) against the f964d46 `dg_ps4_app.lib`,
`dg_core.lib`, `dg_platform.lib`; ran it to produce
`reports/evidence/p91-agent49/telemetry_probe_f964d46.log` (9 `STATE` records
+ 1 `STATE_SUMMARY`, `coverage=9/9 current=save_load`); verifier `telemetry`
= `5/5 PASS` (`telemetry_probe_f964d46_audit.json`). Confirms the p28
`RuntimeStateTelemetry` observer + p95 `AppTelemetry` file log work together on
the integrated base.

### Evidence added

`reports/evidence/p91-agent49/`: `baseline_p95_44401792_p95.json`,
`candidate_a15_dc04093e_wiring.json`, `candidate_a15_dc04093e_p95.json`,
`candidate_a15_dc04093e_agent16_source.json`,
`candidate_a15_f964d46_wiring.json`, `candidate_a15_f964d46_p95.json`,
`candidate_a15_f964d46_agent16_source.json`,
`candidate_a15_f964d46_ctest.txt`,
`candidate_a15_f964d46_clang_syntax.txt`.

### Still pending

Owner `agent-23/p91` (entry rewrite + `docs/ps4/runtime_entry_v2.md`) was not on
origin at 18:00Z; agent-13/agent-1 own the entry rewrite/doc. Final run on the
wired head remains: `verify --p95 --log <real log> --elf <PS4 ELF> --strict-script
entry_audit.py`, clean host ctest, PS4 clang syntax, and ELF/telemetry evidence.
PS4 console launch remains PENDING (no hardware).

## Final verification (2026-12-30 18:30–18:40Z): owner `agent-23/p91` @ `6d4211a6`

### Head verified

Owner pushed `agent-23/p91` @ `6d4211a677f80b335d576c0be6a12a5e36df1bd3` on base
`f964d46c` (p95 base + a15 ports/telemetry + p28 RuntimeEngine): 7 files,
`+1100/-9` — `src/ps4_app/ps4_entry.cpp` (+389/-9, wired RuntimeEngine flow),
`src/ps4_app/ps4_runtime_ports.{h,cpp}` (+11, additive `frame_step` hook at top
of `stepFrame()`), `docs/ps4/runtime_entry_v2.md` (new, 14,105 B),
`tests/ps4_app/test_entry_real_flow.cpp` (new, 277 lines), registration in
`tests/ps4_app/CMakeLists.txt`, `reports/tasks/p91.md`. No
`runtime_engine.*`/`device_markers.*` changes.

### Results (all independent, this RDP)

- `verify_candidate.ps1 -Worktree C:\dgps4-a49-work\a23-p91 -StrictScript
  entry_audit.py -SkipBuild` -> `ALL STAGES PASSED`: `verify_p91_entry` **30/30**
  (wiring **12/12**, p95 **8/8**, agent-16 strict **10/10**), `clang_syntax`
  **6/6** (`ps4_entry.cpp`, `ps4_runtime_ports.cpp` under
  `DG_TARGET_PS4=1 DG_PS4_GNM=1`; `runtime_engine.cpp` host+PS4+GNM;
  `runtime_state_telemetry.cpp`/`replay_runtime_input.cpp` host; clang 20.1.8
  `-std=c++17 -fsyntax-only -Wall -Wextra -Wpedantic`).
- Full run with fresh MSVC 19.44 Release/Ninja build in
  `C:\dgps4-a49-work\build-a23-p91` -> `ALL STAGES PASSED`; ctest **189 tests,
  188 passed**, only pre-existing `#138 gameplay.scoring_ui` failed (the runner
  accepts exactly that failure; matches p95 base/a15 failure and owner report).
  `dg_ps4_entry_real_flow_tests` PASS (1.11 s); all `dg_ps4_*`,
  `dg_device_markers_tests`, `dg_replay_runtime_input_tests` PASS.
- Real host log captured from the owner test binary
  (`dg_ps4_entry_real_flow_tests.exe <log>` -> PASS):
  `reports/evidence/p91-agent49/owner_a23_6d4211a6_entry_flow.log` (1,730 B,
  sha256 `37eb01455dd88ad78c5881c616710895456cdfd056074f13e6d4bc0afd8b74d7`),
  9 `STATE` records + 1 `STATE_SUMMARY` (`transitions=9 coverage=9/9 missing=none
  current=save_load frame=8`), order
  `boot>title>menu>bar>search>result>pause>settings>save_load`. Verifier
  `telemetry` **5/5 PASS**; agent-16 `entry_audit.py state` **5/5 PASS**.
- File hashes match owner report: `ps4_entry.cpp`
  `13911fba020929341ecf9d16056761f6f63fe12c4008b34c8d99c7548372d5c1` (20,354 B),
  `ps4_runtime_ports.cpp`
  `daa359f496b513bc9266c789d69cb9483807c64587c0137f22f39a3957f77c35`,
  `ps4_runtime_ports.h`
  `395f74720a9ff6d71b94d673df03c6ae06de4b8062eef045b4599359498549c7`,
  `test_entry_real_flow.cpp`
  `4095c360e40f5da31265a35e4aa385d75aa8c8d33b60226657ea534360ed513d`,
  `docs/ps4/runtime_entry_v2.md`
  `8d5ea5d93ff916729a53d5162db763e145d4e2dab354b4939c5e360a55a1f045`.

### Wiring review (read of `ps4_entry.cpp` + ports/engine)

- `runtime_config.frame_step` calls `engine.tick(delta)` at the start of every
  ports frame; `frame_observer` records frame telemetry (+memory snapshot every
  300 frames) then `flow.advance()` performs exactly one real transition per
  presented frame: `start()` -> boot/title, then `beginNewGame`,
  `launchGameplay`, `openSearch`, `completeSearch(true)`, `pauseGame`,
  `openSettings`, `openSaveLoad`; `exit_requested` is true on flow complete or
  fail. Frame 1 draws title, frame 8 draws save_load and completes -> 8 frames,
  9/9 states. Matches `test_entry_real_flow.cpp` (asserts `frames==8`,
  `overlay_callback_frames==8`, 9 STATE + 1 SUMMARY).
- `runtime_config.overlay_callback` lazily constructs one
  `dg::ui::D04RenderSink` for the active renderer and calls
  `engine.renderOverlay(sink, error)`; `engine_config.overlay_callback` is a
  non-empty no-op observer so the engine's host `SoftwareQuadSink` is not used.
  On overlay failure the ports set `fatal_error`, `exitRequested()` stops the
  pump (so no hang), and `main` logs + returns 1. `engine.initialize()`
  failure (missing bundle/font/data) returns 1 before `start()`.
- Telemetry: `AppTelemetry` created before engine; `attachTelemetry` binds
  `RuntimeStateTelemetry`; `finishStateTelemetry()` (engine_ready guard) emits
  the single `STATE_SUMMARY` before `engine.shutdown()` and
  `telemetry.shutdown()`; engine dtor is `= default` and does not touch
  telemetry after shutdown. p95 hooks preserved: `--console-commands-check`
  before logger/telemetry, `--simulate-fatal` after telemetry init + flush,
  measured executable memory usage, startup + 300-frame memory snapshots,
  5 device-marker formatters, and the 4 p28 platform tests.
- Launch options (`--replay/--save-root/--asset-root/--repo-root/
  --movies-manifest/--language`) parsed before core `parse_cli`, supporting
  both `--opt VALUE` and `--opt=VALUE`; `--` passthrough retained.

### Console blocker evidence (for p92 / packaging; p91 itself is host-verified only)

`ps4_entry.cpp` sets `allow_missing_assets=false` with `repo_root=/app0`, so a
packaged run fails closed unless `/app0` contains the recovered inputs read by
`RuntimeEngine::initialize()` (`runtime_engine.cpp:302-531`):

- `analysis/fonts/font_atlas_manifest.json` (committed, 4,096,679 B)
- `analysis/fonts/atlas/` pages — **not in git**; baked via
  `tools/.../bake_font_atlas.py` (must be staged at this path)
- `data/ui/font_manifest.json` (57,142 B)
- `analysis/ui/layouts/**` (committed, 104 files, 3,316,801 B) +
  `analysis/ui/widget_inventory.json`
- `analysis/ui/runtime/ui_texture_index.json` (56,881 B)
- `analysis/ui/runtime/p18_flow_bindings.json` (294,157 B)
- `analysis/gameplay/story_bundle.json` (3,475,630 B)
- `data/audio/audio_cue_manifest.json` (125,487 B)
- prepared movies manifest: entry resolves
  `/app0/assets/prepared_movies_manifest.json` (already staged by
  `scripts/ps4/ci/build-ps4-full-package.sh` line 444 when
  `PS4_PREPARED_MOVIES_MANIFEST` is set), else
  `/app0/analysis/video/prepared_movies_manifest.json`
- `/app0/assets` dgpack bundles + manifest (`allow_missing_assets=false` fails
  on mount error; `verify_pack_sha256=true`)
- default save root on PS4 is `/data/<appName>/save`, cache
  `/temp0/<appName>/cache` (`src/platform/paths_ps4.cpp`); `ensure_directories`
  failure stops init, so console run should confirm `/data` writability or pass
  `--save-root /temp0/...`.

`scripts/ps4/package_full.py:118` restricts staged extras to
`ALLOWED_EXTRA_STAGE_PREFIXES = ("assets/", "movies/")` (enforced line 953), so
`analysis/**` and `data/**` cannot currently be staged under `/app0`. Packaging
(p92) must allow + stage them (plus baked atlas pages) for the real entry to
boot on console. No placeholder/fallback was added to bypass this.

### Helper branches cross-checked

- `agent-1/help-p91` @ `931737e` (doc + `test_ps4_entry_flow.cpp`): wiring
  10/12 (only entry hook + entry telemetry binding failing), p95 8/8, agent-16
  strict 8/10, host telemetry log 5/5. Its doc is superseded by the owner's
  `runtime_entry_v2.md`; its test registration collides with a17's only at the
  end of `tests/ps4_app/CMakeLists.txt` (keep both blocks, each closing
  `endif()`).
- `agent-17/help-p91` @ `1203f6b` (independent `test_runtime_engine_host.cpp`,
  PASS 668 checks) adds an additive CMake target. Combined a1+a17 scratch merge
  (`9ec8d1b`) passed verifier/agent-16/clang; full build was superseded by the
  owner head before completing.
- `agent-13/help-p91` (p28 5b7ab1b GNM port) was in progress; `6d4211a6` does
  not include GNM build-script/source additions, so GNM-ON ELF build and
  `verify_p91_entry.py elf` remain PENDING for p92's integrated tree. PS4
  hardware launch is PENDING (no console).

### Evidence added (this round)

`reports/evidence/p91-agent49/`: `owner_a23_6d4211a6_verify.{json,txt}`,
`owner_a23_6d4211a6_agent16.{json,txt}`,
`owner_a23_6d4211a6_clang_syntax.txt`,
`owner_a23_6d4211a6_full_{verify,agent16,summary}.{json,txt}`,
`owner_a23_6d4211a6_full_clang_syntax.txt`,
`owner_a23_6d4211a6_full_build_ctest.txt` (build+ctest log; 189 tests, only
scoring_ui failed), `owner_a23_6d4211a6_entry_flow.log`,
`owner_a23_6d4211a6_entry_flow_audit.json`,
`owner_a23_6d4211a6_entry_flow_agent16_state.json`,
`candidate_a1_931737e_{wiring,p95,telemetry,agent16_source}.json`,
`int_a1_a17_{verify,agent16,clang_syntax}.*`.

### Final status

Owner head `agent-23/p91` @ `6d4211a6` passes every host/static check
independently reproducible here (verifier 30/30 with p95, agent-16 strict 10/10,
clang PS4 syntax 6/6, MSVC Release build + ctest 188/189 with only pre-existing
`gameplay.scoring_ui`, real 9-state telemetry log 5/5). Still PENDING and not
claimed: PS4 GNM-ON ELF link/symbol audit, packaging staging of `analysis/**` +
`data/**`, and console launch/telemetry capture.
