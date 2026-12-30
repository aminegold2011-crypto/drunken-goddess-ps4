// PS4 GNM RenderBackend implementation (shared host-testable logic).
//
// Contract notes (mirrors software_backend.cpp unless stated):
//   * All validation failures return false / kInvalid* and fill `error`; each
//     validation failure increments stats().rejected_commands.
//   * Device failures (texture creation, frame begin/end, draw) also return
//     false with the device's error message and increment rejected_commands.
//   * endFrame always consumes the active frame, even when the device fails
//     to submit/present, so a retry cannot double-submit a command buffer;
//     stats().frame_index only advances on success.
//   * Public RenderBackend texture uploads are normalized to RGBA8 on the CPU
//     (RGB8 expands to opaque RGBA8). Converted x01 textures in any of the 8
//     GNM formats (rgba8, bgra8, r8, bc1, bc3, bc4, bc5, bc7) are uploaded as
//     their tight mip chain through Ps4GnmTextureBackend; both paths share
//     validate_gnm_texture_upload / plan_gnm_texture (task p24).
//   * Vertex positions are transformed to canonical NDC on the CPU; the
//     backend passes 32-byte Gnm2DVertex batches to the device.
#if defined(_MSC_VER) && !defined(_CRT_SECURE_NO_WARNINGS)
#define _CRT_SECURE_NO_WARNINGS
#endif

#include "render/ps4/ps4_gnm_backend.h"

#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

#if defined(DG_PS4_GNM)
#include "render/ps4/ps4_gnm_device_ps4.h"
#endif

