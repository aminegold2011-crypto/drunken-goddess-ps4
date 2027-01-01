// Clean-room renderer public API for the Drunken Goddess Reflux PS4 port.
//
// The API is deliberately small, backend-neutral and 2D-first:
//   * Textures (RGBA8 / RGB8, immutable size, CPU upload)
//   * Pipelines (triangle list topology, blend / filter / wrap state)
//   * Draw calls (triangle list, convenience triangle / quad / rect)
//   * Frame lifecycle (beginFrame / endFrame), resize, screenshots
//
// Coordinate system: pixel coordinates with origin at the top-left, +x right,
// +y down; pixel centers are at (x + 0.5, y + 0.5). Texture coordinates are
// normalized with (0, 0) at the top-left texel of the image.
//
// Backends implement dg::render::RenderBackend (see render/backend.h). Host
// builds ship "null" (headless command tracking) and "software" (deterministic
// rasterizer into an RGBA8 framebuffer) backends. PS4 GCM and PS4 Vulkan
// backends plug in through createPs4GcmBackend() / createPs4VulkanBackend();
// see render/ps4/*_hooks.h and docs/architecture/renderer.md.
#pragma once

#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>
#include <vector>

namespace dg::render {

using TextureId = std::uint32_t;
using PipelineId = std::uint32_t;

inline constexpr TextureId kInvalidTexture = 0;
inline constexpr PipelineId kInvalidPipeline = 0;
inline constexpr std::uint32_t kMaxRenderDimension = 16384;
inline constexpr std::uint32_t kMaxTextureDimension = 16384;

// 8-bit straight-alpha color (non-premultiplied).
struct Color {
  std::uint8_t r = 0;
  std::uint8_t g = 0;
  std::uint8_t b = 0;
  std::uint8_t a = 255;

  constexpr Color() = default;
  constexpr Color(std::uint8_t rr, std::uint8_t gg, std::uint8_t bb, std::uint8_t aa = 255)
      : r(rr), g(gg), b(bb), a(aa) {}

  static constexpr Color black() { return Color(0, 0, 0, 255); }
  static constexpr Color white() { return Color(255, 255, 255, 255); }
  static constexpr Color transparent() { return Color(0, 0, 0, 0); }

  // Converts normalized [0,1] floats to 0..255 with round-to-nearest.
  static constexpr Color from_normalized(float rr, float gg, float bb, float aa = 1.0f) {
    return Color(channel_from_unit(rr), channel_from_unit(gg), channel_from_unit(bb),
                 channel_from_unit(aa));
  }

  friend constexpr bool operator==(const Color& lhs, const Color& rhs) {
    return lhs.r == rhs.r && lhs.g == rhs.g && lhs.b == rhs.b && lhs.a == rhs.a;
  }
  friend constexpr bool operator!=(const Color& lhs, const Color& rhs) { return !(lhs == rhs); }

 private:
  static constexpr std::uint8_t channel_from_unit(float v) {
    return static_cast<std::uint8_t>(v <= 0.0f ? 0
                                    : v >= 1.0f ? 255
                                                : static_cast<int>(v * 255.0f + 0.5f));
  }
};

// Vertex for 2D rendering. x/y are pixel coordinates; u/v are normalized
// texture coordinates; r/g/b/a are normalized vertex color multipliers.
struct Vertex {
  float x = 0.0f;
  float y = 0.0f;
  float u = 0.0f;
  float v = 0.0f;
  float r = 1.0f;
  float g = 1.0f;
  float b = 1.0f;
  float a = 1.0f;
};

inline Vertex make_vertex(float x, float y, Color color = Color::white()) {
  Vertex v;
  v.x = x;
  v.y = y;
  v.r = static_cast<float>(color.r) / 255.0f;
  v.g = static_cast<float>(color.g) / 255.0f;
  v.b = static_cast<float>(color.b) / 255.0f;
  v.a = static_cast<float>(color.a) / 255.0f;
  return v;
}

inline Vertex make_textured_vertex(float x, float y, float u, float v, Color tint = Color::white()) {
  Vertex out = make_vertex(x, y, tint);
  out.u = u;
  out.v = v;
  return out;
}

struct Rect {
  float x = 0.0f;
  float y = 0.0f;
  float width = 0.0f;
  float height = 0.0f;
};

struct UvRect {
  float u0 = 0.0f;
  float v0 = 0.0f;
  float u1 = 1.0f;
  float v1 = 1.0f;

