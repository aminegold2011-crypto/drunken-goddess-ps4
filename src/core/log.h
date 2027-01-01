#pragma once

#include <chrono>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <iosfwd>
#include <memory>
#include <mutex>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace dg::core {

enum class LogLevel : std::uint8_t {
  Trace = 0,
  Debug = 1,
  Info = 2,
  Warn = 3,
  Error = 4,
  Fatal = 5,
  Off = 6,
};

// "TRACE", "DEBUG", "INFO", "WARN", "ERROR", "FATAL", "OFF", "UNKNOWN".
const char* log_level_name(LogLevel level) noexcept;
// Case-insensitive: trace, debug, info, warn, error, fatal, off.
std::optional<LogLevel> parse_log_level(std::string_view text) noexcept;

struct LogRecord {
  LogLevel level = LogLevel::Info;
  std::string category;
  std::string message;
  std::chrono::system_clock::time_point time{};
};

using LogSink = std::function<void(const LogRecord&)>;

// UTC timestamp as "YYYY-MM-DDTHH:MM:SSZ" (for example 1970-01-01T00:00:00Z).
std::string format_timestamp_utc(std::chrono::system_clock::time_point time);
// "1970-01-01T00:00:00Z [INFO ] core: hello" (no trailing newline).
std::string format_log_record(const LogRecord& record);

// Stream sinks serialise concurrent writes and flush after every record. The
// referenced stream must outlive every logger that owns the returned sink.
LogSink make_stream_sink(std::ostream& out);
LogSink make_stderr_sink();

class Logger {
 public:
  explicit Logger(LogLevel min_level = LogLevel::Info);

  void set_min_level(LogLevel level) noexcept;
  LogLevel min_level() const noexcept;
  bool enabled(LogLevel level) const noexcept;

  // Null sinks are ignored.
  void add_sink(LogSink sink);
  void clear_sinks();
  std::size_t sink_count() const;

  void log(LogLevel level, std::string_view category, std::string_view message);
  void log(LogLevel level, std::string_view category, std::string_view message,
           std::chrono::system_clock::time_point time);

 private:
  mutable std::mutex mutex_;
  LogLevel min_level_;
  std::vector<LogSink> sinks_;
};

// Process-wide logger used by log_message()/log_info()/... It starts as an
// Info-level logger writing to stderr; the executable replaces it after CLI
// parsing. Never null.
std::shared_ptr<Logger> default_logger();
// Passing nullptr restores the initial stderr logger.
void set_default_logger(std::shared_ptr<Logger> logger);

void log_message(LogLevel level, std::string_view category, std::string_view message);

inline void log_trace(std::string_view category, std::string_view message) {
  log_message(LogLevel::Trace, category, message);
}
inline void log_debug(std::string_view category, std::string_view message) {
  log_message(LogLevel::Debug, category, message);
}
inline void log_info(std::string_view category, std::string_view message) {
  log_message(LogLevel::Info, category, message);
}
inline void log_warn(std::string_view category, std::string_view message) {
  log_message(LogLevel::Warn, category, message);
}
inline void log_error(std::string_view category, std::string_view message) {
  log_message(LogLevel::Error, category, message);
}
inline void log_fatal(std::string_view category, std::string_view message) {
  log_message(LogLevel::Fatal, category, message);
}

}  // namespace dg::core
