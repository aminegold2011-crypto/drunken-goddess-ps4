#include "ui/font_stack.h"

#include "ui/bitmap_fallback_font.h"

namespace dg::ui {

uint32_t FontStack::add_face(std::shared_ptr<FontFace> face, std::string name)
{
    if (!face) {
        return kInvalidFaceIndex;
    }
    if (name.empty()) {
        name = face->debug_name();
    }
    entries_.push_back(FontStackEntry{std::move(face), std::move(name)});
    return static_cast<uint32_t>(entries_.size() - 1);
}

bool FontStack::add_file(const std::string& path, int face_index, std::string* error)
{
    std::string local_error;
    auto face = FontFace::from_file(path, face_index, &local_error);
    if (!face) {
        if (error) {
            *error = local_error;
        }
        return false;
    }
    add_face(std::move(face), path);
    if (error) {
        error->clear();
    }
    return true;
}

const std::shared_ptr<FontFace>& FontStack::face(uint32_t face_index) const
{
    static const std::shared_ptr<FontFace> kNull;
    if (face_index >= entries_.size()) {
        return kNull;
    }
    return entries_[face_index].face;
}

ResolvedCodepoint FontStack::resolve(char32_t codepoint) const
{
    ResolvedCodepoint out;
    for (std::size_t i = 0; i < entries_.size(); ++i) {
        if (entries_[i].face && entries_[i].face->has_codepoint(codepoint)) {
            out.face_index = static_cast<uint32_t>(i);
            out.render_codepoint = codepoint;
            out.via_bitmap = false;
            out.missing = false;
            return out;
        }
    }
    if (bitmap_font::has_glyph(codepoint)) {
        out.face_index = kBitmapFaceIndex;
        out.render_codepoint = codepoint;
        out.via_bitmap = true;
        out.missing = false;
        return out;
    }
    // Missing everywhere: try U+FFFD in the TrueType faces first.
    for (std::size_t i = 0; i < entries_.size(); ++i) {
        if (entries_[i].face && entries_[i].face->has_codepoint(0xFFFD)) {
            out.face_index = static_cast<uint32_t>(i);
            out.render_codepoint = 0xFFFD;
            out.via_bitmap = false;
            out.missing = true;
            return out;
        }
    }
    // Then '?' from the embedded bitmap font. ASCII '?' is always present.
    if (bitmap_font::has_glyph(U'?')) {
        out.face_index = kBitmapFaceIndex;
        out.render_codepoint = U'?';
        out.via_bitmap = true;
        out.missing = true;
        return out;
    }
    out.missing = true;
    return out;
}

FontMetrics FontStack::primary_metrics(float pixel_size) const
{
    if (!entries_.empty() && entries_[0].face) {
        return entries_[0].face->metrics(pixel_size);
    }
    const int scale = bitmap_font::scale_for_pixel_size(pixel_size);
    const bitmap_font::Metrics bm = bitmap_font::metrics_for_scale(scale);
    FontMetrics m;
    m.ascent = static_cast<float>(bm.bearing_y);
    m.descent = -static_cast<float>(bm.line_height - bm.bearing_y);
    m.line_gap = 0.0f;
    m.line_height = static_cast<float>(bm.line_height);
    m.units_per_em = 0.0f;
    m.face_index = 0;
    return m;
}

float FontStack::kerning(char32_t left, char32_t right, uint32_t left_face_index, float pixel_size) const
{
    if (left_face_index >= entries_.size() || !entries_[left_face_index].face) {
        return 0.0f;
    }
    const auto& face = entries_[left_face_index].face;
    if (!face->has_codepoint(left) || !face->has_codepoint(right)) {
        return 0.0f;
    }
    return face->kerning(left, right, pixel_size);
}

}  // namespace dg::ui
