// PS4 direct GNM backend (OpenGNM + PSBC shader binaries).
//
// Build modes:
//   * Host build (DG_PS4_GNM undefined): compiles a stub whose init() fails
//     with an explanatory message. This is what the Windows/Linux host
//     prototype links against so the interface is exercised end to end.
//   * PS4 build (-DDG_PS4_GNM plus OpenGNM headers and libopengnm): full
//     first-light implementation (M1):
//       - two 1920x1080 A8B8G8R8_SRGB tiled render targets registered as
//         VideoOut buffers (TILING_MODE_TILE scanout, as in
//         PS4-OpenGNM/freegnm-examples displayctx.c),
//       - clear via the embedded fullscreen VS + clear.frag.sb + PS constant
//         buffer user data (transcribed from freegnm-examples
//         clearcolortarget / clear.frag.glsl),
//       - a static vertex-pull triangle from tri_static.vert.sb /
//         tri_static.frag.sb compiled with opengnm-psbc,
//       - submit via sceGnmSubmitAndFlipCommandBuffers + flip event queue wait.
//
// Status: the host stub is compiled and tested here. The DG_PS4_GNM path is
// compile-checked against the OpenGNM headers on the host (see README.md) but
// has NOT been linked with OpenOrbis or run on PS4 hardware in this task; see
// docs/ps4/renderer_plan.md sections 9-11 for the bring-up milestones.
#include "renderer.h"

#include <cstdio>
#include <cstring>

#if defined(DG_PS4_GNM)

#include <gnm.h>

#include "gnm_videoout_ps4.h"

#include <string>
#include <vector>

