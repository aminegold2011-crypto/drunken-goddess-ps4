# Gameplay DataAsset field catalog (p58)

Schema-level catalog of every gameplay DataAsset class/asset, DataTable, row struct, referenced struct/enum, serialized values, value ranges, default-recovery status, and cross-links to exe reflection/native anchors, FText UI strings, referenced packages and EventScripts.

Generated deterministically by `tools/gameplay/build_dataasset_catalog.py` from `analysis/gameplay/dataasset_schema.json` (CUE4Parse usmap dump of the shipping exe), `analysis/gameplay/extracted/*` and existing gameplay analysis. Verify with `python tools/gameplay/verify_dataasset_catalog.py`.

## 1. Summary

| Metric | Value |
| --- | --- |
| Schema types / enums dumped (usmap) | 674 / 66 |
| Cataloged DataAsset classes (with extracted assets / schema-only) | 25 (24 / 1) |
| Extracted asset instances cataloged (with serialized props) | 235 (232) |
| Inventory DataAsset-like records covered (class / DataTable / excluded) | 406 (237 / 3 / 166) |
| Class field entries (unique declared) — serialized observed / never serialized | 283 (260) — 159 / 124 |
| Class field semantics counts (confirmed / partial / hypothesis / unknown) | 48 / 95 / 3 / 137 |
| Class fields requiring CDO-default probe (bool defaults inferred from serialization) | 198 (17) |
| DataTables / rows / row fields | 3 / 1384 / 14 |
| Referenced structs (BCS) / enums | 42 (30) / 16 |
| FText references resolved / unresolved (unique keys) | 376 / 3 (340) |
| Asset references resolved in package index / unresolved | 759 / 1 |
| EventScript references | 44 |
| Semantic unknowns listed / default probes | 235 / 198 |

### Evidence conventions

- **confirmed**: explicitly verified from extracted values and/or existing gameplay docs/analysis cited on the field
- **partial**: role/type/values known or referenced by docs, but full runtime rule not verified in p58
- **hypothesis**: name/indirect evidence only; must not be treated as ported logic
- **unknown**: no runtime-semantics evidence; next_probe mandatory
- **defaults**: usmap and extracted JSON do not store CDO defaults. Only serialized values are confirmed; properties omitted in an asset equal the class CDO default under UE delta serialization. For bool properties serialized with only one polarity and omitted elsewhere, the opposite polarity is labelled inferred_from_delta_serialization_not_disassembled (not disassembled); all other omitted defaults are unrecovered unless a cited doc states them.
- **native_anchors**: addresses and field offsets under native_anchors, native_field_offsets and cross_links.native_anchors are peer-reported from fleet chat (p39/p07/p08/p72/p41) and were NOT independently re-disassembled by p58; reflected offsets marked inferred are peer inference, not disassembly; reflection addresses come from locally extracted analysis/gameplay/classes.json.

## 2. DataAsset classes

### `BCS_AbilitySet`

- assets extracted **1** (inventory 1) · fields **1** (own 1, super `PrimaryDataAsset`) · source `data/character_setup.json`
- reflection: registration_func_va=0x144cc7730, class_slot_va=0x148afa080, record_file_offset=0x7841610, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `Data_AbilitySet_Player`
- assets: `Data_AbilitySet_Player`

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `GrantedGameplayAbilities` | `TArray<BCS_AbilitySet_GameplayAbility>` | `BCS_AbilitySet` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |

Follow-up probes:
- `BCS_AbilitySet.GrantedGameplayAbilities` [unknown]: Recover CDO default and semantics for BCS_AbilitySet.GrantedGameplayAbilities: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.

### `BCS_BartenderSelectGlassAlgorithmDataAsset`

- assets extracted **1** (inventory 1) · fields **6** (own 6, super `DataAsset`) · source `data/character_setup.json`
- reflection: registration_func_va=0x144cc37d0, class_slot_va=0x148afa5a8, record_file_offset=0x7849f90, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `DA_Fam_SelectGrassAlgorithm`
- assets: `DA_Fam_SelectGrassAlgorithm`

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `AmarettoPickChance` | `float32` | `BCS_BartenderSelectGlassAlgorithmDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 1 | `CenterGlassLowDegreePickChance` | `float32` | `BCS_BartenderSelectGlassAlgorithmDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 2 | `CenterGlassDegreeThreshold` | `int32` | `BCS_BartenderSelectGlassAlgorithmDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 3 | `PlayerIntoxicationThreshold` | `int32` | `BCS_BartenderSelectGlassAlgorithmDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 4 | `FamLimitMargin` | `int32` | `BCS_BartenderSelectGlassAlgorithmDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 5 | `FamLimitPercentThreshold` | `float32` | `BCS_BartenderSelectGlassAlgorithmDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |

Follow-up probes:
- `BCS_BartenderSelectGlassAlgorithmDataAsset.AmarettoPickChance` [unknown]: Recover CDO default and semantics for BCS_BartenderSelectGlassAlgorithmDataAsset.AmarettoPickChance: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_BartenderSelectGlassAlgorithmDataAsset.CenterGlassLowDegreePickChance` [unknown]: Recover CDO default and semantics for BCS_BartenderSelectGlassAlgorithmDataAsset.CenterGlassLowDegreePickChance: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_BartenderSelectGlassAlgorithmDataAsset.CenterGlassDegreeThreshold` [unknown]: Recover CDO default and semantics for BCS_BartenderSelectGlassAlgorithmDataAsset.CenterGlassDegreeThreshold: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_BartenderSelectGlassAlgorithmDataAsset.PlayerIntoxicationThreshold` [unknown]: Recover CDO default and semantics for BCS_BartenderSelectGlassAlgorithmDataAsset.PlayerIntoxicationThreshold: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_BartenderSelectGlassAlgorithmDataAsset.FamLimitMargin` [unknown]: Recover CDO default and semantics for BCS_BartenderSelectGlassAlgorithmDataAsset.FamLimitMargin: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_BartenderSelectGlassAlgorithmDataAsset.FamLimitPercentThreshold` [unknown]: Recover CDO default and semantics for BCS_BartenderSelectGlassAlgorithmDataAsset.FamLimitPercentThreshold: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.

### `BCS_ChobiAssetTable`

- assets extracted **1** (inventory 1) · fields **2** (own 2, super `DataAsset`) · source `data/chobi_asset_table.json`
- reflection: registration_func_va=0x144cbefb0, class_slot_va=0x148afa560, record_file_offset=0x7849be8, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `DA_ChobiAssetTable`
- assets: `DA_ChobiAssetTable`

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `Assets` | `TMap<GameplayTag, TSoftObjectPtr>` | `BCS_ChobiAssetTable` | 1 | 0 | entries=9; key={}; value=refs=9, distinct=9 [PF_FAM_CHEERS_A_TYPEA,T2DArray_Player_Cheer,T_Comic_Test_00,NS_Firefly_Fam] | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 1 | `ResolvedAssets` | `TMap<GameplayTag, UObject*>` | `BCS_ChobiAssetTable` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |

Follow-up probes:
- `BCS_ChobiAssetTable.Assets` [unknown]: Recover runtime semantics for BCS_ChobiAssetTable.Assets: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_ChobiAssetTable.ResolvedAssets` [unknown]: Recover CDO default and semantics for BCS_ChobiAssetTable.ResolvedAssets: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.

### `BCS_DrinkDataAsset`

