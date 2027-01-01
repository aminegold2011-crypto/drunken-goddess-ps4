// fix05 helper (agent-47 round 2): wrapper + direct FDK edge-case probe.
#include "aac_decoder.h"
#include "mp4_demuxer.h"
#include "aacdecoder_lib.h"

#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

using dg::video::AacDecodeStatus;
using dg::video::AacDecoder;
using dg::video::AacDecoderInfo;
using dg::video::Mp4Demuxer;

static const char* rcName(int rc) {
  switch (rc) {
    case AAC_DEC_OK: return "OK(0)";
    case AAC_DEC_OUT_OF_MEMORY: return "OUT_OF_MEMORY(2)";
    case AAC_DEC_UNKNOWN: return "UNKNOWN(5)";
    case AAC_DEC_TRANSPORT_SYNC_ERROR: return "TRANSPORT_SYNC_ERROR(0x1001)";
    case AAC_DEC_NOT_ENOUGH_BITS: return "NOT_ENOUGH_BITS(0x1002)";
    case AAC_DEC_UNSUPPORTED_AOT: return "UNSUPPORTED_AOT(0x2002)";
    case AAC_DEC_UNSUPPORTED_FORMAT: return "UNSUPPORTED_FORMAT(0x2003)";
    case AAC_DEC_PARSE_ERROR: return "PARSE_ERROR(0x4002)";
    case AAC_DEC_DECODE_FRAME_ERROR: return "DECODE_FRAME_ERROR(0x4004)";
    case AAC_DEC_INVALID_CODE_BOOK: return "INVALID_CODE_BOOK(0x4006)";
    case AAC_DEC_OUTPUT_BUFFER_TOO_SMALL: return "OUTPUT_BUFFER_TOO_SMALL(0x200c)";
    default: { static char b[48]; std::snprintf(b, sizeof(b), "OTHER(%d/0x%x)", rc, rc); return b; }
  }
}

