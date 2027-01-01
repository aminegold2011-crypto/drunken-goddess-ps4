// Host unit/integration tests for dg::render (renderer.h + null/software backends).
//
// Usage:
//   dg_render_tests [--output-dir <dir>]
//   dg_render_tests --emit-golden <dir>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

#include "render/backend.h"
#include "render/image_io.h"
#include "render/renderer.h"

namespace fs = std::filesystem;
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

Color pixel_at(const std::vector<std::uint8_t>& rgba, std::uint32_t width, std::uint32_t x,
               std::uint32_t y) {
  const std::size_t i = (static_cast<std::size_t>(y) * width + x) * 4u;
  if (i + 3 >= rgba.size()) {
    return Color(1, 2, 3, 4);  // sentinel
  }
  return Color(rgba[i + 0], rgba[i + 1], rgba[i + 2], rgba[i + 3]);
}

#define CHECK_PIXEL(rgba, width, x, y, expected)                                            \
  do {                                                                                      \
    ++g_checks;                                                                             \
    const Color got_ = pixel_at((rgba), (width), (x), (y));                                 \
    const Color exp_ = (expected);                                                          \
    if (got_ != exp_) {                                                                     \
      ++g_failures;                                                                         \
      std::cerr << "FAIL " << __FILE__ << ":" << __LINE__ << ": pixel(" << (x) << ","       \
                << (y) << ") = (" << int(got_.r) << "," << int(got_.g) << "," << int(got_.b) \
                << "," << int(got_.a) << "), expected (" << int(exp_.r) << ","               \
                << int(exp_.g) << "," << int(exp_.b) << "," << int(exp_.a) << ")\n";        \
    }                                                                                       \
  } while (0)

bool read_file(const fs::path& path, std::vector<std::uint8_t>& out) {
  std::ifstream f(path, std::ios::binary);
  if (!f) {
    return false;
  }
  out.assign(std::istreambuf_iterator<char>(f), std::istreambuf_iterator<char>());
  return true;
}

bool write_file(const fs::path& path, const std::vector<std::uint8_t>& data) {
  std::ofstream f(path, std::ios::binary | std::ios::trunc);
  if (!f) {
    return false;
  }
  f.write(reinterpret_cast<const char*>(data.data()),
          static_cast<std::streamsize>(data.size()));
  return static_cast<bool>(f);
}

std::uint32_t be32(const std::uint8_t* p) {
  return (static_cast<std::uint32_t>(p[0]) << 24) | (static_cast<std::uint32_t>(p[1]) << 16) |
         (static_cast<std::uint32_t>(p[2]) << 8) | static_cast<std::uint32_t>(p[3]);
}

std::uint32_t test_crc32(const std::uint8_t* data, std::size_t size) {
  std::uint32_t c = 0xFFFFFFFFu;
  for (std::size_t i = 0; i < size; ++i) {
    c ^= data[i];
    for (int k = 0; k < 8; ++k) {
      c = (c & 1u) != 0u ? (0xEDB88320u ^ (c >> 1)) : (c >> 1);
    }
  }
  return c ^ 0xFFFFFFFFu;
}

std::uint32_t test_adler32(const std::uint8_t* data, std::size_t size) {
  std::uint32_t a = 1;
  std::uint32_t b = 0;
  for (std::size_t i = 0; i < size; ++i) {
    a = (a + data[i]) % 65521u;
    b = (b + a) % 65521u;
  }
  return (b << 16) | a;
}

// Independent decoder for the minimal PNG subset produced by encode_png:
// 8-bit RGBA, filter 0 rows, zlib stream using stored deflate blocks. Verifies
// chunk CRCs and the Adler-32 trailer, then returns the raw RGBA pixels.
bool decode_stored_png(const std::vector<std::uint8_t>& png, std::uint32_t& width,
                       std::uint32_t& height, std::vector<std::uint8_t>& rgba,
                       std::string& err) {
  static const std::uint8_t kSig[8] = {0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A};
  if (png.size() < 8 || std::memcmp(png.data(), kSig, 8) != 0) {
    err = "bad PNG signature";
    return false;
  }
  std::size_t offset = 8;
  bool saw_ihdr = false;
  bool saw_iend = false;
  std::vector<std::uint8_t> idat;
  while (offset + 12 <= png.size()) {
    const std::uint32_t len = be32(png.data() + offset);
    if (offset + 12 + static_cast<std::size_t>(len) > png.size()) {
      err = "chunk length out of bounds";
      return false;
    }
    const char* type = reinterpret_cast<const char*>(png.data() + offset + 4);
    const std::uint8_t* data = png.data() + offset + 8;
    const std::uint32_t crc = be32(data + len);
    if (test_crc32(png.data() + offset + 4, static_cast<std::size_t>(len) + 4) != crc) {
      err = "chunk CRC mismatch";
      return false;
    }
    if (std::memcmp(type, "IHDR", 4) == 0) {
      if (len != 13) {
        err = "bad IHDR length";
        return false;
      }
      width = be32(data);
      height = be32(data + 4);
      if (data[8] != 8 || data[9] != 6 || data[10] != 0 || data[11] != 0 || data[12] != 0) {
        err = "unexpected IHDR fields";
        return false;
      }
      saw_ihdr = true;
    } else if (std::memcmp(type, "IDAT", 4) == 0) {
      idat.insert(idat.end(), data, data + len);
    } else if (std::memcmp(type, "IEND", 4) == 0) {
      if (len != 0) {
        err = "bad IEND length";
        return false;
      }
      saw_iend = true;
    }
    offset += 12 + static_cast<std::size_t>(len);
  }
  if (!saw_ihdr || !saw_iend || offset != png.size()) {
    err = "missing IHDR/IEND or trailing bytes";
    return false;
  }
  if (idat.size() < 6 || idat[0] != 0x78 || ((idat[0] << 8) | idat[1]) % 31 != 0) {
    err = "bad zlib header";
    return false;
  }
  std::vector<std::uint8_t> raw;
  std::size_t pos = 2;
  bool final_block = false;
  while (!final_block) {
    if (pos + 5 > idat.size() - 4) {
      err = "truncated stored deflate block";
      return false;
    }
    const std::uint8_t header = idat[pos++];
    if ((header & 0x06u) != 0u) {
      err = "non-stored deflate block";
      return false;
    }
    final_block = (header & 0x01u) != 0u;
    const std::uint16_t len = static_cast<std::uint16_t>(idat[pos] | (idat[pos + 1] << 8));
    const std::uint16_t nlen = static_cast<std::uint16_t>(idat[pos + 2] | (idat[pos + 3] << 8));
    pos += 4;
    if (static_cast<std::uint16_t>(~len) != nlen) {
      err = "stored block LEN/NLEN mismatch";
      return false;
    }
    if (pos + len > idat.size() - 4) {
      err = "stored block payload truncated";
      return false;
    }
    raw.insert(raw.end(), idat.begin() + static_cast<std::ptrdiff_t>(pos),
               idat.begin() + static_cast<std::ptrdiff_t>(pos + len));
    pos += len;
  }
  if (pos + 4 != idat.size()) {
    err = "unexpected trailing zlib bytes";
    return false;
  }
  if (be32(idat.data() + pos) != test_adler32(raw.data(), raw.size())) {
    err = "Adler-32 mismatch";
    return false;
  }
  const std::size_t row_bytes = static_cast<std::size_t>(width) * 4u;
  if (raw.size() != static_cast<std::size_t>(height) * (row_bytes + 1u)) {
    err = "raw scanline size mismatch";
    return false;
  }
  rgba.clear();
  rgba.reserve(static_cast<std::size_t>(width) * height * 4u);
  for (std::uint32_t y = 0; y < height; ++y) {
    const std::uint8_t* row = raw.data() + static_cast<std::size_t>(y) * (row_bytes + 1u);
    if (row[0] != 0u) {
      err = "unexpected row filter byte";
      return false;
    }
    rgba.insert(rgba.end(), row + 1, row + 1 + row_bytes);
  }
  return true;
}

