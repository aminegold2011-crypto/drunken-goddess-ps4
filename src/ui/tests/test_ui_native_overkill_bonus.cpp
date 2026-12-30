// Tests for the native BCS_OverkillBonusWidget child tree and controller
// (WB_OverkillBonus has zero extracted widgets; the tree and animation are
// recovered from the original shipping executable - see
// ui/runtime/ui_native_overkill_bonus.h for addresses).
#include "test_framework.h"

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <string>

#include "test_helpers.h"
#include "ui/runtime/ui_catalog.h"
#include "ui/runtime/ui_native_overkill_bonus.h"
#include "ui/runtime/ui_screen_runtime.h"

#if defined(DG_UI_HAVE_REAL_ASSETS)
#include "ui/real/dg_texture_library.h"
#include "ui/real/font_atlas_runtime.h"
#include "ui/real/real_screen_renderer.h"
#include "ui/software_quad_sink.h"
#endif

using namespace dg::ui;

#ifndef DG_UI_REPO_ROOT
#define DG_UI_REPO_ROOT "."
#endif

namespace {

std::string repo_path(const char* rel)
{
    return std::string(DG_UI_REPO_ROOT) + "/" + rel;
}

bool file_exists(const std::string& path)
{
    std::ifstream in(path, std::ios::binary);
    return static_cast<bool>(in);
}

bool load_repo_catalog(WidgetCatalog& catalog, std::string* err = nullptr)
{
    std::string local;
    const bool ok = catalog.load_repo(DG_UI_REPO_ROOT, &local);
    if (err != nullptr) {
        *err = local;
    }
    return ok;
}

void check_rect(const UIRect& r, float x, float y, float w, float h, float eps = 0.01f)
{
    CHECK_NEAR(r.x, x, eps);
    CHECK_NEAR(r.y, y, eps);
    CHECK_NEAR(r.w, w, eps);
    CHECK_NEAR(r.h, h, eps);
}

void check_color(const Color& c, float r, float g, float b, float a, float eps = 1e-4f)
{
    CHECK_NEAR(c.r, r, eps);
    CHECK_NEAR(c.g, g, eps);
    CHECK_NEAR(c.b, b, eps);
    CHECK_NEAR(c.a, a, eps);
}

}  // namespace

TEST_CASE("p18_native_overkill_bonus_ctor_defaults_and_cdo_parse")
{
    // BCS_OverkillBonusWidget constructor (VA 0x144d0f480).
    const OverkillBonusConfig native = overkill_bonus_native_config();
    CHECK_NEAR(native.band_position.x, 24.0f, 1e-6f);
    CHECK_NEAR(native.band_position.y, 200.0f, 1e-6f);
    CHECK_NEAR(native.band_size.x, 300.0f, 1e-6f);
    CHECK_NEAR(native.band_size.y, 40.0f, 1e-6f);
    CHECK_NEAR(native.show_duration, 0.15f, 1e-7f);
    CHECK_NEAR(native.slide_offset_x, -120.0f, 1e-6f);
    CHECK_NEAR(native.hide_duration, 0.2f, 1e-7f);
    CHECK(!native.band_brush.has_resource);
    CHECK(!native.band_brush.has_tint);
    CHECK_EQ(native.band_brush.resource_name, std::string(""));
    CHECK_EQ(native.font_name, std::string(""));
    CHECK_EQ(native.font_path, std::string(""));
    CHECK_EQ(native.font_typeface, std::string(""));
    CHECK_NEAR(native.font_size, 24.0f, 1e-6f);  // FSlateFontInfo ctor (+0x48=0x41c00000)
    check_color(native.text_color, 1.0f, 1.0f, 1.0f, 1.0f);

    // Cooked CDO defaults override geometry/brush/font.
    WidgetCatalog catalog;
    std::string err;
    CHECK_MSG(load_repo_catalog(catalog, &err), err);
    const JsonValue* doc = catalog.document("WB_OverkillBonus", &err);
    CHECK_MSG(doc != nullptr, err);
    if (doc == nullptr) {
        return;
    }
    const OverkillBonusConfig cdo = parse_overkill_bonus_config(*doc);
    CHECK_NEAR(cdo.band_position.x, 36.0f, 1e-4f);
    CHECK_NEAR(cdo.band_position.y, 290.0f, 1e-4f);
    CHECK_NEAR(cdo.band_size.x, 430.0f, 1e-4f);
    CHECK_NEAR(cdo.band_size.y, 34.0f, 1e-4f);
    CHECK_NEAR(cdo.show_duration, 0.15f, 1e-7f);
    CHECK_NEAR(cdo.slide_offset_x, -120.0f, 1e-6f);
    CHECK_NEAR(cdo.hide_duration, 0.2f, 1e-7f);
    CHECK(cdo.band_brush.has_resource);
    CHECK_EQ(cdo.band_brush.resource_name,
             std::string("Bacchus_GUI_01_DaialogueBASE-02_Fam_Obi"));
    CHECK_EQ(cdo.band_brush.resource_class, std::string("Texture2D"));
    CHECK(cdo.band_brush.resource_path.find("Bacchus_GUI_01_DaialogueBASE-02_Fam_Obi") !=
          std::string::npos);
    CHECK(cdo.band_brush.has_image_size);
    CHECK_NEAR(cdo.band_brush.image_size.x, 430.0f, 1e-4f);
    CHECK_NEAR(cdo.band_brush.image_size.y, 34.0f, 1e-4f);
    CHECK_EQ(cdo.font_name, std::string("Font_Heading"));
    CHECK(cdo.font_path.find("Font_Heading") != std::string::npos);
    CHECK_EQ(cdo.font_typeface, std::string("Default"));
    CHECK_NEAR(cdo.font_size, 20.0f, 1e-4f);
    check_color(cdo.text_color, 1.0f, 1.0f, 1.0f, 1.0f);

    // Documents without widget_blueprint/defaults keep constructor defaults.
    JsonValue minimal;
    CHECK_MSG(parse_json(R"({"schema":"dgps4.ui_widget_layout/1"})", &minimal, &err), err);
    const OverkillBonusConfig fallback = parse_overkill_bonus_config(minimal);
    CHECK_NEAR(fallback.band_position.x, 24.0f, 1e-6f);
    CHECK_NEAR(fallback.band_size.x, 300.0f, 1e-6f);
    CHECK(!fallback.band_brush.has_resource);
    CHECK_EQ(fallback.font_name, std::string(""));
}

