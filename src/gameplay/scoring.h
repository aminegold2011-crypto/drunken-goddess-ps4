// Drunken Goddess Reflux PS4 port - recovered scoring, difficulty and
// result-screen logic (g02 facade over p07/p16 runtime).
//
// Evidence provenance:
//   * p07 recovery: docs/gameplay/scoring_recovered.md,
//     analysis/gameplay/scoring_recovered.json,
//     analysis/gameplay/scoring_vectors.json and src/gameplay/scoring_recovered.*
//     (authoritative defaults).
//   * b14 analysis: reports/tasks/b14.md, docs/gameplay/scoring.md and
//     analysis/gameplay/scoring.json (schema dgps4.scoring-analysis.v1).
//   * e08 typed extraction under analysis/gameplay/extracted/{data,text,audio}.
//
// Confidence conventions:
//   * Confidence::Confirmed - recovered native functions, typed values or
//     decoded Blueprint control flow.
//   * Confidence::High/Medium - recovered static evidence with a pending live
//     capture or partial item.
//   * Confidence::Low/Blocked - explicit hook override signalling that a
//     caller-supplied value is absent or a capture is still pending.
//
// Every table in scoring_data.inc is generated deterministically from the
// committed extracts by tools/gameplay/gen_scoring_data.py (run with --check to
// detect drift). No original game file or iOS-port artifact is referenced.
#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/scoring_recovered.h"

namespace dg::gameplay::scoring {

// ---------------------------------------------------------------------------
// Confidence, evidence, hypotheses, unresolved mechanics and provenance
// ---------------------------------------------------------------------------

enum class Confidence : std::uint8_t { Confirmed = 0, High, Medium, Low, Blocked };
const char* confidence_name(Confidence value);

struct EvidenceRef {
  std::string_view rule_id;
  std::string_view source;
  std::string_view locator;
  Confidence confidence = Confidence::Medium;
  std::string_view note;
};

struct HypothesisRef {
  std::string_view id;         // "H1".."H10"
  std::string_view topic;
  std::string_view hypothesis;
  std::string_view why;
  std::string_view evidence;
  std::string_view verify_by;
};

struct UnresolvedMechanic {
  std::string_view id;        // "U01"..
  std::string_view title;
  std::string_view unknown;   // exact missing formula/semantic
  std::string_view handling;  // how the module isolates it
  std::string_view follow_up; // next extraction / verification step
  std::vector<std::string_view> rule_ids;
};

struct SourceDigest {
  std::string_view path;
  std::string_view sha256;
  int bytes = 0;
};

const std::vector<EvidenceRef>& evidence_table();
const EvidenceRef* find_evidence(std::string_view rule_id);
const std::vector<HypothesisRef>& hypotheses();
const HypothesisRef* find_hypothesis(std::string_view id);
const std::vector<UnresolvedMechanic>& unresolved_mechanics();
const UnresolvedMechanic* find_unresolved(std::string_view id);
const std::vector<SourceDigest>& source_digests();

// ---------------------------------------------------------------------------
// Enumerations and small generated-data structs
// ---------------------------------------------------------------------------

enum class Difficulty : std::uint8_t { Normal = 0, Hard = 1 };
const char* difficulty_name(Difficulty value);
// Reference for GetValidValue(EBCS_Difficulty, raw): only Normal/Hard exist;
// out-of-range values fall back to the card default Normal (U06).
Difficulty valid_difficulty(int raw_value);

enum class EndingLayout : std::uint8_t { Normal = 0, Full = 1 };
const char* ending_layout_name(EndingLayout value);

enum class GrowthFollowUp : std::uint8_t {
  None = 0,
  ShowGrowthScreen = 1,
  ShowGrowthScreenLeftOnly = 2,
};
const char* growth_follow_up_name(GrowthFollowUp value);

enum class RankAlcoholMode : std::uint8_t { Absolute = 0, OffsetFromAlcoholMax = 1 };
const char* rank_mode_name(RankAlcoholMode value);

struct LocalizedEntry {
  std::string_view key;
  std::string_view en;
};

const std::vector<LocalizedEntry>& localized_text_table();
std::string_view localized_text(std::string_view key);

struct DifficultyCardDef {
  std::string_view card_name; // "Card_Normal" / "Card_Hard"
  Difficulty difficulty = Difficulty::Normal;
  std::string_view title_key;
  std::string_view title_en;
  std::string_view description_key;
  std::string_view description_en;
};

struct FamComboWeightDef {
  int fam_skill_id = 0;
  double multiplier = 1.0;
};

struct HardModifiersDef {
  double fam_alcohol_max_multiplier = 1.5;
  std::vector<FamComboWeightDef> fam_skill_combo_weight_multipliers;
  std::vector<int> fam_skills_ignoring_fam_alcohol_condition;
  std::vector<std::string_view> declared_unserialized_fields;
};

struct DifficultyRulesDef {
  Difficulty default_difficulty = Difficulty::Normal;
  std::string_view heading_key;
  std::string_view heading_en;
  std::vector<DifficultyCardDef> cards;
  HardModifiersDef hard_modifiers;
  int initial_alcohol_max = 14;
  std::vector<int> initial_unlocked_drinks;
  std::vector<std::string_view> declared_unserialized_rule_properties;
};

struct PlayerLevelRow {
  int level = 0;
  int xp_to_this_level = 0;
  int xp_to_this_level_hard = 0;
  int alcohol_max = 0;
  int trick_count = 0;
  int hand_limit = 0;
  int lp = 0;
  int soul_capacity = 0;
  int soul_variety = 0;
};

struct TrickRankDef {
  int skill_id = 0;
  std::string_view asset_name;
  std::string_view name_key;
  std::string_view name_en;
  bool has_required_alcohol = false;
  int required_alcohol = 0;
  RankAlcoholMode rank_mode = RankAlcoholMode::Absolute;
  bool is_special = false;
  bool requires_unopened_glass = false;
  std::vector<int> rank_required_alcohol;
};

struct KeyItemDef {
  std::string_view asset_name; // "DA_KeyItem_Silver" etc.
  std::string_view key_item_id;
  std::string_view name_key;
  std::vector<int> unlock_drinks_on_first_grant;
  int granted_on_fam_defeated_by_skill = 0;
};

struct LevelAdvanceConditionDef {
  bool enabled = false;
  bool require_script_approval = false;
  int required_level_win_count = 0;
  std::vector<std::string_view> required_key_items; // asset names
};

struct KeyItemReturnDef {
  int level_win_count = 0;
  std::vector<std::string_view> key_item_assets;
};

struct GameLevelDef {
  std::string_view name;
  bool has_level_index = false;
  int level_index = 0; // 1-based; DA_GameLevel_01 inferred from order (U15)
  bool level_index_inferred = false;
  bool has_reroll_cost_base = false;
  int reroll_cost_base = 0;
  int rounds_count = 0;
  std::vector<int> round_alcohol_values; // empty for the 99-round level 5
  LevelAdvanceConditionDef advance_condition;
  std::vector<std::string_view> key_items_lost_on_level_start;
  std::vector<KeyItemReturnDef> key_items_returned_on_win;
  bool victory_coin_multiplier_serialized = false;
  std::vector<std::string_view> declared_unserialized_fields;
};

struct EndingDef {
  int ending_id = 0;
  std::string_view script;
  std::string_view name_key;
  std::string_view name_en;
  std::string_view heading_key;
  std::string_view heading_en;
  double fade_seconds = 0.0;
  EndingLayout layout = EndingLayout::Normal;
  bool has_zoom = false;
  double zoom = 0.0;
  double focus_x = 0.0;
  double focus_y = 0.0;
  GrowthFollowUp follow_up = GrowthFollowUp::None;
  std::string_view retry_text_key; // SYS_05BTN_END_020 when ShowGrowthScreen
  bool is_challenge_ending = false;
};

struct AudioCueDef {
  std::string_view name;
  std::string_view where;
  bool found_in_cues = false;
  double duration_s = 0.0;
  bool looping = false;
  std::string_view format;
};

struct ScoringCatalog {
  DifficultyRulesDef difficulty_rules;
  std::vector<PlayerLevelRow> level_table;
  std::vector<TrickRankDef> tricks;
  std::vector<std::string_view> rank_label_keys;
  std::vector<std::string_view> rank_labels;
  std::vector<KeyItemDef> key_items;
  std::vector<GameLevelDef> levels;
  std::vector<EndingDef> endings;
  std::vector<AudioCueDef> audio_cues;
  std::vector<std::string_view> save_scoring_fields;

