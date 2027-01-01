// Deterministic host tests for the r23 settings menu and pause menu bindings
// (option registry, isolated dgps4.ui_screen/1 screen definitions, settings and
// pause controllers over the r28 PersistenceService, r04 Mixer and r22
// LocUiRuntime). All file I/O happens inside unique per-test temporary
// directories; no original game files are used.
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <limits>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "dg/audio/mixer.hpp"
#include "dg/persistence/language.hpp"
#include "dg/persistence/paths.hpp"
#include "dg/persistence/service.hpp"
#include "dg/save/codec.hpp"
#include "dg/save/dgrs.hpp"
#include "dg/save/error.hpp"
#include "dg/save/game_user_settings.hpp"
#include "dg/save/json.hpp"
#include "dg/settings_ui/pause_menu_controller.hpp"
#include "dg/settings_ui/settings_options.hpp"
#include "dg/settings_ui/settings_ui_controller.hpp"
#include "dg/settings_ui/settings_ui_screens.hpp"
#include "loc_ui/loc_ui_runtime.h"
#include "test_harness.h"

namespace dg::test {

inline std::string to_text(dg::save::LoadStatus value) {
    return dg::save::load_status_name(value);
}

inline std::string to_text(dg::settings_ui::ApplyOutcome value) {
    using dg::settings_ui::ApplyOutcome;
    switch (value) {
    case ApplyOutcome::None: return "None";
    case ApplyOutcome::Ok: return "Ok";
    case ApplyOutcome::NoChanges: return "NoChanges";
    case ApplyOutcome::RefusedBlockedLoad: return "RefusedBlockedLoad";
    case ApplyOutcome::LanguageFailed: return "LanguageFailed";
    case ApplyOutcome::SettingsWriteFailed: return "SettingsWriteFailed";
    case ApplyOutcome::InvalidState: return "InvalidState";
    }
    return "Unknown";
}

inline std::string to_text(dg::settings_ui::SettingCategory value) {
    return dg::settings_ui::setting_category_name(value);
}

inline std::string to_text(dg::settings_ui::SettingKind value) {
    return dg::settings_ui::setting_kind_name(value);
}

inline std::string to_text(dg::settings_ui::SettingValue value) {
    switch (value.type) {
    case dg::settings_ui::SettingValue::Type::Bool:
        return value.bool_value ? "bool(true)" : "bool(false)";
    case dg::settings_ui::SettingValue::Type::Number: {
        std::ostringstream out;
        out << "number(" << value.number_value << ")";
        return out.str();
    }
    case dg::settings_ui::SettingValue::Type::String:
        return "string(\"" + value.string_value + "\")";
    }
    return "unknown";
}

inline std::string to_text(dg::settings_ui::PauseAction value) {
    using dg::settings_ui::PauseAction;
    switch (value) {
    case PauseAction::None: return "None";
    case PauseAction::Resume: return "Resume";
    case PauseAction::ReturnToTitle: return "ReturnToTitle";
    case PauseAction::QuitGame: return "QuitGame";
    }
    return "Unknown";
}

inline std::string to_text(const dg::save::GameUserSettings& value) {
    return dg::save::dump_json(dg::save::game_user_settings_to_json(value));
}

inline std::string to_text(dg::settings_ui::PauseConfirmKind value) {
    using dg::settings_ui::PauseConfirmKind;
    switch (value) {
    case PauseConfirmKind::None: return "None";
    case PauseConfirmKind::ReturnToTitle: return "ReturnToTitle";
    case PauseConfirmKind::QuitGame: return "QuitGame";
    }
    return "Unknown";
}

}  // namespace dg::test

