// Deterministic host tests for the r28 runtime persistence service and the
// BootFlow BootSaveStore adapter. All file I/O happens inside unique
// per-test temporary directories; no original game files are used.
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <functional>
#include <memory>
#include <string>
#include <string_view>
#include <thread>
#include <utility>
#include <vector>

#include "core/event.h"
#include "core/state_machine.h"
#include "dg/persistence/boot_adapter.hpp"
#include "dg/persistence/language.hpp"
#include "dg/persistence/paths.hpp"
#include "dg/persistence/service.hpp"
#include "dg/persistence/slot.hpp"
#include "dg/save/codec.hpp"
#include "dg/save/dgrs.hpp"
#include "dg/save/game_user_settings.hpp"
#include "dg/save/gameplay.hpp"
#include "dg/save/paths.hpp"
#include "dg/save/save_io.hpp"
#include "dg/save/settings.hpp"
#include "gameplay/boot_sequence.h"
#include "test_harness.h"

namespace dg::test {

inline std::string to_text(dg::save::LoadStatus value) {
    return dg::save::load_status_name(value);
}
inline std::string to_text(dg::save::ErrorCode value) {
    return dg::save::error_code_name(value);
}
inline std::string to_text(dg::persistence::SlotState value) {
    return dg::persistence::slot_state_name(value);
}
inline std::string to_text(dg::gameplay::boot::BootPhase value) {
    return dg::gameplay::boot::phase_name(value);
}
inline std::string to_text(dg::gameplay::boot::BootErrorCode value) {
    return dg::gameplay::boot::boot_error_code_name(value);
}
inline std::string to_text(dg::gameplay::boot::BootSaveStatus value) {
    using dg::gameplay::boot::BootSaveStatus;
    switch (value) {
        case BootSaveStatus::Ok: return "Ok";
        case BootSaveStatus::NotFound: return "NotFound";
        case BootSaveStatus::Corrupt: return "Corrupt";
        case BootSaveStatus::IoError: return "IoError";
    }
    return "Unknown";
}

}  // namespace dg::test

namespace {

namespace boot = dg::gameplay::boot;
namespace ds = dg::save;
namespace dp = dg::persistence;

// ---------------------------------------------------------------------------
// Temp dirs, file helpers, environment guards
// ---------------------------------------------------------------------------

struct TempDir {
    std::filesystem::path path;

