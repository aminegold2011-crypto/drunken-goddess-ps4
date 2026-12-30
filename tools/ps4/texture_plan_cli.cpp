// Host CLI around the PS4 GNM texture planner/swizzle (task p24).
//
// Compiled on demand by tools/ps4/validate_texture_corpus.py together with
// src/render/ps4/ps4_gnm_texture.cpp (no other dependencies). Modes:
//
//   --batch   stdin lines: id<TAB>format<TAB>srgb<TAB>width<TAB>height<TAB>mips
//             stdout:     id<TAB>ok<TAB>tight<TAB>tiled<TAB>padding<TAB>pitch<TAB>dataformat
//             (or id<TAB>0<TAB>error message on failure)
//
//   --verify  stdin lines: id<TAB>format<TAB>srgb<TAB>width<TAB>height<TAB>mips<TAB>path
//             `path` is a tightly packed mip-chain payload (x01 .bin layout);
//             "-" generates the deterministic pattern payload used by the
//             golden fixture instead. Each entry is swizzled into its tiled
//             allocation and untiled back; stdout:
//             id<TAB>ok<TAB>tight<TAB>tiled<TAB>rt<TAB>tight_fnv<TAB>tiled_fnv
//
// Lines starting with '#' and empty lines are ignored. Exit code 0 when every
// line succeeded, 1 otherwise (per-line errors still go to stdout).
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iostream>
#include <iterator>
#include <sstream>
#include <string>
#include <vector>

#include "render/ps4/ps4_gnm_texture.h"

namespace {

using namespace dg::render::ps4;

std::uint8_t pattern_byte(std::uint64_t k) {
  std::uint32_t x = static_cast<std::uint32_t>(k) * 2654435761u + 0x9e3779b9u;
  x ^= x >> 15;
  x *= 2246822519u;
  x ^= x >> 13;
  return static_cast<std::uint8_t>(x & 0xffu);
}

std::vector<std::string> split_tab(const std::string& line) {
  std::vector<std::string> out;
  std::size_t start = 0;
  while (true) {
    const std::size_t pos = line.find('\t', start);
    if (pos == std::string::npos) {
      out.push_back(line.substr(start));
      break;
    }
    out.push_back(line.substr(start, pos - start));
    start = pos + 1;
  }
  return out;
}

bool parse_u32(const std::string& s, std::uint32_t* out) {
  try {
    std::size_t used = 0;
    const unsigned long v = std::stoul(s, &used, 10);
    if (used != s.size() || v > 0xfffffffful) {
      return false;
    }
    *out = static_cast<std::uint32_t>(v);
    return true;
  } catch (...) {
    return false;
  }
}

std::vector<std::uint8_t> make_pattern_tight(const GnmTexturePlan& plan) {
  std::vector<std::uint8_t> tight;
  tight.reserve(static_cast<std::size_t>(plan.tight_size));
  for (const GnmTextureMipPlan& mip : plan.mips) {
    for (std::uint64_t k = 0; k < mip.tight_size; ++k) {
      tight.push_back(pattern_byte(k));
    }
  }
  return tight;
}

std::string hex64(std::uint64_t v) {
  char buf[32];
  std::snprintf(buf, sizeof(buf), "%016llx", static_cast<unsigned long long>(v));
  return std::string(buf);
}

}  // namespace

int main(int argc, char** argv) {
  const std::string mode = argc > 1 ? argv[1] : "";
  if (mode != "--batch" && mode != "--verify") {
    std::cerr << "usage: texture_plan_cli --batch|--verify < lines.tsv\n";
    return 2;
  }
  bool all_ok = true;
  std::string line;
  while (std::getline(std::cin, line)) {
    if (!line.empty() && line.back() == '\r') {
      line.pop_back();
    }
    if (line.empty() || line[0] == '#') {
      continue;
    }
    const std::vector<std::string> f = split_tab(line);
    if (f.size() < 6) {
      std::cout << "?\t0\tmalformed input line\n";
      all_ok = false;
      continue;
    }
    const std::string& id = f[0];
    std::uint32_t srgb_u = 0, w = 0, h = 0, mips = 0;
    GnmTextureFormat fmt = GnmTextureFormat::Rgba8;
    if (!parse_u32(f[2], &srgb_u) || !parse_u32(f[3], &w) || !parse_u32(f[4], &h) ||
        !parse_u32(f[5], &mips) || (srgb_u != 0 && srgb_u != 1) ||
        !parse_gnm_texture_format(f[1].c_str(), &fmt)) {
      std::cout << id << "\t0\tmalformed format/srgb/width/height/mips\n";
      all_ok = false;
      continue;
    }
    const bool srgb = srgb_u != 0;
    GnmTexturePlan plan;
    std::string err;
    if (!plan_gnm_texture(fmt, srgb, w, h, mips, &plan, &err)) {
      std::cout << id << "\t0\t" << err << "\n";
      all_ok = false;
      continue;
    }
    if (mode == "--batch") {
      std::cout << id << "\t1\t" << plan.tight_size << "\t" << plan.tiled_size << "\t"
                << plan.padding_bytes << "\t" << plan.pitch_pixels << "\t" << plan.dataformat
                << "\n";
      continue;
    }

    if (f.size() < 7) {
      std::cout << id << "\t0\t" << plan.tight_size << "\t" << plan.tiled_size
                << "\t0\t0\t0\n";
      all_ok = false;
      continue;
    }
    std::vector<std::uint8_t> tight;
    if (f[6] == "-") {
      tight = make_pattern_tight(plan);
    } else {
      std::ifstream in(f[6], std::ios::binary);
      if (!in) {
        std::cout << id << "\t0\t" << plan.tight_size << "\t" << plan.tiled_size
                  << "\t0\t0\t0\n";
        all_ok = false;
        continue;
      }
      tight.assign(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
    }
    if (static_cast<std::uint64_t>(tight.size()) != plan.tight_size) {
      std::cout << id << "\t0\t" << plan.tight_size << "\t" << plan.tiled_size
                << "\t0\t0\t0\n";
      all_ok = false;
      continue;
    }
    std::vector<std::uint8_t> tiled(static_cast<std::size_t>(plan.tiled_size), 0);
    std::vector<std::uint8_t> back(static_cast<std::size_t>(plan.tight_size), 0);
    std::string swz_err;
    bool rt = swizzle_gnm_texture(plan, tight.data(), tight.size(), tiled.data(),
                                  tiled.size(), &swz_err) &&
              unswizzle_gnm_texture(plan, tiled.data(), tiled.size(), back.data(),
                                    back.size(), &swz_err) &&
              std::memcmp(tight.data(), back.data(), tight.size()) == 0;
    const std::uint64_t tight_fnv = gnm_fnv1a64(tight.data(), tight.size());
    const std::uint64_t tiled_fnv = gnm_fnv1a64(tiled.data(), tiled.size());
    std::cout << id << "\t1\t" << plan.tight_size << "\t" << plan.tiled_size << "\t"
              << (rt ? 1 : 0) << "\t" << hex64(tight_fnv) << "\t" << hex64(tiled_fnv)
              << "\n";
    if (!rt) {
      all_ok = false;
    }
  }
  return all_ok ? 0 : 1;
}
