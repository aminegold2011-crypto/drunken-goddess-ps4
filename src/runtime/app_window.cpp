#include "runtime/app_window.h"

namespace dg::app {

AppWindow::~AppWindow() { close(); }

bool AppWindow::open(const std::string& title, int width, int height,
                     std::string* error) {
  close();
  state_ = AppWindowState{};
  state_.requested = true;
  dg::platform::WindowDesc desc;
  desc.title = title;
  desc.width = width > 0 ? width : 320;
  desc.height = height > 0 ? height : 180;
  desc.mode = dg::platform::WindowMode::Windowed;
  desc.resizable = true;
  desc.visible = true;
  std::string create_error;
  std::unique_ptr<dg::platform::Window> window =
      dg::platform::Window::create(desc, &create_error);
  if (window == nullptr) {
    state_.error = create_error.empty() ? "failed to create native window"
                                        : create_error;
    if (error != nullptr) {
      *error = state_.error;
    }
    return false;
  }
  window_ = std::move(window);
  state_.active = true;
  state_.width = desc.width;
  state_.height = desc.height;
  return true;
}

bool AppWindow::poll() {
  if (window_ == nullptr) {
    return false;
  }
  std::vector<dg::platform::WindowEvent> events;
  window_->pollEvents(events);
  state_.events_polled += events.size();
  for (const dg::platform::WindowEvent& event : events) {
    switch (event.type) {
      case dg::platform::WindowEventType::CloseRequested:
        ++state_.close_events;
        state_.close_requested = true;
        break;
      case dg::platform::WindowEventType::Resized:
        if (event.param1 > 0 && event.param2 > 0) {
          state_.width = event.param1;
          state_.height = event.param2;
          ++state_.resizes;
        }
        break;
      case dg::platform::WindowEventType::KeyDown:
      case dg::platform::WindowEventType::KeyUp:
        ++state_.key_events;
        break;
      default:
        break;
    }
  }
  if (window_->shouldClose()) {
    if (!state_.close_requested) {
      ++state_.close_events;
    }
    state_.close_requested = true;
  }
  return !state_.close_requested;
}

void AppWindow::setTitle(const std::string& title) {
  if (window_ != nullptr) {
    window_->setTitle(title);
  }
}

void AppWindow::requestClose() {
  if (window_ != nullptr) {
    window_->requestClose();
  }
  state_.close_requested = true;
}

void AppWindow::close() {
  window_.reset();
  state_.active = false;
}

}  // namespace dg::app
