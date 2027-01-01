// PS4 window backend native handle description (task p27).
//
// On PS4 there is no desktop window: Window::create(WindowMode::Windowed or
// BorderlessFullscreen) opens a VideoOut display with sceVideoOutOpen() and
// creates a kernel event queue with a flip event attached to that display.
// Window::nativeHandle() returns a pointer to the backend-owned
// Ps4WindowNativeHandle below so the renderer can reuse the exact display
// handle instead of opening a second one, read the current display mode and
// wait on the flip queue.  Window::pollEvents() does not consume flip events
// (it only drains UserService login/logout events), so the queue is left to
// the single renderer/presenter consumer.  The pointer stays valid until the
// Window is destroyed; the caller must not free it.
#pragma once

#include <cstdint>

#include "platform/platform_config.h"

#if DG_PLATFORM_PS4

namespace dg::platform {

struct Ps4WindowNativeHandle {
  // sceVideoOutOpen() handle, or -1 when the backend runs in the host
  // compile-check fallback (DG_PLATFORM_PS4_SDK=0) or failed to open.
  std::int32_t video_out_handle = -1;
  // OpenOrbis user id passed to sceVideoOutOpen (ORBIS_VIDEO_USER_MAIN=0xFF).
  std::int32_t video_out_user_id = 0xFF;
  // OpenOrbis bus id passed to sceVideoOutOpen (ORBIS_VIDEO_OUT_BUS_MAIN=0).
  std::int32_t video_out_bus_id = 0;
  // OrbisKernelEqueue created with sceKernelCreateEqueue; 0 when unavailable.
  std::uint64_t flip_queue = 0;
  // Foreground UserService user id observed at open time, or -1 if unknown.
  std::int32_t active_user_id = -1;
  // True when the handle/queue above come from real OpenOrbis/libkernel calls.
  bool sdk_backed = false;
};

}  // namespace dg::platform

#endif  // DG_PLATFORM_PS4
