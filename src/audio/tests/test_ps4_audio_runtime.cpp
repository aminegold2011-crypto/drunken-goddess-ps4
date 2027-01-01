// Host tests for the production PS4 audio runtime (task s11).
//
// These tests run on the host against the deterministic, thread-safe mock
// device in FakePs4AudioOutDevice. The dedicated audio thread, blocking output
// path, SPSC command queue, Mixer/CueController render integration, software
// gain/mute, format negotiation, telemetry and media clock are all exercised
// without the console or any original game media.
//
// The mock device is compiled out under __ORBIS__; like the s02 tests these are
// host-only.

#if defined(__ORBIS__)
#error "test_ps4_audio_runtime.cpp is a host-only test; do not compile for PS4"
#endif

#include "dg/audio/audio_clip.hpp"
#include "dg/audio/audio_types.hpp"
#include "dg/audio/cue_controller.hpp"
#include "dg/audio/cue_manifest.hpp"
#include "dg/audio/mixer.hpp"
#include "dg/audio/ps4_audio_out_backend.hpp"
#include "dg/audio/ps4_audio_runtime.hpp"

#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <iomanip>
#include <iostream>
#include <limits>
#include <memory>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

namespace {

using namespace dg::audio;
using SteadyClock = std::chrono::steady_clock;

int gChecks = 0;
int gFailures = 0;
int gSuiteFailuresAtStart = 0;

void failMessage(const char* file, int line, const std::string& message) {
  ++gFailures;
  std::cout << "    FAIL " << file << ":" << line << ": " << message << "\n";
}

void checkBool(bool condition, const char* expression, const char* file, int line) {
  ++gChecks;
  if (!condition) {
    failMessage(file, line, std::string("condition false: ") + expression);
  }
}

void checkInt(long long actual, long long expected, const char* expression, const char* file,
              int line) {
  ++gChecks;
  if (actual != expected) {
    failMessage(file, line, std::string(expression) + " (actual=" + std::to_string(actual) +
                                 ", expected=" + std::to_string(expected) + ")");
  }
}

void checkNear(double actual, double expected, double epsilon, const char* actualExpr,
               const char* expectedExpr, const char* file, int line) {
  ++gChecks;
  const double diff = std::fabs(actual - expected);
  if (!(diff <= epsilon)) {
    std::ostringstream message;
    message << actualExpr << " = " << std::setprecision(12) << actual << ", " << expectedExpr
            << " = " << expected << ", |diff| = " << diff << " > " << epsilon;
    failMessage(file, line, message.str());
  }
}

#define CHECK(condition) checkBool((condition), #condition, __FILE__, __LINE__)
#define CHECK_EQ_INT(actual, expected) \
  checkInt(static_cast<long long>(actual), static_cast<long long>(expected), \
           #actual " == " #expected, __FILE__, __LINE__)
#define CHECK_NEAR(actual, expected, epsilon) \
  checkNear(static_cast<double>(actual), static_cast<double>(expected), static_cast<double>(epsilon), \
            #actual, #expected, __FILE__, __LINE__)

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

template <typename Pred>
bool waitUntil(Pred predicate, uint32_t timeoutMs) {
  const auto deadline = SteadyClock::now() + std::chrono::milliseconds(timeoutMs);
  while (true) {
    if (predicate()) {
      return true;
    }
    if (SteadyClock::now() >= deadline) {
      return false;
    }
    std::this_thread::sleep_for(std::chrono::milliseconds(1));
  }
}

bool consumeBlock(FakePs4AudioOutDevice& fake, int16_t* pcm, size_t frames,
                  uint32_t timeoutMs = 3000) {
  if (!fake.waitForQueuedBlocks(1, timeoutMs)) {
    return false;
  }
  return fake.consumeFrames(pcm, frames) == frames;
}

// Poll `predicate` while consuming one queued block at a time so a writer
// blocked on a full device queue keeps progressing.
template <typename Pred>
bool pumpUntilConsume(FakePs4AudioOutDevice& fake, int16_t* pcm, size_t frames,
                      Pred predicate, uint32_t timeoutMs) {
  const auto deadline = SteadyClock::now() + std::chrono::milliseconds(timeoutMs);
  while (true) {
    if (predicate()) {
      return true;
    }
    if (SteadyClock::now() >= deadline) {
      return false;
    }
    (void)consumeBlock(fake, pcm, frames, 100);
  }
}

bool allPcmEqual(const int16_t* pcm, size_t frames, int16_t expectedLeft,
                 int16_t expectedRight) {
  for (size_t i = 0; i < frames; ++i) {
    if (pcm[i * 2] != expectedLeft || pcm[i * 2 + 1] != expectedRight) {
      return false;
    }
  }
  return true;
}

bool allPcmZero(const int16_t* pcm, size_t frames) {
  return allPcmEqual(pcm, frames, 0, 0);
}

struct ConstantSource {
  float left = 0.0f;
  float right = 0.0f;
  std::atomic<uint64_t> calls{0};
};

void constantCallback(void* user, float* interleavedStereo, size_t frames) {
  auto* source = static_cast<ConstantSource*>(user);
  if (source != nullptr) {
    source->calls.fetch_add(1, std::memory_order_relaxed);
  }
  const float left = source != nullptr ? source->left : 0.0f;
  const float right = source != nullptr ? source->right : 0.0f;
  for (size_t i = 0; i < frames; ++i) {
    interleavedStereo[i * 2] = left;
    interleavedStereo[i * 2 + 1] = right;
  }
}

struct ClockObserverCapture {
  std::atomic<uint64_t> calls{0};
  std::atomic<uint64_t> frames{0};
  std::atomic<uint64_t> badBlocks{0};
  std::atomic<uint32_t> sampleRate{0};
};

void clockObserver(void* user, uint32_t sampleRate, uint64_t framesThisBlock) {
  auto* capture = static_cast<ClockObserverCapture*>(user);
  if (capture == nullptr) {
    return;
  }
  capture->calls.fetch_add(1, std::memory_order_relaxed);
  capture->frames.fetch_add(framesThisBlock, std::memory_order_relaxed);
  if (framesThisBlock == 0) {
    capture->badBlocks.fetch_add(1, std::memory_order_relaxed);
  }
  capture->sampleRate.store(sampleRate, std::memory_order_relaxed);
}

std::shared_ptr<const AudioClip> makeStereoConstClip(size_t frames, float left, float right) {
  std::vector<float> samples(frames * 2);
  for (size_t i = 0; i < frames; ++i) {
    samples[i * 2] = left;
    samples[i * 2 + 1] = right;
  }
  return std::make_shared<const AudioClip>(std::move(samples), kMixSampleRate, kMixChannels);
}

bool near(const Ps4AudioSpecMatch& a, const Ps4AudioSpecMatch& b) {
  return a == b;
}

// ---------------------------------------------------------------------------
// Suite 1: format negotiation
// ---------------------------------------------------------------------------

void testNegotiation() {
  const AudioSpec exactSpec{48000, 2};
  Ps4AudioNegotiationResult r = negotiatePs4AudioOutput(exactSpec);
  CHECK(r.match == Ps4AudioSpecMatch::Exact);
  CHECK(r.accepted);
  CHECK(!r.needsRateConversion);
  CHECK(!r.needsChannelConversion);
  CHECK(r.requested == exactSpec);
  CHECK(r.device == exactSpec);
  CHECK(!r.reason.empty());
  CHECK(std::strcmp(ps4AudioSpecMatchName(Ps4AudioSpecMatch::Exact), "Exact") == 0);
  CHECK(std::strcmp(ps4AudioSpecMatchName(Ps4AudioSpecMatch::ConversionRequired),
                    "ConversionRequired") == 0);
  CHECK(std::strcmp(ps4AudioSpecMatchName(Ps4AudioSpecMatch::Unsupported), "Unsupported") == 0);

  // Mono 48 kHz needs channel conversion (upmix).
  r = negotiatePs4AudioOutput(AudioSpec{48000, 1});
  CHECK(r.match == Ps4AudioSpecMatch::ConversionRequired);
  CHECK(!r.accepted);
  CHECK(!r.needsRateConversion);
  CHECK(r.needsChannelConversion);
  CHECK(r.device == exactSpec);
  CHECK(r.reason.find("mono") != std::string::npos);

  // 44.1 kHz stereo needs resampling.
  r = negotiatePs4AudioOutput(AudioSpec{44100, 2});
  CHECK(r.match == Ps4AudioSpecMatch::ConversionRequired);
  CHECK(!r.accepted);
  CHECK(r.needsRateConversion);
  CHECK(!r.needsChannelConversion);
  CHECK(r.device == exactSpec);
  CHECK(r.reason.find("44100") != std::string::npos);

  // 44.1 kHz mono needs both.
  r = negotiatePs4AudioOutput(AudioSpec{44100, 1});
  CHECK(r.match == Ps4AudioSpecMatch::ConversionRequired);
  CHECK(!r.accepted);
  CHECK(r.needsRateConversion);
  CHECK(r.needsChannelConversion);
  CHECK(r.reason.find("44100") != std::string::npos);
  CHECK(r.reason.find("mono") != std::string::npos);

  // Other common valid rates are reported as needing resampling, not rejected.
  r = negotiatePs4AudioOutput(AudioSpec{96000, 2});
  CHECK(r.match == Ps4AudioSpecMatch::ConversionRequired);
  CHECK(r.needsRateConversion);

  // Malformed specs are unsupported.
  r = negotiatePs4AudioOutput(AudioSpec{0, 2});
  CHECK(r.match == Ps4AudioSpecMatch::Unsupported);
  CHECK(!r.accepted);
  CHECK(!r.reason.empty());

  r = negotiatePs4AudioOutput(AudioSpec{48000, 0});
  CHECK(r.match == Ps4AudioSpecMatch::Unsupported);
  CHECK(!r.accepted);

  r = negotiatePs4AudioOutput(AudioSpec{48000, 3});
  CHECK(r.match == Ps4AudioSpecMatch::Unsupported);
  CHECK(!r.accepted);
  CHECK(r.reason.find("channels") != std::string::npos);

  CHECK(near(Ps4AudioSpecMatch::Exact, Ps4AudioSpecMatch::Exact));
  CHECK(!near(Ps4AudioSpecMatch::Exact, Ps4AudioSpecMatch::Unsupported));
}

// ---------------------------------------------------------------------------
// Suite 2: lock-free SPSC command ring
// ---------------------------------------------------------------------------

void testCommandRing() {
  Ps4AudioCommandRing ring;
  CHECK(ring.empty());
  CHECK(!ring.full());
  CHECK_EQ_INT(ring.size(), 0);

  // Factory helpers produce the expected fields.
  Ps4AudioCommand gain = makeBusGainCommand(BusId::BGM, 0.375f);
  CHECK(gain.type == Ps4AudioCommandType::SetBusGain);
  CHECK(gain.bus == BusId::BGM);
  CHECK_NEAR(gain.value, 0.375f, 1e-7);
  Ps4AudioCommand mute = makeBusMutedCommand(BusId::SFX, true);
  CHECK(mute.type == Ps4AudioCommandType::SetBusMuted);
  CHECK(mute.bus == BusId::SFX);
  CHECK_NEAR(mute.value, 1.0f, 0.0);
  Ps4AudioCommand unmute = makeBusMutedCommand(BusId::SFX, false);
  CHECK_NEAR(unmute.value, 0.0f, 0.0);
  CHECK(makeStopAllVoicesCommand().type == Ps4AudioCommandType::StopAllVoices);
  CHECK(makePauseCommand().type == Ps4AudioCommandType::Pause);
  CHECK(makeResumeCommand().type == Ps4AudioCommandType::Resume);
  Ps4AudioCommand seek = makeSeekCommand(12.5);
  CHECK(seek.type == Ps4AudioCommandType::Seek);
  CHECK_NEAR(seek.seconds, 12.5, 0.0);

  // Fill to capacity (256 entries).
  for (uint32_t i = 0; i < Ps4AudioCommandRing::kCapacity; ++i) {
    CHECK(ring.push(makeSeekCommand(static_cast<double>(i))));
  }
  CHECK(ring.full());
  CHECK_EQ_INT(ring.size(), Ps4AudioCommandRing::kCapacity);
  Ps4AudioCommand overflow = makeSeekCommand(999.0);
  overflow.type = Ps4AudioCommandType::Pause;
  CHECK(!ring.push(overflow));
  CHECK_EQ_INT(ring.size(), Ps4AudioCommandRing::kCapacity);

  // Pop must preserve FIFO order exactly.
  for (uint32_t i = 0; i < Ps4AudioCommandRing::kCapacity; ++i) {
    Ps4AudioCommand out;
    CHECK(ring.pop(out));
    CHECK_EQ_INT(static_cast<int>(out.type), static_cast<int>(Ps4AudioCommandType::Seek));
    CHECK_NEAR(out.seconds, static_cast<double>(i), 0.0);
  }
  CHECK(ring.empty());
  Ps4AudioCommand emptyOut;
  CHECK(!ring.pop(emptyOut));

  // Wrap-around: many producer/consumer cycles across the ring boundary.
  for (uint32_t i = 0; i < 1000; ++i) {
    CHECK(ring.push(makeSeekCommand(static_cast<double>(i))));
    Ps4AudioCommand out;
    CHECK(ring.pop(out));
    CHECK_NEAR(out.seconds, static_cast<double>(i), 0.0);
  }
  CHECK(ring.empty());

  // Partial drain then refill beyond capacity boundary.
  for (uint32_t i = 0; i < 200; ++i) {
    CHECK(ring.push(makeSeekCommand(static_cast<double>(i))));
  }
  for (uint32_t i = 0; i < 150; ++i) {
    Ps4AudioCommand out;
    CHECK(ring.pop(out));
    CHECK_NEAR(out.seconds, static_cast<double>(i), 0.0);
  }
  CHECK_EQ_INT(ring.size(), 50);
  for (uint32_t i = 200; i < 406; ++i) {
    CHECK(ring.push(makeSeekCommand(static_cast<double>(i))));
  }
  CHECK(ring.full());
  for (uint32_t i = 150; i < 406; ++i) {
    Ps4AudioCommand out;
    CHECK(ring.pop(out));
    CHECK_NEAR(out.seconds, static_cast<double>(i), 0.0);
  }
  CHECK(ring.empty());
  ring.clear();
  CHECK(ring.empty());
}

// ---------------------------------------------------------------------------
// Suite 3: open validation, controls and telemetry snapshot basics
// ---------------------------------------------------------------------------

void testOpenValidationAndControls() {
  ConstantSource source{0.25f, 0.25f};
  std::string error;

  // Invalid configuration gain is rejected at open (constructor still safe).
  {
    Ps4AudioRuntimeConfig cfg;
    cfg.outputGain = std::numeric_limits<float>::quiet_NaN();
    Ps4AudioRuntime rt(cfg);
    CHECK(!rt.openWithCallback(AudioSpec{48000, 2}, constantCallback, &source, &error));
    CHECK(!error.empty());
    CHECK(error.find("outputGain") != std::string::npos);
    CHECK(!rt.isOpen());
    CHECK(!rt.telemetry().open);
  }
  {
    Ps4AudioRuntimeConfig cfg;
    cfg.outputGain = -1.0f;
    Ps4AudioRuntime rt(cfg);
    CHECK(!rt.openWithCallback(AudioSpec{48000, 2}, constantCallback, &source, &error));
    CHECK(!rt.isOpen());
  }
  {
    Ps4AudioRuntimeConfig cfg;
    cfg.outputGain = 4.5f;
    Ps4AudioRuntime rt(cfg);
    CHECK(!rt.openWithCallback(AudioSpec{48000, 2}, constantCallback, &source, &error));
    CHECK(!rt.isOpen());
  }
  // Backend validation failures propagate and leave the runtime closed.
  {
    Ps4AudioRuntimeConfig cfg;
    cfg.backend.blockFrames = 100; // invalid, must be 256..2048 step 256
    Ps4AudioRuntime rt(cfg);
    CHECK(!rt.openWithCallback(AudioSpec{48000, 2}, constantCallback, &source, &error));
    CHECK(error.find("blockFrames") != std::string::npos);
    CHECK(!rt.isOpen());
  }

  Ps4AudioRuntimeConfig cfg;
  cfg.backend.blockFrames = 256;
  cfg.backend.deviceQueueBlocks = 2;
  Ps4AudioRuntime rt(cfg);
  error.clear();

  // Null sources / sources rejected.
  CHECK(!rt.openWithCallback(AudioSpec{48000, 2}, nullptr, nullptr, &error));
  CHECK(!error.empty());
  CHECK(!rt.openWithMixer(AudioSpec{48000, 2}, nullptr, &error));
  CHECK(!error.empty());
  CHECK(!rt.openWithController(AudioSpec{48000, 2}, nullptr, &error));
  CHECK(!error.empty());

  // Mixer sample-rate mismatch is rejected explicitly.
  {
    Mixer wrongRate(44100);
    CHECK(!rt.openWithMixer(AudioSpec{48000, 2}, &wrongRate, &error));
    CHECK(error.find("48000") != std::string::npos);
    CHECK(error.find("44100") != std::string::npos);
    CHECK(!rt.isOpen());
  }

  // Requested spec that needs conversion is rejected with negotiation reason.
  Mixer mixer(48000);
  CHECK(!rt.openWithMixer(AudioSpec{44100, 2}, &mixer, &error));
  CHECK(error.find("negotiation") != std::string::npos);
  CHECK(rt.negotiation().match == Ps4AudioSpecMatch::ConversionRequired);
  CHECK(!rt.isOpen());

  // Valid open: device opens but thread is not started until start().
  CHECK(rt.openWithMixer(AudioSpec{48000, 2}, &mixer, &error));
  CHECK(error.empty());
  CHECK(rt.isOpen());
  CHECK(!rt.isRunning());
  CHECK(rt.negotiation().match == Ps4AudioSpecMatch::Exact);
  CHECK(rt.deviceSpec() == (AudioSpec{48000, 2}));
  CHECK(!rt.openWithCallback(AudioSpec{48000, 2}, constantCallback, &source, &error));
  CHECK(error.find("already open") != std::string::npos);

  Ps4AudioTelemetry t = rt.telemetry();
  CHECK(t.open);
  CHECK(!t.running);
  CHECK(!t.paused);
  CHECK(!t.muted);
  CHECK(!t.clockPlaying);
  CHECK_EQ_INT(t.sampleRate, 48000);
  CHECK_EQ_INT(t.channels, 2);
  CHECK_EQ_INT(t.blockFrames, 256);
  CHECK(t.deviceHandle >= 0);
  CHECK_EQ_INT(t.lastDeviceError, 0);
  CHECK_EQ_INT(t.hardwareVolumeLeft, kPs4AudioOutVolume0Db);
  CHECK_EQ_INT(t.hardwareVolumeRight, kPs4AudioOutVolume0Db);
  CHECK_NEAR(t.outputGain, 1.0f, 0.0);
  CHECK_EQ_INT(t.callbacks, 0);
  CHECK_EQ_INT(t.framesRendered, 0);
  CHECK_EQ_INT(t.framesSubmitted, 0);
  CHECK_EQ_INT(t.deviceErrors, 0);

  // Software gain controls.
  const float unchanged = rt.outputGain();
  CHECK(!rt.setOutputGain(std::numeric_limits<float>::quiet_NaN()));
  CHECK_NEAR(rt.outputGain(), unchanged, 0.0);
  CHECK(!rt.setOutputGain(std::numeric_limits<float>::infinity()));
  CHECK(rt.setOutputGain(9.0f));
  CHECK_NEAR(rt.outputGain(), kMaxGain, 0.0);
  CHECK(rt.setOutputGain(-2.0f));
  CHECK_NEAR(rt.outputGain(), 0.0f, 0.0);
  CHECK(rt.setOutputGain(1.25f));
  CHECK_NEAR(rt.outputGain(), 1.25f, 0.0);
  rt.setMuted(true);
  CHECK(rt.muted());
  CHECK(rt.telemetry().muted);
  rt.setMuted(false);
  CHECK(!rt.muted());

  // Hardware port volume validation and telemetry update.
  CHECK(rt.setVolume(16000, 8000, &error));
  CHECK(error.empty());
  t = rt.telemetry();
  CHECK_EQ_INT(t.hardwareVolumeLeft, 16000);
  CHECK_EQ_INT(t.hardwareVolumeRight, 8000);
  CHECK_EQ_INT(rt.backend().volumeLeft(), 16000);
  CHECK_EQ_INT(rt.backend().volumeRight(), 8000);
  CHECK(!rt.setVolume(32769, 0, &error));
  CHECK(!error.empty());
  CHECK_EQ_INT(rt.telemetry().hardwareVolumeLeft, 16000);
  CHECK_EQ_INT(rt.telemetry().hardwareVolumeRight, 8000);

  // Invalid commands are dropped and counted.
  Ps4AudioCommand invalid;
  CHECK(!rt.enqueueCommand(invalid));
  CHECK_EQ_INT(rt.telemetry().commandsDropped, 1);
  CHECK(!rt.seek(std::numeric_limits<double>::quiet_NaN()));
  CHECK(!rt.seek(std::numeric_limits<double>::infinity()));
  CHECK_EQ_INT(rt.telemetry().commandsDropped, 3);
  CHECK_EQ_INT(rt.telemetry().commandsEnqueued, 0);
  CHECK_EQ_INT(rt.telemetry().commandsPending, 0);

  // Idempotent close; commands after close are dropped.
  rt.close();
  CHECK(!rt.isOpen());
  CHECK(!rt.telemetry().open);
  rt.close();
  CHECK(!rt.enqueueCommand(makeResumeCommand()));
  CHECK_EQ_INT(rt.telemetry().commandsDropped, 4);
  CHECK(!rt.setVolume(100, 100, &error)); // closed
}

// ---------------------------------------------------------------------------
// Suite 4: blocking audio thread, clock observer, pause/seek/resume, drain
// ---------------------------------------------------------------------------

void testBlockingThreadClockAndLifecycle() {
  Ps4AudioRuntimeConfig cfg;
  cfg.backend.blockFrames = 256;
  cfg.backend.deviceQueueBlocks = 2;
  cfg.hostBlockingOutput = true;
  Ps4AudioRuntime rt(cfg);

  ConstantSource source{0.25f, -0.5f};
  ClockObserverCapture observer;
  rt.setClockObserver(&clockObserver, &observer);
  CHECK_EQ_INT(rt.clockState().playing, 0);

  std::string error;
  CHECK(rt.openWithCallback(AudioSpec{48000, 2}, constantCallback, &source, &error));
  CHECK(rt.start());
  CHECK(rt.isRunning());

  FakePs4AudioOutDevice& fake = rt.backend().fakeDevice();
  // Queue capacity is 2 blocks: the thread submits two blocks then blocks in
  // output() waiting for the consumer to free a slot.
  CHECK(fake.waitForQueuedBlocks(2, 3000));
  CHECK(fake.waitForBlockedOutputCount(1, 3000));
  CHECK(fake.outputBlocked());
  CHECK_EQ_INT(fake.queuedBlocks(), 2);
  CHECK(fake.blockedOutputEvents() >= 1);

  int16_t pcm[256 * 2];
  CHECK(consumeBlock(fake, pcm, 256));
  // 0.25 * 32767 = 8191.75 -> 8192; -0.5 * 32767 = -16383.5 -> -16384.
  CHECK_EQ_INT(pcm[0], 8192);
  CHECK_EQ_INT(pcm[1], -16384);
  CHECK(allPcmEqual(pcm, 256, 8192, -16384));

  // The blocked writer must wake once a slot is freed and keep streaming.
  const uint64_t targetFrames = 8u * 256u;
  const auto deadline = SteadyClock::now() + std::chrono::seconds(4);
  bool allSamplesMatched = true;
  while (rt.telemetry().framesRendered < targetFrames && SteadyClock::now() < deadline) {
    if (!consumeBlock(fake, pcm, 256, 1000)) {
      break;
    }
    if (!allPcmEqual(pcm, 256, 8192, -16384)) {
      allSamplesMatched = false;
    }
  }
  CHECK(allSamplesMatched);
  CHECK(rt.telemetry().framesRendered >= targetFrames);
  CHECK_EQ_INT(fake.underrunEvents(), 0);
  CHECK_EQ_INT(fake.initCalls(), 1);
  CHECK_EQ_INT(fake.openCalls(), 1);
  CHECK_EQ_INT(fake.closeCalls(), 0);

  // Let the writer fill the 2-block device queue and park in blocking output()
  // so all telemetry/clock reads below observe a quiescent audio thread.
  CHECK(fake.waitForQueuedBlocks(2, 3000));
  CHECK(waitUntil([&] { return fake.outputBlocked(); }, 3000));

  Ps4AudioTelemetry t = rt.telemetry();
  CHECK(t.open);
  CHECK(t.running);
  CHECK(!t.paused);
  CHECK(t.clockPlaying);
  CHECK(t.callbacks > 0);
  CHECK_EQ_INT(t.framesRendered, t.callbacks * 256);
  CHECK_EQ_INT(t.framesSubmitted, fake.submittedFrames());
  CHECK_EQ_INT(t.blocksSubmitted, fake.submittedBlocks());
  CHECK_EQ_INT(t.blocksRendered, t.callbacks);
  CHECK_EQ_INT(t.framesRendered - t.framesSubmitted, 256); // one in-flight blocked block
  CHECK_EQ_INT(t.underrunEvents, 0);
  CHECK_EQ_INT(t.overrunEvents, 0);
  CHECK_EQ_INT(t.deviceErrors, 0);

  Ps4AudioClockState clock = rt.clockState();
  CHECK(clock.running);
  CHECK(clock.playing);
  CHECK_EQ_INT(clock.sampleRate, 48000);
  CHECK_EQ_INT(clock.mediaFrames, t.framesRendered);
  CHECK_EQ_INT(clock.submittedFrames, t.framesSubmitted);
  CHECK_NEAR(clock.mediaTimeSeconds, static_cast<double>(t.framesRendered) / 48000.0, 1e-12);
  CHECK_NEAR(rt.mediaTimeSeconds(), clock.mediaTimeSeconds, 1e-12);

  // Observer must be called once per rendered block with 48 kHz frames.
  CHECK(waitUntil([&] {
          return observer.frames.load(std::memory_order_relaxed) ==
                     rt.telemetry().framesRendered &&
                 observer.calls.load(std::memory_order_relaxed) == rt.telemetry().callbacks;
        },
        2000));
  CHECK(observer.calls.load() == rt.telemetry().callbacks);
  CHECK(observer.frames.load() == rt.telemetry().framesRendered);
  CHECK_EQ_INT(observer.sampleRate.load(), 48000);
  CHECK_EQ_INT(observer.badBlocks.load(), 0);

  // Pause: emits silence blocks and freezes the media clock + observer.
  const uint64_t pausedBlocksBefore = rt.telemetry().pausedBlocks;
  CHECK(rt.enqueueCommand(makePauseCommand()));
  CHECK(pumpUntilConsume(fake, pcm, 256,
                         [&] {
                           const Ps4AudioTelemetry cur = rt.telemetry();
                           return cur.pauses >= 1 && cur.pausedBlocks >= pausedBlocksBefore + 3;
                         },
                         3000));
  t = rt.telemetry();
  CHECK(t.paused);
  CHECK_EQ_INT(t.pauses, 1);
  CHECK(!t.clockPlaying);
  CHECK(t.pausedBlocks >= pausedBlocksBefore + 3);
  const uint64_t renderedAtPause = t.framesRendered;
  const uint64_t observerAtPause = observer.frames.load();
  const double timeAtPause = t.mediaTimeSeconds;

  for (int i = 0; i < 3; ++i) {
    CHECK(consumeBlock(fake, pcm, 256, 3000));
    CHECK(allPcmZero(pcm, 256));
  }
  t = rt.telemetry();
  CHECK_EQ_INT(t.framesRendered, renderedAtPause);
  CHECK_EQ_INT(observer.frames.load(), observerAtPause);
  clock = rt.clockState();
  CHECK(clock.running);
  CHECK(!clock.playing);
  CHECK_EQ_INT(clock.mediaFrames, renderedAtPause);
  CHECK_NEAR(clock.mediaTimeSeconds, timeAtPause, 1e-12);
  CHECK_NEAR(rt.mediaTimeSeconds(), timeAtPause, 1e-12);

  // Seek while paused: applied on the audio thread at the next block boundary
  // without advancing framesRendered, so media time becomes exactly 100.0.
  CHECK(rt.seek(100.0));
  CHECK(pumpUntilConsume(fake, pcm, 256, [&] { return rt.telemetry().seeks >= 1; }, 3000));
  CHECK_EQ_INT(rt.telemetry().seeks, 1);
  CHECK_EQ_INT(rt.telemetry().framesRendered, renderedAtPause);
  clock = rt.clockState();
  CHECK_NEAR(clock.baseSeconds, 100.0, 0.0);
  CHECK_NEAR(clock.mediaTimeSeconds, 100.0, 1e-12);
  CHECK_NEAR(rt.mediaTimeSeconds(), 100.0, 1e-12);

  // Resume rendering after the paused seek point.
  CHECK(rt.setPaused(false));
  bool sawSignalAfterResume = false;
  const auto resumeDeadline = SteadyClock::now() + std::chrono::seconds(4);
  while (SteadyClock::now() < resumeDeadline) {
    t = rt.telemetry();
    if (t.resumes >= 1 && t.framesRendered >= renderedAtPause + 3u * 256u && sawSignalAfterResume) {
      break;
    }
    if (!consumeBlock(fake, pcm, 256, 1000)) {
      break;
    }
    if (pcm[0] == 8192 && pcm[1] == -16384) {
      sawSignalAfterResume = true;
    }
  }
  CHECK(sawSignalAfterResume);
  // Park the writer in blocking output() before sampling telemetry/clock.
  CHECK(fake.waitForQueuedBlocks(2, 3000));
  CHECK(waitUntil([&] { return fake.outputBlocked(); }, 3000));
  t = rt.telemetry();
  CHECK(t.running);
  CHECK(!t.paused);
  CHECK_EQ_INT(t.resumes, 1);
  CHECK_EQ_INT(t.pauses, 1);
  CHECK_EQ_INT(t.seeks, 1);
  CHECK_EQ_INT(t.commandsEnqueued, 3);
  CHECK_EQ_INT(t.commandsDropped, 0);
  CHECK(t.commandsApplied >= 3);
  CHECK(t.commandMaxDepth >= 1 && t.commandMaxDepth <= 3);
  CHECK(t.framesRendered >= renderedAtPause + 3u * 256u);
  clock = rt.clockState();
  CHECK(clock.playing);
  CHECK_EQ_INT(clock.mediaFrames, t.framesRendered);
  CHECK_EQ_INT(clock.submittedFrames, t.framesSubmitted);
  const double expectedMediaTime =
      100.0 + static_cast<double>(t.framesRendered - renderedAtPause) / 48000.0;
  CHECK_NEAR(clock.mediaTimeSeconds, expectedMediaTime, 1e-12);
  CHECK_NEAR(t.mediaTimeSeconds, expectedMediaTime, 1e-12);
  CHECK_NEAR(rt.mediaTimeSeconds(), expectedMediaTime, 1e-12);

  // Stop while the thread is blocked/streaming: joins promptly, drains once.
  CHECK(fake.waitForQueuedBlocks(1, 3000));
  const auto stopStart = SteadyClock::now();
  rt.stop();
  const auto stopMs =
      std::chrono::duration_cast<std::chrono::milliseconds>(SteadyClock::now() - stopStart).count();
  CHECK(stopMs < 3000);
  CHECK(!rt.isRunning());
  CHECK_EQ_INT(fake.drainCalls(), 1);
  CHECK(fake.drainedFrames() >= 256);
  CHECK_EQ_INT(fake.drainedFrames() % 256, 0);
  CHECK_EQ_INT(fake.queuedFrames(), 0);
  t = rt.telemetry();
  CHECK(t.open);
  CHECK(!t.running);
  CHECK(!t.clockPlaying);
  CHECK_EQ_INT(t.drainCalls, 1);
  CHECK_EQ_INT(t.drainedFrames, fake.drainedFrames());
  CHECK_EQ_INT(fake.closeCalls(), 0);
  // stop() is idempotent and must not drain a second time.
  rt.stop();
  CHECK_EQ_INT(fake.drainCalls(), 1);

  // close(): stops/drains (already stopped), closes the port exactly once.
  rt.close();
  CHECK(!rt.isOpen());
  CHECK(!fake.portOpen());
  CHECK_EQ_INT(fake.closeCalls(), 1);
  CHECK_EQ_INT(fake.drainCalls(), 1);
  CHECK(!rt.telemetry().open);

  // Reuse the same runtime object for a second session.
  rt.setClockObserver(&clockObserver, &observer);
  CHECK(rt.openWithCallback(AudioSpec{48000, 2}, constantCallback, &source, &error));
  CHECK(rt.start());
  CHECK(fake.waitForQueuedBlocks(1, 3000));
  CHECK(consumeBlock(fake, pcm, 256, 3000));
  CHECK_EQ_INT(pcm[0], 8192);
  CHECK(rt.isRunning());
  rt.close();
  CHECK(!rt.isOpen());
  CHECK_EQ_INT(fake.openCalls(), 2);
  CHECK_EQ_INT(fake.initCalls(), 1); // system init is process/backend-once
  // Per-open fake session counters (closeCalls/drainCalls) reset at the second open.
  CHECK_EQ_INT(fake.closeCalls(), 1);
  CHECK_EQ_INT(fake.drainCalls(), 1);
}

// ---------------------------------------------------------------------------
// Suite 5: software gain and mute
// ---------------------------------------------------------------------------

void testGainAndMute() {
  Ps4AudioRuntimeConfig cfg;
  cfg.backend.blockFrames = 256;
  cfg.backend.deviceQueueBlocks = 4;
  cfg.hostBlockingOutput = true;
  cfg.outputGain = 0.5f;
  Ps4AudioRuntime rt(cfg);

  ConstantSource source{0.75f, -0.75f};
  std::string error;
  CHECK(rt.openWithCallback(AudioSpec{48000, 2}, constantCallback, &source, &error));
  CHECK(rt.start());
  FakePs4AudioOutDevice& fake = rt.backend().fakeDevice();
  int16_t pcm[256 * 2];

  const int16_t expectedHalfLeft = floatToPcm16(0.375f);
  const int16_t expectedHalfRight = floatToPcm16(-0.375f);
  CHECK(consumeBlock(fake, pcm, 256, 3000));
  CHECK_EQ_INT(pcm[0], expectedHalfLeft);
  CHECK_EQ_INT(pcm[1], expectedHalfRight);
  CHECK(allPcmEqual(pcm, 256, expectedHalfLeft, expectedHalfRight));

  // Mute forces exact zero blocks while the source/clock keep running.
  rt.setMuted(true);
  bool foundZero = false;
  bool consumedAll = true;
  for (int i = 0; i < 16 && !foundZero; ++i) {
    if (!consumeBlock(fake, pcm, 256, 3000)) {
      consumedAll = false;
      break;
    }
    foundZero = allPcmZero(pcm, 256);
  }
  CHECK(consumedAll);
  CHECK(foundZero);
  for (int i = 0; i < 2; ++i) {
    CHECK(consumeBlock(fake, pcm, 256, 3000));
    CHECK(allPcmZero(pcm, 256));
  }
  CHECK(rt.telemetry().framesRendered > 0);
  CHECK(rt.telemetry().muted);

  // Unmute + gain 2.0 clamps 0.75 * 2.0 = 1.5 to full scale +/-32767.
  rt.setMuted(false);
  CHECK(rt.setOutputGain(2.0f));
  const int16_t expectedClampLeft = floatToPcm16(1.0f);
  const int16_t expectedClampRight = floatToPcm16(-1.0f);
  CHECK_EQ_INT(expectedClampLeft, 32767);
  CHECK_EQ_INT(expectedClampRight, -32767);
  bool foundClamped = false;
  consumedAll = true;
  for (int i = 0; i < 16 && !foundClamped; ++i) {
    if (!consumeBlock(fake, pcm, 256, 3000)) {
      consumedAll = false;
      break;
    }
    foundClamped = allPcmEqual(pcm, 256, expectedClampLeft, expectedClampRight);
  }
  CHECK(consumedAll);
  CHECK(foundClamped);

  // Gain 0 silences output while unmuted.
  CHECK(rt.setOutputGain(0.0f));
  bool foundGainZero = false;
  consumedAll = true;
  for (int i = 0; i < 16 && !foundGainZero; ++i) {
    if (!consumeBlock(fake, pcm, 256, 3000)) {
      consumedAll = false;
      break;
    }
    foundGainZero = allPcmZero(pcm, 256);
  }
  CHECK(consumedAll);
  CHECK(foundGainZero);
  const Ps4AudioTelemetry t = rt.telemetry();
  CHECK(!t.muted);
  CHECK_NEAR(t.outputGain, 0.0f, 0.0);
  rt.close();
  CHECK(!rt.isOpen());
}

// ---------------------------------------------------------------------------
// Suite 6: close() while the audio thread is blocked
// ---------------------------------------------------------------------------

void testCloseWhileBlocked() {
  Ps4AudioRuntimeConfig cfg;
  cfg.backend.blockFrames = 256;
  cfg.backend.deviceQueueBlocks = 2;
  cfg.hostBlockingOutput = true;
  Ps4AudioRuntime rt(cfg);
  ConstantSource source{0.1f, 0.1f};
  std::string error;
  CHECK(rt.openWithCallback(AudioSpec{48000, 2}, constantCallback, &source, &error));
  CHECK(rt.start());
  FakePs4AudioOutDevice& fake = rt.backend().fakeDevice();
  CHECK(fake.waitForQueuedBlocks(2, 3000));
  CHECK(fake.waitForBlockedOutputCount(1, 3000));
  CHECK(fake.outputBlocked());

  const auto closeStart = SteadyClock::now();
  rt.close();
  const auto closeMs =
      std::chrono::duration_cast<std::chrono::milliseconds>(SteadyClock::now() - closeStart).count();
  CHECK(closeMs < 3000);
  CHECK(!rt.isOpen());
  CHECK(!rt.isRunning());
  CHECK(!fake.portOpen());
  CHECK_EQ_INT(fake.drainCalls(), 1);
  CHECK_EQ_INT(fake.closeCalls(), 1);
  CHECK(fake.drainedFrames() >= 256);
  CHECK_EQ_INT(fake.drainedFrames() % 256, 0);
  CHECK(!fake.outputBlocked());
  CHECK_EQ_INT(fake.queuedFrames(), 0);
}

// ---------------------------------------------------------------------------
// Suite 7: non-blocking device overrun/underrun telemetry + queue saturation
// ---------------------------------------------------------------------------

void testNonBlockingOverrunAndQueueDrops() {
  Ps4AudioRuntimeConfig cfg;
  cfg.backend.blockFrames = 256;
  cfg.backend.deviceQueueBlocks = 2;
  cfg.hostBlockingOutput = false; // full device queue -> BUSY
  Ps4AudioRuntime rt(cfg);
  ConstantSource source{0.2f, 0.2f};
  std::string error;
  CHECK(rt.openWithCallback(AudioSpec{48000, 2}, constantCallback, &source, &error));
  CHECK(rt.start());

  CHECK(waitUntil([&] {
          const Ps4AudioTelemetry cur = rt.telemetry();
          return !rt.isRunning() && cur.deviceErrors >= 1;
        },
        3000));
  FakePs4AudioOutDevice& fake = rt.backend().fakeDevice();
  Ps4AudioTelemetry t = rt.telemetry();
  CHECK(t.open);
  CHECK(!t.running);
  CHECK(!t.clockPlaying);
  CHECK_EQ_INT(t.callbacks, 3);      // 2 accepted blocks + 1 rendered but BUSY block
  CHECK_EQ_INT(t.framesRendered, 768);
  CHECK_EQ_INT(t.framesSubmitted, 512);
  CHECK_EQ_INT(t.blocksSubmitted, 2);
  CHECK_EQ_INT(t.deviceErrors, 1);
  CHECK_EQ_INT(t.lastDeviceError, kPs4AudioOutErrorBusy);
  CHECK_EQ_INT(t.overrunEvents, 1);
  CHECK_EQ_INT(t.overrunFrames, 256);
  CHECK_EQ_INT(t.underrunEvents, 0);
  CHECK_EQ_INT(t.underrunFrames, 0);
  CHECK_EQ_INT(fake.overrunEvents(), 1);
  CHECK_EQ_INT(fake.underrunEvents(), 0);
  CHECK_EQ_INT(fake.queuedBlocks(), 2);
  CHECK_EQ_INT(fake.submittedFrames(), 512);

  // Consume the two queued blocks: no underrun, expected sample value.
  int16_t pcm[256 * 2];
  const int16_t expected = floatToPcm16(0.2f);
  for (int i = 0; i < 2; ++i) {
    CHECK(consumeBlock(fake, pcm, 256, 3000));
    CHECK(allPcmEqual(pcm, 256, expected, expected));
  }
  CHECK_EQ_INT(fake.underrunEvents(), 0);
  CHECK_EQ_INT(fake.consumedFrames(), 512);

  // One more read starves the mock device: counted as one underrun block.
  CHECK_EQ_INT(fake.consumeFrames(pcm, 256), 0);
  CHECK(allPcmZero(pcm, 256));
  CHECK_EQ_INT(fake.underrunEvents(), 1);
  CHECK_EQ_INT(fake.underrunFrames(), 256);
  t = rt.telemetry();
  CHECK_EQ_INT(t.underrunEvents, 1);
  CHECK_EQ_INT(t.underrunFrames, 256);
  CHECK_EQ_INT(rt.clockState().underrunEvents, 1);

  // Fill the 256-entry command ring while the audio thread is stopped:
  // 256 accepted, rest dropped, max depth recorded.
  int accepted = 0;
  int rejected = 0;
  for (int i = 0; i < 300; ++i) {
    if (rt.enqueueCommand(makeResumeCommand())) {
      ++accepted;
    } else {
      ++rejected;
    }
  }
  CHECK_EQ_INT(accepted, 256);
  CHECK_EQ_INT(rejected, 44);
  t = rt.telemetry();
  CHECK_EQ_INT(t.commandsEnqueued, 256);
  CHECK_EQ_INT(t.commandsDropped, 44);
  CHECK_EQ_INT(t.commandsPending, 256);
  CHECK_EQ_INT(t.commandMaxDepth, 256);
  CHECK_EQ_INT(t.commandsApplied, 0);

  // Invalid/full enqueues after saturation all count as dropped.
  Ps4AudioCommand invalid;
  CHECK(!rt.enqueueCommand(invalid));
  CHECK(!rt.seek(std::numeric_limits<double>::quiet_NaN()));
  CHECK(!rt.enqueueCommand(makePauseCommand())); // ring still full
  t = rt.telemetry();
  CHECK_EQ_INT(t.commandsDropped, 47);
  CHECK_EQ_INT(t.commandsEnqueued, 256);

  // close() discards pending commands, drains the (empty) device once, closes.
  rt.close();
  CHECK(!rt.isOpen());
  t = rt.telemetry();
  CHECK_EQ_INT(t.commandsPending, 0);
  CHECK_EQ_INT(t.drainCalls, 1);
  CHECK_EQ_INT(t.drainedFrames, 0);
  CHECK_EQ_INT(fake.closeCalls(), 1);
  CHECK(!rt.enqueueCommand(makeResumeCommand()));
  CHECK_EQ_INT(rt.telemetry().commandsDropped, 48);
}

// ---------------------------------------------------------------------------
// Suite 8: d06 Mixer integration through queued commands
// ---------------------------------------------------------------------------

void testMixerIntegration() {
  Mixer mixer(48000);
  auto clip = makeStereoConstClip(48000 * 4, 0.5f, 0.25f);
  VoiceParams params;
  params.bus = BusId::SFX;
  params.volume = 1.0f;
  params.loop = true;
  const VoiceHandle voice = mixer.addOneShot(clip, params);
  CHECK(voice != kInvalidVoiceHandle);
  CHECK_EQ_INT(mixer.activeVoiceCount(), 1);

  Ps4AudioRuntimeConfig cfg;
  cfg.backend.blockFrames = 256;
  cfg.backend.deviceQueueBlocks = 4;
  cfg.hostBlockingOutput = true;
  cfg.outputGain = 1.0f;
  Ps4AudioRuntime rt(cfg);
  std::string error;
  CHECK(rt.openWithMixer(AudioSpec{48000, 2}, &mixer, &error));
  CHECK(rt.start());
  FakePs4AudioOutDevice& fake = rt.backend().fakeDevice();
  int16_t pcm[256 * 2];

  const int16_t baseLeft = floatToPcm16(0.5f);
  const int16_t baseRight = floatToPcm16(0.25f);
  const int16_t halfLeft = floatToPcm16(0.25f);
  const int16_t halfRight = floatToPcm16(0.125f);
  CHECK_EQ_INT(baseLeft, 16384);
  CHECK_EQ_INT(baseRight, 8192);
  CHECK_EQ_INT(halfLeft, 8192);
  CHECK_EQ_INT(halfRight, 4096);

  auto waitForMatchingBlocks = [&](int16_t left, int16_t right, int maxBlocks) {
    int consecutive = 0;
    for (int i = 0; i < maxBlocks && consecutive < 2; ++i) {
      if (!consumeBlock(fake, pcm, 256, 3000)) {
        return false;
      }
      if (allPcmEqual(pcm, 256, left, right)) {
        ++consecutive;
      } else {
        consecutive = 0;
      }
    }
    return consecutive == 2;
  };

  CHECK(waitForMatchingBlocks(baseLeft, baseRight, 8));

  // Queue a SFX bus gain change: 0.5x -> 0.25 / 0.125.
  CHECK(rt.enqueueCommand(makeBusGainCommand(BusId::SFX, 0.5f)));
  CHECK(waitForMatchingBlocks(halfLeft, halfRight, 16));

  // Queue a SFX mute: silence without losing the 0.5 bus volume.
  CHECK(rt.enqueueCommand(makeBusMutedCommand(BusId::SFX, true)));
  bool sawMuted = false;
  bool consumedAll = true;
  for (int i = 0; i < 16 && !sawMuted; ++i) {
    if (!consumeBlock(fake, pcm, 256, 3000)) {
      consumedAll = false;
      break;
    }
    sawMuted = allPcmZero(pcm, 256);
  }
  CHECK(consumedAll);
  CHECK(sawMuted);
  CHECK(consumeBlock(fake, pcm, 256, 3000));
  CHECK(allPcmZero(pcm, 256));

  // Unmute restores the 0.5x bus gain.
  CHECK(rt.enqueueCommand(makeBusMutedCommand(BusId::SFX, false)));
  CHECK(waitForMatchingBlocks(halfLeft, halfRight, 16));

  // StopAllVoices: Mixer drops all active voices, output becomes silence.
  CHECK(rt.enqueueCommand(makeStopAllVoicesCommand()));
  bool sawStoppedSilence = false;
  consumedAll = true;
  for (int i = 0; i < 16 && !sawStoppedSilence; ++i) {
    if (!consumeBlock(fake, pcm, 256, 3000)) {
      consumedAll = false;
      break;
    }
    sawStoppedSilence = allPcmZero(pcm, 256);
  }
  CHECK(consumedAll);
  CHECK(sawStoppedSilence);
  Ps4AudioTelemetry t = rt.telemetry();
  CHECK(waitUntil([&] { return rt.telemetry().commandsApplied >= 4; }, 3000));
  t = rt.telemetry();
  CHECK_EQ_INT(t.commandsEnqueued, 4);
  CHECK_EQ_INT(t.commandsDropped, 0);
  CHECK_EQ_INT(t.commandsApplied, 4);
  CHECK_EQ_INT(t.commandsPending, 0);
  CHECK(t.framesRendered > 0);
  CHECK_EQ_INT(t.deviceErrors, 0);
  CHECK_EQ_INT(t.underrunEvents, 0);

  rt.close();
  CHECK(!rt.isOpen());
  // Mixer state is only read after the audio thread has joined.
  CHECK_EQ_INT(mixer.activeVoiceCount(), 0);
  CHECK_NEAR(mixer.busVolume(BusId::SFX), 0.5f, 1e-7);
  CHECK(!mixer.busMuted(BusId::SFX));
  CHECK_NEAR(mixer.busVolume(BusId::Master), 1.0f, 1e-7);
}

// ---------------------------------------------------------------------------
// Suite 9: g05 CueController integration and bus mute API
// ---------------------------------------------------------------------------

void testControllerIntegration() {
  CueController controller;
  CueManifest manifest;
  std::string error;
  CHECK(controller.init(manifest, nullptr, &error));
  CHECK(controller.isLoaded());
  CHECK_EQ_INT(controller.sampleRate(), 48000);
  CHECK(!controller.busMuted(BusId::BGM));

  Ps4AudioRuntimeConfig cfg;
  cfg.backend.blockFrames = 256;
  cfg.backend.deviceQueueBlocks = 4;
  cfg.hostBlockingOutput = true;
  Ps4AudioRuntime rt(cfg);
  CHECK(rt.openWithController(AudioSpec{48000, 2}, &controller, &error));
  CHECK(rt.start());
  FakePs4AudioOutDevice& fake = rt.backend().fakeDevice();
  int16_t pcm[256 * 2];

  // Empty manifest renders silence but still drives the audio thread/clock.
  for (int i = 0; i < 2; ++i) {
    CHECK(consumeBlock(fake, pcm, 256, 3000));
    CHECK(allPcmZero(pcm, 256));
  }
  CHECK(rt.telemetry().callbacks >= 2);

  CHECK(rt.enqueueCommand(makeBusGainCommand(BusId::BGM, 0.25f)));
  CHECK(rt.enqueueCommand(makeBusMutedCommand(BusId::BGM, true)));
  CHECK(rt.enqueueCommand(makeStopAllVoicesCommand()));
  CHECK(pumpUntilConsume(fake, pcm, 256, [&] { return rt.telemetry().commandsApplied >= 3; },
                         3000));
  Ps4AudioTelemetry t = rt.telemetry();
  CHECK_EQ_INT(t.commandsEnqueued, 3);
  CHECK_EQ_INT(t.commandsApplied, 3);
  CHECK_EQ_INT(t.commandsDropped, 0);
  CHECK_EQ_INT(t.deviceErrors, 0);

  rt.close();
  CHECK(!rt.isOpen());
  CHECK_NEAR(controller.baseBusGain(BusId::BGM), 0.25f, 1e-7);
  CHECK_NEAR(controller.busGain(BusId::BGM), 0.25f, 1e-7);
  CHECK(controller.busMuted(BusId::BGM));
  CHECK(!controller.busMuted(BusId::SFX));
}

// ---------------------------------------------------------------------------
// Suite 10: paused start, paused seek and resume clock math
// ---------------------------------------------------------------------------

void testPausedStartAndSeekClock() {
  Ps4AudioRuntimeConfig cfg;
  cfg.backend.blockFrames = 256;
  cfg.backend.deviceQueueBlocks = 4;
  cfg.hostBlockingOutput = true;
  cfg.startPaused = true;
  Ps4AudioRuntime rt(cfg);
  ConstantSource source{0.5f, 0.5f};
  ClockObserverCapture observer;
  rt.setClockObserver(&clockObserver, &observer);
  std::string error;
  CHECK(rt.openWithCallback(AudioSpec{48000, 2}, constantCallback, &source, &error));
  CHECK(rt.start());
  FakePs4AudioOutDevice& fake = rt.backend().fakeDevice();
  int16_t pcm[256 * 2];

  for (int i = 0; i < 3; ++i) {
    CHECK(consumeBlock(fake, pcm, 256, 3000));
    CHECK(allPcmZero(pcm, 256));
  }
  Ps4AudioTelemetry t = rt.telemetry();
  CHECK(t.running);
  CHECK(t.paused);
  CHECK(!t.clockPlaying);
  CHECK(t.pausedBlocks >= 3);
  CHECK_EQ_INT(t.callbacks, 0);
  CHECK_EQ_INT(t.framesRendered, 0);
  // Paused blocks still submit silence to keep the device fed; media frames are 0.
  CHECK(t.framesSubmitted >= 2u * 256u);
  CHECK_EQ_INT(t.framesSubmitted % 256, 0);
  CHECK_EQ_INT(source.calls.load(), 0);
  CHECK_EQ_INT(observer.calls.load(), 0);
  CHECK_EQ_INT(observer.frames.load(), 0);
  CHECK_EQ_INT(t.pauses, 0); // initial paused state is not a Pause command
  CHECK_NEAR(rt.mediaTimeSeconds(), 0.0, 0.0);
  CHECK(!rt.clockState().playing);
  CHECK_EQ_INT(rt.clockState().mediaFrames, 0);

  // Resume renders the constant 0.5 source.
  CHECK(rt.setPaused(false));
  const int16_t expected = floatToPcm16(0.5f);
  CHECK_EQ_INT(expected, 16384);
  bool sawSignal = false;
  const auto resumeDeadline = SteadyClock::now() + std::chrono::seconds(4);
  while (SteadyClock::now() < resumeDeadline) {
    t = rt.telemetry();
    if (t.resumes >= 1 && t.framesRendered >= 3u * 256u && sawSignal) {
      break;
    }
    if (!consumeBlock(fake, pcm, 256, 1000)) {
      break;
    }
    if (allPcmEqual(pcm, 256, expected, expected)) {
      sawSignal = true;
    }
  }
  CHECK(sawSignal);
  // Park the writer (4-block queue) before sampling telemetry/clock.
  CHECK(fake.waitForQueuedBlocks(4, 3000));
  CHECK(waitUntil([&] { return fake.outputBlocked(); }, 3000));
  t = rt.telemetry();
  CHECK_EQ_INT(t.resumes, 1);
  CHECK_EQ_INT(t.pauses, 0);
  CHECK(!t.paused);
  CHECK(t.clockPlaying);
  CHECK(t.framesRendered >= 3u * 256u);
  // The source increments before the runtime's post-render counters; parked,
  // every block is complete so they must match exactly.
  CHECK_EQ_INT(source.calls.load(), t.callbacks);
  CHECK_EQ_INT(t.clockMediaFrames, t.framesRendered);
  CHECK_NEAR(t.mediaTimeSeconds, static_cast<double>(t.framesRendered) / 48000.0, 1e-12);
  CHECK_NEAR(rt.mediaTimeSeconds(), t.mediaTimeSeconds, 1e-12);

  // Pause, then seek while paused: media clock re-anchors to 42.0 exactly.
  CHECK(rt.enqueueCommand(makePauseCommand()));
  const uint64_t pausedBefore = rt.telemetry().pausedBlocks;
  CHECK(pumpUntilConsume(fake, pcm, 256,
                         [&] {
                           const Ps4AudioTelemetry cur = rt.telemetry();
                           return cur.pauses >= 1 && cur.pausedBlocks >= pausedBefore + 2;
                         },
                         3000));
  t = rt.telemetry();
  CHECK(t.paused);
  CHECK_EQ_INT(t.pauses, 1);
  const uint64_t framesAtPause = t.framesRendered;
  CHECK_EQ_INT(rt.clockState().mediaFrames, framesAtPause);

  CHECK(rt.seek(42.0));
  CHECK(pumpUntilConsume(fake, pcm, 256, [&] { return rt.telemetry().seeks >= 1; }, 3000));
  CHECK_EQ_INT(rt.telemetry().seeks, 1);
  CHECK_EQ_INT(rt.telemetry().framesRendered, framesAtPause);
  CHECK_NEAR(rt.clockState().baseSeconds, 42.0, 0.0);
  CHECK_NEAR(rt.mediaTimeSeconds(), 42.0, 1e-12);

  CHECK(rt.enqueueCommand(makeResumeCommand()));
  const auto finalDeadline = SteadyClock::now() + std::chrono::seconds(4);
  while (SteadyClock::now() < finalDeadline) {
    t = rt.telemetry();
    if (t.resumes >= 2 && t.framesRendered >= framesAtPause + 2u * 256u) {
      break;
    }
    if (!consumeBlock(fake, pcm, 256, 1000)) {
      break;
    }
  }
  // Park the writer (4-block queue) before final telemetry/clock reads.
  CHECK(fake.waitForQueuedBlocks(4, 3000));
  CHECK(waitUntil([&] { return fake.outputBlocked(); }, 3000));
  t = rt.telemetry();
  CHECK_EQ_INT(t.resumes, 2);
  CHECK_EQ_INT(t.pauses, 1);
  CHECK_EQ_INT(t.seeks, 1);
  CHECK_EQ_INT(t.commandsEnqueued, 4);
  CHECK_EQ_INT(t.commandsDropped, 0);
  CHECK(t.framesRendered >= framesAtPause + 2u * 256u);
  CHECK(t.clockPlaying);
  const Ps4AudioClockState finalClock = rt.clockState();
  CHECK(finalClock.playing);
  CHECK_EQ_INT(finalClock.mediaFrames, t.framesRendered);
  CHECK_EQ_INT(finalClock.submittedFrames, t.framesSubmitted);
  const double expectedAfterSeek =
      42.0 + static_cast<double>(t.framesRendered - framesAtPause) / 48000.0;
  CHECK_NEAR(finalClock.mediaTimeSeconds, expectedAfterSeek, 1e-12);
  CHECK_NEAR(t.mediaTimeSeconds, expectedAfterSeek, 1e-12);
  CHECK_NEAR(rt.mediaTimeSeconds(), expectedAfterSeek, 1e-12);

  rt.close();
  CHECK(!rt.isOpen());
}

struct Suite {
  const char* name;
  void (*fn)();
};

const Suite kSuites[] = {
    {"negotiation", testNegotiation},
    {"command ring", testCommandRing},
    {"open validation and controls", testOpenValidationAndControls},
    {"blocking thread, clock and lifecycle", testBlockingThreadClockAndLifecycle},
    {"gain and mute", testGainAndMute},
    {"close while blocked", testCloseWhileBlocked},
    {"nonblocking overrun and queue drops", testNonBlockingOverrunAndQueueDrops},
    {"mixer integration", testMixerIntegration},
    {"controller integration", testControllerIntegration},
    {"paused start and seek clock", testPausedStartAndSeekClock},
};

} // namespace

int main() {
  std::cout << "dg_ps4_audio_runtime_tests (task s11)\n";
  for (const Suite& suite : kSuites) {
    gSuiteFailuresAtStart = gFailures;
    const int checksBefore = gChecks;
    suite.fn();
    const int suiteChecks = gChecks - checksBefore;
    const int suiteFailures = gFailures - gSuiteFailuresAtStart;
    std::cout << "  [" << (suiteFailures == 0 ? "PASS" : "FAIL") << "] " << suite.name
              << " (" << suiteChecks << " checks, " << suiteFailures << " failures)\n";
  }
  std::cout << "Total: " << gChecks << " checks, " << gFailures << " failures\n";
  return gFailures == 0 ? 0 : 1;
}
