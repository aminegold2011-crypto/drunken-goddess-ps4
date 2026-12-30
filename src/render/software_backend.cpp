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
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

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
  return static_cast<std::uint8_t>(std::floor(v + 0.5));
}

inline int wrap_texel(int index, int size, WrapMode wrap) {
  if (wrap == WrapMode::Repeat) {
    const int m = index % size;
    return m < 0 ? m + size : m;
  }
  return std::clamp(index, 0, size - 1);
}

void fetch_texel(const TextureData& tex, int x, int y, WrapMode wrap, double out[4]) {
  const int tx = wrap_texel(x, static_cast<int>(tex.width), wrap);
  const int ty = wrap_texel(y, static_cast<int>(tex.height), wrap);
  const std::size_t offset =
      (static_cast<std::size_t>(ty) * tex.width + static_cast<std::size_t>(tx)) * 4u;
  out[0] = static_cast<double>(tex.rgba[offset + 0]) / 255.0;
  out[1] = static_cast<double>(tex.rgba[offset + 1]) / 255.0;
  out[2] = static_cast<double>(tex.rgba[offset + 2]) / 255.0;
  out[3] = static_cast<double>(tex.rgba[offset + 3]) / 255.0;
}

void sample_texture(const TextureData& tex, double u, double v, FilterMode filter, WrapMode wrap,
                    double out[4]) {
  if (filter == FilterMode::Nearest) {
    if (wrap == WrapMode::Repeat) {
      u -= std::floor(u);
      v -= std::floor(v);
    } else {
      u = std::clamp(u, 0.0, 1.0);
      v = std::clamp(v, 0.0, 1.0);
    }
    int x = static_cast<int>(std::floor(u * static_cast<double>(tex.width)));
    int y = static_cast<int>(std::floor(v * static_cast<double>(tex.height)));
    if (wrap == WrapMode::Repeat) {
      x = wrap_texel(x, static_cast<int>(tex.width), wrap);
      y = wrap_texel(y, static_cast<int>(tex.height), wrap);
    } else {
      x = std::clamp(x, 0, static_cast<int>(tex.width) - 1);
      y = std::clamp(y, 0, static_cast<int>(tex.height) - 1);
    }
    fetch_texel(tex, x, y, wrap, out);
    return;
  }

  // Bilinear filtering with texel centers at (i + 0.5).
  if (wrap == WrapMode::Repeat) {
    u -= std::floor(u);
    v -= std::floor(v);
  } else {
    u = std::clamp(u, 0.0, 1.0);
    v = std::clamp(v, 0.0, 1.0);
  }
  const double fx = u * static_cast<double>(tex.width) - 0.5;
  const double fy = v * static_cast<double>(tex.height) - 0.5;
  const double fx0 = std::floor(fx);
  const double fy0 = std::floor(fy);
  const double tx = fx - fx0;
  const double ty = fy - fy0;
  const int x0 = static_cast<int>(fx0);
  const int y0 = static_cast<int>(fy0);
  double c00[4];
  double c10[4];
  double c01[4];
  double c11[4];
  fetch_texel(tex, x0, y0, wrap, c00);
  fetch_texel(tex, x0 + 1, y0, wrap, c10);
  fetch_texel(tex, x0, y0 + 1, wrap, c01);
  fetch_texel(tex, x0 + 1, y0 + 1, wrap, c11);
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
    for (std::size_t i = 0; i + 3 < framebuffer_.size(); i += 4) {
      framebuffer_[i + 0] = clear_color.r;
      framebuffer_[i + 1] = clear_color.g;
      framebuffer_[i + 2] = clear_color.b;
      framebuffer_[i + 3] = clear_color.a;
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

    for (int y = y0; y <= y1; ++y) {
      const double py = static_cast<double>(y) + 0.5;
      for (int x = x0; x <= x1; ++x) {
        const double px = static_cast<double>(x) + 0.5;
        const double w0 = edge_function(b, c, px, py);
        if (!(w0 > 0.0 || (w0 == 0.0 && tl0))) {
          continue;
        }
        const double w1 = edge_function(c, a, px, py);
        if (!(w1 > 0.0 || (w1 == 0.0 && tl1))) {
          continue;
        }
        const double w2 = edge_function(a, b, px, py);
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

        if (texture != nullptr) {
          const double u = a.u * l0 + b.u * l1 + c.u * l2;
          const double v = a.v * l0 + b.v * l1 + c.v * l2;
          double texel[4];
          sample_texture(*texture, u, v, pipe.filter, pipe.wrap, texel);
          r *= texel[0];
          g *= texel[1];
          bl *= texel[2];
          al *= texel[3];
        }

        const std::uint8_t src[4] = {to_byte(r * 255.0), to_byte(g * 255.0), to_byte(bl * 255.0),
                                     to_byte(al * 255.0)};
        std::uint8_t* dst =
            &framebuffer_[(static_cast<std::size_t>(y) * width_ + static_cast<std::size_t>(x)) * 4u];

        if (pipe.blend == BlendMode::None) {
          dst[0] = src[0];
          dst[1] = src[1];
          dst[2] = src[2];
          dst[3] = src[3];
        } else {
          const double sa = static_cast<double>(src[3]) / 255.0;
          const double da = static_cast<double>(dst[3]) / 255.0;
          const double inv = 1.0 - sa;
          dst[0] = to_byte(static_cast<double>(src[0]) * sa + static_cast<double>(dst[0]) * inv);
          dst[1] = to_byte(static_cast<double>(src[1]) * sa + static_cast<double>(dst[1]) * inv);
          dst[2] = to_byte(static_cast<double>(src[2]) * sa + static_cast<double>(dst[2]) * inv);
          dst[3] = to_byte((sa + da * inv) * 255.0);
        }
        stats_.fragments += 1;
      }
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
