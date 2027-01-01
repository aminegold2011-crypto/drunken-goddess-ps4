# par03-agent-22 — P03-B fix-as-found: session `MemoryProgressService::add_battle_xp` vs original `AddBattleXP 0x144e05570`

## Summary

- **Row**: par03 helper, P03-B (result/session transitions) concrete **fix-as-found** slice: the session-layer progress mirror `MemoryProgressService::add_battle_xp` versus the ORIGINAL shipping exe `BCS_PlayerProgressSubsystem::AddBattleXP` at `0x144e05570`. Non-overlapping with agent-48's full P03-B transition audit, agent-43/agent-57's P03-E emulation/formula differential, agent-8's P03-C hook/freshness audit and owner agent-60's P03-D boundary pass.
- **Candidate pin**: `origin/agent-2/p95` @ `a520f1f1` (same `src/gameplay`, `analysis/gameplay`, `tools/gameplay`, `tests/gameplay` as `2c594d42` per owner note; independently confirmed `git diff 2c594d42..a520f1f1 -- src/gameplay tests/gameplay analysis/gameplay` is empty).
- **Verdict**: **MISMATCH confirmed → FIXED** on branch `agent-22/help-par03`, fix commit `be83b8a3b18e98bee1709951229f46a75081a735` (based on candidate `a520f1f1`, plus this report commit). Host-verified only; PS4 console/PKG not tested in this row.
- **Defect (before fix)**: `MemoryProgressService::add_battle_xp(int amount)` in `src/gameplay/main_game_session.cpp` only did `total_xp += amount; player_level = player_level_for_total_xp(difficulty, total_xp); return total_xp;`. It did not implement the recovered original semantics:
  1. `RunAlcoholConsumed` (`+0x258`) is read and **always zeroed**, even on early-out/negative amount.
  2. Negative amount clamps to `0`; `amount <= 0` (or level DataTable null) early-outs with **no XP/level/LP recompute**, keeping the stored level.
  3. Raw `total_xp` add is **saturating at INT_MAX** (`min(0x7fffffff, int64(total)+amount)`, no lower clamp: negative totals persist). Host had signed-int overflow UB (baseline probe wrapped `INT_MAX-10 + 100` to `-2147483559`).
  4. Effective XP (`GetEffectiveTotalXP 0x144e0ad70`), internal `GetDifficulty 0x144e0aad0`, `CalcLevelForXP 0x144e07fb0`; stored level only raised (`new_level > old_level`), never lowered.
  5. On level-up: `ApplyLevelRow(new_row)` (`0x144e05e50`) sets MaxLP/current LP from the recovered `DT_PlayerLevelStatus` LP column, then LP carry `new_lp = max(0, min(new_max_lp, old_lp + max(0, new_max_lp - old_max_lp)))`; `MakeLevelUpParamDiff(old_row,new_row)` (`0x144e03bf0`) produces the level-up params.
  6. Host never surfaced level-up params, LP carry or the recovered event list.
- **Fix**: `add_battle_xp` now delegates to the recovered model `rec::add_battle_xp` (same code covered by the 414-vector corpus; 20 `add_battle_xp` runner vectors `H3_U03_009..028`), seeded from the `ProgressSnapshot` state and writing back `total_xp`, `player_level`, `lp`, **new** `max_lp`, `run_alcohol_consumed`; the `rec::BattleXpResult` (incl. `level_up_params`) is stored in `last_battle_xp_`. Added `max_lp` to `ProgressSnapshot` (default 3, matching host `lp=initial_lp=3`) and reset paths; comment-only stale VA fix in `scoring.cpp`.

## Findings

### 1. Original evidence (own PE mapping + Capstone disassembly)

