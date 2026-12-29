// Runtime telemetry for Drunken Goddess Reflux (task s07).
//
// The module produces plain-text, line-oriented records compatible with the
// c12 device test workflow (docs/ps4/device_testing.md, section 5):
//   * every record is formatted with dg_core's format_log_record(), so it has
//     the same "<UTC> [LEVEL] category: message" syntax as all other logs;
//   * telemetry records use category "telemetry" ("crash" for fatal marks);
//   * each record is exactly one ASCII/UTF-8 line terminated by '\n' (embedded
//     CR/LF/control bytes in messages are escaped), so a raw TCP capture with
//     scripts/ps4/device/ps4_log_capture.py reports newline_count == line count;
//   * the stream can be captured from GoldHEN Klog via the stderr echo sink or
//     read from the crash-safe append-only telemetry log file.
//
// Structured messages are space-separated key=value fields:
//   MILESTONE name=<name> seq=<n> t_ms=<n> delta_ms=<n> frames=<n>
//       mem_total_bytes=<n> over_budget=<0|1>
//   FRAME_STATS frames=<n> window=<n> mean_ms=<m> min_ms=<m> p50_ms=<m>
//       p95_ms=<m> p99_ms=<m> max_ms=<m> fps=<f> over_budget=<n> budget_ms=<m>
//   MEMORY_TOTAL current_bytes=<n> peak_bytes=<n>
//   MEMORY category=<name> current_bytes=<n> peak_bytes=<n>
//   FATAL message=<escaped text>
//
// All times are UTC wall-clock timestamps (for correlation with c12 capture
// logs) plus monotonic elapsed milliseconds relative to Telemetry creation.
#pragma once

#include <array>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <functional>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "core/log.h"
#include "platform/paths.h"
#include "platform/thread.h"

namespace dg::core {

// ---- Startup milestones ---------------------------------------------------

// Startup phases from docs/ps4/runtime_constraints.md section 6.4. Future
// runtime stages call milestone() as each phase completes; the skeleton emits
// process_start, platform_ready and startup_complete around real steps.
enum class StartupMilestone : std::uint8_t {
  ProcessStart = 0,
  PlatformReady,
  PackageReady,
  TitleReady,
  InteractiveReady,
  StartupComplete,
  Count,
};

constexpr std::size_t kStartupMilestoneCount =
    static_cast<std::size_t>(StartupMilestone::Count);

// Stable lowercase ASCII names used in MILESTONE lines.
const char* startup_milestone_name(StartupMilestone milestone) noexcept;
std::optional<StartupMilestone> parse_startup_milestone(
    std::string_view name) noexcept;

// [ASSUMED] phase budgets from runtime_constraints.md section 6.4. For
// ProcessStart the budget is zero; for StartupComplete the hard cap applies to
// total elapsed time since Telemetry creation rather than the delta.
struct StartupMilestoneBudget {
  std::uint64_t target_ms = 0;
  std::uint64_t hard_cap_ms = 0;
};
StartupMilestoneBudget startup_milestone_budget(
    StartupMilestone milestone) noexcept;

// ---- Frame timing stats ---------------------------------------------------

struct FrameStatsSnapshot {
  std::uint64_t frames = 0;           // all recorded frames
  std::uint64_t total_nanos = 0;      // sum of all frame durations
  std::uint64_t min_nanos = 0;        // all-time minimum (0 when frames == 0)
  std::uint64_t max_nanos = 0;        // all-time maximum
  std::uint64_t p50_nanos = 0;        // nearest-rank over the sample window
  std::uint64_t p95_nanos = 0;
  std::uint64_t p99_nanos = 0;
  std::uint64_t window_samples = 0;   // retained samples used for percentiles
  std::uint64_t window_capacity = 0;  // configured sample window size
  std::uint64_t over_budget_frames = 0;  // duration > configured budget
  double mean_nanos = 0.0;
  double fps = 0.0;  // 1e9 / mean_nanos (0 when frames == 0)
};

// ---- Memory counters ------------------------------------------------------

// Categories match docs/ps4/runtime_constraints.md section 3. All counters
// are in bytes and track current usage plus the observed peak per category.
enum class MemoryCategory : std::uint8_t {
  Executable = 0,
  Runtime,
  GpuDriver,
  RenderTargets,
  Textures,
  Geometry,
  Audio,
  Video,
  Gameplay,
  Streaming,
  FileCache,
  Count,
};

constexpr std::size_t kMemoryCategoryCount =
    static_cast<std::size_t>(MemoryCategory::Count);

const char* memory_category_name(MemoryCategory category) noexcept;
std::optional<MemoryCategory> parse_memory_category(
    std::string_view name) noexcept;

struct MemoryCategorySnapshot {
  MemoryCategory category = MemoryCategory::Executable;
  std::uint64_t current_bytes = 0;
  std::uint64_t peak_bytes = 0;
};

struct MemorySnapshot {
  std::vector<MemoryCategorySnapshot> categories;  // enum order, all entries
  std::uint64_t total_current_bytes = 0;
  std::uint64_t total_peak_bytes = 0;  // sum of per-category peaks
};

// ---- Structured records and ring buffer -----------------------------------

struct TelemetryEntry {
  std::uint64_t sequence = 0;       // 1-based across all telemetry records
  std::uint64_t elapsed_nanos = 0;  // monotonic nanos since Telemetry start
  std::chrono::system_clock::time_point time{};
  LogLevel level = LogLevel::Info;
  std::string category;
  std::string message;
  std::string line;  // formatted record without trailing '\n'
};

// Fixed-capacity FIFO ring buffer of recent telemetry records. When full, the
// oldest entry is overwritten. Capacity 0 retains nothing and counts every
// push as overwritten.
class TelemetryRingBuffer {
 public:
  explicit TelemetryRingBuffer(std::size_t capacity = 256);