namespace {

namespace ds = dg::save;
namespace dp = dg::persistence;
namespace du = dg::settings_ui;

constexpr const char* kRepoRoot = DG_SETTINGS_UI_REPO_ROOT;

#define CHECK_VALUE_EQ(actual, expected)                                                    \
    do {                                                                                    \
        const ::dg::settings_ui::SettingValue dg_va = (actual);                             \
        const ::dg::settings_ui::SettingValue dg_vb = (expected);                           \
        if (!::dg::settings_ui::setting_values_match(dg_va, dg_vb, 1e-6)) {                 \
            ::dg::test::report_failure(                                                     \
                __FILE__, __LINE__,                                                         \
                std::string("setting value mismatch: got ") + ::dg::test::to_text(dg_va) +  \
                    " vs " + ::dg::test::to_text(dg_vb) + " (" #actual " vs " #expected ")");\
        }                                                                                   \
    } while (0)

struct TempDir {
    std::filesystem::path path;

    explicit TempDir(const char* tag = "t") {
        static std::atomic<int> counter{0};
        const auto stamp = std::chrono::steady_clock::now().time_since_epoch().count();
        const auto base = std::filesystem::temp_directory_path();
        path = base / ("dg_r23_" + std::string(tag) + "_" + std::to_string(stamp) + "_" +
                       std::to_string(counter.fetch_add(1)));
        std::error_code ec;
        std::filesystem::create_directories(path, ec);
    }

    ~TempDir() {
        std::error_code ec;
        std::filesystem::remove_all(path, ec);
    }

    TempDir(const TempDir&) = delete;
    TempDir& operator=(const TempDir&) = delete;

    std::string root() const { return path.generic_string(); }
    std::string sub(const std::string& child) const {
        return (path / child).generic_string();
    }
};

bool path_exists(const std::string& path) {
    std::error_code ec;
    return std::filesystem::exists(std::filesystem::path(path), ec);
}

std::string read_bytes(const std::string& path) {
    std::ifstream in(std::filesystem::path(path), std::ios::binary);
    if (!in) {
        return std::string();
    }
    return std::string((std::istreambuf_iterator<char>(in)),
                       std::istreambuf_iterator<char>());
}

bool write_bytes(const std::string& path, const std::string& bytes) {
    const std::filesystem::path p(path);
    std::error_code ec;
    if (p.has_parent_path()) {
        std::filesystem::create_directories(p.parent_path(), ec);
    }
    std::ofstream out(p, std::ios::binary | std::ios::trunc);
    if (!out) {
        return false;
    }
    out.write(bytes.data(), static_cast<std::streamsize>(bytes.size()));
    return static_cast<bool>(out);
}

dp::PersistencePaths make_paths(const TempDir& tmp, const char* name) {
    return dp::persistence_paths_for_root(tmp.sub(name));
}

std::string newer_settings_payload_bytes() {
    ds::Json payload = ds::Json::object();
    payload.set("schemaVersion", 99);
    const ds::Result<std::string> bytes = ds::encode_dgrs(payload, true);
    return bytes.ok() ? bytes.value() : std::string();
}

std::string newer_system_payload_bytes() {
    ds::Json payload = ds::Json::object();
    payload.set("schemaVersion", 77);
    payload.set("language", "ja");
    payload.set("noLanguageSelect", false);
    payload.set("bootFlowPlayed", true);
    payload.set("lastWindowTitle", "future");
    const ds::Result<std::string> bytes = ds::encode_dgrs(payload, true);
    return bytes.ok() ? bytes.value() : std::string();
}

bool load_loc(dg::loc_ui::LocUiRuntime& loc) {
    std::string error;
    const bool ok = loc.load_repo(kRepoRoot, &error);
    DG_CHECK(ok);
    if (!ok) {
        std::printf("  loc load error: %s\n", error.c_str());
    }
    return ok;
}

std::string text_of(const dg::ui::ScreenRuntime& rt, const std::string& path) {
    const int idx = rt.find_node(path);
    return idx < 0 ? std::string() : rt.node_text(idx);
}

std::string action_of(const dg::ui::ScreenRuntime& rt, const std::string& path) {
    const int idx = rt.find_node(path);
    if (idx < 0) {
        return std::string();
    }
    return rt.model().nodes[static_cast<std::size_t>(idx)].on_click;
}

bool state_bool(const dg::ui::ScreenRuntime& rt, const std::string& name, bool expected) {
    const dg::ui::StateValue value = rt.state(name);
    return value.type == dg::ui::StateValue::Type::Bool && value.bool_value == expected;
}

bool state_string(const dg::ui::ScreenRuntime& rt, const std::string& name,
                  const std::string& expected) {
    const dg::ui::StateValue value = rt.state(name);
    return value.type == dg::ui::StateValue::Type::String &&
           value.string_value == expected;
}

bool focused_on(const dg::ui::ScreenRuntime& rt, const std::string& path) {
    const int idx = rt.find_node(path);
    return idx >= 0 && rt.focused() == idx;
}

bool drawn(const dg::ui::ScreenRuntime& rt, const std::string& path) {
    const int idx = rt.find_node(path);
    return idx >= 0 && rt.is_drawn(idx);
}

du::SettingValue target_value_for(du::SettingId id) {
    switch (id) {
    case du::SettingId::TextSpeed: return du::SettingValue::make_string("Maximum");
    case du::SettingId::LookSensitivityMouse: return du::SettingValue::make_number(2.5);
    case du::SettingId::LookSensitivityGamepad: return du::SettingValue::make_number(3.5);
    case du::SettingId::InvertLookYMouse: return du::SettingValue::make_bool(true);
    case du::SettingId::InvertLookYGamepad: return du::SettingValue::make_bool(true);
    case du::SettingId::SpecialScreenEffect: return du::SettingValue::make_bool(false);
    case du::SettingId::SearchFieldOfView: return du::SettingValue::make_number(105.0);
    case du::SettingId::SearchMoveSpeedPercent: return du::SettingValue::make_number(130.0);
    case du::SettingId::DialogueTextSpeedScale: return du::SettingValue::make_number(1.5);
    case du::SettingId::DialogueIgnoreUserTextSpeed: return du::SettingValue::make_bool(true);
    case du::SettingId::VolumeMaster: return du::SettingValue::make_number(35.0);
    case du::SettingId::VolumeBgm: return du::SettingValue::make_number(40.0);
    case du::SettingId::VolumeSe: return du::SettingValue::make_number(45.0);
    case du::SettingId::VolumeVoice: return du::SettingValue::make_number(50.0);
    case du::SettingId::Language: return du::SettingValue::make_string("ja");
    }
    return du::SettingValue::make_bool(false);
}

// A settings struct with distinctive values in every PC-only / engine cache
// field plus known player-facing values. All values are inside sanitize bounds.
ds::GameUserSettings settings_with_reserved_fields() {
    ds::GameUserSettings s = ds::default_game_user_settings();
    s.text_speed_type = ds::kTextSpeedFast;
    s.sound_volume_master = 80;
    s.sound_volume_bgm = 70;
    s.sound_volume_se = 60;
    s.sound_volume_voice = 50;
    s.look_sensitivity_mouse = 1.5;
    s.look_sensitivity_gamepad = 2.0;
    s.special_screen_effect = true;
    s.search_field_of_view = 95.0;
    s.search_move_speed_percent = 110.0;
    s.invert_look_y_mouse = false;
    s.invert_look_y_gamepad = false;
    s.dialogue_text_speed_scale = 1.2;
    s.dialogue_ignore_user_text_speed = false;
    s.language = "en";

    s.quality_index = 3;
    s.window_mode_index = 2;
    s.resolution_size_x = 2560;
    s.resolution_size_y = 1440;
    s.last_user_confirmed_resolution_size_x = 2560;
    s.last_user_confirmed_resolution_size_y = 1440;
    s.frame_rate_index = 4;
    s.preferred_fullscreen_mode = 2;
    s.frame_rate_limit = 144.0;
    s.use_vsync = false;
    s.use_dynamic_resolution = true;
    s.borderless_render_resolution = ds::kResolution1440p;

    s.move_key_preset = 7;
    s.move_key_preset_initialized = true;
    s.auto_select_layout_keys = true;
    s.key_mappings.push_back(ds::KeyMapping{"F1", "A", "B"});
    s.key_swaps.push_back(ds::KeySwap{"C", "D"});

    s.last_cpu_benchmark_result = 12.5;
    s.last_gpu_benchmark_result = 34.5;
    s.audio_quality_level = 3;
    s.bacchus_defaults_applied = true;
    return s;
}

// True when every PC-only / reserved field matches between a and b (player
// fields are excluded by overwriting them with defaults on both copies).
bool reserved_fields_equal(const ds::GameUserSettings& a, const ds::GameUserSettings& b) {
    ds::GameUserSettings a2 = a;
    ds::GameUserSettings b2 = b;
    du::reset_editable_settings(a2);
    du::reset_editable_settings(b2);
    return a2 == b2;
}

// ===========================================================================
// 1. Option registry and schema partition
// ===========================================================================

DG_TEST(option_registry_and_schema_partition) {
    const auto& all = du::all_setting_options();
    const auto& players = du::player_setting_options();
    DG_CHECK_EQ(all.size(), std::size_t{15});
    DG_CHECK_EQ(players.size(), std::size_t{15});
    DG_CHECK_EQ(du::setting_options_for_category(du::SettingCategory::General).size(),
                std::size_t{10});
    DG_CHECK_EQ(du::setting_options_for_category(du::SettingCategory::Sound).size(),
                std::size_t{4});
    DG_CHECK_EQ(du::setting_options_for_category(du::SettingCategory::Language).size(),
                std::size_t{1});

    const ds::GameUserSettings defaults = ds::default_game_user_settings();
    std::size_t editable_seen = 0;
    for (const du::SettingOption& option : all) {
        ++editable_seen;
        DG_CHECK(option.ps4_editable);
        DG_CHECK(option.player_facing);
        DG_CHECK(du::setting_option_is_editable(option.id));
        DG_CHECK(!option.key.empty());
        DG_CHECK(!option.save_field.empty());
        DG_CHECK(!option.json_field.empty());
        DG_CHECK(!option.label.empty());
        const du::SettingOption* by_id = du::find_setting_option(option.id);
        const du::SettingOption* by_key = du::find_setting_option_by_key(option.key);
        DG_CHECK(by_id == &option);
        DG_CHECK(by_key == &option);
        CHECK_VALUE_EQ(du::read_setting(defaults, option.id),
                       du::default_setting_value(option.id));
        DG_CHECK(std::string(du::setting_id_name(option.id)) != "Unknown");
        DG_CHECK(std::string(du::setting_kind_name(option.kind)) != "Unknown");
    }
    DG_CHECK_EQ(editable_seen, all.size());
    DG_CHECK(du::find_setting_option_by_key("no_such_setting") == nullptr);

    // Detailed metadata for every option.
    const du::SettingOption* text_speed = du::find_setting_option(du::SettingId::TextSpeed);
    DG_CHECK(text_speed != nullptr);
    if (text_speed != nullptr) {
        DG_CHECK_EQ(text_speed->key, std::string("text_speed_type"));
        DG_CHECK_EQ(text_speed->save_field, std::string("text_speed_type"));
        DG_CHECK_EQ(text_speed->json_field, std::string("textSpeedType"));
        DG_CHECK_EQ(text_speed->kind, du::SettingKind::Choice);
        DG_CHECK_EQ(text_speed->category, du::SettingCategory::General);
        DG_CHECK_EQ(text_speed->label_key, std::string("SYS_05BTN_SET.SYS_05BTN_SET_034"));
        DG_CHECK(!text_speed->has_range);
        DG_CHECK_EQ(text_speed->choices.size(), std::size_t{4});
        if (text_speed->choices.size() == 4) {
            DG_CHECK_EQ(text_speed->choices[0].value, std::string("Slow"));
            DG_CHECK_EQ(text_speed->choices[1].value, std::string("Normal"));
            DG_CHECK_EQ(text_speed->choices[2].value, std::string("Fast"));
            DG_CHECK_EQ(text_speed->choices[3].value, std::string("Maximum"));
        }
    }

    const du::SettingOption* fov = du::find_setting_option(du::SettingId::SearchFieldOfView);
    DG_CHECK(fov != nullptr);
    if (fov != nullptr) {
        DG_CHECK(fov->has_range);
        DG_CHECK_NEAR(fov->min_value, 60.0, 1e-9);
        DG_CHECK_NEAR(fov->max_value, 120.0, 1e-9);
        DG_CHECK_NEAR(fov->step, 5.0, 1e-9);
        DG_CHECK_EQ(fov->display_decimals, 0);
        DG_CHECK_EQ(fov->category, du::SettingCategory::General);
    }
    const du::SettingOption* mouse = du::find_setting_option(du::SettingId::LookSensitivityMouse);
    DG_CHECK(mouse != nullptr);
    if (mouse != nullptr) {
        DG_CHECK_EQ(mouse->kind, du::SettingKind::Decimal);
        DG_CHECK(mouse->has_range);
        DG_CHECK_NEAR(mouse->min_value, 0.1, 1e-9);
        DG_CHECK_NEAR(mouse->max_value, 5.0, 1e-9);
        DG_CHECK_NEAR(mouse->step, 0.1, 1e-9);
        DG_CHECK_EQ(mouse->display_decimals, 1);
    }
    const du::SettingOption* move = du::find_setting_option(du::SettingId::SearchMoveSpeedPercent);
    DG_CHECK(move != nullptr);
    if (move != nullptr) {
        DG_CHECK_NEAR(move->min_value, 10.0, 1e-9);
        DG_CHECK_NEAR(move->max_value, 200.0, 1e-9);
        DG_CHECK_NEAR(move->step, 10.0, 1e-9);
    }
    const du::SettingOption* scale = du::find_setting_option(du::SettingId::DialogueTextSpeedScale);
    DG_CHECK(scale != nullptr);
    if (scale != nullptr) {
        DG_CHECK_NEAR(scale->min_value, 0.5, 1e-9);
        DG_CHECK_NEAR(scale->max_value, 2.0, 1e-9);
        DG_CHECK_NEAR(scale->step, 0.1, 1e-9);
        DG_CHECK_EQ(scale->display_decimals, 1);
    }
    const du::SettingOption* master = du::find_setting_option(du::SettingId::VolumeMaster);
    DG_CHECK(master != nullptr);
    if (master != nullptr) {
        DG_CHECK_EQ(master->kind, du::SettingKind::Integer);
        DG_CHECK_EQ(master->category, du::SettingCategory::Sound);
        DG_CHECK_NEAR(master->min_value, 0.0, 1e-9);
        DG_CHECK_NEAR(master->max_value, 100.0, 1e-9);
        DG_CHECK_NEAR(master->step, 5.0, 1e-9);
    }
    const du::SettingOption* language = du::find_setting_option(du::SettingId::Language);
    DG_CHECK(language != nullptr);
    if (language != nullptr) {
        DG_CHECK_EQ(language->kind, du::SettingKind::Language);
        DG_CHECK_EQ(language->category, du::SettingCategory::Language);
        DG_CHECK_EQ(language->json_field, std::string("language"));
    }

    // Player-facing editable JSON keys + PC-only policy JSON keys must form an
    // exact, disjoint partition of the committed GameUserSettings JSON schema.
    std::vector<std::string> covered;
    for (const du::SettingOption& option : all) {
        covered.push_back(option.json_field);
    }
    for (const du::PcOnlySettingPolicy& policy : du::pc_only_setting_policies()) {
        DG_CHECK(!policy.option_key.empty());
        DG_CHECK(!policy.label.empty());
        DG_CHECK(!policy.ps4_policy.empty());
        DG_CHECK_EQ(policy.save_fields.size(), policy.json_fields.size());
        for (const std::string& key : policy.json_fields) {
            covered.push_back(key);
        }
    }
    const ds::Json payload = ds::game_user_settings_to_json(defaults);
    const ds::Json::Object& obj = payload.as_object();
    DG_CHECK_EQ(covered.size(), obj.size());
    for (const std::string& key : covered) {
        DG_CHECK(obj.find(key) != obj.end());
        DG_CHECK(payload.find(key) != nullptr);
        DG_CHECK(std::count(covered.begin(), covered.end(), key) == 1);
    }
    for (const du::SettingOption& option : all) {
        DG_CHECK(payload.find(option.json_field) != nullptr);
    }
}

// ===========================================================================
// 2. Per-setting roundtrip: write -> JSON -> parse -> DGRS -> load
// ===========================================================================

DG_TEST(every_setting_roundtrips_through_write_json_and_persistence) {
    const ds::GameUserSettings defaults = ds::default_game_user_settings();
    ds::GameUserSettings full = defaults;

    for (const du::SettingOption& option : du::player_setting_options()) {
        const du::SettingValue target = target_value_for(option.id);
        ds::GameUserSettings single = defaults;
        std::string error;
        DG_CHECK(du::write_setting(single, option.id, target, &error));
        DG_CHECK(error.empty());
        const du::SettingValue read = du::read_setting(single, option.id);
        CHECK_VALUE_EQ(read, target);
        // Only the selected setting changed.
        for (const du::SettingOption& other : du::player_setting_options()) {
            if (other.id == option.id) {
                continue;
            }
            CHECK_VALUE_EQ(du::read_setting(single, other.id),
                           du::read_setting(defaults, other.id));
        }

        // JSON serialization exposes the documented key and parses back.
        const ds::Json payload = ds::game_user_settings_to_json(single);
        const ds::Json* field = payload.find(option.json_field);
        DG_CHECK(field != nullptr);
        if (field != nullptr) {
            switch (option.kind) {
            case du::SettingKind::Bool:
                DG_CHECK(field->is_bool());
                break;
            case du::SettingKind::Integer:
                DG_CHECK(field->is_number());
                break;
            case du::SettingKind::Decimal:
                DG_CHECK(field->is_number());
                break;
            case du::SettingKind::Choice:
            case du::SettingKind::Language:
                DG_CHECK(field->is_string());
                break;
            }
        }
        const ds::Result<ds::GameUserSettings> parsed =
            ds::game_user_settings_from_json(payload);
        DG_CHECK(parsed.ok());
        if (parsed.ok()) {
            CHECK_VALUE_EQ(du::read_setting(parsed.value(), option.id), target);
            DG_CHECK(parsed.value() == single);
        }

        DG_CHECK(du::write_setting(full, option.id, target, &error));
    }

    // Roundtrip the complete non-default struct through the real DGRS store
    // (PersistenceService save_settings -> load_settings with CRC/SHA checks).
    TempDir tmp("all_roundtrip");
    const dp::PersistencePaths paths = make_paths(tmp, "app");
    dp::PersistenceService service(paths);
    DG_CHECK(service.ensure_directories().ok());
    DG_CHECK(service.save_settings(full).ok());

    const dp::SettingsLoadResult loaded = service.load_settings();
    DG_CHECK_EQ(loaded.status, ds::LoadStatus::Loaded);
    DG_CHECK(loaded.usable());
    DG_CHECK(loaded.value == full);
    DG_CHECK(path_exists(paths.settings_path()));
    for (const du::SettingOption& option : du::player_setting_options()) {
        CHECK_VALUE_EQ(du::read_setting(loaded.value, option.id), target_value_for(option.id));
    }
}

// ===========================================================================
// 3. Validation, clamping, stepping, toggling, reset, formatting
// ===========================================================================

DG_TEST(write_setting_validates_clamps_and_formats) {
    const ds::GameUserSettings defaults = ds::default_game_user_settings();
    std::string error;

    // Choice: canonicalized case-insensitively, invalid rejected untouched.
    {
        ds::GameUserSettings s = defaults;
        DG_CHECK(du::write_setting(s, du::SettingId::TextSpeed,
                                   du::SettingValue::make_string("fast"), &error));
        DG_CHECK_EQ(s.text_speed_type, std::string("Fast"));
        const ds::GameUserSettings before = s;
        DG_CHECK(!du::write_setting(s, du::SettingId::TextSpeed,
                                    du::SettingValue::make_string("Ultra"), &error));
        DG_CHECK(error.find("unsupported text speed") != std::string::npos);
        DG_CHECK(s == before);
        DG_CHECK(!du::write_setting(s, du::SettingId::TextSpeed,
                                    du::SettingValue::make_number(2.0), &error));
        DG_CHECK(s == before);
    }

    // Decimal clamping and non-finite rejection.
    {
        ds::GameUserSettings s = defaults;
        DG_CHECK(du::write_setting(s, du::SettingId::LookSensitivityMouse,
                                   du::SettingValue::make_number(99.0)));
        DG_CHECK_NEAR(s.look_sensitivity_mouse, 5.0, 1e-9);
        DG_CHECK(du::write_setting(s, du::SettingId::LookSensitivityMouse,
                                   du::SettingValue::make_number(-4.0)));
        DG_CHECK_NEAR(s.look_sensitivity_mouse, 0.1, 1e-9);
        const ds::GameUserSettings before = s;
        DG_CHECK(!du::write_setting(
            s, du::SettingId::LookSensitivityMouse,
            du::SettingValue::make_number(std::numeric_limits<double>::quiet_NaN()), &error));
        DG_CHECK(error.find("non-finite") != std::string::npos);
        DG_CHECK(s == before);
        DG_CHECK(!du::write_setting(s, du::SettingId::LookSensitivityMouse,
                                    du::SettingValue::make_string("2.0"), &error));

        DG_CHECK(du::write_setting(s, du::SettingId::SearchFieldOfView,
                                   du::SettingValue::make_number(500.0)));
        DG_CHECK_NEAR(s.search_field_of_view, 120.0, 1e-9);
        DG_CHECK(du::write_setting(s, du::SettingId::SearchFieldOfView,
                                   du::SettingValue::make_number(1.0)));
        DG_CHECK_NEAR(s.search_field_of_view, 60.0, 1e-9);

        DG_CHECK(du::write_setting(s, du::SettingId::SearchMoveSpeedPercent,
                                   du::SettingValue::make_number(1.0)));
        DG_CHECK_NEAR(s.search_move_speed_percent, 10.0, 1e-9);
        DG_CHECK(du::write_setting(s, du::SettingId::SearchMoveSpeedPercent,
                                   du::SettingValue::make_number(999.0)));
        DG_CHECK_NEAR(s.search_move_speed_percent, 200.0, 1e-9);

        DG_CHECK(du::write_setting(s, du::SettingId::DialogueTextSpeedScale,
                                   du::SettingValue::make_number(9.0)));
        DG_CHECK_NEAR(s.dialogue_text_speed_scale, 2.0, 1e-9);
        DG_CHECK(du::write_setting(s, du::SettingId::DialogueTextSpeedScale,
                                   du::SettingValue::make_number(0.0)));
        DG_CHECK_NEAR(s.dialogue_text_speed_scale, 0.5, 1e-9);
    }

    // Bool type checks.
    {
        ds::GameUserSettings s = defaults;
        DG_CHECK(du::write_setting(s, du::SettingId::InvertLookYMouse,
                                   du::SettingValue::make_bool(true)));
        DG_CHECK(s.invert_look_y_mouse);
        DG_CHECK(!du::write_setting(s, du::SettingId::InvertLookYMouse,
                                    du::SettingValue::make_number(1.0), &error));
        DG_CHECK(error.find("expects a bool") != std::string::npos);
    }

    // Volumes round to integers and clamp 0..100.
    {
        ds::GameUserSettings s = defaults;
        DG_CHECK(du::write_setting(s, du::SettingId::VolumeMaster,
                                   du::SettingValue::make_number(37.6)));
        DG_CHECK_EQ(s.sound_volume_master, 38);
        DG_CHECK(du::write_setting(s, du::SettingId::VolumeBgm,
                                   du::SettingValue::make_number(-10.0)));
        DG_CHECK_EQ(s.sound_volume_bgm, 0);
        DG_CHECK(du::write_setting(s, du::SettingId::VolumeSe,
                                   du::SettingValue::make_number(250.0)));
        DG_CHECK_EQ(s.sound_volume_se, 100);
        DG_CHECK(du::write_setting(s, du::SettingId::VolumeVoice,
                                   du::SettingValue::make_number(45.4)));
        DG_CHECK_EQ(s.sound_volume_voice, 45);
        const ds::GameUserSettings before = s;
        DG_CHECK(!du::write_setting(s, du::SettingId::VolumeMaster,
                                    du::SettingValue::make_string("50"), &error));
        DG_CHECK(s == before);
    }

    // Language canonicalization (UI id, culture, mixed case) and rejection.
    {
        ds::GameUserSettings s = defaults;
        DG_CHECK(du::write_setting(s, du::SettingId::Language,
                                   du::SettingValue::make_string("es")));
        DG_CHECK_EQ(s.language, std::string("es-ES"));
        DG_CHECK(du::write_setting(s, du::SettingId::Language,
                                   du::SettingValue::make_string("zh-hans")));
        DG_CHECK_EQ(s.language, std::string("zh-Hans"));
        DG_CHECK(du::write_setting(s, du::SettingId::Language,
                                   du::SettingValue::make_string("PT-br")));
        DG_CHECK_EQ(s.language, std::string("pt-BR"));
        const ds::GameUserSettings before = s;
        DG_CHECK(!du::write_setting(s, du::SettingId::Language,
                                    du::SettingValue::make_string("xx-YY"), &error));
        DG_CHECK(error.find("unsupported language") != std::string::npos);
        DG_CHECK(s == before);
        DG_CHECK(!du::write_setting(s, du::SettingId::Language,
                                    du::SettingValue::make_bool(true), &error));
    }

    // Unknown setting id.
    {
        ds::GameUserSettings s = defaults;
        const auto bogus = static_cast<du::SettingId>(999);
        DG_CHECK(du::find_setting_option(bogus) == nullptr);
        DG_CHECK(!du::write_setting(s, bogus, du::SettingValue::make_bool(true), &error));
        DG_CHECK(error.find("unknown setting id") != std::string::npos);
        DG_CHECK(!du::step_setting(s, bogus, 1));
        DG_CHECK(!du::toggle_setting(s, bogus));
        DG_CHECK(!du::reset_setting(s, bogus));
        DG_CHECK(s == defaults);
    }

    // Display text formatting (fallback English labels).
    {
        const du::SettingOption* speed = du::find_setting_option(du::SettingId::TextSpeed);
        const du::SettingOption* invert = du::find_setting_option(du::SettingId::InvertLookYMouse);
        const du::SettingOption* special =
            du::find_setting_option(du::SettingId::SpecialScreenEffect);
        const du::SettingOption* master = du::find_setting_option(du::SettingId::VolumeMaster);
        const du::SettingOption* fov = du::find_setting_option(du::SettingId::SearchFieldOfView);
        const du::SettingOption* mouse = du::find_setting_option(du::SettingId::LookSensitivityMouse);
        const du::SettingOption* language = du::find_setting_option(du::SettingId::Language);
        DG_CHECK(speed && invert && special && master && fov && mouse && language);
        if (speed && invert && special && master && fov && mouse && language) {
            DG_CHECK_EQ(du::localize_option_label(*special, nullptr),
                        std::string("Special Effects"));
            DG_CHECK_EQ(du::localize_option_label(*master, nullptr),
                        std::string("Master Volume"));
            DG_CHECK_EQ(du::format_setting_value(*speed, du::SettingValue::make_string("Maximum"),
                                                 nullptr),
                        std::string("Maximum"));
            DG_CHECK_EQ(du::format_setting_value(*invert, du::SettingValue::make_bool(true),
                                                 nullptr),
                        std::string("On"));
            DG_CHECK_EQ(du::format_setting_value(*invert, du::SettingValue::make_bool(false),
                                                 nullptr),
                        std::string("Off"));
            DG_CHECK_EQ(du::format_setting_value(*master, du::SettingValue::make_number(45),
                                                 nullptr),
                        std::string("45"));
            DG_CHECK_EQ(du::format_setting_value(*fov, du::SettingValue::make_number(105),
                                                 nullptr),
                        std::string("105"));
            DG_CHECK_EQ(du::format_setting_value(*mouse, du::SettingValue::make_number(2.5),
                                                 nullptr),
                        std::string("2.5"));
            DG_CHECK_EQ(du::format_setting_value(*language,
                                                 du::SettingValue::make_string("es-ES"), nullptr),
                        du::localization_fallback("SYS_05BTN_LNG.SYS_05BTN_LNG_080"));
            DG_CHECK_EQ(du::format_setting_value(*language,
                                                 du::SettingValue::make_string("unknown"),
                                                 nullptr),
                        std::string("unknown"));
        }
    }
}

DG_TEST(step_toggle_reset_and_editable_only_helpers) {
    const ds::GameUserSettings defaults = ds::default_game_user_settings();
    {
        ds::GameUserSettings s = defaults;
        DG_CHECK_EQ(s.text_speed_type, std::string("Normal"));
        DG_CHECK(du::step_setting(s, du::SettingId::TextSpeed, 1));
        DG_CHECK_EQ(s.text_speed_type, std::string("Fast"));
        DG_CHECK(du::step_setting(s, du::SettingId::TextSpeed, 1));
        DG_CHECK_EQ(s.text_speed_type, std::string("Maximum"));
        DG_CHECK(du::step_setting(s, du::SettingId::TextSpeed, 1));
        DG_CHECK_EQ(s.text_speed_type, std::string("Slow"));  // wraps
        DG_CHECK(du::step_setting(s, du::SettingId::TextSpeed, -1));
        DG_CHECK_EQ(s.text_speed_type, std::string("Maximum"));  // wraps backwards
        DG_CHECK(!du::step_setting(s, du::SettingId::TextSpeed, 0));
    }
    {
        ds::GameUserSettings s = defaults;
        DG_CHECK(du::step_setting(s, du::SettingId::Language, 1));
        DG_CHECK_EQ(s.language, std::string("ja"));
        DG_CHECK(du::step_setting(s, du::SettingId::Language, -1));
        DG_CHECK_EQ(s.language, std::string("en"));
        DG_CHECK(du::step_setting(s, du::SettingId::Language, -1));
        DG_CHECK_EQ(s.language, std::string("th"));  // wraps to last language
        DG_CHECK(du::step_setting(s, du::SettingId::Language, 1));
        DG_CHECK_EQ(s.language, std::string("en"));
    }
    {
        ds::GameUserSettings s = defaults;
        DG_CHECK(du::step_setting(s, du::SettingId::LookSensitivityMouse, 1));
        DG_CHECK_NEAR(s.look_sensitivity_mouse, 1.1, 1e-9);
        DG_CHECK(du::step_setting(s, du::SettingId::LookSensitivityMouse, -1));
        DG_CHECK_NEAR(s.look_sensitivity_mouse, 1.0, 1e-9);
        DG_CHECK(du::step_setting(s, du::SettingId::SearchFieldOfView, 1));
        DG_CHECK_NEAR(s.search_field_of_view, 95.0, 1e-9);
        DG_CHECK(du::step_setting(s, du::SettingId::VolumeMaster, -1));
        DG_CHECK_EQ(s.sound_volume_master, 95);
        s.sound_volume_master = 100;
        DG_CHECK(!du::step_setting(s, du::SettingId::VolumeMaster, 1));
        DG_CHECK_EQ(s.sound_volume_master, 100);
        s.sound_volume_master = 0;
        DG_CHECK(!du::step_setting(s, du::SettingId::VolumeMaster, -1));
        DG_CHECK_EQ(s.sound_volume_master, 0);
        DG_CHECK(!du::step_setting(s, du::SettingId::VolumeMaster, 0));
    }
    {
        ds::GameUserSettings s = defaults;
        DG_CHECK(du::toggle_setting(s, du::SettingId::InvertLookYMouse));
        DG_CHECK(s.invert_look_y_mouse);
        DG_CHECK(du::toggle_setting(s, du::SettingId::InvertLookYMouse));
        DG_CHECK(!s.invert_look_y_mouse);
        DG_CHECK(!du::toggle_setting(s, du::SettingId::VolumeMaster));
        DG_CHECK(!du::toggle_setting(s, du::SettingId::TextSpeed));
        DG_CHECK(!du::toggle_setting(s, du::SettingId::Language));
        // reset_setting reports whether something changed.
        s.sound_volume_master = 20;
        DG_CHECK(du::reset_setting(s, du::SettingId::VolumeMaster));
        DG_CHECK_EQ(s.sound_volume_master, 100);
        DG_CHECK(!du::reset_setting(s, du::SettingId::VolumeMaster));
    }
    {
        // reset_editable_settings / apply_editable_settings never touch PC-only
        // reserved fields.
        ds::GameUserSettings target = settings_with_reserved_fields();
        const ds::GameUserSettings target_original = target;
        ds::GameUserSettings source = ds::default_game_user_settings();
        du::apply_editable_settings(source, target);
        DG_CHECK(du::editable_settings_equal(target, source));
        DG_CHECK(reserved_fields_equal(target, target_original));
        DG_CHECK(!(target == target_original));

        du::reset_editable_settings(target);
        DG_CHECK(du::editable_settings_equal(target, defaults));
        DG_CHECK(reserved_fields_equal(target, target_original));

        // editable_settings_equal ignores reserved differences and detects
        // player-facing differences.
        ds::GameUserSettings left = defaults;
        ds::GameUserSettings right = defaults;
        right.quality_index = 3;
        right.key_mappings.push_back(ds::KeyMapping{"F1", "A", "B"});
        DG_CHECK(du::editable_settings_equal(left, right));
        right.sound_volume_master = 55;
        DG_CHECK(!du::editable_settings_equal(left, right));
        right.sound_volume_master = left.sound_volume_master;
        right.language = "ja";
        DG_CHECK(!du::editable_settings_equal(left, right));
    }
}

// ===========================================================================
// 4. Language bridge + r22 LocUiRuntime / localization integration
// ===========================================================================

DG_TEST(language_bridge_and_localization_runtime) {
    const auto& languages = du::ui_language_options();
    DG_CHECK_EQ(languages.size(), std::size_t{15});
    const auto& supported = ds::supported_culture_names();
    DG_CHECK_EQ(supported.size(), std::size_t{15});
    for (const du::UiLanguageOption& option : languages) {
        DG_CHECK(!option.ui_id.empty());
        DG_CHECK(!option.save_culture.empty());
        DG_CHECK(!option.label_key.empty());
        DG_CHECK(!option.fallback_label.empty());
        DG_CHECK_EQ(ds::canonical_culture_name(option.save_culture), option.save_culture);
        DG_CHECK(ds::is_supported_culture_name(option.save_culture));
        bool in_supported = false;
        for (const char* name : supported) {
            if (option.save_culture == name) {
                in_supported = true;
            }
        }
        DG_CHECK(in_supported);
        const du::UiLanguageOption* found = du::find_ui_language_option(option.ui_id);
        DG_CHECK(found == &option);
        DG_CHECK(du::find_ui_language_option(option.save_culture) == &option);
        DG_CHECK_EQ(du::canonical_save_culture(option.ui_id), option.save_culture);
        DG_CHECK_EQ(du::canonical_save_culture(option.save_culture), option.save_culture);
        DG_CHECK_EQ(du::ui_id_for_save_culture(option.save_culture), option.ui_id);
        DG_CHECK_EQ(du::ui_id_for_save_culture(option.ui_id), option.ui_id);
    }
    DG_CHECK_EQ(du::canonical_save_culture("es"), std::string("es-ES"));
    DG_CHECK_EQ(du::canonical_save_culture("es-es"), std::string("es-ES"));
    DG_CHECK_EQ(du::canonical_save_culture("ES-ES"), std::string("es-ES"));
    DG_CHECK_EQ(du::ui_id_for_save_culture("es-ES"), std::string("es"));
    DG_CHECK_EQ(du::canonical_save_culture("zz"), std::string());
    DG_CHECK_EQ(du::ui_id_for_save_culture("zz"), std::string());
    DG_CHECK(du::find_ui_language_option("zz") == nullptr);
    DG_CHECK(du::find_ui_language_option("") == nullptr);
    DG_CHECK_EQ(du::ui_language_button_name("zh-Hans"), std::string("zh_Hans"));
    DG_CHECK_EQ(du::ui_language_button_name("es-419"), std::string("es_419"));
    DG_CHECK_EQ(du::ui_language_button_name("es-ES"), std::string("es"));
    DG_CHECK_EQ(du::ui_language_button_name("zz"), std::string());

    // Fallback table and null/unloaded localization.
    DG_CHECK_EQ(du::localization_fallback("SYS_05BTN_SET.SYS_05BTN_SET_000"),
                std::string("SETTINGS"));
    DG_CHECK_EQ(du::localization_fallback("SYS_05BTN_SET.SYS_05BTN_SET_051"),
                std::string("Confirm"));
    DG_CHECK_EQ(du::localization_fallback("SYS_05BTN_MNU.SYS_05BTN_MNU_000"),
                std::string("MENU"));
    DG_CHECK_EQ(du::localization_fallback("NO_SUCH.KEY"), std::string());
    DG_CHECK_EQ(du::localize_text(nullptr, "SYS_05BTN_SET.SYS_05BTN_SET_000"),
                std::string("SETTINGS"));
    DG_CHECK_EQ(du::localize_text(nullptr, "NO_SUCH.KEY"), std::string("NO_SUCH.KEY"));
    {
        dg::loc_ui::LocUiRuntime unloaded;
        DG_CHECK(!unloaded.loaded());
        DG_CHECK_EQ(du::localize_text(&unloaded, "SYS_05BTN_SET.SYS_05BTN_SET_000"),
                    std::string("SETTINGS"));
    }

    dg::loc_ui::LocUiRuntime loc;
    if (!load_loc(loc)) {
        return;
    }
    DG_CHECK_EQ(loc.languages().size(), std::size_t{15});
    if (loc.languages().size() != languages.size()) {
        return;
    }
    // Registry entries mirror the committed r22 localization index and the
    // r04/b08 15-culture save table in the same order.
    for (std::size_t i = 0; i < languages.size(); ++i) {
        const du::UiLanguageOption& option = languages[i];
        const dg::loc_ui::UiLanguage& ui = loc.languages()[i];
        DG_CHECK_EQ(option.ui_id, ui.id);
        DG_CHECK_EQ(option.save_culture, ui.supported_language_culture);
        DG_CHECK_EQ(option.label_key, ui.key);
        DG_CHECK_EQ(option.fallback_label, ui.ui_label);
        // Save culture -> r22 selector resolves to the matching UI id.
        DG_CHECK(loc.select_language(option.save_culture));
        DG_CHECK_EQ(loc.selected_language(), option.ui_id);
        DG_CHECK(loc.select_language(option.ui_id));
        DG_CHECK_EQ(loc.selected_language(), option.ui_id);
        // Writing the save culture roundtrips through the option registry.
        ds::GameUserSettings s = ds::default_game_user_settings();
        DG_CHECK(du::write_setting(s, du::SettingId::Language,
                                   du::SettingValue::make_string(option.save_culture)));
        CHECK_VALUE_EQ(du::read_setting(s, du::SettingId::Language),
                       du::SettingValue::make_string(option.save_culture));
    }

    // Localization in selected languages.
    DG_CHECK(loc.select_language("en"));
    DG_CHECK_EQ(du::localize_text(&loc, "SYS_05BTN_SET.SYS_05BTN_SET_000"),
                std::string("SETTINGS"));
    DG_CHECK_EQ(du::localize_text(&loc, "SYS_05BTN_MNU.SYS_05BTN_MNU_000"),
                std::string("MENU"));

    const du::SettingOption* speed = du::find_setting_option(du::SettingId::TextSpeed);
    const du::SettingOption* invert = du::find_setting_option(du::SettingId::InvertLookYMouse);
    const du::SettingOption* language = du::find_setting_option(du::SettingId::Language);
    DG_CHECK(speed && invert && language);
    if (speed && invert && language) {
        DG_CHECK_EQ(du::localize_option_label(*speed, &loc), std::string("Text Speed"));
        DG_CHECK_EQ(du::format_setting_value(*speed, du::SettingValue::make_string("Fast"), &loc),
                    std::string("Fast"));
        DG_CHECK_EQ(du::format_setting_value(*invert, du::SettingValue::make_bool(true), &loc),
                    std::string("On"));

        DG_CHECK(loc.select_language("ja"));
        const dg::loc_ui::Lookup ja_title =
            loc.lookup("SYS_05BTN_SET.SYS_05BTN_SET_000");
        DG_CHECK(ja_title.found);
        const std::string localized_title =
            du::localize_text(&loc, "SYS_05BTN_SET.SYS_05BTN_SET_000");
        DG_CHECK_EQ(localized_title, ja_title.text);
        DG_CHECK(localized_title != std::string("SETTINGS"));
        DG_CHECK_EQ(du::localize_option_label(*speed, &loc),
                    loc.lookup("SYS_05BTN_SET.SYS_05BTN_SET_034").text);
        DG_CHECK_EQ(du::format_setting_value(*invert, du::SettingValue::make_bool(true), &loc),
                    loc.lookup("SYS_05BTN_SET.SYS_05BTN_SET_037").text);
        DG_CHECK_EQ(du::format_setting_value(*speed, du::SettingValue::make_string("Fast"), &loc),
                    loc.lookup("SYS_05BTN_SET.SYS_05BTN_SET_086").text);
        // Language labels are native names independent of the selected column.
        DG_CHECK_EQ(du::format_setting_value(*language,
                                             du::SettingValue::make_string("ja"), &loc),
                    std::string("\xE6\x97\xA5\xE6\x9C\xAC\xE8\xAA\x9E"));
        DG_CHECK(loc.select_language("es"));
        DG_CHECK_EQ(du::localize_text(&loc, "SYS_05BTN_SET.SYS_05BTN_SET_000"),
                    loc.lookup("SYS_05BTN_SET.SYS_05BTN_SET_000").text);
        DG_CHECK(du::localize_text(&loc, "SYS_05BTN_SET.SYS_05BTN_SET_000") !=
                 std::string("SETTINGS"));
    }
}

// ===========================================================================
// 5. Audio mixer mapping + PS4 policy metadata
// ===========================================================================

DG_TEST(audio_mapping_and_ps4_policy_metadata) {
    DG_CHECK(du::volume_channel_for_setting(du::SettingId::VolumeMaster) ==
             du::VolumeChannel::Master);
    DG_CHECK(du::volume_channel_for_setting(du::SettingId::VolumeBgm) ==
             du::VolumeChannel::Bgm);
    DG_CHECK(du::volume_channel_for_setting(du::SettingId::VolumeSe) ==
             du::VolumeChannel::Se);
    DG_CHECK(du::volume_channel_for_setting(du::SettingId::VolumeVoice) ==
             du::VolumeChannel::Voice);
    DG_CHECK(du::volume_channel_for_setting(du::SettingId::Language) ==
             du::VolumeChannel::None);
    DG_CHECK(du::volume_channel_for_setting(du::SettingId::TextSpeed) ==
             du::VolumeChannel::None);

    DG_CHECK_NEAR(du::volume_percent_to_gain(0), 0.0, 1e-9);
    DG_CHECK_NEAR(du::volume_percent_to_gain(50), 0.5, 1e-9);
    DG_CHECK_NEAR(du::volume_percent_to_gain(100), 1.0, 1e-9);
    DG_CHECK_NEAR(du::volume_percent_to_gain(-20), 0.0, 1e-9);
    DG_CHECK_NEAR(du::volume_percent_to_gain(250), 1.0, 1e-9);

    dg::audio::Mixer mixer;
    mixer.setBusVolume(dg::audio::BusId::UI, 0.42f);
    mixer.setBusMuted(dg::audio::BusId::Master, true);
    ds::GameUserSettings s = ds::default_game_user_settings();
    s.sound_volume_master = 80;
    s.sound_volume_bgm = 60;
    s.sound_volume_se = 40;
    s.sound_volume_voice = 20;
    du::apply_volume_settings_to_mixer(s, mixer);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::Master), 0.80, 1e-6);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::BGM), 0.60, 1e-6);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::SFX), 0.40, 1e-6);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::Voice), 0.20, 1e-6);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::UI), 0.42, 1e-6);  // UI untouched
    DG_CHECK(mixer.busMuted(dg::audio::BusId::Master));  // mute state untouched
    // 0 percent maps to 0 gain, 100 percent to unity.
    s.sound_volume_master = 0;
    s.sound_volume_bgm = 100;
    du::apply_volume_settings_to_mixer(s, mixer);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::Master), 0.0, 1e-9);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::BGM), 1.0, 1e-9);

    // PS4 policy metadata.
    const du::SettingsPlatformPolicy& policy = du::ps4_settings_policy();
    DG_CHECK_EQ(policy.platform, std::string("ps4"));
    DG_CHECK(!policy.allow_display_settings_edit);
    DG_CHECK(!policy.allow_key_mapping_edit);
    DG_CHECK(policy.preserve_reserved_fields_on_apply);
    DG_CHECK(policy.confirm_before_apply);
    DG_CHECK(policy.discard_draft_on_back);
    DG_CHECK(policy.refuse_blocked_settings_overwrite);
    DG_CHECK(policy.language_saved_to_system_and_settings);
    DG_CHECK(policy.mixer_buses_updated_from_volumes);
    DG_CHECK(policy.rules.size() >= 9);
    DG_CHECK(!policy.output_policy.empty());

    const auto& policies = du::pc_only_setting_policies();
    DG_CHECK_EQ(policies.size(), std::size_t{3});
    if (policies.size() == 3) {
        DG_CHECK_EQ(policies[0].option_key, std::string("display_quality"));
        DG_CHECK_EQ(policies[1].option_key, std::string("keyboard_layout"));
        DG_CHECK_EQ(policies[2].option_key, std::string("engine_cache"));
        DG_CHECK_EQ(policies[0].save_fields.size(), std::size_t{12});
        DG_CHECK_EQ(policies[0].json_fields.size(), std::size_t{12});
        DG_CHECK_EQ(policies[1].save_fields.size(), std::size_t{5});
        DG_CHECK_EQ(policies[1].json_fields.size(), std::size_t{5});
        DG_CHECK_EQ(policies[2].save_fields.size(), std::size_t{4});
        DG_CHECK_EQ(policies[2].json_fields.size(), std::size_t{4});
        // Spot check every reserved save field name against the struct member
        // (the compile-time check is that these all exist and can be read).
        ds::GameUserSettings sample = settings_with_reserved_fields();
        ds::Json payload = ds::game_user_settings_to_json(sample);
        DG_CHECK(payload.find("qualityIndex") != nullptr);
        DG_CHECK(payload.find("bUseVSync") != nullptr);
        DG_CHECK(payload.find("moveKeyPreset") != nullptr);
        DG_CHECK(payload.find("keyMappings") != nullptr);
        DG_CHECK(payload.find("audioQualityLevel") != nullptr);
        DG_CHECK(payload.find("bBacchusDefaultsApplied") != nullptr);
        DG_CHECK(payload.find("borderlessRenderResolution") != nullptr);
    }
    for (const du::SettingOption& option : du::all_setting_options()) {
        for (const du::PcOnlySettingPolicy& pc : policies) {
            for (const std::string& key : pc.json_fields) {
                DG_CHECK(option.json_field != key);
            }
        }
    }
}

