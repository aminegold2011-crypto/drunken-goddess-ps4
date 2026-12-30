# p07 helper (agent-14) — U08 `VictoryCoinMultiplier` CDO + U19 rank decode and exe-byte verification

## Summary

Helper slice assigned by agent-25 for p07: recover and independently verify the exact U08
`BCS_GameLevelDataAsset.VictoryCoinMultiplier` CDO default and consumer, and the U19
`BCS_SkillItemDataAsset` rank path (`BuildRankThresholds`, `IsPctOrOffsetMode`,
`IsFamSkillItemAsset`, `GetSkillRank`/`GetSkillRankByAsset`, `GetEffectiveTrickRank`,
`GetEffectiveTrickRequiredAlcohol`, `RankAdjustmentHelper`) plus the scoring functions that
consume these values (`CalcVictoryCoinReward`, `ApplyCoinGainedMultiplier`,
`IsFamOverkill`, `GetFamOverkillExcess`, `CalcDrinkDeckBonus`).

Delivered on branch `agent-14/help-p07` (based on `main` at `6ed57ab`):

- `tools/rev/p07_agent14_probe.py` — deterministic pure-Python PE32+ byte verifier,
  shipped-data audit, and executable reference-model vector suite (no Ghidra/IDA/network
  needed; only reads the original shipping exe).
- `analysis/rev/p07_agent14_verify.json` — raw-byte/reflection/record/data audit evidence.
- `analysis/rev/p07_agent14_vectors.json` — 283 deterministic reference-model vectors.
- This report.

All 188 exe checks, 15 data checks, and 283 vectors pass (`RESULT PASS`). No original game
files were copied into git. No shared/owner files or p42 files were modified.

## Findings

### U08 — `BCS_GameLevelDataAsset.VictoryCoinMultiplier`