TEST_CASE("p18_native_overkill_bonus_model_tree_slots_and_styles")
{
    WidgetCatalog catalog;
    std::string err;
    CHECK_MSG(load_repo_catalog(catalog, &err), err);
    const JsonValue* doc = catalog.document("WB_OverkillBonus", &err);
    CHECK_MSG(doc != nullptr, err);
    if (doc == nullptr) {
        return;
    }

    ScreenModel model;
    OverkillBonusConfig used;
    CHECK_MSG(build_overkill_bonus_model(*doc, "WB_OverkillBonus", &model, &used, &err), err);
    CHECK_EQ(model.nodes.size(), static_cast<std::size_t>(4));
    if (model.nodes.size() != 4u) {
        return;
    }
    CHECK_EQ(model.source, std::string("extracted"));
    CHECK_EQ(model.source_asset, std::string("WB_OverkillBonus"));
    CHECK_EQ(model.name, std::string("WB_OverkillBonus"));
    CHECK_EQ(model.design_width, 1920.0f);
    CHECK_EQ(model.design_height, 1080.0f);
    CHECK(model.warnings.empty());
    CHECK_EQ(model.find_node(kOverkillRootPath), 0);
    CHECK_EQ(model.find_node(kOverkillBandPath), 1);
    CHECK_EQ(model.find_node(kOverkillBackgroundPath), 2);
    CHECK_EQ(model.find_node(kOverkillTextPath), 3);

    // RebuildWidget (VA 0x144e75a80): CanvasPanel OverkillRoot.
    const WidgetNode& root = model.nodes[0];
    CHECK_EQ(root.name, std::string("OverkillRoot"));
    CHECK_EQ(root.class_name, std::string("CanvasPanel"));
    CHECK(root.kind == WidgetKind::CanvasPanel);
    CHECK_EQ(root.depth, 0);
    CHECK_EQ(root.parent, -1);
    CHECK_EQ(root.children.size(), static_cast<std::size_t>(1));
    CHECK_EQ(root.children[0], 1);
    CHECK(root.visibility == Visibility::HitTestInvisible);
    CHECK_EQ(root.render_opacity, 1.0f);

    // UOverlay OverkillBand in CanvasPanelSlot with BandPosition/BandSize.
    const WidgetNode& band = model.nodes[1];
    CHECK_EQ(band.name, std::string("OverkillBand"));
    CHECK_EQ(band.class_name, std::string("Overlay"));
    CHECK(band.kind == WidgetKind::Overlay);
    CHECK_EQ(band.depth, 1);
    CHECK_EQ(band.parent, 0);
    CHECK_EQ(band.children.size(), static_cast<std::size_t>(2));
    CHECK_EQ(band.children[0], 2);
    CHECK_EQ(band.children[1], 3);
    CHECK(band.visibility == Visibility::Visible);
    CHECK(band.slot.kind == SlotData::Kind::Canvas);
    CHECK_NEAR(band.slot.anchor_min.x, 0.0f, 1e-6f);
    CHECK_NEAR(band.slot.anchor_min.y, 0.0f, 1e-6f);
    CHECK_NEAR(band.slot.anchor_max.x, 0.0f, 1e-6f);
    CHECK_NEAR(band.slot.anchor_max.y, 0.0f, 1e-6f);
    CHECK_NEAR(band.slot.offsets.left, 36.0f, 1e-4f);
    CHECK_NEAR(band.slot.offsets.top, 290.0f, 1e-4f);
    CHECK_NEAR(band.slot.offsets.right, 430.0f, 1e-4f);
    CHECK_NEAR(band.slot.offsets.bottom, 34.0f, 1e-4f);
    CHECK_NEAR(band.slot.alignment.x, 0.0f, 1e-6f);
    CHECK_NEAR(band.slot.alignment.y, 0.0f, 1e-6f);
    CHECK(!band.slot.auto_size);
    CHECK_EQ(band.slot.z_order, 0);
    CHECK_EQ(band.slot.order, 0);

    // UImage OverkillBackground: BandBrush, OverlaySlot Fill/Fill.
    const WidgetNode& background = model.nodes[2];
    CHECK_EQ(background.name, std::string("OverkillBackground"));
    CHECK_EQ(background.class_name, std::string("Image"));
    CHECK(background.kind == WidgetKind::Image);
    CHECK_EQ(background.depth, 2);
    CHECK_EQ(background.parent, 1);
    CHECK(background.children.empty());
    CHECK(background.slot.kind == SlotData::Kind::Overlay);
    CHECK(background.slot.h_align == HAlign::Fill);
    CHECK(background.slot.v_align == VAlign::Fill);
    CHECK_EQ(background.slot.order, 0);
    CHECK(background.brush.has_resource);
    CHECK_EQ(background.brush.resource_name,
             std::string("Bacchus_GUI_01_DaialogueBASE-02_Fam_Obi"));
    CHECK_EQ(background.brush.resource_class, std::string("Texture2D"));
    CHECK(!background.brush.is_no_draw());

    // UTextBlock OverkillText: TextFont (Font_Heading/Default/20), white,
    // Center, OverlaySlot Fill/Center, empty until SetText.
    const WidgetNode& text = model.nodes[3];
    CHECK_EQ(text.name, std::string("OverkillText"));
    CHECK_EQ(text.class_name, std::string("TextBlock"));
    CHECK(text.kind == WidgetKind::TextBlock);
    CHECK_EQ(text.depth, 2);
    CHECK_EQ(text.parent, 1);
    CHECK(text.children.empty());
    CHECK(text.slot.kind == SlotData::Kind::Overlay);
    CHECK(text.slot.h_align == HAlign::Fill);
    CHECK(text.slot.v_align == VAlign::Center);
    CHECK_EQ(text.slot.order, 1);
    CHECK_EQ(text.resolved_text, std::string(""));
    CHECK_EQ(text.text.font_name, std::string("Font_Heading"));
    CHECK_EQ(text.text.typeface, std::string("Default"));
    CHECK_NEAR(text.text.font_size, 20.0f, 1e-4f);
    CHECK(text.text.has_font_size);
    CHECK(text.text.has_color);
    check_color(text.text.color, 1.0f, 1.0f, 1.0f, 1.0f);
    CHECK(text.text.justify == TextJustify::Center);

    // Native ctor fallback: no BandBrush resource -> Image ColorAndOpacity
    // (0.08, 0.04, 0.02, 0.85); ctor geometry 24,200 / 300,40; no TextFont.
    JsonValue minimal;
    CHECK_MSG(parse_json(
                  R"({"schema":"dgps4.ui_widget_layout/1","widget_blueprint":{"defaults":{}}})",
                  &minimal, &err),
              err);
    ScreenModel fallback_model;
    OverkillBonusConfig fallback_config;
    CHECK_MSG(build_overkill_bonus_model(minimal, "WB_OverkillBonus", &fallback_model,
                                         &fallback_config, &err),
              err);
    CHECK_EQ(fallback_model.nodes.size(), static_cast<std::size_t>(4));
    if (fallback_model.nodes.size() == 4u) {
        const WidgetNode& fb = fallback_model.nodes[2];
        CHECK(!fb.brush.has_resource);
        CHECK(fb.brush.has_tint);
        check_color(fb.brush.tint, 0.08f, 0.04f, 0.02f, 0.85f, 1e-4f);
        const WidgetNode& ft = fallback_model.nodes[3];
        CHECK_EQ(ft.text.font_name, std::string(""));
        CHECK(!ft.text.has_font_size);
        CHECK(ft.text.has_color);
        check_color(ft.text.color, 1.0f, 1.0f, 1.0f, 1.0f);
        CHECK(ft.text.justify == TextJustify::Center);
        const WidgetNode& fband = fallback_model.nodes[1];
        CHECK_NEAR(fband.slot.offsets.left, 24.0f, 1e-4f);
        CHECK_NEAR(fband.slot.offsets.top, 200.0f, 1e-4f);
        CHECK_NEAR(fband.slot.offsets.right, 300.0f, 1e-4f);
        CHECK_NEAR(fband.slot.offsets.bottom, 40.0f, 1e-4f);
    }
    CHECK_NEAR(fallback_config.band_position.x, 24.0f, 1e-6f);

    // Malformed schema fails cleanly without touching the output model.
    JsonValue bad;
    CHECK_MSG(parse_json(R"({"schema":"wrong/9"})", &bad, &err), err);
    ScreenModel untouched;
    untouched.name = "keep";
    err.clear();
    CHECK(!build_overkill_bonus_model(bad, "WB_OverkillBonus", &untouched, nullptr, &err));
    CHECK(!err.empty());
    CHECK_EQ(untouched.name, std::string("keep"));
}

