// Wave-5 p88 helper (agent-56): host tests for the recovered runtime content
// wiring in the UI flow scenario path.
//
// Verifies that UiFlowRuntime::apply_scenario() composes the real WB_Setting /
// WB_LanguageSelect runtime content (ui_runtime_content.cpp) with the defaults
// recorded from the original 960x540 captures (analysis/rev/captures/p49 and
// analysis/rev/captures/shots/010, 012), so the flow scenarios take every row
// value, tab label/description and the 15-language grid from the recovered
// composer instead of relying on manual copies in the flow bindings.
//
// Everything under test consumes committed derived artifacts only
// (analysis/ui/runtime/p18_flow_bindings.json, analysis/ui/layouts,
// data/localization/localization.json). No game binaries/assets are read.
#include "test_framework.h"

#include <filesystem>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

#include "ui/flow/ui_flow_runtime.h"
#include "ui/flow/ui_runtime_content.h"
#include "ui/runtime/ui_catalog.h"

#ifndef DG_UI_REPO_ROOT
#define DG_UI_REPO_ROOT "."
#endif

namespace {

using namespace dg::ui;
using namespace dg::ui::flow;

std::string repo_file(const char* rel)
{
    return std::string(DG_UI_REPO_ROOT) + "/" + rel;
}

bool load_flow_fixture(WidgetCatalog& catalog, UiFlowRuntime& flow, std::string* error)
{
    std::string err;
    if (!catalog.load_repo(DG_UI_REPO_ROOT, &err)) {
        if (error != nullptr) {
            *error = "catalog: " + err;
        }
        return false;
    }
    if (!flow.load_bindings_file(repo_file("analysis/ui/runtime/p18_flow_bindings.json"),
                                 &err)) {
        if (error != nullptr) {
            *error = "bindings: " + err;
        }
        return false;
    }
    flow.set_catalog(&catalog);
    flow.set_viewport(960.0f, 540.0f);
    flow.set_scale_mode(ScaleMode::Fit);
    return true;
}

std::string text_at(const ScreenRuntime& rt, const std::string& path)
{
    const int idx = rt.find_node(path);
    CHECK_MSG(idx >= 0, "missing node " + path);
    return rt.node_text(idx);
}

void expect_text(const ScreenRuntime& rt, const std::string& path, const std::string& expected)
{
    const std::string actual = text_at(rt, path);
    CHECK_MSG(actual == expected, path + ": got '" + actual + "', expected '" + expected + "'");
}

Visibility visibility_at(const ScreenRuntime& rt, const std::string& path)
{
    const int idx = rt.find_node(path);
    CHECK_MSG(idx >= 0, "missing node " + path);
    return rt.node_visibility(idx);
}

std::string tab_base(int tab)
{
    static const char* kTabNames[kSettingsTabCount] = {"TabBasic", "TabSound", "TabLanguage"};
    return std::string("Root/PanelOverlay/Content/UINavSectionsPanel/") + kTabNames[tab] +
           "/Overlay_Root/";
}

std::string language_child_name(int index)
{
    const std::string key = supported_languages()[static_cast<std::size_t>(index)].display_key;
    return "Lang_" + key.substr(key.find_last_of('_') + 1);
}

int count_language_roots(const ScreenRuntime& rt)
{
    int count = 0;
    for (const WidgetNode& n : rt.model().nodes) {
        if (n.name.rfind("Lang_", 0) == 0) {
            ++count;
        }
    }
    return count;
}

void expect_language_grid(const ScreenRuntime& rt, const std::string& panel_path,
                          const LocalizationStore& loc)
{
    CHECK_EQ(count_language_roots(rt), kSupportedLanguageCount);
    for (int i = 0; i < kSupportedLanguageCount; ++i) {
        const std::string root = panel_path + "/" + language_child_name(i);
        const std::string name = language_display_name(loc, i, "en");
        expect_text(rt, root + "/Overlay_Root/NavButton/NavText", name);
        const Visibility expected =
            i == 0 ? Visibility::Visible : Visibility::Collapsed;
        const Visibility actual = visibility_at(rt, root + "/Overlay_Root/SelectedImage");
        CHECK_MSG(actual == expected,
                  root + "/Overlay_Root/SelectedImage selection mismatch for index " +
                      std::to_string(i));
    }
    expect_text(rt, panel_path + "/" + language_child_name(0) +
                        "/Overlay_Root/NavButton/NavText",
                "English");
}

void expect_settings_rows(const ScreenRuntime& rt, const LocalizationStore& loc)
{
    const auto& specs = setting_item_specs();
    // Recovered English labels from the extracted WB_Setting rows.
    for (int i = 0; i < kSettingItemCount; ++i) {
        const SettingItemSpec& spec = specs[static_cast<std::size_t>(i)];
        if (spec.row_kind == SettingRowKind::None) {
            continue;
        }
        const std::string label = loc.resolve("SYS_05BTN_SET", spec.label_key, "en");
        CHECK(!label.empty());
        expect_text(rt, spec.label_path, label);
    }
    // GetValueText() values recorded in the p49/p02 original captures.
    expect_text(rt, specs[kSettingQuality].value_path, "LOW");
    expect_text(rt, specs[kSettingWindowMode].value_path, "BORDERLESS");
    expect_text(rt, specs[kSettingResolution].value_path, "960\xC3\x97" "720");
    expect_text(rt, specs[kSettingFrameRate].value_path, "30FPS");
    expect_text(rt, specs[kSettingSpecialScreenEffect].value_path, "On");
    expect_text(rt, specs[kSettingTextSpeed].value_path, "Normal");
    expect_text(rt, specs[kSettingLookSensitivity].value_path, "30");
    expect_text(rt, specs[kSettingLookInvert].value_path, "Off");
    expect_text(rt, specs[kSettingSearchFieldOfView].value_path, "80");
    expect_text(rt, specs[kSettingSearchMoveSpeed].value_path, "100%");
    expect_text(rt, specs[kSettingKeyboardLayout].value_path, "QWERTY");
    expect_text(rt, specs[kSettingVolumeMaster].value_path, "100");
    expect_text(rt, specs[kSettingVolumeBGM].value_path, "100");
    expect_text(rt, specs[kSettingVolumeSE].value_path, "100");
    expect_text(rt, specs[kSettingVolumeVoice].value_path, "100");
}

void expect_tab_state(const ScreenRuntime& rt, int active_tab, const LocalizationStore& loc)
{
    for (int t = 0; t < kSettingsTabCount; ++t) {
        const std::string base = tab_base(t);
        const Visibility expected =
            t == active_tab ? Visibility::Visible : Visibility::Collapsed;
        const Visibility actual = visibility_at(rt, base + "SelectedImage");
        CHECK_MSG(actual == expected,
                  base + "SelectedImage visibility mismatch for tab " + std::to_string(t));
        const char* key = t == 0   ? "SYS_05BTN_SET_010"
                          : t == 1 ? "SYS_05BTN_SET_011"
                                   : "SYS_05BTN_SET_012";
        expect_text(rt, base + "Label", loc.resolve("SYS_05BTN_SET", key, "en"));
    }
    const char* desc_key = active_tab == 0   ? "SYS_05BTN_SET_020"
                           : active_tab == 1 ? "SYS_05BTN_SET_021"
                                             : "SYS_05BTN_SET_022";
    expect_text(rt, kSettingsDescriptionPath,
                loc.resolve("SYS_05BTN_SET", desc_key, "en"));
}

void write_artifact(const std::string& content)
{
    if (testfw::out_dir().empty()) {
        return;
    }
    std::error_code ec;
    std::filesystem::create_directories(testfw::out_dir(), ec);
    const std::string path = testfw::out_dir() + "/p88_runtime_content_wiring.txt";
    std::ofstream out(path, std::ios::binary);
    CHECK_MSG(out.good(), path);
    out << content;
    CHECK(out.good());
}

}  // namespace

