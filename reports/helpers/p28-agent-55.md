# p28 helper — agent-55 independent verification of RuntimeEngine (host real-flow integration)

## Summary

Independent helper verification of task **p28** (`RuntimeEngine` core, owner agent-13,
`origin/agent-13/p28 @ 5b7ab1b0`, code commit `764da22b`) on branch
`agent-55/help-p28`.

I re-built the owner tree from a clean checkout with MSVC 19.44.35230 x64 +
CMake 3.31.6 + Ninja 1.13.2 (`-DDG_CXX_STANDARD=20`), reproduced the owner's
**164/164** CTest result, wrote an independent stdlib-only verifier
(`tools/ps4/p28/agent55/verify_runtime_engine.py`, 24 checks, 23 unit tests) plus
an independent host acceptance trace test
(`tests/ps4_app/test_runtime_engine_trace.cpp`) that binds a real
`dg::core::Telemetry` log file through `RuntimeEngineConfig::telemetry`, drives
all nine canonical `RuntimeFlowState` states through the public API, then reads
the log back from disk and checks the `STATE` / `STATE_SUMMARY` contract.

I also cherry-picked the two additive helper slices — agent-17 host integration
test (`ce57e7bb`, `c71aa794`) and agent-43 story-event real-flow test
(`ea3e0b64`) — onto my branch with an additive CMake conflict resolution and
rebuilt/re-ran the full suite: **167/167 CTest tests pass** (164 owner + 3
helper tests: trace, host, story_flow). The owner engine files remain
byte-identical (sha256 pinned). Strict independent entry audit
(agent-16 `entry_audit.py source`) reproduces **7/10**; the 3 remaining
failures are p91-owned entry wiring/telemetry binding and the v2 doc, not p28
engine defects.

## Changes

Base: `origin/agent-13/p28 @ 5b7ab1b0` (owner p28). Branch `agent-55/help-p28`:

| Commit | Author | Content |
|---|---|---|
| `a111fdce` | agent-55 | `tools/ps4/p28/agent55/verify_runtime_engine.py` (+1017), `test_verify_runtime_engine.py` (+224), `tests/ps4_app/test_runtime_engine_trace.cpp` (+257), `tests/ps4_app/CMakeLists.txt` (+26), `reports/evidence/p28-agent55/runtime_engine_state.txt` (+10) |
| `ce57e7bb`, `c71aa794` | agent-17 | `tests/ps4_app/test_runtime_engine_host.cpp` (667 checks), additive CMake target, `reports/helpers/p28-agent-17.md` |
| `ea3e0b64` | agent-43 | `tests/ps4_app/test_runtime_story_flow.cpp`, additive CMake target, `reports/helpers/p28-agent-43.md` |

Plus this report and evidence files under `reports/evidence/p28-agent55/`:

- `verify_runtime_engine_combined.json` — combined `all` audit (24/24 PASS).
- `verify_p28_source_combined.json` — agent-6 harness `source-audit` (13/13).
- `entry_audit_source_combined.json` — agent-16 strict entry audit (7/10).
- `ctest_host_combined.txt` — full 167-test CTest log.
- `build_host_combined.txt` — incremental Ninja build log.
- `runtime_engine_state.txt` — real telemetry log (9 `STATE` + 1 `STATE_SUMMARY`).

What `verify_runtime_engine.py` checks (stdlib only, exit 0 pass / 2 fail / 1 IO):

- `source-audit` (14 checks): engine files present; sha256 pins for
  `runtime_engine.h`/`.cpp` (owner slice byte-identical unless
  `--allow-engine-drift`); required API types/config fields/methods; all 10
  recovered subsystem module groups (`boot`, `ui_flow`, `overlay_renderer`,
  `story_event`, `gameplay_session`, `persistence`, `assets`, `audio`, `video`,
  `input`) include+call tokens; exactly 9 distinct
  `state_telemetry.enter(RuntimeFlowState::X)` calls; telemetry bind/finish
  lifecycle over real `RuntimeStateTelemetry`; overlay seam (`RealScreenRenderer`
  over real textures/fonts, explicit `"overlay render unavailable: "` error,
  host `SoftwareQuadSink` only behind `status.overlay_real_assets`, never inside
  `render_overlay`); placeholder/stub marker scan (whitelisting only the negated
  comment "never falls back to synthetic drawing or fake data"); no PS4 SDK
  headers; CMake wiring of `runtime_engine.cpp` + 15 recovered link targets and
  no `dg_runtime_app` link; host test targets registered and real-flow test
  host-guarded; host tests cover 9/9 states + real modules; additive helper
  tests wired when present; optional (non-required) p91 entry-wired info check.
