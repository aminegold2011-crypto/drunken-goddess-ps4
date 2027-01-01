#include "render/renderer.h"

#include <utility>

#include "render/backend.h"
#include "render/image_io.h"

namespace dg::render {

const char* to_string(BackendKind kind) {
  switch (kind) {
    case BackendKind::Null:
      return "null";
    case BackendKind::Software:
      return "software";
    case BackendKind::Ps4Gcm:
      return "ps4-gcm";
    case BackendKind::Ps4Vulkan:
      return "ps4-vulkan";
  }
  return "unknown";
}

const char* to_string(TextureFormat format) {
  switch (format) {
    case TextureFormat::RGBA8:
      return "RGBA8";
    case TextureFormat::RGB8:
      return "RGB8";
    case TextureFormat::BGRA8:
      return "BGRA8";
    case TextureFormat::R8:
      return "R8";
    case TextureFormat::BC1:
      return "BC1";
    case TextureFormat::BC3:
      return "BC3";
    case TextureFormat::BC7:
      return "BC7";
  }
  return "unknown";
}

const char* to_string(ImageFormat format) {
  switch (format) {
    case ImageFormat::Auto:
      return "auto";
    case ImageFormat::Ppm:
      return "ppm";
    case ImageFormat::Png:
      return "png";
  }
  return "unknown";
}

namespace {

const char* missing_backend_hint(BackendKind kind) {
  switch (kind) {
    case BackendKind::Ps4Gcm:
      return "PS4 GCM backend is not available in this host build "
             "(implement createPs4GcmBackend in src/render/ps4/ps4_gcm_hooks.cpp)";
    case BackendKind::Ps4Vulkan:
      return "PS4 Vulkan backend is not available in this host build "
             "(implement createPs4VulkanBackend in src/render/ps4/ps4_vulkan_hooks.cpp)";
    case BackendKind::Null:
    case BackendKind::Software:
      return "renderer backend factory returned null";
  }
  return "unknown renderer backend kind";
}

}  // namespace

std::unique_ptr<RenderBackend> createBackend(BackendKind kind) {
  switch (kind) {
    case BackendKind::Null:
      return createNullBackend();
    case BackendKind::Software:
      return createSoftwareBackend();
    case BackendKind::Ps4Gcm:
      return createPs4GcmBackend();
    case BackendKind::Ps4Vulkan:
      return createPs4VulkanBackend();
  }
  return nullptr;
}

const char* backend_kind_name(BackendKind kind) { return to_string(kind); }

Renderer::Renderer() = default;
Renderer::~Renderer() { shutdown(); }
Renderer::Renderer(Renderer&&) noexcept = default;
Renderer& Renderer::operator=(Renderer&&) noexcept = default;

bool Renderer::initialize(const RendererConfig& config, std::string* error) {
  if (backend_ != nullptr) {
    set_error(error, "renderer is already initialized");
    return false;
  }
  if (config.width == 0 || config.height == 0) {
    set_error(error, "renderer dimensions must be non-zero");
    return false;
  }
  if (config.width > kMaxRenderDimension || config.height > kMaxRenderDimension) {
    set_error(error, "renderer dimensions exceed kMaxRenderDimension (16384)");
    return false;
  }
  if (config.msaa_samples == 0 || config.msaa_samples > 8) {
    set_error(error, "msaa_samples must be in [1, 8]");
    return false;
  }

  std::unique_ptr<RenderBackend> backend = createBackend(config.backend);
  if (backend == nullptr) {
    set_error(error, missing_backend_hint(config.backend));
    return false;
  }
  if (!backend->initialize(config, error)) {
    return false;
  }
  backend_ = std::move(backend);
  config_ = config;
  return true;
}

void Renderer::shutdown() {
  if (backend_ != nullptr) {
    backend_->shutdown();
    backend_.reset();
  }
  config_ = RendererConfig{};
}

bool Renderer::isInitialized() const { return backend_ != nullptr && backend_->isInitialized(); }

BackendKind Renderer::backendKind() const {
  return backend_ != nullptr ? backend_->kind() : BackendKind::Null;
}

const char* Renderer::backendName() const { return backend_ != nullptr ? backend_->name() : "none"; }

BackendCapabilities Renderer::capabilities() const {
  return backend_ != nullptr ? backend_->capabilities() : BackendCapabilities{};
}

std::uint32_t Renderer::width() const {
  return backend_ != nullptr ? backend_->stats().width : 0u;
}

std::uint32_t Renderer::height() const {
  return backend_ != nullptr ? backend_->stats().height : 0u;
}

bool Renderer::resize(std::uint32_t width, std::uint32_t height, std::string* error) {
  if (!isInitialized()) {
    set_error(error, "renderer is not initialized");
    return false;
  }
  return backend_->resize(width, height, error);
}

bool Renderer::beginFrame(Color clear_color, std::string* error) {
  if (!isInitialized()) {
    set_error(error, "renderer is not initialized");
    return false;
  }
  return backend_->beginFrame(clear_color, error);
}

bool Renderer::endFrame(std::string* error) {
  if (!isInitialized()) {
    set_error(error, "renderer is not initialized");
    return false;
  }
  return backend_->endFrame(error);
}

bool Renderer::inFrame() const {
  return backend_ != nullptr && backend_->stats().in_frame;
}

TextureId Renderer::createTexture(const TextureDesc& desc, std::string* error) {
  if (!isInitialized()) {
    set_error(error, "renderer is not initialized");
    return kInvalidTexture;
  }
  return backend_->createTexture(desc, error);
}

bool Renderer::updateTexture(TextureId texture, const void* pixels, std::size_t bytes,
                             std::string* error) {
  if (!isInitialized()) {
    set_error(error, "renderer is not initialized");
    return false;
  }
  return backend_->updateTexture(texture, pixels, bytes, error);
}

bool Renderer::destroyTexture(TextureId texture, std::string* error) {
  if (!isInitialized()) {
    set_error(error, "renderer is not initialized");
    return false;
  }
  return backend_->destroyTexture(texture, error);
}

PipelineId Renderer::createPipeline(const PipelineDesc& desc, std::string* error) {
  if (!isInitialized()) {
    set_error(error, "renderer is not initialized");
    return kInvalidPipeline;
  }
  return backend_->createPipeline(desc, error);
}

bool Renderer::destroyPipeline(PipelineId pipeline, std::string* error) {
  if (!isInitialized()) {
    set_error(error, "renderer is not initialized");
    return false;
  }
  return backend_->destroyPipeline(pipeline, error);
}

bool Renderer::drawTriangles(PipelineId pipeline, TextureId texture, const Vertex* vertices,
                             std::size_t vertex_count, std::string* error) {
  if (!isInitialized()) {
    set_error(error, "renderer is not initialized");
    return false;
  }
  return backend_->drawTriangles(pipeline, texture, vertices, vertex_count, error);
}

bool Renderer::drawTriangle(PipelineId pipeline, TextureId texture, const Vertex& a, const Vertex& b,
                            const Vertex& c, std::string* error) {
  const Vertex vertices[3] = {a, b, c};
  return drawTriangles(pipeline, texture, vertices, 3, error);
}

bool Renderer::drawQuad(PipelineId pipeline, TextureId texture, const Vertex& top_left,
                        const Vertex& top_right, const Vertex& bottom_right,
                        const Vertex& bottom_left, std::string* error) {
  const Vertex vertices[6] = {top_left,  top_right,   bottom_right,
                              top_left,  bottom_right, bottom_left};
  return drawTriangles(pipeline, texture, vertices, 6, error);
}

bool Renderer::drawRect(PipelineId pipeline, TextureId texture, const Rect& dst, Color tint,
                        const UvRect& uv, std::string* error) {
  if (!(dst.width > 0.0f) || !(dst.height > 0.0f)) {
    set_error(error, "drawRect requires positive width and height");
    return false;
  }
  const float x0 = dst.x;
  const float y0 = dst.y;
  const float x1 = dst.x + dst.width;
  const float y1 = dst.y + dst.height;
  const Vertex tl = make_textured_vertex(x0, y0, uv.u0, uv.v0, tint);
  const Vertex tr = make_textured_vertex(x1, y0, uv.u1, uv.v0, tint);
  const Vertex br = make_textured_vertex(x1, y1, uv.u1, uv.v1, tint);
  const Vertex bl = make_textured_vertex(x0, y1, uv.u0, uv.v1, tint);
  return drawQuad(pipeline, texture, tl, tr, br, bl, error);
}

bool Renderer::captureFrame(std::vector<std::uint8_t>& rgba_out, std::string* error) const {
  if (!isInitialized()) {
    set_error(error, "renderer is not initialized");
    return false;
  }
  return backend_->captureFrame(rgba_out, error);
}

bool Renderer::saveScreenshot(const std::string& path, ImageFormat format, std::string* error) const {
  if (!isInitialized()) {
    set_error(error, "renderer is not initialized");
    return false;
  }
  std::vector<std::uint8_t> rgba;
  if (!backend_->captureFrame(rgba, error)) {
    return false;
  }
  const RenderStats st = backend_->stats();
  return write_screenshot(path, rgba.data(), rgba.size(), st.width, st.height, format, error);
}

RenderStats Renderer::stats() const {
  return backend_ != nullptr ? backend_->stats() : RenderStats{};
}

}  // namespace dg::render