struct Artifacts {
  std::vector<std::uint8_t> rgba;
  std::vector<std::uint8_t> ppm;
  std::vector<std::uint8_t> png;
  RenderStats stats;
  bool ok = false;
  std::string error;
};

Artifacts render_triangle_scene() {
  Artifacts out;
  Renderer r;
  RendererConfig cfg;
  cfg.backend = BackendKind::Software;
  cfg.width = 32;
  cfg.height = 32;
  if (!r.initialize(cfg, &out.error)) {
    return out;
  }
  PipelineDesc pd;
  pd.blend = BlendMode::None;
  const PipelineId pipe = r.createPipeline(pd, &out.error);
  if (pipe == kInvalidPipeline) {
    return out;
  }
  if (!r.beginFrame(Color(16, 24, 40, 255), &out.error)) {
    return out;
  }
  if (!r.drawTriangle(pipe, kInvalidTexture, make_vertex(2.0f, 2.0f, Color(255, 0, 0)),
                      make_vertex(29.0f, 2.0f, Color(0, 255, 0)),
                      make_vertex(2.0f, 29.0f, Color(0, 0, 255)), &out.error)) {
    return out;
  }
  if (!r.endFrame(&out.error)) {
    return out;
  }
  out.stats = r.stats();
  if (!r.captureFrame(out.rgba, &out.error)) {
    return out;
  }
  out.ppm = encode_ppm(out.rgba.data(), cfg.width, cfg.height);
  out.png = encode_png(out.rgba.data(), cfg.width, cfg.height);
  out.ok = true;
  return out;
}

Artifacts render_quad_scene() {
  Artifacts out;
  Renderer r;
  RendererConfig cfg;
  cfg.backend = BackendKind::Software;
  cfg.width = 64;
  cfg.height = 48;
  if (!r.initialize(cfg, &out.error)) {
    return out;
  }
  PipelineDesc pd;
  pd.blend = BlendMode::None;
  const PipelineId pipe = r.createPipeline(pd, &out.error);
  if (pipe == kInvalidPipeline) {
    return out;
  }
  if (!r.beginFrame(Color(10, 10, 20, 255), &out.error)) {
    return out;
  }
  if (!r.drawQuad(pipe, kInvalidTexture, make_vertex(16.0f, 8.0f, Color(255, 0, 0)),
                  make_vertex(48.0f, 8.0f, Color(0, 255, 0)),
                  make_vertex(48.0f, 40.0f, Color(0, 0, 255)),
                  make_vertex(16.0f, 40.0f, Color(255, 255, 255)), &out.error)) {
    return out;
  }
  if (!r.endFrame(&out.error)) {
    return out;
  }
  out.stats = r.stats();
  if (!r.captureFrame(out.rgba, &out.error)) {
    return out;
  }
  out.ppm = encode_ppm(out.rgba.data(), cfg.width, cfg.height);
  out.png = encode_png(out.rgba.data(), cfg.width, cfg.height);
  out.ok = true;
  return out;
}

Artifacts render_textured_scene() {
  Artifacts out;
  Renderer r;
  RendererConfig cfg;
  cfg.backend = BackendKind::Software;
  cfg.width = 32;
  cfg.height = 32;
  if (!r.initialize(cfg, &out.error)) {
    return out;
  }
  const std::uint8_t texels[16] = {
      255, 0,   0,   255,  // TL: red
      0,   255, 0,   255,  // TR: green
      0,   0,   255, 255,  // BL: blue
      255, 255, 255, 255,  // BR: white
  };
  TextureDesc td;
  td.width = 2;
  td.height = 2;
  td.format = TextureFormat::RGBA8;
  td.pixels = texels;
  td.pixels_size = sizeof(texels);
  const TextureId tex = r.createTexture(td, &out.error);
  if (tex == kInvalidTexture) {
    return out;
  }
  PipelineDesc pd;
  pd.blend = BlendMode::None;
  const PipelineId pipe = r.createPipeline(pd, &out.error);
  if (pipe == kInvalidPipeline) {
    return out;
  }
  if (!r.beginFrame(Color::black(), &out.error)) {
    return out;
  }
  const Rect dst{0.0f, 0.0f, 32.0f, 32.0f};
  if (!r.drawRect(pipe, tex, dst, Color::white(), UvRect::full(), &out.error)) {
    return out;
  }
  if (!r.endFrame(&out.error)) {
    return out;
  }
  out.stats = r.stats();
  if (!r.captureFrame(out.rgba, &out.error)) {
    return out;
  }
  out.ppm = encode_ppm(out.rgba.data(), cfg.width, cfg.height);
  out.png = encode_png(out.rgba.data(), cfg.width, cfg.height);
  out.ok = true;
  return out;
}

