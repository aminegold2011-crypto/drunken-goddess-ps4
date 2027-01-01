// Dependency-free screenshot encoders (PPM P6 and minimal RGBA8 PNG).
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

#include "render/renderer.h"

namespace dg::render {

// Binary PPM P6: "P6\n<w> <h>\n255\n" followed by RGB8 rows (alpha dropped).
std::vector<std::uint8_t> encode_ppm(const std::uint8_t* rgba, std::uint32_t width,
                                     std::uint32_t height);

// PNG: 8-bit RGBA (color type 6), filter type 0 on every row, zlib stream with
// stored (uncompressed) deflate blocks and correct CRC32/Adler32 checksums.
// Output is byte-for-byte deterministic for a given RGBA input.
std::vector<std::uint8_t> encode_png(const std::uint8_t* rgba, std::uint32_t width,
                                     std::uint32_t height);

// Case-insensitive extension detection for .ppm / .png. Returns ImageFormat::Auto
// when the extension is absent or unsupported.
ImageFormat detect_image_format(const std::string& path);

// Encodes rgba (expected_size = width*height*4) and writes it to path. When
// format is Auto, the format is selected from the path extension.
bool write_screenshot(const std::string& path, const std::uint8_t* rgba, std::size_t rgba_size,
                      std::uint32_t width, std::uint32_t height, ImageFormat format,
                      std::string* error);

}  // namespace dg::render
