// fix05 helper (agent-48): end-to-end A/V playback parity harness on the
// merged fix05 tree (owner a44 + a13/a33/a43/a50/a34/a10 components).
//
// Drives the production PS4 video/audio path on host with the REAL original
// shipping media (never committed; located through DG_VIDEO_ORIGINAL_DIR):
//
//   makePs4VideoServiceConfig(Ps4VideoPresenter, ...)
//     -> VideoService (Ps4Decode = OpenH264 hook, Ps4AudioOutClock,
//        movieAudioEnabled = true)
//     -> Ps4VideoPresentation::tick() (service.update + presenter.present)
//     -> mixMovieAudio(&service.movieAudio(), ...) in 256-frame device grains
//        from a 48 kHz / 60 Hz simulated audio callback budget (800 frames per
//        display tick), exactly like Ps4RuntimePorts' audio callback.
//
// Cases:
//   logo_en / logo_jp / logo_sc : localized boot logos (973 frames, 1920x1080,
//        AAC-LC 48 kHz stereo, 1,946,000 PCM frames) -> expected 973 presented
//        frames, 0 dropped, all updates audio-driven (a33 F2 closure).
//   movie0 T_EVENT_010_090.mp4  : 26 frames 1320x600 with B-frame ctts, AAC
//        52,000 PCM frames -> 26/0, presentation-order pixel parity.
//   cutin T_FAM_RULE_CUTIN.mp4  : 42 frames 1920x1080, no audio track -> wall
//        clock, 42/0, audio clock unavailable ("movie has no audio track").
//
// A runtime-engine case additionally mirrors the exact ps4_entry ordering
// (RuntimeEngine::start -> boot slice -> VideoServiceBootLogoBackend ->
// Ps4VideoPresentation::tick) for the EN logo with the audio callback budget
// fed inside the boot tick, expecting framesPresented=973/framesDropped=0.
//
// Pixel/PCM goldens are produced independently by FFmpeg 9.1 (see
// tools/video/fix05_agent48_av_parity.py) into DG_FIX05_AV_PARITY_DIR:
//   pcm/<tag>.s16le              s16le 48 kHz stereo PCM (logos/movie0)
//   frames/<tag>_f<idx>.rgba     RGBA8 BT.709-limited frames for probe indices
// Known OpenH264 hook frame SHA-256 anchors from the a33 parity probe are
// checked byte-exactly; other probe frames are compared to FFmpeg RGBA with a
// >= 40 dB PSNR gate (BT.709 limited conversion). Decoded PCM is compared to
// FFmpeg sample-for-sample with the documented FDK-AAC tolerance
// (<= 8 LSB, SNR >= 75 dB; a42 measured <= 4 LSB / 87.09 dB).
#if defined(__ORBIS__)
#error "fix05_av_parity_tests.cpp is a host-only test"
#endif

#include "test_harness.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <system_error>
#include <utility>
#include <vector>

#include "ps4_app/runtime_engine.h"
#include "render/backend.h"
#include "render/ps4/ps4_video_presenter.h"
#include "render/renderer.h"
#include "runtime/movie_audio_playback.h"
#include "runtime/ps4_video_presentation.h"
#include "runtime/sha256.h"
#include "runtime/video_service.h"
#include "video/ps4_decode_hook.h"
#include "video/ps4_openh264_hook.h"
#include "video/video_player.h"
#include "video/video_uploader.h"

#ifndef DG_BOOT_LOGO_TEST_REPO_ROOT
#define DG_BOOT_LOGO_TEST_REPO_ROOT "."
#endif

namespace {

namespace fs = std::filesystem;
using dg::runtime::test::TempDir;

constexpr std::uint32_t kSurfaceWidth = 64;
constexpr std::uint32_t kSurfaceHeight = 36;
constexpr double kTickDt = 1.0 / 60.0;
constexpr std::uint32_t kGrain = 256;
constexpr std::uint32_t kSampleRate = 48000;

struct HashAnchor {
  std::uint32_t frame = 0;
  const char* sha256 = "";
};

struct MovieCase {
  const char* tag;
  const char* filename;
  std::uint32_t movieIndex;
  bool hasAudio;
  std::uint32_t frames;
  std::uint32_t width;
  std::uint32_t height;
  double duration;
  std::uint64_t pcmFrames;
  const char* pcmSha256;
  std::vector<std::uint32_t> probes;
  std::vector<HashAnchor> anchors;
};

const MovieCase kLogoCases[] = {
    {"logo_en", "T_PRERENDER_OP_EN.mp4", 68, true, 973, 1920, 1080, 40.541667,
     1946000,
     "4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc",
     {0, 480, 972},
     {{0, "32731f4b47885d3b4f95968d17193edda666ec8567b95fa53b07fed603ceb2df"},
      {480, "e9f935f802aa023ddd901546325b2defa36687830f87d3a3d25a0345e204c669"},
      {972,
       "d7489c5f92e95426f405806b89a221d798c8dd31992b20de26caf7a97789fc99"}}},
    {"logo_jp", "T_PRERENDER_OP_JP.mp4", 69, true, 973, 1920, 1080, 40.541667,
     1946000,
     "4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc",
     {0, 480, 972},
     {{0, "7cc89743c67ac7b84158741e8bc99e04ae3c8a7ba9d6725ac934843fb2bcf9a8"},
      {480, "8f0c0ee3014a3de1dbdc02a02189098562d7109d4e1a5c245716bb538725a03e"},
      {972,
       "d7489c5f92e95426f405806b89a221d798c8dd31992b20de26caf7a97789fc99"}}},
    {"logo_sc", "T_PRERENDER_OP_SC.mp4", 70, true, 973, 1920, 1080, 40.541667,
     1946000,
     "4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc",
     {0, 480, 972},
     {{0, "d394675bcd16ef15b9c77764eb821c4521858da911d4a9958ff4a7ac7250386b"},
      {480, "d12fdaf6e4437da374c623fa7820e0dfe3777e7d19f03059b85655ffa80fcf98"},
      {972,
       "d7489c5f92e95426f405806b89a221d798c8dd31992b20de26caf7a97789fc99"}}},
};

const MovieCase kMovie0Case = {
    "movie0", "T_EVENT_010_090.mp4", 0, true, 26, 1320, 600, 1.083333, 52000,
    "6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c",
    {0, 1, 5, 12, 25},
    {}};

const MovieCase kCutinCase = {
    "cutin", "T_FAM_RULE_CUTIN.mp4", 51, false, 42, 1920, 1080, 1.75, 0, "",
    {0, 20, 41},
    {}};

std::string sha256Hex(const void* data, std::size_t size) {
  dg::runtime::Sha256 sha;
  sha.update(data, size);
  return sha.finalHex();
}

std::string hexNumbers(std::uint64_t value) {
  std::ostringstream out;
  out << value;
  return out.str();
}

fs::path findMovie(const fs::path& root, const std::string& filename) {
  std::error_code ec;
  for (fs::recursive_directory_iterator it(root, ec), end; it != end;
       it.increment(ec)) {
    if (ec) break;
    if (it->is_regular_file(ec) &&
        it->path().filename().string() == filename) {
      return it->path();
    }
  }
  return {};
}

std::string movieFileName(std::uint32_t index) {
  char buf[32];
  std::snprintf(buf, sizeof(buf), "movie_%02u.mp4",
                static_cast<unsigned>(index));
  return std::string(buf);
}

bool initSoftware(dg::render::Renderer& renderer, std::uint32_t width,
                  std::uint32_t height) {
  dg::render::RendererConfig config;
  config.backend = dg::render::BackendKind::Software;
  config.width = width;
  config.height = height;
  std::string error;
  const bool ok = renderer.initialize(config, &error);
  if (!ok) {
    std::cerr << "software renderer init failed: " << error << "\n";
  }
  return ok;
}

bool captureFrame(dg::render::Renderer& renderer,
                  std::vector<std::uint8_t>& out) {
  out.clear();
  std::string error;
  const bool ok = renderer.captureFrame(out, &error);
  if (!ok) {
    std::cerr << "captureFrame failed: " << error << "\n";
  }
  return ok;
}

std::string formatDouble(double value, int precision) {
  std::ostringstream out;
  out << std::fixed << std::setprecision(precision) << value;
  return out.str();
}

// ---------------------------------------------------------------------------
// Full-resolution hook frame capture + presenter forwarding.
// ---------------------------------------------------------------------------
class TeeCaptureUploader final : public dg::video::VideoFrameUploader {
 public:
  TeeCaptureUploader(dg::render::ps4::Ps4VideoPresenter* presenter,
                     const std::set<std::uint32_t>& wanted)
      : presenter_(presenter), wanted_(wanted) {}

