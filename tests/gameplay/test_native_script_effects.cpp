// Host unit tests for the p05 Q8 native event-script effects
// (native_script_effects.{h,cpp} + generated native_script_effects_data.inc).
//
// Expectations come from analysis/gameplay/bar_state_machine_recovered.json
// Q8/Q1/Q2/Q4 + native pseudocode and analysis/gameplay/event_scripts_decoded.json
// (126 assets, 6547 exports).  No engine code runs.
#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/native_script_effects.h"
#include "gameplay_test_runner.h"
#include "test_harness.h"

using namespace dg::gameplay::script_effects;

namespace {

int count_events(const NativeScriptEffects& fx, EffectEventKind kind) {
    int count = 0;
    for (const EffectEvent& event : fx.events()) {
        if (event.kind == kind) {
            ++count;
        }
    }
    return count;
}

const EffectEvent* find_event(const NativeScriptEffects& fx, EffectEventKind kind) {
    for (const EffectEvent& event : fx.events()) {
        if (event.kind == kind) {
            return &event;
        }
    }
    return nullptr;
}

std::vector<EffectEventKind> event_kinds(const NativeScriptEffects& fx) {
    std::vector<EffectEventKind> kinds;
    for (const EffectEvent& event : fx.events()) {
        kinds.push_back(event.kind);
    }
    return kinds;
}

void expect_event_sequence(const NativeScriptEffects& fx,
                           const std::vector<EffectEventKind>& expected) {
    const std::vector<EffectEventKind> actual = event_kinds(fx);
    DG_CHECK_EQ(actual.size(), expected.size());
    const std::size_t n = actual.size() < expected.size() ? actual.size() : expected.size();
    for (std::size_t i = 0; i < n; ++i) {
        DG_CHECK_EQ(static_cast<int>(actual[i]), static_cast<int>(expected[i]));
    }
}

const ScriptEffectCommand* require_command(std::string_view script_id, int export_index) {
    const ScriptEffectCommand* command = find_command(script_id, export_index);
    DG_CHECK(command != nullptr);
    return command;
}

}  // namespace

DG_TEST(q8_table_matches_decoded_script_counts_and_key_commands) {
    DG_CHECK_EQ(native_effect_scripts().size(), static_cast<std::size_t>(24));
    DG_CHECK_EQ(native_effect_commands().size(), static_cast<std::size_t>(58));

    int counts[6] = {0, 0, 0, 0, 0, 0};
    int in_order = 0;
    int outside = 0;
    for (const ScriptEffectCommand& command : native_effect_commands()) {
        DG_CHECK(command.kind >= NativeScriptKind::StartMainGame &&
                 command.kind <= NativeScriptKind::HideEnding);
        counts[static_cast<int>(command.kind)]++;
        if (command.exec_order >= 0) {
            ++in_order;
        } else {
            ++outside;
        }
        DG_CHECK(command.script_id != nullptr);
        DG_CHECK(command.script_rel_path != nullptr);
        DG_CHECK(command.asset_path != nullptr);
        DG_CHECK_EQ(std::string(command.asset_path),
                    std::string("/Game/Bacchus/EventScript/") + command.script_rel_path);
    }
    DG_CHECK_EQ(counts[static_cast<int>(NativeScriptKind::StartMainGame)], 18);
    DG_CHECK_EQ(counts[static_cast<int>(NativeScriptKind::RestartMainGame)], 1);
    DG_CHECK_EQ(counts[static_cast<int>(NativeScriptKind::StartSearchMode)], 6);
    DG_CHECK_EQ(counts[static_cast<int>(NativeScriptKind::AchieveEnding)], 11);
    DG_CHECK_EQ(counts[static_cast<int>(NativeScriptKind::ShowEnding)], 11);
    DG_CHECK_EQ(counts[static_cast<int>(NativeScriptKind::HideEnding)], 11);
    DG_CHECK_EQ(in_order, 41);
    DG_CHECK_EQ(outside, 17);

    DG_CHECK_EQ(std::string(native_script_kind_name(NativeScriptKind::StartMainGame)),
                std::string("StartMainGame"));
    DG_CHECK_EQ(std::string(native_script_kind_name(NativeScriptKind::StartSearchMode)),
                std::string("StartSearchMode"));
    DG_CHECK_EQ(std::string(effect_event_kind_name(EffectEventKind::AchieveEndingRecorded)),
                std::string("AchieveEndingRecorded"));
    DG_CHECK_EQ(std::string(effect_event_kind_name(EffectEventKind::HideEndingWidgetHidden)),
                std::string("HideEndingWidgetHidden"));
}

