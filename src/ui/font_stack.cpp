#include "ui/font_stack.h"

namespace dg::ui {

uint32_t FontStack::add_face(std::shared_ptr<FontFace> face, std::string name,
                             FontReplacementPolicy replacement)
{
    if (!face) {
        return kInvalidFaceIndex;
    }
    if (name.empty()) {
        name = face->debug_name();
    }
    entries_.push_back(FontStackEntry{std::move(face), std::move(name), replacement});
    return static_cast<uint32_t>(entries_.size() - 1);
}

bool FontStack::add_file(const std::string& path, int face_index, std::string* error,
                         FontReplacementPolicy replacement)
{
    std::string local_error;
    auto face = FontFace::from_file(path, face_index, &local_error);
    if (!face) {
        if (error) {
            *error = local_error;
        }
        return false;
    }
    add_face(std::move(face), path, replacement);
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
    if (entries_.empty()) {
        out.missing = true;
        return out;
    }

    // 1. Direct glyph: first face in stack order whose cmap maps the codepoint
    //    to a non-zero glyph id.
    for (std::size_t i = 0; i < entries_.size(); ++i) {
        if (entries_[i].face && entries_[i].face->has_codepoint(codepoint)) {
            out.face_index = static_cast<uint32_t>(i);
            out.render_codepoint = codepoint;
            out.missing = false;
            out.replacement = false;
            out.notdef = false;
            return out;
        }
    }

    // 2. Fallback: first face whose cmap contains the codepoint (as in the
    //    baked planner, where a cmap-present codepoint may lack a baked glyph
    //    record), else the first face in the stack.
    std::size_t fallback = 0;
    for (std::size_t i = 0; i < entries_.size(); ++i) {
        if (entries_[i].face && entries_[i].face->has_codepoint(codepoint)) {
            fallback = i;
            break;
        }
    }
    const FontStackEntry& entry = entries_[fallback];
    out.face_index = static_cast<uint32_t>(fallback);
    out.missing = true;
    if (!entry.face) {
        out.face_index = kInvalidFaceIndex;
        return out;
    }

    bool has_replacement = false;
    char32_t replacement = 0;
    if (entry.replacement.explicit_policy) {
        has_replacement = entry.replacement.has_replacement;
        replacement = entry.replacement.replacement_codepoint;
    } else if (entry.face->has_codepoint(0xFFFD)) {
        has_replacement = true;
        replacement = 0xFFFD;
    } else if (entry.face->has_codepoint(U'?')) {
        has_replacement = true;
        replacement = U'?';
    }

    if (has_replacement) {
        out.render_codepoint = replacement;
        out.replacement = true;
        out.notdef = false;
    } else {
        out.render_codepoint = 0;
        out.replacement = false;
        out.notdef = true;
    }
    return out;
}

FontMetrics FontStack::primary_metrics(float pixel_size) const
{
    if (!entries_.empty() && entries_[0].face) {
        return entries_[0].face->metrics(pixel_size);
    }
    return FontMetrics{};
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