TEST_CASE("p88_recorded_settings_content_state_matches_original_captures")
{
    WidgetCatalog catalog;
    std::string err;
    CHECK_MSG(catalog.load_repo(DG_UI_REPO_ROOT, &err), "catalog: " + err);
    const LocalizationStore& loc = catalog.localization();

    SettingsContentState state = recorded_settings_content_state("en", 0);
    CHECK_EQ(state.active_tab, 0);
    CHECK_EQ(state.quality_level_count, 3);
    CHECK_EQ(state.text_language, std::string("en"));

    CHECK_EQ(settings_item_value_text(state, loc, kSettingQuality), std::string("LOW"));
    CHECK_EQ(settings_item_value_text(state, loc, kSettingWindowMode),
             std::string("BORDERLESS"));
    CHECK_EQ(settings_item_value_text(state, loc, kSettingResolution),
             std::string("960\xC3\x97" "720"));
    CHECK_EQ(settings_item_value_text(state, loc, kSettingFrameRate),
             std::string("30FPS"));
    CHECK_EQ(settings_item_value_text(state, loc, kSettingTextSpeed),
             std::string("Normal"));
    CHECK_EQ(settings_item_value_text(state, loc, kSettingVolumeMaster), std::string("100"));
    CHECK_EQ(settings_item_value_text(state, loc, kSettingVolumeBGM), std::string("100"));
    CHECK_EQ(settings_item_value_text(state, loc, kSettingVolumeSE), std::string("100"));
    CHECK_EQ(settings_item_value_text(state, loc, kSettingVolumeVoice), std::string("100"));
    CHECK_EQ(settings_item_value_text(state, loc, kSettingLanguage), std::string("English"));
    CHECK_EQ(settings_item_value_text(state, loc, kSettingLookSensitivity),
             std::string("30"));
    CHECK_EQ(settings_item_value_text(state, loc, kSettingLookInvert), std::string("Off"));
    CHECK_EQ(settings_item_value_text(state, loc, kSettingKeyboardLayout),
             std::string("QWERTY"));
    CHECK_EQ(settings_item_value_text(state, loc, kSettingSpecialScreenEffect),
             std::string("On"));
    CHECK_EQ(settings_item_value_text(state, loc, kSettingSearchFieldOfView),
             std::string("80"));
    CHECK_EQ(settings_item_value_text(state, loc, kSettingSearchMoveSpeed),
             std::string("100%"));

    const SettingsContentState sound = recorded_settings_content_state("en", 1);
    CHECK_EQ(sound.active_tab, 1);
    const SettingsContentState language = recorded_settings_content_state("", 2);
    CHECK_EQ(language.active_tab, 2);
    CHECK_EQ(language.text_language, std::string("en"));

    // Label localization follows text_language; captured option values do not.
    const SettingsContentState ja = recorded_settings_content_state("ja", 0);
    CHECK_EQ(settings_item_value_text(ja, loc, kSettingLookSensitivity), std::string("30"));
    const std::string ja_heading = loc.resolve("SYS_05BTN_SET", "SYS_05BTN_SET_000", "ja");
    CHECK(!ja_heading.empty());
    CHECK(ja_heading != loc.resolve("SYS_05BTN_SET", "SYS_05BTN_SET_000", "en"));
}

