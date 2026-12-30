// Host tests for loading real e06 extracted widget layouts through the
// WidgetCatalog + ScreenRuntime/ScreenRenderer (task r06). Uses only committed
// derived JSON (analysis/ui, analysis/gameplay/extracted/text) — no game
// binaries or assets are read.
#include <cstdint>
#include <string>
#include <vector>

#include "test_framework.h"
#include "test_helpers.h"
#include "ui/runtime/ui_catalog.h"
#include "ui/runtime/ui_screen_renderer.h"
#include "ui/runtime/ui_screen_runtime.h"
#include "ui/software_quad_sink.h"

using namespace dg::ui;

#ifndef DG_UI_REPO_ROOT
#define DG_UI_REPO_ROOT "."
#endif

namespace {

bool load_repo_catalog(WidgetCatalog& catalog, std::string* err = nullptr)
{
    std::string local;
    const bool ok = catalog.load_repo(DG_UI_REPO_ROOT, &local);
    if (err) {
        *err = local;
    }
    return ok;
}

UIRect rect_of(const ScreenRuntime& rt, const char* path)
{
    const int idx = rt.find_node(path);
    CHECK_MSG(idx >= 0, std::string("missing node path: ") + path);
    return rt.node_rect(idx);
}

void check_rect(const UIRect& r, float x, float y, float w, float h, float eps = 0.01f)
{
    CHECK_NEAR(r.x, x, eps);
    CHECK_NEAR(r.y, y, eps);
    CHECK_NEAR(r.w, w, eps);
    CHECK_NEAR(r.h, h, eps);
}

int count_unknown(const ScreenRuntime& rt)
{
    int count = 0;
    for (const WidgetNode& n : rt.model().nodes) {
        if (n.kind == WidgetKind::Unknown) {
            ++count;
        }
    }
    return count;
}

}  // namespace

