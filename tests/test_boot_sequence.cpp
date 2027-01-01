// Unit tests for the clean-room boot/startup sequence state machine (g06).
// Every dependency is deterministic/synthetic: no clock, renderer, audio,
// original assets or save files are touched.
#include <cstdint>
#include <cstdio>
#include <memory>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "core/event.h"
#include "core/state_machine.h"
#include "gameplay/boot_sequence.h"
#include "test_harness.h"

using namespace dg::core;
using namespace dg::gameplay::boot;

namespace dg::test {

inline std::string to_text(BootPhase value) { return phase_name(value); }
inline std::string to_text(BootErrorCode value) { return boot_error_code_name(value); }
inline std::string to_text(LogoVariant value) { return logo_variant_name(value); }
inline std::string to_text(TitleAction value) { return title_action_name(value); }
inline std::string to_text(BootMediaStatus value) {
    switch (value) {
    case BootMediaStatus::Stopped:
        return "Stopped";
    case BootMediaStatus::Playing:
        return "Playing";
    case BootMediaStatus::Finished:
        return "Finished";
    case BootMediaStatus::Failed:
        return "Failed";
    }
    return "Unknown";
}
inline std::string to_text(BootSaveStatus value) {
    switch (value) {
    case BootSaveStatus::Ok:
        return "Ok";
    case BootSaveStatus::NotFound:
        return "NotFound";
    case BootSaveStatus::Corrupt:
        return "Corrupt";
    case BootSaveStatus::IoError:
        return "IoError";
    }
    return "Unknown";
}

} // namespace dg::test

namespace {

constexpr double kDt = 1.0 / 60.0;
constexpr double kEps = 1e-9;

BootConfig fast_config() {
    BootConfig config;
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

BootSystemData played_data(bool has_game_save = false, std::string language = "en") {
    BootSystemData data;
    data.has_played_boot_flow = true;
    data.has_saved_language = true;
    data.language_code = std::move(language);
    data.has_game_save = has_game_save;
    return data;
}

// Saved language but has_played_boot_flow=false: runs the full boot flow
// (Legal Notice -> Alliance Arts splash -> logo -> Title) without the first-run
// language picker.  Matches the original replay_boot_flow profile.
BootSystemData bootflow_data(bool has_game_save = false, std::string language = "en") {
    BootSystemData data = played_data(has_game_save, std::move(language));
    data.has_played_boot_flow = false;
    return data;
}

struct Rig {
    std::shared_ptr<MemoryBootAssetSource> assets;
    std::shared_ptr<MemoryBootSaveStore> save;
    std::shared_ptr<SyntheticBootMediaPlayer> media;
    BootDependencies deps;
};

Rig make_rig(const BootConfig& config,
             std::shared_ptr<MemoryBootSaveStore> save_store = nullptr) {
    Rig rig;
    rig.assets = std::make_shared<MemoryBootAssetSource>(config.required_assets);
    rig.save = save_store ? std::move(save_store) : std::make_shared<MemoryBootSaveStore>();
    rig.media = std::make_shared<SyntheticBootMediaPlayer>();
    rig.deps.assets = rig.assets;
    rig.deps.save_store = rig.save;
    rig.deps.media = rig.media;
    return rig;
}

template <typename Predicate>
int run_until(StateMachine& machine, Predicate predicate, int max_steps = 2000) {
    int steps = 0;
    while (steps < max_steps && !predicate()) {
        machine.step(kDt);
        ++steps;
    }
    return steps;
}

void send_event(StateMachine& machine, EventType type) {
    machine.events().push(type);
    machine.step(kDt);
}

// Confirm the Legal Notice once its 0.5 s min-input gate has elapsed.
void pass_notice(StateMachine& machine, const std::shared_ptr<BootContext>& ctx,
                 const BootConfig& config) {
    run_until(machine, [&]() { return ctx->phase == BootPhase::Notice; }, 200);
    if (ctx->phase != BootPhase::Notice) return;
    run_until(machine,
              [&]() {
                  return ctx->phase != BootPhase::Notice ||
                         ctx->phase_elapsed + kEps >= config.timing.min_input_seconds;
              },
              200);
    if (ctx->phase == BootPhase::Notice) {
        send_event(machine, boot_events::kConfirm);
    }
}

// Advance the Alliance Arts splash: either skip it after the dark lead-in or
// let the timed lead-in + white card finish.
void pass_splash(StateMachine& machine, const std::shared_ptr<BootContext>& ctx,
                 const BootConfig& config, bool skip = true) {
    run_until(machine, [&]() { return ctx->phase == BootPhase::Splash; }, 200);
    if (ctx->phase != BootPhase::Splash) return;
    if (skip) {
        run_until(machine,
                  [&]() {
                      return ctx->phase != BootPhase::Splash ||
                             ctx->phase_elapsed + kEps >= config.timing.splash_lead_in_seconds;
                  },
                  200);
        if (ctx->phase == BootPhase::Splash) {
            send_event(machine, boot_events::kConfirm);
        }
    } else {
        run_until(machine, [&]() { return ctx->phase != BootPhase::Splash; }, 200);
    }
}

std::string entered_states_joined(const BootContext& ctx) {
    std::string out;
    for (const BootTraceEntry& entry : ctx.trace) {
        if (entry.action != "enter") {
            continue;
        }
        if (!out.empty()) {
            out += ",";
        }
        out += entry.state;
    }
    return out;
}

std::string join_ints(const std::vector<int>& values) {
    std::string out;
    for (const int value : values) {
        if (!out.empty()) {
            out += ",";
        }
        out += std::to_string(value);
    }
    return out;
}

bool has_trace(const BootContext& ctx, std::string_view action, std::string_view state,
               std::string_view detail_needle = {}) {
    for (const BootTraceEntry& entry : ctx.trace) {
        if (entry.action == action && entry.state == state &&
            (detail_needle.empty() || entry.detail.find(detail_needle) != std::string::npos)) {
            return true;
        }
    }
    return false;
}

class DummyState final : public State {
public:
    explicit DummyState(std::string state_name) : name_(std::move(state_name)) {}
    std::string_view name() const override { return name_; }

private:
    std::string name_;
};

class FailingUpdateMedia final : public BootMediaPlayer {
public:
    bool play(std::string_view uri, double, std::string*) override {
        uri_ = std::string(uri);
        return true;
    }
    BootMediaStatus update(double, std::string* error) override {
        if (error != nullptr) {
            *error = "decode error from fake backend";
        }
        return BootMediaStatus::Failed;
    }
    void stop() override { ++stop_calls; }

    std::string uri_;
    int stop_calls = 0;
};

struct OnlineOutcome {
    int calls = 0;
    bool available = false;
    bool reached_title = false;
    std::string init_detail;
};

OnlineOutcome run_online_case(bool offline, bool init_result) {
    BootConfig config = fast_config();
    auto store = std::make_shared<MemoryBootSaveStore>(played_data(true, "en"));
    Rig rig = make_rig(config, store);
    OnlineOutcome outcome;
    int calls = 0;
    rig.deps.callbacks.initialize_online = [&calls, init_result]() {
        ++calls;
        return init_result;
    };
    BootOptions options;
    options.switches.offline = offline;
    BootFlow flow(config, options, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);
    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 200);
    outcome.calls = calls;
    outcome.available = ctx->online_available;
    outcome.reached_title = ctx->phase == BootPhase::Title && ctx->title_reached;
    for (const BootTraceEntry& entry : ctx->trace) {
        if (entry.action == "online_init") {
            outcome.init_detail = entry.detail;
        }
    }
    return outcome;
}

} // namespace

// ---------------------------------------------------------------------------
// Static tables, parsing, names and configuration
// ---------------------------------------------------------------------------

DG_TEST(language_table_matches_b15_supported_languages) {
    const auto& languages = supported_languages();
    DG_CHECK_EQ(languages.size(), std::size_t{15});
    const std::vector<std::string> expected_codes = {
        "en",   "ja",      "zh-Hans", "zh-Hant", "ko",
        "ru",   "fr",      "de",      "es-ES",   "es-419",
        "it",   "pt-BR",   "pl",      "tr",      "th",
    };
    for (std::size_t i = 0; i < languages.size(); ++i) {
        DG_CHECK_EQ(std::string(languages[i].code), expected_codes[i]);
        std::string expected_key = "SYS_05BTN_LNG_";
        const std::string suffix = std::to_string(i * 10);
        expected_key += suffix.size() == 1 ? "00" + suffix
                         : suffix.size() == 2 ? "0" + suffix
                                              : suffix;
        DG_CHECK_EQ(std::string(languages[i].display_key), expected_key);
    }
    DG_CHECK_EQ(default_languages().size(), std::size_t{15});
    const BootLanguage* en = find_language("EN");
    DG_CHECK(en != nullptr);
    if (en != nullptr) {
        DG_CHECK_EQ(std::string(en->code), std::string("en"));
    }
    const BootLanguage* hans = find_language("zh-hans");
    DG_CHECK(hans != nullptr);
    if (hans != nullptr) {
        DG_CHECK_EQ(std::string(hans->code), std::string("zh-Hans"));
    }
    DG_CHECK(find_language("xx") == nullptr);
    DG_CHECK(find_language("") == nullptr);
    DG_CHECK_EQ(language_index("en"), 0);
    DG_CHECK_EQ(language_index("JA"), 1);
    DG_CHECK_EQ(language_index("zh-Hant"), 3);
    DG_CHECK_EQ(language_index("th"), 14);
    DG_CHECK_EQ(language_index("unknown"), -1);
}

DG_TEST(logo_variant_mapping_and_names) {
    DG_CHECK_EQ(std::string(logo_variant_name(LogoVariant::EN)), std::string("EN"));
    DG_CHECK_EQ(std::string(logo_variant_name(LogoVariant::JP)), std::string("JP"));
    DG_CHECK_EQ(std::string(logo_variant_name(LogoVariant::SC)), std::string("SC"));
    DG_CHECK(logo_variant_for_language("ja") == LogoVariant::JP);
    DG_CHECK(logo_variant_for_language("JA") == LogoVariant::JP);
    DG_CHECK(logo_variant_for_language("zh-Hans") == LogoVariant::SC);
    DG_CHECK(logo_variant_for_language("ZH-HANS") == LogoVariant::SC);
    DG_CHECK(logo_variant_for_language("zh-Hant") == LogoVariant::EN);
    DG_CHECK(logo_variant_for_language("zh") == LogoVariant::EN);
    DG_CHECK(logo_variant_for_language("jp") == LogoVariant::EN);
    DG_CHECK(logo_variant_for_language("zh-hans-CN") == LogoVariant::EN);
    DG_CHECK(logo_variant_for_language("ja-JP") == LogoVariant::EN);
    DG_CHECK(logo_variant_for_language("en") == LogoVariant::EN);
    DG_CHECK(logo_variant_for_language("fr") == LogoVariant::EN);
    DG_CHECK(logo_variant_for_language("unknown") == LogoVariant::EN);
    DG_CHECK(logo_variant_for_language("") == LogoVariant::EN);
}

DG_TEST(boot_switch_parsing) {
    const BootSwitches defaults = parse_boot_switches({});
    DG_CHECK(!defaults.skip_splash);
    DG_CHECK(!defaults.replay_boot_flow);
    DG_CHECK(defaults.offline);

    const BootSwitches no_splash = parse_boot_switches({"drunken_goddess", "-NOSPLASH"});
    DG_CHECK(no_splash.skip_splash);
    DG_CHECK(!no_splash.replay_boot_flow);
    DG_CHECK(no_splash.offline);

    const BootSwitches mixed =
        parse_boot_switches({"--skip-splash", "-NoEOS", "-ReplayBootFlow", "-nullrhi"});
    DG_CHECK(mixed.skip_splash);
    DG_CHECK(mixed.offline);
    DG_CHECK(mixed.replay_boot_flow);

    const BootSwitches dashed =
        parse_boot_switches({"-no-splash", "--replay-boot-flow", "-no-eos"});
    DG_CHECK(dashed.skip_splash);
    DG_CHECK(dashed.replay_boot_flow);
    DG_CHECK(dashed.offline);

    const BootSwitches ignored =
        parse_boot_switches({"NOSPLASH", "-NoSplash=1", "--unknown", ""});
    DG_CHECK(!ignored.skip_splash);
    DG_CHECK(!ignored.replay_boot_flow);
    DG_CHECK(ignored.offline);
}

