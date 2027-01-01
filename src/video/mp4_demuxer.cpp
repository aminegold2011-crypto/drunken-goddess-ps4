#include "mp4_demuxer.h"

#include <algorithm>
#include <cstdio>
#include <cstring>
#include <limits>
#include <utility>

namespace dg::video {
namespace {

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}

bool fail(std::string* error, const std::string& message) {
  setError(error, message);
  return false;
}

constexpr uint32_t fcc(char a, char b, char c, char d) noexcept {
  return (static_cast<uint32_t>(static_cast<uint8_t>(a)) << 24) |
         (static_cast<uint32_t>(static_cast<uint8_t>(b)) << 16) |
         (static_cast<uint32_t>(static_cast<uint8_t>(c)) << 8) |
         static_cast<uint32_t>(static_cast<uint8_t>(d));
}

uint16_t be16(const uint8_t* p) noexcept {
  return static_cast<uint16_t>((static_cast<uint16_t>(p[0]) << 8) | p[1]);
}

uint32_t be32(const uint8_t* p) noexcept {
  return (static_cast<uint32_t>(p[0]) << 24) |
         (static_cast<uint32_t>(p[1]) << 16) |
         (static_cast<uint32_t>(p[2]) << 8) | static_cast<uint32_t>(p[3]);
}

uint64_t be64(const uint8_t* p) noexcept {
  return (static_cast<uint64_t>(be32(p)) << 32) | be32(p + 4);
}

std::string fccString(uint32_t value) {
  std::string out(4, '\0');
  out[0] = static_cast<char>((value >> 24) & 0xffu);
  out[1] = static_cast<char>((value >> 16) & 0xffu);
  out[2] = static_cast<char>((value >> 8) & 0xffu);
  out[3] = static_cast<char>(value & 0xffu);
  return out;
}

struct Box {
  uint32_t type = 0;
  uint64_t start = 0;    // offset of the box header
  uint64_t payload = 0;  // offset of the payload (after header)
  uint64_t end = 0;      // one past the last byte of the box
};

bool readBox(const uint8_t* d, uint64_t size, uint64_t offset, uint64_t limit,
             Box* out, std::string* error, const char* context) {
  if (limit > size || offset > limit || limit - offset < 8) {
    return fail(error, std::string("MP4: truncated box header in ") + context);
  }
  uint64_t boxSize = be32(d + offset);
  const uint32_t type = be32(d + offset + 4);
  uint64_t header = 8;
  if (boxSize == 1) {
    if (limit - offset < 16) {
      return fail(error, std::string("MP4: truncated 64-bit box header in ") +
                             context);
    }
    boxSize = be64(d + offset + 8);
    header = 16;
  } else if (boxSize == 0) {
    boxSize = limit - offset;
  }
  if (boxSize < header || boxSize > limit - offset) {
    return fail(error, std::string("MP4: box '") + fccString(type) +
                           "' has invalid size in " + context);
  }
  out->type = type;
  out->start = offset;
  out->payload = offset + header;
  out->end = offset + boxSize;
  return true;
}

bool readChildBoxes(const uint8_t* d, uint64_t size, uint64_t begin,
                    uint64_t end, std::vector<Box>* out, std::string* error,
                    const char* context) {
  out->clear();
  uint64_t pos = begin;
  while (pos < end) {
    Box box;
    if (!readBox(d, size, pos, end, &box, error, context)) {
      return false;
    }
    out->push_back(box);
    pos = box.end;
  }
  return true;
}

const Box* findBox(const std::vector<Box>& boxes, uint32_t type) noexcept {
  for (const Box& box : boxes) {
    if (box.type == type) {
      return &box;
    }
  }
  return nullptr;
}

// Parses mvhd/mdhd payload. `timescale` and `duration` are in movie/media
// units depending on the box.
bool parseTimeHeader(const uint8_t* d, const Box& box, uint64_t* timescale,
                     uint64_t* duration, std::string* error,
                     const char* name) {
  const uint64_t payloadSize = box.end - box.payload;
  if (payloadSize < 4) {
    return fail(error, std::string("MP4: ") + name + " box truncated");
  }
  const uint8_t* p = d + box.payload;
  const uint8_t version = p[0];
  if (version == 0) {
    if (payloadSize < 20) {
      return fail(error, std::string("MP4: ") + name + " v0 box truncated");
    }
    *timescale = be32(p + 12);
    *duration = be32(p + 16);
  } else if (version == 1) {
    if (payloadSize < 32) {
      return fail(error, std::string("MP4: ") + name + " v1 box truncated");
    }
    *timescale = be32(p + 20);
    *duration = be64(p + 24);
  } else {
    return fail(error, std::string("MP4: unsupported ") + name + " version " +
                           std::to_string(version));
  }
  if (*timescale == 0) {
    return fail(error, std::string("MP4: ") + name + " timescale is zero");
  }
  return true;
}

bool parseTkhd(const uint8_t* d, const Box& box, uint32_t* trackId,
               uint32_t* width, uint32_t* height, std::string* error) {
  const uint64_t payloadSize = box.end - box.payload;
  if (payloadSize < 4) {
    return fail(error, "MP4: tkhd box truncated");
  }
  const uint8_t* p = d + box.payload;
  const uint8_t version = p[0];
  if (version == 0) {
    if (payloadSize < 84) {
      return fail(error, "MP4: tkhd v0 box truncated");
    }
    *trackId = be32(p + 12);
    *width = be32(p + 76) >> 16;
    *height = be32(p + 80) >> 16;
  } else if (version == 1) {
    if (payloadSize < 96) {
      return fail(error, "MP4: tkhd v1 box truncated");
    }
    *trackId = be32(p + 20);
    *width = be32(p + 88) >> 16;
    *height = be32(p + 92) >> 16;
  } else {
    return fail(error, "MP4: unsupported tkhd version " +
                           std::to_string(version));
  }
  return true;
}

bool parseElst(const uint8_t* d, const Box& box, int64_t* editMediaTime,
               uint64_t* editSegmentDuration, std::string* error) {
  *editMediaTime = 0;
  if (editSegmentDuration != nullptr) *editSegmentDuration = 0;
  const uint64_t payloadSize = box.end - box.payload;
  if (payloadSize < 8) {
    return fail(error, "MP4: elst box truncated");
  }
  const uint8_t* p = d + box.payload;
  const uint8_t version = p[0];
  const uint32_t entryCount = be32(p + 4);
  const uint64_t entrySize = version == 0 ? 12 : 20;
  if (version > 1) {
    return fail(error, "MP4: unsupported elst version " +
                           std::to_string(version));
  }
  if (static_cast<uint64_t>(entryCount) * entrySize > payloadSize - 8) {
    return fail(error, "MP4: elst entries exceed box");
  }
  if (entryCount > 0) {
    if (version == 0) {
      if (editSegmentDuration != nullptr) {
        *editSegmentDuration = be32(p + 8);
      }
      *editMediaTime = static_cast<int32_t>(be32(p + 12));
    } else {
      if (editSegmentDuration != nullptr) {
        *editSegmentDuration = be64(p + 8);
      }
      *editMediaTime = static_cast<int64_t>(be64(p + 16));
    }
    if (*editMediaTime < 0) {
      *editMediaTime = 0;  // empty edit (dwell); no media offset
    }
  }
  return true;
}

struct StblTables {
  bool hasStsd = false;
  bool hasStts = false;
  bool hasStss = false;
  bool hasStsz = false;
  bool hasStsc = false;
  bool hasStco = false;
  bool hasCtts = false;
  Box stsd;
  std::vector<std::pair<uint32_t, uint32_t>> stts;  // count, delta
  std::vector<uint32_t> stss;                       // 1-based sync numbers
  uint32_t fixedSampleSize = 0;
  uint32_t sampleCount = 0;
  std::vector<uint32_t> sampleSizes;
  std::vector<std::pair<uint32_t, uint32_t>> stsc;  // first_chunk, spc
  std::vector<uint64_t> chunkOffsets;
  struct CttsEntry {
    uint32_t count = 0;
    int64_t offset = 0;
  };
  std::vector<CttsEntry> ctts;
};

bool parseStblTables(const uint8_t* d, uint64_t size, const Box& stbl,
                     StblTables* t, std::string* error) {
  std::vector<Box> kids;
  if (!readChildBoxes(d, size, stbl.payload, stbl.end, &kids, error, "stbl")) {
    return false;
  }
  for (const Box& box : kids) {
    const uint64_t payloadSize = box.end - box.payload;
    const uint8_t* p = d + box.payload;
    if (box.type == fcc('s', 't', 's', 'd')) {
      t->hasStsd = true;
      t->stsd = box;
    } else if (box.type == fcc('s', 't', 't', 's')) {
      if (payloadSize < 8) {
        return fail(error, "MP4: stts box truncated");
      }
      const uint32_t count = be32(p + 4);
      if (static_cast<uint64_t>(count) * 8 > payloadSize - 8) {
        return fail(error, "MP4: stts entries exceed box");
      }
      t->hasStts = true;
      t->stts.clear();
      t->stts.reserve(count);
      for (uint32_t i = 0; i < count; ++i) {
        const uint32_t sampleCount = be32(p + 8 + i * 8);
        const uint32_t delta = be32(p + 12 + i * 8);
        if (sampleCount == 0) {
          return fail(error, "MP4: stts entry has zero sample count");
        }
        t->stts.emplace_back(sampleCount, delta);
      }
    } else if (box.type == fcc('s', 't', 's', 's')) {
      if (payloadSize < 8) {
        return fail(error, "MP4: stss box truncated");
      }
      const uint32_t count = be32(p + 4);
      if (static_cast<uint64_t>(count) * 4 > payloadSize - 8) {
        return fail(error, "MP4: stss entries exceed box");
      }
      t->hasStss = true;
      t->stss.clear();
      t->stss.reserve(count);
      for (uint32_t i = 0; i < count; ++i) {
        t->stss.push_back(be32(p + 8 + i * 4));
      }
    } else if (box.type == fcc('s', 't', 's', 'z')) {
      if (payloadSize < 12) {
        return fail(error, "MP4: stsz box truncated");
      }
      t->hasStsz = true;
      t->fixedSampleSize = be32(p + 4);
      t->sampleCount = be32(p + 8);
      if (t->sampleCount > 4000000u) {
        return fail(error, "MP4: implausible sample count in stsz");
      }
      t->sampleSizes.clear();
      if (t->fixedSampleSize == 0) {
        if (static_cast<uint64_t>(t->sampleCount) * 4 > payloadSize - 12) {
          return fail(error, "MP4: stsz sample sizes exceed box");
        }
        t->sampleSizes.reserve(t->sampleCount);
        for (uint32_t i = 0; i < t->sampleCount; ++i) {
          t->sampleSizes.push_back(be32(p + 12 + i * 4));
        }
      }
    } else if (box.type == fcc('s', 't', 's', 'c')) {
      if (payloadSize < 8) {
        return fail(error, "MP4: stsc box truncated");
      }
      const uint32_t count = be32(p + 4);
      if (static_cast<uint64_t>(count) * 12 > payloadSize - 8) {
        return fail(error, "MP4: stsc entries exceed box");
      }
      t->hasStsc = true;
      t->stsc.clear();
      t->stsc.reserve(count);
      uint32_t lastFirstChunk = 0;
      for (uint32_t i = 0; i < count; ++i) {
        const uint32_t firstChunk = be32(p + 8 + i * 12);
        const uint32_t samplesPerChunk = be32(p + 12 + i * 12);
        if (firstChunk == 0 || samplesPerChunk == 0) {
          return fail(error, "MP4: invalid stsc entry (zero chunk/count)");
        }
        if (i > 0 && firstChunk <= lastFirstChunk) {
          return fail(error, "MP4: stsc first_chunk values are not ascending");
        }
        lastFirstChunk = firstChunk;
        t->stsc.emplace_back(firstChunk, samplesPerChunk);
      }
    } else if (box.type == fcc('s', 't', 'c', 'o') ||
               box.type == fcc('c', 'o', '6', '4')) {
      const bool wide = box.type == fcc('c', 'o', '6', '4');
      const uint64_t entrySize = wide ? 8 : 4;
      if (payloadSize < 8) {
        return fail(error, "MP4: chunk offset box truncated");
      }
      const uint32_t count = be32(p + 4);
      if (static_cast<uint64_t>(count) * entrySize > payloadSize - 8) {
        return fail(error, "MP4: chunk offset entries exceed box");
      }
      t->hasStco = true;
      t->chunkOffsets.clear();
      t->chunkOffsets.reserve(count);
      for (uint32_t i = 0; i < count; ++i) {
        t->chunkOffsets.push_back(wide ? be64(p + 8 + i * 8)
                                       : static_cast<uint64_t>(
                                             be32(p + 8 + i * 4)));
      }
    } else if (box.type == fcc('c', 't', 't', 's')) {
      if (payloadSize < 8) {
        return fail(error, "MP4: ctts box truncated");
      }
      const uint8_t version = p[0];
      const uint32_t count = be32(p + 4);
      if (static_cast<uint64_t>(count) * 8 > payloadSize - 8) {
        return fail(error, "MP4: ctts entries exceed box");
      }
      t->hasCtts = true;
      t->ctts.clear();
      t->ctts.reserve(count);
      for (uint32_t i = 0; i < count; ++i) {
        StblTables::CttsEntry entry;
        entry.count = be32(p + 8 + i * 8);
        const uint32_t raw = be32(p + 12 + i * 8);
        // Version 0 offsets are unsigned; version 1 offsets are signed.
        entry.offset = version == 1 ? static_cast<int64_t>(
                                          static_cast<int32_t>(raw))
                                    : static_cast<int64_t>(raw);
        if (entry.count == 0) {
          return fail(error, "MP4: ctts entry has zero sample count");
        }
        t->ctts.push_back(entry);
      }
    }
  }
  return true;
}

bool buildSamples(const StblTables& t, uint64_t fileSize,
                  std::vector<Mp4Sample>* samples, uint64_t* totalTicks,
                  uint32_t* keyframeCount, std::string* error) {
  if (!t.hasStts || !t.hasStsz || !t.hasStsc || !t.hasStco) {
    return fail(error,
                "MP4: sample table incomplete (stts/stsz/stsc/stco/stco64 "
                "required)");
  }
  if (t.sampleCount == 0) {
    return fail(error, "MP4: track has zero samples");
  }
  const uint32_t n = t.sampleCount;
  std::vector<uint32_t> sizes(n);
  if (t.fixedSampleSize != 0) {
    std::fill(sizes.begin(), sizes.end(), t.fixedSampleSize);
  } else {
    if (t.sampleSizes.size() != n) {
      return fail(error, "MP4: stsz sample size count mismatch");
    }
    sizes = t.sampleSizes;
  }

  samples->assign(n, Mp4Sample{});

  // Decode timestamps + durations from stts.
  uint64_t sampleIdx = 0;
  uint64_t dts = 0;
  uint64_t total = 0;
  for (const auto& run : t.stts) {
    if (sampleIdx + run.first > n) {
      return fail(error, "MP4: stts describes more samples than stsz");
    }
    for (uint32_t i = 0; i < run.first; ++i) {
      const uint64_t idx = sampleIdx + i;
      (*samples)[idx].dts = static_cast<int64_t>(dts);
      (*samples)[idx].duration = run.second;
      dts += run.second;
      if (dts < run.second) {
        return fail(error, "MP4: stts timestamp overflow");
      }
    }
    total += static_cast<uint64_t>(run.first) * run.second;
    if (total < static_cast<uint64_t>(run.first) * run.second) {
      return fail(error, "MP4: stts duration overflow");
    }
    sampleIdx += run.first;
  }
  if (sampleIdx != n) {
    return fail(error, "MP4: stts covers fewer samples than stsz");
  }
  for (Mp4Sample& s : *samples) {
    s.pts = s.dts;
  }

  // Composition offsets from ctts (optional; absent for the uniform720 pack).
  if (t.hasCtts) {
    sampleIdx = 0;
    for (const auto& run : t.ctts) {
      if (sampleIdx + run.count > n) {
        return fail(error, "MP4: ctts describes more samples than stsz");
      }
      for (uint32_t i = 0; i < run.count; ++i) {
        (*samples)[sampleIdx + i].pts += run.offset;
      }
      sampleIdx += run.count;
    }
    if (sampleIdx != n) {
      return fail(error, "MP4: ctts covers fewer samples than stsz");
    }
  }

  // Sample data offsets from stsc + chunk offset tables.
  if (t.stsc.empty() || t.chunkOffsets.empty()) {
    return fail(error, "MP4: stsc/stco tables are empty");
  }
  if (t.stsc.front().first == 0) {
    return fail(error, "MP4: stsc first_chunk must be 1-based");
  }
  const uint32_t chunkCount = static_cast<uint32_t>(t.chunkOffsets.size());
  sampleIdx = 0;
  for (size_t runIndex = 0; runIndex < t.stsc.size(); ++runIndex) {
    const uint32_t firstChunk = t.stsc[runIndex].first;
    const uint32_t samplesPerChunk = t.stsc[runIndex].second;
    const uint32_t lastChunk =
        runIndex + 1 < t.stsc.size() ? t.stsc[runIndex + 1].first - 1
                                     : chunkCount;
    if (firstChunk > chunkCount || lastChunk < firstChunk) {
      return fail(error, "MP4: stsc references chunks outside stco/co64");
    }
    for (uint32_t chunk = firstChunk; chunk <= lastChunk; ++chunk) {
      uint64_t offset = t.chunkOffsets[chunk - 1];
      for (uint32_t s = 0; s < samplesPerChunk; ++s) {
        if (sampleIdx >= n) {
          return fail(error, "MP4: stsc describes more samples than stsz");
        }
        Mp4Sample& sample = (*samples)[sampleIdx];
        if (offset > fileSize) {
          return fail(error, "MP4: sample " + std::to_string(sampleIdx) +
                                 " extends past end of file");
        }
        sample.offset = offset;
        sample.size = sizes[sampleIdx];
        if (sample.size > fileSize - offset) {
          return fail(error, "MP4: sample " + std::to_string(sampleIdx) +
                                 " extends past end of file");
        }
        offset += sample.size;
        ++sampleIdx;
      }
    }
  }
  if (sampleIdx != n) {
    return fail(error, "MP4: stsc covers fewer samples than stsz");
  }

  // Sync samples (keyframes). Absent stss => every sample is a sync sample.
  uint32_t keys = 0;
  if (!t.hasStss) {
    for (Mp4Sample& sample : *samples) {
      sample.keyframe = true;
      ++keys;
    }
  } else {
    if (t.stss.empty()) {
      return fail(error, "MP4: stss lists no sync samples");
    }
    for (uint32_t syncNumber : t.stss) {
      if (syncNumber == 0 || syncNumber > n) {
        return fail(error, "MP4: stss sync sample out of range");
      }
      Mp4Sample& sample = (*samples)[syncNumber - 1];
      if (!sample.keyframe) {
        sample.keyframe = true;
        ++keys;
      }
    }
  }

  *totalTicks = total;
  *keyframeCount = keys;
  return true;
}

bool parseAvcC(const uint8_t* d, const Box& box, Mp4VideoTrackInfo* video,
               std::string* error) {
  const uint64_t payloadSize = box.end - box.payload;
  if (payloadSize < 7) {
    return fail(error, "MP4: avcC box truncated");
  }
  const uint8_t* p = d + box.payload;
  if (p[0] != 1) {
    return fail(error, "MP4: unsupported avcC configurationVersion " +
                           std::to_string(p[0]));
  }
  video->nalLengthSize = static_cast<uint8_t>((p[4] & 0x03u) + 1u);
  const uint32_t numSps = p[5] & 0x1fu;
  size_t pos = 6;
  for (uint32_t i = 0; i < numSps; ++i) {
    if (pos + 2 > payloadSize) {
      return fail(error, "MP4: avcC SPS length truncated");
    }
    const uint16_t len = be16(p + pos);
    pos += 2;
    if (len == 0 || pos + len > payloadSize) {
      return fail(error, "MP4: avcC SPS payload truncated");
    }
    video->sps.emplace_back(p + pos, p + pos + len);
    pos += len;
  }
  if (pos >= payloadSize) {
    return fail(error, "MP4: avcC missing PPS count");
  }
  const uint32_t numPps = p[pos++];
  for (uint32_t i = 0; i < numPps; ++i) {
    if (pos + 2 > payloadSize) {
      return fail(error, "MP4: avcC PPS length truncated");
    }
    const uint16_t len = be16(p + pos);
    pos += 2;
    if (len == 0 || pos + len > payloadSize) {
      return fail(error, "MP4: avcC PPS payload truncated");
    }
    video->pps.emplace_back(p + pos, p + pos + len);
    pos += len;
  }
  return true;
}

bool parseVideoStsd(const uint8_t* d, uint64_t size, const Box& stsd,
                    Mp4VideoTrackInfo* video, std::string* error) {
  const uint64_t payloadSize = stsd.end - stsd.payload;
  if (payloadSize < 8) {
    return fail(error, "MP4: video stsd box truncated");
  }
  const uint8_t* p = d + stsd.payload;
  const uint32_t entryCount = be32(p + 4);
  if (entryCount == 0) {
    return fail(error, "MP4: video stsd has no sample entries");
  }
  uint64_t pos = stsd.payload + 8;
  std::string unsupported;
  for (uint32_t i = 0; i < entryCount && pos < stsd.end; ++i) {
    Box entry;
    if (!readBox(d, size, pos, stsd.end, &entry, error,
                 "video stsd entry")) {
      return false;
    }
    pos = entry.end;
    if (entry.type == fcc('a', 'v', 'c', '1') ||
        entry.type == fcc('a', 'v', 'c', '3')) {
      if (entry.end - entry.payload < 78) {
        return fail(error, "MP4: avc sample entry truncated");
      }
      const uint8_t* ep = d + entry.payload;
      const uint16_t width = be16(ep + 24);
      const uint16_t height = be16(ep + 26);
      std::vector<Box> kids;
      if (!readChildBoxes(d, size, entry.payload + 78, entry.end, &kids,
                          error, "avc sample entry")) {
        return false;
      }
      const Box* avcc = findBox(kids, fcc('a', 'v', 'c', 'C'));
      if (avcc == nullptr) {
        return fail(error, "MP4: avc sample entry has no avcC box");
      }
      if (!parseAvcC(d, *avcc, video, error)) {
        return false;
      }
      if (video->sps.empty() || video->pps.empty()) {
        return fail(error, "MP4: avcC box has no SPS/PPS parameter sets");
      }
      video->codec = fccString(entry.type);
      if (width != 0 && video->width == 0) {
        video->width = width;
      }
      if (height != 0 && video->height == 0) {
        video->height = height;
      }
      video->present = true;
      return true;
    }
    unsupported = fccString(entry.type);
  }
  return fail(error,
              "MP4: unsupported video sample entry '" + unsupported +
                  "' (only H.264 avc1/avc3 is supported)");
}

bool readAudioSpecificConfig(const std::vector<uint8_t>& asc,
                             Mp4AudioTrackInfo* audio, std::string* error) {
  static const uint32_t kSampleRates[13] = {96000, 88200, 64000, 48000, 44100,
                                            32000, 24000, 22050, 16000, 12000,
                                            11025, 8000,  7350};
  if (asc.empty()) {
    return fail(error, "MP4: empty AAC AudioSpecificConfig");
  }
  size_t bitPos = 0;
  const size_t totalBits = asc.size() * 8;
  const auto readBits = [&](uint32_t count, uint32_t* out) -> bool {
    if (count > 32 || bitPos + count > totalBits) {
      return false;
    }
    uint32_t value = 0;
    for (uint32_t i = 0; i < count; ++i) {
      const uint8_t byte = asc[bitPos >> 3];
      const uint32_t bit = (byte >> (7 - (bitPos & 7))) & 1u;
      value = (value << 1) | bit;
      ++bitPos;
    }
    *out = value;
    return true;
  };
  uint32_t objectType = 0;
  if (!readBits(5, &objectType)) {
    return fail(error, "MP4: AAC AudioSpecificConfig truncated (object type)");
  }
  if (objectType == 31) {
    uint32_t ext = 0;
    if (!readBits(6, &ext)) {
      return fail(error, "MP4: AAC AudioSpecificConfig truncated (ext type)");
    }
    objectType = 32 + ext;
  }
  uint32_t sampleRateIndex = 0;
  if (!readBits(4, &sampleRateIndex)) {
    return fail(error, "MP4: AAC AudioSpecificConfig truncated (sample rate)");
  }
  uint32_t sampleRate = 0;
  if (sampleRateIndex == 15) {
    if (!readBits(24, &sampleRate)) {
      return fail(error,
                  "MP4: AAC AudioSpecificConfig truncated (explicit rate)");
    }
  } else if (sampleRateIndex < 13) {
    sampleRate = kSampleRates[sampleRateIndex];
  } else {
    return fail(error, "MP4: AAC AudioSpecificConfig invalid sampling index");
  }
  uint32_t channelConfig = 0;
  if (!readBits(4, &channelConfig)) {
    return fail(error, "MP4: AAC AudioSpecificConfig truncated (channels)");
  }
  uint32_t channels = 0;
  if (channelConfig >= 1 && channelConfig <= 6) {
    channels = channelConfig;
  } else if (channelConfig == 7) {
    channels = 8;
  }
  audio->audioObjectType = objectType;
  audio->sampleRate = sampleRate;
  if (channels != 0) {
    audio->channels = channels;
  }
  audio->aacLc = objectType == 2;
  return true;
}

bool parseEsdsDescriptorRange(const uint8_t* d, size_t pos, size_t end,
                              int depth, Mp4AudioTrackInfo* audio,
                              std::vector<uint8_t>* asc, bool* foundAsc,
                              std::string* error) {
  if (depth > 6) {
    return fail(error, "MP4: esds descriptor nesting too deep");
  }
  while (pos < end) {
    const uint8_t tag = d[pos++];
    uint32_t len = 0;
    bool complete = false;
    for (int i = 0; i < 4; ++i) {
      if (pos >= end) {
        return fail(error, "MP4: esds descriptor length truncated");
      }
      const uint8_t b = d[pos++];
      len = (len << 7) | (b & 0x7fu);
      if ((b & 0x80u) == 0) {
        complete = true;
        break;
      }
    }
    if (!complete) {
      return fail(error, "MP4: esds descriptor length too long");
    }
    if (len > end - pos) {
      return fail(error, "MP4: esds descriptor exceeds esds box");
    }
    const size_t p = pos;
    const size_t pe = pos + len;
    pos = pe;
    if (tag == 0x03) {  // ES_Descriptor
      if (pe - p < 3) {
        return fail(error, "MP4: esds ES_Descriptor truncated");
      }
      const uint8_t flags = d[p + 2];
      size_t q = p + 3;
      if (flags & 0x80u) {  // streamDependenceFlag
        if (pe - q < 2) {
          return fail(error, "MP4: esds ES_Descriptor dependency truncated");
        }
        q += 2;
      }
      if (flags & 0x40u) {  // URL_Flag
        if (pe - q < 1 || static_cast<size_t>(d[q]) > pe - q - 1) {
          return fail(error, "MP4: esds ES_Descriptor URL truncated");
        }
        q += 1 + d[q];
      }
      if (flags & 0x20u) {  // OCRstreamFlag
        if (pe - q < 2) {
          return fail(error, "MP4: esds ES_Descriptor OCR truncated");
        }
        q += 2;
      }
      if (!parseEsdsDescriptorRange(d, q, pe, depth + 1, audio, asc,
                                    foundAsc, error)) {
        return false;
      }
    } else if (tag == 0x04) {  // DecoderConfigDescriptor
      if (pe - p < 13) {
        return fail(error, "MP4: esds DecoderConfigDescriptor truncated");
      }
      if (!parseEsdsDescriptorRange(d, p + 13, pe, depth + 1, audio, asc,
                                    foundAsc, error)) {
        return false;
      }
    } else if (tag == 0x05) {  // DecoderSpecificInfo
      asc->assign(d + p, d + pe);
      *foundAsc = true;
    }
  }
  return true;
}

bool parseAudioStsd(const uint8_t* d, uint64_t size, const Box& stsd,
                    Mp4AudioTrackInfo* audio, std::string* error) {
  const uint64_t payloadSize = stsd.end - stsd.payload;
  if (payloadSize < 8) {
    return fail(error, "MP4: audio stsd box truncated");
  }
  const uint8_t* p = d + stsd.payload;
  const uint32_t entryCount = be32(p + 4);
  uint64_t pos = stsd.payload + 8;
  for (uint32_t i = 0; i < entryCount && pos < stsd.end; ++i) {
    Box entry;
    if (!readBox(d, size, pos, stsd.end, &entry, error,
                 "audio stsd entry")) {
      return false;
    }
    pos = entry.end;
    if (entry.type != fcc('m', 'p', '4', 'a')) {
      continue;
    }
    if (entry.end - entry.payload < 28) {
      return fail(error, "MP4: mp4a sample entry truncated");
    }
    const uint8_t* ep = d + entry.payload;
    const uint16_t version = be16(ep + 8);
    const uint16_t channelCount = be16(ep + 16);
    const uint32_t sampleRate = be32(ep + 24) >> 16;
    uint64_t childOffset = 28;
    if (version == 1) {
      childOffset = 28 + 16;
    } else if (version == 2) {
      childOffset = 28 + 36;
    }
    if (childOffset > entry.end - entry.payload) {
      return fail(error, "MP4: mp4a sample entry version truncated");
    }
    std::vector<Box> kids;
    if (!readChildBoxes(d, size, entry.payload + childOffset, entry.end,
                        &kids, error, "mp4a sample entry")) {
      return false;
    }
    const Box* esds = findBox(kids, fcc('e', 's', 'd', 's'));
    if (esds == nullptr) {
      return fail(error, "MP4: mp4a sample entry has no esds box");
    }
    if (esds->end - esds->payload < 4) {
      return fail(error, "MP4: esds box truncated");
    }
    std::vector<uint8_t> asc;
    bool foundAsc = false;
    if (!parseEsdsDescriptorRange(d, static_cast<size_t>(esds->payload + 4),
                                  static_cast<size_t>(esds->end), 0, audio,
                                  &asc, &foundAsc, error)) {
      return false;
    }
    if (!foundAsc) {
      return fail(error, "MP4: esds box has no AudioSpecificConfig");
    }
    if (sampleRate != 0 && audio->sampleRate == 0) {
      audio->sampleRate = sampleRate;
    }
    if (channelCount != 0 && audio->channels == 0) {
      audio->channels = channelCount;
    }
    if (!readAudioSpecificConfig(asc, audio, error)) {
      return false;
    }
    audio->audioSpecificConfig = asc;
    audio->codec = audio->aacLc ? "aac-lc" : "aac";
    audio->present = true;
    return true;
  }
  return fail(error, "MP4: no mp4a audio sample entry found");
}

struct ParsedTrack {
  bool parsed = false;
  std::string handler;
  uint32_t trackId = 0;
  uint32_t tkhdWidth = 0;
  uint32_t tkhdHeight = 0;
  uint32_t timescale = 0;
  uint64_t mdhdDuration = 0;
  uint64_t editSegmentDuration = 0;  // elst movie-timescale ticks
  int64_t editMediaTime = 0;
  StblTables tables;
};

bool parseStblChildBoxes(const uint8_t* d, uint64_t size, const Box& stbl,
                         StblTables* tables, std::string* error) {
  return parseStblTables(d, size, stbl, tables, error);
}

bool parseTrack(const uint8_t* d, uint64_t size, const Box& trak,
                ParsedTrack* out, std::string* error) {
  std::vector<Box> kids;
  if (!readChildBoxes(d, size, trak.payload, trak.end, &kids, error, "trak")) {
    return false;
  }
  const Box* tkhd = findBox(kids, fcc('t', 'k', 'h', 'd'));
  const Box* edts = findBox(kids, fcc('e', 'd', 't', 's'));
  const Box* mdia = findBox(kids, fcc('m', 'd', 'i', 'a'));

  if (tkhd != nullptr) {
    if (!parseTkhd(d, *tkhd, &out->trackId, &out->tkhdWidth,
                   &out->tkhdHeight, error)) {
      return false;
    }
  }
  if (edts != nullptr) {
    std::vector<Box> edtsKids;
    if (!readChildBoxes(d, size, edts->payload, edts->end, &edtsKids, error,
                        "edts")) {
      return false;
    }
    const Box* elst = findBox(edtsKids, fcc('e', 'l', 's', 't'));
    if (elst != nullptr &&
        !parseElst(d, *elst, &out->editMediaTime, &out->editSegmentDuration,
                   error)) {
      return false;
    }
  }
  if (mdia == nullptr) {
    return true;  // not a media track; ignore
  }
  std::vector<Box> mdiaKids;
  if (!readChildBoxes(d, size, mdia->payload, mdia->end, &mdiaKids, error,
                      "mdia")) {
    return false;
  }
  const Box* mdhd = findBox(mdiaKids, fcc('m', 'd', 'h', 'd'));
  const Box* hdlr = findBox(mdiaKids, fcc('h', 'd', 'l', 'r'));
  const Box* minf = findBox(mdiaKids, fcc('m', 'i', 'n', 'f'));
  if (mdhd == nullptr || hdlr == nullptr || minf == nullptr) {
    return fail(error, "MP4: trak mdia is missing mdhd/hdlr/minf");
  }
  if (mdhd->end - mdhd->payload < 12) {
    return fail(error, "MP4: mdhd box truncated");
  }
  if (hdlr->end - hdlr->payload < 12) {
    return fail(error, "MP4: hdlr box truncated");
  }
  out->handler = fccString(be32(d + hdlr->payload + 8));
  uint64_t ts = 0;
  if (!parseTimeHeader(d, *mdhd, &ts, &out->mdhdDuration, error, "mdhd")) {
    return false;
  }
  out->timescale = static_cast<uint32_t>(ts);

  std::vector<Box> minfKids;
  if (!readChildBoxes(d, size, minf->payload, minf->end, &minfKids, error,
                      "minf")) {
    return false;
  }
  const Box* stbl = findBox(minfKids, fcc('s', 't', 'b', 'l'));
  if (stbl == nullptr) {
    return fail(error, "MP4: minf is missing stbl");
  }
  if (!parseStblChildBoxes(d, size, *stbl, &out->tables, error)) {
    return false;
  }
  out->parsed = true;
  return true;
}

}  // namespace