DG_TEST(q8_table_lookup_and_evidence_constants_match_p05) {
    DG_CHECK(find_effect_script("CS_Battle_Draw") != nullptr);
    DG_CHECK(find_effect_script("Battle/CS_Battle_Draw") != nullptr);
    DG_CHECK(find_effect_script("/Game/Bacchus/EventScript/Battle/CS_Battle_Draw") != nullptr);
    DG_CHECK(find_effect_script("CS_Not_A_Script") == nullptr);
    const NativeEffectScript* draw = find_effect_script("CS_Battle_Draw");
    if (draw != nullptr) {
        DG_CHECK_EQ(draw->first_command, 0);
        DG_CHECK_EQ(draw->command_count, 1);
    }

    const ScriptEffectCommand* restart = require_command("CS_Battle_Draw", 18);
    if (restart != nullptr) {
        DG_CHECK(restart->kind == NativeScriptKind::RestartMainGame);
        DG_CHECK(restart->exec_order >= 0);
        DG_CHECK_EQ(std::string(restart->command_name),
                    std::string("BCS_ChobiCommand_RestartMainGame_1"));
        DG_CHECK_EQ(std::string(restart->class_name),
                    std::string("BCS_ChobiCommand_RestartMainGame"));
    }
    DG_CHECK(find_command("CS_Battle_Draw", 17) == nullptr);
    DG_CHECK(find_command("CS_Not_A_Script", 0) == nullptr);

    DG_CHECK_EQ(native::kCmdStartMainGameVa, 0x144d74a90ull);
    DG_CHECK_EQ(native::kStartMainGameVa, 0x144df81f0ull);
    DG_CHECK_EQ(native::kMainGameStartGamePhaseOverrideVa, 0x144df8240ull);
    DG_CHECK_EQ(native::kBaseStartGamePhaseVa, 0x144dd6b90ull);
    DG_CHECK_EQ(native::kEventSceneHookRegisterVa, 0x144df2400ull);
    DG_CHECK_EQ(native::kEventSceneWorldSetupVa, 0x144df8000ull);
    DG_CHECK_EQ(native::kCmdRestartMainGameVa, 0x144d735c0ull);
    DG_CHECK_EQ(native::kRestartMainGameVa, 0x144df5ed0ull);
    DG_CHECK_EQ(native::kSlotResetHelperVa, 0x144dab010ull);
    DG_CHECK_EQ(native::kSearchModeStartVa, 0x144e200f0ull);
    DG_CHECK_EQ(native::kSearchModeSystemResolverVa, 0x144e1a2a0ull);
    DG_CHECK_EQ(native::kAchieveEndingVa, 0x144e051a0ull);
    DG_CHECK_EQ(native::kProgressGetterVa, 0x144e09c70ull);
    DG_CHECK_EQ(native::kEndingRecordVa, 0x14211c740ull);
    DG_CHECK_EQ(native::kShowEndingVa, 0x144d86610ull);
    DG_CHECK_EQ(native::kShowEndingCleanupCallbackVa, 0x144d86940ull);
    DG_CHECK_EQ(native::kHideEndingVa, 0x144d7f010ull);
    DG_CHECK_EQ(native::kEndingWidgetLookupHelperVa, 0x144d61f60ull);
    DG_CHECK_EQ(native::kEndingWidgetClassCheckVa, 0x143dbe0a0ull);
    DG_CHECK_EQ(native::kSingletonResolverVa, 0x144cee190ull);
    DG_CHECK_EQ(native::kStringTableApplyHelperVa, 0x144b64f60ull);
    DG_CHECK_EQ(native::kShowEndingHelperUnnamedVa, 0x144484390ull);
    DG_CHECK_EQ(std::string(native::kEventSceneHookName),
                std::string("OnCoinChangedForTrickCondition"));
    DG_CHECK_EQ(std::string(native::kSearchDelegateName), std::string("OnUpdateAlcohol"));
    DG_CHECK_EQ(std::string(native::kEndingHeadingTable),
                std::string("DA_LocalizeTextData_EndingCall"));
    DG_CHECK_EQ(native::kMainGameInGamePhase, 0x58ull);
    DG_CHECK_EQ(native::kMainGameStartFlag, 0x458ull);
    DG_CHECK_EQ(native::kMainGameRestartInProgress, 0x459ull);
    DG_CHECK_EQ(native::kMainGameSlotA, 0xb0ull);
    DG_CHECK_EQ(native::kMainGameSlotB, 0xb8ull);
    DG_CHECK_EQ(native::kSlotInner, 0x340ull);
    DG_CHECK_EQ(native::kSlotInnerFlag, 0x120ull);
    DG_CHECK_EQ(native::kSearchFlag1f0, 0x1f0ull);
    DG_CHECK_EQ(native::kSearchFlag1f1, 0x1f1ull);
    DG_CHECK_EQ(native::kSearchMirrorC8, 0xc8ull);
    DG_CHECK_EQ(native::kSearchSystemMirror41c, 0x41cull);
    DG_CHECK_EQ(native::kEndingProgressFlag, 0x41aull);
    DG_CHECK_EQ(native::kEndingArrayOffset, 0x168ull);
    DG_CHECK_EQ(native::kEndingIdMin, 1);
    DG_CHECK_EQ(native::kEndingIdMax, 11);
}

DG_TEST(q8_command_order_exposes_exec_chain_and_nested_exports) {
    const std::vector<const ScriptEffectCommand*> export_order =
        commands_for_script("CS_Battle_GameOver", false);
    DG_CHECK_EQ(export_order.size(), static_cast<std::size_t>(3));
    if (export_order.size() == 3) {
        DG_CHECK_EQ(export_order[0]->export_index, 0);
        DG_CHECK_EQ(export_order[1]->export_index, 2);
        DG_CHECK_EQ(export_order[2]->export_index, 4);
    }
    const std::vector<const ScriptEffectCommand*> exec_order =
        commands_for_script("CS_Battle_GameOver", true);
    DG_CHECK_EQ(exec_order.size(), static_cast<std::size_t>(3));
    if (exec_order.size() == 3) {
        DG_CHECK_EQ(exec_order[0]->export_index, 0);
        DG_CHECK_EQ(exec_order[1]->export_index, 4);
        DG_CHECK_EQ(exec_order[2]->export_index, 2);
    }

    // EVENT_END02 exports 0/34/61 are nested outside the decoded execution
    // chain (p05 Q2 caveat): retained by export lookup, skipped by the
    // execution-order projection.
    DG_CHECK_EQ(commands_for_script("CS_EVENT_END02_00", false).size(),
                static_cast<std::size_t>(3));
    DG_CHECK_EQ(commands_for_script("CS_EVENT_END02_00", true).size(),
                static_cast<std::size_t>(0));
    const ScriptEffectCommand* end02_achieve = require_command("CS_EVENT_END02_00", 0);
    if (end02_achieve != nullptr) {
        DG_CHECK(end02_achieve->kind == NativeScriptKind::AchieveEnding);
        DG_CHECK_EQ(end02_achieve->ending_id, 3);
        DG_CHECK_EQ(end02_achieve->exec_order, -1);
    }
    const ScriptEffectCommand* end02_show = require_command("CS_EVENT_END02_00", 61);
    if (end02_show != nullptr) {
        DG_CHECK_EQ(end02_show->exec_order, -1);
        DG_CHECK_EQ(std::string(end02_show->heading_key), std::string("END_HEADING_TRUE_Q"));
    }

    // EVENT_000_00: StartMainGame export 28 is nested; StartSearchMode export
    // 29 is in execution order with EventScene=true.
    DG_CHECK_EQ(commands_for_script("CS_EVENT_000_00", true).size(),
                static_cast<std::size_t>(1));
    const ScriptEffectCommand* main_nested = require_command("CS_EVENT_000_00", 28);
    if (main_nested != nullptr) {
        DG_CHECK(main_nested->kind == NativeScriptKind::StartMainGame);
        DG_CHECK_EQ(main_nested->exec_order, -1);
        DG_CHECK(!main_nested->has_event_scene);
    }
    const ScriptEffectCommand* search_ev = require_command("CS_EVENT_000_00", 29);
    if (search_ev != nullptr) {
        DG_CHECK(search_ev->kind == NativeScriptKind::StartSearchMode);
        DG_CHECK(search_ev->exec_order >= 0);
        DG_CHECK(search_ev->has_event_scene);
        DG_CHECK(search_ev->event_scene);
        DG_CHECK(!search_ev->has_win);
    }

    // CS_Search_Continue has only nested StartMainGame export 6.
    DG_CHECK_EQ(commands_for_script("CS_Search_Continue", false).size(),
                static_cast<std::size_t>(1));
    DG_CHECK_EQ(commands_for_script("CS_Search_Continue", true).size(),
                static_cast<std::size_t>(0));
    DG_CHECK(require_command("CS_Search_Continue", 6) != nullptr);
}

