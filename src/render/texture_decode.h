// Texture storage sizing and CPU decode helpers for dg::render.
//
// dg::render::TextureFormat covers the converted-asset formats used by the
// wave-5 real UI/3D renderers:
//   * RGBA8 / RGB8         linear 8-bit texels (legacy formats)
//   * BGRA8 / R8           linear 8-bit texels (converted bundle textures)
//   * BC1 / BC3 / BC7      block-compressed (4x4 blocks, tight layout)
//
// On PS4 GNM the compressed formats are uploaded to the GPU without CPU decode
// (see ps4/ps4_gnm_backend.cpp). Host backends (software) and tests decode
// BCn / BGRA8 / R8 to straight-alpha RGBA8 using the Unlicense bcdec decoder
// (third_party/bcdec/bcdec.h) so frames match the GNM sampling path.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

#include "render/renderer.h"

namespace dg::render {

// Tightly packed byte size of width x height texels in `format`. Returns 0 for
// invalid dimensions or an unknown format value.
std::uint64_t texture_storage_size(std::uint32_t width, std::uint32_t height,
                                   TextureFormat format);

// True when `format` is one of the defined TextureFormat values.
bool is_supported_texture_format(TextureFormat format);

// Parses converted-bundle/manifest format names ("rgba8", "rgb8", "bgra8",
// "r8", "bc1", "bc3", "bc7"; dxt1/dxt5 aliases accepted). Returns false for
// unknown names.
bool parse_texture_format(std::string_view name, TextureFormat* out);

// Decodes tightly packed texels/blocks in `format` into straight-alpha RGBA8
// (`width * height * 4` bytes, top-row-first). RGBA8 is copied verbatim, RGB8
// expands with alpha 255, BGRA8 swaps R/B, R8 expands to (255,255,255,r),
// BC1/BC3/BC7 decode 4x4 blocks with bcdec (partial right/bottom blocks are
// cropped). On failure returns false, fills `error` and leaves `rgba_out`
// unchanged.
bool decode_texture_rgba8(TextureFormat format, std::uint32_t width, std::uint32_t height,
                          const std::uint8_t* data, std::size_t size,
                          std::vector<std::uint8_t>* rgba_out, std::string* error = nullptr);

}  // namespace dg::render
