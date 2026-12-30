// Host unit tests for the PS4 GNM 3D scene plan + sink emission layer (p23).
//
// The real PS4 sink (gnm_scene3d_ps4.cpp) needs OpenGNM/OpenOrbis + a console,
// so it cannot run on a host. These tests cover the shared host-testable
// layer in src/render/ps4/gnm_scene3d.cpp:
//   * row-major -> column-major constant packing,
//   * material blend/cull/depth/sampler mapping to GNM-level pipeline state,
//   * deterministic render plan construction (pass order, back-to-front
//     translucent/additive sort, mesh/texture interning, fallback texture,
//     constant blocks, overlays, stats),
//   * execute_gnm_scene3d_plan call ordering, fallback skip and error prefixes
//     through a recording fake sink with failure injection.
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <iostream>
#include <string>
#include <vector>

#include "render/ps4/gnm_scene3d.h"
#include "render/scene3d/scene3d.h"

using namespace dg::render::scene3d;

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
    const long long a_ = static_cast<long long>(actual);                                    \
    const long long e_ = static_cast<long long>(expected);                                  \
    if (a_ != e_) {                                                                         \
      ++g_failures;                                                                         \
      std::cerr << "FAIL " << __FILE__ << ":" << __LINE__ << ": " << #actual << " == "      \
                << #expected << " (got " << a_ << ", expected " << e_ << ")\n";            \
    }                                                                                       \
  } while (0)

#define CHECK_STR(actual, expected)                                                         \
  do {                                                                                      \
    ++g_checks;                                                                             \
    const std::string a_ = (actual);                                                        \
    const std::string e_ = (expected);                                                      \
    if (a_ != e_) {                                                                         \
      ++g_failures;                                                                         \
      std::cerr << "FAIL " << __FILE__ << ":" << __LINE__ << ": " << #actual << " == "      \
                << #expected << " (got \"" << a_ << "\", expected \"" << e_ << "\")\n";     \
    }                                                                                       \
  } while (0)

bool near(float a, float b, float eps = 1e-5f) {
  return std::fabs(a - b) <= eps;
}

bool same_mat4(const Mat4& a, const Mat4& b) {
  for (int r = 0; r < 4; ++r) {
    for (int c = 0; c < 4; ++c) {
      if (!near(a.m[r][c], b.m[r][c])) return false;
    }
  }
  return true;
}

void check_pack_mat4() {
  Mat4 m = mat4_identity();
  m.m[0][1] = 2.0f;
  m.m[1][2] = 3.0f;
  m.m[2][3] = 4.0f;
  m.m[3][0] = 5.0f;
  m.m[0][0] = 6.0f;
  float out[16];
  pack_gnm3d_mat4(m, out);
  // out[col*4 + row] == m.m[row][col]
  CHECK(near(out[0 * 4 + 0], 6.0f));
  CHECK(near(out[1 * 4 + 0], 2.0f));
  CHECK(near(out[2 * 4 + 1], 3.0f));
  CHECK(near(out[3 * 4 + 2], 4.0f));
  CHECK(near(out[0 * 4 + 3], 5.0f));
  CHECK(near(out[1 * 4 + 1], 1.0f));
  CHECK(near(out[2 * 4 + 2], 1.0f));
  CHECK(near(out[3 * 4 + 3], 1.0f));
  CHECK(near(out[0 * 4 + 1], 0.0f));

  // GLSL mat4 * vec4 with column-major storage == mat4_mul_vec4(m, v).
  const Vec4 v{1.5f, -2.0f, 0.25f, 1.0f};
  const Vec4 expected = mat4_mul_vec4(m, v);
  float got[4] = {0, 0, 0, 0};
  for (int col = 0; col < 4; ++col) {
    const float vc = (col == 0) ? v.x : (col == 1) ? v.y : (col == 2) ? v.z : v.w;
    for (int row = 0; row < 4; ++row) {
      got[row] += out[col * 4 + row] * vc;
    }
  }
  CHECK(near(got[0], expected.x));
  CHECK(near(got[1], expected.y));
  CHECK(near(got[2], expected.z));
  CHECK(near(got[3], expected.w));

  // Full mvp packing: projection * model in column-major.
  const Mat4 model = mat4_translate(Vec3{1.0f, 2.0f, 3.0f});
  const Mat4 vp = mat4_mul(mat4_translate(Vec3{-1.0f, 0.5f, 2.0f}), mat4_identity());
  const Mat4 mvp = mat4_mul(vp, model);
  float packed_mvp[16];
  pack_gnm3d_mat4(mvp, packed_mvp);
  float packed_model[16];
  pack_gnm3d_mat4(model, packed_model);
  CHECK(near(packed_model[12], 1.0f));
  CHECK(near(packed_model[13], 2.0f));
  CHECK(near(packed_model[14], 3.0f));
  CHECK(near(packed_model[15], 1.0f));
  // mvp(1,2,3,1) = translate(-1,0.5,2) * translate(1,2,3) = (0, 2.5, 5, 1).
  CHECK(near(packed_mvp[12], 0.0f));
  CHECK(near(packed_mvp[13], 2.5f));
  CHECK(near(packed_mvp[14], 5.0f));
  CHECK(near(packed_mvp[15], 1.0f));
}