int main() {
  const char* logoPath =
      "C:/dgps4-a47/work/fix05/original_movies/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/Logo/T_PRERENDER_OP_EN.mp4";
  Mp4Demuxer demux;
  std::string err;
  if (!demux.openFile(logoPath, &err)) { std::printf("open: %s\n", err.c_str()); return 1; }
  const auto& asc = demux.audio().audioSpecificConfig;
  std::vector<std::vector<uint8_t>> aus;
  for (uint32_t i = 0; i < 6; ++i) {
    std::vector<uint8_t> v;
    demux.readAudioSample(i, &v, &err);
    aus.push_back(v);
  }
  const uint32_t count = demux.audio().sampleCount;

  std::printf("== 1. ConfigRaw return codes (direct FDK) ==\n");
  struct AscCase { const char* name; std::vector<uint8_t> asc; };
  std::vector<AscCase> cases = {
      {"empty", {}}, {"one_byte_0x10", {0x10}}, {"one_byte_0x11", {0x11}},
      {"ff_ff", {0xff, 0xff}}, {"00_00", {0x00, 0x00}},
      {"1190", {0x11, 0x90}}, {"1190_00", {0x11, 0x90, 0x00}},
      {"1188_mono", {0x11, 0x88}}, {"1190_ff", {0x11, 0x90, 0xff}}};
  for (auto& c : cases) {
    HANDLE_AACDECODER h = aacDecoder_Open(TT_MP4_RAW, 1);
    UCHAR* p = const_cast<UCHAR*>(c.asc.data());
    UINT n = (UINT)c.asc.size();
    int rc = aacDecoder_ConfigRaw(h, &p, &n);
    const CStreamInfo* si = aacDecoder_GetStreamInfo(h);
    std::printf("  %-16s rc=%s bytesRemaining=%u si_sr=%d si_ch=%d si_fs=%d si_delay=%u\n",
                c.name, rcName(rc), n, si ? si->sampleRate : -1, si ? si->numChannels : -1,
                si ? si->frameSize : -1, si ? si->outputDelay : 999);
    aacDecoder_Close(h);
  }

  std::printf("== 2. Direct FDK fresh split AU2 ==\n");
  {
    HANDLE_AACDECODER h = aacDecoder_Open(TT_MP4_RAW, 1);
    aacDecoder_SetParam(h, AAC_PCM_LIMITER_ENABLE, 0);
    UCHAR* ap = const_cast<UCHAR*>(asc.data()); UINT an = (UINT)asc.size();
    aacDecoder_ConfigRaw(h, &ap, &an);
    std::vector<int16_t> out(4096, 0);
    const auto& au = aus[2];
    UINT half = (UINT)au.size() / 2;
    UCHAR* ip = const_cast<UCHAR*>(au.data()); UINT il = half; UINT bv = half;
    int frc = aacDecoder_Fill(h, &ip, &il, &bv);
    int rc1 = aacDecoder_DecodeFrame(h, out.data(), 4096, 0);
    std::printf("  half=%u fill=%s bytesValid=%u decode1=%s\n", half, rcName(frc), bv, rcName(rc1));
    UCHAR* ip2 = const_cast<UCHAR*>(au.data()) + half; UINT il2 = (UINT)au.size() - half; UINT bv2 = il2;
    int frc2 = aacDecoder_Fill(h, &ip2, &il2, &bv2);
    int rc2 = aacDecoder_DecodeFrame(h, out.data(), 4096, 0);
    std::printf("  rest=%u fill=%s bytesValid=%u decode2=%s\n", il2, rcName(frc2), bv2, rcName(rc2));
    aacDecoder_Close(h);
  }
  std::printf("== 2b. Direct FDK primed split AU2 ==\n");
  {
    HANDLE_AACDECODER h = aacDecoder_Open(TT_MP4_RAW, 1);
    aacDecoder_SetParam(h, AAC_PCM_LIMITER_ENABLE, 0);
    UCHAR* ap = const_cast<UCHAR*>(asc.data()); UINT an = (UINT)asc.size();
    aacDecoder_ConfigRaw(h, &ap, &an);
    std::vector<int16_t> out(4096, 0);
    for (int i = 0; i < 2; ++i) {
      UCHAR* ip = const_cast<UCHAR*>(aus[i].data()); UINT il = (UINT)aus[i].size(); UINT bv = il;
      aacDecoder_Fill(h, &ip, &il, &bv);
      aacDecoder_DecodeFrame(h, out.data(), 4096, 0);
    }
    const auto& au = aus[2];
    UINT half = (UINT)au.size() / 2;
    UCHAR* ip = const_cast<UCHAR*>(au.data()); UINT il = half; UINT bv = half;
    aacDecoder_Fill(h, &ip, &il, &bv);
    int rc1 = aacDecoder_DecodeFrame(h, out.data(), 4096, 0);
    int rc1b = aacDecoder_DecodeFrame(h, out.data(), 4096, 0);
    std::printf("  half decode1=%s decodeAgain(no fill)=%s\n", rcName(rc1), rcName(rc1b));
    UCHAR* ip2 = const_cast<UCHAR*>(au.data()) + half; UINT il2 = (UINT)au.size() - half; UINT bv2 = il2;
    aacDecoder_Fill(h, &ip2, &il2, &bv2);
    int rc2 = aacDecoder_DecodeFrame(h, out.data(), 4096, 0);
    std::printf("  rest decode2=%s\n", rcName(rc2));
    aacDecoder_Close(h);
  }

  std::printf("== 3. Owner wrapper fresh split AU2 ==\n");
  {
    AacDecoder d;
    std::string e;
    d.open(asc, &e);
    std::vector<int16_t> out(2048 * 2);
    const auto& au = aus[2];
    uint32_t half = (uint32_t)au.size() / 2;
    AacDecodeStatus s1 = d.decodeAccessUnit(au.data(), half, out.data(), 1024);
    std::printf("  first half: ok=%d needMore=%d frames=%u err=%s\n", s1.ok, s1.needMoreInput, s1.frames, s1.error.c_str());
    AacDecodeStatus s2 = d.decodeAccessUnit(au.data() + half, (uint32_t)au.size() - half, out.data(), 1024);
    std::printf("  second half: ok=%d needMore=%d frames=%u err=%s\n", s2.ok, s2.needMoreInput, s2.frames, s2.error.c_str());
  }

  std::printf("== 4. Owner wrapper full logo decode + per-call flush ==\n");
  {
    AacDecoder d;
    std::string e;
    const bool opened = d.open(asc, &e);
    std::printf("  open=%d info_before: sr=%u ch=%u fs=%u delay=%u\n", opened,
                d.info().sampleRate, d.info().channels, d.info().frameSize, d.info().outputDelay);
    std::vector<int16_t> out(1024 * 2);
    uint32_t okCount = 0, errors = 0;
    for (uint32_t i = 0; i < count; ++i) {
      const uint8_t* p = nullptr; uint32_t n = 0; std::string ae;
      demux.audioSampleData(i, &p, &n, &ae);
      AacDecodeStatus st = d.decodeAccessUnit(p, n, out.data(), 1024);
      if (st.ok) ++okCount; else { ++errors; if (errors < 3) std::printf("  err au%u: %s\n", i, st.error.c_str()); }
    }
    std::printf("  decoded ok=%u errors=%u info_after: sr=%u ch=%u delay=%u\n", okCount, errors,
                d.info().sampleRate, d.info().channels, d.info().outputDelay);
    std::vector<int16_t> fbuf(1024 * 2);
    for (int call = 0; call < 18; ++call) {
      uint32_t fw = 0; std::string fe;
      const bool r = d.flush(fbuf.data(), 1024, 1, &fw, &fe);
      int peak = 0, nz = 0;
      for (size_t i = 0; i < (size_t)fw * 2; ++i) { int a = fbuf[i] < 0 ? -fbuf[i] : fbuf[i]; if (a > peak) peak = a; if (fbuf[i]) ++nz; }
      std::printf("  flush%d returned=%d frames=%u peak=%d nonzero=%d err=%s\n", call, r, fw, peak, nz, fe.c_str());
    }
  }

  std::printf("== 5. Owner wrapper info() on mono/odd ASC before decode ==\n");
  {
    AacDecoder d; std::string e;
    for (auto& c : cases) {
      bool ok = d.open(c.asc, &e);
      AacDecoderInfo inf = d.info();
      std::printf("  %-16s open=%d err=%-55s sr=%u ch=%u fs=%u\n", c.name, ok, e.c_str(),
                  inf.sampleRate, inf.channels, inf.frameSize);
      e.clear();
    }
  }

  std::printf("== 6. Owner wrapper truncated AU (1 byte) then full AU ==\n");
  {
    AacDecoder d; std::string e; d.open(asc, &e);
    std::vector<int16_t> out(2048 * 2);
    uint8_t one = aus[0][0];
    AacDecodeStatus s1 = d.decodeAccessUnit(&one, 1, out.data(), 1024);
    std::printf("  1-byte: ok=%d needMore=%d err=%s\n", s1.ok, s1.needMoreInput, s1.error.c_str());
    AacDecodeStatus s2 = d.decodeAccessUnit(aus[0].data(), (uint32_t)aus[0].size(), out.data(), 1024);
    std::printf("  next full AU0: ok=%d needMore=%d frames=%u err=%s\n", s2.ok, s2.needMoreInput, s2.frames, s2.error.c_str());
  }
  return 0;
}
