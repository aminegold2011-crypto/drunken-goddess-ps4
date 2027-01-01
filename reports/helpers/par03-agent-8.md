# par03 — P03-C scoring hook wiring & freshness (agent-8 helper)

## Summary

Scope: verify in the integrated candidate `origin/agent-2/p95` @ `2c594d42` that
p86 scoring slice `3249452b` is merged and fresh, that the synthetic
`victory_coin_reward = 100` host hook is gone, that `scoring::*` hooks are still
wired and actually invoked after p87 `168298e0`, and that the scoring hooks are
fresh / consistent with the original game call flow. The newer tip `a520f1f1`
contains only two p93 commits (`ee2d4d54`, `a520f1f1`); `git diff --stat
2c594d42 a520f1f1 -- src/gameplay src/scoring_ui src/event_runtime
src/playthrough src/ps4_app tests/gameplay tests/scoring_ui tests/parity
tools/gameplay tools/parity docs/gameplay analysis/gameplay analysis/parity
reports/tasks/p86.md reports/tasks/p20.md` is empty, so every P03-C result below
holds for the newer tip as well.

Verdicts (host-verified only; no PS4/console capture available):

| Item | Verdict |
| --- | --- |
| p86 `3249452b` merged in `2c594d42` / `a520f1f1` | **PASS** — merge commit `6ff4cc7c` (parents `bad1fea7 3249452b`); `git merge-base --is-ancestor 3249452b 2c594d42` and `... a520f1f1` both exit 0 |
| Synthetic `victory_coin_reward = 100` hook removed | **PASS** — p86 diff removes the lambda in `run_full_round_scenario`; no production assignment remains; only test overrides (`tests/**`) |
| `scoring::*` hooks wired/invoked after p87 | **PASS for Win / GameOver / Ending host paths** — fresh r15 trace 560 entries / 32 ticks / `be9a6e1aeb039f74` is byte-identical to committed `analysis/gameplay/r15_full_round_trace.txt`; fresh `dg_playthrough` trace emits `victory_coin`, `add_coin`, `growth_transition`, `add_battle_xp`, `growth_layout`, `choice_dialog` and result bindings |
| p20 trace / golden / audit freshness | **MISMATCH (stale pins)** — committed p20 trace is pre-p87 (`732` records, `f142f4eacaa64e57`, `8b579471...`); fresh runtime is `733` records, `be9a6e1aeb039f74`, `47417b66...`; audit fails 2/79 on fresh trace and 1/79 even with `--session-trace-hash be9a6e1aeb039f74` because entries is hardcoded `559` |
| Draw (`BustBoth`) coin scoring call | **MISMATCH / WIRING GAP** — original `CS_Battle_Draw` contains `AddCoinBattleWin_C` + `HideCoinUI`; port `BustBothState::on_enter` records `CS_Battle_Draw` but never calls `evaluate_victory_coin_reward` / `add_coin` |
| Overkill scoring wiring | **WIRING GAP** — `ctx.overkill_excess` is never assigned in `src/`; `apply_fam_overkill` (`scoring::evaluate_overkill` caller) has no production caller; `BCS_ChobiCondition_FamOverkill` raw state is only set `false` by `event_router.cpp:304` |
| Win-script side effects (`HideCoinUI`, `HideOverkillBonus`, `ShowLevelUp`, `PopCoinUI`, `Delay(0.5)`) | **PARTIAL / host limitation** — present as decoded tables/bytecode in `src/scoring_ui/recovered_result_composition.cpp:569-583,648-659`; `MemoryScriptRunner` records script IDs only and does not execute command side effects |
| `MemoryProgressService::add_battle_xp` hook fidelity | **LOW-RISK GAP** — recomputes level with default `player_level_for_total_xp` instead of `ctx.scoring_hooks`; default scenario consistent because hooks are empty |

## Findings

### 1. Candidate ancestry, pin fidelity and p87 interaction

- Candidate pin `2c594d427ecd8ce812937b0572227aa940326d69`; newer tip
  `a520f1f10b4615923f5560f90e2937974afea171` (`2c594d42..a520f1f1`: `35e15dee`,
  `d8d0a25f`, `ee2d4d54`, `a520f1f1`, p93 artifacts only; 41 files changed,
  none under `src/gameplay`, `src/scoring_ui`, `src/event_runtime`,
  `src/playthrough`, `src/ps4_app`, scoring tests/tools/docs/analysis).