TEST_CASE("p18_native_overkill_bonus_runtime_load_and_layout")
{
    WidgetCatalog catalog;
    std::string err;
    CHECK_MSG(load_repo_catalog(catalog, &err), err);
    ScreenRuntime rt;
    // Text metrics require a real font face; without system fonts the empty
    // stack yields zero metrics and draws no glyphs (no 5x7 fallback).
    const std::shared_ptr<FontFace> face = testhelpers::load_primary();
    if (face) {
        rt.fonts().add_face(face, "primary");
    }
    InstantiateOptions opts;
    opts.language = "en";
    CHECK_MSG(rt.load_extracted(catalog, "WB_OverkillBonus", opts, &err), err);

    CHECK_EQ(rt.node_count(), 4);
    CHECK_EQ(rt.model().source, std::string("extracted"));
    CHECK_EQ(rt.model().source_asset, std::string("WB_OverkillBonus"));
    CHECK_EQ(rt.model().name, std::string("WB_OverkillBonus"));
    CHECK_EQ(rt.model().screen_group, std::string("main_hud"));
    CHECK_EQ(rt.model().source_role, std::string("maingame_overkill_bonus"));
    CHECK_EQ(rt.model().source_tier, std::string("P2"));
    CHECK(rt.model().warnings.empty());
    for (const WidgetNode& n : rt.model().nodes) {
        CHECK(n.kind != WidgetKind::Unknown);
    }

    const int root = rt.find_node(kOverkillRootPath);
    const int band = rt.find_node(kOverkillBandPath);
    const int bg = rt.find_node(kOverkillBackgroundPath);
    const int text = rt.find_node(kOverkillTextPath);
    CHECK(root == 0);
    CHECK(band == 1);
    CHECK(bg == 2);
    CHECK(text == 3);
    check_rect(rt.node_rect(root), 0.0f, 0.0f, 1920.0f, 1080.0f);
    check_rect(rt.node_rect(band), 36.0f, 290.0f, 430.0f, 34.0f);
    check_rect(rt.node_rect(bg), 36.0f, 290.0f, 430.0f, 34.0f);
    // Empty TextBlock has zero desired height; OverlaySlot Fill/Center places
    // it at the band's vertical center.
    check_rect(rt.node_rect(text), 36.0f, 307.0f, 430.0f, 0.0f);

    // Root HitTestInvisible blocks the subtree from pointer hits (RebuildWidget
    // SetVisibility(3)); all four nodes are arranged/drawn once loaded.
    CHECK(rt.node_visibility(root) == Visibility::HitTestInvisible);
    for (int i = 0; i < 4; ++i) {
        CHECK(rt.is_arranged(i));
        CHECK(rt.is_drawn(i));
        CHECK(!rt.is_hit_testable(i));
    }

    // Runtime SetText fills the OverlaySlot; VAlign Center centers the text
    // height inside the 34px band.
    CHECK(rt.set_text(kOverkillTextPath, "Overkill Bonus"));
    CHECK_EQ(rt.node_text(text), std::string("Overkill Bonus"));
    const UIRect tr = rt.node_rect(text);
    CHECK_NEAR(tr.x, 36.0f, 0.01f);
    CHECK_NEAR(tr.w, 430.0f, 0.01f);
    if (face) {
        CHECK_GT(tr.h, 0.0f);
        CHECK_LE(tr.h, 34.0f);
        CHECK_NEAR(tr.y + tr.h * 0.5f, 307.0f, 0.05f);
    } else {
        CHECK_NEAR(tr.h, 0.0f, 0.01f);
    }
}

