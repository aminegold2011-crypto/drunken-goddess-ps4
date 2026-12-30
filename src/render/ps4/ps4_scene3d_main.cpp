// PS4 GNM 3D scene driver (task p23).
//
// Loads the recovered bar scene manifest (analysis/rendering/scene_manifest.json),
// the converted x08 runtime assets (GLB meshes + material JSONs) and optionally
// the x09 flipbook manifest + raw RGBA8 atlas payloads, builds the shared GNM 3D
// render plan (src/render/ps4/gnm_scene3d.cpp) and executes it through the real
// OpenGNM sink (gnm_scene3d_ps4.cpp): colour + depth clear, ordered opaque /
// masked / translucent / additive indexed 3D draws with six-stream 64-byte
// Gnm3DVertex fetch and 160-byte constants, then screen-space flipbook/cut-in
// overlays through the dg_2d pipeline, submitted with VideoOut flips.
//
// On a host build createGnmScene3DSink() resolves to the nullptr stub and the
// program prints the hook error and exits 2 (same convention as
// dg_ps4_firstlight). Runtime assets on console are expected under
// /app0/assets/... (or wherever --assets-root / --flipbook-payload-root point);
// shaders default to /app0/assets/shaders.
// Exit codes: 0 success, 1 bad arguments or asset load failure, 2 GNM sink init
// failed, 3 a frame execution failed.
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <utility>
#include <vector>

#include "render/ps4/gnm_scene3d.h"
#include "render/ps4/gnm_scene3d_ps4.h"
#include "render/scene3d/scene3d.h"
#include "render/scene3d/scene_build.h"

namespace s3d = dg::render::scene3d;

namespace {

struct Args {
  std::string assets_root;
  std::string scene = "analysis/rendering/scene_manifest.json";
  std::string flipbooks;
  std::string flipbook_payload_root;
  std::string shader_dir = "/app0/assets/shaders";
  std::string overlay_spec;
  std::string map_filter;
  std::uint32_t width = 1920;
  std::uint32_t height = 1080;
  int frames = 2;
  int fam_frame = -1;
  bool no_cull = false;
  bool no_overrides = false;
  float clear[3] = {0.0f, 0.0f, 0.0f};
};

void usage() {
  std::fprintf(stderr,
               "usage: dg_ps4_scene3d --assets-root <x08 runtime> [--scene <scene_manifest.json>]\n"
               "       [--flipbooks <flipbook_manifest.json> --flipbook-payload-root <x09 out>]\n"
               "       [--fam-frame N] [--overlay <flipbook_id>:<frame>] [--map <substring>]\n"
               "       [--width N --height N] [--frames N] [--shader-dir <dir>]\n"
               "       [--clear r,g,b] [--no-cull] [--no-overrides]\n");
}

bool parse_args(int argc, char** argv, Args* a) {
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    auto next = [&](const char* name) -> const char* {
      if (i + 1 >= argc) {
        std::fprintf(stderr, "missing value for %s\n", name);
        std::exit(1);
      }
      return argv[++i];
    };
    if (arg == "--assets-root") a->assets_root = next("--assets-root");
    else if (arg == "--scene") a->scene = next("--scene");
    else if (arg == "--flipbooks") a->flipbooks = next("--flipbooks");
    else if (arg == "--flipbook-payload-root") a->flipbook_payload_root = next("--flipbook-payload-root");
    else if (arg == "--shader-dir") a->shader_dir = next("--shader-dir");
    else if (arg == "--overlay") a->overlay_spec = next("--overlay");
    else if (arg == "--map") a->map_filter = next("--map");
    else if (arg == "--width") a->width = static_cast<std::uint32_t>(std::strtoul(next("--width"), nullptr, 10));
    else if (arg == "--height") a->height = static_cast<std::uint32_t>(std::strtoul(next("--height"), nullptr, 10));
    else if (arg == "--frames") a->frames = static_cast<int>(std::strtol(next("--frames"), nullptr, 10));
    else if (arg == "--fam-frame") a->fam_frame = static_cast<int>(std::strtol(next("--fam-frame"), nullptr, 10));
    else if (arg == "--no-cull") a->no_cull = true;
    else if (arg == "--no-overrides") a->no_overrides = true;
    else if (arg == "--clear") {
      float r = 0.0f, g = 0.0f, b = 0.0f;
      if (std::sscanf(next("--clear"), "%f,%f,%f", &r, &g, &b) != 3) {
        std::fprintf(stderr, "--clear expects r,g,b\n");
        return false;
      }
      a->clear[0] = r;
      a->clear[1] = g;
      a->clear[2] = b;
    } else if (arg == "--help" || arg == "-h") {
      usage();
      std::exit(0);
    } else {
      std::fprintf(stderr, "unknown argument: %s\n", arg.c_str());
      return false;
    }
  }
  if (a->assets_root.empty()) {
    usage();
    return false;
  }
  if (a->width == 0 || a->height == 0 || a->width > 16384 || a->height > 16384) {
    std::fprintf(stderr, "invalid frame dimensions %ux%u\n", a->width, a->height);
    return false;
  }
  if (a->frames <= 0) {
    std::fprintf(stderr, "--frames must be positive\n");
    return false;
  }
  return true;
}

}  // namespace