DG_TEST(q8_search_mode_commands_keep_decoded_properties_and_unresolved_blocker) {
    // CS_Battle_Lose export 24 has explicit Win=false, no EventScene.
    const ScriptEffectCommand* lose = require_command("CS_Battle_Lose", 24);
    if (lose != nullptr) {
        DG_CHECK(lose->kind == NativeScriptKind::StartSearchMode);
        DG_CHECK(lose->exec_order >= 0);
        DG_CHECK(lose->has_win);
        DG_CHECK(!lose->win);
        DG_CHECK(!lose->has_event_scene);
        DG_CHECK_EQ(std::string(lose->command_name),
                    std::string("BCS_ChobiCommand_StartSearchMode_1"));
    }
    // CS_Battle_Win exports 70/71/72 carry no explicit properties.
    DG_CHECK_EQ(commands_for_script("CS_Battle_Win", false).size(),
                static_cast<std::size_t>(3));
    for (int export_index : {70, 71, 72}) {
        const ScriptEffectCommand* win = require_command("CS_Battle_Win", export_index);
        if (win != nullptr) {
            DG_CHECK(win->kind == NativeScriptKind::StartSearchMode);
            DG_CHECK(win->exec_order >= 0);
            DG_CHECK(!win->has_win);
            DG_CHECK(!win->has_event_scene);
        }
    }
    // EVENT_000_00 export 29 has explicit EventScene=true.
    const ScriptEffectCommand* event = require_command("CS_EVENT_000_00", 29);
    if (event != nullptr) {
        DG_CHECK(event->has_event_scene);
        DG_CHECK(event->event_scene);
        DG_CHECK(!event->has_win);
    }
    // EVENT_010_00 export 28 is in order with no explicit props.
    const ScriptEffectCommand* event10 = require_command("CS_EVENT_010_00", 28);
    if (event10 != nullptr) {
        DG_CHECK(event10->exec_order >= 0);
        DG_CHECK(!event10->has_win);
        DG_CHECK(!event10->has_event_scene);
    }
}

DG_TEST(q8_start_main_game_default_path_and_in_phase_guard) {
    // CS_SEARCH_DOORTBAR export 39 has no EventScene property -> false.
    const ScriptEffectCommand* door = require_command("CS_Search_DoorToBar", 39);
    if (door == nullptr) {
        return;
    }
    DG_CHECK(door->kind == NativeScriptKind::StartMainGame);
    DG_CHECK(door->exec_order >= 0);
    NativeScriptEffects fx;
    const CommandExecution result = fx.execute_command(*door);
    DG_CHECK(result.outcome == CommandOutcome::Applied);
    DG_CHECK_EQ(static_cast<int>(fx.state().start_flag), 0);
    DG_CHECK(fx.state().in_game_phase);
    DG_CHECK(!fx.state().event_scene_hook_registered);
    expect_event_sequence(fx, {EffectEventKind::StartGamePhaseMainGameOverride,
                               EffectEventKind::StartGamePhaseBase});
    DG_CHECK_EQ(static_cast<int>(fx.events()[0].command_kind),
                static_cast<int>(NativeScriptKind::StartMainGame));

    // A second StartMainGame returns false at [0x58] != 0 without touching
    // state or events.
    fx.clear_events();
    const CommandExecution second = fx.execute_command(*door);
    DG_CHECK(second.outcome == CommandOutcome::RejectedByNativeGuard);
    DG_CHECK(fx.events().empty());
    DG_CHECK(fx.state().in_game_phase);
    DG_CHECK(!fx.state().start_flag);

    NativeScriptEffectsConfig in_phase_cfg;
    in_phase_cfg.in_game_phase = true;
    in_phase_cfg.start_flag = true;
    NativeScriptEffects in_phase(in_phase_cfg);
    DG_CHECK(in_phase.start_main_game(false) ==
             StartMainGameOutcome::RejectedInGamePhase);
    DG_CHECK(in_phase.events().empty());
    DG_CHECK(in_phase.state().start_flag);
}

DG_TEST(q8_start_main_game_event_scene_path_registers_hook_and_uses_base_phase) {
    // CS_EVENT_000_01: export 69 EventScene=true (exec order 5), export 70
    // default false (exec order 140).  First starts the event-scene path; the
    // second is rejected by the in-game guard.
    NativeScriptEffects fx;
    const std::vector<CommandExecution> run = fx.execute_script("CS_EVENT_000_01");
    DG_CHECK_EQ(run.size(), static_cast<std::size_t>(2));
    if (run.size() == 2) {
        DG_CHECK(run[0].outcome == CommandOutcome::Applied);
        DG_CHECK(run[1].outcome == CommandOutcome::RejectedByNativeGuard);
    }
    DG_CHECK(fx.state().in_game_phase);
    DG_CHECK(fx.state().start_flag);
    DG_CHECK(fx.state().event_scene_hook_registered);
    expect_event_sequence(fx, {
        EffectEventKind::StartMainGameEventSceneHookRegistered,
        EffectEventKind::StartMainGameEventSceneWorldSetup,
        EffectEventKind::StartGamePhaseBase,
    });
    const EffectEvent* hook = find_event(
        fx, EffectEventKind::StartMainGameEventSceneHookRegistered);
    DG_CHECK(hook != nullptr);
    if (hook != nullptr) {
        DG_CHECK(hook->flag);
        DG_CHECK_EQ(hook->text, std::string("OnCoinChangedForTrickCondition"));
    }
    DG_CHECK_EQ(count_events(fx, EffectEventKind::StartGamePhaseMainGameOverride), 0);
    DG_CHECK_EQ(count_events(fx, EffectEventKind::StartGamePhaseBase), 1);

    // Direct API on the event_scene=true path on a clean instance matches.
    NativeScriptEffects direct;
    DG_CHECK(direct.start_main_game(true) == StartMainGameOutcome::EventScenePath);
    DG_CHECK(direct.state().start_flag);
    DG_CHECK(direct.state().in_game_phase);
    DG_CHECK(direct.state().event_scene_hook_registered);
    DG_CHECK_EQ(direct.events().size(), static_cast<std::size_t>(3));
}

DG_TEST(q8_main_game_override_init_guard_blocks_start_and_restart) {
    // Override 0x144df8240 returns false when [0x5d0]!=0 or object[0x110]!=4;
    // base StartGamePhase 0x144dd6b90 is not called and [0x58] stays 0.
    NativeScriptEffectsConfig blocked_cfg;
    blocked_cfg.main_game_override_init_guard_blocks = true;
    NativeScriptEffects blocked(blocked_cfg);
    DG_CHECK(blocked.start_main_game(false) ==
             StartMainGameOutcome::MainGameOverrideRejected);
    DG_CHECK(!blocked.state().in_game_phase);
    DG_CHECK(!blocked.state().start_flag);  // [0x458]=dl(false) was stored first
    expect_event_sequence(blocked, {EffectEventKind::StartGamePhaseMainGameOverride});

    blocked.clear_events();
    const ScriptEffectCommand* start =
        require_command("CS_Search_DoorToBar", 39);
    if (start != nullptr) {
        DG_CHECK(blocked.execute_command(*start).outcome ==
                 CommandOutcome::RejectedByNativeGuard);
        DG_CHECK(blocked.events().size() == static_cast<std::size_t>(1));
    }

    NativeScriptEffectsConfig restart_cfg;
    restart_cfg.in_game_phase = true;
    restart_cfg.main_game_override_init_guard_blocks = true;
    NativeScriptEffects restart(restart_cfg);
    DG_CHECK(restart.restart_main_game() ==
             RestartMainGameOutcome::RestartStartPhaseRejected);
    DG_CHECK(!restart.state().in_game_phase);
    DG_CHECK(!restart.state().start_flag);
    DG_CHECK(!restart.state().restart_in_progress);
    expect_event_sequence(restart, {
        EffectEventKind::RestartMainGameEndGamePhase,
        EffectEventKind::RestartMainGameResetSlot,
        EffectEventKind::RestartMainGameResetSlot,
        EffectEventKind::StartGamePhaseMainGameOverride,
    });
}

