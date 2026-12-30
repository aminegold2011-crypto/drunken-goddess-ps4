#include "ui/runtime/ui_model.h"

#include <cctype>
#include <cmath>

#include "ui/runtime/ui_parse.h"

namespace dg::ui {

Visibility parse_visibility(const std::string& text)
{
    const std::string s = detail::enum_suffix(text);
    if (s == "Collapsed") {
        return Visibility::Collapsed;
    }
    if (s == "Hidden") {
        return Visibility::Hidden;
    }
    if (s == "HitTestInvisible") {
        return Visibility::HitTestInvisible;
    }
    if (s == "SelfHitTestInvisible") {
        return Visibility::SelfHitTestInvisible;
    }
    return Visibility::Visible;
}

WidgetKind widget_kind_from_class(const std::string& class_name)
{
    if (class_name == "CanvasPanel") return WidgetKind::CanvasPanel;
    if (class_name == "Overlay") return WidgetKind::Overlay;
    if (class_name == "HorizontalBox") return WidgetKind::HorizontalBox;
    if (class_name == "VerticalBox") return WidgetKind::VerticalBox;
    if (class_name == "SizeBox") return WidgetKind::SizeBox;
    if (class_name == "ScaleBox") return WidgetKind::ScaleBox;
    if (class_name == "Border") return WidgetKind::Border;
    if (class_name == "WidgetSwitcher") return WidgetKind::WidgetSwitcher;
    if (class_name == "Button" || class_name == "UINavButtonBase") return WidgetKind::Button;
    if (class_name == "GridPanel") return WidgetKind::GridPanel;
    if (class_name == "UniformGridPanel") return WidgetKind::UniformGridPanel;
    if (class_name == "ScrollBox") return WidgetKind::ScrollBox;
    if (class_name == "Image") return WidgetKind::Image;
    if (class_name == "TextBlock" || class_name == "BCS_FitTextBlock" ||
        class_name == "BCS_ButtonGuideGlyph") {
        return WidgetKind::TextBlock;
    }
    if (class_name == "Spacer") return WidgetKind::Spacer;
    if (class_name == "ProgressBar") return WidgetKind::ProgressBar;
    if (class_name == "Slider") return WidgetKind::Slider;
    if (class_name == "BackgroundBlur") return WidgetKind::BackgroundBlur;
    return WidgetKind::Unknown;
}

const char* widget_kind_name(WidgetKind kind)
{
    switch (kind) {
    case WidgetKind::CanvasPanel: return "CanvasPanel";
    case WidgetKind::Overlay: return "Overlay";
    case WidgetKind::HorizontalBox: return "HorizontalBox";
    case WidgetKind::VerticalBox: return "VerticalBox";
    case WidgetKind::SizeBox: return "SizeBox";
    case WidgetKind::ScaleBox: return "ScaleBox";
    case WidgetKind::Border: return "Border";
    case WidgetKind::WidgetSwitcher: return "WidgetSwitcher";
    case WidgetKind::Button: return "Button";
    case WidgetKind::GridPanel: return "GridPanel";
    case WidgetKind::UniformGridPanel: return "UniformGridPanel";
    case WidgetKind::ScrollBox: return "ScrollBox";
    case WidgetKind::Image: return "Image";
    case WidgetKind::TextBlock: return "TextBlock";
    case WidgetKind::Spacer: return "Spacer";
    case WidgetKind::ProgressBar: return "ProgressBar";
    case WidgetKind::Slider: return "Slider";
    case WidgetKind::BackgroundBlur: return "BackgroundBlur";
    case WidgetKind::Unknown: default: return "Unknown";
    }
}

namespace {

std::string lower_ascii(std::string s)
{
    for (char& c : s) {
        c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    }
    return s;
}

bool json_to_state(const JsonValue& v, StateValue* out)
{
    if (v.is_bool()) {
        *out = StateValue::make_bool(v.bool_value);
        return true;
    }
    if (v.is_number()) {
        *out = StateValue::make_number(v.number_value);
        return true;
    }
    if (v.is_string()) {
        *out = StateValue::make_string(v.string_value);
        return true;
    }
    if (v.is_null()) {
        *out = StateValue::make_null();
        return true;
    }
    return false;
}

SlotData::Kind default_slot_kind(WidgetKind parent_kind)
{
    switch (parent_kind) {
    case WidgetKind::CanvasPanel: return SlotData::Kind::Canvas;
    case WidgetKind::Overlay: return SlotData::Kind::Overlay;
    case WidgetKind::HorizontalBox: return SlotData::Kind::HorizontalBox;
    case WidgetKind::VerticalBox: return SlotData::Kind::VerticalBox;
    case WidgetKind::SizeBox: return SlotData::Kind::SizeBox;
    case WidgetKind::ScaleBox: return SlotData::Kind::ScaleBox;
    case WidgetKind::Border: return SlotData::Kind::Border;
    case WidgetKind::WidgetSwitcher: return SlotData::Kind::WidgetSwitcher;
    case WidgetKind::Button: return SlotData::Kind::Button;
    case WidgetKind::GridPanel: return SlotData::Kind::Grid;
    case WidgetKind::UniformGridPanel: return SlotData::Kind::UniformGrid;
    case WidgetKind::ScrollBox: return SlotData::Kind::ScrollBox;
    default: return SlotData::Kind::Overlay;
    }
}

class SyntheticBuilder {
public:
    SyntheticBuilder(ScreenModel* model, std::string* error) : model_(model), error_(error) {}

