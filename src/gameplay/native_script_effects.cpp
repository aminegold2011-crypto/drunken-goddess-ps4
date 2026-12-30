// Drunken Goddess Reflux PS4 port - recovered Q8 native event-script effects.
// See native_script_effects.h for evidence and the explicit p05 blockers.
#include "gameplay/native_script_effects.h"

#include <algorithm>
#include <utility>

namespace dg::gameplay::script_effects {

namespace {

std::string copy_cstr(const char* value) { return value != nullptr ? std::string(value) : std::string(); }

bool matches_script(const NativeEffectScript& script, std::string_view id) {
    return id == script.script_id || id == script.script_rel_path || id == script.asset_path;
}

}  // namespace

const char* native_script_kind_name(NativeScriptKind kind) {
    switch (kind) {
        case NativeScriptKind::StartMainGame:
            return "StartMainGame";
        case NativeScriptKind::RestartMainGame:
            return "RestartMainGame";
        case NativeScriptKind::StartSearchMode:
            return "StartSearchMode";
        case NativeScriptKind::AchieveEnding:
            return "AchieveEnding";
        case NativeScriptKind::ShowEnding:
            return "ShowEnding";
        case NativeScriptKind::HideEnding:
            return "HideEnding";
    }
    return "Unknown";
}

const char* effect_event_kind_name(EffectEventKind kind) {
    switch (kind) {
        case EffectEventKind::StartMainGameEventSceneHookRegistered:
            return "StartMainGameEventSceneHookRegistered";
        case EffectEventKind::StartMainGameEventSceneWorldSetup:
            return "StartMainGameEventSceneWorldSetup";
        case EffectEventKind::StartGamePhaseMainGameOverride:
            return "StartGamePhaseMainGameOverride";
        case EffectEventKind::StartGamePhaseBase:
            return "StartGamePhaseBase";
        case EffectEventKind::RestartMainGameEndGamePhase:
            return "RestartMainGameEndGamePhase";
        case EffectEventKind::RestartMainGameResetSlot:
            return "RestartMainGameResetSlot";
        case EffectEventKind::SearchModeDelegatesRegistered:
            return "SearchModeDelegatesRegistered";
        case EffectEventKind::SearchModeRuntimeInitialized:
            return "SearchModeRuntimeInitialized";
        case EffectEventKind::AchieveEndingProgressBoolBroadcast:
            return "AchieveEndingProgressBoolBroadcast";
        case EffectEventKind::AchieveEndingEndingIdBroadcast:
            return "AchieveEndingEndingIdBroadcast";
        case EffectEventKind::AchieveEndingRecorded:
            return "AchieveEndingRecorded";
        case EffectEventKind::ShowEndingReleasePendingRefs:
            return "ShowEndingReleasePendingRefs";
        case EffectEventKind::ShowEndingLocalizedFieldsApplied:
            return "ShowEndingLocalizedFieldsApplied";
        case EffectEventKind::ShowEndingCleanupTimerScheduled:
            return "ShowEndingCleanupTimerScheduled";
        case EffectEventKind::HideEndingReleasePendingRefs:
            return "HideEndingReleasePendingRefs";
        case EffectEventKind::HideEndingWidgetHidden:
            return "HideEndingWidgetHidden";
    }
    return "Unknown";
}

const NativeEffectScript* find_effect_script(std::string_view script_id) {
    for (const NativeEffectScript& script : kNativeEffectScripts) {
        if (matches_script(script, script_id)) {
            return &script;
        }
    }
    return nullptr;
}

const ScriptEffectCommand* find_command(std::string_view script_id, int export_index) {
    const NativeEffectScript* script = find_effect_script(script_id);
    if (script == nullptr) {
        return nullptr;
    }
    const int end = script->first_command + script->command_count;
    for (int i = script->first_command; i < end; ++i) {
        if (kNativeEffectCommands[static_cast<std::size_t>(i)].export_index == export_index) {
            return &kNativeEffectCommands[static_cast<std::size_t>(i)];
        }
    }
    return nullptr;
}

std::vector<const ScriptEffectCommand*> commands_for_script(
    std::string_view script_id, bool in_execution_order_only) {
    std::vector<const ScriptEffectCommand*> result;
    const NativeEffectScript* script = find_effect_script(script_id);
    if (script == nullptr) {
        return result;
    }
    const int end = script->first_command + script->command_count;
    for (int i = script->first_command; i < end; ++i) {
        const ScriptEffectCommand& command = kNativeEffectCommands[static_cast<std::size_t>(i)];
        if (in_execution_order_only && command.exec_order < 0) {
            continue;
        }
        result.push_back(&command);
    }
    if (in_execution_order_only) {
        std::sort(result.begin(), result.end(),
                  [](const ScriptEffectCommand* a, const ScriptEffectCommand* b) {
                      return a->exec_order < b->exec_order;
                  });
    } else {
        std::sort(result.begin(), result.end(),
                  [](const ScriptEffectCommand* a, const ScriptEffectCommand* b) {
                      return a->export_index < b->export_index;
                  });
    }
    return result;
}

EndingPresentation ending_presentation_from_command(const ScriptEffectCommand& command) {
    EndingPresentation presentation;
    presentation.image_path = copy_cstr(command.image_path);
    presentation.heading_table = copy_cstr(command.heading_table);
    presentation.heading_key = copy_cstr(command.heading_key);
    presentation.voice_key = copy_cstr(command.voice_key);
    presentation.name_key = copy_cstr(command.name_key);
    presentation.fade_seconds = command.fade_seconds;
    presentation.layout = copy_cstr(command.layout);
    presentation.has_zoom = command.has_zoom;
    presentation.zoom = command.zoom;
    presentation.focus_x = command.focus_x;
    presentation.focus_y = command.focus_y;
    return presentation;
}

HideEndingSpec hide_ending_spec_from_command(const ScriptEffectCommand& command) {
    HideEndingSpec spec;
    spec.fade_seconds = command.fade_seconds;
    spec.keep_back_seconds = command.keep_back_seconds;
    return spec;
}

NativeScriptEffects::NativeScriptEffects(NativeScriptEffectsConfig config) : config_(config) {
    state_.in_game_phase = config_.in_game_phase;
    state_.start_flag = config_.start_flag;
    state_.search_active_flag = config_.search_active_flag;
    state_.search_reset_flag = config_.search_reset_flag_initial;
}

void NativeScriptEffects::emit(EffectEventKind kind, NativeScriptKind command_kind,
                               int int_value, bool flag, std::string text) {
    EffectEvent event;
    event.kind = kind;
    event.command_kind = command_kind;
    event.int_value = int_value;
    event.flag = flag;
    event.text = std::move(text);
    events_.push_back(std::move(event));
}

StartMainGameOutcome NativeScriptEffects::start_main_game(bool event_scene) {
    // 0x144df81f0: if this[0x58] != 0 return false; this[0x458] = dl.
    if (state_.in_game_phase) {
        return StartMainGameOutcome::RejectedInGamePhase;
    }
    state_.start_flag = event_scene;
    if (!event_scene) {
        // dl == 0: tail-jump vtable[0x2f0] -> MainGame StartGamePhase override
        // 0x144df8240, which calls base 0x144dd6b90 (Q1).
        emit(EffectEventKind::StartGamePhaseMainGameOverride, NativeScriptKind::StartMainGame);
        if (config_.main_game_override_init_guard_blocks) {
            return StartMainGameOutcome::MainGameOverrideRejected;
        }
        emit(EffectEventKind::StartGamePhaseBase, NativeScriptKind::StartMainGame, 0,
             false, "OnStartGamePhase");
        state_.in_game_phase = true;  // base sets [0x58] = 1
        return StartMainGameOutcome::MainGameOverridePath;
    }
    // EventScene path: 0x144df2400 hook registration, 0x144df8000 world
    // setup, then base StartGamePhase 0x144dd6b90 (not the MainGame override).
    emit(EffectEventKind::StartMainGameEventSceneHookRegistered,
         NativeScriptKind::StartMainGame, 0, true, native::kEventSceneHookName);
    state_.event_scene_hook_registered = true;
    emit(EffectEventKind::StartMainGameEventSceneWorldSetup,
         NativeScriptKind::StartMainGame);
    emit(EffectEventKind::StartGamePhaseBase, NativeScriptKind::StartMainGame, 0,
         false, "OnStartGamePhase");
    state_.in_game_phase = true;
    return StartMainGameOutcome::EventScenePath;
}

RestartMainGameOutcome NativeScriptEffects::restart_main_game() {
    // 0x144df5ed0: guards [0x58] and [0x458].
    if (!state_.in_game_phase) {
        return RestartMainGameOutcome::RejectedNotInGame;
    }
    if (state_.start_flag) {
        return RestartMainGameOutcome::RejectedStartPending;
    }
    state_.restart_in_progress = true;  // [0x459] = 1
    emit(EffectEventKind::RestartMainGameEndGamePhase, NativeScriptKind::RestartMainGame);
    state_.in_game_phase = false;  // EndGamePhase vtable+0x2f8 teardown
    if (config_.reentered_during_teardown) {
        state_.in_game_phase = true;  // simulated re-entry during teardown
    }
    // Both controller/actor slots {+0xb0, +0xb8}: inner+0x340 -> inner[0x120]=0,
    // then 0x144dab010(inner, 0, 0).
    for (int i = 0; i < 2; ++i) {
        if (!config_.slot_object_present[i] || !config_.slot_inner_present[i]) {
            continue;
        }
        state_.slot_inner_flag[i] = false;
        ++state_.slot_reset_count;
        emit(EffectEventKind::RestartMainGameResetSlot, NativeScriptKind::RestartMainGame,
             i, false, "0x144dab010");
    }
    if (state_.in_game_phase) {
        state_.restart_in_progress = false;  // [0x459] = 0; return false
        return RestartMainGameOutcome::RejectedReentered;
    }
    state_.start_flag = false;  // [0x458] = 0
    // vtable[0x2f0] StartGamePhase (MainGame override 0x144df8240 -> base).
    emit(EffectEventKind::StartGamePhaseMainGameOverride, NativeScriptKind::RestartMainGame);
    if (config_.main_game_override_init_guard_blocks) {
        state_.restart_in_progress = false;  // [0x459] = 0
        return RestartMainGameOutcome::RestartStartPhaseRejected;
    }
    emit(EffectEventKind::StartGamePhaseBase, NativeScriptKind::RestartMainGame, 0,
         false, "OnStartGamePhase");
    state_.in_game_phase = true;
    state_.restart_in_progress = false;
    return RestartMainGameOutcome::Restarted;
}

SearchModeStartOutcome NativeScriptEffects::start_search_mode(bool arg1, bool arg2) {
    // 0x144e200f0 SearchMode::Start(rcx=this, dl=arg1, r8b=arg2).
    if (state_.search_active_flag) {  // [0x1f1] != 0 at entry
        return SearchModeStartOutcome::RejectedAlreadyActive;
    }
    state_.search_reset_flag = false;  // [0x1f0] = 0
    state_.search_arg1_last = arg1;
    if (arg2) {  // r8b != 0 -> return before resolving the system
        return SearchModeStartOutcome::RejectedArg2;
    }
    if (!config_.search_system_available) {  // 0x144e1a2a0() returned null
        return SearchModeStartOutcome::RejectedNoSystem;
    }
    state_.search_system_41c_mirror = arg2;  // sys[0x41c] = r8b
    state_.search_c8_mirror = arg2;          // this[0xc8] = r8b
    if (config_.search_recheck_becomes_active) {
        state_.search_active_flag = true;
    }
    if (state_.search_active_flag) {  // second [0x1f1] != 0 guard
        return SearchModeStartOutcome::RejectedRecheck;
    }
    // Delegate registration (0x141304350, "OnUpdateAlcohol" @0x14793ce00, ...)
    // and runtime state initialization; p05 pseudocode does not show a write
    // to [0x1f1] (guard state stays caller-controlled).
    emit(EffectEventKind::SearchModeDelegatesRegistered, NativeScriptKind::StartSearchMode,
         0, false, native::kSearchDelegateName);
    state_.search_delegates_registered = true;
    emit(EffectEventKind::SearchModeRuntimeInitialized, NativeScriptKind::StartSearchMode);
    state_.search_runtime_initialized = true;
    return SearchModeStartOutcome::Started;
}

AchieveEndingOutcome NativeScriptEffects::achieve_ending(int ending_id) {
    // 0x144e051a0 AchieveEnding(this, EndingID).
    if (ending_id == 0) {
        return AchieveEndingOutcome::IgnoredZero;
    }
    // p05 pseudocode step 1: prog = 0x144e09c70(this); iterate prog+0x158;
    // if applicable mark prog[0x41a]=1 and broadcast prog+0xb0(true) and
    // prog+0xd0(EndingID).
    if (config_.ending_progress_applicable) {
        state_.ending_progress_flag = true;
        ++state_.ending_bool_broadcast_count;
        emit(EffectEventKind::AchieveEndingProgressBoolBroadcast,
             NativeScriptKind::AchieveEnding, ending_id, true);
        ++state_.ending_id_broadcast_count;
        state_.last_broadcast_ending_id = ending_id;
        emit(EffectEventKind::AchieveEndingEndingIdBroadcast,
             NativeScriptKind::AchieveEnding, ending_id);
    }
    // p05 pseudocode step 2: dedup-append EndingID to the uint array at
    // subsystem+0x168.  The append itself is bookkeeping, not an event.
    const bool already = std::find(state_.achieved_endings.begin(),
                                   state_.achieved_endings.end(),
                                   ending_id) != state_.achieved_endings.end();
    if (!already) {
        state_.achieved_endings.push_back(ending_id);
    }
    // p05 pseudocode step 3: if byte prog[0x41a] == 0, set 1 and broadcast
    // prog+0xb0 (fallback when the progress entry did not already mark it).
    if (!state_.ending_progress_flag) {
        state_.ending_progress_flag = true;
        ++state_.ending_bool_broadcast_count;
        emit(EffectEventKind::AchieveEndingProgressBoolBroadcast,
             NativeScriptKind::AchieveEnding, ending_id, true);
    }
    // p05 pseudocode step 4: 0x14211c740(this+0xe0, EndingID).
    if (config_.ending_record_available) {
        ++state_.ending_record_count;
        emit(EffectEventKind::AchieveEndingRecorded, NativeScriptKind::AchieveEnding,
             ending_id);
    }
    return already ? AchieveEndingOutcome::RecordedDuplicate
                   : AchieveEndingOutcome::RecordedNew;
}

void NativeScriptEffects::show_ending(const ScriptEffectCommand& command) {
    // 0x144d86610 ShowEnding: release pending refs [0xf0]/[0xf8], resolve
    // world/controller (0x142f1e400 + 0x144484390), resolve singleton
    // 0x144cee190 + lazy init, apply localized heading/name/voice fields,
    // track globals, schedule cleanup callback 0x144d86940.
    emit(EffectEventKind::ShowEndingReleasePendingRefs, NativeScriptKind::ShowEnding);
    emit(EffectEventKind::ShowEndingLocalizedFieldsApplied, NativeScriptKind::ShowEnding,
         0, false, copy_cstr(command.heading_key));
    emit(EffectEventKind::ShowEndingCleanupTimerScheduled, NativeScriptKind::ShowEnding,
         0, false, "0x144d86940");
    state_.shown_endings.push_back(ending_presentation_from_command(command));
    ++state_.ending_cleanup_timer_count;
}

void NativeScriptEffects::hide_ending(const ScriptEffectCommand& command) {
    // 0x144d7f010 HideEnding: release refs [0xa8]/[0xb0] and zero both, resolve
    // singleton + lazy init, look up ending widget via 0x144d61f60 with name
    // 0x147938fa0 + class check 0x143dbe0a0, hide/remove via virtual call.
    emit(EffectEventKind::HideEndingReleasePendingRefs, NativeScriptKind::HideEnding);
    emit(EffectEventKind::HideEndingWidgetHidden, NativeScriptKind::HideEnding);
    state_.hidden_endings.push_back(hide_ending_spec_from_command(command));
    ++state_.hide_ending_widget_count;
}

CommandExecution NativeScriptEffects::dispatch(const ScriptEffectCommand& command,
                                                bool use_search_args,
                                                bool search_arg1,
                                                bool search_arg2) {
    CommandExecution execution;
    execution.kind = command.kind;
    switch (command.kind) {
        case NativeScriptKind::StartMainGame: {
            const StartMainGameOutcome outcome = start_main_game(command.event_scene);
            execution.outcome =
                (outcome == StartMainGameOutcome::MainGameOverridePath ||
                 outcome == StartMainGameOutcome::EventScenePath)
                    ? CommandOutcome::Applied
                    : CommandOutcome::RejectedByNativeGuard;
            return execution;
        }
        case NativeScriptKind::RestartMainGame: {
            const RestartMainGameOutcome outcome = restart_main_game();
            execution.outcome = outcome == RestartMainGameOutcome::Restarted
                                    ? CommandOutcome::Applied
                                    : CommandOutcome::RejectedByNativeGuard;
            return execution;
        }
        case NativeScriptKind::StartSearchMode: {
            // Wrapper 0x144d74b00: cmd+0x98 Win -> arg1 (edx), cmd+0x99
            // EventScene -> arg2 (r8d); ctor 0x144d74ad0 defaults Win=true,
            // EventScene=false (agent-52 evidence).
            const bool arg1 =
                use_search_args ? search_arg1
                                : (command.has_win ? command.win
                                                   : native::kStartSearchModeDefaultWin);
            const bool arg2 =
                use_search_args
                    ? search_arg2
                    : (command.has_event_scene
                           ? command.event_scene
                           : native::kStartSearchModeDefaultEventScene);
            const SearchModeStartOutcome outcome = start_search_mode(arg1, arg2);
            execution.outcome = outcome == SearchModeStartOutcome::Started
                                    ? CommandOutcome::Applied
                                    : CommandOutcome::RejectedByNativeGuard;
            return execution;
        }
        case NativeScriptKind::AchieveEnding: {
            const AchieveEndingOutcome outcome = achieve_ending(command.ending_id);
            execution.outcome = outcome == AchieveEndingOutcome::IgnoredZero
                                    ? CommandOutcome::RejectedByNativeGuard
                                    : CommandOutcome::Applied;
            return execution;
        }
        case NativeScriptKind::ShowEnding:
            show_ending(command);
            execution.outcome = CommandOutcome::Applied;
            return execution;
        case NativeScriptKind::HideEnding:
            hide_ending(command);
            execution.outcome = CommandOutcome::Applied;
            return execution;
    }
    return execution;
}

CommandExecution NativeScriptEffects::execute_command(const ScriptEffectCommand& command) {
    return dispatch(command, false, false, false);
}

CommandExecution NativeScriptEffects::execute_command_with_search_args(
    const ScriptEffectCommand& command, bool search_arg1, bool search_arg2) {
    return dispatch(command, true, search_arg1, search_arg2);
}

std::vector<CommandExecution> NativeScriptEffects::execute_script(
    std::string_view script_id) {
    std::vector<CommandExecution> results;
    for (const ScriptEffectCommand* command : commands_for_script(script_id, true)) {
        results.push_back(dispatch(*command, false, false, false));
    }
    return results;
}

std::vector<CommandExecution> NativeScriptEffects::execute_script_with_search_args(
    std::string_view script_id, bool search_arg1, bool search_arg2) {
    std::vector<CommandExecution> results;
    for (const ScriptEffectCommand* command : commands_for_script(script_id, true)) {
        results.push_back(dispatch(*command, true, search_arg1, search_arg2));
    }
    return results;
}

}  // namespace dg::gameplay::script_effects
