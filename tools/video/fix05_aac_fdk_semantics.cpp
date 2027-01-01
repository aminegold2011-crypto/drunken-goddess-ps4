// fix05 helper (agent-47 round 2): direct FDK-AAC v2.0.3 semantics probe.
// Reads an MP4 with the owner's demuxer only to extract the ASC and access
// units, then drives libfdk-aac directly to determine exact return codes and
// flush behaviour (independent of the owner's wrapper).
//
// Build: g++ -std=c++17 -O2 -I<snapshot>/src/video -I<fdk>/libAACdec/include
//        -I<fdk>/libSYS/include tools/video/fix05_aac_fdk_semantics.cpp
//        <owner_build>/dg_video/libdg_video.a libfdk-aac-dec.a -o fdk_sem.exe

#include "mp4_demuxer.h"
#include "aacdecoder_lib.h"

#include <cstdio>
#include <cstdint>
#include <string>
#include <vector>

using dg::video::Mp4Demuxer;

static const char* rcName(int rc) {
  switch (rc) {
    case AAC_DEC_OK: return "OK(0)";
    case AAC_DEC_OUT_OF_MEMORY: return "OUT_OF_MEMORY(2)";
    case AAC_DEC_UNKNOWN: return "UNKNOWN(5)";
    case AAC_DEC_TRANSPORT_SYNC_ERROR: return "TRANSPORT_SYNC_ERROR(0x1001)";
    case AAC_DEC_NOT_ENOUGH_BITS: return "NOT_ENOUGH_BITS(0x1002)";
    case AAC_DEC_PARSE_ERROR: return "PARSE_ERROR(0x4002)";
    case AAC_DEC_DECODE_FRAME_ERROR: return "DECODE_FRAME_ERROR(0x4004)";
    default: { static char b[32]; std::snprintf(b, sizeof(b), "OTHER(%d/0x%x)", rc, rc); return b; }
  }
}

static HANDLE_AACDECODER openDec(const std::vector<uint8_t>& asc, bool limiter) {
  HANDLE_AACDECODER h = aacDecoder_Open(TT_MP4_RAW, 1);
  if (!h) return nullptr;
  if (!limiter) aacDecoder_SetParam(h, AAC_PCM_LIMITER_ENABLE, 0);
  UCHAR* p = const_cast<UCHAR*>(asc.data());
  UINT n = static_cast<UINT>(asc.size());
  AAC_DECODER_ERROR rc = aacDecoder_ConfigRaw(h, &p, &n);
  if (rc != AAC_DEC_OK) { std::printf("ConfigRaw rc=%d %s\n", rc, rcName(rc)); aacDecoder_Close(h); return nullptr; }
  return h;
}

static int fillDecode(HANDLE_AACDECODER h, const uint8_t* d, uint32_t n,
                      int16_t* out, uint32_t outFrames, uint32_t flags,
                      uint32_t* bytesValidOut = nullptr, bool decode = true) {
  UCHAR* ip = const_cast<UCHAR*>(d);
  UINT il = n, bv = n;
  AAC_DECODER_ERROR frc = aacDecoder_Fill(h, &ip, &il, &bv);
  if (bytesValidOut) *bytesValidOut = bv;
  if (frc != AAC_DEC_OK) { std::printf("  Fill rc=%d %s\n", frc, rcName(frc)); return frc; }
  if (!decode) return AAC_DEC_OK;
  AAC_DECODER_ERROR rc = aacDecoder_DecodeFrame(h, out,
      static_cast<INT>(outFrames * 2), static_cast<INT>(flags));
  return rc;
}

