#include "dg/audio/audio_service.hpp"

#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <limits>
#include <map>
#include <string>
#include <type_traits>
#include <utility>
#include <vector>

namespace dg::audio {
namespace {

template <typename T, size_t Capacity>
class SpscRing {
 public:
  static_assert(Capacity > 0 && (Capacity & (Capacity - 1)) == 0,
                "SpscRing capacity must be a power of two");
  static_assert(std::is_trivially_copyable<T>::value,
                "SpscRing element must be trivially copyable");

  SpscRing() = default;

  bool push(const T& value) noexcept {
    const uint32_t head = head_.load(std::memory_order_relaxed);
    const uint32_t tail = tail_.load(std::memory_order_acquire);
    // Monotonic 32-bit indices; unsigned wrap preserves the distance check
    // for queue depths far below 2^31.
    if (static_cast<uint32_t>(head - tail) >= Capacity) return false;
    slots_[head & kMask] = value;
    head_.store(static_cast<uint32_t>(head + 1), std::memory_order_release);
    return true;
  }

  bool pop(T& out) noexcept {
    const uint32_t tail = tail_.load(std::memory_order_relaxed);
    const uint32_t head = head_.load(std::memory_order_acquire);
    if (tail == head) return false;
    out = slots_[tail & kMask];
    tail_.store(static_cast<uint32_t>(tail + 1), std::memory_order_release);
    return true;
  }

  size_t size() const noexcept {
    const uint32_t head = head_.load(std::memory_order_acquire);
    const uint32_t tail = tail_.load(std::memory_order_acquire);
    return static_cast<size_t>(static_cast<uint32_t>(head - tail));
  }

  bool empty() const noexcept {
    return head_.load(std::memory_order_acquire) ==
           tail_.load(std::memory_order_acquire);
  }

  // Only safe while producer and consumer are both quiescent.
  void clear() noexcept {
    head_.store(0, std::memory_order_relaxed);
    tail_.store(0, std::memory_order_relaxed);
  }

 private:
  static constexpr uint32_t kMask = static_cast<uint32_t>(Capacity - 1);
  std::array<T, Capacity> slots_{};
  std::atomic<uint32_t> head_{0};  // producer position
  std::atomic<uint32_t> tail_{0};  // consumer position
};

struct AudioServiceCommand {
  AudioCommandKind kind = AudioCommandKind::None;
  AudioRequestId requestId = 0;
  char target[kAudioServiceMaxTargetChars]{};
  uint8_t loopMode = 0;   // LoopMode
  uint8_t slot = 0;       // BgmSlot
  uint8_t bus = 0;        // BusId
  uint8_t boolValue = 0;  // paused / muted / active
  uint8_t flags = 0;      // bit0: variant index present; bit1: crossfade
  uint8_t reserved[3]{};
  int32_t priority = -1;
  uint64_t playbackId = 0;
  uint64_t variantIndex = 0;
  float volume = 1.0f;
  float pan = 0.0f;
  float fadeInMs = -1.0f;
  float fadeOutMs = -1.0f;
  float duckGain = 0.0f;
  float gain = 0.0f;
  float attackMs = 0.0f;
  float releaseMs = 0.0f;
};

static_assert(std::is_trivially_copyable<AudioServiceCommand>::value,
              "AudioServiceCommand must be trivially copyable");
static_assert(std::is_trivially_copyable<AudioCommandResult>::value,
              "AudioCommandResult must be trivially copyable");
static_assert(std::is_trivially_copyable<AudioServiceEvent>::value,
              "AudioServiceEvent must be trivially copyable");

constexpr uint8_t kFlagHasVariant = 0x1u;
constexpr uint8_t kFlagCrossfade = 0x2u;

template <size_t N>
void copyFixed(char (&dst)[N], std::string_view src) noexcept {
  const size_t n = std::min(src.size(), N - 1);
  for (size_t i = 0; i < n; ++i) dst[i] = src[i];
  dst[n] = '\0';
}

bool parseBusName(std::string_view name, BusId& out) noexcept {
  if (name == "Master") {
    out = BusId::Master;
    return true;
  }
  if (name == "BGM") {
    out = BusId::BGM;
    return true;
  }
  if (name == "SFX") {
    out = BusId::SFX;
    return true;
  }
  if (name == "Voice") {
    out = BusId::Voice;
    return true;
  }
  if (name == "UI") {
    out = BusId::UI;
    return true;
  }
  return false;
}

bool validTarget(std::string_view target) noexcept {
  return !target.empty() && target.size() < kAudioServiceMaxTargetChars;
}

bool sanitizeGain(float input, float& out) noexcept {
  if (!std::isfinite(input)) return false;
  out = std::max(0.0f, std::min(kMaxGain, input));
  return true;
}

constexpr float kGainEpsilon = 1e-7f;

} // namespace

const char* audioCommandKindName(AudioCommandKind kind) noexcept {
  switch (kind) {
    case AudioCommandKind::None: return "None";
    case AudioCommandKind::PlayAsset: return "PlayAsset";
    case AudioCommandKind::PlayBgm: return "PlayBgm";
    case AudioCommandKind::PlaySe: return "PlaySe";
    case AudioCommandKind::PlayVoice: return "PlayVoice";
    case AudioCommandKind::StopBgm: return "StopBgm";
    case AudioCommandKind::StopAllBgm: return "StopAllBgm";
    case AudioCommandKind::SetBgmPaused: return "SetBgmPaused";
    case AudioCommandKind::StopSe: return "StopSe";
    case AudioCommandKind::StopAllSe: return "StopAllSe";
    case AudioCommandKind::StopVoice: return "StopVoice";
    case AudioCommandKind::StopAllVoices: return "StopAllVoices";
    case AudioCommandKind::SetMasterVolume: return "SetMasterVolume";
    case AudioCommandKind::SetBusGain: return "SetBusGain";
    case AudioCommandKind::SetBusMuted: return "SetBusMuted";
    case AudioCommandKind::SetSoundClassGain: return "SetSoundClassGain";
    case AudioCommandKind::SetSoundClassMuted: return "SetSoundClassMuted";
    case AudioCommandKind::SetDuckTrigger: return "SetDuckTrigger";
    case AudioCommandKind::SetDuckTriggerActive: return "SetDuckTriggerActive";
    case AudioCommandKind::ClearDuckTrigger: return "ClearDuckTrigger";
    case AudioCommandKind::ClearAllDuckTriggers: return "ClearAllDuckTriggers";
  }
  return "Unknown";
}

struct AudioService::Impl {
  std::atomic<bool> initialized_{false};
  CueManifest manifest_;
  AudioCatalog catalog_;
  dg::assets::AssetRegistry* registry_ = nullptr;
  std::map<std::string, BusId> soundClassBuses_;
  std::unique_ptr<AssetRegistryCueAssetProvider> provider_;
  std::unique_ptr<CueController> controller_;

