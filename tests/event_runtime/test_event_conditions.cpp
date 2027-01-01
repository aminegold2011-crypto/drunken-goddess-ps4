// r14 condition provider tests: all 38 decoded BCS_ChobiCondition_* classes,
// core CBS_Condition_* passthrough, identifier matching, save/level/fam/g02
// bridges and the ConditionEvaluator provider chain.
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <memory>
#include <set>
#include <string>
#include <utility>
#include <vector>

#include "dg/event_runtime/condition_providers.hpp"
#include "gameplay/data/loader.h"
#include "gameplay/data/model.h"
#ifdef DG_EVENT_RUNTIME_HAVE_BAR_RULES
#include "gameplay/bar_rules.h"
#endif
#ifdef DG_EVENT_RUNTIME_HAVE_FAM_RUNTIME
#include "gameplay/fam_runtime.h"
#endif
#include "gameplay/search_collection.h"
#include "test_framework.h"

#ifndef DG_EVENT_RUNTIME_SOURCE_DIR
#define DG_EVENT_RUNTIME_SOURCE_DIR "."
#endif

namespace {

namespace er = dg::event_runtime;
namespace save = dg::save;
namespace story = dg::story;
namespace gdata = dg::gameplay::data;
namespace gsearch = dg::gameplay::search;
namespace gscoring = dg::gameplay::scoring;
using save::Json;

Json props(std::initializer_list<std::pair<const char*, Json>> items) {
  Json::Object object;
  for (const auto& item : items) {
    object[item.first] = item.second;
  }
  return Json(std::move(object));
}

bool eval(const er::RuntimeState& state, const char* class_name,
          const Json& properties = Json::object()) {
  const std::optional<bool> result =
      er::evaluate_runtime_condition(state, class_name, properties);
  return result.has_value() && *result;
}

std::string chobi(const char* short_name) {
  return std::string("BCS_ChobiCondition_") + short_name;
}

std::string source_path(const char* relative) {
  return std::string(DG_EVENT_RUNTIME_SOURCE_DIR) + "/" + relative;
}

}  // namespace

TEST_CASE("event_conditions.runtime_class_table_and_core_fallback") {
  const std::vector<std::string>& classes = er::runtime_condition_classes();
  CHECK_EQ(classes.size(), std::size_t(38));
  std::set<std::string> unique;
  for (std::size_t i = 0; i < classes.size(); ++i) {
    CHECK(classes[i].rfind("BCS_ChobiCondition_", 0) == 0);
    unique.insert(classes[i]);
    if (i > 0) {
      CHECK(classes[i - 1] < classes[i]);
    }
  }
  CHECK_EQ(unique.size(), std::size_t(38));

  const er::RuntimeState state = er::make_runtime_state();
  for (const std::string& class_name : classes) {
    const std::optional<bool> result =
        er::evaluate_runtime_condition(state, class_name, Json::object());
    CHECK(result.has_value());
  }

  // Core CBS_Condition_* predicates stay VM-native and unknown names fall
  // through to the next provider.
  for (const char* class_name :
       {"CBS_Condition_ArgBool", "CBS_Condition_ArgInt",
        "CBS_Condition_ResultIndex", "BCS_ChobiCondition_NotAClass",
        "BCS_ChobiCommand_PlaySE"}) {
    CHECK(!er::evaluate_runtime_condition(state, class_name, Json::object())
               .has_value());
  }
}

