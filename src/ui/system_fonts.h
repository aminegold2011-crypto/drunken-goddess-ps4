// Host-side system font discovery for tests and the sample renderer.
//
// Tests/demos never bundle or require original game fonts: they use a
// system-installed TrueType font when available (override with DG_UI_FONT_*)
// or the synthetic test fixture faces (tests/fixtures/fonts). An empty font
// stack renders no glyphs; there is no synthetic bitmap fallback font.
#pragma once

#include <string>
#include <vector>

namespace dg::ui {

struct FontCandidate {
    std::string path;
    int face_index = 0;
    std::string label;
};

struct SystemFontSet {
    std::vector<FontCandidate> latin;
    std::vector<FontCandidate> bold;
    std::vector<FontCandidate> cjk;      // Japanese, Simplified/Traditional Chinese, Korean
    std::vector<FontCandidate> symbols;
};

// Env overrides (checked first when non-empty and the file exists):
//   DG_UI_FONT_PRIMARY, DG_UI_FONT_BOLD, DG_UI_FONT_CJK, DG_UI_FONT_SYMBOLS
SystemFontSet discover_system_fonts();

bool file_exists(const std::string& path);

}  // namespace dg::ui
