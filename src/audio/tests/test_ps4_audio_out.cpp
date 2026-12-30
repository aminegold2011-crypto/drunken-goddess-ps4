#include "dg/audio/audio_backend.hpp"
#include "dg/audio/audio_clip.hpp"
#include "dg/audio/audio_types.hpp"
#include "dg/audio/mixer.hpp"
#include "dg/audio/ps4_audio_out_backend.hpp"

#include <cmath>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

#if defined(__ORBIS__)
#error "test_ps4_audio_out.cpp is a host test and must be built without __ORBIS__"
#endif

using namespace dg::audio;

namespace {

constexpr double kPi = 3.14159265358979323846;

int gChecks = 0;
int gFailures = 0;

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

#define CHECK(condition) checkBool((condition), #condition, __FILE__, __LINE__)
#define CHECK_EQ_INT(actual, expected) \
  checkInt(static_cast<long long>(actual), static_cast<long long>(expected), \
           #actual " == " #expected, __FILE__, __LINE__)

std::shared_ptr<const AudioClip> makeToneStereoClip(size_t frames) {
  std::vector<float> samples(frames * 2);
  for (size_t i = 0; i < frames; ++i) {
    const double t = static_cast<double>(i) / 48000.0;
    samples[i * 2] = static_cast<float>(0.5 * std::sin(2.0 * kPi * 440.0 * t));
    samples[i * 2 + 1] = static_cast<float>(0.5 * std::sin(2.0 * kPi * 660.0 * t));
  }
  return std::make_shared<const AudioClip>(std::move(samples), 48000u, static_cast<uint16_t>(2));
}

void configureReferenceMixer(Mixer& mixer, const std::shared_ptr<const AudioClip>& clip) {
  mixer.setBusVolume(BusId::Master, 0.75f);
  mixer.setBusVolume(BusId::BGM, 0.9f);
  VoiceParams params;
  params.bus = BusId::BGM;
  params.volume = 0.8f;
  params.pan = 0.0f;
  params.loop = true;
  mixer.addOneShot(clip, params);
}

void assertAllEqualInt16(const std::vector<int16_t>& actual, int16_t expected,
                         const char* file, int line) {
  for (size_t i = 0; i < actual.size(); ++i) {
    ++gChecks;
    if (actual[i] != expected) {
      failMessage(file, line,
                  "sample[" + std::to_string(i) + "]=" + std::to_string(actual[i]) +
                      " expected " + std::to_string(expected));
      return;
    }
  }
}

#define CHECK_ALL_EQ_INT16(actual, expected) \
  assertAllEqualInt16((actual), (expected), __FILE__, __LINE__)

// ---------------------------------------------------------------------------
// 1. Ring buffer
// ---------------------------------------------------------------------------

void testRingBufferSemantics() {
  bool threw = false;
  try {
    S16StereoRingBuffer invalid(0);
  } catch (const std::invalid_argument&) {
    threw = true;
  }
  CHECK(threw);

  S16StereoRingBuffer ring(4);
  CHECK_EQ_INT(ring.capacityFrames(), 4);
  CHECK(ring.empty());
  CHECK(!ring.full());
  CHECK_EQ_INT(ring.availableFrames(), 0);
  CHECK_EQ_INT(ring.freeFrames(), 4);

  int16_t out[8] = {};
  CHECK_EQ_INT(ring.read(out, 4), 0); // empty short read

  const int16_t f0[2] = {1, 2};
  const int16_t f1[2] = {3, 4};
  const int16_t f2[2] = {5, 6};
  const int16_t f3[2] = {7, 8};
  const int16_t f4[2] = {9, 10};
  const int16_t f5[2] = {11, 12};

  CHECK_EQ_INT(ring.write(nullptr, 1), 0);
  CHECK_EQ_INT(ring.write(f0, 0), 0);
  CHECK_EQ_INT(ring.write(f0, 1), 1);
  CHECK_EQ_INT(ring.write(f1, 1), 1);
  CHECK_EQ_INT(ring.write(f2, 1), 1);
  CHECK_EQ_INT(ring.availableFrames(), 3);
  CHECK_EQ_INT(ring.freeFrames(), 1);

  CHECK_EQ_INT(ring.write(f3, 2), 0); // 2 frames do not fit in 1 free frame: all-or-nothing
  CHECK_EQ_INT(ring.availableFrames(), 3);

  // Read two frames, then fill to capacity with wraparound.
  CHECK_EQ_INT(ring.read(out, 2), 2);
  CHECK_EQ_INT(out[0], 1);
  CHECK_EQ_INT(out[1], 2);
  CHECK_EQ_INT(out[2], 3);
  CHECK_EQ_INT(out[3], 4);
  CHECK_EQ_INT(ring.availableFrames(), 1);
  CHECK_EQ_INT(ring.write(f3, 1), 1);
  CHECK_EQ_INT(ring.write(f4, 1), 1);
  CHECK_EQ_INT(ring.write(f5, 1), 1);
  CHECK(ring.full());
  CHECK_EQ_INT(ring.availableFrames(), 4);
  CHECK_EQ_INT(ring.freeFrames(), 0);

  CHECK_EQ_INT(ring.read(out, 1), 1); // {5,6}
  CHECK_EQ_INT(out[0], 5);
  CHECK_EQ_INT(out[1], 6);
  CHECK_EQ_INT(ring.write(f0, 2), 0); // only 1 free frame -> rejected
  CHECK_EQ_INT(ring.availableFrames(), 3);

  // Remaining frames {7,8}, {9,10}, {11,12} wrapped across the buffer end.
  std::memset(out, 0, sizeof(out));
  CHECK_EQ_INT(ring.read(out, 4), 3);
  const int16_t expectedWrap[6] = {7, 8, 9, 10, 11, 12};
  for (int i = 0; i < 6; ++i) {
    CHECK_EQ_INT(out[i], expectedWrap[i]);
  }
  CHECK(ring.empty());

  const int16_t g[8] = {21, 22, 23, 24, 25, 26, 27, 28};
  CHECK_EQ_INT(ring.write(g, 4), 4);
  CHECK(ring.full());
  std::memset(out, 0, sizeof(out));
  CHECK_EQ_INT(ring.read(out, 4), 4);
  for (int i = 0; i < 8; ++i) {
    CHECK_EQ_INT(out[i], g[i]);
  }
  CHECK(ring.empty());

  CHECK_EQ_INT(ring.write(g, 2), 2);
  ring.clear();
  CHECK(ring.empty());
  CHECK_EQ_INT(ring.freeFrames(), 4);
  CHECK_EQ_INT(ring.read(out, 1), 0);
}

// ---------------------------------------------------------------------------
// 2. Fake device semantics
// ---------------------------------------------------------------------------

void testFakeDeviceSemantics() {
  bool threw = false;
  try {
    FakePs4AudioOutDevice invalid(0);
  } catch (const std::invalid_argument&) {
    threw = true;
  }
  CHECK(threw);

  FakePs4AudioOutDevice dev(2);
  CHECK_EQ_INT(dev.open(1024, 48000, 1), kPs4AudioOutErrorNotInit);
  CHECK_EQ_INT(dev.init(), 0);
  CHECK(dev.initialized());
  CHECK_EQ_INT(dev.init(), kPs4AudioOutErrorAlreadyInit);
  CHECK_EQ_INT(dev.initCalls(), 2);

  const uint32_t badSizes[] = {0, 1, 100, 255, 257, 300, 2049, 4096};
  for (uint32_t size : badSizes) {
    CHECK_EQ_INT(dev.open(size, 48000, 1), kPs4AudioOutErrorInvalidSize);
  }
  CHECK_EQ_INT(dev.open(1024, 44100, 1), kPs4AudioOutErrorInvalidSampleFreq);
  CHECK_EQ_INT(dev.open(1024, 49000, 1), kPs4AudioOutErrorInvalidSampleFreq);
  CHECK_EQ_INT(dev.open(1024, 48000, 0), kPs4AudioOutErrorInvalidFormat);
  CHECK_EQ_INT(dev.open(1024, 48000, 4), kPs4AudioOutErrorInvalidFormat);
  CHECK(!dev.portOpen());
  CHECK_EQ_INT(dev.handle(), -1);

  const int32_t handle = dev.open(1024, 48000, 1);
  CHECK(handle >= 1);
  CHECK(dev.portOpen());
  CHECK_EQ_INT(dev.handle(), handle);
  CHECK_EQ_INT(dev.blockFrames(), 1024);
  CHECK_EQ_INT(dev.queueCapacityFrames(), 2048);
  CHECK_EQ_INT(dev.volumeLeft(), 32768);
  CHECK_EQ_INT(dev.volumeRight(), 32768);
  CHECK_EQ_INT(dev.open(1024, 48000, 1), kPs4AudioOutErrorPortFull);

  int16_t block[2048] = {};
  CHECK_EQ_INT(dev.output(handle + 100, block), kPs4AudioOutErrorInvalidPort);
  CHECK_EQ_INT(dev.output(handle, block), 1024);
  CHECK_EQ_INT(dev.submittedBlocks(), 1);
  CHECK_EQ_INT(dev.submittedFrames(), 1024);
  CHECK_EQ_INT(dev.queuedFrames(), 1024);
  CHECK_EQ_INT(dev.queuedBlocks(), 1);
  CHECK_EQ_INT(dev.output(handle, block), 1024);
  CHECK_EQ_INT(dev.queuedFrames(), 2048);
  CHECK_EQ_INT(dev.output(handle, block), kPs4AudioOutErrorBusy);
  CHECK_EQ_INT(dev.overrunEvents(), 1);
  CHECK_EQ_INT(dev.overrunFrames(), 1024);
  CHECK_EQ_INT(dev.submittedBlocks(), 2);
  CHECK_EQ_INT(dev.queuedFrames(), 2048);

  CHECK_EQ_INT(dev.output(handle, nullptr), 0);
  CHECK_EQ_INT(dev.drainCalls(), 1);
  CHECK_EQ_INT(dev.drainedFrames(), 2048);
  CHECK_EQ_INT(dev.queuedFrames(), 0);

  int32_t vols[2] = {16384, 8192};
  CHECK_EQ_INT(dev.setVolume(handle, 0, vols), kPs4AudioOutErrorInvalidFlag);
  CHECK_EQ_INT(dev.setVolume(handle, 4, vols), kPs4AudioOutErrorInvalidFlag);
  CHECK_EQ_INT(dev.setVolume(handle, 3, nullptr), kPs4AudioOutErrorInvalidPointer);
  int32_t badHigh[2] = {32769, 0};
  int32_t badLow[2] = {0, -1};
  CHECK_EQ_INT(dev.setVolume(handle, 3, badHigh), kPs4AudioOutErrorInvalidVolume);
  CHECK_EQ_INT(dev.setVolume(handle, 3, badLow), kPs4AudioOutErrorInvalidVolume);
  CHECK_EQ_INT(dev.volumeLeft(), 32768);
  CHECK_EQ_INT(dev.volumeRight(), 32768);
  CHECK_EQ_INT(dev.setVolume(handle, 3, vols), 0);
  CHECK_EQ_INT(dev.volumeLeft(), 16384);
  CHECK_EQ_INT(dev.volumeRight(), 8192);
  int32_t leftOnly[2] = {100, 99999};
  CHECK_EQ_INT(dev.setVolume(handle, 1, leftOnly), 0);
  CHECK_EQ_INT(dev.volumeLeft(), 100);
  CHECK_EQ_INT(dev.volumeRight(), 8192);
  int32_t rightOnly[2] = {99999, 32768};
  CHECK_EQ_INT(dev.setVolume(handle, 2, rightOnly), 0);
  CHECK_EQ_INT(dev.volumeLeft(), 100);
  CHECK_EQ_INT(dev.volumeRight(), 32768);
  CHECK_EQ_INT(dev.setVolumeCalls(), 3);

  CHECK_EQ_INT(dev.close(handle + 100), kPs4AudioOutErrorInvalidPort);
  CHECK_EQ_INT(dev.close(handle), 0);
  CHECK(!dev.portOpen());
  CHECK_EQ_INT(dev.closeCalls(), 1);
  CHECK_EQ_INT(dev.close(handle), kPs4AudioOutErrorInvalidPort);
  CHECK_EQ_INT(dev.output(handle, block), kPs4AudioOutErrorInvalidPort);

  const int32_t handle2 = dev.open(512, 48000, 1);
  CHECK(handle2 > handle);
  CHECK_EQ_INT(dev.queuedFrames(), 0);
  CHECK_EQ_INT(dev.submittedBlocks(), 0);
  CHECK_EQ_INT(dev.overrunEvents(), 0);
  CHECK_EQ_INT(dev.drainCalls(), 0);
  CHECK_EQ_INT(dev.volumeLeft(), 32768);
  CHECK_EQ_INT(dev.volumeRight(), 32768);
  CHECK_EQ_INT(dev.close(handle2), 0);
}

// ---------------------------------------------------------------------------
// 3. Constants and error names
// ---------------------------------------------------------------------------

void testConstantsAndErrorNames() {
  CHECK_EQ_INT(kPs4AudioOutSampleRate, 48000);
  CHECK_EQ_INT(kPs4AudioOutChannels, 2);
  CHECK_EQ_INT(kPs4AudioOutMinBlockFrames, 256);
  CHECK_EQ_INT(kPs4AudioOutMaxBlockFrames, 2048);
  CHECK_EQ_INT(kPs4AudioOutBlockStepFrames, 256);
  CHECK_EQ_INT(kPs4AudioOutDefaultBlockFrames, 1024);
  CHECK_EQ_INT(kPs4AudioOutVolume0Db, 32768);
  CHECK_EQ_INT(kPs4AudioOutVolumeFlagsStereo, 3);
  CHECK_EQ_INT(kPs4AudioOutPortTypeMain, 0);
  CHECK_EQ_INT(kPs4AudioOutFormatS16Stereo, 1);
  CHECK_EQ_INT(kPs4AudioOutUserIdSystem, 0xFF);

  CHECK_EQ_INT(kPs4AudioOutErrorNotOpened, static_cast<int32_t>(0x80260001u));
  CHECK_EQ_INT(kPs4AudioOutErrorBusy, static_cast<int32_t>(0x80260002u));
  CHECK_EQ_INT(kPs4AudioOutErrorInvalidPort, static_cast<int32_t>(0x80260003u));
  CHECK_EQ_INT(kPs4AudioOutErrorInvalidPointer, static_cast<int32_t>(0x80260004u));
  CHECK_EQ_INT(kPs4AudioOutErrorPortFull, static_cast<int32_t>(0x80260005u));
  CHECK_EQ_INT(kPs4AudioOutErrorInvalidSize, static_cast<int32_t>(0x80260006u));
  CHECK_EQ_INT(kPs4AudioOutErrorInvalidFormat, static_cast<int32_t>(0x80260007u));
  CHECK_EQ_INT(kPs4AudioOutErrorInvalidSampleFreq, static_cast<int32_t>(0x80260008u));
  CHECK_EQ_INT(kPs4AudioOutErrorInvalidVolume, static_cast<int32_t>(0x80260009u));
  CHECK_EQ_INT(kPs4AudioOutErrorAlreadyInit, static_cast<int32_t>(0x8026000Eu));
  CHECK_EQ_INT(kPs4AudioOutErrorNotInit, static_cast<int32_t>(0x8026000Fu));
  CHECK_EQ_INT(kPs4AudioOutErrorInvalidFlag, static_cast<int32_t>(0x80260013u));
  CHECK_EQ_INT(kPs4AudioOutErrorInvalidArg, static_cast<int32_t>(0x80260015u));
  CHECK(kPs4AudioOutErrorBusy < 0);
  CHECK(kPs4AudioOutErrorInvalidSize < 0);

  CHECK(std::strcmp(ps4AudioOutErrorName(kPs4AudioOutErrorNotOpened), "NOT_OPENED") == 0);
  CHECK(std::strcmp(ps4AudioOutErrorName(kPs4AudioOutErrorBusy), "BUSY") == 0);
  CHECK(std::strcmp(ps4AudioOutErrorName(kPs4AudioOutErrorInvalidPort), "INVALID_PORT") == 0);
  CHECK(std::strcmp(ps4AudioOutErrorName(kPs4AudioOutErrorPortFull), "PORT_FULL") == 0);
  CHECK(std::strcmp(ps4AudioOutErrorName(kPs4AudioOutErrorInvalidSize), "INVALID_SIZE") == 0);
  CHECK(std::strcmp(ps4AudioOutErrorName(kPs4AudioOutErrorInvalidFormat), "INVALID_FORMAT") == 0);
  CHECK(std::strcmp(ps4AudioOutErrorName(kPs4AudioOutErrorInvalidSampleFreq),
                    "INVALID_SAMPLE_FREQ") == 0);
  CHECK(std::strcmp(ps4AudioOutErrorName(kPs4AudioOutErrorInvalidVolume), "INVALID_VOLUME") == 0);
  CHECK(std::strcmp(ps4AudioOutErrorName(kPs4AudioOutErrorAlreadyInit), "ALREADY_INIT") == 0);
  CHECK(std::strcmp(ps4AudioOutErrorName(kPs4AudioOutErrorNotInit), "NOT_INIT") == 0);
  CHECK(std::strcmp(ps4AudioOutErrorName(kPs4AudioOutErrorInvalidFlag), "INVALID_FLAG") == 0);
  CHECK(std::strcmp(ps4AudioOutErrorName(kPs4AudioOutErrorInvalidArg), "INVALID_ARG") == 0);
  CHECK(std::strcmp(ps4AudioOutErrorName(0), "UNKNOWN") == 0);
  CHECK(std::strcmp(ps4AudioOutErrorName(12345), "UNKNOWN") == 0);
}

// ---------------------------------------------------------------------------
// 4. Backend open/info validation
// ---------------------------------------------------------------------------

void testBackendOpenAndInfo() {
  auto silentCallback = [](void*, float* out, size_t frames) {
    for (size_t i = 0; i < frames * 2; ++i) {
      out[i] = 0.0f;
    }
  };

  {
    Ps4AudioOutBackend backend;
    const AudioBackendInfo info = backend.info();
    CHECK(std::string(info.name) == "ps4-audioout");
    CHECK(info.kind == BackendKind::RealtimeDevice);
    CHECK_EQ_INT(info.spec.sampleRate, 48000);
    CHECK_EQ_INT(info.spec.channels, 2);
    CHECK_EQ_INT(info.preferredBlockFrames, 1024);
    CHECK(info.outputFormat == SampleFormat::Int16);
    CHECK(info.realtime);
    CHECK_EQ_INT(backend.config().blockFrames, 1024);
    CHECK_EQ_INT(backend.deviceHandle(), -1);
    CHECK(!backend.isRunning());
    const AudioBackendStatus initial = backend.status();
    CHECK(!initial.open);
    CHECK(!initial.running);
    CHECK_EQ_INT(initial.callbacks, 0);
    CHECK_EQ_INT(initial.framesRendered, 0);
    CHECK_EQ_INT(initial.framesOutput, 0);
    CHECK_EQ_INT(initial.underruns, 0);
    CHECK_EQ_INT(initial.errors, 0);
  }

  // Invalid block sizes are rejected before touching the device.
  const size_t badBlocks[] = {0, 1, 128, 255, 257, 300, 1000, 2049, 4096};
  for (size_t bad : badBlocks) {
    Ps4AudioOutConfig cfg;
    cfg.blockFrames = bad;
    Ps4AudioOutBackend backend(cfg);
    std::string error;
    CHECK(!backend.open(AudioSpec{48000, 2}, silentCallback, nullptr, &error));
    CHECK(!error.empty());
    CHECK(error.find("blockFrames") != std::string::npos);
    CHECK(!backend.fakeDevice().initialized());
  }

  {
    Ps4AudioOutConfig cfg;
    cfg.portNo = -1;
    Ps4AudioOutBackend backend(cfg);
    std::string error;
    CHECK(!backend.open(AudioSpec{48000, 2}, silentCallback, nullptr, &error));
    CHECK(error.find("portNo") != std::string::npos);
  }
  {
    Ps4AudioOutConfig cfg;
    cfg.deviceQueueBlocks = 0;
    Ps4AudioOutBackend backend(cfg);
    std::string error;
    CHECK(!backend.open(AudioSpec{48000, 2}, silentCallback, nullptr, &error));
    CHECK(error.find("deviceQueueBlocks") != std::string::npos);
  }
  {
    Ps4AudioOutConfig cfg;
    cfg.volumeLeft = -1;
    Ps4AudioOutBackend backend(cfg);
    std::string error;
    CHECK(!backend.open(AudioSpec{48000, 2}, silentCallback, nullptr, &error));
    CHECK(error.find("volume") != std::string::npos);
  }
  {
    Ps4AudioOutConfig cfg;
    cfg.volumeRight = 32769;
    Ps4AudioOutBackend backend(cfg);
    std::string error;
    CHECK(!backend.open(AudioSpec{48000, 2}, silentCallback, nullptr, &error));
    CHECK(error.find("volume") != std::string::npos);
  }

  {
    Ps4AudioOutBackend backend;
    std::string error;
    CHECK(!backend.open(AudioSpec{48000, 2}, nullptr, nullptr, &error));
    CHECK(error.find("callback") != std::string::npos);
    CHECK(!backend.open(AudioSpec{44100, 2}, silentCallback, nullptr, &error));
    CHECK(error.find("48000") != std::string::npos);
    CHECK(!backend.open(AudioSpec{48000, 1}, silentCallback, nullptr, &error));
    CHECK(error.find("stereo") != std::string::npos);
    CHECK(!backend.fakeDevice().initialized());
    CHECK_EQ_INT(backend.status().errors, 0);
  }

  {
    Ps4AudioOutBackend backend;
    CHECK(backend.info().preferredBlockFrames == backend.config().blockFrames);
    std::string error;
    CHECK(!backend.pumpBlock(&error)); // not open
    CHECK(error.find("not open") != std::string::npos);
    CHECK(backend.open(AudioSpec{48000, 2}, silentCallback, nullptr, &error));
    CHECK(error.empty());
    CHECK(backend.fakeDevice().initialized());
    CHECK(backend.fakeDevice().portOpen());
    CHECK(backend.deviceHandle() >= 1);
    CHECK_EQ_INT(backend.fakeDevice().queueCapacityFrames(), 4096);
    CHECK_EQ_INT(backend.fakeDevice().setVolumeCalls(), 1);
    CHECK_EQ_INT(backend.volumeLeft(), 32768);
    CHECK_EQ_INT(backend.volumeRight(), 32768);
    const AudioBackendStatus opened = backend.status();
    CHECK(opened.open);
    CHECK(!opened.running);
    CHECK_EQ_INT(opened.callbacks, 0);
    CHECK_EQ_INT(opened.errors, 0);
    CHECK(!backend.isRunning());

    CHECK(!backend.open(AudioSpec{48000, 2}, silentCallback, nullptr, &error));
    CHECK(error.find("already open") != std::string::npos);

    error.clear();
    CHECK(!backend.pumpBlock(&error)); // open but not started
    CHECK(error.find("not running") != std::string::npos);

    CHECK(backend.start());
    CHECK(backend.isRunning());
    CHECK(!backend.start()); // already running
    CHECK(backend.status().running);
    backend.stop();
    CHECK(!backend.isRunning());
    CHECK_EQ_INT(backend.fakeDevice().drainCalls(), 1);
    CHECK_EQ_INT(backend.fakeDevice().drainedFrames(), 0);
    backend.close();
    backend.close(); // idempotent
    CHECK(!backend.status().open);
    CHECK(!backend.status().running);
    CHECK(!backend.fakeDevice().portOpen());
    CHECK_EQ_INT(backend.deviceHandle(), -1);
    CHECK_EQ_INT(backend.fakeDevice().closeCalls(), 1);
  }
}

// ---------------------------------------------------------------------------
// 5. Block PCM matches Mixer direct render (1024-frame S16 stereo blocks)
// ---------------------------------------------------------------------------

struct MixerRenderContext {
  Mixer* mixer = nullptr;
  size_t expectedBlock = 0;
  size_t callbackCount = 0;
  size_t lastFrames = 0;
  size_t badFrames = 0;
};

void mixerRenderCallback(void* user, float* out, size_t frames) {
  auto* ctx = static_cast<MixerRenderContext*>(user);
  ++ctx->callbackCount;
  ctx->lastFrames = frames;
  if (frames != ctx->expectedBlock) {
    ++ctx->badFrames;
  }
  ctx->mixer->renderFloat(out, frames);
}

void testBackendBlockPcmMatchesMixer() {
  const auto clip = makeToneStereoClip(4096);

  Mixer mixer(48000, 16);
  configureReferenceMixer(mixer, clip);
  MixerRenderContext ctx;
  ctx.mixer = &mixer;
  ctx.expectedBlock = 1024;

  Ps4AudioOutConfig cfg; // default blockFrames = 1024
  Ps4AudioOutBackend backend(cfg);
  CHECK_EQ_INT(backend.blockFrames(), 1024);
  std::string error;
  CHECK(backend.open(AudioSpec{48000, 2}, &mixerRenderCallback, &ctx, &error));
  CHECK(backend.start());

  CHECK(backend.pumpBlocks(2, &error));
  CHECK(error.empty());
  CHECK_EQ_INT(ctx.callbackCount, 2);
  CHECK_EQ_INT(ctx.lastFrames, 1024);
  CHECK_EQ_INT(ctx.badFrames, 0);
  CHECK_EQ_INT(backend.fakeDevice().queuedFrames(), 2048);
  CHECK_EQ_INT(backend.fakeDevice().queuedBlocks(), 2);
  CHECK_EQ_INT(backend.fakeDevice().submittedBlocks(), 2);

  const AudioBackendStatus beforeConsume = backend.status();
  CHECK(beforeConsume.open);
  CHECK(beforeConsume.running);
  CHECK_EQ_INT(beforeConsume.callbacks, 2);
  CHECK_EQ_INT(beforeConsume.framesRendered, 2048);
  CHECK_EQ_INT(beforeConsume.framesOutput, 2048);
  CHECK_EQ_INT(beforeConsume.underruns, 0);
  CHECK_EQ_INT(beforeConsume.errors, 0);

  // Pull the two 1024-frame S16 stereo blocks (4096 bytes each) from the fake device.
  std::vector<int16_t> backendPcm(2048 * 2, 0);
  CHECK_EQ_INT(backend.fakeDevice().consumeFrames(backendPcm.data(), 1024), 1024);
  CHECK_EQ_INT(backend.fakeDevice().consumeFrames(backendPcm.data() + 1024 * 2, 1024), 1024);
  CHECK_EQ_INT(backend.fakeDevice().underrunEvents(), 0);
  CHECK_EQ_INT(backend.fakeDevice().overrunEvents(), 0);
  CHECK_EQ_INT(backend.fakeDevice().consumedFrames(), 2048);
  CHECK_EQ_INT(backend.fakeDevice().queuedFrames(), 0);

  // Reference: identical Mixer rendered directly to int16.
  Mixer reference(48000, 16);
  configureReferenceMixer(reference, clip);
  std::vector<int16_t> referencePcm(2048 * 2, 0);
  reference.renderInt16(referencePcm.data(), 2048);

  size_t mismatches = 0;
  int32_t minSample = 32767;
  int32_t maxSample = -32768;
  for (size_t i = 0; i < referencePcm.size(); ++i) {
    if (backendPcm[i] != referencePcm[i]) {
      ++mismatches;
    }
    if (backendPcm[i] < minSample) minSample = backendPcm[i];
    if (backendPcm[i] > maxSample) maxSample = backendPcm[i];
  }
  CHECK_EQ_INT(mismatches, 0);
  CHECK(minSample < 0);
  CHECK(maxSample > 0);
  CHECK_EQ_INT(mixer.stats().framesRendered, 2048);
  CHECK_EQ_INT(reference.stats().framesRendered, 2048);

  backend.stop();
  CHECK_EQ_INT(backend.fakeDevice().drainCalls(), 1);
  CHECK_EQ_INT(backend.fakeDevice().drainedFrames(), 0);
  backend.close();
}

// ---------------------------------------------------------------------------
// 6. Overrun (device queue full)
// ---------------------------------------------------------------------------

struct StepBlockContext {
  uint32_t block = 0;
  std::vector<size_t> observedFrames;
};

void stepBlockCallback(void* user, float* out, size_t frames) {
  auto* ctx = static_cast<StepBlockContext*>(user);
  ctx->observedFrames.push_back(frames);
  const float left = static_cast<float>((ctx->block % 5u) + 1u) * 0.1f;
  const float right = -left;
  for (size_t i = 0; i < frames; ++i) {
    out[i * 2] = left;
    out[i * 2 + 1] = right;
  }
  ++ctx->block;
}

void testBackendRingOverrun() {
  StepBlockContext ctx;
  Ps4AudioOutConfig cfg;
  cfg.blockFrames = 1024;
  cfg.deviceQueueBlocks = 2;
  Ps4AudioOutBackend backend(cfg);
  std::string error;
  CHECK(backend.open(AudioSpec{48000, 2}, &stepBlockCallback, &ctx, &error));
  CHECK(backend.start());
  CHECK_EQ_INT(backend.fakeDevice().queueCapacityFrames(), 2048);

  CHECK(backend.pumpBlock(&error));
  CHECK(backend.pumpBlock(&error));
  CHECK_EQ_INT(backend.fakeDevice().queuedBlocks(), 2);
  CHECK_EQ_INT(backend.status().framesOutput, 2048);

  error.clear();
  CHECK(!backend.pumpBlock(&error)); // queue full -> fake returns BUSY
  CHECK(error.find("BUSY") != std::string::npos);
  CHECK(error.find("80260002") != std::string::npos);
  CHECK_EQ_INT(backend.fakeDevice().overrunEvents(), 1);
  CHECK_EQ_INT(backend.fakeDevice().overrunFrames(), 1024);
  CHECK_EQ_INT(backend.fakeDevice().submittedBlocks(), 2);
  CHECK_EQ_INT(backend.fakeDevice().queuedFrames(), 2048);
  CHECK_EQ_INT(backend.lastDeviceError(), kPs4AudioOutErrorBusy);
  CHECK(!backend.isRunning());
  const AudioBackendStatus failed = backend.status();
  CHECK_EQ_INT(failed.errors, 1);
  CHECK_EQ_INT(failed.callbacks, 3);
  CHECK_EQ_INT(failed.framesRendered, 3072);
  CHECK_EQ_INT(failed.framesOutput, 2048);
  CHECK(!failed.running);
  CHECK_EQ_INT(ctx.observedFrames.size(), 3);
  for (size_t frames : ctx.observedFrames) {
    CHECK_EQ_INT(frames, 1024);
  }

  std::vector<int16_t> pcm(2048 * 2, 0);
  CHECK_EQ_INT(backend.fakeDevice().consumeFrames(pcm.data(), 2048), 2048);
  const int16_t left0 = floatToPcm16(0.1f);
  const int16_t right0 = floatToPcm16(-0.1f);
  const int16_t left1 = floatToPcm16(0.2f);
  const int16_t right1 = floatToPcm16(-0.2f);
  for (size_t i = 0; i < 1024; ++i) {
    CHECK_EQ_INT(pcm[i * 2], left0);
    CHECK_EQ_INT(pcm[i * 2 + 1], right0);
    CHECK_EQ_INT(pcm[(1024 + i) * 2], left1);
    CHECK_EQ_INT(pcm[(1024 + i) * 2 + 1], right1);
  }

  backend.stop(); // drains (queue already empty) once
  CHECK_EQ_INT(backend.fakeDevice().drainCalls(), 1);
  CHECK_EQ_INT(backend.fakeDevice().drainedFrames(), 0);
  CHECK_EQ_INT(backend.status().errors, 1);
  backend.close();
  CHECK_EQ_INT(backend.fakeDevice().closeCalls(), 1);
}

// ---------------------------------------------------------------------------
// 7. Underrun + drain/restart lifecycle
// ---------------------------------------------------------------------------

constexpr float kQuarter = 0.25f;
constexpr float kNegQuarter = -0.25f;

void constantQuarterCallback(void*, float* out, size_t frames) {
  for (size_t i = 0; i < frames; ++i) {
    out[i * 2] = kQuarter;
    out[i * 2 + 1] = kNegQuarter;
  }
}

void testBackendUnderrunAndDrain() {
  Ps4AudioOutBackend backend;
  std::string error;
  CHECK(backend.open(AudioSpec{48000, 2}, &constantQuarterCallback, nullptr, &error));
  CHECK(backend.start());
  CHECK(backend.pumpBlock(&error));
  CHECK_EQ_INT(backend.fakeDevice().queuedFrames(), 1024);

  const int16_t expectedLeft = floatToPcm16(kQuarter);
  const int16_t expectedRight = floatToPcm16(kNegQuarter);

  std::vector<int16_t> partial(600 * 2, 0);
  CHECK_EQ_INT(backend.fakeDevice().consumeFrames(partial.data(), 600), 600);
  for (size_t i = 0; i < 600; ++i) {
    CHECK_EQ_INT(partial[i * 2], expectedLeft);
    CHECK_EQ_INT(partial[i * 2 + 1], expectedRight);
  }
  CHECK_EQ_INT(backend.fakeDevice().underrunEvents(), 0);
  CHECK_EQ_INT(backend.status().underruns, 0);
  CHECK_EQ_INT(backend.fakeDevice().consumedFrames(), 600);

  // Only 424 frames remain; asking for 1024 must short-read 424 and zero-fill 600.
  std::vector<int16_t> starved(1024 * 2, 0x7F);
  CHECK_EQ_INT(backend.fakeDevice().consumeFrames(starved.data(), 1024), 424);
  for (size_t i = 0; i < 424; ++i) {
    CHECK_EQ_INT(starved[i * 2], expectedLeft);
    CHECK_EQ_INT(starved[i * 2 + 1], expectedRight);
  }
  for (size_t s = 424 * 2; s < starved.size(); ++s) {
    CHECK_EQ_INT(starved[s], 0);
  }
  CHECK_EQ_INT(backend.fakeDevice().underrunEvents(), 1);
  CHECK_EQ_INT(backend.fakeDevice().underrunFrames(), 600);
  CHECK_EQ_INT(backend.fakeDevice().consumedFrames(), 1024);
  CHECK_EQ_INT(backend.status().underruns, 1);
  CHECK_EQ_INT(backend.fakeDevice().queuedFrames(), 0);

  // Complete starvation while the ring is empty.
  std::vector<int16_t> emptyOut(256 * 2, 0x7F);
  CHECK_EQ_INT(backend.fakeDevice().consumeFrames(emptyOut.data(), 256), 0);
  CHECK_ALL_EQ_INT16(emptyOut, 0);
  CHECK_EQ_INT(backend.fakeDevice().underrunEvents(), 2);
  CHECK_EQ_INT(backend.fakeDevice().underrunFrames(), 856);
  CHECK_EQ_INT(backend.status().underruns, 2);

  // Second block, then drain on stop.
  CHECK(backend.pumpBlock(&error));
  CHECK_EQ_INT(backend.fakeDevice().queuedFrames(), 1024);
  backend.stop();
  CHECK_EQ_INT(backend.fakeDevice().drainCalls(), 1);
  CHECK_EQ_INT(backend.fakeDevice().drainedFrames(), 1024);
  CHECK_EQ_INT(backend.fakeDevice().queuedFrames(), 0);
  const AudioBackendStatus stopped = backend.status();
  CHECK(stopped.open);
  CHECK(!stopped.running);
  CHECK_EQ_INT(stopped.callbacks, 2);
  CHECK_EQ_INT(stopped.framesOutput, 2048);

  backend.stop(); // idempotent: no second drain in this start session
  CHECK_EQ_INT(backend.fakeDevice().drainCalls(), 1);

  // Restart without close; drain counter increments again on the next stop.
  CHECK(backend.start());
  CHECK(backend.isRunning());
  CHECK(backend.pumpBlock(&error));
  CHECK_EQ_INT(backend.fakeDevice().queuedFrames(), 1024);
  backend.stop();
  CHECK_EQ_INT(backend.fakeDevice().drainCalls(), 2);
  CHECK_EQ_INT(backend.fakeDevice().drainedFrames(), 2048);
  CHECK_EQ_INT(backend.status().callbacks, 3);
  CHECK_EQ_INT(backend.status().framesOutput, 3072);
  CHECK_EQ_INT(backend.status().errors, 0);
  backend.close();
}

// ---------------------------------------------------------------------------
// 8. Hardware volume
// ---------------------------------------------------------------------------

void testBackendVolume() {
  {
    Ps4AudioOutBackend backend;
    std::string error;
    CHECK(backend.open(AudioSpec{48000, 2}, &constantQuarterCallback, nullptr, &error));
    CHECK_EQ_INT(backend.fakeDevice().setVolumeCalls(), 1);
    CHECK_EQ_INT(backend.fakeDevice().volumeLeft(), 32768);
    CHECK_EQ_INT(backend.fakeDevice().volumeRight(), 32768);
    CHECK_EQ_INT(backend.volumeLeft(), 32768);
    CHECK_EQ_INT(backend.volumeRight(), 32768);

    CHECK(backend.setVolume(16384, 8192, &error));
    CHECK(error.empty());
    CHECK_EQ_INT(backend.fakeDevice().setVolumeCalls(), 2);
    CHECK_EQ_INT(backend.fakeDevice().volumeLeft(), 16384);
    CHECK_EQ_INT(backend.fakeDevice().volumeRight(), 8192);
    CHECK_EQ_INT(backend.volumeLeft(), 16384);
    CHECK_EQ_INT(backend.volumeRight(), 8192);

    error.clear();
    CHECK(!backend.setVolume(-1, 100, &error));
    CHECK(error.find("INVALID_VOLUME") != std::string::npos);
    CHECK(error.find("80260009") != std::string::npos);
    CHECK(!backend.setVolume(100, 32769, &error));
    CHECK(error.find("80260009") != std::string::npos);
    CHECK_EQ_INT(backend.fakeDevice().setVolumeCalls(), 2);
    CHECK_EQ_INT(backend.fakeDevice().volumeLeft(), 16384);
    CHECK_EQ_INT(backend.fakeDevice().volumeRight(), 8192);
    CHECK_EQ_INT(backend.volumeLeft(), 16384);
    CHECK_EQ_INT(backend.volumeRight(), 8192);
    CHECK_EQ_INT(backend.status().errors, 0);

    CHECK(backend.setVolume(0, 32768, &error));
    CHECK_EQ_INT(backend.fakeDevice().setVolumeCalls(), 3);
    CHECK_EQ_INT(backend.volumeLeft(), 0);
    CHECK_EQ_INT(backend.volumeRight(), 32768);
    CHECK_EQ_INT(backend.fakeDevice().volumeLeft(), 0);
    CHECK_EQ_INT(backend.fakeDevice().volumeRight(), 32768);

    // Device failure propagation: port closed behind the backend's back.
    const int32_t handle = backend.deviceHandle();
    CHECK_EQ_INT(backend.fakeDevice().close(handle), 0);
    error.clear();
    CHECK(!backend.setVolume(1, 1, &error));
    CHECK(error.find("INVALID_PORT") != std::string::npos);
    CHECK(error.find("80260003") != std::string::npos);
    CHECK_EQ_INT(backend.status().errors, 1);
    CHECK_EQ_INT(backend.lastDeviceError(), kPs4AudioOutErrorInvalidPort);
    CHECK_EQ_INT(backend.fakeDevice().setVolumeCalls(), 3);
    CHECK_EQ_INT(backend.volumeLeft(), 0);
    CHECK_EQ_INT(backend.volumeRight(), 32768);

    backend.close(); // drain skipped (never started); close reports INVALID_PORT once
    CHECK(!backend.status().open);
    CHECK_EQ_INT(backend.status().errors, 2);
    CHECK_EQ_INT(backend.lastDeviceError(), kPs4AudioOutErrorInvalidPort);
  }

  {
    Ps4AudioOutConfig cfg;
    cfg.applyHardwareVolume = false;
    cfg.volumeLeft = 20000;
    cfg.volumeRight = 10000;
    Ps4AudioOutBackend backend(cfg);
    std::string error;
    CHECK(backend.open(AudioSpec{48000, 2}, &constantQuarterCallback, nullptr, &error));
    CHECK_EQ_INT(backend.fakeDevice().setVolumeCalls(), 0);
    CHECK_EQ_INT(backend.fakeDevice().volumeLeft(), 32768);
    CHECK_EQ_INT(backend.fakeDevice().volumeRight(), 32768);
    CHECK_EQ_INT(backend.volumeLeft(), 32768);
    CHECK_EQ_INT(backend.volumeRight(), 32768);
    CHECK(backend.setVolume(20000, 10000, &error));
    CHECK_EQ_INT(backend.fakeDevice().setVolumeCalls(), 1);
    CHECK_EQ_INT(backend.fakeDevice().volumeLeft(), 20000);
    CHECK_EQ_INT(backend.fakeDevice().volumeRight(), 10000);
    backend.close();
  }

  {
    Ps4AudioOutBackend backend;
    std::string error;
    CHECK(!backend.setVolume(1, 1, &error)); // closed
    CHECK(error.find("not open") != std::string::npos);
  }
}

// ---------------------------------------------------------------------------
// 9. Close while running, idempotence, reopen
// ---------------------------------------------------------------------------

void testBackendStopCloseRestart() {
  Ps4AudioOutBackend backend;
  std::string error;
  CHECK(backend.open(AudioSpec{48000, 2}, &constantQuarterCallback, nullptr, &error));
  CHECK(backend.start());
  CHECK(backend.pumpBlock(&error));
  CHECK_EQ_INT(backend.fakeDevice().queuedFrames(), 1024);

  backend.close(); // stops, drains, closes port
  CHECK(!backend.status().open);
  CHECK(!backend.status().running);
  CHECK(!backend.isRunning());
  CHECK_EQ_INT(backend.fakeDevice().drainCalls(), 1);
  CHECK_EQ_INT(backend.fakeDevice().drainedFrames(), 1024);
  CHECK_EQ_INT(backend.fakeDevice().closeCalls(), 1);
  CHECK(!backend.fakeDevice().portOpen());
  CHECK_EQ_INT(backend.deviceHandle(), -1);
  CHECK_EQ_INT(backend.status().callbacks, 1);
  CHECK_EQ_INT(backend.status().framesRendered, 1024);
  CHECK_EQ_INT(backend.status().framesOutput, 1024);

  backend.close(); // idempotent
  CHECK_EQ_INT(backend.fakeDevice().closeCalls(), 1);
  error.clear();
  CHECK(!backend.pumpBlock(&error));
  CHECK(error.find("not open") != std::string::npos);

  // Reopen the same backend instance; per-session counters/stats reset.
  CHECK(backend.open(AudioSpec{48000, 2}, &constantQuarterCallback, nullptr, &error));
  const AudioBackendStatus reopened = backend.status();
  CHECK(reopened.open);
  CHECK(!reopened.running);
  CHECK_EQ_INT(reopened.callbacks, 0);
  CHECK_EQ_INT(reopened.framesRendered, 0);
  CHECK_EQ_INT(reopened.framesOutput, 0);
  CHECK_EQ_INT(reopened.underruns, 0);
  CHECK_EQ_INT(reopened.errors, 0);
  CHECK_EQ_INT(backend.lastDeviceError(), 0);
  CHECK_EQ_INT(backend.fakeDevice().queuedFrames(), 0);
  CHECK_EQ_INT(backend.fakeDevice().submittedBlocks(), 0);
  CHECK_EQ_INT(backend.fakeDevice().initCalls(), 1); // system init once per backend
  CHECK_EQ_INT(backend.fakeDevice().setVolumeCalls(), 1);
  CHECK(backend.start());
  CHECK(backend.pumpBlock(&error));
  CHECK_EQ_INT(backend.status().callbacks, 1);
  backend.stop();
  CHECK_EQ_INT(backend.fakeDevice().drainCalls(), 1);
  CHECK_EQ_INT(backend.fakeDevice().drainedFrames(), 1024);
  backend.close();
  CHECK_EQ_INT(backend.fakeDevice().closeCalls(), 1);

  // A new backend instance owns a fresh fake device and initializes it once.
  Ps4AudioOutBackend second;
  CHECK(second.open(AudioSpec{48000, 2}, &constantQuarterCallback, nullptr, &error));
  CHECK(second.fakeDevice().initialized());
  CHECK_EQ_INT(second.fakeDevice().initCalls(), 1);
  second.close();
}

// ---------------------------------------------------------------------------
// 10. Block-size matrix (256..2048 step 256)
// ---------------------------------------------------------------------------

struct RampContext {
  size_t expectedFrames = 0;
  size_t badFrames = 0;
  size_t calls = 0;
};

void rampCallback(void* user, float* out, size_t frames) {
  auto* ctx = static_cast<RampContext*>(user);
  ++ctx->calls;
  if (frames != ctx->expectedFrames) {
    ++ctx->badFrames;
  }
  for (size_t i = 0; i < frames; ++i) {
    const float value =
        static_cast<float>(static_cast<long long>((i * 3u + 1u) % 199u) - 99) / 100.0f;
    out[i * 2] = value;
    out[i * 2 + 1] = -value;
  }
}

void testBackendBlockSizeMatrix() {
  const size_t sizes[] = {256, 512, 768, 1024, 1280, 1536, 1792, 2048};
  for (size_t size : sizes) {
    Ps4AudioOutConfig cfg;
    cfg.blockFrames = size;
    Ps4AudioOutBackend backend(cfg);
    CHECK_EQ_INT(backend.info().preferredBlockFrames, size);
    RampContext ctx;
    ctx.expectedFrames = size;
    std::string error;
    CHECK(backend.open(AudioSpec{48000, 2}, &rampCallback, &ctx, &error));
    CHECK_EQ_INT(backend.fakeDevice().blockFrames(), size);
    CHECK_EQ_INT(backend.fakeDevice().queueCapacityFrames(), size * 4);
    CHECK(backend.start());
    CHECK(backend.pumpBlock(&error));
    CHECK_EQ_INT(ctx.calls, 1);
    CHECK_EQ_INT(ctx.badFrames, 0);
    CHECK_EQ_INT(backend.fakeDevice().queuedFrames(), size);
    CHECK_EQ_INT(backend.status().framesOutput, size);

    std::vector<int16_t> pcm(size * 2, 0);
    CHECK_EQ_INT(backend.fakeDevice().consumeFrames(pcm.data(), size), size);
    CHECK_EQ_INT(backend.fakeDevice().underrunEvents(), 0);
    CHECK_EQ_INT(backend.fakeDevice().consumedFrames(), size);
    for (size_t i = 0; i < size; ++i) {
      const float value =
          static_cast<float>(static_cast<long long>((i * 3u + 1u) % 199u) - 99) / 100.0f;
      CHECK_EQ_INT(pcm[i * 2], floatToPcm16(value));
      CHECK_EQ_INT(pcm[i * 2 + 1], floatToPcm16(-value));
    }
    backend.stop();
    CHECK_EQ_INT(backend.fakeDevice().drainCalls(), 1);
    backend.close();
  }
}

struct TestCase {
  const char* name;
  void (*function)();
};

const TestCase kTests[] = {
    {"ring_buffer_semantics", testRingBufferSemantics},
    {"fake_device_semantics", testFakeDeviceSemantics},
    {"constants_and_error_names", testConstantsAndErrorNames},
    {"backend_open_and_info", testBackendOpenAndInfo},
    {"backend_block_pcm_matches_mixer", testBackendBlockPcmMatchesMixer},
    {"backend_ring_overrun", testBackendRingOverrun},
    {"backend_underrun_and_drain", testBackendUnderrunAndDrain},
    {"backend_volume", testBackendVolume},
    {"backend_stop_close_restart", testBackendStopCloseRestart},
    {"backend_block_size_matrix", testBackendBlockSizeMatrix},
};

} // namespace

int main(int argc, char** argv) {
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--help") {
      std::cout << "usage: dg_ps4_audio_out_tests\n";
      return 0;
    }
  }
  std::cout << "dg_ps4_audio_out_tests (host deterministic fake backend)\n";

  int failedTests = 0;
  for (const TestCase& test : kTests) {
    const int checksBefore = gChecks;
    const int failuresBefore = gFailures;
    std::cout << "[ RUN      ] " << test.name << "\n";
    test.function();
    const int testChecks = gChecks - checksBefore;
    if (gFailures == failuresBefore) {
      std::cout << "[       OK ] " << test.name << " (" << testChecks << " checks)\n";
    } else {
      ++failedTests;
      std::cout << "[  FAILED  ] " << test.name << " (" << (gFailures - failuresBefore)
                << " failures / " << testChecks << " checks)\n";
    }
  }

  const int testCount = static_cast<int>(sizeof(kTests) / sizeof(kTests[0]));
  std::cout << "\nSummary: " << (testCount - failedTests) << "/" << testCount
            << " tests passed, " << gChecks << " checks, " << gFailures << " failures\n";
  return failedTests == 0 ? 0 : 1;
}
