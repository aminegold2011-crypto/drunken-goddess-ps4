// Recovered scoring / difficulty / rank / result-flow runtime (p16 / p07).
//
// Port of tools/gameplay/p07_scoring_model.py: every function below maps 1:1
// to a shipping-executable implementation VA documented in
// analysis/gameplay/scoring_recovered.json and docs/gameplay/scoring_recovered.md.
// Binary32 operands are emulated in double via f32() where the native code uses
// SSE single precision (movss/mulss/subss/addss/cvtss2si).  Integer wrap points
// model the x86 int32/int64 behaviour explicitly.  Nothing here is guessed:
// items the exe does not settle remain listed in the p07 blocker dossier.
//
// The vector adapter for the 440 committed vectors lives in
// gameplay/scoring_vector_runner.h and builds on this API.
#pragma once

#include "gameplay/data/json.h"

#include <array>
#include <cstdint>
#include <map>
#include <string>
#include <utility>
#include <vector>

namespace dg::gameplay::scoring::recovered {

using data::JsonValue;

// ---------------------------------------------------------------------------
// Binary32 / x86 integer helpers
// ---------------------------------------------------------------------------

// Round x to IEEE-754 binary32 (SSE single precision).  The result is kept in a
// double holding the exact binary32 value, matching Python's struct.unpack f32.
double f32(double x);
// f32(x) with non-finite or negative values replaced by 1.0.
double f32_finite_nonneg_or_one(double x);
// roundpd imm=1 + clamp [0, INT_MAX] + cvttsd2si; NaN/<=0 -> 0.
int floor_clamp_i32(double x);
int clamp_i32(long long x);
// Two's-complement wrap.
int s32(long long x);
long long s64(long long x);
// cvtss2si with round-to-nearest-even (ties to even), returned as long long.
long long round_half_even_f32(double x);
// cvttsd2si out-of-range -> INT_MIN, truncate toward zero otherwise.
int trunc_i32_from_double(double x);
// Arithmetic shift right (floor division by 2^n).
int sar32(int x, int n);
long long sar64(long long x, int n);

// ---------------------------------------------------------------------------
// Recovered metadata constants (generated from p07 via gen_scoring_recovered_data.py)
// ---------------------------------------------------------------------------

const JsonValue& rows_json();
const JsonValue& skills_json();
const JsonValue& normalized_levels_json();
const JsonValue& rule_asset_json();
const JsonValue& rule_cdo_defaults_json();
const JsonValue& default_modifiers_json();
const JsonValue& modifier_float_offsets_json();
const JsonValue& modifier_rule_offsets_json();
const JsonValue& default_modifiers_offsets_json();
const JsonValue& level_param_descriptors_json();
const JsonValue& overkill_widget_defaults_json();
const JsonValue& result_flow_json();
const JsonValue& data_source_sha256_json();
const char* shipping_exe_sha256();
long long shipping_exe_size();
int game_level_victory_coin_multiplier_offset();
int game_level_victory_coin_multiplier_fallback();

// ---------------------------------------------------------------------------
// Rule / data tables
// ---------------------------------------------------------------------------

// BCS_MainGameRuleDataAsset values needed by scoring.  Offset keys are byte
// offsets from the rule object (RULE_CDO_DEFAULTS + serialized overrides).
struct Rule {
  std::map<int, double> values;
  std::map<std::string, double> float_modifiers;

  Rule();
  explicit Rule(const JsonValue& overrides);