TEST_CASE("event_conditions.property_predicates") {
  er::RuntimeState state = er::make_runtime_state();

  // GameLevel / FamTableLevel / RemainLife / ChallengeBGMLevel / CurrentPhase.
  state.search.game_level = 3;
  CHECK(eval(state, "BCS_ChobiCondition_GameLevel", props({{"Value", 3}})));
  CHECK(!eval(state, "BCS_ChobiCondition_GameLevel", props({{"Value", 4}})));
  CHECK(eval(state, "BCS_ChobiCondition_GameLevel",
             props({{"Op", "ECBS_CompareOp::LessOrEqual"}, {"Value", 3}})));
  CHECK(!eval(state, "BCS_ChobiCondition_GameLevel",
              props({{"Op", "ECBS_CompareOp::Less"}, {"Value", 3}})));
  CHECK(eval(state, "BCS_ChobiCondition_GameLevel",
             props({{"Op", "ECBS_CompareOp::NotEqual"}, {"Value", 2}})));

  state.search.fam_table_level = 2;
  CHECK(eval(state, "BCS_ChobiCondition_FamTableLevel",
             props({{"Op", "ECBS_CompareOp::GreaterOrEqual"}, {"Value", 2}})));
  CHECK(!eval(state, "BCS_ChobiCondition_FamTableLevel",
              props({{"Op", "ECBS_CompareOp::GreaterOrEqual"},
                     {"Value", 3}})));
  CHECK(eval(state, "BCS_ChobiCondition_FamTableLevel", props({{"Value", 2}})));

  state.search.remain_life = 2;
  CHECK(eval(state, "BCS_ChobiCondition_RemainLife",
             props({{"Op", "ECBS_CompareOp::GreaterOrEqual"}, {"Value", 2}})));
  CHECK(eval(state, "BCS_ChobiCondition_RemainLife",
             props({{"Op", "ECBS_CompareOp::Greater"}, {"Value", 1}})));
  CHECK(!eval(state, "BCS_ChobiCondition_RemainLife", props({{"Value", 0}})));

  state.search.challenge_bgm_level = 4;
  CHECK(eval(state, "BCS_ChobiCondition_ChallengeBGMLevel",
             props({{"Op", "ECBS_CompareOp::GreaterOrEqual"}, {"Value", 3}})));
  CHECK(eval(state, "BCS_ChobiCondition_ChallengeBGMLevel",
             props({{"Op", "ECBS_CompareOp::LessOrEqual"}, {"Value", 4}})));
  CHECK(!eval(state, "BCS_ChobiCondition_ChallengeBGMLevel",
              props({{"Op", "ECBS_CompareOp::GreaterOrEqual"},
                     {"Value", 5}})));
  // Falls back to ChallengeSave.bgm_game_level when the search field is 0.
  state.search.challenge_bgm_level = 0;
  state.challenge.bgm_game_level = 3;
  CHECK(eval(state, "BCS_ChobiCondition_ChallengeBGMLevel", props({{"Value", 3}})));

  state.battle.current_phase = 1;
  CHECK(eval(state, "BCS_ChobiCondition_CurrentPhase",
             props({{"Op", "ECBS_CompareOp::LessOrEqual"}, {"Value", 2}})));
  state.battle.current_phase = 3;
  CHECK(!eval(state, "BCS_ChobiCondition_CurrentPhase",
              props({{"Op", "ECBS_CompareOp::LessOrEqual"}, {"Value", 2}})));
  CHECK(eval(state, "BCS_ChobiCondition_CurrentPhase", props({{"Value", 3}})));

  // FamTrickCutIn explicit Bottle/Rule/Card equality.
  state.battle.fam_trick_cut_in = "Rule";
  CHECK(eval(state, "BCS_ChobiCondition_FamTrickCutIn",
             props({{"Value", "EBCS_FamTrickCutIn::Rule"}})));
  CHECK(!eval(state, "BCS_ChobiCondition_FamTrickCutIn",
              props({{"Value", "EBCS_FamTrickCutIn::Bottle"}})));
  CHECK(!eval(state, "BCS_ChobiCondition_FamTrickCutIn",
              props({{"Value", "EBCS_FamTrickCutIn::Card"}})));
  // [hypothesis] missing Value == serialized enum default (no single cut-in).
  CHECK(!eval(state, "BCS_ChobiCondition_FamTrickCutIn"));
  state.battle.fam_trick_cut_in = "None";
  CHECK(eval(state, "BCS_ChobiCondition_FamTrickCutIn"));
  state.battle.fam_trick_cut_in.clear();
  CHECK(eval(state, "BCS_ChobiCondition_FamTrickCutIn"));

  // Ending predicates match integer ids against canonical/trailing-digit
  // strings and SearchState int list.
  state.profile.achieved_ending_ids.push_back("3");
  state.profile.ending_ids_reached_this_run.push_back("ENDING_07");
  state.search.endings_achieved.push_back(8);
  CHECK(eval(state, "BCS_ChobiCondition_EndingAchieved",
             props({{"EndingID", 3}})));
  CHECK(!eval(state, "BCS_ChobiCondition_EndingAchieved",
              props({{"EndingID", 4}})));
  CHECK(eval(state, "BCS_ChobiCondition_EndingAchieved",
             props({{"EndingID", 8}})));
  CHECK(eval(state, "BCS_ChobiCondition_EndingReachedThisRun",
             props({{"EndingID", 7}})));
  CHECK(!eval(state, "BCS_ChobiCondition_EndingReachedThisRun",
              props({{"EndingID", 3}})));

  // Key item predicates: KEY_* aliases match DA_KeyItem_* asset names and the
  // SearchState string_view collections.
  state.profile.owned_key_item_ids.push_back("KEY_GOLD");
  state.profile.ever_acquired_key_item_ids.push_back("DA_KeyItem_Silver");
  state.search.owned_key_items.push_back("KEY_GODDESS_FRAGMENT");
  CHECK(eval(state, "BCS_ChobiCondition_HasKey",
             props({{"KeyItemID", "KEY_GOLD"}})));
  CHECK(!eval(state, "BCS_ChobiCondition_HasKey",
              props({{"KeyItemID", "KEY_SILVER"}})));
  CHECK(eval(state, "BCS_ChobiCondition_HasKey",
             props({{"KeyItemID", "KEY_GODDESS_FRAGMENT"}})));
  CHECK(eval(state, "BCS_ChobiCondition_EverAcquiredKey",
             props({{"KeyItemID", "KEY_SILVER"}})));
  CHECK(!eval(state, "BCS_ChobiCondition_EverAcquiredKey",
              props({{"KeyItemID", "KEY_GOLD"}})));
  CHECK(eval(state, "BCS_ChobiCondition_EverAcquiredKey",
             props({{"KeyItemID", "KEY_GODDESS_FRAGMENT"}})));

  // TipAcquired uses ID names ("LustSoul", "Memo010").
  state.profile.acquired_tip_ids.push_back("LustSoul");
  state.search.acquired_tips.push_back("Memo010");
  CHECK(eval(state, "BCS_ChobiCondition_TipAcquired",
             props({{"ID", "LustSoul"}})));
  CHECK(eval(state, "BCS_ChobiCondition_TipAcquired",
             props({{"ID", "Memo010"}})));
  CHECK(!eval(state, "BCS_ChobiCondition_TipAcquired",
              props({{"ID", "Memo011"}})));
}

