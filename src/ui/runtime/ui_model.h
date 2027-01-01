// Data-driven UI screen/layout model (task r06).
//
// A ScreenModel is a flat vector of WidgetNodes in pre-order with stable path
// strings ("Root/VerticalBox_0/Button_NewGame/NavButton"). Both the synthetic
// dgps4.ui_screen/1 JSON format and the extracted e06 dgps4.ui_widget_layout/1
// documents (expanded through WidgetCatalog) produce the same model.
#pragma once

#include <cstdint>
#include <string>
#include <unordered_map>
#include <vector>

#include "ui/runtime/ui_json.h"
#include "ui/runtime/ui_types.h"

namespace dg::ui {

// Per-node runtime flags produced by ScreenRuntime before layout/render.
constexpr uint8_t kNodeArranged = 1u << 0;  // participates in layout (not Collapsed)
constexpr uint8_t kNodeDrawn = 1u << 1;     // visible and drawn (may be under Hidden ancestor -> false)
constexpr uint8_t kNodeHit = 1u << 2;       // hit-testable itself

struct WidgetNode {
    std::string path;  // unique identity path inside the screen
    std::string name;  // widget variable name / last path segment
    std::string class_name;  // source UE class (e.g. "TextBlock", "WB_UINavButton_UseImage_C")
    std::string expanded_from;  // embedded widget asset expanded into this node (empty if none)
    WidgetKind kind = WidgetKind::Unknown;
    int depth = 0;
    int parent = -1;
    std::vector<int> children;

    SlotData slot;
    Visibility visibility = Visibility::Visible;
    // UWidget::IsEnabled state (WB_Title Continue is driven by has_save). A
    // disabled node stays arranged/drawn but cannot be focused, hit-tested or
    // activated; disabling a widget also disables its descendants.
    bool enabled = true;
    float render_opacity = 1.0f;
    RenderTransformData render_transform;
    bool clip_children = false;

    // Text content + style.
    TextSpec text;
    std::string resolved_text;
    // Name of the FText parameter on an embedded UserWidget instance (e.g.
    // "HeadingText", "LabelText", "ComponentText") that supplied `text`; used
    // by expansion to pick the matching inner TextBlock.
    std::string promoted_text_property;

    // Brushes (Image brush, Border background, Button style states, ProgressBar).
    Brush brush;
    Brush brush_hovered;
    Brush brush_pressed;
    Brush brush_disabled;

    // Border content padding / UniformGridPanel SlotPadding.
    Margin content_padding{};
    Margin grid_padding{};
    float blur_strength = 0.0f;

    // SizeBox overrides.
    bool has_width_override = false;
    float width_override = 0.0f;
    bool has_height_override = false;
    float height_override = 0.0f;

    // Spacer.
    bool has_spacer_size = false;
    Vec2f spacer_size{0.0f, 0.0f};

    // ScaleBox.
    float scale_user = 0.0f;
    // 0 = ScaleToFit, 1 = ScaleToFill, 2 = UserSpecified, 3 = Fill (direct)
    int scale_stretch = 0;
    // 0 = Both, 1 = DownOnly, 2 = UpOnly
    int scale_direction = 0;

    // WidgetSwitcher / ProgressBar / Slider.
    int switcher_index = 0;
    float percent = 1.0f;
    bool has_bar_color = false;
    Color bar_color{0.7f, 0.7f, 0.7f, 1.0f};
    bool has_handle_color = false;
    Color handle_color{1.0f, 1.0f, 1.0f, 1.0f};
    float slider_value = 0.5f;

    // Button/text state colors (expanded nav buttons propagate these).
    bool has_text_default_color = false;
    Color text_default_color{1.0f, 1.0f, 1.0f, 1.0f};
    bool has_text_nav_color = false;
    Color text_nav_color{1.0f, 1.0f, 1.0f, 1.0f};
    // FButtonStyle::DisabledForeground (only when the serialized Slate color
    // rule is UseColor_Specified; the magenta UseColor_Foreground template
    // placeholder is not a real color).
    bool has_text_disabled_color = false;
    Color text_disabled_color{1.0f, 1.0f, 1.0f, 1.0f};

    // Focus / navigation / events.
    bool focusable = false;
    NavOverrides nav;
    std::string on_click;

    // State binding.
    VisibilityBinding visible_when;
};

struct ScreenModel {
    std::string name;
    std::string source;         // "synthetic" or "extracted"
    std::string source_asset;   // extracted asset name (e.g. "WB_Title")
    std::string screen_group;   // catalog screen group when known
    std::string source_role;    // b06 inventory role when available
    std::string source_tier;    // b06 reconstruction tier when available
    float design_width = 1920.0f;
    float design_height = 1080.0f;

    std::vector<WidgetNode> nodes;
    std::unordered_map<std::string, int> path_index;
    std::unordered_map<std::string, StateValue> initial_state;
    std::vector<std::string> warnings;

    int find_node(const std::string& path) const
    {
        const auto it = path_index.find(path);
        return it == path_index.end() ? -1 : it->second;
    }

    bool empty() const { return nodes.empty(); }
};

#if !defined(DG_TARGET_PS4) || !DG_TARGET_PS4
// Synthetic screen format: schema "dgps4.ui_screen/1". Host-only fixture path;
// PS4 screens are instantiated from extracted WidgetCatalog layouts.
// Returns true on success; on failure fills `error` and leaves `out` untouched.
bool load_synthetic_screen(const std::string& json_text, ScreenModel* out, std::string* error);

// Convenience overload for an already parsed DOM.
bool build_synthetic_screen(const JsonValue& root, ScreenModel* out, std::string* error);
#endif  // !DG_TARGET_PS4

}  // namespace dg::ui