  bool has(int offset) const;
  long long i32(int offset) const;
  double f(int offset) const;
  long long max_coins() const;
  long long overkill_margin() const;
  long long overkill_coin_per_alcohol() const;
  long long max_alcohol_max() const;
  long long max_player_level_override() const;
  long long initial_alcohol_max() const;
  long long game_level_count() const;
  double xp_multiplier() const;
};

struct PlayerLevelRow {
  long long xp_to_this_level = 0;
  long long xp_to_this_level_hard = 0;
  long long alcohol_max = 0;
  long long trick_count = 0;
  long long hand_limit = 0;
  long long lp = 0;
  long long soul_capacity = 0;
  long long soul_variety = 0;
};

PlayerLevelRow parse_level_row(const JsonValue& obj);
std::vector<PlayerLevelRow> parse_level_rows(const JsonValue& array);
const std::vector<PlayerLevelRow>& default_level_rows();

struct SkillItem {
  std::string asset;
  long long skill_item_id = 0;
  long long required_alcohol = 0;
  std::vector<long long> rank_required_alcohol;
  bool rank_required_alcohol_percent = false;
  int mode = 0;
  std::string mode_name;
};

int parse_rank_mode(const JsonValue* value);
SkillItem parse_skill_item(const JsonValue& obj);
const SkillItem* default_skill_item(int skill_id);
const std::vector<SkillItem>& default_skill_items();

struct AdvanceCondition {
  bool enabled = false;
  bool require_script_approval = false;
  long long required_level_win_count = 0;
  std::vector<std::string> required_key_items;
};

struct KeyItemsReturnedEntry {
  long long level_win_count = 0;
  std::vector<std::string> key_items;
};

struct RoundData {
  long long internal_level = 0;
  long long fam_table_level = 0;
  long long fam_alcohol_max = 0;
  long long reroll_cost_base_override = 0;
};

struct GameLevelAsset {
  std::string name;
  long long level_index = 1;
  bool has_victory_coin_multiplier = false;
  long long victory_coin_multiplier = 0;
  AdvanceCondition advance_condition;
  std::vector<std::pair<long long, long long>> challenge_skip_options;
  std::vector<std::string> key_items_lost_on_level_start;
  std::vector<KeyItemsReturnedEntry> key_items_returned_on_win;
  std::vector<RoundData> rounds;
};

GameLevelAsset parse_game_level_normalized(const JsonValue& obj);
const std::vector<GameLevelAsset>& default_levels();

// ---------------------------------------------------------------------------
// Mutable state slices
// ---------------------------------------------------------------------------

struct PlayerState {
  long long total_xp = 0;
  long long level = 1;
  long long coin = 300;
  long long lp = 0;
  long long max_lp = 0;
  long long alcohol_max = 0;
  long long trick_count = 0;
  long long hand_limit = 0;
  long long soul_capacity = 0;
  long long soul_variety = 0;
  long long difficulty = 0;
  long long current_game_level = 1;
  long long run_alcohol_consumed = 0;
  long long broadcast_flag = 0;
  std::vector<JsonValue> events;

  JsonValue as_json() const;  // excludes events (model PlayerState.as_dict)
};

struct SearchState {
  std::vector<std::string> owned;
  std::vector<std::string> ever;
  std::vector<std::string> pending;
  bool script_approval = false;
  std::vector<std::string> known_keys;
  std::vector<std::string> events;
};

struct GameProgress {
  long long current_level = 1;
  long long win_count = 0;
  long long round_index = 0;
  long long cleared_round = 0;
  long long skip_resource = 0;
  bool disable_auto_advance = false;
  long long pending_win = 0;
  bool pending_flag = false;
  long long retry_continue_level = 0;
  long long challenge_bgm_level = 0;
  long long upcoming_level_hint = 0;
  bool level_advanced_this_start = false;
  std::map<long long, long long> round_wins;
  std::vector<std::string> events;

