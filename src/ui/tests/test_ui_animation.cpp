// Wave-5 UMG widget animation playback tests against the committed original
// extracted layout documents (analysis/ui/layouts/widgets/**, 101 layouts).
// Covers the real recovered animation inventory and the p18-helper animation
// parity gaps: scale-only 2D transform sections, root-UserWidget binding
// remapping, absolute RenderOpacity on base-0 widgets, BlurStrength and
// visibility channels, single-channel translation, and full-layout application
// with zero unresolved targets.
#include <algorithm>
#include <cmath>
#include <map>
#include <string>
#include <vector>

#include "test_framework.h"
#include "ui/flow/ui_animation.h"
#include "ui/runtime/ui_catalog.h"
#include "ui/runtime/ui_screen_runtime.h"

using namespace dg::ui;
using namespace dg::ui::flow;

#ifndef DG_UI_REPO_ROOT
#define DG_UI_REPO_ROOT "."
#endif

namespace {

bool load_repo_catalog(WidgetCatalog& catalog, std::string* err = nullptr)
{
    std::string local;
    const bool ok = catalog.load_repo(DG_UI_REPO_ROOT, &local);
    if (err != nullptr) {
        *err = local;
    }
    return ok;
}

std::vector<WidgetAnimation> animations_of(WidgetCatalog& catalog, const std::string& asset)
{
    std::string err;
    const JsonValue* doc = catalog.document(asset, &err);
    CHECK_MSG(doc != nullptr, asset + ": " + err);
    return parse_widget_animations(*doc);
}

bool load_runtime(WidgetCatalog& catalog, ScreenRuntime& rt, const std::string& asset)
{
    std::string err;
    if (!rt.load_extracted(catalog, asset, InstantiateOptions{}, &err)) {
        ::testfw::fail(__FILE__, __LINE__, asset + ": " + err);
    }
    return true;
}

const TransformTrack* find_transform_track(const WidgetAnimation& anim, const std::string& widget)
{
    for (const TransformTrack& t : anim.transform_tracks) {
        if (t.widget_name == widget) {
            return &t;
        }
    }
    return nullptr;
}

const FloatTrack* find_float_track(const WidgetAnimation& anim, const std::string& widget,
                                   const std::string& property)
{
    for (const FloatTrack& t : anim.float_tracks) {
        if (t.widget_name == widget && t.property == property) {
            return &t;
        }
    }
    return nullptr;
}

LayerAnimationState sample_one(const WidgetAnimation& anim, double seconds)
{
    std::vector<ActiveAnimationRef> active;
    ActiveAnimationRef ref;
    ref.animation = &anim;
    ref.time_seconds = seconds;
    active.push_back(ref);
    return sample_animation_state(active, {});
}

// Applies `state` to `rt`, asserts no unresolved target and returns the
// unresolved list for further checks.
std::vector<std::string> apply_state(ScreenRuntime& rt, const LayerAnimationState& state,
                                     LayerAnimationState* previous)
{
    std::vector<std::string> unresolved;
    apply_animation_state(rt, state, previous, &unresolved);
    return unresolved;
}

}  // namespace

TEST_CASE("p18_agent33_animation_inventory_77_anims_all_parse_nonempty")
{
    WidgetCatalog catalog;
    std::string err;
    CHECK_MSG(load_repo_catalog(catalog, &err), err);
    CHECK_EQ(catalog.packages().size(), static_cast<std::size_t>(101));

    int animated_assets = 0;
    int anim_count = 0;
    int empty_count = 0;
    int float_tracks = 0;
    int transform_tracks = 0;
    int visibility_tracks = 0;
    int opacity_tracks = 0;
    int blur_tracks = 0;
    for (const CatalogPackage& pkg : catalog.packages()) {
        const std::vector<WidgetAnimation> anims = animations_of(catalog, pkg.asset_name);
        if (!anims.empty()) {
            ++animated_assets;
        }
        for (const WidgetAnimation& a : anims) {
            ++anim_count;
            if (a.empty()) {
                ++empty_count;
            }
            float_tracks += static_cast<int>(a.float_tracks.size());
            transform_tracks += static_cast<int>(a.transform_tracks.size());
            visibility_tracks += static_cast<int>(a.visibility_tracks.size());
            for (const FloatTrack& t : a.float_tracks) {
                if (t.property == "RenderOpacity") {
                    ++opacity_tracks;
                } else if (t.property == "BlurStrength") {
                    ++blur_tracks;
                }
            }
        }
    }
    CHECK_EQ(animated_assets, 33);
    CHECK_EQ(anim_count, 77);
    // One recovered WidgetAnimation is authored empty in the source package:
    // WB_Coin Out_INST has zero bindings/tracks (verified in the layout JSON).
    CHECK_EQ(empty_count, 1);
    {
        const std::vector<WidgetAnimation> coin_anims = animations_of(catalog, "WB_Coin");
        const WidgetAnimation* out = find_animation(coin_anims, "Out_INST");
        CHECK(out != nullptr);
        CHECK(out->empty());
    }
    CHECK_EQ(float_tracks, 97);
    CHECK_EQ(opacity_tracks, 94);
    CHECK_EQ(blur_tracks, 3);
    CHECK_EQ(transform_tracks, 83);
    CHECK_EQ(visibility_tracks, 3);
}

