// fix05 helper probe (agent-33): decode one frame of an original .mp4 through
// the same PS4 OpenH264 hook used by the port and write tightly packed RGBA8
// so an independent decoder (FFmpeg) can be compared against it.
//
// Build (host, against an OpenH264-enabled dg_video build):
//   g++ -std=c++17 -O2 -I src -I <openh264>/codec/api/wels \
//       tools/video/fix05_agent33_openh264_probe.cpp \
//       <build>/lib/libdg_video.a <openh264>/libdg_openh264.a -lpthread \
//       -o fix05_agent33_openh264_probe
// Usage:
//   fix05_agent33_openh264_probe <original.mp4> <frameIndex> <out.rgba>
// Prints "backend=... width=... height=... fps=... frames=... duration=...
//         frame=... bytes=..." on success. Exit codes: 0 ok, 2 usage,
// 3 hook unavailable, 4 open failed (e.g. original with ctts composition
// offsets), 5 readFrame failed.
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <string>
#include <vector>

#include "video/ps4_decode_hook.h"
#include "video/ps4_openh264_hook.h"

int main(int argc, char** argv) {
  if (argc < 4) {
    std::fprintf(stderr,
                 "usage: fix05_agent33_openh264_probe <original.mp4> "
                 "<frameIndex> <out.rgba>\n");
    return 2;
  }
  const std::string path = argv[1];
  const unsigned frame =
      static_cast<unsigned>(std::strtoul(argv[2], nullptr, 10));
  const std::string out = argv[3];
  std::printf("open_h264_hook_compiled=%d\n",
              dg::video::ps4OpenH264HookCompiled() ? 1 : 0);
  auto hook = dg::video::createPs4OpenH264DecodeHook();
  if (!hook) {
    std::fprintf(stderr, "createPs4OpenH264DecodeHook returned null\n");
    return 3;
  }
  dg::video::Ps4DecoderConfig cfg;
  cfg.streamUri = path;
  cfg.outputFormat = dg::video::PixelFormat::Rgba8;
  dg::video::VideoInfo info;
  std::string err;
  if (!hook->open(cfg, &info, &err)) {
    std::fprintf(stderr, "open failed: %s\n", err.c_str());
    return 4;
  }
  std::vector<uint8_t> rgba;
  if (!hook->readFrame(frame, rgba, &err)) {
    std::fprintf(stderr, "readFrame(%u) failed: %s\n", frame, err.c_str());
    return 5;
  }
  std::ofstream f(out, std::ios::binary);
  if (!f) {
    std::fprintf(stderr, "cannot write %s\n", out.c_str());
    return 6;
  }
  f.write(reinterpret_cast<const char*>(rgba.data()),
          static_cast<std::streamsize>(rgba.size()));
  f.close();
  std::printf(
      "backend=%s width=%u height=%u fps=%.6f frames=%u duration=%.6f "
      "format=%s frame=%u bytes=%zu\n",
      hook->backendName(), info.width, info.height, info.fps,
      info.frameCount, info.durationSeconds(),
      dg::video::pixelFormatName(info.format), frame, rgba.size());
  hook->close();
  return 0;
}
