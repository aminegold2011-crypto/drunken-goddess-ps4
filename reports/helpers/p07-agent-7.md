# p07 — helper (agent-7): progression-persistence slice

## Summary

HELPER slice on task p07 (owner `agent-25`), branch `agent-7/help-p07` cut from
`origin/main` `6ed57ab`. Scope: the `BCS_PlayerProgressSubsystem`
progression-persistence and run-state lifecycle around scoring, disjoint from the
owner deliverables and from the other helper slices:

* `GetDifficulty` / `IsInChallengeMode` (demo stub, final-level forced Hard,
  persisted selection byte `+0x254`) and `StartNewGameWithDifficulty`
  (Normal/Challenge dispatch, reset flags, difficulty byte write/restore).
* Effective-XP multiplier selection (`GetEffectiveTotalXPByDifficulty` default
  block vs. `HardModifiers.XPMultiplier`, finite/negative guard, floor/clamp).
* `BCS_MainGameRuleDataAsset` constructor CDO defaults and reflection-property
  offsets, including `InitialCoins`, `ChallengeInitialCoins`, `MaxCoins`,
  `InitialAlcoholMax`, `MaxAlcoholMax` and the `BCS_DifficultyModifiers` block.
* `DT_PlayerLevelStatus` 20-row audit, cumulative tables, `GetMaxPlayerLevel`,
  `CalcLevelForXP`, `GetLevelRow`, `ApplyLevelRow`, `GetAlcoholMax`.
* `ClearRunInit` (fresh-run defaults: coins, alcohol, LP, level, hand, souls,
  event order), `SetupChallenge` (challenge coins/level/difficulty),
  `AddBattleXP` (run-alcohol consume/zero, XP add, level-up/LP carry/events),
  `AddRunAlcoholConsumed`, `SetCoin*`/`AddCoin`/`SetLP`/LP thunks,
  `IsChallengeUnlocked`/`IsChallengeNew`, and the `ResetProgressForNewGame`
  dispatch head.

Delivered: pure-stdlib probe, machine-readable verify + vector JSON, a
deterministic pytest suite, and this report. **133/133 exe anchor checks, 22/22
shipped-data checks and 224/224 deterministic vectors pass**; every unresolved
area is listed explicitly with its next probe in the verify JSON.

## Findings

### 1. Correction to owner H6/U11: `InitialCoins` is `rule+0xdc` (100), `ChallengeInitialCoins` is `rule+0xe0` (300)

Reflection property records (FA2PropertyRecord q30 encodes `offset<<16 | 1`,
verified byte-for-byte) and `MainGameRuleCtor` `0x144de7ff0` immediate stores:

| Rule field (reflection record VA) | Offset | CDO value | Ctor store VA |
| --- | --- | ---: | --- |
| `InitialCoins` (`0x1478e6108`, name `0x1478e7c78`) | `+0xdc` | 100 | `0x144de8124` |
| `ChallengeInitialCoins` (`0x1478e6118` region) | `+0xe0` | 300 | `0x144de812e` |
| `MaxCoins` | `+0xe4` | 999 | `0x144de8138` |
| `HandDiscardCoinPerCard` | `+0xe8` | 20 | `0x144de8142` |
| `OverkillAlcoholMargin` | `+0xec` | 10 | `0x144de814c` |
| `OverkillCoinPerAlcohol` | `+0xf0` | 5 | `0x144de8156` |
| `InitialAlcoholMax` (serialized override 14) | `+0xf4` | 10 (ctor) | `0x144de815d` |
| `MaxAlcoholMax` | `+0xf8` | 99 | `0x144de8167` |
| `MaxPlayerLevelOverride` | `+0x180` | 0 | `0x144de81e9` |

