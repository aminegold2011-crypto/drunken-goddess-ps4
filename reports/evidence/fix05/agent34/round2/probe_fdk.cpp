#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
#include "video/mp4_demuxer.h"
extern "C" {
#include "aacdecoder_lib.h"
}

static const char* rcName(AAC_DECODER_ERROR e) {
  switch (e) {
    case AAC_DEC_OK: return "OK";
    case AAC_DEC_OUT_OF_MEMORY: return "OUT_OF_MEMORY";
    case AAC_DEC_UNKNOWN: return "UNKNOWN";
    case AAC_DEC_TRANSPORT_SYNC_ERROR: return "TRANSPORT_SYNC_ERROR";
    case AAC_DEC_NOT_ENOUGH_BITS: return "NOT_ENOUGH_BITS";
    case AAC_DEC_INVALID_HANDLE: return "INVALID_HANDLE";
    case AAC_DEC_UNSUPPORTED_AOT: return "UNSUPPORTED_AOT";
    case AAC_DEC_UNSUPPORTED_FORMAT: return "UNSUPPORTED_FORMAT";
    case AAC_DEC_PARSE_ERROR: return "PARSE_ERROR";
    case AAC_DEC_DECODE_FRAME_ERROR: return "DECODE_FRAME_ERROR";
    case AAC_DEC_CRC_ERROR: return "CRC_ERROR";
    case AAC_DEC_UNSUPPORTED_CHANNELCONFIG: return "UNSUPPORTED_CHANNELCONFIG";
    case AAC_DEC_UNSUPPORTED_SAMPLINGRATE: return "UNSUPPORTED_SAMPLINGRATE";
    case AAC_DEC_OUTPUT_BUFFER_TOO_SMALL: return "OUTPUT_BUFFER_TOO_SMALL";
    case AAC_DEC_INVALID_CODE_BOOK: return "INVALID_CODE_BOOK";
    case AAC_DEC_UNSUPPORTED_PREDICTION: return "UNSUPPORTED_PREDICTION";
    case AAC_DEC_TNS_READ_ERROR: return "TNS_READ_ERROR";
    case AAC_DEC_RVLC_ERROR: return "RVLC_ERROR";
    case AAC_DEC_UNSUPPORTED_EXTENSION_PAYLOAD: return "UNSUPPORTED_EXTENSION_PAYLOAD";
    default: return "OTHER";
  }
}

struct Fdk {
  HANDLE_AACDECODER h = nullptr;
  std::vector<int16_t> pcm;
  bool open(const std::vector<uint8_t>& asc) {
    h = aacDecoder_Open(TT_MP4_RAW, 1);
    if (!h) return false;
    aacDecoder_SetParam(h, AAC_PCM_LIMITER_ENABLE, 0);
    UCHAR* p = const_cast<UCHAR*>(asc.data());
    UINT len = (UINT)asc.size();
    if (aacDecoder_ConfigRaw(h, &p, &len) != AAC_DEC_OK) return false;
    pcm.assign(2048 * 8, 0);
    return true;
  }
  void reopen(const std::vector<uint8_t>& asc) { if (h) aacDecoder_Close(h); h = nullptr; open(asc); }
  const char* feedOne(const uint8_t* d, uint32_t n) {
    UCHAR* p = const_cast<UCHAR*>(d);
    UINT len = n, valid = n;
    AAC_DECODER_ERROR frc = aacDecoder_Fill(h, &p, &len, &valid);
    static char buf[160];
    if (frc != AAC_DEC_OK) { snprintf(buf, sizeof(buf), "fill=%s valid=%u", rcName(frc), valid); return buf; }
    AAC_DECODER_ERROR drc = aacDecoder_DecodeFrame(h, pcm.data(), (INT)pcm.size(), 0);
    snprintf(buf, sizeof(buf), "fill=OK valid=%u dec=%s", valid, rcName(drc));
    return buf;
  }
};

