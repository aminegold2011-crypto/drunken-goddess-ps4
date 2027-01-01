#include "platform/window_backend.h"

#if DG_PLATFORM_LINUX

#include <cstdint>
#include <string>
#include <utility>
#include <vector>

#if DG_PLATFORM_HAVE_X11

#include <X11/Xlib.h>
#include <X11/Xutil.h>

namespace dg::platform::detail {
namespace {

class X11WindowBackend final : public WindowBackend {
 public:
  ~X11WindowBackend() override {
    if (display_ != nullptr) {
      if (window_ != 0) XDestroyWindow(display_, window_);
      XCloseDisplay(display_);
      display_ = nullptr;
      window_ = 0;
    }
  }

  bool create(const WindowDesc& desc, std::string* error) {
    display_ = XOpenDisplay(nullptr);
    if (display_ == nullptr) {
      if (error != nullptr) {
        *error =
            "XOpenDisplay failed: no X11 display available "
            "(set DISPLAY or use WindowMode::Headless)";
      }
      return false;
    }

    const int screen = DefaultScreen(display_);
    int width = desc.width;
    int height = desc.height;
    if (desc.mode == WindowMode::BorderlessFullscreen) {
      width = DisplayWidth(display_, screen);
      height = DisplayHeight(display_, screen);
      if (width <= 0) width = desc.width;
      if (height <= 0) height = desc.height;
    }

    const ::Window root = RootWindow(display_, screen);
    XSetWindowAttributes attributes{};
    attributes.event_mask = StructureNotifyMask | FocusChangeMask |
                            KeyPressMask | KeyReleaseMask |
                            ButtonPressMask | ButtonReleaseMask |
                            PointerMotionMask;
    attributes.background_pixel = BlackPixel(display_, screen);
    attributes.border_pixel = 0;
    const unsigned long mask = CWEventMask | CWBackPixel | CWBorderPixel;

    window_ = XCreateWindow(
        display_, root, 0, 0, static_cast<unsigned int>(width),
        static_cast<unsigned int>(height), 0, CopyFromParent, InputOutput,
        CopyFromParent, mask, &attributes);
    if (window_ == 0) {
      XCloseDisplay(display_);
      display_ = nullptr;
      if (error != nullptr) *error = "XCreateWindow failed";
      return false;
    }

    XStoreName(display_, window_, desc.title.c_str());
    wmDelete_ = XInternAtom(display_, "WM_DELETE_WINDOW", False);
    if (wmDelete_ != None) {
      XSetWMProtocols(display_, window_, &wmDelete_, 1);
    }

    if (!desc.resizable && desc.mode != WindowMode::BorderlessFullscreen) {
      XSizeHints* hints = XAllocSizeHints();
      if (hints != nullptr) {
        hints->flags = PMinSize | PMaxSize;
        hints->min_width = hints->max_width = width;
        hints->min_height = hints->max_height = height;
        XSetWMNormalHints(display_, window_, hints);
        XFree(hints);
      }
    }

    width_ = width;
    height_ = height;
    if (desc.visible) XMapWindow(display_, window_);
    XFlush(display_);
    return true;
  }

  bool isValid() const noexcept override {
    return display_ != nullptr && window_ != 0;
  }
  bool isHeadless() const noexcept override { return false; }
  int width() const noexcept override { return width_; }
  int height() const noexcept override { return height_; }
  bool shouldClose() const noexcept override { return closeRequested_; }

  void requestClose() noexcept override {
    if (closeRequested_) return;
    closeRequested_ = true;
    pushEvent(WindowEventType::CloseRequested);
  }

  void setTitle(const std::string& title) override {
    if (display_ == nullptr || window_ == 0) return;
    XStoreName(display_, window_, title.c_str());
    XFlush(display_);
  }

  void resize(int width, int height) override {
    if (width <= 0 || height <= 0) return;
    if (display_ == nullptr || window_ == 0) {
      width_ = width;
      height_ = height;
      return;
    }
    XResizeWindow(display_, window_, static_cast<unsigned int>(width),
                  static_cast<unsigned int>(height));
    XFlush(display_);
  }