Mp4Demuxer::~Mp4Demuxer() { close(); }

void Mp4Demuxer::close() {
  data_.clear();
  data_.shrink_to_fit();
  open_ = false;
  majorBrand_.clear();
  video_ = Mp4VideoTrackInfo{};
  audio_ = Mp4AudioTrackInfo{};
  samples_.clear();
  audioSamples_.clear();
}

bool Mp4Demuxer::openFile(const std::string& path, std::string* error) {
  close();
  if (path.empty()) {
    return fail(error, "MP4: empty file path");
  }
  std::FILE* file = std::fopen(path.c_str(), "rb");
  if (file == nullptr) {
    return fail(error, "MP4: cannot open file '" + path + "'");
  }
  if (std::fseek(file, 0, SEEK_END) != 0) {
    std::fclose(file);
    return fail(error, "MP4: cannot seek file '" + path + "'");
  }
  const long fileSize = std::ftell(file);
  if (fileSize <= 0) {
    std::fclose(file);
    return fail(error, "MP4: file is empty or unseekable: '" + path + "'");
  }
  if (std::fseek(file, 0, SEEK_SET) != 0) {
    std::fclose(file);
    return fail(error, "MP4: cannot rewind file '" + path + "'");
  }
  data_.resize(static_cast<size_t>(fileSize));
  const size_t read = std::fread(data_.data(), 1, data_.size(), file);
  std::fclose(file);
  if (read != data_.size()) {
    close();
    return fail(error, "MP4: short read on file '" + path + "'");
  }
  std::string parseError;
  if (!parse(&parseError)) {
    close();
    setError(error, parseError);
    return false;
  }
  open_ = true;
  return true;
}

