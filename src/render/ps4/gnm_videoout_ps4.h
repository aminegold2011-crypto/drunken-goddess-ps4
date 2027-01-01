// Thin PS4 VideoOut shim used by the direct GNM backend.
//
// Kept separate from gnm_backend.cpp so the GNM command-buffer code can be
// compile-checked against the OpenGNM headers on a host; only
// gnm_videoout_ps4.cpp needs the OpenOrbis sysroot (<orbis/VideoOut.h>,
// <orbis/libkernel.h>).
#pragma once

#include <cstddef>
#include <cstdint>

namespace dg {
namespace render {
namespace ps4 {

struct VideoOutDisplay {
    int32_t handle;
    uintptr_t flip_queue;  // OrbisKernelEqueue stored as an integer
    int32_t width;
    int32_t height;
    uint32_t registered_buffers;
};

// Opens VideoOut on bus main and creates the flip event queue.
// flip_rate: 0 = 60 Hz (ORBIS_VIDEO_OUT_FLIP_60HZ), 1 = 30 Hz.
bool videoout_open_tiled(VideoOutDisplay* display, int32_t width, int32_t height,
                         int32_t flip_rate, char* err, std::size_t err_size);

// Registers one tiled GNM render target address as VideoOut buffer `index`
// (A8B8G8R8_SRGB scanout, TILING_MODE_TILE, 16:9).
bool videoout_register_tiled_rt(VideoOutDisplay* display, uint32_t index, void* tiled_base,
                                uint32_t width, uint32_t height, uint32_t pitch, char* err,
                                std::size_t err_size);

// Blocks on the flip event queue until one flip event has been consumed by
// scanout. timeout_us == 0 waits indefinitely; timeout_us > 0 bounds the wait.
// Returns false on timeout or kernel error (err describes the failure).
bool videoout_wait_flip(VideoOutDisplay* display, int32_t timeout_us, char* err,
                        std::size_t err_size);

// Non-blocking flip-event poll used to retire completed flips without
// stalling the render thread. Sets *flipped = true and consumes one queued
// event when a flip completed; *flipped = false when none is ready yet.
// Returns false only for an invalid display argument.
bool videoout_poll_flip(VideoOutDisplay* display, bool* flipped, char* err,
                        std::size_t err_size);

void videoout_close(VideoOutDisplay* display);

}  // namespace ps4
}  // namespace render
}  // namespace dg
