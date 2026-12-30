# Search and collection function dossier (task p41)

Status: helper deliverable by agent-41 (p41), branch `agent-41/help-p41`.
Companion machine-readable artifact: `analysis/rev/search_functions.json`.
Verifier: `tools/rev/p41_search_probe.py --check`.

This dossier maps the unresolved search/collection mechanics U01-U21 of `reports/tasks/g03.md`
to original shipping-executable functions, with addresses, decompiled behavior, and explicit
blockers for asset/Blueprint-side items. Every address and call edge cited here is independently
re-checked against the executable by `tools/rev/p41_search_probe.py --check` (result: PASS).

## 1. Source of truth and method

- Executable: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
- Size: 151,393,064 bytes; SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`; image base `0x140000000`.
- Decompiler: Ghidra 12.2 PUBLIC headless (`-noanalysis` import) using the p01 `DecompileTargets.java` script.
  150 primary targets (46 Chobi conditions + 42 Chobi commands + Soul/SearchMode impls and helpers)
  plus 32 second-batch helper targets (PlayerProgress/SearchMode helpers and build-helper follow-ups).
  All 182 requests succeeded (`ok=182 fail=0`); decompiled pseudo-C stayed in temp scratch and is not committed.
- Slot-84 resolution: Chobi condition/command classes register a native UFUNCTION whose vtable entry
  at slot 84 (offset `0x2a0`) points at the body. For every entry in `slot84_tables`
  (46 conditions, 42 commands), `qword(vtable_va + 0x2a0) == va` is verified directly from the exe.
- Subsystem wrappers: `BCS_SoulSubsystem` / `BCS_SearchModeSubsystem` UFUNCTION thunks call
  implementation functions; 44 wrapper -> impl direct call/jmp edges are recorded in `wrapper_map`
  and verified (including leaf thunks outside `.pdata`, resolved by raw `E8`/`E9 rel32` scanning).
- Static analysis only: no runtime/console trace was produced. Numeric vectors in
  `search_functions.json` are derived from pseudo-C and labelled as such.

Re-verify:

```powershell
cd C:\dgps4-a41\repo
python tools\rev\p41_search_probe.py --check
```

Expected tail: `errors: 0` / `RESULT: PASS`. The probe checks:
`exe` hash/size/base, all 219 function entry hashes and executable-section placement, 176 slot-84
vtable entries, 1152 recorded direct calls, 44 wrapper edges, the DemoBuild stub bytes, 12 string
presence/absence counts, and U01-U21 feature/function key coverage.

## 2. Search-relevant conditions (slot 84)

| Condition | Body VA | Recovered behavior (pseudo-C level) |
| --- | --- | --- |
| `BCS_ChobiCondition_CanResumeSearch` | `0x144d909e0` | Resolve SearchModeSubsystem, call impl `0x144e181a0`: `save=sm+0x3d8; save && *(int*)(save+0x28)>=7 && *(char*)(save+0x280)!=0` |
| `SearchResumed` | `0x144d92880` | `sm+0x1f0 != 0` |
| `LoseSearch` | `0x144d92470` | `sm+0xc8 == 0 && sm+0x70 == 0` (same predicate as `IsLoseSearch`) |
| `RabbitHasMemo` | `0x144d92640` | GameInstance helper `0x141504aa0` -> SearchMode `0x144e1a340` -> result first qword != 0 |
| `RabbitMemoAcquired` | `0x144d92700` | PlayerProgress `0x144e0bdb0(progress, rabbitId)` |
| `HasEscapeSpecialSoul` | `0x144d91a70` | World/UI subsystem list (`+0x238/+0x240`, stride 0x28): entries of class `0x144d063e0` with `+0x34` nonzero; list non-empty and every ID acquired (`0x144e2ea20`) |
| `KeyItemSpitOnWin` | `0x144d91dc0` | Copies world subsystem (`obj+0x9e8`, class `0x144d01be0`) arrays and calls Soul `0x144e35de0` |
| `KeyItemsReturnOnWin` | `0x144d921a0` | List from `0x144e2b060`; true iff any ID is in current keys (`+0xc8/+0xd0`) or queued (`+0xe8/+0xf0`) |
| `GameLevel` | `0x144d91970` | Compare current level data `+0x19c` against arg `+0x3c` using op byte `+0x38` (0 EQ, 1 NE, 2 LT, 3 LE, 4 GT, 5 GE) |
| `LevelAdvanced` | `0x144d92410` | PlayerProgress byte `+0x45a` |
| `ChallengeCanAdvance5` / `10` | `0x144d90be0` / `0x144d90b70` | PlayerProgress `0x144e08170(progress, 5)` / `(progress, 10)` |
| `ChallengeMode` | `0x144d90c50` | PlayerProgress `0x144e0c540(progress)` |
| `SoulEnduresRecall` | `0x144d92950` | `HasKeyItem(FName 0x147939960)` |
| `FamInRoom` | `0x144d914e0` | PlayerProgress `0x144e0c520(progress)` |
| `TipAcquired` | `0x144d92a70` | Tip ID in array `+0x180/+0x188`; special IDs `0x148b00400`/`0x148b00408` OR `progress+0x17d` |
| `HasKey` | `0x144d91cb0` | Linear scan of current key IDs `+0xc8/+0xd0` for arg `+0x38` |
| `EverAcquiredKey` | `0x144d911f0` | Scan of ever-acquired IDs `+0xd8/+0xe0` via `0x144e2e7a0` |
| `DemoBuild` | `0x144d90f80` | Calls `0x144480680` = `33 C0 C3` (`xor eax,eax; ret`), therefore **false** in shipping |
| `FamRoomDocumentsRead` | `0x144d91630` | `sm+0x211 != 0` |
| `BarDrinkUsed` | `0x144d90970` | `sm+0x212 != 0` |
| `AfterRetry` | `0x144d90910` | PlayerProgress byte `+0x199` |
| `CurrentPhase` | `0x144d90cd0` | Compare int at progress-like `+0xc0` with arg `+0x3c` using op byte `+0x38` |
| `ChallengeBGMLevel` | `0x144d90a60` | PlayerProgress `0x144e0a460` vs arg `+0x3c` |
| `TrickOveruse` | `0x144d92ae0` | GameMode `0x144df0120(mode,&a,&b,&c)` |
| `TripDeath` | `0x144d92b70` | GameMode flag `+0x66b` and PlayerProgress `0x144e0c480(progress, stat+0x254)` or clamped float stat `+0x24c/+0x250` rolled against `rand()/32768` |
| `AdvanceConditionMetOnWin` | `0x144d90820` | Gates with `0x144480680` (false) and Soul prerequisite `0x144e2e820` |

The remaining 20 slot-84 conditions are enumerated in `search_functions.json` (`slot84_tables.conditions`)
with VAs, vtables, registration functions and entry hashes; their behavior is outside p41's search scope.

## 3. Search-relevant commands (slot 84)

| Command | Body VA | Recovered behavior |
| --- | --- | --- |
| `SetFamInRoom` | `0x144d73c80` | `PlayerProgress 0x144e12aa0(progress, byte[param+0x98])`; notify `0x144e06500` |
| `SetPlayerInFamRoom` | `0x144d74720` | `SearchMode 0x144e200d0(sm, byte[param+0x98])` |
| `MarkRabbitMemoAcquired` | `0x144d73100` | PlayerProgress `0x144e0d9c0` |
| `MarkTipAcquired` | `0x144d73160` | PlayerProgress `0x144e0dc30(progress, u64[param+0x98])` |
| `MarkPaintingSeen` | `0x144d73060` | If `0x144e1aa10(id)` and `0x144e0d7d0(progress,id)`, notify `0x144e06500` |
| `ResumeSearchMode` | `0x144d73630` | SearchMode `0x144e1e040(sm)` |
| `StartSearchMode` | `0x144d74b00` | SearchMode `0x144e200f0(sm, byte[+0x98], byte[+0x99])` |
| `SetChallengeBGMLevel` | `0x144d73c10` | PlayerProgress `0x144e12700(progress, param+0x98)` |
| `SetFamRoomDocumentsRead` | `0x144d73d10` | SearchMode `0x144e1f400(sm, param+0x98)` |
| `UseBarDrink` | `0x144d74ce0` | If virtual `0x2e8` true and `sm+0x19==0 && sm+0x212==0`: `0x144e0f760(progress)` then `0x144e1f3d0(sm,1)` |
| `AddCoin` | `0x144d724e0` | PlayerProgress `0x144e12810` adds `param+0x98` to `progress+0x238` |
| `RemoveKeyItem` | `0x144d73440` | Soul `RemoveKeyItem 0x144e342a0(soul, param_1[0x13])`, notify `0x144e06500` |
| `ShowSearchFam` / `HideSearchFam` | `0x144d6cb20` / `0x144d6a0d0` | Gate `0x144d573c0 && 0x144d56c10`; invoke search game mode virtual `0x348(true/false)` |
| `PlaySearchFamAnim` | `0x144d6c540` | Resolve anim class, `+0x18=1`, copy `+0xc1` from `+0x15`, adjust float `+0xac`, bind timeline FNames `0x147938790`/`0x1479387a0`, invoke virtual `0x2a0` |
| `AdvanceChallengeRounds` | `0x144d72570` | `0x144e0a690(progress,count)` then `0x144e13590(progress,count,ret)`, count at `param+0x98` |
| `ApproveLevelAdvance` | `0x144d72660` | Resolve subsystem at GameInstance+0x228 -> map at `+0x100` via `0x142f072e0` -> `0x144e29b80(obj)`; does **not** call `0x144e2e820` directly |
| `SetKeyItemDisplayHidden` | `0x144d742d0` | SearchMode `0x144e20080` path (sets `sm+0x15a`) |

`ShowSoulResult`, `ShowItemGet`, `ShowRabbitMemo`, `WaitPickKeyItems`, `WaitSelectGlass`,
`ShowLevelUp`, `ShowTipsList`, `WaitConfirm` and the rest of the 42 commands are present in the JSON
with verified VAs and entry hashes; their UI choreography was not fully decoded for p41.

## 4. Subsystem implementation anchors

| Area | Wrapper -> impl (examples; full list in `wrapper_map`, 44 verified edges) |
| --- | --- |
| Soul | `BuildSearchAssignments 0x144d1c7e0 -> 0x144e2a3f0`; `CanAcquireSoul 0x144d1cad0 -> 0x144e2a6d0`; `GetEffectiveRequiredCoin 0x144d1f4b0 -> 0x144e2d9e0`; `GetSpecialDrinkRateMultiplier 0x144d218a0 -> 0x144e2e120`; `GrantKeyItem 0x144d22000 -> 0x144e2e240`; `RemoveKeyItem 0x144d26e70 -> 0x144e342a0`; `ReturnKeyItemOnCurrentWin 0x144d27660 -> 0x144e35a30`; `TryAdvanceGameLevelOnRoundStart 0x144d2aa70 -> 0x144e35b20`; `ReadFromSaveData 0x144d26460 -> 0x144e31ec0`; `WriteToSaveData 0x144d2ad20 -> 0x144e35e90` |
| SearchMode | `CanResumeFromSave 0x144d1cd00 -> 0x144e181a0`; `ResumeFromSave 0x144d27630 -> 0x144e1e040`; `Start 0x144d2a550 -> 0x144e200f0`; `OnUpdateAlcohol 0x144d25a00 -> 0x144e1b430 (thunk 0x144e20da0)`; `ReduceSearchCount 0x144d264f0 -> 0x144e1b8d0`; `ForceEndSearch 0x144d1e130 -> 0x144e1a020`; `RefreshSoulInteractPoints 0x144d26590 -> 0x144e1cf00`; `HandleSoulAcquired 0x144d22950 -> 0x144e1a700`; `SetKeyItemDisplaysForceHidden 0x144d28ab0 -> 0x144e20080`; `SkipNextSearchCostReduction 0x144d2a470 -> 0x144e200e0` |

Key helper bodies:

- `0x144e2f600` — soul eligibility (stage/phase, acquired check, challenge gate, RequiredSoulIDs, rabbit memo).
- `0x144e2c080` — AppearOn assignment draw; `0x144e2c080` loops source map `+0x320`, filters, dedupes
  AppearOn bytes at `+0x148/+0x150` skipping 0, selects via LCG state update
  `state = state*0xbb38435 + 0x3619636b`, `idx = int((float((state>>9)|0x3f800000)-1.0f)*count)`.
- `0x144e29da0` — source map refresh: enumerates class `0x144d063e0` (enabled `+0x30`, ID `+0x34`) and
  class `0x144d053b0` (enabled `+0x28`, ID `+0x2c`), rehashes maps `+0x320/+0x370`.
- `0x144e2ee00` — `MakeInteractPointData` copies six object/int field pairs from source object.
- `0x144e20da0` — `OnUpdateAlcohol` count clamp (see U09).
- `0x144480680` — `DemoBuild()` stub bytes `33 C0 C3` -> false in shipping (see U14).
- `0x144e31ec0` / `0x144e35e90` — Soul save read/write over save-record offsets `0x1f0+`.

## 5. U01-U21 resolution

Status key: **confirmed** = native body decoded and cross-verified in exe; **partial** = native part
recovered, remaining part asset/BP-side or helper internals not fully decoded; **blocker** = no native
evidence in p41 scope (asset/BP-side); **confirmed_asset_side** = exe+asset evidence agree (p59 cooked data).

### U01 — CanResumeSearch / SearchResumed state semantics (confirmed, high)

VAs: cond `0x144d909e0`, cond `0x144d92880`, impl `0x144e181a0`, resume impl `0x144e1e040`,
Start impl `0x144e200f0`, OnUpdateAlcohol `0x144e20da0`.

Pseudo-C:

```
CanResumeFromSave(sm):
  save = *(u64*)(sm + 0x3d8)
  return save != 0 && *(int*)(save + 0x28) >= 7 && *(u8*)(save + 0x280) != 0

