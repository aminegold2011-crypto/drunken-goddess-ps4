// PS4 GNM first-light frame driver (task s06, milestones M1/M2).
//
// Drives dg::render::Renderer with BackendKind::Ps4Gcm for a small number of
// frames: clear the display render target to a dark blue and draw one
// texture-modulated, alpha-blended triangle from the fallback white texture.
// Intended to run on a PS4 console (OpenOrbis + OpenGNM + PSBC shader
// binaries) once the package contains:
//   /app0/assets/shaders/clear.frag.sb
//   /app0/assets/shaders/dg_2d.vert.sb
//   /app0/assets/shaders/dg_2d.frag.sb
//
// On a host build BackendKind::Ps4Gcm resolves to the nullptr hook and the
// program prints the hook error and exits 2. Exit codes: 0 success, 2 init
// failed, 3 a frame command or stats check failed.
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

#include "render/backend.h"
#include "render/renderer.h"

#if defined(_WIN32)
static bool set_shader_dir_env(const char* dir) {
  return _putenv_s("DG_PS4_SHADER_DIR", dir) == 0;
}
#else
static bool set_shader_dir_env(const char* dir) {
  return setenv("DG_PS4_SHADER_DIR", dir, 1) == 0;
}
#endif

int main(int argc, char** argv) {
  std::uint32_t width = 1920;
  std::uint32_t height = 1080;
  int frames = 2;
  const char* shader_dir = nullptr;

  for (int i = 1; i < argc; ++i) {
    if (std::strcmp(argv[i], "--width") == 0 && i + 1 < argc) {
      width = static_cast<std::uint32_t>(std::strtoul(argv[++i], nullptr, 10));
    } else if (std::strcmp(argv[i], "--height") == 0 && i + 1 < argc) {
      height = static_cast<std::uint32_t>(std::strtoul(argv[++i], nullptr, 10));
    } else if (std::strcmp(argv[i], "--frames") == 0 && i + 1 < argc) {
      frames = static_cast<int>(std::strtol(argv[++i], nullptr, 10));
    } else if (std::strcmp(argv[i], "--shader-dir") == 0 && i + 1 < argc) {
      shader_dir = argv[++i];
    } else {
      std::printf(
          "usage: dg_ps4_firstlight [--width W] [--height H] [--frames N] "
          "[--shader-dir DIR]\n");
      return 1;
    }
  }
  if (frames <= 0) {
    std::printf("error: --frames must be positive\n");
    return 1;
  }
  if (shader_dir != nullptr && !set_shader_dir_env(shader_dir)) {
    std::printf("error: failed to set DG_PS4_SHADER_DIR\n");
    return 1;
  }

  using namespace dg::render;

  RendererConfig config;
  config.backend = BackendKind::Ps4Gcm;
  config.width = width;
  config.height = height;
  config.msaa_samples = 1;
  config.vsync = true;
  config.title = "Drunken Goddess Reflux first-light";

  Renderer renderer;
  std::string error;
  if (!renderer.initialize(config, &error)) {
    std::printf("first-light: Renderer::initialize(Ps4Gcm %ux%u) failed: %s\n", width, height,
                error.c_str());
    return 2;
  }
  std::printf("first-light: backend=%s %ux%u frames=%d\n", renderer.backendName(), width, height,
              frames);

  PipelineDesc pdesc;
  pdesc.topology = PrimitiveTopology::TriangleList;
  pdesc.blend = BlendMode::Alpha;
  pdesc.filter = FilterMode::Nearest;
  pdesc.wrap = WrapMode::Clamp;
  const PipelineId pipeline = renderer.createPipeline(pdesc, &error);
  if (pipeline == kInvalidPipeline) {
    std::printf("first-light: createPipeline failed: %s\n", error.c_str());
    return 3;
  }

  // Pixel-space vertices; the backend converts to canonical NDC (y = -1 top).
  const float w = static_cast<float>(width);
  const float h = static_cast<float>(height);
  Vertex triangle[3];
  triangle[0] = make_vertex(w * 0.5f, h * 0.2f, Color(255, 64, 64, 255));
  triangle[1] = make_vertex(w * 0.8f, h * 0.8f, Color(64, 255, 64, 255));
  triangle[2] = make_vertex(w * 0.2f, h * 0.8f, Color(64, 128, 255, 255));

  const Color clear_color(16, 32, 64, 255);
  for (int frame = 0; frame < frames; ++frame) {
    if (!renderer.beginFrame(clear_color, &error)) {
      std::printf("first-light: beginFrame(%d) failed: %s\n", frame, error.c_str());
      return 3;
    }
    if (!renderer.drawTriangles(pipeline, kInvalidTexture, triangle, 3, &error)) {
      std::printf("first-light: drawTriangles(%d) failed: %s\n", frame, error.c_str());
      return 3;
    }
    if (!renderer.endFrame(&error)) {
      std::printf("first-light: endFrame(%d) failed: %s\n", frame, error.c_str());
      return 3;
    }
    const RenderStats st = renderer.stats();
    std::printf("first-light: frame %d presented (frame_index=%llu draw_calls=%llu "
                "triangles=%llu rejected=%llu)\n",
                frame, static_cast<unsigned long long>(st.frame_index),
                static_cast<unsigned long long>(st.draw_calls),
                static_cast<unsigned long long>(st.triangles),
                static_cast<unsigned long long>(st.rejected_commands));
  }

  const RenderStats st = renderer.stats();
  const bool ok = st.frame_index == static_cast<std::uint64_t>(frames) &&
                  st.draw_calls == static_cast<std::uint64_t>(frames) &&
                  st.triangles == static_cast<std::uint64_t>(frames) &&
                  st.rejected_commands == 0 && !st.in_frame;
  renderer.shutdown();
  if (!ok) {
    std::printf("first-light: stats check failed (frame_index=%llu draw_calls=%llu "
                "triangles=%llu rejected=%llu in_frame=%d)\n",
                static_cast<unsigned long long>(st.frame_index),
                static_cast<unsigned long long>(st.draw_calls),
                static_cast<unsigned long long>(st.triangles),
                static_cast<unsigned long long>(st.rejected_commands), st.in_frame ? 1 : 0);
    return 3;
  }
  std::printf("first-light: RESULT PASS\n");
  return 0;
}
