# Fam / skill runtime and cut-in flow — recovered from the shipping executable

Task **p08** (wave 5). This dossier records the original Fam/skill runtime,
cut-in/trick flow, rule 0010 resolution, legacy disabled skills, the 20 b17
manifest gaps and the b17 trigger map for the original Windows UE 5.8 shipping
build (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`). Everything below is
derived from the unmodified executable and cooked data in
`C:\dgps4-cache\original`; no original binary or media payload is committed.

Evidence levels used in this document and in the JSON:

- **confirmed** — exact bytes/fields observed in the shipping exe or extracted
  data and re-checked by `tools/gameplay/fam_recovery_probe.py` or b17 probes.
- **inferred / probable** — derived from native code or serialized defaults but
  not executed under Unreal/PS4; named as such.
- **blocked** — absent or unverified, with an explicit next probe in
  `open_blockers` and in the corresponding manifest gap.

## 1. Deliverables and provenance

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| `analysis/gameplay/fam_runtime_recovered.json` (`dgps4.fam-runtime-recovered.v1`) | 137,106 | `cd39ced13bc5c26ed248797dcca064a42fcd7532c30b2a8f3abff810648f34e8` |
| `analysis/gameplay/fam_runtime_probe.json` (`dgps4.fam-recovery-probe.v1`) | 112,744 | `093f2e7ecafb2114be39c332cc0d5afdb0ce761aeca984296e6704caee621007` |
| `tools/gameplay/fam_runtime_model.py` (stdlib reference model) | 21,229 | `3da815c5bb823ea73028768fb84650d978d0e2ae779caf1a04e45544276bba0b` |
| `tools/gameplay/fam_recovery_probe.py` (stdlib probe + test runner) | 94,044 | `88acfc75a5628a276e6249e69a14ee17280651184ffe32fdcc005c7cc171a323` |

Original executable metadata (confirmed by raw PE parse):
151,393,064 bytes, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
PE32+ AMD64, image base `0x140000000`, `.text` at `0x140001000`
(virtual size `0x68efbac`), `.rdata` at `0x1468f1000`, `.data` at
`0x14862c000`, `.pdata` at `0x148b74000`.

Source manifests/extractions pinned in `source_files` (11 files, all checked by
the probe): b17 `fam_runtime_manifest.json` (159,754 B; sha256
`6ee56b2c…`), `fam_animations.json` (3,088,333 B; sha256 `08ccdad2…`,
604/604 validation checks), `event_scripts_decoded.json`, `classes.json`, and
the extracted cooked assets `fam_skills.json`, `fam_trick_cutin.json`,
`fam_skill_deck.json`, `main_game_rule.json`, `game_levels.json`,
`drinks.json`, `DA_LocalizeTextData_FamRule.json`.

### Probe command

```powershell
python tools/gameplay/fam_recovery_probe.py --write   # regenerate probe report
python tools/gameplay/fam_recovery_probe.py           # re-check, require byte-identical report
python tools/gameplay/fam_recovery_probe.py --repo C:\dgps4-a23\repo `
  --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe
```

The probe uses only the Python standard library. It verifies 73 native
functions by VA + exact length + SHA-256 + direct call/jump targets, 33
UFunction wrapper thunks (including two mode-shim chains), the 109-entry native
class table, class string constants, the default difficulty static, every VA
referenced anywhere in the recovered JSON, 11 source hashes, cooked-data
derivations, b17 gaps/triggers/predicates, and 136 test vectors across 14
groups. It writes deterministic JSON and exits non-zero on any failure or stale
report.

## 2. Native inventory and calling wrappers

`functions[]` contains 73 recovered native functions (22,050 code bytes total),
all in `.text`, each with `va`, `name`, `semantics`, `args`, `returns` and
`confidence: confirmed_by_disassembly`. `wrapper_map[]` contains 33 UFunction
thunks that forward to these implementations (e.g. `GetFamRuleGauge` wrapper
`0x144d1f770 → 0x144df1650`, `SelectRandomFamSkillItem` wrapper
`0x144d279a0 → 0x144df6c00`, `ApplyFamSkillCombo` wrapper
`0x144d1bfe0 → 0x144deb9f0`, breath/cut-in command wrappers at
`0x144cdbb40/bb80/bd60/bcb0`). The two Femme mode shims `0x144dd5090` (mode 0)
and `0x144dd50a0` (mode 1) jump to the shared implementation `0x144dd55f0`;
wrappers `0x144cf92b0`/`0x144cf96d0` call those mode shims.

Class-resolution constants recovered from `.rdata`/`.text` and verified in raw
bytes:

| Constant | VA | Verification |
| --- | --- | --- |
| `BCS_PlayerProgressSubsystem` string | `0x147919bd0` | UTF-16LE string at VA |
| `BCS_FamSkillItemDataAsset` string | `0x147901658` | UTF-16LE string at VA |
| `BCS_GameLevelDataAsset` string | `0x1479039b0` | UTF-16LE string at VA |
| class-const funcs + resolver/registration | `0x144cfba40`, `0x144cfc2d0`, `0x144d0c0f0`, `0x144cff6e0`, `0x144d01be0` | `.text`, common prologue `4c8bdc4883ec7884c90f85a700000048` |
| native class table | `0x147915790` | 109 consecutive `{name_ptr, fn_ptr}` pairs, scanned in raw `.rdata` |
| default difficulty modifiers | `0x14874f600` | `.data`; multipliers +0x34/+0x38/+0x3c/+0x48 = 1.0f |

## 3. State layout

Exact offsets from `state_layout` (disassembly-derived, used by the reference
model and by `state_runtime` consumers):

- **`BCS_PlayerProgressSubsystem`**: epoch `+0x37c`, level index `+0x19c`,
  round index `+0x274`, coins `+0x238`, price scale `+0x39c`, unlocked drinks
  TArray `+0x2e0/+0x2e8`, active primary skill `+0x2b0`, active skill list
  `+0x2b8/+0x2c0`, selection `+0x680 item / +0x688 partner / +0x690 is_combo /
  +0x694 combo_cost`, selector cache `+0x698 item / +0x6a0 partner / +0x6a8
  is_combo / +0x6ac cost / +0x6b0 valid / +0x6b4 epoch`, change count `+0x678`,
  change cache epoch `+0x674`, reroll cache epoch `+0x66c`, reroll max count
  `+0x670`, gauge `+0x630`, gauge overflow `+0x634`, gauge delegate `+0x98`,
  gain multiplier `+0x638`, gain flag `+0x63c`, blessing flag `+0x460`,
  blessing counts TMap `+0x178`, trick-use coin base `+0x484`, Femme
  accumulator `+0x644`, game-manager ptr `+0x2d0`, drink-context ptr `+0xb0`.
- **`BCS_FamSkillItemDataAsset`**: `bIsEnabled +0x30`, `SkillItemID +0x34`,
  `RequiredUnlockedSpecialDrinkCount +0x138`, `RequiredUnlockedDrinks
  +0x140/+0x148` (stride 0x28), `RequiredFamAlcoholPercent +0x150`,
  `CutInCategory +0x154` (provisional offset, confirmed by behaviour).
- **`BCS_DrinkDataAsset`**: `bIsEnabled +0x30`, `DrinkID +0x34`, `bIsSpecial
  +0x48`, `bDrawOnlyByTransform +0x49`, `Alcohol +0x4c`, `AppliedBlessingCount
  +0xac`, blessing-skip flags `+0x0c & 0x10200000`, skip-applied `+0x2f0`,
  owner `+0x20`.
- **`BCS_DifficultyModifiers`**: item weight list `+0x00` (stride 0x30, float
  +0x28), alcohol-ignore list `+0x10/+0x18` (stride 0x28), combo weight list
  `+0x20`, `DrinkRerollCostMultiplier +0x34`, `FamRuleChangeCostMultiplier
  +0x38`, `TrickUseCoinCostMultiplier +0x3c`, `FamAlcoholMaxMultiplier +0x48`.
- **`BCS_GameLevelDataAsset`**: rounds `+0x30/+0x38` (stride 0x10
  `{InternalLevel, FamTableLevel, FamAlcoholMax, RerollCostBaseOverride}`),
  `RerollCostBase +0x50`, items `+0x138/+0x140` (stride 0x38), combo base chance
  `+0x148`, random-pair cost percent `+0x14c`, combos `+0x150/+0x158`.

## 4. Recovered runtime rules

All rules below are implemented bit-for-bit in `tools/gameplay/fam_runtime_model.py`
and exercised by the test vectors.

### 4.1 Eligibility — `0x144dcda50` (outer), `0x144dce0f0` (inner)

Enabled gate happens before eligibility (`item+0x30`). Inner: distinct `DrinkID`
count among enabled, special, non-`bDrawOnlyByTransform` unlocked drinks must be
`>= RequiredUnlockedSpecialDrinkCount`; every `RequiredUnlockedDrinks` entry's
DrinkID must be present in unlocked drinks. Outer: if `ignoreAlcohol` (hard
modifier list from difficulty) or `RequiredFamAlcoholPercent <= 0`, pass;
otherwise `famAlcohol * 100 >= requiredPercent * famAlcoholMax` (and
`famAlcoholMax <= 0` fails when a positive requirement exists).

### 4.2 Weight scaling — `0x144ded240`

Mode byte: `0 → 1.0f`; `1 → clamp(famAlcohol / famAlcoholMax, 0, 1)` with
`famAlcoholMax <= 0 → 0.0f`; `2 → (famAlcoholMax > 0 && famAlcohol*2 >=
famAlcoholMax) ? 2.0f : 1.0f`; other → `1.0f`. Float constants verified at
`0x146926338` (1.0f) and `0x146952df8` (2.0f).

### 4.3 Weighted picker — `0x144df3e30`

Effective weight `w_eff = weight * difficultyItemMultiplier` (float32). If the
scaled total `> 0`, scaled weights are used; otherwise raw weights are used if
their total `> 0`; otherwise returns null. RNG variants: state update
`s32(state * 0xbb38435 + 0x3619636b)`, unit double from `((u >> 9) | 0x3f800000)
- 1.0f`; or 15-bit `(rand & 0x7fff) / 32768.0f`. Pick the first item whose
cumulative weight `>= roll` (`roll <= cumulative`).

### 4.4 Selector, combos and cache — `0x144df6c00` → `0x144df6270`, combo `0x144df35a0`

Selector returns a cached result while `valid (+0x6b0)` and `epoch (+0x6b4)`
match. Eligible singles skip disabled, non-positive/non-finite weights and
ineligible items; their weight is `Weight * WeightScaling`. Combo attempt:
forced by caller flag, or when `level.FamSkillComboBaseChance (+0x148) *
clamp(famAlcohol/famAlcoholMax,0,1) > roll`. Explicit combos check both items
enabled/eligible, partner != item, and optional partner presence flag;
weight = `Weight * WeightScaling * itemMult(item) * itemMult(partner)` with
`comboMult`/item multiplier tables from difficulty. Random-pair combos require
`>= 2` eligible singles and draw pairs up to 32 times using `0x144df3e30` plus
compatibility predicate `0x144ded3f0`; pair cost uses
`floor((costA + costB) * RandomFamSkillPairCostPercent(+0x14c) / 100)` clamped
by the cost scaler. Selection result stores item `+0x680`, partner `+0x688`,
is-combo `+0x690`, combo cost `+0x694`, then mirrors into the cache
`+0x698..0x6b4`.

### 4.5 Cut-in category combiner — `0x144dce340`

Collect the first at most two non-null `CutInCategory (+0x154)` values from the
active skills. With two values where exactly one is `0 (None)`, result is `0`.
Sort `(lo, hi)` and map: `(0,0)→0`, `(0,1)→1`, `(0,2)→2`, `(0,3)→3`,
`(1,1)→4`, `(1,2)→5`, `(1,3)→6`, `(1,>3)→6`, `(2,2)→7`, `(2,>3)→8`,
`lo>=3→9`; a single `0`→0, a single category `>3`→0, a single 1/2/3→itself.

### 4.6 Activation, rank and effects — `0x144deb9c0`, `0x144deb9f0`, `0x144dcef70`, `0x144dce5f0`, `0x144dcefc0`

`ApplyFamSkill` passes the current partner only when the item is the selected
item at `+0x680`. `ApplyFamSkillCombo` clears the selection cache, returns if
the item is null, appends item and partner to active TArray `+0x2b8`, then
applies rank/effect dispatch per active item. Rank cap is 3; rank calculation
and effect dispatch are native and verified as code, but the individual
`GA_FamSkillEffect_*` Blueprint bodies remain blocked (gap 1).

### 4.7 Fam rule gauge — `0x144df1650/1660/2790/71f0`, `0x144deb110`, `0x144df5cd0`, `0x144df2fa0`

Max = `max(ctx ? *(int*)(ctx+0x1f8) : 3, 1)`. `Set` clamps to `[0,max]` and
broadcasts delegate `+0x98` only on change. `Add(delta)` ignores `delta <= 0`,
sets `total = gauge + overflow + delta`, `overflow = clamp(total-max, 0,
INT32_MAX)`, then `Set(min(total,max))`. `Reset` carries
`min(max, overflow)` into gauge and subtracts it from overflow when gauge is
full and overflow > 0; otherwise clears overflow and sets gauge 0.
`OnBartenderDrinkedForFamRuleGauge` counts non-null drinks in the input TArray,
multiplies by `+0x638` when the weak item pointer `+0x63c` resolves
(`SharedFlagGet 0x141505fd0`), and adds the gain. The
`BCS_FamSkillAbility_MultiplyGlassAlcohol` handler `0x144dd4630` computes
`max(cvtss2si(2 * float(EventMagnitude) + 0.5f) >> 1, 1)` and calls
`0x144df7260` to install that multiplier at `+0x638` plus the weak pointer at
`+0x63c`; `DA_FamSkillItem_0001`/`0002` ship magnitudes 2.0/3.0, so rule 0001
doubles and rule 0002 triples the gauge gain (the latter also triggers next
turn by caller policy).

### 4.8 Femme blessing — `0x144df1060`, `0x144df0bb0`, `0x144dec630`, `0x144df71b0`, `0x144dedd40`, `0x144df2f20`, flag `0x141505fd0`

Counts live in TMap `+0x178` keyed by DrinkID, capped at 16. `BlessDrinkByDrinkID`
returns `(0, old)` at count 16; otherwise increments the count and updates each
matching owned drink whose flags (`+0x0c & 0x10200000`) do not skip blessing and
`skip_applied` is false: `alcohol` doubles once per unapplied step, clamped to
`[-99, 99]`, recording `AppliedBlessingCount (+0xac)`. `GetBlessedAlcohol`
computes `raw << clamp(min(count,16) - applied, 0, 16)` in 32-bit wrapping
arithmetic without the ±99 clamp. `SetFamDrinkBlessing` / `ClearFamDrinkBlessing`
set/clear flag `+0x460`; `OnBartenderDrinkedForBlessing` is the drink callback.

### 4.9 Femme trick max-down (`ApplyPlayerMaxDownUnlessStronger`) — `0x144dd55f0`, shims `0x144dd5090/0x144dd50a0`, accumulator `0x144deb260`

Epoch-reset per `+0x37c/+0x4fc`; the latch `+0x50a` returns early once set.
Mode 1 adds to player accumulator `+0x500` and sets `+0x508`; mode 0 adds to
Fam accumulator `+0x504` and sets `+0x509`. When both flags are set, `+0x50a`
is latched and the max-down helper `0x144deb260` is called only when
`playerAcc <= famAcc` (disassembly `0x144dd5791..0x144dd57a4`:
`mov eax,[rbx+0x504]` / `cmp [rbx+0x500],eax` / `jg skip`, so a tie
triggers). Corrigendum (p16 agent-21): earlier dossier/JSON revisions inverted
this predicate as `playerAcc > famAcc`. Mode 0 may call Bust `0x144da9860`
when `drinker[+0x120]==0 && drinker[+0x124] >= drinker[+0x12c]`. Exact
amount/flags require a runtime trace (see `open_blockers` / gap 6/20 notes);
marked probable.

### 4.10 LockRandomTrickType (rule 0012 effect) — `0x144dd2a20`, wrapper `0x144cf83a0`

Collects tricks with `item[+0x130]==0`, predicate `0x144dd00d0` true and trick
id `[item+0x34] != lockedID`; calls `0x144df74b0(subsys, list, true)` and
removes matches from `+0x518`.

### 4.11 Costs — scaler `0x144decd20`, change `0x144df1400/3310/0840/0940`, reroll `0x144df0c30/0f90`, free `0x144df16c0/0x144e2da80`

`CostScaler` (`0x144decd20`) takes `xmm0` = double value and `xmm1`/`xmm2` =
float32 priceScale/multiplier (`cvtss2sd` widens them): non-finite/negative
price scale → 1.0f, non-finite/negative multiplier → 1.0f (both fallbacks load
the constant at `0x146926338`), then
`clamp(floor((double(priceScale) * value) * double(multiplier)), 0, 2147483647)`
via `roundpd` floor, `minsd 0x14695a190 = 2147483647.0`, `maxsd 0.0`,
`cvttsd2si` (no 600000000 cap). `GetFamRuleChangeCost`: if selected item has
combo/partner and level has combos, use cached combo cost unless `-1`, else
combo lookup; value = `max(cost,0)`. Otherwise
`(max(changeCount+1,0) * max(baseChangeCost,0))`. Both pass through
`CostScaler(value, priceScale, FamRuleChangeCostMultiplier)` (the multiplier is
the float32 field at difficulty `+0x38`, fallback 1.0f). `GetRerollCost` uses
epoch-tagged cached max count: when epoch matches and `count >= cachedMax`,
delta = `count - cachedMax` and both cache fields stay unchanged (the `jge`
at `0x144df0c77` skips the stores at `0x144df0c79/0x144df0c81`; erratum D1 from
p87 agent-11); otherwise delta = 0 and cache epoch/max become current/count;
effective = `max(delta - max(freeCount,0), 0)`,
scaled with `DrinkRerollCostMultiplier` (difficulty `+0x34`, fallback 1.0f).
`GetCurrentFamAlcoholMax` (`0x144df0df0`) returns 12 when the subsystem
(`0x144df17e0`) or skill context (`0x144e0a880`) is null; otherwise it multiplies
the current round's int32 `FamAlcoholMax` by difficulty `+0x48`
(`FamAlcoholMaxMultiplier`, float32; non-finite/negative → 1.0f) as
`cvtsd2si_rne((double(mult)+double(mult))*double(base) - 0.5) >> 1` (int64
round-to-nearest-even, arithmetic shift), clamps to ≥1 and truncates to the low
32 bits. For normal values this equals `max(1, floor(base * mult))`; int32
overflow wraps and extreme values differ, verified by the Unicorn vectors in
`analysis/gameplay/p16_agent32_fam_exe_vectors.json` (see p16 agent-32 report).
`GetActiveDifficultyModifiers` (`0x144e0ab30`) returns HardModifiers only on the
last game level (`levelIndex == GameLevelDatas count`) or when flag `+0x254==1`;
otherwise the default static `0x14874f600`.

### 4.12 Cut-in conditions and script flow — `0x144d91840`, `0x144d91720`, `0x144d61630`, `0x14448d300`

Both evaluators tail-jump to the `ECBS_CompareOp` comparator:
`0 Eq, 1 Ne, 2 Lt, 3 Le, 4 Gt, 5 Ge`, any other op false.
`BCS_ChobiCondition_FamTrickCutIn` native default is `Op=Equal (byte +0x38=0)`,
`Value=None (byte +0x39=0)`; `FamTrickCutInEvaluate` computes LHS from the
active-skill category combiner and compares against RHS (null subsystem path
uses LHS 0). `FamTableLevelEvaluate` compares current table level (resolved by
`0x144e0b900 → 0x144e0add0`: `0x144e0b900` returns 4 when round
`InternalLevel` (+0x0) >= 2 and exceeds `[Ctx+0x1d8]`, else tail-jumps to
`0x144e0add0` which uses round `FamTableLevel` (+0x4) override if > 0 else
level index, end-game clamped to 4; erratum D2 from p87 agent-11) against RHS;
null world/subsystem path returns
false.

`CS_Battle_FamRule_CutIn` (b17 manifest 604/604 checks) flow:

1. Wait `0.33 s`.
2. Entry If `FamTrickCutIn == None (0)`:
   - **Then**: `PlayFullscreenMovie T_FAM_RULE_CUTIN` (`chroma_key=true`,
     `wait=false`).
   - **Else**: switch on computed category → SE `FemmeTrick_Bottle`,
     `FemmeTrick_Rule`, `FemmeTrick_Card`; default combo case checks
     `FamTableLevel >= 4` → `FemmeTrick_Combo2` else `FemmeTrick_Combo1`; then
     `PlayFamTrickCutIn DA_FamTrickCutIn`.
3. Trailing root If `FamTableLevel == 4` (Value=4 serialized, Op default Equal)
   → `PlayFamAnim DA_FamAnim_Idle_C_06_Loop` (`wait=false`).

`CS_Battle_FamRule_Suggest` root: `PreloadFamTrickCutIn(DA_FamTrickCutIn)`, first
dialogue `BATTLE_F-TRICK_FIRST_000`, then if `PartnerFamSkillID >= 1` choose 10
`BATTLE_F-TRICK_COMBO_*` lines, else switch on `FamSkillID` with cases
**1..9, 11..19** (no case 10), two dialogue lines per case.

## 5. Rule 0010 and legacy disabled skills

### 5.1 Rule 0010 — resolved disabled placeholder, not shipped content

`DA_FamSkillItem_0010` (confirmed in cooked data and decoded scripts):

- `bIsEnabled = false`, `CutInCategory` absent/null, rank-0 `SkillEffects = []`,
  zero effect objects.
- References `SYS_01RUL_10_00` (ItemName/SkillName) and `SYS_01RUL_10_01`
  (SkillDescriptionMain), but `DA_LocalizeTextData_FamRule` has 38 entries
  covering rules 01–09 and 11–19 plus PV — both keys are absent.
- Omitted from `DA_MainGameRule.FamSkillItemDataAssets` (18 ids: 1–9, 11–19)
  and absent from `CS_Battle_FamRule_Suggest` switch cases (FamSkillID 1–9,
  11–19).
- Selector/Apply wrappers gate on `bIsEnabled` byte `+0x30`; no ability class
  exists in its effect list. It must **not** be aliased to enabled rule 0018
  (`BCS_FamSkillAbility_SealRandomTricks`, category None).

### 5.2 Legacy placeholder entries retained in assets

| Asset | Key evidence | Status / behaviour |
| --- | --- | --- |
| `DA_FamSkillItem_0005` | disabled, category None, req special 1, effect `GA_FamSkillEffect_InfernoSeven_C`, in MainGameRule list, loc keys present | Disabled selector gate; Suggest still has case 5 dialogue keys. |
| `DA_FamSkillItem_0016` | disabled, category Card, effect `BCS_FamSkillAbility_BlindShuffleTricks`, in MainGameRule list, loc present | Disabled selector gate; native ability class remains registered (classes.json and exe UTF-16 strings). |
| `DA_FamSkillItem_0018` | enabled (default), category None, effect `BCS_FamSkillAbility_SealRandomTricks`, loc present | Valid rule; single None category combines to 0 → fullscreen/no-trick branch unless paired. |
| `DA_FamSkillItem_0006` | enabled, category Bottle, requires `DA_Drink_0120` + 50% Fam alcohol, effect `GA_FamSkillEffect_Astakila_C` | HardModifiers adds 0006 to `FamSkillsIgnoringFamAlcoholCondition` and combo weight multiplier 2.0. |
| `DA_Drink_0120` | DrinkID 120, special true, `bDrawOnlyByTransform=true`, alcohol 1 | Excluded from `RequiredUnlockedSpecialDrinkCount`, satisfies 0006 `RequiredUnlockedDrinks` by DrinkID. |
| `DA_FamSkillItem_Deck` | 20 DeckItems slots, all null | Template-only; pooled selection uses level lists (see gaps 5/17). |

## 6. The 20 b17 manifest gaps

Full per-gap evidence, `remaining` and `next_probe` strings are in
`manifest_gaps[]`; the manifest text of all 20 gaps matches b17
`fam_runtime_manifest.json` verbatim (probe check). Status summary:

| # | Status | Outcome |
| ---: | --- | --- |
| 1 | `blocked_blueprint_bodies` | Native condition/selection/cut-in handlers recovered; BP bytecode (BP_BT0000, GA_MainGame_*, animation BPs, widgets) still not decompiled. |
| 2 | `blocked_engine_plugin` | Handlers call engine helpers `0x144cf5940`, `0x144d58ca0`, `0x144d590d0`, vtable +0x2e8/+0x2a0; MediaPlayer/PaperZD PS4 execution unverified. |
| 3 | `partial_self_test_only` | Chooser stays on b17 143-vector self-test; no native chooser path isolated in p08. |
| 4 | `blocked_audio_payload` | SE names/play points mapped; payloads absent, voice selection not decoded. |
| 5 | `blocked_deck_template` | Deck has 20 null slots; runtime pool is GameLevel items/combos + active list +0x2b8. |
| 6 | `partially_resolved_callers` | Category and table-level inputs exact; callers/save paths not fully traced. |
| 7 | `resolved_dead_in_shipping` | `CS_EVENT_060_00` absent (p59: DemoBuild always false, `T_SRS_G_NoGradient` present); do not alias to `CS_EVENT_060_01`. |
| 8 | `partially_resolved_handlers` | Execute handlers for PlayFamTrickCutIn/Preload/PlayFamFlipbook/PlaySearchFamAnim/PlayFamAnim/PreloadFamAnim recovered; BP bodies blocked. |
| 9 | `resolved_native_default_callers_partial` | Entry If defaults op Equal/rhs None + evaluator 0x144d91840 confirmed; cut-in request caller still untraced. |
| 10 | `resolved` | Trailing If defaults op Equal with Value=4, evaluator 0x144d91720/0x14448d300 → tableLevel==4 → trailing idle animation. |
| 11 | `blocked_engine_loop_default` | Loop flag written by PlayFamAnim (+0xc1), but 23/62 media DAs use UseMediaPlayerSetting; MP_MainGame_Fam_00/01 serialize no Loop. |
| 12 | `blocked_curve_runtime` | 6 curve assets/13 keys decoded in b17; BP_FamAnim_Timeline_C/DisplayTransform evaluation not recovered. |
| 13 | `resolved_routing_pixels_external` | PlayFamFlipbook path 0x144d6bde0 → 0x144d6bd30/0x144cf5940; frame data in b17, pixels external. |
| 14 | `blocked_movie_layer` | T_FAM_RULE_CUTIN fullscreen/chroma-key branch exact; native fullscreen movie layer handler not isolated. |
| 15 | `blocked_audio_payload` | Cut-in SoundCue selection mapped (single/combo thresholds); payloads not extracted. |
| 16 | `partial_self_test_only` | Same as gap 3: chooser rows/phase mapping data recovered, runtime execution pending. |
| 17 | `blocked_deck_template` | Duplicate of gap 5: deck template empty, runtime uses level lists. |
| 18 | `blocked_blueprint_rig` | PlayFamAnim manipulates animation object fields/vtable; BP_BT0000 rig, mouth/lipsync and DrinkerStatus not decoded. |
| 19 | `resolved_native_handlers` | NoVoice/KeepCamera/Preload handlers recovered (0x144d6a3b0/5d0/610/c830, 0x144d6c720); engine playback remains gap 2. |
| 20 | `partially_resolved_async_playback` | PlayFamTrickCutIn Execute 0x144d6c2b0 computes category, descriptor 0x144dce450, playback 0x144d58ca0, callback 0x144d6be80, returns false; blocking semantics vs async not observed (42 frames @24fps = 1.75s). |

Gaps 7, 10 and 19 are fully resolved; 9, 13 and 16 are resolved with noted
limits; the remaining gaps map to the 10 open blocker records below.

## 7. b17 trigger map (16 triggers)

Every trigger in `b17_trigger_map[]` maps to recovered functions; all 44
referenced VAs are either in `functions[]`, `wrapper_map[]` or direct call/jump
targets of those functions (probe check), and every VA lies in `.text`:

| Trigger | Kind | Recovered VAs / evidence | Status |
| --- | --- | --- | --- |
| Entry wait 0.33 s | script_wait | manifest `trick.entry_wait_seconds=0.33`; no dedicated native function | confirmed data, no native handler |
| Entry If FamTrickCutIn defaults | cutin_condition | `0x144d91840`, `0x144dce340`, `0x144df0ed0`, `0x144d61630` | confirmed |
| PlayFullscreenMovie T_FAM_RULE_CUTIN | movie | script branch recovered; native movie layer handler not traced | blocked (gap 14) |
| Switch SE Bottle/Rule/Card/Combo1/Combo2 | audio | SoundCue names + `FamTableLevel>=4` branch recovered | blocked payload (gap 4/15) |
| PlayFamTrickCutIn DA_FamTrickCutIn | command | `0x144d6c2b0`, `0x144484390`, `0x144dce450`, `0x144d58ca0`, `0x144d6be80` | partial (gap 20) |
| PreloadFamTrickCutIn | command | `0x144d6c8e0`, `0x144df1ad0`, `0x144dce450`, `0x144d590d0` | partial |
| PlayFamFlipbook PF_FAM_TRICK_TYPE-* | command | `0x144d6bde0`, `0x144d6bd30`, `0x144cf5940` | partial |
| PlaySearchFamAnim | command | `0x144d6c540`, `0x144d573c0` | partial |
| PlayFamAnim / NoVoice / KeepCamera | command | `0x144d6a3b0`, wrappers `0x144cdbb40/bb80/bd60/bcb0`, handlers `0x144d6a5d0/0x144d6b0a0/0x144d6a610/0x144d6c830` | resolved native, BP blocked |
| PreloadFamAnim | command | `0x144d6c720`, `0x144db02b0`, `0x144d6c610` | resolved native |
| Trailing If FamTableLevel Value=4 | cutin_condition | `0x144d91720`, `0x144e0b900`, `0x144e0add0`, `0x144e0aec0`, `0x144de6b00`, `0x14448d300`, `0x144d6a3b0` | confirmed |
| CT_MovieSource_Fam_V3 chooser | chooser | b17 143-vector self-test | blocked runtime execution (gap 3/16) |
| Media-backed Loop=UseMediaPlayerSetting | media | PlayFamAnim writes +0xc1/duration; 23/62 DAs unresolved | partial (gap 11) |
| Flipbook cut-ins 42f @24fps=1.75s | flipbook | `0x144d6bde0`, `0x144cf5940`; pixel payload external | partial (gap 13) |
| Skill selection/activation | skill_runtime | `0x144df6c00/6270/35a0/3e30`, `0x144deb9c0/9f0`, `0x144dcef70/5f0/fc0` | resolved native, BP effects blocked |
| DA_FamSkillItem_Deck (20 empty slots) | deck | template-only asset | blocked (gap 5/17) |

## 8. Test vectors

`test_vectors` contains 136 vectors across 14 groups, all executed by the probe
through `tools/gameplay/fam_runtime_model.py`:

| Group | Count | Covers |
| --- | ---: | --- |
| `eligibility` | 13 | special-drink counting, draw-only exclusion, DrinkID requirements, alcohol percent, ignore flag |
| `weight_scaling` | 10 | modes 0/1/2/3, zero/over max, threshold edge |
| `combine_categories` | 23 | single/paired categories, None handling, high-category fallback |
| `compare_op` | 28 | 6 ops + invalid op, 64-bit and 32-bit width cases |
| `cutin_evaluate` | 5 | FamTrickCutIn evaluator and script branch (fullscreen iff category 0) |
| `table_level_evaluate` | 5 | ops and null-context false path |
| `weighted_pick` | 7 | RNG state transitions, difficulty-scaled vs raw fallback, zero-weight null |
| `gauge` | 6 | add/overflow/set/reset carry/is_full/zero max broadcast trace |
| `blessing` | 8 | count cap 16, doubling clamp ±99, flags mask, skip_applied, owner mismatch |
| `blessed_alcohol` | 4 | unclamped 32-bit wrapping shift and applied offset |
| `cost_scaler` | 9 | price/multiplier scaling, NaN/negative defaults, 600M clamp |
| `change_cost` | 5 | cached/lookup combo cost vs base escalation, clamp |
| `reroll_cost` | 6 | epoch cache, free count, multiplier scaling |
| `selector` | 7 | single picks, forced/chance combo success/fail, hard ignore, random-pair fallback |

Selector fixture: six items with weights 1.0/1.0/1.0/1.5/0.5/1.0 (item 6 uses
mode-1 weight scaling and 50% alcohol requirement) and one explicit combo
(item 1 + partner 3, weight 1.0, change cost 210); the `random_pair_combo`
vector uses a `bRandomPair` combo instead. All 136 vectors pass.

## 9. Open blockers and next probes

`open_blockers[]` groups the open gaps into 10 records, each with
`gap_indices`, `detail` and `next_probe`:

| Blocker | Gaps | Next probe |
| --- | --- | --- |
| `blueprint_bodies` | 1, 8 | Dump IoStore package bytecode or trace PC/PS4 runtime for BP_BT0000/GA_MainGame_*/GA_FamSkillEffect_*/animation BPs/widgets. |
| `engine_media_flipbook` | 2 | Trace helpers `0x144cf5940`, `0x144d58ca0`, `0x144d590d0` and vtable +0x2e8/+0x2a0; run PS4 test. |
| `chooser_execution` | 3, 16 | Execute `CT_MovieSource_Fam_V3` on PS4 and compare 143 vectors. |
| `audio_voice` | 4, 15 | Extract SoundCue/Wave assets and decode voice subsystem. |
| `deck_source` | 5, 17 | Trace `BCS_SkillItemDeckDataAsset` users. |
| `callers_save` | 6, 9 | Xref cut-in request/PlayFamTrickCutIn callers and save fields. |
| `periodic_animation_loop_curves` | 11, 12 | Inspect MP_MainGame_Fam_00/01 and FRichCurve xrefs. |
| `fullscreen_movie_layer` | 14 | Xref PlayFullscreenMovie handler and `T_FAM_RULE_CUTIN`; verify chroma-key on PS4/d11. |
| `blueprint_rig_lipsync` | 18 | Dump BP_BT0000/DrinkerStatus functions and mouth-table playback callers. |
| `blocking_timing` | 20 | Trace callback `0x144d6be80` and sequence scheduler timing. |

No PS4 hardware or Unreal runtime execution is claimed for any of these; the
recovered rules are static native/data evidence plus deterministic model tests.

## 10. Verification summary

`python tools/gameplay/fam_recovery_probe.py` result:

- `checks=530/530 failed=0`; committed report bytes 112,744, sha256
  `093f2e7ecafb2114be39c332cc0d5afdb0ce761aeca984296e6704caee621007`.
- `native functions=73 bytes=22050 wrappers=33 class_table=109 vas_mapped=158`.
- `data sources=11 gaps=20 blockers=10 cutins=9`.
- `vectors=136/136 groups=14`, `recovered_sha256=cd39ced13bc5c26ed248797dcca064a42fcd7532c30b2a8f3abff810648f34e8`.
- Two consecutive `--write` runs produce byte-identical reports; default mode
  compares against the committed report and fails if stale.
