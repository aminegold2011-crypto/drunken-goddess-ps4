// Host-side decode smoke test for task p63.
//
// Runs the exact same dg::video::smoke decode core that the PS4 ELF uses
// (src/video/ps4/video_smoke_decode.cpp) against a real converted uniform720
// MP4 (or an original extracted movie): FFmpeg H.264 -> YUV420p (with real
// linesize/stride checks) -> dg_video BT.709 limited-range RGBA8, plus AAC ->
// stereo S16 48 kHz PCM feeding Ps4AudioOutClock grains. No synthetic frames
// and no decode stubs are involved.
//
// Usage:
//   video_smoke_host_test --video <path.mp4> [--expect-frames N]
//       [--expect-width 1280] [--expect-height 720] [--expect-audio|--expect-no-audio]
//       [--dump-yuv0 <file>] [--dump-rgba0 <file>] [--max-frames N]
// Exit code 0 on PASS, 1 on verification failure, 2 on usage/IO error.
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "video/ps4/video_smoke_decode.h"
#include "video/video_convert.h"
#include "video/video_types.h"
#include "video/ps4_audio_clock.h"

namespace {

struct Args {
  std::string video;
  std::string dumpYuv0;
  std::string dumpRgba0;
  uint32_t expectFrames = 0;
  uint32_t expectWidth = 1280;
  uint32_t expectHeight = 720;
  uint32_t maxFrames = 0;
  bool expectAudio = false;
  bool expectNoAudio = false;
  bool allowSilentAudio = false;
  bool hasExpectFrames = false;
};

void usage() {
  std::fprintf(stderr,
               "usage: video_smoke_host_test --video <path.mp4> "
               "[--expect-frames N] [--expect-width W] [--expect-height H] "
               "[--expect-audio|--expect-no-audio] [--allow-silent-audio] "
               "[--dump-yuv0 <file>] [--dump-rgba0 <file>] [--max-frames N]\n");
}

bool parseArgs(int argc, char** argv, Args* out) {
  for (int i = 1; i < argc; ++i) {
    const std::string a = argv[i];
    auto needValue = [&](const char* name) -> const char* {
      if (i + 1 >= argc) {
        std::fprintf(stderr, "missing value for %s\n", name);
        return nullptr;
      }
      return argv[++i];
    };
    if (a == "--video") {
      const char* v = needValue("--video");
      if (v == nullptr) return false;
      out->video = v;
    } else if (a == "--expect-frames") {
      const char* v = needValue("--expect-frames");
      if (v == nullptr) return false;
      out->expectFrames = static_cast<uint32_t>(std::strtoul(v, nullptr, 10));
      out->hasExpectFrames = true;
    } else if (a == "--expect-width") {
      const char* v = needValue("--expect-width");
      if (v == nullptr) return false;
      out->expectWidth = static_cast<uint32_t>(std::strtoul(v, nullptr, 10));
    } else if (a == "--expect-height") {
      const char* v = needValue("--expect-height");
      if (v == nullptr) return false;
      out->expectHeight = static_cast<uint32_t>(std::strtoul(v, nullptr, 10));
    } else if (a == "--max-frames") {
      const char* v = needValue("--max-frames");
      if (v == nullptr) return false;
      out->maxFrames = static_cast<uint32_t>(std::strtoul(v, nullptr, 10));
    } else if (a == "--dump-yuv0") {
      const char* v = needValue("--dump-yuv0");
      if (v == nullptr) return false;
      out->dumpYuv0 = v;
    } else if (a == "--dump-rgba0") {
      const char* v = needValue("--dump-rgba0");
      if (v == nullptr) return false;
      out->dumpRgba0 = v;
    } else if (a == "--expect-audio") {
      out->expectAudio = true;
    } else if (a == "--expect-no-audio") {
      out->expectNoAudio = true;
    } else if (a == "--allow-silent-audio") {
      out->allowSilentAudio = true;
    } else if (a == "--help" || a == "-h") {
      usage();
      std::exit(0);
    } else {
      std::fprintf(stderr, "unknown argument: %s\n", a.c_str());
      return false;
    }
  }
  if (out->video.empty()) {
    std::fprintf(stderr, "--video is required\n");
    return false;
  }
  if (out->expectAudio && out->expectNoAudio) {
    std::fprintf(stderr, "--expect-audio and --expect-no-audio conflict\n");
    return false;
  }
  return true;
}

uint64_t fnv1a64(const uint8_t* data, size_t size, uint64_t seed = 1469598103934665603ull) {
  uint64_t h = seed;
  for (size_t i = 0; i < size; ++i) {
    h ^= data[i];
    h *= 1099511628211ull;
  }
  return h;
}

std::string hex64(uint64_t v) {
  char buf[17];
  std::snprintf(buf, sizeof(buf), "%016llx", static_cast<unsigned long long>(v));
  return std::string(buf);
}

bool writeFile(const std::string& path, const std::vector<uint8_t>& data) {
  if (path.empty()) return true;
  std::FILE* f = std::fopen(path.c_str(), "wb");
  if (f == nullptr) {
    std::fprintf(stderr, "cannot open %s for writing\n", path.c_str());
    return false;
  }
  const size_t n = std::fwrite(data.data(), 1, data.size(), f);
  const int rc = std::fclose(f);
  if (n != data.size() || rc != 0) {
    std::fprintf(stderr, "short write to %s\n", path.c_str());
    return false;
  }
  return true;
}

bool tightYuv420p(const dg::video::smoke::SmokeVideoFrame& f,
                  std::vector<uint8_t>* out, std::string* error) {
  const uint32_t w = f.width;
  const uint32_t h = f.height;
  const uint32_t cw = w / 2u;
  const uint32_t ch = h / 2u;
  out->resize(static_cast<size_t>(w) * h + 2u * static_cast<size_t>(cw) * ch);
  uint8_t* dst = out->data();
  for (uint32_t y = 0; y < h; ++y) {
    std::memcpy(dst + static_cast<size_t>(y) * w,
                f.plane[0] + static_cast<size_t>(y) * f.stride[0], w);
  }
  dst += static_cast<size_t>(w) * h;
  for (uint32_t y = 0; y < ch; ++y) {
    std::memcpy(dst + static_cast<size_t>(y) * cw,
                f.plane[1] + static_cast<size_t>(y) * f.stride[1], cw);
  }
  dst += static_cast<size_t>(cw) * ch;
  for (uint32_t y = 0; y < ch; ++y) {
    std::memcpy(dst + static_cast<size_t>(y) * cw,
                f.plane[2] + static_cast<size_t>(y) * f.stride[2], cw);
  }
  (void)error;
  return true;
}

}  // namespace

