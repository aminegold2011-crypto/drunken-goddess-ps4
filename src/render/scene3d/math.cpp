#include <cmath>
#include <cstring>

#include "render/scene3d/scene3d.h"

namespace dg::render::scene3d {
namespace {

constexpr float kDegToRad = 3.14159265358979323846f / 180.0f;

Vec3 normalize(const Vec3& v) {
  const float len = std::sqrt(v.x * v.x + v.y * v.y + v.z * v.z);
  if (len <= 1e-12f) return Vec3{0.0f, 0.0f, 0.0f};
  return Vec3{v.x / len, v.y / len, v.z / len};
}
Vec3 cross(const Vec3& a, const Vec3& b) {
  return Vec3{a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x};
}
float dot(const Vec3& a, const Vec3& b) { return a.x * b.x + a.y * b.y + a.z * b.z; }

// P swaps Y and Z: UE (x,y,z) left-handed Z-up -> render (x,z,y) right-handed
// Y-up. P is its own inverse.
inline void swap_yz_mul(const Mat4& ue, Mat4* out) {
  // out = P * ue * P  (row-major): swap row 1<->2 and column 1<->2.
  const int map[3] = {0, 2, 1};
  for (int r = 0; r < 3; ++r) {
    for (int c = 0; c < 3; ++c) {
      out->m[r][c] = ue.m[map[r]][map[c]];
    }
  }
  for (int i = 0; i < 4; ++i) {
    out->m[3][i] = (i == 3) ? 1.0f : 0.0f;
    out->m[i][3] = (i == 3) ? 1.0f : 0.0f;
  }
}

}  // namespace

Mat4 mat4_identity() {
  Mat4 out{};
  for (int r = 0; r < 4; ++r)
    for (int c = 0; c < 4; ++c) out.m[r][c] = (r == c) ? 1.0f : 0.0f;
  return out;
}

Mat4 mat4_mul(const Mat4& a, const Mat4& b) {
  Mat4 out{};
  for (int r = 0; r < 4; ++r) {
    for (int c = 0; c < 4; ++c) {
      float s = 0.0f;
      for (int k = 0; k < 4; ++k) s += a.m[r][k] * b.m[k][c];
      out.m[r][c] = s;
    }
  }
  return out;
}

Vec4 mat4_mul_vec4(const Mat4& m, const Vec4& v) {
  return Vec4{m.m[0][0] * v.x + m.m[0][1] * v.y + m.m[0][2] * v.z + m.m[0][3] * v.w,
              m.m[1][0] * v.x + m.m[1][1] * v.y + m.m[1][2] * v.z + m.m[1][3] * v.w,
              m.m[2][0] * v.x + m.m[2][1] * v.y + m.m[2][2] * v.z + m.m[2][3] * v.w,
              m.m[3][0] * v.x + m.m[3][1] * v.y + m.m[3][2] * v.z + m.m[3][3] * v.w};
}

Mat4 mat4_translate(const Vec3& t) {
  Mat4 out = mat4_identity();
  out.m[0][3] = t.x;
  out.m[1][3] = t.y;
  out.m[2][3] = t.z;
  return out;
}

Mat4 mat4_scale(const Vec3& s) {
  Mat4 out = mat4_identity();
  out.m[0][0] = s.x;
  out.m[1][1] = s.y;
  out.m[2][2] = s.z;
  return out;
}

Mat4 mat4_rotation_from_ue_euler(float pitch_deg, float yaw_deg, float roll_deg) {
  const float p = pitch_deg * kDegToRad;
  const float y = yaw_deg * kDegToRad;
  const float r = roll_deg * kDegToRad;
  const float sp = std::sin(p), cp = std::cos(p);
  const float sy = std::sin(y), cy = std::cos(y);
  const float sr = std::sin(r), cr = std::cos(r);
  // UE FRotationMatrix transposed for column-vector use (see FRotator docs):
  //   +X forward, +Y right, +Z up, positive pitch raises +X toward +Z,
  //   positive yaw rotates +X toward +Y.
  Mat4 ue{};
  ue.m[0][0] = cp * cy;
  ue.m[1][0] = cp * sy;
  ue.m[2][0] = sp;
  ue.m[0][1] = sr * sp * cy - cr * sy;
  ue.m[1][1] = sr * sp * sy + cr * cy;
  ue.m[2][1] = -sr * cp;
  ue.m[0][2] = -(cr * sp * cy + sr * sy);
  ue.m[1][2] = cy * sr - cr * sp * sy;
  ue.m[2][2] = cr * cp;
  ue.m[3][3] = 1.0f;
  Mat4 out{};
  swap_yz_mul(ue, &out);
  return out;
}

Mat4 mat4_from_ue_actor(const Vec3& location_cm, const Vec3& pitch_yaw_roll_deg,
                        const Vec3& scale) {
  // render translation = P * (loc_cm * 0.01) = (x, z, y) * 0.01
  const Vec3 t{location_cm.x * 0.01f, location_cm.z * 0.01f, location_cm.y * 0.01f};
  const Mat4 rot = mat4_rotation_from_ue_euler(pitch_yaw_roll_deg.x, pitch_yaw_roll_deg.y,
                                               pitch_yaw_roll_deg.z);
  return mat4_mul(mat4_mul(mat4_translate(t), rot), mat4_scale(scale));
}

Mat4 mat4_from_ue_matrix(const Mat4& ue_world_cm) {
  Mat4 out{};
  // Rotation/scale block: P * M3 * P (swap rows 1<->2 and columns 1<->2).
  const int map[3] = {0, 2, 1};
  for (int r = 0; r < 3; ++r) {
    for (int c = 0; c < 3; ++c) {
      out.m[r][c] = ue_world_cm.m[map[r]][map[c]];
    }
  }
  // Translation: P * (M[0..2][3] * 0.01) = (x, z, y) * 0.01.
  out.m[0][3] = ue_world_cm.m[0][3] * 0.01f;
  out.m[1][3] = ue_world_cm.m[2][3] * 0.01f;
  out.m[2][3] = ue_world_cm.m[1][3] * 0.01f;
  out.m[3][3] = 1.0f;
  out.m[3][0] = out.m[3][1] = out.m[3][2] = 0.0f;
  return out;
}

const char* blend_mode_name(BlendMode mode) {
  switch (mode) {
    case BlendMode::Opaque: return "opaque";
    case BlendMode::Masked: return "masked";
    case BlendMode::Translucent: return "translucent";
    case BlendMode::Additive: return "additive";
  }
  return "unknown";
}

void Camera::build(float aspect) {
  if (!(aspect > 0.0f)) aspect = 16.0f / 9.0f;
  position = Vec3{ue_location_cm.x * 0.01f, ue_location_cm.z * 0.01f,
                  ue_location_cm.y * 0.01f};
  const Mat4 rot = mat4_rotation_from_ue_euler(ue_rotation_pitch_yaw_roll.x,
                                               ue_rotation_pitch_yaw_roll.y,
                                               ue_rotation_pitch_yaw_roll.z);
  // UE camera looks down +X; UE camera up is +Z, which maps to local +Y after
  // the P (y<->z) axis swap that produced `rot` (render space is Y-up).
  const Vec4 f = mat4_mul_vec4(rot, Vec4{1.0f, 0.0f, 0.0f, 0.0f});
  const Vec4 u = mat4_mul_vec4(rot, Vec4{0.0f, 1.0f, 0.0f, 0.0f});
  forward = normalize(Vec3{f.x, f.y, f.z});
  const Vec3 up_hint{u.x, u.y, u.z};
  Vec3 right = normalize(cross(forward, up_hint));
  if (right.x == 0.0f && right.y == 0.0f && right.z == 0.0f) {
    right = normalize(cross(forward, Vec3{0.0f, 1.0f, 0.0f}));
  }
  up = normalize(cross(right, forward));

  Mat4 v = mat4_identity();
  v.m[0][0] = right.x; v.m[0][1] = right.y; v.m[0][2] = right.z;
  v.m[0][3] = -dot(right, position);
  v.m[1][0] = up.x; v.m[1][1] = up.y; v.m[1][2] = up.z;
  v.m[1][3] = -dot(up, position);
  v.m[2][0] = -forward.x; v.m[2][1] = -forward.y; v.m[2][2] = -forward.z;
  v.m[2][3] = dot(forward, position);
  view = v;

  // UE CameraComponent FieldOfView is horizontal FOV for 16:9 in this project.
  // OpenGL-style projection: x_ndc = x_cam / (z * tan(hfov/2)) * (1/aspect)
  // with aspect = width/height. Using p00 = 1/tan(hfov/2), p11 = p00 * aspect.
  const float hfov_rad = hfov_deg * kDegToRad;
  const float tan_half = std::tan(hfov_rad * 0.5f);
  const float p00 = 1.0f / tan_half;
  const float near_m = near_cm * 0.01f;
  const float far_m = far_cm * 0.01f;
  Mat4 p = mat4_identity();
  for (int r = 0; r < 4; ++r)
    for (int c = 0; c < 4; ++c) p.m[r][c] = 0.0f;
  p.m[0][0] = p00;
  p.m[1][1] = p00 * aspect;
  p.m[2][2] = (far_m + near_m) / (near_m - far_m);
  p.m[2][3] = 2.0f * far_m * near_m / (near_m - far_m);
  p.m[3][2] = -1.0f;
  proj = p;
}

Mat4 Camera::view_proj() { return mat4_mul(proj, view); }

}  // namespace dg::render::scene3d
