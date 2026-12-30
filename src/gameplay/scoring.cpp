// Drunken Goddess Reflux PS4 port - clean-room scoring, difficulty and
// result-screen logic (task g02).
//
// Evidence provenance: reports/tasks/b14.md, docs/gameplay/scoring.md,
// analysis/gameplay/scoring.json and the e08 typed extracts. Every generated
// table in scoring_data.inc records the SHA-256 of its input files (run
// tools/gameplay/gen_scoring_data.py --check to detect drift).
//
// Policy:
//   * Confirmed values/control flow are implemented directly and emit events
//     carrying the rule id from evidence_table().
//   * Hypotheses (H1..H10) and native methods without bytecode are isolated
//     behind ScoringHooks and documented as U01..U20 in unresolved_mechanics().
//   * Reference behaviour is explicitly labelled and never presented as a
//     recovered native formula.

#include "gameplay/scoring.h"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace dg::gameplay::scoring {
namespace {

// ---------------------------------------------------------------------------
// Rule ids (shared by evidence_table(), events and unresolved_mechanics())
// ---------------------------------------------------------------------------

constexpr std::string_view kRuleDifficultyEnum = "g02.difficulty.enum";
constexpr std::string_view kRuleDifficultyCards = "g02.difficulty.cards";
constexpr std::string_view kRuleDifficultySelect = "g02.difficulty.select";
constexpr std::string_view kRuleDifficultyPreview = "g02.difficulty.preview";
constexpr std::string_view kRuleHardModifiersSerialized = "g02.hard.modifiers.serialized";
constexpr std::string_view kRuleHardModifiersUnserialized = "g02.hard.modifiers.unserialized";
constexpr std::string_view kRuleRuleUnserialized = "g02.rule.unserialized";
constexpr std::string_view kRuleSaveFields = "g02.save.fields";
constexpr std::string_view kRuleXpTable = "g02.xp.table";
constexpr std::string_view kRuleXpCumulative = "g02.xp.cumulative";
constexpr std::string_view kRuleXpMaxLevel = "g02.xp.max_level";
constexpr std::string_view kRuleXpBattle = "g02.xp.battle";
constexpr std::string_view kRuleGaugeInit = "g02.gauge.init";
constexpr std::string_view kRuleGaugeStart = "g02.gauge.start";
constexpr std::string_view kRuleGaugeTick = "g02.gauge.tick";
constexpr std::string_view kRuleGaugeFinish = "g02.gauge.finish";
constexpr std::string_view kRuleGaugeLevelUp = "g02.gauge.levelup";
constexpr std::string_view kRuleGaugeSkip = "g02.gauge.skip";
constexpr std::string_view kRuleGaugeDefaults = "g02.gauge.defaults";
constexpr std::string_view kRuleGrowthFlow = "g02.growth.flow";
constexpr std::string_view kRuleGrowthStatusUp = "g02.growth.status_up";
constexpr std::string_view kRuleGrowthStatusItem = "g02.growth.status_item";
constexpr std::string_view kRuleGrowthDisplayName = "g02.growth.display_name";
constexpr std::string_view kRuleGrowthChoice = "g02.growth.choice";
constexpr std::string_view kRuleGrowthRetryText = "g02.growth.retry_text";
constexpr std::string_view kRuleGrowthLayout = "g02.growth.layout";
constexpr std::string_view kRuleGrowthIsLevelUpOnly = "g02.growth.is_level_up_only";
constexpr std::string_view kRuleGrowthLevelParams = "g02.growth.level_params";
constexpr std::string_view kRuleGrowthLp = "g02.growth.lp";
constexpr std::string_view kRuleCoinStep = "g02.coin.step";
constexpr std::string_view kRuleCoinUpdate = "g02.coin.update";
constexpr std::string_view kRuleCoinTick = "g02.coin.tick";
constexpr std::string_view kRuleCoinEnd = "g02.coin.end";
constexpr std::string_view kRuleCoinVictoryReward = "g02.coin.victory_reward";
constexpr std::string_view kRuleCoinMultipliers = "g02.coin.multipliers";
constexpr std::string_view kRuleCoinBattleFlow = "g02.coin.battle_flow";
constexpr std::string_view kRuleDeckBase = "g02.deck.base";
constexpr std::string_view kRuleDeckSpecial = "g02.deck.special";
constexpr std::string_view kRuleDeckType = "g02.deck.type";
constexpr std::string_view kRuleDeckChallenge = "g02.deck.challenge";
constexpr std::string_view kRuleDeckAudio = "g02.deck.audio";
constexpr std::string_view kRuleNumberFormat = "g02.number_format";
constexpr std::string_view kRuleOverkill = "g02.overkill";
constexpr std::string_view kRuleOverkillWidget = "g02.overkill.widget";
constexpr std::string_view kRuleBoardScore = "g02.board.score";
constexpr std::string_view kRuleBoardPlayRate = "g02.board.playrate";
constexpr std::string_view kRuleProgressionInitialUnlocked = "g02.progression.initial_unlocked";
constexpr std::string_view kRuleProgressionKeyItems = "g02.progression.key_items";
constexpr std::string_view kRuleProgressionKeyGrant = "g02.progression.key_grant";
constexpr std::string_view kRuleProgressionAdvance = "g02.progression.level_advance";
constexpr std::string_view kRuleProgressionLost = "g02.progression.key_items_lost";
constexpr std::string_view kRuleProgressionReturned = "g02.progression.key_items_returned";
constexpr std::string_view kRuleProgressionGameLevels = "g02.progression.game_levels";
constexpr std::string_view kRuleTrickRankTable = "g02.trick.rank_table";
constexpr std::string_view kRuleTrickRankEval = "g02.trick.rank_eval";
constexpr std::string_view kRuleTrickRequiredText = "g02.trick.required_text";
constexpr std::string_view kRuleEndingTable = "g02.ending.table";
constexpr std::string_view kRuleEndingFollowUp = "g02.ending.follow_up";
constexpr std::string_view kRuleEndingAchieve = "g02.ending.achieve";
constexpr std::string_view kRuleAudioCues = "g02.audio.cues";

// ---------------------------------------------------------------------------
// Generated data include (types and helpers declared above / in scoring.h)
// ---------------------------------------------------------------------------

#include "scoring_data.inc"

const std::vector<SourceDigest>& generated_sources() {
  static const std::vector<SourceDigest> values = [] {
    std::vector<SourceDigest> out;
    populate_generated_sources(out);
    return out;
  }();
  return values;
}

const std::vector<LocalizedEntry>& generated_text() {
  static const std::vector<LocalizedEntry> values = [] {
    std::vector<LocalizedEntry> out;
    populate_generated_text(out);
    return out;
  }();
  return values;
}

const std::vector<HypothesisRef>& generated_hypotheses() {
  static const std::vector<HypothesisRef> values = [] {
    std::vector<HypothesisRef> out;
    populate_generated_hypotheses(out);
    return out;
  }();
  return values;
}

// ---------------------------------------------------------------------------
// Internal helpers
// ---------------------------------------------------------------------------

bool contains_str(const std::vector<std::string_view>& values, std::string_view needle) {
  return std::find(values.begin(), values.end(), needle) != values.end();
}

bool contains_int(const std::vector<int>& values, int needle) {
  return std::find(values.begin(), values.end(), needle) != values.end();
}

ScoringEvent event_for(EventType type, std::string_view rule_id, int a = 0, int b = 0,
                       int c = 0) {
  Confidence confidence = Confidence::Medium;
  if (const EvidenceRef* ref = find_evidence(rule_id); ref != nullptr) {
    confidence = ref->confidence;
  }
  return make_event(type, rule_id, a, b, c, confidence);
}

void append_events(std::vector<ScoringEvent>& target, const std::vector<ScoringEvent>& source) {
  target.insert(target.end(), source.begin(), source.end());
}

std::string_view reference_level_param_display_key(std::string_view parameter_name) {
  // Provisional label associations from the difficulty preview labels
  // (scoring.md section 2). GetLevelParams DisplayName is native (U04/H4), so
  // this mapping is reference-only and overridable via level_param_display_key.
  if (parameter_name == "AlcoholMax") {
    return "SYS_05BTN_MNU_020";
  }
  if (parameter_name == "LP") {
    return "SYS_05BTN_MNU_021";
  }
  if (parameter_name == "HandLimit") {
    return "SYS_05BTN_MNU_023";
  }
  return "";
}

std::string_view level_display_key(std::string_view parameter_name, const ScoringHooks& hooks) {
  if (hooks.level_param_display_key) {
    return hooks.level_param_display_key(parameter_name);
  }
  return reference_level_param_display_key(parameter_name);
}

std::vector<LevelStatRow> reference_level_stat_rows(const PlayerLevelRow& row,
                                                    const ScoringHooks& hooks) {
  int lp = row.lp;
  if (hooks.resolve_lp) {
    lp = hooks.resolve_lp(row, row.lp);
  }
  std::vector<LevelStatRow> rows;
  rows.reserve(6);
  auto add = [&](std::string_view name, int value) {
    LevelStatRow r;
    r.parameter_name = name;
    r.display_key = level_display_key(name, hooks);
    r.value = value;
    rows.push_back(r);
  };
  add("AlcoholMax", row.alcohol_max);
  add("TrickCount", row.trick_count);
  add("HandLimit", row.hand_limit);
  add("LP", lp);
  add("SoulCapacity", row.soul_capacity);
  add("SoulVariety", row.soul_variety);
  return rows;
}

std::uint64_t fnv1a_byte(std::uint64_t hash, std::uint8_t byte) {
  hash ^= static_cast<std::uint64_t>(byte);
  hash *= 1099511628211ULL;
  return hash;
}

void fnv1a_u32(std::uint64_t& hash, std::uint32_t value) {
  for (int i = 0; i < 4; ++i) {
    hash = fnv1a_byte(hash, static_cast<std::uint8_t>((value >> (i * 8)) & 0xffu));
  }
}

}  // namespace

// ---------------------------------------------------------------------------
// Enum names
// ---------------------------------------------------------------------------

const char* confidence_name(Confidence value) {
  switch (value) {
    case Confidence::Confirmed:
      return "Confirmed";
    case Confidence::High:
      return "High";
    case Confidence::Medium:
      return "Medium";
    case Confidence::Low:
      return "Low";
    case Confidence::Blocked:
      return "Blocked";
  }
  return "Unknown";
}

const char* difficulty_name(Difficulty value) {
  switch (value) {
    case Difficulty::Normal:
      return "Normal";
    case Difficulty::Hard:
      return "Hard";
  }
  return "Unknown";
}

const char* ending_layout_name(EndingLayout value) {
  switch (value) {
    case EndingLayout::Normal:
      return "Normal";
    case EndingLayout::Full:
      return "Full";
  }
  return "Unknown";
}

const char* growth_follow_up_name(GrowthFollowUp value) {
  switch (value) {
    case GrowthFollowUp::None:
      return "None";
    case GrowthFollowUp::ShowGrowthScreen:
      return "ShowGrowthScreen";
    case GrowthFollowUp::ShowGrowthScreenLeftOnly:
      return "ShowGrowthScreenLeftOnly";
  }
  return "Unknown";
}

const char* rank_mode_name(RankAlcoholMode value) {
  switch (value) {
    case RankAlcoholMode::Absolute:
      return "Absolute";
    case RankAlcoholMode::OffsetFromAlcoholMax:
      return "OffsetFromAlcoholMax";
  }
  return "Unknown";
}

