#include "ui/runtime/ui_native_overkill_bonus.h"

#include <algorithm>
#include <utility>

#include "ui/runtime/ui_parse.h"

namespace dg::ui {

namespace {

bool read_vec2(const JsonValue* value, Vec2f* out)
{
    if (value == nullptr || !value->is_object() || out == nullptr) {
        return false;
    }
    const JsonValue* x = value->find("x");
    const JsonValue* y = value->find("y");
    if (x == nullptr || y == nullptr || !x->is_number() || !y->is_number()) {
        return false;
    }
    out->x = static_cast<float>(x->number_value);
    out->y = static_cast<float>(y->number_value);
    return true;
}

}  // namespace

OverkillBonusConfig overkill_bonus_native_config()
{
    return OverkillBonusConfig{};
}

bool apply_overkill_bonus_defaults(const JsonValue& defaults, OverkillBonusConfig* config)
{
    if (!defaults.is_object() || config == nullptr) {
        return false;
    }
    Vec2f v;
    if (read_vec2(defaults.find("BandPosition"), &v)) {
        config->band_position = v;
    }
    if (read_vec2(defaults.find("BandSize"), &v)) {
        config->band_size = v;
    }
    if (const JsonValue* brush = defaults.find("BandBrush")) {
        if (brush->is_object() || brush->is_string()) {
            config->band_brush = detail::parse_brush(*brush);
        }
    }
    if (const JsonValue* font = defaults.find("TextFont")) {
        if (font->is_object()) {
            if (const JsonValue* obj = font->find("FontObject")) {
                if (obj->is_object()) {
                    const std::string name = obj->get_string("name");
                    if (!name.empty()) {
                        config->font_name = name;
                    }
                    const std::string path = obj->get_string("path");
                    if (!path.empty()) {
                        config->font_path = path;
                    }
                }
            }
            if (const JsonValue* typeface = font->find("TypefaceFontName")) {
                if (typeface->is_string()) {
                    config->font_typeface = typeface->string_value;
                }
            }
            if (const JsonValue* size = font->find("Size")) {
                if (size->is_number() && size->number_value > 0.0) {
                    config->font_size = static_cast<float>(size->number_value);
                }
            }
        }
    }
    return true;
}

OverkillBonusConfig parse_overkill_bonus_config(const JsonValue& widget_document)
{
    OverkillBonusConfig config = overkill_bonus_native_config();
    if (!widget_document.is_object()) {
        return config;
    }
    const JsonValue* wb = widget_document.find("widget_blueprint");
    if (wb == nullptr || !wb->is_object()) {
        return config;
    }
    const JsonValue* defaults = wb->find("defaults");
    if (defaults != nullptr) {
        apply_overkill_bonus_defaults(*defaults, &config);
    }
    return config;
}

bool build_overkill_bonus_model(const JsonValue& widget_document,
                                const std::string& asset_name, ScreenModel* out_model,
                                OverkillBonusConfig* out_config, std::string* error)
{
    if (out_model == nullptr) {
        if (error != nullptr) {
            *error = "null output model";
        }
        return false;
    }
    if (!widget_document.is_object()) {
        if (error != nullptr) {
            *error = asset_name + ": widget document is not an object";
        }
        return false;
    }
    if (widget_document.get_string("schema") != "dgps4.ui_widget_layout/1") {
        if (error != nullptr) {
            *error = "unsupported widget layout schema: " +
                     widget_document.get_string("schema");
        }
        return false;
    }

    const OverkillBonusConfig config = parse_overkill_bonus_config(widget_document);

    ScreenModel model;
    model.name = asset_name;
    model.source = "extracted";
    model.source_asset = asset_name;
    model.design_width = 1920.0f;
    model.design_height = 1080.0f;

    // Pre-order: root, band, background, text.
    model.nodes.reserve(4);

    WidgetNode root;
    root.path = kOverkillRootPath;
    root.name = "OverkillRoot";
    root.class_name = "CanvasPanel";
    root.kind = WidgetKind::CanvasPanel;
    root.depth = 0;
    root.parent = -1;
    root.children.push_back(1);
    root.visibility = Visibility::HitTestInvisible;  // RebuildWidget tail SetVisibility(3)
    root.render_opacity = 1.0f;
    root.slot.kind = SlotData::Kind::None;
    root.slot.order = 0;
    model.nodes.push_back(std::move(root));

    WidgetNode band;
    band.path = kOverkillBandPath;
    band.name = "OverkillBand";
    band.class_name = "Overlay";
    band.kind = WidgetKind::Overlay;
    band.depth = 1;
    band.parent = 0;
    band.children.push_back(2);
    band.children.push_back(3);
    band.visibility = Visibility::Visible;
    band.render_opacity = 1.0f;
    band.slot.kind = SlotData::Kind::Canvas;
    band.slot.anchor_min = Vec2f{0.0f, 0.0f};
    band.slot.anchor_max = Vec2f{0.0f, 0.0f};
    band.slot.offsets.left = config.band_position.x;
    band.slot.offsets.top = config.band_position.y;
    // Point anchors in this runtime store width/height in offsets.right/bottom.
    band.slot.offsets.right = config.band_size.x;
    band.slot.offsets.bottom = config.band_size.y;
    band.slot.alignment = Vec2f{0.0f, 0.0f};
    band.slot.auto_size = false;
    band.slot.z_order = 0;
    band.slot.order = 0;
    model.nodes.push_back(std::move(band));

    WidgetNode background;
    background.path = kOverkillBackgroundPath;
    background.name = "OverkillBackground";
    background.class_name = "Image";
    background.kind = WidgetKind::Image;
    background.depth = 2;
    background.parent = 1;
    background.visibility = Visibility::Visible;
    background.render_opacity = 1.0f;
    background.slot.kind = SlotData::Kind::Overlay;
    background.slot.h_align = HAlign::Fill;
    background.slot.v_align = VAlign::Fill;
    background.slot.order = 0;
    background.brush = config.band_brush;
    if (!background.brush.has_resource) {
        // RebuildWidget: BandBrush.ResourceObject == null ->
        // Image.SetColorAndOpacity(FLinearColor(0.08, 0.04, 0.02, 0.85)).
        background.brush.has_tint = true;
        background.brush.tint = Color{0.08f, 0.04f, 0.02f, 0.85f};
    }
    model.nodes.push_back(std::move(background));

    WidgetNode text;
    text.path = kOverkillTextPath;
    text.name = "OverkillText";
    text.class_name = "TextBlock";
    text.kind = WidgetKind::TextBlock;
    text.depth = 2;
    text.parent = 1;
    text.visibility = Visibility::Visible;
    text.render_opacity = 1.0f;
    text.slot.kind = SlotData::Kind::Overlay;
    text.slot.h_align = HAlign::Fill;
    text.slot.v_align = VAlign::Center;
    text.slot.order = 1;
    text.text.present = false;  // text is supplied by SetText helper at runtime
    text.text.justify = TextJustify::Center;
    text.text.color = config.text_color;
    text.text.has_color = true;
    if (!config.font_name.empty()) {
        // RebuildWidget only calls SetFont when TextFont.FontObject is non-null.
        text.text.font_name = config.font_name;
        text.text.typeface = config.font_typeface;
        text.text.font_size = config.font_size > 0.0f ? config.font_size : 24.0f;
        text.text.has_font_size = true;
    }
    model.nodes.push_back(std::move(text));

    model.path_index.clear();
    for (std::size_t i = 0; i < model.nodes.size(); ++i) {
        model.path_index[model.nodes[i].path] = static_cast<int>(i);
    }

    if (out_config != nullptr) {
        *out_config = config;
    }
    *out_model = std::move(model);
    return true;
}

OverkillBonusController::OverkillBonusController(ScreenRuntime& runtime,
                                                 OverkillBonusConfig config)
    : runtime_(runtime), config_(std::move(config))
{
    root_index_ = runtime_.find_node(kOverkillRootPath);
    text_index_ = runtime_.find_node(kOverkillTextPath);
    // Native widget is absent from the viewport until ShowOverkillBonus's
    // get/create path constructs and adds it.
    runtime_.begin_update();
    if (root_index_ >= 0) {
        runtime_.set_visibility(kOverkillRootPath, Visibility::Collapsed);
    }
    runtime_.end_update();
    attached_ = false;
}

void OverkillBonusController::attach()
{
    attached_ = true;
    if (root_index_ >= 0) {
        runtime_.clear_visibility(kOverkillRootPath);
    }
}

void OverkillBonusController::detach()
{
    attached_ = false;
    if (root_index_ >= 0) {
        runtime_.set_visibility(kOverkillRootPath, Visibility::Collapsed);
    }
}

void OverkillBonusController::sync_visual()
{
    if (root_index_ < 0) {
        return;
    }
    runtime_.set_opacity_scale(kOverkillRootPath, opacity_);
    RenderTransformData transform;
    transform.present = true;
    transform.translation = translation_;
    transform.scale = Vec2f{1.0f, 1.0f};
    transform.angle = 0.0f;
    transform.pivot = Vec2f{0.5f, 0.5f};
    runtime_.set_render_transform(kOverkillRootPath, transform);
}

bool OverkillBonusController::show_command(const std::string& text)
{
    if (!valid()) {
        return false;
    }
    runtime_.begin_update();
    if (!attached_) {
        attach();
        apply_show_helper();
    } else if (hiding_) {
        apply_show_helper();
    }
    const bool text_ok = set_text(text);
    runtime_.end_update();
    return text_ok;
}

bool OverkillBonusController::hide_command()
{
    if (!valid() || !attached_) {
        return false;
    }
    runtime_.begin_update();
    apply_hide_helper();
    runtime_.end_update();
    return true;
}

void OverkillBonusController::apply_show_helper()
{
    // 0x144e762c0: word[+0x4a0] = 1; dword[+0x488] = 0;
    // SetRenderOpacity(0); SetRenderTranslation((+0x474, 0)).
    showing_ = true;
    hiding_ = false;
    elapsed_ = 0.0f;
    opacity_ = 0.0f;
    translation_ = Vec2f{config_.slide_offset_x, 0.0f};
    runtime_.begin_update();
    sync_visual();
    runtime_.end_update();
}

void OverkillBonusController::apply_hide_helper()
{
    // 0x144e76320: word[+0x4a0] = 0x100; dword[+0x488] = 0;
    // startOpacity = GetRenderOpacity(); startTranslation = RenderTranslation;
    // if !(0 < hideDuration) { RemoveFromParent(); byte[+0x4a1] = 0; }.
    showing_ = false;
    hiding_ = true;
    elapsed_ = 0.0f;
    start_opacity_ = opacity_;
    start_translation_ = translation_;
    if (!(config_.hide_duration > 0.0f)) {
        runtime_.begin_update();
        if (attached_) {
            detach();
        }
        hiding_ = false;
        runtime_.end_update();
    }
}

bool OverkillBonusController::set_text(const std::string& text)
{
    if (!valid() || text_index_ < 0) {
        return false;
    }
    runtime_.begin_update();
    const bool ok = runtime_.set_text(kOverkillTextPath, text);
    runtime_.end_update();
    if (ok) {
        text_ = text;
    }
    return ok;
}

bool OverkillBonusController::tick(float dt)
{
    if (!valid() || !attached_) {
        return false;
    }
    if (!showing_ && !hiding_) {
        return false;
    }
    runtime_.begin_update();
    if (showing_) {
        // Show branch (0x144e76229):
        //   elapsed += dt; a = showDuration > 0 ? saturate(elapsed/dur) : 1;
        //   SetRenderOpacity(a); SetRenderTranslation(slideX * (1-a), 0);
        //   if (a >= 1) byte[+0x4a0] = 0; (remains attached)
        elapsed_ += dt;
        float a = 1.0f;
        if (config_.show_duration > 0.0f) {
            a = clamp01(elapsed_ / config_.show_duration);
        }
        opacity_ = a;
        translation_ = Vec2f{config_.slide_offset_x * (1.0f - a), 0.0f};
        if (a >= 1.0f) {
            showing_ = false;
        }
        sync_visual();
    } else {
        // Hide branch (0x144e76165):
        //   elapsed += dt; a = saturate(elapsed/hideDuration);
        //   opacity = startOpacity * (1-a);
        //   translation = (startX + (slideX-startX)*a, startY*(1-a));
        //   if (a >= 1) { byte[+0x4a1] = 0; RemoveFromParent(); }
        elapsed_ += dt;
        float a = 1.0f;
        if (config_.hide_duration > 0.0f) {
            a = clamp01(elapsed_ / config_.hide_duration);
        }
        opacity_ = start_opacity_ * (1.0f - a);
        translation_.x =
            start_translation_.x + (config_.slide_offset_x - start_translation_.x) * a;
        translation_.y = start_translation_.y * (1.0f - a);
        if (a >= 1.0f) {
            hiding_ = false;
            sync_visual();
            detach();
        } else {
            sync_visual();
        }
    }
    runtime_.end_update();
    return true;
}

}  // namespace dg::ui
