// dg_scene3d_cli — deterministic host renderer for the recovered bar scene.
//
// Loads the x08 runtime cache (converted GLBs + material JSONs), the committed
// scene manifest (analysis/rendering/scene_manifest.json) and optionally the
// x09 flipbook manifest + raw RGBA8 atlas pages, renders one frame through the
// CPU reference rasterizer (identical draw list/material blend logic to the
// PS4 GNM 3D path) and writes a PNG + JSON stats.
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "render/scene3d/scene3d.h"
#include "render/scene3d/scene_build.h"
#include "render/ps4/gnm_scene3d.h"

#ifdef _WIN32
#include <windows.h>
#include <psapi.h>
#else
#include <sys/resource.h>
#endif

namespace s3d = dg::render::scene3d;

namespace {

struct Args {
  std::string assets_root;
  std::string scene = "analysis/rendering/scene_manifest.json";
  std::string flipbooks;
  std::string flipbook_payload_root;
  std::string out;
  std::string stats;
  std::string map_filter;
  std::string actor_filter;
  std::string exclude_actor;
  std::string overlay_spec;
  std::string overlay_file;
  std::string overlay_file_name = "cutin";
  std::string gnm_plan_out;
  std::uint32_t width = 1280;
  std::uint32_t height = 720;
  int fam_frame = -1;
  bool print_stats = false;
  bool no_cull = false;
  bool no_overrides = false;
  bool list_flipbooks = false;
  bool no_fam = false;
  float clear[4] = {0.0f, 0.0f, 0.0f, 1.0f};
  int probe_x = -1;
  int probe_y = -1;
  bool override_camera = false;
  bool has_cam_pos = false;
  bool has_cam_rot = false;
  float cam_pos[3] = {0.0f, 0.0f, 0.0f};
  float cam_rot[3] = {0.0f, 0.0f, 0.0f};
};

void usage() {
  std::fprintf(stderr,
               "usage: dg_scene3d_cli --assets-root <x08 runtime> --scene <scene_manifest.json>\n"
               "       --out <frame.png> [--stats <stats.json>] [--width N --height N]\n"
               "       [--map <source_map substring>] [--actor <actor id>]\n"
               "       [--flipbooks <flipbook_manifest.json> --flipbook-payload-root <x09 out>]\n"
               "       [--fam-frame N] [--no-fam] [--overlay <flipbook_id>:<frame>]\n"
               "       [--overlay-file <image.png>[:name]] [--gnm-plan <plan.json>]\n"
               "       [--no-cull] [--no-overrides]\n"
               "       [--clear r,g,b] [--print-stats] [--list-flipbooks]\n");
}

bool parse_args(int argc, char** argv, Args* a) {
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    auto next = [&](const char* name) -> const char* {
      if (i + 1 >= argc) {
        std::fprintf(stderr, "missing value for %s\n", name);
        std::exit(2);
      }
      return argv[++i];
    };
    if (arg == "--assets-root") a->assets_root = next(arg.c_str());
    else if (arg == "--scene") a->scene = next(arg.c_str());
    else if (arg == "--flipbooks") a->flipbooks = next(arg.c_str());
    else if (arg == "--flipbook-payload-root") a->flipbook_payload_root = next(arg.c_str());
    else if (arg == "--out") a->out = next(arg.c_str());
    else if (arg == "--stats") a->stats = next(arg.c_str());
    else if (arg == "--map") a->map_filter = next(arg.c_str());
    else if (arg == "--actor") a->actor_filter = next(arg.c_str());
    else if (arg == "--exclude") a->exclude_actor = next(arg.c_str());
    else if (arg == "--overlay") a->overlay_spec = next(arg.c_str());
    else if (arg == "--overlay-file") a->overlay_file = next(arg.c_str());
    else if (arg == "--gnm-plan") a->gnm_plan_out = next(arg.c_str());
    else if (arg == "--width") a->width = static_cast<std::uint32_t>(std::strtoul(next(arg.c_str()), nullptr, 10));
    else if (arg == "--height") a->height = static_cast<std::uint32_t>(std::strtoul(next(arg.c_str()), nullptr, 10));
    else if (arg == "--fam-frame") a->fam_frame = std::atoi(next(arg.c_str()));
    else if (arg == "--print-stats") a->print_stats = true;
    else if (arg == "--no-cull") a->no_cull = true;
    else if (arg == "--no-overrides") a->no_overrides = true;
    else if (arg == "--no-fam") a->no_fam = true;
    else if (arg == "--list-flipbooks") a->list_flipbooks = true;
    else if (arg == "--clear") {
      float r = 0, g = 0, b = 0;
      if (std::sscanf(next(arg.c_str()), "%f,%f,%f", &r, &g, &b) != 3) {
        std::fprintf(stderr, "--clear expects r,g,b\n");
        return false;
      }
      a->clear[0] = r; a->clear[1] = g; a->clear[2] = b; a->clear[3] = 1.0f;
    } else if (arg == "--probe") {
      if (std::sscanf(next(arg.c_str()), "%d,%d", &a->probe_x, &a->probe_y) != 2) {
        std::fprintf(stderr, "--probe expects x,y\n");
        return false;
      }
    } else if (arg == "--cam-pos") {
      if (std::sscanf(next(arg.c_str()), "%f,%f,%f", &a->cam_pos[0], &a->cam_pos[1], &a->cam_pos[2]) != 3) {
        std::fprintf(stderr, "--cam-pos expects x,y,z (UE cm)\n");
        return false;
      }
      a->has_cam_pos = true;
      a->override_camera = true;
    } else if (arg == "--cam-rot") {
      if (std::sscanf(next(arg.c_str()), "%f,%f,%f", &a->cam_rot[0], &a->cam_rot[1], &a->cam_rot[2]) != 3) {
        std::fprintf(stderr, "--cam-rot expects pitch,yaw,roll (deg)\n");
        return false;
      }
      a->has_cam_rot = true;
      a->override_camera = true;
    } else if (arg == "--help" || arg == "-h") {
      usage();
      std::exit(0);
    } else {
      std::fprintf(stderr, "unknown argument: %s\n", arg.c_str());
      return false;
    }
  }
  if ((!a->list_flipbooks && a->assets_root.empty()) ||
      (!a->list_flipbooks && a->out.empty())) {
    usage();
    return false;
  }
  return true;
}

