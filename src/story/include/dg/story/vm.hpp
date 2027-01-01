// Deterministic clean-room EventScript VM core (task r02).
//
// The VM executes decoded CBS_ScriptAsset command trees from
// analysis/gameplay/event_scripts_decoded.json (or synthetically built
// scripts using the same class/property layouts). It never reads original
// game files directly; gameplay side effects are emitted as structured
// OutputEvent records for a host renderer/audio/UI layer to consume.
#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <map>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "dg/story/script.hpp"

namespace dg {
namespace story {

struct CommandHandlerSpec;

namespace recovered {
struct BpExecutionContext;
struct BpExecutionResult;
}  // namespace recovered

struct OutputEvent {
  uint64_t sequence = 0;
  std::string kind;
  std::string script_path;
  std::string command_class;
  std::string command_name;
  int export_index = -1;
  Json payload = Json::object();
};

enum class VmStatus {
  Idle,
  Running,
  WaitingTimer,
  WaitingAdvance,
  WaitingChoice,
  WaitingExternal,
  Finished,
  Fault,
};

const char* status_name(VmStatus status);

// Runtime predicate inputs. The VM resets `result_index` to 0 on start() and
// writes the one-based selected option index after WaitChoice.
struct ConditionContext {
  std::map<std::string, bool, std::less<>> bools;
  std::map<std::string, int64_t, std::less<>> ints;
  std::map<std::string, std::string, std::less<>> strings;
  int64_t result_index = 0;
  std::string result_tag = "None";

  // Optional host override for any Chobi condition predicate. It receives
  // the full decoded class name and property map and returns the raw
  // predicate truth value; the VM applies the common bNegate flag afterwards.
  // Returning nullopt falls back to false (recovered BCS handlers always
  // return a concrete bool; unhandled classes are false).
  std::function<std::optional<bool>(const std::string& class_name,
                                    const Json& properties)>
      evaluator;
  // Optional 15-bit-random source for CBS_Condition_Random. ScriptVm installs
  // a deterministic callback backed by its seeded RNG on start(); standalone
  // callers may leave it empty (rand15 == 0).
  std::function<uint32_t()> random15;

  void set_bool(std::string key, bool value) {
    bools[std::move(key)] = value;
  }
  void set_int(std::string key, int64_t value) {
    ints[std::move(key)] = value;
  }
  void set_string(std::string key, std::string value) {
    strings[std::move(key)] = value;
  }
};

// Evaluates a decoded condition export with p09-recovered semantics:
//   CBS_Condition_Bool/ArgBool/ArgInt/ResultIndex/ResultTag/ArgTag/Random
//     -> exact native core predicates (missing Arg* keys use false / 0 and
//        report a diagnostic through `error`; absent ArgTag returns
//        !(expected == "None"); Random uses the float32 0x38000100 scale)
//   BCS_ChobiCondition_DemoBuild -> always false (native handler tail-jumps
//     to the 3-byte `xor al,al; ret` leaf 0x144480680)
//   other BCS_ChobiCondition_* -> context.evaluator (unhandled => false)
//   common bNegate -> XOR applied after the raw predicate
// Supported comparison ops: ECBS_CompareOp::{Equal,NotEqual,Less,LessOrEqual,
// Greater,GreaterOrEqual}, with Equal as the absent-property default.
// Confirmed defaults:
//   CBS_Condition_ArgInt.Value    defaults to 0
//   CBS_Condition_ResultIndex.Value defaults to 1 (one-based WaitChoice index)
bool evaluate_condition(const Export& condition, const ConditionContext& context,
                        std::string* error = nullptr);

struct VmConfig {
  uint64_t random_seed = 12345;
  // Safety guard against unfaulted infinite Jump/RunScript loops. Reset for
  // every step() call (so a legitimate long-running loop across waits works).
  uint64_t max_commands_per_step = 100000;
  std::size_t max_call_depth = 64;
  bool stop_on_missing_script = false;
  // Task p70: when true, any command that falls through to the generic
  // handler (the 4 unmapped BP_ChobiCommand_*_C classes or any class absent
  // from the generated handler table) faults after emitting its explicit
  // `command` trace event instead of silently continuing. Default false keeps
  // the r02/r14 smoke traces unchanged; the trace harness surfaces unknown
  // command counts/classes and supports --strict-unknown for audits.
  bool strict_unknown_commands = false;
  // fix12 helper agent-55: recovered Blueprint host context for the four
  // BP_ChobiCommand_*_C controller classes (AddCoinBattleWin_C, HideCoinUI_C,
  // HideSelectGlassGuide_C, ShowSelectGlassGuide_C; Kismet programs in
  // recovered_core_handlers.cpp). Defaults model the isolated runtime with
  // no WB_MainGame_C widgets, a valid SelectGlassGuide object, available
  // subsystems and a zero victory-coin reward. Callers that know the live
  // host context (for example the main-game result scripts, where the
  // WB_MainGame_C HUD widget exists and CalcVictoryCoinReward has a real
  // value) supply it here instead of the zero-widget default.
  int bp_main_game_widget_count = 0;
  bool bp_select_glass_guide_valid = true;
  bool bp_world_subsystem_available = true;
  bool bp_game_instance_subsystem_available = true;
  int64_t bp_victory_coin_reward = 0;
};

class ScriptVm {
 public:
  using EventSink = std::function<void(const OutputEvent&)>;

  explicit ScriptVm(const ScriptLibrary& library, VmConfig config = {});

