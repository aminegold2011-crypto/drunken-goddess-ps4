#include "dg/audio/ps4_audio_runtime.hpp"

#include "dg/audio/cue_controller.hpp"

#include <algorithm>
#include <cmath>
#include <utility>

namespace dg::audio {

namespace {

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}

void fillSilence(float* interleavedStereo, size_t frames) noexcept {
  if (interleavedStereo != nullptr) {
    std::fill_n(interleavedStereo, frames * static_cast<size_t>(kPs4AudioOutChannels), 0.0f);
  }
}

float clampOutputGain(float gain) noexcept {
  if (!std::isfinite(gain)) {
    return 1.0f;
  }
  return std::min(std::max(gain, 0.0f), kMaxGain);
}

Ps4AudioOutConfig makeBackendConfig(const Ps4AudioRuntimeConfig& config) {
  Ps4AudioOutConfig backend = config.backend;
  // The runtime always drives the backend through its dedicated thread path.
  backend.useAudioThread = true;
#if !defined(__ORBIS__)
  backend.blockingOutput = config.hostBlockingOutput;
#else
  backend.blockingOutput = false;
#endif
  return backend;
}

} // namespace

// ---------------------------------------------------------------------------
// Negotiation
// ---------------------------------------------------------------------------

const char* ps4AudioSpecMatchName(Ps4AudioSpecMatch match) noexcept {
  switch (match) {
    case Ps4AudioSpecMatch::Exact: return "Exact";
    case Ps4AudioSpecMatch::ConversionRequired: return "ConversionRequired";
    case Ps4AudioSpecMatch::Unsupported: return "Unsupported";
  }
  return "Unsupported";
}

Ps4AudioNegotiationResult negotiatePs4AudioOutput(const AudioSpec& requested) {
  Ps4AudioNegotiationResult result;
  result.requested = requested;
  result.device = AudioSpec{kPs4AudioOutSampleRate, kPs4AudioOutChannels};

  if (requested.sampleRate == 0 || requested.channels == 0 || requested.channels > 2) {
    result.match = Ps4AudioSpecMatch::Unsupported;
    result.accepted = false;
    result.reason = "invalid audio spec (" + std::to_string(requested.sampleRate) + " Hz, " +
                    std::to_string(requested.channels) +
                    " channels); PS4 AudioOut device format is 48000 Hz stereo";
    return result;
  }

  if (requested.sampleRate == kPs4AudioOutSampleRate &&
      requested.channels == kPs4AudioOutChannels) {
    result.match = Ps4AudioSpecMatch::Exact;
    result.accepted = true;
    result.reason = "48000 Hz stereo matches the PS4 AudioOut S16 stereo device format";
    return result;
  }

  result.match = Ps4AudioSpecMatch::ConversionRequired;
  result.accepted = false;
  result.needsRateConversion = requested.sampleRate != kPs4AudioOutSampleRate;
  result.needsChannelConversion = requested.channels != kPs4AudioOutChannels;

  if (result.needsRateConversion && result.needsChannelConversion) {
    result.reason = "requested " + std::to_string(requested.sampleRate) + " Hz mono; PS4 "
                    "AudioOut requires 48000 Hz stereo (resample to 48000 Hz and upmix mono "
                    "to stereo before output)";
  } else if (result.needsRateConversion) {
    result.reason = "requested " + std::to_string(requested.sampleRate) +
                    " Hz; PS4 AudioOut requires 48000 Hz stereo (resample offline or render "
                    "the mixer at 48000 Hz)";
  } else {
    result.reason = "requested mono; PS4 AudioOut requires stereo S16 output (duplicate or "
                    "pan mono to stereo before output)";
  }
  return result;
}

// ---------------------------------------------------------------------------
// Lock-free SPSC command ring
// ---------------------------------------------------------------------------