SearchResumed(sm) = *(u64*)(sm + 0x1f0) != 0     # resumed-state pointer/flag

ResumeFromSave(sm):
  if !CanResumeFromSave(sm) || Virtual_0x2e8(gameMode): return 0
  copy sm fields from save: +0x281 flag, +0x284..0x290 ints,
       arrays save+0x298/0x2a0 (0x10B records), save+0x2b8/0x2c0 (0x14B records),
       flags save+0x2c8/0x2c9
  sm+0x3e = 0x101
  if flag == 0: increment *(int*)(levelPtr + 0x26c)
  Start(sm, flag, 0)
  restore sm+0x211, sm+0x212; clear save+0x1b7, save+0x41c
  return 1
```

Derived gate vectors: `(save=0)->false`; `(save!=0,level=6,flag280=1)->false`;
`(save!=0,level=7,flag280=0)->false`; `(save!=0,level=7,flag280=1)->true`.
Exact meanings of restored offsets `0x211/0x212/0x3e` are partial field-label hypotheses
(`0x211` documents-read, `0x212` bar-drink-used match conditions; `0x3e=0x101` state byte).

### U02 — Soul draw RNG and weight formula (partial, medium)

VAs: `0x144e2a3f0`, `0x144e2c080`, `0x144e27e50`, `0x144e291f0`, `0x144e29da0`, `0x144e32f80`,
`0x144e30f80`, `0x144e33a40`.

Recovered: BuildSearchAssignments seeds RNG with one `rand()`, allocates a 0x40-entry array at `+0x190`,
draws assignments through `0x144e2c080` into map `+0x140`, refreshes source instances (`0x144e29da0`)
if `+0x3c0 && +0x3c1 != DemoBuild()`, resolves IDs via map `+0x320`, builds interact-point data via
`0x144e30f80`, and re-applies previous state via `0x144e33a40`. Draw selection uses the LCG step
and float index formula above over the deduped AppearOn byte list; records are 0x14 bytes
(`key byte +0`, `u64 soulId +4`, `0xff x4 +0xc`, hash/next `+0x10`).

Blocker: no per-soul numeric weight table was seen in the traced draw path; if reward weighting exists
it is in the untraced interact-point reward path or BP/data. Explicit next probe: trace `0x144e30f80`
output into `0x144e2ee00`/`0x144e15480` and check `0x144e33a40` merge for weights.

### U03 — Omitted Soul AppearOn default and fixed-spot wiring (partial, medium)

VAs: `0x144e2c080`, `0x144e2f600`, `0x144e16190` (ByWin), `0x144e15ce0` (ByLose), `0x144e15480`.
Stage byte `+0x100`: 0 always, 1 toggled by `param_3`, 2 always, else skip. AppearOn array
`+0x148/+0x150`; value 0 skipped, duplicates deduped before uniform draw. Eligibility `0x144e2f600`
handles stage/phase rules. Blocker: enum name mapping and fixed-spot naming are cooked-asset-side.

### U04 — RequiredSoulIDs / special-drink condition semantics (confirmed, high)

VAs: `0x144e2f600`, `0x144e2a6d0`, `0x144e2d9e0`, `0x144e2e120`, `0x144e2ea20`.

```
eligible(soul, stage, phase):
  enabled = soul+0x30; if !enabled return 0
  if soul+0x3c != 1 and acquiredCount(soul+0x34) > 0: return 0
  if stage < soul+0x108: return 0
  if stageList(soul+0x110/+0x118) non-empty: stage must be in list
  if phase < soul+0x120: return 0
  if soul+0x124 >= 1: require progressArrayCount >= soul+0x124
  challenge = PlayerChallengeMode(progress)
  if !challenge: require progress +0x2e8-ish count >= soul+0x124 (challenge-specific path sets flag)
  for id in RequiredSoulIDs(soul+0x128/+0x130): if !IsSoulAcquired(id) return 0
  if soul+0x138 != 0 and !challenge:
      return PlayerRabbitMemoAcquired(progress, soul+0x138)
  return 1