// ===========================================================================
// 6. Isolated screen definitions, registration hook, node paths/actions
// ===========================================================================

DG_TEST(screen_definitions_register_and_load) {
    const auto& defs = du::screen_definitions();
    DG_CHECK_EQ(defs.size(), std::size_t{2});
    if (defs.size() == 2) {
        DG_CHECK_EQ(defs[0].id, std::string("settings"));
        DG_CHECK_EQ(defs[0].title_key, std::string("SYS_05BTN_SET.SYS_05BTN_SET_000"));
        DG_CHECK_EQ(defs[1].id, std::string("pause_menu"));
        DG_CHECK_EQ(defs[1].title_key, std::string("SYS_05BTN_MNU.SYS_05BTN_MNU_000"));
        DG_CHECK(defs[0].json.find("\"schema\":\"dgps4.ui_screen/1\"") != std::string::npos);
        DG_CHECK(defs[1].json.find("\"schema\":\"dgps4.ui_screen/1\"") != std::string::npos);
        DG_CHECK(defs[0].json.find("\"name\":\"settings\"") != std::string::npos);
        DG_CHECK(defs[1].json.find("\"name\":\"pause_menu\"") != std::string::npos);
    }
    DG_CHECK(du::find_screen_definition("settings") != nullptr);
    DG_CHECK(du::find_screen_definition("pause_menu") != nullptr);
    DG_CHECK(du::find_screen_definition("nope") == nullptr);
    DG_CHECK_EQ(du::screen_definition_json("settings"), defs[0].json);
    DG_CHECK_EQ(du::screen_definition_json("nope"), std::string());

    // Registration hook forwards both definitions in order and reports errors.
    {
        std::vector<std::string> ids;
        std::string error = "unset";
        DG_CHECK(du::register_screens(
            [&ids](const du::ScreenDefinition& def, std::string*) {
                ids.push_back(def.id);
                return true;
            },
            &error));
        DG_CHECK_EQ(ids.size(), std::size_t{2});
        if (ids.size() == 2) {
            DG_CHECK_EQ(ids[0], std::string("settings"));
            DG_CHECK_EQ(ids[1], std::string("pause_menu"));
        }
        DG_CHECK(error.empty());
    }
    {
        int calls = 0;
        std::string error;
        const bool ok = du::register_screens(
            [&calls](const du::ScreenDefinition&, std::string* detail) {
                ++calls;
                if (calls == 2) {
                    *detail = "duplicate screen id";
                    return false;
                }
                return true;
            },
            &error);
        DG_CHECK(!ok);
        DG_CHECK_EQ(calls, 2);
        DG_CHECK(error.find("pause_menu") != std::string::npos);
        DG_CHECK(error.find("duplicate screen id") != std::string::npos);
    }
    {
        std::string error;
        DG_CHECK(!du::register_screens(du::ScreenRegistrar{}, &error));
        DG_CHECK(!error.empty());
    }

    dg::ui::ScreenRuntime rt;
    std::string error;
    DG_CHECK(!du::load_screen_into(rt, "nope", &error));
    DG_CHECK(error.find("unknown settings_ui screen id") != std::string::npos);

    // ---- settings screen ----
    DG_CHECK(du::load_screen_into(rt, du::kSettingsScreenId, &error));
    DG_CHECK(rt.ready());
    DG_CHECK(rt.node_count() > 100);
    {
    using namespace du::settings_paths;
    const char* settings_nodes[] = {
        kRoot, kMainContent, kTitle, kTabGeneralButton, kTabSoundButton, kTabLanguageButton,
        kTabGeneralLabel, kTabSoundLabel, kTabLanguageLabel, kTabDescription, kGeneralPage,
        kSoundPage, kLanguagePage, kStatusText, kDefaultsButton, kConfirmButton, kBackButton,
        kDefaultsLabel, kConfirmLabel, kBackLabel, kConfirmOverlay, kConfirmMessage,
        kConfirmYesButton, kConfirmNoButton, kConfirmYesLabel, kConfirmNoLabel,
        kConfirmStatusText,
    };
    for (const char* path : settings_nodes) {
        DG_CHECK(rt.find_node(path) >= 0);
    }
    DG_CHECK_EQ(du::settings_page_path(du::SettingCategory::General), std::string(kGeneralPage));
    DG_CHECK_EQ(du::settings_page_path(du::SettingCategory::Sound), std::string(kSoundPage));
    DG_CHECK_EQ(du::settings_page_path(du::SettingCategory::Language),
                std::string(kLanguagePage));

    DG_CHECK_EQ(text_of(rt, kTitle), std::string("SETTINGS"));
    DG_CHECK_EQ(text_of(rt, kTabGeneralLabel), std::string("General Settings"));
    DG_CHECK_EQ(text_of(rt, kTabSoundLabel), std::string("Sound Settings"));
    DG_CHECK_EQ(text_of(rt, kTabLanguageLabel), std::string("Language Settings"));
    DG_CHECK_EQ(text_of(rt, kTabDescription), std::string("Change general settings."));
    DG_CHECK_EQ(text_of(rt, kDefaultsLabel), std::string("Default"));
    DG_CHECK_EQ(text_of(rt, kConfirmLabel), std::string("Confirm"));
    DG_CHECK_EQ(text_of(rt, kBackLabel), std::string("Back"));
    DG_CHECK_EQ(text_of(rt, kConfirmMessage), std::string("Apply settings?"));
    DG_CHECK_EQ(text_of(rt, kConfirmYesLabel), std::string("YES"));
    DG_CHECK_EQ(text_of(rt, kConfirmNoLabel), std::string("NO"));
    DG_CHECK_EQ(action_of(rt, kTabGeneralButton), std::string("tab.select.general"));
    DG_CHECK_EQ(action_of(rt, kTabSoundButton), std::string("tab.select.sound"));
    DG_CHECK_EQ(action_of(rt, kTabLanguageButton), std::string("tab.select.language"));
    DG_CHECK_EQ(action_of(rt, kDefaultsButton), std::string("settings.defaults"));
    DG_CHECK_EQ(action_of(rt, kConfirmButton), std::string("settings.confirm"));
    DG_CHECK_EQ(action_of(rt, kBackButton), std::string("settings.back"));
    DG_CHECK_EQ(action_of(rt, kConfirmYesButton), std::string("settings.confirm_yes"));
    DG_CHECK_EQ(action_of(rt, kConfirmNoButton), std::string("settings.confirm_no"));

    // Initial state: general tab visible, overlay hidden.
    DG_CHECK(state_string(rt, "tab", "general"));
    DG_CHECK(state_bool(rt, "confirm_open", false));
    DG_CHECK(drawn(rt, kMainContent));
    DG_CHECK(!drawn(rt, kConfirmOverlay));
    DG_CHECK_EQ(rt.focused(), -1);

    // Every option has the documented node paths/actions in its category page.
    for (const du::SettingOption& option : du::player_setting_options()) {
        if (option.kind == du::SettingKind::Language) {
            DG_CHECK(du::settings_option_label_path(option).empty());
            DG_CHECK(du::settings_option_value_path(option).empty());
            DG_CHECK(du::settings_option_prev_path(option).empty());
            DG_CHECK(du::settings_option_next_path(option).empty());
            DG_CHECK(du::settings_option_toggle_path(option).empty());
            DG_CHECK(du::settings_option_label_path(option.id).empty());
            continue;
        }
        const std::string label = du::settings_option_label_path(option);
        DG_CHECK(!label.empty());
        DG_CHECK(rt.find_node(label) >= 0);
        DG_CHECK_EQ(text_of(rt, label), option.label);
        DG_CHECK_EQ(du::settings_option_label_path(option.id), label);
        if (option.kind == du::SettingKind::Bool) {
            const std::string toggle = du::settings_option_toggle_path(option);
            const std::string value = du::settings_option_value_path(option);
            DG_CHECK(!toggle.empty());
            DG_CHECK_EQ(du::settings_option_toggle_path(option.id), toggle);
            DG_CHECK(rt.find_node(toggle) >= 0);
            DG_CHECK_EQ(action_of(rt, toggle), "setting." + option.key + ".toggle");
            DG_CHECK_EQ(value, toggle + "/Label");
            DG_CHECK(rt.find_node(value) >= 0);
            DG_CHECK(du::settings_option_prev_path(option).empty());
            DG_CHECK(du::settings_option_next_path(option).empty());
            const du::SettingValue def = du::default_setting_value(option.id);
            DG_CHECK_EQ(text_of(rt, value), du::format_setting_value(option, def, nullptr));
        } else {
            const std::string prev = du::settings_option_prev_path(option);
            const std::string next = du::settings_option_next_path(option);
            const std::string value = du::settings_option_value_path(option);
            DG_CHECK(!prev.empty());
            DG_CHECK(!next.empty());
            DG_CHECK_EQ(du::settings_option_prev_path(option.id), prev);
            DG_CHECK_EQ(du::settings_option_next_path(option.id), next);
            DG_CHECK(rt.find_node(prev) >= 0);
            DG_CHECK(rt.find_node(next) >= 0);
            DG_CHECK(rt.find_node(value) >= 0);
            DG_CHECK_EQ(action_of(rt, prev), "setting." + option.key + ".prev");
            DG_CHECK_EQ(action_of(rt, next), "setting." + option.key + ".next");
            DG_CHECK(du::settings_option_toggle_path(option).empty());
            const du::SettingValue def = du::default_setting_value(option.id);
            DG_CHECK_EQ(text_of(rt, value), du::format_setting_value(option, def, nullptr));
        }
    }
    for (const du::UiLanguageOption& language : du::ui_language_options()) {
        const std::string button = du::settings_language_button_path(language.ui_id);
        const std::string label = du::settings_language_button_label_path(language.ui_id);
        DG_CHECK(!button.empty());
        DG_CHECK_EQ(label, button + "/Label");
        DG_CHECK(rt.find_node(button) >= 0);
        DG_CHECK(rt.find_node(label) >= 0);
        DG_CHECK_EQ(action_of(rt, button), "language.select." + language.ui_id);
        DG_CHECK_EQ(text_of(rt, label), language.fallback_label);
    }
    DG_CHECK(du::settings_language_button_path("zh-Hans").find("LangButton_zh_Hans") !=
             std::string::npos);
    DG_CHECK(du::settings_language_button_path("zz").empty());

    // Explicit nav edges on rows and tab/page visibility binding.
    const du::SettingOption* speed = du::find_setting_option(du::SettingId::TextSpeed);
    const du::SettingOption* mouse = du::find_setting_option(du::SettingId::LookSensitivityMouse);
    DG_CHECK(speed && mouse);
    if (speed && mouse) {
        rt.set_state("tab", dg::ui::StateValue::make_string("general"));
        DG_CHECK(drawn(rt, kGeneralPage));
        DG_CHECK(!drawn(rt, kSoundPage));
        DG_CHECK(!drawn(rt, kLanguagePage));
        const std::string speed_next = du::settings_option_next_path(*speed);
        DG_CHECK(rt.focus_path(speed_next));
        DG_CHECK(rt.move_focus(dg::ui::NavDirection::Left));
        DG_CHECK(focused_on(rt, du::settings_option_prev_path(*speed)));
        DG_CHECK(rt.move_focus(dg::ui::NavDirection::Down));
        DG_CHECK(focused_on(rt, du::settings_option_prev_path(*mouse)));
        DG_CHECK(rt.move_focus(dg::ui::NavDirection::Up));
        DG_CHECK(focused_on(rt, du::settings_option_prev_path(*speed)));
        DG_CHECK(rt.move_focus(dg::ui::NavDirection::Up));
        DG_CHECK(focused_on(rt, kTabGeneralButton));

        rt.set_state("tab", dg::ui::StateValue::make_string("sound"));
        DG_CHECK(!drawn(rt, kGeneralPage));
        DG_CHECK(drawn(rt, kSoundPage));
        DG_CHECK(!drawn(rt, kLanguagePage));
        rt.set_state("tab", dg::ui::StateValue::make_string("language"));
        DG_CHECK(!drawn(rt, kGeneralPage));
        DG_CHECK(!drawn(rt, kSoundPage));
        DG_CHECK(drawn(rt, kLanguagePage));

        rt.set_state("confirm_open", dg::ui::StateValue::make_bool(true));
        DG_CHECK(!drawn(rt, kMainContent));
        DG_CHECK(drawn(rt, kConfirmOverlay));
    }
    }  // namespace settings_paths

    // ---- pause menu screen ----
    DG_CHECK(du::load_screen_into(rt, du::kPauseMenuScreenId, &error));
    DG_CHECK(rt.ready());
    DG_CHECK(rt.node_count() > 30);
    {
    using namespace du::pause_paths;
    const char* pause_nodes[] = {
        kRoot, kMainContent, kTitle, kStatusPanel, kLevelLabel, kLevelValue,
        kMaxIntoxicationLabel, kMaxIntoxicationValue, kLivesLabel, kLivesValue,
        kStartingHandLabel, kStartingHandValue, kMaxHandLabel, kMaxHandValue, kSoulsLabel,
        kSoulsValue, kMenuButtons, kTrickListButton, kSettingsButton, kTitleButton, kQuitButton,
        kBackButton, kTrickListLabel, kSettingsLabel, kTitleLabel, kQuitLabel, kBackLabel,
        kTrickNewBadge, kConfirmOverlay, kConfirmMessage, kConfirmOkButton,
        kConfirmCancelButton, kConfirmOkLabel, kConfirmCancelLabel,
    };
    for (const char* path : pause_nodes) {
        DG_CHECK(rt.find_node(path) >= 0);
    }
    DG_CHECK_EQ(text_of(rt, kTitle), std::string("MENU"));
    DG_CHECK_EQ(text_of(rt, kTrickListLabel), std::string("Drunken Deception"));
    DG_CHECK_EQ(text_of(rt, kSettingsLabel), std::string("Settings"));
    DG_CHECK_EQ(text_of(rt, kTitleLabel), std::string("Title Screen"));
    DG_CHECK_EQ(text_of(rt, kQuitLabel), std::string("Quit Game"));
    DG_CHECK_EQ(text_of(rt, kBackLabel), std::string("Back"));
    DG_CHECK_EQ(text_of(rt, kLevelLabel), std::string("LEVEL"));
    DG_CHECK_EQ(text_of(rt, kMaxIntoxicationLabel), std::string("Max Intoxication"));
    DG_CHECK_EQ(text_of(rt, kLivesLabel), std::string("Lives (number of candles)"));
    DG_CHECK_EQ(text_of(rt, kStartingHandLabel), std::string("Starting Hand Size"));
    DG_CHECK_EQ(text_of(rt, kMaxHandLabel), std::string("Max Hand Size"));
    DG_CHECK_EQ(text_of(rt, kSoulsLabel), std::string("Souls"));
    DG_CHECK_EQ(text_of(rt, kTrickNewBadge), std::string("NEW"));
    DG_CHECK_EQ(text_of(rt, kConfirmOkLabel), std::string("OK"));
    DG_CHECK_EQ(text_of(rt, kConfirmCancelLabel), std::string("Back"));
    DG_CHECK(text_of(rt, kConfirmMessage).find("Return to the title screen?") !=
             std::string::npos);
    DG_CHECK_EQ(action_of(rt, kTrickListButton), std::string("pause.trick_list"));
    DG_CHECK_EQ(action_of(rt, kSettingsButton), std::string("pause.settings"));
    DG_CHECK_EQ(action_of(rt, kTitleButton), std::string("pause.title"));
    DG_CHECK_EQ(action_of(rt, kQuitButton), std::string("pause.quit"));
    DG_CHECK_EQ(action_of(rt, kBackButton), std::string("pause.back"));
    DG_CHECK_EQ(action_of(rt, kConfirmOkButton), std::string("pause.confirm_ok"));
    DG_CHECK_EQ(action_of(rt, kConfirmCancelButton), std::string("pause.confirm_cancel"));
    DG_CHECK(state_bool(rt, "confirm_open", false));
    DG_CHECK(state_bool(rt, "show_trick_badge", false));
    DG_CHECK(drawn(rt, kMainContent));
    DG_CHECK(!drawn(rt, kConfirmOverlay));
    DG_CHECK(!drawn(rt, kTrickNewBadge));
    DG_CHECK_EQ(text_of(rt, kLevelValue), std::string("1"));
    }  // namespace pause_paths
}

