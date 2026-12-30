// Parity regression test for the p34 software-rasterizer optimizations.
//
// Compares the shipping software backend (optimized in p34: floor-free
// quantization, template-specialized sampling, constant-color fast path with
// blend LUT and SSE2 coverage) against a straightforward scalar reference
// implementation of the original documented rasterization contract. Every
// framebuffer byte and stats.fragments count must match bit-for-bit across
// randomized geometry, colors, textures, filter/wrap/blend modes.
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>

#include "render/renderer.h"

namespace {

int g_checks = 0;
int g_failures = 0;

#define CHECK(cond)                                                           \
  do {                                                                        \
    ++g_checks;                                                               \
    if (!(cond)) {                                                            \
      ++g_failures;                                                           \
      std::cerr << "FAIL " << __FILE__ << ":" << __LINE__ << ": " #cond "\n"; \
    }                                                                         \
  } while (0)

// ---- Scalar reference implementation (original p81 semantics) ------------

struct RefTexture {
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  std::vector<std::uint8_t> rgba;
};

struct RefPipeline {
  dg::render::BlendMode blend = dg::render::BlendMode::Alpha;
  dg::render::FilterMode filter = dg::render::FilterMode::Nearest;
  dg::render::WrapMode wrap = dg::render::WrapMode::Clamp;
};

struct RefVertex {
  double x = 0, y = 0, u = 0, v = 0, r = 1, g = 1, b = 1, a = 1;
};

RefVertex to_ref(const dg::render::Vertex& v) {
  RefVertex o;
  o.x = static_cast<double>(v.x);
  o.y = static_cast<double>(v.y);
  o.u = static_cast<double>(v.u);
  o.v = static_cast<double>(v.v);
  o.r = static_cast<double>(v.r);
  o.g = static_cast<double>(v.g);
  o.b = static_cast<double>(v.b);
  o.a = static_cast<double>(v.a);
  return o;
}

double ref_edge(const RefVertex& a, const RefVertex& b, double px, double py) {
  return (b.x - a.x) * (py - a.y) - (b.y - a.y) * (px - a.x);
}

bool ref_top_left(const RefVertex& a, const RefVertex& b) {
  const double dx = b.x - a.x;
  const double dy = b.y - a.y;
  return dy < 0.0 || (dy == 0.0 && dx > 0.0);
}

double ref_clamp01(double v) { return v > 0.0 ? (v < 1.0 ? v : 1.0) : 0.0; }

std::uint8_t ref_to_byte(double v) {
  if (!(v > 0.0)) {
    return 0u;
  }
  if (v >= 255.0) {
    return 255u;
  }
  return static_cast<std::uint8_t>(std::floor(v + 0.5));
}

int ref_wrap(int index, int size, dg::render::WrapMode wrap) {
  if (wrap == dg::render::WrapMode::Repeat) {
    const int m = index % size;
    return m < 0 ? m + size : m;
  }
  return std::clamp(index, 0, size - 1);
}

void ref_fetch(const RefTexture& tex, int x, int y, dg::render::WrapMode wrap, double out[4]) {
  const int tx = ref_wrap(x, static_cast<int>(tex.width), wrap);
  const int ty = ref_wrap(y, static_cast<int>(tex.height), wrap);
  const std::size_t off =
      (static_cast<std::size_t>(ty) * tex.width + static_cast<std::size_t>(tx)) * 4u;
  for (int k = 0; k < 4; ++k) {
    out[k] = static_cast<double>(tex.rgba[off + static_cast<std::size_t>(k)]) / 255.0;
  }
}

void ref_sample(const RefTexture& tex, double u, double v, dg::render::FilterMode filter,
                dg::render::WrapMode wrap, double out[4]) {
  if (filter == dg::render::FilterMode::Nearest) {
    if (wrap == dg::render::WrapMode::Repeat) {
      u -= std::floor(u);
      v -= std::floor(v);
    } else {
      u = std::clamp(u, 0.0, 1.0);
      v = std::clamp(v, 0.0, 1.0);
    }
    int x = static_cast<int>(std::floor(u * static_cast<double>(tex.width)));
    int y = static_cast<int>(std::floor(v * static_cast<double>(tex.height)));
    if (wrap == dg::render::WrapMode::Repeat) {
      x = ref_wrap(x, static_cast<int>(tex.width), wrap);
      y = ref_wrap(y, static_cast<int>(tex.height), wrap);
    } else {
      x = std::clamp(x, 0, static_cast<int>(tex.width) - 1);
      y = std::clamp(y, 0, static_cast<int>(tex.height) - 1);
    }
    ref_fetch(tex, x, y, wrap, out);
    return;
  }
  if (wrap == dg::render::WrapMode::Repeat) {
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
  double c00[4], c10[4], c01[4], c11[4];
  ref_fetch(tex, x0, y0, wrap, c00);
  ref_fetch(tex, x0 + 1, y0, wrap, c10);
  ref_fetch(tex, x0, y0 + 1, wrap, c01);
  ref_fetch(tex, x0 + 1, y0 + 1, wrap, c11);
  for (int k = 0; k < 4; ++k) {
    const double top = c00[k] * (1.0 - tx) + c10[k] * tx;
    const double bottom = c01[k] * (1.0 - tx) + c11[k] * tx;
    out[k] = top * (1.0 - ty) + bottom * ty;
  }
}

struct RefBackend {
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  std::vector<std::uint8_t> fb;
  std::uint64_t fragments = 0;

  void clear(dg::render::Color c) {
    for (std::size_t i = 0; i < fb.size(); i += 4) {
      fb[i + 0] = c.r;
      fb[i + 1] = c.g;
      fb[i + 2] = c.b;
      fb[i + 3] = c.a;
    }
  }

  void triangle(const dg::render::Vertex& v0, const dg::render::Vertex& v1,
                const dg::render::Vertex& v2, const RefPipeline& pipe,
                const RefTexture* texture) {
    RefVertex a = to_ref(v0), b = to_ref(v1), c = to_ref(v2);
    double area = ref_edge(a, b, c.x, c.y);
    if (!(area != 0.0) || !std::isfinite(area)) {
      return;
    }
    if (area < 0.0) {
      std::swap(b, c);
      area = -area;
    }
    area = ref_edge(a, b, c.x, c.y);
    const double minx = std::min({a.x, b.x, c.x});
    const double maxx = std::max({a.x, b.x, c.x});
    const double miny = std::min({a.y, b.y, c.y});
    const double maxy = std::max({a.y, b.y, c.y});
    if (!(maxx > 0.0) || !(maxy > 0.0) || !(minx < static_cast<double>(width)) ||
        !(miny < static_cast<double>(height))) {
      return;
    }
    const int x0 = std::max(0, static_cast<int>(std::floor(std::max(minx, 0.0))));
    const int y0 = std::max(0, static_cast<int>(std::floor(std::max(miny, 0.0))));
    const int x1 = std::min(static_cast<int>(width) - 1,
                            static_cast<int>(std::ceil(std::min(maxx, static_cast<double>(width)))));
    const int y1 = std::min(
        static_cast<int>(height) - 1,
        static_cast<int>(std::ceil(std::min(maxy, static_cast<double>(height)))));
    if (x0 > x1 || y0 > y1) {
      return;
    }
    const bool tl0 = ref_top_left(b, c);
    const bool tl1 = ref_top_left(c, a);
    const bool tl2 = ref_top_left(a, b);
    for (int y = y0; y <= y1; ++y) {
      const double py = static_cast<double>(y) + 0.5;
      for (int x = x0; x <= x1; ++x) {
        const double px = static_cast<double>(x) + 0.5;
        const double w0 = ref_edge(b, c, px, py);
        if (!(w0 > 0.0 || (w0 == 0.0 && tl0))) continue;
        const double w1 = ref_edge(c, a, px, py);
        if (!(w1 > 0.0 || (w1 == 0.0 && tl1))) continue;
        const double w2 = ref_edge(a, b, px, py);
        if (!(w2 > 0.0 || (w2 == 0.0 && tl2))) continue;
        const double l0 = w0 / area;
        const double l1 = w1 / area;
        const double l2 = w2 / area;
        double r = ref_clamp01(a.r * l0 + b.r * l1 + c.r * l2);
        double g = ref_clamp01(a.g * l0 + b.g * l1 + c.g * l2);
        double bl = ref_clamp01(a.b * l0 + b.b * l1 + c.b * l2);
        double al = ref_clamp01(a.a * l0 + b.a * l1 + c.a * l2);
        if (texture != nullptr) {
          const double u = a.u * l0 + b.u * l1 + c.u * l2;
          const double v = a.v * l0 + b.v * l1 + c.v * l2;
          double texel[4];
          ref_sample(*texture, u, v, pipe.filter, pipe.wrap, texel);
          r *= texel[0];
          g *= texel[1];
          bl *= texel[2];
          al *= texel[3];
        }
        const std::uint8_t src[4] = {ref_to_byte(r * 255.0), ref_to_byte(g * 255.0),
                                     ref_to_byte(bl * 255.0), ref_to_byte(al * 255.0)};
        std::uint8_t* dst =
            &fb[(static_cast<std::size_t>(y) * width + static_cast<std::size_t>(x)) * 4u];
        if (pipe.blend == dg::render::BlendMode::None) {
          dst[0] = src[0];
          dst[1] = src[1];
          dst[2] = src[2];
          dst[3] = src[3];
        } else {
          const double sa = static_cast<double>(src[3]) / 255.0;
          const double da = static_cast<double>(dst[3]) / 255.0;
          const double inv = 1.0 - sa;
          dst[0] = ref_to_byte(static_cast<double>(src[0]) * sa + static_cast<double>(dst[0]) * inv);
          dst[1] = ref_to_byte(static_cast<double>(src[1]) * sa + static_cast<double>(dst[1]) * inv);
          dst[2] = ref_to_byte(static_cast<double>(src[2]) * sa + static_cast<double>(dst[2]) * inv);
          dst[3] = ref_to_byte((sa + da * inv) * 255.0);
        }
        ++fragments;
      }
    }
  }
};

// ---- Test driver ----------------------------------------------------------

struct Lcg {
  std::uint64_t state;
  explicit Lcg(std::uint64_t seed) : state(seed) {}
  std::uint32_t next() {
    state = state * 6364136223846793005ull + 1442695040888963407ull;
    return static_cast<std::uint32_t>(state >> 32);
  }
  double unit() { return static_cast<double>(next()) / 4294967296.0; }
  double range(double lo, double hi) { return lo + (hi - lo) * unit(); }
  int irange(int lo, int hi) { return lo + static_cast<int>(next() % static_cast<std::uint32_t>(hi - lo + 1)); }
};

dg::render::Vertex make_vertex(double x, double y, double u, double v, double r, double g,
                               double b, double a) {
  dg::render::Vertex out;
  out.x = static_cast<float>(x);
  out.y = static_cast<float>(y);
  out.u = static_cast<float>(u);
  out.v = static_cast<float>(v);
  out.r = static_cast<float>(r);
  out.g = static_cast<float>(g);
  out.b = static_cast<float>(b);
  out.a = static_cast<float>(a);
  return out;
}

dg::render::Color random_color(Lcg& rng, bool allow_alpha) {
  return dg::render::Color(static_cast<std::uint8_t>(rng.irange(0, 255)),
                           static_cast<std::uint8_t>(rng.irange(0, 255)),
                           static_cast<std::uint8_t>(rng.irange(0, 255)),
                           static_cast<std::uint8_t>(allow_alpha ? rng.irange(0, 255) : 255));
}

void compare(const char* label, const dg::render::Renderer& renderer, std::uint64_t ref_fragments,
             const RefBackend& ref) {
  std::vector<std::uint8_t> fb;
  std::string err;
  CHECK(renderer.captureFrame(fb, &err));
  CHECK(fb.size() == ref.fb.size());
  if (fb != ref.fb) {
    std::size_t diff_index = 0;
    while (diff_index < fb.size() && diff_index < ref.fb.size() &&
           fb[diff_index] == ref.fb[diff_index]) {
      ++diff_index;
    }
    std::cerr << "framebuffer mismatch in " << label << " at byte " << diff_index
              << " got=" << static_cast<int>(fb[diff_index < fb.size() ? diff_index : 0])
              << " ref=" << static_cast<int>(ref.fb[diff_index < ref.fb.size() ? diff_index : 0])
              << "\n";
  }
  CHECK(fb == ref.fb);
  const dg::render::RenderStats stats = renderer.stats();
  if (stats.fragments != ref_fragments) {
    std::cerr << "fragment mismatch in " << label << " got=" << stats.fragments
              << " ref=" << ref_fragments << "\n";
  }
  CHECK(stats.fragments == ref_fragments);
}

void test_uniform_rectangles() {
  const std::uint32_t W = 160, H = 96;
  RefBackend ref;
  ref.width = W;
  ref.height = H;
  ref.fb.assign(static_cast<std::size_t>(W) * H * 4u, 0);
  dg::render::Renderer renderer;
  dg::render::RendererConfig cfg;
  cfg.backend = dg::render::BackendKind::Software;
  cfg.width = W;
  cfg.height = H;
  std::string err;
  CHECK(renderer.initialize(cfg, &err));

  Lcg rng(0x1234abcdull);
  for (int case_index = 0; case_index < 24; ++case_index) {
    const dg::render::Color clear = random_color(rng, true);
    ref.clear(clear);
    CHECK(renderer.beginFrame(clear, &err));
    dg::render::PipelineDesc pd;
    pd.blend = (case_index % 3 == 0) ? dg::render::BlendMode::None : dg::render::BlendMode::Alpha;
    const dg::render::PipelineId pipe = renderer.createPipeline(pd, &err);
    CHECK(pipe != dg::render::kInvalidPipeline);
    RefPipeline rpipe;
    rpipe.blend = pd.blend;
    for (int d = 0; d < 8; ++d) {
      const double x = rng.range(-20.0, static_cast<double>(W) - 10.0);
      const double y = rng.range(-15.0, static_cast<double>(H) - 8.0);
      const double w = rng.range(4.0, 70.0);
      const double h = rng.range(3.0, 50.0);
      const dg::render::Color col = random_color(rng, pd.blend == dg::render::BlendMode::Alpha);
      const double cr = static_cast<double>(col.r) / 255.0;
      const double cg = static_cast<double>(col.g) / 255.0;
      const double cb = static_cast<double>(col.b) / 255.0;
      const double ca = static_cast<double>(col.a) / 255.0;
      dg::render::Rect rect{static_cast<float>(x), static_cast<float>(y), static_cast<float>(w),
                            static_cast<float>(h)};
      CHECK(renderer.drawRect(pipe, dg::render::kInvalidTexture, rect, col,
                              dg::render::UvRect::full(), &err));
      const dg::render::Vertex verts[6] = {
          make_vertex(rect.x, rect.y, 0, 0, cr, cg, cb, ca),
          make_vertex(rect.x + rect.width, rect.y, 1, 0, cr, cg, cb, ca),
          make_vertex(rect.x + rect.width, rect.y + rect.height, 1, 1, cr, cg, cb, ca),
          make_vertex(rect.x, rect.y, 0, 0, cr, cg, cb, ca),
          make_vertex(rect.x + rect.width, rect.y + rect.height, 1, 1, cr, cg, cb, ca),
          make_vertex(rect.x, rect.y + rect.height, 0, 1, cr, cg, cb, ca)};
      for (int t = 0; t < 6; t += 3) {
        ref.triangle(verts[t], verts[t + 1], verts[t + 2], rpipe, nullptr);
      }
    }
    CHECK(renderer.endFrame(&err));
    compare("uniform rects", renderer, ref.fragments, ref);
    CHECK(renderer.destroyPipeline(pipe, &err));
  }
  renderer.shutdown();
}

void test_general_triangles_and_textures() {
  const std::uint32_t W = 128, H = 80;
  RefBackend ref;
  ref.width = W;
  ref.height = H;
  ref.fb.assign(static_cast<std::size_t>(W) * H * 4u, 0);

  dg::render::Renderer renderer;
  dg::render::RendererConfig cfg;
  cfg.backend = dg::render::BackendKind::Software;
  cfg.width = W;
  cfg.height = H;
  std::string err;
  CHECK(renderer.initialize(cfg, &err));

  // Deterministic RGBA8 and RGB8 textures.
  const std::uint32_t TW = 13, TH = 9;
  std::vector<std::uint8_t> rgba(static_cast<std::size_t>(TW) * TH * 4u);
  std::vector<std::uint8_t> rgb(static_cast<std::size_t>(TW) * TH * 3u);
  Lcg rng(0xfeedfaceull);
  for (std::size_t i = 0; i < rgba.size(); ++i) {
    rgba[i] = static_cast<std::uint8_t>(rng.next() & 0xffu);
  }
  for (std::size_t i = 0; i < rgb.size(); ++i) {
    rgb[i] = static_cast<std::uint8_t>(rng.next() & 0xffu);
  }
  RefTexture ref_tex_rgba{TW, TH, rgba};
  // RGB8 expands to opaque RGBA8 on upload.
  std::vector<std::uint8_t> rgba_from_rgb(static_cast<std::size_t>(TW) * TH * 4u);
  for (std::size_t i = 0; i < static_cast<std::size_t>(TW) * TH; ++i) {
    rgba_from_rgb[i * 4 + 0] = rgb[i * 3 + 0];
    rgba_from_rgb[i * 4 + 1] = rgb[i * 3 + 1];
    rgba_from_rgb[i * 4 + 2] = rgb[i * 3 + 2];
    rgba_from_rgb[i * 4 + 3] = 255;
  }
  RefTexture ref_tex_rgb{TW, TH, rgba_from_rgb};

  dg::render::TextureDesc td;
  td.width = TW;
  td.height = TH;
  td.format = dg::render::TextureFormat::RGBA8;
  td.pixels = rgba.data();
  td.pixels_size = rgba.size();
  const dg::render::TextureId tex_rgba = renderer.createTexture(td, &err);
  CHECK(tex_rgba != dg::render::kInvalidTexture);
  dg::render::TextureDesc td2;
  td2.width = TW;
  td2.height = TH;
  td2.format = dg::render::TextureFormat::RGB8;
  td2.pixels = rgb.data();
  td2.pixels_size = rgb.size();
  const dg::render::TextureId tex_rgb = renderer.createTexture(td2, &err);
  CHECK(tex_rgb != dg::render::kInvalidTexture);

  const dg::render::BlendMode blends[2] = {dg::render::BlendMode::None,
                                           dg::render::BlendMode::Alpha};
  const dg::render::FilterMode filters[2] = {dg::render::FilterMode::Nearest,
                                             dg::render::FilterMode::Linear};
  const dg::render::WrapMode wraps[2] = {dg::render::WrapMode::Clamp,
                                         dg::render::WrapMode::Repeat};
  for (int mode_index = 0; mode_index < 16; ++mode_index) {
    const dg::render::BlendMode blend = blends[mode_index & 1];
    const dg::render::FilterMode filter = filters[(mode_index >> 1) & 1];
    const dg::render::WrapMode wrap = wraps[(mode_index >> 2) & 1];
    const bool textured = (mode_index >> 3) != 0;
    dg::render::PipelineDesc pd;
    pd.blend = blend;
    pd.filter = filter;
    pd.wrap = wrap;
    const dg::render::PipelineId pipe = renderer.createPipeline(pd, &err);
    CHECK(pipe != dg::render::kInvalidPipeline);
    RefPipeline rpipe;
    rpipe.blend = blend;
    rpipe.filter = filter;
    rpipe.wrap = wrap;

    const dg::render::Color clear = random_color(rng, true);
    ref.clear(clear);
    CHECK(renderer.beginFrame(clear, &err));
    for (int d = 0; d < 12; ++d) {
      const bool use_rgb = textured && ((d + mode_index) % 3 == 0);
      const dg::render::TextureId tid = use_rgb ? tex_rgb : tex_rgba;
      const dg::render::TextureId used_tid = textured ? tid : dg::render::kInvalidTexture;
      const RefTexture* rtex = textured ? (use_rgb ? &ref_tex_rgb : &ref_tex_rgba) : nullptr;
      // Mix rotated triangles, fractional quads, edges and out-of-range UVs.
      const bool quad = (d % 2) == 0;
      dg::render::Vertex verts[6];
      int vcount = 0;
      const double x0 = rng.range(-16.0, W + 8.0);
      const double y0 = rng.range(-12.0, H + 6.0);
      const double x1 = x0 + rng.range(-40.0, 70.0);
      const double y1 = y0 + rng.range(2.0, 50.0);
      const double x2 = x0 + rng.range(2.0, 70.0);
      const double y2 = y0 + rng.range(-30.0, 55.0);
      const double u0 = rng.range(-0.7, 1.7);
      const double v0 = rng.range(-0.7, 1.7);
      const double u1 = u0 + rng.range(-0.4, 1.8);
      const double v1 = v0 + rng.range(-0.4, 1.8);
      if (quad) {
        verts[0] = make_vertex(x0, y0, u0, v0, rng.range(-0.1, 1.1), rng.range(0, 1),
                               rng.range(0, 1), rng.range(0, 1));
        verts[1] = make_vertex(x1, y0, u1, v0, rng.range(0, 1), rng.range(0, 1),
                               rng.range(0, 1), rng.range(0, 1));
        verts[2] = make_vertex(x1, y1, u1, v1, rng.range(0, 1), rng.range(0, 1),
                               rng.range(0, 1), rng.range(0, 1));
        verts[3] = verts[0];
        verts[4] = verts[2];
        verts[5] = make_vertex(x0, y1, u0, v1, rng.range(0, 1), rng.range(0, 1),
                               rng.range(0, 1), rng.range(0, 1));
        vcount = 6;
      } else {
        verts[0] = make_vertex(x0, y0, u0, v0, rng.range(-0.1, 1.1), rng.range(0, 1),
                               rng.range(0, 1), rng.range(0, 1));
        verts[1] = make_vertex(x1, y1, u1, v0, rng.range(0, 1), rng.range(0, 1),
                               rng.range(0, 1), rng.range(0, 1));
        verts[2] = make_vertex(x2, y2, u0, v1, rng.range(0, 1), rng.range(0, 1),
                               rng.range(0, 1), rng.range(0, 1));
        vcount = 3;
      }
      CHECK(renderer.drawTriangles(pipe, used_tid, verts, static_cast<std::size_t>(vcount), &err));
      for (int t = 0; t < vcount; t += 3) {
        ref.triangle(verts[t], verts[t + 1], verts[t + 2], rpipe, rtex);
      }
    }
    CHECK(renderer.endFrame(&err));
    compare("general/textured triangles", renderer, ref.fragments, ref);
    CHECK(renderer.destroyPipeline(pipe, &err));
  }
  CHECK(renderer.destroyTexture(tex_rgba, &err));
  CHECK(renderer.destroyTexture(tex_rgb, &err));
  renderer.shutdown();
}

void test_fast_path_boundaries() {
  const std::uint32_t W = 200, H = 120;
  RefBackend ref;
  ref.width = W;
  ref.height = H;
  ref.fb.assign(static_cast<std::size_t>(W) * H * 4u, 0);
  dg::render::Renderer renderer;
  dg::render::RendererConfig cfg;
  cfg.backend = dg::render::BackendKind::Software;
  cfg.width = W;
  cfg.height = H;
  std::string err;
  CHECK(renderer.initialize(cfg, &err));
  dg::render::PipelineDesc pd;
  pd.blend = dg::render::BlendMode::Alpha;
  const dg::render::PipelineId pipe = renderer.createPipeline(pd, &err);
  RefPipeline rpipe;
  Lcg rng(0xabcdef01ull);

  ref.clear(dg::render::Color(3, 9, 27, 255));
  CHECK(renderer.beginFrame(dg::render::Color(3, 9, 27, 255), &err));
  // Screen edges, full-screen translucent rect, 1px slivers, sub-area-1
  // triangles (fallback path), coordinates just inside/outside the fast-path
  // bound, and opaque/translucent/None blend variants.
  struct RectCase {
    double x, y, w, h;
    std::uint8_t r, g, b, a;
  };
  const RectCase rects[] = {
      {0, 0, 200, 120, 10, 20, 30, 128},       {0, 0, 200, 10, 200, 100, 50, 255},
      {-5, -3, 20, 20, 50, 60, 70, 200},       {190, 110, 20, 20, 90, 80, 70, 40},
      {10.25, 20.75, 1.0, 1.0, 255, 255, 255, 255}, {40.5, 30.5, 0.2, 0.2, 1, 2, 3, 128},
      {60, 10, 24.3, 18.7, 0, 255, 0, 100},    {100, 50, 37.5, 0.3, 255, 0, 255, 255},
      {150, 80, 0.4, 30.6, 0, 0, 255, 200},    {5, 90, 60, 25, 180, 20, 90, 0}};
  for (const RectCase& rc : rects) {
    const dg::render::Color col(rc.r, rc.g, rc.b, rc.a);
    const dg::render::Rect rect{static_cast<float>(rc.x), static_cast<float>(rc.y),
                                static_cast<float>(rc.w), static_cast<float>(rc.h)};
    CHECK(renderer.drawRect(pipe, dg::render::kInvalidTexture, rect, col,
                            dg::render::UvRect::full(), &err));
    const double cr = static_cast<double>(col.r) / 255.0;
    const double cg = static_cast<double>(col.g) / 255.0;
    const double cb = static_cast<double>(col.b) / 255.0;
    const double ca = static_cast<double>(col.a) / 255.0;
    const dg::render::Vertex v[6] = {
        make_vertex(rect.x, rect.y, 0, 0, cr, cg, cb, ca),
        make_vertex(rect.x + rect.width, rect.y, 1, 0, cr, cg, cb, ca),
        make_vertex(rect.x + rect.width, rect.y + rect.height, 1, 1, cr, cg, cb, ca),
        make_vertex(rect.x, rect.y, 0, 0, cr, cg, cb, ca),
        make_vertex(rect.x + rect.width, rect.y + rect.height, 1, 1, cr, cg, cb, ca),
        make_vertex(rect.x, rect.y + rect.height, 0, 1, cr, cg, cb, ca)};
    for (int t = 0; t < 6; t += 3) ref.triangle(v[t], v[t + 1], v[t + 2], rpipe, nullptr);
  }
  // Random mixed geometry exercising both uniform fast path and general path.
  for (int d = 0; d < 40; ++d) {
    const bool uniform = (d % 3) != 0;
    const double x = rng.range(-30.0, 230.0);
    const double y = rng.range(-30.0, 150.0);
    const double cr = rng.range(0.0, 1.0);
    const double cg = rng.range(0.0, 1.0);
    const double cb = rng.range(0.0, 1.0);
    const double ca = rng.range(0.0, 1.0);
    dg::render::Vertex v[3];
    v[0] = make_vertex(x, y, 0, 0, cr, cg, cb, ca);
    v[1] = make_vertex(x + rng.range(-60.0, 90.0), y + rng.range(-60.0, 90.0), 1, 0,
                       uniform ? cr : rng.range(0, 1), uniform ? cg : rng.range(0, 1),
                       uniform ? cb : rng.range(0, 1), uniform ? ca : rng.range(0, 1));
    v[2] = make_vertex(x + rng.range(-60.0, 90.0), y + rng.range(-60.0, 90.0), 0, 1,
                       uniform ? cr : rng.range(0, 1), uniform ? cg : rng.range(0, 1),
                       uniform ? cb : rng.range(0, 1), uniform ? ca : rng.range(0, 1));
    CHECK(renderer.drawTriangles(pipe, dg::render::kInvalidTexture, v, 3, &err));
    ref.triangle(v[0], v[1], v[2], rpipe, nullptr);
  }
  CHECK(renderer.endFrame(&err));
  compare("fast-path boundaries", renderer, ref.fragments, ref);
  CHECK(renderer.destroyPipeline(pipe, &err));
  renderer.shutdown();
}

void test_uniform_quantization_boundaries() {
  const std::uint32_t W = 96, H = 64;
  RefBackend ref;
  ref.width = W;
  ref.height = H;
  ref.fb.assign(static_cast<std::size_t>(W) * H * 4u, 0);
  dg::render::Renderer renderer;
  dg::render::RendererConfig cfg;
  cfg.backend = dg::render::BackendKind::Software;
  cfg.width = W;
  cfg.height = H;
  std::string err;
  CHECK(renderer.initialize(cfg, &err));

  const dg::render::BlendMode blends[2] = {dg::render::BlendMode::None,
                                           dg::render::BlendMode::Alpha};
  Lcg rng(0x0badf00dull);
  // Component values whose product with 255 lands exactly on a .5 quantization
  // threshold. The uniform fast path must decline these (its hoisted byte
  // conversion would be sensitive to barycentric rounding), while byte-derived
  // colors k/255 take the fast path; both must match the scalar reference.
  const double half_levels[5] = {0.5 / 255.0, 1.5 / 255.0, 63.5 / 255.0,
                                 127.5 / 255.0, 254.5 / 255.0};
  for (int bl = 0; bl < 2; ++bl) {
    dg::render::PipelineDesc pd;
    pd.blend = blends[bl];
    const dg::render::PipelineId pipe = renderer.createPipeline(pd, &err);
    CHECK(pipe != dg::render::kInvalidPipeline);
    RefPipeline rpipe;
    rpipe.blend = blends[bl];

    const dg::render::Color clear = random_color(rng, true);
    ref.clear(clear);
    CHECK(renderer.beginFrame(clear, &err));
    for (int i = 0; i < 20; ++i) {
      const bool boundary = (i % 2) == 0;
      double cr, cg, cb, ca;
      if (boundary) {
        cr = half_levels[i % 5];
        cg = half_levels[(i / 5) % 5];
        cb = half_levels[(i * 2 + 1) % 5];
        ca = half_levels[(i * 3 + 2) % 5];
      } else {
        const dg::render::Color c = random_color(rng, true);
        cr = static_cast<double>(c.r) / 255.0;
        cg = static_cast<double>(c.g) / 255.0;
        cb = static_cast<double>(c.b) / 255.0;
        ca = static_cast<double>(c.a) / 255.0;
      }
      const double x = rng.range(-10.0, 80.0);
      const double y = rng.range(-10.0, 55.0);
      const dg::render::Vertex v[3] = {
          make_vertex(x, y, 0, 0, cr, cg, cb, ca),
          make_vertex(x + rng.range(20.0, 50.0), y + rng.range(-20.0, 30.0), 1, 0, cr, cg,
                      cb, ca),
          make_vertex(x + rng.range(-10.0, 30.0), y + rng.range(20.0, 50.0), 0, 1, cr, cg,
                      cb, ca)};
      CHECK(renderer.drawTriangles(pipe, dg::render::kInvalidTexture, v, 3, &err));
      ref.triangle(v[0], v[1], v[2], rpipe, nullptr);
    }
    CHECK(renderer.endFrame(&err));
    compare("uniform quantization boundaries", renderer, ref.fragments, ref);
    CHECK(renderer.destroyPipeline(pipe, &err));
  }
  renderer.shutdown();
}

}  // namespace

int main() {
  test_uniform_rectangles();
  test_general_triangles_and_textures();
  test_fast_path_boundaries();
  test_uniform_quantization_boundaries();
  std::cout << "software_backend_parity checks=" << g_checks
            << " failures=" << g_failures << "\n";
  if (g_failures != 0) {
    std::cout << "[FAIL] software_backend_parity\n";
    return 1;
  }
  std::cout << "[PASS] software_backend_parity\n";
  return 0;
}
