#include "ui/runtime/ui_screen_renderer.h"

#include <algorithm>
#include <cmath>

namespace dg::ui {

namespace {

constexpr float kPointsToPixels = 4.0f / 3.0f;

uint64_t fnv1a64(const std::string& text)
{
    uint64_t h = 0xCBF29CE484222325ull;
    for (unsigned char c : text) {
        h ^= static_cast<uint64_t>(c);
        h *= 0x100000001B3ull;
    }
    return h;
}

Color multiply_color(const Color& a, const Color& b)
{
    return Color{a.r * b.r, a.g * b.g, a.b * b.b, a.a * b.a};
}

bool brush_defined(const Brush& b)
{
    return (b.has_resource || b.has_tint) && !b.is_no_draw();
}

class RenderPass {
public:
    RenderPass(ScreenRuntime& runtime, RenderSink& sink, TextureId white,
               const RenderOptions& options)
        : runtime_(runtime), sink_(sink), white_(white), options_(options)
    {
        vt_ = runtime_.view();
        layout_ = &runtime_.layout();
    }

    void run(RenderStats* stats)
    {
        stats_ = stats;
        if (!runtime_.ready() || white_ == kInvalidTexture) {
            return;
        }
        draw_subtree(0, nullptr, false);
    }

private:
    UIRect screen_rect(int idx) const
    {
        const UIRect& r = layout_->rects[static_cast<std::size_t>(idx)];
        return vt_.to_screen(r);
    }

    UIRect screen_clip(int idx) const
    {
        const UIRect& c = layout_->clips[static_cast<std::size_t>(idx)];
        return vt_.to_screen(c);
    }

    float effective_opacity(int idx) const
    {
        if (static_cast<std::size_t>(idx) >= layout_->opacity.size()) {
            return 1.0f;
        }
        return clamp01(layout_->opacity[static_cast<std::size_t>(idx)]);
    }

    void draw_solid(const UIRect& screen_rect, uint32_t rgba, const UIRect& clip_screen)
    {
        const UIRect r = intersect_rect(screen_rect, clip_screen);
        if (r.w <= 0.0f || r.h <= 0.0f || (rgba & 0xFFu) == 0) {
            return;
        }
        TextQuad quad;
        quad.x = r.x;
        quad.y = r.y;
        quad.w = r.w;
        quad.h = r.h;
        quad.u0 = 0.0f;
        quad.v0 = 0.0f;
        quad.u1 = 1.0f;
        quad.v1 = 1.0f;
        quad.rgba = rgba;
        quad.texture = white_;
        sink_.draw_textured_quad(quad);
        if (stats_) {
            ++stats_->solid_quads;
        }
    }

    Color placeholder_color(const std::string& key) const
    {
        const uint64_t h = fnv1a64(key.empty() ? std::string("image") : key);
        const float lo = options_.placeholder_min;
        const float span = options_.placeholder_max - options_.placeholder_min;
        const auto chan = [&](int shift) {
            const float t = static_cast<float>((h >> shift) & 0xFFu) / 255.0f;
            return lo + span * t;
        };
        return Color{chan(0), chan(8), chan(16), 1.0f};
    }

    bool brush_color(const Brush& b, Color* out) const
    {
        if (!brush_defined(b)) {
            return false;
        }
        if (b.has_resource) {
            const std::string res_key =
                !b.resource_path.empty() ? b.resource_path : b.resource_name;
            Color c = placeholder_color(res_key);
            if (b.has_tint) {
                c = multiply_color(c, b.tint);
            }
            c.a *= clamp01(options_.placeholder_alpha);
            *out = c;
            return true;
        }
        *out = b.tint;
        return true;
    }

    void draw_brush(const UIRect& design_rect, const UIRect& clip_screen, const Brush& brush,
                    float opacity, bool* was_placeholder = nullptr)
    {
        Color c;
        if (!brush_color(brush, &c)) {
            return;
        }
        if (was_placeholder) {
            *was_placeholder = brush.has_resource;
        }
        const uint32_t rgba = rgba_scale_alpha(pack_rgba8(c), opacity);
        draw_solid(vt_.to_screen(design_rect), rgba, clip_screen);
    }