double current_rss_mb() {
#ifdef _WIN32
  PROCESS_MEMORY_COUNTERS_EX pmc{};
  if (GetProcessMemoryInfo(GetCurrentProcess(), reinterpret_cast<PROCESS_MEMORY_COUNTERS*>(&pmc),
                           sizeof(pmc))) {
    return static_cast<double>(pmc.WorkingSetSize) / (1024.0 * 1024.0);
  }
  return 0.0;
#else
  struct rusage ru {};
  if (getrusage(RUSAGE_SELF, &ru) == 0) {
    return static_cast<double>(ru.ru_maxrss) / 1024.0;
  }
  return 0.0;
#endif
}

double peak_rss_mb() {
#ifdef _WIN32
  PROCESS_MEMORY_COUNTERS_EX pmc{};
  if (GetProcessMemoryInfo(GetCurrentProcess(), reinterpret_cast<PROCESS_MEMORY_COUNTERS*>(&pmc),
                           sizeof(pmc))) {
    return static_cast<double>(pmc.PeakWorkingSetSize) / (1024.0 * 1024.0);
  }
  return 0.0;
#else
  return current_rss_mb();
#endif
}

std::string json_escape(const std::string& s) {
  std::string out;
  for (char c : s) {
    if (c == '"' || c == '\\') { out.push_back('\\'); out.push_back(c); }
    else if (c == '\n') out += "\\n";
    else out.push_back(c);
  }
  return out;
}

}  // namespace

