# Bar, drink and skill-item rule functions — reverse-engineering dossier (task p39)

- **Task:** p39 (agent-9) — RE squad dossier for bar/drink/skill-item rule functions, paired with p04 (agent-3), p58 (agent-13), p71 (agent-19).
- **Original exe:** `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, size **151393064** bytes, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`.
- **Machine-readable evidence:** `analysis/rev/bar_rules_functions.json` (this document is generated from it).
- **Vectors:** `analysis/rev/bar_rules_vectors.json` (static input→output cases).
- **Deterministic checker:** `tools/rev/check_bar_rules_vectors.py` (pure Python 3, no third-party deps).
- **Date:** 2026-12-30.

## How to verify

```powershell
python tools/rev/check_bar_rules_vectors.py
# expected: vectors: 159/159 passed ... RESULT: PASS
```

The checker re-implements only formulas transcribed from observed x86-64 instructions (documented per unit below). Each static vector records the instruction-level reason in its `note`. No vector expectation comes from the clean-room reference implementation.

## Method and limits

- **No decompiler was used.** Function tables were located by the UFunction binder at `0x1413eff20` (1244 tables in the exe); class/table names come from `analysis/gameplay/classes.json` and the extracted table map. Function bodies were disassembled with Capstone 5.0.7 (64-bit, detail) over the PE `.text` using `.pdata` RUNTIME_FUNCTION bounds and annotated with resolved RIP-relative targets (strings, class-name pointers).
- **Wrappers vs impls:** Many table entries are UFUNCTION thunks that copy parameters and `jmp`/`call` a shared implementation (`tails.py`). Both addresses are given where known.
- **Pseudocode policy:** formulas in code blocks are direct transcriptions of observed instructions (float32 vs double, `cvttss2si` truncation vs `cvtss2si` round-to-nearest-even, signed 32-bit clamps). Anything not observed is listed under *Unresolved* and never drives vector expectations.
- **No decompiler / no hardware/Ghidra claims:** Structures are described by observed offsets; UPROPERTY names are only claimed where the cooked data asset field and the native offset usage agree (e.g. `Alcohol` ↔ `+0x4c`). BP-only effects (cooked Blueprint bytecode) are explicitly marked as blockers.

### Status legend

| Status | Meaning |
|---|---|
| `resolved` | Acceptance question answered from complete observed instruction paths, backed by vectors. |
| `partial` | Core native pieces decoded and verified, but part of the question depends on undecoded BP bytecode, helper functions, or field-name mapping. |
| `blocker` | No native implementation found/decoded for this question; only asset facts and an exact next probe are recorded. |

## Status summary (U01–U24)

| Unit | Status | Question | Native functions mapped | Vectors |
|---|---|---|---|---|
| U01 | **partial** | Which native field/function classifies a drink as strong/weak? | 1 | 0 |
| U02 | **blocker** | How is RequiredFamAlcoholPercent compared (int vs float, denominator)? | 0 | 0 |
| U03 | **blocker** | How/when DrinkTransformRules roll (order, chaining, require-unlocked gate)? | 0 | 0 |
| U04 | **blocker** | Is halving integer division/truncation, floor, or round? | 0 | 0 |
| U05 | **partial** | Exact order of base, multipliers, buffs, clamp in Drink/PreviewAlcoholDelta | 2 | 9 |
| U06 | **partial** | Is bust current > max or >= max, and where is it evaluated? | 8 | 35 |
| U07 | **partial** | How are RankRequiredAlcohol / mode / percentage / offsets turned into effective thresholds? | 8 | 31 |
| U08 | **blocker** | How does draw weight decay per copy in hand (base/exponent/rounding) and what counter does Doping use? | 3 | 0 |
| U09 | **partial** | How are FamSkillComboWeightMultipliers applied during selection? | 2 | 0 |
| U10 | **blocker** | When bAlcoholFollowsBartender drink 0120 samples Fam intoxication and how halving/multipliers interact | 0 | 0 |
| U11 | **resolved** | What comparator decides the rule trigger and on which values? | 3 | 13 |
| U12 | **partial** | How is the Fam rule gauge updated/carried/reset and how do Fam blessing/apply functions work? | 13 | 45 |
| U13 | **resolved** | Is current alcohol clamped to >=0 before bust evaluation? | 7 | 8 |
| U14 | **partial** | How does SetupDrinkDeck sample drinks from deck options and in what order? | 6 | 0 |
| U15 | **partial** | Does BP_SkillEffect_ClearCards_C clear/spawn Checks, and how does the rank payload map? | 2 | 0 |
| U16 | **blocker** | Are rules 0005/0016 dormant and where are search-mode/self-destruct effects implemented? | 0 | 0 |
| U17 | **partial** | When do buff card remain-turn counters decrement/expire relative to turn end and rule change? | 4 | 0 |
| U18 | **partial** | When do DA_DeckTemplate00..03 replace weighted DrinkDeckPatterns? | 3 | 0 |
| U19 | **partial** | How do seal/face-down/trick-use restriction and Trick Tax cost work natively? | 8 | 0 |
| U20 | **partial** | How often can the max-down ability trigger, which status is targeted, and what clamps the max? | 3 | 7 |
| U21 | **partial** | Where is FamAlcoholMaxMultiplier applied and what comparator does OverkillOnlyFinish use? | 2 | 11 |
| U22 | **partial** | Do rank-1 effect payloads default to x2 / 100%? | 0 | 0 |
| U23 | **blocker** | How does PlayerProgress resolve level from XP and which initial alcohol max row is used? | 0 | 0 |
| U24 | **blocker** | Beyond lock flags, what are the card-pool weights/exclusions for hand rewrites? | 0 | 0 |

Totals: **2 resolved, 14 partial, 8 blocker**; **159 deterministic vector cases** over 23 functions.

## Resolved static class getters

UClass static getters embed their class name as UTF-16 in the getter body; these were resolved directly:

| Getter VA | Class |
|---|---|
| `0x144cfba40` | `BCS_PlayerProgressSubsystem` |
| `0x144cfc2d0` | `BCS_FamSkillItemDataAsset` |
| `0x144cff6e0` | `BCS_SoulSubsystem` |
| `0x144ce4950` | `BCS_DrinkResultEffect_AddAlcohol` |
| `0x144ce4a30` | `BCS_DrinkResultEffect_GiveDeltaAlcohol` |
| `0x144ce6f00` | `BCS_DrinkResultEffect_OverkillOnly` |
| `0x144ceb590` | `BCS_Drinker_Player` |
| `0x144ce7a90` | `BCS_Drinker` |

## Shared observed object offsets

### DrinkerStatusComponent

| Offset | Meaning (observed usage) |
|---|---|
| `+0x120` | IsBusted bool |
| `+0x121` | bool cleared at end of Drink |
| `+0x124` | currentAlcohol int |
| `+0x128` | previousAlcohol int |
| `+0x12c` | alcoholMax int |
| `+0x130` | alcoholPercent float |
| `+0x198` | int accumulated from drink+0x5c, clamp 0..3 (probably TP) |
| `+0x19c` | int total positive alcohol added |
| `+0x1a0` | state byte (pct>0.6f ->2, >0.2f ->1) |
| `+0x1a1` | bool totalDelta>=5 |
| `+0x1a8` | TArray<DrinkResultEffect*> active effects ptr |
| `+0x1b0` | active effect count |
| `+0xc0/+0xd0/+0xe0/+0xf0/+0x110` | multicast delegates (bust / current changed / max changed / state198 changed / drink applied) |

### DrinkDataAsset

| Offset | Meaning (observed usage) |
|---|---|
| `+0x34` | DrinkID int |
| `+0x48` | bool strong-drink classification (field name unconfirmed) |
| `+0x4c` | Alcohol int |
| `+0x50` | computed base delta int (runtime) |
| `+0x58` | computed effect-adjusted delta int (runtime) |
| `+0x5c` | int summed into DrinkerStatus+0x198 (probably TP) |
| `+0xac` | AppliedBlessingCount int |

### MainGameSubsystem

| Offset | Meaning (observed usage) |
|---|---|
| `+0x98` | gauge changed delegate |
| `+0xb0` | registered actor/comp ptr; +0x340 is player DrinkerStatusComponent |
| `+0xb8` | registered actor/comp ptr; +0x340 is Fam DrinkerStatusComponent |
| `+0xc8/+0xd0` | deck TArray<DrinkDataAsset*> / count |
| `+0x178` | TMap<int,int> blessing counts by DrinkID |
| `+0x2b0` | active FamSkillItem ptr |
| `+0x2b8` | active Fam item array |
| `+0x2d0` | current Fam rule override item ptr (reads +0x1f8 gauge max, +0xec overkill threshold) |
| `+0x37c` | int epoch counter used by per-epoch caches |
| `+0x398/+0x39c/+0x3a0` | float modifiers |
| `+0x47c` | float rank scaling w |
| `+0x488` | int rank base |
| `+0x630` | Fam rule gauge int |
| `+0x634` | gauge overflow int |
| `+0x644` | cumulative max-down int |
| `+0x680` | current FamSkillItem ptr |
| `+0x688` | partner item ptr |

### RankData

| Offset | Meaning (observed usage) |
|---|---|
| `+0x10` | UClass* owner class |
| `+0x34` | rank key int |
| `+0x84` | RequiredAlcohol int |
| `+0x88` | bRequiredAlcoholIsPercentage bool |
| `+0x90` | RankRequiredAlcohol array ptr |
| `+0x98` | count |
| `+0xa0` | mode byte (1=OffsetFromAlcoholMax) |

## Function tables used

### BCS_DrinkerStatusComponent — table `0x1478c0ae0` (19 entries)

| Entry | VA |
|---|---|
| AddAlcoholMax | `0x144cf66d0` |
| AddCurrentAlcohol | `0x144cf6960` |
| Bust | `0x144cf6d10` |
| CanDrink | `0x144cf6d30` |
| Drink | `0x144cf70e0` |
| GetAlcoholOverflow | `0x144cf7770` |
| GetAlcoholPercent | `0x144cf77a0` |
| GetLastDrink | `0x144cf80b0` |
| GetLastDrinkAlcoholSum | `0x144cf8130` |
| Init | `0x144cf8b00` |
| IsBustable | `0x144cf8d00` |
| IsBusted | `0x144cf8d30` |
| LevelUp | `0x144cf9000` |
| PreviewAlcoholDelta | `0x144cf9bc0` |
| Reset | `0x144cf9f60` |
| SetAlcoholMax | `0x144cfa570` |
| SetCurrentAlcohol | `0x144cfa750` |
| SetTotalTP | `0x144cfab30` |
| WouldBustOnDrink | `0x144cfb360` |

### BCS_DrinkDataAsset — table `0x1478beb10` (6 entries)

| Entry | VA |
|---|---|
| GetAdditionalSkillRandom | `0x144cf7650` |
| GetAdditionalSkills | `0x144cf76f0` |
| GetBlessingMultiplier | `0x144cf78f0` |
| HasAdditionalSkill | `0x144cf8a40` |
| PlayEffects | `0x144cf9910` |
| ResetToDefault | `0x144cf9fe0` |

### BCS_DrinkerSkillComponent — table `0x1478c0540` (4 entries)

| Entry | VA |
|---|---|
| ActivateSkillItem | `0x144cf6440` |
| AddActiveSkill | `0x144cf64d0` |
| AddBuffSkill | `0x144cf6760` |
| Reset | `0x144cf9f40` |

### BCS_SkillDataFunctionLibrary — table `0x14791e080`

| Entry | VA |
|---|---|
| GetEffectiveTrickRank | `0x144d1f580` |
| GetEffectiveTrickRequiredAlcohol | `0x144d1f650` |
| GetMaxSkillRank | `0x144d20180` |
| GetSkillDescriptionMain | `0x144d20d60` |
| GetSkillEffects | `0x144d20f90` |
| GetSkillRankData | `0x144d21310` |

### BCS_MainGameSubsystem — table `0x147915790` (109 entries)

| Entry | VA |
|---|---|
| AddFamRuleGauge | `0x144d1b7f0` |
| ApplyFamSkill | `0x144d1bf50` |
| ApplyFamSkillCombo | `0x144d1bfe0` |
| BanDrinkFromDeckOptionByDrinkID | `0x144d1c570` |
| BlessDrinkByDrinkID | `0x144d1c610` |
| CalcDrinkDeckBonus | `0x144d1c8c0` |
| CalcVictoryCoinReward | `0x144d1ca70` |
| GetBlessedAlcohol | `0x144d1e5a0` |
| GetCoinChangeFamRuleCost | `0x144d1e9f0` |
| GetDrinkBlessingCount | `0x144d1f240` |
| GetFamRuleChangeCost | `0x144d1f740` |
| GetFamRuleGauge | `0x144d1f770` |
| GetFamRuleGaugeMax | `0x144d1f7a0` |
| InitDrinkDeck | `0x144d232e0` |
| InitDrinkDeckOption | `0x144d23370` |
| InitDrinkDeckTemplates | `0x144d23480` |
| IsFamOverkill | `0x144d23970` |
| PayFamRuleChangeCost | `0x144d26100` |
| ResetFamRuleGauge | `0x144d273a0` |
| SelectRandomFamSkillItem | `0x144d279a0` |
| SetDrinkDrawModifier | `0x144d285a0` |
| SetFamDrinkBlessing | `0x144d286e0` |
| SetupDrinkDeck | `0x144d29d40` |
| SortDrinkDeck | `0x144d2a490` |
| TakeDrinkFromDeck | `0x144d2a7d0` |

