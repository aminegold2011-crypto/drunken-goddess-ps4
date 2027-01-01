// Self-contained OpenH264 software decode hook for PS4 video playback (p25).
//
// Compiled only when DG_VIDEO_ENABLE_OPENH264=ON (CMake option
// DG_VIDEO_ENABLE_OPENH264, requires DG_OPENH264_INCLUDE_DIR and
// DG_OPENH264_LIBRARY built by scripts/ps4/ci/build-openh264.sh). The hook
// uses the in-tree MP4 demuxer (mp4_demuxer.h) to read H.264 access units and
// OpenH264's decoder API to reconstruct frames. Outputs tightly packed RGBA8
// (BT.709 limited-range conversion shared with the GNM presenter), YUV420p or
// NV12 according to Ps4DecoderConfig::outputFormat.
//
// Frame indexing follows the VideoPlayer contract: frame index n is presented
// at n / fps seconds (presentation order). The demuxer's ctts composition
// offsets are resolved to a presentation-order permutation (fix05 agent-8);
// OpenH264 emits frames in display order and echoes the per-access-unit
// timestamp (sampleIndex + 1), so decoded frames are mapped back to their
// presentation index. This keeps B-frame originals such as
// T_EVENT_010_090.mp4 decodable while the uniform720 pack (no ctts) maps
// identity. Random access resets the decoder at the preceding stss sync
// sample (in decode order) and decodes forward; exact repeats are served from
// the last decoded frame cache.
#pragma once

#include <memory>

#include "ps4_decode_hook.h"

namespace dg::video {

// True when this translation unit was compiled with DG_VIDEO_ENABLE_OPENH264=1
// and therefore provides a real software decoder.
bool ps4OpenH264HookCompiled() noexcept;

// Returns a new OpenH264 software decode hook, or nullptr when OpenH264 was
// not compiled in.
std::unique_ptr<Ps4VideoDecodeHook> createPs4OpenH264DecodeHook();

}  // namespace dg::video
