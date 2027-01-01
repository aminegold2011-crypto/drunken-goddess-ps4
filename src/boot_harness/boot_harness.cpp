// Host boot/title/menu state-flow harness (task p75).
//
// Deterministic fixed-step (60 Hz) driver over the committed converted data.
// See boot_harness.h for the module overview. This file contains:
//   * the harness phase machine following the Boot.umap order evidenced by
//     task p48/p02 (documented deviations from g06 BootFlow in
//     docs/gameplay/boot_host_harness.md);
//   * real ScreenRuntime builds of WB_LanguageSelect (+ appended
//     WB_Setting_ChoiceButtonLang children), WB_Boot, WB_Title_Logo and
//     WB_Title, plus the r23 settings/pause controllers;
//   * a scripted raw-keyboard input driver over dg::input::InputManager;
//   * canonical dg-parity-trace-v1 JSONL emission, structural screen
//     snapshots, portable golden lines and a summary JSON document.
#include "boot_harness/boot_harness.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <map>
#include <memory>
#include <set>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

#include "boot_harness/trace_json.h"
#include "bootslice/boot_slice.h"
#include "gameplay/boot_sequence.h"
#include "input/actions.hpp"
#include "input/input_manager.hpp"
#include "input/mappings.hpp"
#include "input/raw_input.hpp"
#include "loc_ui/loc_ui_boot.h"
#include "loc_ui/loc_ui_runtime.h"
#include "dg/persistence/boot_adapter.hpp"
#include "dg/persistence/paths.hpp"
#include "dg/persistence/service.hpp"
#include "dg/settings_ui/pause_menu_controller.hpp"
#include "dg/settings_ui/settings_options.hpp"
#include "dg/settings_ui/settings_ui_controller.hpp"
#include "dg/settings_ui/settings_ui_screens.hpp"
#include "ui/runtime/ui_catalog.h"
#include "ui/runtime/ui_screen_runtime.h"

namespace dg::boot_harness {

const char* phase_name(Phase phase) {
    switch (phase) {
    case Phase::BootChecks: return "boot_checks";
    case Phase::LanguageSelect: return "language_select";
    case Phase::Splash: return "splash";
    case Phase::BootNotice: return "boot_notice";
    case Phase::BootLogo: return "boot_logo";
    case Phase::Title: return "title";
    case Phase::Gameplay: return "gameplay";
    case Phase::Settings: return "settings";
    case Phase::Pause: return "pause";
    case Phase::Error: return "error";
    case Phase::None: break;
    }
    return "none";
}

Phase phase_from_name(const std::string& name) {
    if (name == "boot_checks") return Phase::BootChecks;
    if (name == "language_select") return Phase::LanguageSelect;
    if (name == "splash") return Phase::Splash;
    if (name == "boot_notice") return Phase::BootNotice;
    if (name == "boot_logo") return Phase::BootLogo;
    if (name == "title") return Phase::Title;
    if (name == "gameplay") return Phase::Gameplay;
    if (name == "settings") return Phase::Settings;
    if (name == "pause") return Phase::Pause;
    if (name == "error") return Phase::Error;
    return Phase::None;
}

namespace {

namespace fs = std::filesystem;
using detail::JVal;

// ---------------------------------------------------------------------------
// Small helpers
// ---------------------------------------------------------------------------

bool starts_with(const std::string& text, const std::string& prefix) {
    return text.size() >= prefix.size() && text.compare(0, prefix.size(), prefix) == 0;
}

bool ends_with(const std::string& text, const std::string& suffix) {
    return text.size() >= suffix.size() &&
           text.compare(text.size() - suffix.size(), suffix.size(), suffix) == 0;
}

std::string trim_detail(const std::string& text, std::size_t max_len) {
    std::string out;
    out.reserve(std::min(text.size(), max_len));
    for (char c : text) {
        if (out.size() >= max_len) break;
        out.push_back((c == '\n' || c == '\r' || c == '\t') ? ' ' : c);
    }
    return out;
}

std::string escape_golden_value(const std::string& text) {
    std::string out;
    out.reserve(text.size());
    for (std::size_t i = 0; i < text.size(); ++i) {
        const unsigned char c = static_cast<unsigned char>(text[i]);
        switch (c) {
        case '\\': out += "\\\\"; break;
        case '\n': out += "\\n"; break;
        case '\r': out += "\\r"; break;
        case '\t': out += "\\t"; break;
        default:
            if (c < 0x20) {
                char buf[8];
                std::snprintf(buf, sizeof(buf), "\\x%02x", c);
                out += buf;
            } else {
                out.push_back(static_cast<char>(c));
            }
            break;
        }
    }
    return out;
}

std::string join_strings(const std::vector<std::string>& items, const std::string& sep) {
    std::string out;
    for (std::size_t i = 0; i < items.size(); ++i) {
        if (i != 0) out += sep;
        out += items[i];
    }
    return out;
}

std::string current_path_string() {
    std::error_code ec;
    const fs::path cwd = fs::current_path(ec);
    if (ec) return ".";
    return cwd.generic_string();
}

std::string absolute_normalized(const std::string& path, const std::string& base) {
    fs::path p(path);
    if (!p.is_absolute()) p = fs::path(base) / p;
    std::error_code ec;
    fs::path abs = fs::absolute(p, ec);
    if (ec) abs = p;
    return abs.lexically_normal().generic_string();
}

bool read_file_text(const std::string& path, std::string* out) {
    std::ifstream in(fs::path(path), std::ios::binary);
    if (!in) return false;
    std::ostringstream buffer;
    buffer << in.rdbuf();
    *out = buffer.str();
    return true;
}

bool write_file_text(const std::string& path, const std::string& text, std::string* error) {
    std::ofstream out(fs::path(path), std::ios::binary | std::ios::trunc);
    if (!out) {
        if (error != nullptr) *error = "cannot open for writing: " + path;
        return false;
    }
    out.write(text.data(), static_cast<std::streamsize>(text.size()));
    if (!out.good()) {
        if (error != nullptr) *error = "write failed: " + path;
        return false;
    }
    return true;
}

struct FileInfo {
    bool present = false;
    std::uint64_t bytes = 0;
    std::string sha256;
};

FileInfo file_info(const std::string& path) {
    FileInfo info;
    std::string data;
    if (!read_file_text(path, &data)) return info;
    info.present = true;
    info.bytes = static_cast<std::uint64_t>(data.size());
    info.sha256 = detail::sha256_hex(data);
    return info;
}

bool is_safe_fresh_target(const std::string& target, const std::string& repo_root,
                          const std::string& cwd) {
    if (target.size() < 6) return false;
    const std::string norm = fs::path(target).lexically_normal().generic_string();
    if (starts_with(norm, "/") && norm.size() <= 1) return false;
    if (norm.size() == 3 && norm[1] == ':') return false;  // "C:/"
    if (norm == repo_root || norm == cwd) return false;
    if (starts_with(repo_root, norm + "/")) return false;  // would delete the repo
    if (starts_with(cwd, norm + "/")) return false;
    return true;
}

bool same_path(const std::string& a, const std::string& b) {
    return fs::path(a).lexically_normal() == fs::path(b).lexically_normal();
}

// ---------------------------------------------------------------------------
// Screen mapping / names
// ---------------------------------------------------------------------------

const char* screen_for_phase(Phase phase) {
    switch (phase) {
    case Phase::BootChecks: return "boot";
    case Phase::LanguageSelect: return "boot";
    case Phase::Splash: return "boot";
    case Phase::BootNotice: return "boot";
    case Phase::BootLogo: return "video";
    case Phase::Title: return "title";
    case Phase::Gameplay: return "gameplay";
    case Phase::Settings: return "settings";
    case Phase::Pause: return "pause";
    case Phase::Error: return "error";
    case Phase::None: break;
    }
    return "boot";
}

enum class TransitionKind { Enter = 0, Push, Pop, Replace };

const char* transition_name(TransitionKind kind) {
    switch (kind) {
    case TransitionKind::Enter: return "enter";
    case TransitionKind::Push: return "push";
    case TransitionKind::Pop: return "pop";
    case TransitionKind::Replace: return "replace";
    }
    return "enter";
}

const char* apply_outcome_name(settings_ui::ApplyOutcome outcome) {
    switch (outcome) {
    case settings_ui::ApplyOutcome::None: return "none";
    case settings_ui::ApplyOutcome::Ok: return "ok";
    case settings_ui::ApplyOutcome::NoChanges: return "no_changes";
    case settings_ui::ApplyOutcome::RefusedBlockedLoad: return "refused_blocked_load";
    case settings_ui::ApplyOutcome::LanguageFailed: return "language_failed";
    case settings_ui::ApplyOutcome::SettingsWriteFailed: return "settings_write_failed";
    case settings_ui::ApplyOutcome::InvalidState: return "invalid_state";
    }
    return "none";
}

std::string pause_action_name(settings_ui::PauseAction action) {
    switch (action) {
    case settings_ui::PauseAction::None: return "none";
    case settings_ui::PauseAction::Resume: return "resume";
    case settings_ui::PauseAction::ReturnToTitle: return "return_to_title";
    case settings_ui::PauseAction::QuitGame: return "quit_game";
    }
    return "none";
}

const char* visibility_name(dg::ui::Visibility visibility) {
    switch (visibility) {
    case dg::ui::Visibility::Visible: return "visible";
    case dg::ui::Visibility::Collapsed: return "collapsed";
    case dg::ui::Visibility::Hidden: return "hidden";
    case dg::ui::Visibility::HitTestInvisible: return "hit_test_invisible";
    case dg::ui::Visibility::SelfHitTestInvisible: return "self_hit_test_invisible";
    }
    return "unknown";
}

std::string first_text_under(const dg::ui::ScreenRuntime& screen,
                             const std::string& path_prefix) {
    const dg::ui::ScreenModel& model = screen.model();
    for (int i = 0; i < screen.node_count(); ++i) {
        const dg::ui::WidgetNode& node = model.nodes[static_cast<std::size_t>(i)];
        if (node.path == path_prefix) {
            const std::string& text = screen.node_text(i);
            if (!text.empty()) return text;
        } else if (starts_with(node.path, path_prefix) &&
                   node.path.size() > path_prefix.size() &&
                   node.path[path_prefix.size()] == '/') {
            const std::string& text = screen.node_text(i);
            if (!text.empty()) return text;
        }
    }
    return std::string();
}

std::string focused_path(const dg::ui::ScreenRuntime& runtime) {
    const int idx = runtime.focused();
    if (idx < 0 || idx >= runtime.node_count()) return std::string();
    return runtime.model().nodes[static_cast<std::size_t>(idx)].path;
}

bool key_from_name(const std::string& name, input::Key* out) {
    for (int i = 0; i < static_cast<int>(input::Key::Count); ++i) {
        const input::Key key = static_cast<input::Key>(i);
        if (name == input::key_name(key)) {
            *out = key;
            return true;
        }
    }
    return false;
}

bool nav_from_action(input::LogicalAction action, dg::ui::NavDirection* out) {
    switch (action) {
    case input::LogicalAction::Up: *out = dg::ui::NavDirection::Up; return true;
    case input::LogicalAction::Down: *out = dg::ui::NavDirection::Down; return true;
    case input::LogicalAction::Left: *out = dg::ui::NavDirection::Left; return true;
    case input::LogicalAction::Right: *out = dg::ui::NavDirection::Right; return true;
    default: break;
    }
    return false;
}

std::string asset_name_from_uri(const std::string& uri) {
    std::string name = uri;
    const std::size_t slash = name.find_last_of('/');
    if (slash != std::string::npos) name = name.substr(slash + 1);
    if (ends_with(name, ".mp4")) name = name.substr(0, name.size() - 4);
    return name;
}

// BootLayout focus path constants (verified against the extracted layouts by
// bootslice probes; see docs/gameplay/boot_host_harness.md).
constexpr const char* kLangParent = "Root/Content/LanguageSizeBox/LanguageButtonBox";
constexpr const char* kLangTemplate = "WB_Setting_ChoiceButtonLang";
constexpr const char* kLangDecideNav = "Root/Content/DecideButton/NavButton";
constexpr const char* kLangDecideRoot = "Root/Content/DecideButton";
constexpr const char* kTitleNewGame = "Root/VerticalBox_0/Button_NewGame/NavButton";
constexpr const char* kTitleContinue = "Root/VerticalBox_0/Button_Continue/NavButton";
constexpr const char* kTitleSetting = "Root/VerticalBox_0/Button_Setting/NavButton";
constexpr const char* kTitleExit = "Root/VerticalBox_0/Button_Exit/NavButton";

// ---------------------------------------------------------------------------
// Fault injection wrapper for BootSaveStore::save()
// ---------------------------------------------------------------------------

class FailSaveStore final : public gameplay::boot::BootSaveStore {
public:
    explicit FailSaveStore(std::shared_ptr<gameplay::boot::BootSaveStore> inner)
        : inner_(std::move(inner)) {}

    gameplay::boot::BootSaveLoadResult load() override { return inner_->load(); }

    bool save(const gameplay::boot::BootSystemData& data, std::string* error) override {
        ++save_calls;
        if (error != nullptr) *error = "injected save write failure";
        (void)data;
        return false;
    }

    int save_calls = 0;

private:
    std::shared_ptr<gameplay::boot::BootSaveStore> inner_;
};

// ---------------------------------------------------------------------------
// Script driver state
// ---------------------------------------------------------------------------

struct TickInput {
    input::RawInputFrame raw{};
    std::string down_key;
    std::string up_key;
};

// ---------------------------------------------------------------------------
// Harness
// ---------------------------------------------------------------------------

class Harness {
public:
    Harness(const BootHarnessOptions& options, const Scenario& scenario,
            const std::string& repo_root, const std::string& output_dir,
            const std::string& save_dir)
        : options_(options),
          scenario_(scenario),
          repo_root_(repo_root),
          output_dir_(output_dir),
          save_dir_(save_dir) {}

