// r14 event router tests: kind->category classification (generated 158-kind
// table), recording mocks, concrete RuntimeState-mutating services and
// save/import round-trips.
#include <algorithm>
#include <cmath>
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

  // fix12a agent-16: original IsFamOverkill 0x144df26b0 also requires
  // playerStatus.byte[+0x120] == 0 (0x144df273c cmp byte ptr [rdx+0x120], 0;
  // 0x144df2763 test dl,dl; jne false). Fam 60/50 (excess 10 >= margin 10)
  // yields false once the Player is busted (bar_rule_vectors V128).
  CHECK(!gameplay.apply_battle_overkill(60, 50, {}, true));
  CHECK(!state.battle.fam_overkill);
  CHECK(!eval(state, "BCS_ChobiCondition_FamOverkill"));
  // Non-busted player still reports true at the same Fam overflow.
  CHECK(gameplay.apply_battle_overkill(60, 50, {}, false));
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

// fix12 R2-3: RuntimeDialogueService / RuntimeAudioService /
// RuntimePresentationService apply decoded OutputEvents to the transient
// RuntimeState snapshots. Payloads below are the exact decoded payloads from
// CS_Battle_GameOver, CS_Battle_Glass_Wait_Select and CS_Battle_Win in
// analysis/gameplay/story_bundle.json.
TEST_CASE("event_router.runtime_presentation_audio_dialogue_state") {
  const gsearch::Catalog& catalog = gsearch::default_catalog();
  er::RuntimeState state = er::make_runtime_state(&catalog);
  er::EventRouter router;
  router.bind_runtime_services(state, &catalog);
  CHECK(router.runtime_dialogue() != nullptr);
  CHECK(router.runtime_audio() != nullptr);
  CHECK(router.runtime_presentation() != nullptr);
  CHECK_EQ(router.runtime_dialogue()->events().size(), std::size_t(0));
  CHECK_EQ(router.runtime_audio()->events().size(), std::size_t(0));
  CHECK_EQ(router.runtime_presentation()->events().size(), std::size_t(0));

  auto send = [&](const char* kind, Json payload = Json::object()) {
    return router.dispatch(make_event(kind, "", std::move(payload)));
  };

  // Dialogue + wait (wait_next): decoded BCS_ChobiCommand_Dialogue payload
  // from CS_Battle_Glass_Wait_Select.
  CHECK(send("dialogue",
             props({{"text_key", Json("BATTLE_B-CHOICE_PHASE000_010")},
                    {"auto", Json(true)}})) == er::RouteCategory::Dialogue);
  CHECK_EQ(state.dialogue.last_text_key,
           std::string("BATTLE_B-CHOICE_PHASE000_010"));
  CHECK(state.dialogue.last_auto);
  CHECK_EQ(state.dialogue.dialogue_lines, 1);
  CHECK(send("wait_next") == er::RouteCategory::Wait);
  CHECK_EQ(state.dialogue.wait_events, 1);
  CHECK_EQ(state.dialogue.last_wait_kind, std::string("wait_next"));
  CHECK_EQ(router.runtime_dialogue()->count_kind("dialogue"), 1);
  CHECK_EQ(router.runtime_dialogue()->count_kind("wait_next"), 1);

  // ShowEnding (BCS_ChobiCommand_ShowEnding payload from CS_Battle_GameOver).
  CHECK(send("show_ending",
             props({{"fade_seconds", Json(0.30000001192092896)},
                    {"heading_key", Json("END_HEADING_BAD")},
                    {"name_key", Json("END_000")},
                    {"voice_key", Json("END_000_VOICE")},
                    {"image", Json("/Game/Bacchus/Art/UI/Ending/Thumbnail/"
                                   "T_ENDING_000.T_ENDING_000")}})) ==
        er::RouteCategory::Ui);
  CHECK(state.presentation.ending_visible);
  CHECK_EQ(state.presentation.ending_shows, 1);
  CHECK_EQ(state.presentation.ending_heading_key,
           std::string("END_HEADING_BAD"));
  CHECK_EQ(state.presentation.ending_name_key, std::string("END_000"));
  CHECK_EQ(state.presentation.ending_voice_key, std::string("END_000_VOICE"));
  CHECK_EQ(state.presentation.ending_image_path,
           std::string("/Game/Bacchus/Art/UI/Ending/Thumbnail/"
                       "T_ENDING_000.T_ENDING_000"));
  CHECK(std::abs(state.presentation.ending_fade_seconds - 0.3) < 1e-6);

  // Other presentation categories are recorded without touching ending state.
  CHECK(send("show_main_game_hud",
             props({{"widget", Json("WBP_BarHUD")}})) ==
        er::RouteCategory::Ui);
  CHECK(state.presentation.ending_visible);
  CHECK_EQ(state.presentation.ending_shows, 1);

  // FadeIn(0.5) then FadeOut(0.0) payloads from CS_Battle_GameOver /
  // CS_Battle_Lose.
  CHECK(send("fade_in", props({{"duration", Json(0.5)}})) ==
        er::RouteCategory::Fade);
  CHECK(!state.presentation.faded_out);
  CHECK_EQ(state.presentation.fade_ins, 1);
  CHECK(std::abs(state.presentation.last_fade_seconds - 0.5) < 1e-6);
  CHECK(send("fade_out", props({{"duration", Json(0.0)}})) ==
        er::RouteCategory::Fade);
  CHECK(state.presentation.faded_out);
  CHECK_EQ(state.presentation.fade_outs, 1);
  CHECK(std::abs(state.presentation.last_fade_seconds) < 1e-9);

  // HideEnding (BCS_ChobiCommand_HideEnding payload from CS_Battle_GameOver).
  CHECK(send("hide_ending",
             props({{"fade_seconds", Json(0.30000001192092896)},
                    {"keep_back_seconds", Json(0.20000000298023224)}})) ==
        er::RouteCategory::Ui);
  CHECK(!state.presentation.ending_visible);
  CHECK_EQ(state.presentation.ending_hides, 1);
  CHECK(std::abs(state.presentation.ending_fade_seconds - 0.3) < 1e-6);
  CHECK(std::abs(state.presentation.ending_hide_fade_seconds - 0.3) < 1e-6);
  CHECK(std::abs(state.presentation.ending_keep_back_seconds - 0.2) < 1e-6);

  // Audio: SetBGMVolume with explicit Volume (CS_Battle_GameOver 0.3), then
  // the decoded CS_Battle_Win payload that omits Volume (must not fabricate a
  // volume value).
  CHECK(send("set_bgm_volume",
             props({{"duration", Json(0.30000001192092896)},
                    {"volume", Json(0.30000001192092896)}})) ==
        er::RouteCategory::Audio);
  CHECK(state.audio.has_bgm_volume);
  CHECK(std::abs(state.audio.bgm_volume - 0.3) < 1e-6);
  CHECK_EQ(state.audio.bgm_volume_sets, 1);
  CHECK(send("set_bgm_volume", props({{"duration", Json(1.0)}})) ==
        er::RouteCategory::Audio);
  CHECK_EQ(state.audio.bgm_volume_sets, 2);
  CHECK(state.audio.has_bgm_volume);
  CHECK(std::abs(state.audio.bgm_volume - 0.3) < 1e-6);

  CHECK(send("play_bgm",
             props({{"sound_path",
                     Json("/Game/Bacchus/Audio/BGM/BGM_001.BGM_001")},
                    {"fade_in_time", Json(1.0)}})) == er::RouteCategory::Audio);
  CHECK_EQ(state.audio.current_bgm,
           std::string("/Game/Bacchus/Audio/BGM/BGM_001.BGM_001"));
  CHECK_EQ(state.audio.bgm_plays, 1);
  CHECK(send("play_se",
             props({{"sound_path",
                     Json("/Game/Bacchus/Audio/SE/Blackout.Blackout")}})) ==
        er::RouteCategory::Audio);
  CHECK_EQ(state.audio.last_se,
           std::string("/Game/Bacchus/Audio/SE/Blackout.Blackout"));
  CHECK_EQ(state.audio.se_plays, 1);
  CHECK(send("stop_bgm", props({{"fade_out_time", Json(0.5)}})) ==
        er::RouteCategory::Audio);
  CHECK(state.audio.current_bgm.empty());
  CHECK_EQ(state.audio.bgm_stops, 1);

  // 12 typed events: dialogue(1) + wait(1) + ui(3) + fade(2) + audio(5).
  const er::RouterStats& stats = router.stats();
  CHECK_EQ(stats.total_events, 12);
  CHECK_EQ(stats.typed_command_events, 12);
  CHECK_EQ(stats.routed_events, 12);
  CHECK_EQ(stats.unrouted_events, 0);
  CHECK_EQ(stats.by_category.at("dialogue"), 1);
  CHECK_EQ(stats.by_category.at("wait"), 1);
  CHECK_EQ(stats.by_category.at("ui"), 3);
  CHECK_EQ(stats.by_category.at("fade"), 2);
  CHECK_EQ(stats.by_category.at("audio"), 5);
  CHECK_EQ(router.runtime_presentation()->events().size(), std::size_t(5));
  CHECK_EQ(router.runtime_presentation()->count_category(er::RouteCategory::Ui),
           3);
  CHECK_EQ(
      router.runtime_presentation()->count_category(er::RouteCategory::Fade),
      2);
  CHECK_EQ(router.runtime_audio()->events().size(), std::size_t(5));
  CHECK_EQ(router.runtime_audio()->count_kind("play_se"), 1);
  CHECK_EQ(router.runtime_audio()->count_kind("set_bgm_volume"), 2);

  // The transient snapshots are not persisted through the r28 save mapping.
  const save::ProfileSave profile = er::export_profile_save(state);
  er::RuntimeState restored = er::make_runtime_state(&catalog);
  er::import_profile_save(restored, profile, er::export_challenge_save(state));
  CHECK(!restored.presentation.ending_visible);
  CHECK_EQ(restored.presentation.ending_shows, 0);
  CHECK_EQ(restored.presentation.ending_hides, 0);
  CHECK(restored.audio.current_bgm.empty());
  CHECK(!restored.audio.has_bgm_volume);
  CHECK_EQ(restored.audio.bgm_volume_sets, 0);
  CHECK(restored.dialogue.last_text_key.empty());
  CHECK_EQ(restored.dialogue.dialogue_lines, 0);
  CHECK_EQ(restored.dialogue.wait_events, 0);
  // The live state keeps the applied values after the export.
  CHECK_EQ(state.presentation.ending_shows, 1);
  CHECK_EQ(state.audio.se_plays, 1);
  CHECK_EQ(state.dialogue.dialogue_lines, 1);

  // Replacing a bound service clears only the matching accessor; the old
  // adopted service object stays alive (owned by the router) but stops
  // receiving events.
  const er::RuntimePresentationService* bound_presentation =
      router.runtime_presentation();
  const er::RuntimeAudioService* bound_audio = router.runtime_audio();
  const std::size_t presentation_before = bound_presentation->events().size();
  const std::size_t audio_before = bound_audio->events().size();
  er::RecordingPresentationService recording_presentation;
  router.set_presentation_service(&recording_presentation);
  CHECK(router.runtime_presentation() == nullptr);
  CHECK(router.runtime_audio() != nullptr);
  CHECK(router.runtime_dialogue() != nullptr);
  send("show_main_game_hud", props({{"widget", Json("WBP_BarHUD")}}));
  CHECK_EQ(recording_presentation.events.size(), std::size_t(1));
  CHECK_EQ(bound_presentation->events().size(), presentation_before);

  auto new_audio = std::make_unique<er::RecordingAudioService>();
  er::RecordingAudioService* new_audio_raw = new_audio.get();
  router.adopt_audio_service(std::move(new_audio));
  CHECK(router.runtime_audio() == nullptr);
  send("play_se",
       props({{"sound_path", Json("/Game/Bacchus/Audio/SE/me004.me004")}}));
  CHECK_EQ(new_audio_raw->count_kind("play_se"), 1);
  CHECK_EQ(bound_audio->events().size(), audio_before);
}