### BCS_FamSkillAbility_LockRandomTrickType — table `0x1478c9f90` (1 entries)

| Entry | VA |
|---|---|
| HandleCurrentSkillItemsChanged | `0x144cf83a0` |

### BCS_FamSkillAbility_PlayerMaxDownUnlessStronger — table `0x1478cb540` (2 entries)

| Entry | VA |
|---|---|
| OnFamAlcoholUpdatedByDrink | `0x144cf92b0` |
| OnPlayerAlcoholUpdatedByDrink | `0x144cf96d0` |

### BCS_SkillItemDataAsset — table `0x14791fc20`

| Entry | VA |
|---|---|
| ActiveSkills | `0x144d1afb0` |
| ActiveSkillsAtRank | `0x144d1b080` |
| HasUsableTrick | `0x144d23050` |

### BCS_SkillItemDeckDataAsset — table `0x14791fc80`

| Entry | VA |
|---|---|
| GetRandomSkillItemDataAsset | `0x144d20620` |

## Unit-by-unit evidence

### U01 — Strong/weak drink classification

**Status:** `partial`  
**Question:** Which native field/function classifies a drink as strong/weak?  
**Confidence:** high for offsets/reads; low for which data property maps to +0x48

**Native functions:**

| Class | Function | Wrapper / table VA | Impl VA |
|---|---|---|---|
| BCS_MainGameSubsystem | CalcDrinkDeckBonus | `0x144d1c8c0` | `0x144decde0` |

**Evidence:**

- CalcDrinkDeckBonus impl 0x144decde0 iterates TArray<DrinkDataAsset*> at [subsys+0xc8] (count [subsys+0xd0]) and for each non-null entry adds *(int*)(drink+0x4c) to an alcohol accumulator and increments a counter when byte[drink+0x48] != 0.
- MainGameSubsystem::GetBlessedAlcohol impl 0x144df0bb0 reads *(int*)(drink+0x4c) as the drink's base alcohol, and *(int*)(drink+0x34) as DrinkID; matching data assets: DA_Drink_* have integer fields DrinkID and Alcohol.
- Extracted drinks.json exposes no bStrongDrink/bIsWeak property; boolean properties present are bIsSpecial, bAlcoholFollowsBartender, bDrawOnlyByTransform, bIgnorePerGlassAlcoholEffects. The reflection field name mapped to drink+0x48 is not yet proven.
- DrinkerStatus core 0x144da9b50 accumulates *(int*)(drink+0x5c) into DrinkerStatus+0x198 (clamped 0..3 when !IsGodModeTP); drinks.json has integer TP values matching the 0..3 range (0010=1, 0020=1, 0030=1, 0040=2, 0050=2, 0060=2, 0070=3, 0090=2, 0100=3, 0110=3, 0120=3), so +0x5c is probably TP (hypothesis, not proven).

**Pseudocode (from disassembly):**

```text
CalcDrinkDeckBonus(subsys):
  total_alcohol = 0; strong_count = 0
  for drink in subsys.deck[0..count):
    if drink:
      total_alcohol += drink->Alcohol            // [drink+0x4c]
      if drink->byte_0x48 != 0: strong_count += 1
  // +5 * strong_count enters the deck-bonus weight in the rest of 0x144decde0
```

**Data / field facts:**

- `drinks.json`: DrinkID; Alcohol; TP; bIsSpecial; bAlcoholFollowsBartender; bDrawOnlyByTransform; bIgnorePerGlassAlcoholEffects; AdditionalSkills; AdditionalSpecialSkill
- `drink_offsets`: `+0x34` = DrinkID (int, confirmed by GetBlessedAlcohol); `+0x48` = bool read as strong-drink predicate in CalcDrinkDeckBonus (field name unconfirmed); `+0x4c` = Alcohol (int, confirmed by GetBlessedAlcohol/Drink/Preview); `+0x5c` = int accumulated into DrinkerStatus+0x198 clamp 0..3 (probably TP, hypothesis)

**Resolved:**

- drink+0x4c is the integer Alcohol value used by the drink delta pipeline
- CalcDrinkDeckBonus counts strong drinks via byte[drink+0x48]

**Unresolved / limits:**

- Name/meaning of byte[drink+0x48] (which UPROPERTY it is) and therefore the exact strong/weak predicate per drink
- Whether the deck-builder selects by bIsSpecial / Alcohol thresholds

**Next probe:** Dump UClass/UProperty offsets for BCS_DrinkDataAsset from the exe reflection metadata or cooked CDO (FProperty OffsetInternal) to map +0x48; cross-check against SetupDrinkDeck impl 0x144df7710 / pool builder 0x144def8c0 (0x144dee180) where strong/weak patterns are sampled.

**Vectors:** none (see status/next probe).

### U02 — RequiredFamAlcoholPercent=50 denominator/rounding (Fam rule 0006)

**Status:** `blocker`  
**Question:** How is RequiredFamAlcoholPercent compared (int vs float, denominator)?  
**Confidence:** blocker

**Evidence:**

- Extracted DA_FamSkillItem_0006 carries RequiredFamAlcoholPercent=50 and RequiredUnlockedDrinks=[DA_Drink_0120] (analysis/gameplay/extracted/data/fam_skills.json).
- FName string 'RequiredFamAlcoholPercent' is present in the exe data (file offset 0x78d6ee8, found by string scan), but no xref in the functions disassembled for p39 reads it.
- The condition is consumed by a Fam-skill effect/Blueprint (cooked Blueprint class, e.g. GA_FamSkillEffect_Astakila_C per g01 notes), not by a native function in the 1244 mapped function tables.

**Data / field facts:**

- `fam_skills.json`: RequiredFamAlcoholPercent=50 (rule 0006); bIsEnabled

**Resolved:**

- The field and its value are confirmed in the cooked Fam rule asset

**Unresolved / limits:**

- Comparison/rounding code not located in native exe
- Whether percentage uses fam current alcohol, current max, or initial max

**Next probe:** Resolve xrefs of the RequiredFamAlcoholPercent FName in the exe (scan for the name pointer in .text/relocs) or disassemble the cooked Blueprint bytecode for GA_FamSkillEffect_Astakila_C / Fam rule 0006 evaluation; check BCS_MainGameSubsystem GetCurrentFamAlcoholMax impl 0x144df0df0 and GetFamRuleGauge/IsFamRuleGaugeFull wrappers as possible native gate helpers.

**Vectors:** none (see status/next probe).

### U03 — Transform roll protocol/order and unlock of 0030/0040

**Status:** `blocker`  
**Question:** How/when DrinkTransformRules roll (order, chaining, require-unlocked gate)?  
**Confidence:** blocker

**Evidence:**

- MainGameRule data (main_game_rule.json) contains DrinkTransformRules with source drink 0010 -> targets 0030 (rate 30) and 0040 (rate 100), both bRequireTargetUnlocked=true (values serialized in src/gameplay/bar_rules_data.inc).
- DrinkDataAsset fields bDrawOnlyByTransform (0030, 0040, 0120) and bIgnorePerGlassAlcoholEffects (0030) exist in drinks.json.
- No native function among the tables disassembled for p39 reads the transform rules; GetSuggestedFamSkillPartner/SetupDrinkDeck do not contain the rule roll in the portions decoded.

**Data / field facts:**

- `main_game_rule.json`: DrinkTransformRules (rate, bRequireTargetUnlocked); InitialUnlockedDrinks
- `drinks.json`: bDrawOnlyByTransform; bIgnorePerGlassAlcoholEffects

**Resolved:**

- Rule data and flags confirmed in assets

**Unresolved / limits:**

- Native/BP roll site, RNG call, ordering and chaining, when 0030/0040 become unlocked

**Next probe:** Scan exe for FName 'DrinkTransformRules' and 'bRequireTargetUnlocked' xrefs; if none, disassemble cooked Blueprint bytecode for the draw/transform path; also decode BCS_MainGameSubsystem InitDrinkDeckOption impl 0x144df1ff0 and SetupDrinkDeck 0x144df7710.

**Vectors:** none (see status/next probe).

### U04 — Halving rounding (Double-Fist gain, 0006 Fam intox, negatives)

**Status:** `blocker`  
**Question:** Is halving integer division/truncation, floor, or round?  
**Confidence:** blocker

**Evidence:**

- No native halving instruction for alcohol gain was located in the p39 function set.
- The only verified rounding helpers are the float bias idiom (0x144dcfc10, 0x144dce5f0, 0x144dce860) and round-half-even cost scaler 0x144decd20; neither is proven to implement halving.

**Data / field facts:**

- `skill_items.json`: legacy buff cards 0006-0008 / 0101-0204 carry no rank alcohol fields
- `fam_skills.json`: rule 0006 RequiredFamAlcoholPercent=50

**Resolved:**

- (none)

**Unresolved / limits:**

- Halving site and rounding mode
- Scope per glass vs total vs Fam alcohol

**Next probe:** Locate FName/string 'ReduceAlcoholResultRandom' or the effect class name in cooked assets, extract BP_SkillEffect_ReduceAlcoholResultRandom_C bytecode/CDO, and inspect MainGameSubsystem ApplyFamSkill chain (0x144deb9f0 -> 0x144dcefc0) once 0x144dcefc0 is disassembled.

**Vectors:** none (see status/next probe).

### U05 — Per-glass delta pipeline order (base alcohol * multipliers, truncation, clamp, bust)

**Status:** `partial`  
**Question:** Exact order of base, multipliers, buffs, clamp in Drink/PreviewAlcoholDelta  
**Confidence:** high for the native pipeline skeleton; partial for BP effect hooks

**Native functions:**

| Class | Function | Wrapper / table VA | Impl VA |
|---|---|---|---|
| BCS_DrinkerStatusComponent | Drink | `0x144cf70e0` | `0x144da9b50 (via 0x144da9a40)` |
| BCS_DrinkerStatusComponent | PreviewAlcoholDelta | `0x144cf9bc0` | `0x144daa870 (via 0x144daa850)` |

**Evidence:**

- 0x144daa870 (preview loop): for each drinks[i] (TArray at rdx, count [rdx+8]) uses multiplier xmm1 = floatMults[i] when i < floatMults.count and i >= 0, else 1.0f (0x146926338 low dword 0x3f800000); does cvtdq2ps(int[drink+0x4c]) * xmm1 via mulss; cvttss2si rax,xmm0 (64-bit truncate toward zero); clamps min 99 (0x63) and max -99 (-0x63); stores int at delta array slot.
- 0x144da9b50 (Drink core): same per-drink delta computed and written to [drink+0x50]; sums *(int*)(drink+0x5c) into a TP-like accumulator; merges active effects list [this+0x1a8] with effects on the drinks; filters/iterates BCS_DrinkResultEffect_AddAlcohol (class getter 0x144ce4950).
- Per drink: eax = 0x144da9910(drink, baseDelta, &activeEffects); [drink+0x58]=eax; total += eax. Remaining non-AddAlcohol effects are passed through 0x144cf5720(effect, total) to transform the running total.
- After the loop, byte[this+0x1a1] = (total >= 5); if !IsGodModeAlcohol (0x144d9c800): save old current to +0x128, set +0x124 = max(0, current+total), recompute percent/state, broadcast +0xd0, and if total>0 add to +0x19c and call stats trackers.
- If !IsGodModeTP (0x144d9c820): +0x198 = clamp(+0x198 + tpSum, 0, 3) (broadcast +0xf0 if changed).
- 0x144daa870 preview additionally: for BCS_DrinkResultEffect_GiveDeltaAlcohol (class getter 0x144ce4a30) effects, outInt += *(int*)(effect+0x70); if BCS_Drinker (0x144ce7a90) component is found and IsGodModeAlcohol is true, preview returns 0.
- IsGodModeAlcohol 0x144d9c800 and IsGodModeTP 0x144d9c820 are helper predicates whose bodies were not part of this decode (names inferred from call sites; marked hypothesis).

**Pseudocode (from disassembly):**

