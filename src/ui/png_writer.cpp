#include "ui/png_writer.h"

#include <algorithm>
#include <cstddef>
#include <fstream>

namespace dg::ui {

namespace {

void put_be32(std::vector<uint8_t>& out, uint32_t v)
{
    out.push_back(static_cast<uint8_t>((v >> 24) & 0xFFu));
    out.push_back(static_cast<uint8_t>((v >> 16) & 0xFFu));
    out.push_back(static_cast<uint8_t>((v >> 8) & 0xFFu));
    out.push_back(static_cast<uint8_t>(v & 0xFFu));
}

void put_le16(std::vector<uint8_t>& out, uint32_t v)
{
    out.push_back(static_cast<uint8_t>(v & 0xFFu));
    out.push_back(static_cast<uint8_t>((v >> 8) & 0xFFu));
}

void append_chunk(std::vector<uint8_t>& out, const char type[4], const uint8_t* data,
                  std::size_t size)
{
    put_be32(out, static_cast<uint32_t>(size));
    const std::size_t start = out.size();
    out.insert(out.end(), type, type + 4);
    if (size != 0) {
        out.insert(out.end(), data, data + size);
    }
    const uint32_t crc = png_crc32(out.data() + start, 4 + size);
    put_be32(out, crc);
}

}  // namespace

std::uint32_t png_crc32(const std::uint8_t* data, std::size_t size)
{
    uint32_t crc = 0xFFFFFFFFu;
    for (std::size_t i = 0; i < size; ++i) {
        crc ^= data[i];
        for (int bit = 0; bit < 8; ++bit) {
            const uint32_t mask = (crc & 1u) ? 0xEDB88320u : 0u;
            crc = (crc >> 1) ^ mask;
        }
    }
    return crc ^ 0xFFFFFFFFu;
}

std::uint32_t png_adler32(const std::uint8_t* data, std::size_t size)
{
    uint32_t a = 1;
    uint32_t b = 0;
    constexpr uint32_t kMod = 65521u;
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

bool encode_png_rgba(const uint8_t* rgba, uint32_t width, uint32_t height,
                     std::vector<uint8_t>* out, std::string* error)
{
    if (!out) {
        if (error) {
            *error = "encode_png_rgba: null output buffer";
        }
        return false;
    }
    if (width == 0 || height == 0 || !rgba) {
        if (error) {
            *error = "encode_png_rgba: empty image";
        }
        return false;
    }
    const std::size_t row_bytes = static_cast<std::size_t>(width) * 4u;
    const std::size_t raw_size = (row_bytes + 1u) * static_cast<std::size_t>(height);
    if (raw_size > 0x7FFFFFFFu) {
        if (error) {
            *error = "encode_png_rgba: image too large";
        }
        return false;
    }

    // Raw scanlines with filter type 0 (None) on every row.
    std::vector<uint8_t> raw;
    raw.reserve(raw_size);
    for (uint32_t y = 0; y < height; ++y) {
        raw.push_back(0);
        const uint8_t* row = rgba + static_cast<std::size_t>(y) * row_bytes;
        raw.insert(raw.end(), row, row + row_bytes);
    }

    // zlib stream with stored deflate blocks (deterministic, no compressor).
    std::vector<uint8_t> zlib;
    zlib.reserve(raw.size() + raw.size() / 65535u * 5u + 16u);
    zlib.push_back(0x78);
    zlib.push_back(0x01);
    std::size_t offset = 0;
    while (offset < raw.size()) {
        const std::size_t chunk = std::min<std::size_t>(65535u, raw.size() - offset);
        const bool final_block = (offset + chunk == raw.size());
        zlib.push_back(final_block ? 0x01 : 0x00);
        put_le16(zlib, static_cast<uint32_t>(chunk));
        put_le16(zlib, static_cast<uint32_t>(~chunk) & 0xFFFFu);
        zlib.insert(zlib.end(), raw.begin() + static_cast<std::ptrdiff_t>(offset),
                    raw.begin() + static_cast<std::ptrdiff_t>(offset + chunk));
        offset += chunk;
    }
    const uint32_t adler = png_adler32(raw.data(), raw.size());
    put_be32(zlib, adler);

    std::vector<uint8_t> png;
    png.reserve(zlib.size() + 128u);
    static const uint8_t kSignature[8] = {0x89, 0x50, 0x4E, 0x47,
                                          0x0D, 0x0A, 0x1A, 0x0A};
    png.insert(png.end(), kSignature, kSignature + 8);

    uint8_t ihdr[13];
    ihdr[0] = static_cast<uint8_t>((width >> 24) & 0xFFu);
    ihdr[1] = static_cast<uint8_t>((width >> 16) & 0xFFu);
    ihdr[2] = static_cast<uint8_t>((width >> 8) & 0xFFu);
    ihdr[3] = static_cast<uint8_t>(width & 0xFFu);
    ihdr[4] = static_cast<uint8_t>((height >> 24) & 0xFFu);
    ihdr[5] = static_cast<uint8_t>((height >> 16) & 0xFFu);
    ihdr[6] = static_cast<uint8_t>((height >> 8) & 0xFFu);
    ihdr[7] = static_cast<uint8_t>(height & 0xFFu);
    ihdr[8] = 8;   // bit depth
    ihdr[9] = 6;   // colour type RGBA
    ihdr[10] = 0;  // compression method
    ihdr[11] = 0;  // filter method
    ihdr[12] = 0;  // no interlace
    append_chunk(png, "IHDR", ihdr, sizeof(ihdr));

    // Split IDAT into <=1 MiB chunks for conventional decoders.
    constexpr std::size_t kIdatMax = 1u << 20;
    std::size_t zpos = 0;
    while (zpos < zlib.size()) {
        const std::size_t part = std::min(kIdatMax, zlib.size() - zpos);
        append_chunk(png, "IDAT", zlib.data() + zpos, part);
        zpos += part;
    }
    append_chunk(png, "IEND", nullptr, 0);

    *out = std::move(png);
    return true;
}

bool write_png_rgba(const std::string& path, const uint8_t* rgba, uint32_t width,
                    uint32_t height, std::string* error)
{
    std::vector<uint8_t> bytes;
    if (!encode_png_rgba(rgba, width, height, &bytes, error)) {
        return false;
    }
    std::ofstream out(path, std::ios::binary | std::ios::trunc);
    if (!out) {
        if (error) {
            *error = "cannot open for writing: " + path;
        }
        return false;
    }
    out.write(reinterpret_cast<const char*>(bytes.data()),
              static_cast<std::streamsize>(bytes.size()));
    if (!out.good()) {
        if (error) {
            *error = "write failed: " + path;
        }
        return false;
    }
    return true;
}

}  // namespace dg::ui
