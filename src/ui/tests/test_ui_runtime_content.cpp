// Wave-5 p18 helper (agent-8): host tests for the data-driven runtime content
// composition of the real extracted WB_Setting and WB_LanguageSelect screens.
//
// Everything under test consumes committed derived artifacts only:
//   analysis/ui/layouts (WidgetCatalog), data/localization/localization.json
//   and the native BCS_ViewModel_Setting rules documented in
//   docs/ui/p18_agent8_content.md. No game binaries/assets are read here.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

#include "test_framework.h"
#include "ui/flow/ui_runtime_content.h"

using namespace dg::ui;
using namespace dg::ui::flow;

#ifndef DG_UI_REPO_ROOT
#define DG_UI_REPO_ROOT "."
#endif

namespace {

constexpr const char* kLangPrefixSelect =
    "Root/Content/LanguageSizeBox/LanguageButtonBox/Lang_";

const char* const kExpectedLanguageNames[kSupportedLanguageCount] = {
    "English",   "\xE6\x97\xA5\xE6\x9C\xAC\xE8\xAA\x9E",
    "\xE7\xAE\x80\xE4\xBD\x93\xE4\xB8\xAD\xE6\x96\x87",
    "\xE7\xB9\x81\xE9\xAB\x94\xE4\xB8\xAD\xE6\x96\x87",
    "\xED\x95\x9C\xEA\xB5\xAD\xEC\x96\xB4",
    "\xD0\xA0\xD1\x83\xD1\x81\xD1\x81\xD0\xBA\xD0\xB8\xD0\xB9",
    "Fran\xC3\xA7" "ais",
    "Deutsch",
    "Espa\xC3\xB1" "ol (Espa\xC3\xB1" "a)",
    "Espa\xC3\xB1" "ol (Latinoam\xC3\xA9" "rica)",
    "Italiano",
    "Portugu\xC3\xAAs (Brasil)",
    "Polski",
    "T\xC3\xBC" "rk\xC3\xA7" "e",
    "\xE0\xB9\x84\xE0\xB8\x97\xE0\xB8\xA2",
};

bool load_catalog(WidgetCatalog& catalog)
{
    std::string error;
    const bool ok = catalog.load_repo(DG_UI_REPO_ROOT, &error);
    CHECK_MSG(ok, "WidgetCatalog::load_repo failed: " + error);
    CHECK(!catalog.packages().empty());
    return ok;
}

void load_screen(ScreenRuntime& runtime, WidgetCatalog& catalog, const char* asset)
{
    InstantiateOptions options;
    options.language = "en";
    std::string error;
    const bool ok = runtime.load_extracted(catalog, asset, options, &error);
    CHECK_MSG(ok, std::string("load_extracted(") + asset + ") failed: " + error);
    CHECK(runtime.ready());
}

SettingsContentState make_state()
{
    SettingsContentState state;
    state.selected.fill(0);
    state.active_tab = 0;
    state.quality_level_count = 3;
    state.text_language = "en";
    state.resolution_mode_default = {{1280, 720}, {1920, 1080}, {2560, 1440}};
    state.resolution_mode_two = {{1600, 900}, {1920, 1080}};
    state.search_fov_min = 70;
    state.search_fov_max = 110;
    state.search_fov_step = 1;
    state.search_move_speed_min = 50;
    state.search_move_speed_max = 130;
    state.search_move_speed_step = 10;
    return state;
}

std::string language_suffix(int index)
{
    const std::string key =
        supported_languages()[static_cast<std::size_t>(index)].display_key;
    return key.substr(key.find_last_of('_') + 1);
}

void write_artifact(const char* name, const std::string& content)
{
    if (testfw::out_dir().empty()) {
        return;
    }
    std::error_code ec;
    std::filesystem::create_directories(testfw::out_dir(), ec);
    const std::string path = testfw::out_dir() + "/" + name;
    std::ofstream out(path, std::ios::binary);
    CHECK_MSG(out.good(), path);
    out << content;
    CHECK(out.good());
}

bool rect_inside(const UIRect& inner, const UIRect& outer, float eps = 0.5f)
{
    return inner.x >= outer.x - eps && inner.y >= outer.y - eps &&
           inner.x + inner.w <= outer.x + outer.w + eps &&
           inner.y + inner.h <= outer.y + outer.h + eps;
}

bool rects_overlap(const UIRect& a, const UIRect& b)
{
    const float x0 = std::max(a.x, b.x);
    const float y0 = std::max(a.y, b.y);
    const float x1 = std::min(a.x + a.w, b.x + b.w);
    const float y1 = std::min(a.y + a.h, b.y + b.h);
    return x1 - x0 > 0.01f && y1 - y0 > 0.01f;
}

std::string format_rect(const UIRect& r)
{
    std::ostringstream os;
    os.precision(3);
    os << std::fixed << r.x << "," << r.y << "," << r.w << "," << r.h;
    return os.str();
}

void check_uniform_grid_15(const ScreenRuntime& runtime, int panel_node,
                           const std::vector<int>& buttons, std::ostringstream& audit)
{
    CHECK_EQ(static_cast<int>(buttons.size()), kSupportedLanguageCount);
    CHECK_GE(panel_node, 0);
    const UIRect panel = runtime.node_rect(panel_node);
    CHECK_MSG(panel.w > 0.0f && panel.h > 0.0f,
              "language grid panel was not arranged: " + format_rect(panel));
    // 15 children -> cols = 4 (smallest cols with cols^2 >= 15), rows = 4.
    const int cols = 4;
    const int rows = 4;
    const float cell_w = panel.w / static_cast<float>(cols);
    const float cell_h = panel.h / static_cast<float>(rows);
    for (int i = 0; i < kSupportedLanguageCount; ++i) {
        const int node = buttons[static_cast<std::size_t>(i)];
        CHECK_GE(node, 0);
        const UIRect r = runtime.node_rect(node);
        const int col = i % cols;
        const int row = i / cols;
        std::ostringstream ctx;
        ctx << "button " << i << " rect=" << format_rect(r)
            << " panel=" << format_rect(panel);
        CHECK_MSG(r.w > 0.0f && r.h > 0.0f, "empty button rect: " + ctx.str());
        CHECK_MSG(std::abs(r.x - (panel.x + static_cast<float>(col) * cell_w + 10.0f)) <= 0.5f,
                  "x mismatch: " + ctx.str());
        CHECK_MSG(std::abs(r.y - (panel.y + static_cast<float>(row) * cell_h + 10.0f)) <= 0.5f,
                  "y mismatch: " + ctx.str());
        CHECK_MSG(std::abs(r.w - (cell_w - 20.0f)) <= 0.5f,
                  "w != cell_w-20: " + ctx.str());
        CHECK_MSG(std::abs(r.h - (cell_h - 20.0f)) <= 0.5f,
                  "h != cell_h-20: " + ctx.str());
        CHECK_MSG(rect_inside(r, panel), "button outside panel: " + ctx.str());
        for (int j = 0; j < i; ++j) {
            CHECK_MSG(!rects_overlap(r, runtime.node_rect(buttons[static_cast<std::size_t>(j)])),
                      "overlapping buttons: " + ctx.str());
        }
        audit << "  button[" << i << "] node=" << node << " rect=" << format_rect(r)
              << " cell=(" << col << "," << row << ")\n";
    }
    audit << "  panel node=" << panel_node << " rect=" << format_rect(panel)
          << " cell=" << cell_w << "x" << cell_h << "\n";
}

}  // namespace