void test_null_backend() {
  std::cout << "[test] null backend tracking\n";
  Renderer r;
  std::string err;
  CHECK(!r.isInitialized());
  CHECK(std::string(r.backendName()) == "none");
  CHECK(!r.beginFrame(Color::black(), &err));
  CHECK(err.find("not initialized") != std::string::npos);

  RendererConfig cfg;
  cfg.backend = BackendKind::Null;
  cfg.width = 320;
  cfg.height = 200;
  err.clear();
  CHECK(r.initialize(cfg, &err));
  CHECK(r.isInitialized());
  CHECK(r.backendKind() == BackendKind::Null);
  CHECK(std::string(r.backendName()) == "null");
  CHECK_EQ(r.width(), 320);
  CHECK_EQ(r.height(), 200);
  const BackendCapabilities caps = r.capabilities();
  CHECK(!caps.supports_capture);
  CHECK(caps.supports_textures);
  CHECK(caps.supports_resize);
  CHECK_EQ(caps.max_texture_dimension, 16384);

  CHECK(!r.initialize(cfg, &err));  // already initialized
  CHECK(err.find("already initialized") != std::string::npos);

  const PipelineId pipe = r.createPipeline(PipelineDesc{}, &err);
  CHECK(pipe != kInvalidPipeline);
  const std::uint8_t texel[4] = {1, 2, 3, 255};
  TextureDesc td;
  td.width = 1;
  td.height = 1;
  td.pixels = texel;
  td.pixels_size = sizeof(texel);
  const TextureId tex = r.createTexture(td, &err);
  CHECK(tex != kInvalidTexture);
  CHECK(true == r.updateTexture(tex, texel, sizeof(texel), &err));
  CHECK(!r.updateTexture(tex, texel, 3, &err));
  CHECK(err.find("too small") != std::string::npos);

  const Color clear(1, 2, 3, 4);
  CHECK(r.beginFrame(clear, &err));
  CHECK(r.inFrame());
  const std::uint64_t rejected_before_dup = r.stats().rejected_commands;
  CHECK(!r.beginFrame(clear, &err));  // nested beginFrame
  CHECK(err.find("already active") != std::string::npos);
  CHECK_EQ(r.stats().rejected_commands, rejected_before_dup + 1);
  CHECK(!r.resize(100, 100, &err));  // resize inside frame
  CHECK(err.find("frame") != std::string::npos);

  CHECK(r.drawTriangle(pipe, kInvalidTexture, make_vertex(0, 0), make_vertex(1, 0),
                       make_vertex(0, 1), &err));
  CHECK(r.drawQuad(pipe, tex, make_vertex(0, 0), make_vertex(2, 0), make_vertex(2, 2),
                   make_vertex(0, 2), &err));
  const Rect rect{0, 0, 10, 20};
  CHECK(r.drawRect(pipe, tex, rect, Color::white(), UvRect::full(), &err));

  RenderStats st = r.stats();
  CHECK_EQ(st.draw_calls, 3);
  CHECK_EQ(st.triangles, 5);
  CHECK_EQ(st.vertices, 15);
  CHECK_EQ(st.frames_begun, 1);
  CHECK_EQ(st.frame_index, 0);
  CHECK(st.in_frame);
  CHECK(st.last_clear_color == clear);
  CHECK_EQ(st.live_textures, 1);
  CHECK_EQ(st.live_pipelines, 1);
  CHECK_EQ(st.fragments, 0);

  CHECK(r.endFrame(&err));
  CHECK(!r.inFrame());
  st = r.stats();
  CHECK_EQ(st.frame_index, 1);
  // Rejected so far: undersized updateTexture (1), nested beginFrame (2),
  // resize while in frame (3).
  CHECK_EQ(st.rejected_commands, 3);
  CHECK(!r.endFrame(&err));  // no active frame
  CHECK(err.find("without a matching beginFrame") != std::string::npos);
  CHECK_EQ(r.stats().rejected_commands, 4);

  // Draw outside frame must fail and increment rejected_commands.
  const std::uint64_t rejected_before = r.stats().rejected_commands;
  CHECK(!r.drawTriangle(pipe, kInvalidTexture, make_vertex(0, 0), make_vertex(1, 0),
                        make_vertex(0, 1), &err));
  CHECK(err.find("outside beginFrame") != std::string::npos);
  CHECK_EQ(r.stats().rejected_commands, rejected_before + 1);

  // Invalid handles / arguments.
  CHECK(!r.drawTriangles(pipe, kInvalidTexture, nullptr, 0, &err));
  CHECK(err.find("outside beginFrame") != std::string::npos);
  CHECK(!r.destroyPipeline(kInvalidPipeline, &err));
  CHECK(!r.destroyTexture(kInvalidTexture, &err));
  CHECK(!r.destroyPipeline(999, &err));
  CHECK(!r.destroyTexture(999, &err));

  std::vector<std::uint8_t> pixels;
  CHECK(!r.captureFrame(pixels, &err));
  CHECK(err.find("null backend") != std::string::npos);
  CHECK(!r.saveScreenshot("should_not_exist.ppm", ImageFormat::Auto, &err));
  CHECK(err.find("null backend") != std::string::npos);

  // Resize updates reported dimensions and counters.
  CHECK(r.resize(640, 480, &err));
  CHECK_EQ(r.width(), 640);
  CHECK_EQ(r.height(), 480);
  CHECK_EQ(r.stats().resizes, 1);

  // Resource destruction.
  CHECK(r.destroyTexture(tex, &err));
  CHECK(r.destroyPipeline(pipe, &err));
  st = r.stats();
  CHECK_EQ(st.live_textures, 0);
  CHECK_EQ(st.live_pipelines, 0);
  CHECK_EQ(st.texture_creates, 1);
  CHECK_EQ(st.texture_destroys, 1);
  CHECK_EQ(st.pipeline_creates, 1);
  CHECK_EQ(st.pipeline_destroys, 1);
  CHECK(!r.updateTexture(tex, texel, sizeof(texel), &err));

  r.shutdown();
  CHECK(!r.isInitialized());
  CHECK_EQ(r.width(), 0);
  CHECK_EQ(r.height(), 0);

  // Re-initialization resets counters.
  CHECK(r.initialize(cfg, &err));
  st = r.stats();
  CHECK_EQ(st.draw_calls, 0);
  CHECK_EQ(st.frame_index, 0);
  CHECK_EQ(st.live_textures, 0);
  r.shutdown();

  // Factory directly.
  std::unique_ptr<RenderBackend> null_backend = createBackend(BackendKind::Null);
  CHECK(null_backend != nullptr);
  CHECK(null_backend->kind() == BackendKind::Null);
  CHECK(null_backend != nullptr && std::string(null_backend->name()) == "null");
}

void test_ps4_hooks_and_factory() {
  std::cout << "[test] PS4 hooks and backend factory errors\n";
  CHECK(createBackend(BackendKind::Ps4Gcm) == nullptr);
  CHECK(createBackend(BackendKind::Ps4Vulkan) == nullptr);
  CHECK(createPs4GcmBackend() == nullptr);
  CHECK(createPs4VulkanBackend() == nullptr);

  std::string err;
  Renderer r;
  RendererConfig cfg;
  cfg.backend = BackendKind::Ps4Gcm;
  cfg.width = 640;
  cfg.height = 480;
  CHECK(!r.initialize(cfg, &err));
  CHECK(err.find("PS4 GCM") != std::string::npos);
  CHECK(err.find("ps4_gcm_hooks.cpp") != std::string::npos);
  CHECK(!r.isInitialized());
  CHECK_EQ(r.width(), 0);

  err.clear();
  cfg.backend = BackendKind::Ps4Vulkan;
  CHECK(!r.initialize(cfg, &err));
  CHECK(err.find("PS4 Vulkan") != std::string::npos);
  CHECK(err.find("ps4_vulkan_hooks.cpp") != std::string::npos);

  // A failed PS4 initialize must not poison the Renderer for a later valid init.
  err.clear();
  cfg.backend = BackendKind::Software;
  cfg.width = 8;
  cfg.height = 8;
  CHECK(r.initialize(cfg, &err));
  CHECK(r.isInitialized());
  CHECK(r.backendKind() == BackendKind::Software);

  CHECK(std::string(to_string(BackendKind::Null)) == "null");
  CHECK(std::string(to_string(BackendKind::Software)) == "software");
  CHECK(std::string(to_string(BackendKind::Ps4Gcm)) == "ps4-gcm");
  CHECK(std::string(to_string(BackendKind::Ps4Vulkan)) == "ps4-vulkan");
  CHECK(std::string(to_string(TextureFormat::RGBA8)) == "RGBA8");
  CHECK(std::string(to_string(TextureFormat::RGB8)) == "RGB8");
  CHECK(std::string(to_string(ImageFormat::Auto)) == "auto");
  CHECK(std::string(to_string(ImageFormat::Ppm)) == "ppm");
  CHECK(std::string(to_string(ImageFormat::Png)) == "png");
}

