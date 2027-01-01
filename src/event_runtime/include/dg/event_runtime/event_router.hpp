// EventScript runtime event router (task r14, clean-room).
//
// The r02 ScriptVm emits every command/dialogue/wait as a structured
// OutputEvent (`kind`, `command_class`, `payload`). This module classifies
// every event kind through the generated event_command_handlers table
// (158 distinct kinds, 173 command classes: 165 typed_event, 4 silent_control,
// 4 generic_unknown) and routes each event to a small subsystem service
// interface:
//
//   DialogueService      dialogue + wait categories (dialogue/wait_* UI flow)
//   AudioService         audio category (play/stop SE/BGM, voice effect,
//                        challenge BGM level)
//   PresentationService  animation, actor, camera, board, comic, effect, fade,
//                        input, movie, system, ui
//   GameplayService      gameplay, level, glass, flow (state-mutating commands)
//   SaveService          save category (endings, tips, paintings, retry ...)
//
// Lifecycle events (script_started/finished, choice_selected, external_*) and
// control-flow events (if/switch/random/run_script/jump/log/call_function/
// wait) are observed and counted, not dispatched. The 4 decoded
// BP_ChobiCommand_*_C classes emit typed bp_addcoinbattlewin / bp_hidecoinui /
// bp_showselectglassguide / bp_hideselectglassguide events classified as
// RouteCategory::Ui; RuntimePresentationService applies their decoded
// widget/latent-reward semantics to RuntimeState.presentation. Any `command`
// event (unmapped generic class) is classified as RouteCategory::Unknown and
// counted as a generic gap event.
#pragma once

#include <cstddef>
#include <cstdint>
#include <map>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

#include "dg/event_runtime/condition_providers.hpp"
#include "dg/story/vm.hpp"

