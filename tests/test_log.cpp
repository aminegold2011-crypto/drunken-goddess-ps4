#include <chrono>
#include <memory>
#include <sstream>
#include <string>
#include <vector>

#include "core/log.h"
#include "test_framework.h"

using namespace dg::core;

TEST_CASE("log.level_names_and_parsing") {
  CHECK_EQ(std::string(log_level_name(LogLevel::Trace)), "TRACE");
  CHECK_EQ(std::string(log_level_name(LogLevel::Debug)), "DEBUG");
  CHECK_EQ(std::string(log_level_name(LogLevel::Info)), "INFO");
  CHECK_EQ(std::string(log_level_name(LogLevel::Warn)), "WARN");
  CHECK_EQ(std::string(log_level_name(LogLevel::Error)), "ERROR");
  CHECK_EQ(std::string(log_level_name(LogLevel::Fatal)), "FATAL");
  CHECK_EQ(std::string(log_level_name(LogLevel::Off)), "OFF");

  const auto debug = parse_log_level("debug");
  REQUIRE(debug.has_value());
  CHECK(*debug == LogLevel::Debug);

  const auto upper_warn = parse_log_level("WARN");
  REQUIRE(upper_warn.has_value());
  CHECK(*upper_warn == LogLevel::Warn);

  const auto mixed_fatal = parse_log_level("Fatal");
  REQUIRE(mixed_fatal.has_value());
  CHECK(*mixed_fatal == LogLevel::Fatal);

  const auto off = parse_log_level("off");
  REQUIRE(off.has_value());
  CHECK(*off == LogLevel::Off);

  CHECK(!parse_log_level("").has_value());
  CHECK(!parse_log_level("warning").has_value());
  CHECK(!parse_log_level("info ").has_value());
  CHECK(!parse_log_level(" info").has_value());
  CHECK(!parse_log_level("bogus").has_value());
}

TEST_CASE("log.timestamp_and_record_format") {
  const auto epoch = std::chrono::system_clock::time_point{};
  CHECK_EQ(format_timestamp_utc(epoch), "1970-01-01T00:00:00Z");

  const auto known = std::chrono::system_clock::time_point{std::chrono::seconds{1700000000}};
  CHECK_EQ(format_timestamp_utc(known), "2023-11-14T22:13:20Z");

  LogRecord record;
  record.level = LogLevel::Info;
  record.category = "core";
  record.message = "hello";
  record.time = epoch;
  CHECK_EQ(format_log_record(record), "1970-01-01T00:00:00Z [INFO ] core: hello");

  record.level = LogLevel::Error;
  record.category = "net";
  record.message = "boom";
  CHECK_EQ(format_log_record(record), "1970-01-01T00:00:00Z [ERROR] net: boom");

  record.level = LogLevel::Warn;
  record.category.clear();
  record.message = "bare";
  CHECK_EQ(format_log_record(record), "1970-01-01T00:00:00Z [WARN ] bare");
}

TEST_CASE("log.logger_filtering_and_sinks") {
  Logger logger(LogLevel::Warn);
  CHECK(logger.min_level() == LogLevel::Warn);
  CHECK(!logger.enabled(LogLevel::Trace));
  CHECK(!logger.enabled(LogLevel::Info));
  CHECK(logger.enabled(LogLevel::Warn));
  CHECK(logger.enabled(LogLevel::Fatal));
  CHECK(!logger.enabled(LogLevel::Off));

  std::vector<LogRecord> records;
  logger.add_sink([&records](const LogRecord& record) { records.push_back(record); });
  int second_sink_calls = 0;
  logger.add_sink([&second_sink_calls](const LogRecord&) { ++second_sink_calls; });
  CHECK_EQ(logger.sink_count(), static_cast<std::size_t>(2));

  const auto fixed_time = std::chrono::system_clock::time_point{std::chrono::seconds{123}};
  logger.log(LogLevel::Trace, "t", "trace", fixed_time);
  logger.log(LogLevel::Debug, "t", "debug", fixed_time);
  logger.log(LogLevel::Info, "t", "info", fixed_time);
  logger.log(LogLevel::Warn, "t", "warn", fixed_time);
  logger.log(LogLevel::Error, "t", "error", fixed_time);
  logger.log(LogLevel::Off, "t", "off", fixed_time);
  logger.log(LogLevel::Fatal, "t", "fatal", fixed_time);

  REQUIRE(records.size() == static_cast<std::size_t>(3));
  CHECK(records[0].level == LogLevel::Warn);
  CHECK_EQ(records[0].category, "t");
  CHECK_EQ(records[0].message, "warn");
  CHECK(records[0].time == fixed_time);
  CHECK(records[1].level == LogLevel::Error);
  CHECK_EQ(records[1].message, "error");
  CHECK(records[2].level == LogLevel::Fatal);
  CHECK_EQ(records[2].message, "fatal");
  CHECK_EQ(second_sink_calls, 3);

  logger.set_min_level(LogLevel::Off);
  CHECK(logger.min_level() == LogLevel::Off);
  CHECK(!logger.enabled(LogLevel::Fatal));
  logger.log(LogLevel::Fatal, "t", "suppressed", fixed_time);
  CHECK_EQ(second_sink_calls, 3);

  logger.set_min_level(LogLevel::Trace);
  CHECK(logger.enabled(LogLevel::Trace));
  logger.clear_sinks();
  CHECK_EQ(logger.sink_count(), static_cast<std::size_t>(0));
  logger.log(LogLevel::Fatal, "t", "no sink", fixed_time);
  CHECK_EQ(second_sink_calls, 3);

  logger.add_sink({});
  CHECK_EQ(logger.sink_count(), static_cast<std::size_t>(0));
}

TEST_CASE("log.stream_sink") {
  std::ostringstream out;
  Logger logger(LogLevel::Info);
  logger.add_sink(make_stream_sink(out));
  logger.log(LogLevel::Info, "core", "hello", std::chrono::system_clock::time_point{});
  CHECK_EQ(out.str(), "1970-01-01T00:00:00Z [INFO ] core: hello\n");
}

TEST_CASE("log.default_logger_roundtrip") {
  const auto original = default_logger();
  REQUIRE(original != nullptr);

  auto captured = std::make_shared<Logger>(LogLevel::Trace);
  std::vector<LogRecord> records;
  captured->add_sink([&records](const LogRecord& record) { records.push_back(record); });
  set_default_logger(captured);
  CHECK(default_logger() == captured);

  log_trace("unit", "trace message");
  log_debug("unit", "debug message");
  log_info("unit", "info message");
  log_warn("unit", "warn message");
  log_error("unit", "error message");
  log_fatal("unit", "fatal message");

  set_default_logger(original);
  CHECK(default_logger() == original);

  REQUIRE(records.size() == static_cast<std::size_t>(6));
  CHECK(records.front().level == LogLevel::Trace);
  CHECK_EQ(records.front().category, "unit");
  CHECK_EQ(records.front().message, "trace message");
  CHECK(records.back().level == LogLevel::Fatal);
  CHECK_EQ(records.back().message, "fatal message");

  set_default_logger(nullptr);
  const auto restored = default_logger();
  CHECK(restored != nullptr);
  CHECK(restored != captured);
  set_default_logger(original);
}