  void pollEvents(std::vector<WindowEvent>& events) override {
    if (display_ == nullptr) return;
    while (XPending(display_) > 0) {
      XEvent event;
      XNextEvent(display_, &event);
      switch (event.type) {
        case ClientMessage:
          if (wmDelete_ != None &&
              static_cast<Atom>(event.xclient.data.l[0]) == wmDelete_) {
            if (!closeRequested_) {
              closeRequested_ = true;
              pushEvent(WindowEventType::CloseRequested);
            }
          }
          break;

        case DestroyNotify:
          closeRequested_ = true;
          window_ = 0;
          break;

        case ConfigureNotify:
          if (event.xconfigure.width != width_ ||
              event.xconfigure.height != height_) {
            width_ = event.xconfigure.width;
            height_ = event.xconfigure.height;
            pushEvent(WindowEventType::Resized, width_, height_);
          }
          break;

        case FocusIn:
          pushEvent(WindowEventType::FocusGained);
          break;

        case FocusOut:
          pushEvent(WindowEventType::FocusLost);
          break;

        case KeyPress: {
          const KeySym symbol = XLookupKeysym(&event.xkey, 0);
          pushEvent(WindowEventType::KeyDown, static_cast<int>(symbol));
          char buffer[16];
          KeySym ignored = 0;
          const int length =
              XLookupString(&event.xkey, buffer, sizeof(buffer) - 1, &ignored,
                            nullptr);
          if (length > 0) {
            WindowEvent textEvent;
            textEvent.type = WindowEventType::TextInput;
            textEvent.text.assign(buffer, static_cast<std::size_t>(length));
            events_.push_back(std::move(textEvent));
          }
          break;
        }

        case KeyRelease: {
          const KeySym symbol = XLookupKeysym(&event.xkey, 0);
          pushEvent(WindowEventType::KeyUp, static_cast<int>(symbol));
          break;
        }

        case MotionNotify:
          pushEvent(WindowEventType::MouseMove, event.xmotion.x,
                    event.xmotion.y);
          break;

        case ButtonPress: {
          const unsigned int button = event.xbutton.button;
          if (button == 4 || button == 5) {
            pushEvent(WindowEventType::MouseWheel,
                      button == 4 ? 120 : -120, 0);
          } else {
            pushEvent(WindowEventType::MouseButtonDown,
                      mapButton(button), event.xbutton.x);
          }
          break;
        }

        case ButtonRelease: {
          const unsigned int button = event.xbutton.button;
          if (button != 4 && button != 5) {
            pushEvent(WindowEventType::MouseButtonUp,
                      mapButton(button), event.xbutton.x);
          }
          break;
        }

        default:
          break;
      }
    }
    if (!events_.empty()) {
      events.insert(events.end(), events_.begin(), events_.end());
      events_.clear();
    }
  }

  void* nativeHandle() const noexcept override {
    return reinterpret_cast<void*>(static_cast<std::uintptr_t>(window_));
  }

 private:
  static int mapButton(unsigned int button) {
    // Normalise X11 buttons to the dg::platform convention: 1=left, 2=right,
    // 3=middle, 4+ = extra buttons.
    if (button == 1) return 1;
    if (button == 3) return 2;
    if (button == 2) return 3;
    return static_cast<int>(button);
  }

  void pushEvent(WindowEventType type, int param1 = 0, int param2 = 0) {
    WindowEvent event;
    event.type = type;
    event.param1 = param1;
    event.param2 = param2;
    events_.push_back(std::move(event));
  }

  Display* display_ = nullptr;
  ::Window window_ = 0;
  Atom wmDelete_ = None;
  int width_ = 0;
  int height_ = 0;
  bool closeRequested_ = false;
  std::vector<WindowEvent> events_;
};

}  // namespace

std::unique_ptr<WindowBackend> createNativeWindowBackend(const WindowDesc& desc,
                                                         std::string* error) {
  auto backend = std::make_unique<X11WindowBackend>();
  if (!backend->create(desc, error)) return nullptr;
  return std::unique_ptr<WindowBackend>(std::move(backend));
}

}  // namespace dg::platform::detail

#else  // !DG_PLATFORM_HAVE_X11

namespace dg::platform::detail {

std::unique_ptr<WindowBackend> createNativeWindowBackend(
    const WindowDesc& /*desc*/, std::string* error) {
  if (error != nullptr) {
    *error =
        "Linux native window backend was built without X11 support "
        "(install libx11-dev or use WindowMode::Headless)";
  }
  return nullptr;
}

}  // namespace dg::platform::detail

#endif  // DG_PLATFORM_HAVE_X11

#endif  // DG_PLATFORM_LINUX
