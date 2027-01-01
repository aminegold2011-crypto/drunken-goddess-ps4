// p16 agent-38 host-hook trace writer and CLI contract (header-only, C++17).
//
// This header is the small, dependency-free glue that lets a host runtime
// adapter emit canonical `dg-parity-trace-v1` JSONL traces with
// `source: "port"` and expose them through the p16_agent38 runner contract:
//
//   <host> --p16-contract-version
//       prints "1" and exits 0
//   <host> --p16-list-scenarios
//       prints one line per scenario: <scenario>\t<available|unavailable>\t<detail>
//   <host> --p16-emit <scenario> --out <path> [--repo <repo-root>]
//       writes a port trace to <path>; exit 0 ok, 3 unavailable, 1 runtime error,
//       2 usage/unknown scenario
//
// `source` is intentionally fixed to "port" here: a host hook that links the
// actual runtime must never label its output as "original" (which requires a
// real shipping-executable capture) or "synthetic" (used by the recovered
// Python-model reference emitter).
//
// The writer does not depend on any gameplay header, so adapters for search,
// scoring and Fam runtimes can all include it from a standalone translation
// unit (the repo CMake files are intentionally not modified by agent-38).
#pragma once

#include <cerrno>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <limits>
#include <map>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <type_traits>
#include <utility>
#include <vector>

namespace dg::parity::p16_agent38 {

inline constexpr int kContractVersion = 1;
inline constexpr const char* kTraceSchema = "dg-parity-trace-v1";
inline constexpr const char* kHostSource = "port";

struct TraceError : std::runtime_error {
  using std::runtime_error::runtime_error;
};

// ---------------------------------------------------------------------------
// Scalar JSON value (the only value kinds allowed in event.data, state extras,
// score values and summary counters).
// ---------------------------------------------------------------------------

class Scalar {
public:
  enum class Kind { Null, Bool, Int, Double, String };

  Scalar() : kind_(Kind::Null) {}
  Scalar(bool value) : kind_(Kind::Bool), bool_(value) {}

  template <typename T,
            typename = std::enable_if_t<std::is_arithmetic_v<std::decay_t<T>> &&
                                        !std::is_same_v<std::decay_t<T>, bool>>>
  Scalar(T value) {
    if constexpr (std::is_floating_point_v<std::decay_t<T>>) {
      kind_ = Kind::Double;
      double_ = static_cast<double>(value);
    } else {
      kind_ = Kind::Int;
      int_ = static_cast<long long>(value);
    }
  }

  Scalar(const char* value)
      : kind_(Kind::String), string_(value == nullptr ? "" : value) {}
  Scalar(const std::string& value) : kind_(Kind::String), string_(value) {}
  Scalar(std::string&& value)
      : kind_(Kind::String), string_(std::move(value)) {}
  Scalar(std::string_view value) : kind_(Kind::String), string_(value) {}

  static Scalar null() { return Scalar(); }

