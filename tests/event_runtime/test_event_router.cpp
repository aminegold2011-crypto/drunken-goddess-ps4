// r14 event router tests: kind->category classification (generated 158-kind
// table), recording mocks, concrete RuntimeState-mutating services and
// save/import round-trips.
#include <algorithm>
#include <cstdint>
#include <string>
#include <utility>
#include <vector>

#include "dg/event_runtime/condition_providers.hpp"
#include "dg/event_runtime/event_router.hpp"
#include "gameplay/search_collection.h"
#include "test_framework.h"

namespace {

namespace er = dg::event_runtime;
namespace save = dg::save;
namespace story = dg::story;
namespace gsearch = dg::gameplay::search;
using save::Json;

story::OutputEvent make_event(const char* kind, const char* command_class = "",
                              Json payload = Json::object()) {
  story::OutputEvent event;
  event.kind = kind;
  event.command_class = command_class;
  event.script_path = "/Game/Bacchus/EventScripts/Test/CS_Test";
  event.payload = std::move(payload);
  return event;
}

Json props(std::initializer_list<std::pair<const char*, Json>> items) {
  Json::Object object;
  for (const auto& item : items) {
    object[item.first] = item.second;
  }
  return Json(std::move(object));
}

bool eval(const er::RuntimeState& state, const char* name,
          const Json& properties = Json::object()) {
  const std::optional<bool> result =
      er::evaluate_runtime_condition(state, name, properties);
  return result.has_value() && *result;
}

bool contains(const std::vector<std::string>& values,
              const std::string& expected) {
  return std::find(values.begin(), values.end(), expected) != values.end();
}

}  // namespace

TEST_CASE("event_router.classification_table") {
  CHECK_EQ(er::event_kind_category_count(), std::size_t(162));
  CHECK_EQ(std::string(er::event_kind_category("play_se")),
           std::string("audio"));
  CHECK_EQ(std::string(er::event_kind_category("command")),
           std::string("unknown"));
  CHECK(er::event_kind_category("not_a_kind") == nullptr);

  for (const char* lifecycle :
       {"script_started", "script_finished", "choice_selected",
        "external_event", "external_resume"}) {
    CHECK(er::is_lifecycle_kind(lifecycle));
    CHECK(er::classify_event_kind(lifecycle) == er::RouteCategory::Lifecycle);
  }
  CHECK(!er::is_lifecycle_kind("play_se"));

  struct Expectation {
    const char* kind;
    er::RouteCategory category;
  };
  const Expectation expectations[] = {
      {"if", er::RouteCategory::Control},
      {"switch", er::RouteCategory::Control},
      {"dialogue", er::RouteCategory::Dialogue},
      {"wait_script_time", er::RouteCategory::Wait},
      {"play_se", er::RouteCategory::Audio},
      {"set_challenge_bgm_level", er::RouteCategory::Audio},
      {"play_fam_anim", er::RouteCategory::Animation},
      {"play_fam_trick_cut_in", er::RouteCategory::Animation},
      {"fade_in", er::RouteCategory::Fade},
      {"start_main_game", er::RouteCategory::Flow},
      {"set_fam_in_room", er::RouteCategory::Gameplay},
      {"use_bar_drink", er::RouteCategory::Glass},
      {"show_sub_level", er::RouteCategory::Level},
      {"achieve_ending", er::RouteCategory::Save},
      {"preload_class", er::RouteCategory::System},
      {"hide_frame", er::RouteCategory::Ui},
      {"bp_addcoinbattlewin", er::RouteCategory::Ui},
      {"bp_hidecoinui", er::RouteCategory::Ui},
      {"bp_hideselectglassguide", er::RouteCategory::Ui},
      {"bp_showselectglassguide", er::RouteCategory::Ui},
      {"lock_input", er::RouteCategory::Input},
      {"play_fullscreen_movie", er::RouteCategory::Movie},
      {"start_comic", er::RouteCategory::Comic},
      {"command", er::RouteCategory::Unknown},
      {"definitely_not_a_kind", er::RouteCategory::Unknown},
  };
  for (const Expectation& expectation : expectations) {
    CHECK(er::classify_event_kind(expectation.kind) == expectation.category);
  }

  // Every RouteCategory name round-trips.
  const er::RouteCategory all_categories[] = {
      er::RouteCategory::Lifecycle,  er::RouteCategory::Control,
      er::RouteCategory::Dialogue,   er::RouteCategory::Wait,
      er::RouteCategory::Audio,      er::RouteCategory::Animation,
      er::RouteCategory::Actor,      er::RouteCategory::Camera,
      er::RouteCategory::Board,      er::RouteCategory::Comic,
      er::RouteCategory::Effect,     er::RouteCategory::Fade,
      er::RouteCategory::Flow,       er::RouteCategory::Gameplay,
      er::RouteCategory::Glass,      er::RouteCategory::Input,
      er::RouteCategory::Level,      er::RouteCategory::Movie,
      er::RouteCategory::Save,       er::RouteCategory::System,
      er::RouteCategory::Ui,         er::RouteCategory::Unknown,
  };
  for (er::RouteCategory category : all_categories) {
    const char* name = er::route_category_name(category);
    CHECK(name != nullptr && name[0] != '\0');
    CHECK(er::route_category_from_name(name) == category);
  }
}