    explicit TempDir(const char* tag = "t") {
        static std::atomic<int> counter{0};
        const auto stamp = std::chrono::steady_clock::now().time_since_epoch().count();
        const auto base = std::filesystem::temp_directory_path();
        path = base / ("dg_r28_" + std::string(tag) + "_" + std::to_string(stamp) + "_" +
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
    const ds::FileReadResult result = ds::read_file(path, 16 * 1024 * 1024);
    return result.ok() ? result.bytes : std::string();
}

bool write_bytes(const std::string& path, const std::string& bytes) {
    const std::filesystem::path p(path);
    std::error_code ec;
    if (p.has_parent_path()) std::filesystem::create_directories(p.parent_path(), ec);
    std::ofstream out(p, std::ios::binary | std::ios::trunc);
    if (!out) return false;
    out.write(bytes.data(), static_cast<std::streamsize>(bytes.size()));
    return static_cast<bool>(out);
}

bool erase_file(const std::string& path) {
    std::error_code ec;
    return std::filesystem::remove(std::filesystem::path(path), ec);
}

bool ends_with(const std::string& value, const std::string& suffix) {
    return value.size() >= suffix.size() &&
           value.compare(value.size() - suffix.size(), suffix.size(), suffix) == 0;
}

bool starts_with(const std::string& value, const std::string& prefix) {
    return value.size() >= prefix.size() && value.compare(0, prefix.size(), prefix) == 0;
}

void set_env_value(const std::string& name, const std::string& value) {
#ifdef _WIN32
    _putenv_s(name.c_str(), value.c_str());
#else
    if (value.empty()) {
        unsetenv(name.c_str());
    } else {
        setenv(name.c_str(), value.c_str(), 1);
    }
#endif
}

class EnvGuard {
public:
    explicit EnvGuard(std::vector<std::string> names) : names_(std::move(names)) {
        for (const std::string& name : names_) {
            const char* current = std::getenv(name.c_str());
            saved_.emplace_back(current ? std::string(current) : std::string());
            set_env_value(name, "");
        }
    }
    ~EnvGuard() {
        for (size_t i = 0; i < names_.size(); ++i) {
            set_env_value(names_[i], saved_[i]);
        }
    }
    EnvGuard(const EnvGuard&) = delete;
    EnvGuard& operator=(const EnvGuard&) = delete;

private:
    std::vector<std::string> names_;
    std::vector<std::string> saved_;
};

// ---------------------------------------------------------------------------
// Model samples
// ---------------------------------------------------------------------------

ds::ProfileSave sample_profile(int coins) {
    ds::ProfileSave p = ds::default_profile_save();
    p.last_saved_time = "2026-12-29T10:11:12Z";
    p.clear_round_index = 2;
    p.unlocked_drink_ids = {"drink.rum", "drink.gin"};
    p.current_skill_item_ids = {"item.lens"};
    p.achieved_ending_ids = {"ending.true"};
    p.acquired_tip_ids = {"tip.001"};
    p.search.in_progress = true;
    p.search.remaining_search_count = 3;
    p.search.max_search_count = 7;
    p.search.rabbit_found = true;
    p.coins = coins;
    p.player_level = 4;
    p.total_xp = 321;
    p.run_alcohol_consumed = 12.5;
    p.acquired_soul_counts["soul.alpha"] = 2;
    p.each_round_win_counts["round.1"] = 1;
    p.has_seen_first_play_help = true;
    ds::sanitize_profile_save(p);
    return p;
}

ds::ChallengeSave sample_challenge() {
    ds::ChallengeSave c;
    c.last_saved_time = "2026-12-29T10:11:12Z";
    c.max_started_internal_level = 5;
    c.battle_round = 3;
    c.battle_uses_level4 = true;
    c.bgm_game_level = 2;
    ds::sanitize_challenge_save(c);
    return c;
}

ds::SystemSave sample_system() {
    ds::SystemSave s;
    s.language = "ja";
    s.no_language_select = false;
    s.boot_flow_played = true;
    s.last_window_title = "Drunken Goddess Reflux";
    return s;
}

ds::GameUserSettings sample_settings() {
    ds::GameUserSettings s = ds::default_game_user_settings();
    s.text_speed_type = ds::kTextSpeedFast;
    s.sound_volume_master = 73;
    s.sound_volume_bgm = 40;
    s.sound_volume_se = 55;
    s.sound_volume_voice = 12;
    s.look_sensitivity_mouse = 2.2;
    s.look_sensitivity_gamepad = 1.5;
    s.invert_look_y_gamepad = true;
    s.search_field_of_view = 105.0;
    s.quality_index = 2;
    s.language = "fr";
    ds::sanitize_game_user_settings(s);
    return s;
}

ds::AchievementsSave sample_achievements() {
    ds::AchievementsSave a;
    ds::AchievementRecord first;
    first.unlocked = true;
    first.unlocked_at_utc = "2026-12-29T10:11:12Z";
    a.records["ach.first"] = first;
    ds::AchievementRecord pending;
    pending.pending = true;
    a.records["ach.pending"] = pending;
    ds::AchievementStatRecord stat;
    stat.value = 42;
    stat.pending_delta = 1;
    a.stats["stat.ko"] = stat;
    ds::sanitize_achievements_save(a);
    return a;
}

ds::Settings sample_legacy_settings(const std::string& language_tag) {
    ds::Settings s = ds::default_settings();
    s.audio.master_volume = 0.35;
    s.audio.bgm_volume = 0.5;
    s.audio.se_volume = 0.9;
    s.audio.voice_volume = 1.0;
    s.display.width = 1280;
    s.display.height = 720;
    s.input.mouse_sensitivity = 2.5;
    s.input.gamepad_sensitivity = 1.5;
    s.input.invert_y = true;
    s.language.language = language_tag;
    s.language.text_speed = 2.0;
    return s;
}

ds::GameUserSettings expected_legacy_settings(const std::string& language_tag) {
    return ds::game_user_settings_from_legacy_v1(sample_legacy_settings(language_tag));
}

std::string legacy_envelope_bytes(const std::string& language_tag, int version = 1,
                                  const std::string& kind = "settings") {
    ds::Envelope env;
    env.kind = kind;
    env.version = version;
    env.payload = ds::settings_to_json(sample_legacy_settings(language_tag));
    const ds::Result<std::string> encoded = ds::encode_envelope(env, true);
    return encoded.ok() ? encoded.value() : std::string();
}

std::string make_slot_dgrs(int payload_slot, int coins) {
    dp::SaveSlot slot = dp::default_save_slot(payload_slot);
    slot.slot = payload_slot;
    slot.label = "payload-" + std::to_string(payload_slot);
    slot.profile.coins = coins;
    const ds::Result<std::string> bytes =
        dp::make_save_slot_codec().encode(dp::save_slot_to_json(slot), true);
    return bytes.ok() ? bytes.value() : std::string();
}

std::string make_newer_system_payload(int version) {
    ds::Json payload = ds::Json::object();
    payload.set("schemaVersion", version);
    payload.set("language", "ja");
    payload.set("noLanguageSelect", false);
    payload.set("bootFlowPlayed", true);
    payload.set("lastWindowTitle", "future");
    const ds::Result<std::string> bytes = ds::encode_dgrs(payload, true);
    return bytes.ok() ? bytes.value() : std::string();
}

// ---------------------------------------------------------------------------
// BootFlow helpers
// ---------------------------------------------------------------------------

constexpr double kDt = 1.0 / 60.0;

boot::BootConfig fast_boot_config() {
    boot::BootConfig config;
    config.timing.splash_lead_in_seconds = 0.05;
    config.timing.splash_seconds = 0.05;
    config.timing.min_loading_seconds = 0.05;
    config.timing.load_timeout_seconds = 1.0;
    config.timing.fade_in_seconds = 0.1;
    config.timing.hold_seconds = 0.1;
    config.timing.min_input_seconds = 0.1;
    config.timing.timeout_seconds = 0.5;
    config.timing.logo_fallback_duration_seconds = 0.1;
    return config;
}

template <typename Predicate>
int run_until(dg::core::StateMachine& machine, Predicate predicate, int max_steps = 3000) {
    int steps = 0;
    while (steps < max_steps && !predicate()) {
        machine.step(kDt);
        ++steps;
    }
    return steps;
}

void send_event(dg::core::StateMachine& machine, dg::core::EventType type) {
    machine.events().push(type);
    machine.step(kDt);
}

// Fresh-profile order after LanguageSelect Confirm: Legal Notice (waits for an
// explicit Confirm once its min-input gate has elapsed; auto-advance is off),
// then the fast splash and logo timings auto-advance to Title.
template <typename CtxPtr>
void drive_notice_and_finish_boot(dg::core::StateMachine& machine, const CtxPtr& ctx) {
    run_until(machine, [&ctx]() { return ctx->phase == boot::BootPhase::Notice; }, 200);
    run_until(machine, [&ctx]() {
        return ctx->phase == boot::BootPhase::Notice && ctx->phase_elapsed >= 0.15;
    }, 200);
    send_event(machine, boot::boot_events::kConfirm);
    run_until(machine, [&ctx]() { return ctx->phase == boot::BootPhase::Title; }, 2000);
}

std::string entered_states_joined(const boot::BootContext& ctx) {
    std::string out;
    for (const boot::BootTraceEntry& entry : ctx.trace) {
        if (entry.action != "enter") continue;
        if (!out.empty()) out += ",";
        out += entry.state;
    }
    return out;
}

bool has_trace(const boot::BootContext& ctx, std::string_view action, std::string_view state,
               std::string_view detail_needle = {}) {
    for (const boot::BootTraceEntry& entry : ctx.trace) {
        if (entry.action == action && entry.state == state &&
            (detail_needle.empty() || entry.detail.find(detail_needle) != std::string::npos)) {
            return true;
        }
    }
    return false;
}

struct BootRig {
    std::shared_ptr<dp::PersistenceBootSaveStore> store;
    std::shared_ptr<boot::MemoryBootAssetSource> assets;
    std::shared_ptr<boot::SyntheticBootMediaPlayer> media;
    boot::BootDependencies deps;
};

BootRig make_boot_rig(dp::PersistencePaths paths, dp::PersistenceOptions options,
                      const boot::BootConfig& config) {
    BootRig rig;
    rig.store = std::make_shared<dp::PersistenceBootSaveStore>(std::move(paths), options);
    rig.assets = std::make_shared<boot::MemoryBootAssetSource>(config.required_assets);
    rig.media = std::make_shared<boot::SyntheticBootMediaPlayer>();
    rig.deps.assets = rig.assets;
    rig.deps.save_store = rig.store;
    rig.deps.media = rig.media;
    return rig;
}

// ===========================================================================
// Paths
// ===========================================================================

DG_TEST(paths_layout_for_root_and_slots) {
    const dp::PersistencePaths paths =
        dp::persistence_paths_for_root("C:\\dgps4-test\\root\\", "C:\\dgps4-test\\legacy\\");
    DG_CHECK_EQ(paths.root, std::string("C:/dgps4-test/root"));
    DG_CHECK_EQ(paths.legacy_root, std::string("C:/dgps4-test/legacy"));
    DG_CHECK_EQ(paths.profile_path(), std::string("C:/dgps4-test/root/save/profile.sav"));
    DG_CHECK_EQ(paths.challenge_path(), std::string("C:/dgps4-test/root/save/challenge.sav"));
    DG_CHECK_EQ(paths.system_path(), std::string("C:/dgps4-test/root/save/system.sav"));
    DG_CHECK_EQ(paths.settings_path(), std::string("C:/dgps4-test/root/config/settings.sav"));
    DG_CHECK_EQ(paths.achievements_path(),
                std::string("C:/dgps4-test/root/config/achievements.sav"));
    DG_CHECK_EQ(paths.benchmark_marker_path(),
                std::string("C:/dgps4-test/root/config/benchmark_in_progress.txt"));
    DG_CHECK_EQ(paths.slot_path(0), std::string("C:/dgps4-test/root/save/slots/slot_0.sav"));
    DG_CHECK_EQ(paths.slot_path(15), std::string("C:/dgps4-test/root/save/slots/slot_15.sav"));
    DG_CHECK_EQ(paths.slot_path(-1), std::string(""));
    DG_CHECK_EQ(paths.slot_path(16), std::string(""));
    DG_CHECK_EQ(dp::kMaxSaveSlots, 16);
    DG_CHECK_EQ(paths.legacy_settings_path(), std::string("C:/dgps4-test/root/settings.json"));
    DG_CHECK_EQ(paths.legacy_root_settings_path(),
                std::string("C:/dgps4-test/legacy/settings.json"));
    DG_CHECK_EQ(paths.legacy_slot_path(2),
                std::string("C:/dgps4-test/legacy/saves/slot_2.json"));
    DG_CHECK_EQ(paths.legacy_slot_path(-1), std::string(""));

    // Without a legacy root the active root is searched for legacy inputs.
    const dp::PersistencePaths root_only = dp::persistence_paths_for_root("C:/dgps4-test/root");
    DG_CHECK_EQ(root_only.legacy_root_settings_path(), std::string(""));
    DG_CHECK_EQ(root_only.legacy_settings_path(), std::string("C:/dgps4-test/root/settings.json"));
    DG_CHECK_EQ(root_only.legacy_slot_path(2),
                std::string("C:/dgps4-test/root/saves/slot_2.json"));

    // Empty root produces relative paths for the DGRS files.
    const dp::PersistencePaths relative = dp::persistence_paths_for_root("");
    DG_CHECK_EQ(relative.profile_path(), std::string("save/profile.sav"));
    DG_CHECK_EQ(relative.settings_path(), std::string("config/settings.sav"));
    DG_CHECK_EQ(relative.slot_path(1), std::string("save/slots/slot_1.sav"));
    DG_CHECK_EQ(relative.legacy_settings_path(), std::string("settings.json"));
    DG_CHECK_EQ(relative.legacy_slot_path(1), std::string(""));

    // r04 dg_save DGRS layout is identical under the same root.
    const ds::SavePaths save_paths =
        ds::dgrs_save_paths_for(ds::SavePlatform::Host, "C:/dgps4-test/root");
    DG_CHECK_EQ(save_paths.profile_path(), paths.profile_path());
    DG_CHECK_EQ(save_paths.challenge_path(), paths.challenge_path());
    DG_CHECK_EQ(save_paths.system_path(), paths.system_path());
    DG_CHECK_EQ(save_paths.game_settings_path(), paths.settings_path());
    DG_CHECK_EQ(save_paths.achievements_path(), paths.achievements_path());
    DG_CHECK_EQ(save_paths.benchmark_marker_path(), paths.benchmark_marker_path());
    DG_CHECK_EQ(save_paths.settings_path(), paths.legacy_settings_path());
    DG_CHECK_EQ(save_paths.slot_path(3), root_only.legacy_slot_path(3));

    // PS4 legacy root is a pure function (host build uses "").
    DG_CHECK_EQ(dp::legacy_save_root_for(true), std::string("/data/drunken-goddess-reflux"));
    DG_CHECK_EQ(dp::legacy_save_root_for(false), std::string(""));
    DG_CHECK_EQ(dp::default_legacy_save_root(), std::string(""));
}

DG_TEST(paths_platform_resolution_precedence) {
    EnvGuard env({"DG_SAVE_DIR", "DG_CACHE_DIR", "DG_PORTABLE"});

    dp::PersistencePathOptions options;
    options.app_name = "DGR28App";
    options.root_override = "C:\\r28\\approot\\";
    options.cache_override = "C:\\r28\\cache\\";
    options.legacy_root = "C:\\r28\\legacy\\";
    const dp::PersistencePaths overridden = dp::resolve_persistence_paths(options);
    DG_CHECK_EQ(overridden.root, std::string("C:/r28/approot"));
    DG_CHECK_EQ(overridden.cache_root, std::string("C:/r28/cache"));
    DG_CHECK_EQ(overridden.legacy_root, std::string("C:/r28/legacy"));

    // Portable mode: <exeDir>/save and <exeDir>/cache.
    dp::PersistencePathOptions portable;
    portable.app_name = "DGR28App";
    portable.portable = true;
    portable.executable_dir_override = "C:\\r28\\game\\bin";
    const dp::PersistencePaths portable_paths = dp::resolve_persistence_paths(portable);
    DG_CHECK_EQ(portable_paths.root, std::string("C:/r28/game/bin/save"));
    DG_CHECK_EQ(portable_paths.cache_root, std::string("C:/r28/game/bin/cache"));
    DG_CHECK_EQ(portable_paths.legacy_root, std::string(""));

    // OS default per-user location ends with <app>/save and <app>/cache.
    dp::PersistencePathOptions defaults;
    defaults.app_name = "DGR28App";
    const dp::PersistencePaths os_defaults = dp::resolve_persistence_paths(defaults);
    DG_CHECK(ends_with(os_defaults.root, "/DGR28App/save"));
    DG_CHECK(ends_with(os_defaults.cache_root, "/DGR28App/cache"));
    DG_CHECK(!os_defaults.root.empty());

    // Environment overrides ($DG_SAVE_DIR / $DG_CACHE_DIR) beat portable and
    // OS defaults but not explicit overrides.
    set_env_value("DG_SAVE_DIR", "C:\\r28\\env-save");
    set_env_value("DG_CACHE_DIR", "C:\\r28\\env-cache");
    const dp::PersistencePaths from_env = dp::resolve_persistence_paths(portable);
    DG_CHECK_EQ(from_env.root, std::string("C:/r28/env-save"));
    DG_CHECK_EQ(from_env.cache_root, std::string("C:/r28/env-cache"));

    dp::PersistencePathOptions both = options;
    both.portable = true;
    const dp::PersistencePaths override_wins = dp::resolve_persistence_paths(both);
    DG_CHECK_EQ(override_wins.root, std::string("C:/r28/approot"));
    DG_CHECK_EQ(override_wins.cache_root, std::string("C:/r28/cache"));

    // $DG_PORTABLE=1 switches an otherwise non-portable resolution.
    set_env_value("DG_SAVE_DIR", "");
    set_env_value("DG_CACHE_DIR", "");
    set_env_value("DG_PORTABLE", "1");
    dp::PersistencePathOptions env_portable;
    env_portable.app_name = "DGR28App";
    env_portable.executable_dir_override = "C:\\r28\\envgame";
    const dp::PersistencePaths env_portable_paths = dp::resolve_persistence_paths(env_portable);
    DG_CHECK_EQ(env_portable_paths.root, std::string("C:/r28/envgame/save"));
    DG_CHECK_EQ(env_portable_paths.cache_root, std::string("C:/r28/envgame/cache"));

    // Service factory uses the same resolution.
    const dp::PersistenceService service = dp::PersistenceService::for_platform(options);
    DG_CHECK_EQ(service.paths().root, std::string("C:/r28/approot"));
    DG_CHECK_EQ(service.paths().system_path(),
                std::string("C:/r28/approot/save/system.sav"));
}

// ===========================================================================
// Language policy
// ===========================================================================

DG_TEST(language_defaults_and_boot_config_seam) {
    const dp::LanguageDefaults defaults = dp::default_language_defaults();
    DG_CHECK_EQ(defaults.supported.size(), std::size_t{15});
    DG_CHECK_EQ(defaults.default_culture, std::string("en"));
    DG_CHECK(dp::validate_language_defaults(defaults));
    std::string error;
    DG_CHECK(dp::validate_language_defaults(defaults, &error));
    DG_CHECK(error.empty());

    DG_CHECK_EQ(dp::canonical_language(defaults, "PT-br"), std::string("pt-BR"));
    DG_CHECK_EQ(dp::canonical_language(defaults, "ZH-HANS"), std::string("zh-Hans"));
    DG_CHECK_EQ(dp::canonical_language(defaults, "ja"), std::string("ja"));
    DG_CHECK_EQ(dp::canonical_language(defaults, "xx"), std::string(""));
    DG_CHECK_EQ(dp::canonical_language(defaults, ""), std::string(""));

    DG_CHECK_EQ(dp::resolve_default_language(defaults, "fr"), std::string("fr"));
    DG_CHECK_EQ(dp::resolve_default_language(defaults, "FR"), std::string("fr"));
    DG_CHECK_EQ(dp::resolve_default_language(defaults, "xx"), std::string("en"));
    DG_CHECK_EQ(dp::resolve_default_language(defaults, ""), std::string("en"));

    const dp::LanguageDefaults french_fallback =
        dp::default_language_defaults_with_fallback("fr");
    DG_CHECK(dp::validate_language_defaults(french_fallback));
    DG_CHECK_EQ(dp::resolve_default_language(french_fallback, "xx"), std::string("fr"));
    DG_CHECK_EQ(dp::resolve_default_language(french_fallback, "ja"), std::string("ja"));

    // Invalid overrides are rejected.
    dp::LanguageDefaults bad = defaults;
    bad.default_culture = "xx";
    DG_CHECK(!dp::validate_language_defaults(bad, &error));
    DG_CHECK(error.find("default_culture") != std::string::npos);
    bad = defaults;
    bad.default_culture.clear();
    DG_CHECK(!dp::validate_language_defaults(bad));
    bad = defaults;
    bad.supported.push_back("xx");
    DG_CHECK(!dp::validate_language_defaults(bad, &error));
    DG_CHECK(error.find("15 culture") != std::string::npos);
    bad = defaults;
    bad.supported.push_back("EN");
    DG_CHECK(!dp::validate_language_defaults(bad));
    bad = defaults;
    bad.supported.push_back("bad tag");
    DG_CHECK(!dp::validate_language_defaults(bad));
    bad = defaults;
    bad.supported.clear();
    bad.default_culture = "en";
    DG_CHECK(dp::validate_language_defaults(bad));  // empty = built-in table

    // Subset/reordering table is valid.
    dp::LanguageDefaults subset;
    subset.supported = {"fr", "en"};
    subset.default_culture = "fr";
    DG_CHECK(dp::validate_language_defaults(subset));
    DG_CHECK_EQ(dp::canonical_language(subset, "de"), std::string(""));
    DG_CHECK_EQ(dp::canonical_language(subset, "EN"), std::string("en"));
    subset.default_culture = "de";
    DG_CHECK(!dp::validate_language_defaults(subset));

    // BootConfig seam: 15 languages + b18 default_language.
    const boot::BootConfig game = boot::BootConfig::game_defaults();
    const dp::LanguageDefaults from_game = dp::language_defaults_from_boot_config(game);
    DG_CHECK(dp::validate_language_defaults(from_game));
    DG_CHECK_EQ(from_game.supported.size(), std::size_t{15});
    DG_CHECK_EQ(from_game.default_culture, std::string("en"));

    boot::BootConfig ja_default = game;
    ja_default.default_language = "ja";
    const dp::LanguageDefaults from_ja = dp::language_defaults_from_boot_config(ja_default);
    DG_CHECK(dp::validate_language_defaults(from_ja));
    DG_CHECK_EQ(from_ja.default_culture, std::string("ja"));

    boot::BootConfig restricted = game;
    restricted.languages = {boot::BootLanguage{"fr", "key.fr"},
                            boot::BootLanguage{"en", "key.en"}};
    restricted.default_language = "fr";
    const dp::LanguageDefaults from_restricted =
        dp::language_defaults_from_boot_config(restricted);
    DG_CHECK(dp::validate_language_defaults(from_restricted));
    DG_CHECK_EQ(from_restricted.supported.size(), std::size_t{2});
    DG_CHECK_EQ(from_restricted.supported[0], std::string("fr"));
    DG_CHECK_EQ(from_restricted.default_culture, std::string("fr"));

    boot::BootConfig broken = game;
    broken.default_language = "zz";
    const dp::LanguageDefaults from_broken = dp::language_defaults_from_boot_config(broken);
    DG_CHECK(dp::validate_language_defaults(from_broken));
    DG_CHECK_EQ(from_broken.default_culture, std::string("en"));

    boot::BootConfig unknown = game;
    unknown.languages = {boot::BootLanguage{"zz", "key.zz"}};
    unknown.default_language = "zz";
    const dp::LanguageDefaults from_unknown = dp::language_defaults_from_boot_config(unknown);
    DG_CHECK_EQ(from_unknown.supported.size(), std::size_t{15});
    DG_CHECK_EQ(from_unknown.default_culture, std::string("en"));
}

DG_TEST(language_sync_ownership_and_idempotence) {
    const dp::LanguageDefaults defaults = dp::default_language_defaults();

    // Settings mirror alone never creates a saved system language; first-run
    // picker must stay available.
    {
        ds::SystemSave system = ds::default_system_save();
        ds::GameUserSettings settings = ds::default_game_user_settings();
        settings.language = "fr";
        const dp::LanguageSyncReport report =
            dp::sync_language_models(system, settings, defaults);
        DG_CHECK(!report.system_changed);
        DG_CHECK(!report.settings_changed);
        DG_CHECK(!report.system_language_invalid);
        DG_CHECK(!report.settings_language_invalid);
        DG_CHECK(!report.has_saved_language);
        DG_CHECK_EQ(report.active_language, std::string("fr"));
        DG_CHECK(system.language.empty());
        DG_CHECK(system.no_language_select);
        DG_CHECK_EQ(settings.language, std::string("fr"));
    }

    // Saved system language wins and is mirrored into settings; idempotent.
    {
        ds::SystemSave system = ds::default_system_save();
        system.language = "ja";
        system.no_language_select = false;
        ds::GameUserSettings settings = ds::default_game_user_settings();
        settings.language = "en";
        const dp::LanguageSyncReport first =
            dp::sync_language_models(system, settings, defaults);
        DG_CHECK(!first.system_changed);
        DG_CHECK(first.settings_changed);
        DG_CHECK(first.has_saved_language);
        DG_CHECK_EQ(first.active_language, std::string("ja"));
        DG_CHECK_EQ(settings.language, std::string("ja"));
        const dp::LanguageSyncReport second =
            dp::sync_language_models(system, settings, defaults);
        DG_CHECK(!second.system_changed);
        DG_CHECK(!second.settings_changed);
        DG_CHECK_EQ(second.active_language, std::string("ja"));
    }

    // Unsupported system language is cleared and flags the picker.
    {
        ds::SystemSave system = ds::default_system_save();
        system.language = "xx";
        system.no_language_select = false;
        ds::GameUserSettings settings = ds::default_game_user_settings();
        settings.language = "de";
        const dp::LanguageSyncReport report =
            dp::sync_language_models(system, settings, defaults);
        DG_CHECK(report.system_changed);
        DG_CHECK(report.system_language_invalid);
        DG_CHECK(!report.settings_changed);
        DG_CHECK(!report.settings_language_invalid);
        DG_CHECK(!report.has_saved_language);
        DG_CHECK_EQ(report.active_language, std::string("de"));
        DG_CHECK(system.language.empty());
        DG_CHECK(system.no_language_select);
        DG_CHECK_EQ(settings.language, std::string("de"));
    }

    // Unsupported settings language resets to the configured default; the
    // saved system language still wins as the mirror.
    {
        ds::SystemSave system = ds::default_system_save();
        ds::GameUserSettings settings = ds::default_game_user_settings();
        settings.language = "zz";
        const dp::LanguageSyncReport report =
            dp::sync_language_models(system, settings, defaults);
        DG_CHECK(report.settings_changed);
        DG_CHECK(report.settings_language_invalid);
        DG_CHECK_EQ(settings.language, std::string("en"));
        DG_CHECK(!report.has_saved_language);
        DG_CHECK_EQ(report.active_language, std::string("en"));

        const dp::LanguageDefaults french =
            dp::default_language_defaults_with_fallback("fr");
        ds::GameUserSettings settings2 = ds::default_game_user_settings();
        settings2.language = "zz";
        dp::sync_language_models(system, settings2, french);
        DG_CHECK_EQ(settings2.language, std::string("fr"));

        system.language = "pt-br";
        system.no_language_select = false;
        settings.language = "zz";
        const dp::LanguageSyncReport report3 =
            dp::sync_language_models(system, settings, defaults);
        DG_CHECK(report3.settings_language_invalid);
        DG_CHECK_EQ(system.language, std::string("pt-BR"));
        DG_CHECK(report3.system_changed);  // case canonicalized
        DG_CHECK_EQ(settings.language, std::string("pt-BR"));
        DG_CHECK_EQ(report3.active_language, std::string("pt-BR"));
    }

    // Inconsistent no_language_select flags are normalized.
    {
        ds::SystemSave system = ds::default_system_save();
        system.language = "ja";
        system.no_language_select = true;
        ds::GameUserSettings settings = ds::default_game_user_settings();
        settings.language = "ja";
        const dp::LanguageSyncReport report =
            dp::sync_language_models(system, settings, defaults);
        DG_CHECK(report.system_changed);
        DG_CHECK(!system.no_language_select);
        DG_CHECK_EQ(system.language, std::string("ja"));

        ds::SystemSave system2 = ds::default_system_save();
        system2.language.clear();
        system2.no_language_select = false;
        ds::GameUserSettings settings2 = ds::default_game_user_settings();
        const dp::LanguageSyncReport report2 =
            dp::sync_language_models(system2, settings2, defaults);
        DG_CHECK(report2.system_changed);
        DG_CHECK(system2.no_language_select);
        DG_CHECK(!report2.has_saved_language);
    }

    // Subset table: language outside the configured subset is invalid.
    {
        dp::LanguageDefaults subset;
        subset.supported = {"fr", "en"};
        subset.default_culture = "fr";
        ds::SystemSave system = ds::default_system_save();
        system.language = "de";
        system.no_language_select = false;
        ds::GameUserSettings settings = ds::default_game_user_settings();
        settings.language = "de";
        const dp::LanguageSyncReport report =
            dp::sync_language_models(system, settings, subset);
        DG_CHECK(report.system_changed);
        DG_CHECK(report.system_language_invalid);
        DG_CHECK(report.settings_changed);
        DG_CHECK(report.settings_language_invalid);
        DG_CHECK(system.language.empty());
        DG_CHECK(system.no_language_select);
        DG_CHECK_EQ(settings.language, std::string("fr"));
        DG_CHECK(!report.has_saved_language);
        DG_CHECK_EQ(report.active_language, std::string("fr"));
    }
}

// ===========================================================================
// Typed stores
// ===========================================================================

DG_TEST(service_missing_files_and_bootstrap) {
    TempDir tmp("bootstrap");
    const dp::PersistencePaths paths =
        dp::persistence_paths_for_root(tmp.root() + "/appdata");
    const dp::PersistenceService service(paths);

    DG_CHECK(!service.has_game_save());
    DG_CHECK(!path_exists(tmp.root() + "/appdata"));

    const dp::SystemLoadResult system = service.load_system();
    DG_CHECK_EQ(system.status, ds::LoadStatus::DefaultsFileMissing);
    DG_CHECK_EQ(system.error, ds::ErrorCode::Ok);
    DG_CHECK(!system.usable());
    DG_CHECK(system.used_defaults);
    DG_CHECK(system.value == ds::default_system_save());
    DG_CHECK(system.value.language.empty());
    DG_CHECK(system.value.no_language_select);
    DG_CHECK(!system.value.boot_flow_played);

    const dp::ProfileLoadResult profile = service.load_profile();
    DG_CHECK_EQ(profile.status, ds::LoadStatus::DefaultsFileMissing);
    DG_CHECK(!profile.usable());
    DG_CHECK(profile.value == ds::default_profile_save());

    const dp::ChallengeLoadResult challenge = service.load_challenge();
    DG_CHECK_EQ(challenge.status, ds::LoadStatus::DefaultsFileMissing);
    DG_CHECK(!challenge.usable());
    DG_CHECK(challenge.value == ds::default_challenge_save());

    const dp::AchievementsLoadResult achievements = service.load_achievements();
    DG_CHECK_EQ(achievements.status, ds::LoadStatus::DefaultsFileMissing);
    DG_CHECK(!achievements.usable());
    DG_CHECK(achievements.value == ds::default_achievements_save());

    const dp::SettingsLoadResult settings = service.load_settings();
    DG_CHECK_EQ(settings.status, ds::LoadStatus::DefaultsFileMissing);
    DG_CHECK(!settings.usable());
    DG_CHECK_EQ(settings.value.language, std::string("en"));
    DG_CHECK(settings.value == ds::default_game_user_settings());
    DG_CHECK(!settings.migrated_legacy);

    const dp::SlotLoadResult slot = service.load_slot(0);
    DG_CHECK_EQ(slot.status, ds::LoadStatus::DefaultsFileMissing);
    DG_CHECK(!slot.usable());
    DG_CHECK(slot.value == dp::default_save_slot(0));

    const dp::PersistenceSnapshot snapshot = service.load_all();
    DG_CHECK(!snapshot.has_game_save);
    DG_CHECK_EQ(snapshot.system.status, ds::LoadStatus::DefaultsFileMissing);
    DG_CHECK_EQ(snapshot.slots.size(), std::size_t{16});
    for (const dp::SlotInfo& info : snapshot.slots) {
        DG_CHECK_EQ(info.state, dp::SlotState::Empty);
    }

    // Reads never create the application root.
    DG_CHECK(!path_exists(tmp.root() + "/appdata"));

    const dp::BootstrapResult boot = service.bootstrap();
    DG_CHECK(boot.ok);
    DG_CHECK(boot.settings_created);
    DG_CHECK_EQ(boot.settings.status, ds::LoadStatus::Loaded);
    DG_CHECK(boot.settings.usable());
    DG_CHECK_EQ(boot.settings.value.language, std::string("en"));
    DG_CHECK(boot.language.ok);
    DG_CHECK(!boot.language.report.has_saved_language);
    DG_CHECK_EQ(boot.language.report.active_language, std::string("en"));
    DG_CHECK(!boot.language.report.system_changed);
    DG_CHECK(!boot.language.system_saved);
    DG_CHECK(!boot.language.settings_saved);

    DG_CHECK(path_exists(tmp.root() + "/appdata/save/slots"));
    DG_CHECK(path_exists(tmp.root() + "/appdata/config"));
    DG_CHECK(path_exists(paths.settings_path()));
    DG_CHECK(!path_exists(paths.system_path()));
    DG_CHECK(!path_exists(paths.profile_path()));
    DG_CHECK(!path_exists(paths.challenge_path()));
    DG_CHECK(!path_exists(paths.achievements_path()));

    const dp::SettingsLoadResult reloaded = service.load_settings();
    DG_CHECK_EQ(reloaded.status, ds::LoadStatus::Loaded);
    DG_CHECK(reloaded.usable());
    DG_CHECK(reloaded.value == ds::default_game_user_settings());

    const dp::LanguageSyncOutcome sync = service.sync_language(true);
    DG_CHECK(sync.ok);
    DG_CHECK(!sync.report.has_saved_language);
    DG_CHECK(!sync.system_saved);
    DG_CHECK(!sync.settings_saved);
    DG_CHECK(!path_exists(paths.system_path()));

    const dp::BootstrapResult second = service.bootstrap();
    DG_CHECK(second.ok);
    DG_CHECK(!second.settings_created);
    DG_CHECK_EQ(second.settings.status, ds::LoadStatus::Loaded);
}

DG_TEST(service_typed_roundtrip_and_atomic_backup) {
    TempDir tmp("typed");
    const dp::PersistencePaths paths =
        dp::persistence_paths_for_root(tmp.sub("app"));
    const dp::PersistenceService service(paths);

    const ds::SystemSave system = sample_system();
    const ds::ProfileSave profile = sample_profile(120);
    const ds::ChallengeSave challenge = sample_challenge();
    const ds::GameUserSettings settings = sample_settings();
    const ds::AchievementsSave achievements = sample_achievements();

    DG_CHECK(service.save_system(system).ok());
    DG_CHECK(service.save_profile(profile).ok());
    DG_CHECK(service.save_challenge(challenge).ok());
    DG_CHECK(service.save_settings(settings).ok());
    DG_CHECK(service.save_achievements(achievements).ok());

    DG_CHECK(!path_exists(paths.system_path() + ".bak"));
    DG_CHECK(!path_exists(paths.profile_path() + ".bak"));
    DG_CHECK(!path_exists(paths.profile_path() + ".tmp"));

    for (const std::string& file : {paths.system_path(), paths.profile_path(),
                                    paths.challenge_path(), paths.settings_path(),
                                    paths.achievements_path()}) {
        const std::string bytes = read_bytes(file);
        DG_CHECK(starts_with(bytes, "DGRS"));
        const ds::Result<ds::DgrsFile> decoded = ds::decode_dgrs(bytes);
        DG_CHECK(decoded.ok());
        if (decoded.ok()) {
            const ds::Json* version = decoded.value().payload.find("schemaVersion");
            DG_CHECK(version != nullptr && version->is_integer());
            if (version != nullptr) {
                const int64_t expected =
                    file == paths.settings_path()
                        ? ds::kGameUserSettingsSchemaVersion
                        : file == paths.profile_path()
                              ? ds::kProfileSchemaVersion
                              : file == paths.system_path()
                                    ? ds::kSystemSchemaVersion
                                    : file == paths.challenge_path()
                                          ? ds::kChallengeSchemaVersion
                                          : ds::kAchievementsSchemaVersion;
                DG_CHECK_EQ(version->as_int(), expected);
            }
        }
    }

    // System payload keys on disk.
    {
        const ds::Result<ds::DgrsFile> decoded = ds::decode_dgrs(read_bytes(paths.system_path()));
        DG_CHECK(decoded.ok());
        if (decoded.ok()) {
            const ds::Json& payload = decoded.value().payload;
            DG_CHECK_EQ(payload.find("language")->as_string(), std::string("ja"));
            DG_CHECK_EQ(payload.find("noLanguageSelect")->as_bool(), false);
            DG_CHECK_EQ(payload.find("bootFlowPlayed")->as_bool(), true);
            DG_CHECK_EQ(payload.find("lastWindowTitle")->as_string(),
                        std::string("Drunken Goddess Reflux"));
        }
    }

    const dp::SystemLoadResult loaded_system = service.load_system();
    DG_CHECK_EQ(loaded_system.status, ds::LoadStatus::Loaded);
    DG_CHECK(loaded_system.usable());
    DG_CHECK(loaded_system.value == system);
    const dp::ProfileLoadResult loaded_profile = service.load_profile();
    DG_CHECK_EQ(loaded_profile.status, ds::LoadStatus::Loaded);
    DG_CHECK(loaded_profile.usable());
    DG_CHECK(loaded_profile.value == profile);
    const dp::ChallengeLoadResult loaded_challenge = service.load_challenge();
    DG_CHECK_EQ(loaded_challenge.status, ds::LoadStatus::Loaded);
    DG_CHECK(loaded_challenge.value == challenge);
    const dp::SettingsLoadResult loaded_settings = service.load_settings();
    DG_CHECK_EQ(loaded_settings.status, ds::LoadStatus::Loaded);
    DG_CHECK(loaded_settings.value == settings);
    const dp::AchievementsLoadResult loaded_achievements = service.load_achievements();
    DG_CHECK_EQ(loaded_achievements.status, ds::LoadStatus::Loaded);
    DG_CHECK(loaded_achievements.value == achievements);

    // Second save rotates the previous primary to .bak.
    const std::string first_profile_bytes = read_bytes(paths.profile_path());
    ds::ProfileSave updated = profile;
    updated.coins = 121;
    DG_CHECK(service.save_profile(updated).ok());
    DG_CHECK(path_exists(paths.profile_path() + ".bak"));
    DG_CHECK_EQ(read_bytes(paths.profile_path() + ".bak"), first_profile_bytes);
    const std::string second_profile_bytes = read_bytes(paths.profile_path());
    DG_CHECK(second_profile_bytes != first_profile_bytes);
    DG_CHECK(!path_exists(paths.profile_path() + ".tmp"));
    const dp::ProfileLoadResult reloaded = service.load_profile();
    DG_CHECK_EQ(reloaded.status, ds::LoadStatus::Loaded);
    DG_CHECK_EQ(reloaded.value.coins, 121);

    // load_all returns a consistent snapshot of every store.
    const dp::PersistenceSnapshot snapshot = service.load_all();
    DG_CHECK(snapshot.has_game_save);
    DG_CHECK(snapshot.system.usable());
    DG_CHECK(snapshot.profile.usable());
    DG_CHECK_EQ(snapshot.profile.value.coins, 121);
    DG_CHECK(snapshot.challenge.usable());
    DG_CHECK(snapshot.settings.usable());
    DG_CHECK(snapshot.achievements.usable());
    DG_CHECK_EQ(snapshot.slots.size(), std::size_t{16});
}

DG_TEST(service_corruption_quarantine_and_backup_recovery) {
    TempDir tmp("corrupt");
    const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
    const dp::PersistenceService service(paths);

    // Two saves: primary = coins 200, backup = coins 100.
    DG_CHECK(service.save_profile(sample_profile(100)).ok());
    DG_CHECK(service.save_profile(sample_profile(200)).ok());
    DG_CHECK(path_exists(paths.profile_path() + ".bak"));

    // Corrupt primary recovers from backup and rewrites primary.
    DG_CHECK(write_bytes(paths.profile_path(), std::string("garbage-primary-bytes")));
    const dp::ProfileLoadResult recovered = service.load_profile();
    DG_CHECK_EQ(recovered.status, ds::LoadStatus::RecoveredFromBackup);
    DG_CHECK_EQ(recovered.error, ds::ErrorCode::Ok);
    DG_CHECK(recovered.usable());
    DG_CHECK(!recovered.used_defaults);
    DG_CHECK_EQ(recovered.value.coins, 100);
    DG_CHECK_EQ(read_bytes(paths.profile_path() + ".corrupt"),
                std::string("garbage-primary-bytes"));
    DG_CHECK(starts_with(read_bytes(paths.profile_path()), "DGRS"));
    DG_CHECK(recovered.detail.find("recovered from backup") != std::string::npos);
    const dp::ProfileLoadResult after_recovery = service.load_profile();
    DG_CHECK_EQ(after_recovery.status, ds::LoadStatus::Loaded);
    DG_CHECK_EQ(after_recovery.value.coins, 100);

    // Corrupt primary + corrupt backup -> defaults + quarantine both.
    DG_CHECK(write_bytes(paths.profile_path(), std::string("bad-primary-2")));
    DG_CHECK(write_bytes(paths.profile_path() + ".bak", std::string("bad-backup-2")));
    const dp::ProfileLoadResult dead = service.load_profile();
    DG_CHECK_EQ(dead.status, ds::LoadStatus::DefaultsAfterCorruption);
    DG_CHECK(dead.used_defaults);
    DG_CHECK(!dead.usable());
    DG_CHECK(dead.error != ds::ErrorCode::Ok);
    DG_CHECK(dead.value == ds::default_profile_save());
    DG_CHECK_EQ(read_bytes(paths.profile_path() + ".corrupt"),
                std::string("bad-primary-2"));
    DG_CHECK_EQ(read_bytes(paths.profile_path() + ".bak.corrupt"),
                std::string("bad-backup-2"));
    DG_CHECK(!path_exists(paths.profile_path()));
    DG_CHECK(!path_exists(paths.profile_path() + ".bak"));
    DG_CHECK(!dead.detail.empty());

    // update_* refuses to overwrite an unrecoverable corrupt file and leaves
    // recovery evidence in .corrupt instead of writing defaults.
    DG_CHECK(write_bytes(paths.challenge_path(), std::string("challenge-corrupt")));
    bool mutator_called = false;
    const ds::Result<void> update = service.update_challenge(
        [&mutator_called](ds::ChallengeSave& c) {
            mutator_called = true;
            c.battle_round = 9;
            return true;
        });
    DG_CHECK(!update.ok());
    DG_CHECK(update.error().code != ds::ErrorCode::Ok);
    DG_CHECK(!mutator_called);
    DG_CHECK(!path_exists(paths.challenge_path()));
    DG_CHECK_EQ(read_bytes(paths.challenge_path() + ".corrupt"),
                std::string("challenge-corrupt"));
    DG_CHECK(!path_exists(paths.challenge_path() + ".lock"));

    // Missing store after quarantine starts from defaults on the next update.
    const ds::Result<void> fresh = service.update_profile([](ds::ProfileSave& p) {
        p.coins = 7;
        return true;
    });
    DG_CHECK(fresh.ok());
    const dp::ProfileLoadResult created = service.load_profile();
    DG_CHECK_EQ(created.status, ds::LoadStatus::Loaded);
    DG_CHECK_EQ(created.value.coins, 7);
}

DG_TEST(service_newer_schema_is_preserved) {
    TempDir tmp("newer");
    const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
    const dp::PersistenceService service(paths);

    DG_CHECK(write_bytes(paths.system_path(), make_newer_system_payload(77)));
    // Write a newer-schema challenge DGRS payload.
    {
        ds::Json payload = ds::Json::object();
        payload.set("schemaVersion", 55);
        const ds::Result<std::string> bytes = ds::encode_dgrs(payload, true);
        DG_CHECK(bytes.ok());
        if (bytes.ok()) DG_CHECK(write_bytes(paths.challenge_path(), bytes.value()));
    }
    const std::string newer_system = read_bytes(paths.system_path());
    const std::string newer_challenge = read_bytes(paths.challenge_path());
    DG_CHECK(!newer_system.empty());
    DG_CHECK(!newer_challenge.empty());

    const dp::SystemLoadResult system = service.load_system();
    DG_CHECK_EQ(system.status, ds::LoadStatus::UnsupportedNewerVersion);
    DG_CHECK_EQ(system.error, ds::ErrorCode::UnsupportedVersion);
    DG_CHECK(system.used_defaults);
    DG_CHECK(!system.usable());
    DG_CHECK(system.value == ds::default_system_save());
    DG_CHECK_EQ(read_bytes(paths.system_path()), newer_system);

    const dp::ChallengeLoadResult challenge = service.load_challenge();
    DG_CHECK_EQ(challenge.status, ds::LoadStatus::UnsupportedNewerVersion);
    DG_CHECK_EQ(challenge.error, ds::ErrorCode::UnsupportedVersion);
    DG_CHECK(!challenge.usable());
    DG_CHECK_EQ(read_bytes(paths.challenge_path()), newer_challenge);

    // Direct saves refuse to overwrite newer-schema primaries.
    const ds::Result<void> save_system = service.save_system(sample_system());
    DG_CHECK(!save_system.ok());
    DG_CHECK_EQ(save_system.error().code, ds::ErrorCode::UnsupportedVersion);
    DG_CHECK_EQ(read_bytes(paths.system_path()), newer_system);
    const ds::Result<void> save_challenge = service.save_challenge(sample_challenge());
    DG_CHECK(!save_challenge.ok());
    DG_CHECK_EQ(save_challenge.error().code, ds::ErrorCode::UnsupportedVersion);
    DG_CHECK_EQ(read_bytes(paths.challenge_path()), newer_challenge);

    // update_* refuses too.
    const ds::Result<void> update_system = service.update_system([](ds::SystemSave& s) {
        s.language = "en";
        return true;
    });
    DG_CHECK(!update_system.ok());
    DG_CHECK_EQ(update_system.error().code, ds::ErrorCode::UnsupportedVersion);
    const ds::Result<void> update_challenge =
        service.update_challenge([](ds::ChallengeSave& c) {
            c.battle_round = 1;
            return true;
        });
    DG_CHECK(!update_challenge.ok());
    DG_CHECK_EQ(update_challenge.error().code, ds::ErrorCode::UnsupportedVersion);
    DG_CHECK_EQ(read_bytes(paths.system_path()), newer_system);
    DG_CHECK_EQ(read_bytes(paths.challenge_path()), newer_challenge);
    DG_CHECK(!path_exists(paths.system_path() + ".bak"));
    DG_CHECK(!path_exists(paths.system_path() + ".corrupt"));

    // Language sync and boot-state persistence refuse to overwrite newer data.
    const dp::LanguageSyncOutcome sync = service.sync_language(true);
    DG_CHECK(!sync.ok);
    DG_CHECK_EQ(sync.error, ds::ErrorCode::UnsupportedVersion);
    DG_CHECK_EQ(read_bytes(paths.system_path()), newer_system);
    const dp::BootStateSaveResult boot_state =
        service.save_boot_state({true, true, "fr"});
    DG_CHECK(!boot_state.ok);
    DG_CHECK_EQ(boot_state.error, ds::ErrorCode::UnsupportedVersion);
    DG_CHECK_EQ(read_bytes(paths.system_path()), newer_system);

    // load_all surfaces the newer status without modifying files.
    const dp::PersistenceSnapshot snapshot = service.load_all();
    DG_CHECK_EQ(snapshot.system.status, ds::LoadStatus::UnsupportedNewerVersion);
    DG_CHECK_EQ(snapshot.challenge.status, ds::LoadStatus::UnsupportedNewerVersion);
    DG_CHECK_EQ(read_bytes(paths.system_path()), newer_system);
    DG_CHECK_EQ(read_bytes(paths.challenge_path()), newer_challenge);
}

// ===========================================================================
// Save slots
// ===========================================================================

DG_TEST(service_save_slots_lifecycle_and_listing) {
    TempDir tmp("slots");
    const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
    const dp::PersistenceService service(paths);

    DG_CHECK_EQ(dp::default_save_slot(99).slot, 15);
    DG_CHECK_EQ(dp::default_save_slot(-4).slot, 0);
    DG_CHECK_EQ(paths.slot_path(16), std::string(""));

    std::vector<dp::SlotInfo> slots = service.list_slots();
    DG_CHECK_EQ(slots.size(), std::size_t{16});
    for (int i = 0; i < 16; ++i) {
        DG_CHECK_EQ(slots[static_cast<size_t>(i)].slot, i);
        DG_CHECK_EQ(slots[static_cast<size_t>(i)].state, dp::SlotState::Empty);
    }
    DG_CHECK(!path_exists(tmp.sub("app/save/slots")));

    // Out-of-range operations fail with ValidationFailed and create nothing.
    for (const int bad_slot : {-1, 16, 999}) {
        const dp::SlotLoadResult bad_load = service.load_slot(bad_slot);
        DG_CHECK_EQ(bad_load.status, ds::LoadStatus::IoFailure);
        DG_CHECK_EQ(bad_load.error, ds::ErrorCode::ValidationFailed);
        DG_CHECK(bad_load.used_defaults);
        DG_CHECK(!bad_load.usable());
        DG_CHECK(bad_load.value == dp::default_save_slot(0));
        DG_CHECK(bad_load.detail.find("out of range 0..15") != std::string::npos);

        const ds::Result<dp::SaveSlot> bad_create = service.create_slot(bad_slot);
        DG_CHECK(!bad_create.ok());
        DG_CHECK_EQ(bad_create.error().code, ds::ErrorCode::ValidationFailed);

        dp::SaveSlot bad_slot_value = dp::default_save_slot(0);
        bad_slot_value.slot = bad_slot;
        const ds::Result<void> bad_save = service.save_slot(bad_slot_value);
        DG_CHECK(!bad_save.ok());
        DG_CHECK_EQ(bad_save.error().code, ds::ErrorCode::ValidationFailed);

        const ds::Result<void> bad_update =
            service.update_slot(bad_slot, [](dp::SaveSlot&) { return true; });
        DG_CHECK(!bad_update.ok());
        DG_CHECK_EQ(bad_update.error().code, ds::ErrorCode::ValidationFailed);

        const ds::Result<void> bad_delete = service.delete_slot(bad_slot);
        DG_CHECK(!bad_delete.ok());
        DG_CHECK_EQ(bad_delete.error().code, ds::ErrorCode::ValidationFailed);
    }
    DG_CHECK(!path_exists(tmp.sub("app")));

    // create_slot overrides initial.slot, sanitizes text/play time, and returns
    // the stored value.
    dp::SaveSlot initial = dp::default_save_slot(7);
    initial.saved_at = std::string(100, 't') + "\x02";
    initial.label = std::string("My") + "\x01" + "Slot" + std::string(200, 'x');
    initial.play_time_seconds = -25;
    initial.profile = sample_profile(321);
    initial.challenge = sample_challenge();
    const ds::Result<dp::SaveSlot> created = service.create_slot(0, initial);
    DG_CHECK(created.ok());
    if (created.ok()) {
        DG_CHECK_EQ(created.value().slot, 0);
        DG_CHECK_EQ(created.value().saved_at, std::string(64, 't'));
        DG_CHECK_EQ(created.value().label.size(), dp::kMaxSlotLabelLength);
        DG_CHECK(starts_with(created.value().label, "MySlotxxxx"));
        DG_CHECK(created.value().label.find('\x01') == std::string::npos);
        DG_CHECK_EQ(created.value().play_time_seconds, 0);
        DG_CHECK_EQ(created.value().profile.coins, 321);
        DG_CHECK_EQ(created.value().profile.clear_round_index, 2);
        DG_CHECK_EQ(created.value().challenge.max_started_internal_level, 5);
    }
    DG_CHECK(path_exists(paths.slot_path(0)));
    DG_CHECK(starts_with(read_bytes(paths.slot_path(0)), "DGRS"));
    DG_CHECK(!path_exists(paths.slot_path(0) + ".bak"));

    // Duplicate create fails with AlreadyExists without touching the file.
    const std::string slot0_bytes = read_bytes(paths.slot_path(0));
    const ds::Result<dp::SaveSlot> duplicate =
        service.create_slot(0, dp::default_save_slot(0));
    DG_CHECK(!duplicate.ok());
    DG_CHECK_EQ(duplicate.error().code, ds::ErrorCode::AlreadyExists);
    DG_CHECK_EQ(read_bytes(paths.slot_path(0)), slot0_bytes);

    // create_slot works at the last valid slot index.
    const ds::Result<dp::SaveSlot> created15 = service.create_slot(15, initial);
    DG_CHECK(created15.ok());
    if (created15.ok()) DG_CHECK_EQ(created15.value().slot, 15);
    DG_CHECK(path_exists(paths.slot_path(15)));

    // list_slots reports summaries without writing anything.
    std::vector<dp::SlotInfo> listed_slots = service.list_slots();
    DG_CHECK_EQ(listed_slots.size(), std::size_t{16});
    DG_CHECK_EQ(listed_slots[0].slot, 0);
    DG_CHECK_EQ(listed_slots[0].state, dp::SlotState::Valid);
    DG_CHECK_EQ(listed_slots[0].detail, std::string(""));
    DG_CHECK_EQ(listed_slots[0].summary.label.size(), dp::kMaxSlotLabelLength);
    DG_CHECK(starts_with(listed_slots[0].summary.label, "MySlotxxxx"));
    DG_CHECK_EQ(listed_slots[0].summary.saved_at, std::string(64, 't'));
    DG_CHECK_EQ(listed_slots[0].summary.play_time_seconds, 0);
    DG_CHECK_EQ(listed_slots[0].summary.clear_round_index, 2);
    DG_CHECK_EQ(listed_slots[0].summary.player_level, 4);
    DG_CHECK_EQ(listed_slots[0].summary.coins, 321);
    DG_CHECK_EQ(listed_slots[15].state, dp::SlotState::Valid);
    DG_CHECK_EQ(listed_slots[15].summary.coins, 321);
    DG_CHECK_EQ(listed_slots[1].state, dp::SlotState::Empty);
    DG_CHECK_EQ(listed_slots[1].detail, std::string(""));

    // load_slot returns the stored payload.
    const dp::SlotLoadResult loaded0 = service.load_slot(0);
    DG_CHECK_EQ(loaded0.status, ds::LoadStatus::Loaded);
    DG_CHECK(loaded0.usable());
    DG_CHECK(!loaded0.used_defaults);
    DG_CHECK_EQ(loaded0.value.slot, 0);
    DG_CHECK_EQ(loaded0.value.profile.coins, 321);
    DG_CHECK_EQ(loaded0.value.challenge.max_started_internal_level, 5);
    if (created.ok()) DG_CHECK(loaded0.value == created.value());

    // save_slot requires an existing slot.
    dp::SaveSlot missing = dp::default_save_slot(3);
    missing.label = "missing";
    const ds::Result<void> save_missing = service.save_slot(missing);
    DG_CHECK(!save_missing.ok());
    DG_CHECK_EQ(save_missing.error().code, ds::ErrorCode::NotFound);
    DG_CHECK(!path_exists(paths.slot_path(3)));

    // save_slot updates, sanitizes and rotates the previous primary to .bak.
    dp::SaveSlot updated = loaded0.value;
    updated.label = "updated";
    updated.play_time_seconds = 2000000000;  // clamped to kMaxPlayTimeSeconds
    updated.profile.coins = 777;
    const ds::Result<void> save_ok = service.save_slot(updated);
    DG_CHECK(save_ok.ok());
    DG_CHECK_EQ(read_bytes(paths.slot_path(0) + ".bak"), slot0_bytes);
    DG_CHECK(read_bytes(paths.slot_path(0)) != slot0_bytes);
    const dp::SlotLoadResult loaded_updated = service.load_slot(0);
    DG_CHECK_EQ(loaded_updated.status, ds::LoadStatus::Loaded);
    DG_CHECK_EQ(loaded_updated.value.label, std::string("updated"));
    DG_CHECK_EQ(loaded_updated.value.play_time_seconds, dp::kMaxPlayTimeSeconds);
    DG_CHECK_EQ(loaded_updated.value.profile.coins, 777);
    DG_CHECK_EQ(loaded_updated.value.slot, 0);

    // update_slot is a locked read-modify-write; the slot index is forced back
    // to the file slot after the mutator runs.
    const ds::Result<void> update_ok = service.update_slot(0, [](dp::SaveSlot& s) {
        s.profile.coins += 1000;
        s.slot = 9;
        return true;
    });
    DG_CHECK(update_ok.ok());
    const dp::SlotLoadResult after_update = service.load_slot(0);
    DG_CHECK_EQ(after_update.status, ds::LoadStatus::Loaded);
    DG_CHECK_EQ(after_update.value.slot, 0);
    DG_CHECK_EQ(after_update.value.profile.coins, 1777);
    DG_CHECK_EQ(after_update.value.label, std::string("updated"));
    DG_CHECK_EQ(service.list_slots()[0].summary.coins, 1777);

    // update_slot on a missing slot -> NotFound; empty and rejecting mutators
    // -> ValidationFailed with the file untouched.
    bool called = false;
    const ds::Result<void> update_missing = service.update_slot(4, [&called](dp::SaveSlot&) {
        called = true;
        return true;
    });
    DG_CHECK(!update_missing.ok());
    DG_CHECK_EQ(update_missing.error().code, ds::ErrorCode::NotFound);
    DG_CHECK(!called);
    DG_CHECK(!path_exists(paths.slot_path(4)));

    const ds::Result<void> update_empty =
        service.update_slot(0, std::function<bool(dp::SaveSlot&)>());
    DG_CHECK(!update_empty.ok());
    DG_CHECK_EQ(update_empty.error().code, ds::ErrorCode::ValidationFailed);
    DG_CHECK(update_empty.error().message.find("slot update mutator is empty") !=
             std::string::npos);

    const std::string before_reject = read_bytes(paths.slot_path(0));
    const ds::Result<void> update_rejected = service.update_slot(0, [](dp::SaveSlot& s) {
        s.profile.coins = 1;
        return false;
    });
    DG_CHECK(!update_rejected.ok());
    DG_CHECK_EQ(update_rejected.error().code, ds::ErrorCode::ValidationFailed);
    DG_CHECK(update_rejected.error().message.find("slot update mutator rejected the change") !=
             std::string::npos);
    DG_CHECK_EQ(read_bytes(paths.slot_path(0)), before_reject);
    DG_CHECK(!path_exists(paths.slot_path(0) + ".lock"));
    DG_CHECK(!path_exists(paths.slot_path(0) + ".tmp"));
}

DG_TEST(service_save_slots_recovery_quarantine_and_delete) {
    TempDir tmp("slotrecover");
    const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
    const dp::PersistenceService service(paths);

    // Valid slot 0 with two saves: primary (coins 200) + backup (coins 100).
    dp::SaveSlot first = dp::default_save_slot(0);
    first.label = "backup-save";
    first.profile = sample_profile(100);
    DG_CHECK(service.create_slot(0, first).ok());
    dp::SaveSlot second = first;
    second.label = "primary-save";
    second.profile = sample_profile(200);
    DG_CHECK(service.save_slot(second).ok());
    DG_CHECK(path_exists(paths.slot_path(0) + ".bak"));

    // Corrupt primary + valid backup -> recovered, primary rewritten, .corrupt kept.
    DG_CHECK(write_bytes(paths.slot_path(0), std::string("garbage-slot-primary")));
    const dp::SlotLoadResult recovered = service.load_slot(0);
    DG_CHECK_EQ(recovered.status, ds::LoadStatus::RecoveredFromBackup);
    DG_CHECK_EQ(recovered.error, ds::ErrorCode::Ok);
    DG_CHECK(recovered.usable());
    DG_CHECK_EQ(recovered.value.profile.coins, 100);
    DG_CHECK_EQ(recovered.value.label, std::string("backup-save"));
    DG_CHECK_EQ(read_bytes(paths.slot_path(0) + ".corrupt"),
                std::string("garbage-slot-primary"));
    DG_CHECK(starts_with(read_bytes(paths.slot_path(0)), "DGRS"));
    const dp::SlotLoadResult reloaded = service.load_slot(0);
    DG_CHECK_EQ(reloaded.status, ds::LoadStatus::Loaded);
    DG_CHECK_EQ(reloaded.value.profile.coins, 100);

    // Both primary and backup corrupt -> defaults + both quarantined.
    DG_CHECK(write_bytes(paths.slot_path(0), std::string("dead-primary")));
    DG_CHECK(write_bytes(paths.slot_path(0) + ".bak", std::string("dead-backup")));
    const dp::SlotLoadResult dead = service.load_slot(0);
    DG_CHECK_EQ(dead.status, ds::LoadStatus::DefaultsAfterCorruption);
    DG_CHECK(dead.used_defaults);
    DG_CHECK(!dead.usable());
    DG_CHECK(dead.error != ds::ErrorCode::Ok);
    DG_CHECK(dead.value == dp::default_save_slot(0));
    DG_CHECK_EQ(read_bytes(paths.slot_path(0) + ".corrupt"), std::string("dead-primary"));
    DG_CHECK_EQ(read_bytes(paths.slot_path(0) + ".bak.corrupt"),
                std::string("dead-backup"));
    DG_CHECK(!path_exists(paths.slot_path(0)));
    DG_CHECK(!path_exists(paths.slot_path(0) + ".bak"));
    DG_CHECK(service.create_slot(0, first).ok());

    // A slot file copied over another slot index is rejected as corrupt.
    const std::string copied_bytes = make_slot_dgrs(0, 55);
    DG_CHECK(!copied_bytes.empty());
    DG_CHECK(write_bytes(paths.slot_path(2), copied_bytes));
    std::vector<dp::SlotInfo> listed = service.list_slots();
    DG_CHECK_EQ(listed[2].state, dp::SlotState::Corrupt);
    DG_CHECK(listed[2].detail.find("does not match expected slot 2") != std::string::npos);
    DG_CHECK_EQ(read_bytes(paths.slot_path(2)), copied_bytes);  // list_slots is read-only
    DG_CHECK(!path_exists(paths.slot_path(2) + ".corrupt"));
    const dp::SlotLoadResult mismatch = service.load_slot(2);
    DG_CHECK_EQ(mismatch.status, ds::LoadStatus::DefaultsAfterCorruption);
    DG_CHECK(!mismatch.usable());
    DG_CHECK(mismatch.value == dp::default_save_slot(2));
    DG_CHECK_EQ(mismatch.value.slot, 2);
    DG_CHECK_EQ(read_bytes(paths.slot_path(2) + ".corrupt"), copied_bytes);
    DG_CHECK(!path_exists(paths.slot_path(2)));

    // list_slots on corrupt bytes is also read-only (no quarantine written).
    const std::string garbage6 = "not-a-dgrs-slot";
    DG_CHECK(write_bytes(paths.slot_path(6), garbage6));
    listed = service.list_slots();
    DG_CHECK_EQ(listed[6].state, dp::SlotState::Corrupt);
    DG_CHECK(!listed[6].detail.empty());
    DG_CHECK_EQ(read_bytes(paths.slot_path(6)), garbage6);
    DG_CHECK(!path_exists(paths.slot_path(6) + ".corrupt"));

    // Newer-schema slot payload -> UnsupportedVersion in list; update/save refuse
    // and the mutator is never called.
    {
        ds::Json payload = ds::Json::object();
        payload.set("schemaVersion", 42);
        payload.set("slot", 7);
        const ds::Result<std::string> bytes = ds::encode_dgrs(payload, true);
        DG_CHECK(bytes.ok());
        if (bytes.ok()) DG_CHECK(write_bytes(paths.slot_path(7), bytes.value()));
    }
    const std::string newer_slot = read_bytes(paths.slot_path(7));
    DG_CHECK(!newer_slot.empty());
    listed = service.list_slots();
    DG_CHECK_EQ(listed[7].state, dp::SlotState::UnsupportedVersion);
    bool newer_mutator = false;
    const ds::Result<void> newer_update =
        service.update_slot(7, [&newer_mutator](dp::SaveSlot& s) {
            newer_mutator = true;
            s.profile.coins = 1;
            return true;
        });
    DG_CHECK(!newer_update.ok());
    DG_CHECK_EQ(newer_update.error().code, ds::ErrorCode::UnsupportedVersion);
    DG_CHECK(newer_update.error().message.find("cannot update slot 7:") != std::string::npos);
    DG_CHECK(!newer_mutator);
    DG_CHECK_EQ(read_bytes(paths.slot_path(7)), newer_slot);
    DG_CHECK(!path_exists(paths.slot_path(7) + ".bak"));
    DG_CHECK(!path_exists(paths.slot_path(7) + ".corrupt"));
    dp::SaveSlot newer_value = dp::default_save_slot(7);
    newer_value.label = "should-not-write";
    const ds::Result<void> newer_save = service.save_slot(newer_value);
    DG_CHECK(!newer_save.ok());
    DG_CHECK_EQ(newer_save.error().code, ds::ErrorCode::UnsupportedVersion);
    DG_CHECK_EQ(read_bytes(paths.slot_path(7)), newer_slot);

    // Backup-only state: list_slots shows Valid with the backup detail (read-only);
    // create_slot treats the backup as an existing slot; load recovers it.
    dp::SaveSlot eight = dp::default_save_slot(8);
    eight.label = "slot-eight";
    eight.profile = sample_profile(808);
    DG_CHECK(service.create_slot(8, eight).ok());
    DG_CHECK(service.save_slot(eight).ok());
    DG_CHECK(erase_file(paths.slot_path(8)));
    listed = service.list_slots();
    DG_CHECK_EQ(listed[8].state, dp::SlotState::Valid);
    DG_CHECK_EQ(listed[8].detail, std::string("primary missing; backup present"));
    DG_CHECK_EQ(listed[8].summary.label, std::string("slot-eight"));
    DG_CHECK_EQ(listed[8].summary.coins, 808);
    DG_CHECK(!path_exists(paths.slot_path(8)));
    const ds::Result<dp::SaveSlot> create_backup_only = service.create_slot(8);
    DG_CHECK(!create_backup_only.ok());
    DG_CHECK_EQ(create_backup_only.error().code, ds::ErrorCode::AlreadyExists);
    const dp::SlotLoadResult recovered8 = service.load_slot(8);
    DG_CHECK_EQ(recovered8.status, ds::LoadStatus::RecoveredFromBackup);
    DG_CHECK_EQ(recovered8.value.profile.coins, 808);
    DG_CHECK(path_exists(paths.slot_path(8)));

    // delete_slot removes primary/backup/quarantine/tmp artifacts.
    const std::string suffixes[] = {"", ".bak", ".corrupt", ".bak.corrupt", ".tmp"};
    for (const std::string& suffix : suffixes) {
        DG_CHECK(write_bytes(paths.slot_path(5) + suffix, std::string("x")));
    }
    DG_CHECK(service.delete_slot(5).ok());
    for (const std::string& suffix : suffixes) {
        DG_CHECK(!path_exists(paths.slot_path(5) + suffix));
    }
    DG_CHECK(!path_exists(paths.slot_path(5) + ".lock"));
    const ds::Result<void> delete_again = service.delete_slot(5);
    DG_CHECK(!delete_again.ok());
    DG_CHECK_EQ(delete_again.error().code, ds::ErrorCode::NotFound);
    const ds::Result<void> delete_empty = service.delete_slot(9);
    DG_CHECK(!delete_empty.ok());
    DG_CHECK_EQ(delete_empty.error().code, ds::ErrorCode::NotFound);
    // An unsupported-version slot file can still be deleted.
    DG_CHECK(service.delete_slot(7).ok());
    DG_CHECK(!path_exists(paths.slot_path(7)));
}

// ===========================================================================
// Legacy d09 settings migration
// ===========================================================================

DG_TEST(service_legacy_settings_migration_from_json) {
    TempDir tmp("legacyjson");
    const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
    const dp::PersistenceService service(paths);

    const std::string legacy_bytes = legacy_envelope_bytes("fr");
    DG_CHECK(!legacy_bytes.empty());
    DG_CHECK(write_bytes(paths.legacy_settings_path(), legacy_bytes));
    DG_CHECK(!path_exists(paths.settings_path()));

    const dp::SettingsLoadResult migrated = service.load_settings();
    DG_CHECK_EQ(migrated.status, ds::LoadStatus::Loaded);
    DG_CHECK(migrated.usable());
    DG_CHECK(!migrated.used_defaults);
    DG_CHECK(migrated.migrated_legacy);
    DG_CHECK_EQ(migrated.error, ds::ErrorCode::Ok);
    DG_CHECK(migrated.value == expected_legacy_settings("fr"));
    DG_CHECK_EQ(migrated.value.language, std::string("fr"));
    DG_CHECK_EQ(migrated.value.sound_volume_master, 35);
    DG_CHECK_EQ(migrated.value.sound_volume_bgm, 50);
    DG_CHECK_EQ(migrated.value.sound_volume_se, 90);
    DG_CHECK_EQ(migrated.value.sound_volume_voice, 100);
    DG_CHECK_EQ(migrated.value.resolution_size_x, 1280);
    DG_CHECK_EQ(migrated.value.resolution_size_y, 720);
    DG_CHECK_NEAR(migrated.value.look_sensitivity_mouse, 2.5, 1e-9);
    DG_CHECK_NEAR(migrated.value.look_sensitivity_gamepad, 1.5, 1e-9);
    DG_CHECK(migrated.value.invert_look_y_mouse);
    DG_CHECK_EQ(migrated.value.text_speed_type, std::string(ds::kTextSpeedMaximum));
    DG_CHECK(migrated.detail.find("migrated legacy d09 settings from ") != std::string::npos);
    DG_CHECK(migrated.detail.find("(v1 -> DGRS schema v2)") != std::string::npos);
    DG_CHECK(migrated.detail.find("source left untouched") != std::string::npos);
    DG_CHECK(migrated.detail.find(paths.legacy_settings_path()) != std::string::npos);

    // Source is byte-identical; primary is a DGRS file; .bak keeps the raw legacy bytes.
    DG_CHECK_EQ(read_bytes(paths.legacy_settings_path()), legacy_bytes);
    DG_CHECK_EQ(read_bytes(paths.settings_path() + ".bak"), legacy_bytes);
    const std::string primary_bytes = read_bytes(paths.settings_path());
    DG_CHECK(starts_with(primary_bytes, "DGRS"));
    const ds::Result<ds::DgrsFile> decoded = ds::decode_dgrs(primary_bytes);
    DG_CHECK(decoded.ok());
    if (decoded.ok()) {
        const ds::Json* version = decoded.value().payload.find("schemaVersion");
        DG_CHECK(version != nullptr && version->is_integer());
        if (version != nullptr) DG_CHECK_EQ(version->as_int(), 2);
    }
    DG_CHECK(!path_exists(paths.settings_path() + ".lock"));
    DG_CHECK(!path_exists(paths.settings_path() + ".tmp"));

    // Second load reads the DGRS file directly; no further migration.
    const dp::SettingsLoadResult again = service.load_settings();
    DG_CHECK_EQ(again.status, ds::LoadStatus::Loaded);
    DG_CHECK(!again.migrated_legacy);
    DG_CHECK(again.value == expected_legacy_settings("fr"));
    DG_CHECK_EQ(read_bytes(paths.legacy_settings_path()), legacy_bytes);
}

DG_TEST(service_legacy_settings_candidate_priority_and_failover) {
    TempDir tmp("legacycand");

    // External legacy root is used when the active root has no settings.json.
    {
        const dp::PersistencePaths paths = dp::persistence_paths_for_root(
            tmp.sub("ext-app"), tmp.sub("ext-legacy"));
        const dp::PersistenceService service(paths);
        const std::string external_bytes = legacy_envelope_bytes("de");
        DG_CHECK(write_bytes(paths.legacy_root_settings_path(), external_bytes));
        const dp::SettingsLoadResult result = service.load_settings();
        DG_CHECK_EQ(result.status, ds::LoadStatus::Loaded);
        DG_CHECK(result.usable());
        DG_CHECK(result.migrated_legacy);
        DG_CHECK(result.value == expected_legacy_settings("de"));
        DG_CHECK(result.detail.find(paths.legacy_root_settings_path()) != std::string::npos);
        DG_CHECK_EQ(read_bytes(paths.legacy_root_settings_path()), external_bytes);
        DG_CHECK_EQ(read_bytes(paths.settings_path() + ".bak"), external_bytes);
        DG_CHECK(starts_with(read_bytes(paths.settings_path()), "DGRS"));
        DG_CHECK(!path_exists(paths.legacy_settings_path()));
    }

    // Active-root candidate wins over the external legacy root; external untouched.
    {
        const dp::PersistencePaths paths = dp::persistence_paths_for_root(
            tmp.sub("prio-app"), tmp.sub("prio-legacy"));
        const dp::PersistenceService service(paths);
        const std::string root_bytes = legacy_envelope_bytes("fr");
        const std::string external_bytes = legacy_envelope_bytes("de");
        DG_CHECK(write_bytes(paths.legacy_settings_path(), root_bytes));
        DG_CHECK(write_bytes(paths.legacy_root_settings_path(), external_bytes));
        const dp::SettingsLoadResult result = service.load_settings();
        DG_CHECK_EQ(result.status, ds::LoadStatus::Loaded);
        DG_CHECK(result.migrated_legacy);
        DG_CHECK(result.value.language == std::string("fr"));
        DG_CHECK(result.detail.find(paths.legacy_settings_path()) != std::string::npos);
        DG_CHECK_EQ(read_bytes(paths.settings_path() + ".bak"), root_bytes);
        DG_CHECK_EQ(read_bytes(paths.legacy_root_settings_path()), external_bytes);
        DG_CHECK_EQ(read_bytes(paths.legacy_settings_path()), root_bytes);
    }

    // Invalid active-root candidate (garbage) is left untouched; a valid external
    // candidate is migrated instead.
    {
        const dp::PersistencePaths paths = dp::persistence_paths_for_root(
            tmp.sub("failover-app"), tmp.sub("failover-legacy"));
        const dp::PersistenceService service(paths);
        const std::string garbage = "definitely-not-an-envelope";
        const std::string external_bytes = legacy_envelope_bytes("ja");
        DG_CHECK(write_bytes(paths.legacy_settings_path(), garbage));
        DG_CHECK(write_bytes(paths.legacy_root_settings_path(), external_bytes));
        const dp::SettingsLoadResult result = service.load_settings();
        DG_CHECK_EQ(result.status, ds::LoadStatus::Loaded);
        DG_CHECK(result.migrated_legacy);
        DG_CHECK(result.value.language == std::string("ja"));
        DG_CHECK(result.detail.find(paths.legacy_root_settings_path()) != std::string::npos);
        DG_CHECK_EQ(read_bytes(paths.legacy_settings_path()), garbage);
        DG_CHECK_EQ(read_bytes(paths.legacy_root_settings_path()), external_bytes);
        DG_CHECK_EQ(read_bytes(paths.settings_path() + ".bak"), external_bytes);
    }

    // Wrong envelope kind at the only candidate: kind mismatch, untouched, no primary.
    {
        const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("kind-app"));
        const dp::PersistenceService service(paths);
        const std::string wrong_kind = legacy_envelope_bytes("fr", 1, "profile");
        DG_CHECK(write_bytes(paths.legacy_settings_path(), wrong_kind));
        const dp::SettingsLoadResult result = service.load_settings();
        DG_CHECK_EQ(result.status, ds::LoadStatus::DefaultsAfterCorruption);
        DG_CHECK_EQ(result.error, ds::ErrorCode::KindMismatch);
        DG_CHECK(result.used_defaults);
        DG_CHECK(!result.usable());
        DG_CHECK(!result.migrated_legacy);
        DG_CHECK(result.value.language == std::string("en"));
        DG_CHECK(result.detail.find("expected 'settings'") != std::string::npos);
        DG_CHECK_EQ(read_bytes(paths.legacy_settings_path()), wrong_kind);
        DG_CHECK(!path_exists(paths.settings_path()));
        DG_CHECK(!path_exists(paths.settings_path() + ".bak"));
        DG_CHECK(!path_exists(paths.settings_path() + ".corrupt"));
        DG_CHECK(!path_exists(paths.settings_path() + ".lock"));
    }

    // Newer legacy envelope version at a candidate: untouched, unsupported.
    {
        const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("v3-app"));
        const dp::PersistenceService service(paths);
        const std::string v3 = legacy_envelope_bytes("fr", 3);
        DG_CHECK(write_bytes(paths.legacy_settings_path(), v3));
        const dp::SettingsLoadResult result = service.load_settings();
        DG_CHECK_EQ(result.status, ds::LoadStatus::UnsupportedNewerVersion);
        DG_CHECK_EQ(result.error, ds::ErrorCode::UnsupportedVersion);
        DG_CHECK(!result.usable());
        DG_CHECK(!result.migrated_legacy);
        DG_CHECK(result.detail.find("newer than supported") != std::string::npos);
        DG_CHECK_EQ(read_bytes(paths.legacy_settings_path()), v3);
        DG_CHECK(!path_exists(paths.settings_path()));
        DG_CHECK(!path_exists(paths.settings_path() + ".lock"));
    }

