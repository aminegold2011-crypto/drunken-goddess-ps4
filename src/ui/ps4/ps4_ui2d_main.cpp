// PS4 GNM UI 2D smoke test (task s08).
//
// Drives the full 2D UI path through dg::render::Renderer on
// BackendKind::Ps4Gcm: RGBA8 texture create/update, drawRect/drawQuad 2D quads,
// D04RenderSink + TextRenderer glyph-atlas uploads (create + update) using real
// TrueType/OpenType font files supplied by the caller, and frame presentation.
//
// There is no embedded/fallback font: the two text lines are rendered from
// real sfnt faces passed with --font FILE[#FACE_INDEX] (repeatable, ordered as
// the fallback stack). When no --font is given the driver tries the resident
// converted game faces staged under /app0/assets/fonts/.
//
// On a PS4 console the package must provide:
//   /app0/assets/shaders/clear.frag.sb
//   /app0/assets/shaders/dg_2d.vert.sb
//   /app0/assets/shaders/dg_2d.frag.sb
// (override the directory with --shader-dir DIR or DG_PS4_SHADER_DIR) and at
// least one real font file (--font /app0/assets/fonts/<face>.ttf or staged
// under /app0/assets/fonts/{oswald_medium,noto_serif_black}.ttf).
//
// Host builds do not link this target; BackendKind::Ps4Gcm resolves to the
// nullptr hook there. Exit codes: 0 success, 1 usage error, 2 renderer init
// failed, 3 scene/font/frame/stat verification failed.
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <string>
#include <vector>

#include "render/backend.h"
#include "render/renderer.h"
#include "ui/ui2d_scene.h"

#if defined(_WIN32)
static bool set_shader_dir_env(const char* dir) {
  return _putenv_s("DG_PS4_SHADER_DIR", dir) == 0;
}
#else
static bool set_shader_dir_env(const char* dir) {
  return setenv("DG_PS4_SHADER_DIR", dir, 1) == 0;
}
#endif

static bool file_readable(const std::string& path) {
  std::ifstream in(path, std::ios::binary);
  return in.good();
}

static void print_usage() {
  std::printf(
      "usage: dg_ps4_ui2d [--width W] [--height H] [--frames N] "
      "[--shader-dir DIR]\n"
      "                    [--font FILE[#FACE_INDEX]]...\n"
      "  --font     real TrueType/OpenType font file for the text lines\n"
      "             (repeatable, ordered fallback stack; optional #N selects a\n"
      "             face inside a TTC). Without --font the driver looks for\n"
      "             /app0/assets/fonts/{oswald_medium,noto_serif_black}.ttf\n");
}

// Parses "PATH" or "PATH#FACE_INDEX" (last '#' followed only by digits).
static bool parse_font_spec(const char* spec, dg::ui::Ui2dFontFile* out) {
  if (spec == nullptr || *spec == '\0') {
    return false;
  }
  std::string value(spec);
  int face_index = 0;
  const std::size_t hash = value.rfind('#');
  if (hash != std::string::npos && hash + 1 < value.size()) {
    const std::string digits = value.substr(hash + 1);
    bool all_digits = true;
    for (char ch : digits) {
      if (ch < '0' || ch > '9') {
        all_digits = false;
        break;
      }
    }
    if (all_digits) {
      face_index = std::atoi(digits.c_str());
      value.resize(hash);
    }
  }
  if (value.empty() || face_index < 0) {
    return false;
  }
  out->path = value;
  out->face_index = face_index;
  return true;
}

