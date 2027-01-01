// Deterministic CPU rasterizer backend for headless host tests.
//
// Rasterization contract (documented in docs/architecture/renderer.md):
//   * Pixel coordinates: origin top-left, +y down, pixel centers at (x+0.5, y+0.5).
//   * Triangles are filled with the top-left rule (each pixel center covered once,
//     no double blending along shared edges). Back-face culling is disabled;
//     both windings are accepted and normalized to positive area.
//   * Attributes (RGBA color, UV) are interpolated with double-precision
//     perspective-free barycentric weights.
//   * Untextured draws use vertex color; textured draws multiply interpolated
//     vertex color by the sampled texel (nearest or bilinear, clamp or repeat).
//   * BlendMode::Alpha is straight-alpha SRC_ALPHA / ONE_MINUS_SRC_ALPHA with
//     separate alpha blend ONE / ONE_MINUS_SRC_ALPHA.
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

#if defined(__SSE2__) || defined(_M_X64)
#define DG_SOFTWARE_SSE2 1
#include <emmintrin.h>
#else
#define DG_SOFTWARE_SSE2 0
#endif

#include "render/backend.h"
#include "render/texture_decode.h"

namespace dg::render {
namespace {

bool valid_blend(BlendMode mode) { return mode == BlendMode::None || mode == BlendMode::Alpha; }
bool valid_filter(FilterMode mode) {
  return mode == FilterMode::Nearest || mode == FilterMode::Linear;
}
bool valid_wrap(WrapMode mode) { return mode == WrapMode::Clamp || mode == WrapMode::Repeat; }

struct TextureData {
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  TextureFormat format = TextureFormat::RGBA8;
  std::vector<std::uint8_t> rgba;  // always RGBA8
};

struct ShadedVertex {
  double x = 0.0;
  double y = 0.0;
  double u = 0.0;
  double v = 0.0;
  double r = 1.0;
  double g = 1.0;
  double b = 1.0;
  double a = 1.0;
};

ShadedVertex to_shaded(const Vertex& v) {
  ShadedVertex s;
  s.x = static_cast<double>(v.x);
  s.y = static_cast<double>(v.y);
  s.u = static_cast<double>(v.u);
  s.v = static_cast<double>(v.v);
  s.r = static_cast<double>(v.r);
  s.g = static_cast<double>(v.g);
  s.b = static_cast<double>(v.b);
  s.a = static_cast<double>(v.a);
  return s;
}

inline double edge_function(const ShadedVertex& a, const ShadedVertex& b, double px, double py) {
  return (b.x - a.x) * (py - a.y) - (b.y - a.y) * (px - a.x);
}

// Clockwise winding in y-down screen space has the interior on the right of
// each directed edge; the inclusive "top-left" edges are horizontal edges
// pointing right and edges pointing up.
inline bool is_top_left(const ShadedVertex& a, const ShadedVertex& b) {
  const double dx = b.x - a.x;
  const double dy = b.y - a.y;
  return dy < 0.0 || (dy == 0.0 && dx > 0.0);
}

inline double clamp01(double v) { return v > 0.0 ? (v < 1.0 ? v : 1.0) : 0.0; }

inline std::uint8_t to_byte(double v) {
  if (!(v > 0.0)) {
    return 0u;
  }
  if (v >= 255.0) {
    return 255u;
  }
  // v is strictly in (0, 255), so v + 0.5 is in (0.5, 255.5): truncation to int
  // is exactly floor(v + 0.5) and avoids a libm floor() call in the hot loop.
  return static_cast<std::uint8_t>(static_cast<int>(v + 0.5));
}

// True when v*255 sits safely away from a half-byte rounding boundary, so a
// perturbation much smaller than 0.25 cannot change to_byte(v*255). The
// constant-color fast path only runs for such colors; byte-derived colors
// (k/255) are within ~2e-5 of an integer and always qualify.
inline bool near_byte_boundary_safe(double v) {
  const double q = clamp01(v) * 255.0;
  return std::abs(q - std::floor(q + 0.5)) <= 0.25;
}

// Exact floor() for values in [-0.5, 16384) without a libm call. Bilinear
// sample coordinates are clamped to [0, 1] before scaling, so fx/fy always
// fall in that range.
inline double bounded_floor(double v) {
  if (v >= 0.0) {
    return static_cast<double>(static_cast<int>(v));
  }
  return -1.0;
}

inline int wrap_texel(int index, int size, WrapMode wrap) {
  if (wrap == WrapMode::Repeat) {
    const int m = index % size;
    return m < 0 ? m + size : m;
  }
  return std::clamp(index, 0, size - 1);
}

template <WrapMode Wrap>
inline void fetch_texel_t(const TextureData& tex, int x, int y, double out[4]) {
  int tx;
  int ty;
  if constexpr (Wrap == WrapMode::Repeat) {
    tx = wrap_texel(x, static_cast<int>(tex.width), Wrap);
    ty = wrap_texel(y, static_cast<int>(tex.height), Wrap);
  } else {
    tx = std::clamp(x, 0, static_cast<int>(tex.width) - 1);
    ty = std::clamp(y, 0, static_cast<int>(tex.height) - 1);
  }
  const std::size_t offset =
      (static_cast<std::size_t>(ty) * tex.width + static_cast<std::size_t>(tx)) * 4u;
  out[0] = static_cast<double>(tex.rgba[offset + 0]) / 255.0;
  out[1] = static_cast<double>(tex.rgba[offset + 1]) / 255.0;
  out[2] = static_cast<double>(tex.rgba[offset + 2]) / 255.0;
  out[3] = static_cast<double>(tex.rgba[offset + 3]) / 255.0;
}

template <FilterMode Filter, WrapMode Wrap>
void sample_texture_t(const TextureData& tex, double u, double v, double out[4]) {
  if constexpr (Filter == FilterMode::Nearest) {
    if constexpr (Wrap == WrapMode::Repeat) {
      u -= std::floor(u);
      v -= std::floor(v);
    } else {
      u = std::clamp(u, 0.0, 1.0);
      v = std::clamp(v, 0.0, 1.0);
    }
    int x;
    int y;
    if constexpr (Wrap == WrapMode::Repeat) {
      x = static_cast<int>(u * static_cast<double>(tex.width));
      y = static_cast<int>(v * static_cast<double>(tex.height));
    } else {
      // u/v are clamped to [0, 1]; the product is non-negative, so
      // truncation equals floor() for the texel coordinate.
      x = static_cast<int>(u * static_cast<double>(tex.width));
      y = static_cast<int>(v * static_cast<double>(tex.height));
    }
    if constexpr (Wrap == WrapMode::Repeat) {
      x = wrap_texel(x, static_cast<int>(tex.width), Wrap);
      y = wrap_texel(y, static_cast<int>(tex.height), Wrap);
    } else {
      x = std::clamp(x, 0, static_cast<int>(tex.width) - 1);
      y = std::clamp(y, 0, static_cast<int>(tex.height) - 1);
    }
    fetch_texel_t<Wrap>(tex, x, y, out);
    return;
  }

  // Bilinear filtering with texel centers at (i + 0.5).
  if constexpr (Wrap == WrapMode::Repeat) {
    u -= std::floor(u);
    v -= std::floor(v);
  } else {
    u = std::clamp(u, 0.0, 1.0);
    v = std::clamp(v, 0.0, 1.0);
  }
  const double fx = u * static_cast<double>(tex.width) - 0.5;
  const double fy = v * static_cast<double>(tex.height) - 0.5;
  const double fx0 = bounded_floor(fx);
  const double fy0 = bounded_floor(fy);
  const double tx = fx - fx0;
  const double ty = fy - fy0;
  const int x0 = static_cast<int>(fx0);
  const int y0 = static_cast<int>(fy0);
  double c00[4];
  double c10[4];
  double c01[4];
  double c11[4];
  fetch_texel_t<Wrap>(tex, x0, y0, c00);
  fetch_texel_t<Wrap>(tex, x0 + 1, y0, c10);
  fetch_texel_t<Wrap>(tex, x0, y0 + 1, c01);
  fetch_texel_t<Wrap>(tex, x0 + 1, y0 + 1, c11);
  for (int k = 0; k < 4; ++k) {
    const double top = c00[k] * (1.0 - tx) + c10[k] * tx;
    const double bottom = c01[k] * (1.0 - tx) + c11[k] * tx;
    out[k] = top * (1.0 - ty) + bottom * ty;
  }
}

class SoftwareBackend final : public RenderBackend {
 public:
  BackendKind kind() const override { return BackendKind::Software; }
  const char* name() const override { return "software"; }

