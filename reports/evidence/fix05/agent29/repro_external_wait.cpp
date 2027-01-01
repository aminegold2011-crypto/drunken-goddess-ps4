// fix05 helper agent-29: host reproduction of the non-movie external wait
// stall introduced by the fix05 routing policy (a39) on top of 50a60f91.
//
// Before a39, RuntimeEngine used the default ScriptRunPolicy
// (auto_resume_external = true). a39 sets auto_resume_external = false and
// only wait_fullscreen_movie is resolved by MoviePresentationService::tick().
// Recovered scripts that wait on wait_pick_key_items / wait_select_glass /
// wait_camera_fade / wait_event have no resolver in src/ps4_app, so they now
// remain WaitingExternal forever.
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <string>
#include <vector>

#include "ps4_app/runtime_engine.h"

namespace {

struct Case {
  const char* script;
  const char* expected_wait;
};

}  // namespace

int main() {
  const std::vector<Case> cases = {
      {"/Game/Bacchus/EventScript/Event/EVENT_110/CS_EVENT_110_00",
       "wait_pick_key_items"},
      {"/Game/Bacchus/EventScript/Event/EVENT_GoddessFragment/"
       "CS_EVENT_GoddessFragment_00",
       "wait_pick_key_items"},
      {"/Game/Bacchus/EventScript/Battle/CS_Battle_Glass_Wait_Select",
       "wait_select_glass"},
      {"/Game/Bacchus/EventScript/Event/EVENT_000/CS_EVENT_000_01",
       "wait_select_glass"},
      {"/Game/Bacchus/EventScript/Event/EVENT_230/CS_EVENT_230_00",
       "wait_select_glass"},
      {"/Game/Bacchus/EventScript/Search/CS_Search_BarDrink",
       "wait_select_glass"},
      {"/Game/Bacchus/EventScript/Event/EVENT_040/CS_EVENT_040_01",
       "wait_camera_fade"},
      {"/Game/Bacchus/EventScript/Event/EVENT_070/CS_EVENT_070_01",
       "wait_camera_fade"},
      {"/Game/Bacchus/EventScript/Event/EVENT_220/CS_EVENT_220_01",
       "wait_camera_fade"},
      {"/Game/Bacchus/EventScript/Event/EVENT_000/CS_EVENT_000_00",
       "wait_event"},
  };

  const std::filesystem::path tmp =
      std::filesystem::temp_directory_path() / "fix05_a29_external_wait";
  std::error_code ec;
  std::filesystem::remove_all(tmp, ec);
  std::filesystem::create_directories(tmp, ec);

  dg::ps4app::RuntimeEngineConfig config;
  config.repo_root = "C:/dgps4-a29/repo";
  config.save_root = (tmp / "save").generic_string();
  config.language = "en";
  config.system_language = "en";
  config.skip_splash = true;
  config.write_boot_outputs = false;
  config.allow_missing_assets = true;
  config.viewport_width = 1280;
  config.viewport_height = 720;
  config.enable_boot_slice = false;
  config.enable_ui = false;
  config.enable_gameplay = false;
  config.enable_persistence = false;
  config.enable_assets = false;
  config.enable_audio = false;
  config.enable_input = false;
  config.enable_video = false;
  config.enable_overlay_render = false;

  dg::ps4app::RuntimeEngine engine(config);
  std::string error;
  if (!engine.initialize(&error)) {
    std::printf("initialize failed: %s\n", error.c_str());
    return 2;
  }
  if (!engine.start(&error)) {
    std::printf("start failed: %s\n", error.c_str());
    return 2;
  }
  const dg::ps4app::RuntimeEngineStatus boot = engine.status();
  std::printf(
      "engine: story_loaded=%d scripts=%zu movie_routing_enabled=%d "
      "video_manifest_loaded=%d\n",
      boot.story_loaded ? 1 : 0, boot.story_script_count,
      boot.movie_routing_enabled ? 1 : 0, boot.video_manifest_loaded ? 1 : 0);

  int stalled = 0;
  for (const Case& c : cases) {
    error.clear();
    const bool ran = engine.runStoryScript(c.script, &error);
    const dg::ps4app::RuntimeEngineStatus after = engine.status();
    const std::uint64_t finished_before = after.story_scripts_finished;
    for (int i = 0; i < 600; ++i) {
      engine.tick(1.0 / 60.0);
    }
    const dg::ps4app::RuntimeEngineStatus end = engine.status();
    const bool still_waiting = end.story_waiting_external;
    if (still_waiting) {
      ++stalled;
    }
    std::printf(
        "case: script=%s expected_wait=%s ran=%d err='%s' "
        "after_run[waiting=%d reason=%s finished=%llu] "
        "after_600_ticks[waiting=%d reason=%s finished=%llu] "
        "progressed_or_resolved=%s\n",
        c.script, c.expected_wait, ran ? 1 : 0, error.c_str(),
        after.story_waiting_external ? 1 : 0, after.story_wait_reason.c_str(),
        static_cast<unsigned long long>(finished_before),
        still_waiting ? 1 : 0, end.story_wait_reason.c_str(),
        static_cast<unsigned long long>(end.story_scripts_finished),
        end.story_waiting_external ? "NO(stalled)" : "yes");
  }
  std::printf("summary: stalled=%d/%zu\n", stalled, cases.size());
  return stalled == 0 ? 0 : 1;
}
