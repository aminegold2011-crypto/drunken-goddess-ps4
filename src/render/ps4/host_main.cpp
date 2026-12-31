// Host prototype driver: renders the first frame (clear + textured triangle +
// alpha-blended UI quad) through dg::render::IRenderer, validates pixels
// against independently computed expectations, writes a PPM and prints an
// FNV-1a 64 hash of the RGBA8 framebuffer.
//
// Usage:
//   dg_ps4_render_proto [--backend software|gnm|vulkan] [--width W] [--height H]
//                       [--frames N] [--out DIR]
#include "renderer.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <string>
#include <vector>

namespace {

using namespace dg::render;

const Color kClearColor = {0.07f, 0.06f, 0.12f, 1.0f};
const Color kUiColor = {1.0f, 0.78f, 0.16f, 0.75f};
const Rect kUiRect = {64.0f, 64.0f, 384.0f, 96.0f};

// Canonical Vulkan NDC (y = -1 is the top of the framebuffer).
const TriangleVertex kTriangle[3] = {
    {0.0f, -0.60f, 0.5f, 1.0f, 0.5f, 0.0f},
    {-0.65f, 0.55f, 0.5f, 1.0f, 0.0f, 1.0f},
    {0.65f, 0.55f, 0.5f, 1.0f, 1.0f, 1.0f},
};

constexpr uint32_t kSceneTexSize = 256;
constexpr uint32_t kUiTexSize = 16;

uint8_t to_u8(float v) {
    if (!(v > 0.0f)) return 0;
    if (v >= 1.0f) return 255;
    return static_cast<uint8_t>(v * 255.0f + 0.5f);
}

uint64_t fnv1a64(const uint8_t* data, size_t size) {
    uint64_t hash = 0xcbf29ce484222325ULL;
    for (size_t i = 0; i < size; ++i) {
        hash ^= static_cast<uint64_t>(data[i]);
        hash *= 0x100000001b3ULL;
    }
    return hash;
}

// Procedural scene texture: R gradient left->right, G gradient top->bottom,
// 32 px checker in B. No game assets are used.
std::vector<uint8_t> make_scene_texture() {
    std::vector<uint8_t> data(static_cast<size_t>(kSceneTexSize) * kSceneTexSize * 4);
    for (uint32_t y = 0; y < kSceneTexSize; ++y) {
        for (uint32_t x = 0; x < kSceneTexSize; ++x) {
            uint8_t* p = &data[(static_cast<size_t>(y) * kSceneTexSize + x) * 4];
            p[0] = static_cast<uint8_t>((x * 255u) / (kSceneTexSize - 1));
            p[1] = static_cast<uint8_t>((y * 255u) / (kSceneTexSize - 1));
            p[2] = (((x / 32u) + (y / 32u)) & 1u) ? 255 : 40;
            p[3] = 255;
        }
    }
    return data;
}

std::vector<uint8_t> make_white_texture() {
    return std::vector<uint8_t>(static_cast<size_t>(kUiTexSize) * kUiTexSize * 4, 255);
}

void expected_ui_pixel(const uint8_t clear_rgba[4], uint8_t out[4]) {
    // White texture * kUiColor, SRC_ALPHA / ONE_MINUS_SRC_ALPHA over clear.
    const float sa = kUiColor.a;
    const float sr = kUiColor.r;
    const float sg = kUiColor.g;
    const float sb = kUiColor.b;
    out[0] = to_u8(sr * sa + (static_cast<float>(clear_rgba[0]) / 255.0f) * (1.0f - sa));
    out[1] = to_u8(sg * sa + (static_cast<float>(clear_rgba[1]) / 255.0f) * (1.0f - sa));
    out[2] = to_u8(sb * sa + (static_cast<float>(clear_rgba[2]) / 255.0f) * (1.0f - sa));
    out[3] = to_u8(sa + (static_cast<float>(clear_rgba[3]) / 255.0f) * (1.0f - sa));
}

// Independent recomputation of the triangle colour at a pixel centre using
// the same affine (w == 1) UV mapping and nearest-neighbour sampling.
void expected_triangle_pixel(const std::vector<uint8_t>& scene_tex, uint32_t w, uint32_t h, int px,
                             int py, uint8_t out[4]) {
    float sx[3];
    float sy[3];
    for (int i = 0; i < 3; ++i) {
        const float inv_w = 1.0f / kTriangle[i].w;
        sx[i] = (kTriangle[i].x * inv_w * 0.5f + 0.5f) * static_cast<float>(w);
        sy[i] = (kTriangle[i].y * inv_w * 0.5f + 0.5f) * static_cast<float>(h);
    }
    const float cx = static_cast<float>(px) + 0.5f;
    const float cy = static_cast<float>(py) + 0.5f;
    auto edge = [](float ax, float ay, float bx, float by, float qx, float qy) {
        return (bx - ax) * (qy - ay) - (by - ay) * (qx - ax);
    };
    const float area = edge(sx[0], sy[0], sx[1], sy[1], sx[2], sy[2]);
    const float b0 = edge(sx[1], sy[1], sx[2], sy[2], cx, cy) / area;
    const float b1 = edge(sx[2], sy[2], sx[0], sy[0], cx, cy) / area;
    const float b2 = edge(sx[0], sy[0], sx[1], sy[1], cx, cy) / area;
    const float u = b0 * kTriangle[0].u + b1 * kTriangle[1].u + b2 * kTriangle[2].u;
    const float v = b0 * kTriangle[0].v + b1 * kTriangle[1].v + b2 * kTriangle[2].v;
    int tx = static_cast<int>(std::min(std::max(u, 0.0f), 1.0f) * static_cast<float>(kSceneTexSize));
    int ty = static_cast<int>(std::min(std::max(v, 0.0f), 1.0f) * static_cast<float>(kSceneTexSize));
    tx = std::min(std::max(tx, 0), static_cast<int>(kSceneTexSize) - 1);
    ty = std::min(std::max(ty, 0), static_cast<int>(kSceneTexSize) - 1);
    const uint8_t* p = &scene_tex[(static_cast<size_t>(ty) * kSceneTexSize + tx) * 4];
    out[0] = p[0];
    out[1] = p[1];
    out[2] = p[2];
    out[3] = p[3];
}

bool write_ppm(const std::string& path, const std::vector<uint8_t>& rgba, uint32_t w, uint32_t h) {
    std::FILE* file = std::fopen(path.c_str(), "wb");
    if (!file) {
        return false;
    }
    std::fprintf(file, "P6\n%u %u\n255\n", w, h);
    std::vector<uint8_t> row(static_cast<size_t>(w) * 3);
    for (uint32_t y = 0; y < h; ++y) {
        const uint8_t* src = &rgba[static_cast<size_t>(y) * w * 4];
        for (uint32_t x = 0; x < w; ++x) {
            row[x * 3 + 0] = src[x * 4 + 0];
            row[x * 3 + 1] = src[x * 4 + 1];
            row[x * 3 + 2] = src[x * 4 + 2];
        }
        if (std::fwrite(row.data(), 1, row.size(), file) != row.size()) {
            std::fclose(file);
            return false;
        }
    }
    std::fclose(file);
    return true;
}

void print_rgba(const char* label, const uint8_t* px) {
    std::printf("%s=(%u,%u,%u,%u)", label, px[0], px[1], px[2], px[3]);
}

struct CheckState {
    int passed = 0;
    int failed = 0;
};

void check(CheckState* state, bool cond, const char* what) {
    if (cond) {
        state->passed++;
        std::printf("  [PASS] %s\n", what);
    } else {
        state->failed++;
        std::printf("  [FAIL] %s\n", what);
    }
}

const uint8_t* pixel_at(const std::vector<uint8_t>& fb, uint32_t w, int x, int y) {
    return &fb[(static_cast<size_t>(y) * w + static_cast<size_t>(x)) * 4];
}

bool rgba_equal(const uint8_t* a, const uint8_t* b, int tolerance = 0) {
    for (int i = 0; i < 4; ++i) {
        if (std::abs(static_cast<int>(a[i]) - static_cast<int>(b[i])) > tolerance) {
            return false;
        }
    }
    return true;
}

}  // namespace

