// Frame staging / upload callback types for the A/V presentation scheduler
// (task r09).
//
// Flow for every newly selected d11 video frame:
//
//   dg::video::VideoPlayer::update()
//     -> VideoFrameUploader::upload(VideoFrameView)   [scheduler FrameSink]
//          1. build StagedFrame + call FrameStageCallback (optional gate)
//          2. forward to the caller's VideoFrameUploader sink (optional; may be
//             null for callback-only consumers)
//          3. build FrameUploadResult + call FrameUploadCallback
//
// Both callbacks run synchronously on the control thread inside
// PresentationScheduler::tick(). `StagedFrame::data` points to the player's
// internal frame buffer and is only valid for the duration of the callback.
// Do not call scheduler transport methods (play/pause/seek/reset/closeVideo)
// or tick() recursively from a callback; queue those requests for after tick().
#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <string>

#include "video_types.h"

namespace dg::avsync {

struct StagedFrame {
  uint32_t width = 0;
  uint32_t height = 0;
  uint32_t stride = 0;  // bytes per row, >= width * 4
  dg::video::PixelFormat format = dg::video::PixelFormat::Rgba8;
  const uint8_t* data = nullptr;  // valid only during the callbacks
  size_t sizeBytes = 0;
  uint32_t frameIndex = 0;
  double frameTimestampSeconds = 0.0;  // frameIndex / fps
  double mediaTimeSeconds = 0.0;       // clip-local position selected by d11
  double presentationSeconds = 0.0;    // master clock when the frame was staged
  uint64_t presentationSerial = 0;     // 1-based staged frame counter since reset
};

struct FrameUploadResult {
  // Metadata copy of the staged frame. `frame.data` is always nullptr here:
  // the underlying pixel storage is owned by the video player.
  StagedFrame frame{};
  bool ok = false;
  bool stagingRejected = false;  // FrameStageCallback returned false
  std::string error;             // staging or sink error when !ok
  double presentationSeconds = 0.0;  // master clock when the upload completed
  bool audioLocked = false;          // clock was audio-master at completion
};

// Optional staging gate, invoked before the sink upload.
// Return true to continue (upload the staged view, then call the upload
// callback). Return false and optionally set *error to reject the frame: the
// sink is not called, the player counts an upload failure and retries the
// frame on the next update().
using FrameStageCallback =
    std::function<bool(const StagedFrame& frame, std::string* error)>;

// Optional upload observer, invoked after the staging gate and the sink
// upload attempt (success or failure).
using FrameUploadCallback =
    std::function<void(const FrameUploadResult& result)>;

}  // namespace dg::avsync
