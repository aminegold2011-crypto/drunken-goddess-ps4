#include "dg/audio/ps4_audio_out_backend.hpp"

#include <iomanip>
#include <sstream>
#include <utility>

#if defined(__ORBIS__)
#include <orbis/AudioOut.h>
#include <orbis/UserService.h>
#endif

namespace dg::audio {

#if defined(__ORBIS__)
// Compile-time proof that the constants exposed in our header match the real
// OpenOrbis v0.5.4 headers used by the PS4 build.
static_assert(ORBIS_AUDIO_OUT_PORT_TYPE_MAIN == kPs4AudioOutPortTypeMain,
              "OpenOrbis MAIN port constant changed");
static_assert(ORBIS_AUDIO_OUT_PARAM_FORMAT_S16_STEREO == kPs4AudioOutFormatS16Stereo,
              "OpenOrbis S16 stereo format constant changed");
static_assert(ORBIS_USER_SERVICE_USER_ID_SYSTEM == kPs4AudioOutUserIdSystem,
              "OpenOrbis system user id changed");
#endif

namespace {

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}

bool isValidBlockFrames(size_t frames) noexcept {
  return frames >= kPs4AudioOutMinBlockFrames && frames <= kPs4AudioOutMaxBlockFrames &&
         (frames % kPs4AudioOutBlockStepFrames) == 0;
}

bool isValidVolume(int32_t volume) noexcept {
  return volume >= 0 && volume <= kPs4AudioOutVolume0Db;
}

std::string describeDeviceError(const char* call, int32_t rc) {
  std::ostringstream out;
  out << call << " failed: " << ps4AudioOutErrorName(rc) << " (0x" << std::uppercase
      << std::hex << std::setw(8) << std::setfill('0') << static_cast<uint32_t>(rc) << ")";
  return out.str();
}

} // namespace

const char* ps4AudioOutErrorName(int32_t error) noexcept {
  switch (error) {
    case kPs4AudioOutErrorNotOpened: return "NOT_OPENED";
    case kPs4AudioOutErrorBusy: return "BUSY";
    case kPs4AudioOutErrorInvalidPort: return "INVALID_PORT";
    case kPs4AudioOutErrorInvalidPointer: return "INVALID_POINTER";
    case kPs4AudioOutErrorPortFull: return "PORT_FULL";
    case kPs4AudioOutErrorInvalidSize: return "INVALID_SIZE";
    case kPs4AudioOutErrorInvalidFormat: return "INVALID_FORMAT";
    case kPs4AudioOutErrorInvalidSampleFreq: return "INVALID_SAMPLE_FREQ";
    case kPs4AudioOutErrorInvalidVolume: return "INVALID_VOLUME";
    case kPs4AudioOutErrorInvalidPortType: return "INVALID_PORT_TYPE";
    case kPs4AudioOutErrorInvalidConfType: return "INVALID_CONF_TYPE";
    case kPs4AudioOutErrorOutOfMemory: return "OUT_OF_MEMORY";
    case kPs4AudioOutErrorAlreadyInit: return "ALREADY_INIT";
    case kPs4AudioOutErrorNotInit: return "NOT_INIT";
    case kPs4AudioOutErrorMemory: return "MEMORY";
    case kPs4AudioOutErrorSystemResource: return "SYSTEM_RESOURCE";
    case kPs4AudioOutErrorTransEvent: return "TRANS_EVENT";
    case kPs4AudioOutErrorInvalidFlag: return "INVALID_FLAG";
    case kPs4AudioOutErrorInvalidMixLevel: return "INVALID_MIXLEVEL";
    case kPs4AudioOutErrorInvalidArg: return "INVALID_ARG";
    case kPs4AudioOutErrorInvalidParam: return "INVALID_PARAM";
    default: return "UNKNOWN";
  }
}

Ps4AudioOutBackend::Ps4AudioOutBackend(Ps4AudioOutConfig config)
    : config_(std::move(config)), blockFrames_(config_.blockFrames)
