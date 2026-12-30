#pragma once

// Production PS4 audio output runtime (task s11).
//
// Ps4AudioRuntime turns the s02 Ps4AudioOutBackend into the production output
// path:
//   - dedicated audio thread: on PS4 the backend thread blocks inside
//     sceAudioOutOutput(handle, block) and drains once with
//     sceAudioOutOutput(handle, nullptr) on stop; on host the same block loop
//     runs against a blocking FakePs4AudioOutDevice (unless hostBlockingOutput
//     is disabled to exercise device-error telemetry).
//   - lock-free SPSC command transfer from the game/control thread; commands are
//     drained at the start of every audio block and execute on the audio thread
//     against the d06 Mixer or g05 CueController (whose APIs are single-threaded).
//   - integration with the current mixer API: openWithMixer(), or
//     openWithController() (uses CueController::renderFloat and routes bus gain /
//     mute / stop commands into it), or openWithCallback() (e.g. a future r20
//     audio service's own render callback wrapping Mixer/CueController/r20 state).
//   - volume/mute: software output gain/mute (immediate atomics, exact-zero mute
//     while the mixer keeps advancing) plus hardware port volume delegation.
//   - sample-rate/channel negotiation (negotiatePs4AudioOutput) against the PS4
//     S16 stereo 48 kHz device format.
//   - telemetry: command queue drops/max depth, rendered/submitted blocks,
//     paused blocks, device errors, underrun/overrun counters (host fake;
//     device-side underruns are not observable through the OpenOrbis AudioOut
//     header on PS4), hardware volumes, clock state.
//   - clock output for A/V sync: monotonic media clock snapshot
//     (mediaFrames = frames actually rendered while playing, base seconds
//     re-anchored by queued Seek commands, frozen while paused) plus an optional
//     audio-thread observer hook for AudioMasterClock::onSamplesRendered().
//
// Threading / lifetime rules:
//   - open*/start/stop/close/setVolume/setClockObserver are control-thread calls;
//     only one control thread may call them. Do not call them from the render
//     callback or the audio thread.
//   - enqueueCommand() is single-producer (game thread) / single-consumer
//     (audio thread); it never allocates or blocks. A full ring returns false and
//     increments commandsDropped.
//   - The Mixer/CueController/callback user data must stay alive from open()
//     until after close(); the callbacks may be invoked on the audio thread.
//     All Mixer/CueController mutations must go through enqueueCommand() (or the
//     runtime's own controls), never from the game thread while the runtime runs.
//   - setOutputGain(), setMuted(), telemetry(), clockState(), mediaTimeSeconds()
//     and enqueueCommand() are safe from any thread while open.
//   - In the render path the runtime performs no heap allocation, locks, I/O or
//     logging; it drains commands, renders through the configured source,
//     applies output gain/mute, converts to S16 in the backend and calls the
//     observer.

#include "dg/audio/audio_backend.hpp"
#include "dg/audio/mixer.hpp"
#include "dg/audio/ps4_audio_out_backend.hpp"

#include <array>
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <string>
#include <type_traits>

