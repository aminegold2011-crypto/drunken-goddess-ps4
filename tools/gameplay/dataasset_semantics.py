#!/usr/bin/env python3
"""Curated field semantics for the p58 gameplay DataAsset catalog.

Status vocabulary (mirrored in dataasset_catalog.json):
  confirmed : explicitly verified from extracted values and/or existing gameplay docs/analysis
  partial   : role/type/values known or referenced by docs, but full runtime rule not verified in p58
  hypothesis: name/indirect evidence only
  unknown   : no runtime-semantics evidence; must carry a next_probe

Every entry is evidence-backed by extracted data, existing repo analysis/docs, or
explicitly-labelled peer-reported native anchors.  Nothing here is invented.
"""

# (declared_in_class, field_name) -> (status, summary, [evidence sources])
SEM = {
    # ------------------------------------------------------------------ drinks
    ("BCS_DrinkDataAsset", "bIsEnabled"): (
        "unknown",
        "Bool flag; omitted in all 12 extracted drink assets. Candidate default-constructor callback 0x144cefce0 (registration 0x144cecea0) writes byte [rbx+0x30]=1, but offset-to-property mapping is unverified.",
        ["analysis/gameplay/extracted/data/drinks.json", "p58 disassembly probe: registration 0x144cecea0 -> callback 0x144cefce0"],
    ),
    ("BCS_DrinkDataAsset", "DrinkID"): (
        "confirmed",
        "Integer drink identifier; 12 distinct values 10..120 in steps of 10 across all extracted drinks.",
        ["analysis/gameplay/extracted/data/drinks.json", "analysis/gameplay/skill_items.json"],
    ),
    ("BCS_DrinkDataAsset", "DrinkName"): (
        "confirmed",
        "Localized FText display name (DA_LocalizeTextData_Drink keys SYS_02BOT_NN_00); all 12 keys resolve in en/ja and the other 13 languages.",
        ["analysis/gameplay/extracted/data/drinks.json", "analysis/gameplay/extracted/text/DA_LocalizeTextData_Drink.json"],
    ),
    ("BCS_DrinkDataAsset", "bIsSpecial"): (
        "partial",
        "Serialized only when true (8/12 drinks); likely marks the special-drink category, but the draw/usage consumer is not verified in p58.",
        ["analysis/gameplay/extracted/data/drinks.json"],
    ),
    ("BCS_DrinkDataAsset", "bDrawOnlyByTransform"): (
        "hypothesis",
        "Serialized true on 3/12 drinks. Name suggests the drink is excluded from normal draws and only produced by DrinkTransformRules; consumer not traced in p58.",
        ["analysis/gameplay/extracted/data/drinks.json", "docs/gameplay/scoring.md#L159-L162"],
    ),
    ("BCS_DrinkDataAsset", "Alcohol"): (
        "partial",
        "Serialized alcohol value on all 12 drinks; observed values -3, 1, 5, 9. Bar runtime use is covered by docs/gameplay/bar_runtime.md and p04/p39; exact formula not re-derived here.",
        ["analysis/gameplay/extracted/data/drinks.json", "docs/gameplay/bar_runtime.md"],
    ),
    ("BCS_DrinkDataAsset", "FinalAlcohol"): (
        "partial",
        "Named by WB_MainGame_DrinkResult (with Bartender ResultAlcohol/FinalAlcohol) in scoring docs; never serialized in the 12 drink assets, so runtime source/CDO default is unrecovered.",
        ["docs/gameplay/scoring.md#L149"],
    ),
    ("BCS_DrinkDataAsset", "bIgnorePerGlassAlcoholEffects"): (
        "hypothesis",
        "Serialized true on 1/12 drinks; name suggests per-glass alcohol effects are skipped for this drink; consumer unverified in p58.",
        ["analysis/gameplay/extracted/data/drinks.json"],
    ),
    ("BCS_DrinkDataAsset", "ResultAlcohol"): (
        "partial",
        "Referenced by WB_MainGame_DrinkResult alongside FinalAlcohol; never serialized in the 12 drink assets (likely runtime/transient result), CDO default unrecovered.",
        ["docs/gameplay/scoring.md#L149"],
    ),
    ("BCS_DrinkDataAsset", "TP"): (
        "partial",
        "Serialized int on 11/12 drinks (1 asset omits it); observed values 1, 2, 3. Meaning of TP not documented in repo analysis.",
        ["analysis/gameplay/extracted/data/drinks.json"],
    ),
    ("BCS_DrinkDataAsset", "bAlcoholFollowsBartender"): (
        "hypothesis",
        "Serialized true on 1/12 drinks; name suggests the served drink's alcohol follows the bartender's value; unverified.",
        ["analysis/gameplay/extracted/data/drinks.json"],
    ),
    ("BCS_DrinkDataAsset", "Icon"): (
        "confirmed",
        "Soft-object texture reference; 12 distinct DA_Bottle texture paths, each present in the cooked package index.",
        ["analysis/gameplay/extracted/data/drinks.json", "analysis/gameplay/data_assets.json#directory_index_sorted_paths"],
    ),
    ("BCS_DrinkDataAsset", "Description"): (
        "unknown",
        "Declared FText; omitted in all 12 extracted drink assets. Likely localized description but neither text key nor default is observed.",
        ["analysis/gameplay/dataasset_schema.json"],
    ),
    ("BCS_DrinkDataAsset", "Effects"): (
        "unknown",
        "Declared TArray<UObject*>; omitted in all 12 extracted drink assets. Beta/legacy per-drink effect objects are not present in extracted payloads.",
        ["analysis/gameplay/dataasset_schema.json"],
    ),
    ("BCS_DrinkDataAsset", "AdditionalSkills"): (
        "confirmed",
        "Weighted additional-skill list, 3 entries on all 12 drinks; each entry is BCS_WeightedAdditionalSkill {Skill -> DA_SkillItemV2_* asset, Weight int}; native getters GetAdditionalSkills 0x144cf76f0 / GetAdditionalSkillRandom 0x144cf7650 / HasAdditionalSkill 0x144cf8a40 are reported by p39.",
        ["analysis/gameplay/extracted/data/drinks.json", "analysis/gameplay/dataasset_native_anchors.json (p39, provisional)"],
    ),
    ("BCS_DrinkDataAsset", "AdditionalSpecialSkill"): (
        "partial",
        "Optional ref to a special skill item, serialized on 7/12 drinks; native GetAdditionalSkillRandom (p39, 0x144cf7650) is the likely selector but its algorithm is not yet recovered.",
        ["analysis/gameplay/extracted/data/drinks.json", "analysis/gameplay/dataasset_native_anchors.json (p39, provisional)"],
    ),
    ("BCS_DrinkDataAsset", "ID"): (
        "unknown",
        "Declared int32 (IntProperty); omitted in all 12 extracted drink assets; distinct from integer DrinkID. Semantics/default unrecovered.",
        ["analysis/gameplay/dataasset_schema.json"],
    ),
    ("BCS_DrinkDataAsset", "AppliedBlessingCount"): (
        "unknown",
        "Declared int; omitted in all 12 extracted drink assets. Possibly counts applied blessings at runtime; default unrecovered.",
        ["analysis/gameplay/dataasset_schema.json"],
    ),
    ("BCS_DrinkDataAsset", "DefaultAlcohol"): (
        "unknown",
        "Declared int; omitted in all 12 extracted drink assets; default and runtime use unrecovered.",
        ["analysis/gameplay/dataasset_schema.json"],
    ),
    # -------------------------------------------------------------- skill items
    ("BCS_SkillItemDataAsset", "bIsEnabled"): (
        "partial",
        "Serialized false on 3 legacy assets (DA_SkillItem_0006..0008); omitted on the other 18. Likely an enable flag with CDO default true, but default not disassembled in p58.",
        ["analysis/gameplay/extracted/data/skill_items.json"],
    ),
    ("BCS_SkillItemDataAsset", "bIsSpecial"): (
        "partial",
        "Serialized true on 18/21 skill items; likely special-item classification used by draw/UI logic; consumer not traced in p58.",
        ["analysis/gameplay/extracted/data/skill_items.json"],
    ),
    ("BCS_SkillItemDataAsset", "SkillItemID"): (
        "confirmed",
        "Integer skill-item identity: V2 active 1..10, buff/debuff 101..104/201..204, legacy key items 6..8 (as observed across the 21 assets); used as map/table identity across rule and level lists.",
        ["analysis/gameplay/extracted/data/skill_items.json", "analysis/gameplay/skill_items.json", "docs/gameplay/scoring.md#L178-L193"],
    ),
    ("BCS_SkillItemDataAsset", "ItemName"): (
        "confirmed",
        "FText display name: 18 V2 items reference DA_LocalizeTextData_Trick keys (all resolve, 15 languages); the 3 legacy items DA_SkillItem_0006..0008 store inline Japanese literals (silver/gold/fam keys), not localization keys.",
        ["analysis/gameplay/extracted/data/skill_items.json"],
    ),
    ("BCS_SkillItemDataAsset", "Icon"): (
        "confirmed",
        "Soft-object icon texture reference; present on all 21 assets and all targets present in the package index.",
        ["analysis/gameplay/extracted/data/skill_items.json", "analysis/gameplay/data_assets.json#directory_index_sorted_paths"],
    ),
    ("BCS_SkillItemDataAsset", "DescriptionImage"): (
        "partial",
        "Optional soft-object texture (glass/bottle illustration) serialized on 10/21 assets; UI consumer not verified in p58.",
        ["analysis/gameplay/extracted/data/skill_items.json"],
    ),
    ("BCS_SkillItemDataAsset", "DescriptionImageScale"): (
        "partial",
        "Float scale serialized as 0.68 on 3/21 assets; likely scales DescriptionImage in UI; consumer not verified in p58.",
        ["analysis/gameplay/extracted/data/skill_items.json"],
    ),
    ("BCS_SkillItemDataAsset", "RandomDrawRate"): (
        "partial",
        "Integer draw rate serialized on 3 items (Check=70, Double-Fist=20, Cool Off=10); exact use in selection weighed against deck/level logic not recovered in p58.",
        ["analysis/gameplay/extracted/data/skill_items.json", "docs/gameplay/scoring.md#L178-L184"],
    ),
    ("BCS_SkillItemDataAsset", "HandCountDrawDecay"): (
        "partial",
        "Float decay 0.7 serialized on 2 items (Double-Fist, Cool Off); likely reduces draw rate with hand count; formula not recovered in p58.",
        ["analysis/gameplay/extracted/data/skill_items.json"],
    ),
    ("BCS_SkillItemDataAsset", "RequiredAlcohol"): (
        "partial",
        "Integer alcohol requirement serialized on 9 items (values 1, 2, 10); rank-specific thresholds live in RankRequiredAlcohol. Display string SYS_05BTN_MNU_051 in scoring docs.",
        ["analysis/gameplay/extracted/data/skill_items.json", "docs/gameplay/scoring.md#L178-L193"],
    ),
    ("BCS_SkillItemDataAsset", "bRequiredAlcoholIsPercentage"): (
        "unknown",
        "Declared bool; omitted in all 21 extracted skill items; default and whether percent mode is used unrecovered.",
        ["analysis/gameplay/dataasset_schema.json"],
    ),
    ("BCS_SkillItemDataAsset", "RankRequiredAlcohol"): (
        "partial",
        "Array<int> serialized on 10 items (4 thresholds per item, e.g. Check [1,13,25,37], Pukey Kiss [-4,-3,-2,-1] with OffsetFromAlcoholMax); consumed with RankRequiredAlcoholMode.",
        ["analysis/gameplay/extracted/data/skill_items.json", "docs/gameplay/scoring.md#L178-L193"],
    ),
    ("BCS_SkillItemDataAsset", "RankRequiredAlcoholMode"): (
        "partial",
        "Enum EBCS_RankRequiredAlcoholMode; serialized only as OffsetFromAlcoholMax on Pukey Kiss (DA_SkillItemV2_0009); omitted elsewhere (candidate default Absolute).",
        ["analysis/gameplay/extracted/data/skill_items.json", "docs/gameplay/scoring.md#L190"],
    ),
    ("BCS_SkillItemDataAsset", "bCanSelect"): (
        "partial",
        "Bool serialized false on 8/21 assets; likely controls whether the skill can be selected/offered in some context; consumer not traced in p58.",
        ["analysis/gameplay/extracted/data/skill_items.json"],
    ),
    ("BCS_SkillItemDataAsset", "bRequiresUnopenedGlass"): (
        "partial",
        "Bool true on 1 asset (DA_SkillItemV2_0001 Check); perGlass condition; exact consumer not traced in p58.",
        ["analysis/gameplay/extracted/data/skill_items.json", "docs/gameplay/scoring.md#L182"],
    ),
    ("BCS_SkillItemDataAsset", "bAutoRemove"): (
        "partial",
        "Bool true on 8 assets; likely removes the skill item automatically after use; consumer unverified in p58.",
        ["analysis/gameplay/extracted/data/skill_items.json"],
    ),
    ("BCS_SkillItemDataAsset", "AutoRemoveRemainTurn"): (
        "partial",
        "Int serialized as 2 on the 8 bAutoRemove assets; likely remaining turns before auto-removal; consumer unverified in p58.",
        ["analysis/gameplay/extracted/data/skill_items.json"],
    ),
    ("BCS_SkillItemDataAsset", "SkillDataMap"): (
        "confirmed",
        "Map<EBCS_SkillType, BCS_SkillData> serialized as Key/Value list on all 21 assets; BCS_SkillData holds Icons, SkillName FText, SkillType, bForceMoveToSelectGlass, RankDataMap<int, BCS_SkillRankData>, SkillVideo, SkillScript, ReactionScript, AfterCheerScript; nested effect objects live in the asset's objects table.",
        ["analysis/gameplay/extracted/data/skill_items.json", "analysis/gameplay/dataasset_schema.json"],
    ),
    ("BCS_SkillItemDataAsset", "MovieBackFlipbook"): (
        "unknown",
        "Declared soft-object flipbook; omitted in all 21 extracted skill items; default and runtime use unrecovered.",
        ["analysis/gameplay/dataasset_schema.json"],
    ),
    ("BCS_SkillItemDataAsset", "bNoFadeOnMovieFinish"): (
        "partial",
        "Bool true on 1 asset (DA_SkillItemV2_0005 Bell of Confusion); likely suppresses fade after its movie; consumer unverified in p58.",
        ["analysis/gameplay/extracted/data/skill_items.json", "docs/gameplay/scoring.md#L186"],
    ),
    ("BCS_SkillItemDataAsset", "Source"): (
        "unknown",
        "Declared object ref; omitted in all 21 extracted skill items; default and runtime use unrecovered.",
        ["analysis/gameplay/dataasset_schema.json"],
    ),
    ("BCS_SkillItemDataAsset", "bIsSealed"): (
        "unknown",
        "Declared bool; omitted in all 21 extracted skill items (possibly runtime seal state rather than authored data); default unrecovered.",
        ["analysis/gameplay/dataasset_schema.json"],
    ),
    ("BCS_SkillItemDataAsset", "bIsFaceDown"): (
        "unknown",
        "Declared bool; omitted in all 21 extracted skill items (possibly runtime face-down state); default unrecovered.",
        ["analysis/gameplay/dataasset_schema.json"],
    ),
    # -------------------------------------------------------- fam skill extras
    ("BCS_FamSkillItemDataAsset", "RequiredUnlockedSpecialDrinkCount"): (
        "partial",
        "Int serialized on 2/19 fam skills (values 1, 2); likely gate on unlocked special drink count; consumer not traced in p58.",
        ["analysis/gameplay/extracted/data/fam_skills.json"],
    ),
    ("BCS_FamSkillItemDataAsset", "RequiredUnlockedDrinks"): (
        "partial",
        "Array of soft drink refs serialized on 1/19 fam skills; likely gates availability on unlocked drinks; consumer not traced in p58.",
        ["analysis/gameplay/extracted/data/fam_skills.json"],
    ),
    ("BCS_FamSkillItemDataAsset", "RequiredFamAlcoholPercent"): (
        "partial",
        "Int percent serialized as 50 on 1/19 fam skills; likely gates by Fam alcohol percentage; consumer not traced in p58.",
        ["analysis/gameplay/extracted/data/fam_skills.json"],
    ),
    ("BCS_FamSkillItemDataAsset", "CutInCategory"): (
        "partial",
        "Enum EBCS_FamTrickCategory (Rule/Bottle/Card) serialized on 16/19 fam skills; drives CS_Battle_FamRule_CutIn SE selection per p08 (Bottle/Rule/Card, default path); omitted on DA_FamSkillItem_0010 and 2 others (default not disassembled here).",
        ["analysis/gameplay/extracted/data/fam_skills.json", "analysis/gameplay/dataasset_native_anchors.json (p08)"],
    ),
    # ----------------------------------------------------------- main game rule
    ("BCS_MainGameRuleDataAsset", "LevelRoundBannerClass"): (
        "confirmed",
        "Class ref serialized as WB_SearchLevelRoundBanner_C (package /Game/Bacchus/Art/UI/SeachMode/WB_SearchLevelRoundBanner); level-round banner widget class.",
        ["analysis/gameplay/extracted/data/main_game_rule.json", "docs/gameplay/search_mode.md#L245-L268"],
    ),
    ("BCS_MainGameRuleDataAsset", "AutoSaveToastClass"): (
        "confirmed",
        "Class ref serialized as WB_AutoSaveToast_C (package /Game/Bacchus/Art/UI/Common/WB_AutoSaveToast); autosave toast widget class.",
        ["analysis/gameplay/extracted/data/main_game_rule.json", "docs/gameplay/search_mode.md#L245-L268"],
    ),
    ("BCS_MainGameRuleDataAsset", "HardModifiers"): (
        "partial",
        "BCS_DifficultyModifiers struct: serializes only FamSkillsIgnoringFamAlcoholCondition=[DA_FamSkillItem_0006], FamSkillComboWeightMultipliers=[{SkillItem=0006, Multiplier=2.0}] and FamAlcoholMaxMultiplier=1.5; the other 7 struct fields are omitted (defaults unrecovered).",
        ["analysis/gameplay/extracted/data/main_game_rule.json", "docs/gameplay/scoring.md#L157-L162"],
    ),
    ("BCS_MainGameRuleDataAsset", "NegaPulse"): (
        "confirmed",
        "Soft-object ref serialized as DA_NegaPulse (/Game/Bacchus/Gameplay/MainGame/Other/DA_NegaPulse).",
        ["analysis/gameplay/extracted/data/main_game_rule.json", "docs/gameplay/search_mode.md#L245-L268"],
    ),
    ("BCS_MainGameRuleDataAsset", "LevelLookSrsOutlineMaterial"): (
        "confirmed",
        "Soft-object ref serialized as MI_PP_SRSOutline (/Game/Bacchus/Art/PostProcess/MI_PP_SRSOutline).",
        ["analysis/gameplay/extracted/data/main_game_rule.json", "docs/gameplay/search_mode.md#L245-L268"],
    ),
    ("BCS_MainGameRuleDataAsset", "TrickCancelButtonClass"): (
        "confirmed",
        "Class ref serialized as WB_Common_TrickCancelButton_C.",
        ["analysis/gameplay/extracted/data/main_game_rule.json", "docs/gameplay/search_mode.md#L245-L268"],
    ),
    ("BCS_MainGameRuleDataAsset", "TrickCancelButtonOffset"): (
        "confirmed",
        "Vector2D serialized as X=-190.0, Y=-170.0.",
        ["analysis/gameplay/extracted/data/main_game_rule.json", "docs/gameplay/search_mode.md#L245-L268"],
    ),
    ("BCS_MainGameRuleDataAsset", "InitialAlcoholMax"): (
        "confirmed",
        "Initial maximum alcohol serialized as 14; also referenced in docs/gameplay/scoring.md and search_mode.md.",
        ["analysis/gameplay/extracted/data/main_game_rule.json", "docs/gameplay/scoring.md#L157"],
    ),
    ("BCS_MainGameRuleDataAsset", "InitialUnlockedDrinks"): (
        "confirmed",
        "Initial unlocked drink list serialized as [DA_Drink_0010, DA_Drink_0020].",
        ["analysis/gameplay/extracted/data/main_game_rule.json", "docs/gameplay/search_mode.md#L249-L255"],
    ),
    ("BCS_MainGameRuleDataAsset", "GameLevelDatas"): (
        "confirmed",
        "Ordered game-level list serialized as DA_GameLevel_01..05.",
        ["analysis/gameplay/extracted/data/main_game_rule.json", "docs/gameplay/search_mode.md#L251-L280"],
    ),
    ("BCS_MainGameRuleDataAsset", "FamAnimationChooserTable"): (
        "confirmed",
        "Soft-object ref serialized as CT_MovieSource_Fam_V3 (/Game/Bacchus/Gameplay/Character/Fam/Anim/CT_MovieSource_Fam_V3).",
        ["analysis/gameplay/extracted/data/main_game_rule.json", "docs/gameplay/fam_runtime.md"],
    ),
    ("BCS_MainGameRuleDataAsset", "PlayerLevelDataTable"): (
        "confirmed",
        "Soft-object ref serialized as DT_PlayerLevelStatus (row struct BCS_PlayerLevelTableRow, 20 rows).",
        ["analysis/gameplay/extracted/data/main_game_rule.json", "docs/gameplay/scoring.md#L53-L75"],
    ),
    ("BCS_MainGameRuleDataAsset", "DrinkTransformRules"): (
        "confirmed",
        "Array<BCS_DrinkTransformRule> with 2 entries: DA_Drink_0010 (Weak) -> DA_Drink_0030 Rate=30 and DA_Drink_0010 -> DA_Drink_0040 Rate=100; both SpecificDrink source and bRequireTargetUnlocked=true.",
        ["analysis/gameplay/extracted/data/main_game_rule.json", "docs/gameplay/scoring.md#L162"],
    ),
    ("BCS_MainGameRuleDataAsset", "DrinkDeckPatterns"): (
        "confirmed",
        "Array<BCS_DrinkDeckPattern> with 4 weighted patterns: (1S,2W,w45), (2S,1W,w45), (0S,3W,w5), (3S,0W,w5).",
        ["analysis/gameplay/extracted/data/main_game_rule.json", "docs/gameplay/scoring.md#L160"],
    ),
    ("BCS_MainGameRuleDataAsset", "FamSkillItemDataAssets"): (
        "confirmed",
        "18 fam-skill refs serialized (DA_FamSkillItem_0001..0009, 0011..0019); DA_FamSkillItem_0010 is intentionally absent (disabled rule, p08 G3).",
        ["analysis/gameplay/extracted/data/main_game_rule.json", "analysis/gameplay/skill_items.json", "analysis/gameplay/dataasset_native_anchors.json (p08)"],
    ),
    ("BCS_MainGameRuleDataAsset", "CheckSkillItem"): (
        "confirmed",
        "Soft-object ref serialized as DA_SkillItemV2_0001 (Check).",
        ["analysis/gameplay/extracted/data/main_game_rule.json", "analysis/gameplay/skill_items.json"],
    ),
    ("BCS_MainGameRuleDataAsset", "MaxSearchAvailableCount"): (
        "confirmed",
        "Serialized int 4; docs hypothesis: governs search-round choices/items alongside SearchAvailableCountDenominator; exact consumption not in exported scripts.",
        ["analysis/gameplay/extracted/data/main_game_rule.json", "docs/gameplay/search_mode.md#L270"],
    ),
    ("BCS_MainGameRuleDataAsset", "SearchAvailableCountDenominator"): (
        "partial",
        "Serialized int 5; likely denominator paired with MaxSearchAvailableCount; exact consumption not recovered.",
        ["analysis/gameplay/extracted/data/main_game_rule.json", "docs/gameplay/search_mode.md#L270"],
    ),
    ("BCS_MainGameRuleDataAsset", "EscapeSpecialSouls"): (
        "partial",
        "Serialized [DA_Soul_Unique_Ice01, Ice02, Ice03]; docs hypothesis: lose-escape reward chain; exact consumption not recovered.",
        ["analysis/gameplay/extracted/data/main_game_rule.json", "docs/gameplay/search_mode.md#L270"],
    ),
    ("BCS_MainGameRuleDataAsset", "SelfDestructTrick"): (
        "partial",
        "Serialized ref DA_SkillItemV2_0003 (Cool Off); name indicates a limited-use Search trick; consumption not recovered.",
        ["analysis/gameplay/extracted/data/main_game_rule.json", "docs/gameplay/search_mode.md#L268"],
    ),
    ("BCS_MainGameRuleDataAsset", "SelfDestructUseCount"): (
        "partial",
        "Serialized int 3; likely paired use count for SelfDestructTrick; consumption not recovered.",
        ["analysis/gameplay/extracted/data/main_game_rule.json", "docs/gameplay/search_mode.md#L268"],
    ),
    # -------------------------------------------------------------- key items
    ("BCS_KeyItemDataAsset", "bIsEnabled"): (
        "unknown",
        "Declared bool; omitted in all 3 key-item assets; candidate default true (unverified).",
        ["analysis/gameplay/extracted/data/key_items.json"],
    ),
    ("BCS_KeyItemDataAsset", "KeyItemID"): (
        "confirmed",
        "FName key identifier; observed KEY_SILVER, KEY_GOLD, KEY_GODDESS_FRAGMENT; used by Chobi HasKey/EverAcquiredKey conditions (docs search_mode + p41 overrides).",
        ["analysis/gameplay/extracted/data/key_items.json", "docs/gameplay/search_mode.md#L189-L202"],
    ),
    ("BCS_KeyItemDataAsset", "KeyItemName"): (
        "confirmed",
        "Localized FText name (DA_LocalizeTextData_Item keys SYS_00KEY_01_00..03_00); all 3 resolve.",
        ["analysis/gameplay/extracted/data/key_items.json", "docs/gameplay/search_mode.md#L191-L195"],
    ),
    ("BCS_KeyItemDataAsset", "Description"): (
        "confirmed",
        "Localized FText description (DA_LocalizeTextData_Item keys SYS_00KEY_01_01..03_01); all 3 resolve.",
        ["analysis/gameplay/extracted/data/key_items.json", "docs/gameplay/search_mode.md#L191-L195"],
    ),
    ("BCS_KeyItemDataAsset", "Icon"): (
        "partial",
        "Soft-object icon ref serialized on 2/3 key items (Silver/Gold); absent on GoddessFragment (docs notes 'no Icon property').",
        ["analysis/gameplay/extracted/data/key_items.json", "docs/gameplay/search_mode.md#L193-L195"],
    ),
    ("BCS_KeyItemDataAsset", "DisplaySpotID"): (
        "partial",
        "Enum EBCS_SearchModeInteractPointID serialized as KeyItemSpot00/01/SpecialPoint00; relates key items to search interact points; exact consumer not traced in p58.",
        ["analysis/gameplay/extracted/data/key_items.json", "docs/gameplay/search_mode.md#L191-L195"],
    ),
    ("BCS_KeyItemDataAsset", "UnlockDrinksOnFirstGrant"): (
        "partial",
        "Drink ref array serialized only on GoddessFragment as [DA_Drink_0120]; docs states it unlocks drinks on first grant, consumer not disassembled in p58.",
        ["analysis/gameplay/extracted/data/key_items.json", "docs/gameplay/search_mode.md#L195"],
    ),
    ("BCS_KeyItemDataAsset", "GrantOnFamDefeatedBy"): (
        "partial",
        "Soft skill-item ref serialized only on GoddessFragment as DA_SkillItemV2_0009 (Pukey Kiss); docs states grant hook on Fam defeated by that skill, consumer not disassembled in p58.",
        ["analysis/gameplay/extracted/data/key_items.json", "docs/gameplay/search_mode.md#L195"],
    ),
    # ---------------------------------------------------------- deck templates
    ("BCS_DrinkDeckTemplateDataAsset", "Rate"): (
        "partial",
        "Integer deck-template rate serialized as 60 (template00) and 40 (template01); omitted in templates 02 and 03 (CDO default unrecovered). Consumption in deck generation not traced in p58.",
        ["analysis/gameplay/extracted/data/deck_templates.json", "docs/gameplay/scoring.md#L161"],
    ),
    ("BCS_DrinkDeckTemplateDataAsset", "StrongDrinkCount"): (
        "partial",
        "Strong-drink count serialized on all 4 templates (3,4,5,6); deck composition input; consumer not traced in p58.",
        ["analysis/gameplay/extracted/data/deck_templates.json", "docs/gameplay/scoring.md#L161"],
    ),
    ("BCS_DrinkDeckTemplateDataAsset", "WeakDrinkCount"): (
        "partial",
        "Weak-drink count serialized 3/2/1 on templates 00..02; omitted on template03 (docs renders 03 as 6S/0W, implying CDO default 0, not disassembled here).",
        ["analysis/gameplay/extracted/data/deck_templates.json", "docs/gameplay/scoring.md#L161"],
    ),
    # -------------------------------------------------------- fam skill deck etc
    ("BCS_SkillItemDeckDataAsset", "DeckItems"): (
        "partial",
        "Array<BCS_FamSkillItemDeckItem> with 20 entries, each {SkillItemDataAsset: null, NeedRoundCount: 0} in the extracted asset; likely runtime deck state, not authored selection.",
        ["analysis/gameplay/extracted/data/fam_skill_deck.json"],
    ),
    ("BCS_FamTrickCutInDataAsset", "Flipbooks"): (
        "partial",
        "Map<EBCS_FamTrickCutIn, soft flipbook> with 9 entries; drives PlayFamTrickCutIn (p08 script order; handler 0x144cdbba0 provisional).",
        ["analysis/gameplay/extracted/data/fam_trick_cutin.json", "analysis/gameplay/dataasset_native_anchors.json (p08)"],
    ),
    ("BCS_FamTrickCutInDataAsset", "Height"): (
        "unknown",
        "Declared float; omitted in the single extracted cut-in asset; default and runtime use unrecovered.",
        ["analysis/gameplay/dataasset_schema.json"],
    ),
    # ---------------------------------------------------------- level table row
    ("BCS_PlayerLevelTableRow", "XPToThisLevel"): (
        "partial",
        "Normal-difficulty XP increment per level (20 rows, 0..125); docs table; native GetCumulativeXPTable (peer-reported exec 0x144d1eac0 / impl 0x144e0a7b0) prefix-sums row +0x8, using hard row +0xc when hard >= 0.",
        ["docs/gameplay/scoring.md#L53-L75", "analysis/gameplay/dataasset_native_anchors.json (p07/p72, provisional)"],
    ),
    ("BCS_PlayerLevelTableRow", "XPToThisLevelHard"): (
        "partial",
        "Hard-difficulty XP increment per level (20 rows, 0..191); prefix-summed via row +0xc when >=0 else normal +0x8 (GetCumulativeXPTable, p07/p72 provisional).",
        ["docs/gameplay/scoring.md#L53-L75", "analysis/gameplay/dataasset_native_anchors.json (p07/p72, provisional)"],
    ),
    ("BCS_PlayerLevelTableRow", "AlcoholMax"): (
        "partial",
        "Per-level alcohol maximum (15..34); docs scoring table lists values; runtime consumption in player progress not traced in p58.",
        ["docs/gameplay/scoring.md#L53-L75"],
    ),
    ("BCS_PlayerLevelTableRow", "TrickCount"): (
        "partial",
        "Per-level trick count (0..2); docs scoring table lists values; runtime consumption not traced in p58.",
        ["docs/gameplay/scoring.md#L53-L75"],
    ),
    ("BCS_PlayerLevelTableRow", "HandLimit"): (
        "partial",
        "Per-level hand limit (2..7); docs scoring table lists values; runtime consumption not traced in p58.",
        ["docs/gameplay/scoring.md#L53-L75"],
    ),
    ("BCS_PlayerLevelTableRow", "LP"): (
        "partial",
        "Per-level LP value (0..3); docs scoring table lists values; native GetLP consumer tracked under p07/p72.",
        ["docs/gameplay/scoring.md#L53-L75"],
    ),
    ("BCS_PlayerLevelTableRow", "SoulCapacity"): (
        "partial",
        "Per-level soul capacity (docs header SoulCap, values 3..7); runtime consumption not traced in p58.",
        ["docs/gameplay/scoring.md#L53-L75"],
    ),
    ("BCS_PlayerLevelTableRow", "SoulVariety"): (
        "partial",
        "Per-level soul variety (docs header SoulVar, values 7/10/13); runtime consumption not traced in p58.",
        ["docs/gameplay/scoring.md#L53-L75"],
    ),
    # ---------------------------------------------- a few search/soul extras
    ("BCS_InteractPointDataAsset", "bIsEnabled"): (
        "partial",
        "Bool serialized false on 3/14 interact points; docs states it defaults to true when omitted in the export (not disassembled by p58).",
        ["analysis/gameplay/extracted/data/interact_points.json", "docs/gameplay/search_mode.md#L128"],
    ),
    ("BCS_InteractPointDataAsset", "SpotID"): (
        "partial",
        "Enum EBCS_SearchModeInteractPointID; unique spot identifier across all 14 interact points; runtime binding via spot enum not traced in p58.",
        ["analysis/gameplay/extracted/data/interact_points.json", "docs/gameplay/search_mode.md#L126-L145"],
    ),
    ("BCS_InteractPointDataAsset", "Script"): (
        "partial",
        "EventScript soft-object ref serialized on all 14 interact points; target scripts resolve in the extracted event-script catalog (search category).",
        ["analysis/gameplay/extracted/data/interact_points.json", "analysis/gameplay/extracted/event_scripts/search.json"],
    ),
    ("BCS_TipsDataAsset", "Entries"): (
        "partial",
        "Array<BCS_TipsEntry> serialized in DA_Tips; entries carry ID/TextKey/TextTable/Body/ListText fields; docs tips list describes usage.",
        ["analysis/gameplay/extracted/data/tips.json", "docs/gameplay/search_mode.md#L341-L352"],
    ),
}