int main(int argc, char** argv) {
  Args args;
  if (!parse_args(argc, argv, &args)) return 1;

  std::string error;
  s3d::SceneManifest manifest;
  if (!s3d::load_scene_manifest(args.scene, &manifest, &error)) {
    std::printf("scene3d: scene manifest error: %s\n", error.c_str());
    return 1;
  }

  s3d::FlipbookLibrary flipbooks;
  s3d::AtlasCache atlas;
  atlas.payload_root = args.flipbook_payload_root;
  const bool want_flipbooks = args.fam_frame >= 0 || !args.overlay_spec.empty();
  if (want_flipbooks) {
    if (args.flipbooks.empty() || args.flipbook_payload_root.empty()) {
      std::printf("scene3d: flipbook overlays need --flipbooks and --flipbook-payload-root\n");
      return 1;
    }
    if (!flipbooks.load_manifest(args.flipbooks, &error)) {
      std::printf("scene3d: flipbook manifest error: %s\n", error.c_str());
      return 1;
    }
  }

  s3d::SceneAssetCache cache;
  if (!cache.init(args.assets_root, &error)) {
    std::printf("scene3d: material library error: %s\n", error.c_str());
    return 1;
  }

  s3d::SceneBuildOptions build_opts;
  build_opts.map_filter = args.map_filter;
  build_opts.apply_material_overrides = !args.no_overrides;
  s3d::BuiltScene scene;
  if (!s3d::build_scene_draws(manifest, cache, manifest.camera, build_opts, &scene, &error)) {
    std::printf("scene3d: scene build error: %s\n", error.c_str());
    return 1;
  }

  std::vector<std::pair<std::string, int>> explicit_overlays;
  if (!args.overlay_spec.empty()) {
    const std::size_t colon = args.overlay_spec.rfind(':');
    if (colon == std::string::npos) {
      std::printf("scene3d: --overlay expects <flipbook_id>:<frame>\n");
      return 1;
    }
    explicit_overlays.emplace_back(args.overlay_spec.substr(0, colon),
                                   std::atoi(args.overlay_spec.substr(colon + 1).c_str()));
  }
  std::vector<s3d::OverlayDraw> overlays;
  const bool add_fam = args.fam_frame >= 0;
  if (add_fam || !explicit_overlays.empty()) {
    if (!s3d::build_scene_overlays(flipbooks, add_fam, add_fam ? args.fam_frame : 0,
                                   explicit_overlays, args.width, args.height, &atlas, &overlays,
                                   &error)) {
      std::printf("scene3d: overlay error: %s\n", error.c_str());
      return 1;
    }
  }

  s3d::Gnm3DPlanOptions popts;
  popts.width = args.width;
  popts.height = args.height;
  popts.clear_rgba[0] = args.clear[0];
  popts.clear_rgba[1] = args.clear[1];
  popts.clear_rgba[2] = args.clear[2];
  popts.clear_rgba[3] = 1.0f;
  popts.depth_clear = 1.0f;
  popts.cull_backface = !args.no_cull;
  popts.depth_test = true;

  s3d::Gnm3DPlan plan;
  if (!s3d::build_gnm_scene3d_plan(scene.draws, overlays, manifest.camera, popts, &plan,
                                   &error)) {
    std::printf("scene3d: plan error: %s\n", error.c_str());
    return 1;
  }
  const s3d::Gnm3DPlanStats& ps = plan.stats;
  std::printf("scene3d: plan %ux%u draws=%zu (opaque=%zu masked=%zu translucent=%zu "
              "additive=%zu; pass1=%zu pass2=%zu) overlays=%zu skipped=%zu meshes=%zu "
              "textures=%zu camera=%s\n",
              plan.frame.width, plan.frame.height, ps.draws, ps.draws_opaque,
              ps.draws_masked, ps.draws_translucent, ps.draws_additive, ps.first_pass_draws,
              ps.second_pass_draws, ps.overlay_draws, ps.instances_skipped, ps.unique_meshes,
              ps.unique_textures, manifest.camera.name.c_str());
  std::printf("scene3d: gnm resources mesh_v=%llu B mesh_i=%llu B textures=%llu B fallback=%llu B "
              "logical=%llu B constants=%llu B descriptors=%llu B\n",
              static_cast<unsigned long long>(ps.mesh_vertex_bytes),
              static_cast<unsigned long long>(ps.mesh_index_bytes),
              static_cast<unsigned long long>(ps.texture_bytes),
              static_cast<unsigned long long>(ps.fallback_texture_bytes),
              static_cast<unsigned long long>(ps.logical_gpu_bytes),
              static_cast<unsigned long long>(ps.constants_bytes_total),
              static_cast<unsigned long long>(ps.descriptor_bytes_total));

  s3d::GnmScene3DDeviceConfig config;
  config.width = args.width;
  config.height = args.height;
  config.shader_dir = args.shader_dir;
  std::unique_ptr<s3d::GnmScene3DSink> sink = s3d::createGnmScene3DSink(config, &error);
  if (!sink) {
    std::printf("scene3d: createGnmScene3DSink(%ux%u, shaders=%s) failed: %s\n", args.width,
                args.height, args.shader_dir.c_str(), error.c_str());
    return 2;
  }

  for (int frame = 0; frame < args.frames; ++frame) {
    const auto t0 = std::chrono::steady_clock::now();
    if (!s3d::execute_gnm_scene3d_plan(*sink, plan, &error)) {
      std::printf("scene3d: frame %d failed: %s\n", frame, error.c_str());
      return 3;
    }
    const auto t1 = std::chrono::steady_clock::now();
    const double ms = std::chrono::duration<double, std::milli>(t1 - t0).count();
    std::printf("scene3d: frame %d presented (draws=%zu overlays=%zu execute_ms=%.2f)\n", frame,
                plan.draws.size(), plan.overlays.size(), ms);
  }
  std::printf("scene3d: RESULT PASS frames=%d draws=%zu overlays=%zu\n", args.frames,
              plan.draws.size(), plan.overlays.size());
  return 0;
}
