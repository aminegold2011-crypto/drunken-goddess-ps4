// Core value types for the data-driven UI screen/layout runtime (task r06).
//
// Everything here is pure data: no rendering or platform dependencies. The
// model is populated by the synthetic JSON loader and by the extracted e06
// layout loader (src/ui/runtime/ui_catalog.* / ui_model_builder.*).
#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <string>
#include <utility>
#include <vector>

namespace dg::ui {

struct Vec2f {
    float x = 0.0f;
    float y = 0.0f;
};

struct UIRect {
    float x = 0.0f;
    float y = 0.0f;
    float w = 0.0f;
    float h = 0.0f;

    float right() const { return x + w; }
    float bottom() const { return y + h; }
    bool empty() const { return w <= 0.0f || h <= 0.0f; }
    bool contains(float px, float py) const
    {
        return px >= x && py >= y && px < x + w && py < y + h;
    }
};

inline UIRect intersect_rect(const UIRect& a, const UIRect& b)
{
    const float x0 = std::max(a.x, b.x);
    const float y0 = std::max(a.y, b.y);
    const float x1 = std::min(a.right(), b.right());
    const float y1 = std::min(a.bottom(), b.bottom());
    return UIRect{x0, y0, std::max(0.0f, x1 - x0), std::max(0.0f, y1 - y0)};
}

// Straight-alpha linear-ish float color converted to 0xRRGGBBAA at pack time.
struct Color {
    float r = 1.0f;
    float g = 1.0f;
    float b = 1.0f;
    float a = 1.0f;
};

inline float clamp01(float v)
{
    return v < 0.0f ? 0.0f : (v > 1.0f ? 1.0f : v);
}

inline uint32_t pack_rgba8(float r, float g, float b, float a)
{
    const auto byte = [](float v) {
        return static_cast<uint32_t>(std::lround(clamp01(v) * 255.0f));
    };
    return (byte(r) << 24) | (byte(g) << 16) | (byte(b) << 8) | byte(a);
}

inline uint32_t pack_rgba8(const Color& c)
{
    return pack_rgba8(c.r, c.g, c.b, c.a);
}

inline uint32_t rgba_scale_alpha(uint32_t rgba, float alpha)
{
    const uint32_t a = rgba & 0xFFu;
    const uint32_t na = static_cast<uint32_t>(
        std::lround(clamp01(static_cast<float>(a) / 255.0f * clamp01(alpha)) * 255.0f));
    return (rgba & 0xFFFFFF00u) | na;
}

inline uint32_t rgba_multiply(uint32_t rgba, const Color& tint)
{
    const float r = static_cast<float>((rgba >> 24) & 0xFFu) / 255.0f * clamp01(tint.r);
    const float g = static_cast<float>((rgba >> 16) & 0xFFu) / 255.0f * clamp01(tint.g);
    const float b = static_cast<float>((rgba >> 8) & 0xFFu) / 255.0f * clamp01(tint.b);
    const float a = static_cast<float>(rgba & 0xFFu) / 255.0f * clamp01(tint.a);
    return pack_rgba8(r, g, b, a);
}

// Accepts "#RRGGBB", "#RRGGBBAA", "RRGGBB" or "RRGGBBAA".
bool parse_hex_color(const std::string& text, Color* out);

struct Margin {
    float left = 0.0f;
    float top = 0.0f;
    float right = 0.0f;
    float bottom = 0.0f;
};

enum class Visibility {
    Visible,
    Collapsed,
    Hidden,
    HitTestInvisible,
    SelfHitTestInvisible,
};

Visibility parse_visibility(const std::string& text);

enum class HAlign { Fill, Left, Center, Right };
enum class VAlign { Fill, Top, Center, Bottom };
enum class SizeRule { Automatic, Fill };

enum class WidgetKind {
    CanvasPanel,
    Overlay,
    HorizontalBox,
    VerticalBox,
    SizeBox,
    ScaleBox,
    Border,
    WidgetSwitcher,
    Button,
    GridPanel,
    UniformGridPanel,
    ScrollBox,
    Image,
    TextBlock,
    Spacer,
    ProgressBar,
    Slider,
    BackgroundBlur,
    Unknown,
};

WidgetKind widget_kind_from_class(const std::string& class_name);
const char* widget_kind_name(WidgetKind kind);

struct SlotData {
    enum class Kind {
        None,
        Canvas,
        Overlay,
        HorizontalBox,
        VerticalBox,
        SizeBox,
        WidgetSwitcher,
        Button,
        Grid,
        ScaleBox,
        Border,
        ScrollBox,
        UniformGrid,
    };

    Kind kind = Kind::None;

