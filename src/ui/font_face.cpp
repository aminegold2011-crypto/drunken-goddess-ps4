#include "ui/font_face.h"

#include <cmath>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <limits>

#define STB_TRUETYPE_IMPLEMENTATION
#include "stb_truetype.h"

namespace dg::ui {

struct FontFace::Impl {
    stbtt_fontinfo info;
    bool initialized = false;
};

FontFace::FontFace() : impl_(std::make_unique<Impl>()) {}

FontFace::~FontFace() = default;

int FontFace::count_faces(const std::vector<uint8_t>& data)
{
    if (data.size() < 12) {
        return 0;
    }
    const int n = stbtt_GetNumberOfFonts(data.data());
    return n > 0 ? n : 0;
}

std::shared_ptr<FontFace> FontFace::from_memory(std::vector<uint8_t> data,
                                                int face_index,
                                                std::string debug_name,
                                                std::string* error)
{
    const auto fail = [&](const std::string& message) -> std::shared_ptr<FontFace> {
        if (error) {
            *error = message;
        }
        return nullptr;
    };
    if (data.size() < 12) {
        return fail("font data too small (" + std::to_string(data.size()) + " bytes)");
    }
    const int n = count_faces(data);
    if (n <= 0) {
        return fail("not a recognized TTF/OTF/TTC buffer");
    }
    if (face_index < 0 || face_index >= n) {
        face_index = 0;
    }
    int offset = stbtt_GetFontOffsetForIndex(data.data(), face_index);
    if (offset < 0) {
        face_index = 0;
        offset = stbtt_GetFontOffsetForIndex(data.data(), 0);
    }
    if (offset < 0) {
        return fail("stbtt_GetFontOffsetForIndex failed");
    }

    std::shared_ptr<FontFace> face(new FontFace());
    face->data_ = std::move(data);
    face->debug_name_ = std::move(debug_name);
    face->face_index_ = face_index;
    face->face_count_ = n;
    if (!stbtt_InitFont(&face->impl_->info, face->data_.data(), offset)) {
        return fail("stbtt_InitFont failed for '" + face->debug_name_ + "'");
    }
    face->impl_->initialized = true;
    if (error) {
        error->clear();
    }
    return face;
}

std::shared_ptr<FontFace> FontFace::from_file(const std::string& path,
                                              int face_index,
                                              std::string* error)
{
    std::ifstream in(path, std::ios::binary | std::ios::ate);
    if (!in) {
        if (error) {
            *error = "cannot open font file: " + path;
        }
        return nullptr;
    }
    const std::streamoff size = in.tellg();
    if (size <= 0) {
        if (error) {
            *error = "empty or unreadable font file: " + path;
        }
        return nullptr;
    }
    if (size > (static_cast<std::streamoff>(1) << 30)) {
        if (error) {
            *error = "font file too large: " + path;
        }
        return nullptr;
    }
    std::vector<uint8_t> bytes(static_cast<std::size_t>(size));
    in.seekg(0, std::ios::beg);
    if (!in.read(reinterpret_cast<char*>(bytes.data()), size)) {
        if (error) {
            *error = "failed reading font file: " + path;
        }
        return nullptr;
    }
    return from_memory(std::move(bytes), face_index, path, error);
}

bool FontFace::has_codepoint(char32_t codepoint) const
{
    if (!impl_->initialized || codepoint > 0x10FFFF) {
        return false;
    }
    return stbtt_FindGlyphIndex(&impl_->info, static_cast<int>(codepoint)) != 0;
}

uint32_t FontFace::glyph_index(char32_t codepoint) const
{
    if (!impl_->initialized || codepoint > 0x10FFFF) {
        return 0;
    }
    return static_cast<uint32_t>(stbtt_FindGlyphIndex(&impl_->info, static_cast<int>(codepoint)));
}

FontMetrics FontFace::metrics(float pixel_size) const
{
    FontMetrics m;
    m.face_index = face_index_;
    if (!impl_->initialized || !(pixel_size > 0.0f)) {
        return m;
    }
    int ascent = 0, descent = 0, line_gap = 0;
    stbtt_GetFontVMetrics(&impl_->info, &ascent, &descent, &line_gap);
    const float scale = stbtt_ScaleForPixelHeight(&impl_->info, pixel_size);
    m.ascent = static_cast<float>(ascent) * scale;
    m.descent = static_cast<float>(descent) * scale;
    m.line_gap = static_cast<float>(line_gap) * scale;
    m.line_height = m.ascent - m.descent + m.line_gap;
    // Read unitsPerEm from the 'head' table (offset 18, uint16 big-endian).
    const std::size_t head_pos = static_cast<std::size_t>(impl_->info.head) + 18;
    if (head_pos + 2 <= data_.size()) {
        m.units_per_em = static_cast<float>((data_[head_pos] << 8) | data_[head_pos + 1]);
    }
    if (!(m.line_height > 0.0f)) {
        m.line_height = pixel_size;
    }
    return m;
}

bool FontFace::rasterize(char32_t codepoint, float pixel_size, RasterGlyph* out) const
{
    if (!out) {
        return false;
    }
    *out = RasterGlyph{};
    if (!impl_->initialized || !(pixel_size > 0.0f) || codepoint > 0x10FFFF) {
        return false;
    }
    const int glyph = stbtt_FindGlyphIndex(&impl_->info, static_cast<int>(codepoint));
    if (glyph == 0) {
        return false;
    }
    return rasterize_glyph(static_cast<uint32_t>(glyph), pixel_size, out);
}

bool FontFace::rasterize_glyph(uint32_t glyph_index, float pixel_size, RasterGlyph* out) const
{
    if (!out) {
        return false;
    }
    *out = RasterGlyph{};
    if (!impl_->initialized || !(pixel_size > 0.0f)) {
        return false;
    }
    if (glyph_index >= static_cast<uint32_t>(impl_->info.numGlyphs)) {
        return false;
    }
    const int glyph = static_cast<int>(glyph_index);
    const float scale = stbtt_ScaleForPixelHeight(&impl_->info, pixel_size);
    int advance = 0, lsb = 0;
    stbtt_GetGlyphHMetrics(&impl_->info, glyph, &advance, &lsb);
    out->glyph_index = static_cast<uint32_t>(glyph);
    out->advance = static_cast<float>(advance) * scale;
    out->lsb = static_cast<float>(lsb) * scale;

    int x0 = 0, y0 = 0, x1 = 0, y1 = 0;
    stbtt_GetGlyphBitmapBox(&impl_->info, glyph, scale, scale, &x0, &y0, &x1, &y1);
    const int w = x1 - x0;
    const int h = y1 - y0;
    if (w <= 0 || h <= 0) {
        out->has_bitmap = false;
        out->width = 0;
        out->height = 0;
        return true;
    }
    // Clamp pathological scales so a single glyph cannot allocate unbounded memory.
    if (w > 4096 || h > 4096) {
        return false;
    }
    out->has_bitmap = true;
    out->width = w;
    out->height = h;
    out->bearing_x = x0;
    out->bearing_y = -y0;
    out->bitmap.assign(static_cast<std::size_t>(w) * static_cast<std::size_t>(h), 0);
    stbtt_MakeGlyphBitmap(&impl_->info, out->bitmap.data(), w, h, w, scale, scale, glyph);
    return true;
}

float FontFace::kerning(char32_t left, char32_t right, float pixel_size) const
{
    if (!impl_->initialized || !(pixel_size > 0.0f) || left > 0x10FFFF || right > 0x10FFFF) {
        return 0.0f;
    }
    const int g1 = stbtt_FindGlyphIndex(&impl_->info, static_cast<int>(left));
    const int g2 = stbtt_FindGlyphIndex(&impl_->info, static_cast<int>(right));
    if (g1 == 0 || g2 == 0) {
        return 0.0f;
    }
    const int kern = stbtt_GetGlyphKernAdvance(&impl_->info, g1, g2);
    if (kern == 0) {
        return 0.0f;
    }
    return static_cast<float>(kern) * stbtt_ScaleForPixelHeight(&impl_->info, pixel_size);
}

}  // namespace dg::ui