namespace dg::audio {

class CueController;

// ---------------------------------------------------------------------------
// Format negotiation
// ---------------------------------------------------------------------------

enum class Ps4AudioSpecMatch : uint8_t {
  Exact = 0,              // requested == 48000 Hz stereo (accepted unchanged)
  ConversionRequired = 1, // valid rate/channels, but needs offline/other conversion
  Unsupported = 2,        // malformed spec (zero rate/channels or >2 channels)
};

const char* ps4AudioSpecMatchName(Ps4AudioSpecMatch match) noexcept;

struct Ps4AudioNegotiationResult {
  Ps4AudioSpecMatch match = Ps4AudioSpecMatch::Unsupported;
  AudioSpec requested{};
  AudioSpec device{kPs4AudioOutSampleRate, kPs4AudioOutChannels}; // always 48 kHz stereo
  bool accepted = false;             // true only for Exact
  bool needsRateConversion = false;  // requested.sampleRate != 48000 (1/2 channels)
  bool needsChannelConversion = false; // requested.channels == 1 (48 kHz or converted)
  std::string reason;
};

// Negotiates an application AudioSpec against the only format libSceAudioOut
// exposes in OpenOrbis (48000 Hz, S16 stereo MAIN port). Exact requests are
// accepted; mono or non-48 kHz requests report the conversion required and the
// 48 kHz stereo device spec; malformed specs are Unsupported.
Ps4AudioNegotiationResult negotiatePs4AudioOutput(const AudioSpec& requested);

// ---------------------------------------------------------------------------
// Command ring (single-producer / single-consumer, fixed capacity)
// ---------------------------------------------------------------------------

enum class Ps4AudioCommandType : uint8_t {
  None = 0,
  SetBusGain = 1,   // bus + value (linear gain, clamped by Mixer/CueController)
  SetBusMuted = 2,  // bus + value != 0 -> muted
  StopAllVoices = 3, // controller: stop BGM/SE/Voice; mixer: stopAllVoices
  Pause = 4,        // stop rendering and clock; output silence blocks
  Resume = 5,       // resume rendering/clock where they paused
  Seek = 6,         // seconds = new media timeline base
};

struct Ps4AudioCommand {
  Ps4AudioCommandType type = Ps4AudioCommandType::None;
  BusId bus = BusId::Master;
  uint8_t reserved0 = 0;
  uint16_t reserved1 = 0;
  float value = 0.0f;
  double seconds = 0.0;
};

static_assert(std::is_trivially_copyable<Ps4AudioCommand>::value,
              "Ps4AudioCommand must be trivially copyable for the lock-free ring");

inline Ps4AudioCommand makeBusGainCommand(BusId bus, float gain) noexcept {
  Ps4AudioCommand command;
  command.type = Ps4AudioCommandType::SetBusGain;
  command.bus = bus;
  command.value = gain;
  return command;
}

inline Ps4AudioCommand makeBusMutedCommand(BusId bus, bool muted) noexcept {
  Ps4AudioCommand command;
  command.type = Ps4AudioCommandType::SetBusMuted;
  command.bus = bus;
  command.value = muted ? 1.0f : 0.0f;
  return command;
}

inline Ps4AudioCommand makeStopAllVoicesCommand() noexcept {
  Ps4AudioCommand command;
  command.type = Ps4AudioCommandType::StopAllVoices;
  return command;
}

inline Ps4AudioCommand makePauseCommand() noexcept {
  Ps4AudioCommand command;
  command.type = Ps4AudioCommandType::Pause;
  return command;
}

inline Ps4AudioCommand makeResumeCommand() noexcept {
  Ps4AudioCommand command;
  command.type = Ps4AudioCommandType::Resume;
  return command;
}

inline Ps4AudioCommand makeSeekCommand(double mediaSeconds) noexcept {
  Ps4AudioCommand command;
  command.type = Ps4AudioCommandType::Seek;
  command.seconds = mediaSeconds;
  return command;
}

// Bounded lock-free SPSC ring (256 entries, power-of-two). head_ is written
// only by push(); tail_ only by pop(). clear() must only be called while both
// sides are quiescent (open()/close() on the control thread).
class Ps4AudioCommandRing {
public:
  static constexpr size_t kCapacity = 256;
  static constexpr size_t kMask = kCapacity - 1;
  static_assert((kCapacity & kMask) == 0, "capacity must be a power of two");

  bool push(const Ps4AudioCommand& command) noexcept;
  bool pop(Ps4AudioCommand& out) noexcept;
  size_t size() const noexcept;
  bool empty() const noexcept;
  bool full() const noexcept;
  void clear() noexcept;

private:
  // head_/tail_ are plain relaxed/acquire-release atomics (no alignas(64): MSVC
  // /W4 C4324 warns on padding introduced by over-aligned members and the ring
  // is not a throughput bottleneck for 256 commands per audio block).
  std::array<Ps4AudioCommand, kCapacity> slots_{};
  std::atomic<uint32_t> head_{0}; // producer position
  std::atomic<uint32_t> tail_{0}; // consumer position
};

// ---------------------------------------------------------------------------
// Runtime configuration and telemetry
// ---------------------------------------------------------------------------

struct Ps4AudioRuntimeConfig {
  Ps4AudioOutConfig backend{};
  // Host only: block output() while the fake device queue is full (default).
  // Set false to exercise the non-blocking BUSY/overrun error path.
  bool hostBlockingOutput = true;
  float outputGain = 1.0f; // 0..kMaxGain, finite
  bool startMuted = false;
  bool startPaused = false;
};

struct Ps4AudioTelemetry {
  bool open = false;
  bool running = false;
  bool paused = false;
  bool muted = false;
  bool clockPlaying = false;
  uint32_t sampleRate = kPs4AudioOutSampleRate;
  uint16_t channels = kPs4AudioOutChannels;
  size_t blockFrames = 0;
  int32_t deviceHandle = -1;
  int32_t lastDeviceError = 0;
  int32_t hardwareVolumeLeft = kPs4AudioOutVolume0Db;
  int32_t hardwareVolumeRight = kPs4AudioOutVolume0Db;
  float outputGain = 1.0f;