bool Ps4AudioCommandRing::push(const Ps4AudioCommand& command) noexcept {
  const uint32_t head = head_.load(std::memory_order_relaxed);
  const uint32_t tail = tail_.load(std::memory_order_acquire);
  if (head - tail >= kCapacity) {
    return false;
  }
  slots_[head & kMask] = command;
  head_.store(head + 1u, std::memory_order_release);
  return true;
}

bool Ps4AudioCommandRing::pop(Ps4AudioCommand& out) noexcept {
  const uint32_t tail = tail_.load(std::memory_order_relaxed);
  const uint32_t head = head_.load(std::memory_order_acquire);
  if (tail == head) {
    return false;
  }
  out = slots_[tail & kMask];
  tail_.store(tail + 1u, std::memory_order_release);
  return true;
}

size_t Ps4AudioCommandRing::size() const noexcept {
  const uint32_t head = head_.load(std::memory_order_acquire);
  const uint32_t tail = tail_.load(std::memory_order_acquire);
  return static_cast<size_t>(head - tail);
}

bool Ps4AudioCommandRing::empty() const noexcept {
  return size() == 0;
}

bool Ps4AudioCommandRing::full() const noexcept {
  return size() >= kCapacity;
}

void Ps4AudioCommandRing::clear() noexcept {
  head_.store(0, std::memory_order_release);
  tail_.store(0, std::memory_order_release);
}

// ---------------------------------------------------------------------------
// Ps4AudioRuntime
// ---------------------------------------------------------------------------

Ps4AudioRuntime::Ps4AudioRuntime(Ps4AudioRuntimeConfig config)
    : config_(std::move(config)), backend_(makeBackendConfig(config_)) {
  outputGain_.store(clampOutputGain(config_.outputGain), std::memory_order_relaxed);
  muted_.store(config_.startMuted, std::memory_order_relaxed);
  paused_.store(config_.startPaused, std::memory_order_relaxed);
}

Ps4AudioRuntime::~Ps4AudioRuntime() {
  close();
}

bool Ps4AudioRuntime::openWithMixer(const AudioSpec& requested, Mixer* mixer,
                                    std::string* error) {
  return openInternal(requested, SourceKind::Mixer, mixer, nullptr, nullptr, nullptr, error);
}

bool Ps4AudioRuntime::openWithController(const AudioSpec& requested, CueController* controller,
                                         std::string* error) {
  return openInternal(requested, SourceKind::Controller, nullptr, controller, nullptr, nullptr,
                      error);
}

bool Ps4AudioRuntime::openWithCallback(const AudioSpec& requested, AudioRenderCallback callback,
                                       void* user, std::string* error) {
  return openInternal(requested, SourceKind::Callback, nullptr, nullptr, callback, user, error);
}