void check_pipeline_mapping() {
  // Opaque: no blend, depth test+write, LESS, back-face culled, CCW.
  const Gnm3DPipelineState opaque = gnm3d_pipeline_for(BlendMode::Opaque, false, true, true);
  CHECK(!opaque.blend.enabled);
  CHECK(opaque.depth_test);
  CHECK(opaque.depth_write);
  CHECK(opaque.depth_compare == Gnm3DDepthCompare::Less);
  CHECK(opaque.cull == Gnm3DCullMode::Back);
  CHECK(opaque.frontface_ccw);
  CHECK(!opaque.masked_alpha_test);
  CHECK(opaque.sampler.min_filter == Gnm3DFilterMode::Bilinear);
  CHECK(opaque.sampler.mag_filter == Gnm3DFilterMode::Bilinear);
  CHECK(opaque.sampler.wrap_x == Gnm3DWrapMode::Repeat);
  CHECK(opaque.sampler.wrap_y == Gnm3DWrapMode::Repeat);

  // Masked: opaque + alpha test flag.
  const Gnm3DPipelineState masked = gnm3d_pipeline_for(BlendMode::Masked, false, true, true);
  CHECK(!masked.blend.enabled);
  CHECK(masked.depth_test);
  CHECK(masked.depth_write);
  CHECK(masked.depth_compare == Gnm3DDepthCompare::Less);
  CHECK(masked.masked_alpha_test);
  CHECK(masked.cull == Gnm3DCullMode::Back);

  // Translucent: src.a / 1-src.a on colour, 1 / 1-src.a on alpha, no depth write.
  const Gnm3DPipelineState trans =
      gnm3d_pipeline_for(BlendMode::Translucent, false, true, true);
  CHECK(trans.blend.enabled);
  CHECK(trans.blend.color_func == Gnm3DBlendFunc::Add);
  CHECK(trans.blend.color_src == Gnm3DBlendFactor::SrcAlpha);
  CHECK(trans.blend.color_dst == Gnm3DBlendFactor::OneMinusSrcAlpha);
  CHECK(trans.blend.separate_alpha);
  CHECK(trans.blend.alpha_func == Gnm3DBlendFunc::Add);
  CHECK(trans.blend.alpha_src == Gnm3DBlendFactor::One);
  CHECK(trans.blend.alpha_dst == Gnm3DBlendFactor::OneMinusSrcAlpha);
  CHECK(trans.depth_test);
  CHECK(!trans.depth_write);
  CHECK(trans.depth_compare == Gnm3DDepthCompare::Less);
  CHECK(!trans.masked_alpha_test);

  // Additive: src.a / one on colour, 1 / 1 on alpha, no depth write.
  const Gnm3DPipelineState add = gnm3d_pipeline_for(BlendMode::Additive, false, true, true);
  CHECK(add.blend.enabled);
  CHECK(add.blend.color_src == Gnm3DBlendFactor::SrcAlpha);
  CHECK(add.blend.color_dst == Gnm3DBlendFactor::One);
  CHECK(add.blend.separate_alpha);
  CHECK(add.blend.alpha_src == Gnm3DBlendFactor::One);
  CHECK(add.blend.alpha_dst == Gnm3DBlendFactor::One);
  CHECK(add.depth_test);
  CHECK(!add.depth_write);

  // two_sided / cull_backface=false disable culling.
  CHECK(gnm3d_pipeline_for(BlendMode::Opaque, true, true, true).cull == Gnm3DCullMode::None);
  CHECK(gnm3d_pipeline_for(BlendMode::Opaque, false, false, true).cull == Gnm3DCullMode::None);
  CHECK(gnm3d_pipeline_for(BlendMode::Translucent, true, true, true).cull ==
        Gnm3DCullMode::None);

  // depth_test=false: depth test off, compare ALWAYS, never writes depth.
  const Gnm3DPipelineState nodepth = gnm3d_pipeline_for(BlendMode::Opaque, false, true, false);
  CHECK(!nodepth.depth_test);
  CHECK(!nodepth.depth_write);
  CHECK(nodepth.depth_compare == Gnm3DDepthCompare::Always);
  const Gnm3DPipelineState nodepth_trans =
      gnm3d_pipeline_for(BlendMode::Translucent, false, true, false);
  CHECK(!nodepth_trans.depth_test);
  CHECK(!nodepth_trans.depth_write);
  CHECK(nodepth_trans.depth_compare == Gnm3DDepthCompare::Always);

  // Overlay: straight alpha blend, depth off, no culling, clamp sampler.
  const Gnm3DPipelineState ov = gnm3d_overlay_pipeline();
  CHECK(ov.blend.enabled);
  CHECK(ov.blend.color_src == Gnm3DBlendFactor::SrcAlpha);
  CHECK(ov.blend.color_dst == Gnm3DBlendFactor::OneMinusSrcAlpha);
  CHECK(ov.blend.separate_alpha);
  CHECK(ov.blend.alpha_src == Gnm3DBlendFactor::One);
  CHECK(ov.blend.alpha_dst == Gnm3DBlendFactor::OneMinusSrcAlpha);
  CHECK(!ov.depth_test);
  CHECK(!ov.depth_write);
  CHECK(ov.depth_compare == Gnm3DDepthCompare::Always);
  CHECK(ov.cull == Gnm3DCullMode::None);
  CHECK(!ov.masked_alpha_test);
  CHECK(ov.sampler.min_filter == Gnm3DFilterMode::Bilinear);
  CHECK(ov.sampler.mag_filter == Gnm3DFilterMode::Bilinear);
  CHECK(ov.sampler.wrap_x == Gnm3DWrapMode::ClampLastTexel);
  CHECK(ov.sampler.wrap_y == Gnm3DWrapMode::ClampLastTexel);

  // Diagnostic names.
  CHECK_STR(gnm3d_blend_factor_name(Gnm3DBlendFactor::Zero), "Zero");
  CHECK_STR(gnm3d_blend_factor_name(Gnm3DBlendFactor::One), "One");
  CHECK_STR(gnm3d_blend_factor_name(Gnm3DBlendFactor::SrcAlpha), "SrcAlpha");
  CHECK_STR(gnm3d_blend_factor_name(Gnm3DBlendFactor::OneMinusSrcAlpha), "OneMinusSrcAlpha");
  CHECK_STR(gnm3d_blend_factor_name(static_cast<Gnm3DBlendFactor>(99)), "Unknown");
  CHECK_STR(gnm3d_cull_name(Gnm3DCullMode::None), "None");
  CHECK_STR(gnm3d_cull_name(Gnm3DCullMode::Back), "Back");
  CHECK_STR(gnm3d_cull_name(Gnm3DCullMode::Front), "Front");
  CHECK_STR(gnm3d_cull_name(static_cast<Gnm3DCullMode>(99)), "Unknown");
  CHECK_STR(gnm3d_depth_compare_name(Gnm3DDepthCompare::Never), "Never");
  CHECK_STR(gnm3d_depth_compare_name(Gnm3DDepthCompare::Less), "Less");
  CHECK_STR(gnm3d_depth_compare_name(Gnm3DDepthCompare::Always), "Always");
  CHECK_STR(gnm3d_depth_compare_name(static_cast<Gnm3DDepthCompare>(99)), "Unknown");
  CHECK_EQ(sizeof(Gnm3DConstants), 160);
  CHECK_EQ(sizeof(Gnm3DOverlayVertex), 32);
}

Mesh make_mesh(const std::string& name, std::size_t vertex_count, std::size_t index_count,
               std::size_t primitive_count) {
  Mesh m;
  m.name = name;
  m.source_path = "models/static/" + name + ".glb";
  m.vertices.resize(vertex_count);
  for (std::size_t i = 0; i < vertex_count; ++i) {
    m.vertices[i].pos[0] = static_cast<float>(i);
    m.vertices[i].pos[1] = static_cast<float>(i) * 2.0f;
    m.vertices[i].pos[2] = static_cast<float>(i) * 3.0f;
  }
  m.indices.resize(index_count);
  for (std::size_t i = 0; i < index_count; ++i) {
    m.indices[i] = static_cast<std::uint32_t>(i % 3);
  }
  for (std::size_t p = 0; p < primitive_count; ++p) {
    Primitive prim;
    prim.first_index = static_cast<std::uint32_t>(p * 3);
    prim.index_count = 3;
    prim.vertex_count = 3;
    prim.material_slot = 0;
    m.primitives.push_back(prim);
  }
  MeshMaterial mat;
  mat.name = name + "_mat";
  mat.desc.name = name + "_mat";
  m.materials.push_back(mat);
  return m;
}

