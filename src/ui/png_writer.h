// Deterministic host PNG writer for the p69 UI harness.
//
// Writes 8-bit RGBA PNG files (colour type 6, filter 0, zlib stored deflate
// blocks) without any external dependency. The byte stream depends only on
// the input pixels, width and height, so repeated runs are byte-identical.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

namespace dg::ui {

bool encode_png_rgba(const uint8_t* rgba, uint32_t width, uint32_t height,
                     std::vector<uint8_t>* out, std::string* error = nullptr);

bool write_png_rgba(const std::string& path, const uint8_t* rgba, uint32_t width,
                    uint32_t height, std::string* error = nullptr);

std::uint32_t png_crc32(const std::uint8_t* data, std::size_t size);
std::uint32_t png_adler32(const std::uint8_t* data, std::size_t size);

}  // namespace dg::ui
