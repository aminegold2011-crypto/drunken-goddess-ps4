// Standalone PS4 device validation probe (task s15).
//
// The probe is one executable target built for host and PS4:
//   * host build: --mode offline (default) exercises the real audio/input/video
//     state machines against probe-local fakes and emits marker-safe "probe:"
//     lines. --mode device is refused (no console backends in host builds).
//   * PS4 build: --mode device (default) drives the real OpenOrbis AudioOut,
//     scePad/UserService and VideoOut/direct-memory backends and emits the
//     canonical subsystem evidence lines consumed by device_run.py/probe_run.py.
//   * --mode offline on PS4 runs structural checks only (no SDK calls).
#pragma once

#include <cstdint>
#include <string>
#include <vector>

namespace dg::probe {

enum class ProbeMode : std::uint8_t {
  Offline = 0,
  Device = 1,
  Auto = 2,
};

const char* probeModeName(ProbeMode mode) noexcept;

// Compile-time capability: true only for PS4 builds carrying the real Orbis
// backends (DG_PROBE_DEVICE_BACKENDS=1).
bool deviceModeSupported() noexcept;

// Auto -> Device on PS4 payload builds, Offline on host builds.
ProbeMode resolveProbeMode(ProbeMode requested) noexcept;

struct ProbeOptions {
  ProbeMode mode = ProbeMode::Auto;
  bool skipVideo = false;
};

struct ProbeMetric {
  std::string name;
  std::string value;
};

struct ProbeCheck {
  std::string name;      // "audio", "pad", "video" or "cleanup"
  bool executed = false;
  bool skipped = false;
  bool passed = false;
  std::string detail;
  std::vector<ProbeMetric> metrics;
};

struct ProbeResult {
  std::string schema = "dgps4.probe.v1";
  ProbeMode requestedMode = ProbeMode::Offline;
  std::string mode;  // "offline" or "device"
  std::string platform;
  bool deviceBackends = false;
  bool skipVideo = false;
  bool passed = false;
  std::string error;
  std::vector<ProbeCheck> checks;
  std::vector<std::string> lines;  // emitted log/protocol lines
};

// Runs the selected probe. `options.mode` must be resolved (not Auto) unless
// caller resolved it first; runProbe treats Auto as resolveProbeMode().
ProbeResult runProbe(const ProbeOptions& options);

// Deterministic text report (same lines as result.lines, LF terminated by
// caller) and deterministic JSON report. Offline reports never contain the
// canonical device evidence triggers (see probe_run.py / device_run.py).
std::vector<std::string> renderTextLines(const ProbeResult& result);
std::string renderJson(const ProbeResult& result);

// Replaces characters that could forge a subsystem/evidence marker in a
// free-form failure reason. Keeps ASCII [A-Za-z0-9 ._/-]; everything else
// (including ':' and '=') becomes '_'. Empty input becomes "unknown".
std::string sanitizeReason(const std::string& reason);

}  // namespace dg::probe