TEST_CASE("p18_agent33_scale_only_transform_sections_parsed_and_sampled")
{
    WidgetCatalog catalog;
    std::string err;
    CHECK_MSG(load_repo_catalog(catalog, &err), err);

    struct Expect {
        const char* asset;
        const char* anim;
        const char* widget;
        double start_value;
        double end_value;
        double last_key_frame;
    };
    const Expect cases[] = {
        {"WB_Common_Frame", "FadeIn_INST", "Frame", 1.06, 1.0, 30000.0},
        {"WB_Common_Frame", "FadeOut_INST", "Frame", 1.0, 1.06, 30000.0},
        {"WB_GameMenu", "In_INST", "WB_Common_Frame", 1.05, 1.0, 16800.0},
        {"WB_GameMenu", "Out_INST", "Root", 1.0, 0.97, 12000.0},
        {"WB_GameOver", "FadeIn_INST", "Frame", 1.06, 1.0, 30000.0},
        {"WB_GameOver", "FadeOut_INST", "Frame", 1.0, 1.06, 30000.0},
    };
    for (const Expect& c : cases) {
        const std::vector<WidgetAnimation> anims = animations_of(catalog, c.asset);
        const WidgetAnimation* anim = find_animation(anims, c.anim);
        CHECK_MSG(anim != nullptr, std::string(c.asset) + " missing anim " + c.anim);
        const TransformTrack* tt = find_transform_track(*anim, c.widget);
        CHECK_MSG(tt != nullptr, std::string(c.asset) + ":" + c.anim + " missing transform track " +
                                      c.widget);
        CHECK(!tt->scale_x.empty());
        CHECK(!tt->scale_y.empty());
        CHECK(tt->translation_x.empty());
        CHECK(!tt->empty());
        // Animation ticks are 60000/s; scale keys start at frame 0.
        CHECK_NEAR(tt->scale_x.sample(0.0), c.start_value, 1e-4);
        CHECK_NEAR(tt->scale_x.sample(c.last_key_frame), c.end_value, 1e-4);
        CHECK_NEAR(tt->scale_y.sample(0.0), c.start_value, 1e-4);
        CHECK_NEAR(tt->scale_y.sample(c.last_key_frame), c.end_value, 1e-4);
        // Sampling through the seconds helper reaches the scale track.
        const LayerAnimationState at_zero = sample_one(*anim, 0.0);
        CHECK_EQ(at_zero.transforms.count(c.widget), static_cast<std::size_t>(1));
        CHECK_NEAR(at_zero.transforms.at(c.widget).scale.x, c.start_value, 1e-4);
    }

    // Constant-interpolated scale keys of WB_MainGame_SkillCard_Draw.
    {
        const std::vector<WidgetAnimation> anims =
            animations_of(catalog, "WB_MainGame_SkillCard_Draw");
        const WidgetAnimation* anim = find_animation(anims, "ChangeToCard_INST");
        CHECK(anim != nullptr);
        const TransformTrack* tt = find_transform_track(*anim, "Image");
        CHECK(tt != nullptr);
        CHECK(!tt->scale_x.empty());
        CHECK(!tt->scale_y.empty());
        CHECK_NEAR(tt->scale_x.sample(0.0), 1.39, 1e-4);
        CHECK_NEAR(tt->scale_x.sample(6000.0), 1.02, 1e-4);
        CHECK_NEAR(tt->scale_y.sample(0.0), 0.4, 1e-4);
        CHECK_NEAR(tt->scale_y.sample(6000.0), 0.98, 1e-4);
        CHECK_NEAR(tt->scale_x.sample(18000.0), 1.0, 1e-4);
        CHECK_NEAR(tt->scale_y.sample(18000.0), 1.0, 1e-4);
        // Sampling through the animation timing helper: 0.3 s -> frame 18000.
        LayerAnimationState state = sample_one(*anim, 0.3);
        CHECK_EQ(state.transforms.count("Image"), static_cast<std::size_t>(1));
        CHECK_NEAR(state.transforms.at("Image").scale.x, 1.0, 1e-4);
        CHECK_NEAR(state.transforms.at("Image").scale.y, 1.0, 1e-4);
    }
}

