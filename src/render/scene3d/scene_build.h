// Resolves the recovered bar scene manifest + converted runtime assets (x08
// GLBs, material JSONs) into a draw list that both the CPU reference renderer
// and the PS4 GNM 3D backend submit identically.
#pragma once

#include <map>
#include <string>
#include <vector>

#include "render/scene3d/scene3d.h"

namespace dg::render::scene3d {

struct SceneAssetCache {
  MaterialLibrary materials;
  std::map<std::string, Mesh> meshes;  // keyed by glb_relpath
  std::string assets_root;
  std::size_t failed_meshes = 0;

  bool init(const std::string& root, std::string* error);
  const Mesh* get_mesh(const std::string& glb_relpath, std::string* error);
};

struct SceneBuildOptions {
  // Restrict to actors whose source_map contains this substring (empty = all).
  std::string map_filter;
  // Restrict to a single actor id (empty = all).
  std::string actor_filter;
  // Use recovered material overrides from the manifest (default true).
  bool apply_material_overrides = true;
};

struct SceneBuildStats {
  std::size_t actors_total = 0;
  std::size_t actors_selected = 0;
  std::size_t actors_missing_mesh = 0;
  std::size_t actors_skipped_filtered = 0;
  std::size_t draws = 0;
  std::size_t draws_opaque = 0;
  std::size_t draws_masked = 0;
  std::size_t draws_translucent = 0;
  std::size_t draws_additive = 0;
  std::size_t triangles = 0;
  std::size_t vertices = 0;
  std::size_t unique_meshes = 0;
  std::size_t material_overrides_applied = 0;
  std::size_t material_overrides_missing = 0;
  std::vector<std::string> warnings;
};

struct BuiltScene {
  std::vector<ResolvedDraw> draws;
  SceneBuildStats stats;
};

// Builds the draw list (opaque/masked and translucent/additive interleaved;
// the renderer splits passes). Camera is only used for sort depths.
bool build_scene_draws(const SceneManifest& manifest, SceneAssetCache& cache,
                       const Camera& camera, const SceneBuildOptions& options,
                       BuiltScene* out, std::string* error);

}  // namespace dg::render::scene3d
