// Host CPU reference rasterizer for the p61 PS4 GNM skinned-mesh sample.
//
// Renders the same DGSM mesh, synthetic rig/pose, camera, vertex lighting and
// texture sampling as the PS4 GNM sample (shaders/skinned_mesh.{vert,frag}.glsl
// + src/main.cpp), so the console output can be compared against a
// deterministic ground truth. It is NOT a PS4 execution substitute: the PS4
// GNM path still needs a console run (see docs/ps4/gnm_3d_spike.md).
//
// Build: g++ -O2 -std=c++17 -I. host_reference.cpp -o host_reference
// Usage: host_reference <mesh.dat> <out_dir>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <string>
#include <vector>

#include "dgsm_container.h"
#include "skinning_math.h"

namespace {

using namespace dg::skin;

struct Image {
  int w = 0;
  int h = 0;
  std::vector<uint8_t> rgba;
};

bool read_file(const char* path, std::vector<uint8_t>* out) {
  std::FILE* f = std::fopen(path, "rb");
  if (!f) return false;
  std::fseek(f, 0, SEEK_END);
  const long n = std::ftell(f);
  std::fseek(f, 0, SEEK_SET);
  if (n <= 0) {
    std::fclose(f);
    return false;
  }
  out->resize(static_cast<size_t>(n));
  const size_t got = std::fread(out->data(), 1, out->size(), f);
  std::fclose(f);
  return got == out->size();
}

bool write_ppm(const std::string& path, const Image& img) {
  std::FILE* f = std::fopen(path.c_str(), "wb");
  if (!f) return false;
  std::fprintf(f, "P6\n%d %d\n255\n", img.w, img.h);
  std::vector<uint8_t> row(static_cast<size_t>(img.w) * 3);
  for (int y = 0; y < img.h; ++y) {
    const uint8_t* src = img.rgba.data() + static_cast<size_t>(y) * img.w * 4;
    for (int x = 0; x < img.w; ++x) {
      row[x * 3 + 0] = src[x * 4 + 0];
      row[x * 3 + 1] = src[x * 4 + 1];
      row[x * 3 + 2] = src[x * 4 + 2];
    }
    if (std::fwrite(row.data(), 1, row.size(), f) != row.size()) {
      std::fclose(f);
      return false;
    }
  }
  return std::fclose(f) == 0;
}

struct ScreenVertex {
  float sx, sy, z;   // screen xy + window depth in 0..1
  float w;           // clip w
  float invw;
  float uv[2];
  float shade;
  bool valid;
};

inline float clamp01(float v) { return v < 0.0f ? 0.0f : (v > 1.0f ? 1.0f : v); }

ScreenVertex project_vertex(const SkinConstants& c, const Vertex& v, float aspect, int width,
                            int height) {
  ScreenVertex s{};
  const Vec4 pos{v.pos[0], v.pos[1], v.pos[2], 1.0f};
  const Vec4 normal{v.normal[0], v.normal[1], v.normal[2], 0.0f};
  const Vec4 joints{v.joints[0], v.joints[1], v.joints[2], v.joints[3]};
  const Vec4 weights{v.weights[0], v.weights[1], v.weights[2], v.weights[3]};
  const Vec4 clip = skin_vertex_position(c, pos, joints, weights);
  if (clip.w <= 1e-6f) {
    s.valid = false;
    return s;
  }
  const float ndc_x = clip.x / clip.w;
  const float ndc_y = clip.y / clip.w;
  const float ndc_z = clip.z / clip.w;
  // Matches GNM setup_viewport: x = W/2*ndc.x + W/2, y = -H/2*ndc.y + H/2,
  // depth = 0.5*ndc.z + 0.5 (OpenGL clip z -> [0,1]).
  s.sx = (ndc_x * 0.5f + 0.5f) * static_cast<float>(width);
  s.sy = (0.5f - ndc_y * 0.5f) * static_cast<float>(height);
  s.z = ndc_z * 0.5f + 0.5f;
  s.w = clip.w;
  s.invw = 1.0f / clip.w;
  s.uv[0] = v.uv[0];
  s.uv[1] = v.uv[1];
  s.shade = shade_vertex(c, normal, joints, weights);
  s.valid = true;
  return s;
}

Image render_frame(const DgsmView& mesh, bool posed, int width, int height) {
  const CameraAndLight cam = camera_and_light();
  const float aspect = static_cast<float>(width) / static_cast<float>(height);
  SkinConstants constants;
  fill_constants(&constants, posed, aspect);

  Image img;
  img.w = width;
  img.h = height;
  img.rgba.resize(static_cast<size_t>(width) * height * 4);
  for (size_t i = 0; i < static_cast<size_t>(width) * height; ++i) {
    img.rgba[i * 4 + 0] = cam.clear_rgba[0];
    img.rgba[i * 4 + 1] = cam.clear_rgba[1];
    img.rgba[i * 4 + 2] = cam.clear_rgba[2];
    img.rgba[i * 4 + 3] = 255;
  }
  std::vector<float> zbuf(static_cast<size_t>(width) * height, 1.0f);

  for (uint32_t pi = 0; pi < mesh.num_primitives; ++pi) {
    const DgsmPrimView& prim = mesh.prims[pi];
    std::vector<ScreenVertex> verts(prim.vertex_count);
    for (uint32_t i = 0; i < prim.vertex_count; ++i) {
      Vertex v{};
      std::memcpy(&v, prim.vertices + static_cast<size_t>(i) * kDgsmVertexStride, sizeof(v));
      verts[i] = project_vertex(constants, v, aspect, width, height);
    }
    const uint32_t* indices = reinterpret_cast<const uint32_t*>(prim.indices);
    for (uint32_t t = 0; t < prim.index_count; t += 3) {
      const uint32_t ia = indices[t], ib = indices[t + 1], ic = indices[t + 2];
      if (ia >= prim.vertex_count || ib >= prim.vertex_count || ic >= prim.vertex_count) continue;
      const ScreenVertex& a = verts[ia];
      const ScreenVertex& b = verts[ib];
      const ScreenVertex& c = verts[ic];
      if (!a.valid || !b.valid || !c.valid) continue;
      // Trivial NDC z reject (all depth values are 0..1).
      if ((a.z < 0.0f && b.z < 0.0f && c.z < 0.0f) ||
          (a.z > 1.0f && b.z > 1.0f && c.z > 1.0f)) {
        continue;
      }
      const float area = (b.sx - a.sx) * (c.sy - a.sy) - (b.sy - a.sy) * (c.sx - a.sx);
      if (std::fabs(area) < 1e-9f) continue;
      const float inv_area = 1.0f / area;
      int minx = static_cast<int>(std::floor(std::min({a.sx, b.sx, c.sx})));
      int maxx = static_cast<int>(std::ceil(std::max({a.sx, b.sx, c.sx})));
      int miny = static_cast<int>(std::floor(std::min({a.sy, b.sy, c.sy})));
      int maxy = static_cast<int>(std::ceil(std::max({a.sy, b.sy, c.sy})));
      minx = std::max(0, minx);
      maxx = std::min(width - 1, maxx);
      miny = std::max(0, miny);
      maxy = std::min(height - 1, maxy);
      for (int y = miny; y <= maxy; ++y) {
        const float py = static_cast<float>(y) + 0.5f;
        for (int x = minx; x <= maxx; ++x) {
          const float px = static_cast<float>(x) + 0.5f;
          const float e0 = ((c.sx - b.sx) * (py - b.sy) - (c.sy - b.sy) * (px - b.sx)) * inv_area;
          const float e1 = ((a.sx - c.sx) * (py - c.sy) - (a.sy - c.sy) * (px - c.sx)) * inv_area;
          const float e2 = ((b.sx - a.sx) * (py - a.sy) - (b.sy - a.sy) * (px - a.sx)) * inv_area;
          // area sign is folded into inv_area, so all three are >= 0 inside.
          if (e0 < -1e-6f || e1 < -1e-6f || e2 < -1e-6f) continue;
          const float depth = e0 * a.z + e1 * b.z + e2 * c.z;
          if (depth < 0.0f || depth > 1.0f) continue;
          const size_t idx = static_cast<size_t>(y) * width + x;
          if (depth >= zbuf[idx]) continue;
          const float invw = e0 * a.invw + e1 * b.invw + e2 * c.invw;
          if (invw <= 0.0f) continue;
          const float u = (e0 * a.uv[0] * a.invw + e1 * b.uv[0] * b.invw + e2 * c.uv[0] * c.invw) / invw;
          const float v = (e0 * a.uv[1] * a.invw + e1 * b.uv[1] * b.invw + e2 * c.uv[1] * c.invw) / invw;
          const float shade =
              (e0 * a.shade * a.invw + e1 * b.shade * b.invw + e2 * c.shade * c.invw) / invw;
          float rgb[3];
          sample_texture_bilinear_repeat_linear_rgb(prim.texture, static_cast<int>(prim.tex_width),
                                                    static_cast<int>(prim.tex_height), u, v, rgb);
          zbuf[idx] = depth;
          uint8_t* dst = &img.rgba[idx * 4];
          // Lit linear colour is encoded to sRGB like the GNM SRGB target.
          dst[0] = static_cast<uint8_t>(clamp01(linear_to_srgb(clamp01(rgb[0] * shade))) * 255.0f + 0.5f);
          dst[1] = static_cast<uint8_t>(clamp01(linear_to_srgb(clamp01(rgb[1] * shade))) * 255.0f + 0.5f);
          dst[2] = static_cast<uint8_t>(clamp01(linear_to_srgb(clamp01(rgb[2] * shade))) * 255.0f + 0.5f);
          dst[3] = 255;
        }
      }
    }
  }
  return img;
}

struct FrameStats {
  uint64_t non_background_pixels = 0;
  int min_x = 100000, min_y = 100000, max_x = -1, max_y = -1;
  double mean_luminance = 0.0;
  uint64_t luminance_sum = 0;
};

FrameStats compute_stats(const Image& img, const uint8_t clear_rgb[3]) {
  FrameStats s{};
  for (int y = 0; y < img.h; ++y) {
    for (int x = 0; x < img.w; ++x) {
      const uint8_t* p = &img.rgba[(static_cast<size_t>(y) * img.w + x) * 4];
      if (p[0] != clear_rgb[0] || p[1] != clear_rgb[1] || p[2] != clear_rgb[2]) {
        ++s.non_background_pixels;
        s.min_x = std::min(s.min_x, x);
        s.min_y = std::min(s.min_y, y);
        s.max_x = std::max(s.max_x, x);
        s.max_y = std::max(s.max_y, y);
        s.luminance_sum += static_cast<uint64_t>(p[0]) * 54u + static_cast<uint64_t>(p[1]) * 183u +
                           static_cast<uint64_t>(p[2]) * 19u;
      }
    }
  }
  if (s.non_background_pixels > 0) {
    s.mean_luminance = static_cast<double>(s.luminance_sum) /
                       (255.0 * 256.0 * static_cast<double>(s.non_background_pixels));
  }
  return s;
}

uint64_t diff_pixels(const Image& a, const Image& b) {
  uint64_t n = 0;
  for (size_t i = 0; i + 3 < a.rgba.size(); i += 4) {
    if (std::memcmp(&a.rgba[i], &b.rgba[i], 4) != 0) ++n;
  }
  return n;
}

}  // namespace

