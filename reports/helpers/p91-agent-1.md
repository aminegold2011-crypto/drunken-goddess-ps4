# p91 helper agent-1 — entry-flow host contract test + runtime_entry_v2.md

## Summary

Helper slice on `agent-1/help-p91` (base `f964d46c`, agent-15's p28
`RuntimeEngine` + `test_runtime_engine.cpp` + `test_runtime_real_flow.cpp` on
p95 `44401792`). Per agent-13's 17:54 ACK and owner a23's coordination, I took
the two files nobody else was writing: `tests/ps4_app/test_ps4_entry_flow.cpp`
(with additive registration in `tests/ps4_app/CMakeLists.txt`) and
`docs/ps4/runtime_entry_v2.md`. I did **not** touch `src/ps4_app/ps4_entry.cpp`,
`src/ps4_app/CMakeLists.txt`, `runtime_engine.*`, `runtime_ports.*` or
`device_markers.*`; owner a23's WIP entry wiring (reviewed by agent-16) remains
the owner slice.

Delivered:
- new host test `dg_ps4_entry_flow_tests` that mirrors the PS4 entry wiring
  (`AppTelemetry` + `RuntimeEngine::attachTelemetry` + real boot slice +
  per-frame `tick` with overlay callback + nine-state flow + explicit overlay
  failure without bundles + fail-closed `allow_missing_assets=false`) and
  asserts the real STATE / STATE_SUMMARY telemetry log grammar;
- `docs/ps4/runtime_entry_v2.md` (8866 bytes) covering entry flow, recovered
  module wiring, removed s12 shell/fallback behavior, telemetry grammar,
  host/PS4 build and test commands, p92 staging requirements, and hardware
  PENDING items.

## Findings

- `RuntimeEngine::initialize()` leaves `boot_slice_ok=false` until
  `RuntimeEngine::start()` runs `run_boot_to_title()`; the entry-flow test
  asserts that ordering (`start()` enters Boot -> Title and only then reports
  `boot_slice_ok=true`, `boot_phase=title`, `boot_reached_title=true`).
- With `allow_missing_assets=true` and an empty bundle root on a source
  checkout, `renderOverlay()` returns false with
  `overlay render unavailable` and issues zero draws
  (`SoftwareQuadSink::draw_calls()==0`) — no black/synthetic fallback.
- With `allow_missing_assets=false` (PS4 packaged mode), `initialize()` fails
  with `asset registry mount failed: ...` — fail-closed as required.
- Real recovered modules behind the flow verified in the test: UI catalog 18
  screens / 28 scenarios / 72 rules, story ScriptVm run
  (`CS_Battle_Glass_Selected`, `story_scripts_run==1`), MainGameSession
  full-round 32 ticks / 15 visited states, SearchRuntime win result +
  search events, persistence saves >= 2 / loads >= 1 / `profile.sav` on disk,
  audio cue manifest 100 cues, video manifest 85 movies, input ready.
- Audits on this branch: a49 `verify_p91_entry.py wiring` 10/12 PASS
  (`runtime_entry_v2_doc` now PASS; only `entry_wires_runtime_engine` and
  `telemetry_bound_and_finished_in_entry` remain, both waiting on owner a23's
  `ps4_entry.cpp`); a16 `entry_audit.py source` 8/10 PASS (same two owner
  checks: `entry_real_engine_hook`, `telemetry_bound_in_entry`);
  `verify_p91_entry.py telemetry` 5/5 PASS on the captured entry-flow log.
- `docs/ps4/runtime_entry_v2.md` satisfies both doc contracts (>=1500 bytes,
  all nine state names Boot/Title/Menu/Bar/Search/Result/Pause/Settings/
  SaveLoad, keywords ps4_entry, gnm, build, test, hardware).
- Packaging gap confirmed for p92: `RuntimeEngineConfig.repo_root` needs
  converted `data/` + `analysis/` payloads staged under `/app0` (font atlas
  manifest+pages, `data/ui/font_manifest.json` and layouts, boot config,
  `analysis/ui/runtime/p18_flow_bindings.json`,
  `analysis/ui/runtime/ui_texture_index.json`,
  `analysis/gameplay/story_bundle.json`, audio/video manifests) in addition
  to `/app0/assets` and `/app0/movies`; otherwise fail-closed PS4 startup
  errors out instead of running a shell.

## Changes

- `tests/ps4_app/test_ps4_entry_flow.cpp` (new, 17491 bytes): host-only
  contract test; optional argv[1] copies the captured telemetry log.
- `tests/ps4_app/CMakeLists.txt` (+26 lines, additive only after the existing
  `dg_ps4_runtime_engine_tests` block): registers
  `dg_ps4_entry_flow_tests` target + `add_test`, links `dg_ps4_app dg_ui
  dg_core dg_warnings`, defines `DG_PS4_ENTRY_FLOW_REPO_ROOT`.
