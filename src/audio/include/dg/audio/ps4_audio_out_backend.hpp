#pragma once

#include "dg/audio/audio_backend.hpp"

#include <atomic>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>
#include <thread>
#include <vector>

#if !defined(__ORBIS__)
#include <chrono>
#include <condition_variable>
#include <mutex>
#endif

namespace dg::audio {

// ---------------------------------------------------------------------------
// PS4 AudioOut constants (task s02)
//
// Evidence: OpenOrbis v0.5.4 (commit 0a1aaf9dd4a92695538bdeb09fb056d06dd11725)
//   include/orbis/AudioOut.h        SHA-256 A1832E30...211348
//   include/orbis/_types/audio_out.h SHA-256 4D8AD467...C4674
//   include/orbis/_types/user.h     ORBIS_USER_SERVICE_USER_ID_SYSTEM = 0xFF
//   samples/audio-wav/audio-wav/main.cpp (MAIN port, 48000 Hz, S16 stereo)
// Third-party (shadPS4/fpPS4, see docs/ps4/audio_backend.md section 3.3):
//   allowed block lengths 256..2048 step 256, VOLUME_0DB = 32768, volume flags
//   L=1 / R=2, and the 0x8026xxxx error code table. These values are NOT in the
//   OpenOrbis headers and must be confirmed on PS4 hardware (task c12).
// ---------------------------------------------------------------------------

inline constexpr uint32_t kPs4AudioOutSampleRate = 48000;
inline constexpr uint16_t kPs4AudioOutChannels = 2;
inline constexpr size_t kPs4AudioOutMinBlockFrames = 256;
inline constexpr size_t kPs4AudioOutMaxBlockFrames = 2048;
inline constexpr size_t kPs4AudioOutBlockStepFrames = 256;
// Task s02 requires 1024-frame S16 stereo blocks. c10's document used 512 as the
// default and allowed 256..2048; any allowed size is selectable via
// Ps4AudioOutConfig::blockFrames.
inline constexpr size_t kPs4AudioOutDefaultBlockFrames = 1024;

inline constexpr int32_t kPs4AudioOutPortTypeMain = 0;      // ORBIS_AUDIO_OUT_PORT_TYPE_MAIN
inline constexpr int32_t kPs4AudioOutFormatS16Stereo = 1;   // ORBIS_AUDIO_OUT_PARAM_FORMAT_S16_STEREO
inline constexpr int32_t kPs4AudioOutUserIdSystem = 0xFF;   // ORBIS_USER_SERVICE_USER_ID_SYSTEM
inline constexpr int32_t kPs4AudioOutVolume0Db = 32768;     // 1 << 15 (third-party)
inline constexpr int32_t kPs4AudioOutVolumeFlagLeft = 1;    // third-party
inline constexpr int32_t kPs4AudioOutVolumeFlagRight = 2;   // third-party
inline constexpr int32_t kPs4AudioOutVolumeFlagsStereo = 3; // L | R

// libSceAudioOut error codes (signed int32; third-party shadPS4/fpPS4 evidence).
inline constexpr int32_t kPs4AudioOutErrorNotOpened = static_cast<int32_t>(0x80260001u);
inline constexpr int32_t kPs4AudioOutErrorBusy = static_cast<int32_t>(0x80260002u);
inline constexpr int32_t kPs4AudioOutErrorInvalidPort = static_cast<int32_t>(0x80260003u);
inline constexpr int32_t kPs4AudioOutErrorInvalidPointer = static_cast<int32_t>(0x80260004u);
inline constexpr int32_t kPs4AudioOutErrorPortFull = static_cast<int32_t>(0x80260005u);
inline constexpr int32_t kPs4AudioOutErrorInvalidSize = static_cast<int32_t>(0x80260006u);
inline constexpr int32_t kPs4AudioOutErrorInvalidFormat = static_cast<int32_t>(0x80260007u);
inline constexpr int32_t kPs4AudioOutErrorInvalidSampleFreq = static_cast<int32_t>(0x80260008u);
inline constexpr int32_t kPs4AudioOutErrorInvalidVolume = static_cast<int32_t>(0x80260009u);
inline constexpr int32_t kPs4AudioOutErrorInvalidPortType = static_cast<int32_t>(0x8026000Au);
inline constexpr int32_t kPs4AudioOutErrorInvalidConfType = static_cast<int32_t>(0x8026000Cu);
inline constexpr int32_t kPs4AudioOutErrorOutOfMemory = static_cast<int32_t>(0x8026000Du);
inline constexpr int32_t kPs4AudioOutErrorAlreadyInit = static_cast<int32_t>(0x8026000Eu);
inline constexpr int32_t kPs4AudioOutErrorNotInit = static_cast<int32_t>(0x8026000Fu);
inline constexpr int32_t kPs4AudioOutErrorMemory = static_cast<int32_t>(0x80260010u);
inline constexpr int32_t kPs4AudioOutErrorSystemResource = static_cast<int32_t>(0x80260011u);
inline constexpr int32_t kPs4AudioOutErrorTransEvent = static_cast<int32_t>(0x80260012u);
inline constexpr int32_t kPs4AudioOutErrorInvalidFlag = static_cast<int32_t>(0x80260013u);
inline constexpr int32_t kPs4AudioOutErrorInvalidMixLevel = static_cast<int32_t>(0x80260014u);
inline constexpr int32_t kPs4AudioOutErrorInvalidArg = static_cast<int32_t>(0x80260015u);
inline constexpr int32_t kPs4AudioOutErrorInvalidParam = static_cast<int32_t>(0x80260016u);

// Returns the documented symbolic name for a PS4 AudioOut error code, or
// "UNKNOWN" when the code is not in the 0x80260001..0x80260016 table.
const char* ps4AudioOutErrorName(int32_t error) noexcept;

// Configuration for Ps4AudioOutBackend.
//
// PS4 path (__ORBIS__): opens ONE main port with
//   sceAudioOutOpen(ORBIS_USER_SERVICE_USER_ID_SYSTEM,
//                   ORBIS_AUDIO_OUT_PORT_TYPE_MAIN, portNo,
//                   blockFrames, 48000,
//                   ORBIS_AUDIO_OUT_PARAM_FORMAT_S16_STEREO)
// Host path: uses FakePs4AudioOutDevice with the same validation and calls.
struct Ps4AudioOutConfig {
  int32_t portNo = 0;                          // 3rd argument of sceAudioOutOpen
  size_t blockFrames = kPs4AudioOutDefaultBlockFrames; // 1024-frame S16 stereo blocks
  bool applyHardwareVolume = true;             // pin port volume on open (0 dB by default)
  int32_t volumeLeft = kPs4AudioOutVolume0Db;  // 0..32768
  int32_t volumeRight = kPs4AudioOutVolume0Db; // 0..32768
  // Host fake only: device ring capacity in blocks (finite queue model). A normal
  // pump/consume test keeps at most `deviceQueueBlocks` blocks queued.
  size_t deviceQueueBlocks = 4;
  // Dedicated audio thread (task s11). On PS4 start() always spawns a thread;
  // on host the s02 default (false) keeps deterministic manual pumping through
  // pumpBlock(). Ps4AudioRuntime sets this to true and uses the same
  // renderAndSubmitBlock() loop as the console path.
  bool useAudioThread = false;
  // Host only: when useAudioThread is true and blockingOutput is true, the fake
  // output() call blocks while the device queue is full (modelling the expected
  // blocking sceAudioOutOutput behaviour) until consumeFrames() frees a slot or
  // stop() aborts the wait. Ignored on PS4 (real calls always block as the
  // driver decides).
  bool blockingOutput = false;
};

#if !defined(__ORBIS__)

// Fixed-capacity stereo S16 frame ring buffer used by the host fake device.
// Whole-frame operations only; single-threaded by contract.
class S16StereoRingBuffer {
public:
  explicit S16StereoRingBuffer(size_t capacityFrames);

