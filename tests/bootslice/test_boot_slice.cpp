// r12 real-data boot-to-title runtime slice tests.
//
// Every test runs the real module against the committed converted datasets
// under DG_BOOTSLICE_REPO_ROOT; temporary output/save directories live under
// the OS temp dir and are removed by TempDir.
#include "bootslice/boot_slice.h"

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>

#include "gameplay/boot_sequence.h"
#include "test_framework.h"

namespace {

namespace boot = dg::gameplay::boot;
using dg::bootslice::BootSliceAssetInfo;
using dg::bootslice::BootSliceGoldenVerifyResult;
using dg::bootslice::BootSliceLanguageInfo;
using dg::bootslice::BootSliceOptions;
using dg::bootslice::BootSliceResult;
using dg::bootslice::BootSliceUiScreen;
using dg::bootslice::BootSliceUiText;

const std::string kRepoRoot = DG_BOOTSLICE_REPO_ROOT;
const std::string kGoldenPath =
    kRepoRoot + "/tests/bootslice/golden/boot_slice_golden.txt";

class TempDir {
public:
    TempDir() {
        static int counter = 0;
        const auto base = std::filesystem::temp_directory_path();
        const auto nonce = std::chrono::steady_clock::now().time_since_epoch().count();
        for (int attempt = 0; attempt < 1000; ++attempt) {
            const auto candidate =
                base / ("dg_bootslice_" + std::to_string(nonce) + "_" +
                        std::to_string(++counter) + "_" + std::to_string(attempt));
            std::error_code ec;
            if (std::filesystem::create_directories(candidate, ec) && !ec) {
                root_ = candidate;
                return;
            }
        }
    }
    ~TempDir() {
        std::error_code ec;
        std::filesystem::remove_all(root_, ec);
    }
    TempDir(const TempDir&) = delete;
    TempDir& operator=(const TempDir&) = delete;

    std::string sub(const std::string& child) const {
        return (root_ / child).generic_string();
    }
    std::string root_string() const { return root_.generic_string(); }

private:
    std::filesystem::path root_;
};

BootSliceOptions base_options(const TempDir& tmp, const std::string& out_name = "out") {
    BootSliceOptions options;
    options.repo_root = kRepoRoot;
    options.output_dir = tmp.sub(out_name);
    options.fresh = true;
    options.max_ticks = dg::bootslice::kBootSliceDefaultMaxTicks;
    return options;
}

bool contains_text(const std::string& haystack, const std::string& needle) {
    return haystack.find(needle) != std::string::npos;
}

const BootSliceAssetInfo* find_asset(const BootSliceResult& result,
                                     const std::string& asset_id) {
    for (const BootSliceAssetInfo& asset : result.assets) {
        if (asset.asset_id == asset_id) return &asset;
    }
    return nullptr;
}

const BootSliceUiScreen* find_screen(const BootSliceResult& result,
                                     const std::string& phase) {
    for (const BootSliceUiScreen& screen : result.ui_screens) {
        if (screen.phase == phase) return &screen;
    }
    return nullptr;
}

const BootSliceLanguageInfo* find_language(const BootSliceResult& result,
                                           const std::string& boot_code) {
    for (const BootSliceLanguageInfo& language : result.languages) {
        if (language.boot_code == boot_code) return &language;
    }
    return nullptr;
}

bool screen_has_text(const BootSliceUiScreen& screen, const std::string& text) {
    for (const BootSliceUiText& row : screen.texts) {
        if (row.text == text) return true;
    }
    return false;
}

std::string read_file_text(const std::string& path) {
    std::ifstream in(path, std::ios::binary);
    if (!in) return std::string();
    return std::string((std::istreambuf_iterator<char>(in)),
                       std::istreambuf_iterator<char>());
}

bool write_file_text(const std::string& path, const std::string& content) {
    const std::filesystem::path p(path);
    std::error_code ec;
    if (p.has_parent_path()) {
        std::filesystem::create_directories(p.parent_path(), ec);
        if (ec) return false;
    }
    std::ofstream out(path, std::ios::binary | std::ios::trunc);
    if (!out) return false;
    out.write(content.data(), static_cast<std::streamsize>(content.size()));
    out.flush();
    return static_cast<bool>(out);
}

bool file_exists(const std::string& path) {
    std::error_code ec;
    return std::filesystem::exists(path, ec);
}

std::string system_save_path(const TempDir& tmp, const std::string& out_name = "out") {
    return tmp.sub(out_name + "/save/save/system.sav");
}

const char* kEnTitleLabels[] = {"New Game", "Continue", "Settings", "Quit Game"};
const char* kJaTitleLabels[] = {"ニューゲーム", "コンティニュー", "設定", "ゲーム終了"};
const char* kZhTitleLabels[] = {"新游戏", "继续游戏", "设置", "退出游戏"};
const char* kEsTitleLabels[] = {"Nueva partida", "Continuar", "Ajustes", "Salir del juego"};

void check_title_labels(dg::test::CheckContext& dg_ctx, const BootSliceResult& result,
                        const char* const labels[4]) {
    CHECK_EQ(result.title_new_game_label, std::string(labels[0]));
    CHECK_EQ(result.title_continue_label, std::string(labels[1]));
    CHECK_EQ(result.title_settings_label, std::string(labels[2]));
    CHECK_EQ(result.title_exit_label, std::string(labels[3]));
}

bool contains_line(const std::string& text, const std::string& prefix) {
    std::size_t start = 0;
    while (start <= text.size()) {
        const std::size_t end = text.find('\n', start);
        const std::string line =
            text.substr(start, end == std::string::npos ? std::string::npos : end - start);
        if (line.rfind(prefix, 0) == 0) return true;
        if (end == std::string::npos) break;
        start = end + 1;
    }
    return false;
}

}  // namespace

// ---------------------------------------------------------------------------
// Config + mapping + asset source + media player unit tests
// ---------------------------------------------------------------------------

