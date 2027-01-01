// Shared helpers for the g04 Fam runtime host tests.
//
// Media fixtures are synthetic DGFV files written to a temp directory during
// the test run; no original game assets are read or written.
#pragma once

#include <cmath>
#include <cstdint>
#include <filesystem>
#include <initializer_list>
#include <memory>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "avsync/renderer_video_uploader.h"
#include "gameplay/fam_runtime.h"
#include "render/renderer.h"
#include "test_framework.h"
#include "video/host_sources.h"
#include "video/video_player.h"

namespace dg::fam_test {

using namespace dg::gameplay::fam;

constexpr double kDt = 1.0 / 60.0;
constexpr double kEps = 1e-9;
constexpr std::uint32_t kFbW = 16;
constexpr std::uint32_t kFbH = 16;
constexpr std::uint32_t kClipFrames = 4;
constexpr std::uint32_t kClipFpsNum = 30;
constexpr std::uint32_t kClipFpsDen = 1;
constexpr double kClipDuration =
    static_cast<double>(kClipFrames) * kClipFpsDen / kClipFpsNum;  // 0.1333.. s (8 ticks)

// Solid RGBA8 colors of the 4 synthetic clip frames.
constexpr std::uint8_t kClipColors[kClipFrames][4] = {
    {200, 10, 10, 255},
    {10, 200, 10, 255},
    {10, 10, 200, 255},
    {240, 240, 30, 255},
};

inline bool near(double a, double b, double eps = 1e-9) {
  return std::fabs(a - b) <= eps;
}

inline const FamManifest& shipped_manifest() {
  static const FamManifest manifest =
      load_fam_manifest_file(DG_FAM_MANIFEST_PATH);
  return manifest;
}

// Unique temp directory removed on destruction.
class TempDir {
 public:
  explicit TempDir(const std::string& leaf) {
    static int counter = 0;
    path_ = std::filesystem::temp_directory_path() /
            ("dg_fam_runtime_" + leaf + "_" + std::to_string(++counter));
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
  std::string path() const { return path_.string(); }
  std::string file(const std::string& name) const {
    return (path_ / name).string();
  }

 private:
  std::filesystem::path path_;
};

// Writes a 4x4, 4-frame, 30 fps solid-color DGFV fixture.
inline bool write_clip_fixture(const std::string& path,
                               std::string* error = nullptr) {
  const std::uint32_t w = 4;
  const std::uint32_t h = 4;
  std::vector<std::vector<std::uint8_t>> frames;
  for (std::uint32_t i = 0; i < kClipFrames; ++i) {
    std::vector<std::uint8_t> frame(static_cast<std::size_t>(w) * h * 4);
    for (std::size_t p = 0; p < static_cast<std::size_t>(w) * h; ++p) {
      frame[p * 4 + 0] = kClipColors[i][0];
      frame[p * 4 + 1] = kClipColors[i][1];
      frame[p * 4 + 2] = kClipColors[i][2];
      frame[p * 4 + 3] = kClipColors[i][3];
    }
    frames.push_back(std::move(frame));
  }
  return dg::video::writeDgfvFile(path, w, h, kClipFpsNum, kClipFpsDen, frames,
                                  error);
}

// Software renderer + pixel pipeline + d04 RendererVideoUploader.
struct OffscreenVideo {
  dg::render::Renderer renderer;
  dg::render::PipelineId pipeline = dg::render::kInvalidPipeline;
  bool initialized = false;

  bool init(std::string* error = nullptr) {
    dg::render::RendererConfig config;
    config.backend = dg::render::BackendKind::Software;
    config.width = kFbW;
    config.height = kFbH;
    if (!renderer.initialize(config, error)) {
      return false;
    }
    dg::render::PipelineDesc desc;
    desc.topology = dg::render::PrimitiveTopology::TriangleList;
    desc.blend = dg::render::BlendMode::None;
    desc.filter = dg::render::FilterMode::Nearest;
    desc.wrap = dg::render::WrapMode::Clamp;
    pipeline = renderer.createPipeline(desc, error);
    initialized = pipeline != dg::render::kInvalidPipeline;
    return initialized;
  }
};

// Renders `texture` into a 4x4 corner of the software framebuffer and checks
// that the given pixel equals `color` (+/-1 per channel).
inline bool capture_pixel_matches(OffscreenVideo& off,
                                  dg::render::TextureId texture,
                                  std::uint32_t x, std::uint32_t y,
                                  const std::uint8_t color[4],
                                  std::string* error = nullptr) {
  std::vector<std::uint8_t> fb;
  if (!off.renderer.beginFrame(dg::render::Color::black(), error)) {
    return false;
  }
  dg::render::Rect dst;
  dst.x = 0.0f;
  dst.y = 0.0f;
  dst.width = 4.0f;
  dst.height = 4.0f;
  if (!off.renderer.drawRect(off.pipeline, texture, dst,
                             dg::render::Color::white(),
                             dg::render::UvRect::full(), error)) {
    return false;
  }
  if (!off.renderer.endFrame(error)) {
    return false;
  }
  if (!off.renderer.captureFrame(fb, error)) {
    return false;
  }
  if (fb.size() != static_cast<std::size_t>(kFbW) * kFbH * 4) {
    if (error != nullptr) {
      *error = "unexpected framebuffer size";
    }
    return false;
  }
  const std::size_t idx = (static_cast<std::size_t>(y) * kFbW + x) * 4;
  for (int c = 0; c < 4; ++c) {
    const int diff = static_cast<int>(fb[idx + static_cast<std::size_t>(c)]) -
                     static_cast<int>(color[c]);
    if (diff < -1 || diff > 1) {
      if (error != nullptr) {
        *error = "pixel mismatch at (" + std::to_string(x) + "," +
                 std::to_string(y) + ") channel " + std::to_string(c);
      }
      return false;
    }
  }
  return true;
}

// Uploader whose upload() fails on demand (to exercise MediaUploadFailed).
class SwitchableUploader final : public dg::video::VideoFrameUploader {
 public:
  bool fail = false;
  int closed_count = 0;