    bool run(BootHarnessResult* out);

private:
    // ---- setup ------------------------------------------------------------
    bool setup(std::string* error);
    void finalize_result();

    // ---- trace emission ---------------------------------------------------
    void add_record(std::map<std::string, JVal> fields);
    void add_event(const std::string& name, std::map<std::string, JVal> data = {});
    void add_video(const std::string& action, const std::string& asset, int duration_ticks,
                   int loop_flag);
    void add_save(const std::string& action, const std::string& slot, const std::string& result,
                  const FileInfo* file = nullptr);
    void report_focus(const std::string& screen_id, const dg::ui::ScreenRuntime& runtime);
    void capture_snapshot(const std::string& label, const std::string& screen_id,
                          const dg::ui::ScreenRuntime& runtime);

    // ---- state machine ----------------------------------------------------
    void go(TransitionKind kind, Phase next);
    void apply_transitions(int tick);
    void enter_phase(Phase next, Phase old, int tick);
    void fail(const std::string& code, const std::string& detail);
    void finish(const std::string& result, const std::string& error);
    void update_phase(int tick, const std::vector<input::LogicalAction>& pressed);

    // ---- phase hooks ------------------------------------------------------
    void enter_boot_checks(int tick);
    void update_boot_checks(int tick);
    void enter_language_select(int tick);
    void handle_language_select(input::LogicalAction action, int tick);
    void enter_splash(int tick);
    void update_splash(int tick, const std::vector<input::LogicalAction>& pressed);
    void enter_notice(int tick);
    void update_notice(int tick, const std::vector<input::LogicalAction>& pressed);
    void enter_logo(int tick);
    void update_logo(int tick, const std::vector<input::LogicalAction>& pressed);
    void enter_title(Phase old, int tick);
    void handle_title(input::LogicalAction action, int tick);
    void enter_gameplay(int tick);
    void handle_gameplay(input::LogicalAction action, int tick);
    void enter_pause(Phase old, int tick);
    void handle_pause(const std::vector<input::LogicalAction>& pressed, int tick);
    void handle_pause_action(settings_ui::PauseAction action, int tick);
    void enter_settings(int tick);
    void handle_settings(const std::vector<input::LogicalAction>& pressed, int tick);
    void handle_settings_closed(int tick);
    void enter_error(int tick);
    void handle_error(input::LogicalAction action, int tick);

    // ---- helpers ----------------------------------------------------------
    bool save_boot_data(const char* context);
    void emit_persistence_save_records(bool include_system);
    Phase next_boot_after_entry();
    bool driver_prepare(int tick, TickInput* out);
    bool script_condition_met(const ScriptStep& step, int tick) const;
    const dg::ui::ScreenRuntime* active_runtime() const;
    std::string active_focus_path() const;
    std::string current_screen() const { return screen_for_phase(phase_); }
    std::string notice_min_input_key() const { return std::string(); }

    // ---- members ----------------------------------------------------------
    const BootHarnessOptions& options_;
    Scenario scenario_;
    std::string repo_root_;
    std::string output_dir_;
    std::string save_dir_;

    gameplay::boot::BootConfig config_;
    gameplay::boot::BootOptions boot_options_;
    std::unique_ptr<loc_ui::LocUiRuntime> loc_;
    dg::ui::WidgetCatalog catalog_;
    std::shared_ptr<bootslice::ConvertedBootAssetSource> source_;
    std::shared_ptr<bootslice::ConvertedBootMediaPlayer> media_;
    std::unique_ptr<persistence::PersistenceService> persistence_;
    std::shared_ptr<gameplay::boot::BootSaveStore> store_;
    std::string save_mode_ = "memory";
    bool use_persistence_ = false;

    gameplay::boot::BootSystemData boot_data_;
    bool should_play_ = false;
    bool needs_language_select_ = false;
    bool saved_language_valid_ = false;
    std::string active_language_ = "en";
    bool title_continue_enabled_ = false;
    bool splash_done_ = false;
    bool assets_loaded_emitted_ = false;
    int assets_launched_ = 0;
    int highlighted_language_ = 0;
    int min_input_ticks_ = 30;
    int auto_gate_ticks_ = 330;
    int splash_ticks_ = 6;

    std::unique_ptr<input::InputManager> input_;
    std::unique_ptr<settings_ui::SettingsUiController> settings_;
    std::unique_ptr<settings_ui::PauseMenuController> pause_;

    dg::ui::ScreenRuntime lang_screen_;
    dg::ui::ScreenRuntime notice_screen_;
    dg::ui::ScreenRuntime logo_screen_;
    dg::ui::ScreenRuntime title_screen_;
    std::vector<std::string> lang_focus_paths_;
    std::vector<std::string> lang_root_paths_;
    std::string decide_focus_path_;
    std::string notice_heading_;
    std::string notice_body_;
    std::string notice_media_asset_;
    std::string notice_media_uri_;
    int notice_media_duration_ticks_ = 0;
    int notice_media_play_tick_ = -1;
    int notice_media_finish_tick_ = -1;
    std::string notice_media_finish_reason_;
    bool notice_media_playing_ = false;

    std::string logo_asset_;
    std::string logo_variant_;
    std::string logo_uri_;
    int logo_duration_ticks_ = 0;
    int logo_play_tick_ = -1;
    int logo_finish_tick_ = -1;
    std::string logo_finish_reason_;
    std::string pause_final_action_;
    std::vector<std::string> script_notes_;
    std::vector<std::string> script_errors_;
    BootHarnessResult result_;

    std::vector<std::string> title_enabled_;
    int title_focus_index_ = 0;
    std::string title_new_game_label_;
    std::string title_continue_label_;
    std::string title_settings_label_;
    std::string title_exit_label_;
    int title_actions_ = 0;
    std::string pending_gameplay_action_;
    Phase settings_return_ = Phase::Title;

    std::string error_code_;
    std::string error_detail_;
    std::string error_from_phase_;

    // State machine state.
    Phase phase_ = Phase::None;
    int tick_ = 0;
    int phase_enter_tick_ = 0;
    int tick_in_phase_ = 0;
    int ticks_ = 0;
    int last_tick_ = 0;
    std::vector<Phase> stack_;
    std::vector<std::string> state_sequence_;
    bool pending_transition_ = false;
    TransitionKind pending_kind_ = TransitionKind::Enter;
    Phase pending_phase_ = Phase::None;
    bool finished_ = false;
    std::string final_result_ = "error";
    std::string final_error_;

    // Records and counters.
    std::vector<JVal> records_;
    std::set<std::string> screens_seen_;
    std::map<std::string, int> counters_;
    int ignored_inputs_ = 0;
    std::string last_focus_reported_;
    int snapshot_counter_ = 0;

    // Script driver state.
    int script_step_ = 0;
    int script_wait_ticks_ = 0;
    bool script_armed_ = false;
    bool keys_active_ = false;
    int key_index_ = 0;
    int key_phase_ = 0;  // 0 = down, 1 = gap
    int key_ticks_ = 0;
    bool script_done_ = false;
    std::string last_released_key_;