TEST_CASE("bootslice.config_and_mapping") {
    boot::BootConfig config;
    std::string error;
    REQUIRE(dg::bootslice::load_boot_config_from_repo(kRepoRoot, &config, &error));
    CHECK(error.empty());
    CHECK_EQ(config.default_language, std::string("en"));
    CHECK_EQ(config.languages.size(), static_cast<std::size_t>(15));
    CHECK_EQ(config.required_assets.size(), static_cast<std::size_t>(12));
    CHECK_EQ(config.notice_heading_key, std::string("SYS_ATTENTION_010"));
    CHECK_EQ(config.notice_body_key, std::string("SYS_ATTENTION_020"));
    CHECK_EQ(config.notice_text_table, std::string("DA_LocalizeTextData_UI"));
    CHECK_EQ(config.logo_movie_en, std::string("Movie/Logo/T_PRERENDER_OP_EN.mp4"));
    CHECK_EQ(config.logo_movie_jp, std::string("Movie/Logo/T_PRERENDER_OP_JP.mp4"));
    CHECK_EQ(config.logo_movie_sc, std::string("Movie/Logo/T_PRERENDER_OP_SC.mp4"));
    // Observed original p49/a34 boot flow: Alliance Arts splash card runs
    // (4.0 s dark lead-in + 11.5 s white card) and the Legal Notice waits for
    // the user (no auto-advance).
    CHECK_EQ(config.show_splash, true);
    CHECK_EQ(config.splash_skippable, true);
    CHECK_EQ(config.notice_auto_advance, false);
    CHECK_EQ(config.timing.splash_lead_in_seconds, 4.0);
    CHECK_EQ(config.timing.splash_seconds, 11.5);
    CHECK_EQ(config.timing.min_input_seconds, 0.5);
    CHECK_EQ(config.timing.fade_in_seconds, 0.5);
    CHECK_EQ(config.timing.hold_seconds, 4.5);
    CHECK_EQ(config.timing.timeout_seconds, 5.5);
    CHECK_EQ(config.timing.load_timeout_seconds, 10.0);
    CHECK(config.timing.min_loading_seconds > 0.0);
    CHECK(config.timing.logo_fallback_duration_seconds > 40.0);

    const auto mappings = dg::bootslice::converted_boot_asset_mappings();
    REQUIRE(mappings.size() == config.required_assets.size());
    for (std::size_t i = 0; i < mappings.size(); ++i) {
        CHECK_EQ(mappings[i].asset_id, config.required_assets[i]);
        CHECK(!mappings[i].kind.empty());
        CHECK(!mappings[i].source.empty());
        CHECK(file_exists(kRepoRoot + "/" + mappings[i].source));
    }
    CHECK_EQ(mappings[0].asset_id, std::string("Boot.umap"));
    CHECK_EQ(mappings[0].kind, std::string("map"));
    CHECK_EQ(mappings[0].source,
             std::string("analysis/gameplay/blueprint_probe.json"));
    CHECK_EQ(mappings[3].kind, std::string("widget_layout"));
    CHECK_EQ(mappings[8].asset_id, std::string("CS_Title_NewGame"));
    CHECK_EQ(mappings[8].kind, std::string("event_script"));
    CHECK_EQ(mappings[8].source,
             std::string("analysis/gameplay/extracted/event_scripts/title.json"));

    // Missing/malformed converted config is rejected with a diagnostic.
    TempDir tmp;
    boot::BootConfig missing;
    std::string missing_error;
    CHECK(!dg::bootslice::load_boot_config_from_repo(tmp.sub("no_such_repo"), &missing,
                                                     &missing_error));
    CHECK(!missing_error.empty());

    const std::string config_dir = tmp.sub("repo/data/config");
    CHECK(write_file_text(config_dir + "/boot_config.json", "{not json"));
    std::string parse_error;
    CHECK(!dg::bootslice::load_boot_config_from_repo(tmp.sub("repo"), &missing, &parse_error));
    CHECK(contains_text(parse_error, "data/config/boot_config.json"));

    CHECK(write_file_text(config_dir + "/boot_config.json",
                          "{\"schema\":\"wrong/1\",\"dataset\":\"boot_config\"}"));
    std::string schema_error;
    CHECK(!dg::bootslice::load_boot_config_from_repo(tmp.sub("repo"), &missing, &schema_error));
    CHECK(contains_text(schema_error, "unsupported schema"));
}

TEST_CASE("bootslice.converted_asset_source") {
    dg::bootslice::ConvertedBootAssetSource source(kRepoRoot);
    const auto initial = source.asset_infos();
    REQUIRE(initial.size() == 12);
    for (const BootSliceAssetInfo& info : initial) {
        CHECK(info.present);
        CHECK(!info.loaded);
        REQUIRE(info.files.size() == 1);
        CHECK(info.files[0].present);
        CHECK(!info.files[0].loaded);
        CHECK_EQ(info.files[0].path, info.primary_source);
    }
    CHECK(!source.has_asset("NoSuchAsset"));
    std::string unknown_error;
    CHECK(!source.begin_load("NoSuchAsset", &unknown_error));
    CHECK(contains_text(unknown_error, "unknown converted boot asset"));

    for (const auto& mapping : dg::bootslice::converted_boot_asset_mappings()) {
        CHECK(source.has_asset(mapping.asset_id));
        std::string load_error;
        const bool loaded = source.begin_load(mapping.asset_id, &load_error);
        if (!loaded) {
            dg_ctx.fail(__FILE__, __LINE__,
                        "begin_load(" + mapping.asset_id + ") failed: " + load_error);
        }
        source.poll(1.0 / 60.0);
        CHECK(source.is_loaded(mapping.asset_id));
    }
    CHECK_EQ(source.poll_calls(), 12);

    const auto loaded = source.asset_infos();
    REQUIRE(loaded.size() == 12);
    for (const BootSliceAssetInfo& info : loaded) {
        CHECK(info.present);
        CHECK(info.loaded);
        CHECK(!info.detail.empty());
        REQUIRE(info.files.size() == 1);
        CHECK(info.files[0].loaded);
        CHECK(info.files[0].bytes > 0);
        CHECK_EQ(info.files[0].sha256.size(), static_cast<std::size_t>(64));
    }

    struct Expected {
        const char* id;
        int exports;
        int widgets;
        int texts;
        int commands;
    };
    const Expected expected[] = {
        {"Boot.umap", 23, 0, 0, 0},
        {"BP_GameMode_Boot", 5, 0, 0, 0},
        {"BP_PlayerController_Boot", 23, 0, 0, 0},
        {"WB_Boot", 44, 10, 2, 0},
        {"WB_LanguageSelect", 16, 7, 1, 0},
        {"WB_Title", 231, 29, 17, 0},
        {"WB_Title_Logo", 13, 4, 0, 0},
        {"WB_Setting", 94, 44, 27, 0},
        {"CS_Title_NewGame", 2, 0, 0, 2},
        {"CS_Title_Continue", 11, 0, 0, 5},
        {"CS_Title_Settings", 12, 0, 0, 4},
        {"CS_Title_Exit", 13, 0, 0, 7},
    };
    BootSliceResult snapshot;
    snapshot.assets = loaded;
    for (const Expected& e : expected) {
        const BootSliceAssetInfo* info = find_asset(snapshot, e.id);
        REQUIRE(info != nullptr);
        CHECK_EQ(info->export_count, e.exports);
        CHECK_EQ(info->widget_count, e.widgets);
        CHECK_EQ(info->text_count, e.texts);
        CHECK_EQ(info->command_count, e.commands);
    }

    // Fault injection and retry.
    dg::bootslice::ConvertedBootAssetSource faulty(kRepoRoot);
    faulty.set_forced_missing("WB_Title");
    CHECK(!faulty.has_asset("WB_Title"));
    CHECK(faulty.has_asset("WB_Boot"));
    std::string missing_error;
    CHECK(!faulty.begin_load("WB_Title", &missing_error));
    CHECK(contains_text(missing_error, "WB_Title"));
    faulty.clear_forced_faults();
    CHECK(faulty.has_asset("WB_Title"));
    std::string retry_error;
    CHECK(faulty.begin_load("WB_Title", &retry_error));
    CHECK(faulty.is_loaded("WB_Title"));

    faulty.set_forced_load_failure("WB_Setting", "injected detail");
    CHECK(faulty.has_asset("WB_Setting"));
    std::string failure_error;
    CHECK(!faulty.begin_load("WB_Setting", &failure_error));
    CHECK_EQ(failure_error, std::string("injected detail"));
    CHECK(!faulty.is_loaded("WB_Setting"));
    faulty.clear_forced_faults();
    std::string ok_error;
    CHECK(faulty.begin_load("WB_Setting", &ok_error));
    CHECK(faulty.is_loaded("WB_Setting"));

    // A failed retry must clear the stale loaded flag.
    faulty.set_forced_load_failure("WB_Title");
    std::string default_failure;
    CHECK(!faulty.begin_load("WB_Title", &default_failure));
    CHECK(contains_text(default_failure, "WB_Title"));
    CHECK(!faulty.is_loaded("WB_Title"));
}