- assets extracted **12** (inventory 12) · fields **19** (own 19, super `DataAsset`) · source `data/drinks.json`
- reflection: registration_func_va=0x144cecea0, class_slot_va=0x148afce60, record_file_offset=0x78b1fe0, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `DA_Drink_0010`, `DA_Drink_0020`, `DA_Drink_0030`, `DA_Drink_0040`, `DA_Drink_0050`, `DA_Drink_0060`, `DA_Drink_0070`, `DA_Drink_0080`, `DA_Drink_0090`, `DA_Drink_0100`, `DA_Drink_0110`, `DA_Drink_0120`
- native anchors: ufunction_table table 0x1478beb10: GetAdditionalSkills=0x144cf76f0, GetAdditionalSkillRandom=0x144cf7650, GetBlessingMultiplier=0x144cf78f0, HasAdditionalSkill=0x144cf8a40, PlayEffects=0x144cf9910, ResetToDefault=0x144cf9fe0 [agent-9 (p39, delivered f58d43e), provisional]
- native field offsets (peer-reported provisional, not re-disassembled by p58): `bIsEnabled`=0x30; `DrinkID`=0x34; `DrinkName`=0x38; `bIsSpecial`=0x48; `bDrawOnlyByTransform`=0x49; `Alcohol`=0x4c; `FinalAlcohol`=0x50; `bIgnorePerGlassAlcoholEffects`=0x54; `ResultAlcohol`=0x58; `TP`=0x5c; `bAlcoholFollowsBartender`=0x60; `Icon`=0x68; `Description`=0x70; `Effects`=0x80; `AdditionalSkills`=0x90; `AdditionalSpecialSkill`=0xa0; `ID`=0xa8; `AppliedBlessingCount`=0xac; `DefaultAlcohol`=0xb0
- assets: `DA_Drink_0010`, `DA_Drink_0020`, `DA_Drink_0030`, `DA_Drink_0040`, `DA_Drink_0050`, `DA_Drink_0060`, `DA_Drink_0070`, `DA_Drink_0080`, `DA_Drink_0090`, `DA_Drink_0100`, `DA_Drink_0110`, `DA_Drink_0120`

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `bIsEnabled` | `bool` | `BCS_DrinkDataAsset` | 0 | 12 | — | unrecovered (never serialized) | unknown — Bool flag; omitted in all 12 extracted drink assets. Candidate default-constructor callback 0x144cefce0 (registration 0x144cecea0) writes b… |
| 1 | `DrinkID` | `int32` | `BCS_DrinkDataAsset` | 12 | 0 | distinct=12, values=10,20,30,40,50,60,70,80,90,100,110,120 | serialized in all | confirmed — Integer drink identifier; 12 distinct values 10..120 in steps of 10 across all extracted drinks. |
| 2 | `DrinkName` | `FText` | `BCS_DrinkDataAsset` | 12 | 0 | keys=12: SYS_02BOT_100_00, SYS_02BOT_10_00, SYS_02BOT_110_00, SYS_02BOT_120_00 | serialized in all | confirmed — Localized FText display name (DA_LocalizeTextData_Drink keys SYS_02BOT_NN_00); all 12 keys resolve in en/ja and the other 13 languages. |
| 3 | `bIsSpecial` | `bool` | `BCS_DrinkDataAsset` | 8 | 4 | true=8, false=0 | inferred false (serialization) | partial — Serialized only when true (8/12 drinks); likely marks the special-drink category, but the draw/usage consumer is not verified in p58. |
| 4 | `bDrawOnlyByTransform` | `bool` | `BCS_DrinkDataAsset` | 3 | 9 | true=3, false=0 | inferred false (serialization) | hypothesis — Serialized true on 3/12 drinks. Name suggests the drink is excluded from normal draws and only produced by DrinkTransformRules; consumer no… |
| 5 | `Alcohol` | `int32` | `BCS_DrinkDataAsset` | 12 | 0 | distinct=4, values=-3,1,5,9 | serialized in all | partial — Serialized alcohol value on all 12 drinks; observed values -3, 1, 5, 9. Bar runtime use is covered by docs/gameplay/bar_runtime.md and p04/… |
| 6 | `FinalAlcohol` | `int32` | `BCS_DrinkDataAsset` | 0 | 12 | — | unrecovered (never serialized) | partial — Named by WB_MainGame_DrinkResult (with Bartender ResultAlcohol/FinalAlcohol) in scoring docs; never serialized in the 12 drink assets, so r… |
| 7 | `bIgnorePerGlassAlcoholEffects` | `bool` | `BCS_DrinkDataAsset` | 1 | 11 | true=1, false=0 | inferred false (serialization) | hypothesis — Serialized true on 1/12 drinks; name suggests per-glass alcohol effects are skipped for this drink; consumer unverified in p58. |
| 8 | `ResultAlcohol` | `int32` | `BCS_DrinkDataAsset` | 0 | 12 | — | unrecovered (never serialized) | partial — Referenced by WB_MainGame_DrinkResult alongside FinalAlcohol; never serialized in the 12 drink assets (likely runtime/transient result), CD… |
| 9 | `TP` | `int32` | `BCS_DrinkDataAsset` | 11 | 1 | distinct=3, values=1,2,3 | unrecovered where omitted | partial — Serialized int on 11/12 drinks (1 asset omits it); observed values 1, 2, 3. Meaning of TP not documented in repo analysis. |
| 10 | `bAlcoholFollowsBartender` | `bool` | `BCS_DrinkDataAsset` | 1 | 11 | true=1, false=0 | inferred false (serialization) | hypothesis — Serialized true on 1/12 drinks; name suggests the served drink's alcohol follows the bartender's value; unverified. |
| 11 | `Icon` | `UObject*` | `BCS_DrinkDataAsset` | 12 | 0 | refs=12, distinct=12 [T_BOTTLE_I_00_Hellmouth_010,T_BOTTLE_I_00_Hellquila_020,T_BOTTLE_I_01_Asmoretto_070,T_BOTTLE_I_01_Astarquila_120] | serialized in all | confirmed — Soft-object texture reference; 12 distinct DA_Bottle texture paths, each present in the cooked package index. |
| 12 | `Description` | `FText` | `BCS_DrinkDataAsset` | 0 | 12 | — | unrecovered (never serialized) | unknown — Declared FText; omitted in all 12 extracted drink assets. Likely localized description but neither text key nor default is observed. |
| 13 | `Effects` | `TArray<UObject*>` | `BCS_DrinkDataAsset` | 0 | 12 | — | unrecovered (never serialized) | unknown — Declared TArray<UObject*>; omitted in all 12 extracted drink assets. Beta/legacy per-drink effect objects are not present in extracted payl… |
| 14 | `AdditionalSkills` | `TArray<BCS_WeightedAdditionalSkill>` | `BCS_DrinkDataAsset` | 12 | 0 | len 3..3 (36 elems); {Skill=refs=36, distinct=3; Weight=distinct=3, values=10,20,70} | serialized in all | confirmed — Weighted additional-skill list, 3 entries on all 12 drinks; each entry is BCS_WeightedAdditionalSkill {Skill -> DA_SkillItemV2_* asset, Wei… |
| 15 | `AdditionalSpecialSkill` | `UObject*` | `BCS_DrinkDataAsset` | 7 | 5 | refs=7, distinct=7 [DA_SkillItemV2_0004,DA_SkillItemV2_0005,DA_SkillItemV2_0006,DA_SkillItemV2_0007] | unrecovered where omitted | partial — Optional ref to a special skill item, serialized on 7/12 drinks; native GetAdditionalSkillRandom (p39, 0x144cf7650) is the likely selector … |
| 16 | `ID` | `int32` | `BCS_DrinkDataAsset` | 0 | 12 | — | unrecovered (never serialized) | unknown — Declared int32 (IntProperty); omitted in all 12 extracted drink assets; distinct from integer DrinkID. Semantics/default unrecovered. |
| 17 | `AppliedBlessingCount` | `int32` | `BCS_DrinkDataAsset` | 0 | 12 | — | unrecovered (never serialized) | unknown — Declared int; omitted in all 12 extracted drink assets. Possibly counts applied blessings at runtime; default unrecovered. |
| 18 | `DefaultAlcohol` | `int32` | `BCS_DrinkDataAsset` | 0 | 12 | — | unrecovered (never serialized) | unknown — Declared int; omitted in all 12 extracted drink assets; default and runtime use unrecovered. |

Follow-up probes:
- `BCS_DrinkDataAsset.bIsEnabled` [unknown]: Dump CDO / disassemble callback 0x144cefce0 (registration 0x144cecea0) and map [rbx+0x30]=1 to property offset via UE reflection layout (usmap has no offsets); confirm whether this property defaults true.
- `BCS_DrinkDataAsset.bIsSpecial` [partial]: Recover runtime semantics for BCS_DrinkDataAsset.bIsSpecial: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_DrinkDataAsset.bDrawOnlyByTransform` [hypothesis]: Recover runtime semantics for BCS_DrinkDataAsset.bDrawOnlyByTransform: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_DrinkDataAsset.Alcohol` [partial]: Recover runtime semantics for BCS_DrinkDataAsset.Alcohol: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_DrinkDataAsset.FinalAlcohol` [partial]: Disassemble BCS_DrinkDataAsset getters and WB_MainGame_DrinkResult native calls to find where FinalAlcohol is computed/stored (constructor callback 0x144cefce0 initialises fields; offset map pending).
- `BCS_DrinkDataAsset.bIgnorePerGlassAlcoholEffects` [hypothesis]: Recover runtime semantics for BCS_DrinkDataAsset.bIgnorePerGlassAlcoholEffects: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_DrinkDataAsset.ResultAlcohol` [partial]: Disassemble BCS_DrinkDataAsset getters and WB_MainGame_DrinkResult native calls to locate ResultAlcohol writes/reads.
- `BCS_DrinkDataAsset.TP` [partial]: Recover runtime semantics for BCS_DrinkDataAsset.TP: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_DrinkDataAsset.bAlcoholFollowsBartender` [hypothesis]: Recover runtime semantics for BCS_DrinkDataAsset.bAlcoholFollowsBartender: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_DrinkDataAsset.Description` [unknown]: Recover CDO default via __DefaultConstructor/CDO dump; xref FText reader in drink UI widgets.
- `BCS_DrinkDataAsset.Effects` [unknown]: Inspect constructor callback 0x144cefce0 initialisation and xref PlayEffects (0x144cf9910, p39) to determine element class and runtime use.
- `BCS_DrinkDataAsset.AdditionalSpecialSkill` [partial]: Recover runtime semantics for BCS_DrinkDataAsset.AdditionalSpecialSkill: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_DrinkDataAsset.ID` [unknown]: Recover CDO default via __DefaultConstructor/CDO dump; xref FName ID reader to distinguish from integer DrinkID.
- `BCS_DrinkDataAsset.AppliedBlessingCount` [unknown]: Recover CDO default via __DefaultConstructor/CDO dump; xref GetBlessingMultiplier (0x144cf78f0, p39) for reader/writer.
- `BCS_DrinkDataAsset.DefaultAlcohol` [unknown]: Recover CDO default via __DefaultConstructor/CDO dump; xref reader in BCS_DrinkerStatusComponent.Drink (0x144cf70e0, p39).

### `BCS_DrinkDeckTemplateDataAsset`

- assets extracted **4** (inventory 4) · fields **3** (own 3, super `DataAsset`) · source `data/deck_templates.json`
- reflection: registration_func_va=0x144ced830, class_slot_va=0x148afcf20, record_file_offset=0x78b3608, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `DA_DeckTemplate00`, `DA_DeckTemplate01`, `DA_DeckTemplate02`, `DA_DeckTemplate03`
- assets: `DA_DeckTemplate00`, `DA_DeckTemplate01`, `DA_DeckTemplate02`, `DA_DeckTemplate03`

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `Rate` | `int32` | `BCS_DrinkDeckTemplateDataAsset` | 2 | 2 | distinct=2, values=40,60 | unrecovered where omitted | partial — Integer deck-template rate serialized as 60 (template00) and 40 (template01); omitted in templates 02 and 03 (CDO default unrecovered). Con… |
| 1 | `StrongDrinkCount` | `int32` | `BCS_DrinkDeckTemplateDataAsset` | 4 | 0 | distinct=4, values=3,4,5,6 | serialized in all | partial — Strong-drink count serialized on all 4 templates (3,4,5,6); deck composition input; consumer not traced in p58. |
| 2 | `WeakDrinkCount` | `int32` | `BCS_DrinkDeckTemplateDataAsset` | 3 | 1 | distinct=3, values=1,2,3 | unrecovered where omitted | partial — Weak-drink count serialized 3/2/1 on templates 00..02; omitted on template03 (docs renders 03 as 6S/0W, implying CDO default 0, not disasse… |

Follow-up probes:
- `BCS_DrinkDeckTemplateDataAsset.Rate` [partial]: Recover CDO default from BCS_DrinkDeckTemplateDataAsset __DefaultConstructor/CDO dump; xref reader in BCS_MainGameSubsystem.InitDrinkDeckTemplates (0x144d23480, p39 provisional).
- `BCS_DrinkDeckTemplateDataAsset.StrongDrinkCount` [partial]: Recover runtime semantics for BCS_DrinkDeckTemplateDataAsset.StrongDrinkCount: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_DrinkDeckTemplateDataAsset.WeakDrinkCount` [partial]: Recover CDO default (expected 0 for DA_DeckTemplate03 per docs) from __DefaultConstructor/CDO dump; xref reader in InitDrinkDeckTemplates (0x144d23480).

### `BCS_DrinkerDataAsset`

- assets extracted **2** (inventory 2) · fields **6** (own 6, super `PrimaryDataAsset`) · source `data/characters.json`
- reflection: registration_func_va=0x144ced6f0, class_slot_va=0x148afcf80, record_file_offset=0x78b4360, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `Data_Initialize_Fam`, `Data_Initialize_Player`
- assets: `Data_Initialize_Fam`, `Data_Initialize_Player`

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `AlcoholMax` | `int32` | `BCS_DrinkerDataAsset` | 2 | 0 | distinct=1, values=13 | serialized in all | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [save_schema.md#L250, save_schema.md#L331] |
| 1 | `LevelUpThreshold` | `int32` | `BCS_DrinkerDataAsset` | 1 | 1 | distinct=1, values=4 | unrecovered where omitted | unknown — Serialized field; runtime semantics not recovered. |
| 2 | `LevelUpThresholdOffset` | `Int32Interval` | `BCS_DrinkerDataAsset` | 1 | 1 | {Min=distinct=1, values=1; Max=distinct=1, values=2} | unrecovered where omitted | unknown — Serialized field; runtime semantics not recovered. |
| 3 | `AbilitySets` | `TArray<UObject*>` | `BCS_DrinkerDataAsset` | 1 | 1 | len 1..1 (1 elems); refs=1, distinct=1 [Data_AbilitySet_Player] | unrecovered where omitted | unknown — Serialized field; runtime semantics not recovered. |
| 4 | `TagRelationshipMapping` | `UObject*` | `BCS_DrinkerDataAsset` | 0 | 2 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 5 | `InputConfig` | `UObject*` | `BCS_DrinkerDataAsset` | 1 | 1 | refs=1, distinct=1 [Data_InputConfig_Player] | unrecovered where omitted | unknown — Serialized field; runtime semantics not recovered. |

Follow-up probes:
- `BCS_DrinkerDataAsset.AlcoholMax` [partial]: Recover runtime semantics for BCS_DrinkerDataAsset.AlcoholMax: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_DrinkerDataAsset.LevelUpThreshold` [unknown]: Recover runtime semantics for BCS_DrinkerDataAsset.LevelUpThreshold: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_DrinkerDataAsset.LevelUpThresholdOffset` [unknown]: Recover runtime semantics for BCS_DrinkerDataAsset.LevelUpThresholdOffset: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_DrinkerDataAsset.AbilitySets` [unknown]: Recover runtime semantics for BCS_DrinkerDataAsset.AbilitySets: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_DrinkerDataAsset.TagRelationshipMapping` [unknown]: Recover CDO default and semantics for BCS_DrinkerDataAsset.TagRelationshipMapping: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_DrinkerDataAsset.InputConfig` [unknown]: Recover runtime semantics for BCS_DrinkerDataAsset.InputConfig: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.

### `BCS_EventScriptDataAsset`

- assets extracted **1** (inventory 1) · fields **2** (own 2, super `DataAsset`) · source `event_scripts/script_assets.json`
- reflection: registration_func_va=0x144ce4c20, class_slot_va=0x148afc410, record_file_offset=0x789d930, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `DA_EventScript_FamAnim_Drink_Strong`
- assets: `DA_EventScript_FamAnim_Drink_Strong`

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `Description` | `FText` | `BCS_EventScriptDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 1 | `Commands` | `TArray<UObject*>` | `BCS_EventScriptDataAsset` | 1 | 0 | len 1..1 (1 elems); refs=0, distinct=0 [] | serialized in all | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [story_bundle.md#L192, story_bundle.md#L220] |

Follow-up probes:
- `BCS_EventScriptDataAsset.Description` [unknown]: Recover CDO default and semantics for BCS_EventScriptDataAsset.Description: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_EventScriptDataAsset.Commands` [partial]: Recover runtime semantics for BCS_EventScriptDataAsset.Commands: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.

### `BCS_FamAnimationDataAsset`

- assets extracted **83** (inventory 83) · fields **4** (own 4, super `DataAsset`) · source `data/fam_animations.json`, `ui/comic_movies.json`
- reflection: registration_func_va=0x144ce4430, class_slot_va=0x148afc908, record_file_offset=0x78a71d0, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `DA_ComicMovie_Corrido`, `DA_ComicMovie_EV010_090`, `DA_ComicMovie_EV030_030`, `DA_ComicMovie_Painful`, `DA_ComicMovie_PlayerBloodVomit`, `DA_ComicMovie_PukeyCorrido`, `DA_ComicMovie_SpecialArt000`, `DA_ComicMovie_SpecialArt010`, `DA_ComicMovie_SpecialArt020`, `DA_ComicMovie_SpecialArt030`, `DA_ComicMovie_Title`, `DA_FamAnim_Event_010_00`
- assets (83): `DA_ComicMovie_Corrido`, `DA_ComicMovie_EV010_090`, `DA_ComicMovie_EV030_030`, `DA_ComicMovie_Painful`, `DA_ComicMovie_PlayerBloodVomit`, `DA_ComicMovie_PukeyCorrido`, `DA_ComicMovie_SpecialArt000`, `DA_ComicMovie_SpecialArt010`, … (75 more, full list in JSON)

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `FamAnimationData` | `InstancedStruct` | `BCS_FamAnimationDataAsset` | 83 | 0 | struct InstancedStruct | serialized in all | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [search_mode.md#L397] |
| 1 | `AnimationObjects` | `TArray<UObject*>` | `BCS_FamAnimationDataAsset` | 12 | 71 | len 1..3 (16 elems); refs=0, distinct=0 [] | unrecovered where omitted | unknown — Serialized field; runtime semantics not recovered. |
| 2 | `Script` | `UObject*` | `BCS_FamAnimationDataAsset` | 9 | 74 | refs=9, distinct=9 [CS_EVENT_010_01,CS_FamAnim_Drink_Final_C_00,CS_FamAnim_Drink_Strong_A_00,CS_FamAnim_Drink_Strong_B_00] | unrecovered where omitted | unknown — Serialized field; runtime semantics not recovered. |
| 3 | `ScriptArgs` | `CBS_ScriptArgs` | `BCS_FamAnimationDataAsset` | 0 | 83 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |

Follow-up probes:
- `BCS_FamAnimationDataAsset.FamAnimationData` [partial]: Recover runtime semantics for BCS_FamAnimationDataAsset.FamAnimationData: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_FamAnimationDataAsset.AnimationObjects` [unknown]: Recover runtime semantics for BCS_FamAnimationDataAsset.AnimationObjects: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_FamAnimationDataAsset.Script` [unknown]: Recover runtime semantics for BCS_FamAnimationDataAsset.Script: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_FamAnimationDataAsset.ScriptArgs` [unknown]: Recover CDO default and semantics for BCS_FamAnimationDataAsset.ScriptArgs: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.

### `BCS_FamMouthDataAsset`

- assets extracted **1** (inventory 1) · fields **7** (own 7, super `DataAsset`) · source `data/fam_mouth_table.json`
- reflection: registration_func_va=0x144ce5030, class_slot_va=0x148afc8f0, record_file_offset=0x78a6dd8, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `DA_FamMouthTable`
- assets: `DA_FamMouthTable`

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `Clips` | `TArray<BCS_FamMouthClip>` | `BCS_FamMouthDataAsset` | 1 | 0 | len 11..11 (11 elems); {ClipName=distinct=11: CHEERS_A_TYPEA_Still,STANDBY_A_TYPEA_01,STANDBY_A_TYPEA_02,STANDBY_A_TYPEA_03,STANDBY_A_TYPEA_04,STANDBY_A_TYPEA_… | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 1 | `SmallOpenThreshold` | `float32` | `BCS_FamMouthDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 2 | `SmallCloseThreshold` | `float32` | `BCS_FamMouthDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 3 | `LargeOpenThreshold` | `float32` | `BCS_FamMouthDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 4 | `LargeCloseThreshold` | `float32` | `BCS_FamMouthDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 5 | `MinHoldSeconds` | `float32` | `BCS_FamMouthDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 6 | `AudioTimeOffsetSeconds` | `float32` | `BCS_FamMouthDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |

Follow-up probes:
- `BCS_FamMouthDataAsset.Clips` [unknown]: Recover runtime semantics for BCS_FamMouthDataAsset.Clips: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_FamMouthDataAsset.SmallOpenThreshold` [unknown]: Recover CDO default and semantics for BCS_FamMouthDataAsset.SmallOpenThreshold: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_FamMouthDataAsset.SmallCloseThreshold` [unknown]: Recover CDO default and semantics for BCS_FamMouthDataAsset.SmallCloseThreshold: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_FamMouthDataAsset.LargeOpenThreshold` [unknown]: Recover CDO default and semantics for BCS_FamMouthDataAsset.LargeOpenThreshold: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_FamMouthDataAsset.LargeCloseThreshold` [unknown]: Recover CDO default and semantics for BCS_FamMouthDataAsset.LargeCloseThreshold: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_FamMouthDataAsset.MinHoldSeconds` [unknown]: Recover CDO default and semantics for BCS_FamMouthDataAsset.MinHoldSeconds: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_FamMouthDataAsset.AudioTimeOffsetSeconds` [unknown]: Recover CDO default and semantics for BCS_FamMouthDataAsset.AudioTimeOffsetSeconds: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.

### `BCS_FamSkillItemDataAsset`

- assets extracted **19** (inventory 19) · fields **27** (own 4, super `BCS_SkillItemDataAsset`) · source `data/fam_skills.json`
- reflection: registration_func_va=0x144cfc2d0, class_slot_va=0x148afdc38, record_file_offset=0x78da6c0, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `DA_FamSkillItem_0001`, `DA_FamSkillItem_0002`, `DA_FamSkillItem_0003`, `DA_FamSkillItem_0004`, `DA_FamSkillItem_0005`, `DA_FamSkillItem_0006`, `DA_FamSkillItem_0007`, `DA_FamSkillItem_0008`, `DA_FamSkillItem_0009`, `DA_FamSkillItem_0010`, `DA_FamSkillItem_0011`, `DA_FamSkillItem_0012`
- native field offsets (peer-reported provisional, not re-disassembled by p58): `RequiredUnlockedSpecialDrinkCount`=0x138; `RequiredUnlockedDrinks`=0x140/0x148 [two offsets as reported; element stride 0x28]; `RequiredFamAlcoholPercent`=0x150; `CutInCategory`=0x154 (inferred) [inferred by p08]
- assets: `DA_FamSkillItem_0001`, `DA_FamSkillItem_0002`, `DA_FamSkillItem_0003`, `DA_FamSkillItem_0004`, `DA_FamSkillItem_0005`, `DA_FamSkillItem_0006`, `DA_FamSkillItem_0007`, `DA_FamSkillItem_0008`, `DA_FamSkillItem_0009`, `DA_FamSkillItem_0010`, `DA_FamSkillItem_0011`, `DA_FamSkillItem_0012`, `DA_FamSkillItem_0013`, `DA_FamSkillItem_0014`, `DA_FamSkillItem_0015`, `DA_FamSkillItem_0016`, `DA_FamSkillItem_0017`, `DA_FamSkillItem_0018`, `DA_FamSkillItem_0019`

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `bIsEnabled` | `bool` | `BCS_SkillItemDataAsset` | 3 | 16 | true=0, false=3 | inferred true (serialization) | partial — Serialized false on 3 legacy assets (DA_SkillItem_0006..0008); omitted on the other 18. Likely an enable flag with CDO default true, but de… |
| 1 | `bIsSpecial` | `bool` | `BCS_SkillItemDataAsset` | 0 | 19 | — | unrecovered (never serialized) | partial — Serialized true on 18/21 skill items; likely special-item classification used by draw/UI logic; consumer not traced in p58. |
| 2 | `SkillItemID` | `int32` | `BCS_SkillItemDataAsset` | 19 | 0 | distinct=19, values=1,2,3,4,5,6,7,8,9,10,11,12… | serialized in all | confirmed — Integer skill-item identity: V2 active 1..10, buff/debuff 101..104/201..204, legacy key items 6..8 (as observed across the 21 assets); used… |
| 3 | `ItemName` | `FText` | `BCS_SkillItemDataAsset` | 19 | 0 | keys=19: SYS_01RUL_01_00, SYS_01RUL_02_00, SYS_01RUL_03_00, SYS_01RUL_04_00… | serialized in all | confirmed — FText display name: 18 V2 items reference DA_LocalizeTextData_Trick keys (all resolve, 15 languages); the 3 legacy items DA_SkillItem_0006.… |
| 4 | `Icon` | `UObject*` | `BCS_SkillItemDataAsset` | 19 | 0 | refs=19, distinct=9 [T_Bowl01_C,RuleIcon_01,RuleIcon_02,RuleIcon_03] | serialized in all | confirmed — Soft-object icon texture reference; present on all 21 assets and all targets present in the package index. |
| 5 | `DescriptionImage` | `TSoftObjectPtr` | `BCS_SkillItemDataAsset` | 0 | 19 | — | unrecovered (never serialized) | partial — Optional soft-object texture (glass/bottle illustration) serialized on 10/21 assets; UI consumer not verified in p58. |
| 6 | `DescriptionImageScale` | `float32` | `BCS_SkillItemDataAsset` | 0 | 19 | — | unrecovered (never serialized) | partial — Float scale serialized as 0.68 on 3/21 assets; likely scales DescriptionImage in UI; consumer not verified in p58. |
| 7 | `RandomDrawRate` | `int32` | `BCS_SkillItemDataAsset` | 0 | 19 | — | unrecovered (never serialized) | partial — Integer draw rate serialized on 3 items (Check=70, Double-Fist=20, Cool Off=10); exact use in selection weighed against deck/level logic no… |
| 8 | `HandCountDrawDecay` | `float32` | `BCS_SkillItemDataAsset` | 0 | 19 | — | unrecovered (never serialized) | partial — Float decay 0.7 serialized on 2 items (Double-Fist, Cool Off); likely reduces draw rate with hand count; formula not recovered in p58. |
| 9 | `RequiredAlcohol` | `int32` | `BCS_SkillItemDataAsset` | 0 | 19 | — | unrecovered (never serialized) | partial — Integer alcohol requirement serialized on 9 items (values 1, 2, 10); rank-specific thresholds live in RankRequiredAlcohol. Display string S… |
| 10 | `bRequiredAlcoholIsPercentage` | `bool` | `BCS_SkillItemDataAsset` | 0 | 19 | — | unrecovered (never serialized) | unknown — Declared bool; omitted in all 21 extracted skill items; default and whether percent mode is used unrecovered. |
| 11 | `RankRequiredAlcohol` | `TArray<int32>` | `BCS_SkillItemDataAsset` | 0 | 19 | — | unrecovered (never serialized) | partial — Array<int> serialized on 10 items (4 thresholds per item, e.g. Check [1,13,25,37], Pukey Kiss [-4,-3,-2,-1] with OffsetFromAlcoholMax); con… |
| 12 | `RankRequiredAlcoholMode` | `EBCS_RankRequiredAlcoholMode(byte)` | `BCS_SkillItemDataAsset` | 0 | 19 | — | unrecovered (never serialized) | partial — Enum EBCS_RankRequiredAlcoholMode; serialized only as OffsetFromAlcoholMax on Pukey Kiss (DA_SkillItemV2_0009); omitted elsewhere (candidat… |
| 13 | `bCanSelect` | `bool` | `BCS_SkillItemDataAsset` | 0 | 19 | — | unrecovered (never serialized) | partial — Bool serialized false on 8/21 assets; likely controls whether the skill can be selected/offered in some context; consumer not traced in p58. |
| 14 | `bRequiresUnopenedGlass` | `bool` | `BCS_SkillItemDataAsset` | 0 | 19 | — | unrecovered (never serialized) | partial — Bool true on 1 asset (DA_SkillItemV2_0001 Check); perGlass condition; exact consumer not traced in p58. |
| 15 | `bAutoRemove` | `bool` | `BCS_SkillItemDataAsset` | 0 | 19 | — | unrecovered (never serialized) | partial — Bool true on 8 assets; likely removes the skill item automatically after use; consumer unverified in p58. |
| 16 | `AutoRemoveRemainTurn` | `int32` | `BCS_SkillItemDataAsset` | 0 | 19 | — | unrecovered (never serialized) | partial — Int serialized as 2 on the 8 bAutoRemove assets; likely remaining turns before auto-removal; consumer unverified in p58. |
| 17 | `SkillDataMap` | `TMap<EBCS_SkillType(byte), BCS_SkillData>` | `BCS_SkillItemDataAsset` | 19 | 0 | entries=19; key=values=ActiveSkill; value={Icons=len 0..3 (45 elems); refs=45, distinct=9; SkillName=keys=19: SYS_01RUL_01_00, SYS_01RUL_02_00, SYS_01RUL_03_00… | serialized in all | confirmed — Map<EBCS_SkillType, BCS_SkillData> serialized as Key/Value list on all 21 assets; BCS_SkillData holds Icons, SkillName FText, SkillType, bF… |
| 18 | `MovieBackFlipbook` | `TSoftObjectPtr` | `BCS_SkillItemDataAsset` | 0 | 19 | — | unrecovered (never serialized) | unknown — Declared soft-object flipbook; omitted in all 21 extracted skill items; default and runtime use unrecovered. |
| 19 | `bNoFadeOnMovieFinish` | `bool` | `BCS_SkillItemDataAsset` | 0 | 19 | — | unrecovered (never serialized) | partial — Bool true on 1 asset (DA_SkillItemV2_0005 Bell of Confusion); likely suppresses fade after its movie; consumer unverified in p58. |
| 20 | `Source` | `UObject*` | `BCS_SkillItemDataAsset` | 0 | 19 | — | unrecovered (never serialized) | unknown — Declared object ref; omitted in all 21 extracted skill items; default and runtime use unrecovered. |
| 21 | `bIsSealed` | `bool` | `BCS_SkillItemDataAsset` | 0 | 19 | — | unrecovered (never serialized) | unknown — Declared bool; omitted in all 21 extracted skill items (possibly runtime seal state rather than authored data); default unrecovered. |
| 22 | `bIsFaceDown` | `bool` | `BCS_SkillItemDataAsset` | 0 | 19 | — | unrecovered (never serialized) | unknown — Declared bool; omitted in all 21 extracted skill items (possibly runtime face-down state); default unrecovered. |
| 23 | `RequiredUnlockedSpecialDrinkCount` | `int32` | `BCS_FamSkillItemDataAsset` | 2 | 17 | distinct=2, values=1,2 | unrecovered where omitted | partial — Int serialized on 2/19 fam skills (values 1, 2); likely gate on unlocked special drink count; consumer not traced in p58. |
| 24 | `RequiredUnlockedDrinks` | `TArray<TSoftObjectPtr>` | `BCS_FamSkillItemDataAsset` | 1 | 18 | len 1..1 (1 elems); refs=1, distinct=1 [DA_Drink_0120] | unrecovered where omitted | partial — Array of soft drink refs serialized on 1/19 fam skills; likely gates availability on unlocked drinks; consumer not traced in p58. |
| 25 | `RequiredFamAlcoholPercent` | `int32` | `BCS_FamSkillItemDataAsset` | 1 | 18 | distinct=1, values=50 | unrecovered where omitted | partial — Int percent serialized as 50 on 1/19 fam skills; likely gates by Fam alcohol percentage; consumer not traced in p58. |
| 26 | `CutInCategory` | `EBCS_FamTrickCategory(byte)` | `BCS_FamSkillItemDataAsset` | 16 | 3 | values=Bottle,Card,Rule | unrecovered where omitted | partial — Enum EBCS_FamTrickCategory (Rule/Bottle/Card) serialized on 16/19 fam skills; drives CS_Battle_FamRule_CutIn SE selection per p08 (Bottle/R… |

Follow-up probes:
- `BCS_FamSkillItemDataAsset.bIsEnabled` [partial]: Recover runtime semantics for BCS_SkillItemDataAsset.bIsEnabled: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_FamSkillItemDataAsset.bIsSpecial` [partial]: Recover CDO default and semantics for BCS_SkillItemDataAsset.bIsSpecial: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_FamSkillItemDataAsset.DescriptionImage` [partial]: Recover CDO default and semantics for BCS_SkillItemDataAsset.DescriptionImage: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_FamSkillItemDataAsset.DescriptionImageScale` [partial]: Recover CDO default and semantics for BCS_SkillItemDataAsset.DescriptionImageScale: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_FamSkillItemDataAsset.RandomDrawRate` [partial]: Recover CDO default and semantics for BCS_SkillItemDataAsset.RandomDrawRate: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_FamSkillItemDataAsset.HandCountDrawDecay` [partial]: Recover CDO default and semantics for BCS_SkillItemDataAsset.HandCountDrawDecay: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_FamSkillItemDataAsset.RequiredAlcohol` [partial]: Recover CDO default and semantics for BCS_SkillItemDataAsset.RequiredAlcohol: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_FamSkillItemDataAsset.bRequiredAlcoholIsPercentage` [unknown]: Dump CDO / disassemble BCS_SkillItemDataAsset __DefaultConstructor and xref reader in rank/requirement check helper (GetEffectiveTrickRequiredAlcohol 0x144d1f650, p39).
- `BCS_FamSkillItemDataAsset.RankRequiredAlcohol` [partial]: Recover CDO default and semantics for BCS_SkillItemDataAsset.RankRequiredAlcohol: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_FamSkillItemDataAsset.RankRequiredAlcoholMode` [partial]: Recover CDO default and semantics for BCS_SkillItemDataAsset.RankRequiredAlcoholMode: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_FamSkillItemDataAsset.bCanSelect` [partial]: Recover CDO default and semantics for BCS_SkillItemDataAsset.bCanSelect: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_FamSkillItemDataAsset.bRequiresUnopenedGlass` [partial]: Recover CDO default and semantics for BCS_SkillItemDataAsset.bRequiresUnopenedGlass: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_FamSkillItemDataAsset.bAutoRemove` [partial]: Recover CDO default and semantics for BCS_SkillItemDataAsset.bAutoRemove: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_FamSkillItemDataAsset.AutoRemoveRemainTurn` [partial]: Recover CDO default and semantics for BCS_SkillItemDataAsset.AutoRemoveRemainTurn: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_FamSkillItemDataAsset.MovieBackFlipbook` [unknown]: Recover CDO default via __DefaultConstructor/CDO dump; xref PaperFlipbook reader in skill movie/UI widgets.
- `BCS_FamSkillItemDataAsset.bNoFadeOnMovieFinish` [partial]: Recover CDO default and semantics for BCS_SkillItemDataAsset.bNoFadeOnMovieFinish: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_FamSkillItemDataAsset.Source` [unknown]: Recover CDO default via __DefaultConstructor/CDO dump; xref UObject* Source reader in skill item grant/upgrade code.
- `BCS_FamSkillItemDataAsset.bIsSealed` [unknown]: Dump CDO default; verify whether runtime seal state (BCS_FamSkillAbility_SealRandomTricks) reads/writes this property or a component field.
- `BCS_FamSkillItemDataAsset.bIsFaceDown` [unknown]: Dump CDO default; xref face-down UI/card state reader (likely runtime display state, not authored).
- `BCS_FamSkillItemDataAsset.RequiredUnlockedSpecialDrinkCount` [partial]: Recover runtime semantics for BCS_FamSkillItemDataAsset.RequiredUnlockedSpecialDrinkCount: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_FamSkillItemDataAsset.RequiredUnlockedDrinks` [partial]: Recover runtime semantics for BCS_FamSkillItemDataAsset.RequiredUnlockedDrinks: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_FamSkillItemDataAsset.RequiredFamAlcoholPercent` [partial]: Recover runtime semantics for BCS_FamSkillItemDataAsset.RequiredFamAlcoholPercent: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_FamSkillItemDataAsset.CutInCategory` [partial]: Recover runtime semantics for BCS_FamSkillItemDataAsset.CutInCategory: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.

### `BCS_FamTrickCutInDataAsset`

- assets extracted **1** (inventory 1) · fields **2** (own 2, super `DataAsset`) · source `data/fam_trick_cutin.json`
- reflection: registration_func_va=0x144d01cd0, class_slot_va=0x148afe100, record_file_offset=0x78ed390, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `DA_FamTrickCutIn`
- assets: `DA_FamTrickCutIn`

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `Flipbooks` | `TMap<EBCS_FamTrickCutIn(byte), TSoftObjectPtr>` | `BCS_FamTrickCutInDataAsset` | 1 | 0 | entries=9; key=values=Bottle,BottleBottle,BottleCard,BottleRule,Card,CardCard,Rule,RuleCard; value=refs=9, distinct=9 [PF_FAM_TRICK_TYPE-BOTTLE-BOTTLE,PF_FAM_T… | serialized in all | partial — Map<EBCS_FamTrickCutIn, soft flipbook> with 9 entries; drives PlayFamTrickCutIn (p08 script order; handler 0x144cdbba0 provisional). |
| 1 | `Height` | `float32` | `BCS_FamTrickCutInDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared float; omitted in the single extracted cut-in asset; default and runtime use unrecovered. |

Follow-up probes:
- `BCS_FamTrickCutInDataAsset.Flipbooks` [partial]: Recover runtime semantics for BCS_FamTrickCutInDataAsset.Flipbooks: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_FamTrickCutInDataAsset.Height` [unknown]: Recover CDO default via __DefaultConstructor/CDO dump and xref reader in cut-in widget/PlayFamTrickCutIn handler (0x144cdbba0, p08 provisional).

### `BCS_GameLevelDataAsset`

- assets extracted **5** (inventory 5) · fields **19** (own 19, super `DataAsset`) · source `data/game_levels.json`
- reflection: registration_func_va=0x144d0c0f0, class_slot_va=0x148afe280, record_file_offset=0x78f1d48, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `DA_GameLevel_01`, `DA_GameLevel_02`, `DA_GameLevel_03`, `DA_GameLevel_04`, `DA_GameLevel_05`
- native anchors: table_va_only table 0x147903990 [agent-25 (p07), provisional]
- native field offsets (peer-reported provisional, not re-disassembled by p58): `Rounds`=0x30/0x38 [element stride 0x10 (BCS_GameLevelRoundData)]; `RerollCostBase`=0x50; `FamSkillItems`=0x138/0x140 [element stride 0x38 (BCS_WeightedFamSkillItem)]; `FamSkillComboBaseChance`=0x148; `RandomFamSkillPairCostPercent`=0x14c (inferred) [inferred by p08]; `FamSkillCombos`=0x150/0x158 [element stride 0x68 (BCS_WeightedFamSkillCombo)]
- assets: `DA_GameLevel_01`, `DA_GameLevel_02`, `DA_GameLevel_03`, `DA_GameLevel_04`, `DA_GameLevel_05`

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `LevelIndex` | `int32` | `BCS_GameLevelDataAsset` | 4 | 1 | distinct=4, values=2,3,4,5 | unrecovered where omitted | confirmed — Per-level index; serialized 2..5 on DA_GameLevel_02..05 and omitted on DA_GameLevel_01 (docs treats L1 as index 1 by array order/naming; CD… |
| 1 | `Rounds` | `TArray<BCS_GameLevelRoundData>` | `BCS_GameLevelDataAsset` | 5 | 0 | len 3..99 (111 elems); {InternalLevel=distinct=13, values=0,1,2,3,4,5,6,7,8,9,10,11…; FamTableLevel=distinct=4, values=0,1,2,3; FamAlcoholMax=distinct=105, ran… | serialized in all | confirmed — Array<BCS_GameLevelRoundData>: 3 rounds on L1-L4 and 99 on L5; docs records exact InternalLevel/FamTableLevel/FamAlcoholMax/Override values… |
| 2 | `ChallengeSkipOptions` | `TArray<BCS_ChallengeSkipOption>` | `BCS_GameLevelDataAsset` | 0 | 5 | — | unrecovered (never serialized) | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [scoring.md#L176] |
| 3 | `RerollCostBase` | `int32` | `BCS_GameLevelDataAsset` | 4 | 1 | distinct=4, values=20,30,40,50 | unrecovered where omitted | confirmed — Per-level base reroll cost; serialized 20/30/40/50 on DA_GameLevel_02..05 and omitted on DA_GameLevel_01 (CDO default unrecovered). |
| 4 | `VictoryCoinMultiplier` | `int32` | `BCS_GameLevelDataAsset` | 0 | 5 | — | unrecovered (never serialized) | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [scoring.md#L176, scoring.md#L262] |
| 5 | `SoulDropCount` | `int32` | `BCS_GameLevelDataAsset` | 0 | 5 | — | unrecovered (never serialized) | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [scoring.md#L176] |
| 6 | `UniqueSoulDrawRate` | `int32` | `BCS_GameLevelDataAsset` | 0 | 5 | — | unrecovered (never serialized) | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [scoring.md#L176] |
| 7 | `SoulSpotCandidates` | `TArray<EBCS_SearchModeInteractPointID(byte)>` | `BCS_GameLevelDataAsset` | 0 | 5 | — | unrecovered (never serialized) | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [scoring.md#L176, state_machine.md#L349] |
| 8 | `KeyItemsLostOnLevelStart` | `TArray<TSoftObjectPtr>` | `BCS_GameLevelDataAsset` | 1 | 4 | len 2..2 (2 elems); refs=2, distinct=2 [DA_KeyItem_Gold,DA_KeyItem_Silver] | unrecovered where omitted | confirmed — Serialized only on DA_GameLevel_03 as [DA_KeyItem_Silver, DA_KeyItem_Gold]; docs states L3 temporarily removes these keys (search_mode.md#L… |
| 9 | `KeyItemsReturnedOnWin` | `TArray<BCS_KeyItemReturnOnWin>` | `BCS_GameLevelDataAsset` | 1 | 4 | len 1..1 (1 elems); {LevelWinCount=distinct=1, values=3; KeyItems=len 2..2 (2 elems); refs=2, distinct=2} | unrecovered where omitted | confirmed — Serialized only on DA_GameLevel_03 as [{LevelWinCount:3, KeyItems:[Silver, Gold]}]; docs states L3 restores the keys after three level wins… |
| 10 | `AdvanceCondition` | `BCS_GameLevelAdvanceCondition` | `BCS_GameLevelDataAsset` | 5 | 0 | {bEnabled=true=5, false=0; bRequireScriptApproval=true=1, false=0; RequiredKeyItems=len 1..1 (3 elems); refs=3, distinct=3; RequiredLevelWinCount=distinct=2, v… | serialized in all | confirmed — BCS_GameLevelAdvanceCondition serialized on all 5 levels; docs lists per-level bEnabled, bRequireScriptApproval, RequiredKeyItems and Requi… |
| 11 | `BattleBGMByAlcohol` | `TArray<BCS_AlcoholBGMEntry>` | `BCS_GameLevelDataAsset` | 5 | 0 | len 3..3 (15 elems); {MinAlcohol=distinct=9, values=0,7,14,21,27,28,41,54,55; Sound=refs=15, distinct=15} | serialized in all | confirmed — Array<BCS_AlcoholBGMEntry> (3 entries on each of the 5 levels); docs lists exact alcohol thresholds and BGM tracks per level. |
| 12 | `SearchBGM` | `TSoftObjectPtr` | `BCS_GameLevelDataAsset` | 5 | 0 | refs=5, distinct=5 [bgm070,bgm080,bgm090,bgm100] | serialized in all | confirmed — Per-level search BGM soft ref (bgm070/bgm080/bgm090/bgm100/bgm140 on L1..L5). |
| 13 | `SearchFamTexture` | `TSoftObjectPtr` | `BCS_GameLevelDataAsset` | 1 | 4 | refs=1, distinct=1 [T_FAM_STAND2_I_TYPEA] | unrecovered where omitted | confirmed — Serialized only on DA_GameLevel_04 as T_FAM_STAND2_I_TYPEA; docs search_mode.md#L279. |
| 14 | `LevelLook` | `TSoftObjectPtr` | `BCS_GameLevelDataAsset` | 3 | 2 | refs=3, distinct=3 [DA_LevelLook_L2,DA_LevelLook_L3,DA_LevelLook_L4] | unrecovered where omitted | confirmed — Soft ref to DA_LevelLook_L2/L3/L4 on DA_GameLevel_02..04; omitted on L1 and L5 (CDO default unrecovered). |
| 15 | `FamSkillItems` | `TArray<BCS_WeightedFamSkillItem>` | `BCS_GameLevelDataAsset` | 5 | 0 | len 5..14 (51 elems); {SkillItem=refs=51, distinct=17; Weight=distinct=4, values=0.5,1.0,1.5,2.0; WeightScaling=values=FamAlcoholHalfDouble,None; ChangeCost=di… | serialized in all | confirmed — Array<BCS_WeightedFamSkillItem> serialized on all 5 levels (5/7/11/14/14 entries); docs records per-level fam skill item lists. |
| 16 | `FamSkillComboBaseChance` | `float32` | `BCS_GameLevelDataAsset` | 3 | 2 | distinct=3, values=0.4,0.7,1.0 | unrecovered where omitted | confirmed — Base combo chance serialized on DA_GameLevel_02..04 (0.4/0.7/1.0); omitted on L1 and L5 (CDO default unrecovered). |
| 17 | `RandomFamSkillPairCostPercent` | `int32` | `BCS_GameLevelDataAsset` | 0 | 5 | — | unrecovered (never serialized) | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [scoring.md#L176] |
| 18 | `FamSkillCombos` | `TArray<BCS_WeightedFamSkillCombo>` | `BCS_GameLevelDataAsset` | 3 | 2 | len 6..15 (30 elems); {bRandomPair=true=3, false=27; SkillItem=refs=27, distinct=9; PartnerSkillItem=refs=27, distinct=8; Weight=distinct=1, values=1.0; Weight… | unrecovered where omitted | confirmed — Array<BCS_WeightedFamSkillCombo> serialized on DA_GameLevel_02..04 (6/9/15 entries); omitted on L1 and L5 (CDO default unrecovered). |

Follow-up probes:
- `BCS_GameLevelDataAsset.ChallengeSkipOptions` [partial]: Recover CDO default and semantics for BCS_GameLevelDataAsset.ChallengeSkipOptions: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_GameLevelDataAsset.VictoryCoinMultiplier` [partial]: Recover CDO default and semantics for BCS_GameLevelDataAsset.VictoryCoinMultiplier: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_GameLevelDataAsset.SoulDropCount` [partial]: Recover CDO default and semantics for BCS_GameLevelDataAsset.SoulDropCount: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_GameLevelDataAsset.UniqueSoulDrawRate` [partial]: Recover CDO default and semantics for BCS_GameLevelDataAsset.UniqueSoulDrawRate: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_GameLevelDataAsset.SoulSpotCandidates` [partial]: Recover CDO default and semantics for BCS_GameLevelDataAsset.SoulSpotCandidates: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_GameLevelDataAsset.RandomFamSkillPairCostPercent` [partial]: Recover CDO default and semantics for BCS_GameLevelDataAsset.RandomFamSkillPairCostPercent: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.

### `BCS_InputConfig`

- assets extracted **1** (inventory 1) · fields **2** (own 2, super `DataAsset`) · source `data/character_setup.json`
- reflection: registration_func_va=0x144d07390, class_slot_va=0x148afe508, record_file_offset=0x78fcbc8, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `Data_InputConfig_Player`
- assets: `Data_InputConfig_Player`

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `NativeInputActions` | `TMap<GameplayTag, UObject*>` | `BCS_InputConfig` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 1 | `AbilityInputActions` | `TMap<GameplayTag, UObject*>` | `BCS_InputConfig` | 1 | 0 | entries=1; key={}; value=refs=0, distinct=0 [] | serialized in all | unknown — Serialized field; runtime semantics not recovered. |

Follow-up probes:
- `BCS_InputConfig.NativeInputActions` [unknown]: Recover CDO default and semantics for BCS_InputConfig.NativeInputActions: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_InputConfig.AbilityInputActions` [unknown]: Recover runtime semantics for BCS_InputConfig.AbilityInputActions: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.

### `BCS_InteractPointDataAsset`

- assets extracted **14** (inventory 14) · fields **7** (own 7, super `DataAsset`) · source `data/interact_points.json`
- reflection: registration_func_va=0x144d01750, class_slot_va=0x148afdd88, record_file_offset=0x78dfb18, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `DA_InteractPoint_BackRoomDoor`, `DA_InteractPoint_BarPainting`, `DA_InteractPoint_BookPile`, `DA_InteractPoint_DoorToBar`, `DA_InteractPoint_DoorToToilet`, `DA_InteractPoint_FamRoomDocuments`, `DA_InteractPoint_FamRoomDoorInside`, `DA_InteractPoint_FamRoomMemo`, `DA_InteractPoint_FamRoomPainting`, `DA_InteractPoint_KeyGoddessFragment`, `DA_InteractPoint_KeyGold`, `DA_InteractPoint_KeySilver`
- assets: `DA_InteractPoint_BackRoomDoor`, `DA_InteractPoint_BarPainting`, `DA_InteractPoint_BookPile`, `DA_InteractPoint_DoorToBar`, `DA_InteractPoint_DoorToToilet`, `DA_InteractPoint_FamRoomDocuments`, `DA_InteractPoint_FamRoomDoorInside`, `DA_InteractPoint_FamRoomMemo`, `DA_InteractPoint_FamRoomPainting`, `DA_InteractPoint_KeyGoddessFragment`, `DA_InteractPoint_KeyGold`, `DA_InteractPoint_KeySilver`, `DA_InteractPoint_Stool`, `DA_InteractPoint_ToiletPainting`

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `bIsEnabled` | `bool` | `BCS_InteractPointDataAsset` | 3 | 11 | true=0, false=3 | inferred true (serialization) | partial — Bool serialized false on 3/14 interact points; docs states it defaults to true when omitted in the export (not disassembled by p58). |
| 1 | `SpotID` | `EBCS_SearchModeInteractPointID(byte)` | `BCS_InteractPointDataAsset` | 14 | 0 | values=BackRoomDoor,BarPainting,BookPile,DoorToBar,DoorToToilet,FamRoomDocuments,FamRoomDoorInside,FamRoomMemo | serialized in all | partial — Enum EBCS_SearchModeInteractPointID; unique spot identifier across all 14 interact points; runtime binding via spot enum not traced in p58. |
| 2 | `Script` | `TSoftObjectPtr` | `BCS_InteractPointDataAsset` | 14 | 0 | refs=14, distinct=14 [CS_Search_DoorToBar,CS_Search_DoorToToilet,CS_Search_KeyItem_GoddessFragment,CS_Search_KeyItem_Gold] | serialized in all | partial — EventScript soft-object ref serialized on all 14 interact points; target scripts resolve in the extracted event-script catalog (search cate… |
| 3 | `AppearOn` | `EBCS_SoulSearchResult(byte)` | `BCS_InteractPointDataAsset` | 1 | 13 | values=Win | unrecovered where omitted | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [search_mode.md#L134, search_mode.md#L177] |
| 4 | `bIsSpendSearchCost` | `bool` | `BCS_InteractPointDataAsset` | 0 | 14 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 5 | `HiddenPaintingMaterial` | `UObject*` | `BCS_InteractPointDataAsset` | 2 | 12 | refs=2, distinct=1 [MI_SPECIALART_Blank] | unrecovered where omitted | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [search_mode.md#L133, search_mode.md#L145] |
| 6 | `HiddenPaintingSourceMaterials` | `TArray<TSoftObjectPtr>` | `BCS_InteractPointDataAsset` | 2 | 12 | len 1..2 (3 elems); refs=3, distinct=3 [MI_Picture02,MI_SPECIALART_010,MI_SPECIALART_020] | unrecovered where omitted | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [search_mode.md#L133, search_mode.md#L145] |

Follow-up probes:
- `BCS_InteractPointDataAsset.bIsEnabled` [partial]: Recover runtime semantics for BCS_InteractPointDataAsset.bIsEnabled: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_InteractPointDataAsset.SpotID` [partial]: Recover runtime semantics for BCS_InteractPointDataAsset.SpotID: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_InteractPointDataAsset.Script` [partial]: Recover runtime semantics for BCS_InteractPointDataAsset.Script: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_InteractPointDataAsset.AppearOn` [partial]: Recover runtime semantics for BCS_InteractPointDataAsset.AppearOn: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_InteractPointDataAsset.bIsSpendSearchCost` [unknown]: Recover CDO default and semantics for BCS_InteractPointDataAsset.bIsSpendSearchCost: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_InteractPointDataAsset.HiddenPaintingMaterial` [partial]: Recover runtime semantics for BCS_InteractPointDataAsset.HiddenPaintingMaterial: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_InteractPointDataAsset.HiddenPaintingSourceMaterials` [partial]: Recover runtime semantics for BCS_InteractPointDataAsset.HiddenPaintingSourceMaterials: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.

### `BCS_KeyItemDataAsset`

- assets extracted **3** (inventory 3) · fields **8** (own 8, super `DataAsset`) · source `data/key_items.json`
- reflection: registration_func_va=0x144d053b0, class_slot_va=0x148afdf38, record_file_offset=0x78e9198, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `DA_KeyItem_GoddessFragment`, `DA_KeyItem_Gold`, `DA_KeyItem_Silver`
- assets: `DA_KeyItem_GoddessFragment`, `DA_KeyItem_Gold`, `DA_KeyItem_Silver`

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `bIsEnabled` | `bool` | `BCS_KeyItemDataAsset` | 0 | 3 | — | unrecovered (never serialized) | unknown — Declared bool; omitted in all 3 key-item assets; candidate default true (unverified). |
| 1 | `KeyItemID` | `FName` | `BCS_KeyItemDataAsset` | 3 | 0 | distinct=3: KEY_GODDESS_FRAGMENT,KEY_GOLD,KEY_SILVER | serialized in all | confirmed — FName key identifier; observed KEY_SILVER, KEY_GOLD, KEY_GODDESS_FRAGMENT; used by Chobi HasKey/EverAcquiredKey conditions (docs search_mod… |
| 2 | `KeyItemName` | `FText` | `BCS_KeyItemDataAsset` | 3 | 0 | keys=3: SYS_00KEY_01_00, SYS_00KEY_02_00, SYS_00KEY_03_00 | serialized in all | confirmed — Localized FText name (DA_LocalizeTextData_Item keys SYS_00KEY_01_00..03_00); all 3 resolve. |
| 3 | `Description` | `FText` | `BCS_KeyItemDataAsset` | 3 | 0 | keys=3: SYS_00KEY_01_01, SYS_00KEY_02_01, SYS_00KEY_03_01 | serialized in all | confirmed — Localized FText description (DA_LocalizeTextData_Item keys SYS_00KEY_01_01..03_01); all 3 resolve. |
| 4 | `Icon` | `UObject*` | `BCS_KeyItemDataAsset` | 2 | 1 | refs=2, distinct=2 [Skillcard_GoldKey_KARI,Skillcard_SilverKey_KARI] | unrecovered where omitted | confirmed — Soft icon ref serialized on Silver/Gold (Skillcard_SilverKey_KARI, Skillcard_GoldKey_KARI); absent on GoddessFragment per docs search_mode.… |
| 5 | `DisplaySpotID` | `EBCS_SearchModeInteractPointID(byte)` | `BCS_KeyItemDataAsset` | 3 | 0 | values=KeyItemSpot00,KeyItemSpot01,SpecialPoint00 | serialized in all | confirmed — Enum EBCS_SearchModeInteractPointID: Silver=KeyItemSpot00, Gold=KeyItemSpot01, GoddessFragment=SpecialPoint00 (docs search_mode.md#L191-L19… |
| 6 | `UnlockDrinksOnFirstGrant` | `TArray<TSoftObjectPtr>` | `BCS_KeyItemDataAsset` | 1 | 2 | len 1..1 (1 elems); refs=1, distinct=1 [DA_Drink_0120] | unrecovered where omitted | confirmed — Serialized only on GoddessFragment as [DA_Drink_0120]; docs search_mode.md#L195 records the value. Runtime unlock-hook consumer is not disa… |
| 7 | `GrantOnFamDefeatedBy` | `TSoftObjectPtr` | `BCS_KeyItemDataAsset` | 1 | 2 | refs=1, distinct=1 [DA_SkillItemV2_0009] | unrecovered where omitted | confirmed — Serialized only on GoddessFragment as DA_SkillItemV2_0009 (Pukey Kiss); docs search_mode.md#L195 records the value. Runtime grant hook is n… |

Follow-up probes:
- `BCS_KeyItemDataAsset.bIsEnabled` [unknown]: Recover CDO default and semantics for BCS_KeyItemDataAsset.bIsEnabled: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.

### `BCS_LevelLookDataAsset`

- assets extracted **3** (inventory 3) · fields **15** (own 15, super `PrimaryDataAsset`) · source `data/level_looks.json`
- reflection: registration_func_va=0x144d05490, class_slot_va=0x148afe2e0, record_file_offset=0x78f5488, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `DA_LevelLook_L2`, `DA_LevelLook_L3`, `DA_LevelLook_L4`
- assets: `DA_LevelLook_L2`, `DA_LevelLook_L3`, `DA_LevelLook_L4`

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `PostProcessMaterial` | `TSoftObjectPtr` | `BCS_LevelLookDataAsset` | 3 | 0 | refs=3, distinct=3 [MI_PP_LevelLook_L2,MI_PP_LevelLook_L3,MI_PP_LevelLook_L4] | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 1 | `SearchPostProcessMaterial` | `TSoftObjectPtr` | `BCS_LevelLookDataAsset` | 3 | 0 | refs=3, distinct=3 [MI_PP_LevelLook_L2_Search,MI_PP_LevelLook_L3_Search,MI_PP_LevelLook_L4_Search] | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 2 | `FadeInDuration` | `float32` | `BCS_LevelLookDataAsset` | 0 | 3 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 3 | `FadeOutDuration` | `float32` | `BCS_LevelLookDataAsset` | 0 | 3 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 4 | `SrsTintScale` | `float32` | `BCS_LevelLookDataAsset` | 1 | 2 | distinct=1, values=0.1 | unrecovered where omitted | unknown — Serialized field; runtime semantics not recovered. |
| 5 | `bOverrideScreenDark` | `bool` | `BCS_LevelLookDataAsset` | 1 | 2 | true=1, false=0 | inferred false (serialization) | unknown — Serialized field; runtime semantics not recovered. |
| 6 | `ScreenDarkAdd` | `float32` | `BCS_LevelLookDataAsset` | 1 | 2 | distinct=1, values=0.55 | unrecovered where omitted | unknown — Serialized field; runtime semantics not recovered. |
| 7 | `bOverrideFamTrickDim` | `bool` | `BCS_LevelLookDataAsset` | 1 | 2 | true=1, false=0 | inferred false (serialization) | unknown — Serialized field; runtime semantics not recovered. |
| 8 | `FamTrickDimGain` | `float32` | `BCS_LevelLookDataAsset` | 0 | 3 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 9 | `MosaicOffStates` | `TArray<TSoftClassPtr>` | `BCS_LevelLookDataAsset` | 1 | 2 | len 5..5 (5 elems); refs=5, distinct=5 [GA_MainGameState_1stCheers,GA_MainGameState_BustBartender,GA_MainGameState_BustBoth,GA_MainGameState_BustPlayer] | unrecovered where omitted | unknown — Serialized field; runtime semantics not recovered. |
| 10 | `bMosaicOffInStatusCheck` | `bool` | `BCS_LevelLookDataAsset` | 1 | 2 | true=1, false=0 | inferred false (serialization) | unknown — Serialized field; runtime semantics not recovered. |
| 11 | `MosaicOffCameraOffset` | `float32` | `BCS_LevelLookDataAsset` | 1 | 2 | distinct=1, values=50.0 | unrecovered where omitted | unknown — Serialized field; runtime semantics not recovered. |
| 12 | `SpotLightClass` | `TSoftClassPtr` | `BCS_LevelLookDataAsset` | 0 | 3 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 13 | `SpotLightTransform` | `Transform` | `BCS_LevelLookDataAsset` | 0 | 3 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 14 | `SpotLightStrength` | `float32` | `BCS_LevelLookDataAsset` | 0 | 3 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |

Follow-up probes:
- `BCS_LevelLookDataAsset.PostProcessMaterial` [unknown]: Recover runtime semantics for BCS_LevelLookDataAsset.PostProcessMaterial: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_LevelLookDataAsset.SearchPostProcessMaterial` [unknown]: Recover runtime semantics for BCS_LevelLookDataAsset.SearchPostProcessMaterial: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_LevelLookDataAsset.FadeInDuration` [unknown]: Recover CDO default and semantics for BCS_LevelLookDataAsset.FadeInDuration: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_LevelLookDataAsset.FadeOutDuration` [unknown]: Recover CDO default and semantics for BCS_LevelLookDataAsset.FadeOutDuration: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_LevelLookDataAsset.SrsTintScale` [unknown]: Recover runtime semantics for BCS_LevelLookDataAsset.SrsTintScale: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_LevelLookDataAsset.bOverrideScreenDark` [unknown]: Recover runtime semantics for BCS_LevelLookDataAsset.bOverrideScreenDark: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_LevelLookDataAsset.ScreenDarkAdd` [unknown]: Recover runtime semantics for BCS_LevelLookDataAsset.ScreenDarkAdd: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_LevelLookDataAsset.bOverrideFamTrickDim` [unknown]: Recover runtime semantics for BCS_LevelLookDataAsset.bOverrideFamTrickDim: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_LevelLookDataAsset.FamTrickDimGain` [unknown]: Recover CDO default and semantics for BCS_LevelLookDataAsset.FamTrickDimGain: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_LevelLookDataAsset.MosaicOffStates` [unknown]: Recover runtime semantics for BCS_LevelLookDataAsset.MosaicOffStates: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_LevelLookDataAsset.bMosaicOffInStatusCheck` [unknown]: Recover runtime semantics for BCS_LevelLookDataAsset.bMosaicOffInStatusCheck: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_LevelLookDataAsset.MosaicOffCameraOffset` [unknown]: Recover runtime semantics for BCS_LevelLookDataAsset.MosaicOffCameraOffset: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_LevelLookDataAsset.SpotLightClass` [unknown]: Recover CDO default and semantics for BCS_LevelLookDataAsset.SpotLightClass: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_LevelLookDataAsset.SpotLightTransform` [unknown]: Recover CDO default and semantics for BCS_LevelLookDataAsset.SpotLightTransform: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_LevelLookDataAsset.SpotLightStrength` [unknown]: Recover CDO default and semantics for BCS_LevelLookDataAsset.SpotLightStrength: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.

### `BCS_MainGameRuleDataAsset`

- assets extracted **1** (inventory 1) · fields **51** (own 51, super `DataAsset`) · source `data/main_game_rule.json`
- reflection: registration_func_va=0x144d040b0, class_slot_va=0x148afded8, record_file_offset=0x78e8bc8, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `DA_MainGameRule`
- assets: `DA_MainGameRule`

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `LevelRoundBannerClass` | `UClass*` | `BCS_MainGameRuleDataAsset` | 1 | 0 | refs=1, distinct=1 [WB_SearchLevelRoundBanner] | serialized in all | confirmed — Class ref serialized as WB_SearchLevelRoundBanner_C (package /Game/Bacchus/Art/UI/SeachMode/WB_SearchLevelRoundBanner); level-round banner … |
| 1 | `AutoSaveToastClass` | `UClass*` | `BCS_MainGameRuleDataAsset` | 1 | 0 | refs=1, distinct=1 [WB_AutoSaveToast] | serialized in all | confirmed — Class ref serialized as WB_AutoSaveToast_C (package /Game/Bacchus/Art/UI/Common/WB_AutoSaveToast); autosave toast widget class. |
| 2 | `AutoSaveToastZOrder` | `int32` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 3 | `HardModifiers` | `BCS_DifficultyModifiers` | `BCS_MainGameRuleDataAsset` | 1 | 0 | {FamSkillsIgnoringFamAlcoholCondition=len 1..1 (1 elems); refs=1, distinct=1; FamSkillComboWeightMultipliers=len 1..1 (1 elems); {SkillItem=refs=1, distinct=1;… | serialized in all | partial — BCS_DifficultyModifiers struct: serializes only FamSkillsIgnoringFamAlcoholCondition=[DA_FamSkillItem_0006], FamSkillComboWeightMultipliers… |
| 4 | `NegaPulse` | `UObject*` | `BCS_MainGameRuleDataAsset` | 1 | 0 | refs=1, distinct=1 [DA_NegaPulse] | serialized in all | confirmed — Soft-object ref serialized as DA_NegaPulse (/Game/Bacchus/Gameplay/MainGame/Other/DA_NegaPulse). |
| 5 | `LevelLookSrsOutlineMaterial` | `TSoftObjectPtr` | `BCS_MainGameRuleDataAsset` | 1 | 0 | refs=1, distinct=1 [MI_PP_SRSOutline] | serialized in all | confirmed — Soft-object ref serialized as MI_PP_SRSOutline (/Game/Bacchus/Art/PostProcess/MI_PP_SRSOutline). |
| 6 | `TrickCancelButtonClass` | `UClass*` | `BCS_MainGameRuleDataAsset` | 1 | 0 | refs=1, distinct=1 [WB_Common_TrickCancelButton] | serialized in all | confirmed — Class ref serialized as WB_Common_TrickCancelButton_C. |
| 7 | `TrickCancelButtonOffset` | `Vector2D` | `BCS_MainGameRuleDataAsset` | 1 | 0 | {X=distinct=1, values=-190.0; Y=distinct=1, values=-170.0} | serialized in all | confirmed — Vector2D serialized as X=-190.0, Y=-170.0. |
| 8 | `TrickCancelButtonZOrder` | `int32` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 9 | `InitialCoins` | `int32` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [scoring.md#L157, state_machine.md#L348] |
| 10 | `ChallengeInitialCoins` | `int32` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [scoring.md#L157] |
| 11 | `MaxCoins` | `int32` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [scoring.md#L157, state_machine.md#L348] |
| 12 | `HandDiscardCoinPerCard` | `int32` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [scoring.md#L157] |
| 13 | `OverkillAlcoholMargin` | `int32` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [scoring.md#L157] |
| 14 | `OverkillCoinPerAlcohol` | `int32` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [scoring.md#L157] |
| 15 | `InitialAlcoholMax` | `int32` | `BCS_MainGameRuleDataAsset` | 1 | 0 | distinct=1, values=14 | serialized in all | confirmed — Initial maximum alcohol serialized as 14; also referenced in docs/gameplay/scoring.md and search_mode.md. |
| 16 | `MaxAlcoholMax` | `int32` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [scoring.md#L157] |
| 17 | `InitialUnlockedDrinks` | `TArray<TSoftObjectPtr>` | `BCS_MainGameRuleDataAsset` | 1 | 0 | len 2..2 (2 elems); refs=2, distinct=2 [DA_Drink_0010,DA_Drink_0020] | serialized in all | confirmed — Initial unlocked drink list serialized as [DA_Drink_0010, DA_Drink_0020]. |
| 18 | `InitialCurrentSkillItemCount` | `int32` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [state_machine.md#L348] |
| 19 | `GameLevelDatas` | `TArray<TSoftObjectPtr>` | `BCS_MainGameRuleDataAsset` | 1 | 0 | len 5..5 (5 elems); refs=5, distinct=5 [DA_GameLevel_01,DA_GameLevel_02,DA_GameLevel_03,DA_GameLevel_04] | serialized in all | confirmed — Ordered game-level list serialized as DA_GameLevel_01..05. |
| 20 | `FamAnimationChooserTable` | `UObject*` | `BCS_MainGameRuleDataAsset` | 1 | 0 | refs=1, distinct=1 [CT_MovieSource_Fam_V3] | serialized in all | confirmed — Soft-object ref serialized as CT_MovieSource_Fam_V3 (/Game/Bacchus/Gameplay/Character/Fam/Anim/CT_MovieSource_Fam_V3). |
| 21 | `FinalLevelClearedScript` | `TSoftObjectPtr` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [scoring.md#L157, state_machine.md#L348] |
| 22 | `PlayerLevelDataTable` | `TSoftObjectPtr` | `BCS_MainGameRuleDataAsset` | 1 | 0 | refs=1, distinct=1 [DT_PlayerLevelStatus] | serialized in all | confirmed — Soft-object ref serialized as DT_PlayerLevelStatus (row struct BCS_PlayerLevelTableRow, 20 rows). |
| 23 | `MaxPlayerLevelOverride` | `int32` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [scoring.md#L95, scoring.md#L157] |
| 24 | `SpecialDrinkRatePerKind` | `int32` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 25 | `WeakSpecialDrinkWeight` | `int32` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 26 | `StrongSpecialDrinkWeight` | `int32` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 27 | `BaseDrinkMinRate` | `int32` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 28 | `DrinkTransformRules` | `TArray<BCS_DrinkTransformRule>` | `BCS_MainGameRuleDataAsset` | 1 | 0 | len 2..2 (2 elems); {SourceType=values=SpecificDrink; SourceDrink=refs=2, distinct=1; SourceAlcoholType=values=Weak; TargetDrink=refs=2, distinct=2; Rate=disti… | serialized in all | confirmed — Array<BCS_DrinkTransformRule> with 2 entries: DA_Drink_0010 (Weak) -> DA_Drink_0030 Rate=30 and DA_Drink_0010 -> DA_Drink_0040 Rate=100; bo… |
| 29 | `DrinkDeckPatterns` | `TArray<BCS_DrinkDeckPattern>` | `BCS_MainGameRuleDataAsset` | 1 | 0 | len 4..4 (4 elems); {StrongDrinkCount=distinct=4, values=0,1,2,3; WeakDrinkCount=distinct=4, values=0,1,2,3; Weight=distinct=2, values=5,45} | serialized in all | confirmed — Array<BCS_DrinkDeckPattern> with 4 weighted patterns: (1S,2W,w45), (2S,1W,w45), (0S,3W,w5), (3S,0W,w5). |
| 30 | `AlcoholUpdateEffectDuration` | `FloatInterval` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [scoring.md#L157] |
| 31 | `FamSkillItemDataAssets` | `TArray<TSoftObjectPtr>` | `BCS_MainGameRuleDataAsset` | 1 | 0 | len 18..18 (18 elems); refs=18, distinct=18 [DA_FamSkillItem_0001,DA_FamSkillItem_0002,DA_FamSkillItem_0003,DA_FamSkillItem_0004] | serialized in all | confirmed — 18 fam-skill refs serialized (DA_FamSkillItem_0001..0009, 0011..0019); DA_FamSkillItem_0010 is intentionally absent (disabled rule, p08 G3). |
| 32 | `CheckSkillItem` | `TSoftObjectPtr` | `BCS_MainGameRuleDataAsset` | 1 | 0 | refs=1, distinct=1 [DA_SkillItemV2_0001] | serialized in all | confirmed — Soft-object ref serialized as DA_SkillItemV2_0001 (Check). |
| 33 | `FamRuleGaugeMax` | `int32` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [scoring.md#L157, state_machine.md#L348] |
| 34 | `AlcoholUpdateEffectChangeAmountRange` | `Int32Interval` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 35 | `MaxSearchAvailableCount` | `int32` | `BCS_MainGameRuleDataAsset` | 1 | 0 | distinct=1, values=4 | serialized in all | confirmed — Serialized int 4; docs hypothesis: governs search-round choices/items alongside SearchAvailableCountDenominator; exact consumption not in e… |
| 36 | `SearchAvailableCountDenominator` | `int32` | `BCS_MainGameRuleDataAsset` | 1 | 0 | distinct=1, values=5 | serialized in all | partial — Serialized int 5; likely denominator paired with MaxSearchAvailableCount; exact consumption not recovered. |
| 37 | `RabbitAppearChance` | `float32` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 38 | `RabbitRules` | `TArray<BCS_RabbitRule>` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 39 | `CoinRabbitSpots` | `TArray<EBCS_SearchModeInteractPointID(byte)>` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 40 | `CoinRabbitChance` | `float32` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 41 | `EscapeSpecialSouls` | `TArray<TSoftObjectPtr>` | `BCS_MainGameRuleDataAsset` | 1 | 0 | len 3..3 (3 elems); refs=3, distinct=3 [DA_Soul_Unique_Ice01,DA_Soul_Unique_Ice02,DA_Soul_Unique_Ice03] | serialized in all | partial — Serialized [DA_Soul_Unique_Ice01, Ice02, Ice03]; docs hypothesis: lose-escape reward chain; exact consumption not recovered. |
| 42 | `ChallengeUnlockEndingID` | `int32` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [scoring.md#L157, state_machine.md#L348] |
| 43 | `TripDeathChance` | `float32` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 44 | `TripDeathChanceAfterAchieved` | `float32` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 45 | `TripDeathEndingID` | `int32` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [scoring.md#L157, state_machine.md#L348] |
| 46 | `SelfDestructTrick` | `TSoftObjectPtr` | `BCS_MainGameRuleDataAsset` | 1 | 0 | refs=1, distinct=1 [DA_SkillItemV2_0003] | serialized in all | partial — Serialized ref DA_SkillItemV2_0003 (Cool Off); name indicates a limited-use Search trick; consumption not recovered. |
| 47 | `SelfDestructUseCount` | `int32` | `BCS_MainGameRuleDataAsset` | 1 | 0 | distinct=1, values=3 | serialized in all | partial — Serialized int 3; likely paired use count for SelfDestructTrick; consumption not recovered. |
| 48 | `FamRoomRetreatTrick` | `TSoftObjectPtr` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 49 | `FamRoomRetreatMinGameLevel` | `int32` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 50 | `OneNightEndingCount` | `int32` | `BCS_MainGameRuleDataAsset` | 0 | 1 | — | unrecovered (never serialized) | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [save_schema.md#L195, save_schema.md#L212] |

Follow-up probes:
- `BCS_MainGameRuleDataAsset.AutoSaveToastZOrder` [unknown]: Recover CDO default and semantics for BCS_MainGameRuleDataAsset.AutoSaveToastZOrder: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_MainGameRuleDataAsset.HardModifiers` [partial]: Recover runtime semantics for BCS_MainGameRuleDataAsset.HardModifiers: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_MainGameRuleDataAsset.TrickCancelButtonZOrder` [unknown]: Recover CDO default and semantics for BCS_MainGameRuleDataAsset.TrickCancelButtonZOrder: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_MainGameRuleDataAsset.InitialCoins` [partial]: Recover CDO default via BCS_MainGameRuleDataAsset __DefaultConstructor/CDO dump (registration func in analysis/gameplay/classes.json) and xref readers in BCS_PlayerProgressSubsystem / BCS_MainGameSubsystem tables (p39/p07); do not assume 0.
- `BCS_MainGameRuleDataAsset.ChallengeInitialCoins` [partial]: Recover CDO default from __DefaultConstructor/CDO dump and trace challenge-mode reader in BCS_PlayerProgressSubsystem (p07).
- `BCS_MainGameRuleDataAsset.MaxCoins` [partial]: Recover CDO default from __DefaultConstructor/CDO dump; xref the coin clamp reader in BCS_PlayerProgressSubsystem.AddCoin (p07/p72).
- `BCS_MainGameRuleDataAsset.HandDiscardCoinPerCard` [partial]: Recover CDO default from __DefaultConstructor/CDO dump; xref discard/hand-cost reader in native game-state table 0x147919310 (p39).
- `BCS_MainGameRuleDataAsset.OverkillAlcoholMargin` [partial]: Recover CDO default from __DefaultConstructor/CDO dump; xref overkill check (BCS_ChobiCondition_FamOverkill / GA_MainGameState) and rule getter.
- `BCS_MainGameRuleDataAsset.OverkillCoinPerAlcohol` [partial]: Recover CDO default from __DefaultConstructor/CDO dump; xref CalcVictoryCoinReward/overkill bonus reader in BCS_MainGameSubsystem table 0x147915790.
- `BCS_MainGameRuleDataAsset.MaxAlcoholMax` [partial]: Recover CDO default from __DefaultConstructor/CDO dump; xref alcohol-max cap reader in BCS_DrinkerStatusComponent / MainGameState.
- `BCS_MainGameRuleDataAsset.InitialCurrentSkillItemCount` [partial]: Recover CDO default from __DefaultConstructor/CDO dump; xref initial hand/deck setup in BCS_MainGameSubsystem (p39).
- `BCS_MainGameRuleDataAsset.FinalLevelClearedScript` [partial]: Recover CDO default from __DefaultConstructor/CDO dump and identify target EventScript soft-object ref (likely a soft object property; check schema type) used at final level clear.
- `BCS_MainGameRuleDataAsset.MaxPlayerLevelOverride` [partial]: Recover CDO default from __DefaultConstructor/CDO dump. Peer p72 reports GetMaxPlayerLevel helper 0x144e0b670 caps base 20 by [MainGameRule+0x180] if >=1; map offset 0x180 to this property.
- `BCS_MainGameRuleDataAsset.SpecialDrinkRatePerKind` [unknown]: Recover CDO default from __DefaultConstructor/CDO dump; xref special-drink draw logic in BCS_MainGameSubsystem.SelectRandomFamSkillItem / deck init and GA_MainGameState_PlayDrinkToBoard.
- `BCS_MainGameRuleDataAsset.WeakSpecialDrinkWeight` [unknown]: Recover CDO default from __DefaultConstructor/CDO dump; xref weighted special-drink draw reader.
- `BCS_MainGameRuleDataAsset.StrongSpecialDrinkWeight` [unknown]: Recover CDO default from __DefaultConstructor/CDO dump; xref weighted special-drink draw reader.
- `BCS_MainGameRuleDataAsset.BaseDrinkMinRate` [unknown]: Recover CDO default from __DefaultConstructor/CDO dump; xref base drink minimum draw rate reader.
- `BCS_MainGameRuleDataAsset.AlcoholUpdateEffectDuration` [partial]: Recover CDO default from __DefaultConstructor/CDO dump; native getter GetAlcoholUpdateEffectDuration(CountUpLength) is called by WB_MainGame_Board_Score (docs/gameplay/scoring.md#L135) - disassemble that getter (p39/p72) and map its rule offset.
- `BCS_MainGameRuleDataAsset.FamRuleGaugeMax` [partial]: Recover CDO default from __DefaultConstructor/CDO dump; xref AddFamRuleGauge (0x144d1b7f0, p39) gauge clamp.
- `BCS_MainGameRuleDataAsset.AlcoholUpdateEffectChangeAmountRange` [unknown]: Recover CDO default from __DefaultConstructor/CDO dump; xref AlcoholUpdateEffectDuration getter / board-score count-up code.
- `BCS_MainGameRuleDataAsset.SearchAvailableCountDenominator` [partial]: Recover runtime semantics for BCS_MainGameRuleDataAsset.SearchAvailableCountDenominator: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_MainGameRuleDataAsset.RabbitAppearChance` [unknown]: Recover CDO default from __DefaultConstructor/CDO dump; xref rabbit appearance roll in SearchModeSubsystem (p41/p43).
- `BCS_MainGameRuleDataAsset.RabbitRules` [unknown]: Recover CDO default from __DefaultConstructor/CDO dump; BCS_RabbitRule array mapping and runtime selection logic traced with p41/p43.
- `BCS_MainGameRuleDataAsset.CoinRabbitSpots` [unknown]: Recover CDO default from __DefaultConstructor/CDO dump; xref CoinRabbit placement logic (p41/p43).
- `BCS_MainGameRuleDataAsset.CoinRabbitChance` [unknown]: Recover CDO default from __DefaultConstructor/CDO dump; xref CoinRabbit spawn chance roll (p41/p43).
- `BCS_MainGameRuleDataAsset.EscapeSpecialSouls` [partial]: Recover runtime semantics for BCS_MainGameRuleDataAsset.EscapeSpecialSouls: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_MainGameRuleDataAsset.ChallengeUnlockEndingID` [partial]: Recover CDO default from __DefaultConstructor/CDO dump; xref ending unlock check in BCS_PlayerProgressSubsystem / ending scripts.
- `BCS_MainGameRuleDataAsset.TripDeathChance` [unknown]: Recover CDO default from __DefaultConstructor/CDO dump; xref trip/death roll in BCS_MainGameSubsystem / GA_MainGameState.
- `BCS_MainGameRuleDataAsset.TripDeathChanceAfterAchieved` [unknown]: Recover CDO default from __DefaultConstructor/CDO dump; xref trip/death roll after achievement in GA_MainGameState.
- `BCS_MainGameRuleDataAsset.TripDeathEndingID` [partial]: Recover CDO default from __DefaultConstructor/CDO dump; xref ending ID reader in trip-death flow.
- `BCS_MainGameRuleDataAsset.SelfDestructTrick` [partial]: Recover runtime semantics for BCS_MainGameRuleDataAsset.SelfDestructTrick: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_MainGameRuleDataAsset.SelfDestructUseCount` [partial]: Recover runtime semantics for BCS_MainGameRuleDataAsset.SelfDestructUseCount: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_MainGameRuleDataAsset.FamRoomRetreatTrick` [unknown]: Recover CDO default from __DefaultConstructor/CDO dump; identify soft skill-item ref and reader in FamRoom retreat flow (p41/p43).
- `BCS_MainGameRuleDataAsset.FamRoomRetreatMinGameLevel` [unknown]: Recover CDO default from __DefaultConstructor/CDO dump; xref FamRoom retreat condition reader (p41/p43).
- `BCS_MainGameRuleDataAsset.OneNightEndingCount` [partial]: Recover CDO default from __DefaultConstructor/CDO dump; xref ending-count logic in BCS_PlayerProgressSubsystem / ending scripts.

### `BCS_NegaPulseDataAsset`

- assets extracted **1** (inventory 1) · fields **21** (own 21, super `DataAsset`) · source `data/nega_pulse.json`
- reflection: registration_func_va=0x144d03480, class_slot_va=0x148afde60, record_file_offset=0x78e6790, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `DA_NegaPulse`
- assets: `DA_NegaPulse`

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `bEnabled` | `bool` | `BCS_NegaPulseDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 1 | `MinAlcohol` | `int32` | `BCS_NegaPulseDataAsset` | 1 | 0 | distinct=1, values=5 | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 2 | `TriggerAnchor` | `EBCS_NegaPulseAnchor(byte)` | `BCS_NegaPulseDataAsset` | 1 | 0 | values=PlayerDrinkStart | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 3 | `StartOffsetFromDrinkEnd` | `float32` | `BCS_NegaPulseDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 4 | `StartTimeFromPlayerDrink` | `float32` | `BCS_NegaPulseDataAsset` | 1 | 0 | distinct=1, values=0.711 | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 5 | `ResultGapAfterPulse` | `float32` | `BCS_NegaPulseDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 6 | `Material` | `UObject*` | `BCS_NegaPulseDataAsset` | 1 | 0 | refs=1, distinct=1 [M_PP_NegaPulse] | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 7 | `DarkColor` | `LinearColor` | `BCS_NegaPulseDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 8 | `LightColor` | `LinearColor` | `BCS_NegaPulseDataAsset` | 1 | 0 | {R=distinct=1, values=0.6756757; G=distinct=1, values=0.62089115; B=distinct=1, values=0.6414354; A=distinct=1, values=1.0} | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 9 | `Contrast` | `float32` | `BCS_NegaPulseDataAsset` | 1 | 0 | distinct=1, values=0.677 | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 10 | `Nega` | `BCS_NegaPulseTrack` | `BCS_NegaPulseDataAsset` | 1 | 0 | {InTime=distinct=1, values=0.435; HoldTime=distinct=1, values=0.07; OutTime=distinct=1, values=0.835; InEase=values=SinusoidalIn; InExponent=distinct=1, values… | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 11 | `NormalNegaScale` | `float32` | `BCS_NegaPulseDataAsset` | 1 | 0 | distinct=1, values=0.3 | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 12 | `BustNegaScale` | `float32` | `BCS_NegaPulseDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 13 | `Zoom` | `BCS_NegaPulseTrack` | `BCS_NegaPulseDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 14 | `ColorShift` | `BCS_NegaPulseTrack` | `BCS_NegaPulseDataAsset` | 1 | 0 | {InTime=distinct=1, values=0.26} | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 15 | `BeatCount` | `int32` | `BCS_NegaPulseDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 16 | `BeatInterval` | `float32` | `BCS_NegaPulseDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 17 | `BeatStrengthDecay` | `float32` | `BCS_NegaPulseDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 18 | `BeatSound` | `UObject*` | `BCS_NegaPulseDataAsset` | 1 | 0 | refs=1, distinct=1 [DrinkingReaction] | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 19 | `BeatSoundVolume` | `float32` | `BCS_NegaPulseDataAsset` | 1 | 0 | distinct=1, values=0.6 | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 20 | `BustBeatSoundVolume` | `float32` | `BCS_NegaPulseDataAsset` | 0 | 1 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |

Follow-up probes:
- `BCS_NegaPulseDataAsset.bEnabled` [unknown]: Recover CDO default and semantics for BCS_NegaPulseDataAsset.bEnabled: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_NegaPulseDataAsset.MinAlcohol` [unknown]: Recover runtime semantics for BCS_NegaPulseDataAsset.MinAlcohol: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_NegaPulseDataAsset.TriggerAnchor` [unknown]: Recover runtime semantics for BCS_NegaPulseDataAsset.TriggerAnchor: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_NegaPulseDataAsset.StartOffsetFromDrinkEnd` [unknown]: Recover CDO default and semantics for BCS_NegaPulseDataAsset.StartOffsetFromDrinkEnd: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_NegaPulseDataAsset.StartTimeFromPlayerDrink` [unknown]: Recover runtime semantics for BCS_NegaPulseDataAsset.StartTimeFromPlayerDrink: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_NegaPulseDataAsset.ResultGapAfterPulse` [unknown]: Recover CDO default and semantics for BCS_NegaPulseDataAsset.ResultGapAfterPulse: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_NegaPulseDataAsset.Material` [unknown]: Recover runtime semantics for BCS_NegaPulseDataAsset.Material: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_NegaPulseDataAsset.DarkColor` [unknown]: Recover CDO default and semantics for BCS_NegaPulseDataAsset.DarkColor: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_NegaPulseDataAsset.LightColor` [unknown]: Recover runtime semantics for BCS_NegaPulseDataAsset.LightColor: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_NegaPulseDataAsset.Contrast` [unknown]: Recover runtime semantics for BCS_NegaPulseDataAsset.Contrast: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_NegaPulseDataAsset.Nega` [unknown]: Recover runtime semantics for BCS_NegaPulseDataAsset.Nega: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_NegaPulseDataAsset.NormalNegaScale` [unknown]: Recover runtime semantics for BCS_NegaPulseDataAsset.NormalNegaScale: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_NegaPulseDataAsset.BustNegaScale` [unknown]: Recover CDO default and semantics for BCS_NegaPulseDataAsset.BustNegaScale: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_NegaPulseDataAsset.Zoom` [unknown]: Recover CDO default and semantics for BCS_NegaPulseDataAsset.Zoom: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_NegaPulseDataAsset.ColorShift` [unknown]: Recover runtime semantics for BCS_NegaPulseDataAsset.ColorShift: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_NegaPulseDataAsset.BeatCount` [unknown]: Recover CDO default and semantics for BCS_NegaPulseDataAsset.BeatCount: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_NegaPulseDataAsset.BeatInterval` [unknown]: Recover CDO default and semantics for BCS_NegaPulseDataAsset.BeatInterval: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_NegaPulseDataAsset.BeatStrengthDecay` [unknown]: Recover CDO default and semantics for BCS_NegaPulseDataAsset.BeatStrengthDecay: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_NegaPulseDataAsset.BeatSound` [unknown]: Recover runtime semantics for BCS_NegaPulseDataAsset.BeatSound: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_NegaPulseDataAsset.BeatSoundVolume` [unknown]: Recover runtime semantics for BCS_NegaPulseDataAsset.BeatSoundVolume: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_NegaPulseDataAsset.BustBeatSoundVolume` [unknown]: Recover CDO default and semantics for BCS_NegaPulseDataAsset.BustBeatSoundVolume: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.

### `BCS_PostProcessDarkBlendable`

- assets extracted **0** (inventory 2) · fields **4** (own 4, super `DataAsset`)
- reflection: registration_func_va=0x144d0b8c0, class_slot_va=0x148afe4f0, record_file_offset=0x78fc6e0, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `DA_PPDark_MainGame`, `DA_PPDark_SearchLose`

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `Material` | `UObject*` | `BCS_PostProcessDarkBlendable` | 0 | 0 | — | no extracted assets | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 1 | `DarkAdd` | `float32` | `BCS_PostProcessDarkBlendable` | 0 | 0 | — | no extracted assets | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 2 | `NoiseAdd` | `float32` | `BCS_PostProcessDarkBlendable` | 0 | 0 | — | no extracted assets | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 3 | `NoiseSpeed` | `float32` | `BCS_PostProcessDarkBlendable` | 0 | 0 | — | no extracted assets | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |

Follow-up probes:
- `BCS_PostProcessDarkBlendable.Material` [unknown]: Recover CDO default and semantics for BCS_PostProcessDarkBlendable.Material: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_PostProcessDarkBlendable.DarkAdd` [unknown]: Recover CDO default and semantics for BCS_PostProcessDarkBlendable.DarkAdd: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_PostProcessDarkBlendable.NoiseAdd` [unknown]: Recover CDO default and semantics for BCS_PostProcessDarkBlendable.NoiseAdd: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_PostProcessDarkBlendable.NoiseSpeed` [unknown]: Recover CDO default and semantics for BCS_PostProcessDarkBlendable.NoiseSpeed: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.

### `BCS_SearchModeCharacterDataAsset`

- assets extracted **1** (inventory 1) · fields **1** (own 1, super `DataAsset`) · source `data/character_setup.json`
- reflection: registration_func_va=0x144d07df0, class_slot_va=0x148afda40, record_file_offset=0x78d5af8, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `Data_PlayerSearch`
- assets: `Data_PlayerSearch`

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `PropertyBag` | `InstancedPropertyBag` | `BCS_SearchModeCharacterDataAsset` | 0 | 1 | — | unrecovered (never serialized) | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [search_mode.md#L215, search_mode.md#L686] |

Follow-up probes:
- `BCS_SearchModeCharacterDataAsset.PropertyBag` [partial]: Recover CDO default and semantics for BCS_SearchModeCharacterDataAsset.PropertyBag: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.

### `BCS_SkillItemDataAsset`

- assets extracted **21** (inventory 21) · fields **23** (own 23, super `DataAsset`) · source `data/skill_items.json`
- reflection: registration_func_va=0x144cff420, class_slot_va=0x148afe1d8, record_file_offset=0x78ef720, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `DA_SkillItemV2_0001`, `DA_SkillItemV2_0002`, `DA_SkillItemV2_0003`, `DA_SkillItemV2_0004`, `DA_SkillItemV2_0005`, `DA_SkillItemV2_0006`, `DA_SkillItemV2_0007`, `DA_SkillItemV2_0008`, `DA_SkillItemV2_0009`, `DA_SkillItemV2_0010`, `DA_SkillItemV2_0101`, `DA_SkillItemV2_0102`
- assets (21): `DA_SkillItemV2_0001`, `DA_SkillItemV2_0002`, `DA_SkillItemV2_0003`, `DA_SkillItemV2_0004`, `DA_SkillItemV2_0005`, `DA_SkillItemV2_0006`, `DA_SkillItemV2_0007`, `DA_SkillItemV2_0008`, … (13 more, full list in JSON)

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `bIsEnabled` | `bool` | `BCS_SkillItemDataAsset` | 3 | 18 | true=0, false=3 | inferred true (serialization) | partial — Serialized false on 3 legacy assets (DA_SkillItem_0006..0008); omitted on the other 18. Likely an enable flag with CDO default true, but de… |
| 1 | `bIsSpecial` | `bool` | `BCS_SkillItemDataAsset` | 18 | 3 | true=18, false=0 | inferred false (serialization) | partial — Serialized true on 18/21 skill items; likely special-item classification used by draw/UI logic; consumer not traced in p58. |
| 2 | `SkillItemID` | `int32` | `BCS_SkillItemDataAsset` | 21 | 0 | distinct=18, values=1,2,3,4,5,6,7,8,9,10,101,102… | serialized in all | confirmed — Integer skill-item identity: V2 active 1..10, buff/debuff 101..104/201..204, legacy key items 6..8 (as observed across the 21 assets); used… |
| 3 | `ItemName` | `FText` | `BCS_SkillItemDataAsset` | 21 | 0 | keys=18: SYS_00TRK_01_00, SYS_00TRK_02_00, SYS_00TRK_03_00, SYS_00TRK_04_00…; literals=3: ファムの鍵, 金の鍵, 銀の鍵 | serialized in all | confirmed — FText display name: 18 V2 items reference DA_LocalizeTextData_Trick keys (all resolve, 15 languages); the 3 legacy items DA_SkillItem_0006.… |
| 4 | `Icon` | `UObject*` | `BCS_SkillItemDataAsset` | 21 | 0 | refs=21, distinct=21 [T_CARD_I_00_Check_010_LEVEL1,T_CARD_I_00_Twohand_020_LEVEL1,T_CARD_I_01_Breakthrough_080_LEVEL1,T_CARD_I_01_Cooldown_030_LEVEL1] | serialized in all | confirmed — Soft-object icon texture reference; present on all 21 assets and all targets present in the package index. |
| 5 | `DescriptionImage` | `TSoftObjectPtr` | `BCS_SkillItemDataAsset` | 10 | 11 | refs=10, distinct=8 [T_BOTTLE_I_01_Asmoretto_070,T_BOTTLE_I_01_Beelzebourbon_110,T_BOTTLE_I_01_Belphemead_060,T_BOTTLE_I_01_Leviavit_100] | unrecovered where omitted | partial — Optional soft-object texture (glass/bottle illustration) serialized on 10/21 assets; UI consumer not verified in p58. |
| 6 | `DescriptionImageScale` | `float32` | `BCS_SkillItemDataAsset` | 3 | 18 | distinct=1, values=0.68 | unrecovered where omitted | partial — Float scale serialized as 0.68 on 3/21 assets; likely scales DescriptionImage in UI; consumer not verified in p58. |
| 7 | `RandomDrawRate` | `int32` | `BCS_SkillItemDataAsset` | 3 | 18 | distinct=3, values=10,20,70 | unrecovered where omitted | partial — Integer draw rate serialized on 3 items (Check=70, Double-Fist=20, Cool Off=10); exact use in selection weighed against deck/level logic no… |
| 8 | `HandCountDrawDecay` | `float32` | `BCS_SkillItemDataAsset` | 2 | 19 | distinct=1, values=0.7 | unrecovered where omitted | partial — Float decay 0.7 serialized on 2 items (Double-Fist, Cool Off); likely reduces draw rate with hand count; formula not recovered in p58. |
| 9 | `RequiredAlcohol` | `int32` | `BCS_SkillItemDataAsset` | 9 | 12 | distinct=3, values=1,2,10 | unrecovered where omitted | partial — Integer alcohol requirement serialized on 9 items (values 1, 2, 10); rank-specific thresholds live in RankRequiredAlcohol. Display string S… |
| 10 | `bRequiredAlcoholIsPercentage` | `bool` | `BCS_SkillItemDataAsset` | 0 | 21 | — | unrecovered (never serialized) | unknown — Declared bool; omitted in all 21 extracted skill items; default and whether percent mode is used unrecovered. |
| 11 | `RankRequiredAlcohol` | `TArray<int32>` | `BCS_SkillItemDataAsset` | 10 | 11 | len 4..4 (40 elems); distinct=16, values=-4,-3,-2,-1,1,2,10,13,14,22,25,26… | unrecovered where omitted | partial — Array<int> serialized on 10 items (4 thresholds per item, e.g. Check [1,13,25,37], Pukey Kiss [-4,-3,-2,-1] with OffsetFromAlcoholMax); con… |
| 12 | `RankRequiredAlcoholMode` | `EBCS_RankRequiredAlcoholMode(byte)` | `BCS_SkillItemDataAsset` | 1 | 20 | values=OffsetFromAlcoholMax | unrecovered where omitted | partial — Enum EBCS_RankRequiredAlcoholMode; serialized only as OffsetFromAlcoholMax on Pukey Kiss (DA_SkillItemV2_0009); omitted elsewhere (candidat… |
| 13 | `bCanSelect` | `bool` | `BCS_SkillItemDataAsset` | 8 | 13 | true=0, false=8 | inferred true (serialization) | partial — Bool serialized false on 8/21 assets; likely controls whether the skill can be selected/offered in some context; consumer not traced in p58. |
| 14 | `bRequiresUnopenedGlass` | `bool` | `BCS_SkillItemDataAsset` | 1 | 20 | true=1, false=0 | inferred false (serialization) | partial — Bool true on 1 asset (DA_SkillItemV2_0001 Check); perGlass condition; exact consumer not traced in p58. |
| 15 | `bAutoRemove` | `bool` | `BCS_SkillItemDataAsset` | 8 | 13 | true=8, false=0 | inferred false (serialization) | partial — Bool true on 8 assets; likely removes the skill item automatically after use; consumer unverified in p58. |
| 16 | `AutoRemoveRemainTurn` | `int32` | `BCS_SkillItemDataAsset` | 8 | 13 | distinct=1, values=2 | unrecovered where omitted | partial — Int serialized as 2 on the 8 bAutoRemove assets; likely remaining turns before auto-removal; consumer unverified in p58. |
| 17 | `SkillDataMap` | `TMap<EBCS_SkillType(byte), BCS_SkillData>` | `BCS_SkillItemDataAsset` | 21 | 0 | entries=24; key=values=ActiveSkill,BuffDebuff,Immediately; value={Icons=len 0..4 (48 elems); refs=48, distinct=48; SkillName=keys=18: SYS_00TRK_01_00, SYS_00TR… | serialized in all | confirmed — Map<EBCS_SkillType, BCS_SkillData> serialized as Key/Value list on all 21 assets; BCS_SkillData holds Icons, SkillName FText, SkillType, bF… |
| 18 | `MovieBackFlipbook` | `TSoftObjectPtr` | `BCS_SkillItemDataAsset` | 0 | 21 | — | unrecovered (never serialized) | unknown — Declared soft-object flipbook; omitted in all 21 extracted skill items; default and runtime use unrecovered. |
| 19 | `bNoFadeOnMovieFinish` | `bool` | `BCS_SkillItemDataAsset` | 1 | 20 | true=1, false=0 | inferred false (serialization) | partial — Bool true on 1 asset (DA_SkillItemV2_0005 Bell of Confusion); likely suppresses fade after its movie; consumer unverified in p58. |
| 20 | `Source` | `UObject*` | `BCS_SkillItemDataAsset` | 0 | 21 | — | unrecovered (never serialized) | unknown — Declared object ref; omitted in all 21 extracted skill items; default and runtime use unrecovered. |
| 21 | `bIsSealed` | `bool` | `BCS_SkillItemDataAsset` | 0 | 21 | — | unrecovered (never serialized) | unknown — Declared bool; omitted in all 21 extracted skill items (possibly runtime seal state rather than authored data); default unrecovered. |
| 22 | `bIsFaceDown` | `bool` | `BCS_SkillItemDataAsset` | 0 | 21 | — | unrecovered (never serialized) | unknown — Declared bool; omitted in all 21 extracted skill items (possibly runtime face-down state); default unrecovered. |

Follow-up probes:
- `BCS_SkillItemDataAsset.bIsEnabled` [partial]: Recover runtime semantics for BCS_SkillItemDataAsset.bIsEnabled: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SkillItemDataAsset.bIsSpecial` [partial]: Recover runtime semantics for BCS_SkillItemDataAsset.bIsSpecial: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SkillItemDataAsset.DescriptionImage` [partial]: Recover runtime semantics for BCS_SkillItemDataAsset.DescriptionImage: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SkillItemDataAsset.DescriptionImageScale` [partial]: Recover runtime semantics for BCS_SkillItemDataAsset.DescriptionImageScale: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SkillItemDataAsset.RandomDrawRate` [partial]: Recover runtime semantics for BCS_SkillItemDataAsset.RandomDrawRate: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SkillItemDataAsset.HandCountDrawDecay` [partial]: Recover runtime semantics for BCS_SkillItemDataAsset.HandCountDrawDecay: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SkillItemDataAsset.RequiredAlcohol` [partial]: Recover runtime semantics for BCS_SkillItemDataAsset.RequiredAlcohol: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SkillItemDataAsset.bRequiredAlcoholIsPercentage` [unknown]: Dump CDO / disassemble BCS_SkillItemDataAsset __DefaultConstructor and xref reader in rank/requirement check helper (GetEffectiveTrickRequiredAlcohol 0x144d1f650, p39).
- `BCS_SkillItemDataAsset.RankRequiredAlcohol` [partial]: Recover runtime semantics for BCS_SkillItemDataAsset.RankRequiredAlcohol: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SkillItemDataAsset.RankRequiredAlcoholMode` [partial]: Recover runtime semantics for BCS_SkillItemDataAsset.RankRequiredAlcoholMode: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SkillItemDataAsset.bCanSelect` [partial]: Recover runtime semantics for BCS_SkillItemDataAsset.bCanSelect: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SkillItemDataAsset.bRequiresUnopenedGlass` [partial]: Recover runtime semantics for BCS_SkillItemDataAsset.bRequiresUnopenedGlass: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SkillItemDataAsset.bAutoRemove` [partial]: Recover runtime semantics for BCS_SkillItemDataAsset.bAutoRemove: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SkillItemDataAsset.AutoRemoveRemainTurn` [partial]: Recover runtime semantics for BCS_SkillItemDataAsset.AutoRemoveRemainTurn: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SkillItemDataAsset.MovieBackFlipbook` [unknown]: Recover CDO default via __DefaultConstructor/CDO dump; xref PaperFlipbook reader in skill movie/UI widgets.
- `BCS_SkillItemDataAsset.bNoFadeOnMovieFinish` [partial]: Recover runtime semantics for BCS_SkillItemDataAsset.bNoFadeOnMovieFinish: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SkillItemDataAsset.Source` [unknown]: Recover CDO default via __DefaultConstructor/CDO dump; xref UObject* Source reader in skill item grant/upgrade code.
- `BCS_SkillItemDataAsset.bIsSealed` [unknown]: Dump CDO default; verify whether runtime seal state (BCS_FamSkillAbility_SealRandomTricks) reads/writes this property or a component field.
- `BCS_SkillItemDataAsset.bIsFaceDown` [unknown]: Dump CDO default; xref face-down UI/card state reader (likely runtime display state, not authored).

### `BCS_SkillItemDeckDataAsset`

- assets extracted **1** (inventory 1) · fields **1** (own 1, super `DataAsset`) · source `data/fam_skill_deck.json`
- reflection: registration_func_va=0x144d08570, class_slot_va=0x148afe370, record_file_offset=0x78f80d0, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `DA_FamSkillItem_Deck`
- assets: `DA_FamSkillItem_Deck`

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `DeckItems` | `TArray<BCS_FamSkillItemDeckItem>` | `BCS_SkillItemDeckDataAsset` | 1 | 0 | len 20..20 (20 elems); {SkillItemDataAsset=refs=0, distinct=0; NeedRoundCount=distinct=1, values=0} | serialized in all | partial — Array<BCS_FamSkillItemDeckItem> with 20 entries, each {SkillItemDataAsset: null, NeedRoundCount: 0} in the extracted asset; likely runtime … |

Follow-up probes:
- `BCS_SkillItemDeckDataAsset.DeckItems` [partial]: Recover runtime semantics for BCS_SkillItemDeckDataAsset.DeckItems: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.

### `BCS_SoulDataAsset`

- assets extracted **54** (inventory 54) · fields **23** (own 23, super `DataAsset`) · source `data/souls.json`
- reflection: registration_func_va=0x144d063e0, class_slot_va=0x148afd7a0, record_file_offset=0x78cfe70, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `DA_Soul_Common_Blessed01`, `DA_Soul_Common_Drunkard01`, `DA_Soul_Common_Envy05`, `DA_Soul_Common_Gluttony05`, `DA_Soul_Common_Greed05`, `DA_Soul_Common_Lust05`, `DA_Soul_Common_Miser01`, `DA_Soul_Common_Pride05`, `DA_Soul_Common_Rejection01`, `DA_Soul_Common_Sloth05`, `DA_Soul_Common_Wrath05`, `DA_Soul_Special_Gold01`
- assets (54): `DA_Soul_Common_Blessed01`, `DA_Soul_Common_Drunkard01`, `DA_Soul_Common_Envy05`, `DA_Soul_Common_Gluttony05`, `DA_Soul_Common_Greed05`, `DA_Soul_Common_Lust05`, `DA_Soul_Common_Miser01`, `DA_Soul_Common_Pride05`, … (46 more, full list in JSON)

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `bIsEnabled` | `bool` | `BCS_SoulDataAsset` | 0 | 54 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 1 | `SoulID` | `FName` | `BCS_SoulDataAsset` | 54 | 0 | distinct=54: SOULS_COMMON_BLESSED01,SOULS_COMMON_DRUNKARD01,SOULS_COMMON_ENVY05,SOULS_COMMON_GLUTTONY05,SOULS_COMMON_GREED05,SOULS_COMMON_LUST05 | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 2 | `Category` | `EBCS_SoulCategory(byte)` | `BCS_SoulDataAsset` | 43 | 11 | values=Special,Unique | unrecovered where omitted | unknown — Serialized field; runtime semantics not recovered. |
| 3 | `SoulName` | `FText` | `BCS_SoulDataAsset` | 54 | 0 | keys=54: SOULS_COMMON_BLESSED01_NAME, SOULS_COMMON_DRUNKARD01_NAME, SOULS_COMMON_ENVY05_NAME, SOULS_COMMON_GLUTTONY05_NAME… | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 4 | `DescriptionMain` | `FText` | `BCS_SoulDataAsset` | 54 | 0 | keys=54: SOULS_COMMON_BLESSED01_010, SOULS_COMMON_DRUNKARD01_010, SOULS_COMMON_ENVY05_010, SOULS_COMMON_GLUTTONY05_010… | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 5 | `DescriptionSub` | `FText` | `BCS_SoulDataAsset` | 54 | 0 | keys=54: SOULS_COMMON_BLESSED01_TEXT, SOULS_COMMON_DRUNKARD01_TEXT, SOULS_COMMON_ENVY05_TEXT, SOULS_COMMON_GLUTTONY05_TEXT… | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 6 | `AcceptDescription` | `FText` | `BCS_SoulDataAsset` | 54 | 0 | keys=54: SOULS_COMMON_BLESSED01_020, SOULS_COMMON_DRUNKARD01_020, SOULS_COMMON_ENVY05_020, SOULS_COMMON_GLUTTONY05_020… | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 7 | `ChoiceAcceptText` | `FText` | `BCS_SoulDataAsset` | 2 | 52 | keys=1: SYS_05BTN_DRK_SOUL_000 | unrecovered where omitted | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [search_mode.md#L320] |
| 8 | `ChoiceRejectText` | `FText` | `BCS_SoulDataAsset` | 2 | 52 | keys=1: SYS_05BTN_DRK_SOUL_010 | unrecovered where omitted | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [search_mode.md#L320] |
| 9 | `IconFlipbook` | `TSoftObjectPtr` | `BCS_SoulDataAsset` | 54 | 0 | refs=54, distinct=13 [PF_GHOST_A,PF_GHOST_A_00_GoldKey,PF_GHOST_A_00_SilverKey,PF_GHOST_A_01_NormalTrick] | serialized in all | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [search_mode.md#L708] |
| 10 | `MenuIconFlipbook` | `TSoftObjectPtr` | `BCS_SoulDataAsset` | 54 | 0 | refs=54, distinct=13 [PF_GHOST_A_00_GoldKey_Menu,PF_GHOST_A_00_SilverKey_Menu,PF_GHOST_A_01_NormalTrick_Menu,PF_GHOST_A_01_SpecialTrick_050_Menu] | serialized in all | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [search_mode.md#L708] |
| 11 | `RequiredCoin` | `int32` | `BCS_SoulDataAsset` | 52 | 2 | distinct=2, values=10,50 | unrecovered where omitted | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [search_mode.md#L293, search_mode.md#L302] |
| 12 | `DrawWeight` | `int32` | `BCS_SoulDataAsset` | 38 | 16 | distinct=4, values=5,10,15,20 | unrecovered where omitted | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [search_mode.md#L302, search_mode.md#L331] |
| 13 | `DrawSeriesID` | `FName` | `BCS_SoulDataAsset` | 38 | 16 | distinct=9: Dareka,Envy,Gluttony,Greed,Lust,Pride | unrecovered where omitted | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [search_mode.md#L296, search_mode.md#L302] |
| 14 | `AppearOn` | `EBCS_SoulSearchResult(byte)` | `BCS_SoulDataAsset` | 3 | 51 | values=Lose | unrecovered where omitted | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [search_mode.md#L134, search_mode.md#L177] |
| 15 | `AppearCondition` | `BCS_SoulAppearCondition` | `BCS_SoulDataAsset` | 42 | 12 | {MinGameLevel=distinct=4, values=2,3,4,5; AllowedGameLevels=len 1..1 (2 elems); distinct=2, values=1,2; RequiredLevelWinCount=distinct=1, values=3; RequiredUnl… | unrecovered where omitted | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [search_mode.md#L322, search_mode.md#L333] |
| 16 | `bGuaranteedWhenAvailable` | `bool` | `BCS_SoulDataAsset` | 5 | 49 | true=5, false=0 | inferred false (serialization) | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [search_mode.md#L295] |
| 17 | `FixedSpotCandidates` | `TArray<EBCS_SearchModeInteractPointID(byte)>` | `BCS_SoulDataAsset` | 5 | 49 | len 1..1 (5 elems); values=ToiletMirror,WallMirror | unrecovered where omitted | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [search_mode.md#L157, search_mode.md#L320] |
| 18 | `SupersedesSoulIDs` | `TArray<FName>` | `BCS_SoulDataAsset` | 0 | 54 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 19 | `AcquireEffect` | `BCS_SoulAcquireEffect` | `BCS_SoulDataAsset` | 33 | 21 | {UnlockDrinks=len 1..1 (7 elems); refs=7, distinct=7; RankUpSkillItems=len 1..3 (30 elems); refs=30, distinct=10; RankUpTo=distinct=3, values=1,2,3; GrantKeyIt… | unrecovered where omitted | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [search_mode.md#L322, search_mode.md#L335] |
| 20 | `AcquireScript` | `TSoftObjectPtr` | `BCS_SoulDataAsset` | 2 | 52 | refs=2, distinct=2 [CS_Search_GetKey_Gold,CS_Search_GetKey_Silver] | unrecovered where omitted | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [search_mode.md#L297, search_mode.md#L324] |
| 21 | `PassiveEffect` | `BCS_SoulPassiveEffect` | `BCS_SoulDataAsset` | 12 | 42 | {AlcoholMaxBonus=distinct=3, values=5,8,12; FreeChangeCountBonus=distinct=1, values=1; HandLimitBonus=distinct=1, values=1} | unrecovered where omitted | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [search_mode.md#L320, search_mode.md#L333] |
| 22 | `NextRoundEffect` | `BCS_SoulNextRoundEffect` | `BCS_SoulDataAsset` | 11 | 43 | {CoinGainedMultiplier=distinct=1, values=2.0; FreeChangeCountBonus=distinct=1, values=1; AlcoholMaxBonus=distinct=1, values=6; RequiredAlcoholOffset=distinct=1… | unrecovered where omitted | partial — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. [search_mode.md#L306, search_mode.md#L307] |

Follow-up probes:
- `BCS_SoulDataAsset.bIsEnabled` [unknown]: Recover CDO default and semantics for BCS_SoulDataAsset.bIsEnabled: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_SoulDataAsset.SoulID` [unknown]: Recover runtime semantics for BCS_SoulDataAsset.SoulID: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SoulDataAsset.Category` [unknown]: Recover runtime semantics for BCS_SoulDataAsset.Category: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SoulDataAsset.SoulName` [unknown]: Recover runtime semantics for BCS_SoulDataAsset.SoulName: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SoulDataAsset.DescriptionMain` [unknown]: Recover runtime semantics for BCS_SoulDataAsset.DescriptionMain: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SoulDataAsset.DescriptionSub` [unknown]: Recover runtime semantics for BCS_SoulDataAsset.DescriptionSub: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SoulDataAsset.AcceptDescription` [unknown]: Recover runtime semantics for BCS_SoulDataAsset.AcceptDescription: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SoulDataAsset.ChoiceAcceptText` [partial]: Recover runtime semantics for BCS_SoulDataAsset.ChoiceAcceptText: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SoulDataAsset.ChoiceRejectText` [partial]: Recover runtime semantics for BCS_SoulDataAsset.ChoiceRejectText: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SoulDataAsset.IconFlipbook` [partial]: Recover runtime semantics for BCS_SoulDataAsset.IconFlipbook: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SoulDataAsset.MenuIconFlipbook` [partial]: Recover runtime semantics for BCS_SoulDataAsset.MenuIconFlipbook: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SoulDataAsset.RequiredCoin` [partial]: Recover runtime semantics for BCS_SoulDataAsset.RequiredCoin: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SoulDataAsset.DrawWeight` [partial]: Recover runtime semantics for BCS_SoulDataAsset.DrawWeight: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SoulDataAsset.DrawSeriesID` [partial]: Recover runtime semantics for BCS_SoulDataAsset.DrawSeriesID: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SoulDataAsset.AppearOn` [partial]: Recover runtime semantics for BCS_SoulDataAsset.AppearOn: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SoulDataAsset.AppearCondition` [partial]: Recover runtime semantics for BCS_SoulDataAsset.AppearCondition: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SoulDataAsset.bGuaranteedWhenAvailable` [partial]: Recover runtime semantics for BCS_SoulDataAsset.bGuaranteedWhenAvailable: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SoulDataAsset.FixedSpotCandidates` [partial]: Recover runtime semantics for BCS_SoulDataAsset.FixedSpotCandidates: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SoulDataAsset.SupersedesSoulIDs` [unknown]: Recover CDO default and semantics for BCS_SoulDataAsset.SupersedesSoulIDs: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_SoulDataAsset.AcquireEffect` [partial]: Recover runtime semantics for BCS_SoulDataAsset.AcquireEffect: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SoulDataAsset.AcquireScript` [partial]: Recover runtime semantics for BCS_SoulDataAsset.AcquireScript: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SoulDataAsset.PassiveEffect` [partial]: Recover runtime semantics for BCS_SoulDataAsset.PassiveEffect: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_SoulDataAsset.NextRoundEffect` [partial]: Recover runtime semantics for BCS_SoulDataAsset.NextRoundEffect: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.

### `BCS_StaffRollDataAsset`

- assets extracted **3** (inventory 3) · fields **28** (own 28, super `PrimaryDataAsset`) · source `ui/staff_rolls.json`
- reflection: registration_func_va=0x144d30060, class_slot_va=0x148affd70, record_file_offset=0x7924d00, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `DA_StaffRoll`, `DA_StaffRoll_END020`, `DA_StaffRoll_Ending`
- assets: `DA_StaffRoll`, `DA_StaffRoll_END020`, `DA_StaffRoll_Ending`

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `Entries` | `TArray<BCS_StaffRollEntry>` | `BCS_StaffRollDataAsset` | 3 | 0 | len 19..19 (57 elems); {Type=values=Name,Role,Space,Title; Text=literals=9: Art, PUKEY GODDESS SHOT TRICK, Planning; null=21} | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 1 | `FontObject` | `UObject*` | `BCS_StaffRollDataAsset` | 3 | 0 | refs=3, distinct=1 [Font_Main] | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 2 | `TitleFontSize` | `int32` | `BCS_StaffRollDataAsset` | 0 | 3 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 3 | `RoleFontSize` | `int32` | `BCS_StaffRollDataAsset` | 0 | 3 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 4 | `NameFontSize` | `int32` | `BCS_StaffRollDataAsset` | 0 | 3 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 5 | `LineSpacing` | `float32` | `BCS_StaffRollDataAsset` | 3 | 0 | distinct=1, values=10.0 | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 6 | `SpaceHeight` | `float32` | `BCS_StaffRollDataAsset` | 0 | 3 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 7 | `TextColor` | `LinearColor` | `BCS_StaffRollDataAsset` | 0 | 3 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 8 | `RoleColor` | `LinearColor` | `BCS_StaffRollDataAsset` | 0 | 3 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 9 | `RowsTable` | `UObject*` | `BCS_StaffRollDataAsset` | 3 | 0 | refs=3, distinct=2 [DT_StaffRoll,DT_StaffRoll_Ending] | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 10 | `HeadingStyle` | `BCS_StaffRollTextStyle` | `BCS_StaffRollDataAsset` | 3 | 0 | {FontSize=distinct=1, values=44} | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 11 | `RoleStyle` | `BCS_StaffRollTextStyle` | `BCS_StaffRollDataAsset` | 3 | 0 | {FontSize=distinct=1, values=26} | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 12 | `NameStyle` | `BCS_StaffRollTextStyle` | `BCS_StaffRollDataAsset` | 3 | 0 | {FontSize=distinct=1, values=32} | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 13 | `CenterOverrides` | `TArray<BCS_StaffRollCenterOverride>` | `BCS_StaffRollDataAsset` | 3 | 0 | len 5..5 (15 elems); {Text=distinct=5: CHEERS, DARLING!,DEMON'S SHOT,PRODUCER & DIRECTOR,WHO YOU(Fuyuki Hayashi),アライアンス・アーツのロゴ; bUseImage=true=3, false=12; Ima… | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 14 | `NameOnlySections` | `TArray<FString>` | `BCS_StaffRollDataAsset` | 0 | 3 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 15 | `ColumnGap` | `float32` | `BCS_StaffRollDataAsset` | 0 | 3 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 16 | `BlankRowHeight` | `float32` | `BCS_StaffRollDataAsset` | 3 | 0 | distinct=1, values=32.0 | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 17 | `MaxConsecutiveBlankRows` | `int32` | `BCS_StaffRollDataAsset` | 2 | 1 | distinct=1, values=30 | unrecovered where omitted | unknown — Serialized field; runtime semantics not recovered. |
| 18 | `TargetDurationSeconds` | `float32` | `BCS_StaffRollDataAsset` | 2 | 1 | distinct=2, values=115.9,135.74 | unrecovered where omitted | unknown — Serialized field; runtime semantics not recovered. |
| 19 | `Background` | `UObject*` | `BCS_StaffRollDataAsset` | 0 | 3 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 20 | `BackgroundColor` | `LinearColor` | `BCS_StaffRollDataAsset` | 0 | 3 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 21 | `ScrollSpeed` | `float32` | `BCS_StaffRollDataAsset` | 3 | 0 | distinct=1, values=245.0 | serialized in all | unknown — Serialized field; runtime semantics not recovered. |
| 22 | `StartDelaySeconds` | `float32` | `BCS_StaffRollDataAsset` | 0 | 3 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 23 | `EndHoldSeconds` | `float32` | `BCS_StaffRollDataAsset` | 2 | 1 | distinct=1, values=3.0 | unrecovered where omitted | unknown — Serialized field; runtime semantics not recovered. |
| 24 | `bAllowSkip` | `bool` | `BCS_StaffRollDataAsset` | 1 | 2 | true=1, false=0 | inferred false (serialization) | unknown — Serialized field; runtime semantics not recovered. |
| 25 | `SkipButtonClass` | `UClass*` | `BCS_StaffRollDataAsset` | 2 | 1 | refs=2, distinct=1 [WB_Common_SkipButton] | unrecovered where omitted | unknown — Serialized field; runtime semantics not recovered. |
| 26 | `SkipButtonOffset` | `Vector2D` | `BCS_StaffRollDataAsset` | 0 | 3 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |
| 27 | `SkipBGMFadeSeconds` | `float32` | `BCS_StaffRollDataAsset` | 0 | 3 | — | unrecovered (never serialized) | unknown — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. |

Follow-up probes:
- `BCS_StaffRollDataAsset.Entries` [unknown]: Recover runtime semantics for BCS_StaffRollDataAsset.Entries: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_StaffRollDataAsset.FontObject` [unknown]: Recover runtime semantics for BCS_StaffRollDataAsset.FontObject: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_StaffRollDataAsset.TitleFontSize` [unknown]: Recover CDO default and semantics for BCS_StaffRollDataAsset.TitleFontSize: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_StaffRollDataAsset.RoleFontSize` [unknown]: Recover CDO default and semantics for BCS_StaffRollDataAsset.RoleFontSize: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_StaffRollDataAsset.NameFontSize` [unknown]: Recover CDO default and semantics for BCS_StaffRollDataAsset.NameFontSize: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_StaffRollDataAsset.LineSpacing` [unknown]: Recover runtime semantics for BCS_StaffRollDataAsset.LineSpacing: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_StaffRollDataAsset.SpaceHeight` [unknown]: Recover CDO default and semantics for BCS_StaffRollDataAsset.SpaceHeight: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_StaffRollDataAsset.TextColor` [unknown]: Recover CDO default and semantics for BCS_StaffRollDataAsset.TextColor: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_StaffRollDataAsset.RoleColor` [unknown]: Recover CDO default and semantics for BCS_StaffRollDataAsset.RoleColor: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_StaffRollDataAsset.RowsTable` [unknown]: Recover runtime semantics for BCS_StaffRollDataAsset.RowsTable: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_StaffRollDataAsset.HeadingStyle` [unknown]: Recover runtime semantics for BCS_StaffRollDataAsset.HeadingStyle: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_StaffRollDataAsset.RoleStyle` [unknown]: Recover runtime semantics for BCS_StaffRollDataAsset.RoleStyle: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_StaffRollDataAsset.NameStyle` [unknown]: Recover runtime semantics for BCS_StaffRollDataAsset.NameStyle: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_StaffRollDataAsset.CenterOverrides` [unknown]: Recover runtime semantics for BCS_StaffRollDataAsset.CenterOverrides: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_StaffRollDataAsset.NameOnlySections` [unknown]: Recover CDO default and semantics for BCS_StaffRollDataAsset.NameOnlySections: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_StaffRollDataAsset.ColumnGap` [unknown]: Recover CDO default and semantics for BCS_StaffRollDataAsset.ColumnGap: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_StaffRollDataAsset.BlankRowHeight` [unknown]: Recover runtime semantics for BCS_StaffRollDataAsset.BlankRowHeight: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_StaffRollDataAsset.MaxConsecutiveBlankRows` [unknown]: Recover runtime semantics for BCS_StaffRollDataAsset.MaxConsecutiveBlankRows: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_StaffRollDataAsset.TargetDurationSeconds` [unknown]: Recover runtime semantics for BCS_StaffRollDataAsset.TargetDurationSeconds: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_StaffRollDataAsset.Background` [unknown]: Recover CDO default and semantics for BCS_StaffRollDataAsset.Background: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_StaffRollDataAsset.BackgroundColor` [unknown]: Recover CDO default and semantics for BCS_StaffRollDataAsset.BackgroundColor: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_StaffRollDataAsset.ScrollSpeed` [unknown]: Recover runtime semantics for BCS_StaffRollDataAsset.ScrollSpeed: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_StaffRollDataAsset.StartDelaySeconds` [unknown]: Recover CDO default and semantics for BCS_StaffRollDataAsset.StartDelaySeconds: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_StaffRollDataAsset.EndHoldSeconds` [unknown]: Recover runtime semantics for BCS_StaffRollDataAsset.EndHoldSeconds: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_StaffRollDataAsset.bAllowSkip` [unknown]: Recover runtime semantics for BCS_StaffRollDataAsset.bAllowSkip: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_StaffRollDataAsset.SkipButtonClass` [unknown]: Recover runtime semantics for BCS_StaffRollDataAsset.SkipButtonClass: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BCS_StaffRollDataAsset.SkipButtonOffset` [unknown]: Recover CDO default and semantics for BCS_StaffRollDataAsset.SkipButtonOffset: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BCS_StaffRollDataAsset.SkipBGMFadeSeconds` [unknown]: Recover CDO default and semantics for BCS_StaffRollDataAsset.SkipBGMFadeSeconds: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.

### `BCS_TipsDataAsset`

- assets extracted **1** (inventory 1) · fields **1** (own 1, super `DataAsset`) · source `data/tips.json`
- reflection: registration_func_va=0x144d2f4e0, class_slot_va=0x148b00160, record_file_offset=0x792cfb8, source=analysis/gameplay/classes.json (native_classes)
- related_data_assets: `DA_Tips`
- assets: `DA_Tips`

| # | Field | Type | Declared in | Serialized | Omitted | Observed / range | Default | Semantics |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 0 | `Entries` | `TArray<BCS_TipsEntry>` | `BCS_TipsDataAsset` | 1 | 0 | len 17..17 (17 elems); {ID=distinct=17: Memo000,Memo010,Memo020,Memo030,Memo040,Memo050; Title=null=17; TextKey=distinct=17: SYS_DIALOGUE_FEMMEART_01,SYS_DIALO… | serialized in all | partial — Array<BCS_TipsEntry> serialized in DA_Tips; entries carry ID/TextKey/TextTable/Body/ListText fields; docs tips list describes usage. |

Follow-up probes:
- `BCS_TipsDataAsset.Entries` [partial]: Recover runtime semantics for BCS_TipsDataAsset.Entries: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.

## 3. DataTables

### `DT_PlayerLevelStatus` — row struct `BCS_PlayerLevelTableRow`, 20 rows

- source: `analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json`; asset `/Game/Bacchus/Gameplay/MainGame/DT_PlayerLevelStatus`; keys 1..20; rows sha256 `fe9419b3bacb1a9c583d076990f34218cf27bd60bdaaec6f631230e0c0e8c753`

| Key | XPToThisLevel | XPToThisLevelHard | AlcoholMax | TrickCount | HandLimit | LP | SoulCapacity | SoulVariety |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 0 | 0 | 15 | 0 | 2 | 0 | 3 | 7 |
| 2 | 30 | 33 | 16 | 0 | 3 | 0 | 3 | 7 |
| 3 | 33 | 38 | 17 | 0 | 3 | 1 | 3 | 7 |
| 4 | 37 | 44 | 18 | 0 | 3 | 1 | 3 | 7 |
| 5 | 41 | 50 | 19 | 0 | 3 | 1 | 4 | 7 |
| 6 | 45 | 57 | 20 | 1 | 4 | 2 | 4 | 7 |
| 7 | 50 | 64 | 21 | 1 | 4 | 2 | 4 | 7 |
| 8 | 54 | 71 | 22 | 1 | 4 | 2 | 4 | 10 |
| 9 | 59 | 79 | 23 | 1 | 4 | 2 | 4 | 10 |
| 10 | 64 | 87 | 24 | 1 | 4 | 3 | 5 | 10 |
| 11 | 69 | 96 | 25 | 1 | 5 | 3 | 5 | 10 |
| 12 | 75 | 105 | 26 | 1 | 5 | 3 | 5 | 10 |
| 13 | 80 | 114 | 27 | 1 | 5 | 3 | 5 | 10 |
| 14 | 86 | 124 | 28 | 1 | 5 | 3 | 5 | 10 |
| 15 | 92 | 134 | 29 | 2 | 5 | 3 | 6 | 13 |
| 16 | 98 | 145 | 30 | 2 | 6 | 3 | 6 | 13 |
| 17 | 105 | 156 | 31 | 2 | 6 | 3 | 6 | 13 |
| 18 | 111 | 167 | 32 | 2 | 6 | 3 | 6 | 13 |
| 19 | 118 | 179 | 33 | 2 | 6 | 3 | 6 | 13 |
| 20 | 125 | 191 | 34 | 2 | 7 | 3 | 7 | 13 |

| Field | Type | Serialized / Omitted rows | Observed | Default | Semantics |
| --- | --- | --- | --- | --- | --- |
| `XPToThisLevel` | `int32` | 20 / 0 | distinct=20, values=0,30,33,37,41,45,50,54,59,64,69,75… | serialized in all | partial — Normal-difficulty XP increment per level (20 rows, 0..125); docs table; native GetCumulativeXPTable (peer-reported exec 0x144d1eac0 / impl … |
| `XPToThisLevelHard` | `int32` | 20 / 0 | distinct=20, values=0,33,38,44,50,57,64,71,79,87,96,105… | serialized in all | partial — Hard-difficulty XP increment per level (20 rows, 0..191); prefix-summed via row +0xc when >=0 else normal +0x8 (GetCumulativeXPTable, p07/p… |
| `AlcoholMax` | `int32` | 20 / 0 | distinct=20, values=15,16,17,18,19,20,21,22,23,24,25,26… | serialized in all | partial — Per-level alcohol maximum (15..34); docs scoring table lists values; runtime consumption in player progress not traced in p58. |
| `TrickCount` | `int32` | 20 / 0 | distinct=3, values=0,1,2 | serialized in all | partial — Per-level trick count (0..2); docs scoring table lists values; runtime consumption not traced in p58. |
| `HandLimit` | `int32` | 20 / 0 | distinct=6, values=2,3,4,5,6,7 | serialized in all | partial — Per-level hand limit (2..7); docs scoring table lists values; runtime consumption not traced in p58. |
| `LP` | `int32` | 20 / 0 | distinct=4, values=0,1,2,3 | serialized in all | partial — Per-level LP value (0..3); docs scoring table lists values; native GetLP consumer tracked under p07/p72. |
| `SoulCapacity` | `int32` | 20 / 0 | distinct=5, values=3,4,5,6,7 | serialized in all | partial — Per-level soul capacity (docs header SoulCap, values 3..7); runtime consumption not traced in p58. |
| `SoulVariety` | `int32` | 20 / 0 | distinct=3, values=7,10,13 | serialized in all | partial — Per-level soul variety (docs header SoulVar, values 7/10/13); runtime consumption not traced in p58. |

- probe `BCS_PlayerLevelTableRow.XPToThisLevel` [partial]: Recover runtime semantics for table row BCS_PlayerLevelTableRow.XPToThisLevel: xref readers in native UFunction tables/Blueprint bytecode and confirm observed value meaning.
- probe `BCS_PlayerLevelTableRow.XPToThisLevelHard` [partial]: Recover runtime semantics for table row BCS_PlayerLevelTableRow.XPToThisLevelHard: xref readers in native UFunction tables/Blueprint bytecode and confirm observed value meaning.
- probe `BCS_PlayerLevelTableRow.AlcoholMax` [partial]: Recover runtime semantics for table row BCS_PlayerLevelTableRow.AlcoholMax: xref readers in native UFunction tables/Blueprint bytecode and confirm observed value meaning.
- probe `BCS_PlayerLevelTableRow.TrickCount` [partial]: Recover runtime semantics for table row BCS_PlayerLevelTableRow.TrickCount: xref readers in native UFunction tables/Blueprint bytecode and confirm observed value meaning.
- probe `BCS_PlayerLevelTableRow.HandLimit` [partial]: Recover runtime semantics for table row BCS_PlayerLevelTableRow.HandLimit: xref readers in native UFunction tables/Blueprint bytecode and confirm observed value meaning.
- probe `BCS_PlayerLevelTableRow.LP` [partial]: Recover runtime semantics for table row BCS_PlayerLevelTableRow.LP: xref readers in native UFunction tables/Blueprint bytecode and confirm observed value meaning.
- probe `BCS_PlayerLevelTableRow.SoulCapacity` [partial]: Recover runtime semantics for table row BCS_PlayerLevelTableRow.SoulCapacity: xref readers in native UFunction tables/Blueprint bytecode and confirm observed value meaning.
- probe `BCS_PlayerLevelTableRow.SoulVariety` [partial]: Recover runtime semantics for table row BCS_PlayerLevelTableRow.SoulVariety: xref readers in native UFunction tables/Blueprint bytecode and confirm observed value meaning.

### `DT_StaffRoll` — row struct `BCS_StaffRollRow`, 1181 rows

- source: `analysis/gameplay/extracted/data/tables/DT_StaffRoll.json`; asset `/Game/Bacchus/EventScript/StaffRoll/DT_StaffRoll`; keys R0001..R1181; rows sha256 `b75efade174b967fbc3e61a02bdb728678c1eeacb63b67d50a54defaa4dedc45`
| Field | Type | Serialized / Omitted rows | Observed | Default | Semantics |
| --- | --- | --- | --- | --- | --- |
| `Left` | `FString` | 1181 / 0 | distinct=1092: ,"ameloveskangel (kraxnull)",*lwcpigman,-ZAL-ざるそば-,/DENPANANOKA,1010 | serialized in all | unknown — Serialized table field; runtime semantics not recovered (any doc_mentions listed are unqualified and may be unrelated). |
| `Center` | `FString` | 1181 / 0 | distinct=14: ,CAST,CHEERS, DARLING!,Closed Tester,DEMON'S SHOT,DIGITAL HEARTS Co., Ltd. | serialized in all | unknown — Serialized table field; runtime semantics not recovered (any doc_mentions listed are unqualified and may be unrelated). |
| `Right` | `FString` | 1181 / 0 | distinct=1106: ,(Kingclaw13) Jake Carriere,*Tanpopo,110,2004Catz,333hao | serialized in all | unknown — Serialized table field; runtime semantics not recovered (any doc_mentions listed are unqualified and may be unrelated). |

- probe `BCS_StaffRollRow.Left` [unknown]: Recover runtime semantics for table row BCS_StaffRollRow.Left: xref readers in native UFunction tables/Blueprint bytecode and confirm observed value meaning.
- probe `BCS_StaffRollRow.Center` [unknown]: Recover runtime semantics for table row BCS_StaffRollRow.Center: xref readers in native UFunction tables/Blueprint bytecode and confirm observed value meaning.
- probe `BCS_StaffRollRow.Right` [unknown]: Recover runtime semantics for table row BCS_StaffRollRow.Right: xref readers in native UFunction tables/Blueprint bytecode and confirm observed value meaning.

### `DT_StaffRoll_Ending` — row struct `BCS_StaffRollRow`, 183 rows

- source: `analysis/gameplay/extracted/data/tables/DT_StaffRoll_Ending.json`; asset `/Game/Bacchus/EventScript/StaffRoll/DT_StaffRoll_Ending`; keys R0001..R0183; rows sha256 `5a236fd432c69aad0a07573046631f99107463268d5946150db6b26422556928`
| Field | Type | Serialized / Omitted rows | Observed | Default | Semantics |
| --- | --- | --- | --- | --- | --- |
| `Left` | `FString` | 183 / 0 | distinct=52: ,3D Environment,Achievement Icons,All Music Production,Art Director & Character Designer & Animator,Assistant Engineer | serialized in all | unknown — Serialized table field; runtime semantics not recovered (any doc_mentions listed are unqualified and may be unrelated). |
| `Center` | `FString` | 183 / 0 | distinct=13: ,CAST,CHEERS, DARLING!,DEMON'S SHOT,DIGITAL HEARTS Co., Ltd.,Mantra Inc. | serialized in all | unknown — Serialized table field; runtime semantics not recovered (any doc_mentions listed are unqualified and may be unrelated). |
| `Right` | `FString` | 183 / 0 | distinct=66: ,Aiobahn +81,Alice Mi ZHOU,Amélie Geeraert,Anju Hashimoto,Ayumi Negishi | serialized in all | unknown — Serialized table field; runtime semantics not recovered (any doc_mentions listed are unqualified and may be unrelated). |

- probe `BCS_StaffRollRow.Left` [unknown]: Recover runtime semantics for table row BCS_StaffRollRow.Left: xref readers in native UFunction tables/Blueprint bytecode and confirm observed value meaning.
- probe `BCS_StaffRollRow.Center` [unknown]: Recover runtime semantics for table row BCS_StaffRollRow.Center: xref readers in native UFunction tables/Blueprint bytecode and confirm observed value meaning.
- probe `BCS_StaffRollRow.Right` [unknown]: Recover runtime semantics for table row BCS_StaffRollRow.Right: xref readers in native UFunction tables/Blueprint bytecode and confirm observed value meaning.

## 4. Enums

| Enum | Entries | Values | Referenced by | Observed values in extracted assets |
| --- | ---: | --- | --- | --- |
| `EBCS_DrinkAlcoholType` | 3 | Weak=0, Strong=1, EBCS_MAX=2 | BCS_DrinkTransformRule.SourceAlcoholType | Weak |
| `EBCS_DrinkTransformSourceType` | 4 | SpecificDrink=0, AlcoholType=1, Any=2, EBCS_MAX=3 | BCS_DrinkTransformRule.SourceType | SpecificDrink |
| `EBCS_FamSkillWeightScaling` | 4 | None=0, FamAlcoholRatio=1, FamAlcoholHalfDouble=2, EBCS_MAX=3 | BCS_WeightedFamSkillCombo.WeightScaling, BCS_WeightedFamSkillItem.WeightScaling | FamAlcoholHalfDouble, None |
| `EBCS_FamTrickCategory` | 5 | None=0, Bottle=1, Rule=2, Card=3, EBCS_MAX=4 | BCS_FamSkillItemDataAsset | Bottle, Card, Rule |
| `EBCS_FamTrickCutIn` | 11 | None=0, Bottle=1, Rule=2, Card=3, BottleBottle=4, BottleRule=5, BottleCard=6, RuleRule=7, RuleCard=8, CardCard=9, EBCS_MAX=10 | BCS_FamTrickCutInDataAsset | Bottle, BottleBottle, BottleCard, BottleRule, Card, CardCard, Rule, RuleCard, RuleRule |
| `EBCS_NegaPulseAnchor` | 3 | FamDrinkEnd=0, PlayerDrinkStart=1, EBCS_MAX=2 | BCS_NegaPulseDataAsset | PlayerDrinkStart |
| `EBCS_RankRequiredAlcoholMode` | 3 | Fixed=0, OffsetFromAlcoholMax=1, EBCS_MAX=2 | BCS_FamSkillItemDataAsset, BCS_SkillItemDataAsset | OffsetFromAlcoholMax |
| `EBCS_SearchModeInteractPointID` | 35 | None=0, BarEntrance=1, BackRoomDoor=2, Gramophone=3, GramophoneBox=4, BookPile=5, WallMirror=6, PaintingRight=7, PaintingLeft=8, Armor=9, CounterShelf=10, FamWallet=11, ToiletMirror=12, Stool=13, DoorToToilet=14, DoorToBar=15, KeyItemSpot00=16, KeyItemSpot01=… | BCS_GameLevelDataAsset, BCS_InteractPointDataAsset, BCS_KeyItemDataAsset, BCS_MainGameRuleDataAsset, BCS_RabbitRule.Spots, BCS_SoulDataAsset | BackRoomDoor, BarPainting, BookPile, DoorToBar, DoorToToilet, FamRoomDocuments, FamRoomDoorInside, FamRoomMemo, FamRoomPainting, KeyItemSpo… |
| `EBCS_SkillType` | 4 | Immediately=0, ActiveSkill=1, BuffDebuff=2, EBCS_MAX=3 | BCS_FamSkillItemDataAsset, BCS_SkillData.SkillType, BCS_SkillItemDataAsset | ActiveSkill, BuffDebuff, Immediately |
| `EBCS_SoulCategory` | 4 | Unique=0, Common=1, Special=2, EBCS_MAX=3 | BCS_SoulDataAsset | Special, Unique |
| `EBCS_SoulSearchResult` | 4 | Win=0, Lose=1, Both=2, EBCS_MAX=3 | BCS_InteractPointDataAsset, BCS_RabbitRule.AppearOn, BCS_SoulDataAsset | Lose, Win |
| `EBCS_StaffRollLineType` | 5 | Title=0, Role=1, Name=2, Space=3, EBCS_MAX=4 | BCS_StaffRollEntry.Type | Name, Role, Space, Title |
| `EEasingFunc` | 15 | Linear=0, Step=1, SinusoidalIn=2, SinusoidalOut=3, SinusoidalInOut=4, EaseIn=5, EaseOut=6, EaseInOut=7, ExpoIn=8, ExpoOut=9, ExpoInOut=10, CircularIn=11, CircularOut=12, CircularInOut=13, EEasingFunc_MAX=14 | BCS_NegaPulseTrack.InEase, BCS_NegaPulseTrack.OutEase | SinusoidalIn |
| `EMediaPlayerOptionBooleanOverride` | 4 | UseMediaPlayerSetting=0, Enabled=1, Disabled=2, EMediaPlayerOptionBooleanOverride_MAX=3 |  | Disabled, Enabled, UseMediaPlayerSetting |
| `EMediaPlayerOptionSeekTimeType` | 3 | Ignored=0, RelativeToStartTime=1, EMediaPlayerOptionSeekTimeType_MAX=2 |  | RelativeToStartTime |
| `EMediaPlayerOptionTrackSelectMode` | 4 | UseMediaPlayerDefaults=0, UseTrackOptionIndices=1, UseLanguageCodes=2, EMediaPlayerOptionTrackSelectMode_MAX=3 |  | UseTrackOptionIndices |

Enums observed only inside serialized nested instanced values (outside the static schema-field closure, e.g. MediaPlayerOptions): `EMediaPlayerOptionBooleanOverride`, `EMediaPlayerOptionSeekTimeType`, `EMediaPlayerOptionTrackSelectMode`.

## 5. Referenced structs

- **`BCS_AbilitySet_GameplayAbility`** (bcs_struct, super `None`): `Ability`:UClass*, `AbilityLevel`:int32, `InputTag`:GameplayTag
- **`BCS_AlcoholBGMEntry`** (bcs_struct, super `None`): `MinAlcohol`:int32, `Sound`:TSoftObjectPtr
- **`BCS_ChallengeSkipOption`** (bcs_struct, super `None`): `SkipCount`:int32, `Cost`:int32
- **`BCS_DifficultyFamSkillWeight`** (bcs_struct, super `None`): `SkillItem`:TSoftObjectPtr, `Multiplier`:float32
- **`BCS_DifficultyModifiers`** (bcs_struct, super `None`): `FamSkillWeightMultipliers`:TArray<BCS_DifficultyFamSkillWeight>, `FamSkillsIgnoringFamAlcoholCondition`:TArray<TSoftObjectPtr>, `FamSkillComboWeightMultipliers`:TArray<BCS_DifficultyFamSkillWeight>, `SpecialDrinkRateMultiplier`:float32, `DrinkRerollCostMultiplier`:float32, `FamRuleChangeCostMultiplier`:float32, `TrickUseCoinCostMultiplier`:float32, `SoulCostMultiplier`:float32, `XPMultiplier`:float32, `FamAlcoholMaxMultiplier`:float32; native field offsets (peer-reported provisional): `FamSkillWeightMultipliers`=0x00, `FamSkillsIgnoringFamAlcoholCondition`=0x10, `FamSkillComboWeightMultipliers`=0x20, `SpecialDrinkRateMultiplier`=0x30, `DrinkRerollCostMultiplier`=0x34, `FamRuleChangeCostMultiplier`=0x38, `TrickUseCoinCostMultiplier`=0x3c, `SoulCostMultiplier`=0x40, `XPMultiplier`=0x44, `FamAlcoholMaxMultiplier`=0x48
- **`BCS_DrinkDeckPattern`** (bcs_struct, super `None`): `StrongDrinkCount`:int32, `WeakDrinkCount`:int32, `Weight`:int32
- **`BCS_DrinkTransformRule`** (bcs_struct, super `None`): `SourceType`:EBCS_DrinkTransformSourceType(byte), `SourceDrink`:TSoftObjectPtr, `SourceAlcoholType`:EBCS_DrinkAlcoholType(byte), `TargetDrink`:TSoftObjectPtr, `Rate`:int32, `bRequireTargetUnlocked`:bool
- **`BCS_FamMouthClip`** (bcs_struct, super `None`): `ClipName`:FString, `MediaSourcePath`:FString, `SourceImageSize`:IntPoint, `FrameCount`:int32, `FrameRate`:int32, `SmallOpen`:BCS_FamMouthShape, `LargeOpen`:BCS_FamMouthShape
- **`BCS_FamMouthShape`** (bcs_struct, super `None`): `Texture`:UObject*, `ExtraTextures`:TArray<UObject*>, `ImagePosition`:IntPoint, `ImageSize`:IntPoint, `TexturePosition`:IntPoint, `TextureSize`:IntPoint, `FrameOffsetY`:TArray<int32>, `FrameVariants`:TArray<uint8>
- **`BCS_FamSkillItemDeckItem`** (bcs_struct, super `None`): `SkillItemDataAsset`:UObject*, `NeedRoundCount`:int32
- **`BCS_GameLevelAdvanceCondition`** (bcs_struct, super `None`): `bEnabled`:bool, `bRequireScriptApproval`:bool, `RequiredKeyItems`:TArray<TSoftObjectPtr>, `RequiredLevelWinCount`:int32
- **`BCS_GameLevelRoundData`** (bcs_struct, super `None`): `InternalLevel`:int32, `FamTableLevel`:int32, `FamAlcoholMax`:int32, `RerollCostBaseOverride`:int32; native field offsets (peer-reported provisional): `InternalLevel`=0x0, `FamTableLevel`=0x4, `FamAlcoholMax`=0x8, `RerollCostBaseOverride`=0xc
- **`BCS_KeyItemReturnOnWin`** (bcs_struct, super `None`): `LevelWinCount`:int32, `KeyItems`:TArray<TSoftObjectPtr>
- **`BCS_NegaPulseTrack`** (bcs_struct, super `None`): `bEnabled`:bool, `Peak`:float32, `Delay`:float32, `InTime`:float32, `HoldTime`:float32, `OutTime`:float32, `InEase`:EEasingFunc(byte), `InExponent`:float32, `OutEase`:EEasingFunc(byte), `OutExponent`:float32, `InCurve`:UObject*, `OutCurve`:UObject*
- **`BCS_RabbitRule`** (bcs_struct, super `None`): `Name`:FName, `Spots`:TArray<EBCS_SearchModeInteractPointID(byte)>, `MemoIDs`:TArray<FName>, `Chance`:float32, `AppearOn`:EBCS_SoulSearchResult(byte), `RequiredIDs`:TArray<FName>, `ForbiddenIDs`:TArray<FName>, `MinLevel`:int32, `bRequiresFamWin`:bool
- **`BCS_SkillData`** (bcs_struct, super `None`): `Icons`:TArray<UObject*>, `SkillName`:FText, `SkillType`:EBCS_SkillType(byte), `bForceMoveToSelectGlass`:bool, `RankDataMap`:TMap<int32, BCS_SkillRankData>, `SkillVideo`:UObject*, `SkillScript`:UObject*, `ReactionScript`:UObject*, `AfterCheerScript`:UObject*
- **`BCS_SkillRankData`** (bcs_struct, super `None`): `SkillEffects`:TArray<UObject*>, `SkillDescriptionMain`:FText
- **`BCS_SoulAcquireEffect`** (bcs_struct, super `None`): `UnlockDrinks`:TArray<TSoftObjectPtr>, `RankUpSkillItems`:TArray<TSoftObjectPtr>, `RankUpTo`:int32, `GrantKeyItems`:TArray<TSoftObjectPtr>
- **`BCS_SoulAppearCondition`** (bcs_struct, super `None`): `MinGameLevel`:int32, `AllowedGameLevels`:TArray<int32>, `RequiredLevelWinCount`:int32, `RequiredUnlockedSpecialDrinkCount`:int32, `RequiredSoulIDs`:TArray<FName>, `RequiredTipID`:FName
- **`BCS_SoulDrinkRateBoost`** (bcs_struct, super `None`): `Drink`:TSoftObjectPtr, `RateMultiplier`:float32
- **`BCS_SoulNextRoundEffect`** (bcs_struct, super `None`): `CoinGainedMultiplier`:float32, `FreeChangeCountBonus`:int32, `AlcoholMaxBonus`:int32, `RequiredAlcoholOffset`:int32, `DrawSkillItemCount`:int32, `DrawSkillItemCandidates`:TArray<BCS_SoulSkillItemCandidate>, `SpecialDrinkRateBoosts`:TArray<BCS_SoulDrinkRateBoost>
- **`BCS_SoulPassiveEffect`** (bcs_struct, super `None`): `AlcoholMaxBonus`:int32, `FreeChangeCountBonus`:int32, `HandLimitBonus`:int32
- **`BCS_SoulSkillItemCandidate`** (bcs_struct, super `None`): `SkillItem`:TSoftObjectPtr, `Weight`:int32
- **`BCS_StaffRollCenterOverride`** (bcs_struct, super `None`): `Text`:FString, `bUseImage`:bool, `Image`:UObject*, `ImageSize`:Vector2D, `Style`:BCS_StaffRollTextStyle, `ExtraSpaceAbove`:float32, `ExtraSpaceBelow`:float32
- **`BCS_StaffRollEntry`** (bcs_struct, super `None`): `Type`:EBCS_StaffRollLineType(byte), `Text`:FText
- **`BCS_StaffRollTextStyle`** (bcs_struct, super `None`): `FontSize`:int32, `Color`:LinearColor, `Typeface`:FName, `LetterSpacing`:int32
- **`BCS_TipsEntry`** (bcs_struct, super `None`): `ID`:FName, `Title`:FText, `TextKey`:FName, `TextTable`:FName, `Body`:FText, `bOverrideListText`:bool, `ListText`:FText
- **`BCS_WeightedAdditionalSkill`** (bcs_struct, super `None`): `Skill`:UObject*, `Weight`:int32
- **`BCS_WeightedFamSkillCombo`** (bcs_struct, super `None`): `bRandomPair`:bool, `SkillItem`:TSoftObjectPtr, `PartnerSkillItem`:TSoftObjectPtr, `Weight`:float32, `WeightScaling`:EBCS_FamSkillWeightScaling(byte), `ChangeCost`:int32; native field offsets (peer-reported provisional): `bRandomPair`=0x0, `SkillItem`=0x8, `PartnerSkillItem`=0x30, `Weight`=0x58, `WeightScaling`=0x5c, `ChangeCost`=0x60
- **`BCS_WeightedFamSkillItem`** (bcs_struct, super `None`): `SkillItem`:TSoftObjectPtr, `Weight`:float32, `WeightScaling`:EBCS_FamSkillWeightScaling(byte), `ChangeCost`:int32; native field offsets (peer-reported provisional): `SkillItem`=0x0, `Weight`=0x28, `WeightScaling`=0x2c, `ChangeCost`=0x30
- **`CBS_ScriptArgs`** (engine_struct, super `None`): `Tags`:TMap<FName, GameplayTag>, `Ints`:TMap<FName, int32>, `Bools`:TMap<FName, bool>
- **`FloatInterval`** (engine_struct, super `None`): `Min`:float32, `Max`:float32
- **`GameplayTag`** (engine_struct, super `None`): `TagName`:FName
- **`InstancedPropertyBag`** (engine_struct, super `None`): `Value`:InstancedStruct
- **`InstancedStruct`** (engine_struct, super `None`): 
- **`Int32Interval`** (engine_struct, super `None`): `Min`:int32, `Max`:int32
- **`IntPoint`** (engine_struct, super `None`): `X`:int32, `Y`:int32
- **`LinearColor`** (engine_struct, super `None`): `R`:float32, `G`:float32, `B`:float32, `A`:float32
- **`Quat`** (engine_struct, super `None`): `X`:float64, `Y`:float64, `Z`:float64, `W`:float64
- **`Transform`** (engine_struct, super `None`): `Rotation`:Quat, `Translation`:Vector, `Scale3D`:Vector
- **`Vector`** (engine_struct, super `None`): `X`:float64, `Y`:float64, `Z`:float64
- **`Vector2D`** (engine_struct, super `None`): `X`:float64, `Y`:float64

## 6. Cross-links

### 6.1 Native exe reflection and peer-reported provisional anchors

Class reflection addresses (registration func / class slot / record offset) are embedded per class in section 2 and in JSON (`classes.<name>.reflection`). Peer-reported provisional anchors (not re-disassembled by p58):

| Class / table | VA | Function | Source | Status |
| --- | --- | --- | --- | --- |
| `BCS_DrinkDataAsset` (0x1478beb10) | `0x144cf76f0` | GetAdditionalSkills | agent-9 (p39, delivered f58d43e) | peer-reported provisional |
| `BCS_DrinkDataAsset` (0x1478beb10) | `0x144cf7650` | GetAdditionalSkillRandom | agent-9 (p39, delivered f58d43e) | peer-reported provisional |
| `BCS_DrinkDataAsset` (0x1478beb10) | `0x144cf78f0` | GetBlessingMultiplier | agent-9 (p39, delivered f58d43e) | peer-reported provisional |
| `BCS_DrinkDataAsset` (0x1478beb10) | `0x144cf8a40` | HasAdditionalSkill | agent-9 (p39, delivered f58d43e) | peer-reported provisional |
| `BCS_DrinkDataAsset` (0x1478beb10) | `0x144cf9910` | PlayEffects | agent-9 (p39, delivered f58d43e) | peer-reported provisional |
| `BCS_DrinkDataAsset` (0x1478beb10) | `0x144cf9fe0` | ResetToDefault | agent-9 (p39, delivered f58d43e) | peer-reported provisional |
| `BCS_MainGameSubsystem` (0x147915790) | `0x144d1bf50` | ApplyFamSkill | agent-9 (p39) | peer-reported provisional |
| `BCS_MainGameSubsystem` (0x147915790) | `0x144d1bfe0` | ApplyFamSkillCombo | agent-9 (p39) | peer-reported provisional |
| `BCS_MainGameSubsystem` (0x147915790) | `0x144d1b7f0` | AddFamRuleGauge | agent-9 (p39) | peer-reported provisional |
| `BCS_MainGameSubsystem` (0x147915790) | `0x144d1c8c0` | CalcDrinkDeckBonus | agent-9 (p39) | peer-reported provisional |
| `BCS_MainGameSubsystem` (0x147915790) | `0x144d23480` | InitDrinkDeckTemplates | agent-9 (p39) | peer-reported provisional |
| `BCS_MainGameSubsystem` (0x147915790) | `0x144d279a0` | SelectRandomFamSkillItem | agent-9 (p39) | peer-reported provisional |
| `BCS_MainGameSubsystem` (0x147915790) | `0x144d1c8c0` | CalcDrinkDeckBonus | agent-25 (p07) | peer-reported provisional |
| `BCS_PlayerProgressSubsystem` (0x147919310) | `0x144d1eac0` | GetCumulativeXPTable | agent-25 (p07) | peer-reported provisional |
| `BCS_DrinkerStatusComponent` (0x1478c0ae0) | `0x144cf70e0` | Drink | agent-9 (p39) | peer-reported provisional |
| `BCS_DrinkerStatusComponent` (0x1478c0ae0) | `0x144cf6d30` | CanDrink | agent-9 (p39) | peer-reported provisional |
| `BCS_DrinkerStatusComponent` (0x1478c0ae0) | `0x144cfb360` | WouldBustOnDrink | agent-9 (p39) | peer-reported provisional |
| `BCS_DrinkerStatusComponent` (0x1478c0ae0) | `0x144cf9bc0` | PreviewAlcoholDelta | agent-9 (p39) | peer-reported provisional |
| `BCS_DrinkerStatusComponent` (0x1478c0ae0) | `0x144cf6960` | AddCurrentAlcohol | agent-9 (p39) | peer-reported provisional |
| `BCS_DrinkerStatusComponent` (0x1478c0ae0) | `0x144cf7770` | GetAlcoholOverflow | agent-9 (p39) | peer-reported provisional |
| `BCS_DrinkerStatusComponent` (0x1478c0ae0) | `0x144cf77a0` | GetAlcoholPercent | agent-9 (p39) | peer-reported provisional |
| `BCS_SkillRankLibrary (exact class name unconfirmed; ranking helper table)` (0x14791e080) | `0x144d1f580` | GetEffectiveTrickRank | agent-9 (p39) | peer-reported provisional |
| `BCS_SkillRankLibrary (exact class name unconfirmed; ranking helper table)` (0x14791e080) | `0x144d1f650` | GetEffectiveTrickRequiredAlcohol | agent-9 (p39) | peer-reported provisional |
| `BCS_SkillRankLibrary (exact class name unconfirmed; ranking helper table)` (0x14791e080) | `0x144d21310` | GetSkillRankData | agent-9 (p39) | peer-reported provisional |
| `BCS_GameLevelDataAsset` | `0x147903990` | (table VA only) | agent-25 (p07) | peer-reported provisional |
| `BCS_DifficultySelectDialog` | `0x1478bd9e8` | (table VA only) | agent-25 (p07) | peer-reported provisional |
| `BCS_GrowthScreenWidget` | `0x1479088e0` | (table VA only) | agent-25 (p07) | peer-reported provisional |
| `BCS_NumberDisplayLibrary` | `0x1479174f0` | (table VA only) | agent-25 (p07) | peer-reported provisional |
| `BCS_TrickRankPanel` | `0x147933640` | (table VA only) | agent-25 (p07) | peer-reported provisional |
| `BCS_ChobiCondition_KeyItemSpitOnWin` | `0x144d91dc0` | slot 84 Evaluate | agent-28 (p41) | peer-reported provisional |
| `BCS_ChobiCondition_KeyItemsReturnOnWin` | `0x144d921a0` | slot 84 Evaluate | agent-28 (p41) | peer-reported provisional |
| `BCS_ChobiCondition_GameLevel` | `0x144d91970` | slot 84 Evaluate | agent-28 (p41) | peer-reported provisional |
| `BCS_ChobiCondition_LevelAdvanced` | `0x144d92410` | slot 84 Evaluate | agent-28 (p41) | peer-reported provisional |
| `BCS_ChobiCommand_RemoveKeyItem` | `0x144d73440` | slot 84 Execute | agent-28 (p41) | peer-reported provisional |
| `BCS_ChobiCommand_AdvanceChallengeRounds` | `0x144d72570` | slot 84 Execute | agent-28 (p41) | peer-reported provisional |
| `BCS_ChobiCommand_ApproveLevelAdvance` | `0x144d72660` | slot 84 Execute | agent-28 (p41) | peer-reported provisional |

Peer-reported provisional field offsets (not re-disassembled by p58; offset expressions like `0x140/0x148` are array data/num pairs as reported):

| Type | Kind | Field | Offset | Note | Source | Status |
| --- | --- | --- | --- | --- | --- | --- |
| `BCS_DrinkDataAsset` | class | `bIsEnabled` | `0x30` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DrinkDataAsset` | class | `DrinkID` | `0x34` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DrinkDataAsset` | class | `DrinkName` | `0x38` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DrinkDataAsset` | class | `bIsSpecial` | `0x48` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DrinkDataAsset` | class | `bDrawOnlyByTransform` | `0x49` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DrinkDataAsset` | class | `Alcohol` | `0x4c` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DrinkDataAsset` | class | `FinalAlcohol` | `0x50` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DrinkDataAsset` | class | `bIgnorePerGlassAlcoholEffects` | `0x54` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DrinkDataAsset` | class | `ResultAlcohol` | `0x58` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DrinkDataAsset` | class | `TP` | `0x5c` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DrinkDataAsset` | class | `bAlcoholFollowsBartender` | `0x60` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DrinkDataAsset` | class | `Icon` | `0x68` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DrinkDataAsset` | class | `Description` | `0x70` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DrinkDataAsset` | class | `Effects` | `0x80` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DrinkDataAsset` | class | `AdditionalSkills` | `0x90` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DrinkDataAsset` | class | `AdditionalSpecialSkill` | `0xa0` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DrinkDataAsset` | class | `ID` | `0xa8` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DrinkDataAsset` | class | `AppliedBlessingCount` | `0xac` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DrinkDataAsset` | class | `DefaultAlcohol` | `0xb0` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_FamSkillItemDataAsset` | class | `RequiredUnlockedSpecialDrinkCount` | `0x138` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_FamSkillItemDataAsset` | class | `RequiredUnlockedDrinks` | `0x140/0x148` | two offsets as reported; element stride 0x28 | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_FamSkillItemDataAsset` | class | `RequiredFamAlcoholPercent` | `0x150` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_FamSkillItemDataAsset` | class | `CutInCategory` | `0x154` | inferred by p08 (inferred by peer) | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DifficultyModifiers` | struct | `FamSkillWeightMultipliers` | `0x00` | element stride 0x30, float at element +0x28 | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DifficultyModifiers` | struct | `FamSkillsIgnoringFamAlcoholCondition` | `0x10` | soft ptr element stride 0x28 | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DifficultyModifiers` | struct | `FamSkillComboWeightMultipliers` | `0x20` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DifficultyModifiers` | struct | `SpecialDrinkRateMultiplier` | `0x30` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DifficultyModifiers` | struct | `DrinkRerollCostMultiplier` | `0x34` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DifficultyModifiers` | struct | `FamRuleChangeCostMultiplier` | `0x38` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DifficultyModifiers` | struct | `TrickUseCoinCostMultiplier` | `0x3c` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DifficultyModifiers` | struct | `SoulCostMultiplier` | `0x40` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DifficultyModifiers` | struct | `XPMultiplier` | `0x44` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_DifficultyModifiers` | struct | `FamAlcoholMaxMultiplier` | `0x48` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_GameLevelDataAsset` | class | `Rounds` | `0x30/0x38` | element stride 0x10 (BCS_GameLevelRoundData) | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_GameLevelDataAsset` | class | `RerollCostBase` | `0x50` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_GameLevelDataAsset` | class | `FamSkillItems` | `0x138/0x140` | element stride 0x38 (BCS_WeightedFamSkillItem) | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_GameLevelDataAsset` | class | `FamSkillComboBaseChance` | `0x148` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_GameLevelDataAsset` | class | `RandomFamSkillPairCostPercent` | `0x14c` | inferred by p08 (inferred by peer) | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_GameLevelDataAsset` | class | `FamSkillCombos` | `0x150/0x158` | element stride 0x68 (BCS_WeightedFamSkillCombo) | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_GameLevelRoundData` | struct | `InternalLevel` | `0x0` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_GameLevelRoundData` | struct | `FamTableLevel` | `0x4` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_GameLevelRoundData` | struct | `FamAlcoholMax` | `0x8` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_GameLevelRoundData` | struct | `RerollCostBaseOverride` | `0xc` |  | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_WeightedFamSkillItem` | struct | `SkillItem` | `0x0` | element stride 0x38 | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_WeightedFamSkillItem` | struct | `Weight` | `0x28` | element stride 0x38 | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_WeightedFamSkillItem` | struct | `WeightScaling` | `0x2c` | element stride 0x38 | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_WeightedFamSkillItem` | struct | `ChangeCost` | `0x30` | element stride 0x38 | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_WeightedFamSkillCombo` | struct | `bRandomPair` | `0x0` | element stride 0x68 | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_WeightedFamSkillCombo` | struct | `SkillItem` | `0x8` | element stride 0x68 | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_WeightedFamSkillCombo` | struct | `PartnerSkillItem` | `0x30` | element stride 0x68 | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_WeightedFamSkillCombo` | struct | `Weight` | `0x58` | element stride 0x68 | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_WeightedFamSkillCombo` | struct | `WeightScaling` | `0x5c` | element stride 0x68 | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |
| `BCS_WeightedFamSkillCombo` | struct | `ChangeCost` | `0x60` | element stride 0x68 | agent-23 (p08) fleet chat 2026-12-30T01:26:20Z | peer_reported_provisional_not_reverified_by_p58 |

Additional peer-reported provisional native helper VAs (class attribution unconfirmed in source message): `GetFamRuleGauge`=0x144df1650, `GetFamRuleGaugeMax`=0x144df1660, `IsFamRuleGaugeFull`=0x144df2790, `AddFamRuleGauge`=0x144deb110, `OnBartenderDrinkedForFamRuleGauge`=0x144df2fa0, `ResetFamRuleGauge`=0x144df5cd0, `GetBlessedAlcohol`=0x144df0bb0, `BlessDrinkByDrinkID`=0x144dec630, `OnBartenderDrinkedForBlessing`=0x144df2f20, `SelectRandomFamSkillItem`=0x144df6c00, `SelectRandomFamSkillItem_selector`=0x144df6270, `SelectRandomFamSkillItem_combo`=0x144df35a0, `FamSkillEligibility_a`=0x144dcda50, `FamSkillEligibility_b`=0x144dce0f0, `FamSkillWeight`=0x144ded240, `WeightedPick`=0x144df3e30, `GetFamRuleChangeCost`=0x144df1400, `PayFamRuleChangeCost`=0x144df3310, `GetFreeChangeCountPerTurn`=0x144df16c0, `GetCurrentFamAlcoholMax`=0x144df0df0, `ApplyFamSkill`=0x144deb9c0, `ApplyFamSkillCombo`=0x144deb9f0.

### 6.2 FText / UI strings

| Localization table | Entries | Referenced refs | Unique referenced keys | Unresolved refs |
| --- | ---: | ---: | ---: | ---: |
| `BarTalk` | 200 | 0 | 0 | 0 |
| `Bar_Femme` | 36 | 0 | 0 | 0 |
| `Bar_Souls` | 162 | 108 | 108 | 0 |
| `Battle` | 235 | 0 | 0 | 0 |
| `DEMO` | 5 | 0 | 0 | 0 |
| `Drink` | 12 | 12 | 12 | 0 |
| `EndingCall` | 26 | 0 | 0 | 0 |
| `Event` | 200 | 0 | 0 | 0 |
| `FamRule` | 38 | 57 | 38 | 3 |
| `Help` | 14 | 0 | 0 | 0 |
| `Item` | 38 | 6 | 6 | 0 |
| `Past` | 26 | 0 | 0 | 0 |
| `SoulsSkill` | 108 | 108 | 108 | 0 |
| `System` | 33 | 0 | 0 | 0 |
| `Trick` | 72 | 84 | 66 | 0 |
| `Trophy` | 70 | 0 | 0 | 0 |
| `UI` | 172 | 4 | 2 | 0 |

Resolved references carry `en` and `ja` text in `analysis/gameplay/dataasset_catalog.json` (`cross_links.ftext_refs`). Unresolved FText references (3):

- `BCS_FamSkillItemDataAsset.ItemName` from `DA_FamSkillItem_0010` → table `DA_LocalizeTextData_FamRule` key `SYS_01RUL_10_00` (missing_key)
- `BCS_FamSkillItemDataAsset.SkillDataMap[0].Value.RankDataMap[0].Value.SkillDescriptionMain` from `DA_FamSkillItem_0010` → table `DA_LocalizeTextData_FamRule` key `SYS_01RUL_10_01` (missing_key)
- `BCS_FamSkillItemDataAsset.SkillDataMap[0].Value.SkillName` from `DA_FamSkillItem_0010` → table `DA_LocalizeTextData_FamRule` key `SYS_01RUL_10_00` (missing_key)

### 6.3 Asset references and EventScripts

- Asset refs: 760 total, 759 resolved in the package index, 1 unresolved.
- EventScript catalog available: 126 scripts (battle=20, comic=9, event=37, fam_anim=8, menu=1, search=27, title=4, trick=20).
- EventScript references from cataloged assets: 44.
  - `BCS_FamAnimationDataAsset.Script` (`DA_FamAnim_Drink_Final_C_00`) → CS_FamAnim_Drink_Final_C_00 [fam_anim]
  - `BCS_FamAnimationDataAsset.Script` (`DA_FamAnim_Drink_Strong_A_00`) → CS_FamAnim_Drink_Strong_A_00 [fam_anim]
  - `BCS_FamAnimationDataAsset.Script` (`DA_FamAnim_Drink_Strong_B_00`) → CS_FamAnim_Drink_Strong_B_00 [fam_anim]
  - `BCS_FamAnimationDataAsset.Script` (`DA_FamAnim_Drink_Strong_C_00`) → CS_FamAnim_Drink_Strong_C_00 [fam_anim]
  - `BCS_FamAnimationDataAsset.Script` (`DA_FamAnim_Drink_Weak_A_00`) → CS_FamAnim_Drink_Weak_A_00 [fam_anim]
  - `BCS_FamAnimationDataAsset.Script` (`DA_FamAnim_Drink_Weak_B_00`) → CS_FamAnim_Drink_Weak_B_00 [fam_anim]
  - `BCS_FamAnimationDataAsset.Script` (`DA_FamAnim_Drink_Weak_C_00`) → CS_FamAnim_Drink_Weak_C_00 [fam_anim]
  - `BCS_FamAnimationDataAsset.Script` (`DA_FamAnim_Event_010_02`) → CS_EVENT_010_01 [event]
  - `BCS_FamAnimationDataAsset.Script` (`DA_FamAnim_Win_00`) → CS_FamAnim_Win_00 [fam_anim]
  - `BCS_InteractPointDataAsset.Script` (`DA_InteractPoint_BackRoomDoor`) → CS_Search_FamRoomDoor [search]
  - `BCS_InteractPointDataAsset.Script` (`DA_InteractPoint_BarPainting`) → CS_Search_Painting_Bar [search]
  - `BCS_InteractPointDataAsset.Script` (`DA_InteractPoint_BookPile`) → CS_Search_Tips [search]
  - `BCS_InteractPointDataAsset.Script` (`DA_InteractPoint_DoorToBar`) → CS_Search_DoorToBar [search]
  - `BCS_InteractPointDataAsset.Script` (`DA_InteractPoint_DoorToToilet`) → CS_Search_DoorToToilet [search]
  - `BCS_InteractPointDataAsset.Script` (`DA_InteractPoint_FamRoomDocuments`) → CS_Search_FamRoomDocuments [search]
  - `BCS_InteractPointDataAsset.Script` (`DA_InteractPoint_FamRoomDoorInside`) → CS_Search_FamRoomExit [search]
  - `BCS_InteractPointDataAsset.Script` (`DA_InteractPoint_FamRoomMemo`) → CS_Search_FamRoomMemo [search]
  - `BCS_InteractPointDataAsset.Script` (`DA_InteractPoint_FamRoomPainting`) → CS_Search_Painting_FamRoom [search]
  - `BCS_InteractPointDataAsset.Script` (`DA_InteractPoint_KeyGoddessFragment`) → CS_Search_KeyItem_GoddessFragment [search]
  - `BCS_InteractPointDataAsset.Script` (`DA_InteractPoint_KeyGold`) → CS_Search_KeyItem_Gold [search]
  - `BCS_InteractPointDataAsset.Script` (`DA_InteractPoint_KeySilver`) → CS_Search_KeyItem_Silver [search]
  - `BCS_InteractPointDataAsset.Script` (`DA_InteractPoint_Stool`) → CS_Serach_ConfirmFinishSearch [search]
  - `BCS_InteractPointDataAsset.Script` (`DA_InteractPoint_ToiletPainting`) → CS_Search_Painting_Toilet [search]
  - `BCS_SkillItemDataAsset.SkillDataMap[0].Value.ReactionScript` (`DA_SkillItemV2_0001`) → CS_Trick_Check_Reaction [trick]
  - `BCS_SkillItemDataAsset.SkillDataMap[0].Value.SkillScript` (`DA_SkillItemV2_0001`) → CS_Trick_Check [trick]
  - `BCS_SkillItemDataAsset.SkillDataMap[0].Value.ReactionScript` (`DA_SkillItemV2_0002`) → CS_Trick_TwoHand_Reaction [trick]
  - `BCS_SkillItemDataAsset.SkillDataMap[0].Value.SkillScript` (`DA_SkillItemV2_0002`) → CS_Trick_TwoHand [trick]
  - `BCS_SkillItemDataAsset.SkillDataMap[0].Value.ReactionScript` (`DA_SkillItemV2_0003`) → CS_Trick_CoolDown_Reaction [trick]
  - `BCS_SkillItemDataAsset.SkillDataMap[0].Value.SkillScript` (`DA_SkillItemV2_0003`) → CS_Trick_CoolDown [trick]
  - `BCS_SkillItemDataAsset.SkillDataMap[0].Value.ReactionScript` (`DA_SkillItemV2_0004`) → CS_Trick_DemonBlessing_Reaction [trick]
  - `BCS_SkillItemDataAsset.SkillDataMap[0].Value.SkillScript` (`DA_SkillItemV2_0004`) → CS_Trick_DemonBlessing [trick]
  - `BCS_SkillItemDataAsset.SkillDataMap[0].Value.ReactionScript` (`DA_SkillItemV2_0005`) → CS_Trick_MadnessBell_Reaction [trick]
  - `BCS_SkillItemDataAsset.SkillDataMap[0].Value.SkillScript` (`DA_SkillItemV2_0005`) → CS_Trick_MadnessBell [trick]
  - `BCS_SkillItemDataAsset.SkillDataMap[0].Value.ReactionScript` (`DA_SkillItemV2_0006`) → CS_Trick_Breakthrough_Reaction [trick]
  - `BCS_SkillItemDataAsset.SkillDataMap[0].Value.SkillScript` (`DA_SkillItemV2_0006`) → CS_Trick_Breakthrough [trick]
  - `BCS_SkillItemDataAsset.SkillDataMap[0].Value.ReactionScript` (`DA_SkillItemV2_0007`) → CS_Trick_Doping_Reaction [trick]
  - `BCS_SkillItemDataAsset.SkillDataMap[0].Value.SkillScript` (`DA_SkillItemV2_0007`) → CS_Trick_Doping [trick]
  - `BCS_SkillItemDataAsset.SkillDataMap[0].Value.ReactionScript` (`DA_SkillItemV2_0008`) → CS_Trick_HeavenHell_Reaction [trick]
  - `BCS_SkillItemDataAsset.SkillDataMap[0].Value.SkillScript` (`DA_SkillItemV2_0008`) → CS_Trick_HeavenHell [trick]
  - `BCS_SkillItemDataAsset.SkillDataMap[0].Value.AfterCheerScript` (`DA_SkillItemV2_0009`) → CS_Battle_Trick_PukeyKiss_AfterCheer [battle]
  - `BCS_SkillItemDataAsset.SkillDataMap[0].Value.ReactionScript` (`DA_SkillItemV2_0010`) → CS_Trick_ResetShot_Reaction [trick]
  - `BCS_SkillItemDataAsset.SkillDataMap[0].Value.SkillScript` (`DA_SkillItemV2_0010`) → CS_Trick_ResetShot [trick]
  - `BCS_SoulDataAsset.AcquireScript` (`DA_Soul_Special_Gold01`) → CS_Search_GetKey_Gold [search]
  - `BCS_SoulDataAsset.AcquireScript` (`DA_Soul_Special_Silver01`) → CS_Search_GetKey_Silver [search]
- Unresolved package refs (1, first 40):
  - `BCS_ChobiAssetTable.Assets[4].Value` (`DA_ChobiAssetTable`) → `/Game/Bacchus/Art/Comic/Test/T_Comic_Test_00`

## 7. Unknown / partial / hypothesis fields with next probes

Every non-confirmed class field is listed here and in JSON (`unknowns`); fields never serialized or omitted in some assets also appear in `defaults_needing_probe`. Total non-confirmed class fields: 235.


### `BCS_AbilitySet`
- `GrantedGameplayAbilities` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_AbilitySet.GrantedGameplayAbilities: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.

### `BCS_BartenderSelectGlassAlgorithmDataAsset`
- `AmarettoPickChance` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_BartenderSelectGlassAlgorithmDataAsset.AmarettoPickChance: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `CenterGlassLowDegreePickChance` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_BartenderSelectGlassAlgorithmDataAsset.CenterGlassLowDegreePickChance: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `CenterGlassDegreeThreshold` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_BartenderSelectGlassAlgorithmDataAsset.CenterGlassDegreeThreshold: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `PlayerIntoxicationThreshold` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_BartenderSelectGlassAlgorithmDataAsset.PlayerIntoxicationThreshold: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `FamLimitMargin` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_BartenderSelectGlassAlgorithmDataAsset.FamLimitMargin: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `FamLimitPercentThreshold` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_BartenderSelectGlassAlgorithmDataAsset.FamLimitPercentThreshold: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.

### `BCS_ChobiAssetTable`
- `Assets` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_ChobiAssetTable.Assets: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `ResolvedAssets` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_ChobiAssetTable.ResolvedAssets: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.

### `BCS_DrinkDataAsset`
- `bIsEnabled` [unknown] — Bool flag; omitted in all 12 extracted drink assets. Candidate default-constructor callback 0x144cefce0 (registration 0x144cecea0) writes byte [rbx+0x30]=1, but offset-to-property mapping is unverified. Next probe: Dump CDO / disassemble callback 0x144cefce0 (registration 0x144cecea0) and map [rbx+0x30]=1 to property offset via UE reflection layout (usmap has no offsets); confirm whether this property defaults true.
- `bIsSpecial` [partial] — Serialized only when true (8/12 drinks); likely marks the special-drink category, but the draw/usage consumer is not verified in p58. Next probe: Recover runtime semantics for BCS_DrinkDataAsset.bIsSpecial: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `bDrawOnlyByTransform` [hypothesis] — Serialized true on 3/12 drinks. Name suggests the drink is excluded from normal draws and only produced by DrinkTransformRules; consumer not traced in p58. Next probe: Recover runtime semantics for BCS_DrinkDataAsset.bDrawOnlyByTransform: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `Alcohol` [partial] — Serialized alcohol value on all 12 drinks; observed values -3, 1, 5, 9. Bar runtime use is covered by docs/gameplay/bar_runtime.md and p04/p39; exact formula not re-derived here. Next probe: Recover runtime semantics for BCS_DrinkDataAsset.Alcohol: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `FinalAlcohol` [partial] — Named by WB_MainGame_DrinkResult (with Bartender ResultAlcohol/FinalAlcohol) in scoring docs; never serialized in the 12 drink assets, so runtime source/CDO default is unrecovered. Next probe: Disassemble BCS_DrinkDataAsset getters and WB_MainGame_DrinkResult native calls to find where FinalAlcohol is computed/stored (constructor callback 0x144cefce0 initialises fields; offset map pending).
- `bIgnorePerGlassAlcoholEffects` [hypothesis] — Serialized true on 1/12 drinks; name suggests per-glass alcohol effects are skipped for this drink; consumer unverified in p58. Next probe: Recover runtime semantics for BCS_DrinkDataAsset.bIgnorePerGlassAlcoholEffects: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `ResultAlcohol` [partial] — Referenced by WB_MainGame_DrinkResult alongside FinalAlcohol; never serialized in the 12 drink assets (likely runtime/transient result), CDO default unrecovered. Next probe: Disassemble BCS_DrinkDataAsset getters and WB_MainGame_DrinkResult native calls to locate ResultAlcohol writes/reads.
- `TP` [partial] — Serialized int on 11/12 drinks (1 asset omits it); observed values 1, 2, 3. Meaning of TP not documented in repo analysis. Next probe: Recover runtime semantics for BCS_DrinkDataAsset.TP: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `bAlcoholFollowsBartender` [hypothesis] — Serialized true on 1/12 drinks; name suggests the served drink's alcohol follows the bartender's value; unverified. Next probe: Recover runtime semantics for BCS_DrinkDataAsset.bAlcoholFollowsBartender: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `Description` [unknown] — Declared FText; omitted in all 12 extracted drink assets. Likely localized description but neither text key nor default is observed. Next probe: Recover CDO default via __DefaultConstructor/CDO dump; xref FText reader in drink UI widgets.
- `Effects` [unknown] — Declared TArray<UObject*>; omitted in all 12 extracted drink assets. Beta/legacy per-drink effect objects are not present in extracted payloads. Next probe: Inspect constructor callback 0x144cefce0 initialisation and xref PlayEffects (0x144cf9910, p39) to determine element class and runtime use.
- `AdditionalSpecialSkill` [partial] — Optional ref to a special skill item, serialized on 7/12 drinks; native GetAdditionalSkillRandom (p39, 0x144cf7650) is the likely selector but its algorithm is not yet recovered. Next probe: Recover runtime semantics for BCS_DrinkDataAsset.AdditionalSpecialSkill: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `ID` [unknown] — Declared int32 (IntProperty); omitted in all 12 extracted drink assets; distinct from integer DrinkID. Semantics/default unrecovered. Next probe: Recover CDO default via __DefaultConstructor/CDO dump; xref FName ID reader to distinguish from integer DrinkID.
- `AppliedBlessingCount` [unknown] — Declared int; omitted in all 12 extracted drink assets. Possibly counts applied blessings at runtime; default unrecovered. Next probe: Recover CDO default via __DefaultConstructor/CDO dump; xref GetBlessingMultiplier (0x144cf78f0, p39) for reader/writer.
- `DefaultAlcohol` [unknown] — Declared int; omitted in all 12 extracted drink assets; default and runtime use unrecovered. Next probe: Recover CDO default via __DefaultConstructor/CDO dump; xref reader in BCS_DrinkerStatusComponent.Drink (0x144cf70e0, p39).

### `BCS_DrinkDeckTemplateDataAsset`
- `Rate` [partial] — Integer deck-template rate serialized as 60 (template00) and 40 (template01); omitted in templates 02 and 03 (CDO default unrecovered). Consumption in deck generation not traced in p58. Next probe: Recover CDO default from BCS_DrinkDeckTemplateDataAsset __DefaultConstructor/CDO dump; xref reader in BCS_MainGameSubsystem.InitDrinkDeckTemplates (0x144d23480, p39 provisional).
- `StrongDrinkCount` [partial] — Strong-drink count serialized on all 4 templates (3,4,5,6); deck composition input; consumer not traced in p58. Next probe: Recover runtime semantics for BCS_DrinkDeckTemplateDataAsset.StrongDrinkCount: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `WeakDrinkCount` [partial] — Weak-drink count serialized 3/2/1 on templates 00..02; omitted on template03 (docs renders 03 as 6S/0W, implying CDO default 0, not disassembled here). Next probe: Recover CDO default (expected 0 for DA_DeckTemplate03 per docs) from __DefaultConstructor/CDO dump; xref reader in InitDrinkDeckTemplates (0x144d23480).

### `BCS_DrinkerDataAsset`
- `AlcoholMax` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover runtime semantics for BCS_DrinkerDataAsset.AlcoholMax: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `LevelUpThreshold` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_DrinkerDataAsset.LevelUpThreshold: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `LevelUpThresholdOffset` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_DrinkerDataAsset.LevelUpThresholdOffset: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `AbilitySets` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_DrinkerDataAsset.AbilitySets: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `TagRelationshipMapping` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_DrinkerDataAsset.TagRelationshipMapping: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `InputConfig` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_DrinkerDataAsset.InputConfig: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.

### `BCS_EventScriptDataAsset`
- `Description` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_EventScriptDataAsset.Description: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `Commands` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover runtime semantics for BCS_EventScriptDataAsset.Commands: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.

### `BCS_FamAnimationDataAsset`
- `FamAnimationData` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover runtime semantics for BCS_FamAnimationDataAsset.FamAnimationData: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `AnimationObjects` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_FamAnimationDataAsset.AnimationObjects: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `Script` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_FamAnimationDataAsset.Script: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `ScriptArgs` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_FamAnimationDataAsset.ScriptArgs: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.

### `BCS_FamMouthDataAsset`
- `Clips` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_FamMouthDataAsset.Clips: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `SmallOpenThreshold` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_FamMouthDataAsset.SmallOpenThreshold: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `SmallCloseThreshold` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_FamMouthDataAsset.SmallCloseThreshold: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `LargeOpenThreshold` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_FamMouthDataAsset.LargeOpenThreshold: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `LargeCloseThreshold` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_FamMouthDataAsset.LargeCloseThreshold: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `MinHoldSeconds` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_FamMouthDataAsset.MinHoldSeconds: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `AudioTimeOffsetSeconds` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_FamMouthDataAsset.AudioTimeOffsetSeconds: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.

### `BCS_FamSkillItemDataAsset`
- `bIsEnabled` [partial, inherited from BCS_SkillItemDataAsset] — Serialized false on 3 legacy assets (DA_SkillItem_0006..0008); omitted on the other 18. Likely an enable flag with CDO default true, but default not disassembled in p58. Next probe: Recover runtime semantics for BCS_SkillItemDataAsset.bIsEnabled: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `bIsSpecial` [partial, inherited from BCS_SkillItemDataAsset] — Serialized true on 18/21 skill items; likely special-item classification used by draw/UI logic; consumer not traced in p58. Next probe: Recover CDO default and semantics for BCS_SkillItemDataAsset.bIsSpecial: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `DescriptionImage` [partial, inherited from BCS_SkillItemDataAsset] — Optional soft-object texture (glass/bottle illustration) serialized on 10/21 assets; UI consumer not verified in p58. Next probe: Recover CDO default and semantics for BCS_SkillItemDataAsset.DescriptionImage: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `DescriptionImageScale` [partial, inherited from BCS_SkillItemDataAsset] — Float scale serialized as 0.68 on 3/21 assets; likely scales DescriptionImage in UI; consumer not verified in p58. Next probe: Recover CDO default and semantics for BCS_SkillItemDataAsset.DescriptionImageScale: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `RandomDrawRate` [partial, inherited from BCS_SkillItemDataAsset] — Integer draw rate serialized on 3 items (Check=70, Double-Fist=20, Cool Off=10); exact use in selection weighed against deck/level logic not recovered in p58. Next probe: Recover CDO default and semantics for BCS_SkillItemDataAsset.RandomDrawRate: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `HandCountDrawDecay` [partial, inherited from BCS_SkillItemDataAsset] — Float decay 0.7 serialized on 2 items (Double-Fist, Cool Off); likely reduces draw rate with hand count; formula not recovered in p58. Next probe: Recover CDO default and semantics for BCS_SkillItemDataAsset.HandCountDrawDecay: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `RequiredAlcohol` [partial, inherited from BCS_SkillItemDataAsset] — Integer alcohol requirement serialized on 9 items (values 1, 2, 10); rank-specific thresholds live in RankRequiredAlcohol. Display string SYS_05BTN_MNU_051 in scoring docs. Next probe: Recover CDO default and semantics for BCS_SkillItemDataAsset.RequiredAlcohol: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `bRequiredAlcoholIsPercentage` [unknown, inherited from BCS_SkillItemDataAsset] — Declared bool; omitted in all 21 extracted skill items; default and whether percent mode is used unrecovered. Next probe: Dump CDO / disassemble BCS_SkillItemDataAsset __DefaultConstructor and xref reader in rank/requirement check helper (GetEffectiveTrickRequiredAlcohol 0x144d1f650, p39).
- `RankRequiredAlcohol` [partial, inherited from BCS_SkillItemDataAsset] — Array<int> serialized on 10 items (4 thresholds per item, e.g. Check [1,13,25,37], Pukey Kiss [-4,-3,-2,-1] with OffsetFromAlcoholMax); consumed with RankRequiredAlcoholMode. Next probe: Recover CDO default and semantics for BCS_SkillItemDataAsset.RankRequiredAlcohol: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `RankRequiredAlcoholMode` [partial, inherited from BCS_SkillItemDataAsset] — Enum EBCS_RankRequiredAlcoholMode; serialized only as OffsetFromAlcoholMax on Pukey Kiss (DA_SkillItemV2_0009); omitted elsewhere (candidate default Absolute). Next probe: Recover CDO default and semantics for BCS_SkillItemDataAsset.RankRequiredAlcoholMode: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `bCanSelect` [partial, inherited from BCS_SkillItemDataAsset] — Bool serialized false on 8/21 assets; likely controls whether the skill can be selected/offered in some context; consumer not traced in p58. Next probe: Recover CDO default and semantics for BCS_SkillItemDataAsset.bCanSelect: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `bRequiresUnopenedGlass` [partial, inherited from BCS_SkillItemDataAsset] — Bool true on 1 asset (DA_SkillItemV2_0001 Check); perGlass condition; exact consumer not traced in p58. Next probe: Recover CDO default and semantics for BCS_SkillItemDataAsset.bRequiresUnopenedGlass: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `bAutoRemove` [partial, inherited from BCS_SkillItemDataAsset] — Bool true on 8 assets; likely removes the skill item automatically after use; consumer unverified in p58. Next probe: Recover CDO default and semantics for BCS_SkillItemDataAsset.bAutoRemove: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `AutoRemoveRemainTurn` [partial, inherited from BCS_SkillItemDataAsset] — Int serialized as 2 on the 8 bAutoRemove assets; likely remaining turns before auto-removal; consumer unverified in p58. Next probe: Recover CDO default and semantics for BCS_SkillItemDataAsset.AutoRemoveRemainTurn: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `MovieBackFlipbook` [unknown, inherited from BCS_SkillItemDataAsset] — Declared soft-object flipbook; omitted in all 21 extracted skill items; default and runtime use unrecovered. Next probe: Recover CDO default via __DefaultConstructor/CDO dump; xref PaperFlipbook reader in skill movie/UI widgets.
- `bNoFadeOnMovieFinish` [partial, inherited from BCS_SkillItemDataAsset] — Bool true on 1 asset (DA_SkillItemV2_0005 Bell of Confusion); likely suppresses fade after its movie; consumer unverified in p58. Next probe: Recover CDO default and semantics for BCS_SkillItemDataAsset.bNoFadeOnMovieFinish: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `Source` [unknown, inherited from BCS_SkillItemDataAsset] — Declared object ref; omitted in all 21 extracted skill items; default and runtime use unrecovered. Next probe: Recover CDO default via __DefaultConstructor/CDO dump; xref UObject* Source reader in skill item grant/upgrade code.
- `bIsSealed` [unknown, inherited from BCS_SkillItemDataAsset] — Declared bool; omitted in all 21 extracted skill items (possibly runtime seal state rather than authored data); default unrecovered. Next probe: Dump CDO default; verify whether runtime seal state (BCS_FamSkillAbility_SealRandomTricks) reads/writes this property or a component field.
- `bIsFaceDown` [unknown, inherited from BCS_SkillItemDataAsset] — Declared bool; omitted in all 21 extracted skill items (possibly runtime face-down state); default unrecovered. Next probe: Dump CDO default; xref face-down UI/card state reader (likely runtime display state, not authored).
- `RequiredUnlockedSpecialDrinkCount` [partial] — Int serialized on 2/19 fam skills (values 1, 2); likely gate on unlocked special drink count; consumer not traced in p58. Next probe: Recover runtime semantics for BCS_FamSkillItemDataAsset.RequiredUnlockedSpecialDrinkCount: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `RequiredUnlockedDrinks` [partial] — Array of soft drink refs serialized on 1/19 fam skills; likely gates availability on unlocked drinks; consumer not traced in p58. Next probe: Recover runtime semantics for BCS_FamSkillItemDataAsset.RequiredUnlockedDrinks: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `RequiredFamAlcoholPercent` [partial] — Int percent serialized as 50 on 1/19 fam skills; likely gates by Fam alcohol percentage; consumer not traced in p58. Next probe: Recover runtime semantics for BCS_FamSkillItemDataAsset.RequiredFamAlcoholPercent: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `CutInCategory` [partial] — Enum EBCS_FamTrickCategory (Rule/Bottle/Card) serialized on 16/19 fam skills; drives CS_Battle_FamRule_CutIn SE selection per p08 (Bottle/Rule/Card, default path); omitted on DA_FamSkillItem_0010 and 2 others (default n… Next probe: Recover runtime semantics for BCS_FamSkillItemDataAsset.CutInCategory: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.

### `BCS_FamTrickCutInDataAsset`
- `Flipbooks` [partial] — Map<EBCS_FamTrickCutIn, soft flipbook> with 9 entries; drives PlayFamTrickCutIn (p08 script order; handler 0x144cdbba0 provisional). Next probe: Recover runtime semantics for BCS_FamTrickCutInDataAsset.Flipbooks: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `Height` [unknown] — Declared float; omitted in the single extracted cut-in asset; default and runtime use unrecovered. Next probe: Recover CDO default via __DefaultConstructor/CDO dump and xref reader in cut-in widget/PlayFamTrickCutIn handler (0x144cdbba0, p08 provisional).

### `BCS_GameLevelDataAsset`
- `ChallengeSkipOptions` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover CDO default and semantics for BCS_GameLevelDataAsset.ChallengeSkipOptions: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `VictoryCoinMultiplier` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover CDO default and semantics for BCS_GameLevelDataAsset.VictoryCoinMultiplier: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `SoulDropCount` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover CDO default and semantics for BCS_GameLevelDataAsset.SoulDropCount: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `UniqueSoulDrawRate` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover CDO default and semantics for BCS_GameLevelDataAsset.UniqueSoulDrawRate: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `SoulSpotCandidates` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover CDO default and semantics for BCS_GameLevelDataAsset.SoulSpotCandidates: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `RandomFamSkillPairCostPercent` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover CDO default and semantics for BCS_GameLevelDataAsset.RandomFamSkillPairCostPercent: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.

### `BCS_InputConfig`
- `NativeInputActions` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_InputConfig.NativeInputActions: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `AbilityInputActions` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_InputConfig.AbilityInputActions: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.

### `BCS_InteractPointDataAsset`
- `bIsEnabled` [partial] — Bool serialized false on 3/14 interact points; docs states it defaults to true when omitted in the export (not disassembled by p58). Next probe: Recover runtime semantics for BCS_InteractPointDataAsset.bIsEnabled: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `SpotID` [partial] — Enum EBCS_SearchModeInteractPointID; unique spot identifier across all 14 interact points; runtime binding via spot enum not traced in p58. Next probe: Recover runtime semantics for BCS_InteractPointDataAsset.SpotID: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `Script` [partial] — EventScript soft-object ref serialized on all 14 interact points; target scripts resolve in the extracted event-script catalog (search category). Next probe: Recover runtime semantics for BCS_InteractPointDataAsset.Script: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `AppearOn` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover runtime semantics for BCS_InteractPointDataAsset.AppearOn: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `bIsSpendSearchCost` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_InteractPointDataAsset.bIsSpendSearchCost: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `HiddenPaintingMaterial` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover runtime semantics for BCS_InteractPointDataAsset.HiddenPaintingMaterial: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `HiddenPaintingSourceMaterials` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover runtime semantics for BCS_InteractPointDataAsset.HiddenPaintingSourceMaterials: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.

### `BCS_KeyItemDataAsset`
- `bIsEnabled` [unknown] — Declared bool; omitted in all 3 key-item assets; candidate default true (unverified). Next probe: Recover CDO default and semantics for BCS_KeyItemDataAsset.bIsEnabled: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.

### `BCS_LevelLookDataAsset`
- `PostProcessMaterial` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_LevelLookDataAsset.PostProcessMaterial: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `SearchPostProcessMaterial` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_LevelLookDataAsset.SearchPostProcessMaterial: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `FadeInDuration` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_LevelLookDataAsset.FadeInDuration: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `FadeOutDuration` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_LevelLookDataAsset.FadeOutDuration: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `SrsTintScale` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_LevelLookDataAsset.SrsTintScale: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `bOverrideScreenDark` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_LevelLookDataAsset.bOverrideScreenDark: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `ScreenDarkAdd` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_LevelLookDataAsset.ScreenDarkAdd: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `bOverrideFamTrickDim` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_LevelLookDataAsset.bOverrideFamTrickDim: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `FamTrickDimGain` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_LevelLookDataAsset.FamTrickDimGain: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `MosaicOffStates` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_LevelLookDataAsset.MosaicOffStates: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `bMosaicOffInStatusCheck` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_LevelLookDataAsset.bMosaicOffInStatusCheck: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `MosaicOffCameraOffset` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_LevelLookDataAsset.MosaicOffCameraOffset: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `SpotLightClass` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_LevelLookDataAsset.SpotLightClass: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `SpotLightTransform` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_LevelLookDataAsset.SpotLightTransform: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `SpotLightStrength` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_LevelLookDataAsset.SpotLightStrength: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.

### `BCS_MainGameRuleDataAsset`
- `AutoSaveToastZOrder` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_MainGameRuleDataAsset.AutoSaveToastZOrder: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `HardModifiers` [partial] — BCS_DifficultyModifiers struct: serializes only FamSkillsIgnoringFamAlcoholCondition=[DA_FamSkillItem_0006], FamSkillComboWeightMultipliers=[{SkillItem=0006, Multiplier=2.0}] and FamAlcoholMaxMultiplier=1.5; the other 7… Next probe: Recover runtime semantics for BCS_MainGameRuleDataAsset.HardModifiers: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `TrickCancelButtonZOrder` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_MainGameRuleDataAsset.TrickCancelButtonZOrder: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `InitialCoins` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover CDO default via BCS_MainGameRuleDataAsset __DefaultConstructor/CDO dump (registration func in analysis/gameplay/classes.json) and xref readers in BCS_PlayerProgressSubsystem / BCS_MainGameSubsystem tables (p39/p07); do not assume 0.
- `ChallengeInitialCoins` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover CDO default from __DefaultConstructor/CDO dump and trace challenge-mode reader in BCS_PlayerProgressSubsystem (p07).
- `MaxCoins` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover CDO default from __DefaultConstructor/CDO dump; xref the coin clamp reader in BCS_PlayerProgressSubsystem.AddCoin (p07/p72).
- `HandDiscardCoinPerCard` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover CDO default from __DefaultConstructor/CDO dump; xref discard/hand-cost reader in native game-state table 0x147919310 (p39).
- `OverkillAlcoholMargin` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover CDO default from __DefaultConstructor/CDO dump; xref overkill check (BCS_ChobiCondition_FamOverkill / GA_MainGameState) and rule getter.
- `OverkillCoinPerAlcohol` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover CDO default from __DefaultConstructor/CDO dump; xref CalcVictoryCoinReward/overkill bonus reader in BCS_MainGameSubsystem table 0x147915790.
- `MaxAlcoholMax` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover CDO default from __DefaultConstructor/CDO dump; xref alcohol-max cap reader in BCS_DrinkerStatusComponent / MainGameState.
- `InitialCurrentSkillItemCount` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover CDO default from __DefaultConstructor/CDO dump; xref initial hand/deck setup in BCS_MainGameSubsystem (p39).
- `FinalLevelClearedScript` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover CDO default from __DefaultConstructor/CDO dump and identify target EventScript soft-object ref (likely a soft object property; check schema type) used at final level clear.
- `MaxPlayerLevelOverride` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover CDO default from __DefaultConstructor/CDO dump. Peer p72 reports GetMaxPlayerLevel helper 0x144e0b670 caps base 20 by [MainGameRule+0x180] if >=1; map offset 0x180 to this property.
- `SpecialDrinkRatePerKind` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default from __DefaultConstructor/CDO dump; xref special-drink draw logic in BCS_MainGameSubsystem.SelectRandomFamSkillItem / deck init and GA_MainGameState_PlayDrinkToBoard.
- `WeakSpecialDrinkWeight` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default from __DefaultConstructor/CDO dump; xref weighted special-drink draw reader.
- `StrongSpecialDrinkWeight` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default from __DefaultConstructor/CDO dump; xref weighted special-drink draw reader.
- `BaseDrinkMinRate` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default from __DefaultConstructor/CDO dump; xref base drink minimum draw rate reader.
- `AlcoholUpdateEffectDuration` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover CDO default from __DefaultConstructor/CDO dump; native getter GetAlcoholUpdateEffectDuration(CountUpLength) is called by WB_MainGame_Board_Score (docs/gameplay/scoring.md#L135) - disassemble that getter (p39/p72) and map its rule offset.
- `FamRuleGaugeMax` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover CDO default from __DefaultConstructor/CDO dump; xref AddFamRuleGauge (0x144d1b7f0, p39) gauge clamp.
- `AlcoholUpdateEffectChangeAmountRange` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default from __DefaultConstructor/CDO dump; xref AlcoholUpdateEffectDuration getter / board-score count-up code.
- `SearchAvailableCountDenominator` [partial] — Serialized int 5; likely denominator paired with MaxSearchAvailableCount; exact consumption not recovered. Next probe: Recover runtime semantics for BCS_MainGameRuleDataAsset.SearchAvailableCountDenominator: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `RabbitAppearChance` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default from __DefaultConstructor/CDO dump; xref rabbit appearance roll in SearchModeSubsystem (p41/p43).
- `RabbitRules` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default from __DefaultConstructor/CDO dump; BCS_RabbitRule array mapping and runtime selection logic traced with p41/p43.
- `CoinRabbitSpots` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default from __DefaultConstructor/CDO dump; xref CoinRabbit placement logic (p41/p43).
- `CoinRabbitChance` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default from __DefaultConstructor/CDO dump; xref CoinRabbit spawn chance roll (p41/p43).
- `EscapeSpecialSouls` [partial] — Serialized [DA_Soul_Unique_Ice01, Ice02, Ice03]; docs hypothesis: lose-escape reward chain; exact consumption not recovered. Next probe: Recover runtime semantics for BCS_MainGameRuleDataAsset.EscapeSpecialSouls: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `ChallengeUnlockEndingID` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover CDO default from __DefaultConstructor/CDO dump; xref ending unlock check in BCS_PlayerProgressSubsystem / ending scripts.
- `TripDeathChance` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default from __DefaultConstructor/CDO dump; xref trip/death roll in BCS_MainGameSubsystem / GA_MainGameState.
- `TripDeathChanceAfterAchieved` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default from __DefaultConstructor/CDO dump; xref trip/death roll after achievement in GA_MainGameState.
- `TripDeathEndingID` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover CDO default from __DefaultConstructor/CDO dump; xref ending ID reader in trip-death flow.
- `SelfDestructTrick` [partial] — Serialized ref DA_SkillItemV2_0003 (Cool Off); name indicates a limited-use Search trick; consumption not recovered. Next probe: Recover runtime semantics for BCS_MainGameRuleDataAsset.SelfDestructTrick: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `SelfDestructUseCount` [partial] — Serialized int 3; likely paired use count for SelfDestructTrick; consumption not recovered. Next probe: Recover runtime semantics for BCS_MainGameRuleDataAsset.SelfDestructUseCount: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `FamRoomRetreatTrick` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default from __DefaultConstructor/CDO dump; identify soft skill-item ref and reader in FamRoom retreat flow (p41/p43).
- `FamRoomRetreatMinGameLevel` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default from __DefaultConstructor/CDO dump; xref FamRoom retreat condition reader (p41/p43).
- `OneNightEndingCount` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover CDO default from __DefaultConstructor/CDO dump; xref ending-count logic in BCS_PlayerProgressSubsystem / ending scripts.

### `BCS_NegaPulseDataAsset`
- `bEnabled` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_NegaPulseDataAsset.bEnabled: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `MinAlcohol` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_NegaPulseDataAsset.MinAlcohol: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `TriggerAnchor` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_NegaPulseDataAsset.TriggerAnchor: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `StartOffsetFromDrinkEnd` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_NegaPulseDataAsset.StartOffsetFromDrinkEnd: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `StartTimeFromPlayerDrink` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_NegaPulseDataAsset.StartTimeFromPlayerDrink: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `ResultGapAfterPulse` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_NegaPulseDataAsset.ResultGapAfterPulse: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `Material` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_NegaPulseDataAsset.Material: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `DarkColor` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_NegaPulseDataAsset.DarkColor: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `LightColor` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_NegaPulseDataAsset.LightColor: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `Contrast` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_NegaPulseDataAsset.Contrast: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `Nega` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_NegaPulseDataAsset.Nega: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `NormalNegaScale` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_NegaPulseDataAsset.NormalNegaScale: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BustNegaScale` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_NegaPulseDataAsset.BustNegaScale: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `Zoom` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_NegaPulseDataAsset.Zoom: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `ColorShift` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_NegaPulseDataAsset.ColorShift: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BeatCount` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_NegaPulseDataAsset.BeatCount: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BeatInterval` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_NegaPulseDataAsset.BeatInterval: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BeatStrengthDecay` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_NegaPulseDataAsset.BeatStrengthDecay: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BeatSound` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_NegaPulseDataAsset.BeatSound: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BeatSoundVolume` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_NegaPulseDataAsset.BeatSoundVolume: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `BustBeatSoundVolume` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_NegaPulseDataAsset.BustBeatSoundVolume: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.

### `BCS_PostProcessDarkBlendable`
- `Material` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_PostProcessDarkBlendable.Material: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `DarkAdd` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_PostProcessDarkBlendable.DarkAdd: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `NoiseAdd` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_PostProcessDarkBlendable.NoiseAdd: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `NoiseSpeed` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_PostProcessDarkBlendable.NoiseSpeed: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.

### `BCS_SearchModeCharacterDataAsset`
- `PropertyBag` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover CDO default and semantics for BCS_SearchModeCharacterDataAsset.PropertyBag: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.

### `BCS_SkillItemDataAsset`
- `bIsEnabled` [partial] — Serialized false on 3 legacy assets (DA_SkillItem_0006..0008); omitted on the other 18. Likely an enable flag with CDO default true, but default not disassembled in p58. Next probe: Recover runtime semantics for BCS_SkillItemDataAsset.bIsEnabled: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `bIsSpecial` [partial] — Serialized true on 18/21 skill items; likely special-item classification used by draw/UI logic; consumer not traced in p58. Next probe: Recover runtime semantics for BCS_SkillItemDataAsset.bIsSpecial: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `DescriptionImage` [partial] — Optional soft-object texture (glass/bottle illustration) serialized on 10/21 assets; UI consumer not verified in p58. Next probe: Recover runtime semantics for BCS_SkillItemDataAsset.DescriptionImage: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `DescriptionImageScale` [partial] — Float scale serialized as 0.68 on 3/21 assets; likely scales DescriptionImage in UI; consumer not verified in p58. Next probe: Recover runtime semantics for BCS_SkillItemDataAsset.DescriptionImageScale: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `RandomDrawRate` [partial] — Integer draw rate serialized on 3 items (Check=70, Double-Fist=20, Cool Off=10); exact use in selection weighed against deck/level logic not recovered in p58. Next probe: Recover runtime semantics for BCS_SkillItemDataAsset.RandomDrawRate: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `HandCountDrawDecay` [partial] — Float decay 0.7 serialized on 2 items (Double-Fist, Cool Off); likely reduces draw rate with hand count; formula not recovered in p58. Next probe: Recover runtime semantics for BCS_SkillItemDataAsset.HandCountDrawDecay: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `RequiredAlcohol` [partial] — Integer alcohol requirement serialized on 9 items (values 1, 2, 10); rank-specific thresholds live in RankRequiredAlcohol. Display string SYS_05BTN_MNU_051 in scoring docs. Next probe: Recover runtime semantics for BCS_SkillItemDataAsset.RequiredAlcohol: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `bRequiredAlcoholIsPercentage` [unknown] — Declared bool; omitted in all 21 extracted skill items; default and whether percent mode is used unrecovered. Next probe: Dump CDO / disassemble BCS_SkillItemDataAsset __DefaultConstructor and xref reader in rank/requirement check helper (GetEffectiveTrickRequiredAlcohol 0x144d1f650, p39).
- `RankRequiredAlcohol` [partial] — Array<int> serialized on 10 items (4 thresholds per item, e.g. Check [1,13,25,37], Pukey Kiss [-4,-3,-2,-1] with OffsetFromAlcoholMax); consumed with RankRequiredAlcoholMode. Next probe: Recover runtime semantics for BCS_SkillItemDataAsset.RankRequiredAlcohol: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `RankRequiredAlcoholMode` [partial] — Enum EBCS_RankRequiredAlcoholMode; serialized only as OffsetFromAlcoholMax on Pukey Kiss (DA_SkillItemV2_0009); omitted elsewhere (candidate default Absolute). Next probe: Recover runtime semantics for BCS_SkillItemDataAsset.RankRequiredAlcoholMode: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `bCanSelect` [partial] — Bool serialized false on 8/21 assets; likely controls whether the skill can be selected/offered in some context; consumer not traced in p58. Next probe: Recover runtime semantics for BCS_SkillItemDataAsset.bCanSelect: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `bRequiresUnopenedGlass` [partial] — Bool true on 1 asset (DA_SkillItemV2_0001 Check); perGlass condition; exact consumer not traced in p58. Next probe: Recover runtime semantics for BCS_SkillItemDataAsset.bRequiresUnopenedGlass: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `bAutoRemove` [partial] — Bool true on 8 assets; likely removes the skill item automatically after use; consumer unverified in p58. Next probe: Recover runtime semantics for BCS_SkillItemDataAsset.bAutoRemove: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `AutoRemoveRemainTurn` [partial] — Int serialized as 2 on the 8 bAutoRemove assets; likely remaining turns before auto-removal; consumer unverified in p58. Next probe: Recover runtime semantics for BCS_SkillItemDataAsset.AutoRemoveRemainTurn: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `MovieBackFlipbook` [unknown] — Declared soft-object flipbook; omitted in all 21 extracted skill items; default and runtime use unrecovered. Next probe: Recover CDO default via __DefaultConstructor/CDO dump; xref PaperFlipbook reader in skill movie/UI widgets.
- `bNoFadeOnMovieFinish` [partial] — Bool true on 1 asset (DA_SkillItemV2_0005 Bell of Confusion); likely suppresses fade after its movie; consumer unverified in p58. Next probe: Recover runtime semantics for BCS_SkillItemDataAsset.bNoFadeOnMovieFinish: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `Source` [unknown] — Declared object ref; omitted in all 21 extracted skill items; default and runtime use unrecovered. Next probe: Recover CDO default via __DefaultConstructor/CDO dump; xref UObject* Source reader in skill item grant/upgrade code.
- `bIsSealed` [unknown] — Declared bool; omitted in all 21 extracted skill items (possibly runtime seal state rather than authored data); default unrecovered. Next probe: Dump CDO default; verify whether runtime seal state (BCS_FamSkillAbility_SealRandomTricks) reads/writes this property or a component field.
- `bIsFaceDown` [unknown] — Declared bool; omitted in all 21 extracted skill items (possibly runtime face-down state); default unrecovered. Next probe: Dump CDO default; xref face-down UI/card state reader (likely runtime display state, not authored).

### `BCS_SkillItemDeckDataAsset`
- `DeckItems` [partial] — Array<BCS_FamSkillItemDeckItem> with 20 entries, each {SkillItemDataAsset: null, NeedRoundCount: 0} in the extracted asset; likely runtime deck state, not authored selection. Next probe: Recover runtime semantics for BCS_SkillItemDeckDataAsset.DeckItems: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.

### `BCS_SoulDataAsset`
- `bIsEnabled` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_SoulDataAsset.bIsEnabled: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `SoulID` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_SoulDataAsset.SoulID: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `Category` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_SoulDataAsset.Category: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `SoulName` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_SoulDataAsset.SoulName: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `DescriptionMain` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_SoulDataAsset.DescriptionMain: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `DescriptionSub` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_SoulDataAsset.DescriptionSub: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `AcceptDescription` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_SoulDataAsset.AcceptDescription: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `ChoiceAcceptText` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover runtime semantics for BCS_SoulDataAsset.ChoiceAcceptText: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `ChoiceRejectText` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover runtime semantics for BCS_SoulDataAsset.ChoiceRejectText: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `IconFlipbook` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover runtime semantics for BCS_SoulDataAsset.IconFlipbook: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `MenuIconFlipbook` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover runtime semantics for BCS_SoulDataAsset.MenuIconFlipbook: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `RequiredCoin` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover runtime semantics for BCS_SoulDataAsset.RequiredCoin: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `DrawWeight` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover runtime semantics for BCS_SoulDataAsset.DrawWeight: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `DrawSeriesID` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover runtime semantics for BCS_SoulDataAsset.DrawSeriesID: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `AppearOn` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover runtime semantics for BCS_SoulDataAsset.AppearOn: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `AppearCondition` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover runtime semantics for BCS_SoulDataAsset.AppearCondition: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `bGuaranteedWhenAvailable` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover runtime semantics for BCS_SoulDataAsset.bGuaranteedWhenAvailable: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `FixedSpotCandidates` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover runtime semantics for BCS_SoulDataAsset.FixedSpotCandidates: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `SupersedesSoulIDs` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_SoulDataAsset.SupersedesSoulIDs: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `AcquireEffect` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover runtime semantics for BCS_SoulDataAsset.AcquireEffect: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `AcquireScript` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover runtime semantics for BCS_SoulDataAsset.AcquireScript: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `PassiveEffect` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover runtime semantics for BCS_SoulDataAsset.PassiveEffect: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `NextRoundEffect` [partial] — Field name is referenced in existing gameplay docs (see doc_mentions); exact runtime semantics were not independently verified in p58. Next probe: Recover runtime semantics for BCS_SoulDataAsset.NextRoundEffect: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.

### `BCS_StaffRollDataAsset`
- `Entries` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_StaffRollDataAsset.Entries: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `FontObject` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_StaffRollDataAsset.FontObject: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `TitleFontSize` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_StaffRollDataAsset.TitleFontSize: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `RoleFontSize` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_StaffRollDataAsset.RoleFontSize: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `NameFontSize` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_StaffRollDataAsset.NameFontSize: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `LineSpacing` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_StaffRollDataAsset.LineSpacing: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `SpaceHeight` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_StaffRollDataAsset.SpaceHeight: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `TextColor` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_StaffRollDataAsset.TextColor: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `RoleColor` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_StaffRollDataAsset.RoleColor: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `RowsTable` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_StaffRollDataAsset.RowsTable: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `HeadingStyle` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_StaffRollDataAsset.HeadingStyle: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `RoleStyle` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_StaffRollDataAsset.RoleStyle: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `NameStyle` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_StaffRollDataAsset.NameStyle: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `CenterOverrides` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_StaffRollDataAsset.CenterOverrides: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `NameOnlySections` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_StaffRollDataAsset.NameOnlySections: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `ColumnGap` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_StaffRollDataAsset.ColumnGap: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BlankRowHeight` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_StaffRollDataAsset.BlankRowHeight: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `MaxConsecutiveBlankRows` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_StaffRollDataAsset.MaxConsecutiveBlankRows: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `TargetDurationSeconds` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_StaffRollDataAsset.TargetDurationSeconds: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `Background` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_StaffRollDataAsset.Background: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `BackgroundColor` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_StaffRollDataAsset.BackgroundColor: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `ScrollSpeed` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_StaffRollDataAsset.ScrollSpeed: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `StartDelaySeconds` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_StaffRollDataAsset.StartDelaySeconds: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `EndHoldSeconds` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_StaffRollDataAsset.EndHoldSeconds: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `bAllowSkip` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_StaffRollDataAsset.bAllowSkip: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `SkipButtonClass` [unknown] — Serialized field; runtime semantics not recovered. Next probe: Recover runtime semantics for BCS_StaffRollDataAsset.SkipButtonClass: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.
- `SkipButtonOffset` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_StaffRollDataAsset.SkipButtonOffset: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.
- `SkipBGMFadeSeconds` [unknown] — Declared in schema; never serialized in extracted assets; semantics and default unrecovered. Next probe: Recover CDO default and semantics for BCS_StaffRollDataAsset.SkipBGMFadeSeconds: dump CDO / disassemble __DefaultConstructor (reflection registration in analysis/gameplay/classes.json) and xref property readers.

### `BCS_TipsDataAsset`
- `Entries` [partial] — Array<BCS_TipsEntry> serialized in DA_Tips; entries carry ID/TextKey/TextTable/Body/ListText fields; docs tips list describes usage. Next probe: Recover runtime semantics for BCS_TipsDataAsset.Entries: xref readers in native UFunction tables (p39 function index) or Blueprint/Kismet bytecode and confirm the meaning of the observed values.

## 8. Limitations

- CDO defaults for properties not serialized (or omitted in some assets) are not present in the usmap or extracted JSON; they require native constructor/CDO dumps (next probes are recorded per field).
- Semantics marked partial/hypothesis/unknown are not ported logic; they identify what still needs exe/Blueprint/EventScript evidence.
- Peer-reported native addresses and field offsets (p39/p07/p08/p72/p41) are provisional cross-links and were not re-disassembled in p58; p08-inferred offsets (CutInCategory, RandomFamSkillPairCostPercent) are explicitly marked inferred.
- Per-asset nested instanced objects (e.g. BCS_SkillEffect_* in skill_items.json objects map) are counted by count only in the owning asset record; their bodies remain in extracted JSON and are not duplicated in this catalog.
- Extracted values are limited to the p58 canonical extraction (analysis/gameplay/extracted); classes without extracted assets are schema-only and have no observed values.
- DT_StaffRoll/DT_StaffRoll_Ending rows are summarized/field-profiled; full 1181/183 rows live in the extracted JSON and are hashed (rows_sha256) rather than duplicated here.
- FText resolution covers the extracted 17 localization tables/15 languages; unresolved refs are listed explicitly. Inline FText literals (3 legacy skill names, staff-roll labels) are counted as literals, not localization keys.
- Enum coverage is anchored on schema field-type references; three media-option enums appear only inside serialized nested instanced values and are included with observed_only_not_in_schema_field_closure=true. Structs embedded only inside opaque InstancedStruct / nested object values are not part of the static struct closure.

## 9. Reproduction

```powershell
python tools/gameplay/build_dataasset_catalog.py
python tools/gameplay/verify_dataasset_catalog.py
```