// Calling bind_runtime_services() again on the same router recreates the
// router-owned services so they target the new RuntimeState, while an
// externally installed service stays bound and untouched.
TEST_CASE("event_router.rebind_runtime_services_tracks_new_state") {
  const gsearch::Catalog& catalog = gsearch::default_catalog();
  er::RuntimeState state_one = er::make_runtime_state(&catalog);
  er::RuntimeState state_two = er::make_runtime_state(&catalog);
  er::EventRouter router;
  router.bind_runtime_services(state_one, &catalog);
  router.dispatch(make_event(
      "play_bgm",
      "", props({{"sound_path", Json("/Game/Bacchus/BGM/BGM_001.BGM_001")}})));
  CHECK_EQ(state_one.audio.bgm_plays, 1);
  CHECK_EQ(state_two.audio.bgm_plays, 0);

  router.bind_runtime_services(state_two, &catalog);
  CHECK(router.runtime_audio() != nullptr);
  CHECK(router.runtime_dialogue() != nullptr);
  CHECK(router.runtime_presentation() != nullptr);
  router.dispatch(make_event(
      "play_bgm",
      "", props({{"sound_path", Json("/Game/Bacchus/BGM/BGM_002.BGM_002")}})));
  CHECK_EQ(state_one.audio.bgm_plays, 1);
  CHECK_EQ(state_two.audio.bgm_plays, 1);
  CHECK_EQ(state_two.audio.current_bgm,
           std::string("/Game/Bacchus/BGM/BGM_002.BGM_002"));

  // External dialogue service installed before bind is preserved on rebind.
  er::EventRouter external_router;
  er::RecordingDialogueService dialogue;
  external_router.set_dialogue_service(&dialogue);
  external_router.bind_runtime_services(state_one, &catalog);
  CHECK(external_router.runtime_dialogue() == nullptr);
  external_router.bind_runtime_services(state_two, &catalog);
  CHECK(external_router.runtime_dialogue() == nullptr);
  external_router.dispatch(make_event("wait_next", ""));
  CHECK_EQ(dialogue.events.size(), std::size_t(1));
  CHECK_EQ(state_one.dialogue.wait_events, 0);
  CHECK_EQ(state_two.dialogue.wait_events, 0);
}

