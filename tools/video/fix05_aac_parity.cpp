// fix05 helper (agent-47 round 2): independent AAC-LC decode parity probe.
//
// Parses the audio track (mp4a/esds AudioSpecificConfig + stbl sample tables +
// elst) of an ISO-BMFF MP4 directly (no dependency on the repo demuxer), then
// decodes every AAC access unit with FDK-AAC v2.0.3 and writes the raw
// interleaved S16LE PCM for comparison against the FFmpeg reference decode.
//
// Build (host, MinGW):
//   g++ -std=c++17 -O2 -I<fdk>/libAACdec/include -I<fdk>/libSYS/include \
//       -I<fdk>/libFDK/include tools/video/fix05_aac_parity.cpp \
//       libfdk-aac-dec.a -o aac_parity.exe
//
// Usage: aac_parity.exe <input.mp4> <out.pcm>
// Prints a single JSON object to stdout (pcmBytes == 0 when there is no audio
// track, e.g. T_FAM_RULE_CUTIN.mp4).

#include <aacdecoder_lib.h>

#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

namespace {

uint32_t be32(const uint8_t* p) {
  return (uint32_t(p[0]) << 24) | (uint32_t(p[1]) << 16) |
         (uint32_t(p[2]) << 8) | uint32_t(p[3]);
}
uint64_t be64(const uint8_t* p) {
  return (uint64_t(be32(p)) << 32) | uint64_t(be32(p + 4));
}
uint16_t be16(const uint8_t* p) {
  return uint16_t((uint16_t(p[0]) << 8) | uint16_t(p[1]));
}

struct Box {
  uint32_t type = 0;
  size_t payload = 0;  // first byte after box header
  size_t end = 0;      // first byte after box
};

bool fourcc(const Box& b, const char* s) {
  uint32_t t = (uint32_t(uint8_t(s[0])) << 24) | (uint32_t(uint8_t(s[1])) << 16) |
               (uint32_t(uint8_t(s[2])) << 8) | uint32_t(uint8_t(s[3]));
  return b.type == t;
}

bool readBoxes(const uint8_t* d, size_t start, size_t end,
               std::vector<Box>* out, std::string* err) {
  size_t pos = start;
  while (pos + 8 <= end) {
    uint64_t size = be32(d + pos);
    Box b;
    b.type = be32(d + pos + 4);
    size_t header = 8;
    if (size == 1) {
      if (pos + 16 > end) { *err = "largesize truncated"; return false; }
      size = be64(d + pos + 8);
      header = 16;
    } else if (size == 0) {
      size = end - pos;
    }
    if (size < header || pos + size > end) {
      *err = "box size out of range";
      return false;
    }
    b.payload = pos + header;
    b.end = static_cast<size_t>(pos + size);
    out->push_back(b);
    pos += static_cast<size_t>(size);
  }
  return pos == end;
}

const Box* find(const std::vector<Box>& v, const char* name) {
  for (const Box& b : v) {
    if (fourcc(b, name)) return &b;
  }
  return nullptr;
}

std::string hex(const std::vector<uint8_t>& v) {
  static const char* k = "0123456789abcdef";
  std::string s;
  for (uint8_t c : v) { s += k[c >> 4]; s += k[c & 15]; }
  return s;
}

struct Sample {
  uint64_t offset = 0;
  uint32_t size = 0;
  int64_t dts = 0;
  uint32_t duration = 0;
};

struct Track {
  bool present = false;
  uint32_t trackId = 0;
  uint32_t timescale = 0;
  uint32_t sampleCount = 0;
  uint32_t sampleRate = 0;
  uint32_t channels = 0;
  bool hasElst = false;
  int64_t elstMediaTime = 0;
  uint64_t elstSegmentDuration = 0;
  uint64_t mdhdDuration = 0;
  std::vector<uint8_t> asc;
  std::vector<Sample> samples;
};

bool parseTimeHeader(const uint8_t* d, const Box& b, uint8_t* version,
                     uint32_t* timescale, uint64_t* duration) {
  if (b.payload + 4 > b.end) return false;
  *version = d[b.payload];
  if (*version == 0) {
    if (b.payload + 20 > b.end) return false;
    *timescale = be32(d + b.payload + 12);
    *duration = be32(d + b.payload + 16);
  } else {
    if (b.payload + 32 > b.end) return false;
    *timescale = be32(d + b.payload + 20);
    *duration = be64(d + b.payload + 24);
  }
  return true;
}

bool parseElst(const uint8_t* d, const Box& b, Track* t) {
  if (b.payload + 8 > b.end) return false;
  uint8_t version = d[b.payload];
  uint32_t count = be32(d + b.payload + 4);
  size_t p = b.payload + 8;
  if (count == 0) return true;
  if (version == 0) {
    if (p + 12 > b.end) return false;
    t->elstSegmentDuration = be32(d + p);
    t->elstMediaTime = static_cast<int32_t>(be32(d + p + 4));
  } else {
    if (p + 20 > b.end) return false;
    t->elstSegmentDuration = be64(d + p);
    t->elstMediaTime = static_cast<int64_t>(be64(d + p + 8));
  }
  t->hasElst = true;
  return true;
}

// DecoderSpecificInfo (tag 0x05) inside esds.
bool parseEsdsDescriptors(const uint8_t* d, size_t pos, size_t end, int depth,
                          std::vector<uint8_t>* asc) {
  if (depth > 8) return false;
  while (pos < end) {
    uint8_t tag = d[pos++];
    uint32_t len = 0;
    for (int i = 0; i < 4; ++i) {
      if (pos >= end) return false;
      uint8_t c = d[pos++];
      len = (len << 7) | (c & 0x7F);
      if ((c & 0x80) == 0) break;
    }
    if (len > end - pos) return false;
    size_t body = pos;
    size_t next = pos + len;
    if (tag == 0x03) {
      if (len < 3) return false;
      uint8_t flags = d[body + 2];
      size_t q = body + 3;
      if (flags & 0x80) { if (q + 2 > next) return false; q += 2; }
      if (flags & 0x40) { if (q >= next) return false; q += 1 + d[q]; }
      if (flags & 0x20) { if (q + 2 > next) return false; q += 2; }
      if (q > next) return false;
      if (!parseEsdsDescriptors(d, q, next, depth + 1, asc)) return false;
    } else if (tag == 0x04) {
      if (len < 13) return false;
      if (!parseEsdsDescriptors(d, body + 13, next, depth + 1, asc)) return false;
    } else if (tag == 0x05) {
      if (asc->empty()) asc->assign(d + body, d + next);
    }
    pos = next;
  }
  return true;
}

bool parseAudioStsd(const uint8_t* d, const Box& stsd, Track* t,
                    uint32_t* sampleEntryType) {
  if (stsd.payload + 8 > stsd.end) return false;
  uint32_t entries = be32(d + stsd.payload + 4);
  size_t pos = stsd.payload + 8;
  for (uint32_t i = 0; i < entries && pos + 8 <= stsd.end; ++i) {
    std::vector<Box> one;
    std::string err;
    // parse a single box
    size_t start = pos;
    uint64_t size = be32(d + pos);
    if (size < 8 || pos + size > stsd.end) return false;
    Box b;
    b.type = be32(d + pos + 4);
    b.payload = pos + 8;
    b.end = static_cast<size_t>(pos + size);
    pos = b.end;
    (void)start;
    (void)one;
    (void)err;
    *sampleEntryType = b.type;
    if (!fourcc(b, "mp4a")) continue;
    if (b.payload + 28 > b.end) return false;
    t->channels = be16(d + b.payload + 16);
    t->sampleRate = be32(d + b.payload + 24) >> 16;
    size_t q = b.payload + 28;
    if (q + 4 <= b.end) {
      uint16_t version = be16(d + q);
      if (version == 1) {
        if (q + 16 > b.end) return false;
        q += 16;
      } else if (version == 2) {
        if (q + 36 > b.end) return false;
        q += 36;
      }
    }
    std::vector<Box> kids;
    if (!readBoxes(d, q, b.end, &kids, &err)) {
      // Some sample entries carry trailing padding; tolerate only if esds found.
    }
    const Box* esds = find(kids, "esds");
    if (esds == nullptr) return false;
    if (esds->payload + 4 > esds->end) return false;
    if (!parseEsdsDescriptors(d, esds->payload + 4, esds->end, 0, &t->asc)) {
      return false;
    }
    return !t->asc.empty();
  }
  return false;
}

bool buildSamples(const uint8_t* d, const Box& stbl, const Track& t,
                  std::vector<Box>* outKids, std::string* err) {
  if (!readBoxes(d, stbl.payload, stbl.end, outKids, err)) return false;
  return true;
}

}  // namespace