TEST_CASE("event_router.recording_mock_routing") {
  er::EventRouter router;
  er::RecordingDialogueService dialogue;
  er::RecordingAudioService audio;
  er::RecordingPresentationService presentation;
  er::RecordingGameplayService gameplay;
  er::RecordingSaveService save_service;
  router.set_dialogue_service(&dialogue);
  router.set_audio_service(&audio);
  router.set_presentation_service(&presentation);
  router.set_gameplay_service(&gameplay);
  router.set_save_service(&save_service);

  CHECK(router.dispatch(make_event("script_started")) ==
        er::RouteCategory::Lifecycle);
  CHECK(router.dispatch(make_event("script_finished")) ==
        er::RouteCategory::Lifecycle);
  CHECK(router.dispatch(make_event("if")) == er::RouteCategory::Control);
  CHECK(router.dispatch(make_event("switch")) == er::RouteCategory::Control);
  CHECK(router.dispatch(make_event("dialogue")) == er::RouteCategory::Dialogue);
  CHECK(router.dispatch(make_event("wait_script_time")) ==
        er::RouteCategory::Wait);
  CHECK(router.dispatch(make_event("play_se")) == er::RouteCategory::Audio);
  CHECK(router.dispatch(make_event("set_challenge_bgm_level")) ==
        er::RouteCategory::Audio);
  CHECK(router.dispatch(make_event("play_fam_anim")) ==
        er::RouteCategory::Animation);
  CHECK(router.dispatch(make_event("fade_in")) == er::RouteCategory::Fade);
  CHECK(router.dispatch(make_event("hide_frame")) == er::RouteCategory::Ui);
  CHECK(router.dispatch(make_event("start_main_game")) ==
        er::RouteCategory::Flow);
  CHECK(router.dispatch(make_event("set_fam_in_room")) ==
        er::RouteCategory::Gameplay);
  CHECK(router.dispatch(make_event("use_bar_drink")) ==
        er::RouteCategory::Glass);
  CHECK(router.dispatch(make_event("achieve_ending")) ==
        er::RouteCategory::Save);
  CHECK(router.dispatch(make_event("command", "BP_ChobiCommand_HideCoinUI_C")) ==
        er::RouteCategory::Unknown);

  const er::RouterStats& stats = router.stats();
  CHECK_EQ(stats.total_events, 16);
  CHECK_EQ(stats.lifecycle_events, 2);
  CHECK_EQ(stats.control_events, 2);
  CHECK_EQ(stats.typed_command_events, 11);
  CHECK_EQ(stats.generic_command_events, 1);
  CHECK_EQ(stats.unclassified_events, 0);
  CHECK_EQ(stats.routed_events, 11);
  CHECK_EQ(stats.unrouted_events, 1);
  CHECK_EQ(stats.by_category.at("lifecycle"), 2);
  CHECK_EQ(stats.by_category.at("control"), 2);
  CHECK_EQ(stats.by_category.at("dialogue"), 1);
  CHECK_EQ(stats.by_category.at("wait"), 1);
  CHECK_EQ(stats.by_category.at("audio"), 2);
  CHECK_EQ(stats.by_category.at("animation"), 1);
  CHECK_EQ(stats.by_category.at("fade"), 1);
  CHECK_EQ(stats.by_category.at("ui"), 1);
  CHECK_EQ(stats.by_category.at("flow"), 1);
  CHECK_EQ(stats.by_category.at("gameplay"), 1);
  CHECK_EQ(stats.by_category.at("glass"), 1);
  CHECK_EQ(stats.by_category.at("save"), 1);
  CHECK_EQ(stats.by_category.at("unknown"), 1);
  CHECK_EQ(stats.by_kind.at("play_se"), 1);
  CHECK_EQ(stats.generic_classes.at("BP_ChobiCommand_HideCoinUI_C"), 1);
  CHECK_EQ(stats.unrouted_by_category.at("unknown"), 1);
  CHECK_EQ(stats.unrouted_by_category.size(), std::size_t(1));
  CHECK_EQ(stats.unhandled_kinds.at("BP_ChobiCommand_HideCoinUI_C"), 1);
  CHECK_EQ(stats.unhandled_kinds.size(), std::size_t(1));

  CHECK_EQ(dialogue.events.size(), std::size_t(2));
  CHECK_EQ(dialogue.count_kind("dialogue"), 1);
  CHECK_EQ(dialogue.count_kind("wait_script_time"), 1);
  CHECK_EQ(audio.events.size(), std::size_t(2));
  CHECK_EQ(audio.count_kind("play_se"), 1);
  CHECK_EQ(audio.count_kind("set_challenge_bgm_level"), 1);
  CHECK_EQ(presentation.events.size(), std::size_t(3));
  CHECK_EQ(presentation.count_category(er::RouteCategory::Animation), 1);
  CHECK_EQ(presentation.count_category(er::RouteCategory::Fade), 1);
  CHECK_EQ(presentation.count_category(er::RouteCategory::Ui), 1);
  CHECK_EQ(presentation.count_kind("play_fam_anim"), 1);
  CHECK_EQ(presentation.count_kind("fade_in"), 1);
  CHECK_EQ(presentation.count_kind("hide_frame"), 1);
  CHECK_EQ(gameplay.events.size(), std::size_t(3));
  CHECK_EQ(gameplay.count_kind("start_main_game"), 1);
  CHECK_EQ(gameplay.count_kind("set_fam_in_room"), 1);
  CHECK_EQ(gameplay.count_kind("use_bar_drink"), 1);
  CHECK_EQ(save_service.events.size(), std::size_t(1));
  CHECK_EQ(save_service.count_kind("achieve_ending"), 1);
}

