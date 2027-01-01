# par03-agent-43 — P03-E independent exe-emulation differential of the scoring core (+ P03-B coin/XP transition cross-check; P93-48 / P95-19)

## Summary

- **Row**: par03 helper, **P03-E** (independent formula/constant re-derivation from `C:\dgps4-cache\original`) with a cross-check of **P03-B** coin/score/XP transitions; also serves big-team rows **P93-48** and **P95-19** (p86 scoring/result/session conformance). Non-overlapping with agent-1/15 (P03-A vectors), agent-8 (P03-C hooks), agent-22/48 (P03-B session/full transition), agent-57 (P03-E), owner agent-60 (P03-D/E consolidation).
- **Method**: own PE image loader + **Capstone** disassembly and **Unicorn 2.1.4** emulation of the unmodified original shipping exe functions, compared against the candidate port reference model `tools/gameplay/p07_scoring_model.py` on **196 cases** across 16 function groups. External boundaries are hooked with real semantics (`_finite` through its real IAT slot `0x1468f2910`, shipped rodata defaults, real 20-row level table, broadcast delegate recording, stat/AddSaveStat recording); all scoring math, state writes, and broadcast offsets/payloads come from unmodified exe bytes. Scripts + raw outputs are in `reports/evidence/par03/agent-43/`.
- **Pinned candidate**: `origin/agent-2/p95 @ a520f1f10b4615923f5560f90e2937974afea171` (worktree `work\cand_par03`; scoring sources byte-identical to `2c594d42`: `scoring_recovered.cpp` sha256 `e67b7906…`, `p07_scoring_model.py` sha256 `cd694395…`, `scoring_vectors.json` sha256 `2bbea42d…`; full hashes below).
- **Verdict on pinned candidate a520f1f1**: **MISMATCH** — **166 MATCH / 30 MISMATCH** out of 196 cases. The 30 mismatches fall into 5 defect classes:
  - **M1** difficulty is treated as full `int` instead of `uint8` low byte (5 rows: `GetEffectiveTotalXP`, `CalcLevelForXP`, `GetCumulativeXPTable`, `GetDifficultyPreview`).
  - **M2** `ApplyLevelRow` does not model the `+0x41a` / `+0xb0` one-shot flag, the `+0x1ec`-gated `CalcCachedAlcohol` recompute into `+0x1e8` with `+0xa0 {old,new}` broadcast, or the two-step broadcast order; port emits a synthetic `alcohol_max_changed` event instead (10 rows; core row fields matched in all 12 rows).
  - **M3** `AddBattleXP` broadcast order: exe emits `+0x158` effective XP, then `ApplyLevelRow`'s `+0xb0`/`+0xa0` inside the level-up, then `+0xc0` LP pair and `+0x148` level pair; port emits the one-shot flag last and injects the synthetic `alcohol_max_changed` event (9 rows; all state fields and `effective_xp` matched in all 17 rows).
  - **M5** `AddCoinHelper` / `SetCoin` wrapper emits the `COIN_ZERO` save-stat with **value 1** (`mov r8d,1` at `0x144e128c6`; wrapper `mov r8b,1` at `0x144e12810`); port emits value **0** (5 rows: 3 `add_coin_helper` + 2 `set_coin_wrapper`).
  - **M6** `CalcDrinkDeckBonus` tests the low byte of `is_special` (`cmp byte ptr [rsi+0x48],0` at `0x144deceb6`); port tests the full int (1 row: `is_special=256` → exe `[30,0,1,30]` vs port `[30,1,1,35]`).