const char* event_type_name(EventType value) {
  switch (value) {
    case EventType::Unknown:
      return "Unknown";
    case EventType::DifficultySelected:
      return "DifficultySelected";
    case EventType::DifficultyPreviewed:
      return "DifficultyPreviewed";
    case EventType::HardModifierQueried:
      return "HardModifierQueried";
    case EventType::GaugeInitialized:
      return "GaugeInitialized";
    case EventType::GaugeStarted:
      return "GaugeStarted";
    case EventType::GaugeTickIncremented:
      return "GaugeTickIncremented";
    case EventType::GaugeFinished:
      return "GaugeFinished";
    case EventType::GaugeLevelUp:
      return "GaugeLevelUp";
    case EventType::GaugeSkippedToEnd:
      return "GaugeSkippedToEnd";
    case EventType::BattleXpApplied:
      return "BattleXpApplied";
    case EventType::StatusUpAdded:
      return "StatusUpAdded";
    case EventType::StatusUpEqual:
      return "StatusUpEqual";
    case EventType::StatusUpChanged:
      return "StatusUpChanged";
    case EventType::CoinChangeStarted:
      return "CoinChangeStarted";
    case EventType::CoinTickAdvanced:
      return "CoinTickAdvanced";
    case EventType::CoinChangeFinished:
      return "CoinChangeFinished";
    case EventType::DeckBonusDisplayed:
      return "DeckBonusDisplayed";
    case EventType::BoardScoreStepped:
      return "BoardScoreStepped";
    case EventType::OverkillEvaluated:
      return "OverkillEvaluated";
    case EventType::VictoryCoinEvaluated:
      return "VictoryCoinEvaluated";
    case EventType::BattleCoinFlowPlanned:
      return "BattleCoinFlowPlanned";
    case EventType::EndingResolved:
      return "EndingResolved";
    case EventType::LevelAdvanceChecked:
      return "LevelAdvanceChecked";
    case EventType::LevelStartKeyItemsLost:
      return "LevelStartKeyItemsLost";
    case EventType::KeyItemsReturnedOnWin:
      return "KeyItemsReturnedOnWin";
    case EventType::TrickRankEvaluated:
      return "TrickRankEvaluated";
    case EventType::KeyItemDrinkUnlocked:
      return "KeyItemDrinkUnlocked";
    case EventType::ChoiceDialogBuilt:
      return "ChoiceDialogBuilt";
    case EventType::GrowthTransitionFinished:
      return "GrowthTransitionFinished";
  }
  return "Unknown";
}

// ---------------------------------------------------------------------------
// Evidence, hypotheses, unresolved mechanics and generated sources
// ---------------------------------------------------------------------------

const std::vector<EvidenceRef>& evidence_table() {
  static const std::vector<EvidenceRef> values = {
      {kRuleDifficultyEnum, "analysis/gameplay/scoring.json",
       "confirmed.difficulty.enum (EBCS_Difficulty::Normal=0, Hard=1)", Confidence::Confirmed,
       "Enum values transcribed from b14; valid_difficulty falls back to Normal for other raw ints (U06)."},
      {kRuleDifficultyCards, "analysis/gameplay/extracted/text/DA_LocalizeTextData_UI.json",
       "SYS_SELECT_DIFFICULTY, _01_TITLE/_TEXT, _02_TITLE/_TEXT", Confidence::Confirmed,
       "Two cards Card_Normal / Card_Hard and exact English strings (Headings/flavor text)."},
      {kRuleDifficultySelect, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_DifficultySelect.blueprint_behaviour (@10/@38/@83)", Confidence::Confirmed,
       "Execute graph calls GetSelectedDifficulty -> SetXPTableDifficulty -> Gauge.Init(Preview.EffectiveTotalXP, Preview.Level)."},
      {kRuleDifficultyPreview, "analysis/gameplay/scoring.json",
       "confirmed.difficulty.difficulty_ui + unresolved BCS_DifficultySelectDialog", Confidence::Medium,
       "Preview field names and labels are confirmed; population arithmetic is native (U06)."},
      {kRuleHardModifiersSerialized, "analysis/gameplay/extracted/data/main_game_rule.json",
       "assets[0].properties.HardModifiers", Confidence::Confirmed,
       "FamAlcoholMaxMultiplier=1.5; DA_FamSkillItem_0006 combo weight=2.0; 0006 ignores Fam alcohol condition."},
      {kRuleHardModifiersUnserialized, "analysis/gameplay/scoring.json",
       "confirmed.difficulty.hard_modifiers_declared_but_unserialized", Confidence::Blocked,
       "Seven declared fields have unknown CDO defaults, not assumed zero (U07)."},
      {kRuleRuleUnserialized, "analysis/gameplay/scoring.json",
       "confirmed.rule_data_asset.unserialized_unknown (30 properties)", Confidence::Blocked,
       "Includes InitialCoins, MaxCoins, OverkillAlcoholMargin, OverkillCoinPerAlcohol, MaxPlayerLevelOverride and AlcoholUpdateEffectDuration."},
      {kRuleSaveFields, "analysis/gameplay/scoring.json",
       "confirmed.savegame_and_progress.BCS_SaveGame_fields_confirmed", Confidence::Confirmed,
       "Scoring fields listed; save_schema.json omits Difficulty while b20_token_evidence.json has it (U17)."},
      {kRuleXpTable, "analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json",
       "rows 1..20 (BCS_PlayerLevelTableRow)", Confidence::Confirmed,
       "XPToThisLevel, XPToThisLevelHard, AlcoholMax, TrickCount, HandLimit, LP, SoulCapacity, SoulVariety."},
      {kRuleXpCumulative, "analysis/gameplay/scoring.json",
       "hypotheses H1 + blueprint_logic.WB_GameOver_Gauge (@1816/@2139)", Confidence::Low,
       "Prefix-sum of the XP column is a hypothesis; native GetCumulativeXPTable is untraced (U01)."},
      {kRuleXpMaxLevel, "analysis/gameplay/scoring.json",
       "hypotheses H2 + blueprint_logic.WB_GameOver_Gauge.notes", Confidence::Low,
       "1-based CurrentLevel 1..20 and GetMaxPlayerLevel()=20 are hypotheses; MaxPlayerLevelOverride un-serialized (U02)."},
      {kRuleXpBattle, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_GameOver.lifecycle (@710/@760) + H3", Confidence::Low,
       "AddBattleXP(GetRunAlcoholConsumed()) return semantics and Hard XPMultiplier are native (U03)."},
      {kRuleGaugeInit, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_GameOver_Gauge.pseudocode_reconstructed Init (@182)", Confidence::Confirmed,
       "Init writes CurrentLevel/CurrentXP then Update Next XP and Update Text."},
      {kRuleGaugeStart, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_GameOver_Gauge Start Update (@271/@294/@378)", Confidence::Confirmed,
       "Binds tick, 0.05 s timer, ExpGauge_Loop managed SE owned by ProgressBar."},
      {kRuleGaugeTick, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_GameOver_Gauge Tick increment (@463-@838)", Confidence::Confirmed,
       "InRange(CurrentLevel,0,len) && CurrentXP != GetTotalXP() -> CurrentXP+=1, UpdateText."},
      {kRuleGaugeFinish, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_GameOver_Gauge Tick finish path (@853-@1044)", Confidence::Confirmed,
       "Guarded OnFinishUpdate, clear timer, StopManagedSEOfOwner(ProgressBar), ExpGauge_Stop; runtime order U20."},
      {kRuleGaugeLevelUp, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_GameOver_Gauge Level-up (@1121-@1714)", Confidence::Confirmed,
       "CurrentXP == NeedTotalXP[CurrentLevel] && CurrentLevel in [0, max): level++, OnLevelUp, 0.5 s anim, LevelUp + LevelCountUp SE."},
      {kRuleGaugeSkip, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_GameOver_Gauge SkipToEnd (@4088/@3976/@3696/@3615/@3508)", Confidence::Confirmed,
       "Snap CurrentXP/CurrentLevel to targets, optional OnLevelUp + 0.5 s anim, LevelUp + LevelCountUp SE."},
      {kRuleGaugeDefaults, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_GameOver_Gauge.defaults", Confidence::Confirmed,
       "Text defaults 50/100/10/10 and TextBlock_55 SYS_05BTN_MNU_015 (LEVEL); reference state is runtime-computed."},
      {kRuleGrowthFlow, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_GameOver.lifecycle", Confidence::Confirmed,
       "Confirmed call order: Init, level param rows, AddBattleXP, StartUpdate, bind delegates, OnFinishUpdate -> choice UI."},
      {kRuleGrowthStatusUp, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_GameOver_StatusUp.logic (@290/@353/@391/@660/@698/@579)", Confidence::Confirmed,
       "New==Old -> Hidden arrow/new and no StatUp SE; unequal -> Visible and StatUp SE; FadeIn always."},
      {kRuleGrowthStatusItem, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_GameOver.add_status_up_item (@3323-@3896)", Confidence::Confirmed,
       "StatsUpWidgetMap dedupes by category text; existing widget Update(OldValue, NewValue), else create/add."},
      {kRuleGrowthDisplayName, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_GameOver.get_display_growth_name", Confidence::Confirmed,
       "AddPlayerLimit -> SYS_05BTN_MNU_020; AddInitialActiveTrickCount -> SYS_05BTN_MNU_022; else class display name."},
      {kRuleGrowthChoice, "analysis/gameplay/scoring_recovered.json",
       "p07 U16 WB_GameOver Construct: WB_Choise UseMoney=false", Confidence::Confirmed,
       "Left SYS_05BTN_END_000 Title Screen; right ResolveRetryButtonText(SYS_05BTN_TTL_000); UseMoney=false."},
      {kRuleGrowthRetryText, "analysis/gameplay/scoring_recovered.json",
       "p07 U16 BCS_GrowthScreenWidget.ResolveRetryButtonText", Confidence::Confirmed,
       "hide byte +0x340 -> empty; nonempty override +0x330 -> override; else default."},
      {kRuleGrowthLayout, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_GameOver Construct + On Retry/On Title/Fade-out", Confidence::Confirmed,
       "bChallengeChoiceOnly hides VerticalBox_67 + SkipButton; fade 0.5 s + Delay 0.6 s; retry/title maps."},
      {kRuleGrowthIsLevelUpOnly, "analysis/gameplay/scoring_recovered.json",
       "p07 U16 IsLevelUpOnly flag byte +0x328", Confidence::Confirmed,
       "Low byte != 0; SetLevelUpOnly preserves upper bits and writes low byte 0/1."},
      {kRuleGrowthLevelParams, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_GameOver.lifecycle OnLevelUp (@1836) + H4", Confidence::Low,
       "GetLevelParams/GetLevelUpParamDiff contents and DisplayName mapping are native (U04)."},
      {kRuleGrowthLp, "analysis/gameplay/scoring.json",
       "hypotheses H5 + DT_PlayerLevelStatus LP column", Confidence::Low,
       "Raw LP column 0/1/2/3 interpretation as lives vs delta is unresolved (U05)."},
      {kRuleCoinStep, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_Coin.key_offsets.Step_formula (@126-@335)", Confidence::Confirmed,
       "Step = max(1, (abs(Goal - Current) + 24) / 25) integer division."},
      {kRuleCoinUpdate, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_Coin.logic On Update Coin (@15)", Confidence::Confirmed,
       "IsLose=Current>Goal; visible builds change label, ShowChangeValue, GainCoins/LoseCoins; 0.02 s timer."},
      {kRuleCoinTick, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_Coin.logic Tick (@2448-@2864)", Confidence::Confirmed,
       "Clamp(Current-Step, Current+Step, Goal) movement, Update anim, clear timer + optional End at Goal."},
      {kRuleCoinEnd, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_Coin.logic End (@2164/@2271/@2431)", Confidence::Confirmed,
       "End replays In PingPong playback speed 2.0; Out_INST exists unreferenced; semantic intent U12."},
      {kRuleCoinVictoryReward, "analysis/gameplay/scoring.json",
       "unresolved.native_methods_without_bytecode BCS_MainGameSubsystem.CalcVictoryCoinReward + H7", Confidence::Blocked,
       "Native reward formula and per-level VictoryCoinMultiplier un-serialized (U08/U11)."},
      {kRuleCoinMultipliers, "analysis/gameplay/extracted/text/DA_LocalizeTextData_FamRule.json",
       "SYS_01RUL_01_01/_02_01 + SOULS_COMMON_MISER01_TEXT + BCS_MainGameSubsystem fields", Confidence::Medium,
       "Design text hints: Fam rule doubles/triples coins, Miser soul doubles next-round coins; native AddCoin untraced (U08)."},
      {kRuleCoinBattleFlow, "analysis/gameplay/scoring.json",
       "event_scripts.relevant_command_instances (67 command instances)", Confidence::Confirmed,
       "CS_Search_Rabbit AddCoin(50); CS_Battle_Win/_Draw have AddCoinBattleWin_C graph unresolved (U14)."},
      {kRuleDeckBase, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_MainGame_DrinkDeckBonus.pseudocode @400-@836", Confidence::Confirmed,
       "TextBlock_Basic = 'Base Score : {OutSumAlcohol}'."},
      {kRuleDeckSpecial, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_MainGame_DrinkDeckBonus.pseudocode @881-@1621", Confidence::Confirmed,
       "TextBlock_Special = 'House Special : {OutSpecialDrinkCount * 5}'."},
      {kRuleDeckType, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_MainGame_DrinkDeckBonus.pseudocode @1812-@2737", Confidence::Confirmed,
       "Type Bonus text: 0->'0', 1->'0', 2->'x 1.5', 3->'x 2'."},
      {kRuleDeckChallenge, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_MainGame_DrinkDeckBonus @60 + H8", Confidence::Blocked,
       "OutBonusResult is computed by native CalcDrinkDeckBonus; formula unknown (U09)."},
      {kRuleDeckAudio, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_MainGame_DrinkDeckBonus @2871-@3036 + audio/cues.json", Confidence::Confirmed,
       "OutSameAlcoholCount==3 -> ChallengeBonus SE; FadeIn + OpenInfoPanel managed SE."},
      {kRuleNumberFormat, "analysis/gameplay/scoring.json",
       "WB_MainGame_DrinkDeckBonus @2787-@2825 + WB_Coin On Update Coin @406-@889", Confidence::Low,
       "MakeSignedNumberText and zero/negative change-label formatting are native (U18)."},
      {kRuleOverkill, "analysis/gameplay/extracted/text/DA_LocalizeTextData_FamRule.json",
       "SYS_01RUL_14_01 + scoring.json H9", Confidence::Low,
       "Text says exceeding Max Intoxication by +10; strictness and BCS_ChobiCondition_FamOverkill internals unresolved (U10)."},
      {kRuleOverkillWidget, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_OverkillBonus", Confidence::Blocked,
       "No functions/widget tree probed; native slide/fade/text unresolved (U10)."},
      {kRuleBoardScore, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_MainGame_Board_Score CountUp (@1766)", Confidence::Confirmed,
       "+/-1 per count, SoundCue Index=CountUpCount, SC_MainGame_Board_Count_Up/_Down, ShakeBoard."},
      {kRuleBoardPlayRate, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_MainGame_Board_Score.notes (@1166-@1560)", Confidence::Blocked,
       "PlayRate algebra from Change end time, length and un-serialized AlcoholUpdateEffectDuration unresolved (U13)."},
      {kRuleProgressionInitialUnlocked, "analysis/gameplay/extracted/data/main_game_rule.json",
       "assets[0].properties.InitialUnlockedDrinks", Confidence::Confirmed,
       "DA_Drink_0010 (10) and DA_Drink_0020 (20)."},
      {kRuleProgressionKeyItems, "analysis/gameplay/extracted/data/key_items.json",
       "assets DA_KeyItem_GoddessFragment/Gold/Silver", Confidence::Confirmed,
       "KEY_GODDESS_FRAGMENT unlocks DA_Drink_0120 on first grant; Gold/Silver no unlock."},
      {kRuleProgressionKeyGrant, "analysis/gameplay/extracted/data/key_items.json",
       "DA_KeyItem_GoddessFragment.properties.GrantOnFamDefeatedBy", Confidence::High,
       "Field references DA_SkillItemV2_0009; field-name reading, runtime grant not traced."},
      {kRuleProgressionAdvance, "analysis/gameplay/extracted/data/game_levels.json",
       "assets[].properties.AdvanceCondition", Confidence::Low,
       "Key items, script approval flag and RequiredLevelWinCount values confirmed; conjunction semantics reference (U15)."},
      {kRuleProgressionLost, "analysis/gameplay/extracted/data/game_levels.json",
       "DA_GameLevel_03.properties.KeyItemsLostOnLevelStart", Confidence::Confirmed,
       "Silver and Gold removed at level 3 start."},
      {kRuleProgressionReturned, "analysis/gameplay/extracted/data/game_levels.json",
       "DA_GameLevel_03.properties.KeyItemsReturnedOnWin", Confidence::Confirmed,
       "LevelWinCount=3 returns Silver and Gold."},
      {kRuleProgressionGameLevels, "analysis/gameplay/extracted/data/game_levels.json",
       "5 BCS_GameLevelDataAsset assets", Confidence::High,
       "DA_GameLevel_01 LevelIndex absent (inferred 1, U15); VictoryCoinMultiplier and five other fields un-serialized (U11)."},
      {kRuleTrickRankTable, "analysis/gameplay/extracted/data/skill_items.json",
       "DA_SkillItemV2_0001..0010 RankRequiredAlcohol / RankRequiredAlcoholMode", Confidence::Confirmed,
       "Four thresholds per trick; 0009 uses OffsetFromAlcoholMax [-4,-3,-2,-1]."},
      {kRuleTrickRankEval, "analysis/gameplay/scoring.json",
       "unresolved native/trick consumers + skill_items.json rank modes", Confidence::Low,
       "Offset conversion and active rank selection are reference-only (U19)."},
      {kRuleTrickRequiredText, "analysis/gameplay/extracted/text/DA_LocalizeTextData_UI.json",
       "SYS_05BTN_MNU_051 'Required Intoxication: {0}'", Confidence::Confirmed,
       "Template value confirmed; number formatting uses integer decimal."},
      {kRuleEndingTable, "analysis/gameplay/scoring.json",
       "endings.entries + DA_LocalizeTextData_EndingCall.json", Confidence::Confirmed,
       "11 endings with scripts, names, headings, fade/layout/zoom/focus values."},
      {kRuleEndingFollowUp, "analysis/gameplay/scoring.json",
       "endings.entries[].growth_command", Confidence::Confirmed,
       "IDs 2-9 ShowGrowthScreen(RetryText=SYS_05BTN_END_020); IDs 10-11 ShowGrowthScreenLeftOnly; ID1 none."},
      {kRuleEndingAchieve, "analysis/gameplay/scoring.json",
       "blueprint_logic.WB_Ending_Kari + event_scripts BCS_ChobiCommand_AchieveEnding", Confidence::Confirmed,
       "Ending widget runs CS_Battle_GameOver, delays 5 s, then AchieveEnding(EndingID)."},
      {kRuleAudioCues, "analysis/gameplay/extracted/audio/cues.json",
       "managed SE/wave durations, looping and format", Confidence::Confirmed,
       "BINKA 48 kHz stereo; ExpGauge_Loop looping 0.625 s; runtime ordering note U20."},
  };
  return values;
}

