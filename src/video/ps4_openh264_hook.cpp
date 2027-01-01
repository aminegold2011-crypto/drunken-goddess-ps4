#include "ps4_openh264_hook.h"

#if defined(DG_VIDEO_ENABLE_OPENH264) && DG_VIDEO_ENABLE_OPENH264

extern "C" {
#include "codec_api.h"
}

#include <algorithm>
#include <cstdint>
#include <cstring>
#include <limits>
#include <string>
#include <utility>
#include <vector>

#include "mp4_demuxer.h"
#include "video_convert.h"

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

// Forward skipping up to this many frames decodes in order; farther jumps seek
// to the preceding sync sample instead of decoding the whole gap.
constexpr uint32_t kForwardDecodeSkipLimit = 120;
constexpr uint32_t kMaxOutputDimension = 8192;
// Dedicated error bits; dsFramePending (0x01) is informational for
// DecodeFrameNoDelay(), which ORs the return states of two DecodeFrame2 calls.
constexpr int kHardDecodeErrors =
    dsRefLost | dsBitstreamError | dsDepLayerLost | dsNoParamSets |
    dsDataErrorConcealed | dsRefListNullPtrs | dsInvalidArgument |
    dsInitialOptExpected | dsOutOfMemory | dsDstBufNeedExpan;

class OpenH264DecodeHook final : public Ps4VideoDecodeHook {
 public:
  ~OpenH264DecodeHook() override { close(); }

  Ps4DecodeCapabilities queryCapabilities() const override {
    Ps4DecodeCapabilities caps;
    caps.hardwareDecodeAvailable = false;
    caps.softwareDecodeAvailable = true;
    caps.supportsSeek = true;
    caps.outputsRgba8 = true;
    caps.detail =
        "OpenH264 software decode + in-tree MP4/H.264 demuxer "
        "(avc1/avc3 avcC SPS/PPS, stss keyframe seek); outputs RGBA8 "
        "(BT.709 limited), YUV420p or NV12; hardware sceVideodec2 "
        "not enabled (c09 section 4.2)";
    return caps;
  }