TEST_CASE("event_conditions.propertyless_value_defaults_to_one") {
  // Original exe constructors of the Op/Value condition classes write
  // byte[+0x38]=0 (Op=Equal) and dword[+0x3c]=1 (Value=1):
  //   0x144d92740 RemainLife, 0x144d91930 GameLevel,
  //   0x144d90a20 ChallengeBGMLevel, 0x144d90c90 CurrentPhase,
  //   0x144d916e0 FamTableLevel (docs/gameplay/search_rules_recovered.md U17).
  // A decoded export that omits Value compares against 1, never 0.
  er::RuntimeState state = er::make_runtime_state();
  state.search.remain_life = 1;
  CHECK(eval(state, "BCS_ChobiCondition_RemainLife"));
  CHECK(!eval(state, "BCS_ChobiCondition_RemainLife", props({{"Value", 2}})));
  state.search.remain_life = 0;
  CHECK(!eval(state, "BCS_ChobiCondition_RemainLife"));

  state.search.game_level = 1;
  CHECK(eval(state, "BCS_ChobiCondition_GameLevel"));
  state.search.game_level = 0;
  CHECK(!eval(state, "BCS_ChobiCondition_GameLevel"));

  state.search.challenge_bgm_level = 1;
  CHECK(eval(state, "BCS_ChobiCondition_ChallengeBGMLevel"));
  state.search.challenge_bgm_level = 0;
  state.challenge.bgm_game_level = 0;
  CHECK(!eval(state, "BCS_ChobiCondition_ChallengeBGMLevel"));

  state.battle.current_phase = 1;
  CHECK(eval(state, "BCS_ChobiCondition_CurrentPhase"));
  state.battle.current_phase = 0;
  CHECK(!eval(state, "BCS_ChobiCondition_CurrentPhase"));

  state.search.fam_table_level = 1;
  CHECK(eval(state, "BCS_ChobiCondition_FamTableLevel"));
  state.search.fam_table_level = 0;
  CHECK(!eval(state, "BCS_ChobiCondition_FamTableLevel"));

  // Explicit Op without Value still uses Value=1.
  state.search.remain_life = 1;
  CHECK(eval(state, "BCS_ChobiCondition_RemainLife",
             props({{"Op", "ECBS_CompareOp::GreaterOrEqual"}})));
  CHECK(!eval(state, "BCS_ChobiCondition_RemainLife",
              props({{"Op", "ECBS_CompareOp::Less"}})));
}

