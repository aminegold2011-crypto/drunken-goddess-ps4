#include "ui/screens/ui_bindings.h"

#include <algorithm>
#include <cstdio>
#include <sstream>

#include "ui/runtime/ui_catalog.h"

namespace dg::ui::screens {

// ---------------------------------------------------------------------------
// Small JSON helpers (deterministic writer used by bindings + snapshots)
// ---------------------------------------------------------------------------

std::string json_escape(const std::string& s)
{
    std::string out;
    out.reserve(s.size() + 8);
    for (std::size_t i = 0; i < s.size(); ++i) {
        const unsigned char c = static_cast<unsigned char>(s[i]);
        switch (c) {
            case '"': out += "\\\""; break;
            case '\\': out += "\\\\"; break;
            case '\b': out += "\\b"; break;
            case '\f': out += "\\f"; break;
            case '\n': out += "\\n"; break;
            case '\r': out += "\\r"; break;
            case '\t': out += "\\t"; break;
            default:
                if (c < 0x20) {
                    char buf[8];
                    std::snprintf(buf, sizeof(buf), "\\u%04x", static_cast<unsigned>(c));
                    out += buf;
                } else {
                    out.push_back(static_cast<char>(c));
                }
                break;
        }
    }
    return out;
}

std::string json_quote(const std::string& s)
{
    return "\"" + json_escape(s) + "\"";
}

namespace {

void append_field(std::string& out, bool& first, const char* key, const std::string& value)
{
    if (value.empty()) {
        return;
    }
    if (!first) {
        out += ",";
    }
    first = false;
    out += "\n    " + json_quote(key) + ": " + json_quote(value);
}

void append_raw_field(std::string& out, bool& first, const char* key, const std::string& raw_json)
{
    if (!first) {
        out += ",";
    }
    first = false;
    out += "\n    " + json_quote(key) + ": " + raw_json;
}

std::string last_path_component(const std::string& path)
{
    const std::size_t slash = path.find_last_of('/');
    return slash == std::string::npos ? path : path.substr(slash + 1);
}

// ---------------------------------------------------------------------------
// Control builder helpers
// ---------------------------------------------------------------------------

struct CtrlBuilder {
    ControlDef c;