const EvidenceRef* find_evidence(std::string_view rule_id) {
  for (const EvidenceRef& ref : evidence_table()) {
    if (ref.rule_id == rule_id) {
      return &ref;
    }
  }
  return nullptr;
}

const std::vector<HypothesisRef>& hypotheses() { return generated_hypotheses(); }

const HypothesisRef* find_hypothesis(std::string_view id) {
  for (const HypothesisRef& ref : hypotheses()) {
    if (ref.id == id) {
      return &ref;
    }
  }
  return nullptr;
}

const std::vector<UnresolvedMechanic>& unresolved_mechanics() {
  static const std::vector<UnresolvedMechanic> values = {
      {"U01", "Cumulative XP table arithmetic",
       "Native GetCumulativeXPTable: prefix-sum reference (H1) vs raw column or another transform.",
       "Isolated behind ScoringHooks::cumulative_xp_table; default is documented prefix-sum (Low).",
       "Decompile BCS_PlayerProgressSubsystem.GetCumulativeXPTable and compare with H1 arrays.",
       {kRuleXpCumulative, kRuleXpTable}},
      {"U02", "Level indexing and max player level",
       "CurrentLevel is 1..20 and GetMaxPlayerLevel()=20 (H2); MaxPlayerLevelOverride CDO unknown.",
       "Isolated behind ScoringHooks::max_player_level; default uses row count (20).",
       "Decompile GetMaxPlayerLevel and dump DA_MainGameRule.MaxPlayerLevelOverride.",
       {kRuleXpMaxLevel}},
      {"U03", "Battle XP grant and Hard XPMultiplier",
       "Exact AddBattleXP(GetRunAlcoholConsumed()) result and whether un-serialized XPMultiplier applies (H3/H6).",
       "Isolated behind ScoringHooks::xp_multiplier and battle_xp_grant; default grants 1 XP per consumed alcohol * 1.0.",
       "Decompile AddBattleXP and GetRunAlcoholConsumed; capture SaveGame TotalXP before/after a battle.",
       {kRuleXpBattle}},
      {"U04", "Level param rows and diff contents",
       "What GetLevelParams(level) and GetLevelUpParamDiff(old,new) return, including DisplayName keys (H4).",
       "Isolated behind level_params, level_up_param_diff and level_param_display_key hooks.",
       "Decompile both native methods and capture growth-screen rows at level-up.",
       {kRuleGrowthLevelParams, kRuleGrowthFlow}},
      {"U05", "LP column interpretation",
       "Raw LP column is 0/1/2/3; whether it is additive delta over a native base lives value or absolute (H5).",
       "Isolated behind ScoringHooks::resolve_lp; reference exposes the raw column value.",
       "Decompile GetLP and read fresh-save CurrentLP/MaxLP from original build.",
       {kRuleGrowthLp, kRuleXpTable}},
      {"U06", "Difficulty preview population and invalid raw enum",
       "BCS_DifficultySelectDialog native preview arithmetic and GetValidValue fallback for out-of-range difficulty.",
       "Isolated behind ScoringHooks::difficulty_preview; reference copies level-1 row values with resolved=false.",
       "Decompile BCS_DifficultySelectDialog preview builder and GetSelectedDifficulty.",
       {kRuleDifficultyPreview, kRuleDifficultyEnum}},
      {"U07", "Seven un-serialized HardModifiers fields",
       "CDO defaults for FamSkillWeightMultipliers, SpecialDrinkRateMultiplier, DrinkRerollCostMultiplier, FamRuleChangeCostMultiplier, TrickUseCoinCostMultiplier, SoulCostMultiplier, XPMultiplier.",
       "hard_modifier_value returns nullopt unless ScoringHooks::hard_modifier_value is supplied; never assumed 1.0/0.",
       "Dump BCS_DifficultyModifiers CDO defaults or decompile constructor.",
       {kRuleHardModifiersUnserialized, kRuleHardModifiersSerialized}},
      {"U08", "Victory coin reward and AddCoin multipliers",
       "CalcVictoryCoinReward composition (H7), per-level VictoryCoinMultiplier, and AddCoin/FamCoinGainedMultiplier handling.",
       "Isolated behind ScoringHooks::victory_coin_reward and apply_coin_multipliers; unresolved default returns 0 with resolved=false.",
       "Decompile CalcVictoryCoinReward and AddCoin; run controlled wins with/without Fam rule and Miser soul.",
       {kRuleCoinVictoryReward, kRuleCoinMultipliers, kRuleRuleUnserialized}},
      {"U09", "CalcDrinkDeckBonus OutBonusResult",
       "Native composition of OutSumAlcohol, OutSpecialDrinkCount and same-alcohol factor (H8).",
       "Isolated behind ScoringHooks::deck_bonus_result; unresolved default leaves bonus_text empty.",
       "Decompile CalcDrinkDeckBonus and capture outputs for controlled glass combos.",
       {kRuleDeckChallenge, kRuleDeckBase, kRuleDeckSpecial, kRuleDeckType}},
      {"U10", "Overkill predicate and WB_OverkillBonus runtime",
       "BCS_ChobiCondition_FamOverkill threshold strictness (+10 in text, H9) and WB_OverkillBonus slide/fade/text formatting.",
       "Isolated behind ScoringHooks::overkill_predicate; widget is represented only by SYS_05BTN_ING_070 text key.",
       "Decompile BCS_ChobiCondition_FamOverkill and BCS_OverkillBonusWidget; dump DA_MainGameRule overkill fields.",
       {kRuleOverkill, kRuleOverkillWidget}},
      {"U11", "Un-serialized MainGameRule and GameLevel fields",
       "30 DA_MainGameRule properties and per-level fields (VictoryCoinMultiplier, ChallengeSkipOptions, SoulDropCount, UniqueSoulDrawRate, SoulSpotCandidates, RandomFamSkillPairCostPercent).",
       "Catalog records declared names and serialized state; never assumed zero.",
       "Dump CDO defaults for DA_MainGameRule and all five DA_GameLevel_* assets.",
       {kRuleRuleUnserialized, kRuleProgressionGameLevels, kRuleCoinVictoryReward}},
      {"U12", "WB_Coin tick clamp and End animation intent",
       "Confirm Clamp(Current-Step, Current+Step, Goal) parameter order and intent of In PingPong 2x with unused Out_INST.",
       "Isolated behind ScoringHooks::coin_tick; reference moves Current toward Goal by Step without overshooting.",
       "Runtime capture WB_Coin.End in original build and verify tick values from bytecode.",
       {kRuleCoinTick, kRuleCoinEnd, kRuleCoinStep}},
      {"U13", "Board score CountUpPlayRate algebra",
       "Exact formula using Change.GetEndTime(), CountUpLength and un-serialized AlcoholUpdateEffectDuration.",
       "Isolated behind ScoringHooks::board_play_rate; reference fallback is 1.0.",
       "Decompile @1166-@1560 and dump AlcoholUpdateEffectDuration.",
       {kRuleBoardPlayRate, kRuleBoardScore, kRuleRuleUnserialized}},
      {"U14", "AddCoinBattleWin_C / HideCoinUI_C and draw/lose coin semantics",
       "BP_ChobiCommand_AddCoinBattleWin_C and HideCoinUI_C graphs are generic unknowns; draw/lose consequences hypothesis H10.",
       "plan_battle_coin_flow reports confirmed command presence and marks coin_award_unresolved=true.",
       "Extract bytecode for the two BP_ChobiCommand classes and run draw/lose cases in original build.",
       {kRuleCoinBattleFlow}},
      {"U15", "Game level index inference and AdvanceCondition semantics",
       "DA_GameLevel_01 has no serialized LevelIndex; exact conjunction/script approval/win-count semantics are inferred.",
       "Isolated behind ScoringHooks::level_advance; reference checks required keys, script approval and RequiredLevelWinCount.",
       "Decompile advance-condition evaluator and dump missing LevelIndex value.",
       {kRuleProgressionAdvance, kRuleProgressionGameLevels, kRuleProgressionLost, kRuleProgressionReturned}},
      {"U16", "ResolveRetryButtonText and IsLevelUpOnly native logic",
       "BCS_GrowthScreenWidget native retry-label resolver and IsLevelUpOnly semantics are not probed.",
       "Isolated behind ScoringHooks::resolve_retry_text; reference uses the supplied override key else SYS_05BTN_TTL_000.",
       "Decompile ResolveRetryButtonText and IsLevelUpOnly; test ending IDs 2-9 and 10-11.",
       {kRuleGrowthRetryText, kRuleGrowthIsLevelUpOnly, kRuleGrowthChoice}},
      {"U17", "Difficulty save-field discrepancy",
       "save_schema.json does not list Difficulty but b20_token_evidence.json (native property reflection) does.",
       "Catalog records the scoring fields and documents the discrepancy; no save writer is provided by g02.",
       "Resolve save schema scan against native property reflection and runtime save dump.",
       {kRuleSaveFields}},
      {"U18", "Signed number and coin change label formatting",
       "BCS_NumberDisplayLibrary.MakeSignedNumberText and zero/negative label selection in WB_Coin.OnUpdateCoin.",
       "Isolated behind ScoringHooks::format_signed_number; reference uses +N / -N for signed text and +N for positive coin delta.",
       "Decompile BCS_NumberDisplayLibrary.MakeSignedNumberText and probe WB_Coin labels for 0/lose cases.",
       {kRuleNumberFormat, kRuleCoinUpdate, kRuleDeckChallenge}},
      {"U19", "Trick rank threshold evaluation",
       "How OffsetFromAlcoholMax thresholds and active-rank selection are evaluated against current intoxication.",
       "Isolated behind ScoringHooks::trick_rank_thresholds and ScoringHooks::trick_rank; default exposes table-derived thresholds.",
       "Decompile trick rank consumer and verify Lv.1/Max boundaries in original build.",
       {kRuleTrickRankEval, kRuleTrickRankTable}},
      {"U20", "Runtime audio/order confirmation",
       "Order of OnFinishUpdate broadcast vs ExpGauge_Stop, StopManagedSEOfOwner, and skip-path LevelUp/LevelCountUp playback.",
       "Model follows confirmed bytecode order; audio durations/formats come from cues.json.",
       "Runtime-capture WB_GameOver_Gauge finish and skip flows with audio logging.",
       {kRuleGaugeFinish, kRuleGaugeSkip, kRuleAudioCues}},
  };
  return values;
}

