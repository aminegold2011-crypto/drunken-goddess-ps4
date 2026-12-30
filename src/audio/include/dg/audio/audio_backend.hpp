#pragma once

#include "dg/audio/audio_types.hpp"

#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>

namespace dg::audio {

// Render callback contract (called by a realtime device thread or by an offline pump):
//   - Fill `frames` stereo frames at spec.sampleRate into `interleavedStereo`
//     (2 * frames floats, L R L R ...), overwriting every float.
//   - The mixer clamps output to [-1, 1]; backends must still clamp when converting to S16.
//   - Must not throw. Keep it real-time safe (no I/O, no locks on the PS4 audio thread).
using AudioRenderCallback = void (*)(void* user, float* interleavedStereo, size_t frames);

enum class BackendKind : uint8_t {
  RealtimeDevice = 0, // console/desktop device (e.g. PS4 AudioOut)
  OfflineFile = 1,    // deterministic host sink (e.g. WAV writer)
};

struct AudioBackendInfo {
  std::string_view name;
  BackendKind kind = BackendKind::RealtimeDevice;
  AudioSpec spec{};                                // sample rate/channels the backend renders
  size_t preferredBlockFrames = kDefaultBlockFrames; // grain/callback block size
  SampleFormat outputFormat = SampleFormat::Int16; // format written to the device/file
  bool realtime = false;                           // true only for a realtime device backend
};

struct AudioBackendStatus {
  bool open = false;
  bool running = false;
  uint64_t callbacks = 0;     // render callback invocations
  uint64_t framesRendered = 0; // frames pulled from the callback
  uint64_t framesOutput = 0;   // frames submitted to device/file
  uint64_t underruns = 0;      // output starvation detected by the backend
  uint64_t errors = 0;         // device/file errors
};

// Backend interface shared by the host WAV sink (WavFileBackend) and the planned PS4
// AudioOut backend (see docs/audio/PS4_AUDIO_BACKEND.md).
//
// Lifecycle:
//   open(spec, callback, user) -> [start() -> produce/stream -> stop()] -> close()
//   - open() validates the spec and accepts the render callback; it does not start output.
//   - start() begins producing output. Realtime backends drive the callback from their own
//     audio thread; offline backends expose an explicit pump (WavFileBackend::renderOffline).
//   - stop() stops output and finalizes output state (for WAV: patches header sizes).
//   - close() releases all resources; safe to call repeatedly.
// Backends are not thread-safe; control calls come from one control thread.
class AudioBackend {
public:
  virtual ~AudioBackend() = default;

  virtual AudioBackendInfo info() const = 0;

  // Validates `spec` (48 kHz / 2 channels for PS4-class devices) and binds the callback.
  // Returns false and fills *error (when non-null) on failure.
  virtual bool open(const AudioSpec& spec, AudioRenderCallback callback, void* user,
                    std::string* error = nullptr) = 0;

  virtual bool start() = 0;
  virtual void stop() = 0;
  virtual void close() = 0;
  virtual bool isRunning() const = 0;
  virtual AudioBackendStatus status() const = 0;
};

} // namespace dg::audio