namespace dg {
namespace render {
namespace {

constexpr uint32_t kMaxBuffers = 2;
constexpr uint32_t kCmdBufferBytes = GNM_INDIRECT_BUFFER_MAX_BYTESIZE;

void set_err(char* err, size_t err_size, const char* msg) {
    if (err && err_size) {
        std::snprintf(err, err_size, "%s", msg);
    }
}

bool read_binary_file(const char* path, std::vector<uint8_t>* out) {
    std::FILE* file = std::fopen(path, "rb");
    if (!file) {
        return false;
    }
    if (std::fseek(file, 0, SEEK_END) != 0) {
        std::fclose(file);
        return false;
    }
    const long length = std::ftell(file);
    if (length <= 0) {
        std::fclose(file);
        return false;
    }
    std::fseek(file, 0, SEEK_SET);
    out->resize(static_cast<size_t>(length));
    const size_t got = std::fread(out->data(), 1, out->size(), file);
    std::fclose(file);
    return got == out->size();
}

struct GnmStage {
    GnmDirectMemory header_mem = {};
    GnmDirectMemory code_mem = {};
    GnmVsShader* vs = nullptr;
    GnmPsShader* ps = nullptr;
    bool loaded = false;
};

void release_direct(GnmDirectMemory* memory) {
    if (memory && (memory->mapped || memory->allocated)) {
        sceGnmDirectMemoryRelease(memory);
    }
    if (memory) {
        std::memset(memory, 0, sizeof(*memory));
    }
}

void release_stage(GnmStage* stage) {
    release_direct(&stage->header_mem);
    release_direct(&stage->code_mem);
    stage->vs = nullptr;
    stage->ps = nullptr;
    stage->loaded = false;
}

bool load_stage(const char* path, bool vertex, GnmStage* out, char* err, size_t err_size) {
    std::vector<uint8_t> blob;
    if (!read_binary_file(path, &blob)) {
        std::snprintf(err, err_size, "GNM: cannot read shader binary %s", path);
        return false;
    }

    GnmShaderMetadata meta;
    std::memset(&meta, 0, sizeof(meta));
    GnmError ge = sceGnmShaderBinaryGetMetadata(blob.data(), blob.size(), &meta);
    if (ge != GNM_ERROR_OK) {
        std::snprintf(err, err_size, "GNM: %s is not a valid shader binary (%d)", path,
                      static_cast<int>(ge));
        return false;
    }
    const GnmShaderType want = vertex ? GNM_SHADER_VERTEX : GNM_SHADER_PIXEL;
    if (meta.type != want || !meta.stage || meta.stagesize == 0 || !meta.shadercode ||
        meta.shadercodesize == 0) {
        std::snprintf(err, err_size, "GNM: %s has the wrong stage type or empty code", path);
        return false;
    }

    ge = sceGnmDirectMemoryAllocate(&out->header_mem, meta.stagesize, GNM_ALIGNMENT_SHADER_BYTES,
                                    GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
    if (ge != GNM_ERROR_OK) {
        std::snprintf(err, err_size, "GNM: stage header alloc failed (%d)", static_cast<int>(ge));
        return false;
    }
    std::memcpy(out->header_mem.mapped, meta.stage, meta.stagesize);

    ge = sceGnmDirectMemoryAllocate(&out->code_mem, meta.shadercodesize, GNM_ALIGNMENT_SHADER_BYTES,
                                    GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
    if (ge != GNM_ERROR_OK) {
        std::snprintf(err, err_size, "GNM: shader code alloc failed (%d)", static_cast<int>(ge));
        release_stage(out);
        return false;
    }
    std::memcpy(out->code_mem.mapped, meta.shadercode, meta.shadercodesize);

    if (vertex) {
        out->vs = static_cast<GnmVsShader*>(out->header_mem.mapped);
        sceGnmVsRegsSetAddress(&out->vs->registers, out->code_mem.mapped);
    } else {
        out->ps = static_cast<GnmPsShader*>(out->header_mem.mapped);
        sceGnmPsRegsSetAddress(&out->ps->registers, out->code_mem.mapped);
        // Same post-load fixup as PS4-OpenGNM/freegnm-examples loadpshaderwithcode().
        out->ps->registers.spibaryccntl = 0;
    }
    out->loaded = true;
    return true;
}

// GNM viewport for the canonical Vulkan-style clip space (y = -1 top).
// Positive scale.y maps NDC y = -1 to the first scanline; freegnm-examples
// uses a negative scale.y for the OpenGL-style y-up convention.
void setup_viewport_canonical(GnmCommandBuffer* cmd, uint32_t left, uint32_t top, uint32_t right,
                              uint32_t bottom) {
    const float width = static_cast<float>(right - left);
    const float height = static_cast<float>(bottom - top);
    GnmSetViewportInfo vp;
    std::memset(&vp, 0, sizeof(vp));
    vp.dmin = 0.0f;
    vp.dmax = 1.0f;
    vp.scale[0] = width * 0.5f;
    vp.scale[1] = height * 0.5f;
    vp.scale[2] = 0.5f;
    vp.offset[0] = static_cast<float>(left) + width * 0.5f;
    vp.offset[1] = static_cast<float>(top) + height * 0.5f;
    vp.offset[2] = 0.5f;
    sceGnmDrawCmdSetViewport(cmd, 0, &vp);

    GnmViewportTransformControl vt;
    std::memset(&vt, 0, sizeof(vt));
    vt.scalex = true;
    vt.offsetx = true;
    vt.scaley = true;
    vt.offsety = true;
    vt.scalez = true;
    vt.offsetz = true;
    vt.perspectivedividexy = false;
    vt.perspectivedividez = false;
    vt.invertw = true;
    sceGnmDrawCmdSetViewportTransformControl(cmd, &vt);
}

struct ClearDescSet {
    GnmBuffer buf;
};
static_assert(sizeof(ClearDescSet) == 0x10, "ClearDescSet must be one 16-byte GnmBuffer");

class GnmRenderer final : public IRenderer {
public:
    GnmRenderer() {
        caps_.backend_name = "ps4-gnm-opengnm";
        caps_.shader_model = "GLSL 450 -> SPIR-V -> opengnm-psbc .sb";
        caps_.color_space = "R8G8B8A8_SRGB render target, A8B8G8R8_SRGB scanout";
        caps_.max_texture_size = 4096;
        caps_.vsync_control = false;
        caps_.software_raster = false;
        caps_.supports_readback = false;
        stats_ = {};
        width_ = 0;
        height_ = 0;
        initialized_ = false;
        in_frame_ = false;
        cur_buffer_ = 0;
        vp_x_ = vp_y_ = vp_w_ = vp_h_ = 0;
        display_ = ps4::VideoOutDisplay{};
        display_.handle = -1;
        cmd_ = GnmCommandBuffer{};
        std::memset(&cmd_, 0, sizeof(cmd_));
    }

    Backend backend() const override { return Backend::Ps4Gnm; }
    const Capabilities& caps() const override { return caps_; }

    bool init(const InitDesc& desc, char* err, size_t err_size) override {
        if (initialized_) {
            set_err(err, err_size, "GNM backend already initialized");
            return false;
        }
        width_ = desc.width ? desc.width : kDefaultWidth;
        height_ = desc.height ? desc.height : kDefaultHeight;

        if (!ps4::videoout_open_tiled(&display_, static_cast<int32_t>(width_),
                                      static_cast<int32_t>(height_), 0, err, err_size)) {
            return false;
        }

        const GnmGpuMode gpu = sceGnmGpuMode();
        GpaSurfaceProperties props;
        std::memset(&props, 0, sizeof(props));
        const GpaError gerr =
            sceGpaFindOptimalSurface(&props, GPA_SURFACE_COLORDISPLAY, 32, 1, false, gpu);
        if (gerr != GPA_ERR_OK) {
            std::snprintf(err, err_size, "GNM: sceGpaFindOptimalSurface failed (%d)",
                          static_cast<int>(gerr));
            shutdown();
            return false;
        }

        for (uint32_t i = 0; i < kMaxBuffers; ++i) {
            uint64_t size = 0;
            uint32_t alignment = 0;
            GnmError ge = sceGnmRtCreateColorTarget(&rt_[i], nullptr, GNM_FMT_R8G8B8A8_SRGB, width_,
                                                    height_, 1, 1, 1, props.tilemode, gpu, &size,
                                                    &alignment);
            if (ge != GNM_ERROR_OK) {
                std::snprintf(err, err_size, "GNM: sceGnmRtCreateColorTarget(%u) failed (%d)", i,
                              static_cast<int>(ge));
                shutdown();
                return false;
            }
            ge = sceGnmDirectMemoryAllocate(&rt_mem_[i], size, alignment,
                                            GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
            if (ge != GNM_ERROR_OK) {
                std::snprintf(err, err_size, "GNM: render target alloc(%u) failed (%d)", i,
                              static_cast<int>(ge));
                shutdown();
                return false;
            }
            sceGnmRtSetBaseAddr(&rt_[i], rt_mem_[i].mapped);
            if (!ps4::videoout_register_tiled_rt(&display_, i, rt_mem_[i].mapped, width_, height_,
                                                 sceGnmRtGetPitch(&rt_[i]), err, err_size)) {
                shutdown();
                return false;
            }
        }

        GnmError ge = sceGnmDirectMemoryAllocate(&cmd_mem_, kCmdBufferBytes, 64 * 1024,
                                                 GNM_DIRECT_MEMORY_TYPE_WC_GARLIC,
                                                 GNM_PROT_CPU_GPU_RW);
        if (ge != GNM_ERROR_OK) {
            std::snprintf(err, err_size, "GNM: command buffer alloc failed (%d)",
                          static_cast<int>(ge));
            shutdown();
            return false;
        }
        cmd_ = sceGnmCmdInit(cmd_mem_.mapped, kCmdBufferBytes, nullptr, nullptr);
        sceGnmDrawCmdInitDefaultHardwareState(&cmd_);

        const std::string dir =
            (desc.shader_dir && desc.shader_dir[0]) ? desc.shader_dir : ".";
        if (!load_stage((dir + "/clear.frag.sb").c_str(), false, &clear_ps_, err, err_size) ||
            !load_stage((dir + "/tri_static.vert.sb").c_str(), true, &tri_vs_, err, err_size) ||
            !load_stage((dir + "/tri_static.frag.sb").c_str(), false, &tri_ps_, err, err_size)) {
            shutdown();
            return false;
        }

        vp_x_ = 0;
        vp_y_ = 0;
        vp_w_ = width_;
        vp_h_ = height_;
        stats_ = {};
        initialized_ = true;
        return true;
    }

    void shutdown() override {
        release_stage(&clear_ps_);
        release_stage(&tri_vs_);
        release_stage(&tri_ps_);
        release_direct(&cmd_mem_);
        for (uint32_t i = 0; i < kMaxBuffers; ++i) {
            release_direct(&rt_mem_[i]);
        }
        ps4::videoout_close(&display_);
        initialized_ = false;
        in_frame_ = false;
    }

    TextureHandle create_texture(const TextureDesc& /*desc*/) override {
        // M1 first-light pipeline is untextured. GNM 2D textures (Tsharp +
        // Ssharp descriptor user data + sceGpa tiling of uploaded pixels) are
        // milestone M2; see docs/ps4/renderer_plan.md.
        return TextureHandle{0};
    }

    void destroy_texture(TextureHandle /*handle*/) override {}

    bool begin_frame() override {
        if (!initialized_ || in_frame_) {
            return false;
        }
        in_frame_ = true;
        sceGnmCmdReset(&cmd_);
        stats_.triangles_drawn = 0;
        stats_.ui_quads_drawn = 0;
        vp_x_ = 0;
        vp_y_ = 0;
        vp_w_ = width_;
        vp_h_ = height_;
        return true;
    }

    void set_viewport(uint32_t x, uint32_t y, uint32_t width, uint32_t height) override {
        if (!initialized_ || width == 0 || height == 0) {
            return;
        }
        uint32_t x1 = x + width;
        uint32_t y1 = y + height;
        if (x1 > width_) x1 = width_;
        if (y1 > height_) y1 = height_;
        if (x >= x1 || y >= y1) {
            vp_w_ = 0;
            vp_h_ = 0;
            return;
        }
        vp_x_ = x;
        vp_y_ = y;
        vp_w_ = x1 - x;
        vp_h_ = y1 - y;
    }

    void clear(Color color) override {
        if (!in_frame_) {
            return;
        }
        GnmDbRenderControl db;
        std::memset(&db, 0, sizeof(db));
        GnmDepthStencilControl ds;
        std::memset(&ds, 0, sizeof(ds));
        ds.zfunc = GNM_DEPTH_COMPARE_NEVER;
        ds.stencilfunc = GNM_DEPTH_COMPARE_NEVER;
        ds.stencilbackfunc = GNM_DEPTH_COMPARE_NEVER;
        sceGnmDrawCmdSetDbRenderControl(&cmd_, &db);
        sceGnmDrawCmdSetDepthStencilControl(&cmd_, &ds);

        // Hardware-validated clear recipe from freegnm-examples clearcolortarget:
        // embedded fullscreen VS + clear.frag.sb + vec4 clear color at PS user data 0.
        sceGnmDrawCmdSetEmbeddedVsShader(&cmd_, GNM_EMBEDDED_VSH_FULLSCREEN, 0);
        sceGnmDrawCmdSetPsShader(&cmd_, &clear_ps_.ps->registers);
        float* colorbuf =
            static_cast<float*>(sceGnmCmdAllocInside(&cmd_, sizeof(float) * 4, 4));
        ClearDescSet* descset = static_cast<ClearDescSet*>(
            sceGnmCmdAllocInside(&cmd_, sizeof(ClearDescSet), 4));
        if (!colorbuf || !descset) {
            return;
        }
        colorbuf[0] = color.r;
        colorbuf[1] = color.g;
        colorbuf[2] = color.b;
        colorbuf[3] = color.a;
        descset->buf = sceGnmCreateConstBuffer(colorbuf, sizeof(float) * 4);
        sceGnmDrawCmdSetPointerUserData(&cmd_, GNM_STAGE_PS, 0, descset);

        setup_viewport_canonical(&cmd_, 0, 0, width_, height_);
        sceGnmDrawCmdSetRenderTarget(&cmd_, 0, &rt_[cur_buffer_]);
        sceGnmDrawCmdSetRenderTargetMask(&cmd_, 0xf);
        sceGnmDrawCmdSetPrimitiveType(&cmd_, GNM_PT_RECTLIST);
        sceGnmDrawCmdDrawIndexAuto(&cmd_, 3);
    }

    void draw_triangle(const TriangleDraw& /*draw*/) override {
        if (!in_frame_ || vp_w_ == 0 || vp_h_ == 0) {
            return;
        }
        // M1 uses the static vertex-pull shader pair (tri_static.*.sb) proven by
        // PS4-OpenGNM/opengnm-psbc; the vertices in `draw` are not consumed
        // until the M2 descriptor-set/fetch-shader pipeline exists.
        GnmPrimitiveSetup ps;
        std::memset(&ps, 0, sizeof(ps));
        ps.cullmode = GNM_CULL_NONE;
        ps.frontface = GNM_FACE_CCW;
        ps.frontmode = GNM_FILL_SOLID;
        ps.backmode = GNM_FILL_SOLID;
        ps.provokemode = GNM_PROVOKINGVTX_FIRST;
        ps.perspectivecorrectiondisable = false;
        sceGnmDrawCmdSetPrimitiveSetup(&cmd_, &ps);

        sceGnmDrawCmdSetRenderTarget(&cmd_, 0, &rt_[cur_buffer_]);
        sceGnmDrawCmdSetRenderTargetMask(&cmd_, 0xf);
        setup_viewport_canonical(&cmd_, vp_x_, vp_y_, vp_x_ + vp_w_, vp_y_ + vp_h_);

        sceGnmDrawCmdSetVsShader(&cmd_, &tri_vs_.vs->registers, 0);
        sceGnmDrawCmdSetPsShader(&cmd_, &tri_ps_.ps->registers);
        sceGnmDrawCmdSetPsInputUsage(&cmd_, sceGnmVsShaderExportSemanticTable(tri_vs_.vs),
                                     tri_vs_.vs->numexportsemantics,
                                     sceGnmPsShaderInputSemanticTable(tri_ps_.ps),
                                     tri_ps_.ps->numinputsemantics);
        sceGnmDrawCmdSetPrimitiveType(&cmd_, GNM_PT_TRILIST);
        sceGnmDrawCmdDrawIndexAuto(&cmd_, 3);
        stats_.triangles_drawn++;
    }

    void draw_ui_quad(const UiQuadDraw& /*draw*/) override {
        // M2: rectlist quad + SRC_ALPHA/ONE_MINUS_SRC_ALPHA blend control +
        // pixel-space ortho transform + Tsharp/Ssharp descriptor set.
    }

    bool end_frame() override {
        if (!in_frame_) {
            return false;
        }
        in_frame_ = false;
        void* dcb_address = cmd_.beginptr;
        uint32_t dcb_size =
            static_cast<uint32_t>((cmd_.cmdptr - cmd_.beginptr) * sizeof(uint32_t));
        const int32_t res = sceGnmSubmitAndFlipCommandBuffers(
            1, &dcb_address, &dcb_size, nullptr, nullptr,
            static_cast<uint32_t>(display_.handle), cur_buffer_, 1 /* VSYNC */,
            static_cast<int64_t>(stats_.frame_index));
        if (res != 0) {
            stats_.flips_skipped++;
            return false;
        }
        char wait_err[128];
        wait_err[0] = '\0';
        if (!ps4::videoout_wait_flip(&display_, 0, wait_err, sizeof(wait_err))) {
            stats_.flips_skipped++;
            return false;
        }
        const int submit_done = sceGnmSubmitDone();
        if (submit_done != 0) {
            stats_.flips_skipped++;
            return false;
        }
        stats_.frame_index++;
        stats_.frames_presented++;
        cur_buffer_ = (cur_buffer_ + 1) % kMaxBuffers;
        return true;
    }

    bool wait_frame(uint32_t /*timeout_us*/) override {
        // end_frame() already waited for the flip event; nothing left to pace.
        return initialized_;
    }

    bool readback_rgba8(uint8_t* /*dst*/, size_t /*dst_size*/, uint32_t* /*out_w*/,
                        uint32_t* /*out_h*/) override {
        // Tiled render targets would need sceGpa detiling; use the software
        // backend or RADV host readback for golden image comparison.
        return false;
    }

    const FrameStats& stats() const override { return stats_; }

private:
    Capabilities caps_;
    FrameStats stats_;
    uint32_t width_;
    uint32_t height_;
    bool initialized_;
    bool in_frame_;
    uint32_t cur_buffer_;
    uint32_t vp_x_, vp_y_, vp_w_, vp_h_;
    ps4::VideoOutDisplay display_;
    GnmDirectMemory rt_mem_[kMaxBuffers];
    GnmRenderTarget rt_[kMaxBuffers];
    GnmDirectMemory cmd_mem_;
    GnmCommandBuffer cmd_;
    GnmStage clear_ps_;
    GnmStage tri_vs_;
    GnmStage tri_ps_;
};

}  // namespace

IRenderer* create_ps4_gnm_renderer() { return new GnmRenderer(); }

}  // namespace render
}  // namespace dg

#else  // !DG_PS4_GNM

namespace dg {
namespace render {
namespace {

class GnmStubRenderer final : public IRenderer {
public:
    GnmStubRenderer() {
        caps_.backend_name = "ps4-gnm-opengnm (host stub)";
        caps_.shader_model = "n/a on host build";
        caps_.color_space = "n/a";
        caps_.max_texture_size = 0;
        caps_.vsync_control = false;
        caps_.software_raster = false;
        caps_.supports_readback = false;
        stats_ = {};
    }
    Backend backend() const override { return Backend::Ps4Gnm; }
    const Capabilities& caps() const override { return caps_; }
    bool init(const InitDesc&, char* err, size_t err_size) override {
        std::snprintf(err, err_size,
                      "PS4 GNM backend requires a PS4 build (-DDG_PS4_GNM with OpenGNM headers "
                      "and libopengnm); this is the host stub");
        return false;
    }
    void shutdown() override {}
    TextureHandle create_texture(const TextureDesc&) override { return TextureHandle{0}; }
    void destroy_texture(TextureHandle) override {}
    bool begin_frame() override { return false; }
    void set_viewport(uint32_t, uint32_t, uint32_t, uint32_t) override {}
    void clear(Color) override {}
    void draw_triangle(const TriangleDraw&) override {}
    void draw_ui_quad(const UiQuadDraw&) override {}
    bool end_frame() override { return false; }
    bool wait_frame(uint32_t) override { return false; }
    bool readback_rgba8(uint8_t*, size_t, uint32_t*, uint32_t*) override { return false; }
    const FrameStats& stats() const override { return stats_; }

private:
    Capabilities caps_;
    FrameStats stats_;
};

}  // namespace

IRenderer* create_ps4_gnm_renderer() { return new GnmStubRenderer(); }

}  // namespace render
}  // namespace dg

#endif  // DG_PS4_GNM