int main(int argc, char** argv) {
    std::string backend = "software";
    uint32_t width = kDefaultWidth;
    uint32_t height = kDefaultHeight;
    uint32_t frames = 1;
    std::string out_dir = "out";
    std::string shader_dir;

    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];
        auto next = [&](const char* name) -> const char* {
            if (i + 1 >= argc) {
                std::fprintf(stderr, "missing value for %s\n", name);
                std::exit(2);
            }
            return argv[++i];
        };
        if (arg == "--backend") {
            backend = next("--backend");
        } else if (arg == "--width") {
            width = static_cast<uint32_t>(std::strtoul(next("--width"), nullptr, 10));
        } else if (arg == "--height") {
            height = static_cast<uint32_t>(std::strtoul(next("--height"), nullptr, 10));
        } else if (arg == "--frames") {
            frames = static_cast<uint32_t>(std::strtoul(next("--frames"), nullptr, 10));
        } else if (arg == "--out") {
            out_dir = next("--out");
        } else if (arg == "--shader-dir") {
            shader_dir = next("--shader-dir");
        } else if (arg == "--help") {
            std::printf(
                "dg_ps4_render_proto [--backend software|gnm|vulkan] [--width W] [--height H]\n"
                "                    [--frames N] [--out DIR] [--shader-dir DIR]\n");
            return 0;
        } else {
            std::fprintf(stderr, "unknown argument: %s\n", arg.c_str());
            return 2;
        }
    }
    if (frames == 0) {
        frames = 1;
    }

    IRenderer* renderer = nullptr;
    if (backend == "software") {
        renderer = create_software_renderer();
    } else if (backend == "gnm") {
        renderer = create_ps4_gnm_renderer();
    } else if (backend == "vulkan") {
        renderer = create_ps4_vulkan_renderer();
    } else {
        std::fprintf(stderr, "unknown backend: %s\n", backend.c_str());
        return 2;
    }

    if (renderer == nullptr) {
        // The PS4 backends are compiled only in their target builds: GNM with
        // -DDG_PS4_GNM=ON + OpenGNM headers/libopengnm, Vulkan with the M3
        // ps4-kit/Mesa RADV toolchain (docs/ps4/renderer_plan.md). Report the
        // missing build configuration and exit cleanly for these optional
        // backends on the host prototype.
        if (backend == "gnm") {
#if defined(DG_PS4_GNM)
            std::fprintf(stderr, "backend gnm factory returned null despite DG_PS4_GNM\n");
            return 2;
#else
            std::printf("backend=gnm caps_name=\"ps4-gnm-opengnm (PS4 build required)\"\n");
            std::printf("  init failed (expected on host build): PS4 GNM backend requires a PS4 build "
                        "(-DDG_PS4_GNM with OpenGNM headers and libopengnm)\n");
            return 0;
#endif
        }
        if (backend == "vulkan") {
            std::printf("backend=vulkan caps_name=\"ps4-vulkan-radv (milestone M3 build required)\"\n");
            std::printf("  init failed (Vulkan backend is built in milestone M3): build ps4-kit/Mesa on "
                        "Linux/WSL2 first (see docs/ps4/renderer_plan.md)\n");
            return 0;
        }
        std::fprintf(stderr, "backend %s is unavailable in this build\n", backend.c_str());
        return 2;
    }

    const Capabilities& caps = renderer->caps();
    std::printf("backend=%s caps_name=\"%s\"\n", backend_name(renderer->backend()), caps.backend_name);
    std::printf("  shader_model=%s\n  color_space=%s\n", caps.shader_model, caps.color_space);

    InitDesc desc;
    desc.width = width;
    desc.height = height;
    desc.vsync = true;
    desc.shader_dir = shader_dir.empty() ? nullptr : shader_dir.c_str();
    desc.asset_dir = nullptr;
    char err[256] = {0};
    if (!renderer->init(desc, err, sizeof(err))) {
        std::fprintf(stderr, "init failed: %s\n", err);
        destroy_renderer(renderer);
        return 2;
    }

    const uint32_t fb_w = width;
    const uint32_t fb_h = height;

