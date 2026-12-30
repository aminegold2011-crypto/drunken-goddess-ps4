# p28 — Independent verification of owner WIP 20ad5406 + strict entry acceptance audit (helper agent-16)

## Summary

Helper agent-16 verified the owner WIP tree `agent-13/p28` @
`20ad5406c69a530dd7d48cb55086854796d623eb` (base `main` `b4cdd43`) from a clean
detached worktree and delivered a strict, independent acceptance audit tool
(`tools/ps4/p28/agent16/entry_audit.py`, 14 unit tests, README, evidence).

Confirmed on the WIP tree:

- Full host build + `ctest`: **162/162 tests passed**.
- Owner's GNM-ON build script (`scripts/ps4/ci/build-ps4-runtime.sh`) runs
  **end-to-end on Windows** with a clean OpenOrbis v0.5.4 + glslang 16.7.0 +
  PSBC/OpenGNM: ELF/OELF/eboot + fake PKG, **28/28 pkg_validate checks OK**,
  7 validated `.sb` shaders staged.
- `.github/workflows/build-ps4.yml` validation: OK (54 steps, 4 pinned actions,
  toolchain v0.5.4, 0 errors).
- Agent-6 baseline ELF audit (`verify_p28.py elf-audit --profile p28`):
  **34/34 checks pass** on the WIP ELF (p28 + gnm-baseline).
- Agent-6 baseline source audit: **11/13**, failing
  `real_runtime_subsystems_wired` (6/10 groups: assets, audio, input,
  persistence, render, video) and `real_flow_driver_present`.

**The WIP tree does NOT yet satisfy p28 acceptance.** `src/ps4_app/ps4_entry.cpp`
is still the s12 `RuntimeFacade` service shell (black-frame loop) and no
`runtime_engine.*` exists. The strict agent-16 audit fails source **1/10** and
ELF `real_flow_symbols` (missing critical groups `boot, gameplay, ui,
story_event`). The owner stated they are building `RuntimeEngine` +
`ps4_entry`/ports wiring in a follow-up commit; `agent-13/p28` was still
`20ad5406` at report time, so final verification is blocked on that push.

No PS4 hardware was available: console launch, video/audio output and
telemetry on hardware remain **PENDING**.

## Findings

### What the WIP already contains

- `src/ps4_app/runtime_state_telemetry.{h,cpp}` + host tests
  (`tests/ps4_app/test_runtime_state_telemetry.cpp`): 9 states
  (`boot, title, menu, bar, search, result, pause, settings, save_load`),
  `STATE`/`STATE_SUMMARY` telemetry via `dg::core::Telemetry`
  (`runtimeFlowStateName(RuntimeFlowState::SaveLoad) == "save_load"` verified).
- Agent-24 slice in `src/ps4_app/ps4_runtime_ports.{h,cpp}`:
  `attachTelemetry`/`finishStateTelemetry`, overlay callback seam,
  `ReplayRuntimeInput` (`--replay`), `--save-root`, `Ps4VideoPresenter`.
- GNM-ON build path: `scripts/ps4/ci/build-ps4-runtime.sh` now defaults
  `DG_RENDER_PS4_GNM=ON` and uses new `scripts/ps4/ci/gnm_prepare.sh`
  (OpenGNM build + PSBC + glslang shader validation + `.sb` staging); workflow
  updated accordingly. Agent-6's 14:17Z note that the script still forces
  `GNM=OFF` is stale against this WIP tree.

### What is still the old shell

- `src/ps4_app/ps4_entry.cpp`: number of non-comment references to
  `RuntimeEngine`/`RuntimeSession`/`run_runtime_session`/`BootFlow`/
  `MainGameSession`/`UiFlowRuntime`/`RealScreenRenderer`/`EventRuntime`: **0**.
  No `attachTelemetry` / `finishStateTelemetry` / `RuntimeFlowState` binding,
  no `overlay_callback` assignment, no engine tick.
- `src/ps4_app/runtime_facade.cpp`: `start()` only emits milestones; the run
  loop is the port frame loop (exitRequested/beginFrame/stepFrame), not the
  recovered game flow.
- Non-telemetry `src/ps4_app` code contains **0/9** `enter(RuntimeFlowState::X`
  transitions; all 9 state names exist only in `runtime_state_telemetry.*`
  switch tables and host tests.
