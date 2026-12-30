#include "video_smoke_decode.h"

extern "C" {
#include <libavcodec/avcodec.h>
#include <libavformat/avformat.h>
#include <libavutil/avutil.h>
#include <libavutil/channel_layout.h>
#include <libavutil/error.h>
#include <libavutil/frame.h>
#include <libavutil/mathematics.h>
#include <libavutil/pixdesc.h>
#include <libavutil/samplefmt.h>
#include <libswresample/swresample.h>
}

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <limits>
#include <string>
#include <utility>
#include <vector>

#include "video/video_convert.h"

namespace dg::video::smoke {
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

int64_t bestPts(const AVFrame* frame) {
  if (frame->best_effort_timestamp != AV_NOPTS_VALUE) {
    return frame->best_effort_timestamp;
  }
  return frame->pts;
}

double rationalToDouble(AVRational r) {
  if (r.den == 0) {
    return 0.0;
  }
  return static_cast<double>(r.num) / static_cast<double>(r.den);
}

}  // namespace

// ---------------------------------------------------------------------------
// SmokeVideoDecoder
// ---------------------------------------------------------------------------

struct SmokeVideoDecoder::Impl {
  AVFormatContext* fmt = nullptr;
  AVCodecContext* codec = nullptr;
  AVPacket* packet = nullptr;
  AVFrame* frame = nullptr;
  int streamIndex = -1;
  AVRational timeBase{1, 1000};
  bool flushSent = false;
};

SmokeVideoDecoder::SmokeVideoDecoder() : impl_(std::make_unique<Impl>()) {}

SmokeVideoDecoder::~SmokeVideoDecoder() { close(); }

void SmokeVideoDecoder::close() {
  if (!impl_) {
    return;
  }
  if (impl_->frame != nullptr) {
    av_frame_free(&impl_->frame);
  }
  if (impl_->packet != nullptr) {
    av_packet_free(&impl_->packet);
  }
  if (impl_->codec != nullptr) {
    avcodec_free_context(&impl_->codec);
  }
  if (impl_->fmt != nullptr) {
    avformat_close_input(&impl_->fmt);
  }
  impl_->streamIndex = -1;
  impl_->timeBase = AVRational{1, 1000};
  impl_->flushSent = false;
  open_ = false;
  path_.clear();
  codecName_.clear();
  pixelFormatName_.clear();
  width_ = 0;
  height_ = 0;
  fps_ = 0.0;
  declaredFrames_ = 0;
  durationSeconds_ = 0.0;
  startPts_ = 0;
  hasStreamStartTime_ = false;
  decodedCount_ = 0;
  firstPtsSet_ = false;
  firstPts_ = 0;
}

