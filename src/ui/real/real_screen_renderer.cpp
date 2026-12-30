#include "ui/real/real_screen_renderer.h"

#include <algorithm>
#include <cmath>

namespace dg::ui::real {
namespace {

constexpr float kPointsToPixels = 4.0f / 3.0f;
constexpr float kPi = 3.14159265358979323846f;

bool brush_defined(const Brush& b)
{
    return (b.has_resource || b.has_tint) && !b.is_no_draw();
}

// MediaPlayer / material brushes under /Game/Bacchus/Movie/ (for example the
// WB_Title Root/Movie -> M_EventScript brush) are animated video surfaces
// owned by the video pipeline; they are not static UI textures in the bundle.
bool is_movie_brush(const Brush& b)
{
    return b.has_resource && b.resource_path.find("/Movie/") != std::string::npos;
}

bool is_material_brush(const Brush& b)
{
    return b.resource_class == "Material" || b.resource_class == "MaterialInstanceConstant";
}

bool is_sprite_brush(const Brush& b)
{
    return b.resource_class == "PaperSprite";
}

std::string ascii_lower_copy(std::string_view value)
{
    std::string out(value);
    for (char& c : out) {
        if (c >= 'A' && c <= 'Z') {
            c = static_cast<char>(c - 'A' + 'a');
        }
    }
    return out;
}

// PaperSprite assets are named `<source_asset>_Sprite`; the asset converter
// registers the underlying Texture2D under the stripped asset name (role
// `paper_sprite_texture`), so `T_X_Sprite` renders the texture of `T_X`.
std::string strip_sprite_suffix(std::string_view value)
{
    constexpr std::string_view kSuffix = "_sprite";
    if (value.size() <= kSuffix.size()) {
        return {};
    }
    const std::string lower = ascii_lower_copy(value);
    if (lower.compare(lower.size() - kSuffix.size(), kSuffix.size(), kSuffix) != 0) {
        return {};
    }
    return lower.substr(0, lower.size() - kSuffix.size());
}

std::string strip_object_suffix(std::string_view leaf)
{
    const std::size_t dot = leaf.find('.');
    return std::string(dot == std::string_view::npos ? leaf : leaf.substr(0, dot));
}

// Normalizes a movie brush resource reference (asset leaf name or full UE
// package path "/Game/.../M_EventScript.M_EventScript") to a lower-case leaf
// asset key ("m_eventscript") used to match registered video frames.
std::string movie_asset_key(const std::string& resource_key)
{
    std::string s = resource_key;
    const std::size_t slash = s.find_last_of("/\\");
    const std::size_t dot = s.find_last_of('.');
    if (dot != std::string::npos && (slash == std::string::npos || dot > slash)) {
        s = s.substr(0, dot);
    }
    const std::size_t leaf = s.find_last_of("/\\");
    if (leaf != std::string::npos) {
        s = s.substr(leaf + 1);
    }
    return ascii_lower_copy(s);
}

const RealVideoFrame* find_video_frame_in(
    const std::map<std::string, RealVideoFrame>& frames, const std::string& resource_key)
{
    const std::string key = movie_asset_key(resource_key);
    if (key.empty()) {
        return nullptr;
    }
    const auto it = frames.find(key);
    return it == frames.end() ? nullptr : &it->second;
}

void add_unique(std::vector<std::string>& list, const std::string& value)
{
    if (std::find(list.begin(), list.end(), value) == list.end()) {
        list.push_back(value);
    }
}

// 2D affine transform in design space: [m00 m01 tx; m10 m11 ty; 0 0 1].
struct Affine2D {
    float m00 = 1.0f;
    float m01 = 0.0f;
    float m10 = 0.0f;
    float m11 = 1.0f;
    float tx = 0.0f;
    float ty = 0.0f;
};

struct Point2D {
    float x = 0.0f;
    float y = 0.0f;
};

// Returns a(b(p)).
Affine2D affine_mul(const Affine2D& a, const Affine2D& b)
{
    Affine2D r;
    r.m00 = a.m00 * b.m00 + a.m01 * b.m10;
    r.m01 = a.m00 * b.m01 + a.m01 * b.m11;
    r.m10 = a.m10 * b.m00 + a.m11 * b.m10;
    r.m11 = a.m10 * b.m01 + a.m11 * b.m11;
    r.tx = a.m00 * b.tx + a.m01 * b.ty + a.tx;
    r.ty = a.m10 * b.tx + a.m11 * b.ty + a.ty;
    return r;
}

bool affine_is_identity(const Affine2D& a)
{
    return std::fabs(a.m00 - 1.0f) < 1e-6f && std::fabs(a.m01) < 1e-6f &&
           std::fabs(a.m10) < 1e-6f && std::fabs(a.m11 - 1.0f) < 1e-6f &&
           std::fabs(a.tx) < 1e-6f && std::fabs(a.ty) < 1e-6f;
}

bool affine_is_axis_aligned(const Affine2D& a)
{
    return std::fabs(a.m01) < 1e-6f && std::fabs(a.m10) < 1e-6f;
}

// UMG RenderTransform: p' = pivot + Translation + R(Angle) * S(Scale) * (p - pivot).
// The angle is in degrees, positive clockwise in y-down screen space.
Affine2D local_render_transform(const WidgetNode& node, const UIRect& rect)
{
    const RenderTransformData& rt = node.render_transform;
    if (!rt.present) {
        return Affine2D{};
    }
    if (std::fabs(rt.translation.x) < 1e-6f && std::fabs(rt.translation.y) < 1e-6f &&
        std::fabs(rt.scale.x - 1.0f) < 1e-6f && std::fabs(rt.scale.y - 1.0f) < 1e-6f &&
        std::fabs(rt.angle) < 1e-6f) {
        return Affine2D{};
    }
    const float px = rect.x + rt.pivot.x * rect.w;
    const float py = rect.y + rt.pivot.y * rect.h;
    const float rad = rt.angle * kPi / 180.0f;
    const float c = std::cos(rad);
    const float s = std::sin(rad);
    Affine2D m;
    m.m00 = c * rt.scale.x;
    m.m01 = -s * rt.scale.y;
    m.m10 = s * rt.scale.x;
    m.m11 = c * rt.scale.y;
    m.tx = px + rt.translation.x - (m.m00 * px + m.m01 * py);
    m.ty = py + rt.translation.y - (m.m10 * px + m.m11 * py);
    return m;
}

class RenderPass {
public:
    RenderPass(ScreenRuntime& runtime, RenderSink& sink, DgTextureLibrary& textures,
               FontAtlasRuntime& fonts, TextureId white, const RealRenderOptions& options,
               const std::map<std::string, RealVideoFrame>& video_frames,
               RealRenderStats* stats)
        : runtime_(runtime), sink_(sink), textures_(textures), fonts_(fonts), white_(white),
          options_(options), video_frames_(&video_frames), stats_(stats)
    {
        vt_ = runtime_.view();
        layout_ = &runtime_.layout();
    }

