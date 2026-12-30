// p28 helper (agent-43): host story_event real-flow integration test.
//
// The p28 RuntimeEngine must drive the recovered story/event subsystem in
// addition to boot/gameplay/UI.  The existing real-flow integration test
// (agent-9) covers boot/title/menu/bar/search/result/pause/settings/save_load
// but does not exercise EventRuntime.  The event_runtime unit suite covers the
// generic harness; this p28 test exercises the host-orchestration seam:
//
//   real analysis/gameplay/story_bundle.json (126 decoded EventScripts)
//     -> ScriptVm + RuntimeAdapter + EventRouter
//     -> concrete RuntimeAudio/Gameplay/Save services mutating RuntimeState
//     -> real VM OutputEvents driving RuntimeStateTelemetry transitions
//     -> dg::core::Telemetry STATE / STATE_SUMMARY records
//
// Two passes are run over the same 9-script title/search/battle/event flow:
//   A. EventRuntime trace harness (shared RuntimeState) pinning the complete
//      JSONL trace hash, record hash and route totals over the real bundle.
//   B. Direct RuntimeAdapter/RuntimeState pass verifying the real runtime
//      state mutations and the event-driven RuntimeStateTelemetry log.
//
// No fake/placeholder events or assets are used and no src/ps4_app core files
// are touched.  This test intentionally does not claim 9/9 RuntimeFlowState
// coverage (that is agent-9's full real-flow test); it proves the story_event
// slice reaches Title/Bar/Search/Result from real decoded scripts.
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <sstream>
#include <string>
#include <string_view>
#include <vector>

#include "core/telemetry.h"
#include "dg/event_runtime/condition_providers.hpp"
#include "dg/event_runtime/event_router.hpp"
#include "dg/event_runtime/runtime_adapter.hpp"
#include "dg/event_runtime/trace_harness.hpp"
#include "dg/save/json.hpp"
#include "dg/story/bundle.hpp"
#include "dg/story/script.hpp"
#include "dg/story/vm.hpp"
#include "gameplay/search_collection.h"
#include "ps4_app/runtime_state_telemetry.h"

#ifndef DG_RUNTIME_APP_REPO_ROOT
#define DG_RUNTIME_APP_REPO_ROOT "."
#endif