  JsonValue to_json() const;  // model _prog_dict
};

// ---------------------------------------------------------------------------
// Level / XP functions (BCS_PlayerProgressSubsystem)
// ---------------------------------------------------------------------------

// rows == nullptr models the missing DataTable (Python None).
const PlayerLevelRow* get_level_row(const std::vector<PlayerLevelRow>* rows,
                                    long long level);
long long max_player_level(const std::vector<PlayerLevelRow>* rows,
                           const Rule* rule);
std::vector<long long> get_cumulative_xp_table(
    const std::vector<PlayerLevelRow>* rows, long long difficulty,
    const Rule* rule);
long long effective_total_xp(long long total_xp, long long difficulty,
                             const Rule* rule);
long long calc_level_for_xp(long long xp, long long difficulty,
                            const std::vector<PlayerLevelRow>* rows,
                            const Rule* rule);
void apply_level_row(PlayerState& state, const PlayerLevelRow& row,
                     const Rule* rule);
JsonValue make_level_params_from_row(const PlayerLevelRow& row);
JsonValue make_level_up_param_diff(const PlayerLevelRow& old_row,
                                   const PlayerLevelRow& new_row);

struct BattleXpResult {
  long long total_xp = 0;
  bool has_effective_xp = false;
  long long effective_xp = 0;
  long long level = 1;
  bool leveled_up = false;
  JsonValue level_up_params;
  JsonValue to_json() const;
};

BattleXpResult add_battle_xp(PlayerState& state, long long amount,
                             const std::vector<PlayerLevelRow>* rows,
                             const Rule* rule, bool has_difficulty_arg = false,
                             long long difficulty_arg = 0);
std::array<long long, 12> get_difficulty_preview(
    const PlayerState& state, long long difficulty,
    const std::vector<PlayerLevelRow>* rows, const Rule* rule);

// ---------------------------------------------------------------------------
// Coin / reward functions
// ---------------------------------------------------------------------------

int add_coin(PlayerState& state, long long delta, const Rule* rule,
             bool broadcast_gain = true);
int set_coin(PlayerState& state, long long value, const Rule* rule);
long long get_excess_alcohol(const JsonValue* fam);
bool is_fam_overkill(const JsonValue* fam, const JsonValue* player_status,
                     const Rule* rule);
long long apply_coin_gained_multiplier(long long reward, double mult_a,
                                       double mult_b);

struct VictoryCoinReward {
  long long multiplier = 2;
  long long alcohol_sum = 0;
  long long base = 0;
  bool overkill = false;
  long long pre_multiplier_reward = 0;
  long long reward = 0;
  JsonValue to_json() const;
};

VictoryCoinReward calc_victory_coin_reward(
    const JsonValue* fam, const JsonValue* player,
    const JsonValue* level_multiplier, const Rule* rule, double mult_a = 1.0,
    double mult_b = 1.0, const JsonValue* player_status = nullptr);

struct DrinkDeckBonus {
  long long sum_alcohol = 0;
  long long special_count = 0;
  long long same_alcohol_count = 0;
  long long bonus = 0;
  JsonValue to_json() const;
};

DrinkDeckBonus calc_drink_deck_bonus(const JsonValue& components,
                                     double mult_a = 1.0,
                                     double mult_b = 1.0);
// U18: sign ('+'/'-') + optional ' ' + FText::AsNumber(abs(value)) under the
// default culture's FNumberFormattingOptions::Default (UseGrouping=1), i.e.
// ',' inserted every 3 digits for |value| >= 1000 (e.g. 1234 -> "+1,234").
std::string make_signed_number_text(long long value, bool leading_space);

// ---------------------------------------------------------------------------
// Rank / trick required-alcohol functions
// ---------------------------------------------------------------------------

std::array<long long, 4> build_rank_thresholds(const SkillItem& item,
                                               long long max_alcohol);
int is_pct_or_offset_mode(const SkillItem& item);
long long rank_req_value(long long thr, double scale, long long base,
                         long long adj);
long long rank_adjustment_helper(bool this_present, const SkillItem* item,
                                 bool owner_present, bool owner_228_present,
                                 bool soul_subsystem_present,
                                 long long soul_field_2bc,
                                 bool is_fam_skill);
long long get_effective_trick_rank(
    bool this_present, const SkillItem* item, long long stored_rank,
    bool progress_present, bool owner_present, bool owner_228_present,
    bool main_present, bool player_present, bool status_present,
    long long current_alcohol, long long max_alcohol, double scale,
    long long sign_base, bool soul_subsystem_present = false,
    long long soul_field_2bc = 0, bool is_fam_skill = false);
long long get_effective_trick_required_alcohol(
    bool this_present, const SkillItem* item, long long stored_rank,
    bool progress_present, bool owner_present, bool owner_228_present,
    bool main_present, bool player_present, bool status_present,
    long long current_alcohol, long long max_alcohol, double scale,
    long long sign_base, bool soul_subsystem_present = false,
    long long soul_field_2bc = 0, bool is_fam_skill = false);

int get_skill_rank_from_map(const std::map<int, int>& rank_map, int skill_id);
int rank_up_skill(std::map<int, int>& rank_map, int skill_id);
int reset_skill_rank(std::map<int, int>& rank_map, int skill_id);
int set_skill_rank(std::map<int, int>& rank_map, int skill_id, int rank);

// ---------------------------------------------------------------------------
// Difficulty / growth-screen result flow
// ---------------------------------------------------------------------------

long long get_difficulty(const PlayerState& state, const Rule* rule,
                         bool demo_build = false);
std::string resolve_retry_button_text(bool hide_retry_button,
                                      const std::string* override_text,
                                      const std::string& default_text);
bool is_level_up_only(long long flag_byte_0x328);
long long set_level_up_only(long long flag_byte_0x328, bool value);
bool challenge_check(bool subsystem_present, long long challenge_flag_3f0,
                     bool demo_build = false);
std::string get_retry_open_level_options(
    bool has_gi = true, bool has_subsystem = true,
    long long challenge_flag_3f0 = 0, long long continue_flag_1b7 = 0,
    long long flag_1d4 = 0, long long flag_1b5 = 0, bool demo_build = false);

struct ChallengeGameOverSetup {
  bool flag_after = false;
  bool return_value = false;
  bool post_action_invoked = false;
  JsonValue to_json() const;
};

ChallengeGameOverSetup setup_challenge_game_over(
    bool has_gi = true, bool has_subsystem = true,
    long long challenge_flag_3f0 = 0, bool has_post_action_fn = false,
    bool post_action_fn_returns = false, bool post_action_returns = false,
    bool demo_build = false, bool flag_0x341 = false);

JsonValue notify_growth_finished(bool already_notified,
                                 const JsonValue& delegates);
JsonValue apply_game_over_growth(const std::vector<bool>& conds);

// ---------------------------------------------------------------------------
// U15 GameLevel advance chain
// ---------------------------------------------------------------------------

long long get_max_game_level(const Rule* rule);
const GameLevelAsset* get_game_level_data(
    const std::vector<GameLevelAsset>& levels, long long level);
bool evaluate_advance_condition(const std::vector<GameLevelAsset>& levels,
                                const SearchState& sm, const GameProgress& prog,
                                long long extra_wins = 0);
bool is_final_level_cleared(const std::vector<GameLevelAsset>& levels,
                            const SearchState& sm, const GameProgress& prog);
bool set_current_game_level(const std::vector<GameLevelAsset>& levels,
                            GameProgress& prog, long long n);
bool remove_key_item(SearchState& sm, const std::string& key);
int try_advance_game_level_on_round_start(
    const std::vector<GameLevelAsset>& levels, SearchState& sm,
    GameProgress& prog);
std::vector<std::string> get_returnable_key_items_on_current_win(
    const std::vector<GameLevelAsset>& levels, const GameProgress& prog);
int grant_key_item(const std::vector<GameLevelAsset>& levels, SearchState& sm,
                   const GameProgress& prog, const std::string& key);
int return_key_item_on_current_win(
    const std::vector<GameLevelAsset>& levels, SearchState& sm,
    const GameProgress& prog, const std::string& key);
RoundData get_round_data(const std::vector<GameLevelAsset>& levels,
                         const GameProgress& prog, long long idx_1based);
long long challenge_skip_lookup(const std::vector<GameLevelAsset>& levels,
                                const GameProgress& prog, long long n);
bool can_advance_challenge_rounds(const std::vector<GameLevelAsset>& levels,
                                  const GameProgress& prog, long long n,
                                  bool client = false);
int try_advance_challenge_rounds(const std::vector<GameLevelAsset>& levels,
                                 GameProgress& prog, long long a, long long b,
                                 bool client = false);
int advance_challenge_rounds(const std::vector<GameLevelAsset>& levels,
                             GameProgress& prog, long long count = 5);
void advance_cleared_round_index(GameProgress& prog);
void reset_cleared_round_index(GameProgress& prog);
long long get_fam_table_game_level(
    const std::vector<GameLevelAsset>& levels, const GameProgress& prog);
long long get_upcoming_fam_table_game_level(
    const std::vector<GameLevelAsset>& levels, const GameProgress& prog);
long long get_challenge_bgm_game_level(
    const std::vector<GameLevelAsset>& levels, const GameProgress& prog);
bool chobi_game_level_condition(long long op, long long value,
                                long long current);
bool approve_level_advance(SearchState& sm);

// ---------------------------------------------------------------------------
// BCS_OverkillBonusWidget state machine + WB_Coin count-up + plan helpers
// ---------------------------------------------------------------------------

struct OverkillWidgetState {
  double slide_duration = 0.0;
  double slide_offset_x = 0.0;
  double fade_duration = 0.0;
  bool bonus_text_present = false;  // BonusText pointer != null
  std::string bonus_text;
  double elapsed = 0.0;
  double saved_opacity = 0.0;
  double saved_x = 0.0;
  double saved_y = 0.0;
  long long state_word = 0;
  double opacity = 0.0;
  double x = 0.0;
  double y = 0.0;
  bool removed = false;

