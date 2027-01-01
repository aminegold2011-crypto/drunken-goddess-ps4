#include <chrono>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "core/log.h"
#include "core/telemetry.h"
#include "platform/paths.h"
#include "platform/thread.h"
#include "platform/timer.h"
#include "test_framework.h"

using namespace dg::core;

namespace {

// 1700000000 = 2023-11-14T22:13:20Z (same fixed instant used by test_log.cpp).
constexpr std::int64_t kBaseEpochSeconds = 1700000000;
constexpr std::uint64_t kMiB = 1024ULL * 1024ULL;

struct FakeClock {
  std::uint64_t monotonic_ns = 0;

  TelemetryClock clock() {
    TelemetryClock result;
    result.monotonic_nanos = [this]() { return monotonic_ns; };
    result.wall_time = [this]() {
      return std::chrono::system_clock::time_point{
          std::chrono::duration_cast<std::chrono::system_clock::duration>(
              std::chrono::seconds{kBaseEpochSeconds} +
              std::chrono::nanoseconds{monotonic_ns})};
    };
    return result;
  }

  void advance_ms(std::uint64_t ms) { monotonic_ns += ms * 1000000ULL; }
};

int& tempCounter() {
  static int counter = 0;
  return counter;
}

std::string temp_log_path(const std::string& tag) {
  const std::string dir = dg::platform::pathJoin(
      dg::platform::tempDirectory(), "dgps4_telemetry_tests");
  return dg::platform::pathJoin(
      dir, tag + "_" + std::to_string(++tempCounter()) + "_" +
               std::to_string(dg::platform::monotonicNanos()) + ".log");
}

std::string unique_temp_dir(const std::string& tag) {
  return dg::platform::pathJoin(
      dg::platform::tempDirectory(),
      tag + "_" + std::to_string(++tempCounter()) + "_" +
          std::to_string(dg::platform::monotonicNanos()));
}

std::string read_file(const std::string& path) {
  std::ifstream in(path, std::ios::binary);
  std::ostringstream buffer;
  buffer << in.rdbuf();
  return buffer.str();
}

void write_file(const std::string& path, const std::string& data) {
  std::ofstream out(path, std::ios::binary | std::ios::trunc);
  out.write(data.data(), static_cast<std::streamsize>(data.size()));
}

int count_newlines(const std::string& text) {
  int count = 0;
  for (const char ch : text) {
    if (ch == '\n') {
      ++count;
    }
  }
  return count;
}

void remove_file(const std::string& path) { std::remove(path.c_str()); }

}  // namespace

TEST_CASE("telemetry.milestone_names_and_budgets") {
  CHECK_EQ(std::string(startup_milestone_name(StartupMilestone::ProcessStart)),
           "process_start");
  CHECK_EQ(std::string(startup_milestone_name(StartupMilestone::PlatformReady)),
           "platform_ready");
  CHECK_EQ(std::string(startup_milestone_name(StartupMilestone::PackageReady)),
           "package_ready");
  CHECK_EQ(std::string(startup_milestone_name(StartupMilestone::TitleReady)),
           "title_ready");
  CHECK_EQ(
      std::string(startup_milestone_name(StartupMilestone::InteractiveReady)),
      "interactive_ready");
  CHECK_EQ(
      std::string(startup_milestone_name(StartupMilestone::StartupComplete)),
      "startup_complete");

  for (std::size_t i = 0; i < kStartupMilestoneCount; ++i) {
    const auto stage = static_cast<StartupMilestone>(i);
    const auto parsed = parse_startup_milestone(startup_milestone_name(stage));
    REQUIRE(parsed.has_value());
    CHECK(*parsed == stage);
  }
  CHECK(!parse_startup_milestone("unknown").has_value());
  CHECK(!parse_startup_milestone("").has_value());

  const StartupMilestoneBudget platform =
      startup_milestone_budget(StartupMilestone::PlatformReady);
  CHECK_EQ(platform.target_ms, 150ULL);
  CHECK_EQ(platform.hard_cap_ms, 400ULL);
  const StartupMilestoneBudget package =
      startup_milestone_budget(StartupMilestone::PackageReady);
  CHECK_EQ(package.target_ms, 100ULL);
  CHECK_EQ(package.hard_cap_ms, 250ULL);
  const StartupMilestoneBudget title =
      startup_milestone_budget(StartupMilestone::TitleReady);
  CHECK_EQ(title.target_ms, 800ULL);
  CHECK_EQ(title.hard_cap_ms, 1500ULL);
  const StartupMilestoneBudget interactive =
      startup_milestone_budget(StartupMilestone::InteractiveReady);
  CHECK_EQ(interactive.target_ms, 300ULL);
  CHECK_EQ(interactive.hard_cap_ms, 700ULL);
  const StartupMilestoneBudget complete =
      startup_milestone_budget(StartupMilestone::StartupComplete);
  CHECK_EQ(complete.target_ms, 1500ULL);
  CHECK_EQ(complete.hard_cap_ms, 3000ULL);

  CHECK_EQ(std::string(memory_category_name(MemoryCategory::Executable)),
           "executable");
  CHECK_EQ(std::string(memory_category_name(MemoryCategory::Runtime)),
           "runtime");
  CHECK_EQ(std::string(memory_category_name(MemoryCategory::GpuDriver)),
           "gpu_driver");
  CHECK_EQ(std::string(memory_category_name(MemoryCategory::RenderTargets)),
           "render_targets");
  CHECK_EQ(std::string(memory_category_name(MemoryCategory::Textures)),
           "textures");
  CHECK_EQ(std::string(memory_category_name(MemoryCategory::Geometry)),
           "geometry");
  CHECK_EQ(std::string(memory_category_name(MemoryCategory::Audio)), "audio");
  CHECK_EQ(std::string(memory_category_name(MemoryCategory::Video)), "video");
  CHECK_EQ(std::string(memory_category_name(MemoryCategory::Gameplay)),
           "gameplay");
  CHECK_EQ(std::string(memory_category_name(MemoryCategory::Streaming)),
           "streaming");
  CHECK_EQ(std::string(memory_category_name(MemoryCategory::FileCache)),
           "file_cache");
  for (std::size_t i = 0; i < kMemoryCategoryCount; ++i) {
    const auto category = static_cast<MemoryCategory>(i);
    const auto parsed =
        parse_memory_category(memory_category_name(category));
    REQUIRE(parsed.has_value());
    CHECK(*parsed == category);
  }
  CHECK(!parse_memory_category("bogus").has_value());

  CHECK_EQ(escape_telemetry_field("a\nb\rc\td\x01"),
           std::string("a\\nb\\rc\\td\\x01"));
  CHECK_EQ(escape_telemetry_field("plain text"), std::string("plain text"));
}

