#include "ui/ui2d_scene.h"

#include <algorithm>

namespace dg::ui {
namespace {

using dg::render::Color;
using dg::render::PipelineDesc;
using dg::render::Rect;
using dg::render::TextureDesc;
using dg::render::TextureFormat;
using dg::render::Vertex;

constexpr float kLine1PixelSize = 28.0f;
constexpr float kLine2PixelSize = 24.0f;

void fill_checker(std::vector<std::uint8_t>& pixels, std::uint32_t size,
                  Color a, Color b, std::uint32_t tile)
{
    pixels.resize(static_cast<std::size_t>(size) * size * 4u);
    for (std::uint32_t y = 0; y < size; ++y) {
        for (std::uint32_t x = 0; x < size; ++x) {
            const bool second = (((x / tile) + (y / tile)) & 1u) != 0;
            const Color c = second ? b : a;
            const std::size_t off = (static_cast<std::size_t>(y) * size + x) * 4u;
            pixels[off + 0] = c.r;
            pixels[off + 1] = c.g;
            pixels[off + 2] = c.b;
            pixels[off + 3] = c.a;
        }
    }
}

}  // namespace

const char* Ui2dScene::line1_text()
{
    return "DRUNKEN GODDESS REFLUX";
}

const char* Ui2dScene::line2_text()
{
    return "PS4 GNM UI2D 0123456789 !?";
}

Ui2dScene::Ui2dScene(dg::render::Renderer& renderer) : renderer_(renderer) {}

Ui2dScene::~Ui2dScene()
{
    shutdown();
}

bool Ui2dScene::initialize(const Ui2dSceneConfig& config, std::string* error)
{
    if (initialized_) {
        if (error != nullptr) {
            *error = "Ui2dScene already initialized";
        }
        return false;
    }
    if (!renderer_.isInitialized()) {
        if (error != nullptr) {
            *error = "Ui2dScene requires an initialized Renderer";
        }
        return false;
    }
    if (config.width == 0 || config.height == 0 ||
        config.width > dg::render::kMaxRenderDimension ||
        config.height > dg::render::kMaxRenderDimension) {
        if (error != nullptr) {
            *error = "Ui2dScene dimensions are invalid";
        }
        return false;
    }

    // Text is drawn strictly with real TrueType/OpenType faces supplied by the
    // caller. There is no implicit fallback font, so refuse to initialize
    // without at least one loadable face instead of silently drawing nothing.
    font_stack_ = FontStack{};
    if (config.fonts.empty()) {
        if (error != nullptr) {
            *error = "Ui2dSceneConfig.fonts is empty: supply at least one real "
                     "TTF/OTF font file (no fallback font exists)";
        }
        return false;
    }
    for (const Ui2dFontFile& font : config.fonts) {
        if (font.path.empty()) {
            if (error != nullptr) {
                *error = "Ui2dSceneConfig.fonts contains an empty path";
            }
            font_stack_ = FontStack{};
            return false;
        }
        std::string font_error;
        if (!font_stack_.add_file(font.path, font.face_index, &font_error)) {
            if (error != nullptr) {
                *error = "Ui2dScene failed to load font '" + font.path + "' (face " +
                         std::to_string(font.face_index) + "): " + font_error;
            }
            font_stack_ = FontStack{};
            return false;
        }
    }

    width_ = config.width;
    height_ = config.height;

    fill_checker(checker_a_, kCheckerSize, Color(220, 80, 40, 255), Color(40, 80, 220, 255), 8);
    fill_checker(checker_b_, kCheckerSize, Color(40, 200, 120, 255), Color(230, 210, 60, 255), 8);

    sink_ = std::make_unique<D04RenderSink>(renderer_);
    if (!sink_->ready() || sink_->failure_count() != 0) {
        if (error != nullptr) {
            *error = "D04RenderSink initialization failed: " + sink_->last_error();
        }
        sink_.reset();
        font_stack_ = FontStack{};
        return false;
    }

    PipelineDesc pdesc;
    pdesc.topology = dg::render::PrimitiveTopology::TriangleList;
    pdesc.blend = dg::render::BlendMode::Alpha;
    pdesc.filter = dg::render::FilterMode::Nearest;
    pdesc.wrap = dg::render::WrapMode::Clamp;
    std::string err;
    quad_pipeline_ = renderer_.createPipeline(pdesc, &err);
    if (quad_pipeline_ == dg::render::kInvalidPipeline) {
        if (error != nullptr) {
            *error = "Ui2dScene createPipeline failed: " + err;
        }
        shutdown();
        return false;
    }

    TextureDesc tdesc;
    tdesc.width = kCheckerSize;
    tdesc.height = kCheckerSize;
    tdesc.format = TextureFormat::RGBA8;
    tdesc.pixels = checker_a_.data();
    tdesc.pixels_size = checker_a_.size();
    checker_texture_ = renderer_.createTexture(tdesc, &err);
    if (checker_texture_ == dg::render::kInvalidTexture) {
        if (error != nullptr) {
            *error = "Ui2dScene createTexture failed: " + err;
        }
        shutdown();
        return false;
    }

    line1_style_ = TextStyle{};
    line1_style_.pixel_size = kLine1PixelSize;
    line1_style_.rgba = 0xFFF2C8FFu;
    line2_style_ = TextStyle{};
    line2_style_.pixel_size = kLine2PixelSize;
    line2_style_.rgba = 0xA8E8FFFFu;

    // Position line 2 below line 1 using the real primary face's line height
    // (measured through the same atlas/renderer used for drawing).
    const float h = static_cast<float>(height_);
    line1_y_ = h * 0.08f;
    const TextMetrics line1_metrics =
        text_.measure(font_stack_, line1_text(), line1_style_);
    line2_y_ = line1_y_ +
               std::max(8.0f, line1_metrics.height > 0.0f ? line1_metrics.height
                                                          : kLine1PixelSize * 1.4f);

    checker_using_b_ = false;
    checker_updates_ = 0;
    line1_quads_ = 0;
    line2_quads_ = 0;
    draw_calls_per_frame_ = 0;
    triangles_per_frame_ = 0;
    texture_uploads_total_ = 0;
    initialized_ = true;
    return true;
}

void Ui2dScene::shutdown()
{
    if (!initialized_ && sink_ == nullptr && quad_pipeline_ == dg::render::kInvalidPipeline &&
        checker_texture_ == dg::render::kInvalidTexture) {
        font_stack_ = FontStack{};
        return;
    }
    initialized_ = false;
    if (renderer_.isInitialized()) {
        std::string error;
        if (sink_) {
            text_.release_textures(*sink_);
        }
        if (checker_texture_ != dg::render::kInvalidTexture) {
            renderer_.destroyTexture(checker_texture_, &error);
            checker_texture_ = dg::render::kInvalidTexture;
        }
        if (quad_pipeline_ != dg::render::kInvalidPipeline) {
            renderer_.destroyPipeline(quad_pipeline_, &error);
            quad_pipeline_ = dg::render::kInvalidPipeline;
        }
    } else {
        checker_texture_ = dg::render::kInvalidTexture;
        quad_pipeline_ = dg::render::kInvalidPipeline;
    }
    // D04RenderSink's destructor releases its pipeline (and any tracked
    // textures) through the renderer while it is still initialized.
    sink_.reset();
    font_stack_ = FontStack{};
    checker_using_b_ = false;
}

bool Ui2dScene::renderFrame(int frame_index, Color clear_color, Ui2dFrameMetrics* metrics,
                            std::string* error)
{
    if (!initialized_) {
        if (error != nullptr) {
            *error = "Ui2dScene is not initialized";
        }
        return false;
    }
    const float w = static_cast<float>(width_);
    const float h = static_cast<float>(height_);

    if (frame_index >= 1 && !checker_using_b_) {
        if (!renderer_.updateTexture(checker_texture_, checker_b_.data(), checker_b_.size(),
                                     error)) {
            return false;
        }
        checker_using_b_ = true;
        ++checker_updates_;
    }

    const dg::render::RenderStats before = renderer_.stats();
    if (!renderer_.beginFrame(clear_color, error)) {
        return false;
    }

    // 1) Alpha-blended untextured backdrop for the text block.
    const Rect backdrop{w * 0.04f, h * 0.05f, w * 0.92f, h * 0.36f};
    if (!renderer_.drawRect(quad_pipeline_, dg::render::kInvalidTexture, backdrop,
                            Color(8, 12, 26, 200), dg::render::UvRect::full(), error)) {
        return false;
    }

    // 2) Textured quad through drawRect (checker texture, nearest sampling).
    const float panel_side = std::min(w * 0.30f, h * 0.40f);
    const Rect panel{w * 0.62f, h * 0.50f, panel_side, panel_side};
    if (!renderer_.drawRect(quad_pipeline_, checker_texture_, panel, Color::white(),
                            dg::render::UvRect::full(), error)) {
        return false;
    }

    // 3) Textured quad through drawQuad with per-corner tint colors.
    const float tint_side = std::min(w * 0.20f, h * 0.30f);
    const float tx = w * 0.10f;
    const float ty = h * 0.52f;
    const Vertex tl = dg::render::make_textured_vertex(tx, ty, 0.0f, 0.0f, Color(255, 255, 255, 255));
    const Vertex tr =
        dg::render::make_textured_vertex(tx + tint_side, ty, 1.0f, 0.0f, Color(160, 220, 255, 255));
    const Vertex br = dg::render::make_textured_vertex(
        tx + tint_side, ty + tint_side, 1.0f, 1.0f, Color(255, 200, 120, 255));
    const Vertex bl =
        dg::render::make_textured_vertex(tx, ty + tint_side, 0.0f, 1.0f, Color(120, 255, 160, 255));
    if (!renderer_.drawQuad(quad_pipeline_, checker_texture_, tl, tr, br, bl, error)) {
        return false;
    }

    // 4) Text lines through D04RenderSink + TextRenderer + the real font stack.
    const TextMetrics m1 =
        text_.draw(*sink_, font_stack_, line1_text(), line1_style_, RectF{w * 0.06f, line1_y_, 0.0f, 0.0f});
    const TextMetrics m2 =
        text_.draw(*sink_, font_stack_, line2_text(), line2_style_, RectF{w * 0.06f, line2_y_, 0.0f, 0.0f});

    if (!renderer_.endFrame(error)) {
        return false;
    }

    const dg::render::RenderStats after = renderer_.stats();
    const Ui2dFrameMetrics fm{m1, m2, m1.texture_upload_count + m2.texture_upload_count,
                              after.draw_calls - before.draw_calls,
                              after.triangles - before.triangles, after.frame_index};
    if (line1_quads_ == 0) {
        line1_quads_ = m1.quad_count;
    }
    if (line2_quads_ == 0) {
        line2_quads_ = m2.quad_count;
    }
    if (draw_calls_per_frame_ == 0) {
        draw_calls_per_frame_ = fm.draw_calls;
        triangles_per_frame_ = fm.triangles;
    }
    texture_uploads_total_ += fm.texture_uploads;
    if (metrics != nullptr) {
        *metrics = fm;
    }
    return true;
}

}  // namespace dg::ui