TEST_CASE("r06_catalog_loads_repo_layouts_inventory_and_text")
{
    WidgetCatalog catalog;
    std::string err;
    CHECK_MSG(load_repo_catalog(catalog, &err), err);

    // e06 layout index: 101 packages, 16 screen groups.
    CHECK_EQ(catalog.packages().size(), static_cast<std::size_t>(101));
    CHECK_EQ(catalog.screens().size(), static_cast<std::size_t>(16));
    CHECK(catalog.find_screen("title") != nullptr);
    CHECK(catalog.find_screen("settings") != nullptr);
    CHECK(catalog.find_screen("game_menu") != nullptr);
    CHECK_EQ(catalog.entry_asset_for_screen("title"), std::string("WB_Title"));
    CHECK_EQ(catalog.entry_asset_for_screen("boot"), std::string("WB_Boot"));
    CHECK_EQ(catalog.entry_asset_for_screen("settings"), std::string("WB_Setting"));
    CHECK_EQ(catalog.entry_asset_for_screen("game_menu"), std::string("WB_GameMenu"));

    const CatalogPackage* pkg = catalog.find_package("WB_Title_C");
    CHECK(pkg != nullptr);
    CHECK_EQ(pkg->asset_name, std::string("WB_Title"));
    CHECK_EQ(pkg->class_name, std::string("WB_Title_C"));
    CHECK(!pkg->widget_output.empty());
    CHECK(catalog.find_package("WB_Title") == pkg);

    // b06 UI inventory metadata.
    const CatalogInventoryInfo* inv = catalog.inventory_info("WB_Title");
    CHECK(inv != nullptr);
    CHECK_EQ(inv->group, std::string("title"));
    CHECK_EQ(inv->role, std::string("title_menu"));
    CHECK_EQ(inv->tier, std::string("P0"));
    const CatalogInventoryInfo* board = catalog.inventory_info("WB_MainGame_Board");
    CHECK(board != nullptr);
    CHECK_EQ(board->role, std::string("maingame_board"));

    // Extracted localization tables (DA_LocalizeTextData_UI / _System).
    CHECK_EQ(catalog.localization().entry_count("UI"), static_cast<std::size_t>(172));
    CHECK_EQ(catalog.localization().entry_count("System"), static_cast<std::size_t>(33));
    CHECK(catalog.localization().has_key("UI", "SYS_05BTN_TTL_000"));
    CHECK_EQ(catalog.localization().resolve("UI", "SYS_05BTN_TTL_000", "en"),
             std::string("New Game"));
    CHECK_EQ(catalog.localization().resolve("UI", "SYS_05BTN_TTL_010", "en"),
             std::string("Continue"));
    CHECK_EQ(catalog.localization().resolve("UI", "SYS_05BTN_TTL_020", "en"),
             std::string("Settings"));
    CHECK_EQ(catalog.localization().resolve("UI", "SYS_05BTN_TTL_030", "en"),
             std::string("Quit Game"));
    CHECK_EQ(catalog.localization().resolve("System", "SYS_VERSION_DEMO_000", "en"),
             std::string("DEMO"));
    CHECK_EQ(catalog.localization().resolve("System", "SYS_COPYRIGHT", "en"),
             std::string("\xC2\xA9" "Alliance Arts Inc."));
    // Localized non-English value differs from English; unknown locale falls
    // back to English; missing keys resolve to empty.
    const std::string ja_new_game =
        catalog.localization().resolve("UI", "SYS_05BTN_TTL_000", "ja");
    CHECK(!ja_new_game.empty());
    CHECK_NE(ja_new_game, std::string("New Game"));
    CHECK_EQ(catalog.localization().resolve("UI", "SYS_05BTN_TTL_000", "xx-unknown"),
             std::string("New Game"));
    CHECK_EQ(catalog.localization().resolve("UI", "NO_SUCH_KEY", "en"), std::string(""));

    // resolve_ftext_text precedence: localization -> source_string -> text.
    TextSpec spec;
    spec.table = "UI";
    spec.key = "SYS_05BTN_TTL_020";
    CHECK_EQ(resolve_ftext_text(spec, &catalog.localization(), "en"),
             std::string("Settings"));
    spec.source_string = "Literal Source";
    spec.text = "Literal Text";
    CHECK_EQ(resolve_ftext_text(spec, nullptr, "en"), std::string("Literal Source"));
    spec.key.clear();
    CHECK_EQ(resolve_ftext_text(spec, &catalog.localization(), "en"),
             std::string("Literal Source"));
    spec.source_string.clear();
    CHECK_EQ(resolve_ftext_text(spec, &catalog.localization(), "en"),
             std::string("Literal Text"));
}