```text
delta_i = clamp_i32( trunc64( float32( drink_i->Alcohol[0x4c] ) * float32( mult_i or 1.0f ) ), -99, 99 )
for each drink i:
  drink_i->delta0[0x50] = delta_i
  adj_i = effect_add_hook(drink_i, delta_i, active_effects)   // 0x144da9910 (unresolved BP/native hook)
  drink_i->delta1[0x58] = adj_i
  total += adj_i
for each effect in active_effects not BCS_DrinkResultEffect_AddAlcohol:
  total = effect_transform_hook(effect, total)                 // 0x144cf5720 (unresolved)
isGodModeAlcohol ? skip current hydration : {
  prev[0x128] = cur[0x124]
  cur[0x124] = max(0, cur + total)
  recompute percent[0x130], state[0x1a0] (0/1/2 at >0.2f/>0.6f)
  broadcast +0xd0
  if total > 0: totalAdded[0x19c] += total; stats(0x144da9750, 0x144da9580)
}
isGodModeTP ? skip : state198[0x198] = clamp(state198 + sum_i drink_i[0x5c], 0, 3); broadcast +0xf0 if changed
broadcast +0x110(cur,total)
busted = (bustSkip==0 && cur>=max) -> byte[0x120]=1, +0xc0, return false else return true
```

**Data / field facts:**

- `drink_offsets`: `+0x4c` = Alcohol int; `+0x50` = computed base delta int; `+0x58` = computed effect-adjusted delta int; `+0x5c` = int added into DrinkerStatus+0x198 (probably TP)
- `drinker_status_offsets`: `+0x124` = currentAlcohol; `+0x128` = previousAlcohol; `+0x12c` = alcoholMax; `+0x130` = alcoholPercent float; `+0x198` = int state clamped 0..3 (TP-like); `+0x19c` = int total alcohol added; `+0x1a0` = state byte; `+0x1a1` = bool totalDelta>=5; `+0x1a8/+0x1b0` = active effect TArray/count

**Resolved:**

- Per-drink multiplication in float32, truncation toward zero (cvttss2si), clamp [-99,99]
- Preview GiveDeltaAlcohol adds effect+0x70
- Drink hydration order and floor clamp before bust check
- GodMode alcohol/TP bypass flags

**Unresolved / limits:**

- Effect hook 0x144da9910 per-drink delta adjustment (which effect classes and how they change the delta)
- Effect hook 0x144cf5720 total transform
- Fam rule multipliers, Water/ignore flags, rule 0013 reversal and halving (BP effects)
- Identity/semantics of +0x198 state and +0x5c field

**Next probe:** Resolve 0x144da9910 and 0x144cf5720 callees/vtable targets (they are likely BP/native UFunction dispatch or CDO evaluators) and classify DrinkResultEffect subclasses via their UClass static getters; inspect RuleHooks in p04 code against this order.

**Vectors:** 9 cases (`pre_drink_delta`); ids V029..V037.

### U06 — Bust threshold / Last Call trigger point (native core resolved; Last Call BP unresolved)

**Status:** `partial`  
**Question:** Is bust current > max or >= max, and where is it evaluated?  
**Confidence:** high (direct instruction evidence + vectors)

**Native functions:**

| Class | Function | Wrapper / table VA | Impl VA |
|---|---|---|---|
| BCS_DrinkerStatusComponent | CanDrink | `0x144cf6d30` | `0x144cf6d30` |
| BCS_DrinkerStatusComponent | IsBustable | `0x144cf8d00` | `0x144cf8d00` |
| BCS_DrinkerStatusComponent | IsBusted | `0x144cf8d30` | `0x144cf8d30` |
| BCS_DrinkerStatusComponent | GetAlcoholOverflow | `0x144cf7770` | `0x144daa4d0` |
| BCS_DrinkerStatusComponent | GetAlcoholPercent | `0x144cf77a0` | `0x144daa4f0` |
| BCS_DrinkerStatusComponent | WouldBustOnDrink | `0x144cfb360` | `0x144dab4b0` |
| BCS_DrinkerStatusComponent | Drink | `0x144cf70e0` | `0x144da9b50 (via 0x144da9a40)` |
| BCS_DrinkerStatusComponent | Bust | `0x144cf6d10` | `0x144da9860` |

**Evidence:**

- CanDrink 0x144cf6d30: eax=[this+0x12c]; cmp [this+0x124],eax; setl -> current < max.
- IsBustable 0x144cf8d00: eax=[this+0x12c]; cmp [this+0x124],eax; setg -> current > max.
- IsBusted 0x144cf8d30: movzx eax, byte[this+0x120].
- GetAlcoholOverflow 0x144daa4d0: edx=current; edx-=max; eax=0; cmovg eax,edx -> max(0,current-max).
- GetAlcoholPercent 0x144daa4f0: if max<=0 return 0; cvtdq2ps(cur)/cvtdq2ps(max); minss 1.0f.
- WouldBustOnDrink impl 0x144dab4b0: calls preview 0x144daa870(this, drinks, mults, &outDelta, arg5=false); edx=[this+0x124]; eax=outDelta; edx+=eax; cmovs edx,esi(0) (negative sum becomes 0); cmp edx,edi(max); setge al -> (max(0,current+previewDelta) >= max).
- Drink core 0x144da9b50 end: if bustSkip!=0 OR current[+0x124] < max[+0x12c] return true; else byte[+0x120]=1; notify 0x144df4960 looked up on BCS_Drinker_Player (class getter 0x144ceb590); broadcast +0xc0; byte[+0x121]=0; return false.
- Bust 0x144da9860 sets byte[this+0x120]=1 and notifies the subsystem (class getter 0x144ceb590 resolved to BCS_Drinker_Player).
- Note: IsBustable uses strict '>' while WouldBustOnDrink/Drink use '>='; equality current==max already busts on the next drink (WouldBust true, Drink returns false and sets busted).

**Pseudocode (from disassembly):**

```text
CanDrink = current < max
IsBustable = current > max
IsBusted = bustedFlag
WouldBustOnDrink(drinks,mults) = max(0, current + PreviewAlcoholDelta_NoGodModeBypass) >= max
Drink(...):
  ... apply delta (see U05); current = max(0, current + total)
  if bustSkip != 0 or current < max: return true
  bustedFlag = 1; notify_player_drinker(); broadcast +0xc0; return false
```

**Data / field facts:**

- `drinker_status_offsets`: `+0x120` = IsBusted bool (set 1 on bust); `+0x121` = bool cleared at end of Drink; `+0x124` = currentAlcohol int; `+0x12c` = alcoholMax int

**Resolved:**

- CanDrink, IsBustable, IsBusted, WouldBustOnDrink and Drink bust decision (native core)
- Bust equality behavior (>= in WouldBust/Drink, strict > in IsBustable)

**Unresolved / limits:**

- Last Call (rule 0014) trigger point and OverkillOnly effect class (0x144ce6f00) consumers
- IsBustable callers / UI-layer use

**Next probe:** Trace callers of IsBustable/IsBusted and rule 0014 OverkillOnly effect (BCS_DrinkResultEffect_OverkillOnly class getter 0x144ce6f00) in BP/cooked assets.

**Vectors:** 35 cases (`alcohol_percent`, `can_drink`, `drink_apply`, `is_bustable`, `is_busted`, `overflow`, `would_bust`); ids V001..V044.

### U07 — Effective per-rank thresholds; Brain Fog-style +N scope (native math resolved; rule 0009 writer unresolved)

**Status:** `partial`  
**Question:** How are RankRequiredAlcohol / mode / percentage / offsets turned into effective thresholds?  
**Confidence:** high for formulas; medium for the +0x2bc semantics mapping to rule 0009

**Native functions:**

| Class | Function | Wrapper / table VA | Impl VA |
|---|---|---|---|
| BCS_SkillDataFunctionLibrary | GetEffectiveTrickRank | `0x144d1f580` | `0x144dce5f0` |
| BCS_SkillDataFunctionLibrary | GetEffectiveTrickRequiredAlcohol | `0x144d1f650` | `0x144dce860` |
| BCS_SkillDataFunctionLibrary | GetSkillEffects | `0x144d20f90` | `0x144dcfff0 (via 0x144dcec20)` |
| BCS_SkillDataFunctionLibrary | GetSkillRankData | `0x144d21310` | `0x144dcff20 (via 0x144dcec40)` |
| (helper) | FillRankRequiredAlcohol | `None` | `0x144dcfc10` |
| (helper) | IsOffsetOrPercentMode | `None` | `0x144dd0190` |
| (helper) | IsFamSkillItemRankData | `None` | `0x144dce5b0` |
| (helper) | GetRankRequirementOffset | `None` | `0x144dce9d0` |

**Evidence:**

- RankData layout observed: +0x10 UClass* owner class; +0x34 int rank key; +0x84 int RequiredAlcohol; +0x88 bool bRequiredAlcoholIsPercentage; +0x90 ptr array RankRequiredAlcohol; +0x98 int count; +0xa0 mode byte (1 = EBCS_RankRequiredAlcoholMode::OffsetFromAlcoholMax, 0 = Fixed).
- 0x144dcfc10 fills int out[4] given rankData and alcoholMax: count==0 -> v=RequiredAlcohol; if percent and max>0: x=float32(max)*0.02f*float32(v) (0.02f at 0x146a81350); t=float32(-0.5f - x); r=cvtss2si(t)>>1; v=-r; if percent and max<=0: all 0; else all v (Fixed, no negative clamp in this branch).
- count>0: idx = [0, min(count-1,1), min(count-1,2), min(count-1,3)]; if mode==1 (Offset): value = (max>0) ? max(0, arr[idx]+max) : 0; else value = arr[idx]; then negative clamped to 0; out[i] = max(out[i-1], value) (cumulative max; asm cmp edx,r8d; cmovl edx,r8d).
- 0x144dd0190 returns count==0 ? percentFlag : (mode==1). 0x144dce5b0 returns true iff rankData->class == BCS_FamSkillItemDataAsset (class getter 0x144cfc2d0 resolved from embedded UTF-16 name).
- 0x144dce9d0(GetRankRequirementOffset): returns 0 if 0x144dd0190 or 0x144dce5b0 is true; otherwise finds BCS_SoulSubsystem (class getter 0x144cff6e0 resolved to BCS_SoulSubsystem) in world->[0x228]+0x100 and returns *(int*)(soul+0x2bc) (copied through a temp struct fields +0x2b0..+0x2c8 before a 0x141189300 call).
- 0x144dce5f0(GetEffectiveTrickRank): baseRank = 0x144e0b7f0(playerProgressSubsystem, rankData->rankKey), where playerProgress = FindIn(world->[0x228]+0x100, BCS_PlayerProgressSubsystem (0x144cfba40)); if rankData->class == BCS_FamSkillItemDataAsset (0x144cfc2d0) return baseRank.
- Else: subsys=0x144d49b10(world); require [subsys+0xb0] and [subsys+0xb0]->[0x340] drinker status; current=[status+0x124]; fill req[4] with alcoholMax=[status+0x12c]; w=float[subsys+0x47c]; base=int[subsys+0x488]; offset=0x144dce9d0(skill,rankData). k=min(baseRank,3) (clamped >=0); loop k..1: need = base - (cvtss2si(-0.5f - float32(req[k])*float32(w+w)) >> 1); if offset!=0 need=max(0,need+offset); if current>=need return k; return 0.
- 0x144dce860(GetEffectiveTrickRequiredAlcohol): eff=0x144dce5f0; if subsys exists and status exists: fill req with max=status+0x12c, w=[subsys+0x47c], base=[subsys+0x488]; else fill max=0, w=1.0f, base=0; offset=0x144dce9d0; idx=clamp(eff,0,3); res = base - (cvtss2si(-0.5f - float32(req[idx])*float32(w+w)) >> 1); if offset!=0 res=max(0,res+offset); return res.
- Data: DA_SkillItemV2_0001/0007 RankRequiredAlcohol [1,13,25,37] Fixed; 0002/0003/0006/0008/0010 [2,14,26,38] Fixed; 0004/0005 [10,22,34,46] Fixed; 0009 [-4,-3,-2,-1] OffsetFromAlcoholMax; buff 0101-0204 and legacy 0006-0008 lack rank fields; bRequiredAlcoholIsPercentage absent (default false).

**Pseudocode (from disassembly):**

