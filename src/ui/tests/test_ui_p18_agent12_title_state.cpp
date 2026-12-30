// Host tests for the WB_Title has_save / challenge state wiring (p18 helper
// slice, agent-12). Uses committed extracted layouts and bindings; the real
// renderer check skips cleanly when the external converted bundle or baked
// font atlas pages are not present on the machine.
//
// Recovered rules (analysis/ui/runtime/p18_agent39_title_state.json):
//   * Construct / Clear SaveData: Button_Continue.SetIsEnabled(DoesSaveDataExist)
//   * RefreshChallengeButton():
//       unlocked -> Button_Challenge visibility SelfHitTestInvisible(4)
//                   ChallengeNewBadge visibility HitTestInvisible(3) iff new
//       locked   -> both Collapsed(1)
//   * Button_DeleteSaveGame enabled state is NOT recovered (left untouched).
#include "test_framework.h"

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <functional>
#include <string>
#include <unordered_map>
#include <vector>

#include "ui/flow/ui_flow_runtime.h"
#include "ui/flow/ui_title_state_agent12.h"
#include "ui/runtime/ui_catalog.h"
#include "ui/runtime/ui_screen_runtime.h"

#if defined(DG_UI_HAVE_REAL_ASSETS)
#include "ui/real/dg_texture_library.h"
#include "ui/real/font_atlas_runtime.h"
#include "ui/real/real_screen_renderer.h"
#include "ui/software_quad_sink.h"
#endif

using namespace dg::ui;
using namespace dg::ui::flow::agent12;

#ifndef DG_UI_REPO_ROOT
#define DG_UI_REPO_ROOT "."
#endif

namespace {

const char* kContinueOuter = "Root/VerticalBox_0/Button_Continue";
const char* kContinueInner = "Root/VerticalBox_0/Button_Continue/NavButton";
const char* kContinueLabel = "Root/VerticalBox_0/Button_Continue/NavButton/NavText";
const char* kChallengeOuter =
    "Root/VerticalBox_0/Overlay_Challenge/Button_Challenge";
const char* kChallengeInner =
    "Root/VerticalBox_0/Overlay_Challenge/Button_Challenge/NavButton";
const char* kChallengeBadge =
    "Root/VerticalBox_0/Overlay_Challenge/ChallengeNewBadge";
const char* kDeleteOuter = "Root/Button_DeleteSaveGame";
const char* kDeleteInner = "Root/Button_DeleteSaveGame/NavButton";

std::string repo_file(const char* rel)
{
    return std::string(DG_UI_REPO_ROOT) + "/" + rel;
}

bool load_catalog(WidgetCatalog& catalog)
{
    std::string err;
    const bool ok = catalog.load_repo(DG_UI_REPO_ROOT, &err);
    if (!ok) {
        std::printf("         catalog load failed: %s\n", err.c_str());
    }
    return ok;
}

bool load_title(WidgetCatalog& catalog, ScreenRuntime& rt)
{
    InstantiateOptions options;
    options.language = "en";
    std::string err;
    return rt.load_extracted(catalog, "WB_Title", options, &err);
}

const WidgetNode* node_at(const ScreenRuntime& rt, const char* path)
{
    const int idx = rt.find_node(path);
    if (idx < 0) {
        return nullptr;
    }
    return &rt.model().nodes[static_cast<std::size_t>(idx)];
}

bool load_flow_fixture(WidgetCatalog& catalog, dg::ui::flow::UiFlowRuntime& flow)
{
    if (!load_catalog(catalog)) {
        return false;
    }
    std::string err;
    if (!flow.load_bindings_file(
            repo_file("analysis/ui/runtime/p18_flow_bindings.json"), &err)) {
        std::printf("         bindings load failed: %s\n", err.c_str());
        return false;
    }
    flow.set_catalog(&catalog);
    flow.set_viewport(960.0f, 540.0f);
    flow.set_scale_mode(ScaleMode::Fit);
    return true;
}

}  // namespace