  Kind kind() const { return kind_; }
  bool is_null() const { return kind_ == Kind::Null; }
  bool as_bool() const { return bool_; }
  long long as_int() const { return int_; }
  double as_double() const { return double_; }
  const std::string& as_string() const { return string_; }

private:
  Kind kind_ = Kind::Null;
  bool bool_ = false;
  long long int_ = 0;
  double double_ = 0.0;
  std::string string_;
};

using Fields = std::vector<std::pair<std::string, Scalar>>;

inline bool is_ascii_alnum(char c) {
  return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
         (c >= '0' && c <= '9');
}

// Mirrors tools/parity/schema.py ID_RE:
// ^[A-Za-z0-9][A-Za-z0-9_.:/-]{0,95}$
inline bool valid_identifier(std::string_view value) {
  if (value.empty() || value.size() > 96) return false;
  if (!is_ascii_alnum(value.front())) return false;
  for (char c : value) {
    if (is_ascii_alnum(c) || c == '_' || c == '.' || c == ':' || c == '/' ||
        c == '-') {
      continue;
    }
    return false;
  }
  return true;
}

// Mirrors tools/parity/schema.py DATA_KEY_RE:
// ^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$
inline bool valid_data_key(std::string_view key) {
  if (key.empty() || key.size() > 64) return false;
  if (!is_ascii_alnum(key.front())) return false;
  for (char c : key) {
    if (is_ascii_alnum(c) || c == '_' || c == '.' || c == '-') continue;
    return false;
  }
  return true;
}

inline std::string json_escape(std::string_view text) {
  std::string out;
  out.reserve(text.size() + 2);
  out.push_back('"');
  for (unsigned char c : text) {
    switch (c) {
      case '"':
        out += "\\\"";
        break;
      case '\\':
        out += "\\\\";
        break;
      case '\b':
        out += "\\b";
        break;
      case '\f':
        out += "\\f";
        break;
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
        if (c < 0x20) {
          char buf[8];
          std::snprintf(buf, sizeof(buf), "\\u%04x", static_cast<unsigned>(c));
          out += buf;
        } else {
          out.push_back(static_cast<char>(c));
        }
        break;
    }
  }
  out.push_back('"');
  return out;
}

inline std::string scalar_to_json(const Scalar& value) {
  switch (value.kind()) {
    case Scalar::Kind::Null:
      return "null";
    case Scalar::Kind::Bool:
      return value.as_bool() ? "true" : "false";
    case Scalar::Kind::Int:
      return std::to_string(value.as_int());
    case Scalar::Kind::Double: {
      const double d = value.as_double();
      if (!std::isfinite(d)) {
        throw TraceError("non-finite double cannot be written to a trace");
      }
      char buf[64];
      std::snprintf(buf, sizeof(buf), "%.17g", d);
      std::string text(buf);
      if (text.find('.') == std::string::npos &&
          text.find('e') == std::string::npos &&
          text.find('E') == std::string::npos) {
        text += ".0";
      }
      return text;
    }
    case Scalar::Kind::String:
      return json_escape(value.as_string());
  }
  throw TraceError("unknown Scalar kind");
}

inline std::string json_object(const std::vector<std::pair<std::string, std::string>>& fields) {
  std::string out = "{";
  bool first = true;
  for (const auto& field : fields) {
    if (!first) out.push_back(',');
    first = false;
    out += json_escape(field.first);
    out.push_back(':');
    out += field.second;
  }
  out.push_back('}');
  return out;
}

inline std::string fields_to_json(const Fields& fields,
                                  const std::vector<std::string>& reserved = {}) {
  std::string out = "{";
  bool first = true;
  for (const auto& field : fields) {
    if (!valid_data_key(field.first)) {
      throw TraceError("invalid field key: " + field.first);
    }
    for (const std::string& name : reserved) {
      if (field.first == name) {
        throw TraceError("field key collides with reserved field: " + field.first);
      }
    }
    for (std::size_t i = 0; i < fields.size(); ++i) {
      for (std::size_t j = i + 1; j < fields.size(); ++j) {
        if (fields[i].first == fields[j].first) {
          throw TraceError("duplicate field key: " + fields[i].first);
        }
      }
    }
    if (!first) out.push_back(',');
    first = false;
    out += json_escape(field.first);
    out.push_back(':');
    out += scalar_to_json(field.second);
  }
  out.push_back('}');
  return out;
}

// ---------------------------------------------------------------------------
// Trace writer
// ---------------------------------------------------------------------------

struct HeaderOptions {
  std::string scenario;
  std::vector<std::string> screens;
  int tick_rate = 60;
  std::string provenance;
  std::string session;
  std::string capture_tool;
  std::string description;
  std::string evidence;
};

class TraceWriter {
public:
  explicit TraceWriter(HeaderOptions options) : options_(std::move(options)) {
    if (!valid_identifier(options_.scenario)) {
      throw TraceError("invalid scenario: " + options_.scenario);
    }
    if (options_.provenance.empty() || options_.provenance.size() > 512) {
      throw TraceError("provenance must be a non-empty string <= 512 chars");
    }
    if (options_.screens.empty()) {
      throw TraceError("header screens must not be empty");
    }
    if (options_.tick_rate < 1 || options_.tick_rate > 1000) {
      throw TraceError("tick_rate must be in [1, 1000]");
    }
    for (const std::string& screen : options_.screens) {
      if (screen.empty()) throw TraceError("empty screen name");
      for (const std::string& seen : options_.screens) {
        (void)seen;
      }
    }
    for (std::size_t i = 0; i < options_.screens.size(); ++i) {
      for (std::size_t j = i + 1; j < options_.screens.size(); ++j) {
        if (options_.screens[i] == options_.screens[j]) {
          throw TraceError("duplicate screen in header: " + options_.screens[i]);
        }
      }
    }
    if (options_.session.size() > 256) throw TraceError("session too long");
    if (options_.capture_tool.size() > 256) throw TraceError("capture_tool too long");
    if (options_.description.size() > 2000) throw TraceError("description too long");
    if (options_.evidence.size() > 4000) throw TraceError("evidence too long");
    build_header();
  }

