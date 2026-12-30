#include "dg/audio/ps4_audio_session.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <iomanip>
#include <limits>
#include <set>
#include <sstream>
#include <string>
#include <thread>
#include <utility>
#include <vector>

namespace dg::audio {
namespace {

std::string sanitizeToken(std::string_view text) {
  if (text.empty()) return "unknown";
  std::string out;
  out.reserve(text.size());
  for (unsigned char ch : text) {
    const bool keep = (ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z') ||
                      (ch >= '0' && ch <= '9') || ch == '.' || ch == '_' || ch == '-';
    out.push_back(keep ? static_cast<char>(ch) : '_');
  }
  if (out.empty()) return "unknown";
  return out;
}

std::string formatFixed(double value, int precision) {
  if (!std::isfinite(value)) value = 0.0;
  std::ostringstream os;
  os.setf(std::ios::fixed);
  os << std::setprecision(precision) << value;
  return os.str();
}

CueChannel channelForCategory(std::string_view category) noexcept {
  if (category == "bgm") return CueChannel::Bgm;
  if (category == "se") return CueChannel::Se;
  if (category == "me") return CueChannel::Me;
  if (category == "voice") return CueChannel::Voice;
  return CueChannel::Auto;
}

size_t channelSlot(CueChannel channel) noexcept {
  switch (channel) {
    case CueChannel::Bgm: return 1;
    case CueChannel::Se: return 2;
    case CueChannel::Me: return 3;
    case CueChannel::Voice: return 4;
    case CueChannel::Auto:
    default:
      return 0;
  }
}

}  // namespace

// ---------------------------------------------------------------------------
// Cue channel names
// ---------------------------------------------------------------------------

const char* cueChannelName(CueChannel channel) noexcept {
  switch (channel) {
    case CueChannel::Auto: return "auto";
    case CueChannel::Bgm: return "bgm";
    case CueChannel::Se: return "se";
    case CueChannel::Me: return "me";
    case CueChannel::Voice: return "voice";
  }
  return "unknown";
}

// ---------------------------------------------------------------------------
// device_run markers
// ---------------------------------------------------------------------------

bool audioDeviceMarkerPassed(const AudioDeviceMarker& marker) noexcept {
  return marker.open && marker.running &&
         marker.sampleRate == kPs4AudioOutSampleRate &&
         marker.channels == kPs4AudioOutChannels && marker.deviceErrors == 0;
}

std::string formatAudioDeviceMarker(const AudioDeviceMarker& marker) {
  std::ostringstream os;
  os << "audio: open=" << (marker.open ? "true" : "false")
     << " running=" << (marker.running ? "true" : "false")
     << " sampleRate=" << marker.sampleRate
     << " channels=" << marker.channels
     << " deviceErrors=" << marker.deviceErrors
     << " blockFrames=" << marker.blockFrames
     << " deviceHandle=" << marker.deviceHandle
     << " lastDeviceError=" << marker.lastDeviceError
     << " outputGain=" << formatFixed(marker.outputGain, 4)
     << " callbacks=" << marker.callbacks
     << " pausedBlocks=" << marker.pausedBlocks
     << " framesRendered=" << marker.framesRendered
     << " framesSubmitted=" << marker.framesSubmitted
     << " underrunEvents=" << marker.underrunEvents
     << " overrunEvents=" << marker.overrunEvents
     << " commandsEnqueued=" << marker.commandsEnqueued
     << " commandsApplied=" << marker.commandsApplied
     << " commandsDropped=" << marker.commandsDropped
     << " seeks=" << marker.seeks
     << " pauses=" << marker.pauses
     << " resumes=" << marker.resumes
     << " playRequests=" << marker.playRequests
     << " playOk=" << marker.playOk
     << " playFailures=" << marker.playFailures
     << " activeBgm=" << marker.activeBgm
     << " activeSe=" << marker.activeSe
     << " activeVoice=" << marker.activeVoice
     << " masterVolume=" << formatFixed(marker.masterVolume, 4)
     << " muted=" << (marker.muted ? "true" : "false")
     << " clockMaster=" << sanitizeToken(marker.clockMaster)
     << " clockSeconds=" << formatFixed(marker.clockSeconds, 6)
     << " clockAudioSeconds=" << formatFixed(marker.clockAudioSeconds, 6)
     << " clockLocked=" << (marker.clockLocked ? "true" : "false")
     << " cues=" << marker.manifestCues
     << " scCues=" << marker.manifestScCues
     << " csCues=" << marker.manifestCsCues
     << " assets=" << marker.manifestAssets;
  return os.str();
}

std::string formatAudioFailureMarker(std::string_view reason) {
  return "audio: RESULT FAIL reason=" + sanitizeToken(reason);
}

std::string formatAudioCleanupMarker(bool audioClosed, std::string_view detail) {
  std::ostringstream os;
  if (audioClosed) {
    os << "cleanup: RESULT PASS audio_closed=1 audio_stopped=1";
  } else {
    os << "cleanup: RESULT FAIL audio_closed=0";
  }
  if (!detail.empty()) {
    os << " detail=" << sanitizeToken(detail);
  }
  return os.str();
}

// ---------------------------------------------------------------------------
// Ps4AudioSession construction / lifecycle
// ---------------------------------------------------------------------------

Ps4AudioSession::Ps4AudioSession(Ps4AudioSessionConfig config)
    : config_(std::move(config)),
      runtime_(config_.runtime),
      clock_(config_.clock),
      bridge_(&clock_, config_.enable_video_clock_bridge) {
  paused_ = config_.runtime.startPaused;
  clock_.setAudioAvailable(false);
}

Ps4AudioSession::~Ps4AudioSession() { shutdown(); }

bool Ps4AudioSession::init(std::string* error) {
  auto fail = [&](const std::string& message) {
    if (error != nullptr) *error = message;
    return false;
  };
  if (initialized_) {
    return fail("audio session is already initialized");
  }

  dg::assets::AssetRegistry* registry = config_.registry;
  owned_registry_.reset();
  if (registry == nullptr) {
    owned_registry_ = std::make_unique<dg::assets::AssetRegistry>();
    const dg::assets::Status status =
        dg::assets::AssetRegistry::mount(config_.mount_options, *owned_registry_);
    if (!status.ok()) {
      owned_registry_.reset();
      return fail("audio session: asset registry mount failed: " + status.message);
    }
    registry = owned_registry_.get();
  }
  if (registry == nullptr || !registry->mounted()) {
    owned_registry_.reset();
    return fail("audio session: asset registry is not mounted");
  }

  AudioServiceConfig serviceConfig;
  serviceConfig.manifestPath = config_.cue_manifest_path;
  serviceConfig.catalogPath = config_.cue_catalog_path;
  serviceConfig.manifestJson = config_.cue_manifest_json;
  serviceConfig.catalogJson = config_.cue_catalog_json;
  serviceConfig.registry = registry;
  serviceConfig.providerOptions = config_.provider_options;
  serviceConfig.masterVolume = config_.master_volume;
  serviceConfig.overrideSePool = config_.override_se_pool;
  serviceConfig.sePoolCapacity = config_.se_pool_capacity;
  serviceConfig.sePoolMaxPerCue = config_.se_pool_max_per_cue;

  std::string serviceError;
  if (!service_.init(serviceConfig, &serviceError)) {
    owned_registry_.reset();
    return fail("audio session: " + serviceError);
  }

  clock_.reset(0.0);
  clock_.setAudioAvailable(false);
  paused_ = config_.runtime.startPaused;
  started_ = false;
  initialized_ = true;
  if (error != nullptr) error->clear();
  return true;
}

bool Ps4AudioSession::open(std::string* error) {
  auto fail = [&](const std::string& message) {
    if (error != nullptr) *error = message;
    return false;
  };
  if (!initialized_) {
    return fail("audio session is not initialized");
  }
  if (runtime_.isOpen()) {
    return fail("audio session is already open");
  }
  std::string openError;
  if (!runtime_.openWithCallback(
          AudioSpec{kPs4AudioOutSampleRate, kPs4AudioOutChannels},
          &AudioService::renderCallback, &service_, &openError)) {
    return fail("audio session: " + openError);
  }
  runtime_.setClockObserver(&Ps4AudioSession::clockObserverTrampoline, &clock_);
  clock_.reset(0.0);
  clock_.setAudioAvailable(config_.clock.audioAvailable);
  paused_ = config_.runtime.startPaused;
  started_ = false;
  if (error != nullptr) error->clear();
  return true;
}

bool Ps4AudioSession::start(std::string* error) {
  auto fail = [&](const std::string& message) {
    if (error != nullptr) *error = message;
    return false;
  };
  if (!runtime_.isOpen()) {
    return fail("audio session is not open");
  }
  if (runtime_.isRunning()) {
    return fail("audio session is already running");
  }
  if (!runtime_.start()) {
    return fail("audio session: PS4 audio runtime start failed");
  }
  started_ = true;
  if (paused_) {
    clock_.pause();
  } else {
    clock_.play();
  }
  if (error != nullptr) error->clear();
  return true;
}

void Ps4AudioSession::stop() noexcept {
  try {
    if (runtime_.isOpen()) {
      runtime_.stop();
    }
    clock_.pause();
    started_ = false;
  } catch (...) {
  }
}

void Ps4AudioSession::close() noexcept {
  try {
    if (runtime_.isOpen()) {
      if (runtime_.isRunning()) {
        runtime_.stop();
      }
      runtime_.close();
    }
    clock_.pause();
    clock_.setAudioAvailable(false);
    started_ = false;
  } catch (...) {
  }
}

void Ps4AudioSession::shutdown() noexcept {
  close();
  try {
    service_.shutdown();
  } catch (...) {
  }
  owned_registry_.reset();
  initialized_ = false;
  started_ = false;
  paused_ = config_.runtime.startPaused;
}

bool Ps4AudioSession::isOpen() const noexcept { return runtime_.isOpen(); }
bool Ps4AudioSession::isRunning() const noexcept { return runtime_.isRunning(); }

dg::assets::AssetRegistry* Ps4AudioSession::registry() noexcept {
  if (owned_registry_) return owned_registry_.get();
  return config_.registry;
}

// ---------------------------------------------------------------------------
// Mixing / playback request wrappers
// ---------------------------------------------------------------------------

AudioRequestId Ps4AudioSession::playAsset(std::string_view cueOrAsset,
                                          const PlayOptions& options) {
  return service_.playAsset(cueOrAsset, options);
}

AudioRequestId Ps4AudioSession::playBgm(std::string_view cueOrAsset,
                                        const PlayOptions& options) {
  return service_.playBgm(cueOrAsset, options);
}

AudioRequestId Ps4AudioSession::playSe(std::string_view cueOrAsset,
                                       const PlayOptions& options) {
  return service_.playSe(cueOrAsset, options);
}

AudioRequestId Ps4AudioSession::playVoice(std::string_view cueOrAsset,
                                          const PlayOptions& options) {
  return service_.playVoice(cueOrAsset, options);
}

AudioRequestId Ps4AudioSession::stopBgm(BgmSlot slot, float fadeOutMs) {
  return service_.stopBgm(slot, fadeOutMs);
}

AudioRequestId Ps4AudioSession::stopAllBgm(float fadeOutMs) {
  return service_.stopAllBgm(fadeOutMs);
}

AudioRequestId Ps4AudioSession::setBgmPaused(BgmSlot slot, bool paused) {
  return service_.setBgmPaused(slot, paused);
}

AudioRequestId Ps4AudioSession::stopSe(uint64_t playbackId, float fadeOutMs) {
  return service_.stopSe(playbackId, fadeOutMs);
}

AudioRequestId Ps4AudioSession::stopAllSe() { return service_.stopAllSe(); }

AudioRequestId Ps4AudioSession::stopVoice(uint64_t playbackId, float fadeOutMs) {
  return service_.stopVoice(playbackId, fadeOutMs);
}

AudioRequestId Ps4AudioSession::stopAllVoices() { return service_.stopAllVoices(); }

size_t Ps4AudioSession::stopAll(float bgmFadeOutMs) {
  size_t enqueued = 0;
  if (service_.stopAllBgm(bgmFadeOutMs) != kInvalidAudioRequestId) ++enqueued;
  if (service_.stopAllSe() != kInvalidAudioRequestId) ++enqueued;
  if (service_.stopAllVoices() != kInvalidAudioRequestId) ++enqueued;
  return enqueued;
}

AudioRequestId Ps4AudioSession::setMasterVolume(float gain) {
  return service_.setMasterVolume(gain);
}

float Ps4AudioSession::masterVolume() const noexcept { return service_.masterVolume(); }

void Ps4AudioSession::setMuted(bool muted) noexcept { runtime_.setMuted(muted); }

bool Ps4AudioSession::muted() const noexcept { return runtime_.muted(); }

AudioRequestId Ps4AudioSession::setBusGain(BusId bus, float gain) {
  return service_.setBusGain(bus, gain);
}

AudioRequestId Ps4AudioSession::setBusMuted(BusId bus, bool muted) {
  return service_.setBusMuted(bus, muted);
}

AudioRequestId Ps4AudioSession::setSoundClassGain(std::string_view soundClass, float gain) {
  return service_.setSoundClassGain(soundClass, gain);
}

AudioRequestId Ps4AudioSession::setSoundClassMuted(std::string_view soundClass,
                                                   bool muted) {
  return service_.setSoundClassMuted(soundClass, muted);
}

AudioRequestId Ps4AudioSession::setDuckTrigger(std::string_view id, BusId targetBus,
                                               float gain, int priority,
                                               float attackMs, float releaseMs) {
  return service_.setDuckTrigger(id, targetBus, gain, priority, attackMs, releaseMs);
}

AudioRequestId Ps4AudioSession::setDuckTriggerActive(std::string_view id, bool active) {
  return service_.setDuckTriggerActive(id, active);
}

AudioRequestId Ps4AudioSession::clearDuckTrigger(std::string_view id) {
  return service_.clearDuckTrigger(id);
}

AudioRequestId Ps4AudioSession::clearAllDuckTriggers() {
  return service_.clearAllDuckTriggers();
}

// ---------------------------------------------------------------------------
// Host fake-device pump + bounded waits
// ---------------------------------------------------------------------------

void Ps4AudioSession::pumpHostDeviceOnce() {
#if !defined(__ORBIS__)
  if (!runtime_.isOpen() || !runtime_.isRunning()) return;
  FakePs4AudioOutDevice& fake = runtime_.backend().fakeDevice();
  const size_t block = runtime_.backend().blockFrames();
  if (block == 0 || fake.queuedBlocks() == 0) return;
  std::vector<int16_t> discard(block * static_cast<size_t>(kPs4AudioOutChannels), 0);
  (void)fake.consumeFrames(discard.data(), block);
#endif
}

template <typename Pred>
bool Ps4AudioSession::waitFor(Pred&& pred, uint32_t timeoutMs) {
  const auto deadline =
      std::chrono::steady_clock::now() + std::chrono::milliseconds(timeoutMs);
  for (;;) {
    if (pred()) return true;
    pumpHostDeviceOnce();
    if (std::chrono::steady_clock::now() >= deadline) return pred();
    std::this_thread::sleep_for(std::chrono::milliseconds(1));
  }
}

bool Ps4AudioSession::waitForRenderedFrames(uint64_t minFrames, uint32_t timeoutMs) {
  return waitFor(
      [this, minFrames] { return runtime_.telemetry().framesRendered >= minFrames; },
      timeoutMs);
}

// ---------------------------------------------------------------------------
// A/V sync transport
// ---------------------------------------------------------------------------

void Ps4AudioSession::clockObserverTrampoline(void* user, uint32_t sampleRate,
                                              uint64_t framesThisBlock) noexcept {
  auto* clock = static_cast<dg::avsync::AudioMasterClock*>(user);
  if (clock == nullptr || framesThisBlock == 0) return;
  // The runtime always renders 48 kHz stereo; do not invent rate conversion.
  if (sampleRate != kPs4AudioOutSampleRate) return;
  clock->onSamplesRendered(framesThisBlock);
}

bool Ps4AudioSession::setPaused(bool pause, std::string* error) {
  auto fail = [&](const std::string& message) {
    if (error != nullptr) *error = message;
    return false;
  };
  if (!runtime_.isOpen()) return fail("audio session is not open");
  if (!runtime_.isRunning()) return fail("audio session is not running");
  if (paused_ == pause && runtime_.telemetry().paused == pause) {
    if (error != nullptr) error->clear();
    return true;
  }
  if (!runtime_.setPaused(pause)) {
    return fail("audio session: runtime pause command rejected");
  }
  if (pause) {
    // Wait until the audio thread applied the pause command; from then on no
    // render callback or clock observer runs until resume.
    if (!waitFor([this] { return !runtime_.clockState().playing; }, 3000)) {
      return fail("audio session: timed out waiting for audio pause");
    }
    paused_ = true;
    clock_.pause();
  } else {
    // Restart the clock before the audio thread renders again so the first
    // resumed block is counted.
    paused_ = false;
    clock_.play();
    if (!waitFor([this] { return runtime_.clockState().playing; }, 3000)) {
      return fail("audio session: timed out waiting for audio resume");
    }
  }
  if (error != nullptr) error->clear();
  return true;
}

bool Ps4AudioSession::seek(double mediaSeconds, std::string* error) {
  auto fail = [&](const std::string& message) {
    if (error != nullptr) *error = message;
    return false;
  };
  if (!runtime_.isOpen()) return fail("audio session is not open");
  if (!runtime_.isRunning()) return fail("audio session is not running");
  if (!std::isfinite(mediaSeconds) || mediaSeconds < 0.0) {
    return fail("audio session: seek time must be finite and >= 0");
  }

  const bool wasPlaying = !paused_;
  if (wasPlaying) {
    std::string pauseError;
    if (!setPaused(true, &pauseError)) return fail(pauseError);
  }

  // The runtime is paused here: its blocks drain commands but invoke no
  // render callback/observer, so the master clock epoch can be reset safely.
  const uint64_t seeksBefore = runtime_.telemetry().seeks;
  clock_.seek(mediaSeconds);
  if (!runtime_.seek(mediaSeconds)) {
    if (wasPlaying) {
      std::string ignored;
      (void)setPaused(false, &ignored);
    }
    return fail("audio session: runtime seek command rejected");
  }
  const bool applied = waitFor(
      [this, seeksBefore] {
        const Ps4AudioTelemetry t = runtime_.telemetry();
        return t.seeks > seeksBefore && t.commandsPending == 0;
      },
      3000);
  if (!applied) {
    if (wasPlaying) {
      std::string ignored;
      (void)setPaused(false, &ignored);
    }
    return fail("audio session: timed out waiting for audio seek");
  }
  if (wasPlaying) {
    std::string resumeError;
    if (!setPaused(false, &resumeError)) return fail(resumeError);
  }
  if (error != nullptr) error->clear();
  return true;
}

const dg::avsync::ClockSnapshot& Ps4AudioSession::updateClock() {
  return clock_.update();
}

// ---------------------------------------------------------------------------
// Cue-table wiring
// ---------------------------------------------------------------------------

CueExpansion Ps4AudioSession::expandCue(std::string_view cueName) const {
  CueExpansion out;
  out.cue_name = std::string(cueName);
  if (!service_.isInitialized()) return out;
  const CueManifest& manifest = service_.manifest();
  const CueDefinition* cue = manifest.findCue(cueName);
  if (cue == nullptr) return out;

  out.known = true;
  out.sound_cue = cue->isSoundCue();
  out.event_script = cue->isEventScript();

  std::set<std::string> seen;
  auto addAsset = [&](const std::string& id, CueChannel fallback) {
    if (!seen.insert(id).second) return;
    const CueAssetInfo* info = manifest.findAsset(id);
    if (info == nullptr) {
      out.missing_assets.push_back(id);
      return;
    }
    CueChannel channel = channelForCategory(info->category);
    if (channel == CueChannel::Auto) channel = fallback;
    out.assets.push_back(CueAssetRef{id, channel});
  };

  if (cue->isSoundCue()) {
    out.delegated_to_controller = true;
    const CueChannel cueChannel = channelForCategory(cue->category);
    for (const std::string& id : cue->variants) addAsset(id, cueChannel);
    return out;
  }

  // CS_* EventScript package: direct refs in manifest order (bgm, se, me,
  // voice), then the variants of every nested SC_* SoundCue (matches
  // CueManifest::resolveCueAssets ordering).
  for (const std::string& id : cue->refs.bgm) addAsset(id, CueChannel::Bgm);
  for (const std::string& id : cue->refs.se) addAsset(id, CueChannel::Se);
  for (const std::string& id : cue->refs.me) addAsset(id, CueChannel::Me);
  for (const std::string& id : cue->refs.voice) addAsset(id, CueChannel::Voice);
  for (const std::string& nestedName : cue->refs.cues) {
    out.nested_cues.push_back(nestedName);
    const CueDefinition* nested = manifest.findCue(nestedName);
    if (nested == nullptr || !nested->isSoundCue()) {
      out.missing_nested_cues.push_back(nestedName);
      continue;
    }
    const CueChannel nestedChannel = channelForCategory(nested->category);
    for (const std::string& id : nested->variants) addAsset(id, nestedChannel);
  }
  return out;
}

CueStepReport Ps4AudioSession::playCueImpl(std::string_view cueName,
                                           const CuePlayOptions& options,
                                           CueSequenceReport* aggregate) {
  CueStepReport step;
  step.cue_name = std::string(cueName);
  if (aggregate != nullptr) ++aggregate->total_cues;

  auto record = [&](size_t slot) {
    if (aggregate == nullptr) return;
    aggregate->total_candidates += step.candidates;
    aggregate->total_planned += step.planned;
    aggregate->total_requested += step.requested;
    aggregate->total_rejected += step.rejected;
    if (slot < aggregate->by_channel.size()) ++aggregate->by_channel[slot];
  };

  if (!service_.isInitialized()) {
    step.source = "unavailable";
    step.planned = 1;
    step.rejected = 1;
    if (aggregate != nullptr) {
      aggregate->total_planned += step.planned;
      aggregate->total_rejected += step.rejected;
      aggregate->steps.push_back(step);
    }
    return step;
  }

  const CueExpansion expansion = expandCue(cueName);
  if (!expansion.known) {
    step.source = "unknown";
    if (aggregate != nullptr) {
      ++aggregate->unknown_cues;
      aggregate->steps.push_back(step);
    }
    return step;
  }

  if (expansion.sound_cue) {
    step.source = "SC";
    if (aggregate != nullptr) ++aggregate->sc_cues;
    const CueDefinition* cue = service_.manifest().findCue(cueName);
    CueChannel channel = cue != nullptr ? channelForCategory(cue->category)
                                        : CueChannel::Auto;
    if (channel == CueChannel::Auto) {
      for (const CueAssetRef& ref : expansion.assets) {
        if (ref.channel != CueChannel::Auto) {
          channel = ref.channel;
          break;
        }
      }
    }
    step.channel = channel;
    step.candidates = expansion.assets.size();
    step.planned = 1;
    AudioRequestId request = kInvalidAudioRequestId;
    switch (channel) {
      case CueChannel::Bgm:
        request = service_.playBgm(cueName, options.play);
        break;
      case CueChannel::Voice:
        request = service_.playVoice(cueName, options.play);
        break;
      case CueChannel::Se:
      case CueChannel::Me:
        request = service_.playSe(cueName, options.play);
        break;
      case CueChannel::Auto:
      default:
        request = service_.playAsset(cueName, options.play);
        break;
    }
    if (request != kInvalidAudioRequestId) {
      step.requested = 1;
      if (aggregate != nullptr) aggregate->request_ids.push_back(request);
    } else {
      step.rejected = 1;
    }
    record(channelSlot(channel));
    if (aggregate != nullptr) aggregate->steps.push_back(step);
    return step;
  }

  // CS_* EventScript package: bounded candidate selection (see header notes).
  step.source = "CS";
  if (aggregate != nullptr) ++aggregate->cs_cues;
  step.channel = CueChannel::Auto;
  step.candidates = expansion.assets.size();

  std::vector<const CueAssetRef*> selected;
  if (!options.cs_select_assets.empty()) {
    std::set<std::string> allowed;
    for (const CueAssetRef& ref : expansion.assets) allowed.insert(ref.asset_id);
    for (const std::string& wanted : options.cs_select_assets) {
      if (allowed.find(wanted) == allowed.end()) {
        ++step.planned;
        ++step.rejected;
        continue;
      }
      bool duplicate = false;
      for (const CueAssetRef* existing : selected) {
        if (existing->asset_id == wanted) {
          duplicate = true;
          break;
        }
      }
      if (duplicate) continue;
      for (const CueAssetRef& ref : expansion.assets) {
        if (ref.asset_id == wanted) {
          selected.push_back(&ref);
          break;
        }
      }
    }
  } else if (options.cs_max_assets_per_channel > 0) {
    std::array<size_t, 5> counts{0, 0, 0, 0, 0};
    for (const CueAssetRef& ref : expansion.assets) {
      const size_t slot = channelSlot(ref.channel);
      if (slot == 0 || counts[slot] >= options.cs_max_assets_per_channel) continue;
      selected.push_back(&ref);
      ++counts[slot];
    }
  }
  step.planned += selected.size();

  for (const CueAssetRef* ref : selected) {
    AudioRequestId request = kInvalidAudioRequestId;
    switch (ref->channel) {
      case CueChannel::Bgm:
        request = service_.playBgm(ref->asset_id, options.play);
        break;
      case CueChannel::Voice:
        request = service_.playVoice(ref->asset_id, options.play);
        break;
      case CueChannel::Se:
      case CueChannel::Me:
        request = service_.playSe(ref->asset_id, options.play);
        break;
      case CueChannel::Auto:
      default:
        request = service_.playAsset(ref->asset_id, options.play);
        break;
    }
    if (request != kInvalidAudioRequestId) {
      ++step.requested;
      if (aggregate != nullptr) aggregate->request_ids.push_back(request);
      if (aggregate != nullptr) {
        const size_t slot = channelSlot(ref->channel);
        if (slot > 0 && slot < aggregate->by_channel.size()) {
          ++aggregate->by_channel[slot];
        }
      }
    } else {
      ++step.rejected;
    }
  }
  if (aggregate != nullptr) {
    aggregate->total_candidates += step.candidates;
    aggregate->total_planned += step.planned;
    aggregate->total_requested += step.requested;
    aggregate->total_rejected += step.rejected;
    aggregate->steps.push_back(step);
  }
  return step;
}

CueStepReport Ps4AudioSession::playCue(std::string_view cueName,
                                       const CuePlayOptions& options) {
  return playCueImpl(cueName, options, nullptr);
}

CueSequenceReport Ps4AudioSession::playCues(const std::vector<std::string>& cueNames,
                                            const CuePlayOptions& options) {
  CueSequenceReport report;
  for (const std::string& cue : cueNames) {
    (void)playCueImpl(cue, options, &report);
  }
  return report;
}

// ---------------------------------------------------------------------------
// Offline render + telemetry
// ---------------------------------------------------------------------------

void Ps4AudioSession::renderOffline(float* interleavedStereo, size_t frames) noexcept {
  if (interleavedStereo == nullptr || frames == 0) {
    if (frames == 0 && runtime_.isOpen() && !runtime_.isRunning()) {
      service_.render(nullptr, 0);
    }
    return;
  }
  if (runtime_.isOpen() && runtime_.isRunning()) return;
  service_.render(interleavedStereo, frames);
}

AudioDeviceMarker Ps4AudioSession::makeDeviceMarker() const {
  AudioDeviceMarker marker;
  const Ps4AudioTelemetry t = runtime_.telemetry();
  marker.open = t.open;
  marker.running = t.running;
  marker.sampleRate = t.sampleRate;
  marker.channels = t.channels;
  marker.deviceErrors = t.deviceErrors;

  marker.blockFrames = t.blockFrames;
  marker.deviceHandle = t.deviceHandle;
  marker.lastDeviceError = t.lastDeviceError;
  marker.outputGain = t.outputGain;
  marker.callbacks = t.callbacks;
  marker.pausedBlocks = t.pausedBlocks;
  marker.framesRendered = t.framesRendered;
  marker.framesSubmitted = t.framesSubmitted;
  marker.underrunEvents = t.underrunEvents;
  marker.overrunEvents = t.overrunEvents;
  marker.commandsEnqueued = t.commandsEnqueued;
  marker.commandsApplied = t.commandsApplied;
  marker.commandsDropped = t.commandsDropped;
  marker.seeks = t.seeks;
  marker.pauses = t.pauses;
  marker.resumes = t.resumes;

  const AudioServiceStats s = service_.stats();
  marker.playRequests = s.playRequests;
  marker.playOk = s.playOk;
  marker.playFailures = s.playFailures;
  marker.activeBgm = s.activeBgm;
  marker.activeSe = s.activeSe;
  marker.activeVoice = s.activeVoice;
  marker.masterVolume = s.masterVolume;
  marker.muted = t.muted;

  const dg::avsync::ClockSnapshot& c = clock_.snapshot();
  marker.clockMaster = dg::avsync::clockMasterName(c.master);
  marker.clockSeconds = c.presentationSeconds;
  marker.clockAudioSeconds = c.audioSeconds;
  marker.clockLocked = clock_.audioLocked();

  if (service_.isInitialized()) {
    const CueManifestSummary& summary = service_.manifest().summary();
    marker.manifestCues = summary.totalCues;
    marker.manifestScCues = summary.scCues;
    marker.manifestCsCues = summary.csCues;
    marker.manifestAssets = static_cast<uint64_t>(service_.manifest().assets().size());
  }
  return marker;
}

Ps4AudioTelemetry Ps4AudioSession::runtimeTelemetry() const noexcept {
  return runtime_.telemetry();
}

Ps4AudioClockState Ps4AudioSession::runtimeClockState() const noexcept {
  return runtime_.clockState();
}

AudioServiceStats Ps4AudioSession::serviceStats() const noexcept { return service_.stats(); }

const CueManifest& Ps4AudioSession::manifest() const noexcept { return service_.manifest(); }

}  // namespace dg::audio
