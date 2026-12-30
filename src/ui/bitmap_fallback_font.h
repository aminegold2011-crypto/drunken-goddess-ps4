// Built-in generated 5x7 bitmap fallback font (ASCII 0x20..0x7E).
//
// This font is authored in-repo (clean-room bit patterns) so the UI text
// renderer has a deterministic, dependency-free last-resort fallback when no
// TrueType face covers a codepoint (or no TrueType font is available at all).
#pragma once

#include <cstdint>

namespace dg::ui::bitmap_font {

constexpr int kGlyphWidth = 5;
constexpr int kGlyphHeight = 7;
constexpr int kCellWidth = 6;   // 5px glyph + 1px spacing
constexpr int kCellHeight = 9;  // 1px leading + 7px glyph + 1px descent

// Returns 7 row bytes (row 0 = top, bit 4 = leftmost pixel) for an ASCII
// codepoint, or nullptr if the built-in font has no glyph for it.
const uint8_t* glyph_rows(char32_t codepoint);

bool has_glyph(char32_t codepoint);

// Integer pixel scale used when rendering the built-in font at `pixel_size`.
// The 7px-tall glyph cell is scaled to roughly `pixel_size` pixels.
int scale_for_pixel_size(float pixel_size);

// Metrics in pixels at the integer `scale` (>= 1).
struct Metrics {
    int width;     // bitmap width  = kGlyphWidth  * scale
    int height;    // bitmap height = kGlyphHeight * scale
    int advance;   // kCellWidth  * scale
    int bearing_x; // 0
    int bearing_y; // kGlyphHeight * scale (bitmap top above baseline)
    int line_height; // kCellHeight * scale
};

Metrics metrics_for_scale(int scale);

}  // namespace dg::ui::bitmap_font