TEST_CASE("p18_native_overkill_bonus_controller_show_tick_hide")
{
    WidgetCatalog catalog;
    std::string err;
    CHECK_MSG(load_repo_catalog(catalog, &err), err);
    ScreenRuntime rt;
    InstantiateOptions opts;
    opts.language = "en";
    CHECK_MSG(rt.load_extracted(catalog, "WB_OverkillBonus", opts, &err), err);

    const int root = rt.find_node(kOverkillRootPath);
    const int text = rt.find_node(kOverkillTextPath);
    CHECK(root >= 0);
    CHECK(text >= 0);

    OverkillBonusController ctrl(rt);
    CHECK(ctrl.valid());
    // Controller construction models the widget before ShowOverkillBonus:
    // not in the viewport (root Collapsed override), native fields at defaults.
    CHECK(!ctrl.attached());
    CHECK(!ctrl.showing());
    CHECK(!ctrl.hiding());
    CHECK_EQ(ctrl.elapsed(), 0.0f);
    CHECK_EQ(ctrl.opacity(), 1.0f);
    CHECK_NEAR(ctrl.translation().x, 0.0f, 1e-6f);
    CHECK_NEAR(ctrl.translation().y, 0.0f, 1e-6f);
    CHECK(rt.node_visibility(root) == Visibility::Collapsed);
    CHECK(!rt.is_drawn(root));
    CHECK(!rt.is_drawn(text));
    CHECK(!ctrl.hide_command());
    CHECK(!ctrl.tick(0.1f));
    CHECK(!ctrl.attached());

    // Show command on absent widget: attach, Show helper, SetText.
    CHECK(ctrl.show_command("Overkill Bonus"));
    CHECK(ctrl.attached());
    CHECK(ctrl.showing());
    CHECK(!ctrl.hiding());
    CHECK_EQ(ctrl.elapsed(), 0.0f);
    CHECK_EQ(ctrl.opacity(), 0.0f);
    CHECK_NEAR(ctrl.translation().x, -120.0f, 1e-6f);
    CHECK_NEAR(ctrl.translation().y, 0.0f, 1e-6f);
    CHECK_EQ(ctrl.text(), std::string("Overkill Bonus"));
    CHECK_EQ(rt.node_text(text), std::string("Overkill Bonus"));
    CHECK(rt.node_visibility(root) == Visibility::HitTestInvisible);
    CHECK(rt.is_drawn(root));
    CHECK(rt.is_drawn(text));
    CHECK_NEAR(rt.layout().opacity[static_cast<std::size_t>(root)], 0.0f, 1e-5f);
    const RenderTransformData rt0 =
        rt.model().nodes[static_cast<std::size_t>(root)].render_transform;
    CHECK(rt0.present);
    CHECK_NEAR(rt0.translation.x, -120.0f, 1e-6f);
    CHECK_NEAR(rt0.translation.y, 0.0f, 1e-6f);
    CHECK_NEAR(rt0.scale.x, 1.0f, 1e-6f);
    CHECK_NEAR(rt0.scale.y, 1.0f, 1e-6f);
    CHECK_NEAR(rt0.angle, 0.0f, 1e-6f);

    // NativeTick show branch (showDuration 0.15): linear slide-in and fade-in.
    CHECK(ctrl.tick(0.05f));  // a = 1/3
    CHECK(ctrl.showing());
    CHECK(ctrl.attached());
    CHECK_NEAR(ctrl.opacity(), 1.0f / 3.0f, 1e-5f);
    CHECK_NEAR(ctrl.translation().x, -80.0f, 1e-4f);
    CHECK_NEAR(ctrl.translation().y, 0.0f, 1e-6f);
    CHECK_NEAR(rt.layout().opacity[static_cast<std::size_t>(root)], 1.0f / 3.0f, 1e-5f);
    CHECK_NEAR(rt.model().nodes[static_cast<std::size_t>(root)].render_transform.translation.x,
               -80.0f, 1e-4f);

    CHECK(ctrl.tick(0.05f));  // a = 2/3
    CHECK(ctrl.showing());
    CHECK_NEAR(ctrl.opacity(), 2.0f / 3.0f, 1e-5f);
    CHECK_NEAR(ctrl.translation().x, -40.0f, 1e-4f);

    CHECK(ctrl.tick(0.05f));  // a = 1 -> clears showing, STAYS attached
    CHECK(!ctrl.showing());
    CHECK(!ctrl.hiding());
    CHECK(ctrl.attached());
    CHECK_NEAR(ctrl.opacity(), 1.0f, 1e-6f);
    CHECK_NEAR(ctrl.translation().x, 0.0f, 1e-6f);
    CHECK_NEAR(rt.layout().opacity[static_cast<std::size_t>(root)], 1.0f, 1e-6f);
    CHECK_NEAR(rt.model().nodes[static_cast<std::size_t>(root)].render_transform.translation.x,
               0.0f, 1e-6f);
    CHECK(rt.is_drawn(root));
    CHECK(!ctrl.tick(0.1f));  // idle after completion

    // Show command while attached and not hiding skips the Show helper
    // (0x144d8a40d: byte[+0x4a1] == 0 -> jump to SetText) but updates text.
    CHECK(ctrl.show_command("Overkill 2"));
    CHECK(ctrl.attached());
    CHECK(!ctrl.showing());
    CHECK_NEAR(ctrl.opacity(), 1.0f, 1e-6f);
    CHECK_NEAR(ctrl.translation().x, 0.0f, 1e-6f);
    CHECK_EQ(rt.node_text(text), std::string("Overkill 2"));

    // Hide command: Hide helper snapshots opacity/translation, keeps visuals.
    CHECK(ctrl.hide_command());
    CHECK(ctrl.attached());
    CHECK(ctrl.hiding());
    CHECK(!ctrl.showing());
    CHECK_EQ(ctrl.elapsed(), 0.0f);
    CHECK_NEAR(ctrl.opacity(), 1.0f, 1e-6f);
    CHECK_NEAR(ctrl.translation().x, 0.0f, 1e-6f);
    CHECK_NEAR(ctrl.start_opacity(), 1.0f, 1e-6f);
    CHECK_NEAR(ctrl.start_translation().x, 0.0f, 1e-6f);
    CHECK_NEAR(ctrl.start_translation().y, 0.0f, 1e-6f);
    CHECK(rt.is_drawn(root));

    // NativeTick hide branch (hideDuration 0.2): opacity += fade, slide left.
    CHECK(ctrl.tick(0.1f));  // a = 0.5
    CHECK(ctrl.hiding());
    CHECK(ctrl.attached());
    CHECK_NEAR(ctrl.opacity(), 0.5f, 1e-5f);
    CHECK_NEAR(ctrl.translation().x, -60.0f, 1e-4f);
    CHECK_NEAR(ctrl.translation().y, 0.0f, 1e-6f);
    CHECK_NEAR(rt.layout().opacity[static_cast<std::size_t>(root)], 0.5f, 1e-5f);
    CHECK(rt.is_drawn(root));

    CHECK(ctrl.tick(0.1f));  // a = 1 -> opacity 0, slideX, RemoveFromParent
    CHECK(!ctrl.hiding());
    CHECK(!ctrl.attached());
    CHECK_NEAR(ctrl.opacity(), 0.0f, 1e-6f);
    CHECK_NEAR(ctrl.translation().x, -120.0f, 1e-5f);
    CHECK_NEAR(ctrl.translation().y, 0.0f, 1e-6f);
    CHECK(rt.node_visibility(root) == Visibility::Collapsed);
    CHECK(!rt.is_drawn(root));
    CHECK(!rt.is_drawn(text));
    CHECK(!ctrl.tick(0.1f));
    CHECK(!ctrl.hide_command());

    // Re-show after hide completion creates/attaches again and restarts.
    CHECK(ctrl.show_command("Overkill 3"));
    CHECK(ctrl.attached());
    CHECK(ctrl.showing());
    CHECK_NEAR(ctrl.opacity(), 0.0f, 1e-6f);
    CHECK_NEAR(ctrl.translation().x, -120.0f, 1e-6f);
    CHECK_EQ(rt.node_text(text), std::string("Overkill 3"));
    CHECK(rt.is_drawn(root));
}

