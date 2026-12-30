// PS4 VideoOut cookbook snippet: open, tiled scanout buffer registration,
// flip submission, flip-event wait/poll, status and teardown.
//
// Compile-checked against OpenOrbis v0.5.4 <orbis/VideoOut.h> and
// <orbis/libkernel.h> (console-PENDING). Mirrors
// src/render/ps4/gnm_videoout_ps4.cpp and
// src/video/ps4_videoout_orbis.cpp, plus OpenOrbis sample
// samples/audio-wav (library init pattern) and freegnm-examples
// shared/src/displayctx.c.
//
// OpenOrbis v0.5.4: <orbis/VideoOut.h>, <orbis/_types/video.h>.
// Link libraries: -lSceVideoOut -lkernel.
#include <orbis/VideoOut.h>
#include <orbis/libkernel.h>

#include <cstdint>
#include <cstring>

struct DgCookbookVideoOut {
  int32_t handle;
  OrbisKernelEqueue flip_queue;  // uint64_t event queue handle
  uint32_t registered_buffers;
  uint32_t width;
  uint32_t height;
};

// Opens the main VideoOut bus, queries the display resolution, creates the
// flip event queue, registers flip events and sets the flip rate (0 = 60 Hz).
// Tiled buffers registered on this handle must be GNM render targets with the
// same dimensions and pitch = sceGnmRtGetPitch(&rt).
extern "C" int dg_cookbook_videoout_open(DgCookbookVideoOut* vo, int32_t width,
                                         int32_t height, int32_t flip_rate) {
  if (vo == nullptr) {
    return -1;
  }
  std::memset(vo, 0, sizeof(*vo));
  vo->handle = -1;

  // sceVideoOutOpen(userId, bus, index, param): every known sample and repo
  // caller passes userId 0, bus ORBIS_VIDEO_OUT_BUS_MAIN (0), index 0, NULL.
  const int32_t handle = sceVideoOutOpen(0, ORBIS_VIDEO_OUT_BUS_MAIN, 0, nullptr);
  if (handle < 0) {
    return handle;
  }
  vo->handle = handle;

  OrbisVideoOutResolutionStatus status;
  std::memset(&status, 0, sizeof(status));
  if (sceVideoOutGetResolutionStatus(handle, &status) != 0) {
    sceVideoOutClose(handle);
    vo->handle = -1;
    return -2;
  }
  // Keep the caller's render size (e.g. 1920x1080) even on a 720p panel and
  // let VideoOut scale, as the hardware-validated samples do.
  vo->width = width > 0 ? static_cast<uint32_t>(width)
                        : static_cast<uint32_t>(status.width ? status.width : 1920);
  vo->height = height > 0 ? static_cast<uint32_t>(height)
                          : static_cast<uint32_t>(status.height ? status.height : 1080);

  int32_t res = sceKernelCreateEqueue(&vo->flip_queue, "dg-cookbook-flips");
  if (res != 0) {
    sceVideoOutClose(handle);
    vo->handle = -1;
    return res;
  }
  res = sceVideoOutAddFlipEvent(vo->flip_queue, handle, nullptr);
  if (res != 0) {
    sceKernelDeleteEqueue(vo->flip_queue);
    vo->flip_queue = 0;
    sceVideoOutClose(handle);
    vo->handle = -1;
    return res;
  }
  // ORBIS_VIDEO_OUT_FLIP_60HZ = 0; use 1/2 for 30/20 Hz throttling.
  res = sceVideoOutSetFlipRate(handle, flip_rate);
  if (res != 0) {
    sceKernelDeleteEqueue(vo->flip_queue);
    vo->flip_queue = 0;
    sceVideoOutClose(handle);
    vo->handle = -1;
    return res;
  }
  return 0;
}

// Registers one tiled GNM render target as a scanout buffer at `index`.
// Buffer must be in direct memory and stay alive while registered.
// Format A8B8G8R8_SRGB = 0x80002200; tiling TILE = 0; aspect 16:9 = 0.
extern "C" int dg_cookbook_videoout_register_tiled(DgCookbookVideoOut* vo,
                                                   uint32_t index, void* tiled_base,
                                                   uint32_t width, uint32_t height,
                                                   uint32_t pitch) {
  if (vo == nullptr || vo->handle < 0 || tiled_base == nullptr || width == 0 || height == 0 ||
      pitch == 0) {
    return -1;
  }
  OrbisVideoOutBufferAttribute attr;
  std::memset(&attr, 0, sizeof(attr));
  sceVideoOutSetBufferAttribute(&attr, ORBIS_VIDEO_OUT_PIXEL_FORMAT_A8B8G8R8_SRGB,
                                ORBIS_VIDEO_OUT_TILING_MODE_TILE,
                                ORBIS_VIDEO_OUT_ASPECT_RATIO_16_9, width, height, pitch);
  void* address = tiled_base;
  const int32_t rc = sceVideoOutRegisterBuffers(vo->handle, static_cast<int32_t>(index),
                                                &address, 1, &attr);
  if (rc == 0 && index + 1 > vo->registered_buffers) {
    vo->registered_buffers = index + 1;
  }
  return rc;
}

