// PS4 window backend (task p27).
//
// There is no desktop window on PS4.  In a real PS4 build
// (DG_PLATFORM_PS4_SDK=1, OpenOrbis headers available) WindowMode::Windowed and
// BorderlessFullscreen open the main VideoOut display with sceVideoOutOpen(),
// read the display mode with sceVideoOutGetResolutionStatus(), create a kernel
// event queue and attach a flip event source to the display.  The display
// handle and flip queue are exposed through Window::nativeHandle()
// (Ps4WindowNativeHandle) for a renderer/presenter that wants to submit flips
// and wait for completions; this backend intentionally does not consume flip
// events from the queue so it cannot steal them from that consumer.
//
// pollEvents() drains UserService login/logout events (non-blocking): logging
// out the tracked foreground user queues FocusLost + CloseRequested; a login
// with no tracked user queues FocusGained.
// The OpenOrbis v0.5.4 SystemService.h only exposes unusable void placeholders
// for sceSystemServiceGetStatus/GetPSButtonEvent/ReceiveEvent, so PS-button
// quit and suspend notifications cannot be observed through this header set
// (documented as a console-PENDING check in reports/tasks/p27.md).  Pad input
// is owned by the scePad input backend in src/input.
//
// The DG_PLATFORM_PS4_SDK=0 host compile-check build keeps the same public
// state machine without OpenOrbis calls (nativeHandle() is nullptr).
#include "platform/window_backend.h"

#if DG_PLATFORM_PS4

#include "platform/ps4_sdk.h"
#include "platform/window_ps4.h"

#include <cstdint>
#include <memory>
#include <string>
#include <utility>
#include <vector>

#if DG_PLATFORM_PS4_SDK

#include <orbis/UserService.h>
#include <orbis/VideoOut.h>
#include <orbis/libkernel.h>

// OpenOrbis v0.5.4 pin checks (compile-time), mirroring the signatures in
// include/orbis/VideoOut.h / UserService.h / _types/user.h.
static_assert(ORBIS_USER_SERVICE_USER_ID_INVALID == -1,
              "OpenOrbis invalid user id changed");
static_assert(ORBIS_VIDEO_USER_MAIN == 0xFF,
              "OpenOrbis main video user id changed");
static_assert(ORBIS_VIDEO_OUT_BUS_MAIN == 0,
              "OpenOrbis main video bus id changed");

#endif  // DG_PLATFORM_PS4_SDK

namespace dg::platform::detail {
namespace {

#if DG_PLATFORM_PS4_SDK

std::string hex32(std::uint32_t value) {
  static const char kDigits[] = "0123456789ABCDEF";
  std::string text = "0x";
  for (int shift = 28; shift >= 0; shift -= 4) {
    text.push_back(kDigits[(value >> shift) & 0xFu]);
  }
  return text;
}

class Ps4WindowBackend final : public WindowBackend {
 public:
  explicit Ps4WindowBackend(const WindowDesc& desc)
      : width_(desc.width), height_(desc.height) {
    native_.video_out_user_id = ORBIS_VIDEO_USER_MAIN;
    native_.video_out_bus_id = ORBIS_VIDEO_OUT_BUS_MAIN;
  }

  ~Ps4WindowBackend() override { closeNative(); }

  bool create(std::string* error) {
    // Track the foreground user for logout handling.  A failure here is not
    // fatal: VideoOut still opens as ORBIS_VIDEO_USER_MAIN and logout is only
    // reported once a user id is known.
    std::int32_t user_id = ORBIS_USER_SERVICE_USER_ID_INVALID;
    if (sceUserServiceGetForegroundUser(&user_id) != 0 ||
        user_id == ORBIS_USER_SERVICE_USER_ID_INVALID) {
      user_id = ORBIS_USER_SERVICE_USER_ID_INVALID;
      if (sceUserServiceGetInitialUser(&user_id) != 0) {
        user_id = ORBIS_USER_SERVICE_USER_ID_INVALID;
      }
    }
    native_.active_user_id = user_id;

    const std::int32_t handle = sceVideoOutOpen(
        static_cast<OrbisUserServiceUserId>(ORBIS_VIDEO_USER_MAIN),
        ORBIS_VIDEO_OUT_BUS_MAIN, 0, nullptr);
    if (handle < 0) {
      if (error != nullptr) {
        *error = "PS4 window: sceVideoOutOpen failed: " +
                 hex32(static_cast<std::uint32_t>(handle));
      }
      return false;
    }
    native_.video_out_handle = handle;

    // The console output mode is system controlled; read it once at open.
    OrbisVideoOutResolutionStatus resolution{};
    if (sceVideoOutGetResolutionStatus(handle, &resolution) == 0 &&
        resolution.width > 0 && resolution.height > 0) {
      width_ = static_cast<int>(resolution.width);
      height_ = static_cast<int>(resolution.height);
    }

    OrbisKernelEqueue queue = 0;
    std::int32_t res = sceKernelCreateEqueue(&queue, "dg-window-flips");
    if (res != 0 || queue == 0) {
      if (error != nullptr) {
        *error = "PS4 window: sceKernelCreateEqueue failed: " +
                 hex32(static_cast<std::uint32_t>(res));
      }
      closeNative();
      return false;
    }
    native_.flip_queue = static_cast<std::uint64_t>(queue);

    res = sceVideoOutAddFlipEvent(queue, handle, nullptr);
    if (res != 0) {
      if (error != nullptr) {
        *error = "PS4 window: sceVideoOutAddFlipEvent failed: " +
                 hex32(static_cast<std::uint32_t>(res));
      }
      closeNative();
      return false;
    }
    native_.sdk_backed = true;
    valid_ = true;
    return true;
  }