```text
FillRankRequiredAlcohol(rankData, out[4], alcoholMax):
  n = rankData.RankRequiredAlcohol.count
  if n == 0:
    v = rankData.RequiredAlcohol
    if rankData.bRequiredAlcoholIsPercentage:
      v = (alcoholMax > 0) ? -((cvtss2si_rne(-0.5f - (float32(alcoholMax)*0.02f)*float32(v)) >> 1)) : 0
    return [v,v,v,v]
  prev = 0
  for i in 0..3:
    idx = min(n-1, i)
    v = rankData.RankRequiredAlcohol[idx]
    if rankData.Mode == OffsetFromAlcoholMax:
      v = (alcoholMax > 0) ? (v + alcoholMax) : 0
    v = max(v, 0)
    if i > 0: v = max(v, prev)
    out[i] = v; prev = v

need(base, w, reqValue, offset) = base - ((cvtss2si_rne(-0.5f - float32(reqValue)*float32(w+w))) >> 1) + (offset!=0 ? offset : 0), clamped >=0 when offset!=0

GetEffectiveTrickRank(skill, rankData):
  baseRank = PlayerProgress.RankOf(rankData.rankKey)
  if rankData.ownerClass == BCS_FamSkillItemDataAsset: return baseRank
  subsys = world.MainGameSubsystem; req = Fill(rankData, status.maxAlcohol)
  w = subsys.f_47c; base = subsys.i_488; offset = GetRankRequirementOffset(skill, rankData)
  for k in min(baseRank,3)..1: if status.current >= need(base,w,req[k],offset) return k
  return 0

GetEffectiveTrickRequiredAlcohol(skill, rankData):
  eff = GetEffectiveTrickRank(skill, rankData)
  req = Fill(rankData, status ? status.maxAlcohol : 0); w/base from subsys or 1.0/0
  return need(base,w,req[clamp(eff,0,3)], offset(skill,rankData))

GetRankRequirementOffset(skill, rankData):
  if IsOffsetOrPercentMode(rankData) or IsFamSkillItemRankData(rankData): return 0
  return SoulSubsystem.i_2bc
```

**Data / field facts:**

- `skill_items.json`: RankRequiredAlcohol; RankRequiredAlcoholMode; RequiredAlcohol; bRequiredAlcoholIsPercentage (absent = false); SkillDataMap
- `rankdata_offsets`: `+0x10` = UClass*; `+0x34` = rank key int; `+0x84` = RequiredAlcohol int; `+0x88` = bRequiredAlcoholIsPercentage; `+0x90` = RankRequiredAlcohol array ptr; `+0x98` = RankRequiredAlcohol count; `+0xa0` = RankRequiredAlcoholMode (1=OffsetFromAlcoholMax)
- `main_game_subsystem_offsets`: `+0x47c` = float rank scaling w; `+0x488` = int base; `+0xb0` = registered actor/component ptr whose +0x340 is player DrinkerStatusComponent
- `soul_subsystem_offsets`: `+0x2bc` = int additive requirement offset applied to active-skill Fixed-mode rank data (Brain Fog-style +20, rule 0009 hypothesis)

**Resolved:**

- Exact Fixed/Offset/Percent table fill semantics
- Exact effective-rank loop and effective-required formula
- Offset applies only to Fixed active-skill rank data (not FamSkillItemDataAsset, not Offset mode, not percent mode)

**Unresolved / limits:**

- Which rule/ability writes BCS_SoulSubsystem+0x2bc (rule 0009 Brain Fog +20 is a strong hypothesis from g01 data, not observed in disassembly)
- PlayerProgress rank lookup 0x144e0b7f0 internals
- Meaning of [subsys+0x47c]/[0x488] sources (set by other subsystem functions)

**Next probe:** Find writers of SoulSubsystem+0x2bc (disassemble BCS_SoulSubsystem table 0x147921240) and callers of SetRankRequirementOffset; inspect rule 0009's BP effect to confirm +20. Verify [subsys+0x47c]/[0x488] setters in MainGameSubsystem.

**Vectors:** 31 cases (`effective_rank`, `effective_required`, `rank_table`); ids V068..V098.

### U08 — Draw decay formula, pool weighting, Doping glass counter scope

**Status:** `blocker`  
**Question:** How does draw weight decay per copy in hand (base/exponent/rounding) and what counter does Doping use?  
**Confidence:** blocker

**Native functions:**

| Class | Function | Wrapper / table VA | Impl VA |
|---|---|---|---|
| BCS_MainGameSubsystem | SetDrinkDrawModifier | `0x144d285a0` | `None` |
| BCS_MainGameSubsystem | ClearDrinkDrawModifier | `0x144d1d4b0` | `None` |
| BCS_MainGameSubsystem | SelectRandomFamSkillItem | `0x144d279a0` | `0x144df6c00` |

**Evidence:**

- No native draw-decay weight formula located in the decoded p39 functions; Doping (BP_SkillEffect_AddDrawCardByAlcoh_C) and draw weighting live outside the native functions inspected (likely cooked Blueprint bytecode).
- MainGameSubsystem retains SetDrinkDrawModifier/ClearDrinkDrawModifier wrappers (0x144d285a0/0x144d1d4b0) but their impls were not decoded for this task.

**Data / field facts:**

- `main_game_rule.json`: CardDraw settings (not yet mapped)
- `skill_items.json`: 0007 Doping: RankRequiredAlcohol [1,13,25,37]; localized text says draw a Demon's Liver Lv.N per glass drunk this turn

**Resolved:**

- (none)

**Unresolved / limits:**

- Draw decay base/exponent/rounding
- Per-turn vs per-round counter scope
- Pool weighting and strong/weak slots

**Next probe:** Disassemble impls behind SetDrinkDrawModifier/ClearDrinkDrawModifier via tails.py; extract cooked Blueprint bytecode for BP_SkillEffect_AddDrawCardByAlcoh_C and the draw-card selection function; look for FName 'SetDrinkDrawModifier' callers.

**Vectors:** none (see status/next probe).

### U09 — Hard-mode combo weight semantics and uniform baseline

**Status:** `partial`  
**Question:** How are FamSkillComboWeightMultipliers applied during selection?  
**Confidence:** low/partial

**Native functions:**

| Class | Function | Wrapper / table VA | Impl VA |
|---|---|---|---|
| BCS_MainGameSubsystem | SelectRandomFamSkillItem | `0x144d279a0` | `0x144df6c00` |
| BCS_MainGameSubsystem | GetSuggestedFamSkillPartner | `0x144d21940` | `0x144df1ac0` |

**Evidence:**

- Data: MainGameRule.HardModifiers.FamSkillComboWeightMultipliers = [{SkillItem: DA_FamSkillItem_0006, Multiplier: 2.0}] and FamSkillsIgnoringFamAlcoholCondition=[DA_FamSkillItem_0006]; FamAlcoholMaxMultiplier=1.5 (analysis/gameplay/extracted/data/main_game_rule.json).
- SelectRandomFamSkillItem impl 0x144df6c00 uses a cache at [subsys+0x698..0x6b4] keyed by [subsys+0x37c] (epoch), returns cached item/partner/flag when cache valid; the remainder (0x144df6c88 onward) selects via a helper decoded at 0x144df6270 (not fully analysed) and writes the cache fields.
- GetSuggestedFamSkillPartner impl 0x144df1ac0 not yet decoded; its role in the combo-weight lookup is unproven.

**Pseudocode (from disassembly):**

```text
SelectRandomFamSkillItem(subsys):
  if byte[subsys+0x6b0] != 0 and [subsys+0x6b4] == [subsys+0x37c] and [subsys+0x698] != 0:
    result = {item:[+0x698], partner:[+0x6a0], flag:[+0x6a8], ?:[+0x6ac]}
    invalidate cache ([+0x6a0]=0, [+0x6a8]=0, [+0x6ac]=-1, [+0x6b0]=0, [+0x698]=0, [+0x6b4]=-1)
  else: ... selection not yet transcribed (calls 0x144df6270)
```

**Data / field facts:**

- `main_game_rule.json`: HardModifiers.FamSkillComboWeightMultipliers; HardModifiers.FamSkillsIgnoringFamAlcoholCondition; HardModifiers.FamAlcoholMaxMultiplier

**Resolved:**

- Hard modifier data values
- Selection result cache layout and invalidation

**Unresolved / limits:**

- Combo weight formula (multiply/replace/normalize)
- Uniform baseline and RNG call
- How GetSuggestedFamSkillPartner interacts with weights

**Next probe:** Finish transcribing 0x144df6c00 (lines after 0x144df6c88) and 0x144df6270; decode GetSuggestedFamSkillPartner 0x144df1ac0; identify where HardModifiers are read in MainGameSubsystem (start/reset functions).

**Vectors:** none (see status/next probe).

### U10 — Astaquila base ABV snapshot timing vs Fam intox (rule 0006 / drink 0120)

**Status:** `blocker`  
**Question:** When bAlcoholFollowsBartender drink 0120 samples Fam intoxication and how halving/multipliers interact  
**Confidence:** blocker

**Evidence:**

- DA_Drink_0120 has Alcohol=1, TP=3, bIsSpecial=true, bAlcoholFollowsBartender=true, bDrawOnlyByTransform=true (drinks.json); Fam rule 0006 requires unlocked drink 0120 and RequiredFamAlcoholPercent=50.
- No native function in the p39 decode reads bAlcoholFollowsBartender or replaces alcohol with Fam current alcohol; the only native consumer of the Fam DrinkerStatus found is IsFamOverkill 0x144df26b0 (overflow) and the Fam gauge/apply paths.

**Data / field facts:**

- `drinks.json`: bAlcoholFollowsBartender; Alcohol; bIsSpecial
- `fam_skills.json`: rule 0006 RequiredUnlockedDrinks 0120, RequiredFamAlcoholPercent=50

**Resolved:**

- (none)

**Unresolved / limits:**

- Sampling site/timing of Fam intoxication
- Interaction with Fam intox halving and per-glass multipliers

**Next probe:** Find FName xrefs for bAlcoholFollowsBartender / property offset in BCS_DrinkDataAsset; disassemble GA_FamSkillEffect_Astakila_C cooked bytecode and MainGameSubsystem ApplyFamSkill chain 0x144deb9f0->0x144dcefc0.

**Vectors:** none (see status/next probe).

### U11 — Femme's Blessing predicate tie/zero handling and trigger flow

**Status:** `resolved`  
**Question:** What comparator decides the rule trigger and on which values?  
**Confidence:** high (full body decoded + vectors)

**Native functions:**

| Class | Function | Wrapper / table VA | Impl VA |
|---|---|---|---|
| BCS_FamSkillAbility_PlayerMaxDownUnlessStronger | OnFamAlcoholUpdatedByDrink | `0x144cf92b0` | `0x144dd55f0 (mode=0 via 0x144dd5090)` |
| BCS_FamSkillAbility_PlayerMaxDownUnlessStronger | OnPlayerAlcoholUpdatedByDrink | `0x144cf96d0` | `0x144dd55f0 (mode=1 via 0x144dd50a0)` |
| (helper) | AddMaxDownAndSetPlayerMax | `None` | `0x144deb260` |

**Evidence:**

- 0x144dd5090: xor edx,edx; jmp 0x144dd55f0 (mode 0 = OnFamAlcoholUpdatedByDrink). 0x144dd50a0: mov dl,1; jmp 0x144dd55f0 (mode 1 = OnPlayerAlcoholUpdatedByDrink).
- 0x144dd55f0: world = getWorld(this); subsys = 0x144d49b10(world); outer = 0x141504aa0(this+0x4ec); requires subsys, outer, and class checks (skip if class flags at [class+0x?] & 0x10200000); requires 0x141505fd0(this+0x4f4) true.
- Epoch/reset: epoch=[subsys+0x37c]; if [this+0x4fc]!=epoch: [this+0x4fc]=epoch; [this+0x500]=0; [this+0x504]=0; byte[+0x508]=0; byte[+0x509]=0; byte[+0x50a]=0. If byte[this+0x50a]!=0 return (latch: once per epoch).
- Accumulate: mode==1 (player) -> [this+0x500]=sat_add32([0x500], amount) (clamp INT32_MIN..INT32_MAX), byte[+0x508]=1; mode==0 (fam) -> [this+0x504]=sat_add32([0x504], amount), byte[+0x509]=1.
- Both flags required (byte[+0x508]!=0 and byte[+0x509]!=0). Then byte[+0x50a]=1; eax=[0x504]; cmp [0x500],eax; jg return => trigger only if playerAcc <= famAcc (tie triggers; zero-zero triggers).
- Trigger: 0x144deb260(subsys, [this+0x4e8]) (max-down helper, see U20). Then if mode==0 (OnFamAlcoholUpdatedByDrink) and outer status exists: byte[outer+0x120]==0 and [outer+0x124]>=[outer+0x12c] -> Bust 0x144da9860(outer).

**Pseudocode (from disassembly):**

```text
OnFamAlcoholUpdatedByDrink(amount)  = Handle(mode=0, amount)
OnPlayerAlcoholUpdatedByDrink(amount) = Handle(mode=1, amount)

Handle(mode, amount):
  if !world || !subsys || !outer || !activePredicate(this+0x4f4): return
  if this.epoch[0x4fc] != subsys.epoch[0x37c]: reset accPlayer[0x500]=0, accFam[0x504]=0, hasPlayer[0x508]=0, hasFam[0x509]=0, fired[0x50a]=0
  if this.fired[0x50a]: return
  if mode==1: accPlayer = sat_add32(accPlayer, amount); hasPlayer=1
  else:       accFam    = sat_add32(accFam, amount);    hasFam=1
  if !hasPlayer || !hasFam: return
  this.fired[0x50a] = 1
  if accPlayer > accFam: return
  MaxDown(subsys, this.amount[0x4e8])
  if mode==0 && outer && !outer.busted && outer.current >= outer.max:
    Bust(outer)
```

