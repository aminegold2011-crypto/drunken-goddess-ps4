// Real PS4 GNM 3D scene sink (OpenGNM + OpenOrbis) for task p23.
//
// Built only when DG_PS4_GNM is defined; otherwise this translation unit
// provides the nullptr factory so host builds still compile and link.
//
// Pipeline recipe (transcribed from PS4-OpenGNM/freegnm-examples
// gltf_src_main.c / gltf_src_pass_model.c / shared_src_misc.c and the OpenGNM
// headers, mirroring the proven 2D device in ps4_gnm_device_ps4.cpp):
//
//   Init:    videoout_open_tiled + three tiled R8G8B8A8_SRGB render targets
//            (sceGpaFindOptimalSurface COLOURDISPLAY, 32bpp) + one
//            GNM_Z_32_FLOAT depth render target (sceGpaFindOptimalSurface
//            DEPTH, 32bpp). Shader stages loaded from .sb via
//            sceGnmShaderBinaryGetMetadata into garlic direct memory; fetch
//            shaders built from the VS semantic tables.
//   Clear:   embedded fullscreen VS + clear.frag.sb: colour (render target
//            mask 0xf) then depth (mask 0, depth clear value, depth RT bound),
//            followed by EOP label write + WAIT_REG_MEM + WAIT_GRAPHICS_WRITE
//            (ACQUIRE CB0 | DB) exactly like gltf_src_main.c.
//   Model:   six interleaved Gnm3DVertex streams (64-byte stride, offsets
//            0/12/24/32/48/52) bound at VS user data slot 2; 160-byte
//            Gnm3DConstants buffer inside the DCB pointed to by a 0x10-byte
//            VS descriptor at VS slot 6 and a 0x40-byte PS descriptor
//            { GnmTexture, GnmSampler, GnmBuffer } at PS slot 0; indexed
//            GNM_PT_TRILIST draw (GNM_INDEX_32) with per-draw primitive setup,
//            blend, depth/stencil control, viewport + guard bands.
//   Overlay: dg_2d.vert/frag.sb with 6 copied Gnm2DVertex quads (canonical NDC
//            y-down viewport), alpha blend, depth test/write off, 0x30-byte
//            { T#, S# } PS descriptor.
//   Present: sceGnmFlushGarlic -> sceGnmSubmitAndFlipCommandBuffers ->
//            sceGnmSubmitDone + flip-queue drain (same as the 2D device).
//
// NOT VERIFIED ON PS4 HARDWARE: syntax-checked against the OpenGNM headers on
// the host and cross-compiled in CI; no ELF from this task has run on a
// console (see reports/tasks/p23.md).
#if defined(_MSC_VER) && !defined(_CRT_SECURE_NO_WARNINGS)
#define _CRT_SECURE_NO_WARNINGS
#endif

#include "render/ps4/gnm_scene3d_ps4.h"

#if defined(DG_PS4_GNM)

#include <gnm.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

#include "render/ps4/gnm_videoout_ps4.h"
#include "render/ps4/ps4_gnm_device.h"

// Provided by libSceGnmDriver.sprx; declared locally so this file also
// syntax-checks with only the OpenGNM headers on a host.
extern "C" void sceGnmFlushGarlic(void);

