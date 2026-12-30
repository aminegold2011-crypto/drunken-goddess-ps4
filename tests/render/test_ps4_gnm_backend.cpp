// Host unit tests for the PS4 GNM RenderBackend shared logic (task s06).
//
#if defined(_MSC_VER) && !defined(_CRT_SECURE_NO_WARNINGS)
#define _CRT_SECURE_NO_WARNINGS
#endif
//
// The real PS4 device (ps4_gnm_device_ps4.cpp, OpenGNM + OpenOrbis) cannot run
// on a host, so these tests drive Ps4GnmBackend through a fake Ps4GnmDevice
// that records every init/resize/texture/frame/draw call and can inject
// failures. Pure helpers (blend/sampler mapping, pixel->NDC, vertex packing,
// RGB8->RGBA8 expansion) are tested directly.
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <memory>
#include <string>
#include <unordered_map>
#include <vector>

#include "render/backend.h"
#include "render/ps4/ps4_gnm_backend.h"
#include "render/ps4/ps4_gnm_device.h"
#include "render/ps4/ps4_gnm_device_ps4.h"

using namespace dg::render;

namespace {

int g_checks = 0;
int g_failures = 0;

#define CHECK(expr)                                                                         \
  do {                                                                                      \
    ++g_checks;                                                                             \
    if (!(expr)) {                                                                          \
      ++g_failures;                                                                         \
      std::cerr << "FAIL " << __FILE__ << ":" << __LINE__ << ": " << #expr << "\n";        \
    }                                                                                       \
  } while (0)

#define CHECK_EQ(actual, expected)                                                          \
  do {                                                                                      \
    ++g_checks;                                                                             \
    const auto a_ = static_cast<long long>(actual);                                         \
    const auto e_ = static_cast<long long>(expected);                                       \
    if (!(a_ == e_)) {                                                                      \
      ++g_failures;                                                                         \
      std::cerr << "FAIL " << __FILE__ << ":" << __LINE__ << ": " << #actual << " == "      \
                << #expected << " (got " << a_ << ", expected " << e_ << ")\n";            \
    }                                                                                       \
  } while (0)

bool near(float a, float b, float eps = 1e-5f) {
  return std::fabs(a - b) <= eps;
}

struct FakeTexture {
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  // Tight pixel/mip-chain bytes in the upload's native format (RGBA8 for the
  // public RenderBackend path; field name kept for existing tests).
  std::vector<std::uint8_t> rgba;
  ps4::GnmTextureFormat format = ps4::GnmTextureFormat::Rgba8;
  bool srgb = false;
  std::uint32_t mip_count = 1;
  ps4::GnmTexturePlan plan{};
};

struct DrawRecord {
  std::vector<Gnm2DVertex> vertices;
  GnmPipelineState state{};
  std::uint64_t texture_handle = 0;
};

struct FrameRecord {
  Color clear_color = Color::black();
  std::vector<DrawRecord> draws;
};

class FakeGnmDevice final : public Ps4GnmDevice {
 public:
  // Recording state.
  int init_calls = 0;
  int shutdown_calls = 0;
  int resize_calls = 0;
  int begin_calls = 0;
  int draw_calls = 0;
  int end_calls = 0;
  int completed_frames = 0;
  int create_texture_calls = 0;
  int update_texture_calls = 0;
  int destroy_texture_calls = 0;
  mutable int capture_calls = 0;
  bool initialized = false;
  bool in_frame = false;
  GnmDeviceConfig last_config{};
  std::pair<std::uint32_t, std::uint32_t> last_resize{0, 0};
  std::uint64_t next_handle = 0x100;
  std::uint64_t last_created_handle = 0;
  std::uint64_t last_destroyed_handle = 0;
  std::unordered_map<std::uint64_t, FakeTexture> textures;
  std::vector<FrameRecord> frames;
  // Last received upload metadata (pointers are only valid during the call).
  ps4::GnmTextureFormat last_upload_format = ps4::GnmTextureFormat::Rgba8;
  bool last_upload_srgb = false;
  std::uint32_t last_upload_mip_count = 0;
  bool last_upload_had_rgba8 = false;
  std::size_t last_upload_size = 0;
  std::size_t last_upload_pixels_size = 0;

  // Failure injection.
  bool fail_init = false;
  std::string init_failure_message = "fake init failed";
  bool fail_resize = false;
  bool tear_down_on_resize_failure = false;
  bool fail_create_texture = false;
  bool fail_update_texture = false;
  bool return_zero_handle = false;
  bool fail_begin = false;
  bool fail_draw = false;
  bool fail_end = false;
  bool capture_ok = false;
  std::vector<std::uint8_t> capture_data;
  std::string capture_error_message = "fake capture unsupported";

  bool initialize(const GnmDeviceConfig& config, std::string* error) override {
    ++init_calls;
    last_config = config;
    if (fail_init) {
      set_error(error, init_failure_message);
      return false;
    }
    initialized = true;
    return true;
  }

  void shutdown() override {
    ++shutdown_calls;
    initialized = false;
    in_frame = false;
  }

  bool isInitialized() const override { return initialized; }

  bool resize(std::uint32_t width, std::uint32_t height, std::string* error) override {
    ++resize_calls;
    if (fail_resize) {
      set_error(error, "fake resize failed");
      if (tear_down_on_resize_failure) {
        initialized = false;
      }
      return false;
    }
    last_resize = {width, height};
    return true;
  }

  void record_upload(const GnmTextureUpload& upload) {
    last_upload_format = upload.format;
    last_upload_srgb = upload.srgb;
    last_upload_mip_count = upload.mip_count;
    last_upload_had_rgba8 = upload.rgba8 != nullptr;
    last_upload_size = upload.size;
    last_upload_pixels_size = upload.pixels_size;
  }

  bool createTexture(const GnmTextureUpload& upload, std::uint64_t* out_handle,
                     std::string* error) override {
    ++create_texture_calls;
    record_upload(upload);
    if (fail_create_texture) {
      set_error(error, "fake texture create failed");
      return false;
    }
    ps4::GnmTexturePlan plan;
    const std::uint8_t* pixels = nullptr;
    std::size_t pixels_size = 0;
    std::string upload_error;
    if (!validate_gnm_texture_upload(upload, &plan, &pixels, &pixels_size, &upload_error) ||
        pixels == nullptr) {
      set_error(error, "fake device received malformed upload: " + upload_error);
      return false;
    }
    if (return_zero_handle) {
      *out_handle = 0;
      return true;
    }
    const std::uint64_t handle = next_handle++;
    last_created_handle = handle;
    FakeTexture tex;
    tex.width = upload.width;
    tex.height = upload.height;
    tex.format = upload.format;
    tex.srgb = upload.srgb;
    tex.mip_count = upload.mip_count;
    tex.plan = plan;
    tex.rgba.assign(pixels, pixels + pixels_size);
    textures[handle] = std::move(tex);
    *out_handle = handle;
    return true;
  }

  bool updateTexture(std::uint64_t handle, const GnmTextureUpload& upload,
                     std::string* error) override {
    ++update_texture_calls;
    record_upload(upload);
    if (fail_update_texture) {
      set_error(error, "fake texture update failed");
      return false;
    }
    auto it = textures.find(handle);
    if (it == textures.end()) {
      set_error(error, "fake update of unknown handle");
      return false;
    }
    ps4::GnmTexturePlan plan;
    const std::uint8_t* pixels = nullptr;
    std::size_t pixels_size = 0;
    std::string upload_error;
    if (!validate_gnm_texture_upload(upload, &plan, &pixels, &pixels_size, &upload_error) ||
        pixels == nullptr) {
      set_error(error, "fake update received malformed upload: " + upload_error);
      return false;
    }
    if (upload.width != it->second.width || upload.height != it->second.height ||
        upload.format != it->second.format || upload.srgb != it->second.srgb ||
        upload.mip_count != it->second.mip_count) {
      set_error(error, "fake update descriptor mismatch");
      return false;
    }
    it->second.rgba.assign(pixels, pixels + pixels_size);
    return true;
  }

  void destroyTexture(std::uint64_t handle) override {
    ++destroy_texture_calls;
    last_destroyed_handle = handle;
    textures.erase(handle);
  }

  bool beginFrame(Color clear_color, std::string* error) override {
    ++begin_calls;
    if (fail_begin) {
      set_error(error, "fake begin failed");
      return false;
    }
    FrameRecord rec;
    rec.clear_color = clear_color;
    frames.push_back(rec);
    in_frame = true;
    return true;
  }

