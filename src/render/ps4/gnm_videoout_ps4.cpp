// PS4 VideoOut glue for the direct GNM backend (OpenOrbis build only).
//
// Mirrors the sequence used by PS4-OpenGNM/freegnm-examples displayctx.c:
//   sceVideoOutOpen(0, BUS_MAIN, 0, NULL)
//   sceVideoOutSetBufferAttribute(A8B8G8R8_SRGB, TILING_MODE_TILE, 16_9, ...)
//   sceVideoOutRegisterBuffers(handle, index, &addr, 1, &attr)
//   sceVideoOutAddFlipEvent(flip_queue, handle, NULL)
//   sceVideoOutSetFlipRate(handle, 0)  // 60 Hz
// and blocks on sceKernelWaitEqueue for the flip completion instead of
// spinning on an EOP label.
//
// This file requires the OpenOrbis sysroot and is NOT compiled by the host
// build (see README.md).
#include "gnm_videoout_ps4.h"

#include <orbis/VideoOut.h>
#include <orbis/libkernel.h>

#include <cstdarg>
#include <cstdio>
#include <cstring>

#ifndef ORBIS_VIDEO_OUT_ASPECT_RATIO_16_9
#define ORBIS_VIDEO_OUT_ASPECT_RATIO_16_9 0
#endif
#ifndef ORBIS_VIDEO_OUT_TILING_MODE_TILE
#define ORBIS_VIDEO_OUT_TILING_MODE_TILE 0
#endif
#ifndef ORBIS_VIDEO_OUT_TILING_MODE_LINEAR
#define ORBIS_VIDEO_OUT_TILING_MODE_LINEAR 1
#endif
#ifndef ORBIS_VIDEO_OUT_PIXEL_FORMAT_A8B8G8R8_SRGB
#define ORBIS_VIDEO_OUT_PIXEL_FORMAT_A8B8G8R8_SRGB 0x80002200u
#endif