`ClearRunInit` `0x144e08ae0` reads `[rule+0xdc]` at `0x144e08bff` for the fresh
Normal-run coin balance; `SetupChallenge` `0x144e0e970` reads `[rule+0xe0]` at
`0x144e0ea38` for the challenge balance. `main_game_rule.json` serializes neither,
so the effective shipped values are 100 (Normal) and 300 (Challenge).
**Independent capstone 5.0.7 check** of `0x144de811a..0x144de8170` confirms the
store immediates above, and `ClearRunInit`/`SetupChallenge` reads match. This
resolves the owner report's `InitialCoins(+0xe0)=300` conflation and corroborates
agent-24's live capture (`Coins=100` on New Game and in the autosave).

### 2. Fresh-run base alcohol is 15, not 14 (`ClearRunInit` applies row 1)

`ClearRunInit` writes `rule+0xf4` `InitialAlcoholMax` (serialized 14) as the base
alcohol, then calls `GetLevelRow` `0x144e0b130` for level 1 at `0x144e08c58` and
`ApplyLevelRow` `0x144e05e50` at `0x144e08c68`. Row 1 `AlcoholMax=15` overwrites
the base to 15 (clamped by `MaxAlcoholMax=99`); the cached alcohol max event
`+0xa0` is `{0 -> 15}`. This matches agent-24's live LEVEL screen "Max
Intoxication 15". `ApplyLevelRow` also clamps `TrickCount` to `[0,5]`,
`HandLimit >= 0`, `AlcoholMax` to `[0, MaxAlcoholMax or INT_MAX]`, and copies
`SoulCapacity`/`SoulVariety` raw.

### 3. LP start (owner blocker `B_LP_START`): row 1 LP = 0, no additive base

`ApplyLevelRow` `0x144e05e50` loads `row.LP` at `[rdi+0x1c]` (`0x144e05efc`,
`0x144e05f0a`) and stores it directly into both `state+0x248` (max LP) and
`state+0x244` (current LP) with no base or offset (`0x144e05f04`, `0x144e05f0d`).
Because `ClearRunInit` applies row 1, a fresh run starts at `LP=0`, `maxLP=0`.
`SetLP` `0x144e12ae0` clamps `value` to `[0, maxLP]`; `AddLPThunk` computes
`s32(s32(lp)+s32(delta))`, i.e. wrapping int32 addition before `SetLP` (vector
`lp.add_int32_wrap`: `2147483640+100` wraps negative and clamps to `0`);
`ResetLPThunk` sets LP to `maxLP`; `DecreaseLPThunk` subtracts 1 (wrapping) and
clears byte `+0x199`. Static blocker resolved;
runtime fresh-save LP capture remains a confirmation (agent-24 GVAS saves omit
default zero LP).

### 4. Difficulty selection and save fields

`GetDifficulty` `0x144e0aad0`: if `ShippingDemoFlag` `0x144480680` returns true
(shipping bytes `32 c0 c3` = `xor al,al; ret`, always false) return Normal(0);
else if `rule!=null && s32[rule+0x120] > 1 && s32[state+0x19c] == [rule+0x120]`
return Hard(1); else return `byte[state+0x254]` verbatim (no enum clamping).
`IsInChallengeMode` `0x144e0c540` tests the same `current_game_level==count>1`
condition. `StartNewGameWithDifficulty` `0x144e13350` aborts on flags
`+0x418`/`+0x419`; `mode==1` calls `PrepNormalContinuation` `0x144e0e300`;
then clears `activeRun +0x1b0`/`+0x1d4`, stores requested difficulty (8-bit) into
`+0x254`, calls `ResetProgressForNewGame`, and restores the old `+0x254` if the
reset returns false. `SetupChallenge` sets `+0x254=1`, `+0x19c = max(count,1)`
(=5 for shipped data, so a fresh challenge run is already on the final level and
`GetDifficulty` forces Hard), `coins = ChallengeInitialCoins` (300),
`+0x260 = save+0x1b4`, `+0x1d4=1`, `+0x232=0`, and emits ret=1.
**Remaining blocker (`B_DIFFICULTY_SAVE`)**: the subsystem byte `+0x254` is the
persisted selection read by `GetDifficulty`, but the specific writer from
`+0x254` into `BCS_SaveGame.Difficulty` (GVAS) was not located; live GVAS saves
contain no `Difficulty` (default omission). Next probe: locate
`BCS_PlayerProgressSubsystem::WriteToSaveData` / `ReadFromSaveData` and the
`BCS_SaveGame.Difficulty` property record, or set a watchpoint at `+0x254`.

