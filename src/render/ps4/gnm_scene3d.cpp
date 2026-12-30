// Host-testable PS4 GNM 3D scene plan + emission layer (task p23).
//
// This translation unit deliberately has no OpenGNM/OpenOrbis dependency: it
// turns the shared ResolvedDraw/OverlayDraw list into a deterministic GNM
// render plan (pipeline state, constant blocks, unique mesh/texture uploads,
// memory/draw counters) and drives a GnmScene3DSink. The real PS4 sink lives
// in gnm_scene3d_ps4.cpp; host tests use a recording fake.
#include "render/ps4/gnm_scene3d.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <unordered_map>
#include <utility>

namespace dg::render::scene3d {
namespace {

constexpr std::uint64_t kFallbackTextureBytes = 4;  // 1x1 RGBA8 white
constexpr std::uint64_t kVsConstDescBytes = 0x10;   // { GnmBuffer } at VS slot 6
constexpr std::uint64_t kPs3DDescBytes = 0x40;      // T# + S# + const buffer at PS slot 0
constexpr std::uint64_t kPsOverlayDescBytes = 0x30; // T# + S# at PS slot 0

const MaterialDesc& resolved_material(const ResolvedDraw& draw) {
  if (draw.material.name.empty() && draw.mesh != nullptr && draw.material_slot >= 0 &&
      static_cast<std::size_t>(draw.material_slot) < draw.mesh->materials.size()) {
    return draw.mesh->materials[static_cast<std::size_t>(draw.material_slot)].desc;
  }
  return draw.material;
}

bool overlay_visible(const OverlayDraw& ov, std::uint32_t width, std::uint32_t height) {
  if (ov.texture == nullptr || !ov.texture->valid() || !ov.alpha_blend) {
    return false;
  }
  if (width == 0 || height == 0) {
    return false;
  }
  const float W = static_cast<float>(width);
  const float H = static_cast<float>(height);
  const float x0 = ov.dst_x * W;
  const float y0 = ov.dst_y * H;
  const float x1 = (ov.dst_x + ov.dst_w) * W;
  const float y1 = (ov.dst_y + ov.dst_h) * H;
  if (!(x1 > x0) || !(y1 > y0)) {
    return false;
  }
  const int px0 = std::max(0, static_cast<int>(std::floor(x0)));
  const int py0 = std::max(0, static_cast<int>(std::floor(y0)));
  const int px1 = std::min(static_cast<int>(width) - 1,
                           static_cast<int>(std::ceil(x1)) - 1);
  const int py1 = std::min(static_cast<int>(height) - 1,
                           static_cast<int>(std::ceil(y1)) - 1);
  return px0 <= px1 && py0 <= py1;
}

}  // namespace

void pack_gnm3d_mat4(const Mat4& m, float out[16]) {
  for (int col = 0; col < 4; ++col) {
    for (int row = 0; row < 4; ++row) {
      out[col * 4 + row] = m.m[row][col];
    }
  }
}

Gnm3DPipelineState gnm3d_pipeline_for(BlendMode blend, bool two_sided,
                                      bool cull_backface, bool depth_test) {
  Gnm3DPipelineState p;
  p.depth_test = depth_test;
  p.depth_compare = depth_test ? Gnm3DDepthCompare::Less : Gnm3DDepthCompare::Always;
  p.cull = (!cull_backface || two_sided) ? Gnm3DCullMode::None : Gnm3DCullMode::Back;
  p.frontface_ccw = true;
  p.depth_write = depth_test && (blend == BlendMode::Opaque || blend == BlendMode::Masked);
  p.masked_alpha_test = blend == BlendMode::Masked;
  p.sampler = Gnm3DSamplerState{};
  p.sampler.min_filter = Gnm3DFilterMode::Bilinear;
  p.sampler.mag_filter = Gnm3DFilterMode::Bilinear;
  p.sampler.wrap_x = Gnm3DWrapMode::Repeat;
  p.sampler.wrap_y = Gnm3DWrapMode::Repeat;

  p.blend = Gnm3DBlendState{};
  p.blend.color_func = Gnm3DBlendFunc::Add;
  p.blend.alpha_func = Gnm3DBlendFunc::Add;
  switch (blend) {
    case BlendMode::Opaque:
      p.blend.enabled = false;
      p.blend.color_src = Gnm3DBlendFactor::One;
      p.blend.color_dst = Gnm3DBlendFactor::Zero;
      p.blend.separate_alpha = false;
      p.blend.alpha_src = Gnm3DBlendFactor::One;
      p.blend.alpha_dst = Gnm3DBlendFactor::Zero;
      break;
    case BlendMode::Masked:
      p.blend.enabled = false;
      p.blend.color_src = Gnm3DBlendFactor::One;
      p.blend.color_dst = Gnm3DBlendFactor::Zero;
      p.blend.separate_alpha = false;
      p.blend.alpha_src = Gnm3DBlendFactor::One;
      p.blend.alpha_dst = Gnm3DBlendFactor::Zero;
      break;
    case BlendMode::Translucent:
      // Colour: src.rgb * src.a + dst.rgb * (1 - src.a)
      // Alpha:  src.a * 1 + dst.a * (1 - src.a)
      p.blend.enabled = true;
      p.blend.color_src = Gnm3DBlendFactor::SrcAlpha;
      p.blend.color_dst = Gnm3DBlendFactor::OneMinusSrcAlpha;
      p.blend.separate_alpha = true;
      p.blend.alpha_src = Gnm3DBlendFactor::One;
      p.blend.alpha_dst = Gnm3DBlendFactor::OneMinusSrcAlpha;
      break;
    case BlendMode::Additive:
      // Colour: src.rgb * src.a + dst.rgb * 1
      // Alpha:  src.a * 1 + dst.a * 1 (p79 material contract)
      p.blend.enabled = true;
      p.blend.color_src = Gnm3DBlendFactor::SrcAlpha;
      p.blend.color_dst = Gnm3DBlendFactor::One;
      p.blend.separate_alpha = true;
      p.blend.alpha_src = Gnm3DBlendFactor::One;
      p.blend.alpha_dst = Gnm3DBlendFactor::One;
      break;
  }
  return p;
}

Gnm3DPipelineState gnm3d_overlay_pipeline() {
  Gnm3DPipelineState p;
  p.blend.enabled = true;
  p.blend.color_func = Gnm3DBlendFunc::Add;
  p.blend.color_src = Gnm3DBlendFactor::SrcAlpha;
  p.blend.color_dst = Gnm3DBlendFactor::OneMinusSrcAlpha;
  p.blend.separate_alpha = true;
  p.blend.alpha_func = Gnm3DBlendFunc::Add;
  p.blend.alpha_src = Gnm3DBlendFactor::One;
  p.blend.alpha_dst = Gnm3DBlendFactor::OneMinusSrcAlpha;
  p.depth_test = false;
  p.depth_write = false;
  p.depth_compare = Gnm3DDepthCompare::Always;
  p.cull = Gnm3DCullMode::None;
  p.frontface_ccw = true;
  p.masked_alpha_test = false;
  p.sampler.min_filter = Gnm3DFilterMode::Bilinear;
  p.sampler.mag_filter = Gnm3DFilterMode::Bilinear;
  p.sampler.wrap_x = Gnm3DWrapMode::ClampLastTexel;
  p.sampler.wrap_y = Gnm3DWrapMode::ClampLastTexel;
  return p;
}

const char* gnm3d_blend_factor_name(Gnm3DBlendFactor f) {
  switch (f) {
    case Gnm3DBlendFactor::Zero:
      return "Zero";
    case Gnm3DBlendFactor::One:
      return "One";
    case Gnm3DBlendFactor::SrcAlpha:
      return "SrcAlpha";
    case Gnm3DBlendFactor::OneMinusSrcAlpha:
      return "OneMinusSrcAlpha";
  }
  return "Unknown";
}

const char* gnm3d_cull_name(Gnm3DCullMode c) {
  switch (c) {
    case Gnm3DCullMode::None:
      return "None";
    case Gnm3DCullMode::Back:
      return "Back";
    case Gnm3DCullMode::Front:
      return "Front";
  }
  return "Unknown";
}

const char* gnm3d_depth_compare_name(Gnm3DDepthCompare c) {
  switch (c) {
    case Gnm3DDepthCompare::Never:
      return "Never";
    case Gnm3DDepthCompare::Less:
      return "Less";
    case Gnm3DDepthCompare::Always:
      return "Always";
  }
  return "Unknown";
}

bool build_gnm_scene3d_plan(const std::vector<ResolvedDraw>& draws,
                            const std::vector<OverlayDraw>& overlays,
                            const Camera& camera_in, const Gnm3DPlanOptions& options,
                            Gnm3DPlan* out, std::string* error) {
  if (out == nullptr) {
    if (error) *error = "build_gnm_scene3d_plan: null output plan";
    return false;
  }
  if (options.width == 0 || options.height == 0) {
    if (error) *error = "build_gnm_scene3d_plan: zero viewport dimensions";
    return false;
  }

  Gnm3DPlan plan;
  Camera camera = camera_in;
  camera.build(static_cast<float>(options.width) / static_cast<float>(options.height));
  plan.frame.width = options.width;
  plan.frame.height = options.height;
  for (int i = 0; i < 4; ++i) {
    plan.frame.clear_rgba[i] = options.clear_rgba[i];
  }
  plan.frame.depth_clear = options.depth_clear;
  plan.frame.view = camera.view;
  plan.frame.proj = camera.proj;
  plan.frame.view_proj = camera.view_proj();

  // Texture id 0 is always the 1x1 opaque white fallback owned by the device.
  Gnm3DTextureResource fallback;
  fallback.id = kGnm3DFallbackTextureId;
  fallback.texture = nullptr;
  fallback.width = 1;
  fallback.height = 1;
  fallback.bytes = kFallbackTextureBytes;
  fallback.fallback_white = true;
  fallback.overlay = false;
  fallback.label = "fallback-white";
  plan.textures.push_back(std::move(fallback));
  plan.stats.fallback_texture_bytes = kFallbackTextureBytes;

  std::unordered_map<const Mesh*, std::uint32_t> mesh_ids;
  std::unordered_map<const Texture*, std::uint32_t> texture_ids;

  auto intern_mesh = [&](const Mesh* mesh) -> std::uint32_t {
    auto it = mesh_ids.find(mesh);
    if (it != mesh_ids.end()) return it->second;
    Gnm3DMeshResource res;
    res.id = static_cast<std::uint32_t>(plan.meshes.size());
    res.mesh = mesh;
    res.vertex_count = static_cast<std::uint32_t>(mesh->vertices.size());
    res.index_count = static_cast<std::uint32_t>(mesh->indices.size());
    res.vertex_stride = static_cast<std::uint32_t>(sizeof(Gnm3DVertex));
    res.vertex_bytes = static_cast<std::uint64_t>(res.vertex_count) * res.vertex_stride;
    res.index_bytes = static_cast<std::uint64_t>(res.index_count) * sizeof(std::uint32_t);
    res.vertices = mesh->vertices.data();
    res.indices = mesh->indices.data();
    mesh_ids.emplace(mesh, res.id);
    plan.meshes.push_back(res);
    plan.stats.mesh_vertex_bytes += res.vertex_bytes;
    plan.stats.mesh_index_bytes += res.index_bytes;
    return res.id;
  };

  auto intern_texture = [&](const Texture* texture, bool overlay,
                            const std::string& label) -> std::uint32_t {
    if (texture == nullptr || !texture->valid()) {
      return kGnm3DFallbackTextureId;
    }
    auto it = texture_ids.find(texture);
    if (it != texture_ids.end()) return it->second;
    Gnm3DTextureResource res;
    res.id = static_cast<std::uint32_t>(plan.textures.size());
    res.texture = texture;
    res.width = texture->width;
    res.height = texture->height;
    res.bytes = static_cast<std::uint64_t>(texture->width) * texture->height * 4u;
    res.fallback_white = false;
    res.overlay = overlay;
    res.label = label;
    texture_ids.emplace(texture, res.id);
    plan.textures.push_back(std::move(res));
    plan.stats.texture_bytes += static_cast<std::uint64_t>(texture->width) * texture->height * 4u;
    return plan.textures.back().id;
  };

  plan.draws.reserve(draws.size());
  std::vector<std::size_t> first_pass;
  std::vector<std::size_t> second_pass;
  first_pass.reserve(draws.size());
  second_pass.reserve(draws.size());

  for (std::size_t i = 0; i < draws.size(); ++i) {
    const ResolvedDraw& d = draws[i];
    if (d.mesh == nullptr || d.primitive_index >= d.mesh->primitives.size()) {
      ++plan.stats.instances_skipped;
      continue;
    }
    const Primitive& prim = d.mesh->primitives[d.primitive_index];
    const std::uint64_t end_index =
        static_cast<std::uint64_t>(prim.first_index) + prim.index_count;
    if (prim.index_count == 0 || end_index > d.mesh->indices.size()) {
      ++plan.stats.instances_skipped;
      continue;
    }
    if (d.blend == BlendMode::Opaque || d.blend == BlendMode::Masked) {
      first_pass.push_back(i);
    } else {
      second_pass.push_back(i);
    }
  }
  std::stable_sort(second_pass.begin(), second_pass.end(),
                   [&](std::size_t a, std::size_t b) {
                     return draws[a].sort_depth > draws[b].sort_depth;
                   });

  auto emit_draw = [&](std::size_t index, bool is_second_pass) {
    const ResolvedDraw& d = draws[index];
    const Mesh& mesh = *d.mesh;
    const Primitive& prim = mesh.primitives[d.primitive_index];
    const MaterialDesc& desc = resolved_material(d);

    Gnm3DDrawItem item;
    item.mesh_id = intern_mesh(d.mesh);
    item.texture_id = intern_texture(
        d.texture, false, desc.name.empty() ? mesh.name : desc.name);
    item.primitive_index = d.primitive_index;
    item.index_offset = prim.first_index;
    item.index_count = prim.index_count;
    item.vertex_count = prim.vertex_count != 0
                            ? prim.vertex_count
                            : static_cast<std::uint32_t>(mesh.vertices.size());
    item.pipeline = gnm3d_pipeline_for(d.blend, desc.two_sided, options.cull_backface,
                                       options.depth_test);
    item.second_pass = is_second_pass;
    item.blend = d.blend;
    item.actor_id = d.actor_id;
    item.material_name = desc.name;

    const Mat4 mvp = mat4_mul(plan.frame.view_proj, d.model);
    pack_gnm3d_mat4(mvp, item.constants.mvp);
    pack_gnm3d_mat4(d.model, item.constants.model);
    const Vec4 tint = desc.has_tint ? desc.tint : Vec4{1.0f, 1.0f, 1.0f, 1.0f};
    item.constants.tint[0] = tint.x;
    item.constants.tint[1] = tint.y;
    item.constants.tint[2] = tint.z;
    item.constants.tint[3] = tint.w;
    item.constants.params[0] = desc.alpha_cutoff;
    item.constants.params[1] = d.blend == BlendMode::Masked ? 1.0f : 0.0f;
    item.constants.params[2] = 0.0f;
    item.constants.params[3] = 0.0f;

    plan.draws.push_back(std::move(item));
    Gnm3DDrawItem& stored = plan.draws.back();

    ++plan.stats.draws;
    switch (d.blend) {
      case BlendMode::Opaque:
        ++plan.stats.draws_opaque;
        break;
      case BlendMode::Masked:
        ++plan.stats.draws_masked;
        break;
      case BlendMode::Translucent:
        ++plan.stats.draws_translucent;
        break;
      case BlendMode::Additive:
        ++plan.stats.draws_additive;
        break;
    }
    if (is_second_pass) {
      ++plan.stats.second_pass_draws;
    } else {
      ++plan.stats.first_pass_draws;
    }
    if (stored.texture_id == kGnm3DFallbackTextureId) {
      ++plan.stats.fallback_texture_draws;
    }
    if (stored.pipeline.depth_write) ++plan.stats.draws_with_depth_write;
    if (stored.pipeline.blend.enabled) ++plan.stats.draws_with_blend;
    if (stored.pipeline.cull == Gnm3DCullMode::Back) ++plan.stats.draws_culled_back;
    if (stored.pipeline.cull == Gnm3DCullMode::None) ++plan.stats.draws_two_sided;
    plan.stats.triangles += stored.index_count / 3u;
    plan.stats.vertices_referenced += stored.vertex_count;
    plan.stats.index_bytes_drawn +=
        static_cast<std::uint64_t>(stored.index_count) * sizeof(std::uint32_t);
  };

  for (std::size_t i : first_pass) emit_draw(i, false);
  for (std::size_t i : second_pass) emit_draw(i, true);

  // Screen-space overlays (flipbook sprites, cut-in frames) in input order.
  for (const OverlayDraw& ov : overlays) {
    if (!overlay_visible(ov, options.width, options.height)) {
      continue;
    }
    const std::uint32_t tex_id =
        intern_texture(ov.texture, true, "overlay:" + ov.id);
    if (tex_id == kGnm3DFallbackTextureId) {
      continue;
    }
    const float x0 = ov.dst_x * 2.0f - 1.0f;
    const float y0 = ov.dst_y * 2.0f - 1.0f;
    const float x1 = (ov.dst_x + ov.dst_w) * 2.0f - 1.0f;
    const float y1 = (ov.dst_y + ov.dst_h) * 2.0f - 1.0f;

    Gnm3DOverlayVertex tl, tr, bl, br;
    tl.x = x0; tl.y = y0; tl.u = ov.u0; tl.v = ov.v0;
    tr.x = x1; tr.y = y0; tr.u = ov.u1; tr.v = ov.v0;
    bl.x = x0; bl.y = y1; bl.u = ov.u0; bl.v = ov.v1;
    br.x = x1; br.y = y1; br.u = ov.u1; br.v = ov.v1;
    for (Gnm3DOverlayVertex* v : {&tl, &tr, &bl, &br}) {
      v->r = 1.0f;
      v->g = 1.0f;
      v->b = 1.0f;
      v->a = 1.0f;
    }

    Gnm3DOverlayItem item;
    item.texture_id = tex_id;
    item.vertices[0] = tl;
    item.vertices[1] = tr;
    item.vertices[2] = bl;
    item.vertices[3] = tr;
    item.vertices[4] = br;
    item.vertices[5] = bl;
    item.alpha_blend = true;
    item.id = ov.id;
    plan.overlays.push_back(std::move(item));
    ++plan.stats.overlay_draws;
  }

  plan.stats.unique_meshes = plan.meshes.size();
  plan.stats.unique_textures =
      plan.textures.empty() ? 0 : plan.textures.size() - 1;  // non-fallback
  plan.stats.constants_bytes_per_draw = sizeof(Gnm3DConstants);
  plan.stats.constants_bytes_total =
      static_cast<std::uint64_t>(plan.stats.draws) * sizeof(Gnm3DConstants);
  plan.stats.descriptor_bytes_total =
      static_cast<std::uint64_t>(plan.stats.draws) * (kVsConstDescBytes + kPs3DDescBytes) +
      static_cast<std::uint64_t>(plan.stats.overlay_draws) * kPsOverlayDescBytes;
  plan.stats.logical_gpu_bytes =
      plan.stats.mesh_vertex_bytes + plan.stats.mesh_index_bytes +
      plan.stats.texture_bytes + plan.stats.fallback_texture_bytes;

  *out = std::move(plan);
  return true;
}

bool execute_gnm_scene3d_plan(GnmScene3DSink& sink, const Gnm3DPlan& plan,
                              std::string* error) {
  auto fail = [&](const char* stage, const std::string& sink_error) {
    if (error != nullptr) {
      *error = std::string(stage) + ": " +
               (sink_error.empty() ? std::string("sink failed") : sink_error);
    }
    return false;
  };

  std::string stage_error;
  if (!sink.begin_frame(plan.frame, &stage_error)) {
    return fail("begin_frame", stage_error);
  }

  auto detail = [&]() {
    return stage_error.empty() ? std::string("sink failed") : stage_error;
  };

  for (const Gnm3DMeshResource& mesh : plan.meshes) {
    stage_error.clear();
    if (!sink.ensure_mesh(mesh, &stage_error)) {
      std::string msg = "mesh " + std::to_string(mesh.id) + ": " + detail();
      return fail("ensure_mesh", msg);
    }
  }

  for (const Gnm3DTextureResource& texture : plan.textures) {
    if (texture.id == kGnm3DFallbackTextureId || texture.fallback_white) {
      continue;  // device-owned 1x1 white fallback
    }
    stage_error.clear();
    if (!sink.ensure_texture(texture, &stage_error)) {
      std::string msg = "texture " + std::to_string(texture.id) + ": " + detail();
      return fail("ensure_texture", msg);
    }
  }

  std::size_t draw_index = 0;
  for (const Gnm3DDrawItem& draw : plan.draws) {
    stage_error.clear();
    if (!sink.draw_indexed(draw, &stage_error)) {
      std::string msg = "draw " + std::to_string(draw_index) + ": " + detail();
      return fail("draw_indexed", msg);
    }
    ++draw_index;
  }

  std::size_t overlay_index = 0;
  for (const Gnm3DOverlayItem& overlay : plan.overlays) {
    stage_error.clear();
    if (!sink.draw_overlay(overlay, &stage_error)) {
      std::string msg = "overlay " + std::to_string(overlay_index) + ": " + detail();
      return fail("draw_overlay", msg);
    }
    ++overlay_index;
  }

  stage_error.clear();
  if (!sink.end_frame(&stage_error)) {
    return fail("end_frame", stage_error);
  }
  return true;
}

}  // namespace dg::render::scene3d