TEST_CASE("event_router.unbound_services_counted_unrouted") {
  er::EventRouter router;
  router.dispatch(make_event("play_se"));
  router.dispatch(make_event("dialogue"));
  router.dispatch(make_event("achieve_ending"));
  router.dispatch(make_event("set_fam_in_room"));
  router.dispatch(make_event("play_fam_anim"));

  const er::RouterStats& stats = router.stats();
  CHECK_EQ(stats.total_events, 5);
  CHECK_EQ(stats.typed_command_events, 5);
  CHECK_EQ(stats.routed_events, 0);
  CHECK_EQ(stats.unrouted_events, 5);
  CHECK_EQ(stats.unrouted_by_category.at("audio"), 1);
  CHECK_EQ(stats.unrouted_by_category.at("dialogue"), 1);
  CHECK_EQ(stats.unrouted_by_category.at("save"), 1);
  CHECK_EQ(stats.unrouted_by_category.at("gameplay"), 1);
  CHECK_EQ(stats.unrouted_by_category.at("animation"), 1);
  CHECK_EQ(stats.unhandled_kinds.at("play_se"), 1);
  CHECK_EQ(stats.unhandled_kinds.at("set_fam_in_room"), 1);
  CHECK_EQ(stats.unhandled_kinds.size(), std::size_t(5));

  router.reset_stats();
  CHECK_EQ(router.stats().total_events, 0);
  CHECK(router.stats().by_category.empty());
  CHECK(router.stats().unhandled_kinds.empty());
}