  const PlayerLevelRow* find_level(int level) const;
  const TrickRankDef* find_trick(int skill_id) const;
  const GameLevelDef* find_level_def(int level_index) const;
  const EndingDef* find_ending(int ending_id) const;
  const KeyItemDef* find_key_item_by_asset(std::string_view asset_name) const;
  const KeyItemDef* find_key_item_by_id(std::string_view key_item_id) const;
  const DifficultyCardDef* find_card(Difficulty difficulty) const;
  const AudioCueDef* find_audio_cue(std::string_view name) const;
};

const ScoringCatalog& default_catalog();

// ---------------------------------------------------------------------------
// Event trace
// ---------------------------------------------------------------------------

enum class EventType : std::uint16_t {
  Unknown = 0,
  DifficultySelected,
  DifficultyPreviewed,
  HardModifierQueried,
  GaugeInitialized,
  GaugeStarted,
  GaugeTickIncremented,
  GaugeFinished,
  GaugeLevelUp,
  GaugeSkippedToEnd,
  BattleXpApplied,
  StatusUpAdded,
  StatusUpEqual,
  StatusUpChanged,
  CoinChangeStarted,
  CoinTickAdvanced,
  CoinChangeFinished,
  DeckBonusDisplayed,
  BoardScoreStepped,
  OverkillEvaluated,
  VictoryCoinEvaluated,
  BattleCoinFlowPlanned,
  EndingResolved,
  LevelAdvanceChecked,
  LevelStartKeyItemsLost,
  KeyItemsReturnedOnWin,
  TrickRankEvaluated,
  KeyItemDrinkUnlocked,
  ChoiceDialogBuilt,
  GrowthTransitionFinished,
};

const char* event_type_name(EventType value);

struct ScoringEvent {
  EventType type = EventType::Unknown;
  std::string_view rule_id;
  Confidence confidence = Confidence::Confirmed;
  int a = 0;
  int b = 0;
  int c = 0;
};

ScoringEvent make_event(EventType type, std::string_view rule_id, int a = 0, int b = 0,
                        int c = 0, Confidence confidence = Confidence::Confirmed);
std::string describe_event(const ScoringEvent& event);
std::string describe_events(const std::vector<ScoringEvent>& events);
// FNV-1a 64-bit digest over (type, rule_id, a, b, c) for deterministic traces.
std::uint64_t hash_event_log(const std::vector<ScoringEvent>& events);

// ---------------------------------------------------------------------------
// Hook payload structs (defined before ScoringHooks)
// ---------------------------------------------------------------------------

struct DifficultyPreview {
  Difficulty difficulty = Difficulty::Normal;
  int level = 0;
  int max_level = 0;
  int effective_total_xp = 0;
  int coin = 0;
  int alcohol_max = 0;
  int lp = 0;
  int initial_hand_count = 0;
  int hand_limit = 0;
  int alcohol_max_bonus = 0;
  int lp_bonus = 0;
  int initial_hand_count_bonus = 0;
  int hand_limit_bonus = 0;
  bool resolved = false;
  std::vector<ScoringEvent> events;
};

struct LevelStatRow {
  std::string_view parameter_name;
  std::string_view display_key;
  int value = 0;
};

struct LevelParamDiff {
  std::string_view parameter_name;
  std::string_view display_key;
  int old_value = 0;
  int new_value = 0;
};

struct DeckBonusInputs {
  int sum_alcohol = 0;
  int special_drink_count = 0;
  int same_alcohol_count = 0;
};

struct VictoryCoinInput {
  int alcohol_score = 0;
  int game_level_index = 1;
  int player_level = 1;
  int overkill_excess = 0;
  Difficulty difficulty = Difficulty::Normal;
  int fam_rule_coin_multiplier = 1;
  bool has_miser_soul = false;
  // fix12a (a16/a31/a47): CalcVictoryCoinReward 0x144ded2b0 reads the live
  // player status object and IsFamOverkill 0x144df26b0 rejects overkill when
  // playerStatus.byte +0x120 != 0 (player busted). Mirrors that byte instead
  // of hardcoding 0 so a BustBoth/T27 both-bust draw never adds the +5*excess
  // overkill bonus.
  bool player_busted = false;
};

struct LevelProgress {
  std::vector<std::string_view> owned_key_items; // asset names e.g. DA_KeyItem_Silver
  int level_win_count = 0;
  bool script_approved = false;
};

// ---------------------------------------------------------------------------
// ScoringHooks: every untraced native method / hypothesis is replaceable here.
// Default behaviour (when a hook is empty) is always the documented reference
// implementation, never presented as confirmed native code.
// ---------------------------------------------------------------------------

struct ScoringHooks {
  // U01 / H1: cumulative XP table. Empty => prefix-sum reference.
  std::function<std::vector<int>(Difficulty)> cumulative_xp_table;

