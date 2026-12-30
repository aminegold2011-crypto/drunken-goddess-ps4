# p91 — Helper report (agent-17): independent RuntimeEngine cross-check + final wiring verification + #138 root cause

## Summary

Helper slice for p91 on branch `agent-17/help-p91`, rebased onto the owner
delivery `origin/agent-23/p91 @ 6d4211a` (which sits on agent-15's
`f964d46c` p28 RuntimeEngine + p95/p29 ports base).

Delivered and verified:

1. **Independent RuntimeEngine host cross-check test**
   `tests/ps4_app/test_runtime_engine_host.cpp` (38,027 bytes, sha256
   `3416F9CFC608D9F157E39FB04832E89ECA0902F0283706A757B902B393868AD9`,
   registered as `dg_ps4_runtime_engine_host_tests`): **PASS (668 checks)** on
   the final p91 tree. RuntimeEngine shows zero semantic drift vs direct
   recovered-module invocations (boot slice, UI flow runtime, EventScript VM,
   `run_full_round_scenario()`, DGRS disk reload, lose branch, 9-state
   telemetry through `config.telemetry` and `attachTelemetry`, explicit
   no-assets overlay failure, determinism).
2. **Final p91 integration verification on `6d4211a`**:
   - Host build `RC=0` (614 targets, MSVC 19.44 / Ninja / Release,
     `C:\dgps4-a17\build_p91`).
   - `dg_ps4_entry_real_flow_tests` PASS, `dg_ps4_runtime_engine_host_tests`
     PASS (668 checks).
   - Full host ctest: **189/190 pass**, only pre-existing
     `#138 gameplay.scoring_ui` fails (first run also hit a transient
     `dg_ps4_probe_tests` failure that passed on rerun; second full run is
     clean except #138).
   - Strict audit `entry_audit.py source`: **10/10 PASS**; agent-49 verifier
     `verify_p91_entry.py verify`: **12/12 PASS**; state telemetry audit
     (`entry_audit.py state` and `verify_p91_entry.py telemetry`):
     **5/5 PASS** on the real entry-flow log (9 `STATE` + 1 `STATE_SUMMARY`,
     coverage 9/9, order boot>title>menu>bar>search>result>pause>settings>save_load).
   - `clang++ 20.1.8 -std=c++20 -fsyntax-only -Wall -Wextra -Werror` on
     `ps4_entry.cpp` with `-DDG_TARGET_PS4=1` and both `-DDG_PS4_GNM=1` and
     GNM-off: exit 0.
3. **Root cause + verified fix for pre-existing `#138 gameplay.scoring_ui`**:
   the p95/p91 tree merged the p86 helper scoring rebind (`2e3b705`) but not
   the p86 owner test/pin refresh; three assertions in
   `tests/scoring_ui/test_scoring_ui.cpp` are stale against the rebound
   recovered scoring model. A 3-line test-only refresh in a throwaway worktree
   makes `dg_scoring_ui_tests` **11/11 pass, 0 failed checks**. Not committed
   to this p91 helper branch (unrelated test owner is p86/p95).
4. **Open semantic blocker in `6d4211a` (not fixed on p91 branch)**: the
   owner's `RecoveredFlowDriver` auto-advances 7 transitions with no input and
   `exit_requested` exits the run after ~8 frames; this ignores DualShock 4 /
   replay input. The input-driven router fix exists on p92 branch
   `origin/agent-48/p92 @ 078516f` (`runtime_entry_flow.{h,cpp}`, wired at
   `ps4_entry.cpp:134`) but that branch is p28-chain and does not contain
   `6d4211a` or p86 `3249452` (a36/a45 reports note missing p95 hooks). The
   p95-chain candidate ELF needs this router ported before publishing.

No owner files (`ps4_entry.cpp`, `runtime_engine.*`, `ps4_runtime_ports.*`,
docs, p92/p93 files) were modified by this helper slice.

## Findings

### 1. RuntimeEngine is semantically stable on the p95 base

The only change needed to make the p28 cross-check test pass on
`44401792 + dc04093e + f964d46c` was the already-known gameplay golden:
p95's recovered bar rules produce **559** backtrack trace entries with hash
`18ab32864d7c9869` (not p28's 547), matching
`tests/gameplay/test_main_game_session_scenario.cpp:84`. After updating that
pin, the engine round hash matches direct `run_full_round_scenario()` exactly
and all 668 checks pass. This remains true on `6d4211a`.

### 2. Baseline audits on `f964d46c` (historical, before owner wiring)

- `entry_audit.py source --repo-root repo`: **7/10 PASS**; failures:
  `entry_real_engine_hook` (`hooks=none (legacy RuntimeFacade shell)`),
  `telemetry_bound_in_entry` (`bind=False finish=False state_symbol=False`),
  `runtime_entry_v2_doc` (`exists=False`).
- `verify_p91_entry.py verify --repo-root repo`: **9/12 PASS**; same three
  owner items (`entry_wires_runtime_engine`, telemetry, doc).
- Already passing then: `runtime_engine_module`, `engine_frame_advance`,
  `flow_states_entered_in_flow_code` (9/9 states, 9 `enter()` calls),
  `all_subsystems_wired` (10/10 groups), `overlay_ui_rendered`,
  `ports_no_black_frame_shell`, `fallback_paths_removed` (hits=0),
  `no_placeholder_markers` (hits=0), `host_flow_test_registered`.

### 3. Wiring review notes recorded for the owner (all addressed in `6d4211a`)

Verified in `runtime_engine.{h,cpp}` and `ps4_runtime_ports.{h,cpp}` on
`f964d46c`: `allow_missing_assets=false` needed for the PS4 entry; engine data
inputs loaded from `repo_root` (font atlas/manifest, `font_manifest.json`,
`ui_texture_index.json`, `p18_flow_bindings.json`, `story_bundle.json`,
`audio_cue_manifest.json`, movie manifest, `WidgetCatalog::load_repo`,
`<repo_root>/assets`); overlay seam `Ps4RuntimeConfig::overlay_callback` with a
cached `dg::ui::D04RenderSink` and non-empty engine overlay callback (so the
host `SoftwareQuadSink` fallback is not installed); no raw-input handler in
`RuntimeEngine` (entry must map real input edges to the transition methods);
telemetry assigned before/after init, finished before `shutdown()`; preserve
p29/p95 hooks (`--console-commands-check`, `--simulate-fatal`, memory
snapshot/memory category, frame observer, exit code).

### 4. Final p91 integration audits on `6d4211a` — strict closure confirmed

- `python ext_tools/entry_audit.py source --repo-root repo`:
  **`[PASS] source: 10/10 checks passed`** — hooks=`RuntimeEngine,
  RuntimeFlowState,attachTelemetry,finishStateTelemetry,identifier:*Engine*,
  overlay_callback,runtime_engine,stateTelemetry`; 9/9 states; 10/10 subsystem
  groups; telemetry bound+finished; doc exists 14,105 bytes with all 9 state
  names and required keywords; host flow tests
  `test_entry_real_flow.cpp,test_runtime_engine.cpp,test_runtime_engine_host.cpp,
  test_runtime_real_flow.cpp` registered; placeholder hits=0.
- `python ext_tools/verify_p91_entry.py verify --repo-root repo`:
  **`[PASS] verify: 12/12 checks passed`** (all wiring checks including
  `ports_no_black_frame_shell real_present_path=True black_clear_only=False
  engine_driven=True` and `fallback_paths_removed hits=0`).
- Real telemetry log from `dg_ps4_entry_real_flow_tests.exe` (optional argv[1]
  path): 9 `STATE` records plus one
  `STATE_SUMMARY transitions=9 coverage=9/9 missing=none current=save_load
  frame=8 elapsed_ms=10 visits=boot:1,title:1,menu:1,bar:1,search:1,result:1,pause:1,settings:1,save_load:1`.
  `entry_audit.py state --log ...`: **5/5 PASS**;
  `verify_p91_entry.py telemetry --log ...`: **5/5 PASS**.

### 5. Root cause and verified fix for `#138 gameplay.scoring_ui`

On `6d4211a`, `dg_scoring_ui_tests.exe` reports
`Summary: 9/11 tests passed, 3 failed checks`, EXIT=1:

- `tests/scoring_ui/test_scoring_ui.cpp:456: res.status_rows >= 6` — the p86
  helper rebound `src/gameplay/scoring.cpp` defaults to recovered scoring
  (`2e3b705`, an ancestor of p91 HEAD); `simulate_growth_transition` now
  returns the recovered **4** status items (`res.status_rows == 4`, and the
  adjacent `res.status_rows == expected.status_items.size()` check passes).
- `tests/scoring_ui/test_scoring_ui.cpp:496: bound_hash ==
  0xC63C7FC25AED5837ULL` — actual rendered hash after the 4-row recovered
  growth layout is `14440449046344901007` = `0xC866C7E61C84218F`.
- `tests/scoring_ui/test_scoring_ui.cpp:942: !up.plan.play_rate_resolved` —
  `plan_board_score_count` now reports the recovered resolved play rate
  (`play_rate_resolved == true`).

Origin: p91/p95 base contains p86 helper `2e3b705` (`git merge-base --is-ancestor
2e3b705 HEAD` = 0) but does **not** contain p86 owner `3249452` or helper
`95448b4` (`git merge-base --is-ancestor 3249452 HEAD` = 1). On
`origin/agent-5/p86 @ 3249452`, the test refreshes `status_rows == 4` and
`play_rate_resolved == true`, but its 6 UI hash pins match the older p86 branch
base, not p95's localized layout (merging p86 wholesale in a throwaway
worktree produced 6 hash failures at lines 205/295/335/429/499/657).

Verified minimal fix on a throwaway worktree at `a873c34`
(`C:\dgps4-a17\wt_p86check`) touching only `tests/scoring_ui/test_scoring_ui.cpp`:

```cpp
// line 456
DG_CHECK_EQ(res.status_rows, 4);
// line 496
DG_CHECK_EQ(bound_hash, 0xc866c7e61c84218fULL);
// line 942
DG_CHECK(up.plan.play_rate_resolved);
```

Rebuild target `dg_scoring_ui_tests` + run:
`Summary: 11/11 tests passed, 0 failed checks`, EXIT=0 (log
`C:\dgps4-a17\build_p86check_test2.log`). Not committed here because
`tests/scoring_ui/**` belongs to p86/p95, not p91.

### 6. Semantic auto-flow blocker still present in p91 `6d4211a`

Confirmed by source inspection of `src/ps4_app/ps4_entry.cpp` on `6d4211a`:

- `RecoveredFlowDriver` (lines 188-262) hard-codes `kTransitionCount = 7` and
  `advance()` calls `beginNewGame -> launchGameplay -> openSearch ->
  completeSearch(true) -> pauseGame -> openSettings -> openSaveLoad` once per
  frame with **no input**.
- `runtime_config.exit_requested` is
  `[&flow]() { return flow.complete() || flow.failed(); }` (lines 456-458),
  and `runtime_config.frame_observer` calls `flow.advance()` (lines 459-470);
  the run therefore exits after ~8 frames on every launch, ignoring
  DualShock 4 / `ReplayRuntimeInput` input.
- `facade.start(ports, ...)` (line 480) runs before
  `engine.initialize()` (line 504) and `engine.start()` (line 514), so
  `StartupComplete`/milestone ordering precedes engine init; the frame
  observer is the only driver.
- The p92 branch `origin/agent-48/p92 @ 078516f` contains the input-driven
  fix: `src/ps4_app/runtime_entry_flow.{h,cpp}` (`selectEntryFlowCommand`,
  `dispatchEntryFlowInput`), `ps4_entry.cpp:134` dispatches fresh
  `FrameState` edges from `ports.inputState()` (line 306), and
  `tests/ps4_app/test_runtime_entry_flow.cpp` +
  `dg_ps4_runtime_entry_flow_tests` cover all mappings and the real 9-state
  telemetry flow. However `git merge-base --is-ancestor 6d4211a
  origin/agent-48/p92` = 1 and `3249452` is also not in p92; its report
  records ELF 7,950,664 B sha256 `d6942f9a...` and host ctest 165/165 on the
  p28-chain base, while a36/a45 note that tree lacks p95/p29 preservation
  checks. This needs an explicit port of `runtime_entry_flow` into the
  p95-chain `ps4_entry.cpp`/`ps4_runtime_ports` (inputState) before
  publishing the p95-chain ELF as the final runtime entry.

## Changes

Branch `agent-17/help-p91` (rebased on `origin/agent-23/p91 @ 6d4211a`):

- **New** `tests/ps4_app/test_runtime_engine_host.cpp` (38,027 bytes, sha256
  `3416F9CFC608D9F157E39FB04832E89ECA0902F0283706A757B902B393868AD9`):
  independent host integration test for `RuntimeEngine` ported from
  `origin/agent-17/help-p28 @ eb0f6713` with LF line endings and the p95
  gameplay golden updated to 559 entries / hash `18ab32864d7c9869`.
- **Edit** `tests/ps4_app/CMakeLists.txt` (+28 lines, append-only): adds
  `dg_ps4_runtime_engine_host_tests`, links
  `dg_ps4_app dg_core dg_ui dg_persistence dg_warnings`, C++17,
  `DG_RUNTIME_ENGINE_HOST_REPO_ROOT`, `/W4 /utf-8` on MSVC or
  `-Wall -Wextra -Wpedantic -Werror`, registered as ctest when
  `NOT DG_TARGET_PS4`; keeps owner's `dg_ps4_entry_real_flow_tests` block.
- **Edit** `reports/helpers/p91-agent-17.md` (this report): baseline findings
  plus final `6d4211a` verification, #138 root cause/fix evidence, and
  auto-flow handoff.

No changes to `src/ps4_app/*`, `docs/ps4/runtime_entry_v2.md`,
`tests/scoring_ui/**`, or p92/p93 files.

## Verification

Toolchain: MSVC 19.44 (`vcvars64.bat`, VS 2022 Enterprise), CMake + Ninja,
Release build in `C:\dgps4-a17\build_p91`; clang 20.1.8
(`x86_64-pc-windows-msvc`) for PS4 syntax checks; Python 3.12 for audits.

- `cmake --build C:\dgps4-a17\build_p91 --parallel` (wrapped with vcvars64):
  exit 0, linked 614 targets (log `C:\dgps4-a17\build_p91_verify.log`).
- `C:\dgps4-a17\build_p91\bin\dg_ps4_entry_real_flow_tests.exe`:
  `[test] entry_real_flow_with_app_telemetry`,
  `dg_ps4_entry_real_flow_tests: PASS log=...`, EXIT=0.
- `C:\dgps4-a17\build_p91\bin\dg_ps4_runtime_engine_host_tests.exe`:
  `dg_ps4_runtime_engine_host_tests: PASS (668 checks)`, EXIT=0.
- `ctest --test-dir C:\dgps4-a17\build_p91 --output-on-failure -j 8`
  (first run): 188/190, failures #138 `gameplay.scoring_ui` and #166
  `dg_ps4_probe_tests` (55 checks, 2 failures transient); rerun: **189/190**
  (`99% tests passed, 1 tests failed out of 190`, 23.54 s), only
  `#138 - gameplay.scoring_ui`. `dg_ps4_entry_real_flow_tests` (#181) and
  `dg_ps4_runtime_engine_host_tests` (#182) passed (log
  `C:\dgps4-a17\ctest_p91_verify2.log`).
- Audits on `6d4211a`:
  - `python C:\dgps4-a17\ext_tools\entry_audit.py source --repo-root
    C:\dgps4-a17\repo` → `[PASS] source: 10/10 checks passed` (log
    `C:\dgps4-a17\p91_entry_audit_final.log`).
  - `python C:\dgps4-a17\ext_tools\verify_p91_entry.py verify --repo-root
    C:\dgps4-a17\repo` → `[PASS] verify: 12/12 checks passed` (log
    `C:\dgps4-a17\p91_verify_final.log`).
  - `... entry_audit.py state --log
    C:\Users\RDP\AppData\Local\Temp\dg_p91_a17_telemetry.log` → `[PASS]
    state: 5/5 checks passed`.
  - `... verify_p91_entry.py telemetry --log
    C:\Users\RDP\AppData\Local\Temp\dg_p91_a17_telemetry.log` → `[PASS]
    telemetry: 5/5 checks passed`.
- `clang++ -std=c++20 -fsyntax-only -Wall -Wextra -Werror -DDG_TARGET_PS4=1
  [-DDG_PS4_GNM=1] -IC:\dgps4-a17\repo\src
  src\ps4_app\ps4_entry.cpp` → exit 0 for both GNM ON and OFF.
- `C:\dgps4-a17\build_p91\bin\dg_scoring_ui_tests.exe` → `9/11 tests passed,
  3 failed checks` (lines 456, 496, 942). Throwaway worktree at `a873c34`
  with the 3-line test patch: rebuild `dg_scoring_ui_tests` via MSVC/Ninja
  (80 targets), run → `Summary: 11/11 tests passed, 0 failed checks`, EXIT=0.
- No PS4 hardware test was run and no ELF was rebuilt in this slice; console
  behavior and final package staging remain PENDING for p92/p93.

## Handoff / Next steps

- **p95 / p86 owner**: apply the 3-line stale-pin fix from Findings §5 to
  `tests/scoring_ui/test_scoring_ui.cpp` on the p95-chain tree (or coordinate
  a proper p86 merge that keeps p95's localized layout hashes); this closes
  `#138` (11/11 verified).
- **p91 owner (agent-23) / p95 integrator**: port the input-driven
  `runtime_entry_flow.{h,cpp}` + `ps4_runtime_ports::inputState/inputError`
  change from `origin/agent-48/p92 @ 078516f` into the p95-chain
  `ps4_entry.cpp`, removing `RecoveredFlowDriver` default auto-advance and
  normal-play exit; keep an explicit `--auto-flow-demo` flag only if needed
  for demos, initialize/start `RuntimeEngine` before `facade.start()` emits
  `StartupComplete`, and re-run `dg_ps4_entry_real_flow_tests` plus an
  input-driven host test (p92 has `dg_ps4_runtime_entry_flow_tests`), clang PS4
  syntax and the strict 10/10 audit.
- **p92 / p93 packagers**: do not treat p92's p28-chain tree as the final
  p95-preserving candidate without porting the flow fix and re-checking p95
  preservation; stage `/app0/analysis` and `/app0/data` (font atlas pages,
  manifests, widget catalog/localization, story/audio manifests,
  `p18_flow_bindings.json`, `ui_texture_index.json`, prepared movies
  manifest) plus `/app0/assets` `.dgpack` bundles so
  `allow_missing_assets=false` initialization succeeds on console; hardware
  verification remains PENDING.
- **Final helper state**: branch `agent-17/help-p91` contains only the
  additive host cross-check test + report; report validated with
  `fleet-board.py validate p91 --agent 17 --helper` and delivered to
  `origin/agent-17/help-p91`.
