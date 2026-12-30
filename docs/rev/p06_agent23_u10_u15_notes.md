# p06 / agent-23 — U10 challenge rounds and U15 level-advance native slice

Host-side static reverse engineering of the original Windows UE 5.8 shipping
build. Nothing in this note was executed inside the game or on PS4 hardware;
all findings are decoded from raw exe bytes and cross-checked against cooked
asset JSON. Confidence is **confirmed** unless marked otherwise.

## Source identity

- Exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
- Size: `151,393,064` bytes
- SHA-256: `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
- Image base: `0x140000000` (PE32+)
- Deterministic verifier: `tools/rev/p06_agent23_probe.py` (stdlib-only PE + `.pdata` parser)
- Reference model: `tools/rev/p06_agent23_model.py`
- Evidence JSON: `analysis/rev/p06_agent23_u10_u15.json`
- Vectors: `analysis/rev/p06_agent23_u10_u15_vectors.json` (62 vectors)

## Reflected field offsets (confirmed)

For a reflected property descriptor at address `D`, the pointer at `[D]` is an
ASCII property name and the qword at `[D+0x30]` has low 16 bits `0x0001` and
`offset = qword >> 16`. This rule was verified on 10 descriptors:

| Class | Property | Descriptor | Metadata qword | Native offset |
|---|---|---|---|---|
| `BCS_PlayerProgressSubsystem` | `CurrentGameLevel` | `0x1478f35b0` | `0x19c0001` | `+0x19c` |
| `BCS_PlayerProgressSubsystem` | `CurrentCoins` | `0x1478f37a0` | `0x2380001` | `+0x238` |
| `BCS_PlayerProgressSubsystem` | `CurrentRound` | `0x1478f3af0` | `0x26c0001` | `+0x26c` |
| `BCS_PlayerProgressSubsystem` | `ClearedRound` | `0x1478f3b28` | `0x2700001` | `+0x270` |
| `BCS_PlayerProgressSubsystem` | `CurrentLevelWinCount` | `0x1478f3b78` | `0x2740001` | `+0x274` |
| `BCS_PlayerProgressSubsystem` | `MainGameRule` | `0x1478f3de0` | `0x2d00001` | `+0x2d0` |
| `BCS_SoulSubsystem` | `OnKeyItemsChanged` | `0x1478f6cb0` | `0x580001` | `+0x58` |
| `BCS_SoulSubsystem` | `OwnedKeyItemIDs` | `0x1478f6ef8` | `0xc80001` | `+0xc8` (TArray, count `+0xd0`) |
| `BCS_GameLevelDataAsset` | `ChallengeSkipOptions` | `0x1478efd50` | `0x400001` | `+0x40` (TArray, count `+0x48`) |
| `BCS_GameLevelDataAsset` | `RerollCostBase` | `0x1478efd88` | `0x500001` | `+0x50` |

Class identity strings (UTF-16LE, verified raw bytes):

- `BCS_GameLevelDataAsset` @ `0x1479039b0` (getter `0x144d0c0f0`, size `0x160`, ctor thunk `0x144d0e230`)
- `BCS_SoulSubsystem` @ `0x1479214f0` (getter `0x144cff6e0`, size `0x3c8`, ctor `0x144d10420`)
- `BCS_PlayerProgressSubsystem` @ `0x147919bd0` (getter `0x144cfba40`)

## U10 — Challenge rounds

### Function map

| Role | VA | `.pdata` chunks | SHA-256 (prefix) |
|---|---|---|---|
| Resolve current level record | `0x144e0aec0` | `0x2e + 0x86 + 0x7 = 0xbb` | `3231489b3237979f` |
| Lookup `ChallengeSkipOptions` cost | `0x144e0a690` | `0x51` | `752527d3622a7c97` |
| `CanAdvanceChallenge(progress, N)` | `0x144e08170` | `0xe3` | `7e27c371fa68f12c` |
| `AdvanceChallengeRounds(progress, N, cost)` | `0x144e13590` | `0x12e` | `c9047578c32ed44f` |
| `cond_ChallengeCanAdvance5` | `0x144d90be0` | `0x3a` | `a92ab999f8fed9c9` |
| `cond_ChallengeCanAdvance10` | `0x144d90b70` | `0x3a` | `5c5fe4ef5b78bd54` |
| `cmd_AdvanceChallengeRounds` ctor | `0x144d72540` | `0x2b` | `cd9a897040bd2729` |
| `cmd_AdvanceChallengeRounds` Execute | `0x144d72570` | `0x16 + 0x3e + 0x6 = 0x5a` | `3e81edaf3c128610` |
| `ChallengeMode` check | `0x144e0c540` | `0x41` | `a29ab6a132dcae78` |

### Decoded rules (confirmed)

`0x144e0aec0(progress, level)`:

```text
data = [progress+0x2d0] (MainGameRule)
if data == 0: return 0
idx = level - 1
if idx < 0 or idx >= [data+0x120]: return 0
entry = [data+0x118] + idx*0x28
obj = resolve_soft_ref(entry, 0x1414ae5b0)
if obj == 0 and [entry+8] != 0:
    call 0x1414d5a90(entry+8, 0, 0)
    obj = resolve_soft_ref(entry, 0x1414ae5b0)