  bool open(const Ps4DecoderConfig& config, VideoInfo* outInfo,
            std::string* error) override {
    if (outInfo != nullptr) {
      *outInfo = VideoInfo{};
    }
    close();

    if (!isSupportedPixelFormat(config.outputFormat)) {
      return fail(error,
                  "OpenH264 decode hook requires RGBA8, YUV420p or NV12 "
                  "output format");
    }
    if (config.streamUri.empty()) {
      return fail(error,
                  "OpenH264 decode hook requires a non-empty stream path");
    }
    if (config.streamUri.rfind("asset://", 0) == 0) {
      return fail(error,
                  "OpenH264 decode hook cannot open 'asset://' stream path '" +
                      config.streamUri +
                      "'; pass a local filesystem path to the prepared MP4");
    }
    if ((config.outputWidth == 0) != (config.outputHeight == 0)) {
      return fail(error,
                  "OpenH264 decode hook requires outputWidth and outputHeight "
                  "to both be set or both zero");
    }
    if (config.outputWidth > kMaxOutputDimension ||
        config.outputHeight > kMaxOutputDimension) {
      return fail(error, "OpenH264 decode hook output dimensions exceed 8192");
    }

    std::string demuxError;
    if (!demux_.openFile(config.streamUri, &demuxError)) {
      return fail(error, "OpenH264 decode hook: " + demuxError);
    }
    const Mp4VideoTrackInfo& track = demux_.video();
    if (track.width == 0 || track.height == 0) {
      demux_.close();
      return fail(error, "OpenH264 decode hook: video track has zero size");
    }
    if (track.width > kMaxOutputDimension ||
        track.height > kMaxOutputDimension) {
      demux_.close();
      return fail(error,
                  "OpenH264 decode hook: stream dimensions exceed 8192");
    }
    if ((track.width & 1u) != 0 || (track.height & 1u) != 0) {
      demux_.close();
      return fail(error,
                  "OpenH264 decode hook requires even decoded dimensions "
                  "(4:2:0 source)");
    }
    if (track.nalLengthSize < 1 || track.nalLengthSize > 4) {
      demux_.close();
      return fail(error, "OpenH264 decode hook: invalid avcC NAL length size");
    }
    if (config.outputWidth != 0 && (config.outputWidth != track.width ||
                                    config.outputHeight != track.height)) {
      // Capture the stream size before close() resets the track info.
      const uint32_t streamWidth = track.width;
      const uint32_t streamHeight = track.height;
      demux_.close();
      return fail(
          error,
          "OpenH264 decode hook has no scaler: requested output " +
              std::to_string(config.outputWidth) + "x" +
              std::to_string(config.outputHeight) + " does not match stream " +
              std::to_string(streamWidth) + "x" +
              std::to_string(streamHeight));
    }
    if (track.sampleCount == 0 || !(track.fps > 0.0) ||
        !(track.durationSeconds > 0.0)) {
      demux_.close();
      return fail(error,
                  "OpenH264 decode hook: video track has no decodable frames");
    }
    if (track.sampleCount >
        static_cast<uint32_t>(std::numeric_limits<int32_t>::max())) {
      demux_.close();
      return fail(error, "OpenH264 decode hook: too many frames");
    }
    // Build the presentation order (decode order != presentation order when
    // ctts composition offsets / B-frames are present, e.g. original movie 0
    // T_EVENT_010_090.mp4). OpenH264 emits frames in display order and echoes
    // the input access-unit timestamp we set (sampleIndex + 1), so outputs are
    // mapped back to their sample and then to their presentation index.
    const std::vector<Mp4Sample>& samples = demux_.videoSamples();
    if (samples.size() != track.sampleCount) {
      demux_.close();
      return fail(error,
                  "OpenH264 decode hook: sample table count mismatch (" +
                      std::to_string(samples.size()) + " vs " +
                      std::to_string(track.sampleCount) + ")");
    }
    displayOrder_.resize(samples.size());
    for (uint32_t i = 0; i < samples.size(); ++i) {
      displayOrder_[i] = i;
    }
    std::stable_sort(displayOrder_.begin(), displayOrder_.end(),
                     [&samples](uint32_t a, uint32_t b) {
                       return samples[a].pts < samples[b].pts;
                     });
    sampleDisplay_.assign(samples.size(), 0);
    for (uint32_t d = 0; d < displayOrder_.size(); ++d) {
      const uint32_t sampleIndex = displayOrder_[d];
      sampleDisplay_[sampleIndex] = d;
      if (d > 0 &&
          samples[displayOrder_[d - 1]].pts == samples[sampleIndex].pts) {
        demux_.close();
        displayOrder_.clear();
        sampleDisplay_.clear();
        return fail(error,
                    "OpenH264 decode hook: duplicate composition timestamps "
                    "(pts) in video track");
      }
    }

    config_ = config;
    info_.width = track.width;
    info_.height = track.height;
    info_.fps = track.fps;
    info_.frameCount = track.sampleCount;
    info_.format = config.outputFormat;

    if (!resetDecoder(error)) {
      demux_.close();
      displayOrder_.clear();
      sampleDisplay_.clear();
      info_ = VideoInfo{};
      return false;
    }
    lastReturnedIndex_ = -1;
    nextSample_ = 0;
    frameBuffer_.clear();
    active_ = true;
    if (outInfo != nullptr) {
      *outInfo = info_;
    }
    return true;
  }

