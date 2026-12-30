#pragma once

// PS4 audio session (task p26, wave 5).
//
// Wires the r20 AudioService (g05 CueManifest + x02 AudioCatalog + mounted
// AssetRegistry packs -> CueController -> Mixer) into the s11 Ps4AudioRuntime
// output loop (dedicated audio thread, 48 kHz S16 stereo AudioOut blocks on
// PS4 / blocking fake device on host), adds:
//   * lifecycle: init() (mount registry if owned + AudioService::init),
//     open() (openWithCallback + clock observer), start()/stop()/close()/
//     shutdown();
//   * mixing controls: master volume (AudioService post-mix gain), immediate
//     software mute (runtime exact-zero mute), bus gain/mute, SoundClass
//     gain/mute, named duck triggers, per-cue play/stop requests;
//   * A/V sync: dg::avsync::AudioMasterClock fed by the runtime audio-thread
//     observer hook plus a dg::avsync::VideoAudioClockBridge exposing the
//     dg::video::AudioClock contract, and control-thread pause/resume/seek
//     that keep the runtime media clock and the master clock aligned;
//   * cue-table wiring: CueManifest lookup/expansion and a cue-sequence driver
//     (SC_* SoundCues are delegated to CueController variant selection; CS_*
//     EventScript cue packages are expanded in manifest order to their
//     playable bgm/se/me/voice assets and submitted through playBgm/playSe/
//     playVoice because CueController treats CS_* packages as NotPlayable);
//   * device_run evidence markers: formatAudioDeviceMarker() emits the
//     canonical `audio: open=... running=... sampleRate=48000 channels=2
//     deviceErrors=0 ...` line; formatAudioFailureMarker() emits
//     `audio: RESULT FAIL reason=...`; formatAudioCleanupMarker() emits
//     `cleanup: RESULT PASS audio_closed=1 ...`.
//
// CS_* cues: the recovered per-script trigger/selection table (p13/p56) is not
// available yet. The driver therefore never claims to reproduce EventScript
// timing: it requests expanded candidate assets with an explicit bounded policy
// (default: first candidate per channel) or caller-selected asset IDs, and
// reports planned/requested/rejected counts. When the recovered cue map lands
// the same play primitives can be driven from it without changing this layer.
//
// Threading contract:
//   * init/open/start/stop/close/shutdown/setPaused/seek/playCue*/mixing
//     requests are control-thread calls (single control thread).
//   * renderOffline() runs on the calling thread and is valid only while the
//     runtime is NOT open/running (no audio thread may render concurrently).
//   * Runtime observers update the AudioMasterClock from the audio thread
//     (atomics only); updateClock() is called from the control/presentation
//     thread. seek()/setPaused() quiesce the audio thread before touching the
//     master clock epoch.
//   * Host builds use the blocking FakePs4AudioOutDevice; control-thread waits
//     pump the fake device so the audio thread can apply commands. PS4 builds
//     run the real OpenOrbis AudioOut thread and simply wait on telemetry.

#include "assets/asset_registry.h"
#include "avsync/audio_master_clock.h"
#include "avsync/video_clock_bridge.h"
#include "dg/audio/audio_service.hpp"
#include "dg/audio/ps4_audio_runtime.hpp"

#include <array>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

namespace dg::audio {

// ---------------------------------------------------------------------------
// Cue-table wiring
// ---------------------------------------------------------------------------

enum class CueChannel : uint8_t {
  Auto = 0,
  Bgm = 1,
  Se = 2,
  Me = 3,
  Voice = 4,
};

const char* cueChannelName(CueChannel channel) noexcept;

struct CueAssetRef {
  std::string asset_id;                    // "bgm/bgm010", "se/Trick_Bell", ...
  CueChannel channel = CueChannel::Auto;   // resolved from the manifest asset category
};

struct CueExpansion {
  std::string cue_name;
  bool known = false;                    // cue exists in the manifest
  bool sound_cue = false;                // SC_* SoundCue (one playable variant group)
  bool event_script = false;             // CS_* EventScript package (many refs)
  bool delegated_to_controller = false;  // SC cues delegate variant selection to CueController
  std::vector<CueAssetRef> assets;       // deduplicated, manifest order
  std::vector<std::string> nested_cues;  // SC_* names referenced by a CS_* cue
  std::vector<std::string> missing_assets;       // refs absent from manifest.assets (schema rejects)
  std::vector<std::string> missing_nested_cues;  // nested SC names absent from manifest.cues
};

struct CuePlayOptions {
  // Applied to every request submitted by the driver.
  PlayOptions play{};
  // CS_* cues only: number of expanded candidate assets requested per channel
  // in manifest order (0 = none, 1 = first candidate per channel (default),
  // SIZE_MAX = every candidate). SC_* cues ignore this and let CueController
  // select the variant (play.variantIndex or non-repeating random).
  size_t cs_max_assets_per_channel = 1;
  // CS_* cues only: explicit asset IDs to request (must exist in the cue's
  // expansion; unknown IDs are counted as rejected). When non-empty this
  // overrides cs_max_assets_per_channel.
  std::vector<std::string> cs_select_assets;
};

struct CueStepReport {
  std::string cue_name;
  std::string source;  // "SC", "CS" or "unknown"
  CueChannel channel = CueChannel::Auto;  // SC cue channel; Auto for multi-channel CS cues
  size_t candidates = 0;   // expanded variant/ref count
  size_t planned = 0;      // requests selected for submission
  size_t requested = 0;    // non-zero AudioRequestId returned by AudioService
  size_t rejected = 0;     // planned/selected entries that could not be submitted
};

struct CueSequenceReport {
  size_t total_cues = 0;
  size_t sc_cues = 0;
  size_t cs_cues = 0;
  size_t unknown_cues = 0;
  size_t total_candidates = 0;
  size_t total_planned = 0;
  size_t total_requested = 0;
  size_t total_rejected = 0;
  // Request counts per resolved channel (index CueChannel: 1=Bgm, 2=Se, 3=Me, 4=Voice).
  std::array<size_t, 5> by_channel{0, 0, 0, 0, 0};
  std::vector<AudioRequestId> request_ids;
  std::vector<CueStepReport> steps;
};

// ---------------------------------------------------------------------------
// Session configuration
// ---------------------------------------------------------------------------

struct Ps4AudioSessionConfig {
  // Borrowed mounted registry; must outlive the session. When null the session
  // mounts its own AssetRegistry from mount_options during init().
  dg::assets::AssetRegistry* registry = nullptr;
  dg::assets::AssetRegistry::MountOptions mount_options{};