TEST_CASE("telemetry.milestone_clock_and_format") {
  FakeClock clock;
  TelemetryConfig config;
  config.clock = clock.clock();
  config.ring_capacity = 16;
  Telemetry telemetry(config);

  const TelemetryEntry start =
      telemetry.milestone(StartupMilestone::ProcessStart);
  CHECK_EQ(start.sequence, 1ULL);
  CHECK(start.level == LogLevel::Info);
  CHECK_EQ(start.category, "telemetry");
  CHECK_EQ(start.line,
           "2023-11-14T22:13:20Z [INFO ] telemetry: MILESTONE name=process_start "
           "seq=1 t_ms=0 delta_ms=0 frames=0 mem_total_bytes=0 over_budget=0");

  clock.advance_ms(42);
  telemetry.set_memory_usage(MemoryCategory::Executable, 1000);
  telemetry.record_frame(16666667);
  const TelemetryEntry platform =
      telemetry.milestone(StartupMilestone::PlatformReady);
  CHECK_EQ(platform.sequence, 2ULL);
  CHECK(platform.level == LogLevel::Info);
  CHECK_EQ(platform.line,
           "2023-11-14T22:13:20Z [INFO ] telemetry: MILESTONE "
           "name=platform_ready seq=2 t_ms=42 delta_ms=42 frames=1 "
           "mem_total_bytes=1000 over_budget=0");

  // Delta 401 ms > 400 ms hard cap for PlatformReady -> WARN + over_budget=1.
  clock.advance_ms(401);
  const TelemetryEntry late =
      telemetry.milestone(StartupMilestone::PlatformReady);
  CHECK_EQ(late.sequence, 3ULL);
  CHECK(late.level == LogLevel::Warn);
  CHECK_EQ(late.line,
           "2023-11-14T22:13:20Z [WARN ] telemetry: MILESTONE "
           "name=platform_ready seq=3 t_ms=443 delta_ms=401 frames=1 "
           "mem_total_bytes=1000 over_budget=1");

  // Custom names are sanitized to a single key token; wall clock shows seconds.
  clock.advance_ms(2000);
  const TelemetryEntry custom = telemetry.milestone("phase one!");
  CHECK_EQ(custom.sequence, 4ULL);
  CHECK(custom.level == LogLevel::Info);
  CHECK_EQ(custom.line,
           "2023-11-14T22:13:22Z [INFO ] telemetry: MILESTONE "
           "name=phase_one_ seq=4 t_ms=2443 delta_ms=2000 frames=1 "
           "mem_total_bytes=1000 over_budget=0");

  // StartupComplete budget is total elapsed > 3000 ms hard cap.
  clock.advance_ms(1000);
  const TelemetryEntry complete =
      telemetry.milestone(StartupMilestone::StartupComplete);
  CHECK_EQ(complete.sequence, 5ULL);
  CHECK(complete.level == LogLevel::Warn);
  CHECK_EQ(complete.line,
           "2023-11-14T22:13:23Z [WARN ] telemetry: MILESTONE "
           "name=startup_complete seq=5 t_ms=3443 delta_ms=1000 frames=1 "
           "mem_total_bytes=1000 over_budget=1");

  CHECK_EQ(telemetry.milestones_recorded(), static_cast<std::size_t>(5));
  CHECK_EQ(telemetry.total_records(), 5ULL);

  const TelemetryEntry invalid = telemetry.milestone(StartupMilestone::Count);
  CHECK_EQ(invalid.sequence, 0ULL);
  CHECK_EQ(telemetry.total_records(), 5ULL);
}