TEST_CASE("r06_extracted_wb_title_layout_localization_focus_and_pointer")
{
    WidgetCatalog catalog;
    std::string err;
    CHECK_MSG(load_repo_catalog(catalog, &err), err);

    ScreenRuntime rt;
    InstantiateOptions opts;
    opts.language = "en";
    CHECK_MSG(rt.load_extracted(catalog, "WB_Title", opts, &err), err);
    CHECK_EQ(rt.node_count(), 73);
    CHECK_EQ(count_unknown(rt), 0);
    CHECK_EQ(rt.model().source, std::string("extracted"));
    CHECK_EQ(rt.model().source_asset, std::string("WB_Title"));
    CHECK_EQ(rt.model().screen_group, std::string("title"));
    CHECK_EQ(rt.model().source_role, std::string("title_menu"));
    CHECK_EQ(rt.model().source_tier, std::string("P0"));
    CHECK_EQ(rt.model().design_width, 1920.0f);
    CHECK_EQ(rt.model().design_height, 1080.0f);
    CHECK_EQ(rt.view().scale, 1.0f);  // 1920x1080 design at default viewport

    const int root = rt.find_node("Root");
    CHECK(root == 0);
    CHECK(rt.model().nodes[static_cast<std::size_t>(root)].kind == WidgetKind::CanvasPanel);
    check_rect(rt.node_rect(root), 0.0f, 0.0f, 1920.0f, 1080.0f);
    check_rect(rect_of(rt, "Root/Movie"), 0.0f, 0.0f, 1920.0f, 1080.0f);
    check_rect(rect_of(rt, "Root/VerticalBox_0"), 760.0f, 580.0f, 400.0f, 320.0f);
    check_rect(rect_of(rt, "Root/VerticalBox_0/Button_NewGame"), 760.0f, 588.0f, 400.0f, 70.0f);
    check_rect(rect_of(rt, "Root/VerticalBox_0/Button_Continue"), 760.0f, 668.0f, 400.0f, 70.0f);
    check_rect(rect_of(rt, "Root/VerticalBox_0/Button_Setting"), 760.0f, 748.0f, 400.0f, 70.0f);
    check_rect(rect_of(rt, "Root/VerticalBox_0/Button_Exit"), 760.0f, 828.0f, 400.0f, 70.0f);
    check_rect(rect_of(rt, "Root/VerticalBox_0/Button_NewGame/NavButton"),
               760.0f, 588.0f, 400.0f, 70.0f);

    // Embedded WB_UINavButton_UseImage_C expanded into SizeBox -> Button -> TextBlock.
    const int new_game_sb = rt.find_node("Root/VerticalBox_0/Button_NewGame");
    CHECK(new_game_sb >= 0);
    CHECK_EQ(rt.model().nodes[static_cast<std::size_t>(new_game_sb)].expanded_from,
             std::string("WB_UINavButton_UseImage"));
    CHECK(rt.model().nodes[static_cast<std::size_t>(new_game_sb)].kind == WidgetKind::SizeBox);
    const int new_game_btn = rt.find_node("Root/VerticalBox_0/Button_NewGame/NavButton");
    CHECK(new_game_btn >= 0);
    CHECK(rt.model().nodes[static_cast<std::size_t>(new_game_btn)].kind == WidgetKind::Button);

    // Localized FText resolved from DA_LocalizeTextData_UI/System.
    CHECK_EQ(rt.node_text(rt.find_node(
                 "Root/VerticalBox_0/Button_NewGame/NavButton/NavText")),
             std::string("New Game"));
    CHECK_EQ(rt.node_text(rt.find_node(
                 "Root/VerticalBox_0/Button_Continue/NavButton/NavText")),
             std::string("Continue"));
    CHECK_EQ(rt.node_text(rt.find_node(
                 "Root/VerticalBox_0/Button_Setting/NavButton/NavText")),
             std::string("Settings"));
    CHECK_EQ(rt.node_text(rt.find_node(
                 "Root/VerticalBox_0/Button_Exit/NavButton/NavText")),
             std::string("Quit Game"));
    CHECK_EQ(rt.node_text(rt.find_node("Root/Version")), std::string("DEMO"));
    int copyright_node = -1;
    for (int i = 0; i < rt.node_count(); ++i) {
        if (rt.model().nodes[static_cast<std::size_t>(i)].text.key == "SYS_COPYRIGHT") {
            copyright_node = i;
            break;
        }
    }
    CHECK(copyright_node >= 0);
    CHECK_EQ(rt.node_text(copyright_node),
             std::string("\xC2\xA9" "Alliance Arts Inc."));

    // Collapsed optional challenge button is excluded from layout/focus.
    const int challenge_sb =
        rt.find_node("Root/VerticalBox_0/Overlay_Challenge/Button_Challenge");
    CHECK(challenge_sb > 0);
    CHECK(rt.model().nodes[static_cast<std::size_t>(challenge_sb)].visibility ==
          Visibility::Collapsed);
    CHECK(!rt.is_arranged(challenge_sb));
    CHECK(!rt.is_drawn(challenge_sb));
    const int challenge_btn =
        rt.find_node("Root/VerticalBox_0/Overlay_Challenge/Button_Challenge/NavButton");
    CHECK(challenge_btn > 0);
    CHECK(!rt.is_arranged(challenge_btn));
    CHECK(!rt.can_focus(challenge_btn));

    // Focus starts on the first nav button and moves geometrically down/up.
    CHECK(rt.focus_first());
    CHECK_EQ(rt.model().nodes[static_cast<std::size_t>(rt.focused())].path,
             std::string("Root/VerticalBox_0/Button_NewGame/NavButton"));
    CHECK(rt.move_focus(NavDirection::Down));
    CHECK_EQ(rt.model().nodes[static_cast<std::size_t>(rt.focused())].path,
             std::string("Root/VerticalBox_0/Button_Continue/NavButton"));
    CHECK(rt.move_focus(NavDirection::Down));
    CHECK_EQ(rt.model().nodes[static_cast<std::size_t>(rt.focused())].path,
             std::string("Root/VerticalBox_0/Button_Setting/NavButton"));
    CHECK(rt.move_focus(NavDirection::Up));
    CHECK_EQ(rt.model().nodes[static_cast<std::size_t>(rt.focused())].path,
             std::string("Root/VerticalBox_0/Button_Continue/NavButton"));

    // Move left into the social/credits column: any chosen target must be
    // geometrically to the left of the current button.
    const float cx_before = rt.node_rect(rt.focused()).x;
    CHECK(rt.move_focus(NavDirection::Left));
    CHECK(rt.node_rect(rt.focused()).x < cx_before);

    // Keyboard activation records a click event for the focused button.
    CHECK(rt.activate());
    CHECK_EQ(rt.clicks().size(), static_cast<std::size_t>(1));
    CHECK_EQ(rt.clicks()[0].node, rt.focused());
    CHECK_EQ(rt.clicks()[0].path,
             rt.model().nodes[static_cast<std::size_t>(rt.focused())].path);
    CHECK_EQ(rt.actions().back(), rt.clicks()[0].path);

    // Pointer hit testing on WB_Title: the full-screen WB_Common_Frame overlay
    // is layout-only and must not mask the buttons underneath it. Clicking the
    // Settings label bubbles to its focusable NavButton.
    const int setting_btn = rt.find_node("Root/VerticalBox_0/Button_Setting/NavButton");
    CHECK(setting_btn > 0);
    const UIRect setting_rect = rt.node_rect(setting_btn);
    const float px = setting_rect.x + setting_rect.w * 0.5f;
    const float py = setting_rect.y + setting_rect.h * 0.5f;
    rt.clear_events();
    rt.pointer_move(px, py);
    CHECK_EQ(rt.hovered(), setting_btn);
    CHECK(rt.pointer_down(px, py));
    CHECK_EQ(rt.pressed(), setting_btn);
    CHECK_EQ(rt.focused(), setting_btn);
    CHECK(rt.pointer_up(px, py));
    CHECK_EQ(rt.pressed(), -1);
    CHECK_EQ(rt.clicks().size(), static_cast<std::size_t>(1));
    CHECK_EQ(rt.clicks()[0].node, setting_btn);
    CHECK_EQ(rt.clicks()[0].action, std::string(""));

    // Japanese localization changes the displayed labels at load time.
    ScreenRuntime rt_ja;
    InstantiateOptions ja_opts;
    ja_opts.language = "ja";
    CHECK_MSG(rt_ja.load_extracted(catalog, "WB_Title", ja_opts, &err), err);
    CHECK_EQ(rt_ja.node_text(rt_ja.find_node(
                 "Root/VerticalBox_0/Button_NewGame/NavButton/NavText")),
             catalog.localization().resolve("UI", "SYS_05BTN_TTL_000", "ja"));
}

