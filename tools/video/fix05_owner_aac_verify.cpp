// fix05 helper (agent-47 round 2): independent verifier for the owner's
// Mp4Demuxer audio accessors + AacDecoder FDK-AAC wrapper.
//
// This tool is intentionally NOT part of the production code: it links the
// owner's src/video/mp4_demuxer.{h,cpp} and src/video/aac_decoder.{h,cpp}
// (snapshot with hashes recorded in reports/helpers/fix05-agent-47.md) and
// emits exact per-movie metadata, demuxer accessor results, decoded PCM files
// and decoder edge-case results for comparison against FFmpeg 9.1 and an
// independent ISO-BMFF parser.
//
// Build (host, MinGW):
//   g++ -std=c++17 -O2 -I<snapshot>/src/video -I<fdk>/libAACdec/include \
//       -I<fdk>/libSYS/include tools/video/fix05_owner_aac_verify.cpp \
//       <owner_build>/dg_video/libdg_video.a libfdk-aac-dec.a -o verify.exe
//
// Usage: fix05_owner_aac_verify.exe <movies_root> <out_dir>

#include "aac_decoder.h"
#include "mp4_demuxer.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

using dg::video::AacDecodeStatus;
using dg::video::AacDecoder;
using dg::video::AacDecoderInfo;
using dg::video::Mp4Demuxer;
using dg::video::Mp4Sample;
using dg::video::aacDecoderCompiled;

namespace fs = std::filesystem;

namespace {

std::string jsonEscape(const std::string& s) {
  std::string o;
  for (char c : s) {
    switch (c) {
      case '"': o += "\\\""; break;
      case '\\': o += "\\\\"; break;
      case '\n': o += "\\n"; break;
      case '\r': o += "\\r"; break;
      case '\t': o += "\\t"; break;
      default:
        if (static_cast<unsigned char>(c) < 0x20) {
          char buf[8];
          std::snprintf(buf, sizeof(buf), "\\u%04x", c & 0xff);
          o += buf;
        } else {
          o += c;
        }
    }
  }
  return o;
}

std::string hexBytes(const std::vector<uint8_t>& v) {
  static const char* k = "0123456789abcdef";
  std::string s;
  for (uint8_t c : v) { s += k[c >> 4]; s += k[c & 15]; }
  return s;
}

std::string hexBytes(const uint8_t* p, size_t n) {
  static const char* k = "0123456789abcdef";
  std::string s;
  for (size_t i = 0; i < n; ++i) { s += k[p[i] >> 4]; s += k[p[i] & 15]; }
  return s;
}

struct PcmStats {
  uint64_t frames = 0;
  int peak = 0;
  double rms = 0.0;
  bool allZero = true;
};

PcmStats pcmStats(const std::vector<int16_t>& pcm, uint32_t channels) {
  PcmStats s;
  if (channels == 0) return s;
  s.frames = pcm.size() / channels;
  double sumSq = 0.0;
  for (int16_t v : pcm) {
    int a = v < 0 ? -static_cast<int>(v) : static_cast<int>(v);
    if (a > s.peak) s.peak = a;
    if (v != 0) s.allZero = false;
    sumSq += static_cast<double>(v) * static_cast<double>(v);
  }
  s.rms = pcm.empty() ? 0.0 : std::sqrt(sumSq / static_cast<double>(pcm.size()));
  return s;
}

bool writePcm(const fs::path& path, const std::vector<int16_t>& pcm) {
  std::ofstream f(path, std::ios::binary);
  if (!f) return false;
  if (!pcm.empty()) {
    f.write(reinterpret_cast<const char*>(pcm.data()),
            static_cast<std::streamsize>(pcm.size() * sizeof(int16_t)));
  }
  return static_cast<bool>(f);
}

std::vector<uint8_t> bytesAt(const uint8_t* p, size_t n) {
  return std::vector<uint8_t>(p, p + n);
}

bool decodeOne(AacDecoder& dec, const uint8_t* data, uint32_t size,
               std::vector<int16_t>* out, uint32_t maxFrames,
               AacDecodeStatus* stOut) {
  std::vector<int16_t> block(static_cast<size_t>(maxFrames) * 8u, 0);
  AacDecodeStatus st = dec.decodeAccessUnit(data, size, block.data(), maxFrames);
  if (stOut) *stOut = st;
  if (!st.ok) return false;
  out->insert(out->end(), block.begin(),
              block.begin() + static_cast<size_t>(st.frames) * st.channels);
  return true;
}

constexpr uint64_t kFnvBasis = 1469598103934665603ULL;

void fnvFeed(uint64_t& h, const void* data, size_t size) {
  const uint8_t* b = static_cast<const uint8_t*>(data);
  for (size_t i = 0; i < size; ++i) {
    h ^= b[i];
    h *= 1099511628211ULL;
  }
}

void fnvU64(uint64_t& h, uint64_t v) {
  unsigned char buf[8];
  for (int i = 0; i < 8; ++i) buf[i] = static_cast<unsigned char>((v >> (8 * i)) & 0xff);
  fnvFeed(h, buf, 8);
}

std::string hex64(uint64_t v) {
  static const char* k = "0123456789abcdef";
  std::string s(16, '0');
  for (int i = 15; i >= 0; --i) { s[static_cast<size_t>(i)] = k[v & 0xf]; v >>= 4; }
  return s;
}

std::string findFileByName(const fs::path& root, const std::string& name) {
  std::error_code ec;
  for (const auto& e : fs::recursive_directory_iterator(root, ec)) {
    if (e.is_regular_file(ec) && e.path().filename() == name) {
      return e.path().string();
    }
  }
  return {};
}

}  // namespace