# Game-level assets: values and per-level roles confirmed by scoring.md #L164-L176 and
# search_mode.md #L272-L282 (docs label the table [CONFIRMED] / [V]).
SEM.update({
    ("BCS_GameLevelDataAsset", "LevelIndex"): (
        "confirmed",
        "Per-level index; serialized 2..5 on DA_GameLevel_02..05 and omitted on DA_GameLevel_01 (docs treats L1 as index 1 by array order/naming; CDO default unrecovered).",
        ["analysis/gameplay/extracted/data/game_levels.json", "docs/gameplay/scoring.md#L164-L176", "docs/gameplay/search_mode.md#L274-L282"],
    ),
    ("BCS_GameLevelDataAsset", "Rounds"): (
        "confirmed",
        "Array<BCS_GameLevelRoundData>: 3 rounds on L1-L4 and 99 on L5; docs records exact InternalLevel/FamTableLevel/FamAlcoholMax/Override values per level.",
        ["analysis/gameplay/extracted/data/game_levels.json", "docs/gameplay/scoring.md#L164-L175", "docs/gameplay/search_mode.md#L274-L280"],
    ),
    ("BCS_GameLevelDataAsset", "RerollCostBase"): (
        "confirmed",
        "Per-level base reroll cost; serialized 20/30/40/50 on DA_GameLevel_02..05 and omitted on DA_GameLevel_01 (CDO default unrecovered).",
        ["analysis/gameplay/extracted/data/game_levels.json", "docs/gameplay/scoring.md#L166-L172", "docs/gameplay/search_mode.md#L274-L280"],
    ),
    ("BCS_GameLevelDataAsset", "KeyItemsLostOnLevelStart"): (
        "confirmed",
        "Serialized only on DA_GameLevel_03 as [DA_KeyItem_Silver, DA_KeyItem_Gold]; docs states L3 temporarily removes these keys (search_mode.md#L278, L282).",
        ["analysis/gameplay/extracted/data/game_levels.json", "docs/gameplay/search_mode.md#L278-L282"],
    ),
    ("BCS_GameLevelDataAsset", "KeyItemsReturnedOnWin"): (
        "confirmed",
        "Serialized only on DA_GameLevel_03 as [{LevelWinCount:3, KeyItems:[Silver, Gold]}]; docs states L3 restores the keys after three level wins (search_mode.md#L278, L282).",
        ["analysis/gameplay/extracted/data/game_levels.json", "docs/gameplay/search_mode.md#L278-L282"],
    ),
    ("BCS_GameLevelDataAsset", "AdvanceCondition"): (
        "confirmed",
        "BCS_GameLevelAdvanceCondition serialized on all 5 levels; docs lists per-level bEnabled, bRequireScriptApproval, RequiredKeyItems and RequiredLevelWinCount values.",
        ["analysis/gameplay/extracted/data/game_levels.json", "docs/gameplay/scoring.md#L166-L172", "docs/gameplay/search_mode.md#L274-L280"],
    ),
    ("BCS_GameLevelDataAsset", "BattleBGMByAlcohol"): (
        "confirmed",
        "Array<BCS_AlcoholBGMEntry> (3 entries on each of the 5 levels); docs lists exact alcohol thresholds and BGM tracks per level.",
        ["analysis/gameplay/extracted/data/game_levels.json", "docs/gameplay/scoring.md#L166-L172", "docs/gameplay/search_mode.md#L274-L280"],
    ),
    ("BCS_GameLevelDataAsset", "SearchBGM"): (
        "confirmed",
        "Per-level search BGM soft ref (bgm070/bgm080/bgm090/bgm100/bgm140 on L1..L5).",
        ["analysis/gameplay/extracted/data/game_levels.json", "docs/gameplay/scoring.md#L166-L172", "docs/gameplay/search_mode.md#L274-L280"],
    ),
    ("BCS_GameLevelDataAsset", "SearchFamTexture"): (
        "confirmed",
        "Serialized only on DA_GameLevel_04 as T_FAM_STAND2_I_TYPEA; docs search_mode.md#L279.",
        ["analysis/gameplay/extracted/data/game_levels.json", "docs/gameplay/search_mode.md#L279"],
    ),
    ("BCS_GameLevelDataAsset", "LevelLook"): (
        "confirmed",
        "Soft ref to DA_LevelLook_L2/L3/L4 on DA_GameLevel_02..04; omitted on L1 and L5 (CDO default unrecovered).",
        ["analysis/gameplay/extracted/data/game_levels.json", "docs/gameplay/scoring.md#L174", "docs/gameplay/search_mode.md#L277-L279"],
    ),
    ("BCS_GameLevelDataAsset", "FamSkillItems"): (
        "confirmed",
        "Array<BCS_WeightedFamSkillItem> serialized on all 5 levels (5/7/11/14/14 entries); docs records per-level fam skill item lists.",
        ["analysis/gameplay/extracted/data/game_levels.json", "docs/gameplay/scoring.md#L166-L172", "docs/gameplay/search_mode.md#L274-L280"],
    ),
    ("BCS_GameLevelDataAsset", "FamSkillComboBaseChance"): (
        "confirmed",
        "Base combo chance serialized on DA_GameLevel_02..04 (0.4/0.7/1.0); omitted on L1 and L5 (CDO default unrecovered).",
        ["analysis/gameplay/extracted/data/game_levels.json", "docs/gameplay/scoring.md#L168-L172", "docs/gameplay/search_mode.md#L276-L280"],
    ),
    ("BCS_GameLevelDataAsset", "FamSkillCombos"): (
        "confirmed",
        "Array<BCS_WeightedFamSkillCombo> serialized on DA_GameLevel_02..04 (6/9/15 entries); omitted on L1 and L5 (CDO default unrecovered).",
        ["analysis/gameplay/extracted/data/game_levels.json", "docs/gameplay/scoring.md#L168-L172", "docs/gameplay/search_mode.md#L276-L280"],
    ),
    ("BCS_KeyItemDataAsset", "Icon"): (
        "confirmed",
        "Soft icon ref serialized on Silver/Gold (Skillcard_SilverKey_KARI, Skillcard_GoldKey_KARI); absent on GoddessFragment per docs search_mode.md#L193-L195.",
        ["analysis/gameplay/extracted/data/key_items.json", "docs/gameplay/search_mode.md#L193-L195"],
    ),
    ("BCS_KeyItemDataAsset", "DisplaySpotID"): (
        "confirmed",
        "Enum EBCS_SearchModeInteractPointID: Silver=KeyItemSpot00, Gold=KeyItemSpot01, GoddessFragment=SpecialPoint00 (docs search_mode.md#L191-L195).",
        ["analysis/gameplay/extracted/data/key_items.json", "docs/gameplay/search_mode.md#L191-L195"],
    ),
    ("BCS_KeyItemDataAsset", "UnlockDrinksOnFirstGrant"): (
        "confirmed",
        "Serialized only on GoddessFragment as [DA_Drink_0120]; docs search_mode.md#L195 records the value. Runtime unlock-hook consumer is not disassembled in p58.",
        ["analysis/gameplay/extracted/data/key_items.json", "docs/gameplay/search_mode.md#L195"],
    ),
    ("BCS_KeyItemDataAsset", "GrantOnFamDefeatedBy"): (
        "confirmed",
        "Serialized only on GoddessFragment as DA_SkillItemV2_0009 (Pukey Kiss); docs search_mode.md#L195 records the value. Runtime grant hook is not disassembled in p58.",
        ["analysis/gameplay/extracted/data/key_items.json", "docs/gameplay/search_mode.md#L195"],
    ),
})

