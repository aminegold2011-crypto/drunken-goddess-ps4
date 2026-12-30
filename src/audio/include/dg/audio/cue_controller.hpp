#pragma once

#include "dg/audio/audio_backend.hpp"
#include "dg/audio/audio_clip.hpp"
#include "dg/audio/audio_stream.hpp"
#include "dg/audio/audio_types.hpp"
#include "dg/audio/cue_manifest.hpp"
#include "dg/audio/mixer.hpp"

#include <array>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace dg::audio {

// Abstraction over converted audio assets (task e03 output at runtime, or
// synthetic PCM clips in host tests). The controller asks for clips for
// SE/ME/Voice one-shots and for streams for BGM slots. Returning nullptr means
// the asset is mapped in the manifest but has no converted PCM available yet.
class CueAssetProvider {
public:
  virtual ~CueAssetProvider() = default;
  virtual std::shared_ptr<const AudioClip> loadClip(const std::string& assetId) = 0;
  virtual std::shared_ptr<AudioStream> openStream(const std::string& assetId) = 0;
};

// Simple in-memory provider used by host tests and host integration demos.
// Tracks clip loads / stream opens per asset ID for verification.
class MemoryCueAssetProvider final : public CueAssetProvider {
public:
  void putClip(const std::string& assetId, std::shared_ptr<const AudioClip> clip);
  void putStreamClip(const std::string& assetId, std::shared_ptr<const AudioClip> clip,
                     size_t maxFramesPerRead = 0);
  void putStreamFactory(const std::string& assetId,
                        std::function<std::shared_ptr<AudioStream>()> factory);

  std::shared_ptr<const AudioClip> loadClip(const std::string& assetId) override;
  std::shared_ptr<AudioStream> openStream(const std::string& assetId) override;

  size_t clipLoads(const std::string& assetId) const;
  size_t streamOpens(const std::string& assetId) const;
  size_t totalClipLoads() const noexcept { return totalClipLoads_; }
  size_t totalStreamOpens() const noexcept { return totalStreamOpens_; }
  void clear();

private:
  std::map<std::string, std::shared_ptr<const AudioClip>> clips_;
  std::map<std::string, std::shared_ptr<const AudioClip>> streamClips_;
  std::map<std::string, size_t> streamClipMaxRead_;
  std::map<std::string, std::function<std::shared_ptr<AudioStream>()>> streamFactories_;
  std::map<std::string, size_t> clipLoadCounts_;
  std::map<std::string, size_t> streamOpenCounts_;
  size_t totalClipLoads_ = 0;
  size_t totalStreamOpens_ = 0;
};

enum class CueStatus : uint8_t {
  Ok = 0,
  InvalidArgument,
  ManifestNotLoaded,
  CueNotFound,
  AssetAmbiguous,    // name exists in both SE/ and Voice/ (or elsewhere); use full asset ID
  AssetUnavailable,  // mapped asset has no provider PCM/stream (pending e03 conversion)
  NotPlayable,       // CS_* script cues and non-wave controls are lookup-only
  WrongCategory,     // e.g. playBgm() on an SE cue / asset
  PoolFull,
  PerCueLimit,
  VoiceBusy,
  MixerRejected,
};

const char* cueStatusName(CueStatus status) noexcept;

// Two streaming BGM slots (A/B) for crossfades, plus Auto slot selection.
enum class BgmSlot : uint8_t { A = 0, B = 1, Auto = 2 };
enum class BgmSlotState : uint8_t { Idle = 0, FadingIn, Playing, FadingOut, Paused };
enum class LoopMode : uint8_t { Auto = 0, ForceLoop = 1, Once = 2 };

const char* bgmSlotName(BgmSlot slot) noexcept;
const char* bgmSlotStateName(BgmSlotState state) noexcept;

