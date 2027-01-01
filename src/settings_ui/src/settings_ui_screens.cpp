// Isolated settings/pause screen definitions (dgps4.ui_screen/1) and
// localization fallbacks (task r23).
#include "dg/settings_ui/settings_ui_screens.hpp"

#include <cstdio>
#include <initializer_list>
#include <string>
#include <utility>
#include <vector>

#include "loc_ui/loc_ui_runtime.h"
#include "ui/runtime/ui_screen_runtime.h"

namespace dg {
namespace settings_ui {

namespace {

std::string json_escape(std::string_view text)
{
    std::string out;
    out.reserve(text.size() + 8);
    for (const char raw : text) {
        const unsigned char c = static_cast<unsigned char>(raw);
        switch (c) {
        case '"': out += "\\\""; break;
        case '\\': out += "\\\\"; break;
        case '\n': out += "\\n"; break;
        case '\r': out += "\\r"; break;
        case '\t': out += "\\t"; break;
        default:
            if (c < 0x20) {
                char buf[8];
                std::snprintf(buf, sizeof(buf), "\\u%04x", static_cast<unsigned>(c));
                out += buf;
            } else {
                out += raw;
            }
            break;
        }
    }
    return out;
}

std::string quote(const std::string& text)
{
    return "\"" + json_escape(text) + "\"";
}

std::string canvas_slot(int x, int y, int w, int h)
{
    return "{\"class\":\"CanvasPanelSlot\",\"anchors\":[0,0,0,0],\"offsets\":[" +
           std::to_string(x) + "," + std::to_string(y) + "," + std::to_string(w) + "," +
           std::to_string(h) + "],\"alignment\":[0,0]}";
}

std::string stretch_slot()
{
    return "{\"class\":\"CanvasPanelSlot\",\"anchors\":[0,0,1,1],\"offsets\":[0,0,0,0],"
           "\"alignment\":[0,0]}";
}

std::string button_label_slot()
{
    return "{\"class\":\"ButtonSlot\",\"horizontal_alignment\":\"Center\","
           "\"vertical_alignment\":\"Center\"}";
}

struct NavEdges {
    std::string up;
    std::string down;
    std::string left;
    std::string right;
};

std::string nav_prop(const NavEdges& nav)
{
    std::string out = "\"nav\":{";
    bool first = true;
    const auto add = [&out, &first](const char* key, const std::string& value) {
        if (value.empty()) {
            return;
        }
        if (!first) {
            out += ",";
        }
        first = false;
        out += quote(key) + ":" + quote(value);
    };
    add("up", nav.up);
    add("down", nav.down);
    add("left", nav.left);
    add("right", nav.right);
    out += "}";
    return out;
}

std::string text_node(const std::string& name, const std::string& slot,
                      const std::string& text, int font_size, const char* justify,
                      const std::string& extra = "")
{
    std::string out = "{\"type\":\"TextBlock\",\"name\":" + quote(name) + ",\"slot\":" + slot +
                      ",\"visibility\":\"HitTestInvisible\",\"text\":" + quote(text) +
                      ",\"font_size\":" + std::to_string(font_size) + ",\"justify\":" +
                      quote(justify);
    if (!extra.empty()) {
        out += "," + extra;
    }
    out += "}";
    return out;
}

std::string button_node(const std::string& name, const std::string& slot,
                        const std::string& action, const std::string& label, int font_size,
                        const NavEdges& nav = {}, const std::string& extra = "")
{
    std::string out = "{\"type\":\"Button\",\"name\":" + quote(name) + ",\"slot\":" + slot +
                      ",\"focusable\":true,\"on_click\":" + quote(action);
    const std::string nav_text = nav_prop(nav);
    if (!nav_text.empty() && nav_text != "\"nav\":{}") {
        out += "," + nav_text;
    }
    if (!extra.empty()) {
        out += "," + extra;
    }
    out += ",\"children\":[" +
           text_node("Label", button_label_slot(), label, font_size, "center") + "]}";
    return out;
}

std::string canvas_node(const std::string& name, const std::string& slot,
                        const std::string& extra, const std::vector<std::string>& children)
{
    std::string out = "{\"type\":\"CanvasPanel\",\"name\":" + quote(name);
    if (!slot.empty()) {
        out += ",\"slot\":" + slot;
    }
    out += ",\"visibility\":\"SelfHitTestInvisible\"";
    if (!extra.empty()) {
        out += "," + extra;
    }
    out += ",\"children\":[";
    for (std::size_t i = 0; i < children.size(); ++i) {
        if (i != 0) {
            out += ",";
        }
        out += children[i];
    }
    out += "]}";
    return out;
}

std::string visible_when_not(const std::string& var)
{
    return "\"visible_when\":" + quote("!" + var);
}

std::string visible_when_var(const std::string& var)
{
    return "\"visible_when\":" + quote(var);
}

std::string visible_when_eq(const std::string& var, const std::string& value)
{
    return "\"visible_when\":{\"var\":" + quote(var) + ",\"eq\":" + quote(value) + "}";
}

std::string wrap_screen(const std::string& name, const std::string& state_json,
                        const std::string& root_json)
{
    return "{\"schema\":\"dgps4.ui_screen/1\",\"name\":" + quote(name) +
           ",\"design_size\":[1920,1080],\"state\":" + state_json + ",\"root\":" + root_json +
           "}";
}

// ---- Settings screen ------------------------------------------------------

// Builds a settings page as a CanvasPanel with one Row_<key> CanvasPanel per
// option. Absolute nav paths are derived from the parent page path prefix.
std::string build_settings_page(const std::string& page_name, SettingCategory category,
                                const std::string& page_path, const std::string& tab_button_path,
                                const std::string& defaults_button_path)
{
    const std::vector<const SettingOption*> options =
        setting_options_for_category(category);
    const std::string row_parent = page_path;

    struct RowInfo {
        const SettingOption* option = nullptr;
        std::string first_control;
        std::string prev_control;
        std::string next_control;
        std::string toggle_control;
        std::string label_text;
        std::string value_text;
    };
    std::vector<RowInfo> rows;
    rows.reserve(options.size());
    for (const SettingOption* option : options) {
        RowInfo info;
        info.option = option;
        const std::string row = row_parent + "/Row_" + option->key;
        if (option->kind == SettingKind::Bool) {
            info.toggle_control = row + "/Toggle";
            info.first_control = info.toggle_control;
        } else {
            info.prev_control = row + "/Prev";
            info.next_control = row + "/Next";
            info.first_control = info.prev_control;
        }
        info.label_text = option->label;
        info.value_text = format_setting_value(*option, default_setting_value(option->id),
                                               nullptr);
        rows.push_back(std::move(info));
    }

    std::vector<std::string> row_nodes;
    row_nodes.reserve(rows.size());
    for (std::size_t i = 0; i < rows.size(); ++i) {
        const RowInfo& row = rows[i];
        const SettingOption& option = *row.option;
        const int y = static_cast<int>(i) * 58;
        const std::string up_target =
            i == 0 ? tab_button_path : rows[i - 1].first_control;
        const std::string down_target =
            i + 1 < rows.size() ? rows[i + 1].first_control : defaults_button_path;

        std::vector<std::string> children;
        children.push_back(text_node("Label", canvas_slot(8, 0, 350, 52), row.label_text, 20,
                                     "left"));

        if (option.kind == SettingKind::Bool) {
            NavEdges nav;
            nav.up = up_target;
            nav.down = down_target;
            children.push_back(button_node("Toggle", canvas_slot(500, 4, 260, 44),
                                           "setting." + option.key + ".toggle", row.value_text,
                                           20, nav));
        } else {
            NavEdges prev_nav;
            prev_nav.right = row.next_control;
            prev_nav.up = up_target;
            prev_nav.down = down_target;
            children.push_back(button_node("Prev", canvas_slot(370, 4, 60, 44),
                                           "setting." + option.key + ".prev", "<", 20,
                                           prev_nav));
            children.push_back(text_node("Value", canvas_slot(440, 0, 260, 52), row.value_text,
                                         20, "center"));
            NavEdges next_nav;
            next_nav.left = row.prev_control;
            next_nav.up = up_target;
            next_nav.down = down_target;
            children.push_back(button_node("Next", canvas_slot(710, 4, 60, 44),
                                           "setting." + option.key + ".next", ">", 20,
                                           next_nav));
        }

        const std::string row_slot =
            "{\"class\":\"CanvasPanelSlot\",\"anchors\":[0,0,0,0],\"offsets\":[0," +
            std::to_string(y) + ",860,52],\"alignment\":[0,0]}";
        row_nodes.push_back(canvas_node("Row_" + option.key, row_slot, "", children));
    }

    return canvas_node(page_name, canvas_slot(420, 300, 860, 580),
                       visible_when_eq("tab", setting_category_token(category)), row_nodes);
}

std::string build_language_page()
{
    std::vector<std::string> buttons;
    const std::vector<UiLanguageOption>& languages = ui_language_options();
    const std::string prefix = "SettingsRoot/MainContent/LanguagePage/LangButton_";
    for (std::size_t i = 0; i < languages.size(); ++i) {
        const UiLanguageOption& language = languages[i];
        const std::string name = "LangButton_" + ui_language_button_name(language.ui_id);
        NavEdges nav;
        nav.up = i == 0 ? std::string(settings_paths::kTabLanguageButton)
                        : prefix + ui_language_button_name(languages[i - 1].ui_id);
        nav.down = i + 1 < languages.size()
                       ? prefix + ui_language_button_name(languages[i + 1].ui_id)
                       : std::string(settings_paths::kDefaultsButton);
        buttons.push_back(button_node(
            name, canvas_slot(0, static_cast<int>(i) * 38, 720, 34),
            "language.select." + language.ui_id, language.fallback_label, 18, nav));
    }
    return canvas_node("LanguagePage", canvas_slot(600, 300, 720, 580),
                       visible_when_eq("tab", "language"), buttons);
}

std::string build_settings_screen()
{
    const auto fb = [](const char* key) { return localization_fallback(key); };

    std::vector<std::string> main_children;
    main_children.push_back(text_node("Title", canvas_slot(360, 60, 1200, 70),
                                      fb("SYS_05BTN_SET.SYS_05BTN_SET_000"), 42, "center"));

    NavEdges general_tab_nav;
    general_tab_nav.left = settings_paths::kTabLanguageButton;
    general_tab_nav.right = settings_paths::kTabSoundButton;
    main_children.push_back(button_node(
        "TabGeneralButton", canvas_slot(450, 160, 340, 60), "tab.select.general",
        fb("SYS_05BTN_SET.SYS_05BTN_SET_010"), 24, general_tab_nav));

    NavEdges sound_tab_nav;
    sound_tab_nav.left = settings_paths::kTabGeneralButton;
    sound_tab_nav.right = settings_paths::kTabLanguageButton;
    main_children.push_back(button_node(
        "TabSoundButton", canvas_slot(790, 160, 340, 60), "tab.select.sound",
        fb("SYS_05BTN_SET.SYS_05BTN_SET_011"), 24, sound_tab_nav));

    NavEdges language_tab_nav;
    language_tab_nav.left = settings_paths::kTabSoundButton;
    language_tab_nav.right = settings_paths::kTabGeneralButton;
    main_children.push_back(button_node(
        "TabLanguageButton", canvas_slot(1130, 160, 340, 60), "tab.select.language",
        fb("SYS_05BTN_SET.SYS_05BTN_SET_012"), 24, language_tab_nav));

    main_children.push_back(text_node("TabDescription", canvas_slot(360, 236, 1200, 44),
                                      fb("SYS_05BTN_SET.SYS_05BTN_SET_020"), 20, "center"));

    main_children.push_back(build_settings_page(
        "GeneralPage", SettingCategory::General, settings_paths::kGeneralPage,
        settings_paths::kTabGeneralButton, settings_paths::kDefaultsButton));
    main_children.push_back(build_settings_page(
        "SoundPage", SettingCategory::Sound, settings_paths::kSoundPage,
        settings_paths::kTabSoundButton, settings_paths::kDefaultsButton));
    main_children.push_back(build_language_page());

    main_children.push_back(text_node("StatusText", canvas_slot(360, 900, 1200, 36), "", 18,
                                      "center"));

    NavEdges defaults_nav;
    defaults_nav.right = settings_paths::kConfirmButton;
    main_children.push_back(button_node(
        "DefaultsButton", canvas_slot(570, 954, 240, 60), "settings.defaults",
        fb("SYS_05BTN_SET.SYS_05BTN_SET_050"), 22, defaults_nav));

    NavEdges confirm_nav;
    confirm_nav.left = settings_paths::kDefaultsButton;
    confirm_nav.right = settings_paths::kBackButton;
    main_children.push_back(button_node(
        "ConfirmButton", canvas_slot(840, 954, 240, 60), "settings.confirm",
        fb("SYS_05BTN_SET.SYS_05BTN_SET_051"), 22, confirm_nav));

    NavEdges back_nav;
    back_nav.left = settings_paths::kConfirmButton;
    main_children.push_back(button_node(
        "BackButton", canvas_slot(1110, 954, 240, 60), "settings.back",
        fb("SYS_05BTN_SET.SYS_05BTN_SET_052"), 22, back_nav));

    const std::string main_content =
        canvas_node("MainContent", stretch_slot(), visible_when_not("confirm_open"),
                    main_children);

    NavEdges yes_nav;
    yes_nav.right = settings_paths::kConfirmNoButton;
    NavEdges no_nav;
    no_nav.left = settings_paths::kConfirmYesButton;
    std::vector<std::string> overlay_children;
    overlay_children.push_back(text_node("ConfirmMessage", canvas_slot(440, 440, 1040, 90),
                                         fb("SYS_05BTN_SET.SYS_05BTN_SET_060"), 26, "center"));
    overlay_children.push_back(button_node(
        "ConfirmYesButton", canvas_slot(760, 590, 180, 64), "settings.confirm_yes",
        fb("SYS_05BTN_SET.SYS_05BTN_SET_061"), 24, yes_nav));
    overlay_children.push_back(button_node(
        "ConfirmNoButton", canvas_slot(1000, 590, 180, 64), "settings.confirm_no",
        fb("SYS_05BTN_SET.SYS_05BTN_SET_062"), 24, no_nav));
    overlay_children.push_back(text_node("ConfirmStatusText", canvas_slot(440, 680, 1040, 44),
                                         "", 18, "center"));
    const std::string overlay = canvas_node("ConfirmOverlay", stretch_slot(),
                                            visible_when_var("confirm_open"), overlay_children);

    std::vector<std::string> root_children = {main_content, overlay};
    const std::string root = canvas_node("SettingsRoot", "", "", root_children);
    return wrap_screen("settings", "{\"confirm_open\":false,\"tab\":\"general\"}", root);
}

// ---- Pause menu screen ----------------------------------------------------

std::string build_pause_screen()
{
    const auto fb = [](const char* key) { return localization_fallback(key); };

    std::vector<std::string> status_children;
    struct StatusRow {
        const char* label_name;
        const char* value_name;
        const char* label_key;
    };
    const StatusRow status_rows[] = {
        {"LevelLabel", "LevelValue", "SYS_05BTN_MNU.SYS_05BTN_MNU_015"},
        {"MaxIntoxicationLabel", "MaxIntoxicationValue", "SYS_05BTN_MNU.SYS_05BTN_MNU_020"},
        {"LivesLabel", "LivesValue", "SYS_05BTN_MNU.SYS_05BTN_MNU_021"},
        {"StartingHandLabel", "StartingHandValue", "SYS_05BTN_MNU.SYS_05BTN_MNU_022"},
        {"MaxHandLabel", "MaxHandValue", "SYS_05BTN_MNU.SYS_05BTN_MNU_023"},
        {"SoulsLabel", "SoulsValue", "SYS_05BTN_MNU.SYS_05BTN_MNU_024"},
    };
    for (int i = 0; i < 6; ++i) {
        const int y = i * 72;
        status_children.push_back(text_node(status_rows[i].label_name,
                                             canvas_slot(0, y, 300, 48),
                                             fb(status_rows[i].label_key), 22, "left"));
        status_children.push_back(text_node(status_rows[i].value_name,
                                             canvas_slot(310, y, 180, 48),
                                             i == 0 ? "1" : "0", 22, "right"));
    }
    const std::string status_panel =
        canvas_node("StatusPanel", canvas_slot(180, 180, 520, 460), "", status_children);

    std::vector<std::string> menu_buttons;
    struct MenuButtonDef {
        const char* name;
        const char* action;
        const char* label_key;
        const char* nav_up_name;
        const char* nav_down_name;
    };
    const MenuButtonDef menu_defs[] = {
        {"TrickListButton", "pause.trick_list", "SYS_05BTN_MNU.SYS_05BTN_MNU_010",
         "BackButton", "SettingsButton"},
        {"SettingsButton", "pause.settings", "SYS_05BTN_MNU.SYS_05BTN_MNU_011",
         "TrickListButton", "TitleButton"},
        {"TitleButton", "pause.title", "SYS_05BTN_MNU.SYS_05BTN_MNU_012",
         "SettingsButton", "QuitButton"},
        {"QuitButton", "pause.quit", "SYS_05BTN_MNU.SYS_05BTN_MNU_013",
         "TitleButton", "BackButton"},
        {"BackButton", "pause.back", "SYS_05BTN_MNU.SYS_05BTN_MNU_014",
         "QuitButton", "TrickListButton"},
    };
    const std::string menu_prefix = "PauseRoot/MainContent/MenuButtons/";
    for (const MenuButtonDef& def : menu_defs) {
        NavEdges nav;
        nav.up = menu_prefix + def.nav_up_name;
        nav.down = menu_prefix + def.nav_down_name;
        const std::string slot =
            "{\"class\":\"VerticalBoxSlot\",\"padding\":[8,8,8,8],\"h_align\":\"Fill\"}";
        menu_buttons.push_back(button_node(def.name, slot, def.action, fb(def.label_key), 28,
                                           nav));
    }
    const std::string menu_buttons_json = [&menu_buttons]() {
        std::string out =
            "{\"type\":\"VerticalBox\",\"name\":\"MenuButtons\",\"slot\":" +
            canvas_slot(760, 220, 520, 480) +
            ",\"visibility\":\"SelfHitTestInvisible\",\"children\":[";
        for (std::size_t i = 0; i < menu_buttons.size(); ++i) {
            if (i != 0) {
                out += ",";
            }
            out += menu_buttons[i];
        }
        out += "]}";
        return out;
    }();

    std::vector<std::string> main_children;
    main_children.push_back(text_node("Title", canvas_slot(360, 70, 1200, 70),
                                      fb("SYS_05BTN_MNU.SYS_05BTN_MNU_000"), 42, "center"));
    main_children.push_back(status_panel);
    main_children.push_back(menu_buttons_json);
    main_children.push_back(text_node("TrickNewBadge", canvas_slot(1160, 236, 90, 32),
                                      fb("SYS_05BTN_MNU.SYS_05BTN_MNU_030"), 20, "center",
                                      visible_when_var("show_trick_badge")));

    const std::string main_content =
        canvas_node("MainContent", stretch_slot(), visible_when_not("confirm_open"),
                    main_children);

    NavEdges ok_nav;
    ok_nav.right = pause_paths::kConfirmCancelButton;
    NavEdges cancel_nav;
    cancel_nav.left = pause_paths::kConfirmOkButton;
    std::vector<std::string> overlay_children;
    overlay_children.push_back(text_node("ConfirmMessage", canvas_slot(360, 400, 1200, 130),
                                         fb("SYS_05BTN_MNU.SYS_05BTN_MNU_040"), 26, "center"));
    overlay_children.push_back(button_node(
        "ConfirmOkButton", canvas_slot(760, 590, 180, 64), "pause.confirm_ok",
        fb("SYS_05BTN_MNU.SYS_05BTN_MNU_060"), 24, ok_nav));
    overlay_children.push_back(button_node(
        "ConfirmCancelButton", canvas_slot(1000, 590, 180, 64), "pause.confirm_cancel",
        fb("SYS_05BTN_MNU.SYS_05BTN_MNU_014"), 24, cancel_nav));
    const std::string overlay = canvas_node("ConfirmOverlay", stretch_slot(),
                                            visible_when_var("confirm_open"), overlay_children);

    std::vector<std::string> root_children = {main_content, overlay};
    const std::string root = canvas_node("PauseRoot", "", "", root_children);
    return wrap_screen("pause_menu", "{\"confirm_open\":false,\"show_trick_badge\":false}",
                       root);
}

// ---- Localization fallback table -----------------------------------------

struct FallbackEntry {
    const char* key;
    const char* text;
};

const FallbackEntry kFallbackTable[] = {
    {"SYS_05BTN_SET.SYS_05BTN_SET_000", "SETTINGS"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_010", "General Settings"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_011", "Sound Settings"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_012", "Language Settings"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_020", "Change general settings."},
    {"SYS_05BTN_SET.SYS_05BTN_SET_021", "Change sound settings."},
    {"SYS_05BTN_SET.SYS_05BTN_SET_022", "Change language settings."},
    {"SYS_05BTN_SET.SYS_05BTN_SET_034", "Text Speed"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_035", "Camera Sensitivity"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_036", "Invert Camera"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_037", "On"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_038", "Off"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_040", "Master Volume"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_041", "Music"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_042", "Sound Effects"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_043", "Voice"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_050", "Default"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_051", "Confirm"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_052", "Back"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_060", "Apply settings?"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_061", "YES"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_062", "NO"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_084", "Slow"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_085", "Normal"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_086", "Fast"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_087", "MAX"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_ADD_000", "Special Effects"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_ADD_010", "Exploration FOV"},
    {"SYS_05BTN_SET.SYS_05BTN_SET_ADD_020", "Movement Speed"},
    {"SYS_05BTN_MNU.SYS_05BTN_MNU_000", "MENU"},
    {"SYS_05BTN_MNU.SYS_05BTN_MNU_010", "Drunken Deception"},
    {"SYS_05BTN_MNU.SYS_05BTN_MNU_011", "Settings"},
    {"SYS_05BTN_MNU.SYS_05BTN_MNU_012", "Title Screen"},
    {"SYS_05BTN_MNU.SYS_05BTN_MNU_013", "Quit Game"},
    {"SYS_05BTN_MNU.SYS_05BTN_MNU_014", "Back"},
    {"SYS_05BTN_MNU.SYS_05BTN_MNU_015", "LEVEL"},
    {"SYS_05BTN_MNU.SYS_05BTN_MNU_020", "Max Intoxication"},
    {"SYS_05BTN_MNU.SYS_05BTN_MNU_021", "Lives (number of candles)"},
    {"SYS_05BTN_MNU.SYS_05BTN_MNU_022", "Starting Hand Size"},
    {"SYS_05BTN_MNU.SYS_05BTN_MNU_023", "Max Hand Size"},
    {"SYS_05BTN_MNU.SYS_05BTN_MNU_024", "Souls"},
    {"SYS_05BTN_MNU.SYS_05BTN_MNU_030", "NEW"},
    {"SYS_05BTN_MNU.SYS_05BTN_MNU_040",
     "Return to the title screen?\nThe current round will not be saved."},
    {"SYS_05BTN_MNU.SYS_05BTN_MNU_041",
     "Quit the game?\nThe current round will not be saved."},
    {"SYS_05BTN_MNU.SYS_05BTN_MNU_060", "OK"},
    {"SYS_05BTN_LNG.SYS_05BTN_LNG_000", "English"},
    {"SYS_05BTN_LNG.SYS_05BTN_LNG_010", "\u65e5\u672c\u8a9e"},
    {"SYS_05BTN_LNG.SYS_05BTN_LNG_020", "\u7b80\u4f53\u4e2d\u6587"},
    {"SYS_05BTN_LNG.SYS_05BTN_LNG_030", "\u7e41\u9ad4\u4e2d\u6587"},
    {"SYS_05BTN_LNG.SYS_05BTN_LNG_040", "\ud55c\uad6d\uc5b4"},
    {"SYS_05BTN_LNG.SYS_05BTN_LNG_050", "\u0420\u0443\u0441\u0441\u043a\u0438\u0439"},
    {"SYS_05BTN_LNG.SYS_05BTN_LNG_060", "Fran\u00e7ais"},
    {"SYS_05BTN_LNG.SYS_05BTN_LNG_070", "Deutsch"},
    {"SYS_05BTN_LNG.SYS_05BTN_LNG_080", "Espa\u00f1ol (Espa\u00f1a)"},
    {"SYS_05BTN_LNG.SYS_05BTN_LNG_090", "Espa\u00f1ol (Latinoam\u00e9rica)"},
    {"SYS_05BTN_LNG.SYS_05BTN_LNG_100", "Italiano"},
    {"SYS_05BTN_LNG.SYS_05BTN_LNG_110", "Portugu\u00eas (Brasil)"},
    {"SYS_05BTN_LNG.SYS_05BTN_LNG_120", "Polski"},
    {"SYS_05BTN_LNG.SYS_05BTN_LNG_130", "T\u00fcrk\u00e7e"},
    {"SYS_05BTN_LNG.SYS_05BTN_LNG_140", "\u0e44\u0e17\u0e22"},
};

}  // namespace

std::string localization_fallback(std::string_view key)
{
    for (const FallbackEntry& entry : kFallbackTable) {
        if (key == entry.key) {
            return entry.text;
        }
    }
    return std::string();
}

std::string localize_text(dg::loc_ui::LocUiRuntime* loc, std::string_view key)
{
    if (loc != nullptr && loc->loaded() && !key.empty()) {
        const dg::loc_ui::Lookup found = loc->lookup(std::string(key));
        if (found.found && !found.text.empty()) {
            return found.text;
        }
    }
    const std::string fallback = localization_fallback(key);
    if (!fallback.empty()) {
        return fallback;
    }
    return std::string(key);
}

const std::vector<ScreenDefinition>& screen_definitions()
{
    static const std::vector<ScreenDefinition> definitions = {
        {kSettingsScreenId, "SYS_05BTN_SET.SYS_05BTN_SET_000", build_settings_screen()},
        {kPauseMenuScreenId, "SYS_05BTN_MNU.SYS_05BTN_MNU_000", build_pause_screen()},
    };
    return definitions;
}

const ScreenDefinition* find_screen_definition(const std::string& id)
{
    for (const ScreenDefinition& definition : screen_definitions()) {
        if (definition.id == id) {
            return &definition;
        }
    }
    return nullptr;
}

std::string screen_definition_json(const std::string& id)
{
    const ScreenDefinition* definition = find_screen_definition(id);
    return definition != nullptr ? definition->json : std::string();
}

bool register_screens(const ScreenRegistrar& registrar, std::string* error)
{
    if (error != nullptr) {
        error->clear();
    }
    if (!registrar) {
        if (error != nullptr) {
            *error = "screen registrar is empty";
        }
        return false;
    }
    for (const ScreenDefinition& definition : screen_definitions()) {
        std::string detail;
        if (!registrar(definition, &detail)) {
            if (error != nullptr) {
                *error = detail.empty() ? "failed to register screen '" + definition.id + "'"
                                        : "failed to register screen '" + definition.id +
                                              "': " + detail;
            }
            return false;
        }
    }
    return true;
}

bool load_screen_into(dg::ui::ScreenRuntime& runtime, const std::string& id,
                      std::string* error)
{
    const ScreenDefinition* definition = find_screen_definition(id);
    if (definition == nullptr) {
        if (error != nullptr) {
            *error = "unknown settings_ui screen id '" + id + "'";
        }
        return false;
    }
#if !defined(DG_TARGET_PS4) || !DG_TARGET_PS4
    return runtime.load_synthetic(definition->json, error);
#else
    // PS4 has no synthetic JSON screen builder; the runtime settings/pause UI
    // is mounted from the extracted WB_Setting / WB_GameMenu widget layouts
    // through UiFlowRuntime (see RuntimeEngine::openSettings/pauseGame).
    (void)runtime;
    (void)definition;
    if (error != nullptr) {
        *error = "settings_ui synthetic screen JSON is host-only; on PS4 mount the "
                 "extracted WB_Setting screen through UiFlowRuntime";
    }
    return false;
#endif
}

// ---- Settings screen node paths ------------------------------------------

std::string settings_page_path(SettingCategory category)
{
    switch (category) {
    case SettingCategory::General: return settings_paths::kGeneralPage;
    case SettingCategory::Sound: return settings_paths::kSoundPage;
    case SettingCategory::Language: return settings_paths::kLanguagePage;
    }
    return settings_paths::kGeneralPage;
}

std::string settings_option_label_path(const SettingOption& option)
{
    if (option.kind == SettingKind::Language) {
        return std::string();
    }
    return settings_page_path(option.category) + "/Row_" + option.key + "/Label";
}

std::string settings_option_value_path(const SettingOption& option)
{
    if (option.kind == SettingKind::Language) {
        return std::string();
    }
    if (option.kind == SettingKind::Bool) {
        return settings_page_path(option.category) + "/Row_" + option.key + "/Toggle/Label";
    }
    return settings_page_path(option.category) + "/Row_" + option.key + "/Value";
}

std::string settings_option_prev_path(const SettingOption& option)
{
    if (option.kind == SettingKind::Language || option.kind == SettingKind::Bool) {
        return std::string();
    }
    return settings_page_path(option.category) + "/Row_" + option.key + "/Prev";
}

std::string settings_option_next_path(const SettingOption& option)
{
    if (option.kind == SettingKind::Language || option.kind == SettingKind::Bool) {
        return std::string();
    }
    return settings_page_path(option.category) + "/Row_" + option.key + "/Next";
}

std::string settings_option_toggle_path(const SettingOption& option)
{
    if (option.kind != SettingKind::Bool) {
        return std::string();
    }
    return settings_page_path(option.category) + "/Row_" + option.key + "/Toggle";
}

std::string settings_option_label_path(SettingId id)
{
    const SettingOption* option = find_setting_option(id);
    return option != nullptr ? settings_option_label_path(*option) : std::string();
}

std::string settings_option_value_path(SettingId id)
{
    const SettingOption* option = find_setting_option(id);
    return option != nullptr ? settings_option_value_path(*option) : std::string();
}

std::string settings_option_prev_path(SettingId id)
{
    const SettingOption* option = find_setting_option(id);
    return option != nullptr ? settings_option_prev_path(*option) : std::string();
}

std::string settings_option_next_path(SettingId id)
{
    const SettingOption* option = find_setting_option(id);
    return option != nullptr ? settings_option_next_path(*option) : std::string();
}

std::string settings_option_toggle_path(SettingId id)
{
    const SettingOption* option = find_setting_option(id);
    return option != nullptr ? settings_option_toggle_path(*option) : std::string();
}

std::string settings_language_button_path(std::string_view ui_id)
{
    const std::string safe = ui_language_button_name(ui_id);
    if (safe.empty()) {
        return std::string();
    }
    return std::string(settings_paths::kLanguagePage) + "/LangButton_" + safe;
}

std::string settings_language_button_label_path(std::string_view ui_id)
{
    const std::string button = settings_language_button_path(ui_id);
    return button.empty() ? std::string() : button + "/Label";
}

}  // namespace settings_ui
}  // namespace dg