namespace dg::render {

// ---------------------------------------------------------------------------
// Pure helpers
// ---------------------------------------------------------------------------

GnmBlendState map_gnm_blend_state(BlendMode mode) {
  GnmBlendState state;
  if (mode == BlendMode::Alpha) {
    state.enabled = true;
    state.color_func = GnmBlendCombine::Add;
    state.color_src = GnmBlendFactorMode::SrcAlpha;
    state.color_dst = GnmBlendFactorMode::OneMinusSrcAlpha;
    state.separate_alpha = true;
    state.alpha_func = GnmBlendCombine::Add;
    state.alpha_src = GnmBlendFactorMode::One;
    state.alpha_dst = GnmBlendFactorMode::OneMinusSrcAlpha;
  }
  return state;
}

GnmSamplerState map_gnm_sampler_state(FilterMode filter, WrapMode wrap) {
  GnmSamplerState state;
  const GnmFilterMode gnm_filter =
      (filter == FilterMode::Linear) ? GnmFilterMode::Bilinear : GnmFilterMode::Point;
  const GnmWrapMode gnm_wrap =
      (wrap == WrapMode::Repeat) ? GnmWrapMode::Repeat : GnmWrapMode::ClampLastTexel;
  state.xy_min_filter = gnm_filter;
  state.xy_mag_filter = gnm_filter;
  state.wrap_x = gnm_wrap;
  state.wrap_y = gnm_wrap;
  return state;
}

GnmPipelineState map_gnm_pipeline_state(const PipelineDesc& desc) {
  GnmPipelineState state;
  state.blend = map_gnm_blend_state(desc.blend);
  state.sampler = map_gnm_sampler_state(desc.filter, desc.wrap);
  return state;
}

bool pixel_to_ndc(float pixel_x, float pixel_y, std::uint32_t width, std::uint32_t height,
                  float* out_x, float* out_y) {
  if (width == 0 || height == 0) {
    return false;
  }
  const double nx =
      (static_cast<double>(pixel_x) / static_cast<double>(width)) * 2.0 - 1.0;
  const double ny =
      (static_cast<double>(pixel_y) / static_cast<double>(height)) * 2.0 - 1.0;
  if (out_x != nullptr) {
    *out_x = static_cast<float>(nx);
  }
  if (out_y != nullptr) {
    *out_y = static_cast<float>(ny);
  }
  return true;
}

Gnm2DVertex pack_gnm_2d_vertex(const Vertex& v, std::uint32_t width, std::uint32_t height) {
  Gnm2DVertex out;
  float nx = 0.0f;
  float ny = 0.0f;
  if (pixel_to_ndc(v.x, v.y, width, height, &nx, &ny)) {
    out.x = nx;
    out.y = ny;
  }
  out.u = v.u;
  out.v = v.v;
  out.r = v.r;
  out.g = v.g;
  out.b = v.b;
  out.a = v.a;
  return out;
}

void pack_gnm_2d_vertices(const Vertex* vertices, std::size_t count, std::uint32_t width,
                          std::uint32_t height, Gnm2DVertex* out) {
  if (vertices == nullptr || out == nullptr) {
    return;
  }
  for (std::size_t i = 0; i < count; ++i) {
    out[i] = pack_gnm_2d_vertex(vertices[i], width, height);
  }
}

std::uint64_t gnm_required_texture_bytes(std::uint32_t width, std::uint32_t height,
                                         TextureFormat format) {
  const std::uint64_t texels = static_cast<std::uint64_t>(width) *
                               static_cast<std::uint64_t>(height);
  return texels * static_cast<std::uint64_t>(texture_bytes_per_pixel(format));
}

void expand_rgb8_to_rgba8(const std::uint8_t* rgb, std::size_t texel_count, std::uint8_t* rgba) {
  if (rgb == nullptr || rgba == nullptr) {
    return;
  }
  for (std::size_t i = 0; i < texel_count; ++i) {
    rgba[i * 4u + 0] = rgb[i * 3u + 0];
    rgba[i * 4u + 1] = rgb[i * 3u + 1];
    rgba[i * 4u + 2] = rgb[i * 3u + 2];
    rgba[i * 4u + 3] = 255u;
  }
}

void build_gnm_rgba8_upload(std::uint32_t width, std::uint32_t height, TextureFormat format,
                            const void* source, std::vector<std::uint8_t>* out) {
  if (out == nullptr) {
    return;
  }
  const std::size_t texel_count =
      static_cast<std::size_t>(width) * static_cast<std::size_t>(height);
  out->assign(texel_count * 4u, 0u);
  if (source == nullptr || texel_count == 0) {
    return;
  }
  const auto* src = static_cast<const std::uint8_t*>(source);
  if (format == TextureFormat::RGB8) {
    expand_rgb8_to_rgba8(src, texel_count, out->data());
  } else {
    std::memcpy(out->data(), src, texel_count * 4u);
  }
}

bool validate_gnm_texture_upload(const GnmTextureUpload& upload, ps4::GnmTexturePlan* out_plan,
                                 const std::uint8_t** out_pixels, std::size_t* out_pixels_size,
                                 std::string* error) {
  ps4::GnmTexturePlan plan;
  if (!ps4::plan_gnm_texture(upload.format, upload.srgb, upload.width, upload.height,
                             upload.mip_count, &plan, error)) {
    return false;
  }
  const std::uint64_t tight = plan.tight_size;
  const bool rgba8_legacy_fields =
      upload.format == ps4::GnmTextureFormat::Rgba8 && upload.mip_count == 1 &&
      upload.rgba8 != nullptr;
  if (rgba8_legacy_fields && static_cast<std::uint64_t>(upload.size) != tight) {
    set_error(error, "ps4 gnm texture: legacy RGBA8 upload is " +
                         std::to_string(upload.size) + " bytes, expected width*height*4 = " +
                         std::to_string(tight));
    return false;
  }
  const std::uint8_t* pixels = nullptr;
  std::size_t pixels_size = 0;
  if (upload.pixels != nullptr) {
    if (static_cast<std::uint64_t>(upload.pixels_size) != tight) {
      set_error(error, "ps4 gnm texture: upload pixel payload is " +
                           std::to_string(upload.pixels_size) +
                           " bytes, planned tight mip chain is " + std::to_string(tight) +
                           " bytes");
      return false;
    }
    pixels = upload.pixels;
    pixels_size = upload.pixels_size;
  } else if (rgba8_legacy_fields) {
    pixels = upload.rgba8;
    pixels_size = upload.size;
  } else {
    set_error(error, "ps4 gnm texture: upload has no tight pixel payload for format " +
                         std::string(ps4::gnm_texture_format_name(upload.format)));
    return false;
  }
  if (out_plan != nullptr) {
    *out_plan = std::move(plan);
  }
  if (out_pixels != nullptr) {
    *out_pixels = pixels;
  }
  if (out_pixels_size != nullptr) {
    *out_pixels_size = pixels_size;
  }
  return true;
}

std::string default_ps4_shader_dir() {
  if (const char* env = std::getenv("DG_PS4_SHADER_DIR"); env != nullptr && env[0] != '\0') {
    return std::string(env);
  }
#if defined(DG_PS4_DEFAULT_SHADER_DIR)
  return std::string(DG_PS4_DEFAULT_SHADER_DIR);
#else
  return std::string(kDefaultPs4ShaderDir);
#endif
}

namespace {

bool valid_blend(BlendMode mode) { return mode == BlendMode::None || mode == BlendMode::Alpha; }
bool valid_filter(FilterMode mode) {
  return mode == FilterMode::Nearest || mode == FilterMode::Linear;
}
bool valid_wrap(WrapMode mode) { return mode == WrapMode::Clamp || mode == WrapMode::Repeat; }

struct TextureRecord {
  std::uint64_t device_handle = 0;
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  TextureFormat format = TextureFormat::RGBA8;  // public RGBA8/RGB8 source format
  ps4::GnmTextureFormat gnm_format = ps4::GnmTextureFormat::Rgba8;
  bool srgb = false;
  std::uint32_t mip_count = 1;
  bool public_api = true;  // created through RenderBackend::createTexture
  ps4::GnmTexturePlan plan{};
};

struct PipelineRecord {
  PipelineDesc desc{};
  GnmPipelineState state{};
};

class Ps4GnmBackend final : public RenderBackend, public Ps4GnmTextureBackend {
 public:
  explicit Ps4GnmBackend(std::unique_ptr<Ps4GnmDevice> device)
      : device_(std::move(device)) {}

