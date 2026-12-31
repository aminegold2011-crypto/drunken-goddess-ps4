// Real PS4 GNM device for the s06 RenderBackend (OpenGNM + OpenOrbis).
//
// Built only when DG_PS4_GNM is defined; otherwise this translation unit
// provides the stub factory returning nullptr so host builds still compile it.
//
// Pipeline recipe (all sequences transcribed from PS4-OpenGNM/freegnm-examples
// and cross-checked against the OpenGNM headers; see reports/tasks/s06.md):
//   * VideoOut: sceVideoOutOpen + tiled A8B8G8R8_SRGB scanout buffers
//     (gnm_videoout_ps4.cpp).
//   * Render targets: two 1x R8G8B8A8_SRGB tiled color targets allocated via
//     sceGnmRtCreateColorTarget/sceGnmDirectMemoryAllocate.
//   * Clear: embedded fullscreen VS + clear.frag.sb + 16-byte vec4 PS const
//     buffer at PS user data 0 (freegnm misc.c clearcolortarget).
//   * 2D draw: dg_2d.vert.sb (positions arrive as canonical NDC from the
//     backend) + dg_2d.frag.sb (sampler2D * vertex colour), fetch shader built
//     with sceGnmFetchShaderCalcSize/sceGnmCreateFetchShader from the VS
//     semantic tables, 3 interleaved vertex-buffer descriptors at VS user data
//     slot 2, T#/S# descriptor set at PS user data slot 0 (freegnm pass_ui.c).
//   * Present: sceGnmFlushGarlic -> sceGnmSubmitAndFlipCommandBuffers ->
//     flip event queue wait -> sceGnmSubmitDone.
//
// NOT YET VERIFIED ON PS4 HARDWARE: this translation unit is syntax-checked
// against the OpenGNM headers and cross-compiled in CI (see README), but no
// ELF has been run on a console in this task.
#if defined(_MSC_VER) && !defined(_CRT_SECURE_NO_WARNINGS)
#define _CRT_SECURE_NO_WARNINGS
#endif

#include "render/ps4/ps4_gnm_device_ps4.h"

#if defined(DG_PS4_GNM)

#include <gnm.h>

#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

#include "render/ps4/gnm_videoout_ps4.h"
#include "render/texture_decode.h"

// Declared by OpenOrbis' <orbis/GnmDriver.h> and provided by
// libSceGnmDriver.sprx; declared locally so this file also syntax-checks with
// only the OpenGNM headers on a host.
extern "C" void sceGnmFlushGarlic(void);