    std::vector<ScreenSnapshotFile> snapshot_files_;
    std::vector<std::string> warnings_;
};

// ---------------------------------------------------------------------------
// Trace helpers
// ---------------------------------------------------------------------------

void Harness::add_record(std::map<std::string, JVal> fields) {
    fields["tick"] = JVal::integer(tick_);
    records_.push_back(JVal::object(std::move(fields)));
}

void Harness::add_event(const std::string& name, std::map<std::string, JVal> data) {
    std::map<std::string, JVal> fields;
    fields["type"] = JVal::str("event");
    fields["name"] = JVal::str(name);
    if (!data.empty()) fields["data"] = JVal::object(std::move(data));
    add_record(std::move(fields));
    ++counters_["events"];
}

void Harness::add_video(const std::string& action, const std::string& asset,
                        int duration_ticks, int loop_flag) {
    std::map<std::string, JVal> fields;
    fields["type"] = JVal::str("video");
    fields["action"] = JVal::str(action);
    fields["asset"] = JVal::str(asset);
    if (action == "play") fields["loop"] = JVal::boolean(loop_flag != 0);
    if (duration_ticks >= 0) fields["duration_ticks"] = JVal::integer(duration_ticks);
    add_record(std::move(fields));
    ++counters_["videos"];
}

void Harness::add_save(const std::string& action, const std::string& slot,
                       const std::string& result, const FileInfo* file) {
    std::map<std::string, JVal> fields;
    fields["type"] = JVal::str("save");
    fields["action"] = JVal::str(action);
    fields["slot"] = JVal::str(slot);
    fields["result"] = JVal::str(result);
    if (file != nullptr && file->present) {
        fields["sha256"] = JVal::str(file->sha256);
        fields["size"] = JVal::integer(static_cast<long long>(file->bytes));
    }
    add_record(std::move(fields));
    ++counters_["saves"];
}

void Harness::report_focus(const std::string& screen_id,
                           const dg::ui::ScreenRuntime& runtime) {
    const std::string path = focused_path(runtime);
    if (path.empty()) return;
    if (path == last_focus_reported_) return;
    if (path.size() > 128) return;  // outside p14 NAME_RE; snapshots still carry it
    last_focus_reported_ = path;
    std::map<std::string, JVal> fields;
    fields["type"] = JVal::str("ui");
    fields["screen"] = JVal::str(screen_id);
    fields["widget"] = JVal::str(path);
    fields["focus"] = JVal::boolean(true);
    fields["visible"] = JVal::boolean(true);
    add_record(std::move(fields));
    ++counters_["ui"];
}

void Harness::capture_snapshot(const std::string& label, const std::string& screen_id,
                               const dg::ui::ScreenRuntime& runtime) {
    if (!options_.emit_snapshots) return;
    ++snapshot_counter_;
    char prefix[16];
    std::snprintf(prefix, sizeof(prefix), "%02d", snapshot_counter_);
    const std::string id = std::string(prefix) + "_" + label;
    const std::string focus = focused_path(runtime);

    ScreenSnapshotFile file;
    file.info.id = id;
    file.info.label = label;
    file.info.phase = phase_name(phase_);
    file.info.screen = screen_id;
    file.info.tick = tick_;
    file.info.focus = focus;
    file.info.path = "screens/" + id + ".json";

    std::vector<JVal> nodes;
    int drawn = 0;
    int focusable = 0;
    int text_count = 0;
    const int count = runtime.node_count();
    nodes.reserve(static_cast<std::size_t>(count));
    for (int i = 0; i < count; ++i) {
        const dg::ui::WidgetNode& node = runtime.model().nodes[static_cast<std::size_t>(i)];
        const bool is_drawn = runtime.is_drawn(i);
        const bool can_focus = runtime.can_focus(i);
        const bool is_focused = runtime.focused() == i;
        const std::string& text = runtime.node_text(i);
        if (is_drawn) ++drawn;
        if (can_focus) ++focusable;
        if (!text.empty()) ++text_count;
        std::map<std::string, JVal> item;
        item["path"] = JVal::str(node.path);
        item["class"] = JVal::str(node.class_name);
        item["text"] = JVal::str(trim_detail(text, 500));
        item["visible"] = JVal::str(visibility_name(runtime.node_visibility(i)));
        item["drawn"] = JVal::boolean(is_drawn);
        item["focusable"] = JVal::boolean(can_focus);
        item["focused"] = JVal::boolean(is_focused);
        nodes.push_back(JVal::object(std::move(item)));
    }
    file.info.nodes = count;
    file.info.drawn = drawn;
    file.info.focusable = focusable;

    std::map<std::string, JVal> counts;
    counts["nodes"] = JVal::integer(count);
    counts["drawn"] = JVal::integer(drawn);
    counts["focusable"] = JVal::integer(focusable);
    counts["text"] = JVal::integer(text_count);

    std::map<std::string, JVal> root;
    root["schema"] = JVal::str(kSnapshotSchema);
    root["scenario"] = JVal::str(scenario_.name);
    root["phase"] = JVal::str(phase_name(phase_));
    root["label"] = JVal::str(label);
    root["screen"] = JVal::str(screen_id);
    root["tick"] = JVal::integer(tick_);
    root["language"] = JVal::str(loc_ ? loc_->selected_language() : std::string());
    root["focus"] = JVal::str(focus);
    root["counts"] = JVal::object(std::move(counts));
    root["nodes"] = JVal::array(std::move(nodes));
    file.json_text = JVal::object(std::move(root)).dump() + "\n";
    file.info.sha256 = detail::sha256_hex(file.json_text);

    last_focus_reported_ = focus;
    snapshot_files_.push_back(std::move(file));
    ++counters_["snapshots"];
}

// ---------------------------------------------------------------------------
// Setup
// ---------------------------------------------------------------------------

bool Harness::setup(std::string* error) {
    std::string err;

    if (!bootslice::load_boot_config_from_repo(repo_root_, &config_, &err)) {
        *error = "boot config: " + err;
        return false;
    }
    loc_ = std::make_unique<loc_ui::LocUiRuntime>();
    if (!loc_->load_repo(repo_root_, &err)) {
        *error = "localization runtime: " + err;
        return false;
    }
    if (!catalog_.load_repo(repo_root_, &err)) {
        *error = "widget catalog: " + err;
        return false;
    }
    for (const std::string& warning : catalog_.warnings()) {
        warnings_.push_back("catalog: " + warning);
    }

    bootslice::ConvertedAssetSourceOptions source_options;
    source_options.missing_asset = options_.missing_asset;
    source_options.failing_asset = options_.failing_asset;
    source_ = std::make_shared<bootslice::ConvertedBootAssetSource>(repo_root_, source_options);
    media_ = std::make_shared<bootslice::ConvertedBootMediaPlayer>(repo_root_);
    if (!media_->metadata_ok()) {
        warnings_.push_back("media: " + media_->metadata_error());
    }

    boot_options_ = gameplay::boot::BootOptions{};
    boot_options_.switches.skip_splash = scenario_.options.skip_splash;
    boot_options_.switches.replay_boot_flow = scenario_.options.replay_boot_flow;
    boot_options_.switches.offline = true;
    boot_options_.system_language_code = scenario_.options.system_language;
    const loc_ui::BootRuntimeBinding binding =
        loc_ui::configure_boot_runtime(*loc_, &boot_options_, &config_);
    if (!binding.ok) {
        *error = "boot runtime binding: " + binding.error;
        return false;
    }

    // Persistence service always exists: the r23 settings controller needs a
    // real PersistenceService under save_dir even when the boot save store is
    // the deterministic in-memory adapter.
    persistence::PersistencePaths paths =
        persistence::persistence_paths_for_root(fs::path(save_dir_).generic_string());
    persistence::PersistenceOptions popts;
    popts.languages = persistence::language_defaults_from_boot_config(config_);
    popts.enable_write_lock = false;  // single-writer headless harness
    persistence_ =
        std::make_unique<persistence::PersistenceService>(paths, popts);
    const dg::save::Result<void> dirs = persistence_->ensure_directories();
    if (!dirs.ok()) {
        *error = "prepare save directories: " + dirs.error().message;
        return false;
    }

    use_persistence_ = !scenario_.options.memory_save || options_.use_persistence_boot_save;
    save_mode_ = use_persistence_ ? "persistence" : "memory";

    gameplay::boot::BootSystemData seed;
    seed.has_played_boot_flow = scenario_.seed.has_played_boot_flow;
    seed.has_saved_language = scenario_.seed.has_saved_language;
    seed.language_code = scenario_.seed.language_code;
    seed.has_game_save = scenario_.seed.has_game_save;

    std::shared_ptr<gameplay::boot::BootSaveStore> inner;
    if (use_persistence_) {
        // Seed through a store instance that bypasses --fail-save so seeding
        // never injects a fault into the fixture setup.
        persistence::PersistenceBootSaveStore seeder(*persistence_);
        const bool any_seed = seed.has_played_boot_flow || seed.has_saved_language;
        if (any_seed) {
            std::string seed_error;
            if (!seeder.save(seed, &seed_error)) {
                *error = "seed persistence save: " + seed_error;
                return false;
            }
        }
        if (seed.has_game_save) {
            const auto slot = persistence_->create_slot(0);
            if (!slot.ok() && slot.error().code != dg::save::ErrorCode::AlreadyExists) {
                *error = "seed game save slot: " + slot.error().message;
                return false;
            }
        }
        inner = std::make_shared<persistence::PersistenceBootSaveStore>(*persistence_);
    } else {
        const bool any_seed =
            seed.has_played_boot_flow || seed.has_saved_language || seed.has_game_save;
        if (any_seed) {
            inner = std::make_shared<gameplay::boot::MemoryBootSaveStore>(seed);
        } else {
            inner = std::make_shared<gameplay::boot::MemoryBootSaveStore>();
        }
    }
    if (options_.fail_save) {
        store_ = std::make_shared<FailSaveStore>(inner);
    } else {
        store_ = inner;
    }

    input_ = std::make_unique<input::InputManager>();
    input_->reset();

    settings_ = std::make_unique<settings_ui::SettingsUiController>(
        *persistence_, loc_.get(), nullptr);
    pause_ = std::make_unique<settings_ui::PauseMenuController>(loc_.get());
    pause_->set_settings_controller(settings_.get());

    min_input_ticks_ = std::max(
        1, static_cast<int>(std::llround(config_.timing.min_input_seconds * kTickRate)));
    splash_ticks_ = std::max(
        1, static_cast<int>(std::ceil(config_.timing.splash_seconds * kTickRate)));
    auto_gate_ticks_ = std::max(
        1, static_cast<int>(std::llround(
               (config_.notice_auto_advance
                    ? config_.confirmed_notice_timeline.total_seconds
                    : config_.timing.timeout_seconds) *
               kTickRate)));
    return true;
}

// ---------------------------------------------------------------------------
// State machine
// ---------------------------------------------------------------------------

void Harness::go(TransitionKind kind, Phase next) {
    pending_transition_ = true;
    pending_kind_ = kind;
    pending_phase_ = next;
}

void Harness::fail(const std::string& code, const std::string& detail) {
    error_code_ = code;
    error_detail_ = trim_detail(detail, 400);
    if (phase_ == Phase::Error) {
        std::map<std::string, JVal> data;
        data["code"] = JVal::str(error_code_);
        data["detail"] = JVal::str(error_detail_);
        add_event("error_repeated", std::move(data));
        return;
    }
    error_from_phase_ = phase_name(phase_);
    go(TransitionKind::Replace, Phase::Error);
}

void Harness::finish(const std::string& result, const std::string& error) {
    if (finished_) return;
    finished_ = true;
    final_result_ = result;
    final_error_ = trim_detail(error, 480);
}

Phase Harness::next_boot_after_entry() {
    if (!should_play_) return Phase::Title;
    if (config_.show_splash && !scenario_.options.skip_splash && !splash_done_) {
        return Phase::Splash;
    }
    splash_done_ = true;
    return Phase::BootNotice;
}

void Harness::apply_transitions(int tick) {
    int guard = 0;
    while (pending_transition_ && guard++ < 16) {
        const TransitionKind kind = pending_kind_;
        const Phase next = pending_phase_;
        pending_transition_ = false;
        const Phase old = phase_;

        if (kind == TransitionKind::Enter || kind == TransitionKind::Replace) {
            // Replace discards the previous flow stack: title -> gameplay,
            // error, pause -> title and error retry all start a fresh depth-1
            // screen. push/pop are the only stack-growing/shrinking kinds.
            stack_.clear();
            stack_.push_back(next);
        } else if (kind == TransitionKind::Push) {
            stack_.push_back(next);
        } else {  // Pop
            if (stack_.size() > 1) stack_.pop_back();
            if (stack_.empty()) {
                stack_.push_back(next);
            } else if (stack_.back() != next) {
                stack_.back() = next;
            }
        }

        phase_ = next;
        phase_enter_tick_ = tick;
        tick_in_phase_ = 0;
        last_focus_reported_.clear();

        std::map<std::string, JVal> fields;
        fields["type"] = JVal::str("state");
        fields["screen"] = JVal::str(screen_for_phase(next));
        fields["phase"] = JVal::str(transition_name(kind));
        if (old != Phase::None && kind != TransitionKind::Enter) {
            fields["from"] = JVal::str(screen_for_phase(old));
        }
        fields["raw"] = JVal::str(phase_name(next));
        fields["stack_depth"] = JVal::integer(static_cast<long long>(stack_.size()));
        add_record(std::move(fields));
        ++counters_["states"];
        state_sequence_.push_back(phase_name(next));
        screens_seen_.insert(screen_for_phase(next));

        enter_phase(next, old, tick);
    }
}

void Harness::enter_phase(Phase next, Phase old, int tick) {
    switch (next) {
    case Phase::BootChecks: enter_boot_checks(tick); break;
    case Phase::LanguageSelect: enter_language_select(tick); break;
    case Phase::Splash: enter_splash(tick); break;
    case Phase::BootNotice: enter_notice(tick); break;
    case Phase::BootLogo: enter_logo(tick); break;
    case Phase::Title: enter_title(old, tick); break;
    case Phase::Gameplay: enter_gameplay(tick); break;
    case Phase::Settings: enter_settings(tick); break;
    case Phase::Pause: enter_pause(old, tick); break;
    case Phase::Error: enter_error(tick); break;
    case Phase::None: break;
    }
}

void Harness::enter_boot_checks(int tick) {
    (void)tick;
    assets_launched_ = 0;
    assets_loaded_emitted_ = false;
    splash_done_ = false;
    error_code_.clear();
    error_detail_.clear();

    const gameplay::boot::BootSaveLoadResult loaded = store_->load();
    std::string load_result = "missing";
    if (loaded.status == gameplay::boot::BootSaveStatus::Ok) {
        boot_data_ = loaded.data;
        load_result = "ok";
    } else if (loaded.status == gameplay::boot::BootSaveStatus::NotFound) {
        boot_data_ = gameplay::boot::BootSystemData{};
        load_result = "missing";
    } else {
        load_result = (loaded.status == gameplay::boot::BootSaveStatus::Corrupt) ? "corrupt"
                                                                                : "error";
        boot_data_ = gameplay::boot::BootSystemData{};
        FileInfo fi;
        if (use_persistence_) fi = file_info(persistence_->paths().system_path());
        add_save("load", "system", load_result, use_persistence_ ? &fi : nullptr);
        fail("save_read_failed",
             loaded.error.empty()
                 ? ("system save " + load_result)
                 : loaded.error);
        return;
    }
    {
        FileInfo fi;
        if (use_persistence_ && load_result == "ok") {
            fi = file_info(persistence_->paths().system_path());
        }
        add_save("load", "system", load_result,
                 (use_persistence_ && load_result == "ok") ? &fi : nullptr);
    }

    saved_language_valid_ = boot_data_.has_saved_language &&
                            gameplay::boot::find_language(boot_data_.language_code) != nullptr;
    std::string language;
    if (saved_language_valid_) {
        language = boot_data_.language_code;
    } else if (!scenario_.options.system_language.empty() &&
               gameplay::boot::find_language(scenario_.options.system_language) != nullptr) {
        language = scenario_.options.system_language;
    } else if (gameplay::boot::find_language(config_.default_language) != nullptr) {
        language = config_.default_language;
    } else {
        language = "en";
    }
    if (!loc_ui::apply_boot_language(*loc_, language)) {
        fail("language_apply_failed", "cannot apply boot language " + language);
        return;
    }
    active_language_ = language;
    needs_language_select_ = !scenario_.options.no_language_select && !saved_language_valid_;
    should_play_ =
        scenario_.options.replay_boot_flow || !boot_data_.has_played_boot_flow;
    title_continue_enabled_ = boot_data_.has_game_save;
    highlighted_language_ = gameplay::boot::language_index(language);
    if (highlighted_language_ < 0) highlighted_language_ = 0;

    std::map<std::string, JVal> data;
    data["should_play_boot_flow"] = JVal::boolean(should_play_);
    data["needs_language_select"] = JVal::boolean(needs_language_select_);
    data["has_played_boot_flow"] = JVal::boolean(boot_data_.has_played_boot_flow);
    data["has_saved_language"] = JVal::boolean(boot_data_.has_saved_language);
    data["has_game_save"] = JVal::boolean(boot_data_.has_game_save);
    data["language"] = JVal::str(language);
    data["save_status"] = JVal::str(load_result);
    add_event("boot_flow_decided", std::move(data));
}

void Harness::update_boot_checks(int tick) {
    (void)tick;
    const std::vector<std::string>& required = config_.required_assets;
    const int total = static_cast<int>(required.size());
    if (tick_in_phase_ == 1) {
        for (const std::string& id : required) {
            if (!source_->has_asset(id)) {
                std::map<std::string, JVal> data;
                data["asset"] = JVal::str(id);
                add_event("asset_preflight_failed", std::move(data));
                fail("asset_missing", "required asset missing: " + id);
                return;
            }
        }
    }
    if (assets_launched_ < total) {
        const std::string& id = required[static_cast<std::size_t>(assets_launched_)];
        source_->poll(kFixedDt);
        std::string err;
        if (!source_->begin_load(id, &err)) {
            std::map<std::string, JVal> data;
            data["asset"] = JVal::str(id);
            add_event("asset_load_failed", std::move(data));
            fail("asset_load_failed", id + ": " + (err.empty() ? "load failed" : err));
            return;
        }
        ++assets_launched_;
    }
    source_->poll(kFixedDt);
    int loaded = 0;
    for (const std::string& id : required) {
        if (source_->is_loaded(id)) ++loaded;
    }
    if (assets_launched_ < total || loaded != total) return;

    if (!assets_loaded_emitted_) {
        assets_loaded_emitted_ = true;
        ++counters_["assets_loaded"];
        std::map<std::string, JVal> data;
        data["loaded"] = JVal::integer(loaded);
        data["total"] = JVal::integer(total);
        data["ticks"] = JVal::integer(tick_in_phase_);
        add_event("assets_loaded", std::move(data));
    }
    const int min_loading_ticks = std::max(
        1, static_cast<int>(std::ceil(config_.timing.min_loading_seconds * kTickRate)));
    if (tick_in_phase_ < min_loading_ticks) return;

    if (needs_language_select_) {
        go(TransitionKind::Replace, Phase::LanguageSelect);
    } else {
        go(TransitionKind::Replace, next_boot_after_entry());
    }
}

void Harness::enter_language_select(int tick) {
    (void)tick;
    dg::ui::InstantiateOptions inst;
    inst.language = loc_->selected_language();
    std::string load_error;
    lang_focus_paths_.clear();
    lang_root_paths_.clear();
    if (!lang_screen_.load_extracted(catalog_, "WB_LanguageSelect", inst, &load_error)) {
        fail("screen_load_failed", "WB_LanguageSelect: " + load_error);
        return;
    }
    const std::vector<loc_ui::BootLanguageBinding> bindings =
        loc_ui::boot_language_bindings(*loc_);
    if (bindings.size() != 15) {
        fail("screen_load_failed",
             "expected 15 boot language bindings, got " + std::to_string(bindings.size()));
        return;
    }
    for (std::size_t i = 0; i < bindings.size(); ++i) {
        const std::string child_name = "Lang_" + std::to_string(i);
        std::string append_error;
        const int idx = lang_screen_.append_template_child(kLangParent, catalog_, kLangTemplate,
                                                           child_name, inst, &append_error);
        if (idx < 0) {
            fail("screen_load_failed", "WB_LanguageSelect append " + child_name + ": " +
                                           append_error);
            return;
        }
        const std::string root_path =
            lang_screen_.model().nodes[static_cast<std::size_t>(idx)].path;
        lang_root_paths_.push_back(root_path);
        std::string label = bindings[i].resolved_label;
        if (label.empty()) label = bindings[i].ui_label;
        if (label.empty()) label = bindings[i].boot_code;
        const std::string nav_text_path = root_path + "/Overlay_Root/NavButton/NavText";
        if (!lang_screen_.set_text(nav_text_path, label)) {
            fail("screen_load_failed", "missing text node " + nav_text_path);
            return;
        }
        const std::string nav_path = root_path + "/Overlay_Root/NavButton";
        lang_focus_paths_.push_back(lang_screen_.find_node(nav_path) >= 0 ? nav_path : root_path);
    }
    decide_focus_path_ =
        lang_screen_.find_node(kLangDecideNav) >= 0 ? std::string(kLangDecideNav)
                                                    : std::string(kLangDecideRoot);
    const int initial = (highlighted_language_ >= 0 &&
                         highlighted_language_ < static_cast<int>(lang_focus_paths_.size()))
                            ? highlighted_language_
                            : 0;
    if (!lang_screen_.focus_path(lang_focus_paths_[static_cast<std::size_t>(initial)])) {
        fail("screen_load_failed", "cannot focus language button " + std::to_string(initial));
        return;
    }
    std::map<std::string, JVal> data;
    data["languages"] = JVal::integer(static_cast<long long>(bindings.size()));
    data["highlighted"] = JVal::integer(highlighted_language_);
    data["active_language"] = JVal::str(active_language_);
    add_event("language_select_opened", std::move(data));
    capture_snapshot("language_select", "boot", lang_screen_);
}

int language_index_for_focus(const std::vector<std::string>& paths, const std::string& focus) {
    for (std::size_t i = 0; i < paths.size(); ++i) {
        if (paths[i] == focus) return static_cast<int>(i);
    }
    return -1;
}

void Harness::handle_language_select(input::LogicalAction action, int tick) {
    (void)tick;
    dg::ui::NavDirection dir;
    if (nav_from_action(action, &dir)) {
        if (lang_screen_.move_focus(dir)) report_focus("boot", lang_screen_);
        return;
    }
    if (action == input::LogicalAction::Confirm) {
        const std::string focus = focused_path(lang_screen_);
        int idx = language_index_for_focus(lang_focus_paths_, focus);
        if (idx < 0) idx = language_index_for_focus(lang_root_paths_, focus);
        if (idx >= 0) {
            highlighted_language_ = idx;
            const auto& langs = gameplay::boot::supported_languages();
            const std::string code(langs[static_cast<std::size_t>(idx)].code);
            std::map<std::string, JVal> data;
            data["index"] = JVal::integer(idx);
            data["code"] = JVal::str(code);
            add_event("language_highlighted", std::move(data));
            return;
        }
        if (focus == decide_focus_path_) {
            const auto& langs = gameplay::boot::supported_languages();
            int chosen = highlighted_language_;
            if (chosen < 0 || chosen >= static_cast<int>(langs.size())) chosen = 0;
            const std::string code(langs[static_cast<std::size_t>(chosen)].code);
            if (!loc_ui::apply_boot_language(*loc_, code)) {
                fail("language_apply_failed", "cannot apply language " + code);
                return;
            }
            gameplay::boot::BootSystemData next = boot_data_;
            next.has_saved_language = true;
            next.language_code = code;
            const std::string ui_language = loc_->selected_language();
            const gameplay::boot::BootSystemData previous = boot_data_;
            boot_data_ = next;
            if (!save_boot_data("language_select")) {
                boot_data_ = previous;
                return;
            }
            active_language_ = code;
            ++counters_["language_select_confirms"];
            std::map<std::string, JVal> data;
            data["language"] = JVal::str(code);
            data["ui_language"] = JVal::str(ui_language);
            data["index"] = JVal::integer(chosen);
            data["source"] = JVal::str("language_select");
            add_event("language_applied", std::move(data));
            go(TransitionKind::Replace, next_boot_after_entry());
        }
        return;
    }
    if (action == input::LogicalAction::Cancel || action == input::LogicalAction::Menu) {
        ++ignored_inputs_;
        ++counters_["ignored_inputs"];
        std::map<std::string, JVal> data;
        data["phase"] = JVal::str("language_select");
        data["action"] = JVal::str(input::logical_action_name(action));
        data["ticks_in_state"] = JVal::integer(tick_in_phase_);
        add_event("input_ignored", std::move(data));
    }
}

void Harness::enter_splash(int tick) {
    (void)tick;
    std::map<std::string, JVal> data;
    data["ticks"] = JVal::integer(splash_ticks_);
    data["skippable"] = JVal::boolean(config_.splash_skippable);
    add_event("splash_started", std::move(data));
}

void Harness::update_splash(int tick, const std::vector<input::LogicalAction>& pressed) {
    (void)tick;
    for (input::LogicalAction action : pressed) {
        if (action == input::LogicalAction::Confirm || action == input::LogicalAction::Cancel ||
            action == input::LogicalAction::Menu) {
            if (config_.splash_skippable) {
                splash_done_ = true;
                std::map<std::string, JVal> data;
                data["skipped"] = JVal::boolean(true);
                data["ticks_in_state"] = JVal::integer(tick_in_phase_);
                add_event("splash_finished", std::move(data));
                go(TransitionKind::Replace, next_boot_after_entry());
                return;
            }
        }
    }
    if (tick_in_phase_ >= splash_ticks_) {
        splash_done_ = true;
        std::map<std::string, JVal> data;
        data["skipped"] = JVal::boolean(false);
        data["ticks_in_state"] = JVal::integer(tick_in_phase_);
        add_event("splash_finished", std::move(data));
        go(TransitionKind::Replace, next_boot_after_entry());
    }
}

void Harness::enter_notice(int tick) {
    dg::ui::InstantiateOptions inst;
    inst.language = loc_->selected_language();
    std::string load_error;
    if (!notice_screen_.load_extracted(catalog_, "WB_Boot", inst, &load_error)) {
        fail("screen_load_failed", "WB_Boot: " + load_error);
        return;
    }
    const int h_idx = notice_screen_.find_node("Root/Attention/TextBlock_Heading");
    const int b_idx = notice_screen_.find_node("Root/Attention/TextBlock_Body");
    std::string heading = h_idx >= 0 ? notice_screen_.node_text(h_idx) : std::string();
    std::string body = b_idx >= 0 ? notice_screen_.node_text(b_idx) : std::string();
    if (heading.empty()) {
        heading = loc_ui::resolve_boot_notice(*loc_, config_.notice_heading_key,
                                              loc_->selected_language())
                      .text;
    }
    if (body.empty()) {
        body = loc_ui::resolve_boot_notice(*loc_, config_.notice_body_key,
                                           loc_->selected_language())
                   .text;
    }
    if ((heading.empty() && body.empty()) && !boot_options_.notice_text.empty()) {
        heading = boot_options_.notice_text;
    }
    notice_heading_ = heading;
    notice_body_ = body;

    // WB_Boot.RequestStart opens the confirmed Fam standby clip for the notice
    // widget; failure is non-fatal (no error-handling branch is evidenced) and
    // the Start_INST 5.5 s timeline still drives the auto-advance gate.
    notice_media_uri_ = config_.notice_movie;
    notice_media_asset_ = asset_name_from_uri(config_.notice_movie);
    notice_media_duration_ticks_ = 0;
    notice_media_play_tick_ = -1;
    notice_media_finish_tick_ = -1;
    notice_media_finish_reason_.clear();
    notice_media_playing_ = false;
    std::string media_err;
    if (media_->play(config_.notice_movie,
                     config_.confirmed_notice_timeline.fam_clip_seconds, &media_err)) {
        notice_media_playing_ = true;
        notice_media_duration_ticks_ = static_cast<int>(std::llround(
            media_->duration_seconds() * static_cast<double>(kTickRate)));
        if (notice_media_duration_ticks_ <= 0) {
            notice_media_duration_ticks_ = static_cast<int>(std::llround(
                config_.confirmed_notice_timeline.fam_clip_seconds * kTickRate));
        }
        notice_media_play_tick_ = tick;
        add_video("play", notice_media_asset_, notice_media_duration_ticks_, 0);
    } else {
        notice_media_finish_tick_ = tick;
        notice_media_finish_reason_ = "play_failed";
        std::map<std::string, JVal> media_data;
        media_data["uri"] = JVal::str(config_.notice_movie);
        media_data["error"] = JVal::str(trim_detail(media_err, 400));
        add_event("notice_media_failed", std::move(media_data));
    }

    std::map<std::string, JVal> data;
    data["heading_key"] = JVal::str(config_.notice_heading_key);
    data["body_key"] = JVal::str(config_.notice_body_key);
    data["min_input_ticks"] = JVal::integer(min_input_ticks_);
    data["auto_gate_ticks"] = JVal::integer(auto_gate_ticks_);
    data["auto_advance"] = JVal::boolean(config_.notice_auto_advance);
    data["language"] = JVal::str(loc_->selected_language());
    data["media_asset"] = JVal::str(notice_media_asset_);
    data["media_uri"] = JVal::str(notice_media_uri_);
    data["media_duration_ticks"] = JVal::integer(notice_media_duration_ticks_);
    data["media_playing"] = JVal::boolean(notice_media_playing_);
    add_event("notice_entered", std::move(data));
    capture_snapshot("boot_notice", "boot", notice_screen_);
}

void Harness::update_notice(int tick, const std::vector<input::LogicalAction>& pressed) {
    for (input::LogicalAction action : pressed) {
        if (action != input::LogicalAction::Confirm &&
            action != input::LogicalAction::Cancel) {
            continue;
        }
        if (tick_in_phase_ < min_input_ticks_) {
            ++ignored_inputs_;
            ++counters_["ignored_inputs"];
            std::map<std::string, JVal> data;
            data["phase"] = JVal::str("boot_notice");
            data["action"] = JVal::str(input::logical_action_name(action));
            data["ticks_in_state"] = JVal::integer(tick_in_phase_);
            add_event("input_ignored", std::move(data));
            return;
        }
        ++counters_["notice_skips"];
        if (notice_media_playing_) {
            media_->stop();
            notice_media_playing_ = false;
            notice_media_finish_tick_ = tick;
            notice_media_finish_reason_ = "input_skip";
            add_video("skip", notice_media_asset_, tick_in_phase_, -1);
        }
        std::map<std::string, JVal> data;
        data["source"] = JVal::str("input");
        data["action"] = JVal::str(input::logical_action_name(action));
        data["ticks_in_state"] = JVal::integer(tick_in_phase_);
        add_event("notice_skipped", std::move(data));
        go(TransitionKind::Replace, Phase::BootLogo);
        return;
    }
    if (notice_media_playing_) {
        std::string media_err;
        const gameplay::boot::BootMediaStatus status = media_->update(kFixedDt, &media_err);
        if (status == gameplay::boot::BootMediaStatus::Failed) {
            notice_media_playing_ = false;
            notice_media_finish_tick_ = tick;
            notice_media_finish_reason_ = "media_failed";
            std::map<std::string, JVal> data;
            data["uri"] = JVal::str(notice_media_uri_);
            data["error"] = JVal::str(trim_detail(media_err, 400));
            add_event("notice_media_failed", std::move(data));
        } else if (status == gameplay::boot::BootMediaStatus::Finished) {
            notice_media_playing_ = false;
            notice_media_finish_tick_ = tick;
            notice_media_finish_reason_ = "media_end";
            add_video("end", notice_media_asset_, tick_in_phase_, -1);
            std::map<std::string, JVal> data;
            data["asset"] = JVal::str(notice_media_asset_);
            data["ticks_in_state"] = JVal::integer(tick_in_phase_);
            add_event("notice_media_finished", std::move(data));
        }
    }
    if (tick_in_phase_ >= auto_gate_ticks_) {
        if (notice_media_playing_) {
            media_->stop();
            notice_media_playing_ = false;
            notice_media_finish_tick_ = tick;
            notice_media_finish_reason_ = "auto_advance";
            add_video("skip", notice_media_asset_, tick_in_phase_, -1);
        }
        std::map<std::string, JVal> data;
        data["source"] = JVal::str("auto");
        data["ticks_in_state"] = JVal::integer(tick_in_phase_);
        add_event("notice_auto_advanced", std::move(data));
        go(TransitionKind::Replace, Phase::BootLogo);
    }
}

void Harness::enter_logo(int tick) {
    const gameplay::boot::LogoVariant variant =
        gameplay::boot::logo_variant_for_language(active_language_);
    std::string uri;
    switch (variant) {
    case gameplay::boot::LogoVariant::JP: uri = config_.logo_movie_jp; break;
    case gameplay::boot::LogoVariant::SC: uri = config_.logo_movie_sc; break;
    case gameplay::boot::LogoVariant::EN:
    default: uri = config_.logo_movie_en; break;
    }
    std::string err;
    if (!media_->play(uri, config_.timing.logo_fallback_duration_seconds, &err)) {
        std::map<std::string, JVal> data;
        data["uri"] = JVal::str(uri);
        data["error"] = JVal::str(trim_detail(err, 400));
        add_event("logo_play_failed", std::move(data));
        fail("media_playback_failed", err.empty() ? ("cannot play " + uri) : err);
        return;
    }
    logo_variant_ = gameplay::boot::logo_variant_name(variant);
    logo_uri_ = uri;
    logo_asset_ = asset_name_from_uri(uri);
    logo_duration_ticks_ = static_cast<int>(
        std::llround(media_->duration_seconds() * static_cast<double>(kTickRate)));
    if (logo_duration_ticks_ <= 0) {
        logo_duration_ticks_ = static_cast<int>(std::llround(
            config_.timing.logo_fallback_duration_seconds * kTickRate));
    }
    logo_play_tick_ = tick;
    add_video("play", logo_asset_, logo_duration_ticks_, 0);

    std::map<std::string, JVal> data;
    data["variant"] = JVal::str(logo_variant_);
    data["uri"] = JVal::str(uri);
    data["asset"] = JVal::str(logo_asset_);
    data["duration_ticks"] = JVal::integer(logo_duration_ticks_);
    add_event("logo_started", std::move(data));

    dg::ui::InstantiateOptions inst;
    inst.language = loc_->selected_language();
    std::string load_error;
    if (!logo_screen_.load_extracted(catalog_, "WB_Title_Logo", inst, &load_error)) {
        fail("screen_load_failed", "WB_Title_Logo: " + load_error);
        return;
    }
    capture_snapshot("boot_logo", "video", logo_screen_);
}

void Harness::update_logo(int tick, const std::vector<input::LogicalAction>& pressed) {
    for (input::LogicalAction action : pressed) {
        if (action != input::LogicalAction::Confirm &&
            action != input::LogicalAction::Cancel) {
            continue;
        }
        if (tick_in_phase_ < min_input_ticks_) {
            ++ignored_inputs_;
            ++counters_["ignored_inputs"];
            std::map<std::string, JVal> data;
            data["phase"] = JVal::str("boot_logo");
            data["action"] = JVal::str(input::logical_action_name(action));
            data["ticks_in_state"] = JVal::integer(tick_in_phase_);
            add_event("input_ignored", std::move(data));
            return;
        }
        media_->stop();
        ++counters_["logo_skips"];
        logo_finish_tick_ = tick;
        logo_finish_reason_ = "input_skip";
        add_video("skip", logo_asset_, tick_in_phase_, -1);
        std::map<std::string, JVal> data;
        data["reason"] = JVal::str("input_skip");
        data["action"] = JVal::str(input::logical_action_name(action));
        data["ticks_in_state"] = JVal::integer(tick_in_phase_);
        add_event("logo_finished", std::move(data));
        go(TransitionKind::Replace, Phase::Title);
        return;
    }
    std::string err;
    const gameplay::boot::BootMediaStatus status = media_->update(kFixedDt, &err);
    if (status == gameplay::boot::BootMediaStatus::Failed) {
        fail("media_playback_failed", err.empty() ? "logo media playback failed" : err);
        return;
    }
    if (status == gameplay::boot::BootMediaStatus::Finished) {
        logo_finish_tick_ = tick;
        logo_finish_reason_ = "media_end";
        add_video("end", logo_asset_, tick_in_phase_, -1);
        std::map<std::string, JVal> data;
        data["reason"] = JVal::str("media_end");
        data["ticks_in_state"] = JVal::integer(tick_in_phase_);
        add_event("logo_finished", std::move(data));
        go(TransitionKind::Replace, Phase::Title);
    }
}

bool Harness::save_boot_data(const char* context) {
    std::string err;
    const bool ok = store_->save(boot_data_, &err);
    if (ok) {
        ++counters_["save_writes"];
        if (use_persistence_) {
            const FileInfo fi = file_info(persistence_->paths().system_path());
            add_save("save", "system", "ok", fi.present ? &fi : nullptr);
        } else {
            add_save("save", "system", "ok", nullptr);
        }
        return true;
    }
    add_save("save", "system", "error", nullptr);
    fail("save_write_failed",
         std::string("system save failed (") + context + "): " +
             (err.empty() ? "unknown error" : err));
    return false;
}

void Harness::enter_title(Phase old, int tick) {
    if (old == Phase::BootLogo) {
        gameplay::boot::BootSystemData next = boot_data_;
        next.has_played_boot_flow = true;
        const gameplay::boot::BootSystemData previous = boot_data_;
        boot_data_ = next;
        if (!save_boot_data("boot_flow_complete")) {
            boot_data_ = previous;
            return;
        }
        std::map<std::string, JVal> data;
        data["language"] = JVal::str(active_language_);
        data["has_played_boot_flow"] = JVal::boolean(true);
        add_event("boot_flow_complete", std::move(data));
    }
    // Returning from Settings re-opens WB_Title in the (possibly new) UI
    // language. Keep the user's focus when it is still an enabled entry.
    const std::string previous_focus =
        (old == Phase::Settings) ? focused_path(title_screen_) : std::string();

    dg::ui::InstantiateOptions inst;
    inst.language = loc_->selected_language();
    std::string err;
    if (!title_screen_.load_extracted(catalog_, "WB_Title", inst, &err)) {
        fail("screen_load_failed", "WB_Title: " + err);
        return;
    }
    title_new_game_label_ = first_text_under(title_screen_, "Root/VerticalBox_0/Button_NewGame");
    title_continue_label_ = first_text_under(title_screen_, "Root/VerticalBox_0/Button_Continue");
    title_settings_label_ = first_text_under(title_screen_, "Root/VerticalBox_0/Button_Setting");
    title_exit_label_ = first_text_under(title_screen_, "Root/VerticalBox_0/Button_Exit");

    title_enabled_.clear();
    title_enabled_.push_back(kTitleNewGame);
    if (title_continue_enabled_) title_enabled_.push_back(kTitleContinue);
    title_enabled_.push_back(kTitleSetting);
    title_enabled_.push_back(kTitleExit);
    title_focus_index_ = 0;
    for (std::size_t i = 0; i < title_enabled_.size(); ++i) {
        if (!previous_focus.empty() && title_enabled_[i] == previous_focus) {
            title_focus_index_ = static_cast<int>(i);
            break;
        }
    }
    title_screen_.focus_path(title_enabled_[static_cast<std::size_t>(title_focus_index_)]);

    std::map<std::string, JVal> data;
    data["continue_enabled"] = JVal::boolean(title_continue_enabled_);
    data["new_game_label"] = JVal::str(title_new_game_label_);
    data["continue_label"] = JVal::str(title_continue_label_);
    data["settings_label"] = JVal::str(title_settings_label_);
    data["exit_label"] = JVal::str(title_exit_label_);
    data["language"] = JVal::str(loc_->selected_language());
    add_event("title_entered", std::move(data));
    (void)tick;
    capture_snapshot("title", "title", title_screen_);
}

void Harness::handle_title(input::LogicalAction action, int tick) {
    (void)tick;
    if (action == input::LogicalAction::Up || action == input::LogicalAction::Down) {
        const int count = static_cast<int>(title_enabled_.size());
        if (count <= 0) return;
        if (action == input::LogicalAction::Down) {
            title_focus_index_ = (title_focus_index_ + 1) % count;
        } else {
            title_focus_index_ = (title_focus_index_ + count - 1) % count;
        }
        title_screen_.focus_path(title_enabled_[static_cast<std::size_t>(title_focus_index_)]);
        report_focus("title", title_screen_);
        return;
    }
    if (action != input::LogicalAction::Confirm) return;
    if (title_focus_index_ < 0 ||
        title_focus_index_ >= static_cast<int>(title_enabled_.size())) {
        return;
    }
    const std::string focus = title_enabled_[static_cast<std::size_t>(title_focus_index_)];
    std::string name;
    if (focus == kTitleNewGame) name = "new_game";
    else if (focus == kTitleContinue) name = "continue";
    else if (focus == kTitleSetting) name = "settings";
    else name = "exit";

    title_screen_.activate();
    title_screen_.clear_events();
    ++title_actions_;
    ++counters_["title_actions"];
    std::map<std::string, JVal> data;
    data["action"] = JVal::str(name);
    data["focus"] = JVal::str(focus);
    add_event("title_action", std::move(data));

    if (name == "new_game" || name == "continue") {
        pending_gameplay_action_ = name;
        go(TransitionKind::Replace, Phase::Gameplay);
    } else if (name == "settings") {
        settings_return_ = Phase::Title;
        go(TransitionKind::Push, Phase::Settings);
    } else {
        finish("quit", "");
    }
}

void Harness::enter_gameplay(int tick) {
    (void)tick;
    std::map<std::string, JVal> data;
    data["action"] = JVal::str(pending_gameplay_action_);
    data["boundary"] = JVal::str("WB_Title new/continue -> gameplay owned by host");
    add_event("gameplay_entered", std::move(data));
}

void Harness::handle_gameplay(input::LogicalAction action, int tick) {
    (void)tick;
    if (action == input::LogicalAction::Menu) {
        go(TransitionKind::Push, Phase::Pause);
    }
}

void Harness::enter_pause(Phase old, int tick) {
    (void)tick;
    pause_->set_settings_controller(settings_.get());
    if (old == Phase::Settings) {
        const bool synced = pause_->sync_embedded_settings();
        std::map<std::string, JVal> data;
        data["resynced"] = JVal::boolean(synced);
        data["focus"] = JVal::str(focused_path(pause_->runtime()));
        data["language"] = JVal::str(loc_->selected_language());
        add_event("pause_resumed_from_settings", std::move(data));
    } else {
        settings_ui::PauseStatus status;  // harness input: level=1, others 0
        pause_->set_status(status);
        if (!pause_->open()) {
            fail("screen_load_failed", "pause_menu screen definition failed to load");
            return;
        }
        ++counters_["pause_opens"];
        std::map<std::string, JVal> data;
        data["level"] = JVal::integer(status.level);
        data["max_intoxication"] = JVal::integer(status.max_intoxication);
        data["lives"] = JVal::integer(status.lives);
        data["starting_hand"] = JVal::integer(status.starting_hand);
        data["max_hand"] = JVal::integer(status.max_hand);
        data["souls"] = JVal::integer(status.souls);
        data["status_source"] = JVal::str("harness_input_not_recovered_gameplay_state");
        add_event("pause_entered", std::move(data));
    }
    capture_snapshot("pause", "pause", pause_->runtime());
}

void Harness::handle_pause_action(settings_ui::PauseAction action, int tick) {
    (void)tick;
    const std::string name = pause_action_name(action);
    pause_final_action_ = name;
    std::map<std::string, JVal> data;
    data["action"] = JVal::str(name);
    add_event("pause_action", std::move(data));
    if (action == settings_ui::PauseAction::Resume) {
        pause_->close();
        go(TransitionKind::Pop, Phase::Gameplay);
    } else if (action == settings_ui::PauseAction::ReturnToTitle) {
        pause_->close();
        go(TransitionKind::Replace, Phase::Title);
    } else if (action == settings_ui::PauseAction::QuitGame) {
        pause_->close();
        finish("quit", "");
    }
}

void Harness::handle_pause(const std::vector<input::LogicalAction>& pressed, int tick) {
    for (input::LogicalAction action : pressed) {
        dg::ui::NavDirection dir;
        const bool confirm_before = pause_->confirm_open();
        if (nav_from_action(action, &dir)) {
            pause_->move_focus(dir);
            report_focus("pause", pause_->runtime());
            continue;
        }
        if (action == input::LogicalAction::Confirm) {
            pause_->activate_focused();
            if (pause_->settings_active() && settings_->is_open()) {
                settings_return_ = Phase::Pause;
                go(TransitionKind::Push, Phase::Settings);
                return;
            }
            // Opening / cancelling the confirmation overlay or hitting a
            // no-op entry moves focus inside the pause screen (Cancel is the
            // default overlay focus); record it unless we are leaving pause.
            if (pause_->pending_action() == settings_ui::PauseAction::None &&
                pause_->is_open()) {
                report_focus("pause", pause_->runtime());
            }
        } else if (action == input::LogicalAction::Cancel ||
                   action == input::LogicalAction::Menu) {
            if (confirm_before) {
                pause_->cancel_confirm();
                report_focus("pause", pause_->runtime());
            } else {
                pause_->activate_path(settings_ui::pause_paths::kBackButton);
            }
        } else {
            continue;
        }
        if (pause_->has_pending_trick_list_request()) {
            pause_->take_trick_list_request();
            ++counters_["trick_list_requests"];
            add_event("trick_list_requested", {});
        }
        const settings_ui::PauseAction pending = pause_->pending_action();
        if (pending != settings_ui::PauseAction::None) {
            handle_pause_action(pause_->take_action(), tick);
            return;
        }
    }
}

void Harness::enter_settings(int tick) {
    (void)tick;
    if (!settings_->is_open()) {
        std::string err;
        if (!settings_->open(&err)) {
            fail("screen_load_failed", "settings screen: " + (err.empty() ? "open failed" : err));
            return;
        }
    }
    ++counters_["settings_opens"];
    std::map<std::string, JVal> data;
    data["from"] = JVal::str(phase_name(settings_return_));
    data["editable"] = JVal::boolean(settings_->is_editable());
    data["language"] = JVal::str(loc_->selected_language());
    add_event("settings_opened", std::move(data));
    capture_snapshot("settings", "settings", settings_->runtime());
}

void Harness::emit_persistence_save_records(bool include_system) {
    const FileInfo settings_fi = file_info(persistence_->paths().settings_path());
    add_save("save", "settings", "ok", settings_fi.present ? &settings_fi : nullptr);
    if (include_system) {
        const FileInfo system_fi = file_info(persistence_->paths().system_path());
        add_save("save", "system", "ok", system_fi.present ? &system_fi : nullptr);
    }
}

void Harness::handle_settings_closed(int tick) {
    (void)tick;
    std::map<std::string, JVal> data;
    data["from"] = JVal::str(phase_name(settings_return_));
    data["ui_language"] = JVal::str(loc_->selected_language());
    data["language"] = JVal::str(active_language_);
    add_event("settings_closed", std::move(data));
    if (settings_return_ == Phase::Pause) {
        go(TransitionKind::Pop, Phase::Pause);
    } else {
        go(TransitionKind::Pop, Phase::Title);
    }
}

void Harness::handle_settings(const std::vector<input::LogicalAction>& pressed, int tick) {
    for (input::LogicalAction action : pressed) {
        const std::string focus_before = focused_path(settings_->runtime());
        const bool confirm_before = settings_->confirm_open();
        dg::ui::NavDirection dir;
        if (nav_from_action(action, &dir)) {
            settings_->move_focus(dir);
            report_focus("settings", settings_->runtime());
            continue;
        }
        if (action == input::LogicalAction::TabLeft ||
            action == input::LogicalAction::TabRight) {
            const settings_ui::SettingCategory current = settings_->active_tab();
            settings_ui::SettingCategory next = current;
            const bool forward = action == input::LogicalAction::TabRight;
            if (current == settings_ui::SettingCategory::General) {
                next = forward ? settings_ui::SettingCategory::Sound
                               : settings_ui::SettingCategory::Language;
            } else if (current == settings_ui::SettingCategory::Sound) {
                next = forward ? settings_ui::SettingCategory::Language
                               : settings_ui::SettingCategory::General;
            } else {
                next = forward ? settings_ui::SettingCategory::General
                               : settings_ui::SettingCategory::Sound;
            }
            settings_->select_tab(next);
            const char* next_tab_path = nullptr;
            if (next == settings_ui::SettingCategory::General) {
                next_tab_path = settings_ui::settings_paths::kTabGeneralButton;
            } else if (next == settings_ui::SettingCategory::Sound) {
                next_tab_path = settings_ui::settings_paths::kTabSoundButton;
            } else {
                next_tab_path = settings_ui::settings_paths::kTabLanguageButton;
            }
            // Keep focus coherent when the user was standing on a tab button;
            // from a page row the tab strip is switched without moving focus
            // (documented host convenience over Q/R mapped to TabLeft/TabRight).
            if (focus_before == settings_ui::settings_paths::kTabGeneralButton ||
                focus_before == settings_ui::settings_paths::kTabSoundButton ||
                focus_before == settings_ui::settings_paths::kTabLanguageButton) {
                settings_->focus_path(next_tab_path);
            }
            std::map<std::string, JVal> data;
            data["tab"] = JVal::str(settings_ui::setting_category_token(next));
            data["source"] = JVal::str(forward ? "tab_right" : "tab_left");
            data["host_convenience"] = JVal::boolean(true);
            add_event("settings_tab", std::move(data));
            report_focus("settings", settings_->runtime());
            continue;
        }
        if (action == input::LogicalAction::Confirm) {
            const std::string lang_before = loc_->selected_language();
            const settings_ui::SettingCategory tab_before = settings_->active_tab();
            const bool was_yes = focus_before == settings_ui::settings_paths::kConfirmYesButton;
            settings_->activate_focused();
            if (settings_->is_open() && settings_->active_tab() != tab_before) {
                // A tab button was activated directly (table-driven nav).
                std::map<std::string, JVal> data;
                data["tab"] = JVal::str(settings_ui::setting_category_token(settings_->active_tab()));
                data["source"] = JVal::str("tab_button");
                data["host_convenience"] = JVal::boolean(false);
                add_event("settings_tab", std::move(data));
            }
            if (settings_->confirm_open()) {
                if (was_yes) {
                    const settings_ui::ApplyOutcome failed = settings_->last_apply_outcome();
                    std::map<std::string, JVal> data;
                    data["outcome"] = JVal::str(apply_outcome_name(failed));
                    data["error"] = JVal::str(trim_detail(settings_->last_error(), 400));
                    add_event("settings_apply_failed", std::move(data));
                    if (failed == settings_ui::ApplyOutcome::SettingsWriteFailed ||
                        failed == settings_ui::ApplyOutcome::LanguageFailed) {
                        add_save("save", "settings", "error", nullptr);
                    }
                } else {
                    report_focus("settings", settings_->runtime());
                }
            } else if (confirm_before) {
                if (was_yes) {
                    const settings_ui::ApplyOutcome outcome = settings_->last_apply_outcome();
                    if (outcome == settings_ui::ApplyOutcome::Ok) {
                        const std::string lang_after = loc_->selected_language();
                        std::map<std::string, JVal> data;
                        data["outcome"] = JVal::str("ok");
                        data["language_before"] = JVal::str(lang_before);
                        data["language_after"] = JVal::str(lang_after);
                        data["dirty_after"] = JVal::integer(
                            static_cast<long long>(settings_->dirty_setting_count()));
                        add_event("settings_applied", std::move(data));
                        ++counters_["settings_applies"];
                        const bool language_changed = lang_after != lang_before;
                        emit_persistence_save_records(language_changed);
                        if (language_changed) {
                            ++counters_["settings_language_changes"];
                            const std::string boot_code =
                                loc_ui::boot_language_code_for(*loc_, lang_after);
                            if (!boot_code.empty()) {
                                active_language_ = boot_code;
                                boot_data_.language_code = boot_code;
                                boot_data_.has_saved_language = true;
                            }
                        }
                        report_focus("settings", settings_->runtime());
                    } else if (outcome == settings_ui::ApplyOutcome::NoChanges) {
                        std::map<std::string, JVal> data;
                        data["outcome"] = JVal::str("no_changes");
                        add_event("settings_applied", std::move(data));
                        report_focus("settings", settings_->runtime());
                    } else {
                        std::map<std::string, JVal> data;
                        data["outcome"] = JVal::str(apply_outcome_name(outcome));
                        data["error"] = JVal::str(trim_detail(settings_->last_error(), 400));
                        add_event("settings_apply_failed", std::move(data));
                    }
                } else {
                    add_event("settings_confirm_cancelled", {});
                    report_focus("settings", settings_->runtime());
                }
            } else {
                report_focus("settings", settings_->runtime());
            }
        } else if (action == input::LogicalAction::Cancel ||
                   action == input::LogicalAction::Menu) {
            const bool was_confirm = settings_->confirm_open();
            settings_->back();
            if (was_confirm && !settings_->confirm_open() && settings_->is_open()) {
                add_event("settings_confirm_cancelled", {});
            }
            if (settings_->is_open()) {
                report_focus("settings", settings_->runtime());
            }
        }
        if (!settings_->is_open()) {
            handle_settings_closed(tick);
            return;
        }
    }
}

void Harness::enter_error(int tick) {
    (void)tick;
    std::map<std::string, JVal> data;
    data["code"] = JVal::str(error_code_);
    data["detail"] = JVal::str(error_detail_);
    data["from"] = JVal::str(error_from_phase_);
    add_event("error_entered", std::move(data));
}

void Harness::handle_error(input::LogicalAction action, int tick) {
    (void)tick;
    if (action == input::LogicalAction::Confirm) {
        const std::string code = error_code_;
        std::map<std::string, JVal> data;
        data["code"] = JVal::str(code);
        add_event("error_retry", std::move(data));
        ++counters_["error_retries"];
        ++ignored_inputs_;
        error_code_.clear();
        error_detail_.clear();
        go(TransitionKind::Replace, Phase::BootChecks);
        return;
    }
    if (action == input::LogicalAction::Cancel) {
        std::map<std::string, JVal> data;
        data["code"] = JVal::str(error_code_);
        add_event("error_quit", std::move(data));
        finish("quit", "");
    }
}

void Harness::update_phase(int tick, const std::vector<input::LogicalAction>& pressed) {
    switch (phase_) {
    case Phase::BootChecks:
        update_boot_checks(tick);
        break;
    case Phase::LanguageSelect:
        for (input::LogicalAction action : pressed) {
            handle_language_select(action, tick);
            if (pending_transition_ || finished_) break;
        }
        break;
    case Phase::Splash:
        update_splash(tick, pressed);
        break;
    case Phase::BootNotice:
        update_notice(tick, pressed);
        break;
    case Phase::BootLogo:
        update_logo(tick, pressed);
        break;
    case Phase::Title:
        for (input::LogicalAction action : pressed) {
            handle_title(action, tick);
            if (pending_transition_ || finished_) break;
        }
        break;
    case Phase::Gameplay:
        for (input::LogicalAction action : pressed) {
            handle_gameplay(action, tick);
            if (pending_transition_ || finished_) break;
        }
        break;
    case Phase::Settings:
        handle_settings(pressed, tick);
        break;
    case Phase::Pause:
        handle_pause(pressed, tick);
        break;
    case Phase::Error:
        for (input::LogicalAction action : pressed) {
            handle_error(action, tick);
            if (pending_transition_ || finished_) break;
        }
        break;
    case Phase::None:
        break;
    }
}

// ---------------------------------------------------------------------------
// Script driver
// ---------------------------------------------------------------------------

const dg::ui::ScreenRuntime* Harness::active_runtime() const {
    switch (phase_) {
    case Phase::LanguageSelect: return &lang_screen_;
    case Phase::BootNotice: return &notice_screen_;
    case Phase::BootLogo: return &logo_screen_;
    case Phase::Title: return &title_screen_;
    case Phase::Settings: return settings_ ? &settings_->runtime() : nullptr;
    case Phase::Pause: return pause_ ? &pause_->runtime() : nullptr;
    default: return nullptr;
    }
}

std::string Harness::active_focus_path() const {
    const dg::ui::ScreenRuntime* runtime = active_runtime();
    return runtime != nullptr ? focused_path(*runtime) : std::string();
}

bool Harness::script_condition_met(const ScriptStep& step, int tick) const {
    const Phase want = phase_from_name(step.wait_state);
    if (want == Phase::None || want != phase_) return false;
    const int elapsed = tick - phase_enter_tick_;
    if (elapsed < step.min_ticks) return false;
    if (!step.wait_focus.empty() && active_focus_path() != step.wait_focus) return false;
    return true;
}

bool Harness::driver_prepare(int tick, TickInput* out) {
    *out = TickInput{};
    if (script_done_) {
        finish("error", "script completed without a terminal action");
        ticks_ = tick + 1;
        last_tick_ = tick;
        return false;
    }
    const ScriptStep& step = scenario_.steps[static_cast<std::size_t>(script_step_)];
    if (keys_active_) {
        const std::string& key_name = step.keys[static_cast<std::size_t>(key_index_)];
        input::Key key = input::Key::Enter;
        key_from_name(key_name, &key);
        if (key_phase_ == 0) {
            if (key_ticks_ == 0) {
                out->down_key = key_name;
                ++counters_["script_keys"];
            }
            out->raw.keyboard.set(key);
            ++key_ticks_;
            if (key_ticks_ >= step.hold_frames) {
                key_phase_ = 1;
                key_ticks_ = 0;
                last_released_key_ = key_name;
            }
        } else {
            if (key_ticks_ == 0) out->up_key = key_name;
            ++key_ticks_;
            const int gap = std::max(1, step.gap_frames);
            if (key_ticks_ >= gap) {
                ++key_index_;
                key_ticks_ = 0;
                key_phase_ = 0;
                if (key_index_ >= static_cast<int>(step.keys.size())) {
                    keys_active_ = false;
                    ++script_step_;
                    script_wait_ticks_ = 0;
                    script_armed_ = false;
                    if (script_step_ >= static_cast<int>(scenario_.steps.size())) {
                        script_done_ = true;
                    }
                }
            }
        }
        return true;
    }

    if (script_step_ >= static_cast<int>(scenario_.steps.size())) {
        script_done_ = true;
        finish("error", "script completed without a terminal action");
        ticks_ = tick + 1;
        last_tick_ = tick;
        return false;
    }
    if (!script_armed_) {
        if (script_condition_met(step, tick)) {
            script_armed_ = true;
            if (!step.note.empty()) {
                script_notes_.push_back(step.note);
                std::map<std::string, JVal> data;
                data["step"] = JVal::integer(script_step_);
                data["note"] = JVal::str(trim_detail(step.note, 160));
                data["state"] = JVal::str(phase_name(phase_));
                add_event("script_note", std::move(data));
                ++counters_["script_notes"];
            }
            if (step.keys.empty()) {
                ++script_step_;
                script_wait_ticks_ = 0;
                script_armed_ = false;
                if (script_step_ >= static_cast<int>(scenario_.steps.size())) {
                    script_done_ = true;
                }
                return true;
            }
            keys_active_ = true;
            key_index_ = 0;
            key_phase_ = 0;
            key_ticks_ = 0;
            return driver_prepare(tick, out);
        }
        ++script_wait_ticks_;
        if (script_wait_ticks_ > step.timeout_ticks) {
            std::map<std::string, JVal> data;
            data["step"] = JVal::integer(script_step_);
            data["wait_state"] = JVal::str(step.wait_state);
            data["wait_focus"] = JVal::str(step.wait_focus);
            data["waited_ticks"] = JVal::integer(script_wait_ticks_);
            data["actual_state"] = JVal::str(phase_name(phase_));
            data["actual_focus"] = JVal::str(active_focus_path());
            add_event("script_timeout", std::move(data));
            const std::string message =
                "script step " + std::to_string(script_step_) + " timed out after " +
                std::to_string(script_wait_ticks_) + " ticks waiting for state '" +
                step.wait_state + "'" +
                (step.wait_focus.empty() ? std::string() : " focus '" + step.wait_focus + "'");
            finish("timeout", message);
            script_errors_.push_back(message);
            ticks_ = tick + 1;
            last_tick_ = tick;
            return false;
        }
    }
    return true;
}

// ---------------------------------------------------------------------------
// Finalization
// ---------------------------------------------------------------------------

void Harness::finalize_result() {
    gameplay::boot::BootSystemData data = boot_data_;

    result_.result = final_result_.empty() ? "error" : final_result_;
    if (result_.result == "error" && final_error_.empty()) {
        final_error_ = "harness error";
    }
    result_.error = trim_detail(final_error_, 480);
    result_.ok = (result_.result == "quit" || result_.result == "ok") &&
                 result_.error.empty();
    result_.ticks = ticks_;
    result_.last_tick = last_tick_;
    result_.final_state = phase_name(phase_);
    result_.final_screen = screen_for_phase(phase_);
    screens_seen_.insert(result_.final_screen);
    result_.state_sequence = state_sequence_;
    result_.save_mode = save_mode_;
    result_.active_language = active_language_;
    result_.notice_heading = notice_heading_;
    result_.notice_body = notice_body_;
    result_.notice_language = loc_ ? loc_->selected_language() : std::string();
    result_.notice_media_asset = notice_media_asset_;
    result_.notice_media_uri = notice_media_uri_;
    result_.notice_media_duration_ticks = notice_media_duration_ticks_;
    result_.notice_media_play_tick = notice_media_play_tick_;
    result_.notice_media_finish_tick = notice_media_finish_tick_;
    result_.notice_media_finish_reason = notice_media_finish_reason_;
    result_.notice_auto_gate_ticks = auto_gate_ticks_;
    result_.logo_asset = logo_asset_;
    result_.logo_variant = logo_variant_;
    result_.logo_uri = logo_uri_;
    result_.logo_play_tick = logo_play_tick_;
    result_.logo_finish_tick = logo_finish_tick_;
    result_.logo_finish_reason = logo_finish_reason_;
    result_.title_continue_enabled = title_continue_enabled_;
    result_.title_actions = title_actions_;
    result_.settings_final_language = loc_ ? loc_->selected_language() : std::string();
    result_.pause_final_action = pause_final_action_;
    result_.warnings = warnings_;
    result_.script_notes = script_notes_;
    result_.script_errors = script_errors_;

    if (persistence_) {
        const FileInfo sys = file_info(persistence_->paths().system_path());
        result_.system_save_present = sys.present;
        result_.system_save_bytes = sys.bytes;
        result_.system_save_sha256 = sys.sha256;
        const FileInfo set = file_info(persistence_->paths().settings_path());
        result_.settings_save_present = set.present;
        result_.settings_save_bytes = set.bytes;
        result_.settings_save_sha256 = set.sha256;
    }

    // Snapshot metadata (files stay in snapshot_files_).
    result_.snapshots.clear();
    for (const ScreenSnapshotFile& file : snapshot_files_) {
        result_.snapshots.push_back(file.info);
    }
    result_.snapshot_files = snapshot_files_;

    // Counters.
    counters_["ticks"] = ticks_;
    result_.counters = counters_;
    result_.trace_records = static_cast<int>(records_.size()) + 2;
    result_.trace_lines = result_.trace_records;

    // Header.
    std::map<std::string, JVal> header;
    header["type"] = JVal::str("header");
    header["tick"] = JVal::integer(0);
    header["schema"] = JVal::str(kTraceSchema);
    header["scenario"] = JVal::str(scenario_.name);
    header["source"] = JVal::str("port");
    header["provenance"] = JVal::str(
        "Host state-flow harness (p75) driven by committed converted data: "
        "data/config/boot_config.json, analysis/gameplay + analysis/ui/layouts "
        "converted records, r22 localization, r23 settings/pause screens, r28 "
        "persistence and r07 input. State order follows the Boot.umap flow "
        "evidenced by p48/p02; not captured from the original runtime.");
    std::vector<JVal> screens;
    for (const std::string& screen : screens_seen_) screens.push_back(JVal::str(screen));
    header["screens"] = JVal::array(std::move(screens));
    header["tick_rate"] = JVal::integer(kTickRate);
    header["description"] = JVal::str(trim_detail(scenario_.description, 2000));
    header["evidence"] = JVal::str(
        "Original exe sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082. "
        "Boot.umap ExecuteUbergraph order and BCS_* VAs from task p48 "
        "(ShouldPlayBootFlow 0x144cd22d0 -> 0x144e481b0 -> 0x144e47d70; "
        "NeedsFirstLanguageSelect 0x144dc0750; SetLanguageByIndex 0x144dc1ef0; "
        "SaveCurrentLanguageIfNotSaved 0x144dc19c0; HandleLanguageDecided 0x144ccf200; "
        "BeginLogoMovie 0x144ccd5a0; HandleLogoMovieEndReached 0x144ccf220; "
        "GetLocalizedLogoMovie 0x144cce4a0 ja->JP zh-Hans/zh-CN/zh-SG->SC else EN). "
        "Fresh-launch observed order (p02): language select -> Alliance Arts splash -> "
        "notice SYS_ATTENTION_010/020 -> localized logo -> title. Timings from "
        "data/config/boot_config.json (u2/u5 synthetic except logo 40.541667 s and "
        "the confirmed WB_Boot Start_INST 5.5 s notice auto-advance timeline with "
        "the 1.0 s Fam clip T_FAM_STANDBY_A_TYPEC_07 opened by RequestStart and "
        "closed before the logo). "
        "r23 settings/pause screens are code-generated with real localization keys and "
        "no true-type fonts (5x7 fallback); snapshots are structural, not pixel captures.");
    header["capture_tool"] = JVal::str("dg_boot_harness_cli (p75 host, fixed 60 Hz)");
    header["original_exe_sha256"] = JVal::str(kOriginalExeSha256);

    // Summary.
    std::map<std::string, JVal> summary;
    summary["type"] = JVal::str("summary");
    summary["tick"] = JVal::integer(last_tick_);
    summary["result"] = JVal::str(result_.result);
    summary["final_screen"] = JVal::str(result_.final_screen);
    std::map<std::string, JVal> summary_counters;
    for (const auto& entry : counters_) {
        summary_counters[entry.first] = JVal::integer(entry.second);
    }
    summary["counters"] = JVal::object(std::move(summary_counters));
    if (!result_.error.empty()) summary["error"] = JVal::str(result_.error);

    std::string trace;
    trace += JVal::object(std::move(header)).dump();
    trace += "\n";
    for (const JVal& record : records_) {
        trace += record.dump();
        trace += "\n";
    }
    trace += JVal::object(std::move(summary)).dump();
    trace += "\n";
    result_.trace_text = trace;
    result_.trace_sha256 = detail::sha256_hex(trace);
    result_.golden_text = format_harness_golden(result_);
    (void)data;
}

bool Harness::run(BootHarnessResult* out) {
    result_.scenario = scenario_.name;
    result_.description = scenario_.description;
    std::string setup_error;
    if (!setup(&setup_error)) {
        result_.ok = false;
        result_.result = "error";
        result_.error = setup_error;
        result_.warnings = warnings_;
        if (out != nullptr) *out = std::move(result_);
        return false;
    }

    tick_ = 0;
    go(TransitionKind::Enter, Phase::BootChecks);
    apply_transitions(0);

    for (int t = 0; t < options_.max_ticks && !finished_; ++t) {
        tick_ = t;
        TickInput input;
        if (!driver_prepare(t, &input)) break;
        input_->update(input.raw);

        std::vector<input::LogicalAction> pressed;
        for (int i = 0; i < static_cast<int>(input::kLogicalActionCount); ++i) {
            const input::LogicalAction action = static_cast<input::LogicalAction>(i);
            if (input::logical_action_is_analog(action)) continue;
            if (input_->action_just_pressed(action)) {
                std::map<std::string, JVal> fields;
                fields["type"] = JVal::str("input");
                fields["device"] = JVal::str("keyboard");
                fields["state"] = JVal::str("press");
                if (!input.down_key.empty()) fields["key"] = JVal::str(input.down_key);
                fields["action"] = JVal::str(input::logical_action_name(action));
                fields["action_set"] = JVal::str(input::action_set_name(input_->action_set()));
                add_record(std::move(fields));
                ++counters_["input_presses"];
                pressed.push_back(action);
            }
            if (input_->action_just_released(action)) {
                std::map<std::string, JVal> fields;
                fields["type"] = JVal::str("input");
                fields["device"] = JVal::str("keyboard");
                fields["state"] = JVal::str("release");
                if (!input.up_key.empty()) fields["key"] = JVal::str(input.up_key);
                fields["action"] = JVal::str(input::logical_action_name(action));
                fields["action_set"] = JVal::str(input::action_set_name(input_->action_set()));
                add_record(std::move(fields));
                ++counters_["input_releases"];
            }
        }

        ++tick_in_phase_;
        update_phase(t, pressed);
        apply_transitions(t);
        ticks_ = t + 1;
        last_tick_ = t;
        if (finished_) break;
    }

    if (!finished_) {
        if (options_.max_ticks <= 0) {
            finish("error", "max_ticks must be positive");
            ticks_ = 0;
            last_tick_ = 0;
        } else {
            finish("timeout", "reached max_ticks without a terminal action");
            ticks_ = options_.max_ticks;
            last_tick_ = options_.max_ticks - 1;
        }
    }

    finalize_result();
    if (out != nullptr) *out = result_;
    return result_.ok;
}

// ---------------------------------------------------------------------------
// Output helpers
// ---------------------------------------------------------------------------

std::string format_summary_json(const BootHarnessResult& result) {
    std::map<std::string, JVal> root;
    root["schema"] = JVal::str("dgps4.boot_harness_summary/1");
    root["scenario"] = JVal::str(result.scenario);
    root["description"] = JVal::str(result.description);
    root["result"] = JVal::str(result.result);
    root["ok"] = JVal::boolean(result.ok);
    root["error"] = JVal::str(result.error);
    root["final_state"] = JVal::str(result.final_state);
    root["final_screen"] = JVal::str(result.final_screen);
    root["ticks"] = JVal::integer(result.ticks);
    root["last_tick"] = JVal::integer(result.last_tick);
    root["save_mode"] = JVal::str(result.save_mode);
    root["active_language"] = JVal::str(result.active_language);
    root["settings_final_language"] = JVal::str(result.settings_final_language);
    root["pause_final_action"] = JVal::str(result.pause_final_action);

    std::map<std::string, JVal> notice;
    notice["heading"] = JVal::str(result.notice_heading);
    notice["body"] = JVal::str(result.notice_body);
    notice["language"] = JVal::str(result.notice_language);
    notice["media_asset"] = JVal::str(result.notice_media_asset);
    notice["media_uri"] = JVal::str(result.notice_media_uri);
    notice["media_duration_ticks"] = JVal::integer(result.notice_media_duration_ticks);
    notice["media_play_tick"] = JVal::integer(result.notice_media_play_tick);
    notice["media_finish_tick"] = JVal::integer(result.notice_media_finish_tick);
    notice["media_finish_reason"] = JVal::str(result.notice_media_finish_reason);
    notice["auto_gate_ticks"] = JVal::integer(result.notice_auto_gate_ticks);
    root["notice"] = JVal::object(std::move(notice));

    std::map<std::string, JVal> logo;
    logo["asset"] = JVal::str(result.logo_asset);
    logo["variant"] = JVal::str(result.logo_variant);
    logo["uri"] = JVal::str(result.logo_uri);
    logo["play_tick"] = JVal::integer(result.logo_play_tick);
    logo["finish_tick"] = JVal::integer(result.logo_finish_tick);
    logo["finish_reason"] = JVal::str(result.logo_finish_reason);
    root["logo"] = JVal::object(std::move(logo));

    std::map<std::string, JVal> title;
    title["continue_enabled"] = JVal::boolean(result.title_continue_enabled);
    title["actions"] = JVal::integer(result.title_actions);
    root["title"] = JVal::object(std::move(title));

    std::map<std::string, JVal> saves;
    saves["system_present"] = JVal::boolean(result.system_save_present);
    saves["system_bytes"] = JVal::integer(static_cast<long long>(result.system_save_bytes));
    saves["system_sha256"] = JVal::str(result.system_save_sha256);
    saves["settings_present"] = JVal::boolean(result.settings_save_present);
    saves["settings_bytes"] = JVal::integer(static_cast<long long>(result.settings_save_bytes));
    saves["settings_sha256"] = JVal::str(result.settings_save_sha256);
    root["saves"] = JVal::object(std::move(saves));

    std::vector<JVal> sequence;
    for (const std::string& state : result.state_sequence) sequence.push_back(JVal::str(state));
    root["state_sequence"] = JVal::array(std::move(sequence));

    std::vector<JVal> notes;
    for (const std::string& note : result.script_notes) notes.push_back(JVal::str(note));
    root["script_notes"] = JVal::array(std::move(notes));

    std::vector<JVal> warnings;
    for (const std::string& warning : result.warnings) warnings.push_back(JVal::str(warning));
    root["warnings"] = JVal::array(std::move(warnings));

    std::vector<JVal> script_errors;
    for (const std::string& e : result.script_errors) script_errors.push_back(JVal::str(e));
    root["script_errors"] = JVal::array(std::move(script_errors));

    std::map<std::string, JVal> counters;
    for (const auto& entry : result.counters) {
        counters[entry.first] = JVal::integer(entry.second);
    }
    root["counters"] = JVal::object(std::move(counters));

    std::vector<JVal> snapshots;
    for (const ScreenSnapshotInfo& snap : result.snapshots) {
        std::map<std::string, JVal> item;
        item["id"] = JVal::str(snap.id);
        item["label"] = JVal::str(snap.label);
        item["phase"] = JVal::str(snap.phase);
        item["screen"] = JVal::str(snap.screen);
        item["tick"] = JVal::integer(snap.tick);
        item["focus"] = JVal::str(snap.focus);
        item["nodes"] = JVal::integer(snap.nodes);
        item["drawn"] = JVal::integer(snap.drawn);
        item["focusable"] = JVal::integer(snap.focusable);
        item["sha256"] = JVal::str(snap.sha256);
        item["path"] = JVal::str(snap.path);
        snapshots.push_back(JVal::object(std::move(item)));
    }
    root["snapshots"] = JVal::array(std::move(snapshots));

    root["trace_records"] = JVal::integer(result.trace_records);
    root["trace_lines"] = JVal::integer(result.trace_lines);
    root["trace_sha256"] = JVal::str(result.trace_sha256);
    root["trace_path"] = JVal::str("trace.jsonl");
    root["golden_path"] = JVal::str("golden.txt");
    root["summary_path"] = JVal::str("summary.json");
    root["screens_dir"] = JVal::str("screens");
    return JVal::object(std::move(root)).dump();
}

}  // namespace

// ---------------------------------------------------------------------------
// Public entry points
// ---------------------------------------------------------------------------

BootHarnessResult run_boot_harness(const BootHarnessOptions& options) {
    BootHarnessResult result;
    result.scenario = options.scenario;
    result.ok = false;
    result.result = "error";

    std::string cwd = current_path_string();
    const std::string repo_root = absolute_normalized(
        options.repo_root.empty() ? std::string(".") : options.repo_root, cwd);
    if (!fs::exists(fs::path(repo_root) / "data" / "config" / "boot_config.json")) {
        result.error = "repo_root does not contain data/config/boot_config.json";
        return result;
    }

    // Scenarios: inline (tests) > explicit file > repo default.
    std::vector<Scenario> scenarios = options.scenarios;
    std::string scenario_error;
    if (scenarios.empty()) {
        if (!options.scenarios_file.empty()) {
            const std::string file = absolute_normalized(options.scenarios_file, cwd);
            std::string text;
            if (!read_file_text(file, &text)) {
                result.error = "cannot read scenarios file: " + options.scenarios_file;
                return result;
            }
            if (!parse_scenarios_json(text, &scenarios, &scenario_error)) {
                result.error = scenario_error;
                return result;
            }
        } else if (!load_scenarios_from_repo(repo_root, &scenarios, &scenario_error)) {
            result.error = scenario_error;
            return result;
        }
    }
    const Scenario* scenario = find_scenario(scenarios, options.scenario);
    if (scenario == nullptr) {
        result.error = "unknown scenario '" + options.scenario + "'";
        return result;
    }
    // CLI/host overrides are applied to a copy of the selected scenario.
    Scenario selected = *scenario;
    if (options.skip_splash) selected.options.skip_splash = true;
    if (options.replay_boot_flow) selected.options.replay_boot_flow = true;
    if (!options.system_language.empty()) selected.options.system_language = options.system_language;
    result.scenario = selected.name;
    result.description = selected.description;

    if (selected.seed.has_saved_language &&
        gameplay::boot::language_index(selected.seed.language_code) < 0) {
        result.error = "scenario seed language_code unsupported: " +
                       selected.seed.language_code;
        return result;
    }
    if (!selected.options.system_language.empty() &&
        gameplay::boot::language_index(selected.options.system_language) < 0) {
        result.error = "scenario options.system_language unsupported: " +
                       selected.options.system_language;
        return result;
    }
    if (selected.steps.empty()) {
        result.error = "scenario has no scripted steps: " + selected.name;
        return result;
    }
    if (options.max_ticks <= 0) {
        result.error = "max_ticks must be positive";
        return result;
    }

    const std::string output_dir = absolute_normalized(
        options.output_dir.empty() ? std::string("boot_harness_output") : options.output_dir,
        cwd);
    const bool want_outputs = options.write_outputs;
    std::string save_dir;
    if (!options.save_dir.empty()) {
        save_dir = absolute_normalized(options.save_dir, cwd);
    } else if (want_outputs) {
        save_dir = absolute_normalized("save", output_dir);
    } else {
        save_dir = (fs::temp_directory_path() / "dg_boot_harness_save" / selected.name)
                       .lexically_normal()
                       .generic_string();
    }
    const bool use_persistence =
        !selected.options.memory_save || options.use_persistence_boot_save;

    if (options.fresh) {
        std::error_code ec;
        if (want_outputs) {
            if (!is_safe_fresh_target(output_dir, repo_root, cwd)) {
                result.error = "refusing to remove unsafe output_dir for fresh run";
                return result;
            }
            fs::remove_all(fs::path(output_dir), ec);
            if (ec) {
                result.error = "fresh: cannot remove output_dir: " + ec.message();
                return result;
            }
        }
        const bool save_outside = !want_outputs || !same_path(save_dir, output_dir);
        if (save_outside && (use_persistence || !options.save_dir.empty() || !want_outputs) &&
            !starts_with(save_dir, output_dir + "/")) {
            if (!is_safe_fresh_target(save_dir, repo_root, cwd)) {
                result.error = "refusing to remove unsafe save_dir for fresh run";
                return result;
            }
            fs::remove_all(fs::path(save_dir), ec);
            if (ec) {
                result.error = "fresh: cannot remove save_dir: " + ec.message();
                return result;
            }
        }
    }

    Harness harness(options, selected, repo_root, output_dir, save_dir);
    harness.run(&result);

    if (want_outputs && !result.trace_text.empty()) {
        std::string write_error;
        if (!write_harness_outputs(result, output_dir, &write_error)) {
            result.ok = false;
            if (result.error.empty()) result.error = "write outputs: " + write_error;
        } else {
            result.trace_path = "trace.jsonl";
            result.golden_path = "golden.txt";
            result.summary_path = "summary.json";
            result.screens_dir = "screens";
        }
    }
    if (!want_outputs && options.save_dir.empty()) {
        std::error_code ec;
        fs::remove_all(fs::path(save_dir), ec);
    }
    return result;
}

std::string format_harness_golden(const BootHarnessResult& result) {
    std::map<std::string, std::string> entries;
    entries["schema"] = kGoldenSchema;
    entries["scenario"] = result.scenario;
    entries["result"] = result.result;
    entries["ok"] = result.ok ? "true" : "false";
    entries["final_state"] = result.final_state;
    entries["final_screen"] = result.final_screen;
    entries["ticks"] = std::to_string(result.ticks);
    entries["last_tick"] = std::to_string(result.last_tick);
    entries["state_sequence"] = join_strings(result.state_sequence, ",");
    entries["active_language"] = result.active_language;
    entries["notice.heading"] = result.notice_heading;
    entries["notice.body"] = result.notice_body;
    entries["notice.language"] = result.notice_language;
    entries["notice.media_asset"] = result.notice_media_asset;
    entries["notice.media_uri"] = result.notice_media_uri;
    entries["notice.media_duration_ticks"] = std::to_string(result.notice_media_duration_ticks);
    entries["notice.media_play_tick"] = std::to_string(result.notice_media_play_tick);
    entries["notice.media_finish_tick"] = std::to_string(result.notice_media_finish_tick);
    entries["notice.media_finish_reason"] = result.notice_media_finish_reason;
    entries["notice.auto_gate_ticks"] = std::to_string(result.notice_auto_gate_ticks);
    entries["logo.asset"] = result.logo_asset;
    entries["logo.variant"] = result.logo_variant;
    entries["logo.uri"] = result.logo_uri;
    entries["logo.play_tick"] = std::to_string(result.logo_play_tick);
    entries["logo.finish_tick"] = std::to_string(result.logo_finish_tick);
    entries["logo.finish_reason"] = result.logo_finish_reason;
    entries["title.continue_enabled"] = result.title_continue_enabled ? "true" : "false";
    entries["title.actions"] = std::to_string(result.title_actions);
    entries["settings.final_language"] = result.settings_final_language;
    entries["pause.final_action"] = result.pause_final_action;
    entries["save_mode"] = result.save_mode;
    entries["system_save.present"] = result.system_save_present ? "true" : "false";
    entries["system_save.bytes"] = std::to_string(result.system_save_bytes);
    entries["system_save.sha256"] = result.system_save_sha256;
    entries["settings_save.present"] = result.settings_save_present ? "true" : "false";
    entries["settings_save.bytes"] = std::to_string(result.settings_save_bytes);
    entries["settings_save.sha256"] = result.settings_save_sha256;
    entries["trace.records"] = std::to_string(result.trace_records);
    entries["trace.lines"] = std::to_string(result.trace_lines);
    entries["trace.sha256"] = result.trace_sha256;
    entries["warnings"] = std::to_string(result.warnings.size());
    entries["script_errors"] = std::to_string(result.script_errors.size());
    entries["counters.events"] = std::to_string(
        result.counters.count("events") != 0 ? result.counters.at("events") : 0);
    entries["counters.input_presses"] = std::to_string(
        result.counters.count("input_presses") != 0 ? result.counters.at("input_presses") : 0);
    entries["counters.ignored_inputs"] = std::to_string(
        result.counters.count("ignored_inputs") != 0 ? result.counters.at("ignored_inputs") : 0);
    entries["counters.language_select_confirms"] = std::to_string(
        result.counters.count("language_select_confirms") != 0
            ? result.counters.at("language_select_confirms")
            : 0);
    entries["counters.notice_skips"] = std::to_string(
        result.counters.count("notice_skips") != 0 ? result.counters.at("notice_skips") : 0);
    entries["counters.logo_skips"] = std::to_string(
        result.counters.count("logo_skips") != 0 ? result.counters.at("logo_skips") : 0);
    entries["counters.save_writes"] = std::to_string(
        result.counters.count("save_writes") != 0 ? result.counters.at("save_writes") : 0);
    entries["counters.trick_list_requests"] = std::to_string(
        result.counters.count("trick_list_requests") != 0
            ? result.counters.at("trick_list_requests")
            : 0);
    std::vector<std::string> snapshot_ids;
    for (const ScreenSnapshotInfo& snap : result.snapshots) {
        snapshot_ids.push_back(snap.id);
        entries["snapshot." + snap.id + ".sha256"] = snap.sha256;
        entries["snapshot." + snap.id + ".tick"] = std::to_string(snap.tick);
        entries["snapshot." + snap.id + ".focus"] = snap.focus;
        entries["snapshot." + snap.id + ".nodes"] = std::to_string(snap.nodes);
    }
    entries["snapshot_order"] = join_strings(snapshot_ids, ",");

    std::string out;
    for (const auto& entry : entries) {
        out += entry.first;
        out += "=";
        out += escape_golden_value(entry.second);
        out += "\n";
    }
    return out;
}

GoldenVerifyResult verify_harness_golden(const BootHarnessResult& result,
                                         const std::string& golden_path) {
    GoldenVerifyResult verify;
    std::string text;
    if (!read_file_text(golden_path, &text)) {
        verify.error = "cannot read golden file: " + golden_path;
        return verify;
    }
    std::map<std::string, std::string> actual;
    std::istringstream lines(text);
    std::string line;
    int line_no = 0;
    while (std::getline(lines, line)) {
        ++line_no;
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line.empty()) continue;
        const std::size_t eq = line.find('=');
        if (eq == std::string::npos) {
            verify.error = "malformed golden line " + std::to_string(line_no);
            return verify;
        }
        actual[line.substr(0, eq)] = line.substr(eq + 1);
    }
    const std::string expected_text =
        result.golden_text.empty() ? format_harness_golden(result) : result.golden_text;
    std::set<std::string> expected_keys;
    std::istringstream expected_lines(expected_text);
    while (std::getline(expected_lines, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line.empty()) continue;
        const std::size_t eq = line.find('=');
        if (eq == std::string::npos) continue;
        const std::string key = line.substr(0, eq);
        const std::string value = line.substr(eq + 1);
        expected_keys.insert(key);
        ++verify.checked;
        const auto it = actual.find(key);
        if (it == actual.end()) {
            verify.mismatches.push_back(key + ": missing in golden");
        } else if (it->second != value) {
            verify.mismatches.push_back(key + ": expected '" + trim_detail(value, 80) +
                                        "' got '" + trim_detail(it->second, 80) + "'");
        }
    }
    for (const auto& entry : actual) {
        if (expected_keys.count(entry.first) == 0) {
            verify.mismatches.push_back(entry.first + ": unexpected golden key");
        }
    }
    verify.ok = verify.error.empty() && verify.mismatches.empty();
    return verify;
}