TEST_CASE("bootslice.converted_media_player") {
    dg::bootslice::ConvertedBootMediaPlayer player(kRepoRoot);
    REQUIRE(player.metadata_ok());
    CHECK(player.metadata_error().empty());
    const auto& logos = player.logos();
    REQUIRE(logos.size() == 3);

    struct Expected {
        const char* variant;
        const char* name;
        std::uint64_t size;
        const char* sha;
    };
    const Expected expected[] = {
        {"EN", "T_PRERENDER_OP_EN", 83715183u,
         "3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423"},
        {"JP", "T_PRERENDER_OP_JP", 83685215u,
         "d71372d4e483d77fd1582645b803f3b211ab374acb88a4b33c1e3f9bb267ca57"},
        {"SC", "T_PRERENDER_OP_SC", 53918832u,
         "a9d4badb1d4dcdb2698e224b5076de2b89723ca939bb36353a4e62d1b98f8d0a"},
    };
    for (std::size_t i = 0; i < 3; ++i) {
        const auto& logo = logos[i];
        CHECK_EQ(logo.variant, std::string(expected[i].variant));
        CHECK_EQ(logo.name, std::string(expected[i].name));
        CHECK_EQ(logo.relative_path, std::string("Logo/") + expected[i].name + ".mp4");
        CHECK_EQ(logo.uri, std::string("Movie/Logo/") + expected[i].name + ".mp4");
        CHECK_EQ(logo.data_size, expected[i].size);
        CHECK_EQ(logo.sha256, std::string(expected[i].sha));
        CHECK(logo.duration_seconds > 40.54);
        CHECK(logo.duration_seconds < 40.55);
        CHECK_EQ(logo.width, 1920);
        CHECK_EQ(logo.height, 1080);
        CHECK_EQ(logo.video_codec, std::string("h264"));
        CHECK_EQ(logo.audio_codec, std::string("aac"));
        CHECK(logo.metadata_verified);
        CHECK(!logo.payload_present);
        CHECK(!logo.detail.empty());
    }

    CHECK(player.status() == boot::BootMediaStatus::Stopped);
    std::string error;
    CHECK(player.play("Movie/Logo/T_PRERENDER_OP_EN.mp4", 1.0, &error));
    CHECK(error.empty());
    CHECK_EQ(player.play_calls(), 1);
    CHECK_EQ(player.current_uri(), std::string("Movie/Logo/T_PRERENDER_OP_EN.mp4"));
    CHECK(player.status() == boot::BootMediaStatus::Playing);
    CHECK(player.duration_seconds() > 40.54);
    CHECK(player.update(1.0, &error) == boot::BootMediaStatus::Playing);
    CHECK(player.update(40.0, &error) == boot::BootMediaStatus::Finished);
    CHECK_EQ(player.elapsed_seconds(), player.duration_seconds());
    player.stop();
    CHECK_EQ(player.stop_calls(), 1);
    CHECK(player.status() == boot::BootMediaStatus::Stopped);

    error.clear();
    CHECK(!player.play("Movie/Logo/NoSuchMovie.mp4", 1.0, &error));
    CHECK(!error.empty());
    CHECK(player.status() == boot::BootMediaStatus::Failed);
    CHECK_EQ(player.play_calls(), 2);

    dg::bootslice::ConvertedBootMediaPlayer failing(kRepoRoot);
    failing.set_failure(true, "injected failure");
    std::string failure_error;
    CHECK(!failing.play("Movie/Logo/T_PRERENDER_OP_EN.mp4", 1.0, &failure_error));
    CHECK_EQ(failure_error, std::string("injected failure"));
    CHECK(failing.status() == boot::BootMediaStatus::Failed);

    dg::bootslice::ConvertedBootMediaPlayer failing_update(kRepoRoot);
    std::string ok_error;
    REQUIRE(failing_update.play("Movie/Logo/T_PRERENDER_OP_JP.mp4", 1.0, &ok_error));
    failing_update.set_failure(true, "mid-play failure");
    failure_error.clear();
    CHECK(failing_update.update(1.0 / 60.0, &failure_error) ==
          boot::BootMediaStatus::Failed);
    CHECK_EQ(failure_error, std::string("mid-play failure"));

    // Broken metadata repository: player reports the failure and refuses play.
    TempDir tmp;
    dg::bootslice::ConvertedBootMediaPlayer broken(tmp.sub("empty_repo"));
    CHECK(!broken.metadata_ok());
    CHECK(!broken.metadata_error().empty());
    std::string broken_error;
    CHECK(!broken.play("Movie/Logo/T_PRERENDER_OP_EN.mp4", 1.0, &broken_error));
    CHECK(!broken_error.empty());
}

// ---------------------------------------------------------------------------
// End-to-end slice tests
// ---------------------------------------------------------------------------