- **Re-check of agent-17 P02-C (a17)**: 5 of a17's 23 committed MISMATCH rows are **harness false positives**. a17's `emu_lib.py` patched the call at `0x144e07f57` to `mov eax,2; nop`, but the real bytes `ff 15 b3 a9 ae 01` are `call qword ptr [rip+0x1aea9b3]` → IAT slot `0x1468f2910` = `api-ms-win-crt-math-l1-1-0.dll!_finite` (PE import table). Real `_finite(+inf)=0` selects the `1.0f` fallback at `0x144e07f69` (`0x146926338` = `00 00 80 3f`), exactly like the port's `f32_finite_nonneg_or_one`. With a fixed harness, a17's run drops from 105/23/1 to **110 MATCH / 17 MISMATCH / 1 other**; the remaining 17 are genuine (M1 4, M2 5, M3 8) and are expanded by my probe to the 30 rows above.
- **Corpus audit**: `p07_validate --exe` on a520f1f1 reports OVERALL PASS (414/414 vectors, 111/111 constants, 88/88 fingerprints, 14/14 data checks), but `scoring_vectors.json` was generated from the model and **bakes the port bugs as expected values** (3 `COIN_ZERO` value-0 rows, 11 `add_battle_xp` one-shot-after-level rows, 12 synthetic `alcohol_max_changed` rows, 5 `apply_level_row` flag-0 rows missing `+0x41a`/`+0xb0`) and has gaps that hide M1 (difficulty values only `{0,1,7,9}`) and M6 (`is_special` only 0/1/2). PASS of the vector validator is self-consistency, not original parity.
- **fix03 status (`origin/agent-37/fix03 @ fa616d3c`)**: independently re-probed with an API-adapted 197-case differential → **186 MATCH / 11 MISMATCH**. fix03 fixes M1, M2 and the M3 order, but **(a) introduces a new `+inf` XPMultiplier regression** (5 rows) because its emulation still patches `0x144E07F57` to `mov eax,2; nop` and it misreads the `_finite` gate as merely `comiss >= 0`; it also bakes wrong expectations `2147483647` into vectors `H3_U03_029..031`, and **(b) leaves M5 (5 rows) and M6 (1 row) unfixed**. Details in Findings §6; fix instructions in Handoff.
- **Scope**: host-only, function-level emulation. Live Blueprint result-flow/session VM execution and PS4 console/PKG behavior were not exercised in this row (BLOCKED/unverified, see Findings §8). No port source files were modified on this helper branch; only report + evidence are added.

## Findings

### 1. Provenance, pinned inputs and toolchain

- Original exe (never committed): `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, size `151,393,064` B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000` (`python bin\ps4-fetch.py ensure` on a fresh RDP).
- Pinned candidate `origin/agent-2/p95 @ a520f1f10b4615923f5560f90e2937974afea171` (detached worktree `work\cand_par03`):

| file | bytes | sha256 |
|---|---:|---|
| `src/gameplay/scoring_recovered.cpp` | 66,343 | `e67b79066ce3a268772deee3b9eb758d6deaab74e5e7103615a73e07518b3676` |
| `tools/gameplay/p07_scoring_model.py` | 110,860 | `cd6943953b9fbdfd6063a249125385cb94ef0bb43056468e88faec0769249264` |
| `analysis/gameplay/scoring_vectors.json` | 244,126 | `2bbea42d1118c1cf201acd3f193462deb74004820a304cc5fba2b7cec9c9b7e7` |
| `analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json` (20 rows) | 2,891 | `f8f6cfe566181998aec867b567b68f6215801937254f43831a9ef7ce2b0a2ccf` |

- Toolchain: Python 3.12.10, Unicorn 2.1.4, Capstone 5.0.7, pefile (IAT verification), Windows x64.
- Evidence bundle `reports/evidence/par03/agent-43/` (scripts and derived JSON/text only, no game binaries/media): `README.md`, `par03_emu43.py` (`355d95e0…`), `par03_probe43.py` (`3b6206c4…`), `par03_agent43_results.json` (`f9aa93e2…`, 110,813 B), `par03_run4.txt` (`5f00144b…`), `p02c_recheck_a520f1f1.json` (`9a7316ac…`), `p02c_fixed_real_finite.json` (`ef8df343…`), `patch_a17_fixed.py` (`be56e599…`), `delta_vs_agent17.json` (`2d99cc7a…`), `corpus_audit.json` (`be76b631…`), plus the fix03 comparison files `make_fix03b_probe.py` (`bc0dc950…`), `par03_probe43_fix03b.py` (`b5c1581d…`), `par03_agent43_results_fix03b.json` (`3e3ab49b…`, 118,259 B), `par03_fix03b_run.txt` (`b541ea18…`).

### 2. Main differential on candidate a520f1f1 — 196 cases, 166 MATCH / 30 MISMATCH

`par03_probe43.py` runs 196 cases; first line of `par03_run4.txt`: `SUMMARY {'MATCH': 166, 'MISMATCH': 30} total 196`. Re-run on the fresh RDP after restore reproduced `par03_agent43_results.json` byte-identically (sha256 `f9aa93e23b73e96e6ed40f5e2725d29a234a84b31f270bbc7cd5c079b65e8acb`).