**Data / field facts:**

- `main_game_subsystem_offsets`: `+0x37c` = int epoch/counter used for per-epoch caches (cost caches, Fam skill suggestion cache, this ability reset)
- `ability_offsets`: `+0x4e8` = int amount passed to max-down helper; `+0x4ec` = weak object ptr to outer status (via 0x141504aa0); `+0x4f4` = object/weak ptr tested by 0x141505fd0; `+0x4fc` = cached epoch; `+0x500` = player accumulated amount; `+0x504` = fam accumulated amount; `+0x508` = hasPlayer; `+0x509` = hasFam; `+0x50a` = fired latch

**Resolved:**

- Comparator: playerAcc <= famAcc triggers (tie inclusive)
- Accumulators, saturating int32 add, once-per-epoch latch
- Bust check only on OnFamAlcoholUpdatedByDrink path; current>=max and not already busted

**Unresolved / limits:**

- Identity of [subsys+0x37c] (epoch counter; named currentCoin in earlier cost analysis but semantics unproven)
- Predicate 0x141505fd0 and class flag check purpose
- What calls these hooks and with which amount values (BP ability activation)

**Next probe:** Resolve the outer object (+0x4ec) class and the 0x141505fd0 predicate (likely IsValid/IsActive); compare against rule 0017 asset params; confirm +0x37c writers.

**Vectors:** 13 cases (`femme_bust`, `femme_trigger`); ids V140..V152.

### U12 — Fam gauge steps/carry/reset, Fam skill selection and drink blessing

**Status:** `partial`  
**Question:** How is the Fam rule gauge updated/carried/reset and how do Fam blessing/apply functions work?  
**Confidence:** high for decoded gauge/blessing/cost-rounding; partial for overall rule chain

**Native functions:**

| Class | Function | Wrapper / table VA | Impl VA |
|---|---|---|---|
| BCS_MainGameSubsystem | AddFamRuleGauge | `0x144d1b7f0` | `0x144deb110` |
| (helper) | SetFamRuleGaugeClamped | `None` | `0x144df71f0` |
| BCS_MainGameSubsystem | GetFamRuleGauge | `0x144d1f770` | `0x144df1650` |
| BCS_MainGameSubsystem | GetFamRuleGaugeMax | `0x144d1f7a0` | `0x144df1660` |
| BCS_MainGameSubsystem | IsFamRuleGaugeFull | `0x144d239a0` | `None` |
| BCS_MainGameSubsystem | ResetFamRuleGauge | `0x144d273a0` | `0x144e106f0` |
| BCS_MainGameSubsystem | ApplyFamSkill | `0x144d1bf50` | `0x144deb9c0` |
| BCS_MainGameSubsystem | ApplyFamSkillCombo | `0x144d1bfe0` | `0x144deb9f0` |
| BCS_MainGameSubsystem | GetDrinkBlessingCount | `0x144d1f240` | `0x144df1060` |
| BCS_MainGameSubsystem | GetBlessedAlcohol | `0x144d1e5a0` | `0x144df0bb0` |
| BCS_MainGameSubsystem | SetFamDrinkBlessing | `0x144d286e0` | `0x144df71b0` |
| BCS_DrinkDataAsset | GetBlessingMultiplier | `0x144cf78f0` | `0x144cf78f0` |
| (helper) | RoundScaledCost | `None` | `0x144decd20` |

**Evidence:**

- AddFamRuleGauge 0x144deb110: if delta<=0 return; maxGauge = [subsys+0x2d0] ? max(*(int*)(item+0x1f8),1) : 3; total = gauge[+0x630] + overflow[+0x634] + delta; overflow' = min(max(total-maxGauge,0), 0x7fffffff); newGauge = min(total,maxGauge); 0x144df71f0(subsys,newGauge,maxGauge) clamps new 0..max, writes [+0x630], broadcasts delegate at +0x98 when changed.
- ApplyFamSkill 0x144deb9c0: if item && item==[subsys+0x680] -> r8=[+0x688], tailcall 0x144deb9f0; else return 0.
- 0x144deb9f0: resets [+0x6b0]=0,[+0x698]=0,[+0x6a0]=0,[+0x6a8]=0,[+0x6ac]=-1,[+0x6b4]=-1; if itemA null return; partner = (itemB != itemA) ? itemB : 0; calls 0x144dedb30 (clears +0x2b0 and frees +0x2b8 array); [+0x2b0]=itemA; appends itemA (+partner) to array +0x2b8; calls 0x144dcef70(itemA, rdx, 1) and partner likewise under refcount guard 0x144dd0a40/0x144dd0a60.
- 0x144dcef70: r9d = 0x144dce5f0(item, rankData); tailcall 0x144dcefc0(item, rankData, r8b=1, r9d) (skill effect activation at effective rank; 0x144dcefc0 body not decoded).
- GetDrinkBlessingCount 0x144df1060: TMap<int,int> at +0x178 (entry 16 bytes {key int, value int, next int}; buckets array ptr [+0x1b8] or inline +0x1b0, bucket count [+0x1c0], size [+0x180], version [+0x1ac]); returns value for key=DrinkID else 0.
- GetBlessedAlcohol 0x144df0bb0: if !drink return 0; count=GetDrinkBlessingCount(subsys,[drink+0x34]); base=[drink+0x4c]; shift=clamp(min(count,16) - [drink+0xac], 0, 16); loop shift times add eax,eax (32-bit) -> base << shift.
- GetBlessingMultiplier 0x144cf78f0: 1 << clamp(*(int*)(drink+0xac),0,16).
- 0x144decd20(value, a, b): validate a,b (call 0x1468f2910; if non-finite or <0 replace with 1.0f from 0x146926338 low dword 0x3f800000); compute double a*value*b; roundpd xmm3,xmm2,1 (nearest-even); min with 2147483647.0 (0x41dfffffffc00000); max 0; cvttsd2si -> int. Used by GetCoinChangeFamRuleCost 0x144df0c30 and GetFamRuleChangeCost 0x144df1400.
- GetCoinChangeFamRuleCost 0x144df0c30: base=0x144df0f90(subsys); currentCoin=[+0x37c]; cache at +0x66c/+0x670; discount=max(0, 0x144e2da80(0x144df1a10(subsys))); cost = 0x144decd20((double)max(max(diff,0)-discount,0) * (double)max(base,0), [+0x39c], [[+0x17e0]->+0x34]). Helpers 0x144df0f90, 0x144df1a10, 0x144e2da80 not yet decoded.
- GetFamRuleChangeCost 0x144df1400: epoch cache reset at [+0x674]!=[+0x37c]; pending pair at +0x680/+0x688; round data 0x144df17e0->0x144e0add0->0x144e0aec0; cost via 0x144df0940 or 0x144df0840 then 0x144decd20 with [+0x39c] and [round+0x38]. Helpers not decoded.
- Rule 0001 doubles gauge per g01 data; the gauge update call sites with per-rule multipliers are not yet located in native code.

**Pseudocode (from disassembly):**

```text
GaugeMax = [subsys+0x2d0] ? max(item->[0x1f8], 1) : 3
AddFamRuleGauge(delta):
  if delta <= 0: return
  total = gauge[0x630] + overflow[0x634] + delta
  overflow[0x634] = min(max(total - maxGauge, 0), 0x7fffffff)
  gauge[0x630] = clamp(min(total, maxGauge), 0, maxGauge)   // broadcast +0x98 on change

ApplyFamSkillCombo(itemA, itemB):
  clear suggestion cache; if !itemA return
  partner = (itemB != itemA) ? itemB : null
  clear active Fam item (+0x2b0) and array (+0x2b8); active = itemA; array = [itemA, partner?]
  activate(itemA, rankData, 1) ; if partner activate(partner, rankData, 1)

BlessingMultiplier(drink) = 1 << clamp(drink.AppliedBlessingCount[0xac], 0, 16)
BlessedAlcohol(drink) = drink.Alcohol[0x4c] << clamp(min(BlessingCount(drink.DrinkID), 16) - drink.AppliedBlessingCount[0xac], 0, 16)

RoundScaledCost(v, a, b):
  a = (isfinite(a) && a>=0) ? a : 1.0; b = (isfinite(b) && b>=0) ? b : 1.0
  return clamp(rne((double)a * (double)v * (double)b), 0, 2147483647)
```

**Data / field facts:**

- `main_game_subsystem_offsets`: `+0x178` = TMap<int,int> drink blessing counts by DrinkID; `+0x2d0` = current Fam rule/override item ptr (reads +0x1f8 gauge max, +0xec overkill threshold); `+0x630` = Fam rule gauge int; `+0x634` = gauge overflow/carry int; `+0x644` = cumulative max-down int; `+0x680` = current FamSkillItem ptr; `+0x688` = selected partner item ptr; `+0x698..+0x6b4` = suggestion cache; `+0x178..+0x1c0` = blessing TMap internals
- `drink_offsets`: `+0xac` = AppliedBlessingCount int

**Resolved:**

- Gauge clamp/carry formula and gauge max source
- Combo partner rule and effect activation dispatch entry
- Blessing multiplier and blessed alcohol shift formulas
- Cost rounding helper semantics

**Unresolved / limits:**

- Per-glass gauge step call sites and rule 0001 doubling (caller not located)
- ResetFamRuleGauge 0x144e106f0 body
- Effect activation 0x144dcefc0 body
- GetCoinChangeFamRuleCost/GetFamRuleChangeCost helper identities (0x144df0f90, 0x144df17e0->PlayerProgress lookup, 0x144df1a10, 0x144e2da80, 0x144df0840, 0x144df0940, round data fields)

**Next probe:** Find callers of AddFamRuleGauge (xrefs to wrapper 0x144d1b7f0 or impl 0x144deb110) to see per-glass multiplication and rule 0001; decode 0x144dcefc0, 0x144e106f0, and the cost helpers listed above.

**Vectors:** 45 cases (`blessed_alcohol`, `blessing_multiplier`, `fam_combo_partner`, `gauge_add`, `gauge_max`, `scale_round`); ids V053..V139.

### U13 — Intoxication floor clamp timing relative to bust checks

**Status:** `resolved`  
**Question:** Is current alcohol clamped to >=0 before bust evaluation?  
**Confidence:** high

**Native functions:**

| Class | Function | Wrapper / table VA | Impl VA |
|---|---|---|---|
| (helper) | SetCurrentAlcoholInternal | `None` | `0x144dab010` |
| (helper) | SetAlcoholMaxInternal | `None` | `0x144daafa0` |
| BCS_DrinkerStatusComponent | AddCurrentAlcohol | `0x144cf6960` | `0x144da9700` |
| BCS_DrinkerStatusComponent | SetCurrentAlcohol | `0x144cfa750` | `0x144cfa805 -> 0x144dab010` |
| BCS_DrinkerStatusComponent | AddAlcoholMax | `0x144cf66d0` | `0x144da94e0` |
| BCS_DrinkerStatusComponent | SetAlcoholMax | `0x144cfa570` | `0x144cfa5de -> 0x144daafa0` |
| BCS_DrinkerStatusComponent | Drink | `0x144cf70e0` | `0x144da9b50 (via 0x144da9a40)` |

**Evidence:**

- AddCurrentAlcohol 0x144da9700: if delta>0, [+0x19c]+=delta and calls stats 0x144da9750/0x144da9580; then 0x144dab010(this,new,r8b=1).
- 0x144dab010: saves old current to [+0x128], clamps new >=0, writes [+0x124], recomputes percent [+0x130] and state byte [+0x1a0] (state: pct>0.6f -> 2, pct>0.2f -> 1, else 0; constants 0x3f19999a and 0x3e4ccccd), broadcasts delegate +0xd0.
- 0x144daafa0: clamps max >=0, writes [+0x12c], recomputes percent/state, broadcasts +0xe0. AddAlcoholMax 0x144da94e0 calls 0x144daafa0(this, currentMax+delta); SetAlcoholMax 0x144cfa570->0x144cfa5de->0x144daafa0.
- Drink core 0x144da9b50 hydrates +0x124 = max(0, current + total) and recomputes percent/state BEFORE the final bust check that compares updated +0x124 against +0x12c.
- Preview GiveDeltaAlcohol hook 0x144daa870 mirrors this: deltas computed first, effects transformed, then outInt += [effect+0x70], then GodMode check; WouldBustOnDrink 0x144dab4b0 additionally clamps (current+delta) to >=0 before comparing >= max.

**Pseudocode (from disassembly):**

```text
SetCurrentAlcoholInternal(new):
  prev[0x128] = cur[0x124]
  cur[0x124] = max(0, new)
  pct[0x130] = (max[0x12c] > 0) ? min((float)cur/(float)max, 1.0f) : 0.0f
  state[0x1a0] = pct > 0.6f ? 2 : (pct > 0.2f ? 1 : 0)
  broadcast +0xd0

SetAlcoholMaxInternal(newMax):
  max[0x12c] = max(0, newMax); recompute pct/state; broadcast +0xe0

Drink: cur = max(0, cur+total) then bust check (cur >= max) -- see U06.
```