TEST_CASE("event_router.runtime_services_mutate_state") {
  const gsearch::Catalog& catalog = gsearch::default_catalog();
  er::RuntimeState state = er::make_runtime_state(&catalog);
  er::EventRouter router;
  er::RuntimeGameplayService& gameplay =
      router.bind_runtime_services(state, &catalog);
  er::RecordingDialogueService dialogue;
  er::RecordingPresentationService presentation;
  router.set_dialogue_service(&dialogue);
  router.set_presentation_service(&presentation);

  int dispatched_typed = 0;
  auto send = [&](const char* kind, Json payload = Json::object()) {
    ++dispatched_typed;
    return router.dispatch(make_event(kind, "", std::move(payload)));
  };

  // Fam room / player flags.
  send("set_fam_in_room", props({{"in_room", Json(true)}}));
  CHECK(state.search.fam_in_room);
  CHECK(state.profile.fam_in_room);
  CHECK(eval(state, "BCS_ChobiCondition_FamInRoom"));
  send("set_player_in_fam_room", props({{"in_room", Json(true)}}));
  CHECK(state.search.player_in_fam_room);
  send("set_fam_in_room", props({{"in_room", Json(false)}}));
  CHECK(!eval(state, "BCS_ChobiCondition_FamInRoom"));

  // Morning talk clear.
  state.search.fam_room_morning_talk = true;
  state.profile.fam_room_morning_talk_pending = true;
  CHECK(eval(state, "BCS_ChobiCondition_FamRoomMorningTalk"));
  send("clear_fam_room_morning_talk");
  CHECK(!state.search.fam_room_morning_talk);
  CHECK(!state.profile.fam_room_morning_talk_pending);
  CHECK(!eval(state, "BCS_ChobiCondition_FamRoomMorningTalk"));

  // Challenge BGM level (audio service) + ChallengeBGMLevel predicate.
  send("set_challenge_bgm_level", props({{"level", Json(4)}}));
  CHECK_EQ(state.search.challenge_bgm_level, 4);
  CHECK_EQ(state.challenge.bgm_game_level, 4);
  CHECK(eval(state, "BCS_ChobiCondition_ChallengeBGMLevel",
             props({{"Op", "ECBS_CompareOp::GreaterOrEqual"}, {"Value", 3}})));
  CHECK(!eval(state, "BCS_ChobiCondition_ChallengeBGMLevel",
              props({{"Op", "ECBS_CompareOp::GreaterOrEqual"}, {"Value", 5}})));

  // Challenge round advance.
  send("advance_challenge_rounds", props({{"count", Json(4)}}));
  CHECK_EQ(state.search.challenge_rounds_advanced, 4);
  CHECK_EQ(state.challenge.battle_round, 4);

  // Bar drink via g03 perform_bar_drink.
  send("use_bar_drink");
  CHECK(state.search.bar_drink_used);
  CHECK_EQ(state.search.bar_drink_count, 1);
  CHECK(state.profile.search.bar_drink_used);
  CHECK(eval(state, "BCS_ChobiCondition_BarDrinkUsed"));
  send("use_bar_drink");
  CHECK_EQ(state.search.bar_drink_count, 2);

  // Coins.
  send("add_coin", props({{"amount", Json(7)}}));
  CHECK_EQ(state.search.coins, 7);
  CHECK_EQ(state.profile.coins, 7);

  // Save service: endings, tips, paintings, documents, one-night, retry flags.
  send("achieve_ending", props({{"ending_id", Json(3)}}));
  CHECK(contains(state.profile.achieved_ending_ids, "3"));
  CHECK(contains(state.profile.ending_ids_reached_this_run, "3"));
  CHECK(std::find(state.search.endings_achieved.begin(),
                  state.search.endings_achieved.end(),
                  3) != state.search.endings_achieved.end());
  CHECK(eval(state, "BCS_ChobiCondition_EndingAchieved", props({{"EndingID", 3}})));
  CHECK(eval(state, "BCS_ChobiCondition_EndingReachedThisRun",
             props({{"EndingID", 3}})));
  CHECK(!eval(state, "BCS_ChobiCondition_EndingAchieved",
              props({{"EndingID", 4}})));
  send("achieve_ending", props({{"ending_id", Json(7)}}));
  CHECK(eval(state, "BCS_ChobiCondition_EndingAchieved", props({{"EndingID", 7}})));

  send("mark_tip_acquired", props({{"id", Json("LustSoul")}}));
  CHECK(contains(state.profile.acquired_tip_ids, "LustSoul"));
  CHECK(eval(state, "BCS_ChobiCondition_TipAcquired", props({{"ID", "LustSoul"}})));
  CHECK(!eval(state, "BCS_ChobiCondition_TipAcquired", props({{"ID", "Memo010"}})));

  send("mark_painting_seen", props({{"painting_id", Json("Painting01")}}));
  CHECK(contains(state.profile.seen_painting_ids, "Painting01"));

  send("set_fam_room_documents_read", props({{"read", Json(true)}}));
  CHECK(state.profile.search.fam_room_documents_read);

  CHECK(!eval(state, "BCS_ChobiCondition_OneNightEnding"));
  send("record_one_night");
  CHECK_EQ(state.profile.one_night_count, 1);
  CHECK(eval(state, "BCS_ChobiCondition_OneNightEnding"));

  CHECK(!eval(state, "BCS_ChobiCondition_AfterRetry"));
  send("retry_from_last_battle_on_retry");
  CHECK(state.battle.after_retry);
  CHECK(eval(state, "BCS_ChobiCondition_AfterRetry"));

  // Search flow start/resume.
  CHECK(!eval(state, "BCS_ChobiCondition_SearchResumed"));
  send("start_search_mode");
  CHECK(state.search.search_active);
  CHECK(state.profile.search.in_progress);
  state.search.suspended_search = true;
  send("resume_search_mode");
  CHECK(!state.search.suspended_search);
  CHECK(state.search.search_resumed);
  CHECK(eval(state, "BCS_ChobiCondition_SearchResumed"));

  // RuntimeGameplayService receives gameplay(6)+glass(2)+flow(2) = 10 events;
  // audio(1) and save(7) are handled by their own runtime services.
  CHECK_EQ(gameplay.applied().size(), std::size_t(10));
  CHECK_EQ(gameplay.count_kind("set_fam_in_room"), 2);
  CHECK_EQ(gameplay.count_kind("use_bar_drink"), 2);
  CHECK_EQ(gameplay.count_kind("start_search_mode"), 1);
  const er::RouterStats& stats = router.stats();
  CHECK_EQ(stats.total_events, dispatched_typed);
  CHECK_EQ(dispatched_typed, 18);
  CHECK_EQ(stats.typed_command_events, dispatched_typed);
  CHECK_EQ(stats.routed_events, dispatched_typed);
  CHECK_EQ(stats.unrouted_events, 0);
  CHECK_EQ(stats.by_category.at("audio"), 1);
  CHECK_EQ(stats.by_category.at("glass"), 2);
  CHECK_EQ(stats.by_category.at("save"), 7);
  CHECK_EQ(stats.by_category.at("flow"), 2);
  CHECK_EQ(stats.by_category.at("gameplay"), 6);
  (void)dialogue;
  (void)presentation;
}

