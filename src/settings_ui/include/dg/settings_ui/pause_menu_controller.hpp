// Pause menu controller over the isolated "pause_menu" screen definition
// (task r23).
//
// The pause screen mirrors the evidenced WB_GameMenu layout: title MENU,
// status panel (level, max intoxication, lives, starting/max hand, souls),
// TrickList / Settings / Title / Quit / Back buttons, a NEW badge state and a
// confirmation overlay for Return to Title / Quit (default focus Back, never
// OK). Host requests (TrickList, Resume, ReturnToTitle, QuitGame) are exposed
// as explicit pending actions; the host owns WB_TrickList and scene changes.
//
// The Settings button delegates to an optional SettingsUiController bound via
// set_settings_controller(). While the embedded settings screen is open,
// settings_active() is true; call sync_embedded_settings() each frame so the
// pause screen re-localizes when settings closes (for example after a
// language change) and restores focus to SettingsButton.
#pragma once

#include <string>

#include "ui/runtime/ui_screen_runtime.h"

namespace dg {
namespace loc_ui {
class LocUiRuntime;
}
}  // namespace dg

namespace dg {
namespace settings_ui {

class SettingsUiController;

enum class PauseAction {
    None,
    Resume,
    ReturnToTitle,
    QuitGame,
};

enum class PauseConfirmKind {
    None,
    ReturnToTitle,
    QuitGame,
};

struct PauseStatus {
    int level = 1;
    int max_intoxication = 0;
    int lives = 0;
    int starting_hand = 0;
    int max_hand = 0;
    int souls = 0;
    bool show_trick_new_badge = false;
};

class PauseMenuController {
 public:
    explicit PauseMenuController(dg::loc_ui::LocUiRuntime* loc = nullptr);
    ~PauseMenuController();

    PauseMenuController(const PauseMenuController&) = delete;
    PauseMenuController& operator=(const PauseMenuController&) = delete;

    void set_loc(dg::loc_ui::LocUiRuntime* loc);
    void set_settings_controller(SettingsUiController* settings);
    SettingsUiController* settings_controller() const { return settings_; }

    // Loads the pause_menu screen definition and resets transient state.
    bool open();
    void close();
    bool is_open() const { return open_; }
    bool is_screen_ready() const { return screen_ready_; }
    bool confirm_open() const { return confirm_open_; }
    PauseConfirmKind confirm_kind() const { return confirm_kind_; }

    // ---- Status panel -----------------------------------------------------
    void set_status(const PauseStatus& status);
    const PauseStatus& status() const { return status_; }

    // ---- Input / navigation ----------------------------------------------
    bool move_focus(dg::ui::NavDirection direction);
    bool focus_path(const std::string& path);
    bool activate_focused();
    bool activate_path(const std::string& path);
    // Pumps recorded ScreenRuntime actions ("pause.settings", "pause.title",
    // "pause.confirm_ok", ...), clears runtime events and returns true when at
    // least one action was recognised. No-op while the embedded settings
    // screen is active.
    bool process_actions();

    // ---- Confirmation flow -----------------------------------------------
    // Opens the confirmation overlay; default focus is Cancel (Back).
    bool request_confirm(PauseConfirmKind kind);
    bool cancel_confirm();
    // Confirms the pending action, records it in pending_action(), closes the
    // confirmation overlay and the pause screen.
    bool confirm_ok();

    // ---- Embedded settings screen ----------------------------------------
    bool settings_active() const { return settings_active_; }
    // Returns true when the embedded settings screen has just closed and the
    // pause screen was refreshed (re-localized + focus on SettingsButton).
    bool sync_embedded_settings();

    // ---- Host requests ----------------------------------------------------
    PauseAction pending_action() const { return pending_action_; }
    PauseAction take_action();
    bool has_pending_trick_list_request() const { return pending_trick_list_request_; }
    bool take_trick_list_request();
    void clear_pending_requests();

    // ---- Presentation -----------------------------------------------------
    // Re-applies localized labels/messages, NEW badge state and status values.
    void relocalize();
    void refresh_status_values();

    dg::ui::ScreenRuntime& runtime() { return runtime_; }
    const dg::ui::ScreenRuntime& runtime() const { return runtime_; }

 private:
    bool handle_action(const std::string& action);
    bool focus_is_confirm_button() const;
    void restore_confirm_focus();
    const char* confirm_message_key() const;

    dg::loc_ui::LocUiRuntime* loc_ = nullptr;
    SettingsUiController* settings_ = nullptr;
    dg::ui::ScreenRuntime runtime_;
    bool screen_ready_ = false;
    bool open_ = false;
    bool confirm_open_ = false;
    bool settings_active_ = false;
    PauseConfirmKind confirm_kind_ = PauseConfirmKind::None;
    std::string confirm_return_focus_;
    PauseStatus status_;
    PauseAction pending_action_ = PauseAction::None;
    bool pending_trick_list_request_ = false;
};

}  // namespace settings_ui
}  // namespace dg
