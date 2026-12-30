#include "ui/runtime/ui_parse.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdlib>

namespace dg::ui {

bool parse_hex_color(const std::string& text, Color* out)
{
    if (!out) {
        return false;
    }
    std::string s = text;
    if (!s.empty() && s[0] == '#') {
        s.erase(s.begin());
    }
    if (s.size() != 6 && s.size() != 8) {
        return false;
    }
    unsigned int values[4] = {0, 0, 0, 255};
    for (std::size_t i = 0; i < s.size() / 2; ++i) {
        const char hi = s[i * 2];
        const char lo = s[i * 2 + 1];
        if (!std::isxdigit(static_cast<unsigned char>(hi)) ||
            !std::isxdigit(static_cast<unsigned char>(lo))) {
            return false;
        }
        const auto nibble = [](char c) -> unsigned int {
            if (c >= '0' && c <= '9') {
                return static_cast<unsigned int>(c - '0');
            }
            return static_cast<unsigned int>(std::tolower(static_cast<unsigned char>(c)) - 'a' + 10);
        };
        values[i] = (nibble(hi) << 4) | nibble(lo);
    }
    out->r = static_cast<float>(values[0]) / 255.0f;
    out->g = static_cast<float>(values[1]) / 255.0f;
    out->b = static_cast<float>(values[2]) / 255.0f;
    out->a = static_cast<float>(values[3]) / 255.0f;
    return true;
}

bool StateValue::truthy() const
{
    switch (type) {
    case Type::Bool: return bool_value;
    case Type::Number: return number_value != 0.0;
    case Type::String: return !string_value.empty();
    case Type::Null: default: return false;
    }
}

bool StateValue::equals(const StateValue& other) const
{
    if (type == Type::Null || other.type == Type::Null) {
        return type == other.type;
    }
    if (type == Type::Number && other.type == Type::Number) {
        return number_value == other.number_value;
    }
    if (type == Type::Bool && other.type == Type::Bool) {
        return bool_value == other.bool_value;
    }
    if (type == Type::String && other.type == Type::String) {
        return string_value == other.string_value;
    }
    return false;
}

bool VisibilityBinding::evaluate(const StateValue& actual) const
{
    switch (op) {
    case Op::IsTrue: return actual.truthy();
    case Op::IsFalse: return !actual.truthy();
    case Op::Equals: return actual.equals(expected);
    }
    return true;
}

namespace detail {

std::string enum_suffix(const std::string& text)
{
    const std::size_t pos = text.rfind("::");
    return pos == std::string::npos ? text : text.substr(pos + 2);
}

bool parse_color_value(const JsonValue& value, Color* out)
{
    if (!out) {
        return false;
    }
    if (value.is_string()) {
        return parse_hex_color(value.string_value, out);
    }
    if (!value.is_object()) {
        return false;
    }
    // Layout dumps serialize UE FLinearColor as {r,g,b,a (linear floats), hex}.
    // `hex` is the authored display (sRGB) colour: 6 digits = RRGGBB with alpha
    // carried by the float `a`; 8 digits = AARRGGBB (alpha first, matching the
    // dumped FColor byte order, e.g. D9000000 = a=0.85 black, 99FFFFFF = a=0.6
    // white). Prefer the authored sRGB hex bytes over the linear floats so the
    // 8-bit UI sink receives the colour the original authored (e.g. Continue
    // TextDefaultColor FF005A, not linear 1.0/0.0/0.1022 = FF001A).
    if (const JsonValue* hex = value.find("hex"); hex != nullptr && hex->is_string()) {
        std::string s = hex->string_value;
        if (!s.empty() && s[0] == '#') {
            s.erase(s.begin());
        }
        const bool valid_hex =
            (s.size() == 6 || s.size() == 8) &&
            std::all_of(s.begin(), s.end(), [](char c) {
                return std::isxdigit(static_cast<unsigned char>(c)) != 0;
            });
        if (valid_hex) {
            const auto byte_at = [&s](std::size_t pos) {
                const auto nibble = [](char c) -> unsigned int {
                    if (c >= '0' && c <= '9') {
                        return static_cast<unsigned int>(c - '0');
                    }
                    return static_cast<unsigned int>(
                        std::tolower(static_cast<unsigned char>(c)) - 'a' + 10);
                };
                return static_cast<float>((nibble(s[pos]) << 4) | nibble(s[pos + 1])) / 255.0f;
            };
            if (s.size() == 8) {
                out->a = byte_at(0);
                out->r = byte_at(2);
                out->g = byte_at(4);
                out->b = byte_at(6);
            } else {
                out->r = byte_at(0);
                out->g = byte_at(2);
                out->b = byte_at(4);
                const JsonValue* a = value.find_any({"a", "A"});
                out->a = (a && a->is_number()) ? clamp01(static_cast<float>(a->number_value)) : 1.0f;
            }
            return true;
        }
    }
    if (const JsonValue* specified = value.find("SpecifiedColor")) {
        if (parse_color_value(*specified, out)) {
            return true;
        }
    }
    const JsonValue* r = value.find_any({"r", "R"});
    const JsonValue* g = value.find_any({"g", "G"});
    const JsonValue* b = value.find_any({"b", "B"});
    if (!r || !g || !b || !r->is_number() || !g->is_number() || !b->is_number()) {
        return false;
    }
    const JsonValue* a = value.find_any({"a", "A"});
    const auto linear_to_srgb = [](double v) {
        const double c = v < 0.0 ? 0.0 : (v > 1.0 ? 1.0 : v);
        return static_cast<float>(c <= 0.0031308 ? c * 12.92
                                                 : 1.055 * std::pow(c, 1.0 / 2.4) - 0.055);
    };
    out->r = linear_to_srgb(r->number_value);
    out->g = linear_to_srgb(g->number_value);
    out->b = linear_to_srgb(b->number_value);
    out->a = (a && a->is_number()) ? clamp01(static_cast<float>(a->number_value)) : 1.0f;
    return true;
}

bool parse_color_field(const JsonValue& object, const char* key, Color* out, bool* present)
{
    if (present) {
        *present = false;
    }
    if (!object.is_object()) {
        return false;
    }
    const JsonValue* v = object.find(key);
    if (!v) {
        return false;
    }
    if (parse_color_value(*v, out)) {
        if (present) {
            *present = true;
        }
        return true;
    }
    return false;
}

bool parse_margin_value(const JsonValue& value, Margin* out)
{
    if (!out) {
        return false;
    }
    if (value.is_array()) {
        if (value.array_items.size() != 4) {
            return false;
        }
        for (const JsonValue& item : value.array_items) {
            if (!item.is_number()) {
                return false;
            }
        }
        out->left = static_cast<float>(value.array_items[0].number_value);
        out->top = static_cast<float>(value.array_items[1].number_value);
        out->right = static_cast<float>(value.array_items[2].number_value);
        out->bottom = static_cast<float>(value.array_items[3].number_value);
        return true;
    }
    if (!value.is_object()) {
        return false;
    }
    const auto num = [&value](const char* a, const char* b) {
        const JsonValue* v = value.find_any({a, b});
        return (v && v->is_number()) ? static_cast<float>(v->number_value) : 0.0f;
    };
    out->left = num("left", "Left");
    out->top = num("top", "Top");
    out->right = num("right", "Right");
    out->bottom = num("bottom", "Bottom");
    return true;
}

bool parse_vec2_value(const JsonValue& value, Vec2f* out)
{
    if (!out) {
        return false;
    }
    if (value.is_array()) {
        if (value.array_items.size() != 2 || !value.array_items[0].is_number() ||
            !value.array_items[1].is_number()) {
            return false;
        }
        out->x = static_cast<float>(value.array_items[0].number_value);
        out->y = static_cast<float>(value.array_items[1].number_value);
        return true;
    }
    if (!value.is_object()) {
        return false;
    }
    const JsonValue* x = value.find("x");
    if (!x) {
        x = value.find("X");
    }
    const JsonValue* y = value.find("y");
    if (!y) {
        y = value.find("Y");
    }
    if (!x || !y || !x->is_number() || !y->is_number()) {
        return false;
    }
    out->x = static_cast<float>(x->number_value);
    out->y = static_cast<float>(y->number_value);
    return true;
}

HAlign parse_halign(const std::string& text, HAlign def)
{
    const std::string s = enum_suffix(text);
    if (s == "Fill" || s == "HAlign_Fill") {
        return HAlign::Fill;
    }
    if (s == "Left" || s == "HAlign_Left") {
        return HAlign::Left;
    }
    if (s == "Center" || s == "HAlign_Center") {
        return HAlign::Center;
    }
    if (s == "Right" || s == "HAlign_Right") {
        return HAlign::Right;
    }
    return def;
}

VAlign parse_valign(const std::string& text, VAlign def)
{
    const std::string s = enum_suffix(text);
    if (s == "Fill" || s == "VAlign_Fill") {
        return VAlign::Fill;
    }
    if (s == "Top" || s == "VAlign_Top") {
        return VAlign::Top;
    }
    if (s == "Center" || s == "VAlign_Center") {
        return VAlign::Center;
    }
    if (s == "Bottom" || s == "VAlign_Bottom") {
        return VAlign::Bottom;
    }
    return def;
}

SizeRule parse_size_rule(const std::string& text, SizeRule def)
{
    const std::string s = enum_suffix(text);
    if (s == "Automatic") {
        return SizeRule::Automatic;
    }
    if (s == "Fill") {
        return SizeRule::Fill;
    }
    return def;
}

SlotData parse_slot(const JsonValue& value, SlotData::Kind default_kind)
{
    SlotData slot;
    slot.kind = default_kind;
    if (!value.is_object()) {
        return slot;
    }
    const std::string cls = value.get_string("class");
    if (!cls.empty()) {
        if (cls == "CanvasPanelSlot") {
            slot.kind = SlotData::Kind::Canvas;
        } else if (cls == "OverlaySlot") {
            slot.kind = SlotData::Kind::Overlay;
        } else if (cls == "HorizontalBoxSlot") {
            slot.kind = SlotData::Kind::HorizontalBox;
        } else if (cls == "VerticalBoxSlot") {
            slot.kind = SlotData::Kind::VerticalBox;
        } else if (cls == "SizeBoxSlot") {
            slot.kind = SlotData::Kind::SizeBox;
        } else if (cls == "WidgetSwitcherSlot") {
            slot.kind = SlotData::Kind::WidgetSwitcher;
        } else if (cls == "ButtonSlot") {
            slot.kind = SlotData::Kind::Button;
        } else if (cls == "GridSlot") {
            slot.kind = SlotData::Kind::Grid;
        } else if (cls == "ScaleBoxSlot") {
            slot.kind = SlotData::Kind::ScaleBox;
        } else if (cls == "BorderSlot") {
            slot.kind = SlotData::Kind::Border;
        } else if (cls == "ScrollBoxSlot") {
            slot.kind = SlotData::Kind::ScrollBox;
        } else if (cls == "UniformGridSlot") {
            slot.kind = SlotData::Kind::UniformGrid;
        }
    }
    slot.order = value.get_int("order", 0);

    if (slot.kind == SlotData::Kind::Canvas) {
        const JsonValue* ld = value.find("layout_data");
        const JsonValue& data = (ld && ld->is_object()) ? *ld : value;
        if (const JsonValue* anchors = data.find("anchors")) {
            if (anchors->is_object()) {
                if (const JsonValue* mn = anchors->find("min")) {
                    parse_vec2_value(*mn, &slot.anchor_min);
                }
                if (const JsonValue* mx = anchors->find("max")) {
                    parse_vec2_value(*mx, &slot.anchor_max);
                }
            } else if (anchors->is_array() && anchors->array_items.size() == 4) {
                const auto& a = anchors->array_items;
                if (a[0].is_number() && a[1].is_number() && a[2].is_number() && a[3].is_number()) {
                    slot.anchor_min.x = static_cast<float>(a[0].number_value);
                    slot.anchor_min.y = static_cast<float>(a[1].number_value);
                    slot.anchor_max.x = static_cast<float>(a[2].number_value);
                    slot.anchor_max.y = static_cast<float>(a[3].number_value);
                }
            }
        }
        if (const JsonValue* offsets = data.find("offsets")) {
            parse_margin_value(*offsets, &slot.offsets);
        }
        if (const JsonValue* alignment = data.find("alignment")) {
            parse_vec2_value(*alignment, &slot.alignment);
        }
        slot.auto_size = value.get_bool("auto_size", data.get_bool("auto_size", false));
        slot.z_order = value.get_int("z_order", data.get_int("z_order", 0));
        return slot;
    }

    // Non-canvas slots.
    if (slot.kind == SlotData::Kind::Button) {
        slot.h_align = HAlign::Center;
        slot.v_align = VAlign::Center;
    } else {
        slot.h_align = HAlign::Fill;
        slot.v_align = VAlign::Fill;
    }
    if (const JsonValue* padding = value.find("padding")) {
        parse_margin_value(*padding, &slot.padding);
    }
    if (const JsonValue* h = value.find_any({"horizontal_alignment", "h_align", "halign"})) {
        if (h->is_string()) {
            slot.h_align = parse_halign(h->string_value, slot.h_align);
        }
    }
    if (const JsonValue* v = value.find_any({"vertical_alignment", "v_align", "valign"})) {
        if (v->is_string()) {
            slot.v_align = parse_valign(v->string_value, slot.v_align);
        }
    }
    if (const JsonValue* size = value.find("size")) {
        if (size->is_object()) {
            const std::string rule = size->get_string("rule");
            if (!rule.empty()) {
                slot.size_rule = parse_size_rule(rule, SizeRule::Automatic);
            }
            slot.size_value = static_cast<float>(size->get_number("value", 1.0));
        } else if (size->is_number()) {
            slot.size_rule = SizeRule::Fill;
            slot.size_value = static_cast<float>(size->number_value);
        }
    }
    const std::string rule_flat = value.get_string("size_rule");
    if (!rule_flat.empty()) {
        slot.size_rule = parse_size_rule(rule_flat, slot.size_rule);
    }
    slot.size_value = static_cast<float>(value.get_number("size_value", slot.size_value));
    if (slot.kind == SlotData::Kind::Grid) {
        slot.row = value.get_int("row", 0);
        slot.column = value.get_int("column", 0);
        slot.layer = value.get_int("layer", 0);
    }
    return slot;
}

Brush parse_brush(const JsonValue& value)
{
    Brush brush;
    if (value.is_string()) {
        brush.resource_name = value.string_value;
        brush.resource_path = value.string_value;
        brush.has_resource = !value.string_value.empty();
        return brush;
    }
    if (!value.is_object()) {
        return brush;
    }
    if (const JsonValue* res = value.find("ResourceObject")) {
        if (res->is_object()) {
            brush.resource_name = res->get_string("name");
            brush.resource_path = res->get_string("path", brush.resource_name);
            brush.resource_class = res->get_string("class");
            brush.has_resource = !brush.resource_path.empty() || !brush.resource_name.empty();
        }
    }
    const JsonValue* image_size = value.find("ImageSize");
    if (!image_size) {
        image_size = value.find("image_size");
    }
    if (image_size && parse_vec2_value(*image_size, &brush.image_size)) {
        brush.has_image_size = true;
    }
    const JsonValue* tint = value.find("TintColor");
    if (!tint) {
        tint = value.find("tint");
    }
    if (tint && parse_color_value(*tint, &brush.tint)) {
        brush.has_tint = true;
    }
    const JsonValue* draw_as = value.find("DrawAs");
    if (!draw_as) {
        draw_as = value.find("draw_as");
    }
    if (draw_as && draw_as->is_string()) {
        brush.draw_as = draw_as->string_value;
    }
    return brush;
}

void parse_brush_state_map(const JsonValue& style, Brush* normal, Brush* hovered,
                           Brush* pressed, Brush* disabled)
{
    if (!style.is_object()) {
        return;
    }
    if (normal) {
        if (const JsonValue* v = style.find("Normal")) {
            *normal = parse_brush(*v);
        }
    }
    if (hovered) {
        if (const JsonValue* v = style.find("Hovered")) {
            *hovered = parse_brush(*v);
        }
    }
    if (pressed) {
        if (const JsonValue* v = style.find("Pressed")) {
            *pressed = parse_brush(*v);
        }
    }
    if (disabled) {
        if (const JsonValue* v = style.find("Disabled")) {
            *disabled = parse_brush(*v);
        }
    }
}

bool parse_button_disabled_foreground(const JsonValue& style, Color* out)
{
    if (!out || !style.is_object()) {
        return false;
    }
    const JsonValue* value = style.find("DisabledForeground");
    if (value == nullptr) {
        return false;
    }
    if (value->is_object()) {
        const JsonValue* rule = value->find("ColorUseRule");
        if (rule != nullptr && rule->is_string()) {
            // Only an explicitly specified color overrides the label color;
            // UseColor_Foreground means "inherit the foreground", not FF00FF.
            if (enum_suffix(rule->string_value) != "UseColor_Specified") {
                return false;
            }
        }
    }
    Color color;
    if (!parse_color_value(*value, &color)) {
        return false;
    }
    *out = color;
    return true;
}

void parse_ftext_object(const JsonValue& value, TextSpec* spec)
{
    if (!spec || !value.is_object()) {
        return;
    }
    if (const JsonValue* v = value.find("history_type")) {
        if (v->is_string()) {
            spec->history_type = v->string_value;
        }
    }
    if (const JsonValue* v = value.find("key")) {
        if (v->is_string()) {
            spec->key = v->string_value;
        }
    }
    if (const JsonValue* v = value.find("table")) {
        if (v->is_string()) {
            spec->table = v->string_value;
        }
    }
    if (const JsonValue* v = value.find("source_string")) {
        if (v->is_string()) {
            spec->source_string = v->string_value;
        }
    }
    if (const JsonValue* v = value.find("localized_string")) {
        if (v->is_string()) {
            spec->localized_string = v->string_value;
        }
    }
    if (const JsonValue* v = value.find("text")) {
        if (v->is_string()) {
            spec->text = v->string_value;
        }
    }
    if (const JsonValue* v = value.find("culture_invariant_string")) {
        if (v->is_string()) {
            spec->culture_invariant_string = v->string_value;
        }
    }
    if (const JsonValue* v = value.find("namespace")) {
        if (v->is_string()) {
            spec->name_space = v->string_value;
        }
    }
    if (!spec->key.empty() || !spec->source_string.empty() || !spec->text.empty() ||
        !spec->culture_invariant_string.empty() || !spec->localized_string.empty()) {
        spec->present = true;
    }
}

}  // namespace detail
}  // namespace dg::ui
