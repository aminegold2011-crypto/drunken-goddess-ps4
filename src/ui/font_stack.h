// Ordered font fallback chain (primary TrueType faces -> embedded bitmap
// fallback -> replacement glyph).
#pragma once

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "ui/font_face.h"

namespace dg::ui {

constexpr uint32_t kBitmapFaceIndex = 0xFFFFu;
constexpr uint32_t kInvalidFaceIndex = 0xFFFFFFFEu;

struct FontStackEntry {
    std::shared_ptr<FontFace> face;
    std::string name;
};

struct ResolvedCodepoint {
    uint32_t face_index = kInvalidFaceIndex;  // faces[] index or kBitmapFaceIndex
    char32_t render_codepoint = 0xFFFD;       // codepoint to actually draw (replacement on miss)
    bool via_bitmap = false;                  // true -> embedded 5x7 fallback font
    bool missing = false;                     // true -> original codepoint had no glyph anywhere
};

class FontStack {
public:
    FontStack() = default;

    // Adds a face. Faces are tried in insertion order (index 0 is primary).
    uint32_t add_face(std::shared_ptr<FontFace> face, std::string name = {});

    // Loads a font file and appends it. Returns false and fills |error| when
    // the file cannot be opened/parsed; the stack is left unchanged.
    bool add_file(const std::string& path, int face_index = 0, std::string* error = nullptr);

    std::size_t size() const { return entries_.size(); }
    bool empty() const { return entries_.empty(); }
    const FontStackEntry& entry(std::size_t index) const { return entries_.at(index); }
    const std::shared_ptr<FontFace>& face(uint32_t face_index) const;

    // Resolves a Unicode codepoint through the fallback chain:
    //   1. first TrueType face in the stack whose cmap contains the codepoint
    //   2. embedded 5x7 bitmap font (ASCII 0x20..0x7E)
    //   3. U+FFFD from the first face that has it
    //   4. '?' from the embedded bitmap font (marked missing = true)
    ResolvedCodepoint resolve(char32_t codepoint) const;

    // Line metrics for layout: primary face metrics, or embedded bitmap
    // metrics when the stack has no TrueType faces.
    FontMetrics primary_metrics(float pixel_size) const;

    // Kerning in pixels, only when both codepoints resolve to the same
    // TrueType face (cross-font fallback pairs return 0).
    float kerning(char32_t left, char32_t right, uint32_t left_face_index, float pixel_size) const;

private:
    std::vector<FontStackEntry> entries_;
};

}  // namespace dg::ui