TEST_CASE("event_conditions.bnegate_is_applied_by_vm_only") {
  er::RuntimeState state = er::make_runtime_state();
  state.search.game_level = 3;

  // Provider returns the raw predicate even when bNegate is serialized.
  const Json negated_props =
      props({{"Value", 3}, {"bNegate", true}});
  CHECK(eval(state, "BCS_ChobiCondition_GameLevel", negated_props));

  er::ConditionEvaluator evaluator;
  evaluator.set_state(state);
  story::ConditionContext context;
  context.evaluator = evaluator.callback();

  story::Export condition;
  condition.class_name = "BCS_ChobiCondition_GameLevel";
  condition.properties = negated_props;
  std::string error;
  CHECK_EQ(story::evaluate_condition(condition, context, &error), false);
  CHECK(error.empty());

  condition.properties = props({{"Value", 3}});
  CHECK_EQ(story::evaluate_condition(condition, context, &error), true);
  CHECK(error.empty());

  // bNegate-only predicate (ChallengeMode).
  condition.class_name = "BCS_ChobiCondition_ChallengeMode";
  condition.properties = props({{"bNegate", true}});
  CHECK_EQ(story::evaluate_condition(condition, context, &error), true);
  state.search.challenge_mode = true;
  CHECK_EQ(story::evaluate_condition(condition, context, &error), false);

  // Core CBS_Condition_* predicates are evaluated natively by the VM and
  // never reach the provider chain.
  evaluator.reset_stats();
  story::ConditionContext core_context;
  core_context.evaluator = evaluator.callback();
  core_context.set_int("FamSkillID", 12);
  story::Export core;
  core.class_name = "CBS_Condition_ArgInt";
  core.properties = props({{"Key", "FamSkillID"}, {"Value", 12}});
  CHECK_EQ(story::evaluate_condition(core, core_context, &error), true);
  CHECK(error.empty());
  CHECK_EQ(evaluator.stats().handled, 0);

  core.properties = props({{"Key", "FamSkillID"}, {"Value", 13}});
  CHECK_EQ(story::evaluate_condition(core, core_context, &error), false);
  CHECK(error.empty());
  CHECK_EQ(evaluator.stats().handled, 0);

  core_context.set_bool("IsFirst", true);
  core.class_name = "CBS_Condition_ArgBool";
  core.properties = props({{"Key", "IsFirst"}});
  CHECK_EQ(story::evaluate_condition(core, core_context, &error), true);
  core.class_name = "CBS_Condition_ResultIndex";
  core.properties = props({{"Value", 1}});
  core_context.result_index = 1;
  CHECK_EQ(story::evaluate_condition(core, core_context, &error), true);
  CHECK_EQ(evaluator.stats().handled, 0);
}

TEST_CASE("event_conditions.flag_predicates") {
  er::RuntimeState state = er::make_runtime_state();

  // Defaults are all false/zero.
  const char* default_false[] = {
      "AdvanceConditionMetOnWin", "AfterRetry", "BarDrinkUsed",
      "CanResumeSearch", "ChallengeCanAdvance10", "ChallengeCanAdvance5",
      "ChallengeMode", "CurrentTurn", "DemoBuild", "FamDefeatSealedOnCheer",
      "FamInRoom", "FamOverkill", "FamRetreatOnWin", "FamRoomMorningTalk",
      "HasEscapeSpecialSoul", "KeyItemSpitOnWin", "KeyItemsReturnOnWin",
      "LevelAdvanced", "LoseSearch", "OneNightEnding", "RabbitHasMemo",
      "SearchResumed", "SeenFirstPlayHelp", "SoulEnduresRecall",
      "TrickOveruse", "TripDeath"};
  for (const char* name : default_false) {
    CHECK(!eval(state, chobi(name).c_str()));
  }
  CHECK(!eval(state, "BCS_ChobiCondition_FamAlcoholPercent"));
  CHECK(eval(state, "BCS_ChobiCondition_CurrentPhase", props({{"Value", 0}})));

  state.battle.advance_condition_met_on_win = true;
  state.battle.after_retry = true;
  state.search.bar_drink_used = true;
  state.search.suspended_search = true;
  state.search.challenge_can_advance5 = true;
  state.search.challenge_can_advance10 = true;
  state.search.challenge_mode = true;
  state.battle.current_turn = true;
  state.search.demo_build = true;
  state.battle.fam_defeat_sealed_on_cheer = true;
  state.search.fam_in_room = true;
  state.battle.fam_overkill = true;
  state.battle.fam_retreat_on_win = true;
  state.search.fam_room_morning_talk = true;
  state.battle.has_escape_special_soul = true;
  state.battle.key_item_spit_on_win = true;
  state.battle.key_items_return_on_win = true;
  state.battle.level_advanced = true;
  state.search.lose_search = true;
  state.profile.one_night_count = 1;
  state.profile.has_acquired_rabbit_memo = true;
  state.search.search_resumed = true;
  state.profile.has_seen_first_play_help = true;
  state.battle.soul_endures_recall = true;
  state.battle.trick_overuse = true;
  state.search.trip_death = true;
  for (const char* name : default_false) {
    const bool ok = eval(state, chobi(name).c_str());
    if (!ok) {
      std::fprintf(stderr, "flag predicate false after set: %s\n", name);
    }
    CHECK(ok);
  }

  // OneNightEnding threshold is configurable.
  state.one_night_ending_threshold = 2;
  CHECK(!eval(state, "BCS_ChobiCondition_OneNightEnding"));
  state.profile.one_night_count = 2;
  CHECK(eval(state, "BCS_ChobiCondition_OneNightEnding"));

  // Save-backed flag aliases read ProfileSave when SearchState is unset.
  er::RuntimeState save_state = er::make_runtime_state();
  save_state.profile.search.bar_drink_used = true;
  save_state.profile.fam_in_room = true;
  save_state.profile.fam_room_morning_talk_pending = true;
  save_state.search.search_active = true;
  CHECK(eval(save_state, "BCS_ChobiCondition_BarDrinkUsed"));
  CHECK(eval(save_state, "BCS_ChobiCondition_FamInRoom"));
  CHECK(eval(save_state, "BCS_ChobiCondition_FamRoomMorningTalk"));
  CHECK(eval(save_state, "BCS_ChobiCondition_CanResumeSearch"));
  save_state.search.search_active = false;
  save_state.search.suspended_search = true;
  CHECK(eval(save_state, "BCS_ChobiCondition_CanResumeSearch"));
}