DG_TEST(q8_restart_main_game_guards_and_success_sequence) {
    // [0x58] == 0 -> RejectedNotInGame, no events.
    NativeScriptEffects not_in_game;
    DG_CHECK(not_in_game.restart_main_game() ==
             RestartMainGameOutcome::RejectedNotInGame);
    DG_CHECK(not_in_game.events().empty());

    // [0x458] != 0 -> RejectedStartPending, no events, no flag change.
    NativeScriptEffectsConfig pending_cfg;
    pending_cfg.in_game_phase = true;
    pending_cfg.start_flag = true;
    NativeScriptEffects pending(pending_cfg);
    DG_CHECK(pending.restart_main_game() ==
             RestartMainGameOutcome::RejectedStartPending);
    DG_CHECK(pending.events().empty());
    DG_CHECK(pending.state().start_flag);
    DG_CHECK(!pending.state().restart_in_progress);
    DG_CHECK(pending.state().in_game_phase);

    // Success: EndGamePhase -> two slot resets -> [0x458]=0 -> StartGamePhase.
    NativeScriptEffectsConfig ok_cfg;
    ok_cfg.in_game_phase = true;
    ok_cfg.start_flag = false;
    NativeScriptEffects ok(ok_cfg);
    DG_CHECK(ok.restart_main_game() == RestartMainGameOutcome::Restarted);
    DG_CHECK(ok.state().in_game_phase);
    DG_CHECK(!ok.state().start_flag);
    DG_CHECK(!ok.state().restart_in_progress);
    DG_CHECK_EQ(ok.state().slot_reset_count, 2);
    DG_CHECK(!ok.state().slot_inner_flag[0]);
    DG_CHECK(!ok.state().slot_inner_flag[1]);
    expect_event_sequence(ok, {
        EffectEventKind::RestartMainGameEndGamePhase,
        EffectEventKind::RestartMainGameResetSlot,
        EffectEventKind::RestartMainGameResetSlot,
        EffectEventKind::StartGamePhaseMainGameOverride,
        EffectEventKind::StartGamePhaseBase,
    });
    DG_CHECK_EQ(ok.events()[1].int_value, 0);
    DG_CHECK_EQ(ok.events()[2].int_value, 1);
    DG_CHECK_EQ(ok.events()[1].text, std::string("0x144dab010"));

    // Missing second slot inner object -> one reset only.
    NativeScriptEffectsConfig one_slot_cfg = ok_cfg;
    one_slot_cfg.slot_inner_present[1] = false;
    NativeScriptEffects one_slot(one_slot_cfg);
    DG_CHECK(one_slot.restart_main_game() == RestartMainGameOutcome::Restarted);
    DG_CHECK_EQ(one_slot.state().slot_reset_count, 1);
    DG_CHECK(!one_slot.state().slot_inner_flag[0]);
    DG_CHECK(one_slot.state().slot_inner_flag[1]);

    // Re-entered during teardown: resets still run, [0x58]!=0 -> [0x459]=0,
    // return false, no StartGamePhase, [0x458] unchanged.
    NativeScriptEffectsConfig reentry_cfg = ok_cfg;
    reentry_cfg.reentered_during_teardown = true;
    NativeScriptEffects reentry(reentry_cfg);
    DG_CHECK(reentry.restart_main_game() ==
             RestartMainGameOutcome::RejectedReentered);
    DG_CHECK(reentry.state().in_game_phase);
    DG_CHECK(!reentry.state().restart_in_progress);
    DG_CHECK_EQ(reentry.state().slot_reset_count, 2);
    expect_event_sequence(reentry, {
        EffectEventKind::RestartMainGameEndGamePhase,
        EffectEventKind::RestartMainGameResetSlot,
        EffectEventKind::RestartMainGameResetSlot,
    });
}

DG_TEST(q8_restart_main_game_command_from_battle_draw) {
    const ScriptEffectCommand* restart = require_command("CS_Battle_Draw", 18);
    if (restart == nullptr) {
        return;
    }
    NativeScriptEffectsConfig cfg;
    cfg.in_game_phase = true;
    NativeScriptEffects fx(cfg);
    const std::vector<CommandExecution> results = fx.execute_script("CS_Battle_Draw");
    DG_CHECK_EQ(results.size(), static_cast<std::size_t>(1));
    if (results.size() == 1) {
        DG_CHECK(results[0].kind == NativeScriptKind::RestartMainGame);
        DG_CHECK(results[0].outcome == CommandOutcome::Applied);
    }
    DG_CHECK(fx.state().in_game_phase);
    DG_CHECK(!fx.state().restart_in_progress);
    expect_event_sequence(fx, {
        EffectEventKind::RestartMainGameEndGamePhase,
        EffectEventKind::RestartMainGameResetSlot,
        EffectEventKind::RestartMainGameResetSlot,
        EffectEventKind::StartGamePhaseMainGameOverride,
        EffectEventKind::StartGamePhaseBase,
    });

    // With default config ([0x58]==0) the native guard rejects it.
    NativeScriptEffects not_in_game;
    const CommandExecution rejected = not_in_game.execute_command(*restart);
    DG_CHECK(rejected.outcome == CommandOutcome::RejectedByNativeGuard);
    DG_CHECK(not_in_game.events().empty());
}