struct PlayOptions {
  LoopMode loop = LoopMode::Auto;
  std::optional<size_t> variantIndex; // 0-based index for SC SoundCue variant groups
  float volume = 1.0f;                // linear voice gain, clamped [0, 4]
  float pan = 0.0f;                   // -1..+1
  float fadeInMs = -1.0f;             // < 0: category default (BGM mix.bgm_fade_in_ms, others 0)
  float fadeOutMs = -1.0f;            // < 0: category default (BGM mix.bgm_crossfade_ms, others 0)
  int priority = -1;                  // < 0: from manifest P0..P3 (3..0)
  float duckGain = 0.0f;              // > 0: per-voice BGM duck gain override while primary
  BgmSlot slot = BgmSlot::Auto;       // BGM slot selection
  bool crossfade = true;              // BGM: fade out/replace the previous track
};

struct PlayResult {
  CueStatus status = CueStatus::InvalidArgument;
  uint64_t playbackId = 0;
  std::string resolvedAssetId;
  std::string resolvedCueName;
  size_t variantIndex = 0;
  VoiceHandle mixerVoice = kInvalidVoiceHandle;
  BgmSlot slot = BgmSlot::Auto;

  bool ok() const noexcept { return status == CueStatus::Ok; }
};

enum class CueEventType : uint8_t {
  BgmStarted,
  BgmFinished,
  BgmStopped,
  SeStarted,
  SeFinished,
  SeStopped,
  SeStolen,
  VoiceStarted,
  VoiceQueued,
  VoiceFinished,
  VoiceStopped,
  VoiceRejected,
};

const char* cueEventTypeName(CueEventType type) noexcept;

struct CueEvent {
  CueEventType type = CueEventType::BgmStarted;
  uint64_t playbackId = 0;
  uint64_t frame = 0;
  BgmSlot slot = BgmSlot::Auto;
  std::string assetId;
  std::string cueName;
};

struct CueControllerStats {
  uint64_t bgmStarted = 0;
  uint64_t bgmFinished = 0;
  uint64_t bgmStopped = 0;
  uint64_t seStarted = 0;
  uint64_t seFinished = 0;
  uint64_t seStopped = 0;
  uint64_t seStolen = 0;
  uint64_t voiceStarted = 0;
  uint64_t voiceQueued = 0;
  uint64_t voiceFinished = 0;
  uint64_t voiceStopped = 0;
  uint64_t voiceRejected = 0;
  uint64_t randomSelections = 0;
  uint64_t missingAssets = 0;
  uint64_t poolFullRejects = 0;
  uint64_t perCueRejects = 0;
  uint64_t framesRendered = 0;
};

struct BgmSlotStatus {
  BgmSlotState state = BgmSlotState::Idle;
  uint64_t playbackId = 0;
  std::string assetId;
  std::string cueName;
  bool once = false;
  bool paused = false;
  bool hasOutgoing = false;
  float currentGain = 0.0f; // last fade envelope gain applied to the current voice
};

// Audio cue controller for g05. Bridges the b12-derived CueManifest to d06's
// Mixer/AudioBackend core:
//   - SC_* SoundCues (once BGM wrappers, indexed/random SE variant groups) and
//     CS_* EventScript cue mappings (resolveCue) to playable asset IDs.
//   - 2 streaming BGM slots with crossfade, loop/once handling and pause/resume.
//   - SE one-shot pool with priority, per-cue concurrency limit and steal rule.
//   - Voice primary+queue slots; a playing Voice line ducks the BGM bus with a
//     linear attack/release envelope (defaults from c10: -8 dB, 50 ms, 250 ms).
//   - Priority-aware duck triggers (strongest attenuation wins; highest
//     priority then lexicographically smallest id break ties) applicable to
//     any mixer bus.
//
// Timing model: all envelopes are updated on a fixed 64-frame quantum grid
// measured on the controller's absolute frame clock. Rendering is invariant to
// caller block splitting (d06 Mixer guarantees constant-gain split invariance);
// state transitions and events are polled at quantum boundaries.
//
// Single-threaded, like Mixer; the manifest is copied into the controller.
class CueController {
public:
  CueController();
  explicit CueController(const CueManifest& manifest, CueAssetProvider* provider = nullptr);
  ~CueController();

