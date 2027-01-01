// Pause menu controller implementation (task r23).
#include "dg/settings_ui/pause_menu_controller.hpp"

#include <string>

#include "dg/settings_ui/settings_ui_controller.hpp"
#include "dg/settings_ui/settings_ui_screens.hpp"
#include "loc_ui/loc_ui_runtime.h"

namespace dg {
namespace settings_ui {

PauseMenuController::PauseMenuController(dg::loc_ui::LocUiRuntime* loc) : loc_(loc) {}

PauseMenuController::~PauseMenuController() = default;

void PauseMenuController::set_loc(dg::loc_ui::LocUiRuntime* loc)
{
    loc_ = loc;
    if (screen_ready_) {
        relocalize();
    }
}

void PauseMenuController::set_settings_controller(SettingsUiController* settings)
{
    settings_ = settings;
    if (settings_ == nullptr) {
        settings_active_ = false;
    }
}

bool PauseMenuController::open()
{
    if (!load_screen_into(runtime_, kPauseMenuScreenId)) {
        return false;
    }
    screen_ready_ = true;
    open_ = true;
    confirm_open_ = false;
    settings_active_ = false;
    confirm_kind_ = PauseConfirmKind::None;
    confirm_return_focus_.clear();
    pending_action_ = PauseAction::None;
    pending_trick_list_request_ = false;
    runtime_.set_state("confirm_open", dg::ui::StateValue::make_bool(false));
    relocalize();
    runtime_.focus_path(pause_paths::kTrickListButton);
    return true;
}

void PauseMenuController::close()
{
    open_ = false;
    confirm_open_ = false;
    settings_active_ = false;
    confirm_kind_ = PauseConfirmKind::None;
    confirm_return_focus_.clear();
    pending_action_ = PauseAction::None;
    pending_trick_list_request_ = false;
    if (screen_ready_) {
        runtime_.clear_events();
        runtime_.clear_focus();
        runtime_.set_state("confirm_open", dg::ui::StateValue::make_bool(false));
    }
}

void PauseMenuController::set_status(const PauseStatus& status)
{
    status_ = status;
    if (screen_ready_) {
        refresh_status_values();
    }
}

void PauseMenuController::refresh_status_values()
{
    if (!screen_ready_) {
        return;
    }
    runtime_.set_text(pause_paths::kLevelValue, std::to_string(status_.level));
    runtime_.set_text(pause_paths::kMaxIntoxicationValue,
                      std::to_string(status_.max_intoxication));
    runtime_.set_text(pause_paths::kLivesValue, std::to_string(status_.lives));
    runtime_.set_text(pause_paths::kStartingHandValue, std::to_string(status_.starting_hand));
    runtime_.set_text(pause_paths::kMaxHandValue, std::to_string(status_.max_hand));
    runtime_.set_text(pause_paths::kSoulsValue, std::to_string(status_.souls));
    runtime_.set_state("show_trick_badge",
                       dg::ui::StateValue::make_bool(status_.show_trick_new_badge));
    runtime_.set_text(pause_paths::kTrickNewBadge,
                      localize_text(loc_, "SYS_05BTN_MNU.SYS_05BTN_MNU_030"));
}

void PauseMenuController::relocalize()
{
    if (!screen_ready_) {
        return;
    }
    runtime_.set_text(pause_paths::kTitle,
                      localize_text(loc_, "SYS_05BTN_MNU.SYS_05BTN_MNU_000"));
    runtime_.set_text(pause_paths::kTrickListLabel,
                      localize_text(loc_, "SYS_05BTN_MNU.SYS_05BTN_MNU_010"));
    runtime_.set_text(pause_paths::kSettingsLabel,
                      localize_text(loc_, "SYS_05BTN_MNU.SYS_05BTN_MNU_011"));
    runtime_.set_text(pause_paths::kTitleLabel,
                      localize_text(loc_, "SYS_05BTN_MNU.SYS_05BTN_MNU_012"));
    runtime_.set_text(pause_paths::kQuitLabel,
                      localize_text(loc_, "SYS_05BTN_MNU.SYS_05BTN_MNU_013"));
    runtime_.set_text(pause_paths::kBackLabel,
                      localize_text(loc_, "SYS_05BTN_MNU.SYS_05BTN_MNU_014"));

    runtime_.set_text(pause_paths::kLevelLabel,
                      localize_text(loc_, "SYS_05BTN_MNU.SYS_05BTN_MNU_015"));
    runtime_.set_text(pause_paths::kMaxIntoxicationLabel,
                      localize_text(loc_, "SYS_05BTN_MNU.SYS_05BTN_MNU_020"));
    runtime_.set_text(pause_paths::kLivesLabel,
                      localize_text(loc_, "SYS_05BTN_MNU.SYS_05BTN_MNU_021"));
    runtime_.set_text(pause_paths::kStartingHandLabel,
                      localize_text(loc_, "SYS_05BTN_MNU.SYS_05BTN_MNU_022"));
    runtime_.set_text(pause_paths::kMaxHandLabel,
                      localize_text(loc_, "SYS_05BTN_MNU.SYS_05BTN_MNU_023"));
    runtime_.set_text(pause_paths::kSoulsLabel,
                      localize_text(loc_, "SYS_05BTN_MNU.SYS_05BTN_MNU_024"));

    runtime_.set_text(pause_paths::kConfirmMessage, localize_text(loc_, confirm_message_key()));
    runtime_.set_text(pause_paths::kConfirmOkLabel,
                      localize_text(loc_, "SYS_05BTN_MNU.SYS_05BTN_MNU_060"));
    runtime_.set_text(pause_paths::kConfirmCancelLabel,
                      localize_text(loc_, "SYS_05BTN_MNU.SYS_05BTN_MNU_014"));

    refresh_status_values();
}

const char* PauseMenuController::confirm_message_key() const
{
    return confirm_kind_ == PauseConfirmKind::QuitGame
               ? "SYS_05BTN_MNU.SYS_05BTN_MNU_041"
               : "SYS_05BTN_MNU.SYS_05BTN_MNU_040";
}

bool PauseMenuController::focus_is_confirm_button() const
{
    const int focused = runtime_.focused();
    return focused >= 0 &&
           (focused == runtime_.find_node(pause_paths::kConfirmOkButton) ||
            focused == runtime_.find_node(pause_paths::kConfirmCancelButton));
}

void PauseMenuController::restore_confirm_focus()
{
    const std::string target =
        confirm_return_focus_.empty() ? std::string(pause_paths::kTitleButton)
                                      : confirm_return_focus_;
    if (!runtime_.focus_path(target)) {
        runtime_.focus_path(pause_paths::kTitleButton);
    }
}

bool PauseMenuController::request_confirm(PauseConfirmKind kind)
{
    if (!open_ || !screen_ready_ || kind == PauseConfirmKind::None) {
        return false;
    }
    if (runtime_.focused() >= 0) {
        confirm_return_focus_ =
            runtime_.model().nodes[static_cast<std::size_t>(runtime_.focused())].path;
    } else {
        confirm_return_focus_ = pause_paths::kTitleButton;
    }
    confirm_kind_ = kind;
    confirm_open_ = true;
    runtime_.set_state("confirm_open", dg::ui::StateValue::make_bool(true));
    runtime_.set_text(pause_paths::kConfirmMessage,
                      localize_text(loc_, confirm_message_key()));
    runtime_.focus_path(pause_paths::kConfirmCancelButton);
    return true;
}

bool PauseMenuController::cancel_confirm()
{
    if (!open_ || !confirm_open_) {
        return false;
    }
    confirm_open_ = false;
    confirm_kind_ = PauseConfirmKind::None;
    runtime_.set_state("confirm_open", dg::ui::StateValue::make_bool(false));
    runtime_.set_text(pause_paths::kConfirmMessage, localize_text(loc_, confirm_message_key()));
    restore_confirm_focus();
    return true;
}

bool PauseMenuController::confirm_ok()
{
    if (!open_ || !confirm_open_) {
        return false;
    }
    const PauseConfirmKind kind = confirm_kind_;
    confirm_open_ = false;
    confirm_kind_ = PauseConfirmKind::None;
    runtime_.set_state("confirm_open", dg::ui::StateValue::make_bool(false));
    if (kind == PauseConfirmKind::ReturnToTitle) {
        pending_action_ = PauseAction::ReturnToTitle;
    } else if (kind == PauseConfirmKind::QuitGame) {
        pending_action_ = PauseAction::QuitGame;
    }
    open_ = false;
    runtime_.clear_events();
    runtime_.clear_focus();
    return kind != PauseConfirmKind::None;
}

bool PauseMenuController::sync_embedded_settings()
{
    if (!settings_active_) {
        return false;
    }
    if (settings_ != nullptr && settings_->is_open()) {
        return false;
    }
    settings_active_ = false;
    if (open_ && screen_ready_) {
        relocalize();
        runtime_.focus_path(pause_paths::kSettingsButton);
    }
    return true;
}

bool PauseMenuController::focus_path(const std::string& path)
{
    sync_embedded_settings();
    if (!open_ || settings_active_) {
        return false;
    }
    return runtime_.focus_path(path);
}

bool PauseMenuController::move_focus(dg::ui::NavDirection direction)
{
    sync_embedded_settings();
    if (!open_ || !screen_ready_ || settings_active_) {
        return false;
    }
    if (confirm_open_ && !focus_is_confirm_button()) {
        runtime_.focus_path(pause_paths::kConfirmCancelButton);
    }
    const bool moved = runtime_.move_focus(direction);
    if (confirm_open_ && !focus_is_confirm_button()) {
        runtime_.focus_path(pause_paths::kConfirmCancelButton);
    }
    return moved;
}

bool PauseMenuController::activate_focused()
{
    sync_embedded_settings();
    if (!open_ || !screen_ready_ || settings_active_) {
        return false;
    }
    const bool activated = runtime_.activate();
    if (activated) {
        process_actions();
    }
    return activated;
}

bool PauseMenuController::activate_path(const std::string& path)
{
    sync_embedded_settings();
    if (!open_ || !screen_ready_ || settings_active_) {
        return false;
    }
    if (!runtime_.focus_path(path)) {
        return false;
    }
    return activate_focused();
}

bool PauseMenuController::process_actions()
{
    sync_embedded_settings();
    if (!open_ || !screen_ready_ || settings_active_) {
        return false;
    }
    const std::vector<std::string> actions = runtime_.actions();
    runtime_.clear_events();
    bool handled = false;
    for (const std::string& action : actions) {
        if (handle_action(action)) {
            handled = true;
        }
        if (!open_ || settings_active_) {
            break;
        }
    }
    return handled;
}

bool PauseMenuController::handle_action(const std::string& action)
{
    if (action == "pause.trick_list") {
        pending_trick_list_request_ = true;
        return true;
    }
    if (action == "pause.settings") {
        if (settings_ != nullptr) {
            if (!settings_->is_open()) {
                std::string error;
                settings_->open(&error);
            }
            if (settings_->is_open()) {
                settings_active_ = true;
                runtime_.clear_events();
            }
        }
        return true;
    }
    if (action == "pause.title") {
        return request_confirm(PauseConfirmKind::ReturnToTitle);
    }
    if (action == "pause.quit") {
        return request_confirm(PauseConfirmKind::QuitGame);
    }
    if (action == "pause.back") {
        pending_action_ = PauseAction::Resume;
        open_ = false;
        return true;
    }
    if (action == "pause.confirm_ok") {
        return confirm_ok();
    }
    if (action == "pause.confirm_cancel") {
        return cancel_confirm();
    }
    return false;
}

PauseAction PauseMenuController::take_action()
{
    const PauseAction action = pending_action_;
    pending_action_ = PauseAction::None;
    return action;
}

bool PauseMenuController::take_trick_list_request()
{
    const bool requested = pending_trick_list_request_;
    pending_trick_list_request_ = false;
    return requested;
}

void PauseMenuController::clear_pending_requests()
{
    pending_action_ = PauseAction::None;
    pending_trick_list_request_ = false;
}

}  // namespace settings_ui
}  // namespace dg