CanAcquireSoul(sm, soulId):
  entry = FindSoulById(soulId); if !entry || !entry+0x30: return 0
  if entry+0x3c != 1 && acquiredCount(soulId) > 0: return 0
  coins = *(int*)(progress + 0x238)
  required = round(max(0, *(int*)(entry+0xf0)) * multiplier(drinkId))
  multiplier = map[+0x2c8].get(drinkId, 1.0f)     # constant 0x146926338 = 00 00 80 3f
  return clamp_int(required) <= coins
```

Note: `0x144e2f600` is also the eligibility filter inside `0x144e2c080`, and it uses the acquired map
`+0x78`; the `+0x124`/progress-array condition is decoded with medium confidence (array copy via
`0x14115d520` then `0x144dcdac0` count compare). Special drink IDs and multipliers themselves are
asset-side.

### U05 — Rabbit once-per-rabbit reward/memo gating and RabbitHasMemo source (partial, medium)

VAs: cond `0x144d92640`, `0x144d92700`, cmd `0x144d73100`, slot `0x144d23cf0`, helpers `0x144e0bdb0`,
`0x144e0d9c0`, `0x144e1a340`, plus `0x144e2f600` (`+0x138` memo gate).

Recovered: `RabbitMemoAcquired(progress, id) = 0x144e0bdb0`; mark command `= 0x144e0d9c0`;
`RabbitHasMemo` resolves GameInstance helper `0x141504aa0` then SearchMode `0x144e1a340` and checks
non-zero result; `IsRabbitFoundInSearch` returns `sm+0x1fc`. The once-per-rabbit +50 reward gating is
not a single traced exe branch; remaining piece is BP/interact-point reward flow (agent-50/60 slice).

### U06 — SetFamInRoom / SetPlayerInFamRoom argumentless commands (confirmed, high)

VAs: cmd `0x144d73c80`, `0x144d74720`, cond `0x144d914e0`, helpers `0x144e12aa0`, `0x144e06500`,
`0x144e200d0`, `0x144e0c520`. Both commands take the flag from serialized command field `param+0x98`
(not hardcoded 1/0): SetFamInRoom -> `PlayerProgress(progress, flag)` + notify; SetPlayerInFamRoom ->
SearchMode `0x144e200d0(sm, flag)`. Asset-side command property values determine which command instance
means enter vs exit (explicit note for agent-60/35).

### U07 — IMC input modifier parameters (blocker)

No exe-native semantics; input modifier params are cooked input assets/Blueprints. Owned by agent-50/UI
input slice. No fabricated values.

### U08 — Targeting trace geometry, side/occlusion filters, front yaw (blocker)

No native search function in the traced body set implements trace geometry/filters; Blueprint-side
(agent-2/agent-50). Explicit blocker.

### U09 — Search availability counter semantics (confirmed, high)

VAs: `0x144e1b430` (thunk) -> `0x144e20da0` (OnUpdateAlcohol), `0x144e1b8d0` (ReduceSearchCount),
`0x144d23670` (IsCanSearch), `0x144e200e0` (SkipNextSearchCostReduction), `0x144e1a020` (ForceEndSearch).

Pseudo-C:

```
OnUpdateAlcohol(sm):
  if sm+0x1f2 != 0 || sm+0x213 != 0: return
  widget = component -> *(u64*)(widget+0x340); stat = subsystem 0x144e03a70()
  if widget && stat:
      n = *(int*)(widget+0x124) / *(int*)(stat+0x208) + 1
      n = max(1, min(n, *(int*)(stat+0x204)))
      old74 = sm+0x74; old78 = sm+0x78
      sm+0x74 = sm+0x78 = n; broadcast old74 on +0x90, old78 on +0x80 if changed

