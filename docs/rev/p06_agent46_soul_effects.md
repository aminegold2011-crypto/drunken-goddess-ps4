# p06 agent-46 — `BCS_SoulSubsystem` soul effect totals, queries and lifecycle

## Scope

Additive helper slice for **p06** (search/collection rules), owner `agent-1/p06`.
It recovers, from the original Windows shipping executable, the
`BCS_SoulSubsystem` soul-collection effect state:

- all 9 public soul-modifier getters (`GetFreeChangeCount`,
  `GetHandLimitBonus`, `GetPassiveAlcoholMaxBonus`, `GetPassiveTotals`,
  `GetPendingNextRoundAlcoholMaxBonus`, `GetRoundAlcoholMaxBonus`,
  `GetRoundCoinGainedMultiplier`, `GetRoundTotals`, `IsRoundEffectsActive`);
- passive-effect accumulation and cached-totals recalculation
  (`RecalcPassiveTotals`, `AccumulatePassiveEffect`, `RoundTotalsEqual`);
- next-round effect accumulation, special-drink rate map, pending-round
  application and clearing (`AccumulateRoundEffect`, `ApplyPendingNextRoundEffects`,
  `ClearRoundEffects`, `GetSpecialDrinkRateMultiplier`);
- effect-state save/restore/reset lifecycle and the asset-map registry gate
  (`WriteToSave`, `RestoreFromSave`, `ResetRunState`, `RebuildAssetMaps`).

It does **not** touch owner files or peer helper files. Evidence bundle:
`tools/rev/p06_agent46_soul_effects_probe.py`,
`analysis/rev/p06_agent46_soul_effects.json`,
`tests/rev/test_p06_agent46_soul_effects.py`.

### Source pin (CONFIRMED)

| Item | Value |
| --- | --- |
| File | `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (never committed) |
| Size | 151,393,064 bytes |
| SHA-256 | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` |
| ImageBase | `0x140000000` |
| Evidence schema | `dgps4.p06.agent46.soul_effects.v1` |

**Confidence labels.** *CONFIRMED* = raw exe byte anchors (117), full-function
SHA-256 digests (23), name-table pairs (9), rel32 call sites (43) and
deterministic vectors (25) all verified against the pinned exe. *HYPOTHESIS* /
*BLOCKER* = explicitly marked below. Only the 9 public UFUNCTION names come from
the reflection name table; internal routine names are descriptive
(`inferred_descriptive_name`).

## Layout (CONFIRMED from disassembly)

### `BCS_SoulModifierTotals` — size `0x68`

| Offset | Field | Type | Default |
| --- | --- | --- | --- |
| `+0x00` | `AlcoholMaxBonus` | int32 | 0 |
| `+0x04` | `FreeChangeCountBonus` | int32 | 0 |
| `+0x08` | `HandLimitBonus` | int32 | 0 |
| `+0x0c` | `RequiredAlcoholOffset` | int32 | 0 |
| `+0x10` | `CoinGainedMultiplier` | float32 | `1.0f` |
| `+0x18` | `SpecialDrinkRates` | `TMap<int32,float32>` | empty; find-or-add default `1.0f` |

Map entry stride is `0x10` (key int32 at `+0x00`, float32 value at `+0x04`).

### `BCS_SoulDataAsset` effect fields

| Offset | Field | Evidence |
| --- | --- | --- |
| `+0x30` | `bIsEnabled` (byte) | `RebuildAssetMaps` checks `byte[asset+0x30] != 0` |
| `+0x34` | `SoulID` (FName, 8 B) | SoulCache key; skipped when packed FName == 0 |
| `+0x158` / `+0x160` | `SupersedesSoulIDs` TArray ptr / count | pass 1 of `RecalcPassiveTotals` |
| `+0x1c8` | `PassiveEffect` | `{int32 AlcoholMaxBonus, int32 FreeChangeCountBonus, int32 HandLimitBonus}` |
| `+0x1d8` | `NextRoundEffect` (size `0x38`) | see below |

`BCS_SoulNextRoundEffect` (`soul+0x1d8`):

