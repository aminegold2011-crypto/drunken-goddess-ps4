// Host reference (software) backend for the DG renderer prototype.
//
// Implements the subset of dg::render::IRenderer needed for the first frame:
//   * full-screen clear (8-bit RGBA)
//   * one perspective-correct, nearest-sampled textured triangle
//   * one alpha-blended, nearest-sampled UI quad (pixel-space rect)
//
// The math mirrors the GLSL 450 shaders under shaders/ so the software frame
// can serve as the golden image for the PS4 GNM/Vulkan backends.
#include "renderer.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <vector>

namespace dg {
namespace render {
namespace {

uint8_t to_unorm8(float v) {
    if (!(v > 0.0f)) {
        return 0;
    }
    if (v >= 1.0f) {
        return 255;
    }
    return static_cast<uint8_t>(v * 255.0f + 0.5f);
}

void write_err(char* err, size_t err_size, const char* msg) {
    if (err && err_size) {
        std::snprintf(err, err_size, "%s", msg);
    }
}

struct SwTexture {
    uint32_t width = 0;
    uint32_t height = 0;
    bool live = false;
    std::vector<uint8_t> rgba;
};

// Clamp-to-edge, nearest-neighbour sample. Matches a VkSampler with
// VK_FILTER_NEAREST, VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE and GNM sampler
// equivalents, returning floats in 0..1.
void sample_nearest(const SwTexture& tex, float u, float v, float out_rgba[4]) {
    if (!(u >= 0.0f)) u = 0.0f;
    if (u > 1.0f) u = 1.0f;
    if (!(v >= 0.0f)) v = 0.0f;
    if (v > 1.0f) v = 1.0f;
    int tx = static_cast<int>(u * static_cast<float>(tex.width));
    int ty = static_cast<int>(v * static_cast<float>(tex.height));
    if (tx >= static_cast<int>(tex.width)) tx = static_cast<int>(tex.width) - 1;
    if (ty >= static_cast<int>(tex.height)) ty = static_cast<int>(tex.height) - 1;
    if (tx < 0) tx = 0;
    if (ty < 0) ty = 0;
    const uint8_t* p = &tex.rgba[(static_cast<size_t>(ty) * tex.width + static_cast<size_t>(tx)) * 4];
    out_rgba[0] = static_cast<float>(p[0]) / 255.0f;
    out_rgba[1] = static_cast<float>(p[1]) / 255.0f;
    out_rgba[2] = static_cast<float>(p[2]) / 255.0f;
    out_rgba[3] = static_cast<float>(p[3]) / 255.0f;
}

float edge_fn(float ax, float ay, float bx, float by, float px, float py) {
    return (bx - ax) * (py - ay) - (by - ay) * (px - ax);
}

class SoftwareRenderer final : public IRenderer {
public:
    SoftwareRenderer() {
        caps_.backend_name = "software-rasterizer";
        caps_.shader_model = "GLSL 450 reference math (host C++)";
        caps_.color_space = "8-bit UNORM values (sRGB-encoded, no hardware sRGB step)";
        caps_.max_texture_size = 8192;
        caps_.vsync_control = false;
        caps_.software_raster = true;
        caps_.supports_readback = true;
        stats_ = {};
        width_ = 0;
        height_ = 0;
        initialized_ = false;
        in_frame_ = false;
        vp_x_ = vp_y_ = vp_w_ = vp_h_ = 0;
        textures_.resize(1);  // slot 0 is the invalid handle
    }

    Backend backend() const override { return Backend::Software; }
    const Capabilities& caps() const override { return caps_; }

    bool init(const InitDesc& desc, char* err, size_t err_size) override {
        if (initialized_) {
            write_err(err, err_size, "software renderer already initialized");
            return false;
        }
        const uint32_t w = desc.width ? desc.width : kDefaultWidth;
        const uint32_t h = desc.height ? desc.height : kDefaultHeight;
        if (w < 16 || h < 16 || w > caps_.max_texture_size || h > caps_.max_texture_size) {
            write_err(err, err_size, "software renderer: unsupported framebuffer size");
            return false;
        }
        width_ = w;
        height_ = h;
        fb_.assign(static_cast<size_t>(w) * h * 4, 0);
        textures_.clear();
        textures_.resize(1);
        stats_ = {};
        vp_x_ = 0;
        vp_y_ = 0;
        vp_w_ = w;
        vp_h_ = h;
        initialized_ = true;
        in_frame_ = false;
        return true;
    }

