# fix12d — agent-50 helper report (F7 WB_GameOver Retry/Title + F2 polarity on fix12d head)

## Summary

- Slice: verify WB_GameOver **On Retry** (G10) / **On Title** (G11) preservation in `Ending_01` / `Ending_02` on the fix12d head (from my previous `fd87de64` / `cf2ca141`), verify F7 + F2 polarity interactions, and cross-review the integrated candidate against the original exe.
- **Owner branch `agent-60/fix12d` was NOT on origin** at 09:37Z, 09:50Z, 10:00Z or immediately before delivery (`git ls-remote origin refs/heads/agent-60/fix12d` empty). All results below are on local candidate `C:\dgps4-a50\work\cand-fix12d`:
  - `c73d1677c4c6c4899ca7c4a5e1b8a4956802057c` — owner a20 base (`agent-20/fix12`)
  - `dc30afe60cb78ec1502824be3bbbe2e383ce321d` — clean cherry-pick of my `fd87de64` (F7 Retry/Title G10/G11)
  - `f9bef2c1e980dc13fedfa8f3a48359611d36fe03` — cherry-pick of a11 `bb4b8fa6` (F7 timing residuals, Ending_02 suppression)
  - `5c79c80c766e962bde042916bc7a296eece1c1ca` — cherry-pick of a49 `492fcb4c` (R4 separate fades + dedup counters)
  - `1cd37630d48b46493ce258a077dc7e6c8223f1ca` — **this helper's fix + tests** on top of `5c79c80c`
- During the run `agent-20/fix12` advanced from `c73d1677` to `dae73282e929749e8f02a8edc2d8825a95ee168f` (a20 WIP merge of fix12e/a33); exact-head verification on a60/a20 final heads remains **PENDING** (host re-run commands below).
- **Found and fixed one real stale-effect bug:** WB_GameOver On Retry/On Title navigation (`OpenLevelBySoftObjectPtr` exits the level) did not drop the queued decoded `CS_Battle_GameOver` `HideEnding` (scheduled behind `Wait(2.0)+WaitNext` ≈ 2.1167 s on the state-machine clock). When the next run reused the same `MainGameSession`/`SessionContext`, a stale `hide_widget WB_Ending` fired at ~tick 130. Fix clears `ctx.pending_script_effects` on all four navigation exits (`min` impact: 12 lines in `src/gameplay/main_game_session.cpp`). Probe: stale hide `1 -> 0` (Ending_01 Retry/Title, GameOver Retry/Title; Ending_02 already 0 because its decoded effects are suppressed). New regression test `fix12d_f7_retry_title_clears_pending_ending_effects` passes.
- **F7 + F2 polarity confirmed:** Ending_01/Ending_02 Retry calls `ResetProgressForNewGame` (clears `bFamWon` `+0x1b8`, original `0x144e106f0`), so the next run's T26 first win calls `MarkFamWon` true -> `CS_EVENT_010_00` (`SwitchValue @4546`); On Title opens `Boot` with `From=Menu?` without reset, so `bFamWon` stays true -> next win calls `MarkFamWon` false -> `CS_Battle_Win`. Added assertions to `fix12_f7_ending_wb_gameover_retry_title_navigation` (passes).
- Fixed candidate verification (exact numbers): build rc=0; `dg_gameplay_session_tests.exe` **52/54 tests, 12 failed checks** (only the inherited stale r15 pins 32/576/`3a80607f` + seed `4e4b5d9d`; all 5 F7/F2 tests PASS); `ctest` **194/201** (7 failures: 6 inherited stale-pin tests + a49's raw `492fcb4c` test pin, already fixed by a49 helper `72ea8a2f`); r15 trace **597 entries / 153 ticks / `d4693f732f73531a`** (seed 12345 `d0bde3b8aeb579cc`, trace-neutral); playthrough **769 records / 106311 B / `a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`** with `p20 validate` PASS and `run_parity validate` VALID; `check-golden` FAIL because the committed golden is stale (748 / 102233 / `b4422c30...`); a23 lifecycle probe v2 **61/61** (F5 8/8, F7 6/6, F1/F2 47/47); a11 timing probe unchanged (LF-normalized sha256 `bdd72325...`).
- Original-exe evidence re-derived from `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`): fresh capstone disassembly of `AchieveEnding 0x144e051a0`, `ShowEnding 0x144d86610`, `HideEnding 0x144d7f010` + WB_GameOver / WB_Ending_Kari UMG pseudocode.
- Console/live original capture remains **BLOCKED** (no PS4 hardware); everything here is host build/tests/traces plus original-exe static evidence.