| Offset | Field | Notes |
| --- | --- | --- |
| `+0x00` | `CoinGainedMultiplier` (float32) | default `1.0f` (predicate `0x144e36370` compares against `0x146926338` with `1e-8f` epsilon `0x14693de04`, bytes `77cc2b32`) |
| `+0x04` | `FreeChangeCountBonus` (int32) | |
| `+0x08` | `AlcoholMaxBonus` (int32) | |
| `+0x0c` | `RequiredAlcoholOffset` (int32) | |
| `+0x10` | `DrawSkillItemCount` (int32) | draw output gate `> 0` |
| `+0x18` | `DrawSkillItemCandidates` TArray (stride `0x30`) | copied when `DrawSkillItemCount > 0` |
| `+0x28` | `SpecialDrinkRateBoosts` TArray (stride `0x30`) | element: soft `Drink` object `+0x00`, `RateMultiplier` float32 `+0x28` |

### `BCS_SoulSubsystem` effect state

| Offset | Field |
| --- | --- |
| `+0x58` / `+0x68` | multicast delegates `OnKeyItemsChanged` / `OnSoulModifiersChanged` |
| `+0x78` | `AcquiredSoulCounts` `TMap<FName,int32>` (entry stride `0x14`; count at entry `+0x08`) |
| `+0xc8`, `+0xd8`, `+0xe8`, `+0xf8` | `OwnedKeyItemIDs`, `EverAcquiredKeyItemIDs`, `KeyItemsReturnedThisWin`, `KeyItemsSpitThisWin` |
| `+0x108` | `PendingNextRoundSoulIDs` `TArray<FName>` |
| `+0x118` | `RecentAcquiredSoulIDs` `TArray<FName>` (restore trims to last 5) |
| `+0x128` / `+0x130` | `LastAcquireTrickChanges` int32 + ptr |
| `+0x140` | `SearchAssignments` `TMap<enum,FName>` |
| `+0x248` | `CachedPassiveTotals` (`BCS_SoulModifierTotals`, ends `+0x2b0`) |
| `+0x2b0` | `ActiveRoundTotals` (`BCS_SoulModifierTotals`, ends `+0x318`) |
| `+0x318` | `active_round_effects_flag` (bool byte; native, unnamed in reflection list) |
| `+0x31a` | `advance_approval_flag` (bool byte; cleared by restore/reset) |
| `+0x320` | `SoulCache` `TMap<FName,UObject*>` |
| `+0x370` | `KeyItemCache` `TMap<FName,UObject*>` |
| `+0x3c0` / `+0x3c1` | `asset_maps_built_flag` / `cached_demobuild_result` |

`BCS_SaveGame` effect subset: `+0x1f0` `AcquiredSoulCounts`, `+0x240` owned key
items, `+0x250` ever-acquired key items, `+0x260` pending next-round soul IDs,
`+0x270` recent acquired soul IDs.

`ApplyPendingNextRoundEffects` output element — size `0x18`:

| Offset | Field |
| --- | --- |
| `+0x00` | `DrawSkillItemCount` (int32) |
| `+0x08` | `DrawSkillItemCandidates` TArray (copied from `NextRoundEffect+0x18` via `0x144e27570` / `0x144cee780`) |

## Public getters and wrapper ABI (CONFIRMED)

Public UFUNCTION wrappers take `rcx=this`, `rdx=blueprint Frame`, `r8=out`; each
bumps `qword [rdx+0x20]` by `(old!=0)+old`, then either reads a direct field or
calls an internal implementation and stores `eax`/`al` to `[r8]`. Inline
field getters have **no** registry gate; the internal routines that resolve
souls perform the stale-cache check.

