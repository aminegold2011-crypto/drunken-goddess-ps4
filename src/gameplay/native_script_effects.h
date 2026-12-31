// Drunken Goddess Reflux PS4 port - recovered Q8 native event-script effects.
//
// Pure, dependency-free host/PS4 model of the six native ChobiCommand targets
// recovered in p05 Q8:
//   * BCS_ChobiCommand_StartMainGame   -> CmdStartMainGame 0x144d74a90
//                                          -> StartMainGame 0x144df81f0
//   * BCS_ChobiCommand_RestartMainGame -> CmdRestartMainGame 0x144d735c0
//                                          -> RestartMainGame 0x144df5ed0
//   * BCS_ChobiCommand_StartSearchMode -> wrapper 0x144d74b00 ->
//                                          SearchMode::Start 0x144e200f0
//   * BCS_ChobiCommand_AchieveEnding   -> AchieveEnding 0x144e051a0
//   * BCS_ChobiCommand_ShowEnding      -> ShowEnding 0x144d86610
//   * BCS_ChobiCommand_HideEnding      -> HideEnding 0x144d7f010
//
// Evidence:
//   * analysis/gameplay/bar_state_machine_recovered.json
//       questions.Q8/Q1/Q2/Q4 and native_functions entries for the functions
//       above, plus blocker B-HELPER-SYMBOLS.
//   * analysis/rev/p15_agent52_startsearchmode_q3.json (p15 agent-52):
//       B-UFS-STARTSEARCHMODE-COMMAND resolved from shipping exe: wrapper
//       0x144d74b00 reads cmd+0x98 Win -> arg1 (edx) and cmd+0x99 EventScene
//       -> arg2 (r8d); ctor 0x144d74ad0 defaults are Win=true, EventScene=false.
//   * analysis/gameplay/event_scripts_decoded.json (decoded properties and
//       execution order for all 126 assets / 6547 exports).
//   * src/gameplay/native_script_effects_data.inc generated from that JSON by
//       tools/gameplay/gen_native_script_effects.py (drift-checked).
//
// StartSearchMode command mapping: execute_command()/execute_script() derive
// Start(arg1, arg2) from the decoded command properties with the recovered
// defaults (Win=true, EventScene=false).  The explicit
// execute_command_with_search_args()/execute_script_with_search_args() overloads
// remain available for callers that override the decoded values.  Before
// agent-52 decoded wrapper 0x144d74b00 this path reported the provisional
// UnresolvedSearchModeMapping outcome; that outcome is no longer produced.
//
// Remaining summarized scope:
//   * B-HELPER-SYMBOLS: internal UI effects of ShowEnding/HideEnding
//     (stringtable helpers, 0x144484390, ending widget symbol) are only
//     summarized; the model emits the recovered high-level requests and keeps
//     the decoded command fields in the table.
//
// Model scope (what is intentionally summarized rather than field-by-field):
//   * MainGame StartGamePhase override 0x144df8240 resets/initializes many
//     gameplay fields; the model emits StartGamePhaseMainGameOverride and
//     models only its [0x58]/[0x5d0]/[0x110] go/no-go guards.
//   * Base StartGamePhase 0x144dd6b90's peer EndGamePhase loop and
//     OnStartGamePhase delegate broadcast are represented by StartGamePhaseBase.
//   * AchieveEnding's prog+0x158 entry iteration is summarized by
//     config.ending_progress_applicable; the recovered delegate/flag/dedup/
//     record order is preserved.
//   * ShowEnding/HideEnding UI widget construction and singleton lazy-init are
//     recorded as ordered effect events plus decoded presentation data, not
//     recreated widgets (B-HELPER-SYMBOLS).
//
// No existing owner file is modified by this helper slice.
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

