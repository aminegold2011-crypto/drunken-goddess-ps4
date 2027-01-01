// fix05 helper (agent-47 round 2): dump direct FDK AAC output + flush frames
// for the first N access units of the logo to characterise FDK flush/delay.
#include "mp4_demuxer.h"
#include "aacdecoder_lib.h"

#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>

using dg::video::Mp4Demuxer;

int main(int argc, char** argv) {
  if (argc < 4) { std::fprintf(stderr, "usage: %s <logo.mp4> <N> <outprefix>\n", argv[0]); return 2; }
  const int N = std::atoi(argv[2]);
  const std::string prefix = argv[3];
  Mp4Demuxer demux;
  std::string err;
  if (!demux.openFile(argv[1], &err)) { std::printf("open: %s\n", err.c_str()); return 1; }
  const auto& asc = demux.audio().audioSpecificConfig;
  HANDLE_AACDECODER h = aacDecoder_Open(TT_MP4_RAW, 1);
  if (!h) return 1;
  aacDecoder_SetParam(h, AAC_PCM_LIMITER_ENABLE, 0);
  UCHAR* ap = const_cast<UCHAR*>(asc.data());
  UINT an = (UINT)asc.size();
  if (aacDecoder_ConfigRaw(h, &ap, &an) != AAC_DEC_OK) return 1;
  std::vector<int16_t> out(2048 * 2, 0);
  std::FILE* f = std::fopen((prefix + "_raw.pcm").c_str(), "wb");
  const int count = (int)demux.audio().sampleCount;
  const int n = N <= 0 || N > count ? count : N;
  for (int i = 0; i < n; ++i) {
    const uint8_t* p = nullptr; uint32_t sz = 0;
    demux.audioSampleData((uint32_t)i, &p, &sz, &err);
    UCHAR* ip = const_cast<UCHAR*>(p); UINT il = sz; UINT bv = sz;
    AAC_DECODER_ERROR frc = aacDecoder_Fill(h, &ip, &il, &bv);
    AAC_DECODER_ERROR rc = aacDecoder_DecodeFrame(h, out.data(), 2048, 0);
    if (frc != AAC_DEC_OK || rc != AAC_DEC_OK) {
      std::printf("au%d fill=%d decode=%d\n", i, (int)frc, (int)rc);
      continue;
    }
    std::fwrite(out.data(), sizeof(int16_t), 2048, f);
  }
  std::fclose(f);
  std::FILE* ff = std::fopen((prefix + "_flush.pcm").c_str(), "wb");
  for (int call = 0; call < 6; ++call) {
    std::fill(out.begin(), out.end(), 0);
    AAC_DECODER_ERROR rc = aacDecoder_DecodeFrame(h, out.data(), 2048, AACDEC_FLUSH);
    int peak = 0, nz = 0;
    for (int i = 0; i < 2048; ++i) { int a = out[i] < 0 ? -out[i] : out[i]; if (a > peak) peak = a; if (out[i]) ++nz; }
    std::printf("N=%d flush%d rc=%d peak=%d nonzero=%d\n", n, call, (int)rc, peak, nz);
    if (rc == AAC_DEC_OK) std::fwrite(out.data(), sizeof(int16_t), 2048, ff);
  }
  std::fclose(ff);
  aacDecoder_Close(h);
  return 0;
}