Texture make_texture(std::uint32_t w, std::uint32_t h, std::uint8_t seed) {
  Texture t;
  t.width = w;
  t.height = h;
  t.rgba.resize(static_cast<std::size_t>(w) * h * 4);
  for (std::size_t i = 0; i < t.rgba.size(); ++i) {
    t.rgba[i] = static_cast<std::uint8_t>((seed + i) & 0xff);
  }
  return t;
}

Camera make_camera() {
  Camera c;
  c.name = "test_camera";
  c.ue_location_cm = Vec3{0.0f, 0.0f, 160.0f};
  c.ue_rotation_pitch_yaw_roll = Vec3{-10.0f, 0.0f, 0.0f};
  c.hfov_deg = 90.0f;
  c.near_cm = 5.0f;
  c.far_cm = 20000.0f;
  return c;
}

struct PlanFixture {
  Mesh mesh_a;
  Mesh mesh_b;
  Texture tex1;
  Texture tex2;
  Texture ovtex1;
  Texture ovtex2;
  Texture invalid_tex;
  std::vector<ResolvedDraw> draws;
  std::vector<OverlayDraw> overlays;
  Camera camera;
  Gnm3DPlanOptions options;
};

void build_fixture(PlanFixture* f) {
  f->mesh_a = make_mesh("mesh_a", 6, 6, 2);
  f->mesh_b = make_mesh("mesh_b", 3, 3, 1);
  f->tex1 = make_texture(2, 2, 10);
  f->tex2 = make_texture(1, 1, 40);
  f->ovtex1 = make_texture(2, 1, 70);
  f->ovtex2 = make_texture(1, 2, 90);
  f->camera = make_camera();
  f->options = Gnm3DPlanOptions{};
  f->options.width = 320;
  f->options.height = 180;
  f->options.clear_rgba[0] = 0.25f;
  f->options.clear_rgba[1] = 0.5f;
  f->options.clear_rgba[2] = 0.75f;
  f->options.clear_rgba[3] = 1.0f;
  f->options.depth_clear = 0.5f;
  f->options.cull_backface = true;
  f->options.depth_test = true;

  auto add = [&](const Mesh* mesh, std::uint32_t prim, BlendMode blend, const Texture* tex,
                 const std::string& name, const Mat4& model, float sort_depth, bool two_sided,
                 float cutoff, bool has_tint, const Vec4& tint, const std::string& actor) {
    ResolvedDraw d;
    d.mesh = mesh;
    d.primitive_index = prim;
    d.material_slot = -1;
    d.blend = blend;
    d.material.name = name;
    d.material.blend = blend;
    d.material.two_sided = two_sided;
    d.material.alpha_cutoff = cutoff;
    d.material.has_tint = has_tint;
    d.material.tint = tint;
    d.model = model;
    d.texture = tex;
    d.actor_id = actor;
    d.sort_depth = sort_depth;
    f->draws.push_back(d);
  };

  const Vec4 white{1.0f, 1.0f, 1.0f, 1.0f};
  const Vec4 tint{0.5f, 0.25f, 0.125f, 0.75f};
  // 0: opaque, textured, untinted, culled.
  add(&f->mesh_a, 0, BlendMode::Opaque, &f->tex1, "mat_wood",
      mat4_translate(Vec3{1.0f, 2.0f, 3.0f}), 1.0f, false, 0.3333f, false, white, "a0");
  // 1: masked, second primitive of mesh_a, tinted, two_sided=true.
  add(&f->mesh_a, 1, BlendMode::Masked, &f->tex2, "mat_foliage",
      mat4_translate(Vec3{-2.0f, 0.0f, 5.0f}), 2.0f, true, 0.4f, true, tint, "a1");
  // 2: translucent (sort_depth 5).
  add(&f->mesh_b, 0, BlendMode::Translucent, &f->tex1, "mat_glass",
      mat4_translate(Vec3{0.0f, 1.0f, -1.0f}), 5.0f, false, 0.3333f, false, white, "a2");
  // 3: additive, untextured (null texture -> fallback), sort_depth 9.
  add(&f->mesh_a, 0, BlendMode::Additive, nullptr, "mat_glow",
      mat4_translate(Vec3{3.0f, 0.0f, 2.0f}), 9.0f, false, 0.3333f, false, white, "a3");
  // 4: translucent (sort_depth 7) -> must sort before draw 2.
  add(&f->mesh_b, 0, BlendMode::Translucent, &f->tex2, "mat_water",
      mat4_translate(Vec3{-1.0f, -2.0f, 0.5f}), 7.0f, false, 0.3333f, false, white, "a4");
  // 5: invalid (null mesh) -> skipped.
  {
    ResolvedDraw d;
    d.mesh = nullptr;
    d.blend = BlendMode::Opaque;
    d.material.name = "bad_null";
    d.actor_id = "bad0";
    f->draws.push_back(d);
  }
  // 6: invalid (primitive index out of range) -> skipped.
  add(&f->mesh_b, 5, BlendMode::Opaque, &f->tex1, "bad_prim", mat4_identity(), 0.0f, false,
      0.3333f, false, white, "bad1");
  // 7: opaque with an invalid/undecoded texture -> fallback texture 0.
  add(&f->mesh_a, 1, BlendMode::Opaque, &f->invalid_tex, "mat_fallback", mat4_identity(), 0.0f,
      false, 0.3333f, false, white, "a5");

  // Overlays: 2 valid + 4 skipped.
  OverlayDraw ov;
  ov.kind = OverlayDraw::Kind::Flipbook;
  ov.id = "fam_back";
  ov.frame = 3;
  ov.dst_x = 0.25f;
  ov.dst_y = 0.25f;
  ov.dst_w = 0.5f;
  ov.dst_h = 0.5f;
  ov.texture = &f->ovtex1;
  ov.u0 = 0.1f;
  ov.v0 = 0.2f;
  ov.u1 = 0.6f;
  ov.v1 = 0.8f;
  ov.alpha_blend = true;
  f->overlays.push_back(ov);

  OverlayDraw bad = ov;
  bad.id = "null_tex";
  bad.texture = nullptr;
  f->overlays.push_back(bad);

  bad = ov;
  bad.id = "no_blend";
  bad.texture = &f->ovtex2;
  bad.alpha_blend = false;
  f->overlays.push_back(bad);

  bad = ov;
  bad.id = "offscreen_right";
  bad.dst_x = 1.0f;
  bad.dst_w = 0.5f;
  f->overlays.push_back(bad);

  bad = ov;
  bad.id = "offscreen_left";
  bad.dst_x = -0.5f;
  bad.dst_w = 0.25f;
  f->overlays.push_back(bad);

  bad = ov;
  bad.id = "zero_width";
  bad.dst_w = 0.0f;
  f->overlays.push_back(bad);

  OverlayDraw ov2 = ov;
  ov2.kind = OverlayDraw::Kind::CutInFrame;
  ov2.id = "cutin_frame_0";
  ov2.frame = 0;
  ov2.dst_x = 0.0f;
  ov2.dst_y = 0.5f;
  ov2.dst_w = 0.5f;
  ov2.dst_h = 0.5f;
  ov2.texture = &f->ovtex2;
  ov2.u0 = 0.0f;
  ov2.v0 = 0.0f;
  ov2.u1 = 1.0f;
  ov2.v1 = 1.0f;
  ov2.alpha_blend = true;
  f->overlays.push_back(ov2);
}

