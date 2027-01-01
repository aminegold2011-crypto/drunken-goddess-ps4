// P08-C host runtime probe (agent-32, par08 helper).
//
// Instantiates the PS4 RuntimeEngine host composition against the pinned
// candidate worktree and runs the original EventScripts that contain P08-C
// commands (ShowEnding / HideEnding / PlayStaffRoll / ShowDeathCall /
// HideDeathCall / ShowTipsList / MarkTipAcquired / MarkPaintingSeen /
// RecordOneNight / AchieveEnding). Records the observable RuntimeEngineStatus
// before/after each script so the report can show whether the composed PS4
// runtime reacted to those commands (UI scenario/screen, dispatches, routed
// events, persistence saves) or not.
//
// Read-only: no candidate files are modified.
#include <cstdint>
#include <cstdio>
#include <string>
#include <vector>

#include "ps4_app/runtime_engine.h"

namespace {

using dg::ps4app::RuntimeEngine;
using dg::ps4app::RuntimeEngineConfig;
using dg::ps4app::RuntimeEngineStatus;
using dg::ps4app::RuntimeFlowState;

std::string esc(const std::string& s) {
  std::string out;
  for (char c : s) {
    if (c == '"' || c == '\\') {
      out.push_back('\\');
      out.push_back(c);
    } else if (c == '\n') {
      out += "\\n";
    } else {
      out.push_back(c);
    }
  }
  return out;
}

void printState(const char* tag, const char* script, const RuntimeEngine& engine,
                const std::string& error) {
  const RuntimeEngineStatus& s = engine.status();
  std::printf(
      "{\"tag\":\"%s\",\"script\":\"%s\",\"run_ok\":%s,\"error\":\"%s\","
      "\"story_scripts_run\":%llu,\"story_events_routed\":%llu,"
      "\"story_last_script\":\"%s\",\"story_last_error\":\"%s\","
      "\"ui_loaded\":%s,\"ui_scenario\":\"%s\",\"ui_top_asset\":\"%s\","
      "\"ui_stack_depth\":%d,\"ui_dispatches\":%llu,"
      "\"persistence_saves\":%llu,\"persistence_loads\":%llu,"
      "\"current_state\":\"%s\",\"overlay_frames\":%llu}\n",
      tag, esc(script).c_str(), error.empty() ? "true" : "false",
      esc(error).c_str(), static_cast<unsigned long long>(s.story_scripts_run),
      static_cast<unsigned long long>(s.story_events_routed),
      esc(s.story_last_script).c_str(), esc(s.story_last_error).c_str(),
      s.ui_loaded ? "true" : "false", esc(s.ui_scenario).c_str(),
      esc(s.ui_top_asset).c_str(), s.ui_stack_depth,
      static_cast<unsigned long long>(s.ui_dispatches),
      static_cast<unsigned long long>(s.persistence_saves),
      static_cast<unsigned long long>(s.persistence_loads),
      esc(dg::ps4app::runtimeFlowStateName(engine.currentState())).c_str(),
      static_cast<unsigned long long>(s.overlay_rendered_frames));
}

}  // namespace