- Subsystems wired in non-telemetry `ps4_app` code: only the 6 service/port
  groups (`assets, audio, input, persistence, render, video`); missing
  `runtime_boot, story_event, gameplay, ui`.
- `docs/ps4/runtime_entry_v2.md`: missing (0 bytes).
- No host test drives the real engine/flow; `tests/ps4_app` only covers the
  facade lifecycle, paths, window fallback, replay input and the telemetry
  observer (passing tests do not prove the entry drives the game).
- WIP ELF symbols: `Ps4VideoPresenter`, `Ps4VideoPresentation`,
  `RuntimeStateTelemetry`, `PersistenceService`, `AssetRegistry`,
  `VideoService`, `Ps4AudioRuntime`, `RuntimeInput`, `Renderer` present;
  `BootFlow`, `MainGameSession`, `SearchRuntime`, `UiFlowRuntime`,
  `RealScreenRenderer`, `EventRuntime` absent (0 occurrences each in
  `readelf -sW`). This is why agent-6's loose `p28` ELF profile passes while
  the strict `real_flow_symbols` check fails.

### Evidence that the build itself is healthy on Windows

Tooling used by agent-16 (all local to
`C:\Users\RDP\AppData\Local\Temp\opencode\a16-p28-toolchain`):

- OpenOrbis v0.5.4 `toolchain-llvm-18.tar.gz`, sha256
  `3C7CD5BB593CA74FA1C13FD59F3938DC0FC07985167F7275063019E63ABE4526`.
- glslang 16.7.0 Windows (`glslang-win.zip`).
- Python 3.12 with PyYAML 6.0.5 + Mako 1.4.3.
- Git Bash MINGW64; host compiler GCC 14.2 for the host build.

Build command (Git Bash, from the WIP worktree):

```
OO_PS4_TOOLCHAIN=.../openorbis/OpenOrbis/PS4Toolchain \
PS4_OUT_DIR=.../a16-p28-gnm-out \
PS4_BUILD_ROOT=.../a16-p28-gnm-build \
GLSLANG_VALIDATOR=.../glslang/bin/glslang.exe \
PS4_JOBS=8 \
bash scripts/ps4/ci/build-ps4-runtime.sh
```

Result: `render_ps4_gnm=ON`, `gnm_backend=opengnm`, `shader_sb_count=7`,
`packaging=ok`; and `runtime ELF/OELF/eboot + fake PKG complete
(28 pkg_validate checks OK)`.

Artifact hashes (SHA-256, from `SHA256SUMS.txt` / `build-info.txt`):

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `drunken_goddess.elf` | 4,418,088 | `abc48516240509c0c35aa314f74b06286d8d395c4983f439eceda750075ce17d` |
| `drunken_goddess.oelf` | 4,538,696 | `cd0f69ebbe9d0b1a3ab0132023d3916f9d87dbe6f26987978cdf9c360cb3d4e5` |
| `drunken_goddess.eboot.bin` | 3,325,024 | `7384d22280d494fbba54ad13a3f7f62d39f23b7c843bbc86b1725b18f1ff316b` |
| `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` | 6,619,136 | `b14e318eb4e3af4b943bd02655efab8534100ddb5d550cd56a63c1507c51c65c` |
| `libopengnm.a` (build tree) | 440,932 | `fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f` |
| PSBC blob (build tree) | 91,392,117 | `2c7db8745b5d56de41c7a7975b8140ce2963b9d3b25ae1276bbed89162a7290e` |
| `shader-manifest.json` | — | `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2` |

Staged shaders (`app0/assets/shaders/`): `clear.frag.sb`, `dg_2d.frag.sb`,
`dg_2d.vert.sb`, `dg_scene3d.frag.sb`, `dg_scene3d.vert.sb`,
`tri_static.frag.sb`, `tri_static.vert.sb`.

Note: `build-info.txt` records `openorbis_version=unknown` and
`openorbis_sha256=unknown` because the manual toolchain extraction has no
`.dgps4-openorbis-ci` marker file; this does not affect the build result (the CI
workflow sets that marker).

`validate-workflow.py` output:
`validate-workflow: checked .github\workflows\build-ps4.yml (54 steps, 4 pinned
actions, toolchain v0.5.4, 0 error(s))` / `OK`.

## Changes

New-only files on branch `agent-16/help-p28` (do not touch owner or helper
files):