namespace dg::gameplay::script_effects {

enum class NativeScriptKind : std::uint8_t {
    StartMainGame,
    RestartMainGame,
    StartSearchMode,
    AchieveEnding,
    ShowEnding,
    HideEnding,
};

const char* native_script_kind_name(NativeScriptKind kind);

// One decoded export of a Q8 native command class.  Field order is the
// initializer order used by native_script_effects_data.inc.
struct ScriptEffectCommand {
    NativeScriptKind kind;
    const char* script_id;        // "CS_Battle_Draw"
    const char* script_rel_path;  // "Battle/CS_Battle_Draw"
    const char* asset_path;       // "/Game/Bacchus/EventScript/Battle/CS_Battle_Draw"
    int export_index;
    int exec_order;  // index in execution_order_export_indices; -1 if outside chain
    const char* command_name;
    const char* class_name;
    bool has_win;          // StartSearchMode: explicit Win property present
    bool win;              // StartSearchMode: decoded Win value
    bool has_event_scene;  // StartMainGame/StartSearchMode: explicit EventScene present
    bool event_scene;      // decoded EventScene value
    int ending_id;         // AchieveEnding: EndingID (0 if absent)
    const char* image_path;     // ShowEnding: Image instanced Path
    const char* heading_table;  // ShowEnding: Heading StringTable id
    const char* heading_key;    // ShowEnding: Heading key
    const char* voice_key;      // ShowEnding: Voice key
    const char* name_key;       // ShowEnding: Name key
    double fade_seconds;        // ShowEnding/HideEnding: FadeSeconds (0.0 if absent)
    double keep_back_seconds;   // HideEnding: KeepBackSeconds (0.0 if absent)
    const char* layout;         // ShowEnding: optional Layout enum string
    bool has_zoom;              // ShowEnding: optional Zoom/FocusX/FocusY present
    double zoom;
    double focus_x;
    double focus_y;
};

struct NativeEffectScript {
    const char* script_id;
    const char* script_rel_path;
    const char* asset_path;
    int first_command;  // index into kNativeEffectCommands
    int command_count;
};

// Generated data table (native_script_effects_data.inc).
#include "gameplay/native_script_effects_data.inc"

inline constexpr const std::array<NativeEffectScript, 24>& native_effect_scripts() {
    return kNativeEffectScripts;
}
inline constexpr const std::array<ScriptEffectCommand, 58>& native_effect_commands() {
    return kNativeEffectCommands;
}

const NativeEffectScript* find_effect_script(std::string_view script_id);
const ScriptEffectCommand* find_command(std::string_view script_id, int export_index);
// Commands of one script ordered by export_index (all) or exec_order (only
// commands that are in the decoded execution-order chain).
std::vector<const ScriptEffectCommand*> commands_for_script(
    std::string_view script_id, bool in_execution_order_only = false);

// Image-base-relative VAs and evidence constants from p05 Q8 (shipping
// Windows UE 5.8 executable).
namespace native {

inline constexpr std::uint64_t kCmdStartMainGameVa = 0x144d74a90ull;
inline constexpr std::uint64_t kStartMainGameVa = 0x144df81f0ull;
inline constexpr std::uint64_t kMainGameStartGamePhaseOverrideVa = 0x144df8240ull;
inline constexpr std::uint64_t kBaseStartGamePhaseVa = 0x144dd6b90ull;
inline constexpr std::uint64_t kEventSceneHookRegisterVa = 0x144df2400ull;
inline constexpr std::uint64_t kEventSceneWorldSetupVa = 0x144df8000ull;
inline constexpr std::uint64_t kCmdRestartMainGameVa = 0x144d735c0ull;
inline constexpr std::uint64_t kRestartMainGameVa = 0x144df5ed0ull;
inline constexpr std::uint64_t kSlotResetHelperVa = 0x144dab010ull;
inline constexpr std::uint64_t kCmdStartSearchModeVa = 0x144d74b00ull;
inline constexpr std::uint64_t kCmdStartSearchModeCtorVa = 0x144d74ad0ull;
inline constexpr std::uint64_t kSearchModeStartVa = 0x144e200f0ull;
inline constexpr std::uint64_t kSearchModeSystemResolverVa = 0x144e1a2a0ull;
inline constexpr int kStartSearchModeWinOffset = 0x98;
inline constexpr int kStartSearchModeEventSceneOffset = 0x99;
inline constexpr bool kStartSearchModeDefaultWin = true;
inline constexpr bool kStartSearchModeDefaultEventScene = false;
inline constexpr std::uint64_t kAchieveEndingVa = 0x144e051a0ull;
inline constexpr std::uint64_t kProgressGetterVa = 0x144e09c70ull;
inline constexpr std::uint64_t kProgressResolveA = 0x144d0b220ull;
inline constexpr std::uint64_t kProgressResolveB = 0x14287b1f0ull;
inline constexpr std::uint64_t kEndingRecordVa = 0x14211c740ull;
inline constexpr std::uint64_t kShowEndingVa = 0x144d86610ull;
inline constexpr std::uint64_t kShowEndingCleanupCallbackVa = 0x144d86940ull;
inline constexpr std::uint64_t kHideEndingVa = 0x144d7f010ull;
inline constexpr std::uint64_t kEndingWidgetLookupHelperVa = 0x144d61f60ull;
inline constexpr std::uint64_t kEndingWidgetClassCheckVa = 0x143dbe0a0ull;
inline constexpr std::uint64_t kSingletonResolverVa = 0x144cee190ull;
inline constexpr std::uint64_t kStringTableApplyHelperVa = 0x144b64f60ull;
inline constexpr std::uint64_t kShowEndingHelperUnnamedVa = 0x144484390ull;

inline constexpr const char* kEventSceneHookName = "OnCoinChangedForTrickCondition";
inline constexpr const char* kSearchDelegateName = "OnUpdateAlcohol";
inline constexpr const char* kEndingHeadingTable = "DA_LocalizeTextData_EndingCall";
inline constexpr int kEndingIdMin = 1;
inline constexpr int kEndingIdMax = 11;

// Object offsets referenced by the recovered pseudocode.
inline constexpr std::uint64_t kMainGameInGamePhase = 0x58;
inline constexpr std::uint64_t kMainGameStartFlag = 0x458;
inline constexpr std::uint64_t kMainGameRestartInProgress = 0x459;
inline constexpr std::uint64_t kMainGameSlotA = 0xb0;
inline constexpr std::uint64_t kMainGameSlotB = 0xb8;
inline constexpr std::uint64_t kSlotInner = 0x340;
inline constexpr std::uint64_t kSlotInnerFlag = 0x120;
inline constexpr std::uint64_t kSearchFlag1f0 = 0x1f0;
inline constexpr std::uint64_t kSearchFlag1f1 = 0x1f1;
inline constexpr std::uint64_t kSearchMirrorC8 = 0xc8;
inline constexpr std::uint64_t kSearchSystemMirror41c = 0x41c;
inline constexpr std::uint64_t kEndingProgressFlag = 0x41a;
inline constexpr std::uint64_t kEndingArrayOffset = 0x168;

}  // namespace native

struct NativeScriptEffectsConfig {
    bool in_game_phase = false;                 // subsystem [0x58]
    bool start_flag = false;                    // subsystem [0x458]
    bool slot_object_present[2] = {true, true}; // subsystem slots +0xb0, +0xb8
    // Slot object's inner +0x340 pointer; missing object/inner is skipped
    // (pseudocode: "inner = obj ? obj[0x340] : 0; if inner: ...").
    bool slot_inner_present[2] = {true, true};
    bool reentered_during_teardown = false;     // test [0x58]!=0 after EndGamePhase
    // MainGame StartGamePhase override 0x144df8240 refuses to start when
    // [0x5d0]!=0 or when the object from 0x141504aa0(this+0x5c8) has
    // [0x110]!=4; in that case base StartGamePhase is not called and [0x58]
    // stays 0.
    bool main_game_override_init_guard_blocks = false;
    bool search_active_flag = false;            // SearchModeSubsystem [0x1f1]
    bool search_reset_flag_initial = false;     // initial [0x1f0] state
    bool search_system_available = true;        // 0x144e1a2a0() non-null
    bool search_recheck_becomes_active = false; // simulate [0x1f1] turning 1 in init
    bool ending_progress_applicable = true;     // prog+0x158 iteration matches ending
    bool ending_record_available = true;        // record/save target 0x14211c740 call
};

enum class StartMainGameOutcome : std::uint8_t {
    RejectedInGamePhase,     // [0x58] != 0 -> return false
    MainGameOverridePath,    // dl == 0 -> MainGame StartGamePhase 0x144df8240 -> base
    MainGameOverrideRejected,// dl == 0 -> override init guard ([0x5d0]/[0x110]) fails
    EventScenePath,          // dl != 0 -> hook + setup + base StartGamePhase 0x144dd6b90
};

enum class RestartMainGameOutcome : std::uint8_t {
    RejectedNotInGame,       // [0x58] == 0 -> return false
    RejectedStartPending,    // [0x458] != 0 -> return false
    RejectedReentered,       // [0x58] != 0 after EndGamePhase/teardown -> [0x459]=0, false
    RestartStartPhaseRejected,// override 0x144df8240 init guard fails; [0x459]=0, [0x58] stays 0
    Restarted,               // EndGamePhase -> slot reset -> [0x458]=0 -> StartGamePhase
};

enum class SearchModeStartOutcome : std::uint8_t {
    RejectedAlreadyActive,  // [0x1f1] != 0 at entry
    RejectedArg2,           // r8b != 0 after [0x1f0]=0
    RejectedNoSystem,       // system resolver 0x144e1a2a0() returned null
    RejectedRecheck,        // [0x1f1] != 0 at recheck after mirroring arg2
    Started,                // delegates registered + runtime state initialized
};

enum class AchieveEndingOutcome : std::uint8_t {
    IgnoredZero,        // EndingID == 0 -> return
    RecordedNew,        // dedup array appended
    RecordedDuplicate,  // ending id already in dedup array
};

struct EndingPresentation {
    std::string image_path;
    std::string heading_table;
    std::string heading_key;
    std::string voice_key;
    std::string name_key;
    double fade_seconds = 0.0;
    std::string layout;
    bool has_zoom = false;
    double zoom = 0.0;
    double focus_x = 0.0;
    double focus_y = 0.0;
};

struct HideEndingSpec {
    double fade_seconds = 0.0;
    double keep_back_seconds = 0.0;
};

enum class EffectEventKind : std::uint8_t {
    StartMainGameEventSceneHookRegistered,
    StartMainGameEventSceneWorldSetup,
    StartGamePhaseMainGameOverride,
    StartGamePhaseBase,
    RestartMainGameEndGamePhase,
    RestartMainGameResetSlot,
    SearchModeDelegatesRegistered,
    SearchModeRuntimeInitialized,
    AchieveEndingProgressBoolBroadcast,
    AchieveEndingEndingIdBroadcast,
    AchieveEndingRecorded,
    ShowEndingReleasePendingRefs,
    ShowEndingLocalizedFieldsApplied,
    ShowEndingCleanupTimerScheduled,
    HideEndingReleasePendingRefs,
    HideEndingWidgetHidden,
};

const char* effect_event_kind_name(EffectEventKind kind);

struct EffectEvent {
    EffectEventKind kind = EffectEventKind::StartGamePhaseBase;
    NativeScriptKind command_kind = NativeScriptKind::StartMainGame;
    int int_value = 0;   // slot index, ending id, etc.
    bool flag = false;   // broadcast bool value / EventScene flag
    std::string text;    // hook/delegate name, message key, image path, etc.
};

struct NativeScriptEffectsState {
    bool in_game_phase = false;               // [0x58]
    bool start_flag = false;                  // [0x458]
    bool restart_in_progress = false;         // [0x459]
    bool event_scene_hook_registered = false; // [0x660] weak ref + hook bound
    int slot_reset_count = 0;
    bool slot_inner_flag[2] = {true, true};   // inner[0x120] zeroed by reset

