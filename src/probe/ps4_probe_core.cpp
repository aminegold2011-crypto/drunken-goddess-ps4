// Standalone PS4 device validation probe core (task s15).
//
// Host builds exercise the real audio/input/video state machines against
// probe-local fakes and emit marker-safe "probe:" lines. PS4 builds with
// DG_PROBE_DEVICE_BACKENDS=1 drive the real OpenOrbis backends and emit the
// canonical evidence lines consumed by device_run.py/probe_run.py.
#include "probe/ps4_probe_core.hpp"

#include <cstdint>
#include <string>
#include <vector>

#include "dg/audio/ps4_audio_runtime.hpp"
#include "input/ps4_input_core.hpp"
#include "input/ps4_pad_hook.hpp"
#include "video/ps4_videoout.h"

#if !defined(__ORBIS__)
#include "probe/ps4_probe_host_fakes.hpp"
#endif

#if defined(DG_PROBE_DEVICE_BACKENDS) && DG_PROBE_DEVICE_BACKENDS
#include <atomic>

#include "input/ps4_input_integration.hpp"
#include "input/ps4_input_sce.hpp"
#include "input/ps4_user_service_sce.hpp"
#include "platform/timer.h"
#include "video/ps4_videoout_orbis.h"
#endif

namespace dg::probe {
namespace {

#if defined(__ORBIS__) || (defined(DG_PROBE_DEVICE_BACKENDS) && DG_PROBE_DEVICE_BACKENDS)
std::string num(std::uint64_t value) { return std::to_string(value); }
#endif

const char* platformName() noexcept {
#if defined(__ORBIS__)
  return "ps4-orbis";
#elif defined(_WIN32)
  return "windows-host";
#elif defined(__APPLE__)
  return "macos-host";
#else
  return "linux-host";
#endif
}

std::string joinMetrics(const std::vector<ProbeMetric>& metrics) {
  std::string out;
  for (const ProbeMetric& metric : metrics) {
    if (!out.empty()) {
      out += ' ';
    }
    out += sanitizeReason(metric.name);
    out += '=';
    out += sanitizeReason(metric.value);
  }
  return out;
}

void appendDetail(std::string* line, const std::string& detail) {
  if (!detail.empty()) {
    *line += " detail=";
    *line += sanitizeReason(detail);
  }
}

// ---------------------------------------------------------------------------
// Portable structural checks (used by offline mode on PS4 builds, where the
// host fakes are not compiled; no SDK calls).
// ---------------------------------------------------------------------------

#if defined(__ORBIS__)
std::string hex32(std::uint32_t value) {
  static const char* kHex = "0123456789abcdef";
  std::string out = "0x";
  for (int shift = 28; shift >= 0; shift -= 4) {
    out.push_back(kHex[(value >> shift) & 0xFu]);
  }
  return out;
}

ProbeCheck structuralAudioCheck() {
  ProbeCheck check;
  check.name = "audio";
  check.executed = true;
  const audio::AudioSpec requested{audio::kPs4AudioOutSampleRate,
                                   audio::kPs4AudioOutChannels};
  const audio::Ps4AudioNegotiationResult negotiation =
      audio::negotiatePs4AudioOutput(requested);
  const bool ok = negotiation.accepted &&
                  negotiation.match == audio::Ps4AudioSpecMatch::Exact &&
                  negotiation.device.sampleRate ==
                      audio::kPs4AudioOutSampleRate &&
                  negotiation.device.channels == audio::kPs4AudioOutChannels &&
                  !negotiation.needsRateConversion &&
                  !negotiation.needsChannelConversion &&
                  audio::kPs4AudioOutSampleRate == 48000u &&
                  audio::kPs4AudioOutChannels == 2u;
  check.passed = ok;
  check.detail = ok ? "structural 48000 Hz stereo negotiation exact"
                    : "structural audio negotiation mismatch";
  check.metrics.push_back({"sample_rate", num(negotiation.device.sampleRate)});
  check.metrics.push_back(
      {"channels", num(static_cast<std::uint64_t>(negotiation.device.channels))});
  check.metrics.push_back({"exact", negotiation.accepted ? "1" : "0"});
  return check;
}

ProbeCheck structuralPadCheck() {
  ProbeCheck check;
  check.name = "pad";
  check.executed = true;
  const input::Ps4PadLayout& layout = input::ps4_default_layout();
  input::Ps4PadSample cross;
  cross.connected = true;
  cross.buttons = layout.cross;
  const input::GamepadState cross_state =
      input::ps4_pad_sample_to_gamepad(cross, layout);
  input::Ps4PadSample circle;
  circle.connected = true;
  circle.buttons = layout.circle;
  const input::GamepadState circle_state =
      input::ps4_pad_sample_to_gamepad(circle, layout);
  const bool ok = layout.cross != 0u && layout.circle != 0u &&
                  layout.cross != layout.circle && cross_state.connected &&
                  cross_state.is_down(input::PadButton::ButtonA) &&
                  !cross_state.is_down(input::PadButton::ButtonB) &&
                  circle_state.connected &&
                  circle_state.is_down(input::PadButton::ButtonB) &&
                  !circle_state.is_down(input::PadButton::ButtonA);
  check.passed = ok;
  check.detail = ok ? "structural DS4 Cross/Circle conversion exact"
                    : "structural DS4 button layout mismatch";
  check.metrics.push_back({"cross_mask", hex32(layout.cross)});
  check.metrics.push_back({"circle_mask", hex32(layout.circle)});
  check.metrics.push_back({"mapped", ok ? "1" : "0"});
  return check;
}

ProbeCheck structuralVideoCheck() {
  ProbeCheck check;
  check.name = "video";
  check.executed = true;
  video::Ps4VideoOutBufferLayout layout;
  std::string error;
  const bool layout_ok = video::computePs4VideoOutBufferLayout(
      1280, 720, 3, 0, &layout, &error);
  const std::uint32_t word =
      video::packRgba8ToPs4VideoOutWord(0x12u, 0x34u, 0x56u);
  const std::uint32_t expected =
      0x80000000u | (0x12u << 16) | (0x34u << 8) | 0x56u;
  const bool ok = layout_ok && layout.width == 1280u && layout.height == 720u &&
                  layout.bufferCount == 3u &&
                  layout.frameBytes == 1280ull * 720ull * 4ull &&
                  layout.totalBytes == layout.frameBytes * 3ull &&
                  word == expected;
  check.passed = ok;
  check.detail = ok ? "structural 720p triple-buffer layout and pixel encoding"
                    : "structural video layout or pixel encoding mismatch";
  if (layout_ok) {
    check.metrics.push_back({"width", num(layout.width)});
    check.metrics.push_back({"height", num(layout.height)});
    check.metrics.push_back({"buffers", num(layout.bufferCount)});
    check.metrics.push_back({"frame_bytes", num(layout.frameBytes)});
    check.metrics.push_back({"total_bytes", num(layout.totalBytes)});
  }
  return check;
}
#endif  // __ORBIS__

// ---------------------------------------------------------------------------
// Host offline checks (probe-local fakes over the real state machines)
// ---------------------------------------------------------------------------

#if !defined(__ORBIS__)
ProbeCheck toCheck(const char* name, const host::HostComponentResult& result) {
  ProbeCheck check;
  check.name = name;
  check.executed = true;
  check.passed = result.passed;
  check.detail = result.detail;
  check.metrics = result.metrics;
  return check;
}

void runOfflineHost(const ProbeOptions& options, ProbeResult* result) {
  const host::HostComponentResult audio = host::runHostAudioCheck();
  ProbeCheck audio_check = toCheck("audio", audio);
  ProbeCheck video_check;
  bool cleanup_ok = audio.cleanupOk;

  const host::HostComponentResult pad = host::runHostPadCheck();
  ProbeCheck pad_check = toCheck("pad", pad);
  cleanup_ok = cleanup_ok && pad.cleanupOk;

  if (options.skipVideo) {
    video_check.name = "video";
    video_check.executed = false;
    video_check.skipped = true;
    video_check.passed = false;
    video_check.detail = "skipped by flag";
  } else {
    const host::HostComponentResult video = host::runHostVideoCheck();
    video_check = toCheck("video", video);
    cleanup_ok = cleanup_ok && video.cleanupOk;
  }

  ProbeCheck cleanup_check;
  cleanup_check.name = "cleanup";
  cleanup_check.executed = true;
  cleanup_check.passed = cleanup_ok;
  cleanup_check.detail =
      cleanup_ok ? "host fake resources released" : "host fake teardown incomplete";
  cleanup_check.metrics.push_back({"resources_held", cleanup_ok ? "0" : "1"});

  result->checks.push_back(audio_check);
  result->checks.push_back(pad_check);
  result->checks.push_back(video_check);
  result->checks.push_back(cleanup_check);

  bool all_ok = true;
  for (const ProbeCheck& check : result->checks) {
    if (check.skipped) {
      continue;
    }
    if (!check.executed || !check.passed) {
      all_ok = false;
    }
  }
  result->passed = all_ok;
  if (!all_ok) {
    result->error = "offline checks failed";
  }

  result->lines.push_back("probe: schema=" + result->schema);
  result->lines.push_back("probe: mode=offline platform=" +
                          std::string(platformName()) + " device_backends=0 skip_video=" +
                          (options.skipVideo ? "1" : "0"));
  for (const ProbeCheck& check : result->checks) {
    std::string line = "probe: offline ";
    line += check.name;
    if (check.skipped) {
      line += " SKIPPED";
    } else if (check.passed) {
      line += " PASS";
    } else {
      line += " FAIL";
    }
    appendDetail(&line, check.detail);
    const std::string metrics = joinMetrics(check.metrics);
    if (!metrics.empty()) {
      line += ' ';
      line += metrics;
    }
    result->lines.push_back(line);
  }
  if (result->passed) {
    result->lines.push_back("probe: RESULT PASS");
  } else {
    result->lines.push_back("probe: RESULT FAIL reason=" +
                            sanitizeReason(result->error));
  }
}
#endif

#if defined(__ORBIS__)
void runOfflineStructural(const ProbeOptions& options, ProbeResult* result) {
  result->checks.push_back(structuralAudioCheck());
  result->checks.push_back(structuralPadCheck());
  ProbeCheck video_check;
  if (options.skipVideo) {
    video_check.name = "video";
    video_check.executed = false;
    video_check.skipped = true;
    video_check.passed = false;
    video_check.detail = "skipped by flag";
  } else {
    video_check = structuralVideoCheck();
  }
  result->checks.push_back(video_check);

  ProbeCheck cleanup_check;
  cleanup_check.name = "cleanup";
  cleanup_check.executed = true;
  cleanup_check.passed = true;
  cleanup_check.detail = "no device resources opened in offline mode";
  cleanup_check.metrics.push_back({"resources_held", "0"});
  result->checks.push_back(cleanup_check);

  bool all_ok = true;
  for (const ProbeCheck& check : result->checks) {
    if (check.skipped) {
      continue;
    }
    if (!check.executed || !check.passed) {
      all_ok = false;
    }
  }
  result->passed = all_ok;
  if (!all_ok) {
    result->error = "offline structural checks failed";
  }

  result->lines.push_back("probe: schema=" + result->schema);
  result->lines.push_back("probe: mode=offline platform=" +
                          std::string(platformName()) + " device_backends=0 skip_video=" +
                          (options.skipVideo ? "1" : "0"));
  for (const ProbeCheck& check : result->checks) {
    std::string line = "probe: offline ";
    line += check.name;
    if (check.skipped) {
      line += " SKIPPED";
    } else if (check.passed) {
      line += " PASS";
    } else {
      line += " FAIL";
    }
    appendDetail(&line, check.detail);
    const std::string metrics = joinMetrics(check.metrics);
    if (!metrics.empty()) {
      line += ' ';
      line += metrics;
    }
    result->lines.push_back(line);
  }
  if (result->passed) {
    result->lines.push_back("probe: RESULT PASS");
  } else {
    result->lines.push_back("probe: RESULT FAIL reason=" +
                            sanitizeReason(result->error));
  }
}
#endif  // __ORBIS__

// ---------------------------------------------------------------------------
// Real device mode (PS4 payload build with DG_PROBE_DEVICE_BACKENDS=1)
// ---------------------------------------------------------------------------

#if defined(DG_PROBE_DEVICE_BACKENDS) && DG_PROBE_DEVICE_BACKENDS

struct ToneState {
  std::atomic<std::uint64_t> blocks{0};
  std::atomic<bool> wrote_nonzero{false};
};

void renderTone(void* user, float* interleavedStereo, std::size_t frames) {
  ToneState* state = static_cast<ToneState*>(user);
  if (interleavedStereo == nullptr || state == nullptr) {
    return;
  }
  const std::uint64_t block =
      state->blocks.fetch_add(1, std::memory_order_relaxed);
  bool nonZero = false;
  for (std::size_t i = 0; i < frames; ++i) {
    const bool high = ((i + static_cast<std::size_t>(block)) % 64u) < 32u;
    const float sample = high ? 0.25f : -0.25f;
    interleavedStereo[i * 2u] = sample;
    interleavedStereo[i * 2u + 1u] = sample;
    nonZero = true;
  }
  if (nonZero) {
    state->wrote_nonzero.store(true, std::memory_order_relaxed);
  }
}

struct ComponentOutcome {
  bool passed = false;
  bool cleanupOk = true;
  std::string detail;
  std::string reason;
  std::vector<ProbeMetric> metrics;
};

ComponentOutcome deviceAudioCheck() {
  ComponentOutcome out;
  audio::Ps4AudioRuntimeConfig config;
  config.hostBlockingOutput = true;
  config.backend.blockFrames = audio::kPs4AudioOutDefaultBlockFrames;
  ToneState tone;
  audio::Ps4AudioRuntime runtime(config);
  std::string error;
  const audio::AudioSpec requested{audio::kPs4AudioOutSampleRate,
                                   audio::kPs4AudioOutChannels};
  if (!runtime.openWithCallback(requested, &renderTone, &tone, &error)) {
    runtime.stop();
    runtime.close();
    const audio::Ps4AudioTelemetry closed = runtime.telemetry();
    out.cleanupOk = !closed.open && !closed.running;
    out.reason = "runtime-open-failed";
    out.detail = "runtime open failed: " + error;
    return out;
  }
  if (!runtime.start()) {
    runtime.stop();
    runtime.close();
    const audio::Ps4AudioTelemetry closed = runtime.telemetry();
    out.cleanupOk = !closed.open && !closed.running;
    out.reason = "runtime-start-failed";
    out.detail = "runtime start failed";
    return out;
  }

  audio::Ps4AudioTelemetry telemetry;
  const std::uint64_t deadline =
      platform::monotonicNanos() + 3000000000ull;
  do {
    telemetry = runtime.telemetry();
    if (telemetry.blocksSubmitted >= 2u && telemetry.callbacks >= 2u &&
        telemetry.running) {
      break;
    }
    platform::sleepForMs(2);
  } while (platform::monotonicNanos() < deadline);

  telemetry = runtime.telemetry();
  const audio::Ps4AudioClockState clock = runtime.clockState();
  runtime.stop();
  runtime.close();
  const audio::Ps4AudioTelemetry closed = runtime.telemetry();

  out.metrics.push_back({"callbacks", num(telemetry.callbacks)});
  out.metrics.push_back({"blocks_submitted", num(telemetry.blocksSubmitted)});
  out.metrics.push_back({"frames_rendered", num(telemetry.framesRendered)});
  out.metrics.push_back({"device_errors", num(telemetry.deviceErrors)});
  out.metrics.push_back({"media_frames", num(clock.mediaFrames)});

  const bool closedOk = !closed.open && !closed.running;
  const bool openOk = telemetry.open && telemetry.running;
  const bool specOk =
      telemetry.sampleRate == 48000u && telemetry.channels == 2u;
  const bool progressOk =
      telemetry.callbacks >= 2u && telemetry.blocksSubmitted >= 2u &&
      telemetry.framesRendered >= 2048u &&
      tone.blocks.load(std::memory_order_relaxed) >= 2u &&
      tone.wrote_nonzero.load(std::memory_order_relaxed);
  const bool errorOk = telemetry.deviceErrors == 0u &&
                       telemetry.lastDeviceError == 0 &&
                       telemetry.overrunEvents == 0u;
  const bool clockOk = clock.running && clock.mediaFrames >= 2048u;
  out.cleanupOk = closedOk;
  if (!openOk) {
    out.reason = "not-open-or-running";
  } else if (!specOk) {
    out.reason = "format-mismatch";
  } else if (!progressOk) {
    out.reason = "progress-below-threshold";
  } else if (!errorOk) {
    out.reason = "device-errors";
  } else if (!clockOk) {
    out.reason = "clock-not-advancing";
  } else if (!closedOk) {
    out.reason = "teardown-incomplete";
  } else {
    out.passed = true;
    out.detail = "Orbis AudioOut runtime rendered and submitted blocks";
  }
  if (!out.passed && out.reason.empty()) {
    out.reason = "audio-check-failed";
  }
  return out;
}

ComponentOutcome devicePadCheck() {
  ComponentOutcome out;
  auto pad_source = input::make_sce_pad_source();
  auto user_source = input::make_sce_user_service_source();
  if (!pad_source || !user_source) {
    out.reason = "backend-factory-failed";
    out.detail = "SCE pad/user factory returned null";
    return out;
  }

  input::Ps4InputIntegrationConfig config;
  config.backend.retry_interval_frames = 1;
  config.user_retry_interval_frames = 1;
  // Audio ran first and already called sceUserServiceInitialize(nullptr) for
  // the process. The resolver only performs user lookups and must not call
  // sceUserServiceTerminate() while the audio runtime still relies on it.
  config.user.call_initialize = false;
  input::Ps4InputIntegration integration(*pad_source, *user_source, config);

  bool sessionOk = false;
  integration.start();
  const std::uint64_t deadline =
      platform::monotonicNanos() + 1500000000ull;
  do {
    if (integration.connected() && integration.stats().fresh_frames >= 3u) {
      break;
    }
    integration.poll();
    if (integration.connected() && integration.stats().fresh_frames >= 3u) {
      break;
    }
    platform::sleepForMs(2);
  } while (platform::monotonicNanos() < deadline);

  const input::Ps4InputIntegrationStats integrationStats = integration.stats();
  const input::Ps4BackendStats beforeStop = integration.backend().stats();
  const bool userReady = integration.user_ready();
  const std::int32_t resolvedUser = integration.user_id();
  const bool connected = integration.connected();
  const bool freshOk = integrationStats.fresh_frames >= 3u;
  const bool readOk = beforeStop.read_ok >= 3u &&
                      beforeStop.read_failures == 0u;
  if (!userReady) {
    out.reason = "user-service-resolve-failed";
    out.detail = "PS4 user service did not resolve a pad user";
  } else if (!connected) {
    if (beforeStop.open_attempts > 0u && beforeStop.read_ok == 0u) {
      out.reason = "pad-open-or-read-failed";
      out.detail = "scePadOpen/scePadReadState did not produce a connected pad";
    } else {
      out.reason = "pad-not-connected";
      out.detail = "pad handle is not connected";
    }
  } else if (!freshOk || !readOk) {
    out.reason = "no-fresh-pad-samples";
    out.detail = "pad did not produce three fresh connected samples";
  } else {
    sessionOk = true;
    out.passed = true;
    out.detail =
        "Orbis pad/user session opened and polled fresh samples; "
        "physical mapping remains a manual checklist item";
  }

  const bool wasConnected = integration.connected();
  integration.stop();
  const input::Ps4BackendStats afterStop = integration.backend().stats();
  const input::Ps4UserServiceStats userStats =
      integration.user_resolver().stats();

  out.metrics.push_back({"polls", num(integrationStats.polls)});
  out.metrics.push_back({"fresh_frames", num(integrationStats.fresh_frames)});
  out.metrics.push_back({"user_resolved", userReady ? "1" : "0"});
  if (resolvedUser >= 0) {
    out.metrics.push_back({"user_id", num(static_cast<std::uint64_t>(resolvedUser))});
  }
  out.metrics.push_back(
      {"initial_user_calls", num(userStats.initial_user_calls)});
  out.metrics.push_back(
      {"foreground_user_calls", num(userStats.foreground_user_calls)});
  out.metrics.push_back({"user_init_calls", num(userStats.init_calls)});
  out.metrics.push_back({"read_ok", num(beforeStop.read_ok)});
  out.metrics.push_back({"read_failures", num(beforeStop.read_failures)});
  out.metrics.push_back({"open_attempts", num(beforeStop.open_attempts)});
  out.metrics.push_back({"pad_close_calls", num(afterStop.close_calls)});
  out.metrics.push_back({"pad_close_failures", num(afterStop.close_failures)});
  out.metrics.push_back({"user_terminate_calls", num(userStats.terminate_calls)});
  out.metrics.push_back(
      {"user_terminate_failures", num(userStats.terminate_failures)});

  const bool teardownOk = !integration.connected() && !integration.started() &&
                          !integration.backend().started() &&
                          afterStop.close_failures == 0u &&
                          userStats.init_calls == 0u &&
                          userStats.terminate_calls == 0u &&
                          userStats.terminate_failures == 0u &&
                          (!wasConnected || afterStop.close_calls >= 1u);
  out.cleanupOk = teardownOk;
  if (sessionOk && !teardownOk) {
    out.passed = false;
    out.reason = "pad-teardown-incomplete";
    out.detail = "pad close sequence failed or UserService was released";
  }
  return out;
}

ComponentOutcome deviceVideoCheck() {
  ComponentOutcome out;
  constexpr std::uint32_t kWidth = 1280;
  constexpr std::uint32_t kHeight = 720;
  constexpr std::uint32_t kBufferCount = 3;

  video::Ps4VideoOutConfig config;
  config.width = kWidth;
  config.height = kHeight;
  config.bufferCount = kBufferCount;
  config.maxPendingFlips = 2;
  config.pollIntervalMicros = 1000;
  config.clearBuffersOnOpen = true;

  video::Ps4OrbisDirectMemoryAllocator allocator;
  video::Ps4OrbisVideoClock clock;
  video::Ps4OrbisVideoOutDevice device;
  video::Ps4VideoOutUploader uploader(&device, &clock, &allocator, config);

  std::vector<std::uint8_t> pixels(
      static_cast<std::size_t>(kWidth) * kHeight * 4u);
  for (std::uint32_t y = 0; y < kHeight; ++y) {
    for (std::uint32_t x = 0; x < kWidth; ++x) {
      const std::size_t i = (static_cast<std::size_t>(y) * kWidth + x) * 4u;
      pixels[i + 0u] = static_cast<std::uint8_t>(x * 3u + 11u);
      pixels[i + 1u] = static_cast<std::uint8_t>(y * 5u + 23u);
      pixels[i + 2u] = static_cast<std::uint8_t>((x + y) * 2u + 7u);
      pixels[i + 3u] = 0xFFu;
    }
  }

  std::string error;
  bool uploadsOk = true;
  std::uint32_t uploaded = 0;
  for (std::uint32_t i = 1; i <= 4u; ++i) {
    video::VideoFrameView frame;
    frame.width = kWidth;
    frame.height = kHeight;
    frame.stride = kWidth * 4u;
    frame.format = video::PixelFormat::Rgba8;
    frame.data = pixels.data();
    frame.sizeBytes = pixels.size();
    frame.frameIndex = i;
    frame.frameTimestampSeconds = 0.0;
    frame.mediaTimeSeconds = 0.0;
    if (!uploader.upload(frame, &error)) {
      uploadsOk = false;
      break;
    }
    ++uploaded;
  }

  const video::Ps4VideoOutUploaderStats uploadStats = uploader.stats();
  const video::Ps4VideoOutStats surfaceStats = uploader.surface().stats();
  const std::uint64_t completed = uploader.surface().completedFlips();
  const std::uint32_t lastSlot = uploader.surface().lastPresentedSlot();
  bool pixelOk = false;
  if (uploader.surface().hasPresented()) {
    const std::uint32_t* words = static_cast<const std::uint32_t*>(
        uploader.surface().bufferData(lastSlot));
    const std::uint64_t pitch = uploader.surface().layout().pixelPitch;
    if (words != nullptr && pitch >= kWidth) {
      const std::size_t dstLast =
          static_cast<std::size_t>(kHeight - 1u) * pitch + (kWidth - 1u);
      const std::size_t srcLast =
          static_cast<std::size_t>(kHeight - 1u) * kWidth + (kWidth - 1u);
      const std::uint32_t expectedFirst = video::packRgba8ToPs4VideoOutWord(
          pixels[0], pixels[1], pixels[2]);
      const std::uint32_t expectedLast = video::packRgba8ToPs4VideoOutWord(
          pixels[srcLast * 4u], pixels[srcLast * 4u + 1u],
          pixels[srcLast * 4u + 2u]);
      pixelOk = words[0] == expectedFirst && words[dstLast] == expectedLast;
    }
  }

  const bool allocated = uploadStats.bufferAllocations >= 1u;
  uploader.onVideoClosed();
  const video::Ps4OrbisDirectMemoryStats memoryStats = allocator.stats();
  const bool teardownOk =
      !uploader.isOpen() && uploader.stats().videoCloses == 1u &&
      (!allocated || (uploader.stats().bufferReleases >= 1u &&
                      memoryStats.releases >= 1u && !allocator.mapped())) &&
      (uploadStats.surfacesOpened == 0u ||
       uploader.surface().stats().closeCount >= 1u);

  out.metrics.push_back({"width", num(kWidth)});
  out.metrics.push_back({"height", num(kHeight)});
  out.metrics.push_back({"uploads", num(uploadStats.uploads)});
  out.metrics.push_back({"uploaded_frames", num(uploadStats.uploadedFrames)});
  out.metrics.push_back({"upload_failures", num(uploadStats.failedUploads)});
  out.metrics.push_back({"flips_submitted", num(surfaceStats.flipsSubmitted)});
  out.metrics.push_back({"flips_completed", num(completed)});
  out.metrics.push_back({"buffer_allocations", num(uploadStats.bufferAllocations)});
  out.metrics.push_back({"buffer_releases", num(uploader.stats().bufferReleases)});
  out.metrics.push_back({"allocator_releases", num(memoryStats.releases)});

  const bool countersOk =
      uploadsOk && uploaded == 4u && uploadStats.uploads == 4u &&
      uploadStats.uploadedFrames == 4u && uploadStats.failedUploads == 0u &&
      surfaceStats.flipsSubmitted >= 4u && completed >= 2u &&
      uploader.surface().stats().failClosedEvents == 0u &&
      surfaceStats.submitFailures == 0u &&
      surfaceStats.submitDoneFailures == 0u;
  out.cleanupOk = teardownOk;
  if (!uploadsOk) {
    out.reason = "upload-failed";
    out.detail = "VideoOut upload failed: " + error;
  } else if (!countersOk) {
    out.reason = "video-counters-below-threshold";
    out.detail = "VideoOut upload/flip counters below threshold";
  } else if (!pixelOk) {
    out.reason = "video-pixel-mismatch";
    out.detail = "VideoOut scanout buffer did not match converted frame";
  } else if (!teardownOk) {
    out.reason = "video-teardown-incomplete";
    out.detail = "VideoOut teardown left surface, buffers or direct memory open";
  } else {
    out.passed = true;
    out.detail = "Orbis VideoOut uploaded 720p frames and completed flips";
  }
  return out;
}

ProbeCheck toCheck(const char* name, const ComponentOutcome& outcome) {
  ProbeCheck check;
  check.name = name;
  check.executed = true;
  check.passed = outcome.passed;
  check.detail = outcome.detail;
  check.metrics = outcome.metrics;
  return check;
}

void runDevice(const ProbeOptions& options, ProbeResult* result) {
  const ComponentOutcome audio = deviceAudioCheck();
  const ComponentOutcome pad = devicePadCheck();
  ComponentOutcome video;
  ProbeCheck video_check;
  if (options.skipVideo) {
    video_check.name = "video";
    video_check.executed = false;
    video_check.skipped = true;
    video_check.passed = false;
    video_check.detail = "skipped by flag";
    video.cleanupOk = true;
  } else {
    video = deviceVideoCheck();
    video_check = toCheck("video", video);
  }
  ProbeCheck audio_check = toCheck("audio", audio);
  ProbeCheck pad_check = toCheck("pad", pad);

  ProbeCheck cleanup_check;
  cleanup_check.name = "cleanup";
  cleanup_check.executed = true;
  const bool videoCleanup = options.skipVideo ? true : video.cleanupOk;
  const bool cleanupOk = audio.cleanupOk && pad.cleanupOk && videoCleanup;
  cleanup_check.passed = cleanupOk;
  cleanup_check.detail =
      cleanupOk ? "all device resources released" : "device teardown incomplete";
  cleanup_check.metrics.push_back({"audio_closed", audio.cleanupOk ? "1" : "0"});
  cleanup_check.metrics.push_back({"pad_closed", pad.cleanupOk ? "1" : "0"});
  cleanup_check.metrics.push_back(
      {"video_closed", options.skipVideo ? "skipped" : (video.cleanupOk ? "1" : "0")});

  result->checks.push_back(audio_check);
  result->checks.push_back(pad_check);
  result->checks.push_back(video_check);
  result->checks.push_back(cleanup_check);

  const bool allOk = audio.passed && pad.passed &&
                     (options.skipVideo ? true : video.passed) && cleanupOk;
  result->passed = allOk;
  if (!allOk) {
    result->error =
        "device checks failed: audio=" + std::string(audio.passed ? "pass" : "fail") +
        " pad=" + std::string(pad.passed ? "pass" : "fail") +
        " video=" +
        std::string(options.skipVideo ? "skip" : (video.passed ? "pass" : "fail")) +
        " cleanup=" + std::string(cleanupOk ? "pass" : "fail");
  }

  result->lines.push_back("probe: schema=" + result->schema);
  result->lines.push_back("probe: mode=device platform=" +
                          std::string(platformName()) + " device_backends=1 skip_video=" +
                          (options.skipVideo ? "1" : "0"));

  {
    std::string line;
    if (audio.passed) {
      line = "audio: open=true running=true sampleRate=48000 channels=2 "
             "deviceErrors=0";
      for (const ProbeMetric& metric : audio.metrics) {
        line += ' ';
        line += sanitizeReason(metric.name);
        line += '=';
        line += sanitizeReason(metric.value);
      }
    } else {
      line = "audio: RESULT FAIL reason=" + sanitizeReason(audio.reason);
      for (const ProbeMetric& metric : audio.metrics) {
        line += ' ';
        line += sanitizeReason(metric.name);
        line += '=';
        line += sanitizeReason(metric.value);
      }
    }
    result->lines.push_back(line);
  }

  if (pad.passed) {
    std::string line =
        "pad: RESULT PASS mapping=automated physical_mapping=manual";
    for (const ProbeMetric& metric : pad.metrics) {
      line += ' ';
      line += sanitizeReason(metric.name);
      line += '=';
      line += sanitizeReason(metric.value);
    }
    result->lines.push_back(line);
  } else {
    std::string line =
        "pad: RESULT FAIL reason=" + sanitizeReason(pad.reason);
    for (const ProbeMetric& metric : pad.metrics) {
      line += ' ';
      line += sanitizeReason(metric.name);
      line += '=';
      line += sanitizeReason(metric.value);
    }
    result->lines.push_back(line);
  }

  if (options.skipVideo) {
    result->lines.push_back("probe: video check skipped by flag");
  } else if (video.passed) {
    std::string line = "video: RESULT PASS";
    for (const ProbeMetric& metric : video.metrics) {
      line += ' ';
      line += sanitizeReason(metric.name);
      line += '=';
      line += sanitizeReason(metric.value);
    }
    result->lines.push_back(line);
  } else {
    std::string line =
        "video: RESULT FAIL reason=" + sanitizeReason(video.reason);
    for (const ProbeMetric& metric : video.metrics) {
      line += ' ';
      line += sanitizeReason(metric.name);
      line += '=';
      line += sanitizeReason(metric.value);
    }
    result->lines.push_back(line);
  }

  if (cleanup_check.passed) {
    std::string line = "cleanup: RESULT PASS";
    const std::string metrics = joinMetrics(cleanup_check.metrics);
    if (!metrics.empty()) {
      line += ' ';
      line += metrics;
    }
    result->lines.push_back(line);
  } else {
    std::string line =
        "cleanup: RESULT FAIL reason=" + sanitizeReason("teardown-incomplete");
    const std::string metrics = joinMetrics(cleanup_check.metrics);
    if (!metrics.empty()) {
      line += ' ';
      line += metrics;
    }
    result->lines.push_back(line);
  }

  if (result->passed) {
    result->lines.push_back("probe: RESULT PASS");
  } else {
    result->lines.push_back("probe: RESULT FAIL reason=" +
                            sanitizeReason("checks-failed"));
  }
}

#endif  // DG_PROBE_DEVICE_BACKENDS

void jsonEscape(std::string* out, const std::string& value) {
  static const char* kHex = "0123456789abcdef";
  out->push_back('"');
  for (unsigned char ch : value) {
    switch (ch) {
      case '"':
        *out += "\\\"";
        break;
      case '\\':
        *out += "\\\\";
        break;
      case '\b':
        *out += "\\b";
        break;
      case '\f':
        *out += "\\f";
        break;
      case '\n':
        *out += "\\n";
        break;
      case '\r':
        *out += "\\r";
        break;
      case '\t':
        *out += "\\t";
        break;
      default:
        if (ch < 0x20 || ch >= 0x7F) {
          *out += "\\u00";
          out->push_back(kHex[(ch >> 4) & 0xFu]);
          out->push_back(kHex[ch & 0xFu]);
        } else {
          out->push_back(static_cast<char>(ch));
        }
        break;
    }
  }
  out->push_back('"');
}

}  // namespace

const char* probeModeName(ProbeMode mode) noexcept {
  switch (mode) {
    case ProbeMode::Offline:
      return "offline";
    case ProbeMode::Device:
      return "device";
    case ProbeMode::Auto:
      return "auto";
  }
  return "unknown";
}

bool deviceModeSupported() noexcept {
#if defined(__ORBIS__) && defined(DG_PROBE_DEVICE_BACKENDS) && DG_PROBE_DEVICE_BACKENDS
  return true;
#else
  return false;
#endif
}

ProbeMode resolveProbeMode(ProbeMode requested) noexcept {
  if (requested == ProbeMode::Auto) {
    return deviceModeSupported() ? ProbeMode::Device : ProbeMode::Offline;
  }
  return requested;
}

std::string sanitizeReason(const std::string& reason) {
  if (reason.empty()) {
    return "unknown";
  }
  std::string out;
  out.reserve(reason.size());
  for (unsigned char ch : reason) {
    const bool keep = (ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z') ||
                      (ch >= '0' && ch <= '9') || ch == ' ' || ch == '.' ||
                      ch == '_' || ch == '/' || ch == '-';
    out.push_back(keep ? static_cast<char>(ch) : '_');
  }
  return out;
}

ProbeResult runProbe(const ProbeOptions& options) {
  ProbeResult result;
  result.requestedMode = options.mode;
  result.platform = platformName();
  result.deviceBackends = deviceModeSupported();
  result.skipVideo = options.skipVideo;
  const ProbeMode resolved = resolveProbeMode(options.mode);

  if (resolved == ProbeMode::Device && !deviceModeSupported()) {
    result.mode = "device";
    result.passed = false;
    result.error = "device-backends-unavailable";
    result.lines.push_back("probe: schema=" + result.schema);
    result.lines.push_back("probe: mode=device platform=" +
                           result.platform + " device_backends=0");
    result.lines.push_back(
        "probe: RESULT FAIL reason=device-backends-unavailable");
    return result;
  }

  if (resolved == ProbeMode::Offline) {
    result.mode = "offline";
#if !defined(__ORBIS__)
    runOfflineHost(options, &result);
#else
    runOfflineStructural(options, &result);
#endif
    return result;
  }

  result.mode = "device";
#if defined(DG_PROBE_DEVICE_BACKENDS) && DG_PROBE_DEVICE_BACKENDS
  runDevice(options, &result);
#else
  result.passed = false;
  result.error = "device-backends-unavailable";
  result.lines.push_back("probe: schema=" + result.schema);
  result.lines.push_back("probe: mode=device platform=" + result.platform +
                         " device_backends=0");
  result.lines.push_back(
      "probe: RESULT FAIL reason=device-backends-unavailable");
#endif
  return result;
}

std::vector<std::string> renderTextLines(const ProbeResult& result) {
  if (!result.lines.empty()) {
    return result.lines;
  }
  std::vector<std::string> lines;
  lines.push_back("probe: schema=" + result.schema);
  lines.push_back("probe: mode=" + result.mode + " platform=" + result.platform);
  if (result.passed) {
    lines.push_back("probe: RESULT PASS");
  } else {
    lines.push_back("probe: RESULT FAIL reason=" +
                    sanitizeReason(result.error.empty() ? "failed" : result.error));
  }
  return lines;
}

std::string renderJson(const ProbeResult& result) {
  std::string out;
  out += "{\n";
  out += "  \"schema\": ";
  jsonEscape(&out, result.schema);
  out += ",\n  \"requested_mode\": ";
  jsonEscape(&out, probeModeName(result.requestedMode));
  out += ",\n  \"mode\": ";
  jsonEscape(&out, result.mode);
  out += ",\n  \"platform\": ";
  jsonEscape(&out, result.platform);
  out += ",\n  \"device_backends\": ";
  out += result.deviceBackends ? "true" : "false";
  out += ",\n  \"skip_video\": ";
  out += result.skipVideo ? "true" : "false";
  out += ",\n  \"passed\": ";
  out += result.passed ? "true" : "false";
  out += ",\n  \"error\": ";
  jsonEscape(&out, sanitizeReason(result.error));
  out += ",\n  \"checks\": [";
  for (std::size_t i = 0; i < result.checks.size(); ++i) {
    const ProbeCheck& check = result.checks[i];
    out += i == 0 ? "\n" : ",\n";
    out += "    {\n      \"name\": ";
    jsonEscape(&out, sanitizeReason(check.name));
    out += ",\n      \"executed\": ";
    out += check.executed ? "true" : "false";
    out += ",\n      \"skipped\": ";
    out += check.skipped ? "true" : "false";
    out += ",\n      \"passed\": ";
    out += check.passed ? "true" : "false";
    out += ",\n      \"detail\": ";
    jsonEscape(&out, sanitizeReason(check.detail));
    out += ",\n      \"metrics\": [";
    for (std::size_t j = 0; j < check.metrics.size(); ++j) {
      out += j == 0 ? "\n" : ",\n";
      out += "        {\"name\": ";
      jsonEscape(&out, sanitizeReason(check.metrics[j].name));
      out += ", \"value\": ";
      jsonEscape(&out, sanitizeReason(check.metrics[j].value));
      out += "}";
    }
    if (!check.metrics.empty()) {
      out += "\n      ";
    }
    out += "]\n    }";
  }
  if (!result.checks.empty()) {
    out += "\n  ";
  }
  out += "],\n  \"lines\": [";
  const std::vector<std::string> lines = renderTextLines(result);
  for (std::size_t i = 0; i < lines.size(); ++i) {
    out += i == 0 ? "\n    " : ",\n    ";
    jsonEscape(&out, lines[i]);
  }
  if (!lines.empty()) {
    out += "\n  ";
  }
  out += "]\n}\n";
  return out;
}

}  // namespace dg::probe