  bool upload(const dg::video::VideoFrameView&, std::string* error) override {
    if (fail) {
      if (error != nullptr) {
        *error = "synthetic upload failure";
      }
      return false;
    }
    return true;
  }
  void onVideoClosed() override { ++closed_count; }
};

// Resolver that always opens `path` (a DGFV fixture) and counts calls.
inline FamMediaSourceResolver fixture_resolver(std::string path,
                                               int* calls = nullptr,
                                               std::string* last_media = nullptr) {
  return [path = std::move(path), calls, last_media](
             const FamMediaSource& media,
             std::string* error) -> std::unique_ptr<dg::video::VideoSource> {
    if (calls != nullptr) {
      ++*calls;
    }
    if (last_media != nullptr) {
      *last_media = media.name;
    }
    return dg::video::openDgfvFileSource(path, error);
  };
}

// ---------------------------------------------------------------------------
// Event helpers
// ---------------------------------------------------------------------------

inline std::vector<FamEventType> event_types(const std::vector<FamEvent>& events) {
  std::vector<FamEventType> out;
  out.reserve(events.size());
  for (const FamEvent& event : events) {
    out.push_back(event.type);
  }
  return out;
}

inline std::string format_event_types(const std::vector<FamEvent>& events) {
  std::string out = "[";
  for (std::size_t i = 0; i < events.size(); ++i) {
    if (i != 0) {
      out += ", ";
    }
    out += to_string(events[i].type);
  }
  out += "]";
  return out;
}

inline std::vector<FamEvent> events_of_type(const std::vector<FamEvent>& events,
                                            FamEventType type) {
  std::vector<FamEvent> out;
  for (const FamEvent& event : events) {
    if (event.type == type) {
      out.push_back(event);
    }
  }
  return out;
}

inline bool has_event(const std::vector<FamEvent>& events, FamEventType type) {
  for (const FamEvent& event : events) {
    if (event.type == type) {
      return true;
    }
  }
  return false;
}

inline int event_index(const std::vector<FamEvent>& events, FamEventType type,
                       std::size_t from = 0) {
  for (std::size_t i = from; i < events.size(); ++i) {
    if (events[i].type == type) {
      return static_cast<int>(i);
    }
  }
  return -1;
}

// Checks that the event type sequence equals `expected` and prints both lists
// on mismatch.
inline void check_event_types(dg::test::CheckContext& ctx, const char* file,
                              int line, const std::vector<FamEvent>& events,
                              std::initializer_list<FamEventType> expected) {
  const std::vector<FamEventType> actual = event_types(events);
  const std::vector<FamEventType> want(expected);
  if (actual != want) {
    std::string message = "event sequence mismatch: actual=" +
                          format_event_types(events) + " expected=[";
    bool first = true;
    for (FamEventType type : want) {
      if (!first) {
        message += ", ";
      }
      first = false;
      message += to_string(type);
    }
    message += "]";
    ctx.fail(file, line, message);
  }
}

inline bool contains(const std::string& haystack, const std::string& needle) {
  return haystack.find(needle) != std::string::npos;
}

inline bool manifest_has_issue(const FamManifest& manifest,
                               const std::string& needle) {
  for (const std::string& issue : manifest.validation_issues) {
    if (contains(issue, needle)) {
      return true;
    }
  }
  return false;
}

}  // namespace dg::fam_test

#define CHECK_EVENT_TYPES(events, ...)                                          \
  ::dg::fam_test::check_event_types(dg_ctx, __FILE__, __LINE__, (events),       \
                                    {__VA_ARGS__})
