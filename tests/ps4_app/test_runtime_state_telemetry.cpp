// Deterministic host tests for the p28 real-flow state telemetry observer
// (src/ps4_app/runtime_state_telemetry.{h,cpp}).
//
// The observer is dependency-free apart from dg_core telemetry/platform timer
// and uses an injectable monotonic clock, so every STATE / STATE_SUMMARY line
// is verified byte-for-byte with no sleeps or wall-clock dependencies.
#include "ps4_app/runtime_state_telemetry.h"

#include <chrono>
#include <cstdint>
#include <cstdio>
#include <string>
#include <vector>

#include "core/telemetry.h"

namespace {

using dg::core::LogLevel;
using dg::core::Telemetry;
using dg::core::TelemetryConfig;
using dg::ps4app::RuntimeFlowState;
using dg::ps4app::RuntimeStateEvent;
using dg::ps4app::RuntimeStateTelemetry;
using dg::ps4app::formatRuntimeStateLine;
using dg::ps4app::kRuntimeFlowStateCount;
using dg::ps4app::parseRuntimeFlowState;
using dg::ps4app::runtimeFlowStateName;
using dg::ps4app::sanitizeFlowToken;

int g_failures = 0;

void reportFailure(const char* file, int line, const char* expression) {
  ++g_failures;
  std::printf("FAIL %s:%d: %s\n", file, line, expression);
}

#define CHECK(expr)                                    \
  do {                                                 \
    if (!(expr)) {                                     \
      reportFailure(__FILE__, __LINE__, #expr);        \
    }                                                  \
  } while (false)

#define CHECK_EQ(actual, expected)                                     \
  do {                                                                 \
    const auto& a_ = (actual);                                         \
    const auto& e_ = (expected);                                       \
    if (!(a_ == e_)) {                                                 \
      reportFailure(__FILE__, __LINE__, #actual " == " #expected);     \
      std::printf("  actual:   %s\n  expected: %s\n",                  \
                  std::to_string(a_).c_str(), std::to_string(e_).c_str()); \
    }                                                                  \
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

const RuntimeFlowState kFullFlow[] = {
    RuntimeFlowState::Boot,     RuntimeFlowState::Title,
    RuntimeFlowState::Menu,     RuntimeFlowState::Bar,
    RuntimeFlowState::Search,   RuntimeFlowState::Result,
    RuntimeFlowState::Pause,    RuntimeFlowState::Settings,
    RuntimeFlowState::SaveLoad,
};

void test_names_and_parse() {
  std::printf("[test] names_and_parse\n");
  CHECK_EQ(kRuntimeFlowStateCount, 9u);

  const char* expected[] = {"none",    "boot",     "title", "menu", "bar",
                            "search",  "result",   "pause", "settings",
                            "save_load"};
  CHECK_STR(runtimeFlowStateName(RuntimeFlowState::None), expected[0]);
  for (std::size_t i = 1; i <= kRuntimeFlowStateCount; ++i) {
    const RuntimeFlowState state = static_cast<RuntimeFlowState>(i);
    const std::string name = runtimeFlowStateName(state);
    CHECK_STR(name, expected[i]);
    RuntimeFlowState parsed = RuntimeFlowState::Count;
    CHECK(parseRuntimeFlowState(name, &parsed));
    CHECK(parsed == state);
  }
  CHECK_STR(runtimeFlowStateName(RuntimeFlowState::Count), "count");

  // Accepted SaveLoad aliases.
  for (const char* alias : {"save_load", "saveload", "save-load", "save/load"}) {
    RuntimeFlowState parsed = RuntimeFlowState::None;
    CHECK(parseRuntimeFlowState(alias, &parsed));
    CHECK(parsed == RuntimeFlowState::SaveLoad);
  }
  // parseRuntimeFlowState accepts "none" explicitly.
  RuntimeFlowState parsed = RuntimeFlowState::Count;
  CHECK(parseRuntimeFlowState("none", &parsed));
  CHECK(parsed == RuntimeFlowState::None);

  // Unknown spellings are rejected and leave *out untouched.
  parsed = RuntimeFlowState::Bar;
  for (const char* bad : {"", "count", "Bar", "bar ", "boot/phase",
                          "pause/settings", "save_load "}) {
    CHECK(!parseRuntimeFlowState(bad, &parsed));
    CHECK(parsed == RuntimeFlowState::Bar);
  }
  CHECK(!parseRuntimeFlowState("boot", nullptr));
}

void test_sanitize_tokens() {
  std::printf("[test] sanitize_tokens\n");
  CHECK_STR(sanitizeFlowToken("", "fallback"), "fallback");
  CHECK_STR(sanitizeFlowToken("", ""), "");
  CHECK_STR(sanitizeFlowToken("boot_phase/0", "x"), "boot_phase/0");
  CHECK_STR(sanitizeFlowToken("AZaz09_.:/-", "x"), "AZaz09_.:/-");
  CHECK_STR(sanitizeFlowToken("boot phase 0", "x"), "boot_phase_0");
  CHECK_STR(sanitizeFlowToken("menu=bar\r\n\t", "x"), "menu_bar___");
  CHECK_STR(sanitizeFlowToken("save/load:slot_1", "x"), "save/load:slot_1");
}

void test_initial_state_and_invalid_entries() {
  std::printf("[test] initial_state_and_invalid_entries\n");
  std::uint64_t now = 5'000'000'000ULL;
  RuntimeStateTelemetry observer(nullptr, [&now]() { return now; });
  CHECK(observer.current() == RuntimeFlowState::None);
  CHECK(observer.previous() == RuntimeFlowState::None);
  CHECK_EQ(observer.transitions(), 0u);
  CHECK_EQ(observer.coverage(), 0u);
  CHECK(!observer.fullFlowCovered());
  CHECK(observer.lastEvent() == nullptr);
  CHECK(observer.events().empty());
  CHECK(observer.summaryLine().empty());
  CHECK(!observer.finished());
  CHECK_STR(observer.missingStates(),
            "boot,title,menu,bar,search,result,pause,settings,save_load");
  CHECK_EQ(observer.visits(RuntimeFlowState::Boot), 0u);
  CHECK_EQ(observer.visits(RuntimeFlowState::None), 0u);
  CHECK_EQ(observer.visits(RuntimeFlowState::Count), 0u);

  std::uint64_t sink_calls = 0;
  observer.setSink([&sink_calls](const RuntimeStateEvent&) { ++sink_calls; });
  // None/Count and out-of-range values are never recorded.
  CHECK(!observer.enter(RuntimeFlowState::None, "none_trigger"));
  CHECK(!observer.enter(RuntimeFlowState::Count, "count_trigger"));
  CHECK(!observer.enter(static_cast<RuntimeFlowState>(200), "bad_trigger"));
  CHECK_EQ(observer.transitions(), 0u);
  CHECK(observer.events().empty());
  CHECK_EQ(sink_calls, 0u);

  now += 2'000'000ULL;
  CHECK_EQ(observer.elapsedMs(), 2u);
}

void test_full_flow_format_and_summary() {
  std::printf("[test] full_flow_format_and_summary\n");
  std::uint64_t now = 1'000'000'000ULL;  // 1000 ms
  RuntimeStateTelemetry observer(nullptr, [&now]() { return now; });

  std::vector<RuntimeStateEvent> seen;
  observer.setSink([&seen](const RuntimeStateEvent& event) {
    seen.push_back(event);
  });

  struct Step {
    RuntimeFlowState state;
    const char* trigger;
    const char* detail;
    std::uint64_t frame;
    std::uint64_t advance_ms;
  };
  const Step steps[] = {
      {RuntimeFlowState::Boot, "boot_sequence_start", "system_data", 0, 20},
      {RuntimeFlowState::Title, "boot_sequence_done", "", 120, 30},
      {RuntimeFlowState::Menu, "title_new_game", "slot0", 300, 10},
      {RuntimeFlowState::Bar, "menu_start_game", "bar_round_1", 360, 45},
      {RuntimeFlowState::Search, "bar_search_glass", "", 2700, 15},
      {RuntimeFlowState::Result, "search_result_ready", "score", 3600, 25},
      {RuntimeFlowState::Pause, "game_menu_open", "pause", 5100, 5},
      {RuntimeFlowState::Settings, "pause_settings", "audio_tab", 5400, 12},
      {RuntimeFlowState::SaveLoad, "settings_save_slot", "slot=1", 6000, 0},
  };

  std::uint64_t expected_dwell = 0;
  std::size_t index = 0;
  for (const Step& step : steps) {
    const std::uint64_t elapsed_before = (now - 1'000'000'000ULL) / 1'000'000ULL;
    const bool entered = observer.enter(step.state, step.trigger, step.detail,
                                        step.frame);
    CHECK(entered);
    CHECK(observer.lastEvent() != nullptr);
    const RuntimeStateEvent& event = *observer.lastEvent();
    CHECK_EQ(event.sequence, index + 1);
    CHECK(event.state == step.state);
    CHECK_EQ(event.elapsed_ms, elapsed_before);
    CHECK_EQ(event.dwell_ms, expected_dwell);
    CHECK_EQ(event.frame, step.frame);
    CHECK_EQ(event.visits, 1u);
    CHECK_EQ(event.coverage, index + 1);
    CHECK_STR(event.line, formatRuntimeStateLine(event));

    // Duplicate entry is a no-op (same state + different trigger).
    CHECK(!observer.enter(step.state, "duplicate", "ignored", step.frame + 1));
    CHECK_EQ(observer.transitions(), index + 1);
    CHECK_EQ(seen.size(), index + 1);

    now += step.advance_ms * 1'000'000ULL;
    expected_dwell = step.advance_ms;
    ++index;
  }

  // Verify exact formatted lines for first and last transitions.
  CHECK_EQ(seen.size(), 9u);
  CHECK_STR(seen[0].trigger, "boot_sequence_start");
  CHECK_STR(seen[0].detail, "system_data");
  CHECK_STR(seen[1].trigger, "boot_sequence_done");
  CHECK_STR(seen[1].detail, "");
  CHECK_STR(seen[1].line,
            "STATE seq=2 name=title prev=boot trigger=boot_sequence_done "
            "detail=- frame=120 elapsed_ms=20 dwell_ms=20 visits=1 "
            "coverage=2/9");
  CHECK_STR(seen[8].trigger, "settings_save_slot");
  // '=' is outside the token charset, 'slot=1' -> 'slot_1'.
  CHECK_STR(seen[8].detail, "slot_1");
  CHECK_STR(seen[8].line,
            "STATE seq=9 name=save_load prev=settings "
            "trigger=settings_save_slot detail=slot_1 frame=6000 "
            "elapsed_ms=162 dwell_ms=12 visits=1 coverage=9/9");

  CHECK(observer.fullFlowCovered());
  CHECK(observer.current() == RuntimeFlowState::SaveLoad);
  CHECK(observer.previous() == RuntimeFlowState::Settings);
  CHECK_EQ(observer.coverage(), 9u);
  CHECK_EQ(observer.transitions(), 9u);
  CHECK_STR(observer.missingStates(), "none");
  CHECK(!observer.finished());

  // Summary is emitted exactly once and includes the finishing frame.
  CHECK(observer.finish(7654));
  CHECK(observer.finished());
  CHECK(!observer.finish(9999));
  CHECK_STR(observer.summaryLine(), observer.makeSummaryLine());
  CHECK_STR(observer.summaryLine(),
            "STATE_SUMMARY transitions=9 coverage=9/9 missing=none "
            "current=save_load frame=7654 elapsed_ms=162 visits=boot:1,"
            "title:1,menu:1,bar:1,search:1,result:1,pause:1,settings:1,"
            "save_load:1");
  now += 100 * 1'000'000ULL;
  CHECK_EQ(observer.elapsedMs(), 262u);
}

void test_revisit_coverage_and_empty_trigger() {
  std::printf("[test] revisit_coverage_and_empty_trigger\n");
  std::uint64_t now = 0;
  RuntimeStateTelemetry observer(nullptr, [&now]() { return now; });

  CHECK(observer.enter(RuntimeFlowState::Boot, "start"));
  now += 100'000'000ULL;  // 100 ms
  CHECK(observer.enter(RuntimeFlowState::Title, ""));
  now += 50'000'000ULL;
  CHECK(observer.enter(RuntimeFlowState::Bar, "menu_continue"));
  now += 25'000'000ULL;
  // Back to Title: revisit does not increase coverage but bumps visits.
  CHECK(observer.enter(RuntimeFlowState::Title, "bar_pause_title"));
  const RuntimeStateEvent& revisit = *observer.lastEvent();
  CHECK_EQ(revisit.sequence, 4u);
  CHECK(revisit.state == RuntimeFlowState::Title);
  CHECK(revisit.previous == RuntimeFlowState::Bar);
  CHECK_EQ(revisit.visits, 2u);
  CHECK_EQ(revisit.coverage, 3u);
  CHECK_EQ(revisit.dwell_ms, 25u);
  CHECK_STR(revisit.trigger, "bar_pause_title");
  CHECK_STR(revisit.detail, "");

  CHECK_STR(observer.missingStates(),
            "menu,search,result,pause,settings,save_load");
  CHECK_EQ(observer.visits(RuntimeFlowState::Title), 2u);
  CHECK(!observer.fullFlowCovered());

  now += 10'000'000ULL;
  CHECK(observer.finish(42));
  CHECK_STR(observer.summaryLine(),
            "STATE_SUMMARY transitions=4 coverage=3/9 "
            "missing=menu,search,result,pause,settings,save_load "
            "current=title frame=42 elapsed_ms=185 "
            "visits=boot:1,title:2,bar:1");
}

void test_empty_finish_summary() {
  std::printf("[test] empty_finish_summary\n");
  std::uint64_t now = 3'000'000'000ULL;
  RuntimeStateTelemetry observer(nullptr, [&now]() { return now; });
  now += 1'500'000ULL;
  CHECK(observer.finish(0));
  CHECK_STR(observer.summaryLine(),
            "STATE_SUMMARY transitions=0 coverage=0/9 "
            "missing=boot,title,menu,bar,search,result,pause,settings,"
            "save_load current=none frame=0 elapsed_ms=1 visits=none");
}

void test_sink_and_telemetry_integration() {
  std::printf("[test] sink_and_telemetry_integration\n");
  std::uint64_t mono = 10'000'000'000ULL;
  TelemetryConfig config;
  config.ring_capacity = 32;
  config.clock.monotonic_nanos = [&mono]() { return mono; };
  config.clock.wall_time = []() {
    return std::chrono::system_clock::time_point(std::chrono::seconds(1700000000));
  };
  Telemetry telemetry(config);

  RuntimeStateTelemetry observer(&telemetry, [&mono]() { return mono; });
  std::vector<std::string> sink_lines;
  observer.setSink([&sink_lines](const RuntimeStateEvent& event) {
    sink_lines.push_back(event.line);
  });

  CHECK(observer.enter(RuntimeFlowState::Boot, "process_start"));
  mono += 10'000'000ULL;
  CHECK(observer.enter(RuntimeFlowState::Title, "boot_done", "manifest_ok"));
  mono += 40'000'000ULL;
  CHECK(observer.finish(7));

  CHECK_EQ(sink_lines.size(), 2u);
  CHECK_STR(sink_lines[0],
            "STATE seq=1 name=boot prev=none trigger=process_start detail=- "
            "frame=0 elapsed_ms=0 dwell_ms=0 visits=1 coverage=1/9");
  CHECK_STR(sink_lines[1],
            "STATE seq=2 name=title prev=boot trigger=boot_done "
            "detail=manifest_ok frame=0 elapsed_ms=10 dwell_ms=10 visits=1 "
            "coverage=2/9");

  const std::vector<dg::core::TelemetryEntry> entries =
      telemetry.ring_snapshot();
  CHECK_EQ(entries.size(), 3u);
  CHECK_EQ(telemetry.total_records(), 3u);
  if (entries.size() == 3u) {
    CHECK_EQ(entries[0].sequence, 1u);
    CHECK_STR(entries[0].category, "telemetry");
    CHECK_STR(entries[0].message, sink_lines[0]);
    CHECK(entries[0].line.find("[INFO ] telemetry: STATE ") !=
          std::string::npos);
    CHECK_STR(entries[1].message, sink_lines[1]);
    CHECK_STR(entries[2].message, observer.summaryLine());
    CHECK(entries[2].message.find("STATE_SUMMARY transitions=2 coverage=2/9 ") ==
          0u);
  }

  // Detaching telemetry stops record emission while the local sink and event
  // log keep working.
  observer.bindTelemetry(nullptr);
  CHECK(observer.enter(RuntimeFlowState::Menu, "title_continue"));
  CHECK_EQ(telemetry.total_records(), 3u);
  CHECK_EQ(sink_lines.size(), 3u);
  CHECK_EQ(observer.events().size(), 3u);

  // Re-binding resumes emission for subsequent transitions.
  observer.bindTelemetry(&telemetry);
  CHECK(observer.enter(RuntimeFlowState::Bar, "menu_new_game"));
  CHECK_EQ(telemetry.total_records(), 4u);
  CHECK_EQ(telemetry.ring_snapshot().back().sequence, 4u);

  // finish() after already finished emits no extra telemetry.
  CHECK(!observer.finish(8));
  CHECK_EQ(telemetry.total_records(), 4u);
}

void test_telemetry_field_grammar() {
  std::printf("[test] telemetry_field_grammar\n");
  std::uint64_t now = 0;
  RuntimeStateTelemetry observer(nullptr, [&now]() { return now; });
  for (std::size_t i = 0; i < kRuntimeFlowStateCount; ++i) {
    CHECK(observer.enter(kFullFlow[i], "flow", "step"));
  }
  // Every STATE line is single-line and retains the expected key count.
  for (const RuntimeStateEvent& event : observer.events()) {
    CHECK(event.line.find('\n') == std::string::npos);
    CHECK(event.line.find('\r') == std::string::npos);
    std::size_t tokens = 1;  // leading "STATE"
    for (std::size_t i = 0; i < event.line.size(); ++i) {
      if (event.line[i] == ' ') {
        ++tokens;
      }
    }
    CHECK_EQ(tokens, 11u);  // STATE + 10 key=value fields
  }
}

}  // namespace

int main() {
  test_names_and_parse();
  test_sanitize_tokens();
  test_initial_state_and_invalid_entries();
  test_full_flow_format_and_summary();
  test_revisit_coverage_and_empty_trigger();
  test_empty_finish_summary();
  test_sink_and_telemetry_integration();
  test_telemetry_field_grammar();

  if (g_failures != 0) {
    std::printf("dg_ps4_state_telemetry_tests: %d failure(s)\n", g_failures);
    return 1;
  }
  std::printf("dg_ps4_state_telemetry_tests: all checks passed\n");
  return 0;
}