bool Ps4AudioRuntime::openInternal(const AudioSpec& requested, SourceKind kind, Mixer* mixer,
                                   CueController* controller, AudioRenderCallback callback,
                                   void* user, std::string* error) {
  setError(error, "");
  if (open_.load(std::memory_order_acquire)) {
    setError(error, "PS4 audio runtime is already open");
    return false;
  }
  if (!std::isfinite(config_.outputGain) || config_.outputGain < 0.0f ||
      config_.outputGain > kMaxGain) {
    setError(error, "PS4 audio runtime outputGain must be finite and in 0..4 (got " +
                        std::to_string(config_.outputGain) + ")");
    return false;
  }

  negotiation_ = negotiatePs4AudioOutput(requested);
  if (!negotiation_.accepted) {
    setError(error, "PS4 AudioOut format negotiation rejected the request: " + negotiation_.reason);
    return false;
  }

  switch (kind) {
    case SourceKind::Mixer:
      if (mixer == nullptr) {
        setError(error, "PS4 audio runtime openWithMixer requires a non-null Mixer");
        return false;
      }
      if (mixer->sampleRate() != kPs4AudioOutSampleRate) {
        setError(error, "PS4 audio runtime requires a 48000 Hz Mixer (got " +
                            std::to_string(mixer->sampleRate()) + " Hz)");
        return false;
      }
      break;
    case SourceKind::Controller:
      if (controller == nullptr) {
        setError(error, "PS4 audio runtime openWithController requires a non-null CueController");
        return false;
      }
      if (controller->sampleRate() != kPs4AudioOutSampleRate) {
        setError(error, "PS4 audio runtime requires a 48000 Hz CueController (got " +
                            std::to_string(controller->sampleRate()) + " Hz)");
        return false;
      }
      break;
    case SourceKind::Callback:
      if (callback == nullptr) {
        setError(error, "PS4 audio runtime openWithCallback requires a non-null callback");
        return false;
      }
      break;
    case SourceKind::None:
    default:
      setError(error, "PS4 audio runtime requires a render source");
      return false;
  }

  // Reset per-session runtime state.
  commands_.clear();
  callbacks_.store(0, std::memory_order_relaxed);
  pausedBlocks_.store(0, std::memory_order_relaxed);
  framesRendered_.store(0, std::memory_order_relaxed);
  commandsEnqueued_.store(0, std::memory_order_relaxed);
  commandsApplied_.store(0, std::memory_order_relaxed);
  commandsDropped_.store(0, std::memory_order_relaxed);
  commandMaxDepth_.store(0, std::memory_order_relaxed);
  pauses_.store(0, std::memory_order_relaxed);
  resumes_.store(0, std::memory_order_relaxed);
  seeks_.store(0, std::memory_order_relaxed);
  clockSeq_.store(0, std::memory_order_relaxed);
  clockBaseSeconds_.store(0.0, std::memory_order_relaxed);
  clockSeekFrame_.store(0, std::memory_order_relaxed);
  outputGain_.store(config_.outputGain, std::memory_order_relaxed);
  muted_.store(config_.startMuted, std::memory_order_relaxed);
  paused_.store(config_.startPaused, std::memory_order_relaxed);

  sourceKind_ = kind;
  mixer_ = mixer;
  controller_ = controller;
  callback_ = callback;
  callbackUser_ = user;

  std::string backendError;
  if (!backend_.open(AudioSpec{kPs4AudioOutSampleRate, kPs4AudioOutChannels},
                     &Ps4AudioRuntime::renderTrampoline, this, &backendError)) {
    setError(error, "PS4 AudioOut backend open failed: " + backendError);
    sourceKind_ = SourceKind::None;
    mixer_ = nullptr;
    controller_ = nullptr;
    callback_ = nullptr;
    callbackUser_ = nullptr;
    return false;
  }

  open_.store(true, std::memory_order_release);
  return true;
}

bool Ps4AudioRuntime::start() {
  if (!open_.load(std::memory_order_acquire)) {
    return false;
  }
  return backend_.start();
}

void Ps4AudioRuntime::stop() {
  if (!open_.load(std::memory_order_acquire)) {
    return;
  }
  backend_.stop();
}

void Ps4AudioRuntime::close() {
  if (!open_.load(std::memory_order_acquire)) {
    return;
  }
  backend_.close();
  commands_.clear();
  sourceKind_ = SourceKind::None;
  mixer_ = nullptr;
  controller_ = nullptr;
  callback_ = nullptr;
  callbackUser_ = nullptr;
  observer_.store(nullptr, std::memory_order_release);
  observerUser_ = nullptr;
  open_.store(false, std::memory_order_release);
}

bool Ps4AudioRuntime::enqueueCommand(const Ps4AudioCommand& command) noexcept {
  const uint8_t rawType = static_cast<uint8_t>(command.type);
  const bool validType = rawType >= static_cast<uint8_t>(Ps4AudioCommandType::SetBusGain) &&
                         rawType <= static_cast<uint8_t>(Ps4AudioCommandType::Seek);
  if (!validType || !open_.load(std::memory_order_acquire) ||
      (command.type == Ps4AudioCommandType::Seek && !std::isfinite(command.seconds))) {
    commandsDropped_.fetch_add(1, std::memory_order_relaxed);
    return false;
  }
  if (!commands_.push(command)) {
    commandsDropped_.fetch_add(1, std::memory_order_relaxed);
    return false;
  }
  commandsEnqueued_.fetch_add(1, std::memory_order_relaxed);
  updateMaxCommandDepth();
  return true;
}