  bool upload(const dg::video::VideoFrameView& frame,
              std::string* error) override {
    ++uploads_;
    lastFrameIndex_ = frame.frameIndex;
    if (frame.width == 0 || frame.height == 0 || frame.data == nullptr) {
      ++failures_;
      if (error != nullptr) *error = "tee uploader: empty frame";
      return false;
    }
    const std::size_t expected =
        static_cast<std::size_t>(frame.width) * frame.height * 4u;
    if (frame.format != dg::video::PixelFormat::Rgba8 ||
        frame.stride != frame.width * 4u || frame.sizeBytes < expected) {
      ++failures_;
      if (error != nullptr) {
        *error = "tee uploader: expected tightly packed RGBA8 frame";
      }
      return false;
    }
    if (wanted_.count(frame.frameIndex) != 0 &&
        captured_.find(frame.frameIndex) == captured_.end()) {
      captured_.emplace(
          frame.frameIndex,
          std::vector<std::uint8_t>(frame.data, frame.data + expected));
      capturedWidth_[frame.frameIndex] = frame.width;
      capturedHeight_[frame.frameIndex] = frame.height;
    }
    if (presenter_ == nullptr) {
      ++failures_;
      if (error != nullptr) *error = "tee uploader: null presenter";
      return false;
    }
    return presenter_->upload(frame, error);
  }

  void onVideoClosed() override {
    ++closedCalls_;
    if (presenter_ != nullptr) presenter_->onVideoClosed();
  }

  std::uint64_t uploads() const noexcept { return uploads_; }
  std::uint64_t failures() const noexcept { return failures_; }
  std::uint32_t lastFrameIndex() const noexcept { return lastFrameIndex_; }
  const std::map<std::uint32_t, std::vector<std::uint8_t>>& captured()
      const noexcept {
    return captured_;
  }
  std::uint32_t capturedWidth(std::uint32_t frame) const noexcept {
    const auto it = capturedWidth_.find(frame);
    return it == capturedWidth_.end() ? 0u : it->second;
  }
  std::uint32_t capturedHeight(std::uint32_t frame) const noexcept {
    const auto it = capturedHeight_.find(frame);
    return it == capturedHeight_.end() ? 0u : it->second;
  }

 private:
  dg::render::ps4::Ps4VideoPresenter* presenter_ = nullptr;
  std::set<std::uint32_t> wanted_;
  std::map<std::uint32_t, std::vector<std::uint8_t>> captured_;
  std::map<std::uint32_t, std::uint32_t> capturedWidth_;
  std::map<std::uint32_t, std::uint32_t> capturedHeight_;
  std::uint64_t uploads_ = 0;
  std::uint64_t failures_ = 0;
  std::uint32_t lastFrameIndex_ = 0;
  std::uint64_t closedCalls_ = 0;
};

// ---------------------------------------------------------------------------
// FFmpeg-produced goldens.
// ---------------------------------------------------------------------------
struct PcmGolden {
  bool exists = false;
  bool ok = false;
  std::vector<std::int16_t> samples;
  std::uint64_t frames = 0;
  std::string sha256;
  std::string error;
};

PcmGolden loadPcmGolden(const fs::path& parityDir, const MovieCase& c) {
  PcmGolden g;
  const fs::path path =
      parityDir / "pcm" / (std::string(c.tag) + ".s16le");
  std::error_code ec;
  if (!fs::is_regular_file(path, ec)) {
    g.error = "missing golden PCM " + path.generic_string();
    return g;
  }
  g.exists = true;
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    g.error = "cannot open golden PCM " + path.generic_string();
    return g;
  }
  in.seekg(0, std::ios::end);
  const std::streamoff size = in.tellg();
  in.seekg(0, std::ios::beg);
  if (size <= 0 || (size % 4) != 0) {
    g.error = "golden PCM size invalid: " + std::to_string(size);
    return g;
  }
  std::vector<std::uint8_t> raw(static_cast<std::size_t>(size));
  in.read(reinterpret_cast<char*>(raw.data()), size);
  if (!in) {
    g.error = "short read on golden PCM " + path.generic_string();
    return g;
  }
  g.sha256 = sha256Hex(raw.data(), raw.size());
  g.frames = raw.size() / 4u;
  g.samples.resize(raw.size() / 2u);
  std::memcpy(g.samples.data(), raw.data(), raw.size());
  g.ok = true;
  return g;
}

bool loadFrameGolden(const fs::path& parityDir, const std::string& tag,
                     std::uint32_t frame, std::size_t expectedBytes,
                     std::vector<std::uint8_t>* out, std::string* error) {
  const fs::path path = parityDir / "frames" /
                        (tag + "_f" + std::to_string(frame) + ".rgba");
  std::error_code ec;
  if (!fs::is_regular_file(path, ec)) {
    if (error != nullptr) {
      *error = "missing golden frame " + path.generic_string();
    }
    return false;
  }
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    if (error != nullptr) *error = "cannot open golden frame " + path.string();
    return false;
  }
  in.seekg(0, std::ios::end);
  const std::streamoff size = in.tellg();
  in.seekg(0, std::ios::beg);
  if (size <= 0 || static_cast<std::size_t>(size) != expectedBytes) {
    if (error != nullptr) {
      *error = "golden frame size " + std::to_string(size) +
               " expected " + std::to_string(expectedBytes);
    }
    return false;
  }
  out->resize(static_cast<std::size_t>(size));
  in.read(reinterpret_cast<char*>(out->data()), size);
  if (!in) {
    if (error != nullptr) *error = "short read on golden frame";
    return false;
  }
  return true;
}