bool Mp4Demuxer::openMemory(const uint8_t* data, size_t size,
                            std::string* error) {
  close();
  if (data == nullptr || size == 0) {
    return fail(error, "MP4: empty input buffer");
  }
  data_.assign(data, data + size);
  std::string parseError;
  if (!parse(&parseError)) {
    close();
    setError(error, parseError);
    return false;
  }
  open_ = true;
  return true;
}

bool Mp4Demuxer::parse(std::string* error) {
  const uint8_t* d = data_.data();
  const uint64_t size = data_.size();
  std::vector<Box> top;
  if (!readChildBoxes(d, size, 0, size, &top, error, "file")) {
    return false;
  }
  const Box* moov = nullptr;
  for (const Box& box : top) {
    if (box.type == fcc('f', 't', 'y', 'p')) {
      if (box.end - box.payload < 4) {
        return fail(error, "MP4: ftyp box truncated");
      }
      majorBrand_ = fccString(be32(d + box.payload));
    } else if (box.type == fcc('m', 'o', 'o', 'v')) {
      if (moov != nullptr) {
        return fail(error, "MP4: multiple moov boxes");
      }
      moov = &box;
    }
  }
  if (moov == nullptr) {
    return fail(error, "MP4: missing moov box");
  }

  std::vector<Box> moovKids;
  if (!readChildBoxes(d, size, moov->payload, moov->end, &moovKids, error,
                      "moov")) {
    return false;
  }
  uint64_t movieTimescale = 0;
  uint64_t movieDuration = 0;
  const Box* mvhd = findBox(moovKids, fcc('m', 'v', 'h', 'd'));
  if (mvhd != nullptr) {
    if (!parseTimeHeader(d, *mvhd, &movieTimescale, &movieDuration, error,
                         "mvhd")) {
      return false;
    }
  }

  bool haveVideo = false;
  std::string videoError;
  bool haveAudio = false;
  for (const Box& box : moovKids) {
    if (box.type != fcc('t', 'r', 'a', 'k')) {
      continue;
    }
    ParsedTrack track;
    if (!parseTrack(d, size, box, &track, error)) {
      return false;
    }
    if (!track.parsed) {
      continue;
    }
    if (track.handler == "vide" && !haveVideo) {
      if (!track.tables.hasStsd) {
        return fail(error, "MP4: video track has no stsd box");
      }
      Mp4VideoTrackInfo info;
      info.trackId = track.trackId;
      info.width = track.tkhdWidth;
      info.height = track.tkhdHeight;
      info.timescale = track.timescale;
      info.editMediaTime = track.editMediaTime;
      std::string stsdError;
      if (!parseVideoStsd(d, size, track.tables.stsd, &info, &stsdError)) {
        if (videoError.empty()) {
          videoError = stsdError;
        }
        continue;
      }
      std::vector<Mp4Sample> samples;
      uint64_t totalTicks = 0;
      uint32_t keyframes = 0;
      if (!buildSamples(track.tables, size, &samples, &totalTicks, &keyframes,
                        error)) {
        return false;
      }
      info.sampleCount = static_cast<uint32_t>(samples.size());
      info.keyframeCount = keyframes;
      info.totalDurationTicks = totalTicks;
      if (info.timescale == 0) {
        return fail(error, "MP4: video track timescale is zero");
      }
      info.durationSeconds =
          static_cast<double>(totalTicks) / static_cast<double>(info.timescale);
      info.fps = info.durationSeconds > 0.0
                     ? static_cast<double>(info.sampleCount) /
                           info.durationSeconds
                     : 0.0;
      if (info.width == 0 || info.height == 0) {
        return fail(error, "MP4: video track has zero dimensions");
      }
      video_ = std::move(info);
      samples_ = std::move(samples);
      haveVideo = true;
    } else if (track.handler == "soun" && !haveAudio) {
      if (!track.tables.hasStsd) {
        continue;
      }
      Mp4AudioTrackInfo info;
      info.trackId = track.trackId;
      info.timescale = track.timescale;
      info.editMediaTime = track.editMediaTime;
      std::string stsdError;
      if (!parseAudioStsd(d, size, track.tables.stsd, &info, &stsdError)) {
        // Audio metadata is optional for video playback; keep the video
        // track usable when the audio sample entry is not AAC/mp4a.
        continue;
      }
      std::vector<Mp4Sample> audioSamples;
      uint64_t totalTicks = 0;
      uint32_t keyframes = 0;
      StblTables audioTables = track.tables;
      // Audio samples are not indexed by this demuxer; unless they have no
      // sync table, mark all sync so validation does not demand stss.
      audioTables.hasStss = false;
      if (!buildSamples(audioTables, size, &audioSamples, &totalTicks,
                        &keyframes, error)) {
        return false;
      }
      info.sampleCount = static_cast<uint32_t>(audioSamples.size());
      // Presentation duration: the edit-list segment duration (converted via
      // the mvhd movie timescale) trims encoder padding after the final AAC
      // sample (e.g. logo 40.541667 s = 1,946,000 PCM frames), while the mdhd
      // duration keeps whole 1024-sample access units (1,947,648). Fall back
      // to mdhd when no edit list is present.
      if (track.editSegmentDuration != 0 && movieTimescale != 0) {
        info.editDurationSeconds =
            static_cast<double>(track.editSegmentDuration) /
            static_cast<double>(movieTimescale);
      }
      const uint64_t audioDurationTicks =
          track.mdhdDuration != 0 ? track.mdhdDuration : totalTicks;
      if (info.editDurationSeconds > 0.0) {
        info.durationSeconds = info.editDurationSeconds;
      } else {
        info.durationSeconds =
            track.timescale != 0
                ? static_cast<double>(audioDurationTicks) /
                      static_cast<double>(track.timescale)
                : 0.0;
      }
      audio_ = std::move(info);
      audioSamples_ = std::move(audioSamples);
      haveAudio = true;
    }
  }
  if (!haveVideo) {
    if (!videoError.empty()) {
      return fail(error, videoError);
    }
    return fail(error,
                "MP4: no supported H.264 (avc1/avc3) video track found");
  }
  (void)movieTimescale;
  (void)movieDuration;
  return true;
}

