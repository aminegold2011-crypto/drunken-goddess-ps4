// par01 owner P01-E host probe: startup -> first rendered title frame.
// Mirrors src/ps4_app/ps4_entry.cpp RuntimeEngineConfig (allow_missing_assets=false,
// viewport default 1280x720, language en, skip_splash=true, write_boot_outputs=false)
// but runs on host with the extracted canonical /app0 (uroot) and the host
// SoftwareQuadSink fallback because the entry's explicit overlay callback targets
// PS4 GNM (D04RenderSink), unavailable on Windows.
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <string>

#include "ps4_app/runtime_engine.h"
#include "ui/software_quad_sink.h"

using Clock = std::chrono::steady_clock;
static double ms_since(Clock::time_point t0) {
  return std::chrono::duration<double, std::milli>(Clock::now() - t0).count();
}

int main(int argc, char** argv) {
  if (argc < 5) {
    std::fprintf(stderr, "usage: %s <repo_root> <asset_root> <save_root> <out_dir> [width height]\n", argv[0]);
    return 2;
  }
  const std::string repo_root = argv[1];
  const std::string asset_root = argv[2];
  const std::string save_root = argv[3];
  const std::string out_dir = argv[4];
  const std::uint32_t width = argc >= 7 ? static_cast<std::uint32_t>(std::atoi(argv[5])) : 1280;
  const std::uint32_t height = argc >= 7 ? static_cast<std::uint32_t>(std::atoi(argv[6])) : 720;
  std::filesystem::create_directories(out_dir);

  dg::ps4app::RuntimeEngineConfig cfg;
  cfg.repo_root = repo_root;
  cfg.asset_root = asset_root;
  cfg.save_root = save_root;
  cfg.movies_manifest_path = repo_root + "/movies/prepared_movies_manifest.json";
  cfg.viewport_width = width;
  cfg.viewport_height = height;
  cfg.language = "en";
  cfg.system_language = "en";
  cfg.write_boot_outputs = false;
  cfg.replay_boot_flow = false;
  cfg.skip_splash = true;
  cfg.allow_missing_assets = false;

  dg::ps4app::RuntimeEngine engine(cfg);
  std::string err;

  auto t_init0 = Clock::now();
  const bool init_ok = engine.initialize(&err);
  const double init_ms = ms_since(t_init0);
  auto st = engine.status();
  std::printf("config viewport=%ux%u allow_missing_assets=false language=en skip_splash=true overlay_callback=empty(EngineSoftwareQuadSink)\n", width, height);
  std::printf("initialize ok=%d ms=%.3f err=%s\n", init_ok ? 1 : 0, init_ms, err.c_str());
  std::printf("  assets_mounted=%d entries=%llu font_atlas=%d texture_lib=%d overlay_real_assets=%d ui=%d screens=%zu scenarios=%zu rules=%zu story=%d scripts=%zu audio=%d cues=%zu video=%d movies=%zu input=%d persist=%d notes=%zu\n",
              st.assets_mounted ? 1 : 0, (unsigned long long)st.asset_entries,
              st.font_atlas_loaded ? 1 : 0, st.texture_library_open ? 1 : 0,
              st.overlay_real_assets ? 1 : 0, st.ui_loaded ? 1 : 0,
              st.ui_screen_count, st.ui_scenario_count, st.ui_rule_count,
              st.story_loaded ? 1 : 0, st.story_script_count,
              st.audio_manifest_loaded ? 1 : 0, st.audio_cue_count,
              st.video_manifest_loaded ? 1 : 0, st.video_movie_count,
              st.input_ready ? 1 : 0, st.persistence_ready ? 1 : 0, st.notes.size());
  for (const auto& n : st.notes) std::printf("  note=%s\n", n.c_str());
  if (!init_ok) return 1;

  err.clear();
  auto t_start0 = Clock::now();
  const bool start_ok = engine.start(&err);
  const double start_ms = ms_since(t_start0);
  st = engine.status();
  std::printf("start ok=%d ms=%.3f err=%s\n", start_ok ? 1 : 0, start_ms, err.c_str());
  std::printf("  boot_slice_ok=%d reached_title=%d boot_phase=%s boot_ticks=%d boot_language=%s boot_logo_uri=%s boot_error=%s ui_scenario=%s ui_stack_depth=%d top_asset=%s\n",
              st.boot_slice_ok ? 1 : 0, st.boot_reached_title ? 1 : 0, st.boot_phase.c_str(),
              st.boot_ticks, st.boot_language.c_str(), st.boot_logo_uri.c_str(),
              st.boot_error.c_str(), st.ui_scenario.c_str(), st.ui_stack_depth,
              st.ui_top_asset.c_str());
  std::printf("  frames_after_start=%llu overlay_callback_frames=%llu overlay_rendered_frames=%llu overlay_draw_calls=%llu\n",
              (unsigned long long)st.frames, (unsigned long long)st.overlay_callback_frames,
              (unsigned long long)st.overlay_rendered_frames, (unsigned long long)st.overlay_draw_calls);
  if (!start_ok) return 1;

  for (int i = 1; i <= 3; ++i) {
    auto t0 = Clock::now();
    err.clear();
    const bool tick_ok = engine.tick(1.0 / 60.0);
    const double tick_ms = ms_since(t0);
    auto s = engine.status();
    auto tr0 = Clock::now();
    err.clear();
    dg::ui::SoftwareQuadSink sink(width, height);
    const bool ov_ok = engine.renderOverlay(sink, &err);
    const double ov_ms = ms_since(tr0);
    auto s2 = engine.status();
    // non-clear pixel count + mean luma
    const auto& px = sink.pixels();
    std::uint64_t nonbg = 0, sum = 0;
    for (std::size_t p = 0; p + 3 < px.size(); p += 4) {
      const std::uint32_t v = (px[p] << 16) | (px[p + 1] << 8) | px[p + 2];
      if (px[p + 3] != 0 && v != 0x101018u) ++nonbg;
      sum += (px[p] + px[p + 1] + px[p + 2]) / 3;
    }
    const double mean_luma = px.empty() ? 0.0 : double(sum) / double(px.size() / 4);
    const auto cur_state = engine.currentState();
    std::printf("tick %d ok=%d ms=%.3f state=%s frames=%llu elapsed_s=%.4f | own_renderOverlay ok=%d ms=%.3f draws=%llu fnv1a64=%016llx nonbg=%llu/%.0f mean_luma=%.3f err=%s | engine_default overlay_rendered_frames=%llu overlay_draw_calls=%llu\n",
                i, tick_ok ? 1 : 0, tick_ms, dg::ps4app::runtimeFlowStateName(cur_state),
                (unsigned long long)s.frames, s.elapsed_seconds,
                ov_ok ? 1 : 0, ov_ms, (unsigned long long)sink.draw_calls(),
                (unsigned long long)sink.fnv1a64(), (unsigned long long)nonbg,
                double(px.size() / 4), mean_luma, err.c_str(),
                (unsigned long long)s2.overlay_rendered_frames,
                (unsigned long long)s2.overlay_draw_calls);
    if (i == 1 && ov_ok) {
      const std::string ppm = out_dir + "/first_title_frame_" + std::to_string(width) + "x" + std::to_string(height) + ".ppm";
      const bool wrote = sink.write_ppm(ppm);
      std::printf("  wrote_first_frame=%d path=%s\n", wrote ? 1 : 0, ppm.c_str());
    }
  }
  auto ts0 = Clock::now();
  engine.shutdown();
  std::printf("shutdown ms=%.3f initialized=%d running=%d shutdown=%d\n", ms_since(ts0),
              engine.initialized() ? 1 : 0, engine.running() ? 1 : 0, engine.status().shutdown ? 1 : 0);
  return 0;
}