#if !defined(__ORBIS__)
      ,
      fakeDevice_(config_.deviceQueueBlocks == 0 ? 1 : config_.deviceQueueBlocks,
                  config_.blockingOutput)
#endif
{
}

Ps4AudioOutBackend::~Ps4AudioOutBackend() {
  close();
}

AudioBackendInfo Ps4AudioOutBackend::info() const {
  AudioBackendInfo result;
  result.name = "ps4-audioout";
  result.kind = BackendKind::RealtimeDevice;
  result.spec = AudioSpec{kPs4AudioOutSampleRate, kPs4AudioOutChannels};
  result.preferredBlockFrames = config_.blockFrames;
  result.outputFormat = SampleFormat::Int16;
  result.realtime = true;
  return result;
}

int32_t Ps4AudioOutBackend::platformInitSystem() {
#if defined(__ORBIS__)
  // sceAudioOutInit is process-global and has no matching Term in the OpenOrbis
  // header. Call it once per process; accept ALREADY_INIT in case another
  // subsystem initialized AudioOut first (0x8026000E is third-party evidence,
  // hardware double-init behavior unverified).
  static std::atomic<bool> s_audioOutInitialized{false};
  if (s_audioOutInitialized.load(std::memory_order_acquire)) {
    return 0;
  }
  // OpenOrbis samples/audio-wav calls sceUserServiceInitialize(NULL) first and
  // ignores its return value; do the same before AudioOut init.
  (void)sceUserServiceInitialize(nullptr);
  const int32_t rc = sceAudioOutInit();
  if (rc == 0 || rc == kPs4AudioOutErrorAlreadyInit) {
    s_audioOutInitialized.store(true, std::memory_order_release);
    return 0;
  }
  return rc;
#else
  if (systemInitialized_) {
    return 0;
  }
  const int32_t rc = fakeDevice_.init();
  if (rc == 0) {
    systemInitialized_ = true;
  }
  return rc;
#endif
}

int32_t Ps4AudioOutBackend::platformOpenPort() {
#if defined(__ORBIS__)
  const int32_t rc = sceAudioOutOpen(
      ORBIS_USER_SERVICE_USER_ID_SYSTEM, ORBIS_AUDIO_OUT_PORT_TYPE_MAIN, config_.portNo,
      static_cast<uint32_t>(blockFrames_), static_cast<uint32_t>(kPs4AudioOutSampleRate),
      ORBIS_AUDIO_OUT_PARAM_FORMAT_S16_STEREO);
  if (rc >= 0) {
    handle_ = rc;
  }
  return rc;
#else
  const int32_t rc = fakeDevice_.open(static_cast<uint32_t>(blockFrames_), kPs4AudioOutSampleRate,
                                      static_cast<uint32_t>(kPs4AudioOutFormatS16Stereo));
  if (rc >= 0) {
    handle_ = rc;
  }
  return rc;
#endif
}

int32_t Ps4AudioOutBackend::platformSetVolume(int32_t left, int32_t right) {
  int32_t volumes[2] = {left, right};
#if defined(__ORBIS__)
  return sceAudioOutSetVolume(handle_, kPs4AudioOutVolumeFlagsStereo, volumes);
#else
  return fakeDevice_.setVolume(handle_, kPs4AudioOutVolumeFlagsStereo, volumes);
#endif
}

int32_t Ps4AudioOutBackend::platformOutput(const int16_t* interleavedStereo) {
#if defined(__ORBIS__)
  return sceAudioOutOutput(handle_, interleavedStereo);
#else
  return fakeDevice_.output(handle_, interleavedStereo);
#endif
}

int32_t Ps4AudioOutBackend::platformDrain() {
#if defined(__ORBIS__)
  // OpenOrbis samples/audio-wav/main.cpp: "sceAudioOutOutput(audio, NULL);
  // // NULL: wait for completion". Drain once during shutdown after the render
  // thread has joined so no other call is in flight on this handle.
  return sceAudioOutOutput(handle_, nullptr);
#else
  return fakeDevice_.output(handle_, nullptr);
#endif
}

