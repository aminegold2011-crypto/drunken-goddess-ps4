#include "ui/software_quad_sink.h"

#include <algorithm>
#include <cmath>
#include <fstream>

#ifdef DG_UI_HAVE_D04_RENDERER
#include "render/texture_decode.h"
#endif

namespace dg::ui {

SoftwareQuadSink::SoftwareQuadSink(uint32_t width, uint32_t height, uint32_t clear_rgba)
    : width_(width), height_(height)
{
    pixels_.assign(static_cast<std::size_t>(width_) * height_ * 4u, 0);
    clear(clear_rgba);
}

void SoftwareQuadSink::blend_pixel(uint32_t px, uint32_t py, uint32_t rgb, uint8_t alpha)
{
    if (px >= width_ || py >= height_) {
        return;
    }
    if (alpha == 0) {
        return;
    }
    uint8_t* dst = &pixels_[(static_cast<std::size_t>(py) * width_ + px) * 4u];
    const uint32_t sr = (rgb >> 16) & 0xFFu;
    const uint32_t sg = (rgb >> 8) & 0xFFu;
    const uint32_t sb = rgb & 0xFFu;
    const uint32_t inv = 255u - alpha;
    dst[0] = static_cast<uint8_t>((sr * alpha + dst[0] * inv + 127u) / 255u);
    dst[1] = static_cast<uint8_t>((sg * alpha + dst[1] * inv + 127u) / 255u);
    dst[2] = static_cast<uint8_t>((sb * alpha + dst[2] * inv + 127u) / 255u);
    dst[3] = 255u;
}

void SoftwareQuadSink::blend_rgba_pixel(uint32_t px, uint32_t py, uint8_t r, uint8_t g,
                                        uint8_t b, uint8_t a)
{
    if (px >= width_ || py >= height_ || a == 0) {
        return;
    }
    uint8_t* dst = &pixels_[(static_cast<std::size_t>(py) * width_ + px) * 4u];
    const uint32_t alpha = a;
    const uint32_t inv = 255u - alpha;
    dst[0] = static_cast<uint8_t>((r * alpha + dst[0] * inv + 127u) / 255u);
    dst[1] = static_cast<uint8_t>((g * alpha + dst[1] * inv + 127u) / 255u);
    dst[2] = static_cast<uint8_t>((b * alpha + dst[2] * inv + 127u) / 255u);
    dst[3] = 255u;
}

void SoftwareQuadSink::draw_rgba_quad(const Texture& tex, const TextQuad& quad)
{
    const int bx0 = std::max(0, static_cast<int>(std::floor(quad.x)));
    const int by0 = std::max(0, static_cast<int>(std::floor(quad.y)));
    const int bx1 = std::min(static_cast<int>(width_),
                             static_cast<int>(std::ceil(quad.x + quad.w)));
    const int by1 = std::min(static_cast<int>(height_),
                             static_cast<int>(std::ceil(quad.y + quad.h)));
    const uint32_t tr = (quad.rgba >> 24) & 0xFFu;
    const uint32_t tg = (quad.rgba >> 16) & 0xFFu;
    const uint32_t tb = (quad.rgba >> 8) & 0xFFu;
    const uint32_t ta = quad.rgba & 0xFFu;
    const float u_span = quad.u1 - quad.u0;
    const float v_span = quad.v1 - quad.v0;
    const float tw = static_cast<float>(tex.width);
    const float th = static_cast<float>(tex.height);
    const auto fetch = [&](int x, int y, int c) -> uint32_t {
        x = std::clamp(x, 0, static_cast<int>(tex.width) - 1);
        y = std::clamp(y, 0, static_cast<int>(tex.height) - 1);
        return tex.pixels[(static_cast<std::size_t>(y) * tex.width + x) * 4u + c];
    };
    for (int py = by0; py < by1; ++py) {
        const float fy = (static_cast<float>(py) + 0.5f - quad.y) / quad.h;
        if (fy < 0.0f || fy >= 1.0f) {
            continue;
        }
        const float v = quad.v0 + fy * v_span;
        // Bilinear sample with clamp-to-edge, matching GNM's linear sampler.
        const float sy = v * th - 0.5f;
        const int y0 = static_cast<int>(std::floor(sy));
        const float wy = sy - static_cast<float>(y0);
        for (int px = bx0; px < bx1; ++px) {
            const float fx = (static_cast<float>(px) + 0.5f - quad.x) / quad.w;
            if (fx < 0.0f || fx >= 1.0f) {
                continue;
            }
            const float u = quad.u0 + fx * u_span;
            const float sx = u * tw - 0.5f;
            const int x0 = static_cast<int>(std::floor(sx));
            const float wx = sx - static_cast<float>(x0);
            uint32_t c[4] = {0, 0, 0, 0};
            for (int ch = 0; ch < 4; ++ch) {
                const float top = static_cast<float>(fetch(x0, y0, ch)) * (1.0f - wx) +
                                  static_cast<float>(fetch(x0 + 1, y0, ch)) * wx;
                const float bot = static_cast<float>(fetch(x0, y0 + 1, ch)) * (1.0f - wx) +
                                  static_cast<float>(fetch(x0 + 1, y0 + 1, ch)) * wx;
                const float sample = top * (1.0f - wy) + bot * wy;
                c[ch] = static_cast<uint32_t>(std::clamp(sample + 0.5f, 0.0f, 255.0f));
            }
            // Straight-alpha tint multiply (c * tint), same as vertex colour *
            // sampled texel with source-over blending.
            const uint32_t r = (c[0] * tr + 127u) / 255u;
            const uint32_t g = (c[1] * tg + 127u) / 255u;
            const uint32_t b = (c[2] * tb + 127u) / 255u;
            const uint32_t a = (c[3] * ta + 127u) / 255u;
            if (a == 0) {
                continue;
            }
            blend_rgba_pixel(static_cast<uint32_t>(px), static_cast<uint32_t>(py),
                             static_cast<uint8_t>(r), static_cast<uint8_t>(g),
                             static_cast<uint8_t>(b), static_cast<uint8_t>(a));
        }
    }
}

void SoftwareQuadSink::clear(uint32_t rgba)
{
    const uint8_t r = static_cast<uint8_t>((rgba >> 24) & 0xFFu);
    const uint8_t g = static_cast<uint8_t>((rgba >> 16) & 0xFFu);
    const uint8_t b = static_cast<uint8_t>((rgba >> 8) & 0xFFu);
    const uint8_t a = static_cast<uint8_t>(rgba & 0xFFu);
    for (std::size_t i = 0; i < pixels_.size(); i += 4) {
        pixels_[i + 0] = r;
        pixels_[i + 1] = g;
        pixels_[i + 2] = b;
        pixels_[i + 3] = a;
    }
}

void SoftwareQuadSink::fill_rect(float x, float y, float w, float h, uint32_t rgba)
{
    if (w <= 0.0f || h <= 0.0f) {
        return;
    }
    const int x0 = std::max(0, static_cast<int>(std::floor(x)));
    const int y0 = std::max(0, static_cast<int>(std::floor(y)));
    const int x1 = std::min(static_cast<int>(width_), static_cast<int>(std::ceil(x + w)));
    const int y1 = std::min(static_cast<int>(height_), static_cast<int>(std::ceil(y + h)));
    const uint32_t rgb = (rgba >> 8) & 0xFFFFFFu;
    const uint8_t alpha = static_cast<uint8_t>(rgba & 0xFFu);
    for (int py = y0; py < y1; ++py) {
        for (int px = x0; px < x1; ++px) {
            blend_pixel(static_cast<uint32_t>(px), static_cast<uint32_t>(py), rgb, alpha);
        }
    }
}

TextureId SoftwareQuadSink::create_alpha_texture(uint32_t width, uint32_t height,
                                                 const uint8_t* alpha)
{
    if (width == 0 || height == 0 || !alpha) {
        return kInvalidTexture;
    }
    Texture tex;
    tex.width = width;
    tex.height = height;
    tex.alpha.assign(alpha, alpha + static_cast<std::size_t>(width) * height);
    tex.alive = true;
    textures_.push_back(std::move(tex));
    return static_cast<TextureId>(textures_.size());  // TextureId is 1-based
}

void SoftwareQuadSink::update_alpha_texture(TextureId id, uint32_t width, uint32_t height,
                                            const uint8_t* alpha)
{
    if (id == kInvalidTexture || id > textures_.size() || !alpha) {
        return;
    }
    Texture& tex = textures_[id - 1];
    if (!tex.alive) {
        return;
    }
    if (tex.width != width || tex.height != height) {
        tex.width = width;
        tex.height = height;
    }
    tex.alpha.assign(alpha, alpha + static_cast<std::size_t>(width) * height);
}

TextureId SoftwareQuadSink::create_rgba_texture(uint32_t width, uint32_t height,
                                                const uint8_t* rgba)
{
    if (width == 0 || height == 0 || !rgba) {
        return kInvalidTexture;
    }
    Texture tex;
    tex.width = width;
    tex.height = height;
    tex.rgba = true;
    tex.pixels.assign(rgba, rgba + static_cast<std::size_t>(width) * height * 4u);
    tex.alive = true;
    textures_.push_back(std::move(tex));
    return static_cast<TextureId>(textures_.size());
}

TextureId SoftwareQuadSink::create_texture(uint32_t width, uint32_t height,
                                           TexturePixelFormat format, const uint8_t* pixels,
                                           std::size_t size)
{
    if (format == TexturePixelFormat::RGBA8) {
        if (pixels == nullptr) {
            return kInvalidTexture;
        }
        return create_rgba_texture(width, height, pixels);
    }
#ifdef DG_UI_HAVE_D04_RENDERER
    if (width == 0 || height == 0 || pixels == nullptr) {
        return kInvalidTexture;
    }
    std::vector<uint8_t> rgba;
    std::string error;
    const auto d04_format =
        static_cast<dg::render::TextureFormat>(static_cast<uint32_t>(format));
    if (!dg::render::decode_texture_rgba8(d04_format, width, height, pixels, size, &rgba,
                                          &error)) {
        return kInvalidTexture;
    }
    return create_rgba_texture(width, height, rgba.data());
#else
    (void)width;
    (void)height;
    (void)format;
    (void)pixels;
    (void)size;
    return kInvalidTexture;
#endif
}

void SoftwareQuadSink::update_rgba_texture(TextureId id, uint32_t width, uint32_t height,
                                           const uint8_t* rgba)
{
    if (id == kInvalidTexture || id > textures_.size() || !rgba) {
        return;
    }
    Texture& tex = textures_[id - 1];
    if (!tex.alive || !tex.rgba) {
        return;
    }
    tex.width = width;
    tex.height = height;
    tex.pixels.assign(rgba, rgba + static_cast<std::size_t>(width) * height * 4u);
}

void SoftwareQuadSink::destroy_texture(TextureId id)
{
    if (id == kInvalidTexture || id > textures_.size()) {
        return;
    }
    Texture& tex = textures_[id - 1];
    tex.alive = false;
    tex.alpha.clear();
    tex.pixels.clear();
}

uint32_t SoftwareQuadSink::live_textures() const
{
    uint32_t count = 0;
    for (const Texture& tex : textures_) {
        if (tex.alive) {
            ++count;
        }
    }
    return count;
}

void SoftwareQuadSink::draw_textured_quad(const TextQuad& quad)
{
    ++draw_calls_;
    if (quad.texture == kInvalidTexture || quad.texture > textures_.size()) {
        return;
    }
    const Texture& tex = textures_[quad.texture - 1];
    if (!tex.alive || tex.width == 0 || tex.height == 0) {
        return;
    }
    if (!(quad.w > 0.0f) || !(quad.h > 0.0f)) {
        return;
    }
    if (tex.rgba) {
        draw_rgba_quad(tex, quad);
        return;
    }
    const int bx0 = std::max(0, static_cast<int>(std::floor(quad.x)));
    const int by0 = std::max(0, static_cast<int>(std::floor(quad.y)));
    const int bx1 = std::min(static_cast<int>(width_),
                             static_cast<int>(std::ceil(quad.x + quad.w)));
    const int by1 = std::min(static_cast<int>(height_),
                             static_cast<int>(std::ceil(quad.y + quad.h)));
    const uint32_t rgb = (quad.rgba >> 8) & 0xFFFFFFu;
    const uint32_t tint_a = quad.rgba & 0xFFu;
    const float u_span = quad.u1 - quad.u0;
    const float v_span = quad.v1 - quad.v0;
    for (int py = by0; py < by1; ++py) {
        const float fy = (static_cast<float>(py) + 0.5f - quad.y) / quad.h;
        if (fy < 0.0f || fy >= 1.0f) {
            continue;
        }
        const float v = quad.v0 + fy * v_span;
        int ty = static_cast<int>(std::floor(v * static_cast<float>(tex.height)));
        ty = std::clamp(ty, 0, static_cast<int>(tex.height) - 1);
        for (int px = bx0; px < bx1; ++px) {
            const float fx = (static_cast<float>(px) + 0.5f - quad.x) / quad.w;
            if (fx < 0.0f || fx >= 1.0f) {
                continue;
            }
            const float u = quad.u0 + fx * u_span;
            int tx = static_cast<int>(std::floor(u * static_cast<float>(tex.width)));
            tx = std::clamp(tx, 0, static_cast<int>(tex.width) - 1);
            const uint32_t coverage = tex.alpha[static_cast<std::size_t>(ty) * tex.width + tx];
            const uint32_t alpha = (coverage * tint_a + 127u) / 255u;
            if (alpha == 0) {
                continue;
            }
            blend_pixel(static_cast<uint32_t>(px), static_cast<uint32_t>(py), rgb,
                        static_cast<uint8_t>(alpha));
        }
    }
}

void SoftwareQuadSink::draw_textured_quad_corners(const TexturedQuadCorners& quad)
{
    ++draw_calls_;
    if (quad.texture == kInvalidTexture || quad.texture > textures_.size()) {
        return;
    }
    const Texture& tex = textures_[quad.texture - 1];
    if (!tex.alive || tex.width == 0 || tex.height == 0) {
        return;
    }
    draw_affine_quad(tex, quad);
}

void SoftwareQuadSink::draw_affine_quad(const Texture& tex, const TexturedQuadCorners& q)
{
    const float ax = q.x[1] - q.x[0];
    const float ay = q.y[1] - q.y[0];
    const float bx = q.x[3] - q.x[0];
    const float by = q.y[3] - q.y[0];
    const float det = ax * by - ay * bx;
    if (std::fabs(det) <= 1e-8f) {
        return;
    }
    const float inv_det = 1.0f / det;
    float min_x = q.x[0], max_x = q.x[0];
    float min_y = q.y[0], max_y = q.y[0];
    for (int i = 1; i < 4; ++i) {
        min_x = std::min(min_x, q.x[i]);
        max_x = std::max(max_x, q.x[i]);
        min_y = std::min(min_y, q.y[i]);
        max_y = std::max(max_y, q.y[i]);
    }
    const int px0 = std::max(0, static_cast<int>(std::floor(min_x)));
    const int py0 = std::max(0, static_cast<int>(std::floor(min_y)));
    const int px1 = std::min(static_cast<int>(width_), static_cast<int>(std::ceil(max_x)));
    const int py1 = std::min(static_cast<int>(height_), static_cast<int>(std::ceil(max_y)));
    const uint32_t tr = (q.rgba >> 24) & 0xFFu;
    const uint32_t tg = (q.rgba >> 16) & 0xFFu;
    const uint32_t tb = (q.rgba >> 8) & 0xFFu;
    const uint32_t ta = q.rgba & 0xFFu;
    const float du_s = q.u[1] - q.u[0];
    const float dv_s = q.v[1] - q.v[0];
    const float du_t = q.u[3] - q.u[0];
    const float dv_t = q.v[3] - q.v[0];
    const float tw = static_cast<float>(tex.width);
    const float th = static_cast<float>(tex.height);
    const auto fetch = [&](int x, int y, int c) -> uint32_t {
        x = std::clamp(x, 0, static_cast<int>(tex.width) - 1);
        y = std::clamp(y, 0, static_cast<int>(tex.height) - 1);
        return tex.rgba ? tex.pixels[(static_cast<std::size_t>(y) * tex.width + x) * 4u + c]
                        : (tex.alpha[static_cast<std::size_t>(y) * tex.width + x] *
                           (c == 3 ? 1u : 0u)) +
                              (c == 3 ? 0u : 255u);
    };
    for (int py = py0; py < py1; ++py) {
        const float fy = static_cast<float>(py) + 0.5f - q.y[0];
        for (int px = px0; px < px1; ++px) {
            const float fx = static_cast<float>(px) + 0.5f - q.x[0];
            const float s = (fx * by - fy * bx) * inv_det;
            float t = (ax * fy - ay * fx) * inv_det;
            if (s < 0.0f || s >= 1.0f) {
                continue;
            }
            // Normalize the half-open interval consistently for mirrored quads.
            if (t < 0.0f || t >= 1.0f) {
                if (t < -1e-5f || t > 1.0f + 1e-5f) {
                    continue;
                }
                t = std::clamp(t, 0.0f, 1.0f - 1e-6f);
            }
            const float u = q.u[0] + s * du_s + t * du_t;
            const float v = q.v[0] + s * dv_s + t * dv_t;
            uint32_t c[4] = {0, 0, 0, 255};
            if (tex.rgba) {
                // Bilinear with clamp-to-edge, matching draw_rgba_quad.
                const float sx = u * tw - 0.5f;
                const float sy = v * th - 0.5f;
                const int x0 = static_cast<int>(std::floor(sx));
                const int y0 = static_cast<int>(std::floor(sy));
                const float wx = sx - static_cast<float>(x0);
                const float wy = sy - static_cast<float>(y0);
                for (int ch = 0; ch < 4; ++ch) {
                    const float top = static_cast<float>(fetch(x0, y0, ch)) * (1.0f - wx) +
                                      static_cast<float>(fetch(x0 + 1, y0, ch)) * wx;
                    const float bot = static_cast<float>(fetch(x0, y0 + 1, ch)) * (1.0f - wx) +
                                      static_cast<float>(fetch(x0 + 1, y0 + 1, ch)) * wx;
                    const float sample = top * (1.0f - wy) + bot * wy;
                    c[ch] = static_cast<uint32_t>(std::clamp(sample + 0.5f, 0.0f, 255.0f));
                }
            } else {
                const int tx = std::clamp(static_cast<int>(std::floor(u * tw)), 0,
                                          static_cast<int>(tex.width) - 1);
                const int ty = std::clamp(static_cast<int>(std::floor(v * th)), 0,
                                          static_cast<int>(tex.height) - 1);
                c[3] = tex.alpha[static_cast<std::size_t>(ty) * tex.width + tx];
            }
            const uint32_t r = (c[0] * tr + 127u) / 255u;
            const uint32_t g = (c[1] * tg + 127u) / 255u;
            const uint32_t b = (c[2] * tb + 127u) / 255u;
            const uint32_t a = (c[3] * ta + 127u) / 255u;
            if (a == 0) {
                continue;
            }
            blend_rgba_pixel(static_cast<uint32_t>(px), static_cast<uint32_t>(py),
                             static_cast<uint8_t>(r), static_cast<uint8_t>(g),
                             static_cast<uint8_t>(b), static_cast<uint8_t>(a));
        }
    }
}

bool SoftwareQuadSink::write_ppm(const std::string& path) const
{
    std::ofstream out(path, std::ios::binary | std::ios::trunc);
    if (!out) {
        return false;
    }
    out << "P6\n" << width_ << " " << height_ << "\n255\n";
    std::vector<uint8_t> rgb(static_cast<std::size_t>(width_) * height_ * 3u);
    for (std::size_t i = 0, j = 0; i < pixels_.size(); i += 4, j += 3) {
        rgb[j + 0] = pixels_[i + 0];
        rgb[j + 1] = pixels_[i + 1];
        rgb[j + 2] = pixels_[i + 2];
    }
    out.write(reinterpret_cast<const char*>(rgb.data()),
              static_cast<std::streamsize>(rgb.size()));
    return out.good();
}

uint64_t SoftwareQuadSink::fnv1a64(const uint8_t* data, std::size_t size)
{
    uint64_t hash = 0xCBF29CE484222325ull;
    for (std::size_t i = 0; i < size; ++i) {
        hash ^= data[i];
        hash *= 0x100000001B3ull;
    }
    return hash;
}

uint64_t SoftwareQuadSink::fnv1a64() const
{
    return fnv1a64(pixels_.data(), pixels_.size());
}

}  // namespace dg::ui
