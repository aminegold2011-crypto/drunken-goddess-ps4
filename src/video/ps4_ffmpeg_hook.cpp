#include "ps4_ffmpeg_hook.h"

#if defined(DG_VIDEO_ENABLE_FFMPEG) && DG_VIDEO_ENABLE_FFMPEG

extern "C" {
#include <libavcodec/avcodec.h>
#include <libavformat/avformat.h>
#include <libavutil/avutil.h>
#include <libavutil/error.h>
#include <libavutil/rational.h>
#include <libswscale/swscale.h>
}

#include <cmath>
#include <cstdint>
#include <limits>
#include <string>
#include <utility>
#include <vector>

#include "ps4_timing.h"

namespace dg::video {
namespace {

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}

std::string ffError(int errnum) {
  char buffer[AV_ERROR_MAX_STRING_SIZE] = {0};
  av_strerror(errnum, buffer, sizeof(buffer));
  return std::string(buffer);
}

// Forward skipping up to this many frames decodes in order; farther jumps seek
// to the preceding keyframe instead of decoding the whole gap.
constexpr int64_t kForwardDecodeSkipLimit = 120;
constexpr uint32_t kMaxOutputDimension = 8192;

class FfmpegDecodeHook final : public Ps4VideoDecodeHook {
 public:
  ~FfmpegDecodeHook() override { close(); }

  Ps4DecodeCapabilities queryCapabilities() const override {
    Ps4DecodeCapabilities caps;
    caps.hardwareDecodeAvailable = false;
    caps.softwareDecodeAvailable = true;
    caps.supportsSeek = true;
    caps.outputsRgba8 = true;
    caps.detail = std::string("FFmpeg ") + av_version_info() +
                  " software decode (libavformat/libavcodec/libswscale) to "
                  "RGBA8; c09 primary path for host-prepared 720p CFR movies; "
                  "hardware sceVideodec2 not used (requires privileged "
                  "GoldHEN module + private ABI)";
    return caps;
  }

  bool open(const Ps4DecoderConfig& config, VideoInfo* outInfo,
            std::string* error) override;

  bool readFrame(uint32_t frameIndex, std::vector<uint8_t>& outRgba,
                 std::string* error) override;

  void close() override;

  bool isOpen() const override { return open_; }
  const VideoInfo& info() const override { return info_; }
  const char* backendName() const noexcept override {
    return "ps4-ffmpeg-software-decode";
  }

  const char* codecName() const noexcept { return codecName_; }

 private:
  bool seekToFrame(uint32_t frameIndex, std::string* error);
  bool decodeUntil(uint32_t target, std::vector<uint8_t>* out,
                   std::string* error);
  bool convertFrame(const AVFrame* frame, std::vector<uint8_t>* out,
                    std::string* error);
  bool scanFrameCount(uint32_t* countOut, std::string* error);

  AVFormatContext* fmt_ = nullptr;
  AVCodecContext* codec_ = nullptr;
  AVPacket* packet_ = nullptr;
  AVFrame* frame_ = nullptr;
  SwsContext* sws_ = nullptr;
  int swsSrcFormat_ = AV_PIX_FMT_NONE;
  int swsSrcWidth_ = 0;
  int swsSrcHeight_ = 0;

  int videoStreamIndex_ = -1;
  AVRational timeBase_{1, 1};
  AVRational fpsRational_{0, 1};
  double fps_ = 0.0;
  int64_t startPts_ = 0;
  uint32_t frameCount_ = 0;
  uint32_t outputWidth_ = 0;
  uint32_t outputHeight_ = 0;
  const char* codecName_ = "unknown";
  bool open_ = false;

  bool timelineFromFirstFrame_ = true;
  bool flushSent_ = false;
  int64_t lastReturnedIndex_ = -1;
  int64_t fallbackNextIndex_ = 0;
  FramePtsSchedule ptsSchedule_;