int main(int argc, char** argv) {
  dg::video::Mp4Demuxer demux;
  std::string error;
  if (!demux.openFile(argv[1], &error)) { printf("open: %s\n", error.c_str()); return 1; }
  auto asc = demux.audio().audioSpecificConfig;
  std::vector<std::vector<uint8_t>> aus(10);
  for (int i = 0; i < 10; ++i) demux.readAudioSample(i, &aus[i], &error);

  // warm decoder to AU4 state
  auto warm = [&](Fdk& f) {
    f.open(asc);
    for (int i = 0; i < 4; ++i) f.feedOne(aus[i].data(), (uint32_t)aus[i].size());
  };

  // 1. half AU4 on fresh decoder state after AU0..3
  {
    Fdk f; warm(f);
    uint32_t h = (uint32_t)aus[4].size() / 2;
    printf("half-AU4 first piece (%u): %s\n", h, f.feedOne(aus[4].data(), h));
    // now what happens on second piece without reopen?
    printf("half-AU4 second piece (no reopen): %s\n", f.feedOne(aus[4].data() + h, (uint32_t)aus[4].size() - h));
  }
  // 2. truncated AU (80%)
  {
    Fdk f; warm(f);
    uint32_t cut = (uint32_t)aus[4].size() * 4 / 5;
    printf("truncated-AU4 (80%%): %s\n", f.feedOne(aus[4].data(), cut));
    printf("then valid AU5 (same handle): %s\n", f.feedOne(aus[5].data(), (uint32_t)aus[5].size()));
  }
  // 3. bit-flipped AU4 variants: flip at different positions
  for (int pos : {0, 1, 2, 4, 10, 100, 300, 500}) {
    Fdk f; warm(f);
    std::vector<uint8_t> bad = aus[4];
    if (pos < (int)bad.size()) bad[pos] ^= 0x5A;
    printf("bitflip pos %d: %s\n", pos, f.feedOne(bad.data(), (uint32_t)bad.size()));
  }
  // 4. all-zero AU, all-0xFF AU
  {
    Fdk f; warm(f);
    std::vector<uint8_t> z(850, 0);
    printf("zeros 850: %s\n", f.feedOne(z.data(), 850));
  }
  {
    Fdk f; warm(f);
    std::vector<uint8_t> z(850, 0xFF);
    printf("ff 850: %s\n", f.feedOne(z.data(), 850));
  }
  // 5. valid AU + trailing zeros sizes
  for (uint32_t pad : {4u, 100u, 1000u, 10000u, 30000u, 32500u, 40000u}) {
    Fdk f; warm(f);
    std::vector<uint8_t> big = aus[4];
    big.resize(big.size() + pad, 0);
    printf("AU4+%u zeros (%zu): %s\n", pad, big.size(), f.feedOne(big.data(), (uint32_t)big.size()));
  }
  // 6. AU with single trailing zero
  {
    Fdk f; warm(f);
    std::vector<uint8_t> big = aus[4]; big.push_back(0);
    printf("AU4+1 zero: %s\n", f.feedOne(big.data(), (uint32_t)big.size()));
  }
  // 7. full valid AU5 after 32768-byte threshold: AU4+pad 40000 then AU5 same handle
  {
    Fdk f; warm(f);
    std::vector<uint8_t> big = aus[4]; big.resize(big.size() + 40000, 0);
    printf("AU4+40000: %s\n", f.feedOne(big.data(), (uint32_t)big.size()));
    printf("then AU5: %s\n", f.feedOne(aus[5].data(), (uint32_t)aus[5].size()));
  }
  // 8. second AU immediately concatenated inside one Fill buffer (oversized with real AU)
  {
    Fdk f; warm(f);
    std::vector<uint8_t> cat = aus[4];
    cat.insert(cat.end(), aus[5].begin(), aus[5].end());
    printf("AU4+AU5 concatenated: %s\n", f.feedOne(cat.data(), (uint32_t)cat.size()));
    printf("then AU6: %s\n", f.feedOne(aus[6].data(), (uint32_t)aus[6].size()));
  }
  return 0;
}