    bool search_active_flag = false;          // [0x1f1] (not written by recovered body)
    bool search_reset_flag = false;           // [0x1f0] cleared to 0
    bool search_arg1_last = false;            // dl branch selector
    bool search_c8_mirror = false;            // this+0xc8 = arg2
    bool search_system_41c_mirror = false;    // sys+0x41c = arg2
    bool search_delegates_registered = false;
    bool search_runtime_initialized = false;

    std::vector<int> achieved_endings;        // dedup array [subsystem+0x168]
    bool ending_progress_flag = false;        // prog[0x41a] (fallback block)
    int ending_bool_broadcast_count = 0;
    int ending_id_broadcast_count = 0;
    int ending_record_count = 0;
    int last_broadcast_ending_id = 0;
    std::vector<EndingPresentation> shown_endings;
    std::vector<HideEndingSpec> hidden_endings;
    int ending_cleanup_timer_count = 0;
    int hide_ending_widget_count = 0;
};

enum class CommandOutcome : std::uint8_t {
    Applied,
    RejectedByNativeGuard,
};

struct CommandExecution {
    CommandOutcome outcome = CommandOutcome::Applied;
    NativeScriptKind kind = NativeScriptKind::StartMainGame;
};

// Stateful host-side model of the recovered Q8 native targets.  It executes
// script commands deterministically and records ordered EffectEvents; it does
// not call engine/UI code.
class NativeScriptEffects {
public:
    explicit NativeScriptEffects(NativeScriptEffectsConfig config = {});

