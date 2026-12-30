// Performance telemetry harness for Drunken Goddess Reflux (task p81).
//
// Builds on the s07/s13 runtime telemetry module (dg::core::Telemetry) and
// adds the counters required by docs/ps4/runtime_constraints.md that were
// listed as missing in docs/architecture/telemetry.md section 7:
//   * frame-time breakdown by stage (input / update / ui / render record /
//     present / audio / streaming) with percentile summaries and stage budgets;
//   * draw-call counters (draws, triangles, vertices, texture binds/switches,
//     pipeline switches, render-target switches) with budget checks;
//   * memory accounting by runtime category against the base-PS4 8 GB budget
//     (5.0 GiB game pool, docs/ps4/runtime_constraints.md sections 3-4) plus a
//     resource ledger (textures / meshes / audio / video / fonts / data);
//   * load and stream timings (bytes, milliseconds, MiB/s, budget flags);
//   * structured `perf:` telemetry records consumable by
//     tools/ps4/perf/perf_report.py and the device log pipeline.
//
// All OS calls go through dg_platform; on the PS4 target the module compiles
// against OpenOrbis/musl without host-only APIs (process RSS sampling falls
// back to available=false).
//
// Telemetry record grammar (category `perf`, one line per record, space
// separated key=value fields, fixed 3-decimal millisecond values):
//   PERF_SESSION schema=dg.perf.session/1 workload=<token> target=<token>
//       backend=<token> width=<n> height=<n> profile=<name>
//       console_memory_total_bytes=<n> game_pool_bytes=<n>
//       frame_budget_ms=<m> frame_hard_cap_ms=<m>
//   PERF_FRAME frame=<n> total_ms=<m> input_ms=<m> update_ms=<m> ui_ms=<m>
//       render_ms=<m> present_ms=<m> audio_ms=<m> stream_ms=<m> draws=<n>
//       tris=<n> verts=<n> tex_binds=<n> tex_switches=<n> pipe_switches=<n>
//       rt_switches=<n> over_target=<0|1> over_cap=<0|1>
//   PERF_FRAME_SUMMARY frames=<n> mean_ms=<m> min_ms=<m> p50_ms=<m>
//       p95_ms=<m> p99_ms=<m> max_ms=<m> fps=<f> budget_ms=<m>
//       hard_cap_ms=<m> over_budget=<n> over_hard_cap=<n>
//   PERF_STAGE stage=<name> samples=<n> mean_ms=<m> min_ms=<m> p50_ms=<m>
//       p95_ms=<m> p99_ms=<m> max_ms=<m> total_ms=<m> target_ms=<m>
//       cap_ms=<m> over_target=<n> over_cap=<n>
//   PERF_DRAW_SUMMARY frames=<n> draw_calls_total=<n> draw_calls_mean=<f>
//       draw_calls_max=<n> tris_total=<n> tris_mean=<f> tris_max=<n>
//       verts_total=<n> tex_binds_total=<n> tex_binds_mean=<f>
//       tex_switches_total=<n> tex_switches_mean=<f> tex_switches_max=<n>
//       pipe_switches_total=<n> rt_switches_total=<n>
//       draw_target=<n> draw_cap=<n> tex_switch_target=<n>
//       tex_switch_cap=<n> over_draw_target=<n> over_draw_cap=<n>
//       over_tex_switch_target=<n> over_tex_switch_cap=<n>
//   PERF_MEMORY category=<name> current_bytes=<n> peak_bytes=<n>
//       target_bytes=<n> cap_bytes=<n> over_target=<0|1> over_cap=<0|1>
//   PERF_MEMORY_TOTAL profile=<name> current_bytes=<n> peak_bytes=<n>
//       target_bytes=<n> cap_bytes=<n> video_active=<0|1> over_target=<0|1>
//       over_cap=<0|1> process_rss_bytes=<n> process_rss_peak_bytes=<n>
//       process_rss_available=<0|1>
//   PERF_RESOURCE kind=<kind> items=<n> bytes=<n> target_bytes=<n>
//       cap_bytes=<n> over_target=<0|1> over_cap=<0|1>
//   PERF_LOAD name=<token> kind=<kind> bytes=<n> ms=<m> mib_per_s=<f>
//       target_ms=<m> cap_ms=<m> over_target=<0|1> over_cap=<0|1>
//   PERF_LOAD_SUMMARY kind=<kind|all> events=<n> bytes=<n> total_ms=<m>
//       mean_ms=<m> p50_ms=<m> p95_ms=<m> p99_ms=<m> max_ms=<m>
//       mean_mib_per_s=<f> aggregate_mib_per_s=<f> over_target=<n>
//       over_cap=<n>
//   PERF_BUDGET profile=<name> frames=<n> ok=<0|1> warnings=<n> failures=<n>
//       frame_over_budget=<n> frame_over_hard_cap=<n> stage_over_target=<n>
//       stage_over_cap=<n> draw_over_target=<n> draw_over_cap=<n>
//       tex_switch_over_target=<n> tex_switch_over_cap=<n>
//       mem_over_target=<n> mem_over_cap=<n> load_over_target=<n>
//       load_over_cap=<n> process_rss_peak_bytes=<n>
//       process_rss_available=<0|1>
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <string>
#include <string_view>
#include <vector>