TEST_CASE("telemetry.milestone_delta_matches_t_ms") {
  // Regression: sub-millisecond timestamps must not make delta_ms disagree
  // with t_ms - previous_t_ms (telemetry_check.py enforces the invariant).
  FakeClock clock;
  TelemetryConfig config;
  config.clock = clock.clock();
  Telemetry telemetry(config);

  struct Step {
    std::uint64_t advance_ns;
    StartupMilestone stage;
    std::uint64_t expected_t_ms;
    std::uint64_t expected_delta_ms;
  };
  const Step steps[] = {
      {0, StartupMilestone::ProcessStart, 0, 0},
      {900000, StartupMilestone::PackageReady, 0, 0},
      {1200000, StartupMilestone::TitleReady, 2, 2},
      {1400000, StartupMilestone::InteractiveReady, 3, 1},
      {0, StartupMilestone::StartupComplete, 3, 0},
  };
  for (const Step& step : steps) {
    clock.monotonic_ns += step.advance_ns;
    const TelemetryEntry entry = telemetry.milestone(step.stage);
    const std::string suffix = "t_ms=" + std::to_string(step.expected_t_ms) +
                               " delta_ms=" + std::to_string(step.expected_delta_ms) + " ";
    CHECK(entry.line.find(suffix) != std::string::npos);
  }
}

TEST_CASE("telemetry.frame_stats_and_percentiles") {
  FakeClock clock;
  TelemetryConfig config;
  config.clock = clock.clock();
  config.frame_window_samples = 4;
  config.frame_budget_nanos = 16666667ULL;
  config.ring_capacity = 32;
  Telemetry telemetry(config);

  FrameStatsSnapshot empty = telemetry.frame_stats();
  CHECK_EQ(empty.frames, 0ULL);
  CHECK_EQ(empty.min_nanos, 0ULL);
  CHECK_EQ(empty.max_nanos, 0ULL);
  CHECK_EQ(empty.p50_nanos, 0ULL);
  CHECK_EQ(empty.window_samples, 0ULL);
  CHECK_EQ(empty.window_capacity, 4ULL);
  CHECK_EQ(empty.over_budget_frames, 0ULL);
  CHECK(empty.mean_nanos == 0.0);
  CHECK(empty.fps == 0.0);

  telemetry.record_frame(10000000ULL);
  telemetry.record_frame(20000000ULL);
  telemetry.record_frame(15000000ULL);
  telemetry.record_frame(25000000ULL);
  FrameStatsSnapshot four = telemetry.frame_stats();
  CHECK_EQ(four.frames, 4ULL);
  CHECK_EQ(four.total_nanos, 70000000ULL);
  CHECK_EQ(four.min_nanos, 10000000ULL);
  CHECK_EQ(four.max_nanos, 25000000ULL);
  CHECK_EQ(four.p50_nanos, 15000000ULL);
  CHECK_EQ(four.p95_nanos, 25000000ULL);
  CHECK_EQ(four.p99_nanos, 25000000ULL);
  CHECK_EQ(four.window_samples, 4ULL);
  CHECK_EQ(four.over_budget_frames, 2ULL);  // 20 ms and 25 ms > 16.667 ms
  CHECK(four.mean_nanos == 17500000.0);

  // Fifth sample evicts the oldest window sample (10 ms); all-time min stays 5 ms.
  telemetry.record_frame(5000000ULL);
  const FrameStatsSnapshot five = telemetry.frame_stats();
  CHECK_EQ(five.frames, 5ULL);
  CHECK_EQ(five.total_nanos, 75000000ULL);
  CHECK_EQ(five.min_nanos, 5000000ULL);
  CHECK_EQ(five.max_nanos, 25000000ULL);
  CHECK_EQ(five.window_samples, 4ULL);
  CHECK_EQ(five.p50_nanos, 15000000ULL);  // sorted window: 5, 15, 20, 25 ms
  CHECK_EQ(five.p95_nanos, 25000000ULL);
  CHECK_EQ(five.p99_nanos, 25000000ULL);
  CHECK(five.mean_nanos == 15000000.0);
  CHECK_EQ(five.over_budget_frames, 2ULL);

  const TelemetryEntry log = telemetry.log_frame_stats();
  CHECK_EQ(log.sequence, 1ULL);
  CHECK(log.level == LogLevel::Warn);  // over_budget > 0
  CHECK_EQ(log.line,
           "2023-11-14T22:13:20Z [WARN ] telemetry: FRAME_STATS frames=5 "
           "window=4 mean_ms=15.000 min_ms=5.000 p50_ms=15.000 p95_ms=25.000 "
           "p99_ms=25.000 max_ms=25.000 fps=66.67 over_budget=2 "
           "budget_ms=16.667");

  telemetry.reset_frame_stats();
  empty = telemetry.frame_stats();
  CHECK_EQ(empty.frames, 0ULL);
  CHECK_EQ(empty.min_nanos, 0ULL);
  CHECK_EQ(empty.p50_nanos, 0ULL);

  // Direct formatting helper checks rounding and a zero-budget snapshot.
  FrameStatsSnapshot custom;
  custom.frames = 1;
  custom.total_nanos = 1000500ULL;
  custom.min_nanos = 1000500ULL;
  custom.max_nanos = 1000500ULL;
  custom.p50_nanos = 1000500ULL;
  custom.p95_nanos = 1000500ULL;
  custom.p99_nanos = 1000500ULL;
  custom.window_samples = 1;
  custom.window_capacity = 1;
  custom.mean_nanos = 1000500.0;
  custom.fps = 999.5;
  CHECK_EQ(format_frame_stats_message(custom, 2000000ULL),
           "FRAME_STATS frames=1 window=1 mean_ms=1.001 min_ms=1.001 "
           "p50_ms=1.001 p95_ms=1.001 p99_ms=1.001 max_ms=1.001 fps=999.50 "
           "over_budget=0 budget_ms=2.000");

  // Zero window capacity tracks count/min/max/mean but no percentiles.
  TelemetryConfig zero_window;
  zero_window.clock = clock.clock();
  zero_window.frame_window_samples = 0;
  Telemetry no_window(zero_window);
  no_window.record_frame(10000000ULL);
  no_window.record_frame(20000000ULL);
  const FrameStatsSnapshot no_p = no_window.frame_stats();
  CHECK_EQ(no_p.frames, 2ULL);
  CHECK_EQ(no_p.window_samples, 0ULL);
  CHECK_EQ(no_p.window_capacity, 0ULL);
  CHECK_EQ(no_p.min_nanos, 10000000ULL);
  CHECK_EQ(no_p.max_nanos, 20000000ULL);
  CHECK_EQ(no_p.p50_nanos, 0ULL);
  CHECK_EQ(no_p.p95_nanos, 0ULL);
  CHECK_EQ(no_p.p99_nanos, 0ULL);
  CHECK(no_p.mean_nanos == 15000000.0);
}