int main(int argc, char** argv) {
  Args args;
  if (!parse_args(argc, argv, &args)) return 2;

  const auto t_start = std::chrono::steady_clock::now();
  std::string error;

  s3d::SceneManifest manifest;
  if (!s3d::load_scene_manifest(args.scene, &manifest, &error)) {
    std::fprintf(stderr, "scene manifest error: %s\n", error.c_str());
    return 1;
  }

  // Optional free-camera override for debugging/captures (UE cm / pitch,yaw,roll).
  if (args.override_camera) {
    if (args.has_cam_pos) {
      manifest.camera.ue_location_cm = s3d::Vec3{args.cam_pos[0], args.cam_pos[1], args.cam_pos[2]};
    }
    if (args.has_cam_rot) {
      manifest.camera.ue_rotation_pitch_yaw_roll = s3d::Vec3{args.cam_rot[0], args.cam_rot[1], args.cam_rot[2]};
    }
    manifest.camera.name += "+override";
  }

  s3d::FlipbookLibrary flipbooks;
  s3d::AtlasCache atlas;
  const bool want_flipbooks = !args.flipbooks.empty() || args.fam_frame >= 0 || !args.overlay_spec.empty();
  if (want_flipbooks && !args.flipbooks.empty()) {
    if (!flipbooks.load_manifest(args.flipbooks, &error)) {
      std::fprintf(stderr, "flipbook manifest error: %s\n", error.c_str());
      return 1;
    }
    atlas.payload_root = args.flipbook_payload_root;
  }
  if (args.list_flipbooks) {
    for (const auto& kv : flipbooks.by_id) {
      std::printf("%s frames=%u %ux%u content=%ux%u+%u+%u\n", kv.first.c_str(),
                  kv.second.frame_count, kv.second.canvas_width, kv.second.canvas_height,
                  kv.second.content_width, kv.second.content_height, kv.second.content_x,
                  kv.second.content_y);
    }
    return 0;
  }

  s3d::SceneAssetCache cache;
  if (!cache.init(args.assets_root, &error)) {
    std::fprintf(stderr, "material library error: %s\n", error.c_str());
    return 1;
  }

  s3d::SceneBuildOptions build_opts;
  build_opts.map_filter = args.map_filter;
  build_opts.actor_filter = args.actor_filter;
  build_opts.apply_material_overrides = !args.no_overrides;
  s3d::BuiltScene scene;
  const auto t_build0 = std::chrono::steady_clock::now();
  if (!s3d::build_scene_draws(manifest, cache, manifest.camera, build_opts, &scene, &error)) {
    std::fprintf(stderr, "scene build error: %s\n", error.c_str());
    return 1;
  }
  if (!args.exclude_actor.empty()) {
    std::vector<s3d::ResolvedDraw> kept;
    kept.reserve(scene.draws.size());
    for (s3d::ResolvedDraw& d : scene.draws) {
      if (d.actor_id.find(args.exclude_actor) != std::string::npos) continue;
      kept.push_back(std::move(d));
    }
    scene.draws = std::move(kept);
  }
  const auto t_build1 = std::chrono::steady_clock::now();
  const double build_ms = std::chrono::duration<double, std::milli>(t_build1 - t_build0).count();

  // ---- Overlays ----
  std::vector<s3d::OverlayDraw> overlays;
  std::vector<s3d::Texture> extra_textures;  // owns cut-in frames
  const int fam_frame = args.fam_frame >= 0 ? args.fam_frame : 0;
  const bool add_fam = !args.no_fam && args.fam_frame >= 0 && want_flipbooks && !args.flipbooks.empty();
  std::vector<std::pair<std::string, int>> explicit_overlays;
  if (!args.overlay_spec.empty()) {
    const std::string& spec = args.overlay_spec;
    const std::size_t colon = spec.rfind(':');
    if (colon == std::string::npos) {
      std::fprintf(stderr, "--overlay expects <flipbook_id>:<frame>\n");
      return 2;
    }
    explicit_overlays.emplace_back(spec.substr(0, colon),
                                   std::atoi(spec.substr(colon + 1).c_str()));
  }
  if (add_fam || !explicit_overlays.empty()) {
    if (!s3d::build_scene_overlays(flipbooks, add_fam, fam_frame, explicit_overlays, args.width,
                                   args.height, &atlas, &overlays, &error)) {
      std::fprintf(stderr, "overlay error: %s\n", error.c_str());
      return 1;
    }
  }
  if (!args.overlay_file.empty()) {
    std::string path = args.overlay_file;
    std::size_t colon = path.find(':');
    if (colon != std::string::npos && (path.size() > 2 && path[1] != ':')) {
      args.overlay_file_name = path.substr(colon + 1);
      path = path.substr(0, colon);
    }
    s3d::Texture tex;
    if (!s3d::load_image_file(path, &tex, &error)) {
      std::fprintf(stderr, "overlay file error: %s\n", error.c_str());
      return 1;
    }
    extra_textures.push_back(std::move(tex));
    s3d::OverlayDraw ov;
    ov.kind = s3d::OverlayDraw::Kind::CutInFrame;
    ov.id = args.overlay_file_name;
    ov.dst_x = 0.0f;
    ov.dst_y = 0.0f;
    ov.dst_w = 1.0f;
    ov.dst_h = 1.0f;
    ov.texture = &extra_textures.back();
    ov.u0 = 0.0f; ov.v0 = 0.0f; ov.u1 = 1.0f; ov.v1 = 1.0f;
    ov.alpha_blend = true;
    overlays.push_back(ov);
  }

  // ---- Optional GNM 3D render plan dump (shared by the PS4 sink) ----
  if (!args.gnm_plan_out.empty()) {
    s3d::Gnm3DPlanOptions popts;
    popts.width = args.width;
    popts.height = args.height;
    for (int i = 0; i < 4; ++i) popts.clear_rgba[i] = args.clear[i];
    popts.cull_backface = !args.no_cull;
    popts.depth_test = true;
    s3d::Gnm3DPlan plan;
    if (!s3d::build_gnm_scene3d_plan(scene.draws, overlays, manifest.camera, popts, &plan,
                                     &error)) {
      std::fprintf(stderr, "gnm plan error: %s\n", error.c_str());
      return 1;
    }
    const s3d::Gnm3DPlanStats& ps = plan.stats;
    std::ostringstream gj;
    gj << "{\n";
    gj << "  \"schema\": \"dgps4.gnm_scene3d_plan.v1\",\n";
    gj << "  \"generator\": \"dg_scene3d_cli\",\n";
    gj << "  \"width\": " << plan.frame.width << ", \"height\": " << plan.frame.height << ",\n";
    gj << "  \"clear_rgba\": [" << plan.frame.clear_rgba[0] << ", " << plan.frame.clear_rgba[1]
       << ", " << plan.frame.clear_rgba[2] << ", " << plan.frame.clear_rgba[3] << "],\n";
    gj << "  \"depth_clear\": " << plan.frame.depth_clear << ",\n";
    gj << "  \"stats\": {\n";
    gj << "    \"draws\": " << ps.draws << ", \"draws_opaque\": " << ps.draws_opaque
       << ", \"draws_masked\": " << ps.draws_masked << ",\n";
    gj << "    \"draws_translucent\": " << ps.draws_translucent
       << ", \"draws_additive\": " << ps.draws_additive << ",\n";
    gj << "    \"first_pass_draws\": " << ps.first_pass_draws
       << ", \"second_pass_draws\": " << ps.second_pass_draws << ",\n";
    gj << "    \"overlay_draws\": " << ps.overlay_draws
       << ", \"instances_skipped\": " << ps.instances_skipped << ",\n";
    gj << "    \"unique_meshes\": " << ps.unique_meshes
       << ", \"unique_textures\": " << ps.unique_textures
       << ", \"fallback_texture_draws\": " << ps.fallback_texture_draws << ",\n";
    gj << "    \"draws_with_depth_write\": " << ps.draws_with_depth_write
       << ", \"draws_with_blend\": " << ps.draws_with_blend << ",\n";
    gj << "    \"draws_culled_back\": " << ps.draws_culled_back
       << ", \"draws_two_sided\": " << ps.draws_two_sided << ",\n";
    gj << "    \"triangles\": " << ps.triangles << ", \"vertices_referenced\": "
       << ps.vertices_referenced << ", \"index_bytes_drawn\": " << ps.index_bytes_drawn << ",\n";
    gj << "    \"mesh_vertex_bytes\": " << ps.mesh_vertex_bytes
       << ", \"mesh_index_bytes\": " << ps.mesh_index_bytes
       << ", \"texture_bytes\": " << ps.texture_bytes
       << ", \"fallback_texture_bytes\": " << ps.fallback_texture_bytes << ",\n";
    gj << "    \"logical_gpu_bytes\": " << ps.logical_gpu_bytes
       << ", \"constants_bytes_per_draw\": " << ps.constants_bytes_per_draw
       << ", \"constants_bytes_total\": " << ps.constants_bytes_total
       << ", \"descriptor_bytes_total\": " << ps.descriptor_bytes_total << "\n";
    gj << "  },\n";
    gj << "  \"meshes\": [";
    for (std::size_t i = 0; i < plan.meshes.size(); ++i) {
      const s3d::Gnm3DMeshResource& m = plan.meshes[i];
      if (i != 0) gj << ",";
      gj << "\n    {\"id\": " << m.id << ", \"name\": \""
         << json_escape(m.mesh != nullptr ? m.mesh->name : std::string())
         << "\", \"vertices\": " << m.vertex_count << ", \"indices\": " << m.index_count
         << ", \"vertex_bytes\": " << m.vertex_bytes << ", \"index_bytes\": " << m.index_bytes
         << "}";
    }
    gj << "\n  ],\n";
    gj << "  \"textures\": [";
    for (std::size_t i = 0; i < plan.textures.size(); ++i) {
      const s3d::Gnm3DTextureResource& t = plan.textures[i];
      if (i != 0) gj << ",";
      gj << "\n    {\"id\": " << t.id << ", \"width\": " << t.width
         << ", \"height\": " << t.height << ", \"bytes\": " << t.bytes
         << ", \"overlay\": " << (t.overlay ? "true" : "false")
         << ", \"fallback_white\": " << (t.fallback_white ? "true" : "false")
         << ", \"label\": \"" << json_escape(t.label) << "\"}";
    }
    gj << "\n  ],\n";
    gj << "  \"overlays\": [";
    for (std::size_t i = 0; i < plan.overlays.size(); ++i) {
      if (i != 0) gj << ",";
      gj << "{\"id\": \"" << json_escape(plan.overlays[i].id)
         << "\", \"texture_id\": " << plan.overlays[i].texture_id << "}";
    }
    gj << "]\n";
    gj << "}\n";
    if (!s3d::write_text_file(args.gnm_plan_out, gj.str(), &error)) {
      std::fprintf(stderr, "gnm plan write error: %s\n", error.c_str());
      return 1;
    }
  }

  // ---- Render ----
  s3d::RenderOptions ropts;
  ropts.width = args.width;
  ropts.height = args.height;
  std::memcpy(ropts.clear_rgba, args.clear, sizeof(ropts.clear_rgba));
  ropts.cull_backface = !args.no_cull;
  ropts.probe_x = args.probe_x;
  ropts.probe_y = args.probe_y;
  std::vector<std::uint8_t> rgba(static_cast<std::size_t>(args.width) * args.height * 4);
  s3d::RenderStats stats;
  if (!s3d::software_render(scene.draws, overlays, manifest.camera, ropts, rgba.data(), &stats,
                            &error)) {
    std::fprintf(stderr, "render error: %s\n", error.c_str());
    return 1;
  }
  if (!s3d::write_png_file(args.out, args.width, args.height, rgba.data(), &error)) {
    std::fprintf(stderr, "png error: %s\n", error.c_str());
    return 1;
  }
  const auto t_end = std::chrono::steady_clock::now();
  const double total_ms = std::chrono::duration<double, std::milli>(t_end - t_start).count();

  // Texture memory accounting (decoded RGBA8 for meshes + overlays).
  std::uint64_t tex_bytes = 0;
  std::size_t tex_count = 0;
  for (const auto& kv : cache.meshes) {
    for (const s3d::Texture& t : kv.second.textures) {
      if (t.valid()) {
        tex_bytes += t.rgba.size();
        ++tex_count;
      }
    }
  }
  for (const auto& kv : atlas.pages) {
    if (kv.second.valid()) {
      tex_bytes += kv.second.rgba.size();
      ++tex_count;
    }
  }
  for (const auto& t : extra_textures) {
    if (t.valid()) {
      tex_bytes += t.rgba.size();
      ++tex_count;
    }
  }
  std::uint64_t vertex_bytes = 0, index_bytes = 0, tri_total = 0, vert_total = 0, prim_total = 0;
  for (const auto& kv : cache.meshes) {
    vertex_bytes += kv.second.vertex_bytes();
    index_bytes += kv.second.index_bytes();
    for (const s3d::Primitive& p : kv.second.primitives) {
      ++prim_total;
      tri_total += p.index_count / 3;
    }
    vert_total += kv.second.vertices.size();
  }

  std::ostringstream js;
  js << "{\n";
  js << "  \"schema\": \"dgps4.scene3d_capture.v1\",\n";
  js << "  \"generator\": \"dg_scene3d_cli\",\n";
  js << "  \"renderer\": \"cpu_reference_rasterizer\",\n";
  js << "  \"output\": \"" << json_escape(args.out) << "\",\n";
  js << "  \"width\": " << args.width << ", \"height\": " << args.height << ",\n";
  js << "  \"scene_manifest\": \"" << json_escape(args.scene) << "\",\n";
  js << "  \"camera\": {\"name\": \"" << json_escape(manifest.camera.name)
     << "\", \"hfov_deg\": " << manifest.camera.hfov_deg << "},\n";
  js << "  \"scene\": {\n";
  js << "    \"actors_total\": " << scene.stats.actors_total << ",\n";
  js << "    \"actors_selected\": " << scene.stats.actors_selected << ",\n";
  js << "    \"actors_skipped_filtered\": " << scene.stats.actors_skipped_filtered << ",\n";
  js << "    \"actors_missing_mesh\": " << scene.stats.actors_missing_mesh << ",\n";
  js << "    \"draws\": " << scene.stats.draws << ",\n";
  js << "    \"draws_opaque\": " << scene.stats.draws_opaque << ",\n";
  js << "    \"draws_masked\": " << scene.stats.draws_masked << ",\n";
  js << "    \"draws_translucent\": " << scene.stats.draws_translucent << ",\n";
  js << "    \"draws_additive\": " << scene.stats.draws_additive << ",\n";
  js << "    \"material_overrides_applied\": " << scene.stats.material_overrides_applied << ",\n";
  js << "    \"material_overrides_missing\": " << scene.stats.material_overrides_missing << ",\n";
  js << "    \"unique_meshes_loaded\": " << cache.meshes.size() << ",\n";
  js << "    \"glb_meshes_failed\": " << cache.failed_meshes << ",\n";
  js << "    \"scene_triangles\": " << scene.stats.triangles << ",\n";
  js << "    \"scene_vertices\": " << scene.stats.vertices << ",\n";
  js << "    \"loaded_meshes\": {\"count\": " << cache.meshes.size()
     << ", \"primitives\": " << prim_total << ", \"triangles\": " << tri_total
     << ", \"vertices\": " << vert_total << ", \"vertex_bytes\": " << vertex_bytes
     << ", \"index_bytes\": " << index_bytes << "},\n";
  js << "    \"material_library\": {\"materials\": " << cache.materials.by_name.size()
     << ", \"json_files\": " << cache.materials.loaded_json_files
     << ", \"failed\": " << cache.materials.failed_json_files << "},\n";
  js << "    \"textures_decoded\": " << tex_count << ", \"texture_bytes\": " << tex_bytes << ",\n";
  js << "    \"overlays\": " << overlays.size() << "\n";
  js << "  },\n";
  js << "  \"render\": {\n";
  js << "    \"draw_calls\": " << stats.draw_calls << ",\n";
  js << "    \"instances_skipped\": " << stats.instances_skipped << ",\n";
  js << "    \"triangles_submitted\": " << stats.triangles_submitted << ",\n";
  js << "    \"triangles_culled\": " << stats.triangles_culled << ",\n";
  js << "    \"triangles_clipped\": " << stats.triangles_clipped << ",\n";
  js << "    \"triangles_rasterized\": " << stats.triangles_rasterized << ",\n";
  js << "    \"pixels_shaded\": " << stats.pixels_shaded << ",\n";
  js << "    \"pixels_discarded_masked\": " << stats.pixels_discarded_masked << ",\n";
  js << "    \"overlay_draws\": " << stats.overlay_draws << ",\n";
  js << "    \"overlay_pixels\": " << stats.overlay_pixels << ",\n";
  js << "    \"render_ms\": " << stats.render_ms << ",\n";
  js << "    \"scene_build_ms\": " << build_ms << ",\n";
  js << "    \"total_ms\": " << total_ms << ",\n";
  js << "    \"rss_mb\": " << current_rss_mb() << ",\n";
  js << "    \"peak_rss_mb\": " << peak_rss_mb() << "\n";
  js << "  }\n";
  js << "}\n";
  const std::string stats_text = js.str();
  if (!args.stats.empty()) {
    if (!s3d::write_text_file(args.stats, stats_text, &error)) {
      std::fprintf(stderr, "stats write error: %s\n", error.c_str());
      return 1;
    }
  }
  if (args.probe_x >= 0 && args.probe_y >= 0) {
    std::fprintf(stderr, "probe (%d,%d): %zu fragment hits\n", args.probe_x, args.probe_y,
                 stats.probe_hits.size());
    for (const s3d::ProbeHit& h : stats.probe_hits) {
      std::fprintf(stderr, "  z=%.6f %-11s actor=%s prim=%d material=%s\n", h.z_ndc01,
                   s3d::blend_mode_name(h.blend), h.actor_id.c_str(), h.primitive,
                   h.material.c_str());
    }
  }
  if (args.print_stats) std::fputs(stats_text.c_str(), stdout);
  else {
    std::printf("wrote %s (%ux%u) draws=%llu tris=%llu rasterized=%llu overlay_draws=%llu "
                "render_ms=%.1f rss_mb=%.0f\n",
                args.out.c_str(), args.width, args.height,
                static_cast<unsigned long long>(stats.draw_calls),
                static_cast<unsigned long long>(stats.triangles_submitted),
                static_cast<unsigned long long>(stats.triangles_rasterized),
                static_cast<unsigned long long>(stats.overlay_draws), stats.render_ms,
                current_rss_mb());
  }
  return 0;
}
