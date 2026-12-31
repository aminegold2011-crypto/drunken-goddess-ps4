// Window creation abstraction with an always-available dummy headless mode.
#pragma once

#include <memory>
#include <string>
#include <vector>

#include "platform/platform_config.h"

namespace dg::platform {

enum class WindowMode {
  Windowed,            // OS window with a client area (Win32 / X11)
  BorderlessFullscreen,// OS window covering the primary display
  Headless             // No OS window; deterministic dummy backend for tests/CI
};

enum class WindowEventType {
  CloseRequested,
  Resized,       // param1 = new width, param2 = new height
  FocusGained,
  FocusLost,
  KeyDown,       // param1 = platform key code (Windows VK / X11 KeySym)
  KeyUp,         // param1 = platform key code
  TextInput,     // text = UTF-8 text
  MouseMove,     // param1 = x, param2 = y
  MouseButtonDown,  // param1 = button (1=left, 2=right, 3=middle), param2 = x
  MouseButtonUp,    // param1 = button, param2 = x
  MouseWheel,    // param1 = vertical delta, param2 = horizontal delta
};

struct WindowEvent {
  WindowEventType type = WindowEventType::CloseRequested;
  int param1 = 0;
  int param2 = 0;
  std::string text;
};

struct WindowDesc {
  std::string title = "Drunken Goddess Reflux";
  int width = 1280;
  int height = 720;
  WindowMode mode = WindowMode::Headless;
  bool resizable = true;
  bool visible = true;
};

// Move-only handle.  All methods are safe on a moved-from/empty Window (queries
// return defaults, mutators do nothing).  Native windows must be created,
// polled and destroyed on the same thread.
class Window {
 public:
  Window() noexcept;
  ~Window();
  Window(Window&& other) noexcept;
  Window& operator=(Window&& other) noexcept;
  Window(const Window&) = delete;
  Window& operator=(const Window&) = delete;

  // Creates a window.  WindowMode::Headless always succeeds for positive
  // dimensions on every platform.  Native modes fail on Linux when built
  // without X11 or when no display is available.  Returns nullptr and fills
  // *error on failure.
  static std::unique_ptr<Window> create(const WindowDesc& desc,
                                        std::string* error = nullptr);

  bool isValid() const noexcept;
  bool isHeadless() const noexcept;
  WindowMode mode() const noexcept;
  int width() const noexcept;
  int height() const noexcept;
  const std::string& title() const noexcept;
  bool shouldClose() const noexcept;

  // Marks the window for closing and queues a CloseRequested event.
  void requestClose() noexcept;

  void setTitle(const std::string& title);

  // Requests a client-area resize.  On headless and PS4 backends this updates
  // width()/height() immediately and queues a Resized event (the PS4 output
  // mode itself is system controlled); desktop native backends forward the
  // request to the OS and deliver Resized on a later pollEvents().
  void resize(int width, int height);

  // Replaces events with all queued backend events followed by events injected
  // through pushEvent() since the previous poll.
  void pollEvents(std::vector<WindowEvent>& events);

  // Injects a synthetic event (primarily for headless tests and scripted input).
  void pushEvent(const WindowEvent& event);

  // HWND on Windows, X11 Window id cast to void* on Linux, and on PS4 a
  // backend-owned const Ps4WindowNativeHandle* (VideoOut handle, flip event
  // queue and user id; see platform/window_ps4.h) when the SDK-backed backend
  // is active.  nullptr for headless and for the PS4 host compile-check
  // fallback without OpenOrbis headers.
  void* nativeHandle() const noexcept;

 private:
  struct Impl;
  std::unique_ptr<Impl> impl_;
  explicit Window(std::unique_ptr<Impl> impl) noexcept;
};

}  // namespace dg::platform