TEST_CASE("event_router.concrete_approve_level_advance") {
  const gsearch::Catalog& catalog = gsearch::default_catalog();

  // Level 1 -> 2 requires KEY_SILVER in SearchState (g03 catalog rules).
  er::RuntimeState state = er::make_runtime_state(&catalog);
  er::EventRouter router;
  er::RuntimeGameplayService& gameplay =
      router.bind_runtime_services(state, &catalog);
  story::OutputEvent approve;
  approve.kind = "approve_level_advance";
  CHECK(router.dispatch(approve) == er::RouteCategory::Gameplay);
  CHECK_EQ(state.search.game_level, 1);
  CHECK(!state.battle.level_advanced);
  // Recovered p06 U15: ApproveLevelAdvance sets soul+0x31a, then
  // TryAdvanceGameLevelOnRoundStart (0x144e35b20) clears it on both success
  // and failure. The blocked attempt (missing KEY_SILVER) therefore leaves no
  // stored approval behind.
  CHECK(state.search.script_approved_levels.empty());
  CHECK(!eval(state, "BCS_ChobiCondition_LevelAdvanced"));

  state.search.owned_key_items.push_back("KEY_SILVER");
  CHECK(router.dispatch(approve) == er::RouteCategory::Gameplay);
  CHECK_EQ(state.search.game_level, 2);
  CHECK_EQ(state.profile.game_level, 2);
  CHECK(state.battle.level_advanced);
  CHECK(eval(state, "BCS_ChobiCondition_LevelAdvanced"));
  CHECK_EQ(gameplay.count_kind("approve_level_advance"), 2);

  // Level 3 -> 4 additionally requires level_win_count 3 and script approval;
  // approve_level_advance supplies the approval flag before advancing.
  er::RuntimeState level3 = er::make_runtime_state(&catalog);
  level3.search.game_level = 3;
  level3.search.level_win_count = 3;
  level3.search.owned_key_items.push_back("KEY_GODDESS_FRAGMENT");
  er::EventRouter router3;
  router3.bind_runtime_services(level3, &catalog);
  CHECK(router3.dispatch(approve) == er::RouteCategory::Gameplay);
  CHECK_EQ(level3.search.game_level, 4);
  CHECK(level3.battle.level_advanced);
  CHECK_EQ(level3.profile.game_level, 4);
}

