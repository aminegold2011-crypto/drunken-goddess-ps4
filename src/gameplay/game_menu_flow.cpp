// Drunken Goddess Reflux PS4 port - WB_GameMenu native flow (p05 Q6).
// See game_menu_flow.h for the recovered evidence and API contract.
#include "gameplay/game_menu_flow.h"

#include <utility>

namespace dg::gameplay::menu {

const char* action_kind_name(ActionKind kind) {
    switch (kind) {
        case ActionKind::ShowConfirmDialog:
            return "ShowConfirmDialog";
        case ActionKind::ScheduleDeferredConfirm:
            return "ScheduleDeferredConfirm";
        case ActionKind::PlayMenuCue:
            return "PlayMenuCue";
        case ActionKind::CreateQuitTransitionWidget:
            return "CreateQuitTransitionWidget";
        case ActionKind::RequestClose:
            return "RequestClose";
        case ActionKind::ExecuteConsoleCommand:
            return "ExecuteConsoleCommand";
        case ActionKind::OpenLevel:
            return "OpenLevel";
        case ActionKind::StopEntryAnimation:
            return "StopEntryAnimation";
        case ActionKind::PlayExitAnimation:
            return "PlayExitAnimation";
    }
    return "Unknown";
}

const char* confirm_mode_name(ConfirmMode mode) {
    switch (mode) {
        case ConfirmMode::None:
            return "None";
        case ConfirmMode::Title:
            return "Title";
        case ConfirmMode::Quit:
            return "Quit";
    }
    return "Unknown";
}

const char* menu_button_name(MenuButton button) {
    switch (button) {
        case MenuButton::TrickList:
            return "TrickListButton";
        case MenuButton::Setting:
            return "SettingButton";
        case MenuButton::Title:
            return "TitleButton";
        case MenuButton::Quit:
            return "QuitButton";
        case MenuButton::Back:
            return "BackButton";
    }
    return "Unknown";
}

bool is_q6_button(MenuButton button) {
    return button == MenuButton::Title || button == MenuButton::Quit ||
           button == MenuButton::Back;
}

const ButtonBinding* find_button_binding(MenuButton button) {
    for (const ButtonBinding& binding : kButtonBindings) {
        if (binding.button == button) {
            return &binding;
        }
    }
    return nullptr;
}

GameMenuFlow::GameMenuFlow(GameMenuConfig config) : config_(std::move(config)) {
    state_.entry_animation_playing = config_.entry_animation_playing;
}

void GameMenuFlow::emit(GameMenuAction action) { actions_.push_back(std::move(action)); }

bool GameMenuFlow::open_confirm_dialog(ConfirmMode mode, const char* message_key) {
    // OpenConfirmDialog 0x144e60b70: if [0x6ca] out-anim or [0x6c9] in-progress:
    // return.  Otherwise creates ConfirmDialogClass [0x650], sets [0x6c8]=mode,
    // applies message text (0x144e7b100) and adds the dialog at Z=120.
    if (state_.out_animation || state_.dialog_in_progress) {
        return false;
    }
    if (mode == ConfirmMode::None) {
        return false;
    }
    state_.confirm_mode = mode;
    GameMenuAction action;
    action.kind = ActionKind::ShowConfirmDialog;
    action.mode = mode;
    action.text_key = message_key != nullptr ? message_key : "";
    action.z_order = native::kConfirmDialogZOrder;
    emit(std::move(action));
    return true;
}

bool GameMenuFlow::press_title() {
    // TitleButton 0x144e617d0: if [this+0x6ca]==0 call OpenConfirmDialog(
    // this, mode=1, &this[0x698] ConfirmTitleMessage).
    if (state_.out_animation) {
        return false;
    }
    return open_confirm_dialog(ConfirmMode::Title, native::kConfirmTitleMessageKey);
}

bool GameMenuFlow::press_quit() {
    // QuitButton 0x144e617b0: if [this+0x6ca]==0 call OpenConfirmDialog(
    // this, mode=2, &this[0x6a8] ConfirmQuitMessage).
    if (state_.out_animation) {
        return false;
    }
    return open_confirm_dialog(ConfirmMode::Quit, native::kConfirmQuitMessageKey);
}

bool GameMenuFlow::press_back() {
    // BackButton 0x144e5fc80 starts with 0x144dbdc30(this) then
    // 0x144dbc940(ctrl, "C") before the [0x6c9]/[0x6ca] guard.
    GameMenuAction cue;
    cue.kind = ActionKind::PlayMenuCue;
    cue.cue_key = native::kBackCueKey;
    emit(std::move(cue));

    if (state_.dialog_in_progress || state_.out_animation) {
        return false;
    }
    if (!config_.has_exit_animation) {
        // No [this+0x568] exit animation: close immediately with (0, 0).
        GameMenuAction close;
        close.kind = ActionKind::RequestClose;
        close.close_arg0 = 0;
        close.close_arg1 = 0;
        emit(std::move(close));
        state_.close_requested = true;
        return true;
    }

    // [this+0x6ca] = 1; stop [0x560] entry animation if playing; play [0x568]
    // exit animation (0x143dd7730).  Completion closes via 0x144e60320.
    state_.out_animation = true;
    if (state_.entry_animation_playing) {
        state_.entry_animation_playing = false;
        GameMenuAction stop;
        stop.kind = ActionKind::StopEntryAnimation;
        emit(std::move(stop));
    }
    GameMenuAction play;
    play.kind = ActionKind::PlayExitAnimation;
    emit(std::move(play));
    return true;
}

bool GameMenuFlow::press_button(MenuButton button) {
    switch (button) {
        case MenuButton::Title:
            return press_title();
        case MenuButton::Quit:
            return press_quit();
        case MenuButton::Back:
            return press_back();
        case MenuButton::TrickList:
        case MenuButton::Setting:
            // Recovered handlers exist (0x144e60d70 / 0x144e60ce0) but are
            // outside this Q6 slice; callers must not treat false as a native
            // no-op for those buttons.
            return false;
    }
    return false;
}

void GameMenuFlow::on_dialog_result(bool confirmed) {
    // OnConfirmDialogResult 0x144e60190: rcx=this, dl=confirmed.
    if (!confirmed) {
        state_.confirm_mode = ConfirmMode::None;  // [0x6c8] = 0; return
        return;
    }
    if (state_.dialog_in_progress || state_.confirm_mode == ConfirmMode::None) {
        return;
    }
    state_.dialog_in_progress = true;  // [0x6c9] = 1
    state_.deferred_pending = true;
    state_.deferred_mode = state_.confirm_mode;  // callback holds weakptr+id+mode byte
    GameMenuAction action;
    action.kind = ActionKind::ScheduleDeferredConfirm;
    action.mode = state_.deferred_mode;
    emit(std::move(action));
}

bool GameMenuFlow::execute_deferred_confirm() {
    // DeferredConfirmExecute 0x144e5e7e0: resolve weak pointer; mode = byte
    // [callback+8].  If the weak pointer no longer resolves, nothing happens.
    if (!state_.deferred_pending) {
        return false;
    }
    const ConfirmMode mode = state_.deferred_mode;
    state_.deferred_pending = false;
    if (config_.destroyed) {
        return false;
    }
    if (mode == ConfirmMode::Quit) {
        // Optional quit-prep via [0x658]/[0x660]: 0x144e3bee0(this,1),
        // 0x144dbdc30(this), 0x144dbc940(ctrl,"Q"); then if [0x660] widget class
        // valid create widget and show it at Z=3.
        if (config_.has_quit_prep_fname) {
            GameMenuAction cue;
            cue.kind = ActionKind::PlayMenuCue;
            cue.cue_key = native::kQuitCueKey;
            emit(std::move(cue));
            if (config_.has_quit_transition_widget_class) {
                GameMenuAction transition;
                transition.kind = ActionKind::CreateQuitTransitionWidget;
                transition.z_order = native::kQuitTransitionZOrder;
                emit(std::move(transition));
            }
        }
        // Common close vcall [vtable+0x5c8](this, 1, 0), then console command
        // 0x142978a40(player, 0, 0) -> "quit" (args 0,0 select base "quit").
        GameMenuAction close;
        close.kind = ActionKind::RequestClose;
        close.close_arg0 = 1;
        close.close_arg1 = 0;
        emit(std::move(close));
        state_.close_requested = true;

        GameMenuAction quit;
        quit.kind = ActionKind::ExecuteConsoleCommand;
        quit.command = native::kQuitConsoleCommand;
        emit(std::move(quit));
        state_.console_quit_requested = true;
        state_.deferred_executed = true;
        return true;
    }
    if (mode == ConfirmMode::Title) {
        // Resolve level name via 0x144cec630(0)->[0x118]; the provider is
        // supplied by the adapter.  If non-empty append "From=Menu?" option and
        // call 0x142892ed0(player, level, b=1, options).
        const std::string& level = config_.title_level_name;
        GameMenuAction travel;
        travel.kind = ActionKind::OpenLevel;
        travel.level_name = level;
        travel.absolute = true;  // native argument b=1
        if (!level.empty()) {
            travel.options = native::kFromMenuOption;
        }
        emit(std::move(travel));
        state_.title_travel_requested = true;
        state_.deferred_executed = true;
        return true;
    }
    return false;
}

bool GameMenuFlow::handle_out_animation_finished() {
    // HandleOutAnimationFinished 0x144e60320: if [this+0x6ca] != 0 call
    // [vtable+0x5c8](this, 0, 0).
    if (!state_.out_animation) {
        return false;
    }
    GameMenuAction close;
    close.kind = ActionKind::RequestClose;
    close.close_arg0 = 0;
    close.close_arg1 = 0;
    emit(std::move(close));
    state_.close_requested = true;
    return true;
}

void GameMenuFlow::set_entry_animation_playing(bool playing) {
    config_.entry_animation_playing = playing;
    state_.entry_animation_playing = playing;
}

void GameMenuFlow::set_destroyed(bool destroyed) { config_.destroyed = destroyed; }

void GameMenuFlow::set_title_level_name(std::string level_name) {
    config_.title_level_name = std::move(level_name);
}

}  // namespace dg::gameplay::menu