## Changes

### Commit `1cd37630` on `5c79c80c` (cherry-pick this onto the final fix12d head)

- `src/gameplay/main_game_session.cpp` (+12 lines): clear `ctx.pending_script_effects` at the four level-exit navigation sites:
  - `handle_wb_gameover_navigation` Retry (`line 2789`) and Title (`line 2805`)
  - `GameOverState::handle_game_event` Retry (`line 2964`) and Title (`line 2982`)
- `tests/gameplay/test_story_script_runner.cpp` (+91 lines, new test at line 1309): `fix12d_f7_retry_title_clears_pending_ending_effects`
  - 5 cases: Ending_01 Retry, Ending_01 Title, Ending_02 Retry, GameOver Retry, GameOver Title.
  - Checks depth 0, `level_exited`, `reset_count`/LP (Retry reset 1 -> LP 3; Title no reset), then re-enters `Start` and steps 140 ticks on the same session/context: no stale `hide_widget WB_Ending`, no extra `show_widget WB_Ending`.
  - Second block: after Retry + next run, re-entering Ending_01 still schedules and executes its own `HideEnding` once (at tick 127).
- `tests/gameplay/test_main_game_session_results.cpp` (+56 lines in `fix12_f7_ending_wb_gameover_retry_title_navigation`, line 2391):
  - Preconditions set `mark_fam_won()` before Ending_01/Ending_02 entries.
  - After Ending_01 Retry: `!fam_won()`, reset_count 1, LP 3; new run with shared progress enters BustBartender -> single async `CS_EVENT_010_00`, no `CS_Battle_Win`, `fam_won()` true, trace `MarkFamWon=true -> CS_EVENT_010_00 (SwitchValue @4546)`.
  - After Ending_01 Title: `fam_won()` preserved; next run enters BustBartender -> single async `CS_Battle_Win`, no `CS_EVENT_010_00`, trace `MarkFamWon=false -> CS_Battle_Win (SwitchValue @4546)`.
  - After Ending_02 Retry: `!fam_won()`, reset_count 1.
- Report + evidence commit on `agent-50/help-fix12d`: this file + `reports/evidence/fix12d/agent-50/` (25 text/JSON/py/cpp/patch/log files, `README.md`, `SHA256SUMS.txt`; no binaries/originals).

### Helper branch layout

`agent-50/help-fix12d` = `c73d1677` -> `dc30afe6` (a50 r2) -> `f9bef2c1` (a11 F7 timing) -> `5c79c80c` (a49 R4) -> `1cd37630` (fix + tests) -> report/evidence commit.

Cherry-pick order for owner a60: take my `fd87de64`/`cf2ca141` (Retry/Title nav), a11 `bb4b8fa6`, a49 `492fcb4c` **plus a49's helper follow-up** (or `38df488e` + `72ea8a2f`), then `git cherry-pick 1cd37630`.

## Verification

Commands run on the fixed tree (`C:\dgps4-a50\work\cand-fix12d`, build `C:\dgps4-a50\work\cand-fix12d-build`; MinGW g++ 15.2.0 x86_64-posix-seh-rev1, CMake 4.5.0, Ninja 1.13.2):