const UnresolvedMechanic* find_unresolved(std::string_view id) {
  for (const UnresolvedMechanic& mech : unresolved_mechanics()) {
    if (mech.id == id) {
      return &mech;
    }
  }
  return nullptr;
}

const std::vector<SourceDigest>& source_digests() { return generated_sources(); }

const std::vector<LocalizedEntry>& localized_text_table() { return generated_text(); }

std::string_view localized_text(std::string_view key) {
  for (const LocalizedEntry& entry : localized_text_table()) {
    if (entry.key == key) {
      return entry.en;
    }
  }
  return "";
}

// ---------------------------------------------------------------------------
// Catalog
// ---------------------------------------------------------------------------

const PlayerLevelRow* ScoringCatalog::find_level(int level) const {
  for (const PlayerLevelRow& row : level_table) {
    if (row.level == level) {
      return &row;
    }
  }
  return nullptr;
}

const TrickRankDef* ScoringCatalog::find_trick(int skill_id) const {
  for (const TrickRankDef& trick : tricks) {
    if (trick.skill_id == skill_id) {
      return &trick;
    }
  }
  return nullptr;
}

const GameLevelDef* ScoringCatalog::find_level_def(int level_index) const {
  for (const GameLevelDef& level : levels) {
    if (level.level_index == level_index) {
      return &level;
    }
  }
  return nullptr;
}

const EndingDef* ScoringCatalog::find_ending(int ending_id) const {
  for (const EndingDef& ending : endings) {
    if (ending.ending_id == ending_id) {
      return &ending;
    }
  }
  return nullptr;
}

const KeyItemDef* ScoringCatalog::find_key_item_by_asset(std::string_view asset_name) const {
  for (const KeyItemDef& item : key_items) {
    if (item.asset_name == asset_name) {
      return &item;
    }
  }
  return nullptr;
}

const KeyItemDef* ScoringCatalog::find_key_item_by_id(std::string_view key_item_id) const {
  for (const KeyItemDef& item : key_items) {
    if (item.key_item_id == key_item_id) {
      return &item;
    }
  }
  return nullptr;
}

const DifficultyCardDef* ScoringCatalog::find_card(Difficulty difficulty) const {
  for (const DifficultyCardDef& card : difficulty_rules.cards) {
    if (card.difficulty == difficulty) {
      return &card;
    }
  }
  return nullptr;
}

const AudioCueDef* ScoringCatalog::find_audio_cue(std::string_view name) const {
  for (const AudioCueDef& cue : audio_cues) {
    if (cue.name == name) {
      return &cue;
    }
  }
  return nullptr;
}

const ScoringCatalog& default_catalog() {
  static const ScoringCatalog catalog = [] {
    ScoringCatalog out;
    populate_generated_catalog(out);
    return out;
  }();
  return catalog;
}

// ---------------------------------------------------------------------------
// Events and deterministic traces
// ---------------------------------------------------------------------------

ScoringEvent make_event(EventType type, std::string_view rule_id, int a, int b, int c,
                        Confidence confidence) {
  ScoringEvent event;
  event.type = type;
  event.rule_id = rule_id;
  event.confidence = confidence;
  event.a = a;
  event.b = b;
  event.c = c;
  return event;
}

std::string describe_event(const ScoringEvent& event) {
  std::string out = event_type_name(event.type);
  out += "[";
  out += event.rule_id;
  out += "](";
  out += std::to_string(event.a);
  out += ",";
  out += std::to_string(event.b);
  out += ",";
  out += std::to_string(event.c);
  out += ",";
  out += confidence_name(event.confidence);
  out += ")";
  return out;
}

std::string describe_events(const std::vector<ScoringEvent>& events) {
  std::string out;
  for (std::size_t i = 0; i < events.size(); ++i) {
    if (i != 0) {
      out += "\n";
    }
    out += describe_event(events[i]);
  }
  return out;
}

std::uint64_t hash_event_log(const std::vector<ScoringEvent>& events) {
  std::uint64_t hash = 14695981039346656037ULL;
  for (const ScoringEvent& event : events) {
    fnv1a_u32(hash, static_cast<std::uint32_t>(event.type));
    for (char ch : event.rule_id) {
      hash = fnv1a_byte(hash, static_cast<std::uint8_t>(ch));
    }
    fnv1a_u32(hash, static_cast<std::uint32_t>(event.a));
    fnv1a_u32(hash, static_cast<std::uint32_t>(event.b));
    fnv1a_u32(hash, static_cast<std::uint32_t>(event.c));
    fnv1a_u32(hash, static_cast<std::uint32_t>(event.confidence));
  }
  return hash;
}

// ---------------------------------------------------------------------------
// Difficulty selection and modifiers
// ---------------------------------------------------------------------------

Difficulty valid_difficulty(int raw_value) {
  return raw_value == static_cast<int>(Difficulty::Hard) ? Difficulty::Hard
                                                          : Difficulty::Normal;
}

DifficultySelection select_difficulty(int raw_difficulty) {
  DifficultySelection out;
  out.valid_argument =
      raw_difficulty == static_cast<int>(Difficulty::Normal) ||
      raw_difficulty == static_cast<int>(Difficulty::Hard);
  out.difficulty = valid_difficulty(raw_difficulty);
  out.from_card = false;
  out.card_index = -1;
  out.events.push_back(event_for(EventType::DifficultySelected, kRuleDifficultySelect,
                                 raw_difficulty, static_cast<int>(out.difficulty),
                                 out.valid_argument ? 1 : 0));
  return out;
}

DifficultySelection select_difficulty_card(int card_index) {
  DifficultySelection out;
  out.valid_argument = card_index == 0 || card_index == 1;
  out.from_card = out.valid_argument;
  out.card_index = out.valid_argument ? card_index : -1;
  out.difficulty = card_index == 1 ? Difficulty::Hard : Difficulty::Normal;
  out.events.push_back(event_for(EventType::DifficultySelected, kRuleDifficultyCards, card_index,
                                 static_cast<int>(out.difficulty),
                                 out.valid_argument ? 1 : 0));
  return out;
}

std::vector<HardModifierInfo> hard_modifier_table() {
  const ScoringCatalog& catalog = default_catalog();
  std::vector<HardModifierInfo> out;
  out.reserve(3 + catalog.difficulty_rules.hard_modifiers.declared_unserialized_fields.size());
  out.push_back({"FamAlcoholMaxMultiplier", true, true,
                 catalog.difficulty_rules.hard_modifiers.fam_alcohol_max_multiplier,
                 "serialized value from main_game_rule.json HardModifiers"});
  out.push_back({"FamSkillComboWeightMultipliers", true, false, 0.0,
                 "serialized list; DA_FamSkillItem_0006 -> 2.0"});
  out.push_back({"FamSkillsIgnoringFamAlcoholCondition", true, false, 0.0,
                 "serialized list; DA_FamSkillItem_0006"});
  for (std::string_view field :
       catalog.difficulty_rules.hard_modifiers.declared_unserialized_fields) {
    out.push_back({field, false, false, 0.0,
                   "declared but un-serialized; CDO default unknown (U07)"});
  }
  return out;
}

std::optional<double> hard_modifier_value(std::string_view name, const ScoringHooks& hooks) {
  if (name == "FamAlcoholMaxMultiplier") {
    return default_catalog().difficulty_rules.hard_modifiers.fam_alcohol_max_multiplier;
  }
  if (name == "FamSkillComboWeightMultipliers" ||
      name == "FamSkillsIgnoringFamAlcoholCondition") {
    return std::nullopt;
  }
  if (hooks.hard_modifier_value) {
    return hooks.hard_modifier_value(name);
  }
  return std::nullopt;
}

bool is_declared_unserialized_rule_property(std::string_view name) {
  return contains_str(default_catalog().difficulty_rules.declared_unserialized_rule_properties,
                      name);
}