Original exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, size `151,393,064`, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`.

Independently disassembled with `work\par03\disasm_probe.py` (own PE section/VA→file mapping, Capstone 5.0.7); full listing in `reports/evidence/par03/agent22/addbattlexp_disasm.txt`:

| Address | Instruction(s) | Meaning |
| --- | --- | --- |
| `0x144e0557a` / `0x144e05585` | `mov eax,[rcx+0x258]` / `mov dword ptr [rcx+0x258], ebp(0)` | always read + zero `RunAlcoholConsumed` before any branch |
| `0x144e05582`, `0x144e05591` | `test r8d,r8d` / `cmovs r8d, ebp` | negative `amount` clamps to 0 |
| `0x144e05595`, `0x144e0559e..a5` | `jle 0x144e057c7`; `cmp qword ptr [rcx+0x2d8], rbp` / `je 0x144e057c7` | early-out on `amount<=0` or null level DataTable |
| `0x144e057c7..0x144e05808` | early-out path | one-shot `+0x41a` flag / `+0xb0` broadcast only if saved run-alcohol (`eax`) != 0 and flag==0; returns empty param list |
| `0x144e055ab..0x144e055d3` | `movsxd rdx,[rcx+0x250]`; `add rdx, rax`; `mov eax,0x7fffffff`; `cmp rdx,rax`; `cmovl eax,edx`; `mov [rcx+0x250],eax` | `total_xp = min(INT_MAX, int64(total)+amount)`, no lower clamp |
| `0x144e055d9..f6` | `call 0x144e0ad70`; broadcast `[rdi+0x158]` | `eff = GetEffectiveTotalXP(...)` |
| `0x144e055fe`, `0x144e0560c`, `0x144e05622` | `call 0x144e0aad0`; `call 0x144e07fb0`; `cmp eax,edx` / `jle 0x144e05765` | internal `GetDifficulty`, `CalcLevelForXP`, only act when `new_level > old_level [rdi+0x24c]` |
| `0x144e05632`, `0x144e05652` | `call 0x144e0b130` (old row → `rbp`, new row → `r14`) | `GetLevelRow` lookups |
| `0x144e05663..0x144e056a7` | save `old_lp=[rdi+0x244]`, `old_max_lp=[rdi+0x248]`; `call 0x144e05e50` (ApplyLevelRow); `sub eax,ebx`; `cmovs eax,r13d(0)`; `add eax,r8d`; `cmp eax,edx`; `cmovl edx,eax`; `test edx,edx`; `cmovg eax,edx`; `mov [rdi+0x244],eax` | LP carry `gain=max(0,new_max-old_max)`, `lp=max(0,min(new_max,old_lp+gain))`; `+0xc0` pair broadcast when changed (`0x144e056ad..d0`) |
| later path | `MakeLevelUpParamDiff` `0x144e03bf0`, `+0x148` level event, one-shot `+0x41a`/`+0xb0` | level-up params / events |

This matches the recovered model `rec::add_battle_xp` (`src/gameplay/scoring_recovered.cpp:800-865`), `docs/gameplay/scoring_recovered.md` H3 and the recovered vectors `H3_U03_001..028` (8 `effective_total_xp` + 20 `add_battle_xp`; dump in `reports/evidence/par03/agent22/h3_vectors.txt`). The recovered model was already vector-verified; the mismatch was solely that the **session-layer** `MemoryProgressService` did not use it.

### 2. Baseline vs fixed probe (pristine candidate vs fixed tree)

`work\par03\probe_progress_xp.cpp` uses only the pre-existing public API (`ProgressSnapshot`, `MemoryProgressService`) for the baseline build (candidate sources at `a520f1f1` via `work\p95\wt_clean\src` + candidate libs) and the fixed tree for the after build; build/run script `build_probe.py` (`--baseline --fixed`), evidence `probe_baseline.txt` / `probe_fixed.txt`.

| Case (input) | Expected (original) | Baseline `a520f1f1` | Fixed |
| --- | --- | --- | --- |
| `case_zero`: total 10, level 5, run_alcohol 8, amount 0 | total 10, level 5, run 0 | `ret=10 total=10 level=1 run=8` (level recomputed/lowered, run not zeroed) | `ret=10 total=10 level=5 run=0 lp=2` |
| `case_negative`: total 30, level 2, run 5, amount -50 | total 30, level 2, run 0 | `ret=-20 total=-20 level=1 run=5` (subtracted XP, lowered level) | `ret=30 total=30 level=2 run=0` |
| `case_intmax`: total `INT_MAX-10`, level 20, run 2, amount 100 | total `2147483647`, level 20, run 0 | `ret=-2147483559 total=-2147483559 level=1 run=2` (signed overflow) | `ret=2147483647 total=2147483647 level=20 run=0` |
| `case_levelup`: total 62, level 2, lp 0, max_lp 0, amount 1 | total 63, level 3, lp 1, max_lp 1 | `ret=63 total=63 level=3 lp=0` (no row apply / LP carry) | `ret=63 total=63 level=3 lp=1` |

(`case_levelup` fixed build calls `set_max_lp(0)` to mirror original level-2 state where MaxLP comes from row 2 LP=0; see residual 1.)

### 3. Existing behavior preserved

- `r15_game_over_growth_and_navigation` (GameOver with `run_alcohol=10`, xp 0→10, level 1→1) and the full-round scenario golden (`r15_full_round_scenario_golden`, trace hash `be9a6e1aeb039f74`, 560 entries / 32 ticks) pass unchanged: the early-out path now zeroes `run_alcohol` (it was 0 in the golden scenario) and keeps stored level instead of recomputing it.
- `GameOverState::on_enter` (`src/gameplay/main_game_session.cpp:1944-1951`) still calls `add_battle_xp(growth.battle_xp.xp_granted)` and records `"add_battle_xp" "xp=<granted> total_xp=<new_total> level=<player_level>"` in the same format; playthrough trace parsing unaffected.

### 4. Residual / OPEN items (truthful scope limits)

1. **Host default LP/MaxLP divergence (OPEN, pre-existing)**: original fresh subsystem LP=MaxLP=row 1 LP=0 (H5, agent-10); host `ProgressSnapshot` defaults `lp = initial_lp = max_lp = 3`, and many r15 session tests rely on LP=3. Not changed here. `add_battle_xp` now treats snapshot `lp`/`max_lp` as authoritative stored state, so a level-up from a default-constructed snapshot (`lp=max_lp=3`) to row 2 (LP=0) yields `lp=0, max_lp=0`. Callers seeding game state must keep `lp`/`max_lp` consistent with the level row for exact original behavior.
2. **`current_game_level` not in `ProgressSnapshot` (OPEN)**: `add_battle_xp` passes `state.current_game_level = 1`, so the H6 final-level Hard force inside `GetDifficulty 0x144e0aad0` (when current game level is the last, `Rule::game_level_count()==5`) is not modelled in the session layer — same simplification already present in `scoring::apply_battle_xp` (`src/gameplay/scoring.cpp:1190`). Needs a snapshot/interface field; belongs with P03-B/fix03 scope.
3. **ProgressService interface limits (OPEN/low)**: the one-shot `+0x41a`/`+0xb0` broadcast, `+0xc0`/`+0x148`/`+0x158` events and SaveData writer are not exposed by `ProgressService`; the recovered result and event list of the last call are available via `MemoryProgressService::last_battle_xp()` for tests/callers. `async_save_data` stays a counter.
4. **Agent-8 P03-C low finding "`MemoryProgressService::add_battle_xp` uses default hooks"**: native `AddBattleXP 0x144e05570` itself takes no hooks and ignores any call-site difficulty argument (it calls internal `GetDifficulty`); the fixed implementation uses the recovered default rule/rows and the stored snapshot difficulty. Test hooks remain in `scoring::apply_battle_xp` / `simulate_growth_transition`; if a hook overrides the granted XP, the session layer applies recovered `AddBattleXP` to the granted amount.
5. **Other P03-B findings (not this slice, remain OPEN for owner / agent-48)**:
   - `BustBoth` draw path has no `evaluate_victory_coin_reward` / `add_coin` call in `BustBothState` (original `CS_Battle_Draw` exec `[26,30]` includes `AddCoinBattleWin` + `HideCoinUI`); only `plan_battle_coin_flow` tests exercise it.
   - `ctx.overkill_excess` is never assigned in `src`, and `apply_fam_overkill` has no production caller, so `BCS_ChobiCondition_FamOverkill` stays false.
   - Stale p20 pins on candidate: p20 trace `732/f142f4...` vs fresh `733/be9a6e1aeb039f74/47417b66...`; `p20_agent47_scoring_flow_audit.py` hardcodes `559/9b591e95`.
6. **Stale comment VA**: `src/gameplay/scoring.cpp:1177` cited `AddBattleXP (0x144e047b0)`; corrected to `0x144e05570` (comment-only, no code behavior change).

## Changes

- `src/gameplay/main_game_session.h`
  - `ProgressSnapshot::max_lp` (default 3, documented `BCS_PlayerProgressSubsystem MaxLP +0x248`).
  - `MemoryProgressService::max_lp()` / `set_max_lp()`; `last_battle_xp()` returning `const scoring::recovered::BattleXpResult&`; private `last_battle_xp_`.
- `src/gameplay/main_game_session.cpp`
  - `MemoryProgressService::add_battle_xp`: builds `rec::PlayerState` from `ProgressSnapshot` (`total_xp`, `level=player_level`, `lp`, `max_lp`, `difficulty Hard→1 / Normal→0`, `current_game_level=1`, `run_alcohol_consumed`), calls `rec::add_battle_xp(state, amount, &rec::default_level_rows(), &default Rule)`, writes back `total_xp`, `player_level`, `lp`, `max_lp`, `run_alcohol_consumed`, stores `last_battle_xp_`, returns `total_xp`.
  - `reset_progress_for_new_game` / `start_new_game_with_difficulty`: also reset `max_lp = initial_lp` alongside `lp`.
- `src/gameplay/scoring.cpp`: comment-only VA correction (`0x144e047b0` → `0x144e05570`).
- `tests/gameplay/test_main_game_session_results.cpp`: new `DG_TEST(r15_progress_add_battle_xp_recovered_semantics)` with 14 subcases:
  1. amount 0 early-out: stored level 5 not recomputed/lowered, run_alcohol 8→0, LP/MaxLP unchanged, result `leveled_up=false`, `has_effective_xp=false`;
  2. negative amount `-50`: clamp to 0, no XP subtraction/level downgrade, run_alcohol zeroed;
  3. +29 below threshold: total 29, level 1, effective 29, `has_effective_xp=true`;
  4. +30 → level 2: row 2 apply (LP 0), `level_up_params` = [AlcoholMax 15→16, HandLimit 2→3] (vector H3_U03_014);
  5. 62+1 → level 3: row 3 LP=1 raises MaxLP 0→1, LP carry 0→1;
  6. LP carry cap: old lp=2, old MaxLP=2, new MaxLP=1 → gain 0, lp=min(1,2)=1;
  7. multi-level jump 0+100 → level 4 (row 4 LP=1, MaxLP 1, lp 1);
  8. stored level 5 + 5 XP (total 0): not downgraded, no level-up;
  9. INT_MAX clamp same numbers as H3_U03_024: total `INT_MAX-7` + 100 → `2147483647`, level 20, row 20 LP=3 → MaxLP 3, LP 3, run 0;
  10. Hard difficulty column: total 30 +2 → 32 stays level 1; +1 → 33 level 2 (H3_U03_018/019);
  11. negative stored total: -5 + 3 → -2, effective 0, level 1 (H3_U03_025);
  12. `reset_progress_for_new_game` / `start_new_game_with_difficulty` restore current/max LP to `initial_lp`;
  13. GameOver end-to-end: run_alcohol=30, total 0, level 1, lp/max_lp 0 → total 30, level 2, max_lp/lp 0, run 0, trace `add_battle_xp xp=30 total_xp=30 level=2`;
  14. GameOver end-to-end level 3 with LP carry: total 62, level 2, run 1, lp/max_lp 0 → total 63, level 3, max_lp 1, lp 1, run 0, trace `add_battle_xp xp=1 total_xp=63 level=3`.
- Evidence committed under `reports/evidence/par03/agent22/`:
  - `addbattlexp_disasm.txt` (AddBattleXP + early-out disassembly), `disasm_probe.py`, `h3_vectors.txt`, `dump_h3.py`
  - `probe_progress_xp.cpp`, `build_probe.py`, `probe_baseline.txt`, `probe_fixed.txt`, `probe_build_run.log`
  - `session_tests_after.txt`, `scoring_recovered_tests_after.txt`, `scoring_tests_after.txt`, `facade_tests_after.txt`, `playthrough_tests_after.txt`, `p07_validate_after.txt`
  - `fix.patch` (diff of the four source/test files vs candidate `a520f1f1`)

## Verification

All commands run on this RDP (agent-22), Windows, MinGW g++ 14.2.0, CMake, Ninja; work tree `C:\dgps4-a22\repo` on `agent-22/help-par03` based on `a520f1f1`, build dir `C:\dgps4-a22\work\par03\build`.

1. **Original disassembly**
   - `python C:\dgps4-a22\work\par03\disasm_probe.py "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" "AddBattleXP:0x144e05570:0x2a0"` and `"AddBattleXP_earlyout:0x144e057c7:0x80"` → `addbattlexp_disasm.txt` (exe sha256 `9c657b78...`, size 151,393,064, image base `0x140000000`).
   - Recovered vectors dumped from candidate `analysis/gameplay/scoring_vectors.json` (28 H3_U03_*: 8 `effective_total_xp`, 20 `add_battle_xp`).
2. **Before/after probe**
   - `python C:\dgps4-a22\work\par03\build_probe.py --baseline --fixed` → baseline (candidate `a520f1f1`) and fixed outputs as tabulated above; `rc=0` for both builds/runs.
3. **Configure + build**
   - `cmake -S C:\dgps4-a22\repo -B C:\dgps4-a22\work\par03\build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DCMAKE_MAKE_PROGRAM=C:/ProgramData/chocolatey/bin/ninja.exe -DDG_BUILD_TESTS=ON` → configured, `cxx_std=20 target_ps4=OFF tests=ON`.
   - `ninja -j 8 dg_gameplay_session_tests.exe dg_scoring_recovered_tests.exe dg_scoring_tests.exe dg_p16_agent47_scoring_facade_tests.exe dg_playthrough_tests.exe` → all built cleanly (GNU 14.2.0).
4. **Test results (fixed tree)**
   - `dg_gameplay_session_tests.exe` → `Summary: 30/30 tests passed, 0 failed checks`; includes `r15_progress_add_battle_xp_recovered_semantics OK`, `r15_game_over_growth_and_navigation OK`, `r15_full_round_scenario_golden OK`, `r15_memory_services OK`, `r15_trace_format_and_hash OK` (`session_tests_after.txt`).
   - `dg_scoring_recovered_tests.exe` → `scoring recovered conformance vectors: 414/414 matched (0 failed)`; `scoring recovered Overkill NaN/SSE behavior checks: 19/19 passed`.
   - `dg_scoring_tests.exe` → `Summary: 17/17 tests passed, 0 failed checks`.
   - `dg_p16_agent47_scoring_facade_tests.exe` → `Summary: 8/8 tests passed, 0 failed checks`.
   - `dg_playthrough_tests.exe` → `[==========] 2 test(s) run, 0 failed`.
5. **Recovered-data validator on the fixed tree**
   - `python tools\gameplay\p07_validate.py --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"` → `[data] hashes 5/5 PASS`, `[vectors] 414/414 PASS units=30`, `[dossier] 30/30 resolved=18 partial=12 blocked=0 PASS`, `[constants] 111/111 PASS`, `[exe] 88/88 + data_checks 14/14 PASS`, `OVERALL PASS` (`p07_validate_after.txt`).
