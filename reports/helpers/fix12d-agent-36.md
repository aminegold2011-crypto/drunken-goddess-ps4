# fix12d — independent helper verification (agent-36)

## Summary

Independent helper review/verification of the fix12d slice (F7 endings / Ending_01
WB_Ending_Kari flow, WB_GameOver Retry/Title preservation, separate ShowEnding/
HideEnding fades + dedup endings counters, T29 legacy hooks) on host against the
original shipping Windows build (`C:\dgps4-cache\original`).

Owner branch `origin/agent-60/fix12d` became available during this run. I verified
the exact owner head **`78cc11b119aa4f264c32bc23896a5927ba70bac7`** = `c73d1677` +
5 commits:

| Commit | Author | Content |
| --- | --- | --- |
| `dfe93b3e` | agent-50 | r2: WB_GameOver On Retry (G10) / On Title (G11) kept live in Ending_01/02; shared `handle_wb_gameover_navigation` + regression test |
| `a3e4b39f` | agent-11 | F7 residuals: decoded CS_Battle_GameOver effects on state-machine clock (Wait/WaitNext barriers, `set_bgm_volume`, HideEnding once at tick 127), Ending_02 suppression |
| `85e0c238` | agent-49 | r4: separate ShowEnding/HideEnding fade state + deduplicated endings-recorded counters from `RuntimeSaveService` |
| `44e5afe3` | agent-50 | stale-effect fix: clear `ctx.pending_script_effects` on WB_GameOver Retry/Title exit + F7/F2 polarity assertions (fixes `1cd37630`) |
| `78cc11b1` | agent-49 | tick-agnostic bridge dedup test (`round.ticks > 0`), original-exe fade/dedup audit tool, report/evidence |

I also built an integrated preview chain on `c73d1677`
(`684a7491` -> `9632f6a8` -> `4163d466` -> `cc16414e` -> `2b97569a`) before the
owner branch appeared. The two trees are semantically identical in
`src/`, `tests/` and `tools/`; the only difference is the optional trace-string
polish in `src/gameplay/main_game_session.cpp` described in Findings.

Headline results on exact owner head `78cc11b1`:

- CMake/Ninja Release build clean (incremental owner-head rebuild 21/21 steps OK,
  rc=0; full preview build 122 executables OK).
- `dg_gameplay_session_tests.exe`: **52/54 tests passed, 12 failed checks** — all
  12 are inherited stale r15 pin checks (expected 32 ticks / 576 entries /
  `3a80607ffc002bcb` / `4e4b5d9d06901372`; actual 153 / 597 /
  `d4693f732f73531a` / `d0bde3b8aeb579cc`). All F7/F2/F5 tests PASS, including
  `fix12d_f7_retry_title_clears_pending_ending_effects` and
  `fix12_f7_ending_wb_gameover_retry_title_navigation`.
- `ctest --output-on-failure -j4`: **195/201 passed, 6 failed** (rc=8, 22.24 s);
  all 6 failures are inherited stale-pin tests (`gameplay.session_controller`,
  `dg_ps4_runtime_real_flow_tests`, `dg_ps4_runtime_engine_tests`,
  `dg_fix12_agent51_overkill_bridge_tests`, `dg_playthrough_tests`,
  `dg_playthrough_cli`). `gameplay.story_event_bridge` and
  `gameplay.fix12_agent20_r23_bridge` PASS.
- `dg_gameplay_session_trace.exe full_round`: seed 20261229 = **597 entries /
  153 ticks / `d4693f732f73531a`**; seed 12345 = **597 / 153 /
  `d0bde3b8aeb579cc`** — identical to base `c73d1677`, so fix12d is trace-neutral.
- `dg_playthrough.exe` run twice: both `ok=1 records=769 body_records=767
  final_tick=2795 final_screen=load`, trace byte-identical, **106,311 B, sha256
  `a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`**.
  Summary counters: `script_ending_shows=1`, `script_ending_hides=1`,
  `script_endings_recorded=1`, `script_dispatches=56`, `script_faults=0`,
  `session_entries=597`, `session_ticks=153`.