  void push(TelemetryEntry entry);
  // Oldest retained entry first, newest last.
  std::vector<TelemetryEntry> entries() const;
  std::size_t capacity() const noexcept { return capacity_; }
  std::size_t size() const noexcept { return storage_.size(); }
  std::uint64_t total_pushed() const noexcept { return total_pushed_; }
  std::uint64_t overwritten() const noexcept { return overwritten_; }
  void clear();

 private:
  std::vector<TelemetryEntry> storage_;
  std::size_t capacity_ = 0;
  std::size_t head_ = 0;
  std::uint64_t total_pushed_ = 0;
  std::uint64_t overwritten_ = 0;
};

// ---- Pure formatting helpers ----------------------------------------------

std::string format_milestone_message(std::string_view name,
                                     std::uint64_t sequence,
                                     std::uint64_t elapsed_ms,
                                     std::uint64_t delta_ms,
                                     std::uint64_t frames,
                                     std::uint64_t memory_total_bytes,
                                     bool over_budget);
std::string format_frame_stats_message(const FrameStatsSnapshot& stats,
                                       std::uint64_t budget_nanos);
std::string format_memory_line(MemoryCategory category,
                               std::uint64_t current_bytes,
                               std::uint64_t peak_bytes);
std::string format_memory_total_line(std::uint64_t current_bytes,
                                     std::uint64_t peak_bytes);
// Replaces CR/LF/tab and other control bytes with printable escapes so a field
// never breaks the one-record-per-line protocol.
std::string escape_telemetry_field(std::string_view text);

// Default telemetry log path: <resolveAppPaths(options).logDir>/telemetry.log
// (UTF-8, '/' separators; the log directory is created when the file is opened).
std::string default_telemetry_log_path(
    const platform::AppPathOptions& options = {});

// ---- Telemetry service ----------------------------------------------------

// Injectable clocks for deterministic host tests. Empty functions default to
// dg::platform::monotonicNanos and std::chrono::system_clock::now.
struct TelemetryClock {
  std::function<std::uint64_t()> monotonic_nanos;
  std::function<std::chrono::system_clock::time_point()> wall_time;
};

struct TelemetryConfig {
  // Empty disables the on-disk log (ring buffer + memory counters only).
  std::string log_file_path;
  // Create missing parent directories of log_file_path when opening.
  bool create_log_directory = true;
  std::size_t ring_capacity = 256;
  // Number of recent frame durations retained for percentile estimates.
  // 0 disables percentile samples (min/max/mean/count still tracked).
  std::size_t frame_window_samples = 240;
  // 16.667 ms = 60 FPS target from runtime_constraints.md section 5.1.
  std::uint64_t frame_budget_nanos = 16666667ULL;
  TelemetryClock clock;
};

class Telemetry {
 public:
  explicit Telemetry(TelemetryConfig config = {});
  ~Telemetry();

  Telemetry(const Telemetry&) = delete;
  Telemetry& operator=(const Telemetry&) = delete;

  // ---- Crash-safe append-only log file ------------------------------------
  // Appends complete lines in a single fwrite + fflush per record. If an
  // existing file does not end in '\n' (interrupted earlier run), a newline is
  // appended before the first new record. Thread-safe.
  bool open_log_file(const std::string& path, std::string* error = nullptr);
  void close_log_file();
  bool log_file_open() const;
  std::string log_file_path() const;
  std::string last_file_error() const;
  std::uint64_t file_bytes_written() const;
  std::uint64_t file_lines_written() const;

  // ---- dg_core Logger hook ------------------------------------------------
  // Ingests a dg_core log record: formats it with format_log_record(), appends
  // to ring + file (escaping embedded CR/LF), and flushes on fatal records.
  void on_log_record(const LogRecord& record);
  // Sink capturing this telemetry instance; the instance must outlive the
  // logger/sink (detach with Logger::clear_sinks() before destruction).
  LogSink log_sink();
  void attach_to_logger(Logger& logger);
  // Optional sink that receives telemetry-generated records (milestones,
  // frame stats, memory snapshots, log()) after they are stored. Use a direct
  // stream sink (e.g. make_stderr_sink()) for Klog echo; do not route it back
  // into a Logger that forwards to this telemetry instance.
  void set_echo_sink(LogSink sink);