TEST_CASE("p18 agent12: WB_Title Button Style DisabledForeground and Disabled brush parse")
{
    WidgetCatalog catalog;
    REQUIRE(load_catalog(catalog));
    ScreenRuntime rt;
    REQUIRE(load_title(catalog, rt));

    // Expanded Continue button: outer instance Button Style DisabledForeground
    // (SpecifiedColor 0.5271,0.5271,0.5271,1 = C0C0C0 sRGB) transfers to the
    // inner focusable NavButton, along with the Disabled brush.
    // The merged outer root is the embedded template root (SizeBox) and gets
    // its style only on the inner Button; the instance's Button Style fields
    // are transferred below.
    const WidgetNode* cont_outer = node_at(rt, kContinueOuter);
    REQUIRE(cont_outer != nullptr);
    CHECK_EQ(cont_outer->expanded_from, std::string("WB_UINavButton_UseImage"));

    const WidgetNode* cont = node_at(rt, kContinueInner);
    REQUIRE(cont != nullptr);
    CHECK(cont->kind == WidgetKind::Button);
    CHECK(cont->focusable);
    CHECK(cont->has_text_default_color);
    CHECK(cont->has_text_nav_color);
    CHECK(cont->has_text_disabled_color);
    // Parsed as authored sRGB hex C0C0C0 (192/255 = 0.75294), not the raw
    // linear float 0.5271 which would display as 0x86 grey.
    CHECK_NEAR(cont->text_disabled_color.r, 192.0f / 255.0f, 0.001f);
    CHECK_NEAR(cont->text_disabled_color.g, 192.0f / 255.0f, 0.001f);
    CHECK_NEAR(cont->text_disabled_color.b, 192.0f / 255.0f, 0.001f);
    // Never the class-default design-time placeholder magenta FF00FF
    // (ColorUseRule::UseColor_Foreground is "inherit", not a real color).
    CHECK(!(std::fabs(cont->text_disabled_color.r - 1.0f) < 0.001f &&
            std::fabs(cont->text_disabled_color.g) < 0.001f &&
            std::fabs(cont->text_disabled_color.b - 1.0f) < 0.001f));
    CHECK_EQ(cont->brush_disabled.resource_name, std::string("Base_Button_Normal_"));
    CHECK(cont->brush_disabled.has_tint);
    // Authored hex CC595959 = AARRGGBB: alpha 0xCC (0.8), RGB 0x59 (0.349).
    CHECK_NEAR(cont->brush_disabled.tint.r, 89.0f / 255.0f, 0.001f);
    CHECK_NEAR(cont->brush_disabled.tint.g, 89.0f / 255.0f, 0.001f);
    CHECK_NEAR(cont->brush_disabled.tint.b, 89.0f / 255.0f, 0.001f);
    CHECK_NEAR(cont->brush_disabled.tint.a, 0.8f, 0.001f);

    // New Game has the same disabled foreground but a brighter disabled brush
    // tint (hex CCB3B3B3: alpha 0.8, RGB 0xB3 = 0.702).
    const WidgetNode* new_game = node_at(rt, "Root/VerticalBox_0/Button_NewGame/NavButton");
    REQUIRE(new_game != nullptr);
    CHECK(new_game->has_text_disabled_color);
    CHECK_EQ(new_game->brush_disabled.resource_name, std::string("Base_Button_Normal_"));
    CHECK_NEAR(new_game->brush_disabled.tint.r, 179.0f / 255.0f, 0.001f);
    CHECK_NEAR(new_game->brush_disabled.tint.a, 0.8f, 0.001f);

    // Every expanded button inherits an explicit instance DisabledForeground
    // (none carry the ignored magenta template placeholder).
    static const char* kBodies[] = {
        "Button_NewGame", "Button_Continue", "Button_Setting", "Button_Exit",
    };
    for (const char* name : kBodies) {
        const std::string path = std::string("Root/VerticalBox_0/") + name + "/NavButton";
        const WidgetNode* n = node_at(rt, path.c_str());
        REQUIRE(n != nullptr);
        CHECK(n->has_text_disabled_color);
        CHECK(!(std::fabs(n->text_disabled_color.r - 1.0f) < 0.001f &&
                std::fabs(n->text_disabled_color.g) < 0.001f &&
                std::fabs(n->text_disabled_color.b - 1.0f) < 0.001f));
    }

    // Delete Save Data: DisabledForeground is authored, but there is no
    // Disabled brush (only Normal/Hovered/Pressed).
    const WidgetNode* del = node_at(rt, kDeleteInner);
    REQUIRE(del != nullptr);
    CHECK(del->has_text_disabled_color);
    CHECK_NEAR(del->text_disabled_color.r, 192.0f / 255.0f, 0.001f);
    CHECK(del->brush_disabled.resource_name.empty());
    CHECK(!del->brush_disabled.has_tint);
}