    bool build(const JsonValue& root)
    {
        if (!root.is_object()) {
            return fail("synthetic screen root must be an object");
        }
        const JsonValue* schema = root.find("schema");
        if (!schema || !schema->is_string() || schema->string_value != "dgps4.ui_screen/1") {
            return fail("synthetic screen schema must be \"dgps4.ui_screen/1\"");
        }
        model_->source = "synthetic";
        model_->name = root.get_string("name", "synthetic");
        if (const JsonValue* ds = root.find("design_size")) {
            Vec2f size;
            if (ds->is_object() && !ds->has("x")) {
                const bool has_w = ds->has("w") || ds->has("width");
                const bool has_h = ds->has("h") || ds->has("height");
                if (!has_w || !has_h) {
                    return fail("design_size object needs w/width and h/height");
                }
                size.x = static_cast<float>(ds->get_number("w", ds->get_number("width", 0.0)));
                size.y = static_cast<float>(ds->get_number("h", ds->get_number("height", 0.0)));
            } else if (!detail::parse_vec2_value(*ds, &size)) {
                return fail("design_size must be [w,h] or {w,h}");
            }
            if (!(size.x > 0.0f) || !(size.y > 0.0f)) {
                return fail("design_size must be positive");
            }
            model_->design_width = size.x;
            model_->design_height = size.y;
        }
        if (const JsonValue* state = root.find("state")) {
            if (!state->is_object()) {
                return fail("state must be an object");
            }
            for (const auto& kv : state->object_items) {
                StateValue sv;
                if (!json_to_state(kv.second, &sv)) {
                    return fail("state \"" + kv.first + "\" must be bool, number, string or null");
                }
                model_->initial_state[kv.first] = sv;
            }
        }
        const JsonValue* root_node = root.find("root");
        if (!root_node) {
            root_node = &root;
        }
        const int idx = build_node(*root_node, -1, "", WidgetKind::Overlay, 0, true);
        if (idx < 0) {
            return false;
        }
        if (idx != 0) {
            return fail("internal error: root index is not zero");
        }
        return true;
    }

private:
    bool fail(const std::string& message)
    {
        if (error_) {
            *error_ = message;
        }
        return false;
    }

    std::string unique_path(const std::string& base)
    {
        if (model_->path_index.find(base) == model_->path_index.end()) {
            return base;
        }
        for (int i = 2; i < 10000; ++i) {
            const std::string candidate = base + "#" + std::to_string(i);
            if (model_->path_index.find(candidate) == model_->path_index.end()) {
                return candidate;
            }
        }
        return base + "#dup";
    }