6. **Not tested**: PS4/OpenOrbis build, console runtime, live original game capture, save-file serialization. All evidence here is host/static.

## Handoff / Next steps

- **Owner agent-60**: include fix commit `be83b8a3b18e98bee1709951229f46a75081a735` in par03 consolidation / fix03 merge consideration. The branch is based on candidate `a520f1f1`; cherry-pick the fix commit or merge `agent-22/help-par03` (touches only `src/gameplay/main_game_session.{h,cpp}`, one comment line in `src/gameplay/scoring.cpp`, `tests/gameplay/test_main_game_session_results.cpp`, report + `reports/evidence/par03/agent22/`).
- **Follow-ups (from residual list)**:
  1. Decide whether host `ProgressSnapshot` default `lp`/`initial_lp`/`max_lp` should become row-1 LP=0 (original H5) once r15 tests/goldens that rely on LP=3 are updated or seeded explicitly.
  2. Add `current_game_level` to `ProgressSnapshot`/`ProgressService` so session `add_battle_xp` can model the H6 final-level Hard force in `GetDifficulty 0x144e0aad0`.
  3. Wire the agent-8 P03-C findings (`BustBoth` draw-path `evaluate_victory_coin_reward`/`add_coin`, production assignment of `ctx.overkill_excess`, stale p20 trace/audit pins) — separate fix units, not changed here.
- **Evidence**: `reports/evidence/par03/agent22/` (disassembly, vectors dump, probe source/scripts/before-after outputs, five test logs, p07 validate log, `fix.patch`).