DG_TEST(q8_search_mode_start_guards_and_success_mirroring) {
    // Entry guard [0x1f1] != 0 -> return before [0x1f0]=0, so a pre-set
    // [0x1f0] stays set.
    NativeScriptEffectsConfig active_cfg;
    active_cfg.search_active_flag = true;
    active_cfg.search_reset_flag_initial = true;
    NativeScriptEffects active(active_cfg);
    DG_CHECK(active.start_search_mode(true, false) ==
             SearchModeStartOutcome::RejectedAlreadyActive);
    DG_CHECK(active.events().empty());
    DG_CHECK(active.state().search_reset_flag);
    DG_CHECK(!active.state().search_delegates_registered);

    // r8b/arg2 != 0 -> [0x1f0]=0, return before system resolve/mirror.
    NativeScriptEffectsConfig arg2_cfg;
    arg2_cfg.search_reset_flag_initial = true;
    NativeScriptEffects arg2_guard(arg2_cfg);
    DG_CHECK(arg2_guard.start_search_mode(false, true) ==
             SearchModeStartOutcome::RejectedArg2);
    DG_CHECK(!arg2_guard.state().search_reset_flag);
    DG_CHECK(arg2_guard.events().empty());
    DG_CHECK(!arg2_guard.state().search_delegates_registered);

    // System resolver null -> return after [0x1f0]=0.
    NativeScriptEffectsConfig no_sys_cfg;
    no_sys_cfg.search_system_available = false;
    no_sys_cfg.search_reset_flag_initial = true;
    NativeScriptEffects no_sys(no_sys_cfg);
    DG_CHECK(no_sys.start_search_mode(true, false) ==
             SearchModeStartOutcome::RejectedNoSystem);
    DG_CHECK(!no_sys.state().search_reset_flag);
    DG_CHECK(no_sys.events().empty());
    DG_CHECK(!no_sys.state().search_delegates_registered);

    // Recheck [0x1f1] != 0 after mirroring arg2 -> return, no delegates.
    NativeScriptEffectsConfig recheck_cfg;
    recheck_cfg.search_recheck_becomes_active = true;
    recheck_cfg.search_reset_flag_initial = true;
    NativeScriptEffects recheck(recheck_cfg);
    DG_CHECK(recheck.start_search_mode(true, false) ==
             SearchModeStartOutcome::RejectedRecheck);
    DG_CHECK(recheck.state().search_active_flag);
    DG_CHECK(!recheck.state().search_reset_flag);
    DG_CHECK(!recheck.state().search_delegates_registered);
    DG_CHECK(!recheck.state().search_runtime_initialized);
    DG_CHECK(recheck.events().empty());

    // Success path: clears pre-set [0x1f0], mirrors arg2 (false) to sys+0x41c
    // and this+0xc8, registers "OnUpdateAlcohol" delegates, initializes
    // runtime state.
    NativeScriptEffectsConfig ok_cfg;
    ok_cfg.search_reset_flag_initial = true;
    NativeScriptEffects ok(ok_cfg);
    DG_CHECK(ok.start_search_mode(true, false) == SearchModeStartOutcome::Started);
    DG_CHECK(!ok.state().search_reset_flag);
    DG_CHECK(ok.state().search_arg1_last);
    DG_CHECK(!ok.state().search_c8_mirror);
    DG_CHECK(!ok.state().search_system_41c_mirror);
    DG_CHECK(ok.state().search_delegates_registered);
    DG_CHECK(ok.state().search_runtime_initialized);
    // p05 pseudocode does not show a write to [0x1f1]; state remains caller-
    // controlled (documented in the module).
    DG_CHECK(!ok.state().search_active_flag);
    expect_event_sequence(ok, {EffectEventKind::SearchModeDelegatesRegistered,
                               EffectEventKind::SearchModeRuntimeInitialized});
    const EffectEvent* delegates = find_event(ok, EffectEventKind::SearchModeDelegatesRegistered);
    DG_CHECK(delegates != nullptr);
    if (delegates != nullptr) {
        DG_CHECK_EQ(delegates->text, std::string("OnUpdateAlcohol"));
    }
}

DG_TEST(q8_search_mode_script_commands_apply_recovered_win_event_scene_mapping) {
    // B-UFS-STARTSEARCHMODE-COMMAND resolved (agent-52): wrapper 0x144d74b00
    // reads cmd+0x98 Win -> arg1 and cmd+0x99 EventScene -> arg2; ctor
    // defaults Win=true, EventScene=false.

    // CS_Battle_Lose export 24: explicit Win=false, EventScene absent ->
    // Start(false, false) -> Started (no TOILET_SEARCH tag, real search).
    NativeScriptEffects fx;
    const std::vector<CommandExecution> results = fx.execute_script("CS_Battle_Lose");
    DG_CHECK_EQ(results.size(), static_cast<std::size_t>(1));
    if (results.size() == 1) {
        DG_CHECK(results[0].kind == NativeScriptKind::StartSearchMode);
        DG_CHECK(results[0].outcome == CommandOutcome::Applied);
    }
    expect_event_sequence(fx, {EffectEventKind::SearchModeDelegatesRegistered,
                               EffectEventKind::SearchModeRuntimeInitialized});
    DG_CHECK(!fx.state().search_arg1_last);
    DG_CHECK(fx.state().search_delegates_registered);
    DG_CHECK(fx.state().search_runtime_initialized);

    // Explicit args still let the caller override the decoded values and
    // apply the recovered native Start guards.
    NativeScriptEffects with_args;
    const std::vector<CommandExecution> applied =
        with_args.execute_script_with_search_args("CS_Battle_Lose", true, false);
    DG_CHECK_EQ(applied.size(), static_cast<std::size_t>(1));
    if (applied.size() == 1) {
        DG_CHECK(applied[0].outcome == CommandOutcome::Applied);
    }
    DG_CHECK(with_args.state().search_arg1_last);
    DG_CHECK(with_args.state().search_delegates_registered);
    DG_CHECK(with_args.state().search_runtime_initialized);
    expect_event_sequence(with_args, {EffectEventKind::SearchModeDelegatesRegistered,
                                      EffectEventKind::SearchModeRuntimeInitialized});

    // arg2=true hits the native guard and emits no events.
    NativeScriptEffects guard;
    const std::vector<CommandExecution> rejected =
        guard.execute_script_with_search_args("CS_Battle_Lose", false, true);
    DG_CHECK_EQ(rejected.size(), static_cast<std::size_t>(1));
    if (rejected.size() == 1) {
        DG_CHECK(rejected[0].outcome == CommandOutcome::RejectedByNativeGuard);
    }
    DG_CHECK(guard.events().empty());
    DG_CHECK(!guard.state().search_delegates_registered);
    DG_CHECK(!guard.state().search_runtime_initialized);

    // CS_Battle_Win exports 70/71/72 carry no explicit properties -> ctor
    // defaults Start(true, false) succeed.
    NativeScriptEffects win;
    const std::vector<CommandExecution> win_results = win.execute_script("CS_Battle_Win");
    DG_CHECK_EQ(win_results.size(), static_cast<std::size_t>(3));
    for (const CommandExecution& result : win_results) {
        DG_CHECK(result.kind == NativeScriptKind::StartSearchMode);
        DG_CHECK(result.outcome == CommandOutcome::Applied);
    }
    DG_CHECK_EQ(win.events().size(), static_cast<std::size_t>(6));
    DG_CHECK(win.state().search_arg1_last);
    DG_CHECK(win.state().search_delegates_registered);
    DG_CHECK(win.state().search_runtime_initialized);

    // EVENT_000_00 export 29 sets EventScene=true, Win absent (default true)
    // -> Start(true, true) is rejected by the arg2 native guard before any
    // delegate/runtime effect; the execution-order projection visits only 29.
    NativeScriptEffects event;
    const std::vector<CommandExecution> event_results = event.execute_script("CS_EVENT_000_00");
    DG_CHECK_EQ(event_results.size(), static_cast<std::size_t>(1));
    if (event_results.size() == 1) {
        DG_CHECK(event_results[0].kind == NativeScriptKind::StartSearchMode);
        DG_CHECK(event_results[0].outcome == CommandOutcome::RejectedByNativeGuard);
    }
    DG_CHECK(event.events().empty());
    DG_CHECK(event.state().search_arg1_last);
    DG_CHECK(!event.state().search_delegates_registered);
    DG_CHECK(!event.state().search_runtime_initialized);
    DG_CHECK(!event.state().in_game_phase);
}

