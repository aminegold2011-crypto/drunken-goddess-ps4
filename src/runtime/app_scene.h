// r11 runtime shell - scene renderer + app gameplay/pause/settings states.
//
// AppScene owns the d04 renderer presentation helpers for the host shell:
//   * a dg::ui::D04RenderSink (alpha-blended pixel-space quads)
//   * a dg::ui::TextRenderer backed by real TrueType/OpenType faces loaded
//     from the host font stack (discover_system_fonts / DG_UI_FONT_*); there
//     is no substitute bitmap font, so initialization fails explicitly when
//     no real face can be loaded
//   * solid-rect + text helpers and a state-colored card used for boot states
//     (via the state-machine render observer) and app states (owned render()).
//
// The gameplay / pause / settings states below are deliberately small clean
// room states that exercise the state stack, input -> event translation and
// scene rendering through the same service seams later gameplay tasks plug
// into.
#pragma once

#include <cstdint>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

#include "core/state_machine.h"
#include "render/renderer.h"
#include "ui/d04_render_sink.h"
#include "ui/font_stack.h"
#include "ui/text_renderer.h"

namespace dg::app {

struct SceneFrameStats {
  bool rendered = false;
  bool ok = true;
  std::uint64_t draw_calls = 0;   // draw-call delta during this frame
  std::uint64_t triangles = 0;    // triangle delta during this frame
  std::uint64_t rect_draws = 0;   // solid rects issued
  std::uint64_t text_quads = 0;   // glyph quads emitted by TextRenderer
  std::uint64_t text_draws = 0;   // TextRenderer::draw calls
  std::string error;
};

class AppScene {
 public:
  AppScene(dg::render::Renderer& renderer, std::uint32_t width,
           std::uint32_t height,
           const std::vector<std::string>& font_specs = {});
  ~AppScene();

  AppScene(const AppScene&) = delete;
  AppScene& operator=(const AppScene&) = delete;

  bool ready() const { return ready_; }
  const std::string& lastError() const { return last_error_; }
  std::uint32_t width() const { return width_; }
  std::uint32_t height() const { return height_; }
  bool inFrame() const { return in_frame_; }
  std::uint64_t framesRendered() const { return frames_rendered_; }

  bool beginFrame(dg::render::Color clear_color);
  bool endFrame();
  // Resizes the underlying renderer framebuffer and updates the card layout
  // dimensions. Only allowed between frames.
  bool resize(std::uint32_t width, std::uint32_t height,
              std::string* error = nullptr);
  // Releases renderer resources owned by the UI text renderer + sink. Must be
  // called while the renderer is still initialized.
  void shutdown();

  void drawRect(float x, float y, float w, float h, dg::render::Color color);
  void drawText(const std::string& text, float x, float y, float w, float h,
                dg::render::Color color, float pixel_size,
                dg::ui::TextStyle::HAlign halign =
                    dg::ui::TextStyle::HAlign::Left,
                dg::ui::TextStyle::VAlign valign =
                    dg::ui::TextStyle::VAlign::Top,
                bool wrap = false);

  // Deterministic full-frame state card: accent header bar, translucent dark
  // panel, centered title, body line(s) and footer label. `progress` in
  // [0,1] draws a progress bar; negative disables it.
  void drawStateCard(const std::string& state_label, const std::string& title,
                     const std::string& line1, const std::string& line2,
                     dg::render::Color accent, float progress = -1.0f);

  // Minimal dark boot screen (Language Select / Legal Notice parity): only a
  // thin accent rule, centered text rows and a small footer label over the
  // already-cleared near-black frame (observed original mean luma ~6.5-8.2).
  void drawTextScreen(const std::string& state_label, const std::string& title,
                      const std::string& line1, const std::string& line2,
                      dg::render::Color accent);

  // Alliance Arts splash card (observed original p49/a34): white background
  // cleared by beginFrame, cyan wordmark centered, Skip label bottom-right.
  void drawSplashCard(bool show_skip);

  SceneFrameStats lastFrameStats() const { return last_frame_; }

 private:
  dg::render::Renderer& renderer_;
  std::uint32_t width_ = 0;
  std::uint32_t height_ = 0;
  std::unique_ptr<dg::ui::D04RenderSink> sink_;
  dg::ui::TextRenderer text_;
  dg::ui::FontStack fonts_;
  bool ready_ = false;
  bool in_frame_ = false;
  bool shutdown_done_ = false;
  std::uint64_t frames_rendered_ = 0;
  std::uint64_t begin_draw_calls_ = 0;
  std::uint64_t begin_triangles_ = 0;
  std::uint64_t cur_rect_draws_ = 0;
  std::uint64_t cur_text_quads_ = 0;
  std::uint64_t cur_text_draws_ = 0;
  SceneFrameStats last_frame_;
  std::string last_error_;
};

// Shared deterministic app-level state observed by the app states + trace.
struct AppSharedState {
  AppScene* scene = nullptr;
  std::uint64_t score = 0;
  std::uint64_t confirms = 0;
  std::uint64_t cancels = 0;
  std::uint64_t gameplay_ticks = 0;
  std::uint64_t pause_opens = 0;
  std::uint64_t settings_opens = 0;
  std::uint64_t title_actions = 0;
  std::string last_title_action = "none";
  bool entered_gameplay = false;
  bool opened_pause = false;
  bool opened_settings = false;
  std::string last_ui_event = "-";
};

// App state factories. Each state draws itself through AppSharedState::scene.
std::unique_ptr<dg::core::State> make_gameplay_state(
    std::shared_ptr<AppSharedState> shared);
std::unique_ptr<dg::core::State> make_pause_state(
    std::shared_ptr<AppSharedState> shared);
std::unique_ptr<dg::core::State> make_settings_overlay_state(
    std::shared_ptr<AppSharedState> shared);

}  // namespace dg::app