if obj == 0 or class_check(0x144d0c0f0, [obj+0x10]) fails: return 0
return obj as UBCS_GameLevelDataAsset*
```

`0x144e0a690(progress, count)`:

```text
rec = 0x144e0aec0(progress, [progress+0x19c])   # CurrentGameLevel
if rec == 0: return -1
for pair in [rec+0x40] .. count [rec+0x48], stride 8:
    if int32(pair.key) == count: return int32(pair.value)
return -1
```

Pair layout is `{int32 Count, int32 Cost}` (`BCS_ChallengeSkipOption`, 8 bytes).

`0x144e08170(progress, N)` returns true iff all of:

1. `DemoBuild()` (`0x144480680`) is false.
2. `progress+0x2d0 != 0`; `[data+0x120] > 1`; `[progress+0x19c] == [data+0x120]`
   (only the last level can advance; with 5 cooked levels this is level 5).
3. `0x144e0aec0(progress, CurrentGameLevel) != 0`.
4. `ChallengeSkipOptions` has a pair with `Count == N` and `Cost >= 0`.
5. `byte [rec+0x90] != 0` (`AdvanceCondition.bEnabled`).
6. `win_count + 1 >= 1` signed (`win_count = [progress+0x274]`).
7. `N > 0` and `[progress+0x238] (CurrentCoins) >= Cost`.
8. `dword [rec+0xa8] (RequiredLevelWinCount) > 0`.
9. `(win_count + 1) + N <= [rec+0xa8]`.

`0x144e13590(progress, count, cost)` repeats the data/level/count/rec gates
and `bEnabled`, then requires `0x144e0a690(progress, count) == cost`, plus the
same `win_count+1>=1`, `count>0`, `cost>=0`, `coins>=cost`,
`RequiredLevelWinCount>0`, `(win_count+1)+count <= RequiredLevelWinCount`
gates. On success it mutates state:

```text
old_coins = [progress+0x238]
[progress+0x238] = int32(old_coins - cost)
if changed: broadcast 0x142302eb0(progress+0x40, {old_coins, new_coins})
0x144e12a30(progress, (win_count+1+count)-1)   # == win_count + count
dword [progress+0x1dc] = 0
byte  [progress+0x1e0] = 0
0x144e0d290(progress)   # if byte[progress+0x41a]==0: set 1, broadcast byte 1 at progress+0xb0
return true
```

`0x144d72540` ctor sets vtable `0x14785f288` and `dword [this+0x98] = 5`
(default `Count = 5`). `0x144d72570` Execute resolves context (`0x144d56740`)
and progress (`0x144d56d30`), reads `n = [cmd+0x98]`, computes
`cost = 0x144e0a690(progress, n)`, calls `0x144e13590(progress, n, cost)`, and
**always returns false** (`xor al, al`) even when the state mutation succeeded.
`0x144d90be0` / `0x144d90b70` call `0x144e08170(progress, 5)` / `(..., 10)`.
`0x144e0c540` returns true iff `!DemoBuild && data && [data+0x120] > 1 &&
[progress+0x19c] == [data+0x120]`.

### Origin of the 400 / 800 costs (confirmed; resolves prior blocker)

`ChallengeSkipOptions` is a native `TArray<BCS_ChallengeSkipOption>` at
`+0x40` on `UBCS_GameLevelDataAsset`. The instance/CDO constructor
`0x144de6870` (reached through the class constructor thunk `0x144d0e230`,
registered by class getter `0x144d0c0f0`) appends two records via
`0x14113f360`:

- at `0x144de69d7`: `c7 44 24 60 05 00 00 00` / `c7 44 24 64 90 01 00 00`
  → `{5, 0x190}` = `{5, 400}`
- at `0x144de6a10`: `c7 44 24 60 0a 00 00 00` / `c7 44 24 64 20 03 00 00`
  → `{10, 0x320}` = `{10, 800}`

The costs are instruction immediates, not packed data. Cooked
`analysis/gameplay/extracted/data/game_levels.json` has 5 assets and none
serializes `ChallengeSkipOptions`, so all five levels keep the constructor
defaults. Other constructor defaults observed in `0x144de6870`: `LevelIndex`
`+0x28 = 1`, `RerollCostBase` `+0x50 = 10`, `VictoryCoinMultiplier` `+0x54 = 2`,
`SoulDropCount` `+0x58 = 3`, `UniqueSoulDrawRate` `+0x5c = 80`,
`AdvanceCondition` zeroed at `+0x90..0xa8`, `[+0x14c] = 0x46`.

With cooked `DA_GameLevel_05.AdvanceCondition.RequiredLevelWinCount = 99`:
Count 5 requires `CurrentCoins >= 400` and `win_count <= 93`; Count 10
requires `CurrentCoins >= 800` and `win_count <= 88` (because the predicate
evaluates `(win_count+1)+N <= 99`).

## U15 — Level advance approval and round-start transition

### Actor identity correction (confirmed)

The `this` pointer in `0x144d72660`, `0x144e2e820`, `0x144e35b20`,
`0x144e34710`, `0x144e35e40`, and `0x144d90820` is a **`BCS_SoulSubsystem`**
object found in the world subsystem map at `[world+0x228]` (keyed by class
getter `0x144cff6e0`), **not** `BCS_PlayerProgressSubsystem`. Its fields:

- `+0x31a` byte: script approval flag, set by `0x144e29b80` (`0x144d72660`).
- `+0x319` byte: observed guard flag; nonzero blocks `TryAdvance` and clears `+0x31a`.
- `+0xc8`/`+0xd0`: `OwnedKeyItemIDs` TArray data/count (`int64` ids).
- `+0x58`: `OnKeyItemsChanged` broadcast used when lost key items are removed.

The player progress object is obtained by `0x144e2dc40(soul)`:
`world = 0x142f057b0()` → TMap at `world+0x100` keyed by class getter
`0x144cfba40` (`BCS_PlayerProgressSubsystem`).

### Function map

| Role | VA | `.pdata` chunks | SHA-256 (prefix) |
|---|---|---|---|
| `cmd_ApproveLevelAdvance` Execute | `0x144d72660` | `0x26 + 0x75 + 0x10 = 0xab` | `23dd88ff497f5d83` |
| Set approval byte | `0x144e29b80` | none (8 bytes) | — |
| `cond_AdvanceConditionMetOnWin` | `0x144d90820` | `0x2a + 0x75 + 0x15 = 0xb4` | `de45fac2a31d1dd7` |
| `AreAdvanceConditionsMet(soul, player, add)` | `0x144e2e820` | `0x18b` | `35606ba8d4efb362` |
| On-win condition impl | `0x144e35e40` | `0x4f` | `a5dc1f4b3054938a` |
| `TryAdvanceGameLevelOnRoundStart` | `0x144e35b20` | `0xa9 + 0x133 + 0x21 = 0x1fd` | `fd989dd18cc16312` |
| Resolve key item entry | `0x144e34710` | `0xaa` | `d2ed60dc806009d7` |
| `SetGameLevel` | `0x144e12940` | `0x7a + 0x3e + 0x31 = 0xe9` | `efcf07c24a8d6976` |
| `SetLevelWinCount` | `0x144e12a30` | `0x6e` | `bfdb1a99da91a7e6` |
| `TouchProgress` | `0x144e0d290` | `0x2f` | `4cc9ca57dd6bf176` |
| `GetPlayerProgress` | `0x144e2dc40` | `0x15 + 0x75 + 0x6 = 0x90` | — |
| `GetMaxLevel` | `0x144e0b640` | none | — |
| `GetClearedRound` | `0x144e0a7a0` | none (`mov eax,[rcx+0x270]; ret`) | — |

### Decoded rules (confirmed)

`0x144d72660` (`cmd_ApproveLevelAdvance` Execute):

```text
world = [rcx]->vtable[0x170]()
subsys = [world+0x228]
key = 0x144cff6e0(0)                 # BCS_SoulSubsystem class
entry = TMap_find(0x142f072e0, subsys+0x100, key)
if entry: call 0x144e29b80(entry)    # byte [entry+0x31a] = 1
return false                         # always xor al,al
```

`0x144e2e820(soul, player, add)`:

```text
if player == 0: return 0
max_level = 0x144e0b640(player)          # data ? max([data+0x120],1) : 1
lvl = min(max_level, [player+0x19c])
rec = 0x144e0aec0(player, lvl)
if rec == 0 or byte[rec+0x90] == 0: return 0
if byte[rec+0x91] != 0:                  # bRequireScriptApproval
    if byte[soul+0x31a] == 0: return 0   # numeric threshold skipped