**Data / field facts:**

- `drinker_status_offsets`: `+0x124` = current; `+0x128` = previous; `+0x12c` = max; `+0x130` = percent float; `+0x1a0` = state byte (0/1/2)

**Resolved:**

- Clamp floor timing (before bust check) and max floor clamp
- Percent and state recomputation thresholds

**Unresolved / limits:**

- Nothing material for the floor-clamp question; stats helpers 0x144da9750/0x144da9580 not decoded

**Next probe:** Not required for this unit; decode stats helpers if analytics names needed.

**Vectors:** 8 cases (`hydrate_current`, `preview_give_delta_add`); ids V045..V052.

### U14 — Deck sampling with/without replacement, weights, slot ordering

**Status:** `partial`  
**Question:** How does SetupDrinkDeck sample drinks from deck options and in what order?  
**Confidence:** partial

**Native functions:**

| Class | Function | Wrapper / table VA | Impl VA |
|---|---|---|---|
| BCS_MainGameSubsystem | SetupDrinkDeck | `0x144d29d40` | `0x144df7710` |
| (helper) | GetCandidateDrinkFromPool | `None` | `0x144def8c0` |
| (helper) | BuildDeckOptionPool | `None` | `0x144dee180` |
| BCS_MainGameSubsystem | MakeDuplicatedDrinkDataAsset | `0x144d24410` | `0x144df2a60` |
| BCS_MainGameSubsystem | SortDrinkDeck | `0x144d2a490` | `0x144df81f0` |
| BCS_MainGameSubsystem | TakeDrinkFromDeck | `0x144d2a7d0` | `0x144df8bf0` |

**Evidence:**

- Wrapper 0x144d29d40 increments rdx+0x20 and jumps to impl 0x144df7710.
- 0x144df7710 begins by clearing TArray<DrinkDataAsset*> at [subsys+0xc8] (count [+0xd0]); checks [subsys+0x10c] vs [subsys+0xe0]; builds entries by calling 0x144def8c0(subsys, bool) then 0x144df2a60 (MakeDuplicatedDrinkDataAsset) and 0x144deb320 (append), multiple times with different flags; includes a random branch that calls an RNG function via pointer 0x1468f2e28 (rax & 0x7fff, float mul by constant at 0x146952cb8 ~ 2/32768, compare to 1); ends with 0x144dea0f0, 0x144d04540 and CalcDrinkDeckBonus via wrapper tail 0x144d1ca18.
- 0x144def8c0 invokes 0x144dee180 (large pool builder with a TMap/TArray, initial constant 0x42c80000 = 100.0f at temp+0x50) and processes its output with random rolls choosing drinks.
- Full weighting formula, replacement behavior and whether strong slots precede weak slots are not yet transcribed.

**Pseudocode (from disassembly):**

```text
SetupDrinkDeck(subsys):
  deck[0xc8].clear()
  if subsys[0x10c] != subsys[0xe0]:
    ... multiple DrawDrinkOption(bool) calls:
        candidate = GetCandidateDrinkFromPool(subsys, bool)   // 0x144def8c0
        if candidate: dup = MakeDuplicatedDrinkDataAsset(subsys, candidate); 0x144deb320(subsys, dup); append to deck
    ... 0x144dea0f0, 0x144d04540
  CalcDrinkDeckBonus(...)
```

**Data / field facts:**

- `main_game_rule.json`: DrinkDeckPatterns (strong/weak counts, weights); InitialUnlockedDrinks
- `deck_templates.json`: Rate; StrongDrinkCount; WeakDrinkCount
- `main_game_subsystem_offsets`: `+0xc8` = deck TArray<DrinkDataAsset*>; `+0xd0` = deck count; `+0xe0` = pattern/count cache

**Resolved:**

- Deck array location and clearing
- Duplication helper is used per selected candidate
- Random branch exists in SetupDrinkDeck

**Unresolved / limits:**

- Exact sampling weights, with/without replacement
- Slot ordering (strong vs weak)
- Template vs pattern selection

**Next probe:** Transcribe 0x144def8c0 and 0x144dee180 (pool/weight fields), 0x144dea0f0/0x144d04540 and InitDrinkDeckOption 0x144df1ff0; compare candidate order against strong/weak counts.

**Vectors:** none (see status/next probe).

### U15 — Pukey Kiss 0009 ClearCards raw vs forced Checks

**Status:** `partial`  
**Question:** Does BP_SkillEffect_ClearCards_C clear/spawn Checks, and how does the rank payload map?  
**Confidence:** partial (rank math high; payload unresolved)

**Native functions:**

| Class | Function | Wrapper / table VA | Impl VA |
|---|---|---|---|
| BCS_SkillDataFunctionLibrary | GetEffectiveTrickRank/GetEffectiveTrickRequiredAlcohol | `0x144d1f580/0x144d1f650` | `0x144dce5f0/0x144dce860` |
| BCS_SkillDataFunctionLibrary | GetSkillEffects/GetSkillRankData | `0x144d20f90/0x144d21310` | `0x144dcfff0/0x144dcff20` |

**Evidence:**

- Rank math resolved (see U07): 0009 RankRequiredAlcohol [-4,-3,-2,-1] with mode OffsetFromAlcoholMax -> thresholds [max-4,max-3,max-2,max-1] clamped >=0 (at max=14: [10,11,12,13]).
- Localized text (DA_LocalizeTextData_Trick SYS_00TRK_09_01..04) states hand will hold only 0/1/2/3 Checks for ranks 1..4.
- Cooked asset analysis/gameplay/extracted/data/skill_items.json DA_SkillItemV2_0009: RankDataMap 0..3 reference BP_SkillEffect_GiveDeltaAlcohol_C and BP_SkillEffect_ClearCards_C objects; all four effect subobjects have empty serialized properties '{}' (payload lives in Blueprint CDO/bytecode, not in the export table), so the raw scalar controlling Check count is not visible from the data dump.
- GetSkillEffects 0x144dcfff0 and GetSkillRankData 0x144dcff20 are small accessors into the rank data; bodies not fully transcribed for scalar extraction.

**Data / field facts:**

- `skill_items.json`: SkillItemID 9; RankRequiredAlcohol [-4,-3,-2,-1]; RankRequiredAlcoholMode OffsetFromAlcoholMax; bForceMoveToSelectGlass true; RankDataMap[0..3].SkillEffects -> BP_SkillEffect_GiveDeltaAlcohol_C + BP_SkillEffect_ClearCards_C

**Resolved:**

- Rank thresholds for 0009 from native formula
- Localized outcome counts 0/1/2/3
- Effect class set referenced per rank

**Unresolved / limits:**

- Raw ClearCards payload scalar (1/1/2/3 vs 0/1/2/3) and whether the Check card is spawned/cleared by the effect

**Next probe:** Decode the cooked Blueprint CDO/bytecode for BP_SkillEffect_ClearCards_C (export index in DA_SkillItemV2_0009 objects) using the IOSTORE/cooked asset tools, and compare its rank-indexed parameters across ranks 0..3.

**Vectors:** none (see status/next probe).

### U16 — Search mode 4/5, SelfDestruct 0003 x3, disabled rules 0005/0016

**Status:** `blocker`  
**Question:** Are rules 0005/0016 dormant and where are search-mode/self-destruct effects implemented?  
**Confidence:** blocker

**Evidence:**

- Data: fam_skills.json has bIsEnabled=false for rules 0005, 0010, 0016; MainGameRule exposes search/self-destruct settings per g01 extraction (rules catalog in src/gameplay/bar_rules_data.inc).
- No native function among the decoded p39 set references these rule scalars; no BCS_SearchModeSubsystem class table was found in the function index (search mode is BP-driven).

**Data / field facts:**

- `fam_skills.json`: bIsEnabled=false rules 0005/0010/0016; RequiredUnlockedSpecialDrinkCount rule 0005/0007

**Resolved:**

- Disabled flags in cooked data

**Unresolved / limits:**

- Runtime behavior if enabled in another patch; search mode 4/5 and rule 0003 payloads

**Next probe:** Search cooked BP assets and exe FNames for 'SearchMode', 'SelfDestruct', 'TrickCancel'; enumerate classes in classes.json under ability/main_game to find BP graphs; inspect rule 0003 effect objects the same way as U15.

**Vectors:** none (see status/next probe).

### U17 — Buff card tick timing and expiration

**Status:** `partial`  
**Question:** When do buff card remain-turn counters decrement/expire relative to turn end and rule change?  
**Confidence:** partial

**Native functions:**

| Class | Function | Wrapper / table VA | Impl VA |
|---|---|---|---|
| BCS_DrinkerSkillComponent | AddBuffSkill | `0x144cf6760` | `None` |
| BCS_DrinkerSkillComponent | AddActiveSkill | `0x144cf64d0` | `None` |
| BCS_DrinkerSkillComponent | ActivateSkillItem | `0x144cf6440` | `0x144da8760` |
| BCS_DrinkerSkillComponent | Reset | `0x144cf9f40` | `None` |

**Evidence:**

- BCS_DrinkerSkillComponent table 0x1478c0540 contains ActivateSkillItem 0x144cf6440 (impl 0x144da8760), AddActiveSkill 0x144cf64d0, AddBuffSkill 0x144cf6760, Reset 0x144cf9f40; only ActivateSkillItem impl was mapped.
- Extracted skill_items.json: buff cards 0101-0204 and legacy 0006-0008 have no RankRequiredAlcohol fields; duration/remain-turn parameters are not present in the extracted property dump (Blueprint CDO).
- No tick loop or turn-boundary hook was located in decoded functions.

**Data / field facts:**

- `skill_items.json`: buff skill items 0101-0204

**Resolved:**

- Component and function table entries for adding/activating buff skills

**Unresolved / limits:**

- Tick timing, expiry semantics, rule-change interaction

**Next probe:** Use tails.py on AddBuffSkill/AddActiveSkill/Reset wrappers to find impls and disassemble; find turn-end callers (MainGameSubsystem ResetCurrentTurn 0x144d27360, Reset 0x144d272c0, End 0x144d1da30) and inspect buff expiry logic in cooked BP.

**Vectors:** none (see status/next probe).

### U18 — Deck templates vs main-rule drill patterns runtime link

**Status:** `partial`  
**Question:** When do DA_DeckTemplate00..03 replace weighted DrinkDeckPatterns?  
**Confidence:** partial

**Native functions:**

| Class | Function | Wrapper / table VA | Impl VA |
|---|---|---|---|
| BCS_MainGameSubsystem | InitDrinkDeckTemplates | `0x144d23480` | `0x144df22f0` |
| BCS_MainGameSubsystem | SetupDrinkDeck | `0x144d29d40` | `0x144df7710` |
| BCS_MainGameSubsystem | InitDrinkDeckOption | `0x144d23370` | `0x144df1ff0` |

**Evidence:**

- Extracted deck_templates.json: DA_DeckTemplate00 class BCS_DrinkDeckTemplateDataAsset with Rate=60, StrongDrinkCount=3, WeakDrinkCount=3 (other templates 01..03 present in same file).
- InitDrinkDeckTemplates 0x144d23480 -> impl 0x144df22f0 mapped via tails.py but body not yet transcribed; SetupDrinkDeck 0x144df7710 reads [subsys+0x10c] vs [subsys+0xe0] and delegates pool building; no direct template read observed in the decoded part.

**Data / field facts:**

- `deck_templates.json`: DA_DeckTemplate00..03 Rate/StrongDrinkCount/WeakDrinkCount

**Resolved:**

- Template data and subsystem entry points identified

**Unresolved / limits:**

- Which subsystem state selects templates vs patterns; when templates load

**Next probe:** Disassemble InitDrinkDeckTemplates impl 0x144df22f0 and InitDrinkDeckOption impl 0x144df1ff0; inspect fields [subsys+0x10c], [subsys+0xe0] and template array storage offsets.

**Vectors:** none (see status/next probe).

### U19 — Which cards 0012/0018 seal/limit, Trick Tax coin cost

**Status:** `partial`  
**Question:** How do seal/face-down/trick-use restriction and Trick Tax cost work natively?  
**Confidence:** partial

**Native functions:**

| Class | Function | Wrapper / table VA | Impl VA |
|---|---|---|---|
| BCS_MainGameSubsystem | SetSkillItemsFaceDown | `0x144d294e0` | `None` |
| BCS_MainGameSubsystem | SetSkillItemsSealed | `0x144d295e0` | `None` |
| BCS_MainGameSubsystem | ClearAllSkillItemFaceDown | `0x144d1d410` | `None` |
| BCS_MainGameSubsystem | ClearAllSkillItemSeals | `0x144d1d440` | `None` |
| BCS_MainGameSubsystem | SetTrickUseRestriction | `0x144d29b90` | `None` |
| BCS_MainGameSubsystem | ClearTrickUseRestriction | `0x144d1d610` | `None` |
| BCS_MainGameSubsystem | GetTrickUseCoinCost | `0x144d21c80` | `0x144df1b70` |
| BCS_MainGameSubsystem | NotifyTrickUsed | `0x144d24c80` | `None` |