TEST_CASE("p18_agent33_root_userwidget_bindings_remap_to_root_node")
{
    WidgetCatalog catalog;
    std::string err;
    CHECK_MSG(load_repo_catalog(catalog, &err), err);

    // Every parsed track target must be a widget node of its own layout; the
    // 14 bindings flagged is_root_widget resolve to the document root widget
    // (which is not always named "Root": CanvasPanel_12, Overlay_24, ...).
    int track_targets = 0;
    int remapped_root_targets = 0;
    std::vector<std::string> unresolved;
    for (const CatalogPackage& pkg : catalog.packages()) {
        const JsonValue* doc = catalog.document(pkg.asset_name, &err);
        CHECK_MSG(doc != nullptr, pkg.asset_name + ": " + err);
        std::vector<std::string> names;
        if (const JsonValue* ws = doc->find("widgets"); ws != nullptr && ws->is_array()) {
            for (const JsonValue& w : ws->array_items) {
                if (w.is_object()) {
                    names.push_back(w.get_string("name", ""));
                }
            }
        }
        if (names.empty()) {
            continue;  // e.g. WB_OverkillBonus (native C++ WidgetTree, 0 blueprint widgets)
        }
        std::string root = doc->get_string("root_widget", "");
        if (root.empty()) {
            root = names.front();
        }
        CHECK(!root.empty());
        for (const WidgetAnimation& a : parse_widget_animations(*doc)) {
            std::vector<std::string> targets;
            for (const FloatTrack& t : a.float_tracks) {
                targets.push_back(t.widget_name);
            }
            for (const TransformTrack& t : a.transform_tracks) {
                targets.push_back(t.widget_name);
            }
            for (const VisibilityTrack& t : a.visibility_tracks) {
                targets.push_back(t.widget_name);
            }
            for (const std::string& t : targets) {
                ++track_targets;
                if (std::find(names.begin(), names.end(), t) == names.end()) {
                    unresolved.push_back(pkg.asset_name + ":" + a.name + ":" + t);
                }
                if (t == root) {
                    ++remapped_root_targets;
                }
            }
        }
    }
    CHECK_MSG(unresolved.empty(), unresolved.empty() ? "" : unresolved.front());
    CHECK(track_targets > 0);
    CHECK(remapped_root_targets >= 14);

    // Specific recovered root bindings.
    {
        const std::vector<WidgetAnimation> anims = animations_of(catalog, "WB_Title");
        const WidgetAnimation* fade = find_animation(anims, "FadeOut_INST");
        CHECK(fade != nullptr);
        const FloatTrack* root_op = find_float_track(*fade, "Root", "RenderOpacity");
        CHECK(root_op != nullptr);
        CHECK(!root_op->curve.empty());
        CHECK_NEAR(root_op->curve.sample(15000.0), 1.0, 1e-4);
        CHECK_NEAR(root_op->curve.sample(180000.0), 0.0, 1e-4);
        CHECK(find_float_track(*fade, "WB_Title_C_67", "RenderOpacity") == nullptr);
    }
    {
        const std::vector<WidgetAnimation> anims = animations_of(catalog, "WB_AutoSaveToast");
        const WidgetAnimation* in = find_animation(anims, "In_INST");
        CHECK(in != nullptr);
        CHECK(find_float_track(*in, "Root", "RenderOpacity") != nullptr);
        CHECK(find_transform_track(*in, "Overlay_Toast") != nullptr);
    }
    {
        const std::vector<WidgetAnimation> anims =
            animations_of(catalog, "WB_SearchLevelRoundBanner");
        const WidgetAnimation* out = find_animation(anims, "Out_INST");
        CHECK(out != nullptr);
        CHECK(find_float_track(*out, "Root", "RenderOpacity") != nullptr);
    }
    {
        const std::vector<WidgetAnimation> anims = animations_of(catalog, "WB_Choise");
        const WidgetAnimation* fade = find_animation(anims, "FadeOut_INST");
        CHECK(fade != nullptr);
        CHECK(find_float_track(*fade, "CanvasPanel_12", "RenderOpacity") != nullptr);
    }
    {
        const std::vector<WidgetAnimation> anims = animations_of(catalog, "WB_Coin");
        const WidgetAnimation* in = find_animation(anims, "In_INST");
        CHECK(in != nullptr);
        // Root translation X has two keys (-500 -> 0 at frame 33000) and the
        // root RenderOpacity fades in 15000 -> 21000.
        const TransformTrack* tt = find_transform_track(*in, "Overlay_24");
        CHECK(tt != nullptr);
        CHECK(!tt->translation_x.empty());
        CHECK_NEAR(tt->translation_x.sample(15000.0), -500.0, 1e-4);
        CHECK_NEAR(tt->translation_x.sample(33000.0), 0.0, 1e-4);
    }
}