bool Ps4AudioRuntime::seek(double mediaSeconds) noexcept {
  return enqueueCommand(makeSeekCommand(mediaSeconds));
}

bool Ps4AudioRuntime::setPaused(bool paused) noexcept {
  return enqueueCommand(paused ? makePauseCommand() : makeResumeCommand());
}

bool Ps4AudioRuntime::setOutputGain(float gain) noexcept {
  if (!std::isfinite(gain)) {
    return false;
  }
  outputGain_.store(std::min(std::max(gain, 0.0f), kMaxGain), std::memory_order_release);
  return true;
}

bool Ps4AudioRuntime::setVolume(int32_t left, int32_t right, std::string* error) {
  return backend_.setVolume(left, right, error);
}

void Ps4AudioRuntime::setClockObserver(Ps4AudioClockObserver observer, void* user) noexcept {
  if (observer == nullptr) {
    observer_.store(nullptr, std::memory_order_release);
    observerUser_ = nullptr;
    return;
  }
  observerUser_ = user;
  observer_.store(observer, std::memory_order_release);
}

void Ps4AudioRuntime::updateMaxCommandDepth() noexcept {
  const uint64_t depth = static_cast<uint64_t>(commands_.size());
  uint64_t previous = commandMaxDepth_.load(std::memory_order_relaxed);
  while (depth > previous &&
         !commandMaxDepth_.compare_exchange_weak(previous, depth, std::memory_order_relaxed)) {
  }
}

void Ps4AudioRuntime::seekClockFromAudioThread(double mediaSeconds) noexcept {
  const uint64_t frame = framesRendered_.load(std::memory_order_relaxed);
  clockSeq_.fetch_add(1u, std::memory_order_acq_rel); // odd: update in progress
  clockBaseSeconds_.store(mediaSeconds, std::memory_order_relaxed);
  clockSeekFrame_.store(frame, std::memory_order_relaxed);
  clockSeq_.fetch_add(1u, std::memory_order_release); // even: consistent again
}

void Ps4AudioRuntime::renderTrampoline(void* user, float* interleavedStereo,
                                       size_t frames) noexcept {
  if (user == nullptr) {
    fillSilence(interleavedStereo, frames);
    return;
  }
  try {
    static_cast<Ps4AudioRuntime*>(user)->renderBlock(interleavedStereo, frames);
  } catch (...) {
    fillSilence(interleavedStereo, frames);
  }
}

void Ps4AudioRuntime::renderBlock(float* interleavedStereo, size_t frames) noexcept {
  if (interleavedStereo == nullptr || frames == 0) {
    return;
  }
  // Commands execute at block start on the audio thread, before rendering.
  drainCommands();

  if (paused_.load(std::memory_order_acquire)) {
    fillSilence(interleavedStereo, frames);
    pausedBlocks_.fetch_add(1, std::memory_order_relaxed);
    return;
  }

  switch (sourceKind_) {
    case SourceKind::Mixer:
      if (mixer_ != nullptr) {
        mixer_->renderFloat(interleavedStereo, frames);
      } else {
        fillSilence(interleavedStereo, frames);
      }
      break;
    case SourceKind::Controller:
      if (controller_ != nullptr) {
        controller_->renderFloat(interleavedStereo, frames);
      } else {
        fillSilence(interleavedStereo, frames);
      }
      break;
    case SourceKind::Callback:
      if (callback_ != nullptr) {
        callback_(callbackUser_, interleavedStereo, frames);
      } else {
        fillSilence(interleavedStereo, frames);
      }
      break;
    case SourceKind::None:
    default:
      fillSilence(interleavedStereo, frames);
      break;
  }

  const float gain = outputGain_.load(std::memory_order_relaxed);
  const bool muted = muted_.load(std::memory_order_acquire);
  if (muted || gain == 0.0f) {
    fillSilence(interleavedStereo, frames);
  } else if (gain != 1.0f) {
    const size_t samples = frames * static_cast<size_t>(kPs4AudioOutChannels);
    for (size_t i = 0; i < samples; ++i) {
      interleavedStereo[i] = clampSample(interleavedStereo[i] * gain);
    }
  }

  callbacks_.fetch_add(1, std::memory_order_relaxed);
  framesRendered_.fetch_add(static_cast<uint64_t>(frames), std::memory_order_relaxed);

  const Ps4AudioClockObserver observer = observer_.load(std::memory_order_acquire);
  if (observer != nullptr) {
    observer(observerUser_, kPs4AudioOutSampleRate, static_cast<uint64_t>(frames));
  }
}