    // All present candidates invalid: first failure (active root) is reported and
    // both sources stay untouched.
    {
        const dp::PersistencePaths paths = dp::persistence_paths_for_root(
            tmp.sub("allbad-app"), tmp.sub("allbad-legacy"));
        const dp::PersistenceService service(paths);
        const std::string root_garbage = "bad-root";
        const std::string ext_garbage = "bad-ext";
        DG_CHECK(write_bytes(paths.legacy_settings_path(), root_garbage));
        DG_CHECK(write_bytes(paths.legacy_root_settings_path(), ext_garbage));
        const dp::SettingsLoadResult result = service.load_settings();
        DG_CHECK_EQ(result.status, ds::LoadStatus::DefaultsAfterCorruption);
        DG_CHECK(result.error != ds::ErrorCode::Ok);
        DG_CHECK(!result.migrated_legacy);
        DG_CHECK(result.detail.find(paths.legacy_settings_path()) != std::string::npos);
        DG_CHECK(result.detail.find("is invalid") != std::string::npos);
        DG_CHECK_EQ(read_bytes(paths.legacy_settings_path()), root_garbage);
        DG_CHECK_EQ(read_bytes(paths.legacy_root_settings_path()), ext_garbage);
        DG_CHECK(!path_exists(paths.settings_path()));
    }
}

DG_TEST(service_legacy_envelope_at_primary_settings_path) {
    TempDir tmp("legacyprimary");

    // Legacy v1 envelope stored directly at config/settings.sav is upgraded by
    // GameUserSettingsStore and reported as migrated_legacy.
    {
        const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("v1-app"));
        const dp::PersistenceService service(paths);
        const std::string legacy_bytes = legacy_envelope_bytes("fr");
        DG_CHECK(write_bytes(paths.settings_path(), legacy_bytes));
        const dp::SettingsLoadResult loaded = service.load_settings();
        DG_CHECK_EQ(loaded.status, ds::LoadStatus::Loaded);
        DG_CHECK(loaded.usable());
        DG_CHECK(loaded.migrated_legacy);
        DG_CHECK(loaded.value == expected_legacy_settings("fr"));
        DG_CHECK(loaded.detail.find(
                     "migrated legacy d09 settings envelope v1 to DGRS schema v2") !=
                 std::string::npos);
        DG_CHECK(loaded.detail.find("rotated to .bak") != std::string::npos);
        DG_CHECK_EQ(read_bytes(paths.settings_path() + ".bak"), legacy_bytes);
        const std::string primary = read_bytes(paths.settings_path());
        DG_CHECK(starts_with(primary, "DGRS"));
        const dp::SettingsLoadResult again = service.load_settings();
        DG_CHECK_EQ(again.status, ds::LoadStatus::Loaded);
        DG_CHECK(!again.migrated_legacy);
        DG_CHECK(again.value == expected_legacy_settings("fr"));
    }