bool is_declared_unserialized_hard_modifier(std::string_view name) {
  return contains_str(default_catalog().difficulty_rules.hard_modifiers.declared_unserialized_fields,
                      name);
}

std::vector<std::string_view> declared_coin_multiplier_fields() {
  return {"CoinGainedMultiplier", "CoinUsedMultiplier", "FamCoinGainedMultiplier"};
}

// ---------------------------------------------------------------------------
// XP table, level lookup, battle XP and level-stat rows
// ---------------------------------------------------------------------------

std::vector<int> raw_xp_column(Difficulty difficulty) {
  const ScoringCatalog& catalog = default_catalog();
  std::vector<int> out;
  out.reserve(catalog.level_table.size());
  for (const PlayerLevelRow& row : catalog.level_table) {
    out.push_back(difficulty == Difficulty::Hard ? row.xp_to_this_level_hard
                                                   : row.xp_to_this_level);
  }
  return out;
}

std::vector<int> reference_cumulative_xp_table(Difficulty difficulty) {
  const std::vector<int> raw = raw_xp_column(difficulty);
  std::vector<int> out;
  out.reserve(raw.size());
  int running = 0;
  for (int value : raw) {
    running += value;
    out.push_back(running);
  }
  return out;
}

int reference_max_total_xp(Difficulty difficulty) {
  const std::vector<int> table = reference_cumulative_xp_table(difficulty);
  return table.empty() ? 0 : table.back();
}

std::vector<int> resolve_cumulative_xp_table(Difficulty difficulty, const ScoringHooks& hooks) {
  if (hooks.cumulative_xp_table) {
    return hooks.cumulative_xp_table(difficulty);
  }
  return reference_cumulative_xp_table(difficulty);
}

bool cumulative_xp_is_hypothesis(const ScoringHooks& hooks) {
  return !static_cast<bool>(hooks.cumulative_xp_table);
}

int max_player_level(const ScoringCatalog& catalog, Difficulty difficulty,
                     const ScoringHooks& hooks) {
  if (hooks.max_player_level) {
    return hooks.max_player_level(catalog, difficulty);
  }
  return static_cast<int>(catalog.level_table.size());
}

int player_level_for_total_xp(Difficulty difficulty, int total_xp, const ScoringHooks& hooks) {
  const std::vector<int> table = resolve_cumulative_xp_table(difficulty, hooks);
  if (table.empty()) {
    return 1;
  }
  int level = 1;
  for (std::size_t i = 1; i < table.size(); ++i) {
    if (total_xp >= table[i]) {
      level = static_cast<int>(i) + 1;
    } else {
      break;
    }
  }
  return level;
}

BattleXpResult apply_battle_xp(int run_alcohol_consumed, Difficulty difficulty,
                               int total_xp_before, const ScoringHooks& hooks) {
  BattleXpResult out;
  out.run_alcohol_consumed = run_alcohol_consumed;
  out.difficulty = difficulty;
  out.total_xp_before = total_xp_before;
  out.level_before = player_level_for_total_xp(difficulty, total_xp_before, hooks);
  if (hooks.xp_multiplier) {
    out.xp_multiplier = hooks.xp_multiplier(difficulty, 1.0);
    out.multiplier_resolved = true;
  } else {
    out.xp_multiplier = 1.0;
    out.multiplier_resolved = false;
  }
  const double scaled =
      static_cast<double>(run_alcohol_consumed) * static_cast<double>(out.xp_multiplier);
  int reference_xp = static_cast<int>(std::lround(scaled));
  if (reference_xp < 0) {
    reference_xp = 0;
  }
  if (hooks.battle_xp_grant) {
    out.xp_granted = hooks.battle_xp_grant(run_alcohol_consumed, difficulty, reference_xp);
    out.grant_resolved = true;
  } else {
    out.xp_granted = reference_xp;
    out.grant_resolved = false;
  }
  out.total_xp_after = total_xp_before + out.xp_granted;
  out.level_after = player_level_for_total_xp(difficulty, out.total_xp_after, hooks);
  out.events.push_back(event_for(EventType::BattleXpApplied, kRuleXpBattle,
                                 run_alcohol_consumed, out.xp_granted, out.total_xp_after));
  return out;
}

std::vector<LevelStatRow> level_stat_rows(const ScoringCatalog& catalog, int level,
                                          const ScoringHooks& hooks) {
  if (hooks.level_params) {
    return hooks.level_params(level, catalog);
  }
  const PlayerLevelRow* row = catalog.find_level(level);
  if (row == nullptr) {
    return {};
  }
  return reference_level_stat_rows(*row, hooks);
}

std::vector<LevelParamDiff> level_up_param_diff(const ScoringCatalog& catalog, int old_level,
                                                int new_level, const ScoringHooks& hooks) {
  if (hooks.level_up_param_diff) {
    return hooks.level_up_param_diff(old_level, new_level, catalog);
  }
  if (old_level == new_level) {
    return {};
  }
  const std::vector<LevelStatRow> old_rows = level_stat_rows(catalog, old_level, hooks);
  const std::vector<LevelStatRow> new_rows = level_stat_rows(catalog, new_level, hooks);
  std::vector<LevelParamDiff> out;
  for (const LevelStatRow& old_row : old_rows) {
    for (const LevelStatRow& new_row : new_rows) {
      if (old_row.parameter_name != new_row.parameter_name) {
        continue;
      }
      if (old_row.value != new_row.value) {
        LevelParamDiff diff;
        diff.parameter_name = old_row.parameter_name;
        diff.display_key =
            old_row.display_key.empty() ? new_row.display_key : old_row.display_key;
        diff.old_value = old_row.value;
        diff.new_value = new_row.value;
        out.push_back(diff);
      }
      break;
    }
  }
  return out;
}

LpResolution resolve_level_lp(const ScoringCatalog& catalog, int level,
                              const ScoringHooks& hooks) {
  LpResolution out;
  out.level = level;
  const PlayerLevelRow* row = catalog.find_level(level);
  if (row == nullptr) {
    return out;
  }
  out.raw_lp = row->lp;
  if (hooks.resolve_lp) {
    out.value = hooks.resolve_lp(*row, row->lp);
    out.resolved = true;
  } else {
    out.value = row->lp;
    out.resolved = false;
  }
  return out;
}

DifficultyPreview preview_difficulty(const ScoringCatalog& catalog, Difficulty difficulty,
                                     const ScoringHooks& hooks) {
  DifficultyPreview out;
  out.difficulty = difficulty;
  if (hooks.difficulty_preview) {
    out = hooks.difficulty_preview(difficulty, catalog);
    out.difficulty = difficulty;
    out.events.push_back(event_for(EventType::DifficultyPreviewed, kRuleDifficultyPreview,
                                   static_cast<int>(difficulty), out.level,
                                   out.effective_total_xp));
    return out;
  }
  out.max_level = max_player_level(catalog, difficulty, hooks);
  out.level = 1;
  out.effective_total_xp = 0;
  out.coin = 0;
  if (const PlayerLevelRow* row = catalog.find_level(1); row != nullptr) {
    out.alcohol_max = row->alcohol_max;
    out.lp = row->lp;
    out.hand_limit = row->hand_limit;
  }
  out.initial_hand_count = 0;
  out.alcohol_max_bonus = 0;
  out.lp_bonus = 0;
  out.initial_hand_count_bonus = 0;
  out.hand_limit_bonus = 0;
  out.resolved = false;
  out.events.push_back(event_for(EventType::DifficultyPreviewed, kRuleDifficultyPreview,
                                 static_cast<int>(difficulty), out.level,
                                 out.effective_total_xp));
  return out;
}

// ---------------------------------------------------------------------------
// WB_GameOver_Gauge
// ---------------------------------------------------------------------------

GrowthGauge::GrowthGauge(const ScoringCatalog& catalog, Difficulty difficulty, int current_xp,
                         int current_level, const ScoringHooks& hooks)
    : catalog_(&catalog), difficulty_(difficulty) {
  need_total_xp_ = resolve_cumulative_xp_table(difficulty_, hooks);
  cumulative_hypothesis_ = cumulative_xp_is_hypothesis(hooks);
  max_level_ = max_player_level(catalog, difficulty_, hooks);
  target_total_xp_ = current_xp;
  target_player_level_ = current_level;
  init(current_xp, current_level);
}

void GrowthGauge::set_xp_table_difficulty(Difficulty difficulty, const ScoringHooks& hooks) {
  difficulty_ = difficulty;
  need_total_xp_ = resolve_cumulative_xp_table(difficulty_, hooks);
  cumulative_hypothesis_ = cumulative_xp_is_hypothesis(hooks);
  max_level_ = max_player_level(*catalog_, difficulty_, hooks);
  update_next_xp();
  update_text();
}

void GrowthGauge::set_target_progress(int total_xp, int player_level) {
  target_total_xp_ = total_xp;
  target_player_level_ = player_level;
}

void GrowthGauge::init(int current_xp, int current_level) {
  current_level_ = current_level;
  current_xp_ = current_xp;
  update_next_xp();
  update_text();
}

void GrowthGauge::update_next_xp() {
  if (need_total_xp_.empty()) {
    next_xp_ = 0;
    return;
  }
  const int last = static_cast<int>(need_total_xp_.size()) - 1;
  const int clamped = std::min(std::max(current_level_, 0), last);
  if (current_level_ == 0 || clamped == 0) {
    next_xp_ = need_total_xp_[0];
  } else {
    next_xp_ = need_total_xp_[static_cast<std::size_t>(clamped)] -
               need_total_xp_[static_cast<std::size_t>(clamped - 1)];
  }
}

void GrowthGauge::update_text() {
  if (need_total_xp_.empty()) {
    within_xp_ = 0;
    display_xp_ = 0;
    progress_ = 0.0;
    return;
  }
  const int last = static_cast<int>(need_total_xp_.size()) - 1;
  const int clamped = std::min(std::max(current_level_, 0), last);
  if (current_level_ == 0 || clamped == 0) {
    within_xp_ = current_xp_;
  } else {
    within_xp_ = current_xp_ - need_total_xp_[static_cast<std::size_t>(clamped - 1)];
  }
  display_xp_ = std::min(within_xp_, next_xp_);
  progress_ = next_xp_ > 0 ? static_cast<double>(display_xp_) / static_cast<double>(next_xp_)
                           : 0.0;
}

bool GrowthGauge::level_up_check(GaugeTickOutcome& outcome) {
  if (current_level_ < 0 || current_level_ >= max_level_) {
    return false;
  }
  if (current_level_ >= static_cast<int>(need_total_xp_.size())) {
    return false;
  }
  if (current_xp_ != need_total_xp_[static_cast<std::size_t>(current_level_)]) {
    return false;
  }
  const int old_level = current_level_;
  current_level_ += 1;
  update_next_xp();
  update_text();
  outcome.leveled_up = true;
  outcome.old_level = old_level;
  outcome.new_level = current_level_;
  outcome.played_levelup_animation = true;
  outcome.levelup_animation_seconds = 0.5;
  outcome.played_levelup_se = true;
  outcome.played_levelcountup_se = true;
  outcome.events.push_back(event_for(EventType::GaugeLevelUp, kRuleGaugeLevelUp, old_level,
                                     current_level_, 1));
  return true;
}

GaugeStartOutcome GrowthGauge::start_update() {
  GaugeStartOutcome out;
  timer_active_ = true;
  on_finish_bound_ = true;
  on_level_up_bound_ = true;
  loop_se_active_ = true;
  out.timer_started = true;
  out.loop_se_started = true;
  out.on_finish_bound = true;
  out.on_level_up_bound = true;
  out.timer_interval_seconds = 0.05;
  out.events.push_back(event_for(EventType::GaugeStarted, kRuleGaugeStart, current_level_,
                                 current_xp_, 0));
  return out;
}