```powershell
cmake --build C:\dgps4-a50\work\cand-fix12d-build -j 4          # rc=0, 23 incremental targets after 1cd37630 (build_after_fix.txt)
C:\dgps4-a50\work\cand-fix12d-build\bin\dg_gameplay_session_tests.exe
# Summary: 52/54 tests passed, 12 failed checks (rc=1)
# PASS: fix12_f7_ending_flow_decoded_script_effects_applied_once,
#       fix12_f7_ending_02_story_runner_matches_memory_runner,
#       fix12_f7_gameover_state_decoded_ending_effects_use_clock,
#       fix12d_f7_retry_title_clears_pending_ending_effects,
#       fix12_f7_ending_wb_gameover_retry_title_navigation
ctest --output-on-failure -j 4                                   # rc=8, 97% tests passed, 7 failed out of 201
.\bin\dg_gameplay_session_trace.exe full_round                   # 597 entries, 153 ticks, hash=d4693f732f73531a
.\bin\dg_gameplay_session_trace.exe full_round --seed 12345      # 597 entries, 153 ticks, hash=d0bde3b8aeb579cc
dg_playthrough.exe --repo-root C:\dgps4-a50\work\cand-fix12d --out ...\play_fixed --save-dir ...\play_fixed\save --trace ...\play_fixed\trace.jsonl --summary ...\play_fixed\summary.json
# rc=0 ok=1 records=769 body_records=767 final_tick=2795 final_screen=load sha256=a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7
python tools\parity\p20_trace_tool.py validate --trace ...\play_fixed\trace.jsonl      # PASS (769 records, 106311 B)
python tools\parity\run_parity.py validate --trace ...\play_fixed\trace.jsonl           # VALID
python tools\parity\p20_trace_tool.py check-golden --trace ...\play_fixed\trace.jsonl --golden analysis\parity\p20_trace_golden.json   # FAIL (stale golden, see Findings)
powershell -File ...\run_probe.ps1 -BuildDir ...\cand-fix12d-build -CandidateRoot ...\cand-fix12d -OutJson ...\lifecycle_probe.json
# fix12_lifecycle_probe checks=61 passed=61 failed=0 (F5 8/8, F7 6/6, F1/F2 47/47)
ending_timing_probe_fixed.exe ...\analysis\gameplay\story_bundle.json   # rc=0, 2440 B CRLF, LF-normalized sha256 bdd72325... == a11
retry_stale_effect_probe_before.exe ...\story_bundle.json               # stale hide_widget WB_Ending after nav = 1 (Ending_01 Retry/Title, GameOver Retry/Title)
retry_stale_effect_probe_after.exe  ...\story_bundle.json               # stale hide_widget WB_Ending after nav = 0 (all 5 cases)
```

Playthrough counters (from `playthrough_summary.json`): `script_endings_recorded=1`, `script_ending_shows=1`, `script_ending_hides=1`, `script_commands_executed=974`, `script_executions=56`, `script_dispatches=56`, `script_events_routed=333`, `script_events_dispatched=658`, `script_events_lifecycle=167`, `script_events_control=158`, `script_events_unrouted=0`, `script_faults=0`, `audio_cue_records=13`, `audio_cue_bgm=4`, `session_entries=597`, `session_ticks=153`.

Timing probe (`ending_timing_probe.txt`): Ending_01 tick 1 shows `WB_Ending_Kari`, `EndingID=1`, localized message, `WB_Ending` (`Heading=END_HEADING_BAD`, `Name=END_000`), audio `END_000_VOICE`, `camera_fade 0.50`, `bgm_volume 0.30`, `WB_GameOver`, `hide_widget WB_Ending_Kari`, `achieved=[1]`; `HideEnding WB_Ending` once at tick 127; final top `Ending_01`, depth 1, events 13. Ending_02: `achieved=[2]`, no `WB_Ending`/fade/bgm, events 6. GameOver state: `WB_Ending` + `choice_dialog`, `achieved=[1]`, HideEnding tick 127, events 9.

Stale-effect probe (`retry_stale_effect_probe_*.txt`): after Retry, depth 0, `level_exited=1`, `navigation_requests=1`, `reset_count=1`, `save_count=1`, LP 3, `b_start_new_game=1`, `fam_won=0`; after Title, reset 0 / save 0 / LP unchanged. Next run on same session (ticks 4..164): before fix 3 presentation events including stale `hide_widget WB_Ending` (=1); after fix 2 events (`camera_fade 0.60`, `show_widget WB_MainGame`), stale hide 0, top `PlayDrinkToBoard` depth 1. Ending_02 Retry was already 0 before/after (decoded effects suppressed).

