// Host unit tests for the p05 Q6 WB_GameMenu native flow (game_menu_flow).
//
// Every expectation is derived from analysis/gameplay/bar_state_machine_recovered.json
// questions.Q6 / native_functions (WB_GameMenu + BCS_GameMenuWidget) and the
// cooked WB_GameMenu layout defaults/message text keys.  No engine code runs.
#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/game_menu_flow.h"
#include "gameplay_test_runner.h"
#include "test_harness.h"

using namespace dg::gameplay::menu;

namespace {

bool has_only_action(const GameMenuFlow& flow, ActionKind kind) {
    return flow.actions().size() == 1 && flow.actions()[0].kind == kind;
}

void confirm_with_title_level(GameMenuFlow& flow, const std::string& level) {
    flow.set_title_level_name(level);
    DG_CHECK(flow.press_title());
    flow.on_dialog_result(true);
    DG_CHECK(flow.state().deferred_pending);
}

}  // namespace

DG_TEST(q6_bindings_and_evidence_constants_match_p05) {
    DG_CHECK_EQ(kButtonBindings.size(), static_cast<std::size_t>(5));
    const struct {
        MenuButton button;
        const char* name;
        const char* slot;
        std::uint64_t va;
        const char* path;
        const char* key;
    } expected[] = {
        {MenuButton::TrickList, "TrickListButton", "+0x610", 0x144e60d70ull,
         "Root/PanelOverlay/Content/MenuButtons/TrickListButton", "SYS_05BTN_MNU_010"},
        {MenuButton::Setting, "SettingButton", "+0x618", 0x144e60ce0ull,
         "Root/PanelOverlay/Content/MenuButtons/SettingButton", "SYS_05BTN_MNU_011"},
        {MenuButton::Title, "TitleButton", "+0x620", 0x144e617d0ull,
         "Root/PanelOverlay/Content/MenuButtons/TitleButton", "SYS_05BTN_MNU_012"},
        {MenuButton::Quit, "QuitButton", "+0x628", 0x144e617b0ull,
         "Root/PanelOverlay/Content/MenuButtons/QuitButton", "SYS_05BTN_MNU_013"},
        {MenuButton::Back, "BackButton", "+0x630", 0x144e5fc80ull,
         "Root/PanelOverlay/Content/BackButton", "SYS_05BTN_MNU_014"},
    };
    for (std::size_t i = 0; i < kButtonBindings.size(); ++i) {
        const ButtonBinding& b = kButtonBindings[i];
        DG_CHECK(b.button == expected[i].button);
        DG_CHECK_EQ(std::string(b.name), std::string(expected[i].name));
        DG_CHECK_EQ(std::string(b.slot_offset), std::string(expected[i].slot));
        DG_CHECK_EQ(b.handler_va, expected[i].va);
        DG_CHECK_EQ(std::string(b.widget_path), std::string(expected[i].path));
        DG_CHECK_EQ(std::string(b.text_key), std::string(expected[i].key));
        const ButtonBinding* found = find_button_binding(b.button);
        DG_CHECK(found != nullptr);
        if (found != nullptr) {
            DG_CHECK_EQ(found->handler_va, b.handler_va);
        }
    }
    DG_CHECK(is_q6_button(MenuButton::Title));
    DG_CHECK(is_q6_button(MenuButton::Quit));
    DG_CHECK(is_q6_button(MenuButton::Back));
    DG_CHECK(!is_q6_button(MenuButton::TrickList));
    DG_CHECK(!is_q6_button(MenuButton::Setting));

    DG_CHECK_EQ(native::kWidgetClassCtorVa, 0x144e5e450ull);
    DG_CHECK_EQ(native::kWidgetVtableVa, 0x147903f68ull);
    DG_CHECK_EQ(native::kOnWidgetInitializedVa, 0x144e60760ull);
    DG_CHECK_EQ(native::kOpenConfirmDialogVa, 0x144e60b70ull);
    DG_CHECK_EQ(native::kOnConfirmDialogResultVa, 0x144e60190ull);
    DG_CHECK_EQ(native::kDeferredConfirmExecuteVa, 0x144e5e7e0ull);
    DG_CHECK_EQ(native::kHandleOutAnimationFinishedVa, 0x144e60320ull);
    DG_CHECK_EQ(native::kFieldConfirmMode, 0x6c8ull);
    DG_CHECK_EQ(native::kFieldDialogInProgress, 0x6c9ull);
    DG_CHECK_EQ(native::kFieldOutAnimation, 0x6caull);
    DG_CHECK_EQ(native::kFieldConfirmTitleMessage, 0x698ull);
    DG_CHECK_EQ(native::kFieldConfirmQuitMessage, 0x6a8ull);
    DG_CHECK_EQ(native::kFieldQuitPrepFname, 0x658ull);
    DG_CHECK_EQ(native::kFieldQuitTransitionWidgetClass, 0x660ull);
    DG_CHECK_EQ(native::kConfirmDialogZOrder, 120);
    DG_CHECK_EQ(native::kQuitTransitionZOrder, 3);
    DG_CHECK_EQ(std::string(native::kConfirmTitleMessageKey), std::string("SYS_05BTN_MNU_040"));
    DG_CHECK_EQ(std::string(native::kConfirmQuitMessageKey), std::string("SYS_05BTN_MNU_041"));
    DG_CHECK_EQ(std::string(native::kTitleButtonTextKey), std::string("SYS_05BTN_MNU_012"));
    DG_CHECK_EQ(std::string(native::kQuitButtonTextKey), std::string("SYS_05BTN_MNU_013"));
    DG_CHECK_EQ(std::string(native::kGameOverTitleTextKey), std::string("SYS_05BTN_END_000"));
    DG_CHECK_EQ(std::string(native::kFromMenuOption), std::string("From=Menu?"));
    DG_CHECK_EQ(std::string(native::kQuitConsoleCommand), std::string("quit"));
    DG_CHECK_EQ(std::string(native::kConfirmDialogClass), std::string("WB_Setting_Confirm_C"));
    DG_CHECK_EQ(std::string(native::kQuitScriptName), std::string("CS_Menu_Exit"));

    DG_CHECK_EQ(std::string(action_kind_name(ActionKind::OpenLevel)), std::string("OpenLevel"));
    DG_CHECK_EQ(std::string(confirm_mode_name(ConfirmMode::Quit)), std::string("Quit"));
    DG_CHECK_EQ(std::string(menu_button_name(MenuButton::Back)), std::string("BackButton"));
}