| Name | Wrapper | Return | Body |
| --- | --- | --- | --- |
| `GetFreeChangeCount` | `0x144d1f830` (43 B) | int32 | calls `0x144e2da80`: `mov eax,[rcx+0x2b4]; add eax,[rcx+0x24c]; ret` — `i32(ActiveRoundTotals.FreeChangeCountBonus + CachedPassiveTotals.FreeChangeCountBonus)`, wraps mod 2^32 |
| `GetHandLimitBonus` | `0x144d1faa0` (31 B) | int32 | inline `i32[this+0x250]` (cached passive) |
| `GetPassiveAlcoholMaxBonus` | `0x144d20130` (31 B) | int32 | inline `i32[this+0x248]` |
| `GetPassiveTotals` | `0x144d20340` (314 B) | `BCS_SoulModifierTotals` | stages fields `+0x248..+0x258`, deep-copies TMap `+0x260` (`0x141189300`), assigns out via `0x144d14460` |
| `GetPendingNextRoundAlcoholMaxBonus` | `0x144d20480` (43 B, calls impl `0x144e2db80` 178 B) | int32 | refreshes SoulCache if stale (`0x144e29da0`); iterates `PendingNextRoundSoulIDs` `+0x108`; lookup `0x144c67fe0`; skip missing/null; add `i32[soul+0x1e0]` (`NextRoundEffect.AlcoholMaxBonus`); duplicates summed per list entry |
| `GetRoundAlcoholMaxBonus` | `0x144d20960` (31 B) | int32 | inline `i32[this+0x2b0]` |
| `GetRoundCoinGainedMultiplier` | `0x144d20980` (31 B) | float32 | inline `f32[this+0x2c0]` |
| `GetRoundTotals` | `0x144d209a0` (314 B) | `BCS_SoulModifierTotals` | stages `+0x2b0..+0x2c0`, deep-copies TMap `+0x2c8` (`0x141189300`), assigns out via `0x144d14460` |
| `IsRoundEffectsActive` | `0x144d23d30` (32 B) | bool | inline `byte[this+0x318] != 0` |

`GetSpecialDrinkRateMultiplier 0x144e2e120` (135 B, internal descriptive name)
reads `TMap` at `this+0x2c8` (`ActiveRoundTotals.SpecialDrinkRates`) with int32
key `edx`, returns the stored float32 or the default `1.0f` (`0x146926338`).

## Aggregation and lifecycle rules (CONFIRMED)

All totals default via `DefaultTotals 0x144e365b0` (473 B): zero the four
int32 fields, write `1.0f` at `+0x10`, reset the TMap at `+0x18`.
`RoundTotalsEqual 0x144e36140` (76 B) compares the four dwords, the float at
`+0x10` (`ucomiss`), then TMap equality via `0x144e363b0`.

### Passive path

- `AccumulatePassiveEffect 0x144e36350` (17 B) adds **only** `eff+0/+4/+8` into
  `acc+0/+4/+8` with 32-bit adds. It ignores `RequiredAlcoholOffset`,
  `CoinGainedMultiplier`, and `SpecialDrinkRates`.
- `RecalcPassiveTotals 0x144e32490` (1469 B, `rcx=this`, `dl=notify`):
  1. Refresh asset maps if stale (same registry gate).
  2. **Pass 1** iterates `AcquiredSoulCounts +0x78` (entry stride `0x14`, count
     at `entry+0x08`). For each entry with `count > 0`, resolve the soul via
     `SoulCache` and insert every FName in `SupersedesSoulIDs` (`soul+0x158`
     ptr, `+0x160` count) into a temporary `TSet<FName>` (`0x1411dc8a0`),
     **skipping** any target equal to the soul's own map key.
  3. **Pass 2** iterates entries with `count > 0`; skips keys in the superseded
     set; resolves the soul (skip if missing/null); calls the passive
     accumulator **exactly `count` times** on `soul+0x1c8`.
  4. Computes totals initialized to ints 0, coin `1.0f`, empty map. Compares
     against cached `this+0x248` via `0x144e36140`. If equal: returns false with
     no mutation and no broadcast. If different: copies fields and deep-copies
     the TMap into `+0x248`; if `notify != 0` broadcasts `OnSoulModifiersChanged`
     at `+0x68` via `0x142302eb0`; returns true.
  - Zero-count and negative-count entries are ignored in both passes, so they
    can neither contribute nor supersede. A `count > 0` soul with an all-zero
    passive effect still suppresses its listed targets.

### Next-round path

