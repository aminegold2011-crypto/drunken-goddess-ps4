#include "platform/window_backend.h"

#if DG_PLATFORM_WINDOWS

#include <mutex>
#include <string>
#include <utility>
#include <vector>

#include "platform/win32_util.h"

namespace dg::platform::detail {
namespace {

constexpr wchar_t kWindowClassName[] = L"DgPlatformWindowClass";

LONG_PTR pointerToLongPtr(void* pointer) {
  return reinterpret_cast<LONG_PTR>(pointer);
}

int decodeWheelDelta(WPARAM wParam) {
  return static_cast<int>(static_cast<short>(HIWORD(wParam)));
}

int mapMouseButton(UINT message) {
  switch (message) {
    case WM_LBUTTONDOWN:
    case WM_LBUTTONUP:
      return 1;
    case WM_RBUTTONDOWN:
    case WM_RBUTTONUP:
      return 2;
    case WM_MBUTTONDOWN:
    case WM_MBUTTONUP:
      return 3;
    default:
      return 0;
  }
}

}  // namespace

class Win32WindowBackend final : public WindowBackend {
 public:
  Win32WindowBackend() = default;
  ~Win32WindowBackend() override;

  static bool ensureClassRegistered(std::string* error);
  static LRESULT CALLBACK wndProc(HWND hwnd, UINT message, WPARAM wParam,
                                  LPARAM lParam);

  bool create(const WindowDesc& desc, std::string* error);

  bool isValid() const noexcept override;
  bool isHeadless() const noexcept override { return false; }
  int width() const noexcept override { return width_; }
  int height() const noexcept override { return height_; }
  bool shouldClose() const noexcept override { return closeRequested_; }
  void requestClose() noexcept override;
  void setTitle(const std::string& title) override;
  void resize(int width, int height) override;
  void pollEvents(std::vector<WindowEvent>& events) override;
  void* nativeHandle() const noexcept override;

 private:
  LRESULT handleMessage(UINT message, WPARAM wParam, LPARAM lParam,
                        bool& handled);
  void pushEvent(WindowEventType type, int param1 = 0, int param2 = 0);

