// Host tests for the PS4 window backend state machine in the
// DG_PLATFORM_PS4_SDK=0 compile-check build (task p27).
//
// Compiles the real src/platform/window.cpp + window_ps4.cpp with
// DG_PLATFORM_PS4=1 (and no OpenOrbis headers) to verify Windowed and
// BorderlessFullscreen creation, title/size/close/resize semantics, event
// queueing and the null nativeHandle() contract of the fallback build.  The
// SDK-backed VideoOut/UserService path is exercised by the PS4 cross-build.
#include <cstdio>
#include <memory>
#include <string>
#include <utility>
#include <vector>

#include "platform/platform_config.h"
#include "platform/window.h"
#include "platform/window_ps4.h"

#if !DG_PLATFORM_PS4
#  error "test_ps4_window_fallback.cpp must be compiled with DG_PLATFORM_PS4=1"
#endif

namespace {

using dg::platform::Window;
using dg::platform::WindowDesc;
using dg::platform::WindowEvent;
using dg::platform::WindowEventType;
using dg::platform::WindowMode;

int g_checks = 0;
int g_failures = 0;

void report_failure(const char* file, int line, const std::string& what) {
  ++g_failures;
  std::fprintf(stderr, "FAIL %s:%d: %s\n", file, line, what.c_str());
}

#define CHECK(cond)                                                       \
  do {                                                                    \
    ++g_checks;                                                           \
    if (!(cond)) {                                                        \
      report_failure(__FILE__, __LINE__, #cond);                          \
    }                                                                     \
  } while (false)

void test_windowed_fallback_state_machine() {
  WindowDesc desc;
  desc.title = "Drunken Goddess Reflux";
  desc.width = 1280;
  desc.height = 720;
  desc.mode = WindowMode::Windowed;

  std::string error = "stale";
  std::unique_ptr<Window> window = Window::create(desc, &error);
  CHECK(window != nullptr);
  if (!window) return;
  CHECK(error.empty());
  CHECK(window->isValid());
  CHECK(!window->isHeadless());
  CHECK(window->mode() == WindowMode::Windowed);
  CHECK(window->width() == 1280);
  CHECK(window->height() == 720);
  CHECK(window->title() == "Drunken Goddess Reflux");
  CHECK(!window->shouldClose());
  // Host compile-check fallback has no VideoOut/OpenOrbis backing.
  CHECK(window->nativeHandle() == nullptr);

  std::vector<WindowEvent> events;
  window->pollEvents(events);
  CHECK(events.empty());

  // setTitle is accepted and reflected by Window::title().
  window->setTitle("DGR");
  CHECK(window->title() == "DGR");

  // resize updates the stored size and queues one Resized event; non-positive
  // sizes are ignored.
  window->resize(800, 600);
  CHECK(window->width() == 800);
  CHECK(window->height() == 600);
  window->resize(0, 100);
  window->resize(-5, 100);
  CHECK(window->width() == 800);
  CHECK(window->height() == 600);
  window->pollEvents(events);
  CHECK(events.size() == 1);
  if (events.size() == 1) {
    CHECK(events[0].type == WindowEventType::Resized);
    CHECK(events[0].param1 == 800);
    CHECK(events[0].param2 == 600);
  }
  window->pollEvents(events);
  CHECK(events.empty());

  // requestClose transitions once and queued CloseRequested is delivered once.
  window->requestClose();
  CHECK(window->shouldClose());
  window->requestClose();
  window->pollEvents(events);
  CHECK(events.size() == 1);
  if (events.size() == 1) {
    CHECK(events[0].type == WindowEventType::CloseRequested);
  }
  // Synthetic pushEvent is appended after backend events.
  WindowEvent synthetic;
  synthetic.type = WindowEventType::FocusGained;
  window->pushEvent(synthetic);
  window->requestClose();
  window->pollEvents(events);
  CHECK(events.size() == 1);
  if (events.size() == 1) {
    CHECK(events[0].type == WindowEventType::FocusGained);
  }
}

void test_borderless_and_headless_modes() {
  WindowDesc desc;
  desc.title = "Borderless";
  desc.width = 1920;
  desc.height = 1080;
  desc.mode = WindowMode::BorderlessFullscreen;
  std::unique_ptr<Window> borderless = Window::create(desc, nullptr);
  CHECK(borderless != nullptr);
  if (borderless) {
    CHECK(borderless->isValid());
    CHECK(!borderless->isHeadless());
    CHECK(borderless->mode() == WindowMode::BorderlessFullscreen);
    CHECK(borderless->width() == 1920);
    CHECK(borderless->height() == 1080);
    CHECK(borderless->nativeHandle() == nullptr);
  }

  // Headless mode remains available on PS4 (shared HeadlessWindowBackend).
  desc.mode = WindowMode::Headless;
  std::unique_ptr<Window> headless = Window::create(desc, nullptr);
  CHECK(headless != nullptr);
  if (headless) {
    CHECK(headless->isValid());
    CHECK(headless->isHeadless());
    CHECK(headless->mode() == WindowMode::Headless);
    CHECK(headless->nativeHandle() == nullptr);
  }

  WindowDesc invalid;
  invalid.width = 0;
  invalid.height = 720;
  invalid.mode = WindowMode::Windowed;
  std::string error;
  CHECK(Window::create(invalid, &error) == nullptr);
  CHECK(!error.empty());
}

void test_native_handle_struct_contract() {
  dg::platform::Ps4WindowNativeHandle handle;
  CHECK(handle.video_out_handle == -1);
  CHECK(handle.video_out_user_id == 0xFF);
  CHECK(handle.video_out_bus_id == 0);
  CHECK(handle.flip_queue == 0);
  CHECK(handle.active_user_id == -1);
  CHECK(!handle.sdk_backed);
}

}  // namespace

int main() {
  test_windowed_fallback_state_machine();
  test_borderless_and_headless_modes();
  test_native_handle_struct_contract();
  std::printf("dg_ps4_window_fallback_tests: checks=%d failures=%d\n", g_checks,
              g_failures);
  return g_failures == 0 ? 0 : 1;
}