TEST_CASE("bootslice.fresh_asset_backed_run") {
    TempDir tmp;
    const BootSliceResult result =
        dg::bootslice::run_boot_slice(base_options(tmp));

    CHECK(result.ok);
    CHECK(result.reached_title);
    CHECK(result.error.empty());
    CHECK(result.error_code.empty());
    CHECK(result.error_detail.empty());
    CHECK_EQ(result.final_phase, std::string("title"));
    CHECK_EQ(result.entered_states_joined,
             std::string("boot_checks,loading,language_select,boot_notice,splash,"
                         "boot_logo,title"));
    // Deterministic 60 Hz timeline: 0.5 s language-select min-input reaction +
    // 0.5 s Legal Notice reaction + 4.0 s splash lead-in + 11.5 s white splash
    // card + 40.541667 s logo container = ~57.1 s (3426 ticks).
    CHECK_EQ(result.ticks, 3426);
    CHECK(result.simulated_seconds > 57.0);
    CHECK(result.simulated_seconds < 57.2);
    CHECK_EQ(result.simulated_seconds,
             static_cast<double>(result.ticks) * dg::bootslice::kBootSliceFixedDt);
    // Legal Notice and splash are entered in the observed original order and
    // never auto-advance silently: trace shows the scripted user confirms and
    // the full timed splash duration.
    CHECK(contains_text(result.trace_text, "input_script|language_select|confirm language=en"));
    CHECK(contains_text(result.trace_text, "auto_advance|boot_notice|off"));
    CHECK(contains_text(result.trace_text, "input_script|boot_notice|confirm"));
    CHECK(contains_text(result.trace_text,
                        "splash_timing|splash|lead_in=4.000000 white=11.500000"));
    CHECK(contains_text(result.trace_text, "advance|splash|splash_timeout"));
    CHECK(contains_text(result.trace_text, "play_media|boot_logo|uri=Movie/Logo/"
                                           "T_PRERENDER_OP_EN.mp4 variant=EN"));
    CHECK(!contains_text(result.trace_text, "skip|splash|input"));
    CHECK_EQ(result.active_language, std::string("en"));
    CHECK_EQ(result.ui_language, std::string("en"));

    // Converted assets loaded and hashed.
    REQUIRE(result.assets.size() == 12);
    for (const BootSliceAssetInfo& asset : result.assets) {
        CHECK(asset.loaded);
        REQUIRE(!asset.files.empty());
        CHECK_EQ(asset.files[0].sha256.size(), static_cast<std::size_t>(64));
        CHECK(asset.files[0].bytes > 0);
    }

    // Notice.
    CHECK(result.notice_shown);
    CHECK_EQ(result.notice_heading_key, std::string("SYS_ATTENTION_010"));
    CHECK_EQ(result.notice_body_key, std::string("SYS_ATTENTION_020"));
    CHECK_EQ(result.notice_heading, std::string("A Request from Hell's Bar"));
    CHECK(contains_text(result.notice_body, "This game contains depictions of alcohol"));
    CHECK(contains_text(result.notice_text, "A Request from Hell's Bar\n\n"));
    CHECK(contains_text(result.notice_text, "This game contains depictions of alcohol"));

    // Logo media timer (metadata only; payload not committed).
    CHECK_EQ(result.logo_variant, std::string("EN"));
    CHECK_EQ(result.logo_uri, std::string("Movie/Logo/T_PRERENDER_OP_EN.mp4"));
    CHECK(result.logo_played);
    CHECK(result.logo_finished);
    CHECK(result.logo_duration_seconds > 40.54);
    REQUIRE(result.media.size() == 3);
    for (const auto& media : result.media) {
        CHECK(media.metadata_verified);
        CHECK(!media.payload_present);
    }

    // Title labels + UI snapshots.
    check_title_labels(dg_ctx, result, kEnTitleLabels);
    CHECK_EQ(result.ui_screens.size(), static_cast<std::size_t>(4));
    const BootSliceUiScreen* notice = find_screen(result, "notice");
    REQUIRE(notice != nullptr);
    CHECK_EQ(notice->asset, std::string("WB_Boot"));
    CHECK_EQ(notice->language, std::string("en"));
    CHECK(screen_has_text(*notice, "A Request from Hell's Bar"));
    CHECK(notice->node_count >= 10);

    const BootSliceUiScreen* logo = find_screen(result, "logo");
    REQUIRE(logo != nullptr);
    CHECK_EQ(logo->asset, std::string("WB_Title_Logo"));
    CHECK(logo->node_count >= 4);

    const BootSliceUiScreen* language_select = find_screen(result, "language_select");
    REQUIRE(language_select != nullptr);
    CHECK_EQ(language_select->asset, std::string("WB_LanguageSelect"));
    CHECK_EQ(language_select->language, std::string("en"));
    CHECK_EQ(language_select->appended_language_buttons, 15);
    REQUIRE(language_select->language_labels.size() == 15);
    CHECK_EQ(language_select->language_labels[0], std::string("English"));
    CHECK_EQ(language_select->language_labels[1], std::string("日本語"));
    CHECK_EQ(language_select->language_labels[2], std::string("简体中文"));
    CHECK_EQ(language_select->language_labels[14], std::string("ไทย"));
    CHECK(language_select->node_count >= 7 + 15 * 5);
    CHECK(screen_has_text(*language_select, "Confirm"));
    CHECK(screen_has_text(*language_select, "English"));
    CHECK(screen_has_text(*language_select, "日本語"));

    const BootSliceUiScreen* title = find_screen(result, "title");
    REQUIRE(title != nullptr);
    CHECK_EQ(title->asset, std::string("WB_Title"));
    CHECK_EQ(title->language, std::string("en"));
    CHECK(screen_has_text(*title, "New Game"));
    CHECK(screen_has_text(*title, "Continue"));
    CHECK(screen_has_text(*title, "Settings"));
    CHECK(screen_has_text(*title, "Quit Game"));

    // Persistence state written by BootFlow.
    CHECK_EQ(result.save_mode, std::string("persistence"));
    CHECK(!result.save_recovered);
    CHECK(result.has_played_boot_flow);
    CHECK(result.has_saved_language);
    CHECK_EQ(result.saved_language, std::string("en"));
    CHECK(!result.has_game_save);
    CHECK_EQ(result.save_writes, static_cast<std::uint64_t>(2));
    CHECK(result.system_save_present);
    CHECK(result.system_save_bytes > 0);
    CHECK_EQ(result.system_save_sha256.size(), static_cast<std::size_t>(64));
    CHECK(result.settings_save_present);
    CHECK(result.settings_save_bytes > 0);
    CHECK_EQ(result.settings_save_sha256.size(), static_cast<std::size_t>(64));
    CHECK(file_exists(system_save_path(tmp)));
    CHECK(file_exists(tmp.sub("out/save/config/settings.sav")));

    // Language bindings (g06 order + index labels).
    REQUIRE(result.languages.size() == 15);
    for (std::size_t i = 0; i < result.languages.size(); ++i) {
        CHECK_EQ(result.languages[i].order, static_cast<int>(i));
        CHECK(result.languages[i].found);
        CHECK(!result.languages[i].label.empty());
        CHECK(!result.languages[i].ui_language_id.empty());
    }
    const BootSliceLanguageInfo* en = find_language(result, "en");
    REQUIRE(en != nullptr);
    CHECK_EQ(en->ui_language_id, std::string("en"));
    CHECK_EQ(en->label, std::string("English"));
    const BootSliceLanguageInfo* ja = find_language(result, "ja");
    REQUIRE(ja != nullptr);
    CHECK_EQ(ja->label, std::string("日本語"));
    const BootSliceLanguageInfo* zh = find_language(result, "zh-Hans");
    REQUIRE(zh != nullptr);
    CHECK_EQ(zh->ui_language_id, std::string("zh-Hans"));
    const BootSliceLanguageInfo* es = find_language(result, "es-ES");
    REQUIRE(es != nullptr);
    CHECK_EQ(es->ui_language_id, std::string("es"));
    const BootSliceLanguageInfo* th = find_language(result, "th");
    REQUIRE(th != nullptr);
    CHECK_EQ(th->label, std::string("ไทย"));

    for (const std::string& warning : result.warnings) {
        CHECK(warning.rfind("missing_key:", 0) != 0);
    }

    // Trace + outputs.
    CHECK(!result.trace.empty());
    CHECK_EQ(result.trace_lines,
             1 + static_cast<int>(std::count(result.trace_text.begin(),
                                             result.trace_text.end(), '\n')));
    CHECK_EQ(result.trace_hash.size(), static_cast<std::size_t>(16));
    CHECK_EQ(result.trace_text, boot::BootFlow::format_trace(result.trace));
    CHECK_EQ(result.trace_hash, boot::BootFlow::hash_trace(result.trace));
    CHECK(!result.golden_entries.empty());

    CHECK_EQ(read_file_text(tmp.sub("out/trace.txt")), result.trace_text + "\n");
    CHECK_EQ(read_file_text(tmp.sub("out/golden.txt")),
             dg::bootslice::format_boot_slice_golden(result));
    const std::string summary_file = read_file_text(tmp.sub("out/summary.json"));
    CHECK(contains_text(summary_file, "\"schema\": \"dg.boot_slice.summary/1\""));
    CHECK(contains_text(summary_file, "\"ok\": true"));
    CHECK(contains_text(summary_file, "\"mode\": \"persistence\""));
    CHECK(contains_text(summary_file, "\"hash\": \"" + result.trace_hash + "\""));
}

TEST_CASE("bootslice.second_run_skips_boot_flow") {
    TempDir tmp;
    const BootSliceResult first =
        dg::bootslice::run_boot_slice(base_options(tmp));
    REQUIRE(first.ok);
    const std::string first_system = read_file_text(system_save_path(tmp));

    BootSliceOptions second_options = base_options(tmp);
    second_options.fresh = false;
    const BootSliceResult second = dg::bootslice::run_boot_slice(second_options);
    CHECK(second.ok);
    CHECK(second.reached_title);
    CHECK_EQ(second.final_phase, std::string("title"));
    CHECK_EQ(second.entered_states_joined, std::string("boot_checks,loading,title"));
    CHECK(second.ticks > 0);
    CHECK(second.ticks < first.ticks / 10);
    CHECK_EQ(second.save_writes, static_cast<std::uint64_t>(0));
    CHECK(second.has_played_boot_flow);
    CHECK(second.has_saved_language);
    CHECK_EQ(second.saved_language, std::string("en"));
    CHECK(!second.save_recovered);
    CHECK(!second.notice_shown);
    CHECK(second.logo_uri.empty());
    CHECK(!second.logo_played);
    CHECK_EQ(second.active_language, std::string("en"));
    CHECK_EQ(second.ui_language, std::string("en"));
    check_title_labels(dg_ctx, second, kEnTitleLabels);
    REQUIRE(second.ui_screens.size() == 1);
    CHECK_EQ(second.ui_screens[0].phase, std::string("title"));
    CHECK(find_screen(second, "language_select") == nullptr);
    CHECK_NE(second.trace_hash, first.trace_hash);
    CHECK_EQ(read_file_text(system_save_path(tmp)), first_system);
}

TEST_CASE("bootslice.corrupt_save_recovers") {
    TempDir tmp;
    BootSliceOptions first_options = base_options(tmp);
    first_options.select_language = "ja";
    const BootSliceResult first = dg::bootslice::run_boot_slice(first_options);
    REQUIRE(first.ok);
    REQUIRE(first.saved_language == "ja");

    const std::string sys_path = system_save_path(tmp);
    REQUIRE(file_exists(sys_path));
    // Damage the primary and remove its rotated backup so the store has to
    // exercise the unrecoverable-corruption path rather than .bak recovery.
    {
        std::error_code remove_ec;
        std::filesystem::remove(sys_path + ".bak", remove_ec);
        CHECK(!remove_ec);
    }
    REQUIRE(write_file_text(sys_path, "DGSAVE_CORRUPTED_BYTES"));

    BootSliceOptions second_options = base_options(tmp);
    second_options.fresh = false;
    const BootSliceResult second = dg::bootslice::run_boot_slice(second_options);
    CHECK(second.ok);
    CHECK(second.reached_title);
    CHECK(second.save_recovered);
    CHECK(contains_text(second.trace_text, "recovered_corrupt"));
    CHECK_EQ(second.entered_states_joined,
             std::string("boot_checks,loading,language_select,boot_notice,splash,"
                         "boot_logo,title"));
    CHECK_EQ(second.active_language, std::string("en"));
    CHECK_EQ(second.ui_language, std::string("en"));
    CHECK_EQ(second.saved_language, std::string("en"));
    CHECK(second.has_saved_language);
    CHECK(second.has_played_boot_flow);
    check_title_labels(dg_ctx, second, kEnTitleLabels);
}