#include "core/telemetry.h"
#include "platform/timer.h"

namespace dg::perf {

inline constexpr std::uint64_t kMiB = 1024ull * 1024ull;
inline constexpr std::uint64_t kGiB = 1024ull * kMiB;
inline constexpr std::size_t kFrameStageCount = 7;
inline constexpr std::size_t kResourceKindCount = 10;

// ---- Budget profile -------------------------------------------------------

enum class FrameStage : std::uint8_t {
  Input = 0,
  Update,
  Ui,
  RenderRecord,
  Present,
  Audio,
  Streaming,
  Count,
};

const char* frame_stage_name(FrameStage stage) noexcept;
constexpr std::size_t frame_stage_index(FrameStage stage) noexcept {
  return static_cast<std::size_t>(stage);
}

struct StageBudget {
  // 0 target/cap means the stage has no separate budget line in
  // docs/ps4/runtime_constraints.md section 5.1 (it is reported only).
  double target_ms = 0.0;
  double hard_cap_ms = 0.0;
  bool budgeted() const noexcept { return hard_cap_ms > 0.0; }
};

struct BudgetProfile {
  std::string name = "base_ps4_8gb";
  std::string description;
  // Base PS4: 8 GB unified GDDR5, 5.0 GiB game allowance (verified public).
  std::uint64_t console_memory_total_bytes = 8ull * kGiB;
  std::uint64_t game_pool_bytes = 5ull * kGiB;
  // runtime_constraints.md section 5.1 / 4.1.
  double frame_budget_ms = 16.667;
  double frame_hard_cap_ms = 33.333;
  std::array<StageBudget, kFrameStageCount> stages{};
  std::array<std::uint64_t, dg::core::kMemoryCategoryCount>
      category_target_bytes{};
  std::array<std::uint64_t, dg::core::kMemoryCategoryCount>
      category_hard_cap_bytes{};
  std::uint64_t total_target_video_active_bytes = 0;
  std::uint64_t total_hard_cap_video_active_bytes = 0;
  std::uint64_t total_target_no_video_bytes = 0;
  std::uint64_t total_hard_cap_no_video_bytes = 0;
  std::uint64_t draw_calls_target = 400;
  std::uint64_t draw_calls_hard_cap = 1000;
  std::uint64_t texture_switches_target = 128;
  std::uint64_t texture_switches_hard_cap = 256;
  // Streaming/IO worker average target and spike hard cap (section 5.1).
  StageBudget streaming_read_budget{1.0, 3.0};
};

// Budget table from docs/ps4/runtime_constraints.md sections 3, 4.1, 5.1.
const BudgetProfile& base_ps4_budget_profile();

// ---- Timing summaries -----------------------------------------------------

struct TimingStats {
  std::uint64_t count = 0;
  double mean_ms = 0.0;
  double min_ms = 0.0;
  double p50_ms = 0.0;
  double p95_ms = 0.0;
  double p99_ms = 0.0;
  double max_ms = 0.0;
};

// Nearest-rank percentiles over the supplied nanosecond samples.
TimingStats summarize_timing_nanos(const std::vector<std::uint64_t>& samples);

// ---- Draw-call counters ---------------------------------------------------

struct DrawCounters {
  std::uint64_t draw_calls = 0;
  std::uint64_t triangles = 0;
  std::uint64_t vertices = 0;
  std::uint64_t texture_binds = 0;
  std::uint64_t texture_switches = 0;
  std::uint64_t pipeline_switches = 0;
  std::uint64_t render_target_switches = 0;