void Ps4AudioRuntime::drainCommands() noexcept {
  Ps4AudioCommand command;
  while (commands_.pop(command)) {
    executeCommand(command);
    commandsApplied_.fetch_add(1, std::memory_order_relaxed);
  }
}

void Ps4AudioRuntime::executeCommand(const Ps4AudioCommand& command) noexcept {
  switch (command.type) {
    case Ps4AudioCommandType::SetBusGain:
      if (controller_ != nullptr) {
        controller_->setBusGain(command.bus, command.value);
      } else if (mixer_ != nullptr) {
        mixer_->setBusVolume(command.bus, command.value);
      }
      break;
    case Ps4AudioCommandType::SetBusMuted: {
      const bool muted = command.value != 0.0f;
      if (controller_ != nullptr) {
        controller_->setBusMuted(command.bus, muted);
      } else if (mixer_ != nullptr) {
        mixer_->setBusMuted(command.bus, muted);
      }
      break;
    }
    case Ps4AudioCommandType::StopAllVoices:
      if (controller_ != nullptr) {
        controller_->stopAllBgm();
        controller_->stopAllSe();
        controller_->stopAllVoices();
      } else if (mixer_ != nullptr) {
        mixer_->stopAllVoices();
      }
      break;
    case Ps4AudioCommandType::Pause:
      paused_.store(true, std::memory_order_release);
      pauses_.fetch_add(1, std::memory_order_relaxed);
      break;
    case Ps4AudioCommandType::Resume:
      paused_.store(false, std::memory_order_release);
      resumes_.fetch_add(1, std::memory_order_relaxed);
      break;
    case Ps4AudioCommandType::Seek:
      if (std::isfinite(command.seconds)) {
        seekClockFromAudioThread(command.seconds);
        seeks_.fetch_add(1, std::memory_order_relaxed);
      }
      break;
    case Ps4AudioCommandType::None:
    default:
      break;
  }
}