  // U02 / H2: max player level (MaxPlayerLevelOverride is un-serialized).
  // Empty => 20.
  std::function<int(const ScoringCatalog&, Difficulty)> max_player_level;

  // U03 / H3: AddBattleXP and HardModifiers.XPMultiplier.
  // xp_multiplier receives the reference multiplier 1.0.
  std::function<double(Difficulty, double reference)> xp_multiplier;
  // battle_xp_grant receives (run_alcohol_consumed, difficulty,
  // reference_xp_after_multiplier) and returns the granted XP.
  std::function<int(int run_alcohol_consumed, Difficulty, int reference_xp)> battle_xp_grant;

  // U04 / H4: GetLevelParams / GetLevelUpParamDiff native row contents.
  std::function<std::vector<LevelStatRow>(int level, const ScoringCatalog&)> level_params;
  std::function<std::vector<LevelParamDiff>(int old_level, int new_level,
                                            const ScoringCatalog&)>
      level_up_param_diff;
  // DisplayName key for a raw parameter_name ("AlcoholMax", ...). Empty => "".
  std::function<std::string_view(std::string_view parameter_name)> level_param_display_key;

  // U05 / H5: LP column interpretation. Receives the table row and raw LP.
  std::function<int(const PlayerLevelRow& row, int raw_lp)> resolve_lp;

  // U06: BCS_DifficultySelectDialog preview population.
  std::function<DifficultyPreview(Difficulty, const ScoringCatalog&)> difficulty_preview;

  // U07 / H6: value of one of the 7 un-serialized HardModifiers fields. nullopt
  // means unresolved.
  std::function<std::optional<double>(std::string_view field)> hard_modifier_value;

  // U08 / H7: CalcVictoryCoinReward. nullopt means unresolved.
  std::function<std::optional<int>(const VictoryCoinInput&)> victory_coin_reward;

  // U09 / H8: CalcDrinkDeckBonus OutBonusResult.
  std::function<int(const DeckBonusInputs&)> deck_bonus_result;

  // U10 / H9: FamOverkill predicate. Receives the reference answer.
  std::function<bool(int intoxication, int alcohol_max, bool reference)> overkill_predicate;

