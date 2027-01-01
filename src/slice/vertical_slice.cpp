// Drunken Goddess Reflux PS4 port - r01 integrated vertical slice runtime.
//
// See vertical_slice.h for the library inventory and determinism contract.
#include "slice/vertical_slice.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <exception>
#include <fstream>
#include <limits>
#include <memory>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "assets/dgpack.h"
#include "core/event.h"
#include "core/game_loop.h"
#include "core/placeholder_states.h"
#include "core/state_machine.h"
#include "dg/audio/audio_clip.hpp"
#include "dg/audio/audio_types.hpp"
#include "dg/audio/mixer.hpp"
#include "dg/audio/wav_backend.hpp"
#include "dg/audio/wav_io.hpp"
#include "dg/save/paths.hpp"
#include "dg/save/settings.hpp"
#include "dg/save/settings_store.hpp"
#include "dg/save/store.hpp"
#include "input/input_manager.hpp"
#include "input/scripted_backend.hpp"
#include "platform/paths.h"
#include "platform/platform.h"
#include "platform/timer.h"
#include "render/image_io.h"
#include "render/renderer.h"
#include "video/host_sources.h"
#include "video/video_player.h"
#include "video/video_uploader.h"

namespace dg::slice {
namespace {

constexpr std::uint64_t kFnvOffsetBasis = 14695981039346656037ull;
constexpr std::uint64_t kFnvPrime = 1099511628211ull;
constexpr std::uint64_t kMaxFrames = 1000000ull;
constexpr std::uint32_t kVideoFpsNumerator = 15u;
constexpr std::uint32_t kVideoFpsDenominator = 1u;
constexpr std::uint32_t kCheckerTilePixels = 32u;

void hashUpdate(std::uint64_t& hash, const void* data, std::size_t size) {
  const auto* bytes = static_cast<const std::uint8_t*>(data);
  for (std::size_t i = 0; i < size; ++i) {
    hash ^= static_cast<std::uint64_t>(bytes[i]);
    hash *= kFnvPrime;
  }
}

std::uint64_t hashBytes(const void* data, std::size_t size) {
  std::uint64_t hash = kFnvOffsetBasis;
  hashUpdate(hash, data, size);
  return hash;
}

// Locale-independent fixed two-decimal formatting (trace + golden manifest).
std::string formatFixed2(double value) {
  if (!std::isfinite(value)) {
    return "nan";
  }
  const bool negative = value < 0.0;
  const double scaled = std::floor(std::fabs(value) * 100.0 + 0.5);
  const std::uint64_t total = static_cast<std::uint64_t>(scaled);
  std::string out = std::to_string(total / 100u);
  out.push_back('.');
  const unsigned fraction = static_cast<unsigned>(total % 100u);
  if (fraction < 10u) {
    out.push_back('0');
  }
  out += std::to_string(fraction);
  if (negative && total != 0) {
    out.insert(out.begin(), '-');
  }
  return out;
}

std::uint16_t readU16Le(const std::uint8_t* p) {
  return static_cast<std::uint16_t>(static_cast<std::uint16_t>(p[0]) |
                                    (static_cast<std::uint16_t>(p[1]) << 8));
}

std::uint32_t readU32Le(const std::uint8_t* p) {
  return static_cast<std::uint32_t>(p[0]) | (static_cast<std::uint32_t>(p[1]) << 8) |
         (static_cast<std::uint32_t>(p[2]) << 16) | (static_cast<std::uint32_t>(p[3]) << 24);
}

bool hasMagic(const std::vector<std::uint8_t>& data, const char* magic, std::size_t& magic_len) {
  magic_len = std::strlen(magic);
  return data.size() >= magic_len && std::memcmp(data.data(), magic, magic_len) == 0;
}

struct CheckerTexture {
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  std::vector<std::uint8_t> rgba;
};

struct BeepAudio {
  std::uint32_t sample_rate = 0;
  std::vector<float> samples;
};

struct IntroVideo {
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  std::vector<std::vector<std::uint8_t>> rgba_frames;
};

bool parseCheckerTexture(const std::vector<std::uint8_t>& payload, CheckerTexture& out,
                         std::string* error) {
  static const char kMagic[] = "DGFIX-TEXTURE-RGBA8-V1\n";
  std::size_t magic_len = 0;
  if (!hasMagic(payload, kMagic, magic_len) || payload.size() < magic_len + 8u) {
    *error = "checker texture: bad magic or truncated header";
    return false;
  }
  const std::uint32_t width = readU32Le(payload.data() + magic_len);
  const std::uint32_t height = readU32Le(payload.data() + magic_len + 4u);
  if (width == 0 || height == 0 || width > render::kMaxTextureDimension ||
      height > render::kMaxTextureDimension) {
    *error = "checker texture: invalid dimensions";
    return false;
  }
  const std::uint64_t expected = static_cast<std::uint64_t>(magic_len + 8u) +
                                 static_cast<std::uint64_t>(width) * height * 4u;
  if (expected != payload.size()) {
    *error = "checker texture: payload size mismatch";
    return false;
  }
  out.width = width;
  out.height = height;
  out.rgba.assign(payload.begin() + static_cast<std::ptrdiff_t>(magic_len + 8u), payload.end());
  return true;
}

bool parseBeepAudio(const std::vector<std::uint8_t>& payload, BeepAudio& out,
                    std::string* error) {
  static const char kMagic[] = "DGFIX-AUDIO-PCM16LE-MONO-V1\n";
  std::size_t magic_len = 0;
  if (!hasMagic(payload, kMagic, magic_len) || payload.size() < magic_len + 8u) {
    *error = "beep audio: bad magic or truncated header";
    return false;
  }
  const std::uint32_t rate = readU32Le(payload.data() + magic_len);
  const std::uint32_t samples = readU32Le(payload.data() + magic_len + 4u);
  if (rate == 0 || samples == 0) {
    *error = "beep audio: invalid rate or sample count";
    return false;
  }
  const std::uint64_t expected = static_cast<std::uint64_t>(magic_len + 8u) +
                                 static_cast<std::uint64_t>(samples) * 2u;
  if (expected != payload.size()) {
    *error = "beep audio: payload size mismatch";
    return false;
  }
  out.sample_rate = rate;
  out.samples.resize(samples);
  const std::uint8_t* pcm = payload.data() + magic_len + 8u;
  for (std::uint32_t i = 0; i < samples; ++i) {
    const std::int16_t pcm16 = static_cast<std::int16_t>(readU16Le(pcm + static_cast<std::size_t>(i) * 2u));
    out.samples[i] = audio::pcm16ToFloat(pcm16);
  }
  return true;
}

bool parseIntroVideo(const std::vector<std::uint8_t>& payload, IntroVideo& out,
                     std::string* error) {
  static const char kMagic[] = "DGFIX-VIDEO-RGB24-V1\n";
  std::size_t magic_len = 0;
  if (!hasMagic(payload, kMagic, magic_len) || payload.size() < magic_len + 12u) {
    *error = "intro video: bad magic or truncated header";
    return false;
  }
  const std::uint32_t frames = readU32Le(payload.data() + magic_len);
  const std::uint32_t width = readU32Le(payload.data() + magic_len + 4u);
  const std::uint32_t height = readU32Le(payload.data() + magic_len + 8u);
  if (frames == 0 || width == 0 || height == 0) {
    *error = "intro video: invalid header values";
    return false;
  }
  const std::uint64_t rgb_frame_bytes = static_cast<std::uint64_t>(width) * height * 3u;
  const std::uint64_t expected = static_cast<std::uint64_t>(magic_len + 12u) +
                                 static_cast<std::uint64_t>(frames) * rgb_frame_bytes;
  if (expected != payload.size()) {
    *error = "intro video: payload size mismatch";
    return false;
  }
  out.width = width;
  out.height = height;
  out.rgba_frames.assign(frames, std::vector<std::uint8_t>());
  const std::size_t pixel_count = static_cast<std::size_t>(width) * height;
  const std::uint8_t* src = payload.data() + magic_len + 12u;
  for (std::uint32_t f = 0; f < frames; ++f) {
    std::vector<std::uint8_t>& rgba = out.rgba_frames[f];
    rgba.resize(pixel_count * 4u);
    for (std::size_t i = 0; i < pixel_count; ++i) {
      rgba[i * 4u + 0u] = src[0];
      rgba[i * 4u + 1u] = src[1];
      rgba[i * 4u + 2u] = src[2];
      rgba[i * 4u + 3u] = 255u;
      src += 3;
    }
  }
  return true;
}

bool readBinaryFile(const std::string& path, std::vector<std::uint8_t>& out,
                    std::string* error) {
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    *error = "failed to open for reading: " + path;
    return false;
  }
  in.seekg(0, std::ios::end);
  const std::streamoff size = in.tellg();
  if (size < 0) {
    *error = "failed to determine file size: " + path;
    return false;
  }
  in.seekg(0, std::ios::beg);
  out.resize(static_cast<std::size_t>(size));
  if (size != 0) {
    in.read(reinterpret_cast<char*>(out.data()), static_cast<std::streamsize>(size));
  }
  if (!in) {
    *error = "failed to read file: " + path;
    return false;
  }
  return true;
}

bool writeTextFile(const std::string& path, const std::string& content, std::string* error) {
  std::ofstream out(path, std::ios::binary | std::ios::trunc);
  if (!out) {
    *error = "failed to open for writing: " + path;
    return false;
  }
  out.write(content.data(), static_cast<std::streamsize>(content.size()));
  out.flush();
  if (!out.good()) {
    *error = "failed to write file: " + path;
    return false;
  }
  return true;
}

class PlatformGuard {
 public:
  explicit PlatformGuard(std::string* error) : ok_(platform::initialize(error)) {}
  ~PlatformGuard() {
    if (ok_) {
      platform::shutdown();
    }
  }
  PlatformGuard(const PlatformGuard&) = delete;
  PlatformGuard& operator=(const PlatformGuard&) = delete;

