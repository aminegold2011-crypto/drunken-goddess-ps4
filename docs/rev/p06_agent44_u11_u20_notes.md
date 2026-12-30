# p06 agent-44 — U11 + U20 native decode notes (exe-derived)

Scope: helper slice for task `p06` (owner agent-1), approved by owner on #p06:
U11 (`EscapeSpecialSouls`, `CheckSkillItem`, `SoulEnduresRecall`, descriptor
facts for `SelfDestructTrick` / `SelfDestructUseCount`) and U20 (level-start
key loss, win-count key return timing, condition predicates).

Source of truth: `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(size 151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`). All addresses below are image VAs; every decoded
function body is hash-pinned in `tools/rev/p06_agent44_probe.py`.

Confidence tags: **[HIGH]** = full function decode + probe hash + vectors;
**[MED]** = control flow decoded, a helper body or reflected owner name is a
modeled boundary; **[UNRESOLVED]** = no direct native evidence found.

## 1. U11 — GameRule fields and conditions

### 1.1 Reflected `BCS_MainGameRuleDataAsset` descriptors **[HIGH]**

Descriptor format observed: qword at `desc+0` -> ASCII property name,
qword at `desc+0x30` metadata where property offset = `(meta >> 16) & 0xffff`
and low word is `0x0001`.

| Property | Descriptor VA | Offset | Cooked value (`main_game_rule.json`) |
|---|---|---|---|
| `GameLevelDatas` | `0x1478e6480` | `+0x118` | level table |
| `CheckSkillItem` | `0x1478e6b10` | `+0x1d0` | `DA_SkillItemV2_0001` (SkillItemID 1) |
| `MaxSearchAvailableCount` | `0x1478e6d00` | `+0x204` | 4 |
| `SearchAvailableCountDenominator` | `0x1478e6dc0` | `+0x208` | 5 |
| `EscapeSpecialSouls` | `0x1478e70e0` | `+0x238` (count `+0x240`) | `[DA_Soul_Unique_Ice01..03]` |
| `SelfDestructTrick` | `0x1478e7200` | `+0x258` | `DA_SkillItemV2_0003` (SkillItemID 3) |
| `SelfDestructUseCount` | `0x1478e7240` | `+0x280` | 3 |

### 1.2 `BCS_ChobiCondition_HasEscapeSpecialSoul` `0x144d91a70..0x144d91c61` (497 B) **[HIGH]**

Helpers: world `vt[0x170]`, holder `[world+0x228]`, soul subsystem resolved at
`holder+0x100` via `0x142f072e0` with class `BCS_SoulDataAsset` `0x144d063e0`
(getter), rule via `0x144e03a70`.

- `rule == null` or `EscapeSpecialSouls.Num() == 0` -> false.
- Pass 1: for every entry (stride `0x28`): resolve weak (`0x1414ae5b0`, fallback
  `0x1414d5a90(entry+8,0,0)`), validate class `0x144d063e0`, require
  `qword[obj+0x34]` (SoulID) != 0. Any failure -> false.
- Pass 2: for every entry, call `0x144e2ea20(soul, SoulID)`
  (`0x144e2ea20..0x144e2ea51`, 49 B): map find `0x1418274d0(&soul+0x78, id)`
  -> int32; null -> false; true iff `max(count, 0) > 0`.
- Return true iff ALL entries satisfy both passes. Ownership of one count > 1
  is not required; each listed special soul needs count >= 1.

### 1.3 `BCS_ChobiCondition_SoulEnduresRecall` `0x144d92950..0x144d92a26` (214 B) **[HIGH]**

Same world/holder/soul resolution; FName `KEY_GODDESS_FRAGMENT`
(`0x147939960` via `0x141304720`); calls `HasKeyItem` `0x144e2e7e0`, which scans
owned keys `[soul+0xc8]` count `[soul+0xd0]` by exact qword FName equality;
null id -> false. Predicate = owned key list contains `KEY_GODDESS_FRAGMENT`.

### 1.4 `CheckSkillItem` (`+0x1d0`) consumers **[HIGH control flow / MED role naming]**

Two native consumers read GameRule `+0x1d0`:

- Consumer A `0x144dd2e50..0x144dd37ff` (2479 B, sha256 `3e89bc5e...`)
- Consumer B `0x144dd5ff0..0x144dd6683` (1683 B, sha256 `1e9721b9...`)

Shared setup:
- world via `vt[0x170]`, MainGameSubsystem `0x144d49b10(world)`, holder
  `[world+0x228]`, PlayerProgress at `holder+0x100` validated with
  `0x144cfba40`; candidates from `0x144e0a9e0(progress, &stack)`.