TEST_CASE("telemetry.memory_counters_and_peaks") {
  FakeClock clock;
  TelemetryConfig config;
  config.clock = clock.clock();
  config.ring_capacity = 16;
  Telemetry telemetry(config);

  CHECK_EQ(telemetry.memory_current(MemoryCategory::Executable), 0ULL);
  CHECK_EQ(telemetry.memory_peak(MemoryCategory::Executable), 0ULL);

  telemetry.set_memory_usage(MemoryCategory::Executable, 1000);
  telemetry.add_memory_usage(MemoryCategory::Runtime, 500);
  telemetry.add_memory_usage(MemoryCategory::Runtime, 300);
  CHECK_EQ(telemetry.memory_current(MemoryCategory::Runtime), 800ULL);
  telemetry.add_memory_usage(MemoryCategory::Runtime, -1000);  // clamps at zero
  CHECK_EQ(telemetry.memory_current(MemoryCategory::Runtime), 0ULL);
  CHECK_EQ(telemetry.memory_peak(MemoryCategory::Runtime), 800ULL);
  telemetry.set_memory_usage(MemoryCategory::Executable, 600);
  CHECK_EQ(telemetry.memory_current(MemoryCategory::Executable), 600ULL);
  CHECK_EQ(telemetry.memory_peak(MemoryCategory::Executable), 1000ULL);
  telemetry.add_memory_usage(MemoryCategory::Textures, 1048576);

  const MemorySnapshot snapshot = telemetry.memory_snapshot();
  CHECK_EQ(snapshot.categories.size(), kMemoryCategoryCount);
  CHECK_EQ(snapshot.total_current_bytes, 600ULL + 0ULL + 1048576ULL);
  CHECK_EQ(snapshot.total_peak_bytes, 1000ULL + 800ULL + 1048576ULL);
  CHECK_EQ(snapshot.categories[static_cast<std::size_t>(
                 MemoryCategory::Textures)]
               .current_bytes,
           1048576ULL);

  const std::vector<TelemetryEntry> lines = telemetry.log_memory_snapshot();
  REQUIRE(lines.size() == static_cast<std::size_t>(4));
  CHECK_EQ(lines[0].sequence, 1ULL);
  CHECK_EQ(lines[0].line,
           "2023-11-14T22:13:20Z [INFO ] telemetry: MEMORY_TOTAL "
           "current_bytes=1049176 peak_bytes=1050376");
  CHECK_EQ(lines[1].line,
           "2023-11-14T22:13:20Z [INFO ] telemetry: MEMORY "
           "category=executable current_bytes=600 peak_bytes=1000");
  CHECK_EQ(lines[2].line,
           "2023-11-14T22:13:20Z [INFO ] telemetry: MEMORY "
           "category=runtime current_bytes=0 peak_bytes=800");
  CHECK_EQ(lines[3].line,
           "2023-11-14T22:13:20Z [INFO ] telemetry: MEMORY "
           "category=textures current_bytes=1048576 peak_bytes=1048576");
  CHECK_EQ(telemetry.total_records(), 4ULL);

  CHECK_EQ(format_memory_line(MemoryCategory::Textures, 1, 2),
           "MEMORY category=textures current_bytes=1 peak_bytes=2");
  CHECK_EQ(format_memory_total_line(3, 4),
           "MEMORY_TOTAL current_bytes=3 peak_bytes=4");
  CHECK_EQ(format_memory_line(MemoryCategory::Count, 1, 2),
           "MEMORY category=unknown current_bytes=1 peak_bytes=2");
}