    void run()
    {
        if (!runtime_.ready() || white_ == kInvalidTexture) {
            return;
        }
        draw_subtree(0, nullptr, false, Affine2D{});
        std::sort(stats_->unresolved_resources.begin(), stats_->unresolved_resources.end());
        std::sort(stats_->video_brush_resources.begin(), stats_->video_brush_resources.end());
        std::sort(stats_->video_frames_used.begin(), stats_->video_frames_used.end());
        std::sort(stats_->material_brush_resources.begin(), stats_->material_brush_resources.end());
        std::sort(stats_->sprite_brush_resources.begin(), stats_->sprite_brush_resources.end());
        std::sort(stats_->texture_paths_used.begin(), stats_->texture_paths_used.end());
        std::sort(stats_->font_stacks_used.begin(), stats_->font_stacks_used.end());
    }

private:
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

    Point2D to_screen(const Affine2D& xf, float x, float y) const
    {
        const float dx = xf.m00 * x + xf.m01 * y + xf.tx;
        const float dy = xf.m10 * x + xf.m11 * y + xf.ty;
        return Point2D{vt_.offset_x + dx * vt_.scale_x, vt_.offset_y + dy * vt_.scale_y};
    }

    bool transformed_rect_intersects(const Affine2D& xf, const UIRect& r,
                                     const UIRect& clip_screen) const
    {
        const Point2D p0 = to_screen(xf, r.x, r.y);
        const Point2D p1 = to_screen(xf, r.x + r.w, r.y);
        const Point2D p2 = to_screen(xf, r.x + r.w, r.y + r.h);
        const Point2D p3 = to_screen(xf, r.x, r.y + r.h);
        const float min_x = std::min({p0.x, p1.x, p2.x, p3.x});
        const float max_x = std::max({p0.x, p1.x, p2.x, p3.x});
        const float min_y = std::min({p0.y, p1.y, p2.y, p3.y});
        const float max_y = std::max({p0.y, p1.y, p2.y, p3.y});
        return !(max_x <= clip_screen.x || min_x >= clip_screen.right() ||
                 max_y <= clip_screen.y || min_y >= clip_screen.bottom());
    }