TEST_CASE("p18_native_overkill_bonus_controller_interrupt_and_zero_durations")
{
    WidgetCatalog catalog;
    std::string err;
    CHECK_MSG(load_repo_catalog(catalog, &err), err);
    ScreenRuntime rt;
    InstantiateOptions opts;
    opts.language = "en";
    CHECK_MSG(rt.load_extracted(catalog, "WB_OverkillBonus", opts, &err), err);
    const int root = rt.find_node(kOverkillRootPath);
    const int text = rt.find_node(kOverkillTextPath);

    OverkillBonusController ctrl(rt);
    CHECK(ctrl.show_command("First"));
    CHECK(ctrl.tick(0.15f));  // fully shown
    CHECK(!ctrl.showing());
    CHECK(ctrl.attached());
    CHECK(ctrl.hide_command());
    CHECK(ctrl.tick(0.1f));  // hide half done: opacity .5, x -60
    CHECK_NEAR(ctrl.opacity(), 0.5f, 1e-5f);
    CHECK_NEAR(ctrl.translation().x, -60.0f, 1e-4f);

    // Show command while hiding: byte[+0x4a1] != 0 -> Show helper runs,
    // cancelling the hide and restarting the slide-in from slideOffsetX.
    CHECK(ctrl.show_command("Reverse"));
    CHECK(ctrl.attached());
    CHECK(ctrl.showing());
    CHECK(!ctrl.hiding());
    CHECK_EQ(ctrl.elapsed(), 0.0f);
    CHECK_NEAR(ctrl.opacity(), 0.0f, 1e-6f);
    CHECK_NEAR(ctrl.translation().x, -120.0f, 1e-6f);
    CHECK_EQ(rt.node_text(text), std::string("Reverse"));
    CHECK(ctrl.tick(0.075f));  // a = 0.5
    CHECK_NEAR(ctrl.opacity(), 0.5f, 1e-5f);
    CHECK_NEAR(ctrl.translation().x, -60.0f, 1e-4f);

    // Hide mid-show snapshots current opacity/translation; hide interpolation
    // starts from the partial values:
    //   opacity = 0.5*(1-a), x = -60 + (-120-(-60))*a.
    CHECK(ctrl.hide_command());
    CHECK(ctrl.hiding());
    CHECK_NEAR(ctrl.start_opacity(), 0.5f, 1e-5f);
    CHECK_NEAR(ctrl.start_translation().x, -60.0f, 1e-4f);
    CHECK_NEAR(ctrl.opacity(), 0.5f, 1e-5f);
    CHECK(ctrl.tick(0.05f));  // a = 0.25
    CHECK_NEAR(ctrl.opacity(), 0.375f, 1e-5f);
    CHECK_NEAR(ctrl.translation().x, -75.0f, 1e-4f);
    CHECK(ctrl.tick(0.15f));  // elapsed 0.2 -> a = 1
    CHECK(!ctrl.attached());
    CHECK(!ctrl.hiding());
    CHECK_NEAR(ctrl.opacity(), 0.0f, 1e-6f);
    CHECK_NEAR(ctrl.translation().x, -120.0f, 1e-5f);
    CHECK(rt.node_visibility(root) == Visibility::Collapsed);

    // Zero show/hide durations: Tick uses a=1 for a non-positive show
    // duration; Hide helper removes immediately when hideDuration <= 0 and
    // clears hiding without changing opacity/translation.
    OverkillBonusConfig zero = ctrl.config();
    zero.show_duration = 0.0f;
    zero.hide_duration = 0.0f;
    OverkillBonusController zctrl(rt, zero);
    CHECK(zctrl.valid());
    CHECK(!zctrl.attached());
    CHECK(zctrl.show_command("Zero"));
    CHECK(zctrl.showing());
    CHECK_NEAR(zctrl.opacity(), 0.0f, 1e-6f);
    CHECK_NEAR(zctrl.translation().x, -120.0f, 1e-6f);
    CHECK(zctrl.tick(0.0f));  // showDuration <= 0 -> a = 1
    CHECK(!zctrl.showing());
    CHECK(zctrl.attached());
    CHECK_NEAR(zctrl.opacity(), 1.0f, 1e-6f);
    CHECK_NEAR(zctrl.translation().x, 0.0f, 1e-6f);
    CHECK(zctrl.hide_command());
    CHECK(!zctrl.attached());
    CHECK(!zctrl.hiding());
    // Hide helper immediate path does not call SetRenderOpacity/Translation.
    CHECK_NEAR(zctrl.opacity(), 1.0f, 1e-6f);
    CHECK_NEAR(zctrl.translation().x, 0.0f, 1e-6f);
    CHECK(rt.node_visibility(root) == Visibility::Collapsed);

    // Controller over a screen without the native tree stays inert.
    ScreenRuntime empty_rt;
    OverkillBonusController invalid(empty_rt);
    CHECK(!invalid.valid());
    CHECK(!invalid.show_command("x"));
    CHECK(!invalid.hide_command());
    CHECK(!invalid.set_text("x"));
    CHECK(!invalid.tick(0.1f));
}