  bool readFrame(uint32_t frameIndex, std::vector<uint8_t>& outRgba,
                 std::string* error) override {
    outRgba.clear();
    if (!isOpen()) {
      return fail(error, "OpenH264 decode hook is not open");
    }
    if (frameIndex >= info_.frameCount) {
      return fail(error, "OpenH264 decode hook frame index out of range: " +
                             std::to_string(frameIndex) + " >= " +
                             std::to_string(info_.frameCount));
    }
    if (hasCached_ && cachedIndex_ == frameIndex) {
      outRgba = frameBuffer_;
      return true;
    }

    const int64_t target = static_cast<int64_t>(frameIndex);
    bool needReset = false;
    if (!decoder_ || lastReturnedIndex_ < 0 || exhausted_) {
      needReset = true;
    } else if (target <= lastReturnedIndex_ ||
               target - lastReturnedIndex_ >
                   static_cast<int64_t>(kForwardDecodeSkipLimit)) {
      needReset = true;
    }
    if (needReset) {
      // Keyframe tables are indexed in decode (sample) order; map the
      // requested presentation index to its sample first.
      const uint32_t targetSample = displayOrder_[frameIndex];
      const uint32_t keyframe = demux_.keyframeAtOrBefore(targetSample);
      if (!resetDecoder(error)) {
        return false;
      }
      nextSample_ = keyframe;
      hasCached_ = false;
    }

    if (!decodeUntil(frameIndex, outRgba, error)) {
      return false;
    }
    // decodeUntil leaves the requested frame in frameBuffer_. Cache it so
    // exact repeats do not touch the decoder.
    cachedIndex_ = frameIndex;
    hasCached_ = true;
    lastReturnedIndex_ = static_cast<int64_t>(frameIndex);
    outRgba = frameBuffer_;
    return true;
  }

  void close() override {
    destroyDecoder();
    demux_.close();
    info_ = VideoInfo{};
    config_ = Ps4DecoderConfig{};
    frameBuffer_.clear();
    annexb_.clear();
    lastReturnedIndex_ = -1;
    cachedIndex_ = 0;
    hasCached_ = false;
    nextSample_ = 0;
    displayOrder_.clear();
    sampleDisplay_.clear();
    active_ = false;
  }

  bool isOpen() const override { return active_; }
  const VideoInfo& info() const override { return info_; }
  const char* backendName() const noexcept override {
    return "ps4-openh264-software-decode";
  }

 private:
  bool resetDecoder(std::string* error) {
    destroyDecoder();
    ISVCDecoder* decoder = nullptr;
    const long createRc = WelsCreateDecoder(&decoder);
    if (createRc != 0 || decoder == nullptr) {
      return fail(error, "OpenH264 WelsCreateDecoder failed rc=" +
                             std::to_string(createRc));
    }
    SDecodingParam param;
    std::memset(&param, 0, sizeof(param));
    param.uiTargetDqLayer = static_cast<unsigned char>(-1);
    param.eEcActiveIdc = ERROR_CON_SLICE_COPY;
    param.sVideoProperty.size = sizeof(param.sVideoProperty);
    param.sVideoProperty.eVideoBsType = VIDEO_BITSTREAM_AVC;
    const long initRc = decoder->Initialize(&param);
    if (initRc != 0) {
      WelsDestroyDecoder(decoder);
      return fail(error,
                  "OpenH264 ISVCDecoder::Initialize failed rc=" +
                      std::to_string(initRc));
    }
    int32_t traceLevel = WELS_LOG_QUIET;
    decoder->SetOption(DECODER_OPTION_TRACE_LEVEL, &traceLevel);
    decoder_ = decoder;
    exhausted_ = false;
    return true;
  }

  void destroyDecoder() {
    if (decoder_ == nullptr) {
      return;
    }
    decoder_->Uninitialize();
    WelsDestroyDecoder(decoder_);
    decoder_ = nullptr;
  }