    // Emits one textured quad. The source rect is given in design space as
    // (dx, dy, dw, dh) with UVs (u0,v0)-(u1,v1); `xf` maps it through the
    // accumulated UMG RenderTransform chain, then the viewport transform maps
    // design space to framebuffer pixels. Axis-aligned results are clipped
    // exactly against `clip_screen` (UVs remapped, mirrored scales included);
    // rotated results are emitted as arbitrary corner quads.
    bool emit_quad(const Affine2D& xf, float dx, float dy, float dw, float dh, float u0, float v0,
                   float u1, float v1, TextureId texture, uint32_t rgba,
                   const UIRect& clip_screen, bool snap)
    {
        if (texture == kInvalidTexture || !(dw > 0.0f) || !(dh > 0.0f) ||
            (rgba & 0xFFu) == 0) {
            return false;
        }
        const Point2D s0 = to_screen(xf, dx, dy);
        const Point2D s1 = to_screen(xf, dx + dw, dy);
        const Point2D s2 = to_screen(xf, dx + dw, dy + dh);
        const Point2D s3 = to_screen(xf, dx, dy + dh);
        const bool transformed = !affine_is_identity(xf);

        if (affine_is_axis_aligned(xf)) {
            float x0 = std::min({s0.x, s1.x, s2.x, s3.x});
            float x1 = std::max({s0.x, s1.x, s2.x, s3.x});
            float y0 = std::min({s0.y, s1.y, s2.y, s3.y});
            float y1 = std::max({s0.y, s1.y, s2.y, s3.y});
            if (!(x1 > x0) || !(y1 > y0)) {
                return false;
            }
            if (snap) {
                const float ow = x1 - x0;
                const float oh = y1 - y0;
                x0 = std::round(x0);
                y0 = std::round(y0);
                x1 = x0 + std::max(1.0f, std::round(ow));
                y1 = y0 + std::max(1.0f, std::round(oh));
            }
            const float cx0 = std::max(x0, clip_screen.x);
            const float cy0 = std::max(y0, clip_screen.y);
            const float cx1 = std::min(x1, clip_screen.right());
            const float cy1 = std::min(y1, clip_screen.bottom());
            if (!(cx1 > cx0) || !(cy1 > cy0)) {
                return false;
            }
            // Invert the axis-aligned affine along each axis to recover the
            // local (s,t) range covered by the clipped rectangle.
            const float bx = s1.x - s0.x;
            const float by = s3.y - s0.y;
            if (std::fabs(bx) < 1e-9f || std::fabs(by) < 1e-9f) {
                return false;
            }
            float s_a = (cx0 - s0.x) / bx;
            float s_b = (cx1 - s0.x) / bx;
            if (s_a > s_b) {
                std::swap(s_a, s_b);
            }
            s_a = std::clamp(s_a, 0.0f, 1.0f);
            s_b = std::clamp(s_b, 0.0f, 1.0f);
            float t_a = (cy0 - s0.y) / by;
            float t_b = (cy1 - s0.y) / by;
            if (t_a > t_b) {
                std::swap(t_a, t_b);
            }
            t_a = std::clamp(t_a, 0.0f, 1.0f);
            t_b = std::clamp(t_b, 0.0f, 1.0f);

            TextQuad q;
            q.x = cx0;
            q.y = cy0;
            q.w = cx1 - cx0;
            q.h = cy1 - cy0;
            q.u0 = u0 + (u1 - u0) * s_a;
            q.u1 = u0 + (u1 - u0) * s_b;
            q.v0 = v0 + (v1 - v0) * t_a;
            q.v1 = v0 + (v1 - v0) * t_b;
            q.rgba = rgba;
            q.texture = texture;
            sink_.draw_textured_quad(q);
            if (transformed) {
                ++stats_->transformed_quads;
            }
            return true;
        }

        // Rotated quad: RenderSink has no scissor, so only cull against the
        // clip rectangle and emit the exact corner quad.
        if (!transformed_rect_intersects(xf, UIRect{dx, dy, dw, dh}, clip_screen)) {
            return false;
        }
        TexturedQuadCorners cq;
        cq.x[0] = s0.x;
        cq.y[0] = s0.y;
        cq.u[0] = u0;
        cq.v[0] = v0;
        cq.x[1] = s1.x;
        cq.y[1] = s1.y;
        cq.u[1] = u1;
        cq.v[1] = v0;
        cq.x[2] = s2.x;
        cq.y[2] = s2.y;
        cq.u[2] = u1;
        cq.v[2] = v1;
        cq.x[3] = s3.x;
        cq.y[3] = s3.y;
        cq.u[3] = u0;
        cq.v[3] = v1;
        cq.rgba = rgba;
        cq.texture = texture;
        sink_.draw_textured_quad_corners(cq);
        ++stats_->transformed_quads;
        ++stats_->rotated_quads;
        return true;
    }

    void draw_screen_solid(float x, float y, float w, float h, uint32_t rgba,
                           const UIRect& clip_screen)
    {
        if (!(w > 0.0f) || !(h > 0.0f) || (rgba & 0xFFu) == 0) {
            return;
        }
        const float x0 = std::max(x, clip_screen.x);
        const float y0 = std::max(y, clip_screen.y);
        const float x1 = std::min(x + w, clip_screen.right());
        const float y1 = std::min(y + h, clip_screen.bottom());
        if (!(x1 > x0) || !(y1 > y0)) {
            return;
        }
        TextQuad q;
        q.x = x0;
        q.y = y0;
        q.w = x1 - x0;
        q.h = y1 - y0;
        q.u0 = 0.0f;
        q.v0 = 0.0f;
        q.u1 = 1.0f;
        q.v1 = 1.0f;
        q.rgba = rgba;
        q.texture = white_;
        sink_.draw_textured_quad(q);
    }

    void draw_solid_design(const UIRect& rect, uint32_t rgba, const UIRect& clip_screen,
                           const Affine2D& xf)
    {
        if (emit_quad(xf, rect.x, rect.y, rect.w, rect.h, 0.0f, 0.0f, 1.0f, 1.0f, white_, rgba,
                      clip_screen, false)) {
            ++stats_->solid_quads;
        }
    }

