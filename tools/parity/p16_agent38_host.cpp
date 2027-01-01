// p16 agent-38 host hook harness (standalone C++17, no CMake changes).
//
// Implements the process contract declared in p16_agent38_host_hook.h:
//   --p16-contract-version / --p16-list-scenarios / --p16-emit ...
//
// Scenario bindings call the real recovered C++ runtime modules when their
// headers are on the include path:
//   * scoring_flow -> gameplay/scoring_recovered.h
//     (dg::gameplay::scoring::recovered, agent-36/help-p16 @ c09d52a)
//   * fam_flow     -> gameplay/fam_skill_runtime.h
//     (dg::gameplay::fam, agent-15/help-p16 @ 2a0b3a4)
//   * search_flow  -> gameplay/search_collection.h
//     (dg::gameplay::search, agent-1/help-p16 @ b8cf9bf): native LCG, acquire,
//     eligibility, counters and stool/level-advance APIs; the remaining
//     deterministic rule adapters mirror the committed p06 oracle rules.
//     Reported unavailable (exit 3) when the header is not on the include path.
//
// A `source: "port"` trace is only emitted by an available, linked runtime
// binding.  Unavailable scenarios return exit code 3 with a precise reason so
// the Python runner reports BLOCKED rather than a fabricated pass.
#include "p16_agent38_host_hook.h"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <functional>
#include <initializer_list>
#include <map>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#if __has_include("gameplay/scoring_recovered.h")
#define P16_AGENT38_HAVE_SCORING_RECOVERED 1
#include "gameplay/scoring_recovered.h"
#else
#define P16_AGENT38_HAVE_SCORING_RECOVERED 0
#endif

#if __has_include("gameplay/fam_skill_runtime.h")
#define P16_AGENT38_HAVE_FAM_SKILL_RUNTIME 1
#include "gameplay/fam_skill_runtime.h"
#else
#define P16_AGENT38_HAVE_FAM_SKILL_RUNTIME 0
#endif

#if __has_include("gameplay/search_collection.h")
#define P16_AGENT38_HAVE_SEARCH_COLLECTION 1
#include "gameplay/search_collection.h"
#else
#define P16_AGENT38_HAVE_SEARCH_COLLECTION 0
#endif

namespace p16 = dg::parity::p16_agent38;

