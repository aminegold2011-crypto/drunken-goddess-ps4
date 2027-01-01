#include "dg/perf/perf_harness.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <utility>

#include "platform/platform_config.h"

// platform_config.h defines every DG_PLATFORM_* macro to 0/1, so test the
// value rather than `defined()`; otherwise PS4 builds pick up <windows.h>.
#if DG_PLATFORM_WINDOWS
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <psapi.h>
#elif DG_PLATFORM_LINUX
#include <cstdio>
#endif

namespace dg::perf {
namespace {

using dg::core::MemoryCategory;
using dg::core::kMemoryCategoryCount;

std::string format_fixed(double value, int decimals) {
  if (!std::isfinite(value)) {
    value = 0.0;
  }
  char buffer[64];
  std::snprintf(buffer, sizeof(buffer), "%.*f", decimals, value);
  return std::string(buffer);
}

std::string format_ms(double ms) { return format_fixed(ms, 3); }

std::string format_fps(double fps) { return format_fixed(fps, 2); }

double nanos_to_ms(std::uint64_t nanos) {
  return static_cast<double>(nanos) / 1.0e6;
}

std::string sanitize_token(std::string_view text) {
  std::string out;
  out.reserve(text.size());
  for (const char ch : text) {
    const unsigned char u = static_cast<unsigned char>(ch);
    const bool keep = (u >= 'A' && u <= 'Z') || (u >= 'a' && u <= 'z') ||
                      (u >= '0' && u <= '9') || u == '_' || u == '-' ||
                      u == '.' || u == ':' || u == '/';
    out.push_back(keep ? ch : '_');
  }
  if (out.empty()) {
    out = "-";
  }
  return out;
}

std::uint64_t percentile_nanos(const std::vector<std::uint64_t>& sorted,
                               std::uint64_t percent) {
  if (sorted.empty()) {
    return 0;
  }
  const std::uint64_t n = static_cast<std::uint64_t>(sorted.size());
  const std::uint64_t rank = (percent * n + 99ull) / 100ull;
  const std::uint64_t clamped = rank == 0 ? 1 : (rank > n ? n : rank);
  return sorted[static_cast<std::size_t>(clamped - 1)];
}

std::uint64_t threshold_nanos(double ms) {
  if (!(ms > 0.0)) {
    return 0;
  }
  return static_cast<std::uint64_t>(ms * 1.0e6 + 0.5);
}

}  // namespace

// ---- Budget profile -------------------------------------------------------

const char* frame_stage_name(FrameStage stage) noexcept {
  switch (stage) {
    case FrameStage::Input:
      return "input";
    case FrameStage::Update:
      return "update";
    case FrameStage::Ui:
      return "ui";
    case FrameStage::RenderRecord:
      return "render_record";
    case FrameStage::Present:
      return "present";
    case FrameStage::Audio:
      return "audio";
    case FrameStage::Streaming:
      return "streaming";
    case FrameStage::Count:
      break;
  }
  return "unknown";
}

const BudgetProfile& base_ps4_budget_profile() {
  static const BudgetProfile profile = []() {
    BudgetProfile p;
    p.name = "base_ps4_8gb";
    p.description =
        "Base PS4: 8 GB unified GDDR5, 5.0 GiB game allowance; budget tables "
        "from docs/ps4/runtime_constraints.md sections 3, 4.1, 5.1 "
        "([ASSUMED] targets to validate on hardware)";
    p.console_memory_total_bytes = 8ull * kGiB;
    p.game_pool_bytes = 5ull * kGiB;
    p.frame_budget_ms = 16.667;
    p.frame_hard_cap_ms = 33.333;

    // Section 5.1 frame-time split at 60 FPS. Stages without a separate
    // budget row in the doc stay unbudgeted (0/0) and are reported only.
    p.stages[frame_stage_index(FrameStage::Input)] = {0.0, 0.0};
    p.stages[frame_stage_index(FrameStage::Update)] = {4.0, 7.0};
    p.stages[frame_stage_index(FrameStage::Ui)] = {0.0, 0.0};
    p.stages[frame_stage_index(FrameStage::RenderRecord)] = {4.0, 7.0};
    p.stages[frame_stage_index(FrameStage::Present)] = {0.0, 0.0};
    p.stages[frame_stage_index(FrameStage::Audio)] = {0.5, 1.5};
    p.stages[frame_stage_index(FrameStage::Streaming)] = {1.0, 3.0};
    p.streaming_read_budget = {1.0, 3.0};

    // Section 3 memory budget (MiB -> bytes).
    struct Row {
      MemoryCategory category;
      std::uint64_t target_mib;
      std::uint64_t cap_mib;
    };
    const Row rows[] = {
        {MemoryCategory::Executable, 96, 160},
        {MemoryCategory::Runtime, 48, 96},
        {MemoryCategory::GpuDriver, 160, 256},
        {MemoryCategory::RenderTargets, 40, 64},
        {MemoryCategory::Textures, 768, 1024},
        {MemoryCategory::Geometry, 192, 256},
        {MemoryCategory::Audio, 48, 64},
        {MemoryCategory::Video, 96, 128},
        {MemoryCategory::Gameplay, 192, 256},
        {MemoryCategory::Streaming, 96, 128},
        {MemoryCategory::FileCache, 32, 64},
    };
    std::uint64_t target_sum = 0;
    std::uint64_t cap_sum = 0;
    for (const Row& row : rows) {
      const std::size_t index = static_cast<std::size_t>(row.category);
      p.category_target_bytes[index] = row.target_mib * kMiB;
      p.category_hard_cap_bytes[index] = row.cap_mib * kMiB;
      target_sum += row.target_mib * kMiB;
      cap_sum += row.cap_mib * kMiB;
    }
    // Section 3 totals: 1,768 / 2,496 MiB with video active, 1,672 / 2,368
    // MiB without video (video row = 96 / 128 MiB).
    p.total_target_video_active_bytes = target_sum;  // 1768 MiB
    p.total_hard_cap_video_active_bytes = cap_sum;   // 2496 MiB
    const std::size_t video_index =
        static_cast<std::size_t>(MemoryCategory::Video);
    p.total_target_no_video_bytes =
        target_sum - p.category_target_bytes[video_index];
    p.total_hard_cap_no_video_bytes =
        cap_sum - p.category_hard_cap_bytes[video_index];

    p.draw_calls_target = 400;
    p.draw_calls_hard_cap = 1000;
    p.texture_switches_target = 128;
    p.texture_switches_hard_cap = 256;
    return p;
  }();
  return profile;
}

// ---- Timing summaries -----------------------------------------------------

TimingStats summarize_timing_nanos(const std::vector<std::uint64_t>& samples) {
  TimingStats out;
  out.count = static_cast<std::uint64_t>(samples.size());
  if (samples.empty()) {
    return out;
  }
  std::vector<std::uint64_t> sorted = samples;
  std::sort(sorted.begin(), sorted.end());
  long double sum = 0.0L;
  for (const std::uint64_t value : sorted) {
    sum += static_cast<long double>(value);
  }
  const double mean_nanos =
      static_cast<double>(sum / static_cast<long double>(sorted.size()));
  out.mean_ms = mean_nanos / 1.0e6;
  out.min_ms = nanos_to_ms(sorted.front());
  out.max_ms = nanos_to_ms(sorted.back());
  out.p50_ms = nanos_to_ms(percentile_nanos(sorted, 50));
  out.p95_ms = nanos_to_ms(percentile_nanos(sorted, 95));
  out.p99_ms = nanos_to_ms(percentile_nanos(sorted, 99));
  return out;
}

// ---- Draw counters --------------------------------------------------------

DrawCounters& DrawCounters::operator+=(const DrawCounters& other) noexcept {
  draw_calls += other.draw_calls;
  triangles += other.triangles;
  vertices += other.vertices;
  texture_binds += other.texture_binds;
  texture_switches += other.texture_switches;
  pipeline_switches += other.pipeline_switches;
  render_target_switches += other.render_target_switches;
  return *this;
}

DrawCounters operator+(DrawCounters lhs, const DrawCounters& rhs) noexcept {
  lhs += rhs;
  return lhs;
}

// ---- FrameProfiler --------------------------------------------------------

FrameProfiler::FrameProfiler(const BudgetProfile* profile, Clock clock)
    : profile_(profile != nullptr ? profile : &base_ps4_budget_profile()),
      clock_(std::move(clock)) {
  if (!clock_) {
    clock_ = []() { return dg::platform::monotonicNanos(); };
  }
}

void FrameProfiler::begin_frame() {
  if (in_frame_) {
    return;
  }
  in_frame_ = true;
  frame_start_nanos_ = clock_();
  current_ = FrameSample{};
  current_.index = next_frame_index_;
}

void FrameProfiler::add_stage(FrameStage stage, std::uint64_t nanos) {
  if (!in_frame_) {
    return;
  }
  const std::size_t index = frame_stage_index(stage);
  if (index < kFrameStageCount) {
    current_.stage_nanos[index] += nanos;
  }
}

FrameProfiler::StageScope FrameProfiler::time_stage(FrameStage stage) {
  return StageScope(this, stage);
}

void FrameProfiler::add_draws(const DrawCounters& delta) noexcept {
  if (in_frame_) {
    current_.draws += delta;
  }
}

void FrameProfiler::end_frame() {
  if (!in_frame_) {
    return;
  }
  const std::uint64_t now = clock_();
  const std::uint64_t total =
      now >= frame_start_nanos_ ? now - frame_start_nanos_ : 0;
  end_frame_with_total(total);
}

void FrameProfiler::end_frame_with_total(std::uint64_t total_nanos) {
  if (!in_frame_) {
    return;
  }
  in_frame_ = false;
  current_.total_nanos = total_nanos;
  const std::uint64_t budget = threshold_nanos(profile_->frame_budget_ms);
  const std::uint64_t hard_cap = threshold_nanos(profile_->frame_hard_cap_ms);
  current_.over_target = budget > 0 && total_nanos > budget;
  current_.over_cap = hard_cap > 0 && total_nanos > hard_cap;
  current_.index = next_frame_index_++;
  samples_.push_back(current_);
}

FrameProfiler::StageScope::StageScope(FrameProfiler* profiler, FrameStage stage)
    : profiler_(profiler), stage_(stage) {
  if (profiler_ != nullptr) {
    start_nanos_ = profiler_->clock_();
  }
}

FrameProfiler::StageScope::~StageScope() { finish(); }

FrameProfiler::StageScope::StageScope(StageScope&& other) noexcept
    : profiler_(other.profiler_),
      stage_(other.stage_),
      start_nanos_(other.start_nanos_) {
  other.profiler_ = nullptr;
}

FrameProfiler::StageScope& FrameProfiler::StageScope::operator=(
    StageScope&& other) noexcept {
  if (this != &other) {
    finish();
    profiler_ = other.profiler_;
    stage_ = other.stage_;
    start_nanos_ = other.start_nanos_;
    other.profiler_ = nullptr;
  }
  return *this;
}

void FrameProfiler::StageScope::finish() noexcept {
  if (profiler_ == nullptr) {
    return;
  }
  const std::uint64_t now = profiler_->clock_();
  const std::uint64_t elapsed =
      now >= start_nanos_ ? now - start_nanos_ : 0;
  profiler_->add_stage(stage_, elapsed);
  profiler_ = nullptr;
}

FrameSummary FrameProfiler::frame_summary() const {
  FrameSummary summary;
  summary.frames = static_cast<std::uint64_t>(samples_.size());
  summary.budget_ms = profile_->frame_budget_ms;
  summary.hard_cap_ms = profile_->frame_hard_cap_ms;
  if (samples_.empty()) {
    for (std::size_t i = 0; i < kFrameStageCount; ++i) {
      summary.stages[i].stage = static_cast<FrameStage>(i);
      summary.stages[i].target_ms = profile_->stages[i].target_ms;
      summary.stages[i].hard_cap_ms = profile_->stages[i].hard_cap_ms;
    }
    return summary;
  }

  std::vector<std::uint64_t> totals;
  totals.reserve(samples_.size());
  for (const FrameSample& sample : samples_) {
    totals.push_back(sample.total_nanos);
    if (sample.over_target) {
      ++summary.over_budget;
    }
    if (sample.over_cap) {
      ++summary.over_hard_cap;
    }
  }
  summary.total = summarize_timing_nanos(totals);
  summary.fps = summary.total.mean_ms > 0.0 ? 1000.0 / summary.total.mean_ms
                                            : 0.0;

  for (std::size_t i = 0; i < kFrameStageCount; ++i) {
    StageSummary& stage = summary.stages[i];
    stage.stage = static_cast<FrameStage>(i);
    stage.target_ms = profile_->stages[i].target_ms;
    stage.hard_cap_ms = profile_->stages[i].hard_cap_ms;
    const bool budgeted = profile_->stages[i].budgeted();
    const std::uint64_t target =
        threshold_nanos(profile_->stages[i].target_ms);
    const std::uint64_t cap =
        threshold_nanos(profile_->stages[i].hard_cap_ms);
    std::vector<std::uint64_t> values;
    values.reserve(samples_.size());
    for (const FrameSample& sample : samples_) {
      const std::uint64_t value = sample.stage_nanos[i];
      values.push_back(value);
      stage.total_nanos += value;
      if (budgeted && target > 0 && value > target) {
        ++stage.over_target;
      }
      if (budgeted && cap > 0 && value > cap) {
        ++stage.over_cap;
      }
    }
    stage.timing = summarize_timing_nanos(values);
  }
  return summary;
}

StageSummary FrameProfiler::stage_summary(FrameStage stage) const {
  const FrameSummary summary = frame_summary();
  const std::size_t index = frame_stage_index(stage);
  if (index >= kFrameStageCount) {
    return StageSummary{};
  }
  return summary.stages[index];
}

DrawSummary FrameProfiler::draw_summary() const {
  DrawSummary summary;
  summary.frames = static_cast<std::uint64_t>(samples_.size());
  if (samples_.empty()) {
    return summary;
  }
  for (const FrameSample& sample : samples_) {
    summary.total += sample.draws;
    summary.draw_calls_max =
        std::max(summary.draw_calls_max, sample.draws.draw_calls);
    summary.triangles_max =
        std::max(summary.triangles_max, sample.draws.triangles);
    summary.texture_switches_max = std::max(
        summary.texture_switches_max, sample.draws.texture_switches);
    if (sample.draws.draw_calls > profile_->draw_calls_target) {
      ++summary.over_draw_target;
    }
    if (sample.draws.draw_calls > profile_->draw_calls_hard_cap) {
      ++summary.over_draw_cap;
    }
    if (sample.draws.texture_switches > profile_->texture_switches_target) {
      ++summary.over_texture_switch_target;
    }
    if (sample.draws.texture_switches > profile_->texture_switches_hard_cap) {
      ++summary.over_texture_switch_cap;
    }
  }
  const double n = static_cast<double>(summary.frames);
  summary.draw_calls_mean =
      static_cast<double>(summary.total.draw_calls) / n;
  summary.triangles_mean = static_cast<double>(summary.total.triangles) / n;
  summary.texture_switches_mean =
      static_cast<double>(summary.total.texture_switches) / n;
  return summary;
}

std::string FrameProfiler::format_frame_line(const FrameSample& sample,
                                             const BudgetProfile& profile) {
  (void)profile;
  std::string line = "PERF_FRAME";
  line += " frame=" + std::to_string(sample.index);
  line += " total_ms=" + format_ms(nanos_to_ms(sample.total_nanos));
  line += " input_ms=" +
          format_ms(nanos_to_ms(
              sample.stage_nanos[frame_stage_index(FrameStage::Input)]));
  line += " update_ms=" +
          format_ms(nanos_to_ms(
              sample.stage_nanos[frame_stage_index(FrameStage::Update)]));
  line += " ui_ms=" +
          format_ms(nanos_to_ms(
              sample.stage_nanos[frame_stage_index(FrameStage::Ui)]));
  line += " render_ms=" +
          format_ms(nanos_to_ms(sample.stage_nanos[frame_stage_index(
              FrameStage::RenderRecord)]));
  line += " present_ms=" +
          format_ms(nanos_to_ms(
              sample.stage_nanos[frame_stage_index(FrameStage::Present)]));
  line += " audio_ms=" +
          format_ms(nanos_to_ms(
              sample.stage_nanos[frame_stage_index(FrameStage::Audio)]));
  line += " stream_ms=" +
          format_ms(nanos_to_ms(
              sample.stage_nanos[frame_stage_index(FrameStage::Streaming)]));
  line += " draws=" + std::to_string(sample.draws.draw_calls);
  line += " tris=" + std::to_string(sample.draws.triangles);
  line += " verts=" + std::to_string(sample.draws.vertices);
  line += " tex_binds=" + std::to_string(sample.draws.texture_binds);
  line += " tex_switches=" + std::to_string(sample.draws.texture_switches);
  line += " pipe_switches=" + std::to_string(sample.draws.pipeline_switches);
  line += " rt_switches=" + std::to_string(sample.draws.render_target_switches);
  line += " over_target=" + std::to_string(sample.over_target ? 1 : 0);
  line += " over_cap=" + std::to_string(sample.over_cap ? 1 : 0);
  return line;
}

std::vector<std::string> FrameProfiler::format_summary_lines() const {
  std::vector<std::string> lines;
  const FrameSummary summary = frame_summary();

  std::string frame_line = "PERF_FRAME_SUMMARY";
  frame_line += " frames=" + std::to_string(summary.frames);
  frame_line += " mean_ms=" + format_ms(summary.total.mean_ms);
  frame_line += " min_ms=" + format_ms(summary.total.min_ms);
  frame_line += " p50_ms=" + format_ms(summary.total.p50_ms);
  frame_line += " p95_ms=" + format_ms(summary.total.p95_ms);
  frame_line += " p99_ms=" + format_ms(summary.total.p99_ms);
  frame_line += " max_ms=" + format_ms(summary.total.max_ms);
  frame_line += " fps=" + format_fps(summary.fps);
  frame_line += " budget_ms=" + format_ms(summary.budget_ms);
  frame_line += " hard_cap_ms=" + format_ms(summary.hard_cap_ms);
  frame_line += " over_budget=" + std::to_string(summary.over_budget);
  frame_line += " over_hard_cap=" + std::to_string(summary.over_hard_cap);
  lines.push_back(std::move(frame_line));

  for (const StageSummary& stage : summary.stages) {
    std::string line = "PERF_STAGE";
    line += " stage=" + std::string(frame_stage_name(stage.stage));
    line += " samples=" + std::to_string(stage.timing.count);
    line += " mean_ms=" + format_ms(stage.timing.mean_ms);
    line += " min_ms=" + format_ms(stage.timing.min_ms);
    line += " p50_ms=" + format_ms(stage.timing.p50_ms);
    line += " p95_ms=" + format_ms(stage.timing.p95_ms);
    line += " p99_ms=" + format_ms(stage.timing.p99_ms);
    line += " max_ms=" + format_ms(stage.timing.max_ms);
    line += " total_ms=" + format_ms(nanos_to_ms(stage.total_nanos));
    line += " target_ms=" + format_ms(stage.target_ms);
    line += " cap_ms=" + format_ms(stage.hard_cap_ms);
    line += " over_target=" + std::to_string(stage.over_target);
    line += " over_cap=" + std::to_string(stage.over_cap);
    lines.push_back(std::move(line));
  }

  const DrawSummary draws = draw_summary();
  std::string draw_line = "PERF_DRAW_SUMMARY";
  draw_line += " frames=" + std::to_string(draws.frames);
  draw_line += " draw_calls_total=" + std::to_string(draws.total.draw_calls);
  draw_line += " draw_calls_mean=" + format_fixed(draws.draw_calls_mean, 3);
  draw_line += " draw_calls_max=" + std::to_string(draws.draw_calls_max);
  draw_line += " tris_total=" + std::to_string(draws.total.triangles);
  draw_line += " tris_mean=" + format_fixed(draws.triangles_mean, 3);
  draw_line += " tris_max=" + std::to_string(draws.triangles_max);
  draw_line += " verts_total=" + std::to_string(draws.total.vertices);
  draw_line += " tex_binds_total=" + std::to_string(draws.total.texture_binds);
  draw_line += " tex_binds_mean=" +
               format_fixed(draws.frames > 0
                                ? static_cast<double>(draws.total.texture_binds) /
                                      static_cast<double>(draws.frames)
                                : 0.0,
                            3);
  draw_line +=
      " tex_switches_total=" + std::to_string(draws.total.texture_switches);
  draw_line += " tex_switches_mean=" + format_fixed(draws.texture_switches_mean, 3);
  draw_line += " tex_switches_max=" + std::to_string(draws.texture_switches_max);
  draw_line += " pipe_switches_total=" +
               std::to_string(draws.total.pipeline_switches);
  draw_line += " rt_switches_total=" +
               std::to_string(draws.total.render_target_switches);
  draw_line += " draw_target=" + std::to_string(profile_->draw_calls_target);
  draw_line += " draw_cap=" + std::to_string(profile_->draw_calls_hard_cap);
  draw_line +=
      " tex_switch_target=" + std::to_string(profile_->texture_switches_target);
  draw_line +=
      " tex_switch_cap=" + std::to_string(profile_->texture_switches_hard_cap);
  draw_line +=
      " over_draw_target=" + std::to_string(draws.over_draw_target);
  draw_line += " over_draw_cap=" + std::to_string(draws.over_draw_cap);
  draw_line += " over_tex_switch_target=" +
               std::to_string(draws.over_texture_switch_target);
  draw_line += " over_tex_switch_cap=" +
               std::to_string(draws.over_texture_switch_cap);
  lines.push_back(std::move(draw_line));
  return lines;
}

void FrameProfiler::reset() {
  samples_.clear();
  current_ = FrameSample{};
  in_frame_ = false;
  next_frame_index_ = 1;
}

// ---- Process memory -------------------------------------------------------

ProcessMemoryInfo query_process_memory() {
  ProcessMemoryInfo info;
#if DG_PLATFORM_WINDOWS
  PROCESS_MEMORY_COUNTERS_EX counters{};
  counters.cb = sizeof(counters);
  if (GetProcessMemoryInfo(GetCurrentProcess(),
                           reinterpret_cast<PROCESS_MEMORY_COUNTERS*>(&counters),
                           sizeof(counters)) != 0) {
    info.available = true;
    info.rss_bytes = static_cast<std::uint64_t>(counters.WorkingSetSize);
    info.peak_rss_bytes = static_cast<std::uint64_t>(counters.PeakWorkingSetSize);
  }
#elif DG_PLATFORM_LINUX
  std::FILE* file = std::fopen("/proc/self/status", "rb");
  if (file != nullptr) {
    char line[256];
    bool have_rss = false;
    bool have_peak = false;
    while (std::fgets(line, sizeof(line), file) != nullptr) {
      unsigned long long kb = 0;
      if (std::sscanf(line, "VmRSS: %llu kB", &kb) == 1) {
        info.rss_bytes = static_cast<std::uint64_t>(kb) * 1024ull;
        have_rss = true;
      } else if (std::sscanf(line, "VmHWM: %llu kB", &kb) == 1) {
        info.peak_rss_bytes = static_cast<std::uint64_t>(kb) * 1024ull;
        have_peak = true;
      }
    }
    std::fclose(file);
    info.available = have_rss || have_peak;
  }
#endif
  return info;
}

// ---- MemoryAccountant -----------------------------------------------------

MemoryAccountant::MemoryAccountant(dg::core::Telemetry& telemetry,
                                   const BudgetProfile* profile)
    : telemetry_(&telemetry),
      profile_(profile != nullptr ? profile : &base_ps4_budget_profile()) {}

void MemoryAccountant::set(MemoryCategory category, std::uint64_t bytes) {
  if (telemetry_ != nullptr) {
    telemetry_->set_memory_usage(category, bytes);
  }
}

void MemoryAccountant::add(MemoryCategory category, std::int64_t delta_bytes) {
  if (telemetry_ != nullptr) {
    telemetry_->add_memory_usage(category, delta_bytes);
  }
}

MemorySummary MemoryAccountant::summary() const {
  MemorySummary out;
  out.profile = profile_->name;
  const dg::core::MemorySnapshot snapshot =
      telemetry_ != nullptr ? telemetry_->memory_snapshot()
                            : dg::core::MemorySnapshot{};
  out.total_current_bytes = snapshot.total_current_bytes;
  out.total_peak_bytes = snapshot.total_peak_bytes;
  out.categories.reserve(snapshot.categories.size());
  std::uint64_t video_peak = 0;
  for (const dg::core::MemoryCategorySnapshot& entry : snapshot.categories) {
    MemoryBudgetStatus status;
    status.category = entry.category;
    status.current_bytes = entry.current_bytes;
    status.peak_bytes = entry.peak_bytes;
    const std::size_t index = static_cast<std::size_t>(entry.category);
    if (index < kMemoryCategoryCount) {
      status.target_bytes = profile_->category_target_bytes[index];
      status.hard_cap_bytes = profile_->category_hard_cap_bytes[index];
    }
    status.over_target =
        status.target_bytes > 0 && status.peak_bytes > status.target_bytes;
    status.over_cap =
        status.hard_cap_bytes > 0 && status.peak_bytes > status.hard_cap_bytes;
    if (status.category == MemoryCategory::Video) {
      video_peak = entry.peak_bytes;
    }
    if (status.over_target) {
      ++out.warnings;
    }
    if (status.over_cap) {
      ++out.failures;
    }
    out.categories.push_back(status);
  }
  out.video_active = video_active_ || video_peak > 0;
  if (out.video_active) {
    out.effective_total_target_bytes =
        profile_->total_target_video_active_bytes;
    out.effective_total_cap_bytes =
        profile_->total_hard_cap_video_active_bytes;
  } else {
    out.effective_total_target_bytes = profile_->total_target_no_video_bytes;
    out.effective_total_cap_bytes = profile_->total_hard_cap_no_video_bytes;
  }
  out.over_total_target = out.effective_total_target_bytes > 0 &&
                          out.total_peak_bytes > out.effective_total_target_bytes;
  out.over_total_cap = out.effective_total_cap_bytes > 0 &&
                       out.total_peak_bytes > out.effective_total_cap_bytes;
  if (out.over_total_target) {
    ++out.warnings;
  }
  if (out.over_total_cap) {
    ++out.failures;
  }
  out.process = query_process_memory();
  return out;
}

std::vector<std::string> MemoryAccountant::format_lines() const {
  std::vector<std::string> lines;
  const MemorySummary summary = this->summary();
  for (const MemoryBudgetStatus& status : summary.categories) {
    std::string line = "PERF_MEMORY";
    line += " category=" + std::string(dg::core::memory_category_name(status.category));
    line += " current_bytes=" + std::to_string(status.current_bytes);
    line += " peak_bytes=" + std::to_string(status.peak_bytes);
    line += " target_bytes=" + std::to_string(status.target_bytes);
    line += " cap_bytes=" + std::to_string(status.hard_cap_bytes);
    line += " over_target=" + std::to_string(status.over_target ? 1 : 0);
    line += " over_cap=" + std::to_string(status.over_cap ? 1 : 0);
    lines.push_back(std::move(line));
  }
  std::string total = "PERF_MEMORY_TOTAL";
  total += " profile=" + sanitize_token(summary.profile);
  total += " current_bytes=" + std::to_string(summary.total_current_bytes);
  total += " peak_bytes=" + std::to_string(summary.total_peak_bytes);
  total += " target_bytes=" + std::to_string(summary.effective_total_target_bytes);
  total += " cap_bytes=" + std::to_string(summary.effective_total_cap_bytes);
  total += " video_active=" + std::to_string(summary.video_active ? 1 : 0);
  total += " over_target=" + std::to_string(summary.over_total_target ? 1 : 0);
  total += " over_cap=" + std::to_string(summary.over_total_cap ? 1 : 0);
  total += " process_rss_bytes=" + std::to_string(summary.process.rss_bytes);
  total += " process_rss_peak_bytes=" +
           std::to_string(summary.process.peak_rss_bytes);
  total += " process_rss_available=" +
           std::to_string(summary.process.available ? 1 : 0);
  lines.push_back(std::move(total));
  return lines;
}

std::vector<dg::core::TelemetryEntry> MemoryAccountant::log_snapshot() {
  std::vector<dg::core::TelemetryEntry> emitted;
  if (telemetry_ == nullptr) {
    return emitted;
  }
  for (dg::core::TelemetryEntry& entry : telemetry_->log_memory_snapshot()) {
    emitted.push_back(std::move(entry));
  }
  const MemorySummary summary = this->summary();
  const dg::core::LogLevel level =
      summary.failures > 0 ? dg::core::LogLevel::Warn
                           : dg::core::LogLevel::Info;
  for (const std::string& line : format_lines()) {
    emitted.push_back(telemetry_->log(level, "perf", line));
  }
  return emitted;
}

// ---- ResourceLedger -------------------------------------------------------

const char* resource_kind_name(ResourceKind kind) noexcept {
  switch (kind) {
    case ResourceKind::Texture:
      return "texture";
    case ResourceKind::Mesh:
      return "mesh";
    case ResourceKind::AudioClip:
      return "audio_clip";
    case ResourceKind::AudioStream:
      return "audio_stream";
    case ResourceKind::VideoSurface:
      return "video_surface";
    case ResourceKind::FontAtlas:
      return "font_atlas";
    case ResourceKind::Data:
      return "data";
    case ResourceKind::Shader:
      return "shader";
    case ResourceKind::RenderTarget:
      return "render_target";
    case ResourceKind::Other:
      return "other";
    case ResourceKind::Count:
      break;
  }
  return "unknown";
}

MemoryCategory resource_memory_category(ResourceKind kind) noexcept {
  switch (kind) {
    case ResourceKind::Texture:
    case ResourceKind::FontAtlas:
      return MemoryCategory::Textures;
    case ResourceKind::Mesh:
      return MemoryCategory::Geometry;
    case ResourceKind::AudioClip:
    case ResourceKind::AudioStream:
      return MemoryCategory::Audio;
    case ResourceKind::VideoSurface:
      return MemoryCategory::Video;
    case ResourceKind::Data:
      return MemoryCategory::Gameplay;
    case ResourceKind::Shader:
      return MemoryCategory::GpuDriver;
    case ResourceKind::RenderTarget:
      return MemoryCategory::RenderTargets;
    case ResourceKind::Other:
    case ResourceKind::Count:
      break;
  }
  return MemoryCategory::Runtime;
}

void ResourceLedger::set(ResourceKind kind, std::string_view tag,
                         std::uint64_t bytes) {
  const std::string key(tag);
  for (auto it = entries_.begin(); it != entries_.end(); ++it) {
    if (it->kind == kind && it->tag == key) {
      if (bytes == 0) {
        entries_.erase(it);
      } else {
        it->bytes = bytes;
      }
      return;
    }
  }
  if (bytes > 0) {
    entries_.push_back(Entry{kind, key, bytes});
  }
}

void ResourceLedger::clear() { entries_.clear(); }

std::uint64_t ResourceLedger::total_bytes() const noexcept {
  std::uint64_t total = 0;
  for (const Entry& entry : entries_) {
    total += entry.bytes;
  }
  return total;
}

std::vector<ResourceLedger::Total> ResourceLedger::totals() const {
  std::vector<Total> out;
  for (std::size_t i = 0; i < kResourceKindCount; ++i) {
    Total total;
    total.kind = static_cast<ResourceKind>(i);
    out.push_back(total);
  }
  for (const Entry& entry : entries_) {
    const std::size_t index = static_cast<std::size_t>(entry.kind);
    if (index < out.size()) {
      out[index].items += 1;
      out[index].bytes += entry.bytes;
    }
  }
  return out;
}

std::vector<std::string> ResourceLedger::format_lines(
    const BudgetProfile& profile) const {
  std::vector<std::string> lines;
  for (const Total& total : totals()) {
    if (total.items == 0 && total.bytes == 0) {
      continue;
    }
    const MemoryCategory category = resource_memory_category(total.kind);
    const std::size_t index = static_cast<std::size_t>(category);
    const std::uint64_t target =
        index < kMemoryCategoryCount ? profile.category_target_bytes[index] : 0;
    const std::uint64_t cap =
        index < kMemoryCategoryCount ? profile.category_hard_cap_bytes[index] : 0;
    std::string line = "PERF_RESOURCE";
    line += " kind=" + std::string(resource_kind_name(total.kind));
    line += " items=" + std::to_string(total.items);
    line += " bytes=" + std::to_string(total.bytes);
    line += " target_bytes=" + std::to_string(target);
    line += " cap_bytes=" + std::to_string(cap);
    line += " over_target=" + std::to_string(
        target > 0 && total.bytes > target ? 1 : 0);
    line += " over_cap=" + std::to_string(cap > 0 && total.bytes > cap ? 1 : 0);
    lines.push_back(std::move(line));
  }
  return lines;
}

// ---- LoadProfiler ---------------------------------------------------------

LoadProfiler::LoadProfiler(Clock clock) : clock_(std::move(clock)) {
  if (!clock_) {
    clock_ = []() { return dg::platform::monotonicNanos(); };
  }
}

void LoadProfiler::record(std::string_view name, std::string_view kind,
                          std::uint64_t bytes, std::uint64_t nanos,
                          double target_ms, double hard_cap_ms) {
  Sample sample;
  sample.name = sanitize_token(name);
  sample.kind = sanitize_token(kind);
  sample.bytes = bytes;
  sample.nanos = nanos;
  sample.target_ms = target_ms;
  sample.hard_cap_ms = hard_cap_ms;
  const double ms = nanos_to_ms(nanos);
  sample.over_target = target_ms > 0.0 && ms > target_ms;
  sample.over_cap = hard_cap_ms > 0.0 && ms > hard_cap_ms;
  samples_.push_back(std::move(sample));
}

LoadProfiler::Scope LoadProfiler::time(std::string_view name,
                                       std::string_view kind,
                                       std::uint64_t bytes, double target_ms,
                                       double hard_cap_ms) {
  return Scope(this, sanitize_token(name), sanitize_token(kind), bytes,
               target_ms, hard_cap_ms);
}

LoadProfiler::Scope::Scope(LoadProfiler* profiler, std::string name,
                           std::string kind, std::uint64_t bytes,
                           double target_ms, double hard_cap_ms)
    : profiler_(profiler),
      name_(std::move(name)),
      kind_(std::move(kind)),
      bytes_(bytes),
      target_ms_(target_ms),
      hard_cap_ms_(hard_cap_ms) {
  if (profiler_ != nullptr) {
    start_nanos_ = profiler_->clock_();
  }
}

LoadProfiler::Scope::~Scope() { (void)finish(); }

LoadProfiler::Scope::Scope(Scope&& other) noexcept
    : profiler_(other.profiler_),
      name_(std::move(other.name_)),
      kind_(std::move(other.kind_)),
      bytes_(other.bytes_),
      start_nanos_(other.start_nanos_),
      target_ms_(other.target_ms_),
      hard_cap_ms_(other.hard_cap_ms_),
      finished_(other.finished_),
      recorded_(std::move(other.recorded_)) {
  other.profiler_ = nullptr;
  other.finished_ = true;
}

LoadProfiler::Scope& LoadProfiler::Scope::operator=(Scope&& other) noexcept {
  if (this != &other) {
    (void)finish();
    profiler_ = other.profiler_;
    name_ = std::move(other.name_);
    kind_ = std::move(other.kind_);
    bytes_ = other.bytes_;
    start_nanos_ = other.start_nanos_;
    target_ms_ = other.target_ms_;
    hard_cap_ms_ = other.hard_cap_ms_;
    finished_ = other.finished_;
    recorded_ = std::move(other.recorded_);
    other.profiler_ = nullptr;
    other.finished_ = true;
  }
  return *this;
}

const LoadProfiler::Sample& LoadProfiler::Scope::finish() noexcept {
  if (!finished_) {
    finished_ = true;
    if (profiler_ != nullptr) {
      const std::uint64_t now = profiler_->clock_();
      const std::uint64_t elapsed =
          now >= start_nanos_ ? now - start_nanos_ : 0;
      profiler_->record(name_, kind_, bytes_, elapsed, target_ms_, hard_cap_ms_);
      if (!profiler_->samples_.empty()) {
        recorded_ = profiler_->samples_.back();
      }
    }
  }
  return recorded_;
}

LoadProfiler::Summary LoadProfiler::summary_for_kind(
    std::string_view kind) const {
  Summary out;
  out.kind = std::string(kind);
  std::vector<std::uint64_t> values;
  double throughput_sum = 0.0;
  std::uint64_t throughput_count = 0;
  for (const Sample& sample : samples_) {
    if (!kind.empty() && kind != "all" && sample.kind != kind) {
      continue;
    }
    ++out.events;
    out.bytes += sample.bytes;
    out.total_nanos += sample.nanos;
    values.push_back(sample.nanos);
    if (sample.target_ms > 0.0 || sample.hard_cap_ms > 0.0) {
      ++out.budgeted_events;
    }
    if (sample.over_target) {
      ++out.over_target;
    }
    if (sample.over_cap) {
      ++out.over_cap;
    }
    if (sample.bytes > 0 && sample.nanos > 0) {
      const double seconds = static_cast<double>(sample.nanos) / 1.0e9;
      throughput_sum +=
          (static_cast<double>(sample.bytes) / (1024.0 * 1024.0)) / seconds;
      ++throughput_count;
    }
  }
  out.timing = summarize_timing_nanos(values);
  if (throughput_count > 0) {
    out.mean_mib_per_s = throughput_sum / static_cast<double>(throughput_count);
  }
  if (out.total_nanos > 0 && out.bytes > 0) {
    const double seconds = static_cast<double>(out.total_nanos) / 1.0e9;
    out.aggregate_mib_per_s =
        (static_cast<double>(out.bytes) / (1024.0 * 1024.0)) / seconds;
  }
  return out;
}

LoadProfiler::Summary LoadProfiler::summary() const {
  return summary_for_kind("all");
}

std::vector<std::string> LoadProfiler::kinds() const {
  std::vector<std::string> out;
  for (const Sample& sample : samples_) {
    if (std::find(out.begin(), out.end(), sample.kind) == out.end()) {
      out.push_back(sample.kind);
    }
  }
  return out;
}

std::string LoadProfiler::format_line(const Sample& sample) {
  const double ms = nanos_to_ms(sample.nanos);
  double mib_per_s = 0.0;
  if (sample.bytes > 0 && sample.nanos > 0) {
    const double seconds = static_cast<double>(sample.nanos) / 1.0e9;
    mib_per_s = (static_cast<double>(sample.bytes) / (1024.0 * 1024.0)) / seconds;
  }
  std::string line = "PERF_LOAD";
  line += " name=" + sample.name;
  line += " kind=" + sample.kind;
  line += " bytes=" + std::to_string(sample.bytes);
  line += " ms=" + format_ms(ms);
  line += " mib_per_s=" + format_fixed(mib_per_s, 3);
  line += " target_ms=" + format_ms(sample.target_ms);
  line += " cap_ms=" + format_ms(sample.hard_cap_ms);
  line += " over_target=" + std::to_string(sample.over_target ? 1 : 0);
  line += " over_cap=" + std::to_string(sample.over_cap ? 1 : 0);
  return line;
}

std::string LoadProfiler::format_summary_line(const Summary& summary) {
  std::string line = "PERF_LOAD_SUMMARY";
  line += " kind=" + summary.kind;
  line += " events=" + std::to_string(summary.events);
  line += " bytes=" + std::to_string(summary.bytes);
  line += " total_ms=" + format_ms(nanos_to_ms(summary.total_nanos));
  line += " mean_ms=" + format_ms(summary.timing.mean_ms);
  line += " p50_ms=" + format_ms(summary.timing.p50_ms);
  line += " p95_ms=" + format_ms(summary.timing.p95_ms);
  line += " p99_ms=" + format_ms(summary.timing.p99_ms);
  line += " max_ms=" + format_ms(summary.timing.max_ms);
  line += " mean_mib_per_s=" + format_fixed(summary.mean_mib_per_s, 3);
  line += " aggregate_mib_per_s=" +
          format_fixed(summary.aggregate_mib_per_s, 3);
  line += " budgeted_events=" + std::to_string(summary.budgeted_events);
  line += " over_target=" + std::to_string(summary.over_target);
  line += " over_cap=" + std::to_string(summary.over_cap);
  return line;
}

void LoadProfiler::clear() { samples_.clear(); }

// ---- PerfHarness ----------------------------------------------------------

PerfHarness::PerfHarness(dg::core::Telemetry& telemetry,
                         PerfHarnessConfig config)
    : telemetry_(&telemetry),
      config_(std::move(config)),
      profile_(base_ps4_budget_profile()),
      frames_(&profile_, config_.clock),
      loads_(config_.clock),
      memory_(*telemetry_, &profile_) {
  if (!config_.profile.empty() && config_.profile != profile_.name) {
    // Only the base PS4 8 GB profile is defined for wave 5; unknown profile
    // names fall back to it and the emitted PERF_SESSION records the real
    // profile name used.
    config_.profile = profile_.name;
  }
  config_.profile = profile_.name;
  if (config_.backend.empty()) {
    config_.backend = "-";
  }
  if (config_.target.empty()) {
    config_.target = "host";
  }
  if (config_.workload.empty()) {
    config_.workload = "unspecified";
  }
}

void PerfHarness::emit_perf(dg::core::LogLevel level,
                            const std::string& message) {
  if (telemetry_ != nullptr) {
    (void)telemetry_->log(level, "perf", message);
  }
}

void PerfHarness::emit_begin() {
  began_ = true;
  std::string line = "PERF_SESSION";
  line += " schema=dg.perf.session/1";
  line += " workload=" + sanitize_token(config_.workload);
  line += " target=" + sanitize_token(config_.target);
  line += " backend=" + sanitize_token(config_.backend);
  line += " width=" + std::to_string(config_.width);
  line += " height=" + std::to_string(config_.height);
  line += " profile=" + sanitize_token(profile_.name);
  line += " console_memory_total_bytes=" +
          std::to_string(profile_.console_memory_total_bytes);
  line += " game_pool_bytes=" + std::to_string(profile_.game_pool_bytes);
  line += " frame_budget_ms=" + format_ms(profile_.frame_budget_ms);
  line += " frame_hard_cap_ms=" + format_ms(profile_.frame_hard_cap_ms);
  emit_perf(dg::core::LogLevel::Info, line);
}

void PerfHarness::end_frame() {
  if (!frames_.in_frame()) {
    return;
  }
  frames_.end_frame();
  if (frames_.samples().empty()) {
    return;
  }
  const FrameSample& sample = frames_.samples().back();
  if (config_.record_telemetry_frames && telemetry_ != nullptr) {
    telemetry_->record_frame(sample.total_nanos);
  }
  if (config_.emit_frames) {
    emit_perf(sample.over_target ? dg::core::LogLevel::Warn
                                 : dg::core::LogLevel::Info,
              FrameProfiler::format_frame_line(sample, profile_));
  }
}

void PerfHarness::record_frame_nanos(std::uint64_t total_nanos) {
  if (frames_.in_frame()) {
    return;
  }
  frames_.begin_frame();
  frames_.end_frame_with_total(total_nanos);
  if (frames_.samples().empty()) {
    return;
  }
  const FrameSample& sample = frames_.samples().back();
  if (config_.record_telemetry_frames && telemetry_ != nullptr) {
    telemetry_->record_frame(sample.total_nanos);
  }
  if (config_.emit_frames) {
    emit_perf(sample.over_target ? dg::core::LogLevel::Warn
                                 : dg::core::LogLevel::Info,
              FrameProfiler::format_frame_line(sample, profile_));
  }
}

void PerfHarness::emit_load(const LoadProfiler::Sample& sample) {
  emit_perf(sample.over_target ? dg::core::LogLevel::Warn
                               : dg::core::LogLevel::Info,
            LoadProfiler::format_line(sample));
}

void PerfHarness::record_load(std::string_view name, std::string_view kind,
                              std::uint64_t bytes, std::uint64_t nanos,
                              double target_ms, double hard_cap_ms) {
  loads_.record(name, kind, bytes, nanos, target_ms, hard_cap_ms);
  if (!loads_.samples().empty()) {
    emit_load(loads_.samples().back());
  }
}

std::string PerfHarness::format_budget_line() const {
  const FrameSummary frame_summary = frames_.frame_summary();
  std::uint64_t stage_over_target = 0;
  std::uint64_t stage_over_cap = 0;
  for (const StageSummary& stage : frame_summary.stages) {
    stage_over_target += stage.over_target;
    stage_over_cap += stage.over_cap;
  }
  const DrawSummary draw_summary = frames_.draw_summary();
  const MemorySummary memory_summary = memory_.summary();
  const LoadProfiler::Summary load_summary = loads_.summary();

  const std::uint64_t warnings =
      frame_summary.over_budget + stage_over_target +
      draw_summary.over_draw_target +
      draw_summary.over_texture_switch_target + memory_summary.warnings +
      load_summary.over_target;
  const std::uint64_t failures =
      frame_summary.over_hard_cap + stage_over_cap + draw_summary.over_draw_cap +
      draw_summary.over_texture_switch_cap + memory_summary.failures +
      load_summary.over_cap;

  std::string line = "PERF_BUDGET";
  line += " profile=" + sanitize_token(profile_.name);
  line += " frames=" + std::to_string(frame_summary.frames);
  line += " ok=" + std::to_string(failures == 0 ? 1 : 0);
  line += " warnings=" + std::to_string(warnings);
  line += " failures=" + std::to_string(failures);
  line += " frame_over_budget=" + std::to_string(frame_summary.over_budget);
  line += " frame_over_hard_cap=" + std::to_string(frame_summary.over_hard_cap);
  line += " stage_over_target=" + std::to_string(stage_over_target);
  line += " stage_over_cap=" + std::to_string(stage_over_cap);
  line += " draw_over_target=" + std::to_string(draw_summary.over_draw_target);
  line += " draw_over_cap=" + std::to_string(draw_summary.over_draw_cap);
  line += " tex_switch_over_target=" +
          std::to_string(draw_summary.over_texture_switch_target);
  line += " tex_switch_over_cap=" +
          std::to_string(draw_summary.over_texture_switch_cap);
  line += " mem_over_target=" + std::to_string(memory_summary.warnings);
  line += " mem_over_cap=" + std::to_string(memory_summary.failures);
  line += " load_over_target=" + std::to_string(load_summary.over_target);
  line += " load_over_cap=" + std::to_string(load_summary.over_cap);
  line += " process_rss_peak_bytes=" +
          std::to_string(memory_summary.process.peak_rss_bytes);
  line += " process_rss_available=" +
          std::to_string(memory_summary.process.available ? 1 : 0);
  return line;
}

void PerfHarness::emit_summary() {
  std::vector<std::string> lines = frames_.format_summary_lines();
  for (const std::string& line : resources_.format_lines(profile_)) {
    lines.push_back(line);
  }
  for (const std::string& line : memory_.format_lines()) {
    lines.push_back(line);
  }
  const LoadProfiler::Summary all_summary = loads_.summary();
  lines.push_back(LoadProfiler::format_summary_line(all_summary));
  for (const std::string& kind : loads_.kinds()) {
    lines.push_back(
        LoadProfiler::format_summary_line(loads_.summary_for_kind(kind)));
  }
  for (const std::string& line : lines) {
    emit_perf(dg::core::LogLevel::Info, line);
  }
  const std::string budget = format_budget_line();
  const bool ok = budget.find(" ok=1 ") != std::string::npos;
  emit_perf(ok ? dg::core::LogLevel::Info : dg::core::LogLevel::Warn, budget);
}

}  // namespace dg::perf