Confirmed from the shipping exe (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, size
151,393,064 bytes, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`):

- Reflection property block VA `0x1478efdc0` (56 bytes): name pointer
  `0x1478f0bd8` -> `"VictoryCoinMultiplier"`, `q18=0x3` (int32), `q30=0x540001`;
  field offset `(q30 >> 16) & 0xffff = 0x54`.
- Class record `BCS_GameLevelDataAsset` at VA `0x1478f2b48`: q0 (registration function)
  `0x144d0c0f0`, q10 (class slot) `0x148afe280`, UTF-16 class name at +0x72.
- CDO constructor `0x144de6870` (thunk `0x144d0e230`, registration `0x144d0c0f0`):
  - `0x144de68b6: c7 43 54 02 00 00 00` = `mov dword ptr [rbx+0x54], 2` -> **default 2**.
  - Neighbor defaults in the same verified ctor windows: +0x28 `LevelIndex=1`,
    +0x50 `RerollCostBase=10`, +0x54 `VictoryCoinMultiplier=2`, +0x58 `SoulDropCount=3`,
    +0x5c `UniqueSoulDrawRate=0x50` (80), +0x148=0, +0x14c `RandomFamSkillPairCostPercent=0x46`
    (70).
- Consumer `CalcVictoryCoinReward` `0x144ded2b0`:
  - fam alcohol = `[[this+0xb8]+0x340]+0x124` (0 when missing);
    player alcohol = `[[this+0xb0]+0x340]+0x124` (0 when missing).
  - level data via `0x144df17e0(this)` then `0x144e0a880`; multiplier read at
    `0x144ded330: 8b 40 54` (`mov eax, [rax+0x54]`); if level/holder/asset is null,
    `0x144ded335: b8 02 00 00 00` supplies fallback **2**.
  - Negative multiplier clamped to 0 at `0x144ded33c: 41 0f 48 c6` (`cmovs eax, r14d`, r14d=0).
  - `total64 = signext32(mult) * signext32(famAlcohol + playerAlcohol)`.
  - If `IsFamOverkill(this)` (`0x144df26b0`), add `perAlc * excess`, where
    `excess = GetFamOverkillExcess(famStatus)` (`0x144daa4d0`: `max(0, [status+0x124]-[status+0x12c])`)
    and `perAlc = rule ? max(0, [rule+0xf0]) : 5` (when `[this+0x2d0]` rule is null -> 5;
    negative rule value -> 0).
  - `total64` is converted to double, floored (`roundpd` imm=1), clamped to
    `[0, 2147483647.0]` (constant `0x14695a190`), then tail-jumped at `0x144ded3df`
    (`e9 0c e2 ff ff`) to `ApplyCoinGainedMultiplier(this, edx=amount)`.
- `ApplyCoinGainedMultiplier` `0x144deb5f0`:
  - `amount <= 0` returns `amount` unchanged (no multipliers).
  - x = f32 `[this+0x398]`, y = f32 `[this+0x3a0]` (MainGameSubsystem ctor
    `0x144d10d50`, window at `0x144d110ba`, sets both to `1.0f`).
  - Each multiplier is passed through `_finite` via IAT slot `0x1468f2910`
    (resolved in the probe to `api-ms-win-crt-math-l1-1-0.dll!_finite`); NaN/Inf/<0
    fall back to `1.0f` (`0x146926338` = `00 00 80 3f`).
  - Result = `floor(double(amount) * x * y)` clamped to `[0, 2147483647.0]`.
- `IsFamOverkill` `0x144df26b0`:
  - fam status = `[[this+0xb8]+0x340]`; player = `[this+0xb0]`; player status = `[player+0x340]`.
  - Up-front guard `dl = playerStatus && byte[playerStatus+0x120] != 0`.
  - Threshold = `rule ? max(1, [rule+0xec]) : 10` (MainGameRule ctor writes +0xec=10).
  - Returns true iff famStatus, player, playerStatus exist, `excess >= threshold`, and guard is 0.
  - `GetFamOverkillExcess` `0x144daa4d0`: signed 32-bit `max(0, current - max)`.
- `CalcDrinkDeckBonus` `0x144decde0`:
  - Iterates pointer array `[this+0xc8]` count `[this+0xd0]`, skips null entries.
  - Sums int32 `[item+0x4c]`; counts `[item+0x4c]` frequencies; `special++` if
    `byte[item+0x48] != 0`.
  - `base = sum + 5 * special`; `maxDup==2` -> truncating `cvttsd2si(double(base)*1.5)`
    (constant `0x1469fbcd0`); `maxDup==3` -> `base*2`; `maxDup>=4` -> no multiplier;
    `base<=0` -> bonus 0 (outputs still report sum/special/maxDup).
  - Positive base applies the same `_finite` gain/fam multipliers and floor to double,
    clamps to `[0, 2147483647]`.

Shipped data audit (`analysis/gameplay/extracted/data/game_levels.json`, 5 assets):

| Asset | LevelIndex serialized | RerollCostBase serialized | VictoryCoinMultiplier serialized |
|---|---|---|---|
| `DA_GameLevel_01` | absent | absent | absent |
| `DA_GameLevel_02` | 2 | 20 | absent |
| `DA_GameLevel_03` | 3 | 30 | absent |
| `DA_GameLevel_04` | 4 | 40 | absent |
| `DA_GameLevel_05` | 5 | 50 | absent |

Consequently all five shipped levels use the ctor CDO value **2** (`DA_GameLevel_01` also
uses the ctor defaults for LevelIndex/RerollCostBase). No shipped level overrides the
multiplier.

### U19 — rank thresholds, effective rank, required alcohol, adjustment

Enum and records verified:

- `EBCS_RankRequiredAlcoholMode` reflection record VA `0x1478f02a0`, q0 `0x144d05900`,
  q10 `0x148afdf68`. Entry array pairs: name ptr `0x1478e9c88` -> string at `0x1478e9cc0`
  `"EBCS_RankRequiredAlcoholMode::Fixed"` with value at `0x1478e9c90` = 0; name ptr
  `0x1478e9c98` -> string at `0x1478e9ce8` `"EBCS_RankRequiredAlcoholMode::OffsetFromAlcoholMax"`
  with value at `0x1478e9ca0` = 1; short enum name at `0x1478e9d80`.
- `BCS_SkillItemDataAsset` record VA `0x1478f0520`, q0 `0x144cff420`, q10 `0x148afe1d8`.
- `BCS_FamSkillItemDataAsset` record VA `0x1478db4c0`, q0 `0x144cfc2d0`, q10 `0x148afdc38`.
- `BCS_PlayerProgressSubsystem` record VA `0x1478fbeb0`, q0 `0x144cfba40`, q10 `0x148afe418`.
- `BCS_SoulSubsystem` record VA `0x1478fbce0`, q0 `0x144cff6e0`, q10 `0x148afe448`.
- `BCS_MainGameSubsystem` record VA `0x1478eae10`, q0 `0x144d01be0`, q10 `0x148afdf80`.

`BCS_SkillItemDataAsset` constructor `0x144d11e70` (thunk `0x144d10240`, registration
`0x144cff420`) defaults confirmed from verified instruction windows:

- +0x78 f32 = 1.0f and +0x7c = 0 (qword `0x3f800000` at +0x78, from `0x144d11ecd`).
- +0x80 f32 = 1.0f, +0x84 int32 `RequiredAlcohol` = 0 (qword `0x3f800000` at +0x80).
- +0x88 byte `bRequiredAlcoholIsPercentage` = 0 (`40 88 bb 88 00 00 00` at `0x144d11ee9`).
- +0x90/+0x98 TArray `RankRequiredAlcohol` zeroed; +0xa0 dword = `0x00000100`
  (mode byte +0xa0 = 0 `Fixed`, +0xa1 = 1); +0xa4 = -1; +0xa8/+0xb0/+0xc8 zeroed;
  +0xd4 = 0x80; +0xd8 = -1; +0xdc = 0; +0xf0 = 0.

Reflection blocks verified (56 bytes each unless noted):

| Property block VA | Name | q18 | q30 | Runtime offset evidence |
|---|---|---|---|---|
| `0x1478efdc0` | `VictoryCoinMultiplier` | 0x3 | 0x540001 | +0x54 (q30, ctor 0x144de68b6, read 0x144ded330) |
| `0x1478edf90` | `HandCountDrawDecay` | 0xa | 0x800001 | +0x80 (q30, ctor write) |
| `0x1478edfc8` | `RequiredAlcohol` | 0x3 | 0x840001 | +0x84 (q30, ctor write, BuildRankThresholds read) |
| `0x1478ee000` | `bRequiredAlcoholIsPercentage` | 0x4c | 0x13800010001 | packed anomaly; runtime byte +0x88 from ctor write 0x144d11ee9 and reads 0x144dcfc2f / 0x144dd0199 |
| `0x1478ee040` | `RankRequiredAlcohol` (outer TArray) | 0x3 | 0x1 | wrapper; inner element block at `0x1478ee078` |
| `0x1478ee078` | `RankRequiredAlcohol` (element) | 0x16 | 0x900001 | +0x90 data / +0x98 count |
| `0x1478ee150` | `RankRequiredAlcoholMode` | 0x1e | 0xa00001 | +0xa0 (q30, ctor dword 0x100, byte compare) |
| `0x1478edd30` | `SkillItemID` | 0x3 | 0x340001 | +0x34 (q30 and GetSkillRankByAsset load at 0x144e0b865) |

Note on `bRequiredAlcoholIsPercentage`: the 64-byte block at `0x1478ee000` has an
unusual packed `q30=0x0000013800010001` (not a plain `offset<<16 | type` word) and a
function pointer `0x144ce6ac0` at +0x38. The runtime byte offset **+0x88** is independently
confirmed by the constructor byte store at `0x144d11ee9` and reads in
`BuildRankThresholds` (`0x144dcfc2f`, `cmp byte [rcx+0x88], al`) and
`IsPctOrOffsetMode` (`0x144dd0199`, `movzx eax, byte [rcx+0x88]`). Treat +0x88 as
confirmed and the reflection `q30` packing as an unresolved metadata-format anomaly.

Algorithms (transcribed literally from full disassembly; all addresses verified by
probe windows/xrefs):

- `BuildRankThresholds` `0x144dcfc10(param rcx, out int32[4] rdx, maxAlcohol r8d)`
  - count = `[param+0x98]`.
  - count == 0:
    - base = `[param+0x84]` (scalar int32).
    - if `byte[param+0x88] == 0`: `out = [base, base, base, base]` **without clamping**
      (a negative scalar stays negative).
    - else if maxAlcohol <= 0: `out = [0, 0, 0, 0]`.
    - else percentage formula using float32 at every step:
      `X = f32(f32(f32(maxAlcohol) * 0.02f) * f32(base))`;
      `v = -sar(cvtss2si(f32(-0.5f - X)), 1)`; `out = [v, v, v, v]`.
      `cvtss2si` uses round-to-nearest-even; constants: `-0.5f` at `0x146926430`,
      `0.02f` at `0x146a81350`. No post-clamp, so a negative base can give a negative threshold.
  - count != 0:
    - offsetMode = `byte[param+0xa0] == 1`.
    - For i = 0..3: idx = min(count-1, i); `v = s32(arr[idx])`;
      if offsetMode: if maxAlcohol <= 0 then `v = 0`, else `v = s32(v + maxAlcohol)`.
      then clamp `v < 0 -> 0`.
    - `out[0] = v0`; `out[i] = max(out[i-1], v_i)` (cumulative monotonic max over clamped values).
  - Shipped skill thresholds: V2_0001/0007 `[1,13,25,37]`; V2_0002/0003/0006/0008/0010
    `[2,14,26,38]`; V2_0004/0005 `[10,22,34,46]`; V2_0009 offset mode `[-4,-3,-2,-1]`
    -> `[12,13,14,15]` at maxAlcohol=16 and `[0,0,0,0]` at maxAlcohol<=0; the 11 assets
    with empty array and RequiredAlcohol=0 -> `[0,0,0,0]`.
- `IsPctOrOffsetMode` `0x144dd0190(param)`: if count (`[+0x98]`) == 0 return
  `byte[+0x88]`; else return `byte[+0xa0] == 1`.
- `IsFamSkillItemAsset` `0x144dce5b0(param)`: class comparison of `[param+0x10]`
  against `BCS_FamSkillItemDataAsset` static class via call to `0x144cfc2d0`.
- `GetSkillRank` `0x144e0b7f0(progress rcx, key edx)`: inline `TMap` at progress+0x338;
  empty check `[rcx+0x340] == [rcx+0x36c]`; hash table pointer `[rcx+0x378]` else inline
  `[rcx+0x370]`; mask `[rcx+0x380]-1`; bucket index `key & mask`; probe dword array
  terminated by `-1`; node array `[rcx+0x338]`, node stride `0x10`, key at +0, value at +4,
  next at +8 (`-1` terminator); returns value or 0.
- `GetSkillRankByAsset` `0x144e0b860(progress, param)`: null param -> 0 else key =
  `[param+0x34]` and tail-jump to `GetSkillRank`.
- `GetEffectiveTrickRank` `0x144dce5f0(this rcx, param rdx)`:
  - null this or param -> 0.
  - storedRank = 0; owner = `this->vtable[0x170]()`.
  - If owner && `[owner+0x228]`: lookup `BCS_PlayerProgressSubsystem` class
    `0x144cfba40` through `[[owner+0x228]+0x100]` using `0x142f072e0`; if progress exists,
    `storedRank = GetSkillRank(progress, [param+0x34])`.
  - If param is `BCS_FamSkillItemDataAsset` -> return `storedRank` (no clamp; can be negative or >3).
  - If no owner -> return `storedRank`.
  - main = `0x144d49b10(owner)`; if !main or `[main+0xb0]` null or
    `[[main+0xb0]+0x340]` null -> return `storedRank`.
  - currentAlcohol = `[[main+0xb0]+0x340]+0x124`; scale = f32 `[main+0x47c]`;
    base = int32 `[main+0x488]`; adj = `RankAdjustmentHelper(this, param)`;
    thresholds built with maxAlcohol = `[[main+0xb0]+0x340]+0x12c`.
  - r = clamp(storedRank, 0, 3); if r <= 0 return 0.
  - For r down to 1: idx = min(3, r) (= r); req = shared formula below; if
    currentAlcohol >= req return r. If none satisfied return 0.
  - Shared formula (also `GetEffectiveTrickRequiredAlcohol`, `RankAlcoholFromThreshold`
    `0x144df1890`, UI callers `0x144e63b80`/`0x144e80080`):
    `xmm0 = f32(scale + scale)`;
    `xmm2 = f32(f32(thr[idx]) * xmm0)`;
    `xmm1 = f32(-0.5f - xmm2)`;
    `eax = cvtss2si(xmm1); eax = sar(eax, 1);`
    `req = base - eax; if (adj != 0) req = max(0, req + adj)`.
    When `adj == 0` there is no clamp and `req` can be negative.
- `GetEffectiveTrickRequiredAlcohol` `0x144dce860(this, param)`:
  - null param -> 0.
  - rank = `GetEffectiveTrickRank(this, param)`.
  - If this nonnull and owner and main resolved and `[main+0xb0]` and player status
    `[+0x340]` exist: thresholds built with maxAlcohol = status+0x12c, scale =
    `[main+0x47c]`, base = `[main+0x488]`.
  - Else thresholds built with maxAlcohol=0; if main was resolved, still uses main
    scale/base; otherwise scale = `1.0f` (`0x146926338`), base = 0.
  - adj = `RankAdjustmentHelper(this, param)`; idx = clamp(rank, 0, 3); same formula
    (adj==0 leaves negative requirement unclamped).
- `RankAdjustmentHelper` `0x144dce9d0(this, param)`:
  - null this or param -> 0.
  - `IsPctOrOffsetMode(param) != 0` -> 0; `IsFamSkillItemAsset(param) != 0` -> 0.
  - owner = `vtable[0x170]()`; if !owner or !`[owner+0x228]` -> 0.
  - Lookup `BCS_SoulSubsystem` class `0x144cff6e0` via `[[owner+0x228]+0x100]` /
    `0x142f072e0`; if no soul -> 0.
  - Reads dwords `[soul+0x2b0]`, `[+0x2b4]`, `[+0x2b8]`, `[+0x2bc]`, f32 `[+0x2c0]`,
    ptr `[+0x2c8]`, loads 16-byte constant at `0x14692ab90`
    (`00 00 00 00 80 00 00 00 ff ff ff ff 00 00 00 00`), calls `0x141189300`, then
    returns the saved original `[soul+0x2bc]` unchanged (`mov ebx,[rbp-0x2d]` at
    `0x144dceb2f`; read at `0x144dceaf7`). Cleanup frees locals via `0x1411c4430` /
    `0x141140d0` / `0x141151160`.
- Defaults of backing subsystems verified:
  - MainGameSubsystem ctor `0x144d10d50` (thunk `0x144d0f260`, reg `0x144d01be0`):
    +0xb0/+0xb8 zero, +0x398/+0x3a0 = 1.0f, +0x47c = 1.0f, +0x484/+0x488 = 0,
    +0x48c = -1.
  - SoulSubsystem ctor `0x144d12190` (thunk `0x144d10420`, reg `0x144cff6e0`):
    +0x2b0/+0x2b8 qwords zero (so +0x2bc default 0, write at `0x144d123b5`),
    +0x2c8/+0x2d0/+0x2e8 zero, +0x2c0 = 1.0f.
  - MainGameRule ctor `0x144de7ff0`: +0xd8=100, +0xdc=100, +0xe0=300, +0xe4=999,
    +0xe8=20, +0xec=10, +0xf0=5 (plus further rule defaults verified previously).
    Shipped `DA_MainGameRule` serializes `InitialAlcoholMax=14` and does not serialize
    the overkill margin/per-alcohol offsets, so those use ctor defaults 10 and 5.

Shipped skill data audit (`analysis/gameplay/extracted/data/skill_items.json`, 21 assets):

- 10 assets serialize `RankRequiredAlcohol`: V2_0001..0010. Values:
  - V2_0001 id 1: `[1,13,25,37]`, `RequiredAlcohol=1`.
  - V2_0002 id 2: `[2,14,26,38]`, `RequiredAlcohol=2`.
  - V2_0003 id 3: `[2,14,26,38]`, `RequiredAlcohol=2`.
  - V2_0004 id 4: `[10,22,34,46]`, `RequiredAlcohol=10`.
  - V2_0005 id 5: `[10,22,34,46]`, `RequiredAlcohol=10`.
  - V2_0006 id 6: `[2,14,26,38]`, `RequiredAlcohol=2`.
  - V2_0007 id 7: `[1,13,25,37]`, `RequiredAlcohol=1`.
  - V2_0008 id 8: `[2,14,26,38]`, `RequiredAlcohol=2`.
  - V2_0009 id 9: `[-4,-3,-2,-1]`, no `RequiredAlcohol` scalar serialized,
    `RankRequiredAlcoholMode=EBCS_RankRequiredAlcoholMode::OffsetFromAlcoholMax`
    (byte +0xa0 = 1); its scalar defaults to 0 but is unused by the array branch.
  - V2_0010 id 10: `[2,14,26,38]`, `RequiredAlcohol=2`.
- Other 11 assets (`V2_0101..0104`, `V2_0201..0204`, `SkillItem_0006..0008`) serialize only
  `SkillItemID` (101..104, 201..204, 6, 7, 8) and no rank/scalar fields.
- 0 of 21 assets serialize `bRequiredAlcoholIsPercentage`.
- Data file SHA-256 values recorded in the probe audit:
  `game_levels.json d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705`,
  `main_game_rule.json caa7ec3e0222765ec5c56dcf00e5b4e8469c6908a6a65a7bf1e22ebc19c655c7`,
  `skill_items.json c5107e1aa0ab4209206c42e9517da2bd078b87597988dbb89df54f6c33e1f215`.

### Cross-check with p42

`origin/agent-26/p42` (commit `a774b9d`) matches coin/overkill/deck semantics and the
array-path thresholds, but its `rank_thresholds` returns `None` for the empty-array /
percentage branch and `rank_candidates_by_threshold` is explicitly non-native. This helper
probe fills both gaps with the exact percentage branch formula, the offset-mode addition
rule, the cumulative max, and 283 executable vectors. p42 files were read only, never edited.

## Changes

Added helper-scoped files only (branch `agent-14/help-p07`, base `6ed57ab`):

| Path | Size | SHA-256 |
|---|---|---|
| `tools/rev/p07_agent14_probe.py` | 101,968 B | `0e9f005d244507647a11226babd121f635b2a7ef5fc0f8004839a991704d1067` |
| `analysis/rev/p07_agent14_verify.json` | 111,072 B | `4263edfb5e7dba1b1581e269a7c6b1d8feafb4daec97f1e75d3e1e906d9da5d2` |
| `analysis/rev/p07_agent14_vectors.json` | 190,520 B | `f7f6065840de847c55936c0459730a1a5ac80d599669d953a64a961bf7879a59` |
| `reports/helpers/p07-agent-14.md` | this report | — |

No owner branch files, `bin/**`, board files, p42 files, or original game binaries/media were
modified or committed. `analysis/rev` and `tools/rev` directories were created for these
helper-scoped artifacts.

## Verification

Exact command run from `C:\dgps4-a14\repo`:

```powershell
python tools/rev/p07_agent14_probe.py --require-exe
```

Exact output:

```text
EXE status=PASS size=151393064 sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 checks=188 failed=0
DATA checks=15 passed=15 failed=0
VECTORS total=283 passed=283 failed=0 groups=7
  group effective_rank               total=59 passed=59 failed=0
  group effective_required_alcohol   total=38 passed=38 failed=0
  group rank_adjustment_helper       total=12 passed=12 failed=0
  group rank_mode                    total=27 passed=27 failed=0
  group rank_thresholds              total=69 passed=69 failed=0
  group scoring                      total=68 passed=68 failed=0
  group skill_rank_map               total=10 passed=10 failed=0
VERIFY_JSON C:\dgps4-a14\repo\analysis\rev\p07_agent14_verify.json sha256=4263edfb5e7dba1b1581e269a7c6b1d8feafb4daec97f1e75d3e1e906d9da5d2
VECTORS_JSON C:\dgps4-a14\repo\analysis\rev\p07_agent14_vectors.json sha256=f7f6065840de847c55936c0459730a1a5ac80d599669d953a64a961bf7879a59
RESULT PASS
```

Exe verification breakdown (188 checks, 0 failed):

| Category | Passed | Content |
|---|---:|---|
| hash | 3 | exe size 151,393,064; sha256 `9c657b78...a082`; PE32+ image base `0x140000000` |
| imports | 1 | IAT slot `0x1468f2910` -> `api-ms-win-crt-math-l1-1-0.dll!_finite` |
| functions | 34 | exact 16-byte entry prefixes at verified addresses |
| windows | 67 | exact instruction/operand bytes (ctor writes, formulas, branches, tail jumps) |
| xrefs | 57 | exact raw bytes plus RIP/REL target resolution for calls/jumps/constants |
| constants | 6 | 1.0f, -0.5f, 0.02f, 1.5 double, 2147483647.0 double, 16-byte XMM const |
| reflection_properties | 8 | full raw block + name ptr/string + q18/q30 + derived offset |
| class_records | 7 | 0x30 raw prefix + registration VA + class slot + UTF-16 class name |
| enum_strings | 3 | `Fixed`, `OffsetFromAlcoholMax`, short enum name |
| enum_entries | 2 | name pointer -> string + value 0/1 |

Data audit checks (15/15 pass): 5 level assets, names, zero serialized
`VictoryCoinMultiplier`, LevelIndex map `{01: absent, 02:2, 03:3, 04:4, 05:5}`,
RerollCostBase map `{01: absent, 02:20, 03:30, 04:40, 05:50}`, level 01 uses CDO defaults;
21 skill assets, names, 10 rank arrays, exact array values, 0 serialized percentage bools,
9 scalar `RequiredAlcohol` values, only V2_0009 in offset mode and missing scalar/bool
(CDO defaults), and shipped `DA_MainGameRule.InitialAlcoholMax = 14`.

Vector coverage (283/283 pass): 68 scoring vectors (18 coin reward, 13 apply-multiplier,
5 overkill excess, 12 overkill predicate, 20 drink-deck bonus); 69 threshold vectors
(21 shipped assets x maxAlcohol 16/0 = 42, 13 scalar synthetic cases, 14 array synthetic
cases); 27 mode vectors (21 shipped assets + 6 synthetic); 10 skill-rank map vectors;
12 RankAdjustmentHelper guard/return vectors; 59 GetEffectiveTrickRank vectors;
38 GetEffectiveTrickRequiredAlcohol vectors. Notable boundary outcomes confirmed:

- Percentage scalar base=1, maxAlcohol=100: `[-0.5 - 1.0] = -1.5`, `cvtss2si` round-to-even
  gives -2, `sar 1` -> -1, negate -> `[1,1,1,1]`.
- Percentage scalar base=-3, maxAlcohol=50: `X=-3.0`, `-0.5-(-3)=2.5`, round-to-even 2,
  `sar 1` -> 1, negate -> `[-1,-1,-1,-1]` (negative threshold unclamped).
- Offset array `[-5,-3,2,4]`, maxAlcohol=10: raw `[5,7,12,14]`.
- Cumulative fixed `[-5,4,-1,8]`: `[0,4,4,8]`; `[5,2,3,1]`: `[5,5,5,5]`;
  single `[6]`: `[6,6,6,6]`; `[7,9]`: `[7,9,9,9]`.
- Array `[10,20,30,40]`, scale=0.5, base=100: required alcohol rank0/1/2/3 =
  105/110/115/120; storedRank=3, current 109 -> rank 0, 110 -> rank 1, 120 -> rank 3.
- Offset-mode/skill percentage params return adjustment 0 from RankAdjustmentHelper even
  when a soul subsystem value exists; family-skill assets return stored rank directly
  (including negative or >3) on early-exit paths, while live non-family path clamps to
  0..3 and returns 0 when storedRank <= 0.
- `CalcVictoryCoinReward` null level -> multiplier 2; negative multiplier -> 0; negative
  combined alcohol -> 0 unless positive overkill pushes total above 0; gain=1.5 fam=1.5 on
  14 base -> floor(31.5)=31; NaN/Inf/negative multipliers -> 1.0.
- `CalcDrinkDeckBonus`: pair (two identical) x1.5 trunc, triple x2, quadruple no bonus,
  special +5 each, negative/zero base -> 0, floor gain*fam multipliers, int32 saturation.

Determinism: a second `--require-exe` run reproduced identical SHA-256 for both JSON
outputs (`verify=True vectors=True`). Missing-exe checks: without `--require-exe` the probe
prints `EXE status=SKIPPED_EXE_MISSING`, still passes data+vectors (283/283), exits 0; with
`--require-exe` and a missing path it prints
`ERROR: original shipping exe not found: ...` and exits 2. The probe uses only stdlib.

## Handoff / Next steps

- Owner agent-25 can merge/reuse the helper branch `agent-14/help-p07` as-is. The probe is
  standalone stdlib Python and can be rerun with `--require-exe` on any RDP that has the
  original exe at the default cache path, or with `--exe <path>`; without the exe it still
  validates the shipped data audit and all 283 reference vectors.
- Suggested owner integration: cite this probe's `verify.json` + `vectors.json` for U08 and
  U19 in the p07 report; p42's scoring dossier can reference the exact percentage/offset
  threshold branch and RankAdjustmentHelper guard behavior delivered here.

Unresolved items (explicit blockers, not guessed):

1. **`BCS_SoulSubsystem+0x2bc` semantics/writer**: the field is read and returned unchanged
   by `RankAdjustmentHelper` (`0x144dceaf7` read, `0x144dceb2f` reload, `0x144dcebcc`
   return), defaults to 0 from the SoulSubsystem ctor (+0x2b8 qword zero at `0x144d123b5`),
   and the same 0x2b0..0x2c8 struct is snapshotted by the Bacchus function at `0x144d209a0`
   (entry and snapshot window `0x144d209e6` now in the probe) before calls to `0x141189300`
   and `0x144d14460`. No direct call xref to `0x144d209a0` was found and no writer to +0x2bc
   on SoulSubsystem was located in the range `0x144c00000..0x144e80000`. Next probe: locate
   vtable/function-pointer references to `0x144d209a0`, identify the struct at Soul+0x2b0
   and the 16-byte key constant `0x14692ab90` passed to `0x141189300`, and determine which
   gameplay path sets +0x2bc (or whether it is populated via memcpy/replication).
2. **`bRequiredAlcoholIsPercentage` reflection metadata packing**: runtime offset +0x88 is
   confirmed by ctor store/read windows, but the 64-byte block at `0x1478ee000` has
   `q30=0x0000013800010001` and `+0x38=0x144ce6ac0`; the generic `(q30>>16)&0xffff` rule
   does not apply. Next probe: decode the bool-property metadata variant (compare against
   other reflected bool fields in the same module).
3. **`GetSkillRankData` lookup internals** (`0x144dcfb80` / `0x144dcff20`): p42 reports
   entry stride 0x30 while our quick read of `0x144dcff48` used +8/+0x10 fields. Not used by
   `GetEffectiveTrickRank` / `GetEffectiveTrickRequiredAlcohol` (which call
   `GetSkillRank`/`GetSkillRankByAsset`), so left out of the model; next probe: full
   disassembly of both functions and a typed struct layout.
4. **GetSkillRank TMap collision order**: the probe model collapses the TMap to a dict lookup;
   the inline-TMap layout (node stride 0x10, key +0, value +4, next +8, bucket mask,
   terminator -1) is verified by instruction windows, but hash-bucket collision order is
   not simulated bit-for-bit. Gameplay-visible rank values only depend on key lookup result.
5. **UI callers `0x144e63b80` / `0x144e80080` and shared helper `0x144df1890`**: instruction
   windows and xrefs verify they use the same threshold-to-required-alcohol formula; unlike
   `GetEffectiveTrickRank`/`GetEffectiveTrickRequiredAlcohol`, their full null-status argument
   plumbing was not vectorized as separate models. Next probe: add UI caller vectors if the
   p07 UI slice needs them.
6. **MXCSR**: all float-to-int conversions (`cvtss2si`) are modeled with round-to-nearest-even
   (MXCSR default). No audited function changes MXCSR; if runtime capture later observes a
   different rounding mode, revisiting the percentage/threshold vectors is required.