namespace dg::event_runtime {

enum class RouteCategory : std::uint8_t {
  Lifecycle = 0,
  Control,
  Dialogue,
  Wait,
  Audio,
  Animation,
  Actor,
  Camera,
  Board,
  Comic,
  Effect,
  Fade,
  Flow,
  Gameplay,
  Glass,
  Input,
  Level,
  Movie,
  Save,
  System,
  Ui,
  Unknown,
};

// Lowercase category token matching event_command_handlers.json ("audio",
// "gameplay", ...) plus "lifecycle" and "unknown".
const char* route_category_name(RouteCategory category);
RouteCategory route_category_from_name(std::string_view name);

bool is_lifecycle_kind(std::string_view kind);
// Looks up the generated kind->category table. Returns nullptr when `kind`
// has no table entry (lifecycle kinds and unrecognized kinds).
const char* event_kind_category(std::string_view kind);
std::size_t event_kind_category_count();
// Classifies a VM OutputEvent.kind:
//   lifecycle kinds -> Lifecycle
//   generic `command` and unrecognized kinds -> Unknown
//   table kinds -> category from event_command_handlers.json
RouteCategory classify_event_kind(std::string_view kind);

struct RouterStats {
  int total_events = 0;
  int lifecycle_events = 0;
  int control_events = 0;
  // All non-lifecycle, non-control events with a decoded typed event kind
  // (includes typed gameplay/save/audio/dialogue/wait/... command events).
  int typed_command_events = 0;
  // Events with kind == "command" (BP_ChobiCommand_*_C schema_mapped=false).
  int generic_command_events = 0;
  int unclassified_events = 0;
  // typed + generic + unclassified split further into routed/unrouted.
  int routed_events = 0;
  int unrouted_events = 0;
  std::map<std::string, int> by_category;
  std::map<std::string, int> by_kind;
  std::map<std::string, int> generic_classes;
  std::map<std::string, int> unrouted_by_category;
  std::map<std::string, int> unhandled_kinds;
};

// ---------------------------------------------------------------------------
// Subsystem service interfaces (small, mockable)
// ---------------------------------------------------------------------------

class DialogueService {
 public:
  virtual ~DialogueService() = default;
  // Categories: Dialogue, Wait.
  virtual void on_dialogue_event(const story::OutputEvent& event) = 0;
};

class AudioService {
 public:
  virtual ~AudioService() = default;
  // Category: Audio.
  virtual void on_audio_event(const story::OutputEvent& event) = 0;
};

class PresentationService {
 public:
  virtual ~PresentationService() = default;
  // Categories: Animation, Actor, Camera, Board, Comic, Effect, Fade, Input,
  // Movie, System, Ui (and any future presentation category routed here).
  virtual void on_presentation_event(RouteCategory category,
                                     const story::OutputEvent& event) = 0;
};

class GameplayService {
 public:
  virtual ~GameplayService() = default;
  // Categories: Gameplay, Level, Glass, Flow.
  virtual void on_gameplay_event(const story::OutputEvent& event) = 0;
};

class SaveService {
 public:
  virtual ~SaveService() = default;
  // Category: Save.
  virtual void on_save_event(const story::OutputEvent& event) = 0;
};

// ---------------------------------------------------------------------------
// Recording mocks
// ---------------------------------------------------------------------------

class RecordingDialogueService final : public DialogueService {
 public:
  void on_dialogue_event(const story::OutputEvent& event) override;
  int count_kind(std::string_view kind) const;
  std::vector<story::OutputEvent> events;
};

class RecordingAudioService final : public AudioService {
 public:
  void on_audio_event(const story::OutputEvent& event) override;
  int count_kind(std::string_view kind) const;
  std::vector<story::OutputEvent> events;
};

class RecordingPresentationService final : public PresentationService {
 public:
  void on_presentation_event(RouteCategory category,
                             const story::OutputEvent& event) override;
  int count_kind(std::string_view kind) const;
  int count_category(RouteCategory category) const;
  std::vector<story::OutputEvent> events;
  std::vector<RouteCategory> categories;
};

class RecordingGameplayService final : public GameplayService {
 public:
  void on_gameplay_event(const story::OutputEvent& event) override;
  int count_kind(std::string_view kind) const;
  std::vector<story::OutputEvent> events;
};

class RecordingSaveService final : public SaveService {
 public:
  void on_save_event(const story::OutputEvent& event) override;
  int count_kind(std::string_view kind) const;
  std::vector<story::OutputEvent> events;
};

// ---------------------------------------------------------------------------
// Concrete runtime state-updating services
// ---------------------------------------------------------------------------

// Dialogue/wait service that records routed dialogue- and wait-category
// events and applies the decoded Dialogue text_key/auto and any wait_*
// seconds/duration properties to RuntimeState.dialogue.
class RuntimeDialogueService final : public DialogueService {
 public:
  explicit RuntimeDialogueService(RuntimeState& state) : state_(state) {}
  void on_dialogue_event(const story::OutputEvent& event) override;
  const std::vector<story::OutputEvent>& events() const { return events_; }
  int count_kind(std::string_view kind) const;

 private:
  RuntimeState& state_;
  std::vector<story::OutputEvent> events_;
};

// Audio service that records routed audio events, applies
// set_challenge_bgm_level to RuntimeState.search.challenge_bgm_level and
// RuntimeState.challenge.bgm_game_level, and applies the decoded
// play_bgm/stop_bgm/play_se/set_bgm_volume commands to RuntimeState.audio.
class RuntimeAudioService final : public AudioService {
 public:
  explicit RuntimeAudioService(RuntimeState& state) : state_(state) {}
  void on_audio_event(const story::OutputEvent& event) override;
  const std::vector<story::OutputEvent>& events() const { return events_; }
  int count_kind(std::string_view kind) const;

