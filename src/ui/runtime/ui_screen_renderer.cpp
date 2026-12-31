#include "ui/runtime/ui_screen_renderer.h"

#include <algorithm>
#include <cmath>

namespace dg::ui {

namespace {

constexpr float kPointsToPixels = 4.0f / 3.0f;

bool brush_defined(const Brush& b)
{
    return (b.has_resource || b.has_tint) && !b.is_no_draw();
}

class RenderPass {
public:
    RenderPass(ScreenRuntime& runtime, RenderSink& sink, TextureId white,
               const RenderOptions& options, BrushTextureSource* brush_textures)
        : runtime_(runtime), sink_(sink), white_(white), options_(options),
          brush_textures_(brush_textures)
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

    // Resource-backed brushes need a decoded texture from the brush texture
    // source. Without one (or when the brush is unresolved) nothing is drawn
    // and the skipped brush is counted in RenderStats::unresolved_brushes.
    void draw_textured_brush(const UIRect& design_rect, const UIRect& clip_screen,
                             const Brush& brush, float opacity)
    {
        const UIRect scr = vt_.to_screen(design_rect);
        const UIRect clipped = intersect_rect(scr, clip_screen);
        if (clipped.w <= 0.0f || clipped.h <= 0.0f || scr.w <= 0.0f || scr.h <= 0.0f) {
            return;
        }
        TextureId texture = kInvalidTexture;
        if (brush_textures_ != nullptr) {
            texture = brush_textures_->resolve_brush_texture(brush);
        }
        if (texture == kInvalidTexture) {
            if (stats_) {
                ++stats_->unresolved_brushes;
            }
            return;
        }
        const Color tint = brush.has_tint ? brush.tint : Color{1.0f, 1.0f, 1.0f, 1.0f};
        const uint32_t rgba = rgba_scale_alpha(pack_rgba8(tint), opacity);
        if ((rgba & 0xFFu) == 0) {
            return;
        }
        const float inv_w = 1.0f / scr.w;
        const float inv_h = 1.0f / scr.h;
        TextQuad quad;
        quad.x = clipped.x;
        quad.y = clipped.y;
        quad.w = clipped.w;
        quad.h = clipped.h;
        quad.u0 = clamp01((clipped.x - scr.x) * inv_w);
        quad.u1 = clamp01((clipped.right() - scr.x) * inv_w);
        quad.v0 = clamp01((clipped.y - scr.y) * inv_h);
        quad.v1 = clamp01((clipped.bottom() - scr.y) * inv_h);
        quad.rgba = rgba;
        quad.texture = texture;
        sink_.draw_textured_quad(quad);
        if (stats_) {
            ++stats_->texture_quads;
        }
    }

    // Draws a defined brush: resource brushes use the decoded texture source,
    // tint-only brushes are emitted as solid quads of brush.tint.
    void draw_brush(const UIRect& design_rect, const UIRect& clip_screen, const Brush& brush,
                    float opacity)
    {
        if (!brush_defined(brush)) {
            return;
        }
        if (brush.has_resource) {
            draw_textured_brush(design_rect, clip_screen, brush, opacity);
            return;
        }
        const UIRect scr = vt_.to_screen(design_rect);
        const uint32_t rgba = rgba_scale_alpha(pack_rgba8(brush.tint), opacity);
        draw_solid(scr, rgba, clip_screen);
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

        TextStyle style;
        style.pixel_size = std::max(1.0f, node.text.font_size * kPointsToPixels * pixel_scale);
        style.line_height_scale =
            node.text.line_height_percentage > 0.0f ? node.text.line_height_percentage : 1.0f;
        style.snap_to_pixels = true;
        style.v_align = TextStyle::VAlign::Top;
        switch (node.text.justify) {
        case TextJustify::Center: style.h_align = TextStyle::HAlign::Center; break;
        case TextJustify::Right: style.h_align = TextStyle::HAlign::Right; break;
        case TextJustify::Left:
        default: style.h_align = TextStyle::HAlign::Left; break;
        }

        TextLayoutOptions text_options;
        if (node.text.auto_wrap) {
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
        case WidgetKind::Image:
        case WidgetKind::Border:
            draw_brush(rect, clip_screen, node.brush, opacity);
            break;
        case WidgetKind::Button: {
            const Brush* chosen = &node.brush;
            const bool active = runtime_.focused() == idx || runtime_.hovered() == idx;
            if (runtime_.pressed() == idx && brush_defined(node.brush_pressed)) {
                chosen = &node.brush_pressed;
            } else if (active && brush_defined(node.brush_hovered)) {
                chosen = &node.brush_hovered;
            }
            draw_brush(rect, clip_screen, *chosen, opacity);
            break;
        }
        case WidgetKind::ProgressBar: {
            // UMG primitive defaults when the layout carries no style brush.
            const Color default_bg{0.19f, 0.19f, 0.25f, 1.0f};
            const Color default_fill{0.88f, 0.63f, 0.19f, 1.0f};
            if (brush_defined(node.brush)) {
                draw_brush(rect, clip_screen, node.brush, opacity);
            } else {
                draw_solid(vt_.to_screen(rect),
                           rgba_scale_alpha(pack_rgba8(default_bg), opacity), clip_screen);
            }
            const float pct = std::clamp(node.percent, 0.0f, 1.0f);
            if (pct > 0.0f) {
                const UIRect fill_design{rect.x, rect.y, rect.w * pct, rect.h};
                if (brush_defined(node.brush_hovered)) {
                    draw_brush(fill_design, clip_screen, node.brush_hovered, opacity);
                } else {
                    draw_solid(vt_.to_screen(fill_design),
                               rgba_scale_alpha(pack_rgba8(default_fill), opacity),
                               clip_screen);
                }
            }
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
    BrushTextureSource* brush_textures_ = nullptr;
    ViewTransform vt_;
    const LayoutResult* layout_ = nullptr;
    RenderStats* stats_ = nullptr;
};

}  // namespace

ScreenRenderer::ScreenRenderer(RenderSink& sink, BrushTextureSource* brush_textures)
    : sink_(sink), brush_textures_(brush_textures)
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
    RenderPass pass(runtime, sink_, white_, options, brush_textures_);
    pass.run(&stats_);
    return true;
}

}  // namespace dg::ui