TEST_CASE("event_conditions.identifiers_and_save_bridges") {
  CHECK(er::identifier_matches("DA_KeyItem_Silver", "KEY_SILVER"));
  CHECK(er::identifier_matches("KEY_SILVER", "DA_KeyItem_Silver"));
  CHECK(er::identifier_matches(
      "/Game/Bacchus/Gameplay/MainGame/KeyItem/DA_KeyItem_Silver.DA_KeyItem_Silver",
      "KEY_SILVER"));
  CHECK(!er::identifier_matches("KEY_GOLD", "KEY_SILVER"));
  CHECK(er::identifier_matches("ENDING_03", "3"));
  CHECK(er::identifier_matches("3", "ENDING_03"));
  CHECK(!er::identifier_matches("4", "3"));
  CHECK(er::identifier_matches("EBCS_FamTrickCutIn::Bottle", "Bottle"));
  CHECK(!er::identifier_matches("EBCS_FamTrickCutIn::Bottle", "Rule"));
  CHECK(!er::identifier_matches("", "Rule"));

  std::vector<std::string> strings = {"DA_KeyItem_Gold", "LustSoul"};
  CHECK(er::identifier_list_contains(strings, "KEY_GOLD"));
  CHECK(er::identifier_list_contains(strings, "LustSoul"));
  CHECK(!er::identifier_list_contains(strings, "Memo010"));
  std::vector<std::string_view> views = {"END_1", "END_2"};
  CHECK(er::identifier_view_list_contains(views, "END_2"));
  CHECK(!er::identifier_view_list_contains(views, "END_3"));
  std::vector<std::string> endings = {"ENDING_03", "7"};
  CHECK(er::ending_list_contains(endings, 3));
  CHECK(er::ending_list_contains(endings, 7));
  CHECK(!er::ending_list_contains(endings, 4));

  // make_runtime_state with the g03 default catalog seeds level 1 and the
  // first round fam_table_level.
  const gsearch::Catalog& catalog = gsearch::default_catalog();
  er::RuntimeState seeded = er::make_runtime_state(&catalog);
  CHECK_EQ(seeded.search.game_level, 1);
  CHECK_EQ(seeded.search.fam_table_level, gsearch::make_initial_state(catalog).fam_table_level);

  // r28 import/export round-trip.
  save::ProfileSave profile = save::default_profile_save();
  profile.game_level = 3;
  profile.level_win_count = 2;
  profile.fam_in_room = true;
  profile.search.bar_drink_used = true;
  profile.fam_room_morning_talk_pending = true;
  profile.one_night_count = 1;
  profile.acquired_tip_ids = {"LustSoul"};
  profile.achieved_ending_ids = {"3"};
  save::ChallengeSave challenge = save::default_challenge_save();
  challenge.bgm_game_level = 4;
  challenge.battle_round = 2;

  er::RuntimeState state = er::make_runtime_state();
  er::import_profile_save(state, profile, challenge);
  CHECK_EQ(state.search.game_level, 3);
  CHECK_EQ(state.search.level_win_count, 2);
  CHECK(state.search.fam_in_room);
  CHECK(state.search.bar_drink_used);
  CHECK(state.search.fam_room_morning_talk);
  CHECK_EQ(state.search.challenge_bgm_level, 4);
  CHECK(eval(state, "BCS_ChobiCondition_GameLevel", props({{"Value", 3}})));
  CHECK(eval(state, "BCS_ChobiCondition_OneNightEnding"));
  CHECK(eval(state, "BCS_ChobiCondition_ChallengeBGMLevel", props({{"Value", 4}})));
  CHECK(eval(state, "BCS_ChobiCondition_EndingAchieved", props({{"EndingID", 3}})));
  CHECK(eval(state, "BCS_ChobiCondition_TipAcquired", props({{"ID", "LustSoul"}})));

  const save::ProfileSave exported_profile = er::export_profile_save(state);
  const save::ChallengeSave exported_challenge = er::export_challenge_save(state);
  const gsearch::SearchState exported_search = er::export_search_state(state);
  CHECK_EQ(exported_profile.game_level, 3);
  CHECK_EQ(exported_profile.level_win_count, 2);
  CHECK(exported_profile.fam_in_room);
  CHECK(exported_profile.search.bar_drink_used);
  CHECK(exported_profile.fam_room_morning_talk_pending);
  CHECK_EQ(exported_challenge.bgm_game_level, 4);
  CHECK_EQ(exported_challenge.battle_round, 2);
  CHECK_EQ(exported_search.game_level, 3);
  CHECK_EQ(exported_search.challenge_bgm_level, 4);
}

