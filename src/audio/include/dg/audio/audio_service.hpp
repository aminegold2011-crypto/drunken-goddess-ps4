#pragma once

#include "dg/audio/asset_registry_audio_provider.hpp"
#include "dg/audio/audio_catalog.hpp"
#include "dg/audio/cue_controller.hpp"
#include "dg/audio/ps4_audio_runtime.hpp"

#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>
#include <string_view>

namespace dg::audio {

// Runtime audio service (task r20) wiring:
//   x02 AudioRegistry assets -> AudioCatalog -> AssetRegistryCueAssetProvider
//   -> g05 CueController -> d06 Mixer -> 48 kHz stereo float render callback
//   (intended for s02/s11 Ps4AudioRuntime::openWithCallback).
//
// Threading contract:
//   * init(), preloadAsset(), preloadCue(), shutdown(), and all request()
//     methods are CONTROL-THREAD only (single producer). Request methods are
//     lock-free: they copy a fixed-size command into an SPSC ring and return a
//     request ID (0 when not initialized, arguments are invalid, or the ring is
//     full). Only the SoundClass lookup constructs a short control-thread
//     std::string key for manifest map lookup.
//   * render()/renderInt16()/renderCallback() are AUDIO-THREAD only. They drain
//     the command ring at the start of the block, render through CueController,
//     apply master volume, then publish CueController events. Never call them
//     concurrently from two threads.
//   * pollResult()/pollEvent() are CONTROL-THREAD only and consume fixed-size
//     result/event rings filled by the audio thread.
//   * stats(), masterVolume(), pollResult(), pollEvent() are safe while the
//     audio thread runs. providerStats(), provider(), controller() and
//     manifest()/catalog() inspection must only be used while rendering is
//     quiescent (offline / before start / after stop).
//
// Real-time notes: steady-state mixing performs no I/O, locks or logging, but
// CueController/Mixer themselves allocate on state transitions (events vector,
// string copies, streaming FIFO growth, cache-miss clip decodes) and
// AssetRegistry stream chunks are read from mounted in-memory packs. Warm the
// clip cache with preloadAsset()/preloadCue() before starting the runtime for
// latency-sensitive content; see docs/audio/audio_service.md for the measured
// budget and caveats.

inline constexpr size_t kAudioServiceMaxTargetChars = 64;
inline constexpr size_t kAudioServiceCommandCapacity = 256;
inline constexpr size_t kAudioServiceResultCapacity = 256;
inline constexpr size_t kAudioServiceEventCapacity = 512;
using AudioRequestId = uint64_t;
inline constexpr AudioRequestId kInvalidAudioRequestId = 0;

enum class AudioCommandKind : uint8_t {
  None = 0,
  PlayAsset,
  PlayBgm,
  PlaySe,
  PlayVoice,
  StopBgm,
  StopAllBgm,
  SetBgmPaused,
  StopSe,
  StopAllSe,
  StopVoice,
  StopAllVoices,
  SetMasterVolume,
  SetBusGain,
  SetBusMuted,
  SetSoundClassGain,
  SetSoundClassMuted,
  SetDuckTrigger,
  SetDuckTriggerActive,
  ClearDuckTrigger,
  ClearAllDuckTriggers,
};

const char* audioCommandKindName(AudioCommandKind kind) noexcept;

struct AudioServiceConfig {
  // Manifest/catalog can be supplied as paths or inline JSON; inline JSON
  // takes precedence when non-empty.
  std::string manifestPath;
  std::string catalogPath;
  std::string manifestJson;
  std::string catalogJson;
  // Mounted AssetRegistry; must be non-null and outlive the service.
  dg::assets::AssetRegistry* registry = nullptr;
  AssetRegistryAudioProviderOptions providerOptions;
  // Post-mix output gain [0, kMaxGain], separate from the mixer Master bus.
  float masterVolume = 1.0f;
  // Optional SE pool overrides (applied only when overrideSePool is true).
  bool overrideSePool = false;
  size_t sePoolCapacity = 0;
  size_t sePoolMaxPerCue = 0;
};

struct AudioCommandResult {
  AudioRequestId requestId = 0;
  AudioCommandKind kind = AudioCommandKind::None;
  bool ok = false;
  CueStatus status = CueStatus::InvalidArgument;
  uint64_t playbackId = 0;
  VoiceHandle mixerVoice = kInvalidVoiceHandle;
  BgmSlot slot = BgmSlot::Auto;
  uint32_t variantIndex = 0;
  char resolvedAssetId[kAudioServiceMaxTargetChars]{};
  char resolvedCueName[kAudioServiceMaxTargetChars]{};
};

struct AudioServiceEvent {
  CueEventType type = CueEventType::BgmStarted;
  uint64_t playbackId = 0;
  uint64_t frame = 0;
  BgmSlot slot = BgmSlot::Auto;
  char assetId[kAudioServiceMaxTargetChars]{};
  char cueName[kAudioServiceMaxTargetChars]{};
};

struct AudioServiceStats {
  bool initialized = false;
  uint64_t framesRendered = 0;
  uint64_t renderCalls = 0;
  uint64_t commandsEnqueued = 0;
  uint64_t commandsApplied = 0;
  uint64_t commandsDropped = 0;    // command ring full
  uint64_t commandsRejected = 0;   // invalid args at API boundary
  uint64_t playRequests = 0;
  uint64_t playOk = 0;
  uint64_t playFailures = 0;
  uint64_t assetUnavailable = 0;   // play results with CueStatus::AssetUnavailable
  uint64_t resultsEnqueued = 0;
  uint64_t resultsDropped = 0;     // result ring full
  uint64_t resultsPending = 0;
  uint64_t eventsEnqueued = 0;
  uint64_t eventsDropped = 0;      // event ring full
  uint64_t eventsPending = 0;
  uint64_t renderExceptions = 0;   // caught inside render(): output forced silent
  float masterVolume = 1.0f;       // last requested / applied output gain
  float bgmDuckFactor = 1.0f;
  float bgmGain = 1.0f;
  float sfxGain = 1.0f;
  float voiceGain = 1.0f;
  float uiGain = 1.0f;
  float masterBusGain = 1.0f;
  size_t activeBgm = 0;
  size_t activeSe = 0;
  size_t activeVoice = 0;
  size_t activeMixerVoices = 0;
};

class AudioService {
 public:
  AudioService();
  ~AudioService();