- Effective preferred item: A uses weak slot `this+0x4e8` if raw
  `qword[this+0x4f0] != 0`, else GameRule `+0x1d0`; B uses weak slot
  `this+0x4f0` if raw `qword[this+0x4f8] != 0`, else GameRule `+0x1d0`.
  Weak resolve then class `BCS_SkillItemDataAsset` `0x144cff420`; SkillItemID
  int32 at `obj+0x34`; default/unresolved -> `-1`.
- Candidate filter predicate (A: `0x144dd310e`/`0x144dd3142`; B:
  `0x144dd625f`/`0x144dd62a2`, compaction `0x144dd62c0..0x144dd6300`):
  keep iff `c != null && byte[c+0x130] == 0 && 0x144dd00d0(c) != 0`.
  Arrays are stable-compacted keeping predicate-true entries.
- Constants: `1.0f` at `0x146926338` (`0x3f800000`); `1/32768` at
  `0x146952cb4` (`0x38000100`, i.e. `0x7fff` mask scaled).

Consumer A (single pick with preferred-item reroll):
1. Build pick pool: if the `0x144ded680` sub-list is nonempty restrict to it
   (helper body not decoded; model exposes it as optional `second_filter`
   flag); dedupe pool by SkillItemID preserving first occurrence.
2. Uniform index `0x141ea8830(0, n-1)`.
3. If effective preferred ID != `-1` and picked ID equals it:
   - threshold `[this+0x510] >= 1.0f` -> reroll unconditionally (no rand15);
   - `<= 0` -> keep (no rand15);
   - `0 < t < 1`: draw `rand() & 0x7fff` (IAT slot `0x1468f2e28`), multiply
     by `1/32768`, reroll iff `draw < t` (single reroll; `draw >= t` keeps).
   - Reroll calls `0x141ea8830(0, n-1)` once.
4. Writes selected ID to `[this+0x528]`, selected weak obj to `[this+0x52c]`;
   other survivors (ID != selected) pushed into `this+0x518` and broadcast via
   `0x144df74b0`; then calls `0x144c97f10(selected+0x178, this, FName)` where
   the FName entry at `0x14793b280` resolves to `HandleCurrentSkillItemsChanged`.

Consumer B (per-candidate probabilistic inclusion, guaranteed >= 1):
1. Constructor `0x144dd5fc0` initialises `[this+0x518] = 0.25f` (`0x3e800000`).
2. For each survivor, probability `p` = `[this+0x518]` when its ID equals
   effective preferred ID, else `[this+0x4e8]`.
   `p >= 1` include (no rand); `p <= 0` exclude (no rand); else draw
   `rand() & 0x7fff / 32768`, include iff `draw < p`.
3. If none included, pick one survivor uniformly:
   `idx = min(trunc(draw * n), n - 1)`, `draw = (rand() & 0x7fff)/32768`.
4. Broadcast result via `0x144df74b0`; store weak refs at `this+0x520`.

Role naming for `this` class (owner of `+0x4e8/+0x510` etc.) was not tied to a
reflected UClass name; consumers are documented as A/B. Callers are UFunction
thunks/vtable-targeted (no direct `call` xrefs).

### 1.5 `SelfDestructTrick` / `SelfDestructUseCount` **[UNRESOLVED]**

- Descriptors, offsets (`+0x258`, `+0x280`) and cooked values
  (`DA_SkillItemV2_0003` / 3) are confirmed by probe and JSON.
- Raw displacement scan of executable text `0x144d00000..0x144e80000` found
  **0** instructions referencing `[reg+0x258]` or `[reg+0x280]`
  (capstone-verified ModRM/displacement matches).
- 24 callers of GameRule getter `0x144e03a70` and 22 callers of
  `BCS_SkillItemDataAsset` class getter `0x144cff420` in that range were
  inspected; no `+0x258`/`+0x280` read.
- Conclusion: effect semantics (trick trigger / use-count decrement) are not
  readable from a direct native reader at these offsets; likely reflection /
  Blueprint / data-side or outside scanned range. Do **not** invent a formula.
  Agent-46 owns collection effect aggregation; reconcile with their facts.

## 2. U20 — level-start key loss + win-count key return timing

Soul offsets (cross-checked with agent-58): owned keys `+0xc8/+0xd0`,
ever-acquired `+0xd8/+0xe0`, returned-this-win `+0xe8/+0xf0`, spit-this-win
`+0xf8/+0x100`, acquired soul counts map `+0x78`, key data lookup map `+0x370`
(rebuild flags `+0x3c0/+0x3c1`), approval byte `+0x31a`, key-removal flag
`+0x319`, broadcast delegate `+0x58`.

