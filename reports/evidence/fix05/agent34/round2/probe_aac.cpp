#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
#include "video/aac_decoder.h"
#include "video/mp4_demuxer.h"

using namespace dg::video;

static void hex64(uint64_t v) {
  for (int i = 15; i >= 0; --i) putchar("0123456789abcdef"[(v >> (i * 4)) & 0xf]);
}

int main(int argc, char** argv) {
  if (argc < 2) return 2;
  Mp4Demuxer demux;
  std::string error;
  if (!demux.openFile(argv[1], &error)) { printf("demux open failed: %s\n", error.c_str()); return 1; }
  auto asc = demux.audio().audioSpecificConfig;
  auto& samples = demux.audioSamples();
  printf("samples=%zu asc0=%02x%02x\n", samples.size(), asc.size() > 0 ? asc[0] : 0, asc.size() > 1 ? asc[1] : 0);
  const uint32_t N = static_cast<uint32_t>(samples.size());
  std::vector<std::vector<uint8_t>> aus(N);
  for (uint32_t i = 0; i < N; ++i) demux.readAudioSample(i, &aus[i], &error);
  std::vector<int16_t> pcm(2048 * 8);

  // Reference first 12 AUs
  std::vector<std::vector<int16_t>> ref(12);
  {
    AacDecoder d; if (!d.open(asc, &error)) { printf("open: %s\n", error.c_str()); return 1; }
    for (uint32_t i = 0; i < 12 && i < N; ++i) {
      auto st = d.decodeAccessUnit(aus[i].data(), (uint32_t)aus[i].size(), pcm.data(), 2048);
      if (!st.ok) { printf("ref AU %u failed: %s\n", i, st.error.c_str()); return 1; }
      ref[i].assign(pcm.begin(), pcm.begin() + 1024 * 2);
    }
  }

  // Scenario A: corrupt AU between valid AUs.
  {
    AacDecoder d; d.open(asc, &error);
    std::vector<int16_t> scratch(2048 * 8, 0);
    for (uint32_t i = 0; i < 4; ++i) { auto st = d.decodeAccessUnit(aus[i].data(), (uint32_t)aus[i].size(), scratch.data(), 2048); if (!st.ok) printf("A pre %u fail\n", i); }
    // corrupt AU4: flip bytes at 3 positions
    std::vector<uint8_t> bad = aus[4];
    for (size_t k = 0; k < bad.size(); ++k) if (k % 17 == 0) bad[k] ^= 0xA5;
    auto st = d.decodeAccessUnit(bad.data(), (uint32_t)bad.size(), scratch.data(), 2048);
    printf("A corrupt AU4: ok=%d needMore=%d frames=%u err='%s'\n", st.ok, st.needMoreInput, st.frames, st.error.c_str());
    for (uint32_t i = 5; i < 12 && i < N; ++i) {
      std::fill(scratch.begin(), scratch.end(), 0);
      auto s = d.decodeAccessUnit(aus[i].data(), (uint32_t)aus[i].size(), scratch.data(), 2048);
      bool same = s.ok && std::memcmp(scratch.data(), ref[i].data(), 1024 * 2 * sizeof(int16_t)) == 0;
      printf("A valid AU%u: ok=%d needMore=%d frames=%u same=%d err='%s'\n", i, s.ok, s.needMoreInput, s.frames, same, s.error.c_str());
    }
  }

  // Scenario B: truncated AU (cut 20% off tail) then valid AUs.
  {
    AacDecoder d; d.open(asc, &error);
    std::vector<int16_t> scratch(2048 * 8, 0);
    for (uint32_t i = 0; i < 4; ++i) d.decodeAccessUnit(aus[i].data(), (uint32_t)aus[i].size(), scratch.data(), 2048);
    uint32_t cut = (uint32_t)aus[4].size() * 4 / 5;
    auto st = d.decodeAccessUnit(aus[4].data(), cut, scratch.data(), 2048);
    printf("B truncated AU4 (%u/%zu): ok=%d needMore=%d frames=%u err='%s'\n", cut, aus[4].size(), st.ok, st.needMoreInput, st.frames, st.error.c_str());
    for (uint32_t i = 5; i < 12 && i < N; ++i) {
      std::fill(scratch.begin(), scratch.end(), 0);
      auto s = d.decodeAccessUnit(aus[i].data(), (uint32_t)aus[i].size(), scratch.data(), 2048);
      bool same = s.ok && std::memcmp(scratch.data(), ref[i].data(), 1024 * 2 * sizeof(int16_t)) == 0;
      printf("B valid AU%u: ok=%d needMore=%d frames=%u same=%d err='%s'\n", i, s.ok, s.needMoreInput, s.frames, same, s.error.c_str());
    }
  }

  // Scenario C: oversized AU (valid AU5 + zero padding to various sizes).
  for (uint32_t pad : {1000u, 10000u, 30000u, 40000u, 100000u}) {
    AacDecoder d; d.open(asc, &error);
    std::vector<int16_t> scratch(2048 * 8, 0);
    for (uint32_t i = 0; i < 5; ++i) d.decodeAccessUnit(aus[i].data(), (uint32_t)aus[i].size(), scratch.data(), 2048);
    std::vector<uint8_t> big = aus[5];
    big.resize(big.size() + pad, 0);
    auto st = d.decodeAccessUnit(big.data(), (uint32_t)big.size(), scratch.data(), 2048);
    bool same = st.ok && std::memcmp(scratch.data(), ref[5].data(), 1024 * 2 * sizeof(int16_t)) == 0;
    printf("C oversized AU5+%u (%zu bytes): ok=%d needMore=%d frames=%u same=%d err='%s'\n", pad, big.size(), st.ok, st.needMoreInput, st.frames, same, st.error.c_str());
    // next valid AU6
    std::fill(scratch.begin(), scratch.end(), 0);
    auto s6 = d.decodeAccessUnit(aus[6].data(), (uint32_t)aus[6].size(), scratch.data(), 2048);
    bool same6 = s6.ok && std::memcmp(scratch.data(), ref[6].data(), 1024 * 2 * sizeof(int16_t)) == 0;
    printf("   then AU6: ok=%d needMore=%d same=%d err='%s'\n", s6.ok, s6.needMoreInput, same6, s6.error.c_str());
  }

  // Scenario D: output buffer capacity exactly 1024 frames per channel but with
  // pointer sized only 1024*2? Caller contract check: maxFramesPerChannel semantics.
  {
    AacDecoder d; d.open(asc, &error);
    std::vector<int16_t> small(1024 * 2);
    auto st = d.decodeAccessUnit(aus[0].data(), (uint32_t)aus[0].size(), small.data(), 1024);
    printf("D maxFrames=1024: ok=%d frames=%u err='%s'\n", st.ok, st.frames, st.error.c_str());
  }
  return 0;
}