  bool ok() const { return ok_; }

 private:
  bool ok_ = false;
};

void sliceAudioRenderCallback(void* user, float* interleaved_stereo, std::size_t frames) {
  static_cast<audio::Mixer*>(user)->renderFloat(interleaved_stereo, frames);
}

void applyAudioSettings(audio::Mixer& mixer, const save::Settings& settings) {
  mixer.setBusVolume(audio::BusId::Master, static_cast<float>(settings.audio.master_volume));
  mixer.setBusMuted(audio::BusId::Master, settings.audio.muted);
  mixer.setBusVolume(audio::BusId::BGM, static_cast<float>(settings.audio.bgm_volume));
  mixer.setBusVolume(audio::BusId::SFX, static_cast<float>(settings.audio.se_volume));
  mixer.setBusVolume(audio::BusId::Voice, static_cast<float>(settings.audio.voice_volume));
  mixer.setBusVolume(audio::BusId::UI, 1.0f);
  mixer.setBusMuted(audio::BusId::UI, false);
}

struct SceneResources {
  render::PipelineId opaque = render::kInvalidPipeline;
  render::PipelineId blend = render::kInvalidPipeline;
  render::PipelineId repeat = render::kInvalidPipeline;
  render::TextureId checker = render::kInvalidTexture;
  render::TextureId video = render::kInvalidTexture;
  std::uint32_t width = 0;
  std::uint32_t height = 0;
};

struct SceneState {
  std::string_view state;
  std::uint64_t tick = 0;
  double elapsed = 0.0;
  double score = 0.0;
  double boot_duration = 0.0;
  double ui_scale = 1.0;
  bool video_ready = false;
};

// Draws one deterministic frame derived from the current d08 placeholder state,
// the d03 checker texture, the d11 video texture and d09 UI scale.
bool renderScene(render::Renderer& renderer, const SceneResources& res, const SceneState& scene,
                 std::string* error) {
  using namespace dg::render;
  Color clear(0, 0, 0, 255);
  if (scene.state == "boot") {
    clear = Color(10, 14, 28, 255);
  } else if (scene.state == "title") {
    clear = Color(28, 18, 48, 255);
  } else if (scene.state == "gameplay" || scene.state == "pause") {
    clear = Color(12, 32, 24, 255);
  }
  if (!renderer.beginFrame(clear, error)) {
    return false;
  }
  const float w = static_cast<float>(res.width);
  const float h = static_cast<float>(res.height);
  const UvRect full = UvRect::full();
  auto draw = [&](PipelineId pipe, TextureId tex, const Rect& rect, Color tint, const UvRect& uv) {
    std::string local;
    if (!renderer.drawRect(pipe, tex, rect, tint, uv, &local)) {
      if (error != nullptr) {
        *error = "renderScene drawRect failed: " + local;
      }
      return false;
    }
    return true;
  };

  // Floor band (opaque pipeline, untextured).
  if (!draw(res.opaque, kInvalidTexture, Rect{0.0f, h * 0.72f, w, h * 0.28f},
            Color(8, 8, 16, 255), full)) {
    return false;
  }
  // Tiled checker strip from the dgpack texture (repeat wrap).
  const UvRect tiled{0.0f, 0.0f, w / static_cast<float>(kCheckerTilePixels),
                     48.0f / static_cast<float>(kCheckerTilePixels)};
  if (!draw(res.repeat, res.checker, Rect{0.0f, 16.0f, w, 48.0f}, Color(255, 255, 255, 255),
            tiled)) {
    return false;
  }
  // Video frame quad from the d11 uploader.
  if (scene.video_ready) {
    Color tint = Color::white();
    if (scene.state == "boot") {
      tint = Color(170, 200, 255, 255);
    } else if (scene.state == "pause") {
      tint = Color(110, 110, 110, 255);
    }
    if (!draw(res.blend, res.video, Rect{244.0f, 12.0f, 64.0f, 64.0f}, tint, full)) {
      return false;
    }
  } else if (!draw(res.blend, kInvalidTexture, Rect{244.0f, 12.0f, 64.0f, 64.0f},
                   Color(40, 40, 60, 255), full)) {
    return false;
  }

  if (scene.state == "boot") {
    if (!draw(res.blend, kInvalidTexture, Rect{40.0f, 84.0f, 240.0f, 10.0f},
              Color(30, 40, 64, 255), full)) {
      return false;
    }
    double progress = scene.boot_duration > 0.0 ? scene.elapsed / scene.boot_duration : 1.0;
    progress = std::clamp(progress, 0.0, 1.0);
    if (progress > 0.0) {
      const float fill = static_cast<float>(240.0 * progress);
      if (!draw(res.blend, kInvalidTexture, Rect{40.0f, 84.0f, fill, 10.0f},
                Color(80, 180, 255, 255), full)) {
        return false;
      }
    }
    const float dot_x = 40.0f + static_cast<float>((scene.tick * 3u) % 240u);
    if (!draw(res.blend, kInvalidTexture, Rect{dot_x, 100.0f, 6.0f, 6.0f},
              Color(255, 255, 255, 255), full)) {
      return false;
    }
  } else if (scene.state == "title") {
    const float panel_w = static_cast<float>(80.0 * scene.ui_scale);
    if (!draw(res.blend, kInvalidTexture, Rect{24.0f, 74.0f, panel_w, 22.0f},
              Color(240, 180, 50, 220), full)) {
      return false;
    }
    const float underline = 40.0f + static_cast<float>((scene.tick % 60u) * 2u);
    if (!draw(res.blend, kInvalidTexture, Rect{24.0f, 100.0f, underline, 4.0f},
              Color(255, 255, 255, 255), full)) {
      return false;
    }
  } else if (scene.state == "gameplay" || scene.state == "pause") {
    float score_w = 20.0f + static_cast<float>(scene.score * 4.0);
    if (score_w > 260.0f) {
      score_w = 260.0f;
    }
    if (!draw(res.blend, kInvalidTexture, Rect{24.0f, 78.0f, score_w, 14.0f},
              Color(90, 230, 120, 255), full)) {
      return false;
    }
    const float px = 24.0f + static_cast<float>((scene.tick * 7u) % 270u);
    if (!draw(res.blend, kInvalidTexture, Rect{px, 104.0f, 12.0f, 12.0f},
              Color(255, 220, 90, 255), full)) {
      return false;
    }
    if (scene.state == "pause") {
      if (!draw(res.blend, kInvalidTexture, Rect{0.0f, 0.0f, w, h}, Color(0, 0, 0, 140), full)) {
        return false;
      }
      if (!draw(res.blend, kInvalidTexture, Rect{110.0f, 70.0f, 100.0f, 40.0f},
                Color(200, 60, 60, 200), full)) {
        return false;
      }
      const float pulse = static_cast<float>((scene.tick * 2u) % 80u);
      if (!draw(res.blend, kInvalidTexture, Rect{120.0f, 116.0f, 80.0f - pulse, 6.0f},
                Color(255, 255, 255, 255), full)) {
        return false;
      }
    }
  }

  Color indicator(128, 128, 128, 255);
  if (scene.state == "boot") {
    indicator = Color(80, 180, 255, 255);
  } else if (scene.state == "title") {
    indicator = Color(240, 180, 50, 255);
  } else if (scene.state == "gameplay") {
    indicator = Color(90, 230, 120, 255);
  } else if (scene.state == "pause") {
    indicator = Color(220, 80, 80, 255);
  }
  if (!draw(res.blend, kInvalidTexture, Rect{4.0f, h - 14.0f, 42.0f, 8.0f}, indicator, full)) {
    return false;
  }
  return renderer.endFrame(error);
}

}  // namespace