// Submits a flip immediately (VSYNC). For single-buffer display the caller
// usually submits the same buffer that GNM rendered via
// sceGnmSubmitAndFlipCommandBuffers instead of calling this separately.
extern "C" int dg_cookbook_videoout_submit_flip(DgCookbookVideoOut* vo,
                                                int32_t buffer_index, int64_t flip_arg) {
  if (vo == nullptr || vo->handle < 0) {
    return -1;
  }
  return sceVideoOutSubmitFlip(vo->handle, buffer_index, ORBIS_VIDEO_OUT_FLIP_VSYNC, flip_arg);
}

// Blocks until one flip event arrives. timeout_us == 0 waits indefinitely;
// timeout_us > 0 returns a negative error on timeout.
extern "C" int dg_cookbook_videoout_wait_flip(DgCookbookVideoOut* vo, int32_t timeout_us) {
  if (vo == nullptr || vo->handle < 0 || vo->flip_queue == 0) {
    return -1;
  }
  OrbisKernelEvent event;
  std::memset(&event, 0, sizeof(event));
  int32_t count = 0;
  OrbisKernelUseconds timeout = timeout_us > 0 ? static_cast<OrbisKernelUseconds>(timeout_us) : 0;
  const int32_t rc = sceKernelWaitEqueue(vo->flip_queue, &event, 1, &count,
                                         timeout_us > 0 ? &timeout : nullptr);
  if (rc != 0) {
    return rc;
  }
  return count > 0 ? 0 : -2;
}

// Non-blocking poll (1 us wait). Sets *out_flipped = 1 when an event was
// consumed, 0 otherwise. A timeout is not an error.
extern "C" int dg_cookbook_videoout_poll_flip(DgCookbookVideoOut* vo, int32_t* out_flipped) {
  if (out_flipped != nullptr) {
    *out_flipped = 0;
  }
  if (vo == nullptr || vo->handle < 0 || vo->flip_queue == 0) {
    return -1;
  }
  OrbisKernelEvent event;
  std::memset(&event, 0, sizeof(event));
  int32_t count = 0;
  OrbisKernelUseconds timeout = 1;
  const int32_t rc = sceKernelWaitEqueue(vo->flip_queue, &event, 1, &count, &timeout);
  if (rc == 0 && count > 0 && out_flipped != nullptr) {
    *out_flipped = 1;
  }
  return 0;
}

// Queries the last flip status and the pending-flip count.
extern "C" int dg_cookbook_videoout_status(const DgCookbookVideoOut* vo,
                                           OrbisVideoOutFlipStatus* out_status,
                                           int32_t* out_pending) {
  if (vo == nullptr || vo->handle < 0 || out_status == nullptr) {
    return -1;
  }
  std::memset(out_status, 0, sizeof(*out_status));
  const int32_t rc = sceVideoOutGetFlipStatus(vo->handle, out_status);
  if (out_pending != nullptr) {
    *out_pending = sceVideoOutIsFlipPending(vo->handle);
  }
  return rc;
}

// Unregisters buffers, closes the handle and deletes the flip event queue.
// Callers must stop submitting flips before closing.
extern "C" void dg_cookbook_videoout_close(DgCookbookVideoOut* vo) {
  if (vo == nullptr) {
    return;
  }
  if (vo->flip_queue != 0) {
    sceKernelDeleteEqueue(vo->flip_queue);
    vo->flip_queue = 0;
  }
  if (vo->handle >= 0) {
    for (uint32_t i = 0; i < vo->registered_buffers; ++i) {
      sceVideoOutUnregisterBuffers(vo->handle, static_cast<int32_t>(i));
    }
    sceVideoOutClose(vo->handle);
    vo->handle = -1;
  }
  vo->registered_buffers = 0;
}
