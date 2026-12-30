#include "ui/text_renderer.h"

#include <algorithm>
#include <cmath>
#include <memory>
#include <vector>

#include "ui/bitmap_fallback_font.h"
#include "ui/utf8.h"

namespace dg::ui {

// Persistent scratch storage reused across layout calls (p34 heap-allocation
// tuning). Every vector keeps its capacity between frames, so steady-state
// text layout performs no heap allocation while producing the same glyph
// metrics and quads as the original per-call containers.
struct LayoutScratch {
    struct Atom {
        char32_t cp = 0;
        GlyphSlot slot;
        float advance = 0.0f;  // slot.advance + letter_spacing
        bool is_space = false;
        bool is_cjk = false;
    };

    struct ClusterSpan {
        uint32_t atom_begin = 0;  // index into atoms
        uint32_t atom_count = 0;
        float width = 0.0f;
        bool is_space = false;
    };

    struct PositionedGlyph {
        GlyphSlot slot;
        float x = 0.0f;
        bool is_space = false;
    };

    struct LineSpan {
        uint32_t glyph_begin = 0;  // index into glyphs
        uint32_t glyph_count = 0;
        float width = 0.0f;
        float baseline_y = 0.0f;
    };

    std::vector<char32_t> codepoints;
    std::vector<Atom> atoms;         // atoms of the current paragraph
    std::vector<ClusterSpan> clusters;
    std::vector<ClusterSpan> split;
    std::vector<const ClusterSpan*> raw;
    std::vector<PositionedGlyph> glyphs;
    std::vector<LineSpan> lines;
    TextMetrics metrics;
};

namespace {

constexpr float kEpsilon = 1e-4f;

using Atom = LayoutScratch::Atom;
using ClusterSpan = LayoutScratch::ClusterSpan;
using PositionedGlyph = LayoutScratch::PositionedGlyph;
using LineSpan = LayoutScratch::LineSpan;

bool is_skipped_codepoint(char32_t cp)
{
    // BOM, zero-width space/joiners and variation selectors are layout-neutral.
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

float kerning_gap(const FontStack& stack, const Atom& left, const Atom& right, float pixel_size,
                  bool kerning)
{
    if (!kerning) {
        return 0.0f;
    }
    return stack.kerning(static_cast<char32_t>(left.slot.render_codepoint),
                         static_cast<char32_t>(right.slot.render_codepoint),
                         left.slot.face_index, pixel_size);
}

void compute_cluster_widths(const FontStack& stack, LayoutScratch& s, float pixel_size,
                            bool kerning)
{
    for (ClusterSpan& cluster : s.clusters) {
        float w = 0.0f;
        for (uint32_t i = 0; i < cluster.atom_count; ++i) {
            const std::size_t index =
                static_cast<std::size_t>(cluster.atom_begin) + i;
            if (i > 0) {
                w += kerning_gap(stack, s.atoms[index - 1], s.atoms[index], pixel_size, kerning);
            }
            w += s.atoms[index].advance;
        }
        cluster.width = w;
    }
}

void build_clusters(const FontStack& stack, GlyphAtlas& atlas, std::size_t begin,
                    std::size_t end, const TextStyle& style, uint32_t tab_width,
                    TextMetrics& metrics, LayoutScratch& s)
{
    s.atoms.clear();
    s.clusters.clear();
    uint32_t word_start = 0;
    uint32_t word_count = 0;
    bool has_word = false;
    const auto flush_word = [&]() {
        if (has_word) {
            ClusterSpan cluster;
            cluster.atom_begin = word_start;
            cluster.atom_count = word_count;
            s.clusters.push_back(cluster);
            has_word = false;
            word_count = 0;
        }
    };

    std::size_t column = 0;
    for (std::size_t ci = begin; ci < end; ++ci) {
        const char32_t cp = s.codepoints[ci];
        if (is_skipped_codepoint(cp)) {
            continue;
        }
        if (cp == U'\t') {
            flush_word();
            const uint32_t tw = std::max<uint32_t>(1u, tab_width);
            const uint32_t spaces = tw - static_cast<uint32_t>(column % tw);
            Atom space;
            space.cp = U' ';
            space.slot = atlas.ensure(stack, U' ', style.pixel_size);
            space.advance = space.slot.advance + style.letter_spacing;
            space.is_space = true;
            ++metrics.glyph_count;
            for (uint32_t k = 0; k < spaces; ++k) {
                const uint32_t index = static_cast<uint32_t>(s.atoms.size());
                s.atoms.push_back(space);
                ClusterSpan c;
                c.atom_begin = index;
                c.atom_count = 1;
                c.is_space = true;
                s.clusters.push_back(c);
                ++column;
            }
            continue;
        }
        Atom atom;
        atom.cp = cp;
        atom.slot = atlas.ensure(stack, cp, style.pixel_size);
        atom.advance = atom.slot.advance + style.letter_spacing;
        atom.is_space = (cp == U' ');
        atom.is_cjk = is_cjk_breakable(cp);
        ++metrics.glyph_count;
        if (atom.slot.missing) {
            ++metrics.missing_glyph_count;
        }
        if (atom.slot.via_bitmap && !atom.is_space) {
            ++metrics.bitmap_fallback_count;
        }
        if (atom.slot.overflow) {
            ++metrics.overflow_count;
        }
        ++column;

        const uint32_t atom_index = static_cast<uint32_t>(s.atoms.size());
        if (atom.is_space) {
            flush_word();
            s.atoms.push_back(atom);
            ClusterSpan c;
            c.atom_begin = atom_index;
            c.atom_count = 1;
            c.is_space = true;
            s.clusters.push_back(c);
        } else if (is_combining(cp)) {
            if (has_word) {
                s.atoms.push_back(atom);
                ++word_count;
            } else if (!s.clusters.empty() && !s.clusters.back().is_space) {
                s.atoms.push_back(atom);
                ++s.clusters.back().atom_count;
            } else {
                s.atoms.push_back(atom);
                word_start = atom_index;
                word_count = 1;
                has_word = true;
            }
        } else if (atom.is_cjk) {
            flush_word();
            s.atoms.push_back(atom);
            ClusterSpan c;
            c.atom_begin = atom_index;
            c.atom_count = 1;
            s.clusters.push_back(c);
        } else {
            if (!has_word) {
                word_start = atom_index;
                word_count = 0;
                has_word = true;
            }
            s.atoms.push_back(atom);
            ++word_count;
        }
    }
    flush_word();
    compute_cluster_widths(stack, s, style.pixel_size, style.kerning);
}

// Appends the positioned glyphs of `raw` to s.glyphs and returns the line
// span. Trailing space clusters are stripped when requested.
LineSpan make_line(const FontStack& stack, LayoutScratch& s,
                   const std::vector<const ClusterSpan*>& raw, float pixel_size, bool kerning,
                   bool strip_trailing_spaces)
{
    std::size_t end = raw.size();
    if (strip_trailing_spaces) {
        while (end > 0 && raw[end - 1]->is_space) {
            --end;
        }
    }
    const uint32_t glyph_begin = static_cast<uint32_t>(s.glyphs.size());
    float x = 0.0f;
    const Atom* prev = nullptr;
    for (std::size_t ci = 0; ci < end; ++ci) {
        const ClusterSpan& cluster = *raw[ci];
        for (uint32_t ai = 0; ai < cluster.atom_count; ++ai) {
            const Atom& atom = s.atoms[static_cast<std::size_t>(cluster.atom_begin) + ai];
            if (prev) {
                x += kerning_gap(stack, *prev, atom, pixel_size, kerning);
            }
            PositionedGlyph pg;
            pg.slot = atom.slot;
            pg.x = x;
            pg.is_space = atom.is_space;
            s.glyphs.push_back(pg);
            x += atom.advance;
            prev = &atom;
        }
    }
    LineSpan line;
    line.glyph_begin = glyph_begin;
    line.glyph_count = static_cast<uint32_t>(s.glyphs.size()) - glyph_begin;
    line.width = line.glyph_count == 0 ? 0.0f : x;
    return line;
}

LayoutScratch& build_layout(GlyphAtlas& atlas, const FontStack& stack,
                            const std::string& utf8_text, const TextStyle& style,
                            const TextLayoutOptions& options, LayoutScratch& s)
{
    s.codepoints.clear();
    s.atoms.clear();
    s.clusters.clear();
    s.split.clear();
    s.raw.clear();
    s.glyphs.clear();
    s.lines.clear();
    s.metrics = TextMetrics{};
    TextMetrics& metrics = s.metrics;

    const int size_q4 = GlyphAtlas::quantize_size_q4(style.pixel_size);
    const float pixel_size = GlyphAtlas::size_from_q4(size_q4);
    const FontMetrics fm = stack.primary_metrics(pixel_size);
    const float line_scale = (style.line_height_scale > 0.0f) ? style.line_height_scale : 1.0f;
    const float line_height = std::max(1.0f, fm.line_height * line_scale);
    metrics.line_height = line_height;
    metrics.ascent = fm.ascent;
    metrics.descent = fm.descent;

    {
        std::size_t pos = 0;
        while (pos < utf8_text.size()) {
            const Utf8DecodeResult r = utf8_decode(utf8_text, pos);
            if (r.length == 0) {
                break;
            }
            s.codepoints.push_back(r.codepoint);
            pos += r.length;
        }
    }
    if (s.codepoints.empty()) {
        return s;
    }

    const float max_width = options.max_width;
    const auto process_paragraph = [&](std::size_t begin, std::size_t end) {
        build_clusters(stack, atlas, begin, end, style, options.tab_width, metrics, s);
        if (s.clusters.empty()) {
            s.lines.push_back(LineSpan{});
            return;
        }
        const std::vector<ClusterSpan>* active = &s.clusters;
        if (max_width > 0.0f) {
            // Split words wider than the wrap width into per-glyph clusters so
            // they can break across lines (CJK is already one glyph per cluster).
            s.split.clear();
            for (const ClusterSpan& c : s.clusters) {
                if (!c.is_space && c.width > max_width + kEpsilon && c.atom_count > 1) {
                    for (uint32_t ai = 0; ai < c.atom_count; ++ai) {
                        const std::size_t atom_index =
                            static_cast<std::size_t>(c.atom_begin) + ai;
                        ClusterSpan part;
                        part.atom_begin = static_cast<uint32_t>(atom_index);
                        part.atom_count = 1;
                        part.width = s.atoms[atom_index].advance;
                        s.split.push_back(part);
                    }
                } else {
                    s.split.push_back(c);
                }
            }
            active = &s.split;
        }

        s.raw.clear();
        float raw_width = 0.0f;
        bool drop_spaces = false;
        for (const ClusterSpan& c : *active) {
            if (drop_spaces && c.is_space) {
                continue;
            }
            const float gap =
                s.raw.empty()
                    ? 0.0f
                    : kerning_gap(stack,
                                  s.atoms[static_cast<std::size_t>(s.raw.back()->atom_begin) +
                                          s.raw.back()->atom_count - 1],
                                  s.atoms[c.atom_begin], pixel_size, style.kerning);
            if (max_width > 0.0f && !s.raw.empty() &&
                raw_width + gap + c.width > max_width + kEpsilon) {
                const LineSpan finished =
                    make_line(stack, s, s.raw, pixel_size, style.kerning, true);
                if (finished.glyph_count > 0) {
                    s.lines.push_back(finished);
                }
                s.raw.clear();
                raw_width = 0.0f;
                drop_spaces = true;
                if (c.is_space) {
                    continue;
                }
                s.raw.push_back(&c);
                raw_width = c.width;
                drop_spaces = false;
            } else {
                s.raw.push_back(&c);
                raw_width += gap + c.width;
                drop_spaces = false;
            }
        }
        s.lines.push_back(make_line(stack, s, s.raw, pixel_size, style.kerning, true));
    };

    // Split into paragraphs on \r\n, \n or lone \r. A trailing newline creates
    // a final empty paragraph (so "a\n" is two lines).
    {
        std::size_t para_begin = 0;
        bool ended_with_newline = false;
        std::size_t i = 0;
        while (i < s.codepoints.size()) {
            const char32_t cp = s.codepoints[i];
            if (cp == U'\r' || cp == U'\n') {
                const std::size_t newline_pos = i;
                if (cp == U'\r' && i + 1 < s.codepoints.size() &&
                    s.codepoints[i + 1] == U'\n') {
                    ++i;
                }
                process_paragraph(para_begin, newline_pos);
                para_begin = i + 1;
                ended_with_newline = true;
            } else {
                ended_with_newline = false;
            }
            ++i;
        }
        if (ended_with_newline || para_begin < s.codepoints.size()) {
            process_paragraph(para_begin, s.codepoints.size());
        }
    }

    metrics.line_count = static_cast<uint32_t>(s.lines.size());
    metrics.height = static_cast<float>(metrics.line_count) * line_height;
    float max_line_width = 0.0f;
    for (std::size_t i = 0; i < s.lines.size(); ++i) {
        LineSpan& line = s.lines[i];
        line.baseline_y = fm.ascent + static_cast<float>(i) * line_height;
        if (line.width > max_line_width) {
            max_line_width = line.width;
        }
        for (uint32_t gi = 0; gi < line.glyph_count; ++gi) {
            const PositionedGlyph& pg =
                s.glyphs[static_cast<std::size_t>(line.glyph_begin) + gi];
            if (pg.slot.has_bitmap && !pg.slot.overflow) {
                ++metrics.quad_count;
            }
        }
    }
    metrics.width = max_line_width;
    return s;
}

}  // namespace

TextRenderer::TextRenderer() : atlas_() {}

TextRenderer::TextRenderer(GlyphAtlas::Config config) : atlas_(config) {}

TextRenderer::~TextRenderer() = default;

LayoutScratch& TextRenderer::ensure_scratch()
{
    if (!scratch_) {
        scratch_ = std::make_unique<LayoutScratch>();
    }
    return *scratch_;
}

TextMetrics TextRenderer::measure(const FontStack& stack, const std::string& utf8_text,
                                  const TextStyle& style, const TextLayoutOptions& options)
{
    return build_layout(atlas_, stack, utf8_text, style, options, ensure_scratch()).metrics;
}

uint32_t TextRenderer::sync_textures(RenderSink& sink)
{
    uint32_t uploads = 0;
    const uint64_t epoch = atlas_.epoch();
    if (!has_synced_epoch_ || synced_epoch_ != epoch) {
        for (PageTexture& pt : page_textures_) {
            if (pt.texture != kInvalidTexture) {
                sink.destroy_texture(pt.texture);
            }
        }
        page_textures_.clear();
        synced_epoch_ = epoch;
        has_synced_epoch_ = true;
    }
    const std::vector<AtlasPage>& pages = atlas_.pages();
    if (page_textures_.size() > pages.size()) {
        for (std::size_t i = pages.size(); i < page_textures_.size(); ++i) {
            if (page_textures_[i].texture != kInvalidTexture) {
                sink.destroy_texture(page_textures_[i].texture);
            }
        }
        page_textures_.resize(pages.size());
    }
    while (page_textures_.size() < pages.size()) {
        page_textures_.push_back(PageTexture{});
    }
    for (std::size_t i = 0; i < pages.size(); ++i) {
        const AtlasPage& page = pages[i];
        PageTexture& pt = page_textures_[i];
        const bool need_create = pt.texture == kInvalidTexture || pt.width != page.width ||
                                 pt.height != page.height;
        if (need_create) {
            if (pt.texture != kInvalidTexture) {
                sink.destroy_texture(pt.texture);
            }
            pt.texture = sink.create_alpha_texture(page.width, page.height, page.alpha.data());
            pt.width = page.width;
            pt.height = page.height;
            pt.revision = page.revision;
            ++uploads;
        } else if (pt.revision != page.revision) {
            sink.update_alpha_texture(pt.texture, page.width, page.height, page.alpha.data());
            pt.revision = page.revision;
            ++uploads;
        }
    }
    return uploads;
}

void TextRenderer::release_textures(RenderSink& sink)
{
    for (PageTexture& pt : page_textures_) {
        if (pt.texture != kInvalidTexture) {
            sink.destroy_texture(pt.texture);
        }
    }
    page_textures_.clear();
    has_synced_epoch_ = false;
}

TextMetrics TextRenderer::draw(RenderSink& sink, const FontStack& stack,
                               const std::string& utf8_text, const TextStyle& style,
                               const RectF& box, const TextLayoutOptions& options)
{
    LayoutScratch& layout =
        build_layout(atlas_, stack, utf8_text, style, options, ensure_scratch());
    layout.metrics.texture_upload_count = sync_textures(sink);
    const TextMetrics metrics = layout.metrics;
    if (layout.lines.empty()) {
        return metrics;
    }

    const float block_width = metrics.width;
    const float block_height = metrics.height;
    const float avail_width = box.w > 0.0f ? box.w : block_width;
    float block_y = box.y;
    if (box.h > 0.0f) {
        if (style.v_align == TextStyle::VAlign::Middle) {
            block_y += (box.h - block_height) * 0.5f;
        } else if (style.v_align == TextStyle::VAlign::Bottom) {
            block_y += box.h - block_height;
        }
    }

    for (const LineSpan& line : layout.lines) {
        float x_offset = 0.0f;
        if (style.h_align == TextStyle::HAlign::Center) {
            x_offset = (avail_width - line.width) * 0.5f;
        } else if (style.h_align == TextStyle::HAlign::Right) {
            x_offset = avail_width - line.width;
        }
        for (uint32_t gi = 0; gi < line.glyph_count; ++gi) {
            const PositionedGlyph& pg =
                layout.glyphs[static_cast<std::size_t>(line.glyph_begin) + gi];
            const GlyphSlot& slot = pg.slot;
            if (!slot.has_bitmap || slot.overflow || slot.rect.w == 0 || slot.rect.h == 0) {
                continue;
            }
            if (slot.rect.page >= page_textures_.size()) {
                continue;
            }
            const TextureId texture = page_textures_[slot.rect.page].texture;
            if (texture == kInvalidTexture) {
                continue;
            }
            float qx = box.x + x_offset + pg.x + slot.bearing_x;
            float qy = block_y + line.baseline_y - slot.bearing_y;
            if (style.snap_to_pixels) {
                qx = std::round(qx);
                qy = std::round(qy);
            }
            TextQuad quad;
            quad.x = qx;
            quad.y = qy;
            quad.w = static_cast<float>(slot.rect.w);
            quad.h = static_cast<float>(slot.rect.h);
            quad.u0 = slot.u0;
            quad.v0 = slot.v0;
            quad.u1 = slot.u1;
            quad.v1 = slot.v1;
            quad.rgba = style.rgba;
            quad.texture = texture;
            sink.draw_textured_quad(quad);
        }
    }
    return metrics;
}

}  // namespace dg::ui