  DrawCounters& operator+=(const DrawCounters& other) noexcept;
};

DrawCounters operator+(DrawCounters lhs, const DrawCounters& rhs) noexcept;

// ---- Frame profiling ------------------------------------------------------

struct FrameSample {
  std::uint64_t index = 0;  // 1-based frame number
  std::uint64_t total_nanos = 0;
  std::array<std::uint64_t, kFrameStageCount> stage_nanos{};
  DrawCounters draws;
  bool over_target = false;
  bool over_cap = false;
};

struct StageSummary {
  FrameStage stage = FrameStage::Input;
  TimingStats timing;
  std::uint64_t total_nanos = 0;
  double target_ms = 0.0;
  double hard_cap_ms = 0.0;
  std::uint64_t over_target = 0;
  std::uint64_t over_cap = 0;
};

struct FrameSummary {
  std::uint64_t frames = 0;
  TimingStats total;
  double budget_ms = 16.667;
  double hard_cap_ms = 33.333;
  double fps = 0.0;
  std::uint64_t over_budget = 0;
  std::uint64_t over_hard_cap = 0;
  std::array<StageSummary, kFrameStageCount> stages{};
};

struct DrawSummary {
  std::uint64_t frames = 0;
  DrawCounters total;
  double draw_calls_mean = 0.0;
  std::uint64_t draw_calls_max = 0;
  double triangles_mean = 0.0;
  std::uint64_t triangles_max = 0;
  double texture_switches_mean = 0.0;
  std::uint64_t texture_switches_max = 0;
  std::uint64_t over_draw_target = 0;
  std::uint64_t over_draw_cap = 0;
  std::uint64_t over_texture_switch_target = 0;
  std::uint64_t over_texture_switch_cap = 0;
};

class FrameProfiler {
 public:
  using Clock = std::function<std::uint64_t()>;

  // profile == nullptr selects base_ps4_budget_profile() (static storage).
  explicit FrameProfiler(const BudgetProfile* profile = nullptr,
                         Clock clock = {});

  const BudgetProfile& profile() const noexcept { return *profile_; }

  // Starts a new frame. Fails silently (ignores) if a frame is already open.
  void begin_frame();
  void add_stage(FrameStage stage, std::uint64_t nanos);
  // Ends the open frame and records its total wall duration from clock().
  void end_frame();
  // Ends the open frame with an externally measured total duration.
  void end_frame_with_total(std::uint64_t total_nanos);

  // RAII helper adding elapsed nanos to the stage on scope exit.
  class StageScope {
   public:
    StageScope(FrameProfiler* profiler, FrameStage stage);
    ~StageScope();
    StageScope(const StageScope&) = delete;
    StageScope& operator=(const StageScope&) = delete;
    StageScope(StageScope&& other) noexcept;
    StageScope& operator=(StageScope&& other) noexcept;
    void finish() noexcept;

   private:
    FrameProfiler* profiler_ = nullptr;
    FrameStage stage_ = FrameStage::Input;
    std::uint64_t start_nanos_ = 0;
  };
  StageScope time_stage(FrameStage stage);

  DrawCounters& current_draws() noexcept { return current_.draws; }
  void set_current_draws(const DrawCounters& draws) noexcept {
    current_.draws = draws;
  }
  void add_draws(const DrawCounters& delta) noexcept;

  bool in_frame() const noexcept { return in_frame_; }
  std::size_t frame_count() const noexcept { return samples_.size(); }
  const std::vector<FrameSample>& samples() const noexcept { return samples_; }

  FrameSummary frame_summary() const;
  StageSummary stage_summary(FrameStage stage) const;
  DrawSummary draw_summary() const;

  // PERF_FRAME message (without timestamp/category prefix).
  static std::string format_frame_line(const FrameSample& sample,
                                       const BudgetProfile& profile);
  // PERF_FRAME_SUMMARY, seven PERF_STAGE lines and PERF_DRAW_SUMMARY.
  std::vector<std::string> format_summary_lines() const;

  void reset();

