// Shared helpers for UI unit tests (system font discovery, recording sink).
#pragma once

#include <cstdio>
#include <memory>
#include <string>
#include <vector>

#include "ui/font_face.h"
#include "ui/font_stack.h"
#include "ui/render_sink.h"
#include "ui/software_quad_sink.h"
#include "ui/system_fonts.h"

namespace testhelpers {

inline std::shared_ptr<dg::ui::FontFace> load_first(
    const std::vector<dg::ui::FontCandidate>& candidates, std::string* path_used = nullptr)
{
    for (const dg::ui::FontCandidate& c : candidates) {
        std::string error;
        auto face = dg::ui::FontFace::from_file(c.path, c.face_index, &error);
        if (face) {
            if (path_used) {
                *path_used = c.path;
            }
            return face;
        }
    }
    return nullptr;
}

inline std::shared_ptr<dg::ui::FontFace> load_primary(std::string* path_used = nullptr)
{
    return load_first(dg::ui::discover_system_fonts().latin, path_used);
}

inline std::shared_ptr<dg::ui::FontFace> load_cjk(const dg::ui::SystemFontSet& fonts,
                                                  std::string* path_used = nullptr)
{
    return load_first(fonts.cjk, path_used);
}

// Forwards to an inner sink while recording every emitted quad.
class RecordingSink : public dg::ui::RenderSink {
public:
    explicit RecordingSink(dg::ui::SoftwareQuadSink& inner) : inner_(inner) {}

    dg::ui::TextureId create_alpha_texture(uint32_t w, uint32_t h, const uint8_t* a) override
    {
        ++creates;
        return inner_.create_alpha_texture(w, h, a);
    }
    void update_alpha_texture(dg::ui::TextureId id, uint32_t w, uint32_t h,
                              const uint8_t* a) override
    {
        ++updates;
        inner_.update_alpha_texture(id, w, h, a);
    }
    void destroy_texture(dg::ui::TextureId id) override
    {
        ++destroys;
        inner_.destroy_texture(id);
    }
    void draw_textured_quad(const dg::ui::TextQuad& quad) override
    {
        quads.push_back(quad);
        inner_.draw_textured_quad(quad);
    }

    dg::ui::SoftwareQuadSink& inner_;
    std::vector<dg::ui::TextQuad> quads;
    int creates = 0;
    int updates = 0;
    int destroys = 0;
};

// Builds a stack: primary Latin face + up to 4 CJK faces + symbol face.
inline dg::ui::FontStack make_default_stack(const dg::ui::SystemFontSet& fonts,
                                            std::vector<std::string>* loaded = nullptr)
{
    dg::ui::FontStack stack;
    const auto try_add = [&](const dg::ui::FontCandidate& c) {
        std::string err;
        if (stack.add_file(c.path, c.face_index, &err)) {
            if (loaded) {
                loaded->push_back(c.path);
            }
            return true;
        }
        return false;
    };
    for (const auto& c : fonts.latin) {
        if (try_add(c)) {
            break;
        }
    }
    int cjk_added = 0;
    for (const auto& c : fonts.cjk) {
        if (cjk_added >= 6) {
            break;
        }
        if (try_add(c)) {
            ++cjk_added;
        }
    }
    for (const auto& c : fonts.symbols) {
        if (try_add(c)) {
            break;
        }
    }
    return stack;
}

}  // namespace testhelpers