  SpscRing<AudioServiceCommand, kAudioServiceCommandCapacity> commands_;
  SpscRing<AudioCommandResult, kAudioServiceResultCapacity> results_;
  SpscRing<AudioServiceEvent, kAudioServiceEventCapacity> events_;

  AudioRequestId nextRequestId_ = 0;

  std::atomic<uint64_t> framesRendered_{0};
  std::atomic<uint64_t> renderCalls_{0};
  std::atomic<uint64_t> commandsEnqueued_{0};
  std::atomic<uint64_t> commandsApplied_{0};
  std::atomic<uint64_t> commandsDropped_{0};
  std::atomic<uint64_t> commandsRejected_{0};
  std::atomic<uint64_t> playRequests_{0};
  std::atomic<uint64_t> playOk_{0};
  std::atomic<uint64_t> playFailures_{0};
  std::atomic<uint64_t> assetUnavailable_{0};
  std::atomic<uint64_t> resultsEnqueued_{0};
  std::atomic<uint64_t> resultsDropped_{0};
  std::atomic<uint64_t> eventsEnqueued_{0};
  std::atomic<uint64_t> eventsDropped_{0};
  std::atomic<uint64_t> renderExceptions_{0};

  std::atomic<float> desiredMasterVolume_{1.0f};
  std::atomic<float> appliedMasterVolume_{1.0f};
  std::atomic<float> bgmDuckFactor_{1.0f};
  std::atomic<float> bgmGain_{1.0f};
  std::atomic<float> sfxGain_{1.0f};
  std::atomic<float> voiceGain_{1.0f};
  std::atomic<float> uiGain_{1.0f};
  std::atomic<float> masterBusGain_{1.0f};
  std::atomic<uint64_t> activeBgm_{0};
  std::atomic<uint64_t> activeSe_{0};
  std::atomic<uint64_t> activeVoice_{0};
  std::atomic<uint64_t> activeMixerVoices_{0};

  std::vector<float> int16Scratch_;

  AudioRequestId nextRequestId() noexcept {
    ++nextRequestId_;
    if (nextRequestId_ == 0) nextRequestId_ = 1;
    return nextRequestId_;
  }

  void reject() noexcept { commandsRejected_.fetch_add(1, std::memory_order_relaxed); }

  AudioRequestId submit(const AudioServiceCommand& command) noexcept {
    if (commands_.push(command)) {
      commandsEnqueued_.fetch_add(1, std::memory_order_relaxed);
      return command.requestId;
    }
    commandsDropped_.fetch_add(1, std::memory_order_relaxed);
    return kInvalidAudioRequestId;
  }

  AudioRequestId beginCommand(AudioServiceCommand& command, AudioCommandKind kind) noexcept {
    command = AudioServiceCommand{};
    command.kind = kind;
    command.requestId = nextRequestId();
    return command.requestId;
  }

  AudioRequestId enqueuePlay(AudioCommandKind kind, std::string_view target,
                             const PlayOptions& options) noexcept {
    if (!initialized_.load(std::memory_order_acquire)) return kInvalidAudioRequestId;
    if (!validTarget(target)) {
      reject();
      return kInvalidAudioRequestId;
    }
    AudioServiceCommand cmd;
    beginCommand(cmd, kind);
    copyFixed(cmd.target, target);
    cmd.loopMode = static_cast<uint8_t>(options.loop);
    cmd.slot = static_cast<uint8_t>(options.slot);
    cmd.volume = options.volume;
    cmd.pan = options.pan;
    cmd.fadeInMs = options.fadeInMs;
    cmd.fadeOutMs = options.fadeOutMs;
    cmd.duckGain = options.duckGain;
    cmd.priority = static_cast<int32_t>(options.priority);
    if (options.variantIndex.has_value()) {
      cmd.flags |= kFlagHasVariant;
      cmd.variantIndex = static_cast<uint64_t>(*options.variantIndex);
    }
    if (options.crossfade) cmd.flags |= kFlagCrossfade;
    return submit(cmd);
  }