    void note_unresolved(const std::string& key)
    {
        ++stats_->unresolved_brushes;
        add_unique(stats_->unresolved_resources, key.empty() ? std::string("(unnamed)") : key);
    }

    // Draws a real brush: textured quad for resolved pack textures, solid tint
    // for tint-only brushes, nothing (counted) for unresolved resources.
    bool draw_brush(const UIRect& design_rect, const UIRect& clip_screen, const Brush& brush,
                    float opacity, const Affine2D& xf)
    {
        if (!brush_defined(brush)) {
            return false;
        }
        const Color white{1.0f, 1.0f, 1.0f, 1.0f};
        const Color tint = brush.has_tint ? brush.tint : white;
        const uint32_t rgba = rgba_scale_alpha(pack_rgba8(tint), opacity);
        if (brush.has_resource) {
            const std::string& key = !brush.resource_path.empty() ? brush.resource_path
                                                                   : brush.resource_name;
            if (is_movie_brush(brush)) {
                ++stats_->video_brushes;
                add_unique(stats_->video_brush_resources, key);
                // A movie brush (MediaPlayer material surface) draws the real
                // decoded frame registered for its asset; without one it stays
                // counted-but-skipped exactly as before.
                const RealVideoFrame* frame = find_video_frame_in(
                    *video_frames_, brush.resource_path.empty() ? brush.resource_name
                                                                : brush.resource_path);
                if (frame != nullptr && frame->texture != kInvalidTexture &&
                    emit_quad(xf, design_rect.x, design_rect.y, design_rect.w, design_rect.h,
                              0.0f, 0.0f, 1.0f, 1.0f, frame->texture, rgba, clip_screen,
                              false)) {
                    ++stats_->video_quads;
                    add_unique(stats_->video_frames_used, frame->asset_key);
                    return true;
                }
                return false;
            }
            if (is_material_brush(brush)) {
                ++stats_->material_brushes;
                add_unique(stats_->material_brush_resources, key);
                return false;
            }
            if (is_sprite_brush(brush)) {
                ++stats_->sprite_brushes;
                add_unique(stats_->sprite_brush_resources, key);
                ++stats_->texture_lookups;
                const UiTextureEntry* entry = resolve_sprite_texture(
                    textures_.index(), brush.resource_name, brush.resource_path);
                if (entry == nullptr) {
                    ++stats_->unresolved_sprite_brushes;
                    return false;
                }
                std::string error;
                const TextureId texture = textures_.upload(sink_, *entry, &error);
                if (texture == kInvalidTexture) {
                    ++stats_->texture_upload_failures;
                    ++stats_->unresolved_sprite_brushes;
                    return false;
                }
                add_unique(stats_->texture_paths_used, entry->runtime_path);
                if (emit_quad(xf, design_rect.x, design_rect.y, design_rect.w, design_rect.h,
                              0.0f, 0.0f, 1.0f, 1.0f, texture, rgba, clip_screen, false)) {
                    ++stats_->texture_quads;
                    ++stats_->sprite_quads;
                    return true;
                }
                return false;
            }
            ++stats_->texture_lookups;
            const UiTextureEntry* entry =
                textures_.find_brush(brush.resource_name, brush.resource_path);
            if (entry == nullptr) {
                note_unresolved(!brush.resource_path.empty() ? brush.resource_path
                                                              : brush.resource_name);
                return false;
            }
            std::string error;
            const TextureId texture = textures_.upload(sink_, *entry, &error);
            if (texture == kInvalidTexture) {
                ++stats_->texture_upload_failures;
                note_unresolved(entry->runtime_path);
                return false;
            }
            add_unique(stats_->texture_paths_used, entry->runtime_path);
            if (emit_quad(xf, design_rect.x, design_rect.y, design_rect.w, design_rect.h, 0.0f,
                          0.0f, 1.0f, 1.0f, texture, rgba, clip_screen, false)) {
                ++stats_->texture_quads;
                return true;
            }
            return false;
        }
        // Tint-only brush (no image resource): solid tint rectangle.
        if (emit_quad(xf, design_rect.x, design_rect.y, design_rect.w, design_rect.h, 0.0f,
                      0.0f, 1.0f, 1.0f, white_, rgba, clip_screen, false)) {
            ++stats_->solid_quads;
            return true;
        }
        return false;
    }