#if defined(DG_PS4_GNM)
    if (renderer->backend() == Backend::Ps4Gnm) {
        // M1 PS4 path: clear + static vertex-pull triangle (tri_static.*.sb).
        // Textures, UI quad, and readback are M2/M3; `--frames 60` loops flips.
        bool failed = false;
        for (uint32_t frame = 0; frame < frames; ++frame) {
            if (!renderer->begin_frame()) {
                std::fprintf(stderr, "begin_frame failed\n");
                failed = true;
                break;
            }
            renderer->set_viewport(0, 0, fb_w, fb_h);
            renderer->clear(kClearColor);
            TriangleDraw tri;
            for (int i = 0; i < 3; ++i) {
                tri.vertices[i] = kTriangle[i];
            }
            tri.texture = TextureHandle{0};
            renderer->draw_triangle(tri);
            if (!renderer->end_frame() || !renderer->wait_frame(0)) {
                std::fprintf(stderr, "end_frame/wait_frame failed\n");
                failed = true;
                break;
            }
            const FrameStats& st = renderer->stats();
            std::printf("frame=%llu triangles=%llu flips_skipped=%llu "
                        "(GNM M1 static triangle, no readback)\n",
                        static_cast<unsigned long long>(st.frame_index),
                        static_cast<unsigned long long>(st.triangles_drawn),
                        static_cast<unsigned long long>(st.flips_skipped));
        }
        destroy_renderer(renderer);
        std::printf("RESULT: %s\n", failed ? "FAIL" : "PASS");
        return failed ? 1 : 0;
    }