TEST_CASE("p18_agent8_static_metadata_matches_real_extracted_layouts")
{
    WidgetCatalog catalog;
    load_catalog(catalog);
    CHECK(catalog.find_package(kSettingScreenAsset) != nullptr);
    CHECK(catalog.find_package(kLanguageSelectScreenAsset) != nullptr);
    CHECK(catalog.find_package(kLanguageChoiceAsset) != nullptr);
    const LocalizationStore& loc = catalog.localization();
    CHECK(loc.has_key("SYS_05BTN_SET", "SYS_05BTN_SET_000"));
    CHECK(loc.has_key("SYS_05BTN_LNG", "SYS_05BTN_LNG_000"));

    // Item specs: 0..15, only item 9 (Language) has no row.
    const auto& specs = setting_item_specs();
    CHECK_EQ(static_cast<int>(specs.size()), kSettingItemCount);
    int rows = 0;
    for (int i = 0; i < kSettingItemCount; ++i) {
        const SettingItemSpec& spec = specs[static_cast<std::size_t>(i)];
        CHECK_EQ(spec.index, i);
        CHECK(!spec.name.empty());
        const SettingItemSpec* found = find_setting_item(i);
        CHECK(found != nullptr);
        CHECK_EQ(found->name, spec.name);
        if (i == kSettingLanguage) {
            CHECK(spec.row_kind == SettingRowKind::None);
            CHECK(spec.tab == 2);
            CHECK(spec.value_mode == SettingValueMode::LanguageTexts);
            continue;
        }
        ++rows;
        CHECK(spec.row_kind != SettingRowKind::None);
        CHECK(!spec.row_path.empty());
        CHECK(!spec.label_key.empty());
        CHECK(!spec.value_path.empty());
        CHECK(!spec.label_path.empty());
        CHECK(loc.has_key("SYS_05BTN_SET", spec.label_key));
    }
    CHECK_EQ(rows, kSettingsRowCount);
    CHECK(find_setting_item(-1) == nullptr);
    CHECK(find_setting_item(kSettingItemCount) == nullptr);

    ScreenRuntime settings;
    load_screen(settings, catalog, kSettingScreenAsset);
    CHECK_EQ(settings.node_count(), 191);
    for (int i = 0; i < kSettingItemCount; ++i) {
        const SettingItemSpec& spec = specs[static_cast<std::size_t>(i)];
        if (spec.row_kind == SettingRowKind::None) {
            continue;
        }
        const int row = settings.find_node(spec.row_path);
        const int label = settings.find_node(spec.label_path);
        const int value = settings.find_node(spec.value_path);
        CHECK_MSG(row >= 0, "missing row " + spec.row_path);
        CHECK_MSG(label >= 0, "missing label " + spec.label_path);
        CHECK_MSG(value >= 0, "missing value " + spec.value_path);
        const std::string resolved = loc.resolve("SYS_05BTN_SET", spec.label_key, "en");
        CHECK(!resolved.empty());
        CHECK_EQ(settings.node_text(label), resolved);
    }
    // Real extracted paths for the non-row targets used by the composer.
    CHECK_GE(settings.find_node(kSettingsSwitcherPath), 0);
    CHECK_GE(settings.find_node(kSettingsDescriptionPath), 0);
    CHECK_GE(settings.find_node(kSettingsHeadingPath), 0);
    CHECK_GE(settings.find_node(kSettingsDecidePath), 0);
    CHECK_GE(settings.find_node(kSettingsBackPath), 0);
    CHECK_GE(settings.find_node(kSettingsLanguagePanelPath), 0);

    ScreenRuntime language_select;
    load_screen(language_select, catalog, kLanguageSelectScreenAsset);
    CHECK_EQ(language_select.node_count(), 9);
    CHECK_GE(language_select.find_node(kLanguageSelectButtonBoxPath), 0);
    CHECK_GE(language_select.find_node(kLanguageSelectDecidePath), 0);
    const int decide = language_select.find_node(kLanguageSelectDecidePath);
    CHECK_EQ(language_select.node_text(decide), std::string("Confirm"));

    // 15 supported languages in DefaultGame.ini order with SYS_05BTN_LNG keys.
    const auto& languages = supported_languages();
    CHECK_EQ(static_cast<int>(languages.size()), kSupportedLanguageCount);
    for (int i = 0; i < kSupportedLanguageCount; ++i) {
        const LanguageSpec& l = languages[static_cast<std::size_t>(i)];
        const std::string suffix = "SYS_05BTN_LNG_" + std::string(i < 10 ? "0" : "") +
                                   std::to_string(i) + "0";
        CHECK_EQ(std::string(l.display_key), suffix);
        CHECK(loc.has_key("SYS_05BTN_LNG", l.display_key));
        CHECK_EQ(language_display_name(loc, i, "en"),
                 std::string(kExpectedLanguageNames[i]));
        CHECK_EQ(language_display_name(loc, i, "ja"),
                 std::string(kExpectedLanguageNames[i]));
        // Every row label key resolves in every supported localization locale.
        for (int item = 0; item < kSettingItemCount; ++item) {
            const SettingItemSpec& spec = specs[static_cast<std::size_t>(item)];
            if (spec.row_kind == SettingRowKind::None) {
                continue;
            }
            const std::string text = loc.resolve("SYS_05BTN_SET", spec.label_key,
                                                 normalize_content_language(l.code));
            CHECK_MSG(!text.empty(), std::string("missing label ") + spec.label_key +
                                         " for locale " + l.localization_code);
        }
    }
    CHECK_EQ(language_display_name(loc, -1, "en"), std::string());
    CHECK_EQ(language_display_name(loc, kSupportedLanguageCount, "en"), std::string());

    CHECK_EQ(normalize_content_language(""), std::string("en"));
    CHECK_EQ(normalize_content_language("JA"), std::string("ja"));
    CHECK_EQ(normalize_content_language("es-ES"), std::string("es"));
    CHECK_EQ(normalize_content_language("es_ES"), std::string("es"));
    CHECK_EQ(normalize_content_language("zh_Hans"), std::string("zh-hans"));
    CHECK_EQ(normalize_content_language("pt-BR"), std::string("pt-br"));
}