int main(int argc, char** argv) {
  if (argc < 3) {
    std::fprintf(stderr, "usage: %s <repo_root> <save_root>\n", argv[0]);
    return 2;
  }
  RuntimeEngineConfig config;
  config.repo_root = argv[1];
  config.save_root = argv[2];
  config.language = "en";
  config.system_language = "en";
  config.skip_splash = true;
  config.write_boot_outputs = false;
  config.allow_missing_assets = true;
  config.viewport_width = 1280;
  config.viewport_height = 720;
  std::uint64_t fake_clock = 1'000'000'000ULL;
  config.state_clock = [&fake_clock]() -> std::uint64_t {
    fake_clock += 1'000'000ULL;
    return fake_clock;
  };

  RuntimeEngine engine(config);
  std::string error;
  const bool init_ok = engine.initialize(&error);
  {
    const RuntimeEngineStatus& s = engine.status();
    std::printf(
        "{\"tag\":\"init\",\"run_ok\":%s,\"error\":\"%s\","
        "\"ui_loaded\":%s,\"ui_screen_count\":%zu,\"ui_scenario_count\":%zu,"
        "\"ui_rule_count\":%zu,\"ui_scenario\":\"%s\",\"ui_top_asset\":\"%s\","
        "\"ui_stack_depth\":%d,\"ui_dispatches\":%llu,\"story_loaded\":%s,"
        "\"story_script_count\":%zu,\"assets_mounted\":%s,\"asset_entries\":%llu,"
        "\"overlay_real_assets\":%s,\"notes\":%zu,\"current_state\":\"%s\"}\n",
        init_ok ? "true" : "false", esc(error).c_str(),
        s.ui_loaded ? "true" : "false", s.ui_screen_count,
        s.ui_scenario_count, s.ui_rule_count, esc(s.ui_scenario).c_str(),
        esc(s.ui_top_asset).c_str(), s.ui_stack_depth,
        static_cast<unsigned long long>(s.ui_dispatches),
        s.story_loaded ? "true" : "false", s.story_script_count,
        s.assets_mounted ? "true" : "false",
        static_cast<unsigned long long>(s.asset_entries),
        s.overlay_real_assets ? "true" : "false", s.notes.size(),
        esc(dg::ps4app::runtimeFlowStateName(engine.currentState())).c_str());
    for (const std::string& note : s.notes) {
      std::printf("{\"tag\":\"init_note\",\"note\":\"%s\"}\n",
                  esc(note).c_str());
    }
  }
  if (!init_ok) {
    return 1;
  }

  // Story scripts of interest (P08-C command coverage across end/credits/tips).
  const std::vector<std::string> scripts = {
      "/Game/Bacchus/EventScript/Event/EVENT_END02/CS_EVENT_END02_00",
      "/Game/Bacchus/EventScript/Event/EVENT_END05/CS_EVENT_END05_00",
      "/Game/Bacchus/EventScript/Event/EVENT_END10/CS_EVENT_END10_00",
      "/Game/Bacchus/EventScript/Event/EVENT_100/CS_EVENT_100_00",
      "/Game/Bacchus/EventScript/Battle/CS_Battle_GameOver",
      "/Game/Bacchus/EventScript/Search/CS_Search_Tips",
      "/Game/Bacchus/EventScript/Search/Painting/CS_Search_Painting_Bar",
      "/Game/Bacchus/EventScript/Event/EVENT_090/CS_EVENT_090_00",
  };
  for (const std::string& script : scripts) {
    error.clear();
    (void)engine.runStoryScript(script, &error);
    printState("run", script.c_str(), engine, error);
  }

  // Explicit runtime state surface: which states can enter() reach?
  struct StateProbe {
    const char* name;
    RuntimeFlowState state;
  };
  const StateProbe probes[] = {
      {"title", RuntimeFlowState::Title},
      {"menu", RuntimeFlowState::Menu},
      {"bar", RuntimeFlowState::Bar},
      {"search", RuntimeFlowState::Search},
      {"result", RuntimeFlowState::Result},
      {"pause", RuntimeFlowState::Pause},
      {"settings", RuntimeFlowState::Settings},
      {"save_load", RuntimeFlowState::SaveLoad},
  };
  for (const StateProbe& probe : probes) {
    const bool ok = engine.enter(probe.state, "p08c_probe", "p08c_probe");
    std::printf("{\"tag\":\"enter\",\"state\":\"%s\",\"enter_ok\":%s}\n",
                probe.name, ok ? "true" : "false");
  }

  engine.shutdown();
  std::printf("{\"tag\":\"shutdown\",\"shutdown\":%s,\"current_state\":\"%s\"}\n",
              engine.status().shutdown ? "true" : "false",
              esc(dg::ps4app::runtimeFlowStateName(engine.currentState()))
                  .c_str());
  return 0;
}