GaugeTickOutcome GrowthGauge::tick() {
  GaugeTickOutcome out;
  out.timer_was_active = timer_active_;
  const bool in_range = current_level_ >= 0 &&
                        current_level_ < static_cast<int>(need_total_xp_.size());
  const bool condition = in_range && current_xp_ != target_total_xp_;
  if (condition) {
    current_xp_ += 1;
    update_text();
    out.incremented_xp = true;
    out.events.push_back(event_for(EventType::GaugeTickIncremented, kRuleGaugeTick, current_xp_,
                                   current_level_, 0));
  } else {
    out.finished_update = true;
    out.cleared_timer = true;
    timer_active_ = false;
    if (loop_se_active_) {
      loop_se_active_ = false;
      out.stopped_loop_se = true;
    }
    out.played_stop_se = true;
    out.events.push_back(event_for(EventType::GaugeFinished, kRuleGaugeFinish, current_xp_,
                                   current_level_, 0));
  }
  // Both branches fall through to the shared level-up check at @1121.
  level_up_check(out);
  return out;
}

GaugeTickOutcome GrowthGauge::skip_to_end() {
  GaugeTickOutcome out;
  out.timer_was_active = timer_active_;
  const int skip_start_level = current_level_;
  current_xp_ = target_total_xp_;
  current_level_ = target_player_level_;
  update_next_xp();
  update_text();
  out.events.push_back(event_for(EventType::GaugeSkippedToEnd, kRuleGaugeSkip, skip_start_level,
                                 current_level_, current_xp_));
  if (skip_start_level != current_level_) {
    out.leveled_up = true;
    out.old_level = skip_start_level;
    out.new_level = current_level_;
    out.played_levelup_animation = true;
    out.levelup_animation_seconds = 0.5;
    out.events.push_back(event_for(EventType::GaugeLevelUp, kRuleGaugeLevelUp, skip_start_level,
                                   current_level_, 1));
  }
  // Confirmed bytecode: SkipToEnd always plays LevelUp then LevelCountUp SE.
  out.played_levelup_se = true;
  out.played_levelcountup_se = true;
  return out;
}

GaugeTextState GrowthGauge::state() const {
  GaugeTextState out;
  out.current_level = current_level_;
  out.current_xp = current_xp_;
  out.target_total_xp = target_total_xp_;
  out.target_player_level = target_player_level_;
  out.max_level = max_level_;
  out.next_xp = next_xp_;
  out.within_xp = within_xp_;
  out.display_xp = display_xp_;
  out.progress = progress_;
  out.timer_active = timer_active_;
  out.on_finish_bound = on_finish_bound_;
  out.on_level_up_bound = on_level_up_bound_;
  out.loop_se_active = loop_se_active_;
  return out;
}

// ---------------------------------------------------------------------------
// WB_GameOver / StatusUp / growth screen model
// ---------------------------------------------------------------------------

StatusUpUpdate evaluate_status_up_update(int old_value, int new_value) {
  StatusUpUpdate out;
  out.equal = new_value == old_value;
  out.arrow_visible = !out.equal;
  out.new_visible = !out.equal;
  out.skip_stat_up_se = out.equal;
  out.play_fade_in = true;
  if (out.equal) {
    out.events.push_back(
        event_for(EventType::StatusUpEqual, kRuleGrowthStatusUp, old_value, new_value, 0));
  } else {
    out.events.push_back(
        event_for(EventType::StatusUpChanged, kRuleGrowthStatusUp, old_value, new_value, 0));
  }
  return out;
}

StatusUpUpdate GrowthStatusList::add_or_update(std::string_view category, int old_value,
                                               int new_value) {
  StatusUpUpdate out = evaluate_status_up_update(old_value, new_value);
  bool updated = false;
  for (StatusUpItem& item : items_) {
    if (item.category == category) {
      item.old_value = old_value;
      item.new_value = new_value;
      item.arrow_visible = out.arrow_visible;
      item.new_visible = out.new_visible;
      updated = true;
      break;
    }
  }
  if (!updated) {
    StatusUpItem item;
    item.category = std::string(category);
    item.old_value = old_value;
    item.new_value = new_value;
    item.arrow_visible = out.arrow_visible;
    item.new_visible = out.new_visible;
    items_.push_back(std::move(item));
  }
  out.events.push_back(event_for(EventType::StatusUpAdded, kRuleGrowthStatusItem, old_value,
                                 new_value, static_cast<int>(items_.size())));
  return out;
}

const StatusUpItem* GrowthStatusList::find(std::string_view category) const {
  for (const StatusUpItem& item : items_) {
    if (item.category == category) {
      return &item;
    }
  }
  return nullptr;
}

std::string_view display_growth_name_key(std::string_view reward_class) {
  if (reward_class == "BCS_RewardEffect_AddPlayerLimit") {
    return "SYS_05BTN_MNU_020";
  }
  if (reward_class == "BCS_RewardEffect_AddInitialActiveTrickCount") {
    return "SYS_05BTN_MNU_022";
  }
  return reward_class;
}

std::string display_growth_name(std::string_view reward_class) {
  const std::string_view key = display_growth_name_key(reward_class);
  const std::string_view text = localized_text(key);
  if (!text.empty()) {
    return std::string(text);
  }
  return std::string(reward_class);
}

ChoiceDialogModel build_choice_dialog(const ScoringCatalog& catalog,
                                      std::string_view retry_text_override_key,
                                      const ScoringHooks& hooks,
                                      bool hide_retry_button) {
  (void)catalog;
  ChoiceDialogModel out;
  out.left_text_key = "SYS_05BTN_END_000";
  out.left_text_en = std::string(localized_text(out.left_text_key));
  out.use_money = false; // p07 U16: WB_GameOver UseMoney=false
  out.hide_retry_button = hide_retry_button;
  std::string right_key = "SYS_05BTN_TTL_000";
  if (hooks.resolve_retry_text) {
    right_key = std::string(
        hooks.resolve_retry_text(retry_text_override_key, "SYS_05BTN_TTL_000"));
    if (hide_retry_button) {
      right_key.clear();
    }
    out.retry_text_resolved = true;
  } else {
    // p07 U16 recovered ResolveRetryButtonText: hide -> empty; nonempty
    // override (+0x330) -> override; otherwise default.
    std::string override_text(retry_text_override_key);
    right_key = recovered::resolve_retry_button_text(
        hide_retry_button, override_text.empty() ? nullptr : &override_text,
        "SYS_05BTN_TTL_000");
    out.retry_text_resolved = true;
  }
  out.right_text_key = right_key;
  out.right_text_en = std::string(localized_text(out.right_text_key));
  if (out.right_text_en.empty()) {
    out.right_text_en = out.right_text_key;
  }
  out.events.push_back(event_for(EventType::ChoiceDialogBuilt, kRuleGrowthChoice,
                                 out.use_money ? 1 : 0, out.retry_text_resolved ? 1 : 0, 0));
  if (hooks.resolve_retry_text || !retry_text_override_key.empty() || hide_retry_button) {
    out.events.push_back(event_for(EventType::ChoiceDialogBuilt, kRuleGrowthRetryText,
                                   static_cast<int>(out.right_text_key.size()),
                                   out.retry_text_resolved ? 1 : 0, 0));
  }
  return out;
}

ResultScreenLayout result_screen_layout(bool challenge_choice_only) {
  ResultScreenLayout out;
  out.b_play_fade_in = true;
  out.challenge_choice_only = challenge_choice_only;
  out.growth_controls_hidden = challenge_choice_only;
  out.skip_button_available = !challenge_choice_only;
  out.skip_growth_calls_gauge_skip_to_end = true;
  out.init_delay_seconds = 0.2;
  out.fade_out_choice_seconds = 0.5;
  out.fade_out_delay_seconds = 0.6;
  out.retry_map = "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame";
  out.title_map = "/Game/Bacchus/Maps/Boot.Boot";
  out.title_option = "From=Menu?";
  out.gauge_label_key = "SYS_05BTN_MNU_015";
  return out;
}

const GrowthScreenPlan& growth_screen_plan() {
  static const GrowthScreenPlan plan;
  return plan;
}

// ---------------------------------------------------------------------------
// Endings
// ---------------------------------------------------------------------------

EndingPresentation resolve_ending_presentation(const ScoringCatalog& catalog, int ending_id) {
  EndingPresentation out;
  const EndingDef* ending = catalog.find_ending(ending_id);
  out.ending = ending;
  if (ending == nullptr) {
    out.growth_command_none = true;
    out.events.push_back(
        event_for(EventType::EndingResolved, kRuleEndingTable, ending_id, 0, 0));
    return out;
  }
  out.growth_command_none = ending->follow_up == GrowthFollowUp::None;
  out.show_growth_screen = ending->follow_up != GrowthFollowUp::None;
  out.growth_left_only = ending->follow_up == GrowthFollowUp::ShowGrowthScreenLeftOnly;
  out.growth_retry_text_key = ending->follow_up == GrowthFollowUp::ShowGrowthScreen
                                  ? ending->retry_text_key
                                  : std::string_view{};
  out.events.push_back(event_for(EventType::EndingResolved, kRuleEndingTable, ending_id,
                                 static_cast<int>(ending->layout), ending->has_zoom ? 1 : 0));
  out.events.push_back(event_for(EventType::EndingResolved, kRuleEndingFollowUp, ending_id,
                                 static_cast<int>(ending->follow_up), ending->is_challenge_ending ? 1 : 0));
  return out;
}

// ---------------------------------------------------------------------------
// WB_Coin, coin rewards and battle coin flow
// ---------------------------------------------------------------------------

int coin_change_step(int old_coin, int new_coin) {
  const int diff = new_coin - old_coin;
  const int abs_diff = diff < 0 ? -diff : diff;
  const int step = (abs_diff + 24) / 25;
  return std::max(1, step);
}

int coin_tick_reference(int current, int goal, int step) {
  const int safe_step = std::max(1, step);
  if (current < goal) {
    return std::min(goal, current + safe_step);
  }
  if (current > goal) {
    return std::max(goal, current - safe_step);
  }
  return current;
}

std::string reference_signed_number_text(int value) {
  if (value >= 0) {
    return "+" + std::to_string(value);
  }
  return std::to_string(value);
}

CoinChangePlan plan_coin_change(int old_coin, int new_coin, bool widget_visible,
                                const ScoringHooks& hooks) {
  CoinChangePlan out;
  out.old_coin = old_coin;
  out.new_coin = new_coin;
  out.is_lose = old_coin > new_coin;
  out.step = coin_change_step(old_coin, new_coin);
  out.widget_visible = widget_visible;
  out.plays_gain_coins_se = widget_visible && !out.is_lose;
  out.plays_lose_coins_se = widget_visible && out.is_lose;
  out.selected_se_name = out.is_lose ? "LoseCoins" : "GainCoins";
  out.play_show_change_value = widget_visible;
  out.timer_interval_seconds = 0.02;
  out.label_diff = new_coin - old_coin;
  if (widget_visible) {
    if (hooks.format_signed_number) {
      out.change_label = hooks.format_signed_number(out.label_diff);
    } else if (out.label_diff > 0) {
      out.change_label = "+" + std::to_string(out.label_diff);
    } else {
      out.change_label = std::to_string(out.label_diff);
    }
  }
  out.events.push_back(event_for(EventType::CoinChangeStarted, kRuleCoinUpdate, old_coin,
                                 new_coin, out.step));
  if (widget_visible && !out.change_label.empty()) {
    out.events.push_back(event_for(EventType::CoinChangeStarted, kRuleNumberFormat,
                                   out.label_diff, 0, 0));
  }
  return out;
}

CoinAnimator::CoinAnimator(int initial_coin, bool widget_visible, bool wait_end_count_timer)
    : current_(initial_coin),
      goal_(initial_coin),
      step_(1),
      visible_(widget_visible),
      wait_end_count_timer_(wait_end_count_timer),
      timer_active_(false) {}

CoinChangePlan CoinAnimator::begin_change(int new_coin, const ScoringHooks& hooks) {
  CoinChangePlan plan = plan_coin_change(current_, new_coin, visible_, hooks);
  goal_ = new_coin;
  step_ = plan.step;
  timer_active_ = true;
  return plan;
}