    // Legacy v3 envelope at the primary path is newer and must not be touched.
    {
        const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("v3-app"));
        const dp::PersistenceService service(paths);
        const std::string v3 = legacy_envelope_bytes("fr", 3);
        DG_CHECK(write_bytes(paths.settings_path(), v3));
        const dp::SettingsLoadResult loaded = service.load_settings();
        DG_CHECK_EQ(loaded.status, ds::LoadStatus::UnsupportedNewerVersion);
        DG_CHECK_EQ(loaded.error, ds::ErrorCode::UnsupportedVersion);
        DG_CHECK(!loaded.usable());
        DG_CHECK(!loaded.migrated_legacy);
        DG_CHECK(loaded.detail.find("newer than supported version 2") != std::string::npos);
        DG_CHECK_EQ(read_bytes(paths.settings_path()), v3);
        DG_CHECK(!path_exists(paths.settings_path() + ".bak"));
        DG_CHECK(!path_exists(paths.settings_path() + ".corrupt"));

        const ds::Result<void> save = service.save_settings(ds::default_game_user_settings());
        DG_CHECK(!save.ok());
        DG_CHECK_EQ(save.error().code, ds::ErrorCode::UnsupportedVersion);
        DG_CHECK(save.error().message.find("refusing to overwrite newer legacy settings envelope") !=
                 std::string::npos);
        DG_CHECK_EQ(read_bytes(paths.settings_path()), v3);