DG_TEST(default_config_matches_b15_b18_evidence_and_validates) {
    const BootConfig config = BootConfig::game_defaults();
    DG_CHECK_EQ(config.boot_map, std::string("/Game/Bacchus/Maps/Boot.Boot"));
    DG_CHECK_EQ(config.title_map, std::string("/Game/Bacchus/Maps/Boot.Boot"));
    DG_CHECK_EQ(config.main_game_map,
                std::string("/Game/Bacchus/Maps/Sandbox/MainGame/"
                            "LV_Sandbox_MainGame.LV_Sandbox_MainGame"));
    DG_CHECK_EQ(config.default_language, std::string("en"));
    DG_CHECK_EQ(config.notice_text_table, std::string("DA_LocalizeTextData_UI"));
    DG_CHECK_EQ(config.notice_heading_key, std::string("SYS_ATTENTION_010"));
    DG_CHECK_EQ(config.notice_body_key, std::string("SYS_ATTENTION_020"));
    DG_CHECK_EQ(config.timing.logo_fallback_duration_seconds, 40.541667);
    const BootNoticeTimelineEvidence& timeline = config.confirmed_notice_timeline;
    DG_CHECK_EQ(timeline.fam_clip_seconds, 1.0);
    DG_CHECK_EQ(timeline.ticks_per_second, 60000);
    DG_CHECK_EQ(timeline.fade_in_end_ticks, 30000);
    DG_CHECK_EQ(timeline.hold_end_ticks, 300000);
    DG_CHECK_EQ(timeline.playback_range_end_exclusive_ticks, 330001);
    DG_CHECK_EQ(timeline.fade_in_seconds, 0.5);
    DG_CHECK_EQ(timeline.hold_seconds, 4.5);
    DG_CHECK_EQ(timeline.fade_out_seconds, 0.5);
    DG_CHECK_EQ(timeline.total_seconds, 5.5);
    DG_CHECK_EQ(config.logo_movie_en, std::string("Movie/Logo/T_PRERENDER_OP_EN.mp4"));
    DG_CHECK_EQ(config.logo_movie_jp, std::string("Movie/Logo/T_PRERENDER_OP_JP.mp4"));
    DG_CHECK_EQ(config.logo_movie_sc, std::string("Movie/Logo/T_PRERENDER_OP_SC.mp4"));
    DG_CHECK(config.show_splash); // observed original p49/a34: Alliance Arts splash runs
    DG_CHECK(config.splash_skippable);
    DG_CHECK(!config.notice_auto_advance); // original Legal Notice waits for ENTER
    DG_CHECK_EQ(config.timing.splash_lead_in_seconds, 4.0);
    DG_CHECK_EQ(config.timing.splash_seconds, 11.5);
    DG_CHECK_EQ(config.timing.min_input_seconds, 0.50);
    DG_CHECK_EQ(config.timing.min_loading_seconds, 0.05);
    DG_CHECK_EQ(config.timing.load_timeout_seconds, 10.0);
    DG_CHECK_EQ(config.languages.size(), std::size_t{15});
    DG_CHECK_EQ(config.required_assets.size(), std::size_t{12});
    const std::vector<std::string> expected_assets = {
        "Boot.umap",          "BP_GameMode_Boot",      "BP_PlayerController_Boot",
        "WB_Boot",            "WB_LanguageSelect",     "WB_Title",
        "WB_Title_Logo",      "WB_Setting",            "CS_Title_NewGame",
        "CS_Title_Continue",  "CS_Title_Settings",     "CS_Title_Exit",
    };
    DG_CHECK(config.required_assets == expected_assets);

    std::string error;
    DG_CHECK(validate_boot_config(config, &error));
    DG_CHECK(error.empty());

    auto expect_invalid = [](BootConfig mutated) {
        std::string message;
        const bool ok = validate_boot_config(mutated, &message);
        DG_CHECK(!ok);
        DG_CHECK(!message.empty());
    };

    {
        BootConfig c = config;
        c.boot_map.clear();
        expect_invalid(c);
    }
    {
        BootConfig c = config;
        c.main_game_map.clear();
        expect_invalid(c);
    }
    {
        BootConfig c = config;
        c.required_assets.clear();
        expect_invalid(c);
    }
    {
        BootConfig c = config;
        c.required_assets.push_back(c.required_assets.front());
        expect_invalid(c);
    }
    {
        BootConfig c = config;
        c.languages.pop_back();
        expect_invalid(c);
    }
    {
        BootConfig c = config;
        c.languages[1].code = c.languages[0].code;
        expect_invalid(c);
    }
    {
        BootConfig c = config;
        c.languages[1].display_key = c.languages[0].display_key;
        expect_invalid(c);
    }
    {
        BootConfig c = config;
        c.default_language = "xx";
        expect_invalid(c);
    }
    {
        BootConfig c = config;
        c.logo_movie_jp.clear();
        expect_invalid(c);
    }
    {
        BootConfig c = config;
        c.timing.load_timeout_seconds = 0.0;
        expect_invalid(c);
    }
    {
        BootConfig c = config;
        c.timing.min_loading_seconds = 2.0;
        c.timing.load_timeout_seconds = 1.0;
        expect_invalid(c);
    }
    {
        BootConfig c = config;
        c.timing.fade_in_seconds = 5.0; // > hold_seconds 4.5
        expect_invalid(c);
    }
    {
        BootConfig c = config;
        c.timing.splash_lead_in_seconds = -0.1;
        expect_invalid(c);
    }
    {
        BootConfig c = config;
        c.timing.splash_seconds = -1.0;
        expect_invalid(c);
    }
    {
        BootConfig c = config;
        c.timing.hold_seconds = 10.0;
        expect_invalid(c);
    }
    {
        BootConfig c = config;
        c.timing.min_input_seconds = 10.0;
        expect_invalid(c);
    }
    {
        BootConfig c = config;
        c.timing.logo_fallback_duration_seconds = 0.0;
        expect_invalid(c);
    }
    {
        BootConfig c = config;
        c.notice_text_table.clear();
        expect_invalid(c);
    }
    {
        BootConfig c = config;
        c.notice_heading_key.clear();
        expect_invalid(c);
    }
    {
        BootConfig c = config;
        c.notice_body_key.clear();
        expect_invalid(c);
    }
}

DG_TEST(names_and_title_menu_order) {
    DG_CHECK_EQ(std::string(phase_name(BootPhase::Checks)), std::string("Checks"));
    DG_CHECK_EQ(std::string(phase_name(BootPhase::Splash)), std::string("Splash"));
    DG_CHECK_EQ(std::string(phase_name(BootPhase::Loading)), std::string("Loading"));
    DG_CHECK_EQ(std::string(phase_name(BootPhase::Notice)), std::string("Notice"));
    DG_CHECK_EQ(std::string(phase_name(BootPhase::Logo)), std::string("Logo"));
    DG_CHECK_EQ(std::string(phase_name(BootPhase::LanguageSelect)),
                std::string("LanguageSelect"));
    DG_CHECK_EQ(std::string(phase_name(BootPhase::Title)), std::string("Title"));
    DG_CHECK_EQ(std::string(phase_name(BootPhase::Error)), std::string("Error"));
    DG_CHECK_EQ(std::string(phase_name(BootPhase::None)), std::string("None"));

    DG_CHECK_EQ(std::string(title_action_name(TitleAction::NewGame)), std::string("NewGame"));
    DG_CHECK_EQ(std::string(title_action_name(TitleAction::Continue)), std::string("Continue"));
    DG_CHECK_EQ(std::string(title_action_name(TitleAction::Settings)), std::string("Settings"));
    DG_CHECK_EQ(std::string(title_action_name(TitleAction::Exit)), std::string("Exit"));
    const auto& items = title_menu_items();
    DG_CHECK_EQ(items.size(), std::size_t{4});
    DG_CHECK(items[0] == TitleAction::NewGame);
    DG_CHECK(items[1] == TitleAction::Continue);
    DG_CHECK(items[2] == TitleAction::Settings);
    DG_CHECK(items[3] == TitleAction::Exit);

    DG_CHECK_EQ(std::string(boot_error_code_name(BootErrorCode::MissingDependency)),
                std::string("MissingDependency"));
    DG_CHECK_EQ(std::string(boot_error_code_name(BootErrorCode::AssetLoadTimeout)),
                std::string("AssetLoadTimeout"));
    DG_CHECK_EQ(std::string(boot_error_code_name(BootErrorCode::MediaPlaybackFailed)),
                std::string("MediaPlaybackFailed"));
    DG_CHECK_EQ(std::string(boot_error_code_name(BootErrorCode::None)), std::string("None"));
}

// ---------------------------------------------------------------------------
// Deterministic adapters
// ---------------------------------------------------------------------------

DG_TEST(memory_asset_source_semantics) {
    MemoryBootAssetSource source({"a", "b"});
    DG_CHECK(source.has_asset("a"));
    DG_CHECK(source.has_asset("b"));
    DG_CHECK(!source.has_asset("c"));
    DG_CHECK(!source.is_loaded("a"));
    DG_CHECK_EQ(source.begin_load_calls("a"), 0);

    std::string error;
    DG_CHECK(source.begin_load("a", &error));
    DG_CHECK(source.is_loaded("a"));
    DG_CHECK_EQ(source.begin_load_calls("a"), 1);
    DG_CHECK(!source.has_asset("c"));
    DG_CHECK(!source.begin_load("c", &error));
    DG_CHECK(!error.empty());

    source.set_pending_polls("b", 2);
    DG_CHECK(source.begin_load("b", &error));
    DG_CHECK(!source.is_loaded("b"));
    source.poll(0.1);
    DG_CHECK(!source.is_loaded("b"));
    DG_CHECK_EQ(source.poll_calls(), 1);
    source.poll(0.1);
    DG_CHECK(source.is_loaded("b"));
    DG_CHECK_EQ(source.poll_calls(), 2);

    source.remove_asset("a");
    DG_CHECK(!source.has_asset("a"));
    DG_CHECK(!source.is_loaded("a"));

    MemoryBootAssetSource failing;
    failing.set_begin_load_failure("x", "boom");
    DG_CHECK(failing.has_asset("x"));
    error.clear();
    DG_CHECK(!failing.begin_load("x", &error));
    DG_CHECK_EQ(error, std::string("boom"));
    DG_CHECK_EQ(failing.begin_load_calls("x"), 1);
}

DG_TEST(memory_save_store_and_synthetic_media_semantics) {
    MemoryBootSaveStore store;
    BootSaveLoadResult loaded = store.load();
    DG_CHECK(loaded.status == BootSaveStatus::NotFound);
    DG_CHECK_EQ(store.load_calls(), 1);
    DG_CHECK_EQ(store.save_calls(), 0);

    BootSystemData data;
    data.has_played_boot_flow = true;
    data.has_saved_language = true;
    data.language_code = "ja";
    data.has_game_save = true;
    DG_CHECK(store.save(data, nullptr));
    DG_CHECK_EQ(store.save_calls(), 1);
    DG_CHECK(store.stored_data().has_played_boot_flow);
    DG_CHECK_EQ(store.stored_data().language_code, std::string("ja"));
    loaded = store.load();
    DG_CHECK(loaded.status == BootSaveStatus::Ok);
    DG_CHECK(loaded.data.has_saved_language);
    DG_CHECK_EQ(loaded.data.language_code, std::string("ja"));
    DG_CHECK_EQ(store.load_calls(), 2);

    store.set_fail_saves(true, "disk full");
    BootSystemData other;
    other.language_code = "fr";
    std::string error;
    DG_CHECK(!store.save(other, &error));
    DG_CHECK_EQ(error, std::string("disk full"));
    DG_CHECK_EQ(store.stored_data().language_code, std::string("ja"));
    store.set_fail_saves(false);

    store.set_status(BootSaveStatus::Corrupt, "bad checksum");
    loaded = store.load();
    DG_CHECK(loaded.status == BootSaveStatus::Corrupt);
    DG_CHECK_EQ(loaded.error, std::string("bad checksum"));
    store.set_data(other);
    loaded = store.load();
    DG_CHECK(loaded.status == BootSaveStatus::Ok);
    DG_CHECK_EQ(loaded.data.language_code, std::string("fr"));

    SyntheticBootMediaPlayer media;
    DG_CHECK_EQ(media.status(), BootMediaStatus::Stopped);
    DG_CHECK(media.play("u1", 1.0, &error));
    DG_CHECK_EQ(media.play_calls(), 1);
    DG_CHECK(media.status() == BootMediaStatus::Playing);
    DG_CHECK_EQ(media.duration_seconds(), 1.0);
    DG_CHECK_EQ(media.current_uri(), std::string("u1"));
    DG_CHECK(media.update(0.4, &error) == BootMediaStatus::Playing);
    DG_CHECK_NEAR(media.elapsed_seconds(), 0.4, 1e-9);
    DG_CHECK(media.update(0.6, &error) == BootMediaStatus::Finished);
    DG_CHECK_NEAR(media.elapsed_seconds(), 1.0, 1e-9);
    media.stop();
    DG_CHECK_EQ(media.stop_calls(), 1);
    DG_CHECK(media.status() == BootMediaStatus::Stopped);

    media.set_duration_override(0.1);
    DG_CHECK(media.play("u2", 2.0, &error));
    DG_CHECK_EQ(media.duration_seconds(), 0.1);
    DG_CHECK(media.update(0.05, &error) == BootMediaStatus::Playing);
    DG_CHECK(media.update(0.05, &error) == BootMediaStatus::Finished);

    media.set_failure(true, "decoder down");
    DG_CHECK(!media.play("u3", 1.0, &error));
    DG_CHECK_EQ(error, std::string("decoder down"));
    DG_CHECK(media.status() == BootMediaStatus::Failed);
    error.clear();
    DG_CHECK(media.update(0.016, &error) == BootMediaStatus::Failed);
    DG_CHECK_EQ(error, std::string("decoder down"));
    media.set_failure(false);

    media.fail_next_play("one shot");
    error.clear();
    DG_CHECK(!media.play("u4", 1.0, &error));
    DG_CHECK_EQ(error, std::string("one shot"));
    media.set_duration_override(0.0);
    DG_CHECK(media.play("u5", 0.0, &error));
    DG_CHECK(media.status() == BootMediaStatus::Finished);
}