    void draw_text_block(int idx, const WidgetNode& node, const UIRect& clip_screen,
                         const WidgetNode* button_ctx, bool button_active)
    {
        if (node.resolved_text.empty()) {
            return;
        }
        const UIRect& design_rect = layout_->rects[static_cast<std::size_t>(idx)];
        if (design_rect.w <= 0.0f || design_rect.h <= 0.0f) {
            return;
        }
        const UIRect scr = screen_rect(idx);
        if (intersect_rect(scr, clip_screen).empty()) {
            return;
        }
        const float opacity = effective_opacity(idx);
        if (opacity <= 0.0f) {
            return;
        }

        Color color = node.text.has_color ? node.text.color : Color{1.0f, 1.0f, 1.0f, 1.0f};
        if (button_ctx) {
            if (button_active && button_ctx->has_text_nav_color) {
                color = button_ctx->text_nav_color;
            } else if (!node.text.has_color && button_ctx->has_text_default_color) {
                color = button_ctx->text_default_color;
            }
        }

        const float text_scale =
            vt_.mode == ScaleMode::Stretch ? vt_.scale_y : vt_.scale;
        const float pixel_scale = std::max(0.01f, text_scale);
        const float wrap_scale =
            vt_.mode == ScaleMode::Stretch ? vt_.scale_x : vt_.scale;

        const FitLayout* fit = static_cast<std::size_t>(idx) < layout_->fits.size()
                                   ? &layout_->fits[static_cast<std::size_t>(idx)]
                                   : nullptr;
        const bool fit_solved = node.text.is_fit_text && fit && fit->solved;
        const bool fit_ok = fit_solved && fit->ok && fit->scale_px > 0.0f;
        const float base_pixel_size = node.text.font_size * kPointsToPixels;
        const float design_pixel_size = fit_ok ? fit->scale_px : base_pixel_size;

        TextStyle style;
        style.pixel_size = std::max(1.0f, design_pixel_size * pixel_scale);
        style.line_height_scale =
            node.text.line_height_percentage > 0.0f ? node.text.line_height_percentage : 1.0f;
        style.snap_to_pixels = true;
        style.v_align = TextStyle::VAlign::Top;
        if (fit_solved) {
            // FitVerticalAlignment mapping hypothesis: 0 = Top (observed
            // override), constructor default 2 = Center, 3 = Bottom.
            if (node.text.fit_vertical_alignment == 2) {
                style.v_align = TextStyle::VAlign::Middle;
            } else if (node.text.fit_vertical_alignment == 3) {
                style.v_align = TextStyle::VAlign::Bottom;
            }
        }
        switch (node.text.justify) {
        case TextJustify::Center: style.h_align = TextStyle::HAlign::Center; break;
        case TextJustify::Right: style.h_align = TextStyle::HAlign::Right; break;
        case TextJustify::Left:
        default: style.h_align = TextStyle::HAlign::Left; break;
        }

        TextLayoutOptions text_options;
        if (fit_solved) {
            if (fit_ok) {
                if (fit->wrap) {
                    text_options.max_width = fit->wrap_width * wrap_scale;
                }
            } else if (node.text.fit_to_box) {
                // No candidate fit: documented fallback hypothesis - keep the
                // base font size and wrap to the box's available width.
                text_options.max_width = std::max(0.0f, design_rect.w - 1.0f) * wrap_scale;
            }
        } else if (node.text.auto_wrap) {
            if (node.text.wrap_text_at > 0.0f) {
                text_options.max_width = node.text.wrap_text_at * wrap_scale;
            } else {
                text_options.max_width = scr.w;
            }
        }

        uint32_t rgba = pack_rgba8(color);
        rgba = rgba_scale_alpha(rgba, opacity);

        const RectF box{scr.x, scr.y, scr.w, scr.h};
        if (node.text.has_shadow) {
            TextStyle shadow_style = style;
            shadow_style.rgba = rgba_scale_alpha(pack_rgba8(node.text.shadow_color),
                                                 opacity);
            if ((shadow_style.rgba & 0xFFu) != 0) {
                const RectF shadow_box{scr.x + node.text.shadow_offset.x * vt_.scale_x,
                                       scr.y + node.text.shadow_offset.y * vt_.scale_y,
                                       scr.w, scr.h};
                runtime_.text_renderer().draw(sink_, runtime_.fonts(), node.resolved_text,
                                              shadow_style, shadow_box, text_options);
            }
        }
        style.rgba = rgba;
        const TextMetrics metrics = runtime_.text_renderer().draw(
            sink_, runtime_.fonts(), node.resolved_text, style, box, text_options);
        if (stats_) {
            ++stats_->text_blocks;
            stats_->text_quads += metrics.quad_count;
        }
    }