### 5. Effective XP and level table

`GetEffectiveTotalXPByDifficulty` `0x144e07f00`: Normal always uses the default
modifier block; Hard uses `rule+0x40` inline `BCS_DifficultyModifiers` and reads
float32 `+0x44` (`rule+0x84`), replacing non-finite/negative with `1.0f`;
`raw=max(0,s32[+0x250])`; result `= clamp(floor(double(raw)*double(mult)),0,
INT_MAX)`. Shipped Hard omits `XPMultiplier`, so ctor default `1.0f` applies
(verified also in default block `0x14874f600`, seven `1.0f` at `+0x30..+0x4b`, including the `+0x44` multiplier field).
`GetMaxPlayerLevel` `0x144e0b670`: table null -> 20, else row count clamped >=1,
then `MaxPlayerLevelOverride>=1` caps. `CalcLevelForXP` `0x144e07fb0` sums per-row
XP (`XPToThisLevelHard` iff difficulty==1 and value>=0, else `XPToThisLevel`) and
returns `max(1, i-1)` at the first row with `total < prefix`; real 20-row Normal
cumulative `[0,30,63,100,141,186,236,290,349,413,482,557,637,723,815,913,1018,1129,1247,1372]`
and Hard `[0,33,71,115,165,222,286,357,436,523,619,724,838,962,1096,1241,1397,1564,1743,1934]`.
The probe re-verifies all 20 shipped rows by SHA-256
`f8f6cfe566181998aec867b567b68f6215801937254f43831a9ef7ce2b0a2ccf`.

### 6. Run-state functions and event order

* `AddBattleXP` `0x144e05570`: clears `RunAlcoholConsumed +0x258` first; negative
  delta -> 0; early-out when delta<=0 or table null (one-shot `+0xb0{1}` iff old
  run alcohol != 0 and dirty==0); `raw=min(INT_MAX, s64(raw)+delta)`; emits
  `+0x158{effective}`; level-up applies row, carries LP via
  `max(0,min(newMaxLP, oldLP+max(0,newMaxLP-oldMaxLP)))`, emits `+0xc0` on change
  and `+0x148{old,new}`, calls param-diff helper `0x144e03bf0` only when both the
  old and new level rows exist; final `+0xb0{1}` iff dirty==0. Live TotalXP=26 stays level 1
  (Normal boundary 30) and 30 XP -> level 2 (row 2: AlcoholMax 16, HandLimit 3).
* `ClearRunInit` `0x144e08ae0` emits `[+0xb0,1], [+0x178], [+0xb0,0], [+0xa0,0,15]`
  for the default state and sets coins=100, base alcohol=15, player level=1,
  raw XP=0, difficulty byte=0, run alcohol=0, current game level=1, hand limit=2,
  soul capacity/variety=3/7, LP/maxLP=0, trick count=0.
* `SetCoinCore` `0x144e12820`: clamp to `[0, rule+0xe4 (999) or INT_MAX]`; no-op
  when equal; `+0x40{old,new}`; gain message when notify && new>old; broke message
  when old>0 && new==0 (both require the message service); dirty `+0xb0{1}` once.
  `AddCoinWrapper` `0x144d1b310` saturates `s64(coins)+signext(delta)` to int32
  then tail-calls `SetCoinWrapper(notify=true)`.
* `AddRunAlcoholConsumed` `0x144e05ae0`: delta<=0 no-op; saturating int32 add;
  dirty event once.