struct RgbaDiffStats {
  std::uint64_t bytes = 0;
  int maxAbs = 0;
  double meanAbs = 0.0;
  double psnrDb = 0.0;
  bool psnrInfinite = false;
  bool identical = false;
};

RgbaDiffStats compareRgba(const std::uint8_t* a, const std::uint8_t* b,
                          std::size_t bytes) {
  RgbaDiffStats st;
  st.bytes = bytes;
  std::uint64_t total = 0;
  long double sse = 0.0L;
  for (std::size_t i = 0; i < bytes; ++i) {
    const int d = static_cast<int>(a[i]) - static_cast<int>(b[i]);
    const int ad = d < 0 ? -d : d;
    if (ad > st.maxAbs) st.maxAbs = ad;
    total += static_cast<std::uint64_t>(ad);
    sse += static_cast<long double>(d) * d;
  }
  st.meanAbs = bytes == 0 ? 0.0
                          : static_cast<double>(total) /
                                static_cast<double>(bytes);
  st.identical = st.maxAbs == 0;
  if (bytes == 0) {
    st.psnrInfinite = true;
  } else if (sse == 0.0L) {
    st.psnrInfinite = true;
  } else {
    const long double mse = sse / static_cast<long double>(bytes);
    st.psnrDb = static_cast<double>(
        10.0L * std::log10((255.0L * 255.0L) / mse));
  }
  return st;
}

struct PcmCompareStats {
  std::uint64_t comparedFrames = 0;
  std::uint64_t renderedFrames = 0;
  std::uint64_t tailZeroFrames = 0;
  double maxDiffLsb = 0.0;
  double meanAbsLsb = 0.0;
  double snrDb = 0.0;
  bool snrInfinite = false;
  bool tailAllZero = true;
};

PcmCompareStats comparePcm(const std::vector<float>& rendered,
                           const PcmGolden& golden) {
  PcmCompareStats st;
  st.renderedFrames = rendered.size() / 2u;
  st.comparedFrames = std::min<std::uint64_t>(st.renderedFrames, golden.frames);
  long double sse = 0.0L;
  long double refEnergy = 0.0L;
  double diffSum = 0.0;
  std::uint64_t samples = 0;
  for (std::uint64_t f = 0; f < st.comparedFrames; ++f) {
    for (std::uint32_t ch = 0; ch < 2u; ++ch) {
      const std::size_t idx = static_cast<std::size_t>(f) * 2u + ch;
      const double out = static_cast<double>(rendered[idx]);
      const double refLsb = static_cast<double>(golden.samples[idx]);
      double ref = refLsb / 32767.0;
      if (ref > 1.0) ref = 1.0;
      if (ref < -1.0) ref = -1.0;
      const double diffLsb = std::fabs(out * 32767.0 - refLsb);
      if (diffLsb > st.maxDiffLsb) st.maxDiffLsb = diffLsb;
      diffSum += diffLsb;
      const double d = out - ref;
      sse += static_cast<long double>(d) * d;
      refEnergy += static_cast<long double>(ref) * ref;
      ++samples;
    }
  }
  st.meanAbsLsb = samples == 0 ? 0.0 : diffSum / static_cast<double>(samples);
  if (sse == 0.0L) {
    st.snrInfinite = true;
  } else if (refEnergy == 0.0L) {
    st.snrDb = 0.0;
  } else {
    st.snrDb = static_cast<double>(
        10.0L * std::log10(refEnergy / sse));
  }
  for (std::size_t i = static_cast<std::size_t>(golden.frames) * 2u;
       i < rendered.size(); ++i) {
    if (rendered[i] != 0.0f) {
      st.tailAllZero = false;
      break;
    }
  }
  if (st.renderedFrames > golden.frames) {
    st.tailZeroFrames = st.renderedFrames - golden.frames;
  }
  return st;
}

std::uint32_t nonBlackPixels(const std::vector<std::uint8_t>& fb,
                             std::uint32_t width, std::uint32_t height) {
  if (fb.size() < static_cast<std::size_t>(width) * height * 4u) return 0;
  std::uint32_t count = 0;
  for (std::size_t i = 0; i + 3 < fb.size(); i += 4) {
    if (fb[i] != 0 || fb[i + 1] != 0 || fb[i + 2] != 0) ++count;
  }
  return count;
}

// Shared golden checks: PCM vs FFmpeg golden and full-res hook frames vs
// FFmpeg RGBA BT.709 goldens plus known hook SHA-256 anchors.
void checkGoldens(const MovieCase& c, const fs::path& parityDir,
                  const std::vector<float>& devicePcm,
                  const TeeCaptureUploader& tee) {
  if (parityDir.empty()) {
    std::cout << "  goldens: skipped (DG_FIX05_AV_PARITY_DIR not set) for "
              << c.tag << "\n";
    return;
  }

  if (c.hasAudio) {
    const PcmGolden golden = loadPcmGolden(parityDir, c);
    CHECK_MSG(golden.ok, std::string(c.tag) + ": " + golden.error);
    if (golden.ok) {
      CHECK_MSG(golden.frames == c.pcmFrames,
                std::string(c.tag) + ": golden frames=" +
                    hexNumbers(golden.frames) + " expected=" +
                    hexNumbers(c.pcmFrames));
      CHECK_MSG(golden.sha256 == c.pcmSha256,
                std::string(c.tag) + ": golden PCM sha256=" +
                    golden.sha256 + " expected=" + c.pcmSha256);
      const PcmCompareStats pcs = comparePcm(devicePcm, golden);
      CHECK_MSG(pcs.comparedFrames == golden.frames,
                std::string(c.tag) + ": compared frames=" +
                    hexNumbers(pcs.comparedFrames) + " golden=" +
                    hexNumbers(golden.frames));
      CHECK_MSG(pcs.maxDiffLsb <= 8.0,
                std::string(c.tag) + ": max PCM diff LSB=" +
                    formatDouble(pcs.maxDiffLsb, 4));
      CHECK_MSG(pcs.snrInfinite || pcs.snrDb >= 75.0,
                std::string(c.tag) + ": PCM SNR=" + formatDouble(pcs.snrDb, 2));
      CHECK_MSG(pcs.tailAllZero,
                std::string(c.tag) + ": non-zero samples after golden PCM end");
      std::cout << "av-parity-pcm: case=" << c.tag
                << " compared_frames=" << pcs.comparedFrames
                << " rendered_frames=" << pcs.renderedFrames
                << " golden_frames=" << golden.frames
                << " max_diff_lsb=" << formatDouble(pcs.maxDiffLsb, 4)
                << " mean_abs_lsb=" << formatDouble(pcs.meanAbsLsb, 4)
                << " snr_db="
                << (pcs.snrInfinite ? std::string("inf")
                                    : formatDouble(pcs.snrDb, 2))
                << " tail_frames=" << pcs.tailZeroFrames
                << " tail_all_zero=" << (pcs.tailAllZero ? "1" : "0")
                << " golden_sha256=" << golden.sha256 << "\n";
    }
  } else {
    const fs::path pcmPath =
        parityDir / "pcm" / (std::string(c.tag) + ".s16le");
    std::error_code ec;
    CHECK_MSG(!fs::exists(pcmPath, ec),
              std::string(c.tag) + ": no-audio movie must not have a PCM golden");
  }

  for (std::uint32_t idx : c.probes) {
    const auto it = tee.captured().find(idx);
    CHECK_MSG(it != tee.captured().end(),
              std::string(c.tag) + ": hook frame " + std::to_string(idx) +
                  " was not captured");
    if (it == tee.captured().end()) continue;
    CHECK_MSG(tee.capturedWidth(idx) == c.width &&
                  tee.capturedHeight(idx) == c.height,
              std::string(c.tag) + ": captured frame dimensions");
    const std::vector<std::uint8_t>& hookFrame = it->second;
    const std::string hookSha =
        sha256Hex(hookFrame.data(), hookFrame.size());
    for (const HashAnchor& anchor : c.anchors) {
      if (anchor.frame == idx) {
        CHECK_MSG(hookSha == anchor.sha256,
                  std::string(c.tag) + " frame " + std::to_string(idx) +
                      ": hook sha256=" + hookSha + " anchor=" + anchor.sha256);
      }
    }
    std::vector<std::uint8_t> goldenFrame;
    std::string frameError;
    const bool haveGolden =
        loadFrameGolden(parityDir, c.tag, idx, hookFrame.size(), &goldenFrame,
                        &frameError);
    CHECK_MSG(haveGolden, std::string(c.tag) + ": " + frameError);
    if (!haveGolden) continue;
    const RgbaDiffStats st =
        compareRgba(hookFrame.data(), goldenFrame.data(), hookFrame.size());
    CHECK_MSG(st.identical || st.psnrDb >= 40.0,
              std::string(c.tag) + " frame " + std::to_string(idx) +
                  ": PSNR=" +
                  (st.psnrInfinite ? std::string("inf")
                                   : formatDouble(st.psnrDb, 2)) +
                  " dB max_abs=" + std::to_string(st.maxAbs));
    std::cout << "av-parity-frame: case=" << c.tag << " frame=" << idx
              << " bytes=" << st.bytes << " hook_sha256=" << hookSha
              << " ffmpeg_sha256="
              << sha256Hex(goldenFrame.data(), goldenFrame.size())
              << " max_abs=" << st.maxAbs
              << " mean_abs=" << formatDouble(st.meanAbs, 4)
              << " psnr_db="
              << (st.psnrInfinite ? std::string("inf")
                                  : formatDouble(st.psnrDb, 2))
              << " identical=" << (st.identical ? "1" : "0") << "\n";
  }
}

