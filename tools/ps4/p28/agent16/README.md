# p28 agent-16 strict entry acceptance audit

Independent helper verification for p28 (wire the real runtime into the PS4
entry). `entry_audit.py` is deliberately stricter than the baseline
`tools/ps4/p28/verify_p28.py` harness (agent-6): the baseline's source/ELF
patterns can be satisfied by the telemetry-only switch tables and the service
ports, so the baseline passes on the old s12 `RuntimeFacade` service shell.
This audit requires the real flow driver in non-telemetry `src/ps4_app` code.

Stdlib only; Python 3.10+; no toolchain or network needed.

## Subcommands

```powershell
# Strict source/docs/tests audit (10 checks)
python tools/ps4/p28/agent16/entry_audit.py source --repo-root . --out source.json

# Strict PS4 ELF real-flow symbol audit (7 checks; pure-Python ELF64 parser)
python tools/ps4/p28/agent16/entry_audit.py elf --elf out/drunken_goddess.elf --out elf.json

# STATE / STATE_SUMMARY telemetry log audit (5 checks)
python tools/ps4/p28/agent16/entry_audit.py state --log telemetry.log --out state.json

# All three combined
python tools/ps4/p28/agent16/entry_audit.py verify --repo-root . --elf out/drunken_goddess.elf --log telemetry.log --out verify.json

# Unit tests (14 tests, synthetic trees/logs/ELF64)
python tools/ps4/p28/agent16/test_entry_audit.py
```

Exit codes: `0` all checks passed, `2` at least one check failed, `1` usage/IO
error.

## Checks

Source (comments stripped; `runtime_state_telemetry.{h,hpp,cpp}` excluded from
flow-code checks):

1. `entry_real_engine_hook` ΓÇö `ps4_entry.cpp` references a real engine/session/
   boot/UI-flow seam or state-telemetry binding (not only `RuntimeFacade`).
2. `engine_driver_present` ΓÇö non-telemetry `src/ps4_app` code has >=3 driver
   tokens and >=1 flow-critical token (`RuntimeEngine`, `RuntimeSession`,
   `MainGameSession`, `BootFlow`, `UiFlowRuntime`, `RealScreenRenderer`,
   `EventRuntime`, ...).
3. `flow_states_entered_in_flow_code` ΓÇö all nine canonical states
   (`Boot, Title, Menu, Bar, Search, Result, Pause, Settings, SaveLoad`) are
   entered via `enter(RuntimeFlowState::X` from non-telemetry flow code.
4. `all_subsystems_wired` ΓÇö all 10 subsystem groups referenced by non-telemetry
   code: `runtime_boot, story_event, gameplay, ui, render, audio, input, video,
   persistence, assets`.
5. `telemetry_bound_in_entry` ΓÇö entry creates `AppTelemetry`, binds the state
   observer (`attachTelemetry` / `stateTelemetry` / `RuntimeFlowState`), and
   finishes telemetry (`.finish(` / `finishStateTelemetry`) before shutdown.
6. `overlay_ui_rendered` ΓÇö `overlay_callback` assigned and a real UI renderer
   token present.
7. `engine_frame_advance` ΓÇö engine/runtime/session/flow `.tick/.update/.step/
   .advance/.runFrame(` call present.
8. `runtime_entry_v2_doc` ΓÇö `docs/ps4/runtime_entry_v2.md` exists, >=1500 bytes,
   all nine states, `ps4_entry`, `gnm`, `build`, `test`, and hardware-PENDING
   wording.
9. `host_flow_tests` ΓÇö at least one non-telemetry `tests/ps4_app/*.cpp` exercises
   an engine/flow driver or >=3 flow states, and is registered in
   `tests/ps4_app/CMakeLists.txt`.
10. `no_placeholder_markers` ΓÇö no `placeholder|TODO|FIXME|not implemented|
    unimplemented` in non-comment flow code.

ELF (ELF64 little-endian):

1. `elf_header` ΓÇö `ET_DYN`, `EM_X86_64` (62), non-zero entry.
2. `main_defined` ΓÇö global `FUNC main`.
3. `ps4_dt_needed` ΓÇö six PS4 DT_NEEDED libs (`libkernel.so`, `libSceAudioOut.so`,
   `libScePad.so`, `libSceUserService.so`, `libSceVideoOut.so`,
   `libSceGnmDriver.so`), no foreign libs.
4. `ps4_service_imports` ΓÇö >=4 `sceGnm*` undefined imports incl.
   `sceGnmSubmitAndFlipCommandBuffers`, `sceGnmSubmitDone`,
   `sceGnmFlushGarlic`, plus audio/pad/user/video-out imports.
5. `gnm_backend_symbols` ΓÇö `createPs4GcmBackend`, `Ps4GnmBackend`, `Ps4GnmDevice`
   defined.
6. `p28_presenter_telemetry_symbols` ΓÇö `Ps4VideoPresenter`,
   `Ps4VideoPresentation`, `RuntimeStateTelemetry` defined.
7. `real_flow_symbols` ΓÇö defined symbols include the critical groups
   `boot, gameplay, ui, story_event` and at least 9/10 groups overall
   (`persistence, video, audio, input, render, assets`).

State log:

1. `state_records_present` ΓÇö >=9 `STATE` records with all fields
   (`seq, name, prev, trigger, detail, frame, elapsed_ms, dwell_ms, visits,
   coverage`).
2. `state_sequence_consistent` ΓÇö seq 1..N, prev chain, no repeated state,
   visits per state, `coverage=<distinct>/9`, non-decreasing frame/elapsed,
   non-negative dwell.
3. `state_coverage_9_of_9` ΓÇö all nine record names visited.
4. `state_order_boot_title_first` ΓÇö first record is `boot`; `title` appears
   before `menu/bar/search/result`.
5. `state_summary_consistent` ΓÇö exactly one `STATE_SUMMARY` with
   transitions=count, coverage, missing=none, current=last state.

Note: state record names use the telemetry observer's actual spelling
`save_load` (see `src/ps4_app/runtime_state_telemetry.cpp`).
