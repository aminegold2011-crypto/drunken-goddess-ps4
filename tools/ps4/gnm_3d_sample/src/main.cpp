// p61 PS4 GNM 3D spike: standalone skinned-mesh sample.
//
// Real assets only (no placeholders):
//   /app0/assets/mesh.dat                    DGSM v1 container converted from
//                                            the real SM_GothicKnight01.glb
//                                            (4 primitives, 16,782 vertices,
//                                            28,578 triangles, 4 x 256x256
//                                            RGBA8 sRGB textures)
//   /app0/assets/shaders/clear.frag.sb       embedded-fullscreen-VS clear pass
//   /app0/assets/shaders/skinned_mesh.vert.sb LBS + per-vertex Lambert VS
//   /app0/assets/shaders/skinned_mesh.frag.sb textured lit PS
//
// The sample opens VideoOut on bus main, allocates three 512x512 tiled
// A8B8G8R8_SRGB GNM render targets and a 512x512 Z32 depth render target,
// verifies mesh.dat against the generated asset lock (bytes, FNV-1a 64, DGSM
// structure, per-primitive counts/offsets/texture checksums), uploads the
// vertex/index streams and four RGBA8 sRGB textures, renders two frames
// (even = rest pose, odd = synthetic 8-bone posed frame), and presents them
// with sceGnmSubmitAndFlipCommandBuffers. Print output:
//   gnm-3d-sample: ... load/status lines ...
//   gnm-3d-sample: RESULT PASS
//
// The game has no USkeletalMesh assets; the 8-bone LBS rig and pose are
// synthetic and documented in docs/ps4/gnm_3d_spike.md. Mesh geometry, UVs,
// normals and textures are real converted game assets. GNM/VideoOut sequences
// mirror the repo's PS4 GNM backend (p60 2D sample +
// src/render/ps4/ps4_gnm_device_ps4.cpp). Cross-compiled, linked and packaged
// here; executing on a PS4 console is the remaining external step.
//
// Exit codes: 0 success, 3 init failure (shader/mesh/asset verification,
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

#include "asset_lock.h"
#include "dgsm_container.h"
#include "skinning_math.h"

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

namespace skin = dg::skin;

constexpr std::uint32_t kFrameWidth = 512;
constexpr std::uint32_t kFrameHeight = 512;
constexpr std::uint32_t kPresentationBuffers = 3;  // triple-buffered scanout
constexpr std::uint32_t kCmdBufferBytes = GNM_INDIRECT_BUFFER_MAX_BYTESIZE;
constexpr std::int32_t kFlipWaitTimeoutUs = 500000;  // 500 ms per flip event
constexpr std::uint32_t kNumPrimitives = dg_3d_assets::kNumPrimitives;
constexpr float kFrameAspect = static_cast<float>(kFrameWidth) /
                               static_cast<float>(kFrameHeight);
static_assert(kFrameWidth == skin::kViewportWidthHost, "host reference width");
static_assert(kFrameHeight == skin::kViewportHeightHost, "host reference height");
static_assert(dg_3d_assets::kVertexStride == skin::kDgsmVertexStride, "vertex stride");

constexpr int kExitOk = 0;
constexpr int kExitInit = 3;
constexpr int kExitFrame = 4;
constexpr int kExitUsage = 64;

void log_line(const char* fmt, ...) {
  va_list args;
  va_start(args, fmt);
  std::printf("gnm-3d-sample: ");
  std::vprintf(fmt, args);
  std::printf("\n");
  std::fflush(stdout);
  va_end(args);
}