DG_TEST(trace_format_hash_and_sequence) {
    BootContext ctx;
    DG_CHECK_EQ(BootFlow::format_trace(ctx.trace), std::string(""));
    ctx.record("a", "s1", 1);
    ctx.record("b", "s2", 2, "detail");
    DG_CHECK_EQ(ctx.trace.size(), std::size_t{2});
    DG_CHECK_EQ(ctx.trace[0].sequence, std::uint64_t{1});
    DG_CHECK_EQ(ctx.trace[1].sequence, std::uint64_t{2});
    DG_CHECK_EQ(BootFlow::format_trace(ctx.trace),
                std::string("1|1|a|s1\n2|2|b|s2|detail"));
    const std::string hash1 = BootFlow::hash_trace(ctx.trace);
    DG_CHECK_EQ(hash1.size(), std::size_t{16});
    DG_CHECK_EQ(hash1, BootFlow::hash_trace(ctx.trace));
    ctx.record("c", "s3", 3);
    const std::string hash2 = BootFlow::hash_trace(ctx.trace);
    DG_CHECK_EQ(hash2.size(), std::size_t{16});
    DG_CHECK(hash1 != hash2);
}

// ---------------------------------------------------------------------------
// Full first run, subsequent runs and gating
// ---------------------------------------------------------------------------

DG_TEST(first_run_full_sequence_and_saves) {
    BootConfig config = fast_config();
    Rig rig = make_rig(config);
    BootOptions options;
    BootFlow flow(config, options, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    // Observed original p49/a34 fresh order: boot_checks -> loading ->
    // language_select (first visible screen) -> boot_notice -> splash ->
    // boot_logo -> title.
    const int to_language = run_until(
        machine, [&ctx]() { return ctx->phase == BootPhase::LanguageSelect; }, 200);
    DG_CHECK_EQ(to_language, 3);
    DG_CHECK_EQ(std::string(machine.top_name()), std::string("language_select"));
    DG_CHECK(machine.stack_names() == std::vector<std::string>{"language_select"});
    DG_CHECK_EQ(entered_states_joined(*ctx),
                std::string("boot_checks,loading,language_select"));
    DG_CHECK_EQ(ctx->assets_loaded, std::size_t{12});
    DG_CHECK_EQ(ctx->assets_total, std::size_t{12});
    DG_CHECK_EQ(rig.assets->poll_calls(), 3);
    DG_CHECK_EQ(rig.assets->begin_load_calls("Boot.umap"), 1);
    DG_CHECK_EQ(rig.assets->begin_load_calls("WB_Title"), 1);
    DG_CHECK(ctx->should_play_boot_flow);
    DG_CHECK(ctx->needs_language_select);
    DG_CHECK(!ctx->boot_flow_persisted);
    DG_CHECK(ctx->save_recovered == false);
    DG_CHECK(!ctx->system_data.has_played_boot_flow);
    DG_CHECK(!ctx->system_data.has_saved_language);
    DG_CHECK_EQ(rig.save->load_calls(), 1);
    DG_CHECK_EQ(rig.save->save_calls(), 0);
    DG_CHECK_EQ(ctx->save_writes, std::uint64_t{0});
    DG_CHECK(!rig.save->stored_data().has_played_boot_flow);
    DG_CHECK(!rig.save->stored_data().has_saved_language);
    DG_CHECK_EQ(rig.media->play_calls(), 0);
    DG_CHECK_EQ(ctx->active_language_code, std::string("en"));
    DG_CHECK_EQ(ctx->selected_language_index, 0);
    DG_CHECK_EQ(ctx->notice_skips, std::uint64_t{0});
    DG_CHECK_EQ(ctx->splash_skips, std::uint64_t{0});
    DG_CHECK_EQ(ctx->logo_skips, std::uint64_t{0});
    DG_CHECK_EQ(ctx->ignored_inputs, std::uint64_t{0});
    DG_CHECK(has_trace(*ctx, "gate", "boot_checks",
                       "boot_flow=play language_select=show splash=show"));
    DG_CHECK(has_trace(*ctx, "highlight", "language_select", "en"));

    // Confirm language: saves language, then Legal Notice (manual ENTER only).
    send_event(machine, boot_events::kConfirm);
    DG_CHECK(ctx->phase == BootPhase::Notice);
    DG_CHECK_EQ(std::string(machine.top_name()), std::string("boot_notice"));
    DG_CHECK_EQ(entered_states_joined(*ctx),
                std::string("boot_checks,loading,language_select,boot_notice"));
    DG_CHECK_EQ(rig.save->save_calls(), 1);
    DG_CHECK_EQ(ctx->save_writes, std::uint64_t{1});
    DG_CHECK(rig.save->stored_data().has_saved_language);
    DG_CHECK(!rig.save->stored_data().has_played_boot_flow);
    DG_CHECK(!ctx->boot_flow_persisted);
    DG_CHECK_EQ(rig.media->play_calls(), 0);
    DG_CHECK(has_trace(*ctx, "language_selected", "language_select", "en"));
    DG_CHECK(has_trace(*ctx, "notice_text", "boot_notice",
                       "table=DA_LocalizeTextData_UI heading=SYS_ATTENTION_010 "
                       "body=SYS_ATTENTION_020"));
    DG_CHECK(has_trace(*ctx, "auto_advance", "boot_notice", "off"));

    // Legal Notice waits for ENTER; confirm after the min-input gate.
    run_until(machine,
              [&ctx, &config]() {
                  return ctx->phase == BootPhase::Notice &&
                         ctx->phase_elapsed + kEps >= config.timing.min_input_seconds;
              },
              50);
    DG_CHECK(ctx->phase == BootPhase::Notice);
    send_event(machine, boot_events::kConfirm);
    DG_CHECK(ctx->phase == BootPhase::Splash);
    DG_CHECK_EQ(std::string(machine.top_name()), std::string("splash"));
    DG_CHECK_EQ(ctx->notice_skips, std::uint64_t{1});
    DG_CHECK(!has_trace(*ctx, "advance", "boot_notice", "hold_time"));
    DG_CHECK(has_trace(*ctx, "skip", "boot_notice", "input"));

    // Splash ignores input during the dark lead-in, then Confirm skips it.
    send_event(machine, boot_events::kConfirm);
    DG_CHECK(ctx->phase == BootPhase::Splash);
    DG_CHECK_EQ(ctx->ignored_inputs, std::uint64_t{1});
    DG_CHECK(has_trace(*ctx, "ignored", "splash", "before_lead_in"));
    run_until(machine,
              [&ctx, &config]() {
                  return ctx->phase == BootPhase::Splash &&
                         ctx->phase_elapsed + kEps >= config.timing.splash_lead_in_seconds;
              },
              50);
    send_event(machine, boot_events::kConfirm);
    DG_CHECK(ctx->phase == BootPhase::Logo);
    DG_CHECK_EQ(ctx->splash_skips, std::uint64_t{1});
    DG_CHECK(ctx->splash_completed);
    DG_CHECK(has_trace(*ctx, "skip", "splash", "input"));
    DG_CHECK_EQ(rig.media->play_calls(), 1);
    DG_CHECK_EQ(ctx->logo_uri, config.logo_movie_en);
    DG_CHECK(ctx->logo_variant == LogoVariant::EN);
    DG_CHECK(rig.media->status() == BootMediaStatus::Playing);

    // Logo runs to media_finished; completion persists has_played_boot_flow.
    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 200);
    DG_CHECK(ctx->phase == BootPhase::Title);
    DG_CHECK_EQ(std::string(machine.top_name()), std::string("title"));
    DG_CHECK_EQ(entered_states_joined(*ctx),
                std::string("boot_checks,loading,language_select,boot_notice,"
                            "splash,boot_logo,title"));
    DG_CHECK(ctx->title_reached);
    DG_CHECK(!ctx->title_continue_enabled);
    DG_CHECK(ctx->title_selected_action == TitleAction::NewGame);
    DG_CHECK(!ctx->has_title_action);
    DG_CHECK_EQ(ctx->active_language_code, std::string("en"));
    DG_CHECK(!ctx->needs_language_select);
    DG_CHECK(ctx->logo_completed);
    DG_CHECK(ctx->boot_flow_persisted);
    DG_CHECK_EQ(ctx->save_writes, std::uint64_t{2});
    DG_CHECK_EQ(rig.save->save_calls(), 2);
    DG_CHECK(rig.save->stored_data().has_played_boot_flow);
    DG_CHECK(rig.save->stored_data().has_saved_language);
    DG_CHECK_EQ(rig.save->stored_data().language_code, std::string("en"));
    DG_CHECK(rig.media->status() == BootMediaStatus::Finished);
    DG_CHECK_EQ(rig.media->stop_calls(), 0);
    DG_CHECK(has_trace(*ctx, "play_media", "boot_logo", "variant=EN"));
    DG_CHECK(has_trace(*ctx, "logo_finished", "boot_logo"));
    DG_CHECK(has_trace(*ctx, "complete_flow", "boot_logo", "media_finished"));
    DG_CHECK(has_trace(*ctx, "save", "boot_logo", "has_played_boot_flow=1"));
    DG_CHECK(has_trace(*ctx, "title_ready", "title", "language=en continue=disabled"));
}

DG_TEST(subsequent_run_goes_straight_to_title_with_saved_language) {
    BootConfig config = fast_config();
    auto store = std::make_shared<MemoryBootSaveStore>(played_data(true, "ja"));
    Rig rig = make_rig(config, store);
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    const int steps = run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 50);
    DG_CHECK_EQ(steps, 3);
    DG_CHECK_EQ(entered_states_joined(*ctx), std::string("boot_checks,loading,title"));
    DG_CHECK(ctx->title_reached);
    DG_CHECK(ctx->title_continue_enabled);
    DG_CHECK_EQ(ctx->active_language_code, std::string("ja"));
    DG_CHECK_EQ(ctx->selected_language_index, 1);
    DG_CHECK(ctx->logo_variant == LogoVariant::JP);
    DG_CHECK(ctx->logo_uri.empty());
    DG_CHECK(!ctx->should_play_boot_flow);
    DG_CHECK(!ctx->needs_language_select);
    DG_CHECK(ctx->system_data.has_played_boot_flow);
    DG_CHECK(ctx->system_data.has_saved_language);
    DG_CHECK_EQ(ctx->save_writes, std::uint64_t{0});
    DG_CHECK_EQ(rig.save->save_calls(), 0);
    DG_CHECK_EQ(rig.media->play_calls(), 0);
    DG_CHECK(has_trace(*ctx, "gate", "boot_checks",
                       "boot_flow=skip language_select=skip splash=show"));
    DG_CHECK(has_trace(*ctx, "title_ready", "title", "language=ja continue=enabled"));
}

DG_TEST(replay_switch_replays_logo_without_language_picker) {
    BootConfig config = fast_config();
    auto store = std::make_shared<MemoryBootSaveStore>(played_data(false, "fr"));
    Rig rig = make_rig(config, store);
    BootOptions options;
    options.switches.replay_boot_flow = true;
    BootFlow flow(config, options, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    pass_notice(machine, ctx, config);
    DG_CHECK(ctx->phase == BootPhase::Splash);
    pass_splash(machine, ctx, config);
    DG_CHECK(ctx->phase == BootPhase::Logo);
    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 200);
    DG_CHECK(ctx->phase == BootPhase::Title);
    DG_CHECK_EQ(entered_states_joined(*ctx),
                std::string("boot_checks,loading,boot_notice,splash,boot_logo,title"));
    DG_CHECK(ctx->should_play_boot_flow);
    DG_CHECK(!ctx->needs_language_select);
    DG_CHECK_EQ(ctx->active_language_code, std::string("fr"));
    DG_CHECK_EQ(ctx->selected_language_index, 6);
    DG_CHECK(ctx->logo_variant == LogoVariant::EN);
    DG_CHECK_EQ(ctx->logo_uri, config.logo_movie_en);
    DG_CHECK_EQ(rig.media->play_calls(), 1);
    DG_CHECK_EQ(rig.save->save_calls(), 1);
    DG_CHECK(rig.save->stored_data().has_played_boot_flow);
    DG_CHECK_EQ(rig.save->stored_data().language_code, std::string("fr"));
}