  void publishState() noexcept {
    if (!controller_) return;
    bgmDuckFactor_.store(controller_->duckFactor(), std::memory_order_relaxed);
    bgmGain_.store(controller_->busGain(BusId::BGM), std::memory_order_relaxed);
    sfxGain_.store(controller_->busGain(BusId::SFX), std::memory_order_relaxed);
    voiceGain_.store(controller_->busGain(BusId::Voice), std::memory_order_relaxed);
    uiGain_.store(controller_->busGain(BusId::UI), std::memory_order_relaxed);
    masterBusGain_.store(controller_->busGain(BusId::Master), std::memory_order_relaxed);
    activeBgm_.store(controller_->activeBgmCount(), std::memory_order_relaxed);
    activeSe_.store(controller_->activeSeCount(), std::memory_order_relaxed);
    activeVoice_.store(controller_->activeVoiceCount(), std::memory_order_relaxed);
    activeMixerVoices_.store(controller_->mixer().activeVoiceCount(),
                             std::memory_order_relaxed);
  }

  void pushResult(const AudioCommandResult& result) noexcept {
    if (results_.push(result)) {
      resultsEnqueued_.fetch_add(1, std::memory_order_relaxed);
    } else {
      resultsDropped_.fetch_add(1, std::memory_order_relaxed);
    }
  }

  void pushSimpleResult(const AudioServiceCommand& cmd, bool ok) noexcept {
    AudioCommandResult r{};
    r.requestId = cmd.requestId;
    r.kind = cmd.kind;
    r.ok = ok;
    r.status = ok ? CueStatus::Ok : CueStatus::InvalidArgument;
    pushResult(r);
  }

  void pushPlayResult(const AudioServiceCommand& cmd, const PlayResult& pr) noexcept {
    AudioCommandResult r{};
    r.requestId = cmd.requestId;
    r.kind = cmd.kind;
    r.ok = pr.ok();
    r.status = pr.status;
    r.playbackId = pr.playbackId;
    r.mixerVoice = pr.mixerVoice;
    r.slot = pr.slot;
    r.variantIndex = static_cast<uint32_t>(
        std::min<size_t>(pr.variantIndex, std::numeric_limits<uint32_t>::max()));
    copyFixed(r.resolvedAssetId, pr.resolvedAssetId);
    copyFixed(r.resolvedCueName, pr.resolvedCueName);
    pushResult(r);
  }

  void processCommands() {
    AudioServiceCommand cmd;
    while (commands_.pop(cmd)) {
      if (cmd.kind == AudioCommandKind::PlayAsset ||
          cmd.kind == AudioCommandKind::PlayBgm ||
          cmd.kind == AudioCommandKind::PlaySe ||
          cmd.kind == AudioCommandKind::PlayVoice) {
        playRequests_.fetch_add(1, std::memory_order_relaxed);
        PlayOptions opts;
        opts.loop = static_cast<LoopMode>(cmd.loopMode);
        opts.slot = static_cast<BgmSlot>(cmd.slot);
        if ((cmd.flags & kFlagHasVariant) != 0) {
          opts.variantIndex = static_cast<size_t>(cmd.variantIndex);
        }
        opts.crossfade = (cmd.flags & kFlagCrossfade) != 0;
        opts.volume = cmd.volume;
        opts.pan = cmd.pan;
        opts.fadeInMs = cmd.fadeInMs;
        opts.fadeOutMs = cmd.fadeOutMs;
        opts.duckGain = cmd.duckGain;
        opts.priority = static_cast<int>(cmd.priority);

        PlayResult pr;
        switch (cmd.kind) {
          case AudioCommandKind::PlayBgm:
            pr = controller_->playBgm(cmd.target, opts);
            break;
          case AudioCommandKind::PlaySe:
            pr = controller_->playSe(cmd.target, opts);
            break;
          case AudioCommandKind::PlayVoice:
            pr = controller_->playVoice(cmd.target, opts);
            break;
          case AudioCommandKind::PlayAsset:
          default:
            pr = controller_->playAsset(cmd.target, opts);
            break;
        }
        if (pr.ok()) {
          playOk_.fetch_add(1, std::memory_order_relaxed);
        } else {
          playFailures_.fetch_add(1, std::memory_order_relaxed);
          if (pr.status == CueStatus::AssetUnavailable) {
            assetUnavailable_.fetch_add(1, std::memory_order_relaxed);
          }
        }
        pushPlayResult(cmd, pr);
        commandsApplied_.fetch_add(1, std::memory_order_relaxed);
        continue;
      }

      bool ok = false;
      switch (cmd.kind) {
        case AudioCommandKind::StopBgm:
          ok = controller_->stopBgm(static_cast<BgmSlot>(cmd.slot), cmd.fadeOutMs);
          break;
        case AudioCommandKind::StopAllBgm:
          controller_->stopAllBgm(cmd.fadeOutMs);
          ok = true;
          break;
        case AudioCommandKind::SetBgmPaused:
          ok = controller_->setBgmPaused(static_cast<BgmSlot>(cmd.slot),
                                         cmd.boolValue != 0);
          break;
        case AudioCommandKind::StopSe:
          ok = controller_->stopSe(cmd.playbackId, cmd.fadeOutMs);
          break;
        case AudioCommandKind::StopAllSe:
          controller_->stopAllSe();
          ok = true;
          break;
        case AudioCommandKind::StopVoice:
          ok = controller_->stopVoice(cmd.playbackId, cmd.fadeOutMs);
          break;
        case AudioCommandKind::StopAllVoices:
          controller_->stopAllVoices();
          ok = true;
          break;
        case AudioCommandKind::SetMasterVolume:
          appliedMasterVolume_.store(cmd.gain, std::memory_order_relaxed);
          ok = true;
          break;
        case AudioCommandKind::SetBusGain:
        case AudioCommandKind::SetSoundClassGain: {
          const BusId bus = static_cast<BusId>(cmd.bus);
          if (isValidBus(bus)) {
            controller_->setBusGain(bus, cmd.gain);
            ok = true;
          }
          break;
        }
        case AudioCommandKind::SetBusMuted:
        case AudioCommandKind::SetSoundClassMuted: {
          const BusId bus = static_cast<BusId>(cmd.bus);
          if (isValidBus(bus)) {
            controller_->setBusMuted(bus, cmd.boolValue != 0);
            ok = true;
          }
          break;
        }
        case AudioCommandKind::SetDuckTrigger: {
          const BusId bus = static_cast<BusId>(cmd.bus);
          if (isValidBus(bus)) {
            ok = controller_->setDuckTrigger(std::string(cmd.target), bus, cmd.gain,
                                             static_cast<int>(cmd.priority),
                                             cmd.attackMs, cmd.releaseMs);
          }
          break;
        }
        case AudioCommandKind::SetDuckTriggerActive:
          ok = controller_->setDuckTriggerActive(std::string(cmd.target),
                                                 cmd.boolValue != 0);
          break;
        case AudioCommandKind::ClearDuckTrigger:
          ok = controller_->clearDuckTrigger(cmd.target);
          break;
        case AudioCommandKind::ClearAllDuckTriggers:
          controller_->clearAllDuckTriggers();
          ok = true;
          break;
        default:
          ok = false;
          break;
      }
      pushSimpleResult(cmd, ok);
      commandsApplied_.fetch_add(1, std::memory_order_relaxed);
    }
    publishState();
  }