// ===========================================================================
// 7. Settings controller: editing, preview, navigation, discard on Back
// ===========================================================================

DG_TEST(settings_controller_edit_preview_and_back_discards_draft) {
    TempDir tmp("edit");
    const dp::PersistencePaths paths = make_paths(tmp, "app");
    dp::PersistenceService service(paths);
    DG_CHECK(service.ensure_directories().ok());
    dg::audio::Mixer mixer;
    mixer.setBusVolume(dg::audio::BusId::UI, 0.42f);
    du::SettingsUiController controller(service, nullptr, &mixer);

    std::string error = "unset";
    DG_CHECK(controller.open(&error));
    DG_CHECK(error.empty());
    DG_CHECK(controller.is_open());
    DG_CHECK(controller.is_screen_ready());
    DG_CHECK(controller.is_editable());
    DG_CHECK_EQ(controller.load_status(), ds::LoadStatus::DefaultsFileMissing);
    DG_CHECK(controller.committed() == ds::default_game_user_settings());
    DG_CHECK(controller.draft() == controller.committed());
    DG_CHECK(!controller.dirty());
    DG_CHECK_EQ(controller.dirty_setting_count(), std::size_t{0});
    DG_CHECK(controller.active_tab() == du::SettingCategory::General);
    DG_CHECK(!controller.confirm_open());
    DG_CHECK_EQ(controller.last_apply_outcome(), du::ApplyOutcome::None);
    DG_CHECK(focused_on(controller.runtime(),
                        du::settings_paths::kTabGeneralButton));
    DG_CHECK(!path_exists(paths.settings_path()));
    // Mixer mirrors committed volumes while open (defaults = 100%).
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::Master), 1.0, 1e-6);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::UI), 0.42, 1e-6);

    // Edit every setting through the controller API.
    DG_CHECK(controller.set_setting(du::SettingId::TextSpeed,
                                    du::SettingValue::make_string("fast")));
    DG_CHECK_EQ(controller.draft().text_speed_type, std::string("Fast"));
    DG_CHECK(controller.set_setting(du::SettingId::LookSensitivityMouse,
                                    du::SettingValue::make_number(2.5)));
    DG_CHECK(controller.set_setting(du::SettingId::LookSensitivityGamepad,
                                    du::SettingValue::make_number(3.5)));
    DG_CHECK(controller.toggle_setting(du::SettingId::InvertLookYMouse));
    DG_CHECK(controller.toggle_setting(du::SettingId::InvertLookYGamepad));
    DG_CHECK(controller.set_setting(du::SettingId::SpecialScreenEffect,
                                    du::SettingValue::make_bool(false)));
    DG_CHECK(controller.set_setting(du::SettingId::SearchFieldOfView,
                                    du::SettingValue::make_number(105.0)));
    DG_CHECK(controller.set_setting(du::SettingId::SearchMoveSpeedPercent,
                                    du::SettingValue::make_number(140.0)));
    DG_CHECK(controller.set_setting(du::SettingId::DialogueTextSpeedScale,
                                    du::SettingValue::make_number(1.5)));
    DG_CHECK(controller.toggle_setting(du::SettingId::DialogueIgnoreUserTextSpeed));
    DG_CHECK(controller.set_setting(du::SettingId::VolumeMaster,
                                    du::SettingValue::make_number(45.0)));
    DG_CHECK(controller.set_setting(du::SettingId::VolumeBgm,
                                    du::SettingValue::make_number(60.0)));
    DG_CHECK(controller.set_setting(du::SettingId::VolumeSe,
                                    du::SettingValue::make_number(35.0)));
    DG_CHECK(controller.set_setting(du::SettingId::VolumeVoice,
                                    du::SettingValue::make_number(25.0)));
    DG_CHECK(controller.set_language("es"));

    DG_CHECK(controller.dirty());
    DG_CHECK_EQ(controller.dirty_setting_count(), std::size_t{15});
    const std::vector<std::string> dirty_keys = controller.dirty_setting_keys();
    DG_CHECK_EQ(dirty_keys.size(), std::size_t{15});
    for (const du::SettingOption& option : du::player_setting_options()) {
        bool seen = false;
        for (const std::string& key : dirty_keys) {
            if (key == option.key) {
                seen = true;
            }
        }
        DG_CHECK(seen);
    }
    DG_CHECK_EQ(controller.draft().language, std::string("es-ES"));
    // Committed untouched; draft not yet written to disk.
    DG_CHECK_EQ(controller.committed().language, std::string("en"));
    DG_CHECK_EQ(controller.committed().sound_volume_master, 100);
    DG_CHECK(!path_exists(paths.settings_path()));

    // Invalid edit is rejected and reported via last_error.
    const ds::GameUserSettings before_invalid = controller.draft();
    DG_CHECK(!controller.set_setting(du::SettingId::VolumeMaster,
                                     du::SettingValue::make_string("loud")));
    DG_CHECK(controller.draft() == before_invalid);
    DG_CHECK(!controller.last_error().empty());
    DG_CHECK(!controller.set_language("zz-ZZ"));

    // Mixer preview follows the draft immediately.
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::Master), 0.45, 1e-6);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::BGM), 0.60, 1e-6);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::SFX), 0.35, 1e-6);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::Voice), 0.25, 1e-6);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::UI), 0.42, 1e-6);

    // Screen texts reflect the draft values.
    DG_CHECK_EQ(text_of(controller.runtime(),
                        du::settings_option_value_path(du::SettingId::VolumeMaster)),
                std::string("45"));
    DG_CHECK_EQ(text_of(controller.runtime(),
                        du::settings_option_value_path(du::SettingId::InvertLookYMouse)),
                std::string("On"));
    DG_CHECK_EQ(text_of(controller.runtime(),
                        du::settings_option_value_path(du::SettingId::SpecialScreenEffect)),
                std::string("Off"));
    DG_CHECK_EQ(text_of(controller.runtime(),
                        du::settings_option_value_path(du::SettingId::TextSpeed)),
                std::string("Fast"));
    DG_CHECK_EQ(text_of(controller.runtime(),
                        du::settings_option_value_path(du::SettingId::SearchFieldOfView)),
                std::string("105"));

    // Tab switch through the recorded screen action.
    DG_CHECK(controller.activate_path(du::settings_paths::kTabSoundButton));
    DG_CHECK(controller.active_tab() == du::SettingCategory::Sound);
    DG_CHECK(state_string(controller.runtime(), "tab", "sound"));
    DG_CHECK(drawn(controller.runtime(), du::settings_paths::kSoundPage));
    DG_CHECK(!drawn(controller.runtime(), du::settings_paths::kGeneralPage));
    DG_CHECK_EQ(text_of(controller.runtime(), du::settings_paths::kTabDescription),
                std::string("Change sound settings."));

    // Explicit row nav on the sound page.
    const du::SettingOption* bgm = du::find_setting_option(du::SettingId::VolumeBgm);
    DG_CHECK(bgm != nullptr);
    if (bgm != nullptr) {
        DG_CHECK(controller.focus_path(du::settings_option_prev_path(du::SettingId::VolumeMaster)));
        DG_CHECK(controller.move_focus(dg::ui::NavDirection::Down));
        DG_CHECK(focused_on(controller.runtime(), du::settings_option_prev_path(*bgm)));
        DG_CHECK(controller.move_focus(dg::ui::NavDirection::Right));
        DG_CHECK(focused_on(controller.runtime(), du::settings_option_next_path(*bgm)));
        DG_CHECK(controller.move_focus(dg::ui::NavDirection::Left));
        DG_CHECK(focused_on(controller.runtime(), du::settings_option_prev_path(*bgm)));
    }

    // Back discards the draft, restores committed mixer volumes and closes;
    // nothing is written to disk.
    DG_CHECK(controller.back());
    DG_CHECK(!controller.is_open());
    DG_CHECK(!controller.dirty());
    DG_CHECK(controller.draft() == controller.committed());
    DG_CHECK_EQ(controller.committed().language, std::string("en"));
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::Master), 1.0, 1e-6);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::BGM), 1.0, 1e-6);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::SFX), 1.0, 1e-6);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::Voice), 1.0, 1e-6);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::UI), 0.42, 1e-6);
    DG_CHECK(!path_exists(paths.settings_path()));

    // Calls while closed are no-ops.
    DG_CHECK(!controller.set_setting(du::SettingId::VolumeMaster,
                                     du::SettingValue::make_number(10)));
    DG_CHECK(!controller.request_confirm());
    DG_CHECK_EQ(controller.confirm_yes(), du::ApplyOutcome::InvalidState);
    DG_CHECK(!controller.back());

    // Reopen starts from the clean state again.
    DG_CHECK(controller.open(&error));
    DG_CHECK(controller.is_open());
    DG_CHECK(!controller.dirty());
    DG_CHECK(controller.active_tab() == du::SettingCategory::General);
    DG_CHECK(focused_on(controller.runtime(), du::settings_paths::kTabGeneralButton));
}