void log_error(const char* fmt, ...) {
  va_list args;
  va_start(args, fmt);
  std::fprintf(stderr, "gnm-3d-sample: ERROR: ");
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

std::string hex64(std::uint64_t value) {
  char buf[32];
  std::snprintf(buf, sizeof(buf), "%016llx", static_cast<unsigned long long>(value));
  return std::string(buf);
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
  std::int32_t res = sceKernelCreateEqueue(&queue, "gnm-3d-sample-flips");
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

struct ClearDescSet {
  GnmBuffer buf;
};
static_assert(sizeof(ClearDescSet) == 0x10, "ClearDescSet must be one GnmBuffer");

struct VsConstDescSet {
  GnmBuffer buf;
};
static_assert(sizeof(VsConstDescSet) == 0x10, "VsConstDescSet must be one GnmBuffer");

struct PsTexDescSet {
  GnmTexture tex;
  GnmSampler samp;
};
static_assert(sizeof(PsTexDescSet) == 0x30, "PsTexDescSet must be 0x30 bytes");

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

GnmSampler make_bilinear_repeat_sampler() {
  GnmSampler sampler;
  std::memset(&sampler, 0, sizeof(sampler));
  sampler.clampx = GNM_TEX_CLAMP_WRAP;
  sampler.clampy = GNM_TEX_CLAMP_WRAP;
  sampler.clampz = GNM_TEX_CLAMP_WRAP;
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

GnmDepthStencilControl make_mesh_depth_control() {
  GnmDepthStencilControl ds;
  std::memset(&ds, 0, sizeof(ds));
  ds.zwrite = true;
  ds.zfunc = GNM_DEPTH_COMPARE_LESS;
  ds.stencilfunc = GNM_DEPTH_COMPARE_NEVER;
  ds.stencilbackfunc = GNM_DEPTH_COMPARE_NEVER;
  ds.separatestencilenable = false;
  ds.depthenable = true;
  ds.stencilenable = false;
  ds.depthboundsenable = false;
  return ds;
}

GnmDbRenderControl make_db_control(bool clear_depth) {
  GnmDbRenderControl db;
  std::memset(&db, 0, sizeof(db));
  db.depthclearenable = clear_depth;
  db.stencilclearenable = false;
  db.htileresummarizeenable = false;
  db.depthwritebackpol = false;
  db.stencilwritebackpol = false;
  db.forcedepthdecompress = false;
  db.copycentroidenable = false;
  db.copysampleindex = 0;
  db.copydepthtocolorenable = false;
  db.copystenciltocolorenable = false;
  return db;
}

// Top-left-origin GNM viewport for the OpenGL-style y-up clip space emitted by
// shaders/skinned_mesh.vert.glsl (mat_perspective_gl in skinning_math.h).
// GNM window y = scale[1] * ndc.y + offset[1] with y = 0 at the top scanline
// of the render target, so a NEGATIVE scale[1] maps ndc.y = +1 to the top row
// and ndc.y = -1 to the bottom row: y = -H/2*ndc.y + H/2, matching
// host_reference.cpp (`s.sy = (0.5 - ndc_y*0.5)*H`). Do not copy the positive
// scale[1] used by the Vulkan-style y-down samples (p60 2D clear). X stays
// x = W/2*ndc.x + W/2 and depth z = 0.5*ndc.z + 0.5 (clip z in [-w,+w]).
void setup_viewport_canonical(GnmCommandBuffer* cmd, std::uint32_t left, std::uint32_t top,
                              std::uint32_t right, std::uint32_t bottom) {
  const float width = static_cast<float>(right - left);
  const float height = static_cast<float>(bottom - top);
  GnmSetViewportInfo vp;
  std::memset(&vp, 0, sizeof(vp));
  vp.dmin = 0.0f;
  vp.dmax = 1.0f;
  vp.scale[0] = width * 0.5f;
  vp.scale[1] = -height * 0.5f;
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
  sceGnmDrawCmdSetScreenScissor(cmd, static_cast<std::int32_t>(left),
                                static_cast<std::int32_t>(top),
                                static_cast<std::int32_t>(right),
                                static_cast<std::int32_t>(bottom));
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
        {"skinned_mesh.vert.sb", true, &vs_mesh_},
        {"skinned_mesh.frag.sb", false, &ps_mesh_},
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

    // 2. Fetch shader for skinned_mesh.vert's 5 input semantics.
    if (!create_fetch_shader(err)) {
      return false;
    }
    log_line("fetch shader bytes=%u sgprs=%u vgprcompcnt=%u OK",
             static_cast<unsigned>(fetch_mem_.size),
             static_cast<unsigned>(fetch_results_.sgprs),
             static_cast<unsigned>(fetch_results_.vgprcompcnt));

    // 3. Real converted mesh container + its four RGBA8 sRGB textures.
    if (!load_mesh_and_textures(options_.asset_dir, err)) {
      return false;
    }
    sampler_ = make_bilinear_repeat_sampler();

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
    const bool posed = (frame_index & 1) != 0;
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

    // Clear pass: embedded fullscreen VS + clear.frag.sb + linearised vec4 at
    // PS user-data slot 2 (the compiled PTR_RESOURCETABLE startreg). The
    // render target is sRGB, so the shader writes linear values that encode
    // to the host reference clear bytes (14,17,22,255).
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
    const skin::CameraAndLight cam = skin::camera_and_light();
    colorbuf[0] = skin::srgb_to_linear(static_cast<float>(cam.clear_rgba[0]) / 255.0f);
    colorbuf[1] = skin::srgb_to_linear(static_cast<float>(cam.clear_rgba[1]) / 255.0f);
    colorbuf[2] = skin::srgb_to_linear(static_cast<float>(cam.clear_rgba[2]) / 255.0f);
    colorbuf[3] = 1.0f;
    cleardesc->buf = sceGnmCreateConstBuffer(colorbuf, static_cast<std::uint32_t>(sizeof(float) * 4));
    sceGnmDrawCmdSetPointerUserData(&cmd_, GNM_STAGE_PS, 2, cleardesc);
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

    // Mesh pass: 4 indexed draws over the real SM_GothicKnight01 primitives.
    skin::SkinConstants constants{};
    skin::fill_constants(&constants, posed, kFrameAspect);
    sceGnmDrawCmdSetDepthStencilControl(&cmd_, &depth_control_);
    sceGnmDrawCmdSetDepthClearValue(&cmd_, 1.0f);
    sceGnmDrawCmdSetDepthRenderTarget(&cmd_, &drt_);
    sceGnmDrawCmdSetVsShader(&cmd_, &vs_mesh_.vs->registers, 0);
    sceGnmDrawCmdSetPsShader(&cmd_, &ps_mesh_.ps->registers);
    sceGnmDrawCmdSetPsInputUsage(&cmd_, sceGnmVsShaderExportSemanticTable(vs_mesh_.vs),
                                 vs_mesh_.vs->numexportsemantics,
                                 sceGnmPsShaderInputSemanticTable(ps_mesh_.ps),
                                 ps_mesh_.ps->numinputsemantics);
    sceGnmDrawCmdSetPointerUserData(&cmd_, GNM_STAGE_VS, 2, fetch_mem_.mapped);
    setup_viewport_canonical(&cmd_, 0, 0, kFrameWidth, kFrameHeight);
    sceGnmDrawCmdSetRenderTarget(&cmd_, 0, &rt_[buffer]);
    sceGnmDrawCmdSetRenderTargetMask(&cmd_, 0xf);
    sceGnmDrawCmdSetIndexSize(&cmd_, GNM_INDEX_32, GNM_POLICY_LRU);
    sceGnmDrawCmdSetPrimitiveType(&cmd_, GNM_PT_TRILIST);

    std::uint32_t draw_calls = 0;
    std::uint32_t triangles = 0;
    for (std::uint32_t i = 0; i < kNumPrimitives; ++i) {
      const dg_3d_assets::PrimLock& lock = dg_3d_assets::kPrims[i];
      GnmDbRenderControl db = make_db_control(i == 0);
      sceGnmDrawCmdSetDbRenderControl(&cmd_, &db);

      auto* gpu_constants = static_cast<skin::SkinConstants*>(
          sceGnmCmdAllocInside(&cmd_, static_cast<std::uint32_t>(sizeof(skin::SkinConstants)), 16));
      auto* constdesc = static_cast<VsConstDescSet*>(
          sceGnmCmdAllocInside(&cmd_, static_cast<std::uint32_t>(sizeof(VsConstDescSet)), 16));
      auto* vertbufs = static_cast<GnmBuffer*>(
          sceGnmCmdAllocInside(&cmd_, static_cast<std::uint32_t>(sizeof(GnmBuffer) * 5), 16));
      auto* psdesc = static_cast<PsTexDescSet*>(
          sceGnmCmdAllocInside(&cmd_, static_cast<std::uint32_t>(sizeof(PsTexDescSet)), 16));
      if (gpu_constants == nullptr || constdesc == nullptr || vertbufs == nullptr ||
          psdesc == nullptr) {
        *err = "command buffer exhausted while building mesh primitive " + std::to_string(i);
        return false;
      }
      std::memcpy(gpu_constants, &constants, sizeof(constants));
      constdesc->buf = sceGnmCreateConstBuffer(gpu_constants,
                                               static_cast<std::uint32_t>(sizeof(skin::SkinConstants)));

      auto* vbase = static_cast<std::uint8_t*>(mesh_mem_.mapped) + lock.vertex_offset;
      vertbufs[0] = sceGnmCreateVertexBuffer(vbase + 0, GNM_FMT_R32G32B32_FLOAT,
                                             dg_3d_assets::kVertexStride, lock.vertex_count);
      vertbufs[1] = sceGnmCreateVertexBuffer(vbase + 12, GNM_FMT_R32G32B32_FLOAT,
                                             dg_3d_assets::kVertexStride, lock.vertex_count);
      vertbufs[2] = sceGnmCreateVertexBuffer(vbase + 24, GNM_FMT_R32G32_FLOAT,
                                             dg_3d_assets::kVertexStride, lock.vertex_count);
      vertbufs[3] = sceGnmCreateVertexBuffer(vbase + 32, GNM_FMT_R32G32B32A32_FLOAT,
                                             dg_3d_assets::kVertexStride, lock.vertex_count);
      vertbufs[4] = sceGnmCreateVertexBuffer(vbase + 48, GNM_FMT_R32G32B32A32_FLOAT,
                                             dg_3d_assets::kVertexStride, lock.vertex_count);

      psdesc->tex = textures_[i].texture;
      psdesc->samp = sampler_;
      sceGnmDrawCmdSetPointerUserData(&cmd_, GNM_STAGE_VS, 4, vertbufs);
      sceGnmDrawCmdSetPointerUserData(&cmd_, GNM_STAGE_VS, 8, constdesc);
      sceGnmDrawCmdSetPointerUserData(&cmd_, GNM_STAGE_PS, 2, psdesc);

      auto* indices = static_cast<std::uint8_t*>(mesh_mem_.mapped) + lock.index_offset;
      sceGnmDrawCmdDrawIndex(&cmd_, lock.index_count, indices);
      ++draw_calls;
      triangles += lock.index_count / 3u;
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
    log_line("frame %d buffer=%u pose=%s draw_calls=%u triangles=%u dcb_bytes=%u", frame_index,
             static_cast<unsigned>(buffer), posed ? "posed" : "rest",
             static_cast<unsigned>(draw_calls), static_cast<unsigned>(triangles),
             static_cast<unsigned>(dcb_bytes));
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
    std::memset(&drt_, 0, sizeof(drt_));
    release_direct(&depth_mem_);
    videoout_close(&display_);
    for (std::uint32_t i = 0; i < kNumPrimitives; ++i) {
      release_texture(&textures_[i]);
    }
    release_direct(&mesh_mem_);
    release_stage(&clear_ps_);
    release_stage(&vs_mesh_);
    release_stage(&ps_mesh_);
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
    fetchci.regs = &vs_mesh_.vs->registers;
    fetchci.vtxinputs = sceGnmVsShaderInputSemanticTable(vs_mesh_.vs);
    fetchci.numvtxinputs = vs_mesh_.vs->numinputsemantics;
    fetchci.inputusages = sceGnmVsShaderInputUsageSlotTable(vs_mesh_.vs);
    fetchci.numinputusages = vs_mesh_.vs->common.numinputusageslots;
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
    std::memset(&fetch_results_, 0, sizeof(fetch_results_));
    ge = sceGnmCreateFetchShader(fetch_mem_.mapped, fetchsize, &fetchci, &fetch_results_);
    if (ge != GNM_ERROR_OK) {
      *err = "sceGnmCreateFetchShader failed: " + std::to_string(static_cast<int>(ge));
      return false;
    }
    sceGnmVsRegsSetFetchShaderModifier(&vs_mesh_.vs->registers, &fetch_results_);
    return true;
  }

  bool load_mesh_and_textures(const std::string& asset_dir, std::string* err) {
    const std::string path = asset_dir + "/" + dg_3d_assets::kMeshFile;
    std::vector<std::uint8_t> bytes;
    if (!read_binary_file(path, &bytes)) {
      *err = "cannot read asset " + path;
      return false;
    }
    const std::uint64_t fnv = fnv1a64(bytes.data(), bytes.size());
    if (bytes.size() != dg_3d_assets::kMeshBytes || fnv != dg_3d_assets::kMeshFnv1a64) {
      *err = "mesh asset lock mismatch for " + std::string(dg_3d_assets::kMeshFile) +
             ": got bytes=" + std::to_string(bytes.size()) + " fnv1a64=0x" + hex64(fnv) +
             " expected bytes=" + std::to_string(dg_3d_assets::kMeshBytes) +
             " fnv1a64=0x" + hex64(dg_3d_assets::kMeshFnv1a64);
      return false;
    }
    log_line("loaded asset %s bytes=%u fnv1a64=0x%s OK", dg_3d_assets::kMeshFile,
             static_cast<unsigned>(bytes.size()), hex64(fnv).c_str());

    skin::DgsmView view;
    if (!skin::dgsm_parse(bytes.data(), bytes.size(), &view)) {
      *err = "mesh.dat failed DGSM v1 structural validation";
      return false;
    }
    if (view.num_primitives != kNumPrimitives ||
        view.prims[0].tex_width != dg_3d_assets::kPrims[0].tex_width) {
      *err = "mesh.dat primitive count/header disagrees with generated asset lock";
      return false;
    }
    std::uint32_t total_vertices = 0;
    std::uint32_t total_indices = 0;
    for (std::uint32_t i = 0; i < kNumPrimitives; ++i) {
      const dg_3d_assets::PrimLock& lock = dg_3d_assets::kPrims[i];
      const skin::DgsmPrimView& prim = view.prims[i];
      if (prim.vertex_count != lock.vertex_count || prim.index_count != lock.index_count ||
          prim.tex_width != lock.tex_width || prim.tex_height != lock.tex_height ||
          prim.vertex_offset != lock.vertex_offset || prim.index_offset != lock.index_offset ||
          prim.texture_offset != lock.texture_offset || prim.material_index != i) {
        *err = "mesh.dat primitive " + std::to_string(i) +
               " offset/count record disagrees with asset lock";
        return false;
      }
      const std::uint64_t tex_fnv = fnv1a64(prim.texture, lock.texture_bytes);
      if (tex_fnv != lock.texture_fnv1a64) {
        *err = "mesh.dat primitive " + std::to_string(i) + " texture fnv1a64 mismatch: got 0x" +
               hex64(tex_fnv) + " expected 0x" + hex64(lock.texture_fnv1a64);
        return false;
      }
      total_vertices += lock.vertex_count;
      total_indices += lock.index_count;
    }
    if (total_vertices != dg_3d_assets::kTotalVertices ||
        total_indices != dg_3d_assets::kTotalIndices) {
      *err = "mesh.dat vertex/index totals disagree with asset lock";
      return false;
    }
    log_line("mesh %s source_sha256=%s primitives=%u vertices=%u indices=%u triangles=%u bones=%u OK",
             dg_3d_assets::kMeshName, dg_3d_assets::kSourceSha256,
             static_cast<unsigned>(kNumPrimitives), static_cast<unsigned>(total_vertices),
             static_cast<unsigned>(total_indices),
             static_cast<unsigned>(dg_3d_assets::kTotalTriangles),
             static_cast<unsigned>(dg_3d_assets::kNumBones));

    // Upload the 64-byte interleaved vertex/index container into GPU-visible
    // direct memory so V# base pointers and DrawIndex addresses are direct.
    GnmError ge = sceGnmDirectMemoryAllocate(&mesh_mem_, dg_3d_assets::kMeshBytes, 64 * 1024,
                                             GNM_DIRECT_MEMORY_TYPE_WC_GARLIC,
                                             GNM_PROT_CPU_GPU_RW);
    if (ge != GNM_ERROR_OK) {
      *err = "mesh GPU allocation failed: " + std::to_string(static_cast<int>(ge));
      return false;
    }
    std::memcpy(mesh_mem_.mapped, bytes.data(), bytes.size());

    // Create one RGBA8 sRGB texture per primitive from its mesh.dat slice.
    for (std::uint32_t i = 0; i < kNumPrimitives; ++i) {
      const dg_3d_assets::PrimLock& lock = dg_3d_assets::kPrims[i];
      const skin::DgsmPrimView& prim = view.prims[i];
      TextureResource* out = &textures_[i];
      GnmTextureCreateInfo ci;
      std::memset(&ci, 0, sizeof(ci));
      ci.format = GNM_FMT_R8G8B8A8_SRGB;
      ci.texturetype = GNM_TEXTURE_2D;
      ci.width = lock.tex_width;
      ci.height = lock.tex_height;
      ci.depth = 1;
      ci.pitch = lock.tex_width;
      ci.nummiplevels = 1;
      ci.numslices = 1;
      ci.numfragments = 1;
      ci.tilemodehint = GNM_TM_DISPLAY_LINEAR_GENERAL;
      ci.mingpumode = GNM_GPU_BASE;
      ge = sceGnmCreateTexture(&out->texture, &ci);
      if (ge != GNM_ERROR_OK) {
        *err = "sceGnmCreateTexture(" + std::to_string(i) + ") failed: " +
               std::to_string(static_cast<int>(ge));
        return false;
      }
      std::uint64_t tex_size = 0;
      std::uint32_t tex_align = 0;
      ge = sceGnmTexCalcByteSize(&tex_size, &tex_align, &out->texture);
      if (ge != GNM_ERROR_OK) {
        *err = "sceGnmTexCalcByteSize(" + std::to_string(i) + ") failed: " +
               std::to_string(static_cast<int>(ge));
        return false;
      }
      if (tex_size != lock.texture_bytes) {
        *err = "GNM surface size mismatch for primitive " + std::to_string(i) +
               ": gnm_bytes=" + std::to_string(tex_size) +
               " expected=" + std::to_string(lock.texture_bytes);
        return false;
      }
      const std::uint64_t alloc_align = pow2_ceil(std::max<std::uint64_t>(tex_align, 256u));
      ge = sceGnmDirectMemoryAllocate(&out->mem, tex_size, alloc_align,
                                      GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
      if (ge != GNM_ERROR_OK) {
        *err = "texture allocation failed for primitive " + std::to_string(i) + ": " +
               std::to_string(static_cast<int>(ge));
        return false;
      }
      std::memcpy(out->mem.mapped, prim.texture, lock.texture_bytes);
      sceGnmTexSetBaseAddress(&out->texture, out->mem.mapped);
      sceGnmTexSetMemoryType(&out->texture, GNM_MEMORY_READONLY, false);
      out->width = lock.tex_width;
      out->height = lock.tex_height;
      out->bytes = lock.texture_bytes;
      out->gnm_bytes = tex_size;
      out->fnv1a64 = lock.texture_fnv1a64;
      log_line("mesh prim %u material=%s image=%s vertices=%u indices=%u triangles=%u",
               static_cast<unsigned>(i), lock.material_name, lock.image_name,
               static_cast<unsigned>(lock.vertex_count), static_cast<unsigned>(lock.index_count),
               static_cast<unsigned>(lock.index_count / 3u));
      log_line("texture prim %u %s %ux%u RGBA8_SRGB gnm_bytes=%u align=%u fnv1a64=0x%s OK",
               static_cast<unsigned>(i), lock.material_name, static_cast<unsigned>(lock.tex_width),
               static_cast<unsigned>(lock.tex_height), static_cast<unsigned>(tex_size),
               static_cast<unsigned>(alloc_align), hex64(lock.texture_fnv1a64).c_str());
    }
    return true;
  }

  bool create_depth_target(std::string* err) {
    GnmDepthRenderTargetCreateInfo ci;
    std::memset(&ci, 0, sizeof(ci));
    ci.width = kFrameWidth;
    ci.height = kFrameHeight;
    ci.pitch = kFrameWidth;
    ci.numslices = 1;
    ci.zfmt = GNM_Z_32_FLOAT;
    ci.stencilfmt = GNM_STENCIL_INVALID;
    ci.tilemodehint = GNM_TM_DEPTH_2D_THIN_64;
    ci.mingpumode = GNM_GPU_BASE;
    ci.numfragments = 1;
    ci.flags.enable_htile_acceleration = 0;
    ci.flags.enable_texture_without_decompress = 0;
    GnmError ge = sceGnmCreateDepthRenderTarget(&drt_, &ci);
    if (ge != GNM_ERROR_OK) {
      *err = "sceGnmCreateDepthRenderTarget failed: " + std::to_string(static_cast<int>(ge));
      return false;
    }
    std::uint64_t size = 0;
    std::uint32_t alignment = 0;
    ge = sceGnmDrtCalcByteSize(&size, &alignment, &drt_);
    if (ge != GNM_ERROR_OK || size == 0) {
      *err = "sceGnmDrtCalcByteSize failed: " + std::to_string(static_cast<int>(ge));
      return false;
    }
    const std::uint64_t alloc_align = pow2_ceil(std::max<std::uint64_t>(alignment, 256u));
    ge = sceGnmDirectMemoryAllocate(&depth_mem_, size, alloc_align,
                                    GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
    if (ge != GNM_ERROR_OK) {
      *err = "depth render target allocation failed: " + std::to_string(static_cast<int>(ge));
      return false;
    }
    if ((reinterpret_cast<std::uintptr_t>(depth_mem_.mapped) & 0xffu) != 0u) {
      *err = "depth render target allocation is not 256-byte aligned";
      return false;
    }
    ge = sceGnmDrtSetZReadAddress(&drt_, depth_mem_.mapped);
    if (ge != GNM_ERROR_OK) {
      *err = "sceGnmDrtSetZReadAddress failed: " + std::to_string(static_cast<int>(ge));
      return false;
    }
    ge = sceGnmDrtSetZWriteAddress(&drt_, depth_mem_.mapped);
    if (ge != GNM_ERROR_OK) {
      *err = "sceGnmDrtSetZWriteAddress failed: " + std::to_string(static_cast<int>(ge));
      return false;
    }
    depth_control_ = make_mesh_depth_control();
    log_line("depth target %ux%u GNM_Z_32_FLOAT htile=off bytes=%u align=%u OK",
             kFrameWidth, kFrameHeight, static_cast<unsigned>(size),
             static_cast<unsigned>(alloc_align));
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
      log_line("render target %u bytes=%u align=%u pitch=%u tilemode=0x%x",
               static_cast<unsigned>(i), static_cast<unsigned>(size),
               static_cast<unsigned>(alignment),
               static_cast<unsigned>(sceGnmRtGetPitch(&rt_[i])),
               static_cast<unsigned>(props.tilemode));
      if (!videoout_register_rt(&display_, i, rt_mem_[i].mapped, kFrameWidth, kFrameHeight,
                                sceGnmRtGetPitch(&rt_[i]), err)) {
        return false;
      }
    }
    return create_depth_target(err);
  }

  Options options_{};
  Display display_{};
  GnmRenderTarget rt_[kPresentationBuffers]{};
  GnmDirectMemory rt_mem_[kPresentationBuffers]{};
  GnmDepthRenderTarget drt_{};
  GnmDepthStencilControl depth_control_{};
  GnmDirectMemory depth_mem_{};
  GnmDirectMemory cmd_mem_{};
  GnmDirectMemory label_mem_{};
  GnmCommandBuffer cmd_{};
  GnmDirectMemory fetch_mem_{};
  GnmFetchShaderResults fetch_results_{};
  GnmDirectMemory mesh_mem_{};
  Stage clear_ps_{};
  Stage vs_mesh_{};
  Stage ps_mesh_{};
  TextureResource textures_[kNumPrimitives]{};
  GnmSampler sampler_{};
  int pending_flips_ = 0;
  int submitted_flips_ = 0;
  int completed_flips_ = 0;
};

void print_usage() {
  std::printf(
      "usage: gnm_3d_sample [--asset-dir DIR] [--frames N] [--hold-ms N]\n"
      "  --asset-dir DIR  directory holding mesh.dat and shaders/\n"
      "                   (default /app0/assets or $GNM_3D_SAMPLE_ASSET_DIR)\n"
      "  --frames N       frames to render and flip (default 2, 1..1000;\n"
      "                   even frames = rest pose, odd frames = posed)\n"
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
  if (const char* env_dir = std::getenv("GNM_3D_SAMPLE_ASSET_DIR")) {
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

  log_line("starting p61 GNM 3D sample: asset_dir=%s frames=%d hold_ms=%d",
           options.asset_dir.c_str(), options.frames, options.hold_ms);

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
  log_line("frames=%d flips=%d primitives=%u vertices=%u indices=%u triangles=%u bones=%u textures=%u shaders=3",
           options.frames, options.frames, static_cast<unsigned>(dg_3d_assets::kNumPrimitives),
           static_cast<unsigned>(dg_3d_assets::kTotalVertices),
           static_cast<unsigned>(dg_3d_assets::kTotalIndices),
           static_cast<unsigned>(dg_3d_assets::kTotalTriangles),
           static_cast<unsigned>(dg_3d_assets::kNumBones),
           static_cast<unsigned>(dg_3d_assets::kNumPrimitives));
  log_line("RESULT PASS");
  return kExitOk;
}