DG_TEST(q6_title_and_quit_buttons_open_confirm_dialog_with_layout_messages) {
    GameMenuFlow title_flow;
    DG_CHECK(title_flow.press_button(MenuButton::Title));
    DG_CHECK(has_only_action(title_flow, ActionKind::ShowConfirmDialog));
    DG_CHECK(title_flow.state().confirm_mode == ConfirmMode::Title);
    DG_CHECK(!title_flow.state().dialog_in_progress);
    const GameMenuAction& title_dialog = title_flow.actions()[0];
    DG_CHECK(title_dialog.mode == ConfirmMode::Title);
    DG_CHECK_EQ(title_dialog.text_key, std::string("SYS_05BTN_MNU_040"));
    DG_CHECK_EQ(title_dialog.z_order, 120);

    GameMenuFlow quit_flow;
    DG_CHECK(quit_flow.press_button(MenuButton::Quit));
    DG_CHECK(has_only_action(quit_flow, ActionKind::ShowConfirmDialog));
    DG_CHECK(quit_flow.state().confirm_mode == ConfirmMode::Quit);
    const GameMenuAction& quit_dialog = quit_flow.actions()[0];
    DG_CHECK(quit_dialog.mode == ConfirmMode::Quit);
    DG_CHECK_EQ(quit_dialog.text_key, std::string("SYS_05BTN_MNU_041"));
    DG_CHECK_EQ(quit_dialog.z_order, 120);

    // TrickList / Setting handlers belong to other recovered slices.
    GameMenuFlow other_flow;
    DG_CHECK(!other_flow.press_button(MenuButton::TrickList));
    DG_CHECK(!other_flow.press_button(MenuButton::Setting));
    DG_CHECK(other_flow.actions().empty());
    DG_CHECK(other_flow.state().confirm_mode == ConfirmMode::None);
}