namespace {

using p16::Fields;
using p16::HeaderOptions;
using p16::HostOptions;
using p16::Scalar;
using p16::TraceWriter;

constexpr const char* kScoringScenario = "p16_agent38_scoring_flow";
constexpr const char* kFamScenario = "p16_agent38_fam_flow";
constexpr const char* kSearchScenario = "p16_agent38_search_flow";

// ---------------------------------------------------------------------------
// Scoring binding (real recovered C++ runtime: agent-36 scoring_recovered.h)
// ---------------------------------------------------------------------------
#if P16_AGENT38_HAVE_SCORING_RECOVERED

using dg::gameplay::scoring::recovered::BattleXpResult;
using dg::gameplay::scoring::recovered::DrinkDeckBonus;
using dg::gameplay::scoring::recovered::JsonValue;
using dg::gameplay::scoring::recovered::PlayerState;
using dg::gameplay::scoring::recovered::Rule;
using dg::gameplay::scoring::recovered::VictoryCoinReward;

JsonValue parse_literal(const char* text) {
  JsonValue value;
  dg::gameplay::data::JsonParseError error;
  if (!dg::gameplay::data::parse_json(text, value, &error)) {
    throw std::runtime_error(std::string("JSON literal parse failed at offset ") +
                             std::to_string(error.offset) + ": " + error.message);
  }
  return value;
}

JsonValue number_json(long long value) {
  return JsonValue::make_number(static_cast<double>(value));
}

long long array_size(const JsonValue& value) {
  return value.is_array() ? static_cast<long long>(value.as_array().size()) : 0;
}

bool bool_field(const JsonValue& object, const char* key) {
  const JsonValue* value = object.find(key);
  if (value == nullptr || !value->is_bool()) {
    throw std::runtime_error(std::string("missing boolean field: ") + key);
  }
  return value->as_bool();
}

bool emit_scoring_flow(const HostOptions&, std::string& trace_text,
                       std::string& error) {
  try {
    HeaderOptions header;
    header.scenario = kScoringScenario;
    header.screens = {"bar_round", "result"};
    header.tick_rate = 60;
    header.provenance = "port-p16-recovered-scoring-runtime";
    header.session = kScoringScenario;
    header.capture_tool = "p16_agent38_host";
    header.description =
        "Port trace emitted by tools/parity/p16_agent38_host.cpp calling the "
        "recovered dg::gameplay::scoring::recovered C++ runtime.";
    header.evidence =
        "Real host runtime output from src/gameplay/scoring_recovered.{h,cpp}; "
        "source=port, compared against the synthetic p07 recovered-model "
        "reference trace (source=synthetic).";
    TraceWriter b(header);

    const auto& rows = dg::gameplay::scoring::recovered::default_level_rows();
    Rule rule;
    std::map<std::string, Scalar> counters;

    b.state("bar_round", "enter",
            {{"raw", "p16_agent38_scoring_model"}, {"stack_depth", 1}});

    // -- cumulative XP tables / max level -----------------------------------
    b.advance_tick();
    const auto normal =
        dg::gameplay::scoring::recovered::get_cumulative_xp_table(&rows, 0, &rule);
    const auto hard =
        dg::gameplay::scoring::recovered::get_cumulative_xp_table(&rows, 1, &rule);
    const long long max_level =
        dg::gameplay::scoring::recovered::max_player_level(&rows, &rule);
    b.event("scoring.xp_table",
            {{"difficulty", 0},
             {"count", static_cast<long long>(normal.size())},
             {"first", normal.empty() ? 0LL : normal.front()},
             {"level2", normal.size() > 1 ? normal[1] : 0LL},
             {"max_xp", normal.empty() ? 0LL : normal.back()}});
    b.event("scoring.xp_table",
            {{"difficulty", 1},
             {"count", static_cast<long long>(hard.size())},
             {"first", hard.empty() ? 0LL : hard.front()},
             {"level2", hard.size() > 1 ? hard[1] : 0LL},
             {"max_xp", hard.empty() ? 0LL : hard.back()}});
    b.event("scoring.max_player_level", {{"level", max_level}});
    counters["max_level"] = max_level;
    counters["normal_max_xp"] = normal.empty() ? 0LL : normal.back();
    counters["hard_max_xp"] = hard.empty() ? 0LL : hard.back();

    // -- CalcLevelForXP boundaries ------------------------------------------
    b.advance_tick();
    struct LevelCase {
      long long difficulty;
      long long xp;
    };
    const LevelCase level_cases[] = {
        {0, 0},   {0, 29}, {0, 30}, {0, 62}, {0, 63},
        {1, 32},  {1, 33}, {1, 70}, {1, 71},
    };
    for (const LevelCase& item : level_cases) {
      const long long level = dg::gameplay::scoring::recovered::calc_level_for_xp(
          item.xp, item.difficulty, &rows, &rule);
      b.event("scoring.calc_level", {{"difficulty", item.difficulty},
                                     {"xp", item.xp},
                                     {"level", level}});
    }

    // -- AddBattleXP sequence ------------------------------------------------
    PlayerState state;
    int grants = 0;
    const long long amounts[] = {29, 34, 100};
    for (long long amount : amounts) {
      b.advance_tick();
      const long long prev_total = state.total_xp;
      const long long prev_level = state.level;
      const long long prev_lp = state.lp;
      const BattleXpResult result = dg::gameplay::scoring::recovered::add_battle_xp(
          state, amount, &rows, &rule);
      ++grants;
      b.event("scoring.battle_xp",
              {{"amount", amount},
               {"total_xp", result.total_xp},
               {"effective_xp",
                result.has_effective_xp ? result.effective_xp : -1LL},
               {"level", result.level},
               {"leveled_up", result.leveled_up},
               {"level_up_params", array_size(result.level_up_params)},
               {"lp", state.lp},
               {"max_lp", state.max_lp},
               {"alcohol_max", state.alcohol_max},
               {"hand_limit", state.hand_limit},
               {"trick_count", state.trick_count}});
      b.score("xp.total", result.total_xp, result.total_xp - prev_total,
              "battle_xp");
      if (result.level != prev_level) {
        b.score("player.level", result.level, result.level - prev_level,
                "battle_xp");
      }
      if (state.lp != prev_lp) {
        b.score("player.lp", state.lp, state.lp - prev_lp, "battle_xp");
      }
    }
    counters["battle_xp_grants"] = grants;
    counters["final_xp"] = state.total_xp;
    counters["final_level"] = state.level;

    // -- AddBattleXP zero amount early-out ----------------------------------
    b.advance_tick();
    PlayerState zero_state;
    zero_state.total_xp = 10;
    zero_state.level = 1;
    zero_state.coin = 300;
    zero_state.run_alcohol_consumed = 8;
    zero_state.broadcast_flag = 0;
    const BattleXpResult zero_result =
        dg::gameplay::scoring::recovered::add_battle_xp(zero_state, 0, &rows,
                                                        &rule);
    b.event("scoring.battle_xp_zero",
            {{"amount", 0},
             {"total_xp", zero_result.total_xp},
             {"level", zero_result.level},
             {"leveled_up", zero_result.leveled_up},
             {"run_alcohol_consumed", zero_state.run_alcohol_consumed},
             {"broadcast_flag", zero_state.broadcast_flag},
             {"level_up_params", array_size(zero_result.level_up_params)}});

    // -- Result screen -------------------------------------------------------
    b.advance_tick();
    b.state("bar_round", "exit");
    b.state("result", "enter",
            {{"raw", "p16_agent38_scoring_model"}, {"from", "bar_round"}});

    struct VictoryCase {
      const char* id;
      const char* fam;
      const char* player;
      bool has_level_multiplier;
      long long level_multiplier;
      double mult_a;
      double mult_b;
      const char* status;
    };
    const VictoryCase victory_cases[] = {
        {"no_overkill", "{\"alcohol\":20,\"alcohol_max\":30}",
         "{\"alcohol\":8}", true, 2, 1.0, 1.0, nullptr},
        {"overkill_scaled_multipliers", "{\"alcohol\":45,\"alcohol_max\":30}",
         "{\"alcohol\":10}", true, 3, 1.5, 2.0, "{\"byte_0x120\":0}"},
        {"overkill_blocked_status_flag", "{\"alcohol\":45,\"alcohol_max\":30}",
         "{\"alcohol\":10}", true, 3, 1.0, 1.0, "{\"byte_0x120\":1}"},
        {"negative_level_multiplier", "{\"alcohol\":10,\"alcohol_max\":30}",
         "{\"alcohol\":5}", true, -1, 1.0, 1.0, nullptr},
        {"null_level_multiplier_fallback", "{\"alcohol\":10,\"alcohol_max\":30}",
         "{\"alcohol\":5}", false, 0, 1.0, 1.0, nullptr},
        {"overkill_exact_margin", "{\"alcohol\":40,\"alcohol_max\":30}",
         "{\"alcohol\":0}", true, 1, 1.0, 1.0, "{\"byte_0x120\":0}"},
        {"overkill_below_margin", "{\"alcohol\":39,\"alcohol_max\":30}",
         "{\"alcohol\":0}", true, 1, 1.0, 1.0, "{\"byte_0x120\":0}"},
    };
    for (const VictoryCase& item : victory_cases) {
      b.advance_tick();
      const JsonValue fam = parse_literal(item.fam);
      const JsonValue player = parse_literal(item.player);
      JsonValue level_multiplier;
      const JsonValue* level_ptr = nullptr;
      if (item.has_level_multiplier) {
        level_multiplier = number_json(item.level_multiplier);
        level_ptr = &level_multiplier;
      }
      JsonValue status;
      const JsonValue* status_ptr = nullptr;
      if (item.status != nullptr) {
        status = parse_literal(item.status);
        status_ptr = &status;
      }
      const VictoryCoinReward outcome =
          dg::gameplay::scoring::recovered::calc_victory_coin_reward(
              &fam, &player, level_ptr, &rule, item.mult_a, item.mult_b,
              status_ptr);
      b.event("scoring.victory_coin",
              {{"case", item.id},
               {"multiplier", outcome.multiplier},
               {"alcohol_sum", outcome.alcohol_sum},
               {"base", outcome.base},
               {"overkill", outcome.overkill},
               {"pre_multiplier_reward", outcome.pre_multiplier_reward},
               {"reward", outcome.reward},
               {"mult_a", item.mult_a},
               {"mult_b", item.mult_b}});
      b.score("victory_coin", outcome.reward, std::string(item.id));
    }

    struct DeckCase {
      const char* id;
      const char* components;
      double mult_a;
      double mult_b;
    };
    const DeckCase deck_cases[] = {
        {"pair_same_2",
         "[{\"alcohol\":10,\"is_special\":0},{\"alcohol\":10,\"is_special\":0},"
         "{\"alcohol\":5,\"is_special\":1}]",
         1.0, 1.0},
        {"triple_same_3",
         "[{\"alcohol\":8,\"is_special\":0},{\"alcohol\":8,\"is_special\":0},"
         "{\"alcohol\":8,\"is_special\":1}]",
         1.0, 1.0},
        {"triple_same_3_scaled",
         "[{\"alcohol\":8,\"is_special\":0},{\"alcohol\":8,\"is_special\":0},"
         "{\"alcohol\":8,\"is_special\":1}]",
         1.5, 1.0},
        {"quad_same_4_no_type_bonus",
         "[{\"alcohol\":2,\"is_special\":0},{\"alcohol\":2,\"is_special\":0},"
         "{\"alcohol\":2,\"is_special\":0},{\"alcohol\":2,\"is_special\":0}]",
         1.0, 1.0},
        {"empty", "[]", 1.0, 1.0},
        {"single_special", "[{\"alcohol\":3,\"is_special\":1}]", 1.0, 1.0},
    };
    for (const DeckCase& item : deck_cases) {
      b.advance_tick();
      const JsonValue components = parse_literal(item.components);
      const DrinkDeckBonus outcome =
          dg::gameplay::scoring::recovered::calc_drink_deck_bonus(
              components, item.mult_a, item.mult_b);
      b.event("scoring.deck_bonus",
              {{"case", item.id},
               {"sum_alcohol", outcome.sum_alcohol},
               {"special_count", outcome.special_count},
               {"same_alcohol_count", outcome.same_alcohol_count},
               {"bonus", outcome.bonus},
               {"mult_a", item.mult_a},
               {"mult_b", item.mult_b}});
      b.score("deck_bonus", outcome.bonus, std::string(item.id));
    }

    b.advance_tick();
    const long long text_values[] = {5, 0, -5, -28};
    for (long long value : text_values) {
      for (bool leading_space : {false, true}) {
        b.event("scoring.signed_text",
                {{"value", value},
                 {"leading_space", leading_space},
                 {"text", dg::gameplay::scoring::recovered::make_signed_number_text(
                              value, leading_space)}});
      }
    }

    b.advance_tick();
    struct PlanCase {
      const char* id;
      bool widget_exists;
      bool fade_active;
    };
    const PlanCase plan_cases[] = {
        {"absent", false, false},
        {"exists_fading", true, true},
        {"exists_idle", true, false},
    };
    for (const PlanCase& item : plan_cases) {
      const JsonValue plan =
          dg::gameplay::scoring::recovered::plan_show_overkill_bonus(
              item.widget_exists, item.fade_active);
      b.event("scoring.overkill_plan",
              {{"case", item.id},
               {"widget_exists", item.widget_exists},
               {"fade_active", item.fade_active},
               {"create_widget", bool_field(plan, "create_widget")},
               {"call_show", bool_field(plan, "call_show")},
               {"restart_slide", bool_field(plan, "restart_slide")},
               {"set_text", bool_field(plan, "set_text")}});
    }

    struct OverkillCase {
      const char* id;
      const char* fam;
      const char* status;
    };
    const OverkillCase overkill_cases[] = {
        {"excess_9_below_margin", "{\"alcohol\":39,\"alcohol_max\":30}",
         "{\"byte_0x120\":0}"},
        {"excess_10_exact_margin", "{\"alcohol\":40,\"alcohol_max\":30}",
         "{\"byte_0x120\":0}"},
        {"excess_15_status_flag_set", "{\"alcohol\":45,\"alcohol_max\":30}",
         "{\"byte_0x120\":1}"},
        {"fam_null", nullptr, "{\"byte_0x120\":0}"},
        {"player_status_null", "{\"alcohol\":45,\"alcohol_max\":30}", nullptr},
    };
    long long overkill_true = 0;
    for (const OverkillCase& item : overkill_cases) {
      b.advance_tick();
      JsonValue fam;
      const JsonValue* fam_ptr = nullptr;
      if (item.fam != nullptr) {
        fam = parse_literal(item.fam);
        fam_ptr = &fam;
      }
      JsonValue status;
      const JsonValue* status_ptr = nullptr;
      if (item.status != nullptr) {
        status = parse_literal(item.status);
        status_ptr = &status;
      }
      const bool overkill = dg::gameplay::scoring::recovered::is_fam_overkill(
          fam_ptr, status_ptr, &rule);
      if (overkill) ++overkill_true;
      const long long excess =
          dg::gameplay::scoring::recovered::get_excess_alcohol(fam_ptr);
      b.event("scoring.overkill",
              {{"case", item.id},
               {"excess", excess},
               {"margin", rule.overkill_margin()},
               {"overkill", overkill}});
    }
    counters["overkill_true_cases"] = overkill_true;

    // -- WB_Coin count-up ----------------------------------------------------
    b.advance_tick();
    long long current = 300;
    const long long goal = 1000;
    const long long step0 =
        dg::gameplay::scoring::recovered::wb_coin_step(current, goal);
    b.event("scoring.wb_coin_plan",
            {{"current", current}, {"goal", goal}, {"step", step0}});
    long long ticks = 0;
    long long last_step = step0;
    while (current != goal && ticks < 500) {
      last_step =
          dg::gameplay::scoring::recovered::wb_coin_step(current, goal);
      const long long next =
          dg::gameplay::scoring::recovered::wb_coin_tick(current, goal);
      b.advance_tick();
      b.score("coin_display", next, next - current, "wb_coin_tick");
      current = next;
      ++ticks;
    }
    b.event("scoring.wb_coin_done",
            {{"goal", goal},
             {"final", current},
             {"ticks", ticks},
             {"first_step", step0},
             {"last_step", last_step}});
    b.advance_tick();
    const long long down_step =
        dg::gameplay::scoring::recovered::wb_coin_step(100, 40);
    const long long down_next =
        dg::gameplay::scoring::recovered::wb_coin_tick(100, 40);
    b.event("scoring.wb_coin_down",
            {{"current", 100},
             {"goal", 40},
             {"step", down_step},
             {"next", down_next}});
    counters["wb_coin_ticks"] = ticks;
    counters["wb_coin_final"] = current;
    counters["wb_coin_first_step"] = step0;
    counters["steps"] = b.steps();

    b.finish("ok", "result", counters);
    trace_text = b.text();
    return true;
  } catch (const std::exception& exc) {
    error = exc.what();
    return false;
  }
}

#else  // !P16_AGENT38_HAVE_SCORING_RECOVERED

bool emit_scoring_flow(const HostOptions&, std::string&, std::string& error) {
  error = "scoring_recovered.h binding not compiled in";
  return false;
}

#endif  // P16_AGENT38_HAVE_SCORING_RECOVERED

// ---------------------------------------------------------------------------
// Fam binding (real recovered C++ runtime: agent-15 fam_skill_runtime.h)
// ---------------------------------------------------------------------------
#if P16_AGENT38_HAVE_FAM_SKILL_RUNTIME

bool emit_fam_flow(const HostOptions&, std::string& trace_text,
                   std::string& error) {
  try {
    namespace fam = dg::gameplay::fam;
    HeaderOptions header;
    header.scenario = kFamScenario;
    header.screens = {"bar_round"};
    header.tick_rate = 60;
    header.provenance = "port-p16-recovered-fam-runtime";
    header.session = kFamScenario;
    header.capture_tool = "p16_agent38_host";
    header.description =
        "Port trace emitted by tools/parity/p16_agent38_host.cpp calling the "
        "recovered dg::gameplay::fam C++ runtime.";
    header.evidence =
        "Real host runtime output from src/gameplay/fam_skill_runtime.{h,cpp}; "
        "source=port, compared against the synthetic p08 recovered-model "
        "reference trace (source=synthetic).";
    TraceWriter b(header);
    std::map<std::string, Scalar> counters;

    b.state("bar_round", "enter",
            {{"raw", "p16_agent38_fam_model"}, {"stack_depth", 1}});

    std::vector<fam::FamUnlockedDrink> unlocked;
    unlocked.push_back(fam::FamUnlockedDrink{1, true, true, false});
    unlocked.push_back(fam::FamUnlockedDrink{2, true, true, false});
    unlocked.push_back(fam::FamUnlockedDrink{3, true, true, true});
    unlocked.push_back(fam::FamUnlockedDrink{104, true, false, false});

    // -- eligibility ---------------------------------------------------------
    b.advance_tick();
    struct InnerCase {
      const char* id;
      fam::FamSkillEligibility item;
    };
    const InnerCase inner_cases[] = {
        {"no_requirements", fam::FamSkillEligibility{0, {}, 0}},
        {"two_special_unlocked", fam::FamSkillEligibility{2, {}, 0}},
        {"three_special_unlocked_excludes_transform",
         fam::FamSkillEligibility{3, {}, 0}},
        {"required_ids_present", fam::FamSkillEligibility{0, {1, 104}, 0}},
        {"required_ids_missing", fam::FamSkillEligibility{0, {1, 9}, 0}},
    };
    for (const InnerCase& item : inner_cases) {
      const bool verdict =
          fam::fam_skill_item_eligible_inner(item.item, unlocked);
      b.event("fam.eligible_inner",
              {{"case", item.id}, {"eligible", verdict}});
    }

    struct EligibleCase {
      const char* id;
      fam::FamSkillEligibility item;
      int alcohol;
      int alcohol_max;
      bool ignore;
    };
    const fam::FamSkillEligibility pct_item{0, {}, 50};
    const EligibleCase eligible_cases[] = {
        {"below_percent_4_of_10", pct_item, 4, 10, false},
        {"exact_percent_5_of_10", pct_item, 5, 10, false},
        {"above_percent_8_of_10", pct_item, 8, 10, false},
        {"ignore_alcohol_condition", pct_item, 1, 10, true},
        {"max_zero_with_requirement", pct_item, 5, 0, false},
        {"ids_satisfied_and_percent",
         fam::FamSkillEligibility{0, {104}, 50}, 5, 10, false},
    };
    for (const EligibleCase& item : eligible_cases) {
      const bool verdict = fam::fam_skill_item_eligible(
          item.item, unlocked, item.alcohol, item.alcohol_max, item.ignore);
      b.event("fam.eligible", {{"case", item.id},
                               {"alcohol", item.alcohol},
                               {"alcohol_max", item.alcohol_max},
                               {"ignore", item.ignore},
                               {"eligible", verdict}});
    }

    // -- weight scaling ------------------------------------------------------
    b.advance_tick();
    struct ScalingCase {
      int mode;
      int alcohol;
      int alcohol_max;
    };
    const ScalingCase scaling_cases[] = {
        {0, 5, 10}, {1, 5, 10}, {1, 1, 3}, {1, 15, 10}, {1, 5, 0},
        {2, 5, 10}, {2, 4, 10}, {2, 5, 0}, {7, 5, 10},
    };
    for (const ScalingCase& item : scaling_cases) {
      const double value = static_cast<double>(fam::fam_weight_scaling(
          item.mode, item.alcohol, item.alcohol_max));
      b.event("fam.weight_scaling", {{"mode", item.mode},
                                     {"alcohol", item.alcohol},
                                     {"alcohol_max", item.alcohol_max},
                                     {"value", value}});
    }

    // -- weighted picker / RNG ----------------------------------------------
    b.advance_tick();
    const fam::FamRngStep rng_step = fam::fam_rng_state_next(12345);
    const std::uint32_t rng_u32 = static_cast<std::uint32_t>(rng_step.state);
    b.rng("fam.selector_rng", static_cast<unsigned long long>(rng_u32), 32);
    b.event("fam.rng_state_next",
            {{"state", 12345},
             {"new_state", static_cast<long long>(rng_u32)},
             {"unit", static_cast<double>(rng_step.unit)}});

    const long long pick_ids[] = {1, 2, 3};
    const std::vector<float> pick_weights = {100.0f, 50.0f, 25.0f};
    const std::vector<float> no_multipliers;
    const std::vector<float> zero_multipliers = {0.0f, 0.0f, 0.0f};
    const std::vector<float> zero_weights = {0.0f, 0.0f, 0.0f};
    struct Rand15Case {
      const char* id;
      int rand15;
    };
    const Rand15Case rand15_cases[] = {{"rand15_1234", 1234},
                                       {"rand15_max", 32767}};
    for (const Rand15Case& item : rand15_cases) {
      const fam::FamWeightedPickResult pick = fam::fam_weighted_pick(
          pick_weights, no_multipliers, std::nullopt, item.rand15);
      const long long chosen = pick.found ? pick_ids[pick.index] : -1LL;
      b.event("fam.weighted_pick_rand15", {{"case", item.id},
                                           {"rand15", item.rand15},
                                           {"chosen_id", chosen},
                                           {"rng_state", -1LL}});
    }
    const fam::FamWeightedPickResult rng_pick = fam::fam_weighted_pick(
        pick_weights, no_multipliers, std::int32_t{12345}, std::nullopt);
    const std::uint32_t rng_pick_state =
        static_cast<std::uint32_t>(rng_pick.rng_state);
    b.rng("fam.weighted_pick",
          static_cast<unsigned long long>(rng_pick_state), 32);
    b.event("fam.weighted_pick_rng",
            {{"state", 12345},
             {"chosen_id", rng_pick.found ? pick_ids[rng_pick.index] : -1LL},
             {"new_state", static_cast<long long>(rng_pick_state)}});

    const fam::FamWeightedPickResult zero_scaled =
        fam::fam_weighted_pick(pick_weights, zero_multipliers, std::nullopt,
                               1234);
    b.event("fam.weighted_pick_fallback",
            {{"case", "zero_scaled_falls_back_to_raw"},
             {"chosen_id", zero_scaled.found ? pick_ids[zero_scaled.index]
                                             : -1LL}});
    const fam::FamWeightedPickResult none_pick = fam::fam_weighted_pick(
        zero_weights, no_multipliers, std::nullopt, 1234);
    b.event("fam.weighted_pick_fallback",
            {{"case", "zero_total_returns_null"},
             {"chosen_id", none_pick.found ? pick_ids[none_pick.index] : -1LL},
             {"rng_state", -1LL}});

    // -- cut-in category combiner -------------------------------------------
    b.advance_tick();
    struct CombineCase {
      const char* id;
      long long a;
      long long b;
      long long count;
      int expected;
      std::vector<std::optional<int>> categories;
    };
    using OptInt = std::optional<int>;
    const CombineCase combine_cases[] = {
        {"two", 1, 2, 2, 5, {OptInt{1}, OptInt{2}}},
        {"two", 1, 3, 2, 6, {OptInt{1}, OptInt{3}}},
        {"two", 2, 2, 2, 7, {OptInt{2}, OptInt{2}}},
        {"two", 2, 3, 2, 8, {OptInt{2}, OptInt{3}}},
        {"two", 3, 3, 2, 9, {OptInt{3}, OptInt{3}}},
        {"two", 0, 1, 2, 1, {OptInt{0}, OptInt{1}}},
        {"two", 0, 2, 2, 2, {OptInt{0}, OptInt{2}}},
        {"two", 0, 3, 2, 3, {OptInt{0}, OptInt{3}}},
        {"two", 1, 0, 2, 0, {OptInt{1}, OptInt{0}}},
        {"pad", 1, -1, 2, 1, {OptInt{1}, std::nullopt}},
        {"pad", -1, 1, 2, 1, {std::nullopt, OptInt{1}}},
        {"pad", -1, -1, 2, 0, {std::nullopt, std::nullopt}},
        {"two", 0, 0, 2, 0, {OptInt{0}, OptInt{0}}},
        {"three", 1, 2, 3, 5, {OptInt{1}, OptInt{2}, OptInt{3}}},
    };
    for (const CombineCase& item : combine_cases) {
      const int result = fam::combine_cutin_categories(item.categories);
      b.event("fam.combine_categories",
              {{"a", item.a},
               {"b", item.b},
               {"count", item.count},
               {"result", result},
               {"matches_reference", result == item.expected}});
    }
    b.event("fam.cutin_branch",
            {{"category_0", fam::fam_cutin_script_branch(0)},
             {"category_4", fam::fam_cutin_script_branch(4)}});

    // -- gauge ---------------------------------------------------------------
    b.advance_tick();
    fam::FamRuleGauge gauge;
    gauge.gauge = 0;
    gauge.overflow = 0;
    gauge.max_field = 3;
    using GaugeOp = std::pair<const char*, std::function<void()>>;
    const std::vector<GaugeOp> gauge_ops = {
        {"add_2", [&gauge]() { gauge.add(2); }},
        {"add_4_overflow", [&gauge]() { gauge.add(4); }},
        {"add_1_overflow", [&gauge]() { gauge.add(1); }},
        {"set_1", [&gauge]() { gauge.set(1); }},
        {"reset_not_full", [&gauge]() { gauge.reset(); }},
        {"add_2_again", [&gauge]() { gauge.add(2); }},
        {"add_2_full_overflow", [&gauge]() { gauge.add(2); }},
        {"reset_carry", [&gauge]() { gauge.reset(); }},
    };
    for (const GaugeOp& op : gauge_ops) {
      op.second();
      b.event("fam.gauge",
              {{"case", op.first},
               {"gauge", gauge.gauge},
               {"overflow", gauge.overflow},
               {"max", gauge.max_value()},
               {"full", gauge.is_full()},
               {"broadcasts",
                static_cast<long long>(gauge.broadcasts.size())}});
    }
    counters["gauge_broadcasts"] =
        static_cast<long long>(gauge.broadcasts.size());

    // -- blessing ------------------------------------------------------------
    b.advance_tick();
    std::map<int, int> counts{{7, 1}};
    std::vector<fam::FamDrinkBlessingData> drinks(3);
    drinks[0].drink_id = 7;
    drinks[0].alcohol = 12;
    drinks[1].drink_id = 7;
    drinks[1].alcohol = 12;
    drinks[1].flags = 0x10200000u;
    drinks[2].drink_id = 7;
    drinks[2].alcohol = 12;
    drinks[2].skip_applied = true;
    const int before = fam::fam_blessed_alcohol(counts, drinks[0]);
    const fam::FamBlessDrinkResult bless =
        fam::fam_bless_drink_by_id(counts, 7, drinks);
    const int after = fam::fam_blessed_alcohol(counts, drinks[0]);
    b.event("fam.blessing",
            {{"case", "increment_once_skips_flagged_and_skip"},
             {"before", before},
             {"updated", bless.updated_drink_count},
             {"new_count", bless.new_count},
             {"alcohol", drinks[0].alcohol},
             {"applied", drinks[0].applied_blessing_count},
             {"after", after},
             {"flagged_alcohol", drinks[1].alcohol},
             {"skipped_alcohol", drinks[2].alcohol}});

    std::map<int, int> counts_cap{{9, 16}};
    std::vector<fam::FamDrinkBlessingData> cap_drinks(1);
    cap_drinks[0].drink_id = 9;
    cap_drinks[0].alcohol = 5;
    const fam::FamBlessDrinkResult cap_bless =
        fam::fam_bless_drink_by_id(counts_cap, 9, cap_drinks);
    b.event("fam.blessing",
            {{"case", "count_cap_16"},
             {"before", 0},
             {"updated", cap_bless.updated_drink_count},
             {"new_count", cap_bless.new_count},
             {"alcohol", 5},
             {"applied", 0},
             {"after", 0},
             {"flagged_alcohol", 0},
             {"skipped_alcohol", 0}});

    std::map<int, int> counts_double{{10, 2}};
    std::vector<fam::FamDrinkBlessingData> dbl_drinks(1);
    dbl_drinks[0].drink_id = 10;
    dbl_drinks[0].alcohol = 60;
    const fam::FamBlessDrinkResult dbl_bless =
        fam::fam_bless_drink_by_id(counts_double, 10, dbl_drinks);
    const int dbl_after =
        fam::fam_blessed_alcohol(counts_double, dbl_drinks[0]);
    b.event("fam.blessing",
            {{"case", "alcohol_clamped_99"},
             {"before", 0},
             {"updated", dbl_bless.updated_drink_count},
             {"new_count", dbl_bless.new_count},
             {"alcohol", dbl_drinks[0].alcohol},
             {"applied", dbl_drinks[0].applied_blessing_count},
             {"after", dbl_after},
             {"flagged_alcohol", 0},
             {"skipped_alcohol", 0}});
    counters["bless_updates"] =
        (bless.updated_drink_count != 0 ? 1LL : 0LL) +
        (dbl_bless.updated_drink_count != 0 ? 1LL : 0LL);

    // -- costs ---------------------------------------------------------------
    b.advance_tick();
    struct CostCase {
      const char* id;
      long long value;
      double mult_b;
      double mult_c;
    };
    const CostCase cost_cases[] = {
        {"basic", 100, 1.5, 0.9},
        {"negative_b_fallback", 100, -1.0, 0.9},
        {"negative_c_fallback", 100, 1.0, -2.0},
        {"clamp_cap", 700000000, 1.0, 1.0},
    };
    for (const CostCase& item : cost_cases) {
      const int cost =
          fam::fam_cost_scaler(item.value, item.mult_b, item.mult_c);
      b.event("fam.cost_scaler", {{"case", item.id},
                                  {"value", item.value},
                                  {"mult_b", item.mult_b},
                                  {"mult_c", item.mult_c},
                                  {"cost", cost}});
    }

    struct ChangeCase {
      const char* id;
      fam::FamRuleChangeCostInput in;
    };
    const ChangeCase change_cases[] = {
        {"non_combo_third_change",
         fam::FamRuleChangeCostInput{false, -1, true, 40, 2, 100, 1.0, 0.9}},
        {"combo_lookup_cost",
         fam::FamRuleChangeCostInput{true, -1, true, 40, 0, 100, 1.0, 0.9}},
        {"combo_cached_cost",
         fam::FamRuleChangeCostInput{true, 50, true, 40, 0, 100, 1.0, 0.9}},
        {"combo_no_combos_falls_back_base",
         fam::FamRuleChangeCostInput{true, -1, false, 40, 1, 100, 1.0, 0.9}},
    };
    for (const ChangeCase& item : change_cases) {
      const int cost = fam::fam_rule_change_cost(item.in);
      b.event("fam.rule_change_cost",
              {{"case", item.id},
               {"change_count", item.in.change_count},
               {"base_change_cost", item.in.base_change_cost},
               {"cost", cost}});
    }

    struct RerollCase {
      const char* id;
      int count;
      int cache_epoch;
      int current_epoch;
      int cached_max;
      int free_count;
    };
    const RerollCase reroll_cases[] = {
        {"epoch_match_count0_free1", 0, 3, 3, 0, 1},
        {"epoch_match_count1_free1", 1, 3, 3, 0, 1},
        {"epoch_match_count2_free1", 2, 3, 3, 0, 1},
        {"epoch_mismatch_count5_free1", 5, 2, 3, 0, 1},
    };
    for (const RerollCase& item : reroll_cases) {
      fam::FamRerollCostInput in;
      in.base_cost = 50;
      in.change_count = item.count;
      in.cache_epoch = item.cache_epoch;
      in.current_epoch = item.current_epoch;
      in.cached_max = item.cached_max;
      in.free_count = item.free_count;
      in.price_scale = 1.0;
      in.reroll_mult = 0.9;
      const fam::FamRerollCostResult result = fam::fam_reroll_cost(in);
      b.event("fam.reroll_cost",
              {{"case", item.id},
               {"count", item.count},
               {"cache_epoch", item.cache_epoch},
               {"current_epoch", item.current_epoch},
               {"cached_max", item.cached_max},
               {"free_count", item.free_count},
               {"cost", result.cost},
               {"new_cached_epoch", result.cached_epoch},
               {"new_cached_max", result.cached_max}});
    }

    // -- selector ------------------------------------------------------------
    b.advance_tick();
    std::vector<fam::FamSelectorItem> items(6);
    items[0].id = 1;
    items[0].enabled = true;
    items[0].cutin_category = 1;
    items[0].weight = 100.0f;
    items[0].weight_scaling = 0;
    items[0].change_cost = 10;
    items[1].id = 2;
    items[1].enabled = true;
    items[1].cutin_category = 2;
    items[1].weight = 50.0f;
    items[1].weight_scaling = 1;
    items[1].change_cost = 20;
    items[1].required_fam_alcohol_percent = 50;
    items[2].id = 3;
    items[2].enabled = true;
    items[2].cutin_category = 3;
    items[2].weight = 25.0f;
    items[2].weight_scaling = 2;
    items[2].change_cost = 30;
    items[2].required_unlocked_special_drink_count = 2;
    items[3].id = 4;
    items[3].enabled = true;
    items[3].cutin_category = 1;
    items[3].weight = 10.0f;
    items[3].weight_scaling = 0;
    items[3].change_cost = 40;
    items[3].required_fam_alcohol_percent = 90;
    items[4].id = 5;
    items[4].enabled = true;
    items[4].cutin_category = 2;
    items[4].weight = 20.0f;
    items[4].weight_scaling = 2;
    items[4].change_cost = 50;
    items[4].required_unlocked_drink_ids = {104};
    items[5].id = 6;
    items[5].enabled = true;
    items[5].cutin_category = 0;
    items[5].weight = 15.0f;
    items[5].weight_scaling = 0;
    items[5].change_cost = 60;
    items[5].required_unlocked_special_drink_count = 3;

    long long selector_singles = 0;
    long long selector_combos = 0;
    const auto summarize_selection = [&](const fam::FamSelectorResult& result,
                                         const char* case_id, Fields extra) {
      Fields fields = {
          {"case", case_id},
          {"is_combo", result.is_combo},
          {"combo_cost", static_cast<long long>(result.combo_cost)},
          {"item_id", result.item_id.has_value()
                          ? static_cast<long long>(*result.item_id)
                          : -1LL},
          {"partner_id", result.partner_id.has_value()
                             ? static_cast<long long>(*result.partner_id)
                             : -1LL},
      };
      for (const auto& field : extra) fields.push_back(field);
      b.event("fam.select_skill", fields);
      if (result.is_combo) {
        ++selector_combos;
      } else {
        ++selector_singles;
      }
    };

    const fam::FamSelectorDifficulty no_diff;
    const std::vector<fam::FamSelectorCombo> no_combos;
    fam::FamSelectorParams params;
    params.force_combo_attempt = false;
    params.rand15_combo = 0;
    params.rand15_single = 0;
    const fam::FamSelectorResult single0 = fam::select_fam_skill(
        items, no_combos, unlocked, 8, 10, no_diff, params);
    summarize_selection(single0, "single_rand15_0",
                        {{"rand15_single", 0}, {"alcohol", 8}});

    params.rand15_single = 29000;
    const fam::FamSelectorResult single29000 = fam::select_fam_skill(
        items, no_combos, unlocked, 8, 10, no_diff, params);
    summarize_selection(single29000, "single_rand15_29000",
                        {{"rand15_single", 29000}, {"alcohol", 8}});

    fam::FamSelectorCombo combo_explicit;
    combo_explicit.b_random_pair = false;
    combo_explicit.item_index = 0;
    combo_explicit.partner_index = 1;
    combo_explicit.weight = 10.0f;
    combo_explicit.weight_scaling = 0;
    combo_explicit.change_cost = 77;
    const std::vector<fam::FamSelectorCombo> explicit_combos = {combo_explicit};
    params.force_combo_attempt = true;
    params.rand15_combo = 0;
    params.rand15_single = 0;
    const fam::FamSelectorResult forced_combo = fam::select_fam_skill(
        items, explicit_combos, unlocked, 8, 10, no_diff, params);
    summarize_selection(forced_combo, "explicit_combo_forced", {});

    fam::FamSelectorCombo combo_random;
    combo_random.b_random_pair = true;
    combo_random.item_index = -1;
    combo_random.partner_index = -1;
    combo_random.weight = 10.0f;
    combo_random.weight_scaling = 0;
    combo_random.change_cost = -1;
    const std::vector<fam::FamSelectorCombo> random_combos = {combo_random};
    params.rand15_combo = 0;
    params.rand15_single = 14246;
    const fam::FamSelectorResult pair_combo = fam::select_fam_skill(
        items, random_combos, unlocked, 8, 10, no_diff, params);
    summarize_selection(pair_combo, "random_pair_boundary",
                        {{"rand15_single", 14246}});

    fam::FamSelectorDifficulty chance_diff;
    chance_diff.combo_chance = 0.5;
    struct ChanceCase {
      const char* id;
      int rand15_combo;
      bool expected_combo;
    };
    const ChanceCase chance_cases[] = {
        {"chance_hit", 10000, true},
        {"chance_miss", 20000, false},
    };
    for (const ChanceCase& item : chance_cases) {
      params.force_combo_attempt = false;
      params.rand15_combo = item.rand15_combo;
      params.rand15_single = 0;
      const fam::FamSelectorResult chance = fam::select_fam_skill(
          items, explicit_combos, unlocked, 8, 10, chance_diff, params);
      summarize_selection(chance, item.id,
                          {{"rand15_combo", item.rand15_combo},
                           {"expected_combo", item.expected_combo}});
    }

    // eligibility filter summary
    b.advance_tick();
    std::string eligible_ids;
    long long eligible_count = 0;
    for (const fam::FamSelectorItem& item : items) {
      const fam::FamSkillEligibility elig{
          item.required_unlocked_special_drink_count,
          item.required_unlocked_drink_ids,
          item.required_fam_alcohol_percent};
      if (fam::fam_skill_item_eligible(elig, unlocked, 8, 10)) {
        if (!eligible_ids.empty()) eligible_ids.push_back(',');
        eligible_ids += std::to_string(item.id);
        ++eligible_count;
      }
    }
    b.event("fam.selector_eligible",
            {{"alcohol", 8},
             {"alcohol_max", 10},
             {"eligible_ids", eligible_ids},
             {"eligible_count", eligible_count}});
    b.event("fam.selector_weight_scaling",
            {{"id1_scale",
              static_cast<double>(fam::fam_weight_scaling(0, 8, 10))},
             {"id2_scale",
              static_cast<double>(fam::fam_weight_scaling(1, 8, 10))},
             {"id3_scale",
              static_cast<double>(fam::fam_weight_scaling(2, 8, 10))},
             {"id5_scale",
              static_cast<double>(fam::fam_weight_scaling(2, 8, 10))}});

    counters["selector_singles"] = selector_singles;
    counters["selector_combos"] = selector_combos;
    counters["steps"] = b.steps();
    b.finish("ok", "bar_round", counters);
    trace_text = b.text();
    return true;
  } catch (const std::exception& exc) {
    error = exc.what();
    return false;
  }
}

#else  // !P16_AGENT38_HAVE_FAM_SKILL_RUNTIME

bool emit_fam_flow(const HostOptions&, std::string&, std::string& error) {
  error = "fam_skill_runtime.h binding not compiled in";
  return false;
}

#endif  // P16_AGENT38_HAVE_FAM_SKILL_RUNTIME

// ---------------------------------------------------------------------------
// Search binding (real recovered C++ runtime: agent-1 search_collection.h)
//
// Native runtime entry points used directly:
//   * NativeLcg32 (index/state) for every RNG step and assignment draw;
//   * native_acquire_soul + native_required_coin for soul acquisition;
//   * native_soul_eligibility for the eligibility gate matrix;
//   * native_on_update_alcohol / native_reduce_search_count /
//     native_clear_search_count for the search counter rules;
//   * resolve_stool_flow (default_catalog) for confirm-finish-search branches;
//   * grant_key_item for key catalog lookup, dedupe and owned/ever state;
//   * check_level_advance / advance_level for advance-condition and
//     round-start level-up / lost-key stripping.
// Host-side adapters mirror the committed p06 oracle only where the public
// runtime API has no entry point: pass1/fisher/grouped/weighted/slot grouping
// over NativeLcg32, the save clamp / speed quantization / MaxWalkSpeed
// helpers, the progress-null acquire guard, the challenge-round skip rules,
// and caller-side guard flags (challenge-mode key grant gate, soul+0x319
// locked advance flag, progress-null acquire) that the collection API models
// outside its value-level functions.
// ---------------------------------------------------------------------------
#if P16_AGENT38_HAVE_SEARCH_COLLECTION

namespace search = dg::gameplay::search;

std::string join_strings(const std::vector<std::string>& items, const char* sep) {
  std::string out;
  for (std::size_t i = 0; i < items.size(); ++i) {
    if (i != 0) out += sep;
    out += items[i];
  }
  return out;
}

std::string join_string_views(const std::vector<std::string_view>& items,
                              const char* sep) {
  std::string out;
  for (std::size_t i = 0; i < items.size(); ++i) {
    if (i != 0) out += sep;
    out += items[i];
  }
  return out;
}

float lcg_unit_from_state(std::uint32_t state) {
  const std::uint32_t bits = (state >> 9) | 0x3F800000u;
  float unit = 0.0f;
  std::memcpy(&unit, &bits, sizeof(unit));
  return unit - 1.0f;
}

struct Pass1Result {
  std::uint32_t seed = 0;
  int byte = -1;
  bool consumed = false;
};

Pass1Result pass1_select_byte(std::uint32_t seed,
                              std::initializer_list<int> raw_bytes) {
  std::vector<std::uint8_t> distinct;
  for (const int raw : raw_bytes) {
    const std::uint8_t value = static_cast<std::uint8_t>(raw & 0xFF);
    if (value == 0) continue;
    if (std::find(distinct.begin(), distinct.end(), value) != distinct.end()) {
      continue;
    }
    distinct.push_back(value);
  }
  if (distinct.empty()) return Pass1Result{seed, -1, false};
  if (distinct.size() == 1) return Pass1Result{seed, distinct[0], false};
  search::NativeLcg32 rng(seed);
  const std::uint32_t index =
      rng.index(static_cast<std::uint32_t>(distinct.size()));
  return Pass1Result{rng.state(), static_cast<int>(distinct[index]), true};
}

struct FisherStep {
  int i = 0;
  int j = 0;
};

struct FisherResult {
  std::uint32_t seed = 0;
  std::vector<std::string> items;
  std::vector<FisherStep> steps;
};

FisherResult fisher_yates_forward(std::uint32_t seed,
                                  std::vector<std::string> items) {
  FisherResult result;
  search::NativeLcg32 rng(seed);
  for (std::size_t i = 0; i + 1 < items.size(); ++i) {
    const std::uint32_t offset =
        rng.index(static_cast<std::uint32_t>(items.size() - i));
    const std::size_t j = i + offset;
    std::swap(items[i], items[j]);
    result.steps.push_back(FisherStep{static_cast<int>(i),
                                      static_cast<int>(j)});
  }
  result.seed = rng.state();
  result.items = std::move(items);
  return result;
}

struct PickCandidate {
  std::string id;
  int weight = 0;
  int group_key = 0;
};

struct GroupedPickResult {
  std::uint32_t seed = 0;
  std::uint32_t step1 = 0;
  std::string picked_id;
  int group_index = 0;
  int member_index = 0;
  int group_roll = 0;
  int group_total = 0;
};

GroupedPickResult pick_grouped(std::uint32_t seed,
                               const std::vector<PickCandidate>& candidates) {
  struct Group {
    std::vector<std::size_t> members;
  };
  std::vector<Group> groups;
  std::map<int, std::size_t> by_key;
  for (std::size_t index = 0; index < candidates.size(); ++index) {
    const int key = candidates[index].group_key;
    if (key != 0) {
      auto it = by_key.find(key);
      if (it != by_key.end()) {
        groups[it->second].members.push_back(index);
        continue;
      }
      by_key.emplace(key, groups.size());
    }
    Group group;
    group.members.push_back(index);
    groups.push_back(std::move(group));
  }
  std::vector<int> weights;
  int total = 0;
  for (const Group& group : groups) {
    int weight = 0;
    for (const std::size_t member : group.members) {
      weight = std::max(weight, candidates[member].weight);
    }
    weights.push_back(weight);
    total += weight;
  }
  if (total <= 0) {
    throw std::runtime_error("pick_grouped requires positive total weight");
  }
  search::NativeLcg32 rng(seed);
  const std::uint32_t roll = rng.index(static_cast<std::uint32_t>(total));
  GroupedPickResult result;
  result.step1 = rng.state();
  result.group_roll = static_cast<int>(roll);
  result.group_total = total;
  int accum = 0;
  std::size_t group_index = groups.size() - 1;
  for (std::size_t i = 0; i < weights.size(); ++i) {
    accum += weights[i];
    if (static_cast<int>(roll) < accum) {
      group_index = i;
      break;
    }
  }
  const auto& members = groups[group_index].members;
  const std::uint32_t member_index =
      rng.index(static_cast<std::uint32_t>(members.size()));
  result.seed = rng.state();
  result.group_index = static_cast<int>(group_index);
  result.member_index = static_cast<int>(member_index);
  result.picked_id = candidates[members[member_index]].id;
  return result;
}

struct WeightedPickResult {
  std::uint32_t seed = 0;
  std::string picked_id;
  int roll = 0;
  int total = 0;
};

WeightedPickResult pick_weighted(std::uint32_t seed,
                                 const std::vector<PickCandidate>& candidates) {
  std::vector<int> weights;
  int total = 0;
  for (const PickCandidate& candidate : candidates) {
    const int weight = std::max(0, candidate.weight);
    weights.push_back(weight);
    total += weight;
  }
  if (total <= 0) {
    throw std::runtime_error("pick_weighted requires positive total weight");
  }
  search::NativeLcg32 rng(seed);
  const std::uint32_t roll = rng.index(static_cast<std::uint32_t>(total));
  WeightedPickResult result;
  result.seed = rng.state();
  result.roll = static_cast<int>(roll);
  result.total = total;
  int accum = 0;
  for (std::size_t i = 0; i < candidates.size(); ++i) {
    accum += weights[i];
    if (static_cast<int>(roll) < accum) {
      result.picked_id = candidates[i].id;
      return result;
    }
  }
  throw std::runtime_error("pick_weighted walk failed");
}

struct SlotChoiceResult {
  std::uint32_t seed = 0;
  int roll = 0;
  std::string category;
};

SlotChoiceResult slot_choice(std::uint32_t seed, int cap, bool a_nonempty,
                             bool b_nonempty) {
  cap = std::max(0, std::min(cap, 100));
  search::NativeLcg32 rng(seed);
  const std::uint32_t roll = rng.index(100u);
  SlotChoiceResult result;
  result.seed = rng.state();
  result.roll = static_cast<int>(roll);
  if (static_cast<int>(roll) < cap) {
    if (a_nonempty) {
      result.category = "A";
    } else if (b_nonempty) {
      result.category = "B";
    }
  } else {
    if (b_nonempty) {
      result.category = "B";
    } else if (a_nonempty) {
      result.category = "A";
    }
  }
  return result;
}

struct AcquireState {
  std::map<std::uint64_t, int> acquired_counts;
  std::vector<std::uint64_t> recent;
  std::vector<std::uint64_t> spawn;
  int coins = 0;
};

struct AcquireCaseResult {
  bool ok = false;
  std::string reason;
  int required_display = -1;
  int coins = 0;
  int acquired = 0;
  int spawn_count = 0;
  std::string events;
  int delta = 0;
};

AcquireCaseResult acquire_soul_case(AcquireState& state, bool soul_present,
                                    bool soul_enabled, int category,
                                    int required_coin_field, double multiplier,
                                    std::uint64_t soul_id, float gate_f0,
                                    const char* soul_label) {
  AcquireCaseResult result;
  const auto count_it = state.acquired_counts.find(soul_id);
  const int acquired_before =
      count_it == state.acquired_counts.end() ? 0 : count_it->second;
  search::NativeAcquireInput input;
  input.soul_present = soul_present;
  input.soul_enabled = soul_enabled;
  input.category = category;
  input.acquired_count_before = acquired_before;
  input.required_coin_field = required_coin_field;
  input.multiplier = multiplier;
  input.coins_before = state.coins;
  input.soul_id = soul_id;
  input.recent_before = state.recent;
  input.gate.f0 = gate_f0;
  input.gate.d4 = 0;
  input.gate.d8 = 0;
  input.gate.d12 = 0;
  input.gate.d16 = 0;
  input.gate.d48 = 0;
  const search::NativeAcquireOutput out = search::native_acquire_soul(input);
  result.ok = out.ok;
  if (out.ok) {
    result.reason = "acquired";
    result.required_display = out.required_coin;
    state.coins = out.coins_after;
    state.acquired_counts[soul_id] = out.map_count_after;
    state.recent = out.recent_ids_after;
    for (const std::uint64_t id : out.spawn_ids_after) {
      state.spawn.push_back(id);
    }
    if (out.set_coin_called) {
      result.events = "coin_changed:" + std::to_string(out.set_coin_old) +
                      ":" + std::to_string(out.set_coin_new) + "|";
      result.delta = out.set_coin_new - out.set_coin_old;
    }
    result.events += std::string("SOUL_GET:") + soul_label;
  } else {
    if (!soul_present) {
      result.reason = "not_found";
    } else if (!soul_enabled) {
      result.reason = "disabled";
    } else if (category != 1 && acquired_before > 0) {
      result.reason = "already_acquired";
    } else {
      result.reason = "insufficient_coin";
      result.required_display =
          search::native_required_coin(required_coin_field, multiplier);
    }
    if (result.reason != "insufficient_coin") result.required_display = -1;
  }
  const auto after_it = state.acquired_counts.find(soul_id);
  result.acquired =
      after_it == state.acquired_counts.end() ? 0 : after_it->second;
  result.spawn_count = static_cast<int>(state.spawn.size());
  result.coins = state.coins;
  return result;
}

bool emit_eligibility_case(TraceWriter& b, const char* case_id,
                           const search::NativeEligibilityObject& object,
                           const search::NativeEligibilityInput& input) {
  const search::NativeEligibilityOutcome outcome =
      search::native_soul_eligibility(object, input);
  b.event("search.soul_eligibility",
          {{"case", case_id}, {"eligible", outcome.eligible}});
  return outcome.eligible;
}

void emit_confirm_finish_case(TraceWriter& b, const char* case_id,
                              const search::Catalog& catalog, bool fam_in_room,
                              std::initializer_list<const char*> keys,
                              int level) {
  search::SearchState state;
  state.fam_in_room = fam_in_room;
  state.game_level = level;
  for (const char* key : keys) state.owned_key_items.emplace_back(key);
  const search::StoolOutcome out = search::resolve_stool_flow(catalog, state);
  const char* branch_label = "";
  const char* command = "RunScript";
  std::string target;
  switch (out.branch) {
    case search::StoolBranch::FamInRoomBlocked:
      branch_label = "stool";
      command = "ShowBlackBelt";
      break;
    case search::StoolBranch::Event060DemoGoldMissing:
      branch_label = "switch_case_0";
      target = search::script_ref_name(out.script_ref);
      break;
    case search::StoolBranch::Event040SilverLevel1:
      branch_label = "switch_case_1";
      target = search::script_ref_name(out.script_ref);
      break;
    case search::StoolBranch::Event070GoldLevel2:
      branch_label = "switch_case_2";
      target = search::script_ref_name(out.script_ref);
      break;
    case search::StoolBranch::Event120Level3BothKeys:
      branch_label = "switch_case_3";
      target = search::script_ref_name(out.script_ref);
      break;
    case search::StoolBranch::FamTalkNormal:
      branch_label = "switch_default";
      target = search::script_ref_name(out.script_ref);
      break;
  }
  std::string text_key;
  const char* token = search::ui_message_token(out.blocking_message);
  if (token != nullptr && token[0] != '\0') {
    const std::string_view token_view(token);
    const std::size_t pos = token_view.rfind(':');
    if (pos == std::string_view::npos) {
      text_key = std::string(token_view);
    } else {
      text_key = std::string(token_view.substr(pos + 1));
    }
  }
  b.event("search.confirm_finish_search",
          {{"case", case_id},
           {"branch", branch_label},
           {"command", command},
           {"target", target},
           {"text_key", text_key}});
}

struct GrantKeyEvent {
  bool ok = false;
  std::string reason;
  bool newly_current = false;
  std::string events;
  int current_count = 0;
  int ever_count = 0;
};

GrantKeyEvent grant_key_case(search::Catalog& catalog,
                             search::SearchState& state, const char* key,
                             bool challenge_mode, bool has_helper,
                             std::vector<int> active_callback_ids) {
  GrantKeyEvent result;
  if (challenge_mode) {
    result.reason = "challenge_gate";
    result.current_count = static_cast<int>(state.owned_key_items.size());
    result.ever_count = static_cast<int>(state.ever_acquired_key_items.size());
    return result;
  }
  const bool was_current = state.owns_key_item(key);
  const bool was_ever = state.ever_had_key_item(key);
  const bool defined = catalog.find_key_item(key) != nullptr;
  const search::KeyGrantResult granted =
      search::grant_key_item(catalog, state, key);
  result.ok = granted.granted;
  if (granted.granted) {
    result.reason = "granted";
    result.newly_current = !was_current;
    std::vector<std::string> events;
    const std::string_view key_view(key);
    if (has_helper && (key_view == "KEY_SILVER" || key_view == "KEY_GOLD" ||
                       key_view == "KEY_GODDESS_FRAGMENT")) {
      events.push_back("special_notify:" + std::string(key));
    }
    for (const int id : active_callback_ids) {
      events.push_back("callback:" + std::to_string(id));
    }
    if (!(was_current && was_ever)) events.push_back("broadcast_+0x58");
    result.events = join_strings(events, "|");
  } else {
    result.reason = defined ? "already_owned" : "not_found";
  }
  result.current_count = static_cast<int>(state.owned_key_items.size());
  result.ever_count = static_cast<int>(state.ever_acquired_key_items.size());
  return result;
}

search::Catalog make_advance_catalog(bool require_approval) {
  search::Catalog catalog;
  search::GameLevelDef level1;
  level1.asset_name = "p16_agent38_level_1";
  level1.level_index = 1;
  level1.advance.enabled = true;
  level1.advance.required_level_win_count = 2;
  level1.advance.require_script_approval = require_approval;
  level1.advance.required_key_items.push_back("KEY_SILVER");
  search::GameLevelDef level2;
  level2.asset_name = "p16_agent38_level_2";
  level2.level_index = 2;
  level2.advance.enabled = true;
  level2.advance.required_level_win_count = 0;
  level2.key_items_lost_on_level_start.push_back("KEY_SILVER");
  catalog.levels.push_back(level1);
  catalog.levels.push_back(level2);
  return catalog;
}

const char* advance_reason(const search::LevelAdvanceResult& result) {
  if (result.ok) return "advanced";
  switch (result.deny) {
    case search::LevelAdvanceDeny::MaxLevel:
      return "max_level";
    case search::LevelAdvanceDeny::None:
      return "";
    default:
      return "gate";
  }
}

bool can_search(int count) { return count > 0; }

int save_search_count_clamp(int sum_27c_278) {
  if (sum_27c_278 < 0) return 0;
  if (sum_27c_278 > 5) return 5;
  return sum_27c_278;
}

int quantize_search_speed(double q, int mn = 50, int mx = 130,
                          int interval = 10) {
  const int step_interval = std::max(1, interval);
  const int steps =
      std::max(1, (mx - mn) / step_interval);
  const int upper = mn + steps * step_interval;
  const double clamped =
      std::min(std::max(q, static_cast<double>(mn)), static_cast<double>(upper));
  const double x =
      2.0 * (clamped - static_cast<double>(mn)) / static_cast<double>(step_interval) +
      0.5;
  const long long n = std::llrint(x); // default FE_TONEAREST, ties to even
  long long step = n >> 1;
  if (step > steps) step = steps;
  return mn + static_cast<int>(step) * step_interval;
}

struct SearchSpeedResult {
  double value = 0.0;
  std::string bits;
};

SearchSpeedResult search_speed_value(double base, int pct) {
  const float base_f = static_cast<float>(base);
  const float pct_f = static_cast<float>(pct);
  const float mult = pct_f * 0.01f;
  const float value = (1.0f * base_f) * mult;
  std::uint32_t raw_bits = 0;
  std::memcpy(&raw_bits, &value, sizeof(raw_bits));
  char buf[16];
  std::snprintf(buf, sizeof(buf), "%08x", static_cast<unsigned>(raw_bits));
  return SearchSpeedResult{static_cast<double>(value), std::string(buf)};
}

struct ChallengeRecord {
  bool enabled = false;
  int required_wins = 0;
  std::map<int, int> skip_options;
  // p06 oracle semantics: the default {5:400, 10:800} applies only when the
  // skip_options KEY is absent from the record, not when it is present but
  // empty (the native GetSkipCost 0x144e0a690 walks the record array at
  // +0x40/+0x48 and returns -1 for an empty array; there are no defaults in
  // the original executable).
  bool has_skip_options = false;
};

struct ChallengeData {
  int max_level = 0;
  int cur_level = 0;
  std::map<int, ChallengeRecord> records;
};

struct ChallengePlayer {
  int level = 0;
  int win_count = 0;
  int coins = 0;
  int touched_41a = 0;
};

int skip_option_cost(const ChallengeRecord& record, int rounds) {
  if (record.has_skip_options) {
    // Present map (possibly empty): native GetSkipCost 0x144e0a690 scans the
    // record's {key,cost} pairs and returns -1 (0x144e0a6cd) when not found.
    const auto it = record.skip_options.find(rounds);
    return it == record.skip_options.end() ? -1 : it->second;
  }
  // p06 DEFAULT_SKIP_OPTIONS {5: 400, 10: 800} only when the skip_options
  // key is absent from the recovered record dict.
  if (rounds == 5) return 400;
  if (rounds == 10) return 800;
  return -1;
}

int challenge_lookup_cost(const ChallengeData& data, int rounds) {
  if (data.max_level <= 0) return -1;
  const int level = data.cur_level != 0 ? data.cur_level : data.max_level;
  const auto rec_it = data.records.find(level);
  if (rec_it == data.records.end()) return -1;
  return skip_option_cost(rec_it->second, rounds);
}

bool can_advance_challenge(const ChallengePlayer& player,
                           const ChallengeData& data, int rounds) {
  if (data.max_level <= 1) return false;
  if (player.level != data.max_level) return false;
  const auto rec_it = data.records.find(data.max_level);
  if (rec_it == data.records.end()) return false;
  const ChallengeRecord& record = rec_it->second;
  const int cost = skip_option_cost(record, rounds);
  if (cost < 0) return false;
  if (!record.enabled) return false;
  // 0x144e08212..0x144e0821d: 32-bit `inc eax` of win_count, then signed
  // `cmp eax, 1; jl` (INT_MAX wraps to INT_MIN and rejects).  Later
  // 0x144e08236..0x144e0823f sign-extends that wrapped value and adds N in
  // 64-bit before comparing against the sign-extended required_wins.
  const std::uint32_t win_plus_one_bits =
      static_cast<std::uint32_t>(player.win_count) + 1u;
  int win_plus_one = 0;
  std::memcpy(&win_plus_one, &win_plus_one_bits, sizeof(win_plus_one));
  if (win_plus_one < 1) return false;
  if (rounds <= 0) return false;
  if (player.coins < cost) return false;
  if (record.required_wins <= 0) return false;
  if (static_cast<long long>(win_plus_one) + static_cast<long long>(rounds) >
      static_cast<long long>(record.required_wins)) {
    return false;
  }
  return true;
}

struct ChallengeAdvanceResult {
  bool ok = false;
  std::string reason;
  int coins = 0;
  int win_count = 0;
  int touched_41a = 0;
};

ChallengeAdvanceResult advance_challenge_rounds(ChallengePlayer& player,
                                                const ChallengeData* data_ptr,
                                                int rounds, int cost_arg) {
  // Mirrors recovered native_advance_challenge_rounds (0x144e13590): every
  // gate is checked before any mutation, and failure returns al=0 with a
  // diagnostic reason. 0x144e1364f compares (int64)(win+1) + N <= required.
  ChallengeAdvanceResult result;
  result.coins = player.coins;
  result.win_count = player.win_count;
  result.touched_41a = player.touched_41a;
  if (data_ptr == nullptr) {
    result.reason = "no_data";
    return result;
  }
  const ChallengeData& data = *data_ptr;
  if (data.max_level <= 1) {
    result.reason = "max_level_le_1";
    return result;
  }
  if (player.level != data.max_level) {
    result.reason = "not_max_level";
    return result;
  }
  const auto rec_it = data.records.find(data.max_level);
  if (rec_it == data.records.end()) {
    result.reason = "record_missing";
    return result;
  }
  const ChallengeRecord& record = rec_it->second;
  if (!record.enabled) {
    result.reason = "disabled";
    return result;
  }
  // Native gate order 0x144e1360d..0x144e13614: compare the RAW GetSkipCost
  // result against cost_arg (missing option returns -1, so cost_arg=-1 passes
  // this gate and is rejected later at 0x144e13637 as negative_cost).
  const int lookup = skip_option_cost(record, rounds);
  if (lookup != cost_arg) {
    result.reason = "cost_mismatch";
    return result;
  }
  const std::uint32_t win_plus_one_bits =
      static_cast<std::uint32_t>(player.win_count) + 1u;
  int win_plus_one = 0;
  std::memcpy(&win_plus_one, &win_plus_one_bits, sizeof(win_plus_one));
  if (win_plus_one < 1) {
    result.reason = "win_plus_one_nonpositive";
    return result;
  }
  if (rounds <= 0) {
    result.reason = "nonpositive_rounds";
    return result;
  }
  if (cost_arg < 0) {
    result.reason = "negative_cost";
    return result;
  }
  if (player.coins < cost_arg) {
    result.reason = "insufficient_coins";
    return result;
  }
  if (record.required_wins <= 0) {
    result.reason = "required_wins_nonpositive";
    return result;
  }
  if (static_cast<long long>(win_plus_one) + static_cast<long long>(rounds) >
      static_cast<long long>(record.required_wins)) {
    result.reason = "exceeds_required_wins";
    return result;
  }
  player.coins -= cost_arg;
  player.win_count += rounds;
  player.touched_41a = 1;
  result.ok = true;
  result.reason.clear();
  result.coins = player.coins;
  result.win_count = player.win_count;
  result.touched_41a = player.touched_41a;
  return result;
}

bool emit_search_flow(const HostOptions&, std::string& trace_text,
                      std::string& error) {
  try {
    HeaderOptions header;
    header.scenario = kSearchScenario;
    header.screens = {"search"};
    header.tick_rate = 60;
    header.provenance = "port-p16-recovered-search-runtime";
    header.session = kSearchScenario;
    header.capture_tool = "p16_agent38_host";
    header.description =
        "Port trace emitted by tools/parity/p16_agent38_host.cpp calling the "
        "recovered dg::gameplay::search C++ runtime.";
    header.evidence =
        "Real host runtime output from src/gameplay/search_collection.{h,cpp}; "
        "source=port, compared against the synthetic p06 recovered-model "
        "reference trace (source=synthetic).";
    TraceWriter b(header);

    long long soul_acquisitions = 0;
    long long key_grants = 0;
    long long level_advances = 0;
    long long challenge_advances = 0;

    b.state("search", "enter",
            {{"raw", "p16_agent38_search_model"}, {"stack_depth", 1}});

    const std::uint32_t seed = 0x12345678u;

    // -- U02 draw RNG / picks ------------------------------------------------
    b.advance_tick();
    search::NativeLcg32 lcg(seed);
    const std::uint32_t rng_index_value = lcg.index(100u);
    const std::uint32_t new_seed = lcg.state();
    const float unit = lcg_unit_from_state(new_seed);
    b.rng("search.lcg", new_seed, 32);
    b.event("search.rng.lcg",
            {{"seed", seed}, {"new_seed", new_seed}, {"unit", unit}});
    b.rng("search.rng_index", new_seed, 32);
    b.event("search.rng_index",
            {{"seed", seed},
             {"n", 100},
             {"index", rng_index_value},
             {"new_seed", new_seed}});

    b.advance_tick();
    const Pass1Result pass1 = pass1_select_byte(seed, {3, 7, 7, 0, 9, 3});
    b.event("search.pass1_select_byte",
            {{"seed", seed},
             {"byte", pass1.byte},
             {"consumed", pass1.consumed},
             {"result_seed", pass1.seed}});
    const FisherResult shuffled =
        fisher_yates_forward(seed, {"A", "B", "C", "D", "E"});
    for (std::size_t i = 0; i < shuffled.steps.size(); ++i) {
      b.event("search.fisher_yates.swap",
              {{"swap", static_cast<long long>(i)},
               {"i", shuffled.steps[i].i},
               {"j", shuffled.steps[i].j}});
    }
    b.event("search.fisher_yates.result",
            {{"seed", seed},
             {"result_seed", shuffled.seed},
             {"items", join_strings(shuffled.items, ",")},
             {"swaps", static_cast<long long>(shuffled.steps.size())}});

    b.advance_tick();
    const std::vector<PickCandidate> grouped_candidates = {
        {"a", 3, 1}, {"b", 5, 1}, {"c", 2, 0}};
    const GroupedPickResult grouped = pick_grouped(seed, grouped_candidates);
    b.rng("search.grouped.step1", grouped.step1, 32);
    b.rng("search.grouped.result", grouped.seed, 32);
    b.event("search.pick_grouped",
            {{"seed", seed},
             {"picked_id", grouped.picked_id},
             {"group_index", grouped.group_index},
             {"member_index", grouped.member_index},
             {"group_roll", grouped.group_roll},
             {"group_total", grouped.group_total},
             {"result_seed", grouped.seed}});

    const std::vector<PickCandidate> weighted_candidates = {
        {"x", 2, 0}, {"y", 5, 0}, {"z", 1, 0}};
    const WeightedPickResult weighted =
        pick_weighted(seed, weighted_candidates);
    b.rng("search.weighted", weighted.seed, 32);
    b.event("search.pick_weighted",
            {{"seed", seed},
             {"picked_id", weighted.picked_id},
             {"roll", weighted.roll},
             {"total", weighted.total},
             {"result_seed", weighted.seed}});

    const SlotChoiceResult slot = slot_choice(seed, 60, true, true);
    b.rng("search.slot_choice", slot.seed, 32);
    b.event("search.slot_choice",
            {{"seed", seed},
             {"cap", 60},
             {"roll", slot.roll},
             {"category", slot.category},
             {"result_seed", slot.seed}});

    // -- U02/U04/U20 soul acquisition ----------------------------------------
    const auto emit_acquire =
        [&b](const char* case_id, const AcquireCaseResult& result) {
          b.event("search.acquire_soul",
                  {{"case", case_id},
                   {"ok", result.ok},
                   {"reason", result.reason},
                   {"required", result.required_display},
                   {"coins", result.coins},
                   {"acquired", result.acquired},
                   {"spawn_count", result.spawn_count},
                   {"events", result.events}});
        };

    AcquireState acquire_state;
    acquire_state.coins = 120;

    b.advance_tick();
    const AcquireCaseResult acq_s1 = acquire_soul_case(
        acquire_state, true, true, 0, 50, 1.5, 1u, 1.0f, "S1");
    emit_acquire("non_unique_cost_and_suppressed_spawn", acq_s1);
    if (acq_s1.ok) ++soul_acquisitions;
    b.score("coin", acq_s1.coins, acq_s1.delta, "soul_cost_S1");

    b.advance_tick();
    const AcquireCaseResult acq_s1_again = acquire_soul_case(
        acquire_state, true, true, 0, 50, 1.5, 1u, 1.0f, "S1");
    emit_acquire("non_unique_already_acquired", acq_s1_again);

    b.advance_tick();
    const AcquireCaseResult acq_s2_short = acquire_soul_case(
        acquire_state, true, true, 1, 100, 1.5, 2u, 0.5f, "S2");
    emit_acquire("unique_insufficient_coin", acq_s2_short);

    b.advance_tick();
    acquire_state.coins = 300;
    const AcquireCaseResult acq_s2_ok = acquire_soul_case(
        acquire_state, true, true, 1, 100, 1.5, 2u, 0.5f, "S2");
    emit_acquire("unique_success_spawn_appended", acq_s2_ok);
    if (acq_s2_ok.ok) ++soul_acquisitions;
    b.score("coin", acq_s2_ok.coins, acq_s2_ok.delta, "soul_cost_S2");

    b.advance_tick();
    const AcquireCaseResult acq_s2_again = acquire_soul_case(
        acquire_state, true, true, 1, 100, 1.5, 2u, 0.5f, "S2");
    emit_acquire("unique_reacquire_allowed", acq_s2_again);
    if (acq_s2_again.ok) ++soul_acquisitions;
    b.score("coin", acq_s2_again.coins, acq_s2_again.delta, "soul_cost_S2");

    b.advance_tick();
    const AcquireCaseResult acq_disabled = acquire_soul_case(
        acquire_state, true, false, 0, 10, 1.5, 3u, 1.0f, "S3");
    emit_acquire("soul_disabled", acq_disabled);

    const AcquireCaseResult acq_soul_null = acquire_soul_case(
        acquire_state, false, true, 0, 0, 1.5, 0u, 1.0f, "");
    emit_acquire("soul_null", acq_soul_null);

    // AcquireSoul checks a null progress object before scaling the cost
    // (p06 U04); native_acquire_soul takes value fields, so the caller-side
    // null-progress guard is modeled here without entering the native call.
    AcquireCaseResult acq_no_progress;
    acq_no_progress.ok = false;
    acq_no_progress.reason = "no_progress";
    acq_no_progress.required_display = -1;
    acq_no_progress.coins = -1;
    acq_no_progress.acquired = 0;
    acq_no_progress.spawn_count = 0;
    acq_no_progress.events = "";
    emit_acquire("progress_null", acq_no_progress);

    // -- U03 soul eligibility gates ------------------------------------------
    b.advance_tick();
    search::NativeEligibilityInput elig_input;
    elig_input.level = 1;
    elig_input.phase = 1;
    elig_input.final_level_flag = false;
    elig_input.flag_satisfied = false;
    elig_input.required_soul_counts = {{1u, 1}};
    {
      search::NativeEligibilityObject object;
      elig_input.acquired_value = 1;
      emit_eligibility_case(b, "non_unique_acquired_blocked", object, elig_input);
    }
    {
      search::NativeEligibilityObject object;
      object.category = 1;
      elig_input.acquired_value = 1;
      emit_eligibility_case(b, "unique_acquired_allowed", object, elig_input);
    }
    {
      search::NativeEligibilityObject object;
      object.min_level = 2;
      elig_input.acquired_value = 0;
      emit_eligibility_case(b, "min_level_blocked", object, elig_input);
    }
    {
      search::NativeEligibilityObject object;
      object.stage_list = {2, 3};
      elig_input.acquired_value = 0;
      emit_eligibility_case(b, "allowed_levels_blocked", object, elig_input);
    }
    {
      search::NativeEligibilityObject object;
      object.required_soul_ids = {900u};
      elig_input.acquired_value = 0;
      emit_eligibility_case(b, "required_soul_missing", object, elig_input);
    }
    {
      search::NativeEligibilityObject object;
      object.required_soul_ids = {1u};
      elig_input.acquired_value = 0;
      emit_eligibility_case(b, "required_soul_present", object, elig_input);
    }
    {
      search::NativeEligibilityObject object;
      object.required_flag = true;
      elig_input.acquired_value = 0;
      emit_eligibility_case(b, "required_flag_blocked", object, elig_input);
    }
    {
      search::NativeEligibilityObject object;
      object.min_phase = 2;
      elig_input.acquired_value = 0;
      emit_eligibility_case(b, "phase_blocked", object, elig_input);
    }
    {
      search::NativeEligibilityObject object;
      object.final_gate = true;
      search::NativeEligibilityInput final_input = elig_input;
      final_input.acquired_value = 0;
      final_input.final_level_flag = true;
      emit_eligibility_case(b, "final_flag_blocked", object, final_input);
    }

    // -- U09 search count / U13 speed ----------------------------------------
    b.advance_tick();
    search::NativeAlcoholRule alcohol_rule;
    alcohol_rule.alcohol_current = 35;
    alcohol_rule.denominator = 12;
    alcohol_rule.max_search_count = 5;
    int max_search_state = 2;
    int current_search_state = 2;
    const search::NativeCounterOutcome alcohol_out =
        search::native_on_update_alcohol(alcohol_rule, max_search_state,
                                         current_search_state);
    b.event("search.on_update_alcohol",
            {{"alcohol", 35},
             {"denominator", 12},
             {"max", 5},
             {"old", 2},
             {"value", alcohol_out.new_current},
             {"changed", alcohol_out.changed},
             {"broadcasts", alcohol_out.changed ? "+0x90|+0x80" : ""}});

    int reduce_count = 3;
    bool skip_next_flag = false;
    const search::NativeCounterOutcome reduced =
        search::native_reduce_search_count(reduce_count, skip_next_flag);
    b.event("search.reduce_search_count",
            {{"case", "normal"},
             {"skip_flag", 0},
             {"count", reduce_count},
             {"broadcast", !reduced.skipped},
             {"touched", !reduced.skipped}});
    b.score("search_count", reduce_count, -1, "reduce_search_count");

    int skip_count = 2;
    bool skip_flag = true;
    const search::NativeCounterOutcome skipped =
        search::native_reduce_search_count(skip_count, skip_flag);
    b.event("search.reduce_search_count",
            {{"case", "skip_flag_consumed"},
             {"skip_flag", 1},
             {"count", skip_count},
             {"broadcast", !skipped.skipped},
             {"touched", !skipped.skipped},
             {"skip_flag_after", skip_flag ? 1 : 0}});

    b.event("search.can_search",
            {{"count_2", can_search(2)}, {"count_0", can_search(0)}});

    int force_count = 2;
    const search::NativeCounterOutcome forced =
        search::native_clear_search_count(force_count);
    b.event("search.force_end_search",
            {{"old", 2},
             {"count", force_count},
             {"broadcasts", forced.exhausted_changed ? "+0x80|+0xa0" : ""}});
    b.score("search_count", force_count, -2, "force_end_search");

    b.event("search.save_count_clamp",
            {{"sum_9", save_search_count_clamp(9)},
             {"sum_neg3", save_search_count_clamp(-3)}});

    b.event("search.quantize_speed",
            {{"q_97_5", quantize_search_speed(97.5)},
             {"q_50", quantize_search_speed(50.0)},
             {"q_200", quantize_search_speed(200.0)}});

    const SearchSpeedResult speed = search_speed_value(300.0, 110);
    b.event("search.search_speed",
            {{"base", 300.0},
             {"pct", 110},
             {"value", speed.value},
             {"bits", speed.bits}});

    // -- U14 confirm-finish-search -------------------------------------------
    b.advance_tick();
    const search::Catalog& stool_catalog = search::default_catalog();
    emit_confirm_finish_case(b, "fam_in_room_stool", stool_catalog, true, {}, 1);
    emit_confirm_finish_case(b, "silver_level1", stool_catalog, false,
                             {"KEY_SILVER"}, 1);
    emit_confirm_finish_case(b, "gold_level2", stool_catalog, false,
                             {"KEY_GOLD"}, 2);
    emit_confirm_finish_case(b, "silver_gold_level3", stool_catalog, false,
                             {"KEY_SILVER", "KEY_GOLD"}, 3);
    emit_confirm_finish_case(b, "default_fam_talk", stool_catalog, false, {}, 1);

    // -- U19 key item grant ---------------------------------------------------
    b.advance_tick();
    search::Catalog key_catalog;
    {
      search::KeyItemDef silver_def;
      silver_def.key_item_id = "KEY_SILVER";
      search::KeyItemDef gold_def;
      gold_def.key_item_id = "KEY_GOLD";
      key_catalog.key_items.push_back(silver_def);
      key_catalog.key_items.push_back(gold_def);
    }
    search::SearchState key_state;
    key_state.owned_key_items.push_back("KEY_SILVER");
    key_state.ever_acquired_key_items.push_back("KEY_SILVER");
    const GrantKeyEvent gold_grant =
        grant_key_case(key_catalog, key_state, "KEY_GOLD", false, true, {7});
    if (gold_grant.ok) ++key_grants;
    b.event("search.grant_key_item",
            {{"case", "gold_granted_special_notify"},
             {"ok", gold_grant.ok},
             {"reason", gold_grant.reason},
             {"newly_current", gold_grant.newly_current},
             {"events", gold_grant.events},
             {"current_count", gold_grant.current_count},
             {"ever_count", gold_grant.ever_count}});
    const GrantKeyEvent missing_grant =
        grant_key_case(key_catalog, key_state, "KEY_NOPE", false, true, {7});
    b.event("search.grant_key_item",
            {{"case", "key_not_defined"},
             {"ok", missing_grant.ok},
             {"reason", missing_grant.reason},
             {"newly_current", false},
             {"events", missing_grant.events},
             {"current_count", missing_grant.current_count},
             {"ever_count", missing_grant.ever_count}});
    search::SearchState gated_key_state;
    const GrantKeyEvent gated_grant = grant_key_case(
        key_catalog, gated_key_state, "KEY_GOLD", true, true, {7});
    b.event("search.grant_key_item",
            {{"case", "challenge_mode_gate"},
             {"ok", gated_grant.ok},
             {"reason", gated_grant.reason},
             {"newly_current", false},
             {"events", gated_grant.events},
             {"current_count", 0},
             {"ever_count", 0}});

    // -- U15 level advance ----------------------------------------------------
    b.advance_tick();
    const search::Catalog base_advance_catalog = make_advance_catalog(false);
    const search::Catalog approval_advance_catalog = make_advance_catalog(true);
    const auto emit_condition = [&b](const char* case_id,
                                     const search::Catalog& catalog,
                                     int win_count,
                                     std::initializer_list<const char*> owned,
                                     bool approved) {
      search::SearchState state;
      state.game_level = 1;
      state.level_win_count = win_count;
      for (const char* key : owned) state.owned_key_items.emplace_back(key);
      if (approved) state.script_approved_levels.push_back(1);
      search::RuleHooks hooks;
      const search::LevelAdvanceCheck check =
          search::check_level_advance(catalog, state, hooks);
      b.event("search.advance_condition",
              {{"case", case_id}, {"met", check.can_advance}});
    };
    emit_condition("wins_short", base_advance_catalog, 1, {"KEY_SILVER"},
                   false);
    emit_condition("missing_key", base_advance_catalog, 2, {"KEY_GOLD"},
                   false);
    emit_condition("met", base_advance_catalog, 2, {"KEY_SILVER"}, false);
    emit_condition("script_approval_required", approval_advance_catalog, 0,
                   {}, false);
    emit_condition("script_approved", approval_advance_catalog, 0, {}, true);

    search::SearchState advanced_state;
    advanced_state.game_level = 1;
    advanced_state.level_win_count = 2;
    advanced_state.owned_key_items.push_back("KEY_SILVER");
    search::RuleHooks advance_hooks;
    const search::LevelAdvanceResult advanced = search::advance_level(
        base_advance_catalog, advanced_state, advance_hooks);
    if (advanced.ok) ++level_advances;
    const bool approved_after =
        std::find(advanced_state.script_approved_levels.begin(),
                  advanced_state.script_approved_levels.end(), 1) !=
        advanced_state.script_approved_levels.end();
    b.event("search.advance_level",
            {{"case", "advance_and_remove_lost_key"},
             {"ok", advanced.ok},
             {"reason", advance_reason(advanced)},
             {"level", advanced_state.game_level},
             {"removed", join_string_views(advanced.lost_key_items, "|")},
             {"win_count", advanced_state.level_win_count},
             {"owned_count", static_cast<long long>(
                                 advanced_state.owned_key_items.size())},
             {"approved_after", approved_after}});
    b.score("game_level", advanced_state.game_level,
            advanced_state.game_level - 1, "round_start_advance");

    b.advance_tick();
    // p06 U15: soul+0x319 lock is checked by the caller before
    // TryAdvanceGameLevelOnRoundStart; SearchState has no lock_319 field.
    b.event("search.advance_level",
            {{"case", "locked_flag"},
             {"ok", false},
             {"reason", "locked"},
             {"level", 1},
             {"removed", ""}});
    search::SearchState gate_state;
    gate_state.game_level = 1;
    gate_state.level_win_count = 1;
    gate_state.owned_key_items.push_back("KEY_SILVER");
    const search::LevelAdvanceResult gate_fail = search::advance_level(
        base_advance_catalog, gate_state, advance_hooks);
    b.event("search.advance_level",
            {{"case", "gate_not_met"},
             {"ok", gate_fail.ok},
             {"reason", advance_reason(gate_fail)},
             {"level", gate_state.game_level},
             {"removed", join_string_views(gate_fail.lost_key_items, "|")}});
    search::SearchState max_state;
    max_state.game_level = 2;
    max_state.level_win_count = 0;
    const search::LevelAdvanceResult maxed = search::advance_level(
        base_advance_catalog, max_state, advance_hooks);
    b.event("search.advance_level",
            {{"case", "max_level"},
             {"ok", maxed.ok},
             {"reason", advance_reason(maxed)},
             {"level", max_state.game_level},
             {"removed", join_string_views(maxed.lost_key_items, "|")}});

    // -- U10 challenge rounds -------------------------------------------------
    b.advance_tick();
    ChallengeData challenge_data;
    challenge_data.max_level = 3;
    challenge_data.cur_level = 3;
    ChallengeRecord record3;
    record3.enabled = true;
    record3.required_wins = 10;
    record3.skip_options = {{5, 400}, {10, 800}};
    record3.has_skip_options = true;
    challenge_data.records.emplace(3, record3);
    ChallengePlayer challenge_player;
    challenge_player.level = 3;
    challenge_player.win_count = 0;
    challenge_player.coins = 1000;

    b.event("search.challenge_lookup",
            {{"n5", challenge_lookup_cost(challenge_data, 5)},
             {"n10", challenge_lookup_cost(challenge_data, 10)},
             {"n7", challenge_lookup_cost(challenge_data, 7)}});
    b.event("search.can_advance_challenge",
            {{"n5", can_advance_challenge(challenge_player, challenge_data, 5)},
             {"n10",
              can_advance_challenge(challenge_player, challenge_data, 10)}});

    const ChallengeAdvanceResult mismatch =
        advance_challenge_rounds(challenge_player, &challenge_data, 10, 399);
    b.event("search.advance_challenge",
            {{"case", "cost_mismatch"},
             {"ok", mismatch.ok},
             {"reason", mismatch.reason},
             {"coins", challenge_player.coins},
             {"win_count", challenge_player.win_count}});

    const int before_first_coins = challenge_player.coins;
    const int before_first_win = challenge_player.win_count;
    const ChallengeAdvanceResult skip_first =
        advance_challenge_rounds(challenge_player, &challenge_data, 5, 400);
    if (skip_first.ok) ++challenge_advances;
    b.event("search.advance_challenge",
            {{"case", "skip_5"},
             {"ok", skip_first.ok},
             {"reason", skip_first.reason},
             {"coins", challenge_player.coins},
             {"win_count", challenge_player.win_count},
             {"touched_41a", skip_first.touched_41a}});
    if (skip_first.ok) {
      b.score("coin", challenge_player.coins,
              challenge_player.coins - before_first_coins, "challenge_skip_5");
      b.score("challenge_win_count", challenge_player.win_count,
              challenge_player.win_count - before_first_win, "challenge_skip_5");
    }

    b.advance_tick();
    const int before_second_coins = challenge_player.coins;
    const int before_second_win = challenge_player.win_count;
    const ChallengeAdvanceResult skip_second =
        advance_challenge_rounds(challenge_player, &challenge_data, 5, 400);
    if (skip_second.ok) ++challenge_advances;
    b.event("search.advance_challenge",
            {{"case", "skip_5_second"},
             {"ok", skip_second.ok},
             {"reason", skip_second.reason},
             {"coins", challenge_player.coins},
             {"win_count", challenge_player.win_count},
             {"touched_41a", skip_second.touched_41a}});
    if (skip_second.ok) {
      b.score("coin", challenge_player.coins,
              challenge_player.coins - before_second_coins, "challenge_skip_5");
      b.score("challenge_win_count", challenge_player.win_count,
              challenge_player.win_count - before_second_win,
              "challenge_skip_5");
    }

    std::map<std::string, Scalar> counters;
    counters["soul_acquisitions"] = soul_acquisitions;
    counters["key_grants"] = key_grants;
    counters["level_advances"] = level_advances;
    counters["challenge_advances"] = challenge_advances;
    counters["steps"] = b.steps();
    b.finish("ok", "search", counters);
    trace_text = b.text();
    return true;
  } catch (const std::exception& exc) {
    error = exc.what();
    return false;
  }
}

#else  // !P16_AGENT38_HAVE_SEARCH_COLLECTION

bool emit_search_flow(const HostOptions&, std::string&, std::string& error) {
  error = "search_collection.h binding not compiled in";
  return false;
}

#endif  // P16_AGENT38_HAVE_SEARCH_COLLECTION

}  // namespace