        const dp::LanguageSyncOutcome sync = service.sync_language(true);
        DG_CHECK(!sync.ok);
        DG_CHECK_EQ(sync.error, ds::ErrorCode::UnsupportedVersion);
        DG_CHECK(sync.detail.find("settings load failed:") != std::string::npos);
        DG_CHECK_EQ(read_bytes(paths.settings_path()), v3);

        const dp::BootstrapResult boot = service.bootstrap();
        DG_CHECK(!boot.ok);
        DG_CHECK_EQ(boot.error, ds::ErrorCode::UnsupportedVersion);
        DG_CHECK(boot.detail.find("settings load failed:") != std::string::npos);
        DG_CHECK_EQ(read_bytes(paths.settings_path()), v3);
        DG_CHECK(!path_exists(paths.settings_path() + ".bak"));
        DG_CHECK(!path_exists(paths.system_path()));
    }

    // Garbage at the primary path is quarantined and reported as corruption.
    {
        const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("bad-app"));
        const dp::PersistenceService service(paths);
        const std::string garbage = "totally-corrupt-settings";
        DG_CHECK(write_bytes(paths.settings_path(), garbage));
        const dp::SettingsLoadResult loaded = service.load_settings();
        DG_CHECK_EQ(loaded.status, ds::LoadStatus::DefaultsAfterCorruption);
        DG_CHECK(loaded.error != ds::ErrorCode::Ok);
        DG_CHECK(!loaded.usable());
        DG_CHECK(!loaded.migrated_legacy);
        DG_CHECK(loaded.value == ds::default_game_user_settings());
        DG_CHECK_EQ(read_bytes(paths.settings_path() + ".corrupt"), garbage);
        DG_CHECK(!path_exists(paths.settings_path()));
        DG_CHECK(!path_exists(paths.settings_path() + ".bak"));
    }
}

// ===========================================================================
// Boot state + language ownership through the service
// ===========================================================================

DG_TEST(service_boot_state_and_language_changes) {
    const dp::LanguageDefaults defaults = dp::default_language_defaults();

    // Fresh root: logo completion persists bootFlowPlayed without a language or
    // a settings file; confirming a culture mirrors it into settings.
    {
        TempDir tmp("bootstate");
        const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
        const dp::PersistenceService service(paths);

        const dp::BootStateSaveResult first = service.save_boot_state({true, false, ""});
        DG_CHECK(first.ok);
        DG_CHECK_EQ(first.error, ds::ErrorCode::Ok);
        DG_CHECK_EQ(first.detail, std::string("system save written"));
        DG_CHECK(!first.settings_mirror_updated);
        DG_CHECK(first.system.boot_flow_played);
        DG_CHECK(first.system.language.empty());
        DG_CHECK(first.system.no_language_select);
        DG_CHECK(first.system.last_window_title.empty());
        DG_CHECK(path_exists(paths.system_path()));
        DG_CHECK(!path_exists(paths.settings_path()));

        const dp::SystemLoadResult disk1 = service.load_system();
        DG_CHECK_EQ(disk1.status, ds::LoadStatus::Loaded);
        DG_CHECK(disk1.usable());
        DG_CHECK(disk1.value.boot_flow_played);
        DG_CHECK(disk1.value.language.empty());
        DG_CHECK(disk1.value.no_language_select);

        // Update the window title; later boot-state saves preserve it.
        DG_CHECK(service.update_system([](ds::SystemSave& s) {
            s.last_window_title = "Custom Title";
            return true;
        }).ok());
        const std::string system_with_title = read_bytes(paths.system_path());

        // Confirming a culture (case-insensitive input) canonicalizes it and
        // mirrors into a missing settings file.
        const dp::BootStateSaveResult second = service.save_boot_state({true, true, "JA"});
        DG_CHECK(second.ok);
        DG_CHECK(second.settings_mirror_updated);
        DG_CHECK_EQ(second.detail, std::string("system save written"));
        DG_CHECK_EQ(second.system.language, std::string("ja"));
        DG_CHECK(!second.system.no_language_select);
        DG_CHECK(second.system.boot_flow_played);
        DG_CHECK_EQ(second.system.last_window_title, std::string("Custom Title"));
        DG_CHECK(read_bytes(paths.system_path()) != system_with_title);
        DG_CHECK(path_exists(paths.settings_path()));
        const dp::SettingsLoadResult settings2 = service.load_settings();
        DG_CHECK_EQ(settings2.status, ds::LoadStatus::Loaded);
        DG_CHECK_EQ(settings2.value.language, std::string("ja"));
        const std::string settings_bytes = read_bytes(paths.settings_path());

        // Repeating the same language does not rewrite the mirror.
        const dp::BootStateSaveResult repeat = service.save_boot_state({true, true, "ja"});
        DG_CHECK(repeat.ok);
        DG_CHECK(!repeat.settings_mirror_updated);
        DG_CHECK_EQ(repeat.detail, std::string("system save written"));
        DG_CHECK_EQ(read_bytes(paths.settings_path()), settings_bytes);

        // Unsupported saved language is rejected before touching either file.
        const std::string system_bytes = read_bytes(paths.system_path());
        const dp::BootStateSaveResult bad = service.save_boot_state({true, true, "zz"});
        DG_CHECK(!bad.ok);
        DG_CHECK_EQ(bad.error, ds::ErrorCode::ValidationFailed);
        DG_CHECK(bad.detail.find("unsupported language code 'zz'") != std::string::npos);
        DG_CHECK(!bad.settings_mirror_updated);
        DG_CHECK_EQ(read_bytes(paths.system_path()), system_bytes);
        DG_CHECK_EQ(read_bytes(paths.settings_path()), settings_bytes);

        // has_saved_language=false ignores language_code and clears the saved
        // language; the settings mirror is left alone.
        const dp::BootStateSaveResult cleared = service.save_boot_state({true, false, "zz"});
        DG_CHECK(cleared.ok);
        DG_CHECK(!cleared.settings_mirror_updated);
        DG_CHECK_EQ(cleared.detail, std::string("system save written"));
        DG_CHECK(cleared.system.language.empty());
        DG_CHECK(cleared.system.no_language_select);
        DG_CHECK(cleared.system.boot_flow_played);
        DG_CHECK_EQ(cleared.system.last_window_title, std::string("Custom Title"));
        const dp::SystemLoadResult disk_cleared = service.load_system();
        DG_CHECK_EQ(disk_cleared.status, ds::LoadStatus::Loaded);
        DG_CHECK(disk_cleared.value.language.empty());
        DG_CHECK(disk_cleared.value.no_language_select);
        DG_CHECK_EQ(read_bytes(paths.settings_path()), settings_bytes);
        DG_CHECK(!path_exists(paths.system_path() + ".lock"));
        DG_CHECK(!path_exists(paths.settings_path() + ".lock"));
    }

    // Corrupt settings mirror is quarantined and skipped without failing the
    // system save.
    {
        TempDir tmp("bootmirror");
        const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
        const dp::PersistenceService service(paths);
        const std::string garbage = "broken-settings-bytes";
        DG_CHECK(write_bytes(paths.settings_path(), garbage));
        const dp::BootStateSaveResult result = service.save_boot_state({false, true, "fr"});
        DG_CHECK(result.ok);
        DG_CHECK_EQ(result.error, ds::ErrorCode::Ok);
        DG_CHECK(!result.settings_mirror_updated);
        DG_CHECK(result.detail.find("settings mirror skipped: ") != std::string::npos);
        DG_CHECK(result.detail.find("system save written") == 0);
        DG_CHECK_EQ(result.system.language, std::string("fr"));
        DG_CHECK(!result.system.no_language_select);
        DG_CHECK(!result.system.boot_flow_played);
        DG_CHECK_EQ(read_bytes(paths.settings_path() + ".corrupt"), garbage);
        DG_CHECK(!path_exists(paths.settings_path()));
        const dp::SystemLoadResult disk = service.load_system();
        DG_CHECK_EQ(disk.status, ds::LoadStatus::Loaded);
        DG_CHECK_EQ(disk.value.language, std::string("fr"));
        DG_CHECK(!disk.value.no_language_select);
        DG_CHECK(!disk.value.boot_flow_played);
    }

    // Invalid language defaults are rejected by every language-aware entry point.
    {
        TempDir tmp("baddefaults");
        const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
        dp::PersistenceOptions options;
        options.languages = defaults;
        options.languages.default_culture = "xx";
        const dp::PersistenceService service(paths, options);

        const ds::Result<void> set = service.set_language("en");
        DG_CHECK(!set.ok());
        DG_CHECK_EQ(set.error().code, ds::ErrorCode::ValidationFailed);
        DG_CHECK(set.error().message.find("invalid language defaults: ") != std::string::npos);

        const dp::BootStateSaveResult boot_state = service.save_boot_state({true, true, "en"});
        DG_CHECK(!boot_state.ok);
        DG_CHECK_EQ(boot_state.error, ds::ErrorCode::ValidationFailed);
        DG_CHECK(boot_state.detail.find("invalid language defaults: ") != std::string::npos);

        const dp::LanguageSyncOutcome sync = service.sync_language(true);
        DG_CHECK(!sync.ok);
        DG_CHECK_EQ(sync.error, ds::ErrorCode::ValidationFailed);
        DG_CHECK(sync.detail.find("invalid language defaults: ") != std::string::npos);

        const dp::BootstrapResult boot = service.bootstrap();
        DG_CHECK(!boot.ok);
        DG_CHECK_EQ(boot.error, ds::ErrorCode::ValidationFailed);
        DG_CHECK(boot.detail.find("invalid language defaults: ") != std::string::npos);
        DG_CHECK(!path_exists(tmp.sub("app")));

        // Missing settings fall back to the built-in "en" when the configured
        // default is not part of the table.
        const dp::SettingsLoadResult loaded = service.load_settings();
        DG_CHECK_EQ(loaded.status, ds::LoadStatus::DefaultsFileMissing);
        DG_CHECK_EQ(loaded.value.language, std::string("en"));
    }

    // Fallback default culture applies to missing settings; set_language writes
    // both files and rejects unsupported cultures without writing.
    {
        TempDir tmp("fallback");
        const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
        dp::PersistenceOptions fr_options;
        fr_options.languages = dp::default_language_defaults_with_fallback("fr");
        const dp::PersistenceService fr_service(paths, fr_options);
        const dp::SettingsLoadResult missing = fr_service.load_settings();
        DG_CHECK_EQ(missing.status, ds::LoadStatus::DefaultsFileMissing);
        DG_CHECK_EQ(missing.value.language, std::string("fr"));

        const dp::PersistenceService service(paths);
        DG_CHECK(service.set_language("pt-br").ok());
        const dp::SystemLoadResult sys = service.load_system();
        DG_CHECK_EQ(sys.status, ds::LoadStatus::Loaded);
        DG_CHECK_EQ(sys.value.language, std::string("pt-BR"));
        DG_CHECK(!sys.value.no_language_select);
        const dp::SettingsLoadResult set = service.load_settings();
        DG_CHECK_EQ(set.status, ds::LoadStatus::Loaded);
        DG_CHECK_EQ(set.value.language, std::string("pt-BR"));

        const std::string sys_bytes = read_bytes(paths.system_path());
        const std::string set_bytes = read_bytes(paths.settings_path());
        const ds::Result<void> bad = service.set_language("zz");
        DG_CHECK(!bad.ok());
        DG_CHECK_EQ(bad.error().code, ds::ErrorCode::ValidationFailed);
        DG_CHECK(bad.error().message.find("unsupported language culture 'zz'") !=
                 std::string::npos);
        DG_CHECK_EQ(read_bytes(paths.system_path()), sys_bytes);
        DG_CHECK_EQ(read_bytes(paths.settings_path()), set_bytes);

        DG_CHECK(service.set_language("JA").ok());
        const dp::SystemLoadResult sys_ja = service.load_system();
        DG_CHECK(sys_ja.value.language == std::string("ja"));
        DG_CHECK(!sys_ja.value.no_language_select);
        const dp::SettingsLoadResult set_ja = service.load_settings();
        DG_CHECK(set_ja.value.language == std::string("ja"));
        DG_CHECK(!path_exists(paths.system_path() + ".lock"));
        DG_CHECK(!path_exists(paths.settings_path() + ".lock"));
    }
}