void test_config_and_validation() {
  std::cout << "[test] configuration and API validation\n";
  std::string err;
  {
    Renderer r;
    RendererConfig cfg;
    cfg.backend = BackendKind::Software;
    cfg.width = 0;
    cfg.height = 16;
    CHECK(!r.initialize(cfg, &err));
    CHECK(err.find("non-zero") != std::string::npos);
    err.clear();
    cfg.width = 16385;
    CHECK(!r.initialize(cfg, &err));
    CHECK(err.find("16384") != std::string::npos);
    err.clear();
    cfg.width = 16;
    cfg.msaa_samples = 0;
    CHECK(!r.initialize(cfg, &err));
    CHECK(err.find("msaa") != std::string::npos);
    err.clear();
    cfg.msaa_samples = 9;
    CHECK(!r.initialize(cfg, &err));
    err.clear();
    cfg.msaa_samples = 4;
    cfg.vsync = true;
    CHECK(r.initialize(cfg, &err));
    CHECK(r.stats().width == 16 && r.stats().height == 16);
    CHECK(r.capabilities().supports_capture);
  }

  Renderer r;
  RendererConfig cfg;
  cfg.backend = BackendKind::Software;
  cfg.width = 16;
  cfg.height = 16;
  CHECK(r.initialize(cfg, &err));

  // Capture before any frame: zero-filled.
  std::vector<std::uint8_t> pixels;
  CHECK(r.captureFrame(pixels, &err));
  CHECK_EQ(pixels.size(), 16u * 16u * 4u);
  CHECK(std::all_of(pixels.begin(), pixels.end(), [](std::uint8_t b) { return b == 0; }));

  // Texture validation.
  CHECK(r.createTexture(TextureDesc{}, &err) == kInvalidTexture);
  CHECK(err.find("texture dimensions") != std::string::npos);
  TextureDesc bad;
  bad.width = 2;
  bad.height = 2;
  bad.format = TextureFormat::RGBA8;
  const std::uint8_t small[4] = {0, 0, 0, 0};
  bad.pixels = small;
  bad.pixels_size = sizeof(small);
  CHECK(r.createTexture(bad, &err) == kInvalidTexture);
  CHECK(err.find("smaller") != std::string::npos);
  TextureDesc huge;
  huge.width = 20000;
  huge.height = 1;
  CHECK(r.createTexture(huge, &err) == kInvalidTexture);

  // Pipeline validation.
  PipelineDesc bad_pipe;
  bad_pipe.topology = static_cast<PrimitiveTopology>(7);
  CHECK(r.createPipeline(bad_pipe, &err) == kInvalidPipeline);
  CHECK(err.find("topology") != std::string::npos);
  bad_pipe = PipelineDesc{};
  bad_pipe.blend = static_cast<BlendMode>(9);
  CHECK(r.createPipeline(bad_pipe, &err) == kInvalidPipeline);
  CHECK(err.find("mode") != std::string::npos);

  const PipelineId pipe = r.createPipeline(PipelineDesc{}, &err);
  CHECK(pipe != kInvalidPipeline);

  // Metadata validation in software backend matches null backend.
  CHECK(r.drawTriangle(pipe, kInvalidTexture, make_vertex(0, 0), make_vertex(1, 0),
                       make_vertex(0, 1), &err) == false);
  CHECK(err.find("outside beginFrame") != std::string::npos);
  CHECK(!r.resize(0, 4, &err));
  CHECK(!r.resize(4, 0, &err));
  CHECK(!r.resize(20000, 4, &err));

  CHECK(r.beginFrame(Color::black(), &err));
  const std::uint64_t rejected0 = r.stats().rejected_commands;
  CHECK(!r.beginFrame(Color::black(), &err));
  CHECK(!r.resize(8, 8, &err));
  CHECK(err.find("frame") != std::string::npos);
  CHECK(!r.drawTriangles(pipe, kInvalidTexture, nullptr, 3, &err));
  CHECK(err.find("non-null") != std::string::npos);
  const Vertex verts4[4] = {make_vertex(0, 0), make_vertex(1, 0), make_vertex(1, 1),
                            make_vertex(0, 1)};
  CHECK(!r.drawTriangles(pipe, kInvalidTexture, verts4, 4, &err));
  CHECK(err.find("multiple of 3") != std::string::npos);
  CHECK(!r.drawTriangles(kInvalidPipeline, kInvalidTexture, verts4, 3, &err));
  CHECK(err.find("pipeline") != std::string::npos);
  const std::uint8_t texel4[4] = {1, 2, 3, 255};
  const TextureId tex = r.createTexture(TextureDesc{1, 1, TextureFormat::RGBA8, texel4, 4}, &err);
  CHECK(tex != kInvalidTexture);
  CHECK(!r.drawTriangles(pipe, kInvalidTexture + 999, verts4, 3, &err));
  CHECK(err.find("texture") != std::string::npos);
  CHECK(!r.drawRect(pipe, tex, Rect{0, 0, 0, 4}, Color::white(), UvRect::full(), &err));
  CHECK(err.find("positive width") != std::string::npos);
  CHECK(!r.drawRect(pipe, tex, Rect{0, 0, 4, -1}, Color::white(), UvRect::full(), &err));
  CHECK(r.stats().rejected_commands > rejected0 + 5);
  CHECK(r.endFrame(&err));
  CHECK(!r.endFrame(&err));
  CHECK(r.resize(8, 8, &err));
  CHECK_EQ(r.width(), 8);
  CHECK_EQ(r.height(), 8);
  CHECK(r.captureFrame(pixels, &err));
  CHECK_EQ(pixels.size(), 8u * 8u * 4u);
  CHECK(std::all_of(pixels.begin(), pixels.end(), [](std::uint8_t b) { return b == 0; }));
  CHECK(r.resize(16, 16, &err));

  // Texture update / RGB8 expansion.
  const std::uint8_t rgb[12] = {10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120};
  TextureDesc rgb_desc;
  rgb_desc.width = 2;
  rgb_desc.height = 2;
  rgb_desc.format = TextureFormat::RGB8;
  rgb_desc.pixels = rgb;
  rgb_desc.pixels_size = sizeof(rgb);
  const TextureId rgb_tex = r.createTexture(rgb_desc, &err);
  CHECK(rgb_tex != kInvalidTexture);
  CHECK(!r.updateTexture(rgb_tex, rgb, sizeof(rgb) - 1, &err));
  CHECK(r.updateTexture(rgb_tex, rgb, sizeof(rgb), &err));
  CHECK(!r.updateTexture(123456, rgb, sizeof(rgb), &err));
  CHECK(r.destroyTexture(rgb_tex, &err));
  CHECK(!r.updateTexture(rgb_tex, rgb, sizeof(rgb), &err));
  CHECK(r.destroyPipeline(pipe, &err));
  CHECK(!r.drawTriangles(pipe, kInvalidTexture, verts4, 3, &err));

  r.shutdown();
  r.shutdown();  // idempotent
  CHECK(!r.isInitialized());
}

void test_frame_and_clear() {
  std::cout << "[test] frame lifecycle and clear\n";
  Renderer r;
  RendererConfig cfg;
  cfg.backend = BackendKind::Software;
  cfg.width = 12;
  cfg.height = 7;
  std::string err;
  CHECK(r.initialize(cfg, &err));
  const Color clear(12, 34, 56, 255);
  CHECK(r.beginFrame(clear, &err));
  CHECK(r.inFrame());
  CHECK(r.endFrame(&err));
  CHECK(!r.inFrame());
  std::vector<std::uint8_t> fb;
  CHECK(r.captureFrame(fb, &err));
  CHECK_EQ(fb.size(), 12u * 7u * 4u);
  for (std::uint32_t y = 0; y < 7; ++y) {
    for (std::uint32_t x = 0; x < 12; ++x) {
      if (pixel_at(fb, 12, x, y) != clear) {
        CHECK_PIXEL(fb, 12, x, y, clear);
        y = 7;
        break;
      }
    }
  }
  RenderStats st = r.stats();
  CHECK_EQ(st.frames_begun, 1);
  CHECK_EQ(st.frame_index, 1);
  CHECK_EQ(st.draw_calls, 0);
  CHECK_EQ(st.triangles, 0);
  CHECK_EQ(st.fragments, 0);
  CHECK(st.last_clear_color == clear);

  // Semi-transparent clear color is stored verbatim.
  const Color clear2(1, 2, 3, 128);
  CHECK(r.beginFrame(clear2, &err));
  CHECK(r.endFrame(&err));
  CHECK(r.captureFrame(fb, &err));
  CHECK_PIXEL(fb, 12, 0, 0, clear2);
  CHECK_PIXEL(fb, 12, 11, 6, clear2);
}

void test_triangle_scene() {
  std::cout << "[test] colored triangle scene\n";
  const Artifacts a = render_triangle_scene();
  CHECK(a.ok);
  if (!a.ok) {
    std::cerr << "  render error: " << a.error << "\n";
    return;
  }
  CHECK_EQ(a.rgba.size(), 32u * 32u * 4u);
  CHECK_EQ(a.stats.draw_calls, 1);
  CHECK_EQ(a.stats.triangles, 1);
  CHECK_EQ(a.stats.vertices, 3);
  CHECK_EQ(a.stats.frame_index, 1);
  CHECK_EQ(a.stats.fragments, 351);
  const Color bg(16, 24, 40, 255);
  CHECK_PIXEL(a.rgba, 32, 0, 0, bg);
  CHECK_PIXEL(a.rgba, 32, 31, 31, bg);
  CHECK_PIXEL(a.rgba, 32, 28, 28, bg);
  CHECK_PIXEL(a.rgba, 32, 2, 2, Color(246, 5, 5, 255));
  CHECK_PIXEL(a.rgba, 32, 15, 14, Color(9, 128, 118, 255));

  // PPM structure.
  const std::string header = "P6\n32 32\n255\n";
  CHECK(a.ppm.size() == header.size() + 32u * 32u * 3u);
  CHECK(std::equal(header.begin(), header.end(), a.ppm.begin()));
  // PNG round-trip through independent stored-block decoder.
  std::uint32_t w = 0;
  std::uint32_t h = 0;
  std::vector<std::uint8_t> decoded;
  std::string derr;
  CHECK(decode_stored_png(a.png, w, h, decoded, derr));
  if (!derr.empty()) {
    std::cerr << "  png decode error: " << derr << "\n";
  }
  CHECK_EQ(w, 32);
  CHECK_EQ(h, 32);
  CHECK(decoded == a.rgba);
}