| group | cases | MATCH | MISMATCH | mismatch class |
|---|---:|---:|---:|---|
| `static` (shipped defaults / rodata / table sanity) | 4 | 4 | 0 | — |
| `effective_total_xp` (`0x144e07f00`) | 19 | 17 | 2 | M1 |
| `effective_total_xp_thunk_0x144e0ad70` | 5 | 5 | 0 | — |
| `get_difficulty` (`0x144e0aad0`) | 8 | 8 | 0 | — |
| `calc_level_for_xp` (`0x144e07fb0`) | 26 | 25 | 1 | M1 |
| `get_cumulative_xp_table` (`0x144e0a7b0`) | 6 | 5 | 1 | M1 |
| `get_difficulty_preview` (`0x144e0abb0`) | 6 | 5 | 1 | M1 |
| `apply_level_row` (`0x144e05e50`) | 12 | 2 | 10 | M2 |
| `add_battle_xp` (`0x144e05570`) | 17 | 8 | 9 | M3 |
| `apply_coin_gained_multiplier` | 16 | 16 | 0 | — |
| `get_excess_alcohol` | 6 | 6 | 0 | — |
| `is_fam_overkill` | 9 | 9 | 0 | — |
| `calc_victory_coin_reward` | 18 | 18 | 0 | — |
| `add_coin_helper` (`0x144e12820`) | 19 | 16 | 3 | M5 |
| `set_coin_wrapper` (`0x144e12810`) | 4 | 2 | 2 | M5 |
| `calc_drink_deck_bonus` | 21 | 20 | 1 | M6 |
| **total** | **196** | **166** | **30** | |

Groups with 0 mismatches (static constants, `GetDifficulty` incl. overrides/base clamping, thunk, coin multiplier, excess alcohol, FamOverkill selector, victory coin reward) also confirm the recovered constants and formulas in those functions on the emulated inputs.

### 3. Defect classes on a520f1f1 (original exe vs port, exact evidence)

#### M1 — `uint8` difficulty truncation (5 rows)

Exe reads only the low byte of the `difficulty` argument / stored byte `[state+0x254]`:

- `GetEffectiveTotalXP 0x144e07f00`: `0x144e07f17 movzx ebx, dl` → Hard iff `(difficulty & 0xFF) == 1` and `rule != null`.
- `CalcLevelForXP 0x144e07fb0`: `0x144e07fc8 movzx ebx, r8b`.
- `GetCumulativeXPTable 0x144e0a7b0`: `0x144e0a7c4 movzx esi, r8b`.
- `GetDifficultyPreview 0x144e0abb0`: `0x144e0abd0 movzx esi, r8b`.

Port compares the full integer. Observed differences (from `par03_agent43_results.json`):

| case | input | exe | port |
|---|---|---|---|
| `effective_total_xp/difficulty_0x101_hard_lowbyte` | diff `257 (0x101)`, total 37, `XPMultiplier 1.5` | `55` (Hard, ×1.5) | `37` |
| `effective_total_xp/difficulty_0xFFFFFF01_lowbyte` | diff `-255 (0xFFFFFF01)`, same | `55` | `37` |
| `calc_level_for_xp/difficulty_0x101_xp30` | xp 30, diff `257` | `1` | `2` |
| `get_cumulative_xp_table/difficulty_0x101_hard_lowbyte` | diff `257` | `[0,33,71,115,165,222,286,357,436,523,619,724,838,962,1096,1241,1397,1564,1743,1934]` | `[0,30,63,100,141,186,236,290,349,413,482,557,637,723,815,913,1018,1129,1247,1372]` |
| `get_difficulty_preview/difficulty_0x101` | diff `257`, total_xp 30, level 1, coin 50 | `[1,20,30,50,15,0,0,2,0,0,0,0]` | `[2,20,30,50,16,0,0,3,1,0,0,1]` |

Note: `GetDifficulty 0x144e0aad0` returns `byte[+0x254]`, so via the stored state the truncation is inherent; the defect only appears when callers pass a wider difficulty (my probe passes `difficulty` directly to these 4 functions). Whether Blueprint callers can pass `>255` is not established from runtime capture; the exe signature is 8-bit so the port should match it.

#### M2 — `ApplyLevelRow 0x144e05e50` state/broadcast model (10 rows)

In all 12 `apply_level_row` rows the port's core field updates (`alcohol_max`, `lp`, `max_lp`, `trick_count`, `hand_limit`, `soul_capacity`, `soul_variety`) equal the exe's. The mismatches are side effects the port does not model (disassembly `0x144e05e9c..0x144e05f48`, `0x144e05765..0x144e05794`; `CalcCachedAlcohol 0x144e07e80`):

