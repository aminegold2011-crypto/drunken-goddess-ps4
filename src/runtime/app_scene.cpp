#include "runtime/app_scene.h"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <utility>

#include "gameplay/boot_sequence.h"
#include "ui/system_fonts.h"

namespace dg::app {
namespace {

constexpr std::uint32_t kAppStateGameplay = 1;

std::uint32_t rgba_of(dg::render::Color c) {
  return (static_cast<std::uint32_t>(c.r) << 24) |
         (static_cast<std::uint32_t>(c.g) << 16) |
         (static_cast<std::uint32_t>(c.b) << 8) |
         static_cast<std::uint32_t>(c.a);
}

dg::render::Color with_alpha(dg::render::Color c, std::uint8_t a) {
  return dg::render::Color(c.r, c.g, c.b, a);
}

float clamp_size(float value, float lo, float hi) {
  return std::max(lo, std::min(hi, value));
}

class GameplayState final : public dg::core::State {
 public:
  explicit GameplayState(std::shared_ptr<AppSharedState> shared)
      : shared_(std::move(shared)) {}

  std::string_view name() const override { return "gameplay"; }

  void on_enter(dg::core::StateMachine&) override {
    if (shared_ != nullptr) {
      shared_->entered_gameplay = true;
    }
  }

  dg::core::EventResult handle_event(dg::core::StateMachine& sm,
                                     const dg::core::Event& event) override {
    if (shared_ == nullptr) {
      return dg::core::EventResult::PassThrough;
    }
    switch (event.type) {
      case dg::core::event_type::kMenuConfirm:
        shared_->score += 10;
        ++shared_->confirms;
        shared_->last_ui_event = "gameplay_confirm";
        return dg::core::EventResult::Consumed;
      case dg::core::event_type::kMenuPause:
        ++shared_->pause_opens;
        shared_->last_ui_event = "pause_open";
        sm.request_push(make_pause_state(shared_));
        return dg::core::EventResult::Consumed;
      case dg::core::event_type::kMenuCancel:
        ++shared_->cancels;
        shared_->last_ui_event = "gameplay_cancel";
        return dg::core::EventResult::Consumed;
      case dg::core::event_type::kAppQuit:
        sm.request_quit(true);
        return dg::core::EventResult::Consumed;
      default:
        return dg::core::EventResult::PassThrough;
    }
  }

  void update(dg::core::StateMachine&, const dg::core::TickContext&) override {
    if (shared_ != nullptr) {
      ++shared_->gameplay_ticks;
    }
  }

  void render(const dg::core::StateMachine&,
              dg::core::RenderContext&) const override {
    if (shared_ == nullptr || shared_->scene == nullptr) {
      return;
    }
    AppScene& scene = *shared_->scene;
    const dg::render::Color accent(110, 230, 140);
    const std::string line1 = "SCORE " + std::to_string(shared_->score);
    const std::string line2 = "TICKS " + std::to_string(shared_->gameplay_ticks);
    scene.drawStateCard("gameplay", "DRUNKEN GODDESS REFLUX", line1, line2,
                        accent);
  }

 private:
  std::shared_ptr<AppSharedState> shared_;
};

class PauseState final : public dg::core::State {
 public:
  explicit PauseState(std::shared_ptr<AppSharedState> shared)
      : shared_(std::move(shared)) {}

  std::string_view name() const override { return "pause"; }

  void on_enter(dg::core::StateMachine&) override {
    if (shared_ != nullptr) {
      shared_->opened_pause = true;
    }
  }

  dg::core::EventResult handle_event(dg::core::StateMachine& sm,
                                     const dg::core::Event& event) override {
    switch (event.type) {
      case dg::core::event_type::kMenuConfirm:
        if (shared_ != nullptr) {
          ++shared_->confirms;
        }
        if (selected_ == 0) {
          sm.request_pop();
        } else if (selected_ == 1) {
          if (shared_ != nullptr) {
            ++shared_->settings_opens;
            shared_->last_ui_event = "pause_settings";
          }
          sm.request_push(make_settings_overlay_state(shared_));
        } else {
          if (shared_ != nullptr) {
            shared_->last_ui_event = "pause_quit";
          }
          sm.request_quit(true);
        }
        return dg::core::EventResult::Consumed;
      case dg::core::event_type::kMenuCancel:
      case dg::core::event_type::kMenuPause:
        if (shared_ != nullptr) {
          ++shared_->cancels;
          shared_->last_ui_event = "pause_resume";
        }
        sm.request_pop();
        return dg::core::EventResult::Consumed;
      case dg::core::event_type::kAppQuit:
        sm.request_quit(true);
        return dg::core::EventResult::Consumed;
      default:
        break;
    }
    if (event.type == dg::gameplay::boot::boot_events::kNavigateUp) {
      selected_ = (selected_ + kItemCount - 1) % kItemCount;
      return dg::core::EventResult::Consumed;
    }
    if (event.type == dg::gameplay::boot::boot_events::kNavigateDown) {
      selected_ = (selected_ + 1) % kItemCount;
      return dg::core::EventResult::Consumed;
    }
    return dg::core::EventResult::PassThrough;
  }