    RealTextMetrics draw_text(const RealFontStack& stack, const std::string& text,
                              const RealTextStyle& style, const RectF& box,
                              const RealTextLayoutOptions& options, bool primary_pass,
                              bool shadow_pass, const Affine2D& xf, const UIRect& clip_screen)
    {
        RealTextLayout layout = fonts_.layout_text(stack, text, style, options, nullptr);
        const RealTextMetrics& metrics = layout.metrics;
        if (layout.lines.empty()) {
            return metrics;
        }
        const float block_width = metrics.width;
        const float block_height = metrics.height;
        const float avail_width = box.w > 0.0f ? box.w : block_width;
        float block_y = box.y;
        if (box.h > 0.0f) {
            if (style.v_align == RealTextStyle::VAlign::Middle) {
                block_y += (box.h - block_height) * 0.5f;
            } else if (style.v_align == RealTextStyle::VAlign::Bottom) {
                block_y += box.h - block_height;
            }
        }
        const std::vector<AtlasPageRecord>& pages = fonts_.manifest().pages();
        for (const RealTextLine& line : layout.lines) {
            float x_offset = 0.0f;
            if (style.h_align == RealTextStyle::HAlign::Center) {
                x_offset = (avail_width - line.width) * 0.5f;
            } else if (style.h_align == RealTextStyle::HAlign::Right) {
                x_offset = avail_width - line.width;
            }
            for (const RealPositionedGlyph& pg : line.glyphs) {
                const RealGlyph& glyph = pg.glyph;
                if (primary_pass && !pg.is_space) {
                    if (glyph.kind == RealGlyph::Kind::Replacement) {
                        ++stats_->text_replacement_glyphs;
                        ++stats_->text_missing_glyphs;
                    } else if (glyph.kind == RealGlyph::Kind::MissingBox) {
                        ++stats_->text_missing_boxes;
                        ++stats_->text_missing_glyphs;
                    }
                }
                if (!glyph.has_bitmap()) {
                    continue;
                }
                if (glyph.page < 0 || static_cast<std::size_t>(glyph.page) >= pages.size()) {
                    ++stats_->glyph_page_failures;
                    ++stats_->glyph_quads_skipped;
                    continue;
                }
                std::string page_error;
                const TextureId texture =
                    fonts_.ensure_page(sink_, static_cast<uint32_t>(glyph.page), &page_error);
                if (texture == kInvalidTexture) {
                    ++stats_->glyph_page_failures;
                    ++stats_->glyph_quads_skipped;
                    continue;
                }
                const AtlasPageRecord& page = pages[static_cast<std::size_t>(glyph.page)];
                const float qx = box.x + x_offset + pg.x + static_cast<float>(glyph.bearing_x);
                const float qy =
                    block_y + line.baseline_y - static_cast<float>(glyph.bearing_y);
                const float u0 = static_cast<float>(glyph.x) / static_cast<float>(page.width);
                const float v0 = static_cast<float>(glyph.y) / static_cast<float>(page.height);
                const float u1 = static_cast<float>(glyph.x + glyph.w) /
                                 static_cast<float>(page.width);
                const float v1 = static_cast<float>(glyph.y + glyph.h) /
                                 static_cast<float>(page.height);
                if (emit_quad(xf, qx, qy, static_cast<float>(glyph.w),
                              static_cast<float>(glyph.h), u0, v0, u1, v1, texture, style.rgba,
                              clip_screen, style.snap_to_pixels)) {
                    if (shadow_pass) {
                        ++stats_->shadow_glyph_quads;
                    } else {
                        ++stats_->glyph_quads;
                    }
                }
            }
        }
        return metrics;
    }