  // U12: WB_Coin timer tick clamp. Receives the reference next value.
  std::function<int(int current, int goal, int step, int reference)> coin_tick;

  // U13: WB_MainGame_Board_Score CountUpPlayRate. Receives reference 1.0.
  std::function<double(int previous_alcohol, int current_alcohol, double reference)>
      board_play_rate;

  // U16: BCS_GrowthScreenWidget.ResolveRetryButtonText. Receives override key
  // (empty when none) and the literal default SYS_05BTN_TTL_000; returns key.
  std::function<std::string_view(std::string_view override_key, std::string_view default_key)>
      resolve_retry_text;

  // U18: BCS_NumberDisplayLibrary.MakeSignedNumberText / change label format.
  std::function<std::string(int value)> format_signed_number;

  // U19: GameLevel AdvanceCondition semantics. Receives reference conjunction.
  std::function<bool(const GameLevelDef&, const LevelProgress&, bool reference)>
      level_advance;

  // U20: trick rank thresholds and active-rank selection.
  std::function<std::vector<int>(const TrickRankDef&, int alcohol_max)>
      trick_rank_thresholds;
  std::function<int(const TrickRankDef&, int intoxication, const std::vector<int>& thresholds,
                    int reference_rank)>
      trick_rank;

  // U21: coin gain multipliers (Fam rule x2/x3, Miser soul, CoinGainedMultiplier).
  std::function<int(int base_coins, const VictoryCoinInput&)> apply_coin_multipliers;
};

// ---------------------------------------------------------------------------
// Difficulty selection and modifiers
// ---------------------------------------------------------------------------

struct DifficultySelection {
  Difficulty difficulty = Difficulty::Normal;
  bool from_card = false;
  int card_index = -1;
  bool valid_argument = false; // raw enum value was 0 or 1
  std::vector<ScoringEvent> events;
};

DifficultySelection select_difficulty(int raw_difficulty);
DifficultySelection select_difficulty_card(int card_index);

struct HardModifierInfo {
  std::string_view name;
  bool serialized = false;
  bool scalar_value_known = false;
  double scalar_value = 0.0;
  std::string_view note;
};

std::vector<HardModifierInfo> hard_modifier_table();
std::optional<double> hard_modifier_value(std::string_view name, const ScoringHooks& hooks = {});
bool is_declared_unserialized_rule_property(std::string_view name);
bool is_declared_unserialized_hard_modifier(std::string_view name);
std::vector<std::string_view> declared_coin_multiplier_fields();

// ---------------------------------------------------------------------------
// XP table, level lookup, battle XP and level-stat rows
// ---------------------------------------------------------------------------

std::vector<int> raw_xp_column(Difficulty difficulty);
// H1 reference: prefix sums of XPToThisLevel / XPToThisLevelHard (20 entries).
std::vector<int> reference_cumulative_xp_table(Difficulty difficulty);
int reference_max_total_xp(Difficulty difficulty);
std::vector<int> resolve_cumulative_xp_table(Difficulty difficulty,
                                             const ScoringHooks& hooks = ScoringHooks{});
bool cumulative_xp_is_hypothesis(const ScoringHooks& hooks = ScoringHooks{});
int max_player_level(const ScoringCatalog& catalog, Difficulty difficulty,
                     const ScoringHooks& hooks = ScoringHooks{});
int player_level_for_total_xp(Difficulty difficulty, int total_xp,
                              const ScoringHooks& hooks = ScoringHooks{});

struct BattleXpResult {
  int run_alcohol_consumed = 0;
  Difficulty difficulty = Difficulty::Normal;
  double xp_multiplier = 1.0;
  bool multiplier_resolved = false;
  int xp_granted = 0;
  int total_xp_before = 0;
  int total_xp_after = 0;
  int level_before = 1;
  int level_after = 1;
  bool grant_resolved = false; // U03: AddBattleXP native semantics not traced
  std::vector<ScoringEvent> events;
};

BattleXpResult apply_battle_xp(int run_alcohol_consumed, Difficulty difficulty,
                               int total_xp_before, const ScoringHooks& hooks = ScoringHooks{});

std::vector<LevelStatRow> level_stat_rows(const ScoringCatalog& catalog, int level,
                                          const ScoringHooks& hooks = ScoringHooks{});
std::vector<LevelParamDiff> level_up_param_diff(const ScoringCatalog& catalog, int old_level,
                                                int new_level,
                                                const ScoringHooks& hooks = ScoringHooks{});

struct LpResolution {
  int level = 0;
  int raw_lp = 0;
  int value = 0;
  bool resolved = false; // U05: LP column vs base lives not traced
};

LpResolution resolve_level_lp(const ScoringCatalog& catalog, int level,
                              const ScoringHooks& hooks = ScoringHooks{});

DifficultyPreview preview_difficulty(const ScoringCatalog& catalog, Difficulty difficulty,
                                     const ScoringHooks& hooks = ScoringHooks{});

// ---------------------------------------------------------------------------
// WB_GameOver_Gauge simulation (0.05 s tick, +1 XP per tick, level-up check)
// ---------------------------------------------------------------------------

struct GaugeTextState {
  int current_level = 0;
  int current_xp = 0;
  int target_total_xp = 0;
  int target_player_level = 0;
  int max_level = 20;
  int next_xp = 0;
  int within_xp = 0;
  int display_xp = 0;
  double progress = 0.0;
  bool timer_active = false;
  bool on_finish_bound = false;
  bool on_level_up_bound = false;
  bool loop_se_active = false;
};

struct GaugeStartOutcome {
  bool timer_started = false;
  bool loop_se_started = false;
  bool on_finish_bound = false;
  bool on_level_up_bound = false;
  double timer_interval_seconds = 0.05;
  std::vector<ScoringEvent> events;
};

struct GaugeTickOutcome {
  bool timer_was_active = false;
  bool incremented_xp = false;
  bool finished_update = false;
  bool cleared_timer = false;
  bool stopped_loop_se = false;
  bool played_stop_se = false;
  bool leveled_up = false;
  int old_level = 0;
  int new_level = 0;
  bool played_levelup_animation = false;
  double levelup_animation_seconds = 0.0;
  bool played_levelup_se = false;
  bool played_levelcountup_se = false;
  std::vector<ScoringEvent> events;
};

class GrowthGauge {
 public:
  GrowthGauge(const ScoringCatalog& catalog, Difficulty difficulty, int current_xp,
              int current_level, const ScoringHooks& hooks = ScoringHooks{});