namespace {

namespace er = dg::event_runtime;
namespace story = dg::story;
using dg::core::Telemetry;
using dg::core::TelemetryConfig;
using dg::core::TelemetryEntry;
using dg::ps4app::RuntimeFlowState;
using dg::ps4app::RuntimeStateEvent;
using dg::ps4app::RuntimeStateTelemetry;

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

std::string repo_root() { return DG_RUNTIME_APP_REPO_ROOT; }

std::string basename_of(std::string_view path) {
  const std::size_t slash = path.find_last_of('/');
  if (slash == std::string_view::npos) {
    return std::string(path);
  }
  return std::string(path.substr(slash + 1));
}

const char* const kFlowScripts[] = {
    "CS_Title_NewGame",       "CS_Search_StartFromWin",
    "CS_Search_AcquireSoul",  "CS_Battle_Start",
    "CS_Battle_Draw",         "CS_Battle_Drink_High",
    "CS_Battle_Win",          "CS_Battle_GameOver",
    "CS_EVENT_000_00",
};

// Expected in shared-state mode (HarnessOptions.isolated=false), computed by
// running the real decoded bundle through the EventRuntime stack.  Pinning the
// hashes catches any regression in the story_event flow captured by p28.
struct ExpectedScriptSummary {
  const char* alias;
  const char* trace_hash;
  int events;
  int commands;
  bool finished;
};

const ExpectedScriptSummary kExpectedScripts[] = {
    {"CS_Title_NewGame", "566a14577677a986", 3, 2, true},
    {"CS_Search_StartFromWin", "bca0482614058467", 3, 2, true},
    {"CS_Search_AcquireSoul", "9cef433230ed780a", 16, 24, true},
    {"CS_Battle_Start", "a524ee7103df8504", 11, 21, true},
    {"CS_Battle_Draw", "2f970b69f7f950e6", 32, 52, true},
    {"CS_Battle_Drink_High", "1af0cd1d21e4705a", 5, 7, true},
    {"CS_Battle_Win", "21bede3a4dea519c", 59, 117, true},
    {"CS_Battle_GameOver", "b036a15826b28657", 9, 19, true},
    {"CS_EVENT_000_00", "348a85225764ad30", 206, 289, true},
};

const char* const kExpectedBundleSha256 =
    "07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70";
const char* const kExpectedRecordsSha256 =
    "35f6f41142057b6687ee7144aa39a700c639096baa301ea044527b454182b5d3";
const char* const kExpectedSuiteTraceHash = "d9639cafa4d65a80";

struct ExpectedCategory {
  const char* name;
  int events;
};

const ExpectedCategory kExpectedCategories[] = {
    {"actor", 3},     {"animation", 19}, {"audio", 30},  {"board", 5},
    {"camera", 9},    {"comic", 13},     {"control", 84}, {"dialogue", 39},
    {"effect", 5},    {"fade", 28},      {"flow", 6},    {"gameplay", 9},
    {"glass", 4},     {"input", 3},      {"level", 8},   {"lifecycle", 51},
    {"movie", 3},     {"save", 2},       {"ui", 17},     {"wait", 6},
};

void verify_harness_pass(const story::ScriptLibrary& library) {
  std::vector<std::string> scripts;
  for (const char* alias : kFlowScripts) {
    scripts.emplace_back(alias);
  }
  er::HarnessOptions options;
  options.isolated = false;  // shared RuntimeState in library order

  // Hash the real committed bundle bytes and echo that digest into the trace
  // suite_summary (the harness echoes the caller-supplied bundle_sha256).
  std::ifstream bundle_in(repo_root() + "/analysis/gameplay/story_bundle.json",
                          std::ios::binary);
  std::ostringstream bundle_bytes;
  bundle_bytes << bundle_in.rdbuf();
  const std::string bundle_sha =
      story::sha256_hex(bundle_bytes.str());
  CHECK(bundle_sha == kExpectedBundleSha256);

  std::ostringstream out;
  const er::HarnessResult result =
      er::run_trace_scripts(library, scripts, options, out, bundle_sha);

  CHECK(result.ok);
  CHECK(result.error.empty());
  CHECK(result.scripts == 9);
  CHECK(result.finished == 9);
  CHECK(result.faulted == 0);
  CHECK(result.events == 344);
  CHECK(result.diagnostics == 0);
  CHECK(result.commands_executed == 533);
  CHECK(result.unknown_commands == 0);
  CHECK(result.unknown_classes.empty());
  CHECK(result.missing_targets.empty());
  CHECK(result.records_sha256 == kExpectedRecordsSha256);
  CHECK(story::trace_hash_hex(result.suite_trace_hash) ==
        kExpectedSuiteTraceHash);
  CHECK(result.script_summaries.size() == 9);

  // Every bundle asset in the flow must be the real decoded script with its
  // pinned per-script trace hash/counters.
  for (std::size_t i = 0;
       i < result.script_summaries.size() && i < 9; ++i) {
    const er::ScriptTraceSummary& summary = result.script_summaries[i];
    const ExpectedScriptSummary& expected = kExpectedScripts[i];
    CHECK(summary.asset_path.find(expected.alias) != std::string::npos);
    CHECK(summary.category == "Event" ||
          summary.category == "Battle" || summary.category == "Search" ||
          summary.category == "Title");
    CHECK(summary.finished == expected.finished);
    CHECK(!summary.faulted);
    CHECK(summary.events == expected.events);
    CHECK(summary.commands_executed == expected.commands);
    CHECK(summary.diagnostics == 0);
    CHECK(summary.unknown_commands == 0);
    CHECK(summary.missing_targets.empty());
    CHECK(story::trace_hash_hex(summary.trace_hash) ==
          expected.trace_hash);
  }

  // Route categories across the 9 scripts (classification totals) must match
  // the real recovered EventRouter tables.
  int routed_total = 0;
  for (const ExpectedCategory& expected : kExpectedCategories) {
    const auto it = result.route_categories.find(expected.name);
    CHECK(it != result.route_categories.end());
    if (it != result.route_categories.end()) {
      CHECK(it->second == expected.events);
      routed_total += it->second;
    }
  }
  CHECK(routed_total == result.events);

  // Representative real typed command kinds from the flow, proving the story
  // flow actually dispatched flow/gameplay/save/presentation commands.
  const auto kind_count = [&result](const char* kind) {
    const auto it = result.event_kinds.find(kind);
    return it == result.event_kinds.end() ? 0 : it->second;
  };
  CHECK(kind_count("dialogue") == 39);
  CHECK(kind_count("wait") == 36);
  CHECK(kind_count("script_started") == 24);
  CHECK(kind_count("script_finished") == 24);
  CHECK(kind_count("start_search_mode") == 2);
  CHECK(kind_count("start_main_game") == 2);
  CHECK(kind_count("end_main_game") == 1);
  CHECK(kind_count("achieve_ending") == 1);
  CHECK(kind_count("apply_battle_start_bonus") == 1);
  CHECK(kind_count("start_comic") == 2);
  CHECK(kind_count("end_comic") == 2);

  const std::string jsonl = out.str();
  CHECK(!jsonl.empty());
  CHECK(jsonl.find("\"schema\":\"dgps4.eventscript_trace/1\"") !=
        std::string::npos);
  CHECK(jsonl.find(std::string("\"bundle_sha256\":\"") +
                   kExpectedBundleSha256 + "\"") != std::string::npos);
  CHECK(jsonl.find(std::string("\"records_sha256\":\"") +
                   kExpectedRecordsSha256 + "\"") != std::string::npos);
  CHECK(jsonl.find(std::string("\"suite_trace_hash\":\"") +
                   kExpectedSuiteTraceHash + "\"") != std::string::npos);
}

struct EventDrivenFlow {
  RuntimeStateTelemetry* telemetry;
  std::uint64_t* mono;
  std::uint64_t frame = 0;
  int title_transitions = 0;
  int bar_transitions = 0;
  int search_transitions = 0;
  int result_transitions = 0;