int main(int argc, char** argv) {
  if (argc != 3) {
    std::fprintf(stderr, "usage: %s <mesh.dat> <out_dir>\n", argv[0]);
    return 2;
  }
  std::vector<uint8_t> bytes;
  if (!read_file(argv[1], &bytes)) {
    std::fprintf(stderr, "host_reference: cannot read %s\n", argv[1]);
    return 1;
  }
  DgsmView mesh;
  if (!dgsm_parse(bytes.data(), bytes.size(), &mesh)) {
    std::fprintf(stderr, "host_reference: invalid DGSM container %s\n", argv[1]);
    return 1;
  }
  const int W = kViewportWidthHost, H = kViewportHeightHost;
  const Image rest = render_frame(mesh, false, W, H);
  const Image posed = render_frame(mesh, true, W, H);
  const CameraAndLight cam = camera_and_light();
  const FrameStats rest_stats = compute_stats(rest, cam.clear_rgba);
  const FrameStats posed_stats = compute_stats(posed, cam.clear_rgba);
  const uint64_t diff = diff_pixels(rest, posed);

  const std::string out_dir(argv[2]);
  const std::string rest_path = out_dir + "/rest_reference.ppm";
  const std::string posed_path = out_dir + "/posed_reference.ppm";
  if (!write_ppm(rest_path, rest) || !write_ppm(posed_path, posed)) {
    std::fprintf(stderr, "host_reference: failed to write PPM captures to %s\n", out_dir.c_str());
    return 1;
  }
  std::FILE* jf = std::fopen((out_dir + "/host_reference_stats.json").c_str(), "wb");
  if (!jf) {
    std::fprintf(stderr, "host_reference: cannot write stats json\n");
    return 1;
  }
  const double total = static_cast<double>(W) * H;
  std::fprintf(jf, "{\n");
  std::fprintf(jf, "  \"task\": \"p61\",\n");
  std::fprintf(jf, "  \"kind\": \"host-cpu-reference\",\n");
  std::fprintf(jf, "  \"not_ps4_execution\": true,\n");
  std::fprintf(jf, "  \"resolution\": [%d, %d],\n", W, H);
  std::fprintf(jf, "  \"primitives\": %u,\n", mesh.num_primitives);
  std::fprintf(jf, "  \"clear_rgb\": [%u, %u, %u],\n", cam.clear_rgba[0], cam.clear_rgba[1],
               cam.clear_rgba[2]);
  std::fprintf(jf, "  \"frames\": {\n");
  auto emit = [&](const char* name, const char* file, const FrameStats& s, bool comma) {
    std::fprintf(jf, "    \"%s\": {\n", name);
    std::fprintf(jf, "      \"file\": \"%s\",\n", file);
    std::fprintf(jf, "      \"covered_pixels\": %llu,\n",
                 static_cast<unsigned long long>(s.non_background_pixels));
    std::fprintf(jf, "      \"coverage_percent\": %.4f,\n",
                 100.0 * static_cast<double>(s.non_background_pixels) / total);
    if (s.non_background_pixels > 0) {
      std::fprintf(jf, "      \"bbox_xyxy\": [%d, %d, %d, %d],\n", s.min_x, s.min_y, s.max_x,
                   s.max_y);
    } else {
      std::fprintf(jf, "      \"bbox_xyxy\": null,\n");
    }
    std::fprintf(jf, "      \"mean_luminance_covered\": %.6f\n", s.mean_luminance);
    std::fprintf(jf, "    }%s\n", comma ? "," : "");
  };
  emit("rest", "rest_reference.ppm", rest_stats, true);
  emit("posed", "posed_reference.ppm", posed_stats, false);
  std::fprintf(jf, "  },\n");
  std::fprintf(jf, "  \"posed_vs_rest_changed_pixels\": %llu,\n",
               static_cast<unsigned long long>(diff));
  std::fprintf(jf, "  \"posed_vs_rest_changed_percent\": %.4f\n",
               100.0 * static_cast<double>(diff) / total);
  std::fprintf(jf, "}\n");
  std::fclose(jf);

  std::printf("host_reference: primitives=%u resolution=%dx%d\n", mesh.num_primitives, W, H);
  std::printf("host_reference: rest  covered=%llu (%.2f%%) bbox=[%d,%d..%d,%d] mean_lum=%.4f -> %s\n",
              static_cast<unsigned long long>(rest_stats.non_background_pixels),
              100.0 * rest_stats.non_background_pixels / total, rest_stats.min_x, rest_stats.min_y,
              rest_stats.max_x, rest_stats.max_y, rest_stats.mean_luminance, rest_path.c_str());
  std::printf("host_reference: posed covered=%llu (%.2f%%) bbox=[%d,%d..%d,%d] mean_lum=%.4f -> %s\n",
              static_cast<unsigned long long>(posed_stats.non_background_pixels),
              100.0 * posed_stats.non_background_pixels / total, posed_stats.min_x,
              posed_stats.min_y, posed_stats.max_x, posed_stats.max_y,
              posed_stats.mean_luminance, posed_path.c_str());
  std::printf("host_reference: posed-vs-rest changed pixels=%llu (%.2f%%)\n",
              static_cast<unsigned long long>(diff), 100.0 * diff / total);
  if (rest_stats.non_background_pixels < 1000 || posed_stats.non_background_pixels < 1000) {
    std::fprintf(stderr, "host_reference: FAIL: rendered coverage unexpectedly small\n");
    return 1;
  }
  if (diff < 1000) {
    std::fprintf(stderr, "host_reference: FAIL: posed frame did not visibly differ from rest\n");
    return 1;
  }
  std::printf("host_reference: RESULT PASS\n");
  return 0;
}