TEST_CASE("p18 agent12: disabled nodes stay drawn but are excluded from focus, hit and clicks")
{
    WidgetCatalog catalog;
    REQUIRE(load_catalog(catalog));
    ScreenRuntime rt;
    REQUIRE(load_title(catalog, rt));

    const int cont_outer = rt.find_node(kContinueOuter);
    const int cont = rt.find_node(kContinueInner);
    const int label = rt.find_node(kContinueLabel);
    const int new_game = rt.find_node("Root/VerticalBox_0/Button_NewGame/NavButton");
    const int setting = rt.find_node("Root/VerticalBox_0/Button_Setting/NavButton");
    REQUIRE(cont_outer > 0);
    REQUIRE(cont > 0);
    REQUIRE(label > 0);
    REQUIRE(new_game > 0);
    REQUIRE(setting > 0);

    const UIRect cont_rect_before = rt.node_rect(cont);
    CHECK(rt.node_enabled(cont));

    // Baseline: Continue is the second focus stop and clickable.
    CHECK(rt.focus_first());
    CHECK_EQ(rt.focused(), new_game);
    CHECK(rt.move_focus(NavDirection::Down));
    CHECK_EQ(rt.focused(), cont);
    CHECK(rt.can_focus(cont));

    // Disable the outer expanded root (same widget Button_Continue that
    // SetIsEnabled targets). The descendant Button becomes effectively
    // disabled, stays arranged and drawn, and keeps its layout rect.
    CHECK(rt.set_enabled(kContinueOuter, false));
    CHECK(!rt.node_enabled(cont_outer));
    CHECK(!rt.node_enabled(cont));
    CHECK(!rt.node_enabled(label));
    CHECK(rt.is_arranged(cont));
    CHECK(rt.is_drawn(cont));
    CHECK(rt.is_drawn(label));
    const UIRect cont_rect_after = rt.node_rect(cont);
    CHECK_NEAR(cont_rect_after.x, cont_rect_before.x, 0.01f);
    CHECK_NEAR(cont_rect_after.y, cont_rect_before.y, 0.01f);
    CHECK_NEAR(cont_rect_after.w, cont_rect_before.w, 0.01f);
    CHECK_NEAR(cont_rect_after.h, cont_rect_before.h, 0.01f);
    // Disabling removes an existing focus on the disabled widget.
    CHECK_EQ(rt.focused(), -1);

    // Focus traversal skips Continue (New Game -> Settings).
    CHECK(rt.focus_first());
    CHECK_EQ(rt.focused(), new_game);
    CHECK(rt.move_focus(NavDirection::Down));
    CHECK_EQ(rt.focused(), setting);
    CHECK(rt.move_focus(NavDirection::Up));
    CHECK_EQ(rt.focused(), new_game);
    CHECK(!rt.focus_path(kContinueInner));

    // Pointer hover/down/up over the disabled button never targets Continue.
    const float cx = cont_rect_after.x + cont_rect_after.w * 0.5f;
    const float cy = cont_rect_after.y + cont_rect_after.h * 0.5f;
    rt.clear_events();
    rt.pointer_move(cx, cy);
    CHECK(rt.hovered() != cont);
    CHECK(rt.hovered() != cont_outer);
    CHECK(rt.hovered() != label);
    CHECK(rt.pointer_down(cx, cy));
    CHECK(rt.pressed() != cont);
    CHECK_EQ(rt.focused(), new_game);
    rt.pointer_up(cx, cy);
    for (const ClickEvent& ev : rt.clicks()) {
        CHECK(ev.node != cont);
        CHECK(ev.node != cont_outer);
        CHECK(ev.node != label);
    }

    // Re-enable: Continue is focusable and clickable again.
    CHECK(rt.set_enabled(kContinueOuter, true));
    CHECK(rt.node_enabled(cont));
    CHECK(rt.can_focus(cont));
    CHECK(rt.focus_path(kContinueInner));
    CHECK_EQ(rt.focused(), cont);
    rt.clear_events();
    rt.pointer_move(cx, cy);
    CHECK_EQ(rt.hovered(), cont);
    CHECK(rt.pointer_down(cx, cy));
    CHECK_EQ(rt.focused(), cont);
    CHECK(rt.pointer_up(cx, cy));
    REQUIRE(rt.clicks().size() == static_cast<std::size_t>(1));
    CHECK_EQ(rt.clicks()[0].node, cont);

    // clear_enabled restores the pre-override enabled state.
    CHECK(rt.set_enabled(kContinueOuter, false));
    CHECK(!rt.node_enabled(cont));
    CHECK(rt.clear_enabled(kContinueOuter));
    CHECK(rt.node_enabled(cont));
    CHECK(rt.can_focus(cont));
}

