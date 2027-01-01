#include <cstdio>
#include <memory>
#include <string>
#include <utility>
#include <vector>

#include "platform/window.h"
#include "platform/platform.h"
#include "test_harness.h"

using namespace dg::platform;

namespace {

void testHeadlessWindow() {
  WindowDesc desc;
  desc.title = "Dg Headless Test";
  desc.width = 640;
  desc.height = 480;
  desc.mode = WindowMode::Headless;

  std::string error = "stale";
  std::unique_ptr<Window> window = Window::create(desc, &error);
  DG_EXPECT(window != nullptr);
  DG_EXPECT(error.empty());
  if (!window) return;

  DG_EXPECT(window->isValid());
  DG_EXPECT(window->isHeadless());
  DG_EXPECT(window->mode() == WindowMode::Headless);
  DG_EXPECT_EQ(window->width(), 640);
  DG_EXPECT_EQ(window->height(), 480);
  DG_EXPECT_EQ(window->title(), std::string("Dg Headless Test"));
  DG_EXPECT_EQ(window->nativeHandle(), static_cast<void*>(nullptr));
  DG_EXPECT(!window->shouldClose());

  std::vector<WindowEvent> events;
  window->pollEvents(events);
  DG_EXPECT(events.empty());

  // Synthetic event injection is delivered exactly once per poll.
  WindowEvent key;
  key.type = WindowEventType::KeyDown;
  key.param1 = 65;
  key.param2 = 1;
  window->pushEvent(key);
  window->pollEvents(events);
  DG_EXPECT_EQ(events.size(), static_cast<std::size_t>(1));
  if (events.size() == 1) {
    DG_EXPECT(events[0].type == WindowEventType::KeyDown);
    DG_EXPECT_EQ(events[0].param1, 65);
    DG_EXPECT_EQ(events[0].param2, 1);
  }
  window->pollEvents(events);
  DG_EXPECT(events.empty());

  // resize updates dimensions and queues Resized; invalid sizes are ignored.
  window->resize(800, 600);
  DG_EXPECT_EQ(window->width(), 800);
  DG_EXPECT_EQ(window->height(), 600);
  window->pollEvents(events);
  DG_EXPECT_EQ(events.size(), static_cast<std::size_t>(1));
  if (events.size() == 1) {
    DG_EXPECT(events[0].type == WindowEventType::Resized);
    DG_EXPECT_EQ(events[0].param1, 800);
    DG_EXPECT_EQ(events[0].param2, 600);
  }
  window->resize(0, 100);
  window->resize(100, -1);
  DG_EXPECT_EQ(window->width(), 800);
  DG_EXPECT_EQ(window->height(), 600);
  window->pollEvents(events);
  DG_EXPECT(events.empty());

  window->setTitle("Renamed");
  DG_EXPECT_EQ(window->title(), std::string("Renamed"));

  // requestClose sets the flag and queues a single CloseRequested event.
  window->requestClose();
  DG_EXPECT(window->shouldClose());
  window->requestClose();
  window->pollEvents(events);
  DG_EXPECT_EQ(events.size(), static_cast<std::size_t>(1));
  if (events.size() == 1) {
    DG_EXPECT(events[0].type == WindowEventType::CloseRequested);
  }
  window->pollEvents(events);
  DG_EXPECT(events.empty());

  // Move semantics.
  Window moved(std::move(*window));
  DG_EXPECT(!window->isValid());
  DG_EXPECT(moved.isValid());
  DG_EXPECT(moved.isHeadless());
  DG_EXPECT_EQ(moved.width(), 800);
  DG_EXPECT(moved.shouldClose());
  moved.setTitle("Moved");
  DG_EXPECT_EQ(moved.title(), std::string("Moved"));
  Window assigned;
  assigned = std::move(moved);
  DG_EXPECT(!moved.isValid());
  DG_EXPECT(assigned.isValid());
  DG_EXPECT_EQ(assigned.width(), 800);

  // Empty/moved-from window methods are safe no-ops.
  Window empty;
  DG_EXPECT(!empty.isValid());
  DG_EXPECT(empty.isHeadless());
  DG_EXPECT_EQ(empty.width(), 0);
  DG_EXPECT_EQ(empty.height(), 0);
  DG_EXPECT(!empty.shouldClose());
  DG_EXPECT_EQ(empty.nativeHandle(), static_cast<void*>(nullptr));
  empty.requestClose();
  empty.resize(10, 10);
  empty.setTitle("Nope");
  empty.pushEvent(key);
  empty.pollEvents(events);
  DG_EXPECT(events.empty());
  DG_EXPECT(!empty.shouldClose());
}

void testInvalidDescriptors() {
  WindowDesc desc;
  desc.width = 0;
  desc.height = 100;
  std::string error;
  auto bad = Window::create(desc, &error);
  DG_EXPECT(bad == nullptr);
  DG_EXPECT(!error.empty());

  desc.width = 100;
  desc.height = -5;
  error.clear();
  bad = Window::create(desc, &error);
  DG_EXPECT(bad == nullptr);
  DG_EXPECT(!error.empty());
}

void testOptionalNativeWindow() {
  // Native window creation is environment dependent (no X display on CI, or a
  // non-interactive Windows session).  If the platform refuses, the error must
  // be clear; if it succeeds, the basic contract must hold.
  WindowDesc desc;
  desc.title = "Dg Native Test";
  desc.width = 320;
  desc.height = 240;
  desc.mode = WindowMode::Windowed;
  desc.visible = true;

  std::string error;
  std::unique_ptr<Window> window = Window::create(desc, &error);
  if (!window) {
    DG_EXPECT(!error.empty());
    std::printf("  note: native window unavailable in this environment (%s)\n",
                error.c_str());
    return;
  }
  DG_EXPECT(window->isValid());
  DG_EXPECT(!window->isHeadless());
  DG_EXPECT(window->mode() == WindowMode::Windowed);
  DG_EXPECT_EQ(window->nativeHandle() != nullptr, true);
  DG_EXPECT(window->width() > 0);
  DG_EXPECT(window->height() > 0);

  window->setTitle("Dg Native Test Renamed");
  DG_EXPECT_EQ(window->title(), std::string("Dg Native Test Renamed"));
  window->resize(400, 300);
  sleepForMs(20);

  std::vector<WindowEvent> events;
  window->pollEvents(events);  // Should not crash; may include Resized.

  window->requestClose();
  bool sawClose = false;
  for (int attempt = 0; attempt < 100 && !window->shouldClose(); ++attempt) {
    sleepForMs(5);
    window->pollEvents(events);
    for (const WindowEvent& event : events) {
      if (event.type == WindowEventType::CloseRequested) sawClose = true;
    }
  }
  window->pollEvents(events);
  for (const WindowEvent& event : events) {
    if (event.type == WindowEventType::CloseRequested) sawClose = true;
  }
  DG_EXPECT(window->shouldClose());
  DG_EXPECT(sawClose);
}

}  // namespace

int main() {
  testHeadlessWindow();
  testInvalidDescriptors();
  testOptionalNativeWindow();
  return dg::test::finish("dg_test_window");
}