 private:
  RuntimeState& state_;
  std::vector<story::OutputEvent> events_;
};

// Presentation service that records every routed presentation-category event
// and applies the decoded ShowEnding/HideEnding (BCS_ChobiCommand_ShowEnding
// 0x144d86610 / HideEnding 0x144d7f010), fade_in/fade_out, the decoded
// growth-widget commands (show_growth_screen 0x144d86f30 /
// show_growth_screen_left_only +0x2e8 0x144d872c0 / show_level_up 0x144d890b0
// -> RuntimeState.presentation.growth_widget), and the 4 decoded
// BP_ChobiCommand_*_C command events (bp_addcoinbattlewin / bp_hidecoinui /
// bp_showselectglassguide / bp_hideselectglassguide) to
// RuntimeState.presentation.
class RuntimePresentationService final : public PresentationService {
 public:
  explicit RuntimePresentationService(RuntimeState& state) : state_(state) {}
  void on_presentation_event(RouteCategory category,
                             const story::OutputEvent& event) override;
  const std::vector<story::OutputEvent>& events() const { return events_; }
  int count_kind(std::string_view kind) const;
  int count_category(RouteCategory category) const;

 private:
  RuntimeState& state_;
  std::vector<story::OutputEvent> events_;
  std::vector<RouteCategory> categories_;
};

// Gameplay/level/glass/flow service applying the decoded typed commands to
// RuntimeState with the completed g03 module. When `catalog` is supplied,
// use_bar_drink runs gameplay::search::perform_bar_drink and
// approve_level_advance runs gameplay::search::advance_level.
class RuntimeGameplayService final : public GameplayService {
 public:
  explicit RuntimeGameplayService(
      RuntimeState& state,
      const gameplay::search::Catalog* catalog = nullptr)
      : state_(state), catalog_(catalog) {}
  void on_gameplay_event(const story::OutputEvent& event) override;
  // P03-C: evaluates the recovered g02/p07 overkill predicate for the Fam
  // actor (IsFamOverkill 0x144df26b0 / GetExcessAlcohol 0x144daa4d0, margin
  // Rule+0xec CDO 10) and stores state.battle.fam_overkill so
  // BCS_ChobiCondition_FamOverkill reflects the current battle round.
  // Returns the evaluated predicate.
  // player_busted mirrors the player status byte +0x120 required to be 0
  // by IsFamOverkill (0x144df26b0).
  bool apply_battle_overkill(int fam_intoxication, int fam_alcohol_max,
                             const gameplay::scoring::ScoringHooks& hooks = {},
                             bool player_busted = false);
  const std::vector<std::string>& applied() const { return applied_; }
  const std::vector<story::OutputEvent>& events() const { return events_; }
  int count_kind(std::string_view kind) const;

 private:
  RuntimeState& state_;
  const gameplay::search::Catalog* catalog_;
  std::vector<std::string> applied_;
  std::vector<story::OutputEvent> events_;
};

// Save service applying endings, tips, paintings, documents-read, one-night
// counters and retry flags to RuntimeState (ProfileSave/ChallengeSave view).
class RuntimeSaveService final : public SaveService {
 public:
  explicit RuntimeSaveService(RuntimeState& state) : state_(state) {}
  void on_save_event(const story::OutputEvent& event) override;
  const std::vector<std::string>& applied() const { return applied_; }
  const std::vector<story::OutputEvent>& events() const { return events_; }
  int count_kind(std::string_view kind) const;
  // Number of achieve_ending events that added a genuinely new ending id to
  // the persistent profile record (profile.achieved_ending_ids; the run-only
  // search.endings_achieved mirror is updated at the same time). Repeated ids
  // and ids already present in a loaded profile are dispatched and counted by
  // count_kind("achieve_ending") but are not recorded again.
  int new_endings_recorded() const { return new_endings_recorded_; }