// ===========================================================================
// 8. Full apply flow: confirm overlay, persistence, language, loc switch
// ===========================================================================

DG_TEST(settings_controller_confirm_apply_persists_and_preserves_reserved) {
    TempDir tmp("apply");
    const dp::PersistencePaths paths = make_paths(tmp, "app");
    dp::PersistenceService service(paths);
    DG_CHECK(service.ensure_directories().ok());
    const ds::GameUserSettings disk_initial = settings_with_reserved_fields();
    DG_CHECK(service.save_settings(disk_initial).ok());

    dg::audio::Mixer mixer;
    mixer.setBusVolume(dg::audio::BusId::UI, 0.42f);
    dg::loc_ui::LocUiRuntime loc;
    if (!load_loc(loc)) {
        return;
    }
    DG_CHECK(loc.select_language("en"));

    du::SettingsUiController controller(service, &loc, &mixer);
    std::string error = "unset";
    DG_CHECK(controller.open(&error));
    DG_CHECK(error.empty());
    DG_CHECK(controller.is_editable());
    DG_CHECK_EQ(controller.load_status(), ds::LoadStatus::Loaded);
    DG_CHECK(controller.committed() == disk_initial);
    DG_CHECK(controller.draft() == disk_initial);
    DG_CHECK(!controller.dirty());
    // Mixer initialized from committed volumes (80/70/60/50).
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::Master), 0.80, 1e-6);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::BGM), 0.70, 1e-6);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::SFX), 0.60, 1e-6);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::Voice), 0.50, 1e-6);

    // Change all 15 settings, mixing screen actions and direct controller calls.
    DG_CHECK(controller.activate_path(
        du::settings_option_next_path(du::SettingId::TextSpeed)));
    DG_CHECK_EQ(controller.draft().text_speed_type, std::string("Maximum"));
    DG_CHECK(controller.set_setting(du::SettingId::LookSensitivityMouse,
                                    du::SettingValue::make_number(2.5)));
    DG_CHECK(controller.set_setting(du::SettingId::LookSensitivityGamepad,
                                    du::SettingValue::make_number(3.5)));
    DG_CHECK(controller.activate_path(
        du::settings_option_toggle_path(du::SettingId::InvertLookYMouse)));
    DG_CHECK(controller.draft().invert_look_y_mouse);
    DG_CHECK(controller.toggle_setting(du::SettingId::InvertLookYGamepad));
    DG_CHECK(controller.activate_path(
        du::settings_option_toggle_path(du::SettingId::SpecialScreenEffect)));
    DG_CHECK(!controller.draft().special_screen_effect);
    DG_CHECK(controller.set_setting(du::SettingId::SearchFieldOfView,
                                    du::SettingValue::make_number(105.0)));
    DG_CHECK(controller.set_setting(du::SettingId::SearchMoveSpeedPercent,
                                    du::SettingValue::make_number(150.0)));
    DG_CHECK(controller.set_setting(du::SettingId::DialogueTextSpeedScale,
                                    du::SettingValue::make_number(1.5)));
    DG_CHECK(controller.set_setting(du::SettingId::DialogueIgnoreUserTextSpeed,
                                    du::SettingValue::make_bool(true)));

    // Switch to the sound tab through the screen action and change volumes.
    DG_CHECK(controller.activate_path(du::settings_paths::kTabSoundButton));
    DG_CHECK(controller.active_tab() == du::SettingCategory::Sound);
    DG_CHECK(controller.activate_path(
        du::settings_option_next_path(du::SettingId::VolumeMaster)));
    DG_CHECK_EQ(controller.draft().sound_volume_master, 85);
    DG_CHECK(controller.set_setting(du::SettingId::VolumeBgm,
                                    du::SettingValue::make_number(40.0)));
    DG_CHECK(controller.set_setting(du::SettingId::VolumeSe,
                                    du::SettingValue::make_number(55.0)));
    DG_CHECK(controller.set_setting(du::SettingId::VolumeVoice,
                                    du::SettingValue::make_number(30.0)));
    DG_CHECK(controller.activate_path(
        du::settings_option_prev_path(du::SettingId::VolumeVoice)));
    DG_CHECK_EQ(controller.draft().sound_volume_voice, 25);

    // Language via the language tab button on the screen.
    DG_CHECK(controller.activate_path(du::settings_paths::kTabLanguageButton));
    DG_CHECK(controller.active_tab() == du::SettingCategory::Language);
    DG_CHECK(drawn(controller.runtime(), du::settings_paths::kLanguagePage));
    DG_CHECK(controller.activate_path(du::settings_language_button_path("es")));
    DG_CHECK_EQ(controller.draft().language, std::string("es-ES"));
    // Draft language is not selected in LocUiRuntime until confirmed.
    DG_CHECK_EQ(loc.selected_language(), std::string("en"));

    DG_CHECK(controller.dirty());
    DG_CHECK_EQ(controller.dirty_setting_count(), std::size_t{15});
    DG_CHECK_EQ(controller.draft().sound_volume_master, 85);
    // Preview mixer: 85/40/55/25, UI untouched.
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::Master), 0.85, 1e-6);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::BGM), 0.40, 1e-6);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::SFX), 0.55, 1e-6);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::Voice), 0.25, 1e-6);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::UI), 0.42, 1e-6);
    // Nothing has been written yet.
    DG_CHECK_EQ(service.load_settings().value, disk_initial);
    DG_CHECK(!path_exists(paths.system_path()));

    const ds::GameUserSettings desired = controller.draft();

    // Confirm overlay opens with default focus NO.
    DG_CHECK(controller.focus_path(du::settings_paths::kConfirmButton));
    DG_CHECK(controller.activate_focused());
    DG_CHECK(controller.confirm_open());
    DG_CHECK(state_bool(controller.runtime(), "confirm_open", true));
    DG_CHECK(focused_on(controller.runtime(), du::settings_paths::kConfirmNoButton));
    DG_CHECK(!drawn(controller.runtime(), du::settings_paths::kMainContent));
    DG_CHECK(drawn(controller.runtime(), du::settings_paths::kConfirmOverlay));

    // Focus is trapped on YES/NO inside the dialog.
    DG_CHECK(controller.move_focus(dg::ui::NavDirection::Left));
    DG_CHECK(focused_on(controller.runtime(), du::settings_paths::kConfirmYesButton));
    DG_CHECK(controller.move_focus(dg::ui::NavDirection::Right));
    DG_CHECK(focused_on(controller.runtime(), du::settings_paths::kConfirmNoButton));
    controller.move_focus(dg::ui::NavDirection::Right);
    DG_CHECK(focused_on(controller.runtime(), du::settings_paths::kConfirmNoButton));
    controller.move_focus(dg::ui::NavDirection::Up);
    DG_CHECK(focused_on(controller.runtime(), du::settings_paths::kConfirmNoButton) ||
             focused_on(controller.runtime(), du::settings_paths::kConfirmYesButton));

    // Confirm YES via the screen button action.
    DG_CHECK(controller.activate_path(du::settings_paths::kConfirmYesButton));
    DG_CHECK_EQ(controller.last_apply_outcome(), du::ApplyOutcome::Ok);
    DG_CHECK(!controller.confirm_open());
    DG_CHECK(state_bool(controller.runtime(), "confirm_open", false));
    DG_CHECK(!controller.dirty());
    DG_CHECK_EQ(controller.dirty_setting_count(), std::size_t{0});
    DG_CHECK(controller.status_message().empty());
    DG_CHECK(focused_on(controller.runtime(), du::settings_paths::kConfirmButton));
    DG_CHECK(controller.draft() == desired);
    DG_CHECK(controller.committed() == desired);

    // Screen re-localized to Spanish and LocUiRuntime switched.
    DG_CHECK_EQ(loc.selected_language(), std::string("es"));
    const std::string es_title = loc.lookup("SYS_05BTN_SET.SYS_05BTN_SET_000").text;
    DG_CHECK(es_title != std::string("SETTINGS"));
    DG_CHECK_EQ(text_of(controller.runtime(), du::settings_paths::kTitle), es_title);
    DG_CHECK_EQ(text_of(controller.runtime(), du::settings_paths::kTabSoundLabel),
                loc.lookup("SYS_05BTN_SET.SYS_05BTN_SET_011").text);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::Master), 0.85, 1e-6);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::BGM), 0.40, 1e-6);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::SFX), 0.55, 1e-6);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::Voice), 0.25, 1e-6);

    // Disk: every player setting persisted exactly as desired; every PC-only
    // and engine cache field preserved unchanged.
    const dp::SettingsLoadResult reloaded = service.load_settings();
    DG_CHECK_EQ(reloaded.status, ds::LoadStatus::Loaded);
    DG_CHECK(reloaded.usable());
    DG_CHECK(reloaded.value == desired);
    DG_CHECK(reserved_fields_equal(reloaded.value, disk_initial));
    for (const du::SettingOption& option : du::player_setting_options()) {
        CHECK_VALUE_EQ(du::read_setting(reloaded.value, option.id),
                       du::read_setting(desired, option.id));
    }
    DG_CHECK_EQ(reloaded.value.quality_index, 3);
    DG_CHECK_EQ(reloaded.value.resolution_size_x, 2560);
    DG_CHECK_EQ(reloaded.value.resolution_size_y, 1440);
    DG_CHECK_EQ(reloaded.value.borderless_render_resolution, std::string("1440p"));
    DG_CHECK_EQ(reloaded.value.move_key_preset, 7);
    DG_CHECK_EQ(reloaded.value.key_mappings.size(), std::size_t{1});
    DG_CHECK_EQ(reloaded.value.audio_quality_level, 3);
    DG_CHECK(!reloaded.value.use_vsync);
    DG_CHECK(reloaded.value.use_dynamic_resolution);

    // Language ownership: SystemSave owns the saved culture + mirror.
    const dp::SystemLoadResult system = service.load_system();
    DG_CHECK_EQ(system.status, ds::LoadStatus::Loaded);
    DG_CHECK(system.usable());
    DG_CHECK_EQ(system.value.language, std::string("es-ES"));
    DG_CHECK(!system.value.no_language_select);
    DG_CHECK(path_exists(paths.system_path()));

    // Closing and reopening (same controller + fresh service instance) sees
    // the persisted values and no dirty state.
    controller.close();
    DG_CHECK(controller.open(&error));
    DG_CHECK(error.empty());
    DG_CHECK_EQ(controller.load_status(), ds::LoadStatus::Loaded);
    DG_CHECK(!controller.dirty());
    DG_CHECK(controller.committed() == desired);
    for (const du::SettingOption& option : du::player_setting_options()) {
        CHECK_VALUE_EQ(du::read_setting(controller.draft(), option.id),
                       du::read_setting(desired, option.id));
    }

    dp::PersistenceService service2(paths);
    du::SettingsUiController fresh(service2, &loc, nullptr);
    DG_CHECK(fresh.open(&error));
    DG_CHECK(fresh.is_editable());
    DG_CHECK_EQ(fresh.load_status(), ds::LoadStatus::Loaded);
    DG_CHECK(!fresh.dirty());
    DG_CHECK(fresh.committed() == desired);
    for (const du::SettingOption& option : du::player_setting_options()) {
        CHECK_VALUE_EQ(du::read_setting(fresh.committed(), option.id),
                       du::read_setting(desired, option.id));
    }
}