  CueController(const CueController&) = delete;
  CueController& operator=(const CueController&) = delete;
  CueController(CueController&&) = delete;
  CueController& operator=(CueController&&) = delete;

  // (Re)initialise from a manifest. Resets all playback state, bus gains,
  // duck triggers, random seed and statistics. Returns false on failure.
  bool init(const CueManifest& manifest, CueAssetProvider* provider = nullptr,
            std::string* error = nullptr);

  bool isLoaded() const noexcept { return loaded_; }
  void setProvider(CueAssetProvider* provider) noexcept { provider_ = provider; }
  void setRandomSeed(uint64_t seed) noexcept;
  uint64_t randomSeed() const noexcept { return rngState_; }

  const CueManifest& manifest() const noexcept { return manifest_; }
  const Mixer& mixer() const noexcept { return *mixer_; }
  uint32_t sampleRate() const noexcept { return sampleRate_; }
  uint32_t quantumFrames() const noexcept { return quantumFrames_; }

  // Lookup helpers (manifest mapping; work without a provider).
  const CueDefinition* findCue(std::string_view name) const noexcept;
  std::vector<std::string> resolveCue(std::string_view name) const;

  // Playback. The *_cue_or_asset entry points accept SC_* SoundCue names,
  // full asset IDs ("bgm/bgm010") or unique asset names ("bgm010").
  PlayResult playCue(std::string_view cueName, const PlayOptions& options = {});
  PlayResult playAsset(std::string_view cueOrAsset, const PlayOptions& options = {});
  PlayResult playBgm(std::string_view cueOrAsset, const PlayOptions& options = {});
  PlayResult playSe(std::string_view cueOrAsset, const PlayOptions& options = {});
  PlayResult playVoice(std::string_view cueOrAsset, const PlayOptions& options = {});

  // Transport control.
  bool stopBgm(BgmSlot slot, float fadeOutMs = -1.0f);
  void stopAllBgm(float fadeOutMs = -1.0f);
  bool setBgmPaused(BgmSlot slot, bool paused);
  bool stopSe(uint64_t playbackId, float fadeOutMs = 0.0f);
  void stopAllSe();
  bool stopVoice(uint64_t playbackId, float fadeOutMs = 0.0f);
  void stopAllVoices();

  // Mixing configuration / ducking.
  // busGain(bus) returns the effective gain pushed to the mixer (base * duck
  // factor). setBusGain sets the base gain from the mix config / sliders.
  void setBusGain(BusId bus, float linearGain);
  float busGain(BusId bus) const noexcept;
  float baseBusGain(BusId bus) const noexcept;
  // Bus mute (task s11 runtime integration): mute overrides gain without
  // losing it and is preserved across duck-envelope updates.
  void setBusMuted(BusId bus, bool muted);
  bool busMuted(BusId bus) const noexcept;
  bool configureSePool(size_t capacity, size_t maxPerCue);
  size_t sePoolCapacity() const noexcept { return sePoolCapacity_; }
  size_t sePoolMaxPerCue() const noexcept { return sePoolMaxPerCue_; }

  // Named priority-aware duck triggers. While a trigger is active, its target
  // bus is scaled by `gain` (clamped [0, 1]); when several triggers target the
  // same bus the strongest (minimum) gain wins and the highest priority breaks
  // gain ties (then the lexicographically smallest id). attackMs is used when
  // ducking deeper, releaseMs when recovering toward a weaker/no duck.
  //
  // Manifest mix.ducking rules with trigger "voice_active" become automatic
  // triggers (id "voice_active"), activated whenever the primary voice line is
  // playing. Every other trigger is manual: created inactive by setDuckTrigger()
  // and toggled with setDuckTriggerActive(). setDuckTrigger() on an existing id
  // updates its parameters in place (keeping automatic/manual mode).
  // clearDuckTrigger() removes a trigger (including an automatic one);
  // clearAllDuckTriggers() removes every trigger (including automatic rules).
  bool setDuckTrigger(const std::string& id, BusId targetBus, float gain, int priority,
                      float attackMs, float releaseMs);
  bool setDuckTriggerActive(const std::string& id, bool active);
  bool isDuckTriggerActive(std::string_view id) const noexcept;
  bool hasDuckTrigger(std::string_view id) const noexcept;
  size_t duckTriggerCount() const noexcept { return duckTriggers_.size(); }
  bool clearDuckTrigger(std::string_view id);
  void clearAllDuckTriggers();
  // Effective duck factor currently applied to the BGM bus (1.0 = unducked).
  float duckFactor() const noexcept;
  // Effective duck factor currently applied to an arbitrary bus.
  float duckFactor(BusId bus) const noexcept;