void test_quad_scene() {
  std::cout << "[test] colored quad scene\n";
  const Artifacts a = render_quad_scene();
  CHECK(a.ok);
  if (!a.ok) {
    std::cerr << "  render error: " << a.error << "\n";
    return;
  }
  CHECK_EQ(a.stats.draw_calls, 1);
  CHECK_EQ(a.stats.triangles, 2);
  CHECK_EQ(a.stats.vertices, 6);
  CHECK_EQ(a.stats.fragments, 32u * 32u);
  const Color bg(10, 10, 20, 255);
  CHECK_PIXEL(a.rgba, 64, 0, 0, bg);
  CHECK_PIXEL(a.rgba, 64, 15, 8, bg);
  CHECK_PIXEL(a.rgba, 64, 48, 8, bg);
  CHECK_PIXEL(a.rgba, 64, 16, 8, Color(251, 0, 4, 255));
  CHECK_PIXEL(a.rgba, 64, 31, 23, Color(131, 0, 124, 255));
  CHECK_PIXEL(a.rgba, 64, 47, 39, Color(4, 0, 251, 255));
  CHECK_PIXEL(a.rgba, 64, 15, 40, bg);
  CHECK_PIXEL(a.rgba, 64, 48, 40, bg);
  std::uint32_t w = 0;
  std::uint32_t h = 0;
  std::vector<std::uint8_t> decoded;
  std::string derr;
  CHECK(decode_stored_png(a.png, w, h, decoded, derr));
  CHECK_EQ(w, 64);
  CHECK_EQ(h, 48);
  CHECK(decoded == a.rgba);
}

void test_textured_scene() {
  std::cout << "[test] textured quad scene\n";
  const Artifacts a = render_textured_scene();
  CHECK(a.ok);
  if (!a.ok) {
    std::cerr << "  render error: " << a.error << "\n";
    return;
  }
  CHECK_EQ(a.stats.fragments, 32u * 32u);
  CHECK_PIXEL(a.rgba, 32, 0, 0, Color(255, 0, 0, 255));
  CHECK_PIXEL(a.rgba, 32, 15, 0, Color(255, 0, 0, 255));
  CHECK_PIXEL(a.rgba, 32, 16, 0, Color(0, 255, 0, 255));
  CHECK_PIXEL(a.rgba, 32, 31, 0, Color(0, 255, 0, 255));
  CHECK_PIXEL(a.rgba, 32, 0, 15, Color(255, 0, 0, 255));
  CHECK_PIXEL(a.rgba, 32, 0, 16, Color(0, 0, 255, 255));
  CHECK_PIXEL(a.rgba, 32, 15, 31, Color(0, 0, 255, 255));
  CHECK_PIXEL(a.rgba, 32, 16, 15, Color(0, 255, 0, 255));
  CHECK_PIXEL(a.rgba, 32, 16, 16, Color(255, 255, 255, 255));
  CHECK_PIXEL(a.rgba, 32, 31, 31, Color(255, 255, 255, 255));
}

void test_alpha_blending() {
  std::cout << "[test] alpha blending and top-left rule\n";
  Renderer r;
  RendererConfig cfg;
  cfg.backend = BackendKind::Software;
  cfg.width = 8;
  cfg.height = 8;
  std::string err;
  CHECK(r.initialize(cfg, &err));
  PipelineDesc alpha_desc;
  alpha_desc.blend = BlendMode::Alpha;
  const PipelineId alpha_pipe = r.createPipeline(alpha_desc, &err);
  PipelineDesc none_desc;
  none_desc.blend = BlendMode::None;
  const PipelineId none_pipe = r.createPipeline(none_desc, &err);

  CHECK(r.beginFrame(Color(100, 150, 200, 255), &err));
  CHECK(r.drawQuad(alpha_pipe, kInvalidTexture, make_vertex(0, 0, Color(255, 0, 0, 128)),
                   make_vertex(8, 0, Color(255, 0, 0, 128)),
                   make_vertex(8, 8, Color(255, 0, 0, 128)),
                   make_vertex(0, 8, Color(255, 0, 0, 128)), &err));
  CHECK(r.endFrame(&err));
  std::vector<std::uint8_t> fb;
  CHECK(r.captureFrame(fb, &err));
  // Straight alpha over opaque background, blended exactly once per pixel
  // (including the shared diagonal thanks to the top-left rule).
  const Color expected(178, 75, 100, 255);
  for (std::uint32_t y = 0; y < 8; ++y) {
    for (std::uint32_t x = 0; x < 8; ++x) {
      if (pixel_at(fb, 8, x, y) != expected) {
        CHECK_PIXEL(fb, 8, x, y, expected);
        y = 8;
        break;
      }
    }
  }
  CHECK_EQ(r.stats().fragments, 64);

  // BlendMode::None stores straight alpha verbatim.
  CHECK(r.beginFrame(Color::black(), &err));
  CHECK(r.drawQuad(none_pipe, kInvalidTexture, make_vertex(0, 0, Color(255, 0, 0, 128)),
                   make_vertex(4, 0, Color(255, 0, 0, 128)),
                   make_vertex(4, 4, Color(255, 0, 0, 128)),
                   make_vertex(0, 4, Color(255, 0, 0, 128)), &err));
  CHECK(r.endFrame(&err));
  CHECK(r.captureFrame(fb, &err));
  CHECK_PIXEL(fb, 8, 0, 0, Color(255, 0, 0, 128));
  CHECK_PIXEL(fb, 8, 3, 3, Color(255, 0, 0, 128));
  CHECK_PIXEL(fb, 8, 4, 4, Color(0, 0, 0, 255));

  // Winding normalization: clockwise and counter-clockwise submissions of the
  // same triangle rasterize to identical pixels.
  CHECK(r.beginFrame(Color::black(), &err));
  CHECK(r.drawTriangle(none_pipe, kInvalidTexture, make_vertex(1, 1, Color::white()),
                       make_vertex(7, 1, Color::white()), make_vertex(1, 7, Color::white()),
                       &err));
  CHECK(r.endFrame(&err));
  std::vector<std::uint8_t> winding_a;
  CHECK(r.captureFrame(winding_a, &err));
  CHECK(r.beginFrame(Color::black(), &err));
  CHECK(r.drawTriangle(none_pipe, kInvalidTexture, make_vertex(1, 1, Color::white()),
                       make_vertex(1, 7, Color::white()), make_vertex(7, 1, Color::white()),
                       &err));
  CHECK(r.endFrame(&err));
  std::vector<std::uint8_t> winding_b;
  CHECK(r.captureFrame(winding_b, &err));
  CHECK(winding_a == winding_b);
  CHECK_PIXEL(winding_a, 8, 2, 2, Color::white());
  CHECK_PIXEL(winding_a, 8, 5, 2, Color(0, 0, 0, 255));

  // Degenerate triangle: counts as submitted geometry but shades 0 fragments.
  CHECK(r.beginFrame(Color::black(), &err));
  const std::uint64_t fragments0 = r.stats().fragments;
  const std::uint64_t tris0 = r.stats().triangles;
  CHECK(r.drawTriangle(none_pipe, kInvalidTexture, make_vertex(2, 2, Color::white()),
                       make_vertex(2, 2, Color::white()), make_vertex(2, 2, Color::white()),
                       &err));
  CHECK(r.endFrame(&err));
  CHECK_EQ(r.stats().fragments, fragments0);
  CHECK_EQ(r.stats().triangles, tris0 + 1);
  CHECK(r.captureFrame(fb, &err));
  CHECK_PIXEL(fb, 8, 2, 2, Color(0, 0, 0, 255));

  // Clipping: oversized quad is clipped to the 8x8 target.
  CHECK(r.beginFrame(Color::black(), &err));
  CHECK(r.drawRect(none_pipe, kInvalidTexture, Rect{-4, -4, 16, 16}, Color(1, 2, 3, 255),
                   UvRect::full(), &err));
  CHECK(r.endFrame(&err));
  CHECK(r.captureFrame(fb, &err));
  CHECK_EQ(r.stats().fragments, fragments0 + 64);
  CHECK_PIXEL(fb, 8, 0, 0, Color(1, 2, 3, 255));
  CHECK_PIXEL(fb, 8, 7, 7, Color(1, 2, 3, 255));

  // Clipping: partially visible rect (-4,-4,8,8) covers only top-left 4x4 = 16 pixels.
  CHECK(r.beginFrame(Color::black(), &err));
  CHECK(r.drawRect(none_pipe, kInvalidTexture, Rect{-4, -4, 8, 8}, Color::white(),
                   UvRect::full(), &err));
  CHECK(r.endFrame(&err));
  CHECK(r.captureFrame(fb, &err));
  CHECK_EQ(r.stats().fragments, fragments0 + 64 + 16);
  CHECK_PIXEL(fb, 8, 3, 3, Color::white());
  CHECK_PIXEL(fb, 8, 4, 0, Color::black());
  CHECK_PIXEL(fb, 8, 0, 4, Color::black());
}