DG_TEST(played_flag_without_saved_language_runs_language_picker_only) {
    BootConfig config = fast_config();
    BootSystemData stored;
    stored.has_played_boot_flow = true;
    stored.has_saved_language = false;
    auto store = std::make_shared<MemoryBootSaveStore>(stored);
    Rig rig = make_rig(config, store);
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::LanguageSelect; }, 50);
    DG_CHECK(ctx->phase == BootPhase::LanguageSelect);
    DG_CHECK_EQ(entered_states_joined(*ctx), std::string("boot_checks,loading,language_select"));
    DG_CHECK(!ctx->should_play_boot_flow);
    DG_CHECK(ctx->needs_language_select);
    DG_CHECK_EQ(rig.media->play_calls(), 0);
    DG_CHECK_EQ(rig.save->save_calls(), 0);
    send_event(machine, boot_events::kConfirm);
    DG_CHECK(ctx->phase == BootPhase::Title);
    DG_CHECK_EQ(rig.save->save_calls(), 1);
    DG_CHECK(rig.save->stored_data().has_played_boot_flow);
    DG_CHECK(rig.save->stored_data().has_saved_language);
    DG_CHECK_EQ(rig.save->stored_data().language_code, std::string("en"));
}

DG_TEST(saved_language_unsupported_shows_picker_with_system_seed) {
    BootConfig config = fast_config();
    auto store = std::make_shared<MemoryBootSaveStore>(played_data(false, "xx-YY"));
    Rig rig = make_rig(config, store);
    BootOptions options;
    options.system_language_code = "zh-Hans";
    BootFlow flow(config, options, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::LanguageSelect; }, 50);
    DG_CHECK(ctx->phase == BootPhase::LanguageSelect);
    DG_CHECK(ctx->needs_language_select);
    DG_CHECK(!ctx->system_data.has_saved_language);
    DG_CHECK_EQ(ctx->active_language_code, std::string("zh-Hans"));
    DG_CHECK_EQ(ctx->selected_language_index, 2);
    DG_CHECK(ctx->logo_variant == LogoVariant::SC);
    send_event(machine, boot_events::kConfirm);
    DG_CHECK(ctx->phase == BootPhase::Title);
    DG_CHECK_EQ(ctx->active_language_code, std::string("zh-Hans"));
    DG_CHECK_EQ(rig.save->stored_data().language_code, std::string("zh-Hans"));
}

DG_TEST(saved_language_zh_hans_plays_sc_logo_and_skips_picker) {
    BootConfig config = fast_config();
    BootSystemData stored;
    stored.has_played_boot_flow = false;
    stored.has_saved_language = true;
    stored.language_code = "zh-Hans";
    auto store = std::make_shared<MemoryBootSaveStore>(stored);
    Rig rig = make_rig(config, store);
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    pass_notice(machine, ctx, config);
    DG_CHECK(ctx->phase == BootPhase::Splash);
    pass_splash(machine, ctx, config);
    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 200);
    DG_CHECK(ctx->phase == BootPhase::Title);
    DG_CHECK_EQ(entered_states_joined(*ctx),
                std::string("boot_checks,loading,boot_notice,splash,boot_logo,title"));
    DG_CHECK(ctx->needs_language_select == false);
    DG_CHECK(ctx->logo_variant == LogoVariant::SC);
    DG_CHECK_EQ(ctx->logo_uri, config.logo_movie_sc);
    DG_CHECK_EQ(rig.media->current_uri(), config.logo_movie_sc);
    DG_CHECK_EQ(ctx->active_language_code, std::string("zh-Hans"));
    DG_CHECK(rig.save->stored_data().has_played_boot_flow);
    DG_CHECK_EQ(rig.save->stored_data().language_code, std::string("zh-Hans"));
    DG_CHECK_EQ(ctx->save_writes, std::uint64_t{1});
}

DG_TEST(saved_zh_hant_language_falls_back_to_en_logo) {
    BootConfig config = fast_config();
    BootSystemData stored;
    stored.has_played_boot_flow = false;
    stored.has_saved_language = true;
    stored.language_code = "zh-Hant";
    auto store = std::make_shared<MemoryBootSaveStore>(stored);
    Rig rig = make_rig(config, store);
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    pass_notice(machine, ctx, config);
    DG_CHECK(ctx->phase == BootPhase::Splash);
    pass_splash(machine, ctx, config);
    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 200);
    DG_CHECK(ctx->phase == BootPhase::Title);
    DG_CHECK_EQ(entered_states_joined(*ctx),
                std::string("boot_checks,loading,boot_notice,splash,boot_logo,title"));
    DG_CHECK(ctx->needs_language_select == false);
    DG_CHECK(ctx->logo_variant == LogoVariant::EN);
    DG_CHECK_EQ(ctx->logo_uri, config.logo_movie_en);
    DG_CHECK_EQ(rig.media->current_uri(), config.logo_movie_en);
    DG_CHECK(has_trace(*ctx, "play_media", "boot_logo", "variant=EN"));
    DG_CHECK_EQ(ctx->active_language_code, std::string("zh-Hant"));
    DG_CHECK(rig.save->stored_data().has_played_boot_flow);
    DG_CHECK_EQ(rig.save->stored_data().language_code, std::string("zh-Hant"));
    DG_CHECK_EQ(ctx->save_writes, std::uint64_t{1});
}

DG_TEST(system_language_seeds_first_run_highlight_and_jp_logo) {
    BootConfig config = fast_config();
    Rig rig = make_rig(config);
    BootOptions options;
    options.system_language_code = "ja";
    BootFlow flow(config, options, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::LanguageSelect; }, 200);
    DG_CHECK(ctx->phase == BootPhase::LanguageSelect);
    DG_CHECK(ctx->needs_language_select);
    DG_CHECK_EQ(ctx->selected_language_index, 1);
    DG_CHECK_EQ(ctx->active_language_code, std::string("ja"));
    DG_CHECK(ctx->logo_variant == LogoVariant::JP);
    DG_CHECK(ctx->logo_uri.empty()); // logo plays only after notice + splash
    DG_CHECK_EQ(rig.media->play_calls(), 0);
    send_event(machine, boot_events::kConfirm);
    DG_CHECK(ctx->phase == BootPhase::Notice);
    DG_CHECK_EQ(rig.save->stored_data().language_code, std::string("ja"));
    pass_notice(machine, ctx, config);
    pass_splash(machine, ctx, config);
    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 200);
    DG_CHECK(ctx->phase == BootPhase::Title);
    DG_CHECK_EQ(ctx->logo_uri, config.logo_movie_jp);
    DG_CHECK_EQ(rig.media->current_uri(), config.logo_movie_jp);
    DG_CHECK(has_trace(*ctx, "play_media", "boot_logo", "variant=JP"));
}

DG_TEST(default_language_used_when_system_language_unsupported) {
    BootConfig config = fast_config();
    config.default_language = "fr";
    Rig rig = make_rig(config);
    BootOptions options;
    options.system_language_code = "xx-YY";
    BootFlow flow(config, options, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::LanguageSelect; }, 200);
    DG_CHECK(ctx->phase == BootPhase::LanguageSelect);
    DG_CHECK_EQ(ctx->selected_language_index, 6);
    DG_CHECK_EQ(ctx->active_language_code, std::string("fr"));
    DG_CHECK(ctx->logo_variant == LogoVariant::EN);
    DG_CHECK(ctx->logo_uri.empty());
    send_event(machine, boot_events::kConfirm);
    pass_notice(machine, ctx, config);
    pass_splash(machine, ctx, config);
    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 200);
    DG_CHECK(ctx->phase == BootPhase::Title);
    DG_CHECK_EQ(ctx->logo_uri, config.logo_movie_en);
}

DG_TEST(phase_callback_and_notice_text_passthrough) {
    BootConfig config = fast_config();
    Rig rig = make_rig(config);
    std::vector<int> phases;
    rig.deps.callbacks.on_phase_entered = [&phases](BootContext& ctx) {
        phases.push_back(static_cast<int>(ctx.phase));
    };
    BootOptions options;
    options.notice_text = "Custom notice supplied by localization";
    BootFlow flow(config, options, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::LanguageSelect; }, 200);
    send_event(machine, boot_events::kConfirm);
    DG_CHECK(ctx->phase == BootPhase::Notice);
    pass_notice(machine, ctx, config);
    DG_CHECK(ctx->phase == BootPhase::Splash);
    pass_splash(machine, ctx, config);
    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 200);
    DG_CHECK(ctx->phase == BootPhase::Title);
    DG_CHECK_EQ(ctx->notice_text, std::string("Custom notice supplied by localization"));
    DG_CHECK_EQ(join_ints(phases),
                std::string("1,3,6,4,2,5,7"));
    // Checks, Loading, LanguageSelect, Notice, Splash, Logo, Title
    DG_CHECK(has_trace(*ctx, "notice_text", "boot_notice",
                       "text=Custom notice supplied by localization"));
}

DG_TEST(install_is_idempotent_and_trace_matches_hash) {
    BootConfig config = fast_config();
    auto store = std::make_shared<MemoryBootSaveStore>(played_data(false, "de"));
    Rig rig = make_rig(config, store);
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);
    flow.install(machine);
    DG_CHECK(flow.installed());
    DG_CHECK_EQ(machine.pending_transition_count(), std::size_t{1});
    DG_CHECK(flow.context() == ctx);

    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 50);
    DG_CHECK_EQ(machine.depth(), std::size_t{1});
    DG_CHECK_EQ(entered_states_joined(*ctx), std::string("boot_checks,loading,title"));
    DG_CHECK_EQ(flow.trace_hash(), BootFlow::hash_trace(ctx->trace));
    DG_CHECK_EQ(flow.trace_hash().size(), std::size_t{16});
}

DG_TEST(deterministic_repeat_and_hash_diff_on_input_change) {
    auto run_script = [](const BootOptions& options) {
        BootConfig config = fast_config();
        Rig rig = make_rig(config);
        BootFlow flow(config, options, std::move(rig.deps));
        auto ctx = flow.context();
        StateMachine machine;
        flow.install(machine);
        run_until(machine, [&ctx]() { return ctx->phase == BootPhase::LanguageSelect; }, 200);
        send_event(machine, boot_events::kNavigateDown);
        send_event(machine, boot_events::kConfirm);
        return std::make_pair(BootFlow::format_trace(ctx->trace), BootFlow::hash_trace(ctx->trace));
    };

    const auto first = run_script(BootOptions{});
    const auto second = run_script(BootOptions{});
    DG_CHECK_EQ(first.first, second.first);
    DG_CHECK_EQ(first.second, second.second);
    DG_CHECK_EQ(first.second.size(), std::size_t{16});

    BootOptions changed;
    changed.notice_text = "Different notice";
    const auto third = run_script(changed);
    DG_CHECK(first.first != third.first);
    DG_CHECK(first.second != third.second);
}

// ---------------------------------------------------------------------------
// Splash, loading, notice and logo timing/input gates
// ---------------------------------------------------------------------------

DG_TEST(optional_splash_times_out_and_skip_switch_bypasses_it) {
    BootConfig config = fast_config();
    config.show_splash = true;
    // Full boot flow with saved language (should_play_boot_flow=true):
    // Legal Notice confirmed -> splash runs its timed lead-in + white card ->
    // logo -> Title.
    {
        auto store = std::make_shared<MemoryBootSaveStore>(bootflow_data());
        Rig rig = make_rig(config, store);
        BootFlow flow(config, BootOptions{}, std::move(rig.deps));
        auto ctx = flow.context();
        StateMachine machine;
        flow.install(machine);
        pass_notice(machine, ctx, config);
        DG_CHECK(ctx->phase == BootPhase::Splash);
        pass_splash(machine, ctx, config, /*skip=*/false);
        DG_CHECK(ctx->phase == BootPhase::Logo);
        run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 100);
        DG_CHECK(ctx->phase == BootPhase::Title);
        DG_CHECK_EQ(entered_states_joined(*ctx),
                    std::string("boot_checks,loading,boot_notice,splash,boot_logo,title"));
        DG_CHECK(has_trace(*ctx, "advance", "splash", "splash_timeout"));
        DG_CHECK(has_trace(*ctx, "gate", "boot_checks", "splash=show"));
        DG_CHECK_EQ(ctx->splash_skips, std::uint64_t{0});
    }
    {
        auto store = std::make_shared<MemoryBootSaveStore>(bootflow_data());
        Rig rig = make_rig(config, store);
        BootOptions options;
        options.switches.skip_splash = true;
        BootFlow flow(config, options, std::move(rig.deps));
        auto ctx = flow.context();
        StateMachine machine;
        flow.install(machine);
        pass_notice(machine, ctx, config);
        DG_CHECK(ctx->phase == BootPhase::Logo);
        run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 100);
        DG_CHECK(ctx->phase == BootPhase::Title);
        DG_CHECK_EQ(entered_states_joined(*ctx),
                    std::string("boot_checks,loading,boot_notice,boot_logo,title"));
        DG_CHECK(has_trace(*ctx, "gate", "boot_checks", "splash=skip"));
        DG_CHECK(!has_trace(*ctx, "splash_timing", "splash"));
    }
    // Returning profile (has_played_boot_flow=true): straight to Title and no
    // splash even though show_splash is enabled.
    {
        auto store = std::make_shared<MemoryBootSaveStore>(played_data());
        Rig rig = make_rig(config, store);
        BootFlow flow(config, BootOptions{}, std::move(rig.deps));
        auto ctx = flow.context();
        StateMachine machine;
        flow.install(machine);
        run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 50);
        DG_CHECK(ctx->phase == BootPhase::Title);
        DG_CHECK_EQ(entered_states_joined(*ctx), std::string("boot_checks,loading,title"));
        DG_CHECK_EQ(ctx->splash_skips, std::uint64_t{0});
        DG_CHECK_EQ(rig.media->play_calls(), 0);
    }
}