    int build_node(const JsonValue& j, int parent, const std::string& parent_path,
                   WidgetKind parent_kind, int depth, bool is_root)
    {
        if (!j.is_object()) {
            fail("widget node must be an object");
            return -1;
        }
        if (depth > 64) {
            fail("synthetic screen nesting too deep");
            return -1;
        }
        if (model_->nodes.size() >= 4096) {
            fail("synthetic screen exceeds 4096 nodes");
            return -1;
        }
        const std::string type = j.get_string("type", j.get_string("class"));
        if (type.empty()) {
            fail("widget node missing \"type\"");
            return -1;
        }
        WidgetNode node;
        node.class_name = type;
        node.kind = widget_kind_from_class(type);
        if (node.kind == WidgetKind::Unknown) {
            fail("unknown synthetic widget type \"" + type + "\"");
            return -1;
        }
        node.name = j.get_string("name", is_root ? "Root" : type);
        node.parent = parent;
        node.depth = depth;
        node.path = unique_path(parent_path.empty() ? node.name : parent_path + "/" + node.name);

        if (!is_root) {
            if (const JsonValue* slot = j.find("slot")) {
                node.slot = detail::parse_slot(*slot, default_slot_kind(parent_kind));
            } else {
                node.slot.kind = default_slot_kind(parent_kind);
            }
        }
        if (const JsonValue* vis = j.find("visibility")) {
            if (!vis->is_string()) {
                fail("visibility must be a string");
                return -1;
            }
            node.visibility = parse_visibility(vis->string_value);
        }
        if (const JsonValue* op = j.find("opacity")) {
            if (!op->is_number()) {
                fail("opacity must be a number");
                return -1;
            }
            node.render_opacity = static_cast<float>(op->number_value);
        }
        node.clip_children = j.get_bool("clip", false);
        if (node.kind == WidgetKind::ScrollBox) {
            node.clip_children = true;
        }

        // Text.
        if (const JsonValue* text = j.find("text")) {
            if (text->is_string()) {
                node.text.present = true;
                node.text.text = text->string_value;
            } else if (text->is_object()) {
                detail::parse_ftext_object(*text, &node.text);
            } else {
                fail("text must be a string or FText object");
                return -1;
            }
        }
        if (node.text.present) {
            // Synthetic screens have no catalog/localization context, so the
            // literal text or the first non-empty FText fallback is displayed.
            if (!node.text.text.empty()) {
                node.resolved_text = node.text.text;
            } else if (!node.text.source_string.empty()) {
                node.resolved_text = node.text.source_string;
            } else if (!node.text.localized_string.empty()) {
                node.resolved_text = node.text.localized_string;
            } else if (!node.text.culture_invariant_string.empty()) {
                node.resolved_text = node.text.culture_invariant_string;
            } else if (!node.text.key.empty()) {
                node.resolved_text = node.text.key;
            }
        }
        node.text.font_size = static_cast<float>(j.get_number("font_size", node.text.font_size));
        node.text.has_font_size = j.has("font_size");
        detail::parse_color_field(j, "color", &node.text.color, &node.text.has_color);
        if (const JsonValue* justify = j.find("justify")) {
            if (!justify->is_string()) {
                fail("justify must be a string");
                return -1;
            }
            const std::string s = lower_ascii(justify->string_value);
            if (s == "center") {
                node.text.justify = TextJustify::Center;
            } else if (s == "right") {
                node.text.justify = TextJustify::Right;
            } else if (s == "left") {
                node.text.justify = TextJustify::Left;
            } else {
                fail("justify must be left, center or right");
                return -1;
            }
        }
        node.text.auto_wrap = j.get_bool("wrap", node.text.auto_wrap);
        node.text.wrap_text_at = static_cast<float>(j.get_number("wrap_at", node.text.wrap_text_at));
        node.text.line_height_percentage =
            static_cast<float>(j.get_number("line_height", node.text.line_height_percentage));
        node.text.is_fit_text = j.get_bool("fit_text", node.text.is_fit_text);
        node.text.fit_to_box = j.get_bool("fit_to_box", node.text.fit_to_box);
        node.text.fit_min_scale =
            static_cast<float>(j.get_number("fit_min_scale", node.text.fit_min_scale));
        if (const JsonValue* fva = j.find("fit_vertical_alignment")) {
            if (fva->is_number()) {
                node.text.fit_vertical_alignment = static_cast<int>(std::llround(fva->number_value));
            } else if (fva->is_string()) {
                std::string v = detail::enum_suffix(fva->string_value);
                if (v.compare(0, 7, "VAlign_") == 0) {
                    v = v.substr(7);
                }
                if (v == "Top" || v == "Fill") {
                    node.text.fit_vertical_alignment = 0;
                } else if (v == "Center") {
                    node.text.fit_vertical_alignment = 2;
                } else if (v == "Bottom") {
                    node.text.fit_vertical_alignment = 3;
                }
            }
        }
        node.text.fit_no_wrap_min_scale = static_cast<float>(
            j.get_number("no_wrap_min_scale", node.text.fit_no_wrap_min_scale));
        if (const JsonValue* langs = j.find("no_wrap_preferred_languages")) {
            if (!langs->is_array()) {
                fail("no_wrap_preferred_languages must be an array");
                return -1;
            }
            std::vector<std::string> parsed;
            for (const JsonValue& item : langs->array_items) {
                if (!item.is_string()) {
                    fail("no_wrap_preferred_languages entries must be strings");
                    return -1;
                }
                parsed.push_back(item.string_value);
            }
            node.text.fit_no_wrap_preferred_languages = std::move(parsed);
        }

        // Brushes.
        if (const JsonValue* brush = j.find("brush")) {
            node.brush = detail::parse_brush(*brush);
        }
        if (const JsonValue* bg = j.find("background")) {
            node.brush = detail::parse_brush(*bg);
        }
        if (const JsonValue* tint = j.find("tint")) {
            if (!detail::parse_color_value(*tint, &node.brush.tint)) {
                fail("tint must be a color string or {r,g,b,a}");
                return -1;
            }
            node.brush.has_tint = true;
        }
        if (const JsonValue* size = j.find("image_size")) {
            if (!detail::parse_vec2_value(*size, &node.brush.image_size)) {
                fail("image_size must be [w,h] or {x,y}");
                return -1;
            }
            node.brush.has_image_size = true;
        }

        if (const JsonValue* padding = j.find("padding")) {
            if (!detail::parse_margin_value(*padding, &node.content_padding)) {
                fail("padding must be [l,t,r,b] or {left,top,right,bottom}");
                return -1;
            }
        }
        if (j.has("width_override")) {
            node.has_width_override = true;
            node.width_override = static_cast<float>(j.get_number("width_override", 0.0));
        }
        if (j.has("height_override")) {
            node.has_height_override = true;
            node.height_override = static_cast<float>(j.get_number("height_override", 0.0));
        }
        if (node.kind == WidgetKind::Spacer) {
            if (const JsonValue* size = j.find("size")) {
                if (!detail::parse_vec2_value(*size, &node.spacer_size)) {
                    fail("Spacer size must be [w,h] or {x,y}");
                    return -1;
                }
                node.has_spacer_size = true;
            }
        }
        if (node.kind == WidgetKind::ScaleBox) {
            node.scale_user = static_cast<float>(j.get_number("user_scale", 0.0));
            if (const JsonValue* stretch = j.find("stretch")) {
                if (stretch->is_string()) {
                    const std::string s = detail::enum_suffix(stretch->string_value);
                    if (s == "ScaleToFill") node.scale_stretch = 1;
                    else if (s == "UserSpecified") node.scale_stretch = 2;
                    else if (s == "Fill") node.scale_stretch = 3;
                    else node.scale_stretch = 0;
                }
            }
            if (const JsonValue* dir = j.find("stretch_direction")) {
                if (dir->is_string()) {
                    const std::string s = detail::enum_suffix(dir->string_value);
                    if (s == "DownOnly") node.scale_direction = 1;
                    else if (s == "UpOnly") node.scale_direction = 2;
                    else node.scale_direction = 0;
                }
            }
        }
        if (node.kind == WidgetKind::WidgetSwitcher) {
            node.switcher_index = j.get_int("active_index", 0);
        }
        if (node.kind == WidgetKind::ProgressBar) {
            node.percent = static_cast<float>(j.get_number("percent", 1.0));
        }
        if (node.kind == WidgetKind::Slider) {
            node.slider_value = static_cast<float>(j.get_number("value", node.slider_value));
            if (const JsonValue* bc = j.find("bar_color")) {
                if (detail::parse_color_value(*bc, &node.bar_color)) {
                    node.has_bar_color = true;
                }
            }
            if (const JsonValue* hc = j.find("handle_color")) {
                if (detail::parse_color_value(*hc, &node.handle_color)) {
                    node.has_handle_color = true;
                }
            }
        }
        if (node.kind == WidgetKind::UniformGridPanel) {
            const JsonValue* sp = j.find_any({"slot_padding", "grid_padding"});
            if (sp && detail::parse_margin_value(*sp, &node.grid_padding)) {
                // parsed
            }
        }
        if (node.kind == WidgetKind::BackgroundBlur) {
            node.blur_strength = static_cast<float>(
                j.get_number("blur", j.get_number("strength", j.get_number("blur_strength", 0.0))));
        }
        if (node.kind == WidgetKind::Button) {
            node.focusable = true;
        }
        node.focusable = j.get_bool("focusable", node.focusable);
        node.on_click = j.get_string("on_click");
        if (const JsonValue* nav = j.find("nav")) {
            if (nav->is_object()) {
                node.nav.up = nav->get_string("up");
                node.nav.down = nav->get_string("down");
                node.nav.left = nav->get_string("left");
                node.nav.right = nav->get_string("right");
            }
        }
        if (const JsonValue* brushes = j.find("brushes")) {
            const JsonValue* normal = brushes->find("normal");
            if (!normal) {
                normal = brushes->find("background");
            }
            if (normal) {
                node.brush = detail::parse_brush(*normal);
            } else if (brushes->is_object() &&
                       (brushes->has("ResourceObject") || brushes->has("TintColor") ||
                        brushes->has("tint") || brushes->has("DrawAs") ||
                        brushes->has("draw_as"))) {
                node.brush = detail::parse_brush(*brushes);
            }
            const JsonValue* hovered = brushes->find("hovered");
            if (!hovered) {
                hovered = brushes->find("fill");
            }
            if (hovered) node.brush_hovered = detail::parse_brush(*hovered);
            if (const JsonValue* v = brushes->find("pressed")) node.brush_pressed = detail::parse_brush(*v);
            if (const JsonValue* v = brushes->find("disabled")) node.brush_disabled = detail::parse_brush(*v);
        }
        if (const JsonValue* style = j.find("style")) {
            detail::parse_brush_state_map(*style, &node.brush, &node.brush_hovered,
                                          &node.brush_pressed, &node.brush_disabled);
        }
        if (const JsonValue* colors = j.find("text_colors")) {
            detail::parse_color_field(*colors, "default", &node.text_default_color,
                                      &node.has_text_default_color);
            detail::parse_color_field(*colors, "navigated", &node.text_nav_color,
                                      &node.has_text_nav_color);
        }
        if (const JsonValue* when = j.find("visible_when")) {
            node.visible_when.present = true;
            if (when->is_string()) {
                std::string s = when->string_value;
                const std::size_t b = s.find_first_not_of(" \t\r\n");
                const std::size_t e = s.find_last_not_of(" \t\r\n");
                if (b == std::string::npos) {
                    fail("visible_when variable name is empty");
                    return -1;
                }
                s = s.substr(b, e - b + 1);
                bool negate = false;
                if (!s.empty() && s[0] == '!') {
                    negate = true;
                    s.erase(s.begin());
                    const std::size_t b2 = s.find_first_not_of(" \t\r\n");
                    s = b2 == std::string::npos ? std::string() : s.substr(b2);
                }
                if (s.empty()) {
                    fail("visible_when variable name is empty");
                    return -1;
                }
                node.visible_when.variable = s;
                node.visible_when.op = negate ? VisibilityBinding::Op::IsFalse
                                              : VisibilityBinding::Op::IsTrue;
            } else if (when->is_object()) {
                node.visible_when.variable = when->get_string("var", when->get_string("variable"));
                if (node.visible_when.variable.empty()) {
                    fail("visible_when object needs \"var\"");
                    return -1;
                }
                const JsonValue* eq = when->find("eq");
                if (!eq) {
                    eq = when->find("equals");
                }
                if (eq) {
                    if (!json_to_state(*eq, &node.visible_when.expected)) {
                        fail("visible_when \"eq\" must be bool, number, string or null");
                        return -1;
                    }
                    node.visible_when.op = VisibilityBinding::Op::Equals;
                } else {
                    node.visible_when.op = VisibilityBinding::Op::IsTrue;
                }
            } else {
                fail("visible_when must be a variable string or object");
                return -1;
            }
        }

        const int index = static_cast<int>(model_->nodes.size());
        model_->nodes.push_back(std::move(node));
        model_->path_index[model_->nodes[index].path] = index;

        if (const JsonValue* children = j.find("children")) {
            if (!children->is_array()) {
                fail("children must be an array");
                return -1;
            }
            const WidgetKind pk = model_->nodes[index].kind;
            const std::string parent_path_copy = model_->nodes[index].path;
            for (const JsonValue& child : children->array_items) {
                const int ci = build_node(child, index, parent_path_copy, pk, depth + 1, false);
                if (ci < 0) {
                    return -1;
                }
                model_->nodes[index].children.push_back(ci);
            }
        }
        return index;
    }

    ScreenModel* model_;
    std::string* error_;
};

}  // namespace

bool build_synthetic_screen(const JsonValue& root, ScreenModel* out, std::string* error)
{
    if (!out) {
        if (error) {
            *error = "null output model";
        }
        return false;
    }
    ScreenModel model;
    SyntheticBuilder builder(&model, error);
    if (!builder.build(root)) {
        return false;
    }
    *out = std::move(model);
    return true;
}

bool load_synthetic_screen(const std::string& json_text, ScreenModel* out, std::string* error)
{
    JsonValue root;
    std::string parse_error;
    if (!parse_json(json_text, &root, &parse_error)) {
        if (error) {
            *error = parse_error;
        }
        return false;
    }
    return build_synthetic_screen(root, out, error);
}

}  // namespace dg::ui