void check_plan_build(PlanFixture& f) {
  std::string error = "sentinel";
  Gnm3DPlan plan;
  CHECK(build_gnm_scene3d_plan(f.draws, f.overlays, f.camera, f.options, &plan, &error));
  CHECK_STR(error, "sentinel");

  // ---- Frame ----
  CHECK_EQ(plan.frame.width, 320);
  CHECK_EQ(plan.frame.height, 180);
  CHECK(near(plan.frame.clear_rgba[0], 0.25f));
  CHECK(near(plan.frame.clear_rgba[1], 0.5f));
  CHECK(near(plan.frame.clear_rgba[2], 0.75f));
  CHECK(near(plan.frame.clear_rgba[3], 1.0f));
  CHECK(near(plan.frame.depth_clear, 0.5f));
  Camera cam = f.camera;
  cam.build(320.0f / 180.0f);
  CHECK(same_mat4(plan.frame.view, cam.view));
  CHECK(same_mat4(plan.frame.proj, cam.proj));
  CHECK(same_mat4(plan.frame.view_proj, mat4_mul(cam.proj, cam.view)));

  // ---- Ordering: first pass [0,1,7], second pass [3,4,2] ----
  CHECK_EQ(plan.draws.size(), 6u);
  const char* expected_actor[6] = {"a0", "a1", "a5", "a3", "a4", "a2"};
  for (int i = 0; i < 6; ++i) {
    CHECK_STR(plan.draws[static_cast<std::size_t>(i)].actor_id, expected_actor[i]);
  }
  CHECK(!plan.draws[0].second_pass);
  CHECK(!plan.draws[1].second_pass);
  CHECK(!plan.draws[2].second_pass);
  CHECK(plan.draws[3].second_pass);
  CHECK(plan.draws[4].second_pass);
  CHECK(plan.draws[5].second_pass);
  CHECK(plan.draws[0].blend == BlendMode::Opaque);
  CHECK(plan.draws[1].blend == BlendMode::Masked);
  CHECK(plan.draws[2].blend == BlendMode::Opaque);
  CHECK(plan.draws[3].blend == BlendMode::Additive);
  CHECK(plan.draws[4].blend == BlendMode::Translucent);
  CHECK(plan.draws[5].blend == BlendMode::Translucent);

  // ---- Draw fields ----
  const Gnm3DDrawItem& d0 = plan.draws[0];
  CHECK_EQ(d0.mesh_id, 0);
  CHECK_EQ(d0.texture_id, 1);
  CHECK_EQ(d0.primitive_index, 0);
  CHECK_EQ(d0.index_offset, 0);
  CHECK_EQ(d0.index_count, 3);
  CHECK_EQ(d0.vertex_count, 3);
  CHECK_STR(d0.material_name, "mat_wood");
  CHECK(!d0.pipeline.blend.enabled);
  CHECK(d0.pipeline.depth_test);
  CHECK(d0.pipeline.depth_write);
  CHECK(d0.pipeline.depth_compare == Gnm3DDepthCompare::Less);
  CHECK(d0.pipeline.cull == Gnm3DCullMode::Back);
  CHECK(!d0.pipeline.masked_alpha_test);

  const Gnm3DDrawItem& d1 = plan.draws[1];
  CHECK_EQ(d1.mesh_id, 0);
  CHECK_EQ(d1.texture_id, 2);
  CHECK_EQ(d1.primitive_index, 1);
  CHECK_EQ(d1.index_offset, 3);
  CHECK_EQ(d1.index_count, 3);
  CHECK(d1.pipeline.masked_alpha_test);
  CHECK(d1.pipeline.cull == Gnm3DCullMode::None);  // two_sided
  CHECK(!d1.pipeline.blend.enabled);
  CHECK(near(d1.constants.tint[0], 0.5f));
  CHECK(near(d1.constants.tint[1], 0.25f));
  CHECK(near(d1.constants.tint[2], 0.125f));
  CHECK(near(d1.constants.tint[3], 0.75f));
  CHECK(near(d1.constants.params[0], 0.4f));
  CHECK(near(d1.constants.params[1], 1.0f));
  CHECK(near(d1.constants.params[2], 0.0f));
  CHECK(near(d1.constants.params[3], 0.0f));

  const Gnm3DDrawItem& d3 = plan.draws[3];  // additive, fallback texture
  CHECK_EQ(d3.mesh_id, 0);
  CHECK_EQ(d3.texture_id, kGnm3DFallbackTextureId);
  CHECK(d3.pipeline.blend.enabled);
  CHECK(d3.pipeline.blend.color_src == Gnm3DBlendFactor::SrcAlpha);
  CHECK(d3.pipeline.blend.color_dst == Gnm3DBlendFactor::One);
  CHECK(d3.pipeline.blend.separate_alpha);
  CHECK(d3.pipeline.blend.alpha_src == Gnm3DBlendFactor::One);
  CHECK(d3.pipeline.blend.alpha_dst == Gnm3DBlendFactor::One);
  CHECK(!d3.pipeline.depth_write);
  CHECK(d3.pipeline.depth_test);
  CHECK(d3.pipeline.cull == Gnm3DCullMode::Back);

  const Gnm3DDrawItem& d4 = plan.draws[4];  // translucent from mesh_b
  CHECK_EQ(d4.mesh_id, 1);
  CHECK_EQ(d4.texture_id, 2);
  CHECK_EQ(d4.index_offset, 0);
  CHECK_EQ(d4.index_count, 3);
  CHECK(d4.pipeline.blend.enabled);
  CHECK(d4.pipeline.blend.color_src == Gnm3DBlendFactor::SrcAlpha);
  CHECK(d4.pipeline.blend.color_dst == Gnm3DBlendFactor::OneMinusSrcAlpha);
  CHECK(d4.pipeline.blend.separate_alpha);
  CHECK(d4.pipeline.blend.alpha_src == Gnm3DBlendFactor::One);
  CHECK(d4.pipeline.blend.alpha_dst == Gnm3DBlendFactor::OneMinusSrcAlpha);
  CHECK(!d4.pipeline.depth_write);
  CHECK(!d4.pipeline.masked_alpha_test);

  const Gnm3DDrawItem& d5 = plan.draws[5];  // translucent a2 from mesh_b
  CHECK_EQ(d5.mesh_id, 1);
  CHECK_EQ(d5.texture_id, 1);
  CHECK_EQ(d5.index_offset, 0);
  CHECK_EQ(d5.primitive_index, 0);

  const Gnm3DDrawItem& d2 = plan.draws[2];  // opaque fallback (invalid texture)
  CHECK_EQ(d2.texture_id, kGnm3DFallbackTextureId);
  CHECK(near(d2.constants.tint[0], 1.0f));
  CHECK(near(d2.constants.tint[1], 1.0f));
  CHECK(near(d2.constants.tint[2], 1.0f));
  CHECK(near(d2.constants.tint[3], 1.0f));
  CHECK(near(d2.constants.params[0], 0.3333f));
  CHECK(near(d2.constants.params[1], 0.0f));
  CHECK_EQ(d2.index_offset, 3);

  // ---- Constants: column-major (proj * view) * model and model ----
  const Mat4 vp = mat4_mul(cam.proj, cam.view);
  const Mat4 model0 = mat4_translate(Vec3{1.0f, 2.0f, 3.0f});
  float exp_mvp[16];
  float exp_model[16];
  pack_gnm3d_mat4(mat4_mul(vp, model0), exp_mvp);
  pack_gnm3d_mat4(model0, exp_model);
  for (int i = 0; i < 16; ++i) {
    CHECK(near(d0.constants.mvp[i], exp_mvp[i]));
    CHECK(near(d0.constants.model[i], exp_model[i]));
  }
  const Mat4 model4 = mat4_translate(Vec3{-1.0f, -2.0f, 0.5f});
  pack_gnm3d_mat4(mat4_mul(vp, model4), exp_mvp);
  pack_gnm3d_mat4(model4, exp_model);
  for (int i = 0; i < 16; ++i) {
    CHECK(near(plan.draws[4].constants.mvp[i], exp_mvp[i]));
    CHECK(near(plan.draws[4].constants.model[i], exp_model[i]));
  }

  // ---- Meshes ----
  CHECK_EQ(plan.meshes.size(), 2u);
  CHECK_EQ(plan.meshes[0].id, 0);
  CHECK(plan.meshes[0].mesh == &f.mesh_a);
  CHECK_EQ(plan.meshes[0].vertex_count, 6);
  CHECK_EQ(plan.meshes[0].index_count, 6);
  CHECK_EQ(plan.meshes[0].vertex_stride, 64);
  CHECK_EQ(plan.meshes[0].vertex_bytes, 6u * 64u);
  CHECK_EQ(plan.meshes[0].index_bytes, 6u * 4u);
  CHECK(plan.meshes[0].vertices == f.mesh_a.vertices.data());
  CHECK(plan.meshes[0].indices == f.mesh_a.indices.data());
  CHECK_EQ(plan.meshes[1].id, 1);
  CHECK(plan.meshes[1].mesh == &f.mesh_b);
  CHECK_EQ(plan.meshes[1].vertex_count, 3);
  CHECK_EQ(plan.meshes[1].index_count, 3);
  CHECK_EQ(plan.meshes[1].vertex_bytes, 3u * 64u);
  CHECK_EQ(plan.meshes[1].index_bytes, 3u * 4u);

  // ---- Textures (id 0 fallback, then mesh textures, then overlay textures) ----
  CHECK_EQ(plan.textures.size(), 5u);
  const Gnm3DTextureResource& fb = plan.textures[0];
  CHECK_EQ(fb.id, 0);
  CHECK(fb.fallback_white);
  CHECK(!fb.overlay);
  CHECK(fb.texture == nullptr);
  CHECK_EQ(fb.width, 1);
  CHECK_EQ(fb.height, 1);
  CHECK_EQ(fb.bytes, 4);
  CHECK_STR(fb.label, "fallback-white");
  CHECK(plan.textures[1].texture == &f.tex1);
  CHECK_EQ(plan.textures[1].width, 2);
  CHECK_EQ(plan.textures[1].height, 2);
  CHECK_EQ(plan.textures[1].bytes, 16);
  CHECK(!plan.textures[1].overlay);
  CHECK(!plan.textures[1].fallback_white);
  CHECK_STR(plan.textures[1].label, "mat_wood");
  CHECK(plan.textures[2].texture == &f.tex2);
  CHECK_EQ(plan.textures[2].bytes, 4);
  CHECK_STR(plan.textures[2].label, "mat_foliage");
  CHECK(plan.textures[3].texture == &f.ovtex1);
  CHECK(plan.textures[3].overlay);
  CHECK_EQ(plan.textures[3].bytes, 8);
  CHECK_STR(plan.textures[3].label, "overlay:fam_back");
  CHECK(plan.textures[4].texture == &f.ovtex2);
  CHECK(plan.textures[4].overlay);
  CHECK_EQ(plan.textures[4].bytes, 8);
  CHECK_STR(plan.textures[4].label, "overlay:cutin_frame_0");

  // ---- Overlays ----
  CHECK_EQ(plan.overlays.size(), 2u);
  const Gnm3DOverlayItem& o0 = plan.overlays[0];
  CHECK_EQ(o0.texture_id, 3);
  CHECK_STR(o0.id, "fam_back");
  CHECK(o0.alpha_blend);
  CHECK(near(o0.vertices[0].x, -0.5f));
  CHECK(near(o0.vertices[0].y, -0.5f));
  CHECK(near(o0.vertices[0].u, 0.1f));
  CHECK(near(o0.vertices[0].v, 0.2f));
  CHECK(near(o0.vertices[1].x, 0.5f));
  CHECK(near(o0.vertices[1].y, -0.5f));
  CHECK(near(o0.vertices[1].u, 0.6f));
  CHECK(near(o0.vertices[1].v, 0.2f));
  CHECK(near(o0.vertices[2].x, -0.5f));
  CHECK(near(o0.vertices[2].y, 0.5f));
  CHECK(near(o0.vertices[2].u, 0.1f));
  CHECK(near(o0.vertices[2].v, 0.8f));
  // Triangle order: tl, tr, bl / tr, br, bl.
  CHECK(near(o0.vertices[3].x, 0.5f));
  CHECK(near(o0.vertices[3].y, -0.5f));
  CHECK(near(o0.vertices[4].x, 0.5f));
  CHECK(near(o0.vertices[4].y, 0.5f));
  CHECK(near(o0.vertices[4].u, 0.6f));
  CHECK(near(o0.vertices[4].v, 0.8f));
  CHECK(near(o0.vertices[5].x, -0.5f));
  CHECK(near(o0.vertices[5].y, 0.5f));
  for (int i = 0; i < 6; ++i) {
    CHECK(near(o0.vertices[i].r, 1.0f));
    CHECK(near(o0.vertices[i].g, 1.0f));
    CHECK(near(o0.vertices[i].b, 1.0f));
    CHECK(near(o0.vertices[i].a, 1.0f));
  }
  const Gnm3DOverlayItem& o1 = plan.overlays[1];
  CHECK_EQ(o1.texture_id, 4);
  CHECK_STR(o1.id, "cutin_frame_0");
  CHECK(near(o1.vertices[0].x, -1.0f));
  CHECK(near(o1.vertices[0].y, 0.0f));
  CHECK(near(o1.vertices[4].x, 0.0f));
  CHECK(near(o1.vertices[4].y, 1.0f));
  CHECK(near(o1.vertices[0].u, 0.0f));
  CHECK(near(o1.vertices[4].v, 1.0f));

  // ---- Stats ----
  const Gnm3DPlanStats& s = plan.stats;
  CHECK_EQ(s.draws, 6);
  CHECK_EQ(s.draws_opaque, 2);
  CHECK_EQ(s.draws_masked, 1);
  CHECK_EQ(s.draws_translucent, 2);
  CHECK_EQ(s.draws_additive, 1);
  CHECK_EQ(s.first_pass_draws, 3);
  CHECK_EQ(s.second_pass_draws, 3);
  CHECK_EQ(s.overlay_draws, 2);
  CHECK_EQ(s.instances_skipped, 2);
  CHECK_EQ(s.unique_meshes, 2);
  CHECK_EQ(s.unique_textures, 4);
  CHECK_EQ(s.fallback_texture_draws, 2);
  CHECK_EQ(s.draws_with_depth_write, 3);
  CHECK_EQ(s.draws_with_blend, 3);
  CHECK_EQ(s.draws_culled_back, 5);
  CHECK_EQ(s.draws_two_sided, 1);
  CHECK_EQ(s.triangles, 6);
  CHECK_EQ(s.vertices_referenced, 18);
  CHECK_EQ(s.index_bytes_drawn, 72);
  CHECK_EQ(s.mesh_vertex_bytes, 9u * 64u);
  CHECK_EQ(s.mesh_index_bytes, 9u * 4u);
  CHECK_EQ(s.texture_bytes, 16 + 4 + 8 + 8);
  CHECK_EQ(s.fallback_texture_bytes, 4);
  CHECK_EQ(s.logical_gpu_bytes, 9u * 64u + 9u * 4u + 16 + 4 + 8 + 8 + 4);
  CHECK_EQ(s.constants_bytes_per_draw, 160);
  CHECK_EQ(s.constants_bytes_total, 6u * 160u);
  CHECK_EQ(s.descriptor_bytes_total, 6u * (0x10u + 0x40u) + 2u * 0x30u);
}

