#include "ui/runtime/ui_screen_tree.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <map>
#include <string>
#include <vector>

namespace dg::ui {

namespace {

std::string json_escape(const std::string& text)
{
    std::string out;
    out.reserve(text.size() + 8);
    for (unsigned char c : text) {
        switch (c) {
        case '"': out += "\\\""; break;
        case '\\': out += "\\\\"; break;
        case '\b': out += "\\b"; break;
        case '\f': out += "\\f"; break;
        case '\n': out += "\\n"; break;
        case '\r': out += "\\r"; break;
        case '\t': out += "\\t"; break;
        default:
            if (c < 0x20) {
                char buf[8];
                std::snprintf(buf, sizeof(buf), "\\u%04x", static_cast<unsigned>(c));
                out += buf;
            } else {
                out.push_back(static_cast<char>(c));
            }
            break;
        }
    }
    return out;
}

std::string quoted(const std::string& text)
{
    return "\"" + json_escape(text) + "\"";
}

std::string inline_string_array(const std::vector<std::string>& items)
{
    std::string out = "[";
    for (std::size_t i = 0; i < items.size(); ++i) {
        if (i != 0) {
            out += ", ";
        }
        out += quoted(items[i]);
    }
    out += "]";
    return out;
}

std::string inline_int_array(const std::vector<int>& items)
{
    std::string out = "[";
    for (std::size_t i = 0; i < items.size(); ++i) {
        if (i != 0) {
            out += ", ";
        }
        out += std::to_string(items[i]);
    }
    out += "]";
    return out;
}

std::string inline_rect(const UIRect& r)
{
    return "[" + format_tree_number(r.x) + ", " + format_tree_number(r.y) + ", " +
           format_tree_number(r.w) + ", " + format_tree_number(r.h) + "]";
}

std::string inline_vec2(const Vec2f& v)
{
    return "[" + format_tree_number(v.x) + ", " + format_tree_number(v.y) + "]";
}

std::string hex_rgba(const Color& c)
{
    char buf[16];
    std::snprintf(buf, sizeof(buf), "#%08X", pack_rgba8(c));
    return buf;
}

std::string hex_u64(uint64_t v)
{
    char buf[32];
    std::snprintf(buf, sizeof(buf), "0x%016llX", static_cast<unsigned long long>(v));
    return buf;
}

const char* visibility_name(Visibility v)
{
    switch (v) {
    case Visibility::Visible: return "Visible";
    case Visibility::Collapsed: return "Collapsed";
    case Visibility::Hidden: return "Hidden";
    case Visibility::HitTestInvisible: return "HitTestInvisible";
    case Visibility::SelfHitTestInvisible: return "SelfHitTestInvisible";
    }
    return "Unknown";
}

const char* slot_kind_name(SlotData::Kind k)
{
    switch (k) {
    case SlotData::Kind::None: return "None";
    case SlotData::Kind::Canvas: return "CanvasPanelSlot";
    case SlotData::Kind::Overlay: return "OverlaySlot";
    case SlotData::Kind::HorizontalBox: return "HorizontalBoxSlot";
    case SlotData::Kind::VerticalBox: return "VerticalBoxSlot";
    case SlotData::Kind::SizeBox: return "SizeBoxSlot";
    case SlotData::Kind::WidgetSwitcher: return "WidgetSwitcherSlot";
    case SlotData::Kind::Button: return "ButtonSlot";
    case SlotData::Kind::Grid: return "GridSlot";
    case SlotData::Kind::ScaleBox: return "ScaleBoxSlot";
    case SlotData::Kind::Border: return "BorderSlot";
    case SlotData::Kind::ScrollBox: return "ScrollBoxSlot";
    case SlotData::Kind::UniformGrid: return "UniformGridSlot";
    }
    return "Unknown";
}

const char* justify_name(TextJustify j)
{
    switch (j) {
    case TextJustify::Left: return "Left";
    case TextJustify::Center: return "Center";
    case TextJustify::Right: return "Right";
    }
    return "Left";
}

const char* scale_mode_name(ScaleMode m)
{
    return m == ScaleMode::Stretch ? "stretch" : "fit";
}

bool brush_defined_asset(const Brush& b)
{
    return (b.has_resource || b.has_tint) && !b.is_no_draw();
}

bool any_brush_defined(const WidgetNode& n)
{
    return brush_defined_asset(n.brush) || brush_defined_asset(n.brush_hovered) ||
           brush_defined_asset(n.brush_pressed) || brush_defined_asset(n.brush_disabled);
}

class JsonOut {
public:
    void begin_object()
    {
        prefix();
        out_.push_back('{');
        frames_.push_back(Frame{});
    }
    void end_object()
    {
        const bool nonempty = !frames_.back().first;
        frames_.pop_back();
        if (nonempty) {
            out_.push_back('\n');
            indent(frames_.size());
        }
        out_.push_back('}');
    }
    void begin_array()
    {
        prefix();
        out_.push_back('[');
        frames_.push_back(Frame{});
    }
    void end_array()
    {
        const bool nonempty = !frames_.back().first;
        frames_.pop_back();
        if (nonempty) {
            out_.push_back('\n');
            indent(frames_.size());
        }
        out_.push_back(']');
    }
    void key(const std::string& k)
    {
        Frame& f = frames_.back();
        if (!f.first) {
            out_.push_back(',');
        }
        f.first = false;
        out_.push_back('\n');
        indent(frames_.size());
        out_ += quoted(k);
        out_ += ": ";
        pending_ = true;
    }
    void string_value(const std::string& v)
    {
        prefix();
        out_ += quoted(v);
    }
    void bool_value(bool v)
    {
        prefix();
        out_ += v ? "true" : "false";
    }
    void null_value()
    {
        prefix();
        out_ += "null";
    }
    void int_value(long long v)
    {
        prefix();
        out_ += std::to_string(v);
    }
    void double_value(double v)
    {
        prefix();
        out_ += format_tree_number(v);
    }
    void raw_value(const std::string& raw)
    {
        prefix();
        out_ += raw;
    }

