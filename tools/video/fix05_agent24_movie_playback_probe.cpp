// fix05 helper probe (agent-24): end-to-end original-vs-port movie playback
// parity through the real port runtime on the host.
//
// Modes:
//   play   Drives every listed movie through runtime::VideoService with the
//          Ps4Decode backend + ps4_open264 hook (createPs4OpenH264DecodeHook)
//          and a deterministic update(1/fps) loop. The recording uploader
//          hashes every uploaded frame (SHA-256 via Windows CNG BCrypt) and
//          verifies geometry / presentation order. Output format is either
//          the production default Rgba8 or Yuv420p (decoder plane parity).
//   audio  Drives every listed movie's audio track through the production
//          chain Mp4Demuxer -> Mp4MovieAudioPcmSource (FDK-AAC) ->
//          MovieAudioGrainFeeder -> Ps4AudioOutClock (256-frame grains) and
//          hashes the emitted PCM. Non-silent tracks are written as raw
//          s16le for sample-level comparison against FFmpeg.
//   dump-frame  Decodes one frame through the OpenH264 hook and writes the
//          raw bytes (RGBA8 or tight YUV420p) for PSNR diagnostics.
//
// Usage:
//   fix05_agent24_movie_playback_probe play  --list movies.tsv --app0 DIR
//       --manifest prepared_movies_manifest.json --format rgba|yuv420p
//       [--movies 0,1,2] [--out result.json]
//   fix05_agent24_movie_playback_probe audio --list movies.tsv
//       --originals DIR [--pcm-dir DIR] [--movies ...] [--out result.json]
//   fix05_agent24_movie_playback_probe dump-frame --list movies.tsv
//       --originals DIR --index N --frame F --format rgba|yuv420p --out FILE
//
// Build (host MinGW, after an owner host build with OpenH264+AAC enabled):
//   g++ -std=c++20 -O2 -DDG_PLATFORM_WINDOWS=1 -DDG_PLATFORM_LINUX=0
//       -DDG_PLATFORM_PS4=0 -I <owner>/src <this.cpp>
//       <build>/lib/libdg_video_runtime.a <build>/lib/libdg_avsync.a
//       <build>/lib/libdg_video.a <build>/lib/libdg_render.a
//       <build>/lib/libdg_text.a <build>/lib/libdg_audio.a
//       <build>/lib/libdg_platform.a <build>/lib/libdg_core_state.a
//       <build>/lib/libdg_video.a <openh264>/libdg_openh264.a
//       <aac>/libdg_aac.a -lwinmm -luser32 -lbcrypt -o probe.exe
#include <windows.h>
#include <bcrypt.h>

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
#include <memory>
#include <sstream>
#include <string>
#include <vector>

#include "runtime/video_service.h"
#include "video/movie_audio_output.h"
#include "video/mp4_demuxer.h"
#include "video/mp4_movie_audio_source.h"
#include "video/ps4_openh264_hook.h"

namespace {

// ---------------------------------------------------------------------------
// SHA-256 (Windows CNG BCrypt)
// ---------------------------------------------------------------------------
class Sha256 {
 public:
  Sha256() {
    if (BCryptOpenAlgorithmProvider(&alg_, BCRYPT_SHA256_ALGORITHM, nullptr,
                                   0) != 0) {
      alg_ = nullptr;
    }
  }
  ~Sha256() {
    if (alg_ != nullptr) BCryptCloseAlgorithmProvider(alg_, 0);
  }
  bool ok() const noexcept { return alg_ != nullptr; }
  std::string hex(const void* data, size_t size) {
    BCRYPT_HASH_HANDLE h = nullptr;
    if (BCryptCreateHash(alg_, &h, nullptr, 0, nullptr, 0, 0) != 0) return {};
    if (size > 0) {
      BCryptHashData(h, static_cast<PUCHAR>(const_cast<void*>(data)),
                     static_cast<ULONG>(size), 0);
    }
    unsigned char digest[32];
    const bool finished = BCryptFinishHash(h, digest, 32, 0) == 0;
    BCryptDestroyHash(h);
    if (!finished) return {};
    return toHex(digest, 32);
  }
  std::string hexChunks(
      const std::vector<std::pair<const uint8_t*, size_t>>& chunks) {
    BCRYPT_HASH_HANDLE h = nullptr;
    if (BCryptCreateHash(alg_, &h, nullptr, 0, nullptr, 0, 0) != 0) return {};
    for (const auto& c : chunks) {
      if (c.second == 0) continue;
      BCryptHashData(h, static_cast<PUCHAR>(const_cast<uint8_t*>(c.first)),
                     static_cast<ULONG>(c.second), 0);
    }
    unsigned char digest[32];
    const bool finished = BCryptFinishHash(h, digest, 32, 0) == 0;
    BCryptDestroyHash(h);
    if (!finished) return {};
    return toHex(digest, 32);
  }
  std::string hexRows(const uint8_t* data, uint32_t rows, uint32_t stride,
                      uint32_t rowBytes) {
    std::vector<std::pair<const uint8_t*, size_t>> chunks;
    if (stride == rowBytes) {
      chunks.emplace_back(data, static_cast<size_t>(rows) * rowBytes);
      return hexChunks(chunks);
    }
    chunks.reserve(rows);
    for (uint32_t y = 0; y < rows; ++y) {
      chunks.emplace_back(data + static_cast<size_t>(y) * stride, rowBytes);
    }
    return hexChunks(chunks);
  }

