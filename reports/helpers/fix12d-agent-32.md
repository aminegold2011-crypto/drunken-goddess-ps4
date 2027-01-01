# fix12d — helper agent-32: independent original-evidence audit, T29 hook removal, final-head cross-review

## Summary

Helper agent-32 on board task `fix12d` (F7 endings / Ending_01 `WB_Ending_Kari` flow,
`WB_GameOver` Retry/Title, separate ShowEnding/HideEnding fades + dedup endings counters,
T29 legacy hooks). Branch `agent-32/help-fix12d`.

- I independently removed the legacy T29 `MainGameSession::enter_ending` test hook and its
  `ending_trigger ... T29 blocked_reclassified` trace row in commit `49f1d84d` (parent
  `78cc11b1`), migrated the 11 legacy test call sites (6 in
  `tests/gameplay/test_main_game_session_results.cpp`, 5 in
  `tests/gameplay/test_story_script_runner.cpp`) and updated
  `docs/gameplay/session_controller.md`. Owner agent-60 landed the equivalent change in
  `d5f5df9b` (its own wording, plus a36 trace-text alignment). I then merged owner final
  head `df3e2406` in `3446270e`; the 5 overlapping files were resolved to owner wording so
  the tree before my audit commit is identical to `agent-60/fix12d` `df3e2406` (no
  force-push; both commits stay in history).