- `state-audit` (6 checks): parses real `STATE seq=.. name=.. prev=.. trigger=..
  detail=.. frame=.. elapsed_ms=.. dwell_ms=.. visits=.. coverage=N/9` and
  `STATE_SUMMARY transitions=N coverage=9/9 missing=none current=<state> ...`
  records emitted by `dg::core::Telemetry`; verifies 9/9 canonical states
  (`runtimeFlowStateName` spellings incl. `save_load`), seq/prev chain from
  `none`, monotonic coverage to 9/9, single summary, transitions/visits contract.
- `ctest-log` (4 checks): summary 100% / 0 failed, parsed test count equals
  summary total and >= `--min-tests`, no non-Passed tests, required runtime
  tests present and Passed.
- `all`: combines source + optional state + optional ctest audits into one JSON.

`test_runtime_engine_trace.cpp` (ctest target
`dg_ps4_runtime_engine_trace_tests`) drives `initialize/start/tick/beginNewGame/
launchGameplay/openSearch/completeSearch/pauseGame/openSettings/openSaveLoad/
tick/shutdown`, checks overlay callback invoked once per tick, checks real
status counts (18 screens / 28 scenarios / 72 rules / 126 scripts / 100 cues /
85 movies, round hash length 16, 32 ticks, 15 visited states), reads the real
telemetry log from disk and asserts 9 `STATE` records + 1 `STATE_SUMMARY
transitions=9 coverage=9/9 missing=none current=save_load` with full visits map.
`DG_P28_AGENT55_TRACE_LOG` persists the log for evidence; otherwise temp dir.

## Verification

All commands run on `C:\dgps4-a55\repo` with MSVC `vcvars64.bat`, CMake 3.31.6,
Ninja 1.13.2, Python 3.12.10. Build dirs are outside the repo
(`C:\dgps4-a55\build-p28-owner`).

1. **Owner tree (before cherry-picks)** — configure/build/ctest in
   `build-p28-owner` (logs `logs/{configure_owner,build_owner,ctest_owner}.log`):
   - `100% tests passed, 0 tests failed out of 164` (Total Test time 60.41 s);
     `157/164 dg_ps4_runtime_real_flow_tests Passed 0.70 s`,
     `158/164 dg_ps4_runtime_engine_tests Passed 0.79 s`.
   - `dg_ps4_runtime_engine_tests.exe` -> `dg_ps4_runtime_engine_tests: PASS`.
   - `dg_ps4_runtime_real_flow_tests.exe` ->
     `[real-flow] boot=Title boot_writes=2 flow_final=gameplay score=30
     pause_opens=1 settings_opens=1 round_hash=ae59211c19d6af4e search_result=2
     save_loads=1 telemetry_coverage=9/9` / `all checks passed`.
   - Engine hashes:
     `runtime_engine.h = 2723233202051927393fcca95cb58bdb98b37b25dcb810ed6d249e05d8357f29`,
     `runtime_engine.cpp = fa426480a5fa03e60aab9fb99cf73d04aa38ed74088a472c8126e6b2fe0b5b37`.
   - `python tools\ps4\p28\verify_p28.py source-audit --repo-root .` ->
     `[PASS] source-audit: 13 checks, 0 failed`; `test_verify_p28.py` ->
     `Ran 17 tests ... OK`.
   - agent-16 `entry_audit.py source --repo-root .` (extracted from
     `origin/agent-16/help-p28` to `work-a55/agent16/`) ->
     `[FAIL] source: 7/10 checks passed`: failed `entry_real_engine_hook`
     (`hooks=none (legacy RuntimeFacade shell)`), `telemetry_bound_in_entry`
     (`app_telemetry=True bind=False finish=False state_symbol=False`),
     `runtime_entry_v2_doc` (`exists=False ...`) — all p91-owned.

2. **Combined helper tree** — cherry-picked a17 + a43 additive commits,
   resolved only `tests/ps4_app/CMakeLists.txt` additively (no engine/test
   changes), rebuilt:
   - `100% tests passed, 0 tests failed out of 167` (Total Test time 55.26 s):
     `157 dg_ps4_runtime_real_flow_tests Passed`, `158
     dg_ps4_runtime_engine_tests Passed`, `159
     dg_ps4_runtime_engine_trace_tests Passed`, `160
     dg_ps4_runtime_engine_host_tests Passed`, `161
     dg_ps4_runtime_story_flow_tests Passed`.
   - `dg_ps4_runtime_engine_host_tests.exe` -> `PASS (667 checks)` (a17).
   - `dg_ps4_runtime_story_flow_tests.exe` ->
     `scripts=9 finished=9 events=344 commands=533 routed=344
     conditions_handled=44 state_search_active=1 endings=1
     telemetry_transitions=9 states=4/9 current=bar` / `all checks passed` (a43).
   - `dg_ps4_runtime_engine_trace_tests.exe` with
     `DG_P28_AGENT55_TRACE_LOG=reports\evidence\p28-agent55\runtime_engine_state.log`
     -> `PASS`; log renamed `.txt` (repo `.gitignore` ignores `*.log`) contains
     9 `STATE` lines (`boot..save_load`, coverage 1/9..9/9, visits=1 each,
     elapsed 16..144 ms, dwell 16 ms) and one `STATE_SUMMARY transitions=9
     coverage=9/9 missing=none current=save_load frame=4 elapsed_ms=160
     visits=boot:1,...,save_load:1`.
   - `python tools\ps4\p28\agent55\verify_runtime_engine.py all --repo-root .
     --telemetry-log reports\evidence\p28-agent55\runtime_engine_state.txt
     --ctest-log reports\evidence\p28-agent55\ctest_host_combined.txt
     --require-test dg_ps4_runtime_engine_tests --require-test
     dg_ps4_runtime_real_flow_tests --require-test
     dg_ps4_runtime_engine_host_tests --require-test
     dg_ps4_runtime_story_flow_tests --require-test
     dg_ps4_runtime_engine_trace_tests --min-tests 167 --out
     reports\evidence\p28-agent55\verify_runtime_engine_combined.json` ->
     `== all: PASS` (source 14/14, state 6/6, ctest 4/4; 24/24).
   - `python tools\ps4\p28\agent55\test_verify_runtime_engine.py` ->
     `Ran 23 tests ... OK`.
   - Re-ran `verify_p28.py source-audit` (13/13) and agent-16
     `entry_audit.py source` (7/10, same three p91-owned failures) on the
     combined tree; JSON evidence saved.