TEST_CASE("p18_agent33_absolute_opacity_lifts_base_zero_widgets")
{
    WidgetCatalog catalog;
    std::string err;
    CHECK_MSG(load_repo_catalog(catalog, &err), err);

    ScreenRuntime rt;
    CHECK(load_runtime(catalog, rt, "WB_Title"));
    const int black = rt.find_node("Root/Black");
    CHECK(black >= 0);
    const std::vector<WidgetAnimation> anims = animations_of(catalog, "WB_Title");
    const WidgetAnimation* black_in = find_animation(anims, "BlackIn_INST");
    CHECK(black_in != nullptr);
    // Authored RenderOpacity=0 widget is invisible before the animation.
    CHECK_NEAR(rt.layout().opacity[static_cast<std::size_t>(black)], 0.0, 1e-6);

    LayerAnimationState prev;
    // t=0: track sample 0, opacity override 0.
    LayerAnimationState s0 = sample_one(*black_in, 0.0);
    CHECK_EQ(s0.opacity.count("Black"), static_cast<std::size_t>(1));
    CHECK_NEAR(s0.opacity.at("Black"), 0.0, 1e-6);
    // Backward-compatible multiplicative map stays populated.
    CHECK_EQ(s0.opacity_scale.count("Black"), static_cast<std::size_t>(1));
    CHECK_NEAR(s0.opacity_scale.at("Black"), 0.0, 1e-6);
    CHECK(apply_state(rt, s0, &prev).empty());
    CHECK_NEAR(rt.layout().opacity[static_cast<std::size_t>(black)], 0.0, 1e-6);

    // t=0.5 s -> frame 30000 -> cubic auto sample 0.5.
    LayerAnimationState s_mid = sample_one(*black_in, 0.5);
    CHECK_NEAR(s_mid.opacity.at("Black"), 0.5, 1e-4);
    CHECK(apply_state(rt, s_mid, &prev).empty());
    CHECK_NEAR(rt.layout().opacity[static_cast<std::size_t>(black)], 0.5, 1e-4);

    // t=1.0 s -> frame 60000 (end) -> fully opaque even though base is 0.
    LayerAnimationState s_end = sample_one(*black_in, 1.0);
    CHECK_NEAR(s_end.opacity.at("Black"), 1.0, 1e-4);
    CHECK(apply_state(rt, s_end, &prev).empty());
    CHECK_NEAR(rt.layout().opacity[static_cast<std::size_t>(black)], 1.0, 1e-4);

    // Removing the animation restores the authored 0 opacity.
    LayerAnimationState empty;
    CHECK(apply_state(rt, empty, &prev).empty());
    CHECK_NEAR(rt.layout().opacity[static_cast<std::size_t>(black)], 0.0, 1e-6);

    // Legacy multiplicative API is unchanged: scaling a base-0 widget is 0.
    CHECK(rt.set_opacity_scale("Root/Black", 1.0f));
    CHECK_NEAR(rt.layout().opacity[static_cast<std::size_t>(black)], 0.0, 1e-6);
    CHECK(rt.clear_opacity_scale("Root/Black"));
    // Absolute override lifts it directly.
    CHECK(rt.set_render_opacity("Root/Black", 0.75f));
    CHECK_NEAR(rt.layout().opacity[static_cast<std::size_t>(black)], 0.75, 1e-5);
    CHECK(rt.clear_render_opacity("Root/Black"));
    CHECK_NEAR(rt.layout().opacity[static_cast<std::size_t>(black)], 0.0, 1e-6);

    // WB_MainGame_RunSkill Overlay_18/Dark (base 0) Start_INST keys at frame
    // 18000 -> 0.0, 60000 -> 0.3, 135000 -> 0.2969.
    {
        ScreenRuntime run;
        CHECK(load_runtime(catalog, run, "WB_MainGame_RunSkill"));
        const int dark = run.find_node("Overlay_18/Dark");
        CHECK(dark >= 0);
        CHECK_NEAR(run.layout().opacity[static_cast<std::size_t>(dark)], 0.0, 1e-6);
        const std::vector<WidgetAnimation> r_anims =
            animations_of(catalog, "WB_MainGame_RunSkill");
        const WidgetAnimation* start = find_animation(r_anims, "Start_INST");
        CHECK(start != nullptr);
        LayerAnimationState rprev;
        LayerAnimationState s = sample_one(*start, 1.0);  // frame 60000
        CHECK_NEAR(s.opacity.at("Dark"), 0.3, 1e-4);
        CHECK(apply_state(run, s, &rprev).empty());
        CHECK_NEAR(run.layout().opacity[static_cast<std::size_t>(dark)], 0.3, 1e-4);
        LayerAnimationState empty2;
        CHECK(apply_state(run, empty2, &rprev).empty());
        CHECK_NEAR(run.layout().opacity[static_cast<std::size_t>(dark)], 0.0, 1e-6);
    }
}