TEST_CASE("r06_extracted_wb_title_renders_deterministic_golden")
{
    WidgetCatalog catalog;
    std::string err;
    CHECK_MSG(load_repo_catalog(catalog, &err), err);

    ScreenRuntime rt;
    rt.fonts() = testhelpers::make_fixture_stack();
    CHECK_MSG(rt.load_extracted(catalog, "WB_Title", InstantiateOptions{}, &err), err);
    rt.set_viewport(960.0f, 540.0f);
    rt.set_scale_mode(ScaleMode::Fit);
    CHECK_EQ(rt.view().scale, 0.5f);
    CHECK_EQ(rt.view().offset_x, 0.0f);
    CHECK_EQ(rt.view().offset_y, 0.0f);
    CHECK(rt.focus_first());

    SoftwareQuadSink sink(960, 540, 0x101018FFu);
    ScreenRenderer renderer(sink);
    RenderOptions options;

    CHECK(renderer.render(rt, options));
    const RenderStats stats_first = renderer.stats();
    const uint64_t hash_first = sink.fnv1a64();
    CHECK_EQ(stats_first.nodes_visited, static_cast<uint32_t>(54));
    CHECK_EQ(stats_first.solid_quads, static_cast<uint32_t>(17));
    CHECK_EQ(stats_first.text_blocks, static_cast<uint32_t>(12));
    CHECK_EQ(stats_first.text_quads, static_cast<uint32_t>(119));
    CHECK_EQ(stats_first.placeholder_quads, static_cast<uint32_t>(14));
    CHECK_EQ(stats_first.focus_outlines, static_cast<uint32_t>(1));
    CHECK_EQ(hash_first, static_cast<uint64_t>(0xA95CEB0B0FC132B3ULL));

    // Re-rendering the same runtime produces byte-identical pixels.
    sink.clear(0x101018FFu);
    CHECK(renderer.render(rt, options));
    CHECK_EQ(sink.fnv1a64(), hash_first);

    // A second independently loaded runtime/catalog-free render also matches.
    {
        ScreenRuntime rt2;
        rt2.fonts() = testhelpers::make_fixture_stack();
        CHECK_MSG(rt2.load_extracted(catalog, "WB_Title", InstantiateOptions{}, &err), err);
        rt2.set_viewport(960.0f, 540.0f);
        CHECK(rt2.focus_first());
        SoftwareQuadSink sink2(960, 540, 0x101018FFu);
        ScreenRenderer renderer2(sink2);
        CHECK(renderer2.render(rt2, options));
        CHECK_EQ(sink2.fnv1a64(), hash_first);
        rt2.release_textures(sink2);
    }

    if (!testfw::out_dir().empty()) {
        const std::string path = testfw::out_dir() + "/r06_title_golden.ppm";
        CHECK_MSG(sink.write_ppm(path), path);
    }

    // Fit letterboxes a 16:9 design into a 4:3 viewport: scale is limited by
    // width (640/1920 = 1/3), so the 360px-tall image is centered vertically
    // with a 60px top/bottom letterbox.
    rt.set_viewport(640.0f, 480.0f);
    CHECK_NEAR(rt.view().scale, 640.0f / 1920.0f, 1e-5f);
    CHECK_NEAR(rt.view().offset_x, 0.0f, 1e-4f);
    CHECK_NEAR(rt.view().offset_y, 60.0f, 1e-3f);
    rt.set_scale_mode(ScaleMode::Stretch);
    CHECK_NEAR(rt.view().scale_x, 640.0f / 1920.0f, 1e-6f);
    CHECK_NEAR(rt.view().scale_y, 480.0f / 1080.0f, 1e-6f);

    rt.release_textures(sink);
}