#endif

    if (renderer->backend() != Backend::Software) {
        destroy_renderer(renderer);
        return 0;
    }

    // --- Software backend scenario: clear + textured triangle + UI quad. ---
    const std::vector<uint8_t> scene_tex = make_scene_texture();
    const std::vector<uint8_t> ui_tex = make_white_texture();
    TextureDesc scene_desc = {kSceneTexSize, kSceneTexSize, Format::RGBA8Unorm, scene_tex.data(),
                              kSceneTexSize * 4, "procedural_scene"};
    TextureDesc ui_desc = {kUiTexSize, kUiTexSize, Format::RGBA8Unorm, ui_tex.data(),
                           kUiTexSize * 4, "ui_white"};
    const TextureHandle scene_handle = renderer->create_texture(scene_desc);
    const TextureHandle ui_handle = renderer->create_texture(ui_desc);
    if (!scene_handle.valid() || !ui_handle.valid()) {
        std::fprintf(stderr, "texture creation failed\n");
        destroy_renderer(renderer);
        return 2;
    }

    std::error_code ec;
    std::filesystem::create_directories(out_dir, ec);

    uint8_t clear_rgba[4] = {to_u8(kClearColor.r), to_u8(kClearColor.g), to_u8(kClearColor.b),
                             to_u8(kClearColor.a)};
    uint8_t ui_expected[4];
    expected_ui_pixel(clear_rgba, ui_expected);

    CheckState checks;
    std::vector<uint8_t> fb(static_cast<size_t>(fb_w) * fb_h * 4);
    uint64_t last_hash = 0;
    for (uint32_t frame = 0; frame < frames; ++frame) {
        if (!renderer->begin_frame()) {
            std::fprintf(stderr, "begin_frame failed\n");
            break;
        }
        renderer->set_viewport(0, 0, fb_w, fb_h);
        renderer->clear(kClearColor);

        TriangleDraw tri;
        for (int i = 0; i < 3; ++i) {
            tri.vertices[i] = kTriangle[i];
        }
        tri.texture = scene_handle;
        renderer->draw_triangle(tri);

        UiQuadDraw ui;
        ui.rect = kUiRect;
        ui.color = kUiColor;
        ui.texture = ui_handle;
        ui.u0 = 0.0f;
        ui.v0 = 0.0f;
        ui.u1 = 1.0f;
        ui.v1 = 1.0f;
        renderer->draw_ui_quad(ui);

        if (!renderer->end_frame() || !renderer->wait_frame(0)) {
            std::fprintf(stderr, "end_frame/wait_frame failed\n");
            break;
        }
        uint32_t rw = 0;
        uint32_t rh = 0;
        if (!renderer->readback_rgba8(fb.data(), fb.size(), &rw, &rh) || rw != fb_w || rh != fb_h) {
            std::fprintf(stderr, "readback failed\n");
            break;
        }
        last_hash = fnv1a64(fb.data(), fb.size());
        const FrameStats& st = renderer->stats();
        std::printf("frame=%llu size=%ux%u triangles=%llu ui_quads=%llu fnv1a64=0x%016llx\n",
                    static_cast<unsigned long long>(st.frame_index), rw, rh,
                    static_cast<unsigned long long>(st.triangles_drawn),
                    static_cast<unsigned long long>(st.ui_quads_drawn),
                    static_cast<unsigned long long>(last_hash));

        if (frame + 1 == frames) {
            const std::string ppm_path = out_dir + "/frame_" + std::to_string(frame) + ".ppm";
            if (!write_ppm(ppm_path, fb, fb_w, fb_h)) {
                std::fprintf(stderr, "failed to write %s\n", ppm_path.c_str());
                checks.failed++;
            } else {
                std::printf("wrote %s (%u x %u P6)\n", ppm_path.c_str(), fb_w, fb_h);
            }
        }

        // Probes (only meaningful at 1920x1080 for the exact pixel coordinates
        // below; scaled probes are derived from the framebuffer size).
        const int cx = static_cast<int>(fb_w / 2);
        const int cy = static_cast<int>(fb_h / 2);
        const int corner_x = 2;
        const int corner_y = 2;
        const int ui_probe_x = static_cast<int>(kUiRect.x + kUiRect.w * 0.5f);
        const int ui_probe_y = static_cast<int>(kUiRect.y + kUiRect.h * 0.5f);
        const int empty_x = static_cast<int>(fb_w) - 12;
        const int empty_y = static_cast<int>(fb_h) - 12;
        const int above_x = cx;
        const int above_y = static_cast<int>(kUiRect.y + kUiRect.h + 16.0f);
        const int left_of_ui_x = static_cast<int>(kUiRect.x) - 4;
        const int left_of_ui_y = ui_probe_y;
        const int right_of_ui_x = static_cast<int>(kUiRect.x + kUiRect.w) + 4;
        const int right_of_ui_y = ui_probe_y;

        const uint8_t* p_corner = pixel_at(fb, fb_w, corner_x, corner_y);
        const uint8_t* p_ui = pixel_at(fb, fb_w, ui_probe_x, ui_probe_y);
        const uint8_t* p_empty = pixel_at(fb, fb_w, empty_x, empty_y);
        const uint8_t* p_above = pixel_at(fb, fb_w, above_x, above_y);
        const uint8_t* p_left = pixel_at(fb, fb_w, left_of_ui_x, left_of_ui_y);
        const uint8_t* p_right = pixel_at(fb, fb_w, right_of_ui_x, right_of_ui_y);
        const uint8_t* p_center = pixel_at(fb, fb_w, cx, cy);

        uint8_t tri_expect[4];
        expected_triangle_pixel(scene_tex, fb_w, fb_h, cx, cy, tri_expect);
        const int tri_probe2_x = static_cast<int>(fb_w * 500 / 1920);
        const int tri_probe2_y = static_cast<int>(fb_h * 780 / 1080);
        uint8_t tri_expect2[4];
        expected_triangle_pixel(scene_tex, fb_w, fb_h, tri_probe2_x, tri_probe2_y, tri_expect2);
        const uint8_t* p_tri2 = pixel_at(fb, fb_w, tri_probe2_x, tri_probe2_y);

        if (frame == 0) {
            std::printf("probes:\n");
            std::printf("  clear corner "); print_rgba("", p_corner); std::printf(" expected=(%u,%u,%u,%u)\n", clear_rgba[0], clear_rgba[1], clear_rgba[2], clear_rgba[3]);
            std::printf("  ui centre    "); print_rgba("", p_ui); std::printf(" expected=(%u,%u,%u,%u)\n", ui_expected[0], ui_expected[1], ui_expected[2], ui_expected[3]);
            std::printf("  tri centre   "); print_rgba("", p_center); std::printf(" expected=(%u,%u,%u,%u)\n", tri_expect[0], tri_expect[1], tri_expect[2], tri_expect[3]);
            std::printf("  tri probe2   "); print_rgba("", p_tri2); std::printf(" expected=(%u,%u,%u,%u)\n", tri_expect2[0], tri_expect2[1], tri_expect2[2], tri_expect2[3]);
        }

        check(&checks, rgba_equal(p_corner, clear_rgba), "corner pixel equals clear colour");
        check(&checks, rgba_equal(p_ui, ui_expected), "UI quad centre equals expected alpha blend");
        check(&checks, rgba_equal(p_empty, clear_rgba), "bottom-right pixel outside scene equals clear colour");
        if (fb_w == kDefaultWidth && fb_h == kDefaultHeight) {
            // The UI rect uses fixed pixel coordinates while the triangle is
            // placed in NDC, so only the 1920x1080 layout guarantees the UI
            // rect and the triangle do not overlap at these probe points.
            check(&checks, rgba_equal(p_above, clear_rgba),
                  "pixel between UI rect and triangle equals clear colour");
            check(&checks, rgba_equal(p_left, clear_rgba), "pixel left of UI rect equals clear colour");
            check(&checks, rgba_equal(p_right, clear_rgba), "pixel right of UI rect equals clear colour");
        }
        check(&checks, rgba_equal(p_center, tri_expect), "triangle centre equals expected nearest-sampled texel");
        check(&checks, rgba_equal(p_tri2, tri_expect2), "triangle second probe equals expected texel");
        check(&checks, !rgba_equal(p_center, clear_rgba), "triangle centre differs from clear colour");
        check(&checks, renderer->stats().triangles_drawn == 1 && renderer->stats().ui_quads_drawn == 1,
              "stats count one triangle and one UI quad per frame");
    }

    std::printf("checks: %d passed, %d failed; last_fnv1a64=0x%016llx\n", checks.passed, checks.failed,
                static_cast<unsigned long long>(last_hash));
    destroy_renderer(renderer);
    if (checks.failed != 0 || checks.passed == 0) {
        std::printf("RESULT: FAIL\n");
        return 1;
    }
    std::printf("RESULT: PASS\n");
    return 0;
}