- Independent probe (`fix12d_independent_probe.cpp`, 33 checks): **33/33 PASS on
  the preview tree; 31/33 PASS on owner head `78cc11b1`** — the 2 failures are
  trace-text-only checks (`ending_01_retry_trace`, `ending_01_title`), all
  functional checks pass (see Findings).
- Original-exe checks: **p07 --exe OVERALL PASS** (data hashes 5/5, vectors
  414/414 units=30, dossier 30/30, constants 111/111, exe 88/88 + data_checks
  14/14); **a49 fade/dedup exe audit 22/22 PASS**; **par03 independent exe audit
  216/216 PASS** on a fresh 59-file extraction (11,778 data checks); par03
  boundary 171/171 pass, defect probes **0/7 fixed / 7 open on this `c73d1677`
  base** because fix03 is not in this base tree.
- p20 trace validation and `run_parity.py validate` PASS; `p20_trace_tool.py
  check-golden` FAILS because the committed golden is stale
  (748 records / 102,233 B / `b4422c30...` vs actual 769 / 106,311 B /
  `a419bbc5...`); `p20_agent47_scoring_flow_audit.py` 78/79 (stale
  `session.entries` expected 589, got 597). Integrator must regenerate pins/goldens
  once on the final merged tree.
- PS4 console execution and live original-game runtime capture remain **BLOCKED**
  (no PS4 hardware / original debugger capture in this run); all evidence here is
  host build + original static exe/cooked-data + original-data-driven probes.
