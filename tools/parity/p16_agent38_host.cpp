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
//   * search_flow  -> agent-1/help-p16 recovered search runtime once pushed;
//     otherwise reported unavailable (exit 3)
//
// A `source: "port"` trace is only emitted by an available, linked runtime
// binding.  Unavailable scenarios return exit code 3 with a precise reason so
// the Python runner reports BLOCKED rather than a fabricated pass.
#include "p16_agent38_host_hook.h"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <map>
#include <stdexcept>
#include <string>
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

bool emit_search_flow(const HostOptions&, std::string&, std::string& error) {
  error = "Search recovered runtime binding not implemented on this branch";
  return false;
}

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
      {kSearchScenario, false,
       "agent-1/help-p16 search runtime binding pending (see reports/helpers/p16-agent-38.md)",
       emit_search_flow});
  return p16::run_host_cli(argc, argv, scenarios);
}