- `AccumulateRoundEffect 0x144e36190` (445 B):
  - scalar order: `acc+0x00 += effect+0x08` (`AlcoholMaxBonus`),
    `acc+0x0c += effect+0x0c` (`RequiredAlcoholOffset`),
    `acc+0x04 += effect+0x04` (`FreeChangeCountBonus`),
    `acc+0x10 = f32(acc+0x10 * effect+0x00)` (`CoinGainedMultiplier`).
    `HandLimitBonus` (`acc+0x08`) is untouched.
  - `SpecialDrinkRateBoosts` (`effect+0x28` ptr, `+0x30` count, stride `0x30`):
    skip when `qword[elem+8] == 0`; resolve soft object at `elem+0` via
    `0x1414ae5b0`; if null and `[elem+8] != 0`, load via `0x1414d5a90` and
    re-resolve; skip if still null. Require `IsA(BCS_DrinkDataAsset)` via
    `0x144cecea0`; read `DrinkID = i32[obj+0x34]`, skip if 0. Find-or-add in
    `acc+0x18` TMap with default `1.0f` (`0x141d97970`), then multiply the
    entry value `entry+0x04` by `f32[elem+0x28]` (`movss xmm0,[rbx+0x20]` at
    `0x144e36312` with `rbx = elem+8`, i.e. element `+0x28`). Duplicate DrinkIDs
    multiply repeatedly.
- `ApplyPendingNextRoundEffects 0x144e29b90` (523 B, `rcx=this`,
  `rdx=out TArray`):
  1. Zero the caller-provided output TArray.
  2. Reset `ActiveRoundTotals +0x2b0` via `0x144e365b0`.
  3. For each FName in `PendingNextRoundSoulIDs +0x108` in order: refresh maps
     if stale, lookup soul, skip missing/null, accumulate `soul+0x1d8` into
     `ActiveRoundTotals`.
  4. Emit an output element **only if** `effect.DrawSkillItemCount (+0x10) > 0`
     (`cmp dword [rdi+0x10],0; jle`): a `0x18`-byte record
     `{+0x00 int32 count; +0x08 TArray candidates copied from effect+0x18}`.
     Counts/candidates are not stored in `ActiveRoundTotals`.
  5. Clear `PendingNextRoundSoulIDs` (count = 0, free backing when capacity != 0).
  6. Set `byte this+0x318 = 1` **unconditionally** (even for an empty list).
  7. Broadcast `OnSoulModifiersChanged` (`+0x68`); return the output pointer.
  - Duplicates in the pending list accumulate totals and emit duplicate draw
    records once per occurrence.
- `ClearRoundEffects 0x144e2cd30` (164 B): reset `ActiveRoundTotals`, set
  `byte +0x318 = 0`, broadcast `+0x68`. Leaves pending IDs and cached passive
  totals untouched.

### Save / restore / reset

- `WriteToSave 0x144e35e90` (677 B, `rcx=this`, `rdx=SaveGame`): immediate
  return if `SaveGame == null`. Copies `+0x78 -> save+0x1f0` (acquired counts),
  `+0xc8 -> save+0x240` (owned key items) then compacts out keys present in
  `KeyItemsReturnedThisWin +0xe8`, `+0xd8 -> save+0x250`,
  `+0x108 -> save+0x260`, `+0x118 -> save+0x270` (no trim on write).
  `CachedPassiveTotals`, `ActiveRoundTotals`, and `+0x318` are **not** persisted.
- `RestoreFromSave 0x144e31ec0` (1474 B, `rcx=this`, `rdx=SaveGame`): resets
  acquired map, key-item arrays, pending/recent arrays, `LastAcquireTrickChanges`,
  and `+0x31a = 0`. If `SaveGame != null`, loads `save+0x1f0 -> +0x78`,
  `+0x240 -> +0xc8`, `+0x250 -> +0xd8`, `+0x260 -> +0x108`, `+0x270 -> +0x118`,
  trimming `RecentAcquiredSoulIDs` to its **last 5** entries after each append
  (`0x1467d653b` memmove / shrink). Tail (also reached for null SaveGame):
  resets `SearchAssignments +0x140` via `0x144e2a9c0`, resets
  `ActiveRoundTotals`, sets `+0x318 = 0`, calls `RecalcPassiveTotals(this, 0)`,
  then broadcasts `OnKeyItemsChanged` (`+0x58`) and `OnSoulModifiersChanged`
  (`+0x68`).
- `ResetRunState 0x144e344b0` (606 B): clears the same state, resets
  `SearchAssignments`, resets `ActiveRoundTotals`, sets `+0x318 = 0`, calls
  `RecalcPassiveTotals(this, 0)`, broadcasts `+0x58` then `+0x68`.

### Registry gate