  // Converts the length-prefixed NAL units of video sample `index` to Annex B.
  // avcC SPS/PPS are prepended when the sample does not already carry them
  // (in practice MP4 avc1 samples carry slice NALs only).
  bool buildAnnexB(uint32_t index, std::string* error) {
    annexb_.clear();
    const uint8_t* sampleData = nullptr;
    uint32_t sampleSize = 0;
    if (!demux_.videoSampleData(index, &sampleData, &sampleSize, error)) {
      return false;
    }
    const Mp4VideoTrackInfo& track = demux_.video();
    uint32_t pos = 0;
    bool hasSps = false;
    bool hasPps = false;
    // First pass: inspect NAL types (cheap, sample sizes are small).
    while (pos < sampleSize) {
      if (sampleSize - pos < track.nalLengthSize) {
        return fail(error, "OpenH264 decode hook: truncated NAL length in "
                           "sample " +
                               std::to_string(index));
      }
      uint32_t nalSize = 0;
      for (uint8_t i = 0; i < track.nalLengthSize; ++i) {
        nalSize = (nalSize << 8) | sampleData[pos + i];
      }
      pos += track.nalLengthSize;
      if (nalSize == 0 || nalSize > sampleSize - pos) {
        return fail(error, "OpenH264 decode hook: invalid NAL size in sample " +
                               std::to_string(index));
      }
      const uint8_t nalType = sampleData[pos] & 0x1fu;
      hasSps = hasSps || nalType == 7;
      hasPps = hasPps || nalType == 8;
      pos += nalSize;
    }
    static const uint8_t kStartCode[4] = {0, 0, 0, 1};
    const auto appendStartCode = [&]() {
      annexb_.insert(annexb_.end(), kStartCode, kStartCode + 4);
    };
    if (!hasSps) {
      for (const std::vector<uint8_t>& sps : track.sps) {
        appendStartCode();
        annexb_.insert(annexb_.end(), sps.begin(), sps.end());
      }
    }
    if (!hasPps) {
      for (const std::vector<uint8_t>& pps : track.pps) {
        appendStartCode();
        annexb_.insert(annexb_.end(), pps.begin(), pps.end());
      }
    }
    pos = 0;
    while (pos < sampleSize) {
      uint32_t nalSize = 0;
      for (uint8_t i = 0; i < track.nalLengthSize; ++i) {
        nalSize = (nalSize << 8) | sampleData[pos + i];
      }
      pos += track.nalLengthSize;
      appendStartCode();
      annexb_.insert(annexb_.end(), sampleData + pos, sampleData + pos + nalSize);
      pos += nalSize;
    }
    return true;
  }