1. If `alcohol_max` changes: store `+0x23c`; if `byte[+0x41a]==0` set 1 and broadcast delegate `+0xb0` payload byte `1` (dwords `[1,0]`).
2. If `byte[+0x1ec]==0` (cached-alcohol flag clear): compute `new = CalcCachedAlcohol(state)` and if `new != s32[+0x1e8]` store it and broadcast `+0xa0` pair `{old,new}`.
   `CalcCachedAlcohol` formula (emulated, confirmed on synthetic `+0xf8` rule caps and null rule): `int64 sum = sext64(s32[+0x240]) + sext64(s32[+0x23c]) + (progressLookup(0x144e0b870) != null ? sext64(s32[+0x2b0]) + sext64(s32[+0x248]) : 0)`; `cap = rule ? s32[rule+0xf8] : INT_MAX`; if `cap < 0` cap = 0; result `clamp(sum, 0, cap)`; stored to `+0x1e8`.
3. Set `+0x248/+0x244 = row.LP`; `+0x278 = clamp_signed(row.TrickCount, 0, 5)`.
4. **Second** `byte[+0x41a]==0` check → set 1 and broadcast `+0xb0` byte 1 (fires when step 1 did not fire, e.g. alcohol unchanged).
5. Set `+0x234 = max(0,row.HandLimit)`, `+0x264 = row.SoulCapacity`, `+0x268 = row.SoulVariety`.

Port `p07_scoring_model.apply_level_row(ps,row,rule)`: no `broadcast_flag` update, no cached-alcohol state, no `+0xb0`/`+0xa0` broadcasts; emits a synthetic `alcohol_max_changed` event. Example `row6_full_f1ec0_flag0` (alc 10→20, flag 0, f1ec 0, cached 7, base 35): exe `alcohol_max 20, lp 2, max_lp 2, trick_count 1, hand_limit 4, soul_capacity 4, soul_variety 7, broadcast_flag 1, cached_1e8 55, broadcasts [0xb0 byte 1, 0xa0 {7,55}]`; port core fields equal, `broadcast_flag 0`, `cached_1e8` field absent, `events [['alcohol_max_changed',[10,20]]]`.

The 10 mismatching rows: `row6_full_f1ec0_flag0`, `exe_broadcast_flag_set`, `exe_broadcast_flag_set_split`, `exe_cached_1e8_update`, `exe_cached_1e8_update_split`, `alcohol_unchanged_still_sets_flag_broadcast`, `alcohol_unchanged_still_sets_flag_broadcast_split`, `flag1_calc_cached_unchanged`, `flag1_calc_cached_unchanged_split`, `flag1_cached_changes_only_a0`. The two synthetic-caps rows (`synthetic_caps_row_fields`, `synthetic_null_rule_caps`) matched because those probe rows only compare core fields (caps behavior matched).

#### M3 — `AddBattleXP 0x144e05570` broadcast order (9 rows)

Exe sequence: store `+0x250` (saturating at INT_MAX), call `GetEffectiveTotalXP`, broadcast `+0x158` `{eff,0}`; if level-up, call `GetLevelRow` + `ApplyLevelRow` (which may emit `+0xb0` and `+0xa0` as in M2); then `+0xc0` LP pair if LP changed; then `+0x148` level pair `{old,new}`; then trailing `+0xb0` only if `byte[+0x41a]` is still 0. Port calls `apply_level_row` (no flag) then emits `+0xc0`, `+0x148`, and finally the one-shot `+0xb0`, plus the synthetic `alcohol_max_changed` event.

All 17 rows matched on state fields (`total_xp`, `level`, `lp`, `max_lp`, `alcohol_max`, `trick_count`, `hand_limit`, `soul_capacity`, `soul_variety`, `run_alcohol_consumed`) and `effective_xp`; 9 level-up rows mismatched on broadcast order/events. Example `xp50_level2_broadcast_sequence`: exe `['0x158','0xb0','0x148']`, port `['0x158','(port:synthetic_alc_event)','0x148','0xb0']`. `levelup_with_1ec0_a0_extra_broadcast_sequence`: exe `['0x158','0xb0','0xa0','0x148']` with cached `+0x1e8=16`; port lacks `+0xa0` and cached state.

Limitation: `MakeLevelUpParamDiff 0x144e03bf0` is stubbed in the emulator, so `level_up_params` payloads were not compared (port returned params only checked for structural presence in the model); the separate `param_diff_calls`/level-up param parity remains to be checked by a native probe.

#### M5 — `COIN_ZERO` save-stat payload (5 rows)

