#include "dg/audio/ps4_audio_out_backend.hpp"

#if !defined(__ORBIS__)

#include <algorithm>
#include <stdexcept>
#include <utility>

namespace dg::audio {

S16StereoRingBuffer::S16StereoRingBuffer(size_t capacityFrames) {
  if (capacityFrames == 0) {
    throw std::invalid_argument("S16StereoRingBuffer capacityFrames must be > 0");
  }
  capacityFrames_ = capacityFrames;
  data_.assign(capacityFrames_ * static_cast<size_t>(kPs4AudioOutChannels), 0);
}

size_t S16StereoRingBuffer::write(const int16_t* interleavedStereo, size_t frames) noexcept {
  if (interleavedStereo == nullptr || frames == 0 || frames > freeFrames()) {
    return 0;
  }
  const size_t first = std::min(frames, capacityFrames_ - writePos_);
  std::copy_n(interleavedStereo, first * 2, data_.data() + writePos_ * 2);
  if (frames > first) {
    std::copy_n(interleavedStereo + first * 2, (frames - first) * 2, data_.data());
  }
  writePos_ = (writePos_ + frames) % capacityFrames_;
  available_ += frames;
  return frames;
}

size_t S16StereoRingBuffer::read(int16_t* interleavedStereo, size_t frames) noexcept {
  if (interleavedStereo == nullptr || frames == 0 || available_ == 0) {
    return 0;
  }
  const size_t take = std::min(frames, available_);
  const size_t first = std::min(take, capacityFrames_ - readPos_);
  std::copy_n(data_.data() + readPos_ * 2, first * 2, interleavedStereo);
  if (take > first) {
    std::copy_n(data_.data(), (take - first) * 2, interleavedStereo + first * 2);
  }
  readPos_ = (readPos_ + take) % capacityFrames_;
  available_ -= take;
  return take;
}

void S16StereoRingBuffer::clear() noexcept {
  readPos_ = 0;
  writePos_ = 0;
  available_ = 0;
}

FakePs4AudioOutDevice::FakePs4AudioOutDevice(size_t queueBlocks, bool blockingOutput)
    : queueBlocks_(queueBlocks), blocking_(blockingOutput) {
  if (queueBlocks_ == 0) {
    throw std::invalid_argument("FakePs4AudioOutDevice queueBlocks must be > 0");
  }
}

int32_t FakePs4AudioOutDevice::init() {
  std::lock_guard<std::mutex> lock(mutex_);
  ++initCalls_;
  if (initialized_) {
    return kPs4AudioOutErrorAlreadyInit;
  }
  initialized_ = true;
  return 0;
}

int32_t FakePs4AudioOutDevice::open(uint32_t length, uint32_t sampleRate, uint32_t format) {
  std::lock_guard<std::mutex> lock(mutex_);
  ++openCalls_;
  if (!initialized_) {
    return kPs4AudioOutErrorNotInit;
  }
  if (portOpen_) {
    return kPs4AudioOutErrorPortFull;
  }
  if (length < kPs4AudioOutMinBlockFrames || length > kPs4AudioOutMaxBlockFrames ||
      (length % kPs4AudioOutBlockStepFrames) != 0) {
    return kPs4AudioOutErrorInvalidSize;
  }
  if (sampleRate != kPs4AudioOutSampleRate) {
    return kPs4AudioOutErrorInvalidSampleFreq;
  }
  if (format != static_cast<uint32_t>(kPs4AudioOutFormatS16Stereo)) {
    return kPs4AudioOutErrorInvalidFormat;
  }

  blockFrames_ = static_cast<size_t>(length);
  ring_ = std::make_unique<S16StereoRingBuffer>(queueBlocks_ * blockFrames_);
  portOpen_ = true;
  handle_ = nextHandle_++;
  abortWait_ = false;
  outputBlocked_ = false;

  // Per-open session stats and default port volume (0 dB).
  volumeLeft_ = kPs4AudioOutVolume0Db;
  volumeRight_ = kPs4AudioOutVolume0Db;
  outputCalls_ = 0;
  setVolumeCalls_ = 0;
  closeCalls_ = 0;
  submittedBlocks_ = 0;
  submittedFrames_ = 0;
  consumedFrames_ = 0;
  underrunEvents_ = 0;
  underrunFrames_ = 0;
  overrunEvents_ = 0;
  overrunFrames_ = 0;
  drainCalls_ = 0;
  drainedFrames_ = 0;
  blockedOutputEvents_ = 0;
  return handle_;
}

int32_t FakePs4AudioOutDevice::output(int32_t handle, const void* data) {
  std::unique_lock<std::mutex> lock(mutex_);
  if (!initialized_) {
    return kPs4AudioOutErrorNotInit;
  }
  if (!portOpen_ || handle != handle_ || !ring_) {
    return kPs4AudioOutErrorInvalidPort;
  }
  ++outputCalls_;
  if (data == nullptr) {
    // Drain: wait for completion modelled as consuming/dropping all queued frames.
    drainedFrames_ += ring_->availableFrames();
    ring_->clear();
    ++drainCalls_;
    cv_.notify_all();
    return 0;
  }

  if (blocking_) {
    if (ring_->freeFrames() < blockFrames_ && !abortWait_) {
      outputBlocked_ = true;
      ++blockedOutputEvents_;
      cv_.notify_all();
      cv_.wait(lock, [&] {
        return abortWait_ || !portOpen_ || !ring_ || ring_->freeFrames() >= blockFrames_;
      });
      outputBlocked_ = false;
      cv_.notify_all();
    }
    if (abortWait_) {
      // Orderly stop of a blocked audio thread: propagate BUSY without
      // counting a device overrun; Ps4AudioOutBackend suppresses the error when
      // stopRequested_ is set.
      return kPs4AudioOutErrorBusy;
    }
    if (!portOpen_ || !ring_) {
      return kPs4AudioOutErrorInvalidPort;
    }
  } else if (ring_->freeFrames() < blockFrames_) {
    // Finite deterministic model of a full device queue: the whole block is
    // dropped and reported as BUSY (a real sceAudioOutOutput is expected to block
    // until space is available; see docs/audio/ps4_audio_out_backend.md).
    ++overrunEvents_;
    overrunFrames_ += blockFrames_;
    return kPs4AudioOutErrorBusy;
  }

  const size_t written =
      ring_->write(static_cast<const int16_t*>(data), blockFrames_);
  if (written != blockFrames_) {
    ++overrunEvents_;
    overrunFrames_ += blockFrames_;
    return kPs4AudioOutErrorBusy;
  }
  ++submittedBlocks_;
  submittedFrames_ += blockFrames_;
  cv_.notify_all();
  // shadPS4 returns the number of frames submitted on success; only the sign is
  // guaranteed by the OpenOrbis sample, so callers must not depend on the value.
  return static_cast<int32_t>(blockFrames_);
}

int32_t FakePs4AudioOutDevice::setVolume(int32_t handle, int32_t flags, int32_t* volumes) {
  std::lock_guard<std::mutex> lock(mutex_);
  if (!initialized_) {
    return kPs4AudioOutErrorNotInit;
  }
  if (!portOpen_ || handle != handle_) {
    return kPs4AudioOutErrorInvalidPort;
  }
  if (volumes == nullptr) {
    return kPs4AudioOutErrorInvalidPointer;
  }
  if (flags == 0 || (flags & ~kPs4AudioOutVolumeFlagsStereo) != 0) {
    return kPs4AudioOutErrorInvalidFlag;
  }
  if ((flags & kPs4AudioOutVolumeFlagLeft) != 0 &&
      (volumes[0] < 0 || volumes[0] > kPs4AudioOutVolume0Db)) {
    return kPs4AudioOutErrorInvalidVolume;
  }
  if ((flags & kPs4AudioOutVolumeFlagRight) != 0 &&
      (volumes[1] < 0 || volumes[1] > kPs4AudioOutVolume0Db)) {
    return kPs4AudioOutErrorInvalidVolume;
  }
  if ((flags & kPs4AudioOutVolumeFlagLeft) != 0) {
    volumeLeft_ = volumes[0];
  }
  if ((flags & kPs4AudioOutVolumeFlagRight) != 0) {
    volumeRight_ = volumes[1];
  }
  ++setVolumeCalls_;
  return 0;
}

int32_t FakePs4AudioOutDevice::close(int32_t handle) {
  std::lock_guard<std::mutex> lock(mutex_);
  if (!initialized_) {
    return kPs4AudioOutErrorNotInit;
  }
  if (!portOpen_ || handle != handle_) {
    return kPs4AudioOutErrorInvalidPort;
  }
  ++closeCalls_;
  portOpen_ = false;
  handle_ = -1;
  ring_.reset();
  blockFrames_ = 0;
  outputBlocked_ = false;
  abortWait_ = false;
  cv_.notify_all();
  return 0;
}

size_t FakePs4AudioOutDevice::consumeFrames(int16_t* outInterleavedStereo, size_t frames) {
  std::lock_guard<std::mutex> lock(mutex_);
  if (!portOpen_ || !ring_ || outInterleavedStereo == nullptr || frames == 0) {
    return 0;
  }
  const size_t taken = ring_->read(outInterleavedStereo, frames);
  if (taken < frames) {
    std::fill_n(outInterleavedStereo + taken * 2, (frames - taken) * 2,
                static_cast<int16_t>(0));
    ++underrunEvents_;
    underrunFrames_ += (frames - taken);
  }
  consumedFrames_ += taken;
  cv_.notify_all();
  return taken;
}

void FakePs4AudioOutDevice::setBlocking(bool blocking) {
  std::lock_guard<std::mutex> lock(mutex_);
  blocking_ = blocking;
}

bool FakePs4AudioOutDevice::blocking() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return blocking_;
}