void test_textures_filters_and_wrap() {
  std::cout << "[test] texture upload, filtering, wrapping and tint\n";
  Renderer r;
  RendererConfig cfg;
  cfg.backend = BackendKind::Software;
  cfg.width = 16;
  cfg.height = 16;
  std::string err;
  CHECK(r.initialize(cfg, &err));

  PipelineDesc pd;
  pd.blend = BlendMode::None;
  pd.filter = FilterMode::Nearest;
  pd.wrap = WrapMode::Clamp;
  const PipelineId nearest_clamp = r.createPipeline(pd, &err);
  pd.filter = FilterMode::Linear;
  const PipelineId linear_clamp = r.createPipeline(pd, &err);
  pd.filter = FilterMode::Nearest;
  pd.wrap = WrapMode::Repeat;
  const PipelineId nearest_repeat = r.createPipeline(pd, &err);
  pd.filter = FilterMode::Linear;
  const PipelineId linear_repeat = r.createPipeline(pd, &err);

  // 2x2 checker: black/white diagonal.
  const std::uint8_t checker[16] = {
      0,   0,   0,   255, 255, 255, 255, 255,
      255, 255, 255, 255, 0,   0,   0,   255,
  };
  TextureDesc td;
  td.width = 2;
  td.height = 2;
  td.pixels = checker;
  td.pixels_size = sizeof(checker);
  const TextureId checker_tex = r.createTexture(td, &err);
  CHECK(checker_tex != kInvalidTexture);

  std::vector<std::uint8_t> fb;
  // Bilinear clamp on a 4x4 rect.
  CHECK(r.beginFrame(Color::black(), &err));
  CHECK(r.drawRect(linear_clamp, checker_tex, Rect{0, 0, 4, 4}, Color::white(), UvRect::full(),
                   &err));
  CHECK(r.endFrame(&err));
  CHECK(r.captureFrame(fb, &err));
  CHECK_PIXEL(fb, 16, 0, 0, Color(0, 0, 0, 255));
  CHECK_PIXEL(fb, 16, 1, 2, Color(159, 159, 159, 255));
  CHECK_PIXEL(fb, 16, 2, 1, Color(159, 159, 159, 255));
  CHECK_PIXEL(fb, 16, 3, 3, Color(0, 0, 0, 255));
  CHECK_PIXEL(fb, 16, 4, 0, Color(0, 0, 0, 255));

  // Bilinear repeat wraps the negative tap indices across the texture seam.
  CHECK(r.beginFrame(Color::black(), &err));
  CHECK(r.drawRect(linear_repeat, checker_tex, Rect{0, 0, 4, 4}, Color::white(), UvRect::full(),
                   &err));
  CHECK(r.endFrame(&err));
  CHECK(r.captureFrame(fb, &err));
  CHECK_PIXEL(fb, 16, 0, 0, Color(96, 96, 96, 255));
  CHECK_PIXEL(fb, 16, 1, 2, Color(159, 159, 159, 255));
  CHECK_PIXEL(fb, 16, 3, 3, Color(96, 96, 96, 255));

  // Repeat wrapping: 2x2 colored texture drawn 8x4 with U=0..2 (nearest, row 0)
  // gives a red,red,green,green tiling repeated twice.
  const std::uint8_t quad_texels[16] = {
      255, 0,   0,   255,  // TL red
      0,   255, 0,   255,  // TR green
      0,   0,   255, 255,  // BL blue
      255, 255, 255, 255,  // BR white
  };
  td.pixels = quad_texels;
  td.pixels_size = sizeof(quad_texels);
  const TextureId quad_tex = r.createTexture(td, &err);
  CHECK(quad_tex != kInvalidTexture);

  CHECK(r.beginFrame(Color::black(), &err));
  CHECK(r.drawRect(nearest_repeat, quad_tex, Rect{0, 0, 8, 4}, Color::white(), UvRect{0, 0, 2, 1},
                   &err));
  CHECK(r.endFrame(&err));
  CHECK(r.captureFrame(fb, &err));
  CHECK_PIXEL(fb, 16, 0, 0, Color(255, 0, 0, 255));
  CHECK_PIXEL(fb, 16, 1, 0, Color(255, 0, 0, 255));
  CHECK_PIXEL(fb, 16, 2, 0, Color(0, 255, 0, 255));
  CHECK_PIXEL(fb, 16, 3, 0, Color(0, 255, 0, 255));
  CHECK_PIXEL(fb, 16, 4, 0, Color(255, 0, 0, 255));
  CHECK_PIXEL(fb, 16, 5, 0, Color(255, 0, 0, 255));
  CHECK_PIXEL(fb, 16, 6, 0, Color(0, 255, 0, 255));
  CHECK_PIXEL(fb, 16, 7, 0, Color(0, 255, 0, 255));
  CHECK_PIXEL(fb, 16, 0, 4, Color(0, 0, 0, 255));

  // Repeat with U=0..1 on 8x4: left 4 pixels red, right 4 green.
  CHECK(r.beginFrame(Color::black(), &err));
  CHECK(r.drawRect(nearest_repeat, quad_tex, Rect{0, 0, 8, 4}, Color::white(), UvRect{0, 0, 1, 1},
                   &err));
  CHECK(r.endFrame(&err));
  CHECK(r.captureFrame(fb, &err));
  CHECK_PIXEL(fb, 16, 3, 0, Color(255, 0, 0, 255));
  CHECK_PIXEL(fb, 16, 4, 0, Color(0, 255, 0, 255));

  // Clamp with U=0..2 on 8x4: x=0,1 map to col 0; x=2..7 clamp to col 1.
  CHECK(r.beginFrame(Color::black(), &err));
  CHECK(r.drawRect(nearest_clamp, quad_tex, Rect{0, 0, 8, 4}, Color::white(), UvRect{0, 0, 2, 1},
                   &err));
  CHECK(r.endFrame(&err));
  CHECK(r.captureFrame(fb, &err));
  CHECK_PIXEL(fb, 16, 0, 0, Color(255, 0, 0, 255));
  CHECK_PIXEL(fb, 16, 1, 0, Color(255, 0, 0, 255));
  CHECK_PIXEL(fb, 16, 2, 0, Color(0, 255, 0, 255));
  CHECK_PIXEL(fb, 16, 4, 0, Color(0, 255, 0, 255));
  CHECK_PIXEL(fb, 16, 7, 0, Color(0, 255, 0, 255));

  // Tint multiplies texture color; vertex alpha multiplies texture alpha.
  const std::uint8_t white_texel[4] = {255, 255, 255, 255};
  const std::uint8_t alpha_texel[4] = {255, 255, 255, 128};
  TextureDesc one;
  one.width = 1;
  one.height = 1;
  one.pixels = white_texel;
  one.pixels_size = 4;
  const TextureId white_tex = r.createTexture(one, &err);
  CHECK(r.beginFrame(Color::black(), &err));
  CHECK(r.drawRect(nearest_clamp, white_tex, Rect{0, 0, 4, 4}, Color(128, 64, 255, 255), UvRect::full(),
                   &err));
  CHECK(r.endFrame(&err));
  CHECK(r.captureFrame(fb, &err));
  CHECK_PIXEL(fb, 16, 0, 0, Color(128, 64, 255, 255));
  CHECK_PIXEL(fb, 16, 3, 3, Color(128, 64, 255, 255));

  one.pixels = alpha_texel;
  const TextureId alpha_tex = r.createTexture(one, &err);
  CHECK(alpha_tex != kInvalidTexture);
  CHECK(r.beginFrame(Color::black(), &err));
  CHECK(r.drawRect(nearest_clamp, alpha_tex, Rect{0, 0, 2, 2}, Color(255, 128, 0, 255), UvRect::full(),
                   &err));
  CHECK(r.endFrame(&err));
  CHECK(r.captureFrame(fb, &err));
  CHECK_PIXEL(fb, 16, 0, 0, Color(255, 128, 0, 128));

  // Alpha-blended texture: straight alpha source over opaque black bg.
  pd.blend = BlendMode::Alpha;
  pd.filter = FilterMode::Nearest;
  pd.wrap = WrapMode::Clamp;
  const PipelineId alpha_tex_pipe = r.createPipeline(pd, &err);
  CHECK(r.beginFrame(Color::black(), &err));
  CHECK(r.drawRect(alpha_tex_pipe, alpha_tex, Rect{0, 0, 2, 2}, Color::white(), UvRect::full(),
                   &err));
  CHECK(r.endFrame(&err));
  CHECK(r.captureFrame(fb, &err));
  CHECK_PIXEL(fb, 16, 1, 1, Color(128, 128, 128, 255));

  // RGB8 upload expands to opaque RGBA8.
  const std::uint8_t rgb_texel[3] = {10, 20, 30};
  TextureDesc rgb_desc;
  rgb_desc.width = 1;
  rgb_desc.height = 1;
  rgb_desc.format = TextureFormat::RGB8;
  rgb_desc.pixels = rgb_texel;
  rgb_desc.pixels_size = sizeof(rgb_texel);
  const TextureId rgb_tex = r.createTexture(rgb_desc, &err);
  CHECK(rgb_tex != kInvalidTexture);
  CHECK(r.beginFrame(Color::black(), &err));
  CHECK(r.drawRect(nearest_clamp, rgb_tex, Rect{0, 0, 4, 4}, Color::white(), UvRect::full(), &err));
  CHECK(r.endFrame(&err));
  CHECK(r.captureFrame(fb, &err));
  CHECK_PIXEL(fb, 16, 0, 0, Color(10, 20, 30, 255));
  CHECK_PIXEL(fb, 16, 3, 3, Color(10, 20, 30, 255));

  // updateTexture replaces texels; RGB8 texture update uses 3 bytes/texel.
  const std::uint8_t rgb_white[3] = {255, 255, 255};
  CHECK(r.updateTexture(rgb_tex, rgb_white, 2, &err) == false);
  CHECK(r.updateTexture(rgb_tex, rgb_white, 3, &err));
  CHECK(r.beginFrame(Color::black(), &err));
  CHECK(r.drawRect(nearest_clamp, rgb_tex, Rect{0, 0, 4, 4}, Color::white(), UvRect::full(), &err));
  CHECK(r.endFrame(&err));
  CHECK(r.captureFrame(fb, &err));
  CHECK_PIXEL(fb, 16, 0, 0, Color(255, 255, 255, 255));

  // RGBA texture update.
  const std::uint8_t red4[16] = {255, 0, 0, 255, 255, 0, 0, 255,
                                 255, 0, 0, 255, 255, 0, 0, 255};
  const std::uint8_t green4[16] = {0, 255, 0, 255, 0, 255, 0, 255,
                                   0, 255, 0, 255, 0, 255, 0, 255};
  td.pixels = red4;
  td.pixels_size = sizeof(red4);
  const TextureId upd = r.createTexture(td, &err);
  CHECK(upd != kInvalidTexture);
  CHECK(r.updateTexture(upd, green4, sizeof(green4), &err));
  CHECK(r.beginFrame(Color::black(), &err));
  CHECK(r.drawRect(nearest_clamp, upd, Rect{0, 0, 2, 2}, Color::white(), UvRect::full(), &err));
  CHECK(r.endFrame(&err));
  CHECK(r.captureFrame(fb, &err));
  CHECK_PIXEL(fb, 16, 0, 0, Color(0, 255, 0, 255));

  CHECK(r.destroyTexture(quad_tex, &err));
  CHECK(r.destroyTexture(checker_tex, &err));
  CHECK(r.destroyTexture(white_tex, &err));
  CHECK(r.destroyTexture(alpha_tex, &err));
  CHECK(r.destroyTexture(rgb_tex, &err));
  CHECK(r.destroyTexture(upd, &err));
  CHECK_EQ(r.stats().live_textures, 0);
}