DG_TEST(service_sync_language_behavior) {
    // Empty root: consistent, nothing created, no locking side effects.
    {
        TempDir tmp("syncempty");
        const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
        const dp::PersistenceService service(paths);
        const dp::LanguageSyncOutcome outcome = service.sync_language(true);
        DG_CHECK(outcome.ok);
        DG_CHECK_EQ(outcome.error, ds::ErrorCode::Ok);
        DG_CHECK_EQ(outcome.detail, std::string("language state already consistent"));
        DG_CHECK(!outcome.report.has_saved_language);
        DG_CHECK(!outcome.report.system_changed);
        DG_CHECK(!outcome.report.settings_changed);
        DG_CHECK_EQ(outcome.report.active_language, std::string("en"));
        DG_CHECK(!outcome.system_saved);
        DG_CHECK(!outcome.settings_saved);
        DG_CHECK(!path_exists(tmp.sub("app")));
    }

    // Settings mirror alone never seeds SystemSave or creates system.sav.
    {
        TempDir tmp("syncsettings");
        const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
        const dp::PersistenceService service(paths);
        ds::GameUserSettings settings = ds::default_game_user_settings();
        settings.language = "fr";
        DG_CHECK(service.save_settings(settings).ok());
        const std::string settings_bytes = read_bytes(paths.settings_path());

        const dp::LanguageSyncOutcome dry = service.sync_language(false);
        DG_CHECK(dry.ok);
        DG_CHECK(!dry.report.has_saved_language);
        DG_CHECK(!dry.report.system_changed);
        DG_CHECK(!dry.report.settings_changed);
        DG_CHECK_EQ(dry.report.active_language, std::string("fr"));
        DG_CHECK_EQ(dry.detail, std::string("language state already consistent"));
        DG_CHECK(!dry.system_saved);
        DG_CHECK(!dry.settings_saved);

        const dp::LanguageSyncOutcome persisted = service.sync_language(true);
        DG_CHECK(persisted.ok);
        DG_CHECK_EQ(persisted.detail, std::string("language state already consistent"));
        DG_CHECK(!persisted.system_saved);
        DG_CHECK(!persisted.settings_saved);
        DG_CHECK(!path_exists(paths.system_path()));
        DG_CHECK_EQ(read_bytes(paths.settings_path()), settings_bytes);
        const dp::SystemLoadResult sys = service.load_system();
        DG_CHECK_EQ(sys.status, ds::LoadStatus::DefaultsFileMissing);
    }

    // Saved system language wins over the settings mirror.
    {
        TempDir tmp("syncmirror");
        const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
        const dp::PersistenceService service(paths);
        DG_CHECK(service.save_system(sample_system()).ok());  // ja, played, noLanguageSelect=false
        ds::GameUserSettings settings = ds::default_game_user_settings();
        settings.language = "fr";
        DG_CHECK(service.save_settings(settings).ok());
        const std::string system_bytes = read_bytes(paths.system_path());

        const dp::LanguageSyncOutcome dry = service.sync_language(false);
        DG_CHECK(dry.ok);
        DG_CHECK(dry.report.has_saved_language);
        DG_CHECK_EQ(dry.report.active_language, std::string("ja"));
        DG_CHECK(!dry.report.system_changed);
        DG_CHECK(dry.report.settings_changed);
        DG_CHECK_EQ(dry.detail, std::string("dry run (persist=false): changes not written"));
        DG_CHECK(!dry.system_saved);
        DG_CHECK(!dry.settings_saved);
        DG_CHECK_EQ(read_bytes(paths.system_path()), system_bytes);
        DG_CHECK_EQ(service.load_settings().value.language, std::string("fr"));

        const dp::LanguageSyncOutcome persisted = service.sync_language(true);
        DG_CHECK(persisted.ok);
        DG_CHECK(persisted.report.settings_changed);
        DG_CHECK(!persisted.report.system_changed);
        DG_CHECK_EQ(persisted.detail, std::string("settings mirror written"));
        DG_CHECK(!persisted.system_saved);
        DG_CHECK(persisted.settings_saved);
        DG_CHECK_EQ(read_bytes(paths.system_path()), system_bytes);
        DG_CHECK_EQ(service.load_settings().value.language, std::string("ja"));

        const dp::LanguageSyncOutcome again = service.sync_language(true);
        DG_CHECK(again.ok);
        DG_CHECK(!again.report.system_changed);
        DG_CHECK(!again.report.settings_changed);
        DG_CHECK(!again.system_saved);
        DG_CHECK(!again.settings_saved);
        DG_CHECK_EQ(again.detail, std::string("language state already consistent"));
    }

    // Subset language table: a saved culture outside the subset is invalid in
    // both files and gets cleared/reset; both files are rewritten.
    {
        TempDir tmp("syncsubset");
        const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
        const dp::PersistenceService full(paths);
        ds::SystemSave sys;
        sys.language = "de";
        sys.no_language_select = false;
        sys.boot_flow_played = true;
        sys.last_window_title = "Subset Title";
        DG_CHECK(full.save_system(sys).ok());
        ds::GameUserSettings settings = ds::default_game_user_settings();
        settings.language = "de";
        DG_CHECK(full.save_settings(settings).ok());
        DG_CHECK(full.load_settings().value.language == std::string("de"));

        dp::PersistenceOptions subset_options;
        subset_options.languages.supported = {"fr", "en"};
        subset_options.languages.default_culture = "fr";
        const dp::PersistenceService subset(paths, subset_options);
        const dp::LanguageSyncOutcome outcome = subset.sync_language(true);
        DG_CHECK(outcome.ok);
        DG_CHECK(outcome.report.system_changed);
        DG_CHECK(outcome.report.system_language_invalid);
        DG_CHECK(outcome.report.settings_changed);
        DG_CHECK(outcome.report.settings_language_invalid);
        DG_CHECK(!outcome.report.has_saved_language);
        DG_CHECK_EQ(outcome.report.active_language, std::string("fr"));
        DG_CHECK(outcome.system_saved);
        DG_CHECK(outcome.settings_saved);
        DG_CHECK_EQ(outcome.detail, std::string("settings mirror written"));

        const dp::SystemLoadResult disk_sys = full.load_system();
        DG_CHECK_EQ(disk_sys.status, ds::LoadStatus::Loaded);
        DG_CHECK(disk_sys.value.language.empty());
        DG_CHECK(disk_sys.value.no_language_select);
        DG_CHECK(disk_sys.value.boot_flow_played);
        DG_CHECK_EQ(disk_sys.value.last_window_title, std::string("Subset Title"));
        const dp::SettingsLoadResult disk_settings = full.load_settings();
        DG_CHECK_EQ(disk_settings.value.language, std::string("fr"));

        const dp::LanguageSyncOutcome again = subset.sync_language(true);
        DG_CHECK(again.ok);
        DG_CHECK(!again.report.system_changed);
        DG_CHECK(!again.report.settings_changed);
        DG_CHECK_EQ(again.detail, std::string("language state already consistent"));
    }

    // Blocked loads: newer-schema system or settings files fail sync without writes.
    {
        TempDir tmp("syncnewer");
        const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
        const dp::PersistenceService service(paths);
        DG_CHECK(write_bytes(paths.system_path(), make_newer_system_payload(77)));
        const std::string newer_system = read_bytes(paths.system_path());
        const dp::LanguageSyncOutcome sys_blocked = service.sync_language(true);
        DG_CHECK(!sys_blocked.ok);
        DG_CHECK_EQ(sys_blocked.error, ds::ErrorCode::UnsupportedVersion);
        DG_CHECK(sys_blocked.detail.find("system load failed:") != std::string::npos);
        DG_CHECK_EQ(read_bytes(paths.system_path()), newer_system);
        DG_CHECK(!path_exists(paths.settings_path()));
    }
    {
        TempDir tmp("syncnewersettings");
        const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
        const dp::PersistenceService service(paths);
        ds::Json payload = ds::Json::object();
        payload.set("schemaVersion", 99);
        const ds::Result<std::string> bytes = ds::encode_dgrs(payload, true);
        DG_CHECK(bytes.ok());
        if (bytes.ok()) DG_CHECK(write_bytes(paths.settings_path(), bytes.value()));
        const std::string newer_settings = read_bytes(paths.settings_path());
        const dp::LanguageSyncOutcome blocked = service.sync_language(true);
        DG_CHECK(!blocked.ok);
        DG_CHECK_EQ(blocked.error, ds::ErrorCode::UnsupportedVersion);
        DG_CHECK(blocked.detail.find("settings load failed:") != std::string::npos);
        DG_CHECK_EQ(read_bytes(paths.settings_path()), newer_settings);
        DG_CHECK(!path_exists(paths.system_path()));
        DG_CHECK(!path_exists(paths.settings_path() + ".bak"));
        DG_CHECK(!path_exists(paths.settings_path() + ".corrupt"));
    }

    // bootstrap(): a saved system language is mirrored into a newly created settings.sav.
    {
        TempDir tmp("bootstrapmirror");
        const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
        const dp::PersistenceService service(paths);
        DG_CHECK(service.save_system(sample_system()).ok());
        const std::string system_bytes = read_bytes(paths.system_path());

        const dp::BootstrapResult boot = service.bootstrap();
        DG_CHECK(boot.ok);
        DG_CHECK_EQ(boot.detail, std::string("bootstrap complete"));
        DG_CHECK(boot.settings_created);
        DG_CHECK_EQ(boot.settings.status, ds::LoadStatus::Loaded);
        DG_CHECK(boot.settings.usable());
        DG_CHECK_EQ(boot.settings.value.language, std::string("ja"));
        DG_CHECK(boot.language.ok);
        DG_CHECK(boot.language.report.has_saved_language);
        DG_CHECK_EQ(boot.language.report.active_language, std::string("ja"));
        DG_CHECK(boot.language.report.settings_changed);
        DG_CHECK(!boot.language.report.system_changed);
        DG_CHECK(!boot.language.system_saved);
        DG_CHECK(boot.language.settings_saved);
        DG_CHECK_EQ(boot.language.detail, std::string("settings mirror written"));
        DG_CHECK_EQ(read_bytes(paths.system_path()), system_bytes);
        DG_CHECK_EQ(service.load_settings().status, ds::LoadStatus::Loaded);
        DG_CHECK(service.load_settings().value.language == std::string("ja"));

        const dp::BootstrapResult second = service.bootstrap();
        DG_CHECK(second.ok);
        DG_CHECK(!second.settings_created);
        DG_CHECK(!second.language.report.system_changed);
        DG_CHECK(!second.language.report.settings_changed);
        DG_CHECK(!second.language.system_saved);
        DG_CHECK(!second.language.settings_saved);
        DG_CHECK_EQ(second.detail, std::string("bootstrap complete"));
    }

    // bootstrap() refuses corrupt settings, leaving them quarantined; a retry
    // sees no settings file and creates defaults.
    {
        TempDir tmp("bootstrapcorrupt");
        const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
        const dp::PersistenceService service(paths);
        const std::string garbage = "corrupt-bootstrap-settings";
        DG_CHECK(write_bytes(paths.settings_path(), garbage));
        const dp::BootstrapResult boot = service.bootstrap();
        DG_CHECK(!boot.ok);
        DG_CHECK(boot.error != ds::ErrorCode::Ok);
        DG_CHECK(boot.detail.find("settings load failed:") != std::string::npos);
        DG_CHECK_EQ(boot.settings.status, ds::LoadStatus::DefaultsAfterCorruption);
        DG_CHECK(!boot.settings_created);
        DG_CHECK_EQ(read_bytes(paths.settings_path() + ".corrupt"), garbage);
        DG_CHECK(!path_exists(paths.settings_path()));
        DG_CHECK(!path_exists(paths.system_path()));

        const dp::BootstrapResult retry = service.bootstrap();
        DG_CHECK(retry.ok);
        DG_CHECK(retry.settings_created);
        DG_CHECK_EQ(retry.settings.status, ds::LoadStatus::Loaded);
        DG_CHECK_EQ(retry.detail, std::string("bootstrap complete"));
        DG_CHECK(path_exists(paths.settings_path()));
        DG_CHECK_EQ(read_bytes(paths.settings_path() + ".corrupt"), garbage);
        DG_CHECK(!path_exists(paths.system_path()));
    }
}

// ===========================================================================
// Locking and concurrency
// ===========================================================================