DG_TEST(q6_confirm_dialog_guard_checks_out_animation_and_in_progress) {
    // OpenConfirmDialog returns while [0x6c9] dialog in progress.
    GameMenuFlow flow;
    DG_CHECK(flow.press_quit());
    flow.on_dialog_result(true);
    DG_CHECK(flow.state().dialog_in_progress);
    flow.clear_actions();
    DG_CHECK(!flow.press_title());
    DG_CHECK(!flow.press_quit());
    DG_CHECK(flow.actions().empty());

    // OpenConfirmDialog returns while [0x6ca] out animation is set.
    GameMenuConfig cfg;
    cfg.has_exit_animation = true;
    GameMenuFlow anim_flow(cfg);
    DG_CHECK(anim_flow.press_back());
    DG_CHECK(anim_flow.state().out_animation);
    anim_flow.clear_actions();
    DG_CHECK(!anim_flow.press_title());
    DG_CHECK(!anim_flow.press_quit());
    DG_CHECK(anim_flow.actions().empty());
}

DG_TEST(q6_cancel_resets_mode_and_does_not_schedule) {
    GameMenuFlow flow;
    DG_CHECK(flow.press_title());
    flow.clear_actions();
    flow.on_dialog_result(false);
    DG_CHECK(flow.state().confirm_mode == ConfirmMode::None);
    DG_CHECK(!flow.state().dialog_in_progress);
    DG_CHECK(!flow.state().deferred_pending);
    DG_CHECK(flow.actions().empty());
    // No mode -> a stray confirm callback is ignored.
    flow.on_dialog_result(true);
    DG_CHECK(!flow.state().dialog_in_progress);
    DG_CHECK(!flow.state().deferred_pending);
    DG_CHECK(flow.actions().empty());
    // Dialog can be opened again after cancel.
    DG_CHECK(flow.press_quit());
    DG_CHECK(flow.state().confirm_mode == ConfirmMode::Quit);
}

DG_TEST(q6_confirm_schedules_deferred_once_and_ignores_duplicates) {
    GameMenuFlow flow;
    DG_CHECK(flow.press_quit());
    flow.clear_actions();
    flow.on_dialog_result(true);
    DG_CHECK(flow.state().dialog_in_progress);
    DG_CHECK(flow.state().deferred_pending);
    DG_CHECK(flow.state().deferred_mode == ConfirmMode::Quit);
    DG_CHECK(has_only_action(flow, ActionKind::ScheduleDeferredConfirm));
    DG_CHECK(flow.actions()[0].mode == ConfirmMode::Quit);

    // Duplicate confirm while [0x6c9]!=0 returns without scheduling or mode change.
    flow.on_dialog_result(true);
    DG_CHECK_EQ(flow.actions().size(), static_cast<std::size_t>(1));
    DG_CHECK(flow.state().deferred_mode == ConfirmMode::Quit);

    // Deferred callback is one-shot.
    DG_CHECK(flow.execute_deferred_confirm());
    DG_CHECK(!flow.state().deferred_pending);
    DG_CHECK(flow.state().deferred_executed);
    flow.clear_actions();
    DG_CHECK(!flow.execute_deferred_confirm());
    DG_CHECK(flow.actions().empty());
}