 private:
  static std::string toHex(const unsigned char* digest, size_t n) {
    static const char kHex[] = "0123456789abcdef";
    std::string out;
    out.reserve(n * 2);
    for (size_t i = 0; i < n; ++i) {
      out.push_back(kHex[digest[i] >> 4]);
      out.push_back(kHex[digest[i] & 0xF]);
    }
    return out;
  }
  BCRYPT_ALG_HANDLE alg_ = nullptr;
};

std::string jsonEscape(const std::string& s) {
  std::string out;
  out.reserve(s.size() + 8);
  for (unsigned char c : s) {
    switch (c) {
      case '"': out += "\\\""; break;
      case '\\': out += "\\\\"; break;
      case '\n': out += "\\n"; break;
      case '\r': out += "\\r"; break;
      case '\t': out += "\\t"; break;
      default:
        if (c < 0x20) {
          char buf[8];
          std::snprintf(buf, sizeof(buf), "\\u%04x", c);
          out += buf;
        } else {
          out.push_back(static_cast<char>(c));
        }
    }
  }
  return out;
}

std::string fmtDouble(double v) {
  if (!std::isfinite(v)) return "null";
  std::ostringstream os;
  os << std::setprecision(12) << v;
  return os.str();
}

std::string fmtU64(uint64_t v) { return std::to_string(v); }

// ---------------------------------------------------------------------------
// movies.tsv: index<TAB>filename<TAB>source_relpath<TAB>has_audio_manifest
// ---------------------------------------------------------------------------
struct MovieRow {
  uint32_t index = 0;
  std::string filename;
  std::string sourceRelpath;
  bool manifestHasAudio = false;
};

bool loadList(const std::string& path, std::vector<MovieRow>* rows,
              std::string* error) {
  std::ifstream in(path);
  if (!in) {
    *error = "cannot open list: " + path;
    return false;
  }
  std::string line;
  while (std::getline(in, line)) {
    if (line.empty() || line[0] == '#') continue;
    if (!line.empty() && line.back() == '\r') line.pop_back();
    std::vector<std::string> cols;
    std::stringstream ss(line);
    std::string col;
    while (std::getline(ss, col, '\t')) cols.push_back(col);
    if (cols.size() < 4) {
      *error = "malformed list line: " + line;
      return false;
    }
    MovieRow r;
    r.index = static_cast<uint32_t>(std::stoul(cols[0]));
    r.filename = cols[1];
    r.sourceRelpath = cols[2];
    r.manifestHasAudio = cols[3] == "1";
    rows->push_back(r);
  }
  return !rows->empty();
}

std::vector<uint32_t> selectMovies(const std::string& spec,
                                   const std::vector<MovieRow>& rows) {
  std::vector<uint32_t> out;
  if (spec.empty() || spec == "all") {
    for (const auto& r : rows) out.push_back(r.index);
    return out;
  }
  std::stringstream ss(spec);
  std::string item;
  while (std::getline(ss, item, ',')) {
    if (item.empty()) continue;
    out.push_back(static_cast<uint32_t>(std::stoul(item)));
  }
  return out;
}

const MovieRow* findRow(const std::vector<MovieRow>& rows, uint32_t index) {
  for (const auto& r : rows) {
    if (r.index == index) return &r;
  }
  return nullptr;
}

// ---------------------------------------------------------------------------
// Recording frame uploader (production VideoService path)
// ---------------------------------------------------------------------------
class RecordingUploader final : public dg::video::VideoFrameUploader {
 public:
  void reset() {
    uploads = 0;
    frameIndices.clear();
    hashes.clear();
    sequenceOk = true;
    formatOk = true;
    errorCount = 0;
    firstError.clear();
    width = 0;
    height = 0;
    format = dg::video::PixelFormat::Rgba8;
    closedCalls = 0;
    hasFrame = false;
    lastFrameIndex = 0;
  }