  static constexpr UvRect full() { return UvRect{0.0f, 0.0f, 1.0f, 1.0f}; }
};

enum class TextureFormat : std::uint8_t {
  RGBA8 = 0,  // 4 bytes per texel, straight alpha (sRGB on GNM colour surfaces)
  RGB8 = 1,   // 3 bytes per texel, expanded to opaque RGBA8 on upload
  BGRA8 = 2,  // 4 bytes per texel, B/G/R/A byte order (converted bundle; sRGB on GNM)
  R8 = 3,     // 1 byte per texel, single channel (glyph coverage; linear UNORM)
  BC1 = 4,    // 4x4 blocks, 8 bytes per block (DXT1; sRGB on GNM)
  BC3 = 5,    // 4x4 blocks, 16 bytes per block (DXT5; sRGB on GNM)
  BC7 = 6,    // 4x4 blocks, 16 bytes per block (BC7; sRGB on GNM)
};

// Bytes per texel for the linear (uncompressed) formats. Block-compressed
// formats are not per-texel addressable and return 0; use
// texture_storage_size() (render/texture_decode.h) for packed storage sizes.
inline std::uint32_t texture_bytes_per_pixel(TextureFormat format) {
  switch (format) {
    case TextureFormat::RGB8:
      return 3u;
    case TextureFormat::R8:
      return 1u;
    case TextureFormat::RGBA8:
    case TextureFormat::BGRA8:
      return 4u;
    default:
      return 0u;
  }
}

struct TextureDesc {
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  TextureFormat format = TextureFormat::RGBA8;
  // Optional initial texel data in `format` layout. When null, the texture is
  // zero-filled (transparent black). pixels_size must cover width*height*bytes_per_pixel.
  const void* pixels = nullptr;
  std::size_t pixels_size = 0;
};

enum class PrimitiveTopology : std::uint8_t {
  TriangleList = 0,  // vertex count must be a positive multiple of 3
};

enum class BlendMode : std::uint8_t {
  None = 0,   // replace destination texel with source
  Alpha = 1,  // straight-alpha blending: rgb = src.rgb*src.a + dst.rgb*(1-src.a)
};

enum class FilterMode : std::uint8_t {
  Nearest = 0,
  Linear = 1,  // bilinear
};

enum class WrapMode : std::uint8_t {
  Clamp = 0,
  Repeat = 1,
};

struct PipelineDesc {
  PrimitiveTopology topology = PrimitiveTopology::TriangleList;
  BlendMode blend = BlendMode::Alpha;
  FilterMode filter = FilterMode::Nearest;
  WrapMode wrap = WrapMode::Clamp;
};

enum class BackendKind : std::uint8_t {
  Null = 0,       // headless command/state tracker (no pixels)
  Software = 1,   // deterministic CPU rasterizer into RGBA8 framebuffer
  Ps4Gcm = 2,     // PS4 GNM/GCM hook (not built in host binaries)
  Ps4Vulkan = 3,  // PS4 Vulkan hook (not built in host binaries)
};

enum class ImageFormat : std::uint8_t {
  Auto = 0,  // choose from file extension (.ppm / .png)
  Ppm = 1,   // binary P6
  Png = 2,   // RGBA8 8-bit, filter 0, stored deflate blocks
};

struct RendererConfig {
  BackendKind backend = BackendKind::Software;
  std::uint32_t width = 1280;
  std::uint32_t height = 720;
  std::uint32_t msaa_samples = 1;  // host backends ignore; PS4 hook may map to RT samples
  bool vsync = false;              // host backends ignore; PS4 hook may map to flip mode
  std::string title;               // optional debug/window title for future backends
};

struct BackendCapabilities {
  bool supports_capture = false;
  bool supports_textures = false;
  bool supports_resize = false;
  std::uint32_t max_texture_dimension = 0;
};

// Cumulative counters since backend initialization. Per-frame counters are
// obtained by subtracting snapshots taken at beginFrame/endFrame.
struct RenderStats {
  BackendKind backend = BackendKind::Null;
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  bool in_frame = false;
  std::uint64_t frame_index = 0;       // completed frames (endFrame count)
  std::uint64_t frames_begun = 0;
  std::uint64_t draw_calls = 0;
  std::uint64_t triangles = 0;
  std::uint64_t vertices = 0;
  std::uint64_t fragments = 0;         // software: shaded fragments; other backends: 0
  std::uint64_t texture_creates = 0;
  std::uint64_t texture_destroys = 0;
  std::uint64_t pipeline_creates = 0;
  std::uint64_t pipeline_destroys = 0;
  std::uint64_t resizes = 0;
  std::uint64_t rejected_commands = 0;
  std::uint32_t live_textures = 0;
  std::uint32_t live_pipelines = 0;
  Color last_clear_color = Color::black();
};

class RenderBackend;  // defined in render/backend.h

// Facade owning a RenderBackend. All methods are non-throwing on validation
// failures: they return false / kInvalid* and fill `error` when non-null.
class Renderer {
 public:
  Renderer();
  ~Renderer();