  S16StereoRingBuffer(const S16StereoRingBuffer&) = delete;
  S16StereoRingBuffer& operator=(const S16StereoRingBuffer&) = delete;

  size_t capacityFrames() const noexcept { return capacityFrames_; }
  size_t availableFrames() const noexcept { return available_; }
  size_t freeFrames() const noexcept { return capacityFrames_ - available_; }
  bool empty() const noexcept { return available_ == 0; }
  bool full() const noexcept { return available_ == capacityFrames_; }

  // Writes `frames` stereo frames (2 * frames int16 samples, interleaved L R).
  // All-or-nothing: returns 0 without modifying the ring if `frames` exceeds
  // freeFrames() or `interleavedStereo` is null. Returns frames written otherwise.
  size_t write(const int16_t* interleavedStereo, size_t frames) noexcept;

  // Reads up to `frames` stereo frames. Returns the number of frames actually read
  // (short read when fewer frames are available; destination is not zero-filled).
  size_t read(int16_t* interleavedStereo, size_t frames) noexcept;

  void clear() noexcept;

private:
  std::vector<int16_t> data_;
  size_t capacityFrames_ = 0;
  size_t readPos_ = 0;  // frame index
  size_t writePos_ = 0; // frame index
  size_t available_ = 0; // frames
};

// Deterministic host model of the libSceAudioOut calls used by
// Ps4AudioOutBackend. It mirrors the documented OpenOrbis call sequence and
// third-party parameter/error validation, while adding an explicit "play"
// pump (`consumeFrames`) and a fixed-size device ring so tests can exercise
// underrun, overrun, drain and volume deterministically without threads/time.
//
// Semantics implemented (see docs/audio/ps4_audio_out_backend.md):
//   init()      -> 0 on first call, kPs4AudioOutErrorAlreadyInit afterwards
//   open()      -> validates init/length/rate/format/busy, allocates ring, returns
//                  handle (>= 1) or a negative error code
//   output(h,d) -> data != nullptr: copies one blockFrames block into the ring;
//                  returns blockFrames on success, or kPs4AudioOutErrorBusy while
//                  counting an overrun (dropped block) when the ring cannot fit it.
//                  data == nullptr (drain): pops/clears all queued frames, counts
//                  drainedFrames and drainCalls, returns 0.
//   setVolume() -> flags 1=L, 2=R, 3=both; each volume must be 0..32768
//                  (kPs4AudioOutVolume0Db); returns 0 or a negative error code.
//   close()     -> closes the handle, drops queued data, returns 0.
class FakePs4AudioOutDevice {
public:
  explicit FakePs4AudioOutDevice(size_t queueBlocks = 4, bool blockingOutput = false);