    void draw_focus_outline(const UIRect& scr, const UIRect& clip_screen)
    {
        const float thickness = std::max(1.0f, 2.0f * std::max(vt_.scale_x, vt_.scale_y));
        const float t = std::min(thickness, std::max(1.0f, std::min(scr.w, scr.h) * 0.5f));
        const uint32_t rgba = options_.focus_outline_rgba;
        draw_solid(UIRect{scr.x, scr.y, scr.w, t}, rgba, clip_screen);
        draw_solid(UIRect{scr.x, scr.y + scr.h - t, scr.w, t}, rgba, clip_screen);
        draw_solid(UIRect{scr.x, scr.y, t, scr.h}, rgba, clip_screen);
        draw_solid(UIRect{scr.x + scr.w - t, scr.y, t, scr.h}, rgba, clip_screen);
        if (stats_) {
            ++stats_->focus_outlines;
        }
    }

    void draw_self(int idx, const WidgetNode& node, const UIRect& clip_screen)
    {
        const UIRect& rect = layout_->rects[static_cast<std::size_t>(idx)];
        const float opacity = effective_opacity(idx);
        switch (node.kind) {
        case WidgetKind::Image: {
            bool placeholder = false;
            draw_brush(rect, clip_screen, node.brush, opacity, &placeholder);
            if (placeholder && stats_) {
                ++stats_->placeholder_quads;
            }
            break;
        }
        case WidgetKind::Border: {
            bool placeholder = false;
            draw_brush(rect, clip_screen, node.brush, opacity, &placeholder);
            if (placeholder && stats_) {
                ++stats_->placeholder_quads;
            }
            break;
        }
        case WidgetKind::Button: {
            const Brush* chosen = &node.brush;
            const bool active = runtime_.focused() == idx || runtime_.hovered() == idx;
            if (runtime_.pressed() == idx && brush_defined(node.brush_pressed)) {
                chosen = &node.brush_pressed;
            } else if (active && brush_defined(node.brush_hovered)) {
                chosen = &node.brush_hovered;
            }
            bool placeholder = false;
            draw_brush(rect, clip_screen, *chosen, opacity, &placeholder);
            if (placeholder && stats_) {
                ++stats_->placeholder_quads;
            }
            break;
        }
        case WidgetKind::ProgressBar: {
            const UIRect scr = vt_.to_screen(rect);
            Color bg{0.19f, 0.19f, 0.25f, 1.0f};
            Color bg_tmp;
            if (brush_color(node.brush, &bg_tmp)) {
                bg = bg_tmp;
            }
            draw_solid(scr, rgba_scale_alpha(pack_rgba8(bg), opacity), clip_screen);
            Color fill{0.88f, 0.63f, 0.19f, 1.0f};
            Color fill_tmp;
            if (brush_color(node.brush_hovered, &fill_tmp)) {
                fill = fill_tmp;
            }
            const float pct = std::clamp(node.percent, 0.0f, 1.0f);
            const UIRect fill_design{rect.x, rect.y, rect.w * pct, rect.h};
            draw_solid(vt_.to_screen(fill_design), rgba_scale_alpha(pack_rgba8(fill), opacity),
                       clip_screen);
            break;
        }
        case WidgetKind::Slider: {
            const Color bar_color = node.has_bar_color ? node.bar_color
                                                       : Color{0.45f, 0.47f, 0.55f, 1.0f};
            const Color handle_color = node.has_handle_color
                                           ? node.handle_color
                                           : Color{0.95f, 0.95f, 0.95f, 1.0f};
            const float bar_h = std::max(2.0f, std::min(rect.h, rect.h * 0.2f));
            const float bar_y = rect.y + (rect.h - bar_h) * 0.5f;
            const UIRect bar_design{rect.x, bar_y, rect.w, bar_h};
            draw_solid(vt_.to_screen(bar_design),
                       rgba_scale_alpha(pack_rgba8(bar_color), opacity), clip_screen);
            const float frac = std::clamp(node.slider_value, 0.0f, 1.0f);
            const float handle_w = std::min(rect.w, std::max(8.0f, rect.h * 0.5f));
            const float handle_h = std::max(2.0f, rect.h * 0.8f);
            const float handle_x = rect.x + frac * std::max(0.0f, rect.w - handle_w);
            const float handle_y = rect.y + (rect.h - handle_h) * 0.5f;
            const UIRect handle_design{handle_x, handle_y, handle_w, handle_h};
            draw_solid(vt_.to_screen(handle_design),
                       rgba_scale_alpha(pack_rgba8(handle_color), opacity), clip_screen);
            break;
        }
        case WidgetKind::BackgroundBlur: {
            if (node.blur_strength > 0.0f) {
                const float alpha = std::clamp(node.blur_strength / 40.0f, 0.0f, 0.5f);
                draw_solid(vt_.to_screen(rect), rgba_scale_alpha(0x000000FFu, opacity * alpha),
                           clip_screen);
            }
            break;
        }
        case WidgetKind::TextBlock:
            // Drawn by the caller, which carries the active button context.
            break;
        default:
            break;
        }
    }