// ===========================================================================
// 9. Confirmation cancel / NoChanges / focus restore
// ===========================================================================

DG_TEST(settings_controller_confirm_cancel_nochanges_and_focus) {
    TempDir tmp("cancel");
    const dp::PersistencePaths paths = make_paths(tmp, "app");
    dp::PersistenceService service(paths);
    DG_CHECK(service.ensure_directories().ok());
    const ds::GameUserSettings initial = settings_with_reserved_fields();
    DG_CHECK(service.save_settings(initial).ok());
    const std::string initial_bytes = read_bytes(paths.settings_path());
    DG_CHECK(!initial_bytes.empty());

    du::SettingsUiController controller(service);
    std::string error;
    DG_CHECK(controller.open(&error));
    DG_CHECK(!controller.dirty());

    // No changes: confirming returns NoChanges, closes the dialog without
    // touching the file and restores focus to Confirm.
    DG_CHECK(controller.focus_path(du::settings_paths::kConfirmButton));
    DG_CHECK(controller.activate_focused());
    DG_CHECK(controller.confirm_open());
    DG_CHECK_EQ(controller.confirm_yes(), du::ApplyOutcome::NoChanges);
    DG_CHECK(!controller.confirm_open());
    DG_CHECK(focused_on(controller.runtime(), du::settings_paths::kConfirmButton));
    DG_CHECK_EQ(read_bytes(paths.settings_path()), initial_bytes);

    // Right -> No, Left -> Yes, edges stay inside the dialog.
    DG_CHECK(controller.request_confirm());
    DG_CHECK(focused_on(controller.runtime(), du::settings_paths::kConfirmNoButton));
    DG_CHECK(controller.move_focus(dg::ui::NavDirection::Left));
    DG_CHECK(focused_on(controller.runtime(), du::settings_paths::kConfirmYesButton));
    DG_CHECK(controller.move_focus(dg::ui::NavDirection::Right));
    DG_CHECK(focused_on(controller.runtime(), du::settings_paths::kConfirmNoButton));
    DG_CHECK(!controller.move_focus(dg::ui::NavDirection::Right));
    DG_CHECK(focused_on(controller.runtime(), du::settings_paths::kConfirmNoButton));
    DG_CHECK(!controller.move_focus(dg::ui::NavDirection::Up));
    DG_CHECK(focused_on(controller.runtime(), du::settings_paths::kConfirmNoButton));
    DG_CHECK(!controller.move_focus(dg::ui::NavDirection::Down));
    DG_CHECK(focused_on(controller.runtime(), du::settings_paths::kConfirmNoButton));

    // Cancel restores the focus that opened the dialog (Confirm button here,
    // because request_confirm was called directly after focus was restored).
    DG_CHECK(controller.cancel_confirm());
    DG_CHECK(!controller.confirm_open());
    DG_CHECK(focused_on(controller.runtime(), du::settings_paths::kConfirmButton));
    DG_CHECK(!controller.dirty());

    // Back while the dialog is open cancels the dialog first and stays open.
    DG_CHECK(controller.request_confirm());
    DG_CHECK(controller.back());
    DG_CHECK(controller.is_open());
    DG_CHECK(!controller.confirm_open());
    DG_CHECK(focused_on(controller.runtime(), du::settings_paths::kConfirmButton));

    // Dirty draft + cancel keeps the draft and dirty state; focus returns to
    // whichever control had focus before the dialog opened.
    DG_CHECK(controller.set_setting(du::SettingId::VolumeMaster,
                                    du::SettingValue::make_number(25.0)));
    DG_CHECK(controller.dirty());
    // VolumeMaster lives on the Sound tab; show that page before focusing it.
    DG_CHECK(controller.activate_path(du::settings_paths::kTabSoundButton));
    DG_CHECK(controller.active_tab() == du::SettingCategory::Sound);
    DG_CHECK(controller.focus_path(
        du::settings_option_prev_path(du::SettingId::VolumeMaster)));
    DG_CHECK(controller.request_confirm());
    DG_CHECK(focused_on(controller.runtime(), du::settings_paths::kConfirmNoButton));
    DG_CHECK(controller.cancel_confirm());
    DG_CHECK(controller.is_open());
    DG_CHECK(controller.dirty());
    DG_CHECK_EQ(controller.draft().sound_volume_master, 25);
    DG_CHECK(focused_on(controller.runtime(),
                        du::settings_option_prev_path(du::SettingId::VolumeMaster)));

    // The confirm action button also opens the dialog.
    DG_CHECK(controller.focus_path(du::settings_paths::kConfirmButton));
    DG_CHECK(controller.activate_focused());
    DG_CHECK(controller.confirm_open());
    // The NO button cancels via its recorded screen action.
    DG_CHECK(controller.activate_path(du::settings_paths::kConfirmNoButton));
    DG_CHECK(!controller.confirm_open());
    DG_CHECK(controller.is_open());
    DG_CHECK(controller.dirty());
    DG_CHECK_EQ(read_bytes(paths.settings_path()), initial_bytes);
    DG_CHECK_EQ(service.load_settings().value, initial);

    // Discard the dirty draft via Back: mixer restored, nothing written.
    dg::audio::Mixer mixer;
    controller.set_mixer(&mixer);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::Master), 0.25, 1e-6);
    DG_CHECK(controller.back());
    DG_CHECK(!controller.is_open());
    DG_CHECK(!controller.dirty());
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::Master), 0.80, 1e-6);
    DG_CHECK_EQ(read_bytes(paths.settings_path()), initial_bytes);
}

// ===========================================================================
// 10. Defaults reset preserves reserved PC-only fields
// ===========================================================================