TEST_CASE("p18_agent33_transform_and_opacity_state_applied_and_cleared")
{
    WidgetCatalog catalog;
    std::string err;
    CHECK_MSG(load_repo_catalog(catalog, &err), err);

    ScreenRuntime rt;
    CHECK(load_runtime(catalog, rt, "WB_Common_Frame"));
    const int frame = rt.find_node("Overlay_0/Frame");
    CHECK(frame >= 0);
    const std::vector<WidgetAnimation> anims = animations_of(catalog, "WB_Common_Frame");
    const WidgetAnimation* fade_in = find_animation(anims, "FadeIn_INST");
    CHECK(fade_in != nullptr);

    LayerAnimationState prev;
    LayerAnimationState s = sample_one(*fade_in, 0.0);
    CHECK_EQ(s.transforms.count("Frame"), static_cast<std::size_t>(1));
    CHECK_NEAR(s.transforms.at("Frame").scale.x, 1.06, 1e-4);
    CHECK_NEAR(s.transforms.at("Frame").scale.y, 1.06, 1e-4);
    CHECK(apply_state(rt, s, &prev).empty());
    CHECK(rt.model().nodes[static_cast<std::size_t>(frame)].render_transform.present);
    CHECK_NEAR(rt.model().nodes[static_cast<std::size_t>(frame)].render_transform.scale.x, 1.06,
               1e-4);

    LayerAnimationState empty;
    CHECK(apply_state(rt, empty, &prev).empty());
    CHECK(!rt.model().nodes[static_cast<std::size_t>(frame)].render_transform.present);
    CHECK_NEAR(rt.model().nodes[static_cast<std::size_t>(frame)].render_transform.scale.x, 1.0,
               1e-6);

    // WB_GameMenu Out_INST scales the root node (scale-only transform).
    {
        ScreenRuntime gm;
        CHECK(load_runtime(catalog, gm, "WB_GameMenu"));
        const int root = gm.find_node("Root");
        CHECK(root >= 0);
        const std::vector<WidgetAnimation> gm_anims = animations_of(catalog, "WB_GameMenu");
        const WidgetAnimation* out = find_animation(gm_anims, "Out_INST");
        CHECK(out != nullptr);
        LayerAnimationState gprev;
        LayerAnimationState gs = sample_one(*out, 0.2);  // frame 12000 -> 0.97
        CHECK_EQ(gs.transforms.count("Root"), static_cast<std::size_t>(1));
        CHECK_NEAR(gs.transforms.at("Root").scale.x, 0.97, 1e-4);
        CHECK(apply_state(gm, gs, &gprev).empty());
        CHECK_NEAR(gm.model().nodes[static_cast<std::size_t>(root)].render_transform.scale.x, 0.97,
                   1e-4);
    }
}

