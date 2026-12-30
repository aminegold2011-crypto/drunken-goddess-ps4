// Shared CPU/GPU math for the p61 PS4 GNM skinned mesh spike.
//
// Header-only so the PS4 sample (LLVM clang cross build), the host CPU
// reference rasterizer and the host unit tests all use the exact same camera,
// synthetic bone hierarchy, pose, constants layout and bilinear sampler.
//
// The game has no skeletal assets; this 8-bone rig is synthetic (see
// convert_asset.py and docs/ps4/gnm_3d_spike.md). The GPU shader
// (shaders/skinned_mesh.vert.glsl) implements the identical LBS formula.
#pragma once

#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>

namespace dg {
namespace skin {

constexpr int kNumBones = 8;
constexpr int kViewportWidthHost = 512;
constexpr int kViewportHeightHost = 512;
constexpr float kPi = 3.14159265358979323846f;

struct Vec3 {
  float x, y, z;
};

struct Vec4 {
  float x, y, z, w;
};

// Column-major 4x4 matrix: m[col * 4 + row], directly usable as a GLSL mat4.
struct Mat4 {
  float m[16];
};

struct BonePose {
  int parent;
  float pivot[3];
  float rot[3];  // local Euler XYZ radians, applied Rz * Ry * Rx about pivot
};

// Constant buffer layout shared with shaders/skinned_mesh.vert.glsl:
//   mat4 view_proj;   offset 0    (64 B)
//   mat4 bones[8];    offset 64   (512 B)
//   vec4 params;      offset 576  (16 B)  x=ambient y=diffuse
//   vec4 light_dir;   offset 592  (16 B)  xyz = normalised direction TO light
// Total 608 bytes, matching PSBC's `set 0 binding 0 uniform buffer size`.
struct alignas(16) SkinConstants {
  float view_proj[16];
  float bones[kNumBones][16];
  float params[4];
  float light_dir[4];
};
static_assert(sizeof(SkinConstants) == 608, "SkinConstants must be 608 bytes");
static_assert(offsetof(SkinConstants, bones) == 64, "bones offset");
static_assert(offsetof(SkinConstants, params) == 576, "params offset");
static_assert(offsetof(SkinConstants, light_dir) == 592, "light_dir offset");

inline Mat4 mat_identity() {
  Mat4 r{};
  r.m[0] = r.m[5] = r.m[10] = r.m[15] = 1.0f;
  return r;
}

inline Mat4 mat_mul(const Mat4& a, const Mat4& b) {
  Mat4 r{};
  for (int c = 0; c < 4; ++c) {
    for (int row = 0; row < 4; ++row) {
      float sum = 0.0f;
      for (int k = 0; k < 4; ++k) {
        sum += a.m[k * 4 + row] * b.m[c * 4 + k];
      }
      r.m[c * 4 + row] = sum;
    }
  }
  return r;
}

inline Vec4 mat_mul_vec4(const Mat4& m, const Vec4& v) {
  return Vec4{
      m.m[0] * v.x + m.m[4] * v.y + m.m[8] * v.z + m.m[12] * v.w,
      m.m[1] * v.x + m.m[5] * v.y + m.m[9] * v.z + m.m[13] * v.w,
      m.m[2] * v.x + m.m[6] * v.y + m.m[10] * v.z + m.m[14] * v.w,
      m.m[3] * v.x + m.m[7] * v.y + m.m[11] * v.z + m.m[15] * v.w,
  };
}

inline Mat4 mat_translation(float x, float y, float z) {
  Mat4 r = mat_identity();
  r.m[12] = x;
  r.m[13] = y;
  r.m[14] = z;
  return r;
}

inline Mat4 mat_rot_x(float a) {
  Mat4 r = mat_identity();
  const float c = std::cos(a), s = std::sin(a);
  r.m[5] = c;
  r.m[6] = s;
  r.m[9] = -s;
  r.m[10] = c;
  return r;
}

inline Mat4 mat_rot_y(float a) {
  Mat4 r = mat_identity();
  const float c = std::cos(a), s = std::sin(a);
  r.m[0] = c;
  r.m[2] = -s;
  r.m[8] = s;
  r.m[10] = c;
  return r;
}

inline Mat4 mat_rot_z(float a) {
  Mat4 r = mat_identity();
  const float c = std::cos(a), s = std::sin(a);
  r.m[0] = c;
  r.m[1] = s;
  r.m[4] = -s;
  r.m[5] = c;
  return r;
}

// OpenGL-style perspective: clip z in [-w, +w], matching GNM's viewport
// transform with invertw=true and z scale/offset 0.5/0.5 used by setup_viewport.
inline Mat4 mat_perspective_gl(float fovy_rad, float aspect, float near_z, float far_z) {
  Mat4 r{};
  const float f = 1.0f / std::tan(fovy_rad * 0.5f);
  r.m[0] = f / aspect;
  r.m[5] = f;
  r.m[10] = (far_z + near_z) / (near_z - far_z);
  r.m[11] = -1.0f;
  r.m[14] = (2.0f * far_z * near_z) / (near_z - far_z);
  return r;
}

inline Mat4 mat_look_at(const Vec3& eye, const Vec3& center, const Vec3& up) {
  auto sub = [](const Vec3& a, const Vec3& b) { return Vec3{a.x - b.x, a.y - b.y, a.z - b.z}; };
  auto cross = [](const Vec3& a, const Vec3& b) {
    return Vec3{a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x};
  };
  auto dot = [](const Vec3& a, const Vec3& b) { return a.x * b.x + a.y * b.y + a.z * b.z; };
  auto norm = [&](const Vec3& a) {
    const float l = std::sqrt(dot(a, a));
    return Vec3{a.x / l, a.y / l, a.z / l};
  };
  const Vec3 f = norm(sub(center, eye));
  const Vec3 s = norm(cross(f, up));
  const Vec3 u = cross(s, f);
  Mat4 r = mat_identity();
  r.m[0] = s.x;
  r.m[4] = s.y;
  r.m[8] = s.z;
  r.m[1] = u.x;
  r.m[5] = u.y;
  r.m[9] = u.z;
  r.m[2] = -f.x;
  r.m[6] = -f.y;
  r.m[10] = -f.z;
  r.m[12] = -dot(s, eye);
  r.m[13] = -dot(u, eye);
  r.m[14] = dot(f, eye);
  return r;
}

inline Vec3 normalize3(const Vec3& v) {
  const float l = std::sqrt(v.x * v.x + v.y * v.y + v.z * v.z);
  if (l < 1e-12f) {
    return Vec3{0.0f, 1.0f, 0.0f};
  }
  return Vec3{v.x / l, v.y / l, v.z / l};
}

inline void mat_to_array(const Mat4& m, float out[16]) {
  std::memcpy(out, m.m, sizeof(m.m));
}

inline Mat4 mat_from_array(const float in[16]) {
  Mat4 m{};
  std::memcpy(m.m, in, sizeof(m.m));
  return m;
}

// Synthetic rig: parent indices must precede children so global transforms
// are resolved in one forward pass.
inline const BonePose* skeleton_rig() {
  static const BonePose kBones[kNumBones] = {
      {-1, {0.00f, 0.88f, 0.0f}, {0.00f, 0.00f, 0.00f}},   // 0 legs/pelvis root
      {0,  {0.00f, 1.08f, 0.0f}, {0.10f, 0.00f, 0.24f}},   // 1 spine: lean forward + side
      {1,  {0.00f, 1.36f, 0.0f}, {-0.08f, 0.30f, 0.10f}},  // 2 chest: twist + side
      {2,  {0.00f, 1.56f, 0.0f}, {0.05f, 0.45f, -0.10f}},  // 3 head: turn
      {2,  {-0.27f, 1.36f, 0.0f}, {0.00f, 0.00f, -0.72f}}, // 4 upper arm L
      {2,  {0.27f, 1.36f, 0.0f}, {0.00f, 0.00f, 0.85f}},   // 5 upper arm R
      {4,  {-0.32f, 1.05f, 0.0f}, {0.35f, 0.00f, 0.25f}},  // 6 forearm L
      {5,  {0.32f, 1.05f, 0.0f}, {0.35f, 0.00f, -0.25f}},  // 7 forearm R
  };
  return kBones;
}

// Computes bone global skin matrices in the same way as the host reference
// and docs describe: local = T(pivot) * Rz*Ry*Rx * T(-pivot),
// global = global[parent] * local. Rest pose yields identity for every bone.
inline void compute_bone_matrices(bool posed, Mat4 out_mats[kNumBones]) {
  const BonePose* rig = skeleton_rig();
  for (int b = 0; b < kNumBones; ++b) {
    if (!posed) {
      out_mats[b] = mat_identity();
      continue;
    }
    const BonePose& bp = rig[b];
    Mat4 local = mat_identity();
    if (bp.rot[0] != 0.0f || bp.rot[1] != 0.0f || bp.rot[2] != 0.0f) {
      Mat4 r = mat_mul(mat_rot_z(bp.rot[2]), mat_mul(mat_rot_y(bp.rot[1]), mat_rot_x(bp.rot[0])));
      Mat4 to_origin = mat_translation(-bp.pivot[0], -bp.pivot[1], -bp.pivot[2]);
      Mat4 back = mat_translation(bp.pivot[0], bp.pivot[1], bp.pivot[2]);
      local = mat_mul(back, mat_mul(r, to_origin));
    }
    if (bp.parent >= 0) {
      out_mats[b] = mat_mul(out_mats[bp.parent], local);
    } else {
      out_mats[b] = local;
    }
  }
}

struct CameraAndLight {
  Vec3 eye{0.48f, 1.12f, 3.55f};
  Vec3 center{0.0f, 0.93f, 0.0f};
  Vec3 up{0.0f, 1.0f, 0.0f};
  float fovy_rad = 38.0f * kPi / 180.0f;
  float near_z = 0.1f;
  float far_z = 20.0f;
  float ambient = 0.30f;
  float diffuse = 0.82f;
  Vec3 light_dir = normalize3(Vec3{0.45f, 0.65f, 0.75f});
  uint8_t clear_rgba[4] = {14, 17, 22, 255};
};

inline CameraAndLight camera_and_light() { return CameraAndLight{}; }

inline Mat4 camera_view_proj(float aspect) {
  const CameraAndLight c = camera_and_light();
  const Mat4 proj = mat_perspective_gl(c.fovy_rad, aspect, c.near_z, c.far_z);
  const Mat4 view = mat_look_at(c.eye, c.center, c.up);
  return mat_mul(proj, view);
}

// Fills the 608-byte VS constant buffer for either the rest or posed frame.
inline void fill_constants(SkinConstants* out, bool posed, float aspect) {
  std::memset(out, 0, sizeof(*out));
  mat_to_array(camera_view_proj(aspect), out->view_proj);
  Mat4 mats[kNumBones];
  compute_bone_matrices(posed, mats);
  for (int b = 0; b < kNumBones; ++b) {
    mat_to_array(mats[b], out->bones[b]);
  }
  const CameraAndLight c = camera_and_light();
  out->params[0] = c.ambient;
  out->params[1] = c.diffuse;
  out->params[2] = 0.0f;
  out->params[3] = 0.0f;
  out->light_dir[0] = c.light_dir.x;
  out->light_dir[1] = c.light_dir.y;
  out->light_dir[2] = c.light_dir.z;
  out->light_dir[3] = 0.0f;
}

// CPU mirror of the vertex shader (used by the host reference rasterizer and
// unit tests). Inputs are the interleaved 64-byte vertex fields.
inline Vec4 skin_vertex_position(const SkinConstants& c, const Vec4& pos, const Vec4& joints,
                                 const Vec4& weights) {
  auto idx = [](float f) {
    int i = static_cast<int>(std::floor(f + 0.5f));
    if (i < 0) i = 0;
    if (i >= kNumBones) i = kNumBones - 1;
    return i;
  };
  const int j[4] = {idx(joints.x), idx(joints.y), idx(joints.z), idx(joints.w)};
  const float w[4] = {weights.x, weights.y, weights.z, weights.w};
  Vec4 world{0.0f, 0.0f, 0.0f, 0.0f};
  for (int k = 0; k < 4; ++k) {
    const Mat4 bm = mat_from_array(c.bones[j[k]]);
    const Vec4 p = mat_mul_vec4(bm, pos);
    world.x += p.x * w[k];
    world.y += p.y * w[k];
    world.z += p.z * w[k];
    world.w += p.w * w[k];
  }
  return mat_mul_vec4(mat_from_array(c.view_proj), world);
}

inline Vec4 skin_vertex_normal(const SkinConstants& c, const Vec4& normal, const Vec4& joints,
                               const Vec4& weights) {
  auto idx = [](float f) {
    int i = static_cast<int>(std::floor(f + 0.5f));
    if (i < 0) i = 0;
    if (i >= kNumBones) i = kNumBones - 1;
    return i;
  };
  const int j[4] = {idx(joints.x), idx(joints.y), idx(joints.z), idx(joints.w)};
  const float w[4] = {weights.x, weights.y, weights.z, weights.w};
  Vec4 n{0.0f, 0.0f, 0.0f, 0.0f};
  for (int k = 0; k < 4; ++k) {
    const Mat4 bm = mat_from_array(c.bones[j[k]]);
    const Vec4 p = mat_mul_vec4(bm, normal);
    n.x += p.x * w[k];
    n.y += p.y * w[k];
    n.z += p.z * w[k];
  }
  return n;
}

inline float shade_vertex(const SkinConstants& c, const Vec4& normal, const Vec4& joints,
                          const Vec4& weights) {
  Vec4 n = skin_vertex_normal(c, normal, joints, weights);
  const Vec3 nn = normalize3(Vec3{n.x, n.y, n.z});
  const Vec3 l = normalize3(Vec3{c.light_dir[0], c.light_dir[1], c.light_dir[2]});
  const float ndl = nn.x * l.x + nn.y * l.y + nn.z * l.z;
  const float clamped = ndl > 0.0f ? ndl : 0.0f;
  return c.params[0] + c.params[1] * clamped;
}

struct Vertex {
  float pos[3];
  float normal[3];
  float uv[2];
  float joints[4];
  float weights[4];
};
static_assert(sizeof(Vertex) == 64, "Vertex must be 64 bytes");

inline int wrap_index(int v, int n) {
  v %= n;
  if (v < 0) v += n;
  return v;
}

// sRGB <-> linear transfer functions (IEC 61966-2-1). The PS4 sample uses
// GNM_FMT_R8G8B8A8_SRGB albedo textures and GNM_FMT_R8G8B8A8_SRGB render
// targets, so texture bytes are decoded to linear before filtering/lighting
// and the shaded linear result is encoded back to sRGB bytes. The host
// reference mirrors that pipeline so its PPM/PNG output is the expected
// console image (modulo GPU rounding of a few LSBs).
inline float srgb_to_linear(float c) {
  if (c <= 0.04045f) {
    return c / 12.92f;
  }
  return std::pow((c + 0.055f) / 1.055f, 2.4f);
}

inline float linear_to_srgb(float c) {
  if (c <= 0.0031308f) {
    return c * 12.92f;
  }
  return 1.055f * std::pow(c, 1.0f / 2.4f) - 0.055f;
}

// Bilinear RGBA8 sample with texel centres at +0.5 and REPEAT wrap (glTF
// default sampler when no sampler is supplied). Each texel byte is decoded
// from sRGB to linear before weighting; returns LINEAR RGB in 0..1.
inline void sample_texture_bilinear_repeat_linear_rgb(const uint8_t* rgba, int w, int h, float u,
                                                      float v, float out_rgb[3]) {
  const float x = u * static_cast<float>(w) - 0.5f;
  const float y = v * static_cast<float>(h) - 0.5f;
  const int x0 = static_cast<int>(std::floor(x));
  const int y0 = static_cast<int>(std::floor(y));
  const float fx = x - static_cast<float>(x0);
  const float fy = y - static_cast<float>(y0);
  const int ix0 = wrap_index(x0, w), ix1 = wrap_index(x0 + 1, w);
  const int iy0 = wrap_index(y0, h), iy1 = wrap_index(y0 + 1, h);
  float acc[3] = {0.0f, 0.0f, 0.0f};
  const int xs[2] = {ix0, ix1};
  const int ys[2] = {iy0, iy1};
  const float wx[2] = {1.0f - fx, fx};
  const float wy[2] = {1.0f - fy, fy};
  for (int yy = 0; yy < 2; ++yy) {
    for (int xx = 0; xx < 2; ++xx) {
      const uint8_t* p = rgba + (static_cast<size_t>(ys[yy]) * w + xs[xx]) * 4;
      const float wgt = wx[xx] * wy[yy];
      acc[0] += srgb_to_linear(static_cast<float>(p[0]) / 255.0f) * wgt;
      acc[1] += srgb_to_linear(static_cast<float>(p[1]) / 255.0f) * wgt;
      acc[2] += srgb_to_linear(static_cast<float>(p[2]) / 255.0f) * wgt;
    }
  }
  out_rgb[0] = acc[0];
  out_rgb[1] = acc[1];
  out_rgb[2] = acc[2];
}

}  // namespace skin
}  // namespace dg