bool SmokeVideoDecoder::open(const std::string& path, std::string* error) {
  if (error != nullptr) {
    error->clear();
  }
  close();
  if (path.empty()) {
    setError(error, "video smoke decoder requires a non-empty path");
    return false;
  }

  int rc = avformat_open_input(&impl_->fmt, path.c_str(), nullptr, nullptr);
  if (rc < 0 || impl_->fmt == nullptr) {
    impl_->fmt = nullptr;
    setError(error, "avformat_open_input failed for '" + path +
                        "': " + ffError(rc));
    return false;
  }
  rc = avformat_find_stream_info(impl_->fmt, nullptr);
  if (rc < 0) {
    setError(error, "avformat_find_stream_info failed for '" + path +
                        "': " + ffError(rc));
    close();
    return false;
  }

  const AVCodec* decoder = nullptr;
  impl_->streamIndex =
      av_find_best_stream(impl_->fmt, AVMEDIA_TYPE_VIDEO, -1, -1, &decoder, 0);
  if (impl_->streamIndex < 0 || decoder == nullptr) {
    setError(error, "no decodable video stream in '" + path + "'");
    close();
    return false;
  }
  AVStream* stream = impl_->fmt->streams[impl_->streamIndex];
  if (stream->codecpar->codec_id != AV_CODEC_ID_H264) {
    setError(error, "video stream codec is " +
                        std::string(avcodec_get_name(stream->codecpar->codec_id)) +
                        ", expected h264");
    close();
    return false;
  }

  impl_->codec = avcodec_alloc_context3(decoder);
  if (impl_->codec == nullptr) {
    setError(error, "avcodec_alloc_context3 failed");
    close();
    return false;
  }
  rc = avcodec_parameters_to_context(impl_->codec, stream->codecpar);
  if (rc < 0) {
    setError(error, "avcodec_parameters_to_context failed: " + ffError(rc));
    close();
    return false;
  }
  // Single-threaded decode keeps frame memory small and deterministic on the
  // PS4 smoke run (720p, 24/30 fps).
  impl_->codec->thread_count = 1;
  impl_->codec->thread_type = 0;
  rc = avcodec_open2(impl_->codec, decoder, nullptr);
  if (rc < 0) {
    setError(error, "avcodec_open2 failed: " + ffError(rc));
    close();
    return false;
  }

  impl_->packet = av_packet_alloc();
  impl_->frame = av_frame_alloc();
  if (impl_->packet == nullptr || impl_->frame == nullptr) {
    setError(error, "FFmpeg packet/frame allocation failed");
    close();
    return false;
  }

  impl_->timeBase = stream->time_base;
  codecName_ = decoder->name != nullptr ? decoder->name : "h264";
  const AVCodecParameters* par = stream->codecpar;
  if (par->width <= 0 || par->height <= 0) {
    setError(error, "decoded video stream has invalid dimensions");
    close();
    return false;
  }
  width_ = static_cast<uint32_t>(par->width);
  height_ = static_cast<uint32_t>(par->height);

  if (impl_->codec->pix_fmt != AV_PIX_FMT_NONE) {
    const char* fmtName = av_get_pix_fmt_name(impl_->codec->pix_fmt);
    pixelFormatName_ = fmtName != nullptr ? fmtName : "unknown";
  }

  AVRational rate = av_guess_frame_rate(impl_->fmt, stream, nullptr);
  if (rate.num <= 0 || rate.den <= 0) {
    rate = stream->avg_frame_rate;
  }
  fps_ = rationalToDouble(rate);
  if (!(fps_ > 0.0)) {
    fps_ = 0.0;
  }
  if (stream->nb_frames > 0) {
    declaredFrames_ = static_cast<uint32_t>(std::min<int64_t>(
        stream->nb_frames, std::numeric_limits<uint32_t>::max()));
  }
  if (stream->duration != AV_NOPTS_VALUE && stream->duration > 0) {
    durationSeconds_ = static_cast<double>(stream->duration) *
                       rationalToDouble(stream->time_base);
  } else if (impl_->fmt->duration != AV_NOPTS_VALUE &&
             impl_->fmt->duration > 0) {
    durationSeconds_ =
        static_cast<double>(impl_->fmt->duration) / AV_TIME_BASE;
  }
  // Baseline stream start time (used for relative reporting when frames carry
  // no usable pts).
  if (stream->start_time != AV_NOPTS_VALUE) {
    startPts_ = stream->start_time;
    hasStreamStartTime_ = true;
  }
  path_ = path;
  open_ = true;
  return true;
}