`AddCoinHelper 0x144e12820` calls `AddSaveStat` (`0x144dd9de0`) with FName `COIN_ZERO` and **`r8d = 1`**: `0x144e128c6: 41 b8 01 00 00 00 mov r8d, 1`. The `SetCoin` wrapper `0x144e12810: 41 b0 01 mov r8b, 1; jmp 0x144e12820` also passes `broadcast_gain=1`. Port emits value `0`. Example `old100_to_0_coin_zero`: exe sequence `[broadcast 0x40 [100,0], stat COIN_ZERO=1, broadcast 0xb0 byte 1]`; port `[..., stat COIN_ZERO=0, ...]`. Same mismatch in `old100_neg10_to_0_coin_zero`, `old50_neg_cap_to_0_store`, `set_0_from_300_coin_zero`, `set_neg5_clamp0`.

Informational (not counted in the 30): on the no-op early-out path (`old == new`), the exe returns `rax = min(cap, edx)` while the port returns 0; 5 entries recorded in `return_value_mismatches` (`old0_neg5_noop`, `old0_to_neg10_noop_return`, `old0_to_intmin_noop_return`, `old0_cap100_to_neg5_noop_return`, `old0_neg_cap100_to_5_noop_return`). State/events match; whether callers observe the return value is not verified. Probe keeps these rows MATCH.

#### M6 — `CalcDrinkDeckBonus` `is_special` byte test (1 row)

`0x144deceb6: 80 7e 48 00 cmp byte ptr [rsi + 0x48], 0` → a component is special only if the **low byte** of `is_special` is non-zero. Port tests the full integer `!= 0`. Case `special_raw_256_byte0` (components `[alcohol 10]`, `[alcohol 20, is_special 256]`): exe result `[30, 0, 1, 30]`; port `[30, 1, 1, 35]`.

### 4. Re-check of agent-17 P02-C (par02) and the `_finite` false positive

- Re-ran a17's `p02c` probe unmodified on a520f1f1: `129` cases, `105 MATCH / 23 MISMATCH / 1 other` — identical `(group,name,status)` signature to the committed `reports/evidence/par02/agent17/p02c_results.json` (committed file sha256 `9a9a6603…`; my rerun output `p02c_recheck_a520f1f1.json` sha256 `9a7316ac…`, byte difference is header metadata only as the status signature is identical).
- Root cause of 5 of the 23: a17's `emu_lib.py` patched call site `0x144e07f57` to `mov eax,2; nop`. Real bytes: `0x144e07f57: ff 15 b3 a9 ae 01 call qword ptr [rip+0x1aea9b3]` → target slot `0x1468f2910`, which pefile resolves to `api-ms-win-crt-math-l1-1-0.dll!_finite`. Real control flow in `GetEffectiveTotalXP 0x144e07f00`:
  - `0x144e07f4c movss xmm6,[rax+0x44]` (multiplier)
  - `0x144e07f51 cvtps2pd xmm0,xmm6`
  - `0x144e07f57 call _finite` (`eax != 0` iff finite)
  - `0x144e07f5d test eax,eax; 0x144e07f5f je 0x144e07f69`
  - `0x144e07f61 xorps xmm0,xmm0; 0x144e07f64 comiss xmm6,xmm0; 0x144e07f67 jae 0x144e07f71`
  - `0x144e07f69 movss xmm6,[rip+0x1b1e3c7]` → `0x146926338` = `00 00 80 3f` = `1.0f`
  - So: finite and `>= 0` (incl. `-0.0`) keeps the multiplier; **non-finite (`+inf`, `-inf`, `NaN`) → 1.0f**; finite negative → 1.0f. The port's `f32_finite_nonneg_or_one` already matched this on a520f1f1.
- With a patched harness implementing real `_finite` (`patch_a17_fixed.py`), a17's run becomes `128` cases: **110 MATCH / 17 MISMATCH / 1 other** (`p02c_fixed_real_finite.json` sha256 `ef8df343…`). 5 rows flip to MATCH (`effective_total_xp/hard_posinf_37|0|neg5`: exe `37/0/0`; `get_difficulty_preview/posinf_mult`: `[2,20,37,50,16,0,0,3,1,0,0,1]`; `add_battle_xp/posinf_mult_hard_state`: total 47, level 2, LP 0, max_lp 0, alcohol_max 16, etc.), and the derived row `add_battle_xp/posinf_mult_hard_result` is no longer emitted because exe `effective_xp` becomes 47 equal to the port.
- Remaining a17 genuine mismatches (17): M1 truncation 4 (`calc_level_for_xp/difficulty_0x101_xp30`, `effective_total_xp/difficulty_0x101_lowbyte`, `get_cumulative_xp_table/difficulty_0x101_hard_lowbyte`, `get_difficulty_preview/difficulty_0x101`), M2 `apply_level_row` 5, M3 `add_battle_xp` broadcast order 8. My 196-case probe adds `difficulty_0xFFFFFF01` (M1 +1), 5 `apply_level_row` rows (M2 +5), 1 `add_battle_xp` row (M3 +1), and the new M5 (5) / M6 (1) classes → 30 mismatches.