  Renderer(const Renderer&) = delete;
  Renderer& operator=(const Renderer&) = delete;
  Renderer(Renderer&&) noexcept;
  Renderer& operator=(Renderer&&) noexcept;

  bool initialize(const RendererConfig& config, std::string* error = nullptr);
  void shutdown();
  bool isInitialized() const;

  BackendKind backendKind() const;
  const char* backendName() const;
  BackendCapabilities capabilities() const;
  std::uint32_t width() const;
  std::uint32_t height() const;

  // Reallocates the framebuffer to width x height. Only allowed between
  // frames; the new framebuffer starts zero-filled (transparent black).
  bool resize(std::uint32_t width, std::uint32_t height, std::string* error = nullptr);

  // Frame lifecycle. beginFrame clears the framebuffer to clear_color. Draw
  // calls are only valid between beginFrame and endFrame.
  bool beginFrame(Color clear_color = Color::black(), std::string* error = nullptr);
  bool endFrame(std::string* error = nullptr);
  bool inFrame() const;

  TextureId createTexture(const TextureDesc& desc, std::string* error = nullptr);
  bool updateTexture(TextureId texture, const void* pixels, std::size_t bytes,
                     std::string* error = nullptr);
  bool destroyTexture(TextureId texture, std::string* error = nullptr);

  PipelineId createPipeline(const PipelineDesc& desc, std::string* error = nullptr);
  bool destroyPipeline(PipelineId pipeline, std::string* error = nullptr);

  // Generic triangle-list draw. vertex_count must be a positive multiple of 3.
  // `pipeline` must be valid; `texture` may be kInvalidTexture (untextured,
  // vertex color only). One call == one draw call, including drawQuad/drawRect.
  bool drawTriangles(PipelineId pipeline, TextureId texture, const Vertex* vertices,
                     std::size_t vertex_count, std::string* error = nullptr);
  bool drawTriangle(PipelineId pipeline, TextureId texture, const Vertex& a, const Vertex& b,
                    const Vertex& c, std::string* error = nullptr);
  // Vertex order: top-left, top-right, bottom-right, bottom-left (clockwise in
  // y-down screen space); submitted as 2 triangles / 6 vertices in one draw call.
  bool drawQuad(PipelineId pipeline, TextureId texture, const Vertex& top_left,
                const Vertex& top_right, const Vertex& bottom_right,
                const Vertex& bottom_left, std::string* error = nullptr);
  // Convenience axis-aligned textured/colored quad with a single tint color.
  bool drawRect(PipelineId pipeline, TextureId texture, const Rect& dst,
                Color tint = Color::white(), const UvRect& uv = UvRect::full(),
                std::string* error = nullptr);

  // Copies the current RGBA8 framebuffer (top-left origin, width*height*4
  // bytes). Only backends with capabilities().supports_capture return true.
  bool captureFrame(std::vector<std::uint8_t>& rgba_out, std::string* error = nullptr) const;

  // Captures the current frame and writes a PPM (P6) or PNG file. ImageFormat::Auto
  // selects from the path extension (.ppm / .png, case-insensitive).
  bool saveScreenshot(const std::string& path, ImageFormat format = ImageFormat::Auto,
                      std::string* error = nullptr) const;

  RenderStats stats() const;

 private:
  std::unique_ptr<RenderBackend> backend_;
  RendererConfig config_{};
};

const char* to_string(BackendKind kind);
const char* to_string(TextureFormat format);
const char* to_string(ImageFormat format);

}  // namespace dg::render