DG_TEST(q6_title_confirm_appends_from_menu_only_for_nonempty_level) {
    GameMenuFlow flow;
    confirm_with_title_level(flow, "/Game/Bacchus/Maps/Boot.Boot");
    flow.clear_actions();
    DG_CHECK(flow.execute_deferred_confirm());
    DG_CHECK(has_only_action(flow, ActionKind::OpenLevel));
    const GameMenuAction& travel = flow.actions()[0];
    DG_CHECK_EQ(travel.level_name, std::string("/Game/Bacchus/Maps/Boot.Boot"));
    DG_CHECK_EQ(travel.options, std::string("From=Menu?"));
    DG_CHECK(travel.absolute);
    DG_CHECK(flow.state().title_travel_requested);
    DG_CHECK(!flow.state().close_requested);
    DG_CHECK(!flow.state().console_quit_requested);

    GameMenuFlow empty_level_flow;
    confirm_with_title_level(empty_level_flow, "");
    empty_level_flow.clear_actions();
    DG_CHECK(empty_level_flow.execute_deferred_confirm());
    DG_CHECK(has_only_action(empty_level_flow, ActionKind::OpenLevel));
    DG_CHECK_EQ(empty_level_flow.actions()[0].level_name, std::string(""));
    DG_CHECK_EQ(empty_level_flow.actions()[0].options, std::string(""));
    DG_CHECK(empty_level_flow.actions()[0].absolute);
    DG_CHECK(empty_level_flow.state().title_travel_requested);
}

DG_TEST(q6_quit_confirm_with_prep_emits_cue_transition_close_console_in_order) {
    GameMenuFlow flow;
    DG_CHECK(flow.press_quit());
    flow.on_dialog_result(true);
    flow.clear_actions();
    DG_CHECK(flow.execute_deferred_confirm());
    DG_CHECK_EQ(flow.actions().size(), static_cast<std::size_t>(4));
    DG_CHECK(flow.actions()[0].kind == ActionKind::PlayMenuCue);
    DG_CHECK_EQ(flow.actions()[0].cue_key, std::string("Q"));
    DG_CHECK(flow.actions()[1].kind == ActionKind::CreateQuitTransitionWidget);
    DG_CHECK_EQ(flow.actions()[1].z_order, 3);
    DG_CHECK(flow.actions()[2].kind == ActionKind::RequestClose);
    DG_CHECK_EQ(flow.actions()[2].close_arg0, 1);
    DG_CHECK_EQ(flow.actions()[2].close_arg1, 0);
    DG_CHECK(flow.actions()[3].kind == ActionKind::ExecuteConsoleCommand);
    DG_CHECK_EQ(flow.actions()[3].command, std::string("quit"));
    DG_CHECK(flow.state().close_requested);
    DG_CHECK(flow.state().console_quit_requested);
    DG_CHECK(!flow.state().title_travel_requested);

    // Missing [0x660] transition widget class: cue + close + quit only.
    GameMenuConfig no_transition_cfg;
    no_transition_cfg.has_quit_transition_widget_class = false;
    GameMenuFlow no_transition(no_transition_cfg);
    DG_CHECK(no_transition.press_quit());
    no_transition.on_dialog_result(true);
    no_transition.clear_actions();
    DG_CHECK(no_transition.execute_deferred_confirm());
    DG_CHECK_EQ(no_transition.actions().size(), static_cast<std::size_t>(3));
    DG_CHECK(no_transition.actions()[0].kind == ActionKind::PlayMenuCue);
    DG_CHECK(no_transition.actions()[1].kind == ActionKind::RequestClose);
    DG_CHECK(no_transition.actions()[2].kind == ActionKind::ExecuteConsoleCommand);

    // Missing [0x658] prep entry: no cue/transition, close + quit remain.
    GameMenuConfig no_prep_cfg;
    no_prep_cfg.has_quit_prep_fname = false;
    no_prep_cfg.has_quit_transition_widget_class = true;
    GameMenuFlow no_prep(no_prep_cfg);
    DG_CHECK(no_prep.press_quit());
    no_prep.on_dialog_result(true);
    no_prep.clear_actions();
    DG_CHECK(no_prep.execute_deferred_confirm());
    DG_CHECK_EQ(no_prep.actions().size(), static_cast<std::size_t>(2));
    DG_CHECK(no_prep.actions()[0].kind == ActionKind::RequestClose);
    DG_CHECK_EQ(no_prep.actions()[0].close_arg0, 1);
    DG_CHECK(no_prep.actions()[1].kind == ActionKind::ExecuteConsoleCommand);
    DG_CHECK_EQ(no_prep.actions()[1].command, std::string("quit"));
}