TEST_CASE("p18 agent12: WB_Title state rules for Continue, Challenge button, badge and Delete Save")
{
    WidgetCatalog catalog;
    REQUIRE(load_catalog(catalog));
    ScreenRuntime rt;
    REQUIRE(load_title(catalog, rt));

    const int cont_outer = rt.find_node(kContinueOuter);
    const int cont = rt.find_node(kContinueInner);
    const int challenge_outer = rt.find_node(kChallengeOuter);
    const int challenge = rt.find_node(kChallengeInner);
    const int badge = rt.find_node(kChallengeBadge);
    const int delete_outer = rt.find_node(kDeleteOuter);
    const int delete_inner = rt.find_node(kDeleteInner);
    REQUIRE(cont_outer > 0);
    REQUIRE(cont > 0);
    REQUIRE(challenge_outer > 0);
    REQUIRE(challenge > 0);
    REQUIRE(badge > 0);
    REQUIRE(delete_outer > 0);
    REQUIRE(delete_inner > 0);
    CHECK(rt.node_visibility(challenge_outer) == Visibility::Collapsed);
    CHECK(rt.node_visibility(badge) == Visibility::Collapsed);

    // read_title_state: missing/null keys are false.
    {
        const std::unordered_map<std::string, StateValue> empty;
        const auto lookup = [&empty](const std::string& name) {
            const auto it = empty.find(name);
            return it == empty.end() ? StateValue::make_null() : it->second;
        };
        const TitleStateSnapshot snap = read_title_state(lookup);
        CHECK(!snap.has_save);
        CHECK(!snap.challenge_unlocked);
        CHECK(!snap.challenge_new);
    }
    {
        const std::unordered_map<std::string, StateValue> state = {
            {"has_save", StateValue::make_number(1.0)},
            {"challenge_unlocked", StateValue::make_bool(true)},
            {"challenge_new", StateValue::make_string("")},
        };
        const auto lookup = [&state](const std::string& name) {
            const auto it = state.find(name);
            return it == state.end() ? StateValue::make_null() : it->second;
        };
        const TitleStateSnapshot snap = read_title_state(lookup);
        CHECK(snap.has_save);
        CHECK(snap.challenge_unlocked);
        CHECK(!snap.challenge_new);
    }

    // No save, challenge locked: Continue disabled; challenge button + badge
    // collapsed; Delete Save Data untouched (enabled state not recovered).
    TitleStateApplication out =
        apply_title_state(rt, TitleStateSnapshot{false, false, false});
    CHECK(out.applied);
    CHECK(out.continue_found);
    CHECK(!out.continue_enabled);
    CHECK(out.challenge_button_found);
    CHECK(out.badge_found);
    CHECK(!rt.node_enabled(cont_outer));
    CHECK(!rt.node_enabled(cont));
    CHECK(!rt.can_focus(cont));
    CHECK(rt.node_visibility(challenge_outer) == Visibility::Collapsed);
    CHECK(!rt.is_arranged(challenge_outer));
    CHECK(!rt.is_drawn(challenge_outer));
    CHECK(rt.node_visibility(badge) == Visibility::Collapsed);
    CHECK(rt.node_enabled(delete_outer));
    CHECK(rt.node_enabled(delete_inner));

    // challenge_new without challenge_unlocked keeps both challenge widgets
    // collapsed (RefreshChallengeButton gate).
    out = apply_title_state(rt, TitleStateSnapshot{true, false, true});
    CHECK(out.continue_enabled);
    CHECK(rt.node_enabled(cont));
    CHECK(rt.can_focus(cont));
    CHECK(out.challenge_button_visibility == Visibility::Collapsed);
    CHECK(out.badge_visibility == Visibility::Collapsed);
    CHECK(rt.node_visibility(challenge_outer) == Visibility::Collapsed);
    CHECK(rt.node_visibility(badge) == Visibility::Collapsed);
    CHECK(rt.node_enabled(delete_outer));

    // Unlocked, no new badge: button SelfHitTestInvisible (children hit-test),
    // badge Collapsed.
    out = apply_title_state(rt, TitleStateSnapshot{true, true, false});
    CHECK(out.challenge_button_found);
    CHECK(out.badge_found);
    CHECK(out.challenge_button_visibility == Visibility::SelfHitTestInvisible);
    CHECK(out.badge_visibility == Visibility::Collapsed);
    CHECK(rt.node_visibility(challenge_outer) == Visibility::SelfHitTestInvisible);
    CHECK(rt.is_arranged(challenge_outer));
    CHECK(rt.is_drawn(challenge_outer));
    CHECK(!rt.is_hit_testable(challenge_outer));
    CHECK(rt.is_arranged(challenge));
    CHECK(rt.is_drawn(challenge));
    CHECK(rt.can_focus(challenge));
    CHECK(rt.node_visibility(badge) == Visibility::Collapsed);
    CHECK(!rt.is_drawn(badge));

    // Unlocked + new: button visible, badge HitTestInvisible (drawn, not hit).
    out = apply_title_state(rt, TitleStateSnapshot{true, true, true});
    CHECK(out.badge_visibility == Visibility::HitTestInvisible);
    CHECK(rt.node_visibility(badge) == Visibility::HitTestInvisible);
    CHECK(rt.is_arranged(badge));
    CHECK(rt.is_drawn(badge));
    CHECK(!rt.is_hit_testable(badge));
    CHECK(rt.can_focus(challenge));

    // Focus on the challenge button is cleared when it collapses again.
    CHECK(rt.focus_path(kChallengeInner));
    CHECK_EQ(rt.focused(), challenge);
    out = apply_title_state(rt, TitleStateSnapshot{false, false, false});
    CHECK(rt.node_visibility(challenge_outer) == Visibility::Collapsed);
    CHECK(rt.node_visibility(badge) == Visibility::Collapsed);
    CHECK_EQ(rt.focused(), -1);
    CHECK(!rt.can_focus(challenge));
    CHECK(!rt.node_enabled(cont));
    CHECK(rt.node_enabled(delete_outer));

    // Non-title runtime is left alone.
    ScreenRuntime other;
    InstantiateOptions options;
    options.language = "en";
    std::string err;
    REQUIRE(other.load_extracted(catalog, "WB_Setting", options, &err));
    out = apply_title_state(other, TitleStateSnapshot{false, true, true});
    CHECK(!out.applied);
    CHECK(!out.continue_found);
    CHECK(!out.challenge_button_found);
    CHECK(!out.badge_found);
}