  // SetXPTableDifficulty: reload NeedTotalXPList, recompute text.
  void set_xp_table_difficulty(Difficulty difficulty,
                               const ScoringHooks& hooks = ScoringHooks{});
  // Target values read by GetTotalXP()/GetPlayerLevel() in Tick/SkipToEnd.
  void set_target_progress(int total_xp, int player_level);
  // Init(CurrentXP, CurrentLevel) writes the animating values.
  void init(int current_xp, int current_level);

  GaugeStartOutcome start_update();
  GaugeTickOutcome tick();
  GaugeTickOutcome skip_to_end();

  GaugeTextState state() const;
  const std::vector<int>& need_total_xp() const { return need_total_xp_; }
  Difficulty difficulty() const { return difficulty_; }
  bool cumulative_table_hypothesis() const { return cumulative_hypothesis_; }
  int max_level() const { return max_level_; }

 private:
  void update_next_xp();
  void update_text();
  bool level_up_check(GaugeTickOutcome& outcome);

  const ScoringCatalog* catalog_ = nullptr;
  Difficulty difficulty_ = Difficulty::Normal;
  std::vector<int> need_total_xp_;
  bool cumulative_hypothesis_ = false;
  int max_level_ = 20;
  int current_level_ = 0;
  int current_xp_ = 0;
  int target_total_xp_ = 0;
  int target_player_level_ = 0;
  int next_xp_ = 0;
  int within_xp_ = 0;
  int display_xp_ = 0;
  double progress_ = 0.0;
  bool timer_active_ = false;
  bool on_finish_bound_ = false;
  bool on_level_up_bound_ = false;
  bool loop_se_active_ = false;
};

// ---------------------------------------------------------------------------
// WB_GameOver / WB_GameOver_StatusUp / growth screen models
// ---------------------------------------------------------------------------

struct StatusUpUpdate {
  bool equal = false;
  bool arrow_visible = false;
  bool new_visible = false;
  bool skip_stat_up_se = false;
  bool play_fade_in = true;
  std::vector<ScoringEvent> events;
};

StatusUpUpdate evaluate_status_up_update(int old_value, int new_value);

struct StatusUpItem {
  std::string category;
  int old_value = 0;
  int new_value = 0;
  bool arrow_visible = false;
  bool new_visible = false;
};

class GrowthStatusList {
 public:
  // Add Status Up Item: map dedupes by category text; existing widget is
  // updated in place via Update(OldValue, NewValue).
  StatusUpUpdate add_or_update(std::string_view category, int old_value, int new_value);
  const std::vector<StatusUpItem>& items() const { return items_; }
  const StatusUpItem* find(std::string_view category) const;