int main(int argc, char** argv) {
  std::uint32_t width = 1920;
  std::uint32_t height = 1080;
  int frames = 2;
  const char* shader_dir = nullptr;
  std::vector<dg::ui::Ui2dFontFile> fonts;

  for (int i = 1; i < argc; ++i) {
    if (std::strcmp(argv[i], "--width") == 0 && i + 1 < argc) {
      width = static_cast<std::uint32_t>(std::strtoul(argv[++i], nullptr, 10));
    } else if (std::strcmp(argv[i], "--height") == 0 && i + 1 < argc) {
      height = static_cast<std::uint32_t>(std::strtoul(argv[++i], nullptr, 10));
    } else if (std::strcmp(argv[i], "--frames") == 0 && i + 1 < argc) {
      frames = static_cast<int>(std::strtol(argv[++i], nullptr, 10));
    } else if (std::strcmp(argv[i], "--shader-dir") == 0 && i + 1 < argc) {
      shader_dir = argv[++i];
    } else if (std::strcmp(argv[i], "--font") == 0 && i + 1 < argc) {
      dg::ui::Ui2dFontFile font;
      if (!parse_font_spec(argv[++i], &font)) {
        std::printf("error: invalid --font value (expected FILE[#FACE_INDEX])\n");
        return 1;
      }
      fonts.push_back(font);
    } else if (std::strcmp(argv[i], "--help") == 0 || std::strcmp(argv[i], "-h") == 0) {
      print_usage();
      return 0;
    } else {
      print_usage();
      return 1;
    }
  }
  if (width == 0 || height == 0 || width > dg::render::kMaxRenderDimension ||
      height > dg::render::kMaxRenderDimension) {
    std::printf("error: invalid --width/--height\n");
    return 1;
  }
  if (frames <= 0) {
    std::printf("error: --frames must be positive\n");
    return 1;
  }
  if (shader_dir != nullptr && !set_shader_dir_env(shader_dir)) {
    std::printf("error: failed to set DG_PS4_SHADER_DIR\n");
    return 1;
  }
  if (fonts.empty()) {
    // Real converted game faces (resident x03 sfnt payloads) staged under
    // /app0/assets/fonts. Nothing is substituted when these are absent.
    static const char* const kDefaultFonts[] = {
        "/app0/assets/fonts/oswald_medium.ttf",
        "/app0/assets/fonts/noto_serif_black.ttf",
        "/app0/assets/fonts/Oswald-Medium.ttf",
        "/app0/assets/fonts/NotoSerif-Black.ttf",
    };
    for (const char* candidate : kDefaultFonts) {
      if (file_readable(candidate)) {
        dg::ui::Ui2dFontFile font;
        font.path = candidate;
        font.face_index = 0;
        fonts.push_back(font);
      }
    }
    if (fonts.empty()) {
      std::printf(
          "ui2d: no real font found (looked for %s, %s); pass --font "
          "FILE[#FACE_INDEX] or stage converted sfnt files under "
          "/app0/assets/fonts\n",
          kDefaultFonts[0], kDefaultFonts[1]);
      return 3;
    }
  }

  using namespace dg::render;

  RendererConfig config;
  config.backend = BackendKind::Ps4Gcm;
  config.width = width;
  config.height = height;
  config.msaa_samples = 1;
  config.vsync = true;
  config.title = "Drunken Goddess Reflux UI 2D";

  Renderer renderer;
  std::string error;
  if (!renderer.initialize(config, &error)) {
    std::printf("ui_2d: Renderer::initialize(Ps4Gcm %ux%u) failed: %s\n", width, height,
                error.c_str());
    std::printf("ui_2d: RESULT FAIL reason=renderer-init\n");
    return 2;
  }
  std::printf("ui_2d: backend=%s %ux%u frames=%d fonts=%zu\n", renderer.backendName(), width,
              height, frames, fonts.size());

  dg::ui::Ui2dScene scene(renderer);
  dg::ui::Ui2dSceneConfig scene_config;
  scene_config.width = width;
  scene_config.height = height;
  scene_config.fonts = fonts;
  if (!scene.initialize(scene_config, &error)) {
    std::printf("ui_2d: Ui2dScene::initialize failed: %s\n", error.c_str());
    std::printf("ui_2d: RESULT FAIL reason=scene-init\n");
    renderer.shutdown();
    return 3;
  }

  const dg::ui::TextMetrics expected_line1 = [&]() {
    dg::ui::TextRenderer measure_only;
    dg::ui::TextStyle style;
    style.pixel_size = 28.0f;
    return measure_only.measure(scene.font_stack(), dg::ui::Ui2dScene::line1_text(), style);
  }();
  const dg::ui::TextMetrics expected_line2 = [&]() {
    dg::ui::TextRenderer measure_only;
    dg::ui::TextStyle style;
    style.pixel_size = 24.0f;
    return measure_only.measure(scene.font_stack(), dg::ui::Ui2dScene::line2_text(), style);
  }();
  if (expected_line1.quad_count == 0 || expected_line2.quad_count == 0 ||
      expected_line1.missing_glyph_count != 0 || expected_line2.missing_glyph_count != 0 ||
      expected_line1.overflow_count != 0 || expected_line2.overflow_count != 0) {
    std::printf(
        "ui_2d: real font metrics invalid (quads=%u+%u missing=%u+%u overflow=%u+%u)\n",
        expected_line1.quad_count, expected_line2.quad_count,
        expected_line1.missing_glyph_count, expected_line2.missing_glyph_count,
        expected_line1.overflow_count, expected_line2.overflow_count);
    std::printf("ui_2d: RESULT FAIL reason=font-metrics\n");
    scene.shutdown();
    renderer.shutdown();
    return 3;
  }

  const Color clear_color(14, 22, 42, 255);
  for (int frame = 0; frame < frames; ++frame) {
    dg::ui::Ui2dFrameMetrics fm;
    if (!scene.renderFrame(frame, clear_color, &fm, &error)) {
      std::printf("ui_2d: renderFrame(%d) failed: %s\n", frame, error.c_str());
      std::printf("ui_2d: RESULT FAIL reason=render-frame frame=%d\n", frame);
      scene.shutdown();
      renderer.shutdown();
      return 3;
    }
    const RenderStats st = renderer.stats();
    std::printf(
        "ui_2d: frame %d presented (frame_index=%llu draw_calls=%llu triangles=%llu "
        "total_draws=%llu text_quads=%u+%u uploads=%u checker_updates=%u rejected=%llu)\n",
        frame, static_cast<unsigned long long>(fm.frame_index),
        static_cast<unsigned long long>(fm.draw_calls),
        static_cast<unsigned long long>(fm.triangles),
        static_cast<unsigned long long>(st.draw_calls), fm.line1.quad_count, fm.line2.quad_count,
        fm.texture_uploads, scene.checker_updates(),
        static_cast<unsigned long long>(st.rejected_commands));

    if (fm.line1.quad_count != expected_line1.quad_count ||
        fm.line2.quad_count != expected_line2.quad_count ||
        fm.line1.missing_glyph_count != 0 || fm.line2.missing_glyph_count != 0 ||
        fm.line1.overflow_count != 0 || fm.line2.overflow_count != 0) {
      std::printf("ui_2d: frame %d text metrics check failed\n", frame);
      std::printf("ui_2d: RESULT FAIL reason=text-metrics frame=%d\n", frame);
      scene.shutdown();
      renderer.shutdown();
      return 3;
    }
    // Frame 0 must upload the glyph atlas page (create for line 1, update for
    // line 2's new glyphs); subsequent frames reuse the synced texture.
    const std::uint32_t expected_uploads = (frame == 0) ? 2u : 0u;
    if (fm.texture_uploads != expected_uploads) {
      std::printf("ui_2d: frame %d expected %u texture uploads, got %u\n", frame,
                  expected_uploads, fm.texture_uploads);
      std::printf("ui_2d: RESULT FAIL reason=texture-uploads frame=%d\n", frame);
      scene.shutdown();
      renderer.shutdown();
      return 3;
    }
  }

  const RenderStats before_shutdown = renderer.stats();
  const bool checker_ok = scene.checker_updates() == (frames >= 2 ? 1u : 0u);
  const bool uploads_ok = scene.texture_uploads_total() == 2u;
  const bool sink_ok = scene.sink_failures() == 0;
  const bool frame_stats_ok =
      before_shutdown.frame_index == static_cast<std::uint64_t>(frames) &&
      before_shutdown.frames_begun == static_cast<std::uint64_t>(frames) &&
      before_shutdown.draw_calls ==
          static_cast<std::uint64_t>(frames) * scene.draw_calls_per_frame() &&
      before_shutdown.triangles ==
          static_cast<std::uint64_t>(frames) * scene.triangles_per_frame() &&
      before_shutdown.rejected_commands == 0 && !before_shutdown.in_frame;
  const bool resource_stats_ok = before_shutdown.texture_creates == 2 &&
                                 before_shutdown.pipeline_creates == 2 &&
                                 before_shutdown.live_textures == 2 &&
                                 before_shutdown.live_pipelines == 2;

  scene.shutdown();
  const RenderStats after_shutdown = renderer.stats();
  const bool release_ok = after_shutdown.live_textures == 0 && after_shutdown.live_pipelines == 0 &&
                          after_shutdown.texture_destroys == after_shutdown.texture_creates &&
                          after_shutdown.pipeline_destroys == after_shutdown.pipeline_creates;
  renderer.shutdown();

  if (!checker_ok || !uploads_ok || !sink_ok || !frame_stats_ok || !resource_stats_ok ||
      !release_ok) {
    std::printf(
        "ui_2d: stats check failed (frames=%llu draws=%llu/%llu triangles=%llu/%llu "
        "rejected=%llu texture_creates=%llu/destroys=%llu pipeline_creates=%llu/"
        "destroys=%llu live_tex=%u/%u live_pipe=%u/%u checker_updates=%u uploads=%u "
        "sink_failures=%llu)\n",
        static_cast<unsigned long long>(before_shutdown.frame_index),
        static_cast<unsigned long long>(before_shutdown.draw_calls),
        static_cast<unsigned long long>(static_cast<std::uint64_t>(frames) *
                                        scene.draw_calls_per_frame()),
        static_cast<unsigned long long>(before_shutdown.triangles),
        static_cast<unsigned long long>(static_cast<std::uint64_t>(frames) *
                                        scene.triangles_per_frame()),
        static_cast<unsigned long long>(before_shutdown.rejected_commands),
        static_cast<unsigned long long>(before_shutdown.texture_creates),
        static_cast<unsigned long long>(after_shutdown.texture_destroys),
        static_cast<unsigned long long>(before_shutdown.pipeline_creates),
        static_cast<unsigned long long>(after_shutdown.pipeline_destroys),
        before_shutdown.live_textures, after_shutdown.live_textures,
        before_shutdown.live_pipelines, after_shutdown.live_pipelines, scene.checker_updates(),
        scene.texture_uploads_total(), static_cast<unsigned long long>(scene.sink_failures()));
    std::printf("ui_2d: RESULT FAIL reason=stats\n");
    return 3;
  }
  std::printf("ui_2d: RESULT PASS\n");
  return 0;
}