// fix12 P03-C (agent-5 B_BP_BYTECODE): RuntimePresentationService wiring for
// the 4 decoded BP_ChobiCommand_*_C classes. Payload keys mirror
// ScriptVm::emit_bp_event (src/story/src/vm.cpp): the synchronous
// AddCoinBattleWin event carries latent_delay_scheduled=true / Delay(0.5)
// and the latent resume event carries latent_resume_ran=true plus the
// CalcVictoryCoinReward reward and AddCoin invocation result. The resume
// event re-serializes the full BpExecutionResult (including
// widget_action_invoked), so Pop Coin UI must only be applied once.
TEST_CASE("event_router.runtime_presentation_bp_commands") {
  const gsearch::Catalog& catalog = gsearch::default_catalog();
  er::RuntimeState state = er::make_runtime_state(&catalog);
  const int search_coins_before = state.search.coins;
  const int profile_coins_before = state.profile.coins;
  er::EventRouter router;
  router.bind_runtime_services(state, &catalog);
  auto send = [&](const char* kind, Json payload) {
    return router.dispatch(make_event(kind, "", std::move(payload)));
  };

  // --- AddCoinBattleWin with a host WB_MainGame_C widget and reward 200. ---
  // Sync event: Pop Coin UI invoked, Delay(0.5) scheduled, no reward yet.
  CHECK(send("bp_addcoinbattlewin",
             props({{"program_package",
                     Json("BP_ChobiCommand_AddCoinBattleWin")},
                    {"widget_action_invoked", Json(true)},
                    {"widget_action", Json("Pop Coin UI")},
                    {"widget_action_id", Json(1)},
                    {"array_get_out_of_bounds", Json(false)},
                    {"latent_delay_scheduled", Json(true)},
                    {"delay_seconds", Json(0.5)},
                    {"latent_resume_pending", Json(true)},
                    {"latent_resume_ran", Json(false)},
                    {"reward_computed", Json(false)},
                    {"reward", Json(0)},
                    {"add_coin_invoked", Json(false)},
                    {"coin_balance_delta", Json(0)},
                    {"host_context",
                     props({{"main_game_widget_count", Json(1)},
                            {"select_glass_guide_valid", Json(true)},
                            {"victory_coin_reward", Json(200)}})}})) ==
        er::RouteCategory::Ui);
  CHECK(state.presentation.coin_ui_visible);
  CHECK_EQ(state.presentation.coin_ui_pops, 1);
  CHECK_EQ(state.presentation.coin_ui_pop_skips, 0);
  CHECK(state.presentation.victory_coin_pending);
  CHECK(std::abs(state.presentation.victory_coin_delay_seconds - 0.5) < 1e-9);
  CHECK_EQ(state.presentation.victory_coin_resumes, 0);
  CHECK_EQ(state.presentation.victory_coin_reward_computes, 0);
  CHECK_EQ(state.presentation.victory_coin_add_invocations, 0);
  CHECK_EQ(state.presentation.victory_coin_reward_total, std::int64_t(0));
  CHECK_EQ(state.search.coins, search_coins_before);
  CHECK_EQ(state.profile.coins, profile_coins_before);

  // Latent resume: Delay resolved, CalcVictoryCoinReward=200, AddCoin(200)
  // invoked. Pop Coin UI is NOT re-applied by the resume event, and the
  // presentation service records the reward without mutating the persistent
  // coin balances (RuntimeGameplayService add_coin / MainGameSession
  // award_victory_coin own actual awards).
  CHECK(send("bp_addcoinbattlewin",
             props({{"program_package",
                     Json("BP_ChobiCommand_AddCoinBattleWin")},
                    {"widget_action_invoked", Json(true)},
                    {"widget_action", Json("Pop Coin UI")},
                    {"widget_action_id", Json(1)},
                    {"latent_delay_scheduled", Json(true)},
                    {"delay_seconds", Json(0.5)},
                    {"latent_resume_pending", Json(false)},
                    {"latent_resume_ran", Json(true)},
                    {"world_subsystem_resolved", Json(true)},
                    {"game_instance_subsystem_resolved", Json(true)},
                    {"reward_computed", Json(true)},
                    {"reward", Json(200)},
                    {"add_coin_invoked", Json(true)},
                    {"coin_balance_delta", Json(200)}})) ==
        er::RouteCategory::Ui);
  CHECK(!state.presentation.victory_coin_pending);
  CHECK_EQ(state.presentation.coin_ui_pops, 1);
  CHECK_EQ(state.presentation.coin_ui_pop_skips, 0);
  CHECK(state.presentation.coin_ui_visible);
  CHECK_EQ(state.presentation.victory_coin_resumes, 1);
  CHECK_EQ(state.presentation.victory_coin_reward_computes, 1);
  CHECK_EQ(state.presentation.victory_coin_add_invocations, 1);
  CHECK_EQ(state.presentation.last_victory_coin_reward, std::int64_t(200));
  CHECK_EQ(state.presentation.victory_coin_reward_total, std::int64_t(200));
  CHECK_EQ(state.search.coins, search_coins_before);
  CHECK_EQ(state.profile.coins, profile_coins_before);

  // --- VM default context (main_game_widget_count=0, reward 0): the
  // unguarded Array_Get(FoundWidgets, 0) is out of bounds, Pop Coin UI is
  // skipped, but the Delay/resume still run and AddCoin(0) is invoked. ---
  CHECK(send("bp_addcoinbattlewin",
             props({{"program_package",
                     Json("BP_ChobiCommand_AddCoinBattleWin")},
                    {"widget_action_invoked", Json(false)},
                    {"widget_action", Json("Pop Coin UI")},
                    {"array_get_unguarded", Json(true)},
                    {"array_get_out_of_bounds", Json(true)},
                    {"latent_delay_scheduled", Json(true)},
                    {"delay_seconds", Json(0.5)},
                    {"latent_resume_pending", Json(true)},
                    {"latent_resume_ran", Json(false)},
                    {"reward_computed", Json(false)},
                    {"reward", Json(0)},
                    {"add_coin_invoked", Json(false)},
                    {"coin_balance_delta", Json(0)},
                    {"host_context",
                     props({{"main_game_widget_count", Json(0)},
                            {"select_glass_guide_valid", Json(true)},
                            {"victory_coin_reward", Json(0)}})}})) ==
        er::RouteCategory::Ui);
  CHECK_EQ(state.presentation.coin_ui_pops, 1);
  CHECK_EQ(state.presentation.coin_ui_pop_skips, 1);
  CHECK(state.presentation.coin_ui_visible);
  CHECK(state.presentation.victory_coin_pending);
  CHECK(std::abs(state.presentation.victory_coin_delay_seconds - 0.5) < 1e-9);
  CHECK(send("bp_addcoinbattlewin",
             props({{"program_package",
                     Json("BP_ChobiCommand_AddCoinBattleWin")},
                    {"widget_action_invoked", Json(false)},
                    {"widget_action", Json("Pop Coin UI")},
                    {"array_get_out_of_bounds", Json(true)},
                    {"latent_resume_pending", Json(false)},
                    {"latent_resume_ran", Json(true)},
                    {"world_subsystem_resolved", Json(true)},
                    {"game_instance_subsystem_resolved", Json(true)},
                    {"reward_computed", Json(true)},
                    {"reward", Json(0)},
                    {"add_coin_invoked", Json(true)},
                    {"coin_balance_delta", Json(0)}})) ==
        er::RouteCategory::Ui);
  CHECK(!state.presentation.victory_coin_pending);
  CHECK_EQ(state.presentation.coin_ui_pops, 1);
  CHECK_EQ(state.presentation.coin_ui_pop_skips, 1);
  CHECK_EQ(state.presentation.victory_coin_resumes, 2);
  CHECK_EQ(state.presentation.victory_coin_reward_computes, 2);
  CHECK_EQ(state.presentation.victory_coin_add_invocations, 2);
  CHECK_EQ(state.presentation.last_victory_coin_reward, std::int64_t(0));
  CHECK_EQ(state.presentation.victory_coin_reward_total, std::int64_t(200));
  CHECK_EQ(state.search.coins, search_coins_before);
  CHECK_EQ(state.profile.coins, profile_coins_before);

  // Latent resume with unavailable subsystems: clears pending, counts the
  // resume, but neither computes a reward nor invokes AddCoin.
  CHECK(send("bp_addcoinbattlewin",
             props({{"latent_resume_ran", Json(true)},
                    {"world_subsystem_resolved", Json(false)},
                    {"game_instance_subsystem_resolved", Json(false)},
                    {"reward_computed", Json(false)},
                    {"reward", Json(0)},
                    {"add_coin_invoked", Json(false)},
                    {"coin_balance_delta", Json(0)}})) ==
        er::RouteCategory::Ui);
  CHECK_EQ(state.presentation.victory_coin_resumes, 3);
  CHECK_EQ(state.presentation.victory_coin_reward_computes, 2);
  CHECK_EQ(state.presentation.victory_coin_add_invocations, 2);
  CHECK_EQ(state.presentation.last_victory_coin_reward, std::int64_t(0));

  // --- HideCoinUI: Out Coin UI invoked only when the Array_IsNotEmpty guard
  // takes the true branch (widget_action_invoked=true, action "Out Coin
  // UI"); the empty path and a mismatched action are counted as skips. ---
  CHECK(send("bp_hidecoinui",
             props({{"program_package", Json("BP_ChobiCommand_HideCoinUI")},
                    {"array_is_not_empty_guarded", Json(true)},
                    {"array_is_not_empty", Json(true)},
                    {"widget_action_invoked", Json(true)},
                    {"widget_action", Json("Out Coin UI")},
                    {"widget_action_id", Json(2)},
                    {"latent_resume_ran", Json(false)}})) ==
        er::RouteCategory::Ui);
  CHECK(!state.presentation.coin_ui_visible);
  CHECK_EQ(state.presentation.coin_ui_outs, 1);
  CHECK_EQ(state.presentation.coin_ui_out_skips, 0);
  CHECK(send("bp_hidecoinui",
             props({{"array_is_not_empty_guarded", Json(true)},
                    {"array_is_not_empty", Json(false)},
                    {"widget_action_invoked", Json(false)},
                    {"widget_action", Json("Out Coin UI")}})) ==
        er::RouteCategory::Ui);
  CHECK(!state.presentation.coin_ui_visible);
  CHECK_EQ(state.presentation.coin_ui_outs, 1);
  CHECK_EQ(state.presentation.coin_ui_out_skips, 1);
  CHECK(send("bp_hidecoinui",
             props({{"widget_action_invoked", Json(true)},
                    {"widget_action", Json("StartIn")}})) ==
        er::RouteCategory::Ui);
  CHECK_EQ(state.presentation.coin_ui_outs, 1);
  CHECK_EQ(state.presentation.coin_ui_out_skips, 2);

  // --- Show/HideSelectGlassGuide: StartIn/StartOut invoked only when the
  // array guard passes and SelectGlassGuide is valid. ---
  CHECK(send("bp_showselectglassguide",
             props({{"program_package",
                     Json("BP_ChobiCommand_ShowSelectGlassGuide")},
                    {"widget_class", Json("WB_MainGame_C")},
                    {"select_glass_property", Json("SelectGlassGuide")},
                    {"array_is_not_empty_guarded", Json(true)},
                    {"array_is_not_empty", Json(true)},
                    {"select_glass_property_read", Json(true)},
                    {"select_glass_property_valid", Json(true)},
                    {"widget_action_invoked", Json(true)},
                    {"widget_action", Json("StartIn")},
                    {"widget_action_id", Json(3)},
                    {"latent_resume_ran", Json(false)}})) ==
        er::RouteCategory::Ui);
  CHECK(state.presentation.select_glass_guide_visible);
  CHECK_EQ(state.presentation.select_glass_guide_shows, 1);
  CHECK_EQ(state.presentation.select_glass_guide_hides, 0);
  CHECK_EQ(state.presentation.select_glass_guide_skips, 0);
  CHECK(send("bp_hideselectglassguide",
             props({{"array_is_not_empty", Json(true)},
                    {"select_glass_property_read", Json(true)},
                    {"select_glass_property_valid", Json(true)},
                    {"widget_action_invoked", Json(true)},
                    {"widget_action", Json("StartOut")},
                    {"widget_action_id", Json(4)}})) ==
        er::RouteCategory::Ui);
  CHECK(!state.presentation.select_glass_guide_visible);
  CHECK_EQ(state.presentation.select_glass_guide_shows, 1);
  CHECK_EQ(state.presentation.select_glass_guide_hides, 1);
  CHECK_EQ(state.presentation.select_glass_guide_skips, 0);

  // VM default context: no WB_MainGame_C widgets -> Array_IsNotEmpty false,
  // both commands skip (visibility untouched).
  CHECK(send("bp_showselectglassguide",
             props({{"array_is_not_empty_guarded", Json(true)},
                    {"array_is_not_empty", Json(false)},
                    {"select_glass_property_read", Json(false)},
                    {"select_glass_property_valid", Json(false)},
                    {"widget_action_invoked", Json(false)},
                    {"widget_action", Json("StartIn")}})) ==
        er::RouteCategory::Ui);
  CHECK(send("bp_hideselectglassguide",
             props({{"array_is_not_empty_guarded", Json(true)},
                    {"array_is_not_empty", Json(false)},
                    {"select_glass_property_valid", Json(false)},
                    {"widget_action_invoked", Json(false)},
                    {"widget_action", Json("StartOut")}})) ==
        er::RouteCategory::Ui);
  CHECK(!state.presentation.select_glass_guide_visible);
  CHECK_EQ(state.presentation.select_glass_guide_shows, 1);
  CHECK_EQ(state.presentation.select_glass_guide_hides, 1);
  CHECK_EQ(state.presentation.select_glass_guide_skips, 2);

  // Host context with a widget but null SelectGlassGuide property: property
  // read, invalid -> skipped. A mismatched invoked action is also skipped.
  CHECK(send("bp_showselectglassguide",
             props({{"array_is_not_empty", Json(true)},
                    {"select_glass_property_read", Json(true)},
                    {"select_glass_property_valid", Json(false)},
                    {"widget_action_invoked", Json(false)},
                    {"widget_action", Json("StartIn")}})) ==
        er::RouteCategory::Ui);
  CHECK(send("bp_hideselectglassguide",
             props({{"array_is_not_empty", Json(true)},
                    {"select_glass_property_valid", Json(true)},
                    {"widget_action_invoked", Json(true)},
                    {"widget_action", Json("StartIn")}})) ==
        er::RouteCategory::Ui);
  CHECK_EQ(state.presentation.select_glass_guide_skips, 4);
  CHECK_EQ(state.presentation.select_glass_guide_shows, 1);
  CHECK_EQ(state.presentation.select_glass_guide_hides, 1);

  // All bp_* events are typed Ui events: routed, recorded by the presentation
  // service, never counted as generic/unrouted, and never mutate coins.
  const er::RouterStats& stats = router.stats();
  CHECK_EQ(stats.total_events, 14);
  CHECK_EQ(stats.typed_command_events, 14);
  CHECK_EQ(stats.routed_events, 14);
  CHECK_EQ(stats.unrouted_events, 0);
  CHECK_EQ(stats.by_category.at("ui"), 14);
  CHECK_EQ(stats.unhandled_kinds.size(), std::size_t(0));
  CHECK_EQ(router.runtime_presentation()->events().size(), std::size_t(14));
  CHECK_EQ(router.runtime_presentation()->count_category(er::RouteCategory::Ui),
           14);
  CHECK_EQ(router.runtime_presentation()->count_kind("bp_addcoinbattlewin"), 5);
  CHECK_EQ(router.runtime_presentation()->count_kind("bp_hidecoinui"), 3);
  CHECK_EQ(router.runtime_presentation()->count_kind("bp_showselectglassguide"),
           3);
  CHECK_EQ(router.runtime_presentation()->count_kind("bp_hideselectglassguide"),
           3);
  CHECK_EQ(state.search.coins, search_coins_before);
  CHECK_EQ(state.profile.coins, profile_coins_before);
}

