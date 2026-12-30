// PS4 console smoke ELF for task p63: real H.264/AAC software decode
// (FFmpeg 6.1.6 cross-built for Orbis, see scripts/ps4/ci/build-ffmpeg-orbis.sh)
// -> dg_video BT.709 limited-range RGBA8 conversion with real linesize/stride
// handling -> sceVideoOut triple-buffered 0x80000000 scanout via
// Ps4OrbisDirectMemoryAllocator / Ps4VideoOutUploader, paced by the
// Ps4AudioOutClock A/V master clock fed with decoded AAC grains (5.333 ms per
// 256-frame 48 kHz grain), falling back to the process clock for video-only
// movies such as index 51.
//
// Runtime arguments:
//   --video <path>       MP4 to decode (default /app0/sample.mp4)
//   --max-frames N       stop after N decoded frames (0 = whole file)
//   --hold-ms N          keep the last frame on screen after EOF (default 500)
//   --no-audio           force process-clock pacing even if audio exists
//   --log-every N        per-frame log cadence (0 = first/every 120/last)
//
// Exit codes: 0 PASS, 1 usage, 2 decoder open failure, 3 VideoOut failure.
// No decode stub, no synthetic frames: every presented frame comes from the
// MP4 passed on the command line. Console execution requires copying a
// prepared uniform720 sample (e.g. /app0/sample.mp4) onto the PS4; no PS4
// hardware is exercised by the build itself.
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "video/ps4/video_smoke_decode.h"
#include "video/ps4_audio_clock.h"
#include "video/ps4_videoout.h"
#include "video/ps4_videoout_orbis.h"
#include "video/video_types.h"

namespace {

constexpr uint32_t kGrainFrames = 256;
constexpr uint32_t kSampleRate = 48000;

uint64_t fnv1a64(const uint8_t* data, size_t size, uint64_t seed = 1469598103934665603ull) {
  uint64_t h = seed;
  for (size_t i = 0; i < size; ++i) {
    h ^= data[i];
    h *= 1099511628211ull;
  }
  return h;
}

struct Options {
  std::string video = "/app0/sample.mp4";
  uint32_t maxFrames = 0;
  uint32_t holdMs = 500;
  uint32_t logEvery = 0;
  bool noAudio = false;
};

void usage() {
  std::printf(
      "usage: dg_ps4_video_decode_smoke [--video <path.mp4>] [--max-frames N] "
      "[--hold-ms N] [--no-audio] [--log-every N]\n");
}

bool parseArgs(int argc, char** argv, Options* out) {
  for (int i = 1; i < argc; ++i) {
    const char* a = argv[i];
    auto nextValue = [&](const char* name) -> const char* {
      if (i + 1 >= argc) {
        std::printf("video-decode-smoke: missing value for %s\n", name);
        return nullptr;
      }
      return argv[++i];
    };
    if (std::strcmp(a, "--video") == 0) {
      const char* v = nextValue(a);
      if (v == nullptr) return false;
      out->video = v;
    } else if (std::strcmp(a, "--max-frames") == 0) {
      const char* v = nextValue(a);
      if (v == nullptr) return false;
      out->maxFrames = static_cast<uint32_t>(std::strtoul(v, nullptr, 10));
    } else if (std::strcmp(a, "--hold-ms") == 0) {
      const char* v = nextValue(a);
      if (v == nullptr) return false;
      out->holdMs = static_cast<uint32_t>(std::strtoul(v, nullptr, 10));
    } else if (std::strcmp(a, "--log-every") == 0) {
      const char* v = nextValue(a);
      if (v == nullptr) return false;
      out->logEvery = static_cast<uint32_t>(std::strtoul(v, nullptr, 10));
    } else if (std::strcmp(a, "--no-audio") == 0) {
      out->noAudio = true;
    } else if (std::strcmp(a, "--help") == 0 || std::strcmp(a, "-h") == 0) {
      usage();
      std::exit(0);
    } else {
      std::printf("video-decode-smoke: unknown argument %s\n", a);
      return false;
    }
  }
  return true;
}

}  // namespace

