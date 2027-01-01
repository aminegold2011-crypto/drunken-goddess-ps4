// Settings screen controller implementation (task r23).
#include "dg/settings_ui/settings_ui_controller.hpp"

#include <utility>

#include "dg/audio/mixer.hpp"
#include "dg/persistence/service.hpp"
#include "dg/settings_ui/settings_ui_screens.hpp"
#include "loc_ui/loc_ui_runtime.h"

namespace dg {
namespace settings_ui {

namespace {

bool starts_with(const std::string& text, const char* prefix)
{
    const std::string_view p(prefix);
    return text.size() >= p.size() && text.compare(0, p.size(), p.data(), p.size()) == 0;
}

const char* tab_description_key(SettingCategory category)
{
    switch (category) {
    case SettingCategory::General: return "SYS_05BTN_SET.SYS_05BTN_SET_020";
    case SettingCategory::Sound: return "SYS_05BTN_SET.SYS_05BTN_SET_021";
    case SettingCategory::Language: return "SYS_05BTN_SET.SYS_05BTN_SET_022";
    }
    return "SYS_05BTN_SET.SYS_05BTN_SET_020";
}

}  // namespace

SettingsUiController::SettingsUiController(
    dg::persistence::PersistenceService& persistence, dg::loc_ui::LocUiRuntime* loc,
    dg::audio::Mixer* mixer)
    : persistence_(persistence), loc_(loc), mixer_(mixer) {}

SettingsUiController::~SettingsUiController() = default;

std::string SettingsUiController::refusal_message(dg::save::LoadStatus status) const
{
    switch (status) {
    case dg::save::LoadStatus::DefaultsAfterCorruption:
        return "Settings could not be loaded because the saved file and backup are corrupt. "
               "No settings were written.";
    case dg::save::LoadStatus::UnsupportedNewerVersion:
        return "Settings were saved by a newer version and cannot be changed. No settings were "
               "written.";
    case dg::save::LoadStatus::IoFailure:
        return "Settings could not be read due to an I/O error. No settings were written.";
    default:
        return "Settings are unavailable. No settings were written.";
    }
}

bool SettingsUiController::open(std::string* error)
{
    std::string screen_error;
    if (!load_screen_into(runtime_, kSettingsScreenId, &screen_error)) {
        if (error != nullptr) {
            *error = screen_error;
        }
        return false;
    }
    screen_ready_ = true;
    open_ = true;
    confirm_open_ = false;
    confirm_return_focus_.clear();
    active_tab_ = SettingCategory::General;
    last_apply_outcome_ = ApplyOutcome::None;
    status_message_.clear();
    last_error_.clear();
    confirm_error_.clear();

    const dg::persistence::SettingsLoadResult loaded = persistence_.load_settings();
    load_status_ = loaded.status;
    load_detail_ = loaded.detail;
    committed_ = loaded.value;
    dg::save::sanitize_game_user_settings(committed_);
    draft_ = committed_;

    editable_ = loaded.usable() || loaded.status == dg::save::LoadStatus::DefaultsFileMissing;
    if (!editable_) {
        status_message_ = refusal_message(loaded.status);
        last_error_ = status_message_;
        if (error != nullptr) {
            *error = status_message_;
        }
    } else if (error != nullptr) {
        error->clear();
    }

    refresh_screen();
    runtime_.focus_path(settings_paths::kTabGeneralButton);
    refresh_mixer();
    return true;
}

void SettingsUiController::close()
{
    open_ = false;
    confirm_open_ = false;
    confirm_error_.clear();
    status_message_.clear();
    draft_ = committed_;
    if (screen_ready_) {
        runtime_.clear_events();
        runtime_.clear_focus();
        runtime_.set_state("confirm_open", dg::ui::StateValue::make_bool(false));
    }
    refresh_mixer();
}

bool SettingsUiController::dirty() const
{
    return !editable_settings_equal(draft_, committed_);
}

std::vector<std::string> SettingsUiController::dirty_setting_keys() const
{
    std::vector<std::string> keys;
    for (const SettingOption& option : player_setting_options()) {
        if (!setting_values_match(read_setting(draft_, option.id),
                                  read_setting(committed_, option.id))) {
            keys.push_back(option.key);
        }
    }
    return keys;
}

std::size_t SettingsUiController::dirty_setting_count() const
{
    return dirty_setting_keys().size();
}

bool SettingsUiController::set_setting(SettingId id, const SettingValue& value)
{
    if (!open_ || !editable_) {
        return false;
    }
    dg::save::GameUserSettings next = draft_;
    std::string error;
    if (!write_setting(next, id, value, &error)) {
        last_error_ = error;
        return false;
    }
    draft_ = next;
    last_error_.clear();
    refresh_mixer();
    refresh_screen();
    return true;
}

bool SettingsUiController::step_setting(SettingId id, int direction)
{
    if (!open_ || !editable_) {
        return false;
    }
    dg::save::GameUserSettings next = draft_;
    if (!dg::settings_ui::step_setting(next, id, direction)) {
        return false;
    }
    draft_ = next;
    last_error_.clear();
    refresh_mixer();
    refresh_screen();
    return true;
}

bool SettingsUiController::toggle_setting(SettingId id)
{
    if (!open_ || !editable_) {
        return false;
    }
    dg::save::GameUserSettings next = draft_;
    if (!dg::settings_ui::toggle_setting(next, id)) {
        return false;
    }
    draft_ = next;
    last_error_.clear();
    refresh_mixer();
    refresh_screen();
    return true;
}

bool SettingsUiController::set_language(std::string_view ui_id_or_culture)
{
    const UiLanguageOption* language = find_ui_language_option(ui_id_or_culture);
    if (language == nullptr) {
        last_error_ = "Unsupported language '" + std::string(ui_id_or_culture) + "'";
        return false;
    }
    return set_setting(SettingId::Language, SettingValue::make_string(language->save_culture));
}

bool SettingsUiController::reset_defaults()
{
    if (!open_ || !editable_) {
        return false;
    }
    dg::save::GameUserSettings next = draft_;
    reset_editable_settings(next);
    dg::save::sanitize_game_user_settings(next);
    draft_ = next;
    last_error_.clear();
    status_message_ = "Defaults restored.";
    refresh_mixer();
    refresh_screen();
    return true;
}

bool SettingsUiController::request_confirm()
{
    if (!open_ || !screen_ready_) {
        return false;
    }
    if (confirm_open_) {
        return true;
    }
    if (!editable_) {
        if (status_message_.empty()) {
            status_message_ = refusal_message(load_status_);
        }
        refresh_screen();
        return false;
    }
    if (runtime_.focused() >= 0) {
        confirm_return_focus_ = runtime_.model().nodes[static_cast<std::size_t>(
                                    runtime_.focused())].path;
    } else {
        confirm_return_focus_ = settings_paths::kConfirmButton;
    }
    confirm_open_ = true;
    confirm_error_.clear();
    refresh_screen();
    runtime_.focus_path(settings_paths::kConfirmNoButton);
    return true;
}

bool SettingsUiController::cancel_confirm()
{
    if (!open_ || !confirm_open_) {
        return false;
    }
    confirm_open_ = false;
    confirm_error_.clear();
    refresh_screen();
    restore_confirm_focus();
    return true;
}

void SettingsUiController::restore_confirm_focus()
{
    const std::string target = confirm_return_focus_.empty()
                                   ? std::string(settings_paths::kConfirmButton)
                                   : confirm_return_focus_;
    if (!runtime_.focus_path(target)) {
        runtime_.focus_path(settings_paths::kConfirmButton);
    }
}

ApplyOutcome SettingsUiController::fail_confirm(ApplyOutcome outcome, const std::string& message)
{
    confirm_error_ = message;
    last_error_ = message;
    status_message_ = message;
    last_apply_outcome_ = outcome;
    refresh_screen();
    return outcome;
}

ApplyOutcome SettingsUiController::confirm_yes()
{
    if (!open_ || !confirm_open_) {
        return ApplyOutcome::InvalidState;
    }
    if (!editable_) {
        return fail_confirm(ApplyOutcome::RefusedBlockedLoad,
                            status_message_.empty() ? refusal_message(load_status_)
                                                    : status_message_);
    }
    if (!dirty()) {
        confirm_open_ = false;
        confirm_error_.clear();
        status_message_.clear();
        last_apply_outcome_ = ApplyOutcome::NoChanges;
        refresh_screen();
        restore_confirm_focus();
        return ApplyOutcome::NoChanges;
    }

    const dg::save::GameUserSettings desired = draft_;
    const std::string target_culture = canonical_save_culture(desired.language);
    if (target_culture.empty()) {
        return fail_confirm(ApplyOutcome::SettingsWriteFailed,
                            "Unsupported language culture '" + desired.language + "'.");
    }
    const std::string target_ui = ui_id_for_save_culture(target_culture);
    const std::string committed_culture = canonical_save_culture(committed_.language);
    const bool language_changed = target_culture != committed_culture;

    if (language_changed) {
        // Pre-flight both stores so a blocked file is never overwritten.
        const dg::persistence::SettingsLoadResult settings_now = persistence_.load_settings();
        if (settings_now.status == dg::save::LoadStatus::DefaultsAfterCorruption ||
            settings_now.status == dg::save::LoadStatus::UnsupportedNewerVersion ||
            settings_now.status == dg::save::LoadStatus::IoFailure) {
            return fail_confirm(ApplyOutcome::RefusedBlockedLoad,
                                refusal_message(settings_now.status));
        }
        const dg::persistence::SystemLoadResult system_now = persistence_.load_system();
        if (system_now.status == dg::save::LoadStatus::UnsupportedNewerVersion) {
            return fail_confirm(
                ApplyOutcome::RefusedBlockedLoad,
                "The system save was written by a newer version; the language change was "
                "refused. No settings were written.");
        }
        if (system_now.status == dg::save::LoadStatus::IoFailure) {
            return fail_confirm(
                ApplyOutcome::RefusedBlockedLoad,
                "The system save could not be read due to an I/O error; the language change was "
                "refused. No settings were written.");
        }
        const dg::save::Result<void> language_result =
            persistence_.set_language(target_culture);
        if (!language_result.ok()) {
            return fail_confirm(ApplyOutcome::LanguageFailed,
                                "Failed to save the language: " +
                                    language_result.error().message);
        }
    }

    const dg::save::Result<void> update_result =
        persistence_.update_settings([&desired](dg::save::GameUserSettings& disk) {
            apply_editable_settings(desired, disk);
            dg::save::sanitize_game_user_settings(disk);
            return true;
        });
    if (!update_result.ok()) {
        return fail_confirm(ApplyOutcome::SettingsWriteFailed,
                            "Failed to save settings: " + update_result.error().message);
    }

    std::string post_warning;
    const dg::persistence::SettingsLoadResult fresh = persistence_.load_settings();
    load_status_ = fresh.status;
    load_detail_ = fresh.detail;
    if (fresh.usable() || fresh.status == dg::save::LoadStatus::DefaultsFileMissing) {
        committed_ = fresh.value;
        dg::save::sanitize_game_user_settings(committed_);
    } else {
        committed_ = desired;
        committed_.language = target_culture;
        dg::save::sanitize_game_user_settings(committed_);
        post_warning = "Settings were saved but could not be re-read: " + fresh.detail;
    }
    draft_ = committed_;
    editable_ = true;

    if (language_changed && loc_ != nullptr && loc_->loaded()) {
        loc_->select_language(target_ui);
    }
    confirm_open_ = false;
    confirm_error_.clear();
    last_error_.clear();
    status_message_ = post_warning;
    last_apply_outcome_ = ApplyOutcome::Ok;
    refresh_mixer();
    refresh_screen();
    runtime_.focus_path(settings_paths::kConfirmButton);
    return ApplyOutcome::Ok;
}

bool SettingsUiController::back()
{
    if (!open_) {
        return false;
    }
    if (confirm_open_) {
        cancel_confirm();
        return true;
    }
    close();
    return true;
}

bool SettingsUiController::focus_path(const std::string& path)
{
    if (!open_ || !screen_ready_) {
        return false;
    }
    return runtime_.focus_path(path);
}

bool SettingsUiController::move_focus(dg::ui::NavDirection direction)
{
    if (!open_ || !screen_ready_) {
        return false;
    }
    const auto focus_is_confirm = [this]() {
        const int focused = runtime_.focused();
        return focused >= 0 &&
               (focused == runtime_.find_node(settings_paths::kConfirmYesButton) ||
                focused == runtime_.find_node(settings_paths::kConfirmNoButton));
    };
    if (confirm_open_ && !focus_is_confirm()) {
        runtime_.focus_path(settings_paths::kConfirmNoButton);
    }
    const bool moved = runtime_.move_focus(direction);
    if (confirm_open_ && !focus_is_confirm()) {
        runtime_.focus_path(settings_paths::kConfirmNoButton);
    }
    return moved;
}

bool SettingsUiController::activate_focused()
{
    if (!open_ || !screen_ready_) {
        return false;
    }
    const bool activated = runtime_.activate();
    if (activated) {
        process_actions();
    }
    return activated;
}

bool SettingsUiController::activate_path(const std::string& path)
{
    if (!open_ || !screen_ready_) {
        return false;
    }
    if (!runtime_.focus_path(path)) {
        return false;
    }
    return activate_focused();
}

bool SettingsUiController::process_actions()
{
    if (!open_ || !screen_ready_) {
        return false;
    }
    const std::vector<std::string> actions = runtime_.actions();
    runtime_.clear_events();
    bool handled = false;
    for (const std::string& action : actions) {
        if (handle_action(action)) {
            handled = true;
        }
        if (!open_) {
            break;
        }
    }
    return handled;
}

bool SettingsUiController::handle_action(const std::string& action)
{
    if (starts_with(action, "tab.select.")) {
        const std::string token = action.substr(std::string("tab.select.").size());
        if (token == "general") {
            select_tab(SettingCategory::General);
            return true;
        }
        if (token == "sound") {
            select_tab(SettingCategory::Sound);
            return true;
        }
        if (token == "language") {
            select_tab(SettingCategory::Language);
            return true;
        }
        return false;
    }
    if (starts_with(action, "setting.")) {
        const std::string rest = action.substr(std::string("setting.").size());
        const std::size_t dot = rest.rfind('.');
        if (dot == std::string::npos) {
            return false;
        }
        const std::string key = rest.substr(0, dot);
        const std::string op = rest.substr(dot + 1);
        const SettingOption* option = find_setting_option_by_key(key);
        if (option == nullptr) {
            return false;
        }
        if (op == "toggle") {
            if (option->kind != SettingKind::Bool) {
                return false;
            }
            toggle_setting(option->id);
            return true;
        }
        if (op == "prev" || op == "next") {
            if (option->kind == SettingKind::Bool || option->kind == SettingKind::Language) {
                return false;
            }
            step_setting(option->id, op == "next" ? 1 : -1);
            return true;
        }
        return false;
    }
    if (starts_with(action, "language.select.")) {
        const std::string requested = action.substr(std::string("language.select.").size());
        if (find_ui_language_option(requested) == nullptr) {
            return false;
        }
        set_language(requested);
        return true;
    }
    if (action == "settings.defaults") {
        reset_defaults();
        return true;
    }
    if (action == "settings.confirm") {
        request_confirm();
        return true;
    }
    if (action == "settings.back") {
        back();
        return true;
    }
    if (action == "settings.confirm_yes") {
        confirm_yes();
        return true;
    }
    if (action == "settings.confirm_no") {
        cancel_confirm();
        return true;
    }
    return false;
}

void SettingsUiController::select_tab(SettingCategory category)
{
    active_tab_ = category;
    if (open_) {
        refresh_screen();
    }
}

void SettingsUiController::set_loc(dg::loc_ui::LocUiRuntime* loc)
{
    loc_ = loc;
    if (open_) {
        refresh_screen();
    }
}

void SettingsUiController::set_mixer(dg::audio::Mixer* mixer)
{
    mixer_ = mixer;
    refresh_mixer();
}

void SettingsUiController::refresh_mixer()
{
    if (mixer_ == nullptr) {
        return;
    }
    apply_volume_settings_to_mixer(open_ ? draft_ : committed_, *mixer_);
}

void SettingsUiController::refresh_screen()
{
    if (!screen_ready_) {
        return;
    }
    using dg::ui::StateValue;
    runtime_.set_state("confirm_open", StateValue::make_bool(confirm_open_));
    runtime_.set_state("tab", StateValue::make_string(setting_category_token(active_tab_)));

    runtime_.set_text(settings_paths::kTitle,
                      localize_text(loc_, "SYS_05BTN_SET.SYS_05BTN_SET_000"));
    runtime_.set_text(settings_paths::kTabGeneralLabel,
                      localize_text(loc_, "SYS_05BTN_SET.SYS_05BTN_SET_010"));
    runtime_.set_text(settings_paths::kTabSoundLabel,
                      localize_text(loc_, "SYS_05BTN_SET.SYS_05BTN_SET_011"));
    runtime_.set_text(settings_paths::kTabLanguageLabel,
                      localize_text(loc_, "SYS_05BTN_SET.SYS_05BTN_SET_012"));
    runtime_.set_text(settings_paths::kTabDescription,
                      localize_text(loc_, tab_description_key(active_tab_)));

    for (const SettingOption& option : player_setting_options()) {
        if (option.kind == SettingKind::Language) {
            continue;
        }
        const std::string label_path = settings_option_label_path(option);
        if (!label_path.empty()) {
            runtime_.set_text(label_path, localize_option_label(option, loc_));
        }
        const std::string value_path = settings_option_value_path(option);
        if (!value_path.empty()) {
            runtime_.set_text(value_path, format_setting_value(option, read_setting(draft_, option.id), loc_));
        }
    }
    for (const UiLanguageOption& language : ui_language_options()) {
        const std::string label_path = settings_language_button_label_path(language.ui_id);
        if (!label_path.empty()) {
            runtime_.set_text(label_path, localize_text(loc_, language.label_key));
        }
    }

    runtime_.set_text(settings_paths::kDefaultsLabel,
                      localize_text(loc_, "SYS_05BTN_SET.SYS_05BTN_SET_050"));
    runtime_.set_text(settings_paths::kConfirmLabel,
                      localize_text(loc_, "SYS_05BTN_SET.SYS_05BTN_SET_051"));
    runtime_.set_text(settings_paths::kBackLabel,
                      localize_text(loc_, "SYS_05BTN_SET.SYS_05BTN_SET_052"));
    runtime_.set_text(settings_paths::kConfirmMessage,
                      localize_text(loc_, "SYS_05BTN_SET.SYS_05BTN_SET_060"));
    runtime_.set_text(settings_paths::kConfirmYesLabel,
                      localize_text(loc_, "SYS_05BTN_SET.SYS_05BTN_SET_061"));
    runtime_.set_text(settings_paths::kConfirmNoLabel,
                      localize_text(loc_, "SYS_05BTN_SET.SYS_05BTN_SET_062"));
    runtime_.set_text(settings_paths::kStatusText, status_message_);
    runtime_.set_text(settings_paths::kConfirmStatusText,
                      confirm_open_ ? confirm_error_ : std::string());
}

}  // namespace settings_ui
}  // namespace dg