  // State queries.
  BgmSlotStatus bgmStatus(BgmSlot slot) const noexcept;
  size_t activeBgmCount() const noexcept;
  size_t activeSeCount() const noexcept;
  // Occupied Voice slots: sounding primary (0/1) + queued line (0/1).
  size_t activeVoiceCount() const noexcept;
  bool voicePrimaryActive() const noexcept { return voicePrimary_.active; }
  bool voiceQueued() const noexcept { return voiceQueued_.has_value(); }
  uint64_t frameClock() const noexcept { return frameClock_; }
  const CueControllerStats& stats() const noexcept { return stats_; }
  const std::vector<CueEvent>& events() const noexcept { return events_; }
  std::vector<CueEvent> takeEvents();

  // Rendering. Splits caller blocks on the internal quantum grid, advances
  // fades/duck envelopes, renders through d06 Mixer, then polls finished voices
  // at each quantum boundary. renderInt16 is bit-identical to
  // convertFloatToPcm16() applied to renderFloat().
  void renderFloat(float* interleavedStereo, size_t frames);
  void renderInt16(int16_t* interleavedStereo, size_t frames);

  // Adapter for dg::audio::AudioRenderCallback / AudioBackend (WavFileBackend,
  // planned PS4 AudioOut backend).
  static void renderCallback(void* user, float* interleavedStereo, size_t frames);

private:
  struct FadeState {
    float start = 1.0f;
    float target = 1.0f;
    float applied = 1.0f;
    uint64_t elapsed = 0;
    uint64_t duration = 0;
    bool animating = false;

    void reset(float value) noexcept;
    void begin(float from, float to, uint64_t frames) noexcept;
    void advance(uint64_t frames, bool frozen) noexcept;
    float evaluate() const noexcept;
  };

  struct BgmTrack {
    uint64_t playbackId = 0;
    uint64_t sequence = 0;
    std::string assetId;
    std::string cueName;
    VoiceHandle voice = kInvalidVoiceHandle;
    FadeState fade;
    float volume = 1.0f;
    float pan = 0.0f;
    bool once = false;
    bool stopping = false;
    bool paused = false;

    bool active() const noexcept { return voice != kInvalidVoiceHandle; }
  };

  struct BgmSlotData {
    BgmTrack current;
    BgmTrack outgoing;
  };

  struct SeVoiceData {
    uint64_t playbackId = 0;
    uint64_t sequence = 0;
    uint64_t startedFrame = 0;
    std::string assetId;
    std::string cueName;
    std::string cueKey;
    VoiceHandle voice = kInvalidVoiceHandle;
    int priority = 0;
    float volume = 1.0f;
    float pan = 0.0f;
    bool loop = false;
    bool stopping = false;
    FadeState fade;
  };

  struct VoiceData {
    bool active = false;
    uint64_t playbackId = 0;
    uint64_t sequence = 0;
    uint64_t startedFrame = 0;
    std::string assetId;
    std::string cueName;
    VoiceHandle voice = kInvalidVoiceHandle;
    std::shared_ptr<const AudioClip> clip;
    int priority = 0;
    float volume = 1.0f;
    float pan = 0.0f;
    float duckGain = 0.0f;
    bool loop = false;
    bool stopping = false;
    FadeState fade;
  };