struct DirectRun {
  bool ended = false;
  int ticks = 0;
  std::uint64_t audioCalls = 0;
  std::vector<float> devicePcm;
  std::map<std::uint32_t, std::vector<std::uint8_t>> surfaces;
  std::map<std::uint32_t, dg::render::ps4::Ps4VideoPresentContext> probeCtx;
  std::vector<std::uint32_t> displaySeq;
  std::uint64_t tickErrors = 0;
};

void runDirectCase(const MovieCase& c, const fs::path& app0Root,
                   const fs::path& parityDir, const std::string& manifestPath) {
  std::cout << "[case] " << c.tag << " (" << c.filename << ", movie_" << c.movieIndex
            << ", " << c.width << "x" << c.height << " " << c.frames
            << " frames, audio=" << (c.hasAudio ? "yes" : "no") << ")\n";
  dg::render::Renderer renderer;
  CHECK_MSG(initSoftware(renderer, kSurfaceWidth, kSurfaceHeight),
            "software renderer init");
  dg::render::ps4::Ps4VideoPresenter presenter(renderer);
  std::set<std::uint32_t> wanted(c.probes.begin(), c.probes.end());
  TeeCaptureUploader tee(&presenter, wanted);
  dg::runtime::Ps4VideoPresentationConfig presCfg;
  dg::runtime::VideoServiceConfig serviceCfg =
      dg::runtime::makePs4VideoServiceConfig(presenter, presCfg);
  serviceCfg.paths.app0Root = app0Root.generic_string();
  serviceCfg.paths.app0Mount = "/app0";
  serviceCfg.movieAudioEnabled = true;
  serviceCfg.uploader = &tee;
  dg::runtime::VideoService service(serviceCfg);
  std::string error;
  dg::runtime::ManifestValidationReport report;
  CHECK_MSG(service.loadManifest(manifestPath, &report, &error), error);
  CHECK(report.ok);
  CHECK(report.videosChecked == 85u);
  CHECK(service.catalog().size() == 85u);
  dg::runtime::Ps4VideoPresentation presentation(service, presenter);
  CHECK_MSG(presentation.preload(c.filename, &error), error);
  CHECK(service.state() == dg::runtime::VideoServiceState::Ready);
  const dg::runtime::PreparedMovieInfo* movie = service.currentMovie();
  CHECK_MSG(movie != nullptr, "currentMovie() is null after preload");
  if (movie != nullptr) {
    CHECK(movie->index == c.movieIndex);
    CHECK(movie->filename == c.filename);
    CHECK(movie->output.hasAudio == c.hasAudio);
  }
  CHECK(service.hasAudioTrack() == c.hasAudio);
  CHECK(service.player().backendName() ==
        std::string("ps4-openh264-software-decode"));

  const dg::video::VideoInfo info = service.videoInfo();
  CHECK(info.width == c.width);
  CHECK(info.height == c.height);
  CHECK(info.frameCount == c.frames);
  CHECK_NEAR(info.fps, 24.0, 1e-6);
  CHECK_NEAR(service.durationSeconds(), c.duration, 1e-3);
  auto& clock = service.ps4AudioClock();
  if (c.hasAudio) {
    CHECK(clock.available());
    CHECK(clock.isAnchored());
    CHECK(!clock.playing());
    CHECK_NEAR(clock.mediaTimeSeconds(), 0.0, 1e-12);
    CHECK(service.movieAudio().isPrepared());
    CHECK(service.movieAudio().presentedFrames() == c.pcmFrames);
    CHECK(service.movieAudio().source().info().presentedFrames == c.pcmFrames);
    CHECK(service.movieAudio().source().tailZeroFrames() == 0u);
    CHECK_NEAR(service.movieAudio().durationSeconds(),
               static_cast<double>(c.pcmFrames) / kSampleRate, 1e-9);
  } else {
    CHECK(!clock.available());
    CHECK(!service.movieAudio().isPrepared());
    CHECK(clock.unavailableReason().find("no audio track") !=
          std::string::npos);
  }
  CHECK_MSG(service.play(0.0), service.lastError());
  CHECK(service.state() == dg::runtime::VideoServiceState::Playing);
  CHECK(clock.playing() == c.hasAudio);

  DirectRun run;
  run.devicePcm.reserve(static_cast<std::size_t>(c.pcmFrames) * 2u + 2048u);
  double budget = 0.0;
  const int maxTicks = 4000;
  while (run.ticks < maxTicks) {
    if (c.hasAudio) {
      budget += static_cast<double>(kSampleRate) * kTickDt;
      while (budget >= static_cast<double>(kGrain) && clock.playing()) {
        float mix[kGrain * 2];
        std::fill(mix, mix + kGrain * 2, 0.0f);
        dg::runtime::mixMovieAudio(&service.movieAudio(), mix, kGrain);
        run.devicePcm.insert(run.devicePcm.end(), mix, mix + kGrain * 2);
        budget -= static_cast<double>(kGrain);
        ++run.audioCalls;
      }
    }
    const dg::runtime::Ps4VideoPresentationTick tick =
        presentation.tick(kTickDt, dg::render::ps4::Ps4VideoOverlayCallback{});
    ++run.ticks;
    if (!tick.ok) {
      ++run.tickErrors;
      std::cerr << "  case " << c.tag << " tick failed: " << tick.error
                << "\n";
      break;
    }
    if (tick.context.movieVisible) {
      const std::uint32_t fi = tick.context.frameIndex;
      if (run.displaySeq.empty() || run.displaySeq.back() != fi) {
        run.displaySeq.push_back(fi);
      }
      const bool isProbe =
          std::find(c.probes.begin(), c.probes.end(), fi) != c.probes.end();
      if (isProbe) {
        if (run.probeCtx.find(fi) == run.probeCtx.end()) {
          run.probeCtx[fi] = tick.context;
        }
        if (run.surfaces.find(fi) == run.surfaces.end()) {
          std::vector<std::uint8_t> fb;
          if (captureFrame(renderer, fb)) {
            run.surfaces[fi] = std::move(fb);
          } else {
            ++run.tickErrors;
          }
        }
      }
    }
    if (tick.service.ended ||
        service.state() == dg::runtime::VideoServiceState::Ended) {
      run.ended = true;
      break;
    }
  }

  CHECK(run.tickErrors == 0u);
  CHECK(run.ended);
  CHECK(service.state() == dg::runtime::VideoServiceState::Ended);
  const dg::runtime::VideoServiceStats svc = service.stats();
  CHECK(svc.preloads == 1u);
  CHECK(svc.updates == static_cast<std::uint64_t>(run.ticks));
  CHECK(svc.activeUpdates == svc.updates);
  CHECK(svc.ends == 1u);
  CHECK(svc.uploadFailures == 0u);
  CHECK(svc.framesPresented == c.frames);
  CHECK(svc.framesDropped == 0u);
  CHECK(svc.lastFrameIndex == c.frames - 1u);
  CHECK(tee.uploads() == c.frames);
  CHECK(tee.failures() == 0u);
  CHECK(tee.lastFrameIndex() == c.frames - 1u);

  const dg::video::PlaybackStats ps = service.player().stats();
  CHECK(ps.framesPresented == c.frames);
  CHECK(ps.framesDropped == 0u);
  CHECK(ps.audioStallFallbacks == 0u);
  CHECK(ps.decodeFailures == 0u);
  CHECK(ps.uploadFailures == 0u);

  if (c.hasAudio) {
    CHECK(!clock.playing());
    CHECK(clock.available());
    CHECK(svc.audioDrivenUpdates == svc.updates);
    CHECK(svc.wallDrivenUpdates == 0u);
    CHECK(svc.audioFallbackUpdates == 0u);
    // VideoPlayer::stats().updates also counts the paused preload update that
    // uploads frame 0 (ClockSource::None); every post-play tick was audio driven.
    CHECK(ps.audioDrivenUpdates == static_cast<std::uint64_t>(run.ticks));
    CHECK(ps.updates == static_cast<std::uint64_t>(run.ticks) + 1u);
    CHECK(ps.wallDrivenUpdates == 0u);
    CHECK(ps.audioFallbackUpdates == 0u);
    CHECK(ps.maxAudioDriftSeconds < 0.05);
    const dg::video::Ps4AudioOutClockStats cs = clock.stats();
    CHECK(cs.grainsSubmitted == run.audioCalls);
    CHECK(cs.framesOutput == run.audioCalls * kGrain);
    CHECK(cs.contentFrames == c.pcmFrames);
    CHECK(cs.contentGrains == c.pcmFrames / kGrain);
    CHECK(cs.silenceFrames == cs.framesOutput - cs.contentFrames);
    CHECK(cs.underrunGrains >= 1u);
    CHECK(cs.pausedGrains == 0u);
    CHECK(cs.seeks == 1u);
    CHECK(clock.hardwareFrames() == cs.framesOutput);
    CHECK(clock.mediaTimeSeconds() >= c.duration - 1e-9);
    CHECK(run.devicePcm.size() / 2u == cs.framesOutput);
    const dg::video::MovieAudioGrainFeederStats ms =
        service.movieAudio().stats();
    CHECK(ms.grainsRendered == run.audioCalls);
    CHECK(ms.contentFrames == c.pcmFrames);
    CHECK(ms.silenceFrames == cs.silenceFrames);
    CHECK(ms.primingFramesTrimmed == 0u);
    CHECK(ms.repayFramesDropped == 0u);
    CHECK(service.movieAudio().presentedFrames() == c.pcmFrames);
    CHECK(service.movieAudio().source().framesDelivered() == c.pcmFrames);
    CHECK(service.movieAudio().source().tailZeroFrames() == 0u);
    CHECK(service.movieAudio().source().decodeErrors() == 0u);
  } else {
    CHECK(!clock.available());
    CHECK(svc.audioDrivenUpdates == 0u);
    CHECK(svc.wallDrivenUpdates == svc.updates);
    CHECK(svc.audioFallbackUpdates == 0u);
    CHECK(ps.audioDrivenUpdates == 0u);
    CHECK(ps.wallDrivenUpdates == static_cast<std::uint64_t>(run.ticks));
    CHECK(ps.updates == static_cast<std::uint64_t>(run.ticks) + 1u);
    CHECK(ps.audioFallbackUpdates == 0u);
    CHECK(ps.audioStallFallbacks == 0u);
    CHECK(clock.hardwareFrames() == 0u);
    CHECK(clock.stats().grainsSubmitted == 0u);
    CHECK(clock.stats().pausedGrains == 0u);
    CHECK(!service.movieAudio().isPrepared());
    CHECK(run.devicePcm.empty());
  }

  const dg::render::ps4::Ps4VideoPresenterStats pr = presenter.stats();
  CHECK(pr.uploads == c.frames);
  CHECK(pr.rgbaUploads == c.frames);
  CHECK(pr.yuvUploads == 0u);
  CHECK(pr.uploadFailures == 0u);
  CHECK(pr.textureCreates == 1u);
  CHECK(pr.textureUpdates == c.frames - 1u);
  CHECK(pr.presents == static_cast<std::uint64_t>(run.ticks));
  CHECK(pr.movieDraws == static_cast<std::uint64_t>(run.ticks));
  CHECK(pr.movieSkips == 0u);
  CHECK(pr.presentFailures == 0u);
  CHECK(pr.beginFailures == 0u);
  CHECK(pr.endFailures == 0u);
  CHECK(pr.pacingMismatches == 0u);
  CHECK(pr.droppedFrames == 0u);
  CHECK(presentation.ticks() == pr.presents);
  CHECK(presentation.presentedTicks() == pr.presents);
  CHECK(presentation.overlayTicks() == 0u);
  if (c.hasAudio) {
    // Ended ticks intentionally bypass the audio clock (Ps4VideoPresenter: "so
    // the pacer settles on the last frame at t = duration"), using explicit
    // position for exactly that one tick.
    CHECK(pr.audioClockTicks > 0u);
    CHECK(pr.audioClockTicks == pr.presents - 1u);
    CHECK(pr.explicitTimeTicks == 1u);
    CHECK(pr.wallTimeTicks == 0u);
  } else {
    // Ps4VideoPresentation always passes explicit clip-local media time, so
    // the no-audio movie follows the service's wall clock via explicit time.
    CHECK(pr.audioClockTicks == 0u);
    CHECK(pr.wallTimeTicks == 0u);
    CHECK(pr.explicitTimeTicks == pr.presents);
  }

  bool seqOk = run.displaySeq.size() == c.frames;
  if (seqOk) {
    for (std::uint32_t i = 0; i < c.frames; ++i) {
      if (run.displaySeq[i] != i) {
        seqOk = false;
        break;
      }
    }
  }
  CHECK_MSG(seqOk, std::string(c.tag) + ": displayed frame sequence size=" +
                       hexNumbers(run.displaySeq.size()) + " expected=" +
                       hexNumbers(c.frames));

  // Aspect-fit presentation rect + surface content probes.
  const double fitScale = std::min(
      static_cast<double>(kSurfaceWidth) / c.width,
      static_cast<double>(kSurfaceHeight) / c.height);
  const double fitW = c.width * fitScale;
  const double fitH = c.height * fitScale;
  std::ostringstream surfaceLine;
  for (std::uint32_t idx : c.probes) {
    CHECK_MSG(run.probeCtx.count(idx) == 1u,
              std::string(c.tag) + ": probe frame " + std::to_string(idx) +
                  " context missing");
    if (run.probeCtx.count(idx) != 1u) continue;
    const auto& ctx = run.probeCtx[idx];
    CHECK(ctx.movieVisible);
    CHECK(std::fabs(ctx.movieRect.width - fitW) <= 1.0f);
    CHECK(std::fabs(ctx.movieRect.height - fitH) <= 1.0f);
    CHECK(ctx.surfaceWidth == kSurfaceWidth);
    CHECK(ctx.surfaceHeight == kSurfaceHeight);
    CHECK_MSG(run.surfaces.count(idx) == 1u,
              std::string(c.tag) + ": surface " + std::to_string(idx) +
                  " missing");
    if (run.surfaces.count(idx) != 1u) continue;
    const std::uint32_t nonblack = nonBlackPixels(
        run.surfaces[idx], kSurfaceWidth, kSurfaceHeight);
    const bool isLogo = std::string(c.tag).rfind("logo_", 0) == 0;
    if (isLogo && idx == 972u) {
      // The original logo fades to black on its last 12 frames.
      CHECK_MSG(nonblack == 0u,
                std::string(c.tag) + " frame 972: expected black tail, got " +
                    hexNumbers(nonblack) + " non-black pixels");
    } else {
      CHECK_MSG(nonblack > 0u,
                std::string(c.tag) + " frame " + std::to_string(idx) +
                    ": presented surface is all black");
      if (isLogo && idx == 480u) {
        CHECK(nonblack == kSurfaceWidth * kSurfaceHeight);
      }
    }
    if (!surfaceLine.str().empty()) surfaceLine << ",";
    surfaceLine << idx << ":" << nonblack << "@"
                << formatDouble(ctx.movieRect.width, 1) << "x"
                << formatDouble(ctx.movieRect.height, 1) << "t"
                << formatDouble(ctx.mediaTimeSeconds, 3);
  }

  const std::uint64_t closedBefore = pr.closedCalls;
  CHECK(service.stop());
  CHECK(service.state() == dg::runtime::VideoServiceState::Idle);
  CHECK(!service.movieAudio().isPrepared());
  CHECK(presenter.stats().closedCalls == closedBefore + 1u);
  CHECK(presenter.stats().textureDestroys == 1u);

  checkGoldens(c, parityDir, run.devicePcm, tee);

  std::cout << "av-parity: case=" << c.tag
            << " frames_presented=" << svc.framesPresented
            << " frames_dropped=" << svc.framesDropped
            << " uploads=" << tee.uploads()
            << " ticks=" << run.ticks
            << " ends=" << svc.ends
            << " audio_updates=" << svc.audioDrivenUpdates
            << " wall_updates=" << svc.wallDrivenUpdates
            << " fallback_updates=" << svc.audioFallbackUpdates
            << " presenter_audio_ticks=" << pr.audioClockTicks
            << " presenter_wall_ticks=" << pr.wallTimeTicks
            << " audio_calls=" << run.audioCalls
            << " clock_s=" << formatDouble(clock.mediaTimeSeconds(), 6)
            << " display_seq=" << run.displaySeq.size();
  if (c.hasAudio) {
    const dg::video::Ps4AudioOutClockStats cs = clock.stats();
    std::cout << " grains=" << cs.grainsSubmitted
              << " content_frames=" << cs.contentFrames
              << " frames_output=" << cs.framesOutput
              << " silence_frames=" << cs.silenceFrames
              << " underrun_grains=" << cs.underrunGrains
              << " max_drift_s=" << formatDouble(ps.maxAudioDriftSeconds, 6);
  }
  std::cout << " surface=" << surfaceLine.str() << "\n";
}