 private:
  RuntimeState& state_;
  std::vector<std::string> applied_;
  std::vector<story::OutputEvent> events_;
  int new_endings_recorded_ = 0;
};

// ---------------------------------------------------------------------------
// EventRouter
// ---------------------------------------------------------------------------

class EventRouter {
 public:
  EventRouter() = default;
  EventRouter(const EventRouter&) = delete;
  EventRouter& operator=(const EventRouter&) = delete;

  void set_dialogue_service(DialogueService* service) {
    dialogue_ = service;
    if (dialogue_ != runtime_dialogue_) {
      runtime_dialogue_ = nullptr;
    }
  }
  void set_audio_service(AudioService* service) {
    audio_ = service;
    if (audio_ != runtime_audio_) {
      runtime_audio_ = nullptr;
    }
  }
  void set_presentation_service(PresentationService* service) {
    presentation_ = service;
    if (presentation_ != runtime_presentation_) {
      runtime_presentation_ = nullptr;
    }
  }
  void set_gameplay_service(GameplayService* service) { gameplay_ = service; }
  void set_save_service(SaveService* service) {
    save_ = service;
    if (save_ != runtime_save_) {
      runtime_save_ = nullptr;
    }
  }

  // Adopts ownership of a service and binds it to its routing slot.
  void adopt_dialogue_service(std::unique_ptr<DialogueService> service);
  void adopt_audio_service(std::unique_ptr<AudioService> service);
  void adopt_presentation_service(std::unique_ptr<PresentationService> service);
  void adopt_gameplay_service(std::unique_ptr<GameplayService> service);
  void adopt_save_service(std::unique_ptr<SaveService> service);

  // Creates and binds RuntimeDialogueService, RuntimeAudioService,
  // RuntimePresentationService, RuntimeGameplayService and RuntimeSaveService
  // around `state` (catalog optional). Caller-installed dialogue/audio/
  // presentation services are preserved; services previously created by this
  // method are recreated so they track the `state` passed here. The router
  // owns the created services for its lifetime; returns the gameplay service
  // reference for inspection.
  RuntimeGameplayService& bind_runtime_services(
      RuntimeState& state,
      const gameplay::search::Catalog* catalog = nullptr);

  // Non-owning pointers to the concrete services created by the most recent
  // bind_runtime_services() call while they remain the active bound services;
  // null when the slot was already bound by the caller or was replaced via
  // set_* / adopt_*.
  const RuntimeDialogueService* runtime_dialogue() const {
    return runtime_dialogue_;
  }
  const RuntimeAudioService* runtime_audio() const { return runtime_audio_; }
  const RuntimePresentationService* runtime_presentation() const {
    return runtime_presentation_;
  }
  const RuntimeSaveService* runtime_save() const { return runtime_save_; }

  // Classifies and routes one VM OutputEvent. Returns its RouteCategory.
  RouteCategory dispatch(const story::OutputEvent& event);
  const RouterStats& stats() const { return stats_; }
  void reset_stats() { stats_ = RouterStats{}; }

 private:
  DialogueService* dialogue_ = nullptr;
  AudioService* audio_ = nullptr;
  PresentationService* presentation_ = nullptr;
  GameplayService* gameplay_ = nullptr;
  SaveService* save_ = nullptr;

  std::vector<std::unique_ptr<DialogueService>> owned_dialogue_;
  std::vector<std::unique_ptr<AudioService>> owned_audio_;
  std::vector<std::unique_ptr<PresentationService>> owned_presentation_;
  std::vector<std::unique_ptr<GameplayService>> owned_gameplay_;
  std::vector<std::unique_ptr<SaveService>> owned_save_;

  RuntimeDialogueService* runtime_dialogue_ = nullptr;
  RuntimeAudioService* runtime_audio_ = nullptr;
  RuntimePresentationService* runtime_presentation_ = nullptr;
  // Non-null only while the save_ bound above is the router-owned
  // RuntimeSaveService created by bind_runtime_services().
  RuntimeSaveService* runtime_save_ = nullptr;
  RouterStats stats_;
};

}  // namespace dg::event_runtime
