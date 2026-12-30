#include "ui/real/font_atlas_runtime.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <fstream>
#include <limits>

#include "assets/dgpack.h"
#include "ui/runtime/ui_json.h"
#include "ui/utf8.h"

namespace dg::ui::real {
namespace {

constexpr float kEpsilon = 1e-4f;

std::string ascii_lower(std::string_view text)
{
    std::string out;
    out.reserve(text.size());
    for (unsigned char c : text) {
        if (c >= 'A' && c <= 'Z') {
            out.push_back(static_cast<char>(c - 'A' + 'a'));
        } else {
            out.push_back(static_cast<char>(c));
        }
    }
    return out;
}

bool is_skipped_codepoint(char32_t cp)
{
    if (cp == 0xFEFF || cp == 0x200B || cp == 0x200C || cp == 0x200D) {
        return true;
    }
    return cp >= 0xFE00 && cp <= 0xFE0F;
}

bool is_combining(char32_t cp)
{
    return (cp >= 0x0300 && cp <= 0x036F) || (cp >= 0x1AB0 && cp <= 0x1AFF) ||
           (cp >= 0x1DC0 && cp <= 0x1DFF) || (cp >= 0x20D0 && cp <= 0x20FF) ||
           (cp >= 0xFE20 && cp <= 0xFE2F) || (cp >= 0x3099 && cp <= 0x309A);
}

bool is_cjk_breakable(char32_t cp)
{
    return (cp >= 0x2E80 && cp <= 0x2FFF) || (cp >= 0x3000 && cp <= 0x303F) ||
           (cp >= 0x3040 && cp <= 0x30FF) || (cp >= 0x31F0 && cp <= 0x31FF) ||
           (cp >= 0x3400 && cp <= 0x4DBF) || (cp >= 0x4E00 && cp <= 0x9FFF) ||
           (cp >= 0xAC00 && cp <= 0xD7AF) || (cp >= 0xF900 && cp <= 0xFAFF) ||
           (cp >= 0xFF01 && cp <= 0xFF60) || (cp >= 0x20000 && cp <= 0x2FA1F);
}

int32_t quantize_size_q4(float pixel_size)
{
    if (!(pixel_size > 0.0f)) {
        return 4;
    }
    if (pixel_size > 512.0f) {
        pixel_size = 512.0f;
    }
    const long q = std::lround(pixel_size * 4.0f);
    return static_cast<int32_t>(std::max(4L, std::min(q, 2048L)));
}

struct Atom {
    char32_t cp = 0;
    RealGlyph glyph;
    float advance = 0.0f;
    bool is_space = false;
    bool is_cjk = false;
};

struct Cluster {
    std::vector<Atom> atoms;
    float width = 0.0f;
    bool is_space = false;
};

}  // namespace

FontAtlasRuntime::FontAtlasRuntime() = default;
FontAtlasRuntime::~FontAtlasRuntime() = default;

void FontAtlasRuntime::add_stack(RealFontStack stack, const std::vector<std::string>& aliases)
{
    const std::string key = stack.key;
    stacks_[key] = std::move(stack);
    for (const std::string& alias : aliases) {
        if (!alias.empty()) {
            aliases_[ascii_lower(alias)] = key;
        }
    }
}

bool FontAtlasRuntime::load_font_manifest(const std::string& path, std::string* error)
{
    JsonValue root;
    std::string parse_error;
    if (!load_json_file(path, &root, &parse_error) || !root.is_object()) {
        if (error != nullptr) {
            *error = "cannot read font manifest " + path + ": " + parse_error;
        }
        return false;
    }

    const JsonValue* stacks = root.find("stacks");
    if (stacks == nullptr || !stacks->is_object()) {
        if (error != nullptr) {
            *error = "font manifest has no \"stacks\" object";
        }
        return false;
    }
    const auto language_list = [&](const JsonValue& role_value) -> const JsonValue* {
        if (!role_value.is_object()) {
            return nullptr;
        }
        if (const JsonValue* en = role_value.find("en"); en != nullptr && en->is_array()) {
            return en;
        }
        if (const JsonValue* def = role_value.find("default");
            def != nullptr && def->is_array()) {
            return def;
        }
        return nullptr;
    };
    const auto parse_faces = [](const JsonValue& list) {
        std::vector<std::string> faces;
        for (const JsonValue& item : list.array_items) {
            if (item.is_string()) {
                faces.push_back(item.string_value);
            } else if (item.is_object()) {
                const std::string face = item.get_string("face");
                if (!face.empty()) {
                    faces.push_back(face);
                }
            }
        }
        return faces;
    };

    for (const char* role : {"main", "heading"}) {
        const JsonValue* role_value = stacks->find(role);
        const JsonValue* list = role_value != nullptr ? language_list(*role_value) : nullptr;
        if (list == nullptr) {
            if (error != nullptr) {
                *error = std::string("font manifest stack \"") + role + "\" has no en/default list";
            }
            return false;
        }
        RealFontStack stack;
        stack.key = role;
        stack.role = role;
        stack.faces = parse_faces(*list);
        stack.tiers = (std::string(role) == "main") ? atlas_.tiers().main_q4
                                                    : atlas_.tiers().heading_q4;
        if (stack.faces.empty()) {
            if (error != nullptr) {
                *error = std::string("font manifest stack \"") + role + "\" is empty";
            }
            return false;
        }
        if (std::string(role) == "main") {
            add_stack(std::move(stack), {"main", "Font_Main", "Font_Main.Font_Main",
                                         "Font_Main.Main", "default"});
        } else {
            add_stack(std::move(stack),
                      {"heading", "Font_Heading", "Font_Heading.Font_Heading",
                       "Font_Heading.Main"});
        }
    }

    // Single-face wrappers: wrapper asset name -> face id.
    if (const JsonValue* wrappers = root.find("wrappers");
        wrappers != nullptr && wrappers->is_object()) {
        for (const auto& item : wrappers->object_items) {
            const std::string& wrapper = item.first;
            std::string face;
            if (item.second.is_string()) {
                face = item.second.string_value;
            } else if (item.second.is_object()) {
                face = item.second.get_string("face");
            }
            if (face.empty() || wrapper.empty()) {
                continue;
            }
            std::vector<std::string> aliases = {wrapper, face};
            if (wrapper.size() > 5 && wrapper.compare(wrapper.size() - 5, 5, "_Font") == 0) {
                aliases.push_back(wrapper.substr(0, wrapper.size() - 5));
            }
            if (stacks_.find(face) == stacks_.end()) {
                RealFontStack stack;
                stack.key = face;
                stack.role = "single";
                stack.faces = {face};
                const auto tier_it = atlas_.tiers().single_q4.find(face);
                if (tier_it != atlas_.tiers().single_q4.end()) {
                    stack.tiers = tier_it->second;
                }
                add_stack(std::move(stack), aliases);
            } else {
                for (const std::string& alias : aliases) {
                    aliases_[ascii_lower(alias)] = face;
                }
            }
        }
    }

    // Roles also name wrappers (e.g. roles.accent.wrapper); map them to faces.
    if (const JsonValue* roles = root.find("roles"); roles != nullptr && roles->is_object()) {
        for (const auto& item : roles->object_items) {
            if (!item.second.is_object()) {
                continue;
            }
            const std::string wrapper = item.second.get_string("wrapper");
            const std::string face = item.second.get_string("default_face");
            if (!wrapper.empty() && !face.empty() && stacks_.count(face) != 0) {
                aliases_[ascii_lower(wrapper)] = face;
            }
        }
    }

    // Ensure every baked single-tier face has a stack even without a wrapper.
    for (const auto& item : atlas_.tiers().single_q4) {
        if (stacks_.find(item.first) == stacks_.end()) {
            RealFontStack stack;
            stack.key = item.first;
            stack.role = "single";
            stack.faces = {item.first};
            stack.tiers = item.second;
            add_stack(std::move(stack), {item.first});
        }
    }
    return true;
}

bool FontAtlasRuntime::open(const std::string& atlas_manifest_path,
                            const std::string& font_manifest_path,
                            const std::string& pages_dir, std::string* error)
{
    loaded_ = false;
    warnings_.clear();
    stats_ = Stats{};
    page_textures_.clear();
    page_state_.clear();

    AtlasManifest atlas;
    std::string load_error;
    if (!AtlasManifest::load_file(atlas_manifest_path, &atlas, &load_error)) {
        if (error != nullptr) {
            *error = "cannot load font atlas manifest " + atlas_manifest_path + ": " + load_error;
        }
        return false;
    }
    if (!atlas.loaded() || atlas.faces().empty()) {
        if (error != nullptr) {
            *error = "font atlas manifest has no baked faces: " + atlas_manifest_path;
        }
        return false;
    }
    if (!atlas.pixel_format().empty() && atlas.pixel_format() != "r8") {
        if (error != nullptr) {
            *error = "unsupported font atlas pixel format \"" + atlas.pixel_format() + "\"";
        }
        return false;
    }
    atlas_ = std::move(atlas);
    pages_dir_ = pages_dir;
    stacks_.clear();
    aliases_.clear();
    if (!load_font_manifest(font_manifest_path, error)) {
        return false;
    }
    page_textures_.assign(atlas_.pages().size(), kInvalidTexture);
    page_state_.assign(atlas_.pages().size(), 0);
    loaded_ = true;
    return true;
}

const RealFontStack* FontAtlasRuntime::find_stack(std::string_view key) const
{
    const auto it = stacks_.find(std::string(key));
    return it == stacks_.end() ? nullptr : &it->second;
}

const RealFontStack* FontAtlasRuntime::resolve_font_name(std::string_view font_name) const
{
    if (!loaded_) {
        return nullptr;
    }
    if (font_name.empty()) {
        return find_stack("main");
    }
    const std::string key = ascii_lower(font_name);
    const auto it = aliases_.find(key);
    if (it != aliases_.end()) {
        return find_stack(it->second);
    }
    // UE object paths like "/Game/.../Amarante-Regular.Amarante-Regular" or
    // "Font_Main.Font_Main": try the last component before/after '.'.
    const std::size_t dot = key.rfind('.');
    if (dot != std::string::npos && dot + 1 < key.size()) {
        const auto after = aliases_.find(key.substr(dot + 1));
        if (after != aliases_.end()) {
            return find_stack(after->second);
        }
    }
    const std::size_t slash = key.find_last_of('/');
    if (slash != std::string::npos) {
        const auto after = aliases_.find(key.substr(slash + 1));
        if (after != aliases_.end()) {
            return find_stack(after->second);
        }
    }
    return find_stack("main");
}

int32_t FontAtlasRuntime::snap_size(const RealFontStack& stack, int32_t requested_q4) const
{
    if (!loaded_ || stack.tiers.empty()) {
        return 0;
    }
    return AtlasManifest::snap_to_tier(stack.tiers, std::max<int32_t>(1, requested_q4));
}

RealGlyph FontAtlasRuntime::shape_glyph(const RealFontStack& stack, uint32_t cp,
                                        int32_t snapped_q4) const
{
    RealGlyph out;
    out.codepoint = cp;
    out.render_codepoint = cp;
    out.size_q4 = snapped_q4;
    out.page = -1;

    const AtlasFaceRecord* primary_face = nullptr;
    const AtlasSizeRecord* primary_size = nullptr;
    for (const std::string& face_id : stack.faces) {
        const AtlasFaceRecord* face = atlas_.find_face(face_id);
        if (face == nullptr) {
            continue;  // unbaked face in the stack (documented in manifest)
        }
        const AtlasSizeRecord* size = face->find_size(snapped_q4);
        if (size == nullptr) {
            continue;
        }
        if (primary_face == nullptr) {
            primary_face = face;
            primary_size = size;
        }
        const AtlasGlyph* glyph = size->find_glyph(cp);
        if (glyph != nullptr) {
            out.kind = RealGlyph::Kind::Direct;
            out.face_id = face_id;
            out.glyph_index = glyph->glyph_index;
            out.page = glyph->page;
            out.x = glyph->x;
            out.y = glyph->y;
            out.w = glyph->w;
            out.h = glyph->h;
            out.advance_q6 = glyph->advance_q6;
            out.lsb_q6 = glyph->lsb_q6;
            out.bearing_x = glyph->bearing_x;
            out.bearing_y = glyph->bearing_y;
            return out;
        }
    }

    if (primary_face != nullptr && primary_size != nullptr) {
        out.face_id = primary_face->id;
        if (primary_face->has_replacement) {
            const uint32_t replacement = primary_face->replacement_codepoint;
            const AtlasGlyph* repl = primary_size->find_glyph(replacement);
            if (repl != nullptr) {
                out.kind = RealGlyph::Kind::Replacement;
                out.render_codepoint = replacement;
                out.glyph_index = repl->glyph_index;
                out.page = repl->page;
                out.x = repl->x;
                out.y = repl->y;
                out.w = repl->w;
                out.h = repl->h;
                out.advance_q6 = repl->advance_q6;
                out.lsb_q6 = repl->lsb_q6;
                out.bearing_x = repl->bearing_x;
                out.bearing_y = repl->bearing_y;
                return out;
            }
        }
        const AtlasMissingBox& box = primary_size->missing;
        out.kind = RealGlyph::Kind::MissingBox;
        out.render_codepoint = 0;
        out.glyph_index = 0;
        out.page = box.page;
        out.x = box.x;
        out.y = box.y;
        out.w = box.w;
        out.h = box.h;
        out.advance_q6 = box.advance_q6;
        out.lsb_q6 = box.lsb_q6;
        out.bearing_x = box.bearing_x;
        out.bearing_y = box.bearing_y;
    }
    return out;
}

int32_t FontAtlasRuntime::kerning_delta_q6(const RealGlyph& left, const RealGlyph& right) const
{
    if (left.face_id.empty() || left.face_id != right.face_id) {
        return 0;
    }
    if (left.glyph_index == 0 || right.glyph_index == 0) {
        return 0;
    }
    const AtlasFaceRecord* face = atlas_.find_face(left.face_id);
    if (face == nullptr) {
        return 0;
    }
    const int32_t delta_units = face->kerning_delta_units(left.glyph_index, right.glyph_index);
    if (delta_units == 0) {
        return 0;
    }
    const int64_t denom =
        static_cast<int64_t>(face->hhea_ascent) - static_cast<int64_t>(face->hhea_descent);
    if (denom <= 0) {
        return 0;
    }
    // round_half_away(delta * size_q4 * 16 / (hhea.ascent - hhea.descent))
    const int64_t num = static_cast<int64_t>(delta_units) * left.size_q4 * 16;
    const int64_t rounded =
        num >= 0 ? (num + denom / 2) / denom : -((-num + denom / 2) / denom);
    return static_cast<int32_t>(rounded);
}

FontAtlasRuntime::PrimaryLineMetrics FontAtlasRuntime::primary_line_metrics(
    const RealFontStack& stack, int32_t snapped_q4) const
{
    PrimaryLineMetrics out;
    for (const std::string& face_id : stack.faces) {
        const AtlasFaceRecord* face = atlas_.find_face(face_id);
        if (face == nullptr) {
            continue;
        }
        const AtlasSizeRecord* size = face->find_size(snapped_q4);
        if (size == nullptr) {
            continue;
        }
        out.ascent = static_cast<float>(size->line.ascent_q6) / 64.0f;
        out.descent = static_cast<float>(size->line.descent_q6) / 64.0f;
        out.line_height_px = static_cast<float>(size->line.line_height_q6) / 64.0f;
        out.from_atlas = true;
        return out;
    }
    // No baked face at this tier: conservative metric fallback so layout still
    // makes progress (glyphs render as .notdef or are skipped).
    const float em = static_cast<float>(std::max<int32_t>(1, snapped_q4)) * 0.25f;
    out.ascent = em * 0.8f;
    out.descent = -em * 0.2f;
    out.line_height_px = em * 1.2f;
    out.from_atlas = false;
    return out;
}

RealTextLayout FontAtlasRuntime::layout_text(const RealFontStack& stack,
                                             const std::string& utf8_text,
                                             const RealTextStyle& style,
                                             const RealTextLayoutOptions& options,
                                             RealTextMetrics* metrics_out) const
{
    RealTextLayout result;
    RealTextMetrics& metrics = result.metrics;
    const int32_t requested_q4 = quantize_size_q4(style.pixel_size);
    metrics.requested_size_q4 = requested_q4;
    if (!loaded_) {
        if (metrics_out != nullptr) {
            *metrics_out = metrics;
        }
        return result;
    }
    const int32_t snapped_q4 = snap_size(stack, requested_q4);
    metrics.snapped_size_q4 = snapped_q4;
    if (snapped_q4 <= 0) {
        if (metrics_out != nullptr) {
            *metrics_out = metrics;
        }
        return result;
    }

    const PrimaryLineMetrics primary = primary_line_metrics(stack, snapped_q4);
    const float line_scale = style.line_height_scale > 0.0f ? style.line_height_scale : 1.0f;
    const float line_height = std::max(1.0f, primary.line_height_px * line_scale);
    metrics.line_height = line_height;
    metrics.ascent = primary.ascent;
    metrics.descent = primary.descent;

    const std::vector<char32_t> codepoints = utf8_to_codepoints(utf8_text);
    if (codepoints.empty()) {
        if (metrics_out != nullptr) {
            *metrics_out = metrics;
        }
        return result;
    }

    // Split into paragraphs on \r\n, \n or lone \r. A trailing newline creates
    // a final empty paragraph (so "a\n" is two lines).
    std::vector<std::vector<char32_t>> paragraphs;
    {
        std::vector<char32_t> current;
        bool ended_with_newline = false;
        for (std::size_t i = 0; i < codepoints.size(); ++i) {
            const char32_t cp = codepoints[i];
            if (cp == U'\r' || cp == U'\n') {
                if (cp == U'\r' && i + 1 < codepoints.size() && codepoints[i + 1] == U'\n') {
                    ++i;
                }
                paragraphs.push_back(std::move(current));
                current.clear();
                ended_with_newline = true;
            } else {
                current.push_back(cp);
                ended_with_newline = false;
            }
        }
        if (ended_with_newline || !current.empty()) {
            paragraphs.push_back(std::move(current));
        }
    }

    const auto kerning_gap = [&](const Atom& left, const Atom& right) -> float {
        if (!style.kerning) {
            return 0.0f;
        }
        return static_cast<float>(kerning_delta_q6(left.glyph, right.glyph)) / 64.0f;
    };
    const auto build_clusters = [&](const std::vector<char32_t>& paragraph) {
        std::vector<Cluster> clusters;
        Cluster word;
        bool has_word = false;
        const auto flush_word = [&]() {
            if (has_word) {
                clusters.push_back(std::move(word));
                word = Cluster{};
                has_word = false;
            }
        };
        const auto count_glyph = [&](const RealGlyph& glyph) {
            ++metrics.glyph_count;
            switch (glyph.kind) {
            case RealGlyph::Kind::Direct:
                ++metrics.direct_glyphs;
                break;
            case RealGlyph::Kind::Replacement:
                ++metrics.replacement_glyphs;
                ++metrics.missing_glyphs;
                break;
            case RealGlyph::Kind::MissingBox:
                ++metrics.missing_boxes;
                ++metrics.missing_glyphs;
                break;
            }
        };
        const auto make_atom = [&](char32_t cp) {
            Atom atom;
            atom.cp = cp;
            atom.glyph = shape_glyph(stack, static_cast<uint32_t>(cp), snapped_q4);
            atom.advance = static_cast<float>(atom.glyph.advance_q6) / 64.0f + style.letter_spacing;
            atom.is_space = (cp == U' ');
            atom.is_cjk = is_cjk_breakable(cp);
            return atom;
        };
        std::size_t column = 0;
        for (char32_t cp : paragraph) {
            if (is_skipped_codepoint(cp)) {
                continue;
            }
            if (cp == U'\t') {
                flush_word();
                const uint32_t tab_w = std::max<uint32_t>(1u, options.tab_width);
                const uint32_t spaces = tab_w - static_cast<uint32_t>(column % tab_w);
                Atom space = make_atom(U' ');
                count_glyph(space.glyph);
                for (uint32_t k = 0; k < spaces; ++k) {
                    Cluster c;
                    c.is_space = true;
                    c.atoms.push_back(space);
                    clusters.push_back(std::move(c));
                    ++column;
                }
                continue;
            }
            Atom atom = make_atom(cp);
            count_glyph(atom.glyph);
            ++column;
            if (atom.is_space) {
                flush_word();
                Cluster c;
                c.is_space = true;
                c.atoms.push_back(atom);
                clusters.push_back(std::move(c));
            } else if (is_combining(cp)) {
                if (has_word) {
                    word.atoms.push_back(atom);
                } else if (!clusters.empty() && !clusters.back().is_space) {
                    clusters.back().atoms.push_back(atom);
                } else {
                    word = Cluster{};
                    word.atoms.push_back(atom);
                    has_word = true;
                }
            } else if (atom.is_cjk) {
                flush_word();
                Cluster c;
                c.atoms.push_back(atom);
                clusters.push_back(std::move(c));
            } else {
                if (!has_word) {
                    word = Cluster{};
                    has_word = true;
                }
                word.atoms.push_back(atom);
            }
        }
        flush_word();
        for (Cluster& cluster : clusters) {
            float w = 0.0f;
            for (std::size_t i = 0; i < cluster.atoms.size(); ++i) {
                if (i > 0) {
                    w += kerning_gap(cluster.atoms[i - 1], cluster.atoms[i]);
                }
                w += cluster.atoms[i].advance;
            }
            cluster.width = w;
        }
        return clusters;
    };

    const auto make_line = [&](const std::vector<const Cluster*>& raw,
                               bool strip_trailing_spaces) {
        std::size_t end = raw.size();
        if (strip_trailing_spaces) {
            while (end > 0 && raw[end - 1]->is_space) {
                --end;
            }
        }
        RealTextLine line;
        float x = 0.0f;
        const Atom* prev = nullptr;
        for (std::size_t ci = 0; ci < end; ++ci) {
            for (const Atom& atom : raw[ci]->atoms) {
                if (prev != nullptr) {
                    x += kerning_gap(*prev, atom);
                }
                RealPositionedGlyph pg;
                pg.glyph = atom.glyph;
                pg.x = x;
                pg.is_space = atom.is_space;
                line.glyphs.push_back(pg);
                x += atom.advance;
                prev = &atom;
            }
        }
        line.width = line.glyphs.empty() ? 0.0f : x;
        return line;
    };

    const float max_width = options.max_width;
    for (const auto& paragraph : paragraphs) {
        std::vector<Cluster> clusters = build_clusters(paragraph);
        if (clusters.empty()) {
            result.lines.push_back(RealTextLine{});
            continue;
        }
        if (max_width > 0.0f) {
            // Split words wider than the wrap width into per-glyph clusters so
            // they can break across lines.
            std::vector<Cluster> split;
            split.reserve(clusters.size());
            for (Cluster& c : clusters) {
                if (!c.is_space && c.width > max_width + kEpsilon && c.atoms.size() > 1) {
                    for (Atom& atom : c.atoms) {
                        Cluster s;
                        s.atoms.push_back(atom);
                        s.width = atom.advance;
                        split.push_back(std::move(s));
                    }
                } else {
                    split.push_back(std::move(c));
                }
            }
            clusters = std::move(split);
        }

        std::vector<const Cluster*> raw;
        float raw_width = 0.0f;
        bool drop_spaces = false;
        for (const Cluster& c : clusters) {
            if (drop_spaces && c.is_space) {
                continue;
            }
            const float gap =
                raw.empty() ? 0.0f : kerning_gap(raw.back()->atoms.back(), c.atoms.front());
            if (max_width > 0.0f && !raw.empty() &&
                raw_width + gap + c.width > max_width + kEpsilon) {
                RealTextLine finished = make_line(raw, true);
                if (!finished.glyphs.empty()) {
                    result.lines.push_back(std::move(finished));
                }
                raw.clear();
                raw_width = 0.0f;
                drop_spaces = true;
                if (c.is_space) {
                    continue;
                }
                raw.push_back(&c);
                raw_width = c.width;
                drop_spaces = false;
            } else {
                raw.push_back(&c);
                raw_width += gap + c.width;
                drop_spaces = false;
            }
        }
        result.lines.push_back(make_line(raw, true));
    }

    metrics.line_count = static_cast<uint32_t>(result.lines.size());
    metrics.height = static_cast<float>(metrics.line_count) * line_height;
    float max_line_width = 0.0f;
    for (std::size_t i = 0; i < result.lines.size(); ++i) {
        RealTextLine& line = result.lines[i];
        line.baseline_y = primary.ascent + static_cast<float>(i) * line_height;
        if (line.width > max_line_width) {
            max_line_width = line.width;
        }
        for (const RealPositionedGlyph& pg : line.glyphs) {
            if (pg.glyph.has_bitmap()) {
                ++metrics.bitmap_quads;
            }
        }
    }
    metrics.width = max_line_width;
    if (metrics_out != nullptr) {
        *metrics_out = metrics;
    }
    return result;
}

bool FontAtlasRuntime::read_page_bytes(uint32_t page, std::vector<std::uint8_t>* out,
                                       std::string* error) const
{
    if (page >= atlas_.pages().size()) {
        if (error != nullptr) {
            *error = "atlas page index out of range: " + std::to_string(page);
        }
        return false;
    }
    const AtlasPageRecord& record = atlas_.pages()[page];
    const std::uint64_t expected = static_cast<std::uint64_t>(record.width) * record.height;
    if (record.width == 0 || record.height == 0 || expected == 0) {
        if (error != nullptr) {
            *error = "atlas page has invalid dimensions: " + record.file;
        }
        return false;
    }
    if (pages_pack_ != nullptr && !record.path.empty()) {
        std::vector<std::uint8_t> raw;
        const auto status = pages_pack_->read_path(record.path, raw);
        if (!status.ok()) {
            if (error != nullptr) {
                *error = "atlas page missing from pack (" + record.path + "): " + status.message;
            }
            return false;
        }
        if (raw.size() < expected) {
            if (error != nullptr) {
                *error = "atlas page payload too small: " + record.path;
            }
            return false;
        }
        raw.resize(static_cast<std::size_t>(expected));
        *out = std::move(raw);
        return true;
    }
    if (pages_dir_.empty()) {
        if (error != nullptr) {
            *error = "no font atlas pages directory or pack configured";
        }
        return false;
    }
    std::string path = pages_dir_;
    const char last = path.back();
    if (last != '/' && last != '\\') {
        path.push_back('/');
    }
    path += record.file;
    std::ifstream in(path, std::ios::binary);
    if (!in) {
        if (error != nullptr) {
            *error = "cannot open font atlas page file: " + path;
        }
        return false;
    }
    out->assign(static_cast<std::size_t>(expected), 0u);
    in.read(reinterpret_cast<char*>(out->data()), static_cast<std::streamsize>(expected));
    if (static_cast<std::uint64_t>(in.gcount()) != expected) {
        if (error != nullptr) {
            *error = "short read of font atlas page file: " + path;
        }
        return false;
    }
    return true;
}

TextureId FontAtlasRuntime::ensure_page(RenderSink& sink, uint32_t page, std::string* error)
{
    if (!loaded_ || page >= atlas_.pages().size()) {
        if (error != nullptr) {
            *error = "font atlas page out of range: " + std::to_string(page);
        }
        ++stats_.page_failures;
        return kInvalidTexture;
    }
    if (page_textures_.size() != atlas_.pages().size()) {
        page_textures_.assign(atlas_.pages().size(), kInvalidTexture);
        page_state_.assign(atlas_.pages().size(), 0);
    }
    if (page_state_[page] == 1) {
        return page_textures_[page];
    }
    if (page_state_[page] == 2) {
        if (error != nullptr) {
            *error = "font atlas page previously failed to load: " + std::to_string(page);
        }
        return kInvalidTexture;
    }
    ++stats_.pages_requested;
    std::vector<std::uint8_t> bytes;
    std::string local_error;
    if (!read_page_bytes(page, &bytes, &local_error)) {
        page_state_[page] = 2;
        ++stats_.page_failures;
        if (error != nullptr) {
            *error = local_error;
        }
        return kInvalidTexture;
    }
    const AtlasPageRecord& record = atlas_.pages()[page];
    const TextureId id = sink.create_alpha_texture(record.width, record.height, bytes.data());
    if (id == kInvalidTexture) {
        page_state_[page] = 2;
        ++stats_.page_failures;
        if (error != nullptr) {
            *error = "render sink refused font atlas page " + std::to_string(page);
        }
        return kInvalidTexture;
    }
    page_state_[page] = 1;
    page_textures_[page] = id;
    ++stats_.pages_loaded;
    stats_.page_bytes_loaded += bytes.size();
    return id;
}

void FontAtlasRuntime::release_textures(RenderSink& sink)
{
    for (TextureId& id : page_textures_) {
        if (id != kInvalidTexture) {
            sink.destroy_texture(id);
            id = kInvalidTexture;
        }
    }
    std::fill(page_state_.begin(), page_state_.end(), static_cast<uint8_t>(0));
}

}  // namespace dg::ui::real