DG_TEST(q6_destroyed_weak_pointer_cancels_deferred_callback) {
    GameMenuFlow flow;
    confirm_with_title_level(flow, "Boot");
    flow.clear_actions();
    flow.set_destroyed(true);
    DG_CHECK(!flow.execute_deferred_confirm());
    DG_CHECK(!flow.state().deferred_pending);
    DG_CHECK(!flow.state().deferred_executed);
    DG_CHECK(!flow.state().title_travel_requested);
    DG_CHECK(!flow.state().close_requested);
    DG_CHECK(flow.actions().empty());
}

DG_TEST(q6_back_without_exit_animation_closes_immediately_after_cue) {
    GameMenuConfig cfg;
    cfg.has_exit_animation = false;
    GameMenuFlow flow(cfg);
    DG_CHECK(flow.press_back());
    DG_CHECK_EQ(flow.actions().size(), static_cast<std::size_t>(2));
    DG_CHECK(flow.actions()[0].kind == ActionKind::PlayMenuCue);
    DG_CHECK_EQ(flow.actions()[0].cue_key, std::string("C"));
    DG_CHECK(flow.actions()[1].kind == ActionKind::RequestClose);
    DG_CHECK_EQ(flow.actions()[1].close_arg0, 0);
    DG_CHECK_EQ(flow.actions()[1].close_arg1, 0);
    DG_CHECK(flow.state().close_requested);
    DG_CHECK(!flow.state().out_animation);
}

DG_TEST(q6_back_guard_emits_cue_but_does_not_close_when_dialog_in_progress) {
    GameMenuFlow flow;
    DG_CHECK(flow.press_title());
    flow.on_dialog_result(true);
    flow.clear_actions();
    DG_CHECK(!flow.press_back());
    DG_CHECK(has_only_action(flow, ActionKind::PlayMenuCue));
    DG_CHECK_EQ(flow.actions()[0].cue_key, std::string("C"));
    DG_CHECK(!flow.state().out_animation);
    DG_CHECK(!flow.state().close_requested);
}

DG_TEST(q6_back_stops_entry_animation_then_handle_out_finished_closes) {
    GameMenuConfig cfg;
    cfg.has_exit_animation = true;
    cfg.entry_animation_playing = true;
    GameMenuFlow flow(cfg);
    DG_CHECK(flow.press_back());
    DG_CHECK_EQ(flow.actions().size(), static_cast<std::size_t>(3));
    DG_CHECK(flow.actions()[0].kind == ActionKind::PlayMenuCue);
    DG_CHECK_EQ(flow.actions()[0].cue_key, std::string("C"));
    DG_CHECK(flow.actions()[1].kind == ActionKind::StopEntryAnimation);
    DG_CHECK(flow.actions()[2].kind == ActionKind::PlayExitAnimation);
    DG_CHECK(flow.state().out_animation);
    DG_CHECK(!flow.state().entry_animation_playing);
    DG_CHECK(!flow.state().close_requested);

    // A repeated Back press while out-anim is set only emits the wedge cue.
    flow.clear_actions();
    DG_CHECK(!flow.press_back());
    DG_CHECK(has_only_action(flow, ActionKind::PlayMenuCue));
    DG_CHECK(!flow.state().close_requested);

    // HandleOutAnimationFinished 0x144e60320 closes with (0, 0).
    flow.clear_actions();
    DG_CHECK(flow.handle_out_animation_finished());
    DG_CHECK(has_only_action(flow, ActionKind::RequestClose));
    DG_CHECK_EQ(flow.actions()[0].close_arg0, 0);
    DG_CHECK_EQ(flow.actions()[0].close_arg1, 0);
    DG_CHECK(flow.state().close_requested);
}

DG_TEST(q6_handle_out_animation_finished_without_out_anim_is_noop) {
    GameMenuFlow flow;
    DG_CHECK(!flow.handle_out_animation_finished());
    DG_CHECK(flow.actions().empty());
    DG_CHECK(!flow.state().close_requested);
}

int main() { return run_gameplay_test_suite("dg_game_menu_flow"); }
