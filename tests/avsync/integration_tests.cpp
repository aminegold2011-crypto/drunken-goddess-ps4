// d04 renderer video uploader and d06 mixer/WAV clock pump tests (task r09).
#include "test_harness.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "avsync/audio_master_clock.h"
#include "avsync/renderer_video_uploader.h"
#include "avsync/runtime_integration.h"
#include "dg/audio/audio_clip.hpp"
#include "dg/audio/mixer.hpp"
#include "dg/audio/wav_backend.hpp"
#include "dg/audio/wav_io.hpp"
#include "render/renderer.h"

namespace dg::avsync::test {
namespace {

constexpr uint32_t kFbWidth = 16;
constexpr uint32_t kFbHeight = 16;

dg::video::VideoFrameView makeView(uint32_t width, uint32_t height,
                                   uint32_t stride, const uint8_t* data,
                                   size_t sizeBytes) {
  dg::video::VideoFrameView view;
  view.width = width;
  view.height = height;
  view.stride = stride;
  view.format = dg::video::PixelFormat::Rgba8;
  view.data = data;
  view.sizeBytes = sizeBytes;
  view.frameIndex = 0;
  return view;
}

bool captureTexture(dg::render::Renderer& renderer,
                    dg::render::PipelineId pipeline,
                    dg::render::TextureId texture, uint32_t drawWidth,
                    uint32_t drawHeight, std::vector<uint8_t>& framebuffer) {
  std::string error;
  if (!renderer.beginFrame(dg::render::Color::black(), &error)) {
    return false;
  }
  dg::render::Rect dst;
  dst.x = 0.0f;
  dst.y = 0.0f;
  dst.width = static_cast<float>(drawWidth);
  dst.height = static_cast<float>(drawHeight);
  if (!renderer.drawRect(pipeline, texture, dst, dg::render::Color::white(),
                         dg::render::UvRect::full(), &error)) {
    return false;
  }
  if (!renderer.endFrame(&error)) {
    return false;
  }
  if (!renderer.captureFrame(framebuffer, &error)) {
    return false;
  }
  return framebuffer.size() == static_cast<size_t>(kFbWidth) * kFbHeight * 4;
}

bool framebufferMatches(const std::vector<uint8_t>& fb,
                        const std::vector<uint8_t>& expected,
                        uint32_t width, uint32_t height) {
  if (fb.size() != static_cast<size_t>(kFbWidth) * kFbHeight * 4) {
    return false;
  }
  if (expected.size() < static_cast<size_t>(width) * height * 4) {
    return false;
  }
  for (uint32_t y = 0; y < height; ++y) {
    for (uint32_t x = 0; x < width; ++x) {
      for (uint32_t c = 0; c < 4; ++c) {
        const size_t fi = (static_cast<size_t>(y) * kFbWidth + x) * 4 + c;
        const size_t ei = (static_cast<size_t>(y) * width + x) * 4 + c;
        const int diff = static_cast<int>(fb[fi]) - static_cast<int>(expected[ei]);
        if (diff < -1 || diff > 1) {
          return false;
        }
      }
    }
  }
  return true;
}

void testRendererVideoUploader() {
  dg::render::Renderer renderer;
  dg::render::RendererConfig config;
  config.backend = dg::render::BackendKind::Software;
  config.width = kFbWidth;
  config.height = kFbHeight;
  std::string error;
  CHECK(renderer.initialize(config, &error));
  CHECK_MSG(error.empty(), error);
  CHECK(renderer.backendKind() == dg::render::BackendKind::Software);

  dg::render::PipelineDesc pipelineDesc;
  pipelineDesc.topology = dg::render::PrimitiveTopology::TriangleList;
  pipelineDesc.blend = dg::render::BlendMode::None;
  pipelineDesc.filter = dg::render::FilterMode::Nearest;
  pipelineDesc.wrap = dg::render::WrapMode::Clamp;
  const dg::render::PipelineId pipeline =
      renderer.createPipeline(pipelineDesc, &error);
  CHECK(pipeline != dg::render::kInvalidPipeline);

  RendererVideoUploader uploader(&renderer);
  CHECK(uploader.renderer() == &renderer);
  CHECK(!uploader.hasTexture());
  CHECK(uploader.textureId() == dg::render::kInvalidTexture);
  CHECK(uploader.textureWidth() == 0 && uploader.textureHeight() == 0);
  CHECK(uploader.uploads() == 0 && uploader.textureCreates() == 0 &&
        uploader.textureUpdates() == 0 && uploader.textureReleases() == 0);

  // --- Null renderer and validation failures --------------------------------
  {
    RendererVideoUploader nullUploader(nullptr);
    const std::vector<uint8_t> frame = makePatternFrame(2, 2, 0);
    error.clear();
    CHECK(!nullUploader.upload(
        makeView(2, 2, 8, frame.data(), frame.size()), &error));
    CHECK_MSG(error.find("renderer is null") != std::string::npos, error);
    CHECK(!nullUploader.hasTexture());
    nullUploader.onVideoClosed();  // no-op
  }
  {
    const std::vector<uint8_t> bytes = makePatternFrame(4, 4, 0);
    error.clear();
    CHECK(!uploader.upload(makeView(4, 4, 16, nullptr, bytes.size()), &error));
    CHECK_MSG(error.find("data is null") != std::string::npos, error);

    error.clear();
    CHECK(!uploader.upload(makeView(0, 4, 16, bytes.data(), bytes.size()),
                           &error));
    CHECK_MSG(error.find("dimensions") != std::string::npos, error);

    error.clear();
    CHECK(!uploader.upload(makeView(4, 0, 16, bytes.data(), bytes.size()),
                           &error));
    CHECK_MSG(error.find("dimensions") != std::string::npos, error);

    error.clear();
    dg::video::VideoFrameView badFormat =
        makeView(4, 4, 16, bytes.data(), bytes.size());
    badFormat.format = static_cast<dg::video::PixelFormat>(99);
    CHECK(!uploader.upload(badFormat, &error));
    CHECK_MSG(error.find("pixel format") != std::string::npos, error);

    error.clear();
    CHECK(!uploader.upload(makeView(4, 4, 12, bytes.data(), bytes.size()),
                           &error));
    CHECK_MSG(error.find("stride") != std::string::npos, error);

    error.clear();
    CHECK(!uploader.upload(makeView(4, 4, 16, bytes.data(), 32), &error));
    CHECK_MSG(error.find("size is smaller") != std::string::npos, error);
    CHECK(!uploader.hasTexture());
    CHECK(uploader.uploads() == 0 && uploader.textureCreates() == 0 &&
          uploader.textureUpdates() == 0 && uploader.textureReleases() == 0);
    CHECK(renderer.stats().live_textures == 0);
    CHECK(renderer.stats().texture_creates == 0);
  }
  {
    // Uninitialized renderer: createTexture fails cleanly, no handle leaks.
    dg::render::Renderer uninitialized;
    RendererVideoUploader uninitUploader(&uninitialized);
    const std::vector<uint8_t> bytes = makePatternFrame(2, 2, 0);
    error.clear();
    CHECK(!uninitUploader.upload(
        makeView(2, 2, 8, bytes.data(), bytes.size()), &error));
    CHECK_MSG(error.find("video texture create failed") != std::string::npos,
              error);
    CHECK(!uninitUploader.hasTexture());
    CHECK(uninitUploader.textureCreates() == 0);
    CHECK(uninitUploader.uploads() == 0);
  }

  // --- First upload creates texture + updates, pixels visible ---------------
  const std::vector<uint8_t> first = makePatternFrame(4, 4, 1);
  error.clear();
  CHECK(uploader.upload(makeView(4, 4, 16, first.data(), first.size()),
                        &error));
  CHECK_MSG(error.empty(), error);
  CHECK(uploader.hasTexture());
  const dg::render::TextureId firstId = uploader.textureId();
  CHECK(firstId != dg::render::kInvalidTexture);
  CHECK(uploader.textureWidth() == 4 && uploader.textureHeight() == 4);
  CHECK(uploader.textureCreates() == 1);
  CHECK(uploader.textureUpdates() == 1);
  CHECK(uploader.uploads() == 1);
  CHECK(uploader.textureReleases() == 0);
  CHECK(renderer.stats().live_textures == 1);
  CHECK(renderer.stats().texture_creates == 1);
  CHECK(renderer.stats().texture_destroys == 0);
  std::vector<uint8_t> fb;
  CHECK(captureTexture(renderer, pipeline, firstId, 4, 4, fb));
  CHECK(framebufferMatches(fb, first, 4, 4));

  // --- Same-size update reuses the texture ----------------------------------
  const std::vector<uint8_t> second = makePatternFrame(4, 4, 2);
  CHECK(uploader.upload(makeView(4, 4, 16, second.data(), second.size()),
                        &error));
  CHECK(uploader.textureId() == firstId);
  CHECK(uploader.textureCreates() == 1);
  CHECK(uploader.textureUpdates() == 2);
  CHECK(uploader.uploads() == 2);
  CHECK(renderer.stats().live_textures == 1);
  CHECK(renderer.stats().texture_creates == 1);
  CHECK(renderer.stats().texture_destroys == 0);
  CHECK(captureTexture(renderer, pipeline, uploader.textureId(), 4, 4, fb));
  CHECK(framebufferMatches(fb, second, 4, 4));

  // --- Size change creates a replacement and destroys the old texture -------
  const uint8_t padded[32] = {
      1,   2,   3,   4,    5,   6,   7,   8,    9,  10,  11,  12,  0xEE,
      0xEE, 0xEE, 0xEE, 21,  22,  23,  24,   25,  26,  27,  28,   29,  30,
      31,  32,  0xEE, 0xEE, 0xEE, 0xEE};
  const std::vector<uint8_t> packedExpected = {
      1,  2,  3,  4,  5,  6,  7,  8,  9,  10, 11, 12,
      21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32};
  error.clear();
  CHECK(uploader.upload(makeView(3, 2, 16, padded, sizeof(padded)), &error));
  CHECK_MSG(error.empty(), error);
  CHECK(uploader.hasTexture());
  CHECK(uploader.textureId() != firstId);
  CHECK(uploader.textureWidth() == 3 && uploader.textureHeight() == 2);
  CHECK(uploader.textureCreates() == 2);
  CHECK(uploader.textureUpdates() == 3);
  CHECK(uploader.uploads() == 3);
  CHECK(uploader.textureReleases() == 1);
  CHECK(renderer.stats().live_textures == 1);
  CHECK(renderer.stats().texture_creates == 2);
  CHECK(renderer.stats().texture_destroys == 1);
  const dg::render::TextureId stridedId = uploader.textureId();
  CHECK(captureTexture(renderer, pipeline, stridedId, 3, 2, fb));
  CHECK(framebufferMatches(fb, packedExpected, 3, 2));
  // Background outside the 3x2 quad proves the padded bytes did not bleed.
  CHECK(fb.size() == static_cast<size_t>(kFbWidth) * kFbHeight * 4);
  CHECK(fb[3 * 4 + 0] == 0 && fb[3 * 4 + 1] == 0 && fb[3 * 4 + 2] == 0);

  // Same-size tightly packed update on a non-4-multiple width.
  const std::vector<uint8_t> tight = makePatternFrame(3, 2, 5);
  CHECK(uploader.upload(makeView(3, 2, 12, tight.data(), tight.size()),
                        &error));
  CHECK(uploader.textureId() == stridedId);
  CHECK(uploader.textureCreates() == 2);
  CHECK(uploader.textureUpdates() == 4);
  CHECK(uploader.uploads() == 4);
  CHECK(renderer.stats().live_textures == 1);
  CHECK(captureTexture(renderer, pipeline, stridedId, 3, 2, fb));
  CHECK(framebufferMatches(fb, tight, 3, 2));

  // Oversized frame: creation fails, the previous valid texture stays intact.
  {
    std::vector<uint8_t> huge(1, 0);
    dg::video::VideoFrameView tooWide =
        makeView(20000, 1, 80000, huge.data(), 80000);
    error.clear();
    CHECK(!uploader.upload(tooWide, &error));
    CHECK_MSG(error.find("video texture create failed") != std::string::npos,
              error);
    CHECK(uploader.hasTexture());
    CHECK(uploader.textureId() == stridedId);
    CHECK(uploader.textureWidth() == 3 && uploader.textureHeight() == 2);
    CHECK(uploader.textureCreates() == 2);
    CHECK(uploader.uploads() == 4);
    CHECK(renderer.stats().live_textures == 1);
    CHECK(captureTexture(renderer, pipeline, stridedId, 3, 2, fb));
    CHECK(framebufferMatches(fb, tight, 3, 2));
  }

  // --- onVideoClosed releases once; next upload creates a fresh texture -----
  uploader.onVideoClosed();
  CHECK(!uploader.hasTexture());
  CHECK(uploader.textureId() == dg::render::kInvalidTexture);
  CHECK(uploader.textureWidth() == 0 && uploader.textureHeight() == 0);
  CHECK(uploader.textureReleases() == 2);
  CHECK(renderer.stats().live_textures == 0);
  CHECK(renderer.stats().texture_destroys == 2);
  uploader.onVideoClosed();  // idempotent when no texture is owned
  CHECK(uploader.textureReleases() == 2);
  CHECK(renderer.stats().texture_destroys == 2);

  const std::vector<uint8_t> third = makePatternFrame(2, 2, 7);
  CHECK(uploader.upload(makeView(2, 2, 8, third.data(), third.size()),
                        &error));
  CHECK(uploader.hasTexture());
  CHECK(uploader.textureCreates() == 3);
  CHECK(uploader.textureUpdates() == 5);
  CHECK(uploader.uploads() == 5);
  CHECK(uploader.textureWidth() == 2 && uploader.textureHeight() == 2);
  CHECK(renderer.stats().live_textures == 1);
  CHECK(renderer.stats().texture_creates == 3);
  CHECK(renderer.stats().texture_destroys == 2);
  CHECK(captureTexture(renderer, pipeline, uploader.textureId(), 2, 2, fb));
  CHECK(framebufferMatches(fb, third, 2, 2));

  uploader.releaseTexture();
  CHECK(!uploader.hasTexture());
  CHECK(uploader.textureReleases() == 3);
  CHECK(renderer.stats().live_textures == 0);
  uploader.releaseTexture();
  CHECK(uploader.textureReleases() == 3);

  // --- Destructor releases an owned texture --------------------------------
  {
    const uint64_t destroysBefore = renderer.stats().texture_destroys;
    {
      RendererVideoUploader scoped(&renderer);
      CHECK(scoped.upload(makeView(2, 2, 8, third.data(), third.size()),
                          &error));
      CHECK(scoped.hasTexture());
      CHECK(renderer.stats().live_textures == 1);
    }
    CHECK(renderer.stats().live_textures == 0);
    CHECK(renderer.stats().texture_destroys == destroysBefore + 1);
  }
  CHECK(renderer.destroyPipeline(pipeline));
}

void testMixerClockPumpAndWavBackend() {
  ManualPlatformTimer timer(0.0);
  AudioMasterClockConfig cfg;
  cfg.sampleRate = 48000;
  cfg.audioAvailable = true;
  cfg.playbackRate = 1.0;
  cfg.stallTimeoutSeconds = 0.5;
  cfg.maxSlewRate = 0.05;
  cfg.hardResyncThresholdSeconds = 0.25;
  AudioMasterClock clock(cfg, &timer);
  clock.play();

  dg::audio::Mixer mixer(48000);
  std::vector<float> clipSamples(48 * 2);
  for (size_t i = 0; i < 48; ++i) {
    clipSamples[i * 2 + 0] = 0.25f;
    clipSamples[i * 2 + 1] = -0.125f;
  }
  auto clip = std::make_shared<const dg::audio::AudioClip>(
      clipSamples, 48000, dg::audio::kMixChannels);
  dg::audio::VoiceParams params;
  params.bus = dg::audio::BusId::BGM;
  params.volume = 1.0f;
  params.loop = true;
  const dg::audio::VoiceHandle voice = mixer.addOneShot(clip, params);
  CHECK(voice != dg::audio::kInvalidVoiceHandle);
  CHECK(mixer.activeVoiceCount() == 1);

  MixerClockPump pump(&mixer, &clock);
  CHECK(pump.mixer() == &mixer);
  CHECK(pump.clock() == &clock);
  CHECK(pump.callbacks() == 0 && pump.framesRendered() == 0 &&
        pump.underrunReports() == 0);

  TempDir temp("mixer_wav");
  const std::string wavPath = temp.file("mix.wav");
  dg::audio::WavFileBackendConfig wavConfig;
  wavConfig.path = wavPath;
  wavConfig.format = dg::audio::SampleFormat::Float32;
  wavConfig.spec = {48000, 2};
  wavConfig.blockFrames = 256;
  dg::audio::WavFileBackend backend(wavConfig);
  std::string error;
  CHECK(backend.open({48000, 2}, &MixerClockPump::renderCallback, &pump,
                     &error));
  CHECK_MSG(error.empty(), error);
  CHECK(backend.start());
  CHECK(backend.isRunning());
  CHECK(backend.renderOffline(800, &error));
  CHECK_MSG(error.empty(), error);
  backend.stop();
  CHECK(!backend.isRunning());
  backend.close();

  CHECK(pump.callbacks() == 4);  // 256 + 256 + 256 + 32
  CHECK(pump.framesRendered() == 800);
  CHECK(mixer.stats().framesRendered == 800);
  CHECK(mixer.activeVoiceCount() == 1);
  timer.advance(800.0 / 48000.0);
  ClockSnapshot snap = clock.update();
  CHECK(snap.running);
  CHECK(snap.master == ClockMaster::AudioSamples);
  CHECK_NEAR(snap.audioSeconds, 800.0 / 48000.0, 1e-9);
  CHECK_NEAR(snap.presentationSeconds, 800.0 / 48000.0, 1e-9);
  CHECK(snap.renderedFrames == 800);

  dg::audio::WavData wav;
  error.clear();
  CHECK(dg::audio::readWavFile(wavPath, wav, &error));
  CHECK_MSG(error.empty(), error);
  CHECK(wav.sampleRate == 48000);
  CHECK(wav.channels == 2);
  CHECK(wav.sourceFormat == dg::audio::SampleFormat::Float32);
  CHECK(wav.frameCount == 800);
  CHECK(wav.samples.size() == 1600);
  if (wav.samples.size() >= 1600) {
    for (size_t frame = 0; frame < 800; frame += 97) {
      CHECK_NEAR(wav.samples[frame * 2 + 0], 0.25, 1e-5);
      CHECK_NEAR(wav.samples[frame * 2 + 1], -0.125, 1e-5);
    }
    CHECK_NEAR(wav.samples[1598], 0.25, 1e-5);
    CHECK_NEAR(wav.samples[1599], -0.125, 1e-5);
  }

  // Sink starvation report through the pump.
  pump.reportUnderrun(64);
  CHECK(pump.underrunReports() == 1);
  timer.advance(800.0 / 48000.0);
  snap = clock.update();
  CHECK(snap.master == ClockMaster::PlatformTimer);
  CHECK(snap.audioStalled);
  CHECK(snap.underrunActive);
  CHECK(snap.underruns == 1);
  CHECK(snap.underrunFrames == 64);

  // Direct render() call resumes audio and clears the underrun.
  timer.advance(256.0 / 48000.0);
  std::vector<float> block(256 * 2, 0.0f);
  pump.render(block.data(), 256);
  CHECK(pump.callbacks() == 5);
  CHECK(pump.framesRendered() == 1056);
  CHECK_NEAR(block[0], 0.25, 1e-6);
  CHECK_NEAR(block[1], -0.125, 1e-6);
  snap = clock.update();
  CHECK(snap.master == ClockMaster::AudioSamples);
  CHECK(!snap.audioStalled);
  CHECK(!snap.underrunActive);
  CHECK(snap.renderedFrames == 1056);

  // Null mixer pump writes silence and still feeds the clock.
  MixerClockPump silent(nullptr, &clock);
  std::vector<float> silence(200, 1.0f);
  silent.render(silence.data(), 100);
  CHECK(silent.callbacks() == 1);
  CHECK(silent.framesRendered() == 100);
  bool allZero = true;
  for (float v : silence) {
    if (v != 0.0f) {
      allZero = false;
    }
  }
  CHECK(allZero);
  MixerClockPump::renderCallback(nullptr, silence.data(), 10);  // no-op
  CHECK(silent.callbacks() == 1);
}

}  // namespace

void runIntegrationTests() {
  testRendererVideoUploader();
  testMixerClockPumpAndWavBackend();
}

}  // namespace dg::avsync::test
