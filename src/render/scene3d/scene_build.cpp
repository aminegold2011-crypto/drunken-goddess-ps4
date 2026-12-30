#include "render/scene3d/scene_build.h"

#include <algorithm>
#include <cmath>
#include <set>

namespace dg::render::scene3d {

bool SceneAssetCache::init(const std::string& root, std::string* error) {
  assets_root = root;
  meshes.clear();
  failed_meshes = 0;
  return materials.load_runtime_root(root, error);
}

const Mesh* SceneAssetCache::get_mesh(const std::string& glb_relpath, std::string* error) {
  auto it = meshes.find(glb_relpath);
  if (it != meshes.end()) return &it->second;
  const std::string path = assets_root + "/" + glb_relpath;
  Mesh mesh;
  std::string lerr;
  if (!load_glb_file(path, materials, &mesh, &lerr)) {
    ++failed_meshes;
    if (error) *error = glb_relpath + ": " + lerr;
    return nullptr;
  }
  auto inserted = meshes.emplace(glb_relpath, std::move(mesh));
  return &inserted.first->second;
}

namespace {

bool contains(const std::string& haystack, const std::string& needle) {
  return needle.empty() || haystack.find(needle) != std::string::npos;
}

}  // namespace

bool build_scene_draws(const SceneManifest& manifest, SceneAssetCache& cache,
                       const Camera& camera, const SceneBuildOptions& options,
                       BuiltScene* out, std::string* error) {
  if (out == nullptr) {
    if (error) *error = "null scene output";
    return false;
  }
  *out = BuiltScene{};
  SceneBuildStats& st = out->stats;
  st.actors_total = manifest.actors.size();
  std::set<std::string> used_meshes;
  for (const SceneActor& actor : manifest.actors) {
    if (!contains(actor.source_map, options.map_filter) ||
        (!options.actor_filter.empty() && actor.id != options.actor_filter)) {
      ++st.actors_skipped_filtered;
      continue;
    }
    ++st.actors_selected;
    std::string merr;
    const Mesh* mesh = cache.get_mesh(actor.glb_relpath, &merr);
    if (mesh == nullptr) {
      ++st.actors_missing_mesh;
      st.warnings.push_back("actor " + actor.id + ": " + merr);
      continue;
    }
    used_meshes.insert(actor.glb_relpath);
    for (std::size_t pi = 0; pi < mesh->primitives.size(); ++pi) {
      const Primitive& prim = mesh->primitives[pi];
      if (prim.index_count == 0 || prim.material_slot < 0 ||
          static_cast<std::size_t>(prim.material_slot) >= mesh->materials.size()) {
        continue;
      }
      const MeshMaterial& mm = mesh->materials[static_cast<std::size_t>(prim.material_slot)];
      ResolvedDraw draw;
      draw.mesh = mesh;
      draw.primitive_index = static_cast<std::uint32_t>(pi);
      draw.material_slot = prim.material_slot;
      draw.material = mm.desc;
      draw.blend = mm.desc.blend;
      draw.model = actor.model;
      if (mm.texture_index >= 0 && static_cast<std::size_t>(mm.texture_index) < mesh->textures.size()) {
        const Texture& tex = mesh->textures[static_cast<std::size_t>(mm.texture_index)];
        if (tex.valid()) draw.texture = &tex;
      }
      // Map material overrides by mesh material slot index.
      if (options.apply_material_overrides && !actor.material_overrides.empty() &&
          static_cast<std::size_t>(prim.material_slot) < actor.material_overrides.size()) {
        const std::string& ov_name = actor.material_overrides[static_cast<std::size_t>(prim.material_slot)];
        if (!ov_name.empty()) {
          const MaterialDesc* ov = cache.materials.find(ov_name);
          if (ov != nullptr) {
            MaterialDesc merged = *ov;
            if (!ov->has_tint && draw.material.has_tint) {
              merged.tint = draw.material.tint;
              merged.has_tint = true;
            }
            draw.material = merged;
            draw.blend = merged.blend;
            ++st.material_overrides_applied;
          } else {
            ++st.material_overrides_missing;
          }
        }
      }
      if (draw.material.name.empty()) draw.material.name = mm.name;
      draw.actor_id = actor.id;
      const Vec3 local_center{(prim.aabb_min.x + prim.aabb_max.x) * 0.5f,
                              (prim.aabb_min.y + prim.aabb_max.y) * 0.5f,
                              (prim.aabb_min.z + prim.aabb_max.z) * 0.5f};
      const Vec4 wc = mat4_mul_vec4(actor.model, Vec4{local_center.x, local_center.y, local_center.z, 1.0f});
      draw.world_center = Vec3{wc.x, wc.y, wc.z};
      const float dx = wc.x - camera.position.x;
      const float dy = wc.y - camera.position.y;
      const float dz = wc.z - camera.position.z;
      draw.sort_depth = std::sqrt(dx * dx + dy * dy + dz * dz);
      ++st.draws;
      st.triangles += prim.index_count / 3;
      st.vertices += prim.vertex_count;
      switch (draw.blend) {
        case BlendMode::Opaque: ++st.draws_opaque; break;
        case BlendMode::Masked: ++st.draws_masked; break;
        case BlendMode::Translucent: ++st.draws_translucent; break;
        case BlendMode::Additive: ++st.draws_additive; break;
      }
      out->draws.push_back(std::move(draw));
    }
  }
  st.unique_meshes = used_meshes.size();
  return true;
}

}  // namespace dg::render::scene3d