bool Mp4Demuxer::videoSampleData(uint32_t index, const uint8_t** data,
                                 uint32_t* size, std::string* error) const {
  if (data == nullptr || size == nullptr) {
    return fail(error, "MP4: null sample output pointer");
  }
  *data = nullptr;
  *size = 0;
  if (!open_) {
    return fail(error, "MP4: demuxer is not open");
  }
  if (index >= samples_.size()) {
    return fail(error, "MP4: video sample index " + std::to_string(index) +
                           " out of range (" +
                           std::to_string(samples_.size()) + " samples)");
  }
  const Mp4Sample& sample = samples_[index];
  if (sample.offset > data_.size() ||
      sample.size > data_.size() - sample.offset) {
    return fail(error, "MP4: video sample out of file bounds");
  }
  *data = data_.data() + sample.offset;
  *size = sample.size;
  return true;
}

bool Mp4Demuxer::readVideoSample(uint32_t index, std::vector<uint8_t>* out,
                                 std::string* error) const {
  if (out == nullptr) {
    return fail(error, "MP4: null sample output vector");
  }
  out->clear();
  const uint8_t* data = nullptr;
  uint32_t size = 0;
  if (!videoSampleData(index, &data, &size, error)) {
    return false;
  }
  out->assign(data, data + size);
  return true;
}

