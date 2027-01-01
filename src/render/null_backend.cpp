// Headless null backend: validates API usage, tracks draw calls/resources and
// reports statistics without allocating a framebuffer or rasterizing pixels.
#include <cstddef>
#include <cstdint>
#include <string>
#include <unordered_map>
#include <utility>

#include "render/backend.h"

namespace dg::render {
namespace {

bool valid_blend(BlendMode mode) { return mode == BlendMode::None || mode == BlendMode::Alpha; }
bool valid_filter(FilterMode mode) {
  return mode == FilterMode::Nearest || mode == FilterMode::Linear;
}
bool valid_wrap(WrapMode mode) { return mode == WrapMode::Clamp || mode == WrapMode::Repeat; }

struct NullTexture {
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  TextureFormat format = TextureFormat::RGBA8;
};

class NullBackend final : public RenderBackend {
 public:
  BackendKind kind() const override { return BackendKind::Null; }
  const char* name() const override { return "null"; }

  BackendCapabilities capabilities() const override {
    BackendCapabilities caps;
    caps.supports_capture = false;
    caps.supports_textures = true;
    caps.supports_resize = true;
    caps.max_texture_dimension = kMaxTextureDimension;
    return caps;
  }

  bool initialize(const RendererConfig& config, std::string* error) override {
    if (initialized_) {
      set_error(error, "null backend is already initialized");
      return false;
    }
    if (config.width == 0 || config.height == 0 || config.width > kMaxRenderDimension ||
        config.height > kMaxRenderDimension) {
      set_error(error, "invalid renderer dimensions for null backend");
      return false;
    }
    initialized_ = true;
    in_frame_ = false;
    width_ = config.width;
    height_ = config.height;
    next_texture_id_ = 1;
    next_pipeline_id_ = 1;
    textures_.clear();
    pipelines_.clear();
    stats_ = RenderStats{};
    stats_.backend = BackendKind::Null;
    return true;
  }

  void shutdown() override {
    initialized_ = false;
    in_frame_ = false;
    textures_.clear();
    pipelines_.clear();
  }

  bool isInitialized() const override { return initialized_; }

  bool resize(std::uint32_t width, std::uint32_t height, std::string* error) override {
    if (!check_initialized(error)) {
      return false;
    }
    if (in_frame_) {
      return reject(error, "cannot resize while a frame is active");
    }
    if (width == 0 || height == 0 || width > kMaxRenderDimension || height > kMaxRenderDimension) {
      return reject(error, "invalid resize dimensions for null backend");
    }
    width_ = width;
    height_ = height;
    stats_.resizes += 1;
    return true;
  }

  TextureId createTexture(const TextureDesc& desc, std::string* error) override {
    if (!check_initialized(error)) {
      return kInvalidTexture;
    }
    if (desc.width == 0 || desc.height == 0 || desc.width > kMaxTextureDimension ||
        desc.height > kMaxTextureDimension) {
      reject(error, "invalid texture dimensions");
      return kInvalidTexture;
    }
    if (desc.format != TextureFormat::RGBA8 && desc.format != TextureFormat::RGB8) {
      reject(error, "unsupported texture format");
      return kInvalidTexture;
    }
    const std::uint64_t required = static_cast<std::uint64_t>(desc.width) * desc.height *
                                   texture_bytes_per_pixel(desc.format);
    if (desc.pixels != nullptr && desc.pixels_size < required) {
      reject(error, "texture initial data buffer is smaller than width*height*bpp");
      return kInvalidTexture;
    }
    if (next_texture_id_ == 0) {
      reject(error, "texture handle space exhausted");
      return kInvalidTexture;
    }
    const TextureId id = next_texture_id_++;
    textures_.emplace(id, NullTexture{desc.width, desc.height, desc.format});
    stats_.texture_creates += 1;
    return id;
  }

  bool updateTexture(TextureId texture, const void* pixels, std::size_t bytes,
                     std::string* error) override {
    if (!check_initialized(error)) {
      return false;
    }
    const auto it = textures_.find(texture);
    if (it == textures_.end()) {
      return reject(error, "invalid texture handle");
    }
    const std::uint64_t required = static_cast<std::uint64_t>(it->second.width) *
                                   it->second.height *
                                   texture_bytes_per_pixel(it->second.format);
    if (pixels == nullptr || bytes < required) {
      return reject(error, "texture update buffer is null or too small");
    }
    return true;
  }