#if defined(DG_UI_HAVE_REAL_ASSETS)
namespace {

struct OverkillRealFixture {
    WidgetCatalog catalog;
    dg::ui::real::FontAtlasRuntime fonts;
    dg::ui::real::DgTextureLibrary textures;
    bool available = false;
    std::string skip_reason;
};

bool open_overkill_real_fixture(OverkillRealFixture* fx)
{
    const std::string pack_dir = "C:/dgps4-cache/bundle";
    const std::string pages_dir = "C:/dgps4-cache/analysis/fonts/atlas";
    const bool flat = file_exists(pack_dir + "/ui.dgpack") &&
                      file_exists(pack_dir + "/textures.dgpack");
    const bool nested = file_exists(pack_dir + "/packs/ui.dgpack") &&
                        file_exists(pack_dir + "/packs/textures.dgpack");
    if (!flat && !nested) {
        fx->skip_reason = pack_dir + "/{packs/,}{ui,textures}.dgpack not present";
        return false;
    }
    if (!file_exists(pages_dir + "/font_atlas_000.r8")) {
        fx->skip_reason = pages_dir + "/font_atlas_000.r8 not present";
        return false;
    }
    std::string err;
    if (!fx->catalog.load_repo(DG_UI_REPO_ROOT, &err)) {
        fx->skip_reason = "catalog load failed: " + err;
        return false;
    }
    if (!fx->fonts.open(repo_path("analysis/fonts/font_atlas_manifest.json"),
                        repo_path("data/ui/font_manifest.json"), pages_dir, &err)) {
        fx->skip_reason = "font atlas open failed: " + err;
        return false;
    }
    if (!fx->textures.open(pack_dir, repo_path("analysis/ui/runtime/ui_texture_index.json"),
                           &err)) {
        fx->skip_reason = "texture library open failed: " + err;
        return false;
    }
    fx->available = true;
    return true;
}

}  // namespace