  bool upload(const dg::video::VideoFrameView& v, std::string* error) override {
    const bool first = uploads == 0;
    if (first) {
      width = v.width;
      height = v.height;
      format = v.format;
      lastFrameIndex = v.frameIndex;
    } else {
      if (v.width != width || v.height != height || v.format != format) {
        formatOk = false;
        ++errorCount;
        if (firstError.empty()) firstError = "geometry/format changed mid-stream";
      }
      if (v.frameIndex != lastFrameIndex + 1u) {
        sequenceOk = false;
        if (firstError.empty()) {
          firstError = "frame index sequence gap: " + std::to_string(lastFrameIndex) +
                       " -> " + std::to_string(v.frameIndex);
        }
      }
      lastFrameIndex = v.frameIndex;
    }
    if (first && v.frameIndex != 0u) {
      sequenceOk = false;
      if (firstError.empty()) firstError = "first uploaded frame index != 0";
    }
    const uint32_t rowBytes = (v.format == dg::video::PixelFormat::Rgba8)
                                  ? width * 4u
                                  : width;
    if (v.stride < rowBytes) {
      ++errorCount;
      if (firstError.empty()) firstError = "stride smaller than row bytes";
      return false;
    }
    std::string hash;
    if (v.format == dg::video::PixelFormat::Rgba8) {
      if (v.data == nullptr || v.sizeBytes < static_cast<size_t>(v.stride) * height) {
        ++errorCount;
        if (firstError.empty()) firstError = "rgba plane too small";
        return false;
      }
      hash = sha_.hexRows(v.data, height, v.stride, rowBytes);
    } else if (v.format == dg::video::PixelFormat::Yuv420p) {
      const uint32_t cw = width / 2u;
      const uint32_t ch = height / 2u;
      if (v.data == nullptr || v.data2 == nullptr || v.data3 == nullptr ||
          v.sizeBytes < static_cast<size_t>(v.stride) * height ||
          v.sizeBytes2 < static_cast<size_t>(v.stride2) * ch ||
          v.sizeBytes3 < static_cast<size_t>(v.stride3) * ch) {
        ++errorCount;
        if (firstError.empty()) firstError = "yuv planes too small";
        return false;
      }
      std::vector<std::pair<const uint8_t*, size_t>> chunks;
      if (v.stride == width) {
        chunks.emplace_back(v.data, static_cast<size_t>(width) * height);
      } else {
        for (uint32_t y = 0; y < height; ++y) {
          chunks.emplace_back(v.data + static_cast<size_t>(y) * v.stride, width);
        }
      }
      if (v.stride2 == cw) {
        chunks.emplace_back(v.data2, static_cast<size_t>(cw) * ch);
      } else {
        for (uint32_t y = 0; y < ch; ++y) {
          chunks.emplace_back(v.data2 + static_cast<size_t>(y) * v.stride2, cw);
        }
      }
      if (v.stride3 == cw) {
        chunks.emplace_back(v.data3, static_cast<size_t>(cw) * ch);
      } else {
        for (uint32_t y = 0; y < ch; ++y) {
          chunks.emplace_back(v.data3 + static_cast<size_t>(y) * v.stride3, cw);
        }
      }
      hash = sha_.hexChunks(chunks);
    } else {
      ++errorCount;
      if (firstError.empty()) firstError = "unsupported pixel format";
      return false;
    }
    if (hash.empty()) {
      ++errorCount;
      if (firstError.empty()) firstError = "sha256 failure";
      return false;
    }
    frameIndices.push_back(v.frameIndex);
    hashes.push_back(std::move(hash));
    hasFrame = true;
    lastFrameIndex = v.frameIndex;
    ++uploads;
    (void)error;
    return true;
  }

  void onVideoClosed() override { ++closedCalls; }

  uint64_t uploads = 0;
  bool hasFrame = false;
  std::vector<uint32_t> frameIndices;
  std::vector<std::string> hashes;
  bool sequenceOk = true;
  bool formatOk = true;
  uint64_t errorCount = 0;
  std::string firstError;
  uint32_t width = 0;
  uint32_t height = 0;
  dg::video::PixelFormat format = dg::video::PixelFormat::Rgba8;
  uint64_t closedCalls = 0;
  uint32_t lastFrameIndex = 0;