    void shutdown() override {
        initialized_ = false;
        in_frame_ = false;
        fb_.clear();
        textures_.clear();
        width_ = 0;
        height_ = 0;
    }

    TextureHandle create_texture(const TextureDesc& desc) override {
        if (!initialized_ || desc.width == 0 || desc.height == 0 ||
            desc.width > caps_.max_texture_size || desc.height > caps_.max_texture_size) {
            return TextureHandle{0};
        }
        if (desc.format != Format::RGBA8Unorm && desc.format != Format::RGBA8Srgb) {
            // The host reference backend only stores 8-bit RGBA8; other formats
            // are validated on the PS4 backends (see renderer_plan.md).
            return TextureHandle{0};
        }
        SwTexture tex;
        tex.width = desc.width;
        tex.height = desc.height;
        tex.live = true;
        tex.rgba.assign(static_cast<size_t>(desc.width) * desc.height * 4, 0);
        if (desc.pixels) {
            const uint32_t pitch = desc.row_pitch ? desc.row_pitch : desc.width * 4u;
            if (pitch < desc.width * 4u) {
                return TextureHandle{0};
            }
            for (uint32_t y = 0; y < desc.height; ++y) {
                const uint8_t* src =
                    static_cast<const uint8_t*>(desc.pixels) + static_cast<size_t>(y) * pitch;
                std::memcpy(&tex.rgba[static_cast<size_t>(y) * desc.width * 4], src,
                            static_cast<size_t>(desc.width) * 4);
            }
        }
        textures_.push_back(tex);
        return TextureHandle{static_cast<uint32_t>(textures_.size() - 1)};
    }

    void destroy_texture(TextureHandle handle) override {
        if (handle.id == 0 || handle.id >= textures_.size()) {
            return;
        }
        textures_[handle.id] = SwTexture{};
    }

    bool begin_frame() override {
        if (!initialized_ || in_frame_) {
            return false;
        }
        in_frame_ = true;
        stats_.triangles_drawn = 0;
        stats_.ui_quads_drawn = 0;
        vp_x_ = 0;
        vp_y_ = 0;
        vp_w_ = width_;
        vp_h_ = height_;
        return true;
    }

    void set_viewport(uint32_t x, uint32_t y, uint32_t width, uint32_t height) override {
        if (!initialized_ || width == 0 || height == 0) {
            return;
        }
        uint32_t x1 = x + width;
        uint32_t y1 = y + height;
        if (x1 > width_) x1 = width_;
        if (y1 > height_) y1 = height_;
        if (x >= x1 || y >= y1) {
            vp_w_ = 0;
            vp_h_ = 0;
            return;
        }
        vp_x_ = x;
        vp_y_ = y;
        vp_w_ = x1 - x;
        vp_h_ = y1 - y;
    }

    void clear(Color color) override {
        if (!in_frame_) {
            return;
        }
        const uint8_t r = to_unorm8(color.r);
        const uint8_t g = to_unorm8(color.g);
        const uint8_t b = to_unorm8(color.b);
        const uint8_t a = to_unorm8(color.a);
        const size_t pixels = static_cast<size_t>(width_) * height_;
        for (size_t i = 0; i < pixels; ++i) {
            uint8_t* p = &fb_[i * 4];
            p[0] = r;
            p[1] = g;
            p[2] = b;
            p[3] = a;
        }
    }