### Original-exe evidence (fresh, in `reports/evidence/fix12d/agent-50/`)

- `disasm_endings.py` / `disasm_endings.json` (sha256 `bdf5dcf2281720366d51ea2e9eb9e091b579b7a5bc1a5ee659c03b614b4aa0b4`) disassemble the original exe with capstone:
  - `AchieveEnding 0x144e051a0` (164 B): `test edx,edx; je` returns when `EndingID==0`; scans per-run array `prog+0x158` and subsystem array `[rbx+0x3d8]+0x168`, appends `EndingID` only when absent (`cmp dword ptr [rcx], edi; je`), sets broadcast byte `[rbx+0x41a]` when first set, stores into `prog+0x168` array, then always calls `0x14211c740(this+0xe0, EndingID)` (duplicate id still notifies listeners).
  - `ShowEnding 0x144d86610` (232 B): passes `FadeSeconds [rbx+0xd8]` (`movss xmm0, [rbx+0xd8]`) + `Wait [rbx+0xdc]` to `0x144d99e70`; keeps its own widget state `[rbx+0xf0]/[rbx+0xf8]`.
  - `HideEnding 0x144d7f010` (112 B): loads `KeepBackSeconds [rbx+0x9c]` (`movss xmm2`) and `FadeSeconds [rbx+0x98]` (`movss xmm1`) for `0x144d99770`; separate `Wait [rbx+0xa0]` and widget state `[rbx+0xa8]/[rbx+0xb0]` — independent from ShowEnding properties.
- WB_GameOver UMG pseudocode (`analysis/ui/umg_bytecode_lift.json`): `On Retry` -> `ExecuteUbergraph_WB_GameOver(3956)`, `On Title` -> `(4116)`; `ShowChoiseUI @2771` creates `WB_Choise_C`, left button `SYS_05BTN_END_000 -> On Title`, right button `ResolveRetryButtonText("SYS_05BTN_TTL_000") -> On Retry`, `UseMoney=false`; Retry path: `FadeOut -> Delay(0.6) -> ResetProgressForNewGame() -> AsyncSaveData() -> bStartNewGame = Not(bChallengeChoiceOnly) -> GetRetryOpenLevelOptions() -> OpenLevelBySoftObjectPtr("/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame", true, options)`; Title path: `FadeOut -> Delay(0.6) -> OpenLevelBySoftObjectPtr("/Game/Bacchus/Maps/Boot.Boot", true, "From=Menu?")`.
- WB_Ending_Kari UMG pseudocode: `RunScript(CBS_ScriptAsset'CS_Battle_GameOver')` sync, `Delay(5.0)`, `AchieveEnding(Ending ID)`, `WidgetBlueprintLibrary.Create(WB_GameOver_C)` + `AddToPlayerScreen(0)`. Entry line numbers corroborated by `reports/evidence/fix12/agent22/gameover_lifecycle_review.md` section 1/3.

## Findings

