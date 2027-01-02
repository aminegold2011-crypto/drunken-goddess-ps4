// fix04 host probe: drives RuntimeEngine::initialize against the packaged
// uroot assets and reports process memory plus resulting RuntimeEngineStatus.
#include "ps4_app/runtime_engine.h"

#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <string>

#if defined(_WIN32)
#include <windows.h>
#include <psapi.h>
#endif

namespace {

void reportMem(const char* tag) {
#if defined(_WIN32)
  PROCESS_MEMORY_COUNTERS_EX pmc{};
  if (GetProcessMemoryInfo(GetCurrentProcess(),
                           reinterpret_cast<PROCESS_MEMORY_COUNTERS*>(&pmc),
                           sizeof(pmc))) {
    std::printf("[MEM] %-24s ws=%7.1f MB peak=%7.1f MB private=%7.1f MB\n",
                tag, pmc.WorkingSetSize / 1048576.0,
                pmc.PeakWorkingSetSize / 1048576.0,
                pmc.PrivateUsage / 1048576.0);
  }
#endif
}

}  // namespace

int main(int argc, char** argv) {
  if (argc < 4) {
    std::fprintf(stderr,
                 "usage: %s REPO_ROOT ASSET_ROOT MOVIES_MANIFEST [SAVE_ROOT]\n",
                 argv[0]);
    return 2;
  }
  const std::string repo_root = argv[1];
  const std::string asset_root = argv[2];
  const std::string movies = argv[3];
  const std::string save_root =
      argc > 4 ? argv[4] : (std::string(argv[1]) + "_save");

  reportMem("before-config");

  dg::ps4app::RuntimeEngineConfig config;
  config.repo_root = repo_root;
  config.asset_root = asset_root;
  config.movies_manifest_path = movies;
  config.save_root = save_root;
  config.language = "en";
  config.system_language.clear();
  config.select_language = "";
  config.viewport_width = 1280;
  config.viewport_height = 720;
  config.write_boot_outputs = false;
  config.replay_boot_flow = false;
  config.allow_missing_assets = false;
  config.enable_boot_slice = true;
  config.enable_ui = true;
  config.enable_story = true;
  config.enable_gameplay = true;
  config.enable_persistence = true;
  config.enable_assets = true;
  config.enable_audio = true;
  config.enable_input = true;
  config.enable_video = true;
  config.enable_overlay_render = true;

  dg::ps4app::RuntimeEngine engine(std::move(config));
  reportMem("before-initialize");

  const auto t0 = std::chrono::steady_clock::now();
  std::string error;
  bool ok = false;
  try {
    ok = engine.initialize(&error);
  } catch (const std::exception& exc) {
    std::printf("INIT_EXCEPTION type=std::exception what=%s\n", exc.what());
    reportMem("after-exception");
    return 3;
  }
  const auto t1 = std::chrono::steady_clock::now();
  const double seconds = std::chrono::duration<double>(t1 - t0).count();
  reportMem("after-initialize");

  std::printf("initialize ok=%d seconds=%.2f error=%s\n", ok ? 1 : 0,
              seconds, error.c_str());
  const dg::ps4app::RuntimeEngineStatus& st = engine.status();
  std::printf(
      "status initialized=%d assets_mounted=%d entries=%llu packs=%zu "
      "pack_bytes=%llu fonts=%d textures=%d ui=%d screens=%zu scenarios=%zu "
      "story=%d scripts=%zu gameplay_round=%d audio=%d cues=%zu video=%d "
      "movies=%zu input=%d notes=%zu\n",
      st.initialized ? 1 : 0, st.assets_mounted ? 1 : 0,
      static_cast<unsigned long long>(st.asset_entries),
      st.asset_pack_count,
      static_cast<unsigned long long>(st.asset_pack_bytes),
      st.font_atlas_loaded ? 1 : 0, st.texture_library_open ? 1 : 0,
      st.ui_loaded ? 1 : 0, st.ui_screen_count, st.ui_scenario_count,
      st.story_loaded ? 1 : 0, st.story_script_count,
      st.gameplay_round_ran ? 1 : 0, st.audio_manifest_loaded ? 1 : 0,
      st.audio_cue_count, st.video_manifest_loaded ? 1 : 0,
      st.video_movie_count, st.input_ready ? 1 : 0, st.notes.size());
  for (const auto& note : st.notes) {
    std::printf("note: %s\n", note.c_str());
  }
  if (ok) {
    engine.shutdown();
    reportMem("after-shutdown");
  }
  return ok ? 0 : 1;
}