std::string hash_hex(std::uint64_t value) {
  static const char kDigits[] = "0123456789abcdef";
  std::string out(16, '0');
  for (int i = 15; i >= 0; --i) {
    out[static_cast<std::size_t>(i)] = kDigits[value & 0xFu];
    value >>= 4;
  }
  return out;
}

SliceResult run_vertical_slice(const SliceOptions& options) {
  SliceResult result;
  auto fail = [&result](std::string message) -> SliceResult {
    result.ok = false;
    result.error = std::move(message);
    return result;
  };

  try {
    if (options.pack_path.empty()) {
      return fail("pack_path is empty");
    }
    if (options.frames == 0) {
      return fail("frames must be > 0");
    }
    if (options.frames > kMaxFrames) {
      return fail("frames exceeds sanity cap of " + std::to_string(kMaxFrames));
    }
    if (options.width == 0 || options.height == 0) {
      return fail("render dimensions must be > 0");
    }
    if (options.width > render::kMaxRenderDimension || options.height > render::kMaxRenderDimension) {
      return fail("render dimensions exceed kMaxRenderDimension");
    }
    if (options.backend != render::BackendKind::Software &&
        options.backend != render::BackendKind::Null) {
      return fail("unsupported render backend: host vertical slice supports software and null");
    }
    if (!(options.boot_duration_seconds >= 0.0) || !std::isfinite(options.boot_duration_seconds)) {
      return fail("boot_duration_seconds must be finite and >= 0");
    }
    if (!std::isfinite(options.score_per_tick)) {
      return fail("score_per_tick must be finite");
    }

    std::string error;
    PlatformGuard platform_guard(&error);
    if (!platform_guard.ok()) {
      return fail("platform::initialize failed: " + error);
    }

    result.backend_name = render::to_string(options.backend);
    result.platform_name = platform::platformName();
    result.frames_requested = options.frames;
    result.pack_path = platform::normalizePath(options.pack_path);

    const std::string raw_output_dir =
        options.output_dir.empty() ? std::string("slice_output") : options.output_dir;
    const std::string output_dir = platform::normalizePath(raw_output_dir);
    if (output_dir.empty()) {
      return fail("output_dir is empty");
    }
    result.output_dir = output_dir;
    if (!platform::createDirectories(output_dir, &error)) {
      return fail("failed to create output_dir: " + error);
    }

    const std::string save_dir = options.save_dir.empty()
                                     ? platform::pathJoin(output_dir, "save")
                                     : platform::normalizePath(options.save_dir);
    const std::string cache_dir = options.cache_dir.empty()
                                      ? platform::pathJoin(output_dir, "cache")
                                      : platform::normalizePath(options.cache_dir);
    if (save_dir.empty() || cache_dir.empty()) {
      return fail("save_dir/cache_dir resolved to an empty path");
    }
    result.save_dir = save_dir;
    result.cache_dir = cache_dir;

    // d02: explicit directory resolution + creation through the platform layer.
    platform::AppPathOptions app_options;
    app_options.appName = options.app_name;
    app_options.saveOverride = save_dir;
    app_options.cacheOverride = cache_dir;
    const platform::AppPaths app_paths = platform::resolveAppPaths(app_options);
    if (platform::normalizePath(app_paths.saveDir) != platform::normalizePath(save_dir) ||
        platform::normalizePath(app_paths.cacheDir) != platform::normalizePath(cache_dir)) {
      return fail("platform::resolveAppPaths did not honor explicit save/cache overrides");
    }
    if (!platform::ensureAppDirectories(app_paths, &error)) {
      return fail("platform::ensureAppDirectories failed: " + error);
    }

    // d02: timer primitives drive the fixed simulation step (60 Hz). The
    // FrameTimer is also ticked per frame as a host pacing probe; its wall
    // clock result never feeds simulation state or artifact hashes.
    platform::FrameTimer frame_timer(60.0, 0.25);
    frame_timer.reset();
    const double fixed_fps = frame_timer.targetFps();
    const double fixed_dt = 1.0 / fixed_fps;
    const std::uint32_t fixed_fps_u = static_cast<std::uint32_t>(fixed_fps);
    if (fixed_fps_u == 0 || static_cast<double>(fixed_fps_u) != fixed_fps) {
      return fail("frame timer target fps must be a positive integer");
    }
    platform::Stopwatch wall_stopwatch;

    // d03: open the dgpack bundle and verify every entry (CRC-32/size).
    assets::AssetPack pack;
    const assets::Status open_status = assets::AssetPack::open_file(options.pack_path, pack);
    if (!open_status.ok()) {
      return fail(std::string("dgpack open failed: ") + assets::error_code_name(open_status.code) +
                  ": " + open_status.message);
    }
    result.pack_entries = pack.entries().size();

    std::uint64_t asset_hash = kFnvOffsetBasis;
    {
      std::vector<std::uint8_t> payload;
      for (const assets::AssetInfo& info : pack.entries()) {
        const assets::Status read_status = pack.read(info, payload);
        if (!read_status.ok()) {
          return fail("dgpack entry '" + info.path + "' failed verification: " +
                      read_status.message);
        }
        hashUpdate(asset_hash, info.path.data(), info.path.size());
        const std::uint8_t separator = 0u;
        hashUpdate(asset_hash, &separator, 1u);
        if (!payload.empty()) {
          hashUpdate(asset_hash, payload.data(), payload.size());
        }
      }
    }
    result.asset_hash = asset_hash;

    auto read_entry = [&](std::string_view path, std::vector<std::uint8_t>& out) -> bool {
      const assets::Status status = pack.read_path(path, out);
      if (!status.ok()) {
        error = "dgpack read_path '" + std::string(path) + "' failed: " +
                assets::error_code_name(status.code) + ": " + status.message;
        return false;
      }
      return true;
    };
    std::vector<std::uint8_t> checker_bytes;
    std::vector<std::uint8_t> audio_bytes;
    std::vector<std::uint8_t> video_bytes;
    std::vector<std::uint8_t> text_bytes;
    std::vector<std::uint8_t> config_bytes;
    if (!read_entry("textures/checker_rgba.bin", checker_bytes) ||
        !read_entry("audio/beep_pcm16.bin", audio_bytes) ||
        !read_entry("video/intro_rgb24.bin", video_bytes) ||
        !read_entry("text/ui_strings.txt", text_bytes) ||
        !read_entry("data/game_config.json", config_bytes)) {
      return fail(error);
    }
    if (text_bytes.empty() || config_bytes.empty()) {
      return fail("fixture text/config entries are unexpectedly empty");
    }
    const std::string text_str(reinterpret_cast<const char*>(text_bytes.data()), text_bytes.size());
    if (text_str.find("ui.title=Fixture Title") == std::string::npos) {
      return fail("text/ui_strings.txt is missing the expected synthetic title line");
    }
    const std::string config_str(reinterpret_cast<const char*>(config_bytes.data()),
                                 config_bytes.size());
    if (config_str.find("dgfix-config-v1") == std::string::npos) {
      return fail("data/game_config.json is missing the expected synthetic format marker");
    }

    CheckerTexture checker;
    BeepAudio beep;
    IntroVideo intro;
    if (!parseCheckerTexture(checker_bytes, checker, &error)) {
      return fail(error);
    }
    if (!parseBeepAudio(audio_bytes, beep, &error)) {
      return fail(error);
    }
    if (!parseIntroVideo(video_bytes, intro, &error)) {
      return fail(error);
    }

    // d09: load settings through the d02 save directory (fresh dir => defaults).
    const save::SavePaths save_paths{app_paths.saveDir};
    const std::string settings_path = save_paths.settings_path();
    result.settings_path = settings_path;
    save::SettingsStore settings_store(settings_path);
    const save::SettingsLoadOutcome initial_load = settings_store.load();
    result.initial_load_status = save::load_status_name(initial_load.status);
    save::Settings settings = initial_load.settings;
    save::sanitize_settings(settings);

    // d06: mixer configured from the loaded settings; offline WAV or null sink.
    audio::Mixer mixer(audio::kMixSampleRate, 64);
    applyAudioSettings(mixer, settings);
    std::shared_ptr<const audio::AudioClip> beep_clip;
    try {
      beep_clip = std::make_shared<audio::AudioClip>(beep.samples, beep.sample_rate,
                                                     static_cast<std::uint16_t>(1));
    } catch (const std::exception& ex) {
      return fail(std::string("AudioClip construction failed: ") + ex.what());
    }

    if (mixer.sampleRate() % fixed_fps_u != 0) {
      return fail("mixer sample rate is not an integer multiple of the fixed frame rate");
    }
    const std::uint64_t audio_frames_per_frame =
        static_cast<std::uint64_t>(mixer.sampleRate() / fixed_fps_u);

    const bool wav_sink = options.audio_sink == AudioSinkKind::Wav;
    std::string wav_path;
    std::unique_ptr<audio::WavFileBackend> wav_backend;
    std::vector<float> null_audio_scratch;
    if (wav_sink) {
      wav_path = platform::pathJoin(output_dir, "audio_mix.wav");
      result.wav_path = wav_path;
      audio::WavFileBackendConfig wav_config;
      wav_config.path = wav_path;
      wav_config.format = audio::SampleFormat::Int16;
      wav_config.spec = audio::AudioSpec{mixer.sampleRate(), audio::kMixChannels};
      wav_config.blockFrames = audio::kDefaultBlockFrames;
      wav_backend = std::make_unique<audio::WavFileBackend>(wav_config);
      if (!wav_backend->open(wav_config.spec, &sliceAudioRenderCallback, &mixer, &error)) {
        return fail("WAV backend open failed: " + error);
      }
      if (!wav_backend->start()) {
        return fail("WAV backend start failed");
      }
    } else {
      null_audio_scratch.assign(static_cast<std::size_t>(audio_frames_per_frame) * audio::kMixChannels,
                                0.0f);
    }

    // d04: renderer (software framebuffer or null command tracker).
    render::Renderer renderer;
    render::RendererConfig render_config;
    render_config.backend = options.backend;
    render_config.width = options.width;
    render_config.height = options.height;
    render_config.title = "Drunken Goddess Reflux - vertical slice";
    if (!renderer.initialize(render_config, &error)) {
      return fail("renderer initialize failed: " + error);
    }

    render::PipelineDesc opaque_desc;
    opaque_desc.topology = render::PrimitiveTopology::TriangleList;
    opaque_desc.blend = render::BlendMode::None;
    opaque_desc.filter = render::FilterMode::Nearest;
    opaque_desc.wrap = render::WrapMode::Clamp;
    const render::PipelineId opaque_pipe = renderer.createPipeline(opaque_desc, &error);
    if (opaque_pipe == render::kInvalidPipeline) {
      return fail("create opaque pipeline failed: " + error);
    }
    render::PipelineDesc blend_desc = opaque_desc;
    blend_desc.blend = render::BlendMode::Alpha;
    const render::PipelineId blend_pipe = renderer.createPipeline(blend_desc, &error);
    if (blend_pipe == render::kInvalidPipeline) {
      return fail("create blend pipeline failed: " + error);
    }
    render::PipelineDesc repeat_desc = blend_desc;
    repeat_desc.wrap = render::WrapMode::Repeat;
    const render::PipelineId repeat_pipe = renderer.createPipeline(repeat_desc, &error);
    if (repeat_pipe == render::kInvalidPipeline) {
      return fail("create repeat pipeline failed: " + error);
    }

    render::TextureDesc checker_desc;
    checker_desc.width = checker.width;
    checker_desc.height = checker.height;
    checker_desc.format = render::TextureFormat::RGBA8;
    checker_desc.pixels = checker.rgba.data();
    checker_desc.pixels_size = checker.rgba.size();
    const render::TextureId checker_tex = renderer.createTexture(checker_desc, &error);
    if (checker_tex == render::kInvalidTexture) {
      return fail("create checker texture failed: " + error);
    }

    render::TextureDesc video_desc;
    video_desc.width = intro.width;
    video_desc.height = intro.height;
    video_desc.format = render::TextureFormat::RGBA8;
    const render::TextureId video_tex = renderer.createTexture(video_desc, &error);
    if (video_tex == render::kInvalidTexture) {
      return fail("create video texture failed: " + error);
    }

    // d11: materialize the dgpack synthetic frame sequence as a DGFV container
    // in the d02 cache dir, then play it through VideoPlayer.
    const std::string dgfv_path = platform::pathJoin(app_paths.cacheDir, "intro_rgb24.dgfv");
    if (!video::writeDgfvFile(dgfv_path, intro.width, intro.height, kVideoFpsNumerator,
                              kVideoFpsDenominator, intro.rgba_frames, &error)) {
      return fail("writeDgfvFile failed: " + error);
    }
    result.dgfv_path = dgfv_path;
    std::unique_ptr<video::VideoSource> video_source = video::openDgfvFileSource(dgfv_path, &error);
    if (!video_source) {
      return fail("openDgfvFileSource failed: " +
                  (error.empty() ? std::string("source is null") : error));
    }
    video::MemoryFrameUploader frame_uploader;
    video::VideoPlayer video_player;
    video::PlaybackOptions play_options;
    play_options.loopCount = -1;
    play_options.playbackRate = 1.0;
    play_options.autoplay = true;
    if (!video_player.open(std::move(video_source), dgfv_path, play_options, &frame_uploader,
                           nullptr, &error)) {
      return fail("VideoPlayer open failed: " + error);
    }
    if (video_player.info().width != intro.width || video_player.info().height != intro.height ||
        video_player.info().frameCount != intro.rgba_frames.size()) {
      return fail("VideoPlayer geometry does not match the decoded dgpack video entry");
    }
    result.video_opened = true;

    // d08: deterministic state machine + placeholder boot/title/gameplay/pause.
    core::StateMachineConfig machine_config;
    machine_config.max_depth = 16;
    core::StateMachine machine(machine_config);
    machine.set_render_backend(&renderer);
    auto placeholder_ctx = std::make_shared<core::placeholder::PlaceholderContext>();
    placeholder_ctx->config.boot_duration_seconds = options.boot_duration_seconds;
    placeholder_ctx->config.score_per_tick = options.score_per_tick;
    core::placeholder::install_placeholder_boot(machine, placeholder_ctx);

    core::LoopConfig loop_config;
    loop_config.mode = core::StepMode::Fixed;
    loop_config.fixed_dt = fixed_dt;
    loop_config.max_fixed_steps_per_frame = 8;
    loop_config.max_frame_dt = 0.25;
    loop_config.stop_on_empty_stack = true;
    core::GameLoop loop(machine, loop_config);

    // d07: scripted input device -> InputManager -> d08 menu events.
    std::vector<input::RawInputFrame> scripted_frames(static_cast<std::size_t>(options.frames));
    auto add_key_at = [&](std::uint64_t tick, input::Key key) {
      if (tick == 0 || tick > options.frames) {
        return;
      }
      scripted_frames[static_cast<std::size_t>(tick - 1u)].keyboard.set(key);
    };
    add_key_at(options.confirm_tick, input::Key::Enter);
    add_key_at(options.pause_tick, input::Key::Escape);
    add_key_at(options.resume_tick, input::Key::Enter);
    add_key_at(options.cancel_tick, input::Key::Backspace);
    input::ScriptedInputBackend input_backend(scripted_frames);
    input::InputManager input_manager;

    // Per-run accumulators.
    std::string trace_text;
    trace_text.reserve(static_cast<std::size_t>(options.frames) * 160u);
    std::uint64_t trace_hash = kFnvOffsetBasis;
    std::uint64_t video_sequence_hash = kFnvOffsetBasis;
    std::uint64_t events_pushed = 0;
    bool settings_mutated = false;
    bool audio_trigger_failed = false;

    auto trigger_beep = [&](audio::BusId bus, float volume, float pan) {
      audio::VoiceParams params;
      params.bus = bus;
      params.volume = volume;
      params.pan = pan;
      params.loop = false;
      const audio::VoiceHandle handle = mixer.addOneShot(beep_clip, params);
      if (handle == audio::kInvalidVoiceHandle) {
        audio_trigger_failed = true;
      }
    };

    // Reacts to lifecycle trace entries emitted by the d08 placeholder states:
    // transition SFX/UI one-shots and a live d09 settings mutation on first
    // gameplay entry (applied to the mixer buses immediately).
    auto process_state_trace = [&](std::size_t begin, std::size_t end) {
      for (std::size_t i = begin; i < end; ++i) {
        const core::placeholder::StateTraceEntry& entry = placeholder_ctx->trace[i];
        if (entry.action == "enter" && entry.state == "boot") {
          trigger_beep(audio::BusId::SFX, 0.6f, -0.5f);
        } else if (entry.action == "enter" && entry.state == "title") {
          trigger_beep(audio::BusId::UI, 0.8f, 0.5f);
        } else if (entry.action == "enter" && entry.state == "gameplay") {
          if (!settings_mutated) {
            settings_mutated = true;
            settings.audio.master_volume = 0.9;
            settings.audio.se_volume = 0.65;
            settings.display.ui_scale = 1.25;
            settings.language.subtitles = false;
            save::sanitize_settings(settings);
            applyAudioSettings(mixer, settings);
          }
          trigger_beep(audio::BusId::SFX, 1.0f, 0.0f);
        } else if (entry.action == "resume" && entry.state == "gameplay") {
          trigger_beep(audio::BusId::SFX, 0.8f, 0.25f);
        } else if (entry.action == "enter" && entry.state == "pause") {
          trigger_beep(audio::BusId::UI, 0.7f, 0.0f);
        }
      }
    };

    SceneResources scene_resources;
    scene_resources.opaque = opaque_pipe;
    scene_resources.blend = blend_pipe;
    scene_resources.repeat = repeat_pipe;
    scene_resources.checker = checker_tex;
    scene_resources.video = video_tex;
    scene_resources.width = options.width;
    scene_resources.height = options.height;

    const std::array<input::LogicalAction, 3> actions = {
        input::LogicalAction::Confirm, input::LogicalAction::Cancel,
        input::LogicalAction::Menu};
    const std::array<core::EventType, 3> action_events = {
        core::event_type::kMenuConfirm, core::event_type::kMenuCancel,
        core::event_type::kMenuPause};

    while (result.frames_run < options.frames) {
      if (loop.should_stop()) {
        break;
      }
      // 1) d07 input poll -> logical actions -> d08 event queue.
      const bool polled = input_manager.update_from(input_backend);
      if (polled) {
        result.input_frames_consumed += 1;
      }
      for (std::size_t i = 0; i < actions.size(); ++i) {
        if (input_manager.action_just_pressed(actions[i])) {
          if (!machine.events().push(action_events[i])) {
            return fail("StateMachine EventQueue rejected an input event");
          }
          ++events_pushed;
        }
      }

      // 2) One fixed d08 tick (GameLoop step + placeholder state render hook).
      const std::size_t trace_before = placeholder_ctx->trace.size();
      const std::uint64_t dispatched_before = machine.stats().events_dispatched;
      const std::uint64_t ran = loop.run_fixed_ticks(1);
      if (ran != 1) {
        break;
      }
      result.frames_run += 1;
      result.ticks = machine.tick_index();
      result.events_dispatched += machine.stats().events_dispatched - dispatched_before;

      // 3) React to lifecycle trace entries (d09 mutation + d06 triggers).
      process_state_trace(trace_before, placeholder_ctx->trace.size());
      if (audio_trigger_failed) {
        return fail("Mixer rejected a voice (addOneShot returned an invalid handle)");
      }

      // 4) d11 video sequencer step + upload into the d04 video texture.
      const video::UpdateResult update = video_player.update(fixed_dt);
      if (update.uploadFailed) {
        return fail("video player update failed: " + video_player.lastError());
      }
      if (update.framePresented) {
        if (!frame_uploader.hasFrame()) {
          return fail("video uploader reported no frame after presentation");
        }
        if (!renderer.updateTexture(video_tex, frame_uploader.rgba().data(),
                                    frame_uploader.rgba().size(), &error)) {
          return fail("renderer.updateTexture(video) failed: " + error);
        }
        std::uint8_t meta[4];
        meta[0] = static_cast<std::uint8_t>(update.frameIndex & 0xFFu);
        meta[1] = static_cast<std::uint8_t>((update.frameIndex >> 8) & 0xFFu);
        meta[2] = static_cast<std::uint8_t>((update.frameIndex >> 16) & 0xFFu);
        meta[3] = static_cast<std::uint8_t>((update.frameIndex >> 24) & 0xFFu);
        hashUpdate(video_sequence_hash, meta, 4u);
        hashUpdate(video_sequence_hash, frame_uploader.rgba().data(), frame_uploader.rgba().size());
      }

      // 5) d06 audio: pull one frame of mixer output into the WAV/null sink.
      if (wav_sink) {
        if (!wav_backend->renderOffline(audio_frames_per_frame, &error)) {
          return fail("WAV renderOffline failed: " + error);
        }
      } else {
        mixer.renderFloat(null_audio_scratch.data(),
                          static_cast<std::size_t>(audio_frames_per_frame));
      }

      // 6) Deterministic frame trace line (one line per simulated frame).
      const std::string_view top_name = machine.top_name();
      std::string stack_joined;
      for (const std::string& name : machine.stack_names()) {
        if (!stack_joined.empty()) {
          stack_joined += ",";
        }
        stack_joined += name;
      }
      const std::string line =
          "tick=" + std::to_string(result.ticks) + " state=" + std::string(top_name) +
          " stack=" + stack_joined + " events=" + std::to_string(result.events_dispatched) +
          " trace=" + formatFixed2(machine.elapsed()) +
          " score=" + formatFixed2(placeholder_ctx->placeholder_score) +
          " video_frame=" +
          std::to_string(frame_uploader.hasFrame() ? frame_uploader.lastFrameIndex() : 0u) +
          " video_uploads=" + std::to_string(frame_uploader.uploadCount()) +
          " voices=" + std::to_string(mixer.stats().voicesStarted) +
          " master=" + formatFixed2(settings.audio.master_volume) +
          " se=" + formatFixed2(settings.audio.se_volume) + "\n";
      trace_text += line;
      hashUpdate(trace_hash, line.data(), line.size());

      // 7) d04 render the deterministic frame.
      SceneState scene;
      scene.state = top_name;
      scene.tick = result.ticks;
      scene.elapsed = machine.elapsed();
      scene.score = placeholder_ctx->placeholder_score;
      scene.boot_duration = options.boot_duration_seconds;
      scene.ui_scale = settings.display.ui_scale;
      scene.video_ready = frame_uploader.hasFrame();
      if (!renderScene(renderer, scene_resources, scene, &error)) {
        return fail("renderScene failed: " + error);
      }
      frame_timer.tick();
    }

    // Snapshot final d08 state.
    result.final_stack_depth = machine.depth();
    result.final_stack.clear();
    for (const std::string& name : machine.stack_names()) {
      if (!result.final_stack.empty()) {
        result.final_stack += ",";
      }
      result.final_stack += name;
    }
    result.stack_empty = machine.empty();
    result.quit_requested = machine.quit_requested();
    result.gameplay_ticks = placeholder_ctx->gameplay_ticks;
    result.placeholder_score = placeholder_ctx->placeholder_score;
    result.simulated_time = machine.elapsed();
    result.transitions_applied = machine.stats().transitions_applied;
    result.frame_timer_frames = frame_timer.frameCount();
    if (result.events_dispatched != events_pushed) {
      return fail("dispatched event count does not match pushed input events");
    }

    // Finalize d06 audio and validate the WAV by decoding it back.
    if (wav_sink) {
      wav_backend->stop();
      const audio::AudioBackendStatus wav_status = wav_backend->status();
      wav_backend->close();
      if (wav_status.errors != 0) {
        return fail("WAV backend reported " + std::to_string(wav_status.errors) + " error(s)");
      }
      audio::WavData wav_data;
      if (!audio::readWavFile(wav_path, wav_data, &error)) {
        return fail("readWavFile failed: " + error);
      }
      const std::uint64_t expected_frames = result.frames_run * audio_frames_per_frame;
      if (wav_data.sampleRate != mixer.sampleRate() ||
          wav_data.channels != audio::kMixChannels) {
        return fail("decoded WAV format does not match the mixer output spec");
      }
      if (wav_data.sourceFormat != audio::SampleFormat::Int16) {
        return fail("decoded WAV source format is not Int16");
      }
      if (wav_data.frameCount != expected_frames) {
        return fail("decoded WAV frame count mismatch: got " +
                    std::to_string(wav_data.frameCount) + ", expected " +
                    std::to_string(expected_frames));
      }
      std::uint64_t nonzero_samples = 0;
      for (float sample : wav_data.samples) {
        if (sample != 0.0f) {
          ++nonzero_samples;
        }
      }
      if (nonzero_samples == 0) {
        return fail("mixed WAV contains only silence");
      }
      std::vector<std::uint8_t> wav_bytes;
      if (!readBinaryFile(wav_path, wav_bytes, &error)) {
        return fail(error);
      }
      result.wav_frames = wav_data.frameCount;
      result.wav_nonzero_samples = nonzero_samples;
      result.wav_bytes = wav_bytes.size();
      result.wav_hash = hashBytes(wav_bytes.data(), wav_bytes.size());
    }
    const audio::MixerStats mixer_stats = mixer.stats();
    result.mixer_voices_started = mixer_stats.voicesStarted;
    result.mixer_voices_finished = mixer_stats.voicesFinished;
    result.mixer_peak_active_voices = mixer_stats.peakActiveVoices;
    result.mixer_frames_rendered = mixer_stats.framesRendered;
    if (result.mixer_frames_rendered != result.frames_run * audio_frames_per_frame) {
      return fail("mixer rendered frame count does not match the simulated frames");
    }

    // Finalize d09 settings: save, reload through a fresh store, hash file.
    const save::Result<void> saved = settings_store.save(settings);
    if (!saved.ok()) {
      return fail("settings save failed: " + saved.error().message);
    }
    result.settings_saved = true;
    save::SettingsStore reload_store(settings_path);
    const save::SettingsLoadOutcome reloaded = reload_store.load();
    result.final_load_status = save::load_status_name(reloaded.status);
    result.settings_roundtrip_equal =
        (reloaded.status == save::LoadStatus::Loaded && reloaded.settings == settings);
    std::vector<std::uint8_t> settings_bytes;
    if (!readBinaryFile(settings_path, settings_bytes, &error)) {
      return fail(error);
    }
    result.settings_file_bytes = settings_bytes.size();
    result.settings_file_hash = hashBytes(settings_bytes.data(), settings_bytes.size());
    if (!result.settings_roundtrip_equal) {
      return fail("settings round-trip mismatch after save (reload status " +
                  result.final_load_status + ")");
    }

    // Finalize d11 state before closing the player.
    result.video_opened = video_player.isOpen();
    result.video_uploads = frame_uploader.uploadCount();
    result.video_last_frame = frame_uploader.hasFrame() ? frame_uploader.lastFrameIndex() : 0u;
    result.video_sequence_hash = video_sequence_hash;
    video_player.close();

    // Finalize d04: render stats, framebuffer capture, PPM screenshot + hash.
    const render::RenderStats render_stats = renderer.stats();
    result.render_draw_calls = render_stats.draw_calls;
    result.render_triangles = render_stats.triangles;
    result.render_fragments = render_stats.fragments;
    if (renderer.capabilities().supports_capture) {
      std::vector<std::uint8_t> rgba;
      if (!renderer.captureFrame(rgba, &error)) {
        return fail("renderer.captureFrame failed: " + error);
      }
      const std::size_t expected_rgba =
          static_cast<std::size_t>(options.width) * options.height * 4u;
      if (rgba.size() != expected_rgba) {
        return fail("captured framebuffer size mismatch");
      }
      result.rgba_bytes = rgba.size();
      result.rgba_hash = hashBytes(rgba.data(), rgba.size());
      const std::string ppm_path = platform::pathJoin(output_dir, "frame_final.ppm");
      if (!renderer.saveScreenshot(ppm_path, render::ImageFormat::Ppm, &error)) {
        return fail("renderer.saveScreenshot failed: " + error);
      }
      std::vector<std::uint8_t> ppm_bytes;
      if (!readBinaryFile(ppm_path, ppm_bytes, &error)) {
        return fail(error);
      }
      const std::vector<std::uint8_t> expected_ppm =
          render::encode_ppm(rgba.data(), options.width, options.height);
      if (ppm_bytes != expected_ppm) {
        return fail("PPM screenshot does not match the captured RGBA framebuffer");
      }
      result.ppm_path = ppm_path;
      result.ppm_bytes = ppm_bytes.size();
      result.ppm_hash = hashBytes(ppm_bytes.data(), ppm_bytes.size());
    }

    // Persist the frame trace + placeholder lifecycle trace.
    const std::string trace_path = platform::pathJoin(output_dir, "trace.txt");
    if (!writeTextFile(trace_path, trace_text, &error)) {
      return fail(error);
    }
    result.trace_path = trace_path;
    result.trace_bytes = trace_text.size();
    result.trace_lines = result.frames_run;
    result.trace_hash = trace_hash;

    std::string state_trace_text;
    for (const core::placeholder::StateTraceEntry& entry : placeholder_ctx->trace) {
      state_trace_text += "tick=" + std::to_string(entry.tick) + " action=" + entry.action +
                          " state=" + entry.state + "\n";
    }
    const std::string state_trace_path = platform::pathJoin(output_dir, "state_trace.txt");
    if (!writeTextFile(state_trace_path, state_trace_text, &error)) {
      return fail(error);
    }
    result.state_trace_path = state_trace_path;
    result.state_trace_entries = placeholder_ctx->trace.size();
    result.state_trace_hash = hashBytes(state_trace_text.data(), state_trace_text.size());

    result.wall_ms = static_cast<std::uint64_t>(wall_stopwatch.elapsedMilliseconds());
    result.ok = true;
    return result;
  } catch (const std::exception& ex) {
    return fail(std::string("unhandled exception: ") + ex.what());
  } catch (...) {
    return fail("unhandled non-standard exception");
  }
}

}  // namespace dg::slice
