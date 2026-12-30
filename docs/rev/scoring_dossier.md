# p42 — Scoring, rank and result-screen native function dossier

Wave-5 reverse-engineering dossier for the original shipping executable
(`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, UE 5.8). It supersedes the
g02 clean-room hypotheses with recovered native control flow, data layouts,
UI bytecode anchors and reproducible test vectors. Machine-readable form:
[`analysis/rev/scoring_functions.json`](../../analysis/rev/scoring_functions.json).
Deterministic probe/validator:
[`tools/rev/p42_scoring_probe.py`](../../tools/rev/p42_scoring_probe.py).

## Provenance

| Item | Value |
| --- | --- |
| Binary | `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` |
| Size | 151,393,064 bytes |
| SHA-256 | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` |
| PE | PE32+ x86-64, image base `0x140000000`, entry VA `0x1467cb628`, 8 sections, timestamp `0x8ed99cff` |
| Method | Capstone static disassembly of the listed VAs, cross-checked with cooked asset JSON (`DT_PlayerLevelStatus`, `main_game_rule`, `skill_items`, `game_levels`), native reflection schema58 and decoded Blueprint bytecode summaries |
| Entry bytes | 32/32 function entry-byte matches re-read from the shipping exe by the probe |

No original game binary, cooked data blob or media is committed. The 16-byte
function entry hex strings in the JSON are verification fingerprints only.

## How to re-run

```powershell
cd C:\dgps4-a26\repo
python tools\rev\p42_scoring_probe.py --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
python tools\rev\p42_scoring_probe.py --json
```

Expected: `vectors: 135/135 passed`, `dossier: errors: 0, warnings: 0`,
`exe: verified`, `function entry-byte matches: 32/32`, `RESULT: PASS`.
The tool is stdlib-only; the probe's pure-Python models are transcriptions of
the observed x86-64 control flow and are exercised by 135 hard-coded vectors.

## Function map (confirmed native code)

Confidence `high` = control flow and field offsets read directly from the exe
and/or data. `medium` = role confirmed by call site, helper internals partial.
`low` = included to expose a residual blocker.

| ID | VA | Name | Conf | Role |
| --- | --- | --- | --- | --- |
| demo_flag | `0x144480680` | ShippingDemoFlag | high | `xor al,al; ret`; all demo branches are dead in shipping |
| get_difficulty | `0x144e0aad0` | GetDifficulty | high | demo->0; rule+0x120 gate; else saved byte +0x254 |
| effective_total_xp_wrapper | `0x144e0ad70` | GetEffectiveTotalXP | high | computes difficulty, tail-calls 0x144e07f00 |
| effective_total_xp_internal | `0x144e07f00` | GetEffectiveTotalXP_Internal | high | floor(raw * XPMultiplier) on Hard, clamp INT_MAX |
| cumulative_xp_table | `0x144e0a7b0` | GetCumulativeXPTable | high | prefix sums per-row XP column 1..maxLevel |
| max_player_level | `0x144e0b670` | GetMaxPlayerLevel | high | DT count (default 20), min override rule+0x180 |
| apply_level_row | `0x144e05e50` | ApplyLevelRow | high | writes row into subsystem fields |
| get_level_row | `0x144e0b130` | GetLevelRow | high | DT row lookup by 1-based level |
| calc_level_for_xp | `0x144e07fb0` | CalcLevelForXP | high | sums **per-row** increments; 1-based |
| add_battle_xp | `0x144e05570` | AddBattleXP | high | adds XP, level-up, LP transfer, returns diff |
| get_level_params | `0x144e0b060` | GetLevelParams | high | row -> 8-property level param struct |
| get_level_up_param_diff | `0x144e0b1c0` | GetLevelUpParamDiff | high | old/new rows -> diff struct |
| make_level_params | `0x144e03bd0` | MakeLevelParamsFromRow | medium | row -> param struct builder |
| make_level_diff | `0x144e03bf0` | MakeLevelUpParamDiff | medium | old/new row diff builder |
| get_run_alcohol_consumed | `0x144e0b7e0` | GetRunAlcoholConsumed | high | `return *(int*)(this+0x258)` |
| difficulty_preview | `0x144e0abb0` | GetDifficultyPreview | medium | preview fields + 4 deltas vs level 1 |
| add_coin_helper | `0x144e12820` | AddCoinHelper | high | clamp min(rule+0xe4, arg) to [0..]; store +0x238 |
| is_fam_overkill | `0x144df26b0` | IsFamOverkill | high | excess >= max(1, rule+0xec or 10), guard byte |
| get_excess_alcohol | `0x144daa4d0` | GetExcessAlcohol | high | max(0, +0x124 - +0x12c) |
| calc_victory_coin_reward | `0x144ded2b0` | CalcVictoryCoinReward | high | mult*(fam+player) + overkill term, then multipliers |
| apply_coin_multiplier | `0x144deb5f0` | ApplyCoinGainedMultiplier | high | floor(reward * doubleA * doubleB), clamp INT_MAX |
| calc_drink_deck_bonus | `0x144decde0` | CalcDrinkDeckBonus | high | sum + 5*special, type multiplier, coin multipliers |
| make_signed_number_text | `0x144e57270` | MakeSignedNumberText | high | prefix + sign + abs(value) |
| make_signed_number_text_wrapper | `0x144d24680` | MakeSignedNumberTextWrapper | medium | wrapper around 0x144e57270 |
| status_handle_clicked | `0x144e88f00` | BCS_StatusCheckButton::HandleClicked | high | Phase byte +0x338==3 -> HandCheck else StatusCheck |
| open_hand_check | `0x144e8d6a0` | OpenHandCheck | medium | HandCheck UI opener |
| open_status_check | `0x144e8e1b0` | OpenStatusCheck | medium | StatusCheck UI opener |
| get_skill_rank_map | `0x144e0b7f0` | GetSkillRankFromMap | high | persisted skill rank lookup |
| get_effective_trick_rank | `0x144dce5f0` | GetEffectiveTrickRank | medium | stored rank clamped 3, loop down thresholds (residual scaled terms) |
| build_rank_thresholds | `0x144dcfc10` | BuildRankThresholds | high | 4 int32 thresholds, absolute or OffsetFromAlcoholMax |
| rank_helper | `0x144dce9d0` | RankAdjustmentHelper | low | per-skill adjustment added to rank requirement |
| get_default_modifiers | `0x144de61c0` | GetDefaultDifficultyModifiers | medium | default DifficultyModifiers block (CDO contents blocked) |

## Recovered formulas (key corrections to g02)

1. **Cumulative XP table vs CalcLevelForXP.** `GetCumulativeXPTable` (`0x144e0a7b0`)
   prefix-sums per-row `XPToThisLevel` (+0x8) / `XPToThisLevelHard` (+0xc, used
   only on Hard and only if >= 0). `CalcLevelForXP` (`0x144e07fb0`) does **not**
   read that array; it sums the per-row increments directly while its running
   sum is <= xp and returns `max(level-1, 1)` on the first row where `xp < acc`
   (row missing or loop end -> `maxLevel`). Normal cumulative:
   `[0,30,63,100,141,186,236,290,349,413,482,557,637,723,815,913,1018,1129,1247,1372]`;
   Hard:
   `[0,33,71,115,165,222,286,357,436,523,619,724,838,962,1096,1241,1397,1564,1743,1934]`.
2. **Max level.** `GetMaxPlayerLevel` (`0x144e0b670`) returns DT row count
   (default 20 when DT null), clamped to >= 1; if rule+0x180
   (`MaxPlayerLevelOverride`) >= 1 returns `min(override, count)`.
3. **Effective total XP.** `0x144e07f00`: `raw = max(TotalXP(+0x250),0)`;
   multiplier is float at modifiers+0x44 (`rule+0x40` block on Hard, else
   default modifiers) validated finite and >= 0 (invalid -> 1.0); result is
   `clamp(floor(raw * m), 0, INT_MAX)`. Raw TotalXP is stored, never multiplied
   in place.
4. **AddBattleXP** (`0x144e05570`): `r8d` is the XP amount (WB_GameOver passes
   `GetRunAlcoholConsumed()` = `*(int*)(this+0x258)`, read then zeroed);
   negative clamped to 0; if amount <= 0 or DT null returns empty diff;
   `TotalXP = min(TotalXP + amount, INT_MAX)`; level via
   `CalcLevelForXP(EffectiveTotalXP, GetDifficulty())`; on level-up applies the
   new row, then `LP = clamp(oldLP + max(0, newMaxLP - oldMaxLP), 0, newMaxLP)`;
   returns `LevelUpParamDiff` from old/new rows (`0x144e03bf0`).
5. **LP is absolute** (H5 refuted). `ApplyLevelRow` sets `MaxLP = LP = row.LP`
   (+0x1c); level 1 row has LP = 0. No hidden base constant was found in these
   functions. `SetLP` clamps [0, MaxLP]. `ApplyLevelRow` also sets
   MaxAlcohol = max(0, min(rule+0xf8 or INT_MAX, row+0x10)),
   TrickCount = clamp(row+0x14, 0, 5), HandLimit = max(row+0x18, 0),
   SoulCapacity = row+0x20, SoulVariety = row+0x24.
6. **Difficulty preview** (`0x144e0abb0`): computed level clamped [1, max];
   level row fields with AlcoholMax clamped to [0, rule+0xf8], LP = row+0x1c,
   InitialHandCount = row+0x14, HandLimit = max(row+0x18, 0); the four bonus
   fields are `max(0, preview_field - clamped_row1_field)`.
7. **Victory coins** (`0x144ded2b0`): `base = mult * (famAlcohol + playerAlcohol)`
   with `mult = levelAsset+0x54` (`VictoryCoinMultiplier`, code fallback 2.0
   when level/asset null). If `IsFamOverkill()`: `base += excess * max(0, rule+0xf0)`
   (fallback 5 when rule null). `reward = clamp(floor(base), 0, INT_MAX)`;
   `ApplyCoinGainedMultiplier` (`0x144deb5f0`): if reward <= 0 returns reward;
   else `floor(reward * a * b)` with doubles at +0x398 and +0x3a0 validated
   finite/>=0 else 1.0, clamped [0, INT_MAX].
8. **Overkill predicate** (`0x144df26b0`): `excess = max(0, fam+0x124 - fam+0x12c)`;
   `margin = rule ? max(1, rule+0xec) : 10`; overkill is true iff both fam and
   player status components exist, `excess >= margin` (inclusive) and player
   status byte +0x120 == 0. Reward adds `excess * perAlcohol`.
9. **Drink deck bonus** (`0x144decde0`): iterate component array at this+0xc8:
   sum alcohol (`comp+0x4c`), count special (`comp+0x48 != 0`) and multiplicities;
   `base = sum + 5*special`; max multiplicity 2 -> `floor(base*1.5)`, 3 -> `base*2`;
   outputs OutSumAlcohol, OutSpecialDrinkCount, OutSameAlcoholCount and
   `OutBonusResult = clamp(floor(base * multA * multB), 0, INT_MAX)` (0 if
   base <= 0), same +0x398/+0x3a0 multipliers.
10. **Signed number text** (`0x144e57270`):
    `(leadingSpace ? " " : "") + (value >= 0 ? "+" : "-") + decimal(abs(value))`.
    Zero -> `+0`. Format string `"{0}{1}{2}"` at `0x147120488`.
11. **Coin clamp** (`0x144e12820`): cap = rule ? rule+0xe4 : INT_MAX;
    `v = max(0, min(cap, arg))`; stores at +0x238 and broadcasts change events.
12. **Rank thresholds** (`0x144dcfc10`): array path (all 10 shipped skills)
    fills 4 int32s: `t = arr[min(count-1, i)]`; if mode byte +0xa0 == 1
    (`OffsetFromAlcoholMax`) `t += alcoholMax` when alcoholMax > 0 else 0;
    clamp t >= 0; cumulative max with previous. Skill 9 uses
    `[-4,-3,-2,-1]` OffsetFromAlcoholMax; others use absolute arrays.
13. **WB_Coin**: `Step = max(1, (abs(Goal-Current)+24)/25)` integer division;
    tick `Current = clamp(Goal, Current-Step, Current+Step)`; 0.02 s timer;
    End plays animation (0,1,1) PingPong 2.0.
14. **Board CountUpPlayRate**: `1.0 / (((GetAlcoholUpdateEffectDuration(CountUpLength)/CountUpLength) / Change.GetEndTime()))`
    = `CountUpLength * EndTime / Duration`, fallback 1.0 on non-positive/non-finite
    (getter semantics blocked, see U13).

## UI bytecode anchors

| Widget | Finding | Anchors |
| --- | --- | --- |
| WB_GameOver | WB_Choise with UseMoney=false; left `SYS_05BTN_END_000` (Title), right `ResolveRetryButtonText(SYS_05BTN_TTL_000)`; OnPressedLeftFast->Title, OnPressedRightFast->Retry; calls AddBattleXP @710 with GetRunAlcoholConsumed; IsLevelUpOnly -> NotifyGrowthFinished skip | WB_GameOver @60..@1217, @1801..@2333, @3095 |
| WB_GameOver_Gauge | 0.05s timer; ExpGauge_Loop SE @378; StopManagedSEOfOwner @968; ExpGauge_Stop @1044; level-up animation @1523; LevelUp SE @1608; LevelCountUp SE @1714; skip path @3478.. plays LevelCountUp then LevelUp | gauge_flow.txt |
| WB_Coin | Step/tick formulas; gain/lose SEs; animation (0,1,1) PingPong 2.0 @2716; gain label `+{value}` via FName `0BB4363546FB9AD37A0EE494BCE17DB3` | coin_flow.txt @126..@335, @2431..@2595, @2716 |
| WB_MainGame_DrinkDeckBonus | Displays Base Score=OutSumAlcohol, House Special=5*OutSpecialDrinkCount, Type Bonus 1/1/1.5/2; CoinBonus text overwritten @2787..@2825 with MakeSignedNumberText(OutBonusResult); CDO "+28" is a placeholder only | WB_MainGame_DrinkDeckBonus @60, @881..@2825 |
| WB_MainGame_Board_Score | CountUpPlayRate formula, default 1.0, guards, SE/ShakeBoard steps | board_flow.txt @1166..@1560 |
| WB_Choise | Only gates Disable/DisablePressRight on GetCoin() < UseMoneyCount/UseMoneyCountRight; does not deduct coins | go_choice_raw.txt, raw_choise*.txt |
| WB_MainGame_HandCheckButton | Phase enum; native sets Phase=HandCheck (3); 0 native widget functions | schema58, raw_choise*.txt |
| BCS_StatusCheckButton | HandleClicked 0x144e88f00: +0x338 == 3 -> OpenHandCheck (0x144e8d6a0) else OpenStatusCheck (0x144e8e1b0) | 0x144e88f00 |
| CS_Battle_Win/Draw/Lose | Win + Draw call AddCoinBattleWin_C then HideCoinUI_C (AddCoinBattleWin_C -> CalcVictoryCoinReward -> AddCoin); Lose starts search mode, no AddCoin | event_scripts_decoded.json |
| WB_OverkillBonus | Empty widget tree / 0 functions; CDO only BandPosition (36,290), BandSize (430,34), font 20, key `SYS_05BTN_ING_070` "Overkill Bonus" | schema58 WB_OverkillBonus |
| GetDisplayGrowthName | Labels: AlcoholMax `SYS_05BTN_MNU_020`, LP `SYS_05BTN_MNU_021`, TrickCount `SYS_05BTN_MNU_022`, HandLimit `SYS_05BTN_MNU_023` | WB_GameOver @0..@200 |

## Hypotheses H1-H10

| ID | Topic | Status | Resolution summary |
| --- | --- | --- | --- |
| H1 | Cumulative XP table | confirmed | 0x144e0a7b0 prefix sums per-row Normal/Hard column (hard<0 falls back per row); demo forces normal; both arrays match vectors |
| H2 | Level indexing and max | confirmed | 1-based; max = DT count default 20 clamp>=1; override rule+0x180 >=1 then min(override,count) |
| H3 | Run XP source / AddBattleXP | resolved_with_residual | XP = r8d arg = GetRunAlcoholConsumed() (+0x258, zeroed); TotalXP=min(old+arg,INT_MAX); effective XP floor(raw*XPMultiplier on Hard); residual: XPMultiplier CDO value |
| H4 | GetLevelParams / GetLevelUpParamDiff | partially_resolved | lookup + 8-property param build (0x144e03bd0) and diff build (0x144e03bf0); 4 display keys confirmed; residual diff field wiring and Soul keys |
| H5 | LP column interpretation | refuted | LP absolute = MaxLP = row.LP; level 1 LP=0; level-up LP gain clamp(oldLP+max(0,newMax-oldMax),0,newMax) |
| H6 | Difficulty effect scope | resolved_with_residual | hard XP column + XPMultiplier + 3 serialized HardModifiers confirmed; other modifier defaults blocked |
| H7 | Victory / battle coin formula | confirmed | base = level mult*(fam+player); overkill adds excess*perAlcohol; floor/clamp; coin-gained multipliers floor/clamp |
| H8 | DrinkDeckBonus formula | confirmed | sum+5*special; multiplicity 2->floor(*1.5), 3->*2; coin multipliers floor/clamp; 0 if base<=0 |
| H9 | Overkill definition/reward | partially_resolved | predicate exact (inclusive excess>=max(1,margin or 10), guard byte); reward exact; WB_OverkillBonus runtime blocked (empty asset) |
| H10 | Lose/draw coin handling | partially_resolved | Lose no coin; Win and Draw both AddCoinBattleWin_C + HideCoinUI_C; BustPlayer RandomBool branches unresolved |

## Unresolved U01-U20

| ID | Topic | Status | Resolution / remaining |
| --- | --- | --- | --- |
| U01 | GetCumulativeXPTable arithmetic | resolved | prefix sums, per-row hard fallback, demo normal; vectors cum_* |
| U02 | 1-based level / max override | resolved | CalcLevelForXP sums per-row; GetMaxPlayerLevel rules; vectors maxlevel_*, level_* |
| U03 | AddBattleXP result / Hard XPMultiplier | resolved_core | XP amount = r8d; raw TotalXP stored; effective XP multiplied; LP transfer; residual XPMultiplier CDO (U07) |
| U04 | GetLevelParams / GetLevelUpParamDiff | partially_resolved | 8-prop param/diff builders + 4 keys confirmed; residual 0x144e03bf0 wiring and Soul display keys |
| U05 | LP column interpretation | resolved | absolute LP/MaxLP from row; clamp transfer on level-up |
| U06 | Difficulty preview arithmetic | resolved | fields from level row with rule+0xf8 cap; 4 bonuses max(0,preview-row1); vectors preview_* |
| U07 | 7 un-serialized HardModifiers CDO defaults | blocked | only 3 serialized (FamAlcoholMaxMultiplier 1.5, combo weight 0006 x2.0, ignore-alcohol condition 0006); next probe dump CDO |
| U08 | CalcVictoryCoinReward / multipliers / VictoryCoinMultiplier | resolved_core | formula + mult fallback 2 + overkill term + coin multipliers + AddCoin clamp; residual CDO of level +0x54 and A/B mapping |
| U09 | CalcDrinkDeckBonus OutBonusResult | resolved | sum+5*special; same 2/3 multipliers; floor/clamp; vectors deck_* |
| U10 | Overkill predicate / WB_OverkillBonus runtime | partially_resolved | predicate resolved; widget empty asset; runtime display driver blocked; next probe breakpoints |
| U11 | 30 rule props + 6 per-level fields | blocked | code fallbacks observed (MaxCoins INT_MAX, margin 10, perAlcohol 5, cap rule+0xf8, override<1 ignored, level mult 2.0); rest unknown; next probe CDO dump |
| U12 | WB_Coin clamp order / End PingPong | resolved | Step/tick formulas; 0.02 s; End animation (0,1,1) PingPong 2.0; Out_INST unused |
| U13 | Board CountUpPlayRate | partially_resolved | formula CountUpLength*EndTime/Duration, fallback 1.0; residual FloatInterval->float getter mapping and CDO default |
| U14 | AddCoinBattleWin_C / HideCoinUI_C / draw-lose | partially_resolved | Win and Draw call coin commands; Lose none; residual graph bodies and BustPlayer branch |
| U15 | Level index / AdvanceCondition conjunction | partially_resolved | LevelIndex 1 (default, not serialized) ..5; AdvanceCondition fields recovered; native evaluator not decompiled |
| U16 | ResolveRetryButtonText / IsLevelUpOnly | partially_resolved | UI wiring confirmed (Title/Retry texts, callbacks, AddBattleXP, skip growth); native predicates not disassembled |
| U17 | Save Difficulty schema discrepancy | resolved | Difficulty present in native schema58 BCS_SaveGame |
| U18 | MakeSignedNumberText / zero-negative labels / +28 | resolved | function exact; WB_Coin uses `+{value}`; "+28" is CDO placeholder overwritten at runtime with MakeSignedNumberText(OutBonusResult), not hardcoded |
| U19 | Trick rank evaluation / active rank | partially_resolved | threshold builder 0x144dcfc10 exact + shipped arrays/mode; residual scaled requirement terms [rbp+0x47c]/[rbp+0x488] + helper 0x144dce9d0; percentage branch unexercised |
| U20 | Runtime audio ordering on gauge finish/skip | blocked | bytecode order captured; no runtime audio capture; next probe instrument PlayManagedSE/StopManagedSEOfOwner timestamps |

## Blockers and next probes

| Blocker | Related | Next probe |
| --- | --- | --- |
| WB_OverkillBonus empty widget tree (CDO only) | U10, H9 | Breakpoint IsFamOverkill return and WB_OverkillBonus visibility; trace ShowOverkillBonus / CS_Battle_Win |
| VictoryCoinMultiplier CDO (+0x54) un-serialized in all 5 levels | U08, H7 | Dump BCS_GameLevelDataAsset CDO +0x54 or breakpoint 0x144ded2b0 and read float |
| AlcoholUpdateEffectDuration FloatInterval un-serialized; getter semantics unknown | U13 | Find/xref GetAlcoholUpdateEffectDuration native target, dump CDO FloatInterval, log return values |
| 30 rule props + 7 modifiers + 6 level fields un-serialized | U07, U11, H6 | Dump CDOs from running game/debugger or reconstruct constructor defaults |
| Rank effective formula scale terms and percentage branch | U19 | Breakpoint 0x144dce7c0 during live rank check; log r12d/xmm6/edi/thresholds; disassemble 0x144dce9d0 callers |
| AdvanceCondition native evaluator + DA_GameLevel_01 LevelIndex default | U15 | Xref AdvanceCondition fields, disassemble evaluator, runtime test partial conditions |
| ResolveRetryButtonText / IsLevelUpOnly bodies | U16 | Locate via WB_GameOver bytecode/vtable refs and disassemble |
| Runtime audio ordering on gauge finish/skip | U20 | Instrument PlayManagedSE/StopManagedSEOfOwner with timestamps, normal vs skip |
| BP_ChobiCommand_AddCoinBattleWin_C graph and BustPlayer RandomBool branches | U14, H10 | Dump/disassemble command bytecode and GA_MainGameState_BustPlayer @3285..@3921 |
| MakeLevelUpParamDiff field wiring + Soul display keys | U04, H4 | Disassemble 0x144e03bf0; match BCS_LevelUpParamDiff fields; find remaining labels |

## Port implementation notes

- Replace any cumulative-table subtraction in level-up logic with the
  per-row summation behaviour of `CalcLevelForXP`; the cumulative table is a
  display/progress artifact (`GetCumulativeXPTable`).
- Store TotalXP raw and compute effective XP via the validated Hard multiplier
  each time; never fold the multiplier into saved XP.
- Treat LP as absolute lives (`LP = MaxLP = row.LP`), with the level-up gain
  clamp `oldLP + max(0, newMaxLP - oldMaxLP)`.
- Overkill margin is inclusive (`excess >= margin`), default margin 10 when
  rule null, minimum 1 when set, and blocked by player status byte +0x120.
- Use the shared coin-gained multiplier step (validated finite/>=0 doubles,
  floor, clamp) for both `CalcVictoryCoinReward` and `CalcDrinkDeckBonus`.
- Display signed bonuses with `MakeSignedNumberText`; do not hardcode "+28".
- For ranks, reproduce `BuildRankThresholds` (including skill 9
  OffsetFromAlcoholMax adding current MaxAlcohol) and keep the effective-rank
  scale/helper residual isolated behind a hook until U19 is runtime-probed.

## Verification

```
vectors: 135/135 passed
dossier: C:\dgps4-a26\repo\analysis\rev\scoring_functions.json
  errors: 0, warnings: 0
exe: verified
  exe sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size=151393064
  function entry-byte matches: 32/32
  image_base=0x140000000 entry_va=0x1467cb628 sections=8
RESULT: PASS
```