TEST_CASE("p18_agent8_value_text_matches_native_get_value_text")
{
    WidgetCatalog catalog;
    load_catalog(catalog);
    const LocalizationStore& loc = catalog.localization();
    SettingsContentState state = make_state();

    // GetOptionTexts(0): count == 3 -> keys 075/076/077; other counts -> LEVEL n.
    auto options = settings_item_options(state, loc, kSettingQuality);
    CHECK_EQ(options.size(), std::size_t{3});
    CHECK_EQ(options[0].key, std::string("SYS_05BTN_SET_075"));
    CHECK_EQ(options[0].text, std::string("LOW"));
    CHECK_EQ(options[1].text, std::string("MEDIUM"));
    CHECK_EQ(options[2].text, std::string("HIGH"));
    state.selected[kSettingQuality] = 2;
    CHECK_EQ(settings_item_value_text(state, loc, kSettingQuality), std::string("HIGH"));
    state.selected[kSettingQuality] = 5;
    CHECK_EQ(settings_item_value_text(state, loc, kSettingQuality), std::string());
    state.quality_level_count = 5;
    options = settings_item_options(state, loc, kSettingQuality);
    CHECK_EQ(options.size(), std::size_t{5});
    CHECK_EQ(options[0].text, std::string("LEVEL 1"));
    CHECK_EQ(options[4].text, std::string("LEVEL 5"));
    CHECK_EQ(options[0].key, std::string());
    state.selected[kSettingQuality] = 4;
    CHECK_EQ(settings_item_value_text(state, loc, kSettingQuality), std::string("LEVEL 5"));
    state.quality_level_count = 0;
    CHECK(settings_item_options(state, loc, kSettingQuality).empty());
    CHECK_EQ(settings_item_value_text(state, loc, kSettingQuality), std::string());
    state.quality_level_count = 3;

    // GetOptionTexts(1): keys 078, 079, 080 (WINDOWED, FULLSCREEN, BORDERLESS).
    // Native GetWindowModeOptions returns WINDOWED, BORDERLESS, FULLSCREEN;
    // this conflict is recorded in docs/ui/p18_agent8_content.md.
    options = settings_item_options(state, loc, kSettingWindowMode);
    CHECK_EQ(options.size(), std::size_t{3});
    CHECK_EQ(options[0].key, std::string("SYS_05BTN_SET_078"));
    CHECK_EQ(options[1].key, std::string("SYS_05BTN_SET_079"));
    CHECK_EQ(options[2].key, std::string("SYS_05BTN_SET_080"));
    CHECK_EQ(options[0].text, std::string("WINDOWED"));
    CHECK_EQ(options[1].text, std::string("FULLSCREEN"));
    CHECK_EQ(options[2].text, std::string("BORDERLESS"));
    state.selected[kSettingWindowMode] = 1;
    CHECK_EQ(settings_item_value_text(state, loc, kSettingWindowMode), std::string("FULLSCREEN"));
    state.selected[kSettingWindowMode] = 2;
    CHECK_EQ(settings_item_value_text(state, loc, kSettingWindowMode), std::string("BORDERLESS"));
    state.selected[kSettingWindowMode] = 3;
    CHECK_EQ(settings_item_value_text(state, loc, kSettingWindowMode), std::string());

    // GetOptionTexts(3) FrameRate 081..083; (4) TextSpeed 084..087.
    options = settings_item_options(state, loc, kSettingFrameRate);
    CHECK_EQ(options.size(), std::size_t{3});
    CHECK_EQ(options[2].key, std::string("SYS_05BTN_SET_083"));
    CHECK_EQ(options[2].text, std::string("V-Sync"));
    state.selected[kSettingFrameRate] = 0;
    CHECK_EQ(settings_item_value_text(state, loc, kSettingFrameRate), std::string("30FPS"));
    options = settings_item_options(state, loc, kSettingTextSpeed);
    CHECK_EQ(options.size(), std::size_t{4});
    CHECK_EQ(options[0].text, std::string("Slow"));
    CHECK_EQ(options[1].text, std::string("Normal"));
    CHECK_EQ(options[2].text, std::string("Fast"));
    CHECK_EQ(options[3].text, std::string("MAX"));
    state.selected[kSettingTextSpeed] = 3;
    CHECK_EQ(settings_item_value_text(state, loc, kSettingTextSpeed), std::string("MAX"));

    // (11) LookInvert and (13) SpecialScreenEffect load 038 (Off) then 037 (On).
    for (const int item : {static_cast<int>(kSettingLookInvert),
                           static_cast<int>(kSettingSpecialScreenEffect)}) {
        options = settings_item_options(state, loc, item);
        CHECK_EQ(options.size(), std::size_t{2});
        CHECK_EQ(options[0].key, std::string("SYS_05BTN_SET_038"));
        CHECK_EQ(options[1].key, std::string("SYS_05BTN_SET_037"));
        CHECK_EQ(options[0].text, std::string("Off"));
        CHECK_EQ(options[1].text, std::string("On"));
        state.selected[static_cast<std::size_t>(item)] = 0;
        CHECK_EQ(settings_item_value_text(state, loc, item), std::string("Off"));
        state.selected[static_cast<std::size_t>(item)] = 1;
        CHECK_EQ(settings_item_value_text(state, loc, item), std::string("On"));
        state.selected[static_cast<std::size_t>(item)] = 2;
        CHECK_EQ(settings_item_value_text(state, loc, item), std::string());
    }

    // (12) KeyboardLayout: fallback enum order + ZQSD literal, override honoured.
    options = settings_item_options(state, loc, kSettingKeyboardLayout);
    CHECK_EQ(options.size(), std::size_t{5});
    CHECK_EQ(options[0].text, std::string("QWERTY"));
    CHECK_EQ(options[1].text, std::string("COLEMAK"));
    CHECK_EQ(options[2].text, std::string("DVORAK"));
    CHECK_EQ(options[3].text, std::string("ZQSD"));
    CHECK_EQ(options[4].text, std::string("AZERTY"));
    CHECK_EQ(options[4].key, std::string("SYS_05BTN_SET_074"));
    state.selected[kSettingKeyboardLayout] = 3;
    CHECK_EQ(settings_item_value_text(state, loc, kSettingKeyboardLayout), std::string("ZQSD"));
    state.keyboard_layout_options = {"Runtime A", "Runtime B"};
    options = settings_item_options(state, loc, kSettingKeyboardLayout);
    CHECK_EQ(options.size(), std::size_t{2});
    CHECK_EQ(options[1].text, std::string("Runtime B"));
    CHECK_EQ(settings_item_value_text(state, loc, kSettingKeyboardLayout), std::string());
    state.selected[kSettingKeyboardLayout] = 1;
    CHECK_EQ(settings_item_value_text(state, loc, kSettingKeyboardLayout),
             std::string("Runtime B"));
    state.keyboard_layout_options.clear();

    // (2) Resolution: "%d×%d" (U+00D7) from +0x110 (default) or +0x120
    // (window mode index 2 == BORDERLESS).
    state.selected[kSettingWindowMode] = 1;
    state.selected[kSettingResolution] = 2;
    options = settings_item_options(state, loc, kSettingResolution);
    CHECK_EQ(options.size(), std::size_t{3});
    CHECK_EQ(options[0].text, std::string("1280\xC3\x97" "720"));
    CHECK_EQ(options[2].text, std::string("2560\xC3\x97" "1440"));
    CHECK_EQ(settings_item_value_text(state, loc, kSettingResolution),
             std::string("2560\xC3\x97" "1440"));
    state.selected[kSettingWindowMode] = 2;
    state.selected[kSettingResolution] = 1;
    options = settings_item_options(state, loc, kSettingResolution);
    CHECK_EQ(options.size(), std::size_t{2});
    CHECK_EQ(settings_item_value_text(state, loc, kSettingResolution),
             std::string("1920\xC3\x97" "1080"));
    state.selected[kSettingResolution] = 2;
    CHECK_EQ(settings_item_value_text(state, loc, kSettingResolution), std::string());
    // No ASCII 'x' is used by the formatter.
    const std::string formatted = "1920\xC3\x97" "1080";
    CHECK(formatted.find('x') == std::string::npos);
    state.resolution_mode_default.clear();
    state.resolution_mode_two.clear();
    CHECK(settings_item_options(state, loc, kSettingResolution).empty());
    CHECK_EQ(settings_item_value_text(state, loc, kSettingResolution), std::string());

    // (9) Language: 15 subsystem entries keyed SYS_05BTN_LNG_000..140.
    options = settings_item_options(state, loc, kSettingLanguage);
    CHECK_EQ(options.size(), std::size_t{15});
    CHECK_EQ(options[0].key, std::string("SYS_05BTN_LNG_000"));
    CHECK_EQ(options[2].text, std::string(kExpectedLanguageNames[2]));
    state.selected[kSettingLanguage] = 2;
    CHECK_EQ(settings_item_value_text(state, loc, kSettingLanguage),
             std::string(kExpectedLanguageNames[2]));
    state.selected[kSettingLanguage] = 15;
    CHECK_EQ(settings_item_value_text(state, loc, kSettingLanguage), std::string());

    // Numeric items 5..8, 10, 14 render a plain number; item 15 uses "%d%%".
    state.selected[kSettingVolumeMaster] = 100;
    state.selected[kSettingVolumeBGM] = 0;
    state.selected[kSettingVolumeSE] = 35;
    state.selected[kSettingVolumeVoice] = 7;
    state.selected[kSettingLookSensitivity] = 50;
    state.selected[kSettingSearchFieldOfView] = 90;
    state.selected[kSettingSearchMoveSpeed] = 110;
    CHECK(settings_item_options(state, loc, kSettingVolumeMaster).empty());
    CHECK(settings_item_options(state, loc, kSettingLookSensitivity).empty());
    CHECK(settings_item_options(state, loc, kSettingSearchFieldOfView).empty());
    CHECK(settings_item_options(state, loc, kSettingSearchMoveSpeed).empty());
    CHECK_EQ(settings_item_value_text(state, loc, kSettingVolumeMaster), std::string("100"));
    CHECK_EQ(settings_item_value_text(state, loc, kSettingVolumeBGM), std::string("0"));
    CHECK_EQ(settings_item_value_text(state, loc, kSettingVolumeSE), std::string("35"));
    CHECK_EQ(settings_item_value_text(state, loc, kSettingVolumeVoice), std::string("7"));
    CHECK_EQ(settings_item_value_text(state, loc, kSettingLookSensitivity), std::string("50"));
    CHECK_EQ(settings_item_value_text(state, loc, kSettingSearchFieldOfView), std::string("90"));
    CHECK_EQ(settings_item_value_text(state, loc, kSettingSearchMoveSpeed), std::string("110%"));
    // Static range metadata recovered from the extracted row properties.
    const SettingItemSpec* fov = find_setting_item(kSettingSearchFieldOfView);
    const SettingItemSpec* move = find_setting_item(kSettingSearchMoveSpeed);
    const SettingItemSpec* sens = find_setting_item(kSettingLookSensitivity);
    CHECK(fov != nullptr && move != nullptr && sens != nullptr);
    CHECK(sens->row_kind == SettingRowKind::Volume);
    CHECK(sens->range_source == SettingRangeSource::NativeConstant);
    CHECK_EQ(sens->min_value, 10);
    CHECK_EQ(sens->max_value, 100);
    CHECK_EQ(sens->step, 10);
    CHECK(fov->range_source == SettingRangeSource::ExtractedRowDefault);
    CHECK_EQ(fov->min_value, 70);
    CHECK_EQ(fov->max_value, 110);
    CHECK_EQ(fov->step, 0);
    CHECK(move->range_source == SettingRangeSource::ExtractedRowDefault);
    CHECK_EQ(move->min_value, 50);
    CHECK_EQ(move->max_value, 130);
    CHECK_EQ(move->step, 10);
    for (int item : {static_cast<int>(kSettingVolumeMaster),
                     static_cast<int>(kSettingVolumeBGM),
                     static_cast<int>(kSettingVolumeSE),
                     static_cast<int>(kSettingVolumeVoice)}) {
        const SettingItemSpec* spec = find_setting_item(item);
        CHECK(spec != nullptr);
        CHECK(spec->range_source == SettingRangeSource::NativeConstant);
        CHECK_EQ(spec->min_value, 0);
        CHECK_EQ(spec->max_value, 100);
        CHECK_EQ(spec->step, 1);
    }

    // Out-of-range item indexes.
    CHECK(settings_item_options(state, loc, -1).empty());
    CHECK(settings_item_options(state, loc, kSettingItemCount).empty());
    CHECK_EQ(settings_item_value_text(state, loc, -1), std::string());
    CHECK_EQ(settings_item_value_text(state, loc, kSettingItemCount), std::string());

    // Localized option text follows state.text_language.
    state.text_language = "ja";
    state.selected[kSettingQuality] = 0;
    CHECK_EQ(settings_item_value_text(state, loc, kSettingQuality),
             loc.resolve("SYS_05BTN_SET", "SYS_05BTN_SET_075", "ja"));
    state.text_language = "en";
}