  void render(const dg::core::StateMachine&,
              dg::core::RenderContext&) const override {
    if (shared_ == nullptr || shared_->scene == nullptr) {
      return;
    }
    AppScene& scene = *shared_->scene;
    const dg::render::Color accent(255, 200, 90);
    std::string lines;
    for (std::size_t i = 0; i < kItemCount; ++i) {
      if (i != 0) {
        lines += "  ";
      }
      if (i == selected_) {
        lines += "> ";
      }
      lines += kItems[i];
    }
    scene.drawStateCard("pause", "PAUSED", lines,
                        "ENTER SELECT  ESC RESUME", accent);
  }

 private:
  static constexpr std::size_t kItemCount = 3;
  static constexpr const char* kItems[kItemCount] = {"RESUME", "SETTINGS",
                                                     "QUIT"};
  std::shared_ptr<AppSharedState> shared_;
  std::size_t selected_ = 0;
};

class SettingsOverlayState final : public dg::core::State {
 public:
  explicit SettingsOverlayState(std::shared_ptr<AppSharedState> shared)
      : shared_(std::move(shared)) {}

  std::string_view name() const override { return "settings"; }

  void on_enter(dg::core::StateMachine&) override {
    if (shared_ != nullptr) {
      shared_->opened_settings = true;
    }
  }

  dg::core::EventResult handle_event(dg::core::StateMachine& sm,
                                     const dg::core::Event& event) override {
    switch (event.type) {
      case dg::core::event_type::kMenuConfirm:
      case dg::core::event_type::kMenuCancel:
      case dg::core::event_type::kMenuPause:
        if (shared_ != nullptr) {
          shared_->last_ui_event = "settings_close";
        }
        sm.request_pop();
        return dg::core::EventResult::Consumed;
      case dg::gameplay::boot::boot_events::kNavigateUp:
      case dg::gameplay::boot::boot_events::kNavigateDown:
        toggle_ = !toggle_;
        return dg::core::EventResult::Consumed;
      case dg::core::event_type::kAppQuit:
        sm.request_quit(true);
        return dg::core::EventResult::Consumed;
      default:
        return dg::core::EventResult::PassThrough;
    }
  }

  void render(const dg::core::StateMachine&,
              dg::core::RenderContext&) const override {
    if (shared_ == nullptr || shared_->scene == nullptr) {
      return;
    }
    AppScene& scene = *shared_->scene;
    const dg::render::Color accent(150, 200, 255);
    scene.drawStateCard("settings", "SETTINGS",
                        toggle_ ? "AUDIO UI TONE: HIGH" : "AUDIO UI TONE: NORMAL",
                        "ENTER / ESC CLOSE", accent);
  }

