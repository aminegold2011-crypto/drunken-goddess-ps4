#include "core/log.h"

#include <cstdio>
#include <ctime>
#include <iostream>
#include <ostream>
#include <utility>

namespace dg::core {
namespace {

bool ascii_iequals(std::string_view lhs, std::string_view rhs) noexcept {
  if (lhs.size() != rhs.size()) {
    return false;
  }
  for (std::size_t i = 0; i < lhs.size(); ++i) {
    char ch = lhs[i];
    if (ch >= 'A' && ch <= 'Z') {
      ch = static_cast<char>(ch - 'A' + 'a');
    }
    if (ch != rhs[i]) {
      return false;
    }
  }
  return true;
}

std::shared_ptr<Logger> make_initial_logger() {
  auto logger = std::make_shared<Logger>(LogLevel::Info);
  logger->add_sink(make_stderr_sink());
  return logger;
}

struct DefaultLoggerState {
  std::mutex mutex;
  std::shared_ptr<Logger> logger;
};

DefaultLoggerState& default_logger_state() {
  static DefaultLoggerState state;
  return state;
}

}  // namespace

const char* log_level_name(LogLevel level) noexcept {
  switch (level) {
    case LogLevel::Trace:
      return "TRACE";
    case LogLevel::Debug:
      return "DEBUG";
    case LogLevel::Info:
      return "INFO";
    case LogLevel::Warn:
      return "WARN";
    case LogLevel::Error:
      return "ERROR";
    case LogLevel::Fatal:
      return "FATAL";
    case LogLevel::Off:
      return "OFF";
  }
  return "UNKNOWN";
}

std::optional<LogLevel> parse_log_level(std::string_view text) noexcept {
  if (ascii_iequals(text, "trace")) {
    return LogLevel::Trace;
  }
  if (ascii_iequals(text, "debug")) {
    return LogLevel::Debug;
  }
  if (ascii_iequals(text, "info")) {
    return LogLevel::Info;
  }
  if (ascii_iequals(text, "warn")) {
    return LogLevel::Warn;
  }
  if (ascii_iequals(text, "error")) {
    return LogLevel::Error;
  }
  if (ascii_iequals(text, "fatal")) {
    return LogLevel::Fatal;
  }
  if (ascii_iequals(text, "off")) {
    return LogLevel::Off;
  }
  return std::nullopt;
}

std::string format_timestamp_utc(std::chrono::system_clock::time_point time) {
  const std::time_t raw = std::chrono::system_clock::to_time_t(time);
  std::tm tm_value{};
#if defined(_WIN32)
  if (gmtime_s(&tm_value, &raw) != 0) {
    return "1970-01-01T00:00:00Z";
  }
#else
  {
    // std::gmtime uses shared static storage; serialise the conversion.
    static std::mutex gmtime_mutex;
    std::lock_guard<std::mutex> lock(gmtime_mutex);
    const std::tm* converted = std::gmtime(&raw);
    if (converted == nullptr) {
      return "1970-01-01T00:00:00Z";
    }
    tm_value = *converted;
  }
#endif
  char buffer[32];
  const int written = std::snprintf(
      buffer, sizeof(buffer), "%04d-%02d-%02dT%02d:%02d:%02dZ", tm_value.tm_year + 1900,
      tm_value.tm_mon + 1, tm_value.tm_mday, tm_value.tm_hour, tm_value.tm_min, tm_value.tm_sec);
  if (written < 0 || static_cast<std::size_t>(written) >= sizeof(buffer)) {
    return "1970-01-01T00:00:00Z";
  }
  return std::string(buffer, static_cast<std::size_t>(written));
}

std::string format_log_record(const LogRecord& record) {
  std::string level = log_level_name(record.level);
  if (level.size() < 5) {
    level.append(5 - level.size(), ' ');
  }
  std::string line;
  line.reserve(32 + level.size() + record.category.size() + record.message.size());
  line += format_timestamp_utc(record.time);
  line += " [";
  line += level;
  line += "] ";
  if (!record.category.empty()) {
    line += record.category;
    line += ": ";
  }
  line += record.message;
  return line;
}

LogSink make_stream_sink(std::ostream& out) {
  auto mutex = std::make_shared<std::mutex>();
  return [&out, mutex](const LogRecord& record) {
    std::lock_guard<std::mutex> lock(*mutex);
    out << format_log_record(record) << '\n';
    out.flush();
  };
}

LogSink make_stderr_sink() {
  return make_stream_sink(std::cerr);
}

Logger::Logger(LogLevel min_level) : min_level_(min_level) {}

void Logger::set_min_level(LogLevel level) noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  min_level_ = level;
}

LogLevel Logger::min_level() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return min_level_;
}

bool Logger::enabled(LogLevel level) const noexcept {
  if (level == LogLevel::Off) {
    return false;
  }
  std::lock_guard<std::mutex> lock(mutex_);
  return min_level_ != LogLevel::Off && level >= min_level_;
}

void Logger::add_sink(LogSink sink) {
  if (!sink) {
    return;
  }
  std::lock_guard<std::mutex> lock(mutex_);
  sinks_.push_back(std::move(sink));
}

void Logger::clear_sinks() {
  std::lock_guard<std::mutex> lock(mutex_);
  sinks_.clear();
}

std::size_t Logger::sink_count() const {
  std::lock_guard<std::mutex> lock(mutex_);
  return sinks_.size();
}

void Logger::log(LogLevel level, std::string_view category, std::string_view message) {
  log(level, category, message, std::chrono::system_clock::now());
}

void Logger::log(LogLevel level, std::string_view category, std::string_view message,
                 std::chrono::system_clock::time_point time) {
  if (level == LogLevel::Off) {
    return;
  }
  std::vector<LogSink> sinks;
  {
    std::lock_guard<std::mutex> lock(mutex_);
    if (min_level_ == LogLevel::Off || level < min_level_ || sinks_.empty()) {
      return;
    }
    sinks = sinks_;
  }
  LogRecord record;
  record.level = level;
  record.category = std::string(category);
  record.message = std::string(message);
  record.time = time;
  for (const LogSink& sink : sinks) {
    if (sink) {
      sink(record);
    }
  }
}

std::shared_ptr<Logger> default_logger() {
  DefaultLoggerState& state = default_logger_state();
  std::lock_guard<std::mutex> lock(state.mutex);
  if (!state.logger) {
    state.logger = make_initial_logger();
  }
  return state.logger;
}

void set_default_logger(std::shared_ptr<Logger> logger) {
  DefaultLoggerState& state = default_logger_state();
  std::lock_guard<std::mutex> lock(state.mutex);
  state.logger = std::move(logger);
}

void log_message(LogLevel level, std::string_view category, std::string_view message) {
  default_logger()->log(level, category, message);
}

}  // namespace dg::core