    // 0x144df81f0 StartMainGame(sub, event_scene)
    StartMainGameOutcome start_main_game(bool event_scene);

    // 0x144df5ed0 RestartMainGame(sub)
    RestartMainGameOutcome restart_main_game();

    // 0x144e200f0 SearchMode::Start(arg1, arg2)
    SearchModeStartOutcome start_search_mode(bool arg1, bool arg2);

    // 0x144e051a0 AchieveEnding(this, ending_id)
    AchieveEndingOutcome achieve_ending(int ending_id);

    // 0x144d86610 ShowEnding(this, ending)
    void show_ending(const ScriptEffectCommand& command);

    // 0x144d7f010 HideEnding(this)
    void hide_ending(const ScriptEffectCommand& command);

    // Execute one decoded native command.  StartSearchMode maps cmd+0x98 Win
    // -> arg1 and cmd+0x99 EventScene -> arg2 with recovered defaults
    // Win=true, EventScene=false when a property was omitted.
    CommandExecution execute_command(const ScriptEffectCommand& command);
    // Explicit-args overload that overrides the decoded StartSearchMode
    // Win/EventScene mapping for diagnostic callers.
    CommandExecution execute_command_with_search_args(
        const ScriptEffectCommand& command, bool search_arg1, bool search_arg2);

    // Execute a script's native-effect commands in decoded execution order.
    // Commands with exec_order == -1 (nested/outside the chain) are skipped;
    // use execute_command() on an explicit export for those.
    std::vector<CommandExecution> execute_script(std::string_view script_id);
    std::vector<CommandExecution> execute_script_with_search_args(
        std::string_view script_id, bool search_arg1, bool search_arg2);

    const NativeScriptEffectsConfig& config() const { return config_; }
    const NativeScriptEffectsState& state() const { return state_; }
    const std::vector<EffectEvent>& events() const { return events_; }
    void clear_events() { events_.clear(); }

private:
    CommandExecution dispatch(const ScriptEffectCommand& command,
                              bool use_search_args, bool search_arg1,
                              bool search_arg2);
    void emit(EffectEventKind kind, NativeScriptKind command_kind,
              int int_value = 0, bool flag = false, std::string text = {});

    NativeScriptEffectsConfig config_;
    NativeScriptEffectsState state_;
    std::vector<EffectEvent> events_;
};

EndingPresentation ending_presentation_from_command(const ScriptEffectCommand& command);
HideEndingSpec hide_ending_spec_from_command(const ScriptEffectCommand& command);

}  // namespace dg::gameplay::script_effects