- At the time of verification `reports/tasks/fix12d.md` is **not yet present** at
  `78cc11b1`; owner still needs to write it. Helper reports/evidence for a50/a11/
  a35 are also not on the owner branch yet (only a49's are).

## Findings

### 1. F7 Ending_01 / WB_Ending_Kari flow (verified PASS)

Original evidence used: `analysis/gameplay/story_bundle.json` (3,475,630 B, sha256
`07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70`),
`cs_battle_gameover` sha256
`71839b3f0a834a9601602a7507d3acca794c2cecdbf41eb751dc84c4e723bbed` (19 commands,
order AchieveEnding(1) -> ShowEnding(T_ENDING_000 / END_HEADING_BAD /
END_000_VOICE / END_000, fade 0.3) -> FadeIn 0.5 -> SetBGMVolume 0.3/0.3 ->
Wait 2.0 -> WaitNext -> HideEnding fade 0.3 / keep_back 0.2);
`analysis/gameplay/p15_agent34_ending_closure.json` (Ending_01 localized message
key `D7C4F3C04187C6B2839848BE2A35306E`; Ending_02 CDO-only 2 exports / 0
functions); `analysis/ui/umg_bytecode_lift.json` entries 3956 / 4116 for
WB_GameOver On Retry / On Title.

Probe result on owner head `78cc11b1`: Ending_01 tick 1 emits 13 events
(WB_Ending_Kari show, EndingID=1, localized message
`アハハハハ！　死は救い！...`, WB_Ending show + Heading=END_HEADING_BAD +
Name=END_000, END_000_VOICE audio, camera fade 0.50, bgm_volume 0.30,
TextBlock_EndingID, WB_GameOver show, WB_Ending_Kari hide), then HideEnding of
WB_Ending **once at tick 127**; top stays Ending_01 depth 1; exactly **one sync**
`CS_Battle_GameOver` call and one execution; `achieved=[1]`; **no** T28 transition
to GameOverState and **no** duplicate async CS_Battle_GameOver. All probe checks
for this section PASS.

### 2. Ending_02 suppression (verified PASS)

Ending_02 produces 6 events (WB_Ending_Kari show/EndingID=2/"Ending ID 2"/
TextBlock/ WB_GameOver show / hide WB_Ending_Kari), `achieved=[2]`, no WB_Ending
defeat overlay (no END_HEADING_BAD / END_000 voice / fade / bgm from
CS_Battle_GameOver), inherited sync call record preserved. All Ending_02 probe
checks PASS on owner head. This is an intentional deviation from the original
`CS_EVENT_100_00` + ShowGrowthScreen path (Q2 open, see Residuals).

### 3. WB_GameOver Retry / Title preservation + stale-effect fix (verified PASS)

- Ending_01/02 Retry (G10): camera fade uses delay 0.6, ResetProgressForNewGame,
  AsyncSaveData, SetBStartNewGame, retry options, navigation to
  `/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame` `From=NewGame?`,
  pending decoded ending effects cleared (`pending=0`), no stale HideEnding after
  exit; both fades observed (`0.60` and decoded `0.50`); `fam_won` cleared by
  retry reset (F2 polarity: next T26 first win routes `CS_EVENT_010_00`).
- Ending_01/02 Title (G11): no reset/save, `fam_won` preserved (F2 polarity:
  next win routes `CS_Battle_Win`), navigation to `/Game/Bacchus/Maps/Boot.Boot`
  `From=Menu?`, pending cleared, no stale hide.
- GameOverState (async CS_Battle_GameOver completion): clock effects show
  WB_Ending once tick 1 and HideEnding once tick 127; Retry/Title immediate
  navigation, `pending=0`, no stale hide after 140 ticks.
- a50's `44e5afe3` (`1cd37630`) is a real bug fix, not a no-op: without the
  `pending_script_effects.clear()` at the 4 nav exit points, a queued decoded
  HideEnding from `Wait(2.0)+WaitNext` could fire at ~2.1 s in the next run that
  reuses the same `MainGameSession`/`SessionContext` and hide `WB_Ending`.
  Owner head has the clears at `main_game_session.cpp:2789, 2805` (shared helper
  used by Ending_01/02 overrides at 3379/3399) and 2964/2982 (GameOverState inline
  path). Probe confirms `pending=0` and `stale_pending=0`/no stale hide in both
  Ending_01/02 and GameOverState paths.

### 4. Separate ShowEnding/HideEnding fades + dedup endings counters (verified PASS)

`tools/parity/fix12d_agent49_ending_fade_dedup_exe.py` on the original exe passed
**22/22 checks**:
ShowEnding ctor default fade 0.5f at `+0xd8` (and wait default false `+0xdc`);
HideEnding ctor zeroes fade/keepback `+0x98/+0x9c` (wait default true `+0xa0`);
ShowEnding/HideEnding Execute load their own fields before Apply;
`CS_Battle_GameOver` bundle exports ShowEnding/HideEnding (x11 each) with fade
fields; `AchieveEnding` wrapper `0x144d72190` validates ending id > 0, stride
`0x38`, scans flag `+0x18` and id `+0x20`, calls impl `0x144e051a0`; impl guards
zero, dedups the first ending array before append, dedups the persisted ending
array before append, notifies with the deduped id; 8 callers found. This confirms
the port's separate fade state and dedup counters are grounded in the shipped
binary; `script_endings_recorded=1` with `script_ending_shows=1` on the full
playthrough is consistent.

### 5. T29 / legacy CS_Battle_GameOver hooks — requirement (4) is PARTIAL

Runtime duplicate hooks removed/verified: ending flow calls sync
`CS_Battle_GameOver` once at `src/gameplay/main_game_session.cpp:3324` (inside
`run_ending_family`); no T28 `request_replace(GameOverState)`, no duplicate
async script in Ending_01/02; `src/gameplay/main_game_session.cpp:3338` comments
record the agent-23 F7 correction; GameOverState's async
`RunScriptAsync("CS_Battle_GameOver", ...)` at line 2857 is the legitimate
GameOver lifecycle path; `apply_script_execution_effects` line 781 suppresses
decoded effects for Ending_02 only.

Still present on `78cc11b1` (not removed by this slice):
- T28 and T29 rows in the state table documentation (`main_game_session.cpp:219`
  and `:220`; data/comments only, not executed hooks).
- `MainGameSession::enter_ending` (`main_game_session.cpp:3582`, declaration
  `main_game_session.h:991`) still exists and records
  `ending_trigger ... T29 blocked_reclassified`; all callers found are tests
  (`test_main_game_session_results.cpp`, `test_story_script_runner.cpp`), no
  production caller.
- Legacy UI screen model still maps `ending_kari_finished` -> `game_over` in
  `src/ui/screens/screen_manager.cpp:1853-1865` (with matching bindings/tests in
  `src/ui/screens/ui_bindings.cpp`, `src/ui/tests/*`, `tests/ui/test_p18_agent49_audit.py`,
  `tools/ui/build_p18_flow_bindings.py`). That is outside the gameplay session
  slice, but it is a remaining T29/T28 legacy wiring. If requirement (4) is
  interpreted as literal removal of all T29/legacy hooks, it is not complete yet
  and should be tracked (a60/a20/a32) rather than marked done silently.

### 6. Owner head vs preview difference (2 trace-text-only probe failures)

`git diff 78cc11b1 2b97569a -- src tests tools` shows only
`src/gameplay/main_game_session.cpp`:
- On owner `78cc11b1`, `handle_wb_gameover_navigation` records short messages
  (`... fade_out_delay=0.600000` only) while GameOverState keeps an inline block
  with richer messages (`... fade_out_choice=0.500000 K@3956 FadeOut K@4276
  WB_Choise.FadeOut K@4312 Delay`).
- On preview `2b97569a`, the shared helper carries the richer messages and
  GameOverState delegates to it, so all three Retry/Title paths emit identical
  trace text. My probe asserted those rich fields in Ending_01, hence the 2
  failures on owner head. This is **not** a behavioral defect: fade/navigation/
  reset/save/pending-clear checks all pass, and full_round trace hash is unchanged
  (full_round uses GameOverState).
- Optional alignment diff is in
  `reports/evidence/fix12d/agent-36/optional_trace_text_alignment_78cc11b1_to_preview.diff`
  (owner can apply or cherry-pick equivalent if consistent Ending_01/02 trace
  diagnostics are wanted). Preview 33/33 vs owner 31/33 is fully explained by
  this single trace-string difference.

### 7. Known residuals / blockers (truthful, not fixed by fix12d)

- Original WB_Ending_Kari `Delay(5.0)` before AchieveEnding -> WB_GameOver is
  still collapsed to tick 1 (no 5 s delay model); decoded `Wait(2.0)+WaitNext`
  is modeled on the state-machine clock (HideEnding tick 127).
- Ending_02 uses `CS_Battle_GameOver` with suppressed decoded effects rather than
  original `CS_EVENT_100_00` + ShowGrowthScreen (Q2 open, CDO-only package).
- T29 legacy entries/`enter_ending`/UI `ending_kari_finished -> game_over` remain
  as described in Finding 5.
- PS4 console/live original capture BLOCKED (no hardware).

## Changes

Helper branch `agent-36/help-fix12d` is based on current `origin/main`
(`2274501d`) and adds only this report + evidence (no source changes; all source
fixes live on `agent-60/fix12d` / helper branches). Evidence directory
`reports/evidence/fix12d/agent-36/` contains:

- `fix12d_independent_probe.cpp` — 33-check independent probe source (original
  story bundle / UMGL / exe-derived expectations).
- `owner78cc_probe_out.txt` (31/33, 2 trace-text-only failures) and
  `preview_probe_out.txt` (33/33).
- `owner78cc_session_tests.txt`, `owner78cc_ctest_summary.txt`,
  `owner78cc_trace_summary.txt`, `owner78cc_play1_stdout.txt`,
  `owner78cc_play2_stdout.txt`.
- `owner78cc_p07_validate.txt`, `owner78cc_a49_exe_audit.txt`,
  `owner78cc_par03_independent_exe.txt`, `owner78cc_par03_boundary.txt`,
  `owner78cc_extract_summary.txt`.
- `owner78cc_p20_validate.txt`, `owner78cc_p20_check_golden.txt`,
  `owner78cc_run_parity_validate.txt`, `owner78cc_p20_agent47.txt`.
- `optional_trace_text_alignment_78cc11b1_to_preview.diff`.

Integration preview commits I assembled/verified on `c73d1677` (useful provenance;
all source content is already in owner `78cc11b1` except the optional trace-string
polish): `684a7491` (a49 r4), `9632f6a8` (a11 F7 residuals), `4163d466` (a50 r2
Retry/Title), `cc16414e` (a50 `1cd37630` stale-effect fix, conflict-resolved with
shared helper + GameOverState delegation), `2b97569a` (a49 `72ea8a2f` tick-agnostic
bridge test + original-exe audit tool). Owner stack equivalent: `dfe93b3e`,
`a3e4b39f`, `85e0c238`, `44e5afe3`, `78cc11b1`.

## Verification

Tools: MinGW-w64 `g++ 14.2.0` (C:\mingw64\bin), CMake 3.31.6, Ninja 1.13.2,
Python 3.12.10 (pefile 2024.8.26, capstone 5.0.7). Original exe:
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
size 151,393,064 B.

Commands run on owner head `78cc11b1` (worktree `C:\dgps4-a36\work\fix12d-a36`,
build `C:\dgps4-a36\work\build-fix12d-a36`):

1. `cmake --build . -- -j8` -> 21/21 steps OK, rc=0.
2. `build-fix12d-a36\bin\dg_gameplay_session_tests.exe` -> rc=1,
   `Summary: 52/54 tests passed, 12 failed checks`; the only two failing tests are
   `fix12_full_round_scenario_executes_decoded_scripts_via_story_runner` (3 checks)
   and `r15_full_round_scenario_golden` (9 checks) with stale expected values
   32/576/`3a80607ffc002bcb`/`4e4b5d9d06901372`; actual 153/597/
   `d4693f732f73531a`/`d0bde3b8aeb579cc`. All F7/F2/F5 tests PASS.
3. `ctest --test-dir C:\dgps4-a36\work\build-fix12d-a36 --output-on-failure -j4`
   -> rc=8, `195/201 passed, 6 failed`; list above; all stale-pin. Relevant passes:
   `gameplay.story_event_bridge` (#138), `gameplay.fix12_agent20_r23_bridge`
   (#139), `event_runtime.router` (#148), `event_runtime.vm` (#149),
   `event_runtime.harness` (#150).
4. `dg_gameplay_session_trace.exe full_round --seed 20261229` and `--seed 12345`
   -> 597 entry lines / ticks=153 / `d4693f732f73531a` and 597 / 153 /
   `d0bde3b8aeb579cc` (same as `c73d1677`, trace-neutral).
5. `dg_playthrough.exe --repo-root C:\dgps4-a36\work\fix12d-a36 --out ...` twice
   -> both `ok=1 records=769 body_records=767 final_tick=2795 final_screen=load
   sha256=a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`;
   trace files 106,311 B each, hashes identical. Summary counters:
   `session_entries=597`, `session_ticks=153`,
   `session_trace_hash=d4693f732f73531a`, `script_endings_recorded=1`,
   `script_ending_shows=1`, `script_ending_hides=1`, `script_dispatches=56`,
   `script_faults=0`, `records=769`.
6. Independent probe compiled against owner-head libs and run with
   `analysis/gameplay/story_bundle.json` -> rc=0, `SUMMARY checks=33 passed=31
   failed=2`; failing checks `ending_01_retry_trace`, `ending_01_title` (trace text
   only); all behavior/timeline/Retry/Title/pending-clear checks PASS. Same probe
   on preview build -> `SUMMARY checks=33 passed=33 failed=0`.
7. `python tools\gameplay\p07_validate.py --exe <original>` -> rc=0, `[data]
   hashes 5/5 PASS`, `[vectors] 414/414 PASS units=30`, `[dossier] 30/30
   resolved=18 partial=12 blocked=0`, `[constants] 111/111 PASS`, `[exe] 88/88 +
   data_checks 14/14 PASS`, `OVERALL PASS`.
8. `python tools\parity\fix12d_agent49_ending_fade_dedup_exe.py --exe <original>
   --json ...` -> rc=0, `checks: 22/22 passed, 0 failed`, `RESULT: PASS`.
9. Fresh extraction `powershell -File tools\gameplay\run_extract.ps1 -OutDir
   C:\dgps4-a36\work\fix12d-probe-a36\ge_out` -> rc=0, 59 data files + index,
   3651 packages, `checks passed: 11778`; then
   `par03_independent_exe_audit.py --exe <original> --candidate-root
   C:\dgps4-a36\work\fix12d-a36 --data-dir ...\ge_out\data` -> `checks=216
   passed=216 failed=0 verdict=PASS`.
10. `par03_boundary_audit.py --harness build\bin\dg_p16_agent5_scoring_conformance.exe
    --vectors work\par03-a36\par03_boundary_vectors.json` -> `vectors=171 checks=178
    boundary=171/171 pass (0 fail) defect_probes_fixed=0/7 open=7
    verdict=BOUNDARY_PASS_KNOWN_DEFECTS_OPEN` (M1 1, M2 1, M3 1, M5 3, M6 1 open).
    This is expected on `c73d1677` because fix03 is not in this base; final tree
    must include fix03 and re-run for 7/7 fixed.
11. `p20_trace_tool.py validate` -> PASS; `run_parity.py validate` -> VALID;
    `p20_trace_tool.py check-golden` -> rc=1 (stale golden 748 records / 102,233 B
    / `b4422c30a78f493ab985f260ba1e7420dd216bd249787661c225c0e9d9d0e7dc` vs actual
    769 / 106,311 B / `a419bbc5...`, event 574 vs 595);
    `p20_agent47_scoring_flow_audit.py` -> rc=1, `checks passed: 78/79`, FAIL
    `session.entries: expected 589, got 597`.

## Handoff / Next steps

- **Owner a60:** push/write `reports/tasks/fix12d.md` (missing at `78cc11b1`);
  ensure the remaining helper evidence (a50 `9b5ed58c`, a11 `b8ea82f7`, a35
  `30570fc5`) is referenced/merged as needed; decide on the optional trace-text
  alignment diff; explicitly address or scope requirement (4): T29 state-table row,
  `MainGameSession::enter_ending` test hook, and `src/ui/screens/screen_manager.cpp`
  `ending_kari_finished -> game_over` legacy wire. Do not claim T29 removal is
  complete while those remain unless the slice scope is amended.
- **Integrator a20:** owner branch is based on `c73d1677`; your `agent-20/fix12`
  has moved on (seen at `f6a226f7` during verification), so cherry-pick/merge and
  expect `main_game_session.cpp` / test conflicts. After final integration, run
  the pin consistency refresh once on the exact merged tree and verify real
  values (do not blindly reuse these if other slices change traces): r15 = 597
  entries / 153 ticks / `d4693f732f73531a` (seed 12345: 597/153/
  `d0bde3b8aeb579cc`), p20 = 769 records / 767 body / 106,311 B /
  `a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`. The 6 failing
  ctest tests above and the p20 golden / p20_agent47 `session.entries` 589 pin are
  all stale-pin failures on this tree, not fix12d regressions. Include fix03
  (a15/par03 slice) on the final tree so par03 boundary defect probes go 7/7
  fixed; on `c73d1677` they are 0/7 open. Keep par03 independent exe audit at
  216/216 and p07 --exe OVERALL PASS.
- **Re-verification:** ping agent-36 with the final merged head SHA for an
  exact-head rerun; current findings apply to `78cc11b1` and preview `2b97569a`.
- **Blocked:** PS4 console run and live original-game capture remain BLOCKED (no
  hardware); no console PASS is claimed.
