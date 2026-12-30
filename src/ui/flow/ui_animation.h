// Wave-5 UMG widget animation playback (recovered from the extracted original
// widget documents, analysis/ui/layouts/widgets/**/*.json -> animations[]).
//
// Supports the three MovieScene track classes present in the recovered r13
// screens:
//   * MovieSceneFloatTrack      (RenderOpacity, BlurStrength)
//   * MovieScene2DTransformTrack (Translation/Scale/Rotation/Shear channels)
//   * MovieSceneByteTrack       (Visibility: ESlateVisibility byte enum)
//
// Key times are stored in MovieScene ticks with a default tick resolution of
// 60000 ticks/second (tick_resolution from each channel). Interpolation modes:
// RCIM_Constant, RCIM_Linear and RCIM_Cubic with RCTM_Auto tangents (endpoint
// tangents are zero, interior tangents are finite-difference Hermite slopes
// clamped to avoid overshoot; this matches the observed 0->1 ease curves).
#pragma once

#include <map>
#include <string>
#include <utility>
#include <vector>

#include "ui/runtime/ui_json.h"
#include "ui/runtime/ui_screen_runtime.h"
#include "ui/runtime/ui_types.h"

namespace dg::ui::flow {

enum class AnimInterp { Cubic, Linear, Constant, None };

struct AnimKey {
    double frame = 0.0;
    double value = 0.0;
    AnimInterp interp = AnimInterp::Cubic;
};

struct AnimCurve {
    std::vector<AnimKey> keys;
    double default_value = 0.0;
    bool has_default = false;

    bool empty() const { return keys.empty(); }
    double sample(double frame) const;
};

struct FloatTrack {
    std::string widget_name;
    std::string property;  // "RenderOpacity" | "BlurStrength" | ...
    double range_start = 0.0;
    double range_end = 0.0;
    AnimCurve curve;
    bool active_at(double frame) const { return frame >= range_start && frame <= range_end; }
};

struct TransformTrack {
    std::string widget_name;
    double range_start = 0.0;
    double range_end = 0.0;
    AnimCurve translation_x;
    AnimCurve translation_y;
    AnimCurve rotation;
    AnimCurve scale_x;
    AnimCurve scale_y;
    AnimCurve shear_x;
    AnimCurve shear_y;
    bool active_at(double frame) const { return frame >= range_start && frame <= range_end; }
};

struct VisibilityTrack {
    std::string widget_name;
    double range_start = 0.0;
    double range_end = 0.0;
    std::vector<std::pair<double, int>> keys;  // (frame, ESlateVisibility byte)
    bool active_at(double frame) const { return frame >= range_start && frame <= range_end; }
    int sample(double frame) const;
};

struct WidgetAnimation {
    std::string name;
    std::string display_label;
    double start_frame = 0.0;
    double end_frame = 0.0;
    double tick_resolution = 60000.0;
    std::vector<FloatTrack> float_tracks;
    std::vector<TransformTrack> transform_tracks;
    std::vector<VisibilityTrack> visibility_tracks;

    double duration_seconds() const
    {
        return tick_resolution > 0.0 ? (end_frame - start_frame) / tick_resolution : 0.0;
    }
    double frame_at_seconds(double seconds) const
    {
        return start_frame + seconds * tick_resolution;
    }
    bool empty() const
    {
        return float_tracks.empty() && transform_tracks.empty() && visibility_tracks.empty();
    }
};

// Parses animations[] of one extracted widget document. Deterministic, never
// throws; malformed entries are skipped.
std::vector<WidgetAnimation> parse_widget_animations(const JsonValue& document);

// Named lookup helper.
const WidgetAnimation* find_animation(const std::vector<WidgetAnimation>& animations,
                                      const std::string& name);

// ESlateVisibility byte -> Visibility (matches ESlateVisibility: 0 Visible,
// 1 Collapsed, 2 Hidden, 3 HitTestInvisible, 4 SelfHitTestInvisible).
Visibility visibility_from_eslate_byte(int value);

// Per-layer composited animation state. Multiple concurrently active
// animations combine (opacity multiplies, transform channels overwrite in
// animation order, visibility last-wins).
struct LayerAnimationState {
    std::map<std::string, float> opacity_scale;
    std::map<std::string, RenderTransformData> transforms;
    std::map<std::string, Visibility> visibility;
};

struct ActiveAnimationRef {
    const WidgetAnimation* animation = nullptr;
    double time_seconds = 0.0;
    double speed = 1.0;
    bool loop = false;
};

// Samples all active animations at their local times and merges the results.
// `base_transforms` supplies the node's model RenderTransform for widgets that
// only animate a subset of transform channels.
LayerAnimationState sample_animation_state(
    const std::vector<ActiveAnimationRef>& active,
    const std::map<std::string, RenderTransformData>& base_transforms);

// Applies a composited animation state to a ScreenRuntime in one recompute
// batch. `previous` tracks what was applied last time so removed overrides are
// cleared cleanly. `unresolved_widgets` receives widget names in `state` that
// do not exist in the runtime.
void apply_animation_state(ScreenRuntime& runtime,
                           const LayerAnimationState& state,
                           LayerAnimationState* previous,
                           std::vector<std::string>* unresolved_widgets);

}  // namespace dg::ui::flow