TEST_CASE("p88_flow_scenarios_compose_real_settings_and_language_content")
{
    WidgetCatalog catalog;
    UiFlowRuntime flow;
    std::string err;
    REQUIRE(load_flow_fixture(catalog, flow, &err));
    const LocalizationStore& loc = catalog.localization();
    const auto& specs = setting_item_specs();

    std::ostringstream artifact;
    artifact << "p88 runtime content wiring (recorded original defaults)\n";

    // ---- settings_basic: WB_Setting General tab ---------------------------
    err.clear();
    CHECK_MSG(flow.apply_scenario("settings_basic", &err), err);
    CHECK_EQ(flow.last_errors().size(), std::size_t{0});
    REQUIRE(flow.stack_size() == 2);
    CHECK_EQ(flow.layer_asset(1), std::string(kSettingScreenAsset));
    const ScreenRuntime* basic = flow.layer(1);
    REQUIRE(basic != nullptr);
    // 191 expanded WB_Setting nodes + 15 x 5 appended language buttons.
    CHECK_EQ(basic->node_count(), 266);
    expect_settings_rows(*basic, loc);
    expect_tab_state(*basic, 0, loc);
    expect_text(*basic, kSettingsHeadingPath, "SETTINGS");
    expect_text(*basic, kSettingsDecidePath, "Confirm");
    expect_text(*basic, kSettingsBackPath, "Back");
    expect_language_grid(*basic, kSettingsLanguagePanelPath, loc);
    CHECK(basic->focused() >= 0);
    CHECK(basic->model().nodes[static_cast<std::size_t>(basic->focused())].path.find(
              "DefaultButton") != std::string::npos);
    // The class-default template texts are gone from every row value.
    for (int i = 0; i < kSettingItemCount; ++i) {
        const SettingItemSpec& spec = specs[static_cast<std::size_t>(i)];
        if (spec.row_kind == SettingRowKind::None) {
            continue;
        }
        const std::string value = text_at(*basic, spec.value_path);
        CHECK_MSG(value != "VALUE", "row " + spec.name + " still shows VALUE");
        CHECK_MSG(value != "50", "row " + spec.name + " still shows 50");
    }
    artifact << "settings_basic: nodes=266 tab=0 "
             << "quality=" << text_at(*basic, specs[kSettingQuality].value_path)
             << " window=" << text_at(*basic, specs[kSettingWindowMode].value_path)
             << " resolution=" << text_at(*basic, specs[kSettingResolution].value_path)
             << " fps=" << text_at(*basic, specs[kSettingFrameRate].value_path)
             << " effect=" << text_at(*basic, specs[kSettingSpecialScreenEffect].value_path)
             << " text=" << text_at(*basic, specs[kSettingTextSpeed].value_path)
             << " sensitivity=" << text_at(*basic, specs[kSettingLookSensitivity].value_path)
             << " invert=" << text_at(*basic, specs[kSettingLookInvert].value_path)
             << " fov=" << text_at(*basic, specs[kSettingSearchFieldOfView].value_path)
             << " speed=" << text_at(*basic, specs[kSettingSearchMoveSpeed].value_path)
             << " keyboard=" << text_at(*basic, specs[kSettingKeyboardLayout].value_path)
             << "\n";

    // Re-applying the scenario stays stable (appended children are replaced).
    err.clear();
    CHECK_MSG(flow.apply_scenario("settings_basic", &err), err);
    CHECK_EQ(flow.layer(1)->node_count(), 266);
    CHECK_EQ(flow.last_errors().size(), std::size_t{0});

    // ---- settings_sound: WB_Setting Sound tab -----------------------------
    err.clear();
    CHECK_MSG(flow.apply_scenario("settings_sound", &err), err);
    const ScreenRuntime* sound = flow.layer(1);
    REQUIRE(sound != nullptr);
    CHECK_EQ(sound->node_count(), 266);
    expect_settings_rows(*sound, loc);
    expect_tab_state(*sound, 1, loc);
    expect_text(*sound, kSettingsDecidePath, "Confirm");
    expect_text(*sound, kSettingsBackPath, "Back");
    expect_language_grid(*sound, kSettingsLanguagePanelPath, loc);
    artifact << "settings_sound: nodes=266 tab=1 master="
             << text_at(*sound, specs[kSettingVolumeMaster].value_path)
             << " bgm=" << text_at(*sound, specs[kSettingVolumeBGM].value_path)
             << " se=" << text_at(*sound, specs[kSettingVolumeSE].value_path)
             << " voice=" << text_at(*sound, specs[kSettingVolumeVoice].value_path) << "\n";

    // ---- settings_language: WB_Setting Language tab -----------------------
    err.clear();
    CHECK_MSG(flow.apply_scenario("settings_language", &err), err);
    const ScreenRuntime* language = flow.layer(1);
    REQUIRE(language != nullptr);
    CHECK_EQ(language->node_count(), 266);
    expect_settings_rows(*language, loc);
    expect_tab_state(*language, 2, loc);
    expect_language_grid(*language, kSettingsLanguagePanelPath, loc);
    artifact << "settings_language: nodes=266 tab=2 languages="
             << count_language_roots(*language) << " selected=English\n";

    // ---- settings_confirm: confirm dialog over WB_Setting -----------------
    // Before the p88 wiring this scenario showed the untouched template rows
    // (VALUE / 50) on the settings layer beneath the dialog.
    err.clear();
    CHECK_MSG(flow.apply_scenario("settings_confirm", &err), err);
    REQUIRE(flow.stack_size() == 3);
    CHECK_EQ(flow.layer_asset(1), std::string(kSettingScreenAsset));
    const ScreenRuntime* under = flow.layer(1);
    REQUIRE(under != nullptr);
    CHECK_EQ(under->node_count(), 266);
    expect_settings_rows(*under, loc);
    expect_tab_state(*under, 0, loc);
    expect_text(*under, kSettingsHeadingPath, "SETTINGS");
    const ScreenRuntime* confirm = flow.top();
    REQUIRE(confirm != nullptr);
    expect_text(*confirm, "CanvasPanel_12/DialogBox/MessageBorder/SizeBox_0/MessageText",
                "Apply settings?");
    artifact << "settings_confirm: settings layer nodes=266 "
             << "resolution=" << text_at(*under, specs[kSettingResolution].value_path)
             << " sensitivity=" << text_at(*under, specs[kSettingLookSensitivity].value_path)
             << " speed=" << text_at(*under, specs[kSettingSearchMoveSpeed].value_path)
             << " dialog=Apply settings?\n";

    // ---- language_select: WB_LanguageSelect -------------------------------
    err.clear();
    CHECK_MSG(flow.apply_scenario("language_select", &err), err);
    REQUIRE(flow.stack_size() == 1);
    CHECK_EQ(flow.layer_asset(0), std::string(kLanguageSelectScreenAsset));
    const ScreenRuntime* select = flow.layer(0);
    REQUIRE(select != nullptr);
    // 9 expanded WB_LanguageSelect nodes + 15 x 5 appended language buttons.
    CHECK_EQ(select->node_count(), 84);
    expect_language_grid(*select, kLanguageSelectButtonBoxPath, loc);
    expect_text(*select, kLanguageSelectDecidePath, "Confirm");
    CHECK(select->focused() >= 0);
    artifact << "language_select: nodes=84 languages=" << count_language_roots(*select)
             << " selected=English decide=Confirm\n";

    // ---- boot: WB_Boot has no runtime-content target, scenario unchanged --
    err.clear();
    CHECK_MSG(flow.apply_scenario("boot", &err), err);
    REQUIRE(flow.stack_size() == 1);
    CHECK_EQ(flow.layer_asset(0), std::string("WB_Boot"));
    CHECK_EQ(flow.last_errors().size(), std::size_t{0});
    artifact << "boot: asset=WB_Boot layers=1 (no settings/language content target)\n";

    // A direct runtime-content call over a non-settings screen is a no-op.
    const int boot_nodes = flow.layer(0)->node_count();
    CHECK(flow.apply_runtime_content(0, &err));
    CHECK_EQ(flow.layer(0)->node_count(), boot_nodes);
    artifact << "errors=" << flow.last_errors().size() << "\n";
    write_artifact(artifact.str());
}