DG_TEST(q8_achieve_ending_zero_dedup_broadcasts_and_record) {
    NativeScriptEffects fx;
    DG_CHECK(fx.achieve_ending(0) == AchieveEndingOutcome::IgnoredZero);
    DG_CHECK(fx.events().empty());
    DG_CHECK(fx.state().achieved_endings.empty());
    DG_CHECK(!fx.state().ending_progress_flag);
    DG_CHECK_EQ(fx.state().ending_record_count, 0);

    DG_CHECK(fx.achieve_ending(3) == AchieveEndingOutcome::RecordedNew);
    DG_CHECK_EQ(fx.state().achieved_endings.size(), static_cast<std::size_t>(1));
    if (!fx.state().achieved_endings.empty()) {
        DG_CHECK_EQ(fx.state().achieved_endings[0], 3);
    }
    DG_CHECK(fx.state().ending_progress_flag);
    DG_CHECK_EQ(fx.state().ending_bool_broadcast_count, 1);
    DG_CHECK_EQ(fx.state().ending_id_broadcast_count, 1);
    DG_CHECK_EQ(fx.state().last_broadcast_ending_id, 3);
    DG_CHECK_EQ(fx.state().ending_record_count, 1);
    expect_event_sequence(fx, {
        EffectEventKind::AchieveEndingProgressBoolBroadcast,
        EffectEventKind::AchieveEndingEndingIdBroadcast,
        EffectEventKind::AchieveEndingRecorded,
    });
    DG_CHECK(fx.events()[0].flag);
    DG_CHECK_EQ(fx.events()[0].int_value, 3);
    DG_CHECK_EQ(fx.events()[1].int_value, 3);
    DG_CHECK_EQ(fx.events()[2].int_value, 3);

    // Duplicate: dedup array does not grow; the applicable-progress block still
    // marks and broadcasts both delegates, then record/save fires, per the
    // recovered pseudocode call order.
    fx.clear_events();
    DG_CHECK(fx.achieve_ending(3) == AchieveEndingOutcome::RecordedDuplicate);
    DG_CHECK_EQ(fx.state().achieved_endings.size(), static_cast<std::size_t>(1));
    DG_CHECK_EQ(fx.state().ending_bool_broadcast_count, 2);
    DG_CHECK_EQ(fx.state().ending_id_broadcast_count, 2);
    DG_CHECK_EQ(fx.state().ending_record_count, 2);
    expect_event_sequence(fx, {
        EffectEventKind::AchieveEndingProgressBoolBroadcast,
        EffectEventKind::AchieveEndingEndingIdBroadcast,
        EffectEventKind::AchieveEndingRecorded,
    });

    fx.clear_events();
    DG_CHECK(fx.achieve_ending(4) == AchieveEndingOutcome::RecordedNew);
    DG_CHECK_EQ(fx.state().achieved_endings.size(), static_cast<std::size_t>(2));
    if (fx.state().achieved_endings.size() == 2) {
        DG_CHECK_EQ(fx.state().achieved_endings[1], 4);
    }
    DG_CHECK_EQ(fx.state().ending_bool_broadcast_count, 3);
    DG_CHECK_EQ(fx.state().ending_id_broadcast_count, 3);
    DG_CHECK_EQ(fx.state().last_broadcast_ending_id, 4);
    DG_CHECK_EQ(fx.state().ending_record_count, 3);
    expect_event_sequence(fx, {
        EffectEventKind::AchieveEndingProgressBoolBroadcast,
        EffectEventKind::AchieveEndingEndingIdBroadcast,
        EffectEventKind::AchieveEndingRecorded,
    });

    // Inapplicable progress entry: no prog+0xd0 id broadcast; the pseudocode's
    // fallback "if prog[0x41a]==0 set 1 and broadcast +0xb0" fires after the
    // dedup append, before record/save.
    NativeScriptEffectsConfig no_progress_cfg;
    no_progress_cfg.ending_progress_applicable = false;
    NativeScriptEffects no_progress(no_progress_cfg);
    DG_CHECK(no_progress.achieve_ending(5) == AchieveEndingOutcome::RecordedNew);
    DG_CHECK_EQ(no_progress.state().achieved_endings.size(), static_cast<std::size_t>(1));
    DG_CHECK(no_progress.state().ending_progress_flag);
    DG_CHECK_EQ(no_progress.state().ending_bool_broadcast_count, 1);
    DG_CHECK_EQ(no_progress.state().ending_id_broadcast_count, 0);
    DG_CHECK_EQ(no_progress.state().last_broadcast_ending_id, 0);
    DG_CHECK_EQ(no_progress.state().ending_record_count, 1);
    expect_event_sequence(no_progress, {
        EffectEventKind::AchieveEndingProgressBoolBroadcast,
        EffectEventKind::AchieveEndingRecorded,
    });

    // Fallback block only runs when prog[0x41a] is still 0: a second call with
    // inapplicable progress does not broadcast +0xb0 again but still records.
    no_progress.clear_events();
    DG_CHECK(no_progress.achieve_ending(6) == AchieveEndingOutcome::RecordedNew);
    DG_CHECK_EQ(no_progress.state().achieved_endings.size(), static_cast<std::size_t>(2));
    DG_CHECK_EQ(no_progress.state().ending_bool_broadcast_count, 1);
    DG_CHECK_EQ(no_progress.state().ending_record_count, 2);
    expect_event_sequence(no_progress, {EffectEventKind::AchieveEndingRecorded});

    // Record/save disabled: progress and dedup still run.
    NativeScriptEffectsConfig no_record_cfg;
    no_record_cfg.ending_record_available = false;
    NativeScriptEffects no_record(no_record_cfg);
    DG_CHECK(no_record.achieve_ending(6) == AchieveEndingOutcome::RecordedNew);
    DG_CHECK_EQ(no_record.state().achieved_endings.size(), static_cast<std::size_t>(1));
    DG_CHECK_EQ(no_record.state().ending_bool_broadcast_count, 1);
    DG_CHECK_EQ(no_record.state().ending_id_broadcast_count, 1);
    DG_CHECK_EQ(no_record.state().ending_record_count, 0);
    expect_event_sequence(no_record, {
        EffectEventKind::AchieveEndingProgressBoolBroadcast,
        EffectEventKind::AchieveEndingEndingIdBroadcast,
    });
}

