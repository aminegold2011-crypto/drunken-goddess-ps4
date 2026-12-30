// TrueType/OpenType font face wrapper backed by stb_truetype (public domain).
#pragma once

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

namespace dg::ui {

struct FontMetrics {
    float ascent = 0.0f;      // pixels above baseline (positive)
    float descent = 0.0f;     // pixels below baseline (negative)
    float line_gap = 0.0f;    // extra leading from font (may be negative)
    float line_height = 0.0f; // (ascent - descent + line_gap)
    float units_per_em = 0.0f;
    int face_index = 0;
};

struct RasterGlyph {
    uint32_t glyph_index = 0;
    float advance = 0.0f;     // pixels
    float lsb = 0.0f;         // pixels
    bool has_bitmap = false;
    int width = 0;
    int height = 0;
    int bearing_x = 0;        // bitmap left relative to pen x (pixels, may be negative)
    int bearing_y = 0;        // bitmap top above baseline (pixels, positive up)
    std::vector<uint8_t> bitmap;  // width*height 8-bit coverage (0..255), row-major
};

// Immutable after construction. Thread-safety: rasterization methods are
// read-only with respect to the font tables; callers sharing a face across
// threads should serialize on their own glyph cache.
class FontFace {
public:
    ~FontFace();
    FontFace(const FontFace&) = delete;
    FontFace& operator=(const FontFace&) = delete;

    // Loads a TTF/OTF/TTC from memory. `face_index` selects a face in a TTC;
    // an out-of-range index falls back to face 0 (actual index is reported by
    // face_index()). Returns nullptr and fills *error on failure.
    static std::shared_ptr<FontFace> from_memory(std::vector<uint8_t> data,
                                                 int face_index,
                                                 std::string debug_name,
                                                 std::string* error = nullptr);

    static std::shared_ptr<FontFace> from_file(const std::string& path,
                                               int face_index = 0,
                                               std::string* error = nullptr);

    // Number of faces in a TTF/OTF/TTC buffer (>= 1 when valid, 0 on error).
    static int count_faces(const std::vector<uint8_t>& data);

    const std::string& debug_name() const { return debug_name_; }
    int face_index() const { return face_index_; }
    int face_count() const { return face_count_; }
    const std::vector<uint8_t>& data() const { return data_; }

    bool has_codepoint(char32_t codepoint) const;
    uint32_t glyph_index(char32_t codepoint) const;

    // `pixel_size` is the em height in pixels (ascent - descent), matching
    // stbtt_ScaleForPixelHeight. Fractional sizes are supported.
    FontMetrics metrics(float pixel_size) const;

    // Returns false when the font has no glyph for `codepoint`.
    bool rasterize(char32_t codepoint, float pixel_size, RasterGlyph* out) const;

    // Rasterizes a glyph by raw glyph index. Index 0 is the face's `.notdef`
    // glyph: the original composite-font fallback policy draws that missing
    // box when a face has no replacement codepoint (see FontStack).
    bool rasterize_glyph(uint32_t glyph_index, float pixel_size, RasterGlyph* out) const;

    // Kerning in pixels between two codepoints within this face (0 if absent).
    float kerning(char32_t left, char32_t right, float pixel_size) const;

private:
    struct Impl;
    FontFace();
    std::unique_ptr<Impl> impl_;
    std::vector<uint8_t> data_;
    std::string debug_name_;
    int face_index_ = 0;
    int face_count_ = 0;
};

}  // namespace dg::ui