DG_TEST(splash_input_skip_and_non_skippable_gate) {
    BootConfig config = fast_config();
    config.show_splash = true;
    config.timing.splash_seconds = 10.0;
    {
        auto store = std::make_shared<MemoryBootSaveStore>(bootflow_data());
        Rig rig = make_rig(config, store);
        BootFlow flow(config, BootOptions{}, std::move(rig.deps));
        auto ctx = flow.context();
        StateMachine machine;
        flow.install(machine);
        pass_notice(machine, ctx, config);
        DG_CHECK(ctx->phase == BootPhase::Splash);
        // During the dark lead-in input is ignored.
        send_event(machine, boot_events::kConfirm);
        DG_CHECK(ctx->phase == BootPhase::Splash);
        DG_CHECK_EQ(ctx->ignored_inputs, std::uint64_t{1});
        DG_CHECK(has_trace(*ctx, "ignored", "splash", "before_lead_in"));
        // After the lead-in the white card accepts Confirm to skip to Logo.
        run_until(machine,
                  [&ctx, &config]() {
                      return ctx->phase == BootPhase::Splash &&
                             ctx->phase_elapsed + kEps >= config.timing.splash_lead_in_seconds;
                  },
                  50);
        send_event(machine, boot_events::kConfirm);
        DG_CHECK(ctx->phase == BootPhase::Logo);
        DG_CHECK(ctx->splash_completed);
        DG_CHECK_EQ(ctx->splash_skips, std::uint64_t{1});
        DG_CHECK(has_trace(*ctx, "skip", "splash", "input"));
        DG_CHECK_EQ(rig.media->play_calls(), 1);
    }
    {
        config.splash_skippable = false;
        auto store = std::make_shared<MemoryBootSaveStore>(bootflow_data());
        Rig rig = make_rig(config, store);
        BootFlow flow(config, BootOptions{}, std::move(rig.deps));
        auto ctx = flow.context();
        StateMachine machine;
        flow.install(machine);
        pass_notice(machine, ctx, config);
        DG_CHECK(ctx->phase == BootPhase::Splash);
        run_until(machine,
                  [&ctx, &config]() {
                      return ctx->phase == BootPhase::Splash &&
                             ctx->phase_elapsed + kEps >= config.timing.splash_lead_in_seconds;
                  },
                  50);
        send_event(machine, boot_events::kConfirm);
        DG_CHECK(ctx->phase == BootPhase::Splash);
        DG_CHECK_EQ(ctx->splash_skips, std::uint64_t{0});
        DG_CHECK_EQ(ctx->ignored_inputs, std::uint64_t{1});
        DG_CHECK(has_trace(*ctx, "ignored", "splash", "splash_not_skippable"));
        // Non-skippable: only the timed lead-in + white card advances.
        run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Logo; }, 1000);
        DG_CHECK(ctx->phase == BootPhase::Logo);
        DG_CHECK(has_trace(*ctx, "advance", "splash", "splash_timeout"));
    }
}

DG_TEST(loading_pending_assets_poll_until_loaded) {
    BootConfig config = fast_config();
    auto store = std::make_shared<MemoryBootSaveStore>(played_data());
    Rig rig = make_rig(config, store);
    rig.assets->set_pending_polls("Boot.umap", 2);
    rig.assets->set_pending_polls("WB_Title", 1);
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    machine.step(kDt); // checks -> loading on_enter, first poll
    DG_CHECK(ctx->phase == BootPhase::Loading);
    DG_CHECK_EQ(ctx->assets_loaded, std::size_t{11});
    machine.step(kDt); // second poll loads Boot.umap, but min_loading not elapsed
    DG_CHECK(ctx->phase == BootPhase::Loading);
    DG_CHECK_EQ(ctx->assets_loaded, std::size_t{12});
    machine.step(kDt); // min_loading reached -> title
    DG_CHECK(ctx->phase == BootPhase::Title);
    DG_CHECK_EQ(rig.assets->poll_calls(), 3);
    DG_CHECK(rig.assets->is_loaded("Boot.umap"));
    DG_CHECK(rig.assets->is_loaded("WB_Title"));
}

DG_TEST(notice_early_input_ignored_then_skip_advances_to_splash) {
    BootConfig config = fast_config();
    config.timing.min_input_seconds = 0.05;
    auto store = std::make_shared<MemoryBootSaveStore>(bootflow_data());
    Rig rig = make_rig(config, store);
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Notice; }, 50);
    send_event(machine, boot_events::kConfirm); // elapsed 0 -> ignored, then update dt
    DG_CHECK(ctx->phase == BootPhase::Notice);
    DG_CHECK_EQ(ctx->ignored_inputs, std::uint64_t{1});
    DG_CHECK_EQ(ctx->notice_skips, std::uint64_t{0});
    DG_CHECK(has_trace(*ctx, "ignored", "boot_notice", "before_min_input"));
    run_until(machine,
              [&ctx, &config]() {
                  return ctx->phase == BootPhase::Notice &&
                         ctx->phase_elapsed + kEps >= config.timing.min_input_seconds;
              },
              20);
    DG_CHECK(ctx->phase == BootPhase::Notice);
    send_event(machine, boot_events::kCancel);
    // Splash now runs between the Legal Notice and the localized logo movie.
    DG_CHECK(ctx->phase == BootPhase::Splash);
    DG_CHECK_EQ(ctx->notice_skips, std::uint64_t{1});
    DG_CHECK_EQ(ctx->ignored_inputs, std::uint64_t{1});
    DG_CHECK_EQ(rig.media->play_calls(), 0);
    DG_CHECK_EQ(rig.save->save_calls(), 0);
    DG_CHECK(has_trace(*ctx, "skip", "boot_notice", "input"));
    pass_splash(machine, ctx, config);
    DG_CHECK(ctx->phase == BootPhase::Logo);
    DG_CHECK_EQ(rig.media->play_calls(), 1);
}

DG_TEST(notice_auto_advance_off_waits_for_input) {
    BootConfig config = fast_config();
    config.notice_auto_advance = false;
    config.timing.hold_seconds = 0.1;
    config.timing.timeout_seconds = 0.4;
    auto store = std::make_shared<MemoryBootSaveStore>(bootflow_data());
    Rig rig = make_rig(config, store);
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Notice; }, 50);
    for (int i = 0; i < 60; ++i) { // 1.0 s: far past hold/timeout values
        machine.step(kDt);
    }
    DG_CHECK(ctx->phase == BootPhase::Notice);
    DG_CHECK(ctx->phase_elapsed + kEps >= config.timing.timeout_seconds);
    DG_CHECK(has_trace(*ctx, "auto_advance", "boot_notice", "off"));
    DG_CHECK(!has_trace(*ctx, "advance", "boot_notice", "hold_time"));
    DG_CHECK(!has_trace(*ctx, "advance", "boot_notice", "timeout"));
    send_event(machine, boot_events::kConfirm);
    DG_CHECK(ctx->phase == BootPhase::Splash);
    DG_CHECK_EQ(ctx->notice_skips, std::uint64_t{1});
}

DG_TEST(notice_auto_advance_config_enabled_uses_hold_time) {
    BootConfig config = fast_config();
    config.notice_auto_advance = true;
    config.timing.hold_seconds = 0.1;
    auto store = std::make_shared<MemoryBootSaveStore>(bootflow_data());
    Rig rig = make_rig(config, store);
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Notice; }, 50);
    DG_CHECK(ctx->phase == BootPhase::Notice);
    run_until(machine, [&ctx]() { return ctx->phase != BootPhase::Notice; }, 50);
    DG_CHECK(ctx->phase == BootPhase::Splash);
    DG_CHECK(ctx->notice_completed);
    DG_CHECK(has_trace(*ctx, "advance", "boot_notice", "hold_time"));
}

DG_TEST(logo_early_input_ignored_then_skip_completes_flow) {
    BootConfig config = fast_config();
    config.timing.logo_fallback_duration_seconds = 2.0;
    auto store = std::make_shared<MemoryBootSaveStore>(bootflow_data());
    Rig rig = make_rig(config, store);
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    pass_notice(machine, ctx, config);
    pass_splash(machine, ctx, config);
    DG_CHECK(ctx->phase == BootPhase::Logo);
    send_event(machine, boot_events::kConfirm); // elapsed 0 -> ignored
    DG_CHECK(ctx->phase == BootPhase::Logo);
    DG_CHECK_EQ(ctx->ignored_inputs, std::uint64_t{1});
    DG_CHECK(rig.media->status() == BootMediaStatus::Playing);
    run_until(machine,
              [&ctx]() {
                  return ctx->phase == BootPhase::Logo && ctx->phase_elapsed + kEps >= 0.1;
              },
              50);
    DG_CHECK(ctx->phase == BootPhase::Logo);
    DG_CHECK(rig.media->status() == BootMediaStatus::Playing);
    send_event(machine, boot_events::kConfirm);
    // Saved-language returning profile with should_play_boot_flow=true routes
    // to Title after logo completion.
    DG_CHECK(ctx->phase == BootPhase::Title);
    DG_CHECK_EQ(ctx->logo_skips, std::uint64_t{1});
    DG_CHECK_EQ(rig.media->stop_calls(), 1);
    DG_CHECK(rig.media->status() == BootMediaStatus::Stopped);
    DG_CHECK_EQ(rig.save->save_calls(), 1);
    DG_CHECK(rig.save->stored_data().has_played_boot_flow);
    DG_CHECK(has_trace(*ctx, "complete_flow", "boot_logo", "skipped"));
    DG_CHECK(has_trace(*ctx, "skip", "boot_logo", "input"));
}

DG_TEST(media_update_failure_enters_error) {
    BootConfig config = fast_config();
    auto store = std::make_shared<MemoryBootSaveStore>(bootflow_data());
    Rig rig = make_rig(config, store);
    auto failing = std::make_shared<FailingUpdateMedia>();
    rig.deps.media = failing;
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    pass_notice(machine, ctx, config);
    pass_splash(machine, ctx, config);
    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Error; }, 100);
    DG_CHECK(ctx->phase == BootPhase::Error);
    DG_CHECK(ctx->error.code == BootErrorCode::MediaPlaybackFailed);
    DG_CHECK(ctx->error.detail.find("decode error from fake backend") != std::string::npos);
    DG_CHECK_EQ(entered_states_joined(*ctx),
                std::string("boot_checks,loading,boot_notice,splash,boot_logo,error"));
    DG_CHECK_EQ(failing->uri_, config.logo_movie_en);
}

// ---------------------------------------------------------------------------
// Language picker interactions
// ---------------------------------------------------------------------------

DG_TEST(language_picker_navigation_wraps_and_saves_selection) {
    BootConfig config = fast_config();
    BootSystemData stored;
    stored.has_played_boot_flow = true;
    stored.has_saved_language = false;
    auto store = std::make_shared<MemoryBootSaveStore>(stored);
    Rig rig = make_rig(config, store);
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::LanguageSelect; }, 50);
    DG_CHECK(ctx->phase == BootPhase::LanguageSelect);
    DG_CHECK_EQ(ctx->selected_language_index, 0);
    DG_CHECK_EQ(ctx->active_language_code, std::string("en"));

    send_event(machine, boot_events::kNavigateUp);
    DG_CHECK_EQ(ctx->selected_language_index, 14);
    DG_CHECK_EQ(std::string(config.languages[14].code), std::string("th"));
    DG_CHECK_EQ(ctx->active_language_code, std::string("en")); // highlight only
    send_event(machine, boot_events::kNavigateDown);
    DG_CHECK_EQ(ctx->selected_language_index, 0);
    send_event(machine, boot_events::kNavigateDown);
    DG_CHECK_EQ(ctx->selected_language_index, 1);
    send_event(machine, boot_events::kNavigateRight);
    DG_CHECK_EQ(ctx->selected_language_index, 2);
    send_event(machine, boot_events::kNavigateLeft);
    DG_CHECK_EQ(ctx->selected_language_index, 1);
    send_event(machine, boot_events::kNavigateLeft);
    DG_CHECK_EQ(ctx->selected_language_index, 0);
    send_event(machine, boot_events::kNavigateUp);
    DG_CHECK_EQ(ctx->selected_language_index, 14);
    DG_CHECK_EQ(ctx->phase, BootPhase::LanguageSelect);
    send_event(machine, boot_events::kCancel);
    DG_CHECK_EQ(ctx->phase, BootPhase::LanguageSelect);
    DG_CHECK_EQ(ctx->ignored_inputs, std::uint64_t{1});
    DG_CHECK(has_trace(*ctx, "ignored", "language_select", "language_select_cancel"));

    send_event(machine, boot_events::kConfirm);
    DG_CHECK(ctx->phase == BootPhase::Title);
    DG_CHECK_EQ(ctx->active_language_code, std::string("th"));
    DG_CHECK_EQ(ctx->selected_language_index, 14);
    DG_CHECK_EQ(rig.save->stored_data().language_code, std::string("th"));
    DG_CHECK(rig.save->stored_data().has_played_boot_flow);
    DG_CHECK(rig.save->stored_data().has_saved_language);
    DG_CHECK(has_trace(*ctx, "language_selected", "language_select", "th"));
    DG_CHECK(has_trace(*ctx, "title_ready", "title", "language=th"));
}