TEST_CASE("event_router.runtime_gameplay_apply_battle_overkill") {
  const gsearch::Catalog& catalog = gsearch::default_catalog();
  er::RuntimeState state = er::make_runtime_state(&catalog);
  er::EventRouter router;
  er::RuntimeGameplayService& gameplay =
      router.bind_runtime_services(state, &catalog);
  CHECK(!state.battle.fam_overkill);
  CHECK(!eval(state, "BCS_ChobiCondition_FamOverkill"));

  // P07 U08/U10 recovered margin: Rule+0xec CDO = 10. Fam 60/50 => excess 10
  // (>= margin) sets BCS_ChobiCondition_FamOverkill true.
  CHECK(gameplay.apply_battle_overkill(60, 50));
  CHECK(state.battle.fam_overkill);
  CHECK(eval(state, "BCS_ChobiCondition_FamOverkill"));

  // Excess 9 < margin 10 clears the condition again.
  CHECK(!gameplay.apply_battle_overkill(59, 50));
  CHECK(!state.battle.fam_overkill);
  CHECK(!eval(state, "BCS_ChobiCondition_FamOverkill"));

  // ScoringHooks.overkill_predicate overrides the recovered predicate.
  dg::gameplay::scoring::ScoringHooks suppress;
  suppress.overkill_predicate = [](int, int, bool) { return false; };
  CHECK(!gameplay.apply_battle_overkill(100, 50, suppress));
  CHECK(!eval(state, "BCS_ChobiCondition_FamOverkill"));
  dg::gameplay::scoring::ScoringHooks accept;
  accept.overkill_predicate = [](int, int, bool) { return true; };
  CHECK(gameplay.apply_battle_overkill(51, 50, accept));
  CHECK(eval(state, "BCS_ChobiCondition_FamOverkill"));

  // apply_battle_start_bonus (decoded typed gameplay event) resets fam_overkill.
  // The service method itself is not a routed VM event: applied() only holds
  // the dispatched apply_battle_start_bonus entry, never the overkill updates.
  CHECK(router.dispatch(make_event("apply_battle_start_bonus")) ==
        er::RouteCategory::Gameplay);
  CHECK(!state.battle.fam_overkill);
  CHECK(!eval(state, "BCS_ChobiCondition_FamOverkill"));
  CHECK_EQ(gameplay.applied().size(), std::size_t(1));
  CHECK_EQ(gameplay.applied()[0], std::string("apply_battle_start_bonus"));
}

TEST_CASE("event_router.runtime_services_save_round_trip") {
  const gsearch::Catalog& catalog = gsearch::default_catalog();
  er::RuntimeState state = er::make_runtime_state(&catalog);
  er::EventRouter router;
  router.bind_runtime_services(state, &catalog);

  auto send = [&](const char* kind, Json payload = Json::object()) {
    router.dispatch(make_event(kind, "", std::move(payload)));
  };
  send("set_fam_in_room", props({{"in_room", Json(true)}}));
  send("set_challenge_bgm_level", props({{"level", Json(3)}}));
  send("use_bar_drink");
  send("achieve_ending", props({{"ending_id", Json(2)}}));
  send("mark_tip_acquired", props({{"id", Json("LustSoul")}}));
  send("set_fam_room_documents_read", props({{"read", Json(true)}}));
  send("record_one_night");

  const save::ProfileSave profile = er::export_profile_save(state);
  const save::ChallengeSave challenge = er::export_challenge_save(state);
  CHECK_EQ(challenge.bgm_game_level, 3);

  er::RuntimeState restored = er::make_runtime_state(&catalog);
  er::import_profile_save(restored, profile, challenge);
  CHECK(eval(restored, "BCS_ChobiCondition_FamInRoom"));
  CHECK(eval(restored, "BCS_ChobiCondition_BarDrinkUsed"));
  CHECK(eval(restored, "BCS_ChobiCondition_ChallengeBGMLevel",
             props({{"Value", 3}})));
  CHECK(eval(restored, "BCS_ChobiCondition_EndingAchieved",
             props({{"EndingID", 2}})));
  CHECK(eval(restored, "BCS_ChobiCondition_EndingReachedThisRun",
             props({{"EndingID", 2}})));
  CHECK(eval(restored, "BCS_ChobiCondition_TipAcquired",
             props({{"ID", "LustSoul"}})));
  CHECK(eval(restored, "BCS_ChobiCondition_OneNightEnding"));
  CHECK(restored.profile.search.fam_room_documents_read);
  for (const std::string& class_name : er::runtime_condition_classes()) {
    CHECK_EQ(eval(state, class_name.c_str()),
             eval(restored, class_name.c_str()));
  }
  CHECK(er::export_profile_save(restored) == profile);
  CHECK(er::export_challenge_save(restored) == challenge);
}