  struct DuckTrigger {
    std::string id;
    std::string trigger; // "voice_active" for the automatic rule
    BusId target = BusId::BGM;
    float gain = 1.0f;
    float ruleGain = 1.0f;
    int priority = 0;
    uint64_t attackFrames = 0;
    uint64_t releaseFrames = 0;
    bool active = false;
    bool automatic = false;
  };

  struct DuckEnvelope {
    float applied = 1.0f;
    float start = 1.0f;
    float target = 1.0f;
    uint64_t elapsed = 0;
    uint64_t duration = 0;
    uint64_t attackFrames = 0;
    uint64_t releaseFrames = 0;
    bool animating = false;
  };

  struct ResolvedTarget {
    const CueAssetInfo* asset = nullptr;
    const CueDefinition* cue = nullptr; // SC SoundCue when played via cue name
    size_t variantIndex = 0;
  };

  uint64_t nextPlaybackId() noexcept { return ++playbackIdCounter_; }
  uint64_t nextSequence() noexcept { return ++sequenceCounter_; }
  uint64_t msToFrames(float ms) const noexcept;
  uint64_t nextRandom() noexcept;
  size_t chooseVariant(const CueDefinition& cue, const PlayOptions& options, PlayResult& result);
  CueStatus resolveTarget(std::string_view nameOrAsset, const PlayOptions& options,
                          ResolvedTarget& out, PlayResult& result);

  PlayResult playBgmResolved(const ResolvedTarget& target, const PlayOptions& options);
  PlayResult playSeResolved(const ResolvedTarget& target, const PlayOptions& options);
  PlayResult playVoiceResolved(const ResolvedTarget& target, const PlayOptions& options);

  bool startVoicePrimary(VoiceData data, PlayResult* result);
  void promoteQueuedVoice();
  void stopBgmTrackImmediate(BgmTrack& track, BgmSlot slot, bool emitStopped);

  void processBoundary();
  void pollFinished();
  void advanceFades(uint64_t frames);
  void finalizeCompletedFades();
  void updateDuckStates();
  void advanceDuckEnvelopes(uint64_t frames);
  void applyEnvelopes();
  void applyBusGain(BusId bus);
  void setVoiceVolumeIfActive(VoiceHandle handle, float volume);
  void pushEvent(CueEventType type, uint64_t playbackId, BgmSlot slot, const std::string& assetId,
                 const std::string& cueName);
  DuckTrigger* findDuckTrigger(std::string_view id) noexcept;
  const DuckTrigger* findDuckTrigger(std::string_view id) const noexcept;
  void resetState();

  CueManifest manifest_;
  bool loaded_ = false;
  CueAssetProvider* provider_ = nullptr;
  std::unique_ptr<Mixer> mixer_;
  uint32_t sampleRate_ = kMixSampleRate;
  uint32_t quantumFrames_ = 64;
  uint32_t voiceSlots_ = 2;
  std::vector<float> renderScratch_;

  std::array<BgmSlotData, 2> bgmSlots_;
  std::vector<SeVoiceData> seVoices_;
  VoiceData voicePrimary_;
  std::optional<VoiceData> voiceQueued_;

  std::array<float, kBusCount> busGain_{};
  std::array<bool, kBusCount> busMuted_{};
  std::vector<DuckTrigger> duckTriggers_;
  std::array<DuckEnvelope, kBusCount> duckEnvelopes_{};

  size_t sePoolCapacity_ = 16;
  size_t sePoolMaxPerCue_ = 4;

  uint64_t frameClock_ = 0;
  uint64_t playbackIdCounter_ = 0;
  uint64_t sequenceCounter_ = 0;
  uint64_t rngState_ = 0x5EED1234C0FFEE01ULL;
  std::map<std::string, size_t> lastVariantByCue_;

  std::vector<CueEvent> events_;
  CueControllerStats stats_;
};

} // namespace dg::audio
