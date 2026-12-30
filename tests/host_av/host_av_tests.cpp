// p74 host A/V unit tests (synthetic inputs, no real game assets required).
//
// Covers:
//   * HostFrameCapture uploader validation/hashing for RGBA8/YUV420p/NV12;
//   * MovieAudioStream seek/read/rewind/EOF over an AudioClip;
//   * converted WAV file loading via loadHostWavFileToClip;
//   * HostMp4VideoSource + decodeHostMovieAudioToClip against a synthetic
//     H.264/AAC MP4 generated with the host FFmpeg CLI (skipped cleanly when
//     ffmpeg/ffprobe are not installed);
//   * HostAvPlayer graceful failure for an unstaged cache directory.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <map>
#include <memory>
#include <string>
#include <vector>

#include "dg/audio/wav_io.hpp"
#include "host_av/host_av_player.h"
#include "host_av/host_movie_audio.h"
#include "video/host_mp4_source.h"

namespace {

int gChecks = 0;
int gFailures = 0;

#define CHECK(cond)                                                          \
  do {                                                                       \
    ++gChecks;                                                               \
    if (!(cond)) {                                                           \
      ++gFailures;                                                           \
      std::cerr << "FAIL " << __FILE__ << ":" << __LINE__ << ": " << #cond  \
                << "\n";                                                     \
    }                                                                        \
  } while (0)

#define CHECK_MSG(cond, msg)                                                 \
  do {                                                                       \
    ++gChecks;                                                               \
    if (!(cond)) {                                                           \
      ++gFailures;                                                           \
      std::cerr << "FAIL " << __FILE__ << ":" << __LINE__ << ": " << #cond  \
                << " (" << msg << ")\n";                                     \
    }                                                                        \
  } while (0)

bool near(double a, double b, double eps) { return std::fabs(a - b) <= eps; }

std::filesystem::path makeTempDir(const std::string& tag) {
  std::error_code ec;
  const auto base = std::filesystem::temp_directory_path(ec);
  const auto dir = base / ("dg_host_av_tests_" + tag + "_" +
                           std::to_string(static_cast<unsigned long long>(
                               std::hash<std::string>{}(tag))));
  std::filesystem::remove_all(dir, ec);
  std::filesystem::create_directories(dir, ec);
  return dir;
}

void testFrameCapture() {
  dg::host_av::HostFrameCapture cap;
  // RGBA 2x2 tightly packed (stride 8).
  std::vector<uint8_t> rgba = {
      255, 0,   0,   255, 0,   255, 0,   255,
      0,   0,   255, 255, 255, 255, 255, 255,
  };
  dg::video::VideoFrameView view;
  view.width = 2;
  view.height = 2;
  view.stride = 8;
  view.format = dg::video::PixelFormat::Rgba8;
  view.data = rgba.data();
  view.sizeBytes = rgba.size();
  view.frameIndex = 7;
  std::string err;
  CHECK(cap.upload(view, &err));
  CHECK(cap.uploads() == 1);
  CHECK(cap.uploadFailures() == 0);
  CHECK(cap.uniqueFrameHashes() == 1);
  CHECK(cap.repeatedFrameUploads() == 0);
  CHECK(cap.lastWidth() == 2 && cap.lastHeight() == 2);
  CHECK(cap.lastFrameIndex() == 7);
  CHECK(cap.lastStride() == 8);
  CHECK(cap.lastFormat() == dg::video::PixelFormat::Rgba8);
  CHECK(cap.lastSizeBytes() == 16);
  const auto p0 = cap.lastRgba0();
  CHECK(p0[0] == 255 && p0[1] == 0 && p0[2] == 0 && p0[3] == 255);
  // Mean luma = mean of (0.299R+0.587G+0.114B)/255 over red, green, blue, white.
  const double expectedLuma =
      (0.299 + 0.587 + 0.114 + 1.0) / 4.0;
  CHECK(near(cap.lastMeanLuma(), expectedLuma, 1e-6));
  uint64_t hash7 = 0;
  CHECK(cap.hasFrameHash(7, &hash7));
  CHECK(hash7 == cap.lastFrameHash());
  CHECK(hash7 == dg::host_av::HostFrameCapture::fnv1a64(rgba.data(), rgba.size()));

  // Re-upload same frame index -> repeated upload tracked, hash count grows.
  CHECK(cap.upload(view, &err));
  CHECK(cap.uploads() == 2);
  CHECK(cap.repeatedFrameUploads() == 1);
  CHECK(cap.uniqueFrameHashes() == 1);

  // Different frame index with same bytes -> unique hash count stays 1.
  view.frameIndex = 8;
  CHECK(cap.upload(view, &err));
  CHECK(cap.repeatedFrameUploads() == 1);
  CHECK(cap.uniqueFrameHashes() == 1);

  // Invalid views fail without incrementing uploads.
  dg::video::VideoFrameView bad = view;
  bad.width = 0;
  CHECK(!cap.upload(bad, &err));
  CHECK(cap.uploadFailures() == 1);
  CHECK(!err.empty());
  bad = view;
  bad.stride = 4;  // too small for 2 RGBA pixels
  CHECK(!cap.upload(bad, &err));
  CHECK(cap.uploadFailures() == 2);
  CHECK(cap.uploads() == 3);

  // YUV420p: 2x2 -> Y plane 4 bytes, U 1 byte, V 1 byte.
  std::vector<uint8_t> y = {100, 150, 200, 250};
  std::vector<uint8_t> u = {128};
  std::vector<uint8_t> v = {64};
  dg::video::VideoFrameView yuv;
  yuv.width = 2;
  yuv.height = 2;
  yuv.stride = 2;
  yuv.format = dg::video::PixelFormat::Yuv420p;
  yuv.data = y.data();
  yuv.sizeBytes = y.size();
  yuv.data2 = u.data();
  yuv.stride2 = 1;
  yuv.sizeBytes2 = u.size();
  yuv.data3 = v.data();
  yuv.stride3 = 1;
  yuv.sizeBytes3 = v.size();
  yuv.frameIndex = 9;
  CHECK(cap.upload(yuv, &err));
  CHECK(cap.uploads() == 4);
  CHECK(cap.lastFormat() == dg::video::PixelFormat::Yuv420p);
  CHECK(near(cap.lastMeanLuma(), 175.0 / 255.0, 1e-6));
  const auto yuvP0 = cap.lastRgba0();
  CHECK(yuvP0[0] == 100 && yuvP0[1] == 100 && yuvP0[2] == 100 &&
        yuvP0[3] == 255);
  CHECK(cap.uniqueFrameHashes() == 2);

  // Yuv420p missing chroma plane fails.
  dg::video::VideoFrameView yuvBad = yuv;
  yuvBad.data3 = nullptr;
  CHECK(!cap.upload(yuvBad, &err));

  // NV12: Y plane 4 bytes, interleaved UV 2 bytes (distinct bytes so its
  // pixel hash differs from the YUV420p frame above).
  std::vector<uint8_t> uv = {130, 70};
  dg::video::VideoFrameView nv12;
  nv12.width = 2;
  nv12.height = 2;
  nv12.stride = 2;
  nv12.format = dg::video::PixelFormat::Nv12;
  nv12.data = y.data();
  nv12.sizeBytes = y.size();
  nv12.data2 = uv.data();
  nv12.stride2 = 2;
  nv12.sizeBytes2 = uv.size();
  nv12.frameIndex = 10;
  CHECK(cap.upload(nv12, &err));
  CHECK(cap.uploads() == 5);
  CHECK(cap.lastFormat() == dg::video::PixelFormat::Nv12);
  CHECK(cap.uniqueFrameHashes() == 3);

  cap.onVideoClosed();
  CHECK(cap.closedCalls() == 1);
  cap.reset();
  CHECK(cap.uploads() == 0);
  CHECK(cap.uploadFailures() == 0);
  CHECK(cap.uniqueFrameHashes() == 0);
  CHECK(cap.frameIndices().empty());
}

void testMovieAudioStream() {
  std::vector<float> samples(20);
  for (size_t i = 0; i < samples.size(); ++i) {
    samples[i] = static_cast<float>(i) * 0.01f;
  }
  auto clip = std::make_shared<dg::audio::AudioClip>(std::move(samples), 48000,
                                                     2);
  dg::host_av::MovieAudioStream stream(clip, 0);
  CHECK(stream.sampleRate() == 48000);
  CHECK(stream.channels() == 2);
  CHECK(stream.frameCount() == 10);
  std::vector<float> out(32, 0.0f);
  CHECK(stream.readFrames(out.data(), 4) == 4);
  CHECK(stream.positionFrames() == 4);
  CHECK(near(out[0], 0.0f, 1e-7));
  CHECK(near(out[7], 0.07f, 1e-6));
  // Partial read at EOF returns only the remaining frames.
  CHECK(stream.readFrames(out.data(), 8) == 6);
  CHECK(stream.positionFrames() == 10);
  CHECK(near(out[0], 0.08f, 1e-6));
  CHECK(near(out[11], 0.19f, 1e-6));
  CHECK(stream.readFrames(out.data(), 4) == 0);
  CHECK(stream.rewind());
  CHECK(stream.positionFrames() == 0);
  CHECK(stream.readFrames(out.data(), 1) == 1);
  CHECK(near(out[0], 0.0f, 1e-7));

  // Start offset clamps past EOF.
  dg::host_av::MovieAudioStream offset(clip, 7);
  CHECK(offset.positionFrames() == 7);
  CHECK(offset.readFrames(out.data(), 8) == 3);
  dg::host_av::MovieAudioStream past(clip, 100);
  CHECK(past.positionFrames() == 10);
  CHECK(past.readFrames(out.data(), 1) == 0);

  // Null clip is inert.
  dg::host_av::MovieAudioStream nullStream(nullptr);
  CHECK(nullStream.sampleRate() == 0);
  CHECK(nullStream.channels() == 0);
  CHECK(nullStream.frameCount() == 0);
  CHECK(nullStream.readFrames(out.data(), 1) == 0);
  CHECK(nullStream.rewind());
}

void testWavLoading(const std::filesystem::path& dir) {
  const auto path = (dir / "wave_test.wav").string();
  const uint64_t frames = 200;
  std::vector<float> pcm(frames * 2);
  for (uint64_t i = 0; i < frames; ++i) {
    const float v = 0.25f * std::sin(static_cast<float>(i) * 0.05f);
    pcm[i * 2] = v;
    pcm[i * 2 + 1] = -v;
  }
  std::string err;
  CHECK(dg::audio::writeWavPcm16FromFloat(path, pcm.data(), frames, 48000, 2,
                                          &err));
  std::shared_ptr<const dg::audio::AudioClip> clip;
  CHECK_MSG(dg::host_av::loadHostWavFileToClip(path, &clip, &err), err);
  CHECK(clip != nullptr);
  if (clip) {
    CHECK(clip->sampleRate() == 48000);
    CHECK(clip->channels() == 2);
    CHECK(clip->frameCount() == frames);
    float peak = 0.0f;
    for (size_t i = 0; i < clip->sampleCount(); ++i) {
      peak = std::max(peak, std::fabs(clip->data()[i]));
    }
    CHECK(peak > 0.24f && peak <= 0.2501f);
  }
  // Missing file fails cleanly.
  std::shared_ptr<const dg::audio::AudioClip> missing;
  CHECK(!dg::host_av::loadHostWavFileToClip((dir / "nope.wav").string(),
                                            &missing, &err));
  CHECK(missing == nullptr);
  CHECK(!err.empty());
}

bool processAvailable(const std::vector<std::string>& argv) {
  std::vector<uint8_t> out;
  int code = -1;
  std::string err;
  if (!dg::video::runHostProcessCapture(argv, &out, &code, &err, 1u << 16)) {
    return false;
  }
  return code == 0;
}

void testSyntheticMp4(const std::filesystem::path& dir) {
  dg::video::HostMp4Options opts;
  if (!processAvailable({opts.ffmpegPath, "-version"}) ||
      !processAvailable({opts.ffprobePath, "-version"})) {
    std::cout << "SKIP synthetic MP4 test: ffmpeg/ffprobe not available\n";
    return;
  }
  const auto mp4 = (dir / "synthetic.mp4").string();
  const std::vector<std::string> argv = {
      opts.ffmpegPath, "-y", "-v", "error", "-nostdin",
      "-f", "lavfi", "-i", "testsrc2=size=64x48:rate=10:duration=0.6",
      "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=0.6",
      "-c:v", "libx264", "-pix_fmt", "yuv420p", "-g", "5",
      "-c:a", "aac", "-b:a", "96k", "-shortest", mp4,
  };
  std::vector<uint8_t> ignored;
  int code = -1;
  std::string err;
  if (!dg::video::runHostProcessCapture(argv, &ignored, &code, &err, 1u << 20) ||
      code != 0) {
    std::cout << "SKIP synthetic MP4 test: ffmpeg could not encode "
                 "libx264/aac fixture (exit "
              << code << ")\n";
    return;
  }

  dg::video::HostMp4Probe probe;
  CHECK_MSG(dg::video::probeHostMp4(mp4, opts, &probe, &err), err);
  CHECK(probe.codecName == "h264");
  CHECK(probe.width == 64 && probe.height == 48);
  CHECK_MSG(near(probe.fps, 10.0, 1e-6), probe.fps);
  CHECK_MSG(probe.frameCount == 6, probe.frameCount);
  CHECK(probe.durationSeconds > 0.0);

  // RGBA8 decode + sequential/backward random access.
  {
    dg::video::HostMp4Options rgbaOpts = opts;
    dg::video::HostMp4VideoSource source(rgbaOpts);
    CHECK_MSG(source.open(mp4, &err), err);
    CHECK(source.isOpen());
    CHECK(std::string(source.backendName()) == "host-ffmpeg-cli-mp4");
    CHECK(!source.isHardwareAccelerated());
    CHECK(source.info().width == 64 && source.info().height == 48);
    CHECK(source.info().frameCount == 6);
    CHECK(source.info().format == dg::video::PixelFormat::Rgba8);
    CHECK(source.info().frameBytes() == 64u * 48u * 4u);
    std::vector<uint8_t> f0, f1, f2, f3, f5;
    CHECK_MSG(source.readFrame(0, f0, &err), err);
    CHECK_MSG(source.readFrame(1, f1, &err), err);
    CHECK_MSG(source.readFrame(2, f2, &err), err);
    CHECK(source.readFrame(1, f3, &err));  // backward jump restarts decoder
    CHECK(source.readFrame(5, f5, &err));  // forward skip
    CHECK(source.decoderStarts() >= 2);
    CHECK(source.framesDecoded() >= 5);
    CHECK(f0.size() == 64u * 48u * 4u);
    CHECK(f1 == f3);
    auto hashOf = [](const std::vector<uint8_t>& v) {
      return dg::host_av::HostFrameCapture::fnv1a64(v.data(), v.size());
    };
    CHECK(hashOf(f0) != hashOf(f1));
    CHECK(hashOf(f1) != hashOf(f2));
    CHECK(hashOf(f2) != hashOf(f5));
    // Out of range fails.
    CHECK(!source.readFrame(6, f0, &err));
    CHECK(!err.empty());
    source.close();
    CHECK(!source.isOpen());
    CHECK(!source.readFrame(0, f0, &err));
  }

  // YUV420p output.
  {
    dg::video::HostMp4Options yuvOpts = opts;
    yuvOpts.outputFormat = dg::video::PixelFormat::Yuv420p;
    auto src = dg::video::openHostMp4Source(mp4, yuvOpts, &err);
    CHECK_MSG(src != nullptr, err);
    if (src) {
      CHECK(src->info().format == dg::video::PixelFormat::Yuv420p);
      CHECK(src->info().frameBytes() == 64u * 48u * 3u / 2u);
      std::vector<uint8_t> frame;
      CHECK_MSG(src->readFrame(3, frame, &err), err);
      CHECK(frame.size() == src->info().frameBytes());
      // Y plane of testsrc2 is not all zero.
      bool nonZero = false;
      for (size_t i = 0; i < 64u * 48u; ++i) {
        if (frame[i] != 0) {
          nonZero = true;
          break;
        }
      }
      CHECK(nonZero);
    }
  }

  // NV12 output.
  {
    dg::video::HostMp4Options nv12Opts = opts;
    nv12Opts.outputFormat = dg::video::PixelFormat::Nv12;
    dg::video::HostMp4VideoSource src(nv12Opts);
    CHECK_MSG(src.open(mp4, &err), err);
    CHECK(src.info().frameBytes() == 64u * 48u * 3u / 2u);
    std::vector<uint8_t> frame;
    CHECK_MSG(src.readFrame(0, frame, &err), err);
    CHECK(frame.size() == 64u * 48u * 3u / 2u);
  }

  // Missing file error paths.
  {
    dg::video::HostMp4Probe missingProbe;
    CHECK(!dg::video::probeHostMp4((dir / "missing.mp4").string(), opts,
                                   &missingProbe, &err));
    dg::video::HostMp4VideoSource missingSource(opts);
    CHECK(!missingSource.open((dir / "missing.mp4").string(), &err));
    CHECK(!missingSource.isOpen());
  }

  // Movie audio decode via ffmpeg -> float clip.
  {
    std::shared_ptr<const dg::audio::AudioClip> clip;
    CHECK_MSG(dg::host_av::decodeHostMovieAudioToClip(mp4, {}, &clip, &err),
              err);
    CHECK(clip != nullptr);
    if (clip) {
      CHECK(clip->sampleRate() == 48000);
      CHECK(clip->channels() == 2);
      // 0.6 s AAC at 48 kHz; ffmpeg yields the exact 28800 frames.
      CHECK_MSG(clip->frameCount() >= 28000 && clip->frameCount() <= 29600,
                clip->frameCount());
      float peak = 0.0f;
      for (size_t i = 0; i < clip->sampleCount(); ++i) {
        peak = std::max(peak, std::fabs(clip->data()[i]));
      }
      CHECK_MSG(peak > 0.05f && peak <= 1.0f, peak);
    }
    // Decoding a file with no audio stream must fail (not return empty clip).
    std::shared_ptr<const dg::audio::AudioClip> noAudioClip;
    std::string noErr;
    auto makeNoAudio = [&](const std::string& outPath) {
      std::vector<uint8_t> ig;
      int c = -1;
      std::string e;
      return dg::video::runHostProcessCapture(
                 {opts.ffmpegPath, "-y", "-v", "error", "-nostdin", "-f",
                  "lavfi", "-i", "testsrc2=size=64x48:rate=10:duration=0.3",
                  "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", outPath},
                 &ig, &c, &e, 1u << 20) &&
             c == 0;
    };
    const auto silent = (dir / "synthetic_silent.mp4").string();
    if (makeNoAudio(silent)) {
      CHECK(!dg::host_av::decodeHostMovieAudioToClip(silent, {},
                                                     &noAudioClip, &noErr));
      CHECK(noAudioClip == nullptr);
      CHECK(!noErr.empty());
    }
  }
}

void testHostPlayerMissingCache(const std::filesystem::path& dir) {
  CHECK(!dg::host_av::hostAvCacheLooksUsable((dir / "empty_cache").string()));
  dg::host_av::HostAvPlayerConfig cfg;
  cfg.cacheRoot = (dir / "empty_cache").string();
  cfg.repoRoot = DG_HOST_AV_REPO_ROOT;
  dg::host_av::HostAvPlayer player(cfg);
  std::string err;
  const bool ok = player.init(&err);
  CHECK(!ok);
  CHECK(!player.initialized());
  CHECK_MSG(err.find("prepare_host_av_cache.py") != std::string::npos, err);
  // Uninitialized transport calls fail without crashing.
  CHECK(!player.preloadMovie("00", &err));
  CHECK(!player.play());
  CHECK(!player.pause());
  CHECK(!player.stop());
  CHECK(!player.seek(0.0));
  CHECK(player.audioService() == nullptr);
  CHECK(player.playBgm("bgm/bgm150_2") == dg::audio::kInvalidAudioRequestId);
  const dg::host_av::HostAvFrame frame = player.stepFrame();
  CHECK(frame.frame == 0);
}

bool ffmpegAvailable() {
  dg::video::HostMp4Options opts;
  return processAvailable({opts.ffmpegPath, "-version"}) &&
         processAvailable({opts.ffprobePath, "-version"});
}

void testHostPlayerSyntheticToneMovie(const std::filesystem::path& dir) {
  const std::string cache = dg::host_av::defaultHostAvCacheRoot();
  if (!dg::host_av::hostAvCacheLooksUsable(cache)) {
    std::cout << "SKIP synthetic tone movie test: host_av cache not staged at "
              << cache << "\n";
    return;
  }
  if (!ffmpegAvailable()) {
    std::cout << "SKIP synthetic tone movie test: ffmpeg/ffprobe missing\n";
    return;
  }
  // Generate a real H.264/AAC MP4 with a non-silent 440 Hz tone. The movie
  // metadata (key 00: 26 frames @ 24 fps, 1.083333 s, has_audio) comes from
  // the repository prepared-movie manifest; only the app0 payload root is
  // overridden to this synthetic fixture.
  const auto app0 = dir / "tone_app0";
  std::filesystem::create_directories(app0 / "movies");
  const auto mp4 = (app0 / "movies" / "movie_00.mp4").string();
  dg::video::HostMp4Options mp4Opts;
  std::vector<uint8_t> ignored;
  int code = -1;
  std::string err;
  const bool encoded = dg::video::runHostProcessCapture(
                           {mp4Opts.ffmpegPath, "-y", "-v", "error",
                            "-nostdin", "-f", "lavfi", "-i",
                            "testsrc2=size=320x180:rate=24:duration=1.083334",
                            "-f", "lavfi", "-i",
                            "sine=frequency=440:sample_rate=48000:duration="
                            "1.083334",
                            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-g",
                            "12", "-c:a", "aac", "-b:a", "128k", "-shortest",
                            mp4},
                           &ignored, &code, &err, 1u << 20) &&
                       code == 0;
  if (!encoded) {
    std::cout << "SKIP synthetic tone movie test: ffmpeg could not encode "
                 "the H.264/AAC fixture\n";
    return;
  }

  dg::host_av::HostAvPlayerConfig cfg;
  cfg.cacheRoot = cache;
  cfg.repoRoot = DG_HOST_AV_REPO_ROOT;
  cfg.app0RootOverride = app0.string();
  cfg.enableCueAudio = false;
  cfg.verifyPackSha256 = false;
  dg::host_av::HostAvPlayer player(cfg);
  CHECK_MSG(player.init(&err), err);
  if (!player.initialized()) return;
  CHECK(player.audioService() == nullptr);
  CHECK(player.playBgm("bgm/bgm150_2") ==
        dg::audio::kInvalidAudioRequestId);

  // 1. Full playback: 26 frames, 52,000 decoded audio frames, audio-master
  //    clock with zero drift, non-silent mixed movie audio.
  CHECK_MSG(player.preloadMovie("00", &err), err);
  CHECK_MSG(player.movieAudioFrames() == 52000u,
            player.movieAudioFrames());
  CHECK(player.stats().movieAudioDecodeFrames == 52000);
  CHECK(player.stats().movieAudioTrimFrames == 0);
  CHECK(player.hasMovieAudio());
  CHECK(!player.movieAudioVoiceActive());
  CHECK(player.av().video().videoInfo().width == 320);
  CHECK(player.av().video().videoInfo().height == 180);
  CHECK(player.av().video().videoInfo().frameCount == 26);
  CHECK_MSG(player.play(0.0), "play failed");
  CHECK(player.movieAudioVoiceActive());
  int steps = 0;
  bool ended = false;
  dg::host_av::HostAvFrame frame;
  while (steps < 200) {
    frame = player.stepFrame();
    ++steps;
    if (frame.videoState == dg::runtime::VideoServiceState::Ended) {
      ended = true;
      break;
    }
  }
  CHECK(ended);
  CHECK_MSG(steps == 65, steps);
  CHECK(frame.videoEnded);
  CHECK_MSG(near(frame.videoPositionSeconds, 1.083333, 1e-4),
            frame.videoPositionSeconds);
  CHECK_MSG(near(frame.audioSeconds, 1.083333, 1e-4), frame.audioSeconds);
  const auto& s1 = player.stats();
  CHECK_MSG(s1.audioFramesRendered == 52000u, s1.audioFramesRendered);
  CHECK(s1.audioDrivenClockUpdates == 65);
  CHECK(s1.platformFallbackUpdates == 0);
  CHECK(s1.videoAudioDrivenUpdates == 65);
  CHECK(s1.videoWallDrivenUpdates == 0);
  CHECK(s1.stallFallbacks == 0);
  CHECK(s1.hardResyncs == 0);
  CHECK_MSG(s1.maxAbsDriftSeconds <= 1e-6, s1.maxAbsDriftSeconds);
  CHECK_MSG(s1.peakMovieAudio > 0.05f, s1.peakMovieAudio);
  CHECK_MSG(s1.peakMixed > 0.05f, s1.peakMixed);
  CHECK(s1.peakCueAudio == 0.0f);
  CHECK(s1.clippedOutputSamples == 0);
  CHECK(s1.videoFramesPresented == 25);
  CHECK(s1.videoEnds == 1);
  CHECK(!player.movieAudioVoiceActive());
  const auto& c1 = player.capture();
  CHECK(c1.uploads() == 26);
  CHECK(c1.uploadFailures() == 0);
  CHECK(c1.uniqueFrameHashes() == 26);
  CHECK(c1.lastFrameIndex() == 25);
  CHECK(c1.lastWidth() == 320 && c1.lastHeight() == 180);
  CHECK(c1.lastSizeBytes() == 320u * 180u * 4u);

  // 2. Pause/resume: paused steps must not advance the clock or pull movie
  //    audio; resume continues from the frozen sample position.
  CHECK_MSG(player.preloadMovie("00", &err), err);
  CHECK(player.play(0.0));
  frame = player.stepFrames(5);
  const double posBeforePause = player.av().video().positionSeconds();
  CHECK_MSG(posBeforePause > 0.05 && posBeforePause < 0.12, posBeforePause);
  CHECK(player.pause());
  const double posPaused = player.av().video().positionSeconds();
  const uint64_t audioPaused = player.stats().audioFramesRendered;
  const uint64_t blocksPaused = player.stats().audioBlocks;
  frame = player.stepFrames(5);
  CHECK(player.av().video().state() ==
        dg::runtime::VideoServiceState::Paused);
  CHECK_MSG(near(player.av().video().positionSeconds(), posPaused, 1e-9),
            player.av().video().positionSeconds());
  CHECK(player.stats().audioFramesRendered == audioPaused);
  CHECK(player.stats().audioBlocks == blocksPaused);
  CHECK(frame.movieAudioPeak == 0.0f);
  CHECK(player.movieAudioVoiceActive());
  CHECK(player.play(0.0));
  frame = player.stepFrames(3);
  CHECK_MSG(player.av().video().positionSeconds() > posPaused + 0.03,
            player.av().video().positionSeconds());
  CHECK(frame.movieAudioPeak > 0.01f);

  // 3. Seek: restart the movie audio at the seek position and continue on the
  //    audio clock without a large drift/resync.
  CHECK_MSG(player.seek(0.5), "seek failed");
  CHECK_MSG(fabs(player.av().video().positionSeconds() - 0.5) < 0.04,
            player.av().video().positionSeconds());
  frame = player.stepFrames(2);
  CHECK_MSG(player.av().video().positionSeconds() > 0.49 &&
                player.av().video().positionSeconds() < 0.58,
            player.av().video().positionSeconds());
  CHECK_MSG(frame.movieAudioPeak > 0.01f, frame.movieAudioPeak);
  CHECK(player.stats().seeks >= 1);
  CHECK(player.capture().lastFrameIndex() >= 12 &&
        player.capture().lastFrameIndex() <= 16);
  CHECK_MSG(player.stats().maxAbsDriftSeconds <= 1e-3,
            player.stats().maxAbsDriftSeconds);

  // 4. Finite loop (loop-count 1 = one extra play): movie audio restarts at 0
  //    at the wrap, total audio rendered is two clip lengths.
  CHECK(player.stop());
  dg::video::PlaybackOptions loopOptions;
  loopOptions.loopCount = 1;
  CHECK_MSG(player.preloadMovie("00", loopOptions, &err), err);
  const uint64_t uploadsBeforeLoop = player.capture().uploads();
  const uint64_t audioBeforeLoop = player.stats().audioFramesRendered;
  CHECK(player.play(0.0));
  steps = 0;
  ended = false;
  while (steps < 300) {
    frame = player.stepFrame();
    ++steps;
    if (frame.videoState == dg::runtime::VideoServiceState::Ended) {
      ended = true;
      break;
    }
  }
  CHECK(ended);
  CHECK_MSG(steps == 130, steps);
  CHECK_MSG(player.stats().videoLoops == 1, player.stats().videoLoops);
  // uploadsBeforeLoop was taken after preload (which uploads frame 0 once);
  // the 130 playback ticks present 51 frames across the two plays.
  CHECK_MSG(player.capture().uploads() - uploadsBeforeLoop == 51u,
            player.capture().uploads() - uploadsBeforeLoop);
  CHECK_MSG(player.stats().audioFramesRendered - audioBeforeLoop == 104000u,
            player.stats().audioFramesRendered - audioBeforeLoop);
  CHECK(player.stats().peakMovieAudio > 0.05f);
  CHECK(!player.movieAudioVoiceActive());
}

void testHostPlayerRealAssets() {
  const std::string cache = dg::host_av::defaultHostAvCacheRoot();
  if (!dg::host_av::hostAvCacheLooksUsable(cache)) {
    std::cout << "SKIP real-asset host A/V test: cache not staged at " << cache
              << "\n";
    return;
  }
  if (!ffmpegAvailable()) {
    std::cout << "SKIP real-asset host A/V test: ffmpeg/ffprobe missing\n";
    return;
  }
  dg::host_av::HostAvPlayerConfig cfg;
  cfg.cacheRoot = cache;
  cfg.repoRoot = DG_HOST_AV_REPO_ROOT;
  cfg.enableCueAudio = true;
  cfg.verifyPackSha256 = false;  // verified by prepare_host_av_cache.py
  dg::host_av::HostAvPlayer player(cfg);
  std::string err;
  CHECK_MSG(player.init(&err), err);
  if (!player.initialized()) return;
  auto* service = player.audioService();
  CHECK(service != nullptr);
  if (service == nullptr) return;
  CHECK(service->isInitialized());

  std::map<dg::audio::AudioRequestId, dg::audio::AudioCommandResult> results;
  std::map<std::string, int> eventCounts;
  auto stepN = [&](int n, float* lastPeak) {
    float peak = 0.0f;
    for (int i = 0; i < n; ++i) {
      const dg::host_av::HostAvFrame f = player.stepFrame();
      peak = std::max(peak, f.cueAudioPeak);
      if (lastPeak != nullptr) *lastPeak = f.cueAudioPeak;
      for (const auto& r : player.cueResults()) results[r.requestId] = r;
      for (const auto& ev : player.cueEvents()) {
        eventCounts[dg::audio::cueEventTypeName(ev.type)]++;
      }
      player.clearCueEvents();
    }
    return peak;
  };
  auto getResult = [&](dg::audio::AudioRequestId id) {
    const auto it = results.find(id);
    return it == results.end() ? dg::audio::AudioCommandResult{} : it->second;
  };

  // 1. Real streaming BGM from audio_bgm.dgpack, pause/resume.
  const auto bgmReq = player.playBgm("bgm/bgm150_2");
  CHECK(bgmReq != dg::audio::kInvalidAudioRequestId);
  const float peakBgmStart = stepN(12, nullptr);
  const auto bgmResult = getResult(bgmReq);
  CHECK_MSG(bgmResult.ok, dg::audio::cueStatusName(bgmResult.status));
  CHECK(std::string(bgmResult.resolvedAssetId) == "bgm/bgm150_2");
  CHECK(bgmResult.slot == dg::audio::BgmSlot::A);
  CHECK(service->stats().activeBgm == 1);
  CHECK_MSG(peakBgmStart > 0.01f, peakBgmStart);

  player.setBgmPaused(dg::audio::BgmSlot::A, true);
  (void)stepN(2, nullptr);  // drain the queued pause command
  float pausedStepPeak = 1.0f;
  const float peakPaused = stepN(8, &pausedStepPeak);
  CHECK_MSG(peakPaused == 0.0f, peakPaused);
  CHECK(pausedStepPeak == 0.0f);
  CHECK(service->stats().activeBgm == 1);
  player.setBgmPaused(dg::audio::BgmSlot::A, false);
  const float peakResumed = stepN(8, nullptr);
  CHECK_MSG(peakResumed > 0.01f, peakResumed);

  // 2. Real one-shot SE from audio_se.dgpack.
  const auto seReq = player.playSe("se/ClickButton");
  const float peakSe = stepN(6, nullptr);
  const auto seResult = getResult(seReq);
  CHECK_MSG(seResult.ok, dg::audio::cueStatusName(seResult.status));
  CHECK(std::string(seResult.resolvedAssetId) == "se/ClickButton");
  CHECK(seResult.playbackId != 0);
  CHECK_MSG(peakSe > 0.01f, peakSe);
  (void)stepN(30, nullptr);
  CHECK(service->stats().activeSe == 0);

  // 3. Real looping SE (625 ms clip) survives past its clip length.
  dg::audio::PlayOptions seLoopOpts;
  seLoopOpts.loop = dg::audio::LoopMode::ForceLoop;
  const auto seLoopReq = player.playSe("se/ExpGauge_Loop", seLoopOpts);
  (void)stepN(6, nullptr);
  const auto seLoopResult = getResult(seLoopReq);
  CHECK_MSG(seLoopResult.ok, dg::audio::cueStatusName(seLoopResult.status));
  CHECK(seLoopResult.playbackId != 0);
  const float peakSeLoopTail = stepN(66, nullptr);
  CHECK(service->stats().activeSe >= 1);
  CHECK_MSG(peakSeLoopTail > 0.01f, peakSeLoopTail);
  player.stopSe(seLoopResult.playbackId);
  (void)stepN(4, nullptr);
  CHECK(service->stats().activeSe == 0);

  // 4. Real voice clip from audio_voice.dgpack triggers BGM ducking (0.398
  //    attack 50 ms / release 250 ms per audio_cue_manifest.json).
  const auto voiceReq = player.playVoice("voice/BAR_F_NEXTBATTLE_PHASE000_000");
  (void)stepN(10, nullptr);
  const auto voiceResult = getResult(voiceReq);
  CHECK_MSG(voiceResult.ok, dg::audio::cueStatusName(voiceResult.status));
  CHECK(voiceResult.playbackId != 0);
  CHECK(service->stats().activeVoice >= 1);
  CHECK_MSG(fabs(service->stats().bgmDuckFactor - 0.398f) <= 0.01f,
            service->stats().bgmDuckFactor);
  player.stopVoice(voiceResult.playbackId, 0.0f);
  (void)stepN(40, nullptr);
  CHECK(service->stats().activeVoice == 0);
  CHECK_MSG(service->stats().bgmDuckFactor > 0.99f,
            service->stats().bgmDuckFactor);

  // 5. Crossfade to a second real BGM (slot A -> B, 400 ms) then stop all.
  const auto bgm2Req = player.playBgm("bgm/bgm140");
  const float peakCrossfade = stepN(36, nullptr);
  const auto bgm2Result = getResult(bgm2Req);
  CHECK_MSG(bgm2Result.ok, dg::audio::cueStatusName(bgm2Result.status));
  CHECK(std::string(bgm2Result.resolvedAssetId) == "bgm/bgm140");
  CHECK(bgm2Result.slot == dg::audio::BgmSlot::B);
  CHECK(service->stats().activeBgm == 1);
  CHECK_MSG(peakCrossfade > 0.01f, peakCrossfade);
  player.stopAllBgm(0.0f);
  const float peakStopped = stepN(6, nullptr);
  CHECK(service->stats().activeBgm == 0);
  CHECK_MSG(peakStopped == 0.0f, peakStopped);

  CHECK(results.size() == 10);
  int okCount = 0;
  for (const auto& kv : results) {
    if (kv.second.ok) ++okCount;
  }
  CHECK(okCount == 10);
  CHECK(eventCounts["BgmStarted"] == 2);
  CHECK(eventCounts["BgmStopped"] == 2);
  CHECK(eventCounts["SeStarted"] == 2);
  CHECK(eventCounts["SeFinished"] == 1);
  CHECK(eventCounts["SeStopped"] == 1);
  CHECK(eventCounts["VoiceStarted"] == 1);
  CHECK(eventCounts["VoiceStopped"] == 1);
  const auto& cs = player.stats().cueAudio;
  CHECK(cs.playOk == 5);
  CHECK(cs.playFailures == 0);
  CHECK(cs.assetUnavailable == 0);
  CHECK(cs.renderExceptions == 0);
  CHECK(cs.commandsDropped == 0);

  // 6. Real converted movie_00 (26 frames, 52,000 decoded audio frames) on
  //    the audio-master clock through VideoService (FFmpeg CLI source).
  const uint64_t uploadsBefore = player.capture().uploads();
  CHECK_MSG(player.preloadMovie("00", &err), err);
  CHECK(player.av().video().hasAudioTrack());
  CHECK_MSG(player.movieAudioFrames() == 52000u, player.movieAudioFrames());
  CHECK_MSG(player.play(0.0), "movie 00 play failed");
  int steps = 0;
  bool ended = false;
  dg::host_av::HostAvFrame frame;
  while (steps < 200) {
    frame = player.stepFrame();
    ++steps;
    if (frame.videoState == dg::runtime::VideoServiceState::Ended) {
      ended = true;
      break;
    }
  }
  CHECK(ended);
  CHECK_MSG(steps == 65, steps);
  CHECK_MSG(near(frame.videoPositionSeconds, 1.083333, 1e-4),
            frame.videoPositionSeconds);
  CHECK_MSG(player.stats().maxAbsDriftSeconds <= 1e-6,
            player.stats().maxAbsDriftSeconds);
  CHECK(player.stats().audioDrivenClockUpdates == 65);
  CHECK(player.stats().videoAudioDrivenUpdates == 65);
  CHECK(player.stats().audioFramesRendered == 52000);
  CHECK(player.stats().peakMovieAudio == 0.0f);  // release AAC track is silent
  CHECK(!player.movieAudioVoiceActive());
  CHECK(player.capture().uploads() - uploadsBefore == 26u);
  CHECK(player.capture().uploads() == 26u);
  CHECK(player.capture().uploadFailures() == 0);
  CHECK(player.capture().uniqueFrameHashes() == 26u);
  CHECK(player.capture().lastFrameIndex() == 25u);
  CHECK(player.capture().lastWidth() == 1280u);
  CHECK(player.capture().lastHeight() == 720u);
  CHECK(player.capture().lastSizeBytes() == 1280u * 720u * 4u);
  CHECK(player.capture().lastMeanLuma() > 0.1);
  CHECK_MSG(player.capture().firstFrameHash() !=
                player.capture().lastFrameHash(),
            "first and last frame hashes must differ");

  // 7. Real silent movie_51 (no audio track): AvRuntime forces the platform
  //    timeline; video advances wall-driven with 42 unique captured frames.
  const uint64_t platformBefore = player.stats().platformFallbackUpdates;
  const uint64_t wallBefore = player.stats().videoWallDrivenUpdates;
  const uint64_t videoAudioDrivenBefore =
      player.stats().videoAudioDrivenUpdates;
  CHECK_MSG(player.preloadMovie("51", &err), err);
  CHECK(!player.av().video().hasAudioTrack());
  CHECK(!player.hasMovieAudio());
  CHECK(player.movieAudioFrames() == 0);
  CHECK(player.play(0.0));
  steps = 0;
  ended = false;
  while (steps < 300) {
    frame = player.stepFrame();
    ++steps;
    if (frame.videoState == dg::runtime::VideoServiceState::Ended) {
      ended = true;
      break;
    }
  }
  CHECK(ended);
  CHECK_MSG(steps == 105, steps);
  CHECK_MSG(player.stats().platformFallbackUpdates - platformBefore == 105u,
            player.stats().platformFallbackUpdates - platformBefore);
  CHECK(player.stats().videoWallDrivenUpdates - wallBefore == 105u);
  // preloadMovie resets the scheduler/clock stats for the new movie; a silent
  // movie never drives the clock from audio.
  CHECK(player.stats().audioDrivenClockUpdates == 0);
  // VideoService stats are cumulative across preloads; the silent movie adds
  // zero audio-driven video updates.
  CHECK(player.stats().videoAudioDrivenUpdates == videoAudioDrivenBefore);
  CHECK(frame.videoPositionSeconds > 1.74 &&
        frame.videoPositionSeconds <= 1.7501);
  CHECK(player.capture().uploads() == 26u + 42u);
  CHECK(player.capture().uniqueFrameHashes() >= 26u);
  CHECK(player.capture().lastFrameIndex() == 41u);
  CHECK(player.capture().lastMeanLuma() > 0.1);

  // 8. Real long movie_04 (30 fps, 301 frames, 481,600 decoded audio frames):
  //    full 10.033 s playback on the audio-master clock, 602 deterministic
  //    steps, zero drift, all 301 frames presented and hashed.
  const uint64_t uploadsBefore04 = player.capture().uploads();
  const uint64_t audioBefore04 = player.stats().audioFramesRendered;
  const uint64_t videoAudioBefore04 = player.stats().videoAudioDrivenUpdates;
  CHECK_MSG(player.preloadMovie("04", &err), err);
  CHECK(player.av().video().hasAudioTrack());
  CHECK_MSG(player.movieAudioFrames() == 481600u, player.movieAudioFrames());
  CHECK(player.stats().movieAudioDecodeFrames == 481600);
  CHECK(player.stats().movieAudioTrimFrames == 0);
  CHECK(player.av().video().videoInfo().frameCount == 301);
  CHECK_MSG(player.play(0.0), "movie 04 play failed");
  steps = 0;
  ended = false;
  while (steps < 700) {
    frame = player.stepFrame();
    ++steps;
    if (frame.videoState == dg::runtime::VideoServiceState::Ended) {
      ended = true;
      break;
    }
  }
  CHECK(ended);
  CHECK_MSG(steps == 602, steps);
  CHECK_MSG(near(frame.videoPositionSeconds, 10.033333, 1e-4),
            frame.videoPositionSeconds);
  CHECK_MSG(near(frame.audioSeconds, 10.033333, 1e-4), frame.audioSeconds);
  CHECK(player.stats().audioFramesRendered - audioBefore04 == 602ull * 800ull);
  CHECK(player.stats().videoAudioDrivenUpdates - videoAudioBefore04 == 602u);
  // platformFallbackUpdates is reset by preloadMovie; movie_04 is driven only
  // by its audio clock.
  CHECK(player.stats().platformFallbackUpdates == 0u);
  CHECK(player.stats().audioDrivenClockUpdates == 602u);
  CHECK_MSG(player.stats().maxAbsDriftSeconds <= 1e-6,
            player.stats().maxAbsDriftSeconds);
  CHECK(player.stats().peakMovieAudio == 0.0f);  // release AAC track is silent
  CHECK(!player.movieAudioVoiceActive());
  CHECK_MSG(player.capture().uploads() - uploadsBefore04 == 301u,
            player.capture().uploads() - uploadsBefore04);
  CHECK(player.capture().uniqueFrameHashes() >= 301u);
  CHECK(player.capture().lastFrameIndex() == 300u);
  CHECK(player.capture().lastWidth() == 1280u);
  CHECK(player.capture().lastHeight() == 720u);
  CHECK(player.capture().lastMeanLuma() > 0.05);
}

}  // namespace

int main() {
  const auto dir = makeTempDir("main");
  testFrameCapture();
  testMovieAudioStream();
  testWavLoading(dir);
  testSyntheticMp4(dir);
  testHostPlayerMissingCache(dir);
  testHostPlayerSyntheticToneMovie(dir);
  testHostPlayerRealAssets();
  std::error_code ec;
  std::filesystem::remove_all(dir, ec);
  std::cout << "dg_host_av_tests: checks=" << gChecks
            << " failures=" << gFailures << "\n";
  return gFailures == 0 ? 0 : 1;
}