  void drainEvents() {
    if (!controller_ || controller_->events().empty()) return;
    const std::vector<CueEvent> cueEvents = controller_->takeEvents();
    for (const CueEvent& ev : cueEvents) {
      AudioServiceEvent out{};
      out.type = ev.type;
      out.playbackId = ev.playbackId;
      out.frame = ev.frame;
      out.slot = ev.slot;
      copyFixed(out.assetId, ev.assetId);
      copyFixed(out.cueName, ev.cueName);
      if (events_.push(out)) {
        eventsEnqueued_.fetch_add(1, std::memory_order_relaxed);
      } else {
        eventsDropped_.fetch_add(1, std::memory_order_relaxed);
      }
    }
  }

  void render(float* out, size_t frames) noexcept {
    if (frames > 0 && out == nullptr) return;
    if (!initialized_.load(std::memory_order_acquire)) {
      if (frames > 0 && out != nullptr) {
        std::fill_n(out, frames * static_cast<size_t>(kMixChannels), 0.0f);
      }
      return;
    }
    try {
      processCommands();
      if (frames > 0) {
        controller_->renderFloat(out, frames);
        const float master = appliedMasterVolume_.load(std::memory_order_relaxed);
        const size_t samples = frames * static_cast<size_t>(kMixChannels);
        if (master <= 0.0f) {
          std::fill_n(out, samples, 0.0f);
        } else if (std::fabs(master - 1.0f) > kGainEpsilon) {
          for (size_t i = 0; i < samples; ++i) {
            out[i] = clampSample(out[i] * master);
          }
        }
        framesRendered_.fetch_add(frames, std::memory_order_relaxed);
        renderCalls_.fetch_add(1, std::memory_order_relaxed);
        publishState();
      }
      drainEvents();
    } catch (...) {
      renderExceptions_.fetch_add(1, std::memory_order_relaxed);
      if (frames > 0 && out != nullptr) {
        std::fill_n(out, frames * static_cast<size_t>(kMixChannels), 0.0f);
      }
    }
  }
};

AudioService::AudioService() : impl_(std::make_unique<Impl>()) {}
AudioService::~AudioService() = default;

bool AudioService::init(const AudioServiceConfig& config, std::string* error) {
  auto fail = [&](const std::string& message) {
    if (error != nullptr) *error = message;
    return false;
  };
  if (impl_->initialized_.load(std::memory_order_acquire)) {
    return fail("audio service already initialized");
  }
  if (config.registry == nullptr) {
    return fail("audio service: registry is null");
  }
  if (!config.registry->mounted()) {
    return fail("audio service: asset registry is not mounted");
  }

  CueManifest manifest;
  std::string err;
  if (!config.manifestJson.empty()) {
    if (!manifest.loadFromJson(config.manifestJson, &err)) {
      return fail("audio service: manifest: " + err);
    }
  } else if (!config.manifestPath.empty()) {
    if (!manifest.loadFromFile(config.manifestPath, &err)) {
      return fail("audio service: manifest: " + err);
    }
  } else {
    return fail("audio service: manifestPath or manifestJson is required");
  }

  AudioCatalog catalog;
  if (!config.catalogJson.empty()) {
    if (!catalog.loadFromJson(config.catalogJson, &err)) {
      return fail("audio service: catalog: " + err);
    }
  } else if (!config.catalogPath.empty()) {
    if (!catalog.loadFromFile(config.catalogPath, &err)) {
      return fail("audio service: catalog: " + err);
    }
  } else {
    return fail("audio service: catalogPath or catalogJson is required");
  }

  if (!catalog.validateAgainstManifest(manifest, &err)) {
    return fail("audio service: catalog/manifest coverage: " + err);
  }

  float master = 1.0f;
  if (!sanitizeGain(config.masterVolume, master)) {
    return fail("audio service: masterVolume must be finite");
  }

  try {
    impl_->manifest_ = manifest;
    impl_->catalog_ = std::move(catalog);
    impl_->registry_ = config.registry;
    impl_->soundClassBuses_.clear();
    for (const auto& kv : impl_->manifest_.soundClassBuses()) {
      BusId bus = BusId::Master;
      if (parseBusName(kv.second, bus)) {
        impl_->soundClassBuses_.emplace(kv.first, bus);
      }
    }

    auto provider = std::make_unique<AssetRegistryCueAssetProvider>(
        *impl_->registry_, impl_->catalog_, config.providerOptions);
    auto controller = std::make_unique<CueController>();
    std::string ctrlError;
    if (!controller->init(impl_->manifest_, provider.get(), &ctrlError)) {
      impl_->manifest_ = CueManifest{};
      impl_->catalog_.clear();
      impl_->soundClassBuses_.clear();
      return fail("audio service: controller init failed: " + ctrlError);
    }
    if (config.overrideSePool) {
      if (!controller->configureSePool(config.sePoolCapacity, config.sePoolMaxPerCue)) {
        impl_->manifest_ = CueManifest{};
        impl_->catalog_.clear();
        impl_->soundClassBuses_.clear();
        return fail("audio service: invalid SE pool override");
      }
    }

    impl_->provider_ = std::move(provider);
    impl_->controller_ = std::move(controller);
    impl_->commands_.clear();
    impl_->results_.clear();
    impl_->events_.clear();
    impl_->nextRequestId_ = 0;

    impl_->framesRendered_.store(0, std::memory_order_relaxed);
    impl_->renderCalls_.store(0, std::memory_order_relaxed);
    impl_->commandsEnqueued_.store(0, std::memory_order_relaxed);
    impl_->commandsApplied_.store(0, std::memory_order_relaxed);
    impl_->commandsDropped_.store(0, std::memory_order_relaxed);
    impl_->commandsRejected_.store(0, std::memory_order_relaxed);
    impl_->playRequests_.store(0, std::memory_order_relaxed);
    impl_->playOk_.store(0, std::memory_order_relaxed);
    impl_->playFailures_.store(0, std::memory_order_relaxed);
    impl_->assetUnavailable_.store(0, std::memory_order_relaxed);
    impl_->resultsEnqueued_.store(0, std::memory_order_relaxed);
    impl_->resultsDropped_.store(0, std::memory_order_relaxed);
    impl_->eventsEnqueued_.store(0, std::memory_order_relaxed);
    impl_->eventsDropped_.store(0, std::memory_order_relaxed);
    impl_->renderExceptions_.store(0, std::memory_order_relaxed);
    impl_->desiredMasterVolume_.store(master, std::memory_order_relaxed);
    impl_->appliedMasterVolume_.store(master, std::memory_order_relaxed);

    impl_->initialized_.store(true, std::memory_order_release);
    impl_->publishState();
  } catch (const std::exception& ex) {
    impl_->initialized_.store(false, std::memory_order_release);
    impl_->controller_.reset();
    impl_->provider_.reset();
    impl_->soundClassBuses_.clear();
    impl_->manifest_ = CueManifest{};
    impl_->catalog_.clear();
    return fail(std::string("audio service: init failed: ") + ex.what());
  } catch (...) {
    impl_->initialized_.store(false, std::memory_order_release);
    impl_->controller_.reset();
    impl_->provider_.reset();
    impl_->soundClassBuses_.clear();
    impl_->manifest_ = CueManifest{};
    impl_->catalog_.clear();
    return fail("audio service: init failed with unknown exception");
  }
  if (error != nullptr) error->clear();
  return true;
}

bool AudioService::isInitialized() const noexcept {
  return impl_->initialized_.load(std::memory_order_acquire);
}

void AudioService::shutdown() noexcept {
  impl_->initialized_.store(false, std::memory_order_release);
  impl_->controller_.reset();
  impl_->provider_.reset();
  impl_->soundClassBuses_.clear();
  impl_->commands_.clear();
  impl_->results_.clear();
  impl_->events_.clear();
  impl_->manifest_ = CueManifest{};
  impl_->catalog_.clear();
  impl_->int16Scratch_.clear();
  impl_->int16Scratch_.shrink_to_fit();
}

// ---------------------------------------------------------------------------
// Request API (control thread, single producer)
// ---------------------------------------------------------------------------

AudioRequestId AudioService::playAsset(std::string_view cueOrAsset,
                                       const PlayOptions& options) {
  return impl_->enqueuePlay(AudioCommandKind::PlayAsset, cueOrAsset, options);
}

AudioRequestId AudioService::playBgm(std::string_view cueOrAsset,
                                     const PlayOptions& options) {
  return impl_->enqueuePlay(AudioCommandKind::PlayBgm, cueOrAsset, options);
}

AudioRequestId AudioService::playSe(std::string_view cueOrAsset,
                                    const PlayOptions& options) {
  return impl_->enqueuePlay(AudioCommandKind::PlaySe, cueOrAsset, options);
}

AudioRequestId AudioService::playVoice(std::string_view cueOrAsset,
                                       const PlayOptions& options) {
  return impl_->enqueuePlay(AudioCommandKind::PlayVoice, cueOrAsset, options);
}

AudioRequestId AudioService::stopBgm(BgmSlot slot, float fadeOutMs) {
  if (!isInitialized()) return kInvalidAudioRequestId;
  AudioServiceCommand cmd;
  impl_->beginCommand(cmd, AudioCommandKind::StopBgm);
  cmd.slot = static_cast<uint8_t>(slot);
  cmd.fadeOutMs = fadeOutMs;
  return impl_->submit(cmd);
}

AudioRequestId AudioService::stopAllBgm(float fadeOutMs) {
  if (!isInitialized()) return kInvalidAudioRequestId;
  AudioServiceCommand cmd;
  impl_->beginCommand(cmd, AudioCommandKind::StopAllBgm);
  cmd.fadeOutMs = fadeOutMs;
  return impl_->submit(cmd);
}

AudioRequestId AudioService::setBgmPaused(BgmSlot slot, bool paused) {
  if (!isInitialized()) return kInvalidAudioRequestId;
  AudioServiceCommand cmd;
  impl_->beginCommand(cmd, AudioCommandKind::SetBgmPaused);
  cmd.slot = static_cast<uint8_t>(slot);
  cmd.boolValue = paused ? 1 : 0;
  return impl_->submit(cmd);
}

AudioRequestId AudioService::stopSe(uint64_t playbackId, float fadeOutMs) {
  if (!isInitialized()) return kInvalidAudioRequestId;
  AudioServiceCommand cmd;
  impl_->beginCommand(cmd, AudioCommandKind::StopSe);
  cmd.playbackId = playbackId;
  cmd.fadeOutMs = fadeOutMs;
  return impl_->submit(cmd);
}

AudioRequestId AudioService::stopAllSe() {
  if (!isInitialized()) return kInvalidAudioRequestId;
  AudioServiceCommand cmd;
  impl_->beginCommand(cmd, AudioCommandKind::StopAllSe);
  return impl_->submit(cmd);
}

AudioRequestId AudioService::stopVoice(uint64_t playbackId, float fadeOutMs) {
  if (!isInitialized()) return kInvalidAudioRequestId;
  AudioServiceCommand cmd;
  impl_->beginCommand(cmd, AudioCommandKind::StopVoice);
  cmd.playbackId = playbackId;
  cmd.fadeOutMs = fadeOutMs;
  return impl_->submit(cmd);
}

AudioRequestId AudioService::stopAllVoices() {
  if (!isInitialized()) return kInvalidAudioRequestId;
  AudioServiceCommand cmd;
  impl_->beginCommand(cmd, AudioCommandKind::StopAllVoices);
  return impl_->submit(cmd);
}

AudioRequestId AudioService::setMasterVolume(float gain) {
  if (!isInitialized()) return kInvalidAudioRequestId;
  float clamped = 1.0f;
  if (!sanitizeGain(gain, clamped)) {
    impl_->reject();
    return kInvalidAudioRequestId;
  }
  AudioServiceCommand cmd;
  impl_->beginCommand(cmd, AudioCommandKind::SetMasterVolume);
  cmd.gain = clamped;
  const float old = impl_->desiredMasterVolume_.load(std::memory_order_relaxed);
  impl_->desiredMasterVolume_.store(clamped, std::memory_order_relaxed);
  const AudioRequestId id = impl_->submit(cmd);
  if (id == kInvalidAudioRequestId) {
    impl_->desiredMasterVolume_.store(old, std::memory_order_relaxed);
  }
  return id;
}

float AudioService::masterVolume() const noexcept {
  return impl_->desiredMasterVolume_.load(std::memory_order_relaxed);
}

AudioRequestId AudioService::setBusGain(BusId bus, float gain) {
  if (!isInitialized()) return kInvalidAudioRequestId;
  float clamped = 0.0f;
  if (!isValidBus(bus) || !sanitizeGain(gain, clamped)) {
    impl_->reject();
    return kInvalidAudioRequestId;
  }
  AudioServiceCommand cmd;
  impl_->beginCommand(cmd, AudioCommandKind::SetBusGain);
  cmd.bus = static_cast<uint8_t>(bus);
  cmd.gain = clamped;
  return impl_->submit(cmd);
}

AudioRequestId AudioService::setBusMuted(BusId bus, bool muted) {
  if (!isInitialized()) return kInvalidAudioRequestId;
  if (!isValidBus(bus)) {
    impl_->reject();
    return kInvalidAudioRequestId;
  }
  AudioServiceCommand cmd;
  impl_->beginCommand(cmd, AudioCommandKind::SetBusMuted);
  cmd.bus = static_cast<uint8_t>(bus);
  cmd.boolValue = muted ? 1 : 0;
  return impl_->submit(cmd);
}

AudioRequestId AudioService::setSoundClassGain(std::string_view soundClass, float gain) {
  if (!isInitialized()) return kInvalidAudioRequestId;
  float clamped = 0.0f;
  if (!validTarget(soundClass) || !sanitizeGain(gain, clamped)) {
    impl_->reject();
    return kInvalidAudioRequestId;
  }
  const auto it = impl_->soundClassBuses_.find(std::string(soundClass));
  if (it == impl_->soundClassBuses_.end()) {
    impl_->reject();
    return kInvalidAudioRequestId;
  }
  AudioServiceCommand cmd;
  impl_->beginCommand(cmd, AudioCommandKind::SetSoundClassGain);
  copyFixed(cmd.target, soundClass);
  cmd.bus = static_cast<uint8_t>(it->second);
  cmd.gain = clamped;
  return impl_->submit(cmd);
}

AudioRequestId AudioService::setSoundClassMuted(std::string_view soundClass, bool muted) {
  if (!isInitialized()) return kInvalidAudioRequestId;
  if (!validTarget(soundClass)) {
    impl_->reject();
    return kInvalidAudioRequestId;
  }
  const auto it = impl_->soundClassBuses_.find(std::string(soundClass));
  if (it == impl_->soundClassBuses_.end()) {
    impl_->reject();
    return kInvalidAudioRequestId;
  }
  AudioServiceCommand cmd;
  impl_->beginCommand(cmd, AudioCommandKind::SetSoundClassMuted);
  copyFixed(cmd.target, soundClass);
  cmd.bus = static_cast<uint8_t>(it->second);
  cmd.boolValue = muted ? 1 : 0;
  return impl_->submit(cmd);
}

AudioRequestId AudioService::setDuckTrigger(std::string_view id, BusId targetBus,
                                            float gain, int priority, float attackMs,
                                            float releaseMs) {
  if (!isInitialized()) return kInvalidAudioRequestId;
  if (!validTarget(id) || !isValidBus(targetBus) || !std::isfinite(gain) ||
      !std::isfinite(attackMs) || !std::isfinite(releaseMs)) {
    impl_->reject();
    return kInvalidAudioRequestId;
  }
  AudioServiceCommand cmd;
  impl_->beginCommand(cmd, AudioCommandKind::SetDuckTrigger);
  copyFixed(cmd.target, id);
  cmd.bus = static_cast<uint8_t>(targetBus);
  cmd.gain = gain;
  cmd.priority = priority;
  cmd.attackMs = attackMs;
  cmd.releaseMs = releaseMs;
  return impl_->submit(cmd);
}

AudioRequestId AudioService::setDuckTriggerActive(std::string_view id, bool active) {
  if (!isInitialized()) return kInvalidAudioRequestId;
  if (!validTarget(id)) {
    impl_->reject();
    return kInvalidAudioRequestId;
  }
  AudioServiceCommand cmd;
  impl_->beginCommand(cmd, AudioCommandKind::SetDuckTriggerActive);
  copyFixed(cmd.target, id);
  cmd.boolValue = active ? 1 : 0;
  return impl_->submit(cmd);
}

AudioRequestId AudioService::clearDuckTrigger(std::string_view id) {
  if (!isInitialized()) return kInvalidAudioRequestId;
  if (!validTarget(id)) {
    impl_->reject();
    return kInvalidAudioRequestId;
  }
  AudioServiceCommand cmd;
  impl_->beginCommand(cmd, AudioCommandKind::ClearDuckTrigger);
  copyFixed(cmd.target, id);
  return impl_->submit(cmd);
}

AudioRequestId AudioService::clearAllDuckTriggers() {
  if (!isInitialized()) return kInvalidAudioRequestId;
  AudioServiceCommand cmd;
  impl_->beginCommand(cmd, AudioCommandKind::ClearAllDuckTriggers);
  return impl_->submit(cmd);
}

bool AudioService::pollResult(AudioCommandResult& out) noexcept {
  return impl_->results_.pop(out);
}

bool AudioService::pollEvent(AudioServiceEvent& out) noexcept {
  return impl_->events_.pop(out);
}

// ---------------------------------------------------------------------------
// Rendering / preloading / inspection
// ---------------------------------------------------------------------------

void AudioService::render(float* interleavedStereo, size_t frames) noexcept {
  impl_->render(interleavedStereo, frames);
}

void AudioService::renderInt16(int16_t* interleavedStereo, size_t frames) noexcept {
  if (interleavedStereo == nullptr) return;
  if (frames == 0) {
    impl_->render(nullptr, 0);
    return;
  }
  if (!isInitialized()) {
    std::fill_n(interleavedStereo, frames * static_cast<size_t>(kMixChannels),
                static_cast<int16_t>(0));
    return;
  }
  try {
    impl_->int16Scratch_.resize(frames * static_cast<size_t>(kMixChannels));
    impl_->render(impl_->int16Scratch_.data(), frames);
    convertFloatToPcm16(impl_->int16Scratch_.data(), interleavedStereo,
                        frames * static_cast<size_t>(kMixChannels));
  } catch (...) {
    impl_->renderExceptions_.fetch_add(1, std::memory_order_relaxed);
    std::fill_n(interleavedStereo, frames * static_cast<size_t>(kMixChannels),
                static_cast<int16_t>(0));
  }
}

void AudioService::renderCallback(void* user, float* interleavedStereo,
                                  size_t frames) noexcept {
  if (interleavedStereo == nullptr) return;
  if (user == nullptr) {
    if (frames > 0) {
      std::fill_n(interleavedStereo, frames * static_cast<size_t>(kMixChannels), 0.0f);
    }
    return;
  }
  static_cast<AudioService*>(user)->render(interleavedStereo, frames);
}

bool AudioService::preloadAsset(std::string_view assetId) {
  if (!isInitialized() || !impl_->provider_) return false;
  return impl_->provider_->preloadClip(std::string(assetId));
}

size_t AudioService::preloadCue(std::string_view cueOrAsset) {
  if (!isInitialized() || !impl_->provider_) return 0;
  const std::string key(cueOrAsset);
  std::vector<std::string> ids;
  if (impl_->manifest_.findCue(key) != nullptr) {
    ids = impl_->manifest_.resolveCueAssets(key);
  } else if (impl_->manifest_.findAsset(key) != nullptr) {
    ids.push_back(key);
  } else {
    const auto byName = impl_->manifest_.findAssetsByName(key);
    if (byName.size() != 1) return 0;
    ids.push_back(byName.front()->id);
  }
  size_t loaded = 0;
  for (const std::string& id : ids) {
    const CueAssetInfo* info = impl_->manifest_.findAsset(id);
    if (info == nullptr || info->category == "bgm") continue;
    if (impl_->provider_->preloadClip(id)) ++loaded;
  }
  return loaded;
}

AudioServiceStats AudioService::stats() const noexcept {
  AudioServiceStats s;
  s.initialized = impl_->initialized_.load(std::memory_order_acquire);
  s.framesRendered = impl_->framesRendered_.load(std::memory_order_relaxed);
  s.renderCalls = impl_->renderCalls_.load(std::memory_order_relaxed);
  s.commandsEnqueued = impl_->commandsEnqueued_.load(std::memory_order_relaxed);
  s.commandsApplied = impl_->commandsApplied_.load(std::memory_order_relaxed);
  s.commandsDropped = impl_->commandsDropped_.load(std::memory_order_relaxed);
  s.commandsRejected = impl_->commandsRejected_.load(std::memory_order_relaxed);
  s.playRequests = impl_->playRequests_.load(std::memory_order_relaxed);
  s.playOk = impl_->playOk_.load(std::memory_order_relaxed);
  s.playFailures = impl_->playFailures_.load(std::memory_order_relaxed);
  s.assetUnavailable = impl_->assetUnavailable_.load(std::memory_order_relaxed);
  s.resultsEnqueued = impl_->resultsEnqueued_.load(std::memory_order_relaxed);
  s.resultsDropped = impl_->resultsDropped_.load(std::memory_order_relaxed);
  s.resultsPending = impl_->results_.size();
  s.eventsEnqueued = impl_->eventsEnqueued_.load(std::memory_order_relaxed);
  s.eventsDropped = impl_->eventsDropped_.load(std::memory_order_relaxed);
  s.eventsPending = impl_->events_.size();
  s.renderExceptions = impl_->renderExceptions_.load(std::memory_order_relaxed);
  s.masterVolume = impl_->desiredMasterVolume_.load(std::memory_order_relaxed);
  s.bgmDuckFactor = impl_->bgmDuckFactor_.load(std::memory_order_relaxed);
  s.bgmGain = impl_->bgmGain_.load(std::memory_order_relaxed);
  s.sfxGain = impl_->sfxGain_.load(std::memory_order_relaxed);
  s.voiceGain = impl_->voiceGain_.load(std::memory_order_relaxed);
  s.uiGain = impl_->uiGain_.load(std::memory_order_relaxed);
  s.masterBusGain = impl_->masterBusGain_.load(std::memory_order_relaxed);
  s.activeBgm = static_cast<size_t>(impl_->activeBgm_.load(std::memory_order_relaxed));
  s.activeSe = static_cast<size_t>(impl_->activeSe_.load(std::memory_order_relaxed));
  s.activeVoice = static_cast<size_t>(impl_->activeVoice_.load(std::memory_order_relaxed));
  s.activeMixerVoices = static_cast<size_t>(
      impl_->activeMixerVoices_.load(std::memory_order_relaxed));
  return s;
}

AssetRegistryAudioProviderStats AudioService::providerStats() const noexcept {
  if (!impl_->provider_) return AssetRegistryAudioProviderStats{};
  return impl_->provider_->stats();
}

const AudioCatalog& AudioService::catalog() const noexcept { return impl_->catalog_; }
const CueManifest& AudioService::manifest() const noexcept { return impl_->manifest_; }
const AssetRegistryCueAssetProvider* AudioService::provider() const noexcept {
  return impl_->provider_.get();
}
const CueController* AudioService::controller() const noexcept {
  return impl_->controller_.get();
}
CueController* AudioService::controller() noexcept { return impl_->controller_.get(); }

} // namespace dg::audio