 private:
  const BudgetProfile* profile_ = nullptr;
  Clock clock_;
  bool in_frame_ = false;
  std::uint64_t frame_start_nanos_ = 0;
  FrameSample current_{};
  std::uint64_t next_frame_index_ = 1;
  std::vector<FrameSample> samples_;
};

// ---- Memory accounting ----------------------------------------------------

struct MemoryBudgetStatus {
  dg::core::MemoryCategory category = dg::core::MemoryCategory::Executable;
  std::uint64_t current_bytes = 0;
  std::uint64_t peak_bytes = 0;
  std::uint64_t target_bytes = 0;
  std::uint64_t hard_cap_bytes = 0;
  bool over_target = false;
  bool over_cap = false;
};

struct ProcessMemoryInfo {
  bool available = false;
  std::uint64_t rss_bytes = 0;       // current resident set (host only)
  std::uint64_t peak_rss_bytes = 0;  // high-water mark (host only)
};

// Samples the current process working set on Windows (GetProcessMemoryInfo)
// and Linux (/proc/self/status). Returns available=false on PS4/unknown.
ProcessMemoryInfo query_process_memory();

struct MemorySummary {
  std::string profile;
  std::vector<MemoryBudgetStatus> categories;
  std::uint64_t total_current_bytes = 0;
  std::uint64_t total_peak_bytes = 0;
  bool video_active = false;
  std::uint64_t effective_total_target_bytes = 0;
  std::uint64_t effective_total_cap_bytes = 0;
  bool over_total_target = false;
  bool over_total_cap = false;
  std::uint64_t warnings = 0;
  std::uint64_t failures = 0;
  ProcessMemoryInfo process;
};

class MemoryAccountant {
 public:
  MemoryAccountant(dg::core::Telemetry& telemetry,
                   const BudgetProfile* profile = nullptr);

  const BudgetProfile& profile() const noexcept { return *profile_; }

  void set(dg::core::MemoryCategory category, std::uint64_t bytes);
  void add(dg::core::MemoryCategory category, std::int64_t delta_bytes);
  // Accounts a resource-category delta: positive grows current, negative
  // shrinks (clamped at zero by Telemetry).
  void set_video_active(bool active) noexcept { video_active_ = active; }
  bool video_active() const noexcept { return video_active_; }

  MemorySummary summary() const;
  // PERF_MEMORY lines (all categories) followed by PERF_MEMORY_TOTAL.
  std::vector<std::string> format_lines() const;
  // Emits MEMORY_TOTAL/MEMORY via Telemetry::log_memory_snapshot() and the
  // PERF_MEMORY*/PERF_BUDGET-compatible perf records via Telemetry::log().
  std::vector<dg::core::TelemetryEntry> log_snapshot();

 private:
  dg::core::Telemetry* telemetry_ = nullptr;
  const BudgetProfile* profile_ = nullptr;
  bool video_active_ = false;
};

// ---- Resource ledger ------------------------------------------------------

enum class ResourceKind : std::uint8_t {
  Texture = 0,
  Mesh,
  AudioClip,
  AudioStream,
  VideoSurface,
  FontAtlas,
  Data,
  Shader,
  RenderTarget,
  Other,
  Count,
};

const char* resource_kind_name(ResourceKind kind) noexcept;
dg::core::MemoryCategory resource_memory_category(ResourceKind kind) noexcept;

class ResourceLedger {
 public:
  struct Total {
    ResourceKind kind = ResourceKind::Texture;
    std::uint64_t items = 0;
    std::uint64_t bytes = 0;
  };

  // Replaces (or removes when bytes == 0) one tagged resource item.
  void set(ResourceKind kind, std::string_view tag, std::uint64_t bytes);
  void clear();
  std::uint64_t item_count() const noexcept { return entries_.size(); }
  std::uint64_t total_bytes() const noexcept;
  std::vector<Total> totals() const;
  // One PERF_RESOURCE line per non-empty kind, budget-checked against the
  // mapped memory category target/cap from the profile.
  std::vector<std::string> format_lines(const BudgetProfile& profile) const;

 private:
  struct Entry {
    ResourceKind kind = ResourceKind::Other;
    std::string tag;
    std::uint64_t bytes = 0;
  };
  std::vector<Entry> entries_;
};

// ---- Load / stream timings ------------------------------------------------

class LoadProfiler {
 public:
  using Clock = std::function<std::uint64_t()>;

  explicit LoadProfiler(Clock clock = {});

  struct Sample {
    std::string name;
    std::string kind;
    std::uint64_t bytes = 0;
    std::uint64_t nanos = 0;
    double target_ms = 0.0;
    double hard_cap_ms = 0.0;
    bool over_target = false;
    bool over_cap = false;
  };

  struct Summary {
    std::string kind;
    std::uint64_t events = 0;
    std::uint64_t bytes = 0;
    std::uint64_t total_nanos = 0;
    TimingStats timing;
    double mean_mib_per_s = 0.0;
    double aggregate_mib_per_s = 0.0;
    std::uint64_t budgeted_events = 0;
    std::uint64_t over_target = 0;
    std::uint64_t over_cap = 0;
  };

  void record(std::string_view name, std::string_view kind,
              std::uint64_t bytes, std::uint64_t nanos,
              double target_ms = 0.0, double hard_cap_ms = 0.0);

