// Extracted e06 layout -> ScreenModel builder with embedded UserWidget
// expansion (e.g. WB_UINavButton_UseImage_C -> SizeBox/NavButton/NavText).
#include "ui/runtime/ui_catalog.h"

#include <algorithm>
#include <cmath>

#include "ui/runtime/ui_native_overkill_bonus.h"
#include "ui/runtime/ui_parse.h"

namespace dg::ui {

namespace {

std::string lower_ascii(std::string s)
{
    for (char& c : s) {
        c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    }
    return s;
}

bool ends_with(const std::string& s, const std::string& suffix)
{
    return s.size() >= suffix.size() &&
           s.compare(s.size() - suffix.size(), suffix.size(), suffix) == 0;
}

bool brush_defined(const Brush& b)
{
    return b.has_resource || b.has_tint || b.has_image_size || !b.draw_as.empty();
}

// Combines the visibility of an outer UserWidget instance with the visibility
// of its embedded root widget doc (both apply in UMG: either one can collapse,
// hide or block hit testing for the subtree).
Visibility combine_visibility(Visibility outer, Visibility inner)
{
    if (outer == Visibility::Collapsed || inner == Visibility::Collapsed) {
        return Visibility::Collapsed;
    }
    if (outer == Visibility::Hidden || inner == Visibility::Hidden) {
        return Visibility::Hidden;
    }
    if (outer == Visibility::HitTestInvisible || inner == Visibility::HitTestInvisible) {
        return Visibility::HitTestInvisible;
    }
    if (outer == Visibility::SelfHitTestInvisible ||
        inner == Visibility::SelfHitTestInvisible) {
        return Visibility::SelfHitTestInvisible;
    }
    return Visibility::Visible;
}

bool has_own_text(const TextSpec& t)
{
    return t.present && (!t.key.empty() || !t.source_string.empty() || !t.text.empty() ||
                         !t.culture_invariant_string.empty() || !t.localized_string.empty());
}

void copy_ftext_raw(TextSpec& dst, const TextSpec& src)
{
    dst.present = src.present;
    dst.history_type = src.history_type;
    dst.key = src.key;
    dst.table = src.table;
    dst.source_string = src.source_string;
    dst.localized_string = src.localized_string;
    dst.text = src.text;
    dst.culture_invariant_string = src.culture_invariant_string;
    dst.name_space = src.name_space;
}

void parse_text_justify(const std::string& value, TextJustify* out)
{
    const std::string s = detail::enum_suffix(value);
    if (s == "Center") {
        *out = TextJustify::Center;
    } else if (s == "Right") {
        *out = TextJustify::Right;
    } else if (s == "Left") {
        *out = TextJustify::Left;
    }
}

int parse_stretch(const std::string& value)
{
    const std::string s = detail::enum_suffix(value);
    if (s == "ScaleToFill") return 1;
    if (s == "UserSpecified") return 2;
    if (s == "Fill") return 3;
    return 0;  // ScaleToFit (default)
}

int parse_stretch_direction(const std::string& value)
{
    const std::string s = detail::enum_suffix(value);
    if (s == "DownOnly") return 1;
    if (s == "UpOnly") return 2;
    return 0;
}

void apply_extracted_properties(WidgetNode& node, const JsonValue& props,
                                std::vector<std::string>* warnings)
{
    if (!props.is_object()) {
        return;
    }
    const bool text_like = node.kind == WidgetKind::TextBlock;

    // Generic text color properties (also used by expanded nav buttons).
    Color c;
    bool has = false;
    if (detail::parse_color_field(props, "TextDefaultColor", &c, &has) && has) {
        node.has_text_default_color = true;
        node.text_default_color = c;
    }
    if (detail::parse_color_field(props, "TextNavigatedColor", &c, &has) && has) {
        node.has_text_nav_color = true;
        node.text_nav_color = c;
    }

    if (text_like) {
        if (detail::parse_color_field(props, "ColorAndOpacity", &c, &has) && has) {
            node.text.color = c;
            node.text.has_color = true;
        }
        if (const JsonValue* j = props.find("Justification")) {
            if (j->is_string()) {
                parse_text_justify(j->string_value, &node.text.justify);
            }
        }
        if (const JsonValue* j = props.find("AutoWrapText")) {
            if (j->is_bool()) {
                node.text.auto_wrap = j->bool_value;
            }
        }
        if (const JsonValue* j = props.find("WrapTextAt")) {
            if (j->is_number()) {
                node.text.wrap_text_at = static_cast<float>(j->number_value);
            }
        }
        if (const JsonValue* j = props.find("LineHeightPercentage")) {
            if (j->is_number() && j->number_value > 0.0) {
                node.text.line_height_percentage = static_cast<float>(j->number_value);
            }
        }
        if (const JsonValue* j = props.find("ShadowOffset")) {
            Vec2f v;
            if (detail::parse_vec2_value(*j, &v)) {
                node.text.has_shadow = true;
                node.text.shadow_offset = v;
            }
        }
        if (detail::parse_color_field(props, "ShadowColorAndOpacity", &c, &has) && has) {
            node.text.has_shadow = true;
            node.text.shadow_color = c;
        }
        if (const JsonValue* j = props.find("Margin")) {
            detail::parse_margin_value(*j, &node.text.margin);
        }
        if (const JsonValue* j = props.find("MinScale")) {
            if (j->is_number()) {
                node.text.fit_min_scale = static_cast<float>(j->number_value);
            }
        }
    }

    if (node.kind == WidgetKind::Image) {
        if (const JsonValue* brush = props.find("Brush")) {
            node.brush = detail::parse_brush(*brush);
        }
        if (detail::parse_color_field(props, "ColorAndOpacity", &c, &has) && has) {
            node.brush.has_tint = true;
            node.brush.tint = c;
        }
    }

    if (node.kind == WidgetKind::Border) {
        if (const JsonValue* bg = props.find("Background")) {
            node.brush = detail::parse_brush(*bg);
        }
        if (detail::parse_color_field(props, "BrushColor", &c, &has) && has) {
            node.brush.has_tint = true;
            node.brush.tint = c;
        }
        if (const JsonValue* pad = props.find("Padding")) {
            detail::parse_margin_value(*pad, &node.content_padding);
        }
    }

    if (node.kind == WidgetKind::Button) {
        if (const JsonValue* style = props.find("WidgetStyle")) {
            detail::parse_brush_state_map(*style, &node.brush, &node.brush_hovered,
                                          &node.brush_pressed, &node.brush_disabled);
            if (detail::parse_button_disabled_foreground(*style, &c)) {
                node.has_text_disabled_color = true;
                node.text_disabled_color = c;
            }
        }
    }
    // "Button Style" is emitted on expanded nav button classes and mirrors
    // WidgetStyle; parse it regardless of kind so expansion can transfer it.
    if (const JsonValue* style = props.find("Button Style")) {
        detail::parse_brush_state_map(*style, &node.brush, &node.brush_hovered,
                                      &node.brush_pressed, &node.brush_disabled);
        if (detail::parse_button_disabled_foreground(*style, &c)) {
            node.has_text_disabled_color = true;
            node.text_disabled_color = c;
        }
    }
    if (const JsonValue* focusable = props.find("IsFocusable")) {
        if (focusable->is_bool()) {
            node.focusable = focusable->bool_value;
        }
    }
    if (const JsonValue* text = props.find("ComponentText")) {
        if (text->is_object()) {
            detail::parse_ftext_object(*text, &node.text);
        }
    }
    if (!node.text.present) {
        if (const JsonValue* text = props.find("Text")) {
            if (text->is_object()) {
                detail::parse_ftext_object(*text, &node.text);
            }
        }
    }
    // Promoted FText parameters on UserWidget instances (e.g.
    // WB_Setting.WB_Common_Frame.HeadingText = SYS_05BTN_SET_000, tab buttons
    // LabelText = SYS_05BTN_SET_010, WB_Title Version, dialogue TitleText).
    // The embedded widget document only carries design-time defaults, so
    // expansion needs the outer binding to replace the inner TextBlock value
    // with the localized parameter string. Only harvested from widget
    // instances ("_C") so plain TextBlocks keep their own Text/ComponentText.
    if (!node.text.present && ends_with(node.class_name, "_C")) {
        static const char* const kPromotedTextProps[] = {
            "LabelText",       "HeadingText",  "HeadingSerifText", "TitleText",
            "DescriptionText", "Text_Right",   "In Text",          "PreviewDialogueText",
            "Name",
        };
        for (const char* prop : kPromotedTextProps) {
            const JsonValue* text = props.find(prop);
            if (text != nullptr && text->is_object()) {
                detail::parse_ftext_object(*text, &node.text);
                if (node.text.present) {
                    node.promoted_text_property = prop;
                    break;
                }
            }
        }
    }

    if (node.kind == WidgetKind::SizeBox || ends_with(node.class_name, "_C")) {
        const JsonValue* w = props.find("WidthOverride");
        const JsonValue* wf = props.find("bOverride_WidthOverride");
        if (w && w->is_number() && (!wf || (wf->is_bool() && wf->bool_value))) {
            node.has_width_override = true;
            node.width_override = static_cast<float>(w->number_value);
        }
        const JsonValue* h = props.find("HeightOverride");
        const JsonValue* hf = props.find("bOverride_HeightOverride");
        if (h && h->is_number() && (!hf || (hf->is_bool() && hf->bool_value))) {
            node.has_height_override = true;
            node.height_override = static_cast<float>(h->number_value);
        }
    }
    if (ends_with(node.class_name, "_C")) {
        // Promoted nav-button properties live on the UserWidget instance in the
        // parent widget blueprint.
        const JsonValue* w = props.find("In Width Override");
        if (w && w->is_number()) {
            node.has_width_override = true;
            node.width_override = static_cast<float>(w->number_value);
        }
        const JsonValue* h = props.find("In Height Override");
        if (h && h->is_number()) {
            node.has_height_override = true;
            node.height_override = static_cast<float>(h->number_value);
        }
    }

    if (node.kind == WidgetKind::Spacer) {
        if (const JsonValue* size = props.find("Size")) {
            Vec2f v;
            if (detail::parse_vec2_value(*size, &v)) {
                node.has_spacer_size = true;
                node.spacer_size = v;
            }
        }
    }
    if (node.kind == WidgetKind::ScaleBox) {
        if (const JsonValue* s = props.find("Stretch")) {
            if (s->is_string()) {
                node.scale_stretch = parse_stretch(s->string_value);
            }
        }
        if (const JsonValue* d = props.find("StretchDirection")) {
            if (d->is_string()) {
                node.scale_direction = parse_stretch_direction(d->string_value);
            }
        }
        if (const JsonValue* u = props.find("UserSpecifiedScale")) {
            if (u->is_number()) {
                node.scale_user = static_cast<float>(u->number_value);
            }
        }
    }
    if (node.kind == WidgetKind::WidgetSwitcher) {
        if (const JsonValue* a = props.find("ActiveWidgetIndex")) {
            if (a->is_number()) {
                node.switcher_index = static_cast<int>(std::llround(a->number_value));
            }
        }
    }
    if (node.kind == WidgetKind::ProgressBar) {
        if (const JsonValue* p = props.find("Percent")) {
            if (p->is_number()) {
                node.percent = static_cast<float>(p->number_value);
            }
        }
        if (const JsonValue* ws = props.find("WidgetStyle")) {
            if (ws->is_object()) {
                if (const JsonValue* bg = ws->find("BackgroundImage")) {
                    node.brush = detail::parse_brush(*bg);
                }
                if (const JsonValue* fill = ws->find("FillImage")) {
                    node.brush_hovered = detail::parse_brush(*fill);
                }
            }
        }
        // Slate multiplies the fill image by FillColorAndOpacity (FLinearColor
        // stored directly as r/g/b/a), e.g. WB_GameOver_Gauge EXPbar fill.
        if (detail::parse_color_field(props, "FillColorAndOpacity", &c, &has) && has) {
            node.brush_hovered.has_tint = true;
            node.brush_hovered.tint = c;
        }
    }
    if (node.kind == WidgetKind::Slider) {
        if (detail::parse_color_field(props, "SliderBarColor", &c, &has) && has) {
            node.has_bar_color = true;
            node.bar_color = c;
        }
        if (detail::parse_color_field(props, "SliderHandleColor", &c, &has) && has) {
            node.has_handle_color = true;
            node.handle_color = c;
        }
        if (const JsonValue* v = props.find("Value")) {
            if (v->is_number()) {
                node.slider_value = static_cast<float>(v->number_value);
            }
        }
    }
    if (node.kind == WidgetKind::BackgroundBlur) {
        if (const JsonValue* s = props.find("BlurStrength")) {
            if (s->is_number()) {
                node.blur_strength = static_cast<float>(s->number_value);
            }
        }
    }
    if (node.kind == WidgetKind::UniformGridPanel) {
        if (const JsonValue* pad = props.find("SlotPadding")) {
            detail::parse_margin_value(*pad, &node.grid_padding);
        }
    }
    if (const JsonValue* clipping = props.find("Clipping")) {
        if (clipping->is_string() &&
            lower_ascii(detail::enum_suffix(clipping->string_value)) == "cliptobounds") {
            node.clip_children = true;
        }
    }
    (void)warnings;
}

void parse_render_transform(const JsonValue& w, WidgetNode* node)
{
    if (const JsonValue* rt = w.find("render_transform")) {
        if (rt->is_object()) {
            node->render_transform.present = true;
            if (const JsonValue* s = rt->find("Scale")) {
                detail::parse_vec2_value(*s, &node->render_transform.scale);
            }
            if (const JsonValue* t = rt->find("Translation")) {
                detail::parse_vec2_value(*t, &node->render_transform.translation);
            }
            if (const JsonValue* a = rt->find("Angle")) {
                if (a->is_number()) {
                    node->render_transform.angle = static_cast<float>(a->number_value);
                }
            }
        }
    }
    if (const JsonValue* pivot = w.find("render_transform_pivot")) {
        detail::parse_vec2_value(*pivot, &node->render_transform.pivot);
    }
}

bool parse_widget_document_flat(const JsonValue& doc, const std::string& asset_name,
                                ScreenModel* model, int* root_index, std::string* error)
{
    if (!doc.is_object()) {
        if (error) *error = "widget document is not an object";
        return false;
    }
    if (doc.get_string("schema") != "dgps4.ui_widget_layout/1") {
        if (error) *error = "unsupported widget layout schema: " + doc.get_string("schema");
        return false;
    }
    const JsonValue* widgets = doc.find("widgets");
    if (!widgets || !widgets->is_array() || widgets->array_items.empty()) {
        if (error) *error = asset_name + ": widget document has no widgets";
        return false;
    }
    model->nodes.clear();
    model->path_index.clear();
    model->source = "extracted";
    model->source_asset = asset_name;
    model->name = asset_name;

    std::vector<std::string> original_paths;
    original_paths.reserve(widgets->array_items.size());
    for (const JsonValue& w : widgets->array_items) {
        if (!w.is_object()) {
            if (error) *error = asset_name + ": widget entry is not an object";
            return false;
        }
        WidgetNode node;
        const std::string orig_path = w.get_string("path");
        if (orig_path.empty()) {
            if (error) *error = asset_name + ": widget entry missing path";
            return false;
        }
        if (model->path_index.find(orig_path) != model->path_index.end()) {
            if (error) *error = asset_name + ": duplicate widget path " + orig_path;
            return false;
        }
        node.path = orig_path;
        node.name = w.get_string("name");
        node.class_name = w.get_string("class");
        if (node.name.empty()) {
            const std::size_t slash = orig_path.rfind('/');
            node.name = slash == std::string::npos ? orig_path : orig_path.substr(slash + 1);
        }
        node.kind = widget_kind_from_class(node.class_name);
        node.depth = w.get_int("depth", 0);
        if (const JsonValue* vis = w.find("visibility")) {
            if (vis->is_string()) {
                node.visibility = parse_visibility(vis->string_value);
            }
        }
        node.render_opacity = static_cast<float>(w.get_number("render_opacity", 1.0));
        if (node.kind == WidgetKind::ScrollBox) {
            node.clip_children = true;
        }
        parse_render_transform(w, &node);
        if (const JsonValue* slot = w.find("slot")) {
            if (slot->is_object()) {
                node.slot = detail::parse_slot(*slot, SlotData::Kind::None);
            }
        }
        if (const JsonValue* text = w.find("text")) {
            if (text->is_object()) {
                detail::parse_ftext_object(*text, &node.text);
            }
        }
        if (const JsonValue* font = w.find("font")) {
            if (font->is_object()) {
                if (const JsonValue* size = font->find("Size")) {
                    if (size->is_number() && size->number_value > 0.0) {
                        node.text.font_size = static_cast<float>(size->number_value);
                        node.text.has_font_size = true;
                    }
                }
                node.text.typeface = font->get_string("TypefaceFontName");
                if (const JsonValue* fo = font->find("FontObject")) {
                    if (fo->is_object()) {
                        node.text.font_name = fo->get_string("name");
                    }
                }
            }
        }
        if (node.class_name == "BCS_FitTextBlock") {
            node.text.is_fit_text = true;
        }
        if (node.kind == WidgetKind::Button) {
            node.focusable = true;
        }
        if (const JsonValue* props = w.find("properties")) {
            apply_extracted_properties(node, *props, &model->warnings);
        }
        model->path_index[orig_path] = model->nodes.size();
        model->nodes.push_back(std::move(node));
        original_paths.push_back(orig_path);
    }

    // Resolve children (ordered paths) and parent indices.
    for (std::size_t i = 0; i < widgets->array_items.size(); ++i) {
        const JsonValue& w = widgets->array_items[i];
        if (const JsonValue* children = w.find("children")) {
            if (children->is_array()) {
                for (const JsonValue& c : children->array_items) {
                    if (!c.is_string()) {
                        continue;
                    }
                    const auto it = model->path_index.find(c.string_value);
                    if (it != model->path_index.end()) {
                        model->nodes[i].children.push_back(it->second);
                        model->nodes[it->second].parent = static_cast<int>(i);
                    }
                }
            }
        }
        if (const JsonValue* parent = w.find("parent")) {
            if (parent->is_string()) {
                const auto it = model->path_index.find(parent->string_value);
                if (it != model->path_index.end() && model->nodes[i].parent < 0) {
                    model->nodes[i].parent = it->second;
                }
            }
        }
    }

    std::string root_path;
    const JsonValue* root = doc.find("root_widget");
    if (root && root->is_string()) {
        root_path = root->string_value;
    } else if (root && root->is_object()) {
        root_path = root->get_string("path");
    }
    if (root_path.empty()) {
        if (error) *error = asset_name + ": widget document has no root_widget";
        return false;
    }
    const auto root_it = model->path_index.find(root_path);
    if (root_it == model->path_index.end()) {
        if (error) *error = asset_name + ": root_widget path not found: " + root_path;
        return false;
    }
    *root_index = root_it->second;
    model->initial_state.clear();
    return true;
}

// Extracts the class-default `Button Style` brushes recorded in a widget
// document's `asset_refs` (`default:Default__<Class>_C.Button Style.<State>.
// ResourceObject`). UINav user widgets carry their real runtime button art in
// the class defaults (e.g. WB_UINavButton_Text_C -> Base_Button_Normal_/
// Hovered_/Pressed_), while the design-time tree's embedded NavButton still
// holds a designer placeholder WidgetStyle. Instances without their own
// `Button Style` override must use these class defaults, not the placeholder.
struct ClassDefaultButtonBrushes {
    Brush normal;
    Brush hovered;
    Brush pressed;
    Brush disabled;
    bool has_disabled_foreground = false;
    Color disabled_foreground{1.0f, 1.0f, 1.0f, 1.0f};
};

ClassDefaultButtonBrushes class_default_button_brushes(const JsonValue& child_doc,
                                                       const std::string& base)
{
    ClassDefaultButtonBrushes out;
    // Class-default Button Style foreground colors live in the widget
    // blueprint CDO defaults (widget_blueprint.defaults["Button Style"]).
    if (const JsonValue* wb = child_doc.find("widget_blueprint")) {
        if (wb->is_object()) {
            if (const JsonValue* defaults = wb->find("defaults")) {
                if (defaults->is_object()) {
                    if (const JsonValue* style = defaults->find("Button Style")) {
                        if (detail::parse_button_disabled_foreground(
                                *style, &out.disabled_foreground)) {
                            out.has_disabled_foreground = true;
                        }
                    }
                }
            }
        }
    }
    const JsonValue* refs = child_doc.find("asset_refs");
    if (refs == nullptr || !refs->is_array()) {
        return out;
    }
    const std::string prefix = "default:Default__" + base + "_C.Button Style.";
    const std::string suffix = ".ResourceObject";
    for (const JsonValue& ref : refs->array_items) {
        if (!ref.is_object()) {
            continue;
        }
        const std::string name = ref.get_string("name");
        const std::string path = ref.get_string("path", name);
        if (name.empty() && path.empty()) {
            continue;
        }
        const JsonValue* by = ref.find("referenced_by");
        if (by == nullptr || !by->is_array()) {
            continue;
        }
        for (const JsonValue& item : by->array_items) {
            if (!item.is_string()) {
                continue;
            }
            const std::string& loc = item.string_value;
            if (loc.size() <= prefix.size() + suffix.size() ||
                loc.compare(0, prefix.size(), prefix) != 0 ||
                loc.compare(loc.size() - suffix.size(), suffix.size(), suffix) != 0) {
                continue;
            }
            const std::string state =
                loc.substr(prefix.size(), loc.size() - prefix.size() - suffix.size());
            Brush* target = nullptr;
            if (state == "Normal") {
                target = &out.normal;
            } else if (state == "Hovered") {
                target = &out.hovered;
            } else if (state == "Pressed") {
                target = &out.pressed;
            } else if (state == "Disabled") {
                target = &out.disabled;
            }
            if (target != nullptr) {
                target->resource_name = name;
                target->resource_path = path;
                target->resource_class = ref.get_string("class");
                target->has_resource = !path.empty() || !name.empty();
            }
        }
    }
    return out;
}

// Recovered PreConstruct sizing semantics from analysis/ui/umg_bytecode_lift.json.
// These five widget blueprints reach, from PreConstruct -> ExecuteUbergraph,
// SizeBox_0->SizeBox.SetWidthOverride(In Width Override) and
// SetHeightOverride(In Height Override). The design-time widget tree keeps
// placeholder SizeBox_0 extents (e.g. WB_UINavButton_Text 488.4855x200) while
// `widget_blueprint.defaults` stores the runtime parameter defaults (380x66).
// Instances with a promoted override use it; instances without one inherit
// the template class default, exactly as the PreConstruct call executes it.
bool preconstruct_sets_size_override(const std::string& base)
{
    return base == "WB_UINavButton_Text" || base == "WB_UINavButton_NoImage" ||
           base == "WB_UINavButton_UseImage" ||
           base == "WB_TutorialDialogButton" ||
           base == "WB_ChoiseSimpleButton";
}

const JsonValue* widget_blueprint_defaults(const JsonValue& doc)
{
    const JsonValue* wb = doc.find("widget_blueprint");
    if (wb == nullptr || !wb->is_object()) {
        return nullptr;
    }
    const JsonValue* defaults = wb->find("defaults");
    if (defaults == nullptr || !defaults->is_object()) {
        return nullptr;
    }
    return defaults;
}

struct PreconstructSizeDefaults {
    bool has_width = false;
    float width = 0.0f;
    bool has_height = false;
    float height = 0.0f;
};

PreconstructSizeDefaults preconstruct_size_defaults(const JsonValue& child_doc,
                                                    const std::string& base)
{
    PreconstructSizeDefaults out;
    if (!preconstruct_sets_size_override(base)) {
        return out;
    }
    const JsonValue* defaults = widget_blueprint_defaults(child_doc);
    if (defaults == nullptr) {
        return out;
    }
    const JsonValue* w = defaults->find("In Width Override");
    if (w != nullptr && w->is_number()) {
        out.has_width = true;
        out.width = static_cast<float>(w->number_value);
    }
    const JsonValue* h = defaults->find("In Height Override");
    if (h != nullptr && h->is_number()) {
        out.has_height = true;
        out.height = static_cast<float>(h->number_value);
    }
    return out;
}

// Promoted FText parameter -> inner TextBlock bindings recovered from
// ExecuteUbergraph_<Widget>. `set_in_preconstruct` is true when PreConstruct
// reaches the SetText call:
//   WB_ChoiseHandItem_Right PreConstruct -> L1129 goto L190
//       TextBox_Right.SetText(Text_Right)
//   WB_Common_OperateGuideItem PreConstruct -> L10 TextBlock_54.SetText(In Text)
//   WB_CommonButton PreConstruct -> L466 goto L10 TextBlock.SetText(In Text)
//   WB_MainGame_Board_Score PreConstruct -> L83 TextBlock_Name.SetText(Name)
//   WB_Setting_TabButton PreConstruct -> L10 Label.SetText(LabelText)
//   WB_Setting_VolumeRow PreConstruct -> L10 Label.SetText(LabelText)
// WB_MessageBlackBelt binds TextBlock_38.SetText(In Text) from Construct (L61).
struct PromotedTextTarget {
    const char* widget;
    const char* property;
    const char* target_node;
    bool set_in_preconstruct;
};

constexpr PromotedTextTarget kPromotedTextTargets[] = {
    {"WB_ChoiseHandItem_Right", "Text_Right", "TextBox_Right", true},
    {"WB_Common_OperateGuideItem", "In Text", "TextBlock_54", true},
    {"WB_CommonButton", "In Text", "TextBlock", true},
    {"WB_MainGame_Board_Score", "Name", "TextBlock_Name", true},
    {"WB_Setting_TabButton", "LabelText", "Label", true},
    {"WB_Setting_VolumeRow", "LabelText", "Label", true},
    {"WB_MessageBlackBelt", "In Text", "TextBlock_38", false},
};

const PromotedTextTarget* find_promoted_text_target(const std::string& base,
                                                   const std::string& property)
{
    if (property.empty()) {
        return nullptr;
    }
    for (const PromotedTextTarget& target : kPromotedTextTargets) {
        if (base == target.widget && property == target.property) {
            return &target;
        }
    }
    return nullptr;
}

bool preconstruct_text_default(const JsonValue& doc, const std::string& base,
                               TextSpec* out, const PromotedTextTarget** mapping)
{
    for (const PromotedTextTarget& target : kPromotedTextTargets) {
        if (!target.set_in_preconstruct || base != target.widget) {
            continue;
        }
        // A CDO property absent from widget_blueprint.defaults has its empty
        // default value (e.g. WB_Setting_VolumeRow.LabelText), and PreConstruct
        // still executes SetText with that empty FText.
        TextSpec spec;
        const JsonValue* defaults = widget_blueprint_defaults(doc);
        if (defaults != nullptr) {
            const JsonValue* value = defaults->find(target.property);
            if (value != nullptr && value->is_object()) {
                detail::parse_ftext_object(*value, &spec);
            }
        }
        spec.present = true;
        if (out != nullptr) {
            *out = spec;
        }
        if (mapping != nullptr) {
            *mapping = &target;
        }
        return true;
    }
    return false;
}

// Applies the recovered PreConstruct behavior to a widget document being
// instantiated as the top-level screen/aux layout (no outer instance).
void apply_document_preconstruct_defaults(const JsonValue& doc,
                                          const std::string& base,
                                          ScreenModel& model, int root_index)
{
    const PreconstructSizeDefaults class_sizes =
        preconstruct_size_defaults(doc, base);
    if ((class_sizes.has_width || class_sizes.has_height) && root_index >= 0 &&
        root_index < static_cast<int>(model.nodes.size())) {
        WidgetNode& root = model.nodes[static_cast<std::size_t>(root_index)];
        if (root.kind == WidgetKind::SizeBox) {
            if (class_sizes.has_width) {
                root.has_width_override = true;
                root.width_override = class_sizes.width;
            }
            if (class_sizes.has_height) {
                root.has_height_override = true;
                root.height_override = class_sizes.height;
            }
        }
    }
    TextSpec class_text;
    const PromotedTextTarget* mapping = nullptr;
    if (!preconstruct_text_default(doc, base, &class_text, &mapping) ||
        mapping == nullptr) {
        return;
    }
    int target_index = -1;
    for (int idx = 0; idx < static_cast<int>(model.nodes.size()); ++idx) {
        const WidgetNode& node = model.nodes[static_cast<std::size_t>(idx)];
        if (node.kind == WidgetKind::TextBlock &&
            node.name == mapping->target_node) {
            target_index = idx;
            break;
        }
    }
    if (target_index < 0) {
        return;
    }
    WidgetNode& target = model.nodes[static_cast<std::size_t>(target_index)];
    copy_ftext_raw(target.text, class_text);
    if (target.visibility == Visibility::Collapsed) {
        target.visibility = Visibility::Visible;
    }
}

std::string unique_model_path(ScreenModel& model, const std::string& base)
{
    if (model.path_index.find(base) == model.path_index.end()) {
        return base;
    }
    for (int i = 2; i < 10000; ++i) {
        const std::string candidate = base + "#" + std::to_string(i);
        if (model.path_index.find(candidate) == model.path_index.end()) {
            return candidate;
        }
    }
    return base + "#dup";
}

void expand_embedded_widgets(WidgetCatalog& catalog, ScreenModel& model,
                             const InstantiateOptions& options)
{
    bool node_limit_warned = false;
    for (std::size_t i = 0; i < model.nodes.size(); ++i) {
        const WidgetNode outer = model.nodes[i];  // copy: vector may reallocate below
        if (!outer.expanded_from.empty()) {
            continue;
        }
        if (!ends_with(outer.class_name, "_C")) {
            continue;
        }
        const std::string base = outer.class_name.substr(0, outer.class_name.size() - 2);
        const CatalogPackage* pkg = catalog.find_package(base);
        if (!pkg) {
            continue;
        }
        if (!options.expand_embedded) {
            continue;
        }
        // Cycle guard + expansion depth limit.
        bool cycle = false;
        int depth_chain = 0;
        for (int p = outer.parent; p >= 0 && p < static_cast<int>(model.nodes.size());
             p = model.nodes[static_cast<std::size_t>(p)].parent) {
            const WidgetNode& anc = model.nodes[static_cast<std::size_t>(p)];
            if (anc.expanded_from == base) {
                cycle = true;
                break;
            }
            if (!anc.expanded_from.empty()) {
                ++depth_chain;
            }
            if (p == anc.parent) {
                break;
            }
        }
        if (cycle || depth_chain >= options.max_expand_depth) {
            model.warnings.push_back("embedded expansion skipped (cycle/depth) for " +
                                     outer.class_name + " at " + outer.path);
            continue;
        }
        std::string child_doc_error;
        const JsonValue* child_doc = catalog.document(base, &child_doc_error);
        if (!child_doc) {
            model.warnings.push_back("embedded expansion failed for " + outer.class_name +
                                     " at " + outer.path + ": " + child_doc_error);
            continue;
        }
        ScreenModel temp;
        int temp_root = 0;
        std::string parse_error;
        if (!parse_widget_document_flat(*child_doc, pkg->asset_name, &temp, &temp_root,
                                        &parse_error)) {
            model.warnings.push_back("embedded expansion parse failed for " +
                                     outer.class_name + " at " + outer.path + ": " + parse_error);
            continue;
        }
        const std::size_t added = temp.nodes.size() - 1;
        if (model.nodes.size() + added > static_cast<std::size_t>(std::max(1, options.max_nodes))) {
            if (!node_limit_warned) {
                model.warnings.push_back("embedded expansion stopped at max_nodes=" +
                                         std::to_string(options.max_nodes));
                node_limit_warned = true;
            }
            continue;
        }
        for (const std::string& warning : temp.warnings) {
            model.warnings.push_back(warning);
        }

        const int temp_root_parent = temp.nodes[static_cast<std::size_t>(temp_root)].parent;
        if (temp_root_parent != -1) {
            model.warnings.push_back("embedded document root is not top-level: " + base);
        }
        const std::string temp_root_path = temp.nodes[static_cast<std::size_t>(temp_root)].path;
        const std::string temp_root_prefix = temp_root_path + "/";

        // Map temp indices -> final model indices.
        std::vector<int> mapping(temp.nodes.size(), -1);
        const int new_base = static_cast<int>(model.nodes.size());
        int next_index = new_base;
        for (std::size_t j = 0; j < temp.nodes.size(); ++j) {
            if (static_cast<int>(j) == temp_root) {
                mapping[j] = static_cast<int>(i);
            } else {
                mapping[j] = next_index++;
            }
        }

        // Build the merged root in place of the outer UserWidget node.
        WidgetNode merged = temp.nodes[static_cast<std::size_t>(temp_root)];
        const int root_depth_delta = merged.depth - temp.nodes[static_cast<std::size_t>(temp_root)].depth;
        merged.path = outer.path;
        merged.name = outer.name;
        merged.class_name = outer.class_name;
        merged.expanded_from = base;
        merged.depth = outer.depth;
        merged.parent = outer.parent;
        merged.slot = outer.slot;
        merged.visibility = combine_visibility(outer.visibility, merged.visibility);
        merged.render_opacity = std::clamp(outer.render_opacity * merged.render_opacity, 0.0f, 1.0f);
        if (!merged.render_transform.present && outer.render_transform.present) {
            merged.render_transform = outer.render_transform;
        }
        merged.focusable = merged.focusable || outer.focusable;
        if (!outer.on_click.empty()) {
            merged.on_click = outer.on_click;
        }
        if (outer.visible_when.present) {
            merged.visible_when = outer.visible_when;
        }
        if (!outer.nav.up.empty()) merged.nav.up = outer.nav.up;
        if (!outer.nav.down.empty()) merged.nav.down = outer.nav.down;
        if (!outer.nav.left.empty()) merged.nav.left = outer.nav.left;
        if (!outer.nav.right.empty()) merged.nav.right = outer.nav.right;
        for (int& c : merged.children) {
            if (c >= 0 && c < static_cast<int>(mapping.size())) {
                c = mapping[static_cast<std::size_t>(c)];
            }
        }
        for (int c : outer.children) {
            merged.children.push_back(c);
        }
        (void)root_depth_delta;

        // Layout metadata for the new nodes.
        struct PendingNode {
            WidgetNode node;
            std::string path;
        };
        std::vector<PendingNode> pending;
        pending.reserve(added);
        for (std::size_t j = 0; j < temp.nodes.size(); ++j) {
            if (static_cast<int>(j) == temp_root) {
                continue;
            }
            WidgetNode n = temp.nodes[j];
            const std::string& orig = n.path;
            std::string rel;
            if (orig.compare(0, temp_root_prefix.size(), temp_root_prefix) == 0) {
                rel = orig.substr(temp_root_prefix.size());
            } else {
                const std::size_t slash = orig.find_last_of('/');
                rel = slash == std::string::npos ? orig : orig.substr(slash + 1);
            }
            const std::string new_path = outer.path + "/" + rel;
            n.depth = outer.depth + (n.depth - temp.nodes[static_cast<std::size_t>(temp_root)].depth);
            if (n.depth <= outer.depth) {
                n.depth = outer.depth + 1;
            }
            n.parent = (n.parent >= 0 && n.parent < static_cast<int>(mapping.size()))
                           ? mapping[static_cast<std::size_t>(n.parent)]
                           : static_cast<int>(i);
            for (int& c : n.children) {
                if (c >= 0 && c < static_cast<int>(mapping.size())) {
                    c = mapping[static_cast<std::size_t>(c)];
                }
            }
            PendingNode pn;
            pn.node = std::move(n);
            pn.path = new_path;
            pending.push_back(std::move(pn));
        }

        // Assign the merged root first; its child indices already point at the
        // positions the pending nodes will occupy.
        model.nodes[i] = merged;

        const int first_pending_index = static_cast<int>(model.nodes.size());
        // (The pending nodes are appended sequentially right after existing nodes.)
        (void)first_pending_index;
        for (PendingNode& pn : pending) {
            const int new_index = static_cast<int>(model.nodes.size());
            pn.node.path = unique_model_path(model, pn.path);
            model.path_index[pn.node.path] = new_index;
            model.nodes.push_back(std::move(pn.node));
        }

        // Collect candidate node indices belonging to this expanded widget.
        std::vector<int> candidates;
        candidates.push_back(static_cast<int>(i));
        for (int idx = new_base; idx < static_cast<int>(model.nodes.size()); ++idx) {
            candidates.push_back(idx);
        }

        // Apply PreConstruct size overrides: the recovered PreConstruct code
        // calls SizeBox_0->SetWidthOverride(In Width Override) and
        // SetHeightOverride(In Height Override) with the instance promoted
        // override when supplied, otherwise with the template class default.
        WidgetNode& root_now = model.nodes[i];
        if (root_now.kind == WidgetKind::SizeBox) {
            const PreconstructSizeDefaults class_sizes =
                preconstruct_size_defaults(*child_doc, base);
            if (outer.has_width_override) {
                root_now.has_width_override = true;
                root_now.width_override = outer.width_override;
            } else if (class_sizes.has_width) {
                root_now.has_width_override = true;
                root_now.width_override = class_sizes.width;
            }
            if (outer.has_height_override) {
                root_now.has_height_override = true;
                root_now.height_override = outer.height_override;
            } else if (class_sizes.has_height) {
                root_now.has_height_override = true;
                root_now.height_override = class_sizes.height;
            }
        }
        const ClassDefaultButtonBrushes class_style =
            class_default_button_brushes(*child_doc, base);
        const bool outer_has_style = brush_defined(outer.brush) ||
                                     brush_defined(outer.brush_hovered) ||
                                     brush_defined(outer.brush_pressed) ||
                                     brush_defined(outer.brush_disabled);
        const bool class_has_style = brush_defined(class_style.normal) ||
                                     brush_defined(class_style.hovered) ||
                                     brush_defined(class_style.pressed) ||
                                     brush_defined(class_style.disabled);
        int first_button = -1;
        int text_target = -1;
        int first_text = -1;
        for (int idx : candidates) {
            WidgetNode& n = model.nodes[static_cast<std::size_t>(idx)];
            if (first_button < 0 && n.kind == WidgetKind::Button) {
                first_button = idx;
            }
            if (n.kind == WidgetKind::TextBlock) {
                if (first_text < 0) {
                    first_text = idx;
                }
                if (text_target < 0 && !has_own_text(n.text)) {
                    text_target = idx;
                }
            }
        }
        // Effective text parameter bound by the template's PreConstruct (or
        // Construct for WB_MessageBlackBelt): an instance promoted override
        // wins; when omitted, PreConstruct still runs SetText with the
        // template class-default parameter in widget_blueprint.defaults.
        TextSpec effective_text;
        bool has_effective_text = false;
        const PromotedTextTarget* mapped_target = nullptr;
        if (outer.text.present) {
            effective_text = outer.text;
            has_effective_text = true;
            mapped_target =
                find_promoted_text_target(base, outer.promoted_text_property);
        } else if (preconstruct_text_default(*child_doc, base, &effective_text,
                                             &mapped_target)) {
            has_effective_text = true;
        }
        // Recovered explicit parameter-to-node bindings take precedence over
        // the name-stem heuristic (e.g. WB_Common_OperateGuideItem In Text ->
        // TextBlock_54, not the BCS_ButtonGuideGlyph placeholder GlyphText).
        if (mapped_target != nullptr) {
            for (int idx : candidates) {
                const WidgetNode& n = model.nodes[static_cast<std::size_t>(idx)];
                if (n.kind == WidgetKind::TextBlock &&
                    n.name == mapped_target->target_node) {
                    text_target = idx;
                    break;
                }
            }
        }
        // Otherwise prefer the inner TextBlock whose name matches the promoted
        // parameter (HeadingText -> HeadingTextBlock, HeadingSerifText ->
        // HeadingSerifTextBlock, TitleText -> TitleTextBlock, ...).
        if (text_target < 0 && has_effective_text &&
            !outer.promoted_text_property.empty()) {
            std::string stem = lower_ascii(outer.promoted_text_property);
            if (!stem.empty() && stem.back() == '_') {
                stem.pop_back();
            }
            if (ends_with(stem, "text")) {
                stem = stem.substr(0, stem.size() - 4);
            }
            while (!stem.empty() && (stem.back() == '_' || stem.back() == ' ')) {
                stem.pop_back();
            }
            if (!stem.empty()) {
                for (int idx : candidates) {
                    const WidgetNode& n = model.nodes[static_cast<std::size_t>(idx)];
                    if (n.kind != WidgetKind::TextBlock) {
                        continue;
                    }
                    if (lower_ascii(n.name).find(stem) != std::string::npos) {
                        text_target = idx;
                        break;
                    }
                }
            }
        }
        if (first_button >= 0) {
            WidgetNode& btn = model.nodes[static_cast<std::size_t>(first_button)];
            if (outer_has_style || class_has_style) {
                // Instance Button Style wins per state; states the instance
                // does not override fall back to the class-default Button
                // Style recorded on the embedded widget document.
                if (brush_defined(outer.brush)) {
                    btn.brush = outer.brush;
                } else if (brush_defined(class_style.normal)) {
                    btn.brush = class_style.normal;
                }
                if (brush_defined(outer.brush_hovered)) {
                    btn.brush_hovered = outer.brush_hovered;
                } else if (brush_defined(class_style.hovered)) {
                    btn.brush_hovered = class_style.hovered;
                }
                if (brush_defined(outer.brush_pressed)) {
                    btn.brush_pressed = outer.brush_pressed;
                } else if (brush_defined(class_style.pressed)) {
                    btn.brush_pressed = class_style.pressed;
                }
                if (brush_defined(outer.brush_disabled)) {
                    btn.brush_disabled = outer.brush_disabled;
                } else if (brush_defined(class_style.disabled)) {
                    btn.brush_disabled = class_style.disabled;
                }
            }
            if (outer.has_text_default_color) {
                btn.has_text_default_color = true;
                btn.text_default_color = outer.text_default_color;
            }
            if (outer.has_text_nav_color) {
                btn.has_text_nav_color = true;
                btn.text_nav_color = outer.text_nav_color;
            }
            // Button Style DisabledForeground: instance override wins over
            // the embedded template's class default (never the design-time
            // magenta UseColor_Foreground placeholder, which parsing ignores).
            if (outer.has_text_disabled_color) {
                btn.has_text_disabled_color = true;
                btn.text_disabled_color = outer.text_disabled_color;
            } else if (class_style.has_disabled_foreground) {
                btn.has_text_disabled_color = true;
                btn.text_disabled_color = class_style.disabled_foreground;
            }
        }
        if (text_target < 0) {
            text_target = first_text;
        }
        if (text_target >= 0 && has_effective_text) {
            WidgetNode& target = model.nodes[static_cast<std::size_t>(text_target)];
            const bool had_color = target.text.has_color;
            copy_ftext_raw(target.text, effective_text);
            if (!had_color && outer.has_text_default_color) {
                target.text.color = outer.text_default_color;
                target.text.has_color = true;
            }
            // A supplied text parameter makes the inner text block (and any
            // design-time-collapsed wrapper such as WB_Common_Frame's
            // HeadingRoot) visible in the live widget.
            if (has_own_text(effective_text)) {
                if (target.visibility == Visibility::Collapsed) {
                    target.visibility = Visibility::Visible;
                }
                for (int p = target.parent; p >= 0 && p != static_cast<int>(i) &&
                                      p < static_cast<int>(model.nodes.size());
                     p = model.nodes[static_cast<std::size_t>(p)].parent) {
                    WidgetNode& anc = model.nodes[static_cast<std::size_t>(p)];
                    if (anc.visibility == Visibility::Collapsed) {
                        anc.visibility = Visibility::Visible;
                    }
                    if (anc.parent == p) {
                        break;
                    }
                }
            }
        }
    }
}

}  // namespace

bool instantiate_extracted_widget(WidgetCatalog& catalog, const std::string& asset_name,
                                  const InstantiateOptions& options, ScreenModel* out,
                                  std::string* error)
{
    if (!out) {
        if (error) *error = "null output model";
        return false;
    }
    const CatalogPackage* pkg = catalog.find_package(asset_name);
    if (!pkg) {
        if (error) *error = "unknown widget asset: " + asset_name;
        return false;
    }
    std::string doc_error;
    const JsonValue* doc = catalog.document(pkg->asset_name, &doc_error);
    if (!doc) {
        if (error) *error = doc_error;
        return false;
    }
    ScreenModel model;
    int root_index = 0;
    std::string parse_error;
    // WB_OverkillBonus is a native-rooted UserWidget (BCS_OverkillBonusWidget)
    // whose cooked WidgetTree is empty; its four-child tree is built by
    // BCS_OverkillBonusWidget::RebuildWidget from native/CDO properties.
    if (pkg->asset_name == kOverkillBonusAsset) {
        if (!build_overkill_bonus_model(*doc, pkg->asset_name, &model, nullptr, &parse_error)) {
            if (error) *error = parse_error;
            return false;
        }
    } else if (!parse_widget_document_flat(*doc, pkg->asset_name, &model, &root_index,
                                           &parse_error)) {
        if (error) *error = parse_error;
        return false;
    }
    if (root_index != 0) {
        if (error) *error = pkg->asset_name + ": root widget is not first in pre-order list";
        return false;
    }
    model.design_width = 1920.0f;
    model.design_height = 1080.0f;
    model.source = "extracted";
    model.source_asset = pkg->asset_name;
    model.name = pkg->asset_name;
    if (const CatalogInventoryInfo* inv = catalog.inventory_info(pkg->asset_name)) {
        model.source_role = inv->role;
        model.source_tier = inv->tier;
        model.screen_group = inv->group;
    }
    for (const CatalogScreen& screen : catalog.screens()) {
        if (std::find(screen.primary_assets.begin(), screen.primary_assets.end(),
                      pkg->asset_name) != screen.primary_assets.end()) {
            model.screen_group = screen.id;
            break;
        }
    }

    apply_document_preconstruct_defaults(*doc, pkg->asset_name, model, root_index);

    if (options.expand_embedded) {
        expand_embedded_widgets(catalog, model, options);
    }

    for (WidgetNode& node : model.nodes) {
        if (options.expand_embedded && node.kind == WidgetKind::Unknown &&
            !ends_with(node.class_name, "_C")) {
            model.warnings.push_back("unsupported widget class '" + node.class_name +
                                     "' at '" + node.path + "'");
        }
        if (options.expand_embedded && node.kind == WidgetKind::Unknown &&
            ends_with(node.class_name, "_C") && node.expanded_from.empty()) {
            model.warnings.push_back("unexpanded embedded widget class '" + node.class_name +
                                     "' at '" + node.path + "'");
        }
        node.resolved_text = resolve_ftext_text(node.text, &catalog.localization(),
                                                options.language);
    }

    *out = std::move(model);
    return true;
}

}  // namespace dg::ui