- I built and verified final head `df3e2406` on host against the original shipping exe
  (`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B):
  **independent original-evidence audit 39/39 PASS** (new tool
  `tools/parity/fix12d_agent32_original_evidence_audit.py`, stdlib only), fresh CUE4Parse
  re-extractions of the original UI layouts/bytecode/`CS_Battle_GameOver` matched the
  committed derived evidence, a36 probe **33/33**, a11 timing probe ok, a49 audit **22/22**,
  p15 check OK (`exe=verified`), p07 `OVERALL PASS` (414/414 vectors), av_cues 42/42
  (386 checks, 0 failed), b05 test_bar_state_machine 32 tests OK, full ctest **195/201**
  (6 inherited stale-pin failures), session **52/54** (12 inherited stale-pin checks),
  bridge 5/5, r23 3/3, trace 597/153/`d4693f732f73531a` (seed 12345
  `d0bde3b8aeb579cc`), playthrough x2 identical 769/767/2795/`a419bbc5...`/106,311 B.
- Verdict: requirements (1)-(4) are implemented as claimed on `df3e2406`; no placeholder,
  fake pass or hidden gameplay hook found. T28/T29 rows are retained only as recovered
  evidence data, and the standalone UI `ending_kari_finished -> game_over` overlay mapping
  (T28) is deliberately retained and documented (residual inventory below).
- PS4 console execution is PENDING and live original-runtime capture is BLOCKED (no
  harness); every PASS above is host/static evidence against the original shipped files.

## Findings

### Original-artifact re-derivation (independent of committed checks)

- **Exe identity/anchors**: PE32+ image base `0x140000000`, `.text/.rdata/.data/...`;
  p15 `exe_analysis` 49/49 key instruction byte sequences match at their VAs
  (achieve_ending_command_wrapper 10, exec_thunk 2, impl_head 3, resolver_exec_thunk 6,
  transition_resolver 13, transition_to_next_state 15); all 8 anchors
  (`0x144d72190/0x144d1ab70/0x144e051a0/0x144d86610/0x144d7f010/0x144d38f20/0x144e03940/0x144ccea50`)
  are in executable sections with pinned entry bytes; `E8 rel32` calls at `0x144d72391`
  and `0x144d1abde` both target `0x144e051a0` (AchieveEnding impl).
- **ShowEnding/HideEnding fade fields (fresh disassembly facts)**: ShowEnding ctor
  `0x144d86520` writes default `FadeSeconds` 0.5f at `[rbx+0xd8]` (`c7 83 d8 00 00 00 00 00 00 3f`),
  `Wait=false` byte at `[rbx+0xdc]`, 1.0f at `[rbx+0xe0]`; ShowEnding Execute `0x144d86610`
  loads `movss xmm0,[rbx+0xd8]` at `0x144d868aa`; HideEnding Execute `0x144d7f010` loads
  distinct `[rbx+0x9c]` at `0x144d7f15f` and `[rbx+0x98]` at `0x144d7f16a`. So ShowEnding
  and HideEnding fades are separate original properties, matching the separate
  `ending_fade_seconds` / `ending_hide_fade_seconds` / `ending_keep_back_seconds` fields.
- **Strings**: `AchieveEnding`, `ShowEnding`, `HideEnding`, `GetDisplayText` (prefix probe
  also matches `GetDisplayTextColor`), `TransitionToNextState`, `NextStateAbilityClass`
  present at p15 addresses (ASCII + UTF-16LE); the 9 p15 absent probes (incl.
  `GA_MainGameState_Ending`, `_01`, `_02`, `WB_Ending_Kari`, `WB_Ending`, `EndingCall`)
  are absent from the raw exe.
- **Containers**: original `PUKEY_GODDESS_SHOT_TRICK-Windows.{pak,ucas,utoc}` and
  `global.{ucas,utoc}` (5 files) sha256+size match `analysis/extraction/summary.json`.
- **Fresh CUE4Parse UI layouts** (`tools/ue5/ui_layout_extract`): `WB_Ending_Kari.json`,
  `WB_GameOver.json`, `WB_Ending.json` are byte-identical (sha256) to committed
  `analysis/ui/layouts/...`: WB_Ending_Kari 6 widgets / 2 texts / 0 anims, WB_GameOver
  7/0/2, WB_Ending 12/3/0, 0 issues. `WB_Ending_Kari` texts: `BF5622FB...` "Ending ID 00"
  (TextBlock_EndingID), `FC3AE039...` source `アハハハハ！　死は救い！　死は救い！\r\nまったくもって、死は救いだねえ！`
  (TextBlock_EndingMessage).
- **Fresh UI flow + Kismet lift** (`ui_flow_extract` + `lift_kismet`, filtered to
  WB_GameOver/WB_Ending_Kari): canonical package JSON equality with committed
  `analysis/ui/umg_bytecode_lift.json` (WB_Ending_Kari 3f/39e/36s; WB_GameOver
  15f/213e/198s). WB_Ending_Kari pseudocode: Construct `CBS_ScriptLibrary.RunScript(self,
  CBS_ScriptAsset'CS_Battle_GameOver', None, ...)` -> `KismetTextLibrary.Format(Text(Source="Ending ID {ID}",
  Key="A277EB524F4944BE08AEC28EB59328A1")` -> `TextBlock_EndingID.SetText` ->
  `TextBlock_EndingMessage.SetText(Message)` -> `Delay(self, 5, ...)` ->
  `BCS_PlayerProgressSubsystem.AchieveEnding(Ending ID)` -> `goto L45` ->
  `WidgetBlueprintLibrary.Create(self, WidgetBlueprintGeneratedClass'WB_GameOver_C', None)` ->
  `AddToPlayerScreen(0)`; L15 `RemoveFromParent()`; no OpenLevel. WB_GameOver: Construct
  @2338, On Retry @3956, On Title @4116; two `NewPlayAnimationProxyObject(..., FadeOut, 0, 1, 0, 0.5)`;
  `ResetProgressForNewGame`, `AsyncSaveData`, `GetRetryOpenLevelOptions`,
  `OpenLevelBySoftObjectPtr(... LV_Sandbox_MainGame.LV_Sandbox_MainGame, true, CallFunc_GetRetryOpenLevelOptions_ReturnValue)`,
  `OpenLevelBySoftObjectPtr(... Boot.Boot, true, "From=Menu?")`, Delay 0.6; no
  AchieveEnding and no `CS_Battle_GameOver` inside WB_GameOver (the GameOver state path
  runs its own async script before showing the widget).
- **Fresh EventScript dump** (`tools/ue5/event_schema_dump` on `CS_Battle_GameOver`):
  20/20 exports / 15 decoded properties exact-equal to `analysis/gameplay/story_bundle.json`
  (only int/float JSON formatting 2 vs 2.0 normalized; no value differences). Root
  `Commands` (19 entries, 11 comments + 7 commands) in order: `AchieveEnding(EndingID=1)` ->
  `ShowEnding(Image T_ENDING_000.T_ENDING_000, Heading END_HEADING_BAD, Name END_000,
  Voice END_000_VOICE, table DA_LocalizeTextData_EndingCall, FadeSeconds=0.3)` ->
  `FadeIn(0.5)` -> `SetBGMVolume(0.3, 0.3)` -> `Wait(2.0)` -> `WaitNext{}` ->
  `HideEnding(FadeSeconds=0.3, KeepBackSeconds=0.2)`; script sha256 `71839b3f...`.
- **p15 closure evidence**: 11 ending scripts, command counts AchieveEnding/ShowEnding/
  HideEnding = 11/11/11, ending ids 1..11, ending 1 = T_ENDING_000 /
  END_HEADING_BAD+END_000+END_000_VOICE, 26 localized keys all with language counts,
  import scan 4201 packages / 0 failed / 54 matches; repo input hashes match committed
  analysis files; story_bundle `source.decoded_sha256` equals
  `sha256(analysis/gameplay/event_scripts_decoded.json)` = `4033434e...`.
- **C++ message literal vs original widget text**: `run_ending_family` Ending_01 message
  literal is the real UTF-8 Japanese text (36 chars incl. CRLF; the earlier `?` display was
  a console encoding artifact only) and equals `WB_Ending_Kari` key
  `FC3AE0394E9E2485770CACB7705C3FAB` source string exactly, with message key
  `D7C4F3C04187C6B2839848BE2A35306E`.

### Code review on final head `df3e2406`

- **T29 removal**: no `enter_ending(` call/definition in `src/**`; no `ending_trigger`
  emit in `main_game_session.cpp`; runner tests use `enter_ending_state(id)` -> `session.enter_state(machine, StateIndex::Ending_01/02/Ending)`,
  results tests use `enter_state(rig.machine, StateIndex::...)` directly and assert
  `!trace_has(..., "ending_trigger", ...)`; `transition_specs()` T28/T29 rows remain as
  evidence data (T29 `BlockedReclassified` with updated hook-removed text; T28 describes
  `WB_Ending_Kari To GameOver`), `tests/gameplay/test_bar_state_machine.py` 32 tests OK.
- **F7 ending flow**: `run_ending_family` runs `CS_Battle_GameOver` synchronously once
  (`ctx.run_script("CS_Battle_GameOver", false)`), sets `suppress_decoded_ending_script_effects = ending_id != 1`
  and restores it; `apply_script_execution_effects` guards on that flag; `Ending_01`
  message/ID texts, `AchieveEnding`, direct `WB_GameOver` show and `WB_Ending_Kari` hide;
  no `request_replace`/`GameOverState` in the slice. Ending_02 keeps the inherited sync
  call record with decoded Ending_01 effects suppressed (Q2; original Ending_02 is
  CDO-only).
- **Retry/Title**: `Ending01State`, `Ending02State` and `GameOverState` all route through
  `handle_wb_gameover_navigation` (3 call sites); both Retry and Title exits clear
  `pending_script_effects` (prevents stale `hide_widget WB_Ending` in the next run); Retry
  does `reset_progress_for_new_game`/`async_save_data`/`set_b_start_new_game`/retry options
  G10 `LV_Sandbox_MainGame`; Title goes to `Boot` with `From=Menu?` G11; trace keeps
  `fade_out_delay` + `fade_out_choice` + `K@3956`/`K@4116`.
- **Fades/dedup**: EventRouter sets `ending_fade_seconds` from ShowEnding and
  `ending_hide_fade_seconds` + `ending_keep_back_seconds` from HideEnding (distinct
  fields, source order Show < Hide < Keep); `RuntimeSaveService` checks
  `ending_list_contains(profile.achieved_ending_ids, ending_id)` before incrementing
  `new_endings_recorded_`, appends both profile/run arrays, `adopt_save_service` resets
  `runtime_save_` and `bind_runtime_services` re-binds; tests cover 0/1/1/1 sequence and
  independent fade values.
- **Owner report spot-checks**: counts match reality (11 legacy call sites = 6 results +
  5 runner; session 52/54 with 12 failed checks; ctest 195/201 with the same 6 stale-pin
  tests; trace/playthrough hashes identical).

### Residuals / notes (truthful, not hidden)

- **T28 UI overlay mapping retained intentionally**: `src/ui/screens/screen_manager.cpp`
  lines 1853-1865 still handle `ending_kari_finished` by popping `ending_kari` and pushing
  `game_over` with `evidence=T28`; also present in `ui_bindings.cpp:705,1385`, UI tests,
  `tools/ui/build_p18_flow_bindings.py:396`, docs and `analysis/ui/**` (10 files
  inventoried by the audit). It is a standalone r13/p18 UI model, not a gameplay
  state-machine hook and not a `CS_Battle_GameOver` caller; removing/re-keying it is
  cross-cutting UI/r13/p18 work (a33/a55/cross-review decision).
- Ending_02 original `CS_EVENT_100_00` + `ShowGrowthScreen` wiring is not on this branch;
  `origin/agent-17/help-fix12d` was not present on origin at fetch time during this audit.
- Documented approximations remain: `WB_Ending_Kari` `Delay(5.0)` collapsed to tick 1;
  `WaitNext` host step / `HideEnding` once at tick 127; BGM volume not modeled as a ramp.
- a23 probe source in owner evidence needs the documented
  `-DFIX12_PROBE_MARK_FAM_WON_BOOL=1` define against this head (`ProgressService::mark_fam_won`
  returns bool); my independent runtime reproductions are the compiled a36 probe (33/33),
  a11 timing probe, session/bridge/ctest/trace/playthrough runs below.
- PS4 console PENDING; live original-runtime capture BLOCKED (no harness).

## Changes

| Commit | Content |
| --- | --- |
| `49f1d84d` | helper a32 on `78cc11b1`: removed legacy `MainGameSession::enter_ending` decl/def and `ending_trigger` trace emit; migrated 6 results + 5 runner test call sites to `enter_state`; updated `session_controller.md`; kept T28/T29 evidence rows |
| `3446270e` | merge `origin/agent-60/fix12d` (`df3e2406`) into `agent-32/help-fix12d`; 5 conflicts (`main_game_session.cpp/.h`, results/runner tests, `session_controller.md`) resolved to owner wording (tree identical to owner head) |
| audit commit | added `tools/parity/fix12d_agent32_original_evidence_audit.py`, `reports/evidence/fix12d/agent-32/**`, this report |

Evidence files under `reports/evidence/fix12d/agent-32/`:

- `a32_original_evidence_audit.json` / `.txt` — 39-check audit (35 fixed + 4 fresh-dump
  cross-checks; 39/39 PASS with fresh dumps, 35/35 PASS + 3 skips without them).
- `a32_agent49_exe_audit.json` / `.txt` — a49 fade/dedup exe audit 22/22.
- `a32_p15_ending_closure_exe.txt`, `a32_p07_validate_exe.txt`, `a32_av_cues_exe.txt`,
  `a32_test_bar_state_machine.txt`.
- `a32_a36_probe_final_head.txt` — committed a36 probe source compiled against the merged
  build libraries and run on `df3e2406`: `SUMMARY checks=33 passed=33 failed=0`.
- `a32_a11_timing_probe_final_head.txt` — Ending_01 13 events / hide WB_Ending tick 127 /
  achieved=[1]; Ending_02 6 events / achieved=[2]; GameOver 9 events / hide tick 127.
- `a32_final_verify.txt` — merged build + session + bridge + trace + playthrough x2 + ctest.

## Verification

All on merged tree of `3446270e` (source identical to owner final head `df3e2406`), build
dir `C:\dgps4-a32\work\fix12d-a32-build`, original exe `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`.

- **Build**: `cmake --build C:\dgps4-a32\work\fix12d-a32-build -j 8` -> `BUILD_EXIT=0`.
- **Original-evidence audit**:
  `python -X utf8 tools/parity/fix12d_agent32_original_evidence_audit.py --fresh-ui-dir ...\a32_ui_orig --fresh-ui-dir ...\a32_ui_orig2 --fresh-lift ...\a32_ui_lift.json --fresh-event-dump ...\a32_event_dump_full.json --out-json reports/evidence/fix12d/agent-32/a32_original_evidence_audit.json --out-txt reports/evidence/fix12d/agent-32/a32_original_evidence_audit.txt`
  -> `checks: 39/39 passed, 0 failed, 0 skipped`, `RESULT: PASS`.
  Same tool without fresh-dump args -> `checks: 35/35 passed, 0 failed, 3 skipped`,
  `RESULT: PASS` (checks sort record optional skips separately).
- **Existing exe audits on final head**:
  - `fix12d_agent49_ending_fade_dedup_exe.py --exe <exe>` -> `checks: 22/22 passed, 0 failed`, `RESULT: PASS`.
  - `p15_agent34_ending_closure.py --check --exe <exe> --verify-exe` -> `[p15-a34] check OK self_digest=sha256:d6fdbdba3e3d554d89018107840971a2ecc85a9705d660f49ab50e74d85fe540 states=22 next_links=10 imports=54 ending_scripts=11 exe=verified`.
  - `p07_validate.py --exe` -> `[vectors] 414/414 PASS units=30`, `[exe] sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS`, `OVERALL PASS`.
  - `verify_av_cues_exe.py --exe <exe>` -> `commands: 42/42 passed; checks: 386 total, 0 failed; ctor fields verified: 130; RESULT: PASS`.
  - `python -X utf8 tests/gameplay/test_bar_state_machine.py` -> `Ran 32 tests ... OK`.
- **Probes rebuilt against merged build**:
  - a36 (`reports/evidence/fix12d/agent-60/probes/a36_independent_probe_adapted.cpp`) ->
    `SUMMARY checks=33 passed=33 failed=0`, exit 0.
  - a11 (`a11_timing_probe_adapted.cpp <story_bundle.json>`) -> exit 0; Ending_01
    message text is the Japanese original, `achieved=[1]`, `hide_widget WB_Ending` tick 127,
    `final presentation events=13 script_calls=1 executions=1`; Ending_02 `achieved=[2]`,
    `events=6`; GameOver `events=9`.
- **Merged build suites** (`a32_final_verify.txt`):
  - `dg_gameplay_session_tests.exe` -> `Summary: 52/54 tests passed, 12 failed checks`
    (only inherited stale r15 pins; all F7/F2/F5 ending tests PASS).
  - `dg_story_event_bridge_tests.exe` -> `Summary: 5/5 tests passed, 0 failed checks`.
  - `dg_fix12_agent20_r23_bridge_tests.exe` -> `Summary: 3/3 tests passed, 0 failed checks`.
  - `dg_gameplay_session_trace.exe full_round --seed 20261229` -> 597 entries / 153 ticks /
    hash `d4693f732f73531a`; `--seed 12345` -> 597 / 153 / `d0bde3b8aeb579cc`.
  - `dg_playthrough.exe --repo-root <worktree> --out <dir> --save-dir <dir>\save` x2 ->
    both `ok=1 records=769 body_records=767 final_tick=2795 final_screen=load
    sha256=a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`,
    `trace.jsonl` 106,311 B sha256 `a419bbc5...`.
  - `ctest --output-on-failure` -> `97% tests passed, 6 tests failed out of 201`:
    #137 `gameplay.session_controller`, #185 `dg_ps4_runtime_real_flow_tests`,
    #186 `dg_ps4_runtime_engine_tests`, #190 `dg_fix12_agent51_overkill_bridge_tests`,
    #199 `dg_playthrough_tests`, #200 `dg_playthrough_cli` — all inherited stale-pin
    failures (e.g. playthrough session_entries 597 != stale 576; CLI regex expects
    records=748).

## Handoff / Next steps

- **Integrator a20**: merge/cherry-pick `agent-60/fix12d` at `df3e2406` (already includes
  equivalent T29 hook removal + a36 trace alignment). My helper branch tip (`agent-32/help-fix12d`)
  carries the same tree plus the audit tool/evidence/report; no extra source changes to
  cherry-pick.
- **Pin refresh once on the final merged tree**: trace seed 20261229 `597 / 153 /
  d4693f732f73531a` (seed 12345 `597 / 153 / d0bde3b8aeb579cc`); playthrough `769 records /
  767 body / final_tick 2795 / 106,311 B / a419bbc5...`; the p20 tests
  (`test_p20_agent21_reference_flow.py`, `test_p20_agent47_scoring_flow_audit.py`) still pin
  `bar_round` entries 589 / trace hash `571eb369dfbe3c52` and `session_entries` 589 on this
  tree (inherited stale pins, same as base `c73d1677`).
  Re-run the audit tool on the merged tree after pin refresh; if later merges change trace,
  regenerate actuals rather than copying these numbers.
- **Optional follow-ups**: Ending_02 `CS_EVENT_100_00`/`ShowGrowthScreen` slice (a17 branch
  was not on origin at audit time); T28 UI `ending_kari_finished -> game_over` overlay
  retention decision (a33/a55/cross-review); `WB_Ending_Kari` `Delay(5.0)` collapse and
  `WaitNext` 0.1 s host step approximations; PS4 console execution PENDING and live
  original-runtime capture BLOCKED (no harness).
- **Re-run audit tool**:
  `python -X utf8 tools/parity/fix12d_agent32_original_evidence_audit.py --out-json <json> --out-txt <txt>`
  (add `--fresh-ui-dir/--fresh-lift/--fresh-event-dump` to re-extract fresh CUE4Parse dumps
  as done here; without them 35 checks run and 3 fresh cross-checks are listed as skipped).

