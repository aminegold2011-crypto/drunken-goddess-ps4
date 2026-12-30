#include "ui/d04_render_sink.h"

#include <cmath>
#include <cstddef>
#include <limits>

#include "render/texture_decode.h"

namespace dg::ui {

dg::render::PipelineId D04RenderSink::create_pipeline(dg::render::FilterMode filter)
{
    dg::render::PipelineDesc desc;
    desc.topology = dg::render::PrimitiveTopology::TriangleList;
    desc.blend = dg::render::BlendMode::Alpha;
    desc.filter = filter;
    desc.wrap = dg::render::WrapMode::Clamp;
    std::string error;
    const dg::render::PipelineId id = renderer_.createPipeline(desc, &error);
    if (id == dg::render::kInvalidPipeline) {
        fail("d04 createPipeline failed: " + error);
    }
    return id;
}

D04RenderSink::D04RenderSink(dg::render::Renderer& renderer) : renderer_(renderer)
{
    if (!renderer_.isInitialized()) {
        fail("d04 renderer is not initialized");
        return;
    }
    pipeline_ = create_pipeline(dg::render::FilterMode::Nearest);
}

D04RenderSink::~D04RenderSink()
{
    if (!renderer_.isInitialized()) {
        return;
    }
    std::string error;
    for (const auto& entry : textures_) {
        renderer_.destroyTexture(entry.first, &error);
    }
    textures_.clear();
    if (pipeline_ != dg::render::kInvalidPipeline) {
        renderer_.destroyPipeline(pipeline_, &error);
        pipeline_ = dg::render::kInvalidPipeline;
    }
    if (pipeline_linear_ != dg::render::kInvalidPipeline) {
        renderer_.destroyPipeline(pipeline_linear_, &error);
        pipeline_linear_ = dg::render::kInvalidPipeline;
    }
}

void D04RenderSink::fail(const std::string& message)
{
    ++failures_;
    last_error_ = message;
}

bool D04RenderSink::expand_alpha(uint32_t width, uint32_t height, const uint8_t* alpha)
{
    if (width == 0 || height == 0 || alpha == nullptr) {
        fail("alpha texture requires non-zero dimensions and a non-null buffer");
        return false;
    }
    if (width > dg::render::kMaxTextureDimension || height > dg::render::kMaxTextureDimension) {
        fail("alpha texture exceeds the d04 maximum texture dimension");
        return false;
    }
    const std::size_t count = static_cast<std::size_t>(width) * height;
    if (count > std::numeric_limits<std::size_t>::max() / 4u) {
        fail("alpha texture byte size overflow");
        return false;
    }
    rgba_scratch_.resize(count * 4u);
    for (std::size_t i = 0; i < count; ++i) {
        uint8_t* dst = &rgba_scratch_[i * 4u];
        dst[0] = 255u;
        dst[1] = 255u;
        dst[2] = 255u;
        dst[3] = alpha[i];
    }
    return true;
}

TextureId D04RenderSink::create_alpha_texture(uint32_t width, uint32_t height,
                                              const uint8_t* alpha)
{
    if (!ready()) {
        fail("create_alpha_texture: d04 pipeline is not ready");
        return kInvalidTexture;
    }
    if (!expand_alpha(width, height, alpha)) {
        return kInvalidTexture;
    }
    dg::render::TextureDesc desc;
    desc.width = width;
    desc.height = height;
    desc.format = dg::render::TextureFormat::RGBA8;
    desc.pixels = rgba_scratch_.data();
    desc.pixels_size = rgba_scratch_.size();
    std::string error;
    const dg::render::TextureId id = renderer_.createTexture(desc, &error);
    if (id == dg::render::kInvalidTexture) {
        fail("d04 createTexture failed: " + error);
        return kInvalidTexture;
    }
    textures_.emplace(id, TextureInfo{width, height});
    return id;
}

void D04RenderSink::update_alpha_texture(TextureId id, uint32_t width, uint32_t height,
                                         const uint8_t* alpha)
{
    const auto it = textures_.find(id);
    if (id == kInvalidTexture || it == textures_.end()) {
        fail("update_alpha_texture: unknown texture id");
        return;
    }
    if (it->second.width != width || it->second.height != height) {
        fail("update_alpha_texture: dimensions do not match the existing texture");
        return;
    }
    if (!expand_alpha(width, height, alpha)) {
        return;
    }
    std::string error;
    if (!renderer_.updateTexture(id, rgba_scratch_.data(), rgba_scratch_.size(), &error)) {
        fail("d04 updateTexture failed: " + error);
    }
}

TextureId D04RenderSink::create_rgba_texture(uint32_t width, uint32_t height,
                                             const uint8_t* rgba)
{
    if (!ready()) {
        fail("create_rgba_texture: d04 pipeline is not ready");
        return kInvalidTexture;
    }
    if (pipeline_linear_ == dg::render::kInvalidPipeline) {
        // Created lazily so the legacy alpha-only path keeps a single pipeline.
        pipeline_linear_ = create_pipeline(dg::render::FilterMode::Linear);
        if (pipeline_linear_ == dg::render::kInvalidPipeline) {
            return kInvalidTexture;
        }
    }
    if (width == 0 || height == 0 || rgba == nullptr) {
        fail("rgba texture requires non-zero dimensions and a non-null buffer");
        return kInvalidTexture;
    }
    if (width > dg::render::kMaxTextureDimension || height > dg::render::kMaxTextureDimension) {
        fail("rgba texture exceeds the d04 maximum texture dimension");
        return kInvalidTexture;
    }
    const std::size_t count = static_cast<std::size_t>(width) * height;
    if (count > std::numeric_limits<std::size_t>::max() / 4u) {
        fail("rgba texture byte size overflow");
        return kInvalidTexture;
    }
    dg::render::TextureDesc desc;
    desc.width = width;
    desc.height = height;
    desc.format = dg::render::TextureFormat::RGBA8;
    desc.pixels = rgba;
    desc.pixels_size = count * 4u;
    std::string error;
    const dg::render::TextureId id = renderer_.createTexture(desc, &error);
    if (id == dg::render::kInvalidTexture) {
        fail("d04 createTexture (rgba) failed: " + error);
        return kInvalidTexture;
    }
    textures_.emplace(id, TextureInfo{width, height, true});
    return id;
}

TextureId D04RenderSink::create_texture(uint32_t width, uint32_t height,
                                        TexturePixelFormat format, const uint8_t* pixels,
                                        std::size_t size)
{
    if (!ready()) {
        fail("create_texture: d04 pipeline is not ready");
        return kInvalidTexture;
    }
    if (format == TexturePixelFormat::R8) {
        // The 2D brush shader multiplies texel * vertex color; an R8 texture
        // would sample as (r,0,0). Coverage pages use create_alpha_texture
        // (expanded to R8G8B8A8) instead.
        fail("create_texture: R8 is not a brush format; use create_alpha_texture");
        return kInvalidTexture;
    }
    if (format == TexturePixelFormat::RGBA8) {
        return create_rgba_texture(width, height, pixels);
    }
    if (pipeline_linear_ == dg::render::kInvalidPipeline) {
        pipeline_linear_ = create_pipeline(dg::render::FilterMode::Linear);
        if (pipeline_linear_ == dg::render::kInvalidPipeline) {
            return kInvalidTexture;
        }
    }
    if (width == 0 || height == 0 || pixels == nullptr) {
        fail("create_texture: non-zero dimensions and a non-null buffer are required");
        return kInvalidTexture;
    }
    if (width > dg::render::kMaxTextureDimension || height > dg::render::kMaxTextureDimension) {
        fail("create_texture: texture exceeds the d04 maximum texture dimension");
        return kInvalidTexture;
    }
    const dg::render::TextureFormat d04_format =
        static_cast<dg::render::TextureFormat>(static_cast<uint32_t>(format));
    const std::uint64_t required = dg::render::texture_storage_size(width, height, d04_format);
    if (required == 0 || static_cast<std::uint64_t>(size) < required) {
        fail("create_texture: buffer is smaller than the tightly packed texture storage");
        return kInvalidTexture;
    }
    dg::render::TextureDesc desc;
    desc.width = width;
    desc.height = height;
    desc.format = d04_format;
    desc.pixels = pixels;
    desc.pixels_size = static_cast<std::size_t>(required);
    std::string error;
    const dg::render::TextureId id = renderer_.createTexture(desc, &error);
    if (id == dg::render::kInvalidTexture) {
        fail("d04 createTexture failed: " + error);
        return kInvalidTexture;
    }
    textures_.emplace(id, TextureInfo{width, height, true});
    return id;
}

void D04RenderSink::update_rgba_texture(TextureId id, uint32_t width, uint32_t height,
                                        const uint8_t* rgba)
{
    const auto it = textures_.find(id);
    if (id == kInvalidTexture || it == textures_.end()) {
        fail("update_rgba_texture: unknown texture id");
        return;
    }
    if (!it->second.linear) {
        fail("update_rgba_texture: texture id is not an rgba texture");
        return;
    }
    if (it->second.width != width || it->second.height != height) {
        fail("update_rgba_texture: dimensions do not match the existing texture");
        return;
    }
    if (rgba == nullptr) {
        fail("update_rgba_texture: null buffer");
        return;
    }
    std::string error;
    if (!renderer_.updateTexture(id, rgba,
                                 static_cast<std::size_t>(width) * height * 4u, &error)) {
        fail("d04 updateTexture failed: " + error);
    }
}

void D04RenderSink::destroy_texture(TextureId id)
{
    const auto it = textures_.find(id);
    if (id == kInvalidTexture || it == textures_.end()) {
        fail("destroy_texture: unknown texture id");
        return;
    }
    std::string error;
    if (!renderer_.destroyTexture(id, &error)) {
        fail("d04 destroyTexture failed: " + error);
        return;
    }
    textures_.erase(it);
}

void D04RenderSink::draw_textured_quad(const TextQuad& quad)
{
    if (!ready()) {
        fail("draw_textured_quad: d04 pipeline is not ready");
        return;
    }
    const auto it = textures_.find(quad.texture);
    if (quad.texture == kInvalidTexture || it == textures_.end()) {
        fail("draw_textured_quad: unknown texture id");
        return;
    }
    if (!(quad.w > 0.0f) || !(quad.h > 0.0f)) {
        fail("draw_textured_quad: non-positive quad size");
        return;
    }
    const dg::render::Color tint(static_cast<uint8_t>((quad.rgba >> 24) & 0xFFu),
                                 static_cast<uint8_t>((quad.rgba >> 16) & 0xFFu),
                                 static_cast<uint8_t>((quad.rgba >> 8) & 0xFFu),
                                 static_cast<uint8_t>(quad.rgba & 0xFFu));
    const dg::render::Rect dst{quad.x, quad.y, quad.w, quad.h};
    const dg::render::UvRect uv{quad.u0, quad.v0, quad.u1, quad.v1};
    std::string error;
    const dg::render::PipelineId pipeline =
        (it->second.linear && pipeline_linear_ != dg::render::kInvalidPipeline) ? pipeline_linear_
                                                                               : pipeline_;
    if (!renderer_.drawRect(pipeline, quad.texture, dst, tint, uv, &error)) {
        fail("d04 drawRect failed: " + error);
    }
}

void D04RenderSink::draw_textured_quad_corners(const TexturedQuadCorners& quad)
{
    if (!ready()) {
        fail("draw_textured_quad_corners: d04 pipeline is not ready");
        return;
    }
    const auto it = textures_.find(quad.texture);
    if (quad.texture == kInvalidTexture || it == textures_.end()) {
        fail("draw_textured_quad_corners: unknown texture id");
        return;
    }
    // Reject degenerate quads (zero-area after the render transform).
    const float ex = quad.x[1] - quad.x[0];
    const float ey = quad.y[1] - quad.y[0];
    const float fx = quad.x[3] - quad.x[0];
    const float fy = quad.y[3] - quad.y[0];
    if (std::fabs(ex * fy - ey * fx) <= 1e-6f) {
        fail("draw_textured_quad_corners: degenerate quad");
        return;
    }
    const dg::render::Color tint(static_cast<uint8_t>((quad.rgba >> 24) & 0xFFu),
                                 static_cast<uint8_t>((quad.rgba >> 16) & 0xFFu),
                                 static_cast<uint8_t>((quad.rgba >> 8) & 0xFFu),
                                 static_cast<uint8_t>(quad.rgba & 0xFFu));
    const dg::render::PipelineId pipeline =
        (it->second.linear && pipeline_linear_ != dg::render::kInvalidPipeline) ? pipeline_linear_
                                                                               : pipeline_;
    const dg::render::Vertex tl =
        dg::render::make_textured_vertex(quad.x[0], quad.y[0], quad.u[0], quad.v[0], tint);
    const dg::render::Vertex tr =
        dg::render::make_textured_vertex(quad.x[1], quad.y[1], quad.u[1], quad.v[1], tint);
    const dg::render::Vertex br =
        dg::render::make_textured_vertex(quad.x[2], quad.y[2], quad.u[2], quad.v[2], tint);
    const dg::render::Vertex bl =
        dg::render::make_textured_vertex(quad.x[3], quad.y[3], quad.u[3], quad.v[3], tint);
    std::string error;
    if (!renderer_.drawQuad(pipeline, quad.texture, tl, tr, br, bl, &error)) {
        fail("d04 drawQuad failed: " + error);
    }
}

}  // namespace dg::ui