int main(int argc, char** argv) {
  Args args;
  if (!parseArgs(argc, argv, &args)) {
    usage();
    return 2;
  }

  using namespace dg::video;
  using namespace dg::video::smoke;

  std::string error;
  SmokeVideoDecoder dec;
  if (!dec.open(args.video, &error)) {
    std::printf("DG_VIDEO_HOST_DECODE_FAIL stage=open error=%s\n", error.c_str());
    return 1;
  }
  std::printf("DG_VIDEO_HOST_DECODE_OPEN path=%s codec=%s pix_fmt=%s %ux%u fps=%.3f "
              "declared_frames=%u duration=%.6f\n",
              args.video.c_str(), dec.codecName().c_str(),
              dec.pixelFormatName().c_str(), dec.width(), dec.height(), dec.fps(),
              dec.declaredFrameCount(), dec.durationSeconds());

  bool ok = true;
  if (dec.width() != args.expectWidth || dec.height() != args.expectHeight) {
    std::printf("DG_VIDEO_HOST_DECODE_FAIL stage=dimensions got=%ux%u expect=%ux%u\n",
                dec.width(), dec.height(), args.expectWidth, args.expectHeight);
    ok = false;
  }
  if (dec.codecName() != "h264") {
    std::printf("DG_VIDEO_HOST_DECODE_FAIL stage=codec got=%s expect=h264\n",
                dec.codecName().c_str());
    ok = false;
  }

  std::vector<uint8_t> rgba;
  std::vector<uint8_t> yuv0;
  uint32_t decoded = 0;
  uint32_t keyframes = 0;
  uint32_t nonBlackFrames = 0;
  uint32_t changedFrames = 0;
  uint64_t firstHash = 0;
  uint64_t prevHash = 0;
  uint64_t lastHash = 0;
  uint32_t firstNonBlack = 0;
  double firstPts = 0.0;
  double lastPts = 0.0;
  bool firstFrame = true;
  std::vector<uint8_t> firstRgba;

  for (;;) {
    if (args.maxFrames != 0 && decoded >= args.maxFrames) break;
    SmokeVideoFrame frame;
    const int rc = dec.nextVideoFrame(&frame, &error);
    if (rc < 0) {
      std::printf("DG_VIDEO_HOST_DECODE_FAIL stage=decode frame=%u error=%s\n",
                  decoded, error.c_str());
      ok = false;
      break;
    }
    if (rc == 0) break;

    if (frame.pixelFormat != 0) {
      std::printf("DG_VIDEO_HOST_DECODE_FAIL stage=pix_fmt frame=%u fmt=%d\n",
                  decoded, frame.pixelFormat);
      ok = false;
      break;
    }
    if (frame.width != args.expectWidth || frame.height != args.expectHeight) {
      std::printf("DG_VIDEO_HOST_DECODE_FAIL stage=frame_dims frame=%u got=%ux%u\n",
                  decoded, frame.width, frame.height);
      ok = false;
      break;
    }
    if (frame.hasPts && decoded > 0 && frame.ptsSeconds < lastPts - 1e-6) {
      std::printf("DG_VIDEO_HOST_DECODE_FAIL stage=pts frame=%u pts=%.6f prev=%.6f\n",
                  decoded, frame.ptsSeconds, lastPts);
      ok = false;
      break;
    }
    VideoFrameView view;
    if (!SmokeVideoDecoder::makeFrameView(frame, &view, &error)) {
      std::printf("DG_VIDEO_HOST_DECODE_FAIL stage=view frame=%u error=%s\n",
                  decoded, error.c_str());
      ok = false;
      break;
    }
    if (!SmokeVideoDecoder::frameToRgba8(frame, &rgba, &error)) {
      std::printf("DG_VIDEO_HOST_DECODE_FAIL stage=rgba frame=%u error=%s\n",
                  decoded, error.c_str());
      ok = false;
      break;
    }
    const size_t expectRgba = static_cast<size_t>(frame.width) * frame.height * 4u;
    if (rgba.size() != expectRgba) {
      std::printf("DG_VIDEO_HOST_DECODE_FAIL stage=rgba_size frame=%u got=%zu expect=%zu\n",
                  decoded, rgba.size(), expectRgba);
      ok = false;
      break;
    }

    // Count non-black pixels (any RGB channel > 8) and verify alpha is opaque.
    uint64_t nonBlackPixels = 0;
    uint64_t alphaBad = 0;
    uint64_t sumR = 0, sumG = 0, sumB = 0;
    const size_t pixels = static_cast<size_t>(frame.width) * frame.height;
    for (size_t i = 0; i < pixels; ++i) {
      const uint8_t r = rgba[i * 4 + 0];
      const uint8_t g = rgba[i * 4 + 1];
      const uint8_t b = rgba[i * 4 + 2];
      const uint8_t a = rgba[i * 4 + 3];
      sumR += r; sumG += g; sumB += b;
      if (r > 8 || g > 8 || b > 8) ++nonBlackPixels;
      if (a != 255) ++alphaBad;
    }
    if (alphaBad != 0) {
      std::printf("DG_VIDEO_HOST_DECODE_FAIL stage=alpha frame=%u bad=%llu\n",
                  decoded, static_cast<unsigned long long>(alphaBad));
      ok = false;
      break;
    }
    if (nonBlackPixels * 100u >= pixels) {
      ++nonBlackFrames;
      if (firstNonBlack == 0) firstNonBlack = decoded;
    }
    const uint64_t hash = fnv1a64(rgba.data(), rgba.size());
    if (firstFrame) {
      firstHash = hash;
      firstPts = frame.ptsSeconds;
      firstRgba = rgba;
      if (!args.dumpRgba0.empty() && !writeFile(args.dumpRgba0, rgba)) {
        return 2;
      }
      if (!args.dumpYuv0.empty()) {
        tightYuv420p(frame, &yuv0, &error);
        if (!writeFile(args.dumpYuv0, yuv0)) return 2;
      }
      std::printf("DG_VIDEO_HOST_DECODE_FRAME index=%u pts=%.6f key=%d stride=%d/%d/%d "
                  "nonblack_px=%llu mean_rgb=%.2f,%.2f,%.2f fnv64=%s\n",
                  frame.index, frame.ptsSeconds, frame.keyframe ? 1 : 0,
                  frame.stride[0], frame.stride[1], frame.stride[2],
                  static_cast<unsigned long long>(nonBlackPixels),
                  static_cast<double>(sumR) / pixels,
                  static_cast<double>(sumG) / pixels,
                  static_cast<double>(sumB) / pixels,
                  hex64(hash).c_str());
    } else {
      if (hash != prevHash) ++changedFrames;
      if (decoded == args.expectFrames - 1 || args.expectFrames == 0) {
        // printed below after loop
      }
    }
    if (frame.keyframe) ++keyframes;
    firstFrame = false;
    prevHash = hash;
    lastHash = hash;
    lastPts = frame.ptsSeconds;
    ++decoded;
  }

  std::printf("DG_VIDEO_HOST_DECODE_VIDEO frames=%u declared=%u keyframes=%u "
              "nonblack_frames=%u first_nonblack=%u changed_frames=%u "
              "first_pts=%.6f last_pts=%.6f first_fnv64=%s last_fnv64=%s\n",
              decoded, dec.declaredFrameCount(), keyframes, nonBlackFrames,
              firstNonBlack, changedFrames, firstPts, lastPts, hex64(firstHash).c_str(),
              hex64(lastHash).c_str());

  if (decoded == 0) {
    std::printf("DG_VIDEO_HOST_DECODE_FAIL stage=count decoded=0\n");
    ok = false;
  }
  if (args.hasExpectFrames && decoded != args.expectFrames) {
    std::printf("DG_VIDEO_HOST_DECODE_FAIL stage=frame_count got=%u expect=%u\n",
                decoded, args.expectFrames);
    ok = false;
  }
  if (dec.declaredFrameCount() != 0 && decoded != dec.declaredFrameCount() &&
      args.maxFrames == 0) {
    std::printf("DG_VIDEO_HOST_DECODE_FAIL stage=declared_vs_decoded decoded=%u declared=%u\n",
                decoded, dec.declaredFrameCount());
    ok = false;
  }
  if (nonBlackFrames == 0) {
    std::printf("DG_VIDEO_HOST_DECODE_FAIL stage=black_frames (no frame >=1%% non-black)\n");
    ok = false;
  }
  if (decoded > 1 && changedFrames == 0) {
    std::printf("DG_VIDEO_HOST_DECODE_FAIL stage=static_frames (all decoded frames identical)\n");
    ok = false;
  }

  // Audio + Ps4AudioOutClock hook.
  std::string audioSummary;
  SmokeAudioDecoder adec;
  const bool audioOpened = adec.open(args.video, &error);
  if (!audioOpened) {
    if (args.expectAudio) {
      std::printf("DG_VIDEO_HOST_DECODE_FAIL stage=audio_open error=%s\n", error.c_str());
      ok = false;
    } else {
      std::printf("DG_VIDEO_HOST_DECODE_AUDIO none reason=%s\n", error.c_str());
      audioSummary = "none";
      if (args.expectNoAudio) {
        // expected
      }
    }
  } else {
    if (args.expectNoAudio) {
      std::printf("DG_VIDEO_HOST_DECODE_FAIL stage=audio_unexpected codec=%s\n",
                  adec.codecName().c_str());
      ok = false;
    }
    std::vector<SmokeAudioChunk> chunks;
    if (!adec.decodeAll(&chunks, &error)) {
      std::printf("DG_VIDEO_HOST_DECODE_FAIL stage=audio_decode error=%s\n", error.c_str());
      ok = false;
    } else {
      uint64_t totalFrames = 0;
      uint64_t nonZeroSamples = 0;
      int64_t peak = 0;
      size_t chunkCursor = 0;
      uint32_t chunkOffset = 0;
      for (const auto& c : chunks) {
        if (c.frames == 0 || c.pcm.size() != static_cast<size_t>(c.frames) * 2u) {
          std::printf("DG_VIDEO_HOST_DECODE_FAIL stage=audio_chunk_size frames=%u pcm=%zu\n",
                      c.frames, c.pcm.size());
          ok = false;
          break;
        }
        totalFrames += c.frames;
        for (int16_t s : c.pcm) {
          if (s != 0) ++nonZeroSamples;
          const int64_t a = s < 0 ? -static_cast<int64_t>(s) : s;
          if (a > peak) peak = a;
        }
      }
      const bool silent = totalFrames == 0 || nonZeroSamples == 0 || peak < 64;
      if (silent && !args.allowSilentAudio) {
        std::printf("DG_VIDEO_HOST_DECODE_FAIL stage=audio_silence frames=%llu nonzero=%llu peak=%lld\n",
                    static_cast<unsigned long long>(totalFrames),
                    static_cast<unsigned long long>(nonZeroSamples),
                    static_cast<long long>(peak));
        ok = false;
      } else if (silent) {
        std::printf("DG_VIDEO_HOST_DECODE_NOTE audio_is_silent_in_source frames=%llu peak=%lld\n",
                    static_cast<unsigned long long>(totalFrames),
                    static_cast<long long>(peak));
      }
      // Feed the Ps4AudioOutClock in 256-frame grains at 48 kHz, mirroring the
      // console audio hook (audio content cursor + underrun debt).
      Ps4AudioOutClock clock;
      clock.anchor(chunks.front().ptsSeconds);
      clock.setPlaying(true);
      uint64_t remaining = totalFrames;
      uint64_t grains = 0;
      constexpr uint32_t kGrain = 256;
      while (remaining > 0) {
        const uint32_t content = static_cast<uint32_t>(
            remaining < kGrain ? remaining : kGrain);
        clock.submitGrain(kGrain, content);
        remaining -= content;
        ++grains;
        if (grains > 1000000) {
          std::printf("DG_VIDEO_HOST_DECODE_FAIL stage=clock_loop\n");
          ok = false;
          break;
        }
      }
      const double clockEnd = clock.mediaTimeSeconds();
      const double expectedEnd =
          chunks.front().ptsSeconds + static_cast<double>(grains * kGrain) / 48000.0;
      if (!clock.available() || !clock.isPlaying() ||
          std::abs(clockEnd - expectedEnd) > 1e-6 ||
          clock.stats().contentFrames != totalFrames) {
        std::printf("DG_VIDEO_HOST_DECODE_FAIL stage=clock got=%.6f expect=%.6f "
                    "content=%llu expect_content=%llu\n",
                    clockEnd, expectedEnd,
                    static_cast<unsigned long long>(clock.stats().contentFrames),
                    static_cast<unsigned long long>(totalFrames));
        ok = false;
      }
      (void)chunkCursor;
      (void)chunkOffset;
      std::printf("DG_VIDEO_HOST_DECODE_AUDIO codec=%s input_rate=%d input_channels=%d "
                  "chunks=%zu frames=%llu grains=%llu clock_anchor=%.6f clock_end=%.6f "
                  "nonzero=%llu peak=%lld\n",
                  adec.codecName().c_str(), adec.sampleRate(), adec.channels(),
                  chunks.size(), static_cast<unsigned long long>(totalFrames),
                  static_cast<unsigned long long>(grains),
                  chunks.front().ptsSeconds, clockEnd,
                  static_cast<unsigned long long>(nonZeroSamples),
                  static_cast<long long>(peak));
      audioSummary = "decoded";
    }
  }

  if (!ok) {
    std::printf("DG_VIDEO_HOST_DECODE_FAIL result=verification_failed\n");
    return 1;
  }
  std::printf("DG_VIDEO_HOST_DECODE_PASS frames=%u first_fnv64=%s last_fnv64=%s audio=%s\n",
              decoded, hex64(firstHash).c_str(), hex64(lastHash).c_str(),
              audioSummary.c_str());
  (void)firstRgba;
  return 0;
}
