#include "render/image_io.h"

#include <algorithm>
#include <array>
#include <cctype>
#include <cstring>
#include <fstream>
#include <limits>

#include "render/backend.h"

namespace dg::render {
namespace {

std::uint32_t crc32_update(std::uint32_t crc, const std::uint8_t* data, std::size_t size) {
  static const std::array<std::uint32_t, 256> table = [] {
    std::array<std::uint32_t, 256> t{};
    for (std::uint32_t n = 0; n < 256; ++n) {
      std::uint32_t c = n;
      for (int k = 0; k < 8; ++k) {
        c = (c & 1u) != 0u ? (0xEDB88320u ^ (c >> 1)) : (c >> 1);
      }
      t[n] = c;
    }
    return t;
  }();

  std::uint32_t c = crc ^ 0xFFFFFFFFu;
  for (std::size_t i = 0; i < size; ++i) {
    c = table[(c ^ data[i]) & 0xFFu] ^ (c >> 8);
  }
  return c ^ 0xFFFFFFFFu;
}

std::uint32_t adler32_compute(const std::uint8_t* data, std::size_t size) {
  constexpr std::uint32_t kMod = 65521u;
  std::uint32_t a = 1;
  std::uint32_t b = 0;
  for (std::size_t i = 0; i < size; ++i) {
    a += data[i];
    if (a >= kMod) {
      a -= kMod;
    }
    b += a;
    if (b >= kMod) {
      b -= kMod;
    }
  }
  return (b << 16) | a;
}

void push_u32_be(std::vector<std::uint8_t>& out, std::uint32_t value) {
  out.push_back(static_cast<std::uint8_t>((value >> 24) & 0xFFu));
  out.push_back(static_cast<std::uint8_t>((value >> 16) & 0xFFu));
  out.push_back(static_cast<std::uint8_t>((value >> 8) & 0xFFu));
  out.push_back(static_cast<std::uint8_t>(value & 0xFFu));
}

void push_u16_le(std::vector<std::uint8_t>& out, std::uint16_t value) {
  out.push_back(static_cast<std::uint8_t>(value & 0xFFu));
  out.push_back(static_cast<std::uint8_t>((value >> 8) & 0xFFu));
}

void append_png_chunk(std::vector<std::uint8_t>& out, const char type[4],
                      const std::vector<std::uint8_t>& data) {
  push_u32_be(out, static_cast<std::uint32_t>(data.size()));
  const std::size_t crc_start = out.size();
  out.insert(out.end(), type, type + 4);
  out.insert(out.end(), data.begin(), data.end());
  const std::uint32_t crc = crc32_update(0, out.data() + crc_start, out.size() - crc_start);
  push_u32_be(out, crc);
}

bool format_buffer_valid(const std::uint8_t* rgba, std::uint32_t width, std::uint32_t height,
                         std::string* error) {
  if (rgba == nullptr) {
    set_error(error, "image data pointer is null");
    return false;
  }
  const std::uint64_t expected =
      static_cast<std::uint64_t>(width) * static_cast<std::uint64_t>(height) * 4ull;
  if (width == 0 || height == 0 || expected > static_cast<std::uint64_t>(
                                                 std::numeric_limits<std::size_t>::max())) {
    set_error(error, "invalid image dimensions for screenshot encoding");
    return false;
  }
  return true;
}

}  // namespace

std::vector<std::uint8_t> encode_ppm(const std::uint8_t* rgba, std::uint32_t width,
                                     std::uint32_t height) {
  std::vector<std::uint8_t> out;
  if (rgba == nullptr || width == 0 || height == 0) {
    return out;
  }
  const std::string header =
      "P6\n" + std::to_string(width) + " " + std::to_string(height) + "\n255\n";
  out.reserve(header.size() + static_cast<std::size_t>(width) * height * 3u);
  out.insert(out.end(), header.begin(), header.end());
  for (std::uint64_t i = 0; i < static_cast<std::uint64_t>(width) * height; ++i) {
    const std::uint8_t* p = rgba + i * 4u;
    out.push_back(p[0]);
    out.push_back(p[1]);
    out.push_back(p[2]);
  }
  return out;
}

std::vector<std::uint8_t> encode_png(const std::uint8_t* rgba, std::uint32_t width,
                                     std::uint32_t height) {
  std::vector<std::uint8_t> out;
  if (rgba == nullptr || width == 0 || height == 0) {
    return out;
  }

  // Raw PNG scanlines: one filter byte (0 = None) followed by RGBA row bytes.
  const std::size_t row_bytes = static_cast<std::size_t>(width) * 4u;
  std::vector<std::uint8_t> raw;
  raw.reserve(static_cast<std::size_t>(height) * (row_bytes + 1u));
  for (std::uint32_t y = 0; y < height; ++y) {
    raw.push_back(0u);
    const std::uint8_t* row = rgba + static_cast<std::size_t>(y) * row_bytes;
    raw.insert(raw.end(), row, row + row_bytes);
  }

  // zlib stream: 0x78 0x01 header, stored deflate blocks, big-endian Adler-32.
  std::vector<std::uint8_t> zlib;
  zlib.reserve(raw.size() + raw.size() / 65535u * 5u + 16u);
  zlib.push_back(0x78u);
  zlib.push_back(0x01u);
  std::size_t offset = 0;
  while (offset < raw.size()) {
    const std::size_t block = std::min<std::size_t>(65535u, raw.size() - offset);
    const bool final_block = (offset + block) == raw.size();
    zlib.push_back(final_block ? 0x01u : 0x00u);
    push_u16_le(zlib, static_cast<std::uint16_t>(block));
    push_u16_le(zlib, static_cast<std::uint16_t>(~static_cast<std::uint16_t>(block)));
    zlib.insert(zlib.end(), raw.begin() + static_cast<std::ptrdiff_t>(offset),
                raw.begin() + static_cast<std::ptrdiff_t>(offset + block));
    offset += block;
  }
  push_u32_be(zlib, adler32_compute(raw.data(), raw.size()));

  static const std::uint8_t kSignature[8] = {0x89, 0x50, 0x4E, 0x47,
                                             0x0D, 0x0A, 0x1A, 0x0A};
  out.insert(out.end(), kSignature, kSignature + 8);

  std::vector<std::uint8_t> ihdr;
  ihdr.reserve(13);
  push_u32_be(ihdr, width);
  push_u32_be(ihdr, height);
  ihdr.push_back(8u);  // bit depth
  ihdr.push_back(6u);  // color type: RGBA
  ihdr.push_back(0u);  // compression: deflate
  ihdr.push_back(0u);  // filter method: adaptive
  ihdr.push_back(0u);  // interlace: none
  append_png_chunk(out, "IHDR", ihdr);
  append_png_chunk(out, "IDAT", zlib);
  append_png_chunk(out, "IEND", {});
  return out;
}

ImageFormat detect_image_format(const std::string& path) {
  const std::size_t dot = path.find_last_of('.');
  const std::size_t slash = path.find_last_of("/\\");
  if (dot == std::string::npos || (slash != std::string::npos && dot < slash)) {
    return ImageFormat::Auto;
  }
  std::string ext = path.substr(dot + 1);
  std::transform(ext.begin(), ext.end(), ext.begin(),
                 [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
  if (ext == "ppm") {
    return ImageFormat::Ppm;
  }
  if (ext == "png") {
    return ImageFormat::Png;
  }
  return ImageFormat::Auto;
}

bool write_screenshot(const std::string& path, const std::uint8_t* rgba, std::size_t rgba_size,
                      std::uint32_t width, std::uint32_t height, ImageFormat format,
                      std::string* error) {
  if (!format_buffer_valid(rgba, width, height, error)) {
    return false;
  }
  const std::size_t expected_size = static_cast<std::size_t>(width) * height * 4u;
  if (rgba_size != expected_size) {
    set_error(error, "RGBA buffer size does not match width*height*4");
    return false;
  }
  ImageFormat resolved = format;
  if (resolved == ImageFormat::Auto) {
    resolved = detect_image_format(path);
  }
  if (resolved == ImageFormat::Auto) {
    set_error(error, "cannot determine screenshot format from path '" + path +
                         "' (use .ppm or .png or pass an explicit ImageFormat)");
    return false;
  }

  std::vector<std::uint8_t> bytes =
      resolved == ImageFormat::Ppm ? encode_ppm(rgba, width, height)
                                   : encode_png(rgba, width, height);
  if (bytes.empty()) {
    set_error(error, "screenshot encoding produced no data");
    return false;
  }

  std::ofstream file(path, std::ios::binary | std::ios::trunc);
  if (!file) {
    set_error(error, "failed to open screenshot path for writing: " + path);
    return false;
  }
  file.write(reinterpret_cast<const char*>(bytes.data()),
             static_cast<std::streamsize>(bytes.size()));
  file.close();
  if (!file) {
    set_error(error, "failed while writing screenshot path: " + path);
    return false;
  }
  return true;
}

}  // namespace dg::render
