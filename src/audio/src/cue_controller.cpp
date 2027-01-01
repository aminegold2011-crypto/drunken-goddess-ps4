#include "dg/audio/cue_controller.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <string>
#include <utility>

namespace dg::audio {

namespace {

constexpr uint64_t kDefaultCueSeed = 0x5EED1234C0FFEE01ULL;

float clampVolume(float value) noexcept {
  if (!(value > 0.0f)) {
    return 0.0f;
  }
  return value > kMaxGain ? kMaxGain : value;
}

float clampPan(float value) noexcept {
  if (!(value == value)) {
    return 0.0f;
  }
  if (value < -1.0f) {
    return -1.0f;
  }
  if (value > 1.0f) {
    return 1.0f;
  }
  return value;
}

float clampDuckGain(float value) noexcept {
  if (!(value == value)) {
    return 1.0f;
  }
  if (value < 0.0f) {
    return 0.0f;
  }
  if (value > 1.0f) {
    return 1.0f;
  }
  return value;
}

float sanitizeMs(float ms) noexcept {
  if (!(ms > 0.0f)) {
    return 0.0f;
  }
  return ms;
}

std::string lowerAscii(std::string_view text) {
  std::string out;
  out.reserve(text.size());
  for (const char c : text) {
    out.push_back(static_cast<char>(std::tolower(static_cast<unsigned char>(c))));
  }
  return out;
}

bool parseBusName(std::string_view name, BusId& out) {
  const std::string lower = lowerAscii(name);
  if (lower == "master") {
    out = BusId::Master;
    return true;
  }
  if (lower == "bgm" || lower == "music") {
    out = BusId::BGM;
    return true;
  }
  if (lower == "sfx" || lower == "se" || lower == "sound_effects") {
    out = BusId::SFX;
    return true;
  }
  if (lower == "voice" || lower == "vo") {
    out = BusId::Voice;
    return true;
  }
  if (lower == "ui") {
    out = BusId::UI;
    return true;
  }
  return false;
}

// Auto loop decision: an SC "once" SoundCue (SC_bgm010_Once / SC_bgm210_Once)
// never loops; otherwise the asset's manifest defaultLoop applies (BGM tracks
// and *_Loop SE loops loop; one-shot SE/Voice/ME do not).
bool resolveLoop(const CueAssetInfo& asset, const CueDefinition* cue, LoopMode mode) noexcept {
  switch (mode) {
    case LoopMode::ForceLoop:
      return true;
    case LoopMode::Once:
      return false;
    case LoopMode::Auto:
      break;
  }
  if (cue != nullptr && cue->isSoundCue() && cue->mode == "once") {
    return false;
  }
  return asset.defaultLoop;
}

} // namespace

// ---------------------------------------------------------------------------
// Name helpers
// ---------------------------------------------------------------------------

const char* cueStatusName(CueStatus status) noexcept {
  switch (status) {
    case CueStatus::Ok:
      return "Ok";
    case CueStatus::InvalidArgument:
      return "InvalidArgument";
    case CueStatus::ManifestNotLoaded:
      return "ManifestNotLoaded";
    case CueStatus::CueNotFound:
      return "CueNotFound";
    case CueStatus::AssetAmbiguous:
      return "AssetAmbiguous";
    case CueStatus::AssetUnavailable:
      return "AssetUnavailable";
    case CueStatus::NotPlayable:
      return "NotPlayable";
    case CueStatus::WrongCategory:
      return "WrongCategory";
    case CueStatus::PoolFull:
      return "PoolFull";
    case CueStatus::PerCueLimit:
      return "PerCueLimit";
    case CueStatus::VoiceBusy:
      return "VoiceBusy";
    case CueStatus::MixerRejected:
      return "MixerRejected";
  }
  return "Unknown";
}

const char* bgmSlotName(BgmSlot slot) noexcept {
  switch (slot) {
    case BgmSlot::A:
      return "A";
    case BgmSlot::B:
      return "B";
    case BgmSlot::Auto:
      return "Auto";
  }
  return "Unknown";
}

const char* bgmSlotStateName(BgmSlotState state) noexcept {
  switch (state) {
    case BgmSlotState::Idle:
      return "Idle";
    case BgmSlotState::FadingIn:
      return "FadingIn";
    case BgmSlotState::Playing:
      return "Playing";
    case BgmSlotState::FadingOut:
      return "FadingOut";
    case BgmSlotState::Paused:
      return "Paused";
  }
  return "Unknown";
}

const char* cueEventTypeName(CueEventType type) noexcept {
  switch (type) {
    case CueEventType::BgmStarted:
      return "BgmStarted";
    case CueEventType::BgmFinished:
      return "BgmFinished";
    case CueEventType::BgmStopped:
      return "BgmStopped";
    case CueEventType::SeStarted:
      return "SeStarted";
    case CueEventType::SeFinished:
      return "SeFinished";
    case CueEventType::SeStopped:
      return "SeStopped";
    case CueEventType::SeStolen:
      return "SeStolen";
    case CueEventType::VoiceStarted:
      return "VoiceStarted";
    case CueEventType::VoiceQueued:
      return "VoiceQueued";
    case CueEventType::VoiceFinished:
      return "VoiceFinished";
    case CueEventType::VoiceStopped:
      return "VoiceStopped";
    case CueEventType::VoiceRejected:
      return "VoiceRejected";
  }
  return "Unknown";
}

// ---------------------------------------------------------------------------
// MemoryCueAssetProvider
// ---------------------------------------------------------------------------

void MemoryCueAssetProvider::putClip(const std::string& assetId,
                                     std::shared_ptr<const AudioClip> clip) {
  if (clip) {
    clips_[assetId] = std::move(clip);
  } else {
    clips_.erase(assetId);
  }
}

void MemoryCueAssetProvider::putStreamClip(const std::string& assetId,
                                           std::shared_ptr<const AudioClip> clip,
                                           size_t maxFramesPerRead) {
  if (!clip) {
    streamClips_.erase(assetId);
    streamClipMaxRead_.erase(assetId);
    return;
  }
  streamClips_[assetId] = std::move(clip);
  streamClipMaxRead_[assetId] = maxFramesPerRead;
}

void MemoryCueAssetProvider::putStreamFactory(
    const std::string& assetId,
    std::function<std::shared_ptr<AudioStream>()> factory) {
  if (factory) {
    streamFactories_[assetId] = std::move(factory);
  } else {
    streamFactories_.erase(assetId);
  }
}

std::shared_ptr<const AudioClip> MemoryCueAssetProvider::loadClip(const std::string& assetId) {
  ++clipLoadCounts_[assetId];
  ++totalClipLoads_;
  const auto it = clips_.find(assetId);
  return it == clips_.end() ? nullptr : it->second;
}

std::shared_ptr<AudioStream> MemoryCueAssetProvider::openStream(const std::string& assetId) {
  ++streamOpenCounts_[assetId];
  ++totalStreamOpens_;
  const auto factory = streamFactories_.find(assetId);
  if (factory != streamFactories_.end()) {
    return factory->second ? factory->second() : nullptr;
  }
  const auto clip = streamClips_.find(assetId);
  if (clip == streamClips_.end() || !clip->second) {
    return nullptr;
  }
  size_t maxRead = 0;
  const auto maxIt = streamClipMaxRead_.find(assetId);
  if (maxIt != streamClipMaxRead_.end()) {
    maxRead = maxIt->second;
  }
  return std::make_shared<MemoryAudioStream>(clip->second, maxRead);
}

size_t MemoryCueAssetProvider::clipLoads(const std::string& assetId) const {
  const auto it = clipLoadCounts_.find(assetId);
  return it == clipLoadCounts_.end() ? 0 : it->second;
}

size_t MemoryCueAssetProvider::streamOpens(const std::string& assetId) const {
  const auto it = streamOpenCounts_.find(assetId);
  return it == streamOpenCounts_.end() ? 0 : it->second;
}

void MemoryCueAssetProvider::clear() {
  clips_.clear();
  streamClips_.clear();
  streamClipMaxRead_.clear();
  streamFactories_.clear();
  clipLoadCounts_.clear();
  streamOpenCounts_.clear();
  totalClipLoads_ = 0;
  totalStreamOpens_ = 0;
}

// ---------------------------------------------------------------------------
// FadeState
// ---------------------------------------------------------------------------

void CueController::FadeState::reset(float value) noexcept {
  start = value;
  target = value;
  applied = value;
  elapsed = 0;
  duration = 0;
  animating = false;
}

void CueController::FadeState::begin(float from, float to, uint64_t frames) noexcept {
  start = from;
  target = to;
  applied = from;
  elapsed = 0;
  if (frames == 0 || from == to) {
    duration = 0;
    applied = to;
    animating = false;
    return;
  }
  duration = frames;
  animating = true;
}

void CueController::FadeState::advance(uint64_t frames, bool frozen) noexcept {
  if (!animating || frozen || frames == 0) {
    return;
  }
  if (frames >= duration - elapsed) {
    elapsed = duration;
    applied = target;
    animating = false;
    return;
  }
  elapsed += frames;
  applied = evaluate();
}

float CueController::FadeState::evaluate() const noexcept {
  if (duration == 0 || elapsed >= duration) {
    return target;
  }
  const float t = static_cast<float>(elapsed) / static_cast<float>(duration);
  return start + (target - start) * t;
}

// ---------------------------------------------------------------------------
// CueController lifecycle
// ---------------------------------------------------------------------------

CueController::CueController() = default;

CueController::CueController(const CueManifest& manifest, CueAssetProvider* provider) {
  init(manifest, provider);
}

CueController::~CueController() = default;

bool CueController::init(const CueManifest& manifest, CueAssetProvider* provider,
                         std::string* error) {
  (void)error;
  manifest_ = manifest;
  provider_ = provider;
  loaded_ = false;
  mixer_.reset();
  resetState();

  const MixConfig& mix = manifest_.mix();
  sampleRate_ = mix.sampleRate > 0 ? mix.sampleRate : kMixSampleRate;
  quantumFrames_ = mix.fadeQuantumFrames > 0 ? mix.fadeQuantumFrames : 64;
  voiceSlots_ = mix.voiceSlots == 0 ? 1 : std::min<uint32_t>(mix.voiceSlots, 2);

  const size_t maxPool = mix.sePoolMaxSize > 0 ? static_cast<size_t>(mix.sePoolMaxSize) : 24;
  const size_t requestedPool =
      mix.sePoolSize > 0 ? static_cast<size_t>(mix.sePoolSize) : std::min<size_t>(16, maxPool);
  sePoolCapacity_ = std::max<size_t>(1, std::min(requestedPool, maxPool));
  sePoolMaxPerCue_ = std::max<size_t>(1, static_cast<size_t>(mix.sePoolMaxPerCue));

  for (size_t b = 0; b < kBusCount; ++b) {
    busGain_[b] = 1.0f;
    busMuted_[b] = false;
  }
  for (const auto& entry : mix.busGains) {
    BusId bus = BusId::Master;
    if (parseBusName(entry.first, bus)) {
      busGain_[busIndex(bus)] = clampVolume(entry.second);
    }
  }
  for (auto& env : duckEnvelopes_) {
    env = DuckEnvelope{};
  }

  // Manifest ducking rules. Rules with trigger "voice_active" are automatic;
  // everything else is a manual trigger (created inactive).
  for (const DuckRuleConfig& rule : mix.ducking) {
    BusId target = BusId::BGM;
    if (!parseBusName(rule.target, target)) {
      continue;
    }
    DuckTrigger trigger;
    trigger.id = rule.id.empty() ? rule.trigger : rule.id;
    if (trigger.id.empty()) {
      continue;
    }
    trigger.trigger = rule.trigger;
    trigger.target = target;
    trigger.gain = clampDuckGain(rule.gain);
    trigger.ruleGain = trigger.gain;
    trigger.priority = rule.priority;
    trigger.attackFrames = msToFrames(sanitizeMs(rule.attackMs));
    trigger.releaseFrames = msToFrames(sanitizeMs(rule.releaseMs));
    trigger.active = false;
    trigger.automatic = (rule.trigger == "voice_active");
    bool replaced = false;
    for (DuckTrigger& existing : duckTriggers_) {
      if (existing.id == trigger.id) {
        existing = std::move(trigger);
        replaced = true;
        break;
      }
    }
    if (!replaced) {
      duckTriggers_.push_back(std::move(trigger));
    }
  }

  const size_t maxVoices = std::max<size_t>(64, maxPool + 8);
  mixer_ = std::make_unique<Mixer>(sampleRate_, maxVoices);
  for (size_t b = 0; b < kBusCount; ++b) {
    applyBusGain(static_cast<BusId>(b));
  }
  loaded_ = true;
  return true;
}

void CueController::resetState() {
  for (auto& slot : bgmSlots_) {
    slot = BgmSlotData{};
  }
  seVoices_.clear();
  voicePrimary_ = VoiceData{};
  voiceQueued_.reset();
  for (auto& env : duckEnvelopes_) {
    env = DuckEnvelope{};
  }
  duckTriggers_.clear();
  frameClock_ = 0;
  playbackIdCounter_ = 0;
  sequenceCounter_ = 0;
  rngState_ = kDefaultCueSeed;
  lastVariantByCue_.clear();
  events_.clear();
  stats_ = CueControllerStats{};
  renderScratch_.clear();
}

void CueController::setRandomSeed(uint64_t seed) noexcept {
  rngState_ = seed;
}

const CueDefinition* CueController::findCue(std::string_view name) const noexcept {
  return manifest_.findCue(name);
}

std::vector<std::string> CueController::resolveCue(std::string_view name) const {
  return manifest_.resolveCueAssets(name);
}

uint64_t CueController::msToFrames(float ms) const noexcept {
  const double safeMs = static_cast<double>(sanitizeMs(ms));
  if (safeMs <= 0.0) {
    return 0;
  }
  const double frames = safeMs * static_cast<double>(sampleRate_) / 1000.0;
  if (frames >= static_cast<double>(std::numeric_limits<uint64_t>::max() / 4)) {
    return std::numeric_limits<uint64_t>::max() / 4;
  }
  return static_cast<uint64_t>(std::llround(frames));
}

uint64_t CueController::nextRandom() noexcept {
  // SplitMix64: tiny, portable, deterministic across compilers/platforms.
  uint64_t z = (rngState_ += 0x9E3779B97F4A7C15ULL);
  z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
  z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
  return z ^ (z >> 31);
}

// ---------------------------------------------------------------------------
// Target resolution
// ---------------------------------------------------------------------------

size_t CueController::chooseVariant(const CueDefinition& cue, const PlayOptions& options,
                                    PlayResult& result) {
  (void)options;
  (void)result;
  const size_t count = cue.variants.size();
  if (count <= 1) {
    return 0;
  }
  const auto lastIt = lastVariantByCue_.find(cue.name);
  size_t index = 0;
  if (lastIt != lastVariantByCue_.end() && lastIt->second < count) {
    // Pick uniformly among the count-1 variants that are not the previous one.
    const uint64_t pick = nextRandom() % static_cast<uint64_t>(count - 1);
    index = static_cast<size_t>(pick);
    if (index >= lastIt->second) {
      ++index;
    }
  } else {
    index = static_cast<size_t>(nextRandom() % static_cast<uint64_t>(count));
  }
  lastVariantByCue_[cue.name] = index;
  ++stats_.randomSelections;
  return index;
}

CueStatus CueController::resolveTarget(std::string_view nameOrAsset, const PlayOptions& options,
                                       ResolvedTarget& out, PlayResult& result) {
  if (!loaded_) {
    return CueStatus::ManifestNotLoaded;
  }
  if (nameOrAsset.empty()) {
    return CueStatus::InvalidArgument;
  }
  const std::string key(nameOrAsset);

  // 1. Cue names (SC_* SoundCues and CS_* EventScript mappings) win over asset names.
  if (const CueDefinition* cue = manifest_.findCue(key)) {
    result.resolvedCueName = cue->name;
    if (!cue->isSoundCue()) {
      // CS_* EventScript packages map to many unrelated audio refs triggered by
      // script logic; resolveCue()/findCue() expose the mapping, but the package
      // itself is not a single playable sound.
      return CueStatus::NotPlayable;
    }
    if (cue->variants.empty()) {
      return CueStatus::CueNotFound;
    }
    size_t index = 0;
    if (options.variantIndex.has_value()) {
      index = *options.variantIndex;
      if (index >= cue->variants.size()) {
        return CueStatus::InvalidArgument;
      }
    } else if (cue->variants.size() > 1) {
      index = chooseVariant(*cue, options, result);
    }
    const CueAssetInfo* asset = manifest_.findAsset(cue->variants[index]);
    if (asset == nullptr) {
      return CueStatus::CueNotFound;
    }
    out.asset = asset;
    out.cue = cue;
    out.variantIndex = index;
    result.variantIndex = index;
    result.resolvedAssetId = asset->id;
    return CueStatus::Ok;
  }

  // 2. SoundClass / sound_mix control assets are analysis-only, not playable.
  if (manifest_.controls().find(key) != manifest_.controls().end()) {
    return CueStatus::NotPlayable;
  }

  // 3. Exact asset ID ("bgm/bgm010", "se/PutGlass", "voice/EVE_000_000", ...).
  if (const CueAssetInfo* asset = manifest_.findAsset(key)) {
    out.asset = asset;
    out.cue = nullptr;
    out.variantIndex = 0;
    result.variantIndex = 0;
    result.resolvedAssetId = asset->id;
    return CueStatus::Ok;
  }

  // 4. Unique bare asset name ("bgm010", "PutGlass", ...). Colliding names
  // (e.g. BATTLE_TRICK_PUKEYKISS_*) require the category-qualified ID.
  const std::vector<const CueAssetInfo*> matches = manifest_.findAssetsByName(key);
  if (matches.size() == 1) {
    const CueAssetInfo* asset = matches.front();
    out.asset = asset;
    out.cue = nullptr;
    out.variantIndex = 0;
    result.variantIndex = 0;
    result.resolvedAssetId = asset->id;
    return CueStatus::Ok;
  }
  if (matches.size() > 1) {
    return CueStatus::AssetAmbiguous;
  }
  return CueStatus::CueNotFound;
}

// ---------------------------------------------------------------------------
// BGM
// ---------------------------------------------------------------------------

void CueController::stopBgmTrackImmediate(BgmTrack& track, BgmSlot slot, bool emitStopped) {
  if (track.voice != kInvalidVoiceHandle && mixer_) {
    mixer_->stopVoice(track.voice);
  }
  const uint64_t id = track.playbackId;
  const std::string assetId = track.assetId;
  const std::string cueName = track.cueName;
  track = BgmTrack{};
  if (emitStopped) {
    ++stats_.bgmStopped;
    pushEvent(CueEventType::BgmStopped, id, slot, assetId, cueName);
  }
}

PlayResult CueController::playBgmResolved(const ResolvedTarget& target, const PlayOptions& options) {
  PlayResult result;
  result.resolvedAssetId = target.asset->id;
  if (target.cue != nullptr) {
    result.resolvedCueName = target.cue->name;
  }
  result.variantIndex = target.variantIndex;

  if (target.asset->category != "bgm") {
    result.status = CueStatus::WrongCategory;
    return result;
  }
  if (provider_ == nullptr) {
    result.status = CueStatus::AssetUnavailable;
    ++stats_.missingAssets;
    return result;
  }
  std::shared_ptr<AudioStream> stream = provider_->openStream(target.asset->id);
  if (!stream) {
    result.status = CueStatus::AssetUnavailable;
    ++stats_.missingAssets;
    return result;
  }

  const bool loop = resolveLoop(*target.asset, target.cue, options.loop);
  const float volume = clampVolume(options.volume);
  const float pan = clampPan(options.pan);

  // Slot selection: explicit A/B, or Auto: first slot with no current track,
  // otherwise the slot holding the oldest current track (A/B alternation).
  size_t slotIndex = 0;
  BgmSlot chosen = BgmSlot::A;
  if (options.slot == BgmSlot::A || options.slot == BgmSlot::B) {
    slotIndex = options.slot == BgmSlot::B ? 1 : 0;
    chosen = options.slot;
  } else if (!bgmSlots_[0].current.active()) {
    slotIndex = 0;
    chosen = BgmSlot::A;
  } else if (!bgmSlots_[1].current.active()) {
    slotIndex = 1;
    chosen = BgmSlot::B;
  } else {
    slotIndex = bgmSlots_[0].current.sequence <= bgmSlots_[1].current.sequence ? 0 : 1;
    chosen = slotIndex == 0 ? BgmSlot::A : BgmSlot::B;
  }

  VoiceParams params;
  params.bus = BusId::BGM;
  params.volume = volume;
  params.pan = pan;
  params.loop = loop;
  const VoiceHandle handle = mixer_->addStreaming(std::move(stream), params);
  if (handle == kInvalidVoiceHandle) {
    result.status = CueStatus::MixerRejected;
    return result;
  }

  const uint64_t fadeInFrames =
      options.fadeInMs >= 0.0f
          ? msToFrames(sanitizeMs(options.fadeInMs))
          : msToFrames(sanitizeMs(manifest_.mix().bgmFadeInMs));

  BgmTrack track;
  track.playbackId = nextPlaybackId();
  track.sequence = nextSequence();
  track.assetId = target.asset->id;
  track.cueName = target.cue != nullptr ? target.cue->name : std::string();
  track.voice = handle;
  track.volume = volume;
  track.pan = pan;
  track.once = !loop;
  track.stopping = false;
  track.paused = false;
  if (fadeInFrames > 0) {
    track.fade.begin(0.0f, 1.0f, fadeInFrames);
  } else {
    track.fade.reset(1.0f);
  }
  mixer_->setVoiceVolume(handle, clampVolume(volume * track.fade.applied));

  const uint64_t fadeOutFrames =
      options.fadeOutMs >= 0.0f ? msToFrames(sanitizeMs(options.fadeOutMs))
                               : msToFrames(sanitizeMs(manifest_.mix().bgmCrossfadeMs));
  BgmSlotData& slotData = bgmSlots_[slotIndex];
  // Any stale outgoing track in this slot is cut before installing the new one.
  if (slotData.outgoing.active()) {
    stopBgmTrackImmediate(slotData.outgoing, chosen, true);
  }
  if (slotData.current.active()) {
    if (options.crossfade && !slotData.current.stopping && fadeOutFrames > 0) {
      BgmTrack old = std::move(slotData.current);
      slotData.current = BgmTrack{};
      old.paused = false;
      old.stopping = false;
      old.fade.begin(old.fade.applied, 0.0f, fadeOutFrames);
      slotData.outgoing = std::move(old);
    } else {
      stopBgmTrackImmediate(slotData.current, chosen, true);
    }
  }
  // The previous BGM normally lives in the other A/B slot. Fade it out there
  // as that slot's outgoing track so only the newly started current track is
  // audible after the crossfade (only one slot reports a current track).
  BgmSlotData& otherData = bgmSlots_[slotIndex == 0 ? 1 : 0];
  if (otherData.current.active()) {
    const BgmSlot otherSlot = slotIndex == 0 ? BgmSlot::B : BgmSlot::A;
    if (!otherData.current.stopping) {
      if (options.crossfade && fadeOutFrames > 0) {
        if (otherData.outgoing.active()) {
          stopBgmTrackImmediate(otherData.outgoing, otherSlot, true);
        }
        BgmTrack old = std::move(otherData.current);
        otherData.current = BgmTrack{};
        old.paused = false;
        old.stopping = false;
        old.fade.begin(old.fade.applied, 0.0f, fadeOutFrames);
        otherData.outgoing = std::move(old);
      } else {
        stopBgmTrackImmediate(otherData.current, otherSlot, true);
      }
    }
    // A track already stopping keeps its in-progress stop fade.
  }
  slotData.current = std::move(track);

  result.status = CueStatus::Ok;
  result.playbackId = slotData.current.playbackId;
  result.mixerVoice = handle;
  result.slot = chosen;
  ++stats_.bgmStarted;
  pushEvent(CueEventType::BgmStarted, slotData.current.playbackId, chosen,
            slotData.current.assetId, slotData.current.cueName);
  return result;
}

bool CueController::stopBgm(BgmSlot slot, float fadeOutMs) {
  if (!loaded_ || (slot != BgmSlot::A && slot != BgmSlot::B)) {
    return false;
  }
  BgmSlotData& slotData = bgmSlots_[slot == BgmSlot::B ? 1 : 0];
  if (!slotData.current.active() || slotData.current.stopping) {
    return false;
  }
  const uint64_t frames =
      fadeOutMs >= 0.0f ? msToFrames(sanitizeMs(fadeOutMs))
                        : msToFrames(sanitizeMs(manifest_.mix().bgmCrossfadeMs));
  if (frames == 0) {
    stopBgmTrackImmediate(slotData.current, slot, true);
    return true;
  }
  slotData.current.paused = false;
  slotData.current.stopping = true;
  slotData.current.fade.begin(slotData.current.fade.applied, 0.0f, frames);
  return true;
}

void CueController::stopAllBgm(float fadeOutMs) {
  if (!loaded_) {
    return;
  }
  stopBgm(BgmSlot::A, fadeOutMs);
  stopBgm(BgmSlot::B, fadeOutMs);
  const uint64_t frames =
      fadeOutMs >= 0.0f ? msToFrames(sanitizeMs(fadeOutMs))
                        : msToFrames(sanitizeMs(manifest_.mix().bgmCrossfadeMs));
  if (frames == 0) {
    for (size_t si = 0; si < bgmSlots_.size(); ++si) {
      if (bgmSlots_[si].outgoing.active()) {
        stopBgmTrackImmediate(bgmSlots_[si].outgoing, si == 0 ? BgmSlot::A : BgmSlot::B, true);
      }
    }
  }
}

bool CueController::setBgmPaused(BgmSlot slot, bool paused) {
  if (!loaded_ || (slot != BgmSlot::A && slot != BgmSlot::B)) {
    return false;
  }
  BgmSlotData& slotData = bgmSlots_[slot == BgmSlot::B ? 1 : 0];
  if (!slotData.current.active() || slotData.current.stopping) {
    return false;
  }
  slotData.current.paused = paused;
  mixer_->setVoiceVolume(
      slotData.current.voice,
      paused ? 0.0f : clampVolume(slotData.current.volume * slotData.current.fade.applied));
  return true;
}

BgmSlotStatus CueController::bgmStatus(BgmSlot slot) const noexcept {
  BgmSlotStatus status;
  if (slot != BgmSlot::A && slot != BgmSlot::B) {
    return status;
  }
  const BgmSlotData& slotData = bgmSlots_[slot == BgmSlot::B ? 1 : 0];
  status.hasOutgoing = slotData.outgoing.active();
  if (!slotData.current.active()) {
    return status;
  }
  const BgmTrack& track = slotData.current;
  status.playbackId = track.playbackId;
  status.assetId = track.assetId;
  status.cueName = track.cueName;
  status.once = track.once;
  status.paused = track.paused;
  if (track.paused) {
    status.state = BgmSlotState::Paused;
  } else if (track.stopping) {
    status.state = BgmSlotState::FadingOut;
  } else if (track.fade.animating && track.fade.target > track.fade.start) {
    status.state = BgmSlotState::FadingIn;
  } else if (track.fade.animating && track.fade.target < track.fade.start) {
    status.state = BgmSlotState::FadingOut;
  } else {
    status.state = BgmSlotState::Playing;
  }
  status.currentGain = track.paused ? 0.0f : track.fade.applied;
  return status;
}

size_t CueController::activeBgmCount() const noexcept {
  size_t count = 0;
  for (const BgmSlotData& slotData : bgmSlots_) {
    if (slotData.current.active()) {
      ++count;
    }
  }
  return count;
}

// ---------------------------------------------------------------------------
// SE pool
// ---------------------------------------------------------------------------

PlayResult CueController::playSeResolved(const ResolvedTarget& target, const PlayOptions& options) {
  PlayResult result;
  result.resolvedAssetId = target.asset->id;
  if (target.cue != nullptr) {
    result.resolvedCueName = target.cue->name;
  }
  result.variantIndex = target.variantIndex;

  const std::string& category = target.asset->category;
  if (category != "se" && category != "me") {
    result.status = CueStatus::WrongCategory;
    return result;
  }
  if (provider_ == nullptr) {
    result.status = CueStatus::AssetUnavailable;
    ++stats_.missingAssets;
    return result;
  }
  std::shared_ptr<const AudioClip> clip = provider_->loadClip(target.asset->id);
  if (!clip || clip->frameCount() == 0) {
    result.status = CueStatus::AssetUnavailable;
    ++stats_.missingAssets;
    return result;
  }

  const int priority = options.priority >= 0 ? options.priority : target.asset->priorityScore;
  // Per-cue concurrency is keyed by the SC SoundCue name when invoked through a
  // cue (so variant groups share one limit) or by the asset ID otherwise.
  const std::string cueKey = target.cue != nullptr ? target.cue->name : target.asset->id;
  size_t sameCue = 0;
  for (const SeVoiceData& voice : seVoices_) {
    if (voice.cueKey == cueKey) {
      ++sameCue;
    }
  }
  if (sameCue >= sePoolMaxPerCue_) {
    ++stats_.perCueRejects;
    result.status = CueStatus::PerCueLimit;
    return result;
  }

  if (seVoices_.size() >= sePoolCapacity_) {
    // Steal rule (c10 5.3): lowest priority first, oldest (lowest sequence)
    // among equal priorities. An incoming voice that loses to the victim is
    // rejected instead of stealing.
    size_t victimIndex = seVoices_.size();
    for (size_t i = 0; i < seVoices_.size(); ++i) {
      const SeVoiceData& candidate = seVoices_[i];
      if (victimIndex == seVoices_.size()) {
        victimIndex = i;
        continue;
      }
      const SeVoiceData& current = seVoices_[victimIndex];
      if (candidate.priority < current.priority ||
          (candidate.priority == current.priority && candidate.sequence < current.sequence)) {
        victimIndex = i;
      }
    }
    if (victimIndex == seVoices_.size() || seVoices_[victimIndex].priority > priority) {
      ++stats_.poolFullRejects;
      result.status = CueStatus::PoolFull;
      return result;
    }
    SeVoiceData victim = std::move(seVoices_[victimIndex]);
    seVoices_.erase(seVoices_.begin() + static_cast<std::ptrdiff_t>(victimIndex));
    if (victim.voice != kInvalidVoiceHandle) {
      mixer_->stopVoice(victim.voice);
    }
    ++stats_.seStolen;
    pushEvent(CueEventType::SeStolen, victim.playbackId, BgmSlot::Auto, victim.assetId,
              victim.cueName);
  }

  const float volume = clampVolume(options.volume);
  const float pan = clampPan(options.pan);
  const bool loop = resolveLoop(*target.asset, target.cue, options.loop);
  VoiceParams params;
  params.bus = BusId::SFX;
  params.volume = volume;
  params.pan = pan;
  params.loop = loop;
  const VoiceHandle handle = mixer_->addOneShot(clip, params);
  if (handle == kInvalidVoiceHandle) {
    result.status = CueStatus::MixerRejected;
    return result;
  }

  SeVoiceData voice;
  voice.playbackId = nextPlaybackId();
  voice.sequence = nextSequence();
  voice.startedFrame = frameClock_;
  voice.assetId = target.asset->id;
  voice.cueName = target.cue != nullptr ? target.cue->name : std::string();
  voice.cueKey = cueKey;
  voice.voice = handle;
  voice.priority = priority;
  voice.volume = volume;
  voice.pan = pan;
  voice.loop = loop;
  voice.stopping = false;
  const float fadeInMs = options.fadeInMs >= 0.0f ? sanitizeMs(options.fadeInMs) : 0.0f;
  if (fadeInMs > 0.0f) {
    voice.fade.begin(0.0f, 1.0f, msToFrames(fadeInMs));
    mixer_->setVoiceVolume(handle, clampVolume(volume * voice.fade.applied));
  } else {
    voice.fade.reset(1.0f);
  }

  result.status = CueStatus::Ok;
  result.playbackId = voice.playbackId;
  result.mixerVoice = handle;
  seVoices_.push_back(std::move(voice));
  ++stats_.seStarted;
  pushEvent(CueEventType::SeStarted, result.playbackId, BgmSlot::Auto, target.asset->id,
            target.cue != nullptr ? target.cue->name : std::string());
  return result;
}

bool CueController::stopSe(uint64_t playbackId, float fadeOutMs) {
  if (!loaded_) {
    return false;
  }
  for (size_t i = 0; i < seVoices_.size(); ++i) {
    SeVoiceData& voice = seVoices_[i];
    if (voice.playbackId != playbackId) {
      continue;
    }
    if (voice.stopping) {
      return false;
    }
    const uint64_t frames = fadeOutMs > 0.0f ? msToFrames(sanitizeMs(fadeOutMs)) : 0;
    if (frames == 0) {
      if (voice.voice != kInvalidVoiceHandle) {
        mixer_->stopVoice(voice.voice);
      }
      SeVoiceData dead = std::move(voice);
      seVoices_.erase(seVoices_.begin() + static_cast<std::ptrdiff_t>(i));
      ++stats_.seStopped;
      pushEvent(CueEventType::SeStopped, dead.playbackId, BgmSlot::Auto, dead.assetId,
                dead.cueName);
      return true;
    }
    voice.stopping = true;
    voice.fade.begin(voice.fade.applied, 0.0f, frames);
    return true;
  }
  return false;
}

void CueController::stopAllSe() {
  if (!loaded_) {
    return;
  }
  for (SeVoiceData& voice : seVoices_) {
    if (voice.voice != kInvalidVoiceHandle) {
      mixer_->stopVoice(voice.voice);
    }
    ++stats_.seStopped;
    pushEvent(CueEventType::SeStopped, voice.playbackId, BgmSlot::Auto, voice.assetId,
              voice.cueName);
  }
  seVoices_.clear();
}

size_t CueController::activeSeCount() const noexcept {
  return seVoices_.size();
}

bool CueController::configureSePool(size_t capacity, size_t maxPerCue) {
  if (!loaded_) {
    return false;
  }
  const size_t configuredMax =
      manifest_.mix().sePoolMaxSize > 0 ? static_cast<size_t>(manifest_.mix().sePoolMaxSize) : 24;
  const size_t mixerCap = mixer_->maxVoices() > 8 ? mixer_->maxVoices() - 8 : 1;
  const size_t limit = std::min(configuredMax, mixerCap);
  if (capacity == 0 || capacity > limit || maxPerCue == 0) {
    return false;
  }
  sePoolCapacity_ = capacity;
  sePoolMaxPerCue_ = maxPerCue;
  return true;
}

// ---------------------------------------------------------------------------
// Voice lines
// ---------------------------------------------------------------------------

bool CueController::startVoicePrimary(VoiceData data, PlayResult* result) {
  VoiceParams params;
  params.bus = BusId::Voice;
  params.volume = clampVolume(data.volume * data.fade.applied);
  params.pan = data.pan;
  params.loop = data.loop;
  const VoiceHandle handle = mixer_->addOneShot(data.clip, params);
  if (handle == kInvalidVoiceHandle) {
    ++stats_.voiceRejected;
    pushEvent(CueEventType::VoiceRejected, data.playbackId, BgmSlot::Auto, data.assetId,
              data.cueName);
    return false;
  }
  data.active = true;
  data.voice = handle;
  data.startedFrame = frameClock_;
  voicePrimary_ = std::move(data);
  if (result != nullptr) {
    result->playbackId = voicePrimary_.playbackId;
    result->mixerVoice = handle;
    result->resolvedAssetId = voicePrimary_.assetId;
    result->resolvedCueName = voicePrimary_.cueName;
  }
  ++stats_.voiceStarted;
  pushEvent(CueEventType::VoiceStarted, voicePrimary_.playbackId, BgmSlot::Auto,
            voicePrimary_.assetId, voicePrimary_.cueName);
  return true;
}

void CueController::promoteQueuedVoice() {
  if (!voiceQueued_.has_value()) {
    return;
  }
  VoiceData data = std::move(*voiceQueued_);
  voiceQueued_.reset();
  data.active = false;
  data.voice = kInvalidVoiceHandle;
  data.stopping = false;
  startVoicePrimary(std::move(data), nullptr);
}

PlayResult CueController::playVoiceResolved(const ResolvedTarget& target,
                                            const PlayOptions& options) {
  PlayResult result;
  result.resolvedAssetId = target.asset->id;
  if (target.cue != nullptr) {
    result.resolvedCueName = target.cue->name;
  }
  result.variantIndex = target.variantIndex;

  if (target.asset->category != "voice") {
    result.status = CueStatus::WrongCategory;
    return result;
  }
  if (provider_ == nullptr) {
    result.status = CueStatus::AssetUnavailable;
    ++stats_.missingAssets;
    return result;
  }
  std::shared_ptr<const AudioClip> clip = provider_->loadClip(target.asset->id);
  if (!clip || clip->frameCount() == 0) {
    result.status = CueStatus::AssetUnavailable;
    ++stats_.missingAssets;
    return result;
  }

  VoiceData data;
  data.assetId = target.asset->id;
  data.cueName = target.cue != nullptr ? target.cue->name : std::string();
  data.clip = std::move(clip);
  data.priority = options.priority >= 0 ? options.priority : target.asset->priorityScore;
  data.volume = clampVolume(options.volume);
  data.pan = clampPan(options.pan);
  data.duckGain = options.duckGain > 0.0f ? options.duckGain : 0.0f;
  data.loop = resolveLoop(*target.asset, target.cue, options.loop);
  data.stopping = false;
  const float fadeInMs = options.fadeInMs >= 0.0f ? sanitizeMs(options.fadeInMs) : 0.0f;
  if (fadeInMs > 0.0f) {
    data.fade.begin(0.0f, 1.0f, msToFrames(fadeInMs));
  } else {
    data.fade.reset(1.0f);
  }

  if (!voicePrimary_.active) {
    data.playbackId = nextPlaybackId();
    data.sequence = nextSequence();
    data.startedFrame = frameClock_;
    if (!startVoicePrimary(std::move(data), &result)) {
      result.status = CueStatus::MixerRejected;
      result.variantIndex = target.variantIndex;
      return result;
    }
    result.status = CueStatus::Ok;
    result.variantIndex = target.variantIndex;
    return result;
  }

  if (voiceSlots_ >= 2 && !voiceQueued_.has_value()) {
    data.playbackId = nextPlaybackId();
    data.sequence = nextSequence();
    voiceQueued_ = std::move(data);
    const uint64_t id = voiceQueued_->playbackId;
    const std::string assetId = voiceQueued_->assetId;
    const std::string cueName = voiceQueued_->cueName;
    result.status = CueStatus::Ok;
    result.playbackId = id;
    result.mixerVoice = kInvalidVoiceHandle;
    ++stats_.voiceQueued;
    pushEvent(CueEventType::VoiceQueued, id, BgmSlot::Auto, assetId, cueName);
    return result;
  }

  ++stats_.voiceRejected;
  pushEvent(CueEventType::VoiceRejected, 0, BgmSlot::Auto, target.asset->id,
            target.cue != nullptr ? target.cue->name : std::string());
  result.status = CueStatus::VoiceBusy;
  return result;
}

bool CueController::stopVoice(uint64_t playbackId, float fadeOutMs) {
  if (!loaded_) {
    return false;
  }
  if (voicePrimary_.active && voicePrimary_.playbackId == playbackId) {
    if (voicePrimary_.stopping) {
      return false;
    }
    const uint64_t frames = fadeOutMs > 0.0f ? msToFrames(sanitizeMs(fadeOutMs)) : 0;
    if (frames == 0) {
      if (voicePrimary_.voice != kInvalidVoiceHandle) {
        mixer_->stopVoice(voicePrimary_.voice);
      }
      const uint64_t id = voicePrimary_.playbackId;
      const std::string assetId = voicePrimary_.assetId;
      const std::string cueName = voicePrimary_.cueName;
      voicePrimary_ = VoiceData{};
      ++stats_.voiceStopped;
      pushEvent(CueEventType::VoiceStopped, id, BgmSlot::Auto, assetId, cueName);
      promoteQueuedVoice();
      return true;
    }
    voicePrimary_.stopping = true;
    voicePrimary_.fade.begin(voicePrimary_.fade.applied, 0.0f, frames);
    return true;
  }
  if (voiceQueued_.has_value() && voiceQueued_->playbackId == playbackId) {
    const uint64_t id = voiceQueued_->playbackId;
    const std::string assetId = voiceQueued_->assetId;
    const std::string cueName = voiceQueued_->cueName;
    voiceQueued_.reset();
    ++stats_.voiceStopped;
    pushEvent(CueEventType::VoiceStopped, id, BgmSlot::Auto, assetId, cueName);
    return true;
  }
  return false;
}

void CueController::stopAllVoices() {
  if (!loaded_) {
    return;
  }
  if (voiceQueued_.has_value()) {
    const uint64_t id = voiceQueued_->playbackId;
    const std::string assetId = voiceQueued_->assetId;
    const std::string cueName = voiceQueued_->cueName;
    voiceQueued_.reset();
    ++stats_.voiceStopped;
    pushEvent(CueEventType::VoiceStopped, id, BgmSlot::Auto, assetId, cueName);
  }
  if (voicePrimary_.active) {
    if (voicePrimary_.voice != kInvalidVoiceHandle) {
      mixer_->stopVoice(voicePrimary_.voice);
    }
    const uint64_t id = voicePrimary_.playbackId;
    const std::string assetId = voicePrimary_.assetId;
    const std::string cueName = voicePrimary_.cueName;
    voicePrimary_ = VoiceData{};
    ++stats_.voiceStopped;
    pushEvent(CueEventType::VoiceStopped, id, BgmSlot::Auto, assetId, cueName);
  }
}

size_t CueController::activeVoiceCount() const noexcept {
  size_t count = 0;
  if (voicePrimary_.active) {
    ++count;
  }
  if (voiceQueued_.has_value()) {
    ++count;
  }
  return count;
}

// ---------------------------------------------------------------------------
// Entry points
// ---------------------------------------------------------------------------

PlayResult CueController::playAsset(std::string_view cueOrAsset, const PlayOptions& options) {
  PlayResult result;
  if (!loaded_) {
    result.status = CueStatus::ManifestNotLoaded;
    return result;
  }
  ResolvedTarget target;
  const CueStatus status = resolveTarget(cueOrAsset, options, target, result);
  if (status != CueStatus::Ok) {
    result.status = status;
    return result;
  }
  if (target.asset->category == "bgm") {
    return playBgmResolved(target, options);
  }
  if (target.asset->category == "se" || target.asset->category == "me") {
    return playSeResolved(target, options);
  }
  if (target.asset->category == "voice") {
    return playVoiceResolved(target, options);
  }
  result.status = CueStatus::WrongCategory;
  return result;
}

PlayResult CueController::playCue(std::string_view cueName, const PlayOptions& options) {
  return playAsset(cueName, options);
}

PlayResult CueController::playBgm(std::string_view cueOrAsset, const PlayOptions& options) {
  PlayResult result;
  if (!loaded_) {
    result.status = CueStatus::ManifestNotLoaded;
    return result;
  }
  ResolvedTarget target;
  const CueStatus status = resolveTarget(cueOrAsset, options, target, result);
  if (status != CueStatus::Ok) {
    result.status = status;
    return result;
  }
  if (target.asset->category != "bgm") {
    result.status = CueStatus::WrongCategory;
    return result;
  }
  return playBgmResolved(target, options);
}

PlayResult CueController::playSe(std::string_view cueOrAsset, const PlayOptions& options) {
  PlayResult result;
  if (!loaded_) {
    result.status = CueStatus::ManifestNotLoaded;
    return result;
  }
  ResolvedTarget target;
  const CueStatus status = resolveTarget(cueOrAsset, options, target, result);
  if (status != CueStatus::Ok) {
    result.status = status;
    return result;
  }
  if (target.asset->category != "se" && target.asset->category != "me") {
    result.status = CueStatus::WrongCategory;
    return result;
  }
  return playSeResolved(target, options);
}

PlayResult CueController::playVoice(std::string_view cueOrAsset, const PlayOptions& options) {
  PlayResult result;
  if (!loaded_) {
    result.status = CueStatus::ManifestNotLoaded;
    return result;
  }
  ResolvedTarget target;
  const CueStatus status = resolveTarget(cueOrAsset, options, target, result);
  if (status != CueStatus::Ok) {
    result.status = status;
    return result;
  }
  if (target.asset->category != "voice") {
    result.status = CueStatus::WrongCategory;
    return result;
  }
  return playVoiceResolved(target, options);
}

// ---------------------------------------------------------------------------
// Mixing configuration / ducking
// ---------------------------------------------------------------------------

void CueController::setBusGain(BusId bus, float linearGain) {
  if (!isValidBus(bus)) {
    return;
  }
  busGain_[busIndex(bus)] = clampVolume(linearGain);
  if (loaded_) {
    applyBusGain(bus);
  }
}

void CueController::setBusMuted(BusId bus, bool muted) {
  if (!isValidBus(bus)) {
    return;
  }
  busMuted_[busIndex(bus)] = muted;
  if (mixer_) {
    mixer_->setBusMuted(bus, muted);
  }
}

bool CueController::busMuted(BusId bus) const noexcept {
  if (!isValidBus(bus)) {
    return true;
  }
  return busMuted_[busIndex(bus)];
}

float CueController::baseBusGain(BusId bus) const noexcept {
  if (!isValidBus(bus)) {
    return 0.0f;
  }
  return busGain_[busIndex(bus)];
}

float CueController::busGain(BusId bus) const noexcept {
  if (!isValidBus(bus)) {
    return 0.0f;
  }
  const size_t index = busIndex(bus);
  return clampVolume(busGain_[index] * duckEnvelopes_[index].applied);
}

void CueController::applyBusGain(BusId bus) {
  if (!mixer_ || !isValidBus(bus)) {
    return;
  }
  const size_t index = busIndex(bus);
  mixer_->setBusVolume(bus, clampVolume(busGain_[index] * duckEnvelopes_[index].applied));
}

float CueController::duckFactor() const noexcept {
  return duckFactor(BusId::BGM);
}

float CueController::duckFactor(BusId bus) const noexcept {
  if (!isValidBus(bus)) {
    return 1.0f;
  }
  return duckEnvelopes_[busIndex(bus)].applied;
}

CueController::DuckTrigger* CueController::findDuckTrigger(std::string_view id) noexcept {
  for (DuckTrigger& trigger : duckTriggers_) {
    if (trigger.id == id) {
      return &trigger;
    }
  }
  return nullptr;
}

const CueController::DuckTrigger* CueController::findDuckTrigger(std::string_view id) const noexcept {
  for (const DuckTrigger& trigger : duckTriggers_) {
    if (trigger.id == id) {
      return &trigger;
    }
  }
  return nullptr;
}

bool CueController::setDuckTrigger(const std::string& id, BusId targetBus, float gain,
                                   int priority, float attackMs, float releaseMs) {
  if (!loaded_ || id.empty() || !isValidBus(targetBus)) {
    return false;
  }
  const uint64_t attackFrames = msToFrames(sanitizeMs(attackMs));
  const uint64_t releaseFrames = msToFrames(sanitizeMs(releaseMs));
  if (DuckTrigger* existing = findDuckTrigger(id)) {
    existing->target = targetBus;
    existing->gain = clampDuckGain(gain);
    existing->ruleGain = existing->gain;
    existing->priority = priority;
    existing->attackFrames = attackFrames;
    existing->releaseFrames = releaseFrames;
    return true;
  }
  DuckTrigger trigger;
  trigger.id = id;
  trigger.trigger = "manual";
  trigger.target = targetBus;
  trigger.gain = clampDuckGain(gain);
  trigger.ruleGain = trigger.gain;
  trigger.priority = priority;
  trigger.attackFrames = attackFrames;
  trigger.releaseFrames = releaseFrames;
  trigger.active = false;
  trigger.automatic = false;
  duckTriggers_.push_back(std::move(trigger));
  return true;
}

bool CueController::setDuckTriggerActive(const std::string& id, bool active) {
  if (!loaded_) {
    return false;
  }
  DuckTrigger* trigger = findDuckTrigger(id);
  if (trigger == nullptr || trigger->automatic) {
    return false;
  }
  trigger->active = active;
  return true;
}

bool CueController::isDuckTriggerActive(std::string_view id) const noexcept {
  const DuckTrigger* trigger = findDuckTrigger(id);
  return trigger != nullptr && trigger->active;
}

bool CueController::hasDuckTrigger(std::string_view id) const noexcept {
  return findDuckTrigger(id) != nullptr;
}

bool CueController::clearDuckTrigger(std::string_view id) {
  if (!loaded_) {
    return false;
  }
  for (size_t i = 0; i < duckTriggers_.size(); ++i) {
    if (duckTriggers_[i].id == id) {
      duckTriggers_.erase(duckTriggers_.begin() + static_cast<std::ptrdiff_t>(i));
      return true;
    }
  }
  return false;
}

void CueController::clearAllDuckTriggers() {
  duckTriggers_.clear();
}

// ---------------------------------------------------------------------------
// Boundary processing and rendering
// ---------------------------------------------------------------------------

void CueController::pushEvent(CueEventType type, uint64_t playbackId, BgmSlot slot,
                              const std::string& assetId, const std::string& cueName) {
  CueEvent event;
  event.type = type;
  event.playbackId = playbackId;
  event.frame = frameClock_;
  event.slot = slot;
  event.assetId = assetId;
  event.cueName = cueName;
  events_.push_back(std::move(event));
}

std::vector<CueEvent> CueController::takeEvents() {
  std::vector<CueEvent> out;
  out.swap(events_);
  return out;
}

void CueController::setVoiceVolumeIfActive(VoiceHandle handle, float volume) {
  if (mixer_ && handle != kInvalidVoiceHandle) {
    mixer_->setVoiceVolume(handle, clampVolume(volume));
  }
}

void CueController::applyEnvelopes() {
  if (!mixer_) {
    return;
  }
  for (size_t b = 0; b < kBusCount; ++b) {
    applyBusGain(static_cast<BusId>(b));
  }
  for (BgmSlotData& slotData : bgmSlots_) {
    BgmTrack* tracks[2] = {&slotData.current, &slotData.outgoing};
    for (BgmTrack* track : tracks) {
      if (track->voice == kInvalidVoiceHandle) {
        continue;
      }
      const float gain = track->paused ? 0.0f : track->volume * track->fade.applied;
      setVoiceVolumeIfActive(track->voice, gain);
    }
  }
  for (const SeVoiceData& voice : seVoices_) {
    if (voice.voice != kInvalidVoiceHandle) {
      setVoiceVolumeIfActive(voice.voice, voice.volume * voice.fade.applied);
    }
  }
  if (voicePrimary_.active) {
    setVoiceVolumeIfActive(voicePrimary_.voice, voicePrimary_.volume * voicePrimary_.fade.applied);
  }
}

void CueController::pollFinished() {
  // BGM tracks: current (natural once/loop-broken end or finished stop fade) and outgoing.
  for (size_t si = 0; si < bgmSlots_.size(); ++si) {
    const BgmSlot slot = si == 0 ? BgmSlot::A : BgmSlot::B;
    BgmSlotData& slotData = bgmSlots_[si];
    if (slotData.outgoing.active() && !mixer_->isVoiceActive(slotData.outgoing.voice)) {
      stopBgmTrackImmediate(slotData.outgoing, slot, true);
    }
    if (slotData.current.active() && !mixer_->isVoiceActive(slotData.current.voice)) {
      const bool wasStopping = slotData.current.stopping;
      const uint64_t id = slotData.current.playbackId;
      const std::string assetId = slotData.current.assetId;
      const std::string cueName = slotData.current.cueName;
      slotData.current = BgmTrack{};
      if (wasStopping) {
        ++stats_.bgmStopped;
        pushEvent(CueEventType::BgmStopped, id, slot, assetId, cueName);
      } else {
        ++stats_.bgmFinished;
        pushEvent(CueEventType::BgmFinished, id, slot, assetId, cueName);
      }
    }
  }

  // SE voices that ended naturally (non-looping clip played to its end).
  for (size_t i = 0; i < seVoices_.size();) {
    SeVoiceData& voice = seVoices_[i];
    if (voice.voice != kInvalidVoiceHandle && mixer_->isVoiceActive(voice.voice)) {
      ++i;
      continue;
    }
    const bool wasStopping = voice.stopping;
    const uint64_t id = voice.playbackId;
    const std::string assetId = voice.assetId;
    const std::string cueName = voice.cueName;
    seVoices_.erase(seVoices_.begin() + static_cast<std::ptrdiff_t>(i));
    if (wasStopping) {
      ++stats_.seStopped;
      pushEvent(CueEventType::SeStopped, id, BgmSlot::Auto, assetId, cueName);
    } else {
      ++stats_.seFinished;
      pushEvent(CueEventType::SeFinished, id, BgmSlot::Auto, assetId, cueName);
    }
  }

  // Primary voice line ended naturally.
  if (voicePrimary_.active && voicePrimary_.voice != kInvalidVoiceHandle &&
      !mixer_->isVoiceActive(voicePrimary_.voice)) {
    const bool wasStopping = voicePrimary_.stopping;
    const uint64_t id = voicePrimary_.playbackId;
    const std::string assetId = voicePrimary_.assetId;
    const std::string cueName = voicePrimary_.cueName;
    voicePrimary_ = VoiceData{};
    if (wasStopping) {
      ++stats_.voiceStopped;
      pushEvent(CueEventType::VoiceStopped, id, BgmSlot::Auto, assetId, cueName);
    } else {
      ++stats_.voiceFinished;
      pushEvent(CueEventType::VoiceFinished, id, BgmSlot::Auto, assetId, cueName);
    }
    promoteQueuedVoice();
  }
}

void CueController::advanceFades(uint64_t frames) {
  for (BgmSlotData& slotData : bgmSlots_) {
    if (slotData.current.active()) {
      slotData.current.fade.advance(frames, slotData.current.paused);
    }
    if (slotData.outgoing.active()) {
      slotData.outgoing.fade.advance(frames, false);
    }
  }
  for (SeVoiceData& voice : seVoices_) {
    if (voice.voice != kInvalidVoiceHandle) {
      voice.fade.advance(frames, false);
    }
  }
  if (voicePrimary_.active) {
    voicePrimary_.fade.advance(frames, false);
  }
}

void CueController::finalizeCompletedFades() {
  for (size_t si = 0; si < bgmSlots_.size(); ++si) {
    const BgmSlot slot = si == 0 ? BgmSlot::A : BgmSlot::B;
    BgmSlotData& slotData = bgmSlots_[si];
    if (slotData.outgoing.active() && !slotData.outgoing.fade.animating &&
        slotData.outgoing.fade.applied <= 0.0f) {
      stopBgmTrackImmediate(slotData.outgoing, slot, true);
    }
    if (slotData.current.active() && slotData.current.stopping &&
        !slotData.current.fade.animating && slotData.current.fade.applied <= 0.0f) {
      stopBgmTrackImmediate(slotData.current, slot, true);
    }
  }

  for (size_t i = 0; i < seVoices_.size();) {
    SeVoiceData& voice = seVoices_[i];
    if (voice.stopping && !voice.fade.animating && voice.fade.applied <= 0.0f) {
      if (voice.voice != kInvalidVoiceHandle) {
        mixer_->stopVoice(voice.voice);
      }
      SeVoiceData dead = std::move(voice);
      seVoices_.erase(seVoices_.begin() + static_cast<std::ptrdiff_t>(i));
      ++stats_.seStopped;
      pushEvent(CueEventType::SeStopped, dead.playbackId, BgmSlot::Auto, dead.assetId,
                dead.cueName);
      continue;
    }
    ++i;
  }

  if (voicePrimary_.active && voicePrimary_.stopping && !voicePrimary_.fade.animating &&
      voicePrimary_.fade.applied <= 0.0f) {
    if (voicePrimary_.voice != kInvalidVoiceHandle) {
      mixer_->stopVoice(voicePrimary_.voice);
    }
    const uint64_t id = voicePrimary_.playbackId;
    const std::string assetId = voicePrimary_.assetId;
    const std::string cueName = voicePrimary_.cueName;
    voicePrimary_ = VoiceData{};
    ++stats_.voiceStopped;
    pushEvent(CueEventType::VoiceStopped, id, BgmSlot::Auto, assetId, cueName);
    promoteQueuedVoice();
  }
}

void CueController::updateDuckStates() {
  for (DuckTrigger& trigger : duckTriggers_) {
    if (trigger.automatic && trigger.trigger == "voice_active") {
      trigger.active = voicePrimary_.active;
    }
  }
}

void CueController::advanceDuckEnvelopes(uint64_t frames) {
  for (size_t b = 0; b < kBusCount; ++b) {
    const BusId bus = static_cast<BusId>(b);
    const DuckTrigger* chosen = nullptr;
    float chosenGain = 1.0f;
    for (const DuckTrigger& trigger : duckTriggers_) {
      if (!trigger.active || trigger.target != bus) {
        continue;
      }
      float gain = trigger.gain;
      // Per-cue override (c10 5.3 "Configurable per cue"): a primary voice line
      // may strengthen/weaken the automatic voice_active duck through PlayOptions.
      if (trigger.automatic && trigger.trigger == "voice_active" && voicePrimary_.active &&
          voicePrimary_.duckGain > 0.0f) {
        gain = clampDuckGain(voicePrimary_.duckGain);
      }
      if (chosen == nullptr || gain < chosenGain ||
          (gain == chosenGain &&
           (trigger.priority > chosen->priority ||
            (trigger.priority == chosen->priority && trigger.id < chosen->id)))) {
        chosen = &trigger;
        chosenGain = gain;
      }
    }

    DuckEnvelope& env = duckEnvelopes_[b];
    if (chosen != nullptr) {
      env.attackFrames = chosen->attackFrames;
      env.releaseFrames = chosen->releaseFrames;
    }
    const float desired = chosen != nullptr ? chosenGain : 1.0f;

    if (desired != env.target || (!env.animating && env.applied != desired)) {
      const float from = env.applied;
      env.start = from;
      env.target = desired;
      uint64_t duration = 0;
      if (chosen != nullptr) {
        duration = desired < from ? env.attackFrames : env.releaseFrames;
      } else {
        duration = env.releaseFrames;
      }
      env.elapsed = 0;
      env.duration = duration;
      if (duration == 0 || from == desired) {
        env.applied = desired;
        env.animating = false;
        env.duration = 0;
      } else {
        env.animating = true;
      }
    }

    if (env.animating) {
      if (frames >= env.duration - env.elapsed) {
        env.elapsed = env.duration;
        env.applied = env.target;
        env.animating = false;
      } else {
        env.elapsed += frames;
        const float t = static_cast<float>(env.elapsed) / static_cast<float>(env.duration);
        env.applied = env.start + (env.target - env.start) * t;
      }
    } else {
      env.applied = env.target;
    }
  }
}

void CueController::processBoundary() {
  pollFinished();
  advanceFades(quantumFrames_);
  finalizeCompletedFades();
  updateDuckStates();
  advanceDuckEnvelopes(quantumFrames_);
  applyEnvelopes();
}

void CueController::renderFloat(float* interleavedStereo, size_t frames) {
  if (interleavedStereo == nullptr || frames == 0) {
    return;
  }
  if (!loaded_ || !mixer_) {
    std::fill(interleavedStereo, interleavedStereo + frames * kMixChannels, 0.0f);
    return;
  }
  size_t done = 0;
  while (done < frames) {
    if (frameClock_ % quantumFrames_ == 0) {
      processBoundary();
    }
    const uint64_t offset = frameClock_ % quantumFrames_;
    const size_t toBoundary = static_cast<size_t>(quantumFrames_ - offset);
    const size_t chunk = std::min(frames - done, toBoundary);
    mixer_->renderFloat(interleavedStereo + done * kMixChannels, chunk);
    frameClock_ += chunk;
    done += chunk;
    stats_.framesRendered += chunk;
  }
}

void CueController::renderInt16(int16_t* interleavedStereo, size_t frames) {
  if (interleavedStereo == nullptr || frames == 0) {
    return;
  }
  renderScratch_.resize(frames * kMixChannels);
  renderFloat(renderScratch_.data(), frames);
  convertFloatToPcm16(renderScratch_.data(), interleavedStereo, frames * kMixChannels);
}

void CueController::renderCallback(void* user, float* interleavedStereo, size_t frames) {
  if (interleavedStereo == nullptr || frames == 0) {
    return;
  }
  if (user == nullptr) {
    std::fill(interleavedStereo, interleavedStereo + frames * kMixChannels, 0.0f);
    return;
  }
  try {
    static_cast<CueController*>(user)->renderFloat(interleavedStereo, frames);
  } catch (...) {
    std::fill(interleavedStereo, interleavedStereo + frames * kMixChannels, 0.0f);
  }
}

} // namespace dg::audio
