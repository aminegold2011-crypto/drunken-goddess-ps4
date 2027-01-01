// Settings screen controller bridging the headless UI runtime, the r28
// persistence service, the r04 audio mixer and the r22 localization runtime
// (task r23).
//
// Flow:
//   * open() loads the isolated "settings" screen definition and reads
//     config/settings.sav through PersistenceService::load_settings().
//   * Usable settings (Loaded/RecoveredFromBackup) and a missing settings file
//     (DefaultsFileMissing) are editable. Corrupt (DefaultsAfterCorruption),
//     newer-schema (UnsupportedNewerVersion) and I/O failures leave the screen
//     open in read-only refusal mode: nothing is written and Back closes it.
//   * Draft changes are validated/clamped by settings_options helpers, applied
//     to the mixer immediately for preview, and tracked against `committed()`.
//   * Confirm opens the embedded confirmation overlay (default focus NO).
//     YES persists the draft: language changes go through
//     PersistenceService::set_language (SystemSave + settings mirror), then
//     every player-facing field is copied with PersistenceService::
//     update_settings onto the latest disk settings so reserved PC-only fields
//     stay untouched. On success LocUiRuntime::select_language() switches the
//     UI language and the screen re-localizes; errors keep the overlay and
//     draft open.
//   * Back cancels the confirmation first, otherwise discards the draft,
//     restores committed volumes on the mixer and closes the screen.
#pragma once

#include <cstddef>
#include <string>
#include <string_view>
#include <vector>

#include "dg/save/game_user_settings.hpp"
#include "dg/settings_ui/settings_options.hpp"
#include "ui/runtime/ui_screen_runtime.h"

namespace dg {
namespace audio {
class Mixer;
}
namespace loc_ui {
class LocUiRuntime;
}
namespace persistence {
class PersistenceService;
}
}  // namespace dg

namespace dg {
namespace settings_ui {

enum class ApplyOutcome {
    None,
    Ok,
    NoChanges,
    RefusedBlockedLoad,
    LanguageFailed,
    SettingsWriteFailed,
    InvalidState,
};

class SettingsUiController {
 public:
    SettingsUiController(dg::persistence::PersistenceService& persistence,
                         dg::loc_ui::LocUiRuntime* loc = nullptr,
                         dg::audio::Mixer* mixer = nullptr);
    ~SettingsUiController();

    SettingsUiController(const SettingsUiController&) = delete;
    SettingsUiController& operator=(const SettingsUiController&) = delete;

    // Loads the screen and reads settings. Returns true when the screen is
    // open (including read-only refusal mode; inspect is_editable() and
    // load_status()). Returns false only when the screen definition failed to
    // load. When settings were refused, *error receives the refusal message.
    bool open(std::string* error = nullptr);
    // Discards the draft, restores committed mixer volumes and closes.
    void close();
    bool is_open() const { return open_; }
    bool is_screen_ready() const { return screen_ready_; }

    dg::save::LoadStatus load_status() const { return load_status_; }
    const std::string& load_detail() const { return load_detail_; }
    bool is_editable() const { return editable_; }

    const dg::save::GameUserSettings& draft() const { return draft_; }
    const dg::save::GameUserSettings& committed() const { return committed_; }
    bool dirty() const;
    std::vector<std::string> dirty_setting_keys() const;
    std::size_t dirty_setting_count() const;

    SettingCategory active_tab() const { return active_tab_; }
    bool confirm_open() const { return confirm_open_; }
    const std::string& status_message() const { return status_message_; }
    const std::string& last_error() const { return last_error_; }
    ApplyOutcome last_apply_outcome() const { return last_apply_outcome_; }

    // ---- Draft editing ----------------------------------------------------
    // All editing calls return false without changing the draft when the
    // screen is closed, the load was refused, or the value is invalid.
    bool set_setting(SettingId id, const SettingValue& value);
    bool step_setting(SettingId id, int direction = 1);
    bool toggle_setting(SettingId id);
    // Accepts a UI id ("es"), save culture ("es-ES") or case-insensitive tag.
    // Updates the draft only; the language is persisted/selected on confirm.
    bool set_language(std::string_view ui_id_or_culture);
    // Resets every PS4-editable player field to schema defaults (reserved
    // PC-only fields in the draft stay untouched).
    bool reset_defaults();

    // ---- Confirmation / apply flow ---------------------------------------
    bool request_confirm();
    bool cancel_confirm();
    ApplyOutcome confirm_yes();
    // If the confirmation is open, cancels it; otherwise discards the draft
    // and closes the screen. Always returns true while open.
    bool back();

    // ---- Input / navigation ----------------------------------------------
    bool move_focus(dg::ui::NavDirection direction);
    bool focus_path(const std::string& path);
    bool activate_focused();
    bool activate_path(const std::string& path);
    // Pumps recorded ScreenRuntime actions ("setting.<key>.next", "tab.select.
    // sound", "language.select.ja", "settings.confirm_yes", ...), clears the
    // runtime event lists and returns true when at least one action was
    // recognised.
    bool process_actions();

    // ---- Presentation / host helpers -------------------------------------
    void select_tab(SettingCategory category);
    void set_loc(dg::loc_ui::LocUiRuntime* loc);
    void set_mixer(dg::audio::Mixer* mixer);
    // Re-applies state visibility, localized labels, values and status text.
    void refresh_screen();
    // Applies the active audio volumes to the mixer: draft when open, committed
    // otherwise.
    void refresh_mixer();

    dg::ui::ScreenRuntime& runtime() { return runtime_; }
    const dg::ui::ScreenRuntime& runtime() const { return runtime_; }
    dg::persistence::PersistenceService& persistence() { return persistence_; }

 private:
    bool handle_action(const std::string& action);
    std::string refusal_message(dg::save::LoadStatus status) const;
    ApplyOutcome fail_confirm(ApplyOutcome outcome, const std::string& message);
    void restore_confirm_focus();

    dg::persistence::PersistenceService& persistence_;
    dg::loc_ui::LocUiRuntime* loc_ = nullptr;
    dg::audio::Mixer* mixer_ = nullptr;
    dg::ui::ScreenRuntime runtime_;
    bool screen_ready_ = false;
    bool open_ = false;
    bool editable_ = false;
    dg::save::LoadStatus load_status_ = dg::save::LoadStatus::IoFailure;
    std::string load_detail_;
    dg::save::GameUserSettings committed_;
    dg::save::GameUserSettings draft_;
    SettingCategory active_tab_ = SettingCategory::General;
    bool confirm_open_ = false;
    std::string confirm_return_focus_;
    std::string status_message_;
    std::string last_error_;
    std::string confirm_error_;
    ApplyOutcome last_apply_outcome_ = ApplyOutcome::None;
};

}  // namespace settings_ui
}  // namespace dg