TEST_CASE("telemetry.ring_buffer_rollover") {
  auto make_entry = [](std::uint64_t sequence) {
    TelemetryEntry entry;
    entry.sequence = sequence;
    entry.message = "m" + std::to_string(sequence);
    return entry;
  };

  TelemetryRingBuffer ring(3);
  CHECK_EQ(ring.capacity(), static_cast<std::size_t>(3));
  CHECK_EQ(ring.size(), static_cast<std::size_t>(0));
  ring.push(make_entry(1));
  ring.push(make_entry(2));
  CHECK_EQ(ring.size(), static_cast<std::size_t>(2));
  CHECK_EQ(ring.total_pushed(), 2ULL);
  CHECK_EQ(ring.overwritten(), 0ULL);
  std::vector<TelemetryEntry> entries = ring.entries();
  REQUIRE(entries.size() == static_cast<std::size_t>(2));
  CHECK_EQ(entries[0].sequence, 1ULL);
  CHECK_EQ(entries[1].sequence, 2ULL);

  ring.push(make_entry(3));
  ring.push(make_entry(4));  // overwrites 1; chronological order is 2, 3, 4
  CHECK_EQ(ring.size(), static_cast<std::size_t>(3));
  CHECK_EQ(ring.total_pushed(), 4ULL);
  CHECK_EQ(ring.overwritten(), 1ULL);
  entries = ring.entries();
  REQUIRE(entries.size() == static_cast<std::size_t>(3));
  CHECK_EQ(entries[0].sequence, 2ULL);
  CHECK_EQ(entries[1].sequence, 3ULL);
  CHECK_EQ(entries[2].sequence, 4ULL);

  ring.push(make_entry(5));  // chronological order is 3, 4, 5
  entries = ring.entries();
  REQUIRE(entries.size() == static_cast<std::size_t>(3));
  CHECK_EQ(entries[0].sequence, 3ULL);
  CHECK_EQ(entries[1].sequence, 4ULL);
  CHECK_EQ(entries[2].sequence, 5ULL);
  CHECK_EQ(ring.overwritten(), 2ULL);

  ring.clear();
  CHECK_EQ(ring.size(), static_cast<std::size_t>(0));
  CHECK_EQ(ring.total_pushed(), 0ULL);
  CHECK_EQ(ring.overwritten(), 0ULL);
  CHECK(ring.entries().empty());

  TelemetryRingBuffer zero(0);
  zero.push(make_entry(1));
  zero.push(make_entry(2));
  CHECK_EQ(zero.size(), static_cast<std::size_t>(0));
  CHECK_EQ(zero.total_pushed(), 2ULL);
  CHECK_EQ(zero.overwritten(), 2ULL);
  CHECK(zero.entries().empty());

  // Telemetry-level rollover: capacity 2, three records -> last two retained.
  FakeClock clock;
  TelemetryConfig config;
  config.clock = clock.clock();
  config.ring_capacity = 2;
  Telemetry telemetry(config);
  telemetry.log(LogLevel::Info, "ring", "one");
  telemetry.log(LogLevel::Info, "ring", "two");
  telemetry.log(LogLevel::Info, "ring", "three");
  CHECK_EQ(telemetry.ring_capacity(), static_cast<std::size_t>(2));
  CHECK_EQ(telemetry.ring_size(), static_cast<std::size_t>(2));
  CHECK_EQ(telemetry.ring_overwritten(), 1ULL);
  const std::vector<TelemetryEntry> snapshot = telemetry.ring_snapshot();
  REQUIRE(snapshot.size() == static_cast<std::size_t>(2));
  CHECK_EQ(snapshot[0].sequence, 2ULL);
  CHECK_EQ(snapshot[0].message, "two");
  CHECK_EQ(snapshot[1].sequence, 3ULL);
  CHECK_EQ(snapshot[1].message, "three");
}

