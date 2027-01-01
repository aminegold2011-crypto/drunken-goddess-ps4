#include "dg/audio/audio_backend.hpp"
#include "dg/audio/audio_clip.hpp"
#include "dg/audio/audio_stream.hpp"
#include "dg/audio/audio_types.hpp"
#include "dg/audio/mixer.hpp"
#include "dg/audio/wav_backend.hpp"
#include "dg/audio/wav_io.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <iomanip>
#include <iostream>
#include <limits>
#include <memory>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

using namespace dg::audio;

namespace {

constexpr double kPi = 3.14159265358979323846;
constexpr double kSqrtHalf = 0.70710678118654752440;

int gChecks = 0;
int gFailures = 0;
std::string gOutDir = "test_output";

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
    message << actualExpr << " = " << std::setprecision(10) << actual << ", " << expectedExpr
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

std::string joinPath(const std::string& name) {
  return (std::filesystem::path(gOutDir) / name).string();
}

std::vector<uint8_t> readRawBytes(const std::string& path) {
  std::vector<uint8_t> bytes;
  std::FILE* file = std::fopen(path.c_str(), "rb");
  if (file == nullptr) {
    return bytes;
  }
  std::fseek(file, 0, SEEK_END);
  const long size = std::ftell(file);
  std::fseek(file, 0, SEEK_SET);
  if (size > 0) {
    bytes.resize(static_cast<size_t>(size));
    if (std::fread(bytes.data(), 1, bytes.size(), file) != bytes.size()) {
      bytes.clear();
    }
  }
  std::fclose(file);
  return bytes;
}

void writeRawBytes(const std::string& path, const void* data, size_t size) {
  std::FILE* file = std::fopen(path.c_str(), "wb");
  if (file != nullptr) {
    if (size > 0) {
      std::fwrite(data, 1, size, file);
    }
    std::fclose(file);
  }
}

uint32_t rawU32(const std::vector<uint8_t>& bytes, size_t offset) {
  if (offset + 4 > bytes.size()) {
    return 0;
  }
  return static_cast<uint32_t>(bytes[offset]) | (static_cast<uint32_t>(bytes[offset + 1]) << 8) |
         (static_cast<uint32_t>(bytes[offset + 2]) << 16) |
         (static_cast<uint32_t>(bytes[offset + 3]) << 24);
}

uint16_t rawU16(const std::vector<uint8_t>& bytes, size_t offset) {
  if (offset + 2 > bytes.size()) {
    return 0;
  }
  return static_cast<uint16_t>(static_cast<uint16_t>(bytes[offset]) |
                               (static_cast<uint16_t>(bytes[offset + 1]) << 8));
}

bool rawTagEquals(const std::vector<uint8_t>& bytes, size_t offset, const char* tag) {
  return offset + 4 <= bytes.size() && std::memcmp(bytes.data() + offset, tag, 4) == 0;
}

std::shared_ptr<const AudioClip> makeMonoClip(std::vector<float> frames, uint32_t rate = 48000) {
  return std::make_shared<const AudioClip>(std::move(frames), rate, static_cast<uint16_t>(1));
}

std::shared_ptr<const AudioClip> makeStereoClip(std::vector<float> interleaved,
                                                uint32_t rate = 48000) {
  return std::make_shared<const AudioClip>(std::move(interleaved), rate,
                                           static_cast<uint16_t>(2));
}

std::vector<float> stereoConstant(size_t frames, float left, float right) {
  std::vector<float> samples(frames * 2);
  for (size_t i = 0; i < frames; ++i) {
    samples[i * 2] = left;
    samples[i * 2 + 1] = right;
  }
  return samples;
}

std::vector<float> makeSineMono(size_t frames, double frequency, double amplitude,
                                uint32_t rate = 48000) {
  std::vector<float> samples(frames);
  for (size_t n = 0; n < frames; ++n) {
    samples[n] = static_cast<float>(amplitude * std::sin(2.0 * kPi * frequency *
                                                         static_cast<double>(n) /
                                                         static_cast<double>(rate)));
  }
  return samples;
}

std::vector<float> renderFloat(Mixer& mixer, size_t frames) {
  std::vector<float> out(frames * 2, 0.0f);
  mixer.renderFloat(out.data(), frames);
  return out;
}

std::vector<int16_t> renderPcm16(Mixer& mixer, size_t frames) {
  std::vector<int16_t> out(frames * 2, 0);
  mixer.renderInt16(out.data(), frames);
  return out;
}

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

void testFormatConversion() {
  CHECK_NEAR(clampSample(-2.5f), -1.0f, 0.0);
  CHECK_NEAR(clampSample(2.5f), 1.0f, 0.0);
  CHECK_NEAR(clampSample(0.25f), 0.25f, 0.0);
  CHECK_NEAR(clampSample(std::numeric_limits<float>::quiet_NaN()), 0.0f, 0.0);

  CHECK_EQ_INT(floatToPcm16(1.0f), 32767);
  CHECK_EQ_INT(floatToPcm16(-1.0f), -32767);
  CHECK_EQ_INT(floatToPcm16(2.0f), 32767);
  CHECK_EQ_INT(floatToPcm16(-2.0f), -32767);
  CHECK_EQ_INT(floatToPcm16(0.0f), 0);
  CHECK_EQ_INT(floatToPcm16(0.5f), 16384);
  CHECK_EQ_INT(floatToPcm16(-0.5f), -16384);
  CHECK_EQ_INT(floatToPcm16(0.25f), 8192);
  CHECK_EQ_INT(floatToPcm16(std::numeric_limits<float>::quiet_NaN()), 0);

  CHECK_NEAR(pcm16ToFloat(32767), 1.0f, 0.0);
  CHECK_NEAR(pcm16ToFloat(-32767), -1.0f, 0.0);
  CHECK_NEAR(pcm16ToFloat(0), 0.0f, 0.0);
  CHECK_NEAR(pcm16ToFloat(-32768), -1.0f, 0.0); // clamped

  const float input[6] = {-1.5f, -0.5f, 0.0f, 0.5f, 1.5f,
                          std::numeric_limits<float>::quiet_NaN()};
  int16_t pcm[6] = {};
  convertFloatToPcm16(input, pcm, 6);
  const int16_t expectedPcm[6] = {-32767, -16384, 0, 16384, 32767, 0};
  for (int i = 0; i < 6; ++i) {
    CHECK_EQ_INT(pcm[i], expectedPcm[i]);
  }
  float roundTrip[6] = {};
  convertPcm16ToFloat(pcm, roundTrip, 6);
  for (int i = 0; i < 6; ++i) {
    CHECK_NEAR(roundTrip[i], pcm16ToFloat(expectedPcm[i]), 0.0);
  }
  // Null/zero handling must not crash.
  convertFloatToPcm16(nullptr, pcm, 6);
  convertFloatToPcm16(input, nullptr, 6);
  convertPcm16ToFloat(nullptr, roundTrip, 6);
  convertPcm16ToFloat(pcm, nullptr, 6);

  CHECK(std::strcmp(sampleFormatName(SampleFormat::Float32), "float32") == 0);
  CHECK(std::strcmp(sampleFormatName(SampleFormat::Int16), "int16") == 0);
  const AudioSpec defaultSpec;
  const AudioSpec stereo48{48000, 2};
  const AudioSpec stereo441{44100, 2};
  CHECK(stereo48 == defaultSpec);
  CHECK(stereo48 != stereo441);
}

void testWavRoundTrip() {
  std::string err;
  const float samples[16] = {0.0f, 1.0f,    -1.0f,  0.25f,  -0.25f, 0.5f,  -0.5f, 0.123f,
                             1.5f, -1.5f,   0.0001f, -0.0001f, 0.75f, -0.75f, 0.333f, -0.333f};

  // --- PCM16 with exact header layout and size ---
  const std::string pcmPath = joinPath("test_roundtrip_pcm16.wav");
  CHECK(writeWavPcm16FromFloat(pcmPath, samples, 8, 48000, 2, &err));
  CHECK(err.empty());
  WavData pcmData;
  CHECK(readWavFile(pcmPath, pcmData, &err));
  CHECK_EQ_INT(pcmData.sampleRate, 48000);
  CHECK_EQ_INT(pcmData.channels, 2);
  CHECK(pcmData.sourceFormat == SampleFormat::Int16);
  CHECK_EQ_INT(pcmData.frameCount, 8);
  CHECK_EQ_INT(pcmData.samples.size(), 16);
  for (size_t i = 0; i < 16; ++i) {
    CHECK_NEAR(pcmData.samples[i], pcm16ToFloat(floatToPcm16(samples[i])), 0.0);
  }
  std::error_code ec;
  const uint64_t pcmSize = std::filesystem::file_size(pcmPath, ec);
  CHECK(!ec);
  CHECK_EQ_INT(pcmSize, 44 + 32);
  const std::vector<uint8_t> pcmBytes = readRawBytes(pcmPath);
  CHECK(rawTagEquals(pcmBytes, 0, "RIFF"));
  CHECK_EQ_INT(rawU32(pcmBytes, 4), 76 - 8);
  CHECK(rawTagEquals(pcmBytes, 8, "WAVE"));
  CHECK(rawTagEquals(pcmBytes, 12, "fmt "));
  CHECK_EQ_INT(rawU32(pcmBytes, 16), 16);
  CHECK_EQ_INT(rawU16(pcmBytes, 20), 1);      // PCM
  CHECK_EQ_INT(rawU16(pcmBytes, 22), 2);      // channels
  CHECK_EQ_INT(rawU32(pcmBytes, 24), 48000);  // sample rate
  CHECK_EQ_INT(rawU32(pcmBytes, 28), 192000); // byte rate
  CHECK_EQ_INT(rawU16(pcmBytes, 32), 4);      // block align
  CHECK_EQ_INT(rawU16(pcmBytes, 34), 16);     // bits per sample
  CHECK(rawTagEquals(pcmBytes, 36, "data"));
  CHECK_EQ_INT(rawU32(pcmBytes, 40), 32);

  // --- Float32 with fact chunk and 18-byte fmt chunk ---
  const std::string floatPath = joinPath("test_roundtrip_float32.wav");
  CHECK(writeWavFloat32(floatPath, samples, 8, 48000, 2, &err));
  WavData floatData;
  CHECK(readWavFile(floatPath, floatData, &err));
  CHECK_EQ_INT(floatData.sampleRate, 48000);
  CHECK_EQ_INT(floatData.channels, 2);
  CHECK(floatData.sourceFormat == SampleFormat::Float32);
  CHECK_EQ_INT(floatData.frameCount, 8);
  CHECK_EQ_INT(floatData.samples.size(), 16);
  for (size_t i = 0; i < 16; ++i) {
    CHECK(floatData.samples[i] == samples[i]); // bit-exact float pass-through
  }
  const uint64_t floatSize = std::filesystem::file_size(floatPath, ec);
  CHECK(!ec);
  CHECK_EQ_INT(floatSize, 58 + 64);
  const std::vector<uint8_t> floatBytes = readRawBytes(floatPath);
  CHECK(rawTagEquals(floatBytes, 0, "RIFF"));
  CHECK_EQ_INT(rawU32(floatBytes, 4), 122 - 8);
  CHECK(rawTagEquals(floatBytes, 12, "fmt "));
  CHECK_EQ_INT(rawU32(floatBytes, 16), 18);
  CHECK_EQ_INT(rawU16(floatBytes, 20), 3);   // IEEE float
  CHECK_EQ_INT(rawU16(floatBytes, 34), 32);  // bits per sample
  CHECK_EQ_INT(rawU16(floatBytes, 36), 0);   // cbSize
  CHECK(rawTagEquals(floatBytes, 38, "fact"));
  CHECK_EQ_INT(rawU32(floatBytes, 42), 4);
  CHECK_EQ_INT(rawU32(floatBytes, 46), 8); // fact frames
  CHECK(rawTagEquals(floatBytes, 50, "data"));
  CHECK_EQ_INT(rawU32(floatBytes, 54), 64);

  // --- Mono, zero-frame and format-mismatch handling ---
  const std::string monoPath = joinPath("test_roundtrip_mono.wav");
  const float monoFrames[3] = {0.25f, -0.5f, 0.75f};
  CHECK(writeWavPcm16FromFloat(monoPath, monoFrames, 3, 22050, 1, &err));
  WavData monoData;
  CHECK(readWavFile(monoPath, monoData, &err));
  CHECK_EQ_INT(monoData.sampleRate, 22050);
  CHECK_EQ_INT(monoData.channels, 1);
  CHECK_EQ_INT(monoData.frameCount, 3);
  CHECK_NEAR(monoData.samples[2], pcm16ToFloat(floatToPcm16(0.75f)), 0.0);

  const std::string emptyPath = joinPath("test_roundtrip_empty.wav");
  {
    WavStreamWriter writer;
    CHECK(writer.open(emptyPath, 48000, 2, SampleFormat::Int16, &err));
    CHECK(writer.finish(&err));
    CHECK(writer.isFinished());
    CHECK(writer.finish(&err)); // idempotent
  }
  WavData emptyData;
  CHECK(readWavFile(emptyPath, emptyData, &err));
  CHECK_EQ_INT(emptyData.frameCount, 0);
  CHECK(emptyData.samples.empty());

  const std::string mismatchPath = joinPath("test_writer_mismatch.wav");
  {
    WavStreamWriter writer;
    CHECK(writer.open(mismatchPath, 48000, 2, SampleFormat::Float32, &err));
    const int16_t dummy[2] = {1, 2};
    CHECK(!writer.writePcm16(dummy, 1, &err));
    CHECK(!err.empty());
    writer.close();
  }

  // --- Failure paths ---
  WavData missing;
  CHECK(!readWavFile(joinPath("does_not_exist.wav"), missing, &err));
  CHECK(!err.empty());
  const std::string badPath = joinPath("test_bad.wav");
  const char* garbage = "this is not a RIFF/WAVE file";
  writeRawBytes(badPath, garbage, std::strlen(garbage));
  CHECK(!readWavFile(badPath, missing, &err));
  CHECK(!err.empty());
  CHECK(!writeWavPcm16FromFloat(joinPath("missing_subdir/out.wav"), samples, 1, 48000, 2, &err));
  CHECK(!err.empty());
}

void testOneShotCenter() {
  auto clip = makeMonoClip(std::vector<float>(100, 0.5f));
  Mixer mixer;
  const VoiceHandle handle = mixer.addOneShot(clip, {BusId::SFX, 1.0f, 0.0f, false});
  CHECK(handle != kInvalidVoiceHandle);
  CHECK_EQ_INT(mixer.activeVoiceCount(), 1);
  CHECK(mixer.isVoiceActive(handle));

  const double expected = 0.5 * kSqrtHalf;
  const std::vector<float> out = renderFloat(mixer, 120);
  for (size_t n = 0; n < 100; ++n) {
    CHECK_NEAR(out[n * 2], expected, 1e-6);
    CHECK_NEAR(out[n * 2 + 1], expected, 1e-6);
  }
  for (size_t n = 100; n < 120; ++n) {
    CHECK_NEAR(out[n * 2], 0.0f, 0.0);
    CHECK_NEAR(out[n * 2 + 1], 0.0f, 0.0);
  }
  CHECK(!mixer.isVoiceActive(handle));
  CHECK_EQ_INT(mixer.activeVoiceCount(), 0);
  CHECK_EQ_INT(mixer.stats().voicesStarted, 1);
  CHECK_EQ_INT(mixer.stats().voicesFinished, 1);
  CHECK_EQ_INT(mixer.stats().framesRendered, 120);

  // Voice ending exactly on the last frame of a render must already be inactive.
  const VoiceHandle second = mixer.addOneShot(clip);
  const std::vector<float> exact = renderFloat(mixer, 100);
  CHECK(!mixer.isVoiceActive(second));
  CHECK_NEAR(exact[198], expected, 1e-6);
  CHECK_NEAR(exact[199], expected, 1e-6);
  CHECK_EQ_INT(mixer.stats().voicesFinished, 2);
}

void testPanLaws() {
  auto mono = makeMonoClip(std::vector<float>(8, 0.4f));
  {
    Mixer mixer;
    mixer.addOneShot(mono, {BusId::SFX, 0.5f, -1.0f, false});
    const std::vector<float> out = renderFloat(mixer, 1);
    CHECK_NEAR(out[0], 0.2, 1e-6);
    CHECK_NEAR(out[1], 0.0, 1e-6);
  }
  {
    Mixer mixer;
    mixer.addOneShot(mono, {BusId::SFX, 0.5f, 0.0f, false});
    const std::vector<float> out = renderFloat(mixer, 1);
    CHECK_NEAR(out[0], 0.2 * kSqrtHalf, 1e-6);
    CHECK_NEAR(out[1], 0.2 * kSqrtHalf, 1e-6);
  }
  {
    Mixer mixer;
    mixer.addOneShot(mono, {BusId::SFX, 0.5f, 1.0f, false});
    const std::vector<float> out = renderFloat(mixer, 1);
    CHECK_NEAR(out[0], 0.0, 1e-6);
    CHECK_NEAR(out[1], 0.2, 1e-6);
  }
  {
    Mixer mixer;
    mixer.addOneShot(mono, {BusId::SFX, 0.5f, 0.5f, false});
    const std::vector<float> out = renderFloat(mixer, 1);
    const double angle = (0.5 + 1.0) * kPi / 4.0;
    CHECK_NEAR(out[0], 0.2 * std::cos(angle), 1e-6);
    CHECK_NEAR(out[1], 0.2 * std::sin(angle), 1e-6);
  }

  auto stereo = makeStereoClip(stereoConstant(4, 0.25f, 0.75f));
  struct BalanceCase {
    float pan;
    double left;
    double right;
  };
  const BalanceCase cases[] = {
      {0.0f, 0.125, 0.375},
      {0.5f, 0.0625, 0.375},
      {-0.5f, 0.125, 0.1875},
      {1.0f, 0.0, 0.375},
      {-1.0f, 0.125, 0.0},
  };
  for (const BalanceCase& c : cases) {
    Mixer mixer;
    mixer.addOneShot(stereo, {BusId::SFX, 0.5f, c.pan, false});
    const std::vector<float> out = renderFloat(mixer, 1);
    CHECK_NEAR(out[0], c.left, 1e-6);
    CHECK_NEAR(out[1], c.right, 1e-6);
  }

  // Live voice controls and clamping.
  auto clip = makeStereoClip(stereoConstant(20, 0.4f, 0.8f));
  Mixer mixer;
  const VoiceHandle handle = mixer.addOneShot(clip, {BusId::SFX, 1.0f, 0.0f, false});
  CHECK(mixer.setVoicePan(handle, 5.0f));
  {
    const std::vector<float> out = renderFloat(mixer, 1);
    CHECK_NEAR(out[0], 0.0, 1e-6);
    CHECK_NEAR(out[1], 0.8, 1e-6);
  }
  CHECK(mixer.setVoicePan(handle, -5.0f));
  {
    const std::vector<float> out = renderFloat(mixer, 1);
    CHECK_NEAR(out[0], 0.4, 1e-6);
    CHECK_NEAR(out[1], 0.0, 1e-6);
  }
  CHECK(mixer.setVoiceVolume(handle, -2.0f));
  CHECK(mixer.setVoicePan(handle, 0.0f));
  {
    const std::vector<float> out = renderFloat(mixer, 1);
    CHECK_NEAR(out[0], 0.0, 0.0);
    CHECK_NEAR(out[1], 0.0, 0.0);
  }
  CHECK(mixer.setVoiceVolume(handle, 0.5f));
  {
    const std::vector<float> out = renderFloat(mixer, 1);
    CHECK_NEAR(out[0], 0.2, 1e-6);
    CHECK_NEAR(out[1], 0.4, 1e-6);
  }
  CHECK(mixer.setVoiceVolume(handle, 10.0f)); // clamped to kMaxGain (4.0), then output clipped
  {
    const std::vector<float> out = renderFloat(mixer, 1);
    CHECK_NEAR(out[0], 1.0, 0.0);
    CHECK_NEAR(out[1], 1.0, 0.0);
  }
  CHECK(!mixer.setVoicePan(kInvalidVoiceHandle, 0.0f));
  CHECK(!mixer.setVoiceVolume(handle + 999, 1.0f));
  CHECK(!mixer.setVoiceLoop(handle + 999, true));
  CHECK(!mixer.stopVoice(handle + 999));
}

void testLoopAndStreaming() {
  // Clip loop on/off behavior.
  auto loopClip = makeStereoClip({0.1f, 0.1f, 0.2f, 0.2f, 0.3f, 0.3f, 0.4f, 0.4f});
  {
    Mixer mixer;
    const VoiceHandle handle = mixer.addOneShot(loopClip, {BusId::BGM, 1.0f, 0.0f, true});
    CHECK(handle != kInvalidVoiceHandle);
    const float ramp[4] = {0.1f, 0.2f, 0.3f, 0.4f};
    const std::vector<float> out = renderFloat(mixer, 10);
    for (size_t n = 0; n < 10; ++n) {
      CHECK_NEAR(out[n * 2], ramp[n % 4], 1e-7);
      CHECK_NEAR(out[n * 2 + 1], ramp[n % 4], 1e-7);
    }
    CHECK(mixer.isVoiceActive(handle));
    CHECK_EQ_INT(mixer.stats().voicesFinished, 0);
    CHECK(mixer.setVoiceLoop(handle, false));
    const std::vector<float> tail = renderFloat(mixer, 4);
    // Position after 10 frames is 10 mod 4 = 2 -> remaining frames index 2, 3 then done.
    CHECK_NEAR(tail[0], 0.3f, 1e-7);
    CHECK_NEAR(tail[1], 0.3f, 1e-7);
    CHECK_NEAR(tail[2], 0.4f, 1e-7);
    CHECK_NEAR(tail[3], 0.4f, 1e-7);
    CHECK_NEAR(tail[4], 0.0f, 0.0);
    CHECK_NEAR(tail[5], 0.0f, 0.0);
    CHECK_NEAR(tail[6], 0.0f, 0.0);
    CHECK_NEAR(tail[7], 0.0f, 0.0);
    CHECK(!mixer.isVoiceActive(handle));
    CHECK_EQ_INT(mixer.stats().voicesFinished, 1);
  }

  // Streaming voice (3-frame partial reads) must match one-shot playback sample-for-sample.
  {
    const size_t frames = 200;
    std::vector<float> interleaved(frames * 2);
    for (size_t n = 0; n < frames; ++n) {
      interleaved[n * 2] =
          static_cast<float>(0.4 * std::sin(2.0 * kPi * 440.0 * static_cast<double>(n) / 48000.0));
      interleaved[n * 2 + 1] =
          static_cast<float>(0.3 * std::sin(2.0 * kPi * 660.0 * static_cast<double>(n) / 48000.0));
    }
    auto clip = makeStereoClip(interleaved);
    Mixer clipMixer;
    Mixer streamMixer;
    const VoiceHandle clipHandle = clipMixer.addOneShot(clip, {BusId::SFX, 0.75f, 0.2f, false});
    auto stream = std::make_shared<MemoryAudioStream>(clip, 3);
    const VoiceHandle streamHandle =
        streamMixer.addStreaming(stream, {BusId::SFX, 0.75f, 0.2f, false});
    CHECK(clipHandle != kInvalidVoiceHandle);
    CHECK(streamHandle != kInvalidVoiceHandle);
    const std::vector<float> clipOut = renderFloat(clipMixer, 260);
    const std::vector<float> streamOut = renderFloat(streamMixer, 260);
    for (size_t i = 0; i < clipOut.size(); ++i) {
      CHECK_NEAR(streamOut[i], clipOut[i], 1e-6);
    }
    double peak = 0.0;
    for (float v : streamOut) {
      peak = std::max(peak, std::fabs(static_cast<double>(v)));
    }
    CHECK(peak > 0.1);
    CHECK(!clipMixer.isVoiceActive(clipHandle));
    CHECK(!streamMixer.isVoiceActive(streamHandle));
    CHECK_EQ_INT(stream->rewindCount(), 0);
    CHECK_EQ_INT(streamMixer.stats().voicesFinished, 1);
  }

  // Streaming loop across EOF uses rewind() for seamless wrapping.
  {
    std::vector<float> rampData;
    for (int i = 1; i <= 5; ++i) {
      rampData.push_back(0.1f * static_cast<float>(i));
      rampData.push_back(0.1f * static_cast<float>(i));
    }
    auto rampClip = makeStereoClip(rampData);
    auto stream = std::make_shared<MemoryAudioStream>(rampClip, 2); // 2-frame partial reads
    Mixer mixer;
    const VoiceHandle handle =
        mixer.addStreaming(stream, {BusId::BGM, 1.0f, 0.0f, true});
    CHECK(handle != kInvalidVoiceHandle);
    const std::vector<float> out = renderFloat(mixer, 12);
    for (size_t n = 0; n < 12; ++n) {
      const double expected = 0.1 * static_cast<double>((n % 5) + 1);
      CHECK_NEAR(out[n * 2], expected, 1e-6);
      CHECK_NEAR(out[n * 2 + 1], expected, 1e-6);
    }
    CHECK(mixer.isVoiceActive(handle));
    CHECK(stream->rewindCount() >= 2);
    CHECK_EQ_INT(mixer.stats().voicesFinished, 0);
    CHECK(mixer.stopVoice(handle));
    CHECK_EQ_INT(mixer.stats().voicesFinished, 1);
  }

  // Non-seekable streaming source: loop flag cannot wrap, voice terminates at EOF.
  {
    class OneWayStream final : public AudioStream {
    public:
      explicit OneWayStream(std::shared_ptr<const AudioClip> clip) : clip_(std::move(clip)) {}
      uint32_t sampleRate() const noexcept override { return clip_->sampleRate(); }
      uint16_t channels() const noexcept override { return clip_->channels(); }
      size_t readFrames(float* dst, size_t frameCount) noexcept override {
        if (dst == nullptr || frameCount == 0 || position_ >= clip_->frameCount()) {
          return 0;
        }
        const size_t count = std::min(frameCount, clip_->frameCount() - position_);
        const size_t channels = static_cast<size_t>(clip_->channels());
        std::memcpy(dst, clip_->data() + position_ * channels,
                    count * channels * sizeof(float));
        position_ += count;
        return count;
      }

    private:
      std::shared_ptr<const AudioClip> clip_;
      size_t position_ = 0;
    };

    auto clip = makeStereoClip({0.1f, 0.1f, 0.2f, 0.2f, 0.3f, 0.3f});
    auto stream = std::make_shared<OneWayStream>(clip);
    CHECK(!stream->rewind());
    Mixer mixer;
    const VoiceHandle handle = mixer.addStreaming(stream, {BusId::BGM, 1.0f, 0.0f, true});
    CHECK(handle != kInvalidVoiceHandle);
    const std::vector<float> out = renderFloat(mixer, 8);
    const float expected[3] = {0.1f, 0.2f, 0.3f};
    for (size_t n = 0; n < 3; ++n) {
      CHECK_NEAR(out[n * 2], expected[n], 1e-6);
      CHECK_NEAR(out[n * 2 + 1], expected[n], 1e-6);
    }
    for (size_t n = 3; n < 8; ++n) {
      CHECK_NEAR(out[n * 2], 0.0, 1e-6);
      CHECK_NEAR(out[n * 2 + 1], 0.0, 1e-6);
    }
    CHECK(!mixer.isVoiceActive(handle));
    CHECK_EQ_INT(mixer.stats().voicesFinished, 1);
  }
}

void testSampleRateConversion() {
  // 96 kHz source -> 48 kHz mixer: step = 2 source frames per output frame.
  {
    auto clip = makeStereoClip({0.1f, 0.1f, 0.2f, 0.2f, 0.3f, 0.3f, 0.4f, 0.4f, 0.5f, 0.5f},
                               96000);
    Mixer mixer;
    const VoiceHandle handle = mixer.addOneShot(clip);
    const std::vector<float> out = renderFloat(mixer, 6);
    const float expected[3] = {0.1f, 0.3f, 0.5f};
    for (size_t n = 0; n < 3; ++n) {
      CHECK_NEAR(out[n * 2], expected[n], 1e-6);
      CHECK_NEAR(out[n * 2 + 1], expected[n], 1e-6);
    }
    for (size_t n = 3; n < 6; ++n) {
      CHECK_NEAR(out[n * 2], 0.0, 0.0);
      CHECK_NEAR(out[n * 2 + 1], 0.0, 0.0);
    }
    CHECK(!mixer.isVoiceActive(handle));
  }

  // 24 kHz source -> 48 kHz mixer: step = 0.5 with linear interpolation (8 output frames).
  {
    auto clip = makeStereoClip({0.1f, 0.1f, 0.2f, 0.2f, 0.3f, 0.3f, 0.4f, 0.4f}, 24000);
    const float expected[8] = {0.1f, 0.15f, 0.2f, 0.25f, 0.3f, 0.35f, 0.4f, 0.4f};
    Mixer oneShotMixer;
    const VoiceHandle handle = oneShotMixer.addOneShot(clip);
    const std::vector<float> out = renderFloat(oneShotMixer, 10);
    for (size_t n = 0; n < 8; ++n) {
      CHECK_NEAR(out[n * 2], expected[n], 1e-6);
      CHECK_NEAR(out[n * 2 + 1], expected[n], 1e-6);
    }
    for (size_t n = 8; n < 10; ++n) {
      CHECK_NEAR(out[n * 2], 0.0, 0.0);
      CHECK_NEAR(out[n * 2 + 1], 0.0, 0.0);
    }
    CHECK(!oneShotMixer.isVoiceActive(handle));

    // Streaming path must produce identical resampled output.
    auto stream = std::make_shared<MemoryAudioStream>(clip, 3);
    Mixer streamMixer;
    streamMixer.addStreaming(stream);
    const std::vector<float> streamOut = renderFloat(streamMixer, 10);
    for (size_t i = 0; i < out.size(); ++i) {
      CHECK_NEAR(streamOut[i], out[i], 1e-6);
    }
  }
}

void testBusRoutingAndGains() {
  CHECK(std::strcmp(busName(BusId::Master), "Master") == 0);
  CHECK(std::strcmp(busName(BusId::BGM), "BGM") == 0);
  CHECK(std::strcmp(busName(BusId::SFX), "SFX") == 0);
  CHECK(std::strcmp(busName(BusId::Voice), "Voice") == 0);
  CHECK(std::strcmp(busName(BusId::UI), "UI") == 0);
  CHECK(std::strcmp(busName(BusId::Count), "Invalid") == 0);
  CHECK(isValidBus(BusId::Master));
  CHECK(isValidBus(BusId::UI));
  CHECK(!isValidBus(BusId::Count));
  CHECK_EQ_INT(busIndex(BusId::Voice), 3);
  CHECK_EQ_INT(kBusCount, 5);

  auto clip = makeStereoClip(stereoConstant(1000, 0.5f, 0.25f));
  Mixer mixer;
  CHECK_NEAR(mixer.busVolume(BusId::Master), 1.0f, 0.0);
  CHECK_NEAR(mixer.busVolume(BusId::BGM), 1.0f, 0.0);
  CHECK(!mixer.busMuted(BusId::SFX));
  mixer.setBusVolume(BusId::BGM, 0.8f);
  mixer.setBusVolume(BusId::SFX, 0.5f);
  mixer.setBusVolume(BusId::Voice, 1.0f);
  mixer.setBusVolume(BusId::UI, 0.2f);

  const VoiceHandle bgm = mixer.addOneShot(clip, {BusId::BGM, 0.5f, 0.0f, false});
  const VoiceHandle sfx = mixer.addOneShot(clip, {BusId::SFX, 0.25f, 0.0f, false});
  const VoiceHandle voice = mixer.addOneShot(clip, {BusId::Voice, 0.1f, 0.0f, false});
  const VoiceHandle ui = mixer.addOneShot(clip, {BusId::UI, 0.2f, 0.0f, false});
  CHECK(bgm != kInvalidVoiceHandle);
  CHECK(sfx != kInvalidVoiceHandle);
  CHECK(voice != kInvalidVoiceHandle);
  CHECK(ui != kInvalidVoiceHandle);
  CHECK_EQ_INT(mixer.activeVoiceCount(), 4);
  CHECK_EQ_INT(mixer.stats().peakActiveVoices, 4);

  const double weighted = 0.5 * 0.8 + 0.25 * 0.5 + 0.1 * 1.0 + 0.2 * 0.2; // 0.665
  {
    const std::vector<float> out = renderFloat(mixer, 4);
    for (size_t n = 0; n < 4; ++n) {
      CHECK_NEAR(out[n * 2], 0.5 * weighted, 1e-6);
      CHECK_NEAR(out[n * 2 + 1], 0.25 * weighted, 1e-6);
    }
  }
  // Mute BGM: remove its 0.4 contribution.
  mixer.setBusMuted(BusId::BGM, true);
  CHECK(mixer.busMuted(BusId::BGM));
  const double withoutBgm = weighted - 0.5 * 0.8; // 0.265
  {
    const std::vector<float> out = renderFloat(mixer, 4);
    CHECK_NEAR(out[0], 0.5 * withoutBgm, 1e-6);
    CHECK_NEAR(out[1], 0.25 * withoutBgm, 1e-6);
  }
  // Unmute restores the original gain.
  mixer.setBusMuted(BusId::BGM, false);
  {
    const std::vector<float> out = renderFloat(mixer, 4);
    CHECK_NEAR(out[0], 0.5 * weighted, 1e-6);
  }
  // Bus gain clamping: negative -> 0, oversized -> kMaxGain (4.0).
  mixer.setBusVolume(BusId::BGM, -1.0f);
  CHECK_NEAR(mixer.busVolume(BusId::BGM), 0.0f, 0.0);
  {
    const std::vector<float> out = renderFloat(mixer, 4);
    CHECK_NEAR(out[0], 0.5 * withoutBgm, 1e-6);
  }
  mixer.setBusVolume(BusId::BGM, 100.0f);
  CHECK_NEAR(mixer.busVolume(BusId::BGM), kMaxGain, 0.0);
  {
    const double sum = 0.5 * kMaxGain + 0.25 * 0.5 + 0.1 * 1.0 + 0.2 * 0.2; // 2.265
    const std::vector<float> out = renderFloat(mixer, 4);
    CHECK_NEAR(out[0], 1.0, 0.0); // 0.5 * 2.265 = 1.1325 -> clipped
    CHECK_NEAR(out[1], 0.25 * sum, 1e-6);
  }
  // Master gain scales the sum of all buses once.
  mixer.setBusVolume(BusId::BGM, 0.0f);
  mixer.setBusVolume(BusId::Master, 0.5f);
  {
    const std::vector<float> out = renderFloat(mixer, 4);
    CHECK_NEAR(out[0], 0.5 * withoutBgm * 0.5, 1e-6);
    CHECK_NEAR(out[1], 0.25 * withoutBgm * 0.5, 1e-6);
  }
  mixer.setBusMuted(BusId::Master, true);
  {
    const std::vector<float> out = renderFloat(mixer, 4);
    CHECK_NEAR(out[0], 0.0, 0.0);
    CHECK_NEAR(out[1], 0.0, 0.0);
  }

  // Voice routed directly to Master receives Master gain exactly once.
  {
    auto shortClip = makeStereoClip(stereoConstant(10, 0.4f, 0.2f));
    Mixer direct;
    direct.setBusVolume(BusId::Master, 0.5f);
    direct.setBusVolume(BusId::SFX, 0.25f);
    direct.addOneShot(shortClip, {BusId::Master, 1.0f, 0.0f, false});
    direct.addOneShot(shortClip, {BusId::SFX, 1.0f, 0.0f, false});
    const std::vector<float> out = renderFloat(direct, 1);
    CHECK_NEAR(out[0], 0.4 * 0.5 + 0.4 * 0.25 * 0.5, 1e-6); // 0.25
    CHECK_NEAR(out[1], 0.2 * 0.5 + 0.2 * 0.25 * 0.5, 1e-6); // 0.125
  }

  // Invalid bus ids are ignored safely.
  const BusId bogus = static_cast<BusId>(99);
  Mixer invalidBusMixer;
  invalidBusMixer.setBusVolume(bogus, 1.0f);
  CHECK_NEAR(invalidBusMixer.busVolume(bogus), 0.0f, 0.0);
  CHECK(invalidBusMixer.busMuted(bogus));
  invalidBusMixer.setBusMuted(bogus, false);
  CHECK(invalidBusMixer.busMuted(bogus));
  CHECK(invalidBusMixer.addOneShot(clip, {bogus, 1.0f, 0.0f, false}) == kInvalidVoiceHandle);
}

void testInt16AndClipping() {
  auto loud = makeStereoClip(stereoConstant(4, 1.5f, -1.5f));
  Mixer floatMixer;
  floatMixer.addOneShot(loud, {BusId::Master, 1.0f, 0.0f, false});
  floatMixer.addOneShot(loud, {BusId::Master, 1.0f, 0.0f, false});
  const std::vector<float> outF = renderFloat(floatMixer, 4);
  for (size_t n = 0; n < 4; ++n) {
    CHECK_NEAR(outF[n * 2], 1.0f, 0.0);
    CHECK_NEAR(outF[n * 2 + 1], -1.0f, 0.0);
  }
  Mixer pcmMixer;
  pcmMixer.addOneShot(loud, {BusId::Master, 1.0f, 0.0f, false});
  pcmMixer.addOneShot(loud, {BusId::Master, 1.0f, 0.0f, false});
  const std::vector<int16_t> outI = renderPcm16(pcmMixer, 4);
  for (size_t n = 0; n < 4; ++n) {
    CHECK_EQ_INT(outI[n * 2], 32767);
    CHECK_EQ_INT(outI[n * 2 + 1], -32767);
  }

  // 0.4 + 0.4 = 0.8 -> 26214; -0.8 -> -26214. int16 render equals quantized float render.
  auto p04 = makeStereoClip(stereoConstant(4, 0.4f, -0.4f));
  Mixer mixedFloat;
  Mixer mixedPcm;
  for (int i = 0; i < 2; ++i) {
    mixedFloat.addOneShot(p04, {BusId::SFX, 1.0f, 0.0f, false});
    mixedPcm.addOneShot(p04, {BusId::SFX, 1.0f, 0.0f, false});
  }
  const std::vector<float> floatSamples = renderFloat(mixedFloat, 4);
  const std::vector<int16_t> pcmSamples = renderPcm16(mixedPcm, 4);
  CHECK_EQ_INT(pcmSamples[0], 26214);
  CHECK_EQ_INT(pcmSamples[1], -26214);
  for (size_t i = 0; i < floatSamples.size(); ++i) {
    CHECK_EQ_INT(pcmSamples[i], floatToPcm16(floatSamples[i]));
  }
}

void buildDeterministicMix(Mixer& mixer) {
  std::vector<float> rampA(500 * 2);
  for (size_t n = 0; n < 500; ++n) {
    rampA[n * 2] = 0.001f * static_cast<float>(n);
    rampA[n * 2 + 1] = -0.0005f * static_cast<float>(n);
  }
  auto clipA = makeStereoClip(std::move(rampA));
  auto clipB = makeMonoClip(makeSineMono(300, 440.0, 0.35));
  auto clipC = makeStereoClip({0.1f, 0.1f, 0.2f, 0.2f, 0.3f, 0.3f, 0.4f, 0.4f, 0.5f, 0.5f});
  auto clipD = makeMonoClip(std::vector<float>(77, 0.1f));

  mixer.setBusVolume(BusId::Master, 0.8f);
  mixer.setBusVolume(BusId::BGM, 0.9f);
  mixer.setBusVolume(BusId::SFX, 0.7f);
  mixer.setBusVolume(BusId::Voice, 0.8f);
  mixer.setBusVolume(BusId::UI, 0.5f);
  mixer.addOneShot(clipA, {BusId::BGM, 0.6f, 0.0f, false});
  mixer.addOneShot(clipB, {BusId::SFX, 0.8f, -0.3f, false});
  mixer.addOneShot(clipC, {BusId::Voice, 0.4f, 0.4f, true});
  mixer.addOneShot(clipD, {BusId::UI, 0.5f, 0.25f, false});
}

void testBlockInvariance() {
  const size_t totalFrames = 400;
  const size_t chunks[] = {1, 7, 13, 64, 127, 88, 100};
  CHECK_EQ_INT(1 + 7 + 13 + 64 + 127 + 88 + 100, totalFrames);

  Mixer wholeMixer;
  buildDeterministicMix(wholeMixer);
  const std::vector<float> whole = renderFloat(wholeMixer, totalFrames);
  double peak = 0.0;
  for (float v : whole) {
    peak = std::max(peak, std::fabs(static_cast<double>(v)));
  }
  CHECK(peak > 0.05);
  CHECK(peak <= 1.0);

  Mixer chunkedMixer;
  buildDeterministicMix(chunkedMixer);
  std::vector<float> chunked;
  chunked.reserve(totalFrames * 2);
  for (size_t chunk : chunks) {
    const std::vector<float> block = renderFloat(chunkedMixer, chunk);
    chunked.insert(chunked.end(), block.begin(), block.end());
  }
  CHECK_EQ_INT(chunked.size(), whole.size());
  for (size_t i = 0; i < whole.size(); ++i) {
    CHECK_NEAR(chunked[i], whole[i], 0.0); // per-frame mixing is independent of block split
  }

  Mixer wholePcmMixer;
  buildDeterministicMix(wholePcmMixer);
  const std::vector<int16_t> wholePcm = renderPcm16(wholePcmMixer, totalFrames);
  Mixer chunkedPcmMixer;
  buildDeterministicMix(chunkedPcmMixer);
  std::vector<int16_t> chunkedPcm;
  chunkedPcm.reserve(totalFrames * 2);
  for (size_t chunk : chunks) {
    const std::vector<int16_t> block = renderPcm16(chunkedPcmMixer, chunk);
    chunkedPcm.insert(chunkedPcm.end(), block.begin(), block.end());
  }
  for (size_t i = 0; i < wholePcm.size(); ++i) {
    CHECK_EQ_INT(chunkedPcm[i], wholePcm[i]);
    CHECK_EQ_INT(wholePcm[i], floatToPcm16(whole[i]));
  }
}

// Reference mix for the offline WAV backend (0.5 s, 24000 frames at 48 kHz).
constexpr size_t kReferenceFrames = 24000;
constexpr size_t kUiEndFrame = 2400;

void buildReferenceMix(Mixer& mixer) {
  std::vector<float> bgm(kReferenceFrames * 2);
  for (size_t n = 0; n < kReferenceFrames; ++n) {
    const double t = static_cast<double>(n) / 48000.0;
    bgm[n * 2] = static_cast<float>(0.25 * std::sin(2.0 * kPi * 220.0 * t));
    bgm[n * 2 + 1] = static_cast<float>(0.20 * std::sin(2.0 * kPi * 330.0 * t));
  }
  auto bgmClip = makeStereoClip(std::move(bgm));
  auto sfxClip = makeMonoClip(makeSineMono(12000, 660.0, 0.5));
  auto voiceClip = makeMonoClip(makeSineMono(16000, 440.0, 0.4));
  auto uiClip = makeMonoClip(makeSineMono(kUiEndFrame, 880.0, 0.3));

  mixer.setBusVolume(BusId::Master, 0.8f);
  mixer.setBusVolume(BusId::BGM, 0.7f);
  mixer.setBusVolume(BusId::SFX, 0.9f);
  mixer.setBusVolume(BusId::Voice, 1.0f);
  mixer.setBusVolume(BusId::UI, 0.6f);

  mixer.addOneShot(bgmClip, {BusId::BGM, 1.0f, 0.0f, true});
  mixer.addOneShot(sfxClip, {BusId::SFX, 0.5f, -0.25f, false});
  auto voiceStream = std::make_shared<MemoryAudioStream>(voiceClip, 500);
  mixer.addStreaming(voiceStream, {BusId::Voice, 0.4f, 0.25f, false});
  mixer.addOneShot(uiClip, {BusId::UI, 0.5f, 0.0f, false});
}

void expectedReferenceFrame(size_t n, double& outL, double& outR) {
  const double t = static_cast<double>(n) / 48000.0;
  const double bgmL = 0.25 * std::sin(2.0 * kPi * 220.0 * t);
  const double bgmR = 0.20 * std::sin(2.0 * kPi * 330.0 * t);

  const double sfxBase = 0.5 * std::sin(2.0 * kPi * 660.0 * t) * 0.5;
  const double sfxAngle = (1.0 - 0.25) * kPi / 4.0;
  const double sfxL = sfxBase * std::cos(sfxAngle);
  const double sfxR = sfxBase * std::sin(sfxAngle);

  const double voiceBase = 0.4 * std::sin(2.0 * kPi * 440.0 * t) * 0.4;
  const double voiceAngle = (1.0 + 0.25) * kPi / 4.0;
  const double voiceL = voiceBase * std::cos(voiceAngle);
  const double voiceR = voiceBase * std::sin(voiceAngle);

  const double uiBase = 0.3 * std::sin(2.0 * kPi * 880.0 * t) * 0.5;
  const double uiL = uiBase * kSqrtHalf;
  const double uiR = uiBase * kSqrtHalf;

  const double sumL = bgmL * 0.7 + sfxL * 0.9 + voiceL * 1.0 + uiL * 0.6;
  const double sumR = bgmR * 0.7 + sfxR * 0.9 + voiceR * 1.0 + uiR * 0.6;
  outL = clampSample(static_cast<float>(sumL * 0.8));
  outR = clampSample(static_cast<float>(sumR * 0.8));
}

void renderCallback(void* user, float* interleavedStereo, size_t frames) {
  static_cast<Mixer*>(user)->renderFloat(interleavedStereo, frames);
}

void testOfflineWavBackend() {
  const AudioSpec spec{48000, 2};
  std::string err;

  // ---- PCM16 reference output through WavFileBackend ----
  const std::string int16Path = joinPath("reference_mix_int16.wav");
  WavFileBackendConfig config;
  config.path = int16Path;
  config.format = SampleFormat::Int16;
  config.spec = spec;
  config.blockFrames = 256;
  WavFileBackend backend(config);
  const AudioBackendInfo info = backend.info();
  CHECK(std::string(info.name) == "wav-file");
  CHECK(info.kind == BackendKind::OfflineFile);
  CHECK(info.spec == spec);
  CHECK_EQ_INT(info.preferredBlockFrames, 256);
  CHECK(info.outputFormat == SampleFormat::Int16);
  CHECK(!info.realtime);

  CHECK(!backend.start()); // before open
  Mixer backendMixer;
  buildReferenceMix(backendMixer);
  CHECK(!backend.open(spec, nullptr, &backendMixer, &err));
  CHECK(!err.empty());
  CHECK(backend.open(spec, &renderCallback, &backendMixer, &err));
  CHECK(err.empty());
  {
    const AudioBackendStatus st = backend.status();
    CHECK(st.open);
    CHECK(!st.running);
    CHECK_EQ_INT(st.callbacks, 0);
  }
  CHECK(!backend.renderOffline(16, &err)); // not started yet
  CHECK(!err.empty());
  CHECK(backend.start());
  CHECK(backend.isRunning());
  CHECK(backend.renderOffline(kReferenceFrames, &err));
  const AudioBackendStatus status = backend.status();
  CHECK_EQ_INT(status.callbacks, 94); // ceil(24000 / 256)
  CHECK_EQ_INT(status.framesRendered, kReferenceFrames);
  CHECK_EQ_INT(status.framesOutput, kReferenceFrames);
  CHECK_EQ_INT(status.underruns, 0);
  CHECK_EQ_INT(status.errors, 0);
  backend.stop();
  CHECK(!backend.isRunning());
  backend.close();
  CHECK(!backend.status().open);

  WavData int16Wav;
  CHECK(readWavFile(int16Path, int16Wav, &err));
  CHECK(err.empty());
  CHECK_EQ_INT(int16Wav.sampleRate, 48000);
  CHECK_EQ_INT(int16Wav.channels, 2);
  CHECK(int16Wav.sourceFormat == SampleFormat::Int16);
  CHECK_EQ_INT(int16Wav.frameCount, kReferenceFrames);
  CHECK_EQ_INT(int16Wav.samples.size(), kReferenceFrames * 2);
  const std::vector<uint8_t> int16Bytes = readRawBytes(int16Path);
  CHECK_EQ_INT(int16Bytes.size(), 44 + kReferenceFrames * 4);

  // Whole-buffer render of the identical mix must match the streamed WAV sample-for-sample.
  Mixer wholeInt16Mixer;
  buildReferenceMix(wholeInt16Mixer);
  std::vector<int16_t> refInt16(kReferenceFrames * 2, 0);
  wholeInt16Mixer.renderInt16(refInt16.data(), kReferenceFrames);
  for (size_t i = 0; i < refInt16.size(); ++i) {
    CHECK(int16Wav.samples[i] == pcm16ToFloat(refInt16[i]));
  }
  double sumSquares = 0.0;
  double peak = 0.0;
  for (float v : int16Wav.samples) {
    sumSquares += static_cast<double>(v) * static_cast<double>(v);
    peak = std::max(peak, std::fabs(static_cast<double>(v)));
  }
  const double rms = std::sqrt(sumSquares / static_cast<double>(int16Wav.samples.size()));
  CHECK(rms > 0.02);
  CHECK(peak <= 1.0);

  // Independent analytic verification of the mixed synthetic tones at several frames.
  const size_t probeFrames[] = {0, 1, 123, 999, 1500, 2399};
  for (size_t n : probeFrames) {
    double expL = 0.0;
    double expR = 0.0;
    expectedReferenceFrame(n, expL, expR);
    CHECK_NEAR(int16Wav.samples[n * 2], expL, 5e-5);
    CHECK_NEAR(int16Wav.samples[n * 2 + 1], expR, 5e-5);
  }

  // ---- Float32 reference output through WavFileBackend ----
  const std::string floatPath = joinPath("reference_mix_float32.wav");
  WavFileBackendConfig floatConfig;
  floatConfig.path = floatPath;
  floatConfig.format = SampleFormat::Float32;
  floatConfig.spec = spec;
  floatConfig.blockFrames = 128;
  WavFileBackend floatBackend(floatConfig);
  CHECK(floatBackend.info().outputFormat == SampleFormat::Float32);
  Mixer floatMixer;
  buildReferenceMix(floatMixer);
  CHECK(floatBackend.open(spec, &renderCallback, &floatMixer, &err));
  CHECK(floatBackend.start());
  CHECK(floatBackend.renderOffline(kReferenceFrames, &err));
  const AudioBackendStatus floatStatus = floatBackend.status();
  CHECK_EQ_INT(floatStatus.callbacks, 188); // ceil(24000 / 128)
  CHECK_EQ_INT(floatStatus.framesOutput, kReferenceFrames);
  floatBackend.stop();
  floatBackend.close();

  WavData floatWav;
  CHECK(readWavFile(floatPath, floatWav, &err));
  CHECK(floatWav.sourceFormat == SampleFormat::Float32);
  CHECK_EQ_INT(floatWav.frameCount, kReferenceFrames);
  CHECK_EQ_INT(floatWav.samples.size(), kReferenceFrames * 2);
  const std::vector<uint8_t> floatBytes = readRawBytes(floatPath);
  CHECK_EQ_INT(floatBytes.size(), 58 + kReferenceFrames * 8);

  Mixer wholeFloatMixer;
  buildReferenceMix(wholeFloatMixer);
  std::vector<float> refFloat(kReferenceFrames * 2, 0.0f);
  wholeFloatMixer.renderFloat(refFloat.data(), kReferenceFrames);
  for (size_t i = 0; i < refFloat.size(); ++i) {
    CHECK(floatWav.samples[i] == refFloat[i]); // bit-exact pass-through
    CHECK_EQ_INT(floatToPcm16(floatWav.samples[i]), floatToPcm16(int16Wav.samples[i]));
  }
  for (size_t n : probeFrames) {
    double expL = 0.0;
    double expR = 0.0;
    expectedReferenceFrame(n, expL, expR);
    CHECK_NEAR(floatWav.samples[n * 2], expL, 1e-6);
    CHECK_NEAR(floatWav.samples[n * 2 + 1], expR, 1e-6);
  }

  // ---- Determinism: identical run produces byte-identical WAV ----
  const std::string repeatPath = joinPath("reference_mix_int16_repeat.wav");
  WavFileBackendConfig repeatConfig = config;
  repeatConfig.path = repeatPath;
  WavFileBackend repeatBackend(repeatConfig);
  Mixer repeatMixer;
  buildReferenceMix(repeatMixer);
  CHECK(repeatBackend.open(spec, &renderCallback, &repeatMixer, &err));
  CHECK(repeatBackend.start());
  CHECK(repeatBackend.renderOffline(kReferenceFrames, &err));
  repeatBackend.stop();
  repeatBackend.close();
  const std::vector<uint8_t> repeatBytes = readRawBytes(repeatPath);
  CHECK_EQ_INT(repeatBytes.size(), int16Bytes.size());
  CHECK(repeatBytes == int16Bytes);

  // ---- Backend error handling ----
  Mixer tmpMixer;
  WavFileBackend badSpec{WavFileBackendConfig{joinPath("test_bad_spec.wav"), SampleFormat::Int16,
                                               spec, 64}};
  CHECK(!badSpec.open(AudioSpec{48000, 1}, &renderCallback, &tmpMixer, &err));
  CHECK(!err.empty());
  CHECK(!badSpec.open(AudioSpec{44100, 2}, &renderCallback, &tmpMixer, &err));
  CHECK(!err.empty());
  CHECK(!badSpec.start());
  badSpec.close();

  WavFileBackend badPath{WavFileBackendConfig{joinPath("missing_dir/out.wav"), SampleFormat::Int16,
                                               spec, 64}};
  CHECK(!badPath.open(spec, &renderCallback, &tmpMixer, &err));
  CHECK(!err.empty());
  CHECK(badPath.status().errors >= 1);

  WavFileBackend zeroBlock{WavFileBackendConfig{joinPath("test_zero_block.wav"), SampleFormat::Int16,
                                                 spec, 0}};
  auto zeroCb = +[](void* user, float* out, size_t frames) {
    static_cast<Mixer*>(user)->renderFloat(out, frames);
  };
  CHECK(!zeroBlock.open(spec, zeroCb, &tmpMixer, &err));
  CHECK(!err.empty());
}

void testVoiceLimitsAndLifecycle() {
  auto clip = makeStereoClip(stereoConstant(50, 0.2f, 0.2f));

  // Invalid construction.
  bool threw = false;
  try {
    AudioClip bad(std::vector<float>(3, 0.0f), 48000, 3);
  } catch (const std::invalid_argument&) {
    threw = true;
  }
  CHECK(threw);
  threw = false;
  try {
    AudioClip bad(std::vector<float>{}, 48000, 2);
  } catch (const std::invalid_argument&) {
    threw = true;
  }
  CHECK(threw);
  threw = false;
  try {
    AudioClip bad(std::vector<float>(3, 0.0f), 48000, 2);
  } catch (const std::invalid_argument&) {
    threw = true;
  }
  CHECK(threw);
  threw = false;
  try {
    AudioClip bad(std::vector<float>(2, 0.0f), 0, 2);
  } catch (const std::invalid_argument&) {
    threw = true;
  }
  CHECK(threw);

  threw = false;
  try {
    Mixer bad(0, 4);
  } catch (const std::invalid_argument&) {
    threw = true;
  }
  CHECK(threw);
  threw = false;
  try {
    Mixer bad(48000, 0);
  } catch (const std::invalid_argument&) {
    threw = true;
  }
  CHECK(threw);

  // Voice limit and slot reuse.
  Mixer mixer(48000, 2);
  CHECK_EQ_INT(mixer.maxVoices(), 2);
  CHECK_EQ_INT(mixer.sampleRate(), 48000);
  const VoiceHandle first = mixer.addOneShot(clip, {BusId::BGM, 1.0f, 0.0f, true});
  const VoiceHandle second = mixer.addOneShot(clip, {BusId::SFX, 1.0f, 0.0f, true});
  CHECK(first != kInvalidVoiceHandle);
  CHECK(second != kInvalidVoiceHandle);
  CHECK(first != second);
  CHECK(mixer.addOneShot(clip) == kInvalidVoiceHandle); // limit reached
  CHECK_EQ_INT(mixer.activeVoiceCount(), 2);
  CHECK_EQ_INT(mixer.stats().voicesStarted, 2);
  CHECK_EQ_INT(mixer.stats().peakActiveVoices, 2);

  // Invalid sources are rejected without consuming slots.
  class BadStream final : public AudioStream {
  public:
    BadStream(uint32_t rate, uint16_t channels) : rate_(rate), channels_(channels) {}
    uint32_t sampleRate() const noexcept override { return rate_; }
    uint16_t channels() const noexcept override { return channels_; }
    size_t readFrames(float*, size_t) noexcept override { return 0; }

  private:
    uint32_t rate_;
    uint16_t channels_;
  };
  CHECK(mixer.addOneShot(nullptr) == kInvalidVoiceHandle);
  CHECK(mixer.addStreaming(nullptr) == kInvalidVoiceHandle);
  CHECK(mixer.addStreaming(std::make_shared<BadStream>(48000u, static_cast<uint16_t>(3))) ==
        kInvalidVoiceHandle);
  CHECK(mixer.addStreaming(std::make_shared<BadStream>(0u, static_cast<uint16_t>(2))) ==
        kInvalidVoiceHandle);
  CHECK_EQ_INT(mixer.activeVoiceCount(), 2);
  bool streamThrew = false;
  try {
    MemoryAudioStream invalidStream(nullptr);
  } catch (const std::invalid_argument&) {
    streamThrew = true;
  }
  CHECK(streamThrew);

  // Stop one, reuse the slot with a new distinct handle.
  CHECK(mixer.stopVoice(first));
  CHECK(!mixer.stopVoice(first));
  CHECK(!mixer.isVoiceActive(first));
  CHECK_EQ_INT(mixer.activeVoiceCount(), 1);
  CHECK_EQ_INT(mixer.stats().voicesFinished, 1);
  const VoiceHandle third = mixer.addOneShot(clip, {BusId::UI, 1.0f, 0.0f, true});
  CHECK(third != kInvalidVoiceHandle);
  CHECK(third != first);
  CHECK(third != second);
  CHECK_EQ_INT(mixer.stats().voicesStarted, 3);
  CHECK_EQ_INT(mixer.activeVoiceCount(), 2);

  mixer.stopAllVoices();
  CHECK_EQ_INT(mixer.activeVoiceCount(), 0);
  CHECK_EQ_INT(mixer.stats().voicesFinished, 3);
  CHECK(!mixer.isVoiceActive(second));
  CHECK(!mixer.isVoiceActive(third));

  // Rendering with no voices or zero frames yields silence/zero output.
  const std::vector<float> silence = renderFloat(mixer, 16);
  for (float v : silence) {
    CHECK_NEAR(v, 0.0, 0.0);
  }
  const std::vector<int16_t> silence16 = renderPcm16(mixer, 16);
  for (int16_t v : silence16) {
    CHECK_EQ_INT(v, 0);
  }
  const uint64_t renderedBefore = mixer.stats().framesRendered;
  mixer.renderFloat(nullptr, 10);
  mixer.renderInt16(nullptr, 10);
  float dummyFloat[2] = {1.0f, 1.0f};
  int16_t dummyInt[2] = {1, 1};
  mixer.renderFloat(dummyFloat, 0);
  mixer.renderInt16(dummyInt, 0);
  CHECK_EQ_INT(mixer.stats().framesRendered, renderedBefore);
  CHECK_NEAR(dummyFloat[0], 1.0f, 0.0);
  CHECK_EQ_INT(dummyInt[0], 1);
}

struct TestCase {
  const char* name;
  void (*function)();
};

const TestCase kTests[] = {
    {"format_conversion", testFormatConversion},
    {"wav_roundtrip", testWavRoundTrip},
    {"oneshot_center", testOneShotCenter},
    {"pan_laws", testPanLaws},
    {"loop_and_streaming", testLoopAndStreaming},
    {"sample_rate_conversion", testSampleRateConversion},
    {"bus_routing_and_gains", testBusRoutingAndGains},
    {"int16_and_clipping", testInt16AndClipping},
    {"block_invariance", testBlockInvariance},
    {"offline_wav_backend", testOfflineWavBackend},
    {"voice_limits_and_lifecycle", testVoiceLimitsAndLifecycle},
};

} // namespace

int main(int argc, char** argv) {
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--out-dir" && i + 1 < argc) {
      gOutDir = argv[++i];
    } else if (arg == "--help") {
      std::cout << "usage: dg_audio_tests [--out-dir <dir>]\n";
      return 0;
    }
  }
  std::error_code ec;
  std::filesystem::create_directories(gOutDir, ec);
  if (ec) {
    std::cout << "failed to create output directory '" << gOutDir << "': " << ec.message() << "\n";
    return 2;
  }
  std::cout << "dg_audio_tests output dir: " << gOutDir << "\n";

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
  std::cout << "Reference WAV: " << joinPath("reference_mix_int16.wav") << "\n";
  std::cout << "Reference WAV: " << joinPath("reference_mix_float32.wav") << "\n";
  return failedTests == 0 ? 0 : 1;
}