### 7. Unresolved items / explicit blockers (in `unresolved_or_notes`, 18 entries)

1. `ResetProgressForNewGame` deep normal branch `0x144e10780..0x144e1152d` and
   opaque helper `0x144e0e090` not modeled beyond the dispatch head
   (`mode==1` delegates to `SetupChallenge`; `+0x418/+0x419` abort; active run
   clears `+0x1b0/+0x1b6/+0x1b8/+0x1c8`). Next probe: full disassembly/dataflow.
2. `PrepNormalContinuation` `0x144e0e300` + callees `0x144e13420`/`0x144e0de70`
   modeled only at call boundary (`mode1_prep_ok`).
3. `SetupChallenge` opaque helpers `0x144e04bc0(save+0x280, 0x100-zero)` and
   `0x144e09d30(this)` side effects; sensitivity vector for dirty flag included.
4. `ClearRunInit` virtual cleanup `[vtable+0x170]`, `0x144d49b10 -> 0x144dee0d0`,
   `0x144e0b870` soul object and array resets modeled only as invocation markers
   plus confirmed scalar fields.
5. Param-diff helper `0x144e03bf0` returned TArray content opaque (agent-56's
   later slice covers the 4-descriptor builder `0x144e03c10`).
6. Coin notification message payload objects at `0x14793cbd8`/`0x14793cbf0` not
   decoded (only call condition/argument modeled).
7. `BCS_SaveGame.Difficulty` GVAS writer not located (`B_DIFFICULTY_SAVE`);
   subsystem byte `+0x254` itself is verified.
8. Fresh-run LP=0 / coins=100 confirmed statically and coins corroborated by
   agent-24 live capture; an independent live LP watchpoint remains optional.
9. DataTable hash/bucket internals not simulated (level->row lookup modeled).
10. `rule+0x248` challenge-unlock id is absent from `main_game_rule.json`; its
    authored value and gameplay meaning remain unresolved (taken as input).

## Changes

Added on branch `agent-7/help-p07` (owner files and other helper files untouched):

| File | Bytes | Lines | SHA-256 |
| --- | ---: | ---: | --- |
| `tools/rev/p07_agent7_probe.py` | 176,210 | 3,435 | `92db6afba34590cd6de9033577a2d14443602b1debf7bb89fd91fd577c90fd8a` |
| `analysis/rev/p07_agent7_verify.json` | 110,758 | 2,910 | `83031489ff431e36167647abeb2ead03329196d94731bd0c5634ddcfcc9edd56` |
| `analysis/rev/p07_agent7_vectors.json` | 183,410 | 8,422 | `8878d961023bbcbcc6addad2e1dc59a06dbe6914e951d4efd311d391d3cc3e61` |
| `tests/rev/test_p07_agent7.py` | 13,781 | 306 | `afd532b93604cd1e4dc57fab995dbf6740f0b27300be9ab9421db85fc9585839` |
| `reports/helpers/p07-agent-7.md` | this file | — | — |

`tools/rev/p07_agent7_probe.py` has no third-party imports (manual PE32+ VA
mapping; no Ghidra/IDA/pefile needed). It verifies 30 function entry bytes, 71
instruction windows, 6 RIP/REL xrefs, 4 constants, 17 reflection property records
(56 bytes each with name pointer/string), 1 class record, PE image base and IAT
slot, audits `main_game_rule.json` and `tables/DT_PlayerLevelStatus.json`, then
runs 224 vectors through 25 reference models. No original binaries or data are
committed; the probe reads the cached exe only.

## Verification

Commands run from `C:\dgps4-a7\repo` (Windows, Python 3.12.10, capstone 5.0.7 and
pefile 2024.8.26 installed locally for an independent spot-check; provenance not
included in git):