CoinTickOutcome CoinAnimator::tick(const ScoringHooks& hooks) {
  CoinTickOutcome out;
  out.current = current_;
  out.goal = goal_;
  // End() replays In PingPong 2.0 and never uses Out_INST (confirmed bytecode).
  out.end_replays_in_pingpong = true;
  out.end_playback_speed = 2.0;
  out.end_uses_out_animation = false;
  out.wait_end_count_timer = wait_end_count_timer_;
  if (!timer_active_) {
    out.finished = current_ == goal_;
    return out;
  }
  const int reference = coin_tick_reference(current_, goal_, step_);
  const int next =
      hooks.coin_tick ? hooks.coin_tick(current_, goal_, step_, reference) : reference;
  current_ = next;
  out.current = current_;
  out.plays_update_animation = true;
  out.events.push_back(event_for(EventType::CoinTickAdvanced, kRuleCoinTick, current_, goal_,
                                 step_));
  if (current_ == goal_) {
    out.finished = true;
    out.timer_cleared = true;
    timer_active_ = false;
    out.calls_end = wait_end_count_timer_;
    out.events.push_back(event_for(EventType::CoinChangeFinished, kRuleCoinEnd, current_, goal_,
                                   out.calls_end ? 1 : 0));
  }
  return out;
}

void CoinAnimator::end() {
  timer_active_ = false;
  wait_end_count_timer_ = false;
}

VictoryCoinReward evaluate_victory_coin_reward(const VictoryCoinInput& input,
                                               const ScoringHooks& hooks) {
  VictoryCoinReward out;
  out.input = input;
  out.unresolved_id = "U08";
  if (hooks.victory_coin_reward) {
    const std::optional<int> base = hooks.victory_coin_reward(input);
    if (base.has_value()) {
      out.coins_before_multipliers = *base;
      out.resolved = true;
    }
  }
  if (hooks.apply_coin_multipliers) {
    out.coins = hooks.apply_coin_multipliers(out.coins_before_multipliers, input);
    out.multipliers_applied = true;
  } else {
    const int fam = input.fam_rule_coin_multiplier > 0 ? input.fam_rule_coin_multiplier : 1;
    const int miser = input.has_miser_soul ? 2 : 1;
    out.coins = out.coins_before_multipliers * fam * miser;
    out.multipliers_applied = fam != 1 || input.has_miser_soul;
  }
  out.events.push_back(event_for(EventType::VictoryCoinEvaluated, kRuleCoinVictoryReward,
                                 out.coins_before_multipliers, out.coins,
                                 out.resolved ? 1 : 0));
  if (out.multipliers_applied) {
    out.events.push_back(event_for(EventType::VictoryCoinEvaluated, kRuleCoinMultipliers,
                                   input.fam_rule_coin_multiplier, input.has_miser_soul ? 1 : 0,
                                   out.coins));
  }
  return out;
}

BattleCoinFlowPlan plan_battle_coin_flow(std::string_view script_name,
                                         const ScoringHooks& hooks) {
  (void)hooks;
  BattleCoinFlowPlan out;
  out.script_name = script_name;
  if (script_name == "CS_Search_Rabbit") {
    out.known_script = true;
    out.direct_script_coin_amount = true;
    out.direct_coin_amount = 50;
    out.coin_award_unresolved = false;
  } else if (script_name == "CS_Battle_Win") {
    out.known_script = true;
    out.runs_add_coin_battle_win = true;
    out.runs_hide_coin_ui = true;
    out.runs_show_overkill_bonus = true;
    out.runs_show_level_up = true;
    out.runs_start_search_mode = true;
    out.start_search_mode_win = true;
    out.coin_award_unresolved = true;
  } else if (script_name == "CS_Battle_Draw") {
    out.known_script = true;
    out.runs_add_coin_battle_win = true;
    out.runs_hide_coin_ui = true;
    out.runs_restart_main_game = true;
    out.coin_award_unresolved = true;
  } else if (script_name == "CS_Battle_Lose") {
    out.known_script = true;
    out.runs_start_search_mode = true;
    out.start_search_mode_win = false;
    out.coin_award_unresolved = false;
  } else if (script_name == "CS_EVENT_010_00") {
    out.known_script = true;
    out.runs_add_coin_battle_win = true;
    out.runs_hide_coin_ui = true;
    out.runs_show_overkill_bonus = true;
    out.runs_show_level_up = true;
    out.runs_start_search_mode = true;
    out.start_search_mode_win = true;
    out.coin_award_unresolved = true;
  } else if (script_name == "CS_EVENT_110_00") {
    out.known_script = true;
    out.runs_add_coin_battle_win = true;
    out.runs_show_overkill_bonus = true;
    out.coin_award_unresolved = true;
  } else if (script_name == "CS_EVENT_000_00") {
    out.known_script = true;
    out.runs_start_search_mode = true;
    out.start_search_mode_win = false;
    out.coin_award_unresolved = false;
  } else if (script_name == "CS_Search_GetKey_Gold" ||
             script_name == "CS_Search_GetKey_Silver") {
    out.known_script = true;
    out.runs_hide_coin_ui = true;
    out.coin_award_unresolved = false;
  } else if (script_name == "CS_Search_StartFromLose") {
    out.known_script = true;
    out.runs_show_level_up = true;
    out.coin_award_unresolved = false;
  }
  out.events.push_back(event_for(EventType::BattleCoinFlowPlanned, kRuleCoinBattleFlow,
                                 out.known_script ? 1 : 0,
                                 out.runs_add_coin_battle_win ? 1 : 0,
                                 out.direct_script_coin_amount ? out.direct_coin_amount
                                                               : (out.runs_hide_coin_ui ? 1 : 0)));
  return out;
}

// ---------------------------------------------------------------------------
// WB_MainGame_DrinkDeckBonus and WB_OverkillBonus
// ---------------------------------------------------------------------------

std::string_view type_bonus_text_for_count(int same_alcohol_count, double* multiplier,
                                           bool* known) {
  switch (same_alcohol_count) {
    case 0:
    case 1:
      if (multiplier != nullptr) {
        *multiplier = 0.0;
      }
      if (known != nullptr) {
        *known = true;
      }
      return "0";
    case 2:
      if (multiplier != nullptr) {
        *multiplier = 1.5;
      }
      if (known != nullptr) {
        *known = true;
      }
      return "x 1.5";
    case 3:
      if (multiplier != nullptr) {
        *multiplier = 2.0;
      }
      if (known != nullptr) {
        *known = true;
      }
      return "x 2";
    default:
      if (multiplier != nullptr) {
        *multiplier = 0.0;
      }
      if (known != nullptr) {
        *known = false;
      }
      return "0";
  }
}

DeckBonusDisplay build_deck_bonus_display(const DeckBonusInputs& inputs,
                                          const ScoringHooks& hooks) {
  DeckBonusDisplay out;
  out.inputs = inputs;
  out.basic_label_key = "SYS_05BTN_ING_011";
  out.basic_label_en = localized_text(out.basic_label_key);
  out.basic_count = inputs.sum_alcohol;
  out.basic_line = std::string(out.basic_label_en) + " : " + std::to_string(out.basic_count);
  out.special_label_key = "SYS_05BTN_ING_013";
  out.special_label_en = localized_text(out.special_label_key);
  out.special_count = inputs.special_drink_count * 5;
  out.special_line =
      std::string(out.special_label_en) + " : " + std::to_string(out.special_count);
  out.type_label_key = "SYS_05BTN_ING_012";
  out.type_label_en = localized_text(out.type_label_key);
  double type_multiplier = 0.0;
  bool type_known = false;
  out.same_alcohol_count_valid = inputs.same_alcohol_count >= 0 && inputs.same_alcohol_count <= 3;
  const std::string_view type_text =
      type_bonus_text_for_count(inputs.same_alcohol_count, &type_multiplier, &type_known);
  out.type_bonus_text = std::string(type_text);
  out.type_multiplier = type_multiplier;
  out.type_multiplier_known = type_known;
  out.same_alcohol_line =
      std::string(out.type_label_en) + " : " + std::string(type_text);
  out.heading_key = "SYS_05BTN_ING_010";
  out.heading_en = localized_text(out.heading_key);
  if (hooks.deck_bonus_result) {
    out.bonus_result = hooks.deck_bonus_result(inputs);
    out.bonus_resolved = true;
    if (hooks.format_signed_number) {
      out.bonus_text = hooks.format_signed_number(out.bonus_result);
    } else {
      out.bonus_text = reference_signed_number_text(out.bonus_result);
    }
  } else {
    out.bonus_result = 0;
    out.bonus_resolved = false;
    out.bonus_text.clear();
  }
  out.plays_challenge_bonus_se = inputs.same_alcohol_count == 3;
  out.plays_open_info_panel_se = true;
  out.plays_fade_in = true;
  out.events.push_back(event_for(EventType::DeckBonusDisplayed, kRuleDeckBase, out.basic_count,
                                 out.special_count, inputs.same_alcohol_count));
  out.events.push_back(event_for(EventType::DeckBonusDisplayed, kRuleDeckSpecial,
                                 out.special_count, inputs.special_drink_count, 0));
  out.events.push_back(event_for(EventType::DeckBonusDisplayed, kRuleDeckType,
                                 inputs.same_alcohol_count, out.type_multiplier_known ? 1 : 0,
                                 static_cast<int>(out.type_multiplier * 10.0)));
  if (out.bonus_resolved) {
    out.events.push_back(event_for(EventType::DeckBonusDisplayed, kRuleDeckChallenge,
                                   out.bonus_result, 1, 0));
    out.events.push_back(event_for(EventType::DeckBonusDisplayed, kRuleNumberFormat,
                                   out.bonus_result, 0, 0));
  }
  if (out.plays_challenge_bonus_se) {
    out.events.push_back(
        event_for(EventType::DeckBonusDisplayed, kRuleDeckAudio, inputs.same_alcohol_count, 0, 0));
  }
  return out;
}

OverkillEvaluation evaluate_overkill(int intoxication, int alcohol_max,
                                     const ScoringHooks& hooks) {
  OverkillEvaluation out;
  out.intoxication = intoxication;
  out.alcohol_max = alcohol_max;
  out.excess = intoxication - alcohol_max;
  out.reference_margin = 10;
  out.widget_text_key = "SYS_05BTN_ING_070";
  const bool reference = out.excess >= out.reference_margin;
  if (hooks.overkill_predicate) {
    out.overkill = hooks.overkill_predicate(intoxication, alcohol_max, reference);
    out.resolved = true;
  } else {
    out.overkill = reference;
    out.resolved = false;
  }
  out.events.push_back(event_for(EventType::OverkillEvaluated, kRuleOverkill, intoxication,
                                 alcohol_max, out.excess));
  return out;
}

// ---------------------------------------------------------------------------
// WB_MainGame_Board_Score
// ---------------------------------------------------------------------------

BoardScoreCountPlan plan_board_score_count(int previous, int current,
                                           const ScoringHooks& hooks) {
  BoardScoreCountPlan out;
  out.previous = previous;
  out.current = current;
  const int delta = current - previous;
  out.length = delta < 0 ? -delta : delta;
  const bool is_up = delta >= 0;
  if (out.length > 0) {
    const int step = is_up ? 1 : -1;
    out.steps.reserve(static_cast<std::size_t>(out.length));
    for (int i = 1; i <= out.length; ++i) {
      BoardScoreStep s;
      s.index = i;
      s.value = previous + step * i;
      s.is_up = is_up;
      s.sound_cue = is_up ? "SC_MainGame_Board_Count_Up" : "SC_MainGame_Board_Count_Down";
      out.steps.push_back(s);
    }
  }
  if (hooks.board_play_rate) {
    out.play_rate = hooks.board_play_rate(previous, current, 1.0);
    out.play_rate_resolved = true;
  } else {
    out.play_rate = 1.0;
    out.play_rate_resolved = false;
  }
  out.events.push_back(event_for(EventType::BoardScoreStepped, kRuleBoardScore, previous,
                                 current, out.length));
  return out;
}

// ---------------------------------------------------------------------------
// Progression, unlocks and level advance
// ---------------------------------------------------------------------------

const std::vector<int>& initial_unlocked_drinks(const ScoringCatalog& catalog) {
  return catalog.difficulty_rules.initial_unlocked_drinks;
}

std::vector<int> key_item_drink_unlocks(const ScoringCatalog& catalog,
                                        std::string_view key_item_asset, bool first_grant) {
  if (!first_grant) {
    return {};
  }
  const KeyItemDef* item = catalog.find_key_item_by_asset(key_item_asset);
  if (item == nullptr) {
    return {};
  }
  return item->unlock_drinks_on_first_grant;
}