  FakePs4AudioOutDevice(const FakePs4AudioOutDevice&) = delete;
  FakePs4AudioOutDevice& operator=(const FakePs4AudioOutDevice&) = delete;

  int32_t init();
  int32_t open(uint32_t length, uint32_t sampleRate, uint32_t format);
  int32_t output(int32_t handle, const void* data);
  int32_t setVolume(int32_t handle, int32_t flags, int32_t* volumes);
  int32_t close(int32_t handle);

  // Deterministic device playback pump: copies up to `frames` stereo frames from
  // the device ring into `outInterleavedStereo` and fills any missing frames with
  // silence. Returns the number of real frames popped. A shortfall increments
  // underrunEvents/underrunFrames. In blocking mode it also wakes a writer
  // blocked in output().
  size_t consumeFrames(int16_t* outInterleavedStereo, size_t frames);

  // Threaded mock mode (task s11). When enabled, output(data) waits on a
  // condition variable while the ring has no room for a whole block instead of
  // returning BUSY; consumeFrames(), close(), or abortBlockingWait() wake it.
  // abortBlockingWait() makes a blocked/pending output() return BUSY without
  // counting an overrun, for orderly stop() of a blocked audio thread.
  void setBlocking(bool blocking);
  bool blocking() const noexcept;
  void abortBlockingWait() noexcept;
  void clearBlockingAbort() noexcept;

  // Test synchronisation helpers: return true when the condition became true
  // before the timeout elapsed, false otherwise.
  bool waitForQueuedBlocks(size_t blocks, uint32_t timeoutMs) const;
  bool waitForBlockedOutput(uint32_t timeoutMs) const;
  bool waitForBlockedOutputCount(uint64_t count, uint32_t timeoutMs) const;
  bool waitForOutputCalls(uint64_t count, uint32_t timeoutMs) const;

  bool initialized() const noexcept;
  bool portOpen() const noexcept;
  int32_t handle() const noexcept;
  size_t blockFrames() const noexcept;
  size_t queueCapacityFrames() const noexcept;
  size_t queuedFrames() const noexcept;
  size_t queuedBlocks() const noexcept;
  int32_t volumeLeft() const noexcept;
  int32_t volumeRight() const noexcept;