int32_t Ps4AudioOutBackend::platformClosePort() {
  const int32_t closing = handle_;
  handle_ = -1;
  if (closing < 0) {
    return 0;
  }
#if defined(__ORBIS__)
  return sceAudioOutClose(closing);
#else
  return fakeDevice_.close(closing);
#endif
}

bool Ps4AudioOutBackend::open(const AudioSpec& spec, AudioRenderCallback callback, void* user,
                              std::string* error) {
  setError(error, "");
  if (open_.load(std::memory_order_acquire)) {
    setError(error, "PS4 AudioOut backend is already open");
    return false;
  }
  if (callback == nullptr) {
    setError(error, "PS4 AudioOut backend requires a render callback");
    return false;
  }
  if (spec.sampleRate != kPs4AudioOutSampleRate) {
    setError(error, "PS4 AudioOut requires 48000 Hz (got " + std::to_string(spec.sampleRate) + ")");
    return false;
  }
  if (spec.channels != kPs4AudioOutChannels) {
    setError(error, "PS4 AudioOut requires stereo output (2 channels, got " +
                        std::to_string(spec.channels) + ")");
    return false;
  }
  if (!isValidBlockFrames(config_.blockFrames)) {
    setError(error, "PS4 AudioOut blockFrames must be in 256..2048 in steps of 256 (got " +
                        std::to_string(config_.blockFrames) + ")");
    return false;
  }
  if (config_.portNo < 0) {
    setError(error, "PS4 AudioOut portNo must be >= 0 (got " +
                        std::to_string(config_.portNo) + ")");
    return false;
  }
#if !defined(__ORBIS__)
  if (config_.deviceQueueBlocks == 0) {
    setError(error, "PS4 AudioOut deviceQueueBlocks must be > 0");
    return false;
  }
#endif
  if (!isValidVolume(config_.volumeLeft) || !isValidVolume(config_.volumeRight)) {
    setError(error, "PS4 AudioOut volume must be in 0..32768 (VOLUME_0DB=32768)");
    return false;
  }

  // Reset per-session state and counters.
  callbacks_.store(0, std::memory_order_relaxed);
  framesRendered_.store(0, std::memory_order_relaxed);
  framesOutput_.store(0, std::memory_order_relaxed);
  errors_.store(0, std::memory_order_relaxed);
  lastDeviceError_.store(0, std::memory_order_release);
  volumeLeft_.store(kPs4AudioOutVolume0Db, std::memory_order_relaxed);
  volumeRight_.store(kPs4AudioOutVolume0Db, std::memory_order_relaxed);
  blockFrames_ = config_.blockFrames;
  blockIndex_ = 0;
  drained_ = true;
  stopRequested_.store(false, std::memory_order_release);
  running_.store(false, std::memory_order_release);

  int32_t rc = platformInitSystem();
  if (rc < 0) {
    errors_.fetch_add(1, std::memory_order_relaxed);
    lastDeviceError_.store(rc, std::memory_order_release);
    setError(error, describeDeviceError("audio output init", rc));
    return false;
  }

  rc = platformOpenPort();
  if (rc < 0) {
    handle_ = -1;
    errors_.fetch_add(1, std::memory_order_relaxed);
    lastDeviceError_.store(rc, std::memory_order_release);
    setError(error, describeDeviceError("sceAudioOutOpen", rc));
    return false;
  }

  try {
    floatBlock_.assign(blockFrames_ * static_cast<size_t>(kPs4AudioOutChannels), 0.0f);
    s16BlockA_.assign(blockFrames_ * static_cast<size_t>(kPs4AudioOutChannels), 0);
    s16BlockB_.assign(blockFrames_ * static_cast<size_t>(kPs4AudioOutChannels), 0);
  } catch (...) {
    (void)platformClosePort();
    handle_ = -1;
    errors_.fetch_add(1, std::memory_order_relaxed);
    setError(error, "failed to allocate PS4 AudioOut scratch buffers");
    return false;
  }

  callback_ = callback;
  user_ = user;
  open_.store(true, std::memory_order_release);

  if (config_.applyHardwareVolume) {
    std::string volumeError;
    if (!setVolume(config_.volumeLeft, config_.volumeRight, &volumeError)) {
      open_.store(false, std::memory_order_release);
      if (handle_ >= 0) {
        (void)platformClosePort();
        handle_ = -1;
      }
      callback_ = nullptr;
      user_ = nullptr;
      floatBlock_.clear();
      s16BlockA_.clear();
      s16BlockB_.clear();
      setError(error, "PS4 AudioOut initial volume failed: " + volumeError);
      return false;
    }
  }
  return true;
}