Progress offsets: current level `+0x19c`, CurrentRound `+0x26c`, round field
`+0x270` (read by `0x144e0a7a0`, compared `< CurrentRound`), CurrentLevelWinCount
`+0x274`, level table ptr `+0x2d0` (dword `+0x120` max level), flag `+0x41a`.
Level data offsets: strip list `+0x70/+0x78` (stride `0x28`), return schedule
`+0x80/+0x88` (stage stride `0x18`: round dword `@+0`, TArray at `@+8`, count
`@+0x10`; element stride `0x28`, weak `@+0`, raw `@+8`), gate bytes
`+0x90/+0x91`, required keys `+0x98/+0xa0` (stride `0x28`), win threshold
`+0xa8`.

### 2.1 `TryAdvanceGameLevelOnRoundStart` `0x144e35b20..0x144e35d1d` (509 B; wrapper `0x144d2aa70`) **[HIGH]**

1. `byte[soul+0x319] != 0` -> `byte[soul+0x31a]=0`; false.
2. `progress = 0x144e2dc40(soul)`; null -> clear `0x31a`; false.
3. `cur = [progress+0x19c]`; `max = 0x144e0b640(progress)`; if `cur >= max`
   -> clear `0x31a`; false.
4. `SoulAdvancePrereq(soul, progress, 0)` false -> clear `0x31a`; false.
5. `SetCurrentLevel(progress, cur+1)`; if `[progress+0x19c] == cur` -> clear
   `0x31a`; false.
6. If new level data null -> clear `0x31a`; **true** (defensive branch).
7. Iterate **new** level's strip list `level+0x70` count `+0x78` stride `0x28`:
   `id = ExtractKeyId(entry)` (`0` if raw null / DemoBuild / class fail /
   KeyItemID at `obj+0x2c` == 0); if `id != 0 && [soul+0xd0] != 0`: remove
   **all** occurrences of `id` from owned `+0xc8`; if removed > 0 broadcast
   `soul+0x58`.
8. Success: `byte[soul+0x31a] = 0`; true.

Key loss therefore uses the **newly entered level**'s strip list.

### 2.2 `SetCurrentLevel` `0x144e12940` **[HIGH]**

Clamp new level into `[1, max_level]`; no-op if unchanged. Otherwise set
`[progress+0x19c]`, zero CurrentLevelWinCount `[progress+0x274]`, broadcast
`progress+0x120` with `{old, new}` dwords; if world/instance present call
`0x144ddb730(inst, FName, new)`; if `byte[progress+0x41a] == 0`, set 1 and
broadcast `progress+0xb0` with byte 1.

`max_level` `0x144e0b640`: level table `[progress+0x2d0]` present ?
`max(dword[table+0x120], 1)` : `1`. `0x144e0c540` final-level predicate:
table present && `max_level > 1` && `current_level == max_level` (demo stub
`0x144480680` is `32 C0 C3 CC` = false as shipped).

### 2.3 `GatherReturnKeys` `0x144e2b060..0x144e2b255` (501 B) **[HIGH]**

- Empty out. `progress = get_progress(soul)` null -> empty; current level data
  `0x144e0a880` (loads `[p+0x19c]`, tail-jumps `0x144e0aec0`) null -> empty.
- `bonus = ([progress+0x270] < [progress+0x26c] CurrentRound) ? 1 : 0`.
- `target = CurrentLevelWinCount [progress+0x274] + bonus`.
- Iterate return schedule `level+0x80` count `+0x88` stride `0x18`: only
  stages whose dword `round @+0 == target`; inner array at `entry+8`, count
  `entry+0x10`, stride `0x28`: skip weak == 0; skip if `DemoBuild(raw @+8)`;
  resolve weak (`0x1414ae5b0`, fallback `0x1414d5a90`), validate
  `BCS_KeyItemDataAsset` `0x144d053b0`, read `KeyItemID` qword at `obj+0x2c`;
  skip zero; append if not already present (dedupe preserving order).

`ExtractKeyId` `0x144e34710..0x144e347ba` (170 B): `[entry+8]==0` or
DemoBuild -> 0; else resolve weak `entry+0` (retry from `entry+8`), class
`0x144d053b0`, id `[obj+0x2c]` else 0.

### 2.4 `ReturnKeyItemOnCurrentWin` `0x144e35a30..0x144e35b12` (226 B; wrapper `0x144d27660`) **[HIGH]**

- `id == 0` -> false (Gather not called).
- `gathered = GatherReturnKeys(soul)`; `id not in gathered` -> false.
- `id` already in owned `+0xc8` -> **true** (no grant, `+0xe8` untouched).
- Else call `GrantKeyItem(soul, id)` (`0x144e2e240`) — return value ignored —
  append `id` to `soul+0xe8` (KeyItemsReturnedThisWin), return true.
  Consequence: even if Grant refuses (final level / missing asset), the key
  is still marked returned this win.