TEST_CASE("bootslice.language_select_ja_persists_and_reuses") {
    TempDir tmp;
    BootSliceOptions first_options = base_options(tmp);
    first_options.select_language = "ja";
    const BootSliceResult first = dg::bootslice::run_boot_slice(first_options);
    CHECK(first.ok);
    CHECK(first.reached_title);
    CHECK_EQ(first.active_language, std::string("ja"));
    CHECK_EQ(first.ui_language, std::string("ja"));
    CHECK_EQ(first.saved_language, std::string("ja"));
    CHECK(first.has_saved_language);
    CHECK(first.has_played_boot_flow);
    // Language Select now runs first, so the confirmed ja drives the JP logo
    // container and the localized Japanese Legal Notice.
    CHECK_EQ(first.logo_variant, std::string("JP"));
    CHECK_EQ(first.logo_uri, std::string("Movie/Logo/T_PRERENDER_OP_JP.mp4"));
    CHECK_EQ(first.notice_heading, std::string("地獄のバーからのお願い"));
    check_title_labels(dg_ctx, first, kJaTitleLabels);
    const BootSliceUiScreen* title_ui = find_screen(first, "title");
    REQUIRE(title_ui != nullptr);
    CHECK_EQ(title_ui->language, std::string("ja"));
    CHECK(screen_has_text(*title_ui, "ニューゲーム"));
    CHECK(!screen_has_text(*title_ui, "New Game"));
    CHECK(contains_text(first.trace_text, "navigate|language_select"));
    CHECK(contains_text(first.trace_text, "language_selected|language_select|ja"));
    // The notice_text trace row follows the newly selected language too (not
    // the pre-selection English text from BootOptions.notice_text).
    CHECK(contains_text(
        first.trace_text,
        "notice_text|boot_notice|text=地獄のバーからのお願い"));
    CHECK(!contains_text(first.trace_text, "A Request from Hell's Bar"));

    BootSliceOptions second_options = base_options(tmp);
    second_options.fresh = false;
    const BootSliceResult second = dg::bootslice::run_boot_slice(second_options);
    CHECK(second.ok);
    CHECK(second.reached_title);
    CHECK_EQ(second.entered_states_joined, std::string("boot_checks,loading,title"));
    CHECK_EQ(second.save_writes, static_cast<std::uint64_t>(0));
    CHECK_EQ(second.active_language, std::string("ja"));
    CHECK_EQ(second.ui_language, std::string("ja"));
    CHECK_EQ(second.saved_language, std::string("ja"));
    CHECK(!second.notice_shown);
    CHECK(!second.logo_played);
    check_title_labels(dg_ctx, second, kJaTitleLabels);
    REQUIRE(second.ui_screens.size() == 1);
    CHECK_EQ(second.ui_screens[0].language, std::string("ja"));
    CHECK(screen_has_text(second.ui_screens[0], "ニューゲーム"));
    CHECK(!screen_has_text(second.ui_screens[0], "New Game"));

    // Language codes are matched case-insensitively.
    TempDir tmp2;
    BootSliceOptions ci_options = base_options(tmp2);
    ci_options.select_language = "JA";
    const BootSliceResult ci = dg::bootslice::run_boot_slice(ci_options);
    CHECK(ci.ok);
    CHECK_EQ(ci.active_language, std::string("ja"));
    CHECK_EQ(ci.ui_language, std::string("ja"));
    CHECK_EQ(ci.saved_language, std::string("ja"));
}

TEST_CASE("bootslice.system_language_seeds_and_logo_variants") {
    // es-ES: runtime alias es, logo variant falls back to EN, es title labels.
    {
        TempDir tmp;
        BootSliceOptions options = base_options(tmp);
        options.system_language = "es-ES";
        const BootSliceResult result = dg::bootslice::run_boot_slice(options);
        CHECK(result.ok);
        CHECK(result.reached_title);
        CHECK_EQ(result.active_language, std::string("es-ES"));
        CHECK_EQ(result.ui_language, std::string("es"));
        CHECK_EQ(result.saved_language, std::string("es-ES"));
        CHECK_EQ(result.logo_variant, std::string("EN"));
        CHECK_EQ(result.logo_uri, std::string("Movie/Logo/T_PRERENDER_OP_EN.mp4"));
        CHECK_EQ(result.notice_heading, std::string("Un consejo del bar del Infierno"));
        check_title_labels(dg_ctx, result, kEsTitleLabels);
        const BootSliceUiScreen* ls = find_screen(result, "language_select");
        REQUIRE(ls != nullptr);
        CHECK_EQ(ls->language, std::string("es"));
        CHECK_EQ(ls->appended_language_buttons, 15);
    }

    // zh-Hans: logo variant SC, Chinese notice + title labels.
    {
        TempDir tmp;
        BootSliceOptions options = base_options(tmp);
        options.system_language = "zh-Hans";
        const BootSliceResult result = dg::bootslice::run_boot_slice(options);
        CHECK(result.ok);
        CHECK(result.reached_title);
        CHECK_EQ(result.active_language, std::string("zh-Hans"));
        CHECK_EQ(result.ui_language, std::string("zh-Hans"));
        CHECK_EQ(result.saved_language, std::string("zh-Hans"));
        CHECK_EQ(result.logo_variant, std::string("SC"));
        CHECK_EQ(result.logo_uri, std::string("Movie/Logo/T_PRERENDER_OP_SC.mp4"));
        CHECK(result.logo_played);
        CHECK(result.logo_finished);
        CHECK_EQ(result.notice_heading, std::string("来自地狱酒吧的请求"));
        check_title_labels(dg_ctx, result, kZhTitleLabels);
        CHECK(contains_text(result.trace_text, "language_selected|language_select|zh-Hans"));
    }

    // Unsupported seed falls back to config default en.
    {
        TempDir tmp;
        BootSliceOptions options = base_options(tmp);
        options.system_language = "xx-NOPE";
        const BootSliceResult result = dg::bootslice::run_boot_slice(options);
        CHECK(result.ok);
        CHECK(result.reached_title);
        CHECK_EQ(result.active_language, std::string("en"));
        CHECK_EQ(result.ui_language, std::string("en"));
        CHECK_EQ(result.saved_language, std::string("en"));
        CHECK_EQ(result.logo_variant, std::string("EN"));
        CHECK_EQ(result.notice_heading, std::string("A Request from Hell's Bar"));
        check_title_labels(dg_ctx, result, kEnTitleLabels);
    }
}

