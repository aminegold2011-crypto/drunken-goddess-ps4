#include "ui/text_renderer.h"

#include <algorithm>
#include <cmath>
#include <vector>

#include "ui/utf8.h"

namespace dg::ui {
namespace {

constexpr float kEpsilon = 1e-4f;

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

struct Atom {
    char32_t cp = 0;
    GlyphSlot slot;
    float advance = 0.0f;  // slot.advance + letter_spacing
    bool is_space = false;
    bool is_cjk = false;
};

struct Cluster {
    std::vector<Atom> atoms;
    float width = 0.0f;
    bool is_space = false;
};

struct PositionedGlyph {
    GlyphSlot slot;
    float x = 0.0f;
    bool is_space = false;
};

struct Line {
    std::vector<PositionedGlyph> glyphs;
    float width = 0.0f;
    float baseline_y = 0.0f;
};

struct LayoutResult {
    std::vector<Line> lines;
    TextMetrics metrics;
};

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

void compute_cluster_widths(const FontStack& stack, std::vector<Cluster>& clusters,
                            float pixel_size, bool kerning)
{
    for (Cluster& cluster : clusters) {
        float w = 0.0f;
        for (std::size_t i = 0; i < cluster.atoms.size(); ++i) {
            if (i > 0) {
                w += kerning_gap(stack, cluster.atoms[i - 1], cluster.atoms[i], pixel_size, kerning);
            }
            w += cluster.atoms[i].advance;
        }
        cluster.width = w;
    }
}

std::vector<Cluster> build_clusters(const FontStack& stack, GlyphAtlas& atlas,
                                    const std::vector<char32_t>& codepoints,
                                    const TextStyle& style, uint32_t tab_width,
                                    TextMetrics& metrics)
{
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

    std::size_t column = 0;
    for (char32_t cp : codepoints) {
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
                Cluster c;
                c.is_space = true;
                c.atoms.push_back(space);
                clusters.push_back(std::move(c));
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
        if (atom.slot.replacement) {
            ++metrics.replacement_glyph_count;
        } else if (atom.slot.notdef) {
            ++metrics.notdef_glyph_count;
        }
        if (atom.slot.overflow) {
            ++metrics.overflow_count;
        }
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
    compute_cluster_widths(stack, clusters, style.pixel_size, style.kerning);
    return clusters;
}

Line make_line(const FontStack& stack, const std::vector<const Cluster*>& raw,
               float pixel_size, bool kerning, bool strip_trailing_spaces)
{
    std::size_t end = raw.size();
    if (strip_trailing_spaces) {
        while (end > 0 && raw[end - 1]->is_space) {
            --end;
        }
    }
    Line line;
    float x = 0.0f;
    const Atom* prev = nullptr;
    for (std::size_t ci = 0; ci < end; ++ci) {
        for (const Atom& atom : raw[ci]->atoms) {
            if (prev) {
                x += kerning_gap(stack, *prev, atom, pixel_size, kerning);
            }
            PositionedGlyph pg;
            pg.slot = atom.slot;
            pg.x = x;
            pg.is_space = atom.is_space;
            line.glyphs.push_back(pg);
            x += atom.advance;
            prev = &atom;
        }
    }
    line.width = line.glyphs.empty() ? 0.0f : x;
    return line;
}

LayoutResult build_layout(GlyphAtlas& atlas, const FontStack& stack,
                          const std::string& utf8_text, const TextStyle& style,
                          const TextLayoutOptions& options)
{
    LayoutResult result;
    TextMetrics& metrics = result.metrics;

    const int size_q4 = GlyphAtlas::quantize_size_q4(style.pixel_size);
    const float pixel_size = GlyphAtlas::size_from_q4(size_q4);
    const FontMetrics fm = stack.primary_metrics(pixel_size);
    const float line_scale = (style.line_height_scale > 0.0f) ? style.line_height_scale : 1.0f;
    const float line_height = std::max(1.0f, fm.line_height * line_scale);
    metrics.line_height = line_height;
    metrics.ascent = fm.ascent;
    metrics.descent = fm.descent;

    const std::vector<char32_t> codepoints = utf8_to_codepoints(utf8_text);
    if (codepoints.empty()) {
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

    const float max_width = options.max_width;
    for (const auto& paragraph : paragraphs) {
        std::vector<Cluster> clusters =
            build_clusters(stack, atlas, paragraph, style, options.tab_width, metrics);
        if (clusters.empty()) {
            result.lines.push_back(Line{});
            continue;
        }
        if (max_width > 0.0f) {
            // Split words wider than the wrap width into per-glyph clusters so
            // they can break across lines (CJK is already one glyph per cluster).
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
                raw.empty()
                    ? 0.0f
                    : kerning_gap(stack, raw.back()->atoms.back(), c.atoms.front(), pixel_size,
                                  style.kerning);
            if (max_width > 0.0f && !raw.empty() &&
                raw_width + gap + c.width > max_width + kEpsilon) {
                Line finished = make_line(stack, raw, pixel_size, style.kerning, true);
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
        result.lines.push_back(make_line(stack, raw, pixel_size, style.kerning, true));
    }

    metrics.line_count = static_cast<uint32_t>(result.lines.size());
    metrics.height = static_cast<float>(metrics.line_count) * line_height;
    float max_line_width = 0.0f;
    for (std::size_t i = 0; i < result.lines.size(); ++i) {
        Line& line = result.lines[i];
        line.baseline_y = fm.ascent + static_cast<float>(i) * line_height;
        if (line.width > max_line_width) {
            max_line_width = line.width;
        }
        for (const PositionedGlyph& pg : line.glyphs) {
            if (pg.slot.has_bitmap && !pg.slot.overflow) {
                ++metrics.quad_count;
            }
        }
    }
    metrics.width = max_line_width;
    return result;
}

}  // namespace

TextRenderer::TextRenderer() : atlas_() {}

TextRenderer::TextRenderer(GlyphAtlas::Config config) : atlas_(config) {}

TextRenderer::~TextRenderer() = default;

TextMetrics TextRenderer::measure(const FontStack& stack, const std::string& utf8_text,
                                  const TextStyle& style, const TextLayoutOptions& options)
{
    return build_layout(atlas_, stack, utf8_text, style, options).metrics;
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
    LayoutResult layout = build_layout(atlas_, stack, utf8_text, style, options);
    layout.metrics.texture_upload_count = sync_textures(sink);
    if (layout.lines.empty()) {
        return layout.metrics;
    }

    const float block_width = layout.metrics.width;
    const float block_height = layout.metrics.height;
    const float avail_width = box.w > 0.0f ? box.w : block_width;
    float block_y = box.y;
    if (box.h > 0.0f) {
        if (style.v_align == TextStyle::VAlign::Middle) {
            block_y += (box.h - block_height) * 0.5f;
        } else if (style.v_align == TextStyle::VAlign::Bottom) {
            block_y += box.h - block_height;
        }
    }

    for (const Line& line : layout.lines) {
        float x_offset = 0.0f;
        if (style.h_align == TextStyle::HAlign::Center) {
            x_offset = (avail_width - line.width) * 0.5f;
        } else if (style.h_align == TextStyle::HAlign::Right) {
            x_offset = avail_width - line.width;
        }
        for (const PositionedGlyph& pg : line.glyphs) {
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
    return layout.metrics;
}

}  // namespace dg::ui