// ---------------------------------------------------------------------------
// RuntimeEngine boot-to-title case (exact ps4_entry ordering) with the movie
// audio callback budget fed inside the boot tick (a33 F2 closure on the real
// boot logo path).
// ---------------------------------------------------------------------------
dg::ps4app::RuntimeEngineConfig baseEngineConfig(const TempDir& dir,
                                                 const std::string& tag) {
  dg::ps4app::RuntimeEngineConfig config;
  config.repo_root = DG_BOOT_LOGO_TEST_REPO_ROOT;
  config.save_root = (dir.path() / ("save_" + tag)).generic_string();
  config.language = "en";
  config.system_language = "en";
  config.skip_splash = true;
  config.write_boot_outputs = false;
  config.allow_missing_assets = true;
  config.viewport_width = 1280;
  config.viewport_height = 720;
  return config;
}

void runBootLogoCase(const MovieCase& c, const fs::path& logoPath,
                     const fs::path& parityDir, const std::string& manifestPath) {
  std::cout << "[case] boot_logo (RuntimeEngine::start -> boot slice -> "
               "VideoServiceBootLogoBackend -> Ps4VideoPresentation::tick, "
            << c.filename << ")\n";
  TempDir dir("fix05_a48_boot");
  const fs::path app0 = dir.path() / "app0";
  std::error_code ec;
  fs::create_directories(app0 / "movies", ec);
  CHECK(!ec);
  fs::copy_file(logoPath, app0 / "movies" / movieFileName(c.movieIndex),
                fs::copy_options::overwrite_existing, ec);
  CHECK(!ec);

  dg::render::Renderer renderer;
  CHECK_MSG(initSoftware(renderer, kSurfaceWidth, kSurfaceHeight),
            "software renderer init");
  dg::render::ps4::Ps4VideoPresenter presenter(renderer);
  dg::runtime::Ps4VideoPresentationConfig presCfg;
  dg::runtime::VideoServiceConfig serviceCfg =
      dg::runtime::makePs4VideoServiceConfig(presenter, presCfg);
  serviceCfg.paths.app0Root = app0.generic_string();
  serviceCfg.paths.app0Mount = "/app0";
  serviceCfg.movieAudioEnabled = true;
  dg::runtime::VideoService service(serviceCfg);
  std::string error;
  dg::runtime::ManifestValidationReport report;
  CHECK_MSG(service.loadManifest(manifestPath, &report, &error), error);
  CHECK(report.ok);
  CHECK(report.videosChecked == 85u);
  CHECK(service.catalog().size() == 85u);
  dg::runtime::Ps4VideoPresentation presentation(service, presenter);

  std::vector<float> devicePcm;
  devicePcm.reserve(static_cast<std::size_t>(c.pcmFrames) * 2u + 2048u);
  double audioBudget = 0.0;
  std::uint64_t audioCalls = 0;
  int tickCalls = 0;
  std::uint64_t tickErrors = 0;
  std::string backendName;
  dg::video::VideoInfo videoInfo;
  double preloadDuration = 0.0;
  int preloadCalls = 0;
  std::vector<std::uint8_t> midFb;
  dg::render::ps4::Ps4VideoPresentContext midCtx;
  bool midCaptured = false;

  dg::ps4app::RuntimeEngineConfig config =
      baseEngineConfig(dir, "fix05_a48_boot");
  config.shared_video_service = &service;
  config.shared_video_preload = [&](std::string_view key, std::string* err) {
    ++preloadCalls;
    if (!presentation.preload(key, err)) return false;
    backendName = service.player().backendName();
    videoInfo = service.player().info();
    preloadDuration = service.durationSeconds();
    return true;
  };
  config.shared_video_tick = [&](double dt, std::string* err) {
    ++tickCalls;
    dg::video::Ps4AudioOutClock& clock = service.ps4AudioClock();
    audioBudget += dt * static_cast<double>(kSampleRate);
    while (audioBudget >= static_cast<double>(kGrain) && clock.playing()) {
      float mix[kGrain * 2];
      std::fill(mix, mix + kGrain * 2, 0.0f);
      dg::runtime::mixMovieAudio(&service.movieAudio(), mix, kGrain);
      devicePcm.insert(devicePcm.end(), mix, mix + kGrain * 2);
      audioBudget -= static_cast<double>(kGrain);
      ++audioCalls;
    }
    const dg::runtime::Ps4VideoPresentationTick tick =
        presentation.tick(dt, dg::render::ps4::Ps4VideoOverlayCallback{});
    if (!tick.ok) {
      ++tickErrors;
      if (err != nullptr) {
        *err = tick.error.empty() ? "boot presentation tick failed"
                                  : tick.error;
      }
      return false;
    }
    if (!midCaptured && tick.context.movieVisible &&
        tick.context.frameIndex >= 480u && tick.context.frameIndex <= 520u) {
      std::vector<std::uint8_t> fb;
      if (captureFrame(renderer, fb)) {
        midFb = std::move(fb);
        midCtx = tick.context;
        midCaptured = true;
      }
    }
    return true;
  };

  dg::ps4app::RuntimeEngine engine(config);
  CHECK_MSG(engine.initialize(&error), error);
  CHECK_MSG(engine.start(&error), error);
  CHECK(engine.running());
  CHECK(engine.status().boot_slice_ok);
  CHECK(engine.status().boot_reached_title);
  CHECK(engine.status().boot_phase == "title");
  CHECK(preloadCalls == 1);
  CHECK(backendName == "ps4-openh264-software-decode");
  CHECK(videoInfo.width == c.width && videoInfo.height == c.height);
  CHECK(videoInfo.frameCount == c.frames);
  CHECK_NEAR(videoInfo.fps, 24.0, 1e-6);
  CHECK_NEAR(preloadDuration, c.duration, 1e-5);
  CHECK(tickErrors == 0u);
  CHECK(tickCalls > 0);

  const dg::runtime::VideoServiceStats svc = service.stats();
  const dg::render::ps4::Ps4VideoPresenterStats pr = presenter.stats();
  CHECK(svc.preloads == 1u);
  CHECK(svc.playCalls == 1u);
  CHECK(svc.updates == static_cast<std::uint64_t>(tickCalls));
  CHECK(svc.activeUpdates == svc.updates);
  CHECK(svc.ends == 1u);
  CHECK(svc.uploadFailures == 0u);
  CHECK(svc.framesPresented == c.frames);
  CHECK(svc.framesDropped == 0u);
  CHECK(svc.lastFrameIndex == c.frames - 1u);
  CHECK(svc.audioDrivenUpdates == svc.updates);
  CHECK(svc.wallDrivenUpdates == 0u);
  CHECK(svc.audioFallbackUpdates == 0u);
  CHECK(pr.uploads == c.frames);
  CHECK(pr.rgbaUploads == c.frames);
  CHECK(pr.yuvUploads == 0u);
  CHECK(pr.uploadFailures == 0u);
  CHECK(pr.textureCreates == 1u);
  CHECK(pr.textureUpdates == c.frames - 1u);
  CHECK(pr.textureDestroys == 1u);
  CHECK(pr.closedCalls >= 1u);
  CHECK(pr.presents == static_cast<std::uint64_t>(tickCalls));
  CHECK(pr.movieDraws == static_cast<std::uint64_t>(tickCalls));
  CHECK(pr.movieSkips == 0u);
  CHECK(pr.presentFailures == 0u);
  CHECK(pr.audioClockTicks > 0u);
  CHECK(pr.audioClockTicks == pr.presents - 1u);
  CHECK(pr.explicitTimeTicks == 1u);
  CHECK(pr.wallTimeTicks == 0u);
  CHECK(presentation.ticks() == pr.presents);
  CHECK(presentation.presentedTicks() == pr.presents);
  CHECK(presentation.overlayTicks() == 0u);
  CHECK(renderer.stats().frame_index == pr.presents);
  CHECK(service.state() == dg::runtime::VideoServiceState::Idle);
  CHECK(!service.movieAudio().isPrepared());

  const dg::video::Ps4AudioOutClock& clock = service.ps4AudioClock();
  const dg::video::Ps4AudioOutClockStats cs = clock.stats();
  CHECK(cs.grainsSubmitted == audioCalls);
  CHECK(cs.framesOutput == audioCalls * kGrain);
  CHECK(cs.contentFrames == c.pcmFrames);
  CHECK(cs.contentGrains == c.pcmFrames / kGrain);
  CHECK(cs.silenceFrames == cs.framesOutput - cs.contentFrames);
  CHECK(cs.underrunGrains >= 1u);
  CHECK(cs.pausedGrains == 0u);
  CHECK(clock.hardwareFrames() == cs.framesOutput);
  CHECK(devicePcm.size() / 2u == cs.framesOutput);
  const dg::video::PlaybackStats ps = service.player().stats();
  CHECK(ps.framesPresented == c.frames);
  CHECK(ps.framesDropped == 0u);
  CHECK(ps.audioStallFallbacks == 0u);
  CHECK(ps.maxAudioDriftSeconds < 0.05);

  CHECK(midCaptured);
  const std::uint32_t midNonblack =
      nonBlackPixels(midFb, kSurfaceWidth, kSurfaceHeight);
  CHECK(midNonblack == kSurfaceWidth * kSurfaceHeight);
  std::vector<std::uint8_t> finalFb;
  CHECK(captureFrame(renderer, finalFb));
  const std::uint32_t finalNonblack =
      nonBlackPixels(finalFb, kSurfaceWidth, kSurfaceHeight);
  CHECK(finalNonblack == 0u);

  // Golden PCM + hook frame anchors for EN (raw RGBA frame capture is covered
  // by the direct case above; the boot path uses the same hook/presenter).
  if (!parityDir.empty()) {
    const PcmGolden golden = loadPcmGolden(parityDir, c);
    CHECK_MSG(golden.ok, std::string(c.tag) + ": " + golden.error);
    if (golden.ok) {
      CHECK(golden.frames == c.pcmFrames);
      CHECK(golden.sha256 == c.pcmSha256);
      const PcmCompareStats pcs = comparePcm(devicePcm, golden);
      CHECK(pcs.comparedFrames == golden.frames);
      CHECK_MSG(pcs.maxDiffLsb <= 8.0,
                "boot logo PCM max diff LSB=" +
                    formatDouble(pcs.maxDiffLsb, 4));
      CHECK_MSG(pcs.snrInfinite || pcs.snrDb >= 75.0,
                "boot logo PCM SNR=" + formatDouble(pcs.snrDb, 2));
      CHECK(pcs.tailAllZero);
      std::cout << "av-parity-pcm: case=boot_logo_en"
                << " compared_frames=" << pcs.comparedFrames
                << " rendered_frames=" << pcs.renderedFrames
                << " golden_frames=" << golden.frames
                << " max_diff_lsb=" << formatDouble(pcs.maxDiffLsb, 4)
                << " mean_abs_lsb=" << formatDouble(pcs.meanAbsLsb, 4)
                << " snr_db="
                << (pcs.snrInfinite ? std::string("inf")
                                    : formatDouble(pcs.snrDb, 2))
                << " tail_frames=" << pcs.tailZeroFrames
                << " tail_all_zero=" << (pcs.tailAllZero ? "1" : "0")
                << " golden_sha256=" << golden.sha256 << "\n";
    }
  }

  std::cout << "av-parity: case=boot_logo_en"
            << " frames_presented=" << svc.framesPresented
            << " frames_dropped=" << svc.framesDropped
            << " uploads=" << pr.uploads << " ticks=" << tickCalls
            << " ends=" << svc.ends
            << " audio_updates=" << svc.audioDrivenUpdates
            << " wall_updates=" << svc.wallDrivenUpdates
            << " fallback_updates=" << svc.audioFallbackUpdates
            << " presenter_audio_ticks=" << pr.audioClockTicks
            << " presenter_wall_ticks=" << pr.wallTimeTicks
            << " audio_calls=" << audioCalls
            << " clock_s=" << formatDouble(clock.mediaTimeSeconds(), 6)
            << " grains=" << cs.grainsSubmitted
            << " content_frames=" << cs.contentFrames
            << " frames_output=" << cs.framesOutput
            << " silence_frames=" << cs.silenceFrames
            << " underrun_grains=" << cs.underrunGrains
            << " max_drift_s=" << formatDouble(ps.maxAudioDriftSeconds, 6)
            << " mid_frame=" << midCtx.frameIndex
            << " mid_media_time=" << formatDouble(midCtx.mediaTimeSeconds, 3)
            << " mid_nonblack=" << midNonblack
            << " final_nonblack=" << finalNonblack << "\n";

  engine.shutdown();
  CHECK(!engine.initialized());
}

}  // namespace