TEST_CASE("telemetry.log_file_crash_safe") {
  FakeClock clock;
  const std::string path = temp_log_path("crash_safe");
  remove_file(path);

  TelemetryConfig config;
  config.log_file_path = path;
  config.clock = clock.clock();
  config.ring_capacity = 4;
  Telemetry telemetry(config);
  REQUIRE(telemetry.log_file_open());
  CHECK_EQ(telemetry.log_file_path(), dg::platform::normalizePath(path));
  CHECK(telemetry.last_file_error().empty());

  const TelemetryEntry milestone =
      telemetry.milestone(StartupMilestone::ProcessStart);
  // Flushed per line: visible while Telemetry is still alive.
  std::string contents = read_file(path);
  CHECK_EQ(contents, milestone.line + "\n");
  CHECK_EQ(telemetry.file_lines_written(), 1ULL);
  CHECK_EQ(telemetry.file_bytes_written(),
           static_cast<std::uint64_t>(milestone.line.size() + 1));

  clock.advance_ms(10);
  const TelemetryEntry second =
      telemetry.log(LogLevel::Info, "app", "line two");
  contents = read_file(path);
  CHECK_EQ(contents, milestone.line + "\n" + second.line + "\n");
  CHECK_EQ(telemetry.file_lines_written(), 2ULL);

  // Embedded CR/LF/TAB are escaped so every record stays one line.
  telemetry.log(LogLevel::Info, "app", "multi\nline\rmsg\t!");
  contents = read_file(path);
  CHECK(contents.find("app: multi\\nline\\rmsg\\t!\n") != std::string::npos);
  CHECK_EQ(count_newlines(contents), 3);
  CHECK_EQ(telemetry.file_lines_written(), 3ULL);

  telemetry.close_log_file();
  CHECK(!telemetry.log_file_open());
  telemetry.log(LogLevel::Info, "app", "not written");
  CHECK_EQ(telemetry.total_records(), 4ULL);
  contents = read_file(path);
  CHECK(contents.find("not written") == std::string::npos);
  CHECK_EQ(count_newlines(contents), 3);
  remove_file(path);

  // Partial trailing line from an earlier crashed run is repaired on open.
  const std::string partial_path = temp_log_path("partial");
  write_file(partial_path, "partial-without-newline");
  TelemetryConfig partial_config;
  partial_config.log_file_path = partial_path;
  partial_config.clock = clock.clock();
  Telemetry partial(partial_config);
  REQUIRE(partial.log_file_open());
  const TelemetryEntry after = partial.log(LogLevel::Info, "app", "after crash");
  contents = read_file(partial_path);
  CHECK_EQ(contents, "partial-without-newline\n" + after.line + "\n");
  partial.close_log_file();
  remove_file(partial_path);

  // Appending to a newline-terminated file does not insert a blank line.
  const std::string append_path = temp_log_path("append");
  remove_file(append_path);
  TelemetryConfig append_config;
  append_config.log_file_path = append_path;
  append_config.clock = clock.clock();
  {
    Telemetry first_session(append_config);
    REQUIRE(first_session.log_file_open());
    first_session.log(LogLevel::Info, "app", "session one");
  }
  {
    Telemetry second_session(append_config);
    REQUIRE(second_session.log_file_open());
    second_session.log(LogLevel::Info, "app", "session two");
  }
  contents = read_file(append_path);
  CHECK_EQ(count_newlines(contents), 2);
  CHECK(contents.find("session one\n") != std::string::npos);
  CHECK(contents.find("session two\n") != std::string::npos);
  CHECK(contents.find("\n\n") == std::string::npos);
  remove_file(append_path);

  // Missing parent directories are created when create_log_directory is true.
  const std::string nested = dg::platform::pathJoin(
      dg::platform::pathJoin(unique_temp_dir("dgps4_telemetry_nested"), "sub"),
      "telemetry.log");
  TelemetryConfig nested_config;
  nested_config.log_file_path = nested;
  Telemetry nested_log(nested_config);
  CHECK(nested_log.log_file_open());
  const TelemetryEntry nested_entry =
      nested_log.log(LogLevel::Info, "app", "nested");
  CHECK_EQ(nested_entry.sequence, 1ULL);
  CHECK_EQ(count_newlines(read_file(nested)), 1);

  // Open failures leave telemetry usable in ring-only mode with an error string.
  const std::string missing = dg::platform::pathJoin(
      dg::platform::pathJoin(unique_temp_dir("dgps4_telemetry_missing"),
                             "absent"),
      "telemetry.log");
  TelemetryConfig missing_config;
  missing_config.log_file_path = missing;
  missing_config.create_log_directory = false;
  Telemetry no_file(missing_config);
  CHECK(!no_file.log_file_open());
  CHECK(!no_file.last_file_error().empty());
  std::string open_error = "stale";
  CHECK(!no_file.open_log_file("", &open_error));
  CHECK(open_error.find("empty") != std::string::npos);
  no_file.log(LogLevel::Info, "app", "ring only");
  CHECK_EQ(no_file.ring_size(), static_cast<std::size_t>(1));
}

