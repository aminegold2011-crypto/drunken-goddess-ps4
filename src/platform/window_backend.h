// Internal window backend interface used by window.cpp and the per-target
// native window implementations.
#pragma once

#include <memory>
#include <string>
#include <vector>

#include "platform/window.h"

namespace dg::platform::detail {

class WindowBackend {
 public:
  virtual ~WindowBackend() = default;

  virtual bool isValid() const noexcept = 0;
  virtual bool isHeadless() const noexcept = 0;
  virtual int width() const noexcept = 0;
  virtual int height() const noexcept = 0;
  virtual bool shouldClose() const noexcept = 0;
  virtual void requestClose() noexcept = 0;
  virtual void setTitle(const std::string& title) = 0;
  virtual void resize(int width, int height) = 0;
  virtual void pollEvents(std::vector<WindowEvent>& events) = 0;
  virtual void* nativeHandle() const noexcept = 0;
};

// Implemented in window_win32.cpp / window_linux.cpp / window_ps4.cpp.
// Returns nullptr and fills *error if a native window could not be created.
std::unique_ptr<WindowBackend> createNativeWindowBackend(const WindowDesc& desc,
                                                         std::string* error);

}  // namespace dg::platform::detail