TEST_CASE("event_conditions.level_and_fam_bridges") {
  gdata::GameplayBundle bundle;
  const bool loaded = gdata::load_gameplay_bundle_from_file(
      source_path("tests/fixtures/gameplay/r03_gameplay_bundle.json"), bundle,
      nullptr);
  REQUIRE(loaded);
  CHECK_EQ(bundle.game_levels.size(), std::size_t(5));
  CHECK(er::find_runtime_level(bundle, 1) != nullptr);
  CHECK(er::find_runtime_level(bundle, 3) != nullptr);
  CHECK(er::find_runtime_level(bundle, 5) != nullptr);
  CHECK(er::find_runtime_level(bundle, 99) == nullptr);

  er::RuntimeState state = er::make_runtime_state();
  state.search.game_level = 1;
  state.search.level_win_count = 0;

  // Level 1 requires Silver.
  CHECK(er::apply_level_win_rules(state, bundle));
  CHECK(!state.battle.advance_condition_met_on_win);
  CHECK(!eval(state, "BCS_ChobiCondition_AdvanceConditionMetOnWin"));
  CHECK(!state.battle.key_items_return_on_win);
  state.profile.owned_key_item_ids.push_back("KEY_SILVER");
  CHECK(er::apply_level_win_rules(state, bundle));
  CHECK(state.battle.advance_condition_met_on_win);
  CHECK(eval(state, "BCS_ChobiCondition_AdvanceConditionMetOnWin"));

  // Level 3: GoddessFragment + 3 wins + script approval; win 3 returns the
  // declared Silver+Gold key items.
  state.profile.owned_key_item_ids = {"KEY_GODDESS_FRAGMENT"};
  state.search.game_level = 3;
  state.search.level_win_count = 3;
  CHECK(er::apply_level_win_rules(state, bundle, false));
  CHECK(!state.battle.advance_condition_met_on_win);
  CHECK(state.battle.key_items_return_on_win);
  CHECK(eval(state, "BCS_ChobiCondition_KeyItemsReturnOnWin"));
  CHECK(er::apply_level_win_rules(state, bundle, true));
  CHECK(state.battle.advance_condition_met_on_win);
  state.search.level_win_count = 2;
  CHECK(er::apply_level_win_rules(state, bundle, true));
  CHECK(!state.battle.key_items_return_on_win);
  CHECK(!eval(state, "BCS_ChobiCondition_KeyItemsReturnOnWin"));

  // Fam skill cut-in categories from the r03 bundle.
  CHECK(er::apply_fam_skill_cutin(state, bundle, 1));
  CHECK_EQ(state.battle.fam_trick_cut_in, std::string("Rule"));
  CHECK(eval(state, "BCS_ChobiCondition_FamTrickCutIn",
             props({{"Value", "EBCS_FamTrickCutIn::Rule"}})));
  CHECK(!eval(state, "BCS_ChobiCondition_FamTrickCutIn",
              props({{"Value", "EBCS_FamTrickCutIn::Bottle"}})));
  CHECK(er::apply_fam_skill_cutin(state, bundle, 3));
  CHECK_EQ(state.battle.fam_trick_cut_in, std::string("Bottle"));
  CHECK(!eval(state, "BCS_ChobiCondition_FamTrickCutIn"));
  CHECK(er::apply_fam_skill_cutin(state, bundle, 7));
  CHECK_EQ(state.battle.fam_trick_cut_in, std::string("Card"));
  // Skill 5 has no cut-in category.
  CHECK(er::apply_fam_skill_cutin(state, bundle, 5));
  CHECK(state.battle.fam_trick_cut_in.empty());
  CHECK(eval(state, "BCS_ChobiCondition_FamTrickCutIn"));
  CHECK(!er::apply_fam_skill_cutin(state, bundle, 999));
  CHECK(state.battle.fam_trick_cut_in.empty());

#ifdef DG_EVENT_RUNTIME_HAVE_BAR_RULES
  // Same cut-in map and FamRuleDef alcohol requirement from g01 bar rules.
  const dg::gameplay::bar::RulesCatalog& bar_catalog =
      dg::gameplay::bar::default_catalog();
  CHECK(er::apply_fam_skill_cutin(state, bar_catalog, 1));
  CHECK_EQ(state.battle.fam_trick_cut_in, std::string("Rule"));
  CHECK(eval(state, "BCS_ChobiCondition_FamTrickCutIn",
             props({{"Value", "EBCS_FamTrickCutIn::Rule"}})));
  CHECK(er::apply_fam_skill_cutin(state, bar_catalog, 6));
  CHECK_EQ(state.battle.fam_trick_cut_in, std::string("Bottle"));
  CHECK(er::apply_fam_skill_cutin(state, bar_catalog, 7));
  CHECK_EQ(state.battle.fam_trick_cut_in, std::string("Card"));
  CHECK(er::apply_fam_skill_cutin(state, bar_catalog, 5));
  CHECK(state.battle.fam_trick_cut_in.empty());
  CHECK(eval(state, "BCS_ChobiCondition_FamTrickCutIn"));
  CHECK(!er::apply_fam_skill_cutin(state, bar_catalog, 999));
  CHECK(state.battle.fam_trick_cut_in.empty());

  state.battle.fam_alcohol_percent_threshold = 0;
  CHECK(er::apply_fam_rule_alcohol_requirement(state, bar_catalog, 6));
  CHECK_EQ(state.battle.fam_alcohol_percent_threshold, 50);
  CHECK(!er::apply_fam_rule_alcohol_requirement(state, bar_catalog, 1));
  CHECK_EQ(state.battle.fam_alcohol_percent_threshold, 50);
  CHECK(!er::apply_fam_rule_alcohol_requirement(state, bar_catalog, 999));
#endif

#ifdef DG_EVENT_RUNTIME_HAVE_FAM_RUNTIME
  // Same cut-in map from the g04 fam runtime manifest.
  const dg::gameplay::fam::FamManifest manifest =
      dg::gameplay::fam::load_fam_manifest_file(
          source_path("analysis/gameplay/fam_runtime_manifest.json"));
  const dg::gameplay::fam::FamSkillItem* skill_one =
      manifest.trick.find_skill_item(1);
  REQUIRE(skill_one != nullptr);
  CHECK_EQ(skill_one->cutin_category, std::string("Rule"));
  CHECK(er::apply_fam_skill_cutin(state, manifest, 1));
  CHECK_EQ(state.battle.fam_trick_cut_in, std::string("Rule"));
  CHECK(er::apply_fam_skill_cutin(state, manifest, 3));
  CHECK_EQ(state.battle.fam_trick_cut_in, std::string("Bottle"));
  CHECK(er::apply_fam_skill_cutin(state, manifest, 5));
  CHECK(state.battle.fam_trick_cut_in.empty());
  CHECK(!er::apply_fam_skill_cutin(state, manifest, 999));
#endif

  // g02 overkill and fam alcohol percent.
  CHECK(er::apply_fam_overkill(state, 60, 50));
  CHECK(state.battle.fam_overkill);
  CHECK(eval(state, "BCS_ChobiCondition_FamOverkill"));
  CHECK(!er::apply_fam_overkill(state, 59, 50));
  CHECK(!eval(state, "BCS_ChobiCondition_FamOverkill"));
  // fix12a (a16/a31/a47): IsFamOverkill 0x144df26b0 reads playerStatus.byte
  // +0x120 (busted) and returns false when it is non-zero. A BustBoth/T27
  // Cheer with Fam excess >= margin must not leave FamOverkill true.
  CHECK(er::apply_fam_overkill(state, 60, 50));
  CHECK(!er::apply_fam_overkill(state, 60, 50, {}, true));
  CHECK(!state.battle.fam_overkill);
  CHECK(!eval(state, "BCS_ChobiCondition_FamOverkill"));
  CHECK(er::apply_fam_overkill(state, 60, 50, {}, false));
  CHECK(state.battle.fam_overkill);
  CHECK(!er::apply_fam_overkill(state, 60, 50, {}, true));
  CHECK(!state.battle.fam_overkill);
  gscoring::ScoringHooks hooks;
  hooks.overkill_predicate = [](int intoxication, int alcohol_max,
                                bool reference) {
    (void)reference;
    return intoxication > alcohol_max * 2;
  };
  CHECK(!er::apply_fam_overkill(state, 60, 50, hooks));
  CHECK(er::apply_fam_overkill(state, 101, 50, hooks));
  CHECK(eval(state, "BCS_ChobiCondition_FamOverkill"));

  er::apply_fam_alcohol_percent(state, 30, 60, 50);
  CHECK_EQ(state.battle.fam_alcohol_percent, 50);
  CHECK(eval(state, "BCS_ChobiCondition_FamAlcoholPercent"));
  CHECK(!eval(state, "BCS_ChobiCondition_FamAlcoholPercent",
              props({{"Op", "ECBS_CompareOp::GreaterOrEqual"}, {"Value", 60}})));
  er::apply_fam_alcohol_percent(state, 0, 0, 50);
  CHECK_EQ(state.battle.fam_alcohol_percent, 0);
  CHECK(!eval(state, "BCS_ChobiCondition_FamAlcoholPercent"));
}