 private:
  Sha256 sha_;
};

std::string formatName(dg::video::PixelFormat f) {
  switch (f) {
    case dg::video::PixelFormat::Rgba8: return "rgba8";
    case dg::video::PixelFormat::Yuv420p: return "yuv420p";
    case dg::video::PixelFormat::Nv12: return "nv12";
  }
  return "unknown";
}

// ---------------------------------------------------------------------------
// play mode
// ---------------------------------------------------------------------------
int runPlay(const std::string& listPath, const std::string& app0,
            const std::string& manifestPath, const std::string& format,
            const std::string& moviesSpec, const std::string& outPath) {
  std::vector<MovieRow> rows;
  std::string error;
  if (!loadList(listPath, &rows, &error)) {
    std::cerr << error << "\n";
    return 2;
  }
  const std::vector<uint32_t> selected = selectMovies(moviesSpec, rows);
  const bool yuv = format == "yuv420p";
  if (!yuv && format != "rgba") {
    std::cerr << "unsupported --format (rgba|yuv420p)\n";
    return 2;
  }

  RecordingUploader uploader;
  dg::runtime::VideoServiceConfig cfg;
  cfg.paths.app0Root = app0;
  cfg.backend = dg::runtime::VideoBackendKind::Ps4Decode;
  cfg.ps4Decoder.outputFormat =
      yuv ? dg::video::PixelFormat::Yuv420p : dg::video::PixelFormat::Rgba8;
  cfg.ps4HookFactory = []() {
    return dg::video::createPs4OpenH264DecodeHook();
  };
  cfg.audioSync = dg::runtime::AudioSyncMode::None;
  cfg.uploader = &uploader;

  dg::runtime::VideoService service(cfg);
  std::string manifestError;
  if (!service.loadManifest(manifestPath, nullptr, &manifestError)) {
    std::cerr << "manifest load failed: " << manifestError << "\n";
    return 3;
  }

  std::ostringstream json;
  json << "{\n  \"schema\": \"fix05.agent24.movie_playback_probe.v1\",\n";
  json << "  \"mode\": \"play\",\n  \"format\": \"" << format << "\",\n";
  json << "  \"hook_compiled\": "
       << (dg::video::ps4OpenH264HookCompiled() ? "true" : "false") << ",\n";
  json << "  \"movies\": {\n";
  bool firstMovie = true;
  uint64_t totalUploads = 0;
  uint64_t totalFramesExpected = 0;
  size_t okMovies = 0;
  size_t failedMovies = 0;

  for (uint32_t index : selected) {
    const MovieRow* row = findRow(rows, index);
    if (row == nullptr) continue;
    uploader.reset();
    std::string preloadError;
    const dg::runtime::VideoServiceStats before = service.stats();
    const bool preloaded = service.preload(std::to_string(index), &preloadError);
    const dg::video::VideoInfo info =
        preloaded ? service.videoInfo() : dg::video::VideoInfo{};
    const double duration = preloaded ? service.durationSeconds() : 0.0;
    const bool hasAudio = preloaded ? service.hasAudioTrack() : false;
    bool playOk = false;
    bool ended = false;
    uint64_t updates = 0;
    uint64_t decodeFailures = 0;
    uint64_t uploadFailures = 0;
    std::string playError;
    if (preloaded) {
      playOk = service.play(0.0);
      if (!playOk) playError = service.lastError();
      if (playOk && info.fps > 0.0 && info.frameCount > 0) {
        const double dt = 1.0 / info.fps;
        const uint32_t guard = info.frameCount + 32u;
        for (uint32_t k = 0; k < guard; ++k) {
          const dg::runtime::VideoServiceUpdateResult r = service.update(dt);
          ++updates;
          if (r.player.uploadFailed) {
            ++uploadFailures;
            if (playError.empty()) playError = service.player().lastError();
          }
          if (r.ended || r.state == dg::runtime::VideoServiceState::Ended) {
            ended = true;
            break;
          }
        }
      }
    }
    const dg::runtime::VideoServiceStats after = service.stats();
    const dg::video::PlaybackStats ps = service.player().stats();
    const bool ok = preloaded && playOk && ended && uploader.errorCount == 0 &&
                    uploader.sequenceOk && uploader.formatOk &&
                    uploader.uploads == info.frameCount &&
                    ps.decodeFailures == 0 && ps.uploadFailures == 0;
    if (ok) {
      ++okMovies;
    } else {
      ++failedMovies;
    }
    totalUploads += uploader.uploads;
    totalFramesExpected += info.frameCount;

    if (!firstMovie) json << ",\n";
    firstMovie = false;
    json << "    \"" << index << "\": {\n";
    json << "      \"filename\": \"" << jsonEscape(row->filename) << "\",\n";
    json << "      \"ok\": " << (ok ? "true" : "false") << ",\n";
    json << "      \"preloaded\": " << (preloaded ? "true" : "false") << ",\n";
    json << "      \"preload_error\": \"" << jsonEscape(preloadError) << "\",\n";
    json << "      \"play_ok\": " << (playOk ? "true" : "false") << ",\n";
    json << "      \"play_error\": \"" << jsonEscape(playError) << "\",\n";
    json << "      \"ended\": " << (ended ? "true" : "false") << ",\n";
    json << "      \"width\": " << info.width << ",\n";
    json << "      \"height\": " << info.height << ",\n";
    json << "      \"fps\": " << fmtDouble(info.fps) << ",\n";
    json << "      \"frame_count\": " << info.frameCount << ",\n";
    json << "      \"duration_seconds\": " << fmtDouble(duration) << ",\n";
    json << "      \"has_audio_manifest\": " << (hasAudio ? "true" : "false")
         << ",\n";
    json << "      \"uploads\": " << uploader.uploads << ",\n";
    json << "      \"uploads_match_frame_count\": "
         << (uploader.uploads == info.frameCount ? "true" : "false") << ",\n";
    json << "      \"sequence_ok\": " << (uploader.sequenceOk ? "true" : "false")
         << ",\n";
    json << "      \"format_ok\": " << (uploader.formatOk ? "true" : "false")
         << ",\n";
    json << "      \"uploader_errors\": " << uploader.errorCount << ",\n";
    json << "      \"uploader_error\": \"" << jsonEscape(uploader.firstError)
         << "\",\n";
    json << "      \"updates\": " << updates << ",\n";
    json << "      \"decode_failures\": " << ps.decodeFailures << ",\n";
    json << "      \"upload_failures\": " << ps.uploadFailures << ",\n";
    json << "      \"frames_presented_stat\": "
         << (after.framesPresented - before.framesPresented) << ",\n";
    json << "      \"frames_dropped_stat\": "
         << (after.framesDropped - before.framesDropped) << ",\n";
    json << "      \"ends_stat\": " << (after.ends - before.ends) << ",\n";
    json << "      \"player_state\": \"" << dg::video::playbackStateName(service.player().state())
         << "\",\n";
    json << "      \"service_state\": \"" << (preloaded ? dg::runtime::videoServiceStateName(service.state()) : "Error")
         << "\",\n";
    json << "      \"frame_hashes\": [";
    for (size_t i = 0; i < uploader.hashes.size(); ++i) {
      if (i != 0) json << ",";
      json << "\"" << uploader.hashes[i] << "\"";
    }
    json << "]\n    }";
    std::cerr << "[" << index << "/" << rows.size() << "] " << row->filename
              << " ok=" << ok << " frames=" << info.frameCount
              << " uploads=" << uploader.uploads << " " << info.width << "x"
              << info.height << "@" << info.fps
              << (ok ? "" : (" err=" + preloadError + playError)) << "\n";
  }
  json << "\n  },\n";
  json << "  \"summary\": {\"selected\": " << selected.size()
       << ", \"ok\": " << okMovies << ", \"failed\": " << failedMovies
       << ", \"total_uploads\": " << totalUploads
       << ", \"total_frame_count\": " << totalFramesExpected << "}\n}\n";

  const std::string text = json.str();
  if (!outPath.empty()) {
    std::ofstream out(outPath, std::ios::binary);
    if (!out) {
      std::cerr << "cannot write " << outPath << "\n";
      return 4;
    }
    out << text;
  } else {
    std::cout << text;
  }
  std::cerr << "play summary: selected=" << selected.size() << " ok=" << okMovies
            << " failed=" << failedMovies << " uploads=" << totalUploads
            << " expected=" << totalFramesExpected << "\n";
  return failedMovies == 0 ? 0 : 1;
}

// ---------------------------------------------------------------------------
// audio mode
// ---------------------------------------------------------------------------
struct PcmHashResult {
  uint64_t frames = 0;
  std::string sha256;
  int peak = 0;
  uint64_t nonzeroSamples = 0;
};

std::vector<int16_t> readAllDirect(dg::video::Mp4MovieAudioPcmSource& src,
                                   uint32_t chunkFrames = 256) {
  std::vector<int16_t> out;
  std::vector<int16_t> chunk(static_cast<size_t>(chunkFrames) * 2u);
  int guard = 0;
  while (guard++ < 200000) {
    const size_t got = src.readPcm(chunk.data(), chunkFrames);
    if (got == 0) break;
    out.insert(out.end(), chunk.begin(), chunk.begin() + got * 2);
  }
  return out;
}

int runAudio(const std::string& listPath, const std::string& originals,
             const std::string& pcmDir, const std::string& moviesSpec,
             const std::string& outPath) {
  std::vector<MovieRow> rows;
  std::string error;
  if (!loadList(listPath, &rows, &error)) {
    std::cerr << error << "\n";
    return 2;
  }
  const std::vector<uint32_t> selected = selectMovies(moviesSpec, rows);
  Sha256 sha;

  std::ostringstream json;
  json << "{\n  \"schema\": \"fix05.agent24.movie_audio_probe.v1\",\n";
  json << "  \"mode\": \"audio\",\n";
  json << "  \"aac_compiled\": "
       << (dg::video::aacDecoderCompiled() ? "true" : "false") << ",\n";
  json << "  \"movies\": {\n";
  bool firstMovie = true;
  size_t present = 0;
  size_t absent = 0;
  size_t okMovies = 0;
  size_t failedMovies = 0;
  uint64_t totalFrames = 0;
  uint64_t totalGrains = 0;

  for (uint32_t index : selected) {
    const MovieRow* row = findRow(rows, index);
    if (row == nullptr) continue;
    const std::string path =
        (std::filesystem::path(originals) / row->sourceRelpath).string();
    std::string demuxError;
    dg::video::Mp4Demuxer demux;
    const bool demuxOk = demux.openFile(path, &demuxError);
    bool hasAudio = false;
    uint32_t sampleRate = 0, channels = 0, sampleCount = 0, audioObjectType = 0;
    int64_t editMediaTime = 0;
    double audioDuration = 0.0;
    std::string codec;
    bool aacLc = false;
    if (demuxOk) {
      const auto& a = demux.audio();
      hasAudio = a.present;
      sampleRate = a.sampleRate;
      channels = a.channels;
      sampleCount = a.sampleCount;
      audioObjectType = a.audioObjectType;
      editMediaTime = a.editMediaTime;
      audioDuration = a.durationSeconds;
      codec = a.codec;
      aacLc = a.aacLc;
    }

    bool sourceOpenOk = false;
    std::string sourceOpenError;
    uint64_t presentationFrames = 0;
    uint64_t headTrim = 0;
    uint32_t accessUnits = 0;
    PcmHashResult direct;
    PcmHashResult fed;
    uint64_t grains = 0;
    uint64_t deviceFrames = 0;
    uint64_t primingTrimmed = 0;
    uint64_t repayDropped = 0;
    uint64_t starvedGrains = 0;
    uint64_t partialGrains = 0;
    uint64_t eofGrains = 0;
    uint64_t fullGrains = 0;
    double clockMediaTime = 0.0;
    uint64_t clockHardwareFrames = 0;
    bool feedHashMatchesDirect = false;
    bool feedFramesMatchDirect = false;
    std::string feedError;
    std::string pcmWritten;

    if (demuxOk && hasAudio) {
      dg::video::Mp4MovieAudioPcmSource src;
      sourceOpenOk = src.open(demux, &sourceOpenError);
      if (sourceOpenOk) {
        presentationFrames = src.totalPresentationFrames();
        headTrim = src.headTrimFrames();
        accessUnits = src.accessUnitCount();
        const std::vector<int16_t> pcm = readAllDirect(src);
        direct.frames = pcm.size() / 2u;
        direct.sha256 = sha.hex(pcm.data(), pcm.size() * sizeof(int16_t));
        for (int16_t s : pcm) {
          const int a = s < 0 ? -static_cast<int>(s) : static_cast<int>(s);
          if (a > direct.peak) direct.peak = a;
          if (s != 0) ++direct.nonzeroSamples;
        }
        if (!pcmDir.empty() && direct.peak > 0) {
          std::filesystem::create_directories(pcmDir);
          std::filesystem::path p = std::filesystem::path(pcmDir) /
                                    (std::to_string(index) + ".s16le");
          std::ofstream f(p, std::ios::binary);
          f.write(reinterpret_cast<const char*>(pcm.data()),
                  static_cast<std::streamsize>(pcm.size() * sizeof(int16_t)));
          f.close();
          pcmWritten = p.string();
        }
        // Production feeder path: 256-frame grains into Ps4AudioOutClock.
        dg::video::Mp4MovieAudioPcmSource src2;
        std::string open2;
        if (src2.open(demux, &open2)) {
          dg::video::MovieAudioGrainFeeder feeder;
          dg::video::Ps4AudioOutClock clock;
          std::string ferr;
          if (feeder.setSource(&src2, &ferr) && clock.anchor(0.0)) {
            clock.setPlaying(true);
            if (feeder.restart(0.0, true, &ferr)) {
              std::vector<int16_t> fedPcm;
              std::vector<int16_t> grain(256u * 2u);
              int guard = 0;
              while (!feeder.atEnd() && guard++ < 200000) {
                const uint32_t content =
                    feeder.renderGrain(grain.data(), 256u, &clock);
                ++grains;
                deviceFrames += 256u;
                if (content > 0) {
                  fedPcm.insert(fedPcm.end(), grain.begin(),
                                grain.begin() + static_cast<size_t>(content) * 2u);
                }
              }
              fed.frames = fedPcm.size() / 2u;
              fed.sha256 = sha.hex(fedPcm.data(),
                                   fedPcm.size() * sizeof(int16_t));
              for (int16_t s : fedPcm) {
                const int a = s < 0 ? -static_cast<int>(s) : static_cast<int>(s);
                if (a > fed.peak) fed.peak = a;
                if (s != 0) ++fed.nonzeroSamples;
              }
              const dg::video::MovieAudioGrainFeederStats fs = feeder.stats();
              primingTrimmed = fs.primingFramesTrimmed;
              repayDropped = fs.repayFramesDropped;
              starvedGrains = fs.starvedGrains;
              partialGrains = fs.partialGrains;
              eofGrains = fs.eofGrains;
              fullGrains = fs.fullGrains;
              clockMediaTime = clock.mediaTimeSeconds();
              clockHardwareFrames = clock.hardwareFrames();
              feedHashMatchesDirect = !fed.sha256.empty() &&
                                      fed.sha256 == direct.sha256;
              feedFramesMatchDirect = fed.frames == direct.frames;
            } else {
              feedError = ferr;
            }
          } else {
            feedError = ferr.empty() ? "feeder setSource/clock anchor failed" : ferr;
          }
        } else {
          feedError = open2;
        }
      }
    } else if (demuxOk && !hasAudio) {
      // Fail-closed contract: opening the PCM source without an audio track
      // must fail with a clear diagnostic and never emit PCM.
      dg::video::Mp4MovieAudioPcmSource src;
      std::string noAudioError;
      const bool opened = src.open(demux, &noAudioError);
      sourceOpenOk = opened;
      sourceOpenError = noAudioError;
      headTrim = src.headTrimFrames();
      presentationFrames = src.totalPresentationFrames();
    }

    bool ok = false;
    if (!demuxOk) {
      ok = false;
    } else if (hasAudio) {
      ok = sourceOpenOk && direct.frames == presentationFrames &&
           direct.frames > 0 && feedHashMatchesDirect &&
           feedFramesMatchDirect && direct.peak == fed.peak &&
           direct.nonzeroSamples == fed.nonzeroSamples;
      ++present;
    } else {
      // No audio track: open must fail closed and report "no audio".
      ok = !sourceOpenOk && !sourceOpenError.empty() &&
           sourceOpenError.find("no audio track") != std::string::npos;
      ++absent;
    }
    if (ok) {
      ++okMovies;
    } else {
      ++failedMovies;
    }
    totalFrames += direct.frames;
    totalGrains += grains;

    if (!firstMovie) json << ",\n";
    firstMovie = false;
    json << "    \"" << index << "\": {\n";
    json << "      \"filename\": \"" << jsonEscape(row->filename) << "\",\n";
    json << "      \"ok\": " << (ok ? "true" : "false") << ",\n";
    json << "      \"demux_ok\": " << (demuxOk ? "true" : "false") << ",\n";
    json << "      \"demux_error\": \"" << jsonEscape(demuxError) << "\",\n";
    json << "      \"has_audio\": " << (hasAudio ? "true" : "false") << ",\n";
    json << "      \"manifest_has_audio\": "
         << (row->manifestHasAudio ? "true" : "false") << ",\n";
    json << "      \"codec\": \"" << jsonEscape(codec) << "\",\n";
    json << "      \"aac_lc\": " << (aacLc ? "true" : "false") << ",\n";
    json << "      \"audio_object_type\": " << audioObjectType << ",\n";
    json << "      \"sample_rate\": " << sampleRate << ",\n";
    json << "      \"channels\": " << channels << ",\n";
    json << "      \"sample_count\": " << sampleCount << ",\n";
    json << "      \"edit_media_time\": " << editMediaTime << ",\n";
    json << "      \"audio_duration_seconds\": " << fmtDouble(audioDuration) << ",\n";
    json << "      \"source_open_ok\": " << (sourceOpenOk ? "true" : "false") << ",\n";
    json << "      \"source_open_error\": \"" << jsonEscape(sourceOpenError) << "\",\n";
    json << "      \"presentation_frames\": " << presentationFrames << ",\n";
    json << "      \"head_trim_frames\": " << headTrim << ",\n";
    json << "      \"access_units\": " << accessUnits << ",\n";
    json << "      \"direct_frames\": " << direct.frames << ",\n";
    json << "      \"direct_sha256\": \"" << direct.sha256 << "\",\n";
    json << "      \"direct_peak\": " << direct.peak << ",\n";
    json << "      \"direct_nonzero_samples\": " << direct.nonzeroSamples << ",\n";
    json << "      \"feeder_frames\": " << fed.frames << ",\n";
    json << "      \"feeder_sha256\": \"" << fed.sha256 << "\",\n";
    json << "      \"feeder_peak\": " << fed.peak << ",\n";
    json << "      \"feeder_nonzero_samples\": " << fed.nonzeroSamples << ",\n";
    json << "      \"feeder_hash_matches_direct\": "
         << (feedHashMatchesDirect ? "true" : "false") << ",\n";
    json << "      \"feeder_frames_match_direct\": "
         << (feedFramesMatchDirect ? "true" : "false") << ",\n";
    json << "      \"feeder_grains\": " << grains << ",\n";
    json << "      \"feeder_device_frames\": " << deviceFrames << ",\n";
    json << "      \"feeder_full_grains\": " << fullGrains << ",\n";
    json << "      \"feeder_partial_grains\": " << partialGrains << ",\n";
    json << "      \"feeder_starved_grains\": " << starvedGrains << ",\n";
    json << "      \"feeder_eof_grains\": " << eofGrains << ",\n";
    json << "      \"feeder_priming_trimmed\": " << primingTrimmed << ",\n";
    json << "      \"feeder_repay_dropped\": " << repayDropped << ",\n";
    json << "      \"feeder_error\": \"" << jsonEscape(feedError) << "\",\n";
    json << "      \"clock_media_time\": " << fmtDouble(clockMediaTime) << ",\n";
    json << "      \"clock_hardware_frames\": " << clockHardwareFrames << ",\n";
    json << "      \"pcm_file\": \"" << jsonEscape(pcmWritten) << "\"\n";
    json << "    }";
    std::cerr << "[" << index << "/" << rows.size() << "] " << row->filename
              << " ok=" << ok << " audio=" << hasAudio
              << " frames=" << direct.frames << " peak=" << direct.peak
              << " sha=" << direct.sha256.substr(0, 12) << "\n";
  }
  json << "\n  },\n";
  json << "  \"summary\": {\"selected\": " << selected.size()
       << ", \"ok\": " << okMovies << ", \"failed\": " << failedMovies
       << ", \"audio_present\": " << present << ", \"audio_absent\": " << absent
       << ", \"total_direct_frames\": " << totalFrames
       << ", \"total_grains\": " << totalGrains << "}\n}\n";

  const std::string text = json.str();
  if (!outPath.empty()) {
    std::ofstream out(outPath, std::ios::binary);
    if (!out) {
      std::cerr << "cannot write " << outPath << "\n";
      return 4;
    }
    out << text;
  } else {
    std::cout << text;
  }
  std::cerr << "audio summary: selected=" << selected.size() << " ok=" << okMovies
            << " failed=" << failedMovies << " present=" << present
            << " absent=" << absent << " frames=" << totalFrames << "\n";
  return failedMovies == 0 ? 0 : 1;
}

// ---------------------------------------------------------------------------
// dump-frame mode
// ---------------------------------------------------------------------------
int runDumpFrame(const std::string& listPath, const std::string& originals,
                 uint32_t index, uint32_t frame, const std::string& format,
                 const std::string& outPath) {
  std::vector<MovieRow> rows;
  std::string error;
  if (!loadList(listPath, &rows, &error)) {
    std::cerr << error << "\n";
    return 2;
  }
  const MovieRow* row = findRow(rows, index);
  if (row == nullptr) {
    std::cerr << "index not found: " << index << "\n";
    return 2;
  }
  const std::string path =
      (std::filesystem::path(originals) / row->sourceRelpath).string();
  const bool yuv = format == "yuv420p";
  std::unique_ptr<dg::video::Ps4VideoDecodeHook> hook =
      dg::video::createPs4OpenH264DecodeHook();
  if (!hook) {
    std::cerr << "OpenH264 hook is not compiled in\n";
    return 3;
  }
  dg::video::Ps4DecoderConfig cfg;
  cfg.streamUri = path;
  cfg.outputFormat =
      yuv ? dg::video::PixelFormat::Yuv420p : dg::video::PixelFormat::Rgba8;
  dg::video::VideoInfo info;
  std::string openError;
  if (!hook->open(cfg, &info, &openError)) {
    std::cerr << "open failed: " << openError << "\n";
    return 4;
  }
  std::vector<uint8_t> bytes;
  std::string readError;
  if (!hook->readFrame(frame, bytes, &readError)) {
    std::cerr << "readFrame(" << frame << ") failed: " << readError << "\n";
    return 5;
  }
  Sha256 sha;
  const std::string hash = sha.hex(bytes.data(), bytes.size());
  std::ofstream out(outPath, std::ios::binary);
  if (!out) {
    std::cerr << "cannot write " << outPath << "\n";
    return 6;
  }
  out.write(reinterpret_cast<const char*>(bytes.data()),
            static_cast<std::streamsize>(bytes.size()));
  out.close();
  std::cout << "{\"index\": " << index << ", \"filename\": \""
            << jsonEscape(row->filename) << "\", \"frame\": " << frame
            << ", \"width\": " << info.width << ", \"height\": " << info.height
            << ", \"fps\": " << fmtDouble(info.fps)
            << ", \"frame_count\": " << info.frameCount << ", \"format\": \""
            << formatName(info.format) << "\", \"bytes\": " << bytes.size()
            << ", \"sha256\": \"" << hash << "\", \"out\": \""
            << jsonEscape(outPath) << "\"}\n";
  return 0;
}

void usage() {
  std::cerr
      << "usage:\n"
      << "  probe play --list TSV --app0 DIR --manifest JSON "
         "--format rgba|yuv420p [--movies 0,1] [--out OUT]\n"
      << "  probe audio --list TSV --originals DIR [--pcm-dir DIR] "
         "[--movies 0,1] [--out OUT]\n"
      << "  probe dump-frame --list TSV --originals DIR --index N --frame F "
         "--format rgba|yuv420p --out FILE\n";
}

}  // namespace