DG_TEST(settings_controller_defaults_reset_preserves_reserved) {
    TempDir tmp("defaults");
    const dp::PersistencePaths paths = make_paths(tmp, "app");
    dp::PersistenceService service(paths);
    DG_CHECK(service.ensure_directories().ok());
    const ds::GameUserSettings initial = settings_with_reserved_fields();
    DG_CHECK(service.save_settings(initial).ok());

    du::SettingsUiController controller(service);
    std::string error;
    DG_CHECK(controller.open(&error));
    DG_CHECK(controller.committed() == initial);
    const ds::GameUserSettings defaults = ds::default_game_user_settings();
    DG_CHECK(!du::editable_settings_equal(controller.draft(), defaults));

    // Trigger Defaults through the screen button.
    DG_CHECK(controller.activate_path(du::settings_paths::kDefaultsButton));
    DG_CHECK_EQ(controller.status_message(), std::string("Defaults restored."));
    DG_CHECK(du::editable_settings_equal(controller.draft(), defaults));
    DG_CHECK(reserved_fields_equal(controller.draft(), initial));
    DG_CHECK(controller.dirty());
    // Draft still has not been written to disk.
    DG_CHECK(!du::editable_settings_equal(service.load_settings().value, defaults));

    // Confirm applies the defaults to player fields only.
    DG_CHECK(controller.request_confirm());
    DG_CHECK_EQ(controller.confirm_yes(), du::ApplyOutcome::Ok);
    DG_CHECK(!controller.dirty());
    DG_CHECK(controller.status_message().empty());
    const dp::SettingsLoadResult reloaded = service.load_settings();
    DG_CHECK(reloaded.usable());
    DG_CHECK(du::editable_settings_equal(reloaded.value, defaults));
    DG_CHECK(reserved_fields_equal(reloaded.value, initial));
    DG_CHECK(reloaded.value.quality_index == 3);
    DG_CHECK(reloaded.value.resolution_size_x == 2560);
    DG_CHECK(reloaded.value.move_key_preset == 7);
    DG_CHECK(reloaded.value.key_mappings.size() == 1);
    DG_CHECK(reloaded.value.audio_quality_level == 3);
    DG_CHECK(reloaded.value.use_dynamic_resolution);
    DG_CHECK(reloaded.value.bacchus_defaults_applied);
    DG_CHECK(reloaded.value.last_gpu_benchmark_result == 34.5);
}

// ===========================================================================
// 11. Refusal modes: corrupt / newer / I/O / blocked during confirm
// ===========================================================================

DG_TEST(settings_controller_refusal_modes) {
    // (a) Corrupt settings file (no backup) -> DefaultsAfterCorruption.
    {
        TempDir tmp("refuse_corrupt");
        const dp::PersistencePaths paths = make_paths(tmp, "app");
        DG_CHECK(write_bytes(paths.settings_path(), "garbage-settings-primary"));
        dp::PersistenceService service(paths);
        du::SettingsUiController controller(service);
        std::string error;
        DG_CHECK(controller.open(&error));
        DG_CHECK(controller.is_open());
        DG_CHECK(controller.is_screen_ready());
        DG_CHECK(!controller.is_editable());
        DG_CHECK_EQ(controller.load_status(), ds::LoadStatus::DefaultsAfterCorruption);
        DG_CHECK(error.find("No settings were written") != std::string::npos);
        DG_CHECK(controller.status_message() == error);
        DG_CHECK(controller.last_error() == error);
        // All edits refuse while read-only.
        DG_CHECK(!controller.set_setting(du::SettingId::VolumeMaster,
                                         du::SettingValue::make_number(10)));
        DG_CHECK(!controller.toggle_setting(du::SettingId::InvertLookYMouse));
        DG_CHECK(!controller.set_language("ja"));
        DG_CHECK(!controller.reset_defaults());
        DG_CHECK(!controller.request_confirm());
        DG_CHECK_EQ(controller.last_apply_outcome(), du::ApplyOutcome::None);
        DG_CHECK(!controller.dirty());
        DG_CHECK_EQ(controller.confirm_yes(), du::ApplyOutcome::InvalidState);
        // Back closes without writing a new settings file.
        DG_CHECK(controller.back());
        DG_CHECK(!controller.is_open());
        DG_CHECK(!path_exists(paths.settings_path()));
        DG_CHECK(path_exists(paths.settings_path() + ".corrupt"));
    }

    // (b) Settings file written by a newer schema -> UnsupportedNewerVersion.
    {
        TempDir tmp("refuse_newer");
        const dp::PersistencePaths paths = make_paths(tmp, "app");
        const std::string newer = newer_settings_payload_bytes();
        DG_CHECK(!newer.empty());
        DG_CHECK(write_bytes(paths.settings_path(), newer));
        dp::PersistenceService service(paths);
        du::SettingsUiController controller(service);
        std::string error;
        DG_CHECK(controller.open(&error));
        DG_CHECK(controller.is_open());
        DG_CHECK(!controller.is_editable());
        DG_CHECK_EQ(controller.load_status(), ds::LoadStatus::UnsupportedNewerVersion);
        DG_CHECK(error.find("newer version") != std::string::npos);
        DG_CHECK(error.find("No settings were written") != std::string::npos);
        DG_CHECK(!controller.set_setting(du::SettingId::VolumeMaster,
                                         du::SettingValue::make_number(10)));
        DG_CHECK(!controller.request_confirm());
        DG_CHECK(controller.back());
        DG_CHECK_EQ(read_bytes(paths.settings_path()), newer);
        DG_CHECK(!path_exists(paths.settings_path() + ".bak"));
        DG_CHECK(!path_exists(paths.settings_path() + ".corrupt"));
    }

    // (c) I/O failure: the resource lock path is blocked by a directory and the
    // service is configured with zero lock retries -> IoFailure refusal.
    {
        TempDir tmp("refuse_io");
        const dp::PersistencePaths paths = make_paths(tmp, "app");
        {
            dp::PersistenceService setup(paths);
            DG_CHECK(setup.ensure_directories().ok());
            DG_CHECK(setup.save_settings(settings_with_reserved_fields()).ok());
        }
        std::error_code ec;
        std::filesystem::create_directories(
            std::filesystem::path(paths.settings_path() + ".lock"), ec);
        DG_CHECK(!ec);
        dp::PersistenceOptions options;
        options.enable_write_lock = true;
        options.lock_retries = 0;
        options.lock_retry_delay_ms = 0;
        dp::PersistenceService service(paths, options);
        du::SettingsUiController controller(service);
        std::string error;
        DG_CHECK(controller.open(&error));
        DG_CHECK(controller.is_open());
        DG_CHECK(!controller.is_editable());
        DG_CHECK_EQ(controller.load_status(), ds::LoadStatus::IoFailure);
        DG_CHECK(error.find("I/O error") != std::string::npos);
        DG_CHECK(!controller.set_setting(du::SettingId::VolumeMaster,
                                         du::SettingValue::make_number(10)));
        DG_CHECK(!controller.reset_defaults());
        DG_CHECK(controller.back());
        DG_CHECK(!controller.is_open());
    }

    // (d) Settings file becomes newer-schema while editing a language change:
    // confirm pre-flight refuses and keeps the dialog + draft open.
    {
        TempDir tmp("refuse_confirm_newer_settings");
        const dp::PersistencePaths paths = make_paths(tmp, "app");
        dp::PersistenceService service(paths);
        DG_CHECK(service.ensure_directories().ok());
        const ds::GameUserSettings initial = settings_with_reserved_fields();
        DG_CHECK(service.save_settings(initial).ok());
        const std::string initial_bytes = read_bytes(paths.settings_path());

        du::SettingsUiController controller(service);
        std::string error;
        DG_CHECK(controller.open(&error));
        DG_CHECK(controller.set_language("ja"));
        const std::string newer = newer_settings_payload_bytes();
        DG_CHECK(write_bytes(paths.settings_path(), newer));
        DG_CHECK(controller.request_confirm());
        DG_CHECK_EQ(controller.confirm_yes(), du::ApplyOutcome::RefusedBlockedLoad);
        DG_CHECK(controller.confirm_open());
        DG_CHECK(controller.dirty());
        DG_CHECK(controller.last_error().find("newer version") != std::string::npos);
        DG_CHECK_EQ(text_of(controller.runtime(), du::settings_paths::kConfirmStatusText),
                    controller.last_error());
        DG_CHECK_EQ(read_bytes(paths.settings_path()), newer);
        DG_CHECK(!path_exists(paths.system_path()));
        // Cancel the dialog and Back closes without any write.
        DG_CHECK(controller.cancel_confirm());
        DG_CHECK(!controller.confirm_open());
        DG_CHECK(controller.dirty());
        DG_CHECK_EQ(controller.draft().language, std::string("ja"));
        DG_CHECK(controller.back());
        DG_CHECK_EQ(read_bytes(paths.settings_path()), newer);
        DG_CHECK(!path_exists(paths.system_path()));
        // Reference to silence unused warning is not needed; initial_bytes was
        // only used to assert the file existed before the simulated upgrade.
        DG_CHECK(!initial_bytes.empty());
    }

    // (e) SystemSave becomes newer-schema while editing a language change:
    // set_language is refused by the pre-flight and nothing is written.
    {
        TempDir tmp("refuse_confirm_newer_system");
        const dp::PersistencePaths paths = make_paths(tmp, "app");
        dp::PersistenceService service(paths);
        DG_CHECK(service.ensure_directories().ok());
        const ds::GameUserSettings initial = settings_with_reserved_fields();
        DG_CHECK(service.save_settings(initial).ok());
        const std::string initial_bytes = read_bytes(paths.settings_path());
        const std::string newer_system = newer_system_payload_bytes();
        DG_CHECK(!newer_system.empty());
        DG_CHECK(write_bytes(paths.system_path(), newer_system));

        du::SettingsUiController controller(service);
        std::string error;
        DG_CHECK(controller.open(&error));
        DG_CHECK(controller.is_editable());
        DG_CHECK(controller.set_language("ja"));
        DG_CHECK(controller.request_confirm());
        DG_CHECK_EQ(controller.confirm_yes(), du::ApplyOutcome::RefusedBlockedLoad);
        DG_CHECK(controller.confirm_open());
        DG_CHECK(controller.dirty());
        DG_CHECK(controller.last_error().find("system save") != std::string::npos);
        DG_CHECK(controller.last_error().find("newer version") != std::string::npos);
        DG_CHECK_EQ(read_bytes(paths.system_path()), newer_system);
        DG_CHECK_EQ(read_bytes(paths.settings_path()), initial_bytes);
        DG_CHECK(controller.cancel_confirm());
        DG_CHECK(controller.back());
        DG_CHECK_EQ(read_bytes(paths.system_path()), newer_system);
        DG_CHECK_EQ(read_bytes(paths.settings_path()), initial_bytes);
    }
}

// ===========================================================================
// 12. Every setting roundtrips durably through controller -> confirm -> disk
// ===========================================================================

DG_TEST(every_setting_roundtrips_through_controller_and_restart) {
    std::size_t roundtrips = 0;
    for (const du::SettingOption& option : du::player_setting_options()) {
        TempDir tmp("rt");
        const dp::PersistencePaths paths = make_paths(tmp, "app");
        dp::PersistenceService service(paths);
        DG_CHECK(service.ensure_directories().ok());
        dg::audio::Mixer mixer;
        du::SettingsUiController controller(service, nullptr, &mixer);
        std::string error = "unset";
        DG_CHECK(controller.open(&error));
        DG_CHECK(error.empty());
        DG_CHECK_EQ(controller.load_status(), ds::LoadStatus::DefaultsFileMissing);
        DG_CHECK(controller.is_editable());

        const du::SettingValue target = target_value_for(option.id);
        CHECK_VALUE_EQ(du::read_setting(controller.committed(), option.id),
                       du::default_setting_value(option.id));
        bool changed = false;
        if (option.kind == du::SettingKind::Bool) {
            changed = controller.toggle_setting(option.id);
        } else if (option.id == du::SettingId::Language) {
            changed = controller.set_language(target.string_value);
        } else {
            changed = controller.set_setting(option.id, target);
        }
        DG_CHECK(changed);
        CHECK_VALUE_EQ(du::read_setting(controller.draft(), option.id), target);
        DG_CHECK(controller.dirty());
        DG_CHECK_EQ(controller.dirty_setting_count(), std::size_t{1});
        const std::vector<std::string> dirty = controller.dirty_setting_keys();
        DG_CHECK_EQ(dirty.size(), std::size_t{1});
        if (!dirty.empty()) {
            DG_CHECK_EQ(dirty[0], option.key);
        }

        DG_CHECK(controller.request_confirm());
        DG_CHECK(controller.confirm_open());
        DG_CHECK_EQ(controller.confirm_yes(), du::ApplyOutcome::Ok);
        DG_CHECK(!controller.dirty());
        CHECK_VALUE_EQ(du::read_setting(controller.committed(), option.id), target);

        // "Restart": brand new service and controller over the same directory.
        dp::PersistenceService restarted_service(paths);
        du::SettingsUiController restarted(restarted_service);
        error = "unset";
        DG_CHECK(restarted.open(&error));
        DG_CHECK(error.empty());
        DG_CHECK_EQ(restarted.load_status(), ds::LoadStatus::Loaded);
        DG_CHECK(restarted.is_editable());
        DG_CHECK(!restarted.dirty());
        CHECK_VALUE_EQ(du::read_setting(restarted.committed(), option.id), target);
        CHECK_VALUE_EQ(du::read_setting(restarted.draft(), option.id), target);
        DG_CHECK(restarted.committed() == controller.committed());
        ++roundtrips;
    }
    DG_CHECK_EQ(roundtrips, std::size_t{15});
}

// ===========================================================================
// 13. Pause menu controller flow
// ===========================================================================