    // CanvasPanelSlot.
    Vec2f anchor_min{0.0f, 0.0f};
    Vec2f anchor_max{0.0f, 0.0f};
    Margin offsets{};
    Vec2f alignment{0.0f, 0.0f};
    bool auto_size = false;
    int z_order = 0;

    // Padding-based slots (Overlay/Box/SizeBox/Button/Grid/ScaleBox/Border/
    // ScrollBox/WidgetSwitcher).
    Margin padding{};
    HAlign h_align = HAlign::Fill;
    VAlign v_align = VAlign::Fill;
    SizeRule size_rule = SizeRule::Automatic;
    float size_value = 1.0f;

    // GridSlot.
    int row = 0;
    int column = 0;
    int layer = 0;

    int order = 0;  // index within the parent's child list
};

struct Brush {
    std::string resource_name;
    std::string resource_path;
    Vec2f image_size{0.0f, 0.0f};
    bool has_resource = false;
    bool has_image_size = false;
    bool has_tint = false;
    Color tint{1.0f, 1.0f, 1.0f, 1.0f};
    std::string draw_as;

    bool is_no_draw() const
    {
        return draw_as == "ESlateBrushDrawType::NoDrawType" || draw_as == "NoDrawType";
    }
};

enum class TextJustify { Left, Center, Right };

struct TextSpec {
    bool present = false;
    // Raw FText pieces from the extracted layout (or synthetic literal).
    std::string history_type;
    std::string key;
    std::string table;
    std::string source_string;
    std::string localized_string;
    std::string text;
    std::string culture_invariant_string;
    std::string name_space;

    // Style / layout hints.
    float font_size = 24.0f;  // UMG points; rendered at 4/3 px per point.
    bool has_font_size = false;
    std::string typeface;
    std::string font_name;
    Color color{1.0f, 1.0f, 1.0f, 1.0f};
    bool has_color = false;
    TextJustify justify = TextJustify::Left;
    bool auto_wrap = false;
    float wrap_text_at = 0.0f;
    float line_height_percentage = 1.0f;
    bool has_shadow = false;
    Vec2f shadow_offset{0.0f, 0.0f};
    Color shadow_color{0.0f, 0.0f, 0.0f, 0.5f};
    Margin margin{};
    // BCS_FitTextBlock (recovered widget offsets from the shipping exe; see
    // docs/text/fit_textblock.md). Regular TextBlocks leave is_fit_text false.
    bool is_fit_text = false;
    bool fit_to_box = true;                 // +0x348 bFitToBox default true
    float fit_min_scale = 0.6f;             // +0x350 MinScale default 0.6
    float fit_no_wrap_min_scale = 0.8f;     // +0x34c NoWrapMinScale default 0.8
    std::vector<std::string> fit_no_wrap_preferred_languages{"ja", "zh"};  // +0x358
    // +0x368 FitVerticalAlignment: constructor default 2. Extracted widget
    // evidence stores VAlign_Top as 0, Center as 2, Bottom as 3; mapping of
    // unobserved values is a hypothesis (docs/text/fit_textblock.md).
    int fit_vertical_alignment = 2;
};

struct RenderTransformData {
    bool present = false;
    Vec2f translation{0.0f, 0.0f};
    Vec2f scale{1.0f, 1.0f};
    float angle = 0.0f;
    Vec2f pivot{0.5f, 0.5f};
};

// Runtime state value used by visibility/state bindings.
struct StateValue {
    enum class Type { Null, Bool, Number, String };

    Type type = Type::Null;
    bool bool_value = false;
    double number_value = 0.0;
    std::string string_value;

    static StateValue make_null() { return StateValue{}; }
    static StateValue make_bool(bool v)
    {
        StateValue s;
        s.type = Type::Bool;
        s.bool_value = v;
        return s;
    }
    static StateValue make_number(double v)
    {
        StateValue s;
        s.type = Type::Number;
        s.number_value = v;
        return s;
    }
    static StateValue make_string(std::string v)
    {
        StateValue s;
        s.type = Type::String;
        s.string_value = std::move(v);
        return s;
    }

    bool is_null() const { return type == Type::Null; }
    bool truthy() const;
    bool equals(const StateValue& other) const;
};

struct VisibilityBinding {
    bool present = false;
    std::string variable;
    // When op is Equals, compares against `expected`; IsTrue/IsFalse ignore it.
    enum class Op { IsTrue, IsFalse, Equals };
    Op op = Op::IsTrue;
    StateValue expected;

    bool evaluate(const StateValue& actual) const;
};

struct NavOverrides {
    std::string up;
    std::string down;
    std::string left;
    std::string right;
};

}  // namespace dg::ui
