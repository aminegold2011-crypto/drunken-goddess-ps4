// Unit tests for dg::perf (task p81). Deterministic: all clocks are injected.
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

#include "core/telemetry.h"
#include "dg/perf/perf_harness.hpp"
#include "platform/platform_config.h"

namespace {

using namespace dg::perf;
using dg::core::MemoryCategory;
using dg::core::Telemetry;
using dg::core::TelemetryConfig;

int g_failures = 0;

#define CHECK(cond)                                                          \
  do {                                                                       \
    if (!(cond)) {                                                           \
      std::cerr << __FILE__ << ":" << __LINE__ << ": CHECK failed: " #cond   \
                << '\n';                                                     \
      ++g_failures;                                                          \
    }                                                                        \
  } while (0)

#define CHECK_EQ(actual, expected)                                           \
  do {                                                                       \
    const auto _a = (actual);                                                \
    const auto _e = (expected);                                              \
    if (!(_a == _e)) {                                                       \
      std::cerr << __FILE__ << ":" << __LINE__ << ": CHECK_EQ failed: "      \
                << #actual << " = " << _a << " expected " << _e << '\n';     \
      ++g_failures;                                                          \
    }                                                                        \
  } while (0)

bool contains(const std::string& haystack, const std::string& needle) {
  return haystack.find(needle) != std::string::npos;
}

void test_budget_profile_matches_constraints() {
  const BudgetProfile& p = base_ps4_budget_profile();
  CHECK_EQ(p.name, std::string("base_ps4_8gb"));
  CHECK_EQ(p.game_pool_bytes, 5368709120ull);  // 5.0 GiB
  CHECK_EQ(p.console_memory_total_bytes, 8589934592ull);
  CHECK(std::fabs(p.frame_budget_ms - 16.667) < 1e-9);
  CHECK(std::fabs(p.frame_hard_cap_ms - 33.333) < 1e-9);

  const StageBudget& update = p.stages[frame_stage_index(FrameStage::Update)];
  CHECK(std::fabs(update.target_ms - 4.0) < 1e-9);
  CHECK(std::fabs(update.hard_cap_ms - 7.0) < 1e-9);
  const StageBudget& render =
      p.stages[frame_stage_index(FrameStage::RenderRecord)];
  CHECK(std::fabs(render.target_ms - 4.0) < 1e-9);
  CHECK(std::fabs(render.hard_cap_ms - 7.0) < 1e-9);
  const StageBudget& audio = p.stages[frame_stage_index(FrameStage::Audio)];
  CHECK(std::fabs(audio.target_ms - 0.5) < 1e-9);
  CHECK(std::fabs(audio.hard_cap_ms - 1.5) < 1e-9);
  const StageBudget& streaming =
      p.stages[frame_stage_index(FrameStage::Streaming)];
  CHECK(std::fabs(streaming.target_ms - 1.0) < 1e-9);
  CHECK(std::fabs(streaming.hard_cap_ms - 3.0) < 1e-9);
  CHECK(std::fabs(p.streaming_read_budget.target_ms - 1.0) < 1e-9);
  CHECK(std::fabs(p.streaming_read_budget.hard_cap_ms - 3.0) < 1e-9);
  CHECK(!p.stages[frame_stage_index(FrameStage::Input)].budgeted());
  CHECK(!p.stages[frame_stage_index(FrameStage::Ui)].budgeted());
  CHECK(!p.stages[frame_stage_index(FrameStage::Present)].budgeted());

  const auto cat = [&](MemoryCategory c) {
    return static_cast<std::size_t>(c);
  };
  CHECK_EQ(p.category_target_bytes[cat(MemoryCategory::Executable)], 96 * kMiB);
  CHECK_EQ(p.category_hard_cap_bytes[cat(MemoryCategory::Executable)], 160 * kMiB);
  CHECK_EQ(p.category_target_bytes[cat(MemoryCategory::Textures)], 768 * kMiB);
  CHECK_EQ(p.category_hard_cap_bytes[cat(MemoryCategory::Textures)], 1024 * kMiB);
  CHECK_EQ(p.category_target_bytes[cat(MemoryCategory::Video)], 96 * kMiB);
  CHECK_EQ(p.category_hard_cap_bytes[cat(MemoryCategory::Video)], 128 * kMiB);
  CHECK_EQ(p.category_target_bytes[cat(MemoryCategory::FileCache)], 32 * kMiB);
  CHECK_EQ(p.category_hard_cap_bytes[cat(MemoryCategory::FileCache)], 64 * kMiB);
  // Section 3 totals: 1,768 / 2,496 MiB with video; 1,672 / 2,368 without.
  CHECK_EQ(p.total_target_video_active_bytes, 1768ull * kMiB);
  CHECK_EQ(p.total_hard_cap_video_active_bytes, 2496ull * kMiB);
  CHECK_EQ(p.total_target_no_video_bytes, 1672ull * kMiB);
  CHECK_EQ(p.total_hard_cap_no_video_bytes, 2368ull * kMiB);
  CHECK_EQ(p.draw_calls_target, 400ull);
  CHECK_EQ(p.draw_calls_hard_cap, 1000ull);
  CHECK_EQ(p.texture_switches_target, 128ull);
  CHECK_EQ(p.texture_switches_hard_cap, 256ull);
}

void test_timing_summary() {
  TimingStats empty = summarize_timing_nanos({});
  CHECK_EQ(empty.count, 0ull);
  CHECK_EQ(empty.mean_ms, 0.0);
  CHECK_EQ(empty.p95_ms, 0.0);

  std::vector<std::uint64_t> samples;
  for (int i = 1; i <= 10; ++i) {
    samples.push_back(static_cast<std::uint64_t>(i) * 1000000ull);  // 1..10 ms
  }
  const TimingStats s = summarize_timing_nanos(samples);
  CHECK_EQ(s.count, 10ull);
  CHECK(std::fabs(s.mean_ms - 5.5) < 1e-9);
  CHECK(std::fabs(s.min_ms - 1.0) < 1e-9);
  CHECK(std::fabs(s.max_ms - 10.0) < 1e-9);
  CHECK(std::fabs(s.p50_ms - 5.0) < 1e-9);
  CHECK(std::fabs(s.p95_ms - 10.0) < 1e-9);
  CHECK(std::fabs(s.p99_ms - 10.0) < 1e-9);
  // Unsorted input must not change the result.
  std::vector<std::uint64_t> shuffled = {5000000, 1000000, 10000000,
                                         3000000, 9000000, 2000000,
                                         8000000, 4000000, 7000000, 6000000};
  const TimingStats s2 = summarize_timing_nanos(shuffled);
  CHECK(std::fabs(s2.p50_ms - 5.0) < 1e-9);
  CHECK(std::fabs(s2.mean_ms - 5.5) < 1e-9);
}

void test_frame_profiler_and_budgets() {
  const BudgetProfile& profile = base_ps4_budget_profile();
  // Fake clock in nanoseconds; begin/end pairs measure scripted totals.
  std::uint64_t now = 1000000;
  FrameProfiler profiler(&profile, [&now]() { return now; });
  CHECK(&profiler.profile() == &profile);

  // Frame 1: 20 ms total, update 5 ms (over target, under cap), audio 0.6 ms
  // (over target, under cap), render 8 ms (over cap).
  profiler.begin_frame();
  CHECK(profiler.in_frame());
  profiler.begin_frame();  // ignored while a frame is open
  profiler.add_stage(FrameStage::Input, 200000);       // 0.2 ms
  profiler.add_stage(FrameStage::Update, 5000000);     // 5.0 ms
  profiler.add_stage(FrameStage::RenderRecord, 8000000);  // 8.0 ms
  profiler.add_stage(FrameStage::Audio, 600000);       // 0.6 ms
  DrawCounters d1;
  d1.draw_calls = 401;
  d1.triangles = 802;
  d1.vertices = 2406;
  d1.texture_binds = 10;
  d1.texture_switches = 130;
  d1.pipeline_switches = 5;
  d1.render_target_switches = 1;
  profiler.set_current_draws(d1);
  now = 1000000 + 20000000;  // +20 ms
  profiler.end_frame();
  CHECK(!profiler.in_frame());
  profiler.end_frame();  // ignored when no frame is open

  // Frame 2: 10 ms total using StageScope against the same fake clock.
  profiler.begin_frame();
  {
    auto scope = profiler.time_stage(FrameStage::Update);
    now += 3000000;  // 3 ms
  }
  profiler.add_draws(d1);  // duplicate counters -> 802 draws over cap
  profiler.end_frame_with_total(10000000);

  CHECK_EQ(profiler.frame_count(), 2ull);
  const FrameSummary summary = profiler.frame_summary();
  CHECK_EQ(summary.frames, 2ull);
  CHECK(std::fabs(summary.total.mean_ms - 15.0) < 1e-9);
  CHECK(std::fabs(summary.total.max_ms - 20.0) < 1e-9);
  CHECK(std::fabs(summary.total.p50_ms - 10.0) < 1e-9);
  CHECK(std::fabs(summary.total.p95_ms - 20.0) < 1e-9);
  CHECK(std::fabs(summary.fps - 1000.0 / 15.0) < 1e-9);
  CHECK_EQ(summary.over_budget, 1ull);
  CHECK_EQ(summary.over_hard_cap, 0ull);

  const StageSummary& update =
      summary.stages[frame_stage_index(FrameStage::Update)];
  CHECK_EQ(update.over_target, 1ull);  // frame 1 (5 ms), frame 2 (3 ms ok)
  CHECK_EQ(update.over_cap, 0ull);
  CHECK(std::fabs(update.timing.mean_ms - 4.0) < 1e-9);
  const StageSummary& render =
      summary.stages[frame_stage_index(FrameStage::RenderRecord)];
  CHECK_EQ(render.over_target, 1ull);
  CHECK_EQ(render.over_cap, 1ull);
  const StageSummary& audio = summary.stages[frame_stage_index(FrameStage::Audio)];
  CHECK_EQ(audio.over_target, 1ull);
  CHECK_EQ(audio.over_cap, 0ull);
  // Unbudgeted stage never counts as over budget.
  const StageSummary& input = summary.stages[frame_stage_index(FrameStage::Input)];
  CHECK_EQ(input.over_target, 0ull);
  CHECK_EQ(input.over_cap, 0ull);
  CHECK(std::fabs(input.timing.mean_ms - 0.1) < 1e-9);

  const DrawSummary draws = profiler.draw_summary();
  CHECK_EQ(draws.frames, 2ull);
  CHECK_EQ(draws.total.draw_calls, 802ull);
  CHECK_EQ(draws.total.triangles, 1604ull);
  CHECK_EQ(draws.total.vertices, 4812ull);
  CHECK_EQ(draws.total.texture_switches, 260ull);
  CHECK(std::fabs(draws.draw_calls_mean - 401.0) < 1e-9);
  CHECK_EQ(draws.draw_calls_max, 401ull);
  // Each frame records 401 draws by itself (draw counters reset at
  // begin_frame), so the 400 target is exceeded but the 1000 cap is not.
  CHECK_EQ(draws.over_draw_target, 2ull);
  CHECK_EQ(draws.over_draw_cap, 0ull);
  CHECK_EQ(draws.over_texture_switch_target, 2ull);
  CHECK_EQ(draws.over_texture_switch_cap, 0ull);
}

void test_frame_summary_lines() {
  const BudgetProfile& profile = base_ps4_budget_profile();
  FrameProfiler profiler(&profile, []() { return 0ull; });
  profiler.begin_frame();
  profiler.add_stage(FrameStage::Update, 4500000);
  DrawCounters d;
  d.draw_calls = 96;
  d.triangles = 192;
  d.vertices = 576;
  d.texture_binds = 8;
  d.texture_switches = 8;
  d.pipeline_switches = 8;
  d.render_target_switches = 1;
  profiler.set_current_draws(d);
  profiler.end_frame_with_total(20000000);
  const FrameSample& sample = profiler.samples().back();
  CHECK(sample.over_target);
  CHECK(!sample.over_cap);
  const std::string frame_line =
      FrameProfiler::format_frame_line(sample, profile);
  CHECK(contains(frame_line, "PERF_FRAME frame=1 total_ms=20.000"));
  CHECK(contains(frame_line, "update_ms=4.500"));
  CHECK(contains(frame_line, "render_ms=0.000"));
  CHECK(contains(frame_line, "draws=96 tris=192 verts=576 tex_binds=8 "
                             "tex_switches=8 pipe_switches=8 rt_switches=1"));
  CHECK(contains(frame_line, "over_target=1 over_cap=0"));

  const std::vector<std::string> lines = profiler.format_summary_lines();
  CHECK_EQ(lines.size(), 9ull);  // frame summary + 7 stages + draw summary
  CHECK(contains(lines[0], "PERF_FRAME_SUMMARY frames=1 mean_ms=20.000"));
  CHECK(contains(lines[0], "fps=50.00 budget_ms=16.667 hard_cap_ms=33.333"));
  CHECK(contains(lines[0], "over_budget=1 over_hard_cap=0"));
  bool saw_update = false;
  bool saw_draw = false;
  for (const std::string& line : lines) {
    if (contains(line, "PERF_STAGE stage=update")) {
      saw_update = true;
      CHECK(contains(line, "mean_ms=4.500"));
      CHECK(contains(line, "target_ms=4.000 cap_ms=7.000"));
      CHECK(contains(line, "over_target=1 over_cap=0"));
    }
    if (contains(line, "PERF_DRAW_SUMMARY")) {
      saw_draw = true;
      CHECK(contains(line, "draw_calls_total=96 draw_calls_mean=96.000"));
      CHECK(contains(line, "draw_target=400 draw_cap=1000"));
      CHECK(contains(line, "tex_switch_target=128 tex_switch_cap=256"));
      CHECK(contains(line, "over_draw_target=0 over_draw_cap=0"));
    }
  }
  CHECK(saw_update);
  CHECK(saw_draw);
}

void test_memory_accountant() {
  TelemetryConfig cfg;
  Telemetry telemetry(cfg);
  MemoryAccountant accountant(telemetry);
  const std::uint64_t mib = kMiB;

  accountant.set(MemoryCategory::Textures, 800ull * mib);  // over 768 target
  accountant.add(MemoryCategory::Textures, 300ull * mib);  // 1100 MiB peak > cap
  CHECK_EQ(telemetry.memory_current(MemoryCategory::Textures), 1100ull * mib);
  accountant.set(MemoryCategory::Textures, 800ull * mib);  // shrink, keep peak
  CHECK_EQ(telemetry.memory_peak(MemoryCategory::Textures), 1100ull * mib);

  MemorySummary summary = accountant.summary();
  CHECK_EQ(summary.categories.size(), dg::core::kMemoryCategoryCount);
  CHECK_EQ(summary.categories[static_cast<std::size_t>(MemoryCategory::Textures)]
               .peak_bytes,
           1100ull * mib);
  CHECK_EQ(summary.categories[static_cast<std::size_t>(MemoryCategory::Textures)]
               .over_target,
           true);
  CHECK_EQ(summary.categories[static_cast<std::size_t>(MemoryCategory::Textures)]
               .over_cap,
           true);
  CHECK(!summary.video_active);
  CHECK_EQ(summary.effective_total_target_bytes, 1672ull * mib);
  CHECK_EQ(summary.effective_total_cap_bytes, 2368ull * mib);
  CHECK_EQ(summary.failures, 1ull);  // textures cap only (peak total 1100 MiB)

  accountant.set_video_active(true);
  summary = accountant.summary();
  CHECK(summary.video_active);
  CHECK_EQ(summary.effective_total_target_bytes, 1768ull * mib);
  CHECK_EQ(summary.effective_total_cap_bytes, 2496ull * mib);

  const std::vector<std::string> lines = accountant.format_lines();
  CHECK_EQ(lines.size(), dg::core::kMemoryCategoryCount + 1);
  bool saw_textures = false;
  bool saw_total = false;
  for (const std::string& line : lines) {
    if (contains(line, "PERF_MEMORY category=textures")) {
      saw_textures = true;
      CHECK(contains(line, "current_bytes=838860800"));
      CHECK(contains(line, "peak_bytes=1153433600"));
      CHECK(contains(line, "target_bytes=805306368 cap_bytes=1073741824"));
      CHECK(contains(line, "over_target=1 over_cap=1"));
    }
    if (contains(line, "PERF_MEMORY_TOTAL")) {
      saw_total = true;
      CHECK(contains(line, "profile=base_ps4_8gb"));
      CHECK(contains(line, "video_active=1"));
      CHECK(contains(line, "over_target=0 over_cap=0"));
      CHECK(contains(line, "process_rss_available="));
    }
  }
  CHECK(saw_textures);
  CHECK(saw_total);

  // Add an over-cap video allocation and check snapshot logging emits MEMORY
  // plus PERF_MEMORY records.
  accountant.set(MemoryCategory::Video, 130ull * mib);  // cap 128 MiB
  const auto entries = accountant.log_snapshot();
  CHECK(!entries.empty());
  bool saw_memory_total = false;
  bool saw_perf_memory = false;
  bool saw_perf_total = false;
  bool saw_video_cap = false;
  for (const auto& entry : entries) {
    if (contains(entry.message, "MEMORY_TOTAL")) saw_memory_total = true;
    if (entry.category == "perf" &&
        contains(entry.message, "PERF_MEMORY_TOTAL")) {
      saw_perf_total = true;
      CHECK(contains(entry.message, "over_cap=0"));
      CHECK(contains(entry.message, "profile=base_ps4_8gb"));
    }
    if (entry.category == "perf" &&
        contains(entry.message, "PERF_MEMORY category=")) {
      saw_perf_memory = true;
    }
    if (entry.category == "perf" && contains(entry.message, "category=video") &&
        contains(entry.message, "over_cap=1")) {
      saw_video_cap = true;
    }
  }
  CHECK(saw_memory_total);
  CHECK(saw_perf_memory);
  CHECK(saw_perf_total);
  CHECK(saw_video_cap);
}

void test_resource_ledger() {
  const BudgetProfile& profile = base_ps4_budget_profile();
  ResourceLedger ledger;
  ledger.set(ResourceKind::Texture, "a", 100 * kMiB);
  ledger.set(ResourceKind::Texture, "b", 700 * kMiB);
  ledger.set(ResourceKind::Mesh, "m", 10 * kMiB);
  ledger.set(ResourceKind::AudioClip, "c", 5 * kMiB);
  CHECK_EQ(ledger.item_count(), 4ull);
  CHECK_EQ(ledger.total_bytes(), 815 * kMiB);
  ledger.set(ResourceKind::Texture, "a", 200 * kMiB);  // replace
  CHECK_EQ(ledger.total_bytes(), 915 * kMiB);
  ledger.set(ResourceKind::Mesh, "m", 0);  // remove
  CHECK_EQ(ledger.item_count(), 3ull);
  const std::vector<std::string> lines = ledger.format_lines(profile);
  CHECK_EQ(lines.size(), 2ull);  // textures (800 MiB > 768 target), audio (5 MiB)
  CHECK(contains(lines[0], "PERF_RESOURCE kind=texture items=2 bytes=943718400"));
  CHECK(contains(lines[0], "target_bytes=805306368 cap_bytes=1073741824"));
  CHECK(contains(lines[0], "over_target=1 over_cap=0"));
  CHECK(contains(lines[1], "PERF_RESOURCE kind=audio_clip items=1 bytes=5242880"));
  ledger.clear();
  CHECK_EQ(ledger.total_bytes(), 0ull);
}

void test_load_profiler() {
  std::uint64_t now = 0;
  LoadProfiler loads([&now]() { return now; });
  {
    auto scope = loads.time("file_a", "data", 2ull * kMiB, 1.0, 3.0);
    now += 2000000;  // 2 ms -> 2 MiB / 0.002 s = 1000 MiB/s
    const LoadProfiler::Sample& s = scope.finish();
    CHECK_EQ(s.name, std::string("file_a"));
    CHECK_EQ(s.bytes, 2ull * kMiB);
    CHECK_EQ(s.nanos, 2000000ull);
    CHECK(s.over_target);
    CHECK(!s.over_cap);
  }
  {
    auto scope = loads.time("file_b", "data", 1ull * kMiB, 1.0, 3.0);
    now += 500000;  // 0.5 ms -> 2000 MiB/s
    scope.finish();
  }
  {
    auto scope = loads.time("file_c", "stream", 65536, 1.0, 3.0);
    now += 4000000;  // 4 ms -> over cap
    scope.finish();
  }
  loads.record("load_only", "manifest", 100000, 1000000, 0.0, 0.0);
  CHECK_EQ(loads.samples().size(), 4ull);

  const LoadProfiler::Summary data = loads.summary_for_kind("data");
  CHECK_EQ(data.events, 2ull);
  CHECK_EQ(data.bytes, 3ull * kMiB);
  CHECK_EQ(data.total_nanos, 2500000ull);
  CHECK(std::fabs(data.timing.mean_ms - 1.25) < 1e-9);
  CHECK(std::fabs(data.timing.max_ms - 2.0) < 1e-9);
  CHECK_EQ(data.budgeted_events, 2ull);
  CHECK_EQ(data.over_target, 1ull);
  CHECK_EQ(data.over_cap, 0ull);
  CHECK(std::fabs(data.mean_mib_per_s - 1500.0) < 1e-6);
  CHECK(std::fabs(data.aggregate_mib_per_s - 1200.0) < 1e-6);

  const LoadProfiler::Summary stream = loads.summary_for_kind("stream");
  CHECK_EQ(stream.over_cap, 1ull);
  CHECK_EQ(stream.over_target, 1ull);

  const LoadProfiler::Summary all = loads.summary();
  CHECK_EQ(all.events, 4ull);
  CHECK_EQ(all.over_target, 2ull);
  CHECK_EQ(all.over_cap, 1ull);
  std::vector<std::string> kinds = loads.kinds();
  CHECK_EQ(kinds.size(), 3ull);
  CHECK_EQ(kinds[0], std::string("data"));
  CHECK_EQ(kinds[1], std::string("stream"));
  CHECK_EQ(kinds[2], std::string("manifest"));

  const std::string line = LoadProfiler::format_line(loads.samples()[0]);
  CHECK(contains(line, "PERF_LOAD name=file_a kind=data bytes=2097152 ms=2.000"));
  CHECK(contains(line, "mib_per_s=1000.000 target_ms=1.000 cap_ms=3.000"));
  CHECK(contains(line, "over_target=1 over_cap=0"));
  const std::string summary_line = LoadProfiler::format_summary_line(data);
  CHECK(contains(summary_line, "PERF_LOAD_SUMMARY kind=data events=2"));
  CHECK(contains(summary_line, "mean_mib_per_s=1500.000"));
  CHECK(contains(summary_line, "aggregate_mib_per_s=1200.000"));
  CHECK(contains(summary_line, "over_target=1 over_cap=0"));
  loads.clear();
  CHECK_EQ(loads.samples().size(), 0ull);
}

void test_perf_harness_log_file() {
  const std::string path = "dg_perf_test_telemetry.log";
  std::remove(path.c_str());
  TelemetryConfig cfg;
  cfg.log_file_path = path;
  cfg.create_log_directory = false;
  std::uint64_t now = 0;
  cfg.clock.monotonic_nanos = [&now]() { return now; };
  Telemetry telemetry(cfg);
  CHECK(telemetry.log_file_open());

  PerfHarnessConfig hc;
  hc.workload = "unit-test";
  hc.backend = "null";
  hc.width = 320;
  hc.height = 180;
  hc.clock = [&now]() { return now; };
  PerfHarness harness(telemetry, hc);
  CHECK_EQ(harness.profile().name, base_ps4_budget_profile().name);
  CHECK_EQ(harness.profile().game_pool_bytes,
           base_ps4_budget_profile().game_pool_bytes);
  harness.emit_begin();
  for (int i = 0; i < 3; ++i) {
    harness.frames().begin_frame();
    harness.frames().add_stage(FrameStage::Update, 2000000);
    DrawCounters d;
    d.draw_calls = 10 + static_cast<std::uint64_t>(i);
    harness.frames().set_current_draws(d);
    now += 10000000;  // 10 ms
    harness.end_frame();
  }
  harness.memory().set(MemoryCategory::Runtime, 8 * kMiB);
  harness.record_load("bundle_manifest", "manifest", 1048576, 3000000, 0.0, 0.0);
  harness.emit_summary();
  telemetry.flush();
  telemetry.close_log_file();

  CHECK_EQ(telemetry.frames_recorded(), 3ull);
  const std::string budget = harness.format_budget_line();
  CHECK(contains(budget, "PERF_BUDGET profile=base_ps4_8gb frames=3 ok=1"));
  CHECK(contains(budget, "warnings=0 failures=0"));

  std::ifstream in(path);
  CHECK(static_cast<bool>(in));
  std::string line;
  int session = 0, frames = 0, frame_summary = 0, stages = 0, draws = 0;
  int memory = 0, memory_total = 0, resources = 0, loads = 0, load_summaries = 0,
      budgets = 0;
  while (std::getline(in, line)) {
    if (contains(line, "perf: PERF_SESSION schema=dg.perf.session/1 "
                       "workload=unit-test target=host backend=null")) {
      ++session;
      CHECK(contains(line, "game_pool_bytes=5368709120"));
      CHECK(contains(line, "frame_budget_ms=16.667"));
    }
    if (contains(line, "perf: PERF_FRAME ")) ++frames;
    if (contains(line, "perf: PERF_FRAME_SUMMARY ")) ++frame_summary;
    if (contains(line, "perf: PERF_STAGE ")) ++stages;
    if (contains(line, "perf: PERF_DRAW_SUMMARY ")) ++draws;
    if (contains(line, "perf: PERF_MEMORY ")) ++memory;
    if (contains(line, "perf: PERF_MEMORY_TOTAL ")) ++memory_total;
    if (contains(line, "perf: PERF_RESOURCE ")) ++resources;
    if (contains(line, "perf: PERF_LOAD ")) ++loads;
    if (contains(line, "perf: PERF_LOAD_SUMMARY ")) ++load_summaries;
    if (contains(line, "perf: PERF_BUDGET ")) ++budgets;
  }
  CHECK_EQ(session, 1);
  CHECK_EQ(frames, 3);
  CHECK_EQ(frame_summary, 1);
  CHECK_EQ(stages, 7);
  CHECK_EQ(draws, 1);
  CHECK_EQ(memory, static_cast<int>(dg::core::kMemoryCategoryCount));
  CHECK_EQ(memory_total, 1);
  CHECK_EQ(resources, 0);
  CHECK_EQ(loads, 1);
  CHECK(load_summaries >= 2);  // "all" + manifest kind
  CHECK_EQ(budgets, 1);
  std::remove(path.c_str());

  // Failure scenario: a category over its hard cap makes PERF_BUDGET ok=0.
  Telemetry telemetry2;
  PerfHarness harness2(telemetry2, hc);
  harness2.memory().set(MemoryCategory::Video, 200 * kMiB);
  const std::string failed_budget = harness2.format_budget_line();
  CHECK(contains(failed_budget, " ok=0 "));
  CHECK(contains(failed_budget, "failures=1"));
}

void test_process_memory_sampling() {
  const ProcessMemoryInfo info = query_process_memory();
#if DG_PLATFORM_WINDOWS || DG_PLATFORM_LINUX
  CHECK(info.available);
  CHECK(info.rss_bytes > 0);
  CHECK(info.peak_rss_bytes >= info.rss_bytes);
#else
  CHECK(!info.available);
#endif
}

}  // namespace

int main() {
  test_budget_profile_matches_constraints();
  test_timing_summary();
  test_frame_profiler_and_budgets();
  test_frame_summary_lines();
  test_memory_accountant();
  test_resource_ledger();
  test_load_profiler();
  test_perf_harness_log_file();
  test_process_memory_sampling();
  if (g_failures != 0) {
    std::cerr << "dg_perf_tests: " << g_failures << " failure(s)\n";
    return 1;
  }
  std::cout << "dg_perf_tests: all checks passed\n";
  return 0;
}
