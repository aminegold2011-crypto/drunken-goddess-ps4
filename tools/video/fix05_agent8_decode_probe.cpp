// fix05 agent-8 helper: run the p95 OpenH264 decode hook on ORIGINAL movie files
// and dump selected decoded frames (raw) for hashing / ffmpeg comparison.
//
// Build against a p95 worktree with the helper patch applied
// (reports/evidence/fix05/agent8/fix05_agent8_openh264_bframes.patch) and the
// standalone tests/video CMake project configured with:
//   -DDG_VIDEO_ENABLE_FFMPEG=OFF -DDG_VIDEO_ENABLE_OPENH264=ON
//   -DDG_OPENH264_INCLUDE_DIR=<openh264>/codec/api/wels
//   -DDG_OPENH264_LIBRARY=<host build>/libdg_openh264.a
//   g++ -std=c++17 -O2 -I <p95>/src -I <openh264>/codec/api/wels \
//       fix05_agent8_decode_probe.cpp <build>/dg_video/libdg_video.a \
//       <host build>/libdg_openh264.a -o decode_probe
// Usage: decode_probe <yuv420p|rgba8|nv12> <outDir> <tag> <frames> <path>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <memory>
#include <sstream>
#include <string>
#include <vector>

#include "video/ps4_decode_hook.h"
#include "video/ps4_openh264_hook.h"
#include "video/video_types.h"

namespace {

bool writeFile(const std::string& path, const std::vector<uint8_t>& data) {
  std::ofstream out(path, std::ios::binary | std::ios::trunc);
  if (!out) return false;
  out.write(reinterpret_cast<const char*>(data.data()),
            static_cast<std::streamsize>(data.size()));
  return static_cast<bool>(out);
}

std::vector<uint32_t> parseFrames(const std::string& spec, uint32_t count) {
  std::vector<uint32_t> out;
  std::stringstream ss(spec);
  std::string item;
  while (std::getline(ss, item, ',')) {
    if (item.empty()) continue;
    if (item == "last") {
      out.push_back(count - 1u);
    } else {
      out.push_back(static_cast<uint32_t>(std::strtoul(item.c_str(), nullptr, 10)));
    }
  }
  return out;
}

}  // namespace

int main(int argc, char** argv) {
  if (argc < 6) {
    std::cerr << "usage: decode_probe <yuv420p|rgba8|nv12> <outDir> <tag> "
                 "<frames e.g. 0,1,last> <path> [outW outH]\n";
    return 2;
  }
  const std::string fmtName = argv[1];
  const std::string outDir = argv[2];
  const std::string tag = argv[3];
  const std::string framesSpec = argv[4];
  const std::string path = argv[5];
  dg::video::PixelFormat fmt = dg::video::PixelFormat::Yuv420p;
  if (fmtName == "rgba8") fmt = dg::video::PixelFormat::Rgba8;
  if (fmtName == "nv12") fmt = dg::video::PixelFormat::Nv12;

  dg::video::Ps4DecoderConfig cfg;
  cfg.streamUri = path;
  cfg.outputFormat = fmt;
  if (argc >= 8) {
    cfg.outputWidth = static_cast<uint32_t>(std::strtoul(argv[6], nullptr, 10));
    cfg.outputHeight = static_cast<uint32_t>(std::strtoul(argv[7], nullptr, 10));
  }

  std::cout << "probe tag=" << tag << " path=" << path << " fmt=" << fmtName
            << " outW=" << cfg.outputWidth << " outH=" << cfg.outputHeight
            << "\n";
  auto hook = dg::video::createPs4OpenH264DecodeHook();
  if (!hook) {
    std::cout << "open_ok=0 error=hook_null\n";
    return 1;
  }
  dg::video::VideoInfo info;
  std::string error;
  if (!hook->open(cfg, &info, &error)) {
    std::cout << "open_ok=0 error=" << error << "\n";
    return 1;
  }
  std::cout << "open_ok=1 backend=" << hook->backendName()
            << " width=" << info.width << " height=" << info.height
            << " fps=" << info.fps << " frameCount=" << info.frameCount
            << " frameBytes=" << info.frameBytes() << " format="
            << static_cast<int>(info.format) << "\n";
  int failures = 0;
  for (uint32_t idx : parseFrames(framesSpec, info.frameCount)) {
    std::vector<uint8_t> frame;
    error.clear();
    if (!hook->readFrame(idx, frame, &error)) {
      std::cout << "frame=" << idx << " ok=0 error=" << error << "\n";
      ++failures;
      continue;
    }
    const std::string file =
        outDir + "/" + tag + "_f" + std::to_string(idx) + "." + fmtName;
    if (!writeFile(file, frame)) {
      std::cout << "frame=" << idx << " ok=0 error=write_failed\n";
      ++failures;
      continue;
    }
    std::cout << "frame=" << idx << " ok=1 bytes=" << frame.size()
              << " file=" << file << "\n";
  }
  hook->close();
  return failures == 0 ? 0 : 1;
}