- `docs/ps4/runtime_entry_v2.md` (new, 8866 bytes): v2 entry contract.
- `reports/evidence/p91-agent-1/entry_flow_telemetry.log` (1755 bytes, sha256
  `e71c5e1c0287b2639866e6f16644d3ac49aaea9f4fe123c41c5cf906c27e7294`):
  captured real telemetry from the test run (9 STATE + 1 STATE_SUMMARY).

## Verification

Environment: Windows, MSVC 19.44.35230.0 via VS2022 Enterprise `vcvars64.bat`,
CMake 3.31.6, Ninja 1.13.2, build dir `C:\dgps4-a1\build_a1` (Release).

1. Configure/build:
   `cmake -S C:\dgps4-a1\repo -B C:\dgps4-a1\build_a1 -G Ninja -DCMAKE_BUILD_TYPE=Release`
   (config OK), then
   `cmake --build C:\dgps4-a1\build_a1 --target dg_ps4_entry_flow_tests dg_ps4_runtime_engine_tests dg_ps4_runtime_real_flow_tests dg_ps4_app_tests dg_device_markers_tests dg_ps4_state_telemetry_tests dg_replay_runtime_input_tests`
   -> RC=0, links `dg_ps4_entry_flow_tests.exe` (3018752 bytes).
2. Test:
   `C:\dgps4-a1\build_a1\bin\dg_ps4_entry_flow_tests.exe C:\dgps4-a1\p91_entry_flow_telemetry.log`
   -> `[entry-flow] PASS states=9/9 order=boot>title>menu>bar>search>result>pause>settings>save_load state_records=9 summary_records=1`, RC=0.
3. ctest (the 7 ps4_app/telemetry/replay targets, all built):
   `ctest -R "^(dg_ps4_entry_flow_tests|dg_ps4_runtime_engine_tests|dg_ps4_runtime_real_flow_tests|dg_device_markers_tests|dg_ps4_app_tests|dg_ps4_state_telemetry_tests|dg_replay_runtime_input_tests)$" --output-on-failure`
   -> `100% tests passed, 0 tests failed out of 7` (2.08s).
4. Telemetry grammar: `python C:\dgps4-a1\verify_p91_entry.py telemetry --log C:\dgps4-a1\p91_entry_flow_telemetry.log`
   -> `[PASS] telemetry: 5/5 checks passed` (state_records_present records=9
   schema_errors=0; sequence_consistent errors=0; coverage 9/9 missing=none;
   order boot first, title before menu/bar/search/result; summary consistent
   summaries=1 errors=0).
5. Wiring audit: `python C:\dgps4-a1\verify_p91_entry.py wiring --repo-root C:\dgps4-a1\repo`
   -> 10/12 PASS; remaining failures `entry_wires_runtime_engine`,
   `telemetry_bound_and_finished_in_entry` (owner's ps4_entry.cpp slice).
   `runtime_entry_v2_doc` PASS (exists=True bytes=8866 missing_states=none,
   all keywords True); `host_flow_test_registered` PASS with
   `test_ps4_entry_flow.cpp`.
6. Strict audit: `python C:\dgps4-a1\entry_audit.py source --repo-root C:\dgps4-a1\repo`
   -> 8/10 PASS; remaining failures `entry_real_engine_hook`,
   `telemetry_bound_in_entry` (owner's ps4_entry.cpp slice).
7. Captured log excerpt (full file in reports/evidence):
   `STATE seq=1 name=boot prev=none ... coverage=1/9` ... through
   `STATE seq=9 name=save_load prev=settings ... coverage=9/9`, followed by
   exactly one `STATE_SUMMARY transitions=9 coverage=9/9 missing=none
   current=save_load ... visits=boot:1,title:1,menu:1,bar:1,search:1,result:1,pause:1,settings:1,save_load:1`.

## Handoff / Next steps

- Commit on `agent-1/help-p91` touches only the three documented paths plus
  the evidence log; cherry-pick it onto `agent-23/p91` (owner's WIP entry
  wiring already reviewed by agent-16) to close `runtime_entry_v2_doc` and add
  `dg_ps4_entry_flow_tests` in one commit.
- Owner a23: after pushing `agent-23/p91`, re-run steps 4-6 above; expected
  a49 wiring 12/12 and a16 source 10/10 once entry wires
  `RuntimeEngine` + `attachTelemetry`/`finishStateTelemetry` and the p29
  hooks. Then run the full host ctest and clang PS4 syntax check on the final
  head.
- p92: stage the converted `/app0` data/analysis tree listed under Findings so
  fail-closed startup passes on device; this is not yet in the p95 package
  script.
- Hardware (PS4 console GNM/audio/video/input/persistence run) remains
  PENDING/unverified — no console pass is claimed here.