TEST_CASE("p18_agent33_blur_strength_channel_sampled_applied_and_cleared")
{
    WidgetCatalog catalog;
    std::string err;
    CHECK_MSG(load_repo_catalog(catalog, &err), err);

    ScreenRuntime rt;
    CHECK(load_runtime(catalog, rt, "WB_MainGame_RunSkill"));
    const int blur = rt.find_node("Overlay_18/BackgroundBlur_27");
    CHECK(blur >= 0);
    CHECK_NEAR(rt.model().nodes[static_cast<std::size_t>(blur)].blur_strength, 0.0, 1e-6);

    const std::vector<WidgetAnimation> anims = animations_of(catalog, "WB_MainGame_RunSkill");
    const WidgetAnimation* start = find_animation(anims, "Start_Full_INST");
    CHECK(start != nullptr);
    // Start_Full_INST BlurStrength keys: 9000 -> 0.0, 50000 -> 3.5,
    // 129000 -> 3.5, 180000 -> 0.0 (ticks/60000).
    LayerAnimationState prev;
    LayerAnimationState mid = sample_one(*start, 0.5);  // frame 30000
    CHECK_EQ(mid.blur_strength.count("BackgroundBlur_27"), static_cast<std::size_t>(1));
    const double mid_val = mid.blur_strength.at("BackgroundBlur_27");
    CHECK(mid_val > 0.0);
    CHECK(mid_val < 3.5);
    const FloatTrack* ft = find_float_track(*start, "BackgroundBlur_27", "BlurStrength");
    CHECK(ft != nullptr);
    CHECK_NEAR(mid_val, ft->curve.sample(30000.0), 1e-5);
    CHECK(apply_state(rt, mid, &prev).empty());
    CHECK_NEAR(rt.model().nodes[static_cast<std::size_t>(blur)].blur_strength, mid_val, 1e-5);

    LayerAnimationState plateau = sample_one(*start, 1.5);  // frame 90000 -> 3.5
    CHECK_NEAR(plateau.blur_strength.at("BackgroundBlur_27"), 3.5, 1e-4);
    CHECK(apply_state(rt, plateau, &prev).empty());
    CHECK_NEAR(rt.model().nodes[static_cast<std::size_t>(blur)].blur_strength, 3.5, 1e-4);

    LayerAnimationState end = sample_one(*start, 3.0);  // frame 180000 -> 0.0
    CHECK_NEAR(end.blur_strength.at("BackgroundBlur_27"), 0.0, 1e-4);

    LayerAnimationState empty;
    CHECK(apply_state(rt, empty, &prev).empty());
    CHECK_NEAR(rt.model().nodes[static_cast<std::size_t>(blur)].blur_strength, 0.0, 1e-6);

    // Finish_INST keys: 5000 -> 3.5, 56000 -> 0.0.
    const WidgetAnimation* finish = find_animation(anims, "Finish_INST");
    CHECK(finish != nullptr);
    LayerAnimationState fs = sample_one(*finish, 0.0);
    CHECK_NEAR(fs.blur_strength.at("BackgroundBlur_27"), 3.5, 1e-4);
    LayerAnimationState fs_end = sample_one(*finish, 56000.0 / 60000.0);
    CHECK_NEAR(fs_end.blur_strength.at("BackgroundBlur_27"), 0.0, 1e-4);
}