    CtrlBuilder(const char* action, const char* package, const char* widget)
    {
        c.action = action;
        c.package = package;
        c.widget = widget;
    }
    // Semantic label key; verifies the widget's own component text record.
    CtrlBuilder& key(const char* k)
    {
        c.label_mode = "key";
        c.label_key = k;
        c.label_widget = c.widget;
        return *this;
    }
    // Semantic label key carried by another widget (e.g. Text_Issue next to Button_Issue).
    CtrlBuilder& key_on(const char* k, const char* label_widget)
    {
        c.label_mode = "key";
        c.label_key = k;
        c.label_widget = label_widget;
        return *this;
    }
    // String-table key supplied by Blueprint runtime (not attached to a layout widget).
    CtrlBuilder& runtime_key(const char* k, const char* table = "UI")
    {
        c.label_mode = "runtime_key";
        c.label_key = k;
        c.label_table = table;
        return *this;
    }
    CtrlBuilder& literal(const char* text)
    {
        c.label_mode = "literal";
        c.label_literal = text;
        return *this;
    }
    CtrlBuilder& runtime_var(const char* var, const char* fallback_location, const char* fallback_literal = "")
    {
        c.label_mode = "runtime_var";
        c.label_var = var;
        c.label_fallback_location = fallback_location;
        c.label_literal = fallback_literal;
        return *this;
    }
    CtrlBuilder& choice_option()
    {
        c.label_mode = "choice_option";
        return *this;
    }
    CtrlBuilder& del(const char* component, const char* delegate)
    {
        c.component = component;
        c.delegate = delegate;
        return *this;
    }
    CtrlBuilder& guard(const char* g)
    {
        c.guard = g;
        return *this;
    }
    CtrlBuilder& vis(const char* v)
    {
        c.visibility = v;
        return *this;
    }
    CtrlBuilder& page(const char* p)
    {
        c.page = p;
        return *this;
    }
    CtrlBuilder& group(const char* g)
    {
        c.x07_group = g;
        return *this;
    }
    CtrlBuilder& nonfocus()
    {
        c.focusable = false;
        return *this;
    }
    CtrlBuilder& def()
    {
        c.default_focus = true;
        return *this;
    }
    CtrlBuilder& note(const char* n)
    {
        c.note = n;
        return *this;
    }
    operator ControlDef() const { return c; }
};

LayoutRef Layout(const char* package, const char* group, bool primary, const char* note = "")
{
    LayoutRef r;
    r.package = package;
    r.x07_group = group;
    r.primary = primary;
    r.note = note;
    return r;
}

struct ExtraText {
    std::string screen;
    std::string suffix;
    std::string package;
    std::string key;
    std::string table;
    std::string text_location;
    std::string label_widget;
    bool runtime_text = false;
    std::string note;
};

std::vector<ExtraText> extra_text_bindings()
{
    std::vector<ExtraText> v;
    auto add = [&](const char* screen, const char* suffix, const char* package, const char* key,
                   const char* location, const char* label_widget = nullptr, bool runtime = false,
                   const char* table = "", const char* note = "") {
        ExtraText e;
        e.screen = screen;
        e.suffix = suffix;
        e.package = package;
        e.key = key;
        e.table = table;
        e.text_location = location ? location : "";
        e.label_widget = label_widget ? label_widget : "";
        e.runtime_text = runtime;
        e.note = note;
        v.push_back(std::move(e));
    };

    // boot (WB_Boot attention notices)
    add("boot", "attention_heading", "WB_Boot", "SYS_ATTENTION_010",
        "widget:Root/Attention/TextBlock_Heading.Text");
    add("boot", "attention_body", "WB_Boot", "SYS_ATTENTION_020",
        "widget:Root/Attention/TextBlock_Body.Text");

    // title defaults (confirm dialog messages) + version/copyright
    add("title", "delete_save_confirm_message", "WB_Title", "SYS_05BTN_TTL_071",
        "default:Default__WB_Title_C.DeleteSaveConfirmMessage", nullptr, false, "",
        "DeleteSaveConfirmMessage default; shown in WB_Setting_Confirm when request DeleteSaveData");
    add("title", "new_game_confirm_message", "WB_Title", "SYS_05BTN_TTL_080",
        "default:Default__WB_Title_C.NewGameConfirmMessage", nullptr, false, "",
        "NewGameConfirmMessage default; shown in WB_Setting_Confirm when request NewGame");
    add("title", "exit_confirm_message", "WB_Title", "SYS_05BTN_TTL_090",
        "default:Default__WB_Title_C.ExitConfirmMessage", nullptr, false, "",
        "ExitConfirmMessage default; shown in WB_Setting_Confirm when request Exit");
    add("title", "version", "WB_Title", "SYS_VERSION_DEMO_000", "widget:Root/Version.Text",
        nullptr, false, "", "demo build localized version string");
    add("title", "copyright", "WB_Title", "SYS_COPYRIGHT", "", nullptr, false, "",
        "copyright text widget Root/©Alliance Arts Inc. (key presence only)");

    // credits heading
    add("credits", "heading", "WB_Credits", "SYS_05BTN_TTL_061",
        "widget:Root/PanelOverlay/WB_Common_Frame.HeadingText");

    // difficulty select
    add("difficulty_select", "heading", "WB_DifficultySelect", "SYS_SELECT_DIFFICULTY",
        "widget:Root/PanelOverlay/WB_Common_Frame.HeadingText");
    add("difficulty_select", "card_normal_description", "WB_DifficultySelect",
        "SYS_SELECT_DIFFICULTY_01_TEXT",
        "widget:Root/PanelOverlay/Content/Body/RightPanel/Card_Normal.DescriptionText");
    add("difficulty_select", "card_hard_description", "WB_DifficultySelect",
        "SYS_SELECT_DIFFICULTY_02_TEXT",
        "widget:Root/PanelOverlay/Content/Body/RightPanel/Card_Hard.DescriptionText");

    // settings heading + tab descriptions
    add("settings", "heading", "WB_Setting", "SYS_05BTN_SET_000",
        "widget:Root/PanelOverlay/WB_Common_Frame.HeadingText");
    add("settings", "tab_basic_description", "WB_Setting", "SYS_05BTN_SET_020",
        "default:Default__WB_Setting_C.TabDescriptions[0]");
    add("settings", "tab_sound_description", "WB_Setting", "SYS_05BTN_SET_021",
        "default:Default__WB_Setting_C.TabDescriptions[1]");
    add("settings", "tab_language_description", "WB_Setting", "SYS_05BTN_SET_022",
        "default:Default__WB_Setting_C.TabDescriptions[2]");

    // settings confirm (apply settings message)
    add("settings_confirm", "message", "WB_Setting_Confirm", "SYS_05BTN_SET_060",
        "widget:CanvasPanel_12/DialogBox/MessageBorder/SizeBox_0/MessageText.Text", nullptr, false, "",
        "default message; overridden per confirm request via title/game menu defaults");

    // game menu heading + confirm messages
    add("game_menu", "heading", "WB_GameMenu", "SYS_05BTN_MNU_000",
        "widget:Root/PanelOverlay/WB_Common_Frame.HeadingText");
    add("game_menu", "confirm_title_message", "WB_GameMenu", "SYS_05BTN_MNU_040",
        "default:Default__WB_GameMenu_C.ConfirmTitleMessage", nullptr, false, "",
        "TitleButton confirm message (Return to the title screen?)");
    add("game_menu", "confirm_quit_message", "WB_GameMenu", "SYS_05BTN_MNU_041",
        "default:Default__WB_GameMenu_C.ConfirmQuitMessage", nullptr, false, "",
        "QuitButton confirm message (Quit the game?)");

    // trick list heading + card defaults
    add("trick_list", "heading", "WB_TrickList", "SYS_05BTN_MNU_010",
        "widget:Root/PanelOverlay/WB_Common_Frame.HeadingText");
    add("trick_list", "unknown_text", "WB_TrickList", "SYS_05BTN_MNU_050",
        "default:Default__WB_TrickList_C.UnknownText");
    add("trick_list", "required_alcohol_format", "WB_TrickList", "SYS_05BTN_MNU_051",
        "default:Default__WB_TrickList_C.RequiredAlcoholFormat");
    add("trick_list", "required_alcohol_label", "WB_TrickList", "SYS_05BTN_ING_021",
        "default:Default__WB_TrickList_C.RequiredAlcoholLabel");
    add("trick_list", "rank_label_0", "WB_TrickList", "SYS_00TRK_00_01",
        "default:Default__WB_TrickList_C.RankLabels[0]");
    add("trick_list", "rank_label_1", "WB_TrickList", "SYS_00TRK_00_02",
        "default:Default__WB_TrickList_C.RankLabels[1]");
    add("trick_list", "rank_label_2", "WB_TrickList", "SYS_00TRK_00_03",
        "default:Default__WB_TrickList_C.RankLabels[2]");
    add("trick_list", "rank_label_3", "WB_TrickList", "SYS_00TRK_00_04",
        "default:Default__WB_TrickList_C.RankLabels[3]");

    // tips heading + comic skip confirm
    add("tips", "heading", "WB_TipsList", "SYS_BAR_TIPS",
        "widget:Root/PanelOverlay/WB_Common_Frame.HeadingText");
    add("comic", "skip_confirm_message", "WB_ComicEvent", "SYS_CONTINUE_EVE_SKIP_NORMAL",
        "default:Default__WB_ComicEvent_C.SkipConfirmMessage");

    // Blueprint runtime-only string-table references (not present in layout texts)
    add("game_over", "title_button_runtime_text", "WB_GameOver", "SYS_05BTN_END_000",
        nullptr, nullptr, true, "UI",
        "WB_GameOver sets WB_Choise Text_Left from SYS_05BTN_END_000 at runtime");
    add("game_over", "retry_button_runtime_text", "WB_GameOver", "SYS_05BTN_TTL_000",
        nullptr, nullptr, true, "UI",
        "WB_GameOver sets WB_Choise Text_Right via ResolveRetryButtonText(SYS_05BTN_TTL_000)");
    add("choice_simple", "new_game_option_runtime_text", "WB_Choice", "SYS_05BTN_TTL_000",
        nullptr, nullptr, true, "UI",
        "OpenChoiceDialog(ChallengeChoice) second option uses SYS_05BTN_TTL_000");
    return v;
}

// ---------------------------------------------------------------------------
// Screen registry
// ---------------------------------------------------------------------------

std::vector<ScreenDef> build_screen_defs()
{
    std::vector<ScreenDef> screens;

    // ---- boot -------------------------------------------------------------
    {
        ScreenDef s;
        s.id = "boot";
        s.title = "Boot / logo";
        s.summary = "WB_Boot logo movie overlay with attention notices; hands off to WB_Title on OnFinishFadeOut.";
        s.x07_groups = {"boot"};
        s.layouts = {Layout("WB_Boot", "boot", true)};
        s.layer = "root";
        s.interactive = false;
        s.has_focus = false;
        s.back_action = "";
        s.evidence = "state_machine G01; Boot.umap creates WB_Boot + WB_Title, calls ShowFirstLanguageSelectIfNeeded(WB_LanguageSelect, 10000), WB_Boot.Play LogoMovie, OnFinishFadeOut -> Show Title";
        s.tags = {"front_end"};
        screens.push_back(s);
    }

    // ---- language_select --------------------------------------------------
    {
        ScreenDef s;
        s.id = "language_select";
        s.title = "Language select";
        s.summary = "WB_LanguageSelect first-run language prompt with a single Confirm button.";
        s.x07_groups = {"boot"};
        s.layouts = {Layout("WB_LanguageSelect", "boot", true)};
        s.layer = "modal";
        s.interactive = true;
        s.has_focus = true;
        s.back_action = "";
        s.controls.push_back(CtrlBuilder("confirm", "WB_LanguageSelect", "Root/Content/DecideButton")
                                 .key("SYS_05BTN_SET_051")
                                 .def()
                                 .note("ShowFirstLanguageSelectIfNeeded(WB_LanguageSelect, 10000); one inferred focusable"));
        s.evidence = "state_machine G01/flow.boot step 1; WB_LanguageSelect widgets + SYS_05BTN_SET_051 (Confirm)";
        s.incompleteness = "Language option list is not in the extracted layout (only DecideButton is present); selected language is carried by the host flow.";
        s.tags = {"front_end", "modal"};
        screens.push_back(s);
    }

    // ---- title ------------------------------------------------------------
    {
        ScreenDef s;
        s.id = "title";
        s.title = "Title screen";
        s.summary = "WB_Title hub: New Game, Continue, Challenge (collapsed until unlocked), Settings, Exit, social links, Credits, Delete Save Data.";
        s.x07_groups = {"title"};
        s.layouts = {Layout("WB_Title", "title", true)};
        s.layer = "root";
        s.interactive = true;
        s.has_focus = true;
        s.back_action = "";
        const char* T = "WB_Title";
        s.controls.push_back(CtrlBuilder("new_game", T, "Root/VerticalBox_0/Button_NewGame")
                                 .key("SYS_05BTN_TTL_000").del("Button_NewGame", "OnPressed").def()
                                 .note("K[84]-K[88]/K[297]-K[299]: DoesSaveDataExist ? confirm(NewGame) : OpenDifficultySelect"));
        s.controls.push_back(CtrlBuilder("continue", T, "Root/VerticalBox_0/Button_Continue")
                                 .key("SYS_05BTN_TTL_010").del("Button_Continue", "OnPressed").guard("has_save")
                                 .note("SetIsEnabled(Button_Continue, DoesSaveDataExist) K[277]; Continue flow G03"));
        s.controls.push_back(CtrlBuilder("challenge", T, "Root/VerticalBox_0/Overlay_Challenge/Button_Challenge")
                                 .key("SYS_05BTN_TTL_005").del("Button_Challenge", "OnPressed")
                                 .vis("challenge_unlocked").guard("challenge_unlocked")
                                 .note("buttonswitch Collapsed in extracted layout; RefreshChallengeButton/IsChallengeUnlocked toggles visibility"));
        s.controls.push_back(CtrlBuilder("setting", T, "Root/VerticalBox_0/Button_Setting")
                                 .key("SYS_05BTN_TTL_020").del("Button_Setting", "OnPressed")
                                 .note("OpenSettingMenu + RunSettingMenuScript(CS_Title_Settings)"));
        s.controls.push_back(CtrlBuilder("exit", T, "Root/VerticalBox_0/Button_Exit")
                                 .key("SYS_05BTN_TTL_030").del("Button_Exit", "OnPressed")
                                 .note("CS_Title_Exit then confirm(Exit) -> QuitGame (G05)"));
        s.controls.push_back(CtrlBuilder("discord", T, "Root/VerticalBox_1/Button_Discord")
                                 .key("SYS_05BTN_TTL_040").del("Button_Discord", "OnPressed")
                                 .note("LaunchURL discord (target URL unresolved)"));
        s.controls.push_back(CtrlBuilder("twitter", T, "Root/VerticalBox_1/Button_Twitter")
                                 .key("SYS_05BTN_TTL_050").del("Button_Twitter", "OnPressed")
                                 .note("LaunchURL X/Twitter (target URL unresolved)"));
        s.controls.push_back(CtrlBuilder("issue", T, "Root/VerticalBox_1/Overlay_Issue/Button_Issue")
                                 .key_on("SYS_05BTN_TTL_060", "Root/VerticalBox_1/Overlay_Issue/Text_Issue")
                                 .del("Button_Issue", "OnPressed")
                                 .note("Report a Bug button; label lives on sibling Text_Issue"));
        s.controls.push_back(CtrlBuilder("credits", T, "Root/VerticalBox_1/Button_Credits")
                                 .key("SYS_05BTN_TTL_061").del("Button_Credits", "OnPressed")
                                 .note("OpenCreditsDialog -> WB_Credits"));
        s.controls.push_back(CtrlBuilder("stream_guide", T, "Root/Box_StreamGuide/Overlay_StreamGuide/Button_StreamGuide")
                                 .key_on("SYS_05BTN_TTL_063", "Root/Box_StreamGuide/Overlay_StreamGuide/Text_StreamGuide")
                                 .del("Button_StreamGuide", "OnPressed")
                                 .note("LaunchURL streaming guidelines (target URL unresolved); label on sibling Text_StreamGuide"));
        s.controls.push_back(CtrlBuilder("delete_save", T, "Root/Button_DeleteSaveGame")
                                 .key("SYS_05BTN_TTL_070").del("Button_DeleteSaveGame", "OnPressed")
                                 .note("confirm(DeleteSaveData) -> DeleteSaveConfirmMessage default"));
        s.evidence = "state_machine flow.title/G02/G03/G04/G05/G12; WB_Title x07 29 widgets / 11 focusables / 11 OnPressed bindings";
        s.tags = {"front_end", "root"};
        screens.push_back(s);
    }

    // ---- credits ----------------------------------------------------------
    {
        ScreenDef s;
        s.id = "credits";
        s.title = "Credits";
        s.summary = "WB_Credits scrollable credits panel opened from the title screen.";
        s.x07_groups = {"title"};
        s.layouts = {Layout("WB_Credits", "title", true)};
        s.layer = "modal";
        s.interactive = true;
        s.has_focus = true;
        s.back_action = "back";
        const char* C = "WB_Credits";
        s.controls.push_back(CtrlBuilder("back", C, "Root/PanelOverlay/Content/FooterOverlay/BackButton")
                                 .key("SYS_05BTN_SET_052").def().note("only x07-focusable widget in WB_Credits"));
        s.controls.push_back(CtrlBuilder("scroll_up", C, "Root/PanelOverlay/Content/Body/ScrollColumn/ScrollUpButton")
                                 .literal("\xE2\x96\xB2").nonfocus()
                                 .note("native Button (focusable=false explicit? inferred scroll control); ScrollUpText literal U+25B2"));
        s.controls.push_back(CtrlBuilder("scroll_down", C, "Root/PanelOverlay/Content/Body/ScrollColumn/ScrollDownButton")
                                 .literal("\xE2\x96\xBC").nonfocus()
                                 .note("native Button scroll control; ScrollDownText literal U+25BC"));
        s.evidence = "WB_Title K[314] OpenCreditsDialog; WB_Credits x07 17 widgets / 1 focusable / no dynamic bindings";
        s.incompleteness = "ScrollUpButton/ScrollDownButton have no dynamic delegates in x07; scroll state is modelled as a counter (policy).";
        s.tags = {"front_end", "modal"};
        screens.push_back(s);
    }

    // ---- difficulty_select ------------------------------------------------
    {
        ScreenDef s;
        s.id = "difficulty_select";
        s.title = "Difficulty select";
        s.summary = "WB_DifficultySelect modal with Card_Normal / Card_Hard and Yes/No footer buttons.";
        s.x07_groups = {"title"};
        s.layouts = {Layout("WB_DifficultySelect", "title", true)};
        s.layer = "modal";
        s.interactive = true;
        s.has_focus = true;
        s.back_action = "no";
        const char* D = "WB_DifficultySelect";
        s.controls.push_back(CtrlBuilder("card_normal", D, "Root/PanelOverlay/Content/Body/RightPanel/Card_Normal")
                                 .key("SYS_SELECT_DIFFICULTY_01_TITLE").def()
                                 .note("WB_DifficultyCard_C; title/description SYS_SELECT_DIFFICULTY_01_TITLE/_TEXT"));
        s.controls.push_back(CtrlBuilder("card_hard", D, "Root/PanelOverlay/Content/Body/RightPanel/Card_Hard")
                                 .key("SYS_SELECT_DIFFICULTY_02_TITLE")
                                 .note("WB_DifficultyCard_C; title/description SYS_SELECT_DIFFICULTY_02_TITLE/_TEXT"));
        s.controls.push_back(CtrlBuilder("yes", D, "Root/PanelOverlay/Content/FooterOverlay/YesButton")
                                 .key("SYS_05BTN_SET_051").guard("difficulty_selected")
                                 .note("OnDifficultySelected -> StartNewGameWithDifficulty -> OpenLevel LV_Sandbox_MainGame From=NewGame?"));
        s.controls.push_back(CtrlBuilder("no", D, "Root/PanelOverlay/Content/FooterOverlay/NoButton")
                                 .key("SYS_05BTN_SET_052").note("closes difficulty dialog (back to title)"));
        s.evidence = "state_machine G02/G12; WB_DifficultySelect x07 41 widgets / 4 focusables / no dynamic bindings";
        s.incompleteness = "Default selected card is not extracted; r13 preselects Card_Normal (policy). Yes/No semantics are inferred from labels and flow evidence.";
        s.tags = {"front_end", "modal"};
        screens.push_back(s);
    }

    // ---- settings ---------------------------------------------------------
    {
        ScreenDef s;
        s.id = "settings";
        s.title = "Settings";
        s.summary = "WB_Setting tabbed panel (Basic / Sound / Language) with 15 rows, Reset to Default, Confirm and Back.";
        s.x07_groups = {"settings"};
        s.layouts = {Layout("WB_Setting", "settings", true)};
        s.layer = "modal";
        s.interactive = true;
        s.has_focus = true;
        s.back_action = "back";
        const char* S = "WB_Setting";
        const char* P = "Root/PanelOverlay/Content/";
        s.controls.push_back(CtrlBuilder("tab_basic", S, (std::string(P) + "UINavSectionsPanel/TabBasic").c_str())
                                 .key("SYS_05BTN_SET_010").def());
        s.controls.push_back(CtrlBuilder("tab_sound", S, (std::string(P) + "UINavSectionsPanel/TabSound").c_str())
                                 .key("SYS_05BTN_SET_011"));
        s.controls.push_back(CtrlBuilder("tab_language", S, (std::string(P) + "UINavSectionsPanel/TabLanguage").c_str())
                                 .key("SYS_05BTN_SET_012"));
        s.controls.push_back(CtrlBuilder("reset_defaults", S, (std::string(P) + "HeaderOverlay/DefaultButton").c_str())
                                 .key("SYS_05BTN_SET_050")
                                 .note("DefaultButton label SYS_05BTN_SET_050 (Default); resets rows to 0 (policy)"));
        struct RowDef { const char* action; const char* path; const char* key; const char* page; };
        static const RowDef kRows[] = {
            {"row_quality", "UINavSwitcher/PageBasic/ColBasicLeft/Row_Quality", "SYS_05BTN_SET_030", "basic"},
            {"row_window_mode", "UINavSwitcher/PageBasic/ColBasicLeft/Row_WindowMode", "SYS_05BTN_SET_031", "basic"},
            {"row_resolution", "UINavSwitcher/PageBasic/ColBasicLeft/Row_Resolution", "SYS_05BTN_SET_032", "basic"},
            {"row_frame_rate", "UINavSwitcher/PageBasic/ColBasicLeft/Row_FrameRate", "SYS_05BTN_SET_033", "basic"},
            {"row_special_effect", "UINavSwitcher/PageBasic/ColBasicLeft/Row_SpecialScreenEffect", "SYS_05BTN_SET_ADD_000", "basic"},
            {"row_text_speed", "UINavSwitcher/PageBasic/ColBasicLeft/Row_TextSpeed", "SYS_05BTN_SET_034", "basic"},
            {"row_look_sensitivity", "UINavSwitcher/PageBasic/ColBasicRight/Row_LookSensitivity", "SYS_05BTN_SET_035", "basic"},
            {"row_look_invert", "UINavSwitcher/PageBasic/ColBasicRight/Row_LookInvert", "SYS_05BTN_SET_036", "basic"},
            {"row_search_fov", "UINavSwitcher/PageBasic/ColBasicRight/Row_SearchFieldOfView", "SYS_05BTN_SET_ADD_010", "basic"},
            {"row_search_move_speed", "UINavSwitcher/PageBasic/ColBasicRight/Row_SearchMoveSpeed", "SYS_05BTN_SET_ADD_020", "basic"},
            {"row_keyboard_layout", "UINavSwitcher/PageBasic/ColBasicRight/Row_KeyboardLayout", "SYS_05BTN_SET_070", "basic"},
            {"row_volume_master", "UINavSwitcher/PageSound/ColSoundLeft/Row_VolumeMaster", "SYS_05BTN_SET_040", "sound"},
            {"row_volume_bgm", "UINavSwitcher/PageSound/ColSoundLeft/Row_VolumeBGM", "SYS_05BTN_SET_041", "sound"},
            {"row_volume_se", "UINavSwitcher/PageSound/ColSoundRight/Row_VolumeSE", "SYS_05BTN_SET_042", "sound"},
            {"row_volume_voice", "UINavSwitcher/PageSound/ColSoundRight/Row_VolumeVoice", "SYS_05BTN_SET_043", "sound"},
        };
        for (const RowDef& r : kRows) {
            const std::string widget_path = std::string(P) + r.path;
            s.controls.push_back(CtrlBuilder(r.action, S, widget_path.c_str())
                                     .key(r.key).vis("page").page(r.page)
                                     .note("WB_Setting_OptionRow_C / WB_Setting_VolumeRow_C"));
        }
        s.controls.push_back(CtrlBuilder("decide", S, (std::string(P) + "FooterOverlay/DecideButton").c_str())
                                 .key("SYS_05BTN_SET_051")
                                 .note("opens WB_Setting_Confirm with message SYS_05BTN_SET_060 (Apply settings?)"));
        s.controls.push_back(CtrlBuilder("back", S, (std::string(P) + "FooterOverlay/BackButton").c_str())
                                 .key("SYS_05BTN_SET_052")
                                 .note("closes settings and returns to caller (title or game menu)"));
        s.evidence = "WB_Setting x07 44 widgets / 21 focusables / 21 nav widgets (rules_extracted=false); opened from Title (OpenSettingMenu, CS_Title_Settings) and GameMenu SettingButton";
        s.incompleteness = "Setting option domains/default values and the Language page button grid are not extracted (rows are toggled 0/1 as policy; Language page has no x07 focusables).";
        s.tags = {"front_end", "ingame", "modal"};
        screens.push_back(s);
    }

    // ---- settings_confirm -------------------------------------------------
    {
        ScreenDef s;
        s.id = "settings_confirm";
        s.title = "Confirm dialog (reused)";
        s.summary = "WB_Setting_Confirm Yes/No modal reused for settings apply, overwrite NewGame, Exit, DeleteSaveData and game menu Title/Quit confirmations.";
        s.x07_groups = {"settings", "game_menu"};
        s.layouts = {Layout("WB_Setting_Confirm", "settings", true)};
        s.layer = "modal";
        s.interactive = true;
        s.has_focus = true;
        s.back_action = "no";
        const char* C = "WB_Setting_Confirm";
        s.controls.push_back(CtrlBuilder("yes", C, "CanvasPanel_12/DialogBox/YesButton")
                                 .key("SYS_05BTN_SET_061").def().note("SYS_05BTN_SET_061 = YES"));
        s.controls.push_back(CtrlBuilder("no", C, "CanvasPanel_12/DialogBox/NoButton")
                                 .key("SYS_05BTN_SET_062").note("SYS_05BTN_SET_062 = NO"));
        s.evidence = "state_machine G02/G05/G12 (OpenConfirmDialog(WB_Setting_Confirm_C, request ...)); WB_Setting_Confirm x07 8 widgets / 2 focusables";
        s.incompleteness = "The dialog message is overridden per request at runtime; apply-settings Yes behavior (apply + close) is inferred (policy).";
        s.tags = {"shared", "modal"};
        screens.push_back(s);
    }

    // ---- main_hud ---------------------------------------------------------
    {
        ScreenDef s;
        s.id = "main_hud";
        s.title = "Main game HUD";
        s.summary = "WB_MainGame gameplay HUD root with GameMenuOpenButton and native/child HUD widgets.";
        s.x07_groups = {"main_hud"};
        s.layouts = {Layout("WB_MainGame", "main_hud", true)};
        s.layer = "root";
        s.interactive = true;
        s.has_focus = false;
        s.back_action = "";
        s.controls.push_back(CtrlBuilder("open_game_menu", "WB_MainGame", "CanvasPanel_0/GameMenuOpenButton")
                                 .nonfocus()
                                 .note("WB_GameMenu_OpenButton_C (BCS_GameMenuOpenButton native click); blocked when bBlocksGameMenu=true"));
        s.evidence = "WB_MainGame x07 8 widgets / 0 focusables / 0 texts; level LV_Sandbox_MainGame creates WB_MainGame; bBlocksGameMenu=true on DrawCard and Cheer";
        s.incompleteness = "Gameplay HUD inputs and child widgets are owned by gameplay packages; r13 models only the game-menu entry point and simulated gameplay events.";
        s.tags = {"ingame", "root"};
        screens.push_back(s);
    }

    // ---- game_menu --------------------------------------------------------
    {
        ScreenDef s;
        s.id = "game_menu";
        s.title = "In-game menu";
        s.summary = "WB_GameMenu pause overlay with TrickList, Settings, Title, Quit and Back buttons.";
        s.x07_groups = {"game_menu"};
        s.layouts = {Layout("WB_GameMenu", "game_menu", true)};
        s.layer = "overlay";
        s.interactive = true;
        s.has_focus = true;
        s.back_action = "back";
        const char* G = "WB_GameMenu";
        s.controls.push_back(CtrlBuilder("trick_list", G, "Root/PanelOverlay/Content/MenuButtons/TrickListButton")
                                 .key("SYS_05BTN_MNU_010").def()
                                 .note("SYS_05BTN_MNU_010 = Drunken Deception (trick list)"));
        s.controls.push_back(CtrlBuilder("setting", G, "Root/PanelOverlay/Content/MenuButtons/SettingButton")
                                 .key("SYS_05BTN_MNU_011").note("SYS_05BTN_MNU_011 = Settings"));
        s.controls.push_back(CtrlBuilder("title_button", G, "Root/PanelOverlay/Content/MenuButtons/TitleButton")
                                 .key("SYS_05BTN_MNU_012").note("confirm TitleMessage SYS_05BTN_MNU_040"));
        s.controls.push_back(CtrlBuilder("quit_button", G, "Root/PanelOverlay/Content/MenuButtons/QuitButton")
                                 .key("SYS_05BTN_MNU_013").note("confirm QuitMessage SYS_05BTN_MNU_041"));
        s.controls.push_back(CtrlBuilder("back", G, "Root/PanelOverlay/Content/BackButton")
                                 .key("SYS_05BTN_MNU_014").note("closes menu back to HUD"));
        s.evidence = "WB_GameMenu x07 83 widgets / 5 focusables / no dynamic delegate bindings; confirm strings ConfirmTitleMessage/ConfirmQuitMessage; state_machine Q6";
        s.incompleteness = "Exact Button->function bindings and PlayExitAnimation are not serialized; button mapping here is derived from labels/confirm strings. TitleButton target and QuitButton QuitGame call are inferred (Q6).";
        s.tags = {"ingame", "overlay"};
        screens.push_back(s);
    }

    // ---- game_menu_quit ---------------------------------------------------
    {
        ScreenDef s;
        s.id = "game_menu_quit";
        s.title = "Quit dialogue (incomplete layout)";
        s.summary = "WB_GameMenu_QuitDialogue extracted with only Root and WB_MainGame_DialogueText and no buttons or texts.";
        s.x07_groups = {"game_menu"};
        s.layouts = {Layout("WB_GameMenu_QuitDialogue", "game_menu", true)};
        s.layer = "overlay";
        s.interactive = false;
        s.has_focus = false;
        s.back_action = "";
        s.evidence = "x07 package WB_GameMenu_QuitDialogue: 2 widgets (Root, Root/WB_MainGame_DialogueText), 0 focusables, 0 texts, 0 dynamic bindings";
        s.incompleteness = "No interactive widgets extracted; the r13 Quit confirmation uses WB_Setting_Confirm with SYS_05BTN_MNU_041 and the quit-dialogue screen is registered as layout-incomplete (not on the default navigation path).";
        s.tags = {"ingame", "overlay", "incomplete"};
        screens.push_back(s);
    }

    // ---- trick_list -------------------------------------------------------
    {
        ScreenDef s;
        s.id = "trick_list";
        s.title = "Trick list";
        s.summary = "WB_TrickList panel opened from the in-game menu with a Back button and runtime-populated card rows.";
        s.x07_groups = {"game_menu"};
        s.layouts = {Layout("WB_TrickList", "game_menu", true)};
        s.layer = "overlay";
        s.interactive = true;
        s.has_focus = true;
        s.back_action = "back";
        s.controls.push_back(CtrlBuilder("back", "WB_TrickList", "Root/PanelOverlay/Content/BackButton")
                                 .key("SYS_05BTN_MNU_014").def().note("only x07-focusable widget in WB_TrickList"));
        s.evidence = "WB_TrickList x07 15 widgets / 1 focusable / headings + rank/unknown texts; opened from WB_GameMenu TrickListButton";
        s.incompleteness = "Card entries (TopRow/BottomRow) are populated at runtime from trick data; no card widgets are focusable in x07.";
        s.tags = {"ingame", "overlay"};
        screens.push_back(s);
    }

    // ---- game_over --------------------------------------------------------
    {
        ScreenDef s;
        s.id = "game_over";
        s.title = "Game over";
        s.summary = "WB_GameOver growth screen plus runtime-created WB_Choise with Title Screen (left) and New Game/Retry (right).";
        s.x07_groups = {"game_over", "choice"};
        s.layouts = {Layout("WB_GameOver", "game_over", true),
                     Layout("WB_Choise", "choice", false, "runtime-created choice overlay bound by left/right controls")};
        s.layer = "overlay";
        s.interactive = true;
        s.has_focus = true;
        s.back_action = "";
        s.controls.push_back(CtrlBuilder("skip", "WB_GameOver", "CanvasPanel_19/SkipButton")
                                 .del("SkipButton", "OnSkipRequested").literal("Skip").nonfocus()
                                 .note("WB_Common_SkipButton_C; dynamic OnSkipRequested binding; inferred to reveal the choice overlay early"));
        s.controls.push_back(CtrlBuilder("title_screen", "WB_Choise", "CanvasPanel_12/Root_Hand_Left/NavButtonLeft")
                                 .group("choice").runtime_key("SYS_05BTN_END_000")
                                 .del("NavButtonLeft", "OnPressed").vis("game_over_choice").def()
                                 .note("runtime WB_Choise left button OnPressedLeftFast -> On Title -> 0.6s -> OpenLevel Boot From=Menu? (G11)"));
        s.controls.push_back(CtrlBuilder("retry", "WB_Choise", "CanvasPanel_12/Root_Hand_Right/NavButtonRight")
                                 .group("choice").runtime_key("SYS_05BTN_TTL_000")
                                 .del("NavButtonRight", "OnPressed").vis("game_over_choice")
                                 .note("runtime WB_Choise right button label ResolveRetryButtonText(SYS_05BTN_TTL_000) -> On Retry -> ResetProgress/AsyncSaveData/GetRetryOpenLevelOptions -> OpenLevel LV_Sandbox_MainGame (G10)"));
        s.evidence = "state_machine G10/G11, T28; WB_GameOver x07 7 widgets / 0 focusables / SkipButton.OnSkipRequested; WB_Choise x07 NavButtonLeft/NavButtonRight + OnPressed bindings";
        s.incompleteness = "Retry/Title buttons are created at runtime in WB_Choise, not in WB_GameOver; gauge/skip timing and GetRetryOpenLevelOptions string are not extracted (0.6s delay confirmed).";
        s.tags = {"ingame", "overlay"};
        screens.push_back(s);
    }

    // ---- ending -----------------------------------------------------------
    {
        ScreenDef s;
        s.id = "ending";
        s.title = "Ending (WB_Ending)";
        s.summary = "WB_Ending overlay with localised-literal BAD END / PERDITION headings and no extracted buttons.";
        s.x07_groups = {"ending"};
        s.layouts = {Layout("WB_Ending", "ending", true)};
        s.layer = "overlay";
        s.interactive = false;
        s.has_focus = false;
        s.back_action = "";
        s.evidence = "WB_Ending x07 12 widgets / 0 focusables / 0 dynamic bindings; literals 'PERDITION', 'BAD END'; GA_MainGameState_Ending_02 data-only (Q2)";
        s.incompleteness = "Ending trigger/selection and advance condition are unresolved (Q2); r13 exposes event ending_finished with a policy return to title.";
        s.tags = {"ingame", "overlay", "ending"};
        screens.push_back(s);
    }

    // ---- ending_kari ------------------------------------------------------
    {
        ScreenDef s;
        s.id = "ending_kari";
        s.title = "Ending_01 / Kari";
        s.summary = "WB_Ending_Kari (Ending ID 1 Defeat) showing Ending ID / Message; later creates WB_GameOver and calls To GameOver.";
        s.x07_groups = {"ending"};
        s.layouts = {Layout("WB_Ending_Kari", "ending", true)};
        s.layer = "overlay";
        s.interactive = false;
        s.has_focus = false;
        s.back_action = "";
        s.evidence = "state_machine T28/flow.ending steps 2-4; GA_MainGameState_Ending_01 -> WB_Ending_Kari -> Create WB_GameOver + AchieveEnding + To GameOver; x07 6 widgets / 0 focusables";
        s.incompleteness = "Kari display delay/message formatting is runtime-only; r13 exposes event ending_kari_finished to open the confirmed WB_GameOver overlay.";
        s.tags = {"ingame", "overlay", "ending"};
        screens.push_back(s);
    }

    // ---- choice (in-game WB_Choise) ---------------------------------------
    {
        ScreenDef s;
        s.id = "choice";
        s.title = "In-game choice dialog";
        s.summary = "WB_Choise two-button modal with runtime-supplied left/right texts.";
        s.x07_groups = {"choice"};
        s.layouts = {Layout("WB_Choise", "choice", true)};
        s.layer = "modal";
        s.interactive = true;
        s.has_focus = true;
        s.back_action = "";
        const char* C = "WB_Choise";
        s.controls.push_back(CtrlBuilder("left", C, "CanvasPanel_12/Root_Hand_Left/NavButtonLeft")
                                 .runtime_var("choice_left_label", "default:Default__WB_Choise_C.Text_Left")
                                 .del("NavButtonLeft", "OnPressed").def()
                                 .note("OnPressedLeftFast; layout CDO Text_Left = '違う酒を頼む' (runtime-overridden)"));
        s.controls.push_back(CtrlBuilder("right", C, "CanvasPanel_12/Root_Hand_Right/NavButtonRight")
                                 .runtime_var("choice_right_label", "default:Default__WB_Choise_C.Text_Right")
                                 .del("NavButtonRight", "OnPressed")
                                 .note("OnPressedRightFast; layout CDO Text_Right = 'この酒を飲む' (runtime-overridden)"));
        s.evidence = "WB_Choise x07 56 widgets (10 focusables incl. 7 collapsed HelpNav + HandCheckButton) / NavButtonLeft+NavButtonRight OnPressed bindings; layout literal 'XXXXXXXX' placeholders";
        s.incompleteness = "Left/right texts are runtime-supplied (WB_GameOver, OpenChoiceDialog); layout literals are placeholders. Collapsed HelpNav_* widgets are not modelled as controls.";
        s.tags = {"shared", "modal"};
        screens.push_back(s);
    }

    // ---- choice_simple ----------------------------------------------------
    {
        ScreenDef s;
        s.id = "choice_simple";
        s.title = "Simple choice list";
        s.summary = "WB_ChoiseSimple list dialog whose items are runtime-created WB_ChoiseSimpleButton widgets.";
        s.x07_groups = {"choice"};
        s.layouts = {Layout("WB_ChoiseSimple", "choice", true),
                     Layout("WB_ChoiseSimpleButton", "choice", false, "runtime item template")};
        s.layer = "modal";
        s.interactive = true;
        s.has_focus = true;
        s.back_action = "";
        s.controls.push_back(CtrlBuilder("option", "WB_ChoiseSimpleButton", "SizeBox_0/NavButton")
                                 .group("choice").choice_option().def()
                                 .note("template for dynamic option_i controls; label from state choice_option_label else policy 'Challenge Continue'; x07 WB_ChoiseSimpleButton 3 widgets / 1 focusable (NavButton)"));
        s.controls.push_back(CtrlBuilder("new_game", "WB_ChoiseSimpleButton", "SizeBox_0/NavButton")
                                 .group("choice").runtime_key("SYS_05BTN_TTL_000")
                                 .note("ChallengeChoice second option uses SYS_05BTN_TTL_000 (New Game); selection routed to the title New Game flow (inferred)"));
        s.evidence = "state_machine flow.title step 3 / G03: OpenChoiceDialog(WB_ChoiseSimple_C, ChallengeChoice) with GetChallengeContinueLabel + SYS_05BTN_TTL_000; WB_ChoiseSimple 2 widgets, WB_ChoiseSimpleButton 1 focusable";
        s.incompleteness = "Option button delegate/binding and GetChallengeContinueLabel text are not extracted; selecting New Game from ChallengeChoice is routed to the title New Game flow (inferred).";
        s.tags = {"front_end", "modal"};
        screens.push_back(s);
    }

    // ---- tips -------------------------------------------------------------
    {
        ScreenDef s;
        s.id = "tips";
        s.title = "Notes / tips list";
        s.summary = "WB_TipsList paged notes overlay with Back, Previous and Next buttons.";
        s.x07_groups = {"tips"};
        s.layouts = {Layout("WB_TipsList", "tips", true)};
        s.layer = "modal";
        s.interactive = true;
        s.has_focus = true;
        s.back_action = "back";
        const char* T = "WB_TipsList";
        s.controls.push_back(CtrlBuilder("back", T, "Root/PanelOverlay/Content/BackButton")
                                 .key("SYS_05BTN_MNU_014").def());
        s.controls.push_back(CtrlBuilder("prev_page", T, "Root/PanelOverlay/Content/PreviousPageButton")
                                 .literal("\xEF\xBC\x9C")
                                 .note("ComponentText literal U+FF1C fullwidth less-than"));
        s.controls.push_back(CtrlBuilder("next_page", T, "Root/PanelOverlay/Content/NextPageButton")
                                 .literal("\xEF\xBC\x9E")
                                 .note("ComponentText literal U+FF1E fullwidth greater-than"));
        s.evidence = "WB_TipsList x07 14 widgets / 3 focusables / heading SYS_BAR_TIPS (Notes) / PageText literal '1 / 2'; WB_TipsList_Entry template (1 focusable NavButton)";
        s.incompleteness = "No extracted caller opens WB_TipsList; entry is simulated in-game. Page count 2 inferred from PageText literal '1 / 2'; WB_TipsList_Entry is not a separate control.";
        s.tags = {"ingame", "modal"};
        screens.push_back(s);
    }

    // ---- comic ------------------------------------------------------------
    {
        ScreenDef s;
        s.id = "comic";
        s.title = "Comic event";
        s.summary = "WB_ComicEvent story panel with non-focusable SkipButton and collapsed SkipConfirmDim.";
        s.x07_groups = {"comic"};
        s.layouts = {Layout("WB_ComicEvent", "comic", true)};
        s.layer = "overlay";
        s.interactive = true;
        s.has_focus = false;
        s.back_action = "skip";
        s.controls.push_back(CtrlBuilder("skip", "WB_ComicEvent", "CanvasPanel_0/SkipButton")
                                 .literal("Skip").nonfocus()
                                 .note("WB_Common_SkipButton_C native button (x07 focusable=false); SkipConfirmDim + SYS_CONTINUE_EVE_SKIP_NORMAL confirm message"));
        s.evidence = "WB_ComicEvent x07 20 widgets / 0 focusables / 0 dynamic bindings; SkipConfirmMessage SYS_CONTINUE_EVE_SKIP_NORMAL (Skip the event scenes?)";
        s.incompleteness = "Advance/completion trigger and skip-confirm controls are native (BCS_ComicEventWidget) and not extracted; r13 models skip -> confirm shown -> skip -> dismissed (inferred).";
        s.tags = {"ingame", "overlay"};
        screens.push_back(s);
    }

    return screens;
}

}  // namespace

// ---------------------------------------------------------------------------
// Enum names
// ---------------------------------------------------------------------------

const char* to_string(BindingKind kind)
{
    switch (kind) {
        case BindingKind::ScreenGroup: return "screen_group";
        case BindingKind::ScreenPackage: return "screen_package";
        case BindingKind::Package: return "package";
        case BindingKind::Widget: return "widget";
        case BindingKind::Focusable: return "focusable";
        case BindingKind::TextKey: return "text_key";
        case BindingKind::Delegate: return "delegate";
    }
    return "unknown";
}

const char* to_string(BindingStatus status)
{
    switch (status) {
        case BindingStatus::Resolved: return "resolved";
        case BindingStatus::ResolvedRuntimeText: return "resolved_runtime_text";
        case BindingStatus::MissingPackage: return "missing_package";
        case BindingStatus::MissingScreenGroup: return "missing_screen_group";
        case BindingStatus::NotInScreenGroup: return "not_in_screen_group";
        case BindingStatus::MissingWidget: return "missing_widget";
        case BindingStatus::AmbiguousWidget: return "ambiguous_widget";
        case BindingStatus::NotFocusable: return "not_focusable";
        case BindingStatus::MissingDelegate: return "missing_delegate";
        case BindingStatus::MissingTextKey: return "missing_text_key";
        case BindingStatus::TextMismatch: return "text_mismatch";
    }
    return "unknown";
}

bool binding_status_ok(BindingStatus status)
{
    return status == BindingStatus::Resolved || status == BindingStatus::ResolvedRuntimeText;
}

// ---------------------------------------------------------------------------
// Screen registry accessors
// ---------------------------------------------------------------------------

const std::vector<ScreenDef>& screen_defs()
{
    static const std::vector<ScreenDef> kScreens = build_screen_defs();
    return kScreens;
}

const ScreenDef* find_screen_def(const std::string& id)
{
    for (const ScreenDef& s : screen_defs()) {
        if (s.id == id) {
            return &s;
        }
    }
    return nullptr;
}

// ---------------------------------------------------------------------------
// Binding spec generation
// ---------------------------------------------------------------------------

std::vector<BindingSpec> screen_binding_specs()
{
    std::vector<BindingSpec> specs;
    for (const ScreenDef& s : screen_defs()) {
        for (const LayoutRef& ref : s.layouts) {
            BindingSpec b;
            b.id = "screen." + s.id + ".layout." + ref.package;
            b.screen = s.id;
            b.kind = BindingKind::ScreenPackage;
            b.package = ref.package;
            b.x07_group = ref.x07_group;
            b.note = ref.note;
            specs.push_back(std::move(b));
        }
        for (const ControlDef& c : s.controls) {
            const std::string base = "screen." + s.id + "." + c.action;
            BindingSpec w;
            w.id = base + ".widget";
            w.screen = s.id;
            w.kind = c.focusable ? BindingKind::Focusable : BindingKind::Widget;
            w.package = c.package;
            w.widget = c.widget;
            w.x07_group = c.x07_group;
            w.note = c.note;
            specs.push_back(std::move(w));

            if (!c.delegate.empty()) {
                BindingSpec d;
                d.id = base + ".delegate";
                d.screen = s.id;
                d.kind = BindingKind::Delegate;
                d.package = c.package;
                d.widget = c.widget;
                d.component = c.component.empty() ? last_path_component(c.widget) : c.component;
                d.delegate = c.delegate;
                d.note = c.note;
                specs.push_back(std::move(d));
            }
            if (c.label_mode == "key" || c.label_mode == "runtime_key") {
                BindingSpec t;
                t.id = base + ".label";
                t.screen = s.id;
                t.kind = BindingKind::TextKey;
                t.package = c.label_package.empty() ? c.package : c.label_package;
                t.key = c.label_key;
                t.label_widget = c.label_widget;
                if (c.label_mode == "runtime_key") {
                    t.runtime_text = true;
                    t.table = c.label_table.empty() ? "UI" : c.label_table;
                }
                t.note = c.note;
                specs.push_back(std::move(t));
            }
        }
    }
    for (const ExtraText& e : extra_text_bindings()) {
        BindingSpec t;
        t.id = "screen." + e.screen + ".text." + e.suffix;
        t.screen = e.screen;
        t.kind = BindingKind::TextKey;
        t.package = e.package;
        t.key = e.key;
        t.table = e.table;
        t.text_location = e.text_location;
        t.label_widget = e.label_widget;
        t.runtime_text = e.runtime_text;
        t.note = e.note;
        specs.push_back(std::move(t));
    }
    return specs;
}

// ---------------------------------------------------------------------------
// Binding resolution
// ---------------------------------------------------------------------------

namespace {

ResolvedBinding resolve_one(const X07Bundle& bundle, const LocalizationStore* loc,
                            const std::string& language, const BindingSpec& spec)
{
    ResolvedBinding out;
    out.spec = spec;
    out.status = BindingStatus::Resolved;

    auto fail = [&](BindingStatus st, const std::string& detail) {
        out.status = st;
        out.detail = detail;
        return out;
    };

    auto check_group_membership = [&](const std::string& package) -> bool {
        if (spec.x07_group.empty()) {
            return true;
        }
        const X07Screen* group = bundle.find_screen(spec.x07_group);
        if (!group) {
            out.status = BindingStatus::MissingScreenGroup;
            out.detail = "x07 screen group '" + spec.x07_group + "' does not exist";
            return false;
        }
        if (!group->contains_package(package)) {
            out.status = BindingStatus::NotInScreenGroup;
            out.detail = "package '" + package + "' is not listed in x07 group '" + spec.x07_group + "'";
            return false;
        }
        return true;
    };

    switch (spec.kind) {
        case BindingKind::ScreenGroup: {
            const X07Screen* group = bundle.find_screen(spec.x07_group);
            if (!group) {
                return fail(BindingStatus::MissingScreenGroup,
                            "x07 screen group '" + spec.x07_group + "' does not exist");
            }
            if (group->empty && !group->packages.empty()) {
                return fail(BindingStatus::NotInScreenGroup,
                            "x07 group '" + spec.x07_group + "' is marked empty but lists packages");
            }
            out.resolved_package = spec.x07_group;
            out.detail = group->empty ? "empty x07 group (expected)" : "x07 screen group with packages";
            return out;
        }
        case BindingKind::Package: {
            const X07Package* pkg = bundle.find_package(spec.package);
            if (!pkg) {
                return fail(BindingStatus::MissingPackage,
                            "package '" + spec.package + "' missing from x07 bundle");
            }
            out.resolved_package = pkg->asset_name;
            return out;
        }
        case BindingKind::ScreenPackage: {
            if (!bundle.find_screen(spec.x07_group)) {
                return fail(BindingStatus::MissingScreenGroup,
                            "x07 screen group '" + spec.x07_group + "' does not exist");
            }
            const X07Package* pkg = bundle.find_package(spec.package);
            if (!pkg) {
                return fail(BindingStatus::MissingPackage,
                            "package '" + spec.package + "' missing from x07 bundle");
            }
            if (!check_group_membership(spec.package)) {
                return out;
            }
            out.resolved_package = pkg->asset_name;
            return out;
        }
        case BindingKind::Widget:
        case BindingKind::Focusable:
        case BindingKind::Delegate: {
            const X07Package* pkg = bundle.find_package(spec.package);
            if (!pkg) {
                return fail(BindingStatus::MissingPackage,
                            "package '" + spec.package + "' missing from x07 bundle");
            }
            out.resolved_package = pkg->asset_name;
            if (!check_group_membership(spec.package)) {
                return out;
            }
            const X07Widget* widget = nullptr;
            if (!spec.widget.empty()) {
                if (spec.widget.find('/') != std::string::npos) {
                    widget = pkg->find_widget_by_path(spec.widget);
                    if (!widget) {
                        return fail(BindingStatus::MissingWidget,
                                    "widget path '" + spec.widget + "' not found in " + pkg->asset_name);
                    }
                } else {
                    int matches = 0;
                    for (const X07Widget& w : pkg->widgets) {
                        if (w.name == spec.widget) {
                            widget = &w;
                            ++matches;
                        }
                    }
                    if (matches == 0) {
                        return fail(BindingStatus::MissingWidget,
                                    "widget name '" + spec.widget + "' not found in " + pkg->asset_name);
                    }
                    if (matches > 1) {
                        return fail(BindingStatus::AmbiguousWidget,
                                    "widget name '" + spec.widget + "' matches " + std::to_string(matches) +
                                        " widgets in " + pkg->asset_name);
                    }
                }
                out.resolved_widget_path = widget->path;
                out.resolved_widget_name = widget->name;
                out.resolved_widget_class = widget->class_name;
                out.resolved_focus_source = widget->focus_source;
                out.resolved_visibility = widget->visibility;
            }
            if (spec.kind == BindingKind::Widget) {
                return out;
            }
            if (spec.kind == BindingKind::Focusable) {
                if (!widget) {
                    return fail(BindingStatus::MissingWidget, "focusable binding requires a widget");
                }
                if (!widget->focusable) {
                    return fail(BindingStatus::NotFocusable,
                                "widget '" + widget->path + "' has focusable=false (source " +
                                    widget->focus_source + ", class " + widget->class_name + ")");
                }
                return out;
            }
            // Delegate
            const std::string component = !spec.component.empty()
                                              ? spec.component
                                              : (widget ? widget->name : last_path_component(spec.widget));
            const X07DynamicBinding* dyn = pkg->find_dynamic(component, spec.delegate);
            if (!dyn || dyn->function.empty()) {
                return fail(BindingStatus::MissingDelegate,
                            "dynamic delegate " + component + "." + spec.delegate + " not found in " +
                                pkg->asset_name + " (" + std::to_string(pkg->dynamic_bindings.size()) +
                                " bindings in package)");
            }
            out.resolved_delegate_function = dyn->function;
            return out;
        }
        case BindingKind::TextKey: {
            const std::string table = spec.table;
            const X07TextRef* ref = nullptr;
            if (!table.empty()) {
                ref = bundle.find_text_by_key(table, spec.key);
            } else {
                std::string found_table;
                ref = bundle.find_text_key_any(spec.key, &found_table);
            }
            if (!ref) {
                if (spec.runtime_text) {
                    if (loc && loc->has_key(table.empty() ? "UI" : table, spec.key)) {
                        const std::string t = table.empty() ? "UI" : table;
                        out.status = BindingStatus::ResolvedRuntimeText;
                        out.resolved_table = t;
                        out.resolved_key = spec.key;
                        out.resolved_text = loc->resolve(t, spec.key, language);
                        out.detail = "Blueprint runtime string-table reference (not referenced by any x07 layout) resolved in DA_LocalizeTextData_" + t;
                        return out;
                    }
                    return fail(BindingStatus::MissingTextKey,
                                "runtime key '" + spec.key + "' missing from localization table '" +
                                    (table.empty() ? "UI" : table) + "'");
                }
                return fail(BindingStatus::MissingTextKey,
                            "localization key '" + spec.key + "' not present in x07 localization.text_keys");
            }
            out.resolved_table = ref->table.empty() ? table : ref->table;
            out.resolved_key = ref->key;
            out.resolved_text = loc ? loc->resolve(out.resolved_table, spec.key, language) : std::string();
            if (out.resolved_text.empty()) {
                out.resolved_text = ref->text;
            }
            if (!spec.text_location.empty()) {
                const X07Package* pkg = bundle.find_package(spec.package);
                if (!pkg) {
                    return fail(BindingStatus::MissingPackage,
                                "package '" + spec.package + "' missing from x07 bundle");
                }
                const X07TextRef* t = pkg->find_text(spec.text_location);
                if (!t) {
                    return fail(BindingStatus::TextMismatch,
                                "text location '" + spec.text_location + "' not found in " + pkg->asset_name);
                }
                if (t->kind != "string_table" || t->key != spec.key ||
                    (!spec.table.empty() && t->table != spec.table)) {
                    return fail(BindingStatus::TextMismatch,
                                "text at '" + spec.text_location + "' is kind=" + t->kind + " key=" + t->key +
                                    " table=" + t->table + ", expected key=" + spec.key);
                }
                out.resolved_widget_path = t->widget_path;
            }
            if (!spec.label_widget.empty()) {
                const X07Package* pkg = bundle.find_package(spec.package);
                if (!pkg) {
                    return fail(BindingStatus::MissingPackage,
                                "package '" + spec.package + "' missing from x07 bundle");
                }
                bool matched = false;
                for (const X07TextRef* t : pkg->texts_for_widget(spec.label_widget)) {
                    if (t->kind == "string_table" && t->key == spec.key &&
                        (spec.table.empty() || t->table == spec.table)) {
                        matched = true;
                        break;
                    }
                }
                if (!matched) {
                    return fail(BindingStatus::TextMismatch,
                                "widget '" + spec.label_widget + "' in " + pkg->asset_name +
                                    " has no component text key " + spec.key);
                }
                if (out.resolved_widget_path.empty()) {
                    out.resolved_widget_path = spec.label_widget;
                }
            }
            return out;
        }
    }
    return fail(BindingStatus::MissingPackage, "unknown binding kind");
}

}  // namespace

BindingReport resolve_bindings(const X07Bundle& bundle, const LocalizationStore* localization,
                               const std::string& language, const std::vector<BindingSpec>* specs)
{
    BindingReport report;
    std::vector<BindingSpec> generated;
    if (specs == nullptr) {
        // Automatic coverage of every x07 screen group and its packages.
        for (const X07Screen& group : bundle.screens()) {
            BindingSpec g;
            g.id = "group." + group.id;
            g.kind = BindingKind::ScreenGroup;
            g.x07_group = group.id;
            g.note = group.empty ? "x07 screen group expected empty (misc)" : "x07 screen group";
            generated.push_back(std::move(g));
            for (const std::string& pkg : group.packages) {
                BindingSpec p;
                p.id = "group." + group.id + "." + pkg;
                p.kind = BindingKind::ScreenPackage;
                p.package = pkg;
                p.x07_group = group.id;
                generated.push_back(std::move(p));
            }
        }
        const std::vector<BindingSpec> screen_specs = screen_binding_specs();
        generated.insert(generated.end(), screen_specs.begin(), screen_specs.end());
    }
    const std::vector<BindingSpec>& list = specs ? *specs : generated;
    report.bindings.reserve(list.size());
    for (const BindingSpec& spec : list) {
        report.bindings.push_back(resolve_one(bundle, localization, language, spec));
    }
    report.total = static_cast<int>(report.bindings.size());
    for (const ResolvedBinding& b : report.bindings) {
        if (b.status == BindingStatus::Resolved) {
            ++report.resolved;
        } else if (b.status == BindingStatus::ResolvedRuntimeText) {
            ++report.resolved;
            ++report.runtime_resolved;
        } else {
            ++report.unresolved;
        }
    }
    return report;
}

std::vector<const ResolvedBinding*> BindingReport::failures() const
{
    std::vector<const ResolvedBinding*> out;
    for (const ResolvedBinding& b : bindings) {
        if (!b.ok()) {
            out.push_back(&b);
        }
    }
    return out;
}

int BindingReport::count_kind(BindingKind kind, bool only_resolved) const
{
    int n = 0;
    for (const ResolvedBinding& b : bindings) {
        if (b.spec.kind != kind) {
            continue;
        }
        if (only_resolved && !b.ok()) {
            continue;
        }
        ++n;
    }
    return n;
}

std::string BindingReport::summary_line() const
{
    std::ostringstream os;
    os << "bindings: " << total << " total, " << resolved << " resolved";
    if (runtime_resolved > 0) {
        os << " (" << runtime_resolved << " runtime-only string-table)";
    }
    os << ", " << unresolved << " unresolved";
    return os.str();
}

std::string BindingReport::to_json() const
{
    std::ostringstream os;
    os << "{\n";
    os << "  \"schema\": \"dgps4.ui_bindings_report/1\",\n";
    os << "  \"summary\": {\n";
    os << "    \"total\": " << total << ",\n";
    os << "    \"resolved\": " << resolved << ",\n";
    os << "    \"runtime_only_resolved\": " << runtime_resolved << ",\n";
    os << "    \"unresolved\": " << unresolved << ",\n";
    static const BindingKind kKinds[] = {
        BindingKind::ScreenGroup, BindingKind::ScreenPackage, BindingKind::Package,
        BindingKind::Widget, BindingKind::Focusable, BindingKind::TextKey, BindingKind::Delegate};
    os << "    \"by_kind\": {";
    bool first_kind = true;
    for (BindingKind k : kKinds) {
        const int t = count_kind(k, false);
        if (t == 0) {
            continue;
        }
        if (!first_kind) {
            os << ",";
        }
        first_kind = false;
        os << "\n      " << json_quote(to_string(k)) << ": {\"total\": " << t
           << ", \"resolved\": " << count_kind(k, true) << "}";
    }
    os << "\n    }\n";
    os << "  },\n";
    os << "  \"bindings\": [";
    for (std::size_t i = 0; i < bindings.size(); ++i) {
        const ResolvedBinding& b = bindings[i];
        os << (i == 0 ? "\n" : ",\n");
        std::string obj = "  {";
        bool first = true;
        append_field(obj, first, "id", b.spec.id);
        append_field(obj, first, "screen", b.spec.screen);
        append_field(obj, first, "kind", to_string(b.spec.kind));
        append_field(obj, first, "status", to_string(b.status));
        append_raw_field(obj, first, "ok", b.ok() ? "true" : "false");
        append_field(obj, first, "package", b.spec.package);
        append_field(obj, first, "widget", b.spec.widget);
        append_field(obj, first, "component", b.spec.component);
        append_field(obj, first, "delegate", b.spec.delegate);
        append_field(obj, first, "table", b.spec.table);
        append_field(obj, first, "key", b.spec.key);
        append_field(obj, first, "text_location", b.spec.text_location);
        append_field(obj, first, "label_widget", b.spec.label_widget);
        append_field(obj, first, "x07_group", b.spec.x07_group);
        if (b.spec.runtime_text) {
            append_raw_field(obj, first, "runtime_text", "true");
        }
        append_field(obj, first, "resolved_package", b.resolved_package);
        append_field(obj, first, "resolved_widget", b.resolved_widget_path);
        append_field(obj, first, "resolved_widget_class", b.resolved_widget_class);
        append_field(obj, first, "resolved_focus_source", b.resolved_focus_source);
        append_field(obj, first, "resolved_visibility", b.resolved_visibility);
        append_field(obj, first, "resolved_delegate_function", b.resolved_delegate_function);
        append_field(obj, first, "resolved_table", b.resolved_table);
        append_field(obj, first, "resolved_key", b.resolved_key);
        append_field(obj, first, "resolved_text", b.resolved_text);
        append_field(obj, first, "detail", b.detail);
        append_field(obj, first, "note", b.spec.note);
        obj += "\n  }";
        os << obj;
    }
    os << (bindings.empty() ? "]\n" : "\n  ]\n");
    os << "}\n";
    return os.str();
}

// ---------------------------------------------------------------------------
// Unknown items register
// ---------------------------------------------------------------------------

const std::vector<UnknownItem>& known_unknown_items()
{
    static const std::vector<UnknownItem> kItems = {
        {"nav.rules_not_serialized", "navigation",
         "WidgetNavigation entries exist on 14 widgets (WB_Title 8, WB_Setting 4, WB_MainGame_BeforeStart_V2 2) but rules_extracted=false; explicit Up/Down/Left/Right focus rules are unavailable.",
         "x07 summary: navigation_widgets=14, rules_extracted=false on all 14",
         "Extract FNavigationReply/WidgetNavigation rule tables from those 14 widget exports and feed them into ScreenManager::focus_next prev/up/down."},
        {"nav.focus_order_policy", "policy",
         "r13 uses deterministic declaration order of the screen registry controls (filtered to visible+enabled+focusable) with documented per-screen default focus (default_focus control, else first eligible). This is clean-room policy, not an extracted UI_NAV rule.",
         "x07: focusable_widgets=153, inferred_focusable_widgets=153; navigation_widgets=14 rules_extracted=false",
         "Replace tree-order traversal with extracted navigation rules when nav.rules_not_serialized is resolved."},
        {"layout.game_menu_quit_dialogue_incomplete", "layout",
         "WB_GameMenu_QuitDialogue contains only Root and Root/WB_MainGame_DialogueText (0 focusables, 0 texts, 0 dynamic bindings); its buttons/text are not present in the extracted layout.",
         "x07 package WB_GameMenu_QuitDialogue: widgets=2, texts=0",
         "Inspect native BCS_GameMenuWidget/QuitDialogue construction or Blueprint defaults to recover the runtime dialog widgets."},
        {"flow.game_over_choice_runtime_created", "flow",
         "WB_GameOver has 7 widgets and no Retry/Title buttons; WB_GameOver creates WB_Choise_C at runtime, sets Text_Left=SYS_05BTN_END_000 ('Title Screen') and Text_Right=ResolveRetryButtonText(SYS_05BTN_TTL_000) ('New Game'). r13 binds those controls against the WB_Choise package.",
         "state_machine G10/G11; WB_GameOver K[96]-K[102]; WB_GameOver x07 7 widgets / 0 focusables",
         "Spawn the WB_Choise overlay control in the PS4 runtime when entering game_over; r13 models it as runtime-bound controls."},
        {"flow.game_menu_bindings_unresolved", "flow",
         "WB_GameMenu has 5 focusable buttons but no dynamic delegates; exact Button->function mapping, PlayExitAnimation and Title/Quit OpenLevel targets are not extracted (state_machine Q6). r13 maps buttons using localized labels and ConfirmTitleMessage/ConfirmQuitMessage (SYS_05BTN_MNU_040/041).",
         "WB_GameMenu x07 83 widgets, 5 focusables, dynamic_bindings=0; state_machine Q6",
         "Probe BCS_GameMenuWidget native hooks and WB_GameMenu function exports to confirm TrickList/Settings/Title/Quit/Back wiring and PlayExitAnimation."},
        {"flow.confirm_dialog_reuse", "flow",
         "WB_Setting_Confirm (MessageText SYS_05BTN_SET_060 'Apply settings?') is reused via OpenConfirmDialog(WB_Setting_Confirm_C, request) for NewGame/Exit/DeleteSaveData; per-request message overrides are inferred from WB_Title default texts (TTL_071/080/090) and WB_GameMenu defaults (MNU_040/041).",
         "state_machine G02/G05/G12; WB_Title texts Default__WB_Title_C.*ConfirmMessage; WB_GameMenu ConfirmTitleMessage/ConfirmQuitMessage",
         "Trace OpenConfirmDialog native implementation to confirm which widget/text properties are overridden per request id."},
        {"flow.settings_option_domains", "flow",
         "WB_Setting row option domains, defaults and Language page buttons are not extracted; r13 toggles setting.<row> between 0 and 1 (policy) and DefaultButton resets all rows to 0. Language page has no x07 focusable widgets.",
         "WB_Setting x07 44 widgets; rows are WB_Setting_OptionRow_C / WB_Setting_VolumeRow_C with no dynamic bindings",
         "Extract WB_Setting_OptionRow/WB_Setting_VolumeRow option lists and BCS_UserSettingsSubsystem default values."},
        {"flow.settings_confirm_apply_semantics", "flow",
         "Applying settings (confirm Yes) is modelled as settings_applied=1 and closing both the dialog and settings panel back to the caller; this exact close behavior is inferred.",
         "WB_Setting footer DecideButton -> WB_Setting_Confirm SYS_05BTN_SET_060; no extracted handler",
         "Confirm BCS_UserSettingsSubsystem/OpenSettingMenu apply/close behavior on device or via native package probe."},
        {"flow.challenge_options_unresolved", "flow",
         "GetChallengeStartMapOptions option string and GetChallengeContinueLabel text are not extracted; r13 records challenge start with empty options plus a policy label 'Challenge Continue' and routes ChallengeChoice 'New Game' to the title New Game flow (inferred).",
         "state_machine G03/G04; WB_Title K[138], K[168]-K[170]",
         "Probe BCS_PlayerProgressSubsystem GetChallengeStartMapOptions/GetChallengeContinueLabel and StartChallengeContinue call sites."},
        {"flow.social_urls_unresolved", "flow",
         "LaunchURL targets for Discord/X(Twitter)/Report a Bug/Streaming guidelines are not stored in committed data; r13 traces external_url.unresolved without navigating.",
         "state_machine flow.title step 5 K[251]/K[253]/K[255]; SYS_05BTN_TTL_040/050/060/063",
         "Extract URL literals from WB_Title button handlers into a config/manifest table for the PS4 overlay."},
        {"flow.ending_trigger_unresolved", "flow",
         "What activates Ending_01/Ending_02 and the WB_Ending/WB_Ending_Kari advance conditions are unresolved (Q2); neither layout has focusables or buttons. r13 exposes events ending_finished (policy -> title) and ending_kari_finished (confirmed -> WB_GameOver per T28).",
         "state_machine T28/T29, Q2; WB_Ending x07 12 widgets / 0 focusables; WB_Ending_Kari 6 widgets / 0 focusables",
         "Probe GA_MainGameState_Ending selection and WB_Ending/WB_Ending_Kari timers/scripts."},
        {"flow.tips_entry_unresolved", "flow",
         "WB_TipsList has Back/Prev/Next buttons but no extracted caller opens it; page count 2 is inferred from the PageText literal '1 / 2'. r13 exposes a simulated in-game entry.",
         "WB_TipsList x07 14 widgets / 3 focusables; no UI flow reference found in state_machine",
         "Locate the OpenTipsList/WB_TipsList creation site and the real page count source."},
        {"flow.comic_skip_semantics", "flow",
         "WB_ComicEvent SkipButton is non-focusable (native BCS_ComicEventWidget), SkipConfirmDim is Collapsed and no skip-confirm buttons are extracted; r13 models skip -> confirm shown -> skip -> dismissed (inferred) with SYS_CONTINUE_EVE_SKIP_NORMAL.",
         "WB_ComicEvent x07 20 widgets / 0 focusables / SkipConfirmDim Collapsed; SkipConfirmMessage SYS_CONTINUE_EVE_SKIP_NORMAL",
         "Probe BCS_ComicEventWidget skip state machine and SkipConfirmDim widget controllers."},
        {"layout.native_rooted_overkill_bonus", "layout",
         "WB_OverkillBonus is native_rooted=true and has zero extracted widgets/texts; it is listed in the main_hud screen group but cannot be instantiated from layout data.",
         "x07 summary native_rooted_packages=['WB_OverkillBonus']; package widgets=0",
         "Decompile native UBCS_OverkillBonus or mark it as out-of-scope for clean-room layout reconstruction."},
        {"layout.runtime_text_overrides", "layout",
         "WB_Choise/WB_ChoiseSimpleButton carry placeholder literals ('XXXXXXXX', 'aaaaaaaaaa') and CDO Text_Left/Text_Right; real labels are set at runtime (WB_GameOver, OpenChoiceDialog, ResolveRetryButtonText). r13 supports state-variable overrides with layout literal fallback.",
         "WB_Choise texts[]; WB_ChoiseSimpleButton NavText literal; state_machine G03/G10",
         "Route every dynamic choice/retry label through the localization store when gameplay code populates choice dialogs."},
        {"text.runtime_only_keys", "text",
         "SYS_05BTN_END_000 ('Title Screen') exists in DA_LocalizeTextData_UI but is referenced only by Blueprint runtime (WB_GameOver), not by any x07 layout text, so it is absent from x07 localization.text_keys. r13 resolves runtime-only keys against the localization store and flags them runtime_only_resolved.",
         "x07 localization.text_keys lacks SYS_05BTN_END_000; DA_LocalizeTextData_UI contains en='Title Screen'",
         "Keep runtime-only keys in the PS4 localization table build so runtime overlays can resolve them."},
        {"flow.difficulty_default_selection", "flow",
         "WB_DifficultySelect has no dynamic bindings and the default selected card is not extracted; r13 preselects Card_Normal (Card_Hard selectable) and starts the game with the selected card on YesButton. NoButton closes the dialog back to title.",
         "WB_DifficultySelect x07 41 widgets / 4 focusables / dynamic_bindings=0; OnDifficultySelected evidence in state_machine G02",
         "Probe WB_DifficultySelect OnDifficultySelected/construct defaults and OpenDifficultySelect caller in WB_Title."},
        {"flow.modal_back_policy", "flow",
         "Back/cancel behavior on modal dialogs is partly policy: confirm dialog Back triggers No, Back closes settings/tips/trick list/game menu, and no generic Back exists on title/difficulty/choice/first-run language select.",
         "Extracted UI_NAV rules unavailable; state_machine has no back-key handlers",
         "Validate against extracted navigation/back handling once nav.rules_not_serialized is resolved."},
        {"flow.level_screen_grouping_inferred", "flow",
         "x07 level_ui_screen_groups (gameplay vs shell screen ids) and map entry transitions are inferred from names; game_levels.json carries no serialized widget/screen references. r13 records confirmed OpenLevel calls where extracted (NewGame/Continue/Retry/Title) and marks challenge/ending transitions.",
         "x07 level_ui_screen_groups basis strings both say 'inferred'; state_machine G02/G03/G06/G07/G10/G11",
         "Cross-check main game LevelScriptActor UI creation calls against x07 screen groups."},
    };
    return kItems;
}

std::string unknown_items_json(const std::vector<UnknownItem>& items)
{
    std::ostringstream os;
    os << "{\n  \"schema\": \"dgps4.ui_unknown_items/1\",\n  \"count\": " << items.size() << ",\n  \"items\": [";
    for (std::size_t i = 0; i < items.size(); ++i) {
        const UnknownItem& it = items[i];
        os << (i == 0 ? "\n" : ",\n");
        os << "    {\n";
        os << "      \"id\": " << json_quote(it.id) << ",\n";
        os << "      \"area\": " << json_quote(it.area) << ",\n";
        os << "      \"description\": " << json_quote(it.description) << ",\n";
        os << "      \"evidence\": " << json_quote(it.evidence) << ",\n";
        os << "      \"next_step\": " << json_quote(it.next_step) << "\n";
        os << "    }";
    }
    os << "\n  ]\n}\n";
    return os.str();
}

}  // namespace dg::ui::screens
