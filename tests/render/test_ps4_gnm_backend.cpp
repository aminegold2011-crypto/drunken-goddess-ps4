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
#include "render/texture_decode.h"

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
  TextureFormat format = TextureFormat::RGBA8;
  // Packed payload in `format` (named rgba for historical RGBA8 assertions).
  std::vector<std::uint8_t> rgba;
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
  // fix05 agent-39 round 2: device-side texture lifetime observation.
  int destroy_texture_calls_in_frame = 0;
  int destroy_texture_calls_after_shutdown = 0;
  std::vector<std::uint64_t> destroyed_handles;
  mutable int capture_calls = 0;
  bool initialized = false;
  bool in_frame = false;
  GnmDeviceConfig last_config{};
  std::pair<std::uint32_t, std::uint32_t> last_resize{0, 0};
  std::uint64_t next_handle = 0x100;
  std::uint64_t last_destroyed_handle = 0;
  std::unordered_map<std::uint64_t, FakeTexture> textures;
  std::vector<FrameRecord> frames;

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

  bool createTexture(const GnmTextureUpload& upload, std::uint64_t* out_handle,
                     std::string* error) override {
    ++create_texture_calls;
    if (fail_create_texture) {
      set_error(error, "fake texture create failed");
      return false;
    }
    const std::uint64_t expected = texture_storage_size(upload.width, upload.height, upload.format);
    if (expected == 0 || upload.rgba8 == nullptr || upload.size != expected) {
      set_error(error, "fake device received malformed upload");
      return false;
    }
    if (return_zero_handle) {
      *out_handle = 0;
      return true;
    }
    const std::uint64_t handle = next_handle++;
    FakeTexture tex;
    tex.width = upload.width;
    tex.height = upload.height;
    tex.format = upload.format;
    tex.rgba.assign(upload.rgba8, upload.rgba8 + upload.size);
    textures[handle] = std::move(tex);
    *out_handle = handle;
    return true;
  }

  bool updateTexture(std::uint64_t handle, const GnmTextureUpload& upload,
                     std::string* error) override {
    ++update_texture_calls;
    if (fail_update_texture) {
      set_error(error, "fake texture update failed");
      return false;
    }
    auto it = textures.find(handle);
    if (it == textures.end()) {
      set_error(error, "fake update of unknown handle");
      return false;
    }
    const std::uint64_t expected =
        texture_storage_size(it->second.width, it->second.height, it->second.format);
    if (upload.format != it->second.format || upload.rgba8 == nullptr ||
        upload.size != expected) {
      set_error(error, "fake update received malformed upload");
      return false;
    }
    it->second.rgba.assign(upload.rgba8, upload.rgba8 + upload.size);
    return true;
  }

  void destroyTexture(std::uint64_t handle) override {
    ++destroy_texture_calls;
    if (in_frame) {
      ++destroy_texture_calls_in_frame;
    }
    if (shutdown_calls > 0) {
      ++destroy_texture_calls_after_shutdown;
    }
    last_destroyed_handle = handle;
    destroyed_handles.push_back(handle);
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

// fix05 helper agent-39 (round 2): production frame order in
// src/ps4_app/ps4_entry.cpp + ps4_runtime_ports.cpp is
//   beginFrame -> movie draw -> overlay callback (RuntimeEngine::tick ->
//   MoviePresentationService::tick) -> endFrame.
// When a fullscreen movie ends with KeepOnEnd=false (or a resumed script emits
// StopMovie / Play*Movie) inside that overlay callback, VideoPlayer::close()
// calls Ps4VideoPresenter::onVideoClosed() -> Renderer::destroyTexture() while
// the current DCB already references the texture and before endFrame submits
// it. The PS4 GNM device keeps up to max_pending_flips (2) flips in flight, so
// the backend must keep the device allocation alive until the last frame that
// sampled the texture has retired (two further submitted frames).
void test_gnm_texture_retirement_lifetime() {
  std::cout << "[test] GNM backend deferred device texture retirement across frames\n";

  Fixture f = make_backend();
  std::string err;
  CHECK(f.backend->initialize(test_config(64, 32), &err));
  const PipelineId pipeline = f.backend->createPipeline(PipelineDesc{}, &err);
  CHECK(pipeline != kInvalidPipeline);

  const std::uint8_t texels[16] = {1,  2,  3,  4,  5,  6,  7,  8,
                                   9,  10, 11, 12, 13, 14, 15, 16};
  auto create2x2 = [&](std::uint64_t expected_handle) -> TextureId {
    TextureDesc d;
    d.width = 2;
    d.height = 2;
    d.format = TextureFormat::RGBA8;
    d.pixels = texels;
    d.pixels_size = sizeof(texels);
    const TextureId id = f.backend->createTexture(d, &err);
    CHECK(id != kInvalidTexture);
    CHECK_EQ(f.fake->textures.count(expected_handle), 1);
    return id;
  };
  Vertex tri[3];
  tri[0].x = 0.0f;
  tri[0].y = 0.0f;
  tri[1].x = 64.0f;
  tri[1].y = 0.0f;
  tri[2].x = 32.0f;
  tri[2].y = 32.0f;
  auto submitEmptyFrame = [&]() {
    CHECK(f.backend->beginFrame(Color::black(), &err));
    CHECK(f.backend->endFrame(&err));
  };

  // --- Case A: destroy inside the active frame after the draw recorded the
  // texture in the open command buffer (the production overlay pattern). ---
  {
    const TextureId t = create2x2(0x100);
    CHECK(f.backend->beginFrame(Color::black(), &err));
    CHECK(f.backend->drawTriangles(pipeline, t, tri, 3, &err));
    CHECK(f.fake->in_frame);
    CHECK_EQ(f.backend->stats().live_textures, 1);
    CHECK(f.backend->destroyTexture(t, &err));
    // Logical texture record is gone immediately (stats + handle validation),
    // but the device allocation is NOT released while the frame is open.
    CHECK_EQ(f.backend->stats().live_textures, 0);
    CHECK_EQ(f.backend->stats().texture_destroys, 1);
    CHECK_EQ(f.fake->destroy_texture_calls, 0);
    CHECK_EQ(f.fake->destroy_texture_calls_in_frame, 0);
    CHECK_EQ(f.fake->textures.count(0x100), 1);
    CHECK(!f.backend->drawTriangles(pipeline, t, tri, 3, &err));
    CHECK(err.find("invalid texture handle") != std::string::npos);
    CHECK(f.backend->endFrame(&err));  // frame 1 submitted (samples 0x100)
    CHECK_EQ(f.backend->stats().frame_index, 1);
    CHECK_EQ(f.fake->destroy_texture_calls, 0);
    CHECK_EQ(f.fake->textures.count(0x100), 1);
    submitEmptyFrame();  // frame 2
    CHECK_EQ(f.backend->stats().frame_index, 2);
    CHECK_EQ(f.fake->destroy_texture_calls, 0);
    CHECK_EQ(f.fake->textures.count(0x100), 1);
    submitEmptyFrame();  // frame 3: last_use(1) + 2 == 3 -> retired
    CHECK_EQ(f.backend->stats().frame_index, 3);
    CHECK_EQ(f.fake->destroy_texture_calls, 1);
    CHECK_EQ(f.fake->last_destroyed_handle, 0x100);
    CHECK_EQ(f.fake->textures.count(0x100), 0);
    CHECK_EQ(f.fake->destroy_texture_calls_in_frame, 0);
  }

  // --- Case B: destroy between frames after the last submitted frame. ---
  {
    const TextureId t = create2x2(0x101);
    CHECK(f.backend->beginFrame(Color::black(), &err));
    CHECK(f.backend->drawTriangles(pipeline, t, tri, 3, &err));
    CHECK(f.backend->endFrame(&err));  // frame 4
    CHECK_EQ(f.backend->stats().frame_index, 4);
    CHECK(f.backend->destroyTexture(t, &err));
    CHECK_EQ(f.fake->destroy_texture_calls, 1);
    CHECK_EQ(f.fake->textures.count(0x101), 1);
    submitEmptyFrame();  // frame 5
    CHECK_EQ(f.fake->destroy_texture_calls, 1);
    CHECK_EQ(f.fake->textures.count(0x101), 1);
    submitEmptyFrame();  // frame 6
    CHECK_EQ(f.fake->destroy_texture_calls, 2);
    CHECK_EQ(f.fake->last_destroyed_handle, 0x101);
    CHECK_EQ(f.fake->textures.count(0x101), 0);
  }

  // --- Case C: a failed device endFrame does not retire a frame. ---
  {
    const TextureId t = create2x2(0x102);
    CHECK(f.backend->beginFrame(Color::black(), &err));
    CHECK(f.backend->drawTriangles(pipeline, t, tri, 3, &err));
    CHECK(f.backend->endFrame(&err));  // frame 7
    CHECK(f.backend->destroyTexture(t, &err));
    CHECK(f.backend->beginFrame(Color::black(), &err));
    f.fake->fail_end = true;
    CHECK(!f.backend->endFrame(&err));
    f.fake->fail_end = false;
    CHECK_EQ(f.backend->stats().frame_index, 7);
    CHECK_EQ(f.fake->destroy_texture_calls, 2);
    submitEmptyFrame();  // frame 8
    CHECK_EQ(f.fake->destroy_texture_calls, 2);
    submitEmptyFrame();  // frame 9
    CHECK_EQ(f.backend->stats().frame_index, 9);
    CHECK_EQ(f.fake->destroy_texture_calls, 3);
    CHECK_EQ(f.fake->last_destroyed_handle, 0x102);
  }

  // --- Case D: destroy mid-frame on a texture not drawn in that frame but
  // sampled by the previous submitted frame. ---
  {
    const TextureId t = create2x2(0x103);
    CHECK(f.backend->beginFrame(Color::black(), &err));
    CHECK(f.backend->drawTriangles(pipeline, t, tri, 3, &err));
    CHECK(f.backend->endFrame(&err));  // frame 10
    CHECK(f.backend->beginFrame(Color::black(), &err));  // frame 11 open
    CHECK(f.backend->destroyTexture(t, &err));
    CHECK_EQ(f.fake->destroy_texture_calls_in_frame, 0);
    CHECK_EQ(f.fake->destroy_texture_calls, 3);
    CHECK_EQ(f.fake->textures.count(0x103), 1);
    CHECK(f.backend->endFrame(&err));  // frame 11
    CHECK_EQ(f.fake->destroy_texture_calls, 3);
    submitEmptyFrame();  // frame 12
    CHECK_EQ(f.fake->destroy_texture_calls, 4);
    CHECK_EQ(f.fake->last_destroyed_handle, 0x103);
  }

  // --- Case E: every draw refreshes the last-used frame serial. ---
  {
    const TextureId t = create2x2(0x104);
    for (int i = 0; i < 2; ++i) {  // frames 13, 14
      CHECK(f.backend->beginFrame(Color::black(), &err));
      CHECK(f.backend->drawTriangles(pipeline, t, tri, 3, &err));
      CHECK(f.backend->endFrame(&err));
    }
    CHECK_EQ(f.backend->stats().frame_index, 14);
    CHECK(f.backend->destroyTexture(t, &err));
    CHECK_EQ(f.fake->destroy_texture_calls, 4);
    submitEmptyFrame();  // frame 15
    CHECK_EQ(f.fake->destroy_texture_calls, 4);
    submitEmptyFrame();  // frame 16
    CHECK_EQ(f.fake->destroy_texture_calls, 5);
    CHECK_EQ(f.fake->last_destroyed_handle, 0x104);
    CHECK(!f.backend->destroyTexture(t, &err));  // already retired
    CHECK_EQ(f.fake->destroy_texture_calls, 5);
  }

  // --- Case F: resize keeps retired handles; shutdown releases them through
  // the device before device->shutdown(). ---
  {
    const TextureId t6 = create2x2(0x105);
    CHECK(f.backend->beginFrame(Color::black(), &err));
    CHECK(f.backend->drawTriangles(pipeline, t6, tri, 3, &err));
    CHECK(f.backend->endFrame(&err));  // frame 17
    CHECK(f.backend->destroyTexture(t6, &err));
    const TextureId t7 = create2x2(0x106);
    CHECK(f.backend->beginFrame(Color::black(), &err));  // frame 18 open
    CHECK(f.backend->drawTriangles(pipeline, t7, tri, 3, &err));
    CHECK(f.backend->destroyTexture(t7, &err));
    CHECK(f.backend->endFrame(&err));  // frame 18
    CHECK_EQ(f.fake->destroy_texture_calls, 5);
    CHECK_EQ(f.fake->textures.count(0x105), 1);
    CHECK_EQ(f.fake->textures.count(0x106), 1);
    CHECK(f.backend->resize(128, 64, &err));
    CHECK_EQ(f.fake->destroy_texture_calls, 5);
    CHECK_EQ(f.fake->textures.count(0x105), 1);
    CHECK_EQ(f.fake->textures.count(0x106), 1);
    f.backend->shutdown();
    CHECK_EQ(f.fake->shutdown_calls, 1);
    CHECK_EQ(f.fake->destroy_texture_calls, 7);
    CHECK_EQ(f.fake->last_destroyed_handle, 0x106);
    CHECK_EQ(f.fake->destroy_texture_calls_after_shutdown, 0);
    CHECK_EQ(f.fake->textures.count(0x105), 0);
    CHECK_EQ(f.fake->textures.count(0x106), 0);
    CHECK(!f.backend->isInitialized());
  }

  // No device texture was ever released while a frame was active.
  CHECK_EQ(f.fake->destroy_texture_calls_in_frame, 0);
  CHECK_EQ(f.fake->destroyed_handles.size(), 7);
  const std::uint64_t expected_handles[] = {0x100, 0x101, 0x102, 0x103,
                                            0x104, 0x105, 0x106};
  if (f.fake->destroyed_handles.size() == 7) {
    for (std::size_t i = 0; i < 7; ++i) {
      CHECK_EQ(f.fake->destroyed_handles[i], expected_handles[i]);
    }
  }
}

void test_gnm_native_texture_formats() {
  std::cout << "[test] GNM native texture formats (BGRA8/R8/BC1/BC3/BC7)\n";

  // Packed storage sizes: BCn blocks round dimensions up to 4x4 blocks.
  CHECK_EQ(texture_storage_size(5, 5, TextureFormat::BC1), 32);
  CHECK_EQ(texture_storage_size(5, 5, TextureFormat::BC3), 64);
  CHECK_EQ(texture_storage_size(5, 5, TextureFormat::BC7), 64);
  CHECK_EQ(texture_storage_size(4, 4, TextureFormat::BC1), 8);
  CHECK_EQ(texture_storage_size(4, 4, TextureFormat::BC3), 16);
  CHECK_EQ(texture_storage_size(4, 4, TextureFormat::BC7), 16);
  CHECK_EQ(texture_storage_size(5, 5, TextureFormat::BGRA8), 100);
  CHECK_EQ(texture_storage_size(5, 5, TextureFormat::R8), 25);
  CHECK_EQ(gnm_required_texture_bytes(5, 5, TextureFormat::BC7), 64);
  CHECK_EQ(gnm_required_texture_bytes(0, 5, TextureFormat::BC7), 0);
  CHECK_EQ(gnm_required_texture_bytes(5, 5, static_cast<TextureFormat>(9)), 0);

  // GPU-direct native formats vs CPU-normalized legacy RGBA8/RGB8.
  CHECK(!gnm_texture_gpu_direct(TextureFormat::RGBA8));
  CHECK(!gnm_texture_gpu_direct(TextureFormat::RGB8));
  CHECK(gnm_texture_gpu_direct(TextureFormat::BGRA8));
  CHECK(gnm_texture_gpu_direct(TextureFormat::R8));
  CHECK(gnm_texture_gpu_direct(TextureFormat::BC1));
  CHECK(gnm_texture_gpu_direct(TextureFormat::BC3));
  CHECK(gnm_texture_gpu_direct(TextureFormat::BC7));
  CHECK(!gnm_texture_gpu_direct(static_cast<TextureFormat>(9)));

  Fixture f = make_backend();
  std::string err;
  CHECK(f.backend->initialize(test_config(64, 64), &err));

  // BGRA8 2x2: native payload reaches the device verbatim in BGRA8 format.
  const std::uint8_t bgra[16] = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16};
  TextureDesc d;
  d.width = 2;
  d.height = 2;
  d.format = TextureFormat::BGRA8;
  d.pixels = bgra;
  d.pixels_size = sizeof(bgra);
  const TextureId bgra_id = f.backend->createTexture(d, &err);
  CHECK(bgra_id != kInvalidTexture);
  CHECK_EQ(f.fake->create_texture_calls, 1);
  CHECK(f.fake->textures.count(0x100) == 1);
  CHECK(f.fake->textures[0x100].format == TextureFormat::BGRA8);
  CHECK(f.fake->textures[0x100].rgba == std::vector<std::uint8_t>(bgra, bgra + 16));

  const std::uint8_t bgra2[16] = {16, 15, 14, 13, 12, 11, 10, 9,
                                  8,  7,  6,  5,  4,  3,  2,  1};
  CHECK(!f.backend->updateTexture(bgra_id, bgra2, sizeof(bgra2) - 1, &err));
  CHECK(err.find("null or too small") != std::string::npos);
  CHECK(f.backend->updateTexture(bgra_id, bgra2, sizeof(bgra2), &err));
  CHECK_EQ(f.fake->update_texture_calls, 1);
  CHECK(f.fake->textures[0x100].rgba == std::vector<std::uint8_t>(bgra2, bgra2 + 16));
  CHECK(f.fake->textures[0x100].rgba[0] == 16 && f.fake->textures[0x100].rgba[3] == 13);

  // R8 5x3 coverage payload: width*height bytes, R8 format.
  std::vector<std::uint8_t> r8(15);
  for (std::size_t i = 0; i < r8.size(); ++i) r8[i] = static_cast<std::uint8_t>(i * 17u);
  d = TextureDesc{};
  d.width = 5;
  d.height = 3;
  d.format = TextureFormat::R8;
  d.pixels = r8.data();
  d.pixels_size = r8.size();
  const TextureId r8_id = f.backend->createTexture(d, &err);
  CHECK(r8_id != kInvalidTexture);
  CHECK(f.fake->textures[0x101].format == TextureFormat::R8);
  CHECK(f.fake->textures[0x101].rgba == r8);
  d.pixels_size = r8.size() - 1;
  CHECK(f.backend->createTexture(d, &err) == kInvalidTexture);
  CHECK(err.find("smaller than width*height*bpp") != std::string::npos);

  // BC1 5x5 = 2x2 blocks * 8 = 32 bytes. Trailing mip bytes in the converted
  // pack payload are ignored (top mip only is uploaded).
  std::vector<std::uint8_t> bc1(32 + 12);
  for (std::size_t i = 0; i < bc1.size(); ++i) bc1[i] = static_cast<std::uint8_t>(0xA0u + i);
  d = TextureDesc{};
  d.width = 5;
  d.height = 5;
  d.format = TextureFormat::BC1;
  d.pixels = bc1.data();
  d.pixels_size = bc1.size();
  const TextureId bc1_id = f.backend->createTexture(d, &err);
  CHECK(bc1_id != kInvalidTexture);
  CHECK(f.fake->textures[0x102].format == TextureFormat::BC1);
  CHECK_EQ(f.fake->textures[0x102].rgba.size(), 32);
  CHECK(std::memcmp(f.fake->textures[0x102].rgba.data(), bc1.data(), 32) == 0);
  d.pixels_size = 31;
  CHECK(f.backend->createTexture(d, &err) == kInvalidTexture);

  // BC3 3x3 = 1 block * 16 bytes.
  std::vector<std::uint8_t> bc3(16);
  for (std::size_t i = 0; i < bc3.size(); ++i) bc3[i] = static_cast<std::uint8_t>(0x30u + i);
  d = TextureDesc{};
  d.width = 3;
  d.height = 3;
  d.format = TextureFormat::BC3;
  d.pixels = bc3.data();
  d.pixels_size = bc3.size();
  const TextureId bc3_id = f.backend->createTexture(d, &err);
  CHECK(bc3_id != kInvalidTexture);
  CHECK(f.fake->textures[0x103].format == TextureFormat::BC3);
  CHECK(f.fake->textures[0x103].rgba == bc3);

  // BC7 2x1 = 1 block * 16 bytes; update path keeps the BC7 format.
  std::vector<std::uint8_t> bc7(16, 0x5Au);
  d = TextureDesc{};
  d.width = 2;
  d.height = 1;
  d.format = TextureFormat::BC7;
  d.pixels = bc7.data();
  d.pixels_size = bc7.size();
  const TextureId bc7_id = f.backend->createTexture(d, &err);
  CHECK(bc7_id != kInvalidTexture);
  CHECK(f.fake->textures[0x104].format == TextureFormat::BC7);
  CHECK(f.fake->textures[0x104].rgba == bc7);
  std::vector<std::uint8_t> bc7_new(16, 0x77u);
  CHECK(f.backend->updateTexture(bc7_id, bc7_new.data(), bc7_new.size(), &err));
  CHECK(f.fake->textures[0x104].rgba == bc7_new);
  CHECK(f.fake->textures[0x104].format == TextureFormat::BC7);

  RenderStats st = f.backend->stats();
  CHECK_EQ(st.texture_creates, 5);
  CHECK_EQ(st.live_textures, 5);
  CHECK(f.backend->destroyTexture(bc7_id, &err));
  CHECK_EQ(f.fake->destroy_texture_calls, 1);
}

}  // namespace

int main() {
  test_gnm_pure_helpers();
  test_gnm_flip_queue_state();
  test_gnm_shader_dir();
  test_gnm_backend_basics_and_init();
  test_gnm_backend_textures_pipelines();
  test_gnm_native_texture_formats();
  test_gnm_backend_frames_draws_and_resize();
  test_gnm_texture_retirement_lifetime();

  std::cout << "\nSummary: " << g_checks << " checks, " << g_failures << " failures\n";
  if (g_failures == 0) {
    std::cout << "[PASS] dg_ps4_gnm_tests\n";
  } else {
    std::cout << "[FAIL] dg_ps4_gnm_tests\n";
  }
  return g_failures == 0 ? 0 : 1;
}