TEST_CASE("p18_agent33_single_channel_translation_and_rotation_channels")
{
    WidgetCatalog catalog;
    std::string err;
    CHECK_MSG(load_repo_catalog(catalog, &err), err);

    // WB_MainGame_SkillCard Error_INST animates Overlay_13 Translation with a
    // single (X) channel: keys 0 -> 0, 3000 -> 10, 9000 -> 0.
    {
        const std::vector<WidgetAnimation> anims = animations_of(catalog, "WB_MainGame_SkillCard");
        const WidgetAnimation* error = find_animation(anims, "Error_INST");
        CHECK(error != nullptr);
        const TransformTrack* tt = find_transform_track(*error, "Overlay_13");
        CHECK(tt != nullptr);
        CHECK(!tt->translation_x.empty());
        CHECK(tt->translation_y.empty());
        CHECK_NEAR(tt->translation_x.sample(0.0), 0.0, 1e-4);
        CHECK_NEAR(tt->translation_x.sample(3000.0), 10.0, 1e-4);
        CHECK_NEAR(tt->translation_x.sample(9000.0), 0.0, 1e-4);
        CHECK_NEAR(tt->translation_x.sample(1500.0), 5.0, 1e-3);  // cubic auto midpoint
        ScreenRuntime rt;
        CHECK(load_runtime(catalog, rt, "WB_MainGame_SkillCard"));
        const int root = rt.find_node("Overlay_13");
        CHECK(root >= 0);
        LayerAnimationState prev;
        LayerAnimationState s = sample_one(*error, 3000.0 / 60000.0);
        CHECK(apply_state(rt, s, &prev).empty());
        const RenderTransformData& rtd =
            rt.model().nodes[static_cast<std::size_t>(root)].render_transform;
        CHECK(rtd.present);
        CHECK_NEAR(rtd.translation.x, 10.0, 1e-4);
        CHECK_NEAR(rtd.translation.y, 0.0, 1e-6);
    }

    // WB_Boot Start_INST rotates Root/Fam 0 -> 90 deg over the last 30000
    // ticks and also animates RenderOpacity/Translation/Scale.
    {
        const std::vector<WidgetAnimation> anims = animations_of(catalog, "WB_Boot");
        const WidgetAnimation* start = find_animation(anims, "Start_INST");
        CHECK(start != nullptr);
        const TransformTrack* tt = find_transform_track(*start, "Fam");
        CHECK(tt != nullptr);
        CHECK(!tt->rotation.empty());
        CHECK_NEAR(tt->rotation.sample(300000.0), 0.0, 1e-4);
        CHECK_NEAR(tt->rotation.sample(330000.0), 90.0, 1e-4);
        CHECK_NEAR(tt->scale_x.sample(330000.0), 0.0, 1e-4);
        ScreenRuntime rt;
        CHECK(load_runtime(catalog, rt, "WB_Boot"));
        const int fam = rt.find_node("Root/Fam");
        CHECK(fam >= 0);
        LayerAnimationState prev;
        LayerAnimationState s = sample_one(*start, 330000.0 / 60000.0);
        CHECK_NEAR(s.opacity.at("Fam"), 0.0, 1e-4);
        CHECK(apply_state(rt, s, &prev).empty());
        const RenderTransformData& rtd = rt.model().nodes[static_cast<std::size_t>(fam)].render_transform;
        CHECK(rtd.present);
        CHECK_NEAR(rtd.angle, 90.0, 1e-4);
    }
}