### 5. Vector-corpus audit (`scoring_vectors.json @ a520f1f1`, 414 vectors, 30 runners)

`p07_validate --exe` on a520f1f1: `OVERALL PASS` (vectors 414/414, constants 111/111, fingerprints 88/88, data_checks 14/14). The corpus is generated from `p07_scoring_model.py`, so this demonstrates self-consistency only. `corpus_audit.json` (sha256 `be76b631…`) records expectations that bake the port bugs:

- **3 `COIN_ZERO` value-0 vectors**: `H10_U14_003_add_coin_clamp_zero`, `H10_U14_004_add_coin_zero_event`, `H10_U14_011_set_coin_negative_clamp0_event` (expected `value: 0`; exe = 1).
- **11 `add_battle_xp` vectors** whose expected event list puts `one_shot_flag_broadcast` after `level_changed` (`H3_U03_014..016, 019..024, 027, 028`), and **12** containing a synthetic `alcohol_max_changed` event (same plus `H3_U03_026`).
- **5 `apply_level_row` flag-0 vectors** (`H5_U05_001..005`) whose expectations have no `+0x41a`/`+0xb0` flag set or broadcast.
- **Coverage gaps that hide M1/M6**: no `Infinity`/`NaN` literals; difficulty inputs only `{0,1,7,9}` (no `0x101`/negative-wide value); `is_special` values only up to 2 (`256` not covered).

### 6. fix03 comparison (`origin/agent-37/fix03 @ fa616d3c`, worktree `work\fix03_a43`)

fix03's report (`reports/tasks/fix03.md`) claims M1–M4 fixed with 474 vectors and a 201-case 0-mismatch differential. I ran an API-adapted 197-case probe (`par03_probe43_fix03b.py`, generated by `make_fix03b_probe.py`: switches `CAND` to `work\fix03_a43`, adds fix03 `PlayerState` fields `cached_alcohol_flag`/`cached_alcohol`/`alcohol_max_base`, maps `cached_alcohol_changed` → `+0xa0`, compares full state + broadcast canon, adds two cached/flag `add_battle_xp` rows, replaces split-only `apply_level_row` aliases with synthetic-caps flag0/null-rule/row1 rows). Result on `fa616d3c`: **SUMMARY {'MATCH': 186, 'MISMATCH': 11} total 197** (`par03_agent43_results_fix03b.json` sha256 `3e3ab49b…`). An earlier unadapted run (167/29) is superseded because it compared against the old `PlayerState` API and is not used as evidence.

| class | a520f1f1 | fa616d3c (adapted probe) | status |
|---|---|---|---|
| M1 difficulty uint8 | 5 MISMATCH | 0 MISMATCH (5 MATCH) | **FIXED** |
| M2 ApplyLevelRow state/broadcasts | 10 MISMATCH | 0 MISMATCH (11/11 MATCH incl. flag `+0x41a`, `+0xa0`, synthetic caps, row1) | **FIXED** |
| M3 AddBattleXP order | 9 MISMATCH | only 1 MISMATCH (`posinf_mult_hard_broadcast_sequence`, due to the `+inf` regression below) | **FIXED** |
| M5 COIN_ZERO payload 1 vs 0 | 5 MISMATCH | 5 MISMATCH (3 `add_coin_helper` + 2 `set_coin_wrapper`, same value-1 vs value-0) | **OPEN** |
| M6 deck `is_special` byte | 1 MISMATCH | 1 MISMATCH (`special_raw_256_byte0`, exe `[30,0,1,30]` vs port `[30,1,1,35]`) | **OPEN** |
| **new** `+inf` XPMultiplier regression | 0 (port matched exe) | **5 MISMATCH** | **NEW REGRESSION** |

New `+inf` regression detail (exact rows from `par03_fix03b_run.txt`):

