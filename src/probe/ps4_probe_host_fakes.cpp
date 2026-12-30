#include "probe/ps4_probe_host_fakes.hpp"

#if defined(__ORBIS__)
#error "ps4_probe_host_fakes.cpp is host-only"
#endif

#include <atomic>
#include <cstdint>
#include <string>
#include <vector>

#include "dg/audio/ps4_audio_runtime.hpp"
#include "input/actions.hpp"
#include "input/ps4_input_integration.hpp"
#include "platform/timer.h"
#include "probe/ps4_probe_core.hpp"
#include "video/ps4_videoout.h"

namespace dg::probe::host {
namespace {

std::string num(std::uint64_t value) { return std::to_string(value); }

struct ToneState {
  std::atomic<std::uint64_t> blocks{0};
  std::atomic<bool> wrote_nonzero{false};
};

void renderTone(void* user, float* interleavedStereo, std::size_t frames) {
  ToneState* state = static_cast<ToneState*>(user);
  if (interleavedStereo == nullptr || state == nullptr) {
    return;
  }
  const std::uint64_t block = state->blocks.fetch_add(1, std::memory_order_relaxed);
  bool nonZero = false;
  for (std::size_t i = 0; i < frames; ++i) {
    // Deterministic low-amplitude square tone; avoids heavy math in the
    // realtime callback and is guaranteed non-silent.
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

input::Ps4PadSample neutralPad() {
  input::Ps4PadSample sample;
  sample.connected = true;
  sample.buttons = 0;
  sample.left_x = 128;
  sample.left_y = 128;
  sample.right_x = 128;
  sample.right_y = 128;
  return sample;
}

}  // namespace

// ---------------------------------------------------------------------------
// Fake sources
// ---------------------------------------------------------------------------

std::int32_t FakePadSource::init() {
  ++init_calls;
  return init_rc;
}

std::int32_t FakePadSource::open(std::int32_t user_id, std::int32_t /*port_type*/,
                                 std::int32_t /*index*/) {
  ++open_calls;
  last_open_user = static_cast<std::uint64_t>(user_id);
  if (open_rc < 0) {
    return open_rc;
  }
  return handle;
}

std::int32_t FakePadSource::read(std::int32_t /*handle_value*/,
                                 input::Ps4PadReadApi /*api*/,
                                 input::Ps4PadSample& out) {
  ++read_calls;
  if (read_rc != 0) {
    out = input::Ps4PadSample{};
    return read_rc;
  }
  if (samples_.empty()) {
    out = neutralPad();
    return 0;
  }
  out = samples_.front();
  samples_.pop_front();
  return 0;
}

std::int32_t FakePadSource::close(std::int32_t handle_value) {
  ++close_calls;
  last_closed_handle = static_cast<std::uint64_t>(handle_value);
  return close_rc;
}

std::int32_t FakePadSource::get_controller_info(
    std::int32_t /*handle_value*/, input::Ps4ControllerInfo& out) {
  ++info_calls;
  out = input::Ps4ControllerInfo{};
  out.connected = 1;
  out.count = 1;
  out.connection_type = 1;
  return 0;
}

std::int32_t FakeUserServiceSource::initialize(std::uint32_t /*priority*/) {
  ++init_calls;
  return init_rc;
}

std::int32_t FakeUserServiceSource::get_initial_user(std::int32_t& user_id) {
  ++initial_calls;
  if (initial_rc != 0) {
    return initial_rc;
  }
  user_id = initial_user;
  return 0;
}

std::int32_t FakeUserServiceSource::get_foreground_user(std::int32_t& user_id) {
  ++foreground_calls;
  if (foreground_rc != 0) {
    return foreground_rc;
  }
  user_id = foreground_user;
  return 0;
}

std::int32_t FakeUserServiceSource::terminate() {
  ++terminate_calls;
  return terminate_rc;
}

// ---------------------------------------------------------------------------
// Fake VideoOut device
// ---------------------------------------------------------------------------

std::int32_t FakeVideoOutDevice::open(std::int32_t /*userId*/,
                                      std::int32_t /*busId*/,
                                      std::int32_t /*mode*/,
                                      const void* /*param*/) {
  ++open_calls;
  in_flight.clear();
  completed_status_num = 0;
  completed_flip_arg = 0;
  current_buffer = -1;
  return next_handle;
}

std::int32_t FakeVideoOutDevice::close(std::int32_t /*handle*/) {
  ++close_calls;
  return 0;
}

std::int32_t FakeVideoOutDevice::setBufferAttribute(
    const video::Ps4VideoOutBufferAttribute& /*attr*/) {
  ++set_attribute_calls;
  return 0;
}

std::int32_t FakeVideoOutDevice::registerBuffers(
    std::int32_t /*handle*/, std::int32_t /*index*/, void* const* buffers,
    std::int32_t count, const video::Ps4VideoOutBufferAttribute& /*attr*/) {
  ++register_calls;
  if (buffers == nullptr || count <= 0) {
    return -11;
  }
  registered_buffers.assign(buffers, buffers + count);
  return 0;
}

std::int32_t FakeVideoOutDevice::unregisterBuffers(std::int32_t /*handle*/,
                                                   std::int32_t /*index*/) {
  ++unregister_calls;
  registered_buffers.clear();
  return 0;
}

std::int32_t FakeVideoOutDevice::submitFlip(std::int32_t /*handle*/,
                                            std::int32_t bufferIndex,
                                            std::uint32_t /*flipType*/,
                                            std::int64_t flipArg) {
  ++submit_flip_calls;
  in_flight.push_back(SubmittedFlip{flipArg, bufferIndex});
  return 0;
}

std::int32_t FakeVideoOutDevice::setFlipRate(std::int32_t /*handle*/,
                                             std::int32_t /*flipRate*/) {
  ++set_flip_rate_calls;
  return 0;
}

std::int32_t FakeVideoOutDevice::getFlipStatus(std::int32_t /*handle*/,
                                               video::Ps4FlipStatus* status) {
  ++get_status_calls;
  if (status == nullptr) {
    return -1;
  }
  if (auto_complete_on_status && !in_flight.empty()) {
    const SubmittedFlip flip = in_flight.front();
    in_flight.erase(in_flight.begin());
    ++completed_status_num;
    completed_flip_arg = flip.arg;
    current_buffer = flip.slot;
  }
  *status = video::Ps4FlipStatus{};
  status->num = completed_status_num;
  status->ptime = 0;
  status->stime = 0;
  status->flipArg = completed_flip_arg;
  status->numGpuFlipPending = 0;
  status->numFlipPending = static_cast<std::int32_t>(in_flight.size());
  status->currentBuffer = current_buffer;
  return 0;
}

std::int32_t FakeVideoOutDevice::isFlipPending(std::int32_t /*handle*/) {
  return static_cast<std::int32_t>(in_flight.size());
}

std::int32_t FakeVideoOutDevice::submitDone() {
  ++submit_done_calls;
  return 0;
}

// ---------------------------------------------------------------------------
// Host offline component checks
// ---------------------------------------------------------------------------

HostComponentResult runHostAudioCheck() {
  HostComponentResult result;
  audio::Ps4AudioRuntimeConfig config;
  config.hostBlockingOutput = true;
  config.backend.blockFrames = audio::kPs4AudioOutDefaultBlockFrames;
  ToneState tone;
  audio::Ps4AudioRuntime runtime(config);
  std::string error;
  const audio::AudioSpec requested{audio::kPs4AudioOutSampleRate,
                                   audio::kPs4AudioOutChannels};
  if (!runtime.openWithCallback(requested, &renderTone, &tone, &error)) {
    result.detail = "runtime open failed: " + error;
    return result;
  }
  if (!runtime.start()) {
    result.detail = "runtime start failed";
    runtime.close();
    return result;
  }

  audio::Ps4AudioTelemetry telemetry;
  const std::uint64_t deadline = platform::monotonicNanos() + 3000000000ull;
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

  const bool openOk = telemetry.open && telemetry.running;
  const bool specOk = telemetry.sampleRate == 48000u && telemetry.channels == 2u;
  const bool progressOk = telemetry.callbacks >= 2u &&
                          telemetry.blocksSubmitted >= 2u &&
                          telemetry.framesRendered >= 2048u &&
                          tone.blocks.load(std::memory_order_relaxed) >= 2u &&
                          tone.wrote_nonzero.load(std::memory_order_relaxed);
  const bool errorOk = telemetry.deviceErrors == 0u &&
                       telemetry.lastDeviceError == 0 &&
                       telemetry.overrunEvents == 0u;
  const bool clockOk = clock.running && clock.mediaFrames >= 2048u;
  const bool closeOk = !closed.open && !closed.running;

  result.metrics.push_back({"callbacks", num(telemetry.callbacks)});
  result.metrics.push_back({"blocks_submitted", num(telemetry.blocksSubmitted)});
  result.metrics.push_back({"frames_rendered", num(telemetry.framesRendered)});
  result.metrics.push_back({"device_errors", num(telemetry.deviceErrors)});
  result.metrics.push_back({"media_frames", num(clock.mediaFrames)});
  result.passed = openOk && specOk && progressOk && errorOk && clockOk && closeOk;
  result.cleanupOk = closeOk;
  if (result.passed) {
    result.detail = "host fake runtime rendered and submitted blocks";
  } else if (!openOk || !specOk) {
    result.detail = "runtime did not stay open with 48000 Hz stereo state";
  } else if (!progressOk) {
    result.detail = "runtime callback/submit progress below threshold";
  } else if (!errorOk) {
    result.detail = "runtime reported device or overrun errors";
  } else if (!clockOk) {
    result.detail = "runtime media clock did not advance";
  } else {
    result.detail = "runtime close left backend state active";
  }
  return result;
}

HostComponentResult runHostPadCheck() {
  HostComponentResult result;
  FakePadSource pad;
  FakeUserServiceSource user;

  input::Ps4InputIntegrationConfig config;
  config.backend.retry_interval_frames = 1;
  config.user_retry_interval_frames = 1;
  config.user.call_initialize = true;
  input::Ps4InputIntegration integration(pad, user, config);

  if (!integration.start()) {
    result.detail = "integration start failed";
    integration.stop();
    result.cleanupOk = pad.close_calls == 0;
    return result;
  }
  if (!integration.connected() || integration.user_id() != 2) {
    result.detail = "integration did not resolve user or open pad";
    integration.stop();
    result.cleanupOk = pad.close_calls == 1;
    return result;
  }

  const input::Ps4PadLayout& layout = config.backend.layout;
  input::Ps4PadSample cross = neutralPad();
  cross.buttons = layout.cross;
  pad.enqueue(cross);
  const bool pollCross = integration.poll();
  const bool confirmOk =
      pollCross && integration.action_held(input::LogicalAction::Confirm) &&
      integration.action_just_pressed(input::LogicalAction::Confirm);

  input::Ps4PadSample circle = neutralPad();
  circle.buttons = layout.circle;
  pad.enqueue(circle);
  const bool pollCircle = integration.poll();
  const bool cancelOk =
      pollCircle && integration.action_held(input::LogicalAction::Cancel) &&
      integration.action_just_pressed(input::LogicalAction::Cancel) &&
      integration.action_just_released(input::LogicalAction::Confirm);

  pad.enqueue(neutralPad());
  const bool pollNeutral = integration.poll();
  const bool releaseOk =
      pollNeutral && !integration.action_held(input::LogicalAction::Cancel) &&
      integration.action_just_released(input::LogicalAction::Cancel);

  const std::uint64_t freshFrames = integration.stats().fresh_frames;
  integration.stop();
  const bool teardownOk = pad.close_calls == 1 &&
                          pad.last_closed_handle == static_cast<std::uint64_t>(pad.handle) &&
                          user.terminate_calls == 1 && !integration.connected();

  result.metrics.push_back({"polls", num(integration.stats().polls)});
  result.metrics.push_back({"fresh_frames", num(freshFrames)});
  result.metrics.push_back({"user_id", num(static_cast<std::uint64_t>(user.initial_user))});
  result.metrics.push_back({"pad_close_calls", num(pad.close_calls)});
  result.metrics.push_back({"user_terminate_calls", num(user.terminate_calls)});
  result.cleanupOk = teardownOk;
  result.passed = confirmOk && cancelOk && releaseOk && teardownOk && freshFrames == 3u;
  if (result.passed) {
    result.detail = "faked DS4 Cross/Circle mapped through integration";
  } else if (!confirmOk) {
    result.detail = "Cross did not map to Confirm press";
  } else if (!cancelOk) {
    result.detail = "Circle did not map to Cancel press";
  } else if (!releaseOk) {
    result.detail = "neutral sample did not release Cancel";
  } else if (!teardownOk) {
    result.detail = "pad close or user terminate sequence failed";
  } else {
    result.detail = "fresh sample count mismatch";
  }
  return result;
}

HostComponentResult runHostVideoCheck() {
  HostComponentResult result;
  FakeVideoClock clock;
  FakeVideoOutDevice device;
  device.auto_complete_on_status = true;

  video::Ps4VideoOutConfig config;
  config.width = 64;
  config.height = 64;
  config.bufferCount = 3;
  config.maxPendingFlips = 2;
  config.pollIntervalMicros = 1000;
  config.clearBuffersOnOpen = true;

  constexpr std::uint32_t kWidth = 64;
  constexpr std::uint32_t kHeight = 64;
  std::vector<std::uint8_t> pixels(static_cast<std::size_t>(kWidth) * kHeight * 4u);
  for (std::uint32_t y = 0; y < kHeight; ++y) {
    for (std::uint32_t x = 0; x < kWidth; ++x) {
      const std::size_t i = (static_cast<std::size_t>(y) * kWidth + x) * 4u;
      pixels[i + 0u] = static_cast<std::uint8_t>(x * 3u + 11u);
      pixels[i + 1u] = static_cast<std::uint8_t>(y * 5u + 23u);
      pixels[i + 2u] = static_cast<std::uint8_t>((x + y) * 2u + 7u);
      pixels[i + 3u] = 0xFFu;
    }
  }

  video::Ps4VideoOutUploader uploader(&device, &clock, nullptr, config);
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

  uploader.onVideoClosed();
  const bool teardownOk = !uploader.isOpen() &&
                          uploader.surface().stats().closeCount >= 1u &&
                          device.close_calls >= 1u &&
                          device.unregister_calls >= 1u &&
                          device.registered_buffers.empty() &&
                          uploader.stats().videoCloses == 1u &&
                          uploader.stats().bufferReleases >= 1u;

  result.metrics.push_back({"uploads", num(uploadStats.uploads)});
  result.metrics.push_back({"uploaded_frames", num(uploadStats.uploadedFrames)});
  result.metrics.push_back({"upload_failures", num(uploadStats.failedUploads)});
  result.metrics.push_back({"flips_submitted", num(surfaceStats.flipsSubmitted)});
  result.metrics.push_back({"flips_completed", num(completed)});
  result.metrics.push_back({"submit_done_calls", num(device.submit_done_calls)});
  result.metrics.push_back({"device_closes", num(device.close_calls)});
  result.cleanupOk = teardownOk;
  const bool countersOk = uploadsOk && uploaded == 4u &&
                          uploadStats.uploads == 4u &&
                          uploadStats.uploadedFrames == 4u &&
                          uploadStats.failedUploads == 0u &&
                          surfaceStats.flipsSubmitted >= 4u &&
                          completed >= 3u && device.submit_done_calls >= 4u &&
                          uploader.surface().stats().failClosedEvents == 0u;
  result.passed = countersOk && pixelOk && teardownOk;
  if (result.passed) {
    result.detail = "faked VideoOut uploaded frames and completed flips";
  } else if (!uploadsOk) {
    result.detail = "upload failed: " + error;
  } else if (!countersOk) {
    result.detail = "upload/flip counters below threshold";
  } else if (!pixelOk) {
    result.detail = "scanout buffer did not match converted frame";
  } else {
    result.detail = "video teardown left surface or buffers open";
  }
  return result;
}

}  // namespace dg::probe::host