  HWND hwnd_ = nullptr;
  DWORD style_ = 0;
  int width_ = 0;
  int height_ = 0;
  bool borderless_ = false;
  bool closeRequested_ = false;
  std::vector<WindowEvent> events_;
};

bool Win32WindowBackend::ensureClassRegistered(std::string* error) {
  static std::once_flag once;
  static std::string registrationError;
  std::call_once(once, []() {
    WNDCLASSEXW wc{};
    wc.cbSize = sizeof(wc);
    wc.style = CS_HREDRAW | CS_VREDRAW;
    wc.lpfnWndProc = &Win32WindowBackend::wndProc;
    wc.hInstance = GetModuleHandleW(nullptr);
    wc.hCursor = LoadCursorW(nullptr, IDC_ARROW);
    wc.hbrBackground = reinterpret_cast<HBRUSH>(COLOR_WINDOW + 1);
    wc.lpszClassName = kWindowClassName;
    const ATOM atom = RegisterClassExW(&wc);
    if (atom == 0 && GetLastError() != ERROR_CLASS_ALREADY_EXISTS) {
      registrationError = "RegisterClassExW failed: " + lastWindowsErrorString();
    }
  });
  if (!registrationError.empty()) {
    if (error != nullptr) *error = registrationError;
    return false;
  }
  return true;
}

Win32WindowBackend::~Win32WindowBackend() {
  const HWND hwnd = hwnd_;
  hwnd_ = nullptr;
  if (hwnd != nullptr && IsWindow(hwnd)) {
    DestroyWindow(hwnd);
  }
}

LRESULT CALLBACK Win32WindowBackend::wndProc(HWND hwnd, UINT message,
                                             WPARAM wParam, LPARAM lParam) {
  Win32WindowBackend* self = reinterpret_cast<Win32WindowBackend*>(
      GetWindowLongPtrW(hwnd, GWLP_USERDATA));
  if (message == WM_NCCREATE) {
    const auto* createStruct = reinterpret_cast<const CREATESTRUCTW*>(lParam);
    self = static_cast<Win32WindowBackend*>(createStruct->lpCreateParams);
    SetWindowLongPtrW(hwnd, GWLP_USERDATA, pointerToLongPtr(self));
    if (self != nullptr) self->hwnd_ = hwnd;
  }
  if (self != nullptr) {
    bool handled = false;
    const LRESULT result = self->handleMessage(message, wParam, lParam, handled);
    if (handled) return result;
  }
  return DefWindowProcW(hwnd, message, wParam, lParam);
}

bool Win32WindowBackend::create(const WindowDesc& desc, std::string* error) {
  if (!ensureClassRegistered(error)) return false;

  borderless_ = desc.mode == WindowMode::BorderlessFullscreen;
  int clientWidth = desc.width;
  int clientHeight = desc.height;
  int createX = CW_USEDEFAULT;
  int createY = CW_USEDEFAULT;
  int createWidth = desc.width;
  int createHeight = desc.height;

  DWORD style = 0;
  if (borderless_) {
    clientWidth = GetSystemMetrics(SM_CXSCREEN);
    clientHeight = GetSystemMetrics(SM_CYSCREEN);
    if (clientWidth <= 0) clientWidth = desc.width;
    if (clientHeight <= 0) clientHeight = desc.height;
    createX = 0;
    createY = 0;
    createWidth = clientWidth;
    createHeight = clientHeight;
    style = WS_POPUP;
  } else {
    style = WS_OVERLAPPEDWINDOW;
    if (!desc.resizable) {
      style &= ~(WS_THICKFRAME | WS_MAXIMIZEBOX);
    }
    RECT rect{0, 0, desc.width, desc.height};
    AdjustWindowRectEx(&rect, style, FALSE, 0);
    createWidth = rect.right - rect.left;
    createHeight = rect.bottom - rect.top;
  }
  if (desc.visible) style |= WS_VISIBLE;
  style_ = style;
  width_ = clientWidth;
  height_ = clientHeight;

  const std::wstring wideTitle = utf8ToWide(desc.title);
  const HINSTANCE instance = GetModuleHandleW(nullptr);
  HWND hwnd = CreateWindowExW(0, kWindowClassName, wideTitle.c_str(), style,
                              createX, createY, createWidth, createHeight,
                              nullptr, nullptr, instance, this);
  if (hwnd == nullptr) {
    if (error != nullptr) {
      *error = "CreateWindowExW failed: " + lastWindowsErrorString();
    }
    hwnd_ = nullptr;
    return false;
  }
  if (hwnd_ == nullptr) hwnd_ = hwnd;
  if (desc.visible && !borderless_) {
    // Client area was specified explicitly; WM_SIZE during creation may report
    // the adjusted container size, so refresh the tracked client dimensions.
    RECT client{};
    if (GetClientRect(hwnd_, &client)) {
      width_ = client.right - client.left;
      height_ = client.bottom - client.top;
    }
  }
  return true;
}

bool Win32WindowBackend::isValid() const noexcept {
  return hwnd_ != nullptr && IsWindow(hwnd_) != 0;
}

void Win32WindowBackend::requestClose() noexcept {
  if (hwnd_ != nullptr && PostMessageW(hwnd_, WM_CLOSE, 0, 0)) return;
  if (!closeRequested_) {
    closeRequested_ = true;
    pushEvent(WindowEventType::CloseRequested);
  }
}

void Win32WindowBackend::setTitle(const std::string& title) {
  if (hwnd_ == nullptr) return;
  const std::wstring wideTitle = utf8ToWide(title);
  SetWindowTextW(hwnd_, wideTitle.c_str());
}

void Win32WindowBackend::resize(int width, int height) {
  if (width <= 0 || height <= 0) return;
  if (!isValid()) {
    width_ = width;
    height_ = height;
    return;
  }
  if (borderless_) {
    SetWindowPos(hwnd_, nullptr, 0, 0, width, height,
                 SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE);
  } else {
    RECT rect{0, 0, width, height};
    const DWORD style = style_ & ~WS_VISIBLE;
    AdjustWindowRectEx(&rect, style, FALSE, 0);
    SetWindowPos(hwnd_, nullptr, 0, 0, rect.right - rect.left,
                 rect.bottom - rect.top,
                 SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE);
  }
}

void Win32WindowBackend::pollEvents(std::vector<WindowEvent>& events) {
  if (hwnd_ == nullptr) return;
  MSG msg;
  while (PeekMessageW(&msg, nullptr, 0, 0, PM_REMOVE)) {
    if (msg.message == WM_QUIT) {
      if (!closeRequested_) {
        closeRequested_ = true;
        pushEvent(WindowEventType::CloseRequested);
      }
      continue;
    }
    TranslateMessage(&msg);
    DispatchMessageW(&msg);
  }
  if (!events_.empty()) {
    events.insert(events.end(), events_.begin(), events_.end());
    events_.clear();
  }
}

void* Win32WindowBackend::nativeHandle() const noexcept {
  return reinterpret_cast<void*>(hwnd_);
}

void Win32WindowBackend::pushEvent(WindowEventType type, int param1,
                                   int param2) {
  WindowEvent event;
  event.type = type;
  event.param1 = param1;
  event.param2 = param2;
  events_.push_back(std::move(event));
}

LRESULT Win32WindowBackend::handleMessage(UINT message, WPARAM wParam,
                                         LPARAM lParam, bool& handled) {
  switch (message) {
    case WM_CLOSE:
      if (!closeRequested_) {
        closeRequested_ = true;
        pushEvent(WindowEventType::CloseRequested);
      }
      handled = true;
      return 0;

    case WM_DESTROY:
      closeRequested_ = true;
      handled = true;
      return 0;

    case WM_NCDESTROY:
      hwnd_ = nullptr;
      break;  // let DefWindowProcW finish cleanup

    case WM_SIZE: {
      const int newWidth = static_cast<int>(LOWORD(lParam));
      const int newHeight = static_cast<int>(HIWORD(lParam));
      if (wParam != SIZE_MINIMIZED && newWidth > 0 && newHeight > 0) {
        width_ = newWidth;
        height_ = newHeight;
        pushEvent(WindowEventType::Resized, newWidth, newHeight);
      }
      handled = true;
      return 0;
    }

    case WM_SETFOCUS:
      pushEvent(WindowEventType::FocusGained);
      handled = true;
      return 0;

    case WM_KILLFOCUS:
      pushEvent(WindowEventType::FocusLost);
      handled = true;
      return 0;

    case WM_KEYDOWN:
      pushEvent(WindowEventType::KeyDown, static_cast<int>(wParam),
                ((lParam >> 30) & 1) != 0 ? 1 : 0);
      handled = true;
      return 0;

    case WM_KEYUP:
      pushEvent(WindowEventType::KeyUp, static_cast<int>(wParam), 0);
      handled = true;
      return 0;

    case WM_CHAR: {
      const wchar_t unit = static_cast<wchar_t>(wParam);
      char buffer[4] = {0, 0, 0, 0};
      const int length = WideCharToMultiByte(CP_UTF8, 0, &unit, 1, buffer,
                                             sizeof(buffer), nullptr, nullptr);
      if (length > 0) {
        WindowEvent event;
        event.type = WindowEventType::TextInput;
        event.text.assign(buffer, static_cast<std::size_t>(length));
        events_.push_back(std::move(event));
      }
      handled = true;
      return 0;
    }

    case WM_MOUSEMOVE: {
      const int x = static_cast<int>(static_cast<short>(LOWORD(lParam)));
      const int y = static_cast<int>(static_cast<short>(HIWORD(lParam)));
      pushEvent(WindowEventType::MouseMove, x, y);
      handled = true;
      return 0;
    }

    case WM_LBUTTONDOWN:
    case WM_RBUTTONDOWN:
    case WM_MBUTTONDOWN:
    case WM_LBUTTONUP:
    case WM_RBUTTONUP:
    case WM_MBUTTONUP: {
      const WindowEventType type =
          (message == WM_LBUTTONDOWN || message == WM_RBUTTONDOWN ||
           message == WM_MBUTTONDOWN)
              ? WindowEventType::MouseButtonDown
              : WindowEventType::MouseButtonUp;
      const int x = static_cast<int>(static_cast<short>(LOWORD(lParam)));
      pushEvent(type, mapMouseButton(message), x);
      handled = true;
      return 0;
    }

    case WM_MOUSEWHEEL:
      pushEvent(WindowEventType::MouseWheel, decodeWheelDelta(wParam), 0);
      handled = true;
      return 0;

    default:
      break;
  }
  return 0;
}

std::unique_ptr<WindowBackend> createNativeWindowBackend(const WindowDesc& desc,
                                                         std::string* error) {
  auto backend = std::make_unique<Win32WindowBackend>();
  if (!backend->create(desc, error)) return nullptr;
  return std::unique_ptr<WindowBackend>(std::move(backend));
}

}  // namespace dg::platform::detail

#endif  // DG_PLATFORM_WINDOWS