  AudioService(const AudioService&) = delete;
  AudioService& operator=(const AudioService&) = delete;
  AudioService(AudioService&&) = delete;
  AudioService& operator=(AudioService&&) = delete;

  // Load manifest+catalog, validate full x02/g05 catalog coverage, construct
  // provider/controller. Fails with *error on I/O/schema/manifest/catalog or
  // registry-mount errors and leaves the service uninitialized.
  bool init(const AudioServiceConfig& config, std::string* error = nullptr);
  bool isInitialized() const noexcept;
  // Release controller/provider/rings. Call only while no render thread runs.
  void shutdown() noexcept;

  // ---- Game-thread requests (lock-free; return a request ID or 0 on full
  // ring / invalid argument / uninitialized). Ring submission does not
  // allocate; setSoundClass* constructs a short lookup key on the caller.
  AudioRequestId playAsset(std::string_view cueOrAsset, const PlayOptions& options = {});
  AudioRequestId playBgm(std::string_view cueOrAsset, const PlayOptions& options = {});
  AudioRequestId playSe(std::string_view cueOrAsset, const PlayOptions& options = {});
  AudioRequestId playVoice(std::string_view cueOrAsset, const PlayOptions& options = {});

  AudioRequestId stopBgm(BgmSlot slot = BgmSlot::Auto, float fadeOutMs = -1.0f);
  AudioRequestId stopAllBgm(float fadeOutMs = -1.0f);
  AudioRequestId setBgmPaused(BgmSlot slot, bool paused);
  AudioRequestId stopSe(uint64_t playbackId, float fadeOutMs = 0.0f);
  AudioRequestId stopAllSe();
  AudioRequestId stopVoice(uint64_t playbackId, float fadeOutMs = 0.0f);
  AudioRequestId stopAllVoices();

  AudioRequestId setMasterVolume(float gain);
  float masterVolume() const noexcept;
  AudioRequestId setBusGain(BusId bus, float gain);
  AudioRequestId setBusMuted(BusId bus, bool muted);
  // SoundClass names resolve through the cue manifest's sound_classes table
  // (SC_Master -> Master, SC_BGM -> BGM, SC_SE -> SFX, SC_Voice -> Voice).
  AudioRequestId setSoundClassGain(std::string_view soundClass, float gain);
  AudioRequestId setSoundClassMuted(std::string_view soundClass, bool muted);

  AudioRequestId setDuckTrigger(std::string_view id, BusId targetBus, float gain,
                                int priority, float attackMs, float releaseMs);
  AudioRequestId setDuckTriggerActive(std::string_view id, bool active);
  AudioRequestId clearDuckTrigger(std::string_view id);
  AudioRequestId clearAllDuckTriggers();

  // ---- Fixed-size ring consumers (control thread).
  bool pollResult(AudioCommandResult& out) noexcept;
  bool pollEvent(AudioServiceEvent& out) noexcept;

  // ---- Audio-thread rendering (see threading contract above).
  // Drains pending commands, renders 48 kHz interleaved stereo float frames,
  // applies master volume; output is always written for frames > 0.
  // frames == 0 still drains commands/events (command pump). noexcept: on any
  // internal exception output is zero-filled and renderExceptions increments.
  void render(float* interleavedStereo, size_t frames) noexcept;
  void renderInt16(int16_t* interleavedStereo, size_t frames) noexcept;
  static void renderCallback(void* user, float* interleavedStereo, size_t frames) noexcept;

  // ---- Control-thread preload helpers (call while rendering is quiescent).
  // preloadCue resolves a cue or unique asset name/ID like CueController and
  // warms non-BGM clips (BGM streams are opened on demand); returns the number
  // of assets successfully preloaded.
  bool preloadAsset(std::string_view assetId);
  size_t preloadCue(std::string_view cueOrAsset);

  // ---- Inspection / telemetry.
  AudioServiceStats stats() const noexcept;
  AssetRegistryAudioProviderStats providerStats() const noexcept;
  const AudioCatalog& catalog() const noexcept;
  const CueManifest& manifest() const noexcept;
  const AssetRegistryCueAssetProvider* provider() const noexcept;
  const CueController* controller() const noexcept;
  CueController* controller() noexcept;

 private:
  struct Impl;
  std::unique_ptr<Impl> impl_;
};

} // namespace dg::audio
