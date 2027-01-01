#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstring>
#include <limits>
#include <vector>

#include "render/scene3d/scene3d.h"

namespace dg::render::scene3d {
namespace {

inline float clampf(float v, float lo, float hi) { return v < lo ? lo : (v > hi ? hi : v); }
inline float saturate(float v) { return clampf(v, 0.0f, 1.0f); }
inline std::uint8_t to_u8(float v) {
  return static_cast<std::uint8_t>(saturate(v) * 255.0f + 0.5f);
}

struct ClipVertex {
  Vec4 clip;
  float u = 0.0f;
  float v = 0.0f;
  float r = 1.0f, g = 1.0f, b = 1.0f, a = 1.0f;
};

ClipVertex lerp_vertex(const ClipVertex& a, const ClipVertex& b, float t) {
  ClipVertex o;
  o.clip.x = a.clip.x + (b.clip.x - a.clip.x) * t;
  o.clip.y = a.clip.y + (b.clip.y - a.clip.y) * t;
  o.clip.z = a.clip.z + (b.clip.z - a.clip.z) * t;
  o.clip.w = a.clip.w + (b.clip.w - a.clip.w) * t;
  o.u = a.u + (b.u - a.u) * t;
  o.v = a.v + (b.v - a.v) * t;
  o.r = a.r + (b.r - a.r) * t;
  o.g = a.g + (b.g - a.g) * t;
  o.b = a.b + (b.b - a.b) * t;
  o.a = a.a + (b.a - a.a) * t;
  return o;
}

void sample_bilinear(const Texture& tex, float u, float v, bool repeat, float out[4]) {
  const int w = static_cast<int>(tex.width);
  const int h = static_cast<int>(tex.height);
  float x = u * static_cast<float>(w) - 0.5f;
  float y = v * static_cast<float>(h) - 0.5f;
  int x0 = static_cast<int>(std::floor(x));
  int y0 = static_cast<int>(std::floor(y));
  const float fx = x - static_cast<float>(x0);
  const float fy = y - static_cast<float>(y0);
  int x1 = x0 + 1;
  int y1 = y0 + 1;
  if (repeat) {
    auto wrap = [](int c, int n) {
      int r = c % n;
      return r < 0 ? r + n : r;
    };
    x0 = wrap(x0, w);
    x1 = wrap(x1, w);
    y0 = wrap(y0, h);
    y1 = wrap(y1, h);
  } else {
    x0 = std::clamp(x0, 0, w - 1);
    x1 = std::clamp(x1, 0, w - 1);
    y0 = std::clamp(y0, 0, h - 1);
    y1 = std::clamp(y1, 0, h - 1);
  }
  const std::uint8_t* p00 = &tex.rgba[(static_cast<std::size_t>(y0) * w + x0) * 4];
  const std::uint8_t* p10 = &tex.rgba[(static_cast<std::size_t>(y0) * w + x1) * 4];
  const std::uint8_t* p01 = &tex.rgba[(static_cast<std::size_t>(y1) * w + x0) * 4];
  const std::uint8_t* p11 = &tex.rgba[(static_cast<std::size_t>(y1) * w + x1) * 4];
  const float w00 = (1.0f - fx) * (1.0f - fy);
  const float w10 = fx * (1.0f - fy);
  const float w01 = (1.0f - fx) * fy;
  const float w11 = fx * fy;
  const float k = 1.0f / 255.0f;
  for (int c = 0; c < 4; ++c) {
    out[c] = (p00[c] * w00 + p10[c] * w10 + p01[c] * w01 + p11[c] * w11) * k;
  }
}

struct ScreenVertex {
  float x = 0.0f, y = 0.0f, z = 0.0f;
  float iw = 0.0f;
  float u = 0.0f, v = 0.0f;
  float r = 1.0f, g = 1.0f, b = 1.0f, a = 1.0f;
};

void rasterize_triangle(const std::vector<ClipVertex>& poly, const ResolvedDraw& draw,
                        const RenderOptions& opts, std::uint8_t* rgba, float* depth_buf,
                        RenderStats* stats) {
  if (poly.size() < 3) return;
  const int W = static_cast<int>(opts.width);
  const int H = static_cast<int>(opts.height);
  const MeshMaterial* mm = nullptr;
  if (draw.mesh != nullptr && draw.material_slot >= 0 &&
      static_cast<std::size_t>(draw.material_slot) < draw.mesh->materials.size()) {
    mm = &draw.mesh->materials[static_cast<std::size_t>(draw.material_slot)];
  }
  const MaterialDesc& desc = draw.material.name.empty() && mm != nullptr ? mm->desc : draw.material;
  const BlendMode blend = draw.blend;
  const bool two_sided = desc.two_sided;
  const Texture* tex = draw.texture;
  const Vec4 tint = desc.has_tint ? desc.tint : Vec4{1, 1, 1, 1};
  const bool depth_test = opts.depth_test;
  const bool write_depth = depth_test && (blend == BlendMode::Opaque || blend == BlendMode::Masked);

  std::vector<ScreenVertex> sv;
  sv.reserve(poly.size());
  for (const ClipVertex& cv : poly) {
    if (!(cv.clip.w > 1e-6f)) return;
    const float iw = 1.0f / cv.clip.w;
    ScreenVertex s;
    const float ndc_x = cv.clip.x * iw;
    const float ndc_y = cv.clip.y * iw;
    const float ndc_z = cv.clip.z * iw;
    s.x = (ndc_x * 0.5f + 0.5f) * static_cast<float>(W);
    s.y = (0.5f - ndc_y * 0.5f) * static_cast<float>(H);
    s.z = ndc_z * 0.5f + 0.5f;
    s.iw = iw;
    s.u = cv.u;
    s.v = cv.v;
    s.r = cv.r;
    s.g = cv.g;
    s.b = cv.b;
    s.a = cv.a;
    sv.push_back(s);
  }
  for (std::size_t ti = 1; ti + 1 < sv.size(); ++ti) {
    const ScreenVertex& a = sv[0];
    const ScreenVertex& b = sv[ti];
    const ScreenVertex& c = sv[ti + 1];
    const float area = (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x);
    if (std::fabs(area) < 1e-9f) continue;
    // glTF front faces are CCW in NDC (y up); the screen has y down, so front
    // faces have negative signed area here.
    if (opts.cull_backface && !two_sided && area > 0.0f) {
      ++stats->triangles_culled;
      continue;
    }
    int minx = static_cast<int>(std::floor(std::min({a.x, b.x, c.x})));
    int maxx = static_cast<int>(std::ceil(std::max({a.x, b.x, c.x})));
    int miny = static_cast<int>(std::floor(std::min({a.y, b.y, c.y})));
    int maxy = static_cast<int>(std::ceil(std::max({a.y, b.y, c.y})));
    if (maxx < 0 || maxy < 0 || minx >= W || miny >= H) continue;
    minx = std::max(minx, 0);
    miny = std::max(miny, 0);
    maxx = std::min(maxx, W - 1);
    maxy = std::min(maxy, H - 1);
    if (minx > maxx || miny > maxy) continue;
    ++stats->triangles_rasterized;
    const float inv_area = 1.0f / area;
    for (int py = miny; py <= maxy; ++py) {
      const float fy = static_cast<float>(py) + 0.5f;
      for (int px = minx; px <= maxx; ++px) {
        const float fx = static_cast<float>(px) + 0.5f;
        const float e0 = (c.x - b.x) * (fy - b.y) - (c.y - b.y) * (fx - b.x);
        const float e1 = (a.x - c.x) * (fy - c.y) - (a.y - c.y) * (fx - c.x);
        const float e2 = (b.x - a.x) * (fy - a.y) - (b.y - a.y) * (fx - a.x);
        float w0 = e0 * inv_area;
        float w1 = e1 * inv_area;
        float w2 = e2 * inv_area;
        const float kEps = -1e-6f;
        if (w0 < kEps || w1 < kEps || w2 < kEps) continue;
        const float z = w0 * a.z + w1 * b.z + w2 * c.z;
        if (z < 0.0f || z > 1.0f) continue;
        const std::size_t pixel = static_cast<std::size_t>(py) * opts.width + static_cast<std::size_t>(px);
        if (depth_test && z >= depth_buf[pixel]) continue;
        const float iw = w0 * a.iw + w1 * b.iw + w2 * c.iw;
        if (!(iw > 1e-12f)) continue;
        const float inv_iw = 1.0f / iw;
        const float u = (w0 * a.u * a.iw + w1 * b.u * b.iw + w2 * c.u * c.iw) * inv_iw;
        const float v = (w0 * a.v * a.iw + w1 * b.v * b.iw + w2 * c.v * c.iw) * inv_iw;
        const float cr = (w0 * a.r * a.iw + w1 * b.r * b.iw + w2 * c.r * c.iw) * inv_iw;
        const float cg = (w0 * a.g * a.iw + w1 * b.g * b.iw + w2 * c.g * c.iw) * inv_iw;
        const float cb = (w0 * a.b * a.iw + w1 * b.b * b.iw + w2 * c.b * c.iw) * inv_iw;
        const float ca = (w0 * a.a * a.iw + w1 * b.a * b.iw + w2 * c.a * c.iw) * inv_iw;
        float tc[4] = {1.0f, 1.0f, 1.0f, 1.0f};
        if (tex != nullptr && tex->valid()) {
          sample_bilinear(*tex, u, v, true, tc);
        }
        float sr = tc[0] * cr * tint.x;
        float sg = tc[1] * cg * tint.y;
        float sb = tc[2] * cb * tint.z;
        float sa = tc[3] * ca * tint.w;
        ++stats->pixels_shaded;
        if (blend == BlendMode::Masked && sa < desc.alpha_cutoff) {
          ++stats->pixels_discarded_masked;
          continue;
        }
        if (px == opts.probe_x && py == opts.probe_y) {
          ProbeHit hit;
          hit.z_ndc01 = z;
          hit.blend = blend;
          hit.actor_id = draw.actor_id;
          hit.primitive = static_cast<int>(draw.primitive_index);
          hit.material = desc.name;
          hit.drew_primary = true;
          stats->probe_hits.push_back(std::move(hit));
        }
        std::uint8_t* dst = rgba + pixel * 4;
        if (blend == BlendMode::Opaque || blend == BlendMode::Masked) {
          dst[0] = to_u8(sr);
          dst[1] = to_u8(sg);
          dst[2] = to_u8(sb);
          dst[3] = 255;
          if (write_depth) depth_buf[pixel] = z;
        } else {
          const float d0 = dst[0] / 255.0f;
          const float d1 = dst[1] / 255.0f;
          const float d2 = dst[2] / 255.0f;
          if (blend == BlendMode::Translucent) {
            const float ia = 1.0f - saturate(sa);
            dst[0] = to_u8(saturate(sr) * saturate(sa) + d0 * ia);
            dst[1] = to_u8(saturate(sg) * saturate(sa) + d1 * ia);
            dst[2] = to_u8(saturate(sb) * saturate(sa) + d2 * ia);
          } else {  // Additive
            const float as = saturate(sa);
            dst[0] = to_u8(d0 + sr * as);
            dst[1] = to_u8(d1 + sg * as);
            dst[2] = to_u8(d2 + sb * as);
          }
          dst[3] = 255;
        }
      }
    }
  }
}

void render_primitive(const ResolvedDraw& draw, const Mesh& mesh, const Primitive& prim,
                      const Mat4& view_proj, const RenderOptions& opts, std::uint8_t* rgba,
                      float* depth_buf, RenderStats* stats, float near_w) {
  const std::uint32_t end_index = prim.first_index + prim.index_count;
  if (end_index > mesh.indices.size()) return;
  const std::size_t tri_count = prim.index_count / 3;
  stats->triangles_submitted += tri_count;
  const Mat4 mvp = mat4_mul(view_proj, draw.model);
  std::vector<ClipVertex> poly;
  poly.reserve(4);
  for (std::size_t t = 0; t < tri_count; ++t) {
    ClipVertex in[3];
    bool all_near = true;
    for (int k = 0; k < 3; ++k) {
      const std::uint32_t idx = mesh.indices[prim.first_index + static_cast<std::uint32_t>(t * 3 + k)];
      if (idx >= mesh.vertices.size()) return;
      const Gnm3DVertex& v = mesh.vertices[idx];
      const Vec4 cp = mat4_mul_vec4(mvp, Vec4{v.pos[0], v.pos[1], v.pos[2], 1.0f});
      in[k].clip = cp;
      in[k].u = v.uv0[0];
      in[k].v = v.uv0[1];
      in[k].r = v.color[0] / 255.0f;
      in[k].g = v.color[1] / 255.0f;
      in[k].b = v.color[2] / 255.0f;
      in[k].a = v.color[3] / 255.0f;
      if (cp.w >= near_w) all_near = false;
    }
    if (all_near) {
      ++stats->triangles_culled;
      continue;
    }
    // Clip polygon against the near plane w >= near_w (Sutherland-Hodgman).
    ClipVertex out[4];
    int out_count = 0;
    for (int k = 0; k < 3; ++k) {
      const ClipVertex& cur = in[k];
      const ClipVertex& nxt = in[(k + 1) % 3];
      const float d_cur = cur.clip.w - near_w;
      const float d_nxt = nxt.clip.w - near_w;
      const bool in_cur = d_cur >= 0.0f;
      const bool in_nxt = d_nxt >= 0.0f;
      if (in_cur && out_count < 4) out[out_count++] = cur;
      if (in_cur != in_nxt) {
        const float denom = d_cur - d_nxt;
        float tt = std::fabs(denom) > 1e-12f ? d_cur / denom : 0.0f;
        tt = saturate(tt);
        if (out_count < 4) out[out_count++] = lerp_vertex(cur, nxt, tt);
      }
    }
    if (out_count < 3) continue;
    if (out_count != 3) ++stats->triangles_clipped;
    poly.assign(out, out + out_count);
    rasterize_triangle(poly, draw, opts, rgba, depth_buf, stats);
  }
}

void render_overlay(const OverlayDraw& ov, const RenderOptions& opts, std::uint8_t* rgba,
                    RenderStats* stats) {
  if (ov.texture == nullptr || !ov.texture->valid() || !ov.alpha_blend) return;
  const int W = static_cast<int>(opts.width);
  const int H = static_cast<int>(opts.height);
  const float x0 = ov.dst_x * static_cast<float>(W);
  const float y0 = ov.dst_y * static_cast<float>(H);
  const float x1 = (ov.dst_x + ov.dst_w) * static_cast<float>(W);
  const float y1 = (ov.dst_y + ov.dst_h) * static_cast<float>(H);
  if (!(x1 > x0) || !(y1 > y0)) return;
  const int px0 = std::max(0, static_cast<int>(std::floor(x0)));
  const int py0 = std::max(0, static_cast<int>(std::floor(y0)));
  const int px1 = std::min(W - 1, static_cast<int>(std::ceil(x1)) - 1);
  const int py1 = std::min(H - 1, static_cast<int>(std::ceil(y1)) - 1);
  if (px0 > px1 || py0 > py1) return;
  ++stats->overlay_draws;
  for (int py = py0; py <= py1; ++py) {
    const float ny = (static_cast<float>(py) + 0.5f - y0) / (y1 - y0);
    if (ny < 0.0f || ny > 1.0f) continue;
    for (int px = px0; px <= px1; ++px) {
      const float nx = (static_cast<float>(px) + 0.5f - x0) / (x1 - x0);
      if (nx < 0.0f || nx > 1.0f) continue;
      const float u = ov.u0 + nx * (ov.u1 - ov.u0);
      const float v = ov.v0 + ny * (ov.v1 - ov.v0);
      float tc[4];
      // Clamp-to-edge inside the source rect (avoids bleeding neighbouring
      // atlas cells); uv is normalised inside the page rect already.
      sample_bilinear(*ov.texture, u, v, false, tc);
      const float sa = saturate(tc[3]);
      if (sa <= 0.0f) continue;
      std::uint8_t* dst = rgba + (static_cast<std::size_t>(py) * opts.width + static_cast<std::size_t>(px)) * 4;
      const float ia = 1.0f - sa;
      dst[0] = to_u8(tc[0] * sa + (dst[0] / 255.0f) * ia);
      dst[1] = to_u8(tc[1] * sa + (dst[1] / 255.0f) * ia);
      dst[2] = to_u8(tc[2] * sa + (dst[2] / 255.0f) * ia);
      dst[3] = 255;
      ++stats->overlay_pixels;
    }
  }
}

}  // namespace

bool software_render(const std::vector<ResolvedDraw>& draws,
                     const std::vector<OverlayDraw>& overlays, const Camera& camera_in,
                     const RenderOptions& options, std::uint8_t* rgba_out, RenderStats* stats,
                     std::string* error) {
  if (rgba_out == nullptr || options.width == 0 || options.height == 0) {
    if (error) *error = "invalid render target";
    return false;
  }
  const auto t0 = std::chrono::steady_clock::now();
  Camera camera = camera_in;
  camera.build(static_cast<float>(options.width) / static_cast<float>(options.height));
  const Mat4 view_proj = camera.view_proj();
  const std::size_t pixel_count = static_cast<std::size_t>(options.width) * options.height;
  std::vector<float> depth_buf(pixel_count, 1.0f);
  for (std::size_t i = 0; i < pixel_count; ++i) {
    rgba_out[i * 4 + 0] = to_u8(options.clear_rgba[0]);
    rgba_out[i * 4 + 1] = to_u8(options.clear_rgba[1]);
    rgba_out[i * 4 + 2] = to_u8(options.clear_rgba[2]);
    rgba_out[i * 4 + 3] = to_u8(options.clear_rgba[3]);
  }
  RenderStats st;
  const float near_w = camera.near_cm * 0.01f;
  // Opaque/masked in submission order first; translucent/additive afterwards
  // sorted back-to-front by camera distance.
  std::vector<std::size_t> second_pass;
  for (std::size_t i = 0; i < draws.size(); ++i) {
    const ResolvedDraw& d = draws[i];
    if (d.mesh == nullptr || d.primitive_index >= d.mesh->primitives.size()) {
      ++st.instances_skipped;
      continue;
    }
    const Primitive& prim = d.mesh->primitives[d.primitive_index];
    if (d.blend == BlendMode::Opaque || d.blend == BlendMode::Masked) {
      ++st.draw_calls;
      render_primitive(d, *d.mesh, prim, view_proj, options, rgba_out, depth_buf.data(), &st,
                       near_w);
    } else {
      second_pass.push_back(i);
    }
  }
  std::stable_sort(second_pass.begin(), second_pass.end(), [&](std::size_t a, std::size_t b) {
    return draws[a].sort_depth > draws[b].sort_depth;
  });
  for (std::size_t i : second_pass) {
    const ResolvedDraw& d = draws[i];
    const Primitive& prim = d.mesh->primitives[d.primitive_index];
    ++st.draw_calls;
    render_primitive(d, *d.mesh, prim, view_proj, options, rgba_out, depth_buf.data(), &st, near_w);
  }
  for (const OverlayDraw& ov : overlays) render_overlay(ov, options, rgba_out, &st);
  const auto t1 = std::chrono::steady_clock::now();
  st.render_ms = std::chrono::duration<double, std::milli>(t1 - t0).count();
  if (stats != nullptr) *stats = st;
  return true;
}

}  // namespace dg::render::scene3d