  void enter(RuntimeFlowState state, const char* trigger,
             const std::string& detail) {
    *mono += 16'000'000ULL;
    if (!telemetry->enter(state, trigger, detail, ++frame)) {
      reportFailure(__FILE__, __LINE__, "RuntimeStateTelemetry::enter");
      return;
    }
    switch (state) {
      case RuntimeFlowState::Title:
        ++title_transitions;
        break;
      case RuntimeFlowState::Bar:
        ++bar_transitions;
        break;
      case RuntimeFlowState::Search:
        ++search_transitions;
        break;
      case RuntimeFlowState::Result:
        ++result_transitions;
        break;
      default:
        break;
    }
  }

  // Translates real VM OutputEvents emitted by the decoded EventScripts into
  // RuntimeStateTelemetry transitions.  Only recovered flow/save/UI command
  // kinds that have a canonical p28 state are mapped; no synthetic events are
  // injected.
  void observe(const std::vector<story::OutputEvent>& events) {
    for (const story::OutputEvent& event : events) {
      const std::string source = basename_of(event.script_path);
      if (event.kind == "script_started" &&
          source == "CS_Title_NewGame") {
        enter(RuntimeFlowState::Title, "script_started", source);
      } else if (event.kind == "show_soul_result") {
        enter(RuntimeFlowState::Result, "event_show_soul_result", source);
      } else if (event.kind == "apply_battle_start_bonus") {
        enter(RuntimeFlowState::Bar, "event_apply_battle_start_bonus",
              source);
      } else if (event.kind == "start_search_mode") {
        enter(RuntimeFlowState::Search, "event_start_search_mode", source);
      } else if (event.kind == "start_main_game") {
        enter(RuntimeFlowState::Bar, "event_start_main_game", source);
      } else if (event.kind == "end_main_game") {
        enter(RuntimeFlowState::Result, "event_end_main_game", source);
      } else if (event.kind == "achieve_ending") {
        enter(RuntimeFlowState::Result, "event_achieve_ending", source);
      }
    }
  }
};

void verify_runtime_state_and_telemetry_pass(
    const story::ScriptLibrary& library) {
  const dg::gameplay::search::Catalog& catalog =
      dg::gameplay::search::default_catalog();
  er::RuntimeState state = er::make_runtime_state(&catalog);

  er::ConditionEvaluator evaluator;
  evaluator.set_state(state);

  er::EventRouter router;
  er::RecordingDialogueService dialogue;
  er::RecordingPresentationService presentation;
  router.set_dialogue_service(&dialogue);
  router.set_presentation_service(&presentation);
  er::RuntimeGameplayService& gameplay =
      router.bind_runtime_services(state, &catalog);

  story::ScriptVm vm(library);
  er::RuntimeAdapter adapter(vm, state, evaluator, router);

  std::uint64_t mono = 1'000'000'000ULL;
  TelemetryConfig config;
  config.ring_capacity = 32;
  config.clock.monotonic_nanos = [&mono]() { return mono; };
  config.clock.wall_time = []() {
    return std::chrono::system_clock::time_point(
        std::chrono::seconds(1700000000));
  };
  Telemetry telemetry(config);
  RuntimeStateTelemetry observer(&telemetry,
                                 [&mono]() { return mono; });
  EventDrivenFlow flow;
  flow.telemetry = &observer;
  flow.mono = &mono;

  int total_events = 0;
  int total_commands = 0;
  int total_events_routed = 0;
  for (const char* alias : kFlowScripts) {
    const er::ScriptRunPolicy policy;
    const er::ScriptRunReport report =
        adapter.run_script(alias, policy);
    CHECK(!report.faulted);
    CHECK(report.finished >= 1);
    CHECK(report.final_status == story::VmStatus::Finished);
    CHECK(report.events_emitted > 0);
    CHECK(report.events_routed == report.events_emitted);
    total_events += report.events_emitted;
    total_commands += report.commands_executed;
    total_events_routed += report.events_routed;
    flow.observe(vm.events());
  }

  CHECK(total_events == 344);
  CHECK(total_events_routed == 344);
  CHECK(total_commands == 533);

  // Router service accounting matches the real routed categories in pass A.
  const er::RouterStats& stats = router.stats();
  CHECK(stats.total_events == 344);
  CHECK(stats.lifecycle_events == 51);
  CHECK(stats.control_events == 84);
  CHECK(stats.unclassified_events == 0);
  CHECK(stats.generic_command_events == 0);
  CHECK(stats.typed_command_events == 209);
  CHECK(stats.routed_events == 209);
  CHECK(stats.unrouted_events == 0);
  CHECK(stats.unhandled_kinds.empty());
  CHECK(stats.unrouted_by_category.empty());
  CHECK(static_cast<int>(dialogue.events.size()) == 45);       // dialogue+wait
  CHECK(static_cast<int>(presentation.events.size()) == 105);
  CHECK(static_cast<int>(gameplay.events().size()) == 27);     // gameplay/level/glass/flow

  const er::ConditionEvaluator::Stats& condition_stats = evaluator.stats();
  CHECK(condition_stats.unhandled == 0);
  CHECK(condition_stats.handled == 44);

  // Real state mutations performed by the concrete EventRouter services.
  CHECK(state.search.search_active);
  CHECK(state.profile.search.in_progress);
  CHECK(state.profile.achieved_ending_ids.size() == 1);
  if (!state.profile.achieved_ending_ids.empty()) {
    CHECK(state.profile.achieved_ending_ids[0] == "1");
  }
  CHECK(state.profile.ending_ids_reached_this_run.size() == 1);
  CHECK(state.search.endings_achieved.size() == 1);
  if (!state.search.endings_achieved.empty()) {
    CHECK(state.search.endings_achieved[0] == 1);
  }
  CHECK(!state.search.bar_drink_used);
  CHECK(state.search.coins == 0);
  CHECK(state.profile.one_night_count == 0);

  // Telemetry transitions were driven only by real VM events, not injected
  // state calls: Title -> Result -> Bar -> Search -> Result -> Search -> Bar
  // -> Result -> Bar.
  const std::vector<RuntimeStateEvent>& events = observer.events();
  CHECK(events.size() == 9);
  CHECK(observer.transitions() == 9);
  CHECK(observer.coverage() == 4);
  CHECK(!observer.fullFlowCovered());
  CHECK(observer.missingStates() ==
        std::string("boot,menu,pause,settings,save_load"));
  CHECK(observer.current() == RuntimeFlowState::Bar);
  CHECK(observer.previous() == RuntimeFlowState::Result);
  CHECK(observer.visits(RuntimeFlowState::Title) == 1);
  CHECK(observer.visits(RuntimeFlowState::Bar) == 3);
  CHECK(observer.visits(RuntimeFlowState::Search) == 2);
  CHECK(observer.visits(RuntimeFlowState::Result) == 3);
  CHECK(flow.title_transitions == 1);
  CHECK(flow.bar_transitions == 3);
  CHECK(flow.search_transitions == 2);
  CHECK(flow.result_transitions == 3);

  const RuntimeFlowState expected_states[] = {
      RuntimeFlowState::Title,  RuntimeFlowState::Result,
      RuntimeFlowState::Bar,    RuntimeFlowState::Search,
      RuntimeFlowState::Result, RuntimeFlowState::Search,
      RuntimeFlowState::Bar,    RuntimeFlowState::Result,
      RuntimeFlowState::Bar,
  };
  const char* const expected_triggers[] = {
      "script_started",
      "event_show_soul_result",
      "event_apply_battle_start_bonus",
      "event_start_search_mode",
      "event_achieve_ending",
      "event_start_search_mode",
      "event_start_main_game",
      "event_end_main_game",
      "event_start_main_game",
  };
  for (std::size_t i = 0; i < 9 && i < events.size(); ++i) {
    CHECK(events[i].sequence == i + 1);
    CHECK(events[i].state == expected_states[i]);
    CHECK(events[i].trigger == expected_triggers[i]);
    CHECK(!events[i].detail.empty());
    CHECK(events[i].line.rfind("STATE seq=" + std::to_string(i + 1) +
                                   " name=" +
                                   dg::ps4app::runtimeFlowStateName(
                                       expected_states[i]) +
                                   " ",
                               0) == 0);
    CHECK(events[i].line.find("trigger=" +
                              std::string(expected_triggers[i])) !=
          std::string::npos);
    CHECK(events[i].line.find('\n') == std::string::npos);
    CHECK(events[i].line.find('\r') == std::string::npos);
  }

  CHECK(observer.finish(9));
  CHECK(observer.finished());
  const std::string summary = observer.summaryLine();
  CHECK(summary.rfind("STATE_SUMMARY transitions=9 coverage=4/9 "
                      "missing=boot,menu,pause,settings,save_load "
                      "current=bar ",
                      0) == 0);
  CHECK(summary.find("visits=title:1,bar:3,search:2,result:3") !=
        std::string::npos);

  const std::vector<TelemetryEntry> entries = telemetry.ring_snapshot();
  CHECK(entries.size() == 10);
  CHECK(telemetry.total_records() == 10);
  if (entries.size() == 10) {
    for (std::size_t i = 0; i < 9 && i < events.size(); ++i) {
      CHECK(entries[i].category == "telemetry");
      CHECK(entries[i].message == events[i].line);
      CHECK(entries[i].line.find("[INFO ] telemetry: STATE ") !=
            std::string::npos);
    }
    CHECK(entries[9].message == summary);
    CHECK(entries[9].line.find("STATE_SUMMARY transitions=9 coverage=4/9") !=
          std::string::npos);
  }

  std::printf(
      "[p28-story] scripts=9 finished=9 events=%d commands=%d routed=%d "
      "conditions_handled=%d state_search_active=%d endings=%zu "
      "telemetry_transitions=%llu states=4/9 current=bar\n",
      total_events, total_commands, total_events_routed,
      condition_stats.handled, state.search.search_active ? 1 : 0,
      state.profile.achieved_ending_ids.size(),
      static_cast<unsigned long long>(observer.transitions()));
}

}  // namespace

int main() {
  std::printf("[test] p28_story_event_real_flow\n");
  const std::string bundle_path =
      repo_root() + "/analysis/gameplay/story_bundle.json";
  const dg::save::Result<story::ScriptLibrary> loaded =
      story::ScriptLibrary::load_from_file(bundle_path);
  if (!loaded.ok()) {
    std::printf("FAIL: could not load %s\n", bundle_path.c_str());
    return 1;
  }
  const story::ScriptLibrary& library = loaded.value();
  CHECK(library.size() == 126);

  verify_harness_pass(library);
  verify_runtime_state_and_telemetry_pass(library);

  if (g_failures != 0) {
    std::printf("dg_ps4_runtime_story_flow_tests: %d failure(s)\n",
                g_failures);
    return 1;
  }
  std::printf("dg_ps4_runtime_story_flow_tests: all checks passed\n");
  return 0;
}
