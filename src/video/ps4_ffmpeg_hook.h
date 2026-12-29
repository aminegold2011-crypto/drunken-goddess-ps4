// Optional FFmpeg software decode hook for PS4 video playback (c09 primary
// path). Compiled only when DG_VIDEO_ENABLE_FFMPEG=ON (CMake option
// DG_VIDEO_ENABLE_FFMPEG). When disabled the factory returns nullptr and
// ps4FfmpegHookCompiled() reports false, so the default host build has no
// FFmpeg dependency.
//
// The hook decodes H.264/AAC-derived movies through libavformat/libavcodec and
// converts every presented frame to tightly packed RGBA8 with libswscale. Frame
// indexing follows the VideoPlayer contract: frame index n is presented at
// n / fps seconds, matching docs/ps4/video_playback.md (host-prepared 720p
// CFR movies) and the d11 Ps4VideoDecodeHook abstraction.
#pragma once

#include <memory>

#include "ps4_decode_hook.h"

namespace dg::video {

// True when this translation unit was compiled with DG_VIDEO_ENABLE_FFMPEG=ON
// and therefore provides a real software decoder.
bool ps4FfmpegHookCompiled() noexcept;

// Returns a new FFmpeg software decode hook, or nullptr when FFmpeg support was
// not compiled in.
std::unique_ptr<Ps4VideoDecodeHook> createPs4FfmpegDecodeHook();

}  // namespace dg::video
