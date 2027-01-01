// p28 host real-flow integration test (agent-9 helper slice).
//
// Drives the REAL recovered host runtime modules through the nine canonical
// p28 flow states and records each observed transition with the real
// RuntimeStateTelemetry observer (src/ps4_app/runtime_state_telemetry.{h,cpp}):
//
//   boot      dg::app::run_runtime_session full BootFlow (disk BCS save)
//   title     dg::app::run_runtime_session title + UiFlowRuntime "title"
//             (real extracted WB_Title layout via WidgetCatalog)
//   menu      UiFlowRuntime dispatch("title.new_game") -> difficulty_select
//             and apply_scenario("game_menu") (WB_GameMenu overlay)
//   bar       dg::gameplay::session::run_full_round_scenario() (recovered
//             full-round state machine trace) + scripted gameplay session
//   search    dg::gameplay::search_runtime::SearchRuntime start_search_from_win
//             + apply_scenario("search_mode") (WB_SearchMode)
//   result    SearchRuntime start_search_from_lose (Lose result state) +
//             apply_scenario("drink_result") (WB_MainGame_DrinkResult)
//   pause     scripted session opened_pause / pause_opens / trace state=pause
//   settings  scripted session opened_settings / settings_opens
//   save_load disk persistence boot -> reload roundtrip + ProfileSave
//             export/import roundtrip through SearchRuntime
//
// The test fails if any real module does not reach its expected state or if
// the telemetry observer does not emit 9 STATE records + STATE_SUMMARY
// coverage=9/9 missing=none through dg::core::Telemetry.
//
// Host-only: dg_runtime_app and the recovered host modules are only built for
// non-PS4 targets. No PS4 SDK headers, no original game files and no
// placeholder/fake assets are used.
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <string>
#include <system_error>
#include <vector>

#include "core/telemetry.h"
#include "dg/save/gameplay.hpp"
#include "gameplay/main_game_session.h"
#include "gameplay/search_runtime.h"
#include "ps4_app/runtime_state_telemetry.h"
#include "runtime/app_options.h"
#include "runtime/runtime_app.h"
#include "ui/flow/ui_flow_runtime.h"
#include "ui/runtime/ui_catalog.h"

#ifndef DG_RUNTIME_APP_REPO_ROOT
#define DG_RUNTIME_APP_REPO_ROOT "."
#endif

