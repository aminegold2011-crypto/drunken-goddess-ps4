#include "core/telemetry.h"

#include <algorithm>
#include <atomic>
#include <cerrno>
#include <cstring>
#include <limits>
#include <utility>

#include "platform/fatal.h"
#include "platform/paths.h"
#include "platform/timer.h"

namespace dg::core {
namespace {

constexpr const char* kTelemetryCategory = "telemetry";
constexpr const char* kCrashCategory = "crash";
constexpr std::uint64_t kMsToNanos = 1000000ULL;

// Only one telemetry instance may own the process-wide fatal handler at a time.
std::atomic<Telemetry*> g_fatal_telemetry{nullptr};

void telemetry_fatal_handler(const char* message, void* user_data) {
  auto* telemetry = static_cast<Telemetry*>(user_data);
  if (telemetry != nullptr) {
    (void)telemetry->handle_fatal_message(message);
  }
  // Mirror dg::platform's default reporter so Klog/serial captures still see
  // the crash line even though this handler replaced the default reporter.
  std::fprintf(stderr, "[FATAL] %s\n", message != nullptr ? message : "");
  std::fflush(stderr);
}

bool is_token_char(unsigned char ch) {
  return (ch >= '0' && ch <= '9') || (ch >= 'A' && ch <= 'Z') ||
         (ch >= 'a' && ch <= 'z') || ch == '_' || ch == '-' || ch == '.' ||
         ch == ':';
}

std::string sanitize_token(std::string_view name) {
  std::string out;
  out.reserve(name.size());
  for (const char raw : name) {
    const unsigned char ch = static_cast<unsigned char>(raw);
    out.push_back(is_token_char(ch) ? static_cast<char>(ch) : '_');
  }
  if (out.empty()) {
    return "custom";
  }
  return out;
}

std::string format_ms_from_nanos(std::uint64_t nanos) {
  const std::uint64_t micros = nanos / 1000ULL + ((nanos % 1000ULL) >= 500ULL ? 1ULL : 0ULL);
  return std::to_string(micros / 1000ULL) + "." +
         (micros % 1000ULL < 100ULL ? "0" : "") +
         (micros % 1000ULL < 10ULL ? "0" : "") + std::to_string(micros % 1000ULL);
}

std::string format_ms_from_double(double nanos) {
  if (!(nanos > 0.0)) {
    return "0.000";
  }
  const long double micros_ld =
      static_cast<long double>(nanos) / 1000.0L + 0.5L;
  if (micros_ld >= static_cast<long double>(std::numeric_limits<std::uint64_t>::max())) {
    return "0.000";
  }
  const std::uint64_t micros = static_cast<std::uint64_t>(micros_ld);
  return std::to_string(micros / 1000ULL) + "." +
         (micros % 1000ULL < 100ULL ? "0" : "") +
         (micros % 1000ULL < 10ULL ? "0" : "") + std::to_string(micros % 1000ULL);
}

std::string format_fps(double fps) {
  if (!(fps > 0.0)) {
    return "0.00";
  }
  const long double scaled_ld = static_cast<long double>(fps) * 100.0L + 0.5L;
  if (scaled_ld >= static_cast<long double>(std::numeric_limits<std::uint64_t>::max())) {
    return "0.00";
  }
  const std::uint64_t scaled = static_cast<std::uint64_t>(scaled_ld);
  return std::to_string(scaled / 100ULL) + "." +
         (scaled % 100ULL < 10ULL ? "0" : "") + std::to_string(scaled % 100ULL);
}

bool valid_memory_category(MemoryCategory category) {
  return static_cast<std::size_t>(category) < kMemoryCategoryCount;
}

}  // namespace

// ---- Startup milestones ---------------------------------------------------

const char* startup_milestone_name(StartupMilestone milestone) noexcept {
  switch (milestone) {
    case StartupMilestone::ProcessStart:
      return "process_start";
    case StartupMilestone::PlatformReady:
      return "platform_ready";
    case StartupMilestone::PackageReady:
      return "package_ready";
    case StartupMilestone::TitleReady:
      return "title_ready";
    case StartupMilestone::InteractiveReady:
      return "interactive_ready";
    case StartupMilestone::StartupComplete:
      return "startup_complete";
    case StartupMilestone::Count:
      break;
  }
  return "unknown";
}

std::optional<StartupMilestone> parse_startup_milestone(
    std::string_view name) noexcept {
  for (std::size_t i = 0; i < kStartupMilestoneCount; ++i) {
    const auto milestone = static_cast<StartupMilestone>(i);
    if (name == startup_milestone_name(milestone)) {
      return milestone;
    }
  }
  return std::nullopt;
}

StartupMilestoneBudget startup_milestone_budget(
    StartupMilestone milestone) noexcept {
  switch (milestone) {
    case StartupMilestone::ProcessStart:
      return StartupMilestoneBudget{0, 0};
    case StartupMilestone::PlatformReady:
      return StartupMilestoneBudget{150, 400};
    case StartupMilestone::PackageReady:
      return StartupMilestoneBudget{100, 250};
    case StartupMilestone::TitleReady:
      return StartupMilestoneBudget{800, 1500};
    case StartupMilestone::InteractiveReady:
      return StartupMilestoneBudget{300, 700};
    case StartupMilestone::StartupComplete:
      return StartupMilestoneBudget{1500, 3000};
    case StartupMilestone::Count:
      break;
  }
  return StartupMilestoneBudget{0, 0};
}

// ---- Memory categories ----------------------------------------------------

const char* memory_category_name(MemoryCategory category) noexcept {
  switch (category) {
    case MemoryCategory::Executable:
      return "executable";
    case MemoryCategory::Runtime:
      return "runtime";
    case MemoryCategory::GpuDriver:
      return "gpu_driver";
    case MemoryCategory::RenderTargets:
      return "render_targets";
    case MemoryCategory::Textures:
      return "textures";
    case MemoryCategory::Geometry:
      return "geometry";
    case MemoryCategory::Audio:
      return "audio";
    case MemoryCategory::Video:
      return "video";
    case MemoryCategory::Gameplay:
      return "gameplay";
    case MemoryCategory::Streaming:
      return "streaming";
    case MemoryCategory::FileCache:
      return "file_cache";
    case MemoryCategory::Count:
      break;
  }
  return "unknown";
}

std::optional<MemoryCategory> parse_memory_category(
    std::string_view name) noexcept {
  for (std::size_t i = 0; i < kMemoryCategoryCount; ++i) {
    const auto category = static_cast<MemoryCategory>(i);
    if (name == memory_category_name(category)) {
      return category;
    }
  }
  return std::nullopt;
}

// ---- Formatting helpers ---------------------------------------------------

std::string escape_telemetry_field(std::string_view text) {
  static constexpr char kHex[] = "0123456789abcdef";
  std::string out;
  out.reserve(text.size());
  for (const char raw : text) {
    const unsigned char ch = static_cast<unsigned char>(raw);
    switch (ch) {
      case '\n':
        out += "\\n";
        break;
      case '\r':
        out += "\\r";
        break;
      case '\t':
        out += "\\t";
        break;
      default:
        if (ch < 0x20 || ch == 0x7f) {
          out += "\\x";
          out.push_back(kHex[(ch >> 4) & 0x0f]);
          out.push_back(kHex[ch & 0x0f]);
        } else {
          out.push_back(static_cast<char>(ch));
        }
        break;
    }
  }
  return out;
}

std::string format_milestone_message(std::string_view name,
                                     std::uint64_t sequence,
                                     std::uint64_t elapsed_ms,
                                     std::uint64_t delta_ms,
                                     std::uint64_t frames,
                                     std::uint64_t memory_total_bytes,
                                     bool over_budget) {
  std::string out;
  out.reserve(96 + name.size());
  out += "MILESTONE name=";
  out += sanitize_token(name);
  out += " seq=";
  out += std::to_string(sequence);
  out += " t_ms=";
  out += std::to_string(elapsed_ms);
  out += " delta_ms=";
  out += std::to_string(delta_ms);
  out += " frames=";
  out += std::to_string(frames);
  out += " mem_total_bytes=";
  out += std::to_string(memory_total_bytes);
  out += " over_budget=";
  out += over_budget ? "1" : "0";
  return out;
}

std::string format_frame_stats_message(const FrameStatsSnapshot& stats,
                                       std::uint64_t budget_nanos) {
  std::string out;
  out.reserve(160);
  out += "FRAME_STATS frames=";
  out += std::to_string(stats.frames);
  out += " window=";
  out += std::to_string(stats.window_samples);
  out += " mean_ms=";
  out += format_ms_from_double(stats.mean_nanos);
  out += " min_ms=";
  out += format_ms_from_nanos(stats.min_nanos);
  out += " p50_ms=";
  out += format_ms_from_nanos(stats.p50_nanos);
  out += " p95_ms=";
  out += format_ms_from_nanos(stats.p95_nanos);
  out += " p99_ms=";
  out += format_ms_from_nanos(stats.p99_nanos);
  out += " max_ms=";
  out += format_ms_from_nanos(stats.max_nanos);
  out += " fps=";
  out += format_fps(stats.fps);
  out += " over_budget=";
  out += std::to_string(stats.over_budget_frames);
  out += " budget_ms=";
  out += format_ms_from_nanos(budget_nanos);
  return out;
}

std::string format_memory_line(MemoryCategory category,
                               std::uint64_t current_bytes,
                               std::uint64_t peak_bytes) {
  std::string out = "MEMORY category=";
  out += memory_category_name(category);
  out += " current_bytes=";
  out += std::to_string(current_bytes);
  out += " peak_bytes=";
  out += std::to_string(peak_bytes);
  return out;
}

std::string format_memory_total_line(std::uint64_t current_bytes,
                                     std::uint64_t peak_bytes) {
  return "MEMORY_TOTAL current_bytes=" + std::to_string(current_bytes) +
         " peak_bytes=" + std::to_string(peak_bytes);
}

std::string default_telemetry_log_path(
    const platform::AppPathOptions& options) {
  const platform::AppPaths paths = platform::resolveAppPaths(options);
  return platform::pathJoin(paths.logDir, "telemetry.log");
}

// ---- Ring buffer ----------------------------------------------------------

TelemetryRingBuffer::TelemetryRingBuffer(std::size_t capacity)
    : capacity_(capacity) {
  storage_.reserve(capacity_);
}

void TelemetryRingBuffer::push(TelemetryEntry entry) {
  ++total_pushed_;
  if (capacity_ == 0) {
    ++overwritten_;
    return;
  }
  if (storage_.size() < capacity_) {
    storage_.push_back(std::move(entry));
    return;
  }
  storage_[head_] = std::move(entry);
  head_ = (head_ + 1) % capacity_;
  ++overwritten_;
}

std::vector<TelemetryEntry> TelemetryRingBuffer::entries() const {
  std::vector<TelemetryEntry> out;
  out.reserve(storage_.size());
  if (storage_.size() < capacity_) {
    for (const TelemetryEntry& entry : storage_) {
      out.push_back(entry);
    }
    return out;
  }
  for (std::size_t i = 0; i < storage_.size(); ++i) {
    out.push_back(storage_[(head_ + i) % capacity_]);
  }
  return out;
}

void TelemetryRingBuffer::clear() {
  storage_.clear();
  head_ = 0;
  total_pushed_ = 0;
  overwritten_ = 0;
}

// ---- Telemetry ------------------------------------------------------------

Telemetry::Telemetry(TelemetryConfig config)
    : config_(std::move(config)), ring_(config_.ring_capacity) {
  if (config_.clock.monotonic_nanos) {
    clock_.monotonic = std::move(config_.clock.monotonic_nanos);
  } else {
    clock_.monotonic = []() { return platform::monotonicNanos(); };
  }
  if (config_.clock.wall_time) {
    clock_.wall = std::move(config_.clock.wall_time);
  } else {
    clock_.wall = []() { return std::chrono::system_clock::now(); };
  }
  frame_samples_.assign(config_.frame_window_samples, 0);
  start_nanos_ = clock_.monotonic();
  last_milestone_nanos_ = start_nanos_;
  if (!config_.log_file_path.empty()) {
    std::string error;
    (void)open_log_file(config_.log_file_path, &error);
  }
}

Telemetry::~Telemetry() {
  uninstall_fatal_handler();
  platform::LockGuard<platform::Mutex> lock(mutex_);
  close_file_locked();
}

bool Telemetry::open_log_file(const std::string& path, std::string* error) {
  if (error != nullptr) {
    error->clear();
  }
  platform::LockGuard<platform::Mutex> lock(mutex_);
  close_file_locked();

  const std::string normalized = platform::normalizePath(path);
  auto fail = [this, error](std::string message) -> bool {
    file_error_ = std::move(message);
    if (error != nullptr) {
      *error = file_error_;
    }
    return false;
  };

  if (normalized.empty()) {
    return fail("telemetry log path is empty");
  }

  if (config_.create_log_directory) {
    const std::string dir = platform::pathDirname(normalized);
    if (!dir.empty() && dir != ".") {
      std::string dir_error;
      if (!platform::createDirectories(dir, &dir_error)) {
        return fail("cannot create telemetry log directory '" + dir +
                    "': " + dir_error);
      }
    }
  }

  // Repair an incomplete trailing line left by an earlier crashed run.
  bool needs_newline = false;
  if (platform::fileExists(normalized)) {
    std::FILE* probe = std::fopen(normalized.c_str(), "rb");
    if (probe != nullptr) {
      if (std::fseek(probe, 0, SEEK_END) == 0) {
        const long size = std::ftell(probe);
        if (size > 0 && std::fseek(probe, -1, SEEK_END) == 0) {
          const int last = std::fgetc(probe);
          needs_newline = last != '\n';
        }
      }
      std::fclose(probe);
    }
  }

  std::FILE* opened = std::fopen(normalized.c_str(), "ab");
  if (opened == nullptr) {
    return fail("cannot open telemetry log file '" + normalized +
                "': " + std::string(std::strerror(errno)));
  }

  file_ = opened;
  file_path_ = normalized;
  file_error_.clear();
  file_bytes_written_ = 0;
  file_lines_written_ = 0;
  file_write_failed_ = false;

  if (needs_newline) {
    const char newline = '\n';
    if (std::fwrite(&newline, 1, 1, file_) == 1) {
      ++file_bytes_written_;
      (void)std::fflush(file_);
    } else {
      file_write_failed_ = true;
    }
  }
  return true;
}

void Telemetry::close_log_file() {
  platform::LockGuard<platform::Mutex> lock(mutex_);
  close_file_locked();
}

bool Telemetry::log_file_open() const {
  platform::LockGuard<platform::Mutex> lock(mutex_);
  return file_ != nullptr;
}

std::string Telemetry::log_file_path() const {
  platform::LockGuard<platform::Mutex> lock(mutex_);
  return file_path_;
}

std::string Telemetry::last_file_error() const {
  platform::LockGuard<platform::Mutex> lock(mutex_);
  return file_error_;
}

std::uint64_t Telemetry::file_bytes_written() const {
  platform::LockGuard<platform::Mutex> lock(mutex_);
  return file_bytes_written_;
}

std::uint64_t Telemetry::file_lines_written() const {
  platform::LockGuard<platform::Mutex> lock(mutex_);
  return file_lines_written_;
}

void Telemetry::on_log_record(const LogRecord& record) {
  LogRecord clean = record;
  clean.category = escape_telemetry_field(record.category);
  clean.message = escape_telemetry_field(record.message);
  platform::LockGuard<platform::Mutex> lock(mutex_);
  const std::uint64_t now = clock_.monotonic();
  (void)record_locked(clean.level, std::move(clean.category),
                      std::move(clean.message), clean.time, now);
  if (record.level == LogLevel::Fatal) {
    flush_locked();
  }
}

LogSink Telemetry::log_sink() {
  return [this](const LogRecord& record) { on_log_record(record); };
}

void Telemetry::attach_to_logger(Logger& logger) {
  logger.add_sink(log_sink());
}

void Telemetry::set_echo_sink(LogSink sink) {
  platform::LockGuard<platform::Mutex> lock(mutex_);
  echo_sink_ = std::move(sink);
}

TelemetryEntry Telemetry::log(LogLevel level, std::string_view category,
                              std::string_view message) {
  return emit_generated(level, escape_telemetry_field(category),
                        escape_telemetry_field(message));
}

TelemetryEntry Telemetry::milestone(StartupMilestone stage) {
  if (static_cast<std::size_t>(stage) >= kStartupMilestoneCount) {
    return TelemetryEntry{};
  }
  return milestone_impl(startup_milestone_name(stage), true, stage);
}

TelemetryEntry Telemetry::milestone(std::string_view name) {
  return milestone_impl(sanitize_token(name), false, StartupMilestone::Count);
}

void Telemetry::record_frame(std::uint64_t duration_nanos) {
  platform::LockGuard<platform::Mutex> lock(mutex_);
  if (frames_all_ == 0 || duration_nanos < min_frame_nanos_) {
    min_frame_nanos_ = duration_nanos;
  }
  if (frames_all_ == 0 || duration_nanos > max_frame_nanos_) {
    max_frame_nanos_ = duration_nanos;
  }
  ++frames_all_;
  total_frame_nanos_ += duration_nanos;
  if (duration_nanos > config_.frame_budget_nanos) {
    ++over_budget_frames_;
  }
  if (!frame_samples_.empty()) {
    frame_samples_[frame_sample_head_] = duration_nanos;
    frame_sample_head_ = (frame_sample_head_ + 1) % frame_samples_.size();
    if (frame_sample_count_ < frame_samples_.size()) {
      ++frame_sample_count_;
    }
  }
}

void Telemetry::reset_frame_stats() {
  platform::LockGuard<platform::Mutex> lock(mutex_);
  std::fill(frame_samples_.begin(), frame_samples_.end(), 0ULL);
  frame_sample_head_ = 0;
  frame_sample_count_ = 0;
  frames_all_ = 0;
  total_frame_nanos_ = 0;
  min_frame_nanos_ = 0;
  max_frame_nanos_ = 0;
  over_budget_frames_ = 0;
}

FrameStatsSnapshot Telemetry::frame_stats() const {
  platform::LockGuard<platform::Mutex> lock(mutex_);
  return frame_stats_locked();
}

TelemetryEntry Telemetry::log_frame_stats() {
  LogSink echo;
  TelemetryEntry entry;
  {
    platform::LockGuard<platform::Mutex> lock(mutex_);
    const FrameStatsSnapshot stats = frame_stats_locked();
    const LogLevel level =
        stats.over_budget_frames > 0 ? LogLevel::Warn : LogLevel::Info;
    const std::string message =
        format_frame_stats_message(stats, config_.frame_budget_nanos);
    const std::uint64_t now = clock_.monotonic();
    const auto wall = clock_.wall();
    entry = record_locked(level, kTelemetryCategory, message, wall, now);
    echo = echo_sink_;
  }
  notify_echo(echo, entry);
  return entry;
}

void Telemetry::set_memory_usage(MemoryCategory category,
                                 std::uint64_t current_bytes) {
  platform::LockGuard<platform::Mutex> lock(mutex_);
  if (!valid_memory_category(category)) {
    return;
  }
  const auto index = static_cast<std::size_t>(category);
  memory_current_[index] = current_bytes;
  if (current_bytes > memory_peak_[index]) {
    memory_peak_[index] = current_bytes;
  }
}

void Telemetry::add_memory_usage(MemoryCategory category,
                                 std::int64_t delta_bytes) {
  platform::LockGuard<platform::Mutex> lock(mutex_);
  if (!valid_memory_category(category)) {
    return;
  }
  const auto index = static_cast<std::size_t>(category);
  std::uint64_t current = memory_current_[index];
  if (delta_bytes >= 0) {
    const std::uint64_t delta = static_cast<std::uint64_t>(delta_bytes);
    if (current > std::numeric_limits<std::uint64_t>::max() - delta) {
      current = std::numeric_limits<std::uint64_t>::max();
    } else {
      current += delta;
    }
  } else {
    const std::uint64_t magnitude =
        static_cast<std::uint64_t>(-(delta_bytes + 1)) + 1ULL;
    current = magnitude >= current ? 0ULL : current - magnitude;
  }
  memory_current_[index] = current;
  if (current > memory_peak_[index]) {
    memory_peak_[index] = current;
  }
}

std::uint64_t Telemetry::memory_current(MemoryCategory category) const {
  platform::LockGuard<platform::Mutex> lock(mutex_);
  if (!valid_memory_category(category)) {
    return 0;
  }
  return memory_current_[static_cast<std::size_t>(category)];
}

std::uint64_t Telemetry::memory_peak(MemoryCategory category) const {
  platform::LockGuard<platform::Mutex> lock(mutex_);
  if (!valid_memory_category(category)) {
    return 0;
  }
  return memory_peak_[static_cast<std::size_t>(category)];
}

MemorySnapshot Telemetry::memory_snapshot() const {
  platform::LockGuard<platform::Mutex> lock(mutex_);
  return memory_snapshot_locked();
}

std::vector<TelemetryEntry> Telemetry::log_memory_snapshot() {
  std::vector<TelemetryEntry> entries;
  LogSink echo;
  {
    platform::LockGuard<platform::Mutex> lock(mutex_);
    const MemorySnapshot snapshot = memory_snapshot_locked();
    const std::uint64_t now = clock_.monotonic();
    const auto wall = clock_.wall();
    entries.reserve(1 + kMemoryCategoryCount);
    entries.push_back(record_locked(
        LogLevel::Info, kTelemetryCategory,
        format_memory_total_line(snapshot.total_current_bytes,
                                 snapshot.total_peak_bytes),
        wall, now));
    for (const MemoryCategorySnapshot& category : snapshot.categories) {
      if (category.current_bytes == 0 && category.peak_bytes == 0) {
        continue;
      }
      entries.push_back(record_locked(
          LogLevel::Info, kTelemetryCategory,
          format_memory_line(category.category, category.current_bytes,
                             category.peak_bytes),
          wall, now));
    }
    echo = echo_sink_;
  }
  for (const TelemetryEntry& entry : entries) {
    notify_echo(echo, entry);
  }
  return entries;
}

std::vector<TelemetryEntry> Telemetry::ring_snapshot() const {
  platform::LockGuard<platform::Mutex> lock(mutex_);
  return ring_.entries();
}

std::size_t Telemetry::ring_size() const {
  platform::LockGuard<platform::Mutex> lock(mutex_);
  return ring_.size();
}

std::uint64_t Telemetry::ring_overwritten() const {
  platform::LockGuard<platform::Mutex> lock(mutex_);
  return ring_.overwritten();
}

std::uint64_t Telemetry::total_records() const {
  platform::LockGuard<platform::Mutex> lock(mutex_);
  return record_sequence_;
}

std::uint64_t Telemetry::frames_recorded() const {
  platform::LockGuard<platform::Mutex> lock(mutex_);
  return frames_all_;
}

std::size_t Telemetry::milestones_recorded() const {
  platform::LockGuard<platform::Mutex> lock(mutex_);
  return static_cast<std::size_t>(milestone_sequence_);
}

std::string Telemetry::summary() const {
  platform::LockGuard<platform::Mutex> lock(mutex_);
  const FrameStatsSnapshot stats = frame_stats_locked();
  const MemorySnapshot memory = memory_snapshot_locked();
  std::string out;
  out.reserve(256);
  out += "TELEMETRY_SUMMARY records=";
  out += std::to_string(record_sequence_);
  out += " ring_size=";
  out += std::to_string(ring_.size());
  out += " ring_capacity=";
  out += std::to_string(ring_.capacity());
  out += " ring_overwritten=";
  out += std::to_string(ring_.overwritten());
  out += " frames=";
  out += std::to_string(frames_all_);
  out += " milestones=";
  out += std::to_string(milestone_sequence_);
  out += " log_file_open=";
  out += file_ != nullptr ? "1" : "0";
  out += " log_file_bytes=";
  out += std::to_string(file_bytes_written_);
  out += "\n";
  out += format_frame_stats_message(stats, config_.frame_budget_nanos);
  out += "\n";
  out += format_memory_total_line(memory.total_current_bytes,
                                  memory.total_peak_bytes);
  return out;
}

void Telemetry::flush() {
  platform::LockGuard<platform::Mutex> lock(mutex_);
  flush_locked();
}

bool Telemetry::handle_fatal_message(const char* message) noexcept {
  try {
    if (!mutex_.tryLock()) {
      return false;
    }
    struct Unlock {
      platform::Mutex& mutex;
      ~Unlock() { mutex.unlock(); }
    } unlock{mutex_};
    const std::uint64_t now = clock_.monotonic();
    const auto wall = clock_.wall();
    const std::string text =
        std::string("FATAL message=") +
        escape_telemetry_field(message != nullptr ? std::string_view(message)
                                                  : std::string_view());
    (void)record_locked(LogLevel::Fatal, kCrashCategory, text, wall, now);
    flush_locked();
    return true;
  } catch (...) {
    return false;
  }
}

bool Telemetry::install_fatal_handler(std::string* error) {
  if (error != nullptr) {
    error->clear();
  }
  Telemetry* expected = nullptr;
  if (!g_fatal_telemetry.compare_exchange_strong(expected, this)) {
    if (expected != this) {
      if (error != nullptr) {
        *error = "a telemetry fatal handler is already installed";
      }
      return false;
    }
  }
  platform::setFatalHandler(&telemetry_fatal_handler, this);
  return true;
}

void Telemetry::uninstall_fatal_handler() {
  Telemetry* expected = this;
  if (g_fatal_telemetry.compare_exchange_strong(expected, nullptr)) {
    platform::clearFatalHandler();
  }
}

bool Telemetry::fatal_handler_installed() noexcept {
  return g_fatal_telemetry.load(std::memory_order_acquire) != nullptr;
}

// ---- Private helpers ------------------------------------------------------

TelemetryEntry Telemetry::record_locked(
    LogLevel level, std::string category, std::string message,
    std::chrono::system_clock::time_point wall, std::uint64_t now_nanos) {
  TelemetryEntry entry;
  entry.sequence = ++record_sequence_;
  entry.elapsed_nanos = now_nanos >= start_nanos_ ? now_nanos - start_nanos_ : 0;
  entry.time = wall;
  entry.level = level;
  entry.category = std::move(category);
  entry.message = std::move(message);
  LogRecord record;
  record.level = entry.level;
  record.category = entry.category;
  record.message = entry.message;
  record.time = wall;
  entry.line = format_log_record(record);
  ring_.push(entry);
  append_line_locked(entry.line);
  return entry;
}

TelemetryEntry Telemetry::emit_generated(LogLevel level, std::string category,
                                         std::string message) {
  if (level == LogLevel::Off) {
    level = LogLevel::Info;
  }
  LogSink echo;
  TelemetryEntry entry;
  {
    platform::LockGuard<platform::Mutex> lock(mutex_);
    const std::uint64_t now = clock_.monotonic();
    const auto wall = clock_.wall();
    entry = record_locked(level, std::move(category), std::move(message), wall,
                          now);
    echo = echo_sink_;
  }
  notify_echo(echo, entry);
  return entry;
}

TelemetryEntry Telemetry::milestone_impl(std::string name, bool known_stage,
                                         StartupMilestone stage) {
  LogSink echo;
  TelemetryEntry entry;
  {
    platform::LockGuard<platform::Mutex> lock(mutex_);
    const std::uint64_t now = clock_.monotonic();
    const auto wall = clock_.wall();
    const std::uint64_t elapsed = now >= start_nanos_ ? now - start_nanos_ : 0;
    const std::uint64_t delta =
        now >= last_milestone_nanos_ ? now - last_milestone_nanos_ : 0;
    last_milestone_nanos_ = now;
    const std::uint64_t elapsed_ms = elapsed / kMsToNanos;
    const std::uint64_t delta_ms = delta / kMsToNanos;

    bool over_budget = false;
    if (known_stage && stage != StartupMilestone::ProcessStart &&
        stage != StartupMilestone::Count) {
      const StartupMilestoneBudget budget = startup_milestone_budget(stage);
      if (stage == StartupMilestone::StartupComplete) {
        over_budget = elapsed_ms > budget.hard_cap_ms;
      } else if (budget.hard_cap_ms > 0) {
        over_budget = delta_ms > budget.hard_cap_ms;
      }
    }

    const std::string message = format_milestone_message(
        name, ++milestone_sequence_, elapsed_ms, delta_ms, frames_all_,
        memory_total_current_locked(), over_budget);
    const LogLevel level = over_budget ? LogLevel::Warn : LogLevel::Info;
    entry = record_locked(level, kTelemetryCategory, message, wall, now);
    flush_locked();
    echo = echo_sink_;
  }
  notify_echo(echo, entry);
  return entry;
}

FrameStatsSnapshot Telemetry::frame_stats_locked() const {
  FrameStatsSnapshot stats;
  stats.frames = frames_all_;
  stats.total_nanos = total_frame_nanos_;
  stats.min_nanos = frames_all_ > 0 ? min_frame_nanos_ : 0;
  stats.max_nanos = frames_all_ > 0 ? max_frame_nanos_ : 0;
  stats.window_samples = frame_sample_count_;
  stats.window_capacity = frame_samples_.size();
  stats.over_budget_frames = over_budget_frames_;
  if (frames_all_ > 0) {
    stats.mean_nanos = static_cast<double>(total_frame_nanos_) /
                       static_cast<double>(frames_all_);
    if (stats.mean_nanos > 0.0) {
      stats.fps = 1000000000.0 / stats.mean_nanos;
    }
  }
  if (frame_sample_count_ > 0 && !frame_samples_.empty()) {
    const std::size_t capacity = frame_samples_.size();
    const std::size_t oldest =
        (frame_sample_head_ + capacity - frame_sample_count_) % capacity;
    std::vector<std::uint64_t> samples;
    samples.reserve(frame_sample_count_);
    for (std::size_t i = 0; i < frame_sample_count_; ++i) {
      samples.push_back(frame_samples_[(oldest + i) % capacity]);
    }
    std::sort(samples.begin(), samples.end());
    auto percentile = [&samples](std::uint64_t percent) -> std::uint64_t {
      const std::uint64_t count = static_cast<std::uint64_t>(samples.size());
      std::uint64_t rank = (percent * count + 99ULL) / 100ULL;
      if (rank == 0) {
        rank = 1;
      }
      if (rank > count) {
        rank = count;
      }
      return samples[static_cast<std::size_t>(rank - 1)];
    };
    stats.p50_nanos = percentile(50);
    stats.p95_nanos = percentile(95);
    stats.p99_nanos = percentile(99);
  }
  return stats;
}

MemorySnapshot Telemetry::memory_snapshot_locked() const {
  MemorySnapshot snapshot;
  snapshot.categories.reserve(kMemoryCategoryCount);
  for (std::size_t i = 0; i < kMemoryCategoryCount; ++i) {
    MemoryCategorySnapshot category;
    category.category = static_cast<MemoryCategory>(i);
    category.current_bytes = memory_current_[i];
    category.peak_bytes = memory_peak_[i];
    snapshot.total_current_bytes += category.current_bytes;
    snapshot.total_peak_bytes += category.peak_bytes;
    snapshot.categories.push_back(category);
  }
  return snapshot;
}

std::uint64_t Telemetry::memory_total_current_locked() const {
  std::uint64_t total = 0;
  for (const std::uint64_t value : memory_current_) {
    total += value;
  }
  return total;
}

void Telemetry::append_line_locked(const std::string& line) {
  if (file_ == nullptr) {
    return;
  }
  std::string out;
  out.reserve(line.size() + 1);
  out += line;
  out.push_back('\n');
  const std::size_t written = std::fwrite(out.data(), 1, out.size(), file_);
  if (written != out.size()) {
    file_write_failed_ = true;
    file_error_ = "short write to telemetry log file";
    std::fclose(file_);
    file_ = nullptr;
    return;
  }
  file_bytes_written_ += out.size();
  ++file_lines_written_;
  if (std::fflush(file_) != 0) {
    file_write_failed_ = true;
    file_error_ = std::string("flush failed for telemetry log file: ") +
                  std::strerror(errno);
  }
}

void Telemetry::flush_locked() {
  if (file_ == nullptr) {
    return;
  }
  if (std::fflush(file_) != 0) {
    file_write_failed_ = true;
    file_error_ =
        std::string("flush failed for telemetry log file: ") +
        std::strerror(errno);
  }
}

void Telemetry::close_file_locked() {
  if (file_ != nullptr) {
    (void)std::fflush(file_);
    (void)std::fclose(file_);
    file_ = nullptr;
  }
  file_path_.clear();
}

void Telemetry::notify_echo(const LogSink& sink, const TelemetryEntry& entry) {
  if (!sink) {
    return;
  }
  LogRecord record;
  record.level = entry.level;
  record.category = entry.category;
  record.message = entry.message;
  record.time = entry.time;
  sink(record);
}

}  // namespace dg::core