  // Cue manifest + catalog: file paths, or inline JSON (inline wins, matching
  // AudioService::init).
  std::string cue_manifest_path;
  std::string cue_catalog_path;
  std::string cue_manifest_json;
  std::string cue_catalog_json;

  // AudioService configuration.
  float master_volume = 1.0f;
  AssetRegistryAudioProviderOptions provider_options{};
  bool override_se_pool = false;
  size_t se_pool_capacity = 0;
  size_t se_pool_max_per_cue = 0;

  // Ps4AudioRuntime + AudioMasterClock configuration.
  Ps4AudioRuntimeConfig runtime{};
  dg::avsync::AudioMasterClockConfig clock{};
  bool enable_video_clock_bridge = true;
};

// ---------------------------------------------------------------------------
// device_run evidence markers
// ---------------------------------------------------------------------------

struct AudioDeviceMarker {
  // Canonical fields consumed by scripts/ps4/device/device_run.py.
  bool open = false;
  bool running = false;
  uint32_t sampleRate = 0;
  uint16_t channels = 0;
  uint64_t deviceErrors = 0;

  // Additional runtime telemetry metrics.
  uint64_t blockFrames = 0;
  int32_t deviceHandle = -1;
  int32_t lastDeviceError = 0;
  float outputGain = 1.0f;
  uint64_t callbacks = 0;
  uint64_t pausedBlocks = 0;
  uint64_t framesRendered = 0;
  uint64_t framesSubmitted = 0;
  uint64_t underrunEvents = 0;
  uint64_t overrunEvents = 0;
  uint64_t commandsEnqueued = 0;
  uint64_t commandsApplied = 0;
  uint64_t commandsDropped = 0;
  uint64_t seeks = 0;
  uint64_t pauses = 0;
  uint64_t resumes = 0;

  // AudioService metrics.
  uint64_t playRequests = 0;
  uint64_t playOk = 0;
  uint64_t playFailures = 0;
  uint64_t activeBgm = 0;
  uint64_t activeSe = 0;
  uint64_t activeVoice = 0;
  float masterVolume = 1.0f;
  bool muted = false;

  // Master clock / video sync metrics.
  std::string clockMaster = "paused";
  double clockSeconds = 0.0;
  double clockAudioSeconds = 0.0;
  bool clockLocked = false;

  // Cue manifest coverage (0 when the manifest is not loaded).
  uint64_t manifestCues = 0;
  uint64_t manifestScCues = 0;
  uint64_t manifestCsCues = 0;
  uint64_t manifestAssets = 0;
};

bool audioDeviceMarkerPassed(const AudioDeviceMarker& marker) noexcept;
std::string formatAudioDeviceMarker(const AudioDeviceMarker& marker);
std::string formatAudioFailureMarker(std::string_view reason);
std::string formatAudioCleanupMarker(bool audioClosed, std::string_view detail = {});

// ---------------------------------------------------------------------------
// Ps4AudioSession
// ---------------------------------------------------------------------------

class Ps4AudioSession {
 public:
  explicit Ps4AudioSession(Ps4AudioSessionConfig config = {});
  ~Ps4AudioSession();

  Ps4AudioSession(const Ps4AudioSession&) = delete;
  Ps4AudioSession& operator=(const Ps4AudioSession&) = delete;
  Ps4AudioSession(Ps4AudioSession&&) = delete;
  Ps4AudioSession& operator=(Ps4AudioSession&&) = delete;

  // Lifecycle. Each returns false with *error (when non-null) on failure and
  // leaves the session in a safe state (init failure releases an owned
  // registry; open failure leaves the session initialized but closed).
  bool init(std::string* error = nullptr);
  bool open(std::string* error = nullptr);
  bool start(std::string* error = nullptr);
  void stop() noexcept;
  void close() noexcept;
  void shutdown() noexcept;