1. **Real bug fixed (stale decoded HideEnding across Retry/Title):** a11's decoded-effect queue is attached to `SessionContext`; Retry/Title exited the level (`sm.request_clear()`, `level_exited=true`) but left the queued `HideEnding` due ~2.1167 s. On the next run reusing the session/context, `apply_script_effects_due()` fired it against the new run's widgets. Fixed in `1cd37630`; test + before/after probe included.
2. **G10/G11 preserved in Ending_01/Ending_02:** the shared `handle_wb_gameover_navigation` routes Retry (reset + save + `bStartNewGame` + retry options + `LV_Sandbox_MainGame`) and Title (Boot `From=Menu?`, no reset/save) for both endings; GameOverState keeps F5 gates (`script_flow_done`/`choice_shown`, probe F5 8/8) and routes the same G10/G11 behavior.
3. **F7 + F2 polarity:** Retry clears `bFamWon` via `ResetProgressForNewGame`, so next T26 first win selects `CS_EVENT_010_00`; On Title preserves it, so next win selects `CS_Battle_Win`; Ending_02 Retry clears it. Confirmed in test + a23 probe F2 scenarios (`f2_bustbartender_t26`, `..._fam_already_won`).
4. **a49 raw cherry-pick test pin (already fixed upstream):** on this candidate `gameplay.story_event_bridge` fails only at `tests/gameplay/test_story_event_bridge.cpp:320: round.ticks == 32ULL` (got 153 vs 32). a49's helper branch `agent-49/help-fix12d` commit `72ea8a2f` already changes this to `DG_CHECK(round.ticks > 0ULL)`; a60 should take a49's helper commits (or apply that one-line fix) rather than raw `492fcb4c`.
5. **Stale p20 golden / r15 pins (pre-existing on c73):** committed `analysis/parity/p20_trace_golden.json` still holds 748 records / 102233 B / `b4422c30a78f493ab985f260ba1e7420dd216bd249787661c225c0e9d9d0e7dc` / 574 event cues; fixed candidate emits 769 / 106311 B / `a419bbc5...` / 595 event cues. r15 trace pins expect 32 ticks / 576 entries / `3a80607f` while c73/candidate actual is 153 / 597 / `d4693f732f73531a` (seed `d0bde3b8aeb579cc`). These are pin/golden regeneration tasks on the final head — not fake-passed here.
6. **Owner head pending:** `agent-60/fix12d` absent from origin; `agent-20/fix12` is now `dae73282`. Results must be re-checked on the exact pushed heads.

## Residual risks / blockers

- Owner branch `agent-60/fix12d` not pushed during this slice -> exact-owner-head verification **PENDING**. `agent-20/fix12` moved to `dae73282` during the run -> final integration head re-verify **PENDING**.
- Port does not model the original `Delay(5.0)` before `AchieveEnding`/`WB_GameOver` creation, the WB_GameOver FadeOut animations, or `Delay(0.6)` before level open: port shows `WB_GameOver` at tick 1 and executes navigation in the same tick (reported as recorded evidence labels, not wall-time waits).
- `handle_wb_gameover_navigation` for Ending_01/Ending_02 is not gated on `WB_GameOver` existence/widget-shown (GameOverState does keep F5 gates). Latent risk only if nav events are synthesized before the widget exists.
- T28/T29 legacy evidence labels remain (`TransitionConfidence::BlockedReclassified` row + `ending_trigger ... T29 blocked_reclassified` trace; `src/ui/screens/ui_bindings.cpp` / `docs/architecture/ui_screens.md` still model legacy T28 / To GameOver) — cross-check with a60/a32/a35/a36.
- Console/live original capture: **BLOCKED** (no PS4 hardware). No GNM/PS4 console claim is made; all verification is host (MinGW/Ninja) + original-exe static disassembly.

## Handoff

- Owner a60: push `agent-60/fix12d`; include my Retry/Title commit (`fd87de64`/`cf2ca141`), a11 `bb4b8fa6`, a49 `492fcb4c` + a49 helper `72ea8a2f` (or `38df488e` + `72ea8a2f`), and cherry-pick `1cd37630` from `agent-50/help-fix12d` (fix + tests). Then regenerate r15/p20 pins/golden on the final head and ping a50/a35/a32 for exact-head re-run.
- Re-run commands on final head: build; `dg_gameplay_session_tests.exe` (expect 53/53 once r15 pins are regenerated); `dg_gameplay_session_trace.exe full_round` (expect 597/153/`d4693f732f73531a`, seed `d0bde3b8aeb579cc`); `dg_playthrough.exe` + `p20_trace_tool.py validate` (expect 769/106311/`a419bbc5...`); lifecycle probe (expect 61/61); timing probe; `retry_stale_effect_probe` (expect stale hide 0).
- Evidence: `reports/evidence/fix12d/agent-50/` (`README.md` index + `SHA256SUMS.txt`); helper branch `agent-50/help-fix12d`.