bool Mp4Demuxer::audioSampleData(uint32_t index, const uint8_t** data,
                                 uint32_t* size, std::string* error) const {
  if (data == nullptr || size == nullptr) {
    return fail(error, "MP4: null audio sample output pointer");
  }
  *data = nullptr;
  *size = 0;
  if (!open_) {
    return fail(error, "MP4: demuxer is not open");
  }
  if (!audio_.present || index >= audioSamples_.size()) {
    return fail(error, "MP4: audio sample index " + std::to_string(index) +
                           " out of range (" +
                           std::to_string(audioSamples_.size()) + " samples)");
  }
  const Mp4Sample& sample = audioSamples_[index];
  if (sample.offset > data_.size() ||
      sample.size > data_.size() - sample.offset) {
    return fail(error, "MP4: audio sample out of file bounds");
  }
  *data = data_.data() + sample.offset;
  *size = sample.size;
  return true;
}

bool Mp4Demuxer::readAudioSample(uint32_t index, std::vector<uint8_t>* out,
                                 std::string* error) const {
  if (out == nullptr) {
    return fail(error, "MP4: null audio sample output vector");
  }
  out->clear();
  const uint8_t* data = nullptr;
  uint32_t size = 0;
  if (!audioSampleData(index, &data, &size, error)) {
    return false;
  }
  out->assign(data, data + size);
  return true;
}