TEST_CASE("p18_agent8_apply_settings_content_to_real_layout")
{
    WidgetCatalog catalog;
    load_catalog(catalog);
    const LocalizationStore& loc = catalog.localization();
    ScreenRuntime runtime;
    load_screen(runtime, catalog, kSettingScreenAsset);
    CHECK_EQ(runtime.node_count(), 191);

    SettingsContentState state = make_state();
    state.active_tab = 2;
    state.selected[kSettingQuality] = 1;
    state.selected[kSettingWindowMode] = 2;
    state.selected[kSettingResolution] = 1;
    state.selected[kSettingFrameRate] = 2;
    state.selected[kSettingSpecialScreenEffect] = 1;
    state.selected[kSettingTextSpeed] = 3;
    state.selected[kSettingLookSensitivity] = 40;
    state.selected[kSettingLookInvert] = 0;
    state.selected[kSettingSearchFieldOfView] = 90;
    state.selected[kSettingSearchMoveSpeed] = 110;
    state.selected[kSettingKeyboardLayout] = 3;
    state.selected[kSettingVolumeMaster] = 80;
    state.selected[kSettingVolumeBGM] = 70;
    state.selected[kSettingVolumeSE] = 60;
    state.selected[kSettingVolumeVoice] = 50;
    state.selected[kSettingLanguage] = 2;

    SettingsBindingReport report;
    std::string error;
    const bool ok = apply_settings_content(runtime, catalog, state, &report, &error);
    CHECK_MSG(ok, error);
    CHECK(error.empty());
    CHECK_EQ(report.node_count_after, 191 + 15 * 5);
    CHECK_EQ(runtime.node_count(), 266);
    CHECK_EQ(report.language_buttons.size(), std::size_t{kSupportedLanguageCount});

    struct ExpectedRow {
        int item;
        const char* label_en;
        const char* value;
    };
    const ExpectedRow expected_rows[] = {
        {kSettingQuality, "Graphics Quality", "MEDIUM"},
        {kSettingWindowMode, "Display Settings", "BORDERLESS"},
        {kSettingResolution, "Resolution", "1920\xC3\x97" "1080"},
        {kSettingFrameRate, "Frame Rate", "V-Sync"},
        {kSettingSpecialScreenEffect, "Special Effects", "On"},
        {kSettingTextSpeed, "Text Speed", "MAX"},
        {kSettingVolumeMaster, "Master Volume", "80"},
        {kSettingVolumeBGM, "Music", "70"},
        {kSettingVolumeSE, "Sound Effects", "60"},
        {kSettingVolumeVoice, "Voice", "50"},
        {kSettingLookSensitivity, "Camera Sensitivity", "40"},
        {kSettingLookInvert, "Invert Camera", "Off"},
        {kSettingKeyboardLayout, "Keyboard", "ZQSD"},
        {kSettingSearchFieldOfView, "Exploration FOV", "90"},
        {kSettingSearchMoveSpeed, "Movement Speed", "110%"},
    };
    std::ostringstream audit;
    for (const ExpectedRow& row : expected_rows) {
        const SettingItemSpec* spec = find_setting_item(row.item);
        CHECK(spec != nullptr);
        const int row_node = report.row_nodes[static_cast<std::size_t>(row.item)];
        const int label_node = report.label_nodes[static_cast<std::size_t>(row.item)];
        const int value_node = report.value_nodes[static_cast<std::size_t>(row.item)];
        CHECK_MSG(row_node >= 0 && row_node == runtime.find_node(spec->row_path),
                  "row node mismatch for " + spec->name);
        CHECK_MSG(label_node >= 0 && label_node == runtime.find_node(spec->label_path),
                  "label node mismatch for " + spec->name);
        CHECK_MSG(value_node >= 0 && value_node == runtime.find_node(spec->value_path),
                  "value node mismatch for " + spec->name);
        CHECK_EQ(runtime.node_text(label_node), std::string(row.label_en));
        CHECK_EQ(runtime.node_text(value_node), std::string(row.value));
        if (spec->row_kind == SettingRowKind::Volume) {
            const int slider = report.slider_nodes[static_cast<std::size_t>(row.item)];
            CHECK_MSG(slider >= 0, "missing slider for " + spec->name);
            CHECK(runtime.model().nodes[static_cast<std::size_t>(slider)].kind ==
                  WidgetKind::Slider);
        }
        audit << spec->name << " row=" << spec->row_path << " label=\"" << row.label_en
              << "\" value=\"" << row.value << "\"\n";
    }
    // Item 9 (Language) has no row.
    CHECK_EQ(report.row_nodes[static_cast<std::size_t>(kSettingLanguage)], -1);
    CHECK_EQ(report.value_nodes[static_cast<std::size_t>(kSettingLanguage)], -1);

    // Tabs, switcher page and description.
    const char* const tab_labels[3] = {"General Settings", "Sound Settings",
                                       "Language Settings"};
    for (int t = 0; t < kSettingsTabCount; ++t) {
        const int image = report.tab_selected_images[static_cast<std::size_t>(t)];
        const int label = report.tab_labels[static_cast<std::size_t>(t)];
        CHECK_GE(image, 0);
        CHECK_GE(label, 0);
        CHECK_EQ(runtime.node_text(label), std::string(tab_labels[t]));
        CHECK(runtime.node_visibility(image) ==
              (t == state.active_tab ? Visibility::Visible : Visibility::Collapsed));
    }
    CHECK_GE(report.switcher_node, 0);
    CHECK(runtime.model().nodes[static_cast<std::size_t>(report.switcher_node)].kind ==
          WidgetKind::WidgetSwitcher);
    CHECK_GE(report.description_node, 0);
    CHECK_EQ(runtime.node_text(report.description_node),
             std::string("Change language settings."));
    CHECK_EQ(runtime.node_text(report.heading_node), std::string("SETTINGS"));
    CHECK_EQ(runtime.node_text(report.decide_text_node), std::string("Confirm"));
    CHECK_EQ(runtime.node_text(report.back_text_node), std::string("Back"));
    CHECK_GE(report.language_panel_node, 0);
    CHECK(runtime.model().nodes[static_cast<std::size_t>(report.language_panel_node)].kind ==
          WidgetKind::UniformGridPanel);

    // Active page is PageLanguage: language panel drawn, Basic rows not drawn.
    CHECK(runtime.is_drawn(report.language_panel_node));
    CHECK(!runtime.is_drawn(report.row_nodes[static_cast<std::size_t>(kSettingQuality)]));
    CHECK(!runtime.is_drawn(report.row_nodes[static_cast<std::size_t>(kSettingVolumeMaster)]));

    // 15 appended WB_Setting_ChoiceButtonLang children with labels + selection.
    for (int i = 0; i < kSupportedLanguageCount; ++i) {
        const std::string root_path =
            std::string(kSettingsLanguagePanelPath) + "/Lang_" + language_suffix(i);
        const int root = runtime.find_node(root_path);
        CHECK_MSG(root >= 0, "missing appended button " + root_path);
        CHECK_EQ(root, report.language_buttons[static_cast<std::size_t>(i)]);
        const int nav = runtime.find_node(root_path + "/Overlay_Root/NavButton");
        const int text = runtime.find_node(root_path + "/Overlay_Root/NavButton/NavText");
        const int selected = runtime.find_node(root_path + "/Overlay_Root/SelectedImage");
        CHECK_GE(nav, 0);
        CHECK_GE(text, 0);
        CHECK_GE(selected, 0);
        CHECK_EQ(runtime.node_text(text), std::string(kExpectedLanguageNames[i]));
        CHECK(runtime.node_visibility(selected) ==
              (i == state.selected[kSettingLanguage] ? Visibility::Visible
                                                     : Visibility::Collapsed));
        CHECK(runtime.is_drawn(root));
        audit << "language[" << i << "] root=\"" << root_path << "\" text=\""
              << kExpectedLanguageNames[i] << "\" selected="
              << (i == state.selected[kSettingLanguage] ? 1 : 0) << "\n";
    }
    // Only one tab SelectedImage is visible.
    int visible_tabs = 0;
    for (int t = 0; t < kSettingsTabCount; ++t) {
        if (runtime.node_visibility(report.tab_selected_images[static_cast<std::size_t>(t)]) ==
            Visibility::Visible) {
            ++visible_tabs;
        }
    }
    CHECK_EQ(visible_tabs, 1);

    // Re-apply with a different state: deterministic node count, no suffix
    // collisions, localized labels and new active page/selection.
    SettingsContentState state_ja = make_state();
    state_ja.text_language = "ja";
    state_ja.active_tab = 1;
    state_ja.selected[kSettingLanguage] = 0;
    state_ja.selected[kSettingQuality] = 0;
    state_ja.selected[kSettingWindowMode] = 0;
    state_ja.selected[kSettingResolution] = 2;  // default list -> 2560×1440
    state_ja.selected[kSettingSearchMoveSpeed] = 130;
    state_ja.selected[kSettingLookSensitivity] = 100;
    SettingsBindingReport report_ja;
    error.clear();
    CHECK_MSG(apply_settings_content(runtime, catalog, state_ja, &report_ja, &error), error);
    CHECK_EQ(report_ja.node_count_after, 266);
    CHECK_EQ(runtime.node_count(), 266);
    CHECK_EQ(find_setting_item(kSettingQuality)->label_key,
             std::string("SYS_05BTN_SET_030"));
    CHECK_EQ(runtime.node_text(report_ja.label_nodes[kSettingQuality]),
             loc.resolve("SYS_05BTN_SET", "SYS_05BTN_SET_030", "ja"));
    CHECK_EQ(runtime.node_text(report_ja.value_nodes[kSettingQuality]),
             loc.resolve("SYS_05BTN_SET", "SYS_05BTN_SET_075", "ja"));
    CHECK_EQ(runtime.node_text(report_ja.value_nodes[kSettingResolution]),
             std::string("2560\xC3\x97" "1440"));
    CHECK_EQ(runtime.node_text(report_ja.value_nodes[kSettingSearchMoveSpeed]),
             std::string("130%"));
    CHECK_EQ(runtime.node_text(report_ja.value_nodes[kSettingLookSensitivity]),
             std::string("100"));
    CHECK_EQ(runtime.node_text(report_ja.description_node),
             loc.resolve("SYS_05BTN_SET", "SYS_05BTN_SET_021", "ja"));
    CHECK_EQ(runtime.node_text(report_ja.heading_node),
             loc.resolve("SYS_05BTN_SET", "SYS_05BTN_SET_000", "ja"));
    CHECK(runtime.node_visibility(report_ja.tab_selected_images[1]) == Visibility::Visible);
    CHECK(runtime.node_visibility(report_ja.tab_selected_images[0]) == Visibility::Collapsed);
    CHECK(runtime.node_visibility(report_ja.tab_selected_images[2]) == Visibility::Collapsed);
    // PageSound active now; language page + its appended buttons not drawn.
    CHECK(runtime.is_drawn(report_ja.row_nodes[kSettingVolumeMaster]));
    CHECK(!runtime.is_drawn(report_ja.language_panel_node));
    for (int i = 0; i < kSupportedLanguageCount; ++i) {
        const std::string root_path =
            std::string(kSettingsLanguagePanelPath) + "/Lang_" + language_suffix(i);
        CHECK_GE(runtime.find_node(root_path), 0);
        CHECK_EQ(runtime.find_node(root_path + "_1"), -1);
        const int selected = runtime.find_node(root_path + "/Overlay_Root/SelectedImage");
        CHECK(runtime.node_visibility(selected) ==
              (i == state_ja.selected[kSettingLanguage] ? Visibility::Visible
                                                        : Visibility::Collapsed));
        const int text = runtime.find_node(root_path + "/Overlay_Root/NavButton/NavText");
        CHECK_EQ(runtime.node_text(text), std::string(kExpectedLanguageNames[i]));
    }

    // Invalid active_tab is rejected without mutating the runtime.
    SettingsContentState bad = state_ja;
    bad.active_tab = 3;
    SettingsBindingReport bad_report;
    error.clear();
    CHECK(!apply_settings_content(runtime, catalog, bad, &bad_report, &error));
    CHECK(!error.empty());
    bad.active_tab = -1;
    error.clear();
    CHECK(!apply_settings_content(runtime, catalog, bad, &bad_report, &error));
    CHECK(!error.empty());
    CHECK_EQ(runtime.node_count(), 266);

    audit << "tabs active=Language visual=languages_tab_selected\n";
    audit << "node_count=266 baseline=191 appended=75\n";
    write_artifact("p18_agent8_settings_content_en.txt", audit.str());
}

