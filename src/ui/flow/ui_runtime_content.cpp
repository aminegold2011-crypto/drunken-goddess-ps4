#include "ui/flow/ui_runtime_content.h"

#include <algorithm>
#include <cctype>

namespace dg::ui::flow {

namespace {

constexpr const char* kBasicLeft = "Root/PanelOverlay/Content/UINavSwitcher/PageBasic/ColBasicLeft/";
constexpr const char* kBasicRight = "Root/PanelOverlay/Content/UINavSwitcher/PageBasic/ColBasicRight/";
constexpr const char* kSoundLeft = "Root/PanelOverlay/Content/UINavSwitcher/PageSound/ColSoundLeft/";
constexpr const char* kSoundRight = "Root/PanelOverlay/Content/UINavSwitcher/PageSound/ColSoundRight/";

constexpr const char* kTabNames[kSettingsTabCount] = {"TabBasic", "TabSound", "TabLanguage"};
constexpr const char* kTabLabelKeys[kSettingsTabCount] = {
    "SYS_05BTN_SET_010", "SYS_05BTN_SET_011", "SYS_05BTN_SET_012"};
// WB_Setting class default TabDescriptions[0..2] (layout JSON).
constexpr const char* kTabDescriptionKeys[kSettingsTabCount] = {
    "SYS_05BTN_SET_020", "SYS_05BTN_SET_021", "SYS_05BTN_SET_022"};

constexpr const char* kKeysQualityThree[] = {"SYS_05BTN_SET_075", "SYS_05BTN_SET_076",
                                             "SYS_05BTN_SET_077"};
constexpr const char* kKeysWindowMode[] = {"SYS_05BTN_SET_078", "SYS_05BTN_SET_079",
                                           "SYS_05BTN_SET_080"};
constexpr const char* kKeysFrameRate[] = {"SYS_05BTN_SET_081", "SYS_05BTN_SET_082",
                                          "SYS_05BTN_SET_083"};
constexpr const char* kKeysTextSpeed[] = {"SYS_05BTN_SET_084", "SYS_05BTN_SET_085",
                                          "SYS_05BTN_SET_086", "SYS_05BTN_SET_087"};
// GetOptionTexts(11 LookInvert) and (13 SpecialScreenEffect) load 038 then 037:
// index 0 = Off (SYS_05BTN_SET_038), index 1 = On (SYS_05BTN_SET_037).
constexpr const char* kKeysOffOn[] = {"SYS_05BTN_SET_038", "SYS_05BTN_SET_037"};
// Fallback keyboard layout labels in confirmed EBCS_KeyboardLayout order
// (QWERTY, COLEMAK, DVORAK, ZQSD, AZERTY). ZQSD has no distinct loc key.
constexpr const char* kKeysKeyboardFallback[] = {
    "SYS_05BTN_SET_071", "SYS_05BTN_SET_072", "SYS_05BTN_SET_073", "", "SYS_05BTN_SET_074"};

std::string option_row_path(const char* column, const char* row)
{
    return std::string(column) + row;
}

std::array<SettingItemSpec, kSettingItemCount> build_setting_specs()
{
    std::array<SettingItemSpec, kSettingItemCount> specs{};
    const auto option = [&specs](int index, const char* name, const char* column, const char* row,
                                 const char* label_key, SettingValueMode mode, int tab) {
        SettingItemSpec s;
        s.index = index;
        s.name = name;
        s.row_name = row;
        s.row_path = option_row_path(column, row);
        s.label_key = label_key;
        s.value_path = s.row_path + "/NavButton/HBox/ValueText";
        s.label_path = s.row_path + "/NavButton/HBox/NavText";
        s.row_kind = SettingRowKind::Option;
        s.value_mode = mode;
        s.tab = tab;
        specs[static_cast<std::size_t>(index)] = s;
    };
    const auto volume = [&specs](int index, const char* name, const char* column, const char* row,
                                 const char* label_key, SettingValueMode mode,
                                 SettingRangeSource range_source, int min_value, int max_value,
                                 int step) {
        SettingItemSpec s;
        s.index = index;
        s.name = name;
        s.row_name = row;
        s.row_path = option_row_path(column, row);
        s.label_key = label_key;
        s.value_path = s.row_path + "/Overlay_Root/HBox/NavText";
        s.label_path = s.row_path + "/Overlay_Root/HBox/Label";
        s.row_kind = SettingRowKind::Volume;
        s.value_mode = mode;
        s.tab = 1;
        s.range_source = range_source;
        s.min_value = min_value;
        s.max_value = max_value;
        s.step = step;
        specs[static_cast<std::size_t>(index)] = s;
    };

    // Basic tab, left column (WB_Setting.json Row_* properties; Item omitted on
    // Row_Quality defaults to EBCS_SettingItem::Quality (0)).
    option(kSettingQuality, "Quality", kBasicLeft, "Row_Quality", "SYS_05BTN_SET_030",
           SettingValueMode::OptionTexts, 0);
    option(kSettingWindowMode, "WindowMode", kBasicLeft, "Row_WindowMode", "SYS_05BTN_SET_031",
           SettingValueMode::OptionTexts, 0);
    option(kSettingResolution, "Resolution", kBasicLeft, "Row_Resolution", "SYS_05BTN_SET_032",
           SettingValueMode::ResolutionTexts, 0);
    option(kSettingFrameRate, "FrameRate", kBasicLeft, "Row_FrameRate", "SYS_05BTN_SET_033",
           SettingValueMode::OptionTexts, 0);
    option(kSettingSpecialScreenEffect, "SpecialScreenEffect", kBasicLeft,
           "Row_SpecialScreenEffect", "SYS_05BTN_SET_ADD_000", SettingValueMode::OptionTexts, 0);
    option(kSettingTextSpeed, "TextSpeed", kBasicLeft, "Row_TextSpeed", "SYS_05BTN_SET_034",
           SettingValueMode::OptionTexts, 0);

    // Basic tab, right column.
    // Row_LookSensitivity carries MinValue=10, Interval=10; the native range
    // helper (0x144e96ce0) returns {10, 100, 10}.
    volume(kSettingLookSensitivity, "LookSensitivity", kBasicRight, "Row_LookSensitivity",
           "SYS_05BTN_SET_035", SettingValueMode::NumericPlain,
           SettingRangeSource::NativeConstant, 10, 100, 10);
    option(kSettingLookInvert, "LookInvert", kBasicRight, "Row_LookInvert", "SYS_05BTN_SET_036",
           SettingValueMode::OptionTexts, 0);
    // Row_SearchFieldOfView: MinValue=70, MaxValue=110 (no Interval property);
    // native range helper reads the live range from settings object +0x100..+0x108.
    volume(kSettingSearchFieldOfView, "SearchFieldOfView", kBasicRight, "Row_SearchFieldOfView",
           "SYS_05BTN_SET_ADD_010", SettingValueMode::NumericPlain,
           SettingRangeSource::ExtractedRowDefault, 70, 110, 0);
    // Row_SearchMoveSpeed: MinValue=50, MaxValue=130, Interval=10; native range
    // helper reads the live range from settings object +0x114..+0x11c.
    volume(kSettingSearchMoveSpeed, "SearchMoveSpeed", kBasicRight, "Row_SearchMoveSpeed",
           "SYS_05BTN_SET_ADD_020", SettingValueMode::NumericPercent,
           SettingRangeSource::ExtractedRowDefault, 50, 130, 10);
    option(kSettingKeyboardLayout, "KeyboardLayout", kBasicRight, "Row_KeyboardLayout",
           "SYS_05BTN_SET_070", SettingValueMode::KeyboardLayouts, 0);

    // Sound tab (Row_VolumeMaster omits Item and defaults to VolumeMaster (5));
    // range helper 0x144e96ce0 returns {0, 100, 1} for items 5..8.
    volume(kSettingVolumeMaster, "VolumeMaster", kSoundLeft, "Row_VolumeMaster",
           "SYS_05BTN_SET_040", SettingValueMode::NumericPlain,
           SettingRangeSource::NativeConstant, 0, 100, 1);
    volume(kSettingVolumeBGM, "VolumeBGM", kSoundLeft, "Row_VolumeBGM", "SYS_05BTN_SET_041",
           SettingValueMode::NumericPlain, SettingRangeSource::NativeConstant, 0, 100, 1);
    volume(kSettingVolumeSE, "VolumeSE", kSoundRight, "Row_VolumeSE", "SYS_05BTN_SET_042",
           SettingValueMode::NumericPlain, SettingRangeSource::NativeConstant, 0, 100, 1);
    volume(kSettingVolumeVoice, "VolumeVoice", kSoundRight, "Row_VolumeVoice", "SYS_05BTN_SET_043",
           SettingValueMode::NumericPlain, SettingRangeSource::NativeConstant, 0, 100, 1);

    // Language tab (item 9): no row; PageLanguage hosts 15 language buttons.
    {
        SettingItemSpec s;
        s.index = kSettingLanguage;
        s.name = "Language";
        s.row_kind = SettingRowKind::None;
        s.value_mode = SettingValueMode::LanguageTexts;
        s.tab = 2;
        specs[static_cast<std::size_t>(kSettingLanguage)] = s;
    }
    return specs;
}

std::string resolve_table_key(const LocalizationStore& localization, const char* table,
                              const char* key, const std::string& normalized_language)
{
    if (key == nullptr || *key == '\0') {
        return {};
    }
    return localization.resolve(table, key, normalized_language);
}

std::string tab_base_path(int tab)
{
    return std::string("Root/PanelOverlay/Content/UINavSectionsPanel/") + kTabNames[tab] +
           "/Overlay_Root/";
}

std::string language_key_suffix(const char* display_key)
{
    const std::string key = display_key != nullptr ? display_key : "";
    const std::size_t underscore = key.find_last_of('_');
    if (underscore == std::string::npos) {
        return key;
    }
    return key.substr(underscore + 1);
}

bool localization_ready(const LocalizationStore& localization, std::string* error)
{
    if (localization.table_count() == 0 ||
        !localization.has_key("SYS_05BTN_SET", "SYS_05BTN_SET_000") ||
        !localization.has_key("SYS_05BTN_LNG", "SYS_05BTN_LNG_000")) {
        if (error != nullptr) {
            *error = "runtime content: catalog localization is missing SYS_05BTN_SET/SYS_05BTN_LNG "
                     "(load the combined data/localization/localization.json via "
                     "WidgetCatalog::load_repo)";
        }
        return false;
    }
    return true;
}

bool require_node_path(const ScreenRuntime& runtime, const std::string& path, const char* what,
                       std::string* error)
{
    if (runtime.find_node(path) >= 0) {
        return true;
    }
    if (error != nullptr) {
        *error = std::string("runtime content: missing ") + what + " node: " + path;
    }
    return false;
}

int append_choice_button(ScreenRuntime& runtime, WidgetCatalog& catalog,
                         const std::string& parent_path, int language_index,
                         const std::string& text_language, std::string* error)
{
    const auto& languages = supported_languages();
    const LanguageSpec& language = languages[static_cast<std::size_t>(language_index)];
    const std::string child_name = "Lang_" + language_key_suffix(language.display_key);
    InstantiateOptions options;
    options.language = text_language;
    const int root = runtime.append_template_child(parent_path, catalog, kLanguageChoiceAsset,
                                                   child_name, options, error);
    if (root < 0) {
        if (error != nullptr && error->empty()) {
            *error = "runtime content: failed to append " + std::string(kLanguageChoiceAsset) +
                     " under " + parent_path;
        }
        return -1;
    }
    const std::string root_path =
        runtime.model().nodes[static_cast<std::size_t>(root)].path;
    const std::string label =
        language_display_name(catalog.localization(), language_index, text_language);
    if (!runtime.set_text(root_path + "/Overlay_Root/NavButton/NavText", label)) {
        if (error != nullptr) {
            *error = "runtime content: appended language button is missing NavText: " + root_path;
        }
        return -1;
    }
    return root;
}

void set_choice_button_state(ScreenRuntime& runtime, int root, bool selected, std::string* error)
{
    if (root < 0) {
        return;
    }
    const std::string root_path =
        runtime.model().nodes[static_cast<std::size_t>(root)].path;
    const std::string selected_path = root_path + "/Overlay_Root/SelectedImage";
    if (!runtime.set_visibility(selected_path,
                                selected ? Visibility::Visible : Visibility::Collapsed)) {
        if (error != nullptr) {
            *error = "runtime content: appended language button is missing SelectedImage: " +
                     root_path;
        }
    }
}

void fill_settings_static_report(const ScreenRuntime& runtime, SettingsBindingReport* report)
{
    if (report == nullptr) {
        return;
    }
    const auto& specs = setting_item_specs();
    for (int i = 0; i < kSettingItemCount; ++i) {
        const SettingItemSpec& spec = specs[static_cast<std::size_t>(i)];
        if (spec.row_kind == SettingRowKind::None) {
            continue;
        }
        report->row_nodes[static_cast<std::size_t>(i)] = runtime.find_node(spec.row_path);
        report->label_nodes[static_cast<std::size_t>(i)] = runtime.find_node(spec.label_path);
        report->value_nodes[static_cast<std::size_t>(i)] = runtime.find_node(spec.value_path);
        if (spec.row_kind == SettingRowKind::Volume) {
            report->slider_nodes[static_cast<std::size_t>(i)] =
                runtime.find_node(spec.row_path + "/Overlay_Root/HBox/Slider");
        }
    }
    for (int t = 0; t < kSettingsTabCount; ++t) {
        const std::string base = tab_base_path(t);
        report->tab_selected_images[static_cast<std::size_t>(t)] =
            runtime.find_node(base + "SelectedImage");
        report->tab_labels[static_cast<std::size_t>(t)] = runtime.find_node(base + "Label");
    }
    report->switcher_node = runtime.find_node(kSettingsSwitcherPath);
    report->description_node = runtime.find_node(kSettingsDescriptionPath);
    report->heading_node = runtime.find_node(kSettingsHeadingPath);
    report->decide_text_node = runtime.find_node(kSettingsDecidePath);
    report->back_text_node = runtime.find_node(kSettingsBackPath);
    report->language_panel_node = runtime.find_node(kSettingsLanguagePanelPath);
    report->node_count_after = runtime.node_count();
}

}  // namespace

const std::array<SettingItemSpec, kSettingItemCount>& setting_item_specs()
{
    static const std::array<SettingItemSpec, kSettingItemCount> specs = build_setting_specs();
    return specs;
}

const SettingItemSpec* find_setting_item(int index)
{
    if (index < 0 || index >= kSettingItemCount) {
        return nullptr;
    }
    return &setting_item_specs()[static_cast<std::size_t>(index)];
}

const std::array<LanguageSpec, kSupportedLanguageCount>& supported_languages()
{
    static const std::array<LanguageSpec, kSupportedLanguageCount> languages = {{
        // DefaultGame.ini lines 533-547 (CultureName / SteamLanguage) in order.
        {"en", "en", "english", "SYS_05BTN_LNG_000"},
        {"ja", "ja", "japanese", "SYS_05BTN_LNG_010"},
        {"zh-Hans", "zh-Hans", "schinese", "SYS_05BTN_LNG_020"},
        {"zh-Hant", "zh-Hant", "tchinese", "SYS_05BTN_LNG_030"},
        {"ko", "ko", "koreana", "SYS_05BTN_LNG_040"},
        {"ru", "ru", "russian", "SYS_05BTN_LNG_050"},
        {"fr", "fr", "french", "SYS_05BTN_LNG_060"},
        {"de", "de", "german", "SYS_05BTN_LNG_070"},
        {"es-ES", "es", "spanish", "SYS_05BTN_LNG_080"},
        {"es-419", "es-419", "latam", "SYS_05BTN_LNG_090"},
        {"it", "it", "italian", "SYS_05BTN_LNG_100"},
        {"pt-BR", "pt-BR", "brazilian,portuguese", "SYS_05BTN_LNG_110"},
        {"pl", "pl", "polish", "SYS_05BTN_LNG_120"},
        {"tr", "tr", "turkish", "SYS_05BTN_LNG_130"},
        {"th", "th", "thai", "SYS_05BTN_LNG_140"},
    }};
    return languages;
}

std::string normalize_content_language(const std::string& language)
{
    if (language.empty()) {
        return "en";
    }
    std::string out;
    out.reserve(language.size());
    for (const char c : language) {
        if (c == '_') {
            out.push_back('-');
        } else {
            out.push_back(static_cast<char>(std::tolower(static_cast<unsigned char>(c))));
        }
    }
    if (out == "es-es") {
        return "es";
    }
    return out;
}

SettingsContentState recorded_settings_content_state(const std::string& text_language,
                                                      int active_tab)
{
    SettingsContentState state;
    state.selected.fill(0);
    // Values below reproduce the original capture text for every WB_Setting
    // row (p49 late_flow 082_settings_general / 084 sound / 085 language and
    // p02 shot 010_settings_from_title).
    state.selected[static_cast<std::size_t>(kSettingQuality)] = 0;           // LOW
    state.selected[static_cast<std::size_t>(kSettingWindowMode)] = 2;        // BORDERLESS
    state.selected[static_cast<std::size_t>(kSettingResolution)] = 0;        // 960x720
    state.selected[static_cast<std::size_t>(kSettingFrameRate)] = 0;         // 30FPS
    state.selected[static_cast<std::size_t>(kSettingTextSpeed)] = 1;         // Normal
    state.selected[static_cast<std::size_t>(kSettingVolumeMaster)] = 100;    // Master Volume
    state.selected[static_cast<std::size_t>(kSettingVolumeBGM)] = 100;       // Music
    state.selected[static_cast<std::size_t>(kSettingVolumeSE)] = 100;        // Sound Effects
    state.selected[static_cast<std::size_t>(kSettingVolumeVoice)] = 100;     // Voice
    state.selected[static_cast<std::size_t>(kSettingLanguage)] = 0;          // English
    state.selected[static_cast<std::size_t>(kSettingLookSensitivity)] = 30;  // Camera Sensitivity
    state.selected[static_cast<std::size_t>(kSettingLookInvert)] = 0;        // Off
    state.selected[static_cast<std::size_t>(kSettingKeyboardLayout)] = 0;    // QWERTY
    state.selected[static_cast<std::size_t>(kSettingSpecialScreenEffect)] = 1;  // On
    state.selected[static_cast<std::size_t>(kSettingSearchFieldOfView)] = 80;   // 80
    state.selected[static_cast<std::size_t>(kSettingSearchMoveSpeed)] = 100;    // 100%
    state.active_tab = active_tab;
    state.quality_level_count = 3;
    state.text_language = text_language.empty() ? "en" : text_language;
    // Captured borderless resolution 960x720; the same pair is the only
    // recorded display-mode entry for the non-borderless list.
    state.resolution_mode_default = {{960, 720}};
    state.resolution_mode_two = {{960, 720}};
    return state;
}

std::string language_display_name(const LocalizationStore& localization, int language_index,
                                  const std::string& text_language)
{
    if (language_index < 0 || language_index >= kSupportedLanguageCount) {
        return {};
    }
    const LanguageSpec& language =
        supported_languages()[static_cast<std::size_t>(language_index)];
    return resolve_table_key(localization, "SYS_05BTN_LNG", language.display_key,
                             normalize_content_language(text_language));
}

std::vector<ContentOption> settings_item_options(const SettingsContentState& state,
                                                 const LocalizationStore& localization,
                                                 int item_index)
{
    std::vector<ContentOption> options;
    if (item_index < 0 || item_index >= kSettingItemCount) {
        return options;
    }
    const std::string language = normalize_content_language(state.text_language);
    const auto add_key = [&](const char* key) {
        options.push_back(
            ContentOption{resolve_table_key(localization, "SYS_05BTN_SET", key, language), key});
    };

    switch (item_index) {
    case kSettingQuality:
        // GetOptionTexts(0): count from subsystem +0x40; <=0 -> empty;
        // ==3 -> keys 075/076/077; otherwise "LEVEL %d" for 1..count.
        if (state.quality_level_count <= 0) {
            break;
        }
        if (state.quality_level_count == 3) {
            for (const char* key : kKeysQualityThree) {
                add_key(key);
            }
        } else {
            for (int level = 1; level <= state.quality_level_count; ++level) {
                options.push_back(
                    ContentOption{"LEVEL " + std::to_string(level), ""});
            }
        }
        break;
    case kSettingWindowMode:
        // GetOptionTexts(1): keys 078, 079, 080 in that order. Note that
        // GetWindowModeOptions (0x144e970e0) orders WINDOWED, BORDERLESS,
        // FULLSCREEN; see docs/ui/p18_agent8_content.md.
        for (const char* key : kKeysWindowMode) {
            add_key(key);
        }
        break;
    case kSettingResolution: {
        // GetOptionTexts(2): "%d×%d" (U+00D7) from int pairs at +0x110, or
        // +0x120 when window mode index (GetSelectedIndex(1)) == 2.
        const std::vector<ResolutionPair>& pairs =
            state.selected[static_cast<std::size_t>(kSettingWindowMode)] == 2
                ? state.resolution_mode_two
                : state.resolution_mode_default;
        for (const ResolutionPair& pair : pairs) {
            options.push_back(ContentOption{std::to_string(pair.width) + "\xC3\x97" +
                                                std::to_string(pair.height),
                                            ""});
        }
        break;
    }
    case kSettingFrameRate:
        for (const char* key : kKeysFrameRate) {
            add_key(key);
        }
        break;
    case kSettingTextSpeed:
        for (const char* key : kKeysTextSpeed) {
            add_key(key);
        }
        break;
    case kSettingLookInvert:
    case kSettingSpecialScreenEffect:
        // Both load 038 (Off) then 037 (On).
        for (const char* key : kKeysOffOn) {
            add_key(key);
        }
        break;
    case kSettingKeyboardLayout:
        if (!state.keyboard_layout_options.empty()) {
            for (const std::string& label : state.keyboard_layout_options) {
                options.push_back(ContentOption{label, ""});
            }
        } else {
            for (const char* key : kKeysKeyboardFallback) {
                if (key != nullptr && *key != '\0') {
                    add_key(key);
                } else {
                    options.push_back(ContentOption{"ZQSD", ""});
                }
            }
        }
        break;
    case kSettingLanguage:
        for (const LanguageSpec& language_entry : supported_languages()) {
            options.push_back(ContentOption{
                resolve_table_key(localization, "SYS_05BTN_LNG", language_entry.display_key,
                                  language),
                language_entry.display_key});
        }
        break;
    default:
        // Numeric items (5..8, 10, 14, 15) and out-of-range items have no
        // GetOptionTexts entries.
        break;
    }
    return options;
}

std::string settings_item_value_text(const SettingsContentState& state,
                                     const LocalizationStore& localization, int item_index)
{
    if (item_index < 0 || item_index >= kSettingItemCount) {
        return {};
    }
    const SettingItemSpec& spec = setting_item_specs()[static_cast<std::size_t>(item_index)];
    const int selected = state.selected[static_cast<std::size_t>(item_index)];
    switch (spec.value_mode) {
    case SettingValueMode::NumericPlain:
        return std::to_string(selected);
    case SettingValueMode::NumericPercent:
        return std::to_string(selected) + "%";
    case SettingValueMode::OptionTexts:
    case SettingValueMode::LanguageTexts:
    case SettingValueMode::ResolutionTexts:
    case SettingValueMode::KeyboardLayouts: {
        const std::vector<ContentOption> options =
            settings_item_options(state, localization, item_index);
        if (selected < 0 || selected >= static_cast<int>(options.size())) {
            return {};
        }
        return options[static_cast<std::size_t>(selected)].text;
    }
    }
    return {};
}

bool apply_settings_content(ScreenRuntime& runtime, WidgetCatalog& catalog,
                            const SettingsContentState& state,
                            SettingsBindingReport* report, std::string* error)
{
    if (!runtime.ready()) {
        if (error != nullptr) {
            *error = "runtime content: settings screen runtime is not loaded";
        }
        return false;
    }
    if (report != nullptr) {
        *report = SettingsBindingReport();
    }
    if (state.active_tab < 0 || state.active_tab >= kSettingsTabCount) {
        if (error != nullptr) {
            *error = "runtime content: active_tab out of range 0..2";
        }
        return false;
    }
    LocalizationStore& localization = catalog.localization();
    if (!localization_ready(localization, error)) {
        return false;
    }
    if (catalog.find_package(kLanguageChoiceAsset) == nullptr) {
        if (error != nullptr) {
            *error = std::string("runtime content: catalog has no ") + kLanguageChoiceAsset +
                     " layout package";
        }
        return false;
    }
    const auto& specs = setting_item_specs();
    // Validate every target path before mutating the runtime.
    for (int i = 0; i < kSettingItemCount; ++i) {
        const SettingItemSpec& spec = specs[static_cast<std::size_t>(i)];
        if (spec.row_kind == SettingRowKind::None) {
            continue;
        }
        if (!require_node_path(runtime, spec.row_path, "settings row", error) ||
            !require_node_path(runtime, spec.label_path, "settings label", error) ||
            !require_node_path(runtime, spec.value_path, "settings value", error)) {
            return false;
        }
    }
    for (int t = 0; t < kSettingsTabCount; ++t) {
        const std::string base = tab_base_path(t);
        if (!require_node_path(runtime, base + "Label", "settings tab label", error) ||
            !require_node_path(runtime, base + "SelectedImage", "settings tab selected image",
                               error)) {
            return false;
        }
    }
    if (!require_node_path(runtime, kSettingsSwitcherPath, "settings switcher", error) ||
        !require_node_path(runtime, kSettingsDescriptionPath, "settings description", error) ||
        !require_node_path(runtime, kSettingsHeadingPath, "settings heading", error) ||
        !require_node_path(runtime, kSettingsDecidePath, "settings decide label", error) ||
        !require_node_path(runtime, kSettingsBackPath, "settings back label", error) ||
        !require_node_path(runtime, kSettingsLanguagePanelPath, "language button panel",
                           error)) {
        return false;
    }
    const int switcher_idx = runtime.find_node(kSettingsSwitcherPath);
    if (runtime.model().nodes[static_cast<std::size_t>(switcher_idx)].kind !=
            WidgetKind::WidgetSwitcher ||
        runtime.model().nodes[static_cast<std::size_t>(switcher_idx)].children.size() <
            static_cast<std::size_t>(kSettingsTabCount)) {
        if (error != nullptr) {
            *error = "runtime content: UINavSwitcher does not have 3 pages";
        }
        return false;
    }
    const int language_panel_idx = runtime.find_node(kSettingsLanguagePanelPath);
    if (runtime.model().nodes[static_cast<std::size_t>(language_panel_idx)].kind !=
        WidgetKind::UniformGridPanel) {
        if (error != nullptr) {
            *error = "runtime content: LanguageButtonPanel is not a UniformGridPanel";
        }
        return false;
    }

    const std::string language = normalize_content_language(state.text_language);
    const int active_tab = state.active_tab;
    runtime.begin_update();

    int removed = runtime.clear_appended_children(kSettingsLanguagePanelPath);
    if (removed < 0) {
        runtime.end_update();
        if (error != nullptr) {
            *error = "runtime content: failed to clear appended language buttons";
        }
        return false;
    }

    // Rows: labels + GetValueText value strings.
    for (int i = 0; i < kSettingItemCount; ++i) {
        const SettingItemSpec& spec = specs[static_cast<std::size_t>(i)];
        if (spec.row_kind == SettingRowKind::None) {
            continue;
        }
        const std::string label =
            resolve_table_key(localization, "SYS_05BTN_SET", spec.label_key.c_str(), language);
        runtime.set_text(spec.label_path, label);
        runtime.set_text(spec.value_path, settings_item_value_text(state, localization, i));
    }

    // Tabs, switcher page and description.
    for (int t = 0; t < kSettingsTabCount; ++t) {
        const std::string base = tab_base_path(t);
        runtime.set_text(base + "Label", resolve_table_key(localization, "SYS_05BTN_SET",
                                                           kTabLabelKeys[t], language));
        runtime.set_visibility(base + "SelectedImage",
                               t == active_tab ? Visibility::Visible : Visibility::Collapsed);
    }
    runtime.set_text(kSettingsDescriptionPath,
                     resolve_table_key(localization, "SYS_05BTN_SET",
                                       kTabDescriptionKeys[active_tab], language));
    runtime.set_text(kSettingsHeadingPath,
                     resolve_table_key(localization, "SYS_05BTN_SET", "SYS_05BTN_SET_000",
                                       language));
    runtime.set_text(kSettingsDecidePath,
                     resolve_table_key(localization, "SYS_05BTN_SET", "SYS_05BTN_SET_051",
                                       language));
    runtime.set_text(kSettingsBackPath,
                     resolve_table_key(localization, "SYS_05BTN_SET", "SYS_05BTN_SET_052",
                                       language));
    const bool switcher_ok = runtime.set_switcher_index(kSettingsSwitcherPath, active_tab);
    if (!switcher_ok) {
        runtime.end_update();
        if (error != nullptr) {
            *error = "runtime content: failed to switch UINavSwitcher page";
        }
        return false;
    }

    // Append 15 WB_Setting_ChoiceButtonLang children and mark the selected one.
    const int selected_language = state.selected[static_cast<std::size_t>(kSettingLanguage)];
    std::vector<int> buttons;
    buttons.reserve(kSupportedLanguageCount);
    for (int i = 0; i < kSupportedLanguageCount; ++i) {
        const int root =
            append_choice_button(runtime, catalog, kSettingsLanguagePanelPath, i, language, error);
        if (root < 0) {
            runtime.end_update();
            return false;
        }
        set_choice_button_state(runtime, root, i == selected_language, error);
        buttons.push_back(root);
    }
    runtime.end_update();

    if (report != nullptr) {
        fill_settings_static_report(runtime, report);
        report->language_buttons = std::move(buttons);
    }
    return true;
}

bool apply_language_select_content(ScreenRuntime& runtime, WidgetCatalog& catalog,
                                   const SettingsContentState& state,
                                   LanguageSelectBindingReport* report, std::string* error)
{
    if (!runtime.ready()) {
        if (error != nullptr) {
            *error = "runtime content: language select runtime is not loaded";
        }
        return false;
    }
    if (report != nullptr) {
        *report = LanguageSelectBindingReport();
    }
    LocalizationStore& localization = catalog.localization();
    if (!localization_ready(localization, error)) {
        return false;
    }
    if (catalog.find_package(kLanguageChoiceAsset) == nullptr) {
        if (error != nullptr) {
            *error = std::string("runtime content: catalog has no ") + kLanguageChoiceAsset +
                     " layout package";
        }
        return false;
    }
    if (!require_node_path(runtime, kLanguageSelectButtonBoxPath, "language button box",
                           error) ||
        !require_node_path(runtime, kLanguageSelectDecidePath, "language select decide label",
                           error)) {
        return false;
    }
    const int box_idx = runtime.find_node(kLanguageSelectButtonBoxPath);
    if (runtime.model().nodes[static_cast<std::size_t>(box_idx)].kind !=
        WidgetKind::UniformGridPanel) {
        if (error != nullptr) {
            *error = "runtime content: LanguageButtonBox is not a UniformGridPanel";
        }
        return false;
    }

    const std::string language = normalize_content_language(state.text_language);
    runtime.begin_update();
    const int removed = runtime.clear_appended_children(kLanguageSelectButtonBoxPath);
    if (removed < 0) {
        runtime.end_update();
        if (error != nullptr) {
            *error = "runtime content: failed to clear appended language buttons";
        }
        return false;
    }
    runtime.set_text(kLanguageSelectDecidePath,
                     resolve_table_key(localization, "SYS_05BTN_SET", "SYS_05BTN_SET_051",
                                       language));

    const int selected_language = state.selected[static_cast<std::size_t>(kSettingLanguage)];
    std::vector<int> buttons;
    buttons.reserve(kSupportedLanguageCount);
    for (int i = 0; i < kSupportedLanguageCount; ++i) {
        const int root = append_choice_button(runtime, catalog, kLanguageSelectButtonBoxPath, i,
                                              language, error);
        if (root < 0) {
            runtime.end_update();
            return false;
        }
        set_choice_button_state(runtime, root, i == selected_language, error);
        buttons.push_back(root);
    }
    runtime.end_update();

    if (report != nullptr) {
        report->button_box_node = runtime.find_node(kLanguageSelectButtonBoxPath);
        report->decide_text_node = runtime.find_node(kLanguageSelectDecidePath);
        report->language_buttons = std::move(buttons);
        report->node_count_after = runtime.node_count();
    }
    return true;
}

}  // namespace dg::ui::flow