TEST_CASE("telemetry.logger_hook_and_echo") {
  FakeClock clock;
  const std::string path = temp_log_path("hook");
  remove_file(path);

  TelemetryConfig config;
  config.log_file_path = path;
  config.clock = clock.clock();
  config.ring_capacity = 8;
  Telemetry telemetry(config);

  std::vector<LogRecord> echoed;
  telemetry.set_echo_sink(
      [&echoed](const LogRecord& record) { echoed.push_back(record); });

  Logger logger(LogLevel::Debug);
  telemetry.attach_to_logger(logger);
  CHECK_EQ(logger.sink_count(), static_cast<std::size_t>(1));

  const auto fixed_time =
      std::chrono::system_clock::time_point{std::chrono::seconds{kBaseEpochSeconds}};
  logger.log(LogLevel::Info, "app", "hello", fixed_time);
  logger.log(LogLevel::Warn, "net", "two\nlines", fixed_time);
  logger.log(LogLevel::Fatal, "crash", "boom", fixed_time);

  CHECK(echoed.empty());  // ingested logger records never echo back
  CHECK_EQ(telemetry.total_records(), 3ULL);
  const std::vector<TelemetryEntry> ring = telemetry.ring_snapshot();
  REQUIRE(ring.size() == static_cast<std::size_t>(3));
  CHECK_EQ(ring[0].line, "2023-11-14T22:13:20Z [INFO ] app: hello");
  CHECK_EQ(ring[1].line, "2023-11-14T22:13:20Z [WARN ] net: two\\nlines");
  CHECK_EQ(ring[2].line, "2023-11-14T22:13:20Z [FATAL] crash: boom");
  CHECK(ring[2].level == LogLevel::Fatal);
  CHECK_EQ(ring[2].time, fixed_time);

  const std::string contents = read_file(path);
  CHECK_EQ(contents, ring[0].line + "\n" + ring[1].line + "\n" +
                         ring[2].line + "\n");
  CHECK_EQ(count_newlines(contents), 3);

  // Generated records are echoed once with matching fields.
  clock.advance_ms(5);
  const TelemetryEntry generated =
      telemetry.milestone(StartupMilestone::ProcessStart);
  REQUIRE(echoed.size() == static_cast<std::size_t>(1));
  CHECK_EQ(echoed[0].category, "telemetry");
  CHECK_EQ(echoed[0].message, generated.message);
  CHECK(echoed[0].time == generated.time);
  CHECK(echoed[0].level == LogLevel::Info);

  // direct log() escapes category/message newlines and maps Off to Info.
  const TelemetryEntry direct =
      telemetry.log(LogLevel::Info, "custom", "a=b c=d\nnext");
  CHECK_EQ(direct.line,
           "2023-11-14T22:13:20Z [INFO ] custom: a=b c=d\\nnext");
  CHECK_EQ(echoed.size(), static_cast<std::size_t>(2));
  const TelemetryEntry off = telemetry.log(LogLevel::Off, "x", "y");
  CHECK(off.level == LogLevel::Info);
  CHECK_EQ(off.line, "2023-11-14T22:13:20Z [INFO ] x: y");

  logger.clear_sinks();
  CHECK_EQ(logger.sink_count(), static_cast<std::size_t>(0));
  remove_file(path);
}

TEST_CASE("telemetry.thread_safety") {
  const std::string path = temp_log_path("threads");
  remove_file(path);

  TelemetryConfig config;
  config.log_file_path = path;
  config.ring_capacity = 64;
  Telemetry telemetry(config);
  REQUIRE(telemetry.log_file_open());

  constexpr int kThreads = 4;
  constexpr int kPerThread = 50;
  std::vector<dg::platform::Thread> threads;
  threads.reserve(kThreads);
  for (int thread_index = 0; thread_index < kThreads; ++thread_index) {
    threads.emplace_back(
        [&telemetry, thread_index]() {
          for (int i = 0; i < kPerThread; ++i) {
            telemetry.log(LogLevel::Info, "worker",
                          "thread=" + std::to_string(thread_index) +
                              " i=" + std::to_string(i));
            telemetry.record_frame(16000000ULL +
                                   static_cast<std::uint64_t>(thread_index));
            if (i % 10 == 0) {
              telemetry.set_memory_usage(
                  MemoryCategory::Streaming,
                  static_cast<std::uint64_t>(i) * 1024ULL);
            }
          }
        },
        "telemetry-test");
  }
  for (dg::platform::Thread& thread : threads) {
    thread.join();
  }

  const std::uint64_t expected =
      static_cast<std::uint64_t>(kThreads * kPerThread);
  CHECK_EQ(telemetry.total_records(), expected);
  CHECK_EQ(telemetry.frames_recorded(), expected);
  CHECK_EQ(telemetry.file_lines_written(), expected);
  CHECK_EQ(telemetry.ring_size(), static_cast<std::size_t>(64));
  CHECK_EQ(telemetry.ring_overwritten(), expected - 64ULL);

  const std::string contents = read_file(path);
  CHECK_EQ(count_newlines(contents), static_cast<int>(expected));
  std::size_t position = 0;
  int lines = 0;
  while (position < contents.size()) {
    const std::size_t newline = contents.find('\n', position);
    REQUIRE(newline != std::string::npos);
    const std::string line = contents.substr(position, newline - position);
    // "<YYYY-MM-DDTHH:MM:SSZ> [INFO ] worker: thread=..." -> check fixed slots.
    REQUIRE(line.size() > 20);
    CHECK(line[4] == '-');
    CHECK(line[7] == '-');
    CHECK(line[10] == 'T');
    CHECK(line[13] == ':');
    CHECK(line[16] == ':');
    CHECK(line[19] == 'Z');
    CHECK_EQ(line.substr(20, 8), std::string(" [INFO ]"));
    CHECK_EQ(line.find(" worker: thread="), static_cast<std::size_t>(28));
    CHECK(line.find(" i=") != std::string::npos);
    ++lines;
    position = newline + 1;
  }
  CHECK_EQ(lines, static_cast<int>(expected));

  const std::vector<TelemetryEntry> snapshot = telemetry.ring_snapshot();
  REQUIRE(snapshot.size() == static_cast<std::size_t>(64));
  for (std::size_t i = 1; i < snapshot.size(); ++i) {
    CHECK(snapshot[i].sequence > snapshot[i - 1].sequence);
  }
  remove_file(path);
}