bool Ps4AudioOutBackend::start() {
  if (!open_.load(std::memory_order_acquire) || running_.load(std::memory_order_acquire)) {
    return false;
  }
  if (thread_.joinable()) {
    // A previous thread exited after a device error; reap it before restarting.
    thread_.join();
  }
  stopRequested_.store(false, std::memory_order_release);
  drained_ = false;
  blockIndex_ = 0;
#if !defined(__ORBIS__)
  if (config_.blockingOutput) {
    fakeDevice_.clearBlockingAbort();
  }
#endif
  running_.store(true, std::memory_order_release);
#if defined(__ORBIS__)
  constexpr bool kSpawnThread = true;
#else
  const bool kSpawnThread = config_.useAudioThread;
#endif
  if (kSpawnThread) {
    try {
      thread_ = std::thread(&Ps4AudioOutBackend::audioThreadMain, this);
    } catch (...) {
      running_.store(false, std::memory_order_release);
      drained_ = true;
      return false;
    }
  }
  return true;
}

void Ps4AudioOutBackend::stop() {
  if (!open_.load(std::memory_order_acquire)) {
    return;
  }
  stopRequested_.store(true, std::memory_order_release);
#if !defined(__ORBIS__)
  // Wake a host thread blocked in the blocking mock output so stop() can join
  // promptly; on PS4 a real sceAudioOutOutput returns once the device consumes
  // the in-flight block (bounded by ~one block period).
  if (config_.blockingOutput) {
    fakeDevice_.abortBlockingWait();
  }
#endif
  if (thread_.joinable()) {
    thread_.join();
  }
#if !defined(__ORBIS__)
  if (config_.blockingOutput) {
    fakeDevice_.clearBlockingAbort();
  }
#endif
  if (!drained_) {
    // The render thread has stopped; drain queued audio once per start session.
    const int32_t rc = platformDrain();
    if (rc < 0) {
      errors_.fetch_add(1, std::memory_order_relaxed);
      lastDeviceError_.store(rc, std::memory_order_release);
    }
    drained_ = true;
  }
  running_.store(false, std::memory_order_release);
  stopRequested_.store(false, std::memory_order_release);
}

void Ps4AudioOutBackend::close() {
  if (!open_.load(std::memory_order_acquire)) {
    return;
  }
  stop();
  if (thread_.joinable()) {
    thread_.join();
  }
  if (handle_ >= 0) {
    const int32_t rc = platformClosePort();
    if (rc < 0) {
      errors_.fetch_add(1, std::memory_order_relaxed);
      lastDeviceError_.store(rc, std::memory_order_release);
    }
  }
  callback_ = nullptr;
  user_ = nullptr;
  floatBlock_.clear();
  s16BlockA_.clear();
  s16BlockB_.clear();
  blockIndex_ = 0;
  drained_ = true;
  stopRequested_.store(false, std::memory_order_release);
  running_.store(false, std::memory_order_release);
  open_.store(false, std::memory_order_release);
}

bool Ps4AudioOutBackend::isRunning() const {
  return running_.load(std::memory_order_acquire) && open_.load(std::memory_order_acquire);
}