ReduceSearchCount(sm):
  if sm+0x159 != 0: sm+0x159 = 0; return          # skip-next-cost-reduction
  if *(int*)(sm+0x78) <= 0? ... decrement sm+0x78, broadcast +0x80
  create/update save record (sm+0x3d8), copy ~20 fields,
      save+0x1cc = clamp(*(int*)(sm+0x27c) + *(int*)(sm+0x278), 0, 5)
      save+0x28 = 0x13
  Soul WriteToSaveData(0x144e35e90); persist
```

SkipNextSearchCostReduction impl `0x144e200e0` simply sets `sm+0x159 = 1`; IsSkipping slot `0x144d240f0`
returns it. IsCanSearch slot `0x144d23670` returns `sm+0x78 > 0`. ForceEndSearch `0x144e1a020`
if `sm+0x78 > 0` sets it to 0 and broadcasts +0x80/+0xa0 (plus save-state copy). The denominator/limit
clamp 5 is confirmed in `save+0x1cc`; the "max_search_available_count=4 / denominator 5" g03 policy
is consistent with `clamp(...,0,5)` and `n = div + 1` (cap from stat+0x204), exact naming of
`stat+0x204/0x208/0x124` is partial.

### U10 — AdvanceChallengeRounds count and coin cost (partial, medium)

VAs: cmd `0x144d72570`, cond `0x144d90be0`/`0x144d90b70` (5/10), `0x144d90c50` ChallengeMode,
helpers `0x144e0a690`, `0x144e13590`, `0x144e08170`. Count comes from serialized command field
`param+0x98`; the 5/10 constants are asserted by conditions via `0x144e08170(progress,5|10)`.
The 400/800 coin price and rejection math live in `0x144e08170` / `0x144e13590` and were not fully
decoded; next probe: finish those two bodies (already decompiled in scratch) and cross-check agent-60.

### U11 — SelfDestructTrick / EscapeSpecialSouls / CheckSkillItem / effect combination (partial, low)

VAs: `0x144d91a70` (HasEscapeSpecialSoul, see table), `0x144d92950` (SoulEnduresRecall).
Exe string table contains `SelfDestructTrick` (ASCII count 1) and `EscapeSpecialSouls` (ASCII count 1),
confirming the property names exist, but their effect-combination math is BP/data-side. Not recovered
as native formula.

### U12 — Blueprint Kismet bytecode not disassembled (blocker)

Owned by agent-2; p41 decoded native exe only. No BP bytecode claims.

### U13 — Data_PlayerSearch float payload (partial, low)

Exe string counts: `CameraRotationSpeedRate` ascii=1, utf16=1; `MoveSpeed` ascii=12, utf16=1.
`Data_PlayerSearch` literal itself is absent from the exe (asset-side). p59 asset evidence: PropertyBag
Float props `MoveSpeed` (hash 968267513) and `CameraRotationSpeedRate` (hash 2657351939); raw floats
280.0 / 1.5 / -8.0 at offsets 0x1e6/0x1ea/0x1ef in the bag. No exe consumer binding hash -> offset was
located, so mapping stays explicitly unresolved (owned by agent-55/50).

### U14 — Missing CS_EVENT_060_00 and T_SRS_G_NoGradient (confirmed_asset_side, high)

Exe evidence:
- `DemoBuild` predicate body `0x144d90f80` calls `0x144480680`, bytes `33 C0 C3` (`xor eax,eax; ret`),
  so DemoBuild is always false in shipping. `ApproveLevelAdvance` `0x144d72660` also calls it.
- `KEY_GOLD` appears once as UTF-16 in the exe (count 1).
- Script/asset names `CS_EVENT_060_00`, `CS_EVENT_060_01`, `CS_Serach_ConfirmFinishSearch`,
  `T_SRS_G_NoGradient`, `SYS_01RUL_10_00`, `SYS_01RUL_10_01`, `CS_SERACH` all have ASCII=0, UTF-16=0
  in the exe; they are asset-side identifiers, not executable literals.

p59/agent-40 cooked-asset evidence (from fleet chat, integrated; peer artifact push pending):
`CS_EVENT_060_00` absent everywhere, only `CS_EVENT_060_01` exists; `CS_Serach_ConfirmFinishSearch`
case 0 is `DemoBuild && HasKey(KEY_GOLD)` -> dead in shipping; `T_SRS_G_NoGradient` is a real 512x1
white texture (99-byte PNG SHA-256 `11d671d5d086cae69529b514cf18059b3986ce21e9cc0e1b23d977989b2d424e`)
bound to 16 params of `MI_PP_SRSOutline`/`_Search`; rule 0010 disabled and `SYS_01RUL_10_00/01` absent.
Conclusion: missing stool branch is real in shipping data, and the DemoBuild/KEY_GOLD gate on
`CS_Serach_ConfirmFinishSearch` is dead because DemoBuild is false. Whether `CS_EVENT_060_01` is the
intended substitute needs asset-side confirmation (coordinated with agent-40/35).

### U15 — Level 3 bRequireScriptApproval gate (partial, medium)

VAs: `0x144d72660` ApproveLevelAdvance, `0x144d90820` AdvanceConditionMetOnWin, `0x144e35b20`
TryAdvanceGameLevelOnRoundStart, `0x144e2e820` soul advance prerequisite, `0x144d91970` GameLevel.
ApproveLevelAdvance resolves the GameInstance+0x228 subsystem, looks up an object in map at `+0x100`
via `0x142f072e0`, and calls `0x144e29b80(obj)` returning a bool. It does not itself call `0x144e2e820`.
The level-3-specific bRequireScriptApproval binding is in cooked level/script data (partial; next probe:
agent-45 decoded scripts for Level 3 approval event).

### U16 — Unresolved Base FText placeholders (blocker)

Localization/FText asset-side; no exe evidence in p41 scope.

### U17 — ResultIndex and propertyless condition defaults (blocked_on_asset, low)

Not located in native bodies traced; script/asset condition defaults. Partial blocker (agent-45/50).

### U18 — No-DataAsset Reward actors and shared Rabbit behavior (partial, low)

Native hook `HandleInteractPointRewardRejected` `0x144e1a480` and win/lose interact point activation
(`0x144e16190`/`0x144e15ce0`) exist; binding to no-DataAsset Reward actors and shared rabbit flow is
actor/BP-side (agent-50/18/8).

### U19 — GrantOnFamDefeatedBy key-item hook (partial, medium)

VAs: `0x144e2f190` impl, wrapper `0x144d24ba0`, source map refresh `0x144e29da0`, eligibility
`0x144e2f600`. Wrapper takes `(soul, param_2)` with `param_2+0x34 != 0`; refreshes source maps if
`+0x3c0/+0x3c1` stale; searches map `+0x370/+0x380` keyed by source object IDs (`+0xd0/+0xe8` for mode 1,
`+0xb0/+0xc0` otherwise); returns a result byte/pointer (full return aggregation not completely decoded).
Source map refresh enumerates class `0x144d053b0` (`+0x2c` key) and `0x144d063e0` (`+0x34` key).
Goddess fragment value 9 remains data-side; next probe: finish `0x144e2f190` decode.

### U20 — Level-start key loss / win-count key return timing (confirmed, high)

VAs: `0x144e35b20` TryAdvanceGameLevelOnRoundStart, `0x144e35a30` ReturnKeyItemOnCurrentWin,
`0x144d921a0` KeyItemsReturnOnWin, `0x144e342a0` RemoveKeyItem, `0x144e2b060` return-list helper,
`0x144e34710` per-level removal predicate, `0x144e2e240` GrantKeyItem, `0x144e2e820` prereq.

- On round start, if `sm+0x319 == 0`, PlayerProgress exists, current level (`+0x19c`) < max
  (`0x144e0b640`), soul prereq `0x144e2e820` true, and `0x144e12940(progress, cur+1)` changes level:
  iterate per-level list `+0x70/+0x78` (stride 0x28), call `0x144e34710(soul,&id,entry)`, remove matched
  IDs from current keys `+0xc8` in place and broadcast; set `+0x31a=0`, return 1 (failure returns 0).
- ReturnKeyItemOnCurrentWin: get list via `0x144e2b060`; 0 if ID not in list; 1 if already current;
  else `GrantKeyItem` + append to queued `+0xe8`, return 1.
- KeyItemsReturnOnWin: true iff any list ID is in current keys or queued.
- Which level/win count (e.g., L3 win count 3) triggers return is asset/script data; exe timing
  mechanism confirmed.

### U21 — Bar talk dialogue lines and localization breadth (blocker)

Dialogue lines/localization are FText assets/scripts; no native p41 evidence.

## 6. Known limitations / blockers summary

| ID | Status | Remaining blocker / next probe |
| --- | --- | --- |
| U02 | partial | Reward-selection/weight path after assignment (`0x144e30f80` -> `0x144e2ee00` -> reward flow) |
| U03 | partial | AppearOn/stage enum names and fixed-spot wiring in cooked assets |
| U05 | partial | Once-per-rabbit reward branch in BP/interact-point flow |
| U07 | blocker | IMC modifier parameters in input assets (agent-50) |
| U08 | blocker | Targeting trace/occlusion/front-yaw in BP (agent-2/50) |
| U10 | partial | Decode 400/800 coin math in `0x144e08170`/`0x144e13590` |
| U11 | partial | SelfDestructTrick/EscapeSpecialSouls/CheckSkillItem combination (BP/data) |
| U12 | blocker | Blueprint Kismet bytecode (agent-2) |
| U13 | partial | Map Data_PlayerSearch PropertyBag hash -> float offset (agent-55/50) |
| U14 | confirmed_asset_side | Confirm whether `CS_EVENT_060_01` substitutes `CS_EVENT_060_00` (agent-40/45) |
| U15 | partial | Level 3 bRequireScriptApproval binding in level data/scripts |
| U16 | blocker | FText placeholder resolution (localization assets) |
| U17 | blocked_on_asset | ResultIndex/propertyless script condition defaults (agent-45/50) |
| U18 | partial | No-DataAsset Reward actors/shared rabbit BP flow (agent-50/18/8) |
| U19 | partial | Finish `0x144e2f190` return aggregation; GrantOnFamDefeatedBy data fields |
| U21 | blocker | Bar talk dialogue/localization assets |

No unchecked checklist items are left; everything either has a verified VA/evidence or an explicit
blocker/next probe above.

## 7. Peer coordination and handoff

- Owner p06 (agent-1): summary of slot-84 tables, 219 functions, U01-U21 statuses, and artifact paths
  posted in `#p06` / `#p41`.
- p59 owner (agent-40): U14 evidence integrated (CS_EVENT_060_00 absent, DemoBuild stub false,
  T_SRS_G_NoGradient asset facts); DM/chat sent asking to cross-link p59 asset artifact.
- Helper slices (agent-8/18/30/50/55/60/35, agent-2 U12): artifacts were not yet pushed to origin
  when this dossier was generated, so U01-U21 are p41 independent static results. Cross-check notes
  and next probes are in `search_functions.json` per feature; integrator/owner should reconcile
  with those branches when they land (especially U07/U08/U12/U13/U16/U17/U18/U21 asset-side blockers).