  // ---- Structured records -------------------------------------------------
  TelemetryEntry log(LogLevel level, std::string_view category,
                     std::string_view message);

  // ---- Startup milestones -------------------------------------------------
  TelemetryEntry milestone(StartupMilestone milestone);
  // Custom milestone mark (name is sanitized to a single key token).
  TelemetryEntry milestone(std::string_view name);

  // ---- Frame timing -------------------------------------------------------
  void record_frame(std::uint64_t duration_nanos);
  void reset_frame_stats();
  FrameStatsSnapshot frame_stats() const;
  // Emits a FRAME_STATS record (WARN when over_budget_frames > 0).
  TelemetryEntry log_frame_stats();

  // ---- Memory counters ----------------------------------------------------
  void set_memory_usage(MemoryCategory category, std::uint64_t current_bytes);
  // Adds a signed delta, clamping at zero; peak tracks the highest current.
  void add_memory_usage(MemoryCategory category, std::int64_t delta_bytes);
  std::uint64_t memory_current(MemoryCategory category) const;
  std::uint64_t memory_peak(MemoryCategory category) const;
  MemorySnapshot memory_snapshot() const;
  // Emits MEMORY_TOTAL plus one MEMORY line per non-zero category.
  std::vector<TelemetryEntry> log_memory_snapshot();

  // ---- Ring buffer / counters ---------------------------------------------
  std::vector<TelemetryEntry> ring_snapshot() const;
  std::size_t ring_capacity() const noexcept { return ring_.capacity(); }
  std::size_t ring_size() const;
  std::uint64_t ring_overwritten() const;
  std::uint64_t total_records() const;
  std::uint64_t frames_recorded() const;
  std::size_t milestones_recorded() const;
  // Multi-line report: TELEMETRY_SUMMARY + FRAME_STATS + MEMORY_TOTAL lines.
  std::string summary() const;

  // ---- Crash-safe flush / fatal hook --------------------------------------
  void flush();
  // Records a FATAL "crash" line with the message and flushes the file. Uses
  // tryLock so it can be called from a fatal handler without deadlocking if
  // another thread already holds the telemetry lock (returns false then).
  bool handle_fatal_message(const char* message) noexcept;
  // Installs a dg::platform fatal handler that records the FATAL line, flushes
  // the telemetry log, writes "[FATAL] <message>" to stderr and returns (then
  // dg::platform::fatalError aborts). Only one Telemetry instance can be
  // installed process-wide at a time.
  bool install_fatal_handler(std::string* error = nullptr);
  void uninstall_fatal_handler();
  static bool fatal_handler_installed() noexcept;

 private:
  struct ClockFns {
    std::function<std::uint64_t()> monotonic;
    std::function<std::chrono::system_clock::time_point()> wall;
  };

  TelemetryEntry record_locked(LogLevel level, std::string category,
                               std::string message,
                               std::chrono::system_clock::time_point wall,
                               std::uint64_t now_nanos);
  TelemetryEntry emit_generated(LogLevel level, std::string category,
                                std::string message);
  TelemetryEntry milestone_impl(std::string name, bool known_stage,
                                StartupMilestone stage);
  FrameStatsSnapshot frame_stats_locked() const;
  MemorySnapshot memory_snapshot_locked() const;
  std::uint64_t memory_total_current_locked() const;
  void append_line_locked(const std::string& line);
  void flush_locked();
  void close_file_locked();
  static void notify_echo(const LogSink& sink, const TelemetryEntry& entry);

  TelemetryConfig config_;
  ClockFns clock_;
  mutable platform::Mutex mutex_;
  TelemetryRingBuffer ring_;

  std::uint64_t start_nanos_ = 0;
  // Elapsed whole milliseconds of the last milestone so delta_ms always equals
  // t_ms - previous t_ms (telemetry_check.py checks this invariant).
  std::uint64_t last_milestone_elapsed_ms_ = 0;
  std::uint64_t record_sequence_ = 0;
  std::uint64_t milestone_sequence_ = 0;

  // Frame stats.
  std::vector<std::uint64_t> frame_samples_;
  std::size_t frame_sample_head_ = 0;
  std::size_t frame_sample_count_ = 0;
  std::uint64_t frames_all_ = 0;
  std::uint64_t total_frame_nanos_ = 0;
  std::uint64_t min_frame_nanos_ = 0;
  std::uint64_t max_frame_nanos_ = 0;
  std::uint64_t over_budget_frames_ = 0;

  // Memory counters.
  std::array<std::uint64_t, kMemoryCategoryCount> memory_current_{};
  std::array<std::uint64_t, kMemoryCategoryCount> memory_peak_{};

  // Echo sink.
  LogSink echo_sink_;

  // Append-only log file.
  std::FILE* file_ = nullptr;
  std::string file_path_;
  std::string file_error_;
  std::uint64_t file_bytes_written_ = 0;
  std::uint64_t file_lines_written_ = 0;
  bool file_write_failed_ = false;
};

}  // namespace dg::core