TEST_CASE("p18_agent33_visibility_tracks_and_multi_animation_merge")
{
    WidgetCatalog catalog;
    std::string err;
    CHECK_MSG(load_repo_catalog(catalog, &err), err);

    // WB_InteractInputButton FadeOut_INST: Overlay_31 visibility keys
    // 0 -> 4 (SelfHitTestInvisible), 15000 -> 1 (Collapsed).
    {
        ScreenRuntime rt;
        CHECK(load_runtime(catalog, rt, "WB_InteractInputButton"));
        const int overlay = rt.find_node("CanvasPanel_24/Overlay_31");
        CHECK(overlay >= 0);
        CHECK(rt.node_visibility(overlay) == Visibility::Collapsed);
        const std::vector<WidgetAnimation> anims = animations_of(catalog, "WB_InteractInputButton");
        const WidgetAnimation* fade_out = find_animation(anims, "FadeOut_INST");
        CHECK(fade_out != nullptr);
        LayerAnimationState prev;
        LayerAnimationState s0 = sample_one(*fade_out, 0.0);
        CHECK_EQ(s0.visibility.count("Overlay_31"), static_cast<std::size_t>(1));
        CHECK(s0.visibility.at("Overlay_31") == Visibility::SelfHitTestInvisible);
        CHECK(apply_state(rt, s0, &prev).empty());
        CHECK(rt.node_visibility(overlay) == Visibility::SelfHitTestInvisible);
        LayerAnimationState s_end = sample_one(*fade_out, 0.25);
        CHECK(s_end.visibility.at("Overlay_31") == Visibility::Collapsed);
        CHECK(apply_state(rt, s_end, &prev).empty());
        CHECK(rt.node_visibility(overlay) == Visibility::Collapsed);
    }

    // Two concurrently active animations combine: WB_MainGame_RunSkill
    // Start_INST (Dark opacity+blur) and Finish_INST (DarkFade opacity).
    {
        const std::vector<WidgetAnimation> anims = animations_of(catalog, "WB_MainGame_RunSkill");
        const WidgetAnimation* a = find_animation(anims, "Start_INST");
        const WidgetAnimation* b = find_animation(anims, "Finish_INST");
        CHECK(a != nullptr && b != nullptr);
        std::vector<ActiveAnimationRef> active;
        ActiveAnimationRef ra;
        ra.animation = a;
        ra.time_seconds = 1.0;  // Dark -> 0.3, blur 3.5
        ActiveAnimationRef rb;
        rb.animation = b;
        rb.time_seconds = 0.5;  // DarkFade 0 -> ~0.5, Dark -> 0 at 56000
        active.push_back(ra);
        active.push_back(rb);
        LayerAnimationState merged = sample_animation_state(active, {});
        CHECK(merged.opacity_scale.count("Dark") == 1);
        CHECK(merged.opacity.count("DarkFade") == 1);
        // Animation order: `b` (Finish_INST) is sampled after `a` and wins for
        // the shared Dark opacity / BackgroundBlur_27 blur channels.
        const FloatTrack* b_dark = find_float_track(*b, "Dark", "RenderOpacity");
        const FloatTrack* b_blur = find_float_track(*b, "BackgroundBlur_27", "BlurStrength");
        CHECK(b_dark != nullptr && b_blur != nullptr);
        CHECK_NEAR(merged.opacity.at("Dark"), b_dark->curve.sample(30000.0), 1e-5);
        CHECK_NEAR(merged.blur_strength.at("BackgroundBlur_27"), b_blur->curve.sample(30000.0),
                   1e-5);
        // Backward-compatible scale map is the product of both tracks' values.
        const FloatTrack* a_dark = find_float_track(*a, "Dark", "RenderOpacity");
        CHECK(a_dark != nullptr);
        CHECK_NEAR(merged.opacity_scale.at("Dark"),
                   a_dark->curve.sample(60000.0) * b_dark->curve.sample(30000.0), 1e-5);
    }
}

TEST_CASE("p18_agent33_all_recovered_animations_apply_with_zero_unresolved_targets")
{
    WidgetCatalog catalog;
    std::string err;
    CHECK_MSG(load_repo_catalog(catalog, &err), err);

    int animations_checked = 0;
    int samples_applied = 0;
    std::vector<std::string> unresolved;
    for (const CatalogPackage& pkg : catalog.packages()) {
        const JsonValue* doc = catalog.document(pkg.asset_name, &err);
        CHECK_MSG(doc != nullptr, pkg.asset_name + ": " + err);
        const std::vector<WidgetAnimation> anims = parse_widget_animations(*doc);
        if (anims.empty()) {
            continue;
        }
        ScreenRuntime rt;
        CHECK(load_runtime(catalog, rt, pkg.asset_name));
        for (const WidgetAnimation& a : anims) {
            ++animations_checked;
            LayerAnimationState prev;
            const double dur = a.duration_seconds();
            const double times[] = {0.0, dur * 0.5, dur};
            for (double t : times) {
                LayerAnimationState s = sample_one(a, t);
                const std::vector<std::string> u = apply_state(rt, s, &prev);
                for (const std::string& name : u) {
                    unresolved.push_back(pkg.asset_name + ":" + a.name + ":" + name);
                }
                ++samples_applied;
            }
            LayerAnimationState empty;
            CHECK(apply_state(rt, empty, &prev).empty());
        }
    }
    CHECK_EQ(animations_checked, 77);
    CHECK_EQ(samples_applied, 77 * 3);
    CHECK_MSG(unresolved.empty(), unresolved.empty() ? "" : unresolved.front());
}