DG_TEST(service_write_locks_and_stale_reclaim) {
    TempDir tmp("locks");
    const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
    dp::PersistenceOptions options;
    options.lock_retries = 2;
    options.lock_retry_delay_ms = 1;
    const dp::PersistenceService service(paths, options);
    const std::string profile_lock = dp::persistence_lock_path(paths.profile_path());
    DG_CHECK_EQ(profile_lock, paths.profile_path() + ".lock");

    // Held lock: save fails with Busy after the bounded retries; lock untouched.
    DG_CHECK(write_bytes(profile_lock, std::string("held-by-other")));
    const ds::Result<void> blocked_save = service.save_profile(sample_profile(1));
    DG_CHECK(!blocked_save.ok());
    DG_CHECK_EQ(blocked_save.error().code, ds::ErrorCode::Busy);
    DG_CHECK(blocked_save.error().message.find("timed out after 2 retries waiting for") !=
             std::string::npos);
    DG_CHECK(blocked_save.error().message.find("write lock is held:") != std::string::npos);
    DG_CHECK(blocked_save.error().message.find(profile_lock) != std::string::npos);
    DG_CHECK_EQ(read_bytes(profile_lock), std::string("held-by-other"));
    DG_CHECK(!path_exists(paths.profile_path()));

    // Existing store + held lock: loads report IoFailure/Busy with defaults.
    DG_CHECK(erase_file(profile_lock));
    DG_CHECK(service.save_profile(sample_profile(5)).ok());
    DG_CHECK(!path_exists(profile_lock));
    DG_CHECK(!path_exists(paths.profile_path() + ".tmp"));
    const std::string saved_profile = read_bytes(paths.profile_path());
    DG_CHECK(write_bytes(profile_lock, std::string("held-again")));
    const dp::ProfileLoadResult blocked_load = service.load_profile();
    DG_CHECK_EQ(blocked_load.status, ds::LoadStatus::IoFailure);
    DG_CHECK_EQ(blocked_load.error, ds::ErrorCode::Busy);
    DG_CHECK(blocked_load.used_defaults);
    DG_CHECK(blocked_load.value == ds::default_profile_save());
    DG_CHECK(blocked_load.detail.find("timed out after 2 retries waiting for") !=
             std::string::npos);
    const ds::Result<void> blocked_update = service.update_profile([](ds::ProfileSave& p) {
        p.coins = 99;
        return true;
    });
    DG_CHECK(!blocked_update.ok());
    DG_CHECK_EQ(blocked_update.error().code, ds::ErrorCode::Busy);
    DG_CHECK_EQ(read_bytes(paths.profile_path()), saved_profile);
    DG_CHECK_EQ(read_bytes(profile_lock), std::string("held-again"));

    // Stale lock (mtime older than lock_stale_ms) is reclaimed.
    dp::PersistenceOptions stale_options = options;
    stale_options.lock_stale_ms = 1000;
    const dp::PersistenceService stale_service(paths, stale_options);
    const auto old_time =
        std::filesystem::file_time_type::clock::now() - std::chrono::seconds(120);
    std::error_code ec;
    std::filesystem::last_write_time(std::filesystem::path(profile_lock), old_time, ec);
    DG_CHECK(!ec);
    const ds::Result<void> reclaimed = stale_service.save_profile(sample_profile(9));
    DG_CHECK(reclaimed.ok());
    DG_CHECK(!path_exists(profile_lock));
    DG_CHECK_EQ(stale_service.load_profile().value.coins, 9);

    // With stale reclaim disabled the old lock still blocks.
    dp::PersistenceOptions no_stale = options;
    no_stale.lock_stale_ms = 0;
    const dp::PersistenceService no_stale_service(paths, no_stale);
    DG_CHECK(write_bytes(profile_lock, std::string("old-lock")));
    ec.clear();
    std::filesystem::last_write_time(std::filesystem::path(profile_lock), old_time, ec);
    DG_CHECK(!ec);
    const ds::Result<void> still_blocked = no_stale_service.save_profile(sample_profile(10));
    DG_CHECK(!still_blocked.ok());
    DG_CHECK_EQ(still_blocked.error().code, ds::ErrorCode::Busy);
    DG_CHECK_EQ(read_bytes(profile_lock), std::string("old-lock"));
    DG_CHECK(erase_file(profile_lock));

    // enable_write_lock=false ignores lock files (single-writer callers only).
    dp::PersistenceOptions unlocked_options = options;
    unlocked_options.enable_write_lock = false;
    const dp::PersistenceService unlocked_service(paths, unlocked_options);
    const std::string system_lock = dp::persistence_lock_path(paths.system_path());
    DG_CHECK(write_bytes(system_lock, std::string("ignored")));
    DG_CHECK(unlocked_service.save_system(sample_system()).ok());
    DG_CHECK_EQ(unlocked_service.load_system().value.language, std::string("ja"));
    DG_CHECK_EQ(read_bytes(system_lock), std::string("ignored"));
    DG_CHECK(erase_file(system_lock));
}

DG_TEST(service_concurrent_updates_and_slot_creation) {
    TempDir tmp("concurrent");
    const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
    dp::PersistenceOptions options;
    options.lock_retries = 8000;
    options.lock_retry_delay_ms = 1;
    {
        const dp::PersistenceService seed(paths, options);
        DG_CHECK(seed.save_profile(sample_profile(0)).ok());
    }

    // Two service instances/threads incrementing the same profile: no lost updates.
    std::atomic<int> ready{0};
    std::atomic<bool> go{false};
    std::atomic<int> failures{0};
    auto worker = [&]() {
        dp::PersistenceService service(paths, options);
        ready.fetch_add(1);
        while (!go.load()) std::this_thread::yield();
        for (int i = 0; i < 25; ++i) {
            const ds::Result<void> result = service.update_profile([](ds::ProfileSave& p) {
                p.coins += 1;
                return true;
            });
            if (!result.ok()) {
                failures.fetch_add(1);
                std::fprintf(stderr, "worker failure: %s: %s\n",
                             ds::error_code_name(result.error().code),
                             result.error().message.c_str());
            }
        }
    };
    std::thread t1(worker);
    std::thread t2(worker);
    while (ready.load() < 2) std::this_thread::yield();
    go.store(true);
    t1.join();
    t2.join();
    DG_CHECK_EQ(failures.load(), 0);
    {
        const dp::PersistenceService service(paths, options);
        const dp::ProfileLoadResult final_profile = service.load_profile();
        DG_CHECK_EQ(final_profile.status, ds::LoadStatus::Loaded);
        DG_CHECK_EQ(final_profile.value.coins, 50);
        DG_CHECK(!path_exists(paths.profile_path() + ".lock"));
        DG_CHECK(!path_exists(paths.profile_path() + ".tmp"));
    }

    // Concurrent create_slot on the same index: exactly one succeeds.
    struct CreateOutcome {
        bool ok = false;
        ds::ErrorCode error = ds::ErrorCode::Ok;
    };
    CreateOutcome outcomes[2];
    std::atomic<int> slot_ready{0};
    std::atomic<bool> slot_go{false};
    auto slot_worker = [&](int index) {
        dp::PersistenceService service(paths, options);
        dp::SaveSlot initial = dp::default_save_slot(5);
        initial.label = "race-" + std::to_string(index);
        slot_ready.fetch_add(1);
        while (!slot_go.load()) std::this_thread::yield();
        const ds::Result<dp::SaveSlot> result = service.create_slot(5, initial);
        outcomes[index].ok = result.ok();
        outcomes[index].error = result.ok() ? ds::ErrorCode::Ok : result.error().code;
    };
    std::thread s1(slot_worker, 0);
    std::thread s2(slot_worker, 1);
    while (slot_ready.load() < 2) std::this_thread::yield();
    slot_go.store(true);
    s1.join();
    s2.join();
    const int ok_count = (outcomes[0].ok ? 1 : 0) + (outcomes[1].ok ? 1 : 0);
    DG_CHECK_EQ(ok_count, 1);
    for (const CreateOutcome& outcome : outcomes) {
        if (!outcome.ok) DG_CHECK_EQ(outcome.error, ds::ErrorCode::AlreadyExists);
    }
    const dp::PersistenceService service(paths, options);
    const dp::SlotLoadResult slot5 = service.load_slot(5);
    DG_CHECK_EQ(slot5.status, ds::LoadStatus::Loaded);
    DG_CHECK(slot5.usable());
    DG_CHECK(starts_with(slot5.value.label, "race-"));
    DG_CHECK(!path_exists(paths.slot_path(5) + ".lock"));
    DG_CHECK(!path_exists(paths.slot_path(5) + ".bak"));
}

DG_TEST(service_update_helpers_and_locked_operations) {
    TempDir tmp("updates");
    const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
    dp::PersistenceOptions options;
    options.lock_retries = 1;
    options.lock_retry_delay_ms = 1;
    const dp::PersistenceService service(paths, options);

    // Empty mutators are rejected before any I/O or directory creation.
    const ds::Result<void> no_profile_mutator =
        service.update_profile(std::function<bool(ds::ProfileSave&)>());
    DG_CHECK(!no_profile_mutator.ok());
    DG_CHECK_EQ(no_profile_mutator.error().code, ds::ErrorCode::ValidationFailed);
    DG_CHECK(no_profile_mutator.error().message.find("profile update mutator is empty") !=
             std::string::npos);
    DG_CHECK(!path_exists(tmp.sub("app")));
    const ds::Result<void> no_system_mutator =
        service.update_system(std::function<bool(ds::SystemSave&)>());
    DG_CHECK_EQ(no_system_mutator.error().code, ds::ErrorCode::ValidationFailed);
    DG_CHECK(no_system_mutator.error().message.find("system update mutator is empty") !=
             std::string::npos);
    const ds::Result<void> no_challenge_mutator =
        service.update_challenge(std::function<bool(ds::ChallengeSave&)>());
    DG_CHECK(no_challenge_mutator.error().message.find("challenge update mutator is empty") !=
             std::string::npos);
    const ds::Result<void> no_settings_mutator =
        service.update_settings(std::function<bool(ds::GameUserSettings&)>());
    DG_CHECK(no_settings_mutator.error().message.find("settings update mutator is empty") !=
             std::string::npos);
    const ds::Result<void> no_achievements_mutator =
        service.update_achievements(std::function<bool(ds::AchievementsSave&)>());
    DG_CHECK(no_achievements_mutator.error().message.find("achievements update mutator is empty") !=
             std::string::npos);
    DG_CHECK(!path_exists(tmp.sub("app")));

    // False-returning mutators on missing files do not create the file.
    const ds::Result<void> rejected_profile =
        service.update_profile([](ds::ProfileSave&) { return false; });
    DG_CHECK(!rejected_profile.ok());
    DG_CHECK_EQ(rejected_profile.error().code, ds::ErrorCode::ValidationFailed);
    DG_CHECK(rejected_profile.error().message.find("profile update mutator rejected the change") !=
             std::string::npos);
    DG_CHECK(!path_exists(paths.profile_path()));
    const ds::Result<void> rejected_settings =
        service.update_settings([](ds::GameUserSettings&) { return false; });
    DG_CHECK_EQ(rejected_settings.error().code, ds::ErrorCode::ValidationFailed);
    DG_CHECK(rejected_settings.error().message.find("settings update mutator rejected the change") !=
             std::string::npos);
    DG_CHECK(!path_exists(paths.settings_path()));
    DG_CHECK(!path_exists(paths.profile_path() + ".lock"));

    // Missing files start from defaults and are created when the mutator commits.
    DG_CHECK(service.update_profile([](ds::ProfileSave& p) {
        p.coins = 3;
        return true;
    }).ok());
    DG_CHECK(service.update_system([](ds::SystemSave& s) {
        s.last_window_title = "FromUpdate";
        return true;
    }).ok());
    DG_CHECK(service.update_challenge([](ds::ChallengeSave& c) {
        c.battle_round = 4;
        return true;
    }).ok());
    DG_CHECK(service.update_settings([](ds::GameUserSettings& s) {
        s.sound_volume_master = 42;
        return true;
    }).ok());
    DG_CHECK(service.update_achievements([](ds::AchievementsSave& a) {
        ds::AchievementRecord record;
        record.unlocked = true;
        record.unlocked_at_utc = "2026-12-29T10:11:12Z";
        a.records["ach.update"] = record;
        return true;
    }).ok());
    DG_CHECK_EQ(service.load_profile().value.coins, 3);
    DG_CHECK_EQ(service.load_system().value.last_window_title, std::string("FromUpdate"));
    DG_CHECK_EQ(service.load_challenge().value.battle_round, 4);
    DG_CHECK_EQ(service.load_settings().value.sound_volume_master, 42);
    DG_CHECK_EQ(service.load_achievements().value.records.count("ach.update"), std::size_t{1});
    DG_CHECK(service.has_game_save());

    // Composite operations blocked by a held settings lock report Busy.
    const std::string settings_lock = dp::persistence_lock_path(paths.settings_path());
    const std::string system_bytes = read_bytes(paths.system_path());
    const std::string settings_bytes = read_bytes(paths.settings_path());
    DG_CHECK(write_bytes(settings_lock, std::string("held")));

    const ds::Result<void> blocked_set = service.set_language("fr");
    DG_CHECK(!blocked_set.ok());
    DG_CHECK_EQ(blocked_set.error().code, ds::ErrorCode::Busy);
    DG_CHECK(blocked_set.error().message.find("timed out after 1 retries waiting for") !=
             std::string::npos);

    const dp::BootStateSaveResult blocked_boot_state =
        service.save_boot_state({true, true, "fr"});
    DG_CHECK(!blocked_boot_state.ok);
    DG_CHECK_EQ(blocked_boot_state.error, ds::ErrorCode::Busy);
    DG_CHECK(blocked_boot_state.detail.find("write lock is held:") != std::string::npos);

    const dp::LanguageSyncOutcome blocked_sync = service.sync_language(true);
    DG_CHECK(!blocked_sync.ok);
    DG_CHECK_EQ(blocked_sync.error, ds::ErrorCode::Busy);
    DG_CHECK(blocked_sync.detail.find("write lock is held:") != std::string::npos);

    const dp::BootstrapResult blocked_bootstrap = service.bootstrap();
    DG_CHECK(!blocked_bootstrap.ok);
    DG_CHECK_EQ(blocked_bootstrap.error, ds::ErrorCode::Busy);
    DG_CHECK(blocked_bootstrap.detail.find("timed out after 1 retries waiting for") !=
             std::string::npos);

    const dp::SettingsLoadResult blocked_settings_load = service.load_settings();
    DG_CHECK_EQ(blocked_settings_load.status, ds::LoadStatus::IoFailure);
    DG_CHECK_EQ(blocked_settings_load.error, ds::ErrorCode::Busy);
    DG_CHECK(blocked_settings_load.used_defaults);
    DG_CHECK_EQ(blocked_settings_load.value.language, std::string("en"));
    DG_CHECK(blocked_settings_load.detail.find("timed out after 1 retries waiting for") !=
             std::string::npos);

    const dp::PersistenceSnapshot snapshot = service.load_all();
    DG_CHECK_EQ(snapshot.system.status, ds::LoadStatus::IoFailure);
    DG_CHECK_EQ(snapshot.system.error, ds::ErrorCode::Busy);
    DG_CHECK_EQ(snapshot.profile.status, ds::LoadStatus::IoFailure);
    DG_CHECK_EQ(snapshot.profile.error, ds::ErrorCode::Busy);
    DG_CHECK_EQ(snapshot.challenge.status, ds::LoadStatus::IoFailure);
    DG_CHECK_EQ(snapshot.challenge.error, ds::ErrorCode::Busy);
    DG_CHECK_EQ(snapshot.settings.status, ds::LoadStatus::IoFailure);
    DG_CHECK_EQ(snapshot.settings.error, ds::ErrorCode::Busy);
    DG_CHECK_EQ(snapshot.achievements.status, ds::LoadStatus::IoFailure);
    DG_CHECK_EQ(snapshot.achievements.error, ds::ErrorCode::Busy);
    DG_CHECK_EQ(snapshot.slots.size(), std::size_t{16});
    DG_CHECK(snapshot.has_game_save);
    DG_CHECK_EQ(read_bytes(paths.system_path()), system_bytes);
    DG_CHECK_EQ(read_bytes(paths.settings_path()), settings_bytes);

    // A lock on a different resource does not block profile updates.
    const ds::Result<void> profile_ok = service.update_profile([](ds::ProfileSave& p) {
        p.coins = 4;
        return true;
    });
    DG_CHECK(profile_ok.ok());
    DG_CHECK_EQ(service.load_profile().value.coins, 4);
    DG_CHECK_EQ(read_bytes(paths.settings_path()), settings_bytes);

    DG_CHECK(erase_file(settings_lock));
    const dp::LanguageSyncOutcome sync_ok = service.sync_language(true);
    DG_CHECK(sync_ok.ok);
    DG_CHECK_EQ(sync_ok.detail, std::string("language state already consistent"));
    DG_CHECK(!path_exists(settings_lock));
}

// ===========================================================================
// BootFlow integration over real save directories
// ===========================================================================

DG_TEST(boot_flow_first_run_then_returning_run_with_profile) {
    TempDir tmp("bootflow");
    const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
    const boot::BootConfig config = fast_boot_config();

    // First run on a fresh root (original p49/a34 order): Language Select is
    // the first user-gated screen and saves the chosen culture; the Legal
    // Notice waits for an explicit Confirm; the splash/logo completion then
    // persists bootFlowPlayed=true before Title.
    {
        BootRig rig = make_boot_rig(paths, {}, config);
        boot::BootFlow flow(config, {}, rig.deps);
        auto ctx = flow.context();
        dg::core::StateMachine machine;
        flow.install(machine);
        run_until(machine, [&ctx]() { return ctx->phase == boot::BootPhase::LanguageSelect; });

        DG_CHECK_EQ(ctx->phase, boot::BootPhase::LanguageSelect);
        DG_CHECK(ctx->needs_language_select);
        DG_CHECK(ctx->should_play_boot_flow);
        DG_CHECK(!ctx->save_recovered);
        DG_CHECK_EQ(ctx->selected_language_index, 0);
        DG_CHECK_EQ(ctx->active_language_code, std::string("en"));
        DG_CHECK(!ctx->system_data.has_played_boot_flow);
        DG_CHECK(!ctx->system_data.has_saved_language);
        DG_CHECK(!ctx->system_data.has_game_save);
        DG_CHECK(!ctx->boot_flow_persisted);
        DG_CHECK_EQ(ctx->save_writes, std::uint64_t{0});
        DG_CHECK(!ctx->title_continue_enabled);

        DG_CHECK_EQ(rig.store->load_calls(), 1);
        DG_CHECK_EQ(rig.store->save_calls(), 0);
        DG_CHECK_EQ(rig.store->last_load().status, boot::BootSaveStatus::NotFound);

        const dp::PersistenceService disk(paths);
        const dp::SystemLoadResult sys = disk.load_system();
        DG_CHECK_EQ(sys.status, ds::LoadStatus::DefaultsFileMissing);
        DG_CHECK(!sys.usable());
        DG_CHECK(!path_exists(paths.settings_path()));
        DG_CHECK(!disk.has_game_save());

        send_event(machine, boot::boot_events::kNavigateDown);
        DG_CHECK_EQ(ctx->selected_language_index, 1);
        send_event(machine, boot::boot_events::kConfirm);
        DG_CHECK_EQ(ctx->phase, boot::BootPhase::Notice);
        DG_CHECK(ctx->system_data.has_saved_language);
        DG_CHECK_EQ(ctx->system_data.language_code, std::string("ja"));
        DG_CHECK(!ctx->system_data.has_played_boot_flow);
        DG_CHECK_EQ(ctx->save_writes, std::uint64_t{1});
        DG_CHECK_EQ(rig.store->save_calls(), 1);
        DG_CHECK_EQ(rig.store->last_save_detail(), std::string("system save written"));

        drive_notice_and_finish_boot(machine, ctx);

        DG_CHECK_EQ(ctx->phase, boot::BootPhase::Title);
        DG_CHECK(!ctx->needs_language_select);
        DG_CHECK_EQ(ctx->active_language_code, std::string("ja"));
        DG_CHECK_EQ(ctx->selected_language_index, 1);
        DG_CHECK(!ctx->title_continue_enabled);
        DG_CHECK_EQ(ctx->save_writes, std::uint64_t{2});
        DG_CHECK_EQ(rig.store->save_calls(), 2);
        DG_CHECK_EQ(rig.store->last_save_detail(), std::string("system save written"));
        DG_CHECK(ctx->system_data.has_saved_language);
        DG_CHECK_EQ(ctx->system_data.language_code, std::string("ja"));
        DG_CHECK(ctx->system_data.has_played_boot_flow);
        DG_CHECK(ctx->boot_flow_persisted);
        DG_CHECK(has_trace(*ctx, "title_ready", "title", "language=ja continue=disabled"));

        const dp::SystemLoadResult sys2 = disk.load_system();
        DG_CHECK_EQ(sys2.status, ds::LoadStatus::Loaded);
        DG_CHECK_EQ(sys2.value.language, std::string("ja"));
        DG_CHECK(!sys2.value.no_language_select);
        DG_CHECK(sys2.value.boot_flow_played);
        const dp::SettingsLoadResult set2 = disk.load_settings();
        DG_CHECK_EQ(set2.status, ds::LoadStatus::Loaded);
        DG_CHECK_EQ(set2.value.language, std::string("ja"));
        DG_CHECK(!disk.has_game_save());

        dp::PersistenceService writer(paths);
        DG_CHECK(writer.save_profile(sample_profile(33)).ok());
        DG_CHECK(writer.has_game_save());
    }

    // Returning run with a profile: straight to Title, Continue enabled, no saves.
    {
        BootRig rig2 = make_boot_rig(paths, {}, config);
        boot::BootFlow flow2(config, {}, rig2.deps);
        auto ctx2 = flow2.context();
        dg::core::StateMachine machine2;
        flow2.install(machine2);
        run_until(machine2, [&ctx2]() { return ctx2->phase == boot::BootPhase::Title; });

        DG_CHECK_EQ(ctx2->phase, boot::BootPhase::Title);
        const std::string states = entered_states_joined(*ctx2);
        DG_CHECK(states.find("boot_logo") == std::string::npos);
        DG_CHECK(states.find("language_select") == std::string::npos);
        DG_CHECK(states.find("title") != std::string::npos);
        DG_CHECK(!ctx2->needs_language_select);
        DG_CHECK(!ctx2->should_play_boot_flow);
        DG_CHECK(!ctx2->save_recovered);
        DG_CHECK_EQ(ctx2->active_language_code, std::string("ja"));
        DG_CHECK_EQ(ctx2->selected_language_index, 1);
        DG_CHECK(ctx2->title_continue_enabled);
        DG_CHECK(ctx2->system_data.has_game_save);
        DG_CHECK_EQ(ctx2->save_writes, std::uint64_t{0});
        DG_CHECK_EQ(rig2.store->save_calls(), 0);
        DG_CHECK_EQ(rig2.store->load_calls(), 1);
        DG_CHECK_EQ(rig2.store->last_load().status, boot::BootSaveStatus::Ok);
        DG_CHECK(has_trace(*ctx2, "gate", "boot_checks",
                           "boot_flow=skip language_select=skip"));
        DG_CHECK(has_trace(*ctx2, "title_ready", "title", "language=ja continue=enabled"));
    }
}

