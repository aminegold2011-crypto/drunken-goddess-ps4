// EventScript runtime event router (task r14, clean-room).
#include "dg/event_runtime/event_router.hpp"

#include <algorithm>
#include <cstdint>
#include <string>
#include <string_view>
#include <utility>

namespace dg::event_runtime {
namespace {

struct EventKindCategory {
  const char* kind;
  const char* category;
};

#include "event_category_table.inc"

constexpr std::size_t kEventKindCategoryCount =
    sizeof(kEventKindCategories) / sizeof(kEventKindCategories[0]);

bool payload_bool(const Json& payload, std::string_view key,
                  bool fallback = false) {
  if (!payload.is_object()) {
    return fallback;
  }
  const Json* value = payload.find(key);
  if (value != nullptr && value->is_bool()) {
    return value->as_bool();
  }
  return fallback;
}

int64_t payload_int(const Json& payload, std::string_view key,
                    int64_t fallback = 0) {
  if (!payload.is_object()) {
    return fallback;
  }
  const Json* value = payload.find(key);
  if (value == nullptr) {
    return fallback;
  }
  if (value->is_integer()) {
    return value->as_int();
  }
  if (value->is_real()) {
    return static_cast<int64_t>(value->as_double());
  }
  return fallback;
}

std::string payload_string(const Json& payload, std::string_view key) {
  if (!payload.is_object()) {
    return std::string();
  }
  const Json* value = payload.find(key);
  if (value != nullptr && value->is_string()) {
    return value->as_string();
  }
  return std::string();
}

// FText payload extraction: the typed command handler emits both
// "<field>_key" (StringTableEntry key) and "<field>" (raw FText struct); fall
// back to the struct's "key" member when only the struct is present.
std::string payload_text_key(const Json& payload, std::string_view key_field,
                             std::string_view struct_field) {
  const std::string direct = payload_string(payload, key_field);
  if (!direct.empty()) {
    return direct;
  }
  if (!payload.is_object()) {
    return std::string();
  }
  const Json* value = payload.find(struct_field);
  if (value != nullptr && value->is_object()) {
    const Json* key = value->find("key");
    if (key != nullptr && key->is_string()) {
      return key->as_string();
    }
  }
  return std::string();
}

bool payload_number(const Json& payload, std::string_view key, double* out) {
  if (!payload.is_object() || out == nullptr) {
    return false;
  }
  const Json* value = payload.find(key);
  if (value == nullptr) {
    return false;
  }
  if (value->is_real()) {
    *out = value->as_double();
    return true;
  }
  if (value->is_integer()) {
    *out = static_cast<double>(value->as_int());
    return true;
  }
  return false;
}

void add_unique(std::vector<std::string>& values, const std::string& value) {
  if (std::find(values.begin(), values.end(), value) == values.end()) {
    values.push_back(value);
  }
}

int count_kind_in(const std::vector<story::OutputEvent>& events,
                  std::string_view kind) {
  return static_cast<int>(std::count_if(
      events.begin(), events.end(), [kind](const story::OutputEvent& event) {
        return event.kind == kind;
      }));
}

}  // namespace

const char* route_category_name(RouteCategory category) {
  switch (category) {
    case RouteCategory::Lifecycle: return "lifecycle";
    case RouteCategory::Control: return "control";
    case RouteCategory::Dialogue: return "dialogue";
    case RouteCategory::Wait: return "wait";
    case RouteCategory::Audio: return "audio";
    case RouteCategory::Animation: return "animation";
    case RouteCategory::Actor: return "actor";
    case RouteCategory::Camera: return "camera";
    case RouteCategory::Board: return "board";
    case RouteCategory::Comic: return "comic";
    case RouteCategory::Effect: return "effect";
    case RouteCategory::Fade: return "fade";
    case RouteCategory::Flow: return "flow";
    case RouteCategory::Gameplay: return "gameplay";
    case RouteCategory::Glass: return "glass";
    case RouteCategory::Input: return "input";
    case RouteCategory::Level: return "level";
    case RouteCategory::Movie: return "movie";
    case RouteCategory::Save: return "save";
    case RouteCategory::System: return "system";
    case RouteCategory::Ui: return "ui";
    case RouteCategory::Unknown: return "unknown";
  }
  return "unknown";
}

RouteCategory route_category_from_name(std::string_view name) {
  if (name == "lifecycle") return RouteCategory::Lifecycle;
  if (name == "control") return RouteCategory::Control;
  if (name == "dialogue") return RouteCategory::Dialogue;
  if (name == "wait") return RouteCategory::Wait;
  if (name == "audio") return RouteCategory::Audio;
  if (name == "animation") return RouteCategory::Animation;
  if (name == "actor") return RouteCategory::Actor;
  if (name == "camera") return RouteCategory::Camera;
  if (name == "board") return RouteCategory::Board;
  if (name == "comic") return RouteCategory::Comic;
  if (name == "effect") return RouteCategory::Effect;
  if (name == "fade") return RouteCategory::Fade;
  if (name == "flow") return RouteCategory::Flow;
  if (name == "gameplay") return RouteCategory::Gameplay;
  if (name == "glass") return RouteCategory::Glass;
  if (name == "input") return RouteCategory::Input;
  if (name == "level") return RouteCategory::Level;
  if (name == "movie") return RouteCategory::Movie;
  if (name == "save") return RouteCategory::Save;
  if (name == "system") return RouteCategory::System;
  if (name == "ui") return RouteCategory::Ui;
  return RouteCategory::Unknown;
}

bool is_lifecycle_kind(std::string_view kind) {
  return kind == "script_started" || kind == "script_finished" ||
         kind == "choice_selected" || kind == "external_event" ||
         kind == "external_resume";
}

const char* event_kind_category(std::string_view kind) {
  for (std::size_t i = 0; i < kEventKindCategoryCount; ++i) {
    if (kind == kEventKindCategories[i].kind) {
      return kEventKindCategories[i].category;
    }
  }
  return nullptr;
}

std::size_t event_kind_category_count() {
  return kEventKindCategoryCount;
}

RouteCategory classify_event_kind(std::string_view kind) {
  if (is_lifecycle_kind(kind)) {
    return RouteCategory::Lifecycle;
  }
  if (kind == "command") {
    return RouteCategory::Unknown;
  }
  const char* category = event_kind_category(kind);
  if (category == nullptr) {
    return RouteCategory::Unknown;
  }
  return route_category_from_name(category);
}

// ---------------------------------------------------------------------------
// Recording mocks
// ---------------------------------------------------------------------------

void RecordingDialogueService::on_dialogue_event(
    const story::OutputEvent& event) {
  events.push_back(event);
}

int RecordingDialogueService::count_kind(std::string_view kind) const {
  return count_kind_in(events, kind);
}

void RecordingAudioService::on_audio_event(const story::OutputEvent& event) {
  events.push_back(event);
}

int RecordingAudioService::count_kind(std::string_view kind) const {
  return count_kind_in(events, kind);
}

void RecordingPresentationService::on_presentation_event(
    RouteCategory category, const story::OutputEvent& event) {
  events.push_back(event);
  categories.push_back(category);
}

int RecordingPresentationService::count_kind(std::string_view kind) const {
  return count_kind_in(events, kind);
}

int RecordingPresentationService::count_category(RouteCategory category) const {
  return static_cast<int>(
      std::count(categories.begin(), categories.end(), category));
}

void RecordingGameplayService::on_gameplay_event(
    const story::OutputEvent& event) {
  events.push_back(event);
}

int RecordingGameplayService::count_kind(std::string_view kind) const {
  return count_kind_in(events, kind);
}

void RecordingSaveService::on_save_event(const story::OutputEvent& event) {
  events.push_back(event);
}

int RecordingSaveService::count_kind(std::string_view kind) const {
  return count_kind_in(events, kind);
}

// ---------------------------------------------------------------------------
// Concrete runtime services
// ---------------------------------------------------------------------------

void RuntimeDialogueService::on_dialogue_event(
    const story::OutputEvent& event) {
  events_.push_back(event);
  const Json& payload = event.payload;
  if (event.kind == "dialogue") {
    // Decoded BCS_ChobiCommand_Dialogue payload (src/story/src/vm.cpp):
    // text_key (StringTableEntry key) and auto flag.
    const std::string text_key = payload_string(payload, "text_key");
    if (!text_key.empty()) {
      state_.dialogue.last_text_key = text_key;
    }
    state_.dialogue.last_auto = payload_bool(payload, "auto", false);
    state_.dialogue.dialogue_lines += 1;
  } else {
    // Wait-category UI flow waits (wait_next, wait_script_time,
    // wait_select_glass, ...). Note the kind `wait` (CBS_Command_Wait) is
    // classified as Control and never reaches this service; timed wait_*
    // payloads expose `seconds` or `duration` when present.
    state_.dialogue.wait_events += 1;
    state_.dialogue.last_wait_kind = event.kind;
    double seconds = 0.0;
    if (payload_number(payload, "seconds", &seconds) ||
        payload_number(payload, "duration", &seconds)) {
      state_.dialogue.last_wait_seconds = seconds;
      state_.dialogue.total_wait_seconds += seconds;
    }
  }
}

int RuntimeDialogueService::count_kind(std::string_view kind) const {
  return count_kind_in(events_, kind);
}

void RuntimeAudioService::on_audio_event(const story::OutputEvent& event) {
  events_.push_back(event);
  const Json& payload = event.payload;
  if (event.kind == "set_challenge_bgm_level") {
    const int level = static_cast<int>(payload_int(payload, "level", 0));
    state_.search.challenge_bgm_level = level;
    state_.challenge.bgm_game_level = level;
  } else if (event.kind == "play_bgm") {
    const std::string sound_path = payload_string(payload, "sound_path");
    if (!sound_path.empty()) {
      state_.audio.current_bgm = sound_path;
    }
    state_.audio.bgm_plays += 1;
  } else if (event.kind == "stop_bgm") {
    state_.audio.current_bgm.clear();
    state_.audio.bgm_stops += 1;
  } else if (event.kind == "play_se") {
    const std::string sound_path = payload_string(payload, "sound_path");
    if (!sound_path.empty()) {
      state_.audio.last_se = sound_path;
    }
    state_.audio.se_plays += 1;
  } else if (event.kind == "set_bgm_volume") {
    state_.audio.bgm_volume_sets += 1;
    double volume = 0.0;
    if (payload_number(payload, "volume", &volume)) {
      state_.audio.has_bgm_volume = true;
      state_.audio.bgm_volume = volume;
    }
  }
}

int RuntimeAudioService::count_kind(std::string_view kind) const {
  return count_kind_in(events_, kind);
}

void RuntimePresentationService::on_presentation_event(
    RouteCategory category, const story::OutputEvent& event) {
  events_.push_back(event);
  categories_.push_back(category);
  const Json& payload = event.payload;
  if (event.kind == "show_ending") {
    state_.presentation.ending_visible = true;
    state_.presentation.ending_shows += 1;
    state_.presentation.ending_heading_key =
        payload_string(payload, "heading_key");
    state_.presentation.ending_name_key = payload_string(payload, "name_key");
    state_.presentation.ending_voice_key =
        payload_string(payload, "voice_key");
    state_.presentation.ending_image_path = payload_string(payload, "image");
    double fade_seconds = 0.0;
    if (payload_number(payload, "fade_seconds", &fade_seconds)) {
      state_.presentation.ending_fade_seconds = fade_seconds;
    }
  } else if (event.kind == "hide_ending") {
    state_.presentation.ending_visible = false;
    state_.presentation.ending_hides += 1;
    double fade_seconds = 0.0;
    if (payload_number(payload, "fade_seconds", &fade_seconds)) {
      // HideEnding FadeSeconds is a distinct decoded property; do not
      // overwrite the ShowEnding fade held in ending_fade_seconds.
      state_.presentation.ending_hide_fade_seconds = fade_seconds;
    }
    double keep_back_seconds = 0.0;
    if (payload_number(payload, "keep_back_seconds", &keep_back_seconds)) {
      state_.presentation.ending_keep_back_seconds = keep_back_seconds;
    }
  } else if (event.kind == "fade_in" || event.kind == "fade_out") {
    const bool fade_out = event.kind == "fade_out";
    state_.presentation.faded_out = fade_out;
    if (fade_out) {
      state_.presentation.fade_outs += 1;
    } else {
      state_.presentation.fade_ins += 1;
    }
    double duration = 0.0;
    if (payload_number(payload, "duration", &duration)) {
      state_.presentation.last_fade_seconds = duration;
    }
  } else if (event.kind == "show_growth_screen") {
    // BCS_ChobiCommand_ShowGrowthScreen Execute 0x144d86f30: fresh
    // WB_GameOver_C (CreateWidget 0x143dc77f0) with IsLevelUpOnly (+0x328) = 0,
    // RetryText override (+0x330) = decoded RetryText key (all 8 decoded
    // exports carry SYS_05BTN_END_020) and hide byte (+0x340) = 0.
    state_.presentation.growth_widget.apply_show_growth_screen(
        payload_text_key(payload, "retry_text_key", "retry_text"));
  } else if (event.kind == "show_growth_screen_left_only") {
    // BCS_ChobiCommand_ShowGrowthScreenLeftOnly overrides the fresh-widget
    // configuration virtual slot (+0x2e8 -> 0x144d872c0): IsLevelUpOnly = 0,
    // empty retry override, hide byte +0x340 = 1; no inheritance from a
    // previous growth command.
    state_.presentation.growth_widget.apply_show_growth_screen_left_only();
  } else if (event.kind == "show_level_up") {
    // BCS_ChobiCommand_ShowLevelUp Execute 0x144d890b0: fresh WB_GameOver_C
    // with IsLevelUpOnly = 1, empty retry override, hide byte = 0; binds
    // OnGrowthFinished (0x144d89400) which opens WB_LevelUpOk.
    state_.presentation.growth_widget.apply_show_level_up();
  } else if (event.kind == "tilt_board") {
    // BCS_ChobiCommand_TiltBoard Execute 0x144d74c60: cmd byte +0x98 (Reset)
    // chooses actor effect 0x144e42f40 (Reset=true) or 0x144e428b0
    // (Reset=false). The VM only serializes the payload key when the decoded
    // export carries the property (TiltBoard_0 has no Reset property and uses
    // the ctor default 0), so an absent key is Reset=false.
    RuntimeBoardState& board = state_.board;
    const bool reset = payload_bool(payload, "reset", false);
    if (reset) {
      board.reset_commands += 1;
      if (board.baseline_saved) {
        // 0x144e42f40: restore the saved transform and clear the word at
        // actor+0x6ac (+0x6ac saved flag and +0x6ad tilted flag).
        board.baseline_saved = false;
        board.tilted = false;
        board.resets_applied += 1;
      } else {
        // 0x144e42f40 returns immediately when actor+0x6ac == 0.
        board.reset_noops += 1;
      }
    } else {
      board.tilt_commands += 1;
      if (!board.baseline_saved) {
        // 0x144e428b0 saves the baseline transform only once per tilt
        // lifecycle (+0x6ac 0 -> 1); repeated tilts keep the first baseline.
        board.baseline_saved = true;
        board.baseline_saves += 1;
      }
      board.tilted = true;  // +0x6ad = 1
    }
  } else if (event.kind == "show_board" || event.kind == "hide_board") {
    // BCS_ChobiCommand_ShowBoard Execute 0x144d74790 / HideBoard Execute
    // 0x144d72f90: ctors 0x144d74760 / 0x144d72f60 set float Speed (+0x98)
    // to 1.0f; Execute resolves the board actor [ctx+0x2a8] and calls its
    // ChobiShowBoard / ChobiHideBoard function (0x144ccbfe0 / 0x144ccbfa0)
    // with that float. The VM serializes "speed" only when the decoded
    // export carries the Speed property (e.g. CS_EVENT_END08 uses 10.0), so
    // an absent key uses the ctor default 1.0f.
    RuntimeBoardState& board = state_.board;
    double speed = 1.0;
    if (!payload_number(payload, "speed", &speed)) {
      speed = 1.0;
    }
    if (event.kind == "show_board") {
      board.show_board_commands += 1;
      board.last_show_board_speed = speed;
      board.visible = true;
    } else {
      board.hide_board_commands += 1;
      board.last_hide_board_speed = speed;
      board.visible = false;
    }
    board.visibility_known = true;
  } else if (event.kind == "bp_addcoinbattlewin") {
    // Decoded BP_ChobiCommand_AddCoinBattleWin_C ubergraph: the synchronous
    // Execute path pops the coin UI when a WB_MainGame_C widget exists
    // (pc 310) and schedules KismetSystemLibrary:Delay(0.5) at pc 346; the
    // latent resume (latent_resume_ran=true, pc 26..136) resolves the world
    // and game-instance subsystems, runs CalcVictoryCoinReward and invokes
    // PlayerProgress::AddCoin(reward). The resume event re-serializes the
    // whole result (including widget_action_invoked), so the Pop action is
    // only applied on the synchronous event; the resume event only resolves
    // the pending delay and records the reward/add-coin call.
    if (payload_bool(payload, "latent_resume_ran", false)) {
      state_.presentation.victory_coin_pending = false;
      state_.presentation.victory_coin_resumes += 1;
      if (payload_bool(payload, "reward_computed", false)) {
        state_.presentation.victory_coin_reward_computes += 1;
        state_.presentation.last_victory_coin_reward =
            payload_int(payload, "reward", 0);
      }
      if (payload_bool(payload, "add_coin_invoked", false)) {
        const int64_t delta =
            payload_int(payload, "coin_balance_delta",
                        payload_int(payload, "reward", 0));
        state_.presentation.victory_coin_add_invocations += 1;
        state_.presentation.victory_coin_reward_total += delta;
        state_.presentation.last_victory_coin_reward =
            payload_int(payload, "reward", delta);
      }
    } else {
      const bool pop_invoked =
          payload_bool(payload, "widget_action_invoked", false) &&
          payload_string(payload, "widget_action") == "Pop Coin UI";
      if (pop_invoked) {
        state_.presentation.coin_ui_visible = true;
        state_.presentation.coin_ui_pops += 1;
      } else {
        state_.presentation.coin_ui_pop_skips += 1;
      }
      if (payload_bool(payload, "latent_delay_scheduled", false)) {
        state_.presentation.victory_coin_pending = true;
        double delay_seconds = 0.0;
        if (payload_number(payload, "delay_seconds", &delay_seconds)) {
          state_.presentation.victory_coin_delay_seconds = delay_seconds;
        }
      }
    }
  } else if (event.kind == "bp_hidecoinui") {
    // Decoded BP_ChobiCommand_HideCoinUI_C: Array_IsNotEmpty(FoundWidgets)
    // guard (pc 88/139) then Item.Out Coin UI() at pc 208; the empty path
    // skips the widget call and only calls FinishExecute.
    const bool out_invoked =
        payload_bool(payload, "widget_action_invoked", false) &&
        payload_string(payload, "widget_action") == "Out Coin UI";
    if (out_invoked) {
      state_.presentation.coin_ui_visible = false;
      state_.presentation.coin_ui_outs += 1;
    } else {
      state_.presentation.coin_ui_out_skips += 1;
    }
  } else if (event.kind == "bp_showselectglassguide" ||
             event.kind == "bp_hideselectglassguide") {
    // Decoded BP_ChobiCommand_Show/HideSelectGlassGuide_C: same
    // Array_IsNotEmpty guard then SelectGlassGuide.StartIn()/StartOut() at
    // pc 208 when the SelectGlassGuide property is valid; a null property or
    // missing WB_MainGame_C widget skips the call.
    const bool show = event.kind == "bp_showselectglassguide";
    const std::string expected_action = show ? "StartIn" : "StartOut";
    const bool invoked =
        payload_bool(payload, "widget_action_invoked", false) &&
        payload_string(payload, "widget_action") == expected_action;
    if (invoked) {
      state_.presentation.select_glass_guide_visible = show;
      if (show) {
        state_.presentation.select_glass_guide_shows += 1;
      } else {
        state_.presentation.select_glass_guide_hides += 1;
      }
    } else {
      state_.presentation.select_glass_guide_skips += 1;
    }
  }
}

int RuntimePresentationService::count_kind(std::string_view kind) const {
  return count_kind_in(events_, kind);
}

int RuntimePresentationService::count_category(RouteCategory category) const {
  return static_cast<int>(
      std::count(categories_.begin(), categories_.end(), category));
}

void RuntimeGameplayService::on_gameplay_event(
    const story::OutputEvent& event) {
  events_.push_back(event);
  applied_.push_back(event.kind);
  const Json& payload = event.payload;
  if (event.kind == "set_fam_in_room") {
    const bool in_room = payload_bool(payload, "in_room", false);
    state_.search.fam_in_room = in_room;
    state_.profile.fam_in_room = in_room;
  } else if (event.kind == "set_player_in_fam_room") {
    state_.search.player_in_fam_room = payload_bool(payload, "in_room", false);
  } else if (event.kind == "clear_fam_room_morning_talk") {
    state_.search.fam_room_morning_talk = false;
    state_.profile.fam_room_morning_talk_pending = false;
  } else if (event.kind == "use_bar_drink") {
    if (catalog_ != nullptr) {
      const gameplay::search::BarDrinkResult result =
          gameplay::search::perform_bar_drink(*catalog_, state_.search);
      (void)result;
    } else {
      state_.search.bar_drink_used = true;
      state_.search.bar_drink_count += 1;
    }
    state_.profile.search.bar_drink_used = state_.search.bar_drink_used;
  } else if (event.kind == "advance_challenge_rounds") {
    int count = static_cast<int>(payload_int(payload, "count", 0));
    if (count <= 0) {
      count = 1;
    }
    state_.search.challenge_rounds_advanced += count;
    state_.challenge.battle_round += count;
    state_.challenge_rounds_advanced += count;
  } else if (event.kind == "approve_level_advance") {
    const int level = state_.search.game_level;
    if (std::find(state_.search.script_approved_levels.begin(),
                  state_.search.script_approved_levels.end(),
                  level) == state_.search.script_approved_levels.end()) {
      state_.search.script_approved_levels.push_back(level);
    }
    bool advanced = false;
    if (catalog_ != nullptr) {
      const gameplay::search::LevelAdvanceResult result =
          gameplay::search::advance_level(*catalog_, state_.search,
                                          gameplay::search::RuleHooks{});
      advanced = result.ok;
      if (result.ok) {
        state_.profile.game_level = state_.search.game_level;
        state_.profile.level_win_count = state_.search.level_win_count;
      }
    } else {
      advanced = true;
    }
    state_.battle.level_advanced = advanced;
  } else if (event.kind == "add_coin") {
    const int amount =
        static_cast<int>(payload_int(payload, "amount", 0));
    state_.search.coins += amount;
    state_.profile.coins += amount;
  } else if (event.kind == "start_search_mode") {
    // BCS_ChobiCommand_StartSearchMode wrapper 0x144d74b00 maps cmd+0x98 Win
    // -> arg1 (default true) and cmd+0x99 EventScene -> arg2 (default false);
    // BCS_SearchModeSubsystem::Start 0x144e200f0 returns RejectedAlreadyActive
    // when [0x1f1] != 0 and RejectedArg2 when arg2 != 0, before resolving the
    // subsystem (gameplay/native_script_effects.h). EventScene=true
    // (CS_EVENT_000_00 export 29) is an event-scene transition and must not
    // flip search_active/profile.search.in_progress.
    const bool win = payload_bool(payload, "win", true);
    const bool event_scene = payload_bool(payload, "event_scene", false);
    RuntimeSearchCommandState& command = state_.search_command;
    command.start_requests += 1;
    command.last_win = win;
    command.last_event_scene = event_scene;
    if (state_.search.search_active) {
      command.rejected_already_active += 1;
      command.last_outcome = "rejected_already_active";
    } else if (event_scene) {
      command.rejected_event_scene += 1;
      command.last_outcome = "rejected_event_scene";
    } else {
      state_.search.search_active = true;
      state_.profile.search.in_progress = true;
      command.started += 1;
      command.last_outcome = "started";
    }
  } else if (event.kind == "resume_search_mode") {
    state_.search.search_active = true;
    state_.profile.search.in_progress = true;
    state_.search.suspended_search = false;
    state_.search.search_resumed = true;
  } else if (event.kind == "apply_battle_start_bonus") {
    state_.battle.after_retry = false;
    state_.battle.fam_overkill = false;
    state_.battle.fam_retreat_on_win = false;
  } else if (event.kind == "remove_all_glasses") {
    // BCS_ChobiCommand_RemoveAllGlasses Execute 0x144d6d3d0 resolves the
    // board glass container ([ctx+0x1e8]+0x310/+0x318) and destroys every
    // valid entry through 0x144dc6a40, emptying the live array. RuntimeState
    // has no glass list; record the executed clear command.
    state_.board.remove_all_glasses_commands += 1;
  }
  // Remaining typed gameplay/level/glass/flow events are presentation,
  // location, camera/board preview or sub-level requests without a persistent
  // RuntimeState field; they are recorded in events_/applied_.
}

bool RuntimeGameplayService::apply_battle_overkill(
    int fam_intoxication, int fam_alcohol_max,
    const gameplay::scoring::ScoringHooks& hooks, bool player_busted) {
  return apply_fam_overkill(state_, fam_intoxication, fam_alcohol_max, hooks,
                            player_busted);
}

int RuntimeGameplayService::count_kind(std::string_view kind) const {
  return count_kind_in(events_, kind);
}

void RuntimeSaveService::on_save_event(const story::OutputEvent& event) {
  events_.push_back(event);
  applied_.push_back(event.kind);
  const Json& payload = event.payload;
  if (event.kind == "achieve_ending") {
    const int ending_id =
        static_cast<int>(payload_int(payload, "ending_id", 0));
    if (ending_id > 0) {
      // Record whether this id is genuinely new before mutating the save
      // state so new_endings_recorded() reflects deduplicated new entries
      // (including ids already present in a loaded profile).
      const bool already_recorded =
          ending_list_contains(state_.profile.achieved_ending_ids, ending_id);
      const std::string token = std::to_string(ending_id);
      add_unique(state_.profile.achieved_ending_ids, token);
      add_unique(state_.profile.ending_ids_reached_this_run, token);
      if (std::find(state_.search.endings_achieved.begin(),
                    state_.search.endings_achieved.end(),
                    ending_id) == state_.search.endings_achieved.end()) {
        state_.search.endings_achieved.push_back(ending_id);
      }
      if (!already_recorded) {
        ++new_endings_recorded_;
      }
    }
  } else if (event.kind == "mark_tip_acquired") {
    const std::string tip_id = payload_string(payload, "id");
    if (!tip_id.empty()) {
      add_unique(state_.profile.acquired_tip_ids, tip_id);
    }
  } else if (event.kind == "mark_painting_seen") {
    const std::string painting_id = payload_string(payload, "painting_id");
    if (!painting_id.empty()) {
      add_unique(state_.profile.seen_painting_ids, painting_id);
    }
  } else if (event.kind == "set_fam_room_documents_read") {
    state_.profile.search.fam_room_documents_read =
        payload_bool(payload, "read", false);
  } else if (event.kind == "record_one_night") {
    state_.profile.one_night_count += 1;
  } else if (event.kind == "retry_from_last_battle_on_retry" ||
             event.kind == "retry_from_previous_search_on_retry" ||
             event.kind == "retry_from_search_on_retry") {
    state_.battle.after_retry = true;
  }
  // "achievement" is recorded as a routed event; the local achievement
  // records store (r28 AchievementsSave) is not part of RuntimeState.
}

int RuntimeSaveService::count_kind(std::string_view kind) const {
  return count_kind_in(events_, kind);
}

// ---------------------------------------------------------------------------
// EventRouter
// ---------------------------------------------------------------------------

void EventRouter::adopt_dialogue_service(
    std::unique_ptr<DialogueService> service) {
  dialogue_ = service.get();
  runtime_dialogue_ = nullptr;
  owned_dialogue_.push_back(std::move(service));
}

void EventRouter::adopt_audio_service(
    std::unique_ptr<AudioService> service) {
  audio_ = service.get();
  runtime_audio_ = nullptr;
  owned_audio_.push_back(std::move(service));
}

void EventRouter::adopt_presentation_service(
    std::unique_ptr<PresentationService> service) {
  presentation_ = service.get();
  runtime_presentation_ = nullptr;
  owned_presentation_.push_back(std::move(service));
}

void EventRouter::adopt_gameplay_service(
    std::unique_ptr<GameplayService> service) {
  gameplay_ = service.get();
  owned_gameplay_.push_back(std::move(service));
}

void EventRouter::adopt_save_service(std::unique_ptr<SaveService> service) {
  save_ = service.get();
  runtime_save_ = nullptr;
  owned_save_.push_back(std::move(service));
}

RuntimeGameplayService& EventRouter::bind_runtime_services(
    RuntimeState& state, const gameplay::search::Catalog* catalog) {
  // Dialogue/audio/presentation slots that already hold a caller-installed
  // service keep it (the Runtime* accessors stay null for those slots).
  // Slots created by an earlier bind_runtime_services() call are recreated so
  // they keep updating the `state` passed here. Gameplay/save are always
  // adopted.
  if (dialogue_ == nullptr || dialogue_ == runtime_dialogue_) {
    auto dialogue_service = std::make_unique<RuntimeDialogueService>(state);
    RuntimeDialogueService* dialogue_reference = dialogue_service.get();
    adopt_dialogue_service(std::move(dialogue_service));
    runtime_dialogue_ = dialogue_reference;
  }
  if (audio_ == nullptr || audio_ == runtime_audio_) {
    auto audio_service = std::make_unique<RuntimeAudioService>(state);
    RuntimeAudioService* audio_reference = audio_service.get();
    adopt_audio_service(std::move(audio_service));
    runtime_audio_ = audio_reference;
  }
  if (presentation_ == nullptr || presentation_ == runtime_presentation_) {
    auto presentation_service =
        std::make_unique<RuntimePresentationService>(state);
    RuntimePresentationService* presentation_reference =
        presentation_service.get();
    adopt_presentation_service(std::move(presentation_service));
    runtime_presentation_ = presentation_reference;
  }

  auto gameplay_service =
      std::make_unique<RuntimeGameplayService>(state, catalog);
  RuntimeGameplayService& reference = *gameplay_service;
  adopt_gameplay_service(std::move(gameplay_service));
  auto save_service = std::make_unique<RuntimeSaveService>(state);
  RuntimeSaveService* save_reference = save_service.get();
  adopt_save_service(std::move(save_service));
  runtime_save_ = save_reference;
  return reference;
}

RouteCategory EventRouter::dispatch(const story::OutputEvent& event) {
  ++stats_.total_events;
  ++stats_.by_kind[event.kind];
  const RouteCategory category = classify_event_kind(event.kind);
  const std::string category_name = route_category_name(category);
  ++stats_.by_category[category_name];

  if (category == RouteCategory::Lifecycle) {
    ++stats_.lifecycle_events;
    return category;
  }
  if (category == RouteCategory::Control) {
    ++stats_.control_events;
    return category;
  }
  if (category == RouteCategory::Unknown) {
    if (event.kind == "command") {
      ++stats_.generic_command_events;
      const std::string class_key = event.command_class.empty()
                                        ? payload_string(event.payload,
                                                         "class_name")
                                        : event.command_class;
      ++stats_.generic_classes[class_key];
      ++stats_.unhandled_kinds[class_key.empty() ? event.kind : class_key];
    } else {
      ++stats_.unclassified_events;
      ++stats_.unhandled_kinds[event.kind];
    }
    ++stats_.unrouted_events;
    ++stats_.unrouted_by_category["unknown"];
    return category;
  }

  ++stats_.typed_command_events;
  auto mark_unrouted = [&]() {
    ++stats_.unrouted_events;
    ++stats_.unrouted_by_category[category_name];
    ++stats_.unhandled_kinds[event.kind];
  };

  switch (category) {
    case RouteCategory::Dialogue:
    case RouteCategory::Wait:
      if (dialogue_ == nullptr) {
        mark_unrouted();
      } else {
        dialogue_->on_dialogue_event(event);
        ++stats_.routed_events;
      }
      break;
    case RouteCategory::Audio:
      if (audio_ == nullptr) {
        mark_unrouted();
      } else {
        audio_->on_audio_event(event);
        ++stats_.routed_events;
      }
      break;
    case RouteCategory::Gameplay:
    case RouteCategory::Level:
    case RouteCategory::Glass:
    case RouteCategory::Flow:
      if (gameplay_ == nullptr) {
        mark_unrouted();
      } else {
        gameplay_->on_gameplay_event(event);
        ++stats_.routed_events;
      }
      break;
    case RouteCategory::Save:
      if (save_ == nullptr) {
        mark_unrouted();
      } else {
        save_->on_save_event(event);
        ++stats_.routed_events;
      }
      break;
    case RouteCategory::Animation:
    case RouteCategory::Actor:
    case RouteCategory::Camera:
    case RouteCategory::Board:
    case RouteCategory::Comic:
    case RouteCategory::Effect:
    case RouteCategory::Fade:
    case RouteCategory::Input:
    case RouteCategory::Movie:
    case RouteCategory::System:
    case RouteCategory::Ui:
      if (presentation_ == nullptr) {
        mark_unrouted();
      } else {
        presentation_->on_presentation_event(category, event);
        ++stats_.routed_events;
      }
      break;
    case RouteCategory::Lifecycle:
    case RouteCategory::Control:
    case RouteCategory::Unknown:
      break;
  }
  return category;
}

}  // namespace dg::event_runtime