 private:
  std::shared_ptr<AppSharedState> shared_;
  bool toggle_ = false;
};

}  // namespace

AppScene::AppScene(dg::render::Renderer& renderer, std::uint32_t width,
                   std::uint32_t height,
                   const std::vector<std::string>& font_specs)
    : renderer_(renderer), width_(width), height_(height) {
  if (!renderer_.isInitialized()) {
    last_error_ = "renderer is not initialized";
    return;
  }
  sink_ = std::make_unique<dg::ui::D04RenderSink>(renderer_);
  if (!sink_->ready()) {
    last_error_ = "D04RenderSink pipeline creation failed: " + sink_->last_error();
    sink_.reset();
    return;
  }
  // Text is drawn with real sfnt faces: explicit --font files when supplied,
  // otherwise the host system font stack. There is no embedded fallback font,
  // so refuse to initialize when no face loads.
  if (!font_specs.empty()) {
    for (const std::string& spec : font_specs) {
      std::string font_path = spec;
      int face_index = 0;
      const std::size_t hash = font_path.rfind('#');
      if (hash != std::string::npos && hash + 1 < font_path.size()) {
        bool digits = true;
        for (std::size_t i = hash + 1; i < font_path.size(); ++i) {
          if (font_path[i] < '0' || font_path[i] > '9') {
            digits = false;
            break;
          }
        }
        if (digits) {
          face_index = std::atoi(font_path.c_str() + hash + 1);
          font_path.resize(hash);
        }
      }
      std::string font_error;
      if (!fonts_.add_file(font_path, face_index, &font_error)) {
        last_error_ = "failed to load font '" + spec + "': " + font_error;
        fonts_ = dg::ui::FontStack{};
        sink_.reset();
        return;
      }
    }
  } else {
    const dg::ui::SystemFontSet system_fonts = dg::ui::discover_system_fonts();
    for (const dg::ui::FontCandidate& candidate : system_fonts.latin) {
      std::string font_error;
      if (fonts_.add_file(candidate.path, candidate.face_index, &font_error)) {
        break;
      }
    }
    int cjk_loaded = 0;
    for (const dg::ui::FontCandidate& candidate : system_fonts.cjk) {
      if (cjk_loaded >= 2) {
        break;
      }
      std::string font_error;
      if (fonts_.add_file(candidate.path, candidate.face_index, &font_error)) {
        ++cjk_loaded;
      }
    }
    for (const dg::ui::FontCandidate& candidate : system_fonts.symbols) {
      std::string font_error;
      if (fonts_.add_file(candidate.path, candidate.face_index, &font_error)) {
        break;
      }
    }
  }
  if (fonts_.empty()) {
    last_error_ =
        "no real TrueType/OpenType font loaded: install a system font, set "
        "DG_UI_FONT_PRIMARY, or pass --font FILE[#FACE_INDEX] (there is no "
        "fallback font)";
    sink_.reset();
    return;
  }
  ready_ = true;
}

AppScene::~AppScene() { shutdown(); }

void AppScene::shutdown() {
  if (shutdown_done_) {
    return;
  }
  shutdown_done_ = true;
  ready_ = false;
  in_frame_ = false;
  if (sink_ != nullptr && renderer_.isInitialized()) {
    text_.release_textures(*sink_);
  }
  sink_.reset();
}

bool AppScene::beginFrame(dg::render::Color clear_color) {
  if (!ready_ || sink_ == nullptr) {
    last_frame_.ok = false;
    last_frame_.error = last_error_.empty() ? "scene is not ready" : last_error_;
    last_error_ = last_frame_.error;
    return false;
  }
  if (in_frame_) {
    last_frame_.ok = false;
    last_frame_.error = "beginFrame called while already in frame";
    last_error_ = last_frame_.error;
    return false;
  }
  std::string error;
  if (!renderer_.beginFrame(clear_color, &error)) {
    last_frame_.ok = false;
    last_frame_.error = "beginFrame failed: " + error;
    last_error_ = last_frame_.error;
    return false;
  }
  in_frame_ = true;
  cur_rect_draws_ = 0;
  cur_text_quads_ = 0;
  cur_text_draws_ = 0;
  const dg::render::RenderStats stats = renderer_.stats();
  begin_draw_calls_ = stats.draw_calls;
  begin_triangles_ = stats.triangles;
  return true;
}

bool AppScene::endFrame() {
  if (!in_frame_ || sink_ == nullptr) {
    return false;
  }
  std::string error;
  const bool ok = renderer_.endFrame(&error);
  in_frame_ = false;
  const dg::render::RenderStats stats = renderer_.stats();
  last_frame_.rendered = ok;
  last_frame_.ok = ok;
  last_frame_.draw_calls = stats.draw_calls >= begin_draw_calls_
                               ? stats.draw_calls - begin_draw_calls_
                               : 0;
  last_frame_.triangles = stats.triangles >= begin_triangles_
                              ? stats.triangles - begin_triangles_
                              : 0;
  last_frame_.rect_draws = cur_rect_draws_;
  last_frame_.text_quads = cur_text_quads_;
  last_frame_.text_draws = cur_text_draws_;
  last_frame_.error = ok ? std::string() : ("endFrame failed: " + error);
  if (!ok) {
    last_error_ = last_frame_.error;
  } else {
    ++frames_rendered_;
  }
  return ok;
}

bool AppScene::resize(std::uint32_t width, std::uint32_t height,
                      std::string* error) {
  if (!ready_) {
    if (error != nullptr) {
      *error = last_error_.empty() ? "scene is not ready" : last_error_;
    }
    return false;
  }
  if (in_frame_) {
    if (error != nullptr) {
      *error = "resize called while a frame is open";
    }
    return false;
  }
  std::string resize_error;
  if (!renderer_.resize(width, height, &resize_error)) {
    if (error != nullptr) {
      *error = "renderer resize failed: " + resize_error;
    }
    return false;
  }
  width_ = width;
  height_ = height;
  return true;
}

void AppScene::drawRect(float x, float y, float w, float h,
                        dg::render::Color color) {
  if (!in_frame_ || sink_ == nullptr || w <= 0.0f || h <= 0.0f) {
    return;
  }
  const dg::render::Rect rect{x, y, w, h};
  if (renderer_.drawRect(sink_->pipeline(), dg::render::kInvalidTexture, rect,
                         color, dg::render::UvRect::full(), nullptr)) {
    ++cur_rect_draws_;
  }
}

void AppScene::drawText(const std::string& text, float x, float y, float w,
                        float h, dg::render::Color color, float pixel_size,
                        dg::ui::TextStyle::HAlign halign,
                        dg::ui::TextStyle::VAlign valign, bool wrap) {
  if (!in_frame_ || sink_ == nullptr || text.empty()) {
    return;
  }
  dg::ui::TextStyle style;
  style.pixel_size = pixel_size;
  style.rgba = rgba_of(color);
  style.h_align = halign;
  style.v_align = valign;
  dg::ui::TextLayoutOptions options;
  if (wrap && w > 0.0f) {
    options.max_width = w;
  }
  const dg::ui::RectF box{x, y, w, h};
  const dg::ui::TextMetrics metrics =
      text_.draw(*sink_, fonts_, text, style, box, options);
  ++cur_text_draws_;
  cur_text_quads_ += metrics.quad_count;
}

void AppScene::drawStateCard(const std::string& state_label,
                             const std::string& title, const std::string& line1,
                             const std::string& line2,
                             dg::render::Color accent, float progress) {
  if (!in_frame_) {
    return;
  }
  const float w = static_cast<float>(width_);
  const float h = static_cast<float>(height_);
  const float bar_h = std::max(2.0f, h * 0.07f);
  const float accent_h = std::max(1.0f, h * 0.012f);
  // Top accent strip.
  drawRect(0.0f, 0.0f, w, bar_h, accent);
  drawRect(0.0f, bar_h, w, accent_h, with_alpha(accent, 160));

  // Translucent panel.
  const float panel_x = w * 0.06f;
  const float panel_y = h * 0.24f;
  const float panel_w = w * 0.88f;
  const float panel_h = h * 0.58f;
  drawRect(panel_x, panel_y, panel_w, panel_h,
           dg::render::Color(8, 12, 20, 196));
  // Thin left/bottom panel border lines.
  drawRect(panel_x, panel_y, std::max(2.0f, w * 0.006f), panel_h,
           with_alpha(accent, 220));
  drawRect(panel_x, panel_y + panel_h - std::max(1.0f, h * 0.008f), panel_w,
           std::max(1.0f, h * 0.008f), with_alpha(accent, 220));

  const float title_size =
      clamp_size(h * 0.12f, 7.0f, 26.0f);
  const float body_size = clamp_size(h * 0.075f, 7.0f, 13.0f);
  const float label_size = clamp_size(h * 0.06f, 7.0f, 11.0f);
  const bool show_second = !line2.empty() && h >= 48.0f;

  // Title inside upper part of the panel.
  drawText(title, panel_x + panel_w * 0.04f, panel_y + panel_h * 0.10f,
           panel_w * 0.92f, panel_h * 0.32f, dg::render::Color::white(),
           title_size, dg::ui::TextStyle::HAlign::Center,
           dg::ui::TextStyle::VAlign::Middle, false);

  // Body lines.
  const float body_y = panel_y + panel_h * 0.46f;
  const float body_h = show_second ? panel_h * 0.20f : panel_h * 0.28f;
  drawText(line1, panel_x + panel_w * 0.04f, body_y, panel_w * 0.92f, body_h,
           dg::render::Color(226, 232, 240), body_size,
           dg::ui::TextStyle::HAlign::Center, dg::ui::TextStyle::VAlign::Middle,
           false);
  if (show_second) {
    drawText(line2, panel_x + panel_w * 0.04f, panel_y + panel_h * 0.66f,
             panel_w * 0.92f, panel_h * 0.18f,
             dg::render::Color(170, 184, 200), label_size,
             dg::ui::TextStyle::HAlign::Center,
             dg::ui::TextStyle::VAlign::Middle, false);
  }

  // Footer label (left) and progress bar.
  drawText(state_label, panel_x, h * 0.86f, panel_w * 0.5f, h * 0.10f, accent,
           label_size, dg::ui::TextStyle::HAlign::Left,
           dg::ui::TextStyle::VAlign::Middle, false);
  if (progress >= 0.0f) {
    const float p = std::max(0.0f, std::min(1.0f, progress));
    const float bar_x = panel_x + panel_w * 0.5f;
    const float bar_w = panel_w * 0.5f;
    const float bar_y = h * 0.885f;
    const float bar_h2 = std::max(2.0f, h * 0.035f);
    drawRect(bar_x, bar_y, bar_w, bar_h2, dg::render::Color(40, 48, 60, 255));
    if (p > 0.0f) {
      drawRect(bar_x, bar_y, bar_w * p, bar_h2, accent);
    }
  }
}

void AppScene::drawTextScreen(const std::string& state_label,
                              const std::string& title, const std::string& line1,
                              const std::string& line2,
                              dg::render::Color accent) {
  if (!in_frame_) {
    return;
  }
  const float w = static_cast<float>(width_);
  const float h = static_cast<float>(height_);
  const float title_size = clamp_size(h * 0.11f, 7.0f, 26.0f);
  const float body_size = clamp_size(h * 0.07f, 7.0f, 13.0f);
  const float label_size = clamp_size(h * 0.055f, 7.0f, 11.0f);
  const float rule_w = std::max(8.0f, w * 0.22f);
  drawRect((w - rule_w) * 0.5f, h * 0.30f, rule_w, std::max(1.0f, h * 0.006f),
           with_alpha(accent, 170));
  drawText(title, w * 0.08f, h * 0.36f, w * 0.84f, h * 0.16f,
           dg::render::Color::white(), title_size,
           dg::ui::TextStyle::HAlign::Center, dg::ui::TextStyle::VAlign::Middle,
           false);
  drawText(line1, w * 0.08f, h * 0.54f, w * 0.84f, h * 0.11f,
           dg::render::Color(196, 206, 220), body_size,
           dg::ui::TextStyle::HAlign::Center, dg::ui::TextStyle::VAlign::Middle,
           false);
  if (!line2.empty() && h >= 48.0f) {
    drawText(line2, w * 0.08f, h * 0.66f, w * 0.84f, h * 0.09f,
             dg::render::Color(130, 144, 160), label_size,
             dg::ui::TextStyle::HAlign::Center,
             dg::ui::TextStyle::VAlign::Middle, false);
  }
  drawText(state_label, w * 0.06f, h * 0.88f, w * 0.5f, h * 0.08f, accent,
           label_size, dg::ui::TextStyle::HAlign::Left,
           dg::ui::TextStyle::VAlign::Middle, false);
}

void AppScene::drawSplashCard(bool show_skip) {
  if (!in_frame_) {
    return;
  }
  const float w = static_cast<float>(width_);
  const float h = static_cast<float>(height_);
  const dg::render::Color cyan(0, 150, 214, 255);
  const float word_size = clamp_size(h * 0.24f, 10.0f, 46.0f);
  drawText("ALLIANCE ARTS", w * 0.05f, h * 0.34f, w * 0.90f, h * 0.30f, cyan,
           word_size, dg::ui::TextStyle::HAlign::Center,
           dg::ui::TextStyle::VAlign::Middle, false);
  if (show_skip) {
    const float skip_size = clamp_size(h * 0.08f, 7.0f, 15.0f);
    drawText("Skip", w * 0.78f, h * 0.85f, w * 0.17f, h * 0.10f, cyan,
             skip_size, dg::ui::TextStyle::HAlign::Right,
             dg::ui::TextStyle::VAlign::Middle, false);
  }
}

std::unique_ptr<dg::core::State> make_gameplay_state(
    std::shared_ptr<AppSharedState> shared) {
  return std::unique_ptr<dg::core::State>(
      new GameplayState(std::move(shared)));
}

std::unique_ptr<dg::core::State> make_pause_state(
    std::shared_ptr<AppSharedState> shared) {
  return std::unique_ptr<dg::core::State>(new PauseState(std::move(shared)));
}

std::unique_ptr<dg::core::State> make_settings_overlay_state(
    std::shared_ptr<AppSharedState> shared) {
  return std::unique_ptr<dg::core::State>(
      new SettingsOverlayState(std::move(shared)));
}

}  // namespace dg::app