TEST_CASE("bootslice.zh_hans_select_and_replay_sc_logo") {
    TempDir tmp;
    BootSliceOptions first_options = base_options(tmp);
    first_options.select_language = "zh-Hans";
    const BootSliceResult first = dg::bootslice::run_boot_slice(first_options);
    CHECK(first.ok);
    CHECK(first.reached_title);
    CHECK_EQ(first.active_language, std::string("zh-Hans"));
    CHECK_EQ(first.ui_language, std::string("zh-Hans"));
    CHECK_EQ(first.saved_language, std::string("zh-Hans"));
    // Language Select runs before the Legal Notice and logo, so confirming
    // zh-Hans selects the SC logo variant and Chinese notice text.
    CHECK_EQ(first.logo_variant, std::string("SC"));
    CHECK_EQ(first.logo_uri, std::string("Movie/Logo/T_PRERENDER_OP_SC.mp4"));
    CHECK_EQ(first.notice_heading, std::string("来自地狱酒吧的请求"));
    check_title_labels(dg_ctx, first, kZhTitleLabels);
    const BootSliceUiScreen* ls = find_screen(first, "language_select");
    REQUIRE(ls != nullptr);
    CHECK_EQ(ls->language, std::string("en"));
    CHECK_EQ(ls->language_labels[2], std::string("简体中文"));

    // Replay with the saved zh-Hans language: skip the picker, show the SC
    // logo and Chinese notice, then reach the Chinese title.
    BootSliceOptions replay_options = base_options(tmp);
    replay_options.fresh = false;
    replay_options.replay_boot_flow = true;
    const BootSliceResult replay = dg::bootslice::run_boot_slice(replay_options);
    CHECK(replay.ok);
    CHECK(replay.reached_title);
    CHECK_EQ(replay.entered_states_joined,
             std::string("boot_checks,loading,boot_notice,splash,boot_logo,title"));
    CHECK_EQ(replay.ticks, 3396);
    CHECK_EQ(replay.save_writes, static_cast<std::uint64_t>(1));
    CHECK(contains_text(
        replay.trace_text,
        "gate|boot_checks|boot_flow=play language_select=skip splash=show"));
    CHECK(contains_text(
        replay.trace_text,
        "splash_timing|splash|lead_in=4.000000 white=11.500000"));
    CHECK(contains_text(
        replay.trace_text,
        "play_media|boot_logo|uri=Movie/Logo/T_PRERENDER_OP_SC.mp4 variant=SC"));
    CHECK_EQ(replay.active_language, std::string("zh-Hans"));
    CHECK_EQ(replay.ui_language, std::string("zh-Hans"));
    CHECK_EQ(replay.logo_variant, std::string("SC"));
    CHECK_EQ(replay.logo_uri, std::string("Movie/Logo/T_PRERENDER_OP_SC.mp4"));
    CHECK(replay.logo_played);
    CHECK(replay.logo_finished);
    CHECK_EQ(replay.notice_heading, std::string("来自地狱酒吧的请求"));
    check_title_labels(dg_ctx, replay, kZhTitleLabels);
    CHECK(find_screen(replay, "language_select") == nullptr);
}

TEST_CASE("bootslice.faults_and_error_contract") {
    // Missing converted asset.
    {
        TempDir tmp;
        BootSliceOptions options = base_options(tmp);
        options.missing_asset = "WB_Title";
        const BootSliceResult result = dg::bootslice::run_boot_slice(options);
        CHECK(!result.ok);
        CHECK(!result.reached_title);
        CHECK_EQ(result.final_phase, std::string("error"));
        CHECK_EQ(result.error_code, std::string("AssetMissing"));
        CHECK(contains_text(result.error_detail, "WB_Title"));
        CHECK(contains_text(result.error, "AssetMissing"));
        const BootSliceAssetInfo* title = find_asset(result, "WB_Title");
        REQUIRE(title != nullptr);
        CHECK(!title->present);
        CHECK(!title->loaded);
    }
    // Converted asset load failure.
    {
        TempDir tmp;
        BootSliceOptions options = base_options(tmp);
        options.failing_asset = "WB_Setting";
        const BootSliceResult result = dg::bootslice::run_boot_slice(options);
        CHECK(!result.ok);
        CHECK(!result.reached_title);
        CHECK_EQ(result.final_phase, std::string("error"));
        CHECK_EQ(result.error_code, std::string("AssetLoadFailed"));
        CHECK(contains_text(result.error_detail, "WB_Setting"));
        CHECK(contains_text(result.error, "AssetLoadFailed"));
        const BootSliceAssetInfo* setting = find_asset(result, "WB_Setting");
        REQUIRE(setting != nullptr);
        CHECK(setting->present);
        CHECK(!setting->loaded);
    }
    // Media playback failure.
    {
        TempDir tmp;
        BootSliceOptions options = base_options(tmp);
        options.media_failure = true;
        const BootSliceResult result = dg::bootslice::run_boot_slice(options);
        CHECK(!result.ok);
        CHECK(!result.reached_title);
        CHECK_EQ(result.final_phase, std::string("error"));
        CHECK_EQ(result.error_code, std::string("MediaPlaybackFailed"));
        CHECK(contains_text(result.error_detail, "Movie/Logo/T_PRERENDER_OP_EN.mp4"));
        CHECK(contains_text(result.error_detail, "injected media playback failure"));
        CHECK(result.logo_played);
        CHECK(!result.logo_finished);
        // The confirmed language was already saved before the logo media
        // failed, but the boot-flow completion flag was never written.
        CHECK(result.system_save_present);
        CHECK(result.has_saved_language);
        CHECK(!result.has_played_boot_flow);
    }
    // Tick budget exhaustion.
    {
        TempDir tmp;
        BootSliceOptions options = base_options(tmp);
        options.max_ticks = 5;
        const BootSliceResult result = dg::bootslice::run_boot_slice(options);
        CHECK(!result.ok);
        CHECK(!result.reached_title);
        CHECK(contains_text(result.error, "max ticks exceeded"));
        CHECK(result.final_phase != "title");
        CHECK(result.ticks <= 5);
        CHECK(result.ticks > 0);
    }
    // Invalid options.
    {
        TempDir tmp;
        BootSliceOptions options = base_options(tmp);
        options.select_language = "xx-NOPE";
        const BootSliceResult result = dg::bootslice::run_boot_slice(options);
        CHECK(!result.ok);
        CHECK_EQ(result.ticks, 0);
        CHECK(contains_text(result.error, "unsupported select_language"));
    }
    {
        TempDir tmp;
        BootSliceOptions options = base_options(tmp);
        options.max_ticks = 0;
        const BootSliceResult result = dg::bootslice::run_boot_slice(options);
        CHECK(!result.ok);
        CHECK(contains_text(result.error, "max_ticks must be positive"));
    }
}

