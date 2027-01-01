// Standalone fix05 helper probe: run the candidate in-tree Mp4Demuxer
// (src/video/mp4_demuxer.cpp from candidate a520f1f1) over original movies and
// report parse results + composition-offset (ctts/B-frame) statistics, which
// are what ps4_openh264_hook.cpp open() rejects at lines 147-156.
#include <algorithm>
#include <cstdio>
#include <filesystem>
#include <string>
#include <vector>

#include "mp4_demuxer.h"

namespace fs = std::filesystem;

int main(int argc, char** argv) {
  if (argc < 2) {
    std::fprintf(stderr, "usage: demux_probe <file-or-dir> [--samples N]\n");
    return 2;
  }
  uint32_t dumpSamples = 0;
  for (int i = 2; i + 1 < argc; ++i) {
    if (std::string(argv[i]) == "--samples") {
      dumpSamples = static_cast<uint32_t>(std::atoi(argv[i + 1]));
    }
  }
  std::vector<fs::path> files;
  fs::path root = argv[1];
  if (fs::is_directory(root)) {
    for (const auto& e : fs::recursive_directory_iterator(root)) {
      if (e.is_regular_file() && e.path().extension() == ".mp4") files.push_back(e.path());
    }
  } else {
    files.push_back(root);
  }
  std::sort(files.begin(), files.end());
  int okCount = 0, failCount = 0, cttsFiles = 0, ptsNeDtsFiles = 0;
  std::printf("[\n");
  bool first = true;
  for (const auto& f : files) {
    dg::video::Mp4Demuxer demux;
    std::string err;
    const bool ok = demux.openFile(f.string(), &err);
    if (!first) std::printf(",\n");
    first = false;
    const auto& v = demux.video();
    const auto& a = demux.audio();
    uint64_t ptsNe = 0;
    int64_t maxAbs = 0;
    uint32_t firstNeIdx = 0xffffffffu;
    uint32_t neKeyframes = 0;
    if (ok) {
      for (uint32_t i = 0; i < v.sampleCount; ++i) {
        const auto& s = demux.videoSamples()[i];
        if (s.pts != s.dts) {
          ++ptsNe;
          if (firstNeIdx == 0xffffffffu) firstNeIdx = i;
          if (s.keyframe) ++neKeyframes;
          const int64_t d = s.pts - s.dts;
          const int64_t ad = d < 0 ? -d : d;
          if (ad > maxAbs) maxAbs = ad;
        }
      }
    }
    std::printf(
        "{\"file\":\"%s\",\"ok\":%s,\"error\":\"%s\",\"codec\":\"%s\","
        "\"width\":%u,\"height\":%u,\"timescale\":%u,\"sample_count\":%u,"
        "\"keyframe_count\":%u,\"total_ticks\":%llu,\"duration_s\":%.6f,"
        "\"fps\":%.6f,\"nal_length_size\":%u,\"sps\":%zu,\"pps\":%zu,"
        "\"edit_media_time\":%lld,\"pts_ne_dts_samples\":%llu,"
        "\"pts_ne_dts_first_index\":%d,\"pts_ne_dts_keyframes\":%u,"
        "\"max_abs_composition_ticks\":%lld,\"audio_present\":%s,"
        "\"audio_codec\":\"%s\",\"audio_aac_lc\":%s,\"audio_sample_rate\":%u,"
        "\"audio_channels\":%u,\"audio_samples\":%u,\"audio_duration_s\":%.6f",
        f.filename().string().c_str(), ok ? "true" : "false", err.c_str(),
        v.codec.c_str(), v.width, v.height, v.timescale, v.sampleCount,
        v.keyframeCount, static_cast<unsigned long long>(v.totalDurationTicks),
        v.durationSeconds, v.fps, v.nalLengthSize, v.sps.size(), v.pps.size(),
        static_cast<long long>(v.editMediaTime),
        static_cast<unsigned long long>(ptsNe),
        firstNeIdx == 0xffffffffu ? -1 : static_cast<int>(firstNeIdx), neKeyframes,
        static_cast<long long>(maxAbs), a.present ? "true" : "false",
        a.codec.c_str(), a.aacLc ? "true" : "false", a.sampleRate, a.channels,
        a.sampleCount, a.durationSeconds);
    if (ok && dumpSamples > 0) {
      const auto& ss = demux.videoSamples();
      const uint32_t n = std::min<uint32_t>(dumpSamples, static_cast<uint32_t>(ss.size()));
      std::printf(",\"samples\":[");
      for (uint32_t i = 0; i < n; ++i) {
        std::printf("%s{\"i\":%u,\"dts\":%lld,\"pts\":%lld,\"dur\":%u,\"size\":%u,\"key\":%s}",
                    i ? "," : "", i, static_cast<long long>(ss[i].dts),
                    static_cast<long long>(ss[i].pts), ss[i].duration, ss[i].size,
                    ss[i].keyframe ? "true" : "false");
      }
      std::printf("]}");
    } else {
      std::printf("}");
    }
    if (ok) {
      ++okCount;
      if (ptsNe > 0) ++ptsNeDtsFiles;
    } else {
      ++failCount;
    }
    demux.close();
  }
  std::printf("\n]\n");
  std::fprintf(stderr, "summary files=%zu ok=%d fail=%d files_with_pts_ne_dts=%d\n",
               files.size(), okCount, failCount, ptsNeDtsFiles);
  return 0;
}