void FakePs4AudioOutDevice::abortBlockingWait() noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  abortWait_ = true;
  cv_.notify_all();
}

void FakePs4AudioOutDevice::clearBlockingAbort() noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  abortWait_ = false;
}

bool FakePs4AudioOutDevice::waitForQueuedBlocks(size_t blocks, uint32_t timeoutMs) const {
  std::unique_lock<std::mutex> lock(mutex_);
  if (blocks == 0) {
    return true;
  }
  auto predicate = [&] {
    if (!portOpen_ || !ring_ || blockFrames_ == 0) {
      return false;
    }
    return ring_->availableFrames() >= blocks * blockFrames_;
  };
  return cv_.wait_for(lock, std::chrono::milliseconds(timeoutMs), predicate);
}

bool FakePs4AudioOutDevice::waitForBlockedOutput(uint32_t timeoutMs) const {
  std::unique_lock<std::mutex> lock(mutex_);
  return cv_.wait_for(lock, std::chrono::milliseconds(timeoutMs),
                      [&] { return outputBlocked_; });
}

bool FakePs4AudioOutDevice::waitForBlockedOutputCount(uint64_t count,
                                                      uint32_t timeoutMs) const {
  std::unique_lock<std::mutex> lock(mutex_);
  return cv_.wait_for(lock, std::chrono::milliseconds(timeoutMs),
                      [&] { return blockedOutputEvents_ >= count; });
}