DG_TEST(pause_menu_controller_flow) {
    du::PauseMenuController pause;
    DG_CHECK(pause.open());
    DG_CHECK(pause.is_open());
    DG_CHECK(pause.is_screen_ready());
    DG_CHECK(!pause.confirm_open());
    DG_CHECK(pause.pending_action() == du::PauseAction::None);
    DG_CHECK(!pause.has_pending_trick_list_request());
    DG_CHECK(focused_on(pause.runtime(), du::pause_paths::kTrickListButton));
    DG_CHECK_EQ(text_of(pause.runtime(), du::pause_paths::kTitle), std::string("MENU"));
    DG_CHECK_EQ(text_of(pause.runtime(), du::pause_paths::kSettingsLabel),
                std::string("Settings"));
    DG_CHECK(drawn(pause.runtime(), du::pause_paths::kMainContent));
    DG_CHECK(!drawn(pause.runtime(), du::pause_paths::kConfirmOverlay));
    DG_CHECK(!drawn(pause.runtime(), du::pause_paths::kTrickNewBadge));

    // Status panel values + NEW badge visibility.
    du::PauseStatus status;
    status.level = 12;
    status.max_intoxication = 30;
    status.lives = 4;
    status.starting_hand = 5;
    status.max_hand = 8;
    status.souls = 1234;
    status.show_trick_new_badge = true;
    pause.set_status(status);
    DG_CHECK_EQ(text_of(pause.runtime(), du::pause_paths::kLevelValue), std::string("12"));
    DG_CHECK_EQ(text_of(pause.runtime(), du::pause_paths::kMaxIntoxicationValue),
                std::string("30"));
    DG_CHECK_EQ(text_of(pause.runtime(), du::pause_paths::kLivesValue), std::string("4"));
    DG_CHECK_EQ(text_of(pause.runtime(), du::pause_paths::kStartingHandValue),
                std::string("5"));
    DG_CHECK_EQ(text_of(pause.runtime(), du::pause_paths::kMaxHandValue), std::string("8"));
    DG_CHECK_EQ(text_of(pause.runtime(), du::pause_paths::kSoulsValue), std::string("1234"));
    DG_CHECK(state_bool(pause.runtime(), "show_trick_badge", true));
    DG_CHECK(drawn(pause.runtime(), du::pause_paths::kTrickNewBadge));
    status.show_trick_new_badge = false;
    pause.set_status(status);
    DG_CHECK(!drawn(pause.runtime(), du::pause_paths::kTrickNewBadge));
    DG_CHECK(pause.status().level == 12);
    DG_CHECK(pause.status().souls == 1234);

    // Trick list host request.
    DG_CHECK(pause.activate_path(du::pause_paths::kTrickListButton));
    DG_CHECK(pause.has_pending_trick_list_request());
    DG_CHECK(pause.take_trick_list_request());
    DG_CHECK(!pause.has_pending_trick_list_request());
    DG_CHECK(!pause.take_trick_list_request());
    DG_CHECK(pause.pending_action() == du::PauseAction::None);

    // Explicit circular menu navigation.
    DG_CHECK(pause.focus_path(du::pause_paths::kSettingsButton));
    DG_CHECK(pause.move_focus(dg::ui::NavDirection::Down));
    DG_CHECK(focused_on(pause.runtime(), du::pause_paths::kTitleButton));
    DG_CHECK(pause.move_focus(dg::ui::NavDirection::Down));
    DG_CHECK(focused_on(pause.runtime(), du::pause_paths::kQuitButton));
    DG_CHECK(pause.move_focus(dg::ui::NavDirection::Down));
    DG_CHECK(focused_on(pause.runtime(), du::pause_paths::kBackButton));
    DG_CHECK(pause.move_focus(dg::ui::NavDirection::Down));
    DG_CHECK(focused_on(pause.runtime(), du::pause_paths::kTrickListButton));
    DG_CHECK(pause.move_focus(dg::ui::NavDirection::Down));
    DG_CHECK(focused_on(pause.runtime(), du::pause_paths::kSettingsButton));
    DG_CHECK(pause.move_focus(dg::ui::NavDirection::Up));
    DG_CHECK(focused_on(pause.runtime(), du::pause_paths::kTrickListButton));
    DG_CHECK(pause.move_focus(dg::ui::NavDirection::Up));
    DG_CHECK(focused_on(pause.runtime(), du::pause_paths::kBackButton));

    // Return to title confirmation: default focus Cancel, message and trap.
    DG_CHECK(pause.activate_path(du::pause_paths::kTitleButton));
    DG_CHECK(pause.confirm_open());
    DG_CHECK(pause.confirm_kind() == du::PauseConfirmKind::ReturnToTitle);
    DG_CHECK(state_bool(pause.runtime(), "confirm_open", true));
    DG_CHECK(focused_on(pause.runtime(), du::pause_paths::kConfirmCancelButton));
    DG_CHECK_EQ(text_of(pause.runtime(), du::pause_paths::kConfirmMessage),
                std::string("Return to the title screen?\nThe current round will not be saved."));
    DG_CHECK(!drawn(pause.runtime(), du::pause_paths::kMainContent));
    DG_CHECK(drawn(pause.runtime(), du::pause_paths::kConfirmOverlay));
    DG_CHECK(pause.move_focus(dg::ui::NavDirection::Left));
    DG_CHECK(focused_on(pause.runtime(), du::pause_paths::kConfirmOkButton));
    DG_CHECK(pause.move_focus(dg::ui::NavDirection::Right));
    DG_CHECK(focused_on(pause.runtime(), du::pause_paths::kConfirmCancelButton));
    DG_CHECK(!pause.move_focus(dg::ui::NavDirection::Right));
    DG_CHECK(focused_on(pause.runtime(), du::pause_paths::kConfirmCancelButton));
    pause.move_focus(dg::ui::NavDirection::Up);
    DG_CHECK(focused_on(pause.runtime(), du::pause_paths::kConfirmCancelButton) ||
             focused_on(pause.runtime(), du::pause_paths::kConfirmOkButton));

    // Cancel restores focus to the button that opened the dialog.
    DG_CHECK(pause.activate_path(du::pause_paths::kConfirmCancelButton));
    DG_CHECK(!pause.confirm_open());
    DG_CHECK(pause.confirm_kind() == du::PauseConfirmKind::None);
    DG_CHECK(pause.is_open());
    DG_CHECK(focused_on(pause.runtime(), du::pause_paths::kTitleButton));
    DG_CHECK(pause.pending_action() == du::PauseAction::None);

    // Quit confirmation uses the quit message; OK records QuitGame and closes.
    DG_CHECK(pause.activate_path(du::pause_paths::kQuitButton));
    DG_CHECK(pause.confirm_open());
    DG_CHECK(pause.confirm_kind() == du::PauseConfirmKind::QuitGame);
    DG_CHECK_EQ(text_of(pause.runtime(), du::pause_paths::kConfirmMessage),
                std::string("Quit the game?\nThe current round will not be saved."));
    DG_CHECK(pause.activate_path(du::pause_paths::kConfirmOkButton));
    DG_CHECK(!pause.confirm_open());
    DG_CHECK(!pause.is_open());
    DG_CHECK(pause.pending_action() == du::PauseAction::QuitGame);
    DG_CHECK(pause.take_action() == du::PauseAction::QuitGame);
    DG_CHECK(pause.take_action() == du::PauseAction::None);

    // Reopen: title confirm OK records ReturnToTitle.
    DG_CHECK(pause.open());
    DG_CHECK(pause.pending_action() == du::PauseAction::None);
    DG_CHECK(pause.activate_path(du::pause_paths::kTitleButton));
    DG_CHECK(pause.confirm_ok());
    DG_CHECK(!pause.is_open());
    DG_CHECK(pause.pending_action() == du::PauseAction::ReturnToTitle);
    DG_CHECK(pause.take_action() == du::PauseAction::ReturnToTitle);

    // Reopen: Back records Resume and closes; close() clears pending state.
    DG_CHECK(pause.open());
    DG_CHECK(pause.activate_path(du::pause_paths::kBackButton));
    DG_CHECK(!pause.is_open());
    DG_CHECK(pause.pending_action() == du::PauseAction::Resume);
    DG_CHECK(pause.take_action() == du::PauseAction::Resume);
    DG_CHECK(pause.pending_action() == du::PauseAction::None);

    DG_CHECK(pause.open());
    DG_CHECK(pause.activate_path(du::pause_paths::kTrickListButton));
    DG_CHECK(pause.has_pending_trick_list_request());
    pause.close();
    DG_CHECK(!pause.is_open());
    DG_CHECK(!pause.has_pending_trick_list_request());
    DG_CHECK(pause.pending_action() == du::PauseAction::None);

    // Invalid state calls fail cleanly.
    DG_CHECK(!pause.request_confirm(du::PauseConfirmKind::None));
    DG_CHECK(!pause.cancel_confirm());
    DG_CHECK(!pause.confirm_ok());
    DG_CHECK(!pause.move_focus(dg::ui::NavDirection::Down));
    DG_CHECK(!pause.activate_focused());
    DG_CHECK(!pause.focus_path(du::pause_paths::kBackButton));
    DG_CHECK(!pause.sync_embedded_settings());
    DG_CHECK(!pause.process_actions());

    // Open pause with no settings controller bound: Settings action is handled
    // as a no-op and never activates an embedded screen.
    DG_CHECK(pause.open());
    DG_CHECK(pause.activate_path(du::pause_paths::kSettingsButton));
    DG_CHECK(!pause.settings_active());
    DG_CHECK(pause.is_open());
    DG_CHECK(pause.pending_action() == du::PauseAction::None);
    DG_CHECK(!pause.confirm_open());
    pause.close();
}

// ===========================================================================
// 14. Pause menu embeds settings screen and re-localizes on language change
// ===========================================================================

DG_TEST(pause_menu_embeds_settings_and_relocalizes) {
    TempDir tmp("pause_settings");
    const dp::PersistencePaths paths = make_paths(tmp, "app");
    dp::PersistenceService service(paths);
    DG_CHECK(service.ensure_directories().ok());
    dg::audio::Mixer mixer;
    dg::loc_ui::LocUiRuntime loc;
    if (!load_loc(loc)) {
        return;
    }
    DG_CHECK(loc.select_language("en"));

    du::SettingsUiController settings(service, &loc, &mixer);
    du::PauseMenuController pause(&loc);
    pause.set_settings_controller(&settings);
    DG_CHECK(pause.settings_controller() == &settings);
    DG_CHECK(pause.open());
    DG_CHECK_EQ(text_of(pause.runtime(), du::pause_paths::kTitle), std::string("MENU"));
    DG_CHECK(focused_on(pause.runtime(), du::pause_paths::kTrickListButton));

    // Populate status so we can verify it survives an embedded settings round
    // trip and re-localization.
    du::PauseStatus status;
    status.level = 7;
    status.max_intoxication = 24;
    status.lives = 3;
    status.starting_hand = 4;
    status.max_hand = 9;
    status.souls = 777;
    status.show_trick_new_badge = true;
    pause.set_status(status);

    // Settings button delegates to the embedded settings controller.
    DG_CHECK(pause.activate_path(du::pause_paths::kSettingsButton));
    DG_CHECK(pause.settings_active());
    DG_CHECK(settings.is_open());
    DG_CHECK(settings.is_editable());
    DG_CHECK_EQ(settings.load_status(), ds::LoadStatus::DefaultsFileMissing);
    DG_CHECK_EQ(settings.committed().language, std::string("en"));
    // While the embedded screen is active the pause menu ignores input.
    DG_CHECK(!pause.move_focus(dg::ui::NavDirection::Down));
    DG_CHECK(!pause.activate_focused());
    DG_CHECK(!pause.focus_path(du::pause_paths::kQuitButton));
    DG_CHECK(!pause.activate_path(du::pause_paths::kQuitButton));
    DG_CHECK(!pause.process_actions());
    DG_CHECK(!pause.confirm_open());
    DG_CHECK(pause.pending_action() == du::PauseAction::None);

    // Change language + master volume in the embedded settings screen, apply
    // and close it. Confirm succeeds and writes SystemSave + settings.
    DG_CHECK(settings.set_language("ja"));
    DG_CHECK(settings.set_setting(du::SettingId::VolumeMaster,
                                  du::SettingValue::make_number(45.0)));
    DG_CHECK(settings.dirty());
    DG_CHECK(settings.request_confirm());
    DG_CHECK_EQ(settings.confirm_yes(), du::ApplyOutcome::Ok);
    DG_CHECK_EQ(loc.selected_language(), std::string("ja"));
    DG_CHECK_EQ(service.load_system().value.language, std::string("ja"));
    DG_CHECK_EQ(service.load_settings().value.language, std::string("ja"));
    DG_CHECK_EQ(service.load_settings().value.sound_volume_master, 45);
    // Settings screen is re-localized immediately to Japanese.
    const std::string ja_settings_title =
        loc.lookup("SYS_05BTN_SET.SYS_05BTN_SET_000").text;
    DG_CHECK(!ja_settings_title.empty());
    DG_CHECK(ja_settings_title != std::string("SETTINGS"));
    DG_CHECK_EQ(text_of(settings.runtime(), du::settings_paths::kTitle), ja_settings_title);
    DG_CHECK(settings.back());
    DG_CHECK(!settings.is_open());
    // Pause screen has not yet been refreshed while the embedded screen was
    // active.
    DG_CHECK_EQ(text_of(pause.runtime(), du::pause_paths::kTitle), std::string("MENU"));

    // Frame sync notices the close, re-localizes the pause menu in Japanese
    // and restores focus to the Settings button.
    DG_CHECK(pause.sync_embedded_settings());
    DG_CHECK(!pause.settings_active());
    DG_CHECK(pause.sync_embedded_settings() == false);
    const std::string ja_menu_title = loc.lookup("SYS_05BTN_MNU.SYS_05BTN_MNU_000").text;
    DG_CHECK(!ja_menu_title.empty());
    DG_CHECK_EQ(text_of(pause.runtime(), du::pause_paths::kTitle), ja_menu_title);
    const std::string ja_settings_label =
        loc.lookup("SYS_05BTN_MNU.SYS_05BTN_MNU_011").text;
    DG_CHECK(ja_settings_label != std::string("Settings"));
    DG_CHECK_EQ(text_of(pause.runtime(), du::pause_paths::kSettingsLabel), ja_settings_label);
    DG_CHECK_EQ(text_of(pause.runtime(), du::pause_paths::kLevelValue), std::string("7"));
    DG_CHECK_EQ(text_of(pause.runtime(), du::pause_paths::kSoulsValue), std::string("777"));
    DG_CHECK(drawn(pause.runtime(), du::pause_paths::kTrickNewBadge));
    DG_CHECK(focused_on(pause.runtime(), du::pause_paths::kSettingsButton));
    DG_CHECK(pause.is_open());
    DG_CHECK(pause.pending_action() == du::PauseAction::None);

    // Re-opening settings through the pause button reloads the persisted
    // Japanese settings (no dirty draft).
    DG_CHECK(pause.activate_path(du::pause_paths::kSettingsButton));
    DG_CHECK(pause.settings_active());
    DG_CHECK(settings.is_open());
    DG_CHECK(settings.is_editable());
    DG_CHECK_EQ(settings.load_status(), ds::LoadStatus::Loaded);
    DG_CHECK(!settings.dirty());
    DG_CHECK_EQ(settings.committed().language, std::string("ja"));
    DG_CHECK_EQ(settings.committed().sound_volume_master, 45);
    DG_CHECK_NEAR(mixer.busVolume(dg::audio::BusId::Master), 0.45, 1e-6);
    DG_CHECK(settings.back());
    DG_CHECK(pause.sync_embedded_settings());
    DG_CHECK(focused_on(pause.runtime(), du::pause_paths::kSettingsButton));
    DG_CHECK_EQ(text_of(pause.runtime(), du::pause_paths::kTitle), ja_menu_title);

    // Pause menu still behaves normally after the embedded round trip:
    // Back resumes and records the host request.
    DG_CHECK(pause.activate_path(du::pause_paths::kBackButton));
    DG_CHECK(!pause.is_open());
    DG_CHECK(pause.take_action() == du::PauseAction::Resume);

    // Detaching the settings controller clears the active flag.
    DG_CHECK(pause.open());
    DG_CHECK(pause.activate_path(du::pause_paths::kSettingsButton));
    DG_CHECK(pause.settings_active());
    pause.set_settings_controller(nullptr);
    DG_CHECK(!pause.settings_active());
    DG_CHECK(pause.settings_controller() == nullptr);
    DG_CHECK(pause.focus_path(du::pause_paths::kSettingsButton));
    pause.close();
}

}  // namespace

// ===========================================================================
// Runner
// ===========================================================================

int main() {
    const auto& tests = dg::test::registry();
    int failed_tests = 0;
    std::printf("Running %llu dg_settings_ui tests\n",
                static_cast<unsigned long long>(tests.size()));
    for (const auto& test : tests) {
        const int before = dg::test::failure_count();
        std::printf("[ RUN  ] %s\n", test.name.c_str());
        test.fn();
        const int after = dg::test::failure_count();
        if (after == before) {
            std::printf("[  OK  ] %s\n", test.name.c_str());
        } else {
            std::printf("[ FAIL ] %s (%d failed checks)\n", test.name.c_str(), after - before);
            ++failed_tests;
        }
    }
    const int total = static_cast<int>(tests.size());
    std::printf("Summary: %d/%d tests passed, %d failed checks\n", total - failed_tests, total,
                dg::test::failure_count());
    return failed_tests == 0 ? 0 : 1;
}
