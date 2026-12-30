// Shared deterministic test harness for the r21 runtime video service tests.
#pragma once

#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <sstream>
#include <string>
#include <vector>

#include "render/renderer.h"
#include "runtime/sha256.h"
#include "runtime/video_service.h"
#include "video/host_sources.h"
#include "video/video_types.h"
#include "video/video_uploader.h"

namespace dg::runtime::test {

inline int g_checks = 0;
inline int g_failures = 0;
inline std::string g_timingReport;

inline void checkNearImpl(double actual, double expected, double tolerance,
                          const char* expr, const char* file, int line) {
  ++g_checks;
  if (!std::isfinite(actual) || std::fabs(actual - expected) > tolerance) {
    ++g_failures;
    std::cerr << "FAIL " << file << ":" << line << ": " << expr
              << " actual=" << actual << " expected=" << expected
              << " tolerance=" << tolerance << "\n";
  }
}

#define CHECK(cond)                                                        \
  do {                                                                     \
    ++::dg::runtime::test::g_checks;                                       \
    if (!(cond)) {                                                         \
      ++::dg::runtime::test::g_failures;                                   \
      std::cerr << "FAIL " << __FILE__ << ":" << __LINE__ << ": " << #cond \
                << "\n";                                                   \
    }                                                                      \
  } while (0)

#define CHECK_MSG(cond, msg)                                              \
  do {                                                                    \
    ++::dg::runtime::test::g_checks;                                      \
    if (!(cond)) {                                                        \
      ++::dg::runtime::test::g_failures;                                  \
      std::cerr << "FAIL " << __FILE__ << ":" << __LINE__ << ": " << #cond \
                << " (" << msg << ")\n";                                  \
    }                                                                     \
  } while (0)

#define CHECK_NEAR(actual, expected, tolerance)                          \
  ::dg::runtime::test::checkNearImpl((actual), (expected), (tolerance),  \
                                     #actual " ~= " #expected, __FILE__,  \
                                     __LINE__)

inline bool containsText(const std::string& haystack,
                         const std::string& needle) {
  return haystack.find(needle) != std::string::npos;
}

class TempDir {
 public:
  explicit TempDir(const std::string& tag) {
    static uint64_t counter = 0;
    const auto stamp =
        std::chrono::steady_clock::now().time_since_epoch().count();
    path_ = std::filesystem::temp_directory_path() /
            ("dg_runtime_r21_" + tag + "_" + std::to_string(stamp) + "_" +
             std::to_string(++counter));
    std::error_code ec;
    std::filesystem::remove_all(path_, ec);
    std::filesystem::create_directories(path_, ec);
  }
  ~TempDir() {
    std::error_code ec;
    std::filesystem::remove_all(path_, ec);
  }
  TempDir(const TempDir&) = delete;
  TempDir& operator=(const TempDir&) = delete;

  const std::filesystem::path& path() const { return path_; }
  std::string str() const { return path_.string(); }
  std::string file(const std::string& name) const {
    return (path_ / name).string();
  }

 private:
  std::filesystem::path path_;
};

inline dg::render::Color frameColor(uint32_t index) {
  return dg::render::Color(static_cast<uint8_t>(20 + 40 * index),
                           static_cast<uint8_t>(60 + 15 * index),
                           static_cast<uint8_t>(200 - 25 * index), 255);
}

inline std::vector<uint8_t> makeUniformFrame(uint32_t width, uint32_t height,
                                             uint32_t index) {
  const dg::render::Color c = frameColor(index);
  std::vector<uint8_t> pixels(static_cast<size_t>(width) * height * 4);
  for (size_t i = 0; i < pixels.size(); i += 4) {
    pixels[i + 0] = c.r;
    pixels[i + 1] = c.g;
    pixels[i + 2] = c.b;
    pixels[i + 3] = c.a;
  }
  return pixels;
}

inline bool writeSyntheticDgfv(const std::string& path, uint32_t width,
                               uint32_t height, uint32_t fpsNumerator,
                               uint32_t fpsDenominator, uint32_t frameCount,
                               std::string* error = nullptr) {
  std::filesystem::path fsPath(path);
  std::error_code ec;
  if (fsPath.has_parent_path()) {
    std::filesystem::create_directories(fsPath.parent_path(), ec);
  }
  std::vector<std::vector<uint8_t>> frames;
  frames.reserve(frameCount);
  for (uint32_t i = 0; i < frameCount; ++i) {
    frames.push_back(makeUniformFrame(width, height, i));
  }
  return dg::video::writeDgfvFile(path, width, height, fpsNumerator,
                                  fpsDenominator, frames, error);
}

class MemoryFrameUploader final : public dg::video::VideoFrameUploader {
 public:
  bool upload(const dg::video::VideoFrameView& frame,
              std::string* error) override {
    ++attempts;
    if (failNext > 0) {
      --failNext;
      if (error != nullptr) {
        *error = "injected sink failure";
      }
      return false;
    }
    if (frame.data == nullptr || frame.width == 0 || frame.height == 0 ||
        frame.stride < frame.width * 4) {
      if (error != nullptr) {
        *error = "memory uploader: invalid frame view";
      }
      return false;
    }
    const size_t packed = static_cast<size_t>(frame.width) * frame.height * 4;
    pixels.assign(packed, 0);
    for (uint32_t y = 0; y < frame.height; ++y) {
      std::memcpy(pixels.data() + static_cast<size_t>(y) * frame.width * 4,
                  frame.data + static_cast<size_t>(y) * frame.stride,
                  static_cast<size_t>(frame.width) * 4);
    }
    ++uploadCount;
    width = frame.width;
    height = frame.height;
    lastFrameIndex = frame.frameIndex;
    lastMediaTimeSeconds = frame.mediaTimeSeconds;
    frameIndices.push_back(frame.frameIndex);
    return true;
  }