void check_plan_errors_and_edges() {
  PlanFixture f;
  build_fixture(&f);
  Gnm3DPlan plan;
  std::string error;

  CHECK(!build_gnm_scene3d_plan(f.draws, f.overlays, f.camera, f.options, nullptr, &error));
  CHECK(error.find("null output") != std::string::npos);

  Gnm3DPlanOptions zero = f.options;
  zero.width = 0;
  error.clear();
  CHECK(!build_gnm_scene3d_plan(f.draws, f.overlays, f.camera, zero, &plan, &error));
  CHECK(error.find("zero viewport") != std::string::npos);
  zero = f.options;
  zero.height = 0;
  error.clear();
  CHECK(!build_gnm_scene3d_plan(f.draws, f.overlays, f.camera, zero, &plan, &error));
  CHECK(error.find("zero viewport") != std::string::npos);

  // cull_backface=false and depth_test=false propagate to every draw.
  Gnm3DPlanOptions opts = f.options;
  opts.cull_backface = false;
  opts.depth_test = false;
  CHECK(build_gnm_scene3d_plan(f.draws, {}, f.camera, opts, &plan, &error));
  CHECK_EQ(plan.stats.draws, 6u);
  CHECK_EQ(plan.stats.overlay_draws, 0u);
  CHECK_EQ(plan.stats.draws_culled_back, 0);
  CHECK_EQ(plan.stats.draws_two_sided, 6);
  CHECK_EQ(plan.stats.draws_with_depth_write, 0);
  for (const Gnm3DDrawItem& d : plan.draws) {
    CHECK(!d.pipeline.depth_test);
    CHECK(!d.pipeline.depth_write);
    CHECK(d.pipeline.depth_compare == Gnm3DDepthCompare::Always);
    CHECK(d.pipeline.cull == Gnm3DCullMode::None);
  }
  // Without overlays no overlay textures are interned.
  CHECK_EQ(plan.textures.size(), 3u);
  CHECK_EQ(plan.stats.texture_bytes, 16 + 4);

  // Primitive with vertex_count == 0 falls back to the mesh vertex count.
  Mesh m = make_mesh("mesh_c", 4, 3, 1);
  m.primitives[0].vertex_count = 0;
  ResolvedDraw d;
  d.mesh = &m;
  d.primitive_index = 0;
  d.blend = BlendMode::Opaque;
  d.material.name = "mat_c";
  d.model = mat4_identity();
  d.actor_id = "c0";
  CHECK(build_gnm_scene3d_plan({d}, {}, f.camera, f.options, &plan, &error));
  CHECK_EQ(plan.draws.size(), 1u);
  CHECK_EQ(plan.draws[0].vertex_count, 4);
  CHECK_EQ(plan.draws[0].texture_id, 0);
  CHECK_EQ(plan.stats.fallback_texture_draws, 1);
  CHECK_EQ(plan.textures.size(), 1u);

  // Primitive whose index range exceeds the mesh index buffer is skipped.
  Primitive bad;
  bad.first_index = 2;
  bad.index_count = 3;
  bad.vertex_count = 3;
  m.primitives.push_back(bad);
  d.primitive_index = 1;
  CHECK(build_gnm_scene3d_plan({d}, {}, f.camera, f.options, &plan, &error));
  CHECK_EQ(plan.draws.size(), 0u);
  CHECK_EQ(plan.stats.instances_skipped, 1);

  // Zero-index primitive is skipped too.
  Primitive empty;
  empty.first_index = 0;
  empty.index_count = 0;
  empty.vertex_count = 3;
  m.primitives.push_back(empty);
  d.primitive_index = 2;
  CHECK(build_gnm_scene3d_plan({d}, {}, f.camera, f.options, &plan, &error));
  CHECK_EQ(plan.draws.size(), 0u);
  CHECK_EQ(plan.stats.instances_skipped, 1);
}

