// Deterministic host tests for the r17 scoring/difficulty/result-screen UI
// adapter (dg_scoring_ui) and the narrow ScreenRuntime hooks it needs
// (visibility/percent overrides + dynamic template children).
//
// The tests load committed derived datasets from the repository through
// WidgetCatalog::load_repo and render through SoftwareQuadSink / ScreenRenderer
// with the embedded 5x7 bitmap font fallback, so layout, text and FNV-1a render
// hashes are byte-for-byte deterministic on any host.
#include <cstdint>
#include <cstdio>
#include <string>
#include <string_view>
#include <vector>

#include "scoring_ui/scoring_ui.h"
#include "ui/runtime/ui_screen_renderer.h"
#include "ui/software_quad_sink.h"

#include "../gameplay/gameplay_test_runner.h"

namespace {

namespace scoring = dg::gameplay::scoring;
namespace sui = dg::scoring_ui;
namespace ui = dg::ui;

ui::WidgetCatalog& cat()
{
    static ui::WidgetCatalog catalog;
    static bool attempted = false;
    static std::string error;
    if (!attempted) {
        attempted = true;
        if (!catalog.load_repo(std::string(DG_SCORING_UI_REPO_ROOT), &error)) {
            std::fprintf(stderr, "WidgetCatalog::load_repo failed: %s\n", error.c_str());
        }
    }
    return catalog;
}

bool load(ui::ScreenRuntime& rt, const char* asset, const std::string& lang = "en")
{
    ui::InstantiateOptions options;
    options.language = lang;
    std::string error;
    const bool ok = rt.load_extracted(cat(), asset, options, &error);
    if (!ok) {
        std::fprintf(stderr, "load_extracted(%s) failed: %s\n", asset, error.c_str());
    }
    rt.set_viewport(960.0f, 540.0f);
    return ok;
}

void expect_text(ui::ScreenRuntime& rt, const std::string& path, const std::string& expected)
{
    const int idx = rt.find_node(path);
    if (idx < 0) {
        dg::test::report_failure(__FILE__, __LINE__, "missing node " + path);
        return;
    }
    const std::string& got = rt.node_text(idx);
    if (got != expected) {
        dg::test::report_failure(__FILE__, __LINE__,
                                 path + ": got '" + got + "' expected '" + expected + "'");
    }
}

const char* vis_name(ui::Visibility v)
{
    switch (v) {
    case ui::Visibility::Visible:
        return "Visible";
    case ui::Visibility::Collapsed:
        return "Collapsed";
    case ui::Visibility::Hidden:
        return "Hidden";
    case ui::Visibility::HitTestInvisible:
        return "HitTestInvisible";
    case ui::Visibility::SelfHitTestInvisible:
        return "SelfHitTestInvisible";
    }
    return "?";
}

void expect_vis(ui::ScreenRuntime& rt, const std::string& path, ui::Visibility expected)
{
    const int idx = rt.find_node(path);
    if (idx < 0) {
        dg::test::report_failure(__FILE__, __LINE__, "missing node " + path);
        return;
    }
    const ui::Visibility got = rt.node_visibility(idx);
    if (got != expected) {
        dg::test::report_failure(__FILE__, __LINE__,
                                 path + ": visibility " + vis_name(got) + " expected " +
                                     vis_name(expected));
    }
}

std::uint64_t render_hash(ui::ScreenRuntime& rt)
{
    ui::SoftwareQuadSink sink(960u, 540u, 0x101018FFu);
    ui::ScreenRenderer renderer(sink);
    const bool rendered = renderer.render(rt);
    rt.release_textures(sink);
    if (!rendered) {
        dg::test::report_failure(__FILE__, __LINE__, "ScreenRenderer::render failed");
        return 0;
    }
    return sink.fnv1a64();
}

std::uint64_t render_and_log(ui::ScreenRuntime& rt, const char* label)
{
    const std::uint64_t hash = render_hash(rt);
    std::printf("  [hash] %s = 0x%016llX\n", label,
                static_cast<unsigned long long>(hash));
    return hash;
}

// ---------------------------------------------------------------------------

DG_TEST(catalog_and_binder_load)
{
    DG_CHECK(cat().loaded());
    DG_CHECK(cat().localization().table_count() >= 2);
    sui::ScoringUiBinder binder(cat());
    DG_CHECK(binder.ending_table_loaded());
    DG_CHECK(binder.ending_table_error().empty());
    DG_CHECK_EQ(binder.language(), std::string("en"));
    DG_CHECK(cat().find_package(sui::screens::kOverkill) != nullptr);
    DG_CHECK_EQ(cat().find_package(sui::screens::kOverkill)->widgets, 0);
}

DG_TEST(runtime_overrides_and_dynamic_template_children)
{
    ui::ScreenRuntime rt;
    DG_CHECK(load(rt, sui::screens::kGameOver));
    const int base_nodes = rt.node_count();
    DG_CHECK_EQ(base_nodes, 29);
    const std::string skip = "CanvasPanel_19/SkipButton";
    const std::string progress =
        "CanvasPanel_19/VerticalBox_67/WB_GameOver_Gauge/SizeBox_0/Overlay_Gauge/ProgressBar";

    DG_CHECK(rt.node_visibility(rt.find_node(skip)) == ui::Visibility::Visible);
    DG_CHECK(rt.set_visibility(skip, ui::Visibility::Collapsed));
    DG_CHECK(rt.node_visibility(rt.find_node(skip)) == ui::Visibility::Collapsed);
    DG_CHECK(rt.clear_visibility(skip));
    DG_CHECK(rt.node_visibility(rt.find_node(skip)) == ui::Visibility::Visible);
    DG_CHECK(!rt.set_visibility("CanvasPanel_19/NoSuchNode", ui::Visibility::Collapsed));

    DG_CHECK(rt.set_percent(progress, 0.25f));
    DG_CHECK_NEAR(rt.node_percent(rt.find_node(progress)), 0.25, 1e-6);
    DG_CHECK(rt.set_percent(progress, 2.5f));  // clamped to 1.0
    DG_CHECK_NEAR(rt.node_percent(rt.find_node(progress)), 1.0, 1e-6);
    DG_CHECK(rt.clear_percent(progress));
    DG_CHECK(!rt.clear_percent(progress));

    const std::string parent = "CanvasPanel_19/VerticalBox_67/VerticalBox_StatusUpRoot";
    std::string error;
    const int r0 = rt.append_template_child(parent, cat(), sui::screens::kStatusUp, "Row_0",
                                            ui::InstantiateOptions{}, &error);
    DG_CHECK(r0 >= 0);
    DG_CHECK_EQ(rt.node_count(), base_nodes + 9);
    DG_CHECK(rt.find_node(parent + "/Row_0/HorizontalBox_22/Text_Category") >= 0);
    DG_CHECK(rt.find_node(parent + "/Row_0/Image_94") >= 0);

    const int r1 = rt.append_template_child(parent, cat(), sui::screens::kStatusUp, "Row_0",
                                            ui::InstantiateOptions{}, &error);
    DG_CHECK(r1 == r0 + 9);
    DG_CHECK_EQ(rt.node_count(), base_nodes + 18);
    DG_CHECK(rt.find_node(parent + "/Row_0_1/HorizontalBox_22/Text_Category") >= 0);

    // The appended subtree must participate in layout (non-empty design rect).
    const int cat_node = rt.find_node(parent + "/Row_0/HorizontalBox_22/Text_Category");
    DG_CHECK(cat_node >= 0);
    DG_CHECK(rt.node_rect(cat_node).w > 0.0f);

    DG_CHECK_EQ(rt.clear_appended_children(parent), 18);
    DG_CHECK_EQ(rt.node_count(), base_nodes);
    DG_CHECK(rt.find_node(parent + "/Row_0/HorizontalBox_22/Text_Category") < 0);
    DG_CHECK_EQ(rt.clear_appended_children(parent), 0);
    DG_CHECK_EQ(rt.clear_appended_children("CanvasPanel_19/NoSuchNode"), -1);

    // Failure on missing parent leaves the model untouched.
    DG_CHECK(rt.append_template_child("CanvasPanel_19/NoSuchNode", cat(),
                                      sui::screens::kStatusUp, "Row_0",
                                      ui::InstantiateOptions{}, &error) == -1);
    DG_CHECK_EQ(rt.node_count(), base_nodes);

    // Appended nodes disappear when the screen is replaced (transient reset).
    DG_CHECK(rt.append_template_child(parent, cat(), sui::screens::kStatusUp, "Row_X",
                                      ui::InstantiateOptions{}, &error) >= 0);
    DG_CHECK_EQ(rt.node_count(), base_nodes + 9);
    DG_CHECK(load(rt, sui::screens::kGameOver));
    DG_CHECK_EQ(rt.node_count(), base_nodes);
    DG_CHECK(rt.find_node(parent + "/Row_X/HorizontalBox_22/Text_Category") < 0);
}

DG_TEST(difficulty_select_normal_and_hard)
{
    ui::ScreenRuntime rt;
    DG_CHECK(load(rt, sui::screens::kDifficultySelect));
    const std::uint64_t default_hash = render_and_log(rt, "WB_DifficultySelect default");
    DG_CHECK_EQ(default_hash, 0xD55F12C1C99A5A97ULL);  // localized/promoted text snapshot (p88 sRGB color parse)
    DG_CHECK_EQ(default_hash, 0xD55F12C1C99A5A97ULL);  // localized/promoted text snapshot (p88 sRGB color parse)
    DG_CHECK_EQ(default_hash, 0xD55F12C1C99A5A97ULL);  // localized/promoted text snapshot (p88 sRGB color parse)
    DG_CHECK_EQ(default_hash, 0xD55F12C1C99A5A97ULL);  // localized/promoted text snapshot (p88 sRGB color parse)
    DG_CHECK_EQ(default_hash, 0xD55F12C1C99A5A97ULL);  // localized/promoted text snapshot (p88 sRGB color parse)
    DG_CHECK_EQ(default_hash, 0xD55F12C1C99A5A97ULL);  // localized/promoted text snapshot (p88 sRGB color parse)
    sui::ScoringUiBinder binder(cat());
    const std::string body = "Root/PanelOverlay/Content/Body";
    const std::string left = body + "/LeftPanel";
    const std::string right = body + "/RightPanel";

    const auto normal = sui::bind_difficulty_select(rt, binder, 0);
    DG_CHECK(normal.ok);
    DG_CHECK_EQ(normal.bind.missing, 0);
    DG_CHECK(normal.bind.bound > 0);
    DG_CHECK(normal.difficulty == scoring::Difficulty::Normal);
    DG_CHECK_EQ(normal.selected_card, 0);
    const scoring::DifficultyPreview expected_normal =
        scoring::preview_difficulty(scoring::default_catalog(), scoring::Difficulty::Normal);
    DG_CHECK_EQ(normal.preview.alcohol_max, expected_normal.alcohol_max);
    DG_CHECK_EQ(normal.preview.lp, expected_normal.lp);
    DG_CHECK_EQ(normal.preview.initial_hand_count, expected_normal.initial_hand_count);
    DG_CHECK_EQ(normal.preview.hand_limit, expected_normal.hand_limit);
    DG_CHECK_EQ(normal.preview.max_level, expected_normal.max_level);
    DG_CHECK_EQ(normal.gauge.current_level, 1);
    DG_CHECK(normal.gauge.next_xp > 0);

    const std::string common = "Root/PanelOverlay/WB_Common_Frame";
    expect_vis(rt, common + "/HeadingRoot", ui::Visibility::Visible);
    expect_text(rt, common + "/HeadingRoot/HeadingTextBlock", "Difficulty");
    expect_text(rt, common + "/HeadingRoot/HeadingSerifTextBlock", "");

    expect_text(rt, right + "/Card_Normal/Overlay_Root/CardContent/CardBody/Header/BandRoot/Text_Title",
                "[Straight]");
    expect_text(rt,
                right + "/Card_Normal/Overlay_Root/CardContent/CardBody/Text_Description",
                binder.resolve_key("SYS_SELECT_DIFFICULTY_01_TEXT"));
    expect_text(rt, right + "/Card_Hard/Overlay_Root/CardContent/CardBody/Header/BandRoot/Text_Title",
                "[Strong]");
    expect_text(rt, right + "/Card_Hard/Overlay_Root/CardContent/CardBody/Text_Description",
                binder.resolve_key("SYS_SELECT_DIFFICULTY_02_TEXT"));
    expect_vis(rt,
               right + "/Card_Normal/Overlay_Root/CardContent/CardBody/Header/CheckRoot/"
                      "CheckOverlay/Image_Check",
               ui::Visibility::Visible);
    expect_vis(rt,
               right + "/Card_Hard/Overlay_Root/CardContent/CardBody/Header/CheckRoot/"
                      "CheckOverlay/Image_Check",
               ui::Visibility::Collapsed);

    expect_text(rt, left + "/Row_AlcoholMax/Row_AlcoholMax_Size/Row_AlcoholMax_Box/Label_AlcoholMax",
                "Max Intoxication");
    expect_text(rt, left + "/Row_AlcoholMax/Row_AlcoholMax_Size/Row_AlcoholMax_Box/Text_AlcoholMax",
                std::to_string(expected_normal.alcohol_max));
    expect_text(rt, left + "/Row_LP/Row_LP_Size/Row_LP_Box/Label_LP",
                "Lives (number of candles)");
    expect_text(rt, left + "/Row_LP/Row_LP_Size/Row_LP_Box/Text_LP",
                std::to_string(expected_normal.lp));
    expect_text(rt,
                left + "/Row_InitialHandCount/Row_InitialHandCount_Size/"
                       "Row_InitialHandCount_Box/Label_InitialHandCount",
                "Starting Hand Size");
    expect_text(rt,
                left + "/Row_InitialHandCount/Row_InitialHandCount_Size/"
                       "Row_InitialHandCount_Box/Text_InitialHandCount",
                std::to_string(expected_normal.initial_hand_count));
    expect_text(rt,
                left + "/Row_HandLimit/Row_HandLimit_Size/Row_HandLimit_Box/Label_HandLimit",
                "Max Hand Size");
    expect_text(rt, left + "/Row_HandLimit/Row_HandLimit_Size/Row_HandLimit_Box/Text_HandLimit",
                std::to_string(expected_normal.hand_limit));

    const std::string gauge = left + "/WB_GameOver_Gauge";
    expect_text(rt, gauge + "/SizeBox_0/Overlay_Gauge/HorizontalBox_0/Text_CurrentXP",
                std::to_string(normal.gauge.display_xp));
    expect_text(rt, gauge + "/SizeBox_0/Overlay_Gauge/HorizontalBox_0/Text_NextXP",
                std::to_string(normal.gauge.next_xp));
    expect_text(rt, gauge + "/HorizontalBox_50/TextBlock_55", "LEVEL");
    expect_text(rt, gauge + "/HorizontalBox_50/Text_CurrentLevel",
                std::to_string(normal.gauge.current_level));
    expect_text(rt, gauge + "/HorizontalBox_50/Text_MaxLevel",
                std::to_string(normal.gauge.max_level));
    DG_CHECK_NEAR(rt.node_percent(rt.find_node(gauge + "/SizeBox_0/Overlay_Gauge/ProgressBar")),
                  normal.gauge.progress, 1e-6);

    expect_text(rt, left + "/WB_Coin/Money_text", std::to_string(normal.preview.coin));
    expect_vis(rt, left + "/WB_Coin/Overlay_0/Money_text_ChangeValue",
               ui::Visibility::Collapsed);
    expect_text(rt, "Root/PanelOverlay/Content/FooterOverlay/YesButton/NavButton/NavText",
                "Confirm");
    expect_text(rt, "Root/PanelOverlay/Content/FooterOverlay/NoButton/NavButton/NavText",
                "Back");

    const std::uint64_t normal_hash = render_and_log(rt, "WB_DifficultySelect normal");
    DG_CHECK(normal_hash != default_hash);
    DG_CHECK_EQ(normal_hash, 0x76DF9C3324E88FB7ULL);  // localized/promoted text snapshot (p88 sRGB color parse)
    DG_CHECK_EQ(normal_hash, 0x76DF9C3324E88FB7ULL);  // localized/promoted text snapshot (p88 sRGB color parse)
    DG_CHECK_EQ(normal_hash, 0x76DF9C3324E88FB7ULL);  // localized/promoted text snapshot (p88 sRGB color parse)
    DG_CHECK_EQ(normal_hash, 0x76DF9C3324E88FB7ULL);  // localized/promoted text snapshot (p88 sRGB color parse)
    DG_CHECK_EQ(normal_hash, 0x76DF9C3324E88FB7ULL);  // localized/promoted text snapshot (p88 sRGB color parse)
    DG_CHECK_EQ(normal_hash, 0x76DF9C3324E88FB7ULL);  // localized/promoted text snapshot (p88 sRGB color parse)

    // Independent runtime + binder produce the identical bound hash (determinism).
    ui::ScreenRuntime rt_again;
    DG_CHECK(load(rt_again, sui::screens::kDifficultySelect));
    sui::ScoringUiBinder binder_again(cat());
    const auto normal_again = sui::bind_difficulty_select(rt_again, binder_again, 0);
    DG_CHECK(normal_again.ok);
    DG_CHECK_EQ(normal_again.bind.bound, normal.bind.bound);
    DG_CHECK_EQ(render_hash(rt_again), normal_hash);

    // Hard selected via card click on the same runtime.
    const auto hard = sui::bind_difficulty_card(rt, binder, 1);
    DG_CHECK(hard.ok);
    DG_CHECK_EQ(hard.bind.missing, 0);
    DG_CHECK(hard.difficulty == scoring::Difficulty::Hard);
    DG_CHECK_EQ(hard.selected_card, 1);
    const scoring::DifficultyPreview expected_hard =
        scoring::preview_difficulty(scoring::default_catalog(), scoring::Difficulty::Hard);
    DG_CHECK_EQ(hard.preview.max_level, expected_hard.max_level);
    DG_CHECK_EQ(hard.preview.alcohol_max, expected_hard.alcohol_max);
    DG_CHECK_EQ(hard.preview.lp, expected_hard.lp);
    expect_text(rt, right + "/Card_Normal/Overlay_Root/CardContent/CardBody/Header/BandRoot/Text_Title",
                "[Straight]");
    expect_vis(rt,
               right + "/Card_Normal/Overlay_Root/CardContent/CardBody/Header/CheckRoot/"
                      "CheckOverlay/Image_Check",
               ui::Visibility::Collapsed);
    expect_vis(rt,
               right + "/Card_Hard/Overlay_Root/CardContent/CardBody/Header/CheckRoot/"
                      "CheckOverlay/Image_Check",
               ui::Visibility::Visible);
    expect_text(rt, left + "/Row_AlcoholMax/Row_AlcoholMax_Size/Row_AlcoholMax_Box/Text_AlcoholMax",
                std::to_string(expected_hard.alcohol_max));
    expect_text(rt, gauge + "/SizeBox_0/Overlay_Gauge/HorizontalBox_0/Text_CurrentXP",
                std::to_string(hard.gauge.display_xp));
    expect_text(rt, gauge + "/HorizontalBox_50/Text_MaxLevel",
                std::to_string(hard.gauge.max_level));
    const std::uint64_t hard_hash = render_and_log(rt, "WB_DifficultySelect hard");
    DG_CHECK(hard_hash != normal_hash);
    DG_CHECK_EQ(hard_hash, 0x1B017EC28212A7C3ULL);  // localized/promoted text snapshot (p88 sRGB color parse)
    DG_CHECK_EQ(hard_hash, 0x1B017EC28212A7C3ULL);  // localized/promoted text snapshot (p88 sRGB color parse)
    DG_CHECK_EQ(hard_hash, 0x1B017EC28212A7C3ULL);  // localized/promoted text snapshot (p88 sRGB color parse)
    DG_CHECK_EQ(hard_hash, 0x1B017EC28212A7C3ULL);  // localized/promoted text snapshot (p88 sRGB color parse)
    DG_CHECK_EQ(hard_hash, 0x1B017EC28212A7C3ULL);  // localized/promoted text snapshot (p88 sRGB color parse)
    DG_CHECK_EQ(hard_hash, 0x1B017EC28212A7C3ULL);  // localized/promoted text snapshot (p88 sRGB color parse)

    // Raw enum value Hard (1) via bind_difficulty_select matches card selection.
    const auto hard_direct = sui::bind_difficulty_select(rt, binder, 1);
    DG_CHECK(hard_direct.ok);
    DG_CHECK(hard_direct.difficulty == scoring::Difficulty::Hard);
    DG_CHECK_EQ(render_hash(rt), hard_hash);

    // Invalid raw difficulty and card index fall back to Normal via g02 (U06).
    const auto fallback_raw = sui::bind_difficulty_select(rt, binder, 9);
    DG_CHECK(fallback_raw.ok);
    DG_CHECK(fallback_raw.difficulty == scoring::Difficulty::Normal);
    const auto fallback_card = sui::bind_difficulty_card(rt, binder, 7);
    DG_CHECK(fallback_card.ok);
    DG_CHECK(fallback_card.difficulty == scoring::Difficulty::Normal);
    DG_CHECK_EQ(render_hash(rt), normal_hash);
}

DG_TEST(difficulty_select_preview_hook_and_language)
{
    ui::ScreenRuntime rt;
    DG_CHECK(load(rt, sui::screens::kDifficultySelect));
    sui::ScoringUiBinder binder(cat());

    scoring::ScoringHooks hooks;
    hooks.difficulty_preview = [](scoring::Difficulty d, const scoring::ScoringCatalog& c) {
        scoring::DifficultyPreview p;
        p.difficulty = d;
        p.level = 1;
        p.max_level = 7;
        p.effective_total_xp = 12;
        p.coin = 345;
        p.alcohol_max = 77;
        p.lp = 8;
        p.initial_hand_count = 5;
        p.hand_limit = 11;
        p.resolved = true;
        (void)c;
        return p;
    };
    const auto res = sui::bind_difficulty_select(rt, binder, 0, hooks);
    DG_CHECK(res.ok);
    DG_CHECK(res.preview.resolved);
    DG_CHECK_EQ(res.preview.coin, 345);
    const std::string left = "Root/PanelOverlay/Content/Body/LeftPanel";
    expect_text(rt, left + "/Row_AlcoholMax/Row_AlcoholMax_Size/Row_AlcoholMax_Box/Text_AlcoholMax",
                "77");
    expect_text(rt, left + "/Row_LP/Row_LP_Size/Row_LP_Box/Text_LP", "8");
    expect_text(rt,
                left + "/Row_InitialHandCount/Row_InitialHandCount_Size/"
                       "Row_InitialHandCount_Box/Text_InitialHandCount",
                "5");
    expect_text(rt, left + "/Row_HandLimit/Row_HandLimit_Size/Row_HandLimit_Box/Text_HandLimit",
                "11");
    expect_text(rt, left + "/WB_Coin/Money_text", "345");
    // GrowthGauge for the preview uses effective_total_xp=12 and level 1.
    expect_text(rt, left + "/WB_GameOver_Gauge/HorizontalBox_50/Text_MaxLevel",
                std::to_string(res.gauge.max_level));
    DG_CHECK_EQ(res.gauge.target_total_xp, 12);
    expect_text(rt, left + "/WB_GameOver_Gauge/SizeBox_0/Overlay_Gauge/HorizontalBox_0/Text_CurrentXP",
                std::to_string(res.gauge.display_xp));

    // Japanese resolution through the WidgetCatalog UI table.
    ui::ScreenRuntime rt_ja;
    DG_CHECK(load(rt_ja, sui::screens::kDifficultySelect, "ja"));
    sui::ScoringUiBinder binder_ja(cat(), "ja");
    const auto ja = sui::bind_difficulty_select(rt_ja, binder_ja, 1);
    DG_CHECK(ja.ok);
    const std::string ja_title = cat().localization().resolve("UI", "SYS_SELECT_DIFFICULTY_02_TITLE",
                                                               "ja");
    const std::string ja_desc = cat().localization().resolve("UI", "SYS_SELECT_DIFFICULTY_02_TEXT",
                                                              "ja");
    DG_CHECK(!ja_title.empty());
    DG_CHECK(!ja_desc.empty());
    DG_CHECK(ja_title != "[Strong]");
    const std::string right = "Root/PanelOverlay/Content/Body/RightPanel";
    expect_text(rt_ja,
                right + "/Card_Hard/Overlay_Root/CardContent/CardBody/Header/BandRoot/Text_Title",
                ja_title);
    expect_text(rt_ja,
                right + "/Card_Hard/Overlay_Root/CardContent/CardBody/Text_Description", ja_desc);
    const std::string ja_confirm = cat().localization().resolve("UI", "SYS_05BTN_SET_051", "ja");
    DG_CHECK(!ja_confirm.empty());
    expect_text(rt_ja, "Root/PanelOverlay/Content/FooterOverlay/YesButton/NavButton/NavText",
                ja_confirm);
}

DG_TEST(game_over_growth_and_choice)
{
    ui::ScreenRuntime rt;
    ui::ScreenRuntime choice_rt;
    DG_CHECK(load(rt, sui::screens::kGameOver));
    DG_CHECK(load(choice_rt, sui::screens::kChoice));
    const std::uint64_t default_hash = render_and_log(rt, "WB_GameOver default");
    DG_CHECK_EQ(default_hash, 0x04BCE636A528BF12ULL);  // localized via combined table (p88 sRGB color parse)
    DG_CHECK_EQ(default_hash, 0x04BCE636A528BF12ULL);  // localized via combined table (p88 sRGB color parse)
    DG_CHECK_EQ(default_hash, 0x04BCE636A528BF12ULL);  // localized via combined table (p88 sRGB color parse)
    DG_CHECK_EQ(default_hash, 0x04BCE636A528BF12ULL);  // localized via combined table (p88 sRGB color parse)
    DG_CHECK_EQ(default_hash, 0x04BCE636A528BF12ULL);  // localized via combined table (p88 sRGB color parse)
    DG_CHECK_EQ(default_hash, 0x04BCE636A528BF12ULL);  // localized via combined table (p88 sRGB color parse)
    sui::ScoringUiBinder binder(cat());

    scoring::GrowthTransitionInput input;
    input.difficulty = scoring::Difficulty::Normal;
    input.total_xp_before = 0;
    input.player_level_before = 1;
    input.run_alcohol_consumed = 40;  // crosses Normal level 1 -> 2 (needs 30 XP)
    const scoring::GrowthTransitionResult expected =
        scoring::simulate_growth_transition(scoring::default_catalog(), input);
    DG_CHECK(expected.ok);
    DG_CHECK(!expected.level_up_diffs.empty());
    DG_CHECK_EQ(expected.gauge_after.current_level, 2);

    const auto res = sui::bind_game_over(rt, nullptr, cat(), binder, input);
    DG_CHECK(res.ok);
    DG_CHECK(res.transition.ok);
    DG_CHECK_EQ(res.bind.missing, 0);
    DG_CHECK(res.bind.bound > 0);
    DG_CHECK_EQ(res.bind.events.size(), res.transition.events.size());
    DG_CHECK_EQ(res.transition.ticks_executed, expected.ticks_executed);
    DG_CHECK_EQ(res.transition.gauge_after.current_level,
                expected.gauge_after.current_level);
    DG_CHECK_EQ(res.transition.gauge_after.display_xp, expected.gauge_after.display_xp);
    DG_CHECK_EQ(res.transition.gauge_after.next_xp, expected.gauge_after.next_xp);
    DG_CHECK_NEAR(res.transition.gauge_after.progress, expected.gauge_after.progress, 1e-9);
    DG_CHECK_EQ(res.status_rows, static_cast<int>(expected.status_items.size()));
    DG_CHECK_EQ(res.status_rows, 4);

    const scoring::GaugeTextState& g = expected.gauge_after;
    const std::string gauge = "CanvasPanel_19/VerticalBox_67/WB_GameOver_Gauge";
    expect_text(rt, gauge + "/SizeBox_0/Overlay_Gauge/HorizontalBox_0/Text_CurrentXP",
                std::to_string(g.display_xp));
    expect_text(rt, gauge + "/SizeBox_0/Overlay_Gauge/HorizontalBox_0/Text_NextXP",
                std::to_string(g.next_xp));
    expect_text(rt, gauge + "/HorizontalBox_50/TextBlock_55", "LEVEL");
    expect_text(rt, gauge + "/HorizontalBox_50/Text_CurrentLevel",
                std::to_string(g.current_level));
    expect_text(rt, gauge + "/HorizontalBox_50/Text_MaxLevel", std::to_string(g.max_level));
    DG_CHECK_NEAR(rt.node_percent(rt.find_node(gauge + "/SizeBox_0/Overlay_Gauge/ProgressBar")),
                  g.progress, 1e-6);
    expect_vis(rt, "CanvasPanel_19/VerticalBox_67", ui::Visibility::Visible);
    expect_vis(rt, "CanvasPanel_19/SkipButton", ui::Visibility::Visible);
    expect_text(rt, "CanvasPanel_19/SkipButton/SkipButton/LabelText", "Skip");

    const std::string parent = "CanvasPanel_19/VerticalBox_67/VerticalBox_StatusUpRoot";
    bool any_arrow_visible = false;
    for (std::size_t i = 0; i < expected.status_items.size(); ++i) {
        const scoring::StatusUpItem& item = expected.status_items[i];
        const std::string row = parent + "/Row_" + std::to_string(i);
        std::string category_text = binder.resolve_key(item.category);
        if (category_text.empty()) {
            category_text = item.category;
        }
        expect_text(rt, row + "/HorizontalBox_22/Text_Category", category_text);
        expect_text(rt, row + "/HorizontalBox_22/SizeBox_1/Overlay_0/Text_Old",
                    std::to_string(item.old_value));
        expect_text(rt, row + "/HorizontalBox_22/SizeBox_1/Overlay_0/Text_New",
                    std::to_string(item.new_value));
        expect_vis(rt, row + "/HorizontalBox_22/SizeBox_1/Overlay_0/Image_Arrow",
                   item.arrow_visible ? ui::Visibility::Visible : ui::Visibility::Hidden);
        expect_vis(rt, row + "/HorizontalBox_22/SizeBox_1/Overlay_0/Text_New",
                   item.new_visible ? ui::Visibility::Visible : ui::Visibility::Hidden);
        any_arrow_visible = any_arrow_visible || item.arrow_visible;
    }
    DG_CHECK(any_arrow_visible);
    DG_CHECK(rt.find_node(parent + "/Row_0/HorizontalBox_22/Text_Category") >= 0);

    const std::uint64_t bound_hash = render_and_log(rt, "WB_GameOver level-up");
    DG_CHECK(bound_hash != default_hash);
    DG_CHECK_EQ(bound_hash, 0x37A2943C9B9DD52CULL);
    DG_CHECK_EQ(bound_hash, 0x37A2943C9B9DD52CULL);
    DG_CHECK_EQ(bound_hash, 0x37A2943C9B9DD52CULL);
    DG_CHECK_EQ(bound_hash, 0x37A2943C9B9DD52CULL);
    DG_CHECK_EQ(bound_hash, 0x37A2943C9B9DD52CULL);
    DG_CHECK_EQ(bound_hash, 0x37A2943C9B9DD52CULL);
    // Re-binding replaces the status rows instead of appending duplicates.
    const int nodes_after_first = rt.node_count();
    const auto again = sui::bind_game_over(rt, nullptr, cat(), binder, input);
    DG_CHECK(again.ok);
    DG_CHECK_EQ(rt.node_count(), nodes_after_first);
    DG_CHECK_EQ(again.status_rows, res.status_rows);
    DG_CHECK_EQ(render_hash(rt), bound_hash);

    // Choice dialog (WB_Choise) skipped on the first call, now bound directly.
    DG_CHECK(choice_rt.find_node(
                 "CanvasPanel_12/Root_Hand_Left/Root_Hand_Left_text/WidgetSwitcher_Text_Left/"
                 "TextBox_Left") >= 0);
    expect_text(choice_rt,
                "CanvasPanel_12/Root_Hand_Left/Root_Hand_Left_text/WidgetSwitcher_Text_Left/"
                "TextBox_Left",
                "XXXXXXXX");  // untouched before bind
    const auto again_with_choice = sui::bind_game_over(rt, &choice_rt, cat(), binder, input);
    DG_CHECK(again_with_choice.ok);
    const std::string left_base = "CanvasPanel_12/Root_Hand_Left/Root_Hand_Left_text";
    const std::string right_base = "CanvasPanel_12/Root_Hand_Right/Root_Hand_text_Right";
    const std::string left_sw = left_base + "/WidgetSwitcher_Text_Left";
    const std::string right_sw = right_base + "/WidgetSwitcher_Text_Right";
    // p07 U16: WB_GameOver constructs WB_Choise with UseMoney=false, so both
    // switchers select the plain branch (index 0).
    DG_CHECK(!choice_rt.is_arranged(choice_rt.find_node(left_sw + "/Overlay_165")));
    DG_CHECK(choice_rt.is_arranged(choice_rt.find_node(left_sw + "/TextBox_Left")));
    DG_CHECK(!choice_rt.is_arranged(choice_rt.find_node(right_sw + "/Overlay_UseCoin_Right")));
    DG_CHECK(choice_rt.is_arranged(choice_rt.find_node(right_sw + "/FitSize_Right")));
    expect_text(choice_rt, left_sw + "/TextBox_Left", "Title Screen");
    expect_text(choice_rt,
                left_sw + "/Overlay_165/SizeBox_0/VerticalBox_0/FitScale_UseCoin_Left/"
                          "TextBox_UseCoin_Left_00",
                "Title Screen");
    expect_text(choice_rt,
                left_sw + "/Overlay_165/SizeBox_0/VerticalBox_0/HorizontalBox_0/"
                          "TextBox_UseCoin_Left_01",
                "10");
    expect_text(choice_rt, right_sw + "/FitSize_Right/FitScale_Right/TextBox_Right",
                "New Game");
    expect_text(choice_rt,
                right_sw + "/Overlay_UseCoin_Right/SizeBox_UseCoin_Right/VerticalBox_UseCoin_Right/"
                           "TextBox_UseCoin_Right_00",
                "New Game");
    expect_text(choice_rt,
                right_sw + "/Overlay_UseCoin_Right/SizeBox_UseCoin_Right/VerticalBox_UseCoin_Right/"
                           "HorizontalBox_UseCoin_Right/TextBox_UseCoin_Right_01",
                "10");
    const std::uint64_t choice_hash = render_and_log(choice_rt, "WB_Choise bound");
    DG_CHECK_EQ(choice_hash, 0xB86DF629CE09F365ULL);
    DG_CHECK(!res.transition.choice.use_money);
    DG_CHECK(res.transition.choice.retry_text_resolved);
    // Determinism: fresh runtimes + binders repeat the exact hashes.
    ui::ScreenRuntime rt2;
    ui::ScreenRuntime choice2;
    DG_CHECK(load(rt2, sui::screens::kGameOver));
    DG_CHECK(load(choice2, sui::screens::kChoice));
    sui::ScoringUiBinder binder2(cat());
    const auto res2 = sui::bind_game_over(rt2, &choice2, cat(), binder2, input);
    DG_CHECK(res2.ok);
    DG_CHECK_EQ(render_hash(rt2), bound_hash);
    DG_CHECK_EQ(render_hash(choice2), choice_hash);

    // Retry override key + g02 hook forwarding.
    scoring::GrowthTransitionInput retry_input = input;
    retry_input.total_xp_before = 0;
    retry_input.run_alcohol_consumed = 5;
    retry_input.retry_text_override_key = "SYS_05BTN_END_020";
    const auto retry = sui::bind_game_over(rt, &choice_rt, cat(), binder, retry_input);
    DG_CHECK(retry.ok);
    DG_CHECK_EQ(retry.transition.choice.right_text_key, std::string("SYS_05BTN_END_020"));
    expect_text(choice_rt, right_sw + "/FitSize_Right/FitScale_Right/TextBox_Right", "Continue");
    expect_text(choice_rt, left_sw + "/TextBox_Left", "Title Screen");

    // Manual ChoiceDialogModel: use_money=false -> switcher 0 and custom coin cost.
    scoring::ChoiceDialogModel manual;
    manual.left_text_key = "SYS_05BTN_END_010";
    manual.left_text_en = "Retry";
    manual.right_text_key = "SYS_05BTN_TTL_000";
    manual.right_text_en = "New Game";
    manual.use_money = false;
    sui::BindingReport choice_report;
    DG_CHECK(sui::bind_choice_dialog(choice_rt, binder, manual, 25, &choice_report));
    DG_CHECK(choice_report.ok());
    DG_CHECK(choice_report.bound > 0);
    DG_CHECK(choice_rt.is_arranged(choice_rt.find_node(left_sw + "/TextBox_Left")));
    DG_CHECK(!choice_rt.is_arranged(choice_rt.find_node(left_sw + "/Overlay_165")));
    DG_CHECK(choice_rt.is_arranged(choice_rt.find_node(right_sw + "/FitSize_Right")));
    DG_CHECK(!choice_rt.is_arranged(choice_rt.find_node(right_sw + "/Overlay_UseCoin_Right")));
    expect_text(choice_rt, left_sw + "/TextBox_Left", "Retry");
    expect_text(choice_rt,
                left_sw + "/Overlay_165/SizeBox_0/VerticalBox_0/HorizontalBox_0/"
                          "TextBox_UseCoin_Left_01",
                "25");
    // The game-over choice model keeps UseMoney=false (p07 U16): binding it
    // again stays on the plain branch (index 0) and keeps the retry override.
    DG_CHECK(!retry.transition.choice.use_money);
    DG_CHECK(sui::bind_choice_dialog(choice_rt, binder, retry.transition.choice, 10));
    DG_CHECK(choice_rt.is_arranged(choice_rt.find_node(left_sw + "/TextBox_Left")));
    DG_CHECK(!choice_rt.is_arranged(choice_rt.find_node(left_sw + "/Overlay_165")));
    DG_CHECK(choice_rt.is_arranged(choice_rt.find_node(right_sw + "/FitSize_Right")));
    DG_CHECK(!choice_rt.is_arranged(choice_rt.find_node(right_sw + "/Overlay_UseCoin_Right")));
    expect_text(choice_rt, right_sw + "/FitSize_Right/FitScale_Right/TextBox_Right", "Continue");
}

DG_TEST(game_over_challenge_only_and_status_row_hidden_rule)
{
    ui::ScreenRuntime rt;
    ui::ScreenRuntime choice_rt;
    DG_CHECK(load(rt, sui::screens::kGameOver));
    DG_CHECK(load(choice_rt, sui::screens::kChoice));
    sui::ScoringUiBinder binder(cat());

    scoring::GrowthTransitionInput input;
    input.run_alcohol_consumed = 0;
    input.challenge_choice_only = true;
    const auto res = sui::bind_game_over(rt, &choice_rt, cat(), binder, input);
    DG_CHECK(res.ok);
    DG_CHECK(res.transition.layout.challenge_choice_only);
    DG_CHECK(res.transition.layout.growth_controls_hidden);
    DG_CHECK(!res.transition.layout.skip_button_available);
    expect_vis(rt, "CanvasPanel_19/VerticalBox_67", ui::Visibility::Collapsed);
    expect_vis(rt, "CanvasPanel_19/SkipButton", ui::Visibility::Collapsed);
    const std::uint64_t challenge_hash = render_and_log(rt, "WB_GameOver challenge-only");
    DG_CHECK_EQ(challenge_hash, 0x7CBDE09BE6452925ULL);

    // Equal old/new status row hides arrow and new value (WB_GameOver_StatusUp BP).
    const std::vector<scoring::StatusUpItem> items = {
        {"LP", 5, 5, false, false},
        {"SYS_05BTN_MNU_020", 2, 4, true, true},
    };
    sui::BindingReport report;
    const int rows = sui::bind_status_rows(rt, cat(), binder, items, &report);
    DG_CHECK_EQ(rows, 2);
    DG_CHECK(report.ok());
    const std::string parent = "CanvasPanel_19/VerticalBox_67/VerticalBox_StatusUpRoot";
    expect_text(rt, parent + "/Row_0/HorizontalBox_22/Text_Category", "LP");
    expect_text(rt, parent + "/Row_0/HorizontalBox_22/SizeBox_1/Overlay_0/Text_Old", "5");
    expect_text(rt, parent + "/Row_0/HorizontalBox_22/SizeBox_1/Overlay_0/Text_New", "5");
    expect_vis(rt, parent + "/Row_0/HorizontalBox_22/SizeBox_1/Overlay_0/Image_Arrow",
               ui::Visibility::Hidden);
    expect_vis(rt, parent + "/Row_0/HorizontalBox_22/SizeBox_1/Overlay_0/Text_New",
               ui::Visibility::Hidden);
    expect_text(rt, parent + "/Row_1/HorizontalBox_22/Text_Category", "Max Intoxication");
    expect_text(rt, parent + "/Row_1/HorizontalBox_22/SizeBox_1/Overlay_0/Text_Old", "2");
    expect_text(rt, parent + "/Row_1/HorizontalBox_22/SizeBox_1/Overlay_0/Text_New", "4");
    expect_vis(rt, parent + "/Row_1/HorizontalBox_22/SizeBox_1/Overlay_0/Image_Arrow",
               ui::Visibility::Visible);
    expect_vis(rt, parent + "/Row_1/HorizontalBox_22/SizeBox_1/Overlay_0/Text_New",
               ui::Visibility::Visible);
}

DG_TEST(ending_bindings_normal_full_and_invalid)
{
    ui::ScreenRuntime rt;
    DG_CHECK(load(rt, sui::screens::kEnding));
    const std::uint64_t default_hash = render_and_log(rt, "WB_Ending default");
    DG_CHECK_EQ(default_hash, 0xA3FF80C9020C4E59ULL);  // promoted HeadingText visible (p88 sRGB color parse)
    DG_CHECK_EQ(default_hash, 0xA3FF80C9020C4E59ULL);  // promoted HeadingText visible (p88 sRGB color parse)
    DG_CHECK_EQ(default_hash, 0xA3FF80C9020C4E59ULL);  // promoted HeadingText visible (p88 sRGB color parse)
    DG_CHECK_EQ(default_hash, 0xA3FF80C9020C4E59ULL);  // promoted HeadingText visible (p88 sRGB color parse)
    DG_CHECK_EQ(default_hash, 0xA3FF80C9020C4E59ULL);  // promoted HeadingText visible (p88 sRGB color parse)
    DG_CHECK_EQ(default_hash, 0xA3FF80C9020C4E59ULL);  // promoted HeadingText visible (p88 sRGB color parse)
    sui::ScoringUiBinder binder(cat());

    const auto e1 = sui::bind_ending(rt, binder, 1);
    DG_CHECK(e1.ok);
    DG_CHECK_EQ(e1.bind.missing, 0);
    DG_CHECK(e1.presentation.ending != nullptr);
    DG_CHECK(e1.presentation.growth_command_none);
    DG_CHECK(!e1.presentation.show_growth_screen);
    DG_CHECK_EQ(e1.name_text, std::string("PERDITION"));
    DG_CHECK_EQ(e1.heading_text, std::string("BAD END"));
    DG_CHECK_EQ(e1.voice_text, std::string("Now we're together forever, aren't we?"));
    expect_text(rt, "RootCanvas/NameText", "PERDITION");
    expect_vis(rt, "RootCanvas/CommonFrame/HeadingRoot", ui::Visibility::Visible);
    expect_text(rt, "RootCanvas/CommonFrame/HeadingRoot/HeadingTextBlock", "BAD END");
    expect_text(rt, "RootCanvas/CommonFrame/HeadingRoot/HeadingSerifTextBlock",
                "Now we're together forever, aren't we?");
    expect_text(rt, "RootCanvas/FullVoiceText", "Now we're together forever, aren't we?");
    expect_vis(rt, "RootCanvas/NameText", ui::Visibility::Visible);
    expect_vis(rt, "RootCanvas/PictureSizeBox", ui::Visibility::Visible);
    expect_vis(rt, "RootCanvas/FullPictureScaleBox", ui::Visibility::Collapsed);
    expect_vis(rt, "RootCanvas/FullVoiceBand", ui::Visibility::Collapsed);
    expect_vis(rt, "RootCanvas/FullVoiceText", ui::Visibility::Collapsed);
    expect_vis(rt, "RootCanvas/FullNameBand", ui::Visibility::Collapsed);
    const std::uint64_t e1_hash = render_and_log(rt, "WB_Ending ending 1 normal");
    DG_CHECK(e1_hash != default_hash);
    DG_CHECK_EQ(e1_hash, 0xBD1E110B81C56779ULL);

    // Ending 2: growth retry follow-up, Normal layout still.
    const auto e2 = sui::bind_ending(rt, binder, 2);
    DG_CHECK(e2.ok);
    DG_CHECK(e2.presentation.show_growth_screen);
    DG_CHECK_EQ(e2.presentation.growth_retry_text_key, std::string("SYS_05BTN_END_020"));
    DG_CHECK(!e2.presentation.growth_left_only);
    expect_vis(rt, "RootCanvas/PictureSizeBox", ui::Visibility::Visible);
    expect_vis(rt, "RootCanvas/FullPictureScaleBox", ui::Visibility::Collapsed);
    DG_CHECK(!e2.name_text.empty());
    DG_CHECK(e2.name_text != "PERDITION");

    // Ending 10: Full layout shows full-screen picture + bands, hides normal picture.
    const auto e10 = sui::bind_ending(rt, binder, 10);
    DG_CHECK(e10.ok);
    DG_CHECK(e10.presentation.ending != nullptr);
    DG_CHECK(e10.presentation.ending->layout == scoring::EndingLayout::Full);
    DG_CHECK_EQ(e10.name_text, std::string("PARADISE LOST"));
    expect_text(rt, "RootCanvas/NameText", "PARADISE LOST");
    expect_vis(rt, "RootCanvas/PictureSizeBox", ui::Visibility::Collapsed);
    expect_vis(rt, "RootCanvas/FullPictureScaleBox", ui::Visibility::Visible);
    expect_vis(rt, "RootCanvas/FullVoiceBand", ui::Visibility::Visible);
    expect_vis(rt, "RootCanvas/FullVoiceText", ui::Visibility::Visible);
    expect_vis(rt, "RootCanvas/FullNameBand", ui::Visibility::Visible);
    expect_text(rt, "RootCanvas/FullVoiceText", e10.voice_text);
    const std::uint64_t e10_hash = render_and_log(rt, "WB_Ending ending 10 full");
    DG_CHECK(e10_hash != e1_hash);
    DG_CHECK_EQ(e10_hash, 0x57539A0495AF1555ULL);

    // Ending 11: challenge ending flag comes from g02, layout Full.
    const auto e11 = sui::bind_ending(rt, binder, 11);
    DG_CHECK(e11.ok);
    DG_CHECK(e11.presentation.ending != nullptr);
    DG_CHECK(e11.presentation.ending->is_challenge_ending);
    DG_CHECK(e11.presentation.ending->layout == scoring::EndingLayout::Full);
    DG_CHECK_EQ(e11.name_text, std::string("A TOAST TO HELL"));

    // Independent runtime repeats ending 10's hash.
    ui::ScreenRuntime rt2;
    DG_CHECK(load(rt2, sui::screens::kEnding));
    const auto e10_again = sui::bind_ending(rt2, binder, 10);
    DG_CHECK(e10_again.ok);
    DG_CHECK_EQ(render_hash(rt2), e10_hash);

    // Invalid ending id: g02 reports no ending; adapter reports the missing node.
    const auto bad = sui::bind_ending(rt, binder, 0);
    DG_CHECK(!bad.ok);
    DG_CHECK(bad.presentation.ending == nullptr);
    DG_CHECK_EQ(bad.bind.missing, 1);
    DG_CHECK_EQ(bad.bind.bound, 0);
    DG_CHECK_EQ(bad.bind.missing_paths.size(), std::size_t(1));

    // Japanese voice line comes from the auto-loaded EndingCall table.
    ui::ScreenRuntime rt_ja;
    DG_CHECK(load(rt_ja, sui::screens::kEnding, "ja"));
    sui::ScoringUiBinder binder_ja(cat(), "ja");
    DG_CHECK(binder_ja.ending_table_loaded());
    DG_CHECK(binder_ja.resolve_key("END_000_VOICE") == "「これで永遠に一緒だね？」");
    const auto ja = sui::bind_ending(rt_ja, binder_ja, 1);
    DG_CHECK(ja.ok);
    DG_CHECK_EQ(ja.voice_text, std::string("「これで永遠に一緒だね？」"));
    expect_text(rt_ja, "RootCanvas/CommonFrame/HeadingRoot/HeadingSerifTextBlock",
                "「これで永遠に一緒だね？」");
    expect_text(rt_ja, "RootCanvas/FullVoiceText", "「これで永遠に一緒だね？」");
}

DG_TEST(deck_bonus_bindings_and_u09_hook)
{
    ui::ScreenRuntime rt;
    DG_CHECK(load(rt, sui::screens::kDeckBonus));
    const std::uint64_t default_hash = render_and_log(rt, "WB_MainGame_DrinkDeckBonus default");
    DG_CHECK_EQ(default_hash, 0xA1E7283B9386BCDFULL);
    sui::ScoringUiBinder binder(cat());
    const std::string base = "CanvasPanel_54/Overlay_85/VerticalBox_26";

    scoring::DeckBonusInputs inputs;
    inputs.sum_alcohol = 10;
    inputs.special_drink_count = 2;
    inputs.same_alcohol_count = 3;
    const scoring::DeckBonusDisplay expected =
        scoring::build_deck_bonus_display(inputs, scoring::ScoringHooks{});
    DG_CHECK_EQ(expected.basic_count, 10);
    DG_CHECK_EQ(expected.special_count, 10);
    DG_CHECK_EQ(expected.type_bonus_text, std::string("x 2"));

    const auto res = sui::bind_deck_bonus(rt, binder, inputs);
    DG_CHECK(res.ok);
    DG_CHECK_EQ(res.bind.missing, 0);
    // U09 recovered natively: CalcDrinkDeckBonus(sub=10, special=2, same=3):
    // base = 10 + 5*2 = 20; same==3 doubles -> 40 -> "+40".
    DG_CHECK(res.display.bonus_resolved);
    DG_CHECK_EQ(res.display.bonus_result, 40);
    DG_CHECK_EQ(res.display.bonus_text, std::string("+40"));
    expect_text(rt, base + "/Overlay_0/Text_Heading", "Challenge Bonus");
    expect_text(rt, base + "/HorizontalBox_57/VerticalBox_74/TextBlock_Basic", expected.basic_line);
    expect_text(rt, base + "/HorizontalBox_57/VerticalBox_74/TextBlock_Special",
                expected.special_line);
    expect_text(rt, base + "/HorizontalBox_57/VerticalBox/TextBlock_SameAlcohol",
                expected.same_alcohol_line);
    DG_CHECK_EQ(rt.node_text(rt.find_node(base + "/HorizontalBox_57/VerticalBox_74/TextBlock_Basic")),
                std::string("Base Score : 10"));
    DG_CHECK_EQ(
        rt.node_text(rt.find_node(base + "/HorizontalBox_57/VerticalBox/TextBlock_SameAlcohol")),
        std::string("Type Bonus : x 2"));
    // U09: recovered MakeSignedNumberText overwrites the CDO "+28" placeholder
    // and the coin row is Visible.
    expect_vis(rt, base + "/HorizontalBox_57/HorizontalBox_59", ui::Visibility::Visible);
    expect_text(rt, base + "/HorizontalBox_57/HorizontalBox_59/TextBlock_CoinBonus", "+40");
    const std::uint64_t recovered_hash =
        render_and_log(rt, "WB_MainGame_DrinkDeckBonus recovered U09");
    DG_CHECK(recovered_hash != default_hash);
    DG_CHECK_EQ(recovered_hash, 0x18114F743A6A1932ULL);

    // Hook resolves U09 OutBonusResult -> row visible with formatted signed text.
    scoring::ScoringHooks hooks;
    hooks.deck_bonus_result = [](const scoring::DeckBonusInputs& in) {
        return in.sum_alcohol + 18;
    };
    const auto resolved = sui::bind_deck_bonus(rt, binder, inputs, hooks);
    DG_CHECK(resolved.ok);
    DG_CHECK(resolved.display.bonus_resolved);
    DG_CHECK_EQ(resolved.display.bonus_result, 28);
    expect_vis(rt, base + "/HorizontalBox_57/HorizontalBox_59", ui::Visibility::Visible);
    expect_text(rt, base + "/HorizontalBox_57/HorizontalBox_59/TextBlock_CoinBonus", "+28");
    const std::uint64_t resolved_hash = render_and_log(rt, "WB_MainGame_DrinkDeckBonus U09");
    DG_CHECK(resolved_hash != recovered_hash);
    DG_CHECK_EQ(resolved_hash, 0x4D0535A7AD10FA95ULL);

    // Hook precedence: deck_bonus_result keeps returning the hook value; a
    // format_signed_number hook changes only the bonus text.
    scoring::ScoringHooks alt;
    alt.deck_bonus_result = hooks.deck_bonus_result;
    alt.format_signed_number = [](int value) { return "BONUS=" + std::to_string(value); };
    const auto formatted = sui::bind_deck_bonus(rt, binder, inputs, alt);
    DG_CHECK(formatted.ok);
    expect_text(rt, base + "/HorizontalBox_57/HorizontalBox_59/TextBlock_CoinBonus", "BONUS=28");

    // Format-only hook over the recovered bonus value (40).
    scoring::ScoringHooks format_only;
    format_only.format_signed_number = [](int value) { return "BONUS=" + std::to_string(value); };
    const auto formatted_recovered = sui::bind_deck_bonus(rt, binder, inputs, format_only);
    DG_CHECK(formatted_recovered.ok);
    DG_CHECK_EQ(formatted_recovered.display.bonus_result, 40);
    expect_text(rt, base + "/HorizontalBox_57/HorizontalBox_59/TextBlock_CoinBonus", "BONUS=40");

    // Type bonus thresholds from g02: 0/1 -> "0", 2 -> "x 1.5", 3 -> "x 2".
    scoring::DeckBonusInputs two = inputs;
    two.same_alcohol_count = 2;
    const auto res_two = sui::bind_deck_bonus(rt, binder, two);
    DG_CHECK(res_two.ok);
    expect_text(rt, base + "/HorizontalBox_57/VerticalBox/TextBlock_SameAlcohol",
                "Type Bonus : x 1.5");
    scoring::DeckBonusInputs one = inputs;
    one.same_alcohol_count = 1;
    const auto res_one = sui::bind_deck_bonus(rt, binder, one);
    DG_CHECK(res_one.ok);
    expect_text(rt, base + "/HorizontalBox_57/VerticalBox/TextBlock_SameAlcohol",
                "Type Bonus : 0");
}

DG_TEST(coin_widget_and_animator_flow)
{
    ui::ScreenRuntime rt;
    DG_CHECK(load(rt, sui::screens::kCoin));
    const std::uint64_t default_hash = render_and_log(rt, "WB_Coin default");
    DG_CHECK_EQ(default_hash, 0xCEE2DCB53837773DULL);
    sui::ScoringUiBinder binder(cat());
    (void)binder;

    const auto gain = sui::bind_coin_change(rt, 100, 150, true);
    DG_CHECK(gain.ok);
    DG_CHECK_EQ(gain.bind.missing, 0);
    DG_CHECK_EQ(gain.plan.old_coin, 100);
    DG_CHECK_EQ(gain.plan.new_coin, 150);
    DG_CHECK_EQ(gain.plan.step, 2);
    DG_CHECK(!gain.plan.is_lose);
    DG_CHECK_EQ(gain.plan.change_label, std::string("+50"));
    DG_CHECK(gain.plan.widget_visible);
    DG_CHECK(gain.plan.play_show_change_value);
    expect_vis(rt, "Overlay_24", ui::Visibility::Visible);
    expect_text(rt, "Overlay_24/Money_text", "100");
    expect_text(rt, "Overlay_24/Overlay_0/Money_text_ChangeValue", "+50");
    expect_vis(rt, "Overlay_24/Overlay_0/Money_text_ChangeValue", ui::Visibility::Visible);
    const std::uint64_t gain_hash = render_and_log(rt, "WB_Coin gain start");
    DG_CHECK(gain_hash != default_hash);
    DG_CHECK_EQ(gain_hash, 0x948EED7660EC93D5ULL);

    // Drive the g02 CoinAnimator and bind every tick headlessly.
    scoring::CoinAnimator animator(100);
    const scoring::CoinChangePlan begin = animator.begin_change(150);
    DG_CHECK_EQ(begin.step, gain.plan.step);
    scoring::CoinTickOutcome tick;
    int ticks = 0;
    do {
        tick = animator.tick();
        ++ticks;
        sui::BindingReport tick_report;
        DG_CHECK(sui::bind_coin_state(rt, tick.current, true, gain.plan.change_label, true,
                                      &tick_report));
        DG_CHECK(tick_report.ok());
        expect_text(rt, "Overlay_24/Money_text", std::to_string(tick.current));
    } while (!tick.finished && ticks < 100);
    DG_CHECK(tick.finished);
    DG_CHECK_EQ(animator.current_coin(), 150);
    DG_CHECK_EQ(ticks, 25);
    expect_text(rt, "Overlay_24/Money_text", "150");
    const std::uint64_t gain_done_hash = render_and_log(rt, "WB_Coin gain done");
    DG_CHECK(gain_done_hash != gain_hash);
    DG_CHECK_EQ(gain_done_hash, 0xC6892EF2F7D68BA1ULL);

    // End of gain: collapse the change label.
    DG_CHECK(sui::bind_coin_state(rt, 150, true, gain.plan.change_label, false));
    expect_vis(rt, "Overlay_24/Overlay_0/Money_text_ChangeValue", ui::Visibility::Collapsed);
    expect_text(rt, "Overlay_24/Money_text", "150");

    // Losing coins.
    const auto lose = sui::bind_coin_change(rt, 150, 80, true);
    DG_CHECK(lose.ok);
    DG_CHECK(lose.plan.is_lose);
    DG_CHECK_EQ(lose.plan.step, 3);
    DG_CHECK_EQ(lose.plan.change_label, std::string("-70"));
    DG_CHECK(lose.plan.plays_lose_coins_se);
    DG_CHECK_EQ(lose.plan.selected_se_name, std::string("LoseCoins"));
    expect_text(rt, "Overlay_24/Money_text", "150");
    expect_text(rt, "Overlay_24/Overlay_0/Money_text_ChangeValue", "-70");
    expect_vis(rt, "Overlay_24/Overlay_0/Money_text_ChangeValue", ui::Visibility::Visible);
    const std::uint64_t lose_hash = render_and_log(rt, "WB_Coin lose start");
    DG_CHECK(lose_hash != gain_hash);
    DG_CHECK_EQ(lose_hash, 0xD0FECC5179B49AE5ULL);

    // Hidden widget root.
    const auto hidden = sui::bind_coin_change(rt, 0, 0, false);
    DG_CHECK(hidden.ok);
    DG_CHECK(!hidden.plan.widget_visible);
    expect_vis(rt, "Overlay_24", ui::Visibility::Collapsed);
    expect_text(rt, "Overlay_24/Money_text", "0");
    expect_vis(rt, "Overlay_24/Overlay_0/Money_text_ChangeValue", ui::Visibility::Collapsed);

    // Deterministic repeat of the visible gain-start state.
    ui::ScreenRuntime rt2;
    DG_CHECK(load(rt2, sui::screens::kCoin));
    const auto gain2 = sui::bind_coin_change(rt2, 100, 150, true);
    DG_CHECK(gain2.ok);
    DG_CHECK_EQ(render_hash(rt2), gain_hash);
}

DG_TEST(board_score_bindings_and_count_steps)
{
    ui::ScreenRuntime rt;
    DG_CHECK(load(rt, sui::screens::kBoardScore));
    const std::uint64_t default_hash = render_and_log(rt, "WB_MainGame_Board_Score default");
    DG_CHECK_EQ(default_hash, 0x9F2DCAB5EA7B9E1CULL);

    const auto up = sui::bind_board_score(rt, 47, 150, 200, "FAM");
    DG_CHECK(up.ok);
    DG_CHECK_EQ(up.bind.missing, 0);
    DG_CHECK_EQ(up.plan.previous, 47);
    DG_CHECK_EQ(up.plan.current, 150);
    DG_CHECK_EQ(up.plan.length, 103);
    DG_CHECK_EQ(static_cast<int>(up.plan.steps.size()), 103);
    DG_CHECK_NEAR(up.plan.play_rate, 1.0, 1e-9);
    DG_CHECK(up.plan.play_rate_resolved);
    DG_CHECK_EQ(up.plan.steps.front().index, 1);
    DG_CHECK_EQ(up.plan.steps.front().value, 48);
    DG_CHECK(up.plan.steps.front().is_up);
    DG_CHECK_EQ(up.plan.steps.back().value, 150);
    DG_CHECK_EQ(std::string(up.plan.steps.back().sound_cue), std::string("SC_MainGame_Board_Count_Up"));
    expect_text(rt, "Overlay_Score/VerticalBox/TextBlock_Name", "FAM");
    expect_text(rt, "Overlay_Score/VerticalBox/TextBlock_Score", "150");
    expect_text(rt, "Overlay_Score/VerticalBox/TextBlock_MAX", "200");
    const std::uint64_t up_hash = render_and_log(rt, "WB_MainGame_Board_Score up");
    DG_CHECK(up_hash != default_hash);
    DG_CHECK_EQ(up_hash, 0x43E8CD5812E3856DULL);

    // Count-up stepping through the g02 plan.
    for (const scoring::BoardScoreStep& step : up.plan.steps) {
        DG_CHECK(sui::set_board_score_value(rt, step.value));
        expect_text(rt, "Overlay_Score/VerticalBox/TextBlock_Score", std::to_string(step.value));
    }
    DG_CHECK_EQ(render_hash(rt), up_hash);

    // Count-down.
    const auto down = sui::bind_board_score(rt, 150, 20, 200, "FAM");
    DG_CHECK(down.ok);
    DG_CHECK_EQ(down.plan.length, 130);
    DG_CHECK_EQ(static_cast<int>(down.plan.steps.size()), 130);
    DG_CHECK_EQ(down.plan.steps.front().value, 149);
    DG_CHECK(!down.plan.steps.front().is_up);
    DG_CHECK_EQ(down.plan.steps.back().value, 20);
    DG_CHECK_EQ(std::string(down.plan.steps.back().sound_cue),
                std::string("SC_MainGame_Board_Count_Down"));
    expect_text(rt, "Overlay_Score/VerticalBox/TextBlock_Score", "20");
    const std::uint64_t down_hash = render_and_log(rt, "WB_MainGame_Board_Score down");
    DG_CHECK(down_hash != up_hash);
    DG_CHECK_EQ(down_hash, 0x14BD8E22645DE8E4ULL);

    // U13 CountUpPlayRate algebra via explicit timing: length * EndTime / Duration.
    const auto timed = sui::bind_board_score_timed(rt, 0, 50, 100, 2.0, 4.0, "GOD");
    DG_CHECK(timed.ok);
    DG_CHECK(timed.plan.play_rate_resolved);
    DG_CHECK_NEAR(timed.plan.play_rate, 25.0, 1e-9);
    // Non-positive Duration falls back to 1.0.
    const auto timed_fallback = sui::bind_board_score_timed(rt, 0, 50, 100, 2.0, 0.0, "GOD");
    DG_CHECK(timed_fallback.ok);
    DG_CHECK_NEAR(timed_fallback.plan.play_rate, 1.0, 1e-9);

    // BoardScoreCountPlan::play_rate hook (U13) forwarded by bind_board_score.
    scoring::ScoringHooks hooks;
    hooks.board_play_rate = [](int previous, int current, double) {
        return previous == current ? 99.0 : 2.5;
    };
    const auto fast = sui::bind_board_score(rt, 0, 50, 100, "GOD", hooks);
    DG_CHECK(fast.ok);
    DG_CHECK(fast.plan.play_rate_resolved);
    DG_CHECK_NEAR(fast.plan.play_rate, 2.5, 1e-9);
    expect_text(rt, "Overlay_Score/VerticalBox/TextBlock_Name", "GOD");
    expect_text(rt, "Overlay_Score/VerticalBox/TextBlock_Score", "50");
    expect_text(rt, "Overlay_Score/VerticalBox/TextBlock_MAX", "100");
}

DG_TEST(overkill_is_data_only_because_widget_tree_is_empty)
{
    sui::ScoringUiBinder binder(cat());
    const auto over = sui::bind_overkill(binder, 120, 100);
    DG_CHECK(over.evaluation.overkill);
    DG_CHECK_EQ(over.evaluation.excess, 20);
    DG_CHECK_EQ(over.widget_text_key, std::string("SYS_05BTN_ING_070"));
    DG_CHECK_EQ(over.widget_text, std::string("Overkill Bonus"));
    DG_CHECK(!over.runtime_bindable);
    DG_CHECK_EQ(over.evaluation.reference_margin, 10);

    const auto under = sui::bind_overkill(binder, 105, 100);
    DG_CHECK(!under.evaluation.overkill);
    DG_CHECK_EQ(under.evaluation.excess, 5);

    // GetExcessAlcohol clamps negative/exact-max differences to 0; IsFamOverkill
    // requires excess >= 10 (boundary 110 true, 109 false).
    const auto negative = sui::bind_overkill(binder, 90, 100);
    DG_CHECK(!negative.evaluation.overkill);
    DG_CHECK_EQ(negative.evaluation.excess, 0);
    const auto boundary_true = sui::bind_overkill(binder, 110, 100);
    DG_CHECK(boundary_true.evaluation.overkill);
    DG_CHECK_EQ(boundary_true.evaluation.excess, 10);
    const auto boundary_false = sui::bind_overkill(binder, 109, 100);
    DG_CHECK(!boundary_false.evaluation.overkill);
    DG_CHECK_EQ(boundary_false.evaluation.excess, 9);

    // H9/U10 native OnPaint composition metadata: 4 children + CDO band layout.
    DG_CHECK(over.native_composition);
    DG_CHECK_EQ(over.child_names[0], std::string("OverkillRoot"));
    DG_CHECK_EQ(over.child_names[1], std::string("OverkillBand"));
    DG_CHECK_EQ(over.child_names[2], std::string("OverkillBackground"));
    DG_CHECK_EQ(over.child_names[3], std::string("OverkillText"));
    DG_CHECK_EQ(over.widget_layout.cdo_band_position.x, 36.0);
    DG_CHECK_EQ(over.widget_layout.cdo_band_position.y, 290.0);
    DG_CHECK_EQ(over.widget_layout.cdo_band_size.x, 430.0);
    DG_CHECK_EQ(over.widget_layout.cdo_band_size.y, 34.0);
    DG_CHECK_EQ(over.widget_layout.cdo_font_size, 20);
    DG_CHECK_EQ(std::string(over.widget_layout.brush_texture),
                std::string("Bacchus_GUI_01_DaialogueBASE-02_Fam_Obi"));

    // U10 hook forwarded through g02 evaluate_overkill.
    scoring::ScoringHooks hooks;
    hooks.overkill_predicate = [](int intoxication, int alcohol_max, bool) {
        return intoxication >= alcohol_max;
    };
    const auto equal = sui::bind_overkill(binder, 100, 100, hooks);
    DG_CHECK(equal.evaluation.overkill);
    DG_CHECK(equal.evaluation.resolved);
}

}  // namespace

int main()
{
    return run_gameplay_test_suite("scoring_ui");
}