UnlockResult unlock_drinks_with_key_item(const ScoringCatalog& catalog,
                                         std::string_view key_item_asset, bool first_grant,
                                         std::vector<int> currently_unlocked) {
  UnlockResult out;
  out.unlocked_after = std::move(currently_unlocked);
  const std::vector<int> candidates = key_item_drink_unlocks(catalog, key_item_asset, first_grant);
  for (int drink_id : candidates) {
    if (!contains_int(out.unlocked_after, drink_id)) {
      out.newly_unlocked.push_back(drink_id);
      out.unlocked_after.push_back(drink_id);
      out.events.push_back(event_for(EventType::KeyItemDrinkUnlocked, kRuleProgressionKeyItems,
                                     drink_id, first_grant ? 1 : 0,
                                     static_cast<int>(out.unlocked_after.size())));
    }
  }
  return out;
}

LevelAdvanceDecision check_level_advance(const ScoringCatalog& catalog, int level_index,
                                         const LevelProgress& progress,
                                         const ScoringHooks& hooks) {
  LevelAdvanceDecision out;
  out.level_index = level_index;
  const GameLevelDef* level = catalog.find_level_def(level_index);
  out.level_found = level != nullptr;
  out.has_next_level = catalog.find_level_def(level_index + 1) != nullptr;
  out.at_max_level = !out.has_next_level;
  if (level == nullptr) {
    out.events.push_back(event_for(EventType::LevelAdvanceChecked, kRuleProgressionAdvance,
                                   level_index, 0, 0));
    return out;
  }
  const LevelAdvanceConditionDef& cond = level->advance_condition;
  out.condition_enabled = cond.enabled;
  for (std::string_view required : cond.required_key_items) {
    if (!contains_str(progress.owned_key_items, required)) {
      out.missing_key_items = true;
      out.missing_key_item_assets.push_back(required);
      out.missing_requirements.push_back(required);
    }
  }
  if (progress.level_win_count < cond.required_level_win_count) {
    out.insufficient_level_wins = true;
    out.missing_requirements.push_back("RequiredLevelWinCount");
  }
  if (cond.require_script_approval && !progress.script_approved) {
    out.script_approval_missing = true;
    out.missing_requirements.push_back("ScriptApproval");
  }
  const bool reference_satisfied =
      !cond.enabled ||
      (!out.missing_key_items && !out.insufficient_level_wins && !out.script_approval_missing);
  if (hooks.level_advance) {
    out.conditions_satisfied = hooks.level_advance(*level, progress, reference_satisfied);
    out.resolved = true;
  } else {
    out.conditions_satisfied = reference_satisfied;
    out.resolved = false;
  }
  out.can_advance = out.conditions_satisfied && out.has_next_level;
  out.events.push_back(event_for(EventType::LevelAdvanceChecked, kRuleProgressionAdvance,
                                 level_index, out.can_advance ? 1 : 0,
                                 static_cast<int>(out.missing_requirements.size())));
  return out;
}

KeyItemTransitionResult apply_level_start_key_items(const ScoringCatalog& catalog, int level_index,
                                                    std::vector<std::string_view> owned) {
  KeyItemTransitionResult out;
  out.owned_after = std::move(owned);
  const GameLevelDef* level = catalog.find_level_def(level_index);
  if (level == nullptr) {
    return out;
  }
  for (std::string_view lost : level->key_items_lost_on_level_start) {
    auto it = std::find(out.owned_after.begin(), out.owned_after.end(), lost);
    if (it != out.owned_after.end()) {
      out.changed_items.push_back(lost);
      out.owned_after.erase(it);
    }
  }
  out.events.push_back(event_for(EventType::LevelStartKeyItemsLost, kRuleProgressionLost,
                                 level_index, static_cast<int>(out.changed_items.size()),
                                 static_cast<int>(out.owned_after.size())));
  return out;
}

KeyItemTransitionResult key_items_returned_on_win(const ScoringCatalog& catalog, int level_index,
                                                  int level_win_count,
                                                  std::vector<std::string_view> owned) {
  KeyItemTransitionResult out;
  out.owned_after = std::move(owned);
  const GameLevelDef* level = catalog.find_level_def(level_index);
  if (level == nullptr) {
    return out;
  }
  for (const KeyItemReturnDef& ret : level->key_items_returned_on_win) {
    if (level_win_count < ret.level_win_count) {
      continue;
    }
    for (std::string_view asset : ret.key_item_assets) {
      if (!contains_str(out.owned_after, asset)) {
        out.owned_after.push_back(asset);
        out.changed_items.push_back(asset);
      }
    }
  }
  if (!out.changed_items.empty()) {
    out.events.push_back(event_for(EventType::KeyItemsReturnedOnWin, kRuleProgressionReturned,
                                   level_index, level_win_count,
                                   static_cast<int>(out.changed_items.size())));
  }
  return out;
}

// ---------------------------------------------------------------------------
// Trick ranks
// ---------------------------------------------------------------------------

RankThresholdResult trick_rank_thresholds(int skill_id, int alcohol_max,
                                          const ScoringCatalog& catalog,
                                          const ScoringHooks& hooks) {
  RankThresholdResult out;
  out.skill_id = skill_id;
  const TrickRankDef* trick = catalog.find_trick(skill_id);
  if (trick == nullptr) {
    out.resolved = false;
    out.events.push_back(
        event_for(EventType::TrickRankEvaluated, kRuleTrickRankEval, skill_id, alcohol_max, 0));
    return out;
  }
  out.offset_mode = trick->rank_mode == RankAlcoholMode::OffsetFromAlcoholMax;
  if (hooks.trick_rank_thresholds) {
    out.thresholds = hooks.trick_rank_thresholds(*trick, alcohol_max);
    out.resolved = true;
  } else if (out.offset_mode) {
    out.thresholds.reserve(trick->rank_required_alcohol.size());
    for (int offset : trick->rank_required_alcohol) {
      out.thresholds.push_back(alcohol_max + offset);
    }
    out.resolved = false;
  } else {
    out.thresholds = trick->rank_required_alcohol;
    out.resolved = false;
  }
  out.events.push_back(event_for(EventType::TrickRankEvaluated, kRuleTrickRankEval, skill_id,
                                 alcohol_max,
                                 out.thresholds.empty() ? 0 : out.thresholds.front()));
  return out;
}

TrickRankResult evaluate_trick_rank(int skill_id, int intoxication, int alcohol_max,
                                    const ScoringCatalog& catalog, const ScoringHooks& hooks) {
  TrickRankResult out;
  out.skill_id = skill_id;
  out.rank = -1;
  const TrickRankDef* trick = catalog.find_trick(skill_id);
  if (trick == nullptr) {
    out.resolved = false;
    out.events.push_back(event_for(EventType::TrickRankEvaluated, kRuleTrickRankEval, skill_id,
                                   intoxication, 0));
    return out;
  }
  RankThresholdResult threshold_result =
      trick_rank_thresholds(skill_id, alcohol_max, catalog, hooks);
  out.thresholds = threshold_result.thresholds;
  append_events(out.events, threshold_result.events);
  int reference_rank = -1;
  for (std::size_t i = 0; i < out.thresholds.size(); ++i) {
    if (intoxication >= out.thresholds[i]) {
      reference_rank = static_cast<int>(i);
    }
  }
  if (hooks.trick_rank) {
    out.rank = hooks.trick_rank(*trick, intoxication, out.thresholds, reference_rank);
    out.resolved = true;
  } else {
    out.rank = reference_rank;
    out.resolved = false;
  }
  if (out.rank >= 0 && static_cast<std::size_t>(out.rank) < out.thresholds.size()) {
    out.required_threshold = out.thresholds[static_cast<std::size_t>(out.rank)];
  } else if (!out.thresholds.empty()) {
    out.required_threshold = out.thresholds.front();
  } else {
    out.required_threshold = 0;
  }
  out.events.push_back(event_for(EventType::TrickRankEvaluated, kRuleTrickRankEval, skill_id,
                                 out.rank, out.required_threshold));
  return out;
}

std::string format_required_intoxication_text(int required_value) {
  std::string text(localized_text("SYS_05BTN_MNU_051"));
  if (text.empty()) {
    text = "Required Intoxication: {0}";
  }
  const std::string token = "{0}";
  const std::string replacement = std::to_string(required_value);
  const std::size_t pos = text.find(token);
  if (pos != std::string::npos) {
    text.replace(pos, token.size(), replacement);
  } else {
    text += " ";
    text += replacement;
  }
  return text;
}

std::string format_required_intoxication_text(int required_value, const ScoringCatalog& catalog) {
  (void)catalog;
  return format_required_intoxication_text(required_value);
}

// ---------------------------------------------------------------------------
// End-to-end growth/game-over transition simulation
// ---------------------------------------------------------------------------

GrowthTransitionResult simulate_growth_transition(const ScoringCatalog& catalog,
                                                  const GrowthTransitionInput& input,
                                                  const ScoringHooks& hooks) {
  GrowthTransitionResult result;
  result.layout = result_screen_layout(input.challenge_choice_only);

  GrowthGauge gauge(catalog, input.difficulty, input.total_xp_before, input.player_level_before,
                    hooks);
  auto start_and_bind = [&]() {
    GaugeStartOutcome start = gauge.start_update();
    append_events(result.events, start.events);
  };

  // Post-construct flow order (WB_GameOver.lifecycle):
  // 1. GetLevelParams(GetPlayerLevel()) -> Add Status Up Item.
  GrowthStatusList status_list;
  const std::vector<LevelStatRow> initial_rows =
      level_stat_rows(catalog, input.player_level_before, hooks);
  for (const LevelStatRow& row : initial_rows) {
    const std::string category =
        std::string(row.display_key.empty() ? row.parameter_name : row.display_key);
    StatusUpUpdate update = status_list.add_or_update(category, 0, row.value);
    append_events(result.events, update.events);
  }

  // 2. StatusUpParam = AddBattleXP(GetRunAlcoholConsumed()).
  result.battle_xp = apply_battle_xp(input.run_alcohol_consumed, input.difficulty,
                                     input.total_xp_before, hooks);
  append_events(result.events, result.battle_xp.events);

  // 3. Gauge targets are read from native GetTotalXP/GetPlayerLevel at tick.
  gauge.set_target_progress(result.battle_xp.total_xp_after, result.battle_xp.level_after);

  // 4. Start Update, bind delegates, then drive ticks (or SkipToEnd).
  start_and_bind();

  bool finished = false;
  int ticks = 0;
  auto collect_levelup = [&](const GaugeTickOutcome& out) {
    if (!out.leveled_up) {
      return;
    }
    std::vector<LevelParamDiff> diffs =
        level_up_param_diff(catalog, out.old_level, out.new_level, hooks);
    for (const LevelParamDiff& diff : diffs) {
      result.level_up_diffs.push_back(diff);
      const std::string category =
          std::string(diff.display_key.empty() ? diff.parameter_name : diff.display_key);
      StatusUpUpdate update = status_list.add_or_update(category, diff.old_value, diff.new_value);
      append_events(result.events, update.events);
    }
  };

  if (input.skip) {
    GaugeTickOutcome skip_outcome = gauge.skip_to_end();
    append_events(result.events, skip_outcome.events);
    collect_levelup(skip_outcome);
    if (input.max_ticks > 0) {
      GaugeTickOutcome finish_outcome = gauge.tick();
      ++ticks;
      append_events(result.events, finish_outcome.events);
      collect_levelup(finish_outcome);
      finished = finish_outcome.finished_update;
    }
  } else {
    while (!finished && ticks < input.max_ticks) {
      GaugeTickOutcome out = gauge.tick();
      ++ticks;
      append_events(result.events, out.events);
      collect_levelup(out);
      if (out.finished_update) {
        finished = true;
      }
    }
  }

  result.ticks_executed = ticks;
  result.finished = finished;
  result.ok = finished;
  if (!finished) {
    result.error = "tick limit exceeded";
  }
  result.gauge_after = gauge.state();
  result.status_items = status_list.items();
  result.choice = build_choice_dialog(catalog, input.retry_text_override_key, hooks,
                                      input.hide_retry_button);
  append_events(result.events, result.choice.events);
  result.events.push_back(event_for(EventType::GrowthTransitionFinished, kRuleGrowthFlow, ticks,
                                    finished ? 1 : 0, result.gauge_after.current_level));
  return result;
}

}  // namespace dg::gameplay::scoring