bool FakePs4AudioOutDevice::waitForOutputCalls(uint64_t count, uint32_t timeoutMs) const {
  std::unique_lock<std::mutex> lock(mutex_);
  return cv_.wait_for(lock, std::chrono::milliseconds(timeoutMs),
                      [&] { return outputCalls_ >= count; });
}

bool FakePs4AudioOutDevice::initialized() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return initialized_;
}

bool FakePs4AudioOutDevice::portOpen() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return portOpen_;
}

int32_t FakePs4AudioOutDevice::handle() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return handle_;
}

size_t FakePs4AudioOutDevice::blockFrames() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return blockFrames_;
}

size_t FakePs4AudioOutDevice::queueCapacityFrames() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return ring_ ? ring_->capacityFrames() : 0;
}

size_t FakePs4AudioOutDevice::queuedFrames() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return ring_ ? ring_->availableFrames() : 0;
}

size_t FakePs4AudioOutDevice::queuedBlocks() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return (ring_ && blockFrames_ > 0) ? ring_->availableFrames() / blockFrames_ : 0;
}

int32_t FakePs4AudioOutDevice::volumeLeft() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return volumeLeft_;
}

int32_t FakePs4AudioOutDevice::volumeRight() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return volumeRight_;
}

uint64_t FakePs4AudioOutDevice::initCalls() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return initCalls_;
}

uint64_t FakePs4AudioOutDevice::openCalls() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return openCalls_;
}

uint64_t FakePs4AudioOutDevice::outputCalls() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return outputCalls_;
}

uint64_t FakePs4AudioOutDevice::setVolumeCalls() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return setVolumeCalls_;
}

uint64_t FakePs4AudioOutDevice::closeCalls() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return closeCalls_;
}

uint64_t FakePs4AudioOutDevice::submittedBlocks() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return submittedBlocks_;
}

uint64_t FakePs4AudioOutDevice::submittedFrames() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return submittedFrames_;
}

uint64_t FakePs4AudioOutDevice::consumedFrames() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return consumedFrames_;
}

uint64_t FakePs4AudioOutDevice::underrunEvents() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return underrunEvents_;
}

uint64_t FakePs4AudioOutDevice::underrunFrames() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return underrunFrames_;
}

uint64_t FakePs4AudioOutDevice::overrunEvents() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return overrunEvents_;
}

uint64_t FakePs4AudioOutDevice::overrunFrames() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return overrunFrames_;
}

uint64_t FakePs4AudioOutDevice::drainCalls() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return drainCalls_;
}

uint64_t FakePs4AudioOutDevice::drainedFrames() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return drainedFrames_;
}

uint64_t FakePs4AudioOutDevice::blockedOutputEvents() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return blockedOutputEvents_;
}

bool FakePs4AudioOutDevice::outputBlocked() const noexcept {
  std::lock_guard<std::mutex> lock(mutex_);
  return outputBlocked_;
}

} // namespace dg::audio

#endif // !defined(__ORBIS__)