namespace dg::render::scene3d {
namespace {

using ps4::VideoOutDisplay;

constexpr std::uint32_t kMaxBuffers = kGnmMaxPresentationBuffers;
constexpr std::uint32_t kCmdBufferBytes = GNM_INDIRECT_BUFFER_MAX_BYTESIZE;
constexpr std::int32_t kFlipWaitTimeoutUs = 500000;      // 500 ms
constexpr std::int32_t kTeardownFlipTimeoutUs = 200000;  // 200 ms
constexpr std::uint32_t kMaxGnmDimension = 16384;        // GNM fields are 14-bit
constexpr std::uint64_t kMeshMemoryAlign = 256;
constexpr std::uint64_t kTextureMemoryAlign = 256;

bool fail(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
  return false;
}

void release_direct(GnmDirectMemory* memory) {
  if (memory == nullptr) {
    return;
  }
  if (memory->mapped || memory->allocated) {
    sceGnmDirectMemoryRelease(memory);
  }
  std::memset(memory, 0, sizeof(*memory));
}

bool read_binary_file(const std::string& path, std::vector<std::uint8_t>* out) {
  std::FILE* file = std::fopen(path.c_str(), "rb");
  if (file == nullptr) {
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
  out->resize(static_cast<std::size_t>(length));
  const std::size_t got = std::fread(out->data(), 1, out->size(), file);
  std::fclose(file);
  return got == out->size();
}

std::uint64_t pow2_ceil(std::uint64_t value) {
  std::uint64_t out = 256;
  while (out < value && out < (std::uint64_t{1} << 62)) {
    out <<= 1;
  }
  return out;
}

// ---------------------------------------------------------------------------
// Shader stages + fetch shaders (same loading path as ps4_gnm_device_ps4.cpp)
// ---------------------------------------------------------------------------
struct Stage {
  GnmDirectMemory header_mem{};
  GnmDirectMemory code_mem{};
  GnmVsShader* vs = nullptr;
  GnmPsShader* ps = nullptr;
  bool loaded = false;
};

void release_stage(Stage* stage) {
  release_direct(&stage->header_mem);
  release_direct(&stage->code_mem);
  stage->vs = nullptr;
  stage->ps = nullptr;
  stage->loaded = false;
}

bool load_stage(const std::string& path, bool vertex, Stage* out, std::string* error) {
  std::vector<std::uint8_t> blob;
  if (!read_binary_file(path, &blob)) {
    return fail(error, "gnm scene3d: cannot read shader binary " + path);
  }
  GnmShaderMetadata meta;
  std::memset(&meta, 0, sizeof(meta));
  GnmError ge = sceGnmShaderBinaryGetMetadata(blob.data(), blob.size(), &meta);
  if (ge != GNM_ERROR_OK) {
    return fail(error, "gnm scene3d: " + path + " is not a valid shader binary (" +
                           std::to_string(static_cast<int>(ge)) + ")");
  }
  const GnmShaderType want = vertex ? GNM_SHADER_VERTEX : GNM_SHADER_PIXEL;
  if (meta.type != want || meta.stage == nullptr || meta.stagesize == 0 ||
      meta.shadercode == nullptr || meta.shadercodesize == 0) {
    return fail(error, "gnm scene3d: " + path + " has the wrong stage type or empty code");
  }
  ge = sceGnmDirectMemoryAllocate(&out->header_mem, meta.stagesize, GNM_ALIGNMENT_SHADER_BYTES,
                                  GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
  if (ge != GNM_ERROR_OK) {
    return fail(error, "gnm scene3d: stage header allocation failed (" +
                           std::to_string(static_cast<int>(ge)) + ")");
  }
  std::memcpy(out->header_mem.mapped, meta.stage, meta.stagesize);

  ge = sceGnmDirectMemoryAllocate(&out->code_mem, meta.shadercodesize, GNM_ALIGNMENT_SHADER_BYTES,
                                  GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
  if (ge != GNM_ERROR_OK) {
    release_stage(out);
    return fail(error, "gnm scene3d: shader code allocation failed (" +
                           std::to_string(static_cast<int>(ge)) + ")");
  }
  std::memcpy(out->code_mem.mapped, meta.shadercode, meta.shadercodesize);

  if (vertex) {
    out->vs = static_cast<GnmVsShader*>(out->header_mem.mapped);
    sceGnmVsRegsSetAddress(&out->vs->registers, out->code_mem.mapped);
  } else {
    out->ps = static_cast<GnmPsShader*>(out->header_mem.mapped);
    sceGnmPsRegsSetAddress(&out->ps->registers, out->code_mem.mapped);
    // Same post-load fixup as ps4_gnm_device_ps4.cpp / freegnm loadpshaderwithcode().
    out->ps->registers.spibaryccntl = 0;
  }
  out->loaded = true;
  return true;
}

bool create_fetch_shader(Stage* vs_stage, GnmDirectMemory* fetch_mem, std::string* error) {
  GnmFetchShaderCreateInfo fetchci;
  std::memset(&fetchci, 0, sizeof(fetchci));
  fetchci.regs = &vs_stage->vs->registers;
  fetchci.vtxinputs = sceGnmVsShaderInputSemanticTable(vs_stage->vs);
  fetchci.numvtxinputs = vs_stage->vs->numinputsemantics;
  fetchci.inputusages = sceGnmVsShaderInputUsageSlotTable(vs_stage->vs);
  fetchci.numinputusages = vs_stage->vs->common.numinputusageslots;

  std::uint32_t fetchsize = 0;
  GnmError ge = sceGnmFetchShaderCalcSize(&fetchsize, &fetchci);
  if (ge != GNM_ERROR_OK || fetchsize == 0) {
    return fail(error, "gnm scene3d: sceGnmFetchShaderCalcSize failed (" +
                           std::to_string(static_cast<int>(ge)) + ")");
  }
  ge = sceGnmDirectMemoryAllocate(fetch_mem, fetchsize, GNM_ALIGNMENT_SHADER_BYTES,
                                  GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
  if (ge != GNM_ERROR_OK) {
    return fail(error, "gnm scene3d: fetch shader allocation failed (" +
                           std::to_string(static_cast<int>(ge)) + ")");
  }
  GnmFetchShaderResults fetchres;
  std::memset(&fetchres, 0, sizeof(fetchres));
  ge = sceGnmCreateFetchShader(fetch_mem->mapped, fetchsize, &fetchci, &fetchres);
  if (ge != GNM_ERROR_OK) {
    return fail(error, "gnm scene3d: sceGnmCreateFetchShader failed (" +
                           std::to_string(static_cast<int>(ge)) + ")");
  }
  sceGnmVsRegsSetFetchShaderModifier(&vs_stage->vs->registers, &fetchres);
  return true;
}

// ---------------------------------------------------------------------------
// State mapping from the host-testable Gnm3DPipelineState to GNM controls
// ---------------------------------------------------------------------------
GnmFilter filter_to_gnm(Gnm3DFilterMode mode) {
  return mode == Gnm3DFilterMode::Point ? GNM_FILTER_POINT : GNM_FILTER_BILINEAR;
}

GnmTexClamp wrap_to_gnm(Gnm3DWrapMode mode) {
  return mode == Gnm3DWrapMode::Repeat ? GNM_TEX_CLAMP_WRAP : GNM_TEX_CLAMP_CLAMP_LAST_TEXEL;
}

GnmBlendOp blend_factor_to_gnm(Gnm3DBlendFactor factor) {
  switch (factor) {
    case Gnm3DBlendFactor::Zero:
      return GNM_BLEND_ZERO;
    case Gnm3DBlendFactor::One:
      return GNM_BLEND_ONE;
    case Gnm3DBlendFactor::SrcAlpha:
      return GNM_BLEND_SRC_ALPHA;
    case Gnm3DBlendFactor::OneMinusSrcAlpha:
      return GNM_BLEND_ONE_MINUS_SRC_ALPHA;
  }
  return GNM_BLEND_ONE;
}

GnmCombFunc blend_func_to_gnm(Gnm3DBlendFunc func) {
  switch (func) {
    case Gnm3DBlendFunc::Add:
      return GNM_COMB_DST_PLUS_SRC;
  }
  return GNM_COMB_DST_PLUS_SRC;
}

GnmDepthCompare depth_compare_to_gnm(Gnm3DDepthCompare compare) {
  switch (compare) {
    case Gnm3DDepthCompare::Never:
      return GNM_DEPTH_COMPARE_NEVER;
    case Gnm3DDepthCompare::Less:
      return GNM_DEPTH_COMPARE_LESS;
    case Gnm3DDepthCompare::Always:
      return GNM_DEPTH_COMPARE_ALWAYS;
  }
  return GNM_DEPTH_COMPARE_ALWAYS;
}

GnmCullMode cull_to_gnm(Gnm3DCullMode mode) {
  switch (mode) {
    case Gnm3DCullMode::None:
      return GNM_CULL_NONE;
    case Gnm3DCullMode::Back:
      return GNM_CULL_BACK;
    case Gnm3DCullMode::Front:
      return GNM_CULL_FRONT;
  }
  return GNM_CULL_NONE;
}

GnmBlendControl blend_control_for(const Gnm3DBlendState& state) {
  GnmBlendControl ctrl;
  std::memset(&ctrl, 0, sizeof(ctrl));
  ctrl.blendenabled = state.enabled;
  ctrl.colorfunc = blend_func_to_gnm(state.color_func);
  ctrl.colorsrcmult = blend_factor_to_gnm(state.color_src);
  ctrl.colordstmult = blend_factor_to_gnm(state.color_dst);
  ctrl.alphafunc = blend_func_to_gnm(state.alpha_func);
  ctrl.alphasrcmult = blend_factor_to_gnm(state.alpha_src);
  ctrl.alphadstmult = blend_factor_to_gnm(state.alpha_dst);
  ctrl.separatealphaenable = state.separate_alpha;
  return ctrl;
}

GnmSampler sampler_for(const Gnm3DSamplerState& state) {
  GnmSampler sampler;
  std::memset(&sampler, 0, sizeof(sampler));
  sampler.clampx = wrap_to_gnm(state.wrap_x);
  sampler.clampy = wrap_to_gnm(state.wrap_y);
  sampler.xyminfilter = filter_to_gnm(state.min_filter);
  sampler.xymagfilter = filter_to_gnm(state.mag_filter);
  sampler.mipfilter = GNM_MIPFILTER_POINT;
  sampler.zfilter = GNM_ZFILTER_POINT;
  sampler.minlod = 0;
  sampler.maxlod = 0xfff;
  return sampler;
}

GnmPrimitiveSetup primitive_setup_for(const Gnm3DPipelineState& state) {
  GnmPrimitiveSetup setup;
  std::memset(&setup, 0, sizeof(setup));
  setup.cullmode = cull_to_gnm(state.cull);
  setup.frontface = state.frontface_ccw ? GNM_FACE_CCW : GNM_FACE_CW;
  setup.frontmode = GNM_FILL_SOLID;
  setup.backmode = GNM_FILL_SOLID;
  setup.provokemode = GNM_PROVOKINGVTX_FIRST;
  setup.perspectivecorrectiondisable = false;
  return setup;
}

GnmDepthStencilControl depth_stencil_for(const Gnm3DPipelineState& state) {
  GnmDepthStencilControl ctrl;
  std::memset(&ctrl, 0, sizeof(ctrl));
  ctrl.zwrite = state.depth_write;
  ctrl.zfunc = depth_compare_to_gnm(state.depth_compare);
  ctrl.stencilfunc = GNM_DEPTH_COMPARE_NEVER;
  ctrl.stencilbackfunc = GNM_DEPTH_COMPARE_NEVER;
  ctrl.separatestencilenable = false;
  ctrl.depthenable = state.depth_test;
  ctrl.stencilenable = false;
  ctrl.depthboundsenable = false;
  return ctrl;
}

// Viewport + transform control + scissor + HW screen offset + guard bands
// (freegnm-examples shared_src_misc.c setupviewport). y_down=false maps
// clip-space +y to the top scanline (OpenGL-style 3D projection, zscale 0.5 /
// zoffset 0.5 maps NDC z -1..1 to depth 0..1); y_down=true is the canonical
// y-down 2D NDC used by dg_2d.vert.glsl overlays and the clear passes.
void setup_viewport(GnmCommandBuffer* cmd, std::uint32_t left, std::uint32_t top,
                    std::uint32_t right, std::uint32_t bottom, bool y_down, float zscale,
                    float zoffset) {
  const float width = static_cast<float>(right - left);
  const float height = static_cast<float>(bottom - top);
  GnmSetViewportInfo vp;
  std::memset(&vp, 0, sizeof(vp));
  vp.dmin = 0.0f;
  vp.dmax = 1.0f;
  vp.scale[0] = width * 0.5f;
  vp.scale[1] = (y_down ? height : -height) * 0.5f;
  vp.scale[2] = zscale;
  vp.offset[0] = static_cast<float>(left) + width * 0.5f;
  vp.offset[1] = static_cast<float>(top) + height * 0.5f;
  vp.offset[2] = zoffset;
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

  sceGnmDrawCmdSetScreenScissor(cmd, static_cast<std::int32_t>(left),
                                static_cast<std::int32_t>(top),
                                static_cast<std::int32_t>(right),
                                static_cast<std::int32_t>(bottom));

  const int hwoffsetx =
      std::min(508, static_cast<int>(std::floor(vp.offset[0] / 16.0f + 0.5f))) & ~0x3;
  const int hwoffsety =
      std::min(508, static_cast<int>(std::floor(vp.offset[1] / 16.0f + 0.5f))) & ~0x3;
  sceGnmDrawCmdSetHwScreenOffset(cmd, static_cast<std::uint32_t>(hwoffsetx),
                                 static_cast<std::uint32_t>(hwoffsety));

  const float hwmin = -(static_cast<float>(1 << 23)) / static_cast<float>(1 << 8);
  const float hwmax = static_cast<float>((1 << 23) - 1) / static_cast<float>(1 << 8);
  const float asx = std::fabs(vp.scale[0]);
  const float asy = std::fabs(vp.scale[1]);
  const float gbmaxx =
      std::min(hwmax - asx - vp.offset[0] + hwoffsetx * 16.0f,
               -asx + vp.offset[0] - hwoffsetx * 16.0f - hwmin);
  const float gbmaxy =
      std::min(hwmax - asy - vp.offset[1] + hwoffsety * 16.0f,
               -asy + vp.offset[1] - hwoffsety * 16.0f - hwmin);
  const float gbhorz = gbmaxx / asx;
  const float gbvert = gbmaxy / asy;
  sceGnmDrawCmdSetGuardBands(cmd, gbhorz, gbvert, 1.0f, 1.0f);
}

// ---------------------------------------------------------------------------
// Descriptor-set layouts (sizes/offsets match PSBC's resource layout)
// ---------------------------------------------------------------------------
struct ClearDescSet {
  GnmBuffer buf;  // 16-byte vec4 clear colour at PS slot 0
};
static_assert(sizeof(ClearDescSet) == 0x10, "ClearDescSet must be 0x10 bytes");

struct VsConstDescSet {
  GnmBuffer constbuf;  // Scene3DConstants at VS slot 6 / binding 0
};
static_assert(sizeof(VsConstDescSet) == 0x10, "VsConstDescSet must be 0x10 bytes");

struct PsSceneDescSet {
  GnmTexture texture;   // sampler2D at binding 0
  GnmSampler sampler;
  GnmBuffer constbuf;   // Scene3DConstants at binding 12 (offset 0x30)
};
static_assert(sizeof(PsSceneDescSet) == 0x40, "PsSceneDescSet must be 0x40 bytes");

struct PsOverlayDescSet {
  GnmTexture texture;  // sampler2D at binding 0
  GnmSampler sampler;
};
static_assert(sizeof(PsOverlayDescSet) == 0x30, "PsOverlayDescSet must be 0x30 bytes");

// ---------------------------------------------------------------------------
// Resident resources
// ---------------------------------------------------------------------------
struct MeshResource {
  GnmDirectMemory vertex_mem{};
  GnmDirectMemory index_mem{};
  GnmBuffer vertbufs[6]{};
  std::uint32_t vertex_count = 0;
  std::uint32_t index_count = 0;
};

void release_mesh(MeshResource* mesh) {
  release_direct(&mesh->vertex_mem);
  release_direct(&mesh->index_mem);
  std::memset(mesh->vertbufs, 0, sizeof(mesh->vertbufs));
  mesh->vertex_count = 0;
  mesh->index_count = 0;
}

struct TextureResource {
  GnmDirectMemory mem{};
  GnmTexture texture{};
  std::uint32_t width = 0;
  std::uint32_t height = 0;
};

void release_texture(TextureResource* res) {
  release_direct(&res->mem);
  std::memset(&res->texture, 0, sizeof(res->texture));
  res->width = 0;
  res->height = 0;
}

bool create_linear_texture(std::uint32_t width, std::uint32_t height, const std::uint8_t* pixels,
                           std::size_t bytes, TextureResource* out, std::string* error) {
  if (width == 0 || height == 0 || width > kMaxGnmDimension || height > kMaxGnmDimension) {
    return fail(error, "gnm scene3d: invalid texture dimensions");
  }
  const std::uint64_t expected = static_cast<std::uint64_t>(width) * height * 4u;
  if (pixels == nullptr || bytes != expected) {
    return fail(error, "gnm scene3d: texture upload must provide width*height*4 RGBA8 bytes");
  }
  GnmTextureCreateInfo ci;
  std::memset(&ci, 0, sizeof(ci));
  ci.format = GNM_FMT_R8G8B8A8_UNORM;
  ci.texturetype = GNM_TEXTURE_2D;
  ci.width = width;
  ci.height = height;
  ci.depth = 1;
  ci.pitch = width;
  ci.nummiplevels = 1;
  ci.numslices = 1;
  ci.numfragments = 1;
  ci.tilemodehint = GNM_TM_DISPLAY_LINEAR_GENERAL;
  ci.mingpumode = GNM_GPU_BASE;

  GnmError ge = sceGnmCreateTexture(&out->texture, &ci);
  if (ge != GNM_ERROR_OK) {
    return fail(error, "gnm scene3d: sceGnmCreateTexture failed (" +
                           std::to_string(static_cast<int>(ge)) + ")");
  }
  std::uint64_t tex_size = 0;
  std::uint32_t tex_align = 0;
  ge = sceGnmTexCalcByteSize(&tex_size, &tex_align, &out->texture);
  if (ge != GNM_ERROR_OK || tex_size < expected) {
    return fail(error, "gnm scene3d: sceGnmTexCalcByteSize failed (" +
                           std::to_string(static_cast<int>(ge)) + ")");
  }
  const std::uint64_t alloc_align =
      pow2_ceil(std::max<std::uint64_t>(tex_align, kTextureMemoryAlign));
  ge = sceGnmDirectMemoryAllocate(&out->mem, tex_size, alloc_align,
                                  GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
  if (ge != GNM_ERROR_OK) {
    return fail(error, "gnm scene3d: texture allocation failed (" +
                           std::to_string(static_cast<int>(ge)) + ")");
  }
  // GNM_TM_DISPLAY_LINEAR_GENERAL with pitch == width is a flat RGBA8 copy.
  std::memcpy(out->mem.mapped, pixels, bytes);
  sceGnmTexSetBaseAddress(&out->texture, out->mem.mapped);
  sceGnmTexSetMemoryType(&out->texture, GNM_MEMORY_READONLY, false);
  out->width = width;
  out->height = height;
  return true;
}

// ---------------------------------------------------------------------------
// GnmScene3DSink implementation
// ---------------------------------------------------------------------------
class GnmScene3DSinkImpl final : public GnmScene3DSink {
 public:
  GnmScene3DSinkImpl() {
    display_.handle = -1;
    display_.flip_queue = 0;
    display_.registered_buffers = 0;
  }

  ~GnmScene3DSinkImpl() override { shutdown(); }

  bool initialize(const GnmScene3DDeviceConfig& config, std::string* error) {
    if (initialized_) {
      return fail(error, "gnm scene3d: sink is already initialized");
    }
    if (config.width == 0 || config.height == 0 || config.width > kMaxGnmDimension ||
        config.height > kMaxGnmDimension) {
      return fail(error, "gnm scene3d: invalid framebuffer dimensions");
    }
    if (config.max_pending_flips == 0 || config.max_pending_flips >= kMaxBuffers) {
      return fail(error, "gnm scene3d: max_pending_flips must be in 1..2");
    }
    if (config.shader_dir.empty()) {
      return fail(error, "gnm scene3d: shader_dir is empty");
    }

    config_ = config;
    width_ = config.width;
    height_ = config.height;
    flip_state_ = GnmFlipQueueState{};
    flip_state_.buffer_count = kMaxBuffers;
    flip_state_.max_pending_flips = config.max_pending_flips;
    in_frame_ = false;

    if (!create_targets_display(error)) {
      shutdown();
      return false;
    }

    GnmError ge = sceGnmDirectMemoryAllocate(&cmd_mem_, kCmdBufferBytes, 64 * 1024,
                                             GNM_DIRECT_MEMORY_TYPE_WC_GARLIC,
                                             GNM_PROT_CPU_GPU_RW);
    if (ge != GNM_ERROR_OK) {
      fail(error, "gnm scene3d: command buffer allocation failed (" +
                      std::to_string(static_cast<int>(ge)) + ")");
      shutdown();
      return false;
    }
    cmd_ = sceGnmCmdInit(cmd_mem_.mapped, kCmdBufferBytes, nullptr, nullptr);

    ge = sceGnmDirectMemoryAllocate(&label_mem_, 64, 64, GNM_DIRECT_MEMORY_TYPE_WC_GARLIC,
                                    GNM_PROT_CPU_GPU_RW);
    if (ge != GNM_ERROR_OK) {
      fail(error, "gnm scene3d: sync label allocation failed (" +
                      std::to_string(static_cast<int>(ge)) + ")");
      shutdown();
      return false;
    }

    const std::string& dir = config.shader_dir;
    if (!load_stage(dir + "/clear.frag.sb", false, &clear_ps_, error) ||
        !load_stage(dir + "/dg_scene3d.vert.sb", true, &scene_vs_, error) ||
        !load_stage(dir + "/dg_scene3d.frag.sb", false, &scene_ps_, error) ||
        !load_stage(dir + "/dg_2d.vert.sb", true, &ui_vs_, error) ||
        !load_stage(dir + "/dg_2d.frag.sb", false, &ui_ps_, error) ||
        !create_fetch_shader(&scene_vs_, &scene_fetch_, error) ||
        !create_fetch_shader(&ui_vs_, &ui_fetch_, error)) {
      shutdown();
      return false;
    }

    const std::uint8_t white[4] = {255u, 255u, 255u, 255u};
    if (!create_linear_texture(1, 1, white, sizeof(white), &fallback_, error)) {
      shutdown();
      return false;
    }

    initialized_ = true;
    return true;
  }

  void shutdown() {
    for (auto& entry : meshes_) {
      release_mesh(&entry.second);
    }
    meshes_.clear();
    for (auto& entry : textures_) {
      release_texture(&entry.second);
    }
    textures_.clear();
    release_texture(&fallback_);
    release_stage(&clear_ps_);
    release_stage(&scene_vs_);
    release_stage(&scene_ps_);
    release_stage(&ui_vs_);
    release_stage(&ui_ps_);
    release_direct(&scene_fetch_);
    release_direct(&ui_fetch_);
    release_direct(&label_mem_);
    release_direct(&cmd_mem_);
    wait_all_flips_best_effort();
    destroy_targets();
    initialized_ = false;
    in_frame_ = false;
    flip_state_ = GnmFlipQueueState{};
    flip_state_.buffer_count = kMaxBuffers;
  }

  bool begin_frame(const Gnm3DFrame& frame, std::string* error) override {
    if (!initialized_) {
      return fail(error, "gnm scene3d: sink is not initialized");
    }
    if (in_frame_) {
      return fail(error, "gnm scene3d: begin_frame called while a frame is active");
    }
    if (frame.width == 0 || frame.height == 0 || frame.width > kMaxGnmDimension ||
        frame.height > kMaxGnmDimension) {
      return fail(error, "gnm scene3d: invalid frame dimensions");
    }
    if (frame.width != width_ || frame.height != height_) {
      if (!resize_targets(frame.width, frame.height, error)) {
        return false;
      }
    }

    sceGnmCmdReset(&cmd_);
    sceGnmDrawCmdInitDefaultHardwareState(&cmd_);
    sceGnmDrawCmdWaitUntilSafeForRendering(&cmd_, display_.handle, flip_state_.current_buffer);

    auto* label = static_cast<std::uint64_t*>(label_mem_.mapped);
    *label = 9;
    const std::uint64_t label_addr =
        static_cast<std::uint64_t>(reinterpret_cast<std::uintptr_t>(label));

    // Default primitive setup so the clear passes never inherit stale state.
    GnmPrimitiveSetup prim;
    std::memset(&prim, 0, sizeof(prim));
    prim.cullmode = GNM_CULL_NONE;
    prim.frontface = GNM_FACE_CCW;
    prim.frontmode = GNM_FILL_SOLID;
    prim.backmode = GNM_FILL_SOLID;
    prim.provokemode = GNM_PROVOKINGVTX_FIRST;
    prim.perspectivecorrectiondisable = false;
    sceGnmDrawCmdSetPrimitiveSetup(&cmd_, &prim);
    GnmBlendControl no_blend;
    std::memset(&no_blend, 0, sizeof(no_blend));
    no_blend.blendenabled = false;
    sceGnmDrawCmdSetBlendControl(&cmd_, 0, &no_blend);

    if (!emit_color_clear(frame.clear_rgba, error) || !emit_depth_clear(frame.depth_clear, error)) {
      return false;
    }

    // Wait for both clears to retire before the model pass writes colour +
    // depth (freegnm gltf_src_main.c EOP + WAIT_MEM + ACQUIRE CB0|DB).
    sceGnmDrawCmdEventWriteEop(&cmd_, GNM_CACHE_FLUSH_AND_INV_TS_EVENT, label_addr,
                               GNM_DATA_SEL_SEND_DATA64, 1);
    sceGnmDrawCmdWaitMem(&cmd_, GNM_WAIT_REG_MEM_FUNC_EQUAL, label_addr, 1, 0xffffffffu);
    sceGnmDrawCmdWaitGraphicsWrite(
        &cmd_, static_cast<GnmAcquireTargetFlags>(GNM_ACQUIRE_TARGET_CB0 | GNM_ACQUIRE_TARGET_DB));

    in_frame_ = true;
    return true;
  }

  bool ensure_mesh(const Gnm3DMeshResource& mesh, std::string* error) override {
    if (!initialized_) {
      return fail(error, "gnm scene3d: sink is not initialized");
    }
    if (meshes_.find(mesh.id) != meshes_.end()) {
      return true;
    }
    if (mesh.vertices == nullptr || mesh.indices == nullptr) {
      return fail(error, "gnm scene3d: mesh " + std::to_string(mesh.id) +
                             " has null vertex/index data");
    }
    if (mesh.vertex_count == 0 || mesh.index_count == 0) {
      return fail(error, "gnm scene3d: mesh " + std::to_string(mesh.id) + " is empty");
    }
    if (mesh.vertex_stride != sizeof(Gnm3DVertex)) {
      return fail(error, "gnm scene3d: mesh " + std::to_string(mesh.id) +
                             " vertex_stride must be 64 bytes");
    }
    const std::uint64_t expected_vertex_bytes =
        static_cast<std::uint64_t>(mesh.vertex_count) * sizeof(Gnm3DVertex);
    const std::uint64_t expected_index_bytes =
        static_cast<std::uint64_t>(mesh.index_count) * sizeof(std::uint32_t);
    if (mesh.vertex_bytes != expected_vertex_bytes || mesh.index_bytes != expected_index_bytes) {
      return fail(error, "gnm scene3d: mesh " + std::to_string(mesh.id) +
                             " byte-size mismatch");
    }

    MeshResource res;
    GnmError ge = sceGnmDirectMemoryAllocate(&res.vertex_mem, expected_vertex_bytes,
                                             kMeshMemoryAlign, GNM_DIRECT_MEMORY_TYPE_WC_GARLIC,
                                             GNM_PROT_CPU_GPU_RW);
    if (ge != GNM_ERROR_OK) {
      return fail(error, "gnm scene3d: mesh " + std::to_string(mesh.id) +
                             " vertex allocation failed (" +
                             std::to_string(static_cast<int>(ge)) + ")");
    }
    ge = sceGnmDirectMemoryAllocate(&res.index_mem, expected_index_bytes, kMeshMemoryAlign,
                                    GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
    if (ge != GNM_ERROR_OK) {
      release_mesh(&res);
      return fail(error, "gnm scene3d: mesh " + std::to_string(mesh.id) +
                             " index allocation failed (" +
                             std::to_string(static_cast<int>(ge)) + ")");
    }
    std::memcpy(res.vertex_mem.mapped, mesh.vertices, expected_vertex_bytes);
    std::memcpy(res.index_mem.mapped, mesh.indices, expected_index_bytes);

    // Six interleaved vertex streams over the 64-byte Gnm3DVertex ABI.
    std::uint8_t* vbase = static_cast<std::uint8_t*>(res.vertex_mem.mapped);
    const std::uint32_t stride = static_cast<std::uint32_t>(sizeof(Gnm3DVertex));
    res.vertbufs[0] =
        sceGnmCreateVertexBuffer(vbase + 0, GNM_FMT_R32G32B32_FLOAT, stride, mesh.vertex_count);
    res.vertbufs[1] =
        sceGnmCreateVertexBuffer(vbase + 12, GNM_FMT_R32G32B32_FLOAT, stride, mesh.vertex_count);
    res.vertbufs[2] =
        sceGnmCreateVertexBuffer(vbase + 24, GNM_FMT_R32G32_FLOAT, stride, mesh.vertex_count);
    res.vertbufs[3] =
        sceGnmCreateVertexBuffer(vbase + 32, GNM_FMT_R32G32B32A32_FLOAT, stride, mesh.vertex_count);
    res.vertbufs[4] =
        sceGnmCreateVertexBuffer(vbase + 48, GNM_FMT_R8G8B8A8_UNORM, stride, mesh.vertex_count);
    res.vertbufs[5] =
        sceGnmCreateVertexBuffer(vbase + 52, GNM_FMT_R32G32_FLOAT, stride, mesh.vertex_count);
    res.vertex_count = mesh.vertex_count;
    res.index_count = mesh.index_count;
    meshes_.emplace(mesh.id, res);
    return true;
  }

  bool ensure_texture(const Gnm3DTextureResource& texture, std::string* error) override {
    if (!initialized_) {
      return fail(error, "gnm scene3d: sink is not initialized");
    }
    if (texture.id == kGnm3DFallbackTextureId || texture.fallback_white) {
      return true;  // device-owned 1x1 white fallback
    }
    if (textures_.find(texture.id) != textures_.end()) {
      return true;
    }
    if (texture.texture == nullptr || !texture.texture->valid()) {
      return fail(error, "gnm scene3d: texture " + std::to_string(texture.id) +
                             " has no valid RGBA8 pixels");
    }
    if (texture.texture->width != texture.width || texture.texture->height != texture.height ||
        texture.bytes != static_cast<std::uint64_t>(texture.width) * texture.height * 4u) {
      return fail(error, "gnm scene3d: texture " + std::to_string(texture.id) +
                             " dimensions/byte count mismatch");
    }
    TextureResource res;
    if (!create_linear_texture(texture.width, texture.height, texture.texture->rgba.data(),
                               texture.texture->rgba.size(), &res, error)) {
      release_texture(&res);
      return false;
    }
    textures_.emplace(texture.id, res);
    return true;
  }

  bool draw_indexed(const Gnm3DDrawItem& draw, std::string* error) override {
    if (!initialized_ || !in_frame_) {
      return fail(error, "gnm scene3d: draw_indexed called outside a frame");
    }
    const auto mesh_it = meshes_.find(draw.mesh_id);
    if (mesh_it == meshes_.end()) {
      return fail(error, "gnm scene3d: draw references unknown mesh " +
                             std::to_string(draw.mesh_id));
    }
    MeshResource& mesh = mesh_it->second;
    const TextureResource* texture = &fallback_;
    if (draw.texture_id != kGnm3DFallbackTextureId) {
      const auto tex_it = textures_.find(draw.texture_id);
      if (tex_it == textures_.end()) {
        return fail(error, "gnm scene3d: draw references unknown texture " +
                               std::to_string(draw.texture_id));
      }
      texture = &tex_it->second;
    }
    if (draw.index_count == 0 || (draw.index_count % 3u) != 0u) {
      return fail(error, "gnm scene3d: draw index_count must be a positive multiple of 3");
    }
    const std::uint64_t index_end =
        static_cast<std::uint64_t>(draw.index_offset) + draw.index_count;
    if (index_end > mesh.index_count) {
      return fail(error, "gnm scene3d: draw index range exceeds mesh index buffer");
    }

    auto* gpu_consts = static_cast<Gnm3DConstants*>(
        sceGnmCmdAllocInside(&cmd_, static_cast<std::uint32_t>(sizeof(Gnm3DConstants)), 16));
    auto* vsdesc = static_cast<VsConstDescSet*>(
        sceGnmCmdAllocInside(&cmd_, static_cast<std::uint32_t>(sizeof(VsConstDescSet)), 16));
    auto* psdesc = static_cast<PsSceneDescSet*>(
        sceGnmCmdAllocInside(&cmd_, static_cast<std::uint32_t>(sizeof(PsSceneDescSet)), 16));
    if (gpu_consts == nullptr || vsdesc == nullptr || psdesc == nullptr) {
      return fail(error, "gnm scene3d: command buffer exhausted while building draw");
    }
    std::memcpy(gpu_consts, &draw.constants, sizeof(Gnm3DConstants));
    const GnmBuffer cbuf =
        sceGnmCreateConstBuffer(gpu_consts, static_cast<std::uint32_t>(sizeof(Gnm3DConstants)));
    vsdesc->constbuf = cbuf;
    psdesc->texture = texture->texture;
    psdesc->sampler = sampler_for(draw.pipeline.sampler);
    psdesc->constbuf = cbuf;

    const GnmPrimitiveSetup prim = primitive_setup_for(draw.pipeline);
    const GnmBlendControl blend = blend_control_for(draw.pipeline.blend);
    GnmDbRenderControl db;
    std::memset(&db, 0, sizeof(db));
    const GnmDepthStencilControl depth = depth_stencil_for(draw.pipeline);

    sceGnmDrawCmdSetPrimitiveSetup(&cmd_, &prim);
    sceGnmDrawCmdSetBlendControl(&cmd_, 0, &blend);
    sceGnmDrawCmdSetDbRenderControl(&cmd_, &db);
    sceGnmDrawCmdSetDepthStencilControl(&cmd_, &depth);

    sceGnmDrawCmdSetRenderTarget(&cmd_, 0, &rt_[flip_state_.current_buffer]);
    sceGnmDrawCmdSetRenderTargetMask(&cmd_, 0xf);
    sceGnmDrawCmdSetDepthRenderTarget(&cmd_, &depth_rt_);
    // 3D projection is OpenGL-style (clip-space +y up, z in -w..w): negative
    // viewport scale.y maps +y to the top scanline, zscale/zoffset 0.5 maps
    // NDC z -1..1 onto GNM depth 0..1 (matches software_renderer.cpp).
    setup_viewport(&cmd_, 0, 0, width_, height_, /*y_down=*/false, 0.5f, 0.5f);

    sceGnmDrawCmdSetVsShader(&cmd_, &scene_vs_.vs->registers, 0);
    sceGnmDrawCmdSetPsShader(&cmd_, &scene_ps_.ps->registers);
    sceGnmDrawCmdSetPsInputUsage(&cmd_, sceGnmVsShaderExportSemanticTable(scene_vs_.vs),
                                 scene_vs_.vs->numexportsemantics,
                                 sceGnmPsShaderInputSemanticTable(scene_ps_.ps),
                                 scene_ps_.ps->numinputsemantics);
    sceGnmDrawCmdSetPointerUserData(&cmd_, GNM_STAGE_VS, 0, scene_fetch_.mapped);
    sceGnmDrawCmdSetPointerUserData(&cmd_, GNM_STAGE_VS, 2, mesh.vertbufs);
    sceGnmDrawCmdSetPointerUserData(&cmd_, GNM_STAGE_VS, 6, vsdesc);
    sceGnmDrawCmdSetPointerUserData(&cmd_, GNM_STAGE_PS, 0, psdesc);
    sceGnmDrawCmdSetPrimitiveType(&cmd_, GNM_PT_TRILIST);
    sceGnmDrawCmdSetIndexSize(&cmd_, GNM_INDEX_32, GNM_POLICY_LRU);

    const std::uint8_t* index_ptr = static_cast<const std::uint8_t*>(mesh.index_mem.mapped) +
                                    static_cast<std::size_t>(draw.index_offset) *
                                        sizeof(std::uint32_t);
    sceGnmDrawCmdDrawIndex(&cmd_, draw.index_count, index_ptr);
    return true;
  }

  bool draw_overlay(const Gnm3DOverlayItem& overlay, std::string* error) override {
    if (!initialized_ || !in_frame_) {
      return fail(error, "gnm scene3d: draw_overlay called outside a frame");
    }
    const TextureResource* texture = &fallback_;
    if (overlay.texture_id != kGnm3DFallbackTextureId) {
      const auto tex_it = textures_.find(overlay.texture_id);
      if (tex_it == textures_.end()) {
        return fail(error, "gnm scene3d: overlay references unknown texture " +
                               std::to_string(overlay.texture_id));
      }
      texture = &tex_it->second;
    }

    // Copy the 6 quad vertices into the command buffer (same streaming recipe
    // as the 2D device): 32-byte Gnm2DVertex layout = x,y | u,v | rgba.
    auto* verts = static_cast<Gnm3DOverlayVertex*>(sceGnmCmdAllocInside(
        &cmd_, static_cast<std::uint32_t>(sizeof(Gnm3DOverlayVertex) * 6), 16));
    auto* vertbufs = static_cast<GnmBuffer*>(
        sceGnmCmdAllocInside(&cmd_, static_cast<std::uint32_t>(sizeof(GnmBuffer) * 3), 16));
    auto* psdesc = static_cast<PsOverlayDescSet*>(
        sceGnmCmdAllocInside(&cmd_, static_cast<std::uint32_t>(sizeof(PsOverlayDescSet)), 16));
    if (verts == nullptr || vertbufs == nullptr || psdesc == nullptr) {
      return fail(error, "gnm scene3d: command buffer exhausted while building overlay");
    }
    for (int i = 0; i < 6; ++i) {
      verts[i] = overlay.vertices[i];
    }
    std::uint8_t* vbase = reinterpret_cast<std::uint8_t*>(verts);
    const std::uint32_t stride = static_cast<std::uint32_t>(sizeof(Gnm3DOverlayVertex));
    vertbufs[0] = sceGnmCreateVertexBuffer(vbase + 0, GNM_FMT_R32G32_FLOAT, stride, 6);
    vertbufs[1] = sceGnmCreateVertexBuffer(vbase + 8, GNM_FMT_R32G32_FLOAT, stride, 6);
    vertbufs[2] =
        sceGnmCreateVertexBuffer(vbase + 16, GNM_FMT_R32G32B32A32_FLOAT, stride, 6);

    Gnm3DPipelineState pipeline = gnm3d_overlay_pipeline();
    if (!overlay.alpha_blend) {
      pipeline.blend.enabled = false;
    }
    const GnmPrimitiveSetup prim = primitive_setup_for(pipeline);
    const GnmBlendControl blend = blend_control_for(pipeline.blend);
    GnmDbRenderControl db;
    std::memset(&db, 0, sizeof(db));
    GnmDepthStencilControl depth;
    std::memset(&depth, 0, sizeof(depth));
    depth.zwrite = false;
    depth.zfunc = GNM_DEPTH_COMPARE_NEVER;
    depth.stencilfunc = GNM_DEPTH_COMPARE_NEVER;
    depth.stencilbackfunc = GNM_DEPTH_COMPARE_NEVER;
    depth.separatestencilenable = false;
    depth.depthenable = false;
    depth.stencilenable = false;
    depth.depthboundsenable = false;

    sceGnmDrawCmdSetPrimitiveSetup(&cmd_, &prim);
    sceGnmDrawCmdSetBlendControl(&cmd_, 0, &blend);
    sceGnmDrawCmdSetDbRenderControl(&cmd_, &db);
    sceGnmDrawCmdSetDepthStencilControl(&cmd_, &depth);
    sceGnmDrawCmdSetRenderTarget(&cmd_, 0, &rt_[flip_state_.current_buffer]);
    sceGnmDrawCmdSetRenderTargetMask(&cmd_, 0xf);
    // Canonical y-down 2D NDC (see Gnm2DVertex / dg_2d.vert.glsl).
    setup_viewport(&cmd_, 0, 0, width_, height_, /*y_down=*/true, 0.5f, 0.5f);

    sceGnmDrawCmdSetVsShader(&cmd_, &ui_vs_.vs->registers, 0);
    sceGnmDrawCmdSetPsShader(&cmd_, &ui_ps_.ps->registers);
    sceGnmDrawCmdSetPsInputUsage(&cmd_, sceGnmVsShaderExportSemanticTable(ui_vs_.vs),
                                 ui_vs_.vs->numexportsemantics,
                                 sceGnmPsShaderInputSemanticTable(ui_ps_.ps),
                                 ui_ps_.ps->numinputsemantics);
    sceGnmDrawCmdSetPointerUserData(&cmd_, GNM_STAGE_VS, 0, ui_fetch_.mapped);
    sceGnmDrawCmdSetPointerUserData(&cmd_, GNM_STAGE_VS, 2, vertbufs);
    psdesc->texture = texture->texture;
    psdesc->sampler = sampler_for(pipeline.sampler);
    sceGnmDrawCmdSetPointerUserData(&cmd_, GNM_STAGE_PS, 0, psdesc);
    sceGnmDrawCmdSetPrimitiveType(&cmd_, GNM_PT_TRILIST);
    sceGnmDrawCmdDrawIndexAuto(&cmd_, 6);
    return true;
  }

  bool end_frame(std::string* error) override {
    if (!initialized_) {
      return fail(error, "gnm scene3d: sink is not initialized");
    }
    if (!in_frame_) {
      return fail(error, "gnm scene3d: end_frame called without a matching begin_frame");
    }
    in_frame_ = false;

    sceGnmFlushGarlic();
    void* dcb_address = cmd_.beginptr;
    std::uint32_t dcb_size =
        static_cast<std::uint32_t>((cmd_.cmdptr - cmd_.beginptr) * sizeof(std::uint32_t));
    if (dcb_size == 0) {
      return fail(error, "gnm scene3d: empty command buffer");
    }
    const std::int32_t res = sceGnmSubmitAndFlipCommandBuffers(
        1, &dcb_address, &dcb_size, nullptr, nullptr,
        static_cast<std::uint32_t>(display_.handle), flip_state_.current_buffer,
        1 /* VSYNC flip */, static_cast<std::int64_t>(flip_state_.submitted));
    if (res != 0) {
      return fail(error, "gnm scene3d: sceGnmSubmitAndFlipCommandBuffers failed (" +
                             std::to_string(res) + ")");
    }
    flip_state_.record_submit();

    const std::int32_t done = sceGnmSubmitDone();
    if (done != 0) {
      return fail(error, "gnm scene3d: sceGnmSubmitDone failed (" + std::to_string(done) + ")");
    }

    drain_completed_flips();
    char wait_err[160];
    while (flip_state_.needs_flip_wait()) {
      wait_err[0] = '\0';
      if (!ps4::videoout_wait_flip(&display_, kFlipWaitTimeoutUs, wait_err, sizeof(wait_err))) {
        return fail(error, std::string("gnm scene3d: flip wait failed: ") + wait_err);
      }
      flip_state_.record_flip_completed(1);
      drain_completed_flips();
    }
    return true;
  }

 private:
  bool emit_color_clear(const float rgba[4], std::string* error) {
    GnmDbRenderControl db;
    std::memset(&db, 0, sizeof(db));
    GnmDepthStencilControl ds;
    std::memset(&ds, 0, sizeof(ds));
    ds.zfunc = GNM_DEPTH_COMPARE_NEVER;
    ds.stencilfunc = GNM_DEPTH_COMPARE_NEVER;
    ds.stencilbackfunc = GNM_DEPTH_COMPARE_NEVER;
    sceGnmDrawCmdSetDbRenderControl(&cmd_, &db);
    sceGnmDrawCmdSetDepthStencilControl(&cmd_, &ds);

    sceGnmDrawCmdSetEmbeddedVsShader(&cmd_, GNM_EMBEDDED_VSH_FULLSCREEN, 0);
    sceGnmDrawCmdSetPsShader(&cmd_, &clear_ps_.ps->registers);

    auto* colorbuf = static_cast<float*>(
        sceGnmCmdAllocInside(&cmd_, static_cast<std::uint32_t>(sizeof(float) * 4), 16));
    auto* descset = static_cast<ClearDescSet*>(
        sceGnmCmdAllocInside(&cmd_, static_cast<std::uint32_t>(sizeof(ClearDescSet)), 16));
    if (colorbuf == nullptr || descset == nullptr) {
      return fail(error, "gnm scene3d: command buffer exhausted while building colour clear");
    }
    for (int i = 0; i < 4; ++i) {
      colorbuf[i] = rgba[i];
    }
    descset->buf = sceGnmCreateConstBuffer(colorbuf, static_cast<std::uint32_t>(sizeof(float) * 4));
    sceGnmDrawCmdSetPointerUserData(&cmd_, GNM_STAGE_PS, 0, descset);

    setup_viewport(&cmd_, 0, 0, width_, height_, /*y_down=*/false, 0.5f, 0.5f);
    sceGnmDrawCmdSetRenderTarget(&cmd_, 0, &rt_[flip_state_.current_buffer]);
    sceGnmDrawCmdSetRenderTargetMask(&cmd_, 0xf);
    sceGnmDrawCmdSetPrimitiveType(&cmd_, GNM_PT_RECTLIST);
    sceGnmDrawCmdDrawIndexAuto(&cmd_, 3);
    return true;
  }

  bool emit_depth_clear(float clear_depth, std::string* error) {
    GnmDbRenderControl db;
    std::memset(&db, 0, sizeof(db));
    db.depthclearenable = true;
    GnmDepthStencilControl ds;
    std::memset(&ds, 0, sizeof(ds));
    ds.zwrite = true;
    ds.zfunc = GNM_DEPTH_COMPARE_ALWAYS;
    ds.stencilfunc = GNM_DEPTH_COMPARE_NEVER;
    ds.stencilbackfunc = GNM_DEPTH_COMPARE_NEVER;
    ds.depthenable = true;
    sceGnmDrawCmdSetDbRenderControl(&cmd_, &db);
    sceGnmDrawCmdSetDepthStencilControl(&cmd_, &ds);
    sceGnmDrawCmdSetDepthClearValue(&cmd_, clear_depth);

    // Do not draw to colour targets during the depth clear.
    sceGnmDrawCmdSetRenderTargetMask(&cmd_, 0);
    sceGnmDrawCmdSetEmbeddedVsShader(&cmd_, GNM_EMBEDDED_VSH_FULLSCREEN, 0);
    sceGnmDrawCmdSetPsShader(&cmd_, &clear_ps_.ps->registers);

    auto* colorbuf = static_cast<float*>(
        sceGnmCmdAllocInside(&cmd_, static_cast<std::uint32_t>(sizeof(float) * 4), 16));
    auto* descset = static_cast<ClearDescSet*>(
        sceGnmCmdAllocInside(&cmd_, static_cast<std::uint32_t>(sizeof(ClearDescSet)), 16));
    if (colorbuf == nullptr || descset == nullptr) {
      return fail(error, "gnm scene3d: command buffer exhausted while building depth clear");
    }
    for (int i = 0; i < 4; ++i) {
      colorbuf[i] = 0.0f;
    }
    descset->buf = sceGnmCreateConstBuffer(colorbuf, static_cast<std::uint32_t>(sizeof(float) * 4));
    sceGnmDrawCmdSetPointerUserData(&cmd_, GNM_STAGE_PS, 0, descset);

    setup_viewport(&cmd_, 0, 0, width_, height_, /*y_down=*/false, 0.5f, 0.5f);
    sceGnmDrawCmdSetDepthRenderTarget(&cmd_, &depth_rt_);
    sceGnmDrawCmdSetPrimitiveType(&cmd_, GNM_PT_RECTLIST);
    sceGnmDrawCmdSetIndexSize(&cmd_, GNM_INDEX_16, GNM_POLICY_LRU);
    sceGnmDrawCmdDrawIndexAuto(&cmd_, 3);
    return true;
  }

  void drain_completed_flips() {
    if (display_.handle < 0 || display_.flip_queue == 0) {
      return;
    }
    char poll_err[128];
    for (std::uint32_t i = 0; i <= kMaxBuffers; ++i) {
      bool flipped = false;
      poll_err[0] = '\0';
      if (!ps4::videoout_poll_flip(&display_, &flipped, poll_err, sizeof(poll_err)) ||
          !flipped) {
        break;
      }
      flip_state_.record_flip_completed(1);
    }
  }

  void wait_all_flips_best_effort() {
    if (display_.handle < 0 || display_.flip_queue == 0) {
      flip_state_.record_flip_completed(flip_state_.pending_flips());
      return;
    }
    char wait_err[128];
    while (flip_state_.pending_flips() > 0) {
      wait_err[0] = '\0';
      if (!ps4::videoout_wait_flip(&display_, kTeardownFlipTimeoutUs, wait_err,
                                   sizeof(wait_err))) {
        break;
      }
      flip_state_.record_flip_completed(1);
    }
  }

  bool resize_targets(std::uint32_t width, std::uint32_t height, std::string* error) {
    wait_all_flips_best_effort();
    destroy_targets();
    width_ = width;
    height_ = height;
    config_.width = width;
    config_.height = height;
    flip_state_.reset();
    if (!create_targets_display(error)) {
      shutdown();
      return false;
    }
    return true;
  }

  bool create_targets_display(std::string* error) {
    char vo_err[160];
    vo_err[0] = '\0';
    if (!ps4::videoout_open_tiled(&display_, static_cast<std::int32_t>(width_),
                                  static_cast<std::int32_t>(height_), 0, vo_err,
                                  sizeof(vo_err))) {
      return fail(error, std::string("gnm scene3d: videoout open failed: ") + vo_err);
    }

    const GnmGpuMode gpu = sceGnmGpuMode();
    GpaSurfaceProperties props;
    std::memset(&props, 0, sizeof(props));
    const GpaError gerr =
        sceGpaFindOptimalSurface(&props, GPA_SURFACE_COLORDISPLAY, 32, 1, false, gpu);
    if (gerr != GPA_ERR_OK) {
      return fail(error, "gnm scene3d: sceGpaFindOptimalSurface(colour) failed (" +
                             std::to_string(static_cast<int>(gerr)) + ")");
    }
    for (std::uint32_t i = 0; i < kMaxBuffers; ++i) {
      std::uint64_t size = 0;
      std::uint32_t alignment = 0;
      GnmError ge = sceGnmRtCreateColorTarget(&rt_[i], nullptr, GNM_FMT_R8G8B8A8_SRGB, width_,
                                              height_, 1, 1, 1, props.tilemode, gpu, &size,
                                              &alignment);
      if (ge != GNM_ERROR_OK) {
        return fail(error, "gnm scene3d: sceGnmRtCreateColorTarget(" + std::to_string(i) +
                               ") failed (" + std::to_string(static_cast<int>(ge)) + ")");
      }
      ge = sceGnmDirectMemoryAllocate(&rt_mem_[i], size, alignment,
                                      GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
      if (ge != GNM_ERROR_OK) {
        return fail(error, "gnm scene3d: render target allocation(" + std::to_string(i) +
                               ") failed (" + std::to_string(static_cast<int>(ge)) + ")");
      }
      sceGnmRtSetBaseAddr(&rt_[i], rt_mem_[i].mapped);
      if (!ps4::videoout_register_tiled_rt(&display_, i, rt_mem_[i].mapped, width_, height_,
                                           sceGnmRtGetPitch(&rt_[i]), vo_err, sizeof(vo_err))) {
        return fail(error, std::string("gnm scene3d: videoout register buffer failed: ") + vo_err);
      }
    }

    // One 32-bit float depth target (freegnm initdepthtarget recipe).
    GpaSurfaceProperties dprops;
    std::memset(&dprops, 0, sizeof(dprops));
    const GpaError dgerr =
        sceGpaFindOptimalSurface(&dprops, GPA_SURFACE_DEPTH, 32, 1, false, gpu);
    if (dgerr != GPA_ERR_OK) {
      return fail(error, "gnm scene3d: sceGpaFindOptimalSurface(depth) failed (" +
                             std::to_string(static_cast<int>(dgerr)) + ")");
    }
    GnmDepthRenderTargetCreateInfo dci;
    std::memset(&dci, 0, sizeof(dci));
    dci.width = width_;
    dci.height = height_;
    dci.pitch = width_;
    dci.numslices = 1;
    dci.zfmt = GNM_Z_32_FLOAT;
    dci.stencilfmt = GNM_STENCIL_INVALID;
    dci.tilemodehint = dprops.tilemode;
    dci.mingpumode = gpu;
    dci.numfragments = 1;
    GnmError ge = sceGnmCreateDepthRenderTarget(&depth_rt_, &dci);
    if (ge != GNM_ERROR_OK) {
      return fail(error, "gnm scene3d: sceGnmCreateDepthRenderTarget failed (" +
                             std::to_string(static_cast<int>(ge)) + ")");
    }
    std::uint64_t dsize = 0;
    std::uint32_t dalign = 0;
    ge = sceGnmDrtCalcByteSize(&dsize, &dalign, &depth_rt_);
    if (ge != GNM_ERROR_OK) {
      return fail(error, "gnm scene3d: sceGnmDrtCalcByteSize failed (" +
                             std::to_string(static_cast<int>(ge)) + ")");
    }
    ge = sceGnmDirectMemoryAllocate(&depth_mem_, dsize, dalign,
                                    GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
    if (ge != GNM_ERROR_OK) {
      return fail(error, "gnm scene3d: depth target allocation failed (" +
                             std::to_string(static_cast<int>(ge)) + ")");
    }
    ge = sceGnmDrtSetZReadAddress(&depth_rt_, depth_mem_.mapped);
    if (ge != GNM_ERROR_OK) {
      return fail(error, "gnm scene3d: sceGnmDrtSetZReadAddress failed (" +
                             std::to_string(static_cast<int>(ge)) + ")");
    }
    ge = sceGnmDrtSetZWriteAddress(&depth_rt_, depth_mem_.mapped);
    if (ge != GNM_ERROR_OK) {
      return fail(error, "gnm scene3d: sceGnmDrtSetZWriteAddress failed (" +
                             std::to_string(static_cast<int>(ge)) + ")");
    }
    return true;
  }

  void destroy_targets() {
    for (std::uint32_t i = 0; i < kMaxBuffers; ++i) {
      std::memset(&rt_[i], 0, sizeof(rt_[i]));
      release_direct(&rt_mem_[i]);
    }
    std::memset(&depth_rt_, 0, sizeof(depth_rt_));
    release_direct(&depth_mem_);
    ps4::videoout_close(&display_);
  }

  GnmScene3DDeviceConfig config_{};
  bool initialized_ = false;
  bool in_frame_ = false;
  std::uint32_t width_ = 0;
  std::uint32_t height_ = 0;
  GnmFlipQueueState flip_state_{};

  VideoOutDisplay display_{};
  GnmRenderTarget rt_[kMaxBuffers]{};
  GnmDirectMemory rt_mem_[kMaxBuffers]{};
  GnmDepthRenderTarget depth_rt_{};
  GnmDirectMemory depth_mem_{};
  GnmDirectMemory cmd_mem_{};
  GnmDirectMemory label_mem_{};
  GnmCommandBuffer cmd_{};

  Stage clear_ps_{};
  Stage scene_vs_{};
  Stage scene_ps_{};
  Stage ui_vs_{};
  Stage ui_ps_{};
  GnmDirectMemory scene_fetch_{};
  GnmDirectMemory ui_fetch_{};

  TextureResource fallback_{};
  std::unordered_map<std::uint32_t, MeshResource> meshes_;
  std::unordered_map<std::uint32_t, TextureResource> textures_;
};

}  // namespace

std::unique_ptr<GnmScene3DSink> createGnmScene3DSink(const GnmScene3DDeviceConfig& config,
                                                     std::string* error) {
  auto sink = std::make_unique<GnmScene3DSinkImpl>();
  if (!sink->initialize(config, error)) {
    return nullptr;
  }
  return sink;
}

}  // namespace dg::render::scene3d

#else  // !DG_PS4_GNM

namespace dg::render::scene3d {

std::unique_ptr<GnmScene3DSink> createGnmScene3DSink(const GnmScene3DDeviceConfig& config,
                                                     std::string* error) {
  (void)config;
  if (error != nullptr) {
    *error =
        "PS4 GNM 3D scene sink is not available in this host build (compile with "
        "DG_PS4_GNM=1 against OpenGNM + OpenOrbis)";
  }
  return nullptr;
}

}  // namespace dg::render::scene3d

#endif  // DG_PS4_GNM