TEST_CASE("p18 agent12: flow runtime applies title state on mount, state changes and flow_09.yes")
{
    WidgetCatalog catalog;
    dg::ui::flow::UiFlowRuntime flow;
    REQUIRE(load_flow_fixture(catalog, flow));
    std::string err;

    // title_default: has_save=false, challenge_unlocked=false, challenge_new
    // absent from bindings -> Continue disabled, challenge widgets collapsed.
    REQUIRE(flow.apply_scenario("title_default", &err));
    {
        const ScreenRuntime* rt = flow.top();
        REQUIRE(rt != nullptr);
        REQUIRE(rt->model().source_asset == "WB_Title");
        CHECK(!rt->node_enabled(rt->find_node(kContinueOuter)));
        CHECK(!rt->node_enabled(rt->find_node(kContinueInner)));
        CHECK(!rt->can_focus(rt->find_node(kContinueInner)));
        CHECK(rt->node_visibility(rt->find_node(kChallengeOuter)) ==
              Visibility::Collapsed);
        CHECK(rt->node_visibility(rt->find_node(kChallengeBadge)) ==
              Visibility::Collapsed);
        CHECK(rt->node_enabled(rt->find_node(kDeleteInner)));
        CHECK_EQ(rt->focused(), rt->find_node("Root/VerticalBox_0/Button_NewGame/NavButton"));
    }

    // title_has_save: has_save=true -> Continue enabled and focusable.
    REQUIRE(flow.apply_scenario("title_has_save", &err));
    {
        const ScreenRuntime* rt = flow.top();
        REQUIRE(rt != nullptr);
        CHECK(rt->node_enabled(rt->find_node(kContinueOuter)));
        CHECK(rt->node_enabled(rt->find_node(kContinueInner)));
        CHECK(rt->can_focus(rt->find_node(kContinueInner)));
        CHECK_EQ(flow.state("has_save").truthy(), true);
    }

    // State updates propagate to the mounted title layer.
    flow.set_state("has_save", StateValue::make_bool(false));
    {
        const ScreenRuntime* rt = flow.top();
        REQUIRE(rt != nullptr);
        CHECK(!rt->node_enabled(rt->find_node(kContinueInner)));
        CHECK(!rt->can_focus(rt->find_node(kContinueInner)));
    }
    flow.set_state("has_save", StateValue::make_bool(true));
    CHECK(flow.top()->can_focus(flow.top()->find_node(kContinueInner)));

    // challenge_new missing/null is false: unlocking alone shows the button
    // but keeps the badge collapsed.
    flow.clear_state("challenge_new");
    flow.set_state("challenge_unlocked", StateValue::make_bool(true));
    {
        const ScreenRuntime* rt = flow.top();
        REQUIRE(rt != nullptr);
        CHECK(rt->node_visibility(rt->find_node(kChallengeOuter)) ==
              Visibility::SelfHitTestInvisible);
        CHECK(rt->is_drawn(rt->find_node(kChallengeOuter)));
        CHECK(rt->can_focus(rt->find_node(kChallengeInner)));
        CHECK(rt->node_visibility(rt->find_node(kChallengeBadge)) ==
              Visibility::Collapsed);
        CHECK(!rt->is_drawn(rt->find_node(kChallengeBadge)));
    }
    flow.set_state("challenge_new", StateValue::make_bool(true));
    {
        const ScreenRuntime* rt = flow.top();
        REQUIRE(rt != nullptr);
        CHECK(rt->node_visibility(rt->find_node(kChallengeBadge)) ==
              Visibility::HitTestInvisible);
        CHECK(rt->is_drawn(rt->find_node(kChallengeBadge)));
        CHECK(!rt->is_hit_testable(rt->find_node(kChallengeBadge)));
    }
    flow.clear_state("challenge_new");
    CHECK(flow.top()->node_visibility(flow.top()->find_node(kChallengeBadge)) ==
          Visibility::Collapsed);
    flow.clear_state("challenge_unlocked");
    CHECK(flow.top()->node_visibility(flow.top()->find_node(kChallengeOuter)) ==
          Visibility::Collapsed);
    CHECK(!flow.top()->can_focus(flow.top()->find_node(kChallengeInner)));

    // flow_09 delete save: title.delete_save -> confirm -> yes clears
    // has_save/has_challenge_save and pops; Continue becomes disabled again.
    REQUIRE(flow.state("has_save").truthy());
    dg::ui::flow::FlowDispatchResult r = flow.dispatch("title.delete_save");
    CHECK(r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_09.delete_save"));
    CHECK_EQ(flow.stack_screens(),
             std::vector<std::string>({"title", "settings_confirm"}));
    CHECK_EQ(flow.state("confirm_context").string_value, std::string("delete_save"));
    // Title layer below the dialog already reflects has_save=true.
    CHECK(flow.layer(0)->node_enabled(flow.layer(0)->find_node(kContinueInner)));

    r = flow.dispatch("settings_confirm.yes");
    CHECK(r.accepted);
    CHECK_EQ(r.rule_id, std::string("flow_09.yes"));
    CHECK_EQ(flow.stack_screens(), std::vector<std::string>({"title"}));
    CHECK(!flow.state("has_save").truthy());
    CHECK(!flow.state("has_challenge_save").truthy());
    {
        const ScreenRuntime* rt = flow.top();
        REQUIRE(rt != nullptr);
        REQUIRE(rt->model().source_asset == "WB_Title");
        CHECK(!rt->node_enabled(rt->find_node(kContinueOuter)));
        CHECK(!rt->node_enabled(rt->find_node(kContinueInner)));
        CHECK(!rt->can_focus(rt->find_node(kContinueInner)));
        CHECK(rt->is_drawn(rt->find_node(kContinueInner)));
        CHECK(rt->node_visibility(rt->find_node(kChallengeOuter)) ==
              Visibility::Collapsed);
        CHECK(rt->node_visibility(rt->find_node(kChallengeBadge)) ==
              Visibility::Collapsed);
        CHECK(rt->focused() != rt->find_node(kContinueInner));
    }
}

#if defined(DG_UI_HAVE_REAL_ASSETS)
namespace {

bool real_asset_file_exists(const std::string& path)
{
    std::ifstream in(path, std::ios::binary);
    return static_cast<bool>(in);
}

}  // namespace

TEST_CASE("p18 agent12: real renderer draws disabled Continue differently while enabling restores baseline")
{
    using namespace dg::ui::real;
    const std::string pack_dir = "C:/dgps4-cache/bundle";
    const std::string pages_dir = "C:/dgps4-cache/analysis/fonts/atlas";
    const std::string nested_dir = pack_dir + "/packs";
    const bool flat_packs = real_asset_file_exists(pack_dir + "/ui.dgpack") &&
                            real_asset_file_exists(pack_dir + "/textures.dgpack");
    const bool nested_packs =
        real_asset_file_exists(nested_dir + "/ui.dgpack") &&
        real_asset_file_exists(nested_dir + "/textures.dgpack");
    if ((!flat_packs && !nested_packs) ||
        !real_asset_file_exists(pages_dir + "/font_atlas_000.r8")) {
        std::printf("         [note] skipped: external UI bundle or font atlas pages not present\n");
        return;
    }

    WidgetCatalog catalog;
    REQUIRE(load_catalog(catalog));
    FontAtlasRuntime fonts;
    DgTextureLibrary textures;
    std::string err;
    REQUIRE(fonts.open(repo_file("analysis/fonts/font_atlas_manifest.json"),
                       repo_file("data/ui/font_manifest.json"), pages_dir, &err));
    REQUIRE(textures.open(pack_dir,
                          repo_file("analysis/ui/runtime/ui_texture_index.json"), &err));

    ScreenRuntime rt;
    rt.set_text_measure(make_real_text_measure(fonts));
    REQUIRE(load_title(catalog, rt));
    rt.set_viewport(960.0f, 540.0f);
    rt.set_scale_mode(ScaleMode::Fit);
    CHECK(rt.focus_first());

    // Disabled Continue (has_save=false, matching title_default).
    apply_title_state(rt, TitleStateSnapshot{false, false, false});
    std::uint64_t disabled_hash = 0;
    {
        SoftwareQuadSink sink(960, 540, 0x101018FFu);
        RealScreenRenderer renderer(sink, textures, fonts);
        std::string render_err;
        CHECK_MSG(renderer.render(rt, RealRenderOptions{}, &render_err), render_err);
        const RealRenderStats st = renderer.stats();
        CHECK_EQ(st.placeholder_quads, 0u);
        CHECK_EQ(st.unresolved_brushes, 0u);
        CHECK_EQ(st.unresolved_resources.size(), static_cast<std::size_t>(0));
        CHECK_EQ(st.texture_upload_failures, 0u);
        CHECK_EQ(st.glyph_page_failures, 0u);
        CHECK_EQ(st.video_brushes, 1u);
        CHECK_EQ(st.nodes_visited, 54u);
        CHECK_EQ(st.texture_quads, 12u);
        CHECK_EQ(st.glyph_quads, 119u);
        CHECK_EQ(st.text_blocks, 12u);
        disabled_hash = sink.fnv1a64();
        CHECK(disabled_hash != 0u);
        fonts.release_textures(sink);
    }

    // Enabled Continue (has_save=true, matching title_has_save). The pre-a12
    // baseline hash was 0xCBEC7AA0624A2798 (linear floats packed directly); the
    // p88 owner sRGB-hex color fix changed the rendered frame to the value
    // below (verified against the original capture's FF005A enabled label).
    apply_title_state(rt, TitleStateSnapshot{true, false, false});
    std::uint64_t enabled_hash = 0;
    {
        SoftwareQuadSink sink(960, 540, 0x101018FFu);
        DgTextureLibrary lib2;
        CHECK_MSG(lib2.open(pack_dir,
                            repo_file("analysis/ui/runtime/ui_texture_index.json"), &err),
                  err);
        RealScreenRenderer renderer(sink, lib2, fonts);
        std::string render_err;
        CHECK_MSG(renderer.render(rt, RealRenderOptions{}, &render_err), render_err);
        const RealRenderStats st = renderer.stats();
        CHECK_EQ(st.placeholder_quads, 0u);
        CHECK_EQ(st.unresolved_brushes, 0u);
        CHECK_EQ(st.nodes_visited, 54u);
        CHECK_EQ(st.texture_quads, 12u);
        CHECK_EQ(st.glyph_quads, 119u);
        enabled_hash = sink.fnv1a64();
        fonts.release_textures(sink);
    }
    CHECK(enabled_hash != disabled_hash);
    CHECK_EQ(enabled_hash, static_cast<std::uint64_t>(0x27E00E9446DA95E8ULL));
}
#endif  // DG_UI_HAVE_REAL_ASSETS
