#include "ui/runtime/ui_harness.h"

#include <algorithm>
#include <cstdio>
#include <string>
#include <utility>
#include <vector>

#include "ui/png_writer.h"
#include "ui/software_quad_sink.h"

namespace dg::ui {

const char* harness_visibility_name(Visibility v)
{
    switch (v) {
    case Visibility::Visible: return "Visible";
    case Visibility::Collapsed: return "Collapsed";
    case Visibility::Hidden: return "Hidden";
    case Visibility::HitTestInvisible: return "HitTestInvisible";
    case Visibility::SelfHitTestInvisible: return "SelfHitTestInvisible";
    }
    return "Unknown";
}

namespace {

HarnessVisibilityOverride make_override(const std::string& path, Visibility vis,
                                        const std::string& reason)
{
    HarnessVisibilityOverride o;
    o.path = path;
    o.visibility = vis;
    o.reason = reason;
    return o;
}

HarnessComposeSpec make_compose(const std::string& asset, bool fill_root_slot = true)
{
    HarnessComposeSpec c;
    c.asset_name = asset;
    c.fill_root_slot = fill_root_slot;
    return c;
}

HarnessFrameSpec make_frame(const std::string& id, const std::string& role,
                            const std::string& layout, std::vector<ScreenTreeNote> gaps)
{
    HarnessFrameSpec f;
    f.frame_id = id;
    f.frame_role = role;
    f.layout_asset = layout;
    // Every preset frame is captured at the serialized cooked pose; UMG
    // animation timelines are not evaluated.
    ScreenTreeNote anim;
    anim.code = "umg_animations_static_pose";
    anim.detail =
        "Where the source widget layout defines UMG animation timelines (fade/slide/"
        "opacity tracks), they are not played by the host harness; the frame is "
        "rendered at the serialized cooked pose.";
    f.gaps.push_back(anim);
    for (ScreenTreeNote& g : gaps) {
        f.gaps.push_back(std::move(g));
    }
    return f;
}

ScreenTreeNote gap(const char* code, const char* detail)
{
    ScreenTreeNote g;
    g.code = code;
    g.detail = detail;
    return g;
}

HarnessFrameSpec& primary_frame(HarnessScreenSpec& screen, const std::string& layout,
                                std::vector<ScreenTreeNote> gaps)
{
    screen.frames.push_back(make_frame(screen.id, "primary", layout, std::move(gaps)));
    return screen.frames.back();
}

void component_frame(HarnessScreenSpec& screen, const std::string& suffix,
                     const std::string& layout, std::vector<ScreenTreeNote> gaps)
{
    HarnessFrameSpec f =
        make_frame(screen.id + "__" + suffix, "component", layout, std::move(gaps));
    screen.frames.push_back(std::move(f));
}

std::vector<HarnessScreenSpec> build_harness_specs()
{
    std::vector<HarnessScreenSpec> screens;

    // ---------------------------------------------------------------- title
    {
        HarnessScreenSpec s;
        s.id = "title";
        s.title = "Title menu";
        s.source_group = "title";
        HarnessFrameSpec& f = primary_frame(
            s, "WB_Title",
            {
                gap("title_movie_material_not_rendered",
                    "Root/Movie is a full-screen Image whose Brush resource is Material "
                    "M_EventScript (MediaTexture MT_EventScript -> T_PRERENDER_TITLE.mp4); "
                    "video playback is outside the host UI harness, so the material is "
                    "recorded as unsupported and left undrawn over the black clear."),
                gap("title_documented_visibility_overrides",
                    "Overlay_Issue and Box_StreamGuide are cooked Visible but are hidden in "
                    "WB_Title::ExecuteUbergraph (@175/@213); the harness applies Collapsed "
                    "overrides so the frame matches the shipped initial state."),
                gap("title_runtime_values",
                    "Button labels/DEMO/copyright resolve from localization tables; runtime "
                    "challenge gating, save-data button state and the title movie are not "
                    "reproduced."),
            });
        f.visibility_overrides.push_back(make_override(
            "Root/VerticalBox_1/Overlay_Issue", Visibility::Collapsed,
            "WB_Title::ExecuteUbergraph @175 SetVisibility(1) on Overlay_Issue"));
        f.visibility_overrides.push_back(make_override(
            "Root/Box_StreamGuide", Visibility::Collapsed,
            "WB_Title::ExecuteUbergraph @213 SetVisibility(1) on Box_StreamGuide"));
        f.notes.push_back("Overlay_Issue and Box_StreamGuide hidden via runtime override");
        screens.push_back(std::move(s));
    }
    {
        HarnessScreenSpec& s = screens.back();
        component_frame(s, "logo", "WB_Title_Logo",
                        {gap("title_logo_localized_switcher",
                             "WB_Title_Logo's WidgetSwitcher selects the localized logo "
                             "texture at runtime (LogoEn/LogoJp/Logozn); the serialized "
                             "default switcher index is rendered.")});
        component_frame(s, "credits", "WB_Credits",
                        {gap("credits_runtime_body",
                             "The credits Body/ScrollColumn entries are spawned/populated at "
                             "runtime; the static frame renders the background, frame and "
                             "scroll/back controls.")});
        component_frame(s, "difficulty_select", "WB_DifficultySelect",
                        {gap("difficulty_select_runtime_values",
                             "Difficulty stat values are populated at runtime from the "
                             "selected difficulty DataAsset; cooked numeric defaults are "
                             "rendered.")});
        component_frame(s, "difficulty_card", "WB_DifficultyCard",
                        {gap("difficulty_card_runtime_texts",
                             "Card title/description are assigned at runtime from the "
                             "difficulty DataAsset; cooked sizing literals ('Text Block') are "
                             "rendered as serialized.")});
    }

    // ---------------------------------------------------------------- menus
    {
        HarnessScreenSpec s;
        s.id = "menus";
        s.title = "Game menu / menus";
        s.source_group = "game_menu";
        primary_frame(
            s, "WB_GameMenu",
            {
                gap("menus_runtime_values",
                    "Coin, level/XP, status rows and menu state are populated at runtime "
                    "from BCS_MainGameSubsystem and the player save; cooked layout defaults "
                    "are rendered."),
                gap("menus_animation_state",
                    "WB_GameMenu has In/Out/Exit animation timelines; the cooked default "
                    "pose is rendered without playing them."),
            });
        screens.push_back(std::move(s));
    }
    {
        HarnessScreenSpec& s = screens.back();
        component_frame(s, "open_button", "WB_GameMenu_OpenButton", {});
        component_frame(s, "quit_dialogue", "WB_GameMenu_QuitDialogue",
                        {gap("quit_dialogue_runtime_text",
                             "WB_GameMenu_QuitDialogue hosts WB_MainGame_DialogueText; "
                             "dialogue text is supplied at runtime by BCS_DialogueSubsystem, "
                             "so the static layout shows only the dialogue chrome.")});
        component_frame(s, "soul_button", "WB_GameMenu_SoulButton", {});
        component_frame(s, "trick_list", "WB_TrickList",
                        {gap("trick_list_runtime_cards",
                             "Trick cards, icons and rank values are populated at runtime "
                             "from soul/trick data; static container defaults are rendered.")});
        component_frame(s, "trick_list_card", "WB_TrickList_Card",
                        {gap("trick_list_card_runtime_data",
                             "Trick card name/description/icon are assigned at runtime; "
                             "cooked defaults are rendered.")});
        component_frame(s, "trick_list_rank_panel", "WB_TrickList_RankPanel",
                        {gap("trick_list_rank_runtime_values",
                             "Rank/score values are populated at runtime; cooked numeric "
                             "defaults are rendered.")});
    }

    // ------------------------------------------------------------- settings
    {
        HarnessScreenSpec s;
        s.id = "settings";
        s.title = "Settings";
        s.source_group = "settings";
        primary_frame(
            s, "WB_Setting",
            {
                gap("settings_static_default_tab",
                    "UINavSwitcher renders cooked index 0 (PageBasic / General Settings); "
                    "tab switching, volume slider binding, language list population and the "
                    "confirm dialog are runtime logic."),
                gap("settings_runtime_values",
                    "Option row labels/values are filled from the option registry at "
                    "runtime; cooked defaults are rendered."),
            });
        screens.push_back(std::move(s));
    }
    {
        HarnessScreenSpec& s = screens.back();
        component_frame(s, "confirm", "WB_Setting_Confirm",
                        {gap("settings_confirm_runtime_message",
                             "Confirm message text is assigned at runtime from the pending "
                             "setting; cooked default key text is rendered.")});
        component_frame(s, "choice_button", "WB_Setting_ChoiceButton",
                        {gap("settings_choice_runtime_values",
                             "Choice button label/state is assigned at runtime; cooked "
                             "defaults are rendered.")});
        component_frame(s, "choice_button_lang", "WB_Setting_ChoiceButtonLang",
                        {gap("settings_choice_runtime_values",
                             "Language choice button label/state is assigned at runtime; "
                             "cooked defaults are rendered.")});
        component_frame(s, "option_list", "WB_Setting_OptionList", {});
        component_frame(s, "option_row", "WB_Setting_OptionRow",
                        {gap("settings_option_row_runtime_values",
                             "Option row label/value are filled from the option registry at "
                             "runtime; cooked defaults are rendered.")});
        component_frame(s, "tab_button", "WB_Setting_TabButton", {});
        component_frame(s, "volume_row", "WB_Setting_VolumeRow",
                        {gap("settings_volume_row_runtime_values",
                             "Volume slider values are bound at runtime; cooked defaults are "
                             "rendered.")});
    }

    // ----------------------------------------------------------------- pause
    {
        HarnessScreenSpec s;
        s.id = "pause";
        s.title = "Pause menu";
        s.source_group = "pause";
        HarnessFrameSpec& f = primary_frame(
            s, "WB_GameMenu",
            {
                gap("pause_screen_aliases_game_menu",
                    "No shipped package is named or pathed 'pause'; WB_GameMenu is the "
                    "shipped pause/menu widget (p53 gap pause_screen_aliases_game_menu). "
                    "This frame intentionally renders the same layout as the menus primary "
                    "frame."),
                gap("pause_runtime_state",
                    "The paused gameplay image/backdrop is not part of the UI layout; the "
                    "frame renders WB_GameMenu over the harness clear colour."),
            });
        f.notes.push_back("pause is an alias of WB_GameMenu; frame pixels match menus primary");
        screens.push_back(std::move(s));
    }

    // --------------------------------------------------------------- bar_hud
    {
        HarnessScreenSpec s;
        s.id = "bar_hud";
        s.title = "Bar HUD (in-game HUD + drink board)";
        s.source_group = "bar_hud";
        HarnessFrameSpec& f = primary_frame(
            s, "WB_MainGame",
            {
                gap("bar_hud_composition",
                    "WB_MainGame is the in-game HUD layout; WB_MainGame_Board (BP_Board's "
                    "front widget) is composed at a full-screen CanvasPanel slot because "
                    "BP_Board attaches it to the player screen independently of WB_MainGame."),
                gap("bar_hud_runtime_values",
                    "HUD values (round/turn, level/XP, fam rule, coin, drink board scores) "
                    "are populated at runtime from BCS_MainGameSubsystem / DrinkData; cooked "
                    "defaults are rendered."),
                gap("bar_hud_layout_autosize_clipping",
                    "The r06 layout engine measures the auto-size CanvasPanel slot of the "
                    "expanded custom widget WB_MainGame_RountTurnCount at 1000px wide; "
                    "anchored at x=1.0 with offset.left=-50 its design rect spans "
                    "x=1870..2870 and the right-anchored round/turn text is clipped at the "
                    "1920px design edge (tree node CanvasPanel_0/RoundTurnCount rect_design "
                    "[1870, 180, 1000, 164]). Layout measurement fidelity belongs to the r06 "
                    "layout runtime; the harness renders the runtime layout as-is."),
            });
        HarnessComposeSpec board = make_compose("WB_MainGame_Board");
        f.composed_children.push_back(board);
        screens.push_back(std::move(s));
    }
    {
        HarnessScreenSpec& s = screens.back();
        component_frame(s, "maingame", "WB_MainGame",
                        {gap("bar_hud_runtime_values",
                             "HUD values are populated at runtime; cooked defaults are "
                             "rendered.")});
        component_frame(s, "board", "WB_MainGame_Board",
                        {gap("board_runtime_values",
                             "Score_Fam/Score_Player are initialized from DrinkerStatus at "
                             "runtime; cooked defaults are rendered.")});
        component_frame(s, "board_back", "WB_MainGame_Board_Back", {});
        component_frame(s, "board_drink", "WB_MainGame_Board_Drink",
                        {gap("board_drink_runtime_data",
                             "WB_MainGame_Board_Drink::Change DrinkData replaces "
                             "TextBlock_Name/Image_67 from DrinkData and toggles the Points "
                             "array; static cooked defaults (including literal 'XXXXXXXX' "
                             "and '+5') are rendered.")});
        component_frame(s, "board_score", "WB_MainGame_Board_Score",
                        {gap("board_score_runtime_values",
                             "WB_MainGame_Board_Score::Initialize fills Name/Score/Max from "
                             "DrinkerStatus at runtime; cooked defaults are rendered.")});
        component_frame(s, "current_fam_rule", "WB_MainGame_CurrentFamRule",
                        {gap("bar_hud_runtime_values",
                             "Current fam rule text/icon are set at runtime; cooked "
                             "defaults are rendered.")});
        component_frame(s, "round_turn_count", "WB_MainGame_RountTurnCount",
                        {gap("bar_hud_runtime_values",
                             "Round/turn labels are set at runtime; cooked defaults are "
                             "rendered.")});
        component_frame(s, "coin", "WB_Coin",
                        {gap("coin_runtime_value",
                             "Coin amount is set at runtime via WB_Coin; cooked default "
                             "(100) is rendered.")});
    }

    // ---------------------------------------------------------------- search
    {
        HarnessScreenSpec s;
        s.id = "search";
        s.title = "Search mode HUD";
        s.source_group = "search";
        HarnessFrameSpec& f = primary_frame(
            s, "WB_SearchMode",
            {
                gap("search_mode_children_runtime_visibility",
                    "WB_SearchMode's cooked children WB_Coin and WB_MainGame_DialogueText "
                    "are Collapsed; the runtime path that reveals them is an open question "
                    "(p44: BCS_DialogueTextWidget::HandleDialogueVisibleChanged "
                    "0x144d98f60 / HandleDialogueRequest 0x144d988d0). This frame applies a "
                    "documented Visible override on WB_Coin and composes the separately "
                    "spawned search HUD widgets."),
                gap("search_hud_runtime_spawned",
                    "Search HUD widgets are spawned independently at runtime "
                    "(BP_Player_Search creates WB_SearchMode; "
                    "GA_SearchMode_Player_SearchInteractObject creates "
                    "WB_InteractInputButton; native BCS_LevelRoundBannerWidget shows "
                    "WB_SearchLevelRoundBanner). The harness composes the static layouts at "
                    "full-screen AddToPlayerScreen(0) slots instead of replaying spawn/"
                    "animation."),
                gap("search_banner_format_templates",
                    "WB_SearchLevelRoundBanner's serialized texts are format templates "
                    "('Level {0}' / 'Round {0}'); BCS_LevelRoundBannerWidget::ShowBanner "
                    "substitutes runtime level/round numbers."),
                gap("search_interact_input_runtime_text",
                    "WB_InteractInputButton's TextBlock_55 action text is assigned by "
                    "Start(Action) at runtime; the static layout leaves it empty."),
            });
        f.visibility_overrides.push_back(make_override(
            "CanvasPanel_21/WB_Coin", Visibility::Visible,
            "representative active coin state: BP_InteractObjectReward calls WB_Coin.Start() "
            "on the WB_SearchMode child when RequiredCoin > 0 (p44 5.3)"));
        f.visibility_overrides.push_back(make_override(
            "CanvasPanel_21/WB_MainGame_DialogueText", Visibility::Collapsed,
            "keeps dialogue text Collapsed (no static dialogue message in this pose; open "
            "question p44 9)"));
        HarnessComposeSpec banner = make_compose("WB_SearchLevelRoundBanner");
        f.composed_children.push_back(banner);
        HarnessComposeSpec input = make_compose("WB_InteractInputButton");
        input.visibility_overrides.push_back(make_override(
            "Overlay_31", Visibility::Visible,
            "BCS_InputGuideWidget::ShowGuide/Start reveals Overlay_31 (cooked default "
            "Collapsed)"));
        f.composed_children.push_back(input);
        screens.push_back(std::move(s));
    }
    {
        HarnessScreenSpec& s = screens.back();
        HarnessFrameSpec input = make_frame(
            "search__interact_input_button", "component", "WB_InteractInputButton",
            {gap("interact_input_visibility_override",
                 "Overlay_31 is cooked Collapsed and revealed by "
                 "BCS_InputGuideWidget::ShowGuide/Start; a documented Visible override is "
                 "applied so the prompt widget renders."),
             gap("search_interact_input_runtime_text",
                 "TextBlock_55 action text is assigned by Start(Action) at runtime; the "
                 "static layout leaves it empty."),
             gap("button_guide_glyph_default_literal",
                 "KeyGlyph (BCS_ButtonGuideGlyph) serializes the sizing literal "
                 "'Text Block'; BCS_ButtonGuideGlyph::SetAction replaces it with the active "
                 "button glyph at runtime.")});
        input.visibility_overrides.push_back(make_override(
            "CanvasPanel_24/Overlay_31", Visibility::Visible,
            "BCS_InputGuideWidget::ShowGuide/Start reveals Overlay_31"));
        s.frames.push_back(std::move(input));
        component_frame(s, "level_round_banner", "WB_SearchLevelRoundBanner",
                        {gap("search_banner_format_templates",
                             "Serialized texts are format templates ('Level {0}' / "
                             "'Round {0}') substituted at runtime by ShowBanner.")});
        component_frame(s, "item_get", "WB_ItemGet",
                        {gap("item_get_runtime_data",
                             "BCS_ItemGetWidget::SetItemInfo sets the item icon/text at "
                             "runtime; cooked layout defaults are rendered."),
                         gap("button_guide_glyph_default_literal",
                             "Serialized glyph/chrome sizing literals are overwritten at "
                             "runtime where applicable.")});
        component_frame(s, "reward_accept_dialogue", "WB_RewardAcceptDialogue",
                        {gap("reward_dialogue_runtime_texts",
                             "WB_RewardAcceptDialogue assigns Heading/DescMain/DescSub at "
                             "runtime; cooked sizing literals (Japanese sample heading and "
                             "'WWWW...' lines) are rendered as serialized. No creator of "
                             "this widget was found in the 205-package bytecode dump "
                             "(p44 5.3).")});
        component_frame(s, "soul_trick_help_dialog", "WB_SoulTrickHelpDialog",
                        {gap("soul_trick_help_runtime_text",
                             "Dialog content is populated at runtime from soul/trick data; "
                             "cooked defaults are rendered.")});
        component_frame(s, "glass_label", "WB_GlassLabel",
                        {gap("glass_label_runtime_text",
                             "LabelText/DigitImage are populated at runtime with glass "
                             "labels/digits; cooked defaults are rendered.")});
    }

    // ---------------------------------------------------------------- result
    {
        HarnessScreenSpec s;
        s.id = "result";
        s.title = "Result screens (soul / drink / coin flip)";
        s.source_group = "result";
        primary_frame(
            s, "WB_SoulResult",
            {
                gap("result_primary_is_soul_result",
                    "The result role spans six shipped packages; WB_SoulResult is the "
                    "primary frame because it carries complete static layout content. The "
                    "other result packages are rendered as component frames, including "
                    "WB_MainGame_DrinkResult whose images are runtime-assigned."),
                gap("result_runtime_values",
                    "Status row values (+0/0) and icons are populated at runtime from the "
                    "soul result data; cooked defaults are rendered."),
            });
        screens.push_back(std::move(s));
    }
    {
        HarnessScreenSpec& s = screens.back();
        component_frame(s, "soul_trick", "WB_SoulTrickResult",
                        {gap("result_runtime_values",
                             "Trick result rows/icons are populated at runtime; cooked "
                             "defaults are rendered (BackGuideGlyph shows its serialized "
                             "'Text Block' sizing literal).")});
        component_frame(s, "drink", "WB_MainGame_DrinkResult",
                        {gap("drink_result_runtime_brushes",
                             "All Image_Drink_* images and Number* widgets are cooked "
                             "Collapsed and have no serialized Brush; "
                             "WB_MainGame_DrinkResult::ExecuteUbergraph assigns them at "
                             "runtime via SetBrushFromTexture(Drinked[].Icon) / Show Number "
                             "Imager, plays FadeIn/FadeIn_Fam/FadeIn_Player and toggles "
                             "visibilities. The static layout therefore draws only empty "
                             "containers; no brush/texture is invented.")});
        component_frame(s, "drink_number", "WB_MainGame_DrinkResult_Number",
                        {gap("drink_number_runtime_brushes",
                             "Digit brushes are assigned at runtime by Init(Number) -> "
                             "SetBrushFromTexture / SetDigitImages and the FadeIn animation; "
                             "serialized digit images carry no Brush, so the static frame "
                             "renders only container/border defaults.")});
        component_frame(s, "coin_flip", "WB_CoinFlipResult",
                        {gap("coin_flip_runtime_brushes",
                             "WB_CoinFlipResult's Image_36/Image_Coin are cooked without "
                             "brushes or with runtime-assigned coin face textures and a "
                             "Start animation; only serialized chrome is rendered.")});
        component_frame(s, "soul_icon", "WB_SoulResult_SoulIcon", {});
    }

    // -------------------------------------------------------- language_select
    {
        HarnessScreenSpec s;
        s.id = "language_select";
        s.title = "Language select";
        s.source_group = "boot";
        primary_frame(
            s, "WB_LanguageSelect",
            {
                gap("language_select_runtime_buttons",
                    "Language buttons inside LanguageButtonBox are spawned/populated at "
                    "runtime by BCS_LanguageSelectWidget / the language list; the cooked "
                    "layout contains only the background, Fam image, empty "
                    "LanguageSizeBox/LanguageButtonBox and DecideButton."),
                gap("language_select_fam_material",
                    "Fam is an Image with MaterialInstanceConstant MI_Boot_Fam_ChromaKey "
                    "(chroma-keyed boot standby video); materials are unsupported and left "
                    "undrawn (no placeholder)."),
            });
        screens.push_back(std::move(s));
    }

    return screens;
}

std::string json_escape(const std::string& text)
{
    std::string out;
    out.reserve(text.size() + 8);
    for (unsigned char c : text) {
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

std::string quoted(const std::string& text)
{
    return "\"" + json_escape(text) + "\"";
}

std::string hex_u64(uint64_t v)
{
    char buf[32];
    std::snprintf(buf, sizeof(buf), "0x%016llX", static_cast<unsigned long long>(v));
    return buf;
}

bool encode_ppm_rgba(const std::vector<uint8_t>& rgba, int width, int height,
                     std::vector<uint8_t>* out)
{
    if (width <= 0 || height <= 0 ||
        rgba.size() < static_cast<std::size_t>(width) * static_cast<std::size_t>(height) * 4u) {
        return false;
    }
    const std::string header =
        "P6\n" + std::to_string(width) + " " + std::to_string(height) + "\n255\n";
    out->clear();
    out->reserve(header.size() + static_cast<std::size_t>(width) * height * 3u);
    out->insert(out->end(), header.begin(), header.end());
    const std::size_t pixels = static_cast<std::size_t>(width) * static_cast<std::size_t>(height);
    for (std::size_t i = 0; i < pixels; ++i) {
        out->push_back(rgba[i * 4u + 0u]);
        out->push_back(rgba[i * 4u + 1u]);
        out->push_back(rgba[i * 4u + 2u]);
    }
    return true;
}

}  // namespace

const std::vector<HarnessScreenSpec>& harness_screen_specs()
{
    static const std::vector<HarnessScreenSpec> specs = build_harness_specs();
    return specs;
}

const HarnessScreenSpec* find_harness_screen(const std::string& id)
{
    for (const HarnessScreenSpec& s : harness_screen_specs()) {
        if (s.id == id) {
            return &s;
        }
    }
    return nullptr;
}

bool run_harness_frame(const HarnessScreenSpec& screen, const HarnessFrameSpec& frame,
                       HarnessRunContext& ctx, HarnessFrameResult* out)
{
    if (!out) {
        return false;
    }
    *out = HarnessFrameResult{};
    out->screen_id = screen.id;
    out->frame_id = frame.frame_id;
    out->frame_role = frame.frame_role;
    out->layout_asset = frame.layout_asset;
    out->format = ctx.format;
    out->width = ctx.viewport_w;
    out->height = ctx.viewport_h;
    const auto fail = [&](const std::string& message) {
        out->ok = false;
        out->error = message;
        return false;
    };
    if (!ctx.catalog || !ctx.assets || !ctx.fonts) {
        return fail("harness context missing catalog/assets/fonts");
    }
    if (ctx.viewport_w <= 0 || ctx.viewport_h <= 0) {
        return fail("viewport must be positive");
    }
    if (ctx.format != "png" && ctx.format != "ppm") {
        return fail("unsupported frame format: " + ctx.format);
    }
    if (frame.layout_asset.empty()) {
        return fail("frame has no layout asset");
    }

    ScreenRuntime runtime;
    InstantiateOptions inst;
    inst.language = ctx.language;
    std::string err;
    if (!runtime.load_extracted(*ctx.catalog, frame.layout_asset, inst, &err)) {
        return fail("load_extracted(" + frame.layout_asset + "): " + err);
    }
    runtime.set_font_library(ctx.fonts, ctx.language);
    runtime.set_viewport(static_cast<float>(ctx.viewport_w), static_cast<float>(ctx.viewport_h));
    runtime.set_scale_mode(ScaleMode::Fit);
    if (runtime.node_count() <= 0) {
        return fail("layout has no root node: " + frame.layout_asset);
    }
    const std::string root_path = runtime.model().nodes[0].path;

    std::vector<std::string> applied_overrides;
    std::vector<std::string> composed_assets;
    for (const HarnessComposeSpec& comp : frame.composed_children) {
        const std::string child_name =
            comp.child_name.empty() ? comp.asset_name : comp.child_name;
        const int idx = runtime.append_template_child(root_path, *ctx.catalog, comp.asset_name,
                                                      child_name, inst, &err, comp.fill_root_slot);
        if (idx < 0) {
            return fail("compose " + comp.asset_name + ": " + err);
        }
        const std::string composed_root =
            runtime.model().nodes[static_cast<std::size_t>(idx)].path;
        composed_assets.push_back(comp.asset_name);
        applied_overrides.push_back("compose:" + composed_root + "=" + comp.asset_name +
                                    " (fill_root_slot=" +
                                    (comp.fill_root_slot ? "true" : "false") + ")");
        for (const HarnessVisibilityOverride& ov : comp.visibility_overrides) {
            const std::string full = composed_root + "/" + ov.path;
            if (!runtime.set_visibility(full, ov.visibility)) {
                return fail("composed visibility override failed: " + full);
            }
            applied_overrides.push_back(std::string("visibility:") + full + "=" +
                                        harness_visibility_name(ov.visibility) + " (" +
                                        ov.reason + ")");
        }
    }
    for (const HarnessVisibilityOverride& ov : frame.visibility_overrides) {
        if (!runtime.set_visibility(ov.path, ov.visibility)) {
            return fail("visibility override failed: " + ov.path);
        }
        applied_overrides.push_back(std::string("visibility:") + ov.path + "=" +
                                    harness_visibility_name(ov.visibility) + " (" + ov.reason +
                                    ")");
    }
    if (frame.focus == "first") {
        runtime.focus_first();
    } else if (!frame.focus.empty()) {
        if (!runtime.focus_path(frame.focus)) {
            return fail("focus path failed: " + frame.focus);
        }
    }

    SoftwareQuadSink sink(static_cast<uint32_t>(ctx.viewport_w),
                          static_cast<uint32_t>(ctx.viewport_h), ctx.clear_rgba);
    ScreenRenderer renderer(sink);
    RenderOptions ro;
    ro.draw_focus_outline = ctx.focus_outline;
    ro.assets = ctx.assets;
    if (!renderer.render(runtime, ro)) {
        return fail("renderer.render failed for " + frame.frame_id);
    }

    out->nodes = static_cast<uint32_t>(runtime.node_count());
    out->drawn = static_cast<uint32_t>(runtime.paint_order().size());
    out->draw_calls = sink.draw_calls();
    out->fnv1a64 = sink.fnv1a64();
    out->rgba = sink.pixels();
    out->stats = renderer.stats();
    for (const RenderIssue& issue : renderer.issues()) {
        if (issue.severity == "error") {
            ++out->error_issues;
        } else if (issue.severity == "unsupported") {
            ++out->unsupported_issues;
        } else if (issue.severity == "approximation") {
            ++out->approximation_issues;
        }
    }

    if (ctx.format == "png") {
        if (!encode_png_rgba(out->rgba.data(), static_cast<uint32_t>(ctx.viewport_w),
                             static_cast<uint32_t>(ctx.viewport_h), &out->encoded_frame,
                             &err)) {
            return fail("png encode: " + err);
        }
    } else {
        if (!encode_ppm_rgba(out->rgba, ctx.viewport_w, ctx.viewport_h,
                             &out->encoded_frame)) {
            return fail("ppm encode failed");
        }
    }
    out->frame_file = frame.frame_id + "." + ctx.format;

    ScreenTreeOptions tree;
    tree.screen_id = screen.id;
    tree.screen_title = screen.title;
    tree.frame_id = frame.frame_id;
    tree.frame_role = frame.frame_role;
    tree.preset_id = "p69.host_ui_harness/" + frame.frame_id;
    tree.layout_asset = frame.layout_asset;
    tree.composed_assets = composed_assets;
    tree.language = ctx.language;
    tree.viewport_w = ctx.viewport_w;
    tree.viewport_h = ctx.viewport_h;
    tree.focus_outline = ctx.focus_outline;
    if (runtime.focused() >= 0) {
        tree.focus_node = runtime.model().nodes[static_cast<std::size_t>(runtime.focused())].path;
    }
    tree.frame_file = out->frame_file;
    tree.frame_format = ctx.format;
    tree.frame_bytes = static_cast<uint64_t>(out->encoded_frame.size());
    tree.frame_fnv1a64 = out->fnv1a64;
    tree.draw_calls = out->draw_calls;
    tree.applied_overrides = applied_overrides;
    tree.notes = frame.notes;
    tree.gaps = frame.gaps;
    tree.layout_packages = static_cast<int>(ctx.catalog->packages().size());
    tree.layout_screens = static_cast<int>(ctx.catalog->screens().size());
    out->tree_json = dump_screen_tree_json(runtime, renderer, *ctx.assets, *ctx.fonts, tree);

    runtime.release_textures(sink);
    out->ok = true;
    return true;
}

std::string build_harness_manifest_json(const std::vector<HarnessFrameResult>& frames,
                                        const std::string& format, int width, int height,
                                        const std::string& language)
{
    std::string out;
    out += "{\n";
    out += "  \"schema\": \"dgps4.host_ui_harness.manifest/1\",\n";
    out += "  \"tool\": \"dg_ui_host_harness\",\n";
    out += "  \"format\": " + quoted(format) + ",\n";
    out += "  \"width\": " + std::to_string(width) + ",\n";
    out += "  \"height\": " + std::to_string(height) + ",\n";
    out += "  \"language\": " + quoted(language) + ",\n";
    out += "  \"frame_count\": " + std::to_string(frames.size()) + ",\n";
    out += "  \"frames\": [\n";
    for (std::size_t i = 0; i < frames.size(); ++i) {
        const HarnessFrameResult& f = frames[i];
        const RenderStats& s = f.stats;
        out += "    {\n";
        out += "      \"frame_id\": " + quoted(f.frame_id) + ",\n";
        out += "      \"screen_id\": " + quoted(f.screen_id) + ",\n";
        out += "      \"frame_role\": " + quoted(f.frame_role) + ",\n";
        out += "      \"layout_asset\": " + quoted(f.layout_asset) + ",\n";
        out += "      \"file\": " + quoted(f.frame_file) + ",\n";
        out += "      \"tree\": " + quoted(f.frame_id + ".tree.json") + ",\n";
        out += "      \"ok\": " + std::string(f.ok ? "true" : "false") + ",\n";
        out += "      \"pass\": " + std::string(f.pass() ? "true" : "false") + ",\n";
        if (!f.error.empty()) {
            out += "      \"error\": " + quoted(f.error) + ",\n";
        }
        out += "      \"nodes\": " + std::to_string(f.nodes) + ",\n";
        out += "      \"drawn\": " + std::to_string(f.drawn) + ",\n";
        out += "      \"bytes\": " + std::to_string(f.encoded_frame.size()) + ",\n";
        out += "      \"fnv1a64\": " + quoted(hex_u64(f.fnv1a64)) + ",\n";
        out += "      \"draw_calls\": " + std::to_string(f.draw_calls) + ",\n";
        out += "      \"stats\": {";
        out += "\"nodes_visited\": " + std::to_string(s.nodes_visited);
        out += ", \"solid_quads\": " + std::to_string(s.solid_quads);
        out += ", \"text_blocks\": " + std::to_string(s.text_blocks);
        out += ", \"text_quads\": " + std::to_string(s.text_quads);
        out += ", \"placeholder_quads\": " + std::to_string(s.placeholder_quads);
        out += ", \"focus_outlines\": " + std::to_string(s.focus_outlines);
        out += ", \"textured_quads\": " + std::to_string(s.textured_quads);
        out += ", \"tint_only_quads\": " + std::to_string(s.tint_only_quads);
        out += ", \"unsupported_brush_quads\": " + std::to_string(s.unsupported_brush_quads);
        out += ", \"missing_texture_quads\": " + std::to_string(s.missing_texture_quads);
        out += ", \"approximated_quads\": " + std::to_string(s.approximated_quads);
        out += ", \"background_blur_nodes\": " + std::to_string(s.background_blur_nodes);
        out += ", \"missing_glyph_count\": " + std::to_string(s.missing_glyph_count);
        out += ", \"bitmap_fallback_glyphs\": " + std::to_string(s.bitmap_fallback_glyphs);
        out += ", \"text_overflow_glyphs\": " + std::to_string(s.text_overflow_glyphs);
        out += ", \"font_errors\": " + std::to_string(s.font_errors);
        out += "},\n";
        out += "      \"issue_counts\": {\"error\": " + std::to_string(f.error_issues) +
               ", \"unsupported\": " + std::to_string(f.unsupported_issues) +
               ", \"approximation\": " + std::to_string(f.approximation_issues) + "}\n";
        out += "    }" + std::string(i + 1 == frames.size() ? "\n" : ",\n");
    }
    out += "  ]\n";
    out += "}\n";
    return out;
}

}  // namespace dg::ui