**Evidence:**

- BCS_MainGameSubsystem table 0x147915790 contains face-down/sealed/restriction setters and GetTrickUseCoinCost 0x144d21c80 (impl 0x144df1b70 mapped by tails.py, body not transcribed).
- SkillItemDataAsset state functions (BCS_SkillItem table 0x14791fb80) and ClearSkillItemState (0x144d1d5f0) exist; class BCS_FamSkillAbility_LockRandomTrickType (table 0x1478c9f90) has its wrapper 0x144cf83a0 -> 0x144dd2a20 invoking a param increment at rdx+0x20 before the jump.

**Data / field facts:**

- `fam_skills.json`: rule 0012 SealRandomTricks (per g01); rule 0018 prohibition / lock; rule 0019 Trick Tax (per g01)

**Resolved:**

- Relevant native API entry points identified

**Unresolved / limits:**

- Which cards are sealed/limited, coin cost formula, buff inclusion

**Next probe:** Map wrappers to impls via tails.py and disassemble SetSkillItemsSealed/SetTrickUseRestriction/GetTrickUseCoinCost impl 0x144df1b70/0x144dd2a20; extract rule 0012/0018/0019 BP effect payloads.

**Vectors:** none (see status/next probe).

### U20 — Femme's Blessing repeated triggers, targets, max clamp minimum

**Status:** `partial`  
**Question:** How often can the max-down ability trigger, which status is targeted, and what clamps the max?  
**Confidence:** high for native flow; partial for base max source/amount default

**Native functions:**

| Class | Function | Wrapper / table VA | Impl VA |
|---|---|---|---|
| BCS_FamSkillAbility_PlayerMaxDownUnlessStronger | OnFam/OnPlayerAlcoholUpdatedByDrink | `0x144cf92b0/0x144cf96d0` | `0x144dd55f0` |
| (helper) | AddMaxDownAndSetPlayerMax | `None` | `0x144deb260` |
| (helper) | SetPlayerMaxToLevelBaseMinusDown | `None` | `0x144e0a180 (base), 0x144daafa0 (set max)` |

**Evidence:**

- Repeated triggers: latch byte[this+0x50a] set once after both player and fam amounts were accumulated for the current epoch ([subsys+0x37c]); any further call in the same epoch returns immediately; epoch change resets accumulators and flags (0x144dd56d9..0x144dd570f).
- Targets: 0x144deb260(subsys, amount) ignores amount<=0; accumulates [subsys+0x644] = min(INT32_MAX, old+amount); if [subsys+0xb0] and its +0x340 DrinkerStatus exist and player-progress object 0x144df17e0(subsys) exists: base = 0x144e0a180(progress); newMax = max(0, base - [subsys+0x644]); calls 0x144daafa0(status, newMax) (SetAlcoholMaxInternal, which also clamps >=0).
- Bust-on-trigger path targets outer(this+0x4ec) status (see U11); max-down path targets [subsys+0xb0]->+0x340 player DrinkerStatus.
- Saturating adds at accumulators (+0x500/+0x504) clamp to [-2^31, 2^31-1] (cmovl/cmovg against 0x7fffffff/0xffffffff80000000).
- 0x144e0a180 base max source and 0x144df17e0->BCS_PlayerProgressSubsystem lookup are not yet decoded; amount field [this+0x4e8] value not read from data (defined in BP ability defaults).

**Pseudocode (from disassembly):**

```text
MaxDown(subsys, amount):
  if amount <= 0: return
  subsys.cumulativeDown[0x644] = min(INT32_MAX, subsys.cumulativeDown + amount)
  status = subsys[0xb0] ? subsys[0xb0]->status[0x340] : null
  if status and progress = FindPlayerProgressSubsystem(subsys):
    base = 0x144e0a180(progress)
    SetAlcoholMax(status, max(0, base - subsys.cumulativeDown[0x644]))

Trigger frequency: once per epoch (latch 0x50a), only after both OnFam and OnPlayer amount updates occurred in that epoch.
Min max clamp: 0 (max(0, base - cumulative)).
```

**Data / field facts:**

- `main_game_subsystem_offsets`: `+0x644` = cumulative max-down amount int; `+0xb0` = registered actor/comp with DrinkerStatus at +0x340 (player); `+0x37c` = epoch
- `ability_offsets`: `+0x4e8` = max-down amount int (ability property); `+0x500` = player/other accumulator; `+0x504` = fam accumulator; `+0x508/+0x509/+0x50a` = flags/latch

**Resolved:**

- Once-per-epoch latch and reset conditions
- Max-down accumulation and target
- Minimum max clamp 0
- Saturating accumulator bounds

**Unresolved / limits:**

- Base max function 0x144e0a180 semantics
- Value of ability amount +0x4e8 for rule 0017 (data says -10 max per g01, not disassembled)
- Whether max can be restored/reset elsewhere

**Next probe:** Decode 0x144e0a180 and 0x144e0a880/0x144e0ab30 in PlayerProgressSubsystem; check rule 0017 BP ability CDO for +0x4e8; locate max restore/reset callers.

**Vectors:** 7 cases (`femme_max_down`); ids V153..V159.

### U21 — Hard FamAlcoholMaxMultiplier 1.5 / OverkillOnlyFinish comparator / Last Call

**Status:** `partial`  
**Question:** Where is FamAlcoholMaxMultiplier applied and what comparator does OverkillOnlyFinish use?  
**Confidence:** high for IsFamOverkill; partial for rest

**Native functions:**

| Class | Function | Wrapper / table VA | Impl VA |
|---|---|---|---|
| BCS_MainGameSubsystem | IsFamOverkill | `0x144d23970` | `0x144df26b0` |
| (class getter) | BCS_DrinkResultEffect_OverkillOnly | `None` | `0x144ce6f00 (static class getter)` |

**Evidence:**

- IsFamOverkill impl 0x144df26b0: famStatus = [subsys+0xb8] ? [subsys+0xb8]->[0x340] : null; overflow = famStatus ? GetAlcoholOverflow(famStatus) : 0; threshold = [subsys+0x2d0] ? max(*(int*)(item+0xec), 1) : 10; bustedFlag = ([subsys+0xb0] && [subsys+0xb0]->[0x340]) ? ([subsys+0xb0]->[0x340]->byte[0x120] != 0) : 0; returns true iff famStatus && [subsys+0xb0] && [subsys+0xb0]->[0x340] && overflow >= threshold && !bustedFlag.
- MainGameRule.HardModifiers.FamAlcoholMaxMultiplier = 1.5, FamSkillsIgnoringFamAlcoholCondition=[rule 0006], FamSkillComboWeightMultipliers=[rule 0006 x2.0] (main_game_rule.json).
- No native site reading FamAlcoholMaxMultiplier was found in the decoded functions; BCS_DrinkResultEffect_OverkillOnly class getter 0x144ce6f00 exists but its effect usage (Last Call / OverkillOnly) is in BP effect logic.

**Pseudocode (from disassembly):**

```text
IsFamOverkill(subsys):
  fam = subsys[0xb8] ? subsys[0xb8]->status[0x340] : null
  other = subsys[0xb0] ? subsys[0xb0]->status[0x340] : null
  overflow = fam ? max(0, fam.current - fam.max) : 0
  threshold = subsys[0x2d0] ? max(subsys[0x2d0]->[0xec], 1) : 10
  return fam && other && overflow >= threshold && !other.busted
```

**Data / field facts:**

- `main_game_rule.json`: HardModifiers.FamAlcoholMaxMultiplier; HardModifiers.FamSkillsIgnoringFamAlcoholCondition; HardModifiers.FamSkillComboWeightMultipliers
- `main_game_subsystem_offsets`: `+0x2d0` = current Fam rule override item ptr (+0xec overkill threshold); `+0xb0` = target actor/comp -> status +0x340; `+0xb8` = fam actor/comp -> status +0x340

**Resolved:**

- IsFamOverkill exact conditions and threshold source
- OverkillOnly class getter identity

**Unresolved / limits:**

- Last Call (rule 0014) comparator >= max+10 vs > and reset max-6
- OverkillOnlyFinish ability body
- Where HardModifiers.FamAlcoholMaxMultiplier is applied/rounded
- Overflow margin/coin-per-alcohol payout fields

**Next probe:** Find callers of IsFamOverkill wrapper 0x144d23970 and writers/readers of OverkillAlcoholMargin/OverkillCoinPerAlcohol FNames; decode the rule 0014/OverkillOnly BP effects and round-start hard modifier setup in MainGameSubsystem Start/Init.

**Vectors:** 11 cases (`is_fam_overkill`); ids V125..V135.

### U22 — Zero payload defaults for 0004 Lv.1 (x2) and 0008 Lv.1 (100%)

**Status:** `partial`  
**Question:** Do rank-1 effect payloads default to x2 / 100%?  
**Confidence:** partial (text evidence only for values; code payload unresolved)

**Evidence:**

- Localized text DA_LocalizeTextData_Trick: SYS_00TRK_04_01..04 = Demon's Blessing 'Doubles/Triples/Quadruples/Quintuples the ABV of one glass of your choice'; SYS_00TRK_08_01..04 = Heaven or Hell 'Flip a coin to turn one glass into either Water or Hellspirytus' with coin spin speed 50%/25%/10% for ranks 2..4 (rank 1 default = no modifier/100% speed).
- Cooked DA_SkillItemV2_0004 and _0008 each reference 4 BP_SkillEffect_SelectGlass_MultiplyAlcohol_C / BP_SkillEffect_SelectGlass_ChangeDrink_CoinFlip_C subobjects (one per rank), and all serialized properties are empty '{}' across all ranks, so payloads are Blueprint CDO defaults/bytecode, not asset-serialized fields.
- No native function in p39 decodes those BP effect payloads.

**Data / field facts:**

- `skill_items.json`: 0004 RankDataMap 0..3 -> BP_SkillEffect_SelectGlass_MultiplyAlcohol_C (empty serialized props); text x2/x3/x4/x5; 0008 RankDataMap 0..3 -> BP_SkillEffect_SelectGlass_ChangeDrink_CoinFlip_C (empty serialized props); text 50/25/10% speed for ranks 2..4

**Resolved:**

- Localized rank outcome values corroborate x2 for 0004 Lv.1 and unmodified coin flip (100%) for 0008 Lv.1
- Payload is not stored in serialized effect properties

**Unresolved / limits:**

- Actual CDO defaults (2.0f / 1.0f or 100) in Blueprint defaults/bytecode not read from the cooked package

**Next probe:** Extract the cooked uasset exports for BP_SkillEffect_SelectGlass_MultiplyAlcohol_C and _ChangeDrink_CoinFlip_C (CDO property tags / Blueprint bytecode) via the IOSTORE/cooked asset tooling and read the multiply/percent default constants.

**Vectors:** none (see status/next probe).

### U23 — XP thresholds cumulative vs deltas, hard-mode column, level row 1 15 vs 14

**Status:** `blocker`  
**Question:** How does PlayerProgress resolve level from XP and which initial alcohol max row is used?  
**Confidence:** blocker

**Evidence:**

- BCS_PlayerProgressSubsystem table 0x147919310 exists (140 functions) and is referenced by rank/scaling helpers (0x144e0b7f0 rank lookup, 0x144e0a180 base max, 0x144e0a880/0x144e0ab30 row lookups), but these functions were not yet transcribed.
- Data: DT_PlayerLevelStatus.json and DA_GameLevel_01 (game_levels.json) provide level rows and FamAlcoholMax per round; g01 notes row values Lv2=30/Lv3=33 normal and 33/38 hard and initial max 14 vs row 15.

**Data / field facts:**

- `game_levels.json`: DA_GameLevel_01.Rounds[].FamAlcoholMax; RerollCostBaseOverride; AdvanceCondition
- `tables/DT_PlayerLevelStatus.json`: level rows

**Resolved:**

- (none)

**Unresolved / limits:**

- XP threshold comparison/cumulative logic, hard column selection, row-1 max discrepancy

**Next probe:** Disassemble BCS_PlayerProgressSubsystem functions from table 0x147919310 (find level-for-XP and base-max accessors; start with 0x144e0a180/0x144e0a880/0x144e0ab30/0x144e0b7f0 via tails.py) and compare with DT_PlayerLevelStatus values.

**Vectors:** none (see status/next probe).

### U24 — Hand-rewrite effects of 0007 Chaos Trick, 0015 Hangover, 0016 Blind Shuffle

**Status:** `blocker`  
**Question:** Beyond lock flags, what are the card-pool weights/exclusions for hand rewrites?  
**Confidence:** blocker

**Evidence:**

