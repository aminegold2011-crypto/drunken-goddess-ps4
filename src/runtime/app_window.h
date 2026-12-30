// r11 runtime shell - optional native presenter window seam.
//
// Headless mode never creates an OS window. With --windowed the shell asks
// dg_platform for a native Window and pumps its events once per tick; close
// events request a clean quit and resize events resize the renderer.
#pragma once

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "platform/window.h"

namespace dg::app {

struct AppWindowState {
  bool requested = false;
  bool active = false;
  bool close_requested = false;
  int width = 0;
  int height = 0;
  std::uint64_t events_polled = 0;
  std::uint64_t resizes = 0;
  std::uint64_t close_events = 0;
  std::uint64_t key_events = 0;
  std::string error;
};

class AppWindow {
 public:
  AppWindow() = default;
  ~AppWindow();

  AppWindow(const AppWindow&) = delete;
  AppWindow& operator=(const AppWindow&) = delete;

  // Creates the native window. Returns false and fills `error` on failure.
  bool open(const std::string& title, int width, int height, std::string* error);

  // Polls native events. Returns false once a close has been requested.
  bool poll();

  bool isOpen() const { return window_ != nullptr; }
  int width() const { return state_.width; }
  int height() const { return state_.height; }
  void setTitle(const std::string& title);
  void requestClose();
  void close();

  const AppWindowState& state() const { return state_; }

 private:
  std::unique_ptr<dg::platform::Window> window_;
  AppWindowState state_;
};

}  // namespace dg::app