namespace {

using dg::app::AppBackend;
using dg::app::AppOptions;
using dg::app::RuntimeRunResult;
using dg::app::run_runtime_session;
using dg::ps4app::RuntimeFlowState;
using dg::ps4app::RuntimeStateEvent;
using dg::ps4app::RuntimeStateTelemetry;
using dg::ps4app::kRuntimeFlowStateCount;
using dg::ps4app::runtimeFlowStateName;

int g_failures = 0;

void reportFailure(const char* file, int line, const char* expression) {
  ++g_failures;
  std::printf("FAIL %s:%d: %s\n", file, line, expression);
}

#define CHECK(expr)                                 \
  do {                                              \
    if (!(expr)) {                                  \
      reportFailure(__FILE__, __LINE__, #expr);     \
    }                                               \
  } while (false)

#define CHECK_STR(actual, expected)                                    \
  do {                                                                 \
    const std::string a_ = (actual);                                   \
    const std::string e_ = (expected);                                 \
    if (a_ != e_) {                                                    \
      reportFailure(__FILE__, __LINE__, #actual " == " #expected);     \
      std::printf("  actual:   [%s]\n  expected: [%s]\n", a_.c_str(),  \
                  e_.c_str());                                         \
    }                                                                  \
  } while (false)

std::string repo_root() { return DG_RUNTIME_APP_REPO_ROOT; }

bool file_exists(const std::string& path) {
  std::error_code ec;
  return std::filesystem::is_regular_file(std::filesystem::path(path), ec);
}

bool write_text(const std::string& path, const std::string& text) {
  std::ofstream out(path, std::ios::binary | std::ios::trunc);
  if (!out) {
    return false;
  }
  out.write(text.data(), static_cast<std::streamsize>(text.size()));
  return out.good();
}

std::size_t count_lines_starting_with(const std::string& text,
                                      const std::string& prefix) {
  std::size_t count = 0;
  std::size_t start = 0;
  while (start <= text.size()) {
    const std::size_t end = text.find('\n', start);
    const std::string line =
        end == std::string::npos ? text.substr(start)
                                 : text.substr(start, end - start);
    if (line.compare(0, prefix.size(), prefix) == 0) {
      ++count;
    }
    if (end == std::string::npos) {
      break;
    }
    start = end + 1;
  }
  return count;
}

class TempDir {
 public:
  explicit TempDir(const std::string& tag) {
    static int counter = 0;
    const auto stamp =
        std::chrono::steady_clock::now().time_since_epoch().count();
    path_ = std::filesystem::temp_directory_path() /
            ("dg_ps4_real_flow_" + tag + "_" + std::to_string(stamp) + "_" +
             std::to_string(++counter));
    std::error_code ec;
    std::filesystem::create_directories(path_, ec);
  }
  ~TempDir() {
    std::error_code ec;
    std::filesystem::remove_all(path_, ec);
  }
  std::string file(const std::string& name) const {
    return (path_ / name).generic_string();
  }

 private:
  std::filesystem::path path_;
};

bool load_ui_flow(dg::ui::WidgetCatalog& catalog,
                  dg::ui::flow::UiFlowRuntime& flow) {
  std::string err;
  if (!catalog.load_repo(repo_root(), &err)) {
    std::printf("  WidgetCatalog::load_repo failed: %s\n", err.c_str());
    return false;
  }
  if (!flow.load_bindings_file(
          repo_root() + "/analysis/ui/runtime/p18_flow_bindings.json", &err)) {
    std::printf("  UiFlowRuntime::load_bindings_file failed: %s\n",
                err.c_str());
    return false;
  }
  flow.set_catalog(&catalog);
  flow.set_viewport(960.0f, 540.0f);
  flow.set_scale_mode(dg::ui::ScaleMode::Fit);
  return true;
}

}  // namespace

int main() {
  std::printf("[test] real_host_runtime_flow_with_telemetry\n");

  // -------------------------------------------------------------------------
  // 1. Boot / Title / SaveLoad: full BootFlow on disk-backed BCS persistence.
  // -------------------------------------------------------------------------
  const TempDir tmp("p28");
  const std::string save_dir = tmp.file("save_root");
  const std::string boot_script = tmp.file("boot_flow.script");
  // Fresh-profile boot flow in the original user-gated order (fix01/par01):
  // language select Confirm -> Legal Notice Confirm after 0.5 s min-input ->
  // splash skip after 4.0 s dark lead-in -> logo skip after 0.5 s ->
  // Title -> New Game -> gameplay (338 ticks total).
  std::string boot_script_text = "idle 4\n";
  boot_script_text += "press confirm\n";  // language select
  boot_script_text += "idle 35\n";
  boot_script_text += "press confirm\n";  // legal notice
  boot_script_text += "idle 245\n";
  boot_script_text += "press confirm\n";  // splash skip (white card)
  boot_script_text += "idle 35\n";
  boot_script_text += "press confirm\n";  // logo skip
  boot_script_text += "idle 4\n";
  boot_script_text += "press confirm\n";  // title New Game
  boot_script_text += "idle 8\n";
  CHECK(write_text(boot_script, boot_script_text));

  AppOptions boot_opts;
  boot_opts.ticks = 360;
  boot_opts.width = 96;
  boot_opts.height = 54;
  boot_opts.data_root = repo_root();
  boot_opts.save_dir = save_dir;
  boot_opts.script_path = boot_script;
  boot_opts.backend = AppBackend::Software;
  const RuntimeRunResult boot = run_runtime_session(boot_opts);
  CHECK(boot.ok);
  if (!boot.ok) {
    std::printf("  boot session error: %s\n", boot.error.c_str());
    return 1;
  }
  CHECK(boot.persistence_disk);
  CHECK(boot.save_store_loads == 1);
  CHECK(boot.boot_flow_persisted);
  CHECK(boot.boot_title_reached);
  CHECK(boot.entered_gameplay);
  CHECK_STR(boot.boot_error_code, std::string("None"));
  CHECK(boot.save_store_saves >= 2);
  CHECK(boot.boot_save_writes == boot.save_store_saves);
  CHECK(!boot.boot_active_language.empty());
  CHECK(file_exists(save_dir + "/SystemData.sav"));
  CHECK(file_exists(save_dir + "/GameUserSettings.ini"));
  CHECK(boot.trace_text.find("state=language_select") != std::string::npos);
  CHECK(boot.trace_text.find("state=title") != std::string::npos);
  CHECK(boot.trace_text.find("summary_save kind=disk loads=1 saves=") !=
        std::string::npos);

  // Second run loads the persisted SystemData.sav + GameUserSettings.ini and
  // lands on the title screen without writing any save.
  AppOptions reload_opts = boot_opts;
  reload_opts.ticks = 20;
  reload_opts.script_path.clear();
  const RuntimeRunResult reload = run_runtime_session(reload_opts);
  CHECK(reload.ok);
  if (!reload.ok) {
    std::printf("  reload session error: %s\n", reload.error.c_str());
    return 1;
  }
  CHECK(reload.persistence_disk);
  CHECK(reload.save_store_loads == 1);
  CHECK(reload.save_store_saves == 0);
  CHECK(reload.boot_title_reached);
  CHECK_STR(reload.final_state, std::string("title"));
  CHECK_STR(reload.boot_active_language, boot.boot_active_language);
  CHECK(reload.trace_text.find("state=title") != std::string::npos);
  CHECK(reload.trace_text.find("summary_save kind=disk loads=1 saves=0") !=
        std::string::npos);

  // -------------------------------------------------------------------------
  // 2. Title -> Bar(gameplay) -> Pause -> Settings -> Pause -> Bar.
  // -------------------------------------------------------------------------
  const std::string flow_script = tmp.file("flow.script");
  const std::string flow_script_text =
      "idle 4\n"
      "press confirm\n"
      "press confirm\n"
      "press confirm\n"
      "press menu\n"
      "press down\n"
      "press confirm\n"
      "press down\n"
      "press confirm\n"
      "press cancel\n"
      "press confirm\n"
      "idle 2\n";
  CHECK(write_text(flow_script, flow_script_text));

  AppOptions flow_opts;
  flow_opts.ticks = 30;
  flow_opts.width = 160;
  flow_opts.height = 90;
  flow_opts.data_root = repo_root();
  flow_opts.skip_boot_flow = true;
  flow_opts.skip_splash = true;
  flow_opts.backend = AppBackend::Software;
  flow_opts.script_path = flow_script;
  const RuntimeRunResult flow = run_runtime_session(flow_opts);
  CHECK(flow.ok);
  if (!flow.ok) {
    std::printf("  flow session error: %s\n", flow.error.c_str());
    return 1;
  }
  CHECK(flow.ticks_run == 30);
  CHECK_STR(flow.final_state, std::string("gameplay"));
  CHECK(flow.score == 30);
  CHECK(flow.confirms == 4);
  CHECK(flow.cancels == 1);
  CHECK(flow.pause_opens == 1);
  CHECK(flow.settings_opens == 1);
  CHECK(flow.entered_gameplay);
  CHECK(flow.opened_pause);
  CHECK(flow.opened_settings);
  CHECK_STR(flow.last_title_action, std::string("NewGame"));
  CHECK_STR(flow.last_ui_event, std::string("gameplay_confirm"));
  CHECK(flow.audio_blocks == 30);
  CHECK(flow.render_frames == 30);
  CHECK(flow.framebuffer_sha256.size() == 64);
  CHECK(flow.trace_text.find("tick=000005 state=gameplay") != std::string::npos);
  CHECK(flow.trace_text.find("action=NewGame") != std::string::npos);
  CHECK(flow.trace_text.find("state=pause") != std::string::npos);
  CHECK(flow.trace_text.find("state=settings") != std::string::npos);
  CHECK(count_lines_starting_with(flow.trace_text, "tick=") == 30);

  // Deterministic repeat of the same real scripted session.
  const RuntimeRunResult flow_repeat = run_runtime_session(flow_opts);
  CHECK(flow_repeat.ok);
  CHECK_STR(flow_repeat.trace_sha256, flow.trace_sha256);
  CHECK_STR(flow_repeat.framebuffer_sha256, flow.framebuffer_sha256);

  // -------------------------------------------------------------------------
  // 3. Real recovered UI flow over extracted layouts + p18 flow bindings.
  // -------------------------------------------------------------------------
  dg::ui::WidgetCatalog catalog;
  dg::ui::flow::UiFlowRuntime ui_flow;
  CHECK(load_ui_flow(catalog, ui_flow));
  CHECK(ui_flow.loaded());
  CHECK(ui_flow.screen_ids().size() == 18);
  CHECK(ui_flow.scenario_ids().size() == 28);
  CHECK(ui_flow.rule_count() == 72);

  std::string err;
  CHECK(ui_flow.replace_root("title", &err));
  if (!err.empty()) {
    std::printf("  replace_root(title): %s\n", err.c_str());
  }
  CHECK(ui_flow.stack_size() == 1);
  CHECK_STR(ui_flow.layer_screen(0), std::string("title"));
  CHECK_STR(ui_flow.layer_asset(0), std::string("WB_Title"));
  CHECK(ui_flow.top() != nullptr);
  if (ui_flow.top() != nullptr) {
    CHECK(ui_flow.top()->ready());
    CHECK(ui_flow.top()->node_count() > 0);
  }

  dg::ui::flow::FlowDispatchResult dispatch = ui_flow.dispatch("title.new_game");
  CHECK(dispatch.accepted);
  CHECK_STR(dispatch.rule_id, std::string("flow_03.no_save"));
  CHECK(ui_flow.stack_screens() ==
        std::vector<std::string>({"title", "difficulty_select"}));

  err.clear();
  CHECK(ui_flow.apply_scenario("game_menu", &err));
  if (!err.empty()) {
    std::printf("  apply_scenario(game_menu): %s\n", err.c_str());
  }
  CHECK(ui_flow.stack_screens() ==
        std::vector<std::string>({"main_hud", "game_menu"}));
  CHECK_STR(ui_flow.layer_asset(0), std::string("WB_MainGame"));
  CHECK_STR(ui_flow.layer_asset(1), std::string("WB_GameMenu"));
  CHECK(ui_flow.last_errors().empty());
  CHECK(ui_flow.top() != nullptr);
  if (ui_flow.top() != nullptr) {
    CHECK(ui_flow.top()->ready());
    CHECK(ui_flow.top()->node_count() > 0);
  }

  err.clear();
  CHECK(ui_flow.apply_scenario("search_mode", &err));
  if (!err.empty()) {
    std::printf("  apply_scenario(search_mode): %s\n", err.c_str());
  }
  CHECK(ui_flow.stack_size() == 2);
  CHECK_STR(ui_flow.layer_asset(1), std::string("WB_SearchMode"));
  CHECK(ui_flow.last_errors().empty());

  err.clear();
  CHECK(ui_flow.apply_scenario("drink_result", &err));
  if (!err.empty()) {
    std::printf("  apply_scenario(drink_result): %s\n", err.c_str());
  }
  CHECK(ui_flow.stack_size() == 2);
  CHECK_STR(ui_flow.layer_asset(1), std::string("WB_MainGame_DrinkResult"));
  CHECK(ui_flow.last_errors().empty());

  // -------------------------------------------------------------------------
  // 4. Real recovered MainGameSession full-round scenario (bar/gameplay).
  // -------------------------------------------------------------------------
  const dg::gameplay::session::ScenarioResult round =
      dg::gameplay::session::run_full_round_scenario();
  const dg::gameplay::session::ScenarioResult round_again =
      dg::gameplay::session::run_full_round_scenario();
  CHECK_STR(round.name, std::string("full_round"));
  CHECK(round.ticks == 32);
  // p95 merged golden (p20 recovered bar rules/state machine + p86 scoring +
  // p87 level runtime): 560 trace entries, 32 ticks, hash be9a6e1aeb039f74
  // (the pre-p87 p95 candidate produced 559 entries; p87 adds the Start-state
  // level_runtime trace line and recovered L1R1 FamAlcoholMax=6).
  CHECK(round.trace.size() == 560);
  CHECK(round.visited_states.size() == 15);
  CHECK(round.visited_states.front() == std::string("MapEntry"));
  CHECK(round.visited_states.back() == std::string("GameOver"));
  CHECK(round.trace_hash ==
        dg::gameplay::session::MainGameSession::hash_trace(round.trace));
  CHECK_STR(round_again.trace_hash, round.trace_hash);
  CHECK_STR(round_again.trace_text, round.trace_text);
  CHECK(round.trace_text.rfind(
            "1|1|map_enter|MapEntry|options=From=NewGame?", 0) == 0);
  CHECK(round.trace_text.find("transition|GameOver|to=LV_Sandbox_MainGame") !=
        std::string::npos);

  // -------------------------------------------------------------------------
  // 5. Real recovered SearchRuntime (search/result + ProfileSave roundtrip).
  // -------------------------------------------------------------------------
  namespace search = dg::gameplay::search;
  namespace sr = dg::gameplay::search_runtime;

  sr::SearchRuntime search_runtime;
  search::ContinueSearchResult cont = search_runtime.continue_search();
  CHECK(!cont.resumed);
  CHECK(cont.start_main_game);
  CHECK(!search_runtime.state().search_active);

  search::StartSearchOutcome win_start =
      search_runtime.start_search_from_win();
  CHECK(win_start.ok);
  CHECK(win_start.result == search::SearchResult::Win);
  CHECK(search_runtime.state().search_active);
  CHECK(search_runtime.state().is_won);
  CHECK(search_runtime.state().last_result == search::SearchResult::Win);

  search_runtime.suspend_search();
  CHECK(!search_runtime.state().search_active);
  CHECK(search_runtime.state().suspended_search);
  const dg::save::ProfileSave suspended = search_runtime.export_profile();
  CHECK(suspended.search.in_progress);
  cont = search_runtime.continue_search();
  CHECK(cont.resumed);
  CHECK(search_runtime.state().search_active);
  CHECK(!search_runtime.state().suspended_search);

  sr::SearchRuntime lose_runtime;
  const search::StartSearchOutcome lose_start =
      lose_runtime.start_search_from_lose();
  CHECK(lose_start.ok);
  CHECK(lose_start.result == search::SearchResult::Lose);
  CHECK(lose_start.fog_lose);
  CHECK(lose_runtime.state().last_result == search::SearchResult::Lose);
  CHECK(lose_runtime.state().lose_search);
  CHECK(!lose_runtime.state().is_won);

  // Real fixed-spot soul acquisition + ProfileSave export/import roundtrip.
  dg::save::ProfileSave profile;
  profile.game_level = 1;
  profile.level_win_count = 3;
  profile.coins = 500;
  profile.search.in_progress = true;
  profile.search.win = true;
  sr::SearchRuntime collect_runtime;
  const sr::ImportReport import_report =
      collect_runtime.import_profile(profile);
  CHECK(import_report.ok);
  const search::AcquireSoulResult acquired =
      collect_runtime.collect_soul_at_spot("WallMirror",
                                           "SOULS_SPECIAL_SILVER01");
  CHECK(acquired.ok);
  CHECK(acquired.coin_spent == 0);
  CHECK(acquired.first_key_grant);
  CHECK(collect_runtime.state().owns_soul("SOULS_SPECIAL_SILVER01"));
  CHECK(collect_runtime.state().owns_key_item("KEY_SILVER"));
  CHECK(collect_runtime.progress().soul_acquisitions_total == 1);
  const dg::save::ProfileSave saved_profile = collect_runtime.export_profile();
  CHECK(saved_profile.acquired_soul_counts.count("SOULS_SPECIAL_SILVER01") == 1);
  CHECK(saved_profile.acquired_soul_counts.at("SOULS_SPECIAL_SILVER01") == 1);

  sr::SearchRuntime reloaded_runtime;
  const sr::ImportReport reload_import =
      reloaded_runtime.import_profile(saved_profile);
  CHECK(reload_import.ok);
  CHECK(reloaded_runtime.state().owns_soul("SOULS_SPECIAL_SILVER01"));
  CHECK(reloaded_runtime.state().owns_key_item("KEY_SILVER"));
  CHECK(reloaded_runtime.progress().soul_acquisitions_total == 1);
  const dg::save::ProfileSave roundtrip = reloaded_runtime.export_profile();
  CHECK(roundtrip.acquired_soul_counts == saved_profile.acquired_soul_counts);
  CHECK(roundtrip.recent_acquired_soul_ids ==
        saved_profile.recent_acquired_soul_ids);
  CHECK(roundtrip.owned_key_item_ids == saved_profile.owned_key_item_ids);

  // -------------------------------------------------------------------------
  // 6. Emit real-flow state telemetry for the nine observed outcomes.
  // -------------------------------------------------------------------------
  std::uint64_t mono = 1'000'000'000ULL;
  dg::core::TelemetryConfig config;
  config.ring_capacity = 32;
  config.clock.monotonic_nanos = [&mono]() { return mono; };
  config.clock.wall_time = []() {
    return std::chrono::system_clock::time_point(
        std::chrono::seconds(1700000000));
  };
  dg::core::Telemetry telemetry(config);
  RuntimeStateTelemetry observer(&telemetry, [&mono]() { return mono; });

  auto enter = [&](RuntimeFlowState state, const std::string& trigger,
                   const std::string& detail, std::uint64_t frame) {
    mono += 16'000'000ULL;
    return observer.enter(state, trigger, detail, frame);
  };

  CHECK(enter(RuntimeFlowState::Boot, "boot_flow_run",
              "save_writes_" + std::to_string(boot.boot_save_writes), 0));
  CHECK(enter(RuntimeFlowState::Title, "boot_title_reached",
              "asset_WB_Title", 1));
  CHECK(enter(RuntimeFlowState::Menu, "title_new_game",
              "rule_" + dispatch.rule_id, 2));
  CHECK(enter(RuntimeFlowState::Bar, "full_round_scenario",
              "hash_" + round.trace_hash, round.ticks));
  CHECK(enter(RuntimeFlowState::Search, "start_search_from_win",
              "result_win", 120));
  CHECK(enter(RuntimeFlowState::Result, "start_search_from_lose",
              "result_lose", 240));
  CHECK(enter(RuntimeFlowState::Pause, "gameplay_menu",
              "pause_opens_" + std::to_string(flow.pause_opens), 30));
  CHECK(enter(RuntimeFlowState::Settings, "pause_settings",
              "settings_opens_" + std::to_string(flow.settings_opens), 30));
  CHECK(enter(RuntimeFlowState::SaveLoad, "boot_save_reload",
              "loads_" + std::to_string(reload.save_store_loads), 20));

  static_assert(kRuntimeFlowStateCount == 9,
                "p28 real flow must cover the nine canonical states");
  const std::vector<RuntimeStateEvent>& events = observer.events();
  CHECK(events.size() == 9);
  CHECK(observer.transitions() == 9);
  CHECK(observer.coverage() == 9);
  CHECK(observer.fullFlowCovered());
  CHECK_STR(observer.missingStates(), std::string("none"));
  CHECK(observer.current() == RuntimeFlowState::SaveLoad);
  CHECK(observer.previous() == RuntimeFlowState::Settings);

  const RuntimeFlowState expected_states[] = {
      RuntimeFlowState::Boot,     RuntimeFlowState::Title,
      RuntimeFlowState::Menu,     RuntimeFlowState::Bar,
      RuntimeFlowState::Search,   RuntimeFlowState::Result,
      RuntimeFlowState::Pause,    RuntimeFlowState::Settings,
      RuntimeFlowState::SaveLoad,
  };
  for (std::size_t i = 0; i < 9 && i < events.size(); ++i) {
    const RuntimeStateEvent& event = events[i];
    CHECK(event.sequence == i + 1);
    CHECK(event.state == expected_states[i]);
    CHECK(event.coverage == i + 1);
    CHECK(event.visits == 1);
    CHECK(event.line.rfind("STATE seq=" + std::to_string(i + 1) + " name=" +
                               runtimeFlowStateName(expected_states[i]) + " ",
                           0) == 0);
    CHECK(event.line.find(" coverage=" + std::to_string(i + 1) + "/9") !=
          std::string::npos);
    CHECK(event.line.find('\n') == std::string::npos);
    CHECK(event.line.find('\r') == std::string::npos);
  }

  CHECK(observer.finish(30));
  CHECK(observer.finished());
  const std::string summary = observer.summaryLine();
  CHECK_STR(summary, observer.makeSummaryLine());
  CHECK(summary.rfind(
            "STATE_SUMMARY transitions=9 coverage=9/9 missing=none "
            "current=save_load",
            0) == 0);
  CHECK(summary.find("visits=boot:1,title:1,menu:1,bar:1,search:1,result:1,"
                     "pause:1,settings:1,save_load:1") != std::string::npos);

  const std::vector<dg::core::TelemetryEntry> entries =
      telemetry.ring_snapshot();
  CHECK(entries.size() == 10);
  CHECK(telemetry.total_records() == 10);
  if (entries.size() == 10) {
    for (std::size_t i = 0; i < 9 && i < events.size(); ++i) {
      CHECK_STR(entries[i].category, std::string("telemetry"));
      CHECK_STR(entries[i].message, events[i].line);
      CHECK(entries[i].line.find("[INFO ] telemetry: STATE ") !=
            std::string::npos);
    }
    CHECK_STR(entries[9].message, summary);
    CHECK(entries[9].line.find("STATE_SUMMARY transitions=9 coverage=9/9") !=
          std::string::npos);
  }

  std::printf(
      "[real-flow] boot=%s boot_writes=%llu flow_final=%s score=%llu "
      "pause_opens=%llu settings_opens=%llu round_hash=%s search_result=%d "
      "save_loads=%llu telemetry_coverage=%llu/9\n",
      boot.boot_phase.c_str(),
      static_cast<unsigned long long>(boot.boot_save_writes),
      flow.final_state.c_str(),
      static_cast<unsigned long long>(flow.score),
      static_cast<unsigned long long>(flow.pause_opens),
      static_cast<unsigned long long>(flow.settings_opens),
      round.trace_hash.c_str(),
      static_cast<int>(lose_runtime.state().last_result),
      static_cast<unsigned long long>(reload.save_store_loads),
      static_cast<unsigned long long>(observer.coverage()));

  if (g_failures != 0) {
    std::printf("dg_ps4_runtime_real_flow_tests: %d failure(s)\n", g_failures);
    return 1;
  }
  std::printf("dg_ps4_runtime_real_flow_tests: all checks passed\n");
  return 0;
}