  void onVideoClosed() override { ++closedCount; }

  void reset() {
    attempts = 0;
    failNext = 0;
    uploadCount = 0;
    closedCount = 0;
    width = 0;
    height = 0;
    lastFrameIndex = 0;
    lastMediaTimeSeconds = 0.0;
    frameIndices.clear();
    pixels.clear();
  }

  int attempts = 0;
  int failNext = 0;
  uint64_t uploadCount = 0;
  int closedCount = 0;
  uint32_t width = 0;
  uint32_t height = 0;
  uint32_t lastFrameIndex = 0;
  double lastMediaTimeSeconds = 0.0;
  std::vector<uint32_t> frameIndices;
  std::vector<uint8_t> pixels;
};

inline void writeFile(const std::string& path, const std::string& text) {
  std::ofstream out(path, std::ios::binary | std::ios::trunc);
  out << text;
}

inline std::string readFile(const std::string& path) {
  std::ifstream in(path, std::ios::binary);
  std::ostringstream buffer;
  buffer << in.rdbuf();
  return buffer.str();
}

inline std::string fixed6(double value) {
  std::ostringstream out;
  out << std::fixed << std::setprecision(6) << value;
  return out.str();
}

inline std::string jsonEscape(const std::string& text) {
  std::string out;
  out.reserve(text.size() + 2);
  for (const char c : text) {
    if (c == '"' || c == '\\') {
      out.push_back('\\');
    }
    out.push_back(c);
  }
  return out;
}

// ---------------------------------------------------------------------------
// Compact synthetic manifest builder (same schema as the committed e10 pack)
// ---------------------------------------------------------------------------
struct CompactMovieSpec {
  std::string filename = "T_TEST_000.mp4";
  std::string category = "Event";
  std::string action = "copy";  // copy | remux_faststart | transcode
  bool hasAudio = true;
  uint32_t width = 1280;
  uint32_t height = 720;
  std::string profile = "High";
  uint32_t level = 40;
  uint32_t fpsNum = 24;
  uint32_t fpsDen = 1;
  uint32_t nbFrames = 24;
  bool inputFaststart = true;
  bool outputHasCtts = false;
  std::string shaInput;
  std::string shaOutput;
  uint64_t inputBytes = 0;
  uint64_t outputBytes = 0;
};

inline std::string zeroPad2(uint32_t value) {
  std::string text = std::to_string(value);
  if (text.size() < 2) {
    text.insert(0, 2 - text.size(), '0');
  }
  return text;
}

inline std::string buildCompactManifestJson(
    const std::vector<CompactMovieSpec>& specs) {
  struct Stream {
    uint64_t bytes = 0;
    std::string sha;
    uint32_t width = 1280;
    uint32_t height = 720;
    std::string profile = "High";
    uint32_t level = 40;
    std::string fps;
    uint32_t nbFrames = 24;
    double duration = 1.0;
    uint64_t videoBitRate = 5000000;
    bool faststart = true;
    bool hasAudio = true;
    bool hasCtts = false;
  };
  struct Entry {
    uint32_t index = 0;
    std::string filename;
    std::string category;
    std::string sourceRelpath;
    std::string outputRelpath;
    std::string app0Path;
    std::string e04Action;
    std::string action;
    Stream input;
    Stream output;
    bool noCttsTrue = false;
  };

  std::vector<Entry> entries;
  entries.reserve(specs.size());
  std::map<std::string, uint32_t> actionCounts;
  std::map<std::string, uint32_t> resolutionCounts;
  std::map<std::string, uint32_t> profileCounts;
  uint32_t audioTracks = 0;
  uint64_t totalInputBytes = 0;
  uint64_t totalOutputBytes = 0;
  double totalInputDuration = 0.0;
  double totalOutputDuration = 0.0;
  uint32_t noCttsOk = 0;

  for (size_t i = 0; i < specs.size(); ++i) {
    const CompactMovieSpec& s = specs[i];
    Entry e;
    e.index = static_cast<uint32_t>(i);
    e.filename = s.filename;
    e.category = s.category;
    e.sourceRelpath = "PUKEY_TEST/Content/Bacchus/Movie/" + s.category + "/" +
                      s.filename;
    e.outputRelpath = "movies/movie_" + zeroPad2(e.index) + ".mp4";
    e.app0Path = "/app0/movies/movie_" + zeroPad2(e.index) + ".mp4";
    e.action = s.action;
    if (s.action == "copy") {
      e.e04Action = "copy";
    } else if (s.action == "remux_faststart") {
      e.e04Action = "remux_faststart";
    } else {
      e.e04Action = "transcode_1080p_h264_l42";
    }

    const double rawDuration = s.fpsNum == 0 || s.fpsDen == 0
                                   ? 0.0
                                   : static_cast<double>(s.nbFrames) *
                                         static_cast<double>(s.fpsDen) /
                                         static_cast<double>(s.fpsNum);
    const double duration = std::stod(fixed6(rawDuration));
    const std::string fps =
        std::to_string(s.fpsNum) + "/" + std::to_string(s.fpsDen);

    const uint64_t autoInBytes =
        s.action == "copy"
            ? static_cast<uint64_t>(100000 + i * 13)
            : static_cast<uint64_t>(200000 + i * 17);
    const uint64_t autoOutBytes =
        s.action == "copy" ? autoInBytes
                           : static_cast<uint64_t>(150000 + i * 11);
    const std::string inSha =
        s.shaInput.empty()
            ? sha256Hex("in:" + std::to_string(i) + ":" + s.filename)
            : s.shaInput;
    const std::string outSha =
        s.shaOutput.empty()
            ? (s.action == "copy"
                   ? inSha
                   : sha256Hex("out:" + std::to_string(i) + ":" + s.filename))
            : s.shaOutput;

    e.input.bytes = s.inputBytes != 0 ? s.inputBytes : autoInBytes;
    e.input.sha = inSha;
    e.input.fps = fps;
    e.input.nbFrames = s.nbFrames;
    e.input.duration = duration;
    e.input.videoBitRate =
        s.action == "copy" ? 5000000 : 8000000;
    e.input.faststart =
        s.action == "transcode" ? true : s.inputFaststart;
    e.input.hasAudio = s.hasAudio;
    if (s.action == "copy" || s.action == "remux_faststart") {
      e.input.width = s.width;
      e.input.height = s.height;
      e.input.profile = s.profile;
      e.input.level = s.level;
    } else {
      e.input.width = 2560;
      e.input.height = 1440;
      e.input.profile = "Main";
      e.input.level = 50;
    }

    e.output.bytes = s.outputBytes != 0 ? s.outputBytes : autoOutBytes;
    e.output.sha = outSha;
    e.output.width = s.width;
    e.output.height = s.height;
    e.output.profile = s.profile;
    e.output.level = s.level;
    e.output.fps = fps;
    e.output.nbFrames = s.nbFrames;
    e.output.duration = duration;
    e.output.videoBitRate = s.action == "copy" ? 5000000 : 900000;
    e.output.faststart = true;
    e.output.hasAudio = s.hasAudio;
    e.output.hasCtts = s.action == "transcode" ? false : s.outputHasCtts;
    e.noCttsTrue = s.action == "transcode";

    ++actionCounts[s.action];
    ++resolutionCounts[std::to_string(s.width) + "x" +
                       std::to_string(s.height)];
    ++profileCounts[s.profile + "@L" + std::to_string(s.level / 10) + "." +
                    std::to_string(s.level % 10)];
    if (s.hasAudio) {
      ++audioTracks;
    }
    totalInputBytes += e.input.bytes;
    totalOutputBytes += e.output.bytes;
    totalInputDuration += duration;
    totalOutputDuration += duration;
    if (e.noCttsTrue) {
      ++noCttsOk;
    }
    entries.push_back(e);
  }

  std::string digestInput;
  for (const Entry& e : entries) {
    digestInput += std::to_string(e.index) + "\t" + e.action + "\t" +
                   e.input.sha + "\t" + e.output.sha + "\t" +
                   std::to_string(e.output.bytes) + "\n";
  }
  const std::string digest = sha256Hex(digestInput);
  const std::string sourceSha = sha256Hex("r21-compact-source-manifest");

  const auto emitMap = [](std::ostringstream& out,
                          const std::map<std::string, uint32_t>& values) {
    out << "{";
    bool first = true;
    for (const auto& kv : values) {
      if (!first) {
        out << ",";
      }
      first = false;
      out << "\"" << jsonEscape(kv.first) << "\":" << kv.second;
    }
    out << "}";
  };

  const auto emitStream = [](std::ostringstream& out, const Stream& s,
                             bool isOutput) {
    out << "{\"bytes\":" << s.bytes << ",\"sha256\":\"" << s.sha
        << "\",\"width\":" << s.width << ",\"height\":" << s.height
        << ",\"video_codec\":\"h264\",\"profile\":\"" << s.profile
        << "\",\"level\":" << s.level
        << ",\"pix_fmt\":\"yuv420p\",\"fps\":\"" << s.fps
        << "\",\"nb_frames\":" << s.nbFrames << ",\"duration\":"
        << fixed6(s.duration) << ",\"video_bit_rate\":" << s.videoBitRate
        << ",\"faststart\":" << (s.faststart ? "true" : "false");
    if (isOutput) {
      out << ",\"has_ctts\":" << (s.hasCtts ? "true" : "false")
          << ",\"top_level_boxes\":[\"ftyp\",\"moov\",\"free\",\"mdat\"]"
          << ",\"sync_samples\":2";
    }
    out << ",\"has_audio\":" << (s.hasAudio ? "true" : "false");
    if (s.hasAudio) {
      out << ",\"audio_codec\":\"aac\",\"audio_profile\":\"LC\""
          << ",\"audio_sample_rate\":48000,\"audio_channels\":2"
          << ",\"audio_duration\":" << fixed6(s.duration)
          << ",\"audio_bit_rate\":128000";
    }
    out << "}";
  };

  std::ostringstream out;
  out << "{\"schema\":\"dgps4.prepared-movies.v1\",\"task\":\"r21-test\","
      << "\"generated_utc\":\"2026-12-29T00:00:00Z\","
      << "\"generator\":\"tests/runtime\",\"policy\":\"action\","
      << "\"source_manifest\":{\"schema\":\"dgps4.video-extraction.v1\","
      << "\"path\":\"analysis/video/extracted_manifest.json\","
      << "\"sha256\":\"" << sourceSha << "\","
      << "\"videos\":" << entries.size() << "},";
  out << "\"tools\":{},\"recipe\":{},";
  out << "\"output\":{\"out_dir\":\"build/runtime\",\"movies_subdir\":\"movies\","
      << "\"name_pattern\":\"movie_{index:02d}.mp4\","
      << "\"app0_prefix\":\"/app0/movies\",";
  std::string indexRange;
  if (!entries.empty()) {
    indexRange = zeroPad2(0) + ".." + zeroPad2(static_cast<uint32_t>(
                                             entries.size() - 1));
  }
  out << "\"index_range\":\"" << indexRange
      << "\",\"payload_committed\":false},";

  std::map<std::string, uint32_t> checks;
  const uint32_t count = static_cast<uint32_t>(entries.size());
  checks["probe_ok"] = count;
  checks["decode_ok"] = count;
  checks["faststart_ok"] = count;
  checks["frames_ok"] = count;
  checks["fps_ok"] = count;
  checks["duration_ok"] = count;
  checks["audio_ok"] = count;
  checks["no_ctts_ok"] = noCttsOk;

  out << "\"summary\":{\"inputs\":" << count << ",\"outputs\":" << count
      << ",\"passed\":" << count << ",\"failed\":0,\"actions\":";
  emitMap(out, actionCounts);
  out << ",\"escalated\":0,\"input_audio_tracks\":" << audioTracks
      << ",\"input_bytes\":" << totalInputBytes
      << ",\"output_bytes\":" << totalOutputBytes << ",\"output_ratio\":"
      << fixed6(totalInputBytes == 0
                    ? 0.0
                    : static_cast<double>(totalOutputBytes) /
                          static_cast<double>(totalInputBytes))
      << ",\"input_duration_seconds\":" << fixed6(totalInputDuration)
      << ",\"output_duration_seconds\":" << fixed6(totalOutputDuration)
      << ",\"output_resolutions\":";
  emitMap(out, resolutionCounts);
  out << ",\"output_video_profiles\":";
  emitMap(out, profileCounts);
  out << ",\"checks\":";
  emitMap(out, checks);
  out << ",\"pack_digest_sha256\":\"" << digest << "\","
      << "\"pack_digest_recipe\":\"sha256 over index/action/sha/bytes lines\","
      << "\"wall_seconds\":0.0},\"videos\":[";

  for (size_t i = 0; i < entries.size(); ++i) {
    const Entry& e = entries[i];
    if (i != 0) {
      out << ",";
    }
    const std::string e04Reasons =
        e.action == "copy" ? "[]"
                           : "[\"input exceeds PS4 limits or needs faststart\"]";
    out << "{\"index\":" << e.index << ",\"filename\":\""
        << jsonEscape(e.filename) << "\",\"category\":\""
        << jsonEscape(e.category) << "\",\"source_relpath\":\""
        << jsonEscape(e.sourceRelpath) << "\",\"output_relpath\":\""
        << jsonEscape(e.outputRelpath) << "\",\"app0_path\":\""
        << jsonEscape(e.app0Path) << "\",\"e04_action\":\""
        << e.e04Action << "\",\"action\":\"" << e.action
        << "\",\"e04_reasons\":" << e04Reasons << ",\"input\":";
    emitStream(out, e.input, false);
    out << ",\"output\":";
    emitStream(out, e.output, true);
    out << ",\"verify\":{\"probe\":true,\"decode\":true,\"faststart\":true,"
        << "\"no_ctts\":"
        << (e.action == "transcode"
                ? std::string("true")
                : std::string("null"))
        << ",\"frames\":true,\"fps\":true,\"duration\":true,\"audio\":true,"
        << "\"duration_delta_ms\":0.0,\"decode_errors\":[],\"errors\":[]},"
        << "\"ffmpeg_args\":";
    if (e.action == "copy") {
      out << "null";
    } else if (e.action == "remux_faststart") {
      out << "[\"-map\",\"0\",\"-c\",\"copy\",\"-movflags\",\"+faststart\"]";
    } else {
      out << "[\"-c:v\",\"libx264\",\"-c:a\",\"aac\"]";
    }
    out << ",\"ok\":true,\"errors\":[]}";
  }
  out << "]}";
  return out.str();
}

inline bool buildCompactCatalog(const std::vector<CompactMovieSpec>& specs,
                                MovieCatalog* out,
                                std::string* error = nullptr) {
  PreparedManifest manifest;
  ManifestValidationReport report;
  std::string manifestError;
  PreparedManifestValidationOptions options;
  options.expectedVideoCount = 0;
  const std::string json = buildCompactManifestJson(specs);
  if (!parsePreparedMovieManifest(json, "compact-manifest", &manifest, &report,
                                  options, &manifestError)) {
    if (error != nullptr) {
      *error = manifestError + "\n" + formatManifestValidationReport(report);
    }
    return false;
  }
  return MovieCatalog::build(std::move(manifest), out, error);
}

// Pixel-samples a service texture through the software renderer.
inline bool captureTextureSample(dg::render::Renderer& renderer,
                                 dg::render::PipelineId pipeline,
                                 dg::render::TextureId texture,
                                 uint32_t width, uint32_t height,
                                 dg::render::Color* sampled,
                                 std::string* error = nullptr) {
  if (!renderer.beginFrame(dg::render::Color::black(), error)) {
    return false;
  }
  dg::render::Rect dst;
  dst.x = 0.0f;
  dst.y = 0.0f;
  dst.width = static_cast<float>(width);
  dst.height = static_cast<float>(height);
  if (!renderer.drawRect(pipeline, texture, dst, dg::render::Color::white(),
                         dg::render::UvRect::full(), error)) {
    return false;
  }
  if (!renderer.endFrame(error)) {
    return false;
  }
  std::vector<uint8_t> framebuffer;
  if (!renderer.captureFrame(framebuffer, error)) {
    return false;
  }
  if (framebuffer.size() < 4) {
    if (error != nullptr) {
      *error = "captureFrame returned an empty framebuffer";
    }
    return false;
  }
  sampled->r = framebuffer[0];
  sampled->g = framebuffer[1];
  sampled->b = framebuffer[2];
  sampled->a = framebuffer[3];
  return true;
}

void runRuntimeFoundationTests();
void runServiceLifecycleTests();
void runServiceFadeLoopErrorTests();
void runServiceRendererTests();
void runAudioModeTests();
void runAvRuntimeTests();

extern std::string g_av_runtime_session_hash;

}  // namespace dg::runtime::test