int main(int argc, char** argv) {
  const std::string path = argc > 1 ? argv[1]
      : "C:/dgps4-a47/work/fix05/original_movies/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/Logo/T_PRERENDER_OP_EN.mp4";
  Mp4Demuxer demux;
  std::string err;
  if (!demux.openFile(path, &err)) { std::printf("open failed: %s\n", err.c_str()); return 1; }
  const auto& asc = demux.audio().audioSpecificConfig;
  const uint32_t count = demux.audio().sampleCount;
  std::printf("file=%s asc_len=%zu count=%u\n", path.c_str(), asc.size(), count);
  std::vector<std::vector<uint8_t>> aus;
  for (uint32_t i = 0; i < count && i < 8; ++i) {
    std::vector<uint8_t> v; std::string e;
    if (!demux.readAudioSample(i, &v, &e)) { std::printf("read %u: %s\n", i, e.c_str()); break; }
    aus.push_back(std::move(v));
  }
  std::printf("au sizes:"); for (auto& a : aus) std::printf(" %zu", a.size()); std::printf("\n");

  std::vector<int16_t> out(2048 * 2, 0);

  // Experiment 1: full AUs, record rc and per-call flush results.
  {
    HANDLE_AACDECODER h = openDec(asc, false);
    const CStreamInfo* si = aacDecoder_GetStreamInfo(h);
    std::printf("[exp1] after open: sr=%d ch=%d fs=%d delay=%d\n", si->sampleRate, si->numChannels, si->frameSize, si->outputDelay);
    for (size_t i = 0; i < aus.size(); ++i) {
      uint32_t bv = 999;
      int rc = fillDecode(h, aus[i].data(), (uint32_t)aus[i].size(), out.data(), 1024, 0, &bv);
      si = aacDecoder_GetStreamInfo(h);
      int peak = 0; for (int j = 0; j < 1024 * 2; ++j) { int a = out[j] < 0 ? -out[j] : out[j]; if (a > peak) peak = a; }
      std::printf("[exp1] au%zu fillBytesValid=%u decode=%s sr=%d ch=%d fs=%d delay=%d peak=%d\n", i, bv, rcName(rc), si->sampleRate, si->numChannels, si->frameSize, si->outputDelay, peak);
    }
    for (int call = 0; call < 5; ++call) {
      std::fill(out.begin(), out.end(), 0);
      const CStreamInfo* s2 = aacDecoder_GetStreamInfo(h);
      int rc = aacDecoder_DecodeFrame(h, out.data(), 2048, AACDEC_FLUSH);
      int peak = 0, nz = 0; for (int j = 0; j < 1024 * 2; ++j) { int a = out[j] < 0 ? -out[j] : out[j]; if (a > peak) peak = a; if (out[j]) ++nz; }
      s2 = aacDecoder_GetStreamInfo(h);
      std::printf("[exp1] flush call%d rc=%s peak=%d nonzero=%d outDelay=%d\n", call, rcName(rc), peak, nz, s2->outputDelay);
    }
    aacDecoder_Close(h);
  }

  // Experiment 2: split AU #2 in half.
  {
    HANDLE_AACDECODER h = openDec(asc, false);
    std::vector<int16_t> tmp(2048 * 2, 0);
    for (int i = 0; i < 2; ++i) fillDecode(h, aus[i].data(), (uint32_t)aus[i].size(), tmp.data(), 1024, 0);
    const auto& au = aus[2];
    uint32_t half = (uint32_t)au.size() / 2;
    uint32_t bv = 999;
    int rc1 = fillDecode(h, au.data(), half, out.data(), 1024, 0, &bv);
    std::printf("[exp2] half fill=%u bytesValid=%u decode1=%s\n", half, bv, rcName(rc1));
    // Second DecodeFrame without new input first.
    std::fill(out.begin(), out.end(), 0);
    int rc1b = aacDecoder_DecodeFrame(h, out.data(), 2048, 0);
    std::printf("[exp2] decode again without fill=%s\n", rcName(rc1b));
    uint32_t bv2 = 999;
    int rc2 = fillDecode(h, au.data() + half, (uint32_t)au.size() - half, out.data(), 1024, 0, &bv2);
    std::printf("[exp2] second half fill=%zu bytesValid=%u decode2=%s\n", au.size() - half, bv2, rcName(rc2));
    const CStreamInfo* si = aacDecoder_GetStreamInfo(h);
    std::printf("[exp2] state sr=%d ch=%d delay=%d\n", si->sampleRate, si->numChannels, si->outputDelay);
    aacDecoder_Close(h);
  }

  // Experiment 3: garbage AU then valid AU vs fresh-valid baseline.
  {
    const uint8_t junk[8] = {0xff, 0xff, 0xff, 0xff, 0, 1, 2, 3};
    HANDLE_AACDECODER h = openDec(asc, false);
    std::vector<int16_t> j(2048 * 2, 0);
    uint32_t bv = 999;
    int rcj = fillDecode(h, junk, sizeof(junk), j.data(), 1024, 0, &bv);
    std::printf("[exp3] junk decode=%s bytesValid=%u\n", rcName(rcj), bv);
    std::fill(out.begin(), out.end(), 0);
    int rca = fillDecode(h, aus[2].data(), (uint32_t)aus[2].size(), out.data(), 1024, 0);
    const CStreamInfo* si = aacDecoder_GetStreamInfo(h);
    std::printf("[exp3] validAfterJunk=%s sr=%d ch=%d delay=%d\n", rcName(rca), si->sampleRate, si->numChannels, si->outputDelay);
    aacDecoder_Close(h);
  }

  // Experiment 4: fresh decoder valid AU #2 as first AU (baseline for exp3).
  {
    HANDLE_AACDECODER h = openDec(asc, false);
    int rc = fillDecode(h, aus[2].data(), (uint32_t)aus[2].size(), out.data(), 1024, 0);
    std::printf("[exp4] fresh au2=%s\n", rcName(rc));
    aacDecoder_Close(h);
  }

  // Experiment 5: DecodeFrame output buffer exactly 1024 frames.
  {
    HANDLE_AACDECODER h = openDec(asc, false);
    int rc = fillDecode(h, aus[0].data(), (uint32_t)aus[0].size(), out.data(), 1024, 0);
    std::printf("[exp5] decode with 1024-frame buffer=%s\n", rcName(rc));
    int rcSmall = fillDecode(h, aus[1].data(), (uint32_t)aus[1].size(), out.data(), 512, 0);
    std::printf("[exp5] decode with 512-frame buffer=%s\n", rcName(rcSmall));
    aacDecoder_Close(h);
  }

  // Experiment 6: flush on fresh decoder (no decode yet).
  {
    HANDLE_AACDECODER h = openDec(asc, false);
    int rc = aacDecoder_DecodeFrame(h, out.data(), 2048, AACDEC_FLUSH);
    std::printf("[exp6] fresh flush=%s\n", rcName(rc));
    aacDecoder_Close(h);
  }
  return 0;
}