TEST_CASE("r06_extracted_screens_smoke_load_and_deterministic_render")
{
    WidgetCatalog catalog;
    std::string err;
    CHECK_MSG(load_repo_catalog(catalog, &err), err);

    struct Case {
        const char* asset;
        int nodes;
        int drawn;
    };
    const Case cases[] = {
        {"WB_Boot", 12, 11},
        {"WB_MainGame_Board", 23, 23},
        {"WB_MainGame", 65, 35},
        {"WB_GameMenu", 112, 100},
        {"WB_Setting", 191, 126},
    };
    for (const Case& c : cases) {
        ScreenRuntime rt;
        rt.fonts() = testhelpers::make_fixture_stack();
        std::string load_err;
        CHECK_MSG(rt.load_extracted(catalog, c.asset, InstantiateOptions{}, &load_err),
                  std::string(c.asset) + ": " + load_err);
        CHECK_EQ(rt.node_count(), c.nodes);
        CHECK_EQ(static_cast<int>(rt.paint_order().size()), c.drawn);
        CHECK_EQ(count_unknown(rt), 0);
        rt.focus_first();  // some screens (e.g. HUD board) have no focusable widgets
        if (rt.focused() >= 0) {
            CHECK(rt.can_focus(rt.focused()));
        }

        SoftwareQuadSink sink(960, 540, 0x101018FFu);
        ScreenRenderer renderer(sink);
        RenderOptions options;
        CHECK(renderer.render(rt, options));
        const RenderStats first = renderer.stats();
        const uint64_t hash1 = sink.fnv1a64();
        CHECK_GT(first.nodes_visited, static_cast<uint32_t>(0));
        CHECK_GT(first.text_blocks + first.solid_quads, static_cast<uint32_t>(0));

        sink.clear(0x101018FFu);
        CHECK(renderer.render(rt, options));
        CHECK_EQ(renderer.stats().nodes_visited, first.nodes_visited);
        CHECK_EQ(renderer.stats().text_quads, first.text_quads);
        CHECK_EQ(sink.fnv1a64(), hash1);
        rt.release_textures(sink);
    }

    // Unknown asset names fail cleanly and leave the runtime model untouched.
    ScreenRuntime rt;
    CHECK_MSG(rt.load_extracted(catalog, "WB_Title", InstantiateOptions{}, &err), err);
    const int before = rt.node_count();
    CHECK(!rt.load_extracted(catalog, "WB_DoesNotExist", InstantiateOptions{}, &err));
    CHECK(!err.empty());
    CHECK_EQ(rt.node_count(), before);
}