namespace dg::render {
namespace {

// Triple-buffered tiled render targets / VideoOut scanout buffers (task s10).
constexpr std::uint32_t kMaxBuffers = kGnmMaxPresentationBuffers;
constexpr std::uint32_t kCmdBufferBytes = GNM_INDIRECT_BUFFER_MAX_BYTESIZE;
// Bounded wait for a scanout flip event when the next render target could
// still be in flight (and during resize/shutdown teardown).
constexpr std::int32_t kFlipWaitTimeoutUs = 500000;       // 500 ms
constexpr std::int32_t kTeardownFlipTimeoutUs = 200000;   // 200 ms
constexpr std::uint32_t kMaxGnmDimension = 16384;  // GNM texture/RT fields are 14-bit
constexpr std::uint32_t kMaxChunkVertices = 16384;  // 512 KiB per chunk inside the DCB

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

struct GnmStage {
  GnmDirectMemory header_mem{};
  GnmDirectMemory code_mem{};
  GnmVsShader* vs = nullptr;
  GnmPsShader* ps = nullptr;
  bool loaded = false;
};

void release_stage(GnmStage* stage) {
  release_direct(&stage->header_mem);
  release_direct(&stage->code_mem);
  stage->vs = nullptr;
  stage->ps = nullptr;
  stage->loaded = false;
}

bool load_stage(const std::string& path, bool vertex, GnmStage* out, std::string* error) {
  std::vector<std::uint8_t> blob;
  if (!read_binary_file(path, &blob)) {
    *error = "ps4 gnm device: cannot read shader binary " + path;
    return false;
  }

  GnmShaderMetadata meta;
  std::memset(&meta, 0, sizeof(meta));
  GnmError ge = sceGnmShaderBinaryGetMetadata(blob.data(), blob.size(), &meta);
  if (ge != GNM_ERROR_OK) {
    *error = "ps4 gnm device: " + path + " is not a valid shader binary (" +
             std::to_string(static_cast<int>(ge)) + ")";
    return false;
  }
  const GnmShaderType want = vertex ? GNM_SHADER_VERTEX : GNM_SHADER_PIXEL;
  if (meta.type != want || meta.stage == nullptr || meta.stagesize == 0 ||
      meta.shadercode == nullptr || meta.shadercodesize == 0) {
    *error = "ps4 gnm device: " + path + " has the wrong stage type or empty code";
    return false;
  }

  ge = sceGnmDirectMemoryAllocate(&out->header_mem, meta.stagesize, GNM_ALIGNMENT_SHADER_BYTES,
                                  GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
  if (ge != GNM_ERROR_OK) {
    *error = "ps4 gnm device: stage header allocation failed (" +
             std::to_string(static_cast<int>(ge)) + ")";
    return false;
  }
  std::memcpy(out->header_mem.mapped, meta.stage, meta.stagesize);

  ge = sceGnmDirectMemoryAllocate(&out->code_mem, meta.shadercodesize, GNM_ALIGNMENT_SHADER_BYTES,
                                  GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
  if (ge != GNM_ERROR_OK) {
    *error = "ps4 gnm device: shader code allocation failed (" +
             std::to_string(static_cast<int>(ge)) + ")";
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
    // Same post-load fixup as freegnm-examples loadpshaderwithcode().
    out->ps->registers.spibaryccntl = 0;
  }
  out->loaded = true;
  return true;
}

// GNM viewport for canonical Vulkan-style clip space (NDC y = -1 top).
// Positive scale.y maps NDC y = -1 to the first scanline; freegnm examples
// use a negative scale.y for the OpenGL-style y-up convention.
void setup_viewport_canonical(GnmCommandBuffer* cmd, std::uint32_t left, std::uint32_t top,
                              std::uint32_t right, std::uint32_t bottom) {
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

::GnmFilter filter_to_gnm(GnmFilterMode filter) {
  return filter == GnmFilterMode::Bilinear ? GNM_FILTER_BILINEAR : GNM_FILTER_POINT;
}

GnmTexClamp wrap_to_gnm(GnmWrapMode wrap) {
  return wrap == GnmWrapMode::Repeat ? GNM_TEX_CLAMP_WRAP : GNM_TEX_CLAMP_CLAMP_LAST_TEXEL;
}

GnmBlendOp blend_factor_to_gnm(GnmBlendFactorMode factor) {
  switch (factor) {
    case GnmBlendFactorMode::Zero:
      return GNM_BLEND_ZERO;
    case GnmBlendFactorMode::One:
      return GNM_BLEND_ONE;
    case GnmBlendFactorMode::SrcAlpha:
      return GNM_BLEND_SRC_ALPHA;
    case GnmBlendFactorMode::OneMinusSrcAlpha:
      return GNM_BLEND_ONE_MINUS_SRC_ALPHA;
  }
  return GNM_BLEND_ONE;
}

GnmCombFunc blend_func_to_gnm(GnmBlendCombine func) {
  switch (func) {
    case GnmBlendCombine::Add:
      return GNM_COMB_DST_PLUS_SRC;
  }
  return GNM_COMB_DST_PLUS_SRC;
}

GnmBlendControl blend_state_to_gnm(const GnmBlendState& state) {
  GnmBlendControl ctrl;
  std::memset(&ctrl, 0, sizeof(ctrl));
  ctrl.blendenabled = state.enabled;
  ctrl.colorfunc = blend_func_to_gnm(state.color_func);
  ctrl.colorsrcmult = blend_factor_to_gnm(state.color_src);
  ctrl.colordstmult = blend_factor_to_gnm(state.color_dst);
  ctrl.separatealphaenable = state.separate_alpha;
  ctrl.alphafunc = blend_func_to_gnm(state.alpha_func);
  ctrl.alphasrcmult = blend_factor_to_gnm(state.alpha_src);
  ctrl.alphadstmult = blend_factor_to_gnm(state.alpha_dst);
  return ctrl;
}

GnmSampler sampler_state_to_gnm(const GnmSamplerState& state) {
  GnmSampler sampler;
  std::memset(&sampler, 0, sizeof(sampler));
  sampler.clampx = wrap_to_gnm(state.wrap_x);
  sampler.clampy = wrap_to_gnm(state.wrap_y);
  sampler.xyminfilter = filter_to_gnm(state.xy_min_filter);
  sampler.xymagfilter = filter_to_gnm(state.xy_mag_filter);
  sampler.mipfilter = GNM_MIPFILTER_POINT;
  sampler.zfilter = GNM_ZFILTER_POINT;
  sampler.minlod = 0;
  sampler.maxlod = 0xfff;
  return sampler;
}

GnmPrimitiveSetup make_primitive_setup() {
  GnmPrimitiveSetup setup;
  std::memset(&setup, 0, sizeof(setup));
  setup.cullmode = GNM_CULL_NONE;
  setup.frontface = GNM_FACE_CCW;
  setup.frontmode = GNM_FILL_SOLID;
  setup.backmode = GNM_FILL_SOLID;
  setup.provokemode = GNM_PROVOKINGVTX_FIRST;
  setup.perspectivecorrectiondisable = false;
  return setup;
}

void set_no_depth(GnmCommandBuffer* cmd) {
  GnmDbRenderControl db;
  std::memset(&db, 0, sizeof(db));
  GnmDepthStencilControl ds;
  std::memset(&ds, 0, sizeof(ds));
  ds.zfunc = GNM_DEPTH_COMPARE_NEVER;
  ds.stencilfunc = GNM_DEPTH_COMPARE_NEVER;
  ds.stencilbackfunc = GNM_DEPTH_COMPARE_NEVER;
  sceGnmDrawCmdSetDbRenderControl(cmd, &db);
  sceGnmDrawCmdSetDepthStencilControl(cmd, &ds);
}

struct ClearDescSet {
  GnmBuffer buf;
};
static_assert(sizeof(ClearDescSet) == 0x10, "ClearDescSet must be one 16-byte GnmBuffer");

struct Ps2DDescSet {
  GnmTexture tex;
  GnmSampler samp;
};
static_assert(sizeof(Ps2DDescSet) == 0x30, "Ps2DDescSet must be 0x30 bytes");

std::uint64_t pow2_ceil(std::uint64_t value) {
  std::uint64_t out = 256;
  while (out < value && out < (std::uint64_t{1} << 62)) {
    out <<= 1;
  }
  return out;
}

struct TextureResource {
  GnmDirectMemory mem{};
  GnmTexture texture{};
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  TextureFormat format = TextureFormat::RGBA8;
  std::uint64_t bytes = 0;
};

void release_texture_resource(TextureResource* res) {
  release_direct(&res->mem);
  std::memset(&res->texture, 0, sizeof(res->texture));
  res->width = 0;
  res->height = 0;
  res->format = TextureFormat::RGBA8;
  res->bytes = 0;
}

std::uint32_t align_up_4(std::uint32_t v) { return (v + 3u) & ~3u; }

// UI colour textures in the converted bundle are authored in sRGB
// (`meta.srgb == true` for all 131 ui pack textures: bc7/bc3/bgra8/rgba8) and
// the render target is GNM_FMT_R8G8B8A8_SRGB, so colour surfaces sample with
// GNM_IMG_NUM_FORMAT_SRGB (same data formats as p24's table and p60's sample).
// R8 is single-channel glyph coverage / linear data and stays UNORM.
bool gnm_format_for_texture_format(TextureFormat format, GnmDataFormat* out) {
  switch (format) {
    case TextureFormat::RGBA8:
      *out = GNM_FMT_R8G8B8A8_SRGB;
      return true;
    case TextureFormat::BGRA8:
      *out = GNM_FMT_B8G8R8A8_SRGB;
      return true;
    case TextureFormat::R8:
      *out = GNM_FMT_R8_UNORM;
      return true;
    case TextureFormat::BC1:
      *out = GNM_FMT_BC1_SRGB;
      return true;
    case TextureFormat::BC3:
      // OpenGNM's gnm_dataformat.h defines GNM_FMT_BC3_UNORM but no named
      // BC3_SRGB constant; encode BC3 with NUM_FORMAT_SRGB explicitly.
      *out = GNM_DATA_FORMAT_INIT(GNM_IMG_DATA_FORMAT_BC3, GNM_IMG_NUM_FORMAT_SRGB,
                                  GNM_CHAN_X, GNM_CHAN_Y, GNM_CHAN_Z, GNM_CHAN_W);
      return true;
    case TextureFormat::BC7:
      *out = GNM_FMT_BC7_SRGB;
      return true;
    default:
      return false;
  }
}

class Ps4GnmDeviceImpl final : public Ps4GnmDevice {
 public:
  Ps4GnmDeviceImpl() {
    display_.handle = -1;
    display_.flip_queue = 0;
    display_.registered_buffers = 0;
  }

  ~Ps4GnmDeviceImpl() override { shutdown(); }

  bool initialize(const GnmDeviceConfig& config, std::string* error) override {
    if (initialized_) {
      *error = "ps4 gnm device is already initialized";
      return false;
    }
    if (config.width == 0 || config.height == 0 || config.width > kMaxGnmDimension ||
        config.height > kMaxGnmDimension) {
      *error = "ps4 gnm device: invalid framebuffer dimensions";
      return false;
    }
    if (config.msaa_samples != 1) {
      *error = "ps4 gnm device: msaa_samples must be 1 (MSAA render targets are not implemented)";
      return false;
    }
    if (config.shader_dir.empty()) {
      *error = "ps4 gnm device: shader_dir is empty";
      return false;
    }
    if (config.max_pending_flips == 0 ||
        config.max_pending_flips >= kMaxBuffers) {
      *error =
          "ps4 gnm device: max_pending_flips must be in 1.."
          "kGnmMaxPresentationBuffers-1";
      return false;
    }

    config_ = config;
    width_ = config.width;
    height_ = config.height;
    flip_state_ = GnmFlipQueueState{};
    flip_state_.buffer_count = kMaxBuffers;
    flip_state_.max_pending_flips = config.max_pending_flips;
    next_handle_ = 1;
    textures_.clear();
    in_frame_ = false;

    std::string stage_error;
    if (!create_targets_display(error)) {
      shutdown();
      return false;
    }

    GnmError ge = sceGnmDirectMemoryAllocate(&cmd_mem_, kCmdBufferBytes, 64 * 1024,
                                             GNM_DIRECT_MEMORY_TYPE_WC_GARLIC,
                                             GNM_PROT_CPU_GPU_RW);
    if (ge != GNM_ERROR_OK) {
      *error = "ps4 gnm device: command buffer allocation failed (" +
               std::to_string(static_cast<int>(ge)) + ")";
      shutdown();
      return false;
    }
    cmd_ = sceGnmCmdInit(cmd_mem_.mapped, kCmdBufferBytes, nullptr, nullptr);

    ge = sceGnmDirectMemoryAllocate(&label_mem_, 64, 64, GNM_DIRECT_MEMORY_TYPE_WC_GARLIC,
                                    GNM_PROT_CPU_GPU_RW);
    if (ge != GNM_ERROR_OK) {
      *error = "ps4 gnm device: sync label allocation failed (" +
               std::to_string(static_cast<int>(ge)) + ")";
      shutdown();
      return false;
    }

    if (!load_stage(config.shader_dir + "/clear.frag.sb", false, &clear_ps_, &stage_error) ||
        !load_stage(config.shader_dir + "/dg_2d.vert.sb", true, &vs_, &stage_error) ||
        !load_stage(config.shader_dir + "/dg_2d.frag.sb", false, &ps_, &stage_error) ||
        !create_fetch_shader(&stage_error)) {
      *error = stage_error;
      shutdown();
      return false;
    }

    std::uint8_t white[4] = {255u, 255u, 255u, 255u};
    GnmTextureUpload fallback_upload;
    fallback_upload.width = 1;
    fallback_upload.height = 1;
    fallback_upload.rgba8 = white;
    fallback_upload.size = sizeof(white);
    if (!create_texture_resource(fallback_upload, &fallback_, &stage_error)) {
      *error = stage_error;
      shutdown();
      return false;
    }

    initialized_ = true;
    return true;
  }

  void shutdown() override {
    for (auto& entry : textures_) {
      release_texture_resource(&entry.second);
    }
    textures_.clear();
    release_texture_resource(&fallback_);
    release_stage(&clear_ps_);
    release_stage(&vs_);
    release_stage(&ps_);
    release_direct(&fetch_mem_);
    release_direct(&label_mem_);
    release_direct(&cmd_mem_);
    wait_all_flips_best_effort();
    destroy_targets();
    initialized_ = false;
    in_frame_ = false;
    flip_state_ = GnmFlipQueueState{};
    flip_state_.buffer_count = kMaxBuffers;
    next_handle_ = 1;
  }

  bool isInitialized() const override { return initialized_; }

  bool resize(std::uint32_t width, std::uint32_t height, std::string* error) override {
    if (!initialized_) {
      *error = "ps4 gnm device is not initialized";
      return false;
    }
    if (in_frame_) {
      *error = "ps4 gnm device: cannot resize while a frame is active";
      return false;
    }
    if (width == 0 || height == 0 || width > kMaxGnmDimension || height > kMaxGnmDimension) {
      *error = "ps4 gnm device: invalid resize dimensions";
      return false;
    }
    if (width == width_ && height == height_) {
      return true;
    }

    // Targets and scanout buffers are replaced; shaders, command buffer and
    // textures stay alive. Retire outstanding flips before unregistering.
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

  bool createTexture(const GnmTextureUpload& upload, std::uint64_t* out_handle,
                     std::string* error) override {
    if (!initialized_) {
      *error = "ps4 gnm device is not initialized";
      return false;
    }
    if (out_handle == nullptr) {
      *error = "ps4 gnm device: null texture handle output";
      return false;
    }
    if (next_handle_ == 0) {
      *error = "ps4 gnm device: texture handle space exhausted";
      return false;
    }
    TextureResource res;
    if (!create_texture_resource(upload, &res, error)) {
      return false;
    }
    const std::uint64_t handle = next_handle_++;
    textures_.emplace(handle, res);
    *out_handle = handle;
    return true;
  }

  bool updateTexture(std::uint64_t handle, const GnmTextureUpload& upload,
                     std::string* error) override {
    if (!initialized_) {
      *error = "ps4 gnm device is not initialized";
      return false;
    }
    const auto it = textures_.find(handle);
    if (it == textures_.end()) {
      *error = "ps4 gnm device: invalid texture handle";
      return false;
    }
    TextureResource& res = it->second;
    if (!validate_upload(upload, res.width, res.height, res.format, error)) {
      return false;
    }
    std::memcpy(res.mem.mapped, upload.rgba8, upload.size);
    return true;
  }

  void destroyTexture(std::uint64_t handle) override {
    const auto it = textures_.find(handle);
    if (it == textures_.end()) {
      return;
    }
    release_texture_resource(&it->second);
    textures_.erase(it);
  }

  bool beginFrame(Color clear_color, std::string* error) override {
    if (!initialized_) {
      *error = "ps4 gnm device is not initialized";
      return false;
    }
    if (in_frame_) {
      *error = "ps4 gnm device: beginFrame called while a frame is active";
      return false;
    }

    sceGnmCmdReset(&cmd_);
    sceGnmDrawCmdInitDefaultHardwareState(&cmd_);
    sceGnmDrawCmdWaitUntilSafeForRendering(&cmd_, display_.handle,
                                           flip_state_.current_buffer);

    const GnmPrimitiveSetup primsetup = make_primitive_setup();
    sceGnmDrawCmdSetPrimitiveSetup(&cmd_, &primsetup);
    GnmBlendControl no_blend;
    std::memset(&no_blend, 0, sizeof(no_blend));
    no_blend.blendenabled = false;
    sceGnmDrawCmdSetBlendControl(&cmd_, 0, &no_blend);
    set_no_depth(&cmd_);

    // Clear recipe from freegnm-examples clearcolortarget: embedded fullscreen
    // VS + clear.frag.sb + vec4 clear colour at PS user data slot 0. Colours are
    // normalized from 0..255 bytes to [0, 1] floats.
    sceGnmDrawCmdSetEmbeddedVsShader(&cmd_, GNM_EMBEDDED_VSH_FULLSCREEN, 0);
    sceGnmDrawCmdSetPsShader(&cmd_, &clear_ps_.ps->registers);

    auto* colorbuf = static_cast<float*>(
        sceGnmCmdAllocInside(&cmd_, static_cast<std::uint32_t>(sizeof(float) * 4), 16));
    auto* descset = static_cast<ClearDescSet*>(
        sceGnmCmdAllocInside(&cmd_, static_cast<std::uint32_t>(sizeof(ClearDescSet)), 16));
    if (colorbuf == nullptr || descset == nullptr) {
      *error = "ps4 gnm device: command buffer exhausted while building clear";
      return false;
    }
    colorbuf[0] = static_cast<float>(clear_color.r) / 255.0f;
    colorbuf[1] = static_cast<float>(clear_color.g) / 255.0f;
    colorbuf[2] = static_cast<float>(clear_color.b) / 255.0f;
    colorbuf[3] = static_cast<float>(clear_color.a) / 255.0f;
    descset->buf = sceGnmCreateConstBuffer(colorbuf, static_cast<std::uint32_t>(sizeof(float) * 4));
    sceGnmDrawCmdSetPointerUserData(&cmd_, GNM_STAGE_PS, 0, descset);

    setup_viewport_canonical(&cmd_, 0, 0, width_, height_);
    sceGnmDrawCmdSetRenderTarget(&cmd_, 0, &rt_[flip_state_.current_buffer]);
    sceGnmDrawCmdSetRenderTargetMask(&cmd_, 0xf);
    sceGnmDrawCmdSetPrimitiveType(&cmd_, GNM_PT_RECTLIST);
    sceGnmDrawCmdDrawIndexAuto(&cmd_, 3);

    // Wait for the clear to retire before subsequent colour writes, using the
    // same EOP label + WAIT_REG_MEM + ACQUIRE_MEM sequence as
    // freegnm-examples gltf main.c. The label starts at a different value so
    // WAIT_REG_MEM cannot match a stale write from the previous frame.
    auto* label = static_cast<std::uint64_t*>(label_mem_.mapped);
    *label = 9;
    const std::uint64_t label_addr =
        static_cast<std::uint64_t>(reinterpret_cast<std::uintptr_t>(label));
    sceGnmDrawCmdEventWriteEop(&cmd_, GNM_CACHE_FLUSH_AND_INV_TS_EVENT, label_addr,
                               GNM_DATA_SEL_SEND_DATA64, 1);
    sceGnmDrawCmdWaitMem(&cmd_, GNM_WAIT_REG_MEM_FUNC_EQUAL, label_addr, 1, 0xffffffffu);
    sceGnmDrawCmdWaitGraphicsWrite(&cmd_, GNM_ACQUIRE_TARGET_CB0);

    in_frame_ = true;
    return true;
  }

  bool draw(const GnmDrawBatch& batch, std::string* error) override {
    if (!initialized_) {
      *error = "ps4 gnm device is not initialized";
      return false;
    }
    if (!in_frame_) {
      *error = "ps4 gnm device: draw called outside a frame";
      return false;
    }
    if (batch.vertices == nullptr || batch.vertex_count == 0 ||
        (batch.vertex_count % 3u) != 0u) {
      *error = "ps4 gnm device: draw requires non-null vertices and a positive multiple of 3";
      return false;
    }

    const GnmTexture* texture = &fallback_.texture;
    if (batch.texture_handle != kGnmFallbackTextureHandle) {
      const auto it = textures_.find(batch.texture_handle);
      if (it == textures_.end()) {
        *error = "ps4 gnm device: invalid texture handle";
        return false;
      }
      texture = &it->second.texture;
    }

    const GnmPrimitiveSetup primsetup = make_primitive_setup();
    const GnmBlendControl blend = blend_state_to_gnm(batch.state.blend);
    const GnmSampler sampler = sampler_state_to_gnm(batch.state.sampler);

    sceGnmDrawCmdSetPrimitiveSetup(&cmd_, &primsetup);
    sceGnmDrawCmdSetBlendControl(&cmd_, 0, &blend);
    set_no_depth(&cmd_);

    sceGnmDrawCmdSetVsShader(&cmd_, &vs_.vs->registers, 0);
    sceGnmDrawCmdSetPsShader(&cmd_, &ps_.ps->registers);
    sceGnmDrawCmdSetPsInputUsage(&cmd_, sceGnmVsShaderExportSemanticTable(vs_.vs),
                                 vs_.vs->numexportsemantics,
                                 sceGnmPsShaderInputSemanticTable(ps_.ps),
                                 ps_.ps->numinputsemantics);

    sceGnmDrawCmdSetPointerUserData(&cmd_, GNM_STAGE_VS, 0, fetch_mem_.mapped);

    setup_viewport_canonical(&cmd_, 0, 0, width_, height_);
    sceGnmDrawCmdSetRenderTarget(&cmd_, 0, &rt_[flip_state_.current_buffer]);
    sceGnmDrawCmdSetRenderTargetMask(&cmd_, 0xf);
    sceGnmDrawCmdSetPrimitiveType(&cmd_, GNM_PT_TRILIST);

    // The VS has no constant buffers, so only the fetch shader and vertex
    // buffer table pointers occupy VS user data slots 0 and 2. The PS needs a
    // 0x30-byte {T#, S#} descriptor set at PS user data slot 0.
    std::size_t offset = 0;
    while (offset < batch.vertex_count) {
      const std::size_t remaining = batch.vertex_count - offset;
      std::size_t chunk = std::min<std::size_t>(remaining, kMaxChunkVertices);
      chunk -= chunk % 3u;
      if (chunk == 0) {
        chunk = 3;
      }

      const std::uint32_t vertex_bytes =
          static_cast<std::uint32_t>(chunk * sizeof(Gnm2DVertex));
      auto* gpu_vertices = static_cast<Gnm2DVertex*>(sceGnmCmdAllocInside(&cmd_, vertex_bytes, 16));
      auto* vertbufs = static_cast<GnmBuffer*>(
          sceGnmCmdAllocInside(&cmd_, static_cast<std::uint32_t>(sizeof(GnmBuffer) * 3), 16));
      auto* psdesc = static_cast<Ps2DDescSet*>(
          sceGnmCmdAllocInside(&cmd_, static_cast<std::uint32_t>(sizeof(Ps2DDescSet)), 16));
      if (gpu_vertices == nullptr || vertbufs == nullptr || psdesc == nullptr) {
        *error = "ps4 gnm device: command buffer exhausted while building draw";
        return false;
      }
      std::memcpy(gpu_vertices, batch.vertices + offset, chunk * sizeof(Gnm2DVertex));

      const std::uint32_t vertex_count = static_cast<std::uint32_t>(chunk);
      vertbufs[0] = sceGnmCreateVertexBuffer(gpu_vertices, GNM_FMT_R32G32_FLOAT,
                                             sizeof(Gnm2DVertex), vertex_count);
      vertbufs[1] = sceGnmCreateVertexBuffer(reinterpret_cast<std::uint8_t*>(gpu_vertices) + 8,
                                             GNM_FMT_R32G32_FLOAT, sizeof(Gnm2DVertex),
                                             vertex_count);
      vertbufs[2] = sceGnmCreateVertexBuffer(reinterpret_cast<std::uint8_t*>(gpu_vertices) + 16,
                                             GNM_FMT_R32G32B32A32_FLOAT, sizeof(Gnm2DVertex),
                                             vertex_count);
      sceGnmDrawCmdSetPointerUserData(&cmd_, GNM_STAGE_VS, 2, vertbufs);

      psdesc->tex = *texture;
      psdesc->samp = sampler;
      sceGnmDrawCmdSetPointerUserData(&cmd_, GNM_STAGE_PS, 0, psdesc);

      sceGnmDrawCmdDrawIndexAuto(&cmd_, vertex_count);
      offset += chunk;
    }
    return true;
  }

  bool endFrame(std::string* error) override {
    if (!initialized_) {
      *error = "ps4 gnm device is not initialized";
      return false;
    }
    if (!in_frame_) {
      *error = "ps4 gnm device: endFrame called without a matching beginFrame";
      return false;
    }
    in_frame_ = false;

    sceGnmFlushGarlic();
    void* dcb_address = cmd_.beginptr;
    std::uint32_t dcb_size =
        static_cast<std::uint32_t>((cmd_.cmdptr - cmd_.beginptr) * sizeof(std::uint32_t));
    if (dcb_size == 0) {
      *error = "ps4 gnm device: empty command buffer";
      return false;
    }
    const std::int32_t res = sceGnmSubmitAndFlipCommandBuffers(
        1, &dcb_address, &dcb_size, nullptr, nullptr,
        static_cast<std::uint32_t>(display_.handle),
        flip_state_.current_buffer, 1 /* VSYNC flip */,
        static_cast<std::int64_t>(flip_state_.submitted));
    if (res != 0) {
      *error = "ps4 gnm device: sceGnmSubmitAndFlipCommandBuffers failed (" +
               std::to_string(res) + ")";
      return false;
    }
    // The flip was queued; advance the scanout index immediately so a later
    // failure cannot reuse the buffer that is being flipped. Up to
    // max_pending_flips (2 of 3) flips stay in flight asynchronously; the
    // device only waits for a scanout completion when the next render target
    // could still be pending.
    flip_state_.record_submit();

    const std::int32_t done = sceGnmSubmitDone();
    if (done != 0) {
      *error = "ps4 gnm device: sceGnmSubmitDone failed (" + std::to_string(done) + ")";
      return false;
    }

    drain_completed_flips();
    char wait_err[160];
    while (flip_state_.needs_flip_wait()) {
      wait_err[0] = '\0';
      if (!ps4::videoout_wait_flip(&display_, kFlipWaitTimeoutUs, wait_err,
                                   sizeof(wait_err))) {
        *error = std::string("ps4 gnm device: flip wait failed: ") + wait_err;
        return false;
      }
      flip_state_.record_flip_completed(1);
      drain_completed_flips();
    }
    return true;
  }

  bool captureFrame(std::vector<std::uint8_t>& rgba_out, std::string* error) const override {
    rgba_out.clear();
    *error =
        "ps4 gnm capture is not implemented: the R8G8B8A8_SRGB render targets are tiled and "
        "require sceGpa detiling (or GPU copy to linear memory) before CPU readback";
    return false;
  }

 private:
  // Consumes flip events that are already ready without blocking the render
  // thread. Only called while display_ has an open flip queue.
  void drain_completed_flips() {
    if (display_.handle < 0 || display_.flip_queue == 0) {
      return;
    }
    char poll_err[128];
    for (std::uint32_t i = 0; i <= kMaxBuffers; ++i) {
      bool flipped = false;
      poll_err[0] = '\0';
      if (!ps4::videoout_poll_flip(&display_, &flipped, poll_err,
                                   sizeof(poll_err)) ||
          !flipped) {
        break;
      }
      flip_state_.record_flip_completed(1);
    }
  }

  // Bounded best-effort retirement of every submitted flip before scanout
  // buffers are unregistered/replaced (resize, shutdown).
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

  bool create_targets_display(std::string* error) {
    char vo_err[160];
    vo_err[0] = '\0';
    if (!ps4::videoout_open_tiled(&display_, static_cast<std::int32_t>(width_),
                                  static_cast<std::int32_t>(height_), 0, vo_err, sizeof(vo_err))) {
      *error = std::string("ps4 gnm device: videoout open failed: ") + vo_err;
      return false;
    }

    const GnmGpuMode gpu = sceGnmGpuMode();
    GpaSurfaceProperties props;
    std::memset(&props, 0, sizeof(props));
    const GpaError gerr =
        sceGpaFindOptimalSurface(&props, GPA_SURFACE_COLORDISPLAY, 32, 1, false, gpu);
    if (gerr != GPA_ERR_OK) {
      *error = "ps4 gnm device: sceGpaFindOptimalSurface failed (" +
               std::to_string(static_cast<int>(gerr)) + ")";
      return false;
    }

    for (std::uint32_t i = 0; i < kMaxBuffers; ++i) {
      std::uint64_t size = 0;
      std::uint32_t alignment = 0;
      GnmError ge = sceGnmRtCreateColorTarget(&rt_[i], nullptr, GNM_FMT_R8G8B8A8_SRGB, width_,
                                              height_, 1, 1, 1, props.tilemode, gpu, &size,
                                              &alignment);
      if (ge != GNM_ERROR_OK) {
        *error = "ps4 gnm device: sceGnmRtCreateColorTarget(" + std::to_string(i) +
                 ") failed (" + std::to_string(static_cast<int>(ge)) + ")";
        return false;
      }
      ge = sceGnmDirectMemoryAllocate(&rt_mem_[i], size, alignment,
                                      GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
      if (ge != GNM_ERROR_OK) {
        *error = "ps4 gnm device: render target allocation(" + std::to_string(i) + ") failed (" +
                 std::to_string(static_cast<int>(ge)) + ")";
        return false;
      }
      sceGnmRtSetBaseAddr(&rt_[i], rt_mem_[i].mapped);
      if (!ps4::videoout_register_tiled_rt(&display_, i, rt_mem_[i].mapped, width_, height_,
                                           sceGnmRtGetPitch(&rt_[i]), vo_err, sizeof(vo_err))) {
        *error = std::string("ps4 gnm device: videoout register buffer failed: ") + vo_err;
        return false;
      }
    }
    return true;
  }

  void destroy_targets() {
    for (std::uint32_t i = 0; i < kMaxBuffers; ++i) {
      std::memset(&rt_[i], 0, sizeof(rt_[i]));
      release_direct(&rt_mem_[i]);
    }
    ps4::videoout_close(&display_);
  }

  bool create_fetch_shader(std::string* error) {
    GnmFetchShaderCreateInfo fetchci;
    std::memset(&fetchci, 0, sizeof(fetchci));
    fetchci.regs = &vs_.vs->registers;
    fetchci.vtxinputs = sceGnmVsShaderInputSemanticTable(vs_.vs);
    fetchci.numvtxinputs = vs_.vs->numinputsemantics;
    fetchci.inputusages = sceGnmVsShaderInputUsageSlotTable(vs_.vs);
    fetchci.numinputusages = vs_.vs->common.numinputusageslots;

    std::uint32_t fetchsize = 0;
    GnmError ge = sceGnmFetchShaderCalcSize(&fetchsize, &fetchci);
    if (ge != GNM_ERROR_OK || fetchsize == 0) {
      *error = "ps4 gnm device: sceGnmFetchShaderCalcSize failed (" +
               std::to_string(static_cast<int>(ge)) + ")";
      return false;
    }
    ge = sceGnmDirectMemoryAllocate(&fetch_mem_, fetchsize, GNM_ALIGNMENT_SHADER_BYTES,
                                    GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
    if (ge != GNM_ERROR_OK) {
      *error = "ps4 gnm device: fetch shader allocation failed (" +
               std::to_string(static_cast<int>(ge)) + ")";
      return false;
    }
    GnmFetchShaderResults fetchres;
    std::memset(&fetchres, 0, sizeof(fetchres));
    ge = sceGnmCreateFetchShader(fetch_mem_.mapped, fetchsize, &fetchci, &fetchres);
    if (ge != GNM_ERROR_OK) {
      *error = "ps4 gnm device: sceGnmCreateFetchShader failed (" +
               std::to_string(static_cast<int>(ge)) + ")";
      return false;
    }
    sceGnmVsRegsSetFetchShaderModifier(&vs_.vs->registers, &fetchres);
    return true;
  }

  bool validate_upload(const GnmTextureUpload& upload, std::uint32_t width, std::uint32_t height,
                       TextureFormat format, std::string* error) const {
    if (width == 0 || height == 0 || width > kMaxGnmDimension || height > kMaxGnmDimension) {
      *error = "ps4 gnm device: invalid texture dimensions";
      return false;
    }
    const std::uint64_t expected = texture_storage_size(width, height, format);
    if (expected == 0 || upload.format != format || upload.width != width ||
        upload.height != height || upload.rgba8 == nullptr || upload.size != expected) {
      *error = "ps4 gnm device: texture upload must provide texture_storage_size(w,h,format) "
               "tightly packed bytes in upload.format (RGBA8/BGRA8/R8/BC1/BC3/BC7)";
      return false;
    }
    return true;
  }

  bool create_texture_resource(const GnmTextureUpload& upload, TextureResource* out,
                               std::string* error) {
    if (!validate_upload(upload, upload.width, upload.height, upload.format, error)) {
      return false;
    }
    GnmDataFormat gnm_format = GNM_FMT_INVALID;
    if (!gnm_format_for_texture_format(upload.format, &gnm_format)) {
      *error = "ps4 gnm device: unsupported texture format for gnm upload";
      return false;
    }
    // Block-compressed formats (BC1/BC3/BC7) are stored as 4x4 block rows.
    // With GNM_TM_DISPLAY_LINEAR_GENERAL the pitch and dims are in texels and
    // OpenGNM computes sliceSize = pitch * height * bitsPerTexel / 8, so
    // rounding the dimensions up to whole 4x4 blocks makes the linear surface
    // exactly ceil(w/4)*ceil(h/4)*{8,16} bytes (the converted pack layout).
    // This is the same display-linear probe path verified by p60; the
    // production tiled THIN_1D/2D upload (p24 planner, alignment 32768) is a
    // documented handoff in docs/ps4/gnm_2d_renderer.md.
    const bool compressed = upload.format == TextureFormat::BC1 ||
                            upload.format == TextureFormat::BC3 ||
                            upload.format == TextureFormat::BC7;
    const std::uint32_t surface_w = compressed ? align_up_4(upload.width) : upload.width;
    const std::uint32_t surface_h = compressed ? align_up_4(upload.height) : upload.height;

    GnmTextureCreateInfo ci;
    std::memset(&ci, 0, sizeof(ci));
    ci.format = gnm_format;
    ci.texturetype = GNM_TEXTURE_2D;
    ci.width = surface_w;
    ci.height = surface_h;
    ci.depth = 1;
    ci.pitch = surface_w;
    ci.nummiplevels = 1;
    ci.numslices = 1;
    ci.numfragments = 1;
    ci.tilemodehint = GNM_TM_DISPLAY_LINEAR_GENERAL;
    ci.mingpumode = GNM_GPU_BASE;

    GnmError ge = sceGnmCreateTexture(&out->texture, &ci);
    if (ge != GNM_ERROR_OK) {
      *error = "ps4 gnm device: sceGnmCreateTexture failed (" +
               std::to_string(static_cast<int>(ge)) + ")";
      return false;
    }
    std::uint64_t tex_size = 0;
    std::uint32_t tex_align = 0;
    ge = sceGnmTexCalcByteSize(&tex_size, &tex_align, &out->texture);
    if (ge != GNM_ERROR_OK || tex_size < upload.size) {
      *error = "ps4 gnm device: sceGnmTexCalcByteSize failed (" +
               std::to_string(static_cast<int>(ge)) + ")";
      return false;
    }
    const std::uint64_t alloc_align = pow2_ceil(std::max<std::uint64_t>(tex_align, 256u));
    ge = sceGnmDirectMemoryAllocate(&out->mem, tex_size, alloc_align,
                                    GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
    if (ge != GNM_ERROR_OK) {
      *error = "ps4 gnm device: texture allocation failed (" +
               std::to_string(static_cast<int>(ge)) + ")";
      return false;
    }
    // Linear-general layout has pitch equal to the surface width, so the
    // tightly packed upload (raw texels or 4x4 block rows) is a flat copy.
    std::memcpy(out->mem.mapped, upload.rgba8, upload.size);
    sceGnmTexSetBaseAddress(&out->texture, out->mem.mapped);
    sceGnmTexSetMemoryType(&out->texture, GNM_MEMORY_READONLY, false);
    out->width = upload.width;
    out->height = upload.height;
    out->format = upload.format;
    out->bytes = upload.size;
    return true;
  }

  GnmDeviceConfig config_{};
  bool initialized_ = false;
  GnmFlipQueueState flip_state_{};
  bool in_frame_ = false;
  std::uint32_t width_ = 0;
  std::uint32_t height_ = 0;
  std::uint32_t cur_buffer_ = 0;
  std::uint64_t frame_counter_ = 0;
  std::uint64_t next_handle_ = 1;

  ps4::VideoOutDisplay display_{};
  GnmRenderTarget rt_[kMaxBuffers]{};
  GnmDirectMemory rt_mem_[kMaxBuffers]{};
  GnmDirectMemory cmd_mem_{};
  GnmDirectMemory label_mem_{};
  GnmCommandBuffer cmd_{};
  GnmStage clear_ps_{};
  GnmStage vs_{};
  GnmStage ps_{};
  GnmDirectMemory fetch_mem_{};

  TextureResource fallback_{};
  std::unordered_map<std::uint64_t, TextureResource> textures_;
};

}  // namespace

std::unique_ptr<Ps4GnmDevice> createPs4GnmDevice() {
  return std::make_unique<Ps4GnmDeviceImpl>();
}

}  // namespace dg::render

#else  // !DG_PS4_GNM

namespace dg::render {

std::unique_ptr<Ps4GnmDevice> createPs4GnmDevice() { return nullptr; }

}  // namespace dg::render

#endif  // DG_PS4_GNM