  bool draw(const GnmDrawBatch& batch, std::string* error) override {
    ++draw_calls;
    if (fail_draw) {
      set_error(error, "fake draw failed");
      return false;
    }
    if (frames.empty() || batch.vertices == nullptr || batch.vertex_count == 0) {
      set_error(error, "fake draw received invalid batch");
      return false;
    }
    DrawRecord rec;
    rec.vertices.assign(batch.vertices, batch.vertices + batch.vertex_count);
    rec.state = batch.state;
    rec.texture_handle = batch.texture_handle;
    frames.back().draws.push_back(std::move(rec));
    return true;
  }

  bool endFrame(std::string* error) override {
    ++end_calls;
    in_frame = false;
    if (fail_end) {
      set_error(error, "fake end failed");
      return false;
    }
    ++completed_frames;
    return true;
  }

  bool captureFrame(std::vector<std::uint8_t>& rgba_out, std::string* error) const override {
    ++capture_calls;
    if (!capture_ok) {
      rgba_out.clear();
      set_error(error, capture_error_message);
      return false;
    }
    rgba_out = capture_data;
    return true;
  }
};

struct Fixture {
  FakeGnmDevice* fake = nullptr;
  std::unique_ptr<RenderBackend> backend;
};

Fixture make_backend() {
  Fixture f;
  auto device = std::make_unique<FakeGnmDevice>();
  f.fake = device.get();
  f.backend = createPs4GnmBackendWithDevice(std::move(device));
  return f;
}

RendererConfig test_config(std::uint32_t w = 64, std::uint32_t h = 32) {
  RendererConfig cfg;
  cfg.backend = BackendKind::Ps4Gcm;
  cfg.width = w;
  cfg.height = h;
  cfg.msaa_samples = 1;
  cfg.vsync = true;
  cfg.title = "s06 test";
  return cfg;
}

void test_gnm_pure_helpers() {
  std::cout << "[test] GNM pure helpers\n";

  // Blend mapping.
  const GnmBlendState none = map_gnm_blend_state(BlendMode::None);
  CHECK(!none.enabled);
  CHECK(none.color_func == GnmBlendCombine::Add);
  CHECK(none.color_src == GnmBlendFactorMode::One);
  CHECK(none.color_dst == GnmBlendFactorMode::Zero);
  CHECK(!none.separate_alpha);
  CHECK(none.alpha_func == GnmBlendCombine::Add);
  CHECK(none.alpha_src == GnmBlendFactorMode::One);
  CHECK(none.alpha_dst == GnmBlendFactorMode::Zero);

  const GnmBlendState alpha = map_gnm_blend_state(BlendMode::Alpha);
  CHECK(alpha.enabled);
  CHECK(alpha.color_func == GnmBlendCombine::Add);
  CHECK(alpha.color_src == GnmBlendFactorMode::SrcAlpha);
  CHECK(alpha.color_dst == GnmBlendFactorMode::OneMinusSrcAlpha);
  CHECK(alpha.separate_alpha);
  CHECK(alpha.alpha_func == GnmBlendCombine::Add);
  CHECK(alpha.alpha_src == GnmBlendFactorMode::One);
  CHECK(alpha.alpha_dst == GnmBlendFactorMode::OneMinusSrcAlpha);
  CHECK(none != alpha);

  // Sampler mapping.
  const GnmSamplerState nearest_clamp = map_gnm_sampler_state(FilterMode::Nearest, WrapMode::Clamp);
  CHECK(nearest_clamp.xy_min_filter == GnmFilterMode::Point);
  CHECK(nearest_clamp.xy_mag_filter == GnmFilterMode::Point);
  CHECK(nearest_clamp.wrap_x == GnmWrapMode::ClampLastTexel);
  CHECK(nearest_clamp.wrap_y == GnmWrapMode::ClampLastTexel);
  const GnmSamplerState linear_clamp = map_gnm_sampler_state(FilterMode::Linear, WrapMode::Clamp);
  CHECK(linear_clamp.xy_min_filter == GnmFilterMode::Bilinear);
  CHECK(linear_clamp.xy_mag_filter == GnmFilterMode::Bilinear);
  CHECK(linear_clamp.wrap_x == GnmWrapMode::ClampLastTexel);
  const GnmSamplerState nearest_repeat =
      map_gnm_sampler_state(FilterMode::Nearest, WrapMode::Repeat);
  CHECK(nearest_repeat.xy_min_filter == GnmFilterMode::Point);
  CHECK(nearest_repeat.wrap_x == GnmWrapMode::Repeat);
  CHECK(nearest_repeat.wrap_y == GnmWrapMode::Repeat);
  const GnmSamplerState linear_repeat =
      map_gnm_sampler_state(FilterMode::Linear, WrapMode::Repeat);
  CHECK(linear_repeat.xy_min_filter == GnmFilterMode::Bilinear);
  CHECK(linear_repeat.xy_mag_filter == GnmFilterMode::Bilinear);
  CHECK(linear_repeat.wrap_x == GnmWrapMode::Repeat);
  CHECK(nearest_clamp != linear_repeat);

  // Pipeline mapping.
  PipelineDesc desc;
  desc.blend = BlendMode::Alpha;
  desc.filter = FilterMode::Linear;
  desc.wrap = WrapMode::Repeat;
  const GnmPipelineState pipe = map_gnm_pipeline_state(desc);
  CHECK(pipe.blend == alpha);
  CHECK(pipe.sampler == linear_repeat);
  desc.blend = BlendMode::None;
  desc.filter = FilterMode::Nearest;
  desc.wrap = WrapMode::Clamp;
  const GnmPipelineState pipe2 = map_gnm_pipeline_state(desc);
  CHECK(pipe2.blend == none);
  CHECK(pipe2.sampler == nearest_clamp);
  CHECK(pipe != pipe2);

  // Pixel -> canonical NDC (y = -1 is top).
  float nx = 123.0f;
  float ny = 456.0f;
  CHECK(pixel_to_ndc(0.0f, 0.0f, 64, 32, &nx, &ny));
  CHECK(near(nx, -1.0f));
  CHECK(near(ny, -1.0f));
  CHECK(pixel_to_ndc(64.0f, 32.0f, 64, 32, &nx, &ny));
  CHECK(near(nx, 1.0f));
  CHECK(near(ny, 1.0f));
  CHECK(pixel_to_ndc(32.0f, 16.0f, 64, 32, &nx, &ny));
  CHECK(near(nx, 0.0f));
  CHECK(near(ny, 0.0f));
  CHECK(pixel_to_ndc(16.0f, 8.0f, 64, 32, &nx, &ny));
  CHECK(near(nx, -0.5f));
  CHECK(near(ny, -0.5f));
  // Null output pointers are allowed.
  CHECK(pixel_to_ndc(1.0f, 2.0f, 4, 4, nullptr, nullptr));
  CHECK(!pixel_to_ndc(1.0f, 2.0f, 0, 4, &nx, &ny));
  CHECK(!pixel_to_ndc(1.0f, 2.0f, 4, 0, &nx, &ny));

  // Vertex packing.
  Vertex v;
  v.x = 48.0f;
  v.y = 24.0f;
  v.u = 0.25f;
  v.v = 0.75f;
  v.r = 0.1f;
  v.g = 0.2f;
  v.b = 0.3f;
  v.a = 0.4f;
  const Gnm2DVertex p = pack_gnm_2d_vertex(v, 64, 32);
  CHECK(near(p.x, 0.5f));
  CHECK(near(p.y, 0.5f));
  CHECK(near(p.u, 0.25f));
  CHECK(near(p.v, 0.75f));
  CHECK(near(p.r, 0.1f));
  CHECK(near(p.g, 0.2f));
  CHECK(near(p.b, 0.3f));
  CHECK(near(p.a, 0.4f));
  // Zero dimensions fall back to NDC (0,0) but preserve attributes.
  const Gnm2DVertex p0 = pack_gnm_2d_vertex(v, 0, 0);
  CHECK(near(p0.x, 0.0f));
  CHECK(near(p0.y, 0.0f));
  CHECK(near(p0.u, 0.25f));
  CHECK(near(p0.a, 0.4f));

  Vertex verts[3] = {v, v, v};
  verts[1].x = 0.0f;
  verts[1].y = 0.0f;
  verts[2].x = 64.0f;
  verts[2].y = 32.0f;
  Gnm2DVertex packed[3];
  pack_gnm_2d_vertices(verts, 3, 64, 32, packed);
  CHECK(near(packed[0].x, 0.5f) && near(packed[0].y, 0.5f));
  CHECK(near(packed[1].x, -1.0f) && near(packed[1].y, -1.0f));
  CHECK(near(packed[2].x, 1.0f) && near(packed[2].y, 1.0f));
  CHECK(near(packed[2].u, 0.25f) && near(packed[2].a, 0.4f));
  // Null safety.
  pack_gnm_2d_vertices(nullptr, 3, 64, 32, packed);
  pack_gnm_2d_vertices(verts, 3, 64, 32, nullptr);

  // Texture helpers.
  CHECK_EQ(gnm_required_texture_bytes(2, 3, TextureFormat::RGBA8), 24);
  CHECK_EQ(gnm_required_texture_bytes(2, 3, TextureFormat::RGB8), 18);
  CHECK_EQ(gnm_required_texture_bytes(0, 5, TextureFormat::RGBA8), 0);
  const std::uint8_t rgb[6] = {1, 2, 3, 250, 251, 252};
  std::uint8_t rgba[8] = {0};
  expand_rgb8_to_rgba8(rgb, 2, rgba);
  CHECK_EQ(rgba[0], 1);
  CHECK_EQ(rgba[1], 2);
  CHECK_EQ(rgba[2], 3);
  CHECK_EQ(rgba[3], 255);
  CHECK_EQ(rgba[4], 250);
  CHECK_EQ(rgba[5], 251);
  CHECK_EQ(rgba[6], 252);
  CHECK_EQ(rgba[7], 255);
  expand_rgb8_to_rgba8(nullptr, 2, rgba);
  expand_rgb8_to_rgba8(rgb, 2, nullptr);

  std::vector<std::uint8_t> upload;
  const std::uint8_t src_rgba[8] = {10, 20, 30, 40, 50, 60, 70, 80};
  build_gnm_rgba8_upload(2, 1, TextureFormat::RGBA8, src_rgba, &upload);
  CHECK_EQ(upload.size(), 8);
  CHECK(std::memcmp(upload.data(), src_rgba, 8) == 0);
  build_gnm_rgba8_upload(2, 1, TextureFormat::RGB8, rgb, &upload);
  CHECK_EQ(upload.size(), 8);
  CHECK_EQ(upload[0], 1);
  CHECK_EQ(upload[3], 255);
  CHECK_EQ(upload[4], 250);
  CHECK_EQ(upload[7], 255);
  build_gnm_rgba8_upload(2, 1, TextureFormat::RGBA8, nullptr, &upload);
  CHECK_EQ(upload.size(), 8);
  for (std::uint8_t b : upload) {
    CHECK_EQ(b, 0);
  }
  build_gnm_rgba8_upload(0, 0, TextureFormat::RGBA8, src_rgba, &upload);
  CHECK(upload.empty());
  build_gnm_rgba8_upload(2, 1, TextureFormat::RGBA8, src_rgba, nullptr);
}

void test_gnm_flip_queue_state() {
  std::cout << "[test] GnmFlipQueueState triple-buffer flip queue\n";
  GnmFlipQueueState q;
  CHECK_EQ(q.buffer_count, 3);
  CHECK_EQ(q.max_pending_flips, 2);
  CHECK_EQ(q.submitted, 0);
  CHECK_EQ(q.completed, 0);
  CHECK_EQ(q.current_buffer, 0);
  CHECK_EQ(q.pending_flips(), 0);
  CHECK(!q.needs_flip_wait());
  // Two async submits rotate the render target 0 -> 1 -> 2 without waiting.
  q.record_submit();
  CHECK_EQ(q.submitted, 1);
  CHECK_EQ(q.current_buffer, 1);
  CHECK_EQ(q.pending_flips(), 1);
  CHECK(!q.needs_flip_wait());
  q.record_submit();
  CHECK_EQ(q.submitted, 2);
  CHECK_EQ(q.current_buffer, 2);
  CHECK_EQ(q.pending_flips(), 2);
  CHECK(!q.needs_flip_wait());  // 2 pending flips allowed for 3 buffers
  // Third submit wraps back to buffer 0 with 3 pending flips; the next frame
  // must wait for a flip completion before reusing buffer 0.
  q.record_submit();
  CHECK_EQ(q.submitted, 3);
  CHECK_EQ(q.current_buffer, 0);
  CHECK_EQ(q.pending_flips(), 3);
  CHECK(q.needs_flip_wait());
  q.record_flip_completed();
  CHECK_EQ(q.completed, 1);
  CHECK_EQ(q.pending_flips(), 2);
  CHECK(!q.needs_flip_wait());
  // Completing more events than submitted clamps to submitted.
  q.record_flip_completed(5);
  CHECK_EQ(q.completed, 3);
  CHECK_EQ(q.pending_flips(), 0);
  CHECK(!q.needs_flip_wait());
  // Reset returns to the initial triple-buffer state.
  q.record_submit();
  q.record_flip_completed(1);
  q.reset();
  CHECK_EQ(q.submitted, 0);
  CHECK_EQ(q.completed, 0);
  CHECK_EQ(q.current_buffer, 0);
  CHECK_EQ(q.pending_flips(), 0);
  // Buffer rotation keeps modulo semantics across many frames.
  for (int i = 0; i < 7; ++i) {
    q.record_submit();
  }
  CHECK_EQ(q.submitted, 7);
  CHECK_EQ(q.current_buffer, 1);  // (0 + 7) % 3
  q.record_flip_completed(7);
  CHECK_EQ(q.pending_flips(), 0);
  // Device default config matches the queue invariant.
  const GnmDeviceConfig defaultConfig;
  CHECK_EQ(defaultConfig.max_pending_flips, 2);
  CHECK_EQ(kGnmMaxPresentationBuffers, 3);
  CHECK(defaultConfig.max_pending_flips + 1 <= kGnmMaxPresentationBuffers);
}

void test_gnm_shader_dir() {
  std::cout << "[test] default shader dir\n";
#if defined(_WIN32)
  const char* saved = std::getenv("DG_PS4_SHADER_DIR");
  const std::string saved_value = saved ? saved : "";
  const bool had_saved = saved != nullptr;

  CHECK(_putenv_s("DG_PS4_SHADER_DIR", "C:/custom/dg_shaders") == 0);
  CHECK(default_ps4_shader_dir() == "C:/custom/dg_shaders");

  CHECK(_putenv_s("DG_PS4_SHADER_DIR", "") == 0);
  const std::string fallback = default_ps4_shader_dir();
#if defined(DG_PS4_DEFAULT_SHADER_DIR)
  CHECK(fallback == std::string(DG_PS4_DEFAULT_SHADER_DIR));
#else
  CHECK(fallback == std::string(kDefaultPs4ShaderDir));
  CHECK(fallback == "/app0/assets/shaders");
#endif

  if (had_saved) {
    _putenv_s("DG_PS4_SHADER_DIR", saved_value.c_str());
  }
#else
  const char* saved = std::getenv("DG_PS4_SHADER_DIR");
  const std::string saved_value = saved ? saved : "";
  const bool had_saved = saved != nullptr;
  setenv("DG_PS4_SHADER_DIR", "C:/custom/dg_shaders", 1);
  CHECK(default_ps4_shader_dir() == "C:/custom/dg_shaders");
  unsetenv("DG_PS4_SHADER_DIR");
  CHECK(default_ps4_shader_dir() == std::string(kDefaultPs4ShaderDir));
  if (had_saved) {
    setenv("DG_PS4_SHADER_DIR", saved_value.c_str(), 1);
  }
#endif
}

void test_gnm_backend_basics_and_init() {
  std::cout << "[test] GNM backend factory, capabilities and initialization\n";

  CHECK(createPs4GnmBackendWithDevice(nullptr) == nullptr);
#if !defined(DG_PS4_GNM)
  // Host builds compile the real device translation unit as a nullptr stub.
  CHECK(createPs4GnmDevice() == nullptr);
  CHECK(createPs4GcmBackend() == nullptr);
#endif

  Fixture f = make_backend();
  CHECK(f.backend != nullptr);
  if (!f.backend) {
    return;
  }
  CHECK(f.backend->kind() == BackendKind::Ps4Gcm);
  CHECK(std::string(f.backend->name()) == "ps4-gnm");
  const BackendCapabilities caps = f.backend->capabilities();
  CHECK(!caps.supports_capture);
  CHECK(caps.supports_textures);
  CHECK(caps.supports_resize);
  CHECK_EQ(caps.max_texture_dimension, kMaxTextureDimension);
  CHECK(!f.backend->isInitialized());
  RenderStats st = f.backend->stats();
  CHECK(st.backend == BackendKind::Null);  // default-constructed until initialize succeeds
  CHECK_EQ(st.width, 0);
  CHECK_EQ(st.height, 0);
  CHECK(!st.in_frame);

  // Every call before initialize fails with the standard message and does not
  // touch the device.
  std::string err;
  CHECK(!f.backend->resize(32, 32, &err));
  CHECK(err.find("not initialized") != std::string::npos);
  CHECK(f.backend->createTexture(TextureDesc{}, &err) == kInvalidTexture);
  CHECK(err.find("not initialized") != std::string::npos);
  CHECK(!f.backend->updateTexture(1, nullptr, 0, &err));
  CHECK(err.find("not initialized") != std::string::npos);
  CHECK(!f.backend->destroyTexture(1, &err));
  CHECK(err.find("not initialized") != std::string::npos);
  CHECK(f.backend->createPipeline(PipelineDesc{}, &err) == kInvalidPipeline);
  CHECK(err.find("not initialized") != std::string::npos);
  CHECK(!f.backend->destroyPipeline(1, &err));
  CHECK(err.find("not initialized") != std::string::npos);
  CHECK(!f.backend->beginFrame(Color::black(), &err));
  CHECK(err.find("not initialized") != std::string::npos);
  CHECK(!f.backend->endFrame(&err));
  CHECK(err.find("not initialized") != std::string::npos);
  Vertex v;
  CHECK(!f.backend->drawTriangles(1, kInvalidTexture, &v, 3, &err));
  CHECK(err.find("not initialized") != std::string::npos);
  std::vector<std::uint8_t> capture;
  CHECK(!f.backend->captureFrame(capture, &err));
  CHECK(err.find("not initialized") != std::string::npos);
  CHECK_EQ(f.fake->init_calls, 0);
  CHECK_EQ(f.fake->shutdown_calls, 0);
  CHECK_EQ(f.backend->stats().rejected_commands, 0);  // not-initialized checks are not counted

  // Initialize validation.
  RendererConfig cfg = test_config(0, 32);
  CHECK(!f.backend->initialize(cfg, &err));
  CHECK(err.find("invalid renderer dimensions") != std::string::npos);
  cfg = test_config(32, 0);
  CHECK(!f.backend->initialize(cfg, &err));
  cfg = test_config(kMaxRenderDimension + 1, 32);
  CHECK(!f.backend->initialize(cfg, &err));
  cfg = test_config(32, kMaxRenderDimension + 1);
  CHECK(!f.backend->initialize(cfg, &err));
  CHECK_EQ(f.fake->init_calls, 0);
  CHECK(!f.backend->isInitialized());

  // Device initialization failure propagates the device message.
  cfg = test_config(64, 32);
  f.fake->fail_init = true;
  CHECK(!f.backend->initialize(cfg, &err));
  CHECK(err == "fake init failed");
  CHECK(!f.backend->isInitialized());
  CHECK_EQ(f.fake->init_calls, 1);
  CHECK_EQ(f.fake->shutdown_calls, 0);
  CHECK_EQ(f.fake->last_config.width, 64);
  CHECK_EQ(f.fake->last_config.height, 32);
  CHECK_EQ(f.fake->last_config.msaa_samples, 1);
  CHECK(f.fake->last_config.vsync);
  CHECK(f.fake->last_config.title == "s06 test");
  CHECK(f.fake->last_config.shader_dir == default_ps4_shader_dir());

  // Empty device error falls back to a generic message.
  f.fake->init_failure_message.clear();
  CHECK(!f.backend->initialize(cfg, &err));
  CHECK(err.find("ps4 gnm device initialization failed") != std::string::npos);

  // Successful initialization.
  f.fake->fail_init = false;
  CHECK(f.backend->initialize(cfg, &err));
  CHECK(f.backend->isInitialized());
  CHECK(f.fake->initialized);
  CHECK_EQ(f.fake->init_calls, 3);
  st = f.backend->stats();
  CHECK(st.backend == BackendKind::Ps4Gcm);
  CHECK_EQ(st.width, 64);
  CHECK_EQ(st.height, 32);
  CHECK_EQ(st.frame_index, 0);
  CHECK_EQ(st.frames_begun, 0);
  CHECK_EQ(st.rejected_commands, 0);
  CHECK(st.last_clear_color == Color::black());

  // Double initialization is rejected without touching the device again.
  CHECK(!f.backend->initialize(cfg, &err));
  CHECK(err.find("already initialized") != std::string::npos);
  CHECK_EQ(f.fake->init_calls, 3);

  // Shutdown is idempotent and clears backend state.
  f.backend->shutdown();
  CHECK(!f.backend->isInitialized());
  CHECK_EQ(f.fake->shutdown_calls, 1);
  CHECK(!f.fake->initialized);
  f.backend->shutdown();
  CHECK_EQ(f.fake->shutdown_calls, 2);

  // Re-initialization resets stats and works after shutdown.
  CHECK(f.backend->initialize(cfg, &err));
  CHECK(f.backend->isInitialized());
  CHECK_EQ(f.fake->init_calls, 4);
  CHECK_EQ(f.backend->stats().rejected_commands, 0);
}

void test_gnm_backend_textures_pipelines() {
  std::cout << "[test] GNM backend textures and pipelines\n";

  Fixture f = make_backend();
  std::string err;
  RendererConfig cfg = test_config(128, 64);
  CHECK(f.backend->initialize(cfg, &err));
  CHECK(f.backend->isInitialized());
  CHECK_EQ(f.fake->last_config.width, 128);
  CHECK_EQ(f.fake->last_config.height, 64);
  // Device config is derived from the RendererConfig; verify msaa/vsync/title.
  RendererConfig cfg2 = test_config(128, 64);
  cfg2.msaa_samples = 4;
  cfg2.vsync = false;
  cfg2.title = "other title";
  f.backend->shutdown();
  CHECK(f.backend->initialize(cfg2, &err));
  CHECK_EQ(f.fake->last_config.msaa_samples, 4);
  CHECK(!f.fake->last_config.vsync);
  CHECK(f.fake->last_config.title == "other title");

  // --- Texture creation validation ---
  TextureDesc desc;
  desc.width = 2;
  desc.height = 2;
  desc.format = TextureFormat::RGBA8;
  const std::uint8_t rgba_pixels[16] = {
      1,  2,  3,  4,  5,  6,  7,  8,   //
      9,  10, 11, 12, 13, 14, 15, 16,
  };
  desc.pixels = rgba_pixels;
  desc.pixels_size = sizeof(rgba_pixels);

  CHECK(f.backend->createTexture(TextureDesc{}, &err) == kInvalidTexture);
  CHECK(err.find("invalid texture dimensions") != std::string::npos);
  TextureDesc bad = desc;
  bad.width = 0;
  CHECK(f.backend->createTexture(bad, &err) == kInvalidTexture);
  bad = desc;
  bad.height = kMaxTextureDimension + 1;
  CHECK(f.backend->createTexture(bad, &err) == kInvalidTexture);
  bad = desc;
  bad.format = static_cast<TextureFormat>(9);
  CHECK(f.backend->createTexture(bad, &err) == kInvalidTexture);
  CHECK(err.find("unsupported texture format") != std::string::npos);
  bad = desc;
  bad.pixels_size = sizeof(rgba_pixels) - 1;
  CHECK(f.backend->createTexture(bad, &err) == kInvalidTexture);
  CHECK(err.find("smaller than width*height*bpp") != std::string::npos);
  CHECK_EQ(f.fake->create_texture_calls, 0);
  CHECK_EQ(f.backend->stats().rejected_commands, 5);

  // Null pixels => zero-filled RGBA8 upload.
  TextureDesc zero_desc;
  zero_desc.width = 2;
  zero_desc.height = 1;
  const TextureId zero_id = f.backend->createTexture(zero_desc, &err);
  CHECK(zero_id != kInvalidTexture);
  CHECK_EQ(f.fake->create_texture_calls, 1);
  CHECK(f.fake->last_upload_format == ps4::GnmTextureFormat::Rgba8);
  CHECK(!f.fake->last_upload_srgb);
  CHECK_EQ(f.fake->last_upload_mip_count, 1);
  CHECK(f.fake->last_upload_had_rgba8);
  CHECK_EQ(f.fake->last_upload_size, 8);
  CHECK_EQ(f.fake->last_upload_pixels_size, 8);
  CHECK_EQ(f.fake->textures.size(), 1);
  CHECK_EQ(f.fake->textures[0x100].rgba.size(), 8);
  for (std::uint8_t b : f.fake->textures[0x100].rgba) {
    CHECK_EQ(b, 0);
  }

  // RGBA8 upload is copied verbatim and mapped to the device handle.
  const TextureId rgba_id = f.backend->createTexture(desc, &err);
  CHECK(rgba_id != kInvalidTexture);
  CHECK(rgba_id != zero_id);
  CHECK_EQ(f.fake->create_texture_calls, 2);
  CHECK(f.fake->textures.count(0x101) == 1);
  CHECK(f.fake->textures[0x101].rgba.size() == sizeof(rgba_pixels));
  CHECK(std::memcmp(f.fake->textures[0x101].rgba.data(), rgba_pixels, sizeof(rgba_pixels)) == 0);

  // RGB8 upload expands to opaque RGBA8 on the CPU.
  const std::uint8_t rgb_pixels[12] = {
      1,  2,  3,  4,  5,  6,   //
      7,  8,  9,  10, 11, 12,
  };
  TextureDesc rgb_desc;
  rgb_desc.width = 2;
  rgb_desc.height = 2;
  rgb_desc.format = TextureFormat::RGB8;
  rgb_desc.pixels = rgb_pixels;
  rgb_desc.pixels_size = sizeof(rgb_pixels);
  const TextureId rgb_id = f.backend->createTexture(rgb_desc, &err);
  CHECK(rgb_id != kInvalidTexture);
  CHECK_EQ(f.fake->create_texture_calls, 3);
  CHECK(f.fake->textures.count(0x102) == 1);
  const std::vector<std::uint8_t> expected_rgb = {1,  2,  3,  255, 4,  5,  6,  255,
                                                  7,  8,  9,  255, 10, 11, 12, 255};
  CHECK(f.fake->textures[0x102].rgba == expected_rgb);
  CHECK_EQ(f.fake->textures[0x102].width, 2);
  CHECK_EQ(f.fake->textures[0x102].height, 2);

  // Device failures and zero handles are rejected and counted.
  f.fake->fail_create_texture = true;
  CHECK(f.backend->createTexture(desc, &err) == kInvalidTexture);
  CHECK(err == "fake texture create failed");
  CHECK_EQ(f.backend->stats().rejected_commands, 6);
  f.fake->fail_create_texture = false;
  f.fake->return_zero_handle = true;
  CHECK(f.backend->createTexture(desc, &err) == kInvalidTexture);
  CHECK(err.find("invalid texture handle") != std::string::npos);
  CHECK_EQ(f.backend->stats().rejected_commands, 7);
  f.fake->return_zero_handle = false;

  RenderStats st = f.backend->stats();
  CHECK_EQ(st.texture_creates, 3);
  CHECK_EQ(st.live_textures, 3);

  // --- Texture update ---
  CHECK(!f.backend->updateTexture(999, rgba_pixels, sizeof(rgba_pixels), &err));
  CHECK(err.find("invalid texture handle") != std::string::npos);
  CHECK(!f.backend->updateTexture(rgba_id, nullptr, sizeof(rgba_pixels), &err));
  CHECK(err.find("null or too small") != std::string::npos);
  CHECK(!f.backend->updateTexture(rgba_id, rgba_pixels, sizeof(rgba_pixels) - 1, &err));
  CHECK(err.find("null or too small") != std::string::npos);
  CHECK_EQ(f.fake->update_texture_calls, 0);

  const std::uint8_t new_rgba[16] = {16, 15, 14, 13, 12, 11, 10, 9,
                                     8,  7,  6,  5,  4,  3,  2,  1};
  CHECK(f.backend->updateTexture(rgba_id, new_rgba, sizeof(new_rgba), &err));
  CHECK_EQ(f.fake->update_texture_calls, 1);
  CHECK(std::memcmp(f.fake->textures[0x101].rgba.data(), new_rgba, sizeof(new_rgba)) == 0);
  // Per-texel stride is the texture format pitch: RGBA8 needs 16 bytes for 2x2.
  CHECK(!f.backend->updateTexture(rgb_id, rgb_pixels, sizeof(rgb_pixels) - 1, &err));
  CHECK(f.backend->updateTexture(rgb_id, rgb_pixels, sizeof(rgb_pixels), &err));
  CHECK_EQ(f.fake->update_texture_calls, 2);
  CHECK(f.fake->textures[0x102].rgba == expected_rgb);

  f.fake->fail_update_texture = true;
  CHECK(!f.backend->updateTexture(rgba_id, new_rgba, sizeof(new_rgba), &err));
  CHECK(err == "fake texture update failed");
  f.fake->fail_update_texture = false;
  CHECK_EQ(f.backend->stats().rejected_commands, 12);

  // --- Texture destroy ---
  CHECK(!f.backend->destroyTexture(999, &err));
  CHECK(err.find("invalid texture handle") != std::string::npos);
  CHECK_EQ(f.fake->destroy_texture_calls, 0);
  CHECK(f.backend->destroyTexture(zero_id, &err));
  CHECK_EQ(f.fake->destroy_texture_calls, 1);
  CHECK_EQ(f.fake->last_destroyed_handle, 0x100);
  CHECK(!f.backend->destroyTexture(zero_id, &err));
  st = f.backend->stats();
  CHECK_EQ(st.texture_destroys, 1);
  CHECK_EQ(st.live_textures, 2);
  CHECK_EQ(st.rejected_commands, 14);

  // --- Pipelines ---
  PipelineDesc pdesc;
  pdesc.topology = PrimitiveTopology::TriangleList;
  pdesc.blend = BlendMode::Alpha;
  pdesc.filter = FilterMode::Linear;
  pdesc.wrap = WrapMode::Repeat;
  CHECK(f.backend->createPipeline(PipelineDesc{}, &err) != kInvalidPipeline);
  CHECK_EQ(f.backend->stats().pipeline_creates, 1);

  PipelineDesc bad_pipe = pdesc;
  bad_pipe.topology = static_cast<PrimitiveTopology>(3);
  CHECK(f.backend->createPipeline(bad_pipe, &err) == kInvalidPipeline);
  CHECK(err.find("unsupported pipeline topology") != std::string::npos);
  bad_pipe = pdesc;
  bad_pipe.blend = static_cast<BlendMode>(7);
  CHECK(f.backend->createPipeline(bad_pipe, &err) == kInvalidPipeline);
  CHECK(err.find("invalid pipeline blend/filter/wrap mode") != std::string::npos);
  bad_pipe = pdesc;
  bad_pipe.filter = static_cast<FilterMode>(7);
  CHECK(f.backend->createPipeline(bad_pipe, &err) == kInvalidPipeline);
  bad_pipe = pdesc;
  bad_pipe.wrap = static_cast<WrapMode>(7);
  CHECK(f.backend->createPipeline(bad_pipe, &err) == kInvalidPipeline);
  CHECK_EQ(f.backend->stats().pipeline_creates, 1);

  const PipelineId p_alpha = f.backend->createPipeline(pdesc, &err);
  CHECK(p_alpha != kInvalidPipeline);
  CHECK_EQ(p_alpha, 2);
  pdesc.blend = BlendMode::None;
  pdesc.filter = FilterMode::Nearest;
  pdesc.wrap = WrapMode::Clamp;
  const PipelineId p_none = f.backend->createPipeline(pdesc, &err);
  CHECK(p_none != kInvalidPipeline);
  st = f.backend->stats();
  CHECK_EQ(st.pipeline_creates, 3);
  CHECK_EQ(st.live_pipelines, 3);

  CHECK(!f.backend->destroyPipeline(999, &err));
  CHECK(err.find("invalid pipeline handle") != std::string::npos);
  CHECK(f.backend->destroyPipeline(p_alpha, &err));
  CHECK_EQ(f.backend->stats().live_pipelines, 2);
  CHECK_EQ(f.backend->stats().pipeline_destroys, 1);
  CHECK(!f.backend->destroyPipeline(p_alpha, &err));
  st = f.backend->stats();
  CHECK_EQ(st.rejected_commands, 20);
}

void test_gnm_backend_frames_draws_and_resize() {
  std::cout << "[test] GNM backend frames, draws, capture and resize\n";

  Fixture f = make_backend();
  std::string err;
  CHECK(f.backend->initialize(test_config(64, 32), &err));

  PipelineDesc pdesc;
  pdesc.blend = BlendMode::Alpha;
  pdesc.filter = FilterMode::Linear;
  pdesc.wrap = WrapMode::Repeat;
  const PipelineId pipeline = f.backend->createPipeline(pdesc, &err);
  CHECK(pipeline != kInvalidPipeline);
  PipelineDesc pdesc_none;
  pdesc_none.blend = BlendMode::None;
  pdesc_none.filter = FilterMode::Nearest;
  pdesc_none.wrap = WrapMode::Clamp;
  const PipelineId pipeline_none = f.backend->createPipeline(pdesc_none, &err);

  TextureDesc tdesc;
  tdesc.width = 1;
  tdesc.height = 1;
  const std::uint8_t white[4] = {255, 255, 255, 255};
  tdesc.pixels = white;
  tdesc.pixels_size = 4;
  const TextureId texture = f.backend->createTexture(tdesc, &err);
  CHECK(texture == 1);
  CHECK_EQ(f.fake->create_texture_calls, 1);

  // endFrame / draw without beginFrame.
  CHECK(!f.backend->endFrame(&err));
  CHECK(err.find("without a matching beginFrame") != std::string::npos);
  Vertex tri[3];
  tri[0].x = 0.0f;
  tri[0].y = 0.0f;
  tri[0].r = 1.0f;
  tri[0].g = 0.0f;
  tri[0].b = 0.0f;
  tri[0].a = 1.0f;
  tri[1].x = 64.0f;
  tri[1].y = 0.0f;
  tri[1].r = 0.0f;
  tri[1].g = 1.0f;
  tri[1].b = 0.0f;
  tri[1].a = 1.0f;
  tri[2].x = 32.0f;
  tri[2].y = 32.0f;
  tri[2].r = 0.0f;
  tri[2].g = 0.0f;
  tri[2].b = 1.0f;
  tri[2].a = 1.0f;
  CHECK(!f.backend->drawTriangles(pipeline, kInvalidTexture, tri, 3, &err));
  CHECK(err.find("outside beginFrame/endFrame") != std::string::npos);
  CHECK_EQ(f.fake->draw_calls, 0);

  // beginFrame failure.
  f.fake->fail_begin = true;
  CHECK(!f.backend->beginFrame(Color(10, 20, 30, 40), &err));
  CHECK(err == "fake begin failed");
  CHECK(!f.backend->stats().in_frame);
  CHECK_EQ(f.backend->stats().frames_begun, 0);
  CHECK_EQ(f.backend->stats().rejected_commands, 3);
  f.fake->fail_begin = false;

  // beginFrame success + duplicate rejection.
  const Color clear(12, 34, 56, 78);
  CHECK(f.backend->beginFrame(clear, &err));
  RenderStats st = f.backend->stats();
  CHECK(st.in_frame);
  CHECK(st.last_clear_color == clear);
  CHECK_EQ(st.frames_begun, 1);
  CHECK_EQ(f.fake->begin_calls, 2);
  CHECK_EQ(f.fake->frames.size(), 1);
  CHECK(f.fake->frames.back().clear_color == clear);
  CHECK(!f.backend->beginFrame(Color::white(), &err));
  CHECK(err.find("already active") != std::string::npos);
  CHECK_EQ(f.backend->stats().frames_begun, 1);
  CHECK_EQ(f.fake->begin_calls, 2);

  // draw validation failures.
  CHECK(!f.backend->drawTriangles(pipeline, kInvalidTexture, nullptr, 3, &err));
  CHECK(err.find("non-null vertices") != std::string::npos);
  CHECK(!f.backend->drawTriangles(pipeline, kInvalidTexture, tri, 0, &err));
  CHECK(!f.backend->drawTriangles(pipeline, kInvalidTexture, tri, 4, &err));
  CHECK(!f.backend->drawTriangles(999, kInvalidTexture, tri, 3, &err));
  CHECK(err.find("invalid pipeline handle") != std::string::npos);
  CHECK(!f.backend->drawTriangles(pipeline, 999, tri, 3, &err));
  CHECK(err.find("invalid texture handle") != std::string::npos);
  CHECK_EQ(f.fake->draw_calls, 0);
  CHECK_EQ(f.backend->stats().rejected_commands, 9);

  // Valid textured draw: device receives packed NDC vertices and the mapped
  // device texture handle (not the public TextureId) plus mapped pipeline state.
  CHECK(f.backend->drawTriangles(pipeline, texture, tri, 3, &err));
  CHECK_EQ(f.fake->draw_calls, 1);
  CHECK_EQ(f.fake->frames.back().draws.size(), 1);
  {
    const DrawRecord& d = f.fake->frames.back().draws.back();
    CHECK_EQ(d.vertices.size(), 3);
    CHECK(near(d.vertices[0].x, -1.0f) && near(d.vertices[0].y, -1.0f));
    CHECK(near(d.vertices[1].x, 1.0f) && near(d.vertices[1].y, -1.0f));
    CHECK(near(d.vertices[2].x, 0.0f) && near(d.vertices[2].y, 1.0f));
    CHECK(near(d.vertices[0].r, 1.0f) && near(d.vertices[0].g, 0.0f));
    CHECK(near(d.vertices[1].g, 1.0f) && near(d.vertices[2].b, 1.0f));
    CHECK_EQ(d.texture_handle, 0x100);
    CHECK(d.texture_handle != texture);  // public id 1 vs device handle 0x100
    CHECK(d.state == map_gnm_pipeline_state(pdesc));
  }
  // Untextured draw uses the fallback handle 0.
  Vertex quad[6] = {tri[0], tri[1], tri[2], tri[0], tri[1], tri[2]};
  CHECK(f.backend->drawTriangles(pipeline_none, kInvalidTexture, quad, 6, &err));
  CHECK_EQ(f.fake->draw_calls, 2);
  {
    const DrawRecord& d = f.fake->frames.back().draws.back();
    CHECK_EQ(d.vertices.size(), 6);
    CHECK_EQ(d.texture_handle, kGnmFallbackTextureHandle);
    CHECK_EQ(d.texture_handle, 0);
    CHECK(d.state == map_gnm_pipeline_state(pdesc_none));
  }
  st = f.backend->stats();
  CHECK_EQ(st.draw_calls, 2);
  CHECK_EQ(st.vertices, 9);
  CHECK_EQ(st.triangles, 3);
  CHECK_EQ(st.rejected_commands, 9);

  // Device draw failure is counted and does not change draw stats.
  f.fake->fail_draw = true;
  CHECK(!f.backend->drawTriangles(pipeline, texture, tri, 3, &err));
  CHECK(err == "fake draw failed");
  f.fake->fail_draw = false;
  st = f.backend->stats();
  CHECK_EQ(st.draw_calls, 2);
  CHECK_EQ(st.vertices, 9);
  CHECK_EQ(st.rejected_commands, 10);
  CHECK(st.in_frame);

  // endFrame success advances frame_index and clears in_frame.
  CHECK(f.backend->endFrame(&err));
  st = f.backend->stats();
  CHECK(!st.in_frame);
  CHECK_EQ(st.frame_index, 1);
  CHECK_EQ(f.fake->end_calls, 1);
  CHECK_EQ(f.fake->completed_frames, 1);

  // endFrame failure consumes the frame but does not advance frame_index.
  CHECK(f.backend->beginFrame(Color(1, 2, 3, 4), &err));
  f.fake->fail_end = true;
  CHECK(!f.backend->endFrame(&err));
  CHECK(err == "fake end failed");
  f.fake->fail_end = false;
  st = f.backend->stats();
  CHECK(!st.in_frame);
  CHECK_EQ(st.frame_index, 1);
  CHECK_EQ(st.frames_begun, 2);
  CHECK_EQ(f.fake->end_calls, 2);
  CHECK_EQ(st.rejected_commands, 11);
  CHECK(!f.backend->endFrame(&err));
  CHECK(err.find("without a matching beginFrame") != std::string::npos);
  CHECK_EQ(f.backend->stats().rejected_commands, 12);

  // captureFrame delegation: unsupported and supported.
  std::vector<std::uint8_t> capture;
  err.clear();
  CHECK(!f.backend->captureFrame(capture, &err));
  CHECK(err == "fake capture unsupported");
  CHECK(capture.empty());
  CHECK_EQ(f.fake->capture_calls, 1);
  f.fake->capture_ok = true;
  f.fake->capture_data = {9, 8, 7, 6};
  CHECK(f.backend->captureFrame(capture, &err));
  CHECK(capture == f.fake->capture_data);
  CHECK_EQ(f.fake->capture_calls, 2);

  // Resize validation while in frame / invalid dims.
  CHECK(f.backend->beginFrame(Color::black(), &err));
  CHECK(!f.backend->resize(32, 32, &err));
  CHECK(err.find("cannot resize while a frame is active") != std::string::npos);
  CHECK(f.backend->endFrame(&err));
  CHECK(!f.backend->resize(0, 32, &err));
  CHECK(err.find("invalid resize dimensions") != std::string::npos);
  CHECK(!f.backend->resize(32, kMaxRenderDimension + 1, &err));
  CHECK_EQ(f.fake->resize_calls, 0);

  // Same-size resize succeeds without calling the device.
  CHECK(f.backend->resize(64, 32, &err));
  CHECK_EQ(f.fake->resize_calls, 1);
  CHECK_EQ(f.backend->stats().resizes, 1);
  CHECK_EQ(f.backend->stats().width, 64);
  CHECK_EQ(f.backend->stats().height, 32);

  // Real resize updates dimensions and NDC mapping on later frames.
  CHECK(f.backend->resize(128, 64, &err));
  CHECK_EQ(f.fake->resize_calls, 2);
  CHECK_EQ(f.fake->last_resize.first, 128);
  CHECK_EQ(f.fake->last_resize.second, 64);
  CHECK_EQ(f.backend->stats().resizes, 2);
  CHECK_EQ(f.backend->stats().width, 128);
  CHECK_EQ(f.backend->stats().height, 64);
  // Existing textures/pipelines stay valid across resize.
  CHECK_EQ(f.backend->stats().live_textures, 1);
  CHECK_EQ(f.backend->stats().live_pipelines, 2);
  CHECK(f.backend->beginFrame(Color::white(), &err));
  tri[0].x = 0.0f;
  tri[0].y = 0.0f;
  tri[1].x = 128.0f;
  tri[1].y = 0.0f;
  tri[2].x = 64.0f;
  tri[2].y = 64.0f;
  CHECK(f.backend->drawTriangles(pipeline, texture, tri, 3, &err));
  {
    const DrawRecord& d = f.fake->frames.back().draws.back();
    CHECK(near(d.vertices[0].x, -1.0f) && near(d.vertices[0].y, -1.0f));
    CHECK(near(d.vertices[1].x, 1.0f) && near(d.vertices[1].y, -1.0f));
    CHECK(near(d.vertices[2].x, 0.0f) && near(d.vertices[2].y, 1.0f));
  }
  CHECK(f.backend->endFrame(&err));

  // Device resize failure: rejected command counted; if the device tore down,
  // the backend mirrors it (uninitialized, resources cleared).
  f.fake->fail_resize = true;
  const std::uint64_t rejected_before = f.backend->stats().rejected_commands;
  CHECK(!f.backend->resize(256, 256, &err));
  CHECK(err == "fake resize failed");
  CHECK_EQ(f.backend->stats().rejected_commands, rejected_before + 1);
  CHECK(f.backend->isInitialized());
  CHECK_EQ(f.backend->stats().width, 128);

  f.fake->tear_down_on_resize_failure = true;
  CHECK(!f.backend->resize(256, 256, &err));
  CHECK(err == "fake resize failed");
  CHECK(!f.backend->isInitialized());
  CHECK(!f.fake->initialized);
  st = f.backend->stats();
  CHECK_EQ(st.live_textures, 0);
  CHECK_EQ(st.live_pipelines, 0);
  CHECK_EQ(st.rejected_commands, rejected_before + 2);
  CHECK_EQ(st.resizes, 2);
  // After a torn-down device the backend rejects commands as not initialized.
  CHECK(!f.backend->beginFrame(Color::black(), &err));
  CHECK(err.find("not initialized") != std::string::npos);
  CHECK_EQ(f.fake->begin_calls, 5);
}

void test_gnm_extended_texture_uploads() {
  std::cout << "[test] extended 8-format GNM texture uploads\n";
  Fixture f = make_backend();
  std::string err;
  CHECK(f.backend->initialize(test_config(), &err));
  auto* ext = dynamic_cast<Ps4GnmTextureBackend*>(f.backend.get());
  CHECK(ext != nullptr);
  if (ext == nullptr) {
    return;
  }

  CHECK_EQ(ext->gnmTextureMemory().texture_count, 0u);
  CHECK_EQ(ext->gnmTextureMemory().tiled_bytes, 0u);
  CHECK_EQ(f.backend->stats().live_textures, 0u);

  auto pattern_byte = [](std::size_t k) -> std::uint8_t {
    std::uint32_t x = static_cast<std::uint32_t>(k) * 2654435761u + 0x9e3779b9u;
    x ^= x >> 15;
    x *= 2246822519u;
    x ^= x >> 13;
    return static_cast<std::uint8_t>(x & 0xffu);
  };

  struct Case {
    const char* name;
    ps4::GnmTextureFormat format;
    bool srgb;
    std::uint32_t w, h, mips;
  };
  const Case cases[] = {
      {"rgba8", ps4::GnmTextureFormat::Rgba8, false, 5, 3, 1},
      {"rgba8", ps4::GnmTextureFormat::Rgba8, true, 17, 9, 5},
      {"bgra8", ps4::GnmTextureFormat::Bgra8, true, 300, 200, 1},
      {"r8", ps4::GnmTextureFormat::R8, false, 7, 7, 3},
      {"bc1", ps4::GnmTextureFormat::Bc1, true, 33, 17, 4},
      {"bc3", ps4::GnmTextureFormat::Bc3, true, 500, 500, 9},
      {"bc4", ps4::GnmTextureFormat::Bc4, false, 13, 7, 1},
      {"bc5", ps4::GnmTextureFormat::Bc5, false, 64, 64, 7},
      {"bc7", ps4::GnmTextureFormat::Bc7, true, 940, 164, 1},
  };
  const std::size_t case_count = sizeof(cases) / sizeof(cases[0]);
  ps4::GnmTextureMemoryAccount expected;
  std::vector<TextureId> ids;
  std::vector<std::uint64_t> handles;
  for (std::size_t ci = 0; ci < case_count; ++ci) {
    const Case& c = cases[ci];
    ps4::GnmTexturePlan expect_plan;
    CHECK(ps4::plan_gnm_texture(c.format, c.srgb, c.w, c.h, c.mips, &expect_plan));
    std::vector<std::uint8_t> tight(static_cast<std::size_t>(expect_plan.tight_size));
    for (std::size_t k = 0; k < tight.size(); ++k) {
      tight[k] = pattern_byte(k + ci * 11u);
    }
    GnmTextureDesc desc;
    desc.width = c.w;
    desc.height = c.h;
    desc.format = c.format;
    desc.srgb = c.srgb;
    desc.mip_count = c.mips;
    desc.pixels = tight.data();
    desc.pixels_size = tight.size();
    const TextureId id = ext->createGnmTexture(desc, &err);
    CHECK(id != kInvalidTexture);
    CHECK(err.empty());
    if (id == kInvalidTexture) {
      std::cerr << "  create failed " << c.name << ": " << err << "\n";
      continue;
    }
    ids.push_back(id);
    handles.push_back(f.fake->last_created_handle);
    expected.add(expect_plan);

    CHECK(f.fake->last_upload_format == c.format);
    CHECK(f.fake->last_upload_srgb == c.srgb);
    CHECK_EQ(f.fake->last_upload_mip_count, c.mips);
    CHECK_EQ(f.fake->last_upload_pixels_size, tight.size());
    if (c.format == ps4::GnmTextureFormat::Rgba8 && c.mips == 1) {
      CHECK(f.fake->last_upload_had_rgba8);
      CHECK_EQ(f.fake->last_upload_size, tight.size());
    } else {
      CHECK(!f.fake->last_upload_had_rgba8);
    }
    const auto fit = f.fake->textures.find(handles.back());
    CHECK(fit != f.fake->textures.end());
    if (fit != f.fake->textures.end()) {
      CHECK(fit->second.rgba == tight);
      CHECK(fit->second.format == c.format);
      CHECK(fit->second.srgb == c.srgb);
      CHECK_EQ(fit->second.mip_count, c.mips);
      CHECK_EQ(fit->second.plan.tiled_size, expect_plan.tiled_size);
      CHECK_EQ(fit->second.plan.tight_size, expect_plan.tight_size);
    }
    const ps4::GnmTexturePlan got = ext->gnmTexturePlan(id);
    CHECK(got.format == c.format);
    CHECK_EQ(got.tiled_size, expect_plan.tiled_size);
    CHECK_EQ(got.tight_size, expect_plan.tight_size);
    CHECK_EQ(got.pitch_pixels, expect_plan.pitch_pixels);
    CHECK_EQ(got.mips.size(), static_cast<std::size_t>(c.mips));
  }
  CHECK_EQ(ids.size(), case_count);
  CHECK_EQ(f.fake->textures.size(), case_count);
  ps4::GnmTextureMemoryAccount mem = ext->gnmTextureMemory();
  CHECK_EQ(mem.texture_count, expected.texture_count);
  CHECK_EQ(mem.mip_count, expected.mip_count);
  CHECK_EQ(mem.tight_bytes, expected.tight_bytes);
  CHECK_EQ(mem.tiled_bytes, expected.tiled_bytes);
  CHECK_EQ(mem.padding_bytes, expected.padding_bytes);
  CHECK_EQ(mem.max_texture_tiled_bytes, expected.max_texture_tiled_bytes);
  CHECK_EQ(f.backend->stats().live_textures, static_cast<std::uint32_t>(case_count));
  // Live set is a few MiB, inside the UI budget target.
  CHECK(ps4::evaluate_gnm_texture_budget(mem.tiled_bytes, ps4::kGnmTextureUiBudgetTargetBytes,
                                         ps4::kGnmTextureUiBudgetCapBytes) ==
        ps4::GnmTextureBudgetVerdict::WithinTarget);

  // Null pixels create a zero-filled tight mip chain of the planned size.
  GnmTextureDesc zero_desc;
  zero_desc.width = 64;
  zero_desc.height = 64;
  zero_desc.format = ps4::GnmTextureFormat::Bc7;
  zero_desc.srgb = true;
  zero_desc.mip_count = 7;
  const TextureId zero_id = ext->createGnmTexture(zero_desc, &err);
  CHECK(zero_id != kInvalidTexture);
  ps4::GnmTexturePlan zero_plan;
  CHECK(ps4::plan_gnm_texture(zero_desc.format, true, 64, 64, 7, &zero_plan));
  const std::uint64_t zero_handle = f.fake->last_created_handle;
  const auto zit = f.fake->textures.find(zero_handle);
  CHECK(zit != f.fake->textures.end());
  if (zit != f.fake->textures.end()) {
    CHECK_EQ(zit->second.rgba.size(), zero_plan.tight_size);
    bool all_zero = true;
    for (std::uint8_t b : zit->second.rgba) {
      if (b != 0) {
        all_zero = false;
        break;
      }
    }
    CHECK(all_zero);
  }

  // Extended update replaces the whole tight chain of the same texture.
  const std::uint64_t tiled_before_updates = ext->gnmTextureMemory().tiled_bytes;
  const TextureId bc7_id = ids.back();
  const std::uint64_t bc7_handle = handles.back();
  const ps4::GnmTexturePlan bc7_plan = ext->gnmTexturePlan(bc7_id);
  std::vector<std::uint8_t> bc7_new(static_cast<std::size_t>(bc7_plan.tight_size));
  for (std::size_t k = 0; k < bc7_new.size(); ++k) {
    bc7_new[k] = pattern_byte(k + 7u);
  }
  CHECK(ext->updateGnmTexture(bc7_id, bc7_new.data(), bc7_new.size(), &err));
  CHECK(f.fake->last_upload_format == ps4::GnmTextureFormat::Bc7);
  CHECK(f.fake->last_upload_srgb);
  CHECK_EQ(f.fake->last_upload_mip_count, 1);
  CHECK(!f.fake->last_upload_had_rgba8);
  CHECK_EQ(f.fake->last_upload_pixels_size, bc7_new.size());
  CHECK(f.fake->textures[bc7_handle].rgba == bc7_new);
  // Multi-mip texture update keeps the same tiled size in accounting.
  const TextureId bc3_id = ids[5];
  const ps4::GnmTexturePlan bc3_plan = ext->gnmTexturePlan(bc3_id);
  std::vector<std::uint8_t> bc3_new(static_cast<std::size_t>(bc3_plan.tight_size), 0x3c);
  CHECK(ext->updateGnmTexture(bc3_id, bc3_new.data(), bc3_new.size(), &err));
  CHECK_EQ(f.fake->last_upload_mip_count, 9);
  CHECK(f.fake->textures[handles[5]].rgba == bc3_new);
  CHECK_EQ(ext->gnmTextureMemory().tiled_bytes, tiled_before_updates);

  // Extended update rejections.
  const std::uint64_t rej_before = f.backend->stats().rejected_commands;
  CHECK(!ext->updateGnmTexture(bc7_id, nullptr, bc7_new.size(), &err));
  CHECK(err.find("null or does not match") != std::string::npos);
  CHECK(!ext->updateGnmTexture(bc7_id, bc7_new.data(), bc7_new.size() - 1, &err));
  CHECK(!ext->updateGnmTexture(9999, bc7_new.data(), bc7_new.size(), &err));
  CHECK(err.find("invalid texture handle") != std::string::npos);
  // Public RGBA8 update cannot target an extended-API texture.
  CHECK(!f.backend->updateTexture(bc7_id, bc7_new.data(), bc7_new.size(), &err));
  CHECK(err.find("extended GNM texture API") != std::string::npos);
  CHECK_EQ(f.backend->stats().rejected_commands, rej_before + 4);
  f.fake->fail_update_texture = true;
  CHECK(!ext->updateGnmTexture(bc7_id, bc7_new.data(), bc7_new.size(), &err));
  CHECK(err == "fake texture update failed");
  CHECK_EQ(f.backend->stats().rejected_commands, rej_before + 5);
  f.fake->fail_update_texture = false;

  // Invalid extended descriptions are rejected before touching the device.
  const std::uint64_t reject_before = f.backend->stats().rejected_commands;
  const int create_calls_before = f.fake->create_texture_calls;
  GnmTextureDesc bad;
  CHECK(ext->createGnmTexture(bad, &err) == kInvalidTexture);
  CHECK(err.find("dimensions") != std::string::npos);
  bad = zero_desc;
  bad.format = static_cast<ps4::GnmTextureFormat>(42);
  CHECK(ext->createGnmTexture(bad, &err) == kInvalidTexture);
  CHECK(err.find("unknown texture format") != std::string::npos);
  bad = zero_desc;
  bad.format = ps4::GnmTextureFormat::R8;
  CHECK(ext->createGnmTexture(bad, &err) == kInvalidTexture);
  CHECK(err.find("does not support sRGB") != std::string::npos);
  bad = zero_desc;
  bad.mip_count = 0;
  CHECK(ext->createGnmTexture(bad, &err) == kInvalidTexture);
  CHECK(err.find("mip_count") != std::string::npos);
  bad = zero_desc;
  bad.mip_count = 8;  // 64x64 full chain is 7 levels
  CHECK(ext->createGnmTexture(bad, &err) == kInvalidTexture);
  bad = zero_desc;
  bad.pixels = bc7_new.data();
  bad.pixels_size = 1;
  CHECK(ext->createGnmTexture(bad, &err) == kInvalidTexture);
  CHECK(err.find("smaller than planned tight mip chain") != std::string::npos);
  CHECK_EQ(f.fake->create_texture_calls, create_calls_before);
  CHECK_EQ(f.backend->stats().rejected_commands, reject_before + 6);

  // validate_gnm_texture_upload direct checks.
  ps4::GnmTexturePlan vplan;
  GnmTextureUpload empty_upload;
  CHECK(!validate_gnm_texture_upload(empty_upload, &vplan, nullptr, nullptr, &err));
  CHECK(err.find("dimensions") != std::string::npos);
  GnmTextureUpload legacy_upload;
  legacy_upload.width = 2;
  legacy_upload.height = 2;
  legacy_upload.rgba8 = bc7_new.data();
  legacy_upload.size = 15;
  CHECK(!validate_gnm_texture_upload(legacy_upload, &vplan, nullptr, nullptr, &err));
  CHECK(err.find("legacy RGBA8") != std::string::npos);
  legacy_upload.size = 16;
  const std::uint8_t* resolved_pixels = nullptr;
  std::size_t resolved_size = 0;
  CHECK(validate_gnm_texture_upload(legacy_upload, &vplan, &resolved_pixels, &resolved_size,
                                    &err));
  CHECK(resolved_pixels == bc7_new.data());
  CHECK_EQ(resolved_size, 16u);
  CHECK_EQ(vplan.tiled_size, 256u);

  // Destroy everything: live memory accounting returns to zero.
  for (TextureId id : ids) {
    CHECK(f.backend->destroyTexture(id, &err));
  }
  CHECK(f.backend->destroyTexture(zero_id, &err));
  mem = ext->gnmTextureMemory();
  CHECK_EQ(mem.texture_count, 0u);
  CHECK_EQ(mem.mip_count, 0u);
  CHECK_EQ(mem.tight_bytes, 0u);
  CHECK_EQ(mem.tiled_bytes, 0u);
  CHECK_EQ(mem.padding_bytes, 0u);
  CHECK_EQ(f.backend->stats().live_textures, 0u);
  CHECK_EQ(ext->gnmTexturePlan(ids[0]).tiled_size, 0u);
}

}  // namespace

int main() {
  test_gnm_pure_helpers();
  test_gnm_flip_queue_state();
  test_gnm_shader_dir();
  test_gnm_backend_basics_and_init();
  test_gnm_backend_textures_pipelines();
  test_gnm_backend_frames_draws_and_resize();
  test_gnm_extended_texture_uploads();

  std::cout << "\nSummary: " << g_checks << " checks, " << g_failures << " failures\n";
  if (g_failures == 0) {
    std::cout << "[PASS] dg_ps4_gnm_tests\n";
  } else {
    std::cout << "[FAIL] dg_ps4_gnm_tests\n";
  }
  return g_failures == 0 ? 0 : 1;
}