- `tools/ps4/p28/agent16/entry_audit.py` — strict p28 acceptance audit, stdlib
  only. Subcommands `source` (10 checks), `elf` (7 checks, pure-Python ELF64
  parser), `state` (5 checks for `STATE`/`STATE_SUMMARY` logs), `verify`
  (combined). Excludes `runtime_state_telemetry.*` from flow-code checks and
  strips C++ comments, so telemetry-only enum tables cannot satisfy the flow
  checks (unlike the baseline harness). Exit codes: 0 pass, 2 failed checks,
  1 usage/IO error.
- `tools/ps4/p28/agent16/test_entry_audit.py` — 14 unittest tests with synthetic
  source trees, telemetry logs and ELF64 files (wired tree passes; s12 shell
  fails all flow checks; telemetry-only states do not count; missing doc/tests
  fail; placeholder markers fail; ELF parser roundtrip; service-shell ELF fails
  `real_flow_symbols`; foreign DT_NEEDED fails; bad magic raises).
- `tools/ps4/p28/agent16/README.md` — usage and check list.
- `reports/evidence/p28-agent16/` — saved audit outputs:
  - `source_audit_agent6_20ad5406.json`
  - `elf_audit_agent6_20ad5406.json`
  - `entry_source_audit_agent16_20ad5406.json`
  - `entry_elf_audit_agent16_20ad5406.json`
  - `gnm_build_info_20ad5406.txt`
- `reports/helpers/p28-agent-16.md` — this report.

## Verification

All commands were run against the WIP worktree
`C:\Users\RDP\AppData\Local\Temp\opencode\a16-p28-wip` @ `20ad5406` (read-only),
the host build dir `...\a16-p28-host-build`, and the GNM output dir
`...\a16-p28-gnm-out`.

1. Strict audit unit tests:

   ```
   python tools\ps4\p28\agent16\test_entry_audit.py
   Ran 14 tests in 0.078s
   OK
   ```

2. Strict source audit on WIP (`source --repo-root ...\a16-p28-wip`):

   ```
   [FAIL] source: 1/10 checks passed
     [FAIL] entry_real_engine_hook -- hooks=none (legacy RuntimeFacade shell)
     [FAIL] engine_driver_present -- tokens=none flow_critical=none
     [FAIL] flow_states_entered_in_flow_code -- states=0/9 missing=Boot,Title,Menu,Bar,Search,Result,Pause,Settings,SaveLoad enter_calls=0
     [FAIL] all_subsystems_wired -- 6/10 groups: assets,audio,input,persistence,render,video missing=gameplay,runtime_boot,story_event,ui
     [FAIL] telemetry_bound_in_entry -- app_telemetry=True bind=False finish=False state_symbol=False
     [FAIL] overlay_ui_rendered -- overlay_assigned=False ui_renderer=none
     [FAIL] engine_frame_advance -- calls=0
     [FAIL] runtime_entry_v2_doc -- exists=False bytes=0 ...
     [FAIL] host_flow_tests -- real_test_sources=none registered=none
     [PASS] no_placeholder_markers (1/10 only)
   ```

3. Strict ELF audit on the GNM-ON WIP ELF (`elf --elf ...\drunken_goddess.elf`):

   ```
   [FAIL] elf: 6/7 checks passed
     [PASS] elf_header, main_defined, ps4_dt_needed, ps4_service_imports,
            gnm_backend_symbols, p28_presenter_telemetry_symbols
     [FAIL] real_flow_symbols -- 6/10 groups: assets,audio,input,persistence,render,video
            missing_critical=boot,gameplay,ui,story_event
   ```

   Cross-check with `readelf -sW` on the ELF: occurrences of `BootFlow`,
   `MainGameSession`, `BarRuntime`, `SearchRuntime`, `UiFlowRuntime`,
   `RealScreenRenderer`, `EventRuntime`, `EventScript`, `ScriptVm`, `Bcs` are
   all 0; `PersistenceService` 34, `AssetRegistry` 85, `VideoService` 53,
   `Ps4AudioRuntime` 28, `RuntimeInput` 39, `ReplayRuntimeInput` 21,
   `Ps4VideoPresenter` 22, `Renderer` 53, `CueController` 88.

