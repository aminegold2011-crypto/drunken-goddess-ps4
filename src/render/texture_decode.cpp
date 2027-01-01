#include "render/texture_decode.h"

#include <algorithm>
#include <cctype>
#include <cstring>

#define BCDEC_IMPLEMENTATION
#include "bcdec.h"

namespace dg::render {
namespace {

std::string lower_ascii(std::string_view s)
{
    std::string out;
    out.reserve(s.size());
    for (char c : s) {
        out.push_back(static_cast<char>(std::tolower(static_cast<unsigned char>(c))));
    }
    return out;
}

std::uint32_t blocks_for(std::uint32_t n) { return (n + 3u) / 4u; }

template <typename BlockDecodeFn>
void decode_blocks(const std::uint8_t* data, std::uint32_t width, std::uint32_t height,
                   std::uint32_t block_bytes, BlockDecodeFn decode_block,
                   std::vector<std::uint8_t>* rgba)
{
    const std::uint32_t bw = blocks_for(width);
    const std::uint32_t bh = blocks_for(height);
    std::uint8_t block_rgba[16 * 4];
    rgba->assign(static_cast<std::size_t>(width) * height * 4u, 0);
    for (std::uint32_t by = 0; by < bh; ++by) {
        for (std::uint32_t bx = 0; bx < bw; ++bx) {
            const std::uint8_t* src = data + (static_cast<std::size_t>(by) * bw + bx) * block_bytes;
            std::memset(block_rgba, 0, sizeof(block_rgba));
            decode_block(src, block_rgba);
            const std::uint32_t x0 = bx * 4u;
            const std::uint32_t y0 = by * 4u;
            const std::uint32_t copy_w = std::min<std::uint32_t>(4u, width - x0);
            const std::uint32_t copy_h = std::min<std::uint32_t>(4u, height - y0);
            for (std::uint32_t y = 0; y < copy_h; ++y) {
                std::uint8_t* dst = rgba->data() +
                                    (static_cast<std::size_t>(y0 + y) * width + x0) * 4u;
                std::memcpy(dst, block_rgba + y * 16u, static_cast<std::size_t>(copy_w) * 4u);
            }
        }
    }
}

}  // namespace

std::uint64_t texture_storage_size(std::uint32_t width, std::uint32_t height,
                                   TextureFormat format)
{
    if (width == 0 || height == 0) {
        return 0;
    }
    switch (format) {
    case TextureFormat::RGBA8:
    case TextureFormat::BGRA8:
        return static_cast<std::uint64_t>(width) * height * 4u;
    case TextureFormat::RGB8:
        return static_cast<std::uint64_t>(width) * height * 3u;
    case TextureFormat::R8:
        return static_cast<std::uint64_t>(width) * height;
    case TextureFormat::BC1:
        return static_cast<std::uint64_t>(blocks_for(width)) * blocks_for(height) * 8u;
    case TextureFormat::BC3:
    case TextureFormat::BC7:
        return static_cast<std::uint64_t>(blocks_for(width)) * blocks_for(height) * 16u;
    default:
        return 0;
    }
}

bool is_supported_texture_format(TextureFormat format)
{
    switch (format) {
    case TextureFormat::RGBA8:
    case TextureFormat::RGB8:
    case TextureFormat::BGRA8:
    case TextureFormat::R8:
    case TextureFormat::BC1:
    case TextureFormat::BC3:
    case TextureFormat::BC7:
        return true;
    default:
        return false;
    }
}

bool parse_texture_format(std::string_view name, TextureFormat* out)
{
    if (out == nullptr) {
        return false;
    }
    const std::string s = lower_ascii(name);
    if (s == "rgba8" || s == "r8g8b8a8") {
        *out = TextureFormat::RGBA8;
    } else if (s == "rgb8" || s == "r8g8b8") {
        *out = TextureFormat::RGB8;
    } else if (s == "bgra8" || s == "b8g8r8a8") {
        *out = TextureFormat::BGRA8;
    } else if (s == "r8" || s == "g8" || s == "gray8") {
        *out = TextureFormat::R8;
    } else if (s == "bc1" || s == "dxt1" || s == "pf_dxt1") {
        *out = TextureFormat::BC1;
    } else if (s == "bc3" || s == "dxt5" || s == "pf_dxt5") {
        *out = TextureFormat::BC3;
    } else if (s == "bc7" || s == "pf_bc7") {
        *out = TextureFormat::BC7;
    } else {
        return false;
    }
    return true;
}

bool decode_texture_rgba8(TextureFormat format, std::uint32_t width, std::uint32_t height,
                          const std::uint8_t* data, std::size_t size,
                          std::vector<std::uint8_t>* rgba_out, std::string* error)
{
    if (rgba_out == nullptr) {
        if (error) *error = "decode_texture_rgba8: null output";
        return false;
    }
    if (width == 0 || height == 0 || width > kMaxTextureDimension ||
        height > kMaxTextureDimension) {
        if (error) *error = "decode_texture_rgba8: invalid dimensions";
        return false;
    }
    if (!is_supported_texture_format(format)) {
        if (error) *error = "decode_texture_rgba8: unsupported texture format";
        return false;
    }
    const std::uint64_t required = texture_storage_size(width, height, format);
    if (data == nullptr || required == 0 || size < required) {
        if (error) {
            *error = "decode_texture_rgba8: payload too small (" + std::to_string(size) + " < " +
                     std::to_string(required) + ")";
        }
        return false;
    }

    std::vector<std::uint8_t> rgba;
    const std::size_t texels = static_cast<std::size_t>(width) * height;
    switch (format) {
    case TextureFormat::RGBA8:
        rgba.assign(data, data + texels * 4u);
        break;
    case TextureFormat::RGB8:
        rgba.resize(texels * 4u);
        for (std::size_t i = 0; i < texels; ++i) {
            rgba[i * 4u + 0] = data[i * 3u + 0];
            rgba[i * 4u + 1] = data[i * 3u + 1];
            rgba[i * 4u + 2] = data[i * 3u + 2];
            rgba[i * 4u + 3] = 255u;
        }
        break;
    case TextureFormat::BGRA8:
        rgba.resize(texels * 4u);
        for (std::size_t i = 0; i < texels; ++i) {
            rgba[i * 4u + 0] = data[i * 4u + 2];
            rgba[i * 4u + 1] = data[i * 4u + 1];
            rgba[i * 4u + 2] = data[i * 4u + 0];
            rgba[i * 4u + 3] = data[i * 4u + 3];
        }
        break;
    case TextureFormat::R8:
        rgba.resize(texels * 4u);
        for (std::size_t i = 0; i < texels; ++i) {
            rgba[i * 4u + 0] = 255u;
            rgba[i * 4u + 1] = 255u;
            rgba[i * 4u + 2] = 255u;
            rgba[i * 4u + 3] = data[i];
        }
        break;
    case TextureFormat::BC1:
        decode_blocks(data, width, height, 8u,
                      [](const std::uint8_t* src, std::uint8_t* dst) {
                          bcdec_bc1(src, dst, 16);
                      },
                      &rgba);
        break;
    case TextureFormat::BC3:
        decode_blocks(data, width, height, 16u,
                      [](const std::uint8_t* src, std::uint8_t* dst) {
                          bcdec_bc3(src, dst, 16);
                      },
                      &rgba);
        break;
    case TextureFormat::BC7:
        decode_blocks(data, width, height, 16u,
                      [](const std::uint8_t* src, std::uint8_t* dst) {
                          bcdec_bc7(src, dst, 16);
                      },
                      &rgba);
        break;
    default:
        if (error) *error = "decode_texture_rgba8: unsupported texture format";
        return false;
    }
    *rgba_out = std::move(rgba);
    return true;
}

}  // namespace dg::render
