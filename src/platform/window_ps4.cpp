#include "platform/window_backend.h"

#if DG_PLATFORM_PS4

#include <string>
#include <utility>
#include <vector>

namespace dg::platform::detail {
namespace {

// PS4 STUB window backend.
//
// On PS4 there is no desktop window in the Win32/X11 sense: the renderer layer
// (OpenGNM/GCM or ps4-kit RADV/Vulkan, see c06/d04) owns the video output /
// swapchain, and the input layer (c07/d07) owns DualShock 4 pad events.  This
// stub keeps the Window abstraction usable in headless/CI builds and gives the
// PS4 port a single place to attach those subsystems:
//
// TODO(d02/PS4): register with the video output backend created by c06/d04 and
//   return its display/swapchain handle from nativeHandle().
// TODO(d02/PS4): translate sceVideoOutSetFlipRate / vblank events into frame
//   pacing and expose the current video mode dimensions from width()/height().
// TODO(d02/PS4): feed pad/system events (PS button / quit request) from the
//   input backend (c07/d07) into pollEvents().
// TODO(d02/PS4): confirm how a homebrew application requests termination on the
//   target firmware (c04/c12) and map it to requestClose()/CloseRequested.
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

  void setTitle(const std::string& /*title*/) override {
    // Not applicable on PS4 (no window title bar); store if a debug overlay
    // needs it once the video output backend exists.
  }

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

  void* nativeHandle() const noexcept override {
    // TODO(d02/PS4): return the video output / swapchain handle.
    return nullptr;
  }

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

}  // namespace

std::unique_ptr<WindowBackend> createNativeWindowBackend(const WindowDesc& desc,
                                                         std::string* error) {
  if (error != nullptr) error->clear();
  return std::make_unique<Ps4WindowBackend>(desc);
}

}  // namespace dg::platform::detail

#endif  // DG_PLATFORM_PS4