// ---------------------------------------------------------------------------
// Recording fake sink
// ---------------------------------------------------------------------------
class FakeSink final : public GnmScene3DSink {
 public:
  struct DrawCall {
    std::uint32_t mesh_id = 0;
    std::uint32_t texture_id = 0;
    std::uint32_t index_offset = 0;
    std::uint32_t index_count = 0;
  };

  std::vector<std::string> log;
  Gnm3DFrame frame{};
  std::string begin_error_sentinel = "begin sentinel";
  std::vector<std::uint32_t> mesh_ids;
  std::vector<std::uint32_t> texture_ids;
  std::vector<DrawCall> draws;
  std::vector<Gnm3DConstants> draw_constants;
  std::vector<std::string> overlay_ids;
  std::vector<std::uint32_t> overlay_texture_ids;
  std::vector<Gnm3DOverlayVertex> overlay_vertices;
  int end_calls = 0;

  // Failure injection: when fail_at == method name, the method returns false
  // and writes fail_message (unless empty_error is set, leaving *error as-is).
  std::string fail_at;
  std::string fail_message = "boom";
  bool empty_error = false;

  bool inject(const std::string& method, std::string* error, const std::string& tag) {
    log.push_back(tag);
    if (fail_at != method) return true;
    if (!empty_error && error != nullptr) *error = fail_message;
    return false;
  }