TEST_CASE("r06_extracted_fit_textblock_properties_and_layout_solution")
{
    WidgetCatalog catalog;
    std::string err;
    CHECK_MSG(load_repo_catalog(catalog, &err), err);

    // WB_DifficultyCard: FitVerticalAlignment override (Top -> stored 0) and
    // LineHeightPercentage 0.8; other FitTextBlock fields keep exe defaults.
    ScreenRuntime card;
    card.fonts() = testhelpers::make_fixture_stack();
    CHECK_MSG(card.load_extracted(catalog, "WB_DifficultyCard", InstantiateOptions{}, &err),
              err);
    const int desc = card.find_node(
        "SizeBox_Root/Overlay_Root/CardContent/CardBody/Text_Description");
    CHECK_MSG(desc >= 0, "missing Text_Description");
    const WidgetNode& dn = card.model().nodes[static_cast<std::size_t>(desc)];
    CHECK_EQ(dn.class_name, std::string("BCS_FitTextBlock"));
    CHECK(dn.text.is_fit_text);
    CHECK(dn.text.fit_to_box);
    CHECK_EQ(dn.text.fit_vertical_alignment, 0);
    CHECK_NEAR(dn.text.line_height_percentage, 0.8f, 1e-6f);
    CHECK_NEAR(dn.text.fit_min_scale, 0.6f, 1e-6f);
    CHECK_NEAR(dn.text.fit_no_wrap_min_scale, 0.8f, 1e-6f);
    CHECK(dn.text.fit_no_wrap_preferred_languages ==
          std::vector<std::string>({"ja", "zh"}));
    CHECK(!dn.resolved_text.empty());
    const FitLayout dfit = card.layout().fits[static_cast<std::size_t>(desc)];
    CHECK(dfit.solved);
    CHECK(dfit.has_mode);

    // WB_Title: MinScale 0.5 and NoWrapPreferredLanguages ["ja","zh","th"].
    ScreenRuntime title;
    title.fonts() = testhelpers::make_fixture_stack();
    InstantiateOptions opts;
    opts.language = "en";
    CHECK_MSG(title.load_extracted(catalog, "WB_Title", opts, &err), err);
    CHECK_EQ(title.language(), std::string("en"));
    const int issue = title.find_node("Root/VerticalBox_1/Overlay_Issue/Text_Issue");
    CHECK_MSG(issue >= 0, "missing Text_Issue");
    const WidgetNode& in = title.model().nodes[static_cast<std::size_t>(issue)];
    CHECK_EQ(in.class_name, std::string("BCS_FitTextBlock"));
    CHECK(in.text.is_fit_text);
    CHECK_NEAR(in.text.fit_min_scale, 0.5f, 1e-6f);
    CHECK_NEAR(in.text.fit_no_wrap_min_scale, 0.8f, 1e-6f);
    CHECK(in.text.fit_no_wrap_preferred_languages ==
          std::vector<std::string>({"ja", "zh", "th"}));
    CHECK_NEAR(in.text.font_size, 24.0f, 1e-6f);
    CHECK(in.text.justify == TextJustify::Center);
    CHECK(!in.resolved_text.empty());
    const FitLayout ifit = title.layout().fits[static_cast<std::size_t>(issue)];
    CHECK(ifit.solved);
    CHECK(ifit.has_mode);
}