Ps4AudioClockState Ps4AudioRuntime::clockState() const noexcept {
  Ps4AudioClockState state;
  state.running = backend_.isRunning();
  state.playing = state.running && !paused_.load(std::memory_order_acquire);
  state.sampleRate = kPs4AudioOutSampleRate;
  state.submittedFrames = backend_.framesSubmitted();

  // Seqlock snapshot: base/seek/frame must all come from the same instant so
  // mediaTime never mixes a new seek base with an old frame anchor.
  double baseSeconds = 0.0;
  uint64_t seekFrame = 0;
  uint64_t mediaFrames = 0;
  bool consistent = false;
  for (int attempt = 0; attempt < 64; ++attempt) {
    const uint32_t seq1 = clockSeq_.load(std::memory_order_acquire);
    if ((seq1 & 1u) != 0u) {
      continue;
    }
    baseSeconds = clockBaseSeconds_.load(std::memory_order_relaxed);
    seekFrame = clockSeekFrame_.load(std::memory_order_relaxed);
    mediaFrames = framesRendered_.load(std::memory_order_relaxed);
    const uint32_t seq2 = clockSeq_.load(std::memory_order_acquire);
    if (seq1 == seq2 && (seq2 & 1u) == 0u) {
      consistent = true;
      break;
    }
  }
  if (!consistent) {
    baseSeconds = clockBaseSeconds_.load(std::memory_order_relaxed);
    seekFrame = clockSeekFrame_.load(std::memory_order_relaxed);
    mediaFrames = framesRendered_.load(std::memory_order_acquire);
  }
  state.mediaFrames = mediaFrames;
  state.baseSeconds = baseSeconds;
  if (mediaFrames >= seekFrame) {
    state.mediaTimeSeconds =
        baseSeconds + static_cast<double>(mediaFrames - seekFrame) /
                          static_cast<double>(kPs4AudioOutSampleRate);
  } else {
    state.mediaTimeSeconds = baseSeconds;
  }
#if !defined(__ORBIS__)
  state.underrunEvents = backend_.fakeDevice().underrunEvents();
#endif
  return state;
}

Ps4AudioTelemetry Ps4AudioRuntime::telemetry() const noexcept {
  Ps4AudioTelemetry out;
  const AudioBackendStatus backendStatus = backend_.status();
  out.open = backendStatus.open;
  out.running = backendStatus.open && backendStatus.running;
  out.paused = paused_.load(std::memory_order_acquire);
  out.muted = muted_.load(std::memory_order_acquire);
  out.clockPlaying = out.running && !out.paused;
  out.sampleRate = kPs4AudioOutSampleRate;
  out.channels = kPs4AudioOutChannels;
  out.blockFrames = backend_.blockFrames();
  out.deviceHandle = backend_.deviceHandle();
  out.lastDeviceError = backend_.lastDeviceError();
  out.hardwareVolumeLeft = backend_.volumeLeft();
  out.hardwareVolumeRight = backend_.volumeRight();
  out.outputGain = outputGain_.load(std::memory_order_acquire);

  out.callbacks = callbacks_.load(std::memory_order_relaxed);
  out.blocksRendered = out.callbacks;
  out.pausedBlocks = pausedBlocks_.load(std::memory_order_relaxed);
  out.framesRendered = framesRendered_.load(std::memory_order_relaxed);
  out.framesSubmitted = backend_.framesSubmitted();
  out.blocksSubmitted =
      out.blockFrames > 0 ? out.framesSubmitted / static_cast<uint64_t>(out.blockFrames) : 0;
  out.deviceErrors = backendStatus.errors;

#if !defined(__ORBIS__)
  const FakePs4AudioOutDevice& fake = backend_.fakeDevice();
  out.underrunEvents = fake.underrunEvents();
  out.underrunFrames = fake.underrunFrames();
  out.overrunEvents = fake.overrunEvents();
  out.overrunFrames = fake.overrunFrames();
  out.drainCalls = fake.drainCalls();
  out.drainedFrames = fake.drainedFrames();
#endif

  out.commandsEnqueued = commandsEnqueued_.load(std::memory_order_relaxed);
  out.commandsApplied = commandsApplied_.load(std::memory_order_relaxed);
  out.commandsDropped = commandsDropped_.load(std::memory_order_relaxed);
  out.commandMaxDepth = commandMaxDepth_.load(std::memory_order_relaxed);
  out.commandsPending = static_cast<uint64_t>(commands_.size());
  out.pauses = pauses_.load(std::memory_order_relaxed);
  out.resumes = resumes_.load(std::memory_order_relaxed);
  out.seeks = seeks_.load(std::memory_order_relaxed);

  const Ps4AudioClockState clock = clockState();
  out.clockMediaFrames = clock.mediaFrames;
  out.mediaTimeSeconds = clock.mediaTimeSeconds;
  return out;
}

} // namespace dg::audio
