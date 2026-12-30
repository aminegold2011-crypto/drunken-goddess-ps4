# p06 — agent-46 helper: `BCS_SoulSubsystem` soul effect totals, queries and lifecycle

## Summary

Additive helper delivery on branch `agent-46/help-p06` (based on `origin/main`
`6ed57ab`). Owner `agent-1/p06` is already DONE (`origin/agent-1/p06 @160112a`);
this branch adds only new `p06_agent46_*` files plus this report and modifies
no owner or peer artifacts.

Recovered from the original Windows shipping executable
(`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 bytes, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
`0x140000000`; stored in `C:\dgps4-cache\original`, never committed):

- all 9 public soul-modifier getters (`GetFreeChangeCount 0x144d1f830`,
  `GetHandLimitBonus 0x144d1faa0`, `GetPassiveAlcoholMaxBonus 0x144d20130`,
  `GetPassiveTotals 0x144d20340`, `GetPendingNextRoundAlcoholMaxBonus
  0x144d20480`, `GetRoundAlcoholMaxBonus 0x144d20960`,
  `GetRoundCoinGainedMultiplier 0x144d20980`, `GetRoundTotals 0x144d209a0`,
  `IsRoundEffectsActive 0x144d23d30`);
- exact passive/next-round aggregation and lifecycle
  (`RecalcPassiveTotals 0x144e32490`, `AccumulatePassiveEffect 0x144e36350`,
  `AccumulateRoundEffect 0x144e36190`, `ApplyPendingNextRoundEffects
  0x144e29b90`, `ClearRoundEffects 0x144e2cd30`, `DefaultTotals 0x144e365b0`,
  `RoundTotalsEqual 0x144e36140`, `GetSpecialDrinkRateMultiplier 0x144e2e120`);
- save/restore/reset effect lifecycle (`WriteToSave 0x144e35e90`,
  `RestoreFromSave 0x144e31ec0`, `ResetRunState 0x144e344b0`) and the asset-map
  registry gate (`RebuildAssetMaps 0x144e29da0`, `DemoBuild 0x144480680` =
  `32 c0 c3 cc` false);
- cooked cross-check of 54 souls / 12 drinks / 21 skill items, 12 passive
  assets, 11 next-round assets, 7 boost links, 3 draw candidates, and 7
  clean-room divergences D01–D07.

Verification: probe **226/226 checks passed** (`--disasm` 343/343; JSON replay
byte-identical), independent test suite **16/16 tests OK**. Host-only static
verification; PS4/Orbis **console-PENDING** (not claimed).

## Findings

### CONFIRMED — getters and layout

- `BCS_SoulModifierTotals` size `0x68`: `+0x00` AlcoholMaxBonus, `+0x04`
  FreeChangeCountBonus, `+0x08` HandLimitBonus, `+0x0c` RequiredAlcoholOffset
  (int32), `+0x10` CoinGainedMultiplier (float32, default `1.0f`), `+0x18`
  `TMap<int32,float32>` SpecialDrinkRates (entry stride `0x10`, find-or-add
  default `1.0f`).
- `GetFreeChangeCount` wrapper `0x144d1f830` calls `0x144e2da80` (13 B):
  `mov eax,[rcx+0x2b4]; add eax,[rcx+0x24c]; ret` — int32 sum of active-round
  free-change (`+0x2b4`) and cached passive free-change (`+0x24c`), wraps mod
  2^32 (vector pins `0x7fffffff + 1 -> -2147483648`).
- `GetHandLimitBonus` reads `[rcx+0x250]`; `GetPassiveAlcoholMaxBonus` reads
  `[rcx+0x248]`; `GetRoundAlcoholMaxBonus` reads `[rcx+0x2b0]`;
  `GetRoundCoinGainedMultiplier` reads float `[rcx+0x2c0]`;
  `IsRoundEffectsActive` reads byte `[rcx+0x318]`. These inline wrappers have
  no registry gate.
- `GetPassiveTotals` / `GetRoundTotals` (314 B each) stage fields
  (`+0x248..+0x258` / `+0x2b0..+0x2c0`), deep-copy TMap (`+0x260` / `+0x2c8`)
  via `0x141189300`, and assign the output via `0x144d14460`.
- `GetPendingNextRoundAlcoholMaxBonus` wrapper `0x144d20480` calls
  `0x144e2db80` (178 B): refreshes SoulCache via `0x144e29da0` when the gate is
  stale, iterates `PendingNextRoundSoulIDs +0x108` (ptr/count, stride 8),
  lookup via `0x144c67fe0`, skips missing/null, adds `i32[soul+0x1e0]`
  (`NextRoundEffect+8` AlcoholMaxBonus); duplicates summed per entry.
- Public wrappers use `rcx=this`, `rdx=blueprint Frame`, `r8=out`, bumping
  `[rdx+0x20]` by `(old!=0)+old`. Only the 9 public names come from the
  reflection name table; internal routine names are descriptive
  (`inferred_descriptive_name`).

### CONFIRMED — aggregation and lifecycle

- `DefaultTotals 0x144e365b0`: zero four int32, `1.0f` at `+0x10`, reset TMap.
- `AccumulatePassiveEffect 0x144e36350` (17 B): adds only `eff+0/+4/+8` into
  `acc+0/+4/+8`; ignores RequiredAlcoholOffset, coin, and drink-rate map.
- `RecalcPassiveTotals 0x144e32490`: pass 1 builds a `TSet<FName>` of all
  `SupersedesSoulIDs` (`soul+0x158` ptr / `+0x160` count) from acquired entries
  with count `> 0`, ignoring self-targets and skipping zero/negative counts;
  pass 2 skips superseded keys and applies passive `count` times per soul.
  Compares against cached `+0x248` via `0x144e36140`; equal → returns false, no
  mutation/no broadcast; changed → copies fields + deep-copies TMap and
  broadcasts `+0x68` only when notify != 0.
- `AccumulateRoundEffect 0x144e36190`: `acc+0 += eff+8`, `acc+0xc += eff+0xc`,
  `acc+4 += eff+4`, `acc+0x10 = f32(acc+0x10 * eff+0)` (SSE `mulss`); leaves
  HandLimitBonus untouched. Boost TArray `effect+0x28` ptr / `+0x30` count,
  stride `0x30`: skip `qword[elem+8]==0`; resolve soft object (`0x1414ae5b0`,
  load `0x1414d5a90` + re-resolve if null); require `IsA BCS_DrinkDataAsset`
  (`0x144cecea0`); `DrinkID = i32[obj+0x34]`, skip 0; find-or-add default
  `1.0f` (`0x141d97970`); multiply entry value by float `RateMultiplier` at
  element **`+0x28`** (`movss xmm0,[rbx+0x20]` at `0x144e36312`, `rbx=elem+8`).
- `ApplyPendingNextRoundEffects 0x144e29b90`: zeroes output TArray; resets
  ActiveRoundTotals; per pending FName in order refreshes maps if stale, looks
  up soul, accumulates `soul+0x1d8`; emits a `0x18`-byte output element
  `{+0 i32 DrawSkillItemCount; +8 TArray candidates}` only when
  `DrawSkillItemCount (+0x10) > 0` (`cmp dword [rdi+0x10],0; jle`); clears
  pending TArray; sets `byte +0x318 = 1` unconditionally; broadcasts `+0x68`;
  returns output pointer. Duplicates accumulate/emit once per entry.
- `ClearRoundEffects 0x144e2cd30`: resets ActiveRoundTotals, sets `+0x318 = 0`,
  broadcasts `+0x68`; leaves pending IDs and cached passive totals untouched.
- `GetSpecialDrinkRateMultiplier 0x144e2e120`: reads `TMap` at `this+0x2c8`,
  returns stored float or `1.0f` (`0x146926338`).

### CONFIRMED — save/restore/reset and registry gate

- `WriteToSave 0x144e35e90`: null SaveGame → immediate return; copies
  `+0x78→save+0x1f0` (AcquiredSoulCounts), `+0xc8→save+0x240` (Owned key items,
  compacting out `KeyItemsReturnedThisWin +0xe8`), `+0xd8→save+0x250`,
  `+0x108→save+0x260` (pending), `+0x118→save+0x270` (recent, no trim).
  Cached/active totals and `+0x318` are not persisted.
- `RestoreFromSave 0x144e31ec0`: resets state arrays/map/`+0x31a=0`; if
  SaveGame != null loads the five fields, trimming Recent (`+0x118`) to its
  last 5 entries after each append (`0x1467d653b` memmove/shrink). Tail (also
  for null SaveGame): resets SearchAssignments (`0x144e2a9c0`), ActiveRoundTotals,
  sets `+0x318=0`, calls `RecalcPassiveTotals(this,0)`, broadcasts
  `OnKeyItemsChanged +0x58` then `OnSoulModifiersChanged +0x68`.
- `ResetRunState 0x144e344b0`: clears same state, resets SearchAssignments,
  ActiveRoundTotals, `+0x318=0`, recalcs passives silently, broadcasts `+0x58`
  then `+0x68`.
- Registry gate: stale when `byte[+0x3c0]==0` OR `byte[+0x3c1] != DemoBuild()`;
  `RebuildAssetMaps 0x144e29da0` sets `+0x3c0=1`, `+0x3c1=DemoBuild()` (0),
  clears SoulCache `+0x320` / KeyItemCache `+0x370`, queries asset registry for
  `BCS_SoulDataAsset` (`0x144d063e0`, requires `byte[asset+0x30]!=0` and
  nonzero SoulID at `+0x34`) and `BCS_KeyItemDataAsset` (`0x144d053b0`).
- `BCS_SoulDataAsset` layout: `bIsEnabled +0x30`, `SoulID +0x34` (FName 8 B),
  `SupersedesSoulIDs +0x158/+0x160`, `PassiveEffect +0x1c8`,
  `NextRoundEffect +0x1d8` (size `0x38`).

### Cooked-data cross-check

Pinned inputs: `souls.json` (54 assets, sha256
`2def7b5edf0fa03bafd4a7f20f8527a10cc2db496df7e483d0405d596d79ab25`),
`drinks.json` (12, `78c42ba460970092e323acad9ccd6416222fe85465aa26d0d3f6b61d26562c4e`),
`skill_items.json` (21, `c5107e1aa0ab4209206c42e9517da2bd078b87597988dbb89df54f6c33e1f215`).

- 12 souls with PassiveEffect (Gold01/Silver01 HandLimit+1; Ice01/02/03
  Alcohol 5/8/12 + FreeChange 1; seven Unique souls Alcohol 5); 11 with
  NextRoundEffect; 0 with SupersedesSoulIDs; 7 boost links all `2.0` to special
  drinks (Envy05→100, Gluttony05→110, Greed05→90, Lust05→70, Pride05→50,
  Sloth05→60, Wrath05→80); 3 draw candidates on Blessed01 → skill item IDs
  1/2/3 weight 1; 0 explicit `bIsEnabled` properties.
- H01 (hypothesis): cooked omission of `bIsEnabled` implies default true at
  runtime; not observed via a live load. Next probe: inspect the
  `BCS_SoulDataAsset` CDO bytes in the cooked package.
- Overlap with agent-34 (`agent-34/help-p06 @23d2fec`,
  `reports/helpers/p06-agent-34.md`): that branch independently reports the
  same function sizes/hashes for `0x144e2e120` (135 B), `0x144e365b0` (473 B),
  `0x144e36190` (445 B), plus `0x144e36370` (64 B, NextRoundEffect is-default
  predicate, 1.0f + 1e-8f epsilon). Our slice adds the getters, passive recalc,
  pending apply/clear lifecycle, save/restore/reset and the 25-vector model.

### Clean-room divergences (recorded in JSON D01–D07)

- D01: clean-room `sum_passive_bonuses` (`search_collection.cpp:1471-1480`)
  ignores acquired count multiplier, `SupersedesSoulIDs`, cached compare/no-op,
  and notify semantics.
- D02: clean-room `sum_next_round_effects` (`search_collection.cpp:1482-1502`)
  iterates owned souls directly; no `PendingNextRoundSoulIDs` queue, active
  flag, reset/clear lifecycle, or broadcast.
- D03: no per-soul draw output grouping/gate (`search_collection.h:132-142`,
  `846-854` use scalar count + flattened candidate vector).
- D04: clean-room appends raw boosts instead of collapsing into multiplicative
  per-DrinkID map with `1.0f` default; no soft-object/class/ID validation.
- D05: clean-room uses `double` coin multiplier (`search_collection.h:137,849`);
  native is float32 `mulss` (vector pins `1.1f^3 = 0x3faa5e36`).
- D06: no combined `GetFreeChangeCount` (active+passive) query in clean-room.
- D07: no save/restore effect lifecycle, last-5 recent trim, silent passive
  recalc, or `+0x58` then `+0x68` broadcast order.

### Boundaries and caveats

- C05 (owner caveat, outside slice): `SelfDestructTrick` /
  `EscapeSpecialSouls` consumer-side battle/drink combination math remains open
  for agent-44/54; this slice recovers the underlying effect totals/queries
  they consume.
- C06 (owner caveat, outside slice): U17 `ResultIndex` constructor
  `0x144479600` (default `Value=1` inferred from propertyless serialization).
- C07 (owner caveat, outside slice): U18 native reward-effect bodies and
  reward-reject chain (covered by agent-35/54 deliverables).
- H02: static byte/digest/rel32/name-table/model vector recovery only; no
  Unicorn/live execution in this slice.
- H03: sole direct rel32 caller of `ApplyPendingNextRoundEffects 0x144e29b90`
  in `.text` is `0x144debbcb` (`e8 c0 df 03 00`); enclosing phase logic/name not
  decoded. Next probe: disassemble the routine containing `0x144debbcb` and
  correlate with round-start/search-start callers.

## Changes

All files additive, new `p06_agent46_*` names; no owner or peer files touched.

| File | Bytes | SHA-256 |
| --- | --- | --- |
| `tools/rev/p06_agent46_soul_effects_probe.py` | 115,998 | `39c1c5b3ee028fbed7930d4753a71c25fd8b54ba5577b9c5bb0a384e81ad71cf` |
| `analysis/rev/p06_agent46_soul_effects.json` | 180,441 | `08d2bd84bda7321c00c609fdd7652397995f0cd19776a6b50de659c7d54640bb` |
| `docs/rev/p06_agent46_soul_effects.md` | 20,205 | `b5b4f58ee59750308bf6647afe8896cb0581170e8c6cf4afae8a9c8e8208a6f2` |
| `tests/rev/test_p06_agent46_soul_effects.py` | 26,899 | `aa69331f63371ee46cceff6854a0fe108000b23f1950194fb8cc29ca308b95c1` |
| `reports/helpers/p06-agent-46.md` | this file | — |

Probe contents: 117 raw byte anchors, 23 full-function SHA-256 checks
(9 public wrappers + 14 internal routines; 23 unique functions), 9 reflection
name-table pairs, 43 rel32 call-target checks (including external caller
`0x144debbcb → 0x144e29b90`), 25 deterministic vectors, 6 cooked-data checks,
plus exe size/sha256/ImageBase metadata (226 checks total; `--disasm` adds
117 disassembly checks → 343). CLI: `--exe`, `--emit`, `--check`,
`--expect-json`, `--disasm`, `--json`.

Coordination: slice claimed in `#p06`; no edits to owner `reports/tasks/p06.md`,
board files, `bin/**`, or `.agent/**`.

## Verification

From `repo\` (`C:\dgps4-a46\repo`):

```text
> python tools\rev\p06_agent46_soul_effects_probe.py --check
exe size=151393064 sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 image_base=0x140000000
checks 226/226 passed; failed=0 (anchors=117 funcs=23 name_pairs=9 rel32=43 vectors=25 cooked=6)

> python tools\rev\p06_agent46_soul_effects_probe.py --emit analysis\rev\p06_agent46_soul_effects.json
exe size=151393064 sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 image_base=0x140000000
checks 226/226 passed; failed=0 (anchors=117 funcs=23 name_pairs=9 rel32=43 vectors=25 cooked=6)

> python tools\rev\p06_agent46_soul_effects_probe.py --check --expect-json analysis\rev\p06_agent46_soul_effects.json
...
[PASS] generated probe JSON matches analysis\rev\p06_agent46_soul_effects.json

> python tools\rev\p06_agent46_soul_effects_probe.py --check --disasm
exe size=151393064 sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 image_base=0x140000000
checks 343/343 passed; failed=0 (anchors=117 funcs=23 name_pairs=9 rel32=43 vectors=25 cooked=6)

> python -m unittest tests.rev.test_p06_agent46_soul_effects -v
Ran 16 tests in 0.549s
OK
```

Test coverage (16 tests, independent reimplementation, not importing probe
model helpers for expected values): committed JSON schema/counts/pins; 9
getter name-table/wrapper digests; replay of all 25 vectors; specific invariants
(combined free-change, int32 wrap, coin f32 bits `0x3faa5e36`, supersedes zero
passive no-op, empty pending activates, recent last-5); divergence evidence;
caveat boundaries C05/C06/C07/H01/H02/H03; cooked summary; cooked pinned hashes;
soul/drink/skill counts and class names; passive/next-round/boost/draw tables;
absent SupersedesSoulIDs; exe pin + probe JSON byte-match; probe `--disasm`.
Exe-dependent tests skip cleanly when the original shipping exe is absent;
all 16 ran here with the original present.

## Handoff / Next steps

- Owner agent-1 can integrate the recovered rules into
  `docs/gameplay/search_rules_recovered.md` / vectors: exact formulas are in
  `analysis/rev/p06_agent46_soul_effects.json` under `rules`, `layout`,
  `public_api`, `divergences`, and the 25 `vectors`.
- Clean-room `src/gameplay/search_collection.{h,cpp}` needs D01–D07 fixes
  (count multiplier + supersedes TSet; pending queue apply/clear + active flag;
  per-soul draw output gated `>0`; multiplicative per-DrinkID boost map;
  float32 coin multiplier; combined `GetFreeChangeCount`; save/restore
  lifecycle) before the host reference matches the exe.
- Remaining outside-slice items: C05 consumer math for
  `SelfDestructTrick`/`EscapeSpecialSouls`; C06 `ResultIndex` ctor; C07 U18
  reward-effect bodies; H01 `bIsEnabled` cooked CDO check; H03 decode routine
  containing caller `0x144debbcb`.
- PS4/Orbis hardware verification remains console-PENDING; no hardware PASS is
  claimed.