`DemoBuild 0x144480680` bytes `32 c0 c3 cc` (`xor al,al; ret` → false).
Asset maps are stale when `byte[this+0x3c0] == 0` **or**
`byte[this+0x3c1] != DemoBuild()`; stale sites call
`RebuildAssetMaps 0x144e29da0` (1611 B) at `0x144e2dbc0` (pending query loop),
`0x144e29c00` (pending apply loop), `0x144e326af` (recalc pass 1),
`0x144e32904` (recalc pass 2). `RebuildAssetMaps` sets `+0x3c0 = 1`,
`+0x3c1 = DemoBuild()`, clears `SoulCache +0x320` and `KeyItemCache +0x370`,
queries the asset registry for `BCS_SoulDataAsset` (`0x144d063e0`) keyed by
`[obj+0x34]` (requires `byte[obj+0x30] != 0`) and `BCS_KeyItemDataAsset`
(`0x144d053b0`).

## Cooked-data cross-check (CONFIRMED against pinned JSON)

Sources (hashes pinned in probe and tests):
`analysis/gameplay/extracted/data/souls.json` (54 assets, sha256
`2def7b5e…79ab25`), `drinks.json` (12 assets, `78c42ba4…62c4e`),
`skill_items.json` (21 assets, `c5107e1a…e1f215`).

| Summary | Count |
| --- | --- |
| Soul assets | 54 |
| Drink assets | 12 |
| Skill item assets | 21 |
| Souls with `PassiveEffect` | 12 |
| Souls with `NextRoundEffect` | 11 |
| Souls with `SupersedesSoulIDs` | 0 |
| `SpecialDrinkRateBoosts` links | 7 (all `RateMultiplier = 2.0`) |
| `DrawSkillItemCandidates` links | 3 (Blessed01 → SkillItem IDs 1/2/3, Weight 1) |
| Souls with explicit `bIsEnabled` property | 0 |

- Passive assets: Gold01/Silver01 give HandLimitBonus 1; Ice01/02/03 give
  AlcoholMaxBonus 5/8/12 plus FreeChangeCountBonus 1; Charity/Courage/Faith/
  Hope/Justice/Order/Prudence give AlcoholMaxBonus 5.
- Next-round assets: Blessed01 (`RequiredAlcoholOffset=-3`,
  `DrawSkillItemCount=1`, 3 candidates), Drunkard01 (`AlcoholMaxBonus=6`),
  Miser01 (`CoinGainedMultiplier=2.0`), Rejection01
  (`FreeChangeCountBonus=1`), and seven `*05` souls each boosting one special
  drink (`Envy05→100`, `Gluttony05→110`, `Greed05→90`, `Lust05→70`,
  `Pride05→50`, `Sloth05→60`, `Wrath05→80`).
- All 7 boosted targets resolve to `BCS_DrinkDataAsset` assets with
  `DrinkID` matching the link and `bIsSpecial=True`; the 8 special drinks are
  IDs 50..120 (`DA_Drink_0120` has no boost).
- **H01 (hypothesis):** cooked `souls.json` omits `bIsEnabled` for all 54
  assets, while `RebuildAssetMaps` requires `byte[asset+0x30] != 0`. Likely the
  cooked default is true, but this is inferred from asset presence and UE
  serialization defaults, not from an observed runtime load. Next probe: inspect
  the `BCS_SoulDataAsset` template/CDO bytes in the cooked package.
- `NextRoundEffect.CoinGainedMultiplier` defaults to `1.0f` when omitted; the
  native predicate `0x144e36370` (64 B; recovers 1.0f default and `1e-8f`
  epsilon) is cross-checked with agent-34's report on
  `agent-34/help-p06` (`23d2fec`).

## Clean-room divergences

The probe records deterministic evidence vectors for each divergence (D01–D07).