TEST_CASE("p18_agent8_language_select_and_uniform_grid_layout")
{
    WidgetCatalog catalog;
    load_catalog(catalog);
    const LocalizationStore& loc = catalog.localization();

    // --- WB_Setting, PageLanguage active: real UniformGridPanel geometry ---
    // (LanguageButtonPanel under PageLanguage/SizeBox_0.)
    {
        ScreenRuntime runtime;
        load_screen(runtime, catalog, kSettingScreenAsset);
        SettingsContentState state = make_state();
        state.active_tab = 2;
        state.selected[kSettingLanguage] = 7;
        SettingsBindingReport report;
        std::string error;
        CHECK_MSG(apply_settings_content(runtime, catalog, state, &report, &error), error);
        CHECK(report.language_panel_node >= 0);
        std::ostringstream audit;
        audit << "WB_Setting LanguageButtonPanel (15 children)\n";
        check_uniform_grid_15(runtime, report.language_panel_node, report.language_buttons,
                              audit);
        // The appended button root is the extracted SizeBox_Root (300 wide x 56 high
        // overrides in WB_Setting_ChoiceButtonLang.json); grid cell is ~300x56 at
        // 1280x304 panel minus 2x10 padding.
        const int first = report.language_buttons[0];
        const WidgetNode& root = runtime.model().nodes[static_cast<std::size_t>(first)];
        CHECK(root.kind == WidgetKind::SizeBox);
        CHECK_EQ(root.children.size(), std::size_t{1});
        write_artifact("p18_agent8_settings_grid_layout.txt", audit.str());
    }

    // --- WB_LanguageSelect: 15 appended buttons + geometry ---
    {
        ScreenRuntime runtime;
        load_screen(runtime, catalog, kLanguageSelectScreenAsset);
        CHECK_EQ(runtime.node_count(), 9);
        SettingsContentState state = make_state();
        state.selected[kSettingLanguage] = 4;
        LanguageSelectBindingReport report;
        std::string error;
        const bool ok = apply_language_select_content(runtime, catalog, state, &report, &error);
        CHECK_MSG(ok, error);
        CHECK(error.empty());
        CHECK_EQ(report.node_count_after, 9 + 15 * 5);
        CHECK_EQ(runtime.node_count(), 84);
        CHECK_GE(report.button_box_node, 0);
        CHECK(runtime.model().nodes[static_cast<std::size_t>(report.button_box_node)].kind ==
              WidgetKind::UniformGridPanel);
        CHECK_GE(report.decide_text_node, 0);
        CHECK_EQ(runtime.node_text(report.decide_text_node), std::string("Confirm"));
        CHECK_EQ(report.language_buttons.size(), std::size_t{kSupportedLanguageCount});

        std::ostringstream audit;
        audit << "WB_LanguageSelect LanguageButtonBox (15 children)\n";
        for (int i = 0; i < kSupportedLanguageCount; ++i) {
            const std::string root_path =
                std::string(kLangPrefixSelect) + language_suffix(i);
            const int root = runtime.find_node(root_path);
            CHECK_MSG(root >= 0, "missing appended button " + root_path);
            CHECK_EQ(root, report.language_buttons[static_cast<std::size_t>(i)]);
            const int text = runtime.find_node(root_path + "/Overlay_Root/NavButton/NavText");
            const int selected =
                runtime.find_node(root_path + "/Overlay_Root/SelectedImage");
            CHECK_GE(text, 0);
            CHECK_GE(selected, 0);
            CHECK_EQ(runtime.node_text(text), std::string(kExpectedLanguageNames[i]));
            CHECK(runtime.node_visibility(selected) ==
                  (i == state.selected[kSettingLanguage] ? Visibility::Visible
                                                         : Visibility::Collapsed));
            CHECK(runtime.is_drawn(root));
        }
        check_uniform_grid_15(runtime, report.button_box_node, report.language_buttons, audit);

        // Re-apply in French with another selection: count stays 84, labels and
        // the Confirm button follow the requested content language.
        SettingsContentState state_fr = make_state();
        state_fr.text_language = "fr";
        state_fr.selected[kSettingLanguage] = 14;
        LanguageSelectBindingReport report_fr;
        error.clear();
        CHECK_MSG(apply_language_select_content(runtime, catalog, state_fr, &report_fr, &error),
                  error);
        CHECK_EQ(report_fr.node_count_after, 84);
        CHECK_EQ(runtime.node_count(), 84);
        CHECK_EQ(runtime.node_text(report_fr.decide_text_node),
                 loc.resolve("SYS_05BTN_SET", "SYS_05BTN_SET_051", "fr"));
        for (int i = 0; i < kSupportedLanguageCount; ++i) {
            const int root = report_fr.language_buttons[static_cast<std::size_t>(i)];
            const std::string root_path = runtime.model().nodes[static_cast<std::size_t>(root)].path;
            CHECK_EQ(runtime.find_node(root_path + "_1"), -1);
            const int text = runtime.find_node(root_path + "/Overlay_Root/NavButton/NavText");
            CHECK_EQ(runtime.node_text(text), std::string(kExpectedLanguageNames[i]));
            const int selected =
                runtime.find_node(root_path + "/Overlay_Root/SelectedImage");
            CHECK(runtime.node_visibility(selected) ==
                  (i == state_fr.selected[kSettingLanguage] ? Visibility::Visible
                                                            : Visibility::Collapsed));
        }
        // Grid still arranged identically after re-apply.
        check_uniform_grid_15(runtime, report_fr.button_box_node, report_fr.language_buttons,
                              audit);
        write_artifact("p18_agent8_language_select_grid_layout.txt", audit.str());
    }

    // --- Negative: composer rejects a screen without the expected node paths ---
    {
        ScreenRuntime runtime;
        load_screen(runtime, catalog, kLanguageSelectScreenAsset);
        SettingsContentState state = make_state();
        SettingsBindingReport report;
        std::string error;
        CHECK(!apply_settings_content(runtime, catalog, state, &report, &error));
        CHECK(!error.empty());
        CHECK_EQ(runtime.node_count(), 9);

        ScreenRuntime settings;
        load_screen(settings, catalog, kSettingScreenAsset);
        LanguageSelectBindingReport select_report;
        error.clear();
        CHECK(!apply_language_select_content(settings, catalog, state, &select_report, &error));
        CHECK(!error.empty());
        CHECK_EQ(settings.node_count(), 191);
    }
}