 private:
  std::vector<StatusUpItem> items_;
};

std::string_view display_growth_name_key(std::string_view reward_class);
std::string display_growth_name(std::string_view reward_class);

struct ChoiceDialogModel {
  std::string left_text_key = "SYS_05BTN_END_000";
  std::string left_text_en = "Title Screen";
  std::string right_text_key = "SYS_05BTN_TTL_000";
  std::string right_text_en = "New Game";
  // p07 U16: WB_GameOver constructs WB_Choise with UseMoney=false.
  bool use_money = false;
  // p07 U16: ResolveRetryButtonText hide byte +0x340 -> empty right label.
  bool hide_retry_button = false;
  // True when the retry label was resolved by recovered logic/hook (default).
  bool retry_text_resolved = false;
  std::vector<ScoringEvent> events;
};

ChoiceDialogModel build_choice_dialog(const ScoringCatalog& catalog,
                                      std::string_view retry_text_override_key = "",
                                      const ScoringHooks& hooks = ScoringHooks{},
                                      bool hide_retry_button = false);

struct ResultScreenLayout {
  bool b_play_fade_in = true;
  bool challenge_choice_only = false;
  bool growth_controls_hidden = false; // VerticalBox_67 + SkipButton Collapsed
  bool skip_button_available = false;
  bool skip_growth_calls_gauge_skip_to_end = true;
  double init_delay_seconds = 0.2;
  double fade_out_choice_seconds = 0.5;
  double fade_out_delay_seconds = 0.6;
  std::string_view retry_map = "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame";
  std::string_view title_map = "/Game/Bacchus/Maps/Boot.Boot";
  std::string_view title_option = "From=Menu?";
  std::string_view gauge_label_key = "SYS_05BTN_MNU_015";
};

ResultScreenLayout result_screen_layout(bool challenge_choice_only);

struct GrowthScreenPlan {
  bool init_gauge = true;
  bool populate_level_params = true;
  bool call_add_battle_xp = true;
  bool start_gauge_update = true;
  bool bind_finish_and_levelup = true;
  bool async_save_data = true;
  bool skip_button_reset = true;
  bool show_choice_on_finish = true;
  bool is_level_up_only_native = true; // U16: IsLevelUpOnly native, default false
};

const GrowthScreenPlan& growth_screen_plan();

// ---------------------------------------------------------------------------
// Endings
// ---------------------------------------------------------------------------

struct EndingPresentation {
  const EndingDef* ending = nullptr;
  bool show_growth_screen = false;
  bool growth_left_only = false;
  std::string_view growth_retry_text_key; // SYS_05BTN_END_020 or empty
  bool growth_command_none = false;       // ending ID 1 runs on game over
  std::vector<ScoringEvent> events;
};

EndingPresentation resolve_ending_presentation(const ScoringCatalog& catalog, int ending_id);

// ---------------------------------------------------------------------------
// WB_Coin and coin reward/flow
// ---------------------------------------------------------------------------

int coin_change_step(int old_coin, int new_coin);

struct CoinChangePlan {
  int old_coin = 0;
  int new_coin = 0;
  bool is_lose = false;
  int step = 1;
  bool widget_visible = true;
  bool plays_gain_coins_se = false;
  bool plays_lose_coins_se = false;
  std::string_view selected_se_name;
  bool play_show_change_value = true;
  double timer_interval_seconds = 0.02;
  int label_diff = 0;
  std::string change_label; // reference formatting (U18 for zero/negative nuances)
  std::vector<ScoringEvent> events;
};

CoinChangePlan plan_coin_change(int old_coin, int new_coin, bool widget_visible = true,
                                const ScoringHooks& hooks = ScoringHooks{});

// Reference tick: move Current toward Goal by Step without overshooting (U12).
int coin_tick_reference(int current, int goal, int step);

struct CoinTickOutcome {
  int current = 0;
  int goal = 0;
  bool plays_update_animation = false;
  bool finished = false;
  bool timer_cleared = false;
  bool calls_end = false;
  bool wait_end_count_timer = false;
  bool end_replays_in_pingpong = false; // confirmed bytecode: In PingPong 2x
  double end_playback_speed = 2.0;
  bool end_uses_out_animation = false; // Out_INST exists but is unreferenced
  std::vector<ScoringEvent> events;
};

class CoinAnimator {
 public:
  CoinAnimator(int initial_coin, bool widget_visible = true,
               bool wait_end_count_timer = false);

  CoinChangePlan begin_change(int new_coin, const ScoringHooks& hooks = ScoringHooks{});
  CoinTickOutcome tick(const ScoringHooks& hooks = ScoringHooks{});
  void end();

  int current_coin() const { return current_; }
  int goal_coin() const { return goal_; }
  int step() const { return step_; }
  bool timer_active() const { return timer_active_; }
  bool visible() const { return visible_; }