// fix12 helper agent-49 (R2-3 residual flagged by agent-20): ShowEnding and
// HideEnding carry independent FadeSeconds properties (BCS_ChobiCommand_
// ShowEnding / HideEnding). HideEnding must not overwrite the ShowEnding fade.
TEST_CASE("event_router.ending_show_and_hide_fades_are_separate") {
  const gsearch::Catalog& catalog = gsearch::default_catalog();
  er::RuntimeState state = er::make_runtime_state(&catalog);
  er::EventRouter router;
  router.bind_runtime_services(state, &catalog);

  CHECK(router.dispatch(make_event(
            "show_ending",
            "",
            props({{"fade_seconds", Json(0.8)},
                   {"heading_key", Json("END_HEADING_BAD")},
                   {"name_key", Json("END_000")}}))) ==
        er::RouteCategory::Ui);
  CHECK(state.presentation.ending_visible);
  CHECK(std::abs(state.presentation.ending_fade_seconds - 0.8) < 1e-9);
  CHECK(std::abs(state.presentation.ending_hide_fade_seconds) < 1e-9);

  CHECK(router.dispatch(make_event(
            "hide_ending",
            "",
            props({{"fade_seconds", Json(0.2)},
                   {"keep_back_seconds", Json(0.4)}}))) ==
        er::RouteCategory::Ui);
  CHECK(!state.presentation.ending_visible);
  // The show fade is preserved; the hide fade is reported separately.
  CHECK(std::abs(state.presentation.ending_fade_seconds - 0.8) < 1e-9);
  CHECK(std::abs(state.presentation.ending_hide_fade_seconds - 0.2) < 1e-9);
  CHECK(std::abs(state.presentation.ending_keep_back_seconds - 0.4) < 1e-9);
  CHECK_EQ(state.presentation.ending_shows, 1);
  CHECK_EQ(state.presentation.ending_hides, 1);
}

