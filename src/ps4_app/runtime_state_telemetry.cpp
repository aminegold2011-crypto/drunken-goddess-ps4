#include "ps4_app/runtime_state_telemetry.h"

#include <string>
#include <utility>

#include "core/telemetry.h"
#include "platform/timer.h"

namespace dg::ps4app {
namespace {

bool isCanonicalState(RuntimeFlowState state) noexcept {
  return state != RuntimeFlowState::None &&
         state != RuntimeFlowState::Count &&
         static_cast<std::size_t>(state) <
             static_cast<std::size_t>(RuntimeFlowState::Count);
}

std::size_t stateIndex(RuntimeFlowState state) noexcept {
  return static_cast<std::size_t>(state) - 1u;
}

RuntimeFlowState stateAt(std::size_t index) noexcept {
  return static_cast<RuntimeFlowState>(index + 1u);
}

bool isTokenChar(unsigned char ch) noexcept {
  const bool alpha = (ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z');
  const bool digit = ch >= '0' && ch <= '9';
  const bool extra = ch == '_' || ch == '.' || ch == ':' || ch == '/' ||
                     ch == '-';
  return alpha || digit || extra;
}

}  // namespace

const char* runtimeFlowStateName(RuntimeFlowState state) noexcept {
  switch (state) {
    case RuntimeFlowState::None:
      return "none";
    case RuntimeFlowState::Boot:
      return "boot";
    case RuntimeFlowState::Title:
      return "title";
    case RuntimeFlowState::Menu:
      return "menu";
    case RuntimeFlowState::Bar:
      return "bar";
    case RuntimeFlowState::Search:
      return "search";
    case RuntimeFlowState::Result:
      return "result";
    case RuntimeFlowState::Pause:
      return "pause";
    case RuntimeFlowState::Settings:
      return "settings";
    case RuntimeFlowState::SaveLoad:
      return "save_load";
    case RuntimeFlowState::Count:
      return "count";
  }
  return "unknown";
}

bool parseRuntimeFlowState(std::string_view name,
                           RuntimeFlowState* out) noexcept {
  if (out == nullptr) {
    return false;
  }
  RuntimeFlowState parsed = RuntimeFlowState::None;
  if (name == "none") {
    parsed = RuntimeFlowState::None;
  } else if (name == "boot") {
    parsed = RuntimeFlowState::Boot;
  } else if (name == "title") {
    parsed = RuntimeFlowState::Title;
  } else if (name == "menu") {
    parsed = RuntimeFlowState::Menu;
  } else if (name == "bar") {
    parsed = RuntimeFlowState::Bar;
  } else if (name == "search") {
    parsed = RuntimeFlowState::Search;
  } else if (name == "result") {
    parsed = RuntimeFlowState::Result;
  } else if (name == "pause") {
    parsed = RuntimeFlowState::Pause;
  } else if (name == "settings") {
    parsed = RuntimeFlowState::Settings;
  } else if (name == "save_load" || name == "saveload" ||
             name == "save-load" || name == "save/load") {
    parsed = RuntimeFlowState::SaveLoad;
  } else {
    return false;
  }
  *out = parsed;
  return true;
}

std::string sanitizeFlowToken(std::string_view text,
                              std::string_view fallback) {
  if (text.empty()) {
    return std::string(fallback);
  }
  std::string out;
  out.reserve(text.size());
  for (const char raw : text) {
    const unsigned char ch = static_cast<unsigned char>(raw);
    out.push_back(isTokenChar(ch) ? static_cast<char>(ch) : '_');
  }
  if (out.empty()) {
    return std::string(fallback);
  }
  return out;
}

std::string formatRuntimeStateLine(const RuntimeStateEvent& event) {
  std::string out;
  out.reserve(160 + event.line.size());
  out += "STATE seq=";
  out += std::to_string(event.sequence);
  out += " name=";
  out += runtimeFlowStateName(event.state);
  out += " prev=";
  out += runtimeFlowStateName(event.previous);
  out += " trigger=";
  out += event.trigger.empty() ? std::string("unspecified") : event.trigger;
  out += " detail=";
  out += event.detail.empty() ? std::string("-") : event.detail;
  out += " frame=";
  out += std::to_string(event.frame);
  out += " elapsed_ms=";
  out += std::to_string(event.elapsed_ms);
  out += " dwell_ms=";
  out += std::to_string(event.dwell_ms);
  out += " visits=";
  out += std::to_string(event.visits);
  out += " coverage=";
  out += std::to_string(event.coverage);
  out += "/";
  out += std::to_string(kRuntimeFlowStateCount);
  return out;
}

RuntimeStateTelemetry::RuntimeStateTelemetry(dg::core::Telemetry* telemetry,
                                             Clock clock)
    : clock_(std::move(clock)), telemetry_(telemetry) {
  start_nanos_ = nowNanos();
  last_transition_nanos_ = start_nanos_;
}

RuntimeStateTelemetry::~RuntimeStateTelemetry() = default;

std::uint64_t RuntimeStateTelemetry::nowNanos() const {
  if (clock_) {
    return clock_();
  }
  return dg::platform::monotonicNanos();
}

std::uint64_t RuntimeStateTelemetry::visits(RuntimeFlowState state) const
    noexcept {
  if (!isCanonicalState(state)) {
    return 0;
  }
  return state_visits_[stateIndex(state)];
}

std::uint64_t RuntimeStateTelemetry::elapsedMs() const noexcept {
  const std::uint64_t now = nowNanos();
  return now >= start_nanos_ ? (now - start_nanos_) / 1000000ULL : 0ULL;
}

const RuntimeStateEvent* RuntimeStateTelemetry::lastEvent() const noexcept {
  if (events_.empty()) {
    return nullptr;
  }
  return &events_.back();
}

bool RuntimeStateTelemetry::enter(RuntimeFlowState state,
                                  std::string_view trigger,
                                  std::string_view detail,
                                  std::uint64_t frame) {
  if (!isCanonicalState(state) || state == current_) {
    return false;
  }

  const std::uint64_t now = nowNanos();
  const std::uint64_t elapsed_ns = now >= start_nanos_ ? now - start_nanos_ : 0;
  const std::uint64_t dwell_ns =
      has_transition_ && now >= last_transition_nanos_
          ? now - last_transition_nanos_
          : 0;

  RuntimeStateEvent event;
  event.sequence = ++transitions_;
  event.previous = current_;
  event.state = state;
  event.trigger = sanitizeFlowToken(trigger, "unspecified");
  event.detail = sanitizeFlowToken(detail, "");
  event.frame = frame;
  event.elapsed_ms = elapsed_ns / 1000000ULL;
  event.dwell_ms = dwell_ns / 1000000ULL;

  const std::size_t index = stateIndex(state);
  if (state_visits_[index] == 0) {
    ++coverage_;
  }
  event.visits = ++state_visits_[index];
  event.coverage = coverage_;
  event.line = formatRuntimeStateLine(event);

  previous_ = current_;
  current_ = state;
  has_transition_ = true;
  last_transition_nanos_ = now;

  events_.push_back(event);
  if (telemetry_ != nullptr) {
    (void)telemetry_->log(dg::core::LogLevel::Info, "telemetry", event.line);
  }
  if (sink_) {
    sink_(event);
  }
  return true;
}

std::string RuntimeStateTelemetry::missingStates() const {
  std::string out;
  for (std::size_t i = 0; i < kRuntimeFlowStateCount; ++i) {
    if (state_visits_[i] != 0) {
      continue;
    }
    if (!out.empty()) {
      out += ",";
    }
    out += runtimeFlowStateName(stateAt(i));
  }
  if (out.empty()) {
    return "none";
  }
  return out;
}

std::string RuntimeStateTelemetry::makeSummaryLine() const {
  std::string out;
  out.reserve(160);
  out += "STATE_SUMMARY transitions=";
  out += std::to_string(transitions_);
  out += " coverage=";
  out += std::to_string(coverage_);
  out += "/";
  out += std::to_string(kRuntimeFlowStateCount);
  out += " missing=";
  out += missingStates();
  out += " current=";
  out += runtimeFlowStateName(current_);
  out += " frame=";
  out += std::to_string(summary_frame_);
  out += " elapsed_ms=";
  out += std::to_string(elapsedMs());
  out += " visits=";
  bool any = false;
  for (std::size_t i = 0; i < kRuntimeFlowStateCount; ++i) {
    if (state_visits_[i] == 0) {
      continue;
    }
    if (any) {
      out += ",";
    }
    out += runtimeFlowStateName(stateAt(i));
    out += ":";
    out += std::to_string(state_visits_[i]);
    any = true;
  }
  if (!any) {
    out += "none";
  }
  return out;
}

bool RuntimeStateTelemetry::finish(std::uint64_t frame) {
  if (finished_) {
    return false;
  }
  finished_ = true;
  summary_frame_ = frame;
  summary_line_ = makeSummaryLine();
  if (telemetry_ != nullptr) {
    (void)telemetry_->log(dg::core::LogLevel::Info, "telemetry",
                          summary_line_);
  }
  return true;
}

}  // namespace dg::ps4app
