// p60 PS4 GNM 2D spike: standalone textured-quad + R8-font-atlas sample.
//
// Real assets only (no placeholders, no fallback font):
//   /app0/assets/shaders/clear.frag.sb       embedded-fullscreen-VS clear pass
//   /app0/assets/shaders/sample_2d.vert.sb   2D vertex shader (positions in NDC)
//   /app0/assets/shaders/sample_2d.frag.sb   sampler2D * vertex colour
//   /app0/assets/shaders/sample_text.frag.sb R8 coverage -> alpha text
//   /app0/assets/textures/base_button_normal_.bc7  940x164 BC7 sRGB UI button
//   /app0/assets/textures/help_icon.bc3            500x500 BC3 sRGB help icon
//   /app0/assets/fonts/font_atlas_039.r8           1024x1024 R8 font atlas page
//                                                  (oswald_medium glyphs)
//
// The sample opens VideoOut on bus main, allocates three 1280x720 tiled
// A8B8G8R8_SRGB GNM render targets, renders two frames (clear + BC7 quad +
// BC3 quad + three glyph runs from the real atlas), presents them with
// sceGnmSubmitAndFlipCommandBuffers and waits for both flip events. Every
// asset is verified at runtime against the byte length and FNV-1a 64 checksum
// generated from tools/ps4/gnm_2d_sample/assets.lock.json; the glyph metrics
// come from analysis/fonts/font_atlas_manifest.json via
// scripts/gen_glyph_header.py. Print output:
//   gnm-2d-sample: ... load/status lines ...
//   gnm-2d-sample: RESULT PASS
//
// GNM/VideoOut sequences mirror the repo's PS4 GNM backend
// (src/render/ps4/ps4_gnm_device_ps4.cpp + gnm_videoout_ps4.cpp), which in
// turn transcribe PS4-OpenGNM/freegnm-examples. The sample is cross-compiled,
// linked and packaged here; executing it on a PS4 console is the remaining
// external step (see docs/ps4/gnm_2d_spike.md).
//
// Exit codes: 0 success, 3 init failure (shader/asset load or verification,
//             GNM/VideoOut setup), 4 frame build/submit/flip, 64 usage.

#include <gnm.h>
#include <orbis/VideoOut.h>
#include <orbis/libkernel.h>

#include <algorithm>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "sample_glyphs.h"

// Declared by OpenOrbis' <orbis/GnmDriver.h> and provided by
// libSceGnmDriver.sprx; declared locally like ps4_gnm_device_ps4.cpp does.
extern "C" void sceGnmFlushGarlic(void);

#ifndef ORBIS_VIDEO_OUT_ASPECT_RATIO_16_9
#define ORBIS_VIDEO_OUT_ASPECT_RATIO_16_9 0
#endif
#ifndef ORBIS_VIDEO_OUT_TILING_MODE_TILE
#define ORBIS_VIDEO_OUT_TILING_MODE_TILE 0
#endif
#ifndef ORBIS_VIDEO_OUT_PIXEL_FORMAT_A8B8G8R8_SRGB
#define ORBIS_VIDEO_OUT_PIXEL_FORMAT_A8B8G8R8_SRGB 0x80002200u
#endif