int main(int argc, char** argv) {
  if (argc < 2) {
    usage();
    return 2;
  }
  const std::string mode = argv[1];
  std::map<std::string, std::string> args;
  for (int i = 2; i < argc; ++i) {
    const std::string key = argv[i];
    if (key.rfind("--", 0) != 0) {
      std::cerr << "unexpected argument: " << key << "\n";
      return 2;
    }
    if (i + 1 >= argc) {
      std::cerr << "missing value for " << key << "\n";
      return 2;
    }
    args[key] = argv[++i];
  }
  auto arg = [&](const std::string& key, const std::string& def = "") {
    auto it = args.find(key);
    return it == args.end() ? def : it->second;
  };
  Sha256 check;
  if (!check.ok()) {
    std::cerr << "BCrypt SHA-256 provider unavailable\n";
    return 2;
  }
  if (mode == "play") {
    return runPlay(arg("--list"), arg("--app0"), arg("--manifest"),
                   arg("--format", "rgba"), arg("--movies", "all"),
                   arg("--out"));
  }
  if (mode == "audio") {
    return runAudio(arg("--list"), arg("--originals"), arg("--pcm-dir"),
                    arg("--movies", "all"), arg("--out"));
  }
  if (mode == "dump-frame") {
    return runDumpFrame(arg("--list"), arg("--originals"),
                        static_cast<uint32_t>(std::stoul(arg("--index", "0"))),
                        static_cast<uint32_t>(std::stoul(arg("--frame", "0"))),
                        arg("--format", "rgba"), arg("--out"));
  }
  usage();
  return 2;
}
