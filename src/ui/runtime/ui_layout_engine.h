// Data-driven UMG-style layout engine for the r06 UI runtime.
//
// Layout runs in design-space units (default 1920x1080 for the extracted game
// UI). A ViewTransform scales/letterboxes design space into the viewport for
// rendering and maps pointer coordinates back for hit testing.
#pragma once

#include <functional>
#include <string>
#include <vector>

#include "ui/runtime/ui_model.h"
#include "ui/runtime/ui_types.h"

namespace dg::ui {

// Callback measuring UTF-8 text in design-space pixels. `max_width <= 0` means
// no wrapping constraint.
using TextMeasureFn = std::function<Vec2f(const WidgetNode& node, const std::string& text,
                                          float max_width)>;

// Measures a node's text at an absolute design-space pixel size
// (`pixel_size` is already points * 4/3), optionally wrapped to max_width.
using FitTextMeasureFn = std::function<Vec2f(const WidgetNode& node, const std::string& text,
                                             float pixel_size, float max_width)>;

// Per-node BCS_FitTextBlock solution produced once the final widget rect is
// known (see docs/text/fit_textblock.md).
struct FitLayout {
    bool solved = false;   // node is an arranged FitTextBlock with a valid box
    bool ok = false;       // wrapper found a fitting scale
    bool has_mode = false; // false when wrapper short-circuited (invalid box/font)
    int mode = 2;          // 0 pass0 nowrap, 1 pass1 wrap, 2 pass2 dense wrap / failure
    float scale_px = 0.0f; // absolute design-space pixel size (valid when ok)
    bool wrap = false;     // solver dl flag (wrap at max(rect.w - 1, 0))
    float wrap_width = 0.0f;
    bool remeasured = false;
};

struct LayoutResult {
    std::vector<UIRect> rects;    // design-space widget rects (valid when arranged)
    std::vector<UIRect> clips;    // inherited clip rect in design space
    std::vector<Vec2f> desired;   // measured desired size in design space
    std::vector<uint8_t> flags;   // copied from the runtime flags input
    std::vector<float> opacity;   // effective opacity
    std::vector<FitLayout> fits;  // per-node FitTextBlock outcome (solved=false otherwise)
    float design_width = 0.0f;
    float design_height = 0.0f;
};

// `culture` is the active UI culture id (e.g. "en", "ja", "zh-Hans") used for
// FitTextBlock NoWrapPreferredLanguages matching.
LayoutResult compute_layout(const ScreenModel& model, const std::vector<uint8_t>& flags,
                            const std::vector<float>& opacity,
                            const TextMeasureFn& measure_text,
                            const FitTextMeasureFn& measure_fit = {},
                            const std::string& culture = {});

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