namespace dg {
namespace render {
namespace ps4 {
namespace {

void set_err(char* err, std::size_t err_size, const char* fmt, ...) {
    if (!err || err_size == 0) {
        return;
    }
    va_list args;
    va_start(args, fmt);
    std::vsnprintf(err, err_size, fmt, args);
    va_end(args);
}

}  // namespace

bool videoout_open_tiled(VideoOutDisplay* display, int32_t width, int32_t height,
                         int32_t flip_rate, char* err, std::size_t err_size) {
    if (!display) {
        set_err(err, err_size, "videoout_open_tiled: null display");
        return false;
    }
    std::memset(display, 0, sizeof(*display));
    display->handle = -1;

    const int32_t handle = sceVideoOutOpen(0, ORBIS_VIDEO_OUT_BUS_MAIN, 0, nullptr);
    if (handle < 0) {
        set_err(err, err_size, "sceVideoOutOpen failed: 0x%x", static_cast<unsigned>(handle));
        return false;
    }
    display->handle = handle;

    OrbisVideoOutResolutionStatus status;
    std::memset(&status, 0, sizeof(status));
    if (sceVideoOutGetResolutionStatus(handle, &status) != 0) {
        set_err(err, err_size, "sceVideoOutGetResolutionStatus failed");
        videoout_close(display);
        return false;
    }
    // The GNM render targets are sized by the caller; keep the requested mode
    // (1920x1080) and let the system scale for 720p displays, as the
    // hardware-validated samples do.
    display->width = width > 0 ? width : static_cast<int32_t>(status.width ? status.width : 1920);
    display->height = height > 0 ? height : static_cast<int32_t>(status.height ? status.height : 1080);

    OrbisKernelEqueue queue = 0;
    int32_t res = sceKernelCreateEqueue(&queue, "dg-render-flips");
    if (res != 0) {
        set_err(err, err_size, "sceKernelCreateEqueue failed: 0x%x", static_cast<unsigned>(res));
        videoout_close(display);
        return false;
    }
    display->flip_queue = reinterpret_cast<uintptr_t>(queue);

    res = sceVideoOutAddFlipEvent(queue, handle, nullptr);
    if (res != 0) {
        set_err(err, err_size, "sceVideoOutAddFlipEvent failed: 0x%x", static_cast<unsigned>(res));
        videoout_close(display);
        return false;
    }

    res = sceVideoOutSetFlipRate(handle, flip_rate);
    if (res != 0) {
        set_err(err, err_size, "sceVideoOutSetFlipRate failed: 0x%x", static_cast<unsigned>(res));
        videoout_close(display);
        return false;
    }
    return true;
}

bool videoout_register_tiled_rt(VideoOutDisplay* display, uint32_t index, void* tiled_base,
                                uint32_t width, uint32_t height, uint32_t pitch, char* err,
                                std::size_t err_size) {
    if (!display || display->handle < 0 || !tiled_base) {
        set_err(err, err_size, "videoout_register_tiled_rt: invalid argument");
        return false;
    }
    OrbisVideoOutBufferAttribute attr;
    std::memset(&attr, 0, sizeof(attr));
    sceVideoOutSetBufferAttribute(&attr, ORBIS_VIDEO_OUT_PIXEL_FORMAT_A8B8G8R8_SRGB,
                                  ORBIS_VIDEO_OUT_TILING_MODE_TILE,
                                  ORBIS_VIDEO_OUT_ASPECT_RATIO_16_9, width, height, pitch);

    void* address = tiled_base;
    const int32_t res =
        sceVideoOutRegisterBuffers(display->handle, static_cast<int32_t>(index), &address, 1, &attr);
    if (res < 0) {
        set_err(err, err_size, "sceVideoOutRegisterBuffers(%u) failed: 0x%x", index,
                static_cast<unsigned>(res));
        return false;
    }
    if (index + 1 > display->registered_buffers) {
        display->registered_buffers = index + 1;
    }
    return true;
}

bool videoout_wait_flip(VideoOutDisplay* display, int32_t timeout_us, char* err,
                        std::size_t err_size) {
    if (!display || display->handle < 0 || display->flip_queue == 0) {
        set_err(err, err_size, "videoout_wait_flip: display not open");
        return false;
    }
    OrbisKernelEvent event;
    std::memset(&event, 0, sizeof(event));
    int32_t count = 0;
    OrbisKernelUseconds timeout = timeout_us > 0 ? static_cast<OrbisKernelUseconds>(timeout_us) : 0;
    const int32_t res = sceKernelWaitEqueue(reinterpret_cast<OrbisKernelEqueue>(display->flip_queue),
                                            &event, 1, &count, timeout_us > 0 ? &timeout : nullptr);
    if (res != 0) {
        set_err(err, err_size, "sceKernelWaitEqueue failed: 0x%x", static_cast<unsigned>(res));
        return false;
    }
    if (count <= 0) {
        set_err(err, err_size, "sceKernelWaitEqueue returned no flip event");
        return false;
    }
    return true;
}

bool videoout_poll_flip(VideoOutDisplay* display, bool* flipped, char* err,
                        std::size_t err_size) {
    if (flipped) {
        *flipped = false;
    }
    if (!display || display->handle < 0 || display->flip_queue == 0) {
        set_err(err, err_size, "videoout_poll_flip: display not open");
        return false;
    }
    OrbisKernelEvent event;
    std::memset(&event, 0, sizeof(event));
    int32_t count = 0;
    // 1 microsecond wait behaves as a non-blocking poll. A timeout or empty
    // queue is not an error here: the caller simply keeps the flip pending
    // (a persistent failure surfaces in the bounded videoout_wait_flip).
    OrbisKernelUseconds timeout = 1;
    const int32_t res = sceKernelWaitEqueue(reinterpret_cast<OrbisKernelEqueue>(display->flip_queue),
                                            &event, 1, &count, &timeout);
    if (res == 0 && count > 0) {
        if (flipped) {
            *flipped = true;
        }
    }
    return true;
}

void videoout_close(VideoOutDisplay* display) {
    if (!display) {
        return;
    }
    if (display->flip_queue != 0) {
        sceKernelDeleteEqueue(reinterpret_cast<OrbisKernelEqueue>(display->flip_queue));
        display->flip_queue = 0;
    }
    if (display->handle >= 0) {
        for (uint32_t i = 0; i < display->registered_buffers; ++i) {
            sceVideoOutUnregisterBuffers(display->handle, static_cast<int32_t>(i));
        }
        sceVideoOutClose(display->handle);
        display->handle = -1;
    }
    display->registered_buffers = 0;
}

}  // namespace ps4
}  // namespace render
}  // namespace dg
