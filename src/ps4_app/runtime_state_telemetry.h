// Real-flow state telemetry observer for the PS4 runtime entry (p28 helper).
//
// The p28 entry drives the recovered game flow
//   boot -> title -> menu -> bar -> search -> result -> pause/settings ->
//   save/load
// and must emit real state telemetry instead of the s12 black-frame shell.
// This module is the host-testable observer that turns state transitions into
// structured, single-line telemetry records:
//
//   STATE seq=<n> name=<state> prev=<prev> trigger=<token> detail=<token|->
//         frame=<n> elapsed_ms=<m> dwell_ms=<m> visits=<v> coverage=<c>/<total>
//   STATE_SUMMARY transitions=<n> coverage=<c>/<total> missing=<a,b|none>
//         current=<state> elapsed_ms=<m> visits=<state:n,...|none>
//
// Records are emitted through dg::core::Telemetry::log(Info, "telemetry", ...)
// so they share the standard "<UTC> [INFO] telemetry: ..." grammar parsed by
// scripts/ps4/device/telemetry_check.py (which ignores unknown message
// prefixes) and are echoed to the stderr/Klog sink configured by AppTelemetry.
//
// No PS4 SDK headers are included; the observer is built on every target and
// deterministic host tests inject a fake monotonic clock.
#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <string>
#include <string_view>
#include <vector>

namespace dg::core {
class Telemetry;
}

namespace dg::ps4app {

// Canonical real-flow states. `None` is the initial/unknown state and `Count`
// is a sentinel; the nine states between them cover the wave-5 p28 flow.
enum class RuntimeFlowState : std::uint8_t {
  None = 0,
  Boot,
  Title,
  Menu,
  Bar,
  Search,
  Result,
  Pause,
  Settings,
  SaveLoad,
  Count,
};

constexpr std::size_t kRuntimeFlowStateCount =
    static_cast<std::size_t>(RuntimeFlowState::Count) - 1u;

// Canonical lowercase record names: "none", "boot", "title", "menu", "bar",
// "search", "result", "pause", "settings", "save_load" ("count" for Count).
const char* runtimeFlowStateName(RuntimeFlowState state) noexcept;

// Parses canonical names; also accepts "saveload", "save-load" and
// "save/load" for SaveLoad. Returns false and leaves *out untouched on failure
// (including null `out`).
bool parseRuntimeFlowState(std::string_view name,
                           RuntimeFlowState* out) noexcept;

// Escapes an arbitrary trigger/detail into a single KV-safe token: characters
// outside [A-Za-z0-9_.:/-] become '_'. Empty input yields `fallback`.
std::string sanitizeFlowToken(std::string_view text,
                              std::string_view fallback);

struct RuntimeStateEvent {
  std::uint64_t sequence = 0;  // 1-based transition counter
  RuntimeFlowState state = RuntimeFlowState::None;
  RuntimeFlowState previous = RuntimeFlowState::None;
  std::string trigger;   // sanitized token
  std::string detail;    // sanitized token ("" when not supplied)
  std::uint64_t frame = 0;
  std::uint64_t elapsed_ms = 0;  // since observer construction
  std::uint64_t dwell_ms = 0;    // spent in `previous` (0 on first entry)
  std::uint64_t visits = 0;      // entries into `state` so far
  std::uint64_t coverage = 0;    // distinct canonical states visited so far
  std::string line;              // formatted "STATE ..." message
};

// Formats the "STATE ..." message (without the log prefix). `detail` is
// already sanitized; an empty detail is written as "-".
std::string formatRuntimeStateLine(const RuntimeStateEvent& event);

class RuntimeStateTelemetry {
 public:
  using Clock = std::function<std::uint64_t()>;  // monotonic nanoseconds
  using Sink = std::function<void(const RuntimeStateEvent&)>;

  // `telemetry` may be null (records are still kept for the sink/accessors).
  // An empty `clock` uses dg::platform::monotonicNanos().
  explicit RuntimeStateTelemetry(dg::core::Telemetry* telemetry = nullptr,
                                 Clock clock = {});
  ~RuntimeStateTelemetry();

  RuntimeStateTelemetry(const RuntimeStateTelemetry&) = delete;
  RuntimeStateTelemetry& operator=(const RuntimeStateTelemetry&) = delete;

  void bindTelemetry(dg::core::Telemetry* telemetry) noexcept {
    telemetry_ = telemetry;
  }
  dg::core::Telemetry* telemetry() const noexcept { return telemetry_; }
  void setSink(Sink sink) { sink_ = std::move(sink); }

  // Records a transition to `state`. Returns false (and emits nothing) when
  // `state` is None/Count or equals the current state.
  bool enter(RuntimeFlowState state, std::string_view trigger,
             std::string_view detail = {}, std::uint64_t frame = 0);

  // Emits the STATE_SUMMARY record once. Returns false if already finished.
  bool finish(std::uint64_t frame = 0);

  RuntimeFlowState current() const noexcept { return current_; }
  // State occupied immediately before current() (None on the first entry).
  RuntimeFlowState previous() const noexcept { return previous_; }
  std::uint64_t transitions() const noexcept { return transitions_; }
  std::uint64_t visits(RuntimeFlowState state) const noexcept;
  bool visited(RuntimeFlowState state) const noexcept {
    return visits(state) > 0;
  }
  std::uint64_t coverage() const noexcept { return coverage_; }
  bool fullFlowCovered() const noexcept {
    return coverage_ == kRuntimeFlowStateCount;
  }
  // Canonical-order comma separated list of unvisited states ("none" if all
  // were visited).
  std::string missingStates() const;
  bool finished() const noexcept { return finished_; }
  std::uint64_t elapsedMs() const noexcept;
  const RuntimeStateEvent* lastEvent() const noexcept;
  const std::vector<RuntimeStateEvent>& events() const noexcept {
    return events_;
  }
  const std::string& summaryLine() const noexcept { return summary_line_; }

  // Formatted "STATE_SUMMARY ..." message for the current counters.
  std::string makeSummaryLine() const;

 private:
  std::uint64_t nowNanos() const;
  RuntimeFlowState previous_ = RuntimeFlowState::None;  // before current
  RuntimeFlowState current_ = RuntimeFlowState::None;
  std::vector<RuntimeStateEvent> events_;
  std::uint64_t state_visits_[kRuntimeFlowStateCount] = {};
  std::uint64_t transitions_ = 0;
  std::uint64_t coverage_ = 0;
  std::uint64_t start_nanos_ = 0;
  std::uint64_t last_transition_nanos_ = 0;
  std::uint64_t summary_frame_ = 0;
  bool has_transition_ = false;
  bool finished_ = false;
  std::string summary_line_;
  Clock clock_;
  dg::core::Telemetry* telemetry_ = nullptr;
  Sink sink_;
};

}  // namespace dg::ps4app