    void draw_triangle(const TriangleDraw& draw) override {
        if (!in_frame_ || vp_w_ == 0 || vp_h_ == 0) {
            return;
        }
        if (!draw.texture.valid() || draw.texture.id >= textures_.size() ||
            !textures_[draw.texture.id].live) {
            return;
        }
        const SwTexture& tex = textures_[draw.texture.id];

        float inv_w[3];
        float sx[3];
        float sy[3];
        for (int i = 0; i < 3; ++i) {
            const TriangleVertex& v = draw.vertices[i];
            if (v.w == 0.0f) {
                return;
            }
            inv_w[i] = 1.0f / v.w;
            const float ndc_x = v.x * inv_w[i];
            const float ndc_y = v.y * inv_w[i];
            // Canonical Vulkan NDC: y = -1 is the top of the framebuffer.
            sx[i] = static_cast<float>(vp_x_) + (ndc_x * 0.5f + 0.5f) * static_cast<float>(vp_w_);
            sy[i] = static_cast<float>(vp_y_) + (ndc_y * 0.5f + 0.5f) * static_cast<float>(vp_h_);
        }

        const float area = edge_fn(sx[0], sy[0], sx[1], sy[1], sx[2], sy[2]);
        if (area == 0.0f) {
            return;
        }

        float min_x = std::min(sx[0], std::min(sx[1], sx[2]));
        float max_x = std::max(sx[0], std::max(sx[1], sx[2]));
        float min_y = std::min(sy[0], std::min(sy[1], sy[2]));
        float max_y = std::max(sy[0], std::max(sy[1], sy[2]));

        int x0 = static_cast<int>(std::floor(min_x - 0.5f));
        int x1 = static_cast<int>(std::ceil(max_x + 0.5f));
        int y0 = static_cast<int>(std::floor(min_y - 0.5f));
        int y1 = static_cast<int>(std::ceil(max_y + 0.5f));
        x0 = std::max(x0, static_cast<int>(vp_x_));
        y0 = std::max(y0, static_cast<int>(vp_y_));
        x1 = std::min(x1, static_cast<int>(vp_x_ + vp_w_));
        y1 = std::min(y1, static_cast<int>(vp_y_ + vp_h_));

        for (int py = y0; py < y1; ++py) {
            for (int px = x0; px < x1; ++px) {
                const float cx = static_cast<float>(px) + 0.5f;
                const float cy = static_cast<float>(py) + 0.5f;
                const float e0 = edge_fn(sx[1], sy[1], sx[2], sy[2], cx, cy) / area;
                const float e1 = edge_fn(sx[2], sy[2], sx[0], sy[0], cx, cy) / area;
                const float e2 = edge_fn(sx[0], sy[0], sx[1], sy[1], cx, cy) / area;
                if (e0 < 0.0f || e1 < 0.0f || e2 < 0.0f) {
                    continue;
                }
                // Perspective-correct interpolation of UV.
                const float b0 = e0 * inv_w[0];
                const float b1 = e1 * inv_w[1];
                const float b2 = e2 * inv_w[2];
                const float denom = b0 + b1 + b2;
                if (denom == 0.0f) {
                    continue;
                }
                const float u = (b0 * draw.vertices[0].u + b1 * draw.vertices[1].u +
                                 b2 * draw.vertices[2].u) / denom;
                const float v = (b0 * draw.vertices[0].v + b1 * draw.vertices[1].v +
                                 b2 * draw.vertices[2].v) / denom;
                float rgba[4];
                sample_nearest(tex, u, v, rgba);
                uint8_t* dst = &fb_[(static_cast<size_t>(py) * width_ + static_cast<size_t>(px)) * 4];
                dst[0] = to_unorm8(rgba[0]);
                dst[1] = to_unorm8(rgba[1]);
                dst[2] = to_unorm8(rgba[2]);
                dst[3] = to_unorm8(rgba[3]);
            }
        }
        stats_.triangles_drawn++;
    }