  BackendKind kind() const override { return BackendKind::Ps4Gcm; }
  const char* name() const override { return "ps4-gnm"; }

  BackendCapabilities capabilities() const override {
    BackendCapabilities caps;
    caps.supports_capture = false;  // tiled RT readback needs sceGpa detiling
    caps.supports_textures = true;
    caps.supports_resize = true;
    caps.max_texture_dimension = kMaxTextureDimension;
    return caps;
  }

  bool initialize(const RendererConfig& config, std::string* error) override {
    if (initialized_) {
      set_error(error, "ps4 gnm backend is already initialized");
      return false;
    }
    if (config.width == 0 || config.height == 0 || config.width > kMaxRenderDimension ||
        config.height > kMaxRenderDimension) {
      set_error(error, "invalid renderer dimensions for ps4 gnm backend");
      return false;
    }
    if (!device_) {
      set_error(error, "ps4 gnm backend has no device");
      return false;
    }
    GnmDeviceConfig device_config;
    device_config.width = config.width;
    device_config.height = config.height;
    device_config.msaa_samples = config.msaa_samples;
    device_config.vsync = config.vsync;
    device_config.title = config.title;
    device_config.shader_dir = default_ps4_shader_dir();
    std::string device_error;
    if (!device_->initialize(device_config, &device_error)) {
      set_error(error, device_error.empty() ? std::string("ps4 gnm device initialization failed")
                                            : device_error);
      return false;
    }
    width_ = config.width;
    height_ = config.height;
    textures_.clear();
    pipelines_.clear();
    vertex_scratch_.clear();
    upload_scratch_.clear();
    next_texture_id_ = 1;
    next_pipeline_id_ = 1;
    in_frame_ = false;
    last_clear_color_ = Color::black();
    stats_ = RenderStats{};
    stats_.backend = BackendKind::Ps4Gcm;
    initialized_ = true;
    return true;
  }

  void shutdown() override {
    if (device_) {
      device_->shutdown();
    }
    initialized_ = false;
    in_frame_ = false;
    textures_.clear();
    pipelines_.clear();
    vertex_scratch_.clear();
    upload_scratch_.clear();
  }