  bool destroyTexture(TextureId texture, std::string* error) override {
    if (!check_initialized(error)) {
      return false;
    }
    const auto it = textures_.find(texture);
    if (it == textures_.end()) {
      return reject(error, "invalid texture handle");
    }
    textures_.erase(it);
    stats_.texture_destroys += 1;
    return true;
  }

  PipelineId createPipeline(const PipelineDesc& desc, std::string* error) override {
    if (!check_initialized(error)) {
      return kInvalidPipeline;
    }
    if (desc.topology != PrimitiveTopology::TriangleList) {
      reject(error, "unsupported pipeline topology (only TriangleList is defined)");
      return kInvalidPipeline;
    }
    if (!valid_blend(desc.blend) || !valid_filter(desc.filter) || !valid_wrap(desc.wrap)) {
      reject(error, "invalid pipeline blend/filter/wrap mode");
      return kInvalidPipeline;
    }
    if (next_pipeline_id_ == 0) {
      reject(error, "pipeline handle space exhausted");
      return kInvalidPipeline;
    }
    const PipelineId id = next_pipeline_id_++;
    pipelines_.emplace(id, desc);
    stats_.pipeline_creates += 1;
    return id;
  }

  bool destroyPipeline(PipelineId pipeline, std::string* error) override {
    if (!check_initialized(error)) {
      return false;
    }
    const auto it = pipelines_.find(pipeline);
    if (it == pipelines_.end()) {
      return reject(error, "invalid pipeline handle");
    }
    pipelines_.erase(it);
    stats_.pipeline_destroys += 1;
    return true;
  }

  bool beginFrame(Color clear_color, std::string* error) override {
    if (!check_initialized(error)) {
      return false;
    }
    if (in_frame_) {
      return reject(error, "beginFrame called while a frame is already active");
    }
    in_frame_ = true;
    last_clear_color_ = clear_color;
    stats_.frames_begun += 1;
    return true;
  }

  bool endFrame(std::string* error) override {
    if (!check_initialized(error)) {
      return false;
    }
    if (!in_frame_) {
      return reject(error, "endFrame called without a matching beginFrame");
    }
    in_frame_ = false;
    stats_.frame_index += 1;
    return true;
  }

  bool drawTriangles(PipelineId pipeline, TextureId texture, const Vertex* vertices,
                     std::size_t vertex_count, std::string* error) override {
    if (!check_initialized(error)) {
      return false;
    }
    if (!in_frame_) {
      return reject(error, "drawTriangles called outside beginFrame/endFrame");
    }
    if (vertices == nullptr || vertex_count == 0 || (vertex_count % 3u) != 0u) {
      return reject(error, "drawTriangles requires non-null vertices and a positive multiple of 3");
    }
    if (pipelines_.find(pipeline) == pipelines_.end()) {
      return reject(error, "invalid pipeline handle");
    }
    if (texture != kInvalidTexture && textures_.find(texture) == textures_.end()) {
      return reject(error, "invalid texture handle");
    }
    stats_.draw_calls += 1;
    stats_.vertices += vertex_count;
    stats_.triangles += vertex_count / 3u;
    return true;
  }

  bool captureFrame(std::vector<std::uint8_t>& rgba_out, std::string* error) const override {
    rgba_out.clear();
    set_error(error,
              "null backend does not store pixels; use the software backend for capture/screenshots");
    return false;
  }

  RenderStats stats() const override {
    RenderStats out = stats_;
    out.width = width_;
    out.height = height_;
    out.in_frame = in_frame_;
    out.last_clear_color = last_clear_color_;
    out.live_textures = static_cast<std::uint32_t>(textures_.size());
    out.live_pipelines = static_cast<std::uint32_t>(pipelines_.size());
    return out;
  }

 private:
  bool check_initialized(std::string* error) {
    if (!initialized_) {
      set_error(error, "null backend is not initialized");
      return false;
    }
    return true;
  }

  bool reject(std::string* error, const char* message) {
    stats_.rejected_commands += 1;
    set_error(error, message);
    return false;
  }

  bool initialized_ = false;
  bool in_frame_ = false;
  std::uint32_t width_ = 0;
  std::uint32_t height_ = 0;
  std::uint32_t next_texture_id_ = 1;
  std::uint32_t next_pipeline_id_ = 1;
  Color last_clear_color_ = Color::black();
  std::unordered_map<TextureId, NullTexture> textures_;
  std::unordered_map<PipelineId, PipelineDesc> pipelines_;
  RenderStats stats_{};
};

}  // namespace

std::unique_ptr<RenderBackend> createNullBackend() { return std::make_unique<NullBackend>(); }

}  // namespace dg::render