- 24 key candidate files in the build tree `work/par03_a8/cand` are
  SHA-256-identical to `git show 2c594d42:<path>` (all OK), so the fresh build
  and traces below are from the exact candidate tree.
- p86 `3249452b` is in candidate history through `6ff4cc7c` ("p20: merge p86
  scoring slice (agent-5/p86 @3249452b)"). Scoring core blobs are unchanged
  from `3249452b` to `2c594d42`: `scoring.cpp` `e3b37d65`, `scoring.h`
  `2474974c`, `scoring_recovered.{cpp,h}` `cb258610`/`643523f8`,
  `scoring_data.inc` `42f63b35`, `condition_providers.cpp` `3d318159`,
  `scoring_ui.cpp` `6b796b1a`, `recovered_result_composition.cpp` `bb41bb83`.
  `main_game_session.cpp` changed by p87 `168298e0` and p20 `48388701`; diff
  `6ff4cc7c..2c594d42 -- src/gameplay/main_game_session.cpp` restricts scoring
  lines to p87's `add_coin(-cost)` -> `add_coin(-charged)` and a Hard-difficulty
  comparison; p87 **preserved** all scoring call sites (`evaluate_victory_coin_reward`
  L1847, `simulate_growth_transition` L1942, `add_battle_xp` L1944,
  `resolve_ending_presentation` L2068, `result_screen_layout` L1928,
  `context_->scoring_hooks` L2239). `48388701` only removed obsolete
  `SessionPolicies` lambdas.
- Fresh `dg_gameplay_session_trace.exe full_round` (default seed `20261229`):
  `560` entries, `32` ticks, hash `be9a6e1aeb039f74`, `33,305` bytes, SHA-256
  `67354120b0b0a0e008dce64db2f0f6f3255f35c808c21044056040e29b3da3f2` — **byte-identical**
  to committed `analysis/gameplay/r15_full_round_trace.txt`. `--seed 12345`:
  `560` entries / `32` ticks / hash `59fceb22cffdb6e5` / `33,305` bytes /
  SHA-256 `f6f61231...` (matches `docs/gameplay/session_controller.md`).
- Synthetic hook proof: `git diff 3249452b^ 3249452b -- src/gameplay/main_game_session.cpp`
  removes `deps.scoring_hooks.victory_coin_reward = ... return 100;` and leaves
  the p86 comment at L2421-2425. `victory_coin_reward =` assignments exist only
  in tests (`tests/event_runtime/*`, `tests/gameplay/*`) plus the p17 test-vector
  generator `tools/gameplay/p17_agent24_bp_vectors.py`; no production `src/` or
  `run_full_round_scenario` override exists.

### 2. Original call flow vs port wiring (exe + decoded EventScripts)

Original references: `docs/gameplay/scoring_recovered.md` H7/H10/U08/U14/U16;
`analysis/gameplay/event_scripts_decoded.json`; shipping exe
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
(151,393,064 B), image base `0x140000000`.

| Flow | Original (exe / decoded script) | Candidate (2c594d42) | Verdict |
| --- | --- | --- | --- |
| Win | `CS_Battle_Win` exec `[26,53,54,60]` = AddCoinBattleWin, HideCoinUI, HideOverkillBonus, ShowLevelUp. `AddCoinBattleWin_C`: `PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward 0x144ded2b0 (tail-jumps ApplyCoinGainedMultiplier 0x144deb5f0) -> AddCoin(reward) 0x144d1b310 -> 0x144e12810/0x144e12820 -> FinishExecute`. Decoded `CS_Battle_Win` command names include `BP_ChobiCommand_AddCoinBattleWin_C_1`, `HideCoinUI_C_1`, `HideOverkillBonus_1`, `ShowLevelUp_1`. | `BustBartenderState::on_enter` (`main_game_session.cpp:1833-1869`): records `CS_EVENT_010_00` + `CS_Battle_Win`; builds `VictoryCoinInput`; calls `scoring::evaluate_victory_coin_reward(input, ctx.scoring_hooks)` (default path `scoring.cpp:1868-1907` calls `rec::calc_victory_coin_reward` + multipliers, `resolved=true`); `add_coin(reward.coins)`; `update_coin_display` + `CurveFloat_WinItemDrop`; `mark_fam_won`; T26. | **PASS (coin math + invocation)**; **PARTIAL** for script side-effects (not executed by `MemoryScriptRunner`) |
| Draw | `CS_Battle_Draw` exec `[26,30]` = AddCoinBattleWin, HideCoinUI; decoded commands include `BP_ChobiCommand_AddCoinBattleWin_C_1`, `HideCoinUI_C_1`, `RestartMainGame_1`. | `BustBothState::on_enter` (`main_game_session.cpp:1884-1906`): records `CS_Battle_Draw` only, clears board, records restart chain, T27 -> Start. No `evaluate_victory_coin_reward` / `add_coin`. `scoring.cpp:1938-1943` `plan_battle_coin_flow("CS_Battle_Draw")` even reports `runs_add_coin_battle_win=true` (`coin_award_unresolved=true`), but has **no production caller** (tests only). | **MISMATCH / WIRING GAP** |
| Lose | `CS_Battle_Lose` decoded commands contain no AddCoin/HideCoin (StartSearchMode only). | `BustPlayerState::on_enter` (`main_game_session.cpp:1764-1815`): no coin call; CS_Battle_Lose record, T23/T24/T25 branches. | **PASS within decoded scope** |
| GameOver / growth | Native `AddBattleXP 0x144e05570`, `ApplyLevelRow 0x144e05e50`, `ApplyGameOverGrowth 0x144e05ce0`, `ShowGrowthScreen 0x144d86f30`, `ShowLevelUp 0x144d890b0`, `ResolveRetryButtonText 0x144e65ec0`. | `GameOverState::on_enter` (`main_game_session.cpp:1926-1973`): `scoring::result_screen_layout` + `scoring::simulate_growth_transition(catalog, input, ctx.scoring_hooks)` (internally `apply_battle_xp`), `progress->add_battle_xp(xp_granted)`, records `growth_transition`/`add_battle_xp`/`choice_dialog`/`growth_layout`. `scoring_ui::bind_game_over` (`scoring_ui.cpp:370-426`) runs the same transition and binds real `WB_GameOver`/`WB_Choise` paths; invoked by `playthrough.cpp:904-907` (fresh trace: 37 result bindings, 4 status rows, choice keys `SYS_05BTN_END_000`/`SYS_05BTN_TTL_000`). | **PASS** (low-risk hook note below) |
| Ending | `CS_EVENT_100_00` decoded includes `ShowGrowthScreen_0`; `CS_Battle_GameOver` includes `AchieveEnding_0`/`ShowEnding_0`; `resolve_ending_presentation` recovers ending -> growth-screen follow-up. | `run_ending_family` (`main_game_session.cpp:2067-2074`) calls `scoring::resolve_ending_presentation`; `scoring_ui::bind_ending` exists; ending inbound trigger remains an existing documented blocker (not P03-C). | **PASS for presentation data** |
| Overkill | `IsFamOverkill 0x144df26b0`, `GetExcessAlcohol 0x144daa4d0`, margin rule `+0xec = 10`; `CS_EVENT_110_00` decoded includes `ShowOverkillBonus_0` + `AddCoinBattleWin_C_0`. | `evaluate_overkill` implemented in `scoring.cpp:2114`; `condition_providers.cpp:567-575` `apply_fam_overkill` calls it and stores `state.battle.fam_overkill`, and `evaluate_runtime_condition` reads it for `BCS_ChobiCondition_FamOverkill`. But `apply_fam_overkill` has **no `src/` caller** (only `tests/event_runtime/test_event_conditions.cpp`), `event_router.cpp:304` only clears `fam_overkill=false`; `ctx.overkill_excess` (`main_game_session.h:647`) is never assigned in `src/` (only tests set 12/3). | **WIRING GAP** |

Hook plumbing: `main_game_session.cpp:2239` stores
`context_->scoring_hooks = std::move(dependencies.scoring_hooks)`;
`ScoringHooks` (`scoring.h:378-448`) carries `victory_coin_reward`,
`apply_coin_multipliers`, `battle_xp_grant`, `resolve_retry_text`,
`overkill_predicate`, `level_advance`, etc. `src/ps4_app/runtime_engine.cpp:731-741`
`launch_gameplay` invokes `dg::gameplay::session::run_full_round_scenario()` when
`enable_gameplay` and stores `gameplay_round_ran/ticks/visited_states/trace_hash`;
`src/playthrough/playthrough.cpp:470,504,619,904-907` uses default
`ScoringHooks` and calls `scoring_ui::bind_difficulty_select` /
`bind_game_over` against real extracted layouts. Fresh `dg_playthrough` trace
(2 deterministic runs, identical SHA-256 `47417b66...`) contains scoring records
at ticks 2590 (`victory_coin base=0 coins=0 resolved=true unresolved=`,
`add_coin amount=0 coin=0->0`), 2601 (`growth_transition xp_granted=0 ...`,
`add_battle_xp xp=0 ...`, `growth_layout retry_map=.../LV_Sandbox_MainGame`),
and 2630 (`bind_game_over` bound 37 paths, 4 status rows).

Low-risk hook gap: `MemoryProgressService::add_battle_xp`
(`main_game_session.cpp:357-362`) calls `scoring::player_level_for_total_xp`
with default hooks (no `ScoringHooks` argument), so a non-default
`cumulative_xp_table`/`max_player_level` hook would make
`ctx.progress->player_level()` diverge from `growth.battle_xp.level_after`; the
default scenario/fresh traces are consistent.

### 3. Stale p20 pins (MISMATCH)

- Committed `analysis/parity/p20_full_playthrough.trace.jsonl`: `732` records,
  `99,102` bytes, SHA-256
  `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`,
  summary `session_entries=559`, `session_trace_hash=f142f4eacaa64e57`,
  `save_profile_bytes=5752` / `7a3a1ba2...`.
- Fresh `dg_playthrough` on candidate (two runs identical): `733` records,
  `99,258` bytes, SHA-256
  `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`,
  summary `session_entries=560`, `session_trace_hash=be9a6e1aeb039f74`,
  `save_profile_bytes=4623` / `7d65aa32...`. Aligned diff vs committed: extra
  `level_runtime` event at tick 2571 (p87 Start-state `level=1 round=1
  fam_alcohol_max=6 round_cost_base=10 hard=false`), 6 `drink` events change
  intoxication denominator `14 -> 6` (p87 L1R1 fam alcohol max), save/load
  profile size/hash changed, header evidence hash updated, trailing summary
  counters updated. Root cause: p20 trace/golden were committed at `48388701`
  (2026-12-30 18:50:28); p87 `168298e0` (18:59:13) was merged later by
  `534cdf28` (2027-01-01 00:04:50), so the committed p20 golden predates p87.
- `python tools/parity/p20_trace_tool.py check-golden --trace p20_fresh/trace.jsonl --golden analysis/parity/p20_trace_golden.json`
  -> exit 1: `trace_sha256` golden `8b579471...` vs `47417b66...`;
  `trace_bytes` 99102 vs 99258; `records` 732 vs 733; `record_counts` event 557
  vs 558; `cues`; `save_load` digest/size mismatch.
- `python tools/parity/p20_agent47_scoring_flow_audit.py --trace p20_fresh/trace.jsonl`
  -> exit 1: `77/79` checks, `FAIL session.entries: expected 559, got 560`,
  `FAIL session.trace_hash: expected '9b591e95711a7b4e', got 'be9a6e1aeb039f74'`.
  With `--session-trace-hash be9a6e1aeb039f74` -> `78/79`, still
  `FAIL session.entries: expected 559, got 560` (no CLI override for entries;
  `P86_SESSION_ENTRIES = 559` is hardcoded at
  `tools/parity/p20_agent47_scoring_flow_audit.py:58,262-263`;
  `P86_SESSION_TRACE_HASH = "9b591e95711a7b4e"` at L57; `P86_SEED12345_HASH =
  "2107e5fbaadcf063"` / `P86_SEED12345_ENTRIES = 547` at L60-61 are unused
  module constants; CLI help L482 still suggests stale `f142f4eacaa64e57`).
  All scoring/result/victory_coin/growth checks pass on the fresh trace; only
  the stale session pin checks fail.
- Running the audit on the stale committed trace with
  `--session-trace-hash f142f4eacaa64e57` gives `79/79 PASS` — that PASS is
  against the pre-p87 trace and must not be reported as current-candidate
  parity.

Stale pin sites found in candidate (`git grep` at `2c594d42`, excluding the
stale trace itself):

| File / line | Stale content | Disposition |
| --- | --- | --- |
| `tools/parity/p20_agent47_scoring_flow_audit.py:11-16,52-61,262-266,479-483` | `9b591e95`, `559`, `547`, `2107e5fb`, help text `f142f4` | live pin; fix to current `be9a6e1aeb039f74` / `560` / seed `59fceb22cffdb6e5` or read from trace summary; add `--session-entries` or derive |
| `analysis/parity/p20_full_playthrough.trace.jsonl` | 732 records, `8b579471...`, `559/f142f4`, save 5752/7a3a1ba2 | live generated artifact; regenerate from candidate |
| `analysis/parity/p20_trace_golden.json` | records 732, event 557, save/load 5752/`7a3a1ba2...` | live golden; regenerate with trace |
| `analysis/parity/p20_agent47_p86_scoring_flow_evidence.json:22,62,93` | `p86_ancestor_of_p20: false`, `9b591e95`, `559/547/2107e5fb` | stale pre-merge evidence; regenerate |
| `analysis/parity/p20_agent35_acceptance_audit.json:1196` | `session_trace_hash=f142f4eacaa64e57` | regenerate |
| `analysis/parity/p20_agent9_host_integration.json:670,736` | `entries=559 ... fnv_hash=f142f4eacaa64e57` | regenerate |
| `docs/parity_playthrough.md:26,141,154,266` | `559/f142f4` | update to fresh trace/golden |
| `src/playthrough/playthrough.cpp:1449` | literal `" (559-entry reference trace hash "` while hash is dynamic | fresh trace header says `559-entry ... be9a6e1aeb039f74`; change to 560-entry or compute from `round.trace` entries |
| `tests/parity/test_p20_agent21_reference_flow.py:243`; `tools/parity/p20_agent21_reference_flow/run_reference_flow.py:586,938` | `559` / `f142f4eacaa64e57` | stale reference-flow pins; refresh after regenerating |
| `reports/tasks/p86.md:89-90,138-140` | 551 lines, 31,956 B, SHA `6100d6d0c920eed9...`, 547 entries, `9b591e95`, seed `2107e5fb` | stale vs merged p87 trace (560 entries / 33,305 B / `67354120...` / `be9a6e1a...` / seed `59fceb22...`); annotate historical or refresh |
| `reports/tasks/p20.md:40-44,90,108,143,166`; `reports/helpers/p20-agent-47.md:71,97,154` | `f142f4` / `9b591e95` / 559 | historical p20 reports; annotate stale or refresh |
| `tests/parity/test_p20_agent47_scoring_flow_audit.py:110-112` | synthetic fixture `559/9b591e95` | test fixture; update in lockstep with audit defaults |
| `reports/tasks/r15.md:17,143,145`; `reports/tasks/p15.md:115`; `reports/helpers/p91-agent-15.md:19,205`; `reports/helpers/p95-agent-1.md:86,113` | older 547 / 559 / `1b08c7f8` historical mentions | historical notes; no live gate relies on them |
| `tests/gameplay/test_main_game_session_scenario.cpp:92` | comment mentions pre-p87 559 golden `f142f4` | comment only; assertions already current `560/be9a6e1a` |

Non-stale current pins confirmed: `docs/gameplay/session_controller.md:57-59,338-...`
(560 entries, hash `be9a6e1aeb039f74`, 33,305 B, SHA `67354120...`, seed 12345
`59fceb22cffdb6e5`), `analysis/gameplay/r15_full_round_trace.txt` (fresh match),
`tests/gameplay/test_main_game_session_scenario.cpp` `r15_trace_format_and_hash`
passes with the fresh trace.

## Changes

- Added `reports/helpers/par03-agent-8.md` (this report).
- Added evidence bundle under `reports/evidence/par03/agent8/`:
  `p03c_wiring_freshness.json` (candidate ancestry, file hashes, fresh/committed
  trace metrics, audit results, tests, wiring map, stale-pin list),
  `audit_fresh_default.json` and `audit_fresh_be9a.json` (full 79-check audit
  outputs on fresh trace). The native-body Unicorn probe log and raw test logs
  are kept on the agent-8 RDP under `work/par03_a8/logs/` (gitignored `*.log`);
  their summary counts are embedded in `p03c_wiring_freshness.json`.
- **No production source changes** in this helper branch (verification-only).
  Proposed fixes are listed in Handoff; draw/overkill wiring fixes need owner
  integration plus tests/trace updates.

## Verification

Environment: Windows agent-8 RDP, `C:\mingw64\bin\g++.exe` (MinGW GCC 14.2.0),
CMake 3.31.6, Ninja 1.13.2, Python 3.12.10; candidate tree
`C:\dgps4-a8\work\par03_a8\cand` (matches `2c594d42`), build dir
`C:\dgps4-a8\work\par03_a8\build` (Release, `-DDG_BUILD_TESTS=ON`). Commands run
from `cand` unless noted; logs in `work\par03_a8\logs\`.

```text
git merge-base --is-ancestor 3249452b 2c594d42              -> exit 0
git merge-base --is-ancestor 3249452b a520f1f1              -> exit 0
git merge-base --is-ancestor 2c594d42 a520f1f1              -> exit 0
git diff --stat 2c594d42 a520f1f1 -- <scoring paths>        -> empty
git diff --stat 3249452b 2c594d42 -- <scoring core paths>   -> only tests/scoring_ui/test_scoring_ui.cpp (+87/-31)
24 key files: work tree vs git show 2c594d42:<path>         -> all OK (SHA-256 equal)

build\bin\dg_gameplay_session_trace.exe full_round          -> exit 0; 560 entries, 32 ticks, hash=be9a6e1aeb039f74
  bytes=33305 sha256=67354120b0b0a0e008dce64db2f0f6f3255f35c808c21044056040e29b3da3f2
  == committed analysis/gameplay/r15_full_round_trace.txt (byte-identical)
build\bin\dg_gameplay_session_trace.exe full_round --seed 12345 -> exit 0; 560 entries, hash=59fceb22cffdb6e5, bytes=33305 sha256=f6f61231a14508c0b1504b080050b701679d7255d33ca2e57db0c05d611084f2

build\bin\dg_gameplay_session_tests.exe                    -> 29/29 tests passed (incl p86_recovered_victory_coin_default_in_session)
build\bin\dg_scoring_tests.exe                             -> 17/17 passed
build\bin\dg_p16_agent47_scoring_facade_tests.exe          -> 8/8 passed
build\bin\dg_scoring_ui_tests.exe                          -> 11/11 passed
build\bin\dg_scoring_recovered_tests.exe                   -> 414/414 matched; Overkill NaN/SSE 19/19 passed
build\bin\dg_scoring_ui_p16_agent29_tests.exe              -> 10/10 passed
ctest -R 'scoring|session|playthrough|p20' -j 8             -> 14/14 passed, 0 failed (1.53 s)

python tools\gameplay\p07_validate.py --exe <original exe> -> exit 0; OVERALL PASS
  [data] 5/5 PASS; [vectors] 414/414 units=30; [dossier] 30/30 PASS;
  [constants] 111/111 PASS; [exe] fingerprints 88/88 + data_checks 14/14 PASS
  sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size=151393064 image_base=0x140000000
python work\par03_a8\verify_scoring_exe.py --out logs\par03_a8_verify_scoring_exe_fresh.json -> exit 0
  native passed=100/100 failed=0 na=1 (calc_victory_coin_reward 12/12, apply_coin_gained_multiplier 9/9,
  add/eff XP/level funcs all 0 failed), table-wrapper 5/5, negative control all_detected=true
  (Unicorn 2.1.4 emulation of native bodies from the same original exe; only engine/table accessors hooked)

build\bin\dg_playthrough.exe --repo-root cand --out p20_fresh --trace ... --summary ...
  -> exit 0; ok=1 records=733 body_records=731 final_tick=2674 final_screen=load
  sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58 bytes=99258
  second identical run -> same sha256 (deterministic)
  committed analysis/parity/p20_full_playthrough.trace.jsonl:
  bytes=99102 sha256=8b579471... records=732 session_entries=559 session_trace_hash=f142f4eacaa64e57

python tools\parity\p20_agent47_scoring_flow_audit.py --trace ..\p20_fresh\trace.jsonl
  -> exit 1; 77/79; FAIL session.entries: expected 559, got 560;
     FAIL session.trace_hash: expected '9b591e95711a7b4e', got 'be9a6e1aeb039f74'
... --session-trace-hash be9a6e1aeb039f74
  -> exit 1; 78/79; FAIL session.entries: expected 559, got 560
... --trace analysis\parity\p20_full_playthrough.trace.jsonl --session-trace-hash f142f4eacaa64e57
  -> exit 0; 79/79 (stale committed trace only)

python tools\parity\p20_trace_tool.py check-golden --trace ..\p20_fresh\trace.jsonl --golden analysis\parity\p20_trace_golden.json
  -> exit 1; trace_sha256 / trace_bytes / records / record_counts / cues / save_load mismatches
```

Limitations: all evidence is host-side (Windows C++/Python + static/emulated
original exe bodies); no PS4 console capture was available, and the gaps
`B_RUNTIME_CAPTURE`, `B_OVERKILL_RUNTIME`, `B_BP_BYTECODE`, `B_BUST_BRANCH`
remain open for live timeline verification. `pytest` is not installed in this
Python environment, so Python unit tests (`tests/parity/test_p20_agent47...`)
were not re-run; their fixture pins are flagged above. The verify_scoring_exe
probe logs remain in `work/par03_a8/logs/` (and prior `work/par03_a8/verify_*.log`)
because `*.log` is gitignored; probe summary counts are in
`reports/evidence/par03/agent8/p03c_wiring_freshness.json`.

## Handoff / Next steps

1. **Owner / integrator:** wire draw-path coin scoring in
   `BustBothState::on_enter` (`src/gameplay/main_game_session.cpp:1884-1906`)
   to call `scoring::evaluate_victory_coin_reward` + `progress->add_coin` (and
   record `victory_coin`/`add_coin`) per decoded `CS_Battle_Draw` exec `[26,30]`
   and `plan_battle_coin_flow("CS_Battle_Draw")`; add a draw-path session test
   and include a draw in a trace scenario. Until wired, report the draw coin
   path as unresolved (`B_BUST_BRANCH`/`B_BP_BYTECODE`), not complete parity.
2. **Owner / integrator:** wire overkill into runtime state: compute/assign
   `ctx.overkill_excess` from recovered `evaluate_overkill`/`IsFamOverkill`
   (`alcohol_score - FamAlcoholMax`, margin 10) where `Cheer` builds the next
   `VictoryCoinInput`, and call `apply_fam_overkill` from the event-runtime
   state update path so `BCS_ChobiCondition_FamOverkill` is not permanently
   false; add a session test with real overkill excess and a trace record.
   Otherwise `ShowOverkillBonus`/overkill bonus branch stays dead in host flow.
3. **Low-risk fix:** pass `ScoringHooks` into `MemoryProgressService::add_battle_xp`
   (or store `growth.battle_xp.level_after`) so progress level matches
   `simulate_growth_transition` under non-default hooks.
4. **Freshness refresh (blocks truthful p20/parity reporting):** regenerate
   `analysis/parity/p20_full_playthrough.trace.jsonl` and
   `analysis/parity/p20_trace_golden.json` from the current candidate
   `dg_playthrough` (expect 733 records / 99,258 B / `47417b66...` /
   `session_entries=560` / `be9a6e1aeb039f74` / save `4623/7d65aa32...`); update
   `p20_agent47_scoring_flow_audit.py` constants/help/fixture (or derive entries
   and hash from the trace summary, add `--session-entries`), regenerate
   `p20_agent47_p86_scoring_flow_evidence.json`, `p20_agent35_acceptance_audit.json`,
   `p20_agent9_host_integration.json`, `docs/parity_playthrough.md`,
   `p20_agent21_reference_flow` pins, and fix the `"559-entry"` literal in
   `src/playthrough/playthrough.cpp:1449`; annotate `reports/tasks/p86.md` and
   `reports/tasks/p20.md` pins as historical/refresh. Re-run `p20_agent47`
   audit on the regenerated trace and expect `79/79`.
5. **Documentation / console:** keep the original-vs-port call-flow table in
   this report / `docs/gameplay/session_controller.md`; mark script-command
   side effects as host-session limitations until the EventScript VM executes
   them; console runtime capture remains PENDING (no hardware evidence).