  class Scope {
   public:
    Scope(LoadProfiler* profiler, std::string name, std::string kind,
          std::uint64_t bytes, double target_ms, double hard_cap_ms);
    ~Scope();
    Scope(const Scope&) = delete;
    Scope& operator=(const Scope&) = delete;
    Scope(Scope&& other) noexcept;
    Scope& operator=(Scope&& other) noexcept;
    // Stops timing and records the sample; returns the recorded sample.
    const Sample& finish() noexcept;

   private:
    LoadProfiler* profiler_ = nullptr;
    std::string name_;
    std::string kind_;
    std::uint64_t bytes_ = 0;
    std::uint64_t start_nanos_ = 0;
    double target_ms_ = 0.0;
    double hard_cap_ms_ = 0.0;
    bool finished_ = false;
    Sample recorded_{};
  };
  Scope time(std::string_view name, std::string_view kind, std::uint64_t bytes,
             double target_ms = 0.0, double hard_cap_ms = 0.0);

  const std::vector<Sample>& samples() const noexcept { return samples_; }
  Summary summary() const;
  Summary summary_for_kind(std::string_view kind) const;
  // Distinct kinds in first-seen order.
  std::vector<std::string> kinds() const;

  static std::string format_line(const Sample& sample);
  static std::string format_summary_line(const Summary& summary);
  void clear();

 private:
  Clock clock_;
  std::vector<Sample> samples_;
};

// ---- Harness coordinator --------------------------------------------------

struct PerfHarnessConfig {
  std::string workload = "unspecified";
  std::string target = "host";  // "host" | "ps4-build-path"
  std::string backend = "-";
  // Only "base_ps4_8gb" is defined for wave 5; other values fall back to it
  // and the emitted PERF_SESSION records the profile actually used.
  std::string profile = "base_ps4_8gb";
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  bool emit_frames = true;
  bool record_telemetry_frames = true;
  std::function<std::uint64_t()> clock;
};

class PerfHarness {
 public:
  explicit PerfHarness(dg::core::Telemetry& telemetry,
                       PerfHarnessConfig config = {});

  const PerfHarnessConfig& config() const noexcept { return config_; }
  const BudgetProfile& profile() const noexcept { return profile_; }
  FrameProfiler& frames() noexcept { return frames_; }
  const FrameProfiler& frames() const noexcept { return frames_; }
  LoadProfiler& loads() noexcept { return loads_; }
  const LoadProfiler& loads() const noexcept { return loads_; }
  ResourceLedger& resources() noexcept { return resources_; }
  const ResourceLedger& resources() const noexcept { return resources_; }
  MemoryAccountant& memory() noexcept { return memory_; }
  const MemoryAccountant& memory() const noexcept { return memory_; }

  // Emits PERF_SESSION.
  void emit_begin();

  // Ends the open frame: fills total/over_target/over_cap, forwards the total
  // to Telemetry::record_frame(), emits PERF_FRAME when emit_frames is set.
  void end_frame();
  // Convenience for external frame loops: begin_frame + set explicit total +
  // end_frame_with_total semantics, emitting PERF_FRAME + Telemetry frame.
  void record_frame_nanos(std::uint64_t total_nanos);

  // Emits one PERF_LOAD line through Telemetry::log().
  void emit_load(const LoadProfiler::Sample& sample);
  // Records a load event and emits it immediately.
  void record_load(std::string_view name, std::string_view kind,
                   std::uint64_t bytes, std::uint64_t nanos,
                   double target_ms = 0.0, double hard_cap_ms = 0.0);

  // Emits all summary records: PERF_FRAME_SUMMARY, PERF_STAGE x7,
  // PERF_DRAW_SUMMARY, PERF_RESOURCE, PERF_MEMORY x11, PERF_MEMORY_TOTAL,
  // PERF_LOAD_SUMMARY (per kind + all) and PERF_BUDGET. Idempotent-safe to
  // call once at the end of a workload; does not clear samples.
  void emit_summary();

  // Builds the PERF_BUDGET summary message (also used by emit_summary()).
  std::string format_budget_line() const;

 private:
  void emit_perf(dg::core::LogLevel level, const std::string& message);

  dg::core::Telemetry* telemetry_ = nullptr;
  PerfHarnessConfig config_;
  BudgetProfile profile_;
  FrameProfiler frames_;
  LoadProfiler loads_;
  ResourceLedger resources_;
  MemoryAccountant memory_;
  bool began_ = false;
};

}  // namespace dg::perf