int main(int argc, char** argv) {
  if (argc < 3) {
    std::fprintf(stderr, "usage: %s <input.mp4> <out.pcm>\n", argv[0]);
    return 2;
  }
  const std::string inPath = argv[1];
  const std::string outPath = argv[2];
  std::FILE* f = std::fopen(inPath.c_str(), "rb");
  if (!f) { std::fprintf(stderr, "cannot open %s\n", inPath.c_str()); return 2; }
  std::fseek(f, 0, SEEK_END);
  long fsz = std::ftell(f);
  std::fseek(f, 0, SEEK_SET);
  std::vector<uint8_t> data(static_cast<size_t>(fsz));
  if (std::fread(data.data(), 1, data.size(), f) != data.size()) {
    std::fclose(f);
    return 2;
  }
  std::fclose(f);
  const uint8_t* d = data.data();
  const size_t size = data.size();

  std::string err;
  std::vector<Box> top;
  if (!readBoxes(d, 0, size, &top, &err)) {
    std::printf("{\"ok\":false,\"error\":\"top:%s\"}\n", err.c_str());
    return 1;
  }
  const Box* moov = find(top, "moov");
  if (!moov) { std::printf("{\"ok\":false,\"error\":\"no_moov\"}\n"); return 1; }
  std::vector<Box> moovKids;
  if (!readBoxes(d, moov->payload, moov->end, &moovKids, &err)) {
    std::printf("{\"ok\":false,\"error\":\"moov:%s\"}\n", err.c_str());
    return 1;
  }

  Track audio;
  bool audioTrackSeen = false;
  for (const Box& trak : moovKids) {
    if (!fourcc(trak, "trak")) continue;
    std::vector<Box> tk;
    if (!readBoxes(d, trak.payload, trak.end, &tk, &err)) continue;
    const Box* tkhd = find(tk, "tkhd");
    const Box* mdia = find(tk, "mdia");
    if (!mdia) continue;
    std::vector<Box> mk;
    if (!readBoxes(d, mdia->payload, mdia->end, &mk, &err)) continue;
    const Box* hdlr = find(mk, "hdlr");
    const Box* mdhd = find(mk, "mdhd");
    const Box* minf = find(mk, "minf");
    if (!hdlr || !mdhd || !minf) continue;
    if (hdlr->payload + 12 > hdlr->end) continue;
    uint32_t handler = be32(d + hdlr->payload + 8);
    if (handler != 0x736F756E) continue;  // 'soun'
    audioTrackSeen = true;
    if (tkhd && tkhd->payload + 4 <= tkhd->end) {
      uint8_t v = d[tkhd->payload];
      if (v == 0 && tkhd->payload + 16 <= tkhd->end)
        audio.trackId = be32(d + tkhd->payload + 12);
      else if (v == 1 && tkhd->payload + 24 <= tkhd->end)
        audio.trackId = be32(d + tkhd->payload + 20);
    }
    uint8_t ver = 0;
    if (!parseTimeHeader(d, *mdhd, &ver, &audio.timescale, &audio.mdhdDuration)) continue;
    const Box* edts = find(tk, "edts");
    if (edts) {
      std::vector<Box> ek;
      if (readBoxes(d, edts->payload, edts->end, &ek, &err)) {
        const Box* elst = find(ek, "elst");
        if (elst) parseElst(d, *elst, &audio);
      }
    }
    std::vector<Box> ik;
    if (!readBoxes(d, minf->payload, minf->end, &ik, &err)) continue;
    const Box* stbl = find(ik, "stbl");
    if (!stbl) continue;
    std::vector<Box> sk;
    if (!buildSamples(d, *stbl, audio, &sk, &err)) continue;
    const Box* stsd = find(sk, "stsd");
    const Box* stts = find(sk, "stts");
    const Box* stsz = find(sk, "stsz");
    const Box* stsc = find(sk, "stsc");
    const Box* stco = find(sk, "stco");
    const Box* co64 = find(sk, "co64");
    if (!stsd || !stts || !stsz || !stsc || (!stco && !co64)) continue;
    uint32_t entryType = 0;
    if (!parseAudioStsd(d, *stsd, &audio, &entryType)) continue;
    audio.present = true;

    // stsz
    if (stsz->payload + 12 > stsz->end) continue;
    uint32_t fixedSize = be32(d + stsz->payload + 4);
    uint32_t n = be32(d + stsz->payload + 8);
    std::vector<uint32_t> sizes(n);
    if (fixedSize != 0) {
      for (uint32_t i = 0; i < n; ++i) sizes[i] = fixedSize;
    } else {
      if (stsz->payload + 12 + size_t(n) * 4 > stsz->end) continue;
      for (uint32_t i = 0; i < n; ++i)
        sizes[i] = be32(d + stsz->payload + 12 + size_t(i) * 4);
    }
    // stts
    if (stts->payload + 8 > stts->end) continue;
    uint32_t sttsN = be32(d + stts->payload + 4);
    if (stts->payload + 8 + size_t(sttsN) * 8 > stts->end) continue;
    audio.samples.assign(n, Sample{});
    uint64_t dts = 0, idx = 0;
    for (uint32_t r = 0; r < sttsN; ++r) {
      uint32_t cnt = be32(d + stts->payload + 8 + size_t(r) * 8);
      uint32_t delta = be32(d + stts->payload + 12 + size_t(r) * 8);
      for (uint32_t i = 0; i < cnt && idx < n; ++i, ++idx) {
        audio.samples[idx].dts = static_cast<int64_t>(dts);
        audio.samples[idx].duration = delta;
        dts += delta;
      }
    }
    // chunk offsets
    std::vector<uint64_t> chunkOffsets;
    if (stco) {
      uint32_t cn = be32(d + stco->payload + 4);
      if (stco->payload + 8 + size_t(cn) * 4 > stco->end) continue;
      for (uint32_t i = 0; i < cn; ++i)
        chunkOffsets.push_back(be32(d + stco->payload + 8 + size_t(i) * 4));
    } else {
      uint32_t cn = be32(d + co64->payload + 4);
      if (co64->payload + 8 + size_t(cn) * 8 > co64->end) continue;
      for (uint32_t i = 0; i < cn; ++i)
        chunkOffsets.push_back(be64(d + co64->payload + 8 + size_t(i) * 8));
    }
    // stsc
    if (stsc->payload + 8 > stsc->end) continue;
    uint32_t stscN = be32(d + stsc->payload + 4);
    if (stsc->payload + 8 + size_t(stscN) * 12 > stsc->end) continue;
    std::vector<uint32_t> firstChunk(stscN), spc(stscN);
    for (uint32_t r = 0; r < stscN; ++r) {
      firstChunk[r] = be32(d + stsc->payload + 8 + size_t(r) * 12);
      spc[r] = be32(d + stsc->payload + 12 + size_t(r) * 12);
    }
    uint64_t sIdx = 0;
    uint32_t chunkCount = static_cast<uint32_t>(chunkOffsets.size());
    for (uint32_t r = 0; r < stscN && sIdx < n; ++r) {
      uint32_t fc = firstChunk[r];
      uint32_t lc = (r + 1 < stscN) ? firstChunk[r + 1] - 1 : chunkCount;
      if (fc == 0 || fc > chunkCount) break;
      for (uint32_t c = fc; c <= lc && sIdx < n; ++c) {
        uint64_t off = chunkOffsets[c - 1];
        for (uint32_t s = 0; s < spc[r] && sIdx < n; ++s) {
          if (off > size || sizes[sIdx] > size - off) { sIdx = n; break; }
          audio.samples[sIdx].offset = off;
          audio.samples[sIdx].size = sizes[sIdx];
          off += sizes[sIdx];
          ++sIdx;
        }
      }
    }
    audio.sampleCount = (sIdx == n) ? n : 0;
    break;
  }

  if (!audioTrackSeen || !audio.present || audio.sampleCount == 0) {
    std::FILE* out = std::fopen(outPath.c_str(), "wb");
    if (out) std::fclose(out);
    std::printf(
        "{\"ok\":true,\"audioPresent\":false,\"audioTrackSeen\":%s,"
        "\"samples\":0,\"pcmBytes\":0}\n",
        audioTrackSeen ? "true" : "false");
    return 0;
  }

  bool disableLimiter = false;
  for (int a = 3; a < argc; ++a) {
    if (std::strcmp(argv[a], "--no-limiter") == 0) disableLimiter = true;
  }
  HANDLE_AACDECODER dec = aacDecoder_Open(TT_MP4_RAW, 1);
  if (!dec) { std::printf("{\"ok\":false,\"error\":\"aacDecoder_Open\"}\n"); return 1; }
  int limiterParam = 0;
  if (disableLimiter) {
    limiterParam = aacDecoder_SetParam(dec, AAC_PCM_LIMITER_ENABLE, 0);
  }
  UCHAR* ascPtr = audio.asc.data();
  UINT ascSize = static_cast<UINT>(audio.asc.size());
  AAC_DECODER_ERROR cfg = aacDecoder_ConfigRaw(dec, &ascPtr, &ascSize);
  int channels = 0, sampleRate = 0;
  if (cfg != AAC_DEC_OK) {
    std::printf("{\"ok\":false,\"error\":\"ConfigRaw:%d\",\"asc\":\"%s\"}\n",
                int(cfg), hex(audio.asc).c_str());
    aacDecoder_Close(dec);
    return 1;
  }
  CStreamInfo* si = aacDecoder_GetStreamInfo(dec);
  channels = si ? si->numChannels : 0;
  sampleRate = si ? si->sampleRate : 0;
  UINT outputDelayBefore = si ? si->outputDelay : 0;
  int aacSamplesPerFrame = si ? si->aacSamplesPerFrame : 0;
  int aacSampleRate = si ? si->aacSampleRate : 0;
  int extSamplingRate = si ? si->extSamplingRate : 0;
  int aot = si ? int(si->aot) : 0;
  int bitRateFirst = si ? si->bitRate : 0;

  std::vector<INT_PCM> pcm(8 * 1024);
  std::FILE* out = std::fopen(outPath.c_str(), "wb");
  if (!out) { std::printf("{\"ok\":false,\"error\":\"out_open\"}\n"); return 1; }

  uint64_t decodedFrames = 0, pcmFramesPerCh = 0, okFrames = 0, pcmBytes = 0;
  uint64_t leftoverBytes = 0, fillErrors = 0, decodeErrors = 0;
  int firstDecodeError = 0, firstFillError = 0;
  for (uint32_t i = 0; i < audio.sampleCount; ++i) {
    const Sample& s = audio.samples[i];
    UCHAR* inPtr = const_cast<UCHAR*>(d + s.offset);
    UINT inSize = s.size;
    UINT bytesValid = s.size;
    AAC_DECODER_ERROR fe = aacDecoder_Fill(dec, &inPtr, &inSize, &bytesValid);
    if (fe != AAC_DEC_OK) {
      if (!fillErrors) firstFillError = fe;
      ++fillErrors;
      continue;
    }
    AAC_DECODER_ERROR de =
        aacDecoder_DecodeFrame(dec, pcm.data(), static_cast<INT>(pcm.size()), 0);
    ++decodedFrames;
    if (de == AAC_DEC_OK) {
      int fs = si ? si->frameSize : 0;
      int nc = si ? si->numChannels : channels;
      int sr = si ? si->sampleRate : sampleRate;
      if (fs <= 0 || nc <= 0 || sr <= 0) {
        ++decodeErrors;
        if (!firstDecodeError) firstDecodeError = -1;
        continue;
      }
      if (i == 0) { channels = nc; sampleRate = sr; }
      std::fwrite(pcm.data(), sizeof(INT_PCM), size_t(fs) * size_t(nc), out);
      pcmFramesPerCh += size_t(fs);
      pcmBytes += size_t(fs) * size_t(nc) * sizeof(INT_PCM);
      ++okFrames;
    } else {
      if (!decodeErrors) firstDecodeError = de;
      ++decodeErrors;
    }
    leftoverBytes += bytesValid;
  }
  // Flush (AAC-LC should not yield extra frames; record truthfully).
  uint64_t flushFrames = 0;
  for (int i = 0; i < 4; ++i) {
    AAC_DECODER_ERROR de =
        aacDecoder_DecodeFrame(dec, pcm.data(), static_cast<INT>(pcm.size()), AACDEC_INTR);
    if (de == AAC_DEC_OK) {
      int fs = si ? si->frameSize : 0;
      int nc = si ? si->numChannels : channels;
      if (fs > 0 && nc > 0) {
        std::fwrite(pcm.data(), sizeof(INT_PCM), size_t(fs) * size_t(nc), out);
        pcmFramesPerCh += size_t(fs);
        pcmBytes += size_t(fs) * size_t(nc) * sizeof(INT_PCM);
        ++flushFrames;
      }
    }
  }
  std::fclose(out);
  UINT outputDelayAfter = si ? si->outputDelay : 0;
  aacDecoder_Close(dec);

  std::printf(
      "{\"ok\":%s,\"audioPresent\":true,\"asc\":\"%s\",\"timescale\":%u,"
      "\"hasElst\":%s,\"elstMediaTime\":%lld,\"elstSegmentDuration\":%llu,"
      "\"mdhdDuration\":%llu,\"trackId\":%u,\"stsdSampleRate\":%u,"
      "\"stsdChannels\":%u,\"samples\":%u,\"sampleRate\":%d,\"channels\":%d,"
      "\"decodedFrames\":%llu,\"okFrames\":%llu,\"flushFrames\":%llu,"
      "\"pcmFramesPerCh\":%llu,\"pcmBytes\":%llu,\"leftoverBytes\":%llu,"
      "\"fillErrors\":%llu,\"decodeErrors\":%llu,\"firstFillError\":%d,"
      "\"firstDecodeError\":%d,\"limiterDisabled\":%s,\"limiterSetParam\":%d,"
      "\"outputDelayBefore\":%u,\"outputDelayAfter\":%u,"
      "\"aacSamplesPerFrame\":%d,\"aacSampleRate\":%d,\"extSamplingRate\":%d,"
      "\"aot\":%d,\"bitRateFirst\":%d}\n",
      (fillErrors == 0 && decodeErrors == 0) ? "true" : "false",
      hex(audio.asc).c_str(), audio.timescale,
      audio.hasElst ? "true" : "false",
      static_cast<long long>(audio.elstMediaTime),
      static_cast<unsigned long long>(audio.elstSegmentDuration),
      static_cast<unsigned long long>(audio.mdhdDuration), audio.trackId,
      audio.sampleRate, audio.channels, audio.sampleCount, sampleRate, channels,
      static_cast<unsigned long long>(decodedFrames),
      static_cast<unsigned long long>(okFrames),
      static_cast<unsigned long long>(flushFrames),
      static_cast<unsigned long long>(pcmFramesPerCh),
      static_cast<unsigned long long>(pcmBytes),
      static_cast<unsigned long long>(leftoverBytes),
      static_cast<unsigned long long>(fillErrors),
      static_cast<unsigned long long>(decodeErrors), firstFillError,
      firstDecodeError, disableLimiter ? "true" : "false", limiterParam,
      outputDelayBefore, outputDelayAfter, aacSamplesPerFrame, aacSampleRate,
      extSamplingRate, aot, bitRateFirst);
  return (fillErrors == 0 && decodeErrors == 0) ? 0 : 1;
}