// fix12 helper agent-49 (R2-3 residual flagged by agent-20):
// RuntimeSaveService::new_endings_recorded() counts only deduplicated newly
// recorded ending ids; repeated achieve_ending events and ids already in the
// loaded profile are dispatched (count_kind) but do not increment the save
// record counter.
TEST_CASE("event_router.endings_recorded_counts_deduplicated_new_entries") {
  const gsearch::Catalog& catalog = gsearch::default_catalog();
  er::RuntimeState state = er::make_runtime_state(&catalog);
  // Loaded save already contains ending 2.
  state.profile.achieved_ending_ids = {"2"};
  er::EventRouter router;
  router.bind_runtime_services(state, &catalog);
  CHECK(router.runtime_save() != nullptr);
  if (router.runtime_save() == nullptr) {
    return;
  }
  auto send_ending = [&](int ending_id) {
    CHECK(router.dispatch(make_event(
              "achieve_ending", "",
              props({{"ending_id", Json(ending_id)}}))) ==
          er::RouteCategory::Save);
  };

  CHECK_EQ(router.runtime_save()->new_endings_recorded(), 0);
  send_ending(1);
  CHECK_EQ(router.runtime_save()->new_endings_recorded(), 1);
  CHECK(std::find(state.profile.achieved_ending_ids.begin(),
                  state.profile.achieved_ending_ids.end(),
                  std::string("1")) != state.profile.achieved_ending_ids.end());
  CHECK_EQ(state.search.endings_achieved.size(), std::size_t(1));
  CHECK_EQ(router.runtime_save()->count_kind("achieve_ending"), 1);

  // Duplicate id: event still dispatched/recorded in the event list, but not
  // a new save entry and not double counted in the state vectors.
  send_ending(1);
  CHECK_EQ(router.runtime_save()->new_endings_recorded(), 1);
  CHECK_EQ(router.runtime_save()->count_kind("achieve_ending"), 2);
  CHECK_EQ(state.profile.achieved_ending_ids.size(), std::size_t(2));
  CHECK_EQ(state.profile.ending_ids_reached_this_run.size(), std::size_t(1));
  CHECK_EQ(state.search.endings_achieved.size(), std::size_t(1));

  // Id already present in the loaded save is not newly recorded.
  send_ending(2);
  CHECK_EQ(router.runtime_save()->new_endings_recorded(), 1);
  CHECK_EQ(router.runtime_save()->count_kind("achieve_ending"), 3);
  CHECK_EQ(state.profile.achieved_ending_ids.size(), std::size_t(2));
  CHECK_EQ(state.search.endings_achieved.size(), std::size_t(2));

  // New id 3 increments the deduplicated record counter.
  send_ending(3);
  CHECK_EQ(router.runtime_save()->new_endings_recorded(), 2);
  CHECK_EQ(router.runtime_save()->count_kind("achieve_ending"), 4);
  CHECK_EQ(state.profile.achieved_ending_ids.size(), std::size_t(3));
  CHECK_EQ(state.search.endings_achieved.size(), std::size_t(3));

  // Non-positive ids are not valid endings and are ignored.
  send_ending(0);
  CHECK_EQ(state.profile.achieved_ending_ids.size(), std::size_t(3));

  // Replacing the bound save service clears the runtime_save() accessor and
  // rebinding recreates a router-owned RuntimeSaveService over the state.
  er::RecordingSaveService recording;
  router.set_save_service(&recording);
  CHECK(router.runtime_save() == nullptr);
  router.bind_runtime_services(state, &catalog);
  CHECK(router.runtime_save() != nullptr);
  if (router.runtime_save() != nullptr) {
    CHECK_EQ(router.runtime_save()->new_endings_recorded(), 0);
  }
}