  uint64_t callbacks = 0;      // non-paused render callback invocations
  uint64_t blocksRendered = 0; // == callbacks
  uint64_t pausedBlocks = 0;   // silence blocks emitted while paused
  uint64_t framesRendered = 0; // media frames rendered while playing
  uint64_t blocksSubmitted = 0;
  uint64_t framesSubmitted = 0; // successful device output frames

  uint64_t underrunEvents = 0; // host device mock; 0 on PS4 (not exposed)
  uint64_t underrunFrames = 0;
  uint64_t overrunEvents = 0;  // host device mock; 0 on PS4
  uint64_t overrunFrames = 0;
  uint64_t deviceErrors = 0;   // negative device returns
  uint64_t drainCalls = 0;     // host mock drain calls
  uint64_t drainedFrames = 0;

  uint64_t commandsEnqueued = 0;
  uint64_t commandsApplied = 0;
  uint64_t commandsDropped = 0; // full ring or invalid/closed enqueue
  uint64_t commandMaxDepth = 0;
  uint64_t commandsPending = 0; // current ring depth

  uint64_t pauses = 0;
  uint64_t resumes = 0;
  uint64_t seeks = 0;

  uint64_t clockMediaFrames = 0; // frames counted on the media timeline
  double mediaTimeSeconds = 0.0;
};

struct Ps4AudioClockState {
  bool running = false; // backend running
  bool playing = false; // not paused
  uint32_t sampleRate = kPs4AudioOutSampleRate;
  uint64_t mediaFrames = 0;     // non-paused rendered frames
  uint64_t submittedFrames = 0; // frames accepted by the device
  double baseSeconds = 0.0;     // latest seek base
  double mediaTimeSeconds = 0.0;
  uint64_t underrunEvents = 0;
};

// Audio-thread observer invoked once per non-paused rendered block after the
// source, gain and mute have been applied (before S16 conversion/output).
// It must be real-time safe. `framesThisBlock` is in stereo frames at 48 kHz.
// Typical A/V wiring:
//   static void bridge(void* user, uint32_t, uint64_t frames) {
//     static_cast<dg::avsync::AudioMasterClock*>(user)->onSamplesRendered(frames);
//   }
using Ps4AudioClockObserver = void (*)(void* user, uint32_t sampleRate,
                                       uint64_t framesThisBlock);

class Ps4AudioRuntime {
public:
  explicit Ps4AudioRuntime(Ps4AudioRuntimeConfig config = {});
  ~Ps4AudioRuntime();

  Ps4AudioRuntime(const Ps4AudioRuntime&) = delete;
  Ps4AudioRuntime& operator=(const Ps4AudioRuntime&) = delete;
  Ps4AudioRuntime(Ps4AudioRuntime&&) = delete;
  Ps4AudioRuntime& operator=(Ps4AudioRuntime&&) = delete;

  // Open the runtime. `requested` must negotiate to Exact (48000 Hz stereo).
  // Exactly one source must be bound per open. openWithMixer() renders through
  // d06 Mixer::renderFloat and applies commands to the mixer.
  // openWithController() renders through g05 CueController::renderFloat and
  // routes bus gain/mute/stop commands into the controller. openWithCallback()
  // invokes the callback directly; bus commands are ignored (the callback owner
  // handles its own state, e.g. a future r20 AudioService).
  bool openWithMixer(const AudioSpec& requested, Mixer* mixer,
                     std::string* error = nullptr);
  bool openWithController(const AudioSpec& requested, CueController* controller,
                          std::string* error = nullptr);
  bool openWithCallback(const AudioSpec& requested, AudioRenderCallback callback, void* user,
                        std::string* error = nullptr);