- classes.json lists BCS_FamSkillAbility_ChangeAllTricksRandom, SealRandomTricks, ReplaceRandomTrick, RestrictTrickUse, LockRandomTrickType (etc.) as native object classes, but only LockRandomTrickType (table 0x1478c9f90, wrapper 0x144cf83a0 -> 0x144dd2a20) and PlayerMaxDownUnlessStronger have mapped native function tables; the other ability classes have no custom UFUNCTION table entries in func_index.json.
- Rule 0016 bIsEnabled=false in fam_skills.json. Localized text for Chaos Trick (rule 0007) and Hangover/Blind Shuffle is in DA_LocalizeTextData_FamRule; g01 notes 0007 excludes Demon's Liver/Bad Buzz per localization.
- LockRandomTrickType wrapper 0x144cf83a0 increments a param at rdx+0x20 then jumps to 0x144dd2a20 (268 lines saved, not yet transcribed).

**Data / field facts:**

- `fam_skills.json`: rule 0007 Chaos Trick; rule 0015 Hangover; rule 0016 Blind Shuffle (bIsEnabled=false)

**Resolved:**

- Native ability class list and LockRandomTrickType entry point

**Unresolved / limits:**

- Hand rewrite selection weights/exclusions and which cards are touched

**Next probe:** Transcribe 0x144dd2a20; locate BP graphs for GA_FamSkillEffect_Hangover_C / Chaos Trick / ChangeAllTricksRandom in cooked assets; inspect MainGameSubsystem SetSkillItemsFaceDown/Sealed and ResetCurrentTurn callers for hand rewrite scope.

**Vectors:** none (see status/next probe).

## Vector coverage

| Unit | Cases | Functions |
|---|---|---|
| U05 | 9 | `pre_drink_delta` |
| U06 | 35 | `alcohol_percent`, `can_drink`, `drink_apply`, `is_bustable`, `is_busted`, `overflow`, `would_bust` |
| U07 | 31 | `effective_rank`, `effective_required`, `rank_table` |
| U11 | 13 | `femme_bust`, `femme_trigger` |
| U12 | 45 | `blessed_alcohol`, `blessing_multiplier`, `fam_combo_partner`, `gauge_add`, `gauge_max`, `scale_round` |
| U13 | 8 | `hydrate_current`, `preview_give_delta_add` |
| U20 | 7 | `femme_max_down` |
| U21 | 11 | `is_fam_overkill` |

Vectors exercise only native formulas with complete instruction evidence. Units marked `partial`/`blocker` without rows above deliberately have no speculative expectations.

## Notes for p04 / p58 / p71 consumers

- **Bust checks:** `WouldBustOnDrink` and `Drink` use `>=` on `max(0, current+delta)` vs `max`; `IsBustable` uses strict `>`. `CanDrink` uses strict `<`. Equality at `current == max` therefore predicts a bust on the next drink and is *not* "bustable" yet before that drink.
- **Per-glass delta:** integer `Alcohol` (`drink+0x4c`) is converted to float, multiplied by the per-index float multiplier (1.0f if index absent), truncated toward zero (`cvttss2si`), and clamped to `[-99, 99]`. This base delta is then handed to effect hooks (`0x144da9910`, `0x144cf5720`) whose bodies are still unresolved; do not assume the clean-room buff order without those hooks.
- **Rank thresholds:** the native `GetEffectiveTrickRank` / `GetEffectiveTrickRequiredAlcohol` pair is fully transcribed in U07 with vectors. `OffsetFromAlcoholMax` adds the current alcohol max (clamped ≥0, cumulative max); percentage mode only applies when `RankRequiredAlcohol` is empty and uses the float32 `0.02f` bias formula; the extra offset (`SoulSubsystem+0x2bc`) is added only to Fixed active-skill rank data.
- **Blessing:** `GetBlessedAlcohol` shifts by `clamp(min(count,16) - AppliedBlessingCount, 0, 16)` and `GetBlessingMultiplier` uses `1 << clamp(AppliedBlessingCount,0,16)`.
- **Fam gauge:** overflow is clamped to `[0, INT32_MAX]`; gauge max is `3` unless the `[subsys+0x2d0]` item exists, then `max(item+0x1f8, 1)`. Gauge changes are broadcast on delegate `+0x98`.
- **Femme's Blessing:** triggers once per epoch when `playerAcc <= famAcc` (tie inclusive); bust path runs only on the `OnFamAlcoholUpdatedByDrink` callback; max-down accumulates `[subsys+0x644]` and sets player max to `max(0, baseMax - cumulative)`.
- **IsFamOverkill:** fam overflow `>=` threshold (`10` default, else `max(item+0xec,1)`) and target status must exist and not be busted.

## Known blockers and exact next probes

| Unit | Blocker | Next probe |
|---|---|---|
| U01 | Name/meaning of byte[drink+0x48] (which UPROPERTY it is) and therefore the exact strong/weak predicate per drink | Dump UClass/UProperty offsets for BCS_DrinkDataAsset from the exe reflection metadata or cooked CDO (FProperty OffsetInternal) to map +0x48; cross-check against SetupDrinkDeck impl 0x144df7710 / pool builder 0x144def8c0 (0x144dee180) where strong/weak patterns are sampled. |
| U02 | Comparison/rounding code not located in native exe | Resolve xrefs of the RequiredFamAlcoholPercent FName in the exe (scan for the name pointer in .text/relocs) or disassemble the cooked Blueprint bytecode for GA_FamSkillEffect_Astakila_C / Fam rule 0006 evaluation; check BCS_MainGameSubsystem GetCurrentFamAlcoholMax impl 0x144df0df0 and GetFamRuleGauge/IsFamRuleGaugeFull wrappers as possible native gate helpers. |
| U03 | Native/BP roll site, RNG call, ordering and chaining, when 0030/0040 become unlocked | Scan exe for FName 'DrinkTransformRules' and 'bRequireTargetUnlocked' xrefs; if none, disassemble cooked Blueprint bytecode for the draw/transform path; also decode BCS_MainGameSubsystem InitDrinkDeckOption impl 0x144df1ff0 and SetupDrinkDeck 0x144df7710. |
| U04 | Halving site and rounding mode | Locate FName/string 'ReduceAlcoholResultRandom' or the effect class name in cooked assets, extract BP_SkillEffect_ReduceAlcoholResultRandom_C bytecode/CDO, and inspect MainGameSubsystem ApplyFamSkill chain (0x144deb9f0 -> 0x144dcefc0) once 0x144dcefc0 is disassembled. |
| U05 | Effect hook 0x144da9910 per-drink delta adjustment (which effect classes and how they change the delta) | Resolve 0x144da9910 and 0x144cf5720 callees/vtable targets (they are likely BP/native UFunction dispatch or CDO evaluators) and classify DrinkResultEffect subclasses via their UClass static getters; inspect RuleHooks in p04 code against this order. |
| U06 | Last Call (rule 0014) trigger point and OverkillOnly effect class (0x144ce6f00) consumers | Trace callers of IsBustable/IsBusted and rule 0014 OverkillOnly effect (BCS_DrinkResultEffect_OverkillOnly class getter 0x144ce6f00) in BP/cooked assets. |
| U07 | Which rule/ability writes BCS_SoulSubsystem+0x2bc (rule 0009 Brain Fog +20 is a strong hypothesis from g01 data, not observed in disassembly) | Find writers of SoulSubsystem+0x2bc (disassemble BCS_SoulSubsystem table 0x147921240) and callers of SetRankRequirementOffset; inspect rule 0009's BP effect to confirm +20. Verify [subsys+0x47c]/[0x488] setters in MainGameSubsystem. |
| U08 | Draw decay base/exponent/rounding | Disassemble impls behind SetDrinkDrawModifier/ClearDrinkDrawModifier via tails.py; extract cooked Blueprint bytecode for BP_SkillEffect_AddDrawCardByAlcoh_C and the draw-card selection function; look for FName 'SetDrinkDrawModifier' callers. |
| U09 | Combo weight formula (multiply/replace/normalize) | Finish transcribing 0x144df6c00 (lines after 0x144df6c88) and 0x144df6270; decode GetSuggestedFamSkillPartner 0x144df1ac0; identify where HardModifiers are read in MainGameSubsystem (start/reset functions). |
| U10 | Sampling site/timing of Fam intoxication | Find FName xrefs for bAlcoholFollowsBartender / property offset in BCS_DrinkDataAsset; disassemble GA_FamSkillEffect_Astakila_C cooked bytecode and MainGameSubsystem ApplyFamSkill chain 0x144deb9f0->0x144dcefc0. |
| U12 | Per-glass gauge step call sites and rule 0001 doubling (caller not located) | Find callers of AddFamRuleGauge (xrefs to wrapper 0x144d1b7f0 or impl 0x144deb110) to see per-glass multiplication and rule 0001; decode 0x144dcefc0, 0x144e106f0, and the cost helpers listed above. |
| U14 | Exact sampling weights, with/without replacement | Transcribe 0x144def8c0 and 0x144dee180 (pool/weight fields), 0x144dea0f0/0x144d04540 and InitDrinkDeckOption 0x144df1ff0; compare candidate order against strong/weak counts. |
| U15 | Raw ClearCards payload scalar (1/1/2/3 vs 0/1/2/3) and whether the Check card is spawned/cleared by the effect | Decode the cooked Blueprint CDO/bytecode for BP_SkillEffect_ClearCards_C (export index in DA_SkillItemV2_0009 objects) using the IOSTORE/cooked asset tools, and compare its rank-indexed parameters across ranks 0..3. |
| U16 | Runtime behavior if enabled in another patch; search mode 4/5 and rule 0003 payloads | Search cooked BP assets and exe FNames for 'SearchMode', 'SelfDestruct', 'TrickCancel'; enumerate classes in classes.json under ability/main_game to find BP graphs; inspect rule 0003 effect objects the same way as U15. |
| U17 | Tick timing, expiry semantics, rule-change interaction | Use tails.py on AddBuffSkill/AddActiveSkill/Reset wrappers to find impls and disassemble; find turn-end callers (MainGameSubsystem ResetCurrentTurn 0x144d27360, Reset 0x144d272c0, End 0x144d1da30) and inspect buff expiry logic in cooked BP. |
| U18 | Which subsystem state selects templates vs patterns; when templates load | Disassemble InitDrinkDeckTemplates impl 0x144df22f0 and InitDrinkDeckOption impl 0x144df1ff0; inspect fields [subsys+0x10c], [subsys+0xe0] and template array storage offsets. |
| U19 | Which cards are sealed/limited, coin cost formula, buff inclusion | Map wrappers to impls via tails.py and disassemble SetSkillItemsSealed/SetTrickUseRestriction/GetTrickUseCoinCost impl 0x144df1b70/0x144dd2a20; extract rule 0012/0018/0019 BP effect payloads. |
| U20 | Base max function 0x144e0a180 semantics | Decode 0x144e0a180 and 0x144e0a880/0x144e0ab30 in PlayerProgressSubsystem; check rule 0017 BP ability CDO for +0x4e8; locate max restore/reset callers. |
| U21 | Last Call (rule 0014) comparator >= max+10 vs > and reset max-6 | Find callers of IsFamOverkill wrapper 0x144d23970 and writers/readers of OverkillAlcoholMargin/OverkillCoinPerAlcohol FNames; decode the rule 0014/OverkillOnly BP effects and round-start hard modifier setup in MainGameSubsystem Start/Init. |
| U22 | Actual CDO defaults (2.0f / 1.0f or 100) in Blueprint defaults/bytecode not read from the cooked package | Extract the cooked uasset exports for BP_SkillEffect_SelectGlass_MultiplyAlcohol_C and _ChangeDrink_CoinFlip_C (CDO property tags / Blueprint bytecode) via the IOSTORE/cooked asset tooling and read the multiply/percent default constants. |
| U23 | XP threshold comparison/cumulative logic, hard column selection, row-1 max discrepancy | Disassemble BCS_PlayerProgressSubsystem functions from table 0x147919310 (find level-for-XP and base-max accessors; start with 0x144e0a180/0x144e0a880/0x144e0ab30/0x144e0b7f0 via tails.py) and compare with DT_PlayerLevelStatus values. |
| U24 | Hand rewrite selection weights/exclusions and which cards are touched | Transcribe 0x144dd2a20; locate BP graphs for GA_FamSkillEffect_Hangover_C / Chaos Trick / ChangeAllTricksRandom in cooked assets; inspect MainGameSubsystem SetSkillItemsFaceDown/Sealed and ResetCurrentTurn callers for hand rewrite scope. |

## Deliverables

- `analysis/rev/bar_rules_functions.json` — structured per-U evidence, functions, offsets, pseudocode, status, next probes.
- `analysis/rev/bar_rules_vectors.json` — 159 static input→output cases.
- `tools/rev/check_bar_rules_vectors.py` — deterministic checker (exit 0 on 159/159).
- `docs/rev/bar_rules_dossier.md` — this dossier.
- `reports/tasks/p39.md` — task report.