  uint64_t initCalls() const noexcept;
  uint64_t openCalls() const noexcept;
  uint64_t outputCalls() const noexcept;
  uint64_t setVolumeCalls() const noexcept;
  uint64_t closeCalls() const noexcept;
  uint64_t submittedBlocks() const noexcept;
  uint64_t submittedFrames() const noexcept;
  uint64_t consumedFrames() const noexcept;
  uint64_t underrunEvents() const noexcept;
  uint64_t underrunFrames() const noexcept;
  uint64_t overrunEvents() const noexcept;
  uint64_t overrunFrames() const noexcept;
  uint64_t drainCalls() const noexcept;
  uint64_t drainedFrames() const noexcept;
  uint64_t blockedOutputEvents() const noexcept;
  bool outputBlocked() const noexcept;

private:
  mutable std::mutex mutex_;
  mutable std::condition_variable cv_;

  size_t queueBlocks_ = 4;
  bool blocking_ = false;
  bool abortWait_ = false;
  bool outputBlocked_ = false;
  bool initialized_ = false;
  bool portOpen_ = false;
  int32_t handle_ = -1;
  int32_t nextHandle_ = 1;
  size_t blockFrames_ = 0;
  int32_t volumeLeft_ = kPs4AudioOutVolume0Db;
  int32_t volumeRight_ = kPs4AudioOutVolume0Db;
  std::unique_ptr<S16StereoRingBuffer> ring_;

  uint64_t initCalls_ = 0;
  uint64_t openCalls_ = 0;
  uint64_t outputCalls_ = 0;
  uint64_t setVolumeCalls_ = 0;
  uint64_t closeCalls_ = 0;
  uint64_t submittedBlocks_ = 0;
  uint64_t submittedFrames_ = 0;
  uint64_t consumedFrames_ = 0;
  uint64_t underrunEvents_ = 0;
  uint64_t underrunFrames_ = 0;
  uint64_t overrunEvents_ = 0;
  uint64_t overrunFrames_ = 0;
  uint64_t drainCalls_ = 0;
  uint64_t drainedFrames_ = 0;
  uint64_t blockedOutputEvents_ = 0;
};

#endif // !defined(__ORBIS__)

// PS4 audio output backend implementing dg::audio::AudioBackend on top of
// libSceAudioOut (OpenOrbis <orbis/AudioOut.h>).
//
// Compile-time selection:
//   - __ORBIS__ defined  -> real PS4 path: sceUserServiceInitialize (optional,
//     once), sceAudioOutInit (once), sceAudioOutOpen(MAIN, portNo, blockFrames,
//     48000, S16_STEREO), sceAudioOutSetVolume(handle, 3, {L,R}),
//     sceAudioOutOutput(handle, block) from a render thread, drain with
//     sceAudioOutOutput(handle, nullptr), and sceAudioOutClose(handle).
//   - otherwise          -> host deterministic path using FakePs4AudioOutDevice;
//     start() spawns no thread and host tests call pumpBlock()/pumpBlocks().
//
// Lifecycle (matches AudioBackend):
//   open(spec, callback, user) -> start() -> [pump/stream] -> stop() -> close()
//   * open() validates 48000 Hz / 2 channels / block size, initializes the
//     audio system, opens the MAIN port, allocates scratch buffers and applies
//     the initial hardware volume. It does not start output.
//   * start() begins output (PS4: spawns the audio thread; host: arms pump).
//   * stop() stops output, joins the audio thread (PS4) and drains the port
//     with sceAudioOutOutput(handle, nullptr). Idempotent per start session.
//   * close() stops/drains if needed and calls sceAudioOutClose(handle).
//     Idempotent; open() may be called again afterwards.
//
// Audio-thread rules: only atomics, preallocated float/S16 scratch and the
// render callback are touched in the block loop (no allocation, locks or I/O).
// The two alternating S16 scratch blocks protect against a driver that returns
// from sceAudioOutOutput before the DMA has consumed the previous buffer.
class Ps4AudioOutBackend final : public AudioBackend {
public:
  explicit Ps4AudioOutBackend(Ps4AudioOutConfig config = {});
  ~Ps4AudioOutBackend() override;

  Ps4AudioOutBackend(const Ps4AudioOutBackend&) = delete;
  Ps4AudioOutBackend& operator=(const Ps4AudioOutBackend&) = delete;
  Ps4AudioOutBackend(Ps4AudioOutBackend&&) = delete;
  Ps4AudioOutBackend& operator=(Ps4AudioOutBackend&&) = delete;

