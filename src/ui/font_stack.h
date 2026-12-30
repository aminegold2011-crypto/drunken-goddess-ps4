// Ordered font fallback chain implementing the original composite-font
// fallback policy (recovered from `data/ui/font_manifest.json` and
// `analysis/fonts/font_atlas_manifest.json`; see docs/ui/fonts.md).
//
// There is no synthetic/bitmap fallback font. Every drawn glyph comes from a
// real sfnt face in the stack. When no face carries the requested codepoint,
// the first stack face is asked for its replacement codepoint (normally '?' or
// U+FFFD) or, when that face has no replacement, its `.notdef` missing box.
#pragma once

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "ui/font_face.h"

namespace dg::ui {

constexpr uint32_t kInvalidFaceIndex = 0xFFFFFFFEu;

// Per-face missing-glyph replacement policy.
//
// The original atlas manifest records `replacement_codepoints[face]`: the
// codepoint drawn for a missing glyph, or null when the face's `.notdef`
// missing box is drawn instead (`replacement_policy` in
// analysis/fonts/font_atlas_manifest.json). When the policy is not supplied
// explicitly, the same candidate order as the bake tool is used:
// tools/assets/bake_font_atlas.py REPLACEMENT_CANDIDATES = (0xFFFD, 0x3F)
// (U+FFFD replacement character first, then ASCII '?').
struct FontReplacementPolicy {
    bool explicit_policy = false;
    bool has_replacement = false;
    char32_t replacement_codepoint = 0;
};

struct FontStackEntry {
    std::shared_ptr<FontFace> face;
    std::string name;
    FontReplacementPolicy replacement;
};

struct ResolvedCodepoint {
    uint32_t face_index = kInvalidFaceIndex;  // entries[] index
    char32_t render_codepoint = 0;            // codepoint to draw
    bool missing = false;      // original codepoint had no direct glyph in the stack
    bool replacement = false;  // render_codepoint is the face replacement glyph
    bool notdef = false;       // draw glyph index 0 (.notdef missing box) of face_index
};

class FontStack {
public:
    FontStack() = default;

    // Adds a face. Faces are tried in insertion order (index 0 is primary).
    uint32_t add_face(std::shared_ptr<FontFace> face, std::string name = {},
                      FontReplacementPolicy replacement = {});

    // Loads a font file and appends it. Returns false and fills |error| when
    // the file cannot be opened/parsed; the stack is left unchanged.
    bool add_file(const std::string& path, int face_index = 0, std::string* error = nullptr,
                  FontReplacementPolicy replacement = {});

    std::size_t size() const { return entries_.size(); }
    bool empty() const { return entries_.empty(); }
    const FontStackEntry& entry(std::size_t index) const { return entries_.at(index); }
    const std::shared_ptr<FontFace>& face(uint32_t face_index) const;

    // Resolves a Unicode codepoint through the fallback chain:
    //   1. first face in the stack whose cmap contains the codepoint (direct)
    //   2. otherwise, the fallback face (the first stack face whose cmap
    //      contains the codepoint, else the first stack face) draws its
    //      replacement codepoint (explicit manifest policy or U+FFFD/'?'
    //      candidate order) or its `.notdef` missing box (glyph 0).
    // On an empty stack no glyph is available: face_index is kInvalidFaceIndex
    // and missing is true.
    ResolvedCodepoint resolve(char32_t codepoint) const;

    // Line metrics for layout: primary face metrics, or zero metrics when the
    // stack has no face.
    FontMetrics primary_metrics(float pixel_size) const;

    // Kerning in pixels, only when both codepoints resolve to the same face
    // (cross-font fallback pairs return 0).
    float kerning(char32_t left, char32_t right, uint32_t left_face_index, float pixel_size) const;

private:
    std::vector<FontStackEntry> entries_;
};

}  // namespace dg::ui