  bool isInitialized() const override { return initialized_; }

  bool resize(std::uint32_t width, std::uint32_t height, std::string* error) override {
    if (!check_initialized(error)) {
      return false;
    }
    if (in_frame_) {
      return reject(error, "cannot resize while a frame is active");
    }
    if (width == 0 || height == 0 || width > kMaxRenderDimension ||
        height > kMaxRenderDimension) {
      return reject(error, "invalid resize dimensions for ps4 gnm backend");
    }
    std::string device_error;
    if (!device_->resize(width, height, &device_error)) {
      stats_.rejected_commands += 1;
      set_error(error, device_error.empty() ? std::string("ps4 gnm device resize failed")
                                            : device_error);
      if (!device_->isInitialized()) {
        // The device tore itself down after a partial resize failure; keep the
        // backend state consistent with it.
        initialized_ = false;
        in_frame_ = false;
        textures_.clear();
        pipelines_.clear();
      }
      return false;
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
    const std::uint64_t required =
        gnm_required_texture_bytes(desc.width, desc.height, desc.format);
    if (desc.pixels != nullptr &&
        static_cast<std::uint64_t>(desc.pixels_size) < required) {
      reject(error, "texture initial data buffer is smaller than width*height*bpp");
      return kInvalidTexture;
    }
    if (next_texture_id_ == 0) {
      reject(error, "texture handle space exhausted");
      return kInvalidTexture;
    }

    build_gnm_rgba8_upload(desc.width, desc.height, desc.format, desc.pixels, &upload_scratch_);
    ps4::GnmTexturePlan plan;
    std::string plan_error;
    if (!ps4::plan_gnm_texture(ps4::GnmTextureFormat::Rgba8, false, desc.width, desc.height, 1,
                               &plan, &plan_error)) {
      stats_.rejected_commands += 1;
      set_error(error, plan_error);
      return kInvalidTexture;
    }
    GnmTextureUpload upload;
    upload.width = desc.width;
    upload.height = desc.height;
    upload.rgba8 = upload_scratch_.data();
    upload.size = upload_scratch_.size();
    upload.format = ps4::GnmTextureFormat::Rgba8;
    upload.srgb = false;
    upload.mip_count = 1;
    upload.pixels = upload_scratch_.data();
    upload.pixels_size = upload_scratch_.size();
    return create_texture_with_plan(upload, plan, desc.format, true, error);
  }

  TextureId createGnmTexture(const GnmTextureDesc& desc, std::string* error) override {
    if (!check_initialized(error)) {
      return kInvalidTexture;
    }
    ps4::GnmTexturePlan plan;
    std::string plan_error;
    if (!ps4::plan_gnm_texture(desc.format, desc.srgb, desc.width, desc.height, desc.mip_count,
                               &plan, &plan_error)) {
      stats_.rejected_commands += 1;
      set_error(error, plan_error);
      return kInvalidTexture;
    }
    if (desc.pixels != nullptr &&
        static_cast<std::uint64_t>(desc.pixels_size) < plan.tight_size) {
      reject(error, "texture initial data buffer is smaller than planned tight mip chain");
      return kInvalidTexture;
    }
    if (next_texture_id_ == 0) {
      reject(error, "texture handle space exhausted");
      return kInvalidTexture;
    }
    const std::uint8_t* payload = desc.pixels;
    if (payload == nullptr) {
      upload_scratch_.assign(static_cast<std::size_t>(plan.tight_size), 0u);
      payload = upload_scratch_.data();
    }
    GnmTextureUpload upload;
    upload.width = desc.width;
    upload.height = desc.height;
    upload.format = desc.format;
    upload.srgb = desc.srgb;
    upload.mip_count = desc.mip_count;
    upload.pixels = payload;
    upload.pixels_size = static_cast<std::size_t>(plan.tight_size);
    if (desc.format == ps4::GnmTextureFormat::Rgba8 && desc.mip_count == 1) {
      upload.rgba8 = payload;
      upload.size = upload.pixels_size;
    }
    return create_texture_with_plan(upload, plan, TextureFormat::RGBA8, false, error);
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
    if (!it->second.public_api) {
      return reject(error, "texture was created through the extended GNM texture API");
    }
    const std::uint64_t required =
        gnm_required_texture_bytes(it->second.width, it->second.height, it->second.format);
    if (pixels == nullptr || static_cast<std::uint64_t>(bytes) < required) {
      return reject(error, "texture update buffer is null or too small");
    }
    build_gnm_rgba8_upload(it->second.width, it->second.height, it->second.format, pixels,
                           &upload_scratch_);
    GnmTextureUpload upload;
    upload.width = it->second.width;
    upload.height = it->second.height;
    upload.rgba8 = upload_scratch_.data();
    upload.size = upload_scratch_.size();
    upload.format = ps4::GnmTextureFormat::Rgba8;
    upload.srgb = false;
    upload.mip_count = 1;
    upload.pixels = upload_scratch_.data();
    upload.pixels_size = upload_scratch_.size();
    std::string device_error;
    if (!device_->updateTexture(it->second.device_handle, upload, &device_error)) {
      stats_.rejected_commands += 1;
      set_error(error, device_error.empty() ? std::string("ps4 gnm texture update failed")
                                            : device_error);
      return false;
    }
    return true;
  }

  bool updateGnmTexture(TextureId texture, const void* pixels, std::size_t bytes,
                        std::string* error) override {
    if (!check_initialized(error)) {
      return false;
    }
    const auto it = textures_.find(texture);
    if (it == textures_.end()) {
      return reject(error, "invalid texture handle");
    }
    const TextureRecord& record = it->second;
    if (pixels == nullptr ||
        static_cast<std::uint64_t>(bytes) != record.plan.tight_size) {
      return reject(error, "texture update buffer is null or does not match the planned tight "
                           "mip chain size");
    }
    GnmTextureUpload upload;
    upload.width = record.width;
    upload.height = record.height;
    upload.format = record.gnm_format;
    upload.srgb = record.srgb;
    upload.mip_count = record.mip_count;
    upload.pixels = static_cast<const std::uint8_t*>(pixels);
    upload.pixels_size = bytes;
    if (record.gnm_format == ps4::GnmTextureFormat::Rgba8 && record.mip_count == 1) {
      upload.rgba8 = upload.pixels;
      upload.size = bytes;
    }
    std::string device_error;
    if (!device_->updateTexture(record.device_handle, upload, &device_error)) {
      stats_.rejected_commands += 1;
      set_error(error, device_error.empty() ? std::string("ps4 gnm texture update failed")
                                            : device_error);
      return false;
    }
    return true;
  }

  ps4::GnmTextureMemoryAccount gnmTextureMemory() const override {
    ps4::GnmTextureMemoryAccount account;
    for (const auto& entry : textures_) {
      account.add(entry.second.plan);
    }
    return account;
  }

  ps4::GnmTexturePlan gnmTexturePlan(TextureId texture) const override {
    const auto it = textures_.find(texture);
    if (it == textures_.end()) {
      return ps4::GnmTexturePlan{};
    }
    return it->second.plan;
  }

  bool destroyTexture(TextureId texture, std::string* error) override {
    if (!check_initialized(error)) {
      return false;
    }
    const auto it = textures_.find(texture);
    if (it == textures_.end()) {
      return reject(error, "invalid texture handle");
    }
    device_->destroyTexture(it->second.device_handle);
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
    PipelineRecord record;
    record.desc = desc;
    record.state = map_gnm_pipeline_state(desc);
    const PipelineId id = next_pipeline_id_++;
    pipelines_.emplace(id, record);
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
    std::string device_error;
    if (!device_->beginFrame(clear_color, &device_error)) {
      stats_.rejected_commands += 1;
      set_error(error, device_error.empty() ? std::string("ps4 gnm frame begin failed")
                                            : device_error);
      return false;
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
    std::string device_error;
    if (!device_->endFrame(&device_error)) {
      stats_.rejected_commands += 1;
      set_error(error, device_error.empty() ? std::string("ps4 gnm frame end failed")
                                            : device_error);
      return false;
    }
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
    const auto pipe_it = pipelines_.find(pipeline);
    if (pipe_it == pipelines_.end()) {
      return reject(error, "invalid pipeline handle");
    }
    std::uint64_t texture_handle = kGnmFallbackTextureHandle;
    if (texture != kInvalidTexture) {
      const auto tex_it = textures_.find(texture);
      if (tex_it == textures_.end()) {
        return reject(error, "invalid texture handle");
      }
      texture_handle = tex_it->second.device_handle;
    }

    vertex_scratch_.resize(vertex_count);
    pack_gnm_2d_vertices(vertices, vertex_count, width_, height_, vertex_scratch_.data());

    GnmDrawBatch batch;
    batch.vertices = vertex_scratch_.data();
    batch.vertex_count = vertex_count;
    batch.state = pipe_it->second.state;
    batch.texture_handle = texture_handle;
    std::string device_error;
    if (!device_->draw(batch, &device_error)) {
      stats_.rejected_commands += 1;
      set_error(error, device_error.empty() ? std::string("ps4 gnm draw failed") : device_error);
      return false;
    }
    stats_.draw_calls += 1;
    stats_.vertices += vertex_count;
    stats_.triangles += vertex_count / 3u;
    return true;
  }

  bool captureFrame(std::vector<std::uint8_t>& rgba_out, std::string* error) const override {
    if (!initialized_) {
      rgba_out.clear();
      set_error(error, "ps4 gnm backend is not initialized");
      return false;
    }
    return device_->captureFrame(rgba_out, error);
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
      set_error(error, "ps4 gnm backend is not initialized");
      return false;
    }
    return true;
  }

  bool reject(std::string* error, const char* message) {
    stats_.rejected_commands += 1;
    set_error(error, message);
    return false;
  }

  TextureId create_texture_with_plan(const GnmTextureUpload& upload,
                                     const ps4::GnmTexturePlan& plan,
                                     TextureFormat public_format, bool public_api,
                                     std::string* error) {
    std::uint64_t device_handle = 0;
    std::string device_error;
    if (!device_->createTexture(upload, &device_handle, &device_error)) {
      stats_.rejected_commands += 1;
      set_error(error, device_error.empty() ? std::string("ps4 gnm texture creation failed")
                                            : device_error);
      return kInvalidTexture;
    }
    if (device_handle == 0) {
      reject(error, "ps4 gnm device returned an invalid texture handle");
      return kInvalidTexture;
    }
    TextureRecord record;
    record.device_handle = device_handle;
    record.width = upload.width;
    record.height = upload.height;
    record.format = public_format;
    record.gnm_format = upload.format;
    record.srgb = upload.srgb;
    record.mip_count = upload.mip_count;
    record.public_api = public_api;
    record.plan = plan;
    const TextureId id = next_texture_id_++;
    textures_.emplace(id, record);
    stats_.texture_creates += 1;
    return id;
  }

  std::unique_ptr<Ps4GnmDevice> device_;
  bool initialized_ = false;
  bool in_frame_ = false;
  std::uint32_t width_ = 0;
  std::uint32_t height_ = 0;
  std::uint32_t next_texture_id_ = 1;
  std::uint32_t next_pipeline_id_ = 1;
  Color last_clear_color_ = Color::black();
  std::unordered_map<TextureId, TextureRecord> textures_;
  std::unordered_map<PipelineId, PipelineRecord> pipelines_;
  std::vector<Gnm2DVertex> vertex_scratch_;
  std::vector<std::uint8_t> upload_scratch_;
  RenderStats stats_{};
};

}  // namespace

std::unique_ptr<RenderBackend> createPs4GnmBackendWithDevice(
    std::unique_ptr<Ps4GnmDevice> device) {
  if (!device) {
    return nullptr;
  }
  return std::make_unique<Ps4GnmBackend>(std::move(device));
}

#if defined(DG_PS4_GNM)
std::unique_ptr<RenderBackend> createPs4GcmBackend() {
  return createPs4GnmBackendWithDevice(createPs4GnmDevice());
}
#endif

}  // namespace dg::render