  AudioBackendInfo info() const override;
  bool open(const AudioSpec& spec, AudioRenderCallback callback, void* user,
            std::string* error = nullptr) override;
  bool start() override;
  void stop() override;
  void close() override;
  bool isRunning() const override;
  AudioBackendStatus status() const override;

  const Ps4AudioOutConfig& config() const noexcept { return config_; }

  // Sets hardware port volume for left/right in [0, 32768] (32768 == 0 dB).
  // Uses sceAudioOutSetVolume(handle, 3, vols) on PS4 and the fake equivalent on
  // host. Returns false (without changing state) when closed, out of range, or
  // when the device call fails; in the device-failure case status().errors and
  // lastDeviceError() are updated.
  bool setVolume(int32_t left, int32_t right, std::string* error = nullptr);
  int32_t volumeLeft() const noexcept {
    return volumeLeft_.load(std::memory_order_relaxed);
  }
  int32_t volumeRight() const noexcept {
    return volumeRight_.load(std::memory_order_relaxed);
  }
  // Last negative device return code observed in this session (0 if none).
  int32_t lastDeviceError() const noexcept {
    return lastDeviceError_.load(std::memory_order_acquire);
  }
  // Current port handle, or -1 when closed/not opened.
  int32_t deviceHandle() const noexcept { return handle_; }
  size_t blockFrames() const noexcept { return blockFrames_; }
  // Successful output frames submitted in this open session (atomic; safe to
  // read from any thread). Advances only after platformOutput() succeeds.
  uint64_t framesSubmitted() const noexcept {
    return framesOutput_.load(std::memory_order_acquire);
  }

#if !defined(__ORBIS__)
  // Deterministic one-block pump for host tests: requires open() + start().
  // Invokes the callback for exactly blockFrames() stereo frames, converts the
  // float block to S16 with convertFloatToPcm16(), and submits one block to the
  // fake device. Returns false (with *error filled) if not running or if the
  // fake device reports an error (e.g. queue overrun -> BUSY).
  bool pumpBlock(std::string* error = nullptr);
  bool pumpBlocks(size_t blockCount, std::string* error = nullptr);

  FakePs4AudioOutDevice& fakeDevice() noexcept { return fakeDevice_; }
  const FakePs4AudioOutDevice& fakeDevice() const noexcept { return fakeDevice_; }
#endif

private:
  int32_t platformInitSystem();
  int32_t platformOpenPort();
  int32_t platformSetVolume(int32_t left, int32_t right);
  int32_t platformOutput(const int16_t* interleavedStereo);
  int32_t platformDrain();
  int32_t platformClosePort();

  // Renders one block through the callback, converts to S16, submits it, and
  // updates atomics. Real-time safe except for the callback itself.
  bool renderAndSubmitBlock();

  // Dedicated audio thread body, shared by the PS4 path and host runtime mode.
  void audioThreadMain();
  std::thread thread_;

  Ps4AudioOutConfig config_;
  AudioRenderCallback callback_ = nullptr;
  void* user_ = nullptr;
  int32_t handle_ = -1;
  size_t blockFrames_ = kPs4AudioOutDefaultBlockFrames;
  size_t blockIndex_ = 0; // toggles between the two S16 blocks (audio thread only)
#if !defined(__ORBIS__)
  bool systemInitialized_ = false;
#endif
  bool drained_ = true; // control thread only

  std::atomic<bool> open_{false};
  std::atomic<bool> running_{false};
  std::atomic<bool> stopRequested_{false};
  std::atomic<uint64_t> callbacks_{0};
  std::atomic<uint64_t> framesRendered_{0};
  std::atomic<uint64_t> framesOutput_{0};
  std::atomic<uint64_t> errors_{0};
  std::atomic<int32_t> lastDeviceError_{0};
  std::atomic<int32_t> volumeLeft_{kPs4AudioOutVolume0Db};
  std::atomic<int32_t> volumeRight_{kPs4AudioOutVolume0Db};

  std::vector<float> floatBlock_;
  std::vector<int16_t> s16BlockA_;
  std::vector<int16_t> s16BlockB_;

#if !defined(__ORBIS__)
  FakePs4AudioOutDevice fakeDevice_;
#endif
};

} // namespace dg::audio