void test_resize() {
  std::cout << "[test] resize behavior\n";
  Renderer r;
  RendererConfig cfg;
  cfg.backend = BackendKind::Software;
  cfg.width = 16;
  cfg.height = 16;
  std::string err;
  CHECK(r.initialize(cfg, &err));
  PipelineDesc pd;
  pd.blend = BlendMode::None;
  const PipelineId pipe = r.createPipeline(pd, &err);

  CHECK(r.beginFrame(Color(200, 10, 10, 255), &err));
  CHECK(r.drawRect(pipe, kInvalidTexture, Rect{0, 0, 16, 16}, Color(200, 10, 10, 255),
                   UvRect::full(), &err));
  CHECK(r.endFrame(&err));
  std::vector<std::uint8_t> fb;
  CHECK(r.captureFrame(fb, &err));
  CHECK_PIXEL(fb, 16, 15, 15, Color(200, 10, 10, 255));

  CHECK(r.resize(24, 10, &err));
  CHECK_EQ(r.width(), 24);
  CHECK_EQ(r.height(), 10);
  CHECK_EQ(r.stats().resizes, 1);
  CHECK(r.captureFrame(fb, &err));
  CHECK_EQ(fb.size(), 24u * 10u * 4u);
  CHECK(std::all_of(fb.begin(), fb.end(), [](std::uint8_t b) { return b == 0; }));

  CHECK(r.beginFrame(Color(0, 0, 255, 255), &err));
  CHECK(r.drawRect(pipe, kInvalidTexture, Rect{20, 6, 4, 4}, Color(1, 255, 2, 255),
                   UvRect::full(), &err));
  CHECK(r.endFrame(&err));
  CHECK(r.captureFrame(fb, &err));
  CHECK_PIXEL(fb, 24, 0, 0, Color(0, 0, 255, 255));
  CHECK_PIXEL(fb, 24, 20, 6, Color(1, 255, 2, 255));
  CHECK_PIXEL(fb, 24, 23, 9, Color(1, 255, 2, 255));
  CHECK_PIXEL(fb, 24, 19, 5, Color(0, 0, 255, 255));
  CHECK_PIXEL(fb, 24, 0, 9, Color(0, 0, 255, 255));
  CHECK_EQ(r.stats().fragments, 16u * 16u + 16u);
}