int SmokeVideoDecoder::nextVideoFrame(SmokeVideoFrame* out,
                                      std::string* error) {
  if (out == nullptr) {
    setError(error, "nextVideoFrame output is null");
    return -1;
  }
  *out = SmokeVideoFrame{};
  if (!open_ || impl_ == nullptr || impl_->codec == nullptr ||
      impl_->fmt == nullptr) {
    setError(error, "video decoder is not open");
    return -1;
  }

  // Release the previously returned AVFrame (the caller's view over its planes
  // stays valid until this call).
  av_frame_unref(impl_->frame);

  for (;;) {
    const int rr = avcodec_receive_frame(impl_->codec, impl_->frame);
    if (rr == 0) {
      const AVFrame* frame = impl_->frame;
      if (frame->width <= 0 || frame->height <= 0) {
        setError(error, "FFmpeg returned a frame with invalid dimensions");
        return -1;
      }
      out->width = static_cast<uint32_t>(frame->width);
      out->height = static_cast<uint32_t>(frame->height);
      out->pixelFormat = frame->format;
      if (frame->format == AV_PIX_FMT_YUV420P) {
        out->plane[0] = frame->data[0];
        out->plane[1] = frame->data[1];
        out->plane[2] = frame->data[2];
        out->stride[0] = frame->linesize[0];
        out->stride[1] = frame->linesize[1];
        out->stride[2] = frame->linesize[2];
        out->planeHeight[0] = frame->height;
        out->planeHeight[1] = (frame->height + 1) / 2;
        out->planeHeight[2] = (frame->height + 1) / 2;
      } else {
        // Preserve the unsupported format for diagnostics; makeFrameView()
        // rejects it with an explicit pixel-format name.
        out->stride[0] = frame->linesize[0];
      }

      const int64_t rawPts = bestPts(frame);
      if (rawPts != AV_NOPTS_VALUE) {
        if (!firstPtsSet_) {
          firstPtsSet_ = true;
          firstPts_ = rawPts;
          startPts_ = rawPts;
        }
        out->pts = rawPts;
        out->hasPts = true;
        out->ptsSeconds =
            static_cast<double>(rawPts - firstPts_) * rationalToDouble(impl_->timeBase);
      } else {
        out->hasPts = false;
        out->pts = 0;
        out->ptsSeconds = fps_ > 0.0 ? decodedCount_ / fps_ : 0.0;
      }
      out->index = decodedCount_++;
      out->keyframe = (frame->flags & AV_FRAME_FLAG_KEY) != 0;
      // The caller may have asked for the pixel format name up front; with
      // FFmpeg's H.264 decoder codec->pix_fmt is already yuv420p, but update
      // once the first real frame confirms it.
      if (pixelFormatName_.empty()) {
        const char* fmtName =
            av_get_pix_fmt_name(static_cast<AVPixelFormat>(frame->format));
        pixelFormatName_ = fmtName != nullptr ? fmtName : "unknown";
      }
      return 1;
    }
    if (rr == AVERROR_EOF) {
      return 0;
    }
    if (rr != AVERROR(EAGAIN)) {
      setError(error, "avcodec_receive_frame failed: " + ffError(rr));
      return -1;
    }

    // Feed more packets.
    bool sentOne = false;
    while (!sentOne) {
      if (impl_->flushSent) {
        // Drain should have produced EOF above; guard against a stuck decoder.
        setError(error, "FFmpeg decoder produced no frame after flush");
        return -1;
      }
      const int rc = av_read_frame(impl_->fmt, impl_->packet);
      if (rc == AVERROR_EOF) {
        const int sendRc = avcodec_send_packet(impl_->codec, nullptr);
        if (sendRc < 0 && sendRc != AVERROR_EOF) {
          setError(error, "avcodec_send_packet(flush) failed: " +
                              ffError(sendRc));
          return -1;
        }
        impl_->flushSent = true;
        break;
      }
      if (rc < 0) {
        setError(error, "av_read_frame failed: " + ffError(rc));
        return -1;
      }
      if (impl_->packet->stream_index != impl_->streamIndex) {
        av_packet_unref(impl_->packet);
        continue;
      }
      const int sendRc = avcodec_send_packet(impl_->codec, impl_->packet);
      av_packet_unref(impl_->packet);
      if (sendRc < 0 && sendRc != AVERROR(EAGAIN)) {
        setError(error, "avcodec_send_packet failed: " + ffError(sendRc));
        return -1;
      }
      sentOne = true;
    }
  }
}

bool SmokeVideoDecoder::makeFrameView(const SmokeVideoFrame& frame,
                                      VideoFrameView* out,
                                      std::string* error) {
  if (out == nullptr) {
    setError(error, "makeFrameView output is null");
    return false;
  }
  *out = VideoFrameView{};
  if (frame.width == 0 || frame.height == 0) {
    setError(error, "decoded frame has zero dimensions");
    return false;
  }
  if ((frame.width & 1u) != 0 || (frame.height & 1u) != 0) {
    setError(error, "YUV420p frame requires even width/height");
    return false;
  }
  if (frame.pixelFormat != AV_PIX_FMT_YUV420P) {
    const char* name = av_get_pix_fmt_name(
        static_cast<AVPixelFormat>(frame.pixelFormat));
    setError(error, std::string("unsupported decoded pixel format ") +
                        (name != nullptr ? name
                                         : std::to_string(frame.pixelFormat)) +
                        " (smoke requires yuv420p)");
    return false;
  }
  const uint32_t chromaWidth = frame.width / 2u;
  const uint32_t chromaHeight = frame.height / 2u;
  if (frame.plane[0] == nullptr || frame.plane[1] == nullptr ||
      frame.plane[2] == nullptr) {
    setError(error, "decoded frame has null plane pointer");
    return false;
  }
  if (frame.stride[0] < static_cast<int>(frame.width) ||
      frame.stride[1] < static_cast<int>(chromaWidth) ||
      frame.stride[2] < static_cast<int>(chromaWidth)) {
    setError(error, "decoded frame linesize smaller than tight row width");
    return false;
  }
  out->width = frame.width;
  out->height = frame.height;
  out->format = PixelFormat::Yuv420p;
  out->data = frame.plane[0];
  out->stride = static_cast<uint32_t>(frame.stride[0]);
  out->sizeBytes = static_cast<size_t>(frame.stride[0]) * frame.height;
  out->data2 = frame.plane[1];
  out->stride2 = static_cast<uint32_t>(frame.stride[1]);
  out->sizeBytes2 = static_cast<size_t>(frame.stride[1]) * chromaHeight;
  out->data3 = frame.plane[2];
  out->stride3 = static_cast<uint32_t>(frame.stride[2]);
  out->sizeBytes3 = static_cast<size_t>(frame.stride[2]) * chromaHeight;
  out->frameIndex = frame.index;
  out->frameTimestampSeconds = frame.ptsSeconds;
  out->mediaTimeSeconds = frame.ptsSeconds;
  return true;
}