int main(int argc, char** argv) {
  if (argc < 3) {
    std::fprintf(stderr, "usage: %s <movies_root> <out_dir>\n", argv[0]);
    return 2;
  }
  const fs::path root = argv[1];
  const fs::path outDir = argv[2];
  std::error_code ec;
  fs::create_directories(outDir / "pcm", ec);

  std::vector<fs::path> movies;
  for (const auto& e : fs::recursive_directory_iterator(root, ec)) {
    if (e.is_regular_file(ec) && e.path().extension() == ".mp4") {
      movies.push_back(e.path());
    }
  }
  std::sort(movies.begin(), movies.end());

  std::ofstream jsonl(outDir / "verify.jsonl");
  if (!jsonl) { std::fprintf(stderr, "cannot write verify.jsonl\n"); return 2; }
  jsonl << "{\"tool\":\"fix05_owner_aac_verify\",\"movies\":" << movies.size()
        << ",\"aacDecoderCompiled\":" << (aacDecoderCompiled() ? "true" : "false")
        << "}\n";

  int idx = 0;
  for (const fs::path& path : movies) {
    const std::string rel = fs::relative(path, root, ec).generic_string();
    const std::string fname = path.filename().string();
    std::ostringstream j;
    j << "{\"index\":" << idx << ",\"rel\":\"" << jsonEscape(rel)
      << "\",\"filename\":\"" << jsonEscape(fname) << "\"";
    std::error_code szEc;
    j << ",\"fileBytes\":" << fs::file_size(path, szEc);

    Mp4Demuxer demux;
    std::string err;
    const bool opened = demux.openFile(path.string(), &err);
    j << ",\"opened\":" << (opened ? "true" : "false")
      << ",\"openError\":\"" << jsonEscape(err) << "\"";
    if (opened) {
      const auto& v = demux.video();
      const auto& a = demux.audio();
      const auto& vs = demux.videoSamples();
      const auto& as = demux.audioSamples();
      j << ",\"video\":{\"present\":" << (v.present ? "true" : "false")
        << ",\"codec\":\"" << jsonEscape(v.codec) << "\""
        << ",\"width\":" << v.width << ",\"height\":" << v.height
        << ",\"timescale\":" << v.timescale
        << ",\"sampleCount\":" << v.sampleCount
        << ",\"samplesSize\":" << vs.size()
        << ",\"keyframeCount\":" << v.keyframeCount
        << ",\"durationSeconds\":" << v.durationSeconds
        << ",\"fps\":" << v.fps
        << ",\"editMediaTime\":" << v.editMediaTime
        << ",\"nalLengthSize\":" << static_cast<unsigned>(v.nalLengthSize);
      if (!vs.empty()) {
        j << ",\"firstPts\":" << vs.front().pts
          << ",\"firstDts\":" << vs.front().dts
          << ",\"lastPts\":" << vs.back().pts
          << ",\"lastDts\":" << vs.back().dts;
      }
      j << "}";

      const std::string ascHex = hexBytes(a.audioSpecificConfig);
      j << ",\"audio\":{\"present\":" << (a.present ? "true" : "false")
        << ",\"codec\":\"" << jsonEscape(a.codec) << "\""
        << ",\"aacLc\":" << (a.aacLc ? "true" : "false")
        << ",\"timescale\":" << a.timescale
        << ",\"sampleCount\":" << a.sampleCount
        << ",\"sampleRate\":" << a.sampleRate
        << ",\"channels\":" << a.channels
        << ",\"audioObjectType\":" << a.audioObjectType
        << ",\"editMediaTime\":" << a.editMediaTime
        << ",\"editDurationSeconds\":" << a.editDurationSeconds
        << ",\"durationSeconds\":" << a.durationSeconds
        << ",\"ascHex\":\"" << ascHex << "\""
        << ",\"audioSamplesSize\":" << as.size()
        << ",\"samplesBytesTotal\":";
      uint64_t totalBytes = 0;
      bool allInBounds = true, dtsStrict = true, audioPtsEqDts = true;
      int64_t prevDts = 0;
      for (size_t i = 0; i < as.size(); ++i) {
        const Mp4Sample& s = as[i];
        totalBytes += s.size;
        if (s.offset > demux.size() || s.size > demux.size() - s.offset) {
          allInBounds = false;
        }
        if (i > 0 && s.dts <= prevDts) dtsStrict = false;
        prevDts = s.dts;
        if (s.pts != s.dts) audioPtsEqDts = false;
      }
      // Hash the full audio sample table and every access unit through both
      // audioSampleData (non-owning pointer) and readAudioSample (copy).
      uint64_t tableHash = kFnvBasis;
      uint64_t ptrDataHash = kFnvBasis;
      uint64_t readDataHash = kFnvBasis;
      uint32_t ptrAllOk = 0, readAllOk = 0;
      for (size_t i = 0; i < as.size(); ++i) {
        const Mp4Sample& s = as[i];
        fnvU64(tableHash, s.offset);
        fnvU64(tableHash, s.size);
        fnvU64(tableHash, static_cast<uint64_t>(s.dts));
        fnvU64(tableHash, static_cast<uint64_t>(s.pts));
        fnvU64(tableHash, s.duration);
        const uint8_t* sp = nullptr;
        uint32_t sn = 0;
        std::string se;
        if (demux.audioSampleData(static_cast<uint32_t>(i), &sp, &sn, &se)) {
          ++ptrAllOk;
          fnvFeed(ptrDataHash, sp, sn);
        }
        std::vector<uint8_t> sv;
        std::string se2;
        if (demux.readAudioSample(static_cast<uint32_t>(i), &sv, &se2)) {
          ++readAllOk;
          fnvFeed(readDataHash, sv.data(), sv.size());
        }
      }
      j << totalBytes << ",\"allInBounds\":" << (allInBounds ? "true" : "false")
        << ",\"dtsStrictlyIncreasing\":" << (dtsStrict ? "true" : "false")
        << ",\"audioPtsEqDts\":" << (audioPtsEqDts ? "true" : "false")
        << ",\"tableHash64\":\"" << hex64(tableHash) << "\""
        << ",\"ptrDataHash64\":\"" << hex64(ptrDataHash) << "\""
        << ",\"readDataHash64\":\"" << hex64(readDataHash) << "\""
        << ",\"ptrAllOk\":" << ptrAllOk << ",\"readAllOk\":" << readAllOk;
      if (!as.empty()) {
        j << ",\"firstSampleOffset\":" << as.front().offset
          << ",\"firstSampleSize\":" << as.front().size
          << ",\"firstSampleDts\":" << as.front().dts
          << ",\"firstSamplePts\":" << as.front().pts
          << ",\"firstSampleDuration\":" << as.front().duration
          << ",\"lastSampleOffset\":" << as.back().offset
          << ",\"lastSampleSize\":" << as.back().size
          << ",\"lastSampleDts\":" << as.back().dts
          << ",\"lastSamplePts\":" << as.back().pts
          << ",\"audioPtsSeconds0\":" << demux.audioPtsSeconds(0)
          << ",\"audioDtsSeconds0\":" << demux.audioDtsSeconds(0)
          << ",\"audioPtsSecondsLast\":" << demux.audioPtsSeconds(
                 static_cast<uint32_t>(as.size() - 1))
          << ",\"audioDtsSecondsLast\":" << demux.audioDtsSeconds(
                 static_cast<uint32_t>(as.size() - 1));
      }
      j << "}";

      // Accessor checks.
      const uint8_t* p = nullptr;
      uint32_t n = 0;
      std::string e1, e2, e3, e4, e5, e6;
      const bool firstOk = demux.audioSampleData(0, &p, &n, &e1);
      bool firstWithin = false, firstNonZero = false;
      std::string firstHexPrefix;
      if (firstOk && p != nullptr && n > 0) {
        firstWithin = (p >= demux.data() && p + n <= demux.data() + demux.size());
        firstNonZero = std::any_of(p, p + n, [](uint8_t c) { return c != 0; });
        firstHexPrefix = hexBytes(p, std::min<size_t>(n, 8));
      }
      std::vector<uint8_t> sampleBytes;
      const bool readFirstOk = demux.readAudioSample(0, &sampleBytes, &e2);
      bool readFirstMatches = false;
      if (firstOk && readFirstOk) {
        readFirstMatches = (sampleBytes.size() == n) &&
                           std::equal(sampleBytes.begin(), sampleBytes.end(), p);
      }
      const uint32_t count = static_cast<uint32_t>(as.size());
      const uint8_t* p2 = reinterpret_cast<const uint8_t*>(1);
      uint32_t n2 = 12345;
      const bool outOfRangeOk = demux.audioSampleData(count, &p2, &n2, &e3);
      const bool nullOutOk = demux.audioSampleData(0, nullptr, &n2, &e4);
      const bool readOutOfRangeOk = demux.readAudioSample(count, &sampleBytes, &e5);
      std::vector<uint8_t> lastBytes;
      bool readLastMatches = false;
      std::string e6b;
      if (count > 0) {
        const uint8_t* lp = nullptr;
        uint32_t ln = 0;
        if (demux.audioSampleData(count - 1, &lp, &ln, &e6b) &&
            demux.readAudioSample(count - 1, &lastBytes, &e6)) {
          readLastMatches = (lastBytes.size() == ln) &&
                            std::equal(lastBytes.begin(), lastBytes.end(), lp);
        }
      }
      // audioSampleData called with (0, nullptr, nullptr) -> should fail cleanly.
      const bool nullBothOk = demux.audioSampleData(0, nullptr, nullptr, &e6b);
      j << ",\"accessors\":{\"firstOk\":" << (firstOk ? "true" : "false")
        << ",\"firstSize\":" << n
        << ",\"firstWithinData\":" << (firstWithin ? "true" : "false")
        << ",\"firstNonZero\":" << (firstNonZero ? "true" : "false")
        << ",\"firstHexPrefix\":\"" << firstHexPrefix << "\""
        << ",\"readFirstOk\":" << (readFirstOk ? "true" : "false")
        << ",\"readFirstMatches\":" << (readFirstMatches ? "true" : "false")
        << ",\"outOfRangeReturnsFalse\":" << (outOfRangeOk ? "false" : "true")
        << ",\"outOfRangeError\":\"" << jsonEscape(e3) << "\""
        << ",\"outOfRangeZeroedOutputs\":"
        << ((p2 == nullptr && n2 == 0) ? "true" : "false")
        << ",\"nullOutReturnsFalse\":" << (nullOutOk ? "false" : "true")
        << ",\"readOutOfRangeReturnsFalse\":" << (readOutOfRangeOk ? "false" : "true")
        << ",\"nullBothReturnsFalse\":" << (nullBothOk ? "false" : "true")
        << ",\"readLastMatches\":" << (readLastMatches ? "true" : "false")
        << "}";

      // Decode with the owner's AacDecoder wrapper (presentation trim per
      // src/video/aac_decode_tests.cpp decodeTrack: head = outputDelay +
      // max(editMediaTime,0), target = round(durationSeconds*sampleRate), zero
      // pad if short). Optional flush zeros are NOT included so the raw FDK
      // decode can be measured separately.
      const bool decPresent = a.present && !ascHex.empty();
      j << ",\"decode\":{\"attempted\":" << (decPresent ? "true" : "false");
      if (decPresent) {
        AacDecoder dec;
        std::string derr;
        const bool openOk = dec.open(a.audioSpecificConfig, &derr);
        const AacDecoderInfo infoBefore = dec.info();
        j << ",\"openOk\":" << (openOk ? "true" : "false")
          << ",\"openError\":\"" << jsonEscape(derr) << "\""
          << ",\"infoBefore\":{\"sampleRate\":" << infoBefore.sampleRate
          << ",\"channels\":" << infoBefore.channels
          << ",\"frameSize\":" << infoBefore.frameSize
          << ",\"outputDelay\":" << infoBefore.outputDelay << "}";
        if (openOk) {
          std::vector<int16_t> raw;
          std::vector<int16_t> block(2048u * 8u);
          uint32_t okAus = 0, errAus = 0;
          uint32_t firstFrames = 0, firstSr = 0, firstCh = 0;
          std::string firstErr;
          bool needMoreSeen = false;
          for (uint32_t i = 0; i < count; ++i) {
            const uint8_t* d = nullptr;
            uint32_t sz = 0;
            std::string ae;
            if (!demux.audioSampleData(i, &d, &sz, &ae)) {
              ++errAus;
              if (firstErr.empty()) firstErr = "sample " + std::to_string(i) + ": " + ae;
              continue;
            }
            const AacDecodeStatus st =
                dec.decodeAccessUnit(d, sz, block.data(), 2048u);
            if (!st.ok) {
              ++errAus;
              if (st.needMoreInput) needMoreSeen = true;
              if (firstErr.empty()) {
                firstErr = "sample " + std::to_string(i) + ": " + st.error;
              }
              continue;
            }
            ++okAus;
            if (okAus == 1) {
              firstFrames = st.frames; firstSr = st.sampleRate; firstCh = st.channels;
            }
            raw.insert(raw.end(), block.begin(),
                       block.begin() + static_cast<size_t>(st.frames) * st.channels);
          }
          const AacDecoderInfo infoAfter = dec.info();
          const uint32_t ch = infoAfter.channels != 0 ? infoAfter.channels
                                                       : (firstCh != 0 ? firstCh : a.channels);
          const uint32_t sr = infoAfter.sampleRate != 0 ? infoAfter.sampleRate : a.sampleRate;
          const PcmStats rawSt = pcmStats(raw, ch);
          const uint64_t rawFrames = rawSt.frames;

          // Probe flush(): 4 calls with 8192-frame buffer.
          uint32_t flushedTotal = 0;
          std::string ferr;
          bool flushReturned = false;
          bool flushAllZero = true;
          uint32_t flushCallsWithOutput = 0;
          {
            std::vector<int16_t> fbuf(static_cast<size_t>(8192) * ch, 0);
            uint32_t fw = 0;
            flushReturned = dec.flush(fbuf.data(), 8192, 4, &fw, &ferr);
            flushedTotal = fw;
            if (fw > 0) {
              flushCallsWithOutput = 1;
              for (size_t i = 0; i < static_cast<size_t>(fw) * ch; ++i) {
                if (fbuf[i] != 0) { flushAllZero = false; break; }
              }
            }
          }
          uint32_t flushed1 = 0, flushed2 = 0;
          std::string ferr2;
          bool flushReturned1 = false, flushReturned2 = false;
          bool flush1AllZero = true, flush2AllZero = true;
          {
            std::vector<int16_t> fbuf(static_cast<size_t>(8192) * ch, 0);
            uint32_t fw = 0;
            flushReturned1 = dec.flush(fbuf.data(), 8192, 1, &fw, &ferr2);
            flushed1 = fw;
            for (size_t i = 0; i < static_cast<size_t>(fw) * ch; ++i)
              if (fbuf[i] != 0) { flush1AllZero = false; break; }
            std::fill(fbuf.begin(), fbuf.end(), 0);
            fw = 0;
            flushReturned2 = dec.flush(fbuf.data(), 8192, 1, &fw, &ferr2);
            flushed2 = fw;
            for (size_t i = 0; i < static_cast<size_t>(fw) * ch; ++i)
              if (fbuf[i] != 0) { flush2AllZero = false; break; }
          }

          uint64_t headTrim = static_cast<uint64_t>(infoAfter.outputDelay) +
                              static_cast<uint64_t>(a.editMediaTime > 0 ? a.editMediaTime : 0);
          const double durFrames = a.durationSeconds * static_cast<double>(sr);
          const uint64_t targetFrames =
              durFrames > 0.0 ? static_cast<uint64_t>(std::llround(durFrames)) : 0;
          const uint64_t avail = rawFrames > headTrim ? rawFrames - headTrim : 0;
          const uint64_t presentedFrames = targetFrames != 0 ? targetFrames : avail;
          uint64_t paddedFrames = 0;
          std::vector<int16_t> presented(static_cast<size_t>(presentedFrames) * ch, 0);
          if (ch != 0) {
            for (uint64_t i = 0; i < presentedFrames; ++i) {
              const uint64_t srcBase = (headTrim + i) * ch;
              if (srcBase + ch <= raw.size()) {
                for (uint32_t c = 0; c < ch; ++c)
                  presented[static_cast<size_t>(i) * ch + c] = raw[static_cast<size_t>(srcBase + c)];
              } else {
                ++paddedFrames;
              }
            }
          }
          const PcmStats presSt = pcmStats(presented, ch);
          const std::string fnameOut = std::string("pcm/") +
              (idx < 10 ? "0" : "") + (idx < 100 ? "0" : "") + std::to_string(idx) +
              "_" + fname + "_presented.pcm";
          const bool pcmWritten = writePcm(outDir / fnameOut, presented);
          std::string rawOut;
          bool rawWritten = false;
          if (rawSt.peak > 0) {
            rawOut = std::string("pcm/") +
                (idx < 10 ? "0" : "") + (idx < 100 ? "0" : "") + std::to_string(idx) +
                "_" + fname + "_raw.pcm";
            rawWritten = writePcm(outDir / rawOut, raw);
          }
          j << ",\"okAus\":" << okAus << ",\"errAus\":" << errAus
            << ",\"needMoreSeen\":" << (needMoreSeen ? "true" : "false")
            << ",\"firstErr\":\"" << jsonEscape(firstErr) << "\""
            << ",\"firstFrames\":" << firstFrames
            << ",\"firstSr\":" << firstSr << ",\"firstCh\":" << firstCh
            << ",\"infoAfter\":{\"sampleRate\":" << infoAfter.sampleRate
            << ",\"channels\":" << infoAfter.channels
            << ",\"frameSize\":" << infoAfter.frameSize
            << ",\"outputDelay\":" << infoAfter.outputDelay << "}"
            << ",\"rawFrames\":" << rawFrames
            << ",\"rawPeak\":" << rawSt.peak
            << ",\"rawRms\":" << rawSt.rms
            << ",\"rawAllZero\":" << (rawSt.allZero ? "true" : "false")
            << ",\"flush\":{\"returned\":" << (flushReturned ? "true" : "false")
            << ",\"maxCalls\":4,\"written\":" << flushedTotal
            << ",\"allZero\":" << (flushAllZero ? "true" : "false")
            << ",\"returned1\":" << (flushReturned1 ? "true" : "false")
            << ",\"written1\":" << flushed1
            << ",\"allZero1\":" << (flush1AllZero ? "true" : "false")
            << ",\"returned2\":" << (flushReturned2 ? "true" : "false")
            << ",\"written2\":" << flushed2
            << ",\"allZero2\":" << (flush2AllZero ? "true" : "false")
            << ",\"error\":\"" << jsonEscape(ferr) << "\"}"
            << ",\"headTrim\":" << headTrim
            << ",\"targetFrames\":" << targetFrames
            << ",\"availAfterTrim\":" << avail
            << ",\"presentedFrames\":" << presentedFrames
            << ",\"paddedFrames\":" << paddedFrames
            << ",\"presentedPeak\":" << presSt.peak
            << ",\"presentedRms\":" << presSt.rms
            << ",\"presentedAllZero\":" << (presSt.allZero ? "true" : "false")
            << ",\"pcmWritten\":" << (pcmWritten ? "true" : "false")
            << ",\"pcmFile\":\"" << jsonEscape(fnameOut) << "\""
            << ",\"rawWritten\":" << (rawWritten ? "true" : "false")
            << ",\"rawFile\":\"" << jsonEscape(rawOut) << "\"";
        }
        j << "}";
      } else {
        j << "}";
      }
    }
    j << "}";
    jsonl << j.str() << "\n";
    ++idx;
  }
  jsonl.close();

  // ---------------- edge cases ----------------
  std::ofstream ej(outDir / "edge_cases.json");
  ej << "{\n";
  auto field = [&](const std::string& key, const std::string& rawVal, bool last = false) {
    ej << "  \"" << key << "\": " << rawVal << (last ? "\n" : ",\n");
  };
  auto jstr = [](const std::string& s) { return std::string("\"") + jsonEscape(s) + "\""; };
  auto jbool = [](bool b) { return std::string(b ? "true" : "false"); };

  const std::string logoPath =
      findFileByName(root, "T_PRERENDER_OP_EN.mp4");
  const std::string cutinPath = findFileByName(root, "T_FAM_RULE_CUTIN.mp4");
  const std::string movie0Path = findFileByName(root, "T_EVENT_010_090.mp4");

  if (logoPath.empty()) {
    field("error", jstr("logo T_PRERENDER_OP_EN.mp4 not found"), true);
  } else {
    Mp4Demuxer logo;
    std::string err;
    const bool logoOpened = logo.openFile(logoPath, &err);
    const auto& la = logo.audio();
    const uint8_t* au0 = nullptr;
    uint32_t au0Size = 0;
    const bool got0 = logoOpened && logo.audioSampleData(0, &au0, &au0Size, &err);
    const uint8_t* au1 = nullptr;
    uint32_t au1Size = 0;
    const bool got1 = logoOpened && logo.audioSampleData(1, &au1, &au1Size, &err);

    // Reference decode of AU0/AU1 with ample buffer.
    std::vector<int16_t> refAu0, refAu1;
    {
      AacDecoder d;
      std::string e;
      d.open(la.audioSpecificConfig, &e);
      decodeOne(d, au0, au0Size, &refAu0, 2048, nullptr);
      decodeOne(d, au1, au1Size, &refAu1, 2048, nullptr);
    }

    // Per-AU reference decode of the first 24 access units; find the first
    // non-silent AU index K (logo audio starts with priming silence).
    std::vector<std::vector<int16_t>> refAus;
    std::vector<std::vector<uint8_t>> auBytes;
    size_t firstNonZeroAu = 0;
    {
      AacDecoder d;
      std::string e;
      d.open(la.audioSpecificConfig, &e);
      for (uint32_t i = 0; i < 24 && i < la.sampleCount; ++i) {
        const uint8_t* p = nullptr;
        uint32_t n = 0;
        std::string ae;
        if (!logo.audioSampleData(i, &p, &n, &ae)) break;
        std::vector<int16_t> pcm;
        decodeOne(d, p, n, &pcm, 2048, nullptr);
        if (firstNonZeroAu == 0) {
          for (int16_t v : pcm) {
            if (v != 0) { firstNonZeroAu = i; break; }
          }
        }
        auBytes.emplace_back(p, p + n);
        refAus.push_back(std::move(pcm));
      }
    }
    if (firstNonZeroAu == 0) firstNonZeroAu = 3;
    const auto& auK = auBytes[firstNonZeroAu];
    const auto& refK = refAus[firstNonZeroAu];
    const auto& auK1 = auBytes[firstNonZeroAu + 1 < auBytes.size() ? firstNonZeroAu + 1 : firstNonZeroAu];
    const auto& refK1 = refAus[firstNonZeroAu + 1 < refAus.size() ? firstNonZeroAu + 1 : firstNonZeroAu];

    // 1) outputDelay lifecycle + exact 1024-frame buffer.
    {
      AacDecoder d;
      std::string e;
      const bool ok = d.open(la.audioSpecificConfig, &e);
      const AacDecoderInfo before = d.info();
      std::vector<int16_t> pcm;
      AacDecodeStatus st;
      const bool dec = decodeOne(d, au0, au0Size, &pcm, 1024, &st);
      const AacDecoderInfo after = d.info();
      ej << "  \"output_delay_and_exact_buffer\": {"
         << "\"open\":" << jbool(ok)
         << ",\"delayAfterOpen\":" << before.outputDelay
         << ",\"frameSizeAfterOpen\":" << before.frameSize
         << ",\"sampleRateAfterOpen\":" << before.sampleRate
         << ",\"channelsAfterOpen\":" << before.channels
         << ",\"decodeExact1024Ok\":" << jbool(dec)
         << ",\"frames\":" << st.frames
         << ",\"delayAfterFirstDecode\":" << after.outputDelay
         << ",\"pcmMatchesRef\":" << jbool(pcm == refAu0)
         << "},\n";
    }

    // 2) Small output buffer on a non-silent AU: does DecodeFrame advance
    // before the wrapper's buffer-size check?
    {
      AacDecoder d;
      std::string e;
      d.open(la.audioSpecificConfig, &e);
      for (uint32_t i = 0; i < firstNonZeroAu; ++i) {
        std::vector<int16_t> tmp;
        std::string ae;
        const uint8_t* p = nullptr;
        uint32_t n = 0;
        logo.audioSampleData(i, &p, &n, &ae);
        decodeOne(d, p, n, &tmp, 2048, nullptr);
      }
      const uint8_t* pK = nullptr;
      uint32_t nK = 0;
      std::string ae;
      logo.audioSampleData(static_cast<uint32_t>(firstNonZeroAu), &pK, &nK, &ae);
      const uint8_t* pK1 = nullptr;
      uint32_t nK1 = 0;
      logo.audioSampleData(static_cast<uint32_t>(firstNonZeroAu + 1), &pK1, &nK1, &ae);
      std::vector<int16_t> dummy;
      AacDecodeStatus stK;
      const bool okK = decodeOne(d, pK, nK, &dummy, 512, &stK);
      std::vector<int16_t> afterOut;
      AacDecodeStatus stK1;
      const bool okK1 = decodeOne(d, pK1, nK1, &afterOut, 2048, &stK1);
      // Exact 1024-frame buffer on a fresh decoder up to K must succeed.
      AacDecoder exact;
      exact.open(la.audioSpecificConfig, &e);
      bool exactOk = true;
      std::vector<int16_t> exactOut;
      for (uint32_t i = 0; i <= firstNonZeroAu && exactOk; ++i) {
        std::vector<int16_t> tmp;
        const uint8_t* p = nullptr;
        uint32_t n = 0;
        logo.audioSampleData(i, &p, &n, &ae);
        exactOut.clear();
        exactOk = decodeOne(exact, p, n, &exactOut, 1024, nullptr);
      }
      ej << "  \"small_output_buffer\": {"
         << "\"firstNonZeroAu\":" << firstNonZeroAu
         << ",\"auKMax512Ok\":" << jbool(okK)
         << ",\"auKError\":" << jstr(stK.error)
         << ",\"auKFrames\":" << stK.frames
         << ",\"auK1AfterOk\":" << jbool(okK1)
         << ",\"auK1Frames\":" << stK1.frames
         << ",\"auK1EqualsRefK1\":" << jbool(afterOut == refK1)
         << ",\"auK1EqualsRefK\":" << jbool(afterOut == refK)
         << ",\"exact1024BufferOk\":" << jbool(exactOk)
         << ",\"exact1024MatchesRefK\":" << jbool(exactOut == refK)
         << "},\n";
    }

    // 3) Flush behaviour: after decoding AUs, and on a fresh decoder.
    {
      AacDecoder d;
      std::string e;
      d.open(la.audioSpecificConfig, &e);
      std::vector<int16_t> tmp;
      decodeOne(d, au0, au0Size, &tmp, 2048, nullptr);
      decodeOne(d, au1, au1Size, &tmp, 2048, nullptr);
      std::vector<int16_t> fbuf(8192 * 2, 0);
      uint32_t fw = 0, fw2 = 0, fwFresh = 0;
      std::string fe, fe2, feFresh;
      const bool fr = d.flush(fbuf.data(), 8192, 3, &fw, &fe);
      bool allZero = true;
      for (size_t i = 0; i < static_cast<size_t>(fw) * 2; ++i)
        if (fbuf[i] != 0) { allZero = false; break; }
      std::fill(fbuf.begin(), fbuf.end(), 0);
      const bool fr2 = d.flush(fbuf.data(), 8192, 1, &fw2, &fe2);
      bool allZero2 = true;
      for (size_t i = 0; i < static_cast<size_t>(fw2) * 2; ++i)
        if (fbuf[i] != 0) { allZero2 = false; break; }
      AacDecoder fresh;
      std::string ef;
      fresh.open(la.audioSpecificConfig, &ef);
      std::vector<int16_t> fbufFresh(8192 * 2, 0);
      const bool frFresh = fresh.flush(fbufFresh.data(), 8192, 2, &fwFresh, &feFresh);
      bool allZeroFresh = true;
      for (size_t i = 0; i < static_cast<size_t>(fwFresh) * 2; ++i)
        if (fbufFresh[i] != 0) { allZeroFresh = false; break; }
      ej << "  \"flush_behaviour\": {"
         << "\"after2Aus_returned\":" << jbool(fr)
         << ",\"after2Aus_maxCalls\":3"
         << ",\"after2Aus_writtenFrames\":" << fw
         << ",\"after2Aus_allZero\":" << jbool(allZero)
         << ",\"after2Aus_error\":" << jstr(fe)
         << ",\"secondFlush_returned\":" << jbool(fr2)
         << ",\"secondFlush_writtenFrames\":" << fw2
         << ",\"secondFlush_allZero\":" << jbool(allZero2)
         << ",\"fresh_returned\":" << jbool(frFresh)
         << ",\"fresh_writtenFrames\":" << fwFresh
         << ",\"fresh_allZero\":" << jbool(allZeroFresh)
         << "},\n";
    }

    // 4) Split access unit across two Fill/Decode calls (non-silent AU K).
    {
      AacDecoder d;
      std::string e;
      d.open(la.audioSpecificConfig, &e);
      const auto& au = auBytes[firstNonZeroAu];
      const uint32_t auSize = static_cast<uint32_t>(au.size());
      const uint32_t half = auSize / 2;
      std::vector<int16_t> out1, out2;
      AacDecodeStatus st1, st2;
      const bool ok1 = decodeOne(d, au.data(), half, &out1, 2048, &st1);
      const bool ok2 = decodeOne(d, au.data() + half, auSize - half, &out2, 2048, &st2);
      std::vector<int16_t> combined = out1;
      combined.insert(combined.end(), out2.begin(), out2.end());
      ej << "  \"split_access_unit\": {"
         << "\"auIndex\":" << firstNonZeroAu
         << ",\"auSize\":" << auSize
         << ",\"firstHalfOk\":" << jbool(ok1)
         << ",\"firstHalfNeedMoreInput\":" << jbool(st1.needMoreInput)
         << ",\"firstHalfError\":" << jstr(st1.error)
         << ",\"firstHalfFrames\":" << st1.frames
         << ",\"secondHalfOk\":" << jbool(ok2)
         << ",\"secondHalfNeedMoreInput\":" << jbool(st2.needMoreInput)
         << ",\"secondHalfError\":" << jstr(st2.error)
         << ",\"secondHalfFrames\":" << st2.frames
         << ",\"combinedMatchesRefK\":" << jbool(combined == refK)
         << "},\n";
    }

    // 5) Garbage AU then valid non-silent AU (error recovery) on a fresh
    // decoder primed with the same access units up to K.
    {
      AacDecoder d;
      std::string e;
      d.open(la.audioSpecificConfig, &e);
      const uint8_t junk[8] = {0xff, 0xff, 0xff, 0xff, 0, 1, 2, 3};
      std::vector<int16_t> jout;
      AacDecodeStatus stJ;
      const bool okJ = decodeOne(d, junk, sizeof(junk), &jout, 2048, &stJ);
      // A brand-new decoder opening straight onto junk + a non-silent AU.
      AacDecoder d2;
      d2.open(la.audioSpecificConfig, &e);
      std::vector<int16_t> jout2;
      AacDecodeStatus stJ2;
      const bool okJ2 = decodeOne(d2, junk, sizeof(junk), &jout2, 2048, &stJ2);
      std::vector<int16_t> after;
      AacDecodeStatus stA;
      const bool okA = decodeOne(d2, auBytes[firstNonZeroAu].data(),
                                 static_cast<uint32_t>(auBytes[firstNonZeroAu].size()),
                                 &after, 2048, &stA);
      ej << "  \"garbage_access_unit\": {"
         << "\"garbageOk\":" << jbool(okJ)
         << ",\"garbageNeedMoreInput\":" << jbool(stJ.needMoreInput)
         << ",\"garbageError\":" << jstr(stJ.error)
         << ",\"garbageFrames\":" << stJ.frames
         << ",\"freshGarbageOk\":" << jbool(okJ2)
         << ",\"freshGarbageError\":" << jstr(stJ2.error)
         << ",\"validAfterOk\":" << jbool(okA)
         << ",\"validAfterError\":" << jstr(stA.error)
         << ",\"validAfterMatchesRefK\":" << jbool(after == refK)
         << "},\n";
    }

    // 6) Invalid / odd AudioSpecificConfig values.
    {
      struct AscCase { const char* name; std::vector<uint8_t> asc; };
      const std::vector<AscCase> cases = {
          {"empty", {}},
          {"one_byte_0x10", {0x10}},
          {"one_byte_0x11", {0x11}},
          {"ff_ff", {0xff, 0xff}},
          {"00_00", {0x00, 0x00}},
          {"1190_valid_lc_48k_stereo", {0x11, 0x90}},
          {"1190_plus_trailing_00", {0x11, 0x90, 0x00}},
          {"1188_lc_48k_mono", {0x11, 0x88}},
      };
      ej << "  \"asc_cases\": [\n";
      for (size_t i = 0; i < cases.size(); ++i) {
        AacDecoder d;
        std::string e;
        const bool ok = d.open(cases[i].asc, &e);
        const AacDecoderInfo inf = d.info();
        ej << "    {\"name\":" << jstr(cases[i].name)
           << ",\"open\":" << jbool(ok)
           << ",\"error\":" << jstr(e)
           << ",\"sampleRate\":" << inf.sampleRate
           << ",\"channels\":" << inf.channels
           << ",\"frameSize\":" << inf.frameSize
           << ",\"outputDelay\":" << inf.outputDelay
           << "}" << (i + 1 == cases.size() ? "\n" : ",\n");
      }
      ej << "  ],\n";
    }

    // 7) Error paths: decode before open, null args, reopen lifecycle.
    {
      AacDecoder d;
      int16_t buf[16] = {0};
      const AacDecodeStatus stClosed = d.decodeAccessUnit(au0, au0Size, buf, 8);
      const bool flushClosed = d.flush(buf, 8, 1, nullptr, nullptr);
      std::string e1, e2;
      const bool open1 = d.open(la.audioSpecificConfig, &e1);
      const bool open2 = d.open({0x10}, &e2);  // fails after close?
      const bool isOpenAfterFailedReopen = d.isOpen();
      ej << "  \"error_paths\": {"
         << "\"closedDecodeOk\":" << jbool(stClosed.ok)
         << ",\"closedDecodeError\":" << jstr(stClosed.error)
         << ",\"closedFlushReturned\":" << jbool(flushClosed)
         << ",\"openValid\":" << jbool(open1)
         << ",\"reopenInvalidOk\":" << jbool(open2)
         << ",\"reopenInvalidError\":" << jstr(e2)
         << ",\"isOpenAfterFailedReopen\":" << jbool(isOpenAfterFailedReopen)
         << "},\n";
    }

    // 8) T_FAM_RULE_CUTIN no-audio edge path.
    {
      Mp4Demuxer cutin;
      std::string e;
      const bool ok = !cutinPath.empty() && cutin.openFile(cutinPath, &e);
      const auto& a = cutin.audio();
      const uint8_t* p = nullptr;
      uint32_t n = 0;
      std::string be1, be2;
      const bool bad1 = cutin.audioSampleData(0, &p, &n, &be1);
      std::vector<uint8_t> v;
      const bool bad2 = cutin.readAudioSample(0, &v, &be2);
      AacDecoder d;
      std::string ae;
      const bool ascOpen = d.open(a.audioSpecificConfig, &ae);
      ej << "  \"no_audio_cutin\": {"
         << "\"opened\":" << jbool(ok)
         << ",\"audioPresent\":" << jbool(a.present)
         << ",\"audioSamplesSize\":" << cutin.audioSamples().size()
         << ",\"durationSeconds\":" << a.durationSeconds
         << ",\"videoSamples\":" << cutin.videoSamples().size()
         << ",\"audioSampleData0Ok\":" << jbool(bad1)
         << ",\"audioSampleData0Error\":" << jstr(be1)
         << ",\"readAudioSample0Ok\":" << jbool(bad2)
         << ",\"readAudioSample0Error\":" << jstr(be2)
         << ",\"openEmptyAscOk\":" << jbool(ascOpen)
         << ",\"openEmptyAscError\":" << jstr(ae)
         << "},\n";
    }

    // 9) Movie0 (T_EVENT_010_090.mp4) B-frame video + silent AAC track.
    {
      Mp4Demuxer m0;
      std::string e;
      const bool ok = !movie0Path.empty() && m0.openFile(movie0Path, &e);
      const auto& va = m0.video();
      const auto& aa = m0.audio();
      int ptsNeDts = 0;
      for (const auto& s : m0.videoSamples()) if (s.pts != s.dts) ++ptsNeDts;
      ej << "  \"movie0\": {"
         << "\"opened\":" << jbool(ok)
         << ",\"videoSamples\":" << m0.videoSamples().size()
         << ",\"videoPtsNeDts\":" << ptsNeDts
         << ",\"videoEditMediaTime\":" << va.editMediaTime
         << ",\"audioPresent\":" << jbool(aa.present)
         << ",\"audioSamples\":" << m0.audioSamples().size()
         << ",\"audioEditMediaTime\":" << aa.editMediaTime
         << ",\"audioDurationSeconds\":" << aa.durationSeconds
         << ",\"audioPtsSeconds0\":" << m0.audioPtsSeconds(0)
         << ",\"audioPtsSecondsLast\":" << m0.audioPtsSeconds(
                m0.audioSamples().empty() ? 0u
                                          : static_cast<uint32_t>(m0.audioSamples().size() - 1))
         << "}\n";
    }
  }
  ej << "}\n";
  ej.close();
  std::cout << "movies=" << movies.size() << " wrote " << (outDir / "verify.jsonl").string()
            << " and edge_cases.json\n";
  return 0;
}