void test_screenshots_and_golden(const fs::path& output_dir) {
  std::cout << "[test] screenshots, PNG/PPM encoders and golden frames\n";
  std::error_code ec;
  fs::create_directories(output_dir, ec);
  CHECK(!ec);

  const fs::path golden_dir = DG_RENDER_GOLDEN_DIR;

  struct Scene {
    const char* name;
    Artifacts (*fn)();
  };
  const Scene scenes[3] = {
      {"triangle_32x32", &render_triangle_scene},
      {"quad_64x48", &render_quad_scene},
      {"textured_32x32", &render_textured_scene},
  };

  for (const Scene& scene : scenes) {
    const Artifacts a = scene.fn();
    CHECK(a.ok);
    if (!a.ok) {
      std::cerr << "  scene " << scene.name << " failed: " << a.error << "\n";
      continue;
    }
    // Independent decode of every encoded PNG must reproduce the RGBA frame.
    std::uint32_t w = 0;
    std::uint32_t h = 0;
    std::vector<std::uint8_t> decoded;
    std::string derr;
    CHECK(decode_stored_png(a.png, w, h, decoded, derr));
    if (!derr.empty()) {
      std::cerr << "  png decode error (" << scene.name << "): " << derr << "\n";
    }
    CHECK_EQ(w, a.stats.width);
    CHECK_EQ(h, a.stats.height);
    CHECK(decoded == a.rgba);

    // Compare against committed golden PPM fixtures.
    const std::string base = scene.name;
    std::vector<std::uint8_t> golden;
    const fs::path golden_path = golden_dir / (base + ".ppm");
    CHECK(read_file(golden_path, golden));
    CHECK(golden == a.ppm);

    // Emit verifiable artifacts for the report.
    CHECK(write_file(output_dir / (base + ".ppm"), a.ppm));
    CHECK(write_file(output_dir / (base + ".png"), a.png));
  }

  // End-to-end Renderer::saveScreenshot with Auto/extension detection.
  Renderer r;
  RendererConfig cfg;
  cfg.backend = BackendKind::Software;
  cfg.width = 8;
  cfg.height = 8;
  std::string err;
  CHECK(r.initialize(cfg, &err));
  PipelineDesc pd;
  pd.blend = BlendMode::Alpha;
  const PipelineId pipe = r.createPipeline(pd, &err);
  CHECK(r.beginFrame(Color(5, 6, 7, 255), &err));
  CHECK(r.drawRect(pipe, kInvalidTexture, Rect{1, 1, 4, 4}, Color(255, 0, 0, 128), UvRect::full(),
                   &err));
  CHECK(r.endFrame(&err));
  std::vector<std::uint8_t> frame;
  CHECK(r.captureFrame(frame, &err));

  const fs::path ppm_path = output_dir / "screenshot_auto.ppm";
  const fs::path png_path = output_dir / "screenshot_auto.png";
  const fs::path upper_path = output_dir / "screenshot_upper.PNG";
  const fs::path dat_path = output_dir / "screenshot_explicit.dat";
  CHECK(r.saveScreenshot(ppm_path.string(), ImageFormat::Auto, &err));
  CHECK(r.saveScreenshot(png_path.string(), ImageFormat::Auto, &err));
  CHECK(r.saveScreenshot(upper_path.string(), ImageFormat::Auto, &err));
  CHECK(r.saveScreenshot(dat_path.string(), ImageFormat::Ppm, &err));

  std::vector<std::uint8_t> file_bytes;
  CHECK(read_file(ppm_path, file_bytes));
  CHECK(file_bytes == encode_ppm(frame.data(), 8, 8));
  CHECK(read_file(png_path, file_bytes));
  CHECK(file_bytes == encode_png(frame.data(), 8, 8));
  CHECK(read_file(upper_path, file_bytes));
  CHECK(file_bytes == encode_png(frame.data(), 8, 8));
  CHECK(read_file(dat_path, file_bytes));
  CHECK(file_bytes == encode_ppm(frame.data(), 8, 8));

  std::uint32_t w = 0;
  std::uint32_t h = 0;
  std::vector<std::uint8_t> decoded;
  std::string derr;
  CHECK(read_file(png_path, file_bytes));
  CHECK(decode_stored_png(file_bytes, w, h, decoded, derr));
  CHECK_EQ(w, 8);
  CHECK_EQ(h, 8);
  CHECK(decoded == frame);
  CHECK_PIXEL(decoded, 8, 0, 0, Color(5, 6, 7, 255));
  CHECK_PIXEL(decoded, 8, 1, 1, Color(130, 3, 3, 255));
  CHECK_PIXEL(decoded, 8, 4, 4, Color(130, 3, 3, 255));
  CHECK_PIXEL(decoded, 8, 5, 5, Color(5, 6, 7, 255));

  // Auto detection must reject unknown/missing extensions.
  err.clear();
  CHECK(!r.saveScreenshot((output_dir / "bad_ext.bmp").string(), ImageFormat::Auto, &err));
  CHECK(err.find("cannot determine screenshot format") != std::string::npos);
  err.clear();
  CHECK(!r.saveScreenshot((output_dir / "no_extension").string(), ImageFormat::Auto, &err));
  CHECK(err.find("cannot determine screenshot format") != std::string::npos);
  // Unwritable path (missing parent directory).
  err.clear();
  CHECK(!r.saveScreenshot((output_dir / "missing_dir" / "x.ppm").string(), ImageFormat::Auto,
                          &err));
  CHECK(err.find("failed to open screenshot path") != std::string::npos);

  CHECK(detect_image_format("a.ppm") == ImageFormat::Ppm);
  CHECK(detect_image_format("a.PPM") == ImageFormat::Ppm);
  CHECK(detect_image_format("a/b/c.PnG") == ImageFormat::Png);
  CHECK(detect_image_format("a.bmp") == ImageFormat::Auto);
  CHECK(detect_image_format("noext") == ImageFormat::Auto);
  CHECK(detect_image_format("dir.png/file") == ImageFormat::Auto);

  // Direct encoder behavior on invalid inputs.
  CHECK(encode_ppm(nullptr, 4, 4).empty());
  CHECK(encode_png(nullptr, 4, 4).empty());
  CHECK(encode_ppm(frame.data(), 0, 4).empty());
  CHECK(encode_png(frame.data(), 4, 0).empty());
}

}  // namespace

int main(int argc, char** argv) {
  fs::path output_dir = "render_test_output";
  fs::path emit_golden_dir;
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--output-dir" && i + 1 < argc) {
      output_dir = argv[++i];
    } else if (arg == "--emit-golden" && i + 1 < argc) {
      emit_golden_dir = argv[++i];
    } else {
      std::cerr << "usage: dg_render_tests [--output-dir <dir>] | --emit-golden <dir>\n";
      return 2;
    }
  }

  if (!emit_golden_dir.empty()) {
    std::error_code ec;
    fs::create_directories(emit_golden_dir, ec);
    const Artifacts tri = render_triangle_scene();
    const Artifacts quad = render_quad_scene();
    const Artifacts tex = render_textured_scene();
    if (!tri.ok || !quad.ok || !tex.ok) {
      std::cerr << "emit-golden: scene render failed\n";
      return 1;
    }
    bool ok = write_file(emit_golden_dir / "triangle_32x32.ppm", tri.ppm) &&
              write_file(emit_golden_dir / "quad_64x48.ppm", quad.ppm) &&
              write_file(emit_golden_dir / "textured_32x32.ppm", tex.ppm);
    if (!ok) {
      std::cerr << "emit-golden: failed to write files in " << emit_golden_dir << "\n";
      return 1;
    }
    std::cout << "wrote 3 golden PPM files to " << emit_golden_dir.string() << "\n";
    return 0;
  }

  test_null_backend();
  test_ps4_hooks_and_factory();
  test_config_and_validation();
  test_frame_and_clear();
  test_triangle_scene();
  test_quad_scene();
  test_textured_scene();
  test_alpha_blending();
  test_textures_filters_and_wrap();
  test_resize();
  test_screenshots_and_golden(output_dir);

  std::cout << "\nSummary: " << g_checks << " checks, " << g_failures << " failures\n";
  if (g_failures == 0) {
    std::cout << "[PASS] dg_render_tests\n";
  } else {
    std::cout << "[FAIL] dg_render_tests\n";
  }
  return g_failures == 0 ? 0 : 1;
}