uint32_t Mp4Demuxer::keyframeAtOrBefore(uint32_t index) const noexcept {
  if (samples_.empty()) {
    return 0;
  }
  uint32_t i = std::min<uint32_t>(index, static_cast<uint32_t>(samples_.size() - 1));
  while (i > 0 && !samples_[i].keyframe) {
    --i;
  }
  return i;
}

double Mp4Demuxer::videoDtsSeconds(uint32_t index) const noexcept {
  if (!open_ || index >= samples_.size() || video_.timescale == 0) {
    return 0.0;
  }
  return static_cast<double>(samples_[index].dts) /
         static_cast<double>(video_.timescale);
}

double Mp4Demuxer::videoPtsSeconds(uint32_t index) const noexcept {
  if (!open_ || index >= samples_.size() || video_.timescale == 0) {
    return 0.0;
  }
  return static_cast<double>(samples_[index].pts - video_.editMediaTime) /
         static_cast<double>(video_.timescale);
}

double Mp4Demuxer::audioPtsSeconds(uint32_t index) const noexcept {
  if (!open_ || index >= audioSamples_.size() || audio_.timescale == 0) {
    return 0.0;
  }
  return static_cast<double>(audioSamples_[index].pts - audio_.editMediaTime) /
         static_cast<double>(audio_.timescale);
}

double Mp4Demuxer::audioDtsSeconds(uint32_t index) const noexcept {
  if (!open_ || index >= audioSamples_.size() || audio_.timescale == 0) {
    return 0.0;
  }
  return static_cast<double>(audioSamples_[index].dts - audio_.editMediaTime) /
         static_cast<double>(audio_.timescale);
}

}  // namespace dg::video