bool SmokeVideoDecoder::frameToRgba8(const SmokeVideoFrame& frame,
                                     std::vector<uint8_t>* outRgba,
                                     std::string* error) {
  if (outRgba == nullptr) {
    setError(error, "frameToRgba8 output is null");
    return false;
  }
  VideoFrameView view;
  if (!makeFrameView(frame, &view, error)) {
    return false;
  }
  // BT.709 limited range is the HD movie default (docs/ps4/video_playback.md).
  return videoFrameToRgba8(view, outRgba, error, YuvConversionOptions{});
}

// ---------------------------------------------------------------------------
// SmokeAudioDecoder
// ---------------------------------------------------------------------------

struct SmokeAudioDecoder::Impl {
  AVFormatContext* fmt = nullptr;
  AVCodecContext* codec = nullptr;
  AVPacket* packet = nullptr;
  AVFrame* frame = nullptr;
  SwrContext* swr = nullptr;
  int streamIndex = -1;
  AVRational timeBase{1, 48000};
  bool flushSent = false;
};

SmokeAudioDecoder::SmokeAudioDecoder() : impl_(std::make_unique<Impl>()) {}

SmokeAudioDecoder::~SmokeAudioDecoder() { close(); }

void SmokeAudioDecoder::close() {
  if (!impl_) {
    return;
  }
  if (impl_->swr != nullptr) {
    swr_free(&impl_->swr);
  }
  if (impl_->frame != nullptr) {
    av_frame_free(&impl_->frame);
  }
  if (impl_->packet != nullptr) {
    av_packet_free(&impl_->packet);
  }
  if (impl_->codec != nullptr) {
    avcodec_free_context(&impl_->codec);
  }
  if (impl_->fmt != nullptr) {
    avformat_close_input(&impl_->fmt);
  }
  impl_->streamIndex = -1;
  impl_->timeBase = AVRational{1, 48000};
  impl_->flushSent = false;
  open_ = false;
  codecName_.clear();
  sampleRate_ = 0;
  channels_ = 0;
  declaredFrames_ = 0;
  firstPtsSet_ = false;
  firstPts_ = 0;
}