  BackendCapabilities capabilities() const override {
    BackendCapabilities caps;
    caps.supports_capture = true;
    caps.supports_textures = true;
    caps.supports_resize = true;
    caps.max_texture_dimension = kMaxTextureDimension;
    return caps;
  }

  bool initialize(const RendererConfig& config, std::string* error) override {
    if (initialized_) {
      set_error(error, "software backend is already initialized");
      return false;
    }
    if (config.width == 0 || config.height == 0 || config.width > kMaxRenderDimension ||
        config.height > kMaxRenderDimension) {
      set_error(error, "invalid renderer dimensions for software backend");
      return false;
    }
    width_ = config.width;
    height_ = config.height;
    framebuffer_.assign(static_cast<std::size_t>(width_) * height_ * 4u, 0u);
    textures_.clear();
    pipelines_.clear();
    next_texture_id_ = 1;
    next_pipeline_id_ = 1;
    in_frame_ = false;
    last_clear_color_ = Color::black();
    stats_ = RenderStats{};
    stats_.backend = BackendKind::Software;
    initialized_ = true;
    return true;
  }

  void shutdown() override {
    initialized_ = false;
    in_frame_ = false;
    framebuffer_.clear();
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
      return reject(error, "invalid resize dimensions for software backend");
    }
    width_ = width;
    height_ = height;
    framebuffer_.assign(static_cast<std::size_t>(width_) * height_ * 4u, 0u);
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
    if (!is_supported_texture_format(desc.format)) {
      reject(error, "unsupported texture format");
      return kInvalidTexture;
    }
    const std::size_t texel_count = static_cast<std::size_t>(desc.width) * desc.height;
    const std::uint64_t required =
        texture_storage_size(desc.width, desc.height, desc.format);
    if (desc.pixels != nullptr && desc.pixels_size < required) {
      reject(error, "texture initial data buffer is smaller than width*height*bpp");
      return kInvalidTexture;
    }
    if (next_texture_id_ == 0) {
      reject(error, "texture handle space exhausted");
      return kInvalidTexture;
    }
    TextureData data;
    data.width = desc.width;
    data.height = desc.height;
    data.format = desc.format;
    data.rgba.assign(texel_count * 4u, 0u);
    if (desc.pixels != nullptr) {
      if (!copy_texels(data, desc.pixels, static_cast<std::size_t>(required))) {
        reject(error, "texture initial data could not be decoded");
        return kInvalidTexture;
      }
    }
    const TextureId id = next_texture_id_++;
    textures_.emplace(id, std::move(data));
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
    const std::uint64_t required =
        texture_storage_size(it->second.width, it->second.height, it->second.format);
    if (pixels == nullptr || bytes < required) {
      return reject(error, "texture update buffer is null or too small");
    }
    if (!copy_texels(it->second, pixels, static_cast<std::size_t>(required))) {
      return reject(error, "texture update buffer could not be decoded");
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
    {
      const std::uint8_t pixel[4] = {clear_color.r, clear_color.g, clear_color.b,
                                     clear_color.a};
      std::uint32_t pattern = 0;
      std::memcpy(&pattern, pixel, sizeof(pattern));
      const std::size_t pixel_count = framebuffer_.size() / 4u;
      std::uint8_t* out = framebuffer_.data();
      for (std::size_t i = 0; i < pixel_count; ++i) {
        std::memcpy(out + i * 4u, &pattern, sizeof(pattern));
      }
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
    const auto pipe_it = pipelines_.find(pipeline);
    if (pipe_it == pipelines_.end()) {
      return reject(error, "invalid pipeline handle");
    }
    const TextureData* texture_data = nullptr;
    if (texture != kInvalidTexture) {
      const auto tex_it = textures_.find(texture);
      if (tex_it == textures_.end()) {
        return reject(error, "invalid texture handle");
      }
      texture_data = &tex_it->second;
    }

    stats_.draw_calls += 1;
    stats_.vertices += vertex_count;
    stats_.triangles += vertex_count / 3u;
    for (std::size_t i = 0; i < vertex_count; i += 3u) {
      rasterize_triangle(vertices[i], vertices[i + 1], vertices[i + 2], pipe_it->second,
                         texture_data);
    }
    return true;
  }

  bool captureFrame(std::vector<std::uint8_t>& rgba_out, std::string* error) const override {
    if (!initialized_) {
      rgba_out.clear();
      set_error(error, "software backend is not initialized");
      return false;
    }
    rgba_out = framebuffer_;
    return true;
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
  // Converts any supported TextureFormat (RGBA8/RGB8/BGRA8/R8/BC1/BC3/BC7)
  // into the backend's internal straight-alpha RGBA8 texels.
  static bool copy_texels(TextureData& dst, const void* pixels, std::size_t source_bytes) {
    const auto* src = static_cast<const std::uint8_t*>(pixels);
    std::vector<std::uint8_t> decoded;
    std::string decode_error;
    if (!decode_texture_rgba8(dst.format, dst.width, dst.height, src, source_bytes,
                              &decoded, &decode_error)) {
      return false;
    }
    dst.rgba = std::move(decoded);
    return true;
  }

  bool check_initialized(std::string* error) {
    if (!initialized_) {
      set_error(error, "software backend is not initialized");
      return false;
    }
    return true;
  }

  bool reject(std::string* error, const char* message) {
    stats_.rejected_commands += 1;
    set_error(error, message);
    return false;
  }

  struct UniformBlendTables {
    std::uint8_t r[256];
    std::uint8_t g[256];
    std::uint8_t b[256];
    std::uint8_t a[256];
  };

  template <bool UseLut>
  static inline void write_uniform_pixel(std::uint8_t* dst, const std::uint8_t src[4],
                                         const UniformBlendTables* tables) {
    if constexpr (UseLut) {
      dst[0] = tables->r[dst[0]];
      dst[1] = tables->g[dst[1]];
      dst[2] = tables->b[dst[2]];
      dst[3] = tables->a[dst[3]];
    } else {
      dst[0] = src[0];
      dst[1] = src[1];
      dst[2] = src[2];
      dst[3] = src[3];
    }
  }

  template <bool UseLut>
  void rasterize_uniform_impl(const ShadedVertex& a, const ShadedVertex& b, const ShadedVertex& c,
                              const std::uint8_t src[4], const UniformBlendTables* tables, int x0,
                              int y0, int x1, int y1, bool tl0, bool tl1, bool tl2) {
    const double e0x = c.x - b.x;
    const double e0y = c.y - b.y;
    const double e1x = a.x - c.x;
    const double e1y = a.y - c.y;
    const double e2x = b.x - a.x;
    const double e2y = b.y - a.y;
    std::uint64_t fragments = 0;

    for (int y = y0; y <= y1; ++y) {
      const double py = static_cast<double>(y) + 0.5;
      const double py0 = py - b.y;
      const double py1 = py - c.y;
      const double py2 = py - a.y;
      // e0x*py0 etc. are row-invariant; hoisting keeps the exact same
      // operations/rounding as evaluating the edge function per pixel.
      const double row_e0 = e0x * py0;
      const double row_e1 = e1x * py1;
      const double row_e2 = e2x * py2;
      std::uint8_t* row =
          &framebuffer_[static_cast<std::size_t>(y) * width_ * 4u];
      int x = x0;
#if DG_SOFTWARE_SSE2
      // Two pixels per iteration using SSE2 double arithmetic. Every lane
      // performs the same IEEE-754 operations in the same order as the scalar
      // path, so covered pixels and written bytes are bit-identical.
      if (x + 1 <= x1) {
        const __m128d zero = _mm_setzero_pd();
        const __m128d all_ones = _mm_castsi128_pd(_mm_set1_epi32(-1));
        const __m128d tl0_mask = tl0 ? all_ones : zero;
        const __m128d tl1_mask = tl1 ? all_ones : zero;
        const __m128d tl2_mask = tl2 ? all_ones : zero;
        const __m128d e0yv = _mm_set1_pd(e0y);
        const __m128d e1yv = _mm_set1_pd(e1y);
        const __m128d e2yv = _mm_set1_pd(e2y);
        const __m128d bxv = _mm_set1_pd(b.x);
        const __m128d cxv = _mm_set1_pd(c.x);
        const __m128d axv = _mm_set1_pd(a.x);
        const __m128d base0 = _mm_set1_pd(row_e0);
        const __m128d base1 = _mm_set1_pd(row_e1);
        const __m128d base2 = _mm_set1_pd(row_e2);
        const __m128d two = _mm_set1_pd(2.0);
        __m128d pxv = _mm_set_pd(static_cast<double>(x0 + 1) + 0.5,
                                 static_cast<double>(x0) + 0.5);
        for (; x + 1 <= x1; x += 2) {
          const __m128d w0 =
              _mm_sub_pd(base0, _mm_mul_pd(e0yv, _mm_sub_pd(pxv, bxv)));
          const __m128d w1 =
              _mm_sub_pd(base1, _mm_mul_pd(e1yv, _mm_sub_pd(pxv, cxv)));
          const __m128d w2 =
              _mm_sub_pd(base2, _mm_mul_pd(e2yv, _mm_sub_pd(pxv, axv)));
          const __m128d c0 = _mm_or_pd(_mm_cmpgt_pd(w0, zero),
                                       _mm_and_pd(_mm_cmpeq_pd(w0, zero), tl0_mask));
          const __m128d c1 = _mm_or_pd(_mm_cmpgt_pd(w1, zero),
                                       _mm_and_pd(_mm_cmpeq_pd(w1, zero), tl1_mask));
          const __m128d c2 = _mm_or_pd(_mm_cmpgt_pd(w2, zero),
                                       _mm_and_pd(_mm_cmpeq_pd(w2, zero), tl2_mask));
          const int mask =
              _mm_movemask_pd(_mm_and_pd(_mm_and_pd(c0, c1), c2));
          if (mask != 0) {
            std::uint8_t* dst = &row[static_cast<std::size_t>(x) * 4u];
            if ((mask & 1) != 0) {
              write_uniform_pixel<UseLut>(dst, src, tables);
              ++fragments;
            }
            if ((mask & 2) != 0) {
              write_uniform_pixel<UseLut>(dst + 4u, src, tables);
              ++fragments;
            }
          }
          pxv = _mm_add_pd(pxv, two);
        }
      }
#endif
      double px = static_cast<double>(x) + 0.5;
      for (; x <= x1; ++x, px += 1.0) {
        const double w0 = row_e0 - e0y * (px - b.x);
        if (!(w0 > 0.0 || (w0 == 0.0 && tl0))) {
          continue;
        }
        const double w1 = row_e1 - e1y * (px - c.x);
        if (!(w1 > 0.0 || (w1 == 0.0 && tl1))) {
          continue;
        }
        const double w2 = row_e2 - e2y * (px - a.x);
        if (!(w2 > 0.0 || (w2 == 0.0 && tl2))) {
          continue;
        }
        write_uniform_pixel<UseLut>(&row[static_cast<std::size_t>(x) * 4u], src, tables);
        ++fragments;
      }
    }
    stats_.fragments += fragments;
  }

  // Fast path for untextured triangles whose three vertices share one color:
  // the interpolated color is constant across the triangle, so barycentric
  // color interpolation and per-pixel color quantization are hoisted to one
  // source texel computed before the coverage loop. Restricted to well-
  // conditioned geometry (screen-scale coordinates, area >= 1) where the
  // barycentric rounding error cannot change the quantized 8-bit color.
  template <BlendMode Blend>
  void rasterize_uniform(const ShadedVertex& a, const ShadedVertex& b, const ShadedVertex& c,
                         const std::uint8_t src[4], double /*area*/, int x0, int y0, int x1,
                         int y1, bool tl0, bool tl1, bool tl2) {
    if constexpr (Blend == BlendMode::None) {
      rasterize_uniform_impl<false>(a, b, c, src, nullptr, x0, y0, x1, y1, tl0, tl1, tl2);
    } else if (src[3] == 255u) {
      rasterize_uniform_impl<false>(a, b, c, src, nullptr, x0, y0, x1, y1, tl0, tl1, tl2);
    } else {
      // Straight-alpha blend for a constant source texel is a per-channel
      // function of the destination byte alone (256 possible values). Build
      // 4 x 256-entry lookup tables with the exact same double arithmetic as
      // the general per-pixel blend, then blend with byte lookups.
      UniformBlendTables tables;
      const double sa = static_cast<double>(src[3]) / 255.0;
      const double inv = 1.0 - sa;
      const double src_sa0 = static_cast<double>(src[0]) * sa;
      const double src_sa1 = static_cast<double>(src[1]) * sa;
      const double src_sa2 = static_cast<double>(src[2]) * sa;
      for (int v = 0; v < 256; ++v) {
        const double d = static_cast<double>(v);
        const double da = static_cast<double>(v) / 255.0;
        tables.r[v] = to_byte(src_sa0 + d * inv);
        tables.g[v] = to_byte(src_sa1 + d * inv);
        tables.b[v] = to_byte(src_sa2 + d * inv);
        tables.a[v] = to_byte((sa + da * inv) * 255.0);
      }
      rasterize_uniform_impl<true>(a, b, c, src, &tables, x0, y0, x1, y1, tl0, tl1, tl2);
    }
  }

  template <bool HasTexture, FilterMode Filter, WrapMode Wrap, BlendMode Blend>
  void rasterize_pixels(const ShadedVertex& a, const ShadedVertex& b, const ShadedVertex& c,
                        const TextureData* texture, double area, int x0, int y0, int x1, int y1,
                        bool tl0, bool tl1, bool tl2) {
    // Edge coefficients: identical subtractions to edge_function(), hoisted
    // out of the per-pixel loop. The per-pixel expressions keep the exact
    // original operation order so rasterized output stays bit-identical.
    const double e0x = c.x - b.x;
    const double e0y = c.y - b.y;
    const double e1x = a.x - c.x;
    const double e1y = a.y - c.y;
    const double e2x = b.x - a.x;
    const double e2y = b.y - a.y;
    std::uint64_t fragments = 0;

    for (int y = y0; y <= y1; ++y) {
      const double py = static_cast<double>(y) + 0.5;
      const double py0 = py - b.y;
      const double py1 = py - c.y;
      const double py2 = py - a.y;
      const double row_e0 = e0x * py0;
      const double row_e1 = e1x * py1;
      const double row_e2 = e2x * py2;
      std::uint8_t* row =
          &framebuffer_[static_cast<std::size_t>(y) * width_ * 4u];
      double px = static_cast<double>(x0) + 0.5;
      for (int x = x0; x <= x1; ++x, px += 1.0) {
        const double w0 = row_e0 - e0y * (px - b.x);
        if (!(w0 > 0.0 || (w0 == 0.0 && tl0))) {
          continue;
        }
        const double w1 = row_e1 - e1y * (px - c.x);
        if (!(w1 > 0.0 || (w1 == 0.0 && tl1))) {
          continue;
        }
        const double w2 = row_e2 - e2y * (px - a.x);
        if (!(w2 > 0.0 || (w2 == 0.0 && tl2))) {
          continue;
        }
        const double l0 = w0 / area;
        const double l1 = w1 / area;
        const double l2 = w2 / area;

        double r = clamp01(a.r * l0 + b.r * l1 + c.r * l2);
        double g = clamp01(a.g * l0 + b.g * l1 + c.g * l2);
        double bl = clamp01(a.b * l0 + b.b * l1 + c.b * l2);
        double al = clamp01(a.a * l0 + b.a * l1 + c.a * l2);

        if constexpr (HasTexture) {
          const double u = a.u * l0 + b.u * l1 + c.u * l2;
          const double v = a.v * l0 + b.v * l1 + c.v * l2;
          double texel[4];
          sample_texture_t<Filter, Wrap>(*texture, u, v, texel);
          r *= texel[0];
          g *= texel[1];
          bl *= texel[2];
          al *= texel[3];
        }

        const std::uint8_t src[4] = {to_byte(r * 255.0), to_byte(g * 255.0),
                                     to_byte(bl * 255.0), to_byte(al * 255.0)};
        std::uint8_t* dst = &row[static_cast<std::size_t>(x) * 4u];

        if constexpr (Blend == BlendMode::None) {
          dst[0] = src[0];
          dst[1] = src[1];
          dst[2] = src[2];
          dst[3] = src[3];
        } else {
          const std::uint8_t src_alpha = src[3];
          if (src_alpha == 255u) {
            // sa == 1.0, inv == 0.0: the blend result is exactly the source
            // texel (all channels round-trip through to_byte unchanged).
            dst[0] = src[0];
            dst[1] = src[1];
            dst[2] = src[2];
            dst[3] = 255u;
          } else {
            const double sa = static_cast<double>(src_alpha) / 255.0;
            const double da = static_cast<double>(dst[3]) / 255.0;
            const double inv = 1.0 - sa;
            dst[0] =
                to_byte(static_cast<double>(src[0]) * sa + static_cast<double>(dst[0]) * inv);
            dst[1] =
                to_byte(static_cast<double>(src[1]) * sa + static_cast<double>(dst[1]) * inv);
            dst[2] =
                to_byte(static_cast<double>(src[2]) * sa + static_cast<double>(dst[2]) * inv);
            dst[3] = to_byte((sa + da * inv) * 255.0);
          }
        }
        ++fragments;
      }
    }
    stats_.fragments += fragments;
  }

  template <bool HasTexture, FilterMode Filter, WrapMode Wrap>
  void dispatch_blend(const ShadedVertex& a, const ShadedVertex& b, const ShadedVertex& c,
                      const PipelineDesc& pipe, const TextureData* texture, double area, int x0,
                      int y0, int x1, int y1, bool tl0, bool tl1, bool tl2) {
    if (pipe.blend == BlendMode::None) {
      rasterize_pixels<HasTexture, Filter, Wrap, BlendMode::None>(
          a, b, c, texture, area, x0, y0, x1, y1, tl0, tl1, tl2);
    } else {
      rasterize_pixels<HasTexture, Filter, Wrap, BlendMode::Alpha>(
          a, b, c, texture, area, x0, y0, x1, y1, tl0, tl1, tl2);
    }
  }

  template <bool HasTexture>
  void dispatch_sampling(const ShadedVertex& a, const ShadedVertex& b, const ShadedVertex& c,
                         const PipelineDesc& pipe, const TextureData* texture, double area,
                         int x0, int y0, int x1, int y1, bool tl0, bool tl1, bool tl2) {
    if constexpr (!HasTexture) {
      dispatch_blend<false, FilterMode::Nearest, WrapMode::Clamp>(
          a, b, c, pipe, texture, area, x0, y0, x1, y1, tl0, tl1, tl2);
    } else if (pipe.filter == FilterMode::Nearest) {
      if (pipe.wrap == WrapMode::Repeat) {
        dispatch_blend<true, FilterMode::Nearest, WrapMode::Repeat>(
            a, b, c, pipe, texture, area, x0, y0, x1, y1, tl0, tl1, tl2);
      } else {
        dispatch_blend<true, FilterMode::Nearest, WrapMode::Clamp>(
            a, b, c, pipe, texture, area, x0, y0, x1, y1, tl0, tl1, tl2);
      }
    } else {
      if (pipe.wrap == WrapMode::Repeat) {
        dispatch_blend<true, FilterMode::Linear, WrapMode::Repeat>(
            a, b, c, pipe, texture, area, x0, y0, x1, y1, tl0, tl1, tl2);
      } else {
        dispatch_blend<true, FilterMode::Linear, WrapMode::Clamp>(
            a, b, c, pipe, texture, area, x0, y0, x1, y1, tl0, tl1, tl2);
      }
    }
  }

  void rasterize_triangle(const Vertex& v0, const Vertex& v1, const Vertex& v2,
                          const PipelineDesc& pipe, const TextureData* texture) {
    ShadedVertex a = to_shaded(v0);
    ShadedVertex b = to_shaded(v1);
    ShadedVertex c = to_shaded(v2);
    double area = edge_function(a, b, c.x, c.y);
    if (!(area != 0.0) || !std::isfinite(area)) {
      return;
    }
    if (area < 0.0) {
      std::swap(b, c);
      area = -area;
    }
    // Recompute the normalized area from the (possibly swapped) vertices so
    // edge-function edge cases stay consistent.
    area = edge_function(a, b, c.x, c.y);

    const double minx = std::min({a.x, b.x, c.x});
    const double maxx = std::max({a.x, b.x, c.x});
    const double miny = std::min({a.y, b.y, c.y});
    const double maxy = std::max({a.y, b.y, c.y});
    if (!(maxx > 0.0) || !(maxy > 0.0) || !(minx < static_cast<double>(width_)) ||
        !(miny < static_cast<double>(height_))) {
      return;
    }
    const int x0 = std::max(0, static_cast<int>(std::floor(std::max(minx, 0.0))));
    const int y0 = std::max(0, static_cast<int>(std::floor(std::max(miny, 0.0))));
    const int x1 = std::min(static_cast<int>(width_) - 1,
                            static_cast<int>(std::ceil(std::min(maxx, static_cast<double>(width_)))));
    const int y1 =
        std::min(static_cast<int>(height_) - 1,
                 static_cast<int>(std::ceil(std::min(maxy, static_cast<double>(height_)))));
    if (x0 > x1 || y0 > y1) {
      return;
    }

    const bool tl0 = is_top_left(b, c);  // edge opposite a
    const bool tl1 = is_top_left(c, a);  // edge opposite b
    const bool tl2 = is_top_left(a, b);  // edge opposite c

    if (texture == nullptr) {
      const bool uniform =
          a.r == b.r && b.r == c.r && a.g == b.g && b.g == c.g && a.b == b.b &&
          b.b == c.b && a.a == b.a && b.a == c.a && near_byte_boundary_safe(a.r) &&
          near_byte_boundary_safe(a.g) && near_byte_boundary_safe(a.b) &&
          near_byte_boundary_safe(a.a);
      const bool bounded =
          a.x >= -32768.0 && a.x <= 32768.0 && a.y >= -32768.0 && a.y <= 32768.0 &&
          b.x >= -32768.0 && b.x <= 32768.0 && b.y >= -32768.0 && b.y <= 32768.0 &&
          c.x >= -32768.0 && c.x <= 32768.0 && c.y >= -32768.0 && c.y <= 32768.0;
      if (uniform && bounded && area >= 1.0) {
        const std::uint8_t src[4] = {to_byte(clamp01(a.r) * 255.0),
                                     to_byte(clamp01(a.g) * 255.0),
                                     to_byte(clamp01(a.b) * 255.0),
                                     to_byte(clamp01(a.a) * 255.0)};
        if (pipe.blend == BlendMode::None) {
          rasterize_uniform<BlendMode::None>(a, b, c, src, area, x0, y0, x1, y1, tl0, tl1, tl2);
        } else {
          rasterize_uniform<BlendMode::Alpha>(a, b, c, src, area, x0, y0, x1, y1, tl0, tl1, tl2);
        }
      } else {
        dispatch_sampling<false>(a, b, c, pipe, nullptr, area, x0, y0, x1, y1, tl0, tl1, tl2);
      }
    } else {
      dispatch_sampling<true>(a, b, c, pipe, texture, area, x0, y0, x1, y1, tl0, tl1, tl2);
    }
  }

  bool initialized_ = false;
  bool in_frame_ = false;
  std::uint32_t width_ = 0;
  std::uint32_t height_ = 0;
  std::uint32_t next_texture_id_ = 1;
  std::uint32_t next_pipeline_id_ = 1;
  Color last_clear_color_ = Color::black();
  std::vector<std::uint8_t> framebuffer_;
  std::unordered_map<TextureId, TextureData> textures_;
  std::unordered_map<PipelineId, PipelineDesc> pipelines_;
  RenderStats stats_{};
};

}  // namespace

std::unique_ptr<RenderBackend> createSoftwareBackend() {
  return std::make_unique<SoftwareBackend>();
}

}  // namespace dg::render