namespace {

constexpr std::uint32_t kFrameWidth = 1280;
constexpr std::uint32_t kFrameHeight = 720;
constexpr std::uint32_t kPresentationBuffers = 3;  // triple-buffered scanout
constexpr std::uint32_t kCmdBufferBytes = GNM_INDIRECT_BUFFER_MAX_BYTESIZE;
constexpr std::uint32_t kMaxChunkVertices = 16384;
constexpr std::int32_t kFlipWaitTimeoutUs = 500000;  // 500 ms per flip event

constexpr int kExitOk = 0;
constexpr int kExitInit = 3;
constexpr int kExitFrame = 4;
constexpr int kExitUsage = 64;

void log_line(const char* fmt, ...) {
  va_list args;
  va_start(args, fmt);
  std::printf("gnm-2d-sample: ");
  std::vprintf(fmt, args);
  std::printf("\n");
  std::fflush(stdout);
  va_end(args);
}

void log_error(const char* fmt, ...) {
  va_list args;
  va_start(args, fmt);
  std::fprintf(stderr, "gnm-2d-sample: ERROR: ");
  std::vfprintf(stderr, fmt, args);
  std::fprintf(stderr, "\n");
  std::fflush(stderr);
  va_end(args);
}

std::uint64_t fnv1a64(const std::uint8_t* data, std::size_t size) {
  std::uint64_t hash = 0xcbf29ce484222325ull;
  for (std::size_t i = 0; i < size; ++i) {
    hash ^= static_cast<std::uint64_t>(data[i]);
    hash *= 0x100000001b3ull;
  }
  return hash;
}

std::uint64_t pow2_ceil(std::uint64_t value) {
  std::uint64_t out = 256;
  while (out < value && out < (std::uint64_t{1} << 62)) {
    out <<= 1;
  }
  return out;
}

bool read_binary_file(const std::string& path, std::vector<std::uint8_t>* out) {
  out->clear();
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

void release_direct(GnmDirectMemory* memory) {
  if (memory == nullptr) {
    return;
  }
  if (memory->mapped || memory->allocated) {
    sceGnmDirectMemoryRelease(memory);
  }
  std::memset(memory, 0, sizeof(*memory));
}

// ---------------------------------------------------------------------------
// VideoOut (same call sequence as src/render/ps4/gnm_videoout_ps4.cpp).
// ---------------------------------------------------------------------------
struct Display {
  std::int32_t handle = -1;
  std::uintptr_t flip_queue = 0;
  std::uint32_t registered_buffers = 0;
};

bool videoout_open(Display* display, std::string* err) {
  std::memset(display, 0, sizeof(*display));
  display->handle = -1;
  const std::int32_t handle = sceVideoOutOpen(0, ORBIS_VIDEO_OUT_BUS_MAIN, 0, nullptr);
  if (handle < 0) {
    *err = "sceVideoOutOpen failed: " + std::to_string(static_cast<unsigned>(handle));
    return false;
  }
  display->handle = handle;

  OrbisVideoOutResolutionStatus status;
  std::memset(&status, 0, sizeof(status));
  if (sceVideoOutGetResolutionStatus(handle, &status) != 0) {
    *err = "sceVideoOutGetResolutionStatus failed";
    return false;
  }
  log_line("videoout open handle=%d display=%ux%u", static_cast<int>(handle),
           static_cast<unsigned>(status.width), static_cast<unsigned>(status.height));

  OrbisKernelEqueue queue = 0;
  std::int32_t res = sceKernelCreateEqueue(&queue, "gnm-2d-sample-flips");
  if (res != 0) {
    *err = "sceKernelCreateEqueue failed: " + std::to_string(res);
    return false;
  }
  display->flip_queue = reinterpret_cast<std::uintptr_t>(queue);
  res = sceVideoOutAddFlipEvent(queue, handle, nullptr);
  if (res != 0) {
    *err = "sceVideoOutAddFlipEvent failed: " + std::to_string(res);
    return false;
  }
  res = sceVideoOutSetFlipRate(handle, 0);  // 60 Hz
  if (res != 0) {
    *err = "sceVideoOutSetFlipRate failed: " + std::to_string(res);
    return false;
  }
  return true;
}

bool videoout_register_rt(Display* display, std::uint32_t index, void* tiled_base,
                          std::uint32_t width, std::uint32_t height, std::uint32_t pitch,
                          std::string* err) {
  OrbisVideoOutBufferAttribute attr;
  std::memset(&attr, 0, sizeof(attr));
  sceVideoOutSetBufferAttribute(&attr, ORBIS_VIDEO_OUT_PIXEL_FORMAT_A8B8G8R8_SRGB,
                                ORBIS_VIDEO_OUT_TILING_MODE_TILE,
                                ORBIS_VIDEO_OUT_ASPECT_RATIO_16_9, width, height, pitch);
  void* address = tiled_base;
  const std::int32_t res =
      sceVideoOutRegisterBuffers(display->handle, static_cast<std::int32_t>(index), &address, 1,
                                 &attr);
  if (res < 0) {
    *err = "sceVideoOutRegisterBuffers(" + std::to_string(index) +
           ") failed: " + std::to_string(static_cast<unsigned>(res));
    return false;
  }
  if (index + 1 > display->registered_buffers) {
    display->registered_buffers = index + 1;
  }
  return true;
}

bool videoout_wait_flip(Display* display, std::string* err) {
  if (display->handle < 0 || display->flip_queue == 0) {
    *err = "flip queue not open";
    return false;
  }
  OrbisKernelEvent event;
  std::memset(&event, 0, sizeof(event));
  std::int32_t count = 0;
  OrbisKernelUseconds timeout = static_cast<OrbisKernelUseconds>(kFlipWaitTimeoutUs);
  const std::int32_t res =
      sceKernelWaitEqueue(reinterpret_cast<OrbisKernelEqueue>(display->flip_queue), &event, 1,
                          &count, &timeout);
  if (res != 0) {
    *err = "sceKernelWaitEqueue failed: " + std::to_string(res);
    return false;
  }
  if (count <= 0) {
    *err = "flip wait timed out";
    return false;
  }
  return true;
}

bool videoout_poll_flip(Display* display, bool* flipped) {
  *flipped = false;
  if (display->handle < 0 || display->flip_queue == 0) {
    return false;
  }
  OrbisKernelEvent event;
  std::memset(&event, 0, sizeof(event));
  std::int32_t count = 0;
  OrbisKernelUseconds timeout = 1;
  const std::int32_t res =
      sceKernelWaitEqueue(reinterpret_cast<OrbisKernelEqueue>(display->flip_queue), &event, 1,
                          &count, &timeout);
  if (res == 0 && count > 0) {
    *flipped = true;
  }
  return true;
}

void videoout_close(Display* display) {
  if (display->flip_queue != 0) {
    sceKernelDeleteEqueue(reinterpret_cast<OrbisKernelEqueue>(display->flip_queue));
    display->flip_queue = 0;
  }
  if (display->handle >= 0) {
    for (std::uint32_t i = 0; i < display->registered_buffers; ++i) {
      sceVideoOutUnregisterBuffers(display->handle, static_cast<std::int32_t>(i));
    }
    sceVideoOutClose(display->handle);
    display->handle = -1;
  }
  display->registered_buffers = 0;
}

// ---------------------------------------------------------------------------
// GNM resources
// ---------------------------------------------------------------------------
struct Stage {
  GnmDirectMemory header_mem{};
  GnmDirectMemory code_mem{};
  GnmVsShader* vs = nullptr;
  GnmPsShader* ps = nullptr;
  bool loaded = false;
  std::uint32_t header_bytes = 0;
  std::uint32_t code_bytes = 0;
};

void release_stage(Stage* stage) {
  release_direct(&stage->header_mem);
  release_direct(&stage->code_mem);
  stage->vs = nullptr;
  stage->ps = nullptr;
  stage->loaded = false;
}

struct TextureResource {
  GnmDirectMemory mem{};
  GnmTexture texture{};
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  std::uint64_t bytes = 0;
  std::uint64_t gnm_bytes = 0;
  std::uint64_t fnv1a64 = 0;
};

void release_texture(TextureResource* res) {
  release_direct(&res->mem);
  std::memset(&res->texture, 0, sizeof(res->texture));
  res->width = 0;
  res->height = 0;
  res->bytes = 0;
  res->gnm_bytes = 0;
  res->fnv1a64 = 0;
}

struct Vertex {
  float x;
  float y;
  float u;
  float v;
  float r;
  float g;
  float b;
  float a;
};
static_assert(sizeof(Vertex) == 32, "Vertex must be 32 bytes");

struct ClearDescSet {
  GnmBuffer buf;
};
static_assert(sizeof(ClearDescSet) == 0x10, "ClearDescSet must be one GnmBuffer");

struct Ps2DDescSet {
  GnmTexture tex;
  GnmSampler samp;
};
static_assert(sizeof(Ps2DDescSet) == 0x30, "Ps2DDescSet must be 0x30 bytes");

GnmDataFormat bc3_srgb_format() {
  // OpenGNM's gnm_dataformat.h defines GNM_FMT_BC3_UNORM but not a named
  // BC3_SRGB constant; BC3 (DXT5) with NUM_FORMAT_SRGB is the same data
  // format encoding as BC7_SRGB/BC1_SRGB.
  GnmDataFormat fmt = GNM_DATA_FORMAT_INIT(GNM_IMG_DATA_FORMAT_BC3, GNM_IMG_NUM_FORMAT_SRGB,
                                           GNM_CHAN_X, GNM_CHAN_Y, GNM_CHAN_Z, GNM_CHAN_W);
  return fmt;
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

GnmBlendControl make_alpha_blend() {
  GnmBlendControl ctrl;
  std::memset(&ctrl, 0, sizeof(ctrl));
  ctrl.blendenabled = true;
  ctrl.colorfunc = GNM_COMB_DST_PLUS_SRC;
  ctrl.colorsrcmult = GNM_BLEND_SRC_ALPHA;
  ctrl.colordstmult = GNM_BLEND_ONE_MINUS_SRC_ALPHA;
  ctrl.separatealphaenable = true;
  ctrl.alphafunc = GNM_COMB_DST_PLUS_SRC;
  ctrl.alphasrcmult = GNM_BLEND_ONE;
  ctrl.alphadstmult = GNM_BLEND_ONE_MINUS_SRC_ALPHA;
  return ctrl;
}

GnmSampler make_bilinear_clamp_sampler() {
  GnmSampler sampler;
  std::memset(&sampler, 0, sizeof(sampler));
  sampler.clampx = GNM_TEX_CLAMP_CLAMP_LAST_TEXEL;
  sampler.clampy = GNM_TEX_CLAMP_CLAMP_LAST_TEXEL;
  sampler.xyminfilter = GNM_FILTER_BILINEAR;
  sampler.xymagfilter = GNM_FILTER_BILINEAR;
  sampler.mipfilter = GNM_MIPFILTER_POINT;
  sampler.zfilter = GNM_ZFILTER_POINT;
  sampler.minlod = 0;
  sampler.maxlod = 0xfff;
  return sampler;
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

// Canonical top-left-origin viewport: NDC (-1,-1) maps to pixel (0,0).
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

// Load a .sb produced by opengnm-psbc: header stage blob and shader code go
// into separately allocated direct memory, stage registers are fixed up to
// point at the code copy (same as ps4_gnm_device_ps4.cpp load_stage()).
bool load_stage(const std::string& path, bool vertex, Stage* out, std::string* err) {
  std::vector<std::uint8_t> blob;
  if (!read_binary_file(path, &blob)) {
    *err = "cannot read shader binary " + path;
    return false;
  }
  GnmShaderMetadata meta;
  std::memset(&meta, 0, sizeof(meta));
  GnmError ge = sceGnmShaderBinaryGetMetadata(blob.data(), blob.size(), &meta);
  if (ge != GNM_ERROR_OK) {
    *err = path + " is not a valid shader binary (GnmError " +
           std::to_string(static_cast<int>(ge)) + ")";
    return false;
  }
  const GnmShaderType want = vertex ? GNM_SHADER_VERTEX : GNM_SHADER_PIXEL;
  if (meta.type != want || meta.stage == nullptr || meta.stagesize == 0 ||
      meta.shadercode == nullptr || meta.shadercodesize == 0) {
    *err = path + " has the wrong stage type or empty stage/code";
    return false;
  }
  ge = sceGnmDirectMemoryAllocate(&out->header_mem, meta.stagesize, GNM_ALIGNMENT_SHADER_BYTES,
                                  GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
  if (ge != GNM_ERROR_OK) {
    *err = "stage header allocation failed for " + path;
    return false;
  }
  std::memcpy(out->header_mem.mapped, meta.stage, meta.stagesize);
  ge = sceGnmDirectMemoryAllocate(&out->code_mem, meta.shadercodesize, GNM_ALIGNMENT_SHADER_BYTES,
                                  GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
  if (ge != GNM_ERROR_OK) {
    *err = "stage code allocation failed for " + path;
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
    out->ps->registers.spibaryccntl = 0;  // freegnm-examples loadpshaderwithcode
  }
  out->header_bytes = meta.stagesize;
  out->code_bytes = meta.shadercodesize;
  out->loaded = true;
  return true;
}

// ---------------------------------------------------------------------------
// Sample application
// ---------------------------------------------------------------------------
struct Options {
  std::string asset_dir = "/app0/assets";
  int frames = 2;
  int hold_ms = 0;
};

class Sample {
 public:
  Sample() = default;
  ~Sample() { shutdown(); }

  bool init(const Options& options, std::string* err) {
    options_ = options;
    display_ = Display{};
    std::string path;

    // 1. Shader binaries.
    const struct {
      const char* name;
      bool vertex;
      Stage* stage;
    } shaders[] = {
        {"clear.frag.sb", false, &clear_ps_},
        {"sample_2d.vert.sb", true, &vs_2d_},
        {"sample_2d.frag.sb", false, &ps_2d_},
        {"sample_text.frag.sb", false, &ps_text_},
    };
    for (const auto& shader : shaders) {
      path = options_.asset_dir + "/shaders/" + shader.name;
      if (!load_stage(path, shader.vertex, shader.stage, err)) {
        return false;
      }
      log_line("shader %s header_bytes=%u code_bytes=%u OK", shader.name,
               static_cast<unsigned>(shader.stage->header_bytes),
               static_cast<unsigned>(shader.stage->code_bytes));
    }

    // 2. Fetch shader for sample_2d.vert's 3 input semantics.
    if (!create_fetch_shader(err)) {
      return false;
    }
    log_line("fetch shader bytes=%u OK", static_cast<unsigned>(fetch_mem_.size));

    // 3. Real textures (BC7 sRGB, BC3 sRGB, R8 UNORM) verified against lock.
    for (int i = 0; i < sample_glyphs::kAssetLockCount; ++i) {
      const sample_glyphs::AssetLock& lock = sample_glyphs::kAssetLocks[i];
      TextureResource* target = nullptr;
      GnmDataFormat fmt = GNM_FMT_INVALID;
      const std::string rel(lock.rel_path);
      if (rel == "textures/base_button_normal_.bc7") {
        target = &tex_button_;
        fmt = GNM_FMT_BC7_SRGB;
      } else if (rel == "textures/help_icon.bc3") {
        target = &tex_icon_;
        fmt = bc3_srgb_format();
      } else if (rel == "fonts/font_atlas_039.r8") {
        target = &tex_atlas_;
        fmt = GNM_FMT_R8_UNORM;
      } else {
        *err = "unexpected asset lock entry " + rel;
        return false;
      }
      if (!load_texture(options_.asset_dir + "/" + rel, lock, fmt, target, err)) {
        return false;
      }
    }

    // 4. Command buffer, sync label, render targets and VideoOut.
    GnmError ge = sceGnmDirectMemoryAllocate(&cmd_mem_, kCmdBufferBytes, 64 * 1024,
                                             GNM_DIRECT_MEMORY_TYPE_WC_GARLIC,
                                             GNM_PROT_CPU_GPU_RW);
    if (ge != GNM_ERROR_OK) {
      *err = "command buffer allocation failed";
      return false;
    }
    cmd_ = sceGnmCmdInit(cmd_mem_.mapped, kCmdBufferBytes, nullptr, nullptr);
    ge = sceGnmDirectMemoryAllocate(&label_mem_, 64, 64, GNM_DIRECT_MEMORY_TYPE_WC_GARLIC,
                                    GNM_PROT_CPU_GPU_RW);
    if (ge != GNM_ERROR_OK) {
      *err = "sync label allocation failed";
      return false;
    }

    if (!create_targets_and_display(err)) {
      return false;
    }
    log_line("targets %ux%u GNM_FMT_R8G8B8A8_SRGB tiled x%u registered", kFrameWidth, kFrameHeight,
             kPresentationBuffers);
    log_line("init OK");
    return true;
  }

  bool render_frame(int frame_index, std::string* err) {
    if (frame_index < 0) {
      *err = "negative frame index";
      return false;
    }
    const std::uint32_t buffer = static_cast<std::uint32_t>(frame_index) % kPresentationBuffers;
    sceGnmCmdReset(&cmd_);
    sceGnmDrawCmdInitDefaultHardwareState(&cmd_);
    sceGnmDrawCmdWaitUntilSafeForRendering(&cmd_, display_.handle,
                                           static_cast<std::uint32_t>(buffer));

    const GnmPrimitiveSetup primsetup = make_primitive_setup();
    GnmBlendControl no_blend;
    std::memset(&no_blend, 0, sizeof(no_blend));
    no_blend.blendenabled = false;
    sceGnmDrawCmdSetPrimitiveSetup(&cmd_, &primsetup);
    sceGnmDrawCmdSetBlendControl(&cmd_, 0, &no_blend);
    set_no_depth(&cmd_);

    // Clear pass: embedded fullscreen VS + clear.frag.sb + vec4 at PS slot 0.
    sceGnmDrawCmdSetEmbeddedVsShader(&cmd_, GNM_EMBEDDED_VSH_FULLSCREEN, 0);
    sceGnmDrawCmdSetPsShader(&cmd_, &clear_ps_.ps->registers);
    auto* colorbuf = static_cast<float*>(
        sceGnmCmdAllocInside(&cmd_, static_cast<std::uint32_t>(sizeof(float) * 4), 16));
    auto* cleardesc = static_cast<ClearDescSet*>(
        sceGnmCmdAllocInside(&cmd_, static_cast<std::uint32_t>(sizeof(ClearDescSet)), 16));
    if (colorbuf == nullptr || cleardesc == nullptr) {
      *err = "command buffer exhausted while building clear";
      return false;
    }
    colorbuf[0] = 0.045f;  // deep indigo background
    colorbuf[1] = 0.055f;
    colorbuf[2] = 0.090f;
    colorbuf[3] = 1.0f;
    cleardesc->buf = sceGnmCreateConstBuffer(colorbuf, static_cast<std::uint32_t>(sizeof(float) * 4));
    sceGnmDrawCmdSetPointerUserData(&cmd_, GNM_STAGE_PS, 0, cleardesc);
    setup_viewport_canonical(&cmd_, 0, 0, kFrameWidth, kFrameHeight);
    sceGnmDrawCmdSetRenderTarget(&cmd_, 0, &rt_[buffer]);
    sceGnmDrawCmdSetRenderTargetMask(&cmd_, 0xf);
    sceGnmDrawCmdSetPrimitiveType(&cmd_, GNM_PT_RECTLIST);
    sceGnmDrawCmdDrawIndexAuto(&cmd_, 3);

    // Retire the clear before subsequent colour writes.
    auto* label = static_cast<std::uint64_t*>(label_mem_.mapped);
    const std::uint64_t label_value = 100ull + static_cast<std::uint64_t>(frame_index);
    *label = label_value;
    const std::uint64_t label_addr =
        static_cast<std::uint64_t>(reinterpret_cast<std::uintptr_t>(label));
    sceGnmDrawCmdEventWriteEop(&cmd_, GNM_CACHE_FLUSH_AND_INV_TS_EVENT, label_addr,
                               GNM_DATA_SEL_SEND_DATA64, label_value);
    sceGnmDrawCmdWaitMem(&cmd_, GNM_WAIT_REG_MEM_FUNC_EQUAL, label_addr, label_value, 0xffffffffu);
    sceGnmDrawCmdWaitGraphicsWrite(&cmd_, GNM_ACQUIRE_TARGET_CB0);

    // Textured quads (reinterpreted as canonical NDC).
    std::uint32_t quads = 0;
    std::uint32_t vertices = 0;
    const GnmBlendControl blend = make_alpha_blend();
    const GnmSampler sampler = make_bilinear_clamp_sampler();

    // 3.1 Real BC7 sRGB UI button texture at native 940x164.
    {
      std::vector<Vertex> verts;
      append_quad(170.0f, 40.0f, 940.0f, 164.0f, 0.0f, 0.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f,
                  &verts);
      if (!draw_batch(verts, tex_button_, sampler, ps_2d_, blend, buffer, err)) {
        return false;
      }
      ++quads;
      vertices += static_cast<std::uint32_t>(verts.size());
    }

    // 3.2 Real BC3 sRGB help icon scaled 500x500 -> 400x400 at (60, 250).
    {
      std::vector<Vertex> verts;
      append_quad(60.0f, 250.0f, 400.0f, 400.0f, 0.0f, 0.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f,
                  &verts);
      if (!draw_batch(verts, tex_icon_, sampler, ps_2d_, blend, buffer, err)) {
        return false;
      }
      ++quads;
      vertices += static_cast<std::uint32_t>(verts.size());
    }

    // 3.3 Real R8 font atlas text runs (oswald_medium 48 px + 24 px glyphs).
    for (int run_index = 0; run_index < sample_glyphs::kTextRunCount; ++run_index) {
      const sample_glyphs::TextRun& run = sample_glyphs::kTextRuns[run_index];
      std::vector<Vertex> verts;
      float pen_x = 0.0f;
      int drawn_glyphs = 0;
      for (int gi = 0; gi < run.glyph_count; ++gi) {
        const sample_glyphs::Glyph& glyph = run.glyphs[gi];
        if (glyph.page >= 0 && glyph.w > 0 && glyph.h > 0) {
          if (glyph.page != sample_glyphs::kAtlasPage) {
            *err = std::string("text run ") + run.label + " references atlas page " +
                   std::to_string(glyph.page);
            return false;
          }
          const float gx = run.origin_x + pen_x + static_cast<float>(glyph.bearing_x);
          const float gy = run.baseline_y - static_cast<float>(glyph.bearing_y);
          const float inv = 1.0f / static_cast<float>(sample_glyphs::kAtlasWidth);
          const float u0 = static_cast<float>(glyph.x) * inv;
          const float v0 = static_cast<float>(glyph.y) * inv;
          const float u1 = static_cast<float>(glyph.x + glyph.w) * inv;
          const float v1 = static_cast<float>(glyph.y + glyph.h) * inv;
          append_quad(gx, gy, static_cast<float>(glyph.w), static_cast<float>(glyph.h), u0, v0, u1,
                      v1, run.color_r, run.color_g, run.color_b, run.color_a, &verts);
          ++drawn_glyphs;
        }
        pen_x += static_cast<float>(glyph.advance_q6) / 64.0f;
      }
      if (verts.empty()) {
        *err = std::string("text run ") + run.label + " produced no glyph quads";
        return false;
      }
      if (!draw_batch(verts, tex_atlas_, sampler, ps_text_, blend, buffer, err)) {
        return false;
      }
      quads += static_cast<std::uint32_t>(drawn_glyphs);
      vertices += static_cast<std::uint32_t>(verts.size());
      log_line("text run %s face=%s size_q4=%d glyphs=%d quads=%d advance_px=%.2f", run.label,
               run.face, run.size_q4, run.glyph_count, drawn_glyphs, static_cast<double>(pen_x));
    }

    // 4. Submit + flip + done.
    sceGnmFlushGarlic();
    void* dcb_address = cmd_.beginptr;
    std::uint32_t dcb_bytes =
        static_cast<std::uint32_t>((cmd_.cmdptr - cmd_.beginptr) * sizeof(std::uint32_t));
    if (dcb_bytes == 0) {
      *err = "empty command buffer";
      return false;
    }
    log_line("frame %d buffer=%u quads=%u vertices=%u dcb_bytes=%u", frame_index, buffer, quads,
             vertices, dcb_bytes);
    const std::int32_t res = sceGnmSubmitAndFlipCommandBuffers(
        1, &dcb_address, &dcb_bytes, nullptr, nullptr,
        static_cast<std::uint32_t>(display_.handle), buffer, 1 /* VSYNC flip */,
        static_cast<std::int64_t>(frame_index));
    if (res != 0) {
      *err = "sceGnmSubmitAndFlipCommandBuffers failed: " + std::to_string(res);
      return false;
    }
    ++pending_flips_;
    ++submitted_flips_;
    const std::int32_t done = sceGnmSubmitDone();
    if (done != 0) {
      *err = "sceGnmSubmitDone failed: " + std::to_string(done);
      return false;
    }
    log_line("submit flip frame=%d buffer=%u arg=%d OK", frame_index, buffer, frame_index);

    // Keep at most (kPresentationBuffers - 1) flips in flight, like the
    // backend's GnmFlipQueueState.
    drain_completed_flips();
    while (pending_flips_ >= static_cast<int>(kPresentationBuffers)) {
      if (!videoout_wait_flip(&display_, err)) {
        return false;
      }
      --pending_flips_;
      ++completed_flips_;
      drain_completed_flips();
    }
    return true;
  }

  bool finish(std::string* err) {
    drain_completed_flips();
    while (pending_flips_ > 0) {
      if (!videoout_wait_flip(&display_, err)) {
        return false;
      }
      --pending_flips_;
      ++completed_flips_;
      drain_completed_flips();
    }
    log_line("flips submitted=%d completed=%d", submitted_flips_, completed_flips_);
    if (completed_flips_ != submitted_flips_ || submitted_flips_ != options_.frames) {
      *err = "flip count mismatch: submitted=" + std::to_string(submitted_flips_) +
             " completed=" + std::to_string(completed_flips_) +
             " expected=" + std::to_string(options_.frames);
      return false;
    }
    return true;
  }

  void shutdown() {
    // Release GPU resources only after every submitted flip has completed
    // (finish() is called before shutdown(); if init failed mid-way nothing
    // was submitted yet).
    if (display_.handle >= 0 && display_.flip_queue != 0) {
      // Best-effort drain so buffers are not unregistered while in flight.
      std::string ignored;
      while (pending_flips_ > 0 && videoout_wait_flip(&display_, &ignored)) {
        --pending_flips_;
        ++completed_flips_;
      }
    }
    for (std::uint32_t i = 0; i < kPresentationBuffers; ++i) {
      std::memset(&rt_[i], 0, sizeof(rt_[i]));
      release_direct(&rt_mem_[i]);
    }
    videoout_close(&display_);
    release_texture(&tex_button_);
    release_texture(&tex_icon_);
    release_texture(&tex_atlas_);
    release_stage(&clear_ps_);
    release_stage(&vs_2d_);
    release_stage(&ps_2d_);
    release_stage(&ps_text_);
    release_direct(&fetch_mem_);
    release_direct(&label_mem_);
    release_direct(&cmd_mem_);
  }

 private:
  void drain_completed_flips() {
    if (display_.handle < 0 || display_.flip_queue == 0) {
      return;
    }
    for (std::uint32_t i = 0; i <= kPresentationBuffers; ++i) {
      bool flipped = false;
      if (!videoout_poll_flip(&display_, &flipped) || !flipped) {
        break;
      }
      if (pending_flips_ > 0) {
        --pending_flips_;
        ++completed_flips_;
      }
    }
  }

  bool create_fetch_shader(std::string* err) {
    GnmFetchShaderCreateInfo fetchci;
    std::memset(&fetchci, 0, sizeof(fetchci));
    fetchci.regs = &vs_2d_.vs->registers;
    fetchci.vtxinputs = sceGnmVsShaderInputSemanticTable(vs_2d_.vs);
    fetchci.numvtxinputs = vs_2d_.vs->numinputsemantics;
    fetchci.inputusages = sceGnmVsShaderInputUsageSlotTable(vs_2d_.vs);
    fetchci.numinputusages = vs_2d_.vs->common.numinputusageslots;
    std::uint32_t fetchsize = 0;
    GnmError ge = sceGnmFetchShaderCalcSize(&fetchsize, &fetchci);
    if (ge != GNM_ERROR_OK || fetchsize == 0) {
      *err = "sceGnmFetchShaderCalcSize failed: " + std::to_string(static_cast<int>(ge));
      return false;
    }
    ge = sceGnmDirectMemoryAllocate(&fetch_mem_, fetchsize, GNM_ALIGNMENT_SHADER_BYTES,
                                    GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
    if (ge != GNM_ERROR_OK) {
      *err = "fetch shader allocation failed";
      return false;
    }
    GnmFetchShaderResults fetchres;
    std::memset(&fetchres, 0, sizeof(fetchres));
    ge = sceGnmCreateFetchShader(fetch_mem_.mapped, fetchsize, &fetchci, &fetchres);
    if (ge != GNM_ERROR_OK) {
      *err = "sceGnmCreateFetchShader failed: " + std::to_string(static_cast<int>(ge));
      return false;
    }
    sceGnmVsRegsSetFetchShaderModifier(&vs_2d_.vs->registers, &fetchres);
    return true;
  }

  bool load_texture(const std::string& path, const sample_glyphs::AssetLock& lock,
                    GnmDataFormat format, TextureResource* out, std::string* err) {
    std::vector<std::uint8_t> bytes;
    if (!read_binary_file(path, &bytes)) {
      *err = "cannot read asset " + path;
      return false;
    }
    const std::uint64_t fnv = fnv1a64(bytes.data(), bytes.size());
    if (bytes.size() != lock.bytes || fnv != lock.fnv1a64) {
      *err = "asset lock mismatch for " + std::string(lock.rel_path) + ": got bytes=" +
             std::to_string(bytes.size()) + " fnv1a64=0x" + hex64(fnv) + " expected bytes=" +
             std::to_string(lock.bytes) + " fnv1a64=0x" + hex64(lock.fnv1a64);
      return false;
    }
    log_line("loaded asset %s bytes=%u fnv1a64=0x%s OK", lock.rel_path,
             static_cast<unsigned>(bytes.size()), hex64(fnv).c_str());

    GnmTextureCreateInfo ci;
    std::memset(&ci, 0, sizeof(ci));
    ci.format = format;
    ci.texturetype = GNM_TEXTURE_2D;
    ci.width = lock.width;
    ci.height = lock.height;
    ci.depth = 1;
    ci.pitch = lock.width;
    ci.nummiplevels = 1;
    ci.numslices = 1;
    ci.numfragments = 1;
    ci.tilemodehint = GNM_TM_DISPLAY_LINEAR_GENERAL;
    ci.mingpumode = GNM_GPU_BASE;
    GnmError ge = sceGnmCreateTexture(&out->texture, &ci);
    if (ge != GNM_ERROR_OK) {
      *err = "sceGnmCreateTexture(" + std::string(lock.rel_path) + ") failed: " +
             std::to_string(static_cast<int>(ge));
      return false;
    }
    std::uint64_t tex_size = 0;
    std::uint32_t tex_align = 0;
    ge = sceGnmTexCalcByteSize(&tex_size, &tex_align, &out->texture);
    if (ge != GNM_ERROR_OK) {
      *err = "sceGnmTexCalcByteSize(" + std::string(lock.rel_path) + ") failed: " +
             std::to_string(static_cast<int>(ge));
      return false;
    }
    if (tex_size != lock.bytes) {
      *err = "GNM surface size mismatch for " + std::string(lock.rel_path) + ": gnm_bytes=" +
             std::to_string(tex_size) + " expected=" + std::to_string(lock.bytes);
      return false;
    }
    const std::uint64_t alloc_align = pow2_ceil(std::max<std::uint64_t>(tex_align, 256u));
    ge = sceGnmDirectMemoryAllocate(&out->mem, tex_size, alloc_align,
                                    GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
    if (ge != GNM_ERROR_OK) {
      *err = "texture allocation failed for " + std::string(lock.rel_path) + ": " +
             std::to_string(static_cast<int>(ge));
      return false;
    }
    // GNM_TM_DISPLAY_LINEAR_GENERAL with pitch == width is a flat tightly
    // packed copy for uncompressed R8 and 4x4 block-compressed BC7/BC3
    // (940, 500 and 1024 are all multiples of 4).
    std::memcpy(out->mem.mapped, bytes.data(), bytes.size());
    sceGnmTexSetBaseAddress(&out->texture, out->mem.mapped);
    sceGnmTexSetMemoryType(&out->texture, GNM_MEMORY_READONLY, false);
    out->width = lock.width;
    out->height = lock.height;
    out->bytes = static_cast<std::uint64_t>(bytes.size());
    out->gnm_bytes = tex_size;
    out->fnv1a64 = fnv;
    log_line("texture %s %ux%u %s gnm_bytes=%u align=%u OK", lock.rel_path,
             static_cast<unsigned>(lock.width), static_cast<unsigned>(lock.height),
             lock.gnm_format, static_cast<unsigned>(tex_size), static_cast<unsigned>(alloc_align));
    return true;
  }

  bool create_targets_and_display(std::string* err) {
    if (!videoout_open(&display_, err)) {
      return false;
    }
    const GnmGpuMode gpu = sceGnmGpuMode();
    GpaSurfaceProperties props;
    std::memset(&props, 0, sizeof(props));
    const GpaError gerr =
        sceGpaFindOptimalSurface(&props, GPA_SURFACE_COLORDISPLAY, 32, 1, false, gpu);
    if (gerr != GPA_ERR_OK) {
      *err = "sceGpaFindOptimalSurface failed: " + std::to_string(static_cast<int>(gerr));
      return false;
    }
    for (std::uint32_t i = 0; i < kPresentationBuffers; ++i) {
      std::uint64_t size = 0;
      std::uint32_t alignment = 0;
      GnmError ge = sceGnmRtCreateColorTarget(&rt_[i], nullptr, GNM_FMT_R8G8B8A8_SRGB, kFrameWidth,
                                              kFrameHeight, 1, 1, 1, props.tilemode, gpu, &size,
                                              &alignment);
      if (ge != GNM_ERROR_OK) {
        *err = "sceGnmRtCreateColorTarget(" + std::to_string(i) + ") failed: " +
               std::to_string(static_cast<int>(ge));
        return false;
      }
      ge = sceGnmDirectMemoryAllocate(&rt_mem_[i], size, alignment,
                                      GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
      if (ge != GNM_ERROR_OK) {
        *err = "render target allocation(" + std::to_string(i) + ") failed: " +
               std::to_string(static_cast<int>(ge));
        return false;
      }
      sceGnmRtSetBaseAddr(&rt_[i], rt_mem_[i].mapped);
      log_line("render target %u bytes=%u align=%u pitch=%u tilemode=0x%x", i,
               static_cast<unsigned>(size), static_cast<unsigned>(alignment),
               static_cast<unsigned>(sceGnmRtGetPitch(&rt_[i])),
               static_cast<unsigned>(props.tilemode));
      if (!videoout_register_rt(&display_, i, rt_mem_[i].mapped, kFrameWidth, kFrameHeight,
                                sceGnmRtGetPitch(&rt_[i]), err)) {
        return false;
      }
    }
    return true;
  }

  bool draw_batch(const std::vector<Vertex>& verts, const TextureResource& texture,
                  const GnmSampler& sampler, const Stage& ps, const GnmBlendControl& blend,
                  std::uint32_t buffer, std::string* err) {
    if (verts.empty() || (verts.size() % 3u) != 0u) {
      *err = "draw batch vertex count must be a positive multiple of 3";
      return false;
    }
    const GnmPrimitiveSetup primsetup = make_primitive_setup();
    sceGnmDrawCmdSetPrimitiveSetup(&cmd_, &primsetup);
    sceGnmDrawCmdSetBlendControl(&cmd_, 0, &blend);
    set_no_depth(&cmd_);
    sceGnmDrawCmdSetVsShader(&cmd_, &vs_2d_.vs->registers, 0);
    sceGnmDrawCmdSetPsShader(&cmd_, &ps.ps->registers);
    sceGnmDrawCmdSetPsInputUsage(&cmd_, sceGnmVsShaderExportSemanticTable(vs_2d_.vs),
                                 vs_2d_.vs->numexportsemantics,
                                 sceGnmPsShaderInputSemanticTable(ps.ps),
                                 ps.ps->numinputsemantics);
    sceGnmDrawCmdSetPointerUserData(&cmd_, GNM_STAGE_VS, 0, fetch_mem_.mapped);
    setup_viewport_canonical(&cmd_, 0, 0, kFrameWidth, kFrameHeight);
    sceGnmDrawCmdSetRenderTarget(&cmd_, 0, &rt_[buffer]);
    sceGnmDrawCmdSetRenderTargetMask(&cmd_, 0xf);
    sceGnmDrawCmdSetPrimitiveType(&cmd_, GNM_PT_TRILIST);

    std::size_t offset = 0;
    while (offset < verts.size()) {
      std::size_t chunk = std::min<std::size_t>(verts.size() - offset, kMaxChunkVertices);
      chunk -= chunk % 3u;
      if (chunk == 0) {
        chunk = 3;
      }
      const std::uint32_t vertex_bytes = static_cast<std::uint32_t>(chunk * sizeof(Vertex));
      auto* gpu_vertices = static_cast<Vertex*>(sceGnmCmdAllocInside(&cmd_, vertex_bytes, 16));
      auto* vertbufs = static_cast<GnmBuffer*>(
          sceGnmCmdAllocInside(&cmd_, static_cast<std::uint32_t>(sizeof(GnmBuffer) * 3), 16));
      auto* psdesc = static_cast<Ps2DDescSet*>(
          sceGnmCmdAllocInside(&cmd_, static_cast<std::uint32_t>(sizeof(Ps2DDescSet)), 16));
      if (gpu_vertices == nullptr || vertbufs == nullptr || psdesc == nullptr) {
        *err = "command buffer exhausted while building a 2D draw";
        return false;
      }
      std::memcpy(gpu_vertices, verts.data() + offset, chunk * sizeof(Vertex));
      const std::uint32_t vertex_count = static_cast<std::uint32_t>(chunk);
      vertbufs[0] = sceGnmCreateVertexBuffer(gpu_vertices, GNM_FMT_R32G32_FLOAT, sizeof(Vertex),
                                             vertex_count);
      vertbufs[1] = sceGnmCreateVertexBuffer(reinterpret_cast<std::uint8_t*>(gpu_vertices) + 8,
                                             GNM_FMT_R32G32_FLOAT, sizeof(Vertex), vertex_count);
      vertbufs[2] = sceGnmCreateVertexBuffer(reinterpret_cast<std::uint8_t*>(gpu_vertices) + 16,
                                             GNM_FMT_R32G32B32A32_FLOAT, sizeof(Vertex),
                                             vertex_count);
      sceGnmDrawCmdSetPointerUserData(&cmd_, GNM_STAGE_VS, 2, vertbufs);
      psdesc->tex = texture.texture;
      psdesc->samp = sampler;
      sceGnmDrawCmdSetPointerUserData(&cmd_, GNM_STAGE_PS, 0, psdesc);
      sceGnmDrawCmdDrawIndexAuto(&cmd_, vertex_count);
      offset += chunk;
    }
    return true;
  }

  void append_quad(float x, float y, float w, float h, float u0, float v0, float u1, float v1,
                   float r, float g, float b, float a, std::vector<Vertex>* out) const {
    const float x0 = (x / static_cast<float>(kFrameWidth)) * 2.0f - 1.0f;
    const float y0 = (y / static_cast<float>(kFrameHeight)) * 2.0f - 1.0f;
    const float x1 = ((x + w) / static_cast<float>(kFrameWidth)) * 2.0f - 1.0f;
    const float y1 = ((y + h) / static_cast<float>(kFrameHeight)) * 2.0f - 1.0f;
    const Vertex tl{x0, y0, u0, v0, r, g, b, a};
    const Vertex tr{x1, y0, u1, v0, r, g, b, a};
    const Vertex br{x1, y1, u1, v1, r, g, b, a};
    const Vertex bl{x0, y1, u0, v1, r, g, b, a};
    out->push_back(tl);
    out->push_back(tr);
    out->push_back(br);
    out->push_back(tl);
    out->push_back(br);
    out->push_back(bl);
  }

  static std::string hex64(std::uint64_t value) {
    char buf[32];
    std::snprintf(buf, sizeof(buf), "%016llx", static_cast<unsigned long long>(value));
    return std::string(buf);
  }

  Options options_{};
  Display display_{};
  GnmRenderTarget rt_[kPresentationBuffers]{};
  GnmDirectMemory rt_mem_[kPresentationBuffers]{};
  GnmDirectMemory cmd_mem_{};
  GnmDirectMemory label_mem_{};
  GnmCommandBuffer cmd_{};
  GnmDirectMemory fetch_mem_{};
  Stage clear_ps_{};
  Stage vs_2d_{};
  Stage ps_2d_{};
  Stage ps_text_{};
  TextureResource tex_button_{};
  TextureResource tex_icon_{};
  TextureResource tex_atlas_{};
  int pending_flips_ = 0;
  int submitted_flips_ = 0;
  int completed_flips_ = 0;
};

void print_usage() {
  std::printf(
      "usage: gnm_2d_sample [--asset-dir DIR] [--frames N] [--hold-ms N]\n"
      "  --asset-dir DIR  directory holding shaders/, textures/, fonts/\n"
      "                   (default /app0/assets or $GNM_2D_SAMPLE_ASSET_DIR)\n"
      "  --frames N       frames to render and flip (default 2, 1..1000)\n"
      "  --hold-ms N      sleep N ms between frames (default 0, use with\n"
      "                   --frames 120 for visual console capture)\n");
}

bool parse_int(const char* text, int* out) {
  if (text == nullptr || *text == '\0') {
    return false;
  }
  char* end = nullptr;
  const long value = std::strtol(text, &end, 10);
  if (end == text || *end != '\0' || value < 0 || value > 1000000) {
    return false;
  }
  *out = static_cast<int>(value);
  return true;
}

}  // namespace

int main(int argc, char** argv) {
  Options options;
  if (const char* env_dir = std::getenv("GNM_2D_SAMPLE_ASSET_DIR")) {
    if (*env_dir != '\0') {
      options.asset_dir = env_dir;
    }
  }
  for (int i = 1; i < argc; ++i) {
    const std::string arg(argv[i]);
    if (arg == "--help" || arg == "-h") {
      print_usage();
      return kExitOk;
    }
    if (arg == "--asset-dir" && i + 1 < argc) {
      options.asset_dir = argv[++i];
    } else if (arg == "--frames" && i + 1 < argc) {
      if (!parse_int(argv[++i], &options.frames) || options.frames < 1 || options.frames > 1000) {
        log_error("--frames must be in 1..1000");
        return kExitUsage;
      }
    } else if (arg == "--hold-ms" && i + 1 < argc) {
      if (!parse_int(argv[++i], &options.hold_ms) || options.hold_ms > 60000) {
        log_error("--hold-ms must be in 0..60000");
        return kExitUsage;
      }
    } else {
      log_error("unknown or incomplete argument: %s", arg.c_str());
      print_usage();
      return kExitUsage;
    }
  }

  log_line("starting p60 GNM 2D sample: asset_dir=%s frames=%d hold_ms=%d", options.asset_dir.c_str(),
           options.frames, options.hold_ms);

  Sample sample;
  std::string err;
  if (!sample.init(options, &err)) {
    log_error("init failed: %s", err.c_str());
    log_line("RESULT FAIL");
    return kExitInit;
  }
  for (int frame = 0; frame < options.frames; ++frame) {
    if (!sample.render_frame(frame, &err)) {
      log_error("frame %d failed: %s", frame, err.c_str());
      log_line("RESULT FAIL");
      return kExitFrame;
    }
    if (options.hold_ms > 0 && frame + 1 < options.frames) {
      sceKernelUsleep(static_cast<unsigned int>(options.hold_ms) * 1000u);
    }
  }
  if (!sample.finish(&err)) {
    log_error("flip completion failed: %s", err.c_str());
    log_line("RESULT FAIL");
    return kExitFrame;
  }
  int glyph_quads = 0;
  for (int run = 0; run < sample_glyphs::kTextRunCount; ++run) {
    const sample_glyphs::TextRun& text = sample_glyphs::kTextRuns[run];
    for (int g = 0; g < text.glyph_count; ++g) {
      if (text.glyphs[g].page >= 0 && text.glyphs[g].w > 0 && text.glyphs[g].h > 0) {
        ++glyph_quads;
      }
    }
  }
  log_line("frames=%d flips=%d shaders=4 textures=3 text_runs=%d glyph_quads=%d total_quads=%d",
           options.frames, options.frames, sample_glyphs::kTextRunCount, glyph_quads,
           glyph_quads + 2);
  log_line("RESULT PASS");
  return kExitOk;
}
