# p06 agent-34 — U04 asset-side closure: special-drink rate map, totals reset/merge, NextRoundEffect predicate

**Task:** `p06` (helper slice, additive follow-up to owner `agent-1/p06` @ `160112a`)
**Branch:** `agent-34/help-p06`
**Owner artefact cross-reference:** `docs/gameplay/search_rules_recovered.md` §3.5 U04
**Companions:**
`tools/rev/p06_agent34_model.py`,
`tools/rev/p06_agent34_probe.py`,
`tests/rev/test_p06_agent34_u04.py`,
`analysis/rev/p06_agent34_findings.json`,
`analysis/rev/p06_agent34_vectors.json`

This slice is **additive and non-overlapping**: it does not modify the owner's
U04 pseudocode, vectors, or dossier. It supplies the exact asset-side mechanics
that the owner summary left at signature level: the sparse-map lookup body, the
`BCS_SoulModifierTotals` reset/merge bodies, the `BCS_SoulNextRoundEffect`
is-default predicate, and a cooked-asset cross-check across all 54 souls and 12
drinks.

Out of scope here (owned elsewhere and not duplicated): `AcquireSoul` draw RNG
(agent-13/18), save persistence (agent-58), collection aggregation (agent-46),
U11/U20 (agent-44), `MakeInteractPointData`/`RefreshKeyItemDisplays`
(agent-29), conformance (agent-50), independent U-items (agent-39).

## 1. Source of truth and tools

- Executable: `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, size
  **151,393,064 bytes**, SHA-256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
  `0x140000000` (kept in `C:\dgps4-cache\original`, never committed).
- Tools: Python 3.12.10, pefile 2024.8.26, capstone 5.0.7, unicorn 2.1.4.
- All addresses are absolute VAs in the shipping image. Confirmed facts are
  labelled **CONFIRMED**; hypotheses and open items are called out explicitly in
  §6.

## 2. CONFIRMED findings

### 2.1 `GetSpecialDrinkRateMultiplier` — `0x144e2e120..0x144e2e1a7`

- **135 bytes**, SHA-256
  `8fbf2df8cfb8a9c5c3e48ee8cf5b4cf09ee8434570aa0f5ad07510aa0097c459`.
- Leaf function: no pdata entry and **zero** direct calls in its body; single
  return at `0x144e2e1a6`. Runs correctly under Unicorn on synthetic memory.
- Signature: `rcx = SoulSubsystem*`, `edx = u32 drink ID`; returns f32 bits in
  `xmm0`.
- Map lives inline in `BCS_SoulModifierTotals` at `SoulSubsystem+0x2b0`, so the
  TMap base is `SoulSubsystem+0x2c8`:

| Subsystem offset | Map-relative | Meaning |
| --- | --- | --- |
| `+0x2c8` | `+0x00` | elements data pointer (`qword`) |
| `+0x2d0` | `+0x08` | `Num` (`u32`) |
| `+0x2d4` | `+0x0c` | `Max` (`u32`) |
| `+0x2fc` | `+0x34` | `FreeCount` (`u32`) |
| `+0x300` | `+0x38` | inline bucket dwords (fallback when bucket ptr is null) |
| `+0x308` | `+0x40` | bucket pointer (`qword`; null ⇒ use `rcx+0x300`) |
| `+0x310` | `+0x48` | `HashSize` (`u32`) |

- Element stride **`0x10`**: `u32 key @+0x00`, `f32 multiplier @+0x04`,
  `i32 next @+0x08` (`-1` = chain end).
- Exact pseudocode (confirmed by disassembly and 12 emulated vectors):

```text
get_special_drink_rate_multiplier(subsystem, drink_id):
  if u32[subsystem+0x2d0].Num == u32[subsystem+0x2fc].FreeCount:
      return 1.0f                                  # 0x146926338
  buckets = qword[subsystem+0x308]
  if buckets == 0: buckets = subsystem + 0x300     # inline fallback
  idx = u32(drink_id) & (u32[subsystem+0x310] - 1) # NO hash mixing in body
  head = i32[buckets + idx*4]
  if head == -1: return 1.0f
  loop:
      e = elements_data + head*0x10                # qword[subsystem+0x2c8]
      if u32[e+0x00] == u32(drink_id): return u32_bits_as_f32[e+0x04]
      head = i32[e+0x08]
      if head == -1: return 1.0f
      repeat