int main(int argc, char** argv) {
  std::setvbuf(stdout, nullptr, _IONBF, 0);
  std::setvbuf(stderr, nullptr, _IONBF, 0);

  Options opt;
  if (!parseArgs(argc, argv, &opt)) {
    usage();
    return 1;
  }

  using namespace dg::video;
  using namespace dg::video::smoke;

  std::string error;
  SmokeVideoDecoder decoder;
  if (!decoder.open(opt.video, &error)) {
    std::printf("DG_VIDEO_SMOKE_FAIL stage=decoder_open error=%s\n", error.c_str());
    return 2;
  }
  const uint32_t width = decoder.width();
  const uint32_t height = decoder.height();
  if (width == 0 || height == 0 || (width & 1u) != 0 || (height & 1u) != 0 ||
      width > 1920 || height > 1080) {
    std::printf("DG_VIDEO_SMOKE_FAIL stage=dimensions reason=unsupported %ux%u\n",
                width, height);
    return 2;
  }
  if (decoder.codecName() != "h264") {
    std::printf("DG_VIDEO_SMOKE_FAIL stage=codec got=%s expect=h264\n",
                decoder.codecName().c_str());
    return 2;
  }
  double fps = decoder.fps();
  if (!(fps > 0.0)) {
    fps = 24.0;
  }
  std::printf(
      "video-decode-smoke: opened %s codec=%s pix_fmt=%s %ux%u fps=%.3f "
      "declared_frames=%u duration=%.6f\n",
      opt.video.c_str(), decoder.codecName().c_str(),
      decoder.pixelFormatName().c_str(), width, height, fps,
      decoder.declaredFrameCount(), decoder.durationSeconds());

  // Optional AAC decode -> stereo S16 48 kHz PCM chunks for the A/V clock hook.
  SmokeAudioDecoder audio;
  std::vector<SmokeAudioChunk> audioChunks;
  uint64_t audioTotalFrames = 0;
  bool audioActive = false;
  if (!opt.noAudio) {
    std::string audioError;
    if (audio.open(opt.video, &audioError)) {
      if (!audio.decodeAll(&audioChunks, &audioError)) {
        std::printf("video-decode-smoke: audio decode failed: %s\n",
                    audioError.c_str());
        // Fall back to the documented process clock instead of failing video.
        audioChunks.clear();
      } else {
        for (const auto& c : audioChunks) audioTotalFrames += c.frames;
        audioActive = audioTotalFrames > 0;
      }
    } else if (audioError.find("no audio stream") == std::string::npos) {
      std::printf("video-decode-smoke: audio open failed (process clock fallback): %s\n",
                  audioError.c_str());
    } else {
      std::printf("video-decode-smoke: no audio stream (process clock fallback)\n");
    }
  }
  if (audioActive) {
    std::printf("video-decode-smoke: audio codec=%s input=%dHz/%dch chunks=%zu "
                "pcm_frames=%llu\n",
                audio.codecName().c_str(), audio.sampleRate(), audio.channels(),
                audioChunks.size(),
                static_cast<unsigned long long>(audioTotalFrames));
  } else {
    std::printf("video-decode-smoke: clock=process (video-only fallback)\n");
  }

  Ps4OrbisVideoClock videoClock;
  Ps4OrbisVideoOutDevice device;
  Ps4OrbisDirectMemoryAllocator allocator;
  Ps4VideoOutConfig config;
  config.width = width;
  config.height = height;
  config.bufferCount = 3;
  Ps4VideoOutUploader uploader(&device, &videoClock, &allocator, config);
  if (!uploader.openSurface(width, height, &error)) {
    std::printf("DG_VIDEO_SMOKE_FAIL stage=videoout_open error=%s\n", error.c_str());
    return 3;
  }
  const Ps4VideoOutBufferLayout layout = uploader.surface().layout();
  std::printf("video-decode-smoke: videoout open handle=%d buffers=%u "
              "pitch_bytes=%u frame_bytes=%llu total_bytes=%llu format=0x%08x\n",
              static_cast<int>(uploader.surface().handle()), layout.bufferCount,
              layout.pitchBytes, static_cast<unsigned long long>(layout.frameBytes),
              static_cast<unsigned long long>(layout.totalBytes),
              static_cast<unsigned int>(config.format));

  // A/V master clock hook. With audio, decoded PCM grains are submitted in
  // real time at 48 kHz / 256 frames (5.333 ms) into Ps4AudioOutClock; without
  // audio, process time is the master clock.
  Ps4AudioOutClock audioClock;
  bool audioAnchored = false;
  if (audioActive) {
    audioAnchored = audioClock.anchor(audioChunks.front().ptsSeconds);
    if (!audioAnchored) {
      std::printf("DG_VIDEO_SMOKE_FAIL stage=clock_anchor\n");
      uploader.onVideoClosed();
      return 3;
    }
    audioClock.setPlaying(true);
  }
  const uint64_t startMicros = videoClock.nowMicros();
  uint64_t grainsSubmitted = 0;
  uint64_t audioContentConsumed = 0;
  auto pumpAudio = [&](uint64_t nowMicros) {
    if (!audioActive) return;
    // Number of 256-frame grains whose 48 kHz presentation time has elapsed.
    const uint64_t elapsed = nowMicros >= startMicros ? nowMicros - startMicros : 0;
    const uint64_t dueGrains = (elapsed * kSampleRate) /
                               (static_cast<uint64_t>(kGrainFrames) * 1000000ull) + 1ull;
    while (grainsSubmitted < dueGrains) {
      const uint64_t remaining =
          audioTotalFrames > audioContentConsumed
              ? audioTotalFrames - audioContentConsumed
              : 0;
      const uint32_t content = static_cast<uint32_t>(
          remaining < kGrainFrames ? remaining : kGrainFrames);
      audioClock.submitGrain(kGrainFrames, content);
      audioContentConsumed += content;
      ++grainsSubmitted;
    }
  };
  auto masterMediaSeconds = [&](uint64_t nowMicros) -> double {
    if (audioActive) {
      return audioClock.mediaTimeSeconds();
    }
    return nowMicros >= startMicros
               ? static_cast<double>(nowMicros - startMicros) / 1000000.0
               : 0.0;
  };

  std::vector<uint8_t> rgba;
  uint32_t decoded = 0;
  uint32_t presented = 0;
  uint32_t nonBlackFrames = 0;
  uint64_t firstHash = 0;
  uint64_t lastHash = 0;
  bool haveHash = false;
  bool ok = true;
  std::string failStage;
  std::string failDetail;

  for (;;) {
    if (opt.maxFrames != 0 && decoded >= opt.maxFrames) break;
    SmokeVideoFrame frame;
    const int rc = decoder.nextVideoFrame(&frame, &error);
    if (rc < 0) {
      ok = false;
      failStage = "decode";
      failDetail = error;
      break;
    }
    if (rc == 0) break;

    VideoFrameView yuvView;
    if (!SmokeVideoDecoder::makeFrameView(frame, &yuvView, &error)) {
      ok = false;
      failStage = "frame_view";
      failDetail = error;
      break;
    }
    if (!SmokeVideoDecoder::frameToRgba8(frame, &rgba, &error)) {
      ok = false;
      failStage = "rgba8";
      failDetail = error;
      break;
    }
    const size_t pixels = static_cast<size_t>(width) * height;
    if (rgba.size() != pixels * 4u) {
      ok = false;
      failStage = "rgba_size";
      failDetail = "unexpected RGBA byte count";
      break;
    }

    uint64_t nonBlackPixels = 0;
    for (size_t i = 0; i < pixels; ++i) {
      const uint8_t r = rgba[i * 4 + 0];
      const uint8_t g = rgba[i * 4 + 1];
      const uint8_t b = rgba[i * 4 + 2];
      if (r > 8 || g > 8 || b > 8) ++nonBlackPixels;
      if (rgba[i * 4 + 3] != 255) {
        ok = false;
        failStage = "alpha";
        failDetail = "RGBA alpha != 255";
        break;
      }
    }
    if (!ok) break;
    if (nonBlackPixels * 100u >= pixels) ++nonBlackFrames;
    const uint64_t hash = fnv1a64(rgba.data(), rgba.size());
    if (!haveHash) {
      firstHash = hash;
      haveHash = true;
    }
    lastHash = hash;

    // Hold presentation until the master clock reaches this frame's PTS.
    const double targetSeconds = frame.ptsSeconds;
    for (;;) {
      const uint64_t now = videoClock.nowMicros();
      pumpAudio(now);
      if (masterMediaSeconds(now) + 1e-6 >= targetSeconds) break;
      videoClock.sleepMicros(1000);
    }

    VideoFrameView rgbaView;
    rgbaView.width = width;
    rgbaView.height = height;
    rgbaView.format = PixelFormat::Rgba8;
    rgbaView.stride = width * 4u;
    rgbaView.data = rgba.data();
    rgbaView.sizeBytes = rgba.size();
    rgbaView.frameIndex = frame.index;
    rgbaView.frameTimestampSeconds = frame.ptsSeconds;
    rgbaView.mediaTimeSeconds = frame.ptsSeconds;
    if (!uploader.upload(rgbaView, &error)) {
      ok = false;
      failStage = "upload";
      failDetail = error;
      break;
    }
    ++presented;
    ++decoded;

    const bool logThis =
        presented == 1 ||
        (opt.logEvery != 0 ? (presented % opt.logEvery == 0)
                           : (presented % 120 == 0));
    if (logThis) {
      const double master = masterMediaSeconds(videoClock.nowMicros());
      std::printf(
          "video-decode-smoke: frame=%u pts=%.6f master=%.6f key=%d "
          "stride=%d/%d/%d nonblack_px=%llu fnv64=%016llx flips=%llu\n",
          frame.index, frame.ptsSeconds, master, frame.keyframe ? 1 : 0,
          frame.stride[0], frame.stride[1], frame.stride[2],
          static_cast<unsigned long long>(nonBlackPixels),
          static_cast<unsigned long long>(hash),
          static_cast<unsigned long long>(uploader.surface().stats().flipsSubmitted));
    }
  }

  if (ok) {
    // Keep the final frame on screen briefly (the current scanout buffer stays
    // registered and scanned out until teardown).
    if (opt.holdMs > 0 && presented > 0) {
      const uint64_t holdUntil = videoClock.nowMicros() + static_cast<uint64_t>(opt.holdMs) * 1000ull;
      while (videoClock.nowMicros() < holdUntil) {
        const uint64_t now = videoClock.nowMicros();
        pumpAudio(now);
        const uint64_t left = holdUntil > now ? holdUntil - now : 0;
        videoClock.sleepMicros(left > 5000 ? 5000u : static_cast<uint32_t>(left));
      }
    }
    const uint64_t endMicros = videoClock.nowMicros();
    pumpAudio(endMicros);
    const double clockEnd = masterMediaSeconds(endMicros);
    if (presented == 0) {
      ok = false;
      failStage = "empty";
      failDetail = "no frames decoded";
    } else if (nonBlackFrames == 0) {
      ok = false;
      failStage = "black";
      failDetail = "no non-black frame decoded";
    } else if (presented > 1 && firstHash == lastHash) {
      ok = false;
      failStage = "static";
      failDetail = "all decoded frames identical";
    } else if (uploader.stats().failedUploads != 0 ||
               uploader.stats().uploads != presented) {
      ok = false;
      failStage = "upload_stats";
      failDetail = "uploader stats mismatch";
    } else if (audioActive &&
               (audioClock.stats().contentFrames == 0 ||
                !audioClock.available())) {
      ok = false;
      failStage = "audio_clock";
      failDetail = "audio clock did not consume content";
    }
    const Ps4VideoOutUploaderStats ustats = uploader.stats();
    const Ps4VideoOutStats sstats = uploader.surface().stats();
    const Ps4VideoOutBufferLayout finalLayout = uploader.surface().layout();
    std::printf(
        "video-decode-smoke: stats decoded=%u presented=%u nonblack_frames=%u "
        "uploads=%llu failed_uploads=%llu flips_submitted=%llu flips_completed=%llu "
        "bytes_copied=%llu buffers=%u frame_bytes=%llu clock_end=%.6f "
        "audio_grains=%llu audio_pcm_frames=%llu\n",
        decoded, presented, nonBlackFrames,
        static_cast<unsigned long long>(ustats.uploads),
        static_cast<unsigned long long>(ustats.failedUploads),
        static_cast<unsigned long long>(sstats.flipsSubmitted),
        static_cast<unsigned long long>(sstats.flipsCompleted),
        static_cast<unsigned long long>(sstats.bytesCopied),
        finalLayout.bufferCount,
        static_cast<unsigned long long>(finalLayout.frameBytes), clockEnd,
        static_cast<unsigned long long>(audioClock.stats().grainsSubmitted),
        static_cast<unsigned long long>(audioClock.stats().contentFrames));
    std::printf("video-decode-smoke: first_fnv64=%016llx last_fnv64=%016llx\n",
                static_cast<unsigned long long>(firstHash),
                static_cast<unsigned long long>(lastHash));
  }

  uploader.onVideoClosed();
  if (uploader.isOpen() || uploader.surface().isOpen()) {
    std::printf("DG_VIDEO_SMOKE_FAIL stage=teardown videoout still open\n");
    return 3;
  }
  if (!ok) {
    std::printf("DG_VIDEO_SMOKE_FAIL stage=%s error=%s\n", failStage.c_str(),
                failDetail.c_str());
    return 3;
  }
  std::printf("DG_VIDEO_SMOKE_PASS frames=%u clock_end=%.6f audio_grains=%llu "
              "first_fnv64=%016llx last_fnv64=%016llx\n",
              presented, masterMediaSeconds(videoClock.nowMicros()),
              static_cast<unsigned long long>(audioClock.stats().grainsSubmitted),
              static_cast<unsigned long long>(firstHash),
              static_cast<unsigned long long>(lastHash));
  return 0;
}