    void draw_text_block(int idx, const WidgetNode& node, const UIRect& design_rect,
                         const UIRect& clip_screen, const Affine2D& xf,
                         const WidgetNode* button_ctx, bool button_active)
    {
        (void)idx;
        // UMG's class-default TextBlock placeholder ("Text Block", key
        // TextBlockDefaultValue, namespace UMG) is not authored widget text:
        // custom TextBlock-derived classes (BCS_ButtonGuideGlyph, dynamic
        // labels, ...) receive their real text from game code at runtime.
        if (node.text.key == "TextBlockDefaultValue") {
            ++stats_->default_texts_skipped;
            return;
        }
        if (node.resolved_text.empty()) {
            return;
        }
        if (!(design_rect.w > 0.0f) || !(design_rect.h > 0.0f)) {
            return;
        }
        if (!transformed_rect_intersects(xf, design_rect, clip_screen)) {
            return;
        }
        const float opacity = effective_opacity(idx);
        if (opacity <= 0.0f) {
            return;
        }
        const RealFontStack* stack = fonts_.resolve_font_name(node.text.font_name);
        if (stack == nullptr) {
            return;
        }

        Color color = node.text.has_color ? node.text.color : Color{1.0f, 1.0f, 1.0f, 1.0f};
        if (button_ctx != nullptr) {
            if (button_active && button_ctx->has_text_nav_color) {
                color = button_ctx->text_nav_color;
            } else if (!node.text.has_color && button_ctx->has_text_default_color) {
                color = button_ctx->text_default_color;
            }
        }

        RealTextStyle style;
        style.pixel_size = std::max(1.0f, node.text.font_size * kPointsToPixels);
        style.line_height_scale =
            node.text.line_height_percentage > 0.0f ? node.text.line_height_percentage : 1.0f;
        style.kerning = true;
        style.snap_to_pixels = true;
        style.v_align = RealTextStyle::VAlign::Top;
        switch (node.text.justify) {
        case TextJustify::Center:
            style.h_align = RealTextStyle::HAlign::Center;
            break;
        case TextJustify::Right:
            style.h_align = RealTextStyle::HAlign::Right;
            break;
        case TextJustify::Left:
        default:
            style.h_align = RealTextStyle::HAlign::Left;
            break;
        }

        RealTextLayoutOptions text_options;
        if (node.text.auto_wrap) {
            text_options.max_width =
                node.text.wrap_text_at > 0.0f ? node.text.wrap_text_at : design_rect.w;
        }

        // BCS_FitTextBlock shrinks its text to fit the widget bounds, clamped
        // to the serialized MinScale (UMG custom fit-text block).
        if (node.text.is_fit_text) {
            const RealTextMetrics probe =
                fonts_.layout_text(*stack, node.resolved_text, style, text_options, nullptr)
                    .metrics;
            if (probe.width > 0.0f && probe.height > 0.0f) {
                float factor = 1.0f;
                if (design_rect.w > 0.0f && probe.width > design_rect.w) {
                    factor = std::min(factor, design_rect.w / probe.width);
                }
                if (design_rect.h > 0.0f && probe.height > design_rect.h) {
                    factor = std::min(factor, design_rect.h / probe.height);
                }
                if (factor < 0.999f) {
                    const float min_scale = std::clamp(node.text.fit_min_scale, 0.1f, 1.0f);
                    factor = std::max(factor, min_scale);
                    style.pixel_size = std::max(1.0f, style.pixel_size * factor);
                    ++stats_->fit_text_shrinks;
                }
            }
        }

        uint32_t rgba = pack_rgba8(color);
        rgba = rgba_scale_alpha(rgba, opacity);
        const RectF box{design_rect.x, design_rect.y, design_rect.w, design_rect.h};

        if (node.text.has_shadow) {
            RealTextStyle shadow_style = style;
            shadow_style.rgba =
                rgba_scale_alpha(pack_rgba8(node.text.shadow_color), opacity);
            if ((shadow_style.rgba & 0xFFu) != 0) {
                const RectF shadow_box{box.x + node.text.shadow_offset.x,
                                       box.y + node.text.shadow_offset.y, box.w, box.h};
                draw_text(*stack, node.resolved_text, shadow_style, shadow_box, text_options,
                          false, true, xf, clip_screen);
            }
        }
        style.rgba = rgba;
        const RealTextMetrics metrics = draw_text(*stack, node.resolved_text, style, box,
                                                  text_options, true, false, xf, clip_screen);
        ++stats_->text_blocks;
        add_unique(stats_->font_stacks_used, stack->key);
        if (metrics.snapped_size_q4 == 0) {
            // No baked tier for this stack (e.g. only unbaked faces).
            ++stats_->glyph_quads_skipped;
        }
    }

    void draw_focus_outline(const UIRect& design_rect, const Affine2D& xf,
                            const UIRect& clip_screen)
    {
        const Point2D p0 = to_screen(xf, design_rect.x, design_rect.y);
        const Point2D p1 = to_screen(xf, design_rect.x + design_rect.w, design_rect.y);
        const Point2D p2 = to_screen(xf, design_rect.x + design_rect.w, design_rect.y + design_rect.h);
        const Point2D p3 = to_screen(xf, design_rect.x, design_rect.y + design_rect.h);
        const float sx = std::min({p0.x, p1.x, p2.x, p3.x});
        const float sy = std::min({p0.y, p1.y, p2.y, p3.y});
        const float sw = std::max({p0.x, p1.x, p2.x, p3.x}) - sx;
        const float sh = std::max({p0.y, p1.y, p2.y, p3.y}) - sy;
        if (!(sw > 0.0f) || !(sh > 0.0f)) {
            return;
        }
        const float thickness = std::max(1.0f, 2.0f * std::max(vt_.scale_x, vt_.scale_y));
        const float t = std::min(thickness, std::max(1.0f, std::min(sw, sh) * 0.5f));
        const uint32_t rgba = options_.focus_outline_rgba;
        draw_screen_solid(sx, sy, sw, t, rgba, clip_screen);
        draw_screen_solid(sx, sy + sh - t, sw, t, rgba, clip_screen);
        draw_screen_solid(sx, sy, t, sh, rgba, clip_screen);
        draw_screen_solid(sx + sw - t, sy, t, sh, rgba, clip_screen);
        ++stats_->focus_outlines;
    }