4. Agent-6 baseline harness (`...\a16-p28-existing-tools\verify_p28.py`):

   - `test_verify_p28.py`: 17 tests OK.
   - `source-audit --repo-root ...\a16-p28-wip`: 13 checks, 2 failed
     (`real_runtime_subsystems_wired` 6/10 groups; `real_flow_driver_present`
     hits=RuntimeFlowState). Other 11 pass.
   - `elf-audit --profile p28` on WIP ELF: 34 checks, 0 failed (profiles p28 +
     gnm-baseline; `...-baseline.json` also 0 failed).

5. Host build + tests (WIP, CMake + Ninja + GCC 14.2,
   `-DDG_BUILD_TESTS=ON`):

   ```
   cmake --build ...\a16-p28-host-build -j 8      # 308/308 edges, OK
   ctest --test-dir ...\a16-p28-host-build -j 8 --output-on-failure
   100% tests passed, 0 tests failed out of 162
   ```

   Includes `dg_ps4_app_tests`, `dg_ps4_state_telemetry_tests`,
   `dg_runtime_cli_replay_golden`, `dg_runtime_app_tests` — all pass, but none
   of them exercises a real-flow engine because the WIP has none.

6. GNM-ON PS4 build on Windows (see Findings for exact env/hashes):
   `scripts/ps4/ci/build-ps4-runtime.sh` exited 0, full log saved locally
   (`...\a16-p28-gnm-run.log`, 3,248 lines), `28 pkg_validate checks OK`,
   `render_ps4_gnm=ON`, `gnm_backend=opengnm`, `shader_sb_count=7`.

7. Workflow validation: `python scripts/ps4/ci/validate-workflow.py` → OK
   (54 steps, 4 pinned actions, toolchain v0.5.4, 0 errors).

8. Checked remote `agent-13/p28` before delivery: still
   `20ad5406c69a530dd7d48cb55086854796d623eb`; no follow-up commit to verify.

## Handoff / Next steps

Remaining gaps the owner must close in the follow-up commit (verified absent in
`20ad5406`):

1. Add `src/ps4_app/runtime_engine.{h,cpp}` (or equivalent) that drives the
   recovered runtime: `BootFlow` boot sequence -> title -> menu ->
   difficulty/new-game -> `MainGameSession` bar -> `SearchRuntime` search ->
   result scoring -> pause -> settings -> save/load (`Bcs` save slot +
   `GameUserSettings.ini`), with `EventRuntime`/EventScript VM, real UI
   (`UiFlowRuntime`/`RealScreenRenderer`), GNM 2D/3D renderer, video presenter,
   audio mixer/cues, input (DS4/replay) and `AssetRegistry` wired in.
2. Rewrite `src/ps4_app/ps4_entry.cpp` to construct the engine, bind
   `AppTelemetry` to `Ps4RuntimePorts::attachTelemetry`, set the
   `overlay_callback` to the real UI renderer, tick the engine per frame and
   call `finishStateTelemetry` before shutdown.
3. Enter all nine `RuntimeFlowState` states from the real engine's transition
   points (not only in `runtime_state_telemetry.*`).
4. Add a host test under `tests/ps4_app/` driving the engine through the full
   flow and register it in `tests/ps4_app/CMakeLists.txt`; emit
   `STATE`/`STATE_SUMMARY` logs.
5. Add `docs/ps4/runtime_entry_v2.md` (>=1500 bytes, all nine states, GNM-ON
   build, host tests, explicit hardware-PENDING items).
6. Rebuild GNM-ON ELF and confirm `entry_audit.py verify --repo-root <branch>
   --elf <elf> --log <telemetry.log>` returns 0/22 failed checks, plus owner
   `tests` and agent-6 harness remain green.

Exact rerun commands for the follow-up sha (helper agent-16 or owner):

```powershell
# strict source + ELF
python tools\ps4\p28\agent16\entry_audit.py source --repo-root <branch-dir>
python tools\ps4\p28\agent16\entry_audit.py elf --elf <out>\drunken_goddess.elf
# state log from a real-flow host run (must contain 9 states + STATE_SUMMARY)
python tools\ps4\p28\agent16\entry_audit.py state --log <telemetry.log>
# combined
python tools\ps4\p28\agent16\entry_audit.py verify --repo-root <branch-dir> --elf <out>\drunken_goddess.elf --log <telemetry.log>
```

No PS4 hardware was available, so console boot/rendering/audio/video/input and
on-device telemetry remain **PENDING** and must not be claimed as passing. The
host/ELF/build results above are host-side evidence only.