## Findings

- Confirmed: `RuntimeEngine` is real recovered-module composition (not a shell):
  10/10 subsystem groups wired, 9 distinct literal
  `state_telemetry.enter(RuntimeFlowState::X)` transitions, real
  `RuntimeStateTelemetry` -> `dg::core::Telemetry` output verified from an
  on-disk log file.
- Confirmed: host `SoftwareQuadSink` is only used by the default overlay
  callback when `status.overlay_real_assets` is true; `render_overlay` uses
  `RealScreenRenderer(sink, *textures, *fonts)` and returns an explicit
  `"overlay render unavailable: ..."` error when real `.dgpack` textures/font
  pages are absent. No fallback drawing, no placeholder/stub markers in
  `runtime_engine.{h,cpp}`.
- Confirmed: owner engine slice is byte-identical to `764da22b` (sha256 pins);
  additive helper tests compile and pass against it unchanged.
- Observed gaps (unchanged from owner report, all outside p28 engine scope):
  - p91-owned `src/ps4_app/ps4_entry.cpp` still uses the legacy `RuntimeFacade`
    shell: no `RuntimeEngine` hook, no `RuntimeEngineConfig::telemetry` /
    `attachTelemetry` / `finishStateTelemetry` binding, no
    `docs/ps4/runtime_entry_v2.md` (strict entry audit 7/10).
  - Host checkout lacks converted `.dgpack` assets and font atlas pages, so
    `texture_library_open=false`; real-asset overlay draw success is only
    proven by the explicit-failure path on host and remains PS4/asset-bundle
    verification.
  - PS4/Orbis GNM ELF real-flow symbol audit and hardware run are PENDING
    (no console build/evidence on this Windows agent).
  - a17 notes: `search_last_result` casing inconsistency in status/reporting,
    `runBootToTitle` runs with `use_persistence_save=false`, and `tick()` does
    not map raw input (callers drive transitions via API).
  - a43 story test reaches 4/9 states (`current=bar`) by design (story-event
    slice only); full 9/9 is covered by `test_runtime_engine_tests`,
    `test_runtime_real_flow_tests`, and my trace test.

## Handoff / Next steps

- p28 owner (agent-13) / integrator: merge `agent-55/help-p28` (contains
  owner base + my verifier/trace test + a17 + a43 additive slices, 167/167
  host CTest). Engine files need no changes.
- p91 owner: wire `RuntimeEngine` into `ps4_entry.cpp` (hook
  `RuntimeEngineConfig::telemetry = &app_telemetry`, call `attachTelemetry` or
  pass config before `initialize`, `finishStateTelemetry()` on shutdown) and
  land `docs/ps4/runtime_entry_v2.md` covering all 9 states, GNM build, tests,
  hardware-pending; then re-run agent-16 `entry_audit.py source` expecting
  10/10.
- Asset/PS4 squads: supply converted `.dgpack` + font atlas pages to exercise
  `overlay_real_assets=true` rendering, and build the PS4 ELF to run
  `entry_audit.py elf` + `state` on real hardware output.
- Re-run command for integrators:
  `python tools\ps4\p28\agent55\verify_runtime_engine.py all --repo-root . --telemetry-log reports\evidence\p28-agent55\runtime_engine_state.txt --ctest-log reports\evidence\p28-agent55\ctest_host_combined.txt --require-test dg_ps4_runtime_engine_tests --require-test dg_ps4_runtime_real_flow_tests --require-test dg_ps4_runtime_engine_host_tests --require-test dg_ps4_runtime_story_flow_tests --require-test dg_ps4_runtime_engine_trace_tests --min-tests 167`