  bool isValid() const noexcept override { return valid_; }
  bool isHeadless() const noexcept override { return false; }
  int width() const noexcept override { return width_; }
  int height() const noexcept override { return height_; }
  bool shouldClose() const noexcept override { return closeRequested_; }

  void requestClose() noexcept override {
    if (closeRequested_) return;
    closeRequested_ = true;
    pushEvent(WindowEventType::CloseRequested);
  }

  void setTitle(const std::string& /*title*/) override {
    // PS4 has no window title bar; Window keeps the title for debug overlays.
  }

  void resize(int width, int height) override {
    if (width <= 0 || height <= 0) return;
    // The PS4 output mode is controlled by the system; update the logical
    // size reported to the runtime and queue a Resized event.
    width_ = width;
    height_ = height;
    pushEvent(WindowEventType::Resized, width, height);
  }

  void pollEvents(std::vector<WindowEvent>& events) override {
    // Flip events stay queued for the renderer/presenter consuming
    // nativeHandle()->flip_queue; Window events only report user/focus/close.
    drainUserEvents();
    if (!events_.empty()) {
      events.insert(events.end(), events_.begin(), events_.end());
      events_.clear();
    }
  }

  void* nativeHandle() const noexcept override {
    return native_.sdk_backed
               ? const_cast<Ps4WindowNativeHandle*>(&native_)
               : nullptr;
  }

 private:
  void drainUserEvents() {
    // Bound the loop; login/logout is low frequency.  The normal exhaustion
    // result is ORBIS_USER_SERVICE_ERROR_NO_EVENT.
    for (int i = 0; i < 8; ++i) {
      OrbisUserServiceEvent event{};
      const std::int32_t res = sceUserServiceGetEvent(&event);
      if (res != 0) break;
      if (event.event == SCE_USER_SERVICE_EVENT_TYPE_LOGIN) {
        if (native_.active_user_id == ORBIS_USER_SERVICE_USER_ID_INVALID) {
          native_.active_user_id = event.userId;
          pushEvent(WindowEventType::FocusGained);
        }
      } else if (event.event == SCE_USER_SERVICE_EVENT_TYPE_LOGOUT) {
        if (native_.active_user_id != ORBIS_USER_SERVICE_USER_ID_INVALID &&
            event.userId == native_.active_user_id) {
          native_.active_user_id = ORBIS_USER_SERVICE_USER_ID_INVALID;
          pushEvent(WindowEventType::FocusLost);
          requestClose();
        }
      }
    }
  }

  void closeNative() noexcept {
    if (native_.flip_queue != 0) {
      (void)sceKernelDeleteEqueue(
          static_cast<OrbisKernelEqueue>(native_.flip_queue));
      native_.flip_queue = 0;
    }
    if (native_.video_out_handle >= 0) {
      (void)sceVideoOutClose(native_.video_out_handle);
      native_.video_out_handle = -1;
    }
    native_.sdk_backed = false;
    valid_ = false;
  }

  void pushEvent(WindowEventType type, int param1 = 0, int param2 = 0) {
    WindowEvent event;
    event.type = type;
    event.param1 = param1;
    event.param2 = param2;
    events_.push_back(std::move(event));
  }

  Ps4WindowNativeHandle native_;
  int width_ = 0;
  int height_ = 0;
  // False until create() succeeds; avoids reporting a half-open handle.
  bool valid_ = false;
  bool closeRequested_ = false;
  std::vector<WindowEvent> events_;
};

#else  // !DG_PLATFORM_PS4_SDK: host compile-check fallback

// Host compile-check fallback (DG_PLATFORM_PS4_SDK=0): same window state
// machine as the SDK path, without OpenOrbis calls.  nativeHandle() is null.
class Ps4WindowBackend final : public WindowBackend {
 public:
  explicit Ps4WindowBackend(const WindowDesc& desc)
      : width_(desc.width), height_(desc.height) {}

  bool isValid() const noexcept override { return true; }
  bool isHeadless() const noexcept override { return false; }
  int width() const noexcept override { return width_; }
  int height() const noexcept override { return height_; }
  bool shouldClose() const noexcept override { return closeRequested_; }

  void requestClose() noexcept override {
    if (closeRequested_) return;
    closeRequested_ = true;
    pushEvent(WindowEventType::CloseRequested);
  }

  void setTitle(const std::string& /*title*/) override {}

  void resize(int width, int height) override {
    if (width <= 0 || height <= 0) return;
    width_ = width;
    height_ = height;
    pushEvent(WindowEventType::Resized, width, height);
  }

  void pollEvents(std::vector<WindowEvent>& events) override {
    if (!events_.empty()) {
      events.insert(events.end(), events_.begin(), events_.end());
      events_.clear();
    }
  }

  void* nativeHandle() const noexcept override { return nullptr; }

 private:
  void pushEvent(WindowEventType type, int param1 = 0, int param2 = 0) {
    WindowEvent event;
    event.type = type;
    event.param1 = param1;
    event.param2 = param2;
    events_.push_back(std::move(event));
  }

  int width_ = 0;
  int height_ = 0;
  bool closeRequested_ = false;
  std::vector<WindowEvent> events_;
};

#endif  // DG_PLATFORM_PS4_SDK

}  // namespace

std::unique_ptr<WindowBackend> createNativeWindowBackend(const WindowDesc& desc,
                                                         std::string* error) {
  if (error != nullptr) error->clear();
#if DG_PLATFORM_PS4_SDK
  auto backend = std::make_unique<Ps4WindowBackend>(desc);
  if (!backend->create(error)) return nullptr;
  return backend;
#else
  (void)error;
  return std::make_unique<Ps4WindowBackend>(desc);
#endif
}

}  // namespace dg::platform::detail

#endif  // DG_PLATFORM_PS4