else:
    if int32([player+0x274] + add) < int32([rec+0xa8]): return 0
for entry in RequiredKeyItems ([rec+0x98], count [rec+0xa0], stride 0x28):
    if qword [entry+8] == 0: continue
    if DemoBuild([entry+8]): return 0
    obj = resolve_soft_ref(entry, 0x1414ae5b0)
    if obj == 0 and [entry+8] != 0:
        call 0x1414d5a90([entry+8], 0, 0)
        obj = resolve_soft_ref(entry, 0x1414ae5b0)
    if obj == 0: return 0
    if class_check(0x144d053b0, [obj+0x10]) fails: return 0
    id = qword [obj+0x2c]
    if id == 0: return 0
    if id not in OwnedKeyItemIDs ([soul+0xc8]/[soul+0xd0]): return 0
return 1
```

`0x144e35e40(soul)`:

```text
player = 0x144e2dc40(soul)
if player == 0: return 0
add = ([player+0x270] ClearedRound < dword [player+0x26c] CurrentRound) ? 1 : 0
return 0x144e2e820(soul, player, add)
```

`0x144d90820` resolves the `BCS_SoulSubsystem` entry from `[world+0x228]` and
tail-jumps to `0x144e35e40`.

`0x144e35b20` (`TryAdvanceGameLevelOnRoundStart(soul)`), returns int32 `0/1`:

```text
if byte[soul+0x319] != 0: byte[soul+0x31a]=0; return 0
player = 0x144e2dc40(soul)
if player == 0: byte[soul+0x31a]=0; return 0
cur = [player+0x19c]
max = 0x144e0b640(player)
if cur >= max: byte[soul+0x31a]=0; return 0
if !0x144e2e820(soul, player, 0): byte[soul+0x31a]=0; return 0
0x144e12940(player, cur+1)              # SetGameLevel, clamped
if [player+0x19c] == cur: byte[soul+0x31a]=0; return 0
rec = 0x144e0aec0(player, [player+0x19c])
if rec == 0: byte[soul+0x31a]=0; return 1
for entry in KeyItemsLostOnLevelStart ([rec+0x70], count [rec+0x78], stride 0x28):
    id = 0x144e34710(soul, &out, entry)   # 0 on null/DemoBuild/unresolved/class fail, else [obj+0x2c]
    if id != 0 and [soul+0xd0] != 0:
        remove every qword == id in place from [soul+0xc8]; update count
        if any removed: broadcast 0x142302eb0(soul+0x58, ...)