  long long tick() const { return tick_; }
  long long steps() const { return steps_; }
  long long body_records() const { return body_records_; }

  long long advance_tick() {
    ++tick_;
    ++steps_;
    return tick_;
  }

  void state(const std::string& screen, const std::string& phase,
             const Fields& fields = {}) {
    if (screen.empty() || phase.empty()) {
      throw TraceError("state requires non-empty screen and phase");
    }
    if (!has_screen(screen)) {
      throw TraceError("state screen not in header screens: " + screen);
    }
    for (const auto& field : fields) {
      if (field.first == "from") {
        if (!field.second.is_null() && !has_screen(field.second.as_string())) {
          throw TraceError("state.from not in header screens: " +
                           field.second.as_string());
        }
      }
    }
    append_record("state", fields, {{"screen", json_escape(screen)},
                                    {"phase", json_escape(phase)}});
  }

  void event(const std::string& name, const Fields& data = {}) {
    if (!valid_identifier(name)) {
      throw TraceError("invalid event name: " + name);
    }
    std::vector<std::pair<std::string, std::string>> fields;
    fields.emplace_back("type", json_escape("event"));
    fields.emplace_back("tick", std::to_string(tick_));
    fields.emplace_back("name", json_escape(name));
    if (!data.empty()) {
      fields.emplace_back("data", fields_to_json(data, {"type", "tick", "name"}));
    }
    body_ += json_object(fields);
    body_.push_back('\n');
    ++body_records_;
  }

  void rng(const std::string& stream, unsigned long long value,
           unsigned bits = 32) {
    if (!valid_identifier(stream)) {
      throw TraceError("invalid rng stream: " + stream);
    }
    if (bits < 1 || bits > 64) {
      throw TraceError("rng bits must be in [1, 64]");
    }
    if (bits < 64 && value >= (1ULL << bits)) {
      throw TraceError("rng value does not fit in bits for stream " + stream);
    }
    if (value > static_cast<unsigned long long>(std::numeric_limits<long long>::max())) {
      throw TraceError("rng value exceeds signed JSON integer range");
    }
    const long long draw = rng_draws_[stream]++;
    body_ += json_object({
        {"type", json_escape("rng")},
        {"tick", std::to_string(tick_)},
        {"stream", json_escape(stream)},
        {"draw", std::to_string(draw)},
        {"value", std::to_string(value)},
        {"bits", std::to_string(bits)},
    });
    body_.push_back('\n');
    ++body_records_;
  }

  void score(const std::string& target, const Scalar& value) {
    score_impl(target, value, nullptr, nullptr);
  }

  void score(const std::string& target, const Scalar& value,
             const std::string& reason) {
    score_impl(target, value, nullptr, &reason);
  }

  void score(const std::string& target, const Scalar& value, const Scalar& delta,
             const std::string& reason) {
    score_impl(target, value, &delta, &reason);
  }

  // Finalizes the trace and adds rng_draws/body_records to counters unless the
  // caller already supplied them.
  void finish(const std::string& result, const std::string& final_screen,
              std::map<std::string, Scalar> counters = {}) {
    if (finished_) throw TraceError("trace already finished");
    if (result != "ok" && result != "error" && result != "quit" &&
        result != "timeout") {
      throw TraceError("invalid summary result: " + result);
    }
    if (!has_screen(final_screen)) {
      throw TraceError("summary final_screen not in header screens: " + final_screen);
    }
    if (counters.find("rng_draws") == counters.end()) {
      long long total = 0;
      for (const auto& entry : rng_draws_) total += entry.second;
      counters["rng_draws"] = total;
    }
    if (counters.find("body_records") == counters.end()) {
      counters["body_records"] = body_records_;
    }
    if (counters.size() > 128) {
      throw TraceError("summary counters exceed 128 keys");
    }
    std::string counter_json = "{";
    bool first = true;
    for (const auto& entry : counters) {
      if (!valid_identifier(entry.first)) {
        throw TraceError("invalid counter key: " + entry.first);
      }
      if (!first) counter_json.push_back(',');
      first = false;
      counter_json += json_escape(entry.first);
      counter_json.push_back(':');
      counter_json += scalar_to_json(entry.second);
    }
    counter_json.push_back('}');
    body_ += json_object({
        {"type", json_escape("summary")},
        {"tick", std::to_string(tick_)},
        {"result", json_escape(result)},
        {"final_screen", json_escape(final_screen)},
        {"counters", counter_json},
    });
    body_.push_back('\n');
    finished_ = true;
  }