DG_TEST(language_apply_rejection_errors_and_retry_succeeds) {
    BootConfig config = fast_config();
    Rig rig = make_rig(config);
    auto accept = std::make_shared<bool>(false);
    int apply_calls = 0;
    std::vector<BootErrorCode> errors;
    rig.deps.callbacks.apply_language = [accept, &apply_calls](std::string_view) {
        ++apply_calls;
        return *accept;
    };
    rig.deps.callbacks.on_error = [&errors](const BootError& error) {
        errors.push_back(error.code);
    };
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::LanguageSelect; }, 200);
    DG_CHECK_EQ(rig.save->save_calls(), 0); // nothing persisted before the user confirms
    send_event(machine, boot_events::kConfirm);
    DG_CHECK(ctx->phase == BootPhase::Error);
    DG_CHECK(ctx->error.code == BootErrorCode::LanguageApplyFailed);
    DG_CHECK_EQ(errors.size(), std::size_t{1});
    DG_CHECK(errors[0] == BootErrorCode::LanguageApplyFailed);
    DG_CHECK_EQ(apply_calls, 1);
    DG_CHECK_EQ(rig.save->save_calls(), 0); // rejected language was not saved
    DG_CHECK(!rig.save->stored_data().has_saved_language);
    DG_CHECK_EQ(ctx->save_writes, std::uint64_t{0});

    *accept = true;
    send_event(machine, boot_events::kConfirm); // error retry -> boot_checks
    DG_CHECK_EQ(ctx->error_retries, std::uint64_t{1});
    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::LanguageSelect; }, 50);
    DG_CHECK(ctx->phase == BootPhase::LanguageSelect);
    send_event(machine, boot_events::kConfirm);
    DG_CHECK(ctx->phase == BootPhase::Notice);
    DG_CHECK_EQ(apply_calls, 2);
    DG_CHECK_EQ(rig.save->save_calls(), 1); // language persisted once
    DG_CHECK(rig.save->stored_data().has_saved_language);
    DG_CHECK(!rig.save->stored_data().has_played_boot_flow);
    DG_CHECK_EQ(rig.save->stored_data().language_code, std::string("en"));
    DG_CHECK_EQ(ctx->active_language_code, std::string("en"));
    DG_CHECK_EQ(ctx->save_writes, std::uint64_t{1});

    pass_notice(machine, ctx, config);
    DG_CHECK(ctx->phase == BootPhase::Splash);
    pass_splash(machine, ctx, config);
    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 200);
    DG_CHECK(ctx->phase == BootPhase::Title);
    DG_CHECK_EQ(rig.save->save_calls(), 2);
    DG_CHECK_EQ(ctx->save_writes, std::uint64_t{2});
    DG_CHECK(rig.save->stored_data().has_played_boot_flow);
}

// ---------------------------------------------------------------------------
// Original-evidence regression: user gates and deterministic timing
// ---------------------------------------------------------------------------

DG_TEST(fresh_flow_never_auto_advances_language_select_or_notice) {
    BootConfig config; // real game_defaults (show_splash=true, notice_auto_advance=false)
    Rig rig = make_rig(config);
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::LanguageSelect; }, 50);
    DG_CHECK(ctx->phase == BootPhase::LanguageSelect);
    for (int i = 0; i < 3000; ++i) { // 50 s: first visible screen waits for input
        machine.step(kDt);
    }
    DG_CHECK(ctx->phase == BootPhase::LanguageSelect);
    DG_CHECK(ctx->needs_language_select);
    DG_CHECK_EQ(ctx->save_writes, std::uint64_t{0});
    DG_CHECK_EQ(rig.save->save_calls(), 0);

    send_event(machine, boot_events::kConfirm);
    DG_CHECK(ctx->phase == BootPhase::Notice);
    for (int i = 0; i < 3600; ++i) { // 60 s: Legal Notice never auto-advances
        machine.step(kDt);
    }
    DG_CHECK(ctx->phase == BootPhase::Notice);
    DG_CHECK(!ctx->notice_completed);
    DG_CHECK_EQ(rig.media->play_calls(), 0);
    DG_CHECK_EQ(rig.save->save_calls(), 1); // language only
    DG_CHECK(has_trace(*ctx, "auto_advance", "boot_notice", "off"));
    DG_CHECK(!has_trace(*ctx, "advance", "boot_notice", "timeout"));
}

DG_TEST(default_timing_splash_and_logo_ticks_match_original_evidence) {
    BootConfig config; // real game_defaults: 4.0 s lead-in + 11.5 s white card
    auto store = std::make_shared<MemoryBootSaveStore>(bootflow_data());
    Rig rig = make_rig(config, store);
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Notice; }, 50);
    DG_CHECK(ctx->phase == BootPhase::Notice);
    run_until(machine,
              [&ctx, &config]() {
                  return ctx->phase == BootPhase::Notice &&
                         ctx->phase_elapsed + kEps >= config.timing.min_input_seconds;
              },
              100);
    send_event(machine, boot_events::kConfirm); // dismiss Legal Notice
    DG_CHECK(ctx->phase == BootPhase::Splash);
    const double splash_elapsed_at_entry = ctx->phase_elapsed;
    // Confirm during the 4.0 s dark lead-in is ignored, not a skip.
    send_event(machine, boot_events::kConfirm);
    DG_CHECK(ctx->phase == BootPhase::Splash);
    DG_CHECK_EQ(ctx->ignored_inputs, std::uint64_t{1});
    DG_CHECK_EQ(ctx->splash_skips, std::uint64_t{0});
    // Lead-in (4.0 s) + white card (11.5 s) = 15.5 s = 930 ticks at 60 Hz.
    const int lead_remaining = run_until(
        machine,
        [&ctx, &config]() {
            return ctx->phase != BootPhase::Splash ||
                   ctx->phase_elapsed + kEps >= config.timing.splash_lead_in_seconds;
        },
        1200);
    DG_CHECK(ctx->phase == BootPhase::Splash);
    DG_CHECK(lead_remaining >= 235 && lead_remaining <= 242);
    DG_CHECK(splash_elapsed_at_entry < config.timing.splash_lead_in_seconds);
    const int splash_total = run_until(
        machine, [&ctx]() { return ctx->phase == BootPhase::Logo; }, 1200);
    DG_CHECK(ctx->phase == BootPhase::Logo);
    // Total splash lifetime from entry to Logo is 930 ticks (+/- transition).
    const int approx_total = lead_remaining + splash_total + 1;
    DG_CHECK(approx_total >= 926 && approx_total <= 934);
    DG_CHECK(ctx->splash_completed);
    DG_CHECK_EQ(ctx->splash_skips, std::uint64_t{0});
    DG_CHECK(has_trace(*ctx, "advance", "splash", "splash_timeout"));
    DG_CHECK(ctx->phase == BootPhase::Logo);
    // T_PRERENDER_OP container duration 40.541667 s = 2432.5 ticks at 60 Hz.
    const int logo_ticks =
        run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 3000);
    DG_CHECK(ctx->phase == BootPhase::Title);
    DG_CHECK(logo_ticks >= 2428 && logo_ticks <= 2440);
    DG_CHECK_EQ(ctx->logo_uri, config.logo_movie_en);
    DG_CHECK_EQ(rig.media->play_calls(), 1);
    DG_CHECK(ctx->boot_flow_persisted);
    DG_CHECK_EQ(ctx->save_writes, std::uint64_t{1});
    DG_CHECK(rig.save->stored_data().has_played_boot_flow);
}

// ---------------------------------------------------------------------------
// Error handling and recovery
// ---------------------------------------------------------------------------

DG_TEST(missing_asset_errors_and_retry_recovers_after_add) {
    BootConfig config = fast_config();
    Rig rig = make_rig(config);
    rig.assets->remove_asset("WB_Title");
    std::vector<BootErrorCode> errors;
    rig.deps.callbacks.on_error = [&errors](const BootError& error) {
        errors.push_back(error.code);
    };
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    machine.step(kDt);
    DG_CHECK(ctx->phase == BootPhase::Error);
    DG_CHECK(ctx->error.code == BootErrorCode::AssetMissing);
    DG_CHECK(ctx->error.detail.find("WB_Title") != std::string::npos);
    DG_CHECK_EQ(rig.assets->begin_load_calls("Boot.umap"), 0); // preflight before begin_load
    DG_CHECK_EQ(rig.save->load_calls(), 1);
    DG_CHECK_EQ(errors.size(), std::size_t{1});
    DG_CHECK_EQ(ctx->error_retries, std::uint64_t{0});

    send_event(machine, boot_events::kConfirm); // retry, still missing
    DG_CHECK(ctx->phase == BootPhase::Error);
    DG_CHECK(ctx->error.code == BootErrorCode::AssetMissing);
    DG_CHECK_EQ(ctx->error_retries, std::uint64_t{1});
    DG_CHECK_EQ(rig.save->load_calls(), 2);
    DG_CHECK_EQ(errors.size(), std::size_t{2});
    DG_CHECK_EQ(rig.assets->begin_load_calls("Boot.umap"), 0);

    rig.assets->add_asset("WB_Title");
    send_event(machine, boot_events::kConfirm); // retry succeeds to loading
    DG_CHECK(ctx->phase == BootPhase::Loading);
    DG_CHECK_EQ(ctx->error_retries, std::uint64_t{2});
    DG_CHECK(ctx->error.ok());
    DG_CHECK(ctx->error.code == BootErrorCode::None);
    DG_CHECK_EQ(rig.assets->begin_load_calls("Boot.umap"), 1);
    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::LanguageSelect; }, 200);
    DG_CHECK_EQ(rig.save->save_calls(), 0);
    send_event(machine, boot_events::kConfirm);
    DG_CHECK(ctx->phase == BootPhase::Notice);
    DG_CHECK_EQ(rig.save->save_calls(), 1);
    pass_notice(machine, ctx, config);
    pass_splash(machine, ctx, config);
    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 200);
    DG_CHECK(ctx->phase == BootPhase::Title);
    DG_CHECK_EQ(rig.save->save_calls(), 2);
}

DG_TEST(asset_begin_load_failure_enters_error) {
    BootConfig config = fast_config();
    Rig rig = make_rig(config);
    rig.assets->set_begin_load_failure("WB_Title", "decode failure");
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    machine.step(kDt);
    DG_CHECK(ctx->phase == BootPhase::Error);
    DG_CHECK(ctx->error.code == BootErrorCode::AssetLoadFailed);
    DG_CHECK(ctx->error.detail.find("WB_Title") != std::string::npos);
    DG_CHECK(ctx->error.detail.find("decode failure") != std::string::npos);
    DG_CHECK_EQ(rig.assets->begin_load_calls("WB_Title"), 1);
    DG_CHECK_EQ(rig.assets->begin_load_calls("CS_Title_Exit"), 0);
    DG_CHECK(!ctx->system_data.has_played_boot_flow);
}

DG_TEST(asset_load_timeout_enters_error_with_counts) {
    BootConfig config = fast_config();
    config.timing.min_loading_seconds = 0.0;
    config.timing.load_timeout_seconds = 0.05;
    Rig rig = make_rig(config);
    rig.assets->set_pending_polls("WB_Title", 100);
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Error; }, 20);
    DG_CHECK(ctx->phase == BootPhase::Error);
    DG_CHECK(ctx->error.code == BootErrorCode::AssetLoadTimeout);
    DG_CHECK(ctx->error.detail.find("11/12") != std::string::npos);
    DG_CHECK_EQ(ctx->assets_loaded, std::size_t{11});
    DG_CHECK_EQ(rig.assets->poll_calls(), 3);
    DG_CHECK_EQ(machine.tick_index(), std::uint64_t{3});
}

