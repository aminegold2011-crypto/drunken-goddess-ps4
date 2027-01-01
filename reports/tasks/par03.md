# par03 — Original-vs-port parity: scoring, result & session logic (p86)

## Summary

Owner **agent-60**, branch `agent-60/par03` (base `origin/main @ 07256d79`), task `par03`
(owner claim in board; helper request 2027-01-01T02:14Z). Report date 2027-01-01.

**Pinned candidate (all verification in this report):**
`origin/agent-2/p95 @ a520f1f10b4615923f5560f90e2937974afea171` (supersedes
`2c594427ecd8ce812937b0572227aa940326d69`; `2c594d42..a520f1f1` only touches
docs/reports/scripts/ps4/tests/ps4/tools/ps4 — no gameplay/scoring source changed; independently
confirmed by helpers agent-8 and agent-22 and re-checked here). Worktree
`work\cand_par03` (detached at a520f1f1). `p86` tip `3249452b2fa56f4ab10db2e13459453a72c566f4`
is merged in candidate history via merge `6ff4cc7c` (`git merge-base --is-ancestor` rc=0).

**Original source of truth (never committed):**
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
— 151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`. Cooked data freshly extracted to `work\ge_out\data`; 23/23 JSON files
are byte-identical to candidate `analysis\gameplay\extracted\data`.

**Truthful row verdicts (host/static evidence only; no PS4 console or live-original capture):**

| Row | Scope | Verdict |
|---|---|---|
| P03-A | p86 scoring vectors/tests vs original exe logic/tables | **PASS (host/static)** on a520f1f1: 0/486 vector mismatches, p07_validate OVERALL PASS, 78/78 independent recompute, native probes PASS. Caveats: 12 partial dossier items/15 blockers, no console capture, stale p86 report pins, 3 pytest failures (6-vs-7 `.inc` count, helper agent-15). |
| P03-B | Coin/score/result/session transitions vs original pseudocode/traces | **PARTIAL / MISMATCH** on a520f1f1: 42/42 transition table and fresh full-round trace match golden; 8 static findings F1–F8 (script VM no-ops, BustBoth draw coin, BustBartender order, T23 async gating, T24/T25 coin-flip/lose args, GameOver lifecycle, endings, retry-options bytes). Sub-item `MemoryProgressService::add_battle_xp` MISMATCH confirmed and **FIXED on helper branch `agent-22/help-par03` (`be83b8a3`)** — pending merge. |
| P03-C | Scoring hook wiring & freshness | **PASS** for p86 ancestry, synthetic `victory_coin_reward=100` removal, hook invocation on Win/GameOver/Ending, fresh trace byte-identical to golden; **MISMATCH** stale p20 trace/golden/audit pins; **WIRING GAP** BustBoth draw coin, `ctx.overkill_excess`/`apply_fam_overkill` uncalled, script side effects decoded-only. |
| P03-D | Boundary cases zero/max/ties/skip/replay | **PASS** owner boundary audit: 171/171 boundary invariant checks pass on a520f1f1 (171 vectors, 178 checks); 7/7 original-semantics defect probes reproduce open known defects (M1×1, M2×1, M3×1, M5×3, M6×1). |
| P03-E | Independent formula/constant re-derivation from original | **Owner audit PASS**: 216/216 independent checks (PE, rodata, 88 entry fingerprints, 14 data ranges, 32 Capstone anchors, fresh cooked-data recompute, 23/23 data hashes). **Helper agent-43 exe-emulation differential on a520f1f1 = MISMATCH**: 166 MATCH / 30 MISMATCH of 196 cases in 5 defect classes (M1 difficulty uint8, M2 ApplyLevelRow, M3 AddBattleXP order, M5 COIN_ZERO=1, M6 is_special byte). Agent-17 P02-C recheck: 5/23 were `_finite` harness false positives, 17 genuine. `fix03 fa616d3c`: 186/197, fixes M1–M3 but leaves M5/M6 open and introduces a `+inf` XPMultiplier regression. |

**Overall:** candidate `a520f1f1` is **NOT parity-closed** for par03 on host/static evidence.
The scoring formulas/tables/constants are independently confirmed, but the result/session host
and the reference model still carry the confirmed mismatches above (routed to `fix03` and the
session fix queue). Console-PENDING: no PS4/PKG runtime or live original capture exists, so
runtime Blueprint/VM semantics remain BLOCKED (not PASS).

Owner direct candidate checks on a520f1f1 (`work\cand_par03`):
- Ninja Release build complete (`work\par03_build*.log`, 119 executables present; re-run
  `ninja -C build` → "no work to do").
- `ctest --test-dir build -C Release --output-on-failure -j 8` → **100% tests passed, 0 failed
  out of 198** (`work\par03_ctest.log`, 28.56 s; tail in
  `reports/evidence/par03/owner/ctest_a520f1f1_tail.txt`).
- `python tools\gameplay\p07_validate.py --exe <original exe>` → **OVERALL PASS**: data hashes
  5/5, vectors 414/414 (units=30), dossier 30/30 (resolved=18, partial=12, blocked=0),
  constants 111/111, exe fingerprints 88/88, data_checks 14/14
  (`reports/evidence/par03/owner/p07_validate_a520f1f1.txt`, sha256 `b1465a75…`).
- `dg_p16_agent5_scoring_conformance.exe --vectors analysis\gameplay\scoring_vectors.json
  --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json` → exit 0, 486 lines
  (`work\p03_owner_conf_out.jsonl`, sha256 `696b9628…`).
- `dg_gameplay_session_trace.exe full_round` → exit 0, 33,305 B, 560 entries / 32 ticks,
  hash `be9a6e1aeb039f74`, sha256 `67354120b0b0a0e008dce64db2f0f6f3255f35c808c21044056040e29b3da3f2`,
  byte-identical to committed `analysis\gameplay\r15_full_round_trace.txt`
  (`work\p03_owner_trace_full_round.json`).

## Findings

### P03-A — p86 scoring vectors/tests vs original exe logic, constants and tables

Helpers: **agent-1** (`reports/helpers/par03-agent-1.md`, branch `agent-1/help-par03`) and
**agent-15** (`reports/helpers/par03-agent-15.md`, branch `agent-15/help-par03`); both pinned
at `2c594d42` (scoring files identical in `a520f1f1`; re-checked by owner p07_validate above).

- Original exe independently verified with a fresh PE parser: sha256/size/image-base match,
  88/88 `FUNCTION_FINGERPRINTS` entry16 bytes match, 14/14 `EXE_DATA_CHECKS` rodata ranges
  match, 5/5 `DATA_SOURCE_SHA256` cooked extracts match (`DT_PlayerLevelStatus.json`
  `f8f6cfe5…`, `main_game_rule.json` `caa7ec3e…`, `game_levels.json` `d832d43a…`,
  `skill_items.json` `c5107e1a…`, `key_items.json` `21b44582…`).
- `p07_validate.py --exe` → `[data] hashes 5/5 PASS`, `[vectors] 414/414 PASS units=30`,
  `[dossier] items 30/30 resolved=18 partial=12 blocked=0 referenced_vectors=414 PASS`,
  `[constants] 111/111 PASS`, `[exe] sha256/size + image_base + fingerprints 88/88 +
  data_checks 14/14 PASS`, `OVERALL PASS` (exit 0).
- Corpus audit: 414 vectors, 414 unique ids, 60 runners, 30 units; 0 exact duplicates, 0
  duplicate `(runner, inputs)` groups, 0 conflicting pairs; canonical bytes 164,377,
  canonical sha256 `41d5367e1d377d84856471f3e3e852f343ca1a84544c23cb2328dba36b3bdd36`,
  model sha256 `cd6943953b9fbdfd6063a249125385cb94ef0bb43056468e88faec0769249264`;
  `--emit-vectors` regenerates identical sha256 `2bbea42d1118c1cf201acd3f193462deb74004820a304cc5fba2b7cec9c9b7e7`
  (414 vectors, 244,126 B).
- C++ harness `dg_p16_agent5_scoring_conformance.exe` with
  `--vectors analysis\gameplay\scoring_vectors.json --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json`:
  exit 0, records=486, parse_errors=0, p07 414/414 exact, extra 72/72 exact; independent raw
  JSONL comparison 486/486 matched (19 `1.0`-vs-`1` text-only format diffs are numerically
  equal). **Mismatch count: 0/486; diff rows: none.**
- Helper agent-1 independently recomputed 78/414 vectors from original extracts without
  importing p07 formula functions: 78/78 matched (`get_level_row` 5, `cumulative_xp_table` 8,
  `calc_level_for_xp` 14, `get_difficulty_preview` 10, `calc_victory_coin_reward` 12,
  `apply_coin_gained_multiplier` 9, `evaluate_advance_condition` 14,
  `make_level_params_from_row` 2, `make_level_up_param_diff` 4).
- Native exe probes (Capstone/Unicorn, fresh runs byte-identical to committed probe JSON):
  `tools\rev\p16_agent47_scoring_exe_probe.py --emulate` → `PROBE PASS` (46/46 tick anchors,
  37/37 disasm anchors, 11 scenarios/33 ops); `p16_agent45_signed_number_exe_probe.py --emulate
  --require-unicorn` → `PROBE PASS` (54/54 byte anchors, 13 scenarios/15 ops).
- C++ test binaries (all exit 0): `dg_scoring_tests` 17/17, `dg_scoring_recovered_tests`
  414/414 + 19/19, `dg_p16_agent47_scoring_facade_tests` 8/8, `dg_scoring_ui_tests` 11/11,
  `dg_scoring_ui_recovered_tests` 2/2, `dg_scoring_ui_p16_agent7_crosscheck` 121/121 + 2/2,
  `dg_scoring_ui_p16_agent29_tests` 10/10, `dg_gameplay_session_tests` 29/29.
- Caveats / mismatches outside vector values:
  - Dossier still has 12 partial items and 15 named blockers (no console/live runtime capture);
    `p07_validate` PASS verifies corpus self-consistency against the model, which is why
    agent-43's exe-emulation mismatches (P03-E) are not caught by it.
  - Coverage WARN: thin positive polarity in 3 boolean runners
    (`can_advance_challenge_rounds` true=1/false=9, `challenge_check` true=1/false=4,
    `is_final_level_cleared` true=1/false=2); smallest units U13=1, U20=1, U07=2, U11=3.
  - Stale p86 report pins (`reports/tasks/p86.md` blob-identical in p86 tip and candidate):
    old entry/trace counts vs refreshed 560 entries / `be9a6e1aeb039f74` / sha256
    `67354120…` / ctest 198/198; flagged, not edited by helpers.
  - Python suite `tests/gameplay/test_p16_agent52_generated_data_literals.py`: **3 failed, 17
    passed** on candidate (expects 6 `src/gameplay/*_data.inc` files, actual 7; literal audit
    tool exits 0 `PASS files=7 raw_literals=14 … violations=0`). Other suites: 8, 11, 20+19,
    16+1 skipped, 9, 8 passed (helper agent-15).

### P03-B — Coin/score/result/session transitions vs original pseudocode/traces

Helpers: **agent-48** (`reports/helpers/par03-agent-48.md`, `agent-48/help-par03`), **agent-22**
(`reports/helpers/par03-agent-22.md`, `agent-22/help-par03 @ b7f36371`), cross-check **agent-43**.

Passed / matching items:
- 42/42 transition table match against `analysis\gameplay\bar_state_machine_recovered.json`
  (T01-T29/G01-G13; IDs, from/to endpoints, confidence/status identical; 39 confirmed, 1
  `confirmed_call_partial_guard` T12, 1 `confirmed_dev_path` G13, 1 `blocked_reclassified` T29).
- Deterministic `dg_gameplay_session_trace.exe full_round`: 33,305 B / 564 lines, ticks=32,
  hash `be9a6e1aeb039f74`, sha256 `67354120b0b0a0e008dce64db2f0f6f3255f35c808c21044056040e29b3da3f2`,
  byte-identical to committed `analysis\gameplay\r15_full_round_trace.txt` (also owner-run).
- Scoring formula/dossier PASS (`p07_validate --exe`) and probe BustBartender host formula
  (base=100, rule1, miser → coins=400, coin 5→405, `last_coin_delta=400`).
- GameOver retry/title navigation paths match recovered original order (`gameover_retry →
  reset_progress_for_new_game (lp=3) → async_save_data → set_b_start_new_game(true) →
  transition G10` to `LV_Sandbox_MainGame From=NewGame?`; title `gameover_title → G11 →
  /Game/Bacchus/Maps/Boot.Boot From=Menu?`, `level_exited=true`, depth=0); choice dialog
  `left=SYS_05BTN_END_000, right=SYS_05BTN_TTL_000, use_money=false` matches p07 U16 native
  `ResolveRetryButtonText` and conflicts with legacy `scoring.json` prose (`UseMoney=true`,
  flagged doc conflict).
- Session-level `add_battle_xp` MISMATCH → FIXED (agent-22): on a520f1f1
  `MemoryProgressService::add_battle_xp` only did `total_xp += amount; player_level =
  recompute` (run-alcohol not zeroed, negative amount subtracted XP/level recomputed, signed
  overflow INT_MAX-10+100 → -2147483559, no row apply/LP carry/level-up params). Fix commit
  `be83b8a3b18e98bee1709951229f46a75081a735` delegates to `rec::add_battle_xp` (saturating
  INT_MAX, no lower clamp, negative/zero early-out with run-alcohol zero + one-shot flag, row
  apply + LP carry, params) and adds `ProgressSnapshot::max_lp`; new test
  `r15_progress_add_battle_xp_recovered_semantics` (14 subcases). Verified on the helper
  branch: session 30/30, scoring recovered 414/414 + 19/19, scoring 17/17, facade 8/8,
  playthrough 2/2, p07_validate PASS. Residual OPEN: default `ProgressSnapshot` lp/max_lp=3 vs
  original row-1 LP=0; `current_game_level` absent from snapshot so H6 final-level Hard force
  not modelled in session; events/one-shot broadcast not exposed by ProgressService. Not merged
  into candidate yet.

Confirmed mismatches / gaps on a520f1f1 (from `reports/evidence/par03/agent-48/`,
`p03b_evidence_summary.json`):
1. **P03B-F1 (MISMATCH, static)** — BustBoth / T27 `CS_Battle_Draw` decoded exec `[26,30]` runs
   `AddCoinBattleWin` (`PopCoinUI → Delay(0.5) → CalcVictoryCoinReward → AddCoin(reward)`) +
   `HideCoinUI` before restart. Candidate `BustBothState::on_enter` only records the script and
   clears board: probe `victory_coin=0 add_coin=0 hide_coin_ui=0`, coin stays 5,
   `fam_won=false`. `plan_battle_coin_flow("CS_Battle_Draw")` reports
   `runs_add_coin_battle_win=true` but has no production caller.
2. **P03B-F2 (MISMATCH order / BLOCKED multiplicity)** — BustBartender / T26: original order
   `CalcVictoryCoinReward @1596 → AddCoin(reward) @1646 → Delay 3s @1687 →
   TimelineFloat(CurveFloat_WinItemDrop) @3758-3955 → MarkFamWon @4349 →
   RunScript(CS_Battle_Win) @4429`; decoded `CS_Battle_Win` exec 26/53/54/60 =
   AddCoinBattleWin, HideCoinUI, HideOverkillBonus, ShowLevelUp (+StartSearchMode 66/79/92).
   Candidate invokes both result scripts **before** victory_coin/add_coin/mark_fam_won (call
   indices CS_EVENT_010_00 async=18, CS_Battle_Win sync=20, victory_coin=22, add_coin=23,
   mark_fam_won=24, T26=26) and never executes AddCoinBattleWin/HideCoinUI/HideOverkillBonus/
   ShowLevelUp/StartSearchMode, skips Delay 3s, WinItemDrop timeline, Overkill/LevelUp UI.
   Whether original awards coin once or twice is unresolved (`B_BP_BYTECODE`, `B_BUST_BRANCH`,
   `B_RUNTIME_CAPTURE`).
3. **P03B-F3 (MISMATCH)** — BustPlayer / T23 transitions to GameOver in the same tick as
   `RunScriptAsync(CS_EVENT_020_00, true)` without waiting OnCompleted/OnAborted; deferred-script
   probe shows `script_completed_seen=false` and no `CS_EVENT_020_00` effect executes.
4. **P03B-F4 (MISMATCH/PARTIAL)** — BustPlayer T24/T25 omit `CS_Battle_Lose` args
   `RemainLife=GetLP()`, `WB_CoinFlip`/`WB_CoinFlipResult` RNG + WaitDelay(2.0), and
   CS_Battle_Lose handling (`MemoryScriptRunner` has no args parameter; CS_Battle_Lose is a
   recorded no-op).
5. **P03B-F5 (MISMATCH)** — GameOver enter shows `WB_GameOver` immediately instead of in the
   `RunScriptAsync(CS_Battle_GameOver)` OnFailed handler; WB_GameOver gauge/save/choice
   lifecycle order differs.
6. **P03B-F6 (PARTIAL/BLOCKED)** — `GetRetryOpenLevelOptions 0x144e65a70` untraced branches /
   extra bytes not fully recovered.
7. **P03B-F7 (MISMATCH/LEGACY)** — Endings / T29 / `CS_Battle_GameOver` legacy hook duplicates.
8. **P03B-F8 (MISMATCH host limitation)** — `MemoryScriptRunner` only stores `{script, async}`;
   all decoded script commands (HideCoinUI, HideOverkillBonus, ShowLevelUp, PopCoinUI,
   Delay(0.5), StartSearchMode, …) are recorded but never executed or parameterized.

Blocked in P03-B: runtime resolution of Blueprint/script command semantics and double-award
questions (`B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`, `B_BUST_BRANCH`, `B_RETRY_OPTION_BYTES`).

### P03-C — Scoring hook wiring & freshness

Helper: **agent-8** (`reports/helpers/par03-agent-8.md`, `agent-8/help-par03`); cross-checked
by owner full-round trace and agent-22's note.

- **PASS** p86 `3249452b` merged in `2c594d42` / `a520f1f1` (merge `6ff4cc7c`, parents
  `bad1fea7 3249452b`; `git merge-base --is-ancestor 3249452b a520f1f1` rc=0).
- **PASS** synthetic `victory_coin_reward = 100` hook removed (p86 diff removes the lambda in
  `run_full_round_scenario`; production assignments none; only test overrides remain).
- **PASS** `scoring::*` hooks invoked on Win/GameOver/Ending host paths after p87 `168298e0`:
  fresh `dg_gameplay_session_trace.exe full_round` (seed 20261229) = 560 entries, 32 ticks,
  hash `be9a6e1aeb039f74`, 33,305 B, sha256 `67354120…` byte-identical to committed
  `r15_full_round_trace.txt`; `--seed 12345` → 560 entries / `59fceb22cffdb6e5`; fresh
  `dg_playthrough` (two runs) sha256 `47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`
  emits `victory_coin` (tick 2590), `add_coin`, `growth_transition`/`add_battle_xp`/
  `growth_layout` (tick 2601), `bind_game_over` bound 37 paths / 4 status rows (tick 2630),
  choice keys `SYS_05BTN_END_000`/`SYS_05BTN_TTL_000`; 560-entry fresh session trace matches
  golden sha256 `67354120…`.
- **MISMATCH (stale p20 pins):** committed `analysis/parity/p20_full_playthrough.trace.jsonl`
  is pre-p87 (`732` records, 99,102 B, sha256
  `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`, `session_entries=559`,
  `session_trace_hash=f142f4eacaa64e57`, save_profile 5752 B/`7a3a1ba2…`) vs fresh `733`
  records, 99,258 B, sha256 `47417b66…`, `session_entries=560`,
  `session_trace_hash=be9a6e1aeb039f74`, save_profile 4623 B/`7d65aa32…` (root cause: p20
  committed at `48388701` before p87 merge `534cdf28`; diff = extra `level_runtime` tick 2571,
  6 drink events denominator 14→6, save profile size/hash, header/summary counters).
  `p20_trace_tool.py check-golden` fails (golden `8b579471…` vs fresh `47417b66…`; 732 vs 733;
  event 557 vs 558); `p20_agent47_scoring_flow_audit.py` fails 77/79 (`session.entries`
  expected 559 got 560, `session.trace_hash` expected `9b591e95711a7b4e` got
  `be9a6e1aeb039f74`); with `--session-trace-hash be9a6e1aeb039f74` → 78/79, still entries
  mismatch because `P86_SESSION_ENTRIES=559` is hardcoded at
  `tools/parity/p20_agent47_scoring_flow_audit.py:58,262-263`. Running audit on the stale trace
  with stale hash gives 79/79 — must not be reported as current parity.
- **WIRING GAP:** Draw (`BustBoth`) `CS_Battle_Draw` coin path missing (original
  `AddCoinBattleWin` + `HideCoinUI`); overkill scoring unwired (`ctx.overkill_excess` never
  assigned in `src/`, `apply_fam_overkill` has no production caller,
  `BCS_ChobiCondition_FamOverkill` only cleared false at `event_router.cpp:304`);
  `MemoryScriptRunner` does not execute command side effects; low-risk hook gap
  `MemoryProgressService::add_battle_xp` uses default hooks (addressed by agent-22 fix which
  delegates to `rec::add_battle_xp`).

### P03-D — Boundary cases zero/max/ties/skip/replay (owner agent-60)

New artifacts (input-only corpus + independent expectation script, no import of p07 model):

- `analysis/parity/par03_boundary_vectors.json` — 171 vectors, ids `B01_..B171_`; sha256
  `c960b677c6358d666e32e2ea9999e8d999313c67b7762f3b2965c5dde790de14`.
- `tools/parity/par03_boundary_audit.py` — 178 hand-derived checks (171 boundary invariants +
  7 original-semantics defect probes), sha256
  `b498f1e049422a81e21c2a7a71a5435b798e2d67597064248d8e864756e849d7`.
- Command:
  `python tools\parity\par03_boundary_audit.py --harness C:\dgps4-a60\work\cand_par03\build\bin\dg_p16_agent5_scoring_conformance.exe --out reports\evidence\par03\owner\p03d_boundary_audit.json`
- Output: `vectors=171 checks=178 boundary=171/171 pass (0 fail) defect_probes_fixed=0/7 open=7
  verdict=BOUNDARY_PASS_KNOWN_DEFECTS_OPEN`, exit 0. Evidence JSON sha256
  `48068c2d24a9165288f293220aea60c60b1cc710d7bf11ac62954df5ec41f088`; raw harness output
  `reports/evidence/par03/owner/p03d_boundary_actual.jsonl` sha256
  `8cf2019aa32c540588f6c5a419486a2ad2a31e0e43d2fcfae84a1b39130ae106`.

Coverage:
- Level/table/XP boundaries: `get_level_row` 0/-1/20/21/null-rows; `max_player_level`
  null/empty/override 0/5/25; `cumulative_xp_table` null/empty/single-row1/override 1 (Normal
  and Hard); `calc_level_for_xp` 0/29/30 Normal/30 Hard/33 Hard/INT_MAX/-1/null-rows;
  `effective_total_xp` 0/37×1.5/-5×1.5/INT_MAX Normal/INT_MAX×1.5 Hard; preview 0/INT_MAX/
  override 10/rule cap 10; `apply_level_row` row6; `add_battle_xp` 0 early-out with
  run-alcohol 8, negative clamp, negative total persist, exact level 2 + descriptor diff,
  just-below 29, INT_MAX saturation to row 20.
- Coin boundaries: delta 0, 0→50 (no COIN_ZERO), 10-25 clamp 0, INT_MAX+100 with null rule
  saturation early-out, 990+20 rule cap 999, already-flagged one-shot, gain-false suppression,
  set_coin -5/same/5000 cap/INT_MIN.
- Victory/excess/overkill/deck/multiplier: zero reward, null fam, overkill below/at margin,
  status flag 1, margin 5/per 3, negative per-alcohol, negative/null level multiplier, +inf
  multiplier, excess 0/negative/null/positive, margin 0 clamps to 1, excess 0/null status,
  deck empty/negative/pair tie/triple/special count/byte-256/zero-mult/negative-mult,
  multiplier reward 0/negative/1/+inf/negative-1/NaN/huge clamp.
- Signed text and ranks: "0" with space, -1234 grouping, +1234567, INT_MIN; thresholds
  scalar-negative/pct max 0/monotonic/offset max 0/item1 real; rank adjustment null item/this
  absent/offset item/fam skill/owner absent/owner+0x228 absent/soul absent/raw ±; effective
  trick rank thresholds 13/12/37/stored -1/stored 7/null item.
- Result flow: difficulty demo/final Hard/nonfinal/explicit 1/count 1/count 3 level 3;
  challenge check absent/demo/byte 256/flag 2/1; retry hide/override/null/empty; level-up-only
  byte 256/1; set preserve/clear; retry options no-GI/challenge/continue/flag1d4/default;
  growth all-true/widget-only/none/short list; chobi eq/lt/lt-equal/ge; wb coin step
  equal/1/100/negative; tick equal/0→5/5→0; overkill plan missing/exists/fade;
  skip_lookup exact/missing; advance cleared lt/eq/noop; reset; evaluate advance
  exact/below/extra-wins/disabled/approval missing/set/key missing/owned; final level cleared
  true/not-final; challenge rounds exact-fit/over-required/cost too high/cost exact/client/
  not-last-level.
- Defect probes (all 7 open on a520f1f1, expectations from original exe, matching agent-43):
  - M1 `B29` effective_total_xp difficulty 257 × 1.5: expected 55, actual 37.
  - M5 `B32/B37/B40` COIN_ZERO payload value expected 1, actual 0.
  - M6 `B64` deck `is_special=256`: expected `{sum 30, special 0, same 1, bonus 30}`, actual
    `{special 1, bonus 35}`.
  - M2 `B144` apply_level_row row6 `broadcast_flag`: expected 1, actual 0.
  - M3 `B148` add_battle_xp exact level 2 events: expected
    `[["effective_xp_changed",30],["one_shot_flag_broadcast",true],["level_changed",[1,2]]]`,
    actual `[["effective_xp_changed",30],["alcohol_max_changed",[0,16]],["level_changed",[1,2]],["one_shot_flag_broadcast",true]]`.

### P03-E — Independent formula/constant re-derivation from original

#### Owner independent static/data audit (agent-60)

New artifact: `tools/parity/par03_independent_exe_audit.py` (own PE parser/VA→file mapping,
rodata decode, Capstone 5.0.7 instruction anchors, fresh cooked-data parse/recompute; candidate
metadata dicts read as AST data only, no p07 model/validator import), sha256
`5dc44a07c527b24e913c0b720137752340e037e94f86663010ea037b21f40fec`.

Command:
`python tools\parity\par03_independent_exe_audit.py --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe --candidate-root C:\dgps4-a60\work\cand_par03 --data-dir C:\dgps4-a60\work\ge_out\data --out reports\evidence\par03\owner\p03e_independent_exe_audit.json`

Result: **216/216 checks PASS, verdict PASS** (evidence JSON sha256
`f18d5ee48411b0c0cae1a99bf222b25701be96a630b18ca1a0494f790821df4c`):
- exe_identity 5/5 (size, sha256, image base, 8 sections, PE32+).
- rodata 31/31: `0x14695a190` double 2147483647.0; `0x146926430` f32 -0.5;
  `0x146a81350` f32 ≈0.02; `0x146926338` f32 1.0; default modifiers block `0x14874f600`
  80 B = 12 zero dwords + 7×1.0f + 1 zero (each float decoded); signed format `{0}{1}{2}`,
  `+`/`-`/space/empty literals; 96-byte level-param descriptor table `0x14793c9e0`; param keys
  `SYS_05BTN_MNU_020/022/023/021`; 4 UTF-16 fallback labels.
- fresh_data_hash 24/24: 23/23 fresh `work\ge_out\data` JSON files byte-identical to candidate
  `analysis\gameplay\extracted\data`, count 23.
- source_of_truth 10/10: recovered exe sha/size/image_base match fresh exe; 5 declared
  `data_sources_sha256` match fresh extraction; H1 recovered text embeds recomputed Normal and
  Hard cumulative tables.
- cooked_data 93/93: DT rowCount 20, keys 1..20, row1/row20 exact fields, 20 Normal + 20 Hard
  row XP values, monotonic checks, recomputed cumulative Normal
  `[0,30,63,100,141,186,236,290,349,413,482,557,637,723,815,913,1018,1129,1247,1372]` and
  Hard `[0,33,71,115,165,222,286,357,436,523,619,724,838,962,1096,1241,1397,1564,1743,1934]`
  (per-index checks 40), rule `InitialAlcoholMax=14`, `HardModifiers.FamAlcoholMaxMultiplier=1.5`,
  `GameLevelDatas` count 5, `PlayerLevelDataTable` → `/Game/Bacchus/Gameplay/MainGame/DT_PlayerLevelStatus`,
  `DA_SkillItemV2_0001 RankRequiredAlcohol=[1,13,25,37]`.
- candidate_metadata 17/17: model `EXE_DATA_CHECKS` 14/14 ranges match fresh exe, 14 entries;
  `FUNCTION_FINGERPRINTS` 88/88 entry16 bytes match fresh exe, 88 entries.
- instruction_anchor 32/32 (Capstone disassembly at exact VAs):
  `0x144e07f17 movzx ebx, dl`; `0x144e07fc8 movzx ebx, r8b`; `0x144e0a7c4 movzx esi, r8b`;
  `0x144e0abd0 movzx esi, r8b`; `0x144deceb6 cmp byte ptr [rsi + 0x48], 0`;
  `0x144e128c6 mov r8d, 1`; `0x144e12810 mov r8b, 1`; `0x144deb61a movss xmm7, [rcx+0x398]`;
  `0x144deb647 movss xmm6, [rdi+0x3a0]`; call sites `0x144e07f57`, `0x144deb62b`,
  `0x144deb652` all resolve to IAT `0x1468f2910` (`_finite` slot non-zero); plus 18 function
  entry/slot anchors matching helper disassembly.
- defect_anchor 4/4: byte-level confirmation of M1 `movzx` sites, M5 `41 b8 01` at
  `0x144e128c6` + `41 b0 01` at `0x144e12810`, M6 `80 7e 48 00` at `0x144deceb6`; agent-43
  cross-reference recorded.

#### Helper agent-43 independent exe-emulation differential

Source: `reports/helpers/par03-agent-43.md` + `reports/evidence/par03/agent-43/` on
`agent-43/help-par03 @ 1eb287ab`. Method: own PE loader + Capstone + Unicorn 2.1.4 emulation of
unmodified original exe functions vs candidate `p07_scoring_model.py` on 196 cases across 16
function groups; `_finite` hooked through real IAT slot `0x1468f2910`; shipped rodata defaults,
real 20-row level table, broadcast delegate/stat recording. Pinned candidate `a520f1f1`
(`scoring_recovered.cpp` sha256 `e67b7906…`, `p07_scoring_model.py` `cd694395…`,
`scoring_vectors.json` `2bbea42d…`).

**Verdict on a520f1f1: MISMATCH — 166 MATCH / 30 MISMATCH of 196** (results JSON
`par03_agent43_results.json` sha256 `f9aa93e23b73e96e6ed40f5e2725d29a234a84b31f270bbc7cd5c079b65e8acb`,
raw run `par03_run4.txt` `5f00144b…`):

| group | cases | MATCH | MISMATCH | class |
|---|---:|---:|---:|---|
| static | 4 | 4 | 0 | - |
| effective_total_xp (`0x144e07f00`) | 19 | 17 | 2 | M1 |
| effective_total_xp_thunk (`0x144e0ad70`) | 5 | 5 | 0 | - |
| get_difficulty (`0x144e0aad0`) | 8 | 8 | 0 | - |
| calc_level_for_xp (`0x144e07fb0`) | 26 | 25 | 1 | M1 |
| get_cumulative_xp_table (`0x144e0a7b0`) | 6 | 5 | 1 | M1 |
| get_difficulty_preview (`0x144e0abb0`) | 6 | 5 | 1 | M1 |
| apply_level_row (`0x144e05e50`) | 12 | 2 | 10 | M2 |
| add_battle_xp (`0x144e05570`) | 17 | 8 | 9 | M3 |
| apply_coin_gained_multiplier | 16 | 16 | 0 | - |
| get_excess_alcohol | 6 | 6 | 0 | - |
| is_fam_overkill | 9 | 9 | 0 | - |
| calc_victory_coin_reward | 18 | 18 | 0 | - |
| add_coin_helper (`0x144e12820`) | 19 | 16 | 3 | M5 |
| set_coin_wrapper (`0x144e12810`) | 4 | 2 | 2 | M5 |
| calc_drink_deck_bonus | 21 | 20 | 1 | M6 |
| **total** | **196** | **166** | **30** | |

Defect classes (all independently confirmed by owner's Capstone anchors above):

- **M1 — uint8 difficulty truncation (5 rows).** Exe reads only low byte: `GetEffectiveTotalXP
  0x144e07f17 movzx ebx,dl`, `CalcLevelForXP 0x144e07fc8 movzx ebx,r8b`,
  `GetCumulativeXPTable 0x144e0a7c4 movzx esi,r8b`, `GetDifficultyPreview 0x144e0abd0 movzx
  esi,r8b`. Port compares full int. Rows: diff 257 (0x101) total 37 ×1.5 → exe 55, port 37;
  diff -255 (0xFFFFFF01) same → 55 vs 37; calc_level xp30 diff257 → 1 vs 2; cumulative diff257
  → Hard table vs Normal table; preview diff257 total_xp 30 level1 coin50 → exe
  `[1,20,30,50,15,0,0,2,0,0,0,0]` vs port `[2,20,30,50,16,0,0,3,1,0,0,1]`. Note: `GetDifficulty`
  returns `byte[+0x254]`, so only wider callers expose it; the exe signature is 8-bit.
- **M2 — `ApplyLevelRow` state/broadcast model (10 rows; all 12 rows match core row fields).**
  Exe disassembly `0x144e05e9c..0x144e05f48`, `0x144e05765..0x144e05794`, `CalcCachedAlcohol
  0x144e07e80`: if `alcohol_max` changes store `+0x23c` and if `byte[+0x41a]==0` set 1 and
  broadcast `+0xb0` byte 1; if `byte[+0x1ec]==0` compute `CalcCachedAlcohol` (`clamp(sext64(
  s32[+0x240])+sext64(s32[+0x23c])+(progressLookup(0x144e0b870)!=null ?
  sext64(s32[+0x2b0])+sext64(s32[+0x248]) : 0), 0, cap)` where `cap = rule ? s32[rule+0xf8] :
  INT_MAX`, negative cap→0) and if changed store `+0x1e8`, broadcast `+0xa0 {old,new}`; set
  `+0x248/+0x244 = row.LP`, `+0x278 = clamp_signed(row.TrickCount,0,5)`; second `byte[+0x41a]==0`
  check → set 1, broadcast `+0xb0`; set `+0x234=max(0,row.HandLimit)`, `+0x264`, `+0x268`.
  Port has no flag update, no cached-alcohol state/broadcasts; emits synthetic
  `alcohol_max_changed`. Example row6: exe `broadcast_flag 1, cached_1e8 55, broadcasts
  [0xb0 byte 1, 0xa0 {7,55}]`; port `broadcast_flag 0, events [['alcohol_max_changed',[10,20]]]`.
- **M3 — `AddBattleXP` broadcast order (9 level-up rows; all 17 rows match state + effective_xp).**
  Exe: store `+0x250` saturating INT_MAX → `GetEffectiveTotalXP` → broadcast `+0x158 {eff,0}` →
  level-up `GetLevelRow` + `ApplyLevelRow` (may emit `+0xb0`/`+0xa0`) → `+0xc0` LP pair if
  changed → `+0x148` level pair `{old,new}` → trailing `+0xb0` only if `byte[+0x41a]` still 0.
  Port emits one-shot `+0xb0` last plus synthetic alcohol event. Example `xp50_level2`: exe
  `['0x158','0xb0','0x148']` vs port `['0x158','(synthetic alc event)','0x148','0xb0']`;
  `levelup_with_1ec0`: exe `['0x158','0xb0','0xa0','0x148']` cached `+0x1e8=16`, port lacks
  `+0xa0`/cached state. Limitation: `MakeLevelUpParamDiff 0x144e03bf0` stubbed in emulator, so
  `level_up_params` payload parity not compared there.
- **M5 — `COIN_ZERO` save-stat payload (5 rows: 3 add_coin + 2 set_coin).** Exe
  `0x144e128c6: 41 b8 01 00 00 00 mov r8d,1` and wrapper `0x144e12810: 41 b0 01 mov r8b,1`
  emit `COIN_ZERO` save-stat value **1**; port emits **0**. Example old100→0: exe
  `[broadcast 0x40 [100,0], stat COIN_ZERO=1, broadcast 0xb0 byte 1]`. Informational early-out
  return `rax=min(cap,edx)` vs port 0.
- **M6 — `CalcDrinkDeckBonus` `is_special` byte test (1 row).** Exe `0x144deceb6 cmp byte ptr
  [rsi+0x48],0`; port tests full int. `is_special=256`: exe `[30,0,1,30]` (sum, special,
  same, bonus) vs port `[30,1,1,35]`.

Re-check of agent-17 P02-C (files `p02c_recheck_a520f1f1.json` sha256 `9a7316ac…`,
`p02c_fixed_real_finite.json` `ef8df343…`, `delta_vs_agent17.json` `2d99cc7a…`): 5 of 23
committed a17 MISMATCH rows were **harness false positives** — a17's `emu_lib.py` patched
`0x144e07f57` to `mov eax,2; nop`, but real bytes `ff 15 b3 a9 ae 01` are
`call qword ptr [rip+0x1aea9b3]` → IAT `0x1468f2910` = `api-ms-win-crt-math-l1-1-0.dll!_finite`
(PE import table). Real `_finite(+inf)=0` selects fallback 1.0f at `0x146926338` (`00 00 80 3f`);
port `f32_finite_nonneg_or_one` was already right on a520f1f1. Fixed harness drops a17 from
105/23/1 to **110 MATCH / 17 MISMATCH / 1 other**; remaining 17 are genuine (M1 4, M2 5, M3 8)
and are expanded by agent-43's probe to the 30 rows above. Reference fix
`reports/evidence/par03/agent-43/patch_a17_fixed.py`.

Corpus audit (`corpus_audit.json` sha256 `be76b631…`): `p07_validate --exe` passes, but
`scoring_vectors.json` was generated from the model and **bakes the port bugs as expected
values** (3 `COIN_ZERO` value-0 rows, 11 `add_battle_xp` one-shot-after-level rows, 12
synthetic `alcohol_max_changed` rows, 5 `apply_level_row` flag-0 rows missing `+0x41a`/`+0xb0`)
and gaps hide M1 (difficulty only {0,1,7,9}) and M6 (`is_special` only 0/1/2). So p07/P03-A
PASS is self-consistency, not original parity.

`fix03` status (`origin/agent-37/fix03 @ fa616d3c`, adapted 197-case differential
`par03_agent43_results_fix03b.json` sha256 `3e3ab49b…`, `par03_fix03b_run.txt` `b541ea18…`):
**186 MATCH / 11 MISMATCH**. Fixes M1, M2 and the M3 order, but:
- introduces a **new `+inf` XPMultiplier regression** (5 rows): fix03 still patches
  `0x144e07f57` to `mov eax,2; nop` in `reports/evidence/fix03/emu_lib.py:53`, misreads the
  `_finite` gate as `comiss >= 0`, changed `_f32_finite_nonneg_or_one` to
  `_f32_keep_nonneg_or_one`, and bakes wrong expectations `2147483647` into vectors
  `H3_U03_029..031` (real exe: 37/0/0);
- leaves **M5 (5 rows)** and **M6 (1 row)** unfixed.

### Stale evidence, blocked items, missing helper deliverables

- Stale pins flagged on candidate: `reports/tasks/p86.md` trace/entry counts vs fresh 560 /
  `be9a6e1aeb039f74` / sha256 `67354120…`; p20 trace/golden/audit pins (`732/f142f4eacaa64e57/
  8b579471…` vs fresh `733/be9a6e1aeb039f74/47417b66…`; audit `P86_SESSION_ENTRIES=559`,
  `P86_SESSION_TRACE_HASH=9b591e95711a7b4e`); `tools/parity/p20_agent47_scoring_flow_audit.py`
  CLI help suggests stale `f142f4eacaa64e57`.
- Stale Python test: `test_p16_agent52_generated_data_literals.py` expects 6 `.inc` files,
  actual 7 (3 failures, 17 pass).
- Blocked / console-PENDING: no PS4 console/PKG run and no live-original runtime capture;
  Blueprint/EventScript VM runtime semantics, double-award question, retry option bytes remain
  BLOCKED (`B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`, `B_BUST_BRANCH`, `B_RETRY_OPTION_BYTES`).
- Missing helper reports: board shows agent-57, agent-20, agent-42 as active helpers on par03,
  but `git fetch origin agent-57/help-par03 agent-20/help-par03` fails (`couldn't find remote
  ref agent-57/help-par03`) and `origin/helpers/par03/agent-{57,20,42}` contain only FLEET claim
  commits (no report/push). They are not counted as evidence here. Delivered helper reports
  consolidated: agent-1, agent-8, agent-15, agent-22, agent-43, agent-48.

### Fix queue (routed, not applied on owner report branch)

1. `fix03` owner agent-37 + integrator (blocking fix03 merge): restore real `_finite` semantics
   (`isfinite(f32) && f32 >= 0` keeps multiplier, else 1.0f; remove `+inf` keep); correct vectors
   `H3_U03_029..031` back to 37/0/0 and rules non-finite decoding/tests; fix M5 COIN_ZERO=1 in
   model + `scoring_recovered.cpp` + 3 `H10_U14_*` vectors; fix M6 `is_special & 0xFF != 0` +
   add `is_special=256` vector; use real `_finite` stub on IAT `0x1468f2910` in fix03 emu and
   add `+inf`/`NaN`/`-inf` cases. Re-run adapted 197-case differential (target 0 mismatches).
2. Integrator: merge agent-22 fix `be83b8a3` (`MemoryProgressService::add_battle_xp`).
3. Session owner: implement P03-B findings F1–F8 (draw coin+HideCoinUI, BustBartender order/script
   execution, T23 async gating, T24/T25 coin-flip/lose args, GameOver lifecycle, endings,
   retry-options bytes, `MemoryScriptRunner` command execution).
4. P03-C: wire `ctx.overkill_excess`/`apply_fam_overkill`; refresh p20 trace/golden/audit pins
   (`session_entries=560`, hash `be9a6e1aeb039f74`, seed12345 `59fceb22cffdb6e5`).
5. Tests/docs: fix `test_p16_agent52_generated_data_literals.py` expected count (7), refresh
   stale p86 report pins.
6. Console: PS4/PKG verification and live-original capture remain PENDING; no hardware PASS is
   claimed.

## Changes

Owner branch `agent-60/par03` adds verification artifacts only (no production source changes;
fixes routed above):
- `analysis/parity/par03_boundary_vectors.json` (171 input-only boundary vectors; sha256
  `c960b677c6358d666e32e2ea9999e8d999313c67b7762f3b2965c5dde790de14`).
- `tools/parity/par03_boundary_audit.py` (independent expectations engine; checks 171 boundary
  + 7 defect probes against harness JSONL; sha256
  `b498f1e049422a81e21c2a7a71a5435b798e2d67597064248d8e864756e849d7`).
- `tools/parity/par03_independent_exe_audit.py` (standalone PE/rodata/Capstone/data
  re-derivation audit; sha256 `5dc44a07c527b24e913c0b720137752340e037e94f86663010ea037b21f40fec`).
- `reports/evidence/par03/owner/p03d_boundary_audit.json` (`48068c2d…`),
  `p03d_boundary_actual.jsonl` (`8cf2019a…`), `p03e_independent_exe_audit.json` (`f18d5ee4…`),
  `p07_validate_a520f1f1.txt` (`b1465a75…`), `ctest_a520f1f1_tail.txt` (`64f1a5f5…`).
- `reports/tasks/par03.md` (this consolidated report).

Helper branches referenced (not merged by owner): `agent-1/help-par03`, `agent-15/help-par03`,
`agent-48/help-par03`, `agent-22/help-par03 @ b7f36371` (fix `be83b8a3`), `agent-8/help-par03`,
`agent-43/help-par03 @ 1eb287ab` (evidence bundle `reports/evidence/par03/agent-43/`).

## Verification

Commands actually run by owner on 2027-01-01 (cwd `C:\dgps4-a60`; candidate worktree
`work\cand_par03` at `a520f1f1`):

```text
python bin\ps4-fetch.py ensure
  -> original exe 151,393,064 B sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082
cd work\cand_par03 && ninja -C build            -> no work to do (119 exes built)
ctest --test-dir build -C Release --output-on-failure -j 8
  -> 100% tests passed, 0 tests failed out of 198 (28.56 s)
python tools\gameplay\p07_validate.py --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe
  -> [data] hashes 5/5 PASS; [vectors] 414/414 PASS units=30; [dossier] items 30/30
     resolved=18 partial=12 blocked=0 referenced_vectors=414 PASS; [constants] 111/111 PASS;
     [exe] sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS; OVERALL PASS
build\bin\dg_p16_agent5_scoring_conformance.exe --vectors analysis\gameplay\scoring_vectors.json --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json
  -> exit 0, 486 JSONL records, sha256 696b9628C51E9EFB… (work\p03_owner_conf_out.jsonl)
build\bin\dg_gameplay_session_trace.exe full_round
  -> exit 0, 33,305 B, sha256 67354120b0b0a0e008dce64db2f0f6f3255f35c808c21044056040e29b3da3f2,
     hash=be9a6e1aeb039f74 == committed analysis\gameplay\r15_full_round_trace.txt
python tools\parity\par03_boundary_audit.py --harness C:\dgps4-a60\work\cand_par03\build\bin\dg_p16_agent5_scoring_conformance.exe --out reports\evidence\par03\owner\p03d_boundary_audit.json
  -> vectors=171 checks=178 boundary=171/171 pass (0 fail) defect_probes_fixed=0/7 open=7
     verdict=BOUNDARY_PASS_KNOWN_DEFECTS_OPEN (exit 0)
python tools\parity\par03_independent_exe_audit.py --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe --candidate-root C:\dgps4-a60\work\cand_par03 --data-dir C:\dgps4-a60\work\ge_out\data --out reports\evidence\par03\owner\p03e_independent_exe_audit.json
  -> checks=216 passed=216 failed=0 verdict=PASS (exit 0)
```

Independent helper verification (full commands in each helper report on its branch):
- agent-1: `verify_par03_a1_independent.py`, `compare_harness_raw.py`, `audit_vector_coverage.py`,
  `p16_agent47_scoring_exe_probe.py --emulate`, `p16_agent45_signed_number_exe_probe.py --emulate
  --require-unicorn`; 78/78 independent recompute, 486/486 harness, probes PASS.
- agent-15: `p07_validate.py --exe`, `--emit-vectors` (identical sha256
  `2bbea42d…`), `p16_agent5_scoring_conformance.py --audit-corpus/--self-reference`, 8 C++
  binaries, pytest suites (3 failures in `test_p16_agent52_generated_data_literals.py` only).
- agent-48: `reports/evidence/par03/agent-48/p03b_compare.py` machine-checked 42/42 transition
  table, trace `be9a6e1aeb039f74`, probe `p03b_session_probe_output.txt`, 8 findings in
  `p03b_evidence_summary.json`.
- agent-22: baseline vs fixed `MemoryProgressService` probe (`probe_baseline.txt` /
  `probe_fixed.txt`), 14-subcase test; branch `agent-22/help-par03 @ b7f36371`, fix `be83b8a3`.
- agent-8: fresh r15/playthrough traces, p20 `check-golden` / audit failures reproduced
  (77/79 and 78/79 with override), stale pin grep.
- agent-43: `par03_probe43.py` → `SUMMARY {'MATCH': 166, 'MISMATCH': 30} total 196`
  (`par03_run4.txt` sha256 `5f00144b…`), fixed `_finite` recheck 110/17/1, corpus audit, fix03
  adapted probe 186/11 (`par03_fix03b_run.txt` `b541ea18…`).

## Handoff / Next steps

1. **fix03 owner agent-37 + integrator:** apply fix-queue item 1 (restore real `_finite` gate,
   remove `+inf` regression and wrong `H3_U03_029..031` vectors, fix M5 COIN_ZERO=1 and M6
   `is_special` byte in model + `scoring_recovered.cpp`, repair fix03 emu `_finite` hook, add
   inf/NaN/-inf cases); re-run adapted 197-case differential and `p07_validate --exe`; then
   merge fix03 into the p95 candidate chain.
2. **Integrator:** merge `agent-22/help-par03` fix `be83b8a3` for session `add_battle_xp`,
   leaving the noted LP default/current_game_level residuals to the session owner.
3. **Session owner:** close P03-B F1–F8 and P03-C wiring gaps (draw `AddCoinBattleWin` +
   `HideCoinUI`, overkill wiring, script-command side effects/args, GameOver lifecycle,
   endings/T29, retry-options bytes).
4. **Parity/test hygiene:** refresh p20 trace/golden/audit pins and stale `reports/tasks/p86.md`
   pins; fix `test_p16_agent52_generated_data_literals.py` 6→7 `.inc` expectation.
5. **Re-run after fixes:** `tools/parity/par03_boundary_audit.py` (expect defect probes flip to
   fixed), `tools/parity/par03_independent_exe_audit.py`, agent-43's adapted differential,
   `p07_validate --exe`, `ctest`, fresh `dg_gameplay_session_trace full_round` and
   `dg_playthrough`; then update this report's verdicts with the new candidate commit.
6. **Console:** PS4 hardware/PKG verification and live-original capture remain PENDING; do not
   mark runtime/console parity PASS without console evidence.

## Addendum (2027-01-01) - fix12 merged superset candidate (helper agent-10)

Everything above records the owner's original verdicts on `a520f1f1` / `fa616d3c`.
This addendum records a fresh re-run of the par03 verification matrix on the merged fix12
superset tree delivered on helper branch `agent-10/help-fix12` (base commit `25d5d218`,
merging `agent-57/help-fix12` R3 (a57+a13+a60+a18), `agent-20`, `agent-36`, `agent-5`,
`agent-49`, `agent-46`, `agent-40`, `agent-23`, `agent-17`, `agent-48`, `agent-15`).
All results are host/static evidence (original exe bytes/pseudocode + cooked data + host
binaries); no PS4 console or live-original runtime capture exists.

| Row | Verdict on merged superset `agent-10/help-fix12` (host/static) |
|---|---|
| P03-A | **PASS (host/static)**: `p07_validate.py --exe` OVERALL PASS - data hashes 5/5, vectors **476/476** (units=30), dossier 30/30 (resolved=18 partial=12 blocked=0), constants 111/111, exe sha256/size + image_base + fingerprints 88/88 + data_checks 14/14. |
| P03-B | **FIXED (host/static) for F1-F8; runtime multiplicity BLOCKED**: all eight findings now have production code plus tests/trace rows (details below). The original-vs-port double-award multiplicity and retry-option extra bytes still require a live-original runtime capture (`B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`, `B_BUST_BRANCH`, `B_RETRY_OPTION_BYTES`). |
| P03-C | **PASS (host/static)**: overkill bridge wired (6 `overkill` rows), LP residual reset `lp=0` (not 3), result UI decoded effects present; fresh r15 `full_round` = **597 entries / 153 ticks / hash `a6ce4727d645f155`** (seed 12345: 597 / 153 / `581e1b878bc2cfbb`), CLI fresh bytes byte-identical to committed `analysis/gameplay/r15_full_round_trace.txt` (37,533 B LF, sha256 `c009aa85752418c7c8854ecd2d9c2d5b400b57ae0952af46edef0dcdd255f606`); fresh `dg_playthrough` = **769 records / 767 body / 106,311 B / sha256 `f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12`** (run1 == run2), `final_tick 2795`, `final_screen load`; p20 golden `analysis/parity/p20_trace_golden.json` sha256 `734a32b10917646555c58264f38dff470428b826bfcc93d9fa1b2fc94f206437`; p20 agent-47 audit **79/79 PASS**; agent-31 acceptance check pass; agent-35 acceptance audit verdict **PASS** (8 low/medium informational gaps); agent-9 host integration **10/10 PASS**; agent-21 reference flow **63/63 checks**, 817 records, deterministic, trace sha256 `f0c5b60007553506c10d9625bdb341284e18518f20c3feade9fabca0cb0fdcb5`. |
| P03-D | **PASS (host/static)**: `par03_boundary_audit.py` on the superset harness -> vectors=171 checks=178 boundary **171/171 pass**, **defect_probes_fixed=7/7** (M1 1/1, M2 1/1, M3 1/1, M5 3/3, M6 1/1), open=0, verdict `BOUNDARY_PASS`. |
| P03-E | **PASS (host/static)**: `par03_independent_exe_audit.py` -> **216/216 checks PASS** (17 candidate metadata, 93 cooked data, 4 defect anchor, 5 exe identity, 24 fresh data hash, 32 instruction anchor, 31 rodata, 10 source of truth); adapted agent-43 197-case exe differential -> **197/197 MATCH, 0 MISMATCH** (the 5 `return_value_mismatches` are the informational void-return RAX notes already documented by fix03, status MATCH). `fix03` `_finite` gate / M5 / M6 state is carried in `scoring_recovered.*` on this tree. |

F1-F8 status on the superset tree (original par03 numbering, evidence in
`reports/evidence/fix12/agent-10/` and the merged helper reports):

1. **F1 BustBoth/T27 `CS_Battle_Draw`** - FIXED: `BustBothState` runs the decoded
   `CS_Battle_Draw` coin flow (`plan_battle_coin_flow` + `apply_battle_result_script_commands`,
   `AddCoinBattleWin` / `HideCoinUI` / restart) before `RestartMainGame -> Start`; covered by
   `tests/gameplay/test_main_game_session_results.cpp` (lines 482, 2086-2122).
2. **F2 BustBartender/T26 order + result semantics** - FIXED (host/static): a50/a20 polarity
   `MarkFamWon=true -> CS_EVENT_010_00`, `false -> CS_Battle_Win`; a46/a30 T26 order and
   `HideCoinUI` now calls the `WB_MainGame.OutCoinUI` widget function (not a widget hide);
   a17 probe confirms single-award static (`single_award=CONFIRMED_STATIC`,
   `polarity=CONFIRMED`, evidence `fix12_agent17_f2_award_reach.json`). Double-award runtime
   multiplicity remains BLOCKED.
3. **F3 BustPlayer/T23 async gating** - FIXED: `CS_EVENT_020_00` completion is awaited
   (`OnCompleted`/`OnFailed`/`WaitNext`/`K2_EndAbility`) before GameOver, adding the async
   rows and WaitDelay ticks (two-seed trace 597/153).
4. **F4 BustPlayer T24/T25 args + async coin flip** - FIXED: coin flip is async
   (`WaitDelay(2.0)` = 120 ticks, tick 26 -> 147), `CS_Battle_Lose` receives
   `RemainLife=GetLP()` and other args through the decoded bridge; `restart_glass` and
   `K2_EndAbility` rows appear in the trace.
5. **F5 GameOver lifecycle** - FIXED: `WB_GameOver` / growth / status rows are gated on
   `RunScriptAsync(CS_Battle_GameOver)` completion; 13 lifecycle rows (create, skip button,
   gauge init/update, status-up item, xp, finish_update, choice UI) present in the p20 trace.
6. **F6 retry-options** - FIXED for the traced/default path: `retry_open_level_options`
   returns `From=NewGame?` (a22 policy + test), final trace line
   `597|153|transition|GameOver|to=LV_Sandbox_MainGame G10 options=From=NewGame?`; untraced
   extra branch bytes remain PARTIAL/BLOCKED (`B_RETRY_OPTION_BYTES`).
7. **F7 endings / T29 / legacy hook duplicates** - FIXED: a60 F7 `Ending_01` path and legacy
   GameOver hook de-duplication merged; parity harness rows and session tests pass.
8. **F8 `MemoryScriptRunner` command execution** - FIXED: a49 R2-3 decoded EventScript event
   bridge + a20 review: decoded commands execute with arguments (`script_executions=56`,
   `script_commands_executed=974`, `script_faults=0`, `script_events_routed=333`,
   `script_events_unrouted=0`; 16 distinct EventScripts dispatched).

`MemoryProgressService::add_battle_xp` (agent-22 `be83b8a3`) is functionally equivalent to
what is already in this tree's `src/gameplay/main_game_session.cpp:403` (recovered
`rec::add_battle_xp` semantics), verified by the 197/197 exe differential and 476/476 p07
vectors; no separate cherry-pick was required.

Re-run evidence (helper agent-10, branch `agent-10/help-fix12`, 2027-01-01):
- `cmake --build work\build_repo -j 4` rc=0; `ctest --test-dir work\build_repo --output-on-failure -j 4`
  -> **100% tests passed, 0 tests failed out of 201** (`reports/evidence/fix12/agent-10/ctest_final_201.txt`).
- `python tools\gameplay\p07_validate.py --exe` -> OVERALL PASS (`p07_validate_exe.txt`).
- `python tools\parity\par03_boundary_audit.py --harness work\build_repo\bin\dg_p16_agent5_scoring_conformance.exe ...`
  -> `BOUNDARY_PASS`, defect 7/7 fixed (`par03_boundary_audit.{json,txt}`).
- `python tools\parity\par03_independent_exe_audit.py --exe <original> --candidate-root repo ...`
  -> checks=216 passed=216 failed=0 verdict=PASS (`par03_independent_exe_audit.{json,txt}`).
- `python -X utf8 reports\evidence\fix03\par03_probe43_fix03b.py` -> `MATCH 197`, 0 mismatch
  (`adapted_probe_results_197.json`, `agent43_adapted_probe_stdout.txt`).
- `python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl`
  -> 79/79 checks PASS.
- `python tools\parity\fix12_condition_default_probe.py --exe <original>` -> 11/11 offline,
  7/7 exe PASS (`fix12_condition_default_probe.json`).
- `python tools\parity\fix12_script_command_spec.py --exe <original>` -> 81/81 script,
  7/7 exe PASS (`fix12_script_command_spec.json`).
- `python tools\parity\fix12_agent57_event_id_audit.py` -> 7/7 PASS
  (`fix12_agent57_event_id_audit.json`); `fix12_agent36_p16_corpus_anchors.py --exe <original>`
  -> pass (`fix12_agent36_p16_corpus_anchors.json`); `fix12_agent17_f2_award_reach.py` ->
  CONFIRMED_STATIC (`fix12_agent17_f2_award_reach.json`).
- `python -X utf8 -m unittest discover -s tests/parity -p "test_fix12*.py"` -> 78 tests OK
  (`fix12_python_tests.txt`); `test_p20*.py` -> 150 tests OK (1 skipped);
  `run_reference_flow.py` -> 63/63 checks, deterministic trace `f0c5b600...`.

Console-PENDING / BLOCKED: PS4 hardware/PKG execution and a live-original runtime capture
remain unavailable; runtime Blueprint/VM semantics, double-award multiplicity and untraced
retry-option bytes stay BLOCKED (not PASS).