TEST_CASE("p88_flow_runtime_content_follows_flow_language")
{
    WidgetCatalog catalog;
    UiFlowRuntime flow;
    std::string err;
    REQUIRE(load_flow_fixture(catalog, flow, &err));
    const LocalizationStore& loc = catalog.localization();
    const auto& specs = setting_item_specs();

    flow.set_language("ja");
    err.clear();
    CHECK_MSG(flow.apply_scenario("settings_basic", &err), err);
    const ScreenRuntime* rt = flow.layer(1);
    REQUIRE(rt != nullptr);
    CHECK_EQ(rt->node_count(), 266);
    // Labels/tabs/heading localize to ja; numeric and option values stay as
    // recorded (LOW / 30 / 80 / 100% / 960x720).
    expect_text(*rt, kSettingsHeadingPath,
                loc.resolve("SYS_05BTN_SET", "SYS_05BTN_SET_000", "ja"));
    expect_text(*rt, kSettingsDescriptionPath,
                loc.resolve("SYS_05BTN_SET", "SYS_05BTN_SET_020", "ja"));
    expect_text(*rt, tab_base(0) + "Label",
                loc.resolve("SYS_05BTN_SET", "SYS_05BTN_SET_010", "ja"));
    expect_text(*rt, kSettingsDecidePath,
                loc.resolve("SYS_05BTN_SET", "SYS_05BTN_SET_051", "ja"));
    expect_text(*rt, specs[kSettingQuality].label_path,
                loc.resolve("SYS_05BTN_SET", "SYS_05BTN_SET_030", "ja"));
    expect_text(*rt, specs[kSettingLookSensitivity].value_path, "30");
    expect_text(*rt, specs[kSettingSearchFieldOfView].value_path, "80");
    expect_text(*rt, specs[kSettingSearchMoveSpeed].value_path, "100%");
    expect_text(*rt, std::string(kSettingsLanguagePanelPath) + "/" + language_child_name(1) +
                        "/Overlay_Root/NavButton/NavText",
                language_display_name(loc, 1, "ja"));
}