DG_TEST(corrupt_save_recovers_defaults_and_overwrites) {
    BootConfig config = fast_config();
    auto store = std::make_shared<MemoryBootSaveStore>();
    store->set_status(BootSaveStatus::Corrupt, "bad checksum");
    Rig rig = make_rig(config, store);
    BootSystemData loaded_callback_data;
    std::vector<int> load_callback_count;
    rig.deps.callbacks.on_system_data_loaded = [&](const BootSystemData& data) {
        loaded_callback_data = data;
        load_callback_count.push_back(1);
    };
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::LanguageSelect; }, 200);
    DG_CHECK(ctx->save_recovered);
    DG_CHECK(ctx->should_play_boot_flow);
    DG_CHECK(ctx->needs_language_select);
    DG_CHECK_EQ(load_callback_count.size(), std::size_t{1});
    DG_CHECK(!loaded_callback_data.has_played_boot_flow);
    DG_CHECK(!loaded_callback_data.has_saved_language);
    DG_CHECK(has_trace(*ctx, "load_system_data", "boot_checks",
                       "recovered_corrupt:bad checksum"));

    DG_CHECK_EQ(rig.save->save_calls(), 0);
    send_event(machine, boot_events::kConfirm);
    DG_CHECK(ctx->phase == BootPhase::Notice);
    DG_CHECK_EQ(rig.save->save_calls(), 1);
    pass_notice(machine, ctx, config);
    pass_splash(machine, ctx, config);
    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 200);
    DG_CHECK(ctx->phase == BootPhase::Title);
    DG_CHECK_EQ(rig.save->save_calls(), 2);
    DG_CHECK(rig.save->stored_data().has_played_boot_flow);
    DG_CHECK(rig.save->stored_data().has_saved_language);
    DG_CHECK_EQ(rig.save->stored_data().language_code, std::string("en"));
    DG_CHECK_EQ(store->load().status, BootSaveStatus::Ok);
}

DG_TEST(io_error_save_also_recovers_defaults) {
    BootConfig config = fast_config();
    auto store = std::make_shared<MemoryBootSaveStore>(played_data(true, "ja"));
    store->set_status(BootSaveStatus::IoError, "permission denied");
    Rig rig = make_rig(config, store);
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    machine.step(kDt);
    DG_CHECK(ctx->save_recovered);
    DG_CHECK(ctx->should_play_boot_flow);
    DG_CHECK(ctx->needs_language_select);
    DG_CHECK(has_trace(*ctx, "load_system_data", "boot_checks",
                       "recovered_io_error:permission denied"));
}

DG_TEST(flow_save_failure_errors_then_retry_succeeds) {
    // Fresh profile: the first write is the language save on Language Select.
    {
        BootConfig config = fast_config();
        Rig rig = make_rig(config);
        rig.save->set_fail_saves(true, "disk full");
        std::vector<BootErrorCode> errors;
        rig.deps.callbacks.on_error = [&errors](const BootError& error) {
            errors.push_back(error.code);
        };
        BootFlow flow(config, BootOptions{}, std::move(rig.deps));
        auto ctx = flow.context();
        StateMachine machine;
        flow.install(machine);

        run_until(machine, [&ctx]() { return ctx->phase == BootPhase::LanguageSelect; }, 200);
        DG_CHECK(ctx->phase == BootPhase::LanguageSelect);
        send_event(machine, boot_events::kConfirm);
        DG_CHECK(ctx->phase == BootPhase::Error);
        DG_CHECK(ctx->error.code == BootErrorCode::SaveWriteFailed);
        DG_CHECK(ctx->error.detail.find("disk full") != std::string::npos);
        DG_CHECK_EQ(rig.save->save_calls(), 1);
        DG_CHECK_EQ(ctx->save_writes, std::uint64_t{0});
        DG_CHECK(!ctx->boot_flow_persisted);
        DG_CHECK(!ctx->system_data.has_played_boot_flow);
        DG_CHECK(!ctx->system_data.has_saved_language);
        DG_CHECK(!rig.save->stored_data().has_played_boot_flow);
        DG_CHECK_EQ(errors.size(), std::size_t{1});
        DG_CHECK(errors[0] == BootErrorCode::SaveWriteFailed);

        rig.save->set_fail_saves(false);
        send_event(machine, boot_events::kConfirm); // retry -> boot_checks
        DG_CHECK_EQ(ctx->error_retries, std::uint64_t{1});
        run_until(machine, [&ctx]() { return ctx->phase == BootPhase::LanguageSelect; }, 200);
        DG_CHECK(ctx->phase == BootPhase::LanguageSelect);
        send_event(machine, boot_events::kConfirm);
        DG_CHECK(ctx->phase == BootPhase::Notice);
        DG_CHECK_EQ(rig.save->save_calls(), 2); // failed + retried language save
        DG_CHECK(rig.save->stored_data().has_saved_language);
        DG_CHECK(!rig.save->stored_data().has_played_boot_flow);
        DG_CHECK_EQ(ctx->save_writes, std::uint64_t{1});
        pass_notice(machine, ctx, config);
        pass_splash(machine, ctx, config);
        run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 200);
        DG_CHECK(ctx->phase == BootPhase::Title);
        DG_CHECK_EQ(rig.save->save_calls(), 3); // + flow-completion save
        DG_CHECK(rig.save->stored_data().has_played_boot_flow);
        DG_CHECK_EQ(ctx->save_writes, std::uint64_t{2});
    }
    // Returning-but-unflagged profile: failure at logo completion persists
    // has_played_boot_flow; retry replays notice -> splash -> logo and saves.
    {
        BootConfig config = fast_config();
        auto store = std::make_shared<MemoryBootSaveStore>(bootflow_data());
        Rig rig = make_rig(config, store);
        BootFlow flow(config, BootOptions{}, std::move(rig.deps));
        auto ctx = flow.context();
        StateMachine machine;
        flow.install(machine);

        pass_notice(machine, ctx, config);
        pass_splash(machine, ctx, config);
        DG_CHECK(ctx->phase == BootPhase::Logo);
        rig.save->set_fail_saves(true, "disk full");
        run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Error; }, 200);
        DG_CHECK(ctx->phase == BootPhase::Error);
        DG_CHECK(ctx->error.code == BootErrorCode::SaveWriteFailed);
        DG_CHECK(ctx->error.detail.find("disk full") != std::string::npos);
        DG_CHECK_EQ(rig.save->save_calls(), 1);
        DG_CHECK_EQ(ctx->save_writes, std::uint64_t{0});
        DG_CHECK(!ctx->boot_flow_persisted);
        DG_CHECK(!rig.save->stored_data().has_played_boot_flow);

        rig.save->set_fail_saves(false);
        send_event(machine, boot_events::kConfirm);
        DG_CHECK_EQ(ctx->error_retries, std::uint64_t{1});
        pass_notice(machine, ctx, config);
        pass_splash(machine, ctx, config);
        run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 200);
        DG_CHECK(ctx->phase == BootPhase::Title);
        DG_CHECK_EQ(rig.save->save_calls(), 2);
        DG_CHECK(rig.save->stored_data().has_played_boot_flow);
        DG_CHECK_EQ(ctx->save_writes, std::uint64_t{1});
    }
}

DG_TEST(language_save_failure_is_transactional_and_retryable) {
    BootConfig config = fast_config();
    BootSystemData stored;
    stored.has_played_boot_flow = true;
    stored.has_saved_language = false;
    auto store = std::make_shared<MemoryBootSaveStore>(stored);
    Rig rig = make_rig(config, store);
    rig.save->set_fail_saves(true, "read only media");
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::LanguageSelect; }, 50);
    send_event(machine, boot_events::kConfirm);
    DG_CHECK(ctx->phase == BootPhase::Error);
    DG_CHECK(ctx->error.code == BootErrorCode::SaveWriteFailed);
    DG_CHECK(ctx->error.detail.find("read only media") != std::string::npos);
    DG_CHECK(!ctx->system_data.has_saved_language);
    DG_CHECK(ctx->system_data.language_code.empty());
    DG_CHECK_EQ(ctx->save_writes, std::uint64_t{0});
    DG_CHECK(!store->stored_data().has_saved_language);

    rig.save->set_fail_saves(false);
    send_event(machine, boot_events::kConfirm);
    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::LanguageSelect; }, 50);
    send_event(machine, boot_events::kConfirm);
    DG_CHECK(ctx->phase == BootPhase::Title);
    DG_CHECK(store->stored_data().has_saved_language);
    DG_CHECK_EQ(store->stored_data().language_code, std::string("en"));
    DG_CHECK_EQ(ctx->save_writes, std::uint64_t{1});
}

DG_TEST(media_play_failure_enters_error) {
    BootConfig config = fast_config();
    Rig rig = make_rig(config);
    rig.media->set_failure(true, "decoder unavailable");
    std::vector<BootErrorCode> errors;
    rig.deps.callbacks.on_error = [&errors](const BootError& error) {
        errors.push_back(error.code);
    };
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    // The logo is played only after language confirm, Legal Notice and splash.
    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::LanguageSelect; }, 100);
    DG_CHECK(ctx->phase == BootPhase::LanguageSelect);
    send_event(machine, boot_events::kConfirm);
    DG_CHECK(ctx->phase == BootPhase::Notice);
    pass_notice(machine, ctx, config);
    DG_CHECK(ctx->phase == BootPhase::Splash);
    pass_splash(machine, ctx, config);
    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Error; }, 10);
    DG_CHECK(ctx->phase == BootPhase::Error);
    DG_CHECK(ctx->error.code == BootErrorCode::MediaPlaybackFailed);
    DG_CHECK(ctx->error.detail.find("decoder unavailable") != std::string::npos);
    DG_CHECK_EQ(rig.media->play_calls(), 1);
    DG_CHECK_EQ(rig.save->save_calls(), 1); // language was saved; flow flag was not
    DG_CHECK(!rig.save->stored_data().has_played_boot_flow);
    DG_CHECK_EQ(errors.size(), std::size_t{1});
    DG_CHECK(errors[0] == BootErrorCode::MediaPlaybackFailed);
}

DG_TEST(invalid_config_errors_before_save_or_assets) {
    BootConfig config = fast_config();
    config.boot_map.clear();
    Rig rig = make_rig(config);
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    machine.step(kDt);
    DG_CHECK(ctx->phase == BootPhase::Error);
    DG_CHECK(ctx->error.code == BootErrorCode::InvalidConfig);
    DG_CHECK(ctx->error.detail.find("boot_map") != std::string::npos);
    DG_CHECK_EQ(rig.save->load_calls(), 0);
    DG_CHECK_EQ(rig.assets->poll_calls(), 0);
    DG_CHECK_EQ(rig.assets->begin_load_calls("Boot.umap"), 0);
    DG_CHECK(!rig.assets->is_loaded("Boot.umap"));
    DG_CHECK_EQ(rig.save->save_calls(), 0);
}

DG_TEST(missing_dependencies_and_missing_media_report_errors) {
    {
        StateMachine machine;
        auto ctx = std::make_shared<BootContext>();
        ctx->config = fast_config();
        ctx->assets = std::make_shared<MemoryBootAssetSource>(ctx->config.required_assets);
        // save_store intentionally missing
        install_boot_flow(machine, ctx);
        machine.step(kDt);
        DG_CHECK(ctx->phase == BootPhase::Error);
        DG_CHECK(ctx->error.code == BootErrorCode::MissingDependency);
        DG_CHECK(ctx->error.detail.find("BootSaveStore") != std::string::npos);
    }
    {
        StateMachine machine;
        auto ctx = std::make_shared<BootContext>();
        ctx->config = fast_config();
        ctx->save_store = std::make_shared<MemoryBootSaveStore>();
        // assets intentionally missing
        install_boot_flow(machine, ctx);
        machine.step(kDt);
        DG_CHECK(ctx->phase == BootPhase::Error);
        DG_CHECK(ctx->error.code == BootErrorCode::MissingDependency);
        DG_CHECK(ctx->error.detail.find("BootAssetSource") != std::string::npos);
    }
    {
        StateMachine machine;
        auto ctx = std::make_shared<BootContext>();
        const BootConfig config = fast_config();
        ctx->config = config;
        ctx->assets = std::make_shared<MemoryBootAssetSource>(ctx->config.required_assets);
        ctx->save_store = std::make_shared<MemoryBootSaveStore>();
        // media intentionally missing; only needed when the logo flow starts.
        // Fresh profile: the logo follows language select, Legal Notice and
        // the splash card, so drive through those user/presentation gates.
        install_boot_flow(machine, ctx);
        run_until(machine, [&ctx]() { return ctx->phase == BootPhase::LanguageSelect; }, 50);
        DG_CHECK(ctx->phase == BootPhase::LanguageSelect);
        send_event(machine, boot_events::kConfirm);
        DG_CHECK(ctx->phase == BootPhase::Notice);
        pass_notice(machine, ctx, config);
        DG_CHECK(ctx->phase == BootPhase::Splash);
        pass_splash(machine, ctx, config);
        run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Error; }, 20);
        DG_CHECK(ctx->phase == BootPhase::Error);
        DG_CHECK(ctx->error.code == BootErrorCode::MissingDependency);
        DG_CHECK(ctx->error.detail.find("BootMediaPlayer") != std::string::npos);
    }
}

