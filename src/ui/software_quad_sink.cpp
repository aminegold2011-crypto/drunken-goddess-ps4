#include "ui/software_quad_sink.h"

#include <algorithm>
#include <cmath>
#include <fstream>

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
    const std::size_t bytes = static_cast<std::size_t>(width) * height * 4u;
    tex.rgba.assign(rgba, rgba + bytes);
    tex.is_rgba = true;
    tex.alive = true;
    textures_.push_back(std::move(tex));
    return static_cast<TextureId>(textures_.size());  // TextureId is 1-based
}

void SoftwareQuadSink::update_rgba_texture(TextureId id, uint32_t width, uint32_t height,
                                           const uint8_t* rgba)
{
    if (id == kInvalidTexture || id > textures_.size() || !rgba) {
        return;
    }
    Texture& tex = textures_[id - 1];
    if (!tex.alive || !tex.is_rgba) {
        return;
    }
    tex.width = width;
    tex.height = height;
    const std::size_t bytes = static_cast<std::size_t>(width) * height * 4u;
    tex.rgba.assign(rgba, rgba + bytes);
}

void SoftwareQuadSink::destroy_texture(TextureId id)
{
    if (id == kInvalidTexture || id > textures_.size()) {
        return;
    }
    Texture& tex = textures_[id - 1];
    tex.alive = false;
    tex.is_rgba = false;
    tex.alpha.clear();
    tex.rgba.clear();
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

void SoftwareQuadSink::draw_rgba_quad(const TextQuad& quad, const Texture& tex)
{
    const int bx0 = std::max(0, static_cast<int>(std::floor(quad.x)));
    const int by0 = std::max(0, static_cast<int>(std::floor(quad.y)));
    const int bx1 = std::min(static_cast<int>(width_),
                             static_cast<int>(std::ceil(quad.x + quad.w)));
    const int by1 = std::min(static_cast<int>(height_),
                             static_cast<int>(std::ceil(quad.y + quad.h)));
    const int tw = static_cast<int>(tex.width);
    const int th = static_cast<int>(tex.height);
    const float tr = static_cast<float>((quad.rgba >> 24) & 0xFFu) / 255.0f;
    const float tg = static_cast<float>((quad.rgba >> 16) & 0xFFu) / 255.0f;
    const float tb = static_cast<float>((quad.rgba >> 8) & 0xFFu) / 255.0f;
    const float ta = static_cast<float>(quad.rgba & 0xFFu) / 255.0f;
    const float u_span = quad.u1 - quad.u0;
    const float v_span = quad.v1 - quad.v0;
    for (int py = by0; py < by1; ++py) {
        const float fy = (static_cast<float>(py) + 0.5f - quad.y) / quad.h;
        if (fy < 0.0f || fy >= 1.0f) {
            continue;
        }
        const float v = quad.v0 + fy * v_span;
        const float sy = v * static_cast<float>(th) - 0.5f;
        const int y0 = static_cast<int>(std::floor(sy));
        const float wy = sy - static_cast<float>(y0);
        const int y0c = std::clamp(y0, 0, th - 1);
        const int y1c = std::clamp(y0 + 1, 0, th - 1);
        const uint8_t* row0 = &tex.rgba[static_cast<std::size_t>(y0c) * tw * 4u];
        const uint8_t* row1 = &tex.rgba[static_cast<std::size_t>(y1c) * tw * 4u];
        for (int px = bx0; px < bx1; ++px) {
            const float fx = (static_cast<float>(px) + 0.5f - quad.x) / quad.w;
            if (fx < 0.0f || fx >= 1.0f) {
                continue;
            }
            const float u = quad.u0 + fx * u_span;
            const float sx = u * static_cast<float>(tw) - 0.5f;
            const int x0 = static_cast<int>(std::floor(sx));
            const float wx = sx - static_cast<float>(x0);
            const int x0c = std::clamp(x0, 0, tw - 1);
            const int x1c = std::clamp(x0 + 1, 0, tw - 1);
            const uint8_t* p00 = row0 + x0c * 4;
            const uint8_t* p10 = row0 + x1c * 4;
            const uint8_t* p01 = row1 + x0c * 4;
            const uint8_t* p11 = row1 + x1c * 4;
            const float w00 = (1.0f - wx) * (1.0f - wy);
            const float w10 = wx * (1.0f - wy);
            const float w01 = (1.0f - wx) * wy;
            const float w11 = wx * wy;
            const auto sample = [](const uint8_t* p, float weight, float* pr, float* pg,
                                   float* pb, float* pa) {
                const float a = static_cast<float>(p[3]) / 255.0f;
                *pr += weight * (static_cast<float>(p[0]) / 255.0f) * a;
                *pg += weight * (static_cast<float>(p[1]) / 255.0f) * a;
                *pb += weight * (static_cast<float>(p[2]) / 255.0f) * a;
                *pa += weight * a;
            };
            // Bilinear interpolation in premultiplied-alpha space avoids dark
            // fringes around transparent texture edges.
            float pr = 0.0f, pg = 0.0f, pb = 0.0f, pa = 0.0f;
            sample(p00, w00, &pr, &pg, &pb, &pa);
            sample(p10, w10, &pr, &pg, &pb, &pa);
            sample(p01, w01, &pr, &pg, &pb, &pa);
            sample(p11, w11, &pr, &pg, &pb, &pa);
            if (pa <= 0.0f) {
                continue;
            }
            const float inv_a = 1.0f / pa;
            const float sr = pr * inv_a * tr;
            const float sg = pg * inv_a * tg;
            const float sb = pb * inv_a * tb;
            const float sa = pa * ta;
            const auto to_byte = [](float x) -> uint32_t {
                const float c = x < 0.0f ? 0.0f : (x > 1.0f ? 1.0f : x);
                return static_cast<uint32_t>(std::lround(c * 255.0f));
            };
            const uint8_t alpha = static_cast<uint8_t>(to_byte(sa));
            if (alpha == 0) {
                continue;
            }
            const uint32_t rgb = (to_byte(sr) << 16) | (to_byte(sg) << 8) | to_byte(sb);
            blend_pixel(static_cast<uint32_t>(px), static_cast<uint32_t>(py), rgb, alpha);
        }
    }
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
    if (tex.is_rgba) {
        draw_rgba_quad(quad, tex);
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