  bool hasLast_ = false;
  uint32_t lastFrameIndex_ = 0;
  std::vector<uint8_t> lastRgba_;
  VideoInfo info_;
};

void FfmpegDecodeHook::close() {
  open_ = false;
  sws_freeContext(sws_);
  sws_ = nullptr;
  swsSrcFormat_ = AV_PIX_FMT_NONE;
  swsSrcWidth_ = 0;
  swsSrcHeight_ = 0;
  av_frame_free(&frame_);
  av_packet_free(&packet_);
  avcodec_free_context(&codec_);
  if (fmt_ != nullptr) {
    avformat_close_input(&fmt_);
    fmt_ = nullptr;
  }
  videoStreamIndex_ = -1;
  timeBase_ = AVRational{1, 1};
  fpsRational_ = AVRational{0, 1};
  fps_ = 0.0;
  startPts_ = 0;
  frameCount_ = 0;
  outputWidth_ = 0;
  outputHeight_ = 0;
  codecName_ = "unknown";
  timelineFromFirstFrame_ = true;
  flushSent_ = false;
  lastReturnedIndex_ = -1;
  fallbackNextIndex_ = 0;
  hasLast_ = false;
  lastFrameIndex_ = 0;
  lastRgba_.clear();
  info_ = VideoInfo{};
}

bool FfmpegDecodeHook::scanFrameCount(uint32_t* countOut, std::string* error) {
  uint64_t count = 0;
  bool sentFlush = false;
  for (;;) {
    int rr = avcodec_receive_frame(codec_, frame_);
    if (rr == 0) {
      av_frame_unref(frame_);
      ++count;
      if (count > std::numeric_limits<uint32_t>::max()) {
        setError(error, "FFmpeg frame count exceeds 32-bit range");
        return false;
      }
      continue;
    }
    if (rr == AVERROR_EOF) {
      break;
    }
    if (rr != AVERROR(EAGAIN)) {
      setError(error, "FFmpeg decode failed while counting frames: " +
                          ffError(rr));
      return false;
    }
    if (sentFlush) {
      setError(error, "FFmpeg decoder stalled after flush while counting frames");
      return false;
    }
    int rc = av_read_frame(fmt_, packet_);
    if (rc == AVERROR_EOF) {
      const int sendRc = avcodec_send_packet(codec_, nullptr);
      if (sendRc < 0 && sendRc != AVERROR_EOF) {
        setError(error, "FFmpeg flush failed while counting frames: " +
                            ffError(sendRc));
        return false;
      }
      sentFlush = true;
      continue;
    }
    if (rc < 0) {
      setError(error, "FFmpeg av_read_frame failed while counting frames: " +
                          ffError(rc));
      return false;
    }
    if (packet_->stream_index != videoStreamIndex_) {
      av_packet_unref(packet_);
      continue;
    }
    const int sendRc = avcodec_send_packet(codec_, packet_);
    av_packet_unref(packet_);
    if (sendRc < 0) {
      setError(error, "FFmpeg avcodec_send_packet failed while counting "
                      "frames: " +
                          ffError(sendRc));
      return false;
    }
  }
  if (count == 0) {
    setError(error, "FFmpeg stream contains no decodable video frames");
    return false;
  }
  *countOut = static_cast<uint32_t>(count);
  const int rc =
      av_seek_frame(fmt_, videoStreamIndex_, 0, AVSEEK_FLAG_BACKWARD);
  if (rc < 0) {
    setError(error, "FFmpeg failed to rewind after frame count scan: " +
                        ffError(rc));
    return false;
  }
  avcodec_flush_buffers(codec_);
  return true;
}

bool FfmpegDecodeHook::open(const Ps4DecoderConfig& config, VideoInfo* outInfo,
                            std::string* error) {
  if (outInfo != nullptr) {
    *outInfo = VideoInfo{};
  }
  close();

  if (config.outputFormat != PixelFormat::Rgba8) {
    setError(error, "FFmpeg decode hook requires RGBA8 output format");
    return false;
  }
  if (config.streamUri.empty()) {
    setError(error, "FFmpeg decode hook requires a non-empty stream path");
    return false;
  }
  if (config.streamUri.rfind("asset://", 0) == 0) {
    setError(error,
             "FFmpeg decode hook requires a resolved filesystem path or URL; "
             "asset:// URIs must be resolved by the caller first (" +
                 config.streamUri + ")");
    return false;
  }
  if ((config.outputWidth == 0) != (config.outputHeight == 0)) {
    setError(error,
             "FFmpeg decode hook requires outputWidth and outputHeight to "
             "both be set or both zero");
    return false;
  }
  if (config.outputWidth > kMaxOutputDimension ||
      config.outputHeight > kMaxOutputDimension) {
    setError(error, "FFmpeg decode hook output dimensions exceed 8192");
    return false;
  }

  int rc = avformat_open_input(&fmt_, config.streamUri.c_str(), nullptr,
                               nullptr);
  if (rc < 0 || fmt_ == nullptr) {
    fmt_ = nullptr;
    setError(error, "FFmpeg avformat_open_input failed for '" +
                        config.streamUri + "': " + ffError(rc));
    return false;
  }
  rc = avformat_find_stream_info(fmt_, nullptr);
  if (rc < 0) {
    setError(error, "FFmpeg avformat_find_stream_info failed: " +
                        ffError(rc));
    close();
    return false;
  }
  const int streamIndex =
      av_find_best_stream(fmt_, AVMEDIA_TYPE_VIDEO, -1, -1, nullptr, 0);
  if (streamIndex < 0) {
    setError(error, "FFmpeg found no video stream in '" + config.streamUri +
                        "': " + ffError(streamIndex));
    close();
    return false;
  }
  videoStreamIndex_ = streamIndex;
  AVStream* stream = fmt_->streams[streamIndex];
  const AVCodec* codec = avcodec_find_decoder(stream->codecpar->codec_id);
  if (codec == nullptr) {
    setError(error, "FFmpeg has no decoder for video codec id " +
                        std::to_string(static_cast<int>(stream->codecpar->codec_id)));
    close();
    return false;
  }
  codecName_ = codec->name != nullptr ? codec->name : "unknown";
  codec_ = avcodec_alloc_context3(codec);
  if (codec_ == nullptr) {
    setError(error, "FFmpeg avcodec_alloc_context3 failed");
    close();
    return false;
  }
  rc = avcodec_parameters_to_context(codec_, stream->codecpar);
  if (rc < 0) {
    setError(error, "FFmpeg avcodec_parameters_to_context failed: " +
                        ffError(rc));
    close();
    return false;
  }
  codec_->pkt_timebase = stream->time_base;
  rc = avcodec_open2(codec_, codec, nullptr);
  if (rc < 0) {
    setError(error, "FFmpeg avcodec_open2 failed for decoder '" +
                        std::string(codecName_) + "': " + ffError(rc));
    close();
    return false;
  }
  packet_ = av_packet_alloc();
  frame_ = av_frame_alloc();
  if (packet_ == nullptr || frame_ == nullptr) {
    setError(error, "FFmpeg packet/frame allocation failed");
    close();
    return false;
  }

  timeBase_ = stream->time_base;
  if (timeBase_.num <= 0 || timeBase_.den <= 0) {
    setError(error, "FFmpeg video stream has an invalid time_base");
    close();
    return false;
  }
  AVRational fr = stream->avg_frame_rate;
  if (fr.num <= 0 || fr.den <= 0) {
    fr = stream->r_frame_rate;
  }
  if (fr.num <= 0 || fr.den <= 0) {
    setError(error, "FFmpeg video stream does not expose a valid frame rate");
    close();
    return false;
  }
  fpsRational_ = fr;
  fps_ = rationalFpsToDouble(RationalFps{static_cast<uint32_t>(fr.num),
                                         static_cast<uint32_t>(fr.den)});
  if (!(fps_ > 0.0) || !std::isfinite(fps_) || fps_ > 240.0) {
    setError(error, "FFmpeg video stream frame rate is out of range");
    close();
    return false;
  }

  double durationSeconds = 0.0;
  if (stream->duration != AV_NOPTS_VALUE && stream->duration > 0) {
    durationSeconds =
        static_cast<double>(stream->duration) * av_q2d(stream->time_base);
  } else if (fmt_->duration != AV_NOPTS_VALUE && fmt_->duration > 0) {
    durationSeconds = static_cast<double>(fmt_->duration) / AV_TIME_BASE;
  }
  uint32_t frameCount = 0;
  if (stream->nb_frames > 0) {
    if (stream->nb_frames >
        static_cast<int64_t>(std::numeric_limits<uint32_t>::max())) {
      setError(error, "FFmpeg stream frame count exceeds 32-bit range");
      close();
      return false;
    }
    frameCount = static_cast<uint32_t>(stream->nb_frames);
  } else if (durationSeconds > 0.0 && std::isfinite(durationSeconds)) {
    const double estimate = durationSeconds * fps_;
    if (estimate > static_cast<double>(
                       std::numeric_limits<uint32_t>::max())) {
      setError(error, "FFmpeg stream duration frame count exceeds 32-bit range");
      close();
      return false;
    }
    frameCount = static_cast<uint32_t>(std::llround(estimate));
  } else if (!scanFrameCount(&frameCount, error)) {
    close();
    return false;
  }
  if (frameCount == 0) {
    setError(error, "FFmpeg stream reports zero video frames");
    close();
    return false;
  }

  const int srcWidth = stream->codecpar->width;
  const int srcHeight = stream->codecpar->height;
  uint32_t outWidth = 0;
  uint32_t outHeight = 0;
  if (config.outputWidth != 0) {
    outWidth = config.outputWidth;
    outHeight = config.outputHeight;
  } else {
    if (srcWidth <= 0 || srcHeight <= 0) {
      setError(error, "FFmpeg stream has invalid coded dimensions");
      close();
      return false;
    }
    outWidth = static_cast<uint32_t>(srcWidth);
    outHeight = static_cast<uint32_t>(srcHeight);
  }
  if (outWidth == 0 || outHeight == 0 ||
      outWidth > kMaxOutputDimension || outHeight > kMaxOutputDimension) {
    setError(error, "FFmpeg output dimensions must be in 1..8192");
    close();
    return false;
  }

  if (stream->start_time != AV_NOPTS_VALUE) {
    startPts_ = stream->start_time;
  } else if (fmt_->start_time != AV_NOPTS_VALUE) {
    startPts_ = av_rescale_q(fmt_->start_time, AV_TIME_BASE_Q, stream->time_base);
  } else {
    startPts_ = 0;
  }

  outputWidth_ = outWidth;
  outputHeight_ = outHeight;
  frameCount_ = frameCount;
  info_.width = outWidth;
  info_.height = outHeight;
  info_.fps = fps_;
  info_.frameCount = frameCount;
  info_.format = PixelFormat::Rgba8;
  timelineFromFirstFrame_ = true;
  flushSent_ = false;
  lastReturnedIndex_ = -1;
  fallbackNextIndex_ = 0;
  hasLast_ = false;
  lastFrameIndex_ = 0;
  lastRgba_.clear();
  ptsSchedule_.reset(fps_, frameCount_);
  open_ = true;
  if (outInfo != nullptr) {
    *outInfo = info_;
  }
  return true;
}

bool FfmpegDecodeHook::seekToFrame(uint32_t frameIndex, std::string* error) {
  if (fmt_ == nullptr || codec_ == nullptr) {
    setError(error, "FFmpeg decode hook is not open");
    return false;
  }
  const double targetSeconds = frameTimestampSeconds(frameIndex, fps_);
  const int64_t offsetTicks =
      secondsToStreamTimestamp(targetSeconds, timeBase_.num, timeBase_.den);
  int64_t targetTs = startPts_;
  if (offsetTicks > 0 &&
      targetTs <= std::numeric_limits<int64_t>::max() - offsetTicks) {
    targetTs += offsetTicks;
  }
  int rc = av_seek_frame(fmt_, videoStreamIndex_, targetTs,
                         AVSEEK_FLAG_BACKWARD);
  if (rc < 0) {
    // Some demuxers reject precise timestamps; retry at stream start and let
    // decodeUntil walk forward to the target.
    rc = av_seek_frame(fmt_, videoStreamIndex_, startPts_,
                       AVSEEK_FLAG_BACKWARD);
  }
  if (rc < 0) {
    setError(error, "FFmpeg av_seek_frame to frame " +
                        std::to_string(frameIndex) + " failed: " +
                        ffError(rc));
    return false;
  }
  avcodec_flush_buffers(codec_);
  flushSent_ = false;
  timelineFromFirstFrame_ = false;
  fallbackNextIndex_ = static_cast<int64_t>(frameIndex);
  ptsSchedule_.reset(fps_, frameCount_);
  return true;
}

bool FfmpegDecodeHook::convertFrame(const AVFrame* frame,
                                    std::vector<uint8_t>* out,
                                    std::string* error) {
  if (frame->width <= 0 || frame->height <= 0 || frame->format < 0) {
    setError(error, "FFmpeg decoded frame has invalid dimensions or format");
    return false;
  }
  if (sws_ == nullptr || swsSrcFormat_ != frame->format ||
      swsSrcWidth_ != frame->width || swsSrcHeight_ != frame->height) {
    sws_freeContext(sws_);
    sws_ = sws_getContext(
        frame->width, frame->height, static_cast<AVPixelFormat>(frame->format),
        static_cast<int>(outputWidth_), static_cast<int>(outputHeight_),
        AV_PIX_FMT_RGBA, SWS_BILINEAR, nullptr, nullptr, nullptr);
    if (sws_ == nullptr) {
      setError(error, "FFmpeg sws_getContext failed for decoded pixel format " +
                          std::to_string(frame->format));
      return false;
    }
    swsSrcFormat_ = frame->format;
    swsSrcWidth_ = frame->width;
    swsSrcHeight_ = frame->height;
  }
  const size_t rowBytes = static_cast<size_t>(outputWidth_) * 4u;
  out->resize(rowBytes * static_cast<size_t>(outputHeight_));
  uint8_t* dstData[4] = {out->data(), nullptr, nullptr, nullptr};
  int dstLinesize[4] = {static_cast<int>(rowBytes), 0, 0, 0};
  const int rows = sws_scale(sws_, frame->data, frame->linesize, 0,
                             frame->height, dstData, dstLinesize);
  if (rows <= 0 || rows != static_cast<int>(outputHeight_)) {
    out->clear();
    setError(error, "FFmpeg sws_scale produced " + std::to_string(rows) +
                        " rows, expected " +
                        std::to_string(outputHeight_));
    return false;
  }
  return true;
}

bool FfmpegDecodeHook::decodeUntil(uint32_t target, std::vector<uint8_t>* out,
                                   std::string* error) {
  for (;;) {
    const int rr = avcodec_receive_frame(codec_, frame_);
    if (rr == 0) {
      int64_t pts = frame_->best_effort_timestamp;
      if (pts == AV_NOPTS_VALUE) {
        pts = frame_->pts;
      }
      int64_t index = -1;
      if (pts != AV_NOPTS_VALUE) {
        if (timelineFromFirstFrame_) {
          // The first frame decoded from the start of the stream defines the
          // presentation origin, matching VideoPlayer frame 0.
          startPts_ = pts;
          timelineFromFirstFrame_ = false;
          ptsSchedule_.reset(fps_, frameCount_);
        }
        const double relativeSeconds =
            streamTimestampToSeconds(pts - startPts_, timeBase_.num,
                                     timeBase_.den);
        uint32_t mapped = 0;
        if (!ptsSchedule_.acceptPts(relativeSeconds, &mapped)) {
          av_frame_unref(frame_);
          setError(error, "FFmpeg decoded frame timestamp regressed while "
                          "seeking frame " +
                              std::to_string(target) + " (pts=" +
                              std::to_string(pts) + ")");
          return false;
        }
        index = static_cast<int64_t>(mapped);
      } else {
        index = fallbackNextIndex_;
      }
      fallbackNextIndex_ = index + 1;
      if (index < static_cast<int64_t>(target)) {
        av_frame_unref(frame_);
        continue;
      }
      if (index > static_cast<int64_t>(target)) {
        av_frame_unref(frame_);
        setError(error, "FFmpeg decoder advanced past requested frame " +
                            std::to_string(target) + " (reached frame " +
                            std::to_string(index) + ")");
        return false;
      }
      const bool ok = convertFrame(frame_, out, error);
      av_frame_unref(frame_);
      if (!ok) {
        return false;
      }
      lastReturnedIndex_ = static_cast<int64_t>(target);
      lastFrameIndex_ = target;
      lastRgba_ = *out;
      hasLast_ = true;
      return true;
    }
    if (rr == AVERROR_EOF) {
      setError(error, "FFmpeg decode reached end of stream before frame " +
                          std::to_string(target));
      return false;
    }
    if (rr != AVERROR(EAGAIN)) {
      setError(error, "FFmpeg avcodec_receive_frame failed at frame " +
                          std::to_string(target) + ": " + ffError(rr));
      return false;
    }
    if (flushSent_) {
      setError(error, "FFmpeg decoder returned EAGAIN after flush at frame " +
                          std::to_string(target));
      return false;
    }
    // Feed the next video packet (skipping audio/subtitle packets).
    for (;;) {
      const int rc = av_read_frame(fmt_, packet_);
      if (rc == AVERROR_EOF) {
        const int sendRc = avcodec_send_packet(codec_, nullptr);
        if (sendRc < 0 && sendRc != AVERROR_EOF) {
          setError(error, "FFmpeg flush send failed: " + ffError(sendRc));
          return false;
        }
        flushSent_ = true;
        break;
      }
      if (rc < 0) {
        setError(error, "FFmpeg av_read_frame failed: " + ffError(rc));
        return false;
      }
      if (packet_->stream_index != videoStreamIndex_) {
        av_packet_unref(packet_);
        continue;
      }
      const int sendRc = avcodec_send_packet(codec_, packet_);
      av_packet_unref(packet_);
      if (sendRc < 0) {
        setError(error, "FFmpeg avcodec_send_packet failed: " +
                            ffError(sendRc));
        return false;
      }
      break;
    }
  }
}

bool FfmpegDecodeHook::readFrame(uint32_t frameIndex,
                                 std::vector<uint8_t>& outRgba,
                                 std::string* error) {
  outRgba.clear();
  if (!open_) {
    setError(error, "FFmpeg decode hook is not open");
    return false;
  }
  if (frameIndex >= frameCount_) {
    setError(error, "FFmpeg frame index out of range: " +
                        std::to_string(frameIndex) + " >= " +
                        std::to_string(frameCount_));
    return false;
  }
  if (hasLast_ && lastFrameIndex_ == frameIndex) {
    outRgba = lastRgba_;
    return true;
  }
  const int64_t target = static_cast<int64_t>(frameIndex);
  bool needSeek = false;
  if (lastReturnedIndex_ < 0) {
    needSeek = !timelineFromFirstFrame_ ||
               target > kForwardDecodeSkipLimit;
  } else {
    needSeek = target <= lastReturnedIndex_ ||
               target - lastReturnedIndex_ > kForwardDecodeSkipLimit;
  }
  if (needSeek) {
    if (!seekToFrame(frameIndex, error)) {
      return false;
    }
    lastReturnedIndex_ = -1;
    hasLast_ = false;
  }
  return decodeUntil(frameIndex, &outRgba, error);
}

}  // namespace

bool ps4FfmpegHookCompiled() noexcept { return true; }

std::unique_ptr<Ps4VideoDecodeHook> createPs4FfmpegDecodeHook() {
  return std::make_unique<FfmpegDecodeHook>();
}

}  // namespace dg::video

#else  // !DG_VIDEO_ENABLE_FFMPEG

namespace dg::video {

bool ps4FfmpegHookCompiled() noexcept { return false; }

std::unique_ptr<Ps4VideoDecodeHook> createPs4FfmpegDecodeHook() {
  return nullptr;
}

}  // namespace dg::video

#endif  // DG_VIDEO_ENABLE_FFMPEG
