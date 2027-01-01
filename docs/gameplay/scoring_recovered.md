# Scoring, difficulty, rank and result-screen logic — recovered from the shipping exe (p07)

Wave 5 reference documentation. Every formula below was recovered from the original
UE 5.8 shipping executable (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`) and the
cooked data in `analysis/gameplay/extracted/data/`. Reference code lives in
`tools/gameplay/p07_scoring_model.py` (pure Python stdlib), vectors in
`analysis/gameplay/scoring_vectors.json`, machine-readable dossier in
`analysis/gameplay/scoring_recovered.json`, and the deterministic validator in
`tools/gameplay/p07_validate.py`.

This document supersedes clean-room/placeholder scoring behaviour for these areas.
Where a live-runtime or save-schema check has not been performed yet, the item is
marked **partial** with a named blocker in the JSON dossier; no unverified value is
presented as recovered.

## Source of truth

| Artifact | Value |
| --- | --- |
| Exe | `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (IMG base `0x140000000`) |
| Exe SHA-256 | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` |
| Exe size | `151,393,064` bytes |
| `DT_PlayerLevelStatus.json` | `f8f6cfe566181998aec867b567b68f6215801937254f43831a9ef7ce2b0a2ccf` |
| `main_game_rule.json` | `caa7ec3e0222765ec5c56dcf00e5b4e8469c6908a6a65a7bf1e22ebc19c655c7` |
| `game_levels.json` | `d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705` |
| `skill_items.json` | `c5107e1aa0ab4209206c42e9517da2bd078b87597988dbb89df54f6c33e1f215` |
| `key_items.json` | `21b4458288c3a0c121668b9f67ad187f0d654e011d92ae7d6fba69e8d8cbc39e` |

The exe checks in `p07_validate.py --exe` verify SHA-256, size, PE image base,
all 88 `FUNCTION_FINGERPRINTS` entry bytes, and all 14 `EXE_DATA_CHECKS` rodata
ranges directly against the shipping binary.

Helper evidence folded into this deliverable (all on origin, done):

* `origin/agent-14/help-p07` (`6944687`, `reports/helpers/p07-agent-14.md`) — difficulty
  modifiers, victory coin reward/multipliers, rank functions, 18 skill assets, 5 levels.
* `origin/agent-36/help-p07` (`f05b704`, `reports/helpers/p07-agent-36.md`) — level advance,
  key-item grant/return, challenge skip, Chobi game-level condition.
* `origin/agent-56/help-p07` (`306dd40`, `reports/helpers/p07-agent-56.md`) - level-param
  descriptor table, `MakeSignedNumberText`, retry/growth helpers, Overkill widget.
* `agent-45/help-p16` (`reports/helpers/p16-agent-45.md`) - resolved `B_SIGNED_ASNUMBER`:
  traced `MakeSignedNumberText -> FText::AsNumber -> FNumberFormattingOptions::Default ->
  culture formatter -> NumberBuilder` and verified comma grouping for `|N| >= 1000`
  with `tools/rev/p16_agent45_signed_number_exe_probe.py` (static + Unicorn emulation).

## Validation

```powershell
# from repo root
python tools/gameplay/p07_validate.py --emit-vectors   # regenerate scoring_vectors.json
python tools/gameplay/p07_validate.py                  # data + vectors + dossier + constants
python tools/gameplay/p07_validate.py --exe            # + shipping exe fingerprint/byte checks
```

Latest run result (observed):

```text
[data]     hashes 5/5 PASS
[vectors]  476/476 PASS units=30
[dossier]  items 30/30 resolved=18 partial=12 blocked=0 referenced_vectors=476 PASS
[constants] 111/111 PASS
[exe]      sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS
OVERALL PASS

# independent native-exe probe (static + capstone + optional Unicorn emulation)
python tools/rev/p16_agent47_scoring_exe_probe.py --emulate
# [static] descriptor table + 9 fingerprints + 46 tick byte anchors: PASS
# [capstone] 84 insns, anchors 37/37, ret@0x144e762ba=True
# [unicorn] 11 scenarios / 33 ops, failed_ops=0: PASS

# U18 MakeSignedNumberText grouping probe (agent-45, static + Unicorn)
python tools/rev/p16_agent45_signed_number_exe_probe.py --emulate --require-unicorn
# [static] fingerprints 7/7 + byte anchors 54/54 + literals 5/5 + call targets 7/7: PASS
# [unicorn] options_default + formatter_ctor + 13 builder scenarios / 15 ops, failed_ops=0: PASS
```

## H1–H10 hypotheses — recovered resolutions

### H1 — Cumulative XP table (resolved; U01)

`GetCumulativeXPTable` `0x144e0a7b0` prefix-sums rows `1..GetMaxPlayerLevel()` into an
`int32` array. Per row: `XPToThisLevel` for Normal (0); `XPToThisLevelHard` for Hard
(1) when that column is `>= 0`. `ShippingDemoFlag` `0x144480680` (0 in shipping)
forces Normal. Missing row stops the loop. Index `k` is total XP to reach level `k+1`.

* Normal (20 rows): `[0,30,63,100,141,186,236,290,349,413,482,557,637,723,815,913,1018,1129,1247,1372]`
* Hard (20 rows): `[0,33,71,115,165,222,286,357,436,523,619,724,838,962,1096,1241,1397,1564,1743,1934]`
* `rule+0x180` `MaxPlayerLevelOverride > 0` truncates the row count.
* Difficulty is read from the uint8 low byte (`r8b`) only: `0x101`/`0x201` select Hard,
  `0x100`/`0x1ff` select Normal (fix03, exe-emulated).

Vectors: `H1_U01_001..012` (12).

### H2 — Level indexing and maximum (resolved; U02)

* `GetMaxPlayerLevel` `0x144e0b670`: `min(row_count, rule+0x180)` if override `> 0`,
  else `row_count`; null table → `20`. Real table → 20.
* `GetLevelRow` `0x144e0b130`: 1-based lookup; null outside `1..row_count`.
* `CalcLevelForXP` `0x144e07fb0`: sums per-row XP column directly (not the cumulative
  array); returns `max(1, i-1)` at first row `i` where `xp < running_sum`; returns
  `max_level` if all rows cleared; missing table → 1; difficulty is a uint8
  (`movzx`/`r8b`): Hard iff `(difficulty & 0xFF) == 1` (other low bytes behave as Normal).
* Boundaries (real table): Normal `xp 0/29→1, 30/62→2, 63→3, 100→4`; Hard `32→1, 33→2, 70→2, 71→3`.
  Low-byte difficulty: `0x101`/`0x201`/`0x301` are Hard; `0x100`/`0x1ff` are Normal.

Vectors: `H2_U02_001..031` (31).

### H3 — Run XP source / `AddBattleXP` (resolved; U03)

`GetEffectiveTotalXP` (thunk `0x144e0ad70` → impl `0x144e07f00`):

* Difficulty is the uint8 low byte (`movzx ebx, dl` at `0x144e07f17`): Hard iff
  `(difficulty & 0xFF) == 1` and `rule != null`.
* Normal: `max(0, int32(total_xp+0x250))`.
* Hard: `m = f32[rule+0x84]` (`HardModifiers.XPMultiplier`). The exe calls
  `_finite` via `call qword ptr [rip+0x1aea9b3]` at `0x144e07f57` -> IAT
  `0x1468f2910` (`api-ms-win-crt-math-l1-1-0.dll!_finite` on `cvtps2pd(m)`):
  `test eax,eax; je 0x144e07f69` replaces non-finite `+inf`/`-inf`/NaN with
  `1.0f` (`0x146926338`). Otherwise `xorps xmm0,xmm0; comiss xmm6,xmm0; jae`
  (`0x144e07f61`) keeps finite values `>= 0` (including `-0.0`); negative finite
  values fall back to `1.0f`.
* `floor(double(max(0,total_xp)) * double(m))` with `minsd(_, 2147483647.0)` then
  `maxsd(_, 0.0)` and `cvttsd2si`: NaN or `+inf` from finite-multiplier overflow and
  values above `INT_MAX` saturate to `INT_MAX` (fix03: a `+inf` XPMultiplier is
  caught by `_finite` first, so exe `hard_posinf_37/0/-5` = 37/0/0).
* Shipped `main_game_rule.json` omits `XPMultiplier`, so CDO default `1.0f` applies
  (`GetDefaultDifficultyModifiers` `0x144de61c0` → rodata `0x14874f600`: 3 empty TArrays
  + 7 float fields `1.0f`). Shipped Hard therefore grants the same XP as Normal.

`AddBattleXP` `0x144e05570`:

1. Reads and zeroes `RunAlcoholConsumed` (`+0x258`); negative `amount` clamps to 0.
2. Early-out if `amount <= 0` or `DataTable(+0x2d8) == null`: no XP/level change,
   empty param list; one-shot `+0x41a`/`+0xb0` broadcast (payload byte 1) fires only
   if saved run-alcohol was nonzero and the flag was 0.
3. `total64 = sext(total_xp) + sext(amount)`; `total_xp = (total64 < INT_MAX) ? low32 : INT_MAX`
   stored at `+0x250` (no lower clamp; negative results persist). Broadcasts `+0x158`
   dword effective XP immediately.
4. `eff = GetEffectiveTotalXP(...)`; `diff = GetDifficulty` (`0x144e0aad0`, internal -
   the call-site difficulty argument is ignored); `new_level = CalcLevelForXP(eff, diff)`.
5. If `new_level > old_level`: store level at `+0x24c`; `ApplyLevelRow(new_row)`
   (which itself emits `+0xb0`/`+0xa0` in exe order, see H5); LP carry
   `new_lp = max(0, min(new_max_lp, old_lp + max(0, new_max_lp - old_max_lp)))` with
   `+0xc0` event when changed; `MakeLevelUpParamDiff(old_row,new_row)` only when old
   row exists; `+0x148` level-changed event `{old,new}` (even if the new row is null).
6. After the level-up block: if `byte[+0x41a] == 0` set 1 and broadcast `+0xb0` payload
   byte 1 (so level-up with flag 0 emits a trailing `+0xb0` unless ApplyLevelRow already
   consumed the flag).

Vectors: `H3_U03_001..047` (47).

### H4 — `GetLevelParams` / `GetLevelUpParamDiff` (resolved; U04)

Descriptor table `0x14793c9e0`, 4 records × `0x18` bytes (`0x60` total):
`FallbackName` TCHAR* at `+0x00`, `DisplayKey` TCHAR* at `+0x08`, `RowOffset`
uint32 at `+0x10`, padding `+0x14`:

| Entry | Row offset | Fallback VA | Key VA | Localized key | JP fallback |
| --- | --- | --- | --- | --- | --- |
| AlcoholMax | `+0x10` | `0x14793ca40` | `0x14793ca50` | `SYS_05BTN_MNU_020` | 酔い度上限 |
| TrickCount | `+0x14` | `0x14793ca78` | `0x14793ca90` | `SYS_05BTN_MNU_022` | 初期トリック使用可能数 |
| HandLimit | `+0x18` | `0x14793cab8` | `0x14793cac8` | `SYS_05BTN_MNU_023` | 手札上限 |
| LP | `+0x1c` | `0x14793caf0` | `0x14793cb08` | `SYS_05BTN_MNU_021` | 残機（ロウソクの数） |

The LP fallback pointer is `0x14793caf0` (raw qword at `0x14793ca28`;
`p07_scoring_model.LEVEL_PARAM_DESCRIPTORS[3]["fallback_va"]`). `0x14793cae0` is
not a pointer target — it decodes to `U_023`, an interior address of the HandLimit
key string `SYS_05BTN_MNU_023`.

Output element: `ParameterName +0x00` (JP fallback), `DisplayName +0x10` (localized
key, JP fallback), `OldValue +0x20`, `NewValue +0x24`. `SoulCapacity`,
`SoulVariety`, `XP` are not emitted.

* `MakeLevelParamsFromRow` `0x144e03bd0` (flag 0): all 4, old == new.
* `MakeLevelUpParamDiff` `0x144e03bf0`/`0x144e03c10` (flag 1): only changed values.
* `GetDifficultyPreview` `0x144e0abb0`: 12 int32 = level, max_level, effective_xp,
  coin, clamped AlcoholMax, raw LP, raw TrickCount (unclamped — synthetic vector
  observes 9), `max(0,HandLimit)`, and 4 clamped deltas vs level-1 row values.

Vectors: `H4_U04_001..007` (7) + shared U04 vectors (8 total).

### H5 — LP column interpretation (static recovery complete; runtime capture pending `B_RUNTIME_CAPTURE`)

`ApplyLevelRow` `0x144e05e50` (exact order, fix03 verified by real-body emulation):
(1) `new_alcohol_max = max(0, min(rule ? int32[rule+0xf8] : INT_MAX, row.AlcoholMax))`;
if changed store `+0x23c` and if `byte[+0x41a]==0` set 1 and broadcast `+0xb0` payload
byte 1. (2) If `byte[+0x1ec]==0`: `new = CalcCachedAlcohol(state)` (`0x144e07e80`:
`sum = sext(s32[+0x240]) + sext(s32[+0x23c])`; if lookup `0x144e0b870(state)` returns
non-null add `sext(s32[+0x2b0]) + sext(s32[+0x248])`; `cap = rule ? int32[+0xf8] : INT_MAX`
with negative cap clamped to 0; result `max(0, min(sum, cap))` as int32); if
`new != s32[+0x1e8]` store `+0x1e8` and broadcast `+0xa0` pair `{old,new}`.
(3) `+0x248 = +0x244 = row.LP`; `+0x278 = clamp_signed(row.TrickCount, 0, 5)`.
(4) Second check `byte[+0x41a]==0` -> set 1 and broadcast `+0xb0` payload byte 1
(fires when alcohol was unchanged and step 1 did not consume the flag).
(5) `+0x234 = max(0, row.HandLimit)`, `+0x264 = row.SoulCapacity`, `+0x268 = row.SoulVariety`.
SoulCapacity/Variety raw. Level-up carry adds only the max-LP gain (see H3). Real LP
column: rows 1-2 = 0, row 3 = 1, ., row 20 = 3.

Initial LP (`B_LP_START`, recovered by agent-10 from
`analysis/gameplay/p16_agent10_lp_start_evidence.json`): UFunction exec thunk
`0x144d2a650` calls `0x144e13350`, which stores difficulty `+0x254` and calls the
reset/transition core `0x144e106f0`. On a freshly constructed subsystem (ctor
`0x144d11460` via registration thunk `0x144d0f5c0`: level `+0x24c=1`, XP `+0x250=0`,
LP `+0x244=0`, MaxLP `+0x248=0`, difficulty `+0x254=0`, `+0x1b4=0`, `+0x3f0=0`,
`+0x418..+0x41b=0`) the core takes the reset path `0x144e10ca9`: XP = max(0,0) = 0,
`GetEffectiveTotalXP 0x144e0ad70 -> 0x144e07f00` threshold = 0,
`CalcLevelForXP 0x144e07fb0(0, difficulty)` = 1 for Normal and Hard (row 1 cumulative
0 is not > 0; row 2 cumulative 30/33 is), `GetMaxPlayerLevel 0x144e0b670` = 20,
new level = max(1, min(20, 1)) = 1, `GetLevelRow 0x144e0b130(1)` = row 1, then
`ApplyLevelRow` sets LP = MaxLP = row 1 LP = 0. If the DataTable is not yet loaded
(`+0x2d8=0`), level falls back to old `+0x24c=1` and `ApplyLevelRow` is skipped,
leaving constructor LP = MaxLP = 0. No additive base LP constant exists anywhere in
the `StartNewGameWithDifficulty` path. The host mirrors this: `ProgressSnapshot`
defaults `lp = max_lp = 0` (JSON/trace included), the host-only `initial_lp`
field was removed, and `MemoryProgressService::reset_progress_for_new_game` /
`start_new_game_with_difficulty` call `reset_recovered_progress_baseline()`
which reproduces the reset path above: effective difficulty
(`get_difficulty(state, rule, false)`), `total_xp = max(0, xp)`, threshold
`effective_total_xp`, `calc_level_for_xp`, clamp `[1, max_player_level]`, then
`get_level_row` -> `lp = max_lp = row.lp` (row 1-2: 0, 3-5: 1, 6-9: 2,
10-20: 3).

Remaining caveat: static recovery only. Live capture should confirm no external
gameplay code calls `SetLP 0x144e12ae0` after new-game creation (`B_RUNTIME_CAPTURE`).

Vectors: `H5_U05_001..027` (27, incl. 10 CalcCachedAlcohol + 17 ApplyLevelRow
matrix vectors) + agent-10 fresh/level/table vectors in
`p16_agent10_lp_start_evidence.json`.

### H6 — Difficulty effect scope (partial; blockers `B_RULE_UNSERIALIZED`, `B_DIFFICULTY_FINAL_LEVEL`, `B_DIFFICULTY_SAVE`)

`GetDifficulty` `0x144e0aad0`:

```text
if ShippingDemoFlag(0x144480680) != 0: return Normal (0)
if rule != null and int32[rule+0x120] > 1 and state.current_game_level(+0x19c) == int32[rule+0x120]:
    return Hard (1)            # final game level is forced Hard
return byte[state+0x254]       # persisted difficulty selection
```

Shipped `HardModifiers`: `FamAlcoholMaxMultiplier=1.5`,
`FamSkillsIgnoringFamAlcoholCondition=["0006"]`,
`FamSkillComboWeightMultipliers=[{id 0006: 2.0}]`. The 7 scalar modifier fields
(`SpecialDrinkRate`, `DrinkRerollCost`, `FamRuleChangeCost`, `TrickUseCoinCost`,
`SoulCost`, `XPMultiplier`, `FamAlcoholMaxMultiplier`) are all `1.0f` in the CDO
default block (`0x30..0x48`); rule offsets are `+0x70..+0x88`.

Host modelling note: `ProgressSnapshot` carries `current_game_level` (default 1,
first level) and `MemoryProgressService::add_battle_xp` forwards it to
`rec_scoring::add_battle_xp`, so the final-level Hard force (level 5 ==
`Rule::game_level_count()` 5) is applied on the host path even when the stored
difficulty byte is Normal.

`GetDifficultyPreview` fully recovered (H4). Difficulty comparisons mask to the
uint8 low byte (fix03). Live DA CDO dump remains pending.

Vectors: `H6_U06_001..019` (19) + `H6_U07_001..003` (3).

### H7 — Victory/Battle coin reward (resolved; U08)

`CalcVictoryCoinReward` `0x144ded2b0`:

```text
mult = level.VictoryCoinMultiplier (asset +0x54; missing -> 2; negative -> 0)
alc_sum = s32(fam.alcohol(+0x124) + player.alcohol(+0x124))
base = int64(mult) * int64(alc_sum)
if IsFamOverkill(fam, playerStatus, rule):
    base += int64(max(0, rule.OverkillCoinPerAlcohol(+0xf0) or 5)) * int64(excess)
floored = floor_clamp_int32(double(base), 0, INT_MAX)
reward = ApplyCoinGainedMultiplier(floored, this+0x398, this+0x3a0)
```

`ApplyCoinGainedMultiplier` `0x144deb5f0`: `reward <= 0` returned unchanged; each
multiplier is float32 and non-finite/negative → `1.0f`; `z = (double(reward) * double(a))
* double(b)`; `floor(z)`; clamp `[0, 2147483647]`; `cvttsd2si`.

`VictoryCoinMultiplier` CDO = 2 read at `0x144ded330`; all five shipped game levels
omit the field → fallback 2. `IsFamOverkill` `0x144df26b0`; `GetExcessAlcohol`
`0x144daa4d0` = `max(0, alcohol - alcohol_max)`.

Vectors: `H7_U08_001..021` (21).

### H8 — DrinkDeckBonus / "+28" resolution (resolved; U09)

`CalcDrinkDeckBonus` `0x144decde0` iterates played drink components
(`+0x4c` alcohol int32, `+0x48` isSpecial byte tested with `cmp byte ptr [rsi+0x48],0`
at `0x144deceb6`; only the low 8 bits count: 256/512/0x10000 -> 0, 257 -> 1):

```text
sum = Σ alcohol; special = count(isSpecial & 0xFF != 0); same = max multiplicity of an alcohol value
base = sum + 5 * special
base2 = trunc_i32(double(base) * 1.5) if same == 2
        int32(base * 2)               if same == 3
        base                          otherwise
bonus = max(0, base2)
if bonus > 0: bonus = floor(bonus * f32(a) * f32(b)) clamped [0, INT_MAX]
              (non-finite/negative a or b -> 1.0f)
```

Examples: two 3s → 9; three 3s → 18; two 3s + 1 → 10; 5-special + 5 + 9-special → 43;
both special 3s → 24.

`WB_MainGame_DrinkDeckBonus` (23 widgets) displays Base `OutSumAlcohol`, House Special
`5 × OutSpecialDrinkCount`, Type Bonus `x 1.5` / `x 2` for counts 2/3; its coin-bonus
CDO placeholder `+28` is overwritten by `MakeSignedNumberText(OutBonusResult)`.
Challenge bonus SE plays only when `OutSameAlcoholCount == 3`; open-panel SE always.
Labels: `SYS_05BTN_ING_010..013`.

Vectors: `H8_U09_001..015` (15) + shared H8 vectors (16 total).

### H9 — Overkill predicate and `WB_OverkillBonus` (partial; blocker `B_OVERKILL_RUNTIME`)

* `IsFamOverkill` `0x144df26b0`: true iff fam component present, player status
  component present, `excess >= margin`, and `player_status.byte_0x120 == 0`.
  `margin = rule ? max(1, int32[rule+0xec]) : 10`. Strictness is `>=` (not `>`).
* `BCS_OverkillBonusWidget` ctor `0x144d0f480`: `SlideInDuration(+0x470)=0.15`,
  `SlideInOffsetX(+0x474)=-120.0`, `FadeOutDuration(+0x478)=0.2`,
  `BandPosition(+0x450)=[24,200]`, `BandSize(+0x460)=[300,40]`, `BonusText +0x480`.
  CDO serialized: `BandPosition=[36,290]`, `BandSize=[430,34]`, `Font_Heading` 20,
  key `SYS_05BTN_ING_070`.
* Native `OnPaint` `0x144e75a80` builds 4 children (`OverkillRoot`, `OverkillBand`,
  `OverkillBackground`, `OverkillText`); widget tree is empty by design.
* `ShowStart` `0x144e762c0` / `Hide` `0x144e76320` / `SetText` `0x144e76380` /
  `Tick` `0x144e76130`: slide 0.15 s then fade 0.2 s; hide takes priority during slide;
  zero durations complete immediately; show restarts fade. Wrappers
  `ShowOverkillBonus` `0x144d8a290` / `HideOverkillBonus` `0x144d8a200`.
* `Overkill_Tick` `0x144e76130` exact native order (confirmed by disassembly and
  Unicorn real-body emulation in `tools/rev/p16_agent47_scoring_exe_probe.py`):
  prologue calls helper `0x143dd2680` (early-returns when `byte[this+0x2e0]==0`);
  slide byte `+0x4a0` has priority over fade byte `+0x4a1`.
  * Slide: `addss` elapsed (`elapsed = f32(elapsed + dt)`); `comiss dur,0; jbe`
    takes alpha=1.0 when `dur<=0` or `dur` is NaN; otherwise `divss elapsed/dur`,
    `minss xmm,1.0`, `maxss xmm,0.0` (`MINSS`/`MAXSS` return the second operand on
    NaN/unordered, so NaN elapsed/dt clamps to 1.0). `opacity=alpha`;
    `x = f32(offset - f32(offset * alpha))` (`mulss`/`subss`, x86 SSE order);
    `y=0`; `alpha>=1.0` clears only the slide byte (`state_word &= ~0x00FF`).
  * Fade: `addss` elapsed; `divss elapsed/fadeDuration`, `minss 1.0`, `maxss 0.0`
    with **no** duration `<=0` guard (NaN/0 fade duration clamps alpha to 1.0);
    `opacity = f32(saved_opacity - f32(saved_opacity * alpha))` (`mulss`/`subss`);
    translation is interpolated in **double** precision (`cvtps2pd` offset,
    `cvtss2sd` alpha, `subsd`/`mulsd`/`addsd`):
    `x = ((double)offset - saved_x) * double(alpha) + saved_x`,
    `y = saved_y - saved_y * double(alpha)`.
    `alpha>=1.0` clears the fade byte (`state_word &= ~0xFF00`) and tail-jumps
    remove (`vtable+0x2c0`).
  * `Hide` `0x144e76320`: `comiss 0.0,fadeDuration; jb` keeps fade state for NaN
    fade duration (sets `state_word=0x100`, `removed` stays false); ordered
    `fadeDuration<=0` clears the fade byte and calls remove.
  * `SetText` `0x144e76380`: void; only updates `BonusText +0x480` when its
    pointer is non-null.

Unresolved: live overkill win visibility/timeline not captured. Next probe: break
`0x144e762c0` during `CS_EVENT_110_00` and record rendered band + Tick.

Vectors: `H9_U10_001..012` (12) + `H9_U10_101..120` (20) = 32
(`115..120` cover negative dt, NaN slide/fade duration, NaN dt, and non-dyadic
SSE/double translation values).

### H10 — Lose/draw coin handling (partial; blockers `B_BP_BYTECODE`, `B_BUST_BRANCH`, `B_RUNTIME_CAPTURE`)

* `AddCoin` thunk `0x144d1b310` → wrapper `0x144e12810` → `AddCoinHelper` `0x144e12820`:
  `sum64 = signext(coin+delta)` clamped int32 `[INT_MIN,INT_MAX]`; helper clamps to
  `[0, rule+0xe4 MaxCoins or INT_MAX]`. Equal value → no-op. Else store `+0x238`,
  broadcast `+0x40 {old,new}`; `old>0 && new==0` emits `FName COIN_ZERO`
  (`0x14793cbd8`) with AddSaveStat value `1` (`mov r8d,1` at `0x144e128c6`; `SetCoin`
  wrapper `mov r8b,1` at `0x144e12810`); gain-broadcast && `new>old` emits
  `COIN_EARNED` (`0x14793cbf0`) with delta; one-shot `+0x41a`/`+0xb0` once.
* `SetCoin` thunk `0x144d28010` calls same helper with `r8b=1` and raw value as `edx`.
* Scripts: `CS_Battle_Win` exec `[26,53,54,60]` = AddCoinBattleWin, HideCoinUI,
  HideOverkillBonus, ShowLevelUp. `CS_Battle_Draw` exec `[26,30]` = AddCoinBattleWin,
  HideCoinUI then restarts battle. `CS_Battle_Lose` has no decoded result commands.
* `AddCoinBattleWin_C` bytecode: `PopCoinUI → Delay(0.5) → CalcVictoryCoinReward →
  AddCoin(reward) → FinishExecute`.
* `WB_Coin`: `Step = max(1, (abs(Goal-Current)+24)/25)` integer div; Tick clamps Goal
  into `[Current-Step, Current+Step]`; timer 0.02 s; End anim `(0,1,1) PingPong 2.0`;
  gain label `Format("+{value}")`; SE `GainCoins`/`LoseCoins`; `IsLose = Current>Goal`.

Unresolved: `GA_MainGameState_BustPlayer` RandomBool branches not fully traced; full
K2 bytecode cross-check with agent-4 pending.

Vectors: `H10_U14_001..013` (13) + shared H10 vectors (14 total).

## U01–U20 resolutions

| ID | Status | Resolution (see JSON dossier for full evidence) | Vectors | Blockers |
| --- | --- | --- | --- | --- |
| U01 | resolved | `GetCumulativeXPTable` prefix sums as H1; real Normal/Hard tables match | 8 | — |
| U02 | resolved | 1-based indexing, max level 20 / override `rule+0x180`, `CalcLevelForXP` boundaries | 26 | — |
| U03 | resolved | `AddBattleXP` full control flow, run-alcohol consume, LP carry, CDO XP multiplier 1.0 | 28 | `B_DIFFICULTY_FINAL_LEVEL`, `B_RUNTIME_CAPTURE` |
| U04 | resolved | Descriptor table `0x14793c9e0` (4×`0x18`-byte records; LP fallback `0x14793caf0`) and preview 12-int layout | 8 | — |
| U05 | resolved (static) | `ApplyLevelRow` writes raw row.LP to current/max LP; `StartNewGameWithDifficulty` fresh reset -> level 1, LP = MaxLP = row1.LP = 0, no base constant | 5 + agent-10 vectors | `B_RUNTIME_CAPTURE` |
| U06 | resolved | `GetDifficultyPreview` layout + raw enum fallback Normal | 18 | — |
| U07 | resolved | `GetDefaultDifficultyModifiers` block: 3 empty TArrays + 7×`1.0f`; shipped HardModifiers serialized fields | 2 | `B_RULE_UNSERIALIZED` |
| U08 | resolved | Victory coin reward + `ApplyCoinGainedMultiplier`; per-level field missing → 2 | 21 | `B_LEVEL_MULT_RUNTIME`, `B_OVERKILL_RUNTIME`, `B_RUNTIME_CAPTURE` |
| U09 | resolved | `CalcDrinkDeckBonus` formula, tie-break by max multiplicity, multiplier floor | 13 | — |
| U10 | partial | Overkill predicate (`>= max(1,margin)`, status byte 0), widget state machine (exact SSE/double/NaN Tick semantics); live capture pending | 32 | `B_OVERKILL_RUNTIME` |
| U11 | partial | Rule ctor core defaults recovered (InitialCoins 300, MaxCoins 999, margin 10, per-alcohol 5, InitialAlcoholMax 14, MaxAlcoholMax 99, GameLevelDatas 5, MaxPlayerLevelOverride 0) | 3 | `B_RULE_UNSERIALIZED` |
| U12 | partial | `WB_Coin` Step/Tick clamp algebra + timer/SE; End PingPong 2.0 intent unverified live | 10 | `B_COIN_END_SEMANTIC` |
| U13 | partial | `CountUpPlayRate = CountUpLength * EndTime / Duration` fallback 1.0; duration source un-serialized | 1 | `B_BOARD_DURATION` |
| U14 | partial | AddCoin/SetCoin helper, event scripts, `AddCoinBattleWin_C` bytecode; BustPlayer/K2 cross-check pending | 14 | `B_BP_BYTECODE`, `B_BUST_BRANCH`, `B_RUNTIME_CAPTURE` |
| U15 | resolved | AdvanceCondition, TryAdvance/SetCurrentGameLevel, key-item loss/return, challenge skip, Chobi ops, round data | 109 | — |
| U16 | partial | Retry text resolve, `IsLevelUpOnly` byte `+0x328`, retry options precedence (F6 re-probe: exact `+0x3f0 == 1`, `+0x1b7` before `+0x1d4`/`+0x1b5`), setup/notify/apply growth; `ShowGrowthScreenLeftOnly` body unresolved; F6 producer writers statically pinned (`+0x3f0` only writer `0x144e134b7`, reset/prepare/delete writers, 16-case post-reset outcome table), live writer timing pending | 39 | `B_RETRY_OPTION_BYTES`, `B_SHOW_GROWTH_LEFT` |
| U17 | partial | `GetDifficulty` reads state `+0x254`, final level forces Hard, demo forces Normal; save writer unresolved | 8 | `B_DIFFICULTY_SAVE`, `B_DIFFICULTY_FINAL_LEVEL` |
| U18 | resolved | `MakeSignedNumberText` format `{0}{1}{2}` + sign/prefix/`AsNumber(abs)`; default `FNumberFormattingOptions::Default` (`UseGrouping=1`) groups with `,` every 3 digits for `|N| >= 1000` (`+1,234`, `-2,147,483,648`) | 10 | - |
| U19 | partial | Rank thresholds/effective rank/required alcohol/skill-map ops; `RankAdjustmentHelper` soul writer and percent branch unresolved | 70 | `B_RANK_HELPER`, `B_RANK_PERCENT_BRANCH` |
| U20 | partial | Gauge audio bytecode order and delegates; live playback order untested | 1 | `B_AUDIO_ORDER`, `B_RUNTIME_CAPTURE` |

Additional recovered detail:

* **U18** - `MakeSignedNumberText` `0x144e57270` calls `FText::AsNumber` `0x1411f23c0`
  with `Options=nullptr` (`r8d=0` at `0x144e572ae`) and an empty `TargetCulture`.
  AsNumber copies the formatter's default `FNumberFormattingOptions` from `+0x8c`
  (`FNumberFormattingOptions::Default` `0x1411e52f0`: `UseGrouping=1`,
  `MinIntegralDigits=1`, `MaxIntegralDigits=324`, `MaxFractionalDigits=3`;
  formatter ctor `0x1411b7960`). The default en/invariant culture formatter init
  (`0x1411c10f0`) falls back to group separator `','` (`0x2c` at `0x1411c14ad`)
  with primary/secondary group size 3 (`0x1411c1554`/`0x1411c1571`), and
  `NumberFormatter` `0x1411cc9f0` forwards grouping to `NumberBuilder`
  `0x1411ccb50`, which inserts the separator every 3 digits (`999` -> `999`,
  `1000` -> `1,000`, `1234` -> `1,234`, `-2147483648` -> `-2,147,483,648`).
  Verified by static anchors/call targets and Unicorn emulation of the real
  options/formatter/builder bodies with `tools/rev/p16_agent45_signed_number_exe_probe.py`;
  evidence JSON `analysis/gameplay/p16_agent45_signed_number_probe.json`.
* **U15** - `EvaluateAdvanceCondition` `0x144e2e820` requires `bEnabled`, script
  approval when `bRequireScriptApproval`, `winCount + (clearedRoundIndex < roundIndex ? 1 : 0)
  + extraWins >= RequiredLevelWinCount`, and all `RequiredKeyItems` owned. Real levels:
  L1 `KEY_SILVER` win 0; L2 `KEY_GOLD`; L3 approval + `KEY_GODDESS_FRAGMENT` + 3 wins
  (starting L3 removes `KEY_SILVER`/`KEY_GOLD` and winning L3 returns both at win 3);
  L4 3 wins; L5 99 wins with 99 rounds (last round Internal 12/FamTable 3/alcohol 258/
  reroll 60). `ReturnKeyItemOnCurrentWin` `0x144e35a30` queues pending return (+0xe8)
  and returns 1 even when `GrantKeyItem` is refused on the final level of a multi-level
  run. Chobi condition `0x144d91970`: op 0 eq, 1 ne, 2 lt, 3 le, 4 gt, 5 ge, others false.
  `ChallengeSkipLookup` `0x144e0a690` binary-searches `ChallengeSkipOptions`; real L5
  has none, so challenge skip always fails. `AdvanceChallengeRounds` command default
  count 5.
* **U16** — `ResolveRetryButtonText` `0x144e65ec0`: hide byte `+0x340` → empty; non-empty
  override `+0x330` → override; else default arg. `IsLevelUpOnly` `0x144d23aa0` tests
  only low byte of `+0x328`; setter preserves upper bytes and stores retry text at
  `+0x330`. `ShowGrowthScreen` `0x144d86f30` sets IsLevelUpOnly=0; `ShowLevelUp`
  `0x144d890b0` sets =1. `GetRetryOpenLevelOptions` `0x144e65a70` (F6 re-verified from the original Shipping
  exe by `tools/parity/fix12_agent22_retry_open_level_options.py`, evidence
  `reports/evidence/fix12/agent22/retry_open_level_options_probe.json` + disasm):
  no GI (call `0x143d87310`) or no subsystem (`0x144da8e20`) → `From=NewGame?`;
  `ChallengeCheck` (`0x144e0c370`: `byte[+0x3f0] == 1` exactly, demo flag
  `0x144480680` = `32 c0 c3` false in Shipping) → `""`; byte `+0x1b7` →
  `From=Continue?` (checked **before** `+0x1d4`/`+0x1b5`, so continue wins over
  them); byte `+0x1d4` or `+0x1b5` → `""`; else `From=NewGame?`. Literals
  `From=Continue?` at `0x14793e968` and `From=NewGame?` at `0x14793e988`. Truth
  table over `(subsystem_present, challenge, continue, +0x1d4, +0x1b5)`:
  `From=NewGame?` 17, `From=Continue?` 4, `""` 11. The host policy now evaluates
  the recovered precedence via `SessionContext::retry_*` mirrors.
  Writer side (F6 producer probe `tools/parity/fix12_agent40_retry_writers_probe.py`,
  evidence `reports/evidence/fix12/agent-40/retry_writers_probe.json` + disasm):
  `.rdata` name/pointer entries pin `AsyncSaveData` `0x144d1c540` → stub
  `0x144e06500` → impl `0x144e06510`, `DeleteSaveData` `0x144d1d8a0` →
  `0x144e09660`, `PrepareChallengeContinueFromTitle` `0x144d26330` →
  `0x144e0df20`, `PrepareChallengeNewGameFromTitle`/`StartChallengeFromTitle`
  `0x144d26360` → `0x144e0e010`, `PrepareNormalContinueFromTitle` `0x144d26390`
  → `0x144e0e300`, `ResetProgressForNewGame` `0x144d273e0` → `0x144e106f0`.
  `byte[+0x3f0]` has a single pinned writer `0x144e134b7`
  (`mov byte[rbx+0x3f0],bpl`, same-value short circuit at `0x144e13444`, exact
  3 direct xrefs: `0x144e0dfe8`/`0x144e0e049` call with `dl=1`,
  `0x144e0e3c5` tail-jmps with `dl=0`). `ResetProgressForNewGame` never writes
  `+0x3f0`; its challenge branch (`+0x3f0 == 1`) tail-jumps to `0x144e0e970`
  and (guard `+0x419 == 0` + progress object present) clears
  `+0x1b0..+0x1b7/+0x1b8/+0x1c0/+0x1c8/+0x1d4/+0x41c` then sets `+0x1d4=1`
  (`""`); the generic reset clears `+0x1d4/+0x1b5/+0x1b7` and ends in
  `From=NewGame?` unless `+0x1b4 != 0` (→ `+0x1b5=1`, `""`), `+0x1b0 != 0`
  (helper `0x144e0e090` bounds ok → `+0x1d4=1`, `""`; bounds fail → prior
  flags kept), or the continue tag path (`+0x1b6 != 0` and `qword[+0x1c8] != 0`
  and `(tag & 0x10200000) == 0` → `word[+0x1b6]=0x0100`, `+0x1b7=1`,
  `From=Continue?`). Flag-like writes inside Reset/AsyncSaveData chunkB target
  `[subsystem+0x3d8]` (progress object) or `0x144e09c70()` and are recorded
  separately as non-subsystem decoys. 16-case post-reset outcome table: `""` 8,
  `From=NewGame?` 6, `From=Continue?` 2. Gameplay names/meaning for
  `+0x1b0/+0x1b4/+0x1b6/+0x1c8` remain unassigned; live writer timing stays
  under `B_RUNTIME_CAPTURE`.
  `ApplyGameOverGrowth` `0x144e05ce0` returns status `+0x2c=0x80`, `+0x30=-1`, sets `+0x41c=1`.
* **U19** — `BuildRankThresholds` `0x144dcfc10`: fixed arrays cumulative-maxed and
  padded by repeating the last value; empty + non-percent duplicates `RequiredAlcohol
  (+0x84)` four times with no clamp; empty + percent uses
  `-(cvtss2si(-0.5f - f32(f32(max*0.02f)*base)) >> 1)` broadcast 4×. Real item 1
  thresholds `[1,13,25,37]`; item 9 mode offset `[-4,-3,-2,-1]+maxAlcohol` → `[16,17,18,19]`
  at max 20. Shared requirement formula: `prod=f32(thr*2*scale);
  x=f32(-0.5f-prod); raw=cvtss2si(x); req=base-(raw>>1); if adj!=0 req=max(0,req+adj)`.
  `GetEffectiveTrickRank` `0x144dce5f0` returns stored rank when this/item/owner/main/
  player missing or for Fam skills (unclamped); otherwise clamps stored to `[0,3]` and
  returns the highest rank whose scaled requirement `<= currentAlcohol`. Fam-skill
  passthrough and offset/scale/sign-base branches are vector-tested.
* **U20** — Gauge bytecode order: `ExpGauge_Loop` SE @378, finish `StopManagedSEOfOwner`
  @968, `ExpGauge_Stop` @1044, level-up animation @1523, `LevelUp` SE @1608,
  `LevelCountUp` SE @1714; skip path @3478 plays `LevelCountUp` then `LevelUp`.

## Result-screen composition and flow

* **Native show flows** — `ShowGrowthScreen` `0x144d86f30` sets IsLevelUpOnly=0 and
  builds `WB_GameOver`; `ShowLevelUp` `0x144d890b0` sets IsLevelUpOnly=1 and shows
  `WB_LevelUpOk` (HelpNavKind=Level). `WB_GameOver_Gauge` delegates `OnFinishUpdate`/
  `OnLevelUp`, animation `LevelUp_INST`; `WB_GameOver` skip button `OnSkipRequested`.
* **`WB_Choise`** — created by `WB_GameOver` with `UseMoney=false`; title
  `SYS_05BTN_END_000`; retry text `ResolveRetryButtonText(SYS_05BTN_TTL_000)`;
  callbacks left=Title, right=Retry; coin gating only checks `GetCoin() < UseMoneyCount`
  for disable, no deduction.
* **Battle result scripts** — Win: `AddCoinBattleWin`, `HideCoinUI`, `HideOverkillBonus`,
  `ShowLevelUp`. Draw: `AddCoinBattleWin`, `HideCoinUI` then restart. Lose: no result
  commands. Event battles `CS_EVENT_010_00` (AddCoinBattleWin, HideCoinUI,
  HideOverkillBonus, HideCoinUI, ShowLevelUp), `CS_EVENT_110_00`
  (ShowOverkillBonus `SYS_05BTN_ING_070`, AddCoinBattleWin), `CS_EVENT_100_00`
  (ShowGrowthScreen `SYS_05BTN_END_020`), challenge/end screens
  (`ShowGrowthScreenLeftOnly` at exec 74/105 — body blocked).
* **WB_Coin** — `Step=max(1,(abs(Goal-Current)+24)/25)`, tick clamps Goal into
  `[Current-Step, Current+Step]`, 0.02 s timer, End `(0,1,1)` PingPong 2.0, gain label
  `+{value}`, SE GainCoins/LoseCoins.
* **Score widget data** — `WB_MainGame_Board_Score` `CountUpPlayRate =
  CountUpLength * EndTime / Duration` (fallback 1.0).
* **Hand check** — `BCS_StatusCheckButton::HandleClicked` `0x144e88f00`: phase byte
  `+0x338 == 3` → `OpenHandCheck` `0x144e8d6a0`, else `OpenStatusCheck` `0x144e8e1b0`;
  `IsHandCheckAvailable` `0x144e8d380`.

## Open blockers (15) and next probes

The JSON dossier embeds the full catalog with `title` and `next_probe` matching
`p07_scoring_model.BLOCKERS`. Summary:

| Blocker | Area | Next probe |
| --- | --- | --- |
| `B_OVERKILL_RUNTIME` | H9/U10 | Breakpoint `Overkill_ShowStart 0x144e762c0` during `CS_EVENT_110_00`; capture band + Tick timeline |
| `B_LEVEL_MULT_RUNTIME` | H7/U08 | Breakpoint `0x144ded330` on live win; log `eax` per level |
| `B_RULE_UNSERIALIZED` | H6/U07/U11 | Dump live `DA_MainGameRule` CDO via reflection/debugger |
| `B_BOARD_DURATION` | U13 | Locate `AlcoholUpdateEffectDuration` getter/CDO and break `CountUpPlayRate` write |
| `B_RANK_HELPER` | U19 | Watchpoint `SoulSubsystem+0x2bc` during rank check; find writer |
| `B_RANK_PERCENT_BRANCH` | U19 | Load synthetic skill with empty array + percent=1 and compare live rank |
| `B_SHOW_GROWTH_LEFT` | U16 | Resolve slot-84 exec thunk for `ShowGrowthScreenLeftOnly` and decompile |
| `B_BP_BYTECODE` | H10/U14 | Cross-check K2 bytecode with agent-4 extraction when pushed |
| `B_RUNTIME_CAPTURE` | cross-cutting | Integrate agent-24 live before/after save + result capture |
| `B_AUDIO_ORDER` | U20 | Instrument `PlayManagedSE`/`StopManagedSEOfOwner` timestamps on finish/skip |
| `B_DIFFICULTY_FINAL_LEVEL` | H3/H6/U17 | Live save at level 5 Normal: break `GetDifficulty 0x144e0aad0`, expect return 1 |
| `B_RETRY_OPTION_BYTES` | U16 | Writers statically pinned by `tools/parity/fix12_agent40_retry_writers_probe.py` (only `+0x3f0` writer `0x144e134b7`, reset/prepare/delete writers, 16-case post-reset outcome table); remaining: live log of writer hits at each result (`B_RUNTIME_CAPTURE`) |
| `B_BUST_BRANCH` | H10/U14 | Decode `GA_MainGameState_BustPlayer` @3285..@3921 and correlate RandomBool outcomes |
| `B_DIFFICULTY_SAVE` | H6/U17 | Decompile save/load writer; diff live save after Normal→Hard switch |
| `B_COIN_END_SEMANTIC` | U12 | Trigger coin change live; record `WB_Coin` PingPong End visibility |


Resolved statically since the earlier draft: `B_LP_START` (H5/U05) —
`StartNewGameWithDifficulty` fresh reset yields level 1, LP = MaxLP = row 1 LP = 0
(`analysis/gameplay/p16_agent10_lp_start_evidence.json`); the remaining live check is
folded into `B_RUNTIME_CAPTURE`.

Runtime/console PASS is **not** claimed for any item above; all statements are
static exe/data evidence plus deterministic model vectors unless explicitly labeled
live-captured (none are, in this owner deliverable).