TEST_CASE("bootslice.memory_save_and_output_helpers") {
    // write_outputs=false runs fully in memory and creates nothing on disk.
    {
        TempDir tmp;
        BootSliceOptions options = base_options(tmp, "never_created");
        options.write_outputs = false;
        options.fresh = true;
        const BootSliceResult result = dg::bootslice::run_boot_slice(options);
        CHECK(result.ok);
        CHECK(result.reached_title);
        CHECK_EQ(result.save_mode, std::string("memory"));
        CHECK(result.has_played_boot_flow);
        CHECK(result.has_saved_language);
        CHECK_EQ(result.saved_language, std::string("en"));
        CHECK_EQ(result.save_writes, static_cast<std::uint64_t>(2));
        CHECK(!result.system_save_present);
        CHECK(!result.settings_save_present);
        CHECK(result.system_save_bytes == 0);
        CHECK_EQ(result.assets.size(), static_cast<std::size_t>(12));
        check_title_labels(dg_ctx, result, kEnTitleLabels);
        CHECK_EQ(result.ui_screens.size(), static_cast<std::size_t>(4));
        CHECK(!file_exists(tmp.sub("never_created")));
        CHECK(!file_exists(tmp.sub("never_created/save")));
    }

    // write_outputs=true with persistence disabled still writes outputs but
    // keeps save state in memory only.
    {
        TempDir tmp;
        BootSliceOptions options = base_options(tmp, "memout");
        options.use_persistence_save = false;
        const BootSliceResult result = dg::bootslice::run_boot_slice(options);
        CHECK(result.ok);
        CHECK_EQ(result.save_mode, std::string("memory"));
        CHECK(result.has_played_boot_flow);
        CHECK_EQ(result.saved_language, std::string("en"));
        CHECK(!result.system_save_present);
        CHECK(!result.settings_save_present);
        CHECK(file_exists(tmp.sub("memout/trace.txt")));
        CHECK(file_exists(tmp.sub("memout/golden.txt")));
        CHECK(file_exists(tmp.sub("memout/summary.json")));
        CHECK(!file_exists(tmp.sub("memout/save")));
        CHECK(contains_text(read_file_text(tmp.sub("memout/summary.json")),
                            "\"mode\": \"memory\""));
    }

    // Golden/output helpers: write, verify, tamper detection, error paths.
    {
        TempDir tmp;
        const BootSliceResult result =
            dg::bootslice::run_boot_slice(base_options(tmp, "out"));
        REQUIRE(result.ok);
        const std::string golden_text = dg::bootslice::format_boot_slice_golden(result);
        const std::string golden_path = tmp.sub("nested/dir/golden.txt");
        std::string error;
        REQUIRE(dg::bootslice::write_boot_slice_golden(result, golden_path, &error));
        CHECK(error.empty());
        CHECK_EQ(read_file_text(golden_path), golden_text);

        const BootSliceGoldenVerifyResult verified =
            dg::bootslice::verify_boot_slice_golden(result, golden_path);
        CHECK(verified.ok);
        CHECK(verified.error.empty());
        CHECK(verified.mismatches.empty());
        CHECK_EQ(verified.checked, result.golden_entries.size());
        CHECK(verified.checked > 100);

        // Tampered value.
        std::string tampered = golden_text;
        const std::size_t ok_pos = tampered.find("\nok=true\n");
        REQUIRE(ok_pos != std::string::npos);
        tampered.replace(ok_pos, std::string("\nok=true\n").size(), "\nok=false\n");
        const std::string tampered_path = tmp.sub("tampered_value.txt");
        REQUIRE(write_file_text(tampered_path, tampered));
        const BootSliceGoldenVerifyResult bad_value =
            dg::bootslice::verify_boot_slice_golden(result, tampered_path);
        CHECK(!bad_value.ok);
        CHECK(!bad_value.mismatches.empty());
        bool saw_mismatch = false;
        for (const std::string& mismatch : bad_value.mismatches) {
            if (contains_text(mismatch, "mismatch: ok")) saw_mismatch = true;
        }
        CHECK(saw_mismatch);

        // Missing key.
        std::string removed = golden_text;
        const std::size_t schema_pos = removed.find("\nschema=");
        REQUIRE(schema_pos != std::string::npos);
        const std::size_t schema_end = removed.find('\n', schema_pos + 1);
        REQUIRE(schema_end != std::string::npos);
        removed.erase(schema_pos + 1, schema_end - schema_pos);
        const std::string removed_path = tmp.sub("tampered_missing.txt");
        REQUIRE(write_file_text(removed_path, removed));
        const BootSliceGoldenVerifyResult bad_missing =
            dg::bootslice::verify_boot_slice_golden(result, removed_path);
        CHECK(!bad_missing.ok);
        CHECK(contains_text(bad_missing.mismatches.empty() ? std::string()
                                                           : bad_missing.mismatches[0],
                            "missing: schema"));

        // Unknown key.
        const std::string extra_path = tmp.sub("tampered_extra.txt");
        REQUIRE(write_file_text(extra_path, golden_text + "extra.unknown=1\n"));
        const BootSliceGoldenVerifyResult bad_extra =
            dg::bootslice::verify_boot_slice_golden(result, extra_path);
        CHECK(!bad_extra.ok);
        CHECK(!bad_extra.mismatches.empty());

        // Malformed line and missing file.
        const std::string malformed_path = tmp.sub("malformed.txt");
        REQUIRE(write_file_text(malformed_path, "no_equals_sign\n"));
        const BootSliceGoldenVerifyResult malformed =
            dg::bootslice::verify_boot_slice_golden(result, malformed_path);
        CHECK(!malformed.ok);
        CHECK(contains_text(malformed.error, "malformed"));
        const BootSliceGoldenVerifyResult missing =
            dg::bootslice::verify_boot_slice_golden(result, tmp.sub("no_golden.txt"));
        CHECK(!missing.ok);
        CHECK(!missing.error.empty());

        // Invalid paths.
        std::string write_error;
        CHECK(!dg::bootslice::write_boot_slice_golden(result, "", &write_error));
        CHECK(!write_error.empty());
        write_error.clear();
        CHECK(!dg::bootslice::write_boot_slice_outputs(result, "", &write_error));
        CHECK(!write_error.empty());

        const std::string direct_out = tmp.sub("direct_out");
        write_error.clear();
        REQUIRE(dg::bootslice::write_boot_slice_outputs(result, direct_out, &write_error));
        CHECK(write_error.empty());
        CHECK_EQ(read_file_text(direct_out + "/golden.txt"), golden_text);
        CHECK_EQ(read_file_text(direct_out + "/trace.txt"), result.trace_text + "\n");
        CHECK(contains_text(read_file_text(direct_out + "/summary.json"),
                            "\"golden_entry_count\": " +
                                std::to_string(result.golden_entries.size())));
    }
}

TEST_CASE("bootslice.determinism_and_committed_golden") {
    TempDir tmp;
    const BootSliceResult first =
        dg::bootslice::run_boot_slice(base_options(tmp, "out1"));
    const BootSliceResult second =
        dg::bootslice::run_boot_slice(base_options(tmp, "out2"));
    REQUIRE(first.ok);
    REQUIRE(second.ok);
    CHECK_EQ(dg::bootslice::format_boot_slice_golden(first),
             dg::bootslice::format_boot_slice_golden(second));
    CHECK_EQ(first.trace_text, second.trace_text);
    CHECK_EQ(first.trace_hash, second.trace_hash);
    CHECK_EQ(first.ticks, second.ticks);
    CHECK_EQ(first.system_save_sha256, second.system_save_sha256);
    CHECK_EQ(first.settings_save_sha256, second.settings_save_sha256);
    CHECK(first.golden_entries == second.golden_entries);
    CHECK_EQ(read_file_text(tmp.sub("out1/golden.txt")),
             read_file_text(tmp.sub("out2/golden.txt")));
    CHECK_EQ(read_file_text(tmp.sub("out1/trace.txt")),
             read_file_text(tmp.sub("out2/trace.txt")));

    // Golden, trace and summary must never leak host absolute paths.
    const std::string golden_text = dg::bootslice::format_boot_slice_golden(first);
    const std::string summary_text = read_file_text(tmp.sub("out1/summary.json"));
    CHECK(!contains_text(golden_text, "C:/"));
    CHECK(!contains_text(golden_text, "C:\\"));
    CHECK(!contains_text(golden_text, tmp.root_string()));
    CHECK(!contains_text(golden_text, tmp.sub("out1")));
    CHECK(!contains_text(summary_text, tmp.root_string()));
    CHECK(!contains_text(summary_text, "C:/"));
    CHECK(!contains_text(first.trace_text, tmp.root_string()));
    CHECK(contains_line(golden_text, "schema=boot-slice-golden-v1"));
    CHECK(contains_line(golden_text, "assets.loaded=12"));
    CHECK(!contains_line(golden_text, "assets.count=0"));

    // Committed golden matches a default fresh run byte-for-byte.
    CHECK(file_exists(kGoldenPath));
    const std::string committed_golden = read_file_text(kGoldenPath);
    CHECK_EQ(committed_golden, golden_text);
    const BootSliceGoldenVerifyResult verified =
        dg::bootslice::verify_boot_slice_golden(first, kGoldenPath);
    CHECK(verified.ok);
    CHECK(verified.error.empty());
    CHECK(verified.mismatches.empty());
    CHECK_EQ(verified.checked, first.golden_entries.size());
    CHECK(verified.checked > 100);

    // A run with different options does not verify against the default golden.
    BootSliceOptions ja_options = base_options(tmp, "out_ja");
    ja_options.select_language = "ja";
    const BootSliceResult ja = dg::bootslice::run_boot_slice(ja_options);
    REQUIRE(ja.ok);
    const BootSliceGoldenVerifyResult bad =
        dg::bootslice::verify_boot_slice_golden(ja, kGoldenPath);
    CHECK(!bad.ok);
    CHECK(!bad.mismatches.empty());
}