    // Object field conveniences (valid only inside an object frame).
    void field(const std::string& k, const std::string& v) { key(k); string_value(v); }
    void field(const std::string& k, const char* v) { key(k); string_value(v ? v : ""); }
    void field(const std::string& k, bool v) { key(k); bool_value(v); }
    void field_int(const std::string& k, long long v) { key(k); int_value(v); }
    void field_double(const std::string& k, double v) { key(k); double_value(v); }
    void field_raw(const std::string& k, const std::string& raw) { key(k); raw_value(raw); }
    void field_null(const std::string& k) { key(k); null_value(); }

    std::string str() const { return out_ + "\n"; }

private:
    struct Frame {
        bool first = true;
    };
    void indent(std::size_t depth)
    {
        out_.append(depth * 2, ' ');
    }
    void prefix()
    {
        if (pending_) {
            pending_ = false;
            return;
        }
        if (!frames_.empty()) {
            Frame& f = frames_.back();
            if (!f.first) {
                out_.push_back(',');
            }
            f.first = false;
            out_.push_back('\n');
            indent(frames_.size());
        }
    }

    std::vector<Frame> frames_;
    std::string out_;
    bool pending_ = false;
};

std::string state_value_json(const StateValue& v)
{
    switch (v.type) {
    case StateValue::Type::Null: return "null";
    case StateValue::Type::Bool: return v.bool_value ? "true" : "false";
    case StateValue::Type::Number: return format_tree_number(v.number_value);
    case StateValue::Type::String: return quoted(v.string_value);
    }
    return "null";
}

const char* binding_op_name(VisibilityBinding::Op op)
{
    switch (op) {
    case VisibilityBinding::Op::IsTrue: return "IsTrue";
    case VisibilityBinding::Op::IsFalse: return "IsFalse";
    case VisibilityBinding::Op::Equals: return "Equals";
    }
    return "IsTrue";
}

void write_brush(JsonOut& j, const Brush& b, UiAssetLibrary& assets, bool verify_decode)
{
    j.begin_object();
    j.field("defined", brush_defined_asset(b));
    j.field("has_resource", b.has_resource);
    j.field("has_tint", b.has_tint);
    j.field("has_image_size", b.has_image_size);
    j.field_raw("image_size", inline_vec2(b.image_size));
    j.field("draw_as", b.draw_as);
    j.field("tint", hex_rgba(b.has_tint ? b.tint : Color{1.0f, 1.0f, 1.0f, 1.0f}));
    j.field("resource_class", b.resource_class);
    j.field("resource_name", b.resource_name);
    j.field("resource_path", b.resource_path);
    j.field("resource_ue_path", b.resource_ue_path);

    const AssetResolution res = assets.resolve(b);
    std::string status = "none";
    if (!brush_defined_asset(b)) {
        status = b.is_no_draw() ? "no_draw" : "none";
    } else if (!b.has_resource) {
        status = "tint_only";
    } else if (res.kind == AssetResolutionKind::Texture && res.asset) {
        status = "texture";
    } else if (res.kind == AssetResolutionKind::Unsupported) {
        status = "unsupported";
    } else if (res.resolution == "unresolved_texture2d") {
        status = "unresolved_texture";
    } else {
        status = "unresolved";
    }
    j.field("status", status);
    j.field("resolution", res.resolution);
    j.field("reason", res.reason);
    j.field("error", res.error);
    j.field("requested_class", res.requested_class);
    j.field("requested_name", res.requested_name);
    j.field("requested_path", res.requested_path);
    j.field("runtime_path", res.runtime_path);
    if (res.kind == AssetResolutionKind::Texture && res.asset) {
        const TextureAssetInfo& a = *res.asset;
        j.field("ue_path", a.ue_path);
        j.field("asset_name", a.name);
        j.field("asset_role", a.role);
        j.field("sha256", a.sha256);
        j.field_int("width", a.width);
        j.field_int("height", a.height);
        j.field_int("converted_bytes", static_cast<long long>(a.converted_bytes));
        j.field("source_file", a.source_converted_filename);
        if (verify_decode) {
            std::string derr;
            const DecodedTexture* dec = assets.load_texture(a, &derr);
            j.field("decoded", dec != nullptr);
            j.field("hash_verified", dec != nullptr && dec->hash_verified);
            j.field("decode_error", derr);
        } else {
            j.field("decoded", false);
            j.field("hash_verified", false);
            j.field("decode_error", "");
        }
    }
    j.end_object();
}

}  // namespace

std::string format_tree_number(double value)
{
    if (!std::isfinite(value)) {
        return "0";
    }
    if (std::fabs(value) < 0.0005) {
        value = 0.0;
    }
    char buf[64];
    std::snprintf(buf, sizeof(buf), "%.3f", value);
    std::string s(buf);
    const std::size_t dot = s.find('.');
    if (dot != std::string::npos) {
        while (!s.empty() && s.back() == '0') {
            s.pop_back();
        }
        if (!s.empty() && s.back() == '.') {
            s.pop_back();
        }
    }
    if (s == "-0") {
        s = "0";
    }
    return s;
}

std::string dump_screen_tree_json(ScreenRuntime& runtime,
                                  const ScreenRenderer& renderer,
                                  UiAssetLibrary& assets,
                                  const UiFontLibrary& fonts,
                                  const ScreenTreeOptions& options)
{
    const ScreenModel& model = runtime.model();
    const LayoutResult& layout = runtime.layout();
    const ViewTransform& view = runtime.view();
    const RenderStats& stats = renderer.stats();
    const std::vector<RenderIssue>& issues = renderer.issues();

    // ---- Pass 1: collect asset/font usage from drawn nodes ------------------
    std::map<std::string, std::vector<std::string>> texture_nodes;
    std::map<std::string, std::vector<std::string>> stack_nodes;
    const auto note_texture = [&](const Brush& b, const std::string& path) {
        if (!brush_defined_asset(b) || !b.has_resource) {
            return;
        }
        const AssetResolution res = assets.resolve(b);
        if (res.kind == AssetResolutionKind::Texture && res.asset) {
            std::vector<std::string>& nodes = texture_nodes[res.runtime_path];
            if (std::find(nodes.begin(), nodes.end(), path) == nodes.end()) {
                nodes.push_back(path);
            }
        }
    };

    for (int i = 0; i < static_cast<int>(model.nodes.size()); ++i) {
        const WidgetNode& node = model.nodes[static_cast<std::size_t>(i)];
        if (!runtime.is_drawn(i) || !runtime.is_arranged(i)) {
            continue;
        }
        switch (node.kind) {
        case WidgetKind::Image:
        case WidgetKind::Border:
            note_texture(node.brush, node.path);
            break;
        case WidgetKind::Button: {
            const Brush* chosen = &node.brush;
            const bool active = runtime.focused() == i || runtime.hovered() == i;
            if (runtime.pressed() == i && brush_defined_asset(node.brush_pressed)) {
                chosen = &node.brush_pressed;
            } else if (active && brush_defined_asset(node.brush_hovered)) {
                chosen = &node.brush_hovered;
            }
            note_texture(*chosen, node.path);
            break;
        }
        case WidgetKind::ProgressBar:
            note_texture(node.brush, node.path);
            if (node.percent > 0.0f) {
                note_texture(node.brush_hovered, node.path);
            }
            break;
        case WidgetKind::TextBlock: {
            if (node.resolved_text.empty()) {
                break;
            }
            const FontStack* stack = nullptr;
            TextRenderer* text_renderer = nullptr;
            const FontResolution* resolution = nullptr;
            if (runtime.resolve_node_font(node, &stack, &text_renderer, &resolution) &&
                resolution) {
                std::vector<std::string>& nodes = stack_nodes[resolution->stack_id];
                if (std::find(nodes.begin(), nodes.end(), node.path) == nodes.end()) {
                    nodes.push_back(node.path);
                }
            }
            break;
        }
        default:
            break;
        }
    }

    JsonOut j;
    j.begin_object();
    j.field("schema", "dgps4.host_ui_harness.screen_tree/1");
    j.key("harness"); j.begin_object();
    j.field("name", "dg_ui_host_harness");
    j.field("task", "p69");
    j.field("asset_mode", "real_extracted_layouts_textures_fonts");
    j.end_object();

    // ---- screen / frame identity -------------------------------------------
    j.key("screen"); j.begin_object();
    j.field("id", options.screen_id);
    j.field("title", options.screen_title);
    j.field("frame_id", options.frame_id);
    j.field("frame_role", options.frame_role);
    j.field("preset", options.preset_id);
    j.field("layout_asset", options.layout_asset);
    j.field_raw("composed_assets", inline_string_array(options.composed_assets));
    j.field("language", options.language);
    j.field_raw("notes", inline_string_array(options.notes));
    j.key("residual_gaps"); j.begin_array();
    for (const ScreenTreeNote& gap : options.gaps) {
        j.begin_object();
        j.field("code", gap.code);
        j.field("detail", gap.detail);
        j.end_object();
    }
    j.end_array();
    j.end_object();

    // ---- runtime state ------------------------------------------------------
    j.key("state"); j.begin_object();
    j.field_raw("applied_overrides", inline_string_array(options.applied_overrides));
    j.key("initial"); j.begin_object();
    {
        std::vector<std::string> keys;
        keys.reserve(model.initial_state.size());
        for (const auto& kv : model.initial_state) {
            keys.push_back(kv.first);
        }
        std::sort(keys.begin(), keys.end());
        for (const std::string& k : keys) {
            j.field_raw(k, state_value_json(model.initial_state.at(k)));
        }
    }
    j.end_object();
    j.key("final"); j.begin_object();
    {
        std::vector<std::string> keys;
        keys.reserve(model.initial_state.size());
        for (const auto& kv : model.initial_state) {
            keys.push_back(kv.first);
        }
        std::sort(keys.begin(), keys.end());
        for (const std::string& k : keys) {
            j.field_raw(k, state_value_json(runtime.state(k)));
        }
    }
    j.end_object();
    j.end_object();

    // ---- viewport / view transform -----------------------------------------
    j.key("viewport"); j.begin_object();
    j.field_int("width", options.viewport_w);
    j.field_int("height", options.viewport_h);
    j.field("scale_mode", scale_mode_name(view.mode));
    j.field_double("design_width", model.design_width);
    j.field_double("design_height", model.design_height);
    j.field_double("scale", view.scale);
    j.field_double("scale_x", view.scale_x);
    j.field_double("scale_y", view.scale_y);
    j.field_double("offset_x", view.offset_x);
    j.field_double("offset_y", view.offset_y);
    j.end_object();

    // ---- model provenance ---------------------------------------------------
    j.key("model"); j.begin_object();
    j.field("name", model.name);
    j.field("source", model.source);
    j.field("source_asset", model.source_asset);
    j.field("screen_group", model.screen_group);
    j.field("source_role", model.source_role);
    j.field("source_tier", model.source_tier);
    j.field_int("nodes", static_cast<long long>(model.nodes.size()));
    int unknown_kind = 0;
    for (const WidgetNode& n : model.nodes) {
        if (n.kind == WidgetKind::Unknown) {
            ++unknown_kind;
        }
    }
    j.field_int("unknown_kind_nodes", unknown_kind);
    j.field_raw("warnings", inline_string_array(model.warnings));
    j.end_object();

    // ---- manifests / provenance counts -------------------------------------
    j.key("manifests"); j.begin_object();
    j.key("layouts"); j.begin_object();
    j.field("catalog", "analysis/ui/layouts + analysis/ui/widget_inventory.json");
    j.field("layout_bundle", "analysis/ui/runtime/ui_layouts_bundle.json");
    j.field_int("packages", options.layout_packages);
    j.field_int("screen_groups", options.layout_screens);
    j.end_object();
    j.key("textures"); j.begin_object();
    j.field("manifest", "analysis/ui/runtime/ui_layouts_bundle.json#assets.textures");
    j.field_int("entries", static_cast<long long>(assets.manifest_texture_count()));
    j.field_int("referenced_by_drawn_nodes", static_cast<long long>(texture_nodes.size()));
    j.field_raw("library_warnings", inline_string_array(assets.warnings()));
    j.end_object();
    j.key("fonts"); j.begin_object();
    j.field("manifest", "data/ui/font_manifest.json");
    j.field_int("faces", static_cast<long long>(fonts.face_count()));
    j.field_int("roles", static_cast<long long>(fonts.role_count()));
    j.field_int("wrappers", static_cast<long long>(fonts.wrapper_count()));
    j.field_int("languages", static_cast<long long>(fonts.language_count()));
    j.field_int("stacks_used", static_cast<long long>(stack_nodes.size()));
    j.field_int("faces_verified", static_cast<long long>(fonts.verified_face_count()));
    j.field_raw("library_errors", inline_string_array(fonts.errors()));
    j.field_raw("library_warnings", inline_string_array(fonts.warnings()));
    j.end_object();
    j.end_object();

    // ---- textures used ------------------------------------------------------
    j.key("textures_used"); j.begin_array();
    for (const auto& kv : texture_nodes) {
        const TextureAssetInfo* info = assets.find_runtime_path(kv.first);
        j.begin_object();
        j.field("runtime_path", kv.first);
        if (info) {
            j.field("ue_path", info->ue_path);
            j.field("asset_name", info->name);
            j.field("asset_role", info->role);
            j.field("sha256", info->sha256);
            j.field_int("width", info->width);
            j.field_int("height", info->height);
            j.field_int("converted_bytes", static_cast<long long>(info->converted_bytes));
            j.field("source_file", info->source_converted_filename);
        } else {
            j.field("ue_path", "");
            j.field("asset_name", "");
            j.field("asset_role", "");
            j.field("sha256", "");
            j.field_int("width", 0);
            j.field_int("height", 0);
            j.field_int("converted_bytes", 0);
            j.field("source_file", "");
        }
        std::string derr;
        const DecodedTexture* dec = assets.load_texture_by_runtime_path(kv.first, &derr);
        j.field("decoded", dec != nullptr);
        j.field("hash_verified", dec != nullptr && dec->hash_verified);
        j.field("decode_error", derr);
        j.field_raw("nodes", inline_string_array(kv.second));
        j.end_object();
    }
    j.end_array();

    // ---- fonts used ---------------------------------------------------------
    j.key("fonts_used"); j.begin_array();
    for (const FontStackInstance* inst : fonts.instances()) {
        const auto used = stack_nodes.find(inst->stack_id);
        if (used == stack_nodes.end()) {
            continue;
        }
        const FontResolution& res = inst->resolution;
        j.begin_object();
        j.field("stack_id", inst->stack_id);
        j.field("resolved_kind", res.resolved_kind);
        j.field("resolved_role", res.resolved_role);
        j.field("requested_font_name", res.requested_font_name);
        j.field("requested_typeface", res.requested_typeface);
        j.field("requested_language", res.requested_language);
        j.field("stack_key", res.stack_key);
        j.field("language_mapped_to_default", res.language_mapped_to_default);
        j.field("unknown_font_fallback", res.unknown_font_fallback);
        j.field("typeface_reordered", res.typeface_reordered);
        j.field("error", res.error);
        j.key("slots"); j.begin_array();
        for (const FontStackSlot& slot : res.slots) {
            j.begin_object();
            j.field("face_id", slot.face_id);
            j.field("origin", slot.origin);
            j.field("load", slot.load);
            const LoadedFace* lf = fonts.loaded_face(slot.face_id);
            const FontFaceInfo* fi = fonts.find_face(slot.face_id);
            j.field("loaded", lf != nullptr && lf->loaded);
            j.field("hash_verified", lf != nullptr && lf->hash_verified);
            j.field("source_payload", lf ? lf->source_payload
                                         : (fi ? fi->source_payload : std::string()));
            j.field("format", fi ? fi->format : std::string());
            j.field("family", fi ? fi->family : std::string());
            j.field("style", fi ? fi->style : std::string());
            j.field("sha256_manifest", lf ? lf->sha256_manifest
                                          : (fi ? fi->sha256 : std::string()));
            j.field("sha256_actual", lf ? lf->sha256_actual : std::string());
            j.field_int("bytes_manifest", static_cast<long long>(lf ? lf->bytes_manifest
                                                                     : (fi ? fi->bytes : 0)));
            j.field_int("bytes_actual", static_cast<long long>(lf ? lf->bytes_actual : 0));
            j.field("error", lf ? lf->error : std::string());
            j.end_object();
        }
        j.end_array();
        j.field_raw("nodes", inline_string_array(used->second));
        j.end_object();
    }
    j.end_array();

    // ---- render stats / issues / frame -------------------------------------
    j.key("render"); j.begin_object();
    j.key("stats"); j.begin_object();
    j.field_int("nodes_visited", stats.nodes_visited);
    j.field_int("solid_quads", stats.solid_quads);
    j.field_int("text_blocks", stats.text_blocks);
    j.field_int("text_quads", stats.text_quads);
    j.field_int("placeholder_quads", stats.placeholder_quads);
    j.field_int("focus_outlines", stats.focus_outlines);
    j.field_int("textured_quads", stats.textured_quads);
    j.field_int("tint_only_quads", stats.tint_only_quads);
    j.field_int("unsupported_brush_quads", stats.unsupported_brush_quads);
    j.field_int("missing_texture_quads", stats.missing_texture_quads);
    j.field_int("approximated_quads", stats.approximated_quads);
    j.field_int("background_blur_nodes", stats.background_blur_nodes);
    j.field_int("missing_glyph_count", stats.missing_glyph_count);
    j.field_int("bitmap_fallback_glyphs", stats.bitmap_fallback_glyphs);
    j.field_int("text_overflow_glyphs", stats.text_overflow_glyphs);
    j.field_int("font_errors", stats.font_errors);
    j.end_object();
    int issue_error = 0;
    int issue_unsupported = 0;
    int issue_approximation = 0;
    for (const RenderIssue& issue : issues) {
        if (issue.severity == "error") {
            ++issue_error;
        } else if (issue.severity == "unsupported") {
            ++issue_unsupported;
        } else if (issue.severity == "approximation") {
            ++issue_approximation;
        }
    }
    j.key("issue_counts"); j.begin_object();
    j.field_int("error", issue_error);
    j.field_int("unsupported", issue_unsupported);
    j.field_int("approximation", issue_approximation);
    j.end_object();
    j.key("issues"); j.begin_array();
    for (const RenderIssue& issue : issues) {
        j.begin_object();
        j.field("severity", issue.severity);
        j.field("code", issue.code);
        j.field("path", issue.path);
        j.field("detail", issue.detail);
        j.field("brush_class", issue.brush_class);
        j.field("brush_ue_path", issue.brush_ue_path);
        j.field("runtime_path", issue.runtime_path);
        j.end_object();
    }
    j.end_array();
    j.end_object();

    j.key("frame"); j.begin_object();
    j.field("file", options.frame_file);
    j.field("format", options.frame_format);
    j.field_int("width", options.viewport_w);
    j.field_int("height", options.viewport_h);
    j.field_int("bytes", static_cast<long long>(options.frame_bytes));
    j.field("fnv1a64", hex_u64(options.frame_fnv1a64));
    j.field_int("draw_calls", static_cast<long long>(options.draw_calls));
    j.end_object();

    j.key("focus"); j.begin_object();
    j.field("focus_outline", options.focus_outline);
    const int focus_idx = runtime.focused();
    j.field("node", options.focus_node);
    j.field_int("node_index", focus_idx);
    j.end_object();

    // ---- nodes --------------------------------------------------------------
    j.key("nodes"); j.begin_array();
    for (int i = 0; i < static_cast<int>(model.nodes.size()); ++i) {
        const WidgetNode& node = model.nodes[static_cast<std::size_t>(i)];
        const std::size_t idx = static_cast<std::size_t>(i);
        j.begin_object();
        j.field_int("index", i);
        j.field("path", node.path);
        j.field("name", node.name);
        j.field("class", node.class_name);
        j.field("kind", widget_kind_name(node.kind));
        j.field("expanded_from", node.expanded_from);
        if (node.parent >= 0) {
            j.field_int("parent", node.parent);
        } else {
            j.field_null("parent");
        }
        j.field_int("depth", node.depth);
        j.field_raw("children", inline_int_array(node.children));
        j.field("visibility", visibility_name(node.visibility));
        j.field("arranged", runtime.is_arranged(i));
        j.field("drawn", runtime.is_drawn(i));
        j.field("hit_testable", runtime.is_hit_testable(i));
        j.field("focused", focus_idx == i);
        j.field_raw("rect_design", inline_rect(runtime.node_rect(i)));
        j.field_raw("rect_screen", inline_rect(runtime.node_screen_rect(i)));
        if (idx < layout.desired.size()) {
            j.field_raw("desired_size", inline_vec2(layout.desired[idx]));
        } else {
            j.field_raw("desired_size", "[0, 0]");
        }
        if (idx < layout.opacity.size()) {
            j.field_double("effective_opacity", layout.opacity[idx]);
        } else {
            j.field_double("effective_opacity", 1.0);
        }
        if (node.visible_when.present) {
            j.key("visibility_binding"); j.begin_object();
            j.field("variable", node.visible_when.variable);
            j.field("op", binding_op_name(node.visible_when.op));
            j.field_raw("expected", state_value_json(node.visible_when.expected));
            j.end_object();
        }
        j.key("slot"); j.begin_object();
        j.field("kind", slot_kind_name(node.slot.kind));
        j.field_int("z_order", node.slot.z_order);
        j.field_int("order", node.slot.order);
        j.end_object();

        if (node.text.present || !node.resolved_text.empty()) {
            const FontResolution described = fonts.describe(
                node.text.font_name, node.text.typeface, runtime.font_language());
            j.key("text"); j.begin_object();
            j.field("present", node.text.present);
            j.field("text", node.resolved_text);
            j.field("key", node.text.key);
            j.field("table", node.text.table);
            j.field("source_string", node.text.source_string);
            j.field_double("font_size", node.text.font_size);
            j.field("font_name", node.text.font_name);
            j.field("typeface", node.text.typeface);
            j.field("justify", justify_name(node.text.justify));
            j.field("auto_wrap", node.text.auto_wrap);
            j.field_double("wrap_text_at", node.text.wrap_text_at);
            j.field("color", hex_rgba(node.text.has_color ? node.text.color
                                                          : Color{1.0f, 1.0f, 1.0f, 1.0f}));
            j.field("has_color", node.text.has_color);
            j.field("has_shadow", node.text.has_shadow);
            j.field("is_fit_text", node.text.is_fit_text);
            if (runtime.is_drawn(i) && !node.resolved_text.empty()) {
                const FontStack* stack = nullptr;
                TextRenderer* text_renderer = nullptr;
                const FontResolution* resolution = nullptr;
                const bool resolved = runtime.resolve_node_font(node, &stack, &text_renderer,
                                                                &resolution);
                j.field("rendered_font_resolved", resolved && resolution != nullptr);
                if (resolution) {
                    j.field("resolved_stack_id", resolution->stack_id);
                    j.field("resolved_kind", resolution->resolved_kind);
                    j.field("resolved_role", resolution->resolved_role);
                    j.field("resolved_stack_key", resolution->stack_key);
                    j.field("resolved_language_mapped_to_default",
                            resolution->language_mapped_to_default);
                    j.field("resolved_unknown_font_fallback",
                            resolution->unknown_font_fallback);
                    j.field("resolved_typeface_reordered", resolution->typeface_reordered);
                    j.field("resolved_error", resolution->error);
                } else {
                    j.field("resolved_stack_id", "");
                    j.field("resolved_error", "no font stack resolved");
                }
            } else {
                j.field("rendered_font_resolved", false);
                j.field("resolved_stack_id", described.stack_id);
                j.field("resolved_kind", described.resolved_kind);
                j.field("resolved_role", described.resolved_role);
                j.field("resolved_stack_key", described.stack_key);
                j.field("resolved_language_mapped_to_default",
                        described.language_mapped_to_default);
                j.field("resolved_unknown_font_fallback", described.unknown_font_fallback);
                j.field("resolved_typeface_reordered", described.typeface_reordered);
                j.field("resolved_error", described.error);
            }
            j.end_object();
        }

        if (any_brush_defined(node) || node.brush.has_resource || node.brush_hovered.has_resource ||
            node.brush_pressed.has_resource || node.brush_disabled.has_resource) {
            j.key("brushes"); j.begin_object();
            if (brush_defined_asset(node.brush) || node.brush.has_resource) {
                j.key("default");
                write_brush(j, node.brush, assets, runtime.is_drawn(i));
            }
            if (brush_defined_asset(node.brush_hovered) || node.brush_hovered.has_resource) {
                j.key("hovered");
                write_brush(j, node.brush_hovered, assets, runtime.is_drawn(i));
            }
            if (brush_defined_asset(node.brush_pressed) || node.brush_pressed.has_resource) {
                j.key("pressed");
                write_brush(j, node.brush_pressed, assets, runtime.is_drawn(i));
            }
            if (brush_defined_asset(node.brush_disabled) || node.brush_disabled.has_resource) {
                j.key("disabled");
                write_brush(j, node.brush_disabled, assets, runtime.is_drawn(i));
            }
            if (node.kind == WidgetKind::Button) {
                const bool active = runtime.focused() == i || runtime.hovered() == i;
                const char* state = "default";
                if (runtime.pressed() == i && brush_defined_asset(node.brush_pressed)) {
                    state = "pressed";
                } else if (active && brush_defined_asset(node.brush_hovered)) {
                    state = "hovered";
                }
                j.field("active_brush_state", state);
            } else if (node.kind == WidgetKind::ProgressBar) {
                j.field("active_brush_state", "background");
                j.field_double("percent", node.percent);
            }
            j.end_object();
        }
        j.end_object();
    }
    j.end_array();

    j.end_object();
    return j.str();
}

}  // namespace dg::ui