  bool convertOutput(unsigned char** dst, const SBufferInfo& bufferInfo,
                     std::string* error) {
    const int width = bufferInfo.UsrData.sSystemBuffer.iWidth;
    const int height = bufferInfo.UsrData.sSystemBuffer.iHeight;
    const int strideY = bufferInfo.UsrData.sSystemBuffer.iStride[0];
    const int strideUV = bufferInfo.UsrData.sSystemBuffer.iStride[1];
    if (width <= 0 || height <= 0 ||
        static_cast<uint32_t>(width) != info_.width ||
        static_cast<uint32_t>(height) != info_.height) {
      return fail(error,
                  "OpenH264 decode hook: decoded frame dimensions " +
                      std::to_string(width) + "x" + std::to_string(height) +
                      " do not match stream " +
                      std::to_string(info_.width) + "x" +
                      std::to_string(info_.height));
    }
    if (dst[0] == nullptr || dst[1] == nullptr || dst[2] == nullptr) {
      return fail(error, "OpenH264 decode hook: decoder returned null planes");
    }
    if (strideY < width || strideUV < width / 2) {
      return fail(error, "OpenH264 decode hook: invalid decoder stride");
    }
    const uint32_t w = info_.width;
    const uint32_t h = info_.height;
    const uint32_t cw = w / 2;
    const uint32_t ch = h / 2;

    if (config_.outputFormat == PixelFormat::Yuv420p) {
      const size_t ySize = static_cast<size_t>(w) * h;
      const size_t cSize = static_cast<size_t>(cw) * ch;
      frameBuffer_.resize(ySize + 2 * cSize);
      uint8_t* out = frameBuffer_.data();
      for (uint32_t row = 0; row < h; ++row) {
        std::memcpy(out + static_cast<size_t>(row) * w,
                    dst[0] + static_cast<size_t>(row) * strideY, w);
      }
      out += ySize;
      for (uint32_t row = 0; row < ch; ++row) {
        std::memcpy(out + static_cast<size_t>(row) * cw,
                    dst[1] + static_cast<size_t>(row) * strideUV, cw);
      }
      out += cSize;
      for (uint32_t row = 0; row < ch; ++row) {
        std::memcpy(out + static_cast<size_t>(row) * cw,
                    dst[2] + static_cast<size_t>(row) * strideUV, cw);
      }
      return true;
    }
    if (config_.outputFormat == PixelFormat::Nv12) {
      const size_t ySize = static_cast<size_t>(w) * h;
      const size_t uvSize = static_cast<size_t>(w) * ch;
      frameBuffer_.resize(ySize + uvSize);
      uint8_t* out = frameBuffer_.data();
      for (uint32_t row = 0; row < h; ++row) {
        std::memcpy(out + static_cast<size_t>(row) * w,
                    dst[0] + static_cast<size_t>(row) * strideY, w);
      }
      out += ySize;
      for (uint32_t row = 0; row < ch; ++row) {
        const uint8_t* uRow = dst[1] + static_cast<size_t>(row) * strideUV;
        const uint8_t* vRow = dst[2] + static_cast<size_t>(row) * strideUV;
        uint8_t* uvRow = out + static_cast<size_t>(row) * w;
        for (uint32_t x = 0; x < cw; ++x) {
          uvRow[2 * x] = uRow[x];
          uvRow[2 * x + 1] = vRow[x];
        }
      }
      return true;
    }

    VideoFrameView view;
    view.width = w;
    view.height = h;
    view.format = PixelFormat::Yuv420p;
    view.stride = static_cast<uint32_t>(strideY);
    view.data = dst[0];
    view.sizeBytes = static_cast<size_t>(strideY) * h;
    view.stride2 = static_cast<uint32_t>(strideUV);
    view.data2 = dst[1];
    view.sizeBytes2 = static_cast<size_t>(strideUV) * ch;
    view.stride3 = static_cast<uint32_t>(strideUV);
    view.data3 = dst[2];
    view.sizeBytes3 = static_cast<size_t>(strideUV) * ch;
    YuvConversionOptions options;  // BT.709 limited (matches presenter default)
    return videoFrameToRgba8(view, &frameBuffer_, error, options);
  }

  static bool outputSampleIndex(const SBufferInfo& bufferInfo,
                                uint32_t frameCount, uint32_t* sampleIndex) {
    if (bufferInfo.uiInBsTimeStamp == 0 ||
        bufferInfo.uiInBsTimeStamp > frameCount) {
      return false;
    }
    *sampleIndex = bufferInfo.uiInBsTimeStamp - 1u;
    return true;
  }