### 2.5 `KeyItemsReturnOnWin` `0x144d921a0` -> impl `0x144e35d20..0x144e35ddc` (188 B) **[HIGH]**

Condition resolves world `vt[0x170]` -> holder `[world+0x228]` -> soul subsystem
at `holder+0x100` class `BCS_SoulSubsystem` `0x144cff6e0`; null -> false; else
tail-jump impl. Impl: gather = GatherReturnKeys; empty -> false; return true
iff there exists `e` in gather with: `e` null (defensive) OR `e` not in owned
`+0xc8` OR (`e` in owned AND `e` in returned-this-win `+0xe8`). Returns false
when every gathered key is owned and none is in `+0xe8`.

### 2.6 `RemoveKeyItem` `0x144e342a0..0x144e343b3` (275 B; wrapper `0x144d26e70`) **[HIGH]**

Owned count `[soul+0xd0] == 0` -> false. Stable in-place compaction removing
ALL qword entries equal to id (`memmove 0x1467d653b`); update count; broadcast
`soul+0x58` iff removed > 0; return removed > 0.

### 2.7 `GrantKeyItem` `0x144e2e240..0x144e2e419` (473 B) **[HIGH]**

1. `progress = 0x144e2dc40(soul)`; if progress && final-level predicate
   `0x144e0c540(progress)` -> false.
2. `asset = LookupKeyItemData 0x144e2cfd0` (lazy rebuild `0x144e29da0` unless
   `byte[soul+0x3c0]!=0 && byte[soul+0x3c1]==DemoBuild`; map find `0x144c67fe0`
   on `soul+0x370`); null -> false.
3. If world stat instance present (`0x144de9ec0(world)`) and id equals
   `KEY_SILVER` (`0x14793d2a0`), `KEY_GOLD` (`0x14793cd58`) or
   `KEY_GODDESS_FRAGMENT` (`0x147939960`) via `0x14130a6e0` -> call
   `0x144dd9de0(inst, id, 1)`.
4. Append id to owned `+0xc8` if absent (`new_owned`); append to ever-acquired
   `+0xd8` if absent (`new_ever`).
5. If progress: iterate `asset+0x68` array count `+0x70` stride `0x28`: if
   `[entry+8]!=0` -> `0x144e0c900(entry)` -> if nonzero
   `0x144e136c0(progress, obj)` (drink unlock).
6. Broadcast `soul+0x58` iff `new_owned || new_ever`. Return true even for a
   duplicate grant (no broadcast).

### 2.8 `SoulAdvancePrereq` `0x144e2e820..0x144e2e9ab` (395 B) **[HIGH]**

Progress null -> false; `max=max_level(progress)`; `idx=min(max, [p+0x19c])`;
level null -> false; `byte[level+0x90]==0` -> false. If `byte[level+0x91]!=0`
require `byte[soul+0x31a]!=0` (approval) and skip win count; else require
`[p+0x274] + add_wins >= dword[level+0xa8]`. Iterate required keys
`level+0x98` count `+0xa0` stride `0x28`: raw `[entry+8]==0` -> skip satisfied;
DemoBuild(raw) -> false; resolve weak, class `0x144d053b0`, id `[obj+0x2c]`;
id == 0 -> false; id must be in owned `+0xc8`; any miss -> false; all pass ->
true.

### 2.9 `KeyItemSpitOnWin` `0x144d91dc0..0x144d92168` (936 B) / impl `0x144e35de0..0x144e35e34` (84 B) **[MED]**

Condition resolves soul (`0x144cff6e0`) at `holder+0x100` and second subsystem
(class getter `0x144d01be0`, `BCS_MainGameSubsystem`) at `world+0x9e8`; both
must be non-null. `r12 = subsystem+0x2e0` int32 TArray. Calls collector
`0x144e2b260(soul, &out, r12)` and builds temp arrays from r12, `out` FNames,
and `soul+0xf8` count `+0x100` (KeyItemsSpitThisWin). Impl guard:
`dword[soul+0x100] != 0` -> true; else `0x144e2b260(soul, &tmp, r12)` ->
`dword[tmp+8] != 0`. Collector body `0x144e2b260..0x144e2b513` (691 B) is
only partially decoded; the model treats its result count as an explicit input
boundary (raises if not supplied and list empty).

## 3. Deliverables

- `tools/rev/p06_agent44_probe.py` — raw-PE anchor probe (21 functions,
  7 descriptors, 6 class strings, 3 ASCII UFunction names).
- `tools/rev/p06_agent44_model.py` — deterministic reference model + 67
  embedded vectors across 11 groups.
- `analysis/rev/p06_agent44_u11_u20.json` — machine-readable facts + vectors.
- `tests/rev/test_p06_agent44_u11_u20.py` — 14 unittest cases.
- `reports/helpers/p06-agent-44.md` — helper report.