DG_TEST(boot_flow_recovers_from_corrupt_system_save) {
    TempDir tmp("bootcorrupt");
    const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
    const boot::BootConfig config = fast_boot_config();
    const std::string garbage = "corrupt-system-save-bytes";
    DG_CHECK(write_bytes(paths.system_path(), garbage));

    BootRig rig = make_boot_rig(paths, {}, config);
    boot::BootFlow flow(config, {}, rig.deps);
    auto ctx = flow.context();
    dg::core::StateMachine machine;
    flow.install(machine);
    run_until(machine, [&ctx]() { return ctx->phase == boot::BootPhase::LanguageSelect; });

    DG_CHECK_EQ(ctx->phase, boot::BootPhase::LanguageSelect);
    DG_CHECK(ctx->save_recovered);
    DG_CHECK(ctx->needs_language_select);
    DG_CHECK(ctx->should_play_boot_flow);
    DG_CHECK_EQ(rig.store->load_calls(), 1);
    DG_CHECK_EQ(rig.store->last_load().status, boot::BootSaveStatus::Corrupt);
    DG_CHECK(!rig.store->last_load().error.empty());
    DG_CHECK(rig.store->last_load().error.find("no backup") != std::string::npos);
    // Nothing persisted yet: the corrupt primary stays untouched until the
    // first user-gated save (Language Select Confirm).
    DG_CHECK_EQ(rig.store->save_calls(), 0);
    DG_CHECK_EQ(ctx->save_writes, std::uint64_t{0});

    send_event(machine, boot::boot_events::kConfirm);
    DG_CHECK_EQ(ctx->phase, boot::BootPhase::Notice);
    DG_CHECK_EQ(rig.store->save_calls(), 1);
    DG_CHECK_EQ(ctx->save_writes, std::uint64_t{1});
    DG_CHECK(ctx->system_data.has_saved_language);
    DG_CHECK(!ctx->system_data.has_played_boot_flow);

    const dp::PersistenceService disk(paths);
    const dp::SystemLoadResult recovered = disk.load_system();
    DG_CHECK_EQ(recovered.status, ds::LoadStatus::Loaded);
    DG_CHECK(recovered.usable());
    DG_CHECK(!recovered.value.boot_flow_played);
    DG_CHECK_EQ(read_bytes(paths.system_path() + ".corrupt"), garbage);
    DG_CHECK(starts_with(read_bytes(paths.system_path()), "DGRS"));

    drive_notice_and_finish_boot(machine, ctx);

    DG_CHECK_EQ(ctx->phase, boot::BootPhase::Title);
    DG_CHECK(!ctx->needs_language_select);
    DG_CHECK_EQ(ctx->active_language_code, std::string("en"));
    DG_CHECK_EQ(rig.store->save_calls(), 2);
    DG_CHECK_EQ(ctx->save_writes, std::uint64_t{2});
    DG_CHECK(has_trace(*ctx, "title_ready", "title", "language=en continue=disabled"));

    const dp::SystemLoadResult final_sys = disk.load_system();
    DG_CHECK_EQ(final_sys.status, ds::LoadStatus::Loaded);
    DG_CHECK_EQ(final_sys.value.language, std::string("en"));
    DG_CHECK(!final_sys.value.no_language_select);
    DG_CHECK(final_sys.value.boot_flow_played);
    DG_CHECK(!path_exists(paths.settings_path()));  // "en" matches default model
    DG_CHECK_EQ(read_bytes(paths.system_path() + ".corrupt"), garbage);
    DG_CHECK(!disk.has_game_save());
}

DG_TEST(boot_flow_recovers_from_backup_system_save_silently) {
    TempDir tmp("bootbackup");
    const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
    const boot::BootConfig config = fast_boot_config();

    const dp::PersistenceService seed(paths);
    DG_CHECK(seed.save_system(sample_system()).ok());
    DG_CHECK(seed.save_system(sample_system()).ok());  // rotates previous primary to .bak
    DG_CHECK(path_exists(paths.system_path() + ".bak"));
    const std::string garbage = "corrupt-primary-system";
    DG_CHECK(write_bytes(paths.system_path(), garbage));

    BootRig rig = make_boot_rig(paths, {}, config);
    boot::BootFlow flow(config, {}, rig.deps);
    auto ctx = flow.context();
    dg::core::StateMachine machine;
    flow.install(machine);
    run_until(machine, [&ctx]() { return ctx->phase == boot::BootPhase::Title; });

    DG_CHECK_EQ(ctx->phase, boot::BootPhase::Title);
    const std::string states = entered_states_joined(*ctx);
    DG_CHECK(states.find("boot_logo") == std::string::npos);
    DG_CHECK(states.find("language_select") == std::string::npos);
    DG_CHECK(!ctx->needs_language_select);
    DG_CHECK(!ctx->should_play_boot_flow);
    DG_CHECK(!ctx->save_recovered);
    DG_CHECK_EQ(ctx->active_language_code, std::string("ja"));
    DG_CHECK_EQ(ctx->selected_language_index, 1);
    DG_CHECK(!ctx->title_continue_enabled);
    DG_CHECK_EQ(ctx->save_writes, std::uint64_t{0});
    DG_CHECK_EQ(rig.store->save_calls(), 0);
    DG_CHECK_EQ(rig.store->load_calls(), 1);
    DG_CHECK_EQ(rig.store->last_load().status, boot::BootSaveStatus::Ok);
    DG_CHECK(rig.store->last_load().data.has_played_boot_flow);
    DG_CHECK(rig.store->last_load().data.has_saved_language);
    DG_CHECK_EQ(rig.store->last_load().data.language_code, std::string("ja"));
    DG_CHECK(!rig.store->last_load().data.has_game_save);
    DG_CHECK_EQ(read_bytes(paths.system_path() + ".corrupt"), garbage);
    DG_CHECK(starts_with(read_bytes(paths.system_path()), "DGRS"));
}

DG_TEST(boot_flow_preserves_newer_system_save_through_error_retry) {
    TempDir tmp("bootnewer");
    const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
    const boot::BootConfig config = fast_boot_config();
    const std::string newer = make_newer_system_payload(77);
    DG_CHECK(!newer.empty());
    DG_CHECK(write_bytes(paths.system_path(), newer));

    BootRig rig = make_boot_rig(paths, {}, config);
    boot::BootFlow flow(config, {}, rig.deps);
    auto ctx = flow.context();
    dg::core::StateMachine machine;
    flow.install(machine);

    run_until(machine, [&ctx]() { return ctx->phase == boot::BootPhase::LanguageSelect; });
    DG_CHECK_EQ(ctx->phase, boot::BootPhase::LanguageSelect);
    DG_CHECK(ctx->save_recovered);

    // The first save attempt is the Language Select Confirm (fresh order):
    // the store refuses to overwrite the newer schema and BootFlow errors.
    send_event(machine, boot::boot_events::kConfirm);
    DG_CHECK_EQ(ctx->phase, boot::BootPhase::Error);
    DG_CHECK_EQ(ctx->error.code, boot::BootErrorCode::SaveWriteFailed);
    DG_CHECK(ctx->error.detail.find("language en:") != std::string::npos);
    DG_CHECK(ctx->error.detail.find("refusing to overwrite newer system save") !=
             std::string::npos);
    DG_CHECK(ctx->save_recovered);
    DG_CHECK_EQ(ctx->save_writes, std::uint64_t{0});
    DG_CHECK_EQ(rig.store->load_calls(), 1);
    DG_CHECK_EQ(rig.store->last_load().status, boot::BootSaveStatus::Corrupt);
    DG_CHECK(rig.store->last_load().error.find("unsupported newer system save schema") !=
             std::string::npos);
    DG_CHECK_EQ(rig.store->save_calls(), 1);
    DG_CHECK_EQ(read_bytes(paths.system_path()), newer);
    DG_CHECK(!path_exists(paths.system_path() + ".corrupt"));
    DG_CHECK(!path_exists(paths.system_path() + ".bak"));

    // Retry from ErrorState reruns the load flow and stops at LanguageSelect
    // again (user-gated); confirming hits the same SaveWriteFailed.
    send_event(machine, boot::boot_events::kConfirm);
    run_until(machine, [&ctx]() { return ctx->phase == boot::BootPhase::LanguageSelect; });
    DG_CHECK_EQ(ctx->error_retries, std::uint64_t{1});
    DG_CHECK_EQ(ctx->phase, boot::BootPhase::LanguageSelect);
    DG_CHECK_EQ(rig.store->load_calls(), 2);
    DG_CHECK_EQ(rig.store->save_calls(), 1);
    DG_CHECK_EQ(ctx->save_writes, std::uint64_t{0});
    send_event(machine, boot::boot_events::kConfirm);
    DG_CHECK_EQ(ctx->phase, boot::BootPhase::Error);
    DG_CHECK_EQ(ctx->error.code, boot::BootErrorCode::SaveWriteFailed);
    DG_CHECK_EQ(ctx->save_writes, std::uint64_t{0});
    DG_CHECK_EQ(rig.store->load_calls(), 2);
    DG_CHECK_EQ(rig.store->save_calls(), 2);
    DG_CHECK_EQ(read_bytes(paths.system_path()), newer);
    DG_CHECK(!path_exists(paths.system_path() + ".corrupt"));
    DG_CHECK(!path_exists(paths.system_path() + ".bak"));
}

DG_TEST(boot_flow_skips_logo_but_asks_for_language) {
    TempDir tmp("bootlangonly");
    const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
    const boot::BootConfig config = fast_boot_config();

    ds::SystemSave saved = ds::default_system_save();
    saved.boot_flow_played = true;
    saved.language.clear();
    saved.no_language_select = true;
    const dp::PersistenceService seed(paths);
    DG_CHECK(seed.save_system(saved).ok());

    BootRig rig = make_boot_rig(paths, {}, config);
    boot::BootFlow flow(config, {}, rig.deps);
    auto ctx = flow.context();
    dg::core::StateMachine machine;
    flow.install(machine);
    run_until(machine, [&ctx]() { return ctx->phase == boot::BootPhase::LanguageSelect; });

    DG_CHECK_EQ(ctx->phase, boot::BootPhase::LanguageSelect);
    DG_CHECK(!ctx->should_play_boot_flow);
    DG_CHECK(ctx->needs_language_select);
    DG_CHECK(!ctx->save_recovered);
    const std::string states = entered_states_joined(*ctx);
    DG_CHECK(states.find("boot_logo") == std::string::npos);
    DG_CHECK(states.find("language_select") != std::string::npos);
    DG_CHECK_EQ(ctx->save_writes, std::uint64_t{0});
    DG_CHECK_EQ(rig.store->save_calls(), 0);
    DG_CHECK_EQ(rig.store->last_load().status, boot::BootSaveStatus::Ok);
    DG_CHECK(!rig.store->last_load().data.has_saved_language);
    DG_CHECK(rig.store->last_load().data.has_played_boot_flow);

    send_event(machine, boot::boot_events::kConfirm);
    run_until(machine, [&ctx]() { return ctx->phase == boot::BootPhase::Title; });
    DG_CHECK_EQ(ctx->phase, boot::BootPhase::Title);
    DG_CHECK(!ctx->needs_language_select);
    DG_CHECK_EQ(ctx->active_language_code, std::string("en"));
    DG_CHECK_EQ(ctx->save_writes, std::uint64_t{1});
    DG_CHECK_EQ(rig.store->save_calls(), 1);
    const std::string states_after = entered_states_joined(*ctx);
    DG_CHECK(states_after.find("boot_logo") == std::string::npos);
    DG_CHECK(has_trace(*ctx, "title_ready", "title", "language=en continue=disabled"));

    const dp::SystemLoadResult disk = seed.load_system();
    DG_CHECK_EQ(disk.status, ds::LoadStatus::Loaded);
    DG_CHECK_EQ(disk.value.language, std::string("en"));
    DG_CHECK(!disk.value.no_language_select);
    DG_CHECK(disk.value.boot_flow_played);
    DG_CHECK(!path_exists(paths.settings_path()));
}

DG_TEST(boot_flow_honors_boot_config_default_language) {
    TempDir tmp("bootconfiglang");
    const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
    boot::BootConfig config = fast_boot_config();
    config.default_language = "ja";
    DG_CHECK(boot::validate_boot_config(config));

    dp::PersistenceOptions options;
    options.languages = dp::language_defaults_from_boot_config(config);
    DG_CHECK_EQ(options.languages.default_culture, std::string("ja"));
    DG_CHECK(dp::validate_language_defaults(options.languages));

    BootRig rig = make_boot_rig(paths, options, config);
    boot::BootFlow flow(config, {}, rig.deps);
    auto ctx = flow.context();
    dg::core::StateMachine machine;
    flow.install(machine);
    run_until(machine, [&ctx]() { return ctx->phase == boot::BootPhase::LanguageSelect; });

    DG_CHECK_EQ(ctx->phase, boot::BootPhase::LanguageSelect);
    DG_CHECK(ctx->needs_language_select);
    DG_CHECK_EQ(ctx->selected_language_index, 1);  // ja
    DG_CHECK_EQ(ctx->active_language_code, std::string("ja"));

    send_event(machine, boot::boot_events::kConfirm);
    DG_CHECK_EQ(ctx->phase, boot::BootPhase::Notice);
    drive_notice_and_finish_boot(machine, ctx);
    DG_CHECK_EQ(ctx->phase, boot::BootPhase::Title);
    DG_CHECK_EQ(ctx->active_language_code, std::string("ja"));
    DG_CHECK(has_trace(*ctx, "title_ready", "title", "language=ja continue=disabled"));

    const dp::PersistenceService disk(paths, options);
    const dp::SystemLoadResult disk_sys = disk.load_system();
    DG_CHECK_EQ(disk_sys.status, ds::LoadStatus::Loaded);
    DG_CHECK_EQ(disk_sys.value.language, std::string("ja"));
    DG_CHECK(!disk_sys.value.no_language_select);
    DG_CHECK(disk_sys.value.boot_flow_played);
    // Missing-settings default with this config is already "ja", so no mirror
    // write is needed. Two saves happened: logo completion (no language) and
    // the picker confirmation ("ja").
    DG_CHECK(!path_exists(paths.settings_path()));
    DG_CHECK_EQ(rig.store->save_calls(), 2);
    DG_CHECK_EQ(ctx->save_writes, std::uint64_t{2});
}

DG_TEST(boot_adapter_direct_save_never_persists_language_without_flag) {
    TempDir tmp("bootdirect");
    const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
    dp::PersistenceBootSaveStore store(paths);

    boot::BootSystemData data;
    data.has_played_boot_flow = true;
    data.has_saved_language = false;
    data.language_code = "ja";
    data.has_game_save = true;
    std::string error = "not-cleared";
    DG_CHECK(store.save(data, &error));
    DG_CHECK(error.empty());
    DG_CHECK_EQ(store.save_calls(), 1);
    DG_CHECK_EQ(store.last_save_detail(), std::string("system save written"));

    const dp::SystemLoadResult disk = store.service().load_system();
    DG_CHECK_EQ(disk.status, ds::LoadStatus::Loaded);
    DG_CHECK(disk.value.boot_flow_played);
    DG_CHECK(disk.value.language.empty());
    DG_CHECK(disk.value.no_language_select);
    DG_CHECK(!path_exists(paths.settings_path()));

    const boot::BootSaveLoadResult loaded = store.load();
    DG_CHECK_EQ(loaded.status, boot::BootSaveStatus::Ok);
    DG_CHECK(loaded.data.has_played_boot_flow);
    DG_CHECK(!loaded.data.has_saved_language);
    DG_CHECK(loaded.data.language_code.empty());
    DG_CHECK(!loaded.data.has_game_save);
    DG_CHECK_EQ(store.load_calls(), 1);
    DG_CHECK_EQ(store.last_load().status, boot::BootSaveStatus::Ok);
}

}  // namespace

// ===========================================================================
// Runner
// ===========================================================================

int main() {
    const auto& tests = dg::test::registry();
    int failed_tests = 0;
    std::printf("Running %llu dg_persistence tests\n",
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