  std::string text() const {
    if (!finished_) throw TraceError("trace has not been finished (call finish)");
    return header_line_ + body_;
  }

  void write_to(const std::filesystem::path& out_path) const {
    write_text_file_atomic(out_path, text());
  }

  static void write_text_file_atomic(const std::filesystem::path& out_path,
                                     const std::string& text) {
    if (out_path.empty()) throw TraceError("output path is empty");
    std::error_code ec;
    if (out_path.has_parent_path()) {
      std::filesystem::create_directories(out_path.parent_path(), ec);
      if (ec) {
        throw TraceError("cannot create output directory: " + ec.message());
      }
    }
    const std::filesystem::path tmp =
        out_path.string() + ".p16_agent38_tmp";
    {
      std::ofstream stream(tmp, std::ios::binary | std::ios::trunc);
      if (!stream) {
        throw TraceError("cannot open temporary output file: " + tmp.string());
      }
      stream.write(text.data(), static_cast<std::streamsize>(text.size()));
      stream.flush();
      if (!stream) {
        throw TraceError("failed writing temporary output file: " + tmp.string());
      }
    }
    std::filesystem::rename(tmp, out_path, ec);
    if (ec) {
      std::error_code remove_ec;
      std::filesystem::remove(out_path, remove_ec);
      ec.clear();
      std::filesystem::rename(tmp, out_path, ec);
      if (ec) {
        std::filesystem::remove(tmp, remove_ec);
        throw TraceError("cannot move trace into place: " + ec.message());
      }
    }
  }

private:
  bool has_screen(const std::string& screen) const {
    for (const std::string& value : options_.screens) {
      if (value == screen) return true;
    }
    return false;
  }

  void build_header() {
    std::vector<std::pair<std::string, std::string>> fields;
    fields.emplace_back("type", json_escape("header"));
    fields.emplace_back("schema", json_escape(kTraceSchema));
    fields.emplace_back("scenario", json_escape(options_.scenario));
    fields.emplace_back("source", json_escape(kHostSource));
    fields.emplace_back("provenance", json_escape(options_.provenance));
    std::string screens = "[";
    for (std::size_t i = 0; i < options_.screens.size(); ++i) {
      if (i != 0) screens.push_back(',');
      screens += json_escape(options_.screens[i]);
    }
    screens.push_back(']');
    fields.emplace_back("screens", screens);
    fields.emplace_back("tick_rate", std::to_string(options_.tick_rate));
    if (!options_.session.empty()) {
      fields.emplace_back("session", json_escape(options_.session));
    }
    if (!options_.capture_tool.empty()) {
      fields.emplace_back("capture_tool", json_escape(options_.capture_tool));
    }
    if (!options_.description.empty()) {
      fields.emplace_back("description", json_escape(options_.description));
    }
    if (!options_.evidence.empty()) {
      fields.emplace_back("evidence", json_escape(options_.evidence));
    }
    header_line_ = json_object(fields);
    header_line_.push_back('\n');
  }

  void append_record(const std::string& type, const Fields& fields,
                     const std::vector<std::pair<std::string, std::string>>& extra) {
    std::vector<std::pair<std::string, std::string>> out;
    out.emplace_back("type", json_escape(type));
    out.emplace_back("tick", std::to_string(tick_));
    for (const auto& item : extra) out.push_back(item);
    // State fields are limited to schema-allowed optional fields.
    for (const auto& field : fields) {
      if (field.first != "raw" && field.first != "stack_depth" &&
          field.first != "from") {
        throw TraceError("unsupported state field: " + field.first);
      }
      if (!field.second.is_null()) {
        out.emplace_back(field.first, scalar_to_json(field.second));
      }
    }
    body_ += json_object(out);
    body_.push_back('\n');
    ++body_records_;
  }

  void score_impl(const std::string& target, const Scalar& value,
                  const Scalar* delta, const std::string* reason) {
    if (!valid_identifier(target)) {
      throw TraceError("invalid score target: " + target);
    }
    std::vector<std::pair<std::string, std::string>> fields;
    fields.emplace_back("type", json_escape("score"));
    fields.emplace_back("tick", std::to_string(tick_));
    fields.emplace_back("target", json_escape(target));
    fields.emplace_back("value", scalar_to_json(value));
    if (delta != nullptr) fields.emplace_back("delta", scalar_to_json(*delta));
    if (reason != nullptr) {
      if (reason->size() > 128) throw TraceError("score reason too long");
      fields.emplace_back("reason", json_escape(*reason));
    }
    body_ += json_object(fields);
    body_.push_back('\n');
    ++body_records_;
  }