```

- The getter returns the stored 32-bit float **bit-exactly** (verified with
  `0xbf800001`, `0x3fc00000`, etc.); the only constant it can substitute is
  `1.0f` (`0000803f` at `0x146926338`).
- Only direct callers in the image: `0x144d21916` in wrapper `0x144d218a0`,
  and `0x144deeba3` in the not-yet-identified helper `0x144dee180` (which reads
  the drink ID from `[rbx+0x34]`). There are no other direct callers.

### 2.2 `BCS_SoulModifierTotals` reset — `0x144e365b0..0x144e36789`

- **473 bytes**, SHA-256
  `c148c90c3584a59ef3dfd6edaafe0445f3612474aceb0a7a4671fa40397eda73`,
  pdata `0x1484c215c`.
- `rcx = BCS_SoulModifierTotals*` (inline at `SoulSubsystem+0x2b0`).
- Writes:
  - zeroes the four dwords at `+0x00`, `+0x04`, `+0x08`, `+0x0c`;
  - sets `f32[+0x10] = 1.0f` (`c741100000803f` at `0x144e36624`; template also
    writes `c745e70000803f` at `0x144e36601`);
  - resets the TMap at `+0x18` to the empty default template built on the
    stack from constant `0x14692ab90` (`00000000 80000000 ffffffff 00000000`
    ⇒ `Max`/free-bitset defaults `+0x2c=0x80`, `+0x30=0xffffffff`), freeing old
    element storage via `0x1411c4430`, clearing data/Num/Max/FreeCount/inline
    buckets/pointer/HashSize; clamps via `0x141151160` and checks the stack
    cookie via `0x1467ca450`.
- Verified callers: `0x144e29bc9` (round rebuild `0x144e29b90`), `0x144e2cd40`
  (`0x144e2cd30`), `0x144e32436` (save read `0x144e31ec0`), `0x144e346c7`
  (`0x144e344b0`).

### 2.3 Merge `BCS_SoulNextRoundEffect` into totals — `0x144e36190..0x144e3634d`

- **445 bytes**, SHA-256
  `4f36c55f590b049a1a409a5390718ee26ff65a6205597c032f7c1fcd6ba9f1c7`,
  pdata `0x14818f410`.
- `rcx = BCS_SoulModifierTotals*`, `rdx = BCS_SoulNextRoundEffect*`
  (`SoulDataAsset+0x1d8`).
- Exact scalar order (bytes at `0x144e36199`:
  `8b4208 4c8bf1 0101 8b420c 01410c 8b4204 014104 f30f1002 f30f594110 f30f114110`):

| Operation | Effect |
| --- | --- |
| `u32[totals+0x00] += u32[effect+0x08]` | accumulator add (source offset **+8**) |
| `u32[totals+0x0c] += u32[effect+0x0c]` | accumulator add (source offset **+0xc**) |
| `u32[totals+0x04] += u32[effect+0x04]` | accumulator add (source offset **+4**) |
| `f32[totals+0x10] = f32(effect[+0x00] * totals[+0x10])` | `CoinGainedMultiplier` multiply |

  Note the `+0x08`/`+0x04` swap and that `totals+0x08` is never written by
  merge. `totals+0x10` is decoded strictly as an SSE `mulss` (round per
  operation to f32; e.g. `1.1f * 1.1f -> 0x3f9ae148`).

- Boost loop over `TArray<BCS_SoulDrinkRateBoost>`: data `effect+0x28`, count
  `effect+0x30`, stride **`0x30`**. For each entry:
  1. skip if `qword[entry+0x08] == 0`;
  2. resolve soft-object reference at `entry+0x00` via `0x1414ae5b0`; if null,
     call `0x1414d5a90(entry+0x08, 0, 0)` and resolve again; skip if still null;
  3. validate class via `0x144cecea0(0)` (returns `BCS_DrinkDataAsset` UClass)
     comparing `[obj+0x10]` class descriptor fields `[cls+0x30]/[cls+0x38]`;
  4. `drink_id = u32[drink_object+0x34]`; skip if zero;
  5. map find-or-add on `totals+0x18` keyed by `drink_id`; new entry default
     value is `1.0f` (`c74424700000803f` at `0x144e36277`), insert via
     `0x141d97970` at `0x144e36300`;
  6. multiply: `map[drink_id] = f32(entry[+0x28] * existing_or_1.0f)` (bytes
     `f30f104320 f30f594004 f30f114004` at `0x144e36312`).
- Only direct caller: `0x144e29c56` inside round rebuild `0x144e29b90`.
- Semantics: map values combine **multiplicatively** across boosts/rounds; the
  scalar accumulators are unsigned 32-bit add; coin multiplier is f32 multiply.

### 2.4 `BCS_SoulNextRoundEffect` layout and `0x144e36370` predicate

- Predicate range `0x144e36370..0x144e363b0`, **64 bytes**, SHA-256
  `1dd812a1ea90b0701170333be09941a513567ffc24ccdf0182a45c96776940a2`;
  leaf, no pdata, no calls.
- Argument is **`BCS_SoulNextRoundEffect*`** (`soul_asset+0x1d8`), **not**
  `BCS_SoulModifierTotals*`. Struct size `0x38`:

| Offset | Confirmed raw semantics | Cooked field-name mapping |
| --- | --- | --- |
| `+0x00` | f32 coin multiplier (default `1.0f`) | `CoinGainedMultiplier` (CONFIRMED for Miser01 `2.0f`) |
| `+0x04` | u32 accumulator added to `totals+0x04` | **HYPOTHESIS** among `FreeChangeCountBonus` / `RequiredAlcoholOffset` / `AlcoholMaxBonus` |
| `+0x08` | u32 accumulator added to `totals+0x00` | **HYPOTHESIS** among the same three |
| `+0x0c` | u32 accumulator added to `totals+0x0c` | **HYPOTHESIS** among the same three |
| `+0x10` | s32 draw count; `>0` ⇒ non-default; `>0` also triggers candidate copy in rebuild | `DrawSkillItemCount` (CONFIRMED counts/values) |
| `+0x18/+0x20/+0x24` | `DrawSkillItemCandidates` TArray data/Num/Max | `DrawSkillItemCandidates`; **Num at `+0x20` is ignored by this predicate** |
| `+0x28/+0x30/+0x34` | `SpecialDrinkRateBoosts` TArray data/Num/Max, stride `0x30` | `SpecialDrinkRateBoosts` (CONFIRMED via merge + counts) |

  Boost element layout (stride `0x30`): soft-object ref at `+0x00`/`+0x08`,
  f32 rate multiplier at `+0x28`. Target real drink object's ID at `+0x34`.

- Predicate semantic: returns **true = effect is default/no-op** iff all hold:
  1. `|f32[+0x00] - 1.0f| <= 1e-8f` (`comiss` against `77cc2b32` at
     `0x14693de04` after `andps 0x7fffffff` at `0x146926520` and `subss`
     against `0x146926338`);
  2. `u32[+0x04] == 0`;
  3. `u32[+0x08] == 0`;
  4. `u32[+0x0c] == 0`;
  5. `s32[+0x10] <= 0` (`cmp ...; jg fail` is signed);
  6. `u32[+0x30] == 0` (boost array count).
- Quirks confirmed by nature of the instructions and by emulation:
  - **NaN passes** the float test: `comiss` sets unordered flags and `ja` is
    not taken (`0x7fc00000` ⇒ predicate true).
  - The very next f32 away from `1.0f` (`0x3f800001`, `0x3f7fffff`) already
    fails because `1e-8f` is below one ULP at 1.0.
  - `DrawSkillItemCandidates.Num` at `+0x20` is never read by the predicate;
    a nonempty candidate array with `DrawSkillItemCount <= 0` and zero boosts
    is still default.
  - A boost array count of 1 forces non-default even if its rate is `1.0f`.
- Sole caller: `0x144e29aa1` inside `AcquireSoul` `0x144e293e0`:
  `lea rcx,[r13+0x1d8]; call 0x144e36370; test al; jne 0x144e29af5`. When the
  predicate is false (`al==0`), the soul ID qword at `[rbp+0x88]` is appended
  to the pending next-round TArray at `this+0x108` (count `+0x110`, max
  `+0x114`); when true the append is skipped.

### 2.5 Round-end rebuild — `0x144e29b90..0x144e29d9b`

- **523 bytes**, SHA-256
  `99f3ad1fff665e6ec0955cd51cfc29c15011f85e5f2c857db7dfdd94b1a65b8e`,
  pdata `0x1481a7234`.
- Flow: zero output TArray; call reset `0x144e365b0` on `this+0x2b0`; iterate
  pending soul IDs at `this+0x108`; check DemoBuild cache bytes
  `this+0x3c0/+0x3c1` via `0x144480680`; rebuild helper `0x144e29da0`; look up
  soul asset via `0x144c67fe0(this+0x320, key)`; merge `asset+0x1d8` via
  `0x144e36190`; if `effect+0x10 > 0`, grow a `0x18`-byte out entry
  (`0x14113f360`), construct with `0x144e27570`, store count, copy
  `DrawSkillItemCandidates` (`0x14115d520` + `0x144d30cd0`); clear and free the
  pending array; set `byte[this+0x318]=1`; call `0x142302eb0(this+0x68,...)`.
- Only caller: `0x144debbcb` inside `0x144debb90`.

## 3. Cooked data cross-check (CONFIRMED assets)

Sources (all under `analysis/gameplay/`, hashes observed by the probe and
tests):

- `search_mode.json` — 1,358,834 bytes, SHA-256
  `c01d12ea01316188477fbea66c5810819da440b4541fcd19596ee76ff21af7a6`
- `extracted/data/souls.json` — 56,694 bytes, SHA-256
  `2def7b5edf0fa03bafd4a7f20f8527a10cc2db496df7e483d0405d596d79ab25`

The loader normalizes both exports independently after stripping `@ref:`
strings vs `{asset:...}` wrappers and asserts all 54 soul names, IDs, and
normalized fields are identical; all 54 `SoulID`s are unique.

### 3.1 `AppearCondition` distribution (42 souls carry the property)

| Property | Souls | Detail |
| --- | --- | --- |
| `RequiredSoulIDs` | 32 | every list length 1; 32 refs, all resolve to known SoulIDs |
| `RequiredTipID` | 5 | all `"LustSoul"`: `Common_Lust05`, `Unique_Lust01..04` |
| `MinGameLevel` | 7 | `{2:2, 3:1, 4:2, 5:2}` (`Gold01=2`, `Courage01=5`, `Faith01=3`, `Hope01=2`, `Justice01=4`, `Order01=5`, `Prudence01=4`) |
| `AllowedGameLevels` | 2 | `Gold01=[2]`, `Silver01=[1]` |
| `RequiredLevelWinCount` | 2 | `Gold01=3`, `Silver01=3` |
| `RequiredUnlockedSpecialDrinkCount` | 1 | `Unique_Envy01=4` |

`RequiredUnlockedSpecialDrinkCount` is confirmed present in **both** exports on
`DA_Soul_Unique_Envy01` (value 4). The owner U04 eligibility pseudocode does
not include this check; its runtime enforcement location is **unresolved in
this slice** (see U04-34-C).

### 3.2 `NextRoundEffect` (11 souls carry at least one property)

Property soul counts: `SpecialDrinkRateBoosts` 7, `CoinGainedMultiplier` 1
(`Miser01=2.0f`, bits `0x40000000`), `AlcoholMaxBonus` 1 (`Drunkard01=6`),
`FreeChangeCountBonus` 1 (`Rejection01=1`), `RequiredAlcoholOffset` 1
(`Blessed01=-3`), `DrawSkillItemCount` 1 + `DrawSkillItemCandidates` 1
(`Blessed01`, count 1, candidates `DA_SkillItemV2_0001/0002/0003` weight 1).

### 3.3 Special-drink boosts and unlock pairings

Every cooked boost sits on `DA_Soul_Common_<school>05` (all non-Unique), has
`RateMultiplier = 2.0f` (`0x40000000`), and its paired
`DA_Soul_Unique_<school>01` has `AcquireEffect.UnlockDrinks` pointing at the
same drink:

| Booster soul | Drink asset | DrinkID | Alcohol | `bIsSpecial` | Paired unlocker unlocks same drink |
| --- | --- | --- | --- | --- | --- |
| `DA_Soul_Common_Pride05` | `DA_Drink_0050` | 50 | 1 | true | `Unique_Pride01` yes |
| `DA_Soul_Common_Sloth05` | `DA_Drink_0060` | 60 | 1 | true | `Unique_Sloth01` yes |
| `DA_Soul_Common_Lust05` | `DA_Drink_0070` | 70 | 1 | true | `Unique_Lust01` yes |
| `DA_Soul_Common_Wrath05` | `DA_Drink_0080` | 80 | 5 | true | `Unique_Wrath01` yes |
| `DA_Soul_Common_Greed05` | `DA_Drink_0090` | 90 | 5 | true | `Unique_Greed01` yes |
| `DA_Soul_Common_Envy05` | `DA_Drink_0100` | 100 | 5 | true | `Unique_Envy01` yes |
| `DA_Soul_Common_Gluttony05` | `DA_Drink_0110` | 110 | 5 | true | `Unique_Gluttony01` yes |

### 3.4 Drinks table and count correction

`drinks.json` contains **12** assets with unique IDs. **8** have
`bIsSpecial=true`: IDs **50, 60, 70, 80, 90, 100, 110, 120**.

- **Boostable** special IDs: **50–110 (7)** — exactly the 7 boost links above.
- `DA_Drink_0120` (ID 120) is also special (`Alcohol=1`,
  `bAlcoholFollowsBartender=true`, `bDrawOnlyByTransform=true`), but **no
  soul boosts or unlocks it** in cooked data.
- Normal IDs 10/20/30/40 are non-special.

Earlier shorthand calling the game "7 special drinks" was wrong: there are 8
special drinks, 7 of them boostable/unlockable by souls.

### 3.5 Merge flow through cooked assets

- Merging the 7 cooked boost souls through the model yields map entries
  `50..110` all with bits `0x40000000` (2.0f), and lookups for IDs
  `0, 10, 120` plus any missing key return `0x3f800000` (1.0f).
- Because all 7 boost carriers are Common (`+0x3c != 1`), and owner U04
  recovers non-Unique reacquire rejection in `AcquireSoul`, normal play can
  acquire each booster at most once and each boosted drink has exactly one
  carrier ⇒ normal play yields **2.0** per boosted drink. The merge model
  supports multiplicative stacking in general, verified by synthetic vectors
  (`2.0f * 3.0f = 6.0f` on the same ID).
- Merging all 11 souls carrying any `NextRoundEffect` property also yields
  coin multiplier `2.0f` (only `Miser01` contributes `CoinGainedMultiplier`)
  and the same 7 map entries at `2.0f`. Raw dwords `+0x04/+0x08/+0x0c` are
  left at 0 for cooked flow because their cooked-name-to-offset pairing is
  still HYPOTHESIS (see U04-34-B); exact offsets are covered by raw vectors.

## 4. Corrections to earlier dossier wording (CONFIRMED)

1. **Coin multiplier path is not the special-drink map.** Neither
   `GetEffectiveRequiredCoin 0x144e2d9e0` nor `CanAcquireSoul 0x144e2a6d0`
   calls `0x144e2e120`. Both call `0x144e2dc40` and `0x144e0ab30` and use
   `f32[0x144e0ab30(...)+0x40]` (fallback `1.0f`) as the coin multiplier.
   Owner U04's `GetEffectiveRate(progress)+0x40` description is consistent
   with our call-edge scan; p41 dossier summaries attributing this multiplier
   to the special-drink map are incorrect.
2. **`0x144e36370` operates on `BCS_SoulNextRoundEffect` (`soul+0x1d8`), not
   `BCS_SoulModifierTotals`.** It is the is-default/no-op gate used by
   `AcquireSoul` before queueing a soul into pending next-round list
   `this+0x108`.
3. **Special drinks are 8, not 7**; 7 are boostable (50–110), `120` is
   special-only (`DA_Drink_0120`).
4. **`RequiredUnlockedSpecialDrinkCount` is asset-confirmed but runtime
   enforcement is not established here.** Do not attribute it to a specific
   function without a probe; the earlier internal guess about `0x144e2f600`
   is not claimed as confirmed.
5. **`NextRoundEffect` `+0x04/+0x08/+0x0c` names are not mapped.** They are
   confirmed raw u32 accumulators; the three cooked names exist, but the
   one-to-one pairing is HYPOTHESIS.

## 5. Verification performed

Run from repo root:

```powershell
python tools\rev\p06_agent34_probe.py           # writes analysis/rev JSON
python tools\rev\p06_agent34_probe.py --check   # replay + compare committed JSON
python -m unittest tests.rev.test_p06_agent34_u04 -v
```

Observed output:

```text
binary: PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe size=151393064 sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 image_base=0x140000000
checks: 46/46 passed
emulation: lookup 12/12 predicate 13/13
model_totals: 4/4 cooked_boost_flow=PASS
cooked: souls=54 appear_condition_souls=42 boosts=7 special_drinks=8
check: findings_match=True vectors_match=True
RESULT: PASS
```

- Static checks (46): PE size/SHA/base; SHA-256 of all 7 recovered function
  ranges; raw instruction-byte and constant checks; 13 direct call edges
  decoded by Capstone; leaf/no-call scans; direct-call target sets for merge,
  reset, rebuild, `GetEffectiveRequiredCoin`, and `CanAcquireSoul` pdata
  chunks; cooked source equality and special-drink table; emulator/vector
  gates.
- Unicorn (real x86-64 code from the shipping exe, synthetic memory):
  - lookup `0x144e2e120`: **12/12** vectors — empty map; `Num==FreeCount>0`
    stale map; external single hit/miss; 2-element collision chain head, tail,
    and miss; exact float-bits passthrough (`0xbf800001`); inline bucket hit
    and miss; key 0 stored/found; high-bit `0xfffffffe` key (`& 7` bucket).
  - predicate `0x144e36370`: **13/13** vectors — default no-op; coin `2.0f`;
    next/prev f32 around 1.0 (`0x3f800001`, `0x3f7fffff`); nonzero
    `+0x04/+0x08/+0x0c`; draw count 0/1/−1; boost count 1 with 2.0f and with
    1.0f; candidates count 3 ignored.
- Pure-Python totals model: **4/4** vectors — dirty reset clears dwords/map
  and restores `1.0f`; scalar merge offsets; two-effect accumulator add +
  multiplicative coin and boost stacking (`70 -> 0x40c00000`); skipping
  `drink_id=0` and unresolved boost.
- Test suite: **17 tests OK** in 0.396 s (one test replays `--check` against
  the original exe; skipped only if the exe is absent on another host).
- Artifact hashes (LF output, matching the repo `analysis/**/*.json eol=lf`
  policy):
  - `analysis/rev/p06_agent34_findings.json` — 62,927 bytes, SHA-256
    `31bcf4d7b62aba80fe50b1aad5511d53a80229f73c337d08bc621ebcf19988d5`
  - `analysis/rev/p06_agent34_vectors.json` — 21,861 bytes, SHA-256
    `29ff8356d9141aa0c9018ca835fd3ede63a1e4d72d77d8d5639526c0f5962881`

## 6. Hypotheses and unresolved items

| ID | Status | Topic | Next probe |
| --- | --- | --- | --- |
| U04-34-A | UNRESOLVED | Identity/class and higher-level formula of `0x144dee180`, whose call at `0x144deeba3` consumes `GetSpecialDrinkRateMultiplier` result in `xmm7`, then converts to double and calls an indirect target; callers `0x144def8f2` (`0x144def8c0`) and `0x144df115d` (`0x144df10e0`). | Name `0x144dee180` from vtable/reflection records and callers, then decode how the multiplier is applied to result/round fields. |
| U04-34-B | HYPOTHESIS | Pairing of cooked names `FreeChangeCountBonus`, `RequiredAlcoholOffset`, `AlcoholMaxBonus` to raw `NextRoundEffect+0x04/+0x08/+0x0c`. | Trace consumers of `SoulSubsystem+0x2b0/+0x2b4/+0x2b8/+0x2bc` (e.g. `GetRoundTotals 0x144d209a0`) to name each accumulator. |
| U04-34-C | UNRESOLVED | Runtime enforcement of `RequiredUnlockedSpecialDrinkCount` (cooked value 4 on `Unique_Envy01`); owner U04 pseudocode omits it and has caveat C02 around `obj+0x124`. | Decode the eligibility/special-drink-count branch (candidate `0x144e2f600` plus field offset) and add vectors asserting Envy01 unlocks only with ≥4 distinct special drinks. |
| U04-34-D | UNRESOLVED | Object/asset identity behind `0x144e2dc40 -> 0x144e0ab30 -> f32[+0x40]` coin multiplier. | Resolve `0x142f057b0`, `0x144cfba40`, `0x142f072e0` class descriptors and `0x144de61c0` default object to name the coin-rate data asset. |

## 7. Console status

All verification here is **host-side Windows analysis** of the original
shipping executable and cooked exports. No PS4/Orbis hardware execution was
performed; console status is **console-PENDING** and not claimed.