  bool begin_frame(const Gnm3DFrame& f, std::string* error) override {
    frame = f;
    return inject("begin_frame", error, "begin_frame");
  }
  bool ensure_mesh(const Gnm3DMeshResource& mesh, std::string* error) override {
    mesh_ids.push_back(mesh.id);
    return inject("ensure_mesh", error, "ensure_mesh:" + std::to_string(mesh.id));
  }
  bool ensure_texture(const Gnm3DTextureResource& texture, std::string* error) override {
    texture_ids.push_back(texture.id);
    return inject("ensure_texture", error, "ensure_texture:" + std::to_string(texture.id));
  }
  bool draw_indexed(const Gnm3DDrawItem& draw, std::string* error) override {
    DrawCall c;
    c.mesh_id = draw.mesh_id;
    c.texture_id = draw.texture_id;
    c.index_offset = draw.index_offset;
    c.index_count = draw.index_count;
    draws.push_back(c);
    draw_constants.push_back(draw.constants);
    return inject("draw_indexed", error,
                  "draw_indexed:" + std::to_string(draw.mesh_id) + ":" +
                      std::to_string(draw.texture_id) + ":" +
                      std::to_string(draw.index_offset) + ":" +
                      std::to_string(draw.index_count));
  }
  bool draw_overlay(const Gnm3DOverlayItem& overlay, std::string* error) override {
    overlay_ids.push_back(overlay.id);
    overlay_texture_ids.push_back(overlay.texture_id);
    for (int i = 0; i < 6; ++i) overlay_vertices.push_back(overlay.vertices[i]);
    return inject("draw_overlay", error, "draw_overlay:" + overlay.id);
  }
  bool end_frame(std::string* error) override {
    ++end_calls;
    return inject("end_frame", error, "end_frame");
  }
};

void check_execute(PlanFixture& f) {
  Gnm3DPlan plan;
  std::string error;
  CHECK(build_gnm_scene3d_plan(f.draws, f.overlays, f.camera, f.options, &plan, &error));

  // ---- Happy path: exact stage order, fallback texture skipped ----
  FakeSink sink;
  error = "sentinel";
  CHECK(execute_gnm_scene3d_plan(sink, plan, &error));
  CHECK_STR(error, "sentinel");
  std::vector<std::string> expected_log = {
      "begin_frame", "ensure_mesh:0", "ensure_mesh:1", "ensure_texture:1", "ensure_texture:2",
      "ensure_texture:3", "ensure_texture:4", "draw_indexed:0:1:0:3", "draw_indexed:0:2:3:3",
      "draw_indexed:0:0:3:3", "draw_indexed:0:0:0:3", "draw_indexed:1:2:0:3",
      "draw_indexed:1:1:0:3", "draw_overlay:fam_back", "draw_overlay:cutin_frame_0",
      "end_frame"};
  CHECK_EQ(sink.log.size(), expected_log.size());
  for (std::size_t i = 0; i < expected_log.size() && i < sink.log.size(); ++i) {
    if (sink.log[i] != expected_log[i]) {
      std::cerr << "  log[" << i << "] got \"" << sink.log[i] << "\" expected \""
                << expected_log[i] << "\"\n";
    }
    CHECK_STR(sink.log[i], expected_log[i]);
  }
  CHECK_EQ(sink.mesh_ids.size(), 2u);
  CHECK_EQ(sink.texture_ids.size(), 4u);
  for (std::uint32_t id : sink.texture_ids) {
    CHECK(id != kGnm3DFallbackTextureId);
  }
  CHECK_EQ(sink.frame.width, 320u);
  CHECK_EQ(sink.frame.height, 180u);
  CHECK(near(sink.frame.clear_rgba[1], 0.5f));
  CHECK(near(sink.frame.depth_clear, 0.5f));
  CHECK_EQ(sink.draws.size(), 6u);
  CHECK_EQ(sink.draw_constants.size(), 6u);
  for (std::size_t i = 0; i < sink.draws.size() && i < plan.draws.size(); ++i) {
    CHECK_EQ(sink.draws[i].mesh_id, plan.draws[i].mesh_id);
    CHECK_EQ(sink.draws[i].texture_id, plan.draws[i].texture_id);
    CHECK_EQ(sink.draws[i].index_offset, plan.draws[i].index_offset);
    CHECK_EQ(sink.draws[i].index_count, plan.draws[i].index_count);
    CHECK(std::memcmp(&sink.draw_constants[i], &plan.draws[i].constants,
                      sizeof(Gnm3DConstants)) == 0);
  }
  CHECK_EQ(sink.overlay_ids.size(), 2u);
  CHECK_STR(sink.overlay_ids[0], "fam_back");
  CHECK_STR(sink.overlay_ids[1], "cutin_frame_0");
  CHECK_EQ(sink.overlay_texture_ids[0], 3u);
  CHECK_EQ(sink.overlay_texture_ids[1], 4u);
  CHECK_EQ(sink.overlay_vertices.size(), 12u);
  CHECK(near(sink.overlay_vertices[0].x, -0.5f));
  CHECK(near(sink.overlay_vertices[6].x, -1.0f));
  CHECK_EQ(sink.end_calls, 1);

  // ---- Fallback-only plan never calls ensure_texture ----
  {
    Gnm3DPlan fb_plan;
    CHECK(build_gnm_scene3d_plan({f.draws[3]}, {}, f.camera, f.options, &fb_plan, &error));
    CHECK_EQ(fb_plan.draws.size(), 1u);
    CHECK_EQ(fb_plan.textures.size(), 1u);
    FakeSink fb_sink;
    CHECK(execute_gnm_scene3d_plan(fb_sink, fb_plan, &error));
    CHECK_EQ(fb_sink.texture_ids.size(), 0u);
    CHECK_EQ(fb_sink.draws.size(), 1u);
    CHECK_EQ(fb_sink.draws[0].texture_id, 0u);
  }

  // ---- Failure injection prefixes + stop at first failure ----
  struct FailCase {
    const char* method;
    const char* expected_error;
    std::size_t expected_log_size;
  };
  const FailCase cases[] = {
      {"begin_frame", "begin_frame: boom", 1},
      {"ensure_mesh", "ensure_mesh: mesh 0: boom", 2},
      {"ensure_texture", "ensure_texture: texture 1: boom", 4},
      {"draw_indexed", "draw_indexed: draw 0: boom", 8},
      {"draw_overlay", "draw_overlay: overlay 0: boom", 14},
      {"end_frame", "end_frame: boom", 16},
  };
  for (const FailCase& c : cases) {
    FakeSink fs;
    fs.fail_at = c.method;
    std::string err = "sentinel";
    CHECK(!execute_gnm_scene3d_plan(fs, plan, &err));
    CHECK_STR(err, c.expected_error);
    CHECK_EQ(fs.log.size(), c.expected_log_size);
    CHECK_STR(fs.log.back(), [&]() {
      std::string tag(c.method);
      if (std::string(c.method) == "ensure_mesh") tag += ":0";
      else if (std::string(c.method) == "ensure_texture") tag += ":1";
      else if (std::string(c.method) == "draw_indexed") tag += ":0:1:0:3";
      else if (std::string(c.method) == "draw_overlay") tag += ":fam_back";
      return tag;
    }());
    if (std::string(c.method) == "end_frame") {
      CHECK_EQ(fs.end_calls, 1);
    } else {
      CHECK_EQ(fs.end_calls, 0);
    }
  }

  // Empty sink error message -> "sink failed" fallback, input error untouched.
  {
    FakeSink fs;
    fs.fail_at = "draw_indexed";
    fs.empty_error = true;
    std::string err = "keep";
    CHECK(!execute_gnm_scene3d_plan(fs, plan, &err));
    CHECK_STR(err, "draw_indexed: draw 0: sink failed");
  }
  // Null error pointer is accepted on both success and failure.
  {
    FakeSink fs;
    CHECK(execute_gnm_scene3d_plan(fs, plan, nullptr));
    FakeSink fs2;
    fs2.fail_at = "end_frame";
    CHECK(!execute_gnm_scene3d_plan(fs2, plan, nullptr));
  }
}