byte[soul+0x31a]=0
return 1
```

`0x144e34710` resolves a key-item entry: `[entry+8]==0` → 0; `DemoBuild`
true → 0; resolve soft ref (retry `0x1414d5a90`); class check
`0x144d053b0` (`UBCS_KeyItemDataAsset`); output `qword [obj+0x2c]`, else 0.

`0x144e12940(progress, newLevel)`:

```text
max = data ? max([data+0x120], 1) : 1
new = clamp(newLevel, 1, max)
if [progress+0x19c] == new: return
old = [progress+0x19c]
[progress+0x19c] = new
[progress+0x274] = 0                         # CurrentLevelWinCount reset
broadcast 0x142302eb0(progress+0x120, {old, new})
world = 0x142f057b0(progress); if world:
    obj = 0x144de9ec0(world); if obj: 0x141304720(&{old,new}, 0x14793bdb8); 0x144ddb730(obj, new)
if byte[progress+0x41a] == 0: byte[progress+0x41a]=1; broadcast byte 1 on progress+0xb0
```

`0x144e12a30(progress, value)`:

```text
v = max(0, value)
if [progress+0x274] == v: return
[progress+0x274] = v
byte[progress+0x1a0] = (dword[progress+0x26c] % 10 == 0)
if byte[progress+0x41a] == 0: byte[progress+0x41a]=1; broadcast byte 1 on progress+0xb0
```

`0x144e0d290(progress)`: if `byte[progress+0x41a] == 0`, set it to 1 and
broadcast byte 1 at `progress+0xb0`.

### Cooked `AdvanceCondition` / `KeyItemsLostOnLevelStart` cross-check

From `analysis/gameplay/extracted/data/game_levels.json` (5 assets):

| Asset | `bEnabled` | `bRequireScriptApproval` | `RequiredLevelWinCount` | `RequiredKeyItems` | `KeyItemsLostOnLevelStart` |
|---|---|---|---|---|---|
| `DA_GameLevel_01` | true | omitted (false) | omitted (ctor 0) | Silver | — |
| `DA_GameLevel_02` | true | omitted (false) | omitted (ctor 0) | Gold | — |
| `DA_GameLevel_03` | true | true | 3 | GoddessFragment | Silver, Gold |
| `DA_GameLevel_04` | true | omitted (false) | 3 | — | — |
| `DA_GameLevel_05` | true | omitted (false) | 99 | — | — |

Consequences for the cooked game: L1→L2 needs Silver; L2→L3 needs Gold and
L3's `KeyItemsLostOnLevelStart` strips Silver and Gold; L3→L4 is blocked unless
the script approval byte was set via `cmd_ApproveLevelAdvance`, in which case
the numeric win threshold is ignored, and GoddessFragment must be owned;
L4→L5 needs 3 wins; L5 cannot advance further (`cur >= max`).

## DemoBuild stub byte verification (confirmed; corrects peer prose)

- `0x144480680`: bytes `32 c0 c3 cc` = `xor al, al; ret; int3` → returns
  **false** in the shipping build. Some peer prose quoted `33 c0 c3`; the raw
  first byte is `0x32`, verified independently by the probe.
- `0x144d90f80`: `e9 fb f6 6e ff` = `jmp 0x144480680`.
- Callers treat true as failure: `0x144e08170`, `0x144e13590`, `0x144e0c540`
  return false; `0x144e2e820` and `0x144e34710` fail/resolve-to-0 for the
  key-item entry.

## Confidence, limits, and open items

- **Confirmed:** every VA, chunk span, SHA-256 prefix, byte check, property
  metadata qword, constructor immediate, and rule above; verified by
  `tools/rev/p06_agent23_probe.py --check` (262 checks passed against the
  shipping exe) and 14 unit tests / 62 deterministic vectors.
- **Observed raw offsets without a matched reflected property name in this
  slice:** `BCS_PlayerProgressSubsystem` `+0x1dc` (dword cleared on challenge
  advance), `+0x1e0` (byte cleared), `+0x1a0` (byte set from
  `CurrentRound % 10 == 0`), `+0x41a` (byte first-touch flag), `+0xb0`
  (broadcast field); `BCS_SoulSubsystem` `+0x319`, `+0x31a`. The logic does not
  depend on names, only offsets.
- **Not decoded in this slice:** payload structs of broadcasts
  `0x142302eb0` on `progress+0x40`, `progress+0x120`, `progress+0xb0`,
  `soul+0x58`, and downstream world notification
  `0x144de9ec0`/`0x144ddb730`; these are modeled as events only.
- **Not claimed:** PS4 hardware/runtime behavior. This is host static evidence
  only.

## Reproduce

From the repository root (requires the original exe in the cache):

```powershell
python -X utf8 tools\rev\p06_agent23_probe.py --check
python -X utf8 tools\rev\p06_agent23_model.py --vectors analysis\rev\p06_agent23_u10_u15_vectors.json
python -X utf8 -m unittest tests.rev.test_p06_agent23_u10_u15 -v
```