  bool decodeUntil(uint32_t target, std::vector<uint8_t>& outRgba,
                   std::string* error) {
    (void)outRgba;
    hasCached_ = false;
    if (target >= displayOrder_.size()) {
      return fail(error,
                  "OpenH264 decode hook: presentation index out of range");
    }
    const uint32_t targetSample = displayOrder_[target];
    while (nextSample_ < info_.frameCount) {
      const uint32_t sampleIndex = nextSample_;
      if (!buildAnnexB(sampleIndex, error)) {
        return false;
      }
      ++nextSample_;

      unsigned char* dst[3] = {nullptr, nullptr, nullptr};
      SBufferInfo bufferInfo;
      std::memset(&bufferInfo, 0, sizeof(bufferInfo));
      bufferInfo.uiInBsTimeStamp = sampleIndex + 1;
      const DECODING_STATE state = decoder_->DecodeFrameNoDelay(
          reinterpret_cast<const unsigned char*>(annexb_.data()),
          static_cast<int>(annexb_.size()), dst, &bufferInfo);
      if ((static_cast<int>(state) & kHardDecodeErrors) != 0) {
        return fail(error,
                    "OpenH264 decode hook: decode error state=" +
                        std::to_string(static_cast<int>(state)) + " at sample " +
                        std::to_string(sampleIndex));
      }
      if (bufferInfo.iBufferStatus == 1) {
        uint32_t outSample = 0;
        if (!outputSampleIndex(bufferInfo, info_.frameCount, &outSample)) {
          return fail(error,
                      "OpenH264 decode hook: decoder output missing input "
                      "timestamp at sample " +
                          std::to_string(sampleIndex));
        }
        if (outSample == targetSample) {
          return convertOutput(dst, bufferInfo, error);
        }
      }
    }

    // If the decoder buffered frames (B-frame reordering / end of stream),
    // flush them until the target frame appears. Mark the decoder exhausted so
    // a later forward read resets from the preceding sync sample first.
    exhausted_ = true;
    while (true) {
      int32_t remaining = 0;
      if (decoder_->GetOption(DECODER_OPTION_NUM_OF_FRAMES_REMAINING_IN_BUFFER,
                              &remaining) != 0 ||
          remaining <= 0) {
        break;
      }
      unsigned char* dst[3] = {nullptr, nullptr, nullptr};
      SBufferInfo bufferInfo;
      std::memset(&bufferInfo, 0, sizeof(bufferInfo));
      const DECODING_STATE state = decoder_->FlushFrame(dst, &bufferInfo);
      if ((static_cast<int>(state) & kHardDecodeErrors) != 0) {
        return fail(error, "OpenH264 decode hook: flush error state=" +
                               std::to_string(static_cast<int>(state)));
      }
      if (bufferInfo.iBufferStatus != 1) {
        break;
      }
      uint32_t outSample = 0;
      if (!outputSampleIndex(bufferInfo, info_.frameCount, &outSample)) {
        return fail(error,
                    "OpenH264 decode hook: flushed output missing input "
                    "timestamp");
      }
      if (outSample == targetSample) {
        return convertOutput(dst, bufferInfo, error);
      }
    }
    return fail(error,
                "OpenH264 decode hook: decoder produced no frame for "
                "presentation index " +
                    std::to_string(target) + " (sample " +
                    std::to_string(targetSample) + ", " +
                    std::to_string(info_.frameCount) + " samples)");
  }

  Mp4Demuxer demux_;
  Ps4DecoderConfig config_;
  VideoInfo info_;
  ISVCDecoder* decoder_ = nullptr;
  bool active_ = false;
  bool exhausted_ = false;
  int64_t lastReturnedIndex_ = -1;
  bool hasCached_ = false;
  uint32_t cachedIndex_ = 0;
  uint32_t nextSample_ = 0;
  // Presentation index -> decode (sample) index and the inverse mapping.
  std::vector<uint32_t> displayOrder_;
  std::vector<uint32_t> sampleDisplay_;
  std::vector<uint8_t> frameBuffer_;
  std::vector<uint8_t> annexb_;
};

}  // namespace

bool ps4OpenH264HookCompiled() noexcept { return true; }

std::unique_ptr<Ps4VideoDecodeHook> createPs4OpenH264DecodeHook() {
  return std::make_unique<OpenH264DecodeHook>();
}

}  // namespace dg::video

#else  // !DG_VIDEO_ENABLE_OPENH264

namespace dg::video {

bool ps4OpenH264HookCompiled() noexcept { return false; }

std::unique_ptr<Ps4VideoDecodeHook> createPs4OpenH264DecodeHook() {
  return nullptr;
}

}  // namespace dg::video

#endif  // DG_VIDEO_ENABLE_OPENH264
