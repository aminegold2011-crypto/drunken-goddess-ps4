// Data-driven UMG-style layout engine for the r06 UI runtime.
//
// Layout runs in design-space units (default 1920x1080 for the extracted game
// UI). A ViewTransform scales/letterboxes design space into the viewport for
// rendering and maps pointer coordinates back for hit testing.
#pragma once

#include <functional>
#include <vector>

#include "ui/runtime/ui_model.h"
#include "ui/runtime/ui_types.h"

namespace dg::ui {

// Callback measuring UTF-8 text in design-space pixels. `max_width <= 0` means
// no wrapping constraint.
using TextMeasureFn = std::function<Vec2f(const WidgetNode& node, const std::string& text,
                                          float max_width)>;

struct LayoutResult {
    std::vector<UIRect> rects;    // design-space widget rects (valid when arranged)
    std::vector<UIRect> clips;    // inherited clip rect in design space
    std::vector<Vec2f> desired;   // measured desired size in design space
    std::vector<uint8_t> flags;   // copied from the runtime flags input
    std::vector<float> opacity;   // effective opacity
    float design_width = 0.0f;
    float design_height = 0.0f;
};

LayoutResult compute_layout(const ScreenModel& model, const std::vector<uint8_t>& flags,
                            const std::vector<float>& opacity,
                            const TextMeasureFn& measure_text);

enum class ScaleMode {
    Fit,      // uniform scale, centered letterbox
    Stretch,  // non-uniform scale to viewport
};

struct ViewTransform {
    float scale = 1.0f;
    float scale_x = 1.0f;
    float scale_y = 1.0f;
    float offset_x = 0.0f;
    float offset_y = 0.0f;
    ScaleMode mode = ScaleMode::Fit;

    UIRect to_screen(const UIRect& design) const;
    bool to_design(float screen_x, float screen_y, float* design_x, float* design_y) const;
};

ViewTransform compute_view_transform(float design_w, float design_h, float viewport_w,
                                     float viewport_h, ScaleMode mode);

}  // namespace dg::ui
