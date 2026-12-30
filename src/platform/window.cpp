#include "platform/window.h"

#include <utility>

#include "platform/window_backend.h"

namespace dg::platform {
namespace {

using detail::WindowBackend;

class HeadlessWindowBackend final : public WindowBackend {
 public:
  explicit HeadlessWindowBackend(const WindowDesc& desc)
      : width_(desc.width), height_(desc.height) {}

  bool isValid() const noexcept override { return true; }
  bool isHeadless() const noexcept override { return true; }
  int width() const noexcept override { return width_; }
  int height() const noexcept override { return height_; }
  bool shouldClose() const noexcept override { return shouldClose_; }

  void requestClose() noexcept override {
    if (shouldClose_) return;
    shouldClose_ = true;
    WindowEvent event;
    event.type = WindowEventType::CloseRequested;
    events_.push_back(event);
  }

  void setTitle(const std::string&) override {}

  void resize(int width, int height) override {
    if (width <= 0 || height <= 0) return;
    width_ = width;
    height_ = height;
    WindowEvent event;
    event.type = WindowEventType::Resized;
    event.param1 = width;
    event.param2 = height;
    events_.push_back(event);
  }

  void pollEvents(std::vector<WindowEvent>& events) override {
    events.insert(events.end(), events_.begin(), events_.end());
    events_.clear();
  }

  void* nativeHandle() const noexcept override { return nullptr; }

 private:
  int width_ = 0;
  int height_ = 0;
  bool shouldClose_ = false;
  std::vector<WindowEvent> events_;
};

}  // namespace

struct Window::Impl {
  WindowDesc desc;
  std::string title;
  std::unique_ptr<WindowBackend> backend;
  std::vector<WindowEvent> injected;
};

Window::Window() noexcept = default;
Window::~Window() = default;
Window::Window(std::unique_ptr<Impl> impl) noexcept : impl_(std::move(impl)) {}
Window::Window(Window&& other) noexcept = default;
Window& Window::operator=(Window&& other) noexcept = default;

std::unique_ptr<Window> Window::create(const WindowDesc& desc,
                                       std::string* error) {
  if (error != nullptr) error->clear();
  if (desc.width <= 0 || desc.height <= 0) {
    if (error != nullptr) {
      *error = "Window::create: width and height must be positive";
    }
    return nullptr;
  }

  auto impl = std::make_unique<Impl>();
  impl->desc = desc;
  impl->title = desc.title;

  if (desc.mode == WindowMode::Headless) {
    impl->backend = std::make_unique<HeadlessWindowBackend>(desc);
  } else {
    std::string backendError;
    impl->backend = detail::createNativeWindowBackend(desc, &backendError);
    if (!impl->backend || !impl->backend->isValid()) {
      if (error != nullptr) {
        *error = backendError.empty() ? "Window::create: native window creation failed"
                                      : backendError;
      }
      return nullptr;
    }
  }

  return std::unique_ptr<Window>(new Window(std::move(impl)));
}

bool Window::isValid() const noexcept {
  return impl_ != nullptr && impl_->backend != nullptr &&
         impl_->backend->isValid();
}

bool Window::isHeadless() const noexcept {
  return impl_ == nullptr || impl_->backend == nullptr ||
         impl_->backend->isHeadless();
}

WindowMode Window::mode() const noexcept {
  if (impl_ == nullptr) return WindowMode::Headless;
  return impl_->desc.mode;
}

int Window::width() const noexcept {
  if (impl_ == nullptr || impl_->backend == nullptr) return 0;
  return impl_->backend->width();
}

int Window::height() const noexcept {
  if (impl_ == nullptr || impl_->backend == nullptr) return 0;
  return impl_->backend->height();
}

const std::string& Window::title() const noexcept {
  static const std::string kEmpty;
  if (impl_ == nullptr) return kEmpty;
  return impl_->title;
}

bool Window::shouldClose() const noexcept {
  if (impl_ == nullptr || impl_->backend == nullptr) return false;
  return impl_->backend->shouldClose();
}

void Window::requestClose() noexcept {
  if (impl_ == nullptr || impl_->backend == nullptr) return;
  impl_->backend->requestClose();
}

void Window::setTitle(const std::string& title) {
  if (impl_ == nullptr) return;
  impl_->title = title;
  if (impl_->backend != nullptr) impl_->backend->setTitle(title);
}

void Window::resize(int width, int height) {
  if (width <= 0 || height <= 0) return;
  if (impl_ == nullptr || impl_->backend == nullptr) return;
  impl_->backend->resize(width, height);
}

void Window::pollEvents(std::vector<WindowEvent>& events) {
  events.clear();
  if (impl_ == nullptr) return;
  if (impl_->backend != nullptr) impl_->backend->pollEvents(events);
  if (!impl_->injected.empty()) {
    events.insert(events.end(), impl_->injected.begin(), impl_->injected.end());
    impl_->injected.clear();
  }
}

void Window::pushEvent(const WindowEvent& event) {
  if (impl_ == nullptr) return;
  impl_->injected.push_back(event);
}

void* Window::nativeHandle() const noexcept {
  if (impl_ == nullptr || impl_->backend == nullptr) return nullptr;
  return impl_->backend->nativeHandle();
}

}  // namespace dg::platform