DG_TEST(error_cancel_clears_stack_and_quits) {
    BootConfig config = fast_config();
    config.required_assets.clear(); // invalid config -> deterministic error
    Rig rig = make_rig(config);
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    machine.step(kDt);
    DG_CHECK(ctx->phase == BootPhase::Error);
    send_event(machine, boot_events::kCancel);
    DG_CHECK(machine.empty());
    DG_CHECK(machine.quit_requested());
    DG_CHECK(has_trace(*ctx, "error_cancel", "error", "InvalidConfig"));
    DG_CHECK_EQ(ctx->error_retries, std::uint64_t{0});
}

// ---------------------------------------------------------------------------
// Title menu, r01 handoff and global quit
// ---------------------------------------------------------------------------

DG_TEST(title_navigation_skips_disabled_continue_and_wraps) {
    BootConfig config = fast_config();
    auto store = std::make_shared<MemoryBootSaveStore>(played_data(false, "en"));
    Rig rig = make_rig(config, store);
    std::vector<TitleAction> actions;
    rig.deps.callbacks.on_title_action = [&actions](StateMachine&, TitleAction action) {
        actions.push_back(action);
    };
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 50);
    DG_CHECK(ctx->phase == BootPhase::Title);
    DG_CHECK(!ctx->title_continue_enabled);
    DG_CHECK(ctx->title_selected_action == TitleAction::NewGame);

    send_event(machine, boot_events::kNavigateDown);
    DG_CHECK(ctx->title_selected_action == TitleAction::Settings); // Continue skipped
    send_event(machine, boot_events::kNavigateDown);
    DG_CHECK(ctx->title_selected_action == TitleAction::Exit);
    send_event(machine, boot_events::kNavigateDown);
    DG_CHECK(ctx->title_selected_action == TitleAction::NewGame);
    send_event(machine, boot_events::kNavigateUp);
    DG_CHECK(ctx->title_selected_action == TitleAction::Exit);
    send_event(machine, boot_events::kNavigateUp);
    DG_CHECK(ctx->title_selected_action == TitleAction::Settings);
    send_event(machine, boot_events::kNavigateUp);
    DG_CHECK(ctx->title_selected_action == TitleAction::NewGame);

    send_event(machine, boot_events::kCancel);
    DG_CHECK_EQ(ctx->ignored_inputs, std::uint64_t{1});
    DG_CHECK(has_trace(*ctx, "ignored", "title", "title_cancel"));
    DG_CHECK(ctx->phase == BootPhase::Title);

    send_event(machine, boot_events::kConfirm);
    DG_CHECK(ctx->has_title_action);
    DG_CHECK(ctx->last_title_action == TitleAction::NewGame);
    DG_CHECK_EQ(actions.size(), std::size_t{1});
    DG_CHECK(actions[0] == TitleAction::NewGame);
    DG_CHECK(ctx->phase == BootPhase::Title); // no callback transition: stays on title
    DG_CHECK_EQ(std::string(machine.top_name()), std::string("title"));
}

DG_TEST(title_continue_navigation_and_callback_when_save_exists) {
    BootConfig config = fast_config();
    auto store = std::make_shared<MemoryBootSaveStore>(played_data(true, "ja"));
    Rig rig = make_rig(config, store);
    std::vector<TitleAction> actions;
    rig.deps.callbacks.on_title_action = [&actions](StateMachine&, TitleAction action) {
        actions.push_back(action);
    };
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 50);
    DG_CHECK(ctx->title_continue_enabled);
    send_event(machine, boot_events::kNavigateDown);
    DG_CHECK(ctx->title_selected_action == TitleAction::Continue);
    send_event(machine, boot_events::kConfirm);
    DG_CHECK(ctx->has_title_action);
    DG_CHECK(ctx->last_title_action == TitleAction::Continue);
    DG_CHECK_EQ(actions.size(), std::size_t{1});
    DG_CHECK(actions[0] == TitleAction::Continue);
    DG_CHECK_EQ(ctx->active_language_code, std::string("ja"));
}

DG_TEST(r01_handoff_can_push_settings_overlay_and_replace_gameplay) {
    BootConfig config = fast_config();
    auto store = std::make_shared<MemoryBootSaveStore>(played_data(false, "en"));
    Rig rig = make_rig(config, store);
    std::vector<TitleAction> actions;
    rig.deps.callbacks.on_title_action =
        [&actions](StateMachine& sm, TitleAction action) {
            actions.push_back(action);
            if (action == TitleAction::Settings) {
                sm.request_push(std::make_unique<DummyState>("settings"));
            } else if (action == TitleAction::NewGame) {
                sm.request_replace(std::make_unique<DummyState>("main_game"));
            }
        };
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 50);
    send_event(machine, boot_events::kNavigateDown); // Continue disabled -> Settings
    send_event(machine, boot_events::kConfirm);
    DG_CHECK(machine.stack_names() ==
             (std::vector<std::string>{"title", "settings"}));
    DG_CHECK_EQ(ctx->last_title_action, TitleAction::Settings);
    DG_CHECK(ctx->has_title_action);

    machine.request_pop();
    machine.step(kDt);
    DG_CHECK(machine.stack_names() == (std::vector<std::string>{"title"}));
    DG_CHECK(machine.top_name() == "title");
    DG_CHECK(ctx->has_title_action); // preserved across overlay return

    send_event(machine, boot_events::kNavigateUp); // Settings -> New Game
    DG_CHECK(ctx->title_selected_action == TitleAction::NewGame);
    send_event(machine, boot_events::kConfirm);
    DG_CHECK(machine.stack_names() == (std::vector<std::string>{"main_game"}));
    DG_CHECK_EQ(ctx->last_title_action, TitleAction::NewGame);
    DG_CHECK_EQ(actions.size(), std::size_t{2});
    DG_CHECK(actions[0] == TitleAction::Settings);
    DG_CHECK(actions[1] == TitleAction::NewGame);
    DG_CHECK_EQ(config.main_game_map,
                std::string("/Game/Bacchus/Maps/Sandbox/MainGame/"
                            "LV_Sandbox_MainGame.LV_Sandbox_MainGame"));
}

DG_TEST(title_exit_clears_stack_and_quits_without_callback) {
    BootConfig config = fast_config();
    auto store = std::make_shared<MemoryBootSaveStore>(played_data());
    Rig rig = make_rig(config, store);
    int callback_calls = 0;
    rig.deps.callbacks.on_title_action = [&callback_calls](StateMachine&, TitleAction) {
        ++callback_calls;
    };
    BootFlow flow(config, BootOptions{}, std::move(rig.deps));
    auto ctx = flow.context();
    StateMachine machine;
    flow.install(machine);

    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 50);
    send_event(machine, boot_events::kNavigateUp); // New Game -> Exit (wrap)
    DG_CHECK(ctx->title_selected_action == TitleAction::Exit);
    send_event(machine, boot_events::kConfirm);
    DG_CHECK(machine.empty());
    DG_CHECK(machine.quit_requested());
    DG_CHECK_EQ(callback_calls, 0);
    DG_CHECK(!ctx->has_title_action);
    DG_CHECK(has_trace(*ctx, "title_exit", "title", "Exit"));
}

DG_TEST(app_quit_event_clears_and_quits_from_loading_notice_and_title) {
    BootConfig config = fast_config();
    {
        Rig rig = make_rig(config);
        BootFlow flow(config, BootOptions{}, std::move(rig.deps));
        auto ctx = flow.context();
        StateMachine machine;
        flow.install(machine);
        machine.step(kDt);
        DG_CHECK(ctx->phase == BootPhase::Loading);
        send_event(machine, boot_events::kQuit);
        DG_CHECK(machine.empty());
        DG_CHECK(machine.quit_requested());
        DG_CHECK(has_trace(*ctx, "quit", "loading", "app_quit"));
    }
    {
        // Saved language but boot flow not yet played: loading routes straight
        // to the Legal Notice, where a global quit must still be honoured.
        auto store = std::make_shared<MemoryBootSaveStore>(bootflow_data());
        Rig rig = make_rig(config, store);
        BootFlow flow(config, BootOptions{}, std::move(rig.deps));
        auto ctx = flow.context();
        StateMachine machine;
        flow.install(machine);
        run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Notice; }, 50);
        DG_CHECK(ctx->phase == BootPhase::Notice);
        send_event(machine, boot_events::kQuit);
        DG_CHECK(machine.empty());
        DG_CHECK(machine.quit_requested());
        DG_CHECK(has_trace(*ctx, "quit", "boot_notice", "app_quit"));
        DG_CHECK_EQ(ctx->ignored_inputs, std::uint64_t{0});
    }
    {
        auto store = std::make_shared<MemoryBootSaveStore>(played_data());
        Rig rig = make_rig(config, store);
        BootFlow flow(config, BootOptions{}, std::move(rig.deps));
        auto ctx = flow.context();
        StateMachine machine;
        flow.install(machine);
        run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 50);
        send_event(machine, boot_events::kQuit);
        DG_CHECK(machine.empty());
        DG_CHECK(machine.quit_requested());
        DG_CHECK(has_trace(*ctx, "quit", "title", "app_quit"));
    }
}

DG_TEST(default_dependencies_drive_a_full_first_run) {
    BootConfig config = fast_config();
    BootFlow flow(config); // no adapters bound: deterministic defaults are injected
    auto ctx = flow.context();
    DG_CHECK(ctx->assets != nullptr);
    DG_CHECK(ctx->save_store != nullptr);
    DG_CHECK(ctx->media != nullptr);
    StateMachine machine;
    flow.install(machine);

    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::LanguageSelect; }, 200);
    DG_CHECK(ctx->phase == BootPhase::LanguageSelect);
    DG_CHECK(ctx->needs_language_select);
    DG_CHECK(ctx->should_play_boot_flow);
    DG_CHECK(!ctx->boot_flow_persisted);
    DG_CHECK_EQ(ctx->assets_loaded, std::size_t{12});
    send_event(machine, boot_events::kConfirm);
    DG_CHECK(ctx->phase == BootPhase::Notice);
    pass_notice(machine, ctx, config);
    DG_CHECK(ctx->phase == BootPhase::Splash);
    pass_splash(machine, ctx, config);
    run_until(machine, [&ctx]() { return ctx->phase == BootPhase::Title; }, 200);
    DG_CHECK(ctx->phase == BootPhase::Title);
    DG_CHECK(ctx->title_reached);
    DG_CHECK(ctx->boot_flow_persisted);
    DG_CHECK_EQ(ctx->active_language_code, std::string("en"));
    DG_CHECK_EQ(ctx->save_writes, std::uint64_t{2});

    auto save = std::dynamic_pointer_cast<MemoryBootSaveStore>(ctx->save_store);
    auto media = std::dynamic_pointer_cast<SyntheticBootMediaPlayer>(ctx->media);
    DG_CHECK(save != nullptr);
    DG_CHECK(media != nullptr);
    if (save != nullptr) {
        DG_CHECK(save->stored_data().has_played_boot_flow);
        DG_CHECK(save->stored_data().has_saved_language);
        DG_CHECK_EQ(save->stored_data().language_code, std::string("en"));
    }
    if (media != nullptr) {
        DG_CHECK_EQ(media->play_calls(), 1);
        DG_CHECK_EQ(media->current_uri(), config.logo_movie_en);
    }
}

// ---------------------------------------------------------------------------
// Online initialization policy
// ---------------------------------------------------------------------------

DG_TEST(online_init_runs_only_when_offline_is_false_and_is_non_fatal) {
    const OnlineOutcome offline = run_online_case(true, true);
    DG_CHECK_EQ(offline.calls, 0);
    DG_CHECK(!offline.available);
    DG_CHECK(offline.reached_title);
    DG_CHECK_EQ(offline.init_detail, std::string("skipped_offline"));

    const OnlineOutcome online_ok = run_online_case(false, true);
    DG_CHECK_EQ(online_ok.calls, 1);
    DG_CHECK(online_ok.available);
    DG_CHECK(online_ok.reached_title);
    DG_CHECK_EQ(online_ok.init_detail, std::string("ok"));

    const OnlineOutcome online_failed = run_online_case(false, false);
    DG_CHECK_EQ(online_failed.calls, 1);
    DG_CHECK(!online_failed.available);
    DG_CHECK(online_failed.reached_title);
    DG_CHECK_EQ(online_failed.init_detail, std::string("non_fatal_failure"));
}

// ---------------------------------------------------------------------------
// Runner
// ---------------------------------------------------------------------------

int main() {
    const auto& tests = dg::test::registry();
    int failed_tests = 0;
    std::printf("Running %llu dg_boot_sequence tests\n",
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