bool write_harness_outputs(const BootHarnessResult& result,
                           const std::string& output_dir,
                           std::string* error) {
    if (error != nullptr) error->clear();
    std::error_code ec;
    fs::create_directories(fs::path(output_dir), ec);
    if (ec) {
        if (error != nullptr) *error = "cannot create output directory: " + ec.message();
        return false;
    }
    std::string write_error;
    if (!write_file_text(
            (fs::path(output_dir) / "trace.jsonl").generic_string(),
            result.trace_text, &write_error)) {
        if (error != nullptr) *error = write_error;
        return false;
    }
    if (!write_file_text(
            (fs::path(output_dir) / "golden.txt").generic_string(),
            result.golden_text, &write_error)) {
        if (error != nullptr) *error = write_error;
        return false;
    }
    for (const ScreenSnapshotFile& file : result.snapshot_files) {
        const fs::path target = fs::path(output_dir) / fs::path(file.info.path);
        fs::create_directories(target.parent_path(), ec);
        if (ec) {
            if (error != nullptr) *error = "cannot create snapshot directory: " + ec.message();
            return false;
        }
        if (!write_file_text(target.generic_string(), file.json_text, &write_error)) {
            if (error != nullptr) *error = write_error;
            return false;
        }
    }
    if (!write_file_text(
            (fs::path(output_dir) / "summary.json").generic_string(),
            format_summary_json(result) + "\n", &write_error)) {
        if (error != nullptr) *error = write_error;
        return false;
    }
    return true;
}

}  // namespace dg::boot_harness