    void draw_self(int idx, const WidgetNode& node, const UIRect& rect,
                   const UIRect& clip_screen, const Affine2D& xf)
    {
        const float opacity = effective_opacity(idx);
        switch (node.kind) {
        case WidgetKind::Image:
        case WidgetKind::Border:
            draw_brush(rect, clip_screen, node.brush, opacity, xf);
            break;
        case WidgetKind::Button: {
            const Brush* chosen = &node.brush;
            const bool active = runtime_.focused() == idx || runtime_.hovered() == idx;
            if (runtime_.pressed() == idx && brush_defined(node.brush_pressed)) {
                chosen = &node.brush_pressed;
            } else if (active && brush_defined(node.brush_hovered)) {
                chosen = &node.brush_hovered;
            }
            draw_brush(rect, clip_screen, *chosen, opacity, xf);
            break;
        }
        case WidgetKind::ProgressBar: {
            // Real Slate ProgressBar: WidgetStyle.BackgroundImage stretched over
            // the whole bar, WidgetStyle.FillImage clipped to Percent on the left
            // and multiplied by FillColorAndOpacity. When no brush resource is
            // authored (synthetic/simple bars) keep the flat theme-colour fill.
            if (brush_defined(node.brush)) {
                draw_brush(rect, clip_screen, node.brush, opacity, xf);
            } else {
                Color bg{0.19f, 0.19f, 0.25f, 1.0f};
                if (node.brush.has_tint) {
                    bg = node.brush.tint;
                }
                draw_solid_design(rect, rgba_scale_alpha(pack_rgba8(bg), opacity), clip_screen,
                                  xf);
            }
            const float pct = std::clamp(node.percent, 0.0f, 1.0f);
            if (pct > 0.0f) {
                const UIRect fill_design{rect.x, rect.y, rect.w * pct, rect.h};
                if (brush_defined(node.brush_hovered)) {
                    const Point2D f0 = to_screen(xf, fill_design.x, fill_design.y);
                    const Point2D f1 =
                        to_screen(xf, fill_design.x + fill_design.w,
                                  fill_design.y + fill_design.h);
                    const UIRect fill_screen{std::min(f0.x, f1.x), std::min(f0.y, f1.y),
                                             std::fabs(f1.x - f0.x), std::fabs(f1.y - f0.y)};
                    const UIRect fill_clip = intersect_rect(clip_screen, fill_screen);
                    if (!fill_clip.empty()) {
                        draw_brush(fill_design, fill_clip, node.brush_hovered, opacity, xf);
                    }
                } else {
                    Color fill{0.88f, 0.63f, 0.19f, 1.0f};
                    if (node.brush_hovered.has_tint) {
                        fill = node.brush_hovered.tint;
                    }
                    draw_solid_design(fill_design, rgba_scale_alpha(pack_rgba8(fill), opacity),
                                      clip_screen, xf);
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
            draw_solid_design(bar_design, rgba_scale_alpha(pack_rgba8(bar_color), opacity),
                              clip_screen, xf);
            const float frac = std::clamp(node.slider_value, 0.0f, 1.0f);
            const float handle_w = std::min(rect.w, std::max(8.0f, rect.h * 0.5f));
            const float handle_h = std::max(2.0f, rect.h * 0.8f);
            const float handle_x = rect.x + frac * std::max(0.0f, rect.w - handle_w);
            const float handle_y = rect.y + (rect.h - handle_h) * 0.5f;
            const UIRect handle_design{handle_x, handle_y, handle_w, handle_h};
            draw_solid_design(handle_design,
                              rgba_scale_alpha(pack_rgba8(handle_color), opacity), clip_screen,
                              xf);
            break;
        }
        case WidgetKind::BackgroundBlur: {
            if (node.blur_strength > 0.0f) {
                const float alpha = std::clamp(node.blur_strength / 40.0f, 0.0f, 0.5f);
                draw_solid_design(rect, rgba_scale_alpha(0x000000FFu, opacity * alpha),
                                  clip_screen, xf);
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

    void draw_subtree(int idx, const WidgetNode* button_ctx, bool button_active,
                      const Affine2D& parent_xf)
    {
        if (!runtime_.is_drawn(idx)) {
            return;
        }
        ++stats_->nodes_visited;
        const WidgetNode& node = runtime_.model().nodes[static_cast<std::size_t>(idx)];
        const UIRect& rect = layout_->rects[static_cast<std::size_t>(idx)];
        const UIRect clip_screen = screen_clip(idx);
        const Affine2D local = local_render_transform(node, rect);
        const Affine2D xf = affine_mul(parent_xf, local);
        if (!affine_is_identity(local)) {
            ++stats_->transformed_nodes;
        }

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
            draw_text_block(idx, node, rect, clip_screen, xf, button_ctx, button_active);
        } else {
            draw_self(idx, node, rect, clip_screen, xf);
        }

        if (options_.draw_focus_outline && runtime_.focused() == idx) {
            draw_focus_outline(rect, xf, clip_screen);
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
                draw_subtree(c, child_button_ctx, child_button_active, xf);
            }
        } else {
            for (int c : node.children) {
                if (runtime_.is_drawn(c)) {
                    draw_subtree(c, child_button_ctx, child_button_active, xf);
                }
            }
        }
    }

    ScreenRuntime& runtime_;
    RenderSink& sink_;
    DgTextureLibrary& textures_;
    FontAtlasRuntime& fonts_;
    TextureId white_ = kInvalidTexture;
    const RealRenderOptions& options_;
    const std::map<std::string, RealVideoFrame>* video_frames_ = nullptr;
    ViewTransform vt_;
    const LayoutResult* layout_ = nullptr;
    RealRenderStats* stats_ = nullptr;
};

}  // namespace

RealScreenRenderer::RealScreenRenderer(RenderSink& sink, DgTextureLibrary& textures,
                                       FontAtlasRuntime& fonts)
    : sink_(sink), textures_(textures), fonts_(fonts)
{
    const uint8_t white[4] = {255, 255, 255, 255};
    white_ = sink_.create_rgba_texture(1, 1, white);
}

RealScreenRenderer::~RealScreenRenderer()
{
    clear_video_frames();
    if (white_ != kInvalidTexture) {
        sink_.destroy_texture(white_);
        white_ = kInvalidTexture;
    }
}

bool RealScreenRenderer::register_video_frame(const std::string& resource_key, uint32_t width,
                                              uint32_t height, const uint8_t* rgba,
                                              std::string* error)
{
    if (error != nullptr) {
        error->clear();
    }
    const std::string key = movie_asset_key(resource_key);
    if (key.empty()) {
        if (error != nullptr) {
            *error = "video frame resource key is empty";
        }
        return false;
    }
    if (width == 0 || height == 0) {
        if (error != nullptr) {
            *error = "video frame dimensions must be positive";
        }
        return false;
    }
    if (rgba == nullptr) {
        if (error != nullptr) {
            *error = "video frame RGBA buffer is null";
        }
        return false;
    }
    const TextureId texture = sink_.create_rgba_texture(width, height, rgba);
    if (texture == kInvalidTexture) {
        if (error != nullptr) {
            *error = "render sink failed to create RGBA video frame texture";
        }
        return false;
    }
    const auto it = video_frames_.find(key);
    if (it != video_frames_.end()) {
        if (it->second.texture != kInvalidTexture) {
            sink_.destroy_texture(it->second.texture);
        }
        RealVideoFrame frame;
        frame.asset_key = key;
        frame.width = width;
        frame.height = height;
        frame.texture = texture;
        it->second = frame;
    } else {
        RealVideoFrame frame;
        frame.asset_key = key;
        frame.width = width;
        frame.height = height;
        frame.texture = texture;
        video_frames_.emplace(key, frame);
    }
    return true;
}

bool RealScreenRenderer::has_video_frame(const std::string& resource_key) const
{
    return find_video_frame_in(video_frames_, resource_key) != nullptr;
}

void RealScreenRenderer::clear_video_frames()
{
    for (auto& kv : video_frames_) {
        if (kv.second.texture != kInvalidTexture) {
            sink_.destroy_texture(kv.second.texture);
            kv.second.texture = kInvalidTexture;
        }
    }
    video_frames_.clear();
}

bool RealScreenRenderer::render(ScreenRuntime& runtime, const RealRenderOptions& options,
                                std::string* error)
{
    stats_ = RealRenderStats{};
    if (white_ == kInvalidTexture) {
        if (error != nullptr) {
            *error = "render sink does not provide RGBA textures";
        }
        return false;
    }
    if (!runtime.ready()) {
        if (error != nullptr) {
            *error = "screen runtime has no loaded screen";
        }
        return false;
    }
    RenderPass pass(runtime, sink_, textures_, fonts_, white_, options, video_frames_,
                    &stats_);
    pass.run();
    return true;
}

const UiTextureEntry* resolve_sprite_texture(const UiTextureIndex& index,
                                             std::string_view resource_name,
                                             std::string_view resource_path)
{
    const auto try_candidate = [&index](std::string_view raw) -> const UiTextureEntry* {
        const std::string base = strip_sprite_suffix(raw);
        if (base.empty()) {
            return nullptr;
        }
        return index.find_by_asset_key(base);
    };
    if (!resource_name.empty()) {
        if (const UiTextureEntry* entry = try_candidate(resource_name)) {
            return entry;
        }
    }
    if (!resource_path.empty()) {
        const std::string full(resource_path);
        const std::size_t slash = full.find_last_of('/');
        const std::string leaf =
            slash == std::string::npos ? full : full.substr(slash + 1);
        const std::string asset_leaf = strip_object_suffix(leaf);
        if (const UiTextureEntry* entry = try_candidate(asset_leaf)) {
            return entry;
        }
        if (asset_leaf != leaf) {
            if (const UiTextureEntry* entry = try_candidate(leaf)) {
                return entry;
            }
        }
        if (const UiTextureEntry* entry = try_candidate(full)) {
            return entry;
        }
    }
    return nullptr;
}

TextMeasureFn make_real_text_measure(const FontAtlasRuntime& fonts)
{
    return [&fonts](const WidgetNode& node, const std::string& text,
                    float max_width) -> Vec2f {
        if (text.empty()) {
            return Vec2f{0.0f, 0.0f};
        }
        const RealFontStack* stack = fonts.resolve_font_name(node.text.font_name);
        if (stack == nullptr) {
            return Vec2f{0.0f, 0.0f};
        }
        RealTextStyle style;
        style.pixel_size = std::max(1.0f, node.text.font_size * kPointsToPixels);
        style.line_height_scale =
            node.text.line_height_percentage > 0.0f ? node.text.line_height_percentage : 1.0f;
        style.kerning = true;
        RealTextLayoutOptions options;
        options.max_width = max_width > 0.0f ? max_width : 0.0f;
        RealTextMetrics metrics;
        fonts.layout_text(*stack, text, style, options, &metrics);
        return Vec2f{metrics.width, metrics.height};
    };
}

}  // namespace dg::ui::real