TEST_CASE("p18_native_overkill_bonus_real_renderer_uses_band_texture_and_heading_font")
{
    using namespace dg::ui::real;
    OverkillRealFixture fx;
    if (!open_overkill_real_fixture(&fx)) {
        std::printf("         [note] skipped: %s\n", fx.skip_reason.c_str());
        return;
    }
    std::string err;
    SoftwareQuadSink sink(960, 540, 0x101018FFu);
    ScreenRuntime rt;
    rt.set_text_measure(make_real_text_measure(fx.fonts));
    InstantiateOptions opts;
    opts.language = "en";
    CHECK_MSG(rt.load_extracted(fx.catalog, "WB_OverkillBonus", opts, &err), err);
    rt.set_viewport(960.0f, 540.0f);
    rt.set_scale_mode(ScaleMode::Fit);

    // Detached (Collapsed root): nothing is drawn.
    {
        OverkillBonusController detached(rt);
        CHECK(!detached.attached());
        RealScreenRenderer renderer(sink, fx.textures, fx.fonts);
        CHECK_MSG(renderer.render(rt, RealRenderOptions{}, &err), err);
        const RealRenderStats st = renderer.stats();
        CHECK_EQ(st.nodes_visited, 0u);
        CHECK_EQ(st.texture_quads, 0u);
        CHECK_EQ(st.solid_quads, 0u);
        CHECK_EQ(st.placeholder_quads, 0u);
    }

    OverkillBonusController ctrl(rt);
    CHECK(ctrl.show_command("Overkill Bonus"));
    CHECK(ctrl.tick(0.075f));  // half-way: root RenderTransform active
    {
        RealScreenRenderer renderer(sink, fx.textures, fx.fonts);
        CHECK_MSG(renderer.render(rt, RealRenderOptions{}, &err), err);
        const RealRenderStats st = renderer.stats();
        CHECK_EQ(st.nodes_visited, 4u);
        CHECK_EQ(st.texture_quads, 1u);
        CHECK_EQ(st.solid_quads, 0u);
        CHECK_EQ(st.text_blocks, 1u);
        CHECK_GT(st.glyph_quads, 0u);
        CHECK_GE(st.transformed_nodes, 1u);
        CHECK_GT(st.transformed_quads, 0u);
        CHECK_EQ(st.placeholder_quads, 0u);
        CHECK_EQ(st.unresolved_brushes, 0u);
        CHECK_EQ(st.texture_upload_failures, 0u);
        CHECK_EQ(st.glyph_page_failures, 0u);
        CHECK_EQ(st.glyph_quads_skipped, 0u);
        CHECK_EQ(st.text_missing_glyphs, 0u);
        CHECK_EQ(st.texture_paths_used.size(), static_cast<std::size_t>(1));
        CHECK_EQ(st.font_stacks_used.size(), static_cast<std::size_t>(1));
        if (!st.font_stacks_used.empty()) {
            CHECK(st.font_stacks_used[0].find("heading") != std::string::npos);
        }
    }
    CHECK(ctrl.tick(0.075f));  // finished show: stays visible, identity transform
    CHECK(ctrl.attached());
    CHECK(!ctrl.showing());
    {
        RealScreenRenderer renderer(sink, fx.textures, fx.fonts);
        CHECK_MSG(renderer.render(rt, RealRenderOptions{}, &err), err);
        const RealRenderStats st = renderer.stats();
        CHECK_EQ(st.nodes_visited, 4u);
        CHECK_EQ(st.texture_quads, 1u);
        CHECK_EQ(st.solid_quads, 0u);
        CHECK_EQ(st.text_blocks, 1u);
        CHECK_GT(st.glyph_quads, 0u);
        CHECK_EQ(st.transformed_nodes, 0u);
        CHECK_EQ(st.placeholder_quads, 0u);
        CHECK_EQ(st.unresolved_brushes, 0u);
        CHECK_EQ(st.texture_upload_failures, 0u);
        CHECK_EQ(st.glyph_page_failures, 0u);
        CHECK_EQ(st.text_missing_glyphs, 0u);
    }
    fx.fonts.release_textures(sink);
    fx.textures.clear_uploads();

    CHECK(ctrl.hide_command());
    CHECK(ctrl.tick(0.1f));  // half-way out
    {
        RealScreenRenderer renderer(sink, fx.textures, fx.fonts);
        CHECK_MSG(renderer.render(rt, RealRenderOptions{}, &err), err);
        const RealRenderStats st = renderer.stats();
        CHECK_EQ(st.nodes_visited, 4u);
        CHECK_EQ(st.texture_quads, 1u);
        CHECK_EQ(st.text_blocks, 1u);
        CHECK_GE(st.transformed_nodes, 1u);
        CHECK_EQ(st.placeholder_quads, 0u);
        CHECK_EQ(st.unresolved_brushes, 0u);
        CHECK_EQ(st.texture_upload_failures, 0u);
        CHECK_EQ(st.glyph_page_failures, 0u);
        CHECK_EQ(st.text_missing_glyphs, 0u);
    }
    CHECK(ctrl.tick(0.1f));  // hide completes -> detached
    CHECK(!ctrl.attached());
    fx.fonts.release_textures(sink);
    fx.textures.clear_uploads();
    {
        RealScreenRenderer renderer(sink, fx.textures, fx.fonts);
        CHECK_MSG(renderer.render(rt, RealRenderOptions{}, &err), err);
        CHECK_EQ(renderer.stats().nodes_visited, 0u);
    }
}
#endif  // DG_UI_HAVE_REAL_ASSETS
