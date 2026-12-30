# p06 — agent-34 helper: U04 asset-side closure (special-drink rate map, totals reset/merge, NextRoundEffect predicate, cooked cross-check)

## Summary

Additive helper delivery on branch `agent-34/help-p06` for the U04 asset-side
slice of p06. Owner `agent-1/p06` is already `OWNER DONE` (`160112a`); this
branch creates only new `p06_agent34_*` files plus this report and does not
modify any owner or peer artefact.

Delivered and verified against the original Windows shipping executable
(`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 bytes, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
`0x140000000`; kept in `C:\dgps4-cache\original`, never committed):

- exact sparse-map getter `GetSpecialDrinkRateMultiplier 0x144e2e120`;
- exact `BCS_SoulModifierTotals` reset `0x144e365b0` and merge `0x144e36190`
  (including `SpecialDrinkRateBoosts` -> multiplicative map flow);
- exact `BCS_SoulNextRoundEffect` is-default predicate `0x144e36370` and the
  round-rebuild loop `0x144e29b90`;
- cooked 54-soul / 12-drink cross-check covering `AppearCondition`,
  `NextRoundEffect`, 7 boost links + paired unlockers, and the 8-special-drink
  table;
- corrections to earlier dossier/internal wording (coin multiplier path,
  predicate argument type, 8 vs 7 special drinks, runtime status of
  `RequiredUnlockedSpecialDrinkCount`).

Verification result: **46/46 static checks passed; Unicorn lookup 12/12;
Unicorn predicate 13/13; totals model 4/4; cooked boost flow PASS; 17 unit
tests OK; `--check` JSON replay PASS.**

PS4/Orbis console execution was not performed: **console-PENDING**, not claimed.

## Findings

### CONFIRMED — `GetSpecialDrinkRateMultiplier 0x144e2e120..0x144e2e1a7`

135 bytes, SHA-256
`8fbf2df8cfb8a9c5c3e48ee8cf5b4cf09ee8434570aa0f5ad07510aa0097c459`. Pure leaf
(no pdata, zero calls, ret `0x144e2e1a6`), emulated in Unicorn on synthetic
memory with the real exe bytes.

- `rcx = SoulSubsystem*`, `edx = u32 drink ID`; returns f32 bits in `xmm0`.
- Map base `SoulSubsystem+0x2c8` (inline `BCS_SoulModifierTotals` at `+0x2b0`):
  data `+0x00`, Num `+0x08` (subsystem `+0x2d0`), Max `+0x0c`, FreeCount `+0x34`
  (`+0x2fc`), inline buckets `+0x38` (`+0x300`), bucket ptr `+0x40` (`+0x308`,
  null ⇒ inline), HashSize `+0x48` (`+0x310`).
- Empty check is `Num == FreeCount` (returns 1.0f immediately).
- Bucket index is raw `u32(key) & (HashSize - 1)` — no hash mixing in body.
- Element stride `0x10`: `u32 key@+0`, `f32 multiplier@+4`, `i32 next@+8`
  (`-1` chain end). Key comparison is u32; match returns stored f32
  **bit-exactly** (`0xbf800001` passthrough verified).
- Default constant `1.0f` bytes `0000803f` at `0x146926338`.
- Only direct callers: `0x144d21916` in wrapper `0x144d218a0`, and
  `0x144deeba3` in unidentified helper `0x144dee180` (drink ID from
  `[rbx+0x34]`).

### CONFIRMED — totals reset `0x144e365b0..0x144e36789`

473 bytes, SHA-256
`c148c90c3584a59ef3dfd6edaafe0445f3612474aceb0a7a4671fa40397eda73`, pdata
`0x1484c215c`. Zeros dwords `+0x00..+0x0c`; sets `f32[+0x10]=1.0f`
(`c741100000803f` at `0x144e36624`, template `c745e70000803f` at
`0x144e36601`); resets TMap `+0x18` from empty template constant `0x14692ab90`
(`0000000080000000ffffffff00000000`), frees old data via `0x1411c4430`, clears
map fields, clamps via `0x141151160`, cookie check `0x1467ca450`.
Verified callers: `0x144e29bc9`, `0x144e2cd40`,
`0x144e32436`, `0x144e346c7`.

### CONFIRMED — merge `0x144e36190..0x144e3634d`

445 bytes, SHA-256
`4f36c55f590b049a1a409a5390718ee26ff65a6205597c032f7c1fcd6ba9f1c7`, pdata
`0x14818f410`. Argument `rdx = BCS_SoulNextRoundEffect*` (`soul+0x1d8`).
Scalar order (bytes at `0x144e36199`):
`totals+0x00 += effect+0x08`; `totals+0x0c += effect+0x0c`;
`totals+0x04 += effect+0x04`;
`totals+0x10 = f32(effect+0x00 * totals+0x10)` (`CoinGainedMultiplier`).
Boost TArray data `+0x28`, count `+0x30`, stride `0x30`: skip
`qword[entry+8]==0`; resolve soft ref `entry+0` via `0x1414ae5b0`, else
`0x1414d5a90(entry+8,0,0)` and re-resolve, skip if null; class check via
`0x144cecea0(0)` (`BCS_DrinkDataAsset`); `drink_id = u32[drinkObj+0x34]`, skip
if 0; map find-or-add with default `1.0f` (`c74424700000803f` at
`0x144e36277`, insert `0x141d97970` at `0x144e36300`); multiply
`map[id] = f32(entry[+0x28] * existing_or_1.0f)` at `0x144e36312`. Only caller
`0x144e29c56`.

### CONFIRMED — `BCS_SoulNextRoundEffect` predicate `0x144e36370..0x144e363b0`

64 bytes, SHA-256
`1dd812a1ea90b0701170333be09941a513567ffc24ccdf0182a45c96776940a2`; leaf, no
pdata, no calls. **Takes `BCS_SoulNextRoundEffect*` (`soul+0x1d8`), not
`BCS_SoulModifierTotals*`.** Returns true (effect is default/no-op, skip
queueing) iff: `|f32[+0x00] - 1.0f| <= 1e-8f` (`comiss` + `ja`; constants
`0x146926338`, `0x14693de04` `77cc2b32`, mask `0x146926520`), `u32[+0x04]==0`,
`u32[+0x08]==0`, `u32[+0x0c]==0`, `s32[+0x10]<=0` (signed), and
`u32[+0x30]` (boost count) `==0`.

- Quirks confirmed by emulation: NaN passes (`comiss` unordered, `ja` not
  taken); adjacent f32 values `0x3f800001`/`0x3f7fffff` fail; candidate array
  count at `+0x20` is ignored; boost count 1 forces non-default even at 1.0f.
- Struct layout: `+0x00` f32 coin multiplier; `+0x04/+0x08/+0x0c` raw u32
  accumulators; `+0x10` s32 `DrawSkillItemCount`; `+0x18/+0x20/+0x24`
  `DrawSkillItemCandidates` TArray; `+0x28/+0x30/+0x34` `SpecialDrinkRateBoosts`
  TArray (stride `0x30`, soft ref `+0x00/+0x08`, rate f32 `+0x28`).
- Sole caller `0x144e29aa1` in `AcquireSoul 0x144e293e0`:
  `lea rcx,[r13+0x1d8]; call; test al; jne 0x144e29af5`. False appends the soul
  ID to pending TArray `this+0x108`; true skips.

### CONFIRMED — round rebuild `0x144e29b90..0x144e29d9b`

523 bytes, SHA-256
`99f3ad1fff665e6ec0955cd51cfc29c15011f85e5f2c857db7dfdd94b1a65b8e`, pdata
`0x1481a7234`. Resets totals on `this+0x2b0`, loops pending soul IDs at
`this+0x108`, DemoBuild cache check, helper `0x144e29da0`, asset lookup
`0x144c67fe0(this+0x320,key)`, merges `asset+0x1d8`, and if `effect+0x10 > 0`
copies `DrawSkillItemCandidates` into `0x18`-byte out entries; clears pending,
sets `byte[this+0x318]=1`, calls `0x142302eb0(this+0x68,...)`. Caller
`0x144debbcb` in `0x144debb90`.

### CONFIRMED — cooked cross-check

Sources: `analysis/gameplay/search_mode.json` (1,358,834 B, SHA-256
`c01d12ea01316188477fbea66c5810819da440b4541fcd19596ee76ff21af7a6`) and
`analysis/gameplay/extracted/data/souls.json` (56,694 B, SHA-256
`2def7b5edf0fa03bafd4a7f20f8527a10cc2db496df7e483d0405d596d79ab25`). Both
exports normalize identically for all **54 souls** with 54 unique SoulIDs.

- `AppearCondition` on **42 souls**: `RequiredSoulIDs` 32 (all lists length 1,
  32 refs all resolve to known SoulIDs), `RequiredTipID` 5 (all `"LustSoul"`),
  `MinGameLevel` 7 (`{2:2,3:1,4:2,5:2}`), `AllowedGameLevels` 2
  (`Gold01=[2]`, `Silver01=[1]`), `RequiredLevelWinCount` 2 (both 3),
  `RequiredUnlockedSpecialDrinkCount` 1 (`Unique_Envy01=4`).
- `NextRoundEffect` on **11 souls**: `SpecialDrinkRateBoosts` 7,
  `CoinGainedMultiplier` 1 (`Miser01=2.0f` bits `0x40000000`),
  `AlcoholMaxBonus` 1 (`Drunkard01=6`), `FreeChangeCountBonus` 1
  (`Rejection01=1`), `RequiredAlcoholOffset` 1 (`Blessed01=-3`),
  `DrawSkillItemCount` 1 + `DrawSkillItemCandidates` 1 (`Blessed01`, count 1,
  candidates `DA_SkillItemV2_0001/0002/0003`).
- **7 boost links** (all `Common_<school>05`, `RateMultiplier=2.0f`):
  `Pride05->DA_Drink_0050/id50/alcohol1`; `Sloth05->0060/60/1`;
  `Lust05->0070/70/1`; `Wrath05->0080/80/5`; `Greed05->0090/90/5`;
  `Envy05->0100/100/5`; `Gluttony05->0110/110/5`. Each paired
  `DA_Soul_Unique_<school>01` unlocks the same drink.
- **Drinks correction:** `drinks.json` has 12 assets and **8** with
  `bIsSpecial=true`: IDs **50,60,70,80,90,100,110,120**. 7 are boostable
  (50–110); `DA_Drink_0120` (alcohol 1, `bAlcoholFollowsBartender`,
  `bDrawOnlyByTransform`) is special but has no soul boost/unlock. Earlier
  "7 special" shorthand is wrong.
- Normal-play implication: all boost carriers are Common (non-Unique) and
  owner U04 recovers non-Unique reacquire rejection, and each boosted drink has
  exactly one carrier ⇒ normal play yields 2.0 per boosted drink. Merge math
  supports multiplicative stacking in general (synthetic `2.0*3.0=6.0` vector).

### CONFIRMED corrections

1. `GetEffectiveRequiredCoin 0x144e2d9e0` and `CanAcquireSoul 0x144e2a6d0` do
   **not** call `GetSpecialDrinkRateMultiplier 0x144e2e120`. Both call
   `0x144e2dc40` and `0x144e0ab30` and read `f32[+0x40]` (fallback 1.0f) as the
   coin multiplier. P41 dossier wording conflating this with the special-drink
   map is incorrect; owner U04's `GetEffectiveRate(progress)+0x40` matches our
   call-edge scan.
2. `0x144e36370` is the `BCS_SoulNextRoundEffect` is-default gate, not a totals
   function.
3. `RequiredUnlockedSpecialDrinkCount` is confirmed in cooked data only; its
   runtime enforcement location is not established in this slice.

### HYPOTHESIS / UNRESOLVED blockers

- **U04-34-A (UNRESOLVED):** class identity and formula of `0x144dee180`
  (consumes lookup result in `xmm7` at `0x144deeba3`; callers `0x144def8c0` and
  `0x144df10e0`). Next probe: name it via vtable/reflection/callers, decode how
  the multiplier is applied.
- **U04-34-B (HYPOTHESIS):** one-to-one pairing of cooked
  `FreeChangeCountBonus`/`RequiredAlcoholOffset`/`AlcoholMaxBonus` to raw
  `+0x04/+0x08/+0x0c`. Next probe: trace consumers of totals
  `+0x2b0/+0x2b4/+0x2b8/+0x2bc` (e.g. `GetRoundTotals 0x144d209a0`).
- **U04-34-C (UNRESOLVED):** runtime enforcement of
  `RequiredUnlockedSpecialDrinkCount=4` on `Unique_Envy01`; owner U04
  pseudocode omits it (caveat C02 around `obj+0x124`). Next probe: decode
  eligibility/special-drink-count branch (candidate `0x144e2f600`) and add
  vectors.
- **U04-34-D (UNRESOLVED):** asset identity behind
  `0x144e2dc40 -> 0x144e0ab30 -> f32[+0x40]`. Next probe: resolve class
  descriptors `0x142f057b0/0x144cfba40/0x142f072e0` and default object
  `0x144de61c0`.

## Changes

All files are new on branch `agent-34/help-p06` (no existing files modified):

- `tools/rev/p06_agent34_model.py` (33,997 B) — stdlib-only f32 helpers,
  exact `lookup_from_tmap_layout`, `SpecialDrinkRateMap`, `NextRoundEffect`
  predicate model, `SoulModifierTotals` reset/merge model, cooked loaders and
  cross-check (normalizes both exports, asserts all 54 souls agree).
- `tools/rev/p06_agent34_probe.py` (65,393 B) — PE identity checks, function
  SHA-256 pins, raw bytes/constants, Capstone call-edge assertions, direct-call
  scans, Unicorn execution of real `0x144e2e120` and `0x144e36370` bodies,
  model vectors, cooked flow, deterministic LF JSON emit and `--check`.
- `analysis/rev/p06_agent34_findings.json` (62,927 B, SHA-256
  `31bcf4d7b62aba80fe50b1aad5511d53a80229f73c337d08bc621ebcf19988d5`) —
  machine-readable findings, checks, layouts, corrections, blockers.
- `analysis/rev/p06_agent34_vectors.json` (21,861 B, SHA-256
  `29ff8356d9141aa0c9018ca835fd3ede63a1e4d72d77d8d5639526c0f5962881`) —
  12 lookup + 13 predicate + 4 totals vectors and cooked snapshots.
- `tests/rev/test_p06_agent34_u04.py` (26,812 B) — 17 unittest cases covering
  cooked counts/relationships, model vs committed vectors, predicate/float
  quirks, reset/merge offsets, findings consistency, and `--check` replay
  against the original exe (skipped only where exe is absent).
- `docs/rev/p06_agent34_u04_special_drink_rates.md` — full dossier-style
  evidence, layouts, pseudocode, corrections, unresolved probes.
- `reports/helpers/p06-agent-34.md` — this report.

## Verification

All commands run from `C:\dgps4-a34\repo`:

1. `python tools\rev\p06_agent34_probe.py` — emitted both JSON files:

```text
binary: PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe size=151393064 sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 image_base=0x140000000
checks: 46/46 passed
emulation: lookup 12/12 predicate 13/13
model_totals: 4/4 cooked_boost_flow=PASS
cooked: souls=54 appear_condition_souls=42 boosts=7 special_drinks=8
wrote: C:\dgps4-a34\repo\analysis\rev\p06_agent34_findings.json (62927 bytes), C:\dgps4-a34\repo\analysis\rev\p06_agent34_vectors.json (21861 bytes)
RESULT: PASS
```

2. `python tools\rev\p06_agent34_probe.py --check`:

```text
binary: PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe size=151393064 sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 image_base=0x140000000
checks: 46/46 passed
emulation: lookup 12/12 predicate 13/13
model_totals: 4/4 cooked_boost_flow=PASS
cooked: souls=54 appear_condition_souls=42 boosts=7 special_drinks=8
check: findings_match=True vectors_match=True
RESULT: PASS
```

3. `python -m unittest tests.rev.test_p06_agent34_u04 -v`:

```text
Ran 17 tests in 0.396s
OK
```

   Tests cover: 54-soul export agreement + source hashes; `AppearCondition`
   distribution; `RequiredUnlockedSpecialDrinkCount` raw field; 11
   `NextRoundEffect` scalars; 7 boost links + unlockers; 12-drink special flags;
   lookup model vs all 12 committed Unicorn vectors; lookup edge/error cases
   (collision chain, empty bucket, stale free map, HashSize 0, cycle, high-bit
   key); predicate model vs all 13 committed Unicorn vectors; predicate quirks
   incl. NaN; totals model vs 4 vectors; exact reset/merge offsets; boost
   stacking/skips; f32 rounding (`1.1f*1.1f=0x3f9ae148`); cooked boost flow
   (50–110 = 2.0f, 0/10/120 = 1.0f, all effects coin=2.0f); findings/vectors
   consistency; `--check` subprocess replay.

What failed during development and was fixed (no residual failures):

- First probe run failed with `NameError: UC_X86_REG_RAX` in the predicate
  harness; imported the constant and re-ran clean.
- Initial tests assumed `Blessed01.RequiredAlcoholOffset` was float-encoded and
  mis-chose a lookup key that hashed to an empty bucket; corrected to integer
  `-3` and to keys sharing bucket 0 (70/72/74 plus 71 for empty bucket), and
  fixed the cycle test to use a non-matching key (`4` vs element key `2`).
  Final run: **17/17 OK**.

Not verified / not claimed: PS4/Orbis execution (console-PENDING), and the four
open items U04-34-A..D in §Findings. No original game files are included in
this branch.

## Handoff / Next steps

- Integrator: this branch is additive documentation/model/probe/test only.
  Merge alongside `agent-1/p06` if the U04 closure is wanted in `main`; no
  owner files conflict (all new `p06_agent34_*` paths, new dirs `tools/rev`,
  `tests/rev`, `docs/rev`, `analysis/rev`).
- Host port consumers: use `tools/rev/p06_agent34_model.py` as the reference
  for map lookup/default `1.0f`, multiplicative map merge, additive accumulator
  offsets, and the exact is-default predicate (including its candidate-count
  and NaN quirks).
- Follow-up probes: (A) identify `0x144dee180` and its multiplier formula;
  (B) name raw `+0x04/+0x08/+0x0c` via totals consumers; (C) decode
  `RequiredUnlockedSpecialDrinkCount` enforcement without duplicating
  agent-39/owner work; (D) name the `0x144e2dc40/0x144e0ab30` coin-rate asset.
- Related peer artefacts referenced: owner `agent-1/p06` @ `160112a`
  (`docs/gameplay/search_rules_recovered.md`, U04); `agent-13/help-p06`
  @ `2153566` (soul draw/emu vectors); `agent-11/help-p41` @ `ed55571` (soul
  data map helpers); `agent-39` (independent U-items / C02 eligibility).