  HeaderOptions options_;
  std::string header_line_;
  std::string body_;
  long long tick_ = 0;
  long long steps_ = 0;
  long long body_records_ = 0;
  bool finished_ = false;
  std::map<std::string, long long> rng_draws_;
};

// ---------------------------------------------------------------------------
// Process-level host CLI contract
// ---------------------------------------------------------------------------

struct HostOptions {
  std::string scenario;
  std::string out_path;
  std::string repo_root;
};

// Emit callback: fills trace_text with a finished, valid port trace.
// Returns false and fills error on runtime failure.
using EmitFn = bool (*)(const HostOptions&, std::string& trace_text,
                        std::string& error);

struct HostScenario {
  std::string scenario;
  bool available = false;
  std::string detail;
  EmitFn emit = nullptr;
};

inline const char* host_cli_usage() {
  return "usage: <host> --p16-contract-version | --p16-list-scenarios | "
         "--p16-emit <scenario> --out <path> [--repo <root>]";
}

inline int run_host_cli(int argc, char** argv,
                        const std::vector<HostScenario>& scenarios) {
  bool want_version = false;
  bool want_list = false;
  std::string emit_scenario;
  std::string out_path;
  std::string repo_root;
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i] == nullptr ? "" : argv[i];
    if (arg == "--help" || arg == "-h") {
      std::cout << host_cli_usage() << "\n";
      return 0;
    } else if (arg == "--p16-contract-version") {
      want_version = true;
    } else if (arg == "--p16-list-scenarios") {
      want_list = true;
    } else if (arg == "--p16-emit") {
      if (i + 1 >= argc) {
        std::cerr << "error: --p16-emit requires a scenario\n"
                  << host_cli_usage() << "\n";
        return 2;
      }
      emit_scenario = argv[++i];
    } else if (arg == "--out") {
      if (i + 1 >= argc) {
        std::cerr << "error: --out requires a path\n"
                  << host_cli_usage() << "\n";
        return 2;
      }
      out_path = argv[++i];
    } else if (arg == "--repo") {
      if (i + 1 >= argc) {
        std::cerr << "error: --repo requires a path\n"
                  << host_cli_usage() << "\n";
        return 2;
      }
      repo_root = argv[++i];
    } else {
      std::cerr << "error: unknown argument '" << arg << "'\n"
                << host_cli_usage() << "\n";
      return 2;
    }
  }
  if (want_version) {
    std::cout << kContractVersion << "\n";
    return 0;
  }
  if (want_list) {
    std::vector<const HostScenario*> sorted;
    sorted.reserve(scenarios.size());
    for (const auto& scenario : scenarios) sorted.push_back(&scenario);
    for (std::size_t i = 0; i < sorted.size(); ++i) {
      for (std::size_t j = i + 1; j < sorted.size(); ++j) {
        if (sorted[j]->scenario < sorted[i]->scenario) {
          std::swap(sorted[i], sorted[j]);
        }
      }
    }
    for (const HostScenario* scenario : sorted) {
      std::cout << scenario->scenario << "\t"
                << (scenario->available ? "available" : "unavailable") << "\t"
                << scenario->detail << "\n";
    }
    return 0;
  }
  if (emit_scenario.empty() || out_path.empty()) {
    std::cerr << "error: --p16-emit and --out are required\n"
              << host_cli_usage() << "\n";
    return 2;
  }
  const HostScenario* found = nullptr;
  for (const auto& scenario : scenarios) {
    if (scenario.scenario == emit_scenario) {
      found = &scenario;
      break;
    }
  }
  if (found == nullptr) {
    std::cerr << "error: unknown scenario '" << emit_scenario << "'\n";
    return 2;
  }
  if (!found->available || found->emit == nullptr) {
    std::cerr << "UNAVAILABLE scenario=" << emit_scenario << ": "
              << found->detail << "\n";
    return 3;
  }
  HostOptions options;
  options.scenario = emit_scenario;
  options.out_path = out_path;
  options.repo_root = repo_root;
  std::string trace_text;
  std::string error;
  try {
    if (!found->emit(options, trace_text, error)) {
      std::cerr << "error: emit failed for " << emit_scenario << ": " << error
                << "\n";
      return 1;
    }
    TraceWriter::write_text_file_atomic(std::filesystem::path(out_path),
                                        trace_text);
  } catch (const std::exception& exc) {
    std::cerr << "error: emit failed for " << emit_scenario << ": "
              << exc.what() << "\n";
    return 1;
  }
  return 0;
}

}  // namespace dg::parity::p16_agent38