  void set_event_sink(EventSink sink);
  ConditionContext& conditions() { return conditions_; }
  const ConditionContext& conditions() const { return conditions_; }
  void set_condition_context(ConditionContext context) {
    conditions_ = std::move(context);
  }

  // Resets execution state, events, diagnostics and RNG (to config seed) and
  // pushes the root script frame. Condition bool/int/string inputs persist.
  bool start(std::string_view script_path_or_alias);
  // Advances the timer by dt_seconds and runs commands until the VM blocks
  // on a wait, finishes or faults.
  VmStatus step(double dt_seconds = 0.0);
  // Convenience: start() then step(dt_seconds).
  VmStatus run(std::string_view script_path_or_alias, double dt_seconds = 0.0);

  // Resume inputs; each runs synchronously until the next block/finish.
  VmStatus advance();                          // WaitingAdvance (dialogue/WaitNext/WaitConfirm)
  VmStatus choose(int one_based_index);        // WaitingChoice (1..choice_count)
  VmStatus deliver_event(std::string_view tag);  // WaitingExternal with matching/empty tag
  VmStatus resume_external();                  // Complete any WaitingExternal wait

  VmStatus status() const { return status_; }
  bool finished() const { return status_ == VmStatus::Finished; }
  bool faulted() const { return status_ == VmStatus::Fault; }
  double timer_remaining() const { return timer_remaining_; }
  int choice_count() const { return choice_count_; }
  const std::string& waiting_tag() const { return waiting_tag_; }
  const std::string& wait_reason() const { return wait_reason_; }
  int64_t last_result_index() const { return conditions_.result_index; }
  uint64_t executed_command_count() const { return executed_commands_; }
  // Number of generic/unmapped command executions in the current run (the
  // emitted `command` events with schema_mapped=false).
  uint64_t unknown_command_count() const { return unknown_commands_; }
  const std::vector<OutputEvent>& events() const { return events_; }
  const std::vector<std::string>& diagnostics() const { return diagnostics_; }
  const std::string& last_error() const { return last_error_; }
  const Script* current_script() const;
  const Export* current_export() const;

 private:
  struct Frame {
    const Script* script = nullptr;
    std::vector<int> commands;
    std::size_t pc = 0;
    bool top_level = false;
  };

  enum class Flow { Continue, Stop };

  Flow dispatch(const Export& export_value);
  Flow handle_if(const Export& export_value);
  Flow handle_case(const Export& export_value);
  Flow handle_switch(const Export& export_value);
  Flow handle_random(const Export& export_value);
  Flow handle_weight(const Export& export_value);
  Flow handle_run_script(const Export& export_value);
  Flow handle_jump(const Export& export_value);
  Flow handle_log(const Export& export_value);
  Flow handle_call_function(const Export& export_value);
  Flow handle_dialogue(const Export& export_value);
  Flow handle_wait_choice(const Export& export_value);
  Flow handle_wait_event(const Export& export_value);
  Flow handle_wait_next(const Export& export_value);
  Flow handle_wait_confirm(const Export& export_value);
  Flow handle_wait_seconds(const Export& export_value, const char* kind);
  Flow handle_play_se(const Export& export_value);
  Flow handle_stop_se(const Export& export_value);
  Flow handle_play_bgm(const Export& export_value);
  Flow handle_stop_bgm(const Export& export_value);
  Flow handle_set_bgm_volume(const Export& export_value);
  Flow handle_play_fam_anim(const Export& export_value);
  Flow handle_fade(const Export& export_value, bool is_in);
  Flow handle_start_main_game(const Export& export_value);
  Flow handle_start_search_mode(const Export& export_value);
  Flow handle_external(const Export& export_value, const char* kind);
  Flow handle_typed_command(const Export& export_value,
                            const CommandHandlerSpec& handler);
  Flow handle_bp_command(const Export& export_value);
  void emit_bp_event(const Export& export_value,
                     const recovered::BpExecutionResult& result,
                     const recovered::BpExecutionContext& context,
                     bool latent_stage);
  Flow apply_wait_if_requested(const Export& export_value);
  Flow handle_generic(const Export& export_value,
                      const CommandHandlerSpec* spec = nullptr);

  bool evaluate_condition_refs(const std::vector<int>& refs, bool& result);
  void push_commands_frame(const Script* script, std::vector<int> commands,
                           bool top_level);
  Flow enter_timer_wait(double seconds);
  void emit_event(std::string kind, const std::string& script_path,
                  const Export* export_value, Json payload);
  void emit_command_event(std::string kind, const Export& export_value,
                          Json payload);
  void add_diagnostic(std::string message);
  void fault(std::string message);
  uint64_t next_random();
  double uniform01();
  const Script* current_frame_script() const;

  const ScriptLibrary* library_ = nullptr;
  VmConfig config_;
  ConditionContext conditions_;
  EventSink sink_;

  std::vector<OutputEvent> events_;
  std::vector<std::string> diagnostics_;
  std::string last_error_;
  VmStatus status_ = VmStatus::Idle;

  std::vector<Frame> frames_;
  const Export* current_export_ = nullptr;
  double timer_remaining_ = 0.0;
  int choice_count_ = 0;
  std::string waiting_tag_;
  std::string wait_reason_;
  uint64_t rng_state_ = 0;
  uint64_t next_event_sequence_ = 1;
  uint64_t executed_commands_ = 0;
  uint64_t unknown_commands_ = 0;
  // Deferred timer callback used by latent Blueprint ubergraph continuations
  // (BP_ChobiCommand_AddCoinBattleWin_C Delay 0.5 s -> latent resume at pc 26).
  std::function<void()> pending_timer_event_;
};

}  // namespace story
}  // namespace dg