  bool start();
  void stop();
  void close();

  bool isOpen() const noexcept { return open_.load(std::memory_order_acquire); }
  bool isRunning() const noexcept { return backend_.isRunning(); }

  Ps4AudioNegotiationResult negotiation() const noexcept { return negotiation_; }
  AudioSpec deviceSpec() const noexcept {
    return AudioSpec{kPs4AudioOutSampleRate, kPs4AudioOutChannels};
  }

  // Command enqueue (single game-thread producer). Returns false and increments
  // commandsDropped when closed, when a Seek carries a non-finite time, or when
  // the 256-entry ring is full.
  bool enqueueCommand(const Ps4AudioCommand& command) noexcept;
  bool seek(double mediaSeconds) noexcept;
  bool setPaused(bool paused) noexcept;

  // Software output gain/mute (immediate atomics read at block start).
  // setOutputGain rejects non-finite values and clamps to [0, kMaxGain].
  bool setOutputGain(float gain) noexcept;
  float outputGain() const noexcept {
    return outputGain_.load(std::memory_order_relaxed);
  }
  void setMuted(bool muted) noexcept { muted_.store(muted, std::memory_order_release); }
  bool muted() const noexcept { return muted_.load(std::memory_order_acquire); }

  // Hardware port volume (control thread only; delegates to Ps4AudioOutBackend).
  bool setVolume(int32_t left, int32_t right, std::string* error = nullptr);

  // Audio-thread clock observer. Set before start() or after stop(); the user
  // pointer must stay valid until after close().
  void setClockObserver(Ps4AudioClockObserver observer, void* user) noexcept;

  Ps4AudioClockState clockState() const noexcept;
  double mediaTimeSeconds() const noexcept { return clockState().mediaTimeSeconds; }
  Ps4AudioTelemetry telemetry() const noexcept;

  Ps4AudioOutBackend& backend() noexcept { return backend_; }
  const Ps4AudioOutBackend& backend() const noexcept { return backend_; }

private:
  enum class SourceKind : uint8_t { None = 0, Mixer = 1, Controller = 2, Callback = 3 };

  bool openInternal(const AudioSpec& requested, SourceKind kind, Mixer* mixer,
                    CueController* controller, AudioRenderCallback callback, void* user,
                    std::string* error);

  static void renderTrampoline(void* user, float* interleavedStereo, size_t frames) noexcept;
  void renderBlock(float* interleavedStereo, size_t frames) noexcept;
  void drainCommands() noexcept;
  void executeCommand(const Ps4AudioCommand& command) noexcept;
  void updateMaxCommandDepth() noexcept;
  void seekClockFromAudioThread(double mediaSeconds) noexcept;

  Ps4AudioRuntimeConfig config_;
  Ps4AudioOutBackend backend_;
  Ps4AudioNegotiationResult negotiation_{};
  Ps4AudioCommandRing commands_;

  SourceKind sourceKind_ = SourceKind::None;
  Mixer* mixer_ = nullptr;
  CueController* controller_ = nullptr;
  AudioRenderCallback callback_ = nullptr;
  void* callbackUser_ = nullptr;

  std::atomic<bool> open_{false};
  std::atomic<bool> paused_{false};
  std::atomic<bool> muted_{false};
  std::atomic<float> outputGain_{1.0f};

  std::atomic<Ps4AudioClockObserver> observer_{nullptr};
  void* observerUser_ = nullptr;

  std::atomic<uint64_t> callbacks_{0};
  std::atomic<uint64_t> pausedBlocks_{0};
  std::atomic<uint64_t> framesRendered_{0};

  std::atomic<uint64_t> commandsEnqueued_{0};
  std::atomic<uint64_t> commandsApplied_{0};
  std::atomic<uint64_t> commandsDropped_{0};
  std::atomic<uint64_t> commandMaxDepth_{0};
  std::atomic<uint64_t> pauses_{0};
  std::atomic<uint64_t> resumes_{0};
  std::atomic<uint64_t> seeks_{0};

  // Seqlock-protected seek anchor: mediaTime = base + (framesRendered - seekFrame) / 48000.
  std::atomic<uint32_t> clockSeq_{0};
  std::atomic<double> clockBaseSeconds_{0.0};
  std::atomic<uint64_t> clockSeekFrame_{0};
};

} // namespace dg::audio