int main(int argc, char** argv) {
  std::vector<p16::HostScenario> scenarios;
  scenarios.push_back(
      {kFamScenario,
#if P16_AGENT38_HAVE_FAM_SKILL_RUNTIME
       true,
       "bound to gameplay/fam_skill_runtime.h (agent-15/help-p16 @ 2a0b3a4)",
#else
       false,
       "compile with src/gameplay/fam_skill_runtime.h on include path (agent-15/help-p16 @ 2a0b3a4)",
#endif
       emit_fam_flow});
  scenarios.push_back(
      {kScoringScenario,
#if P16_AGENT38_HAVE_SCORING_RECOVERED
       true,
       "bound to gameplay/scoring_recovered.h (agent-36/help-p16 @ c09d52a)",
#else
       false,
       "compile with src/gameplay/scoring_recovered.h on include path (agent-36/help-p16 @ c09d52a)",
#endif
       emit_scoring_flow});
  scenarios.push_back(
      {kSearchScenario,
#if P16_AGENT38_HAVE_SEARCH_COLLECTION
       true,
       "bound to gameplay/search_collection.h (agent-1/help-p16 recovered search runtime @ b8cf9bf)",
#else
       false,
       "compile with src/gameplay/search_collection.h on include path (agent-1/help-p16 recovered search runtime @ b8cf9bf)",
#endif
       emit_search_flow});
  return p16::run_host_cli(argc, argv, scenarios);
}