| ID | Native (exe) | Clean-room (`src/gameplay/search_collection.*`) |
| --- | --- | --- |
| D01 | `RecalcPassiveTotals 0x144e32490`: passive effect applied once per acquired count; `SupersedesSoulIDs` suppression; compare/no-op/notify semantics | `sum_passive_bonuses` (`search_collection.cpp:1471-1480`) contributes once per owned soul; no `SupersedesSoulIDs`, no cached no-op or delegate |
| D02 | `ApplyPendingNextRoundEffects 0x144e29b90` consumes `PendingNextRoundSoulIDs` in order, resets active totals, clears pending, sets active flag, broadcasts, returns draw output | `sum_next_round_effects` (`search_collection.cpp:1482-1502`) iterates owned souls directly; no pending queue, active lifecycle, or broadcast |
| D03 | Per-soul draw output `{DrawSkillItemCount, TArray candidates}` gated by `count > 0`; active totals carry no draw fields | `search_collection.h:132-142 / 846-854` scalar `draw_skill_item_count` + flattened candidate vector, no per-soul grouping or `>0` gate |
| D04 | Boosts resolve to `BCS_DrinkDataAsset`, require `DrinkID != 0`, collapse into multiplicative `TMap<DrinkID,float>` default `1.0f`; lookup `0x144e2e120` returns stored or `1.0f` | `search_collection.cpp:1497-1499` appends raw boost entries, no per-ID product or validation |
| D05 | `CoinGainedMultiplier` is float32 multiplied with SSE `mulss` each step | Clean-room uses `double` (`search_collection.h:137,849`); chained f32 rounding differs (vector pins `1.1f^3` = `0x3faa5e36` = `1.3310000896453857`) |
| D06 | `GetFreeChangeCount 0x144d1f830` returns `ActiveRoundTotals.FreeChangeCount + CachedPassiveTotals.FreeChangeCount` | No equivalent combined helper in clean-room; callers must add both |
| D07 | `WriteToSave` persists counts/pending/recent but not totals or active flag; `RestoreFromSave` trims recent to last 5, recalcs passives silently, resets round state, broadcasts `+0x58` then `+0x68` | Clean-room sum functions are stateless views with no save/restore recalculation, recent trim, or delegate sequence |

## Boundaries, hypotheses and blockers

- **C05 (owner caveat, outside this slice but aggregation recovered):** the
  aggregation math that `SelfDestructTrick` / `EscapeSpecialSouls` can consume
  is recovered here (passive/next-round totals, combined free-change count,
  pending-round query). The consumer-side battle/drink effect combination math
  of those two items remains open for agent-44/54 follow-up.
- **C06 (owner caveat, outside this slice):** U17 `ResultIndex` constructor
  `0x144479600` (default `Value=1` inferred from propertyless serialization).
  This slice is limited to SoulSubsystem effect totals/queries.
- **C07 (owner caveat, outside this slice):** U18 native reward-effect bodies
  and the reward-reject chain; covered separately by agent-35/54, not here.
- **H02 (recovery limitation):** all results are from static byte recovery,
  full-function SHA-256 pinning, rel32 call-site verification, name-table
  pairing, and deterministic model vectors. No live Unicorn emulation of these
  routines was run in this slice; every address is independently reproducible
  from the pinned exe.
- **H03 (undecoded consumer):** the only direct rel32 caller of
  `ApplyPendingNextRoundEffects 0x144e29b90` found in `.text` is
  `0x144debbcb` (bytes `e8 c0 df 03 00`). The enclosing phase logic and its
  gameplay trigger name are not yet decoded; agent-34's separate loop analysis
  reaches `0x144e29b90` from the round-rebuild path, and the exact call phase
  remains the next probe.
- **PS4/Orbis:** host-only static verification; **console-PENDING**, not claimed.

## Reproduce

```powershell
python tools/rev/p06_agent46_soul_effects_probe.py --check
python tools/rev/p06_agent46_soul_effects_probe.py --emit analysis/rev/p06_agent46_soul_effects.json
python tools/rev/p06_agent46_soul_effects_probe.py --check --expect-json analysis/rev/p06_agent46_soul_effects.json
python tools/rev/p06_agent46_soul_effects_probe.py --check --disasm
python -m unittest tests.rev.test_p06_agent46_soul_effects -v
```

Expected: `checks 226/226 passed; failed=0 (anchors=117 funcs=23 name_pairs=9
rel32=43 vectors=25 cooked=6)`; `--disasm` `checks 343/343 passed`; JSON replay
byte-identical; 16 unit tests OK.

Probe CLI options: `--exe <path>` (override exe), `--emit <path>`,
`--check`, `--expect-json <path>`, `--disasm`, `--json`.