TEST_CASE("telemetry.fatal_handler_and_flush") {
  FakeClock clock;
  const std::string path = temp_log_path("fatal");
  remove_file(path);

  TelemetryConfig config;
  config.log_file_path = path;
  config.clock = clock.clock();
  Telemetry telemetry(config);
  REQUIRE(telemetry.log_file_open());

  CHECK(!Telemetry::fatal_handler_installed());
  std::string error = "stale";
  CHECK(telemetry.install_fatal_handler(&error));
  CHECK(error.empty());
  CHECK(Telemetry::fatal_handler_installed());

  // Only one process-wide handler may be installed.
  Telemetry other(TelemetryConfig{});
  std::string other_error;
  CHECK(!other.install_fatal_handler(&other_error));
  CHECK(!other_error.empty());

  clock.advance_ms(25);
  CHECK(telemetry.handle_fatal_message("boom\nsecond line"));
  const std::string contents = read_file(path);
  CHECK_EQ(contents,
           "2023-11-14T22:13:20Z [FATAL] crash: FATAL message=boom\\nsecond "
           "line\n");
  CHECK_EQ(telemetry.file_lines_written(), 1ULL);
  CHECK_EQ(telemetry.total_records(), 1ULL);
  const std::vector<TelemetryEntry> ring = telemetry.ring_snapshot();
  REQUIRE(ring.size() == static_cast<std::size_t>(1));
  CHECK(ring[0].level == LogLevel::Fatal);
  CHECK_EQ(ring[0].category, "crash");

  telemetry.uninstall_fatal_handler();
  CHECK(!Telemetry::fatal_handler_installed());
  CHECK(other.install_fatal_handler(&other_error));
  CHECK(Telemetry::fatal_handler_installed());
  other.uninstall_fatal_handler();
  CHECK(!Telemetry::fatal_handler_installed());
  remove_file(path);

  // Destructor uninstalls the handler automatically.
  const std::string auto_path = temp_log_path("fatal_auto");
  TelemetryConfig auto_config;
  auto_config.log_file_path = auto_path;
  auto_config.clock = clock.clock();
  {
    Telemetry scoped(auto_config);
    CHECK(scoped.install_fatal_handler(nullptr));
    CHECK(Telemetry::fatal_handler_installed());
  }
  CHECK(!Telemetry::fatal_handler_installed());
  remove_file(auto_path);
}

TEST_CASE("telemetry.default_path_and_summary") {
  dg::platform::AppPathOptions options;
  options.cacheOverride = "C:/dg-cache-test";
  CHECK_EQ(default_telemetry_log_path(options),
           "C:/dg-cache-test/logs/telemetry.log");

  TelemetryConfig defaults;
  CHECK_EQ(defaults.ring_capacity, static_cast<std::size_t>(256));
  CHECK_EQ(defaults.frame_window_samples, static_cast<std::size_t>(240));
  CHECK_EQ(defaults.frame_budget_nanos, 16666667ULL);
  CHECK(defaults.create_log_directory);
  CHECK(defaults.log_file_path.empty());

  FakeClock clock;
  TelemetryConfig config;
  config.clock = clock.clock();
  config.ring_capacity = 8;
  Telemetry telemetry(config);
  telemetry.milestone(StartupMilestone::ProcessStart);
  clock.advance_ms(10);
  telemetry.record_frame(20000000ULL);
  telemetry.set_memory_usage(MemoryCategory::Textures, kMiB);
  telemetry.log_frame_stats();

  CHECK_EQ(telemetry.summary(),
           "TELEMETRY_SUMMARY records=2 ring_size=2 ring_capacity=8 "
           "ring_overwritten=0 frames=1 milestones=1 log_file_open=0 "
           "log_file_bytes=0\n"
           "FRAME_STATS frames=1 window=1 mean_ms=20.000 min_ms=20.000 "
           "p50_ms=20.000 p95_ms=20.000 p99_ms=20.000 max_ms=20.000 "
           "fps=50.00 over_budget=1 budget_ms=16.667\n"
           "MEMORY_TOTAL current_bytes=1048576 peak_bytes=1048576");
}