- `effective_total_xp/hard_posinf_37` → exe `37`, fix03 port `2147483647`; `hard_posinf_0` → exe `0`, port `2147483647`; `hard_posinf_neg5` → exe `0`, port `2147483647`.
- `get_difficulty_preview/posinf_mult` → exe `[2,20,37,50,16,0,0,3,1,0,0,1]`, port `[20,20,2147483647,50,34,3,2,7,19,3,2,5]`.
- `add_battle_xp/posinf_mult_hard_broadcast_sequence` → exe `total_xp 47, level 2, lp 0, max_lp 0, alcohol_max 16, trick_count 0, hand_limit 3, soul_capacity 3, soul_variety 7, effective_xp 47, broadcast seq ['0x158','0xb0','0x148']`; port `level 20, lp 3, max_lp 3, alcohol_max 34, trick_count 2, hand_limit 7, soul_capacity 7, soul_variety 13, effective_xp 2147483647`.

Cause: fix03's `reports/tasks/fix03.md:31` says the `movss`/`comiss` sequence "keeps all ordered values >= 0 — including +inf", ignoring the `_finite` call test at `0x144e07f5d–0x144e07f67` before it. Its `reports/evidence/fix03/emu_lib.py:53` still defines `V_SSE_CALL = 0x144E07F57 # call qword ptr [rip+...] - patched to mov eax,2;nop` (and patches the site), so its 201-case differential cannot see this and its vectors `H3_U03_029_effective_xp_hard_posinf_total37`, `H3_U03_030_..._total0`, `H3_U03_031_..._neg5` now expect `2147483647` instead of the real `37/0/0`. The port model's `_f32_finite_nonneg_or_one` behavior on a520f1f1 was right; fix03 changed it to `_f32_keep_nonneg_or_one` which keeps `+inf` and produces INT_MAX.

### 7. Boundary and transition checks included in the 196 cases

- Coin: `min` cap / negative clamp / no-op early-out / already-flagged one-shot / gain-false (no `COIN_EARNED`) / `SetCoin` wrapper; full `COIN_ZERO`/`COIN_EARNED`/`+0x40`/`+0xb0` sequences match except M5 payload.
- XP: negative and zero amounts, INT_MAX saturation (`saturate_exact_intmax`, `huge_xp_saturate`), multi-level jumps, final-level Hard force, custom `XPMultiplier` 1.5, `+inf`/`NaN`/negative multipliers, LP carry, cached-alcohol flag 0/1.
- Difficulty: 0, 1, Hard override, demo-mode static flag, rule null, uint8-truncation inputs `0x101`, `0xFFFFFF01`.
- Coin multiplier / excess alcohol / FamOverkill / victory coin reward: all cases MATCH, including rule overrides and edge rows.
- Live result/session Blueprint transitions (draw/win/game-over result stage, choice dialogs, save/load) are covered by agent-48/agent-22 reports and were not re-executed here (see §8).

### 8. Scope, limitations, unresolved items (truthful status)

- **Host-only function-level emulation.** No PS4 console, PKG, or live original Blueprint/result-flow VM trace was captured in this row; session/result transition behavior at runtime and console remain **BLOCKED/unverified** here (covered elsewhere by agent-8/22/48 host reports and console-PENDING items).
- **Stubbed boundary**: `MakeLevelUpParamDiff 0x144e03bf0` is stubbed in my emulator, so `level_up_params` contents/calls were not compared; only the broadcast/state behavior was. `GetDifficulty` demo flag is set to the shipped static value; progress lookup `0x144e0b870` is hooked to return null/real pointer per scenario (documented in `par03_emu43.py`).
- **Difficulty truncation reachability**: M1 is proven at the function ABI (exe reads `dl`/`r8b`); whether any shipped Blueprint passes `difficulty > 255` is not established from a runtime capture. For a faithful port, match the 8-bit input anyway.
- **fix03 is a separate branch**, not merged into pinned candidate `a520f1f1`; it must not be cited as "fixed on candidate" until merged and the regression above is corrected.

## Changes

Helper branch `agent-43/help-par03` (from `origin/main @ 07256d79`); **no production source changes** (P03-E is derivation/verification; fixes are routed to `fix03` per parity policy):

- Added `reports/helpers/par03-agent-43.md` (this report).
- Added evidence bundle `reports/evidence/par03/agent-43/` (14 files, scripts + derived JSON/text only):
  - `README.md`, `par03_emu43.py`, `par03_probe43.py`, `par03_agent43_results.json`, `par03_run4.txt`;
  - `p02c_recheck_a520f1f1.json`, `p02c_fixed_real_finite.json`, `patch_a17_fixed.py`, `delta_vs_agent17.json`;
  - `corpus_audit.json`;
  - `make_fix03b_probe.py`, `par03_probe43_fix03b.py`, `par03_agent43_results_fix03b.json`, `par03_fix03b_run.txt`.

No original game binaries, media, or cooked assets are committed.

## Verification