  explicit OverkillWidgetState(double slide_duration = 0.15,
                               double slide_offset_x = -120.0,
                               double fade_duration = 0.2);
  bool slide_active() const;
  bool fade_active() const;
  void show_start();
  void hide();
  void tick(double dt);
  bool set_text(const std::string& text);
  JsonValue as_json() const;
};

JsonValue plan_show_overkill_bonus(bool widget_exists, bool fade_active);
long long wb_coin_step(long long current, long long goal);
long long wb_coin_tick(long long current, long long goal);

// ---------------------------------------------------------------------------
// U13: WB_MainGame_Board_Score CountUpPlayRate + GetAlcoholUpdateEffectDuration
// ---------------------------------------------------------------------------

// Native WB_MainGame_Board_Score.ExecuteUbergraph (UMG lift L637-L1588):
//   length   = int32 CountUpLength (Abs_Int(AlcoholCurrent - AlcoholPrevious))
//   end_time = float32 Change->WidgetAnimation.GetEndTime()
//   duration = float32 GetAlcoholUpdateEffectDuration(length) 0x144de95d0
// Guard: double(end_time) > 0 && length > 0 && double(duration) > 0; any false
// or NaN edge takes the L1588 fallback 1.0. True branch is double arithmetic
// in this exact associativity:
//   1.0 / ((double(duration) / double(length)) / double(end_time)).
double board_count_up_play_rate(std::int32_t count_up_length, float end_time,
                                float duration);

// Native BCS_MainGameRuleDataAsset.GetAlcoholUpdateEffectDuration 0x144de95d0.
// CDO defaults: AlcoholUpdateEffectDuration FloatInterval [0.5f (+0x1b8),
// 1.0f (+0x1bc)] over AlcoholUpdateEffectChangeAmountRange Int32Interval
// [1 (+0x1fc), 5 (+0x200)]. Exact SSE order:
//   diff  = s32(count - min_count); range = s32(max_count - min_count);
//   span  = subss(max_interval, min_interval);
//   t     = minss(divss(float(diff), float(range)), 1.0f); // NaN -> 1.0f
//   t     = maxss(t, 0.0f);
//   return addss(mulss(t, span), min_interval);
float alcohol_update_effect_duration(std::int32_t count_up_length,
                                     float interval_min = 0.5f,
                                     float interval_max = 1.0f,
                                     std::int32_t min_count = 1,
                                     std::int32_t max_count = 5);

}  // namespace dg::gameplay::scoring::recovered