# Explicit next-probe overrides for high-value unknowns (others get auto-generated probes).
PROBES = {
    ("BCS_MainGameRuleDataAsset", "InitialCoins"): "Recover CDO default via BCS_MainGameRuleDataAsset __DefaultConstructor/CDO dump (registration func in analysis/gameplay/classes.json) and xref readers in BCS_PlayerProgressSubsystem / BCS_MainGameSubsystem tables (p39/p07); do not assume 0.",
    ("BCS_MainGameRuleDataAsset", "ChallengeInitialCoins"): "Recover CDO default from __DefaultConstructor/CDO dump and trace challenge-mode reader in BCS_PlayerProgressSubsystem (p07).",
    ("BCS_MainGameRuleDataAsset", "MaxCoins"): "Recover CDO default from __DefaultConstructor/CDO dump; xref the coin clamp reader in BCS_PlayerProgressSubsystem.AddCoin (p07/p72).",
    ("BCS_MainGameRuleDataAsset", "HandDiscardCoinPerCard"): "Recover CDO default from __DefaultConstructor/CDO dump; xref discard/hand-cost reader in native game-state table 0x147919310 (p39).",
    ("BCS_MainGameRuleDataAsset", "OverkillAlcoholMargin"): "Recover CDO default from __DefaultConstructor/CDO dump; xref overkill check (BCS_ChobiCondition_FamOverkill / GA_MainGameState) and rule getter.",
    ("BCS_MainGameRuleDataAsset", "OverkillCoinPerAlcohol"): "Recover CDO default from __DefaultConstructor/CDO dump; xref CalcVictoryCoinReward/overkill bonus reader in BCS_MainGameSubsystem table 0x147915790.",
    ("BCS_MainGameRuleDataAsset", "MaxAlcoholMax"): "Recover CDO default from __DefaultConstructor/CDO dump; xref alcohol-max cap reader in BCS_DrinkerStatusComponent / MainGameState.",
    ("BCS_MainGameRuleDataAsset", "InitialCurrentSkillItemCount"): "Recover CDO default from __DefaultConstructor/CDO dump; xref initial hand/deck setup in BCS_MainGameSubsystem (p39).",
    ("BCS_MainGameRuleDataAsset", "FinalLevelClearedScript"): "Recover CDO default from __DefaultConstructor/CDO dump and identify target EventScript soft-object ref (likely a soft object property; check schema type) used at final level clear.",
    ("BCS_MainGameRuleDataAsset", "MaxPlayerLevelOverride"): "Recover CDO default from __DefaultConstructor/CDO dump. Peer p72 reports GetMaxPlayerLevel helper 0x144e0b670 caps base 20 by [MainGameRule+0x180] if >=1; map offset 0x180 to this property.",
    ("BCS_MainGameRuleDataAsset", "SpecialDrinkRatePerKind"): "Recover CDO default from __DefaultConstructor/CDO dump; xref special-drink draw logic in BCS_MainGameSubsystem.SelectRandomFamSkillItem / deck init and GA_MainGameState_PlayDrinkToBoard.",
    ("BCS_MainGameRuleDataAsset", "WeakSpecialDrinkWeight"): "Recover CDO default from __DefaultConstructor/CDO dump; xref weighted special-drink draw reader.",
    ("BCS_MainGameRuleDataAsset", "StrongSpecialDrinkWeight"): "Recover CDO default from __DefaultConstructor/CDO dump; xref weighted special-drink draw reader.",
    ("BCS_MainGameRuleDataAsset", "BaseDrinkMinRate"): "Recover CDO default from __DefaultConstructor/CDO dump; xref base drink minimum draw rate reader.",
    ("BCS_MainGameRuleDataAsset", "AlcoholUpdateEffectDuration"): "Recover CDO default from __DefaultConstructor/CDO dump; native getter GetAlcoholUpdateEffectDuration(CountUpLength) is called by WB_MainGame_Board_Score (docs/gameplay/scoring.md#L135) - disassemble that getter (p39/p72) and map its rule offset.",
    ("BCS_MainGameRuleDataAsset", "FamRuleGaugeMax"): "Recover CDO default from __DefaultConstructor/CDO dump; xref AddFamRuleGauge (0x144d1b7f0, p39) gauge clamp.",
    ("BCS_MainGameRuleDataAsset", "AlcoholUpdateEffectChangeAmountRange"): "Recover CDO default from __DefaultConstructor/CDO dump; xref AlcoholUpdateEffectDuration getter / board-score count-up code.",
    ("BCS_MainGameRuleDataAsset", "RabbitAppearChance"): "Recover CDO default from __DefaultConstructor/CDO dump; xref rabbit appearance roll in SearchModeSubsystem (p41/p43).",
    ("BCS_MainGameRuleDataAsset", "RabbitRules"): "Recover CDO default from __DefaultConstructor/CDO dump; BCS_RabbitRule array mapping and runtime selection logic traced with p41/p43.",
    ("BCS_MainGameRuleDataAsset", "CoinRabbitSpots"): "Recover CDO default from __DefaultConstructor/CDO dump; xref CoinRabbit placement logic (p41/p43).",
    ("BCS_MainGameRuleDataAsset", "CoinRabbitChance"): "Recover CDO default from __DefaultConstructor/CDO dump; xref CoinRabbit spawn chance roll (p41/p43).",
    ("BCS_MainGameRuleDataAsset", "ChallengeUnlockEndingID"): "Recover CDO default from __DefaultConstructor/CDO dump; xref ending unlock check in BCS_PlayerProgressSubsystem / ending scripts.",
    ("BCS_MainGameRuleDataAsset", "TripDeathChance"): "Recover CDO default from __DefaultConstructor/CDO dump; xref trip/death roll in BCS_MainGameSubsystem / GA_MainGameState.",
    ("BCS_MainGameRuleDataAsset", "TripDeathChanceAfterAchieved"): "Recover CDO default from __DefaultConstructor/CDO dump; xref trip/death roll after achievement in GA_MainGameState.",
    ("BCS_MainGameRuleDataAsset", "TripDeathEndingID"): "Recover CDO default from __DefaultConstructor/CDO dump; xref ending ID reader in trip-death flow.",
    ("BCS_MainGameRuleDataAsset", "FamRoomRetreatTrick"): "Recover CDO default from __DefaultConstructor/CDO dump; identify soft skill-item ref and reader in FamRoom retreat flow (p41/p43).",
    ("BCS_MainGameRuleDataAsset", "FamRoomRetreatMinGameLevel"): "Recover CDO default from __DefaultConstructor/CDO dump; xref FamRoom retreat condition reader (p41/p43).",
    ("BCS_MainGameRuleDataAsset", "OneNightEndingCount"): "Recover CDO default from __DefaultConstructor/CDO dump; xref ending-count logic in BCS_PlayerProgressSubsystem / ending scripts.",
    ("BCS_DrinkDataAsset", "bIsEnabled"): "Dump CDO / disassemble callback 0x144cefce0 (registration 0x144cecea0) and map [rbx+0x30]=1 to property offset via UE reflection layout (usmap has no offsets); confirm whether this property defaults true.",
    ("BCS_DrinkDataAsset", "FinalAlcohol"): "Disassemble BCS_DrinkDataAsset getters and WB_MainGame_DrinkResult native calls to find where FinalAlcohol is computed/stored (constructor callback 0x144cefce0 initialises fields; offset map pending).",
    ("BCS_DrinkDataAsset", "ResultAlcohol"): "Disassemble BCS_DrinkDataAsset getters and WB_MainGame_DrinkResult native calls to locate ResultAlcohol writes/reads.",
    ("BCS_DrinkDataAsset", "Description"): "Recover CDO default via __DefaultConstructor/CDO dump; xref FText reader in drink UI widgets.",
    ("BCS_DrinkDataAsset", "Effects"): "Inspect constructor callback 0x144cefce0 initialisation and xref PlayEffects (0x144cf9910, p39) to determine element class and runtime use.",
    ("BCS_DrinkDataAsset", "ID"): "Recover CDO default via __DefaultConstructor/CDO dump; xref FName ID reader to distinguish from integer DrinkID.",
    ("BCS_DrinkDataAsset", "AppliedBlessingCount"): "Recover CDO default via __DefaultConstructor/CDO dump; xref GetBlessingMultiplier (0x144cf78f0, p39) for reader/writer.",
    ("BCS_DrinkDataAsset", "DefaultAlcohol"): "Recover CDO default via __DefaultConstructor/CDO dump; xref reader in BCS_DrinkerStatusComponent.Drink (0x144cf70e0, p39).",
    ("BCS_SkillItemDataAsset", "bRequiredAlcoholIsPercentage"): "Dump CDO / disassemble BCS_SkillItemDataAsset __DefaultConstructor and xref reader in rank/requirement check helper (GetEffectiveTrickRequiredAlcohol 0x144d1f650, p39).",
    ("BCS_SkillItemDataAsset", "MovieBackFlipbook"): "Recover CDO default via __DefaultConstructor/CDO dump; xref PaperFlipbook reader in skill movie/UI widgets.",
    ("BCS_SkillItemDataAsset", "Source"): "Recover CDO default via __DefaultConstructor/CDO dump; xref UObject* Source reader in skill item grant/upgrade code.",
    ("BCS_SkillItemDataAsset", "bIsSealed"): "Dump CDO default; verify whether runtime seal state (BCS_FamSkillAbility_SealRandomTricks) reads/writes this property or a component field.",
    ("BCS_SkillItemDataAsset", "bIsFaceDown"): "Dump CDO default; xref face-down UI/card state reader (likely runtime display state, not authored).",
    ("BCS_FamTrickCutInDataAsset", "Height"): "Recover CDO default via __DefaultConstructor/CDO dump and xref reader in cut-in widget/PlayFamTrickCutIn handler (0x144cdbba0, p08 provisional).",
    ("BCS_DrinkDeckTemplateDataAsset", "Rate"): "Recover CDO default from BCS_DrinkDeckTemplateDataAsset __DefaultConstructor/CDO dump; xref reader in BCS_MainGameSubsystem.InitDrinkDeckTemplates (0x144d23480, p39 provisional).",
    ("BCS_DrinkDeckTemplateDataAsset", "WeakDrinkCount"): "Recover CDO default (expected 0 for DA_DeckTemplate03 per docs) from __DefaultConstructor/CDO dump; xref reader in InitDrinkDeckTemplates (0x144d23480).",
}

# Explicit default notes for properties frequently omitted (no values confirmed here).
DEFAULT_NOTES = {
    ("BCS_InteractPointDataAsset", "bIsEnabled"): "docs/gameplay/search_mode.md#L128 states the property defaults to true when omitted in the export (documented; not disassembled by p58).",
    ("BCS_DrinkDeckTemplateDataAsset", "WeakDrinkCount"): "Omitted in DA_DeckTemplate03; docs/gameplay/scoring.md#L161 renders it as 0 (6S/0W), implying CDO default 0 (not disassembled by p58).",
    ("BCS_DrinkDeckTemplateDataAsset", "Rate"): "Omitted in DA_DeckTemplate02 and DA_DeckTemplate03; CDO default unrecovered.",
    ("BCS_DrinkDataAsset", "TP"): "Omitted in 1 of 12 drinks; CDO default unrecovered.",
    ("BCS_MainGameRuleDataAsset", "HardModifiers"): "Struct BCS_DifficultyModifiers serializes only 3 of 10 own fields; other 7 use CDO defaults (unrecovered).",
}