  bool isInitialized() const noexcept { return initialized_; }
  bool isOpen() const noexcept;
  bool isRunning() const noexcept;
  bool isPaused() const noexcept { return paused_; }
  bool isStarted() const noexcept { return started_; }
  bool ownsRegistry() const noexcept { return owned_registry_ != nullptr; }

  // ---- Mixing / playback requests (delegate to AudioService; audio thread).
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
  // Enqueues stopAllBgm + stopAllSe + stopAllVoices; returns the request count.
  size_t stopAll(float bgmFadeOutMs = 0.0f);

  // Post-mix master gain (AudioService). Non-finite returns 0.
  AudioRequestId setMasterVolume(float gain);
  float masterVolume() const noexcept;
  // Immediate exact-zero output mute (Ps4AudioRuntime atomic; not a gain
  // change, the mix keeps advancing underneath).
  void setMuted(bool muted) noexcept;
  bool muted() const noexcept;

  AudioRequestId setBusGain(BusId bus, float gain);
  AudioRequestId setBusMuted(BusId bus, bool muted);
  AudioRequestId setSoundClassGain(std::string_view soundClass, float gain);
  AudioRequestId setSoundClassMuted(std::string_view soundClass, bool muted);
  AudioRequestId setDuckTrigger(std::string_view id, BusId targetBus, float gain,
                                int priority, float attackMs, float releaseMs);
  AudioRequestId setDuckTriggerActive(std::string_view id, bool active);
  AudioRequestId clearDuckTrigger(std::string_view id);
  AudioRequestId clearAllDuckTriggers();

  // ---- A/V sync transport (requires an open, running session; host builds
  // pump the fake device while waiting for the audio thread).
  // Pauses/resumes both the runtime audio blocks and the master clock.
  bool setPaused(bool paused, std::string* error = nullptr);
  // Seeks the runtime media clock and the master clock to mediaSeconds.
  // Preserves the paused/playing state; temporarily quiesces the audio thread.
  bool seek(double mediaSeconds, std::string* error = nullptr);
  // Advances the master clock (call once per presented frame) and exposes
  // the audio clock for video sync.
  const dg::avsync::ClockSnapshot& updateClock();
  dg::avsync::AudioMasterClock& masterClock() noexcept { return clock_; }
  const dg::avsync::AudioMasterClock& masterClock() const noexcept { return clock_; }
  dg::avsync::VideoAudioClockBridge& videoClockBridge() noexcept { return bridge_; }
  const dg::avsync::VideoAudioClockBridge& videoClockBridge() const noexcept {
    return bridge_;
  }
  dg::video::AudioClock* videoClock() noexcept { return &bridge_; }

  // Waits until at least minFrames media frames have been rendered while
  // playing. Host builds consume fake-device blocks to unblock the blocking
  // audio thread; PS4 builds wait on real AudioOut progress.
  bool waitForRenderedFrames(uint64_t minFrames, uint32_t timeoutMs = 5000);

  // ---- Cue-table wiring.
  CueExpansion expandCue(std::string_view cueName) const;
  CueStepReport playCue(std::string_view cueName, const CuePlayOptions& options = {});
  CueSequenceReport playCues(const std::vector<std::string>& cueNames,
                             const CuePlayOptions& options = {});

  // ---- Offline render pump (no runtime/device). Valid after init() while the
  // runtime is not running; drains commands and renders 48 kHz stereo floats.
  void renderOffline(float* interleavedStereo, size_t frames) noexcept;

  // ---- Inspection / telemetry.
  AudioDeviceMarker makeDeviceMarker() const;
  Ps4AudioTelemetry runtimeTelemetry() const noexcept;
  Ps4AudioClockState runtimeClockState() const noexcept;
  AudioServiceStats serviceStats() const noexcept;
  const CueManifest& manifest() const noexcept;
  AudioService& service() noexcept { return service_; }
  const AudioService& service() const noexcept { return service_; }
  Ps4AudioRuntime& runtime() noexcept { return runtime_; }
  const Ps4AudioRuntime& runtime() const noexcept { return runtime_; }
  dg::assets::AssetRegistry* registry() noexcept;

 private:
  CueStepReport playCueImpl(std::string_view cueName, const CuePlayOptions& options,
                            CueSequenceReport* aggregate);
  template <typename Pred>
  bool waitFor(Pred&& pred, uint32_t timeoutMs);
  void pumpHostDeviceOnce();

  static void clockObserverTrampoline(void* user, uint32_t sampleRate,
                                      uint64_t framesThisBlock) noexcept;

  Ps4AudioSessionConfig config_;
  std::unique_ptr<dg::assets::AssetRegistry> owned_registry_;
  AudioService service_;
  Ps4AudioRuntime runtime_;
  dg::avsync::AudioMasterClock clock_;
  dg::avsync::VideoAudioClockBridge bridge_;
  bool initialized_ = false;
  bool started_ = false;
  bool paused_ = false;
};

}  // namespace dg::audio