bool SmokeAudioDecoder::open(const std::string& path, std::string* error) {
  if (error != nullptr) {
    error->clear();
  }
  close();
  if (path.empty()) {
    setError(error, "audio smoke decoder requires a non-empty path");
    return false;
  }
  int rc = avformat_open_input(&impl_->fmt, path.c_str(), nullptr, nullptr);
  if (rc < 0 || impl_->fmt == nullptr) {
    impl_->fmt = nullptr;
    setError(error, "avformat_open_input failed for '" + path +
                        "': " + ffError(rc));
    return false;
  }
  rc = avformat_find_stream_info(impl_->fmt, nullptr);
  if (rc < 0) {
    setError(error, "avformat_find_stream_info failed for '" + path +
                        "': " + ffError(rc));
    close();
    return false;
  }

  const AVCodec* decoder = nullptr;
  const int idx = av_find_best_stream(impl_->fmt, AVMEDIA_TYPE_AUDIO, -1, -1,
                                      &decoder, 0);
  if (idx < 0 || decoder == nullptr) {
    // Movie index 51 is documented as video-only; callers treat this as the
    // expected no-audio fallback.
    setError(error, "no audio stream in '" + path + "'");
    close();
    return false;
  }
  impl_->streamIndex = idx;
  AVStream* stream = impl_->fmt->streams[idx];
  if (stream->codecpar->codec_id != AV_CODEC_ID_AAC) {
    setError(error, std::string("audio stream codec is ") +
                        avcodec_get_name(stream->codecpar->codec_id) +
                        ", expected aac");
    close();
    return false;
  }

  impl_->codec = avcodec_alloc_context3(decoder);
  if (impl_->codec == nullptr) {
    setError(error, "avcodec_alloc_context3 failed (audio)");
    close();
    return false;
  }
  rc = avcodec_parameters_to_context(impl_->codec, stream->codecpar);
  if (rc < 0) {
    setError(error, "avcodec_parameters_to_context failed (audio): " +
                        ffError(rc));
    close();
    return false;
  }
  impl_->codec->thread_count = 1;
  impl_->codec->thread_type = 0;
  rc = avcodec_open2(impl_->codec, decoder, nullptr);
  if (rc < 0) {
    setError(error, "avcodec_open2 failed (audio): " + ffError(rc));
    close();
    return false;
  }

  // Output is always stereo S16 @ 48 kHz so grains feed Ps4AudioOutClock at
  // its nominal 48 kHz / 256-frame grain configuration.
  AVChannelLayout outLayout;
  av_channel_layout_default(&outLayout, 2);
  rc = swr_alloc_set_opts2(&impl_->swr, &outLayout, AV_SAMPLE_FMT_S16, 48000,
                           &impl_->codec->ch_layout, impl_->codec->sample_fmt,
                           impl_->codec->sample_rate, 0, nullptr);
  av_channel_layout_uninit(&outLayout);
  if (rc < 0 || impl_->swr == nullptr) {
    setError(error, "swr_alloc_set_opts2 failed: " + ffError(rc));
    close();
    return false;
  }
  rc = swr_init(impl_->swr);
  if (rc < 0) {
    setError(error, "swr_init failed: " + ffError(rc));
    close();
    return false;
  }

  impl_->packet = av_packet_alloc();
  impl_->frame = av_frame_alloc();
  if (impl_->packet == nullptr || impl_->frame == nullptr) {
    setError(error, "FFmpeg audio packet/frame allocation failed");
    close();
    return false;
  }
  impl_->timeBase = stream->time_base;
  codecName_ = decoder->name != nullptr ? decoder->name : "aac";
  sampleRate_ = impl_->codec->sample_rate;
  channels_ = impl_->codec->ch_layout.nb_channels;
  if (stream->nb_frames > 0) {
    declaredFrames_ = static_cast<uint32_t>(std::min<int64_t>(
        stream->nb_frames, std::numeric_limits<uint32_t>::max()));
  }
  open_ = true;
  return true;
}