AudioBackendStatus Ps4AudioOutBackend::status() const {
  AudioBackendStatus result;
  result.open = open_.load(std::memory_order_acquire);
  result.running = running_.load(std::memory_order_acquire);
  result.callbacks = callbacks_.load(std::memory_order_relaxed);
  result.framesRendered = framesRendered_.load(std::memory_order_relaxed);
  result.framesOutput = framesOutput_.load(std::memory_order_relaxed);
  result.underruns = 0;
#if !defined(__ORBIS__)
  // The host fake models device starvation explicitly; the real device does not
  // report underruns through libSceAudioOut in the OpenOrbis header.
  result.underruns = fakeDevice_.underrunEvents();
#endif
  result.errors = errors_.load(std::memory_order_relaxed);
  return result;
}

bool Ps4AudioOutBackend::setVolume(int32_t left, int32_t right, std::string* error) {
  setError(error, "");
  if (!open_.load(std::memory_order_acquire)) {
    setError(error, "PS4 AudioOut backend is not open");
    return false;
  }
  if (!isValidVolume(left) || !isValidVolume(right)) {
    setError(error, "invalid PS4 AudioOut volume: left=" + std::to_string(left) +
                        " right=" + std::to_string(right) +
                        " (expected 0..32768; INVALID_VOLUME 0x80260009)");
    return false;
  }
  const int32_t rc = platformSetVolume(left, right);
  if (rc < 0) {
    errors_.fetch_add(1, std::memory_order_relaxed);
    lastDeviceError_.store(rc, std::memory_order_release);
    setError(error, describeDeviceError("sceAudioOutSetVolume", rc));
    return false;
  }
  volumeLeft_.store(left, std::memory_order_relaxed);
  volumeRight_.store(right, std::memory_order_relaxed);
  return true;
}

bool Ps4AudioOutBackend::renderAndSubmitBlock() {
  callback_(user_, floatBlock_.data(), blockFrames_);
  callbacks_.fetch_add(1, std::memory_order_relaxed);
  framesRendered_.fetch_add(blockFrames_, std::memory_order_relaxed);

  std::vector<int16_t>& s16 = (blockIndex_ == 0) ? s16BlockA_ : s16BlockB_;
  convertFloatToPcm16(floatBlock_.data(), s16.data(),
                      blockFrames_ * static_cast<size_t>(kPs4AudioOutChannels));

  const int32_t rc = platformOutput(s16.data());
  if (rc < 0) {
    if (stopRequested_.load(std::memory_order_acquire)) {
      // Orderly shutdown aborted a blocking host mock (or raced a device error):
      // do not count an error for the cancelled block.
      return false;
    }
    errors_.fetch_add(1, std::memory_order_relaxed);
    lastDeviceError_.store(rc, std::memory_order_release);
    running_.store(false, std::memory_order_release);
    return false;
  }
  framesOutput_.fetch_add(blockFrames_, std::memory_order_release);
  blockIndex_ ^= 1u;
  return true;
}

void Ps4AudioOutBackend::audioThreadMain() {
  while (!stopRequested_.load(std::memory_order_acquire)) {
    if (!renderAndSubmitBlock()) {
      break;
    }
  }
}

#if !defined(__ORBIS__)
bool Ps4AudioOutBackend::pumpBlock(std::string* error) {
  setError(error, "");
  if (!open_.load(std::memory_order_acquire)) {
    setError(error, "PS4 AudioOut backend is not open");
    return false;
  }
  if (!running_.load(std::memory_order_acquire) ||
      stopRequested_.load(std::memory_order_acquire)) {
    setError(error, "PS4 AudioOut backend is not running; call open() and start() first");
    return false;
  }
  if (!renderAndSubmitBlock()) {
    const int32_t rc = lastDeviceError_.load(std::memory_order_acquire);
    setError(error, describeDeviceError("sceAudioOutOutput", rc));
    return false;
  }
  return true;
}

bool Ps4AudioOutBackend::pumpBlocks(size_t blockCount, std::string* error) {
  setError(error, "");
  for (size_t i = 0; i < blockCount; ++i) {
    std::string blockError;
    if (!pumpBlock(&blockError)) {
      setError(error, blockError);
      return false;
    }
  }
  if (blockCount > 0) {
    setError(error, "");
  }
  return true;
}
#endif

} // namespace dg::audio