void check_camera_orientation() {
  // Regression: after the P (y<->z) swap the camera local up is +Y, not +Z.
  // A yaw -90 camera must stay upright: forward -Z, up +Y, right +X, so a point
  // above+in front of the camera projects to +Y NDC and a point to world +X
  // projects to +X NDC.
  Camera c;
  c.ue_location_cm = Vec3{0.0f, 0.0f, 229.0f};
  c.ue_rotation_pitch_yaw_roll = Vec3{0.0f, -90.0f, 0.0f};
  c.hfov_deg = 90.0f;
  c.near_cm = 5.0f;
  c.far_cm = 20000.0f;
  c.build(16.0f / 9.0f);
  CHECK(near(c.forward.x, 0.0f));
  CHECK(near(c.forward.y, 0.0f));
  CHECK(near(c.forward.z, -1.0f));
  CHECK(near(c.up.x, 0.0f));
  CHECK(near(c.up.y, 1.0f));
  CHECK(near(c.up.z, 0.0f));
  const Mat4 vp = c.view_proj();
  // Camera at render (0, 2.29, 0) looking -Z: point 2m ahead and 1m above the
  // eye is at world (0, 3.29, -2) -> +Y NDC, centre X.
  Vec4 clip = mat4_mul_vec4(vp, Vec4{0.0f, 3.29f, -2.0f, 1.0f});
  CHECK(clip.w > 0.0f);
  CHECK(clip.y / clip.w > 0.5f);
  CHECK(near(clip.x / clip.w, 0.0f));
  // 1m to the right (world +X), 2m ahead -> +X NDC.
  clip = mat4_mul_vec4(vp, Vec4{1.0f, 2.29f, -2.0f, 1.0f});
  CHECK(clip.w > 0.0f);
  CHECK(clip.x / clip.w > 0.0f);
}

void check_flipbook_keyframes() {
  // x09 manifest: playback frames map onto unique frame slots through
  // keyframes[]; 65 of 74 flipbooks repeat slots (held drawings).
  Flipbook fb;
  fb.frame_count = 6;
  fb.loop = true;
  fb.frames.resize(3);
  for (int i = 0; i < 3; ++i) fb.frames[static_cast<std::size_t>(i)].slot = i;
  fb.keyframes = {0, 0, 1, 2, 2, 1};
  int pf = -1, fi = -1;
  CHECK(resolve_flipbook_frame(fb, 0, &pf, &fi));
  CHECK_EQ(pf, 0);
  CHECK_EQ(fi, 0);
  CHECK(resolve_flipbook_frame(fb, 1, &pf, &fi));
  CHECK_EQ(pf, 1);
  CHECK_EQ(fi, 0);
  CHECK(resolve_flipbook_frame(fb, 2, &pf, &fi));
  CHECK_EQ(pf, 2);
  CHECK_EQ(fi, 1);
  CHECK(resolve_flipbook_frame(fb, 5, &pf, &fi));
  CHECK_EQ(pf, 5);
  CHECK_EQ(fi, 1);
  CHECK(resolve_flipbook_frame(fb, 8, &pf, &fi));
  CHECK_EQ(pf, 2);
  CHECK_EQ(fi, 1);
  CHECK(resolve_flipbook_frame(fb, -4, &pf, &fi));
  CHECK_EQ(pf, 0);
  CHECK_EQ(fi, 0);
  fb.loop = false;
  CHECK(resolve_flipbook_frame(fb, 9, &pf, &fi));
  CHECK_EQ(pf, 5);
  CHECK_EQ(fi, 1);
  // No keyframe table -> identity mapping over unique frames.
  Flipbook idfb;
  idfb.frames.resize(2);
  idfb.frames[0].slot = 0;
  idfb.frames[1].slot = 1;
  idfb.loop = true;
  CHECK(resolve_flipbook_frame(idfb, 1, &pf, &fi));
  CHECK_EQ(pf, 1);
  CHECK_EQ(fi, 1);
  CHECK(resolve_flipbook_frame(idfb, 3, &pf, &fi));
  CHECK_EQ(pf, 1);
  CHECK_EQ(fi, 1);
  // Missing frame record for a slot falls back to the slot index.
  Flipbook partial;
  partial.frames.resize(2);
  partial.frames[0].slot = 0;
  partial.frames[1].slot = 0;
  partial.keyframes = {0, 1};
  CHECK(resolve_flipbook_frame(partial, 1, &pf, &fi));
  CHECK_EQ(fi, 1);
  Flipbook empty;
  CHECK(!resolve_flipbook_frame(empty, 0, &pf, &fi));
  // Real Fam standby layout: 6 playback frames from 3 dibujos held twice.
  Flipbook fam;
  fam.loop = true;
  fam.frames.resize(3);
  for (int i = 0; i < 3; ++i) fam.frames[static_cast<std::size_t>(i)].slot = i;
  fam.keyframes = {0, 0, 1, 1, 2, 2};
  const int expect[6] = {0, 0, 1, 1, 2, 2};
  for (int f = 0; f < 6; ++f) {
    CHECK(resolve_flipbook_frame(fam, f, &pf, &fi));
    CHECK_EQ(pf, f);
    CHECK_EQ(fi, expect[f]);
  }
}

}  // namespace

int main() {
  check_pack_mat4();
  check_pipeline_mapping();
  check_camera_orientation();
  check_flipbook_keyframes();

  PlanFixture f;
  build_fixture(&f);
  check_plan_build(f);
  check_plan_errors_and_edges();
  check_execute(f);

  std::cout << "gnm_scene3d tests: " << g_checks << " checks, " << g_failures << " failures\n";
  return g_failures == 0 ? 0 : 1;
}