int main() {
  std::setvbuf(stdout, nullptr, _IONBF, 0);
  std::cout << "dg_fix05_av_parity_tests (agent-48 end-to-end A/V parity)\n";
  if (!dg::video::ps4OpenH264HookCompiled()) {
    std::cout << "av_parity: skipped (OpenH264 hook not compiled in this "
                 "build)\n";
    return 0;
  }
  const char* originalEnv = std::getenv("DG_VIDEO_ORIGINAL_DIR");
  if (originalEnv == nullptr || originalEnv[0] == '\0') {
    std::cout << "av_parity: skipped (DG_VIDEO_ORIGINAL_DIR not set)\n";
    return 0;
  }
  const fs::path originalsRoot(originalEnv);
  std::error_code ec;
  CHECK_MSG(fs::is_directory(originalsRoot, ec),
            std::string("not a directory: ") + originalsRoot.string());
  if (!fs::is_directory(originalsRoot, ec)) {
    std::cerr << "dg_fix05_av_parity_tests: " << dg::runtime::test::g_failures
              << " failure(s) of " << dg::runtime::test::g_checks << " checks\n";
    return 1;
  }
  fs::path parityDir;
  if (const char* parityEnv = std::getenv("DG_FIX05_AV_PARITY_DIR");
      parityEnv != nullptr && parityEnv[0] != '\0') {
    parityDir = fs::path(parityEnv);
    CHECK_MSG(fs::is_directory(parityDir, ec),
              std::string("parity dir missing: ") + parityDir.string());
  }
  const std::string manifestPath =
      std::string(DG_BOOT_LOGO_TEST_REPO_ROOT) +
      "/analysis/video/prepared_movies_manifest.json";

  // Copy the 5 original movies under their prepared-pack movie_XX.mp4 names
  // into a temp app0 root (originals are never committed).
  TempDir app0Dir("fix05_a48_av_app0");
  const fs::path app0 = app0Dir.path() / "app0";
  fs::create_directories(app0 / "movies", ec);

  bool haveAll = true;
  std::vector<const MovieCase*> allCases;
  for (const MovieCase& c : kLogoCases) allCases.push_back(&c);
  allCases.push_back(&kMovie0Case);
  allCases.push_back(&kCutinCase);

  fs::path logoEnPath;
  for (const MovieCase* c : allCases) {
    const fs::path src = findMovie(originalsRoot, c->filename);
    CHECK_MSG(!src.empty(), std::string(c->filename) + " not found under " +
                                originalsRoot.string());
    if (src.empty()) {
      haveAll = false;
      continue;
    }
    if (std::string(c->tag) == "logo_en") logoEnPath = src;
    fs::copy_file(src, app0 / "movies" / movieFileName(c->movieIndex),
                  fs::copy_options::overwrite_existing, ec);
    CHECK_MSG(!ec, "copy " + src.string() + " failed: " + ec.message());
  }
  if (!haveAll) {
    std::cerr << "dg_fix05_av_parity_tests: " << dg::runtime::test::g_failures
              << " failure(s) of " << dg::runtime::test::g_checks << " checks\n";
    return 1;
  }

  for (const MovieCase* c : allCases) {
    runDirectCase(*c, app0, parityDir, manifestPath);
  }
  runBootLogoCase(kLogoCases[0], logoEnPath, parityDir, manifestPath);

  std::cout << "dg_fix05_av_parity_tests: "
            << (dg::runtime::test::g_failures == 0 ? "PASS" : "FAIL")
            << " checks=" << dg::runtime::test::g_checks
            << " failures=" << dg::runtime::test::g_failures << "\n";
  return dg::runtime::test::g_failures == 0 ? 0 : 1;
}