    void draw_subtree(int idx, const WidgetNode* button_ctx, bool button_active)
    {
        if (!runtime_.is_drawn(idx)) {
            return;
        }
        if (stats_) {
            ++stats_->nodes_visited;
        }
        const WidgetNode& node = runtime_.model().nodes[static_cast<std::size_t>(idx)];
        const UIRect clip_screen = screen_clip(idx);
        const UIRect scr = screen_rect(idx);

        const WidgetNode* child_button_ctx = button_ctx;
        bool child_button_active = button_active;
        if (node.kind == WidgetKind::Button) {
            const bool active =
                runtime_.focused() == idx || runtime_.hovered() == idx || runtime_.pressed() == idx;
            if (active || node.has_text_default_color || node.has_text_nav_color) {
                child_button_ctx = &node;
                child_button_active = active;
            }
        }

        if (node.kind == WidgetKind::TextBlock) {
            draw_text_block(idx, node, clip_screen, button_ctx, button_active);
        } else {
            draw_self(idx, node, clip_screen);
        }

        if (options_.draw_focus_outline && runtime_.focused() == idx) {
            draw_focus_outline(scr, clip_screen);
        }

        if (node.kind == WidgetKind::CanvasPanel) {
            std::vector<int> ordered;
            ordered.reserve(node.children.size());
            for (int c : node.children) {
                if (runtime_.is_drawn(c)) {
                    ordered.push_back(c);
                }
            }
            std::stable_sort(ordered.begin(), ordered.end(), [this](int a, int b) {
                return runtime_.model().nodes[static_cast<std::size_t>(a)].slot.z_order <
                       runtime_.model().nodes[static_cast<std::size_t>(b)].slot.z_order;
            });
            for (int c : ordered) {
                draw_subtree(c, child_button_ctx, child_button_active);
            }
        } else {
            for (int c : node.children) {
                if (runtime_.is_drawn(c)) {
                    draw_subtree(c, child_button_ctx, child_button_active);
                }
            }
        }
    }

    ScreenRuntime& runtime_;
    RenderSink& sink_;
    TextureId white_ = kInvalidTexture;
    const RenderOptions& options_;
    ViewTransform vt_;
    const LayoutResult* layout_ = nullptr;
    RenderStats* stats_ = nullptr;
};

}  // namespace

ScreenRenderer::ScreenRenderer(RenderSink& sink) : sink_(sink)
{
    const uint8_t white = 255;
    white_ = sink_.create_alpha_texture(1, 1, &white);
}

ScreenRenderer::~ScreenRenderer()
{
    if (white_ != kInvalidTexture) {
        sink_.destroy_texture(white_);
        white_ = kInvalidTexture;
    }
}

bool ScreenRenderer::render(ScreenRuntime& runtime, const RenderOptions& options)
{
    stats_ = RenderStats{};
    if (white_ == kInvalidTexture) {
        return false;
    }
    RenderPass pass(runtime, sink_, white_, options);
    pass.run(&stats_);
    return true;
}

}  // namespace dg::ui