TEST_CASE("event_conditions.evaluator_chain_stats_and_mocks") {
  er::RuntimeState state = er::make_runtime_state();
  state.search.demo_build = true;

  er::ConditionEvaluator evaluator;
  std::shared_ptr<er::MockConditionProvider> mock =
      std::make_shared<er::MockConditionProvider>("mock");
  mock->set_answer("BCS_ChobiCondition_GameLevel", true);
  evaluator.add_provider(mock);
  evaluator.set_state(state);
  CHECK_EQ(evaluator.providers().size(), std::size_t(2));
  CHECK_EQ(std::string(evaluator.providers()[0]->name()), std::string("mock"));
  CHECK_EQ(std::string(evaluator.providers()[1]->name()),
           std::string("runtime_state"));

  // Mock overrides the state provider (state game_level=1 would be false).
  const std::optional<bool> mocked =
      evaluator.evaluate("BCS_ChobiCondition_GameLevel", props({{"Value", 4}}));
  CHECK(mocked.has_value() && *mocked);
  // Unanswered class falls through to the runtime state provider.
  const std::optional<bool> fell_through =
      evaluator.evaluate("BCS_ChobiCondition_DemoBuild", Json::object());
  CHECK(fell_through.has_value() && *fell_through);
  // Core class stays unhandled for VM-native evaluation.
  CHECK(!evaluator.evaluate("CBS_Condition_ArgInt", Json::object()).has_value());
  CHECK_EQ(evaluator.stats().handled, 2);
  CHECK_EQ(evaluator.stats().unhandled, 1);
  CHECK_EQ(evaluator.stats().handled_by_class.at("BCS_ChobiCondition_GameLevel"), 1);
  CHECK_EQ(evaluator.stats().handled_by_class.at("BCS_ChobiCondition_DemoBuild"), 1);
  CHECK_EQ(mock->queries().size(), std::size_t(3));
  CHECK_EQ(mock->queries()[0], std::string("BCS_ChobiCondition_GameLevel"));
  CHECK_EQ(mock->queries()[1], std::string("BCS_ChobiCondition_DemoBuild"));

  // Callback is usable directly and shares stats.
  const er::ConditionCallback callback = evaluator.callback();
  const std::optional<bool> via_callback =
      callback("BCS_ChobiCondition_DemoBuild", Json::object());
  CHECK(via_callback.has_value() && *via_callback);
  CHECK_EQ(evaluator.stats().handled, 3);
  evaluator.reset_stats();
  CHECK_EQ(evaluator.stats().handled, 0);
  CHECK_EQ(evaluator.stats().unhandled, 0);
  CHECK(evaluator.stats().handled_by_class.empty());
  mock->clear();
  CHECK(mock->queries().empty());
  const std::optional<bool> fallback =
      evaluator.evaluate("BCS_ChobiCondition_GameLevel", props({{"Value", 1}}));
  CHECK(fallback.has_value() && *fallback);
}