 private:
  int current_ = 0;
  int goal_ = 0;
  int step_ = 1;
  bool visible_ = true;
  bool wait_end_count_timer_ = false;
  bool timer_active_ = false;
};

std::string reference_signed_number_text(int value);

struct VictoryCoinReward {
  VictoryCoinInput input;
  bool resolved = false;
  int coins_before_multipliers = 0;
  int coins = 0;
  bool multipliers_applied = false;
  std::string_view unresolved_id = "U08";
  std::vector<ScoringEvent> events;
};

VictoryCoinReward evaluate_victory_coin_reward(const VictoryCoinInput& input,
                                               const ScoringHooks& hooks = ScoringHooks{});

struct BattleCoinFlowPlan {
  std::string_view script_name;
  bool known_script = false;
  bool runs_add_coin_battle_win = false; // unresolved BP_ChobiCommand_AddCoinBattleWin_C
  bool runs_hide_coin_ui = false;
  // Decoded HideCoinUI command occurrence count. CS_EVENT_010_00 executes
  // BP_ChobiCommand_HideCoinUI_C twice on its top-level path (export 35 at
  // event_scripts exec index 20 and export 36 at index 41); CS_Battle_Win
  // (export 126 @53), CS_Battle_Draw (export 27 @30) and the search key
  // scripts execute it once. The boolean above stays for legacy callers.
  int hide_coin_ui_count = 0;
  // Decoded HideCoinUI occurrences that run AFTER HideOverkillBonus in the
  // original top-level execution order. CS_EVENT_010_00: HideCoinUI @20 ->
  // HideOverkillBonus @21 -> HideCoinUI @41 (export 36), so 1 of its 2
  // occurrences follows HideOverkillBonus; CS_Battle_Win (@53 -> @54),
  // CS_Battle_Draw (@30; no HideOverkillBonus) and the search key scripts
  // keep 0. The remaining occurrences run before HideOverkillBonus.
  int hide_coin_ui_after_overkill_count = 0;
  bool runs_restart_main_game = false;
  bool runs_start_search_mode = false;
  bool start_search_mode_win = false;
  bool direct_script_coin_amount = false;
  int direct_coin_amount = 0; // CS_Search_Rabbit AddCoin 50
  // Decoded top-level result-script commands: ShowOverkillBonus is nested
  // behind the recovered FamOverkill If (CS_Battle_Win If_0/If_9,
  // CS_EVENT_010_00 If_1, CS_EVENT_110_00 ShowOverkillBonus_0); HideOverkillBonus
  // is a separate unconditional top-level command (CS_Battle_Win #54,
  // CS_EVENT_010_00 #21; absent from CS_EVENT_110_00), so it has its own flag.
  bool runs_show_overkill_bonus = false;
  // Decoded CS_EVENT_110_00 places both ShowOverkillBonus_0 (export 17,
  // exec @39) and BP_ChobiCommand_AddCoinBattleWin_C_0 (export 28, exec @40)
  // inside the FamOverkill branch: If_1 (export 75) -> Jump_0 to Label_2
  // "オーバーキルの嘔吐", while the false path reaches Jump_1 -> Label_3
  // and skips both commands. CS_Battle_Win (@26) and CS_EVENT_010_00 (@8)
  // keep AddCoinBattleWin at top level (outside their FamOverkill If), so
  // only CS_EVENT_110_00 sets this gate.
  bool add_coin_battle_win_requires_overkill = false;
  bool runs_hide_overkill_bonus = false;
  bool runs_show_level_up = false;
  bool coin_award_unresolved = true;
  std::vector<ScoringEvent> events;
};

BattleCoinFlowPlan plan_battle_coin_flow(std::string_view script_name,
                                         const ScoringHooks& hooks = ScoringHooks{});

// Applies the decoded FamOverkill gate for AddCoinBattleWin: unconditional
// for CS_Battle_Win / CS_EVENT_010_00 / CS_Battle_Draw, only when
// overkill_excess > 0 for CS_EVENT_110_00.
bool battle_coin_flow_runs_add_coin(const BattleCoinFlowPlan& plan, int overkill_excess);

// ---------------------------------------------------------------------------
// WB_MainGame_DrinkDeckBonus and WB_OverkillBonus
// ---------------------------------------------------------------------------

struct DeckBonusDisplay {
  DeckBonusInputs inputs;
  std::string_view basic_label_key = "SYS_05BTN_ING_011";
  std::string_view basic_label_en = "Base Score";
  int basic_count = 0;
  std::string basic_line;
  std::string_view special_label_key = "SYS_05BTN_ING_013";
  std::string_view special_label_en = "House Special";
  int special_count = 0; // OutSpecialDrinkCount * 5
  std::string special_line;
  std::string_view type_label_key = "SYS_05BTN_ING_012";
  std::string_view type_label_en = "Type Bonus";
  bool same_alcohol_count_valid = true;
  std::string type_bonus_text; // "0"/"0"/"x 1.5"/"x 2"
  double type_multiplier = 0.0;
  bool type_multiplier_known = false;
  std::string same_alcohol_line;
  std::string_view heading_key = "SYS_05BTN_ING_010";
  std::string_view heading_en = "Challenge Bonus";
  bool bonus_resolved = false; // U09: OutBonusResult native
  int bonus_result = 0;
  std::string bonus_text; // populated when resolved (signed number text)
  bool plays_challenge_bonus_se = false; // same_alcohol_count == 3
  bool plays_open_info_panel_se = true;
  bool plays_fade_in = true;
  std::vector<ScoringEvent> events;
};

std::string_view type_bonus_text_for_count(int same_alcohol_count, double* multiplier = nullptr,
                                           bool* known = nullptr);
DeckBonusDisplay build_deck_bonus_display(const DeckBonusInputs& inputs,
                                          const ScoringHooks& hooks = ScoringHooks{});

struct OverkillEvaluation {
  int intoxication = 0;
  int alcohol_max = 0;
  int excess = 0;
  int reference_margin = 10; // SYS_01RUL_14_01 "+10"; strictness U10
  bool overkill = false;
  bool resolved = false;
  std::string_view widget_text_key = "SYS_05BTN_ING_070";
  std::vector<ScoringEvent> events;
};

// Legacy form (player not busted). Kept for existing callers.
OverkillEvaluation evaluate_overkill(int intoxication, int alcohol_max,
                                     const ScoringHooks& hooks = ScoringHooks{});
// fix12a (a16/a31/a47): IsFamOverkill 0x144df26b0 additionally requires
// playerStatus.byte +0x120 == 0 (player not busted); pass true when the
// player busted in the same Cheer (BustBoth/T27) so overkill is excluded.
OverkillEvaluation evaluate_overkill(int intoxication, int alcohol_max,
                                     bool player_busted,
                                     const ScoringHooks& hooks = ScoringHooks{});

// ---------------------------------------------------------------------------
// WB_MainGame_Board_Score
// ---------------------------------------------------------------------------

struct BoardScoreStep {
  int index = 1; // CountUpCount passed to SoundCue Index
  int value = 0;
  bool is_up = true;
  std::string_view sound_cue; // SC_MainGame_Board_Count_Up / _Down
};

struct BoardScoreCountPlan {
  int previous = 0;
  int current = 0;
  int length = 0; // abs(current - previous)
  std::vector<BoardScoreStep> steps;
  double play_rate = 1.0;
  bool play_rate_resolved = false; // U13
  std::vector<ScoringEvent> events;
};

BoardScoreCountPlan plan_board_score_count(int previous, int current,
                                           const ScoringHooks& hooks = ScoringHooks{});

// ---------------------------------------------------------------------------
// Progression, unlocks and level advance conditions
// ---------------------------------------------------------------------------

const std::vector<int>& initial_unlocked_drinks(const ScoringCatalog& catalog);
std::vector<int> key_item_drink_unlocks(const ScoringCatalog& catalog,
                                        std::string_view key_item_asset, bool first_grant);

struct UnlockResult {
  std::vector<int> newly_unlocked;
  std::vector<int> unlocked_after;
  std::vector<ScoringEvent> events;
};

UnlockResult unlock_drinks_with_key_item(const ScoringCatalog& catalog,
                                         std::string_view key_item_asset, bool first_grant,
                                         std::vector<int> currently_unlocked);

struct LevelAdvanceDecision {
  int level_index = 0;
  bool level_found = false;
  bool condition_enabled = false;
  bool conditions_satisfied = false;
  bool has_next_level = false;
  bool can_advance = false;
  bool at_max_level = false;
  bool missing_key_items = false;
  bool insufficient_level_wins = false;
  bool script_approval_missing = false;
  bool resolved = false; // U19 reference conjunction
  std::vector<std::string_view> missing_key_item_assets;
  std::vector<std::string_view> missing_requirements;
  std::vector<ScoringEvent> events;
};

LevelAdvanceDecision check_level_advance(const ScoringCatalog& catalog, int level_index,
                                         const LevelProgress& progress,
                                         const ScoringHooks& hooks = ScoringHooks{});

struct KeyItemTransitionResult {
  std::vector<std::string_view> owned_after;
  std::vector<std::string_view> changed_items;
  std::vector<ScoringEvent> events;
};

KeyItemTransitionResult apply_level_start_key_items(const ScoringCatalog& catalog, int level_index,
                                                    std::vector<std::string_view> owned);
KeyItemTransitionResult key_items_returned_on_win(const ScoringCatalog& catalog, int level_index,
                                                  int level_win_count,
                                                  std::vector<std::string_view> owned);

// ---------------------------------------------------------------------------
// Trick rank thresholds (DT rank data from skill_items.json)
// ---------------------------------------------------------------------------

struct RankThresholdResult {
  int skill_id = 0;
  std::vector<int> thresholds;
  bool offset_mode = false;
  bool resolved = false; // U20
  std::vector<ScoringEvent> events;
};

RankThresholdResult trick_rank_thresholds(int skill_id, int alcohol_max,
                                          const ScoringCatalog& catalog = default_catalog(),
                                          const ScoringHooks& hooks = ScoringHooks{});

struct TrickRankResult {
  int skill_id = 0;
  int rank = -1; // 0..3 => Lv.1..Lv.MAX; -1 below first threshold
  int required_threshold = 0;
  std::vector<int> thresholds;
  bool resolved = false; // U20
  std::vector<ScoringEvent> events;
};

TrickRankResult evaluate_trick_rank(int skill_id, int intoxication, int alcohol_max,
                                    const ScoringCatalog& catalog = default_catalog(),
                                    const ScoringHooks& hooks = ScoringHooks{});

std::string format_required_intoxication_text(int required_value);
std::string format_required_intoxication_text(int required_value,
                                              const ScoringCatalog& catalog);

// ---------------------------------------------------------------------------
// End-to-end growth/game-over transition simulation
// ---------------------------------------------------------------------------

struct GrowthTransitionInput {
  Difficulty difficulty = Difficulty::Normal;
  int total_xp_before = 0;
  int player_level_before = 1;
  int run_alcohol_consumed = 0;
  bool skip = false;
  bool challenge_choice_only = false;
  std::string retry_text_override_key;
  // p07 U16: ResolveRetryButtonText hide byte (+0x340) -> empty right label.
  bool hide_retry_button = false;
  int max_ticks = 100000;
};

struct GrowthTransitionResult {
  bool ok = false;
  std::string error;
  BattleXpResult battle_xp;
  GaugeTextState gauge_after;
  int ticks_executed = 0;
  bool finished = false;
  std::vector<LevelParamDiff> level_up_diffs;
  std::vector<StatusUpItem> status_items;
  ChoiceDialogModel choice;
  ResultScreenLayout layout;
  std::vector<ScoringEvent> events;
};

GrowthTransitionResult simulate_growth_transition(const ScoringCatalog& catalog,
                                                  const GrowthTransitionInput& input,
                                                  const ScoringHooks& hooks = ScoringHooks{});

} // namespace dg::gameplay::scoring