bool SmokeAudioDecoder::decodeAll(std::vector<SmokeAudioChunk>* chunks,
                                  std::string* error) {
  if (chunks == nullptr) {
    setError(error, "decodeAll output is null");
    return false;
  }
  chunks->clear();
  if (!open_ || impl_ == nullptr || impl_->codec == nullptr ||
      impl_->swr == nullptr) {
    setError(error, "audio decoder is not open");
    return false;
  }

  constexpr uint32_t kChunkFramesHint = 1024;
  int64_t decodedSamples = 0;

  auto drainFrame = [&]() -> bool {
    const AVFrame* frame = impl_->frame;
    const int maxOut = swr_get_out_samples(impl_->swr, frame->nb_samples);
    if (maxOut < 0) {
      setError(error, "swr_get_out_samples failed: " + ffError(maxOut));
      return false;
    }
    if (maxOut == 0) {
      return true;
    }
    std::vector<int16_t> pcm(static_cast<size_t>(maxOut) * 2u);
    uint8_t* outPlanes[1] = {reinterpret_cast<uint8_t*>(pcm.data())};
    const int converted = swr_convert(
        impl_->swr, outPlanes, maxOut,
        (const uint8_t**)frame->extended_data,
        frame->nb_samples);
    if (converted < 0) {
      setError(error, "swr_convert failed: " + ffError(converted));
      return false;
    }
    if (converted == 0) {
      return true;
    }
    const int64_t rawPts = bestPts(frame);
    if (rawPts != AV_NOPTS_VALUE && !firstPtsSet_) {
      firstPtsSet_ = true;
      firstPts_ = rawPts;
    }
    SmokeAudioChunk chunk;
    chunk.frames = static_cast<uint32_t>(converted);
    chunk.pcm.assign(pcm.begin(), pcm.begin() + static_cast<size_t>(converted) * 2u);
    if (rawPts != AV_NOPTS_VALUE) {
      chunk.pts = rawPts;
      chunk.hasPts = true;
      chunk.ptsSeconds =
          static_cast<double>(rawPts - firstPts_) * rationalToDouble(impl_->timeBase);
    } else {
      chunk.hasPts = false;
      chunk.pts = decodedSamples;
      chunk.ptsSeconds = static_cast<double>(decodedSamples) / 48000.0;
    }
    decodedSamples += converted;
    chunks->push_back(std::move(chunk));
    return true;
  };

  auto receiveLoop = [&]() -> int {
    // 1 = produced ok and need more packets, 0 = EOF, -1 = error
    for (;;) {
      const int rr = avcodec_receive_frame(impl_->codec, impl_->frame);
      if (rr == 0) {
        const bool ok = drainFrame();
        av_frame_unref(impl_->frame);
        if (!ok) {
          return -1;
        }
        continue;
      }
      if (rr == AVERROR_EOF) {
        return 0;
      }
      if (rr == AVERROR(EAGAIN)) {
        return 1;
      }
      setError(error, "avcodec_receive_frame failed (audio): " + ffError(rr));
      return -1;
    }
  };

  for (;;) {
    int state = receiveLoop();
    if (state < 0) {
      return false;
    }
    if (state == 0) {
      break;
    }
    const int rc = av_read_frame(impl_->fmt, impl_->packet);
    if (rc == AVERROR_EOF) {
      const int sendRc = avcodec_send_packet(impl_->codec, nullptr);
      if (sendRc < 0 && sendRc != AVERROR_EOF) {
        setError(error, "avcodec_send_packet(flush) failed (audio): " +
                            ffError(sendRc));
        return false;
      }
      for (;;) {
        const int flushState = receiveLoop();
        if (flushState < 0) {
          return false;
        }
        if (flushState == 0) {
          break;
        }
        if (flushState == 1) {
          setError(error, "audio decoder stalled after flush");
          return false;
        }
      }
      break;
    }
    if (rc < 0) {
      setError(error, "av_read_frame failed (audio): " + ffError(rc));
      return false;
    }
    if (impl_->packet->stream_index != impl_->streamIndex) {
      av_packet_unref(impl_->packet);
      continue;
    }
    const int sendRc = avcodec_send_packet(impl_->codec, impl_->packet);
    av_packet_unref(impl_->packet);
    if (sendRc < 0 && sendRc != AVERROR(EAGAIN)) {
      setError(error, "avcodec_send_packet failed (audio): " +
                          ffError(sendRc));
      return false;
    }
  }

  // Drain resampler delay.
  for (;;) {
    std::vector<int16_t> pcm(static_cast<size_t>(kChunkFramesHint) * 2u);
    uint8_t* outPlanes[1] = {reinterpret_cast<uint8_t*>(pcm.data())};
    const int converted = swr_convert(impl_->swr, outPlanes, kChunkFramesHint,
                                      nullptr, 0);
    if (converted < 0) {
      setError(error, "swr_convert flush failed: " + ffError(converted));
      return false;
    }
    if (converted == 0) {
      break;
    }
    SmokeAudioChunk chunk;
    chunk.frames = static_cast<uint32_t>(converted);
    chunk.pcm.assign(pcm.begin(), pcm.begin() + static_cast<size_t>(converted) * 2u);
    chunk.hasPts = false;
    chunk.pts = decodedSamples;
    chunk.ptsSeconds = static_cast<double>(decodedSamples) / 48000.0;
    decodedSamples += converted;
    chunks->push_back(std::move(chunk));
  }

  if (chunks->empty()) {
    setError(error, "audio stream produced no decodable PCM");
    return false;
  }
  return true;
}

}  // namespace dg::video::smoke