DG_TEST(q8_battle_gameover_script_native_effect_sequence) {
    NativeScriptEffects fx;
    const std::vector<CommandExecution> results = fx.execute_script("CS_Battle_GameOver");
    DG_CHECK_EQ(results.size(), static_cast<std::size_t>(3));
    if (results.size() == 3) {
        DG_CHECK(results[0].kind == NativeScriptKind::AchieveEnding);
        DG_CHECK(results[1].kind == NativeScriptKind::ShowEnding);
        DG_CHECK(results[2].kind == NativeScriptKind::HideEnding);
        DG_CHECK(results[0].outcome == CommandOutcome::Applied);
        DG_CHECK(results[1].outcome == CommandOutcome::Applied);
        DG_CHECK(results[2].outcome == CommandOutcome::Applied);
    }
    expect_event_sequence(fx, {
        EffectEventKind::AchieveEndingProgressBoolBroadcast,
        EffectEventKind::AchieveEndingEndingIdBroadcast,
        EffectEventKind::AchieveEndingRecorded,
        EffectEventKind::ShowEndingReleasePendingRefs,
        EffectEventKind::ShowEndingLocalizedFieldsApplied,
        EffectEventKind::ShowEndingCleanupTimerScheduled,
        EffectEventKind::HideEndingReleasePendingRefs,
        EffectEventKind::HideEndingWidgetHidden,
    });
    DG_CHECK_EQ(fx.state().achieved_endings.size(), static_cast<std::size_t>(1));
    if (!fx.state().achieved_endings.empty()) {
        DG_CHECK_EQ(fx.state().achieved_endings[0], 1);
    }
    DG_CHECK_EQ(fx.state().shown_endings.size(), static_cast<std::size_t>(1));
    if (!fx.state().shown_endings.empty()) {
        const EndingPresentation& p = fx.state().shown_endings[0];
        DG_CHECK_EQ(p.image_path, std::string(
            "/Game/Bacchus/Art/UI/Ending/Thumbnail/T_ENDING_000.T_ENDING_000"));
        DG_CHECK_EQ(p.heading_table, std::string("DA_LocalizeTextData_EndingCall"));
        DG_CHECK_EQ(p.heading_key, std::string("END_HEADING_BAD"));
        DG_CHECK_EQ(p.voice_key, std::string("END_000_VOICE"));
        DG_CHECK_EQ(p.name_key, std::string("END_000"));
        DG_CHECK_NEAR(p.fade_seconds, 0.30000001192092896, 1e-12);
        DG_CHECK(p.layout.empty());
        DG_CHECK(!p.has_zoom);
    }
    DG_CHECK_EQ(fx.state().hidden_endings.size(), static_cast<std::size_t>(1));
    if (!fx.state().hidden_endings.empty()) {
        DG_CHECK_NEAR(fx.state().hidden_endings[0].fade_seconds,
                      0.30000001192092896, 1e-12);
        DG_CHECK_NEAR(fx.state().hidden_endings[0].keep_back_seconds,
                      0.20000000298023224, 1e-12);
    }
    DG_CHECK_EQ(fx.state().ending_cleanup_timer_count, 1);
    DG_CHECK_EQ(fx.state().hide_ending_widget_count, 1);
}

DG_TEST(q8_all_ending_scripts_map_ids_1_to_11_with_recovered_presentation) {
    struct EndingCase {
        const char* script;
        int id;
        const char* image_suffix;
        const char* heading_key;
        bool exec_order;
    };
    const EndingCase cases[] = {
        {"CS_Battle_GameOver", 1, "T_ENDING_000.T_ENDING_000", "END_HEADING_BAD", true},
        {"CS_EVENT_100_00", 2, "T_ENDING_010.T_ENDING_010", "END_HEADING_BAD", true},
        {"CS_EVENT_END02_00", 3, "T_ENDING_020.T_ENDING_020", "END_HEADING_TRUE_Q", false},
        {"CS_EVENT_END03_00", 4, "T_ENDING_030.T_ENDING_030", "END_HEADING_BAD", true},
        {"CS_EVENT_END05_00", 5, "T_ENDING_040.T_ENDING_040", "END_HEADING_BAD", true},
        {"CS_EVENT_END06_00", 6, "T_ENDING_050.T_ENDING_050", "END_HEADING_BAD", true},
        {"CS_EVENT_END07_01", 7, "T_ENDING_060.T_ENDING_060", "END_HEADING_BAD", true},
        {"CS_EVENT_END08_00", 8, "T_ENDING_070.T_ENDING_070", "END_HEADING_BAD", true},
        {"CS_EVENT_END09_00", 9, "T_ENDING_080.T_ENDING_080", "END_HEADING_TRUE", true},
        {"CS_EVENT_END10_00", 10, "T_ENDING_090.T_ENDING_090", "END_HEADING_HAPPY", true},
        {"CS_EVENT_CHALLENGE_100_00", 11, "T_ENDING_100.T_ENDING_100", "END_HEADING_HAPPY", true},
    };
    DG_CHECK_EQ(sizeof(cases) / sizeof(cases[0]), static_cast<std::size_t>(11));
    for (const EndingCase& test_case : cases) {
        const std::vector<const ScriptEffectCommand*> all =
            commands_for_script(test_case.script, false);
        DG_CHECK_EQ(all.size(), static_cast<std::size_t>(3));
        const ScriptEffectCommand* achieve = nullptr;
        const ScriptEffectCommand* show = nullptr;
        const ScriptEffectCommand* hide = nullptr;
        for (const ScriptEffectCommand* command : all) {
            switch (command->kind) {
                case NativeScriptKind::AchieveEnding: achieve = command; break;
                case NativeScriptKind::ShowEnding: show = command; break;
                case NativeScriptKind::HideEnding: hide = command; break;
                default: break;
            }
        }
        DG_CHECK(achieve != nullptr);
        DG_CHECK(show != nullptr);
        DG_CHECK(hide != nullptr);
        if (achieve != nullptr) {
            DG_CHECK_EQ(achieve->ending_id, test_case.id);
            DG_CHECK_EQ(achieve->exec_order >= 0, test_case.exec_order);
        }
        if (show != nullptr) {
            DG_CHECK_EQ(std::string(show->image_path),
                        std::string("/Game/Bacchus/Art/UI/Ending/Thumbnail/") +
                            test_case.image_suffix);
            DG_CHECK_EQ(std::string(show->heading_table),
                        std::string("DA_LocalizeTextData_EndingCall"));
            DG_CHECK_EQ(std::string(show->heading_key), std::string(test_case.heading_key));
            DG_CHECK(show->voice_key != nullptr);
            DG_CHECK(show->name_key != nullptr);
            DG_CHECK_EQ(show->exec_order >= 0, test_case.exec_order);
        }
        if (hide != nullptr) {
            DG_CHECK(hide->keep_back_seconds > 0.0);
            DG_CHECK_EQ(hide->exec_order >= 0, test_case.exec_order);
        }

        NativeScriptEffects fx;
        const std::vector<CommandExecution> results = fx.execute_script(test_case.script);
        DG_CHECK_EQ(results.size(),
                    test_case.exec_order ? static_cast<std::size_t>(3)
                                         : static_cast<std::size_t>(0));
        if (test_case.exec_order) {
            DG_CHECK_EQ(fx.state().achieved_endings.size(), static_cast<std::size_t>(1));
            if (!fx.state().achieved_endings.empty()) {
                DG_CHECK_EQ(fx.state().achieved_endings[0], test_case.id);
            }
            DG_CHECK_EQ(fx.state().shown_endings.size(), static_cast<std::size_t>(1));
            DG_CHECK_EQ(fx.state().hidden_endings.size(), static_cast<std::size_t>(1));
            if (!fx.state().shown_endings.empty()) {
                DG_CHECK_EQ(fx.state().shown_endings[0].heading_key,
                            std::string(test_case.heading_key));
                DG_CHECK(fx.state().shown_endings[0].image_path.find(test_case.image_suffix) !=
                         std::string::npos);
            }
        } else {
            // EVENT_END02: nested commands are applied only when the caller
            // explicitly resolves them (e.g., the conditional branch path).
            DG_CHECK(fx.state().achieved_endings.empty());
            DG_CHECK(fx.state().shown_endings.empty());
            if (achieve != nullptr) {
                DG_CHECK(fx.execute_command(*achieve).outcome == CommandOutcome::Applied);
            }
            if (show != nullptr) {
                DG_CHECK(fx.execute_command(*show).outcome == CommandOutcome::Applied);
            }
            if (hide != nullptr) {
                DG_CHECK(fx.execute_command(*hide).outcome == CommandOutcome::Applied);
            }
            DG_CHECK_EQ(fx.state().achieved_endings.size(), static_cast<std::size_t>(1));
            if (!fx.state().achieved_endings.empty()) {
                DG_CHECK_EQ(fx.state().achieved_endings[0], 3);
            }
            DG_CHECK_EQ(fx.state().shown_endings.size(), static_cast<std::size_t>(1));
            DG_CHECK_EQ(fx.state().hidden_endings.size(), static_cast<std::size_t>(1));
        }
    }
}