- `python bin\ps4-fetch.py ensure` on fresh RDP; exe sha256 `9c657b78…` (151,393,064 B); `python -m pip install unicorn capstone pefile` (Unicorn 2.1.4, Capstone 5.0.7, pefile import check).
- Candidate pin verified in `work\cand_par03` (`git rev-parse HEAD` = `a520f1f10b4615923f5560f90e2937974afea171`); file hashes in Findings §1 computed with `Get-FileHash -Algorithm SHA256`.
- `python work\par03_probe43.py > work\par03_run4.txt 2>&1` → `SUMMARY {'MATCH': 166, 'MISMATCH': 30} total 196`; results sha256 `f9aa93e2…` reproduced byte-identically after RDP restore.
- `python work\make_par03_evidence.py` → regenerated evidence bundle; hashes match table in `README.md`.
- a17 recheck (copy of a17's `emu_lib.py`/`p02c_probe.py` in `work\a17_fixed`): unmodified rerun `p02c_recheck_a520f1f1.json` `9a7316ac…` (105/23/1, signature identical to committed); with `patch_a17_fixed.py` (`_finite` on IAT `0x1468f2910`) `p02c_fixed_real_finite.json` `ef8df343…` (128 cases: 110/17/1).
- `python -c` corpus audit → `corpus_audit.json` `be76b631…`; `p07_validate --exe` on a520f1f1 OVERALL PASS (414/414, 111/111, 88/88, 14/14) recorded in same audit.
- fix03: `git -C work\fix03_a43 rev-parse HEAD` = `fa616d3c…`; `python work\make_fix03b_probe.py` + `python work\par03_probe43_fix03b.py > work\par03_fix03b_run.txt 2>&1` → `SUMMARY {'MATCH': 186, 'MISMATCH': 11} total 197`; results sha256 `3e3ab49b…`.
- `pefile` import resolution: slot `0x1468f2910` = `b'api-ms-win-crt-math-l1-1-0.dll'` `_finite`; bytes at `0x144e07f57` = `ff15b3a9ae01`; fallback float at `0x146926338` = `0000803f` (1.0f); default rodata `0x14874f600+0x44` = `1.0f`.
- No build/test suite of the port itself is required for this helper row (no source edits); `p07_validate` PASS and evidence hashes verified as above.

## Handoff / Next steps

- **Owner agent-60 (par03 consolidation / P03-D/E)**: cite this report as P03-E independent differential evidence on a520f1f1: **MISMATCH (166/196 MATCH, 30 MISMATCH: M1/M2/M3/M5/M6)**; a17 delta (5 `_finite` false positives; 17 genuine); corpus self-consistency caveat; fix03 status (M1/M2/M3 fixed, M5/M6 open, new `+inf` regression). Pending console/runtime result-flow parity remains BLOCKED/console-PENDING.
- **fix03 owner agent-37 + integrator** (blocking fix03 merge):
  1. Restore real `_finite` semantics in `p07_scoring_model.py` / `scoring_recovered.cpp`: keep multiplier iff `isfinite(f32) && f32 >= 0` (incl. `-0.0`), else `1.0f`. Remove `_f32_keep_nonneg_or_one`'s `+inf` keep behavior. Correct vectors `H3_U03_029..031` back to `37/0/0` and `rules` non-finite decoding/tests accordingly; re-run `p07_validate --exe` and adapted differential (expect 0 mismatches on the 197 cases).
  2. Fix M5: emit `COIN_ZERO` save-stat with value `1` in `AddCoinHelper`/`SetCoin` model + `scoring_recovered.cpp`; update the 3 `H10_U14_*` vector expectations; fix M6: test `is_special & 0xFF != 0` in `CalcDrinkDeckBonus`; add a `is_special=256` vector. Also consider the informational early-out return (`rax=min(cap,edx)`) if any caller observes it.
  3. Patch `reports/evidence/fix03/emu_lib.py` to use a real `_finite` stub on IAT `0x1468f2910` instead of `mov eax,2;nop` and add `+inf`/`NaN`/`-inf` cases to the fix03 differential so this cannot regress again.
- **P93-48 / P95-19 (p86 scoring/result/session conformance)**: host scoring conformance evidence = this report + evidence; runtime session/result transitions and console evidence must come from the p95/p93 build/console runs (not in scope here).
- **Infra repair note for peers**: if another RDP's `emu_lib.py`/any probe patches `0x144e07f57` to a constant, it must be replaced by a real `_finite` hook on slot `0x1468f2910`; `patch_a17_fixed.py` in the evidence dir is a working reference.