    void draw_ui_quad(const UiQuadDraw& draw) override {
        if (!in_frame_ || draw.rect.w <= 0.0f || draw.rect.h <= 0.0f ||
            !draw.texture.valid() || draw.texture.id >= textures_.size() ||
            !textures_[draw.texture.id].live) {
            return;
        }
        const SwTexture& tex = textures_[draw.texture.id];
        const float fx0 = std::max(draw.rect.x, 0.0f);
        const float fy0 = std::max(draw.rect.y, 0.0f);
        const float fx1 = std::min(draw.rect.x + draw.rect.w, static_cast<float>(width_));
        const float fy1 = std::min(draw.rect.y + draw.rect.h, static_cast<float>(height_));
        if (fx1 <= fx0 || fy1 <= fy0) {
            return;
        }
        const int x0 = static_cast<int>(std::floor(fx0));
        const int y0 = static_cast<int>(std::floor(fy0));
        const int x1 = static_cast<int>(std::ceil(fx1));
        const int y1 = static_cast<int>(std::ceil(fy1));

        Color c = draw.color;
        c.r = std::min(std::max(c.r, 0.0f), 1.0f);
        c.g = std::min(std::max(c.g, 0.0f), 1.0f);
        c.b = std::min(std::max(c.b, 0.0f), 1.0f);
        c.a = std::min(std::max(c.a, 0.0f), 1.0f);

        for (int py = y0; py < y1; ++py) {
            for (int px = x0; px < x1; ++px) {
                const float cx = static_cast<float>(px) + 0.5f;
                const float cy = static_cast<float>(py) + 0.5f;
                if (cx < draw.rect.x || cx >= draw.rect.x + draw.rect.w ||
                    cy < draw.rect.y || cy >= draw.rect.y + draw.rect.h) {
                    continue;
                }
                const float s = (cx - draw.rect.x) / draw.rect.w;
                const float t = (cy - draw.rect.y) / draw.rect.h;
                const float u = draw.u0 + (draw.u1 - draw.u0) * s;
                const float v = draw.v0 + (draw.v1 - draw.v0) * t;
                float rgba[4];
                sample_nearest(tex, u, v, rgba);
                const float sr = rgba[0] * c.r;
                const float sg = rgba[1] * c.g;
                const float sb = rgba[2] * c.b;
                const float sa = rgba[3] * c.a;
                uint8_t* dst = &fb_[(static_cast<size_t>(py) * width_ + static_cast<size_t>(px)) * 4];
                const float dr = static_cast<float>(dst[0]) / 255.0f;
                const float dg = static_cast<float>(dst[1]) / 255.0f;
                const float db = static_cast<float>(dst[2]) / 255.0f;
                const float da = static_cast<float>(dst[3]) / 255.0f;
                dst[0] = to_unorm8(sr * sa + dr * (1.0f - sa));
                dst[1] = to_unorm8(sg * sa + dg * (1.0f - sa));
                dst[2] = to_unorm8(sb * sa + db * (1.0f - sa));
                dst[3] = to_unorm8(sa + da * (1.0f - sa));
            }
        }
        stats_.ui_quads_drawn++;
    }

    bool end_frame() override {
        if (!in_frame_) {
            return false;
        }
        in_frame_ = false;
        stats_.frame_index++;
        stats_.frames_presented++;
        return true;
    }

    bool wait_frame(uint32_t /*timeout_us*/) override {
        // Software present is synchronous; the frame is already complete.
        return initialized_;
    }

    bool readback_rgba8(uint8_t* dst, size_t dst_size, uint32_t* out_w,
                        uint32_t* out_h) override {
        if (!initialized_ || !dst || in_frame_) {
            return false;
        }
        const size_t bytes = static_cast<size_t>(width_) * height_ * 4;
        if (dst_size < bytes) {
            return false;
        }
        std::memcpy(dst, fb_.data(), bytes);
        if (out_w) *out_w = width_;
        if (out_h) *out_h = height_;
        return true;
    }

    const FrameStats& stats() const override { return stats_; }

private:
    Capabilities caps_;
    FrameStats stats_;
    uint32_t width_;
    uint32_t height_;
    bool initialized_;
    bool in_frame_;
    uint32_t vp_x_, vp_y_, vp_w_, vp_h_;
    std::vector<uint8_t> fb_;  // RGBA8, top-left origin
    std::vector<SwTexture> textures_;
};

}  // namespace

IRenderer* create_software_renderer() { return new SoftwareRenderer(); }

}  // namespace render
}  // namespace dg