DG_TEST(q8_show_ending_preserves_optional_zoom_layout_and_fade_values) {
    const ScriptEffectCommand* end10_show = require_command("CS_EVENT_END10_00", 45);
    if (end10_show == nullptr) {
        return;
    }
    DG_CHECK(end10_show->kind == NativeScriptKind::ShowEnding);
    NativeScriptEffects fx;
    fx.show_ending(*end10_show);
    DG_CHECK_EQ(fx.state().shown_endings.size(), static_cast<std::size_t>(1));
    if (!fx.state().shown_endings.empty()) {
        const EndingPresentation& p = fx.state().shown_endings[0];
        DG_CHECK_EQ(p.image_path, std::string(
            "/Game/Bacchus/Art/UI/Ending/Thumbnail/T_ENDING_090.T_ENDING_090"));
        DG_CHECK_EQ(p.heading_key, std::string("END_HEADING_HAPPY"));
        DG_CHECK_EQ(p.voice_key, std::string("END_090_VOICE"));
        DG_CHECK_EQ(p.name_key, std::string("END_090"));
        DG_CHECK_NEAR(p.fade_seconds, 0.30000001192092896, 1e-12);
        DG_CHECK_EQ(p.layout, std::string("EBCS_EndingLayout::Full"));
        DG_CHECK(p.has_zoom);
        DG_CHECK_NEAR(p.zoom, 1.5499999523162842, 1e-6);
        DG_CHECK_NEAR(p.focus_x, 0.4580000042915344, 1e-6);
        DG_CHECK_NEAR(p.focus_y, 0.42500001192092896, 1e-6);
    }
    expect_event_sequence(fx, {
        EffectEventKind::ShowEndingReleasePendingRefs,
        EffectEventKind::ShowEndingLocalizedFieldsApplied,
        EffectEventKind::ShowEndingCleanupTimerScheduled,
    });
    DG_CHECK_EQ(fx.state().ending_cleanup_timer_count, 1);
    DG_CHECK_EQ(fx.state().hide_ending_widget_count, 0);

    // Challenge 100: ShowEnding FadeSeconds=0.0 Layout=Full, HideEnding
    // KeepBackSeconds=1.0.
    const ScriptEffectCommand* challenge_show =
        require_command("CS_EVENT_CHALLENGE_100_00", 34);
    const ScriptEffectCommand* challenge_hide =
        require_command("CS_EVENT_CHALLENGE_100_00", 18);
    if (challenge_show == nullptr || challenge_hide == nullptr) {
        return;
    }
    EndingPresentation challenge_p = ending_presentation_from_command(*challenge_show);
    DG_CHECK_NEAR(challenge_p.fade_seconds, 0.0, 1e-12);
    DG_CHECK_EQ(challenge_p.layout, std::string("EBCS_EndingLayout::Full"));
    DG_CHECK(!challenge_p.has_zoom);
    const HideEndingSpec challenge_h = hide_ending_spec_from_command(*challenge_hide);
    DG_CHECK_NEAR(challenge_h.fade_seconds, 0.30000001192092896, 1e-12);
    DG_CHECK_NEAR(challenge_h.keep_back_seconds, 1.0, 1e-12);
}

DG_TEST(q8_hide_ending_emits_release_and_widget_hide_events) {
    const ScriptEffectCommand* hide = require_command("CS_EVENT_END05_00", 7);
    if (hide == nullptr) {
        return;
    }
    DG_CHECK(hide->kind == NativeScriptKind::HideEnding);
    NativeScriptEffects fx;
    const CommandExecution result = fx.execute_command(*hide);
    DG_CHECK(result.outcome == CommandOutcome::Applied);
    expect_event_sequence(fx, {
        EffectEventKind::HideEndingReleasePendingRefs,
        EffectEventKind::HideEndingWidgetHidden,
    });
    DG_CHECK_EQ(fx.state().hidden_endings.size(), static_cast<std::size_t>(1));
    if (!fx.state().hidden_endings.empty()) {
        DG_CHECK_NEAR(fx.state().hidden_endings[0].fade_seconds,
                      0.30000001192092896, 1e-12);
        DG_CHECK_NEAR(fx.state().hidden_endings[0].keep_back_seconds,
                      0.699999988079071, 1e-12);
    }
    DG_CHECK_EQ(fx.state().hide_ending_widget_count, 1);
    DG_CHECK_EQ(fx.state().ending_cleanup_timer_count, 0);
    DG_CHECK(fx.state().shown_endings.empty());
}

DG_TEST(q8_event_scene_commands_in_nested_exports_are_callable_explicitly) {
    // EVENT_040_00/EVENT_070_00/EVENT_220_00/EVENT_000_00 StartMainGame
    // exports are outside the decoded execution-order chain.
    for (const char* script : {"CS_EVENT_040_00", "CS_EVENT_070_00",
                               "CS_EVENT_220_00", "CS_EVENT_000_00"}) {
        const ScriptEffectCommand* command = nullptr;
        for (const ScriptEffectCommand* candidate : commands_for_script(script, false)) {
            if (candidate->kind == NativeScriptKind::StartMainGame) {
                command = candidate;
                break;
            }
        }
        DG_CHECK(command != nullptr);
        if (command == nullptr) {
            continue;
        }
        DG_CHECK_EQ(command->exec_order, -1);
        NativeScriptEffects fx;
        DG_CHECK(fx.execute_command(*command).outcome == CommandOutcome::Applied);
        DG_CHECK(fx.state().in_game_phase);
        DG_CHECK(!fx.state().start_flag);  // EventScene absent -> default false
        expect_event_sequence(fx, {
            EffectEventKind::StartGamePhaseMainGameOverride,
            EffectEventKind::StartGamePhaseBase,
        });
    }
}

int main() { return run_gameplay_test_suite("dg_native_script_effects"); }