TEST_CASE("bootslice.skip_splash_bypasses_splash_phase") {
    TempDir tmp;
    BootSliceOptions options = base_options(tmp);
    options.skip_splash = true;
    const BootSliceResult result = dg::bootslice::run_boot_slice(options);

    CHECK(result.ok);
    CHECK(result.reached_title);
    CHECK_EQ(result.entered_states_joined,
             std::string("boot_checks,loading,language_select,boot_notice,"
                         "boot_logo,title"));
    // Full first run is 3426 ticks; skipping the 15.5 s splash (lead-in 4.0 s +
    // white card 11.5 s = 930 ticks at 60 Hz) leaves 2496 ticks.
    CHECK_EQ(result.ticks, 2496);
    CHECK_EQ(result.simulated_seconds,
             static_cast<double>(result.ticks) * dg::bootslice::kBootSliceFixedDt);
    CHECK(contains_text(
        result.trace_text,
        "gate|boot_checks|boot_flow=play language_select=show splash=skip"));
    CHECK(!contains_text(result.trace_text, "|splash|"));
    CHECK(!contains_text(result.trace_text, "splash_timing|splash"));
    CHECK(contains_text(result.trace_text, "input_script|language_select|confirm language=en"));
    CHECK(contains_text(result.trace_text, "input_script|boot_notice|confirm"));
    CHECK(contains_text(result.trace_text, "auto_advance|boot_notice|off"));
    CHECK(contains_text(result.trace_text, "play_media|boot_logo|uri=Movie/Logo/"
                                           "T_PRERENDER_OP_EN.mp4 variant=EN"));
    CHECK(result.notice_shown);
    CHECK_EQ(result.notice_heading, std::string("A Request from Hell's Bar"));
    CHECK(result.logo_played);
    CHECK(result.logo_finished);
    CHECK_EQ(result.logo_variant, std::string("EN"));
    CHECK_EQ(result.save_writes, static_cast<std::uint64_t>(2));
    CHECK_EQ(result.ui_screens.size(), static_cast<std::size_t>(4));
    CHECK(find_screen(result, "notice") != nullptr);
    CHECK(find_screen(result, "logo") != nullptr);
    CHECK(find_screen(result, "language_select") != nullptr);
    CHECK(find_screen(result, "title") != nullptr);

    // A skipped-splash run must not verify against the full-splash golden.
    const BootSliceGoldenVerifyResult against_default =
        dg::bootslice::verify_boot_slice_golden(result, kGoldenPath);
    CHECK(!against_default.ok);
    bool saw_splash_mismatch = false;
    for (const std::string& mismatch : against_default.mismatches) {
        if (contains_text(mismatch, "entered_states") ||
            contains_text(mismatch, "ticks")) {
            saw_splash_mismatch = true;
        }
    }
    CHECK(saw_splash_mismatch);
}

TEST_CASE("bootslice.fresh_wipes_previous_run_outputs") {
    TempDir tmp;
    BootSliceOptions first_options = base_options(tmp, "shared");
    first_options.select_language = "ja";
    const BootSliceResult first = dg::bootslice::run_boot_slice(first_options);
    REQUIRE(first.ok);
    REQUIRE(first.saved_language == "ja");
    const std::string shared_out = tmp.sub("shared");
    const std::string save_path = shared_out + "/save/save/system.sav";
    const std::string ja_system = read_file_text(save_path);
    REQUIRE(!ja_system.empty());
    REQUIRE(write_file_text(shared_out + "/stale_file.txt", "stale"));
    REQUIRE(file_exists(shared_out + "/stale_file.txt"));

    // Same output dir with fresh=true and default options must wipe the
    // previous save/outputs and behave as a true first launch (en, full flow).
    BootSliceOptions wipe_options = base_options(tmp, "shared");
    const BootSliceResult wiped = dg::bootslice::run_boot_slice(wipe_options);
    CHECK(wiped.ok);
    CHECK(wiped.reached_title);
    CHECK(!wiped.save_recovered);
    CHECK(!file_exists(shared_out + "/stale_file.txt"));
    CHECK_EQ(wiped.entered_states_joined,
             std::string("boot_checks,loading,language_select,boot_notice,splash,"
                         "boot_logo,title"));
    CHECK_EQ(wiped.ticks, 3426);
    CHECK_EQ(wiped.active_language, std::string("en"));
    CHECK_EQ(wiped.ui_language, std::string("en"));
    CHECK_EQ(wiped.saved_language, std::string("en"));
    CHECK_EQ(wiped.save_writes, static_cast<std::uint64_t>(2));

    // Outputs must be byte-identical to a control fresh run in a new dir.
    TempDir control_tmp;
    const BootSliceResult control =
        dg::bootslice::run_boot_slice(base_options(control_tmp));
    REQUIRE(control.ok);
    CHECK_EQ(dg::bootslice::format_boot_slice_golden(wiped),
             dg::bootslice::format_boot_slice_golden(control));
    CHECK_EQ(wiped.trace_text, control.trace_text);
    CHECK_EQ(wiped.trace_hash, control.trace_hash);
    CHECK_EQ(wiped.system_save_sha256, control.system_save_sha256);
    CHECK_EQ(read_file_text(save_path),
             read_file_text(system_save_path(control_tmp)));
    CHECK_NE(wiped.system_save_sha256, first.system_save_sha256);
    const BootSliceGoldenVerifyResult verified =
        dg::bootslice::verify_boot_slice_golden(wiped, kGoldenPath);
    CHECK(verified.ok);
    CHECK(verified.error.empty());
    CHECK(verified.mismatches.empty());
}

TEST_CASE("bootslice.persistence_without_outputs_explicit_save_dir") {
    // Runtime/PS4 callers (RuntimeEngine) run the boot slice with
    // write_outputs=false but an explicit save_dir: persistence must be used,
    // no trace/golden outputs may be created, and a returning profile on the
    // same save root must skip the boot flow without rewriting the save.
    TempDir tmp;
    const std::string save_root = tmp.sub("platform_save");
    BootSliceOptions options;
    options.repo_root = kRepoRoot;
    options.write_outputs = false;
    options.fresh = false;
    options.use_persistence_save = true;
    options.save_dir = save_root;
    const BootSliceResult first = dg::bootslice::run_boot_slice(options);
    REQUIRE(first.ok);
    CHECK(first.reached_title);
    CHECK_EQ(first.save_mode, std::string("persistence"));
    CHECK_EQ(first.entered_states_joined,
             std::string("boot_checks,loading,language_select,boot_notice,splash,"
                         "boot_logo,title"));
    CHECK_EQ(first.ticks, 3426);
    CHECK_EQ(first.saved_language, std::string("en"));
    CHECK(first.has_played_boot_flow);
    CHECK_EQ(first.save_writes, static_cast<std::uint64_t>(2));
    CHECK(first.system_save_present);
    CHECK(first.settings_save_present);
    CHECK_EQ(first.system_save_sha256.size(), static_cast<std::size_t>(64));
    CHECK(file_exists(save_root + "/save/system.sav"));
    CHECK(file_exists(save_root + "/config/settings.sav"));
    CHECK(!file_exists(save_root + "/trace.txt"));
    CHECK(!file_exists(save_root + "/golden.txt"));
    CHECK(!file_exists(save_root + "/summary.json"));
    const std::string system_bytes = read_file_text(save_root + "/save/system.sav");
    REQUIRE(!system_bytes.empty());

    // Second run on the same save root: boot flow skipped, no save writes.
    const BootSliceResult second = dg::bootslice::run_boot_slice(options);
    REQUIRE(second.ok);
    CHECK_EQ(second.save_mode, std::string("persistence"));
    CHECK_EQ(second.entered_states_joined,
             std::string("boot_checks,loading,title"));
    CHECK_EQ(second.save_writes, static_cast<std::uint64_t>(0));
    CHECK(second.has_played_boot_flow);
    CHECK_EQ(second.saved_language, std::string("en"));
    CHECK_EQ(read_file_text(save_root + "/save/system.sav"), system_bytes);
}

int main(int argc, char** argv) {
    const std::string filter = argc > 1 ? argv[1] : "";
    return dg::test::run_all(filter);
}