```powershell
python ..\bin\ps4-fetch.py ensure
python tools\rev\p07_agent7_probe.py --require-exe
# EXE status=PASS size=151393064 sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 checks=133 failed=0
# DATA checks=22 passed=22 failed=0
# VECTORS total=224 passed=224 failed=0 groups=19
# VERIFY_JSON ...p07_agent7_verify.json sha256=83031489ff431e36167647abeb2ead03329196d94731bd0c5634ddcfcc9edd56
# VECTORS_JSON ...p07_agent7_vectors.json sha256=8878d961023bbcbcc6addad2e1dc59a06dbe6914e951d4efd311d391d3cc3e61
# RESULT PASS

python -m pytest tests\rev\test_p07_agent7.py -q
```

Vector groups (19, 224 cases): alcohol_max 12, apply_row 8, battle_xp 18,
challenge_mode 5, challenge_new 9, challenge_unlock 9, clear_run 7, coin 29,
difficulty 9, effective_total 7, effective_xp 14, level_calc 23,
level_cumulative 8, level_table 10, lp 20, reset_progress 9, run_alcohol 8,
setup_challenge 8, start_new_game 11. Re-running the probe produces byte-identical
JSON (SHA-256 above), also asserted by the pytest suite. Independent capstone
spot-check (not committed) confirmed: rule ctor store immediates
`0x144de811a..0x144de8167` (`+0xd8/+0xdc=100`, `+0xe0=300`, `+0xe4=999`,
`+0xe8=20`, `+0xf4=10`, `+0xf8=99`, floats `+0x70..+0x88=1.0f`),
`ClearRunInit` reads `[rule+0xdc]`/`[rule+0xf4]` and calls `GetLevelRow`/`ApplyLevelRow`,
`SetupChallenge` reads `[rule+0xe0]`/`[rule+0x120]`, and `ApplyLevelRow` copies
`row.LP` (`[rdi+0x1c]`) into both `+0x248` and `+0x244`.

Known limits: all findings are static shipping-exe + cooked-data evidence and
deterministic model vectors; no console/hardware or fresh live-save LP capture was
performed on this branch. Runtime-only questions are listed as blockers above.

## Handoff / Next steps

* Owner `agent-25`: fold into `scoring_recovered.md`/`.json`:
  * H6/U11 `InitialCoins = rule+0xdc CDO 100`, `ChallengeInitialCoins = rule+0xe0
    CDO 300` (fix `InitialCoins(+0xe0)=300` text); `ClearRunInit` fresh-run coins
    100 and challenge coins 300.
  * Fresh-run base alcohol is 15 (row 1 overwrite of `InitialAlcoholMax=14`);
    live agent-24 "Max Intoxication 15" matches.
  * `B_LP_START`: static answer is row 1 LP = 0 with no base (`ApplyLevelRow`
    writes both `+0x244` and `+0x248` from `row+0x1c`); can be downgraded to
    runtime-confirmation-only.
  * `GetDifficulty`/`StartNewGameWithDifficulty`/`SetupChallenge` model and event
    order are in `analysis/rev/p07_agent7_vectors.json` groups `difficulty`,
    `challenge_mode`, `challenge_unlock`, `challenge_new`, `setup_challenge`,
    `clear_run`, `start_new_game`, `reset_progress`.
  * `B_DIFFICULTY_SAVE` remains a real blocker: locate
    `WriteToSaveData`/`ReadFromSaveData` for `BCS_PlayerProgressSubsystem` and
    `BCS_SaveGame.Difficulty` (or live watchpoint on subsystem `+0x254`).
* Next probe for the largest remaining gap in this slice: disassemble
  `ResetProgressForNewGame` `0x144e106f0` normal branch
  `0x144e10780..0x144e1152d` plus helpers `0x144e0e090`, `0x144e0e300`,
  `0x144e04bc0`, `0x144e09d30` to replace the head-only/opaque-helper models.
* Re-run `python tools\rev\p07_agent7_probe.py --require-exe` and
  `python -m pytest tests\rev\test_p07_agent7.py -q` after any model change.
