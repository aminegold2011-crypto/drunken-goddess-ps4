// PS4 GNM cookbook snippet: command buffer, shaders, 2D textured quad, clear,
// EOP barrier, submit-and-flip.
//
// Compile-checked (not run on PS4 hardware: console-PENDING). The sequence is
// transcribed from the repo's known-good compile-checked backend
// (src/render/ps4/ps4_gnm_device_ps4.cpp) and freegnm-examples
// (shared/src/misc.c clearcolortarget, cube/src/main.c, gltf/src/pass_ui.c).
//
// Pins: OpenGNM 4b295ca54c82c83acf308d1c646a2dfa9ae57350,
//       OpenOrbis toolchain v0.5.4.
#include <gnm.h>

#include <cstdint>
#include <cstring>

// Firmware export declared by OpenOrbis <orbis/GnmDriver.h>. Declared locally
// so this snippet only needs the OpenGNM include tree.
extern "C" void sceGnmFlushGarlic(void);

namespace {

struct Vertex2D {
  float x, y;        // Pixel-space position: (0,0) is top-left, +y is down.
  float u, v;        // Texture coordinates.
  float r, g, b, a;  // Colour.
};
static_assert(sizeof(Vertex2D) == 32, "2D vertex stride must be 32 bytes");

// PS user-data slot 0 points at a T# followed by an S# (0x20 + 0x10 = 0x30).
struct Ps2DDescriptorSet {
  GnmTexture texture;
  GnmSampler sampler;
};
static_assert(sizeof(Ps2DDescriptorSet) == 0x30, "PS descriptor set must be 0x30 bytes");

// Clear pass PS user-data slot 0 points at one GnmBuffer (vec4 constant).
struct ClearDescriptorSet {
  GnmBuffer color;
};
static_assert(sizeof(ClearDescriptorSet) == 0x10, "clear descriptor must be one GnmBuffer");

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

// Disable depth/stencil test and clear for 2D passes.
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

// Canonical top-left 2D viewport: NDC (-1,-1) maps to pixel (left, top) and
// NDC (+1,+1) maps to (right, bottom). disable perspektive divide and set
// invertw=1 (confirmed pattern shared by freegnm setupviewport and the repo).
void set_viewport_canonical_2d(GnmCommandBuffer* cmd, uint32_t left, uint32_t top,
                               uint32_t right, uint32_t bottom) {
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
  sceGnmDrawCmdSetScreenScissor(cmd, static_cast<int32_t>(left), static_cast<int32_t>(top),
                                static_cast<int32_t>(right), static_cast<int32_t>(bottom));
}

[[maybe_unused]] GnmSampler make_linear_clamp_sampler() {
  GnmSampler sampler;
  std::memset(&sampler, 0, sizeof(sampler));
  sampler.clampx = GNM_TEX_CLAMP_CLAMP_LAST_TEXEL;
  sampler.clampy = GNM_TEX_CLAMP_CLAMP_LAST_TEXEL;
  sampler.clampz = GNM_TEX_CLAMP_CLAMP_LAST_TEXEL;
  sampler.xyminfilter = GNM_FILTER_BILINEAR;
  sampler.xymagfilter = GNM_FILTER_BILINEAR;
  sampler.mipfilter = GNM_MIPFILTER_POINT;
  sampler.zfilter = GNM_ZFILTER_POINT;
  sampler.minlod = 0;
  sampler.maxlod = 0xfff;
  return sampler;
}

}  // namespace

// Builds and submits one frame:
//   1. clear the 1280x720 (or any size) tiled render target,
//   2. EOP label + WAIT_REG_MEM + ACQUIRE_MEM barrier so colour writes retire,
//   3. textured alpha-blended 2D triangle list with a 32-byte vertex layout,
//   4. FlushGarlic + SubmitAndFlipCommandBuffers + SubmitDone.
//
// Callers own all GnmDirectMemory buffers, shader blobs (loaded via
// sceGnmShaderBinaryGetMetadata) and the fetch shader
// (sceGnmFetchShaderCalcSize/sceGnmCreateFetchShader). clear_ps is the PS for
// clear.frag.sb; label_gpu_addr64 is a 64-bit GnmDirectMemory.mapped word.
extern "C" int dg_cookbook_gnm_2d_frame(
    void* cmd_buffer, uint32_t cmd_buffer_bytes, void* label_gpu_addr64,
    int32_t videoout_handle, uint32_t display_index, GnmRenderTarget* rt,
    const GnmVsShader* sprite_vs, const GnmPsShader* sprite_ps,
    const GnmPsShader* clear_ps, const GnmTexture* texture,
    const GnmSampler* sampler, const void* fetch_shader,
    const Vertex2D* vertices, uint32_t vertex_count, uint32_t width,
    uint32_t height, const float clear_rgba[4], int64_t flip_arg) {
  if (cmd_buffer == nullptr || label_gpu_addr64 == nullptr || rt == nullptr ||
      sprite_vs == nullptr || sprite_ps == nullptr || clear_ps == nullptr ||
      texture == nullptr || sampler == nullptr || fetch_shader == nullptr ||
      vertices == nullptr || clear_rgba == nullptr || vertex_count == 0 ||
      (vertex_count % 3u) != 0u || width == 0 || height == 0) {
    return -1;
  }

  GnmCommandBuffer cmd = sceGnmCmdInit(cmd_buffer, cmd_buffer_bytes, nullptr, nullptr);
  sceGnmDrawCmdInitDefaultHardwareState(&cmd);
  sceGnmDrawCmdWaitUntilSafeForRendering(&cmd, videoout_handle, display_index);

  const GnmPrimitiveSetup prim = make_primitive_setup();

  // ---- Pass 1: clear to clear_rgba -------------------------------------
  sceGnmDrawCmdSetPrimitiveSetup(&cmd, &prim);
  GnmBlendControl no_blend;
  std::memset(&no_blend, 0, sizeof(no_blend));
  no_blend.blendenabled = false;
  sceGnmDrawCmdSetBlendControl(&cmd, 0, &no_blend);
  set_no_depth(&cmd);

  sceGnmDrawCmdSetEmbeddedVsShader(&cmd, GNM_EMBEDDED_VSH_FULLSCREEN, 0);
  sceGnmDrawCmdSetPsShader(&cmd, &clear_ps->registers);

  auto* color_values = static_cast<float*>(
      sceGnmCmdAllocInside(&cmd, static_cast<uint32_t>(sizeof(float) * 4u), 16));
  auto* clear_desc = static_cast<ClearDescriptorSet*>(
      sceGnmCmdAllocInside(&cmd, static_cast<uint32_t>(sizeof(ClearDescriptorSet)), 16));
  if (color_values == nullptr || clear_desc == nullptr) {
    return -2;
  }
  color_values[0] = clear_rgba[0];
  color_values[1] = clear_rgba[1];
  color_values[2] = clear_rgba[2];
  color_values[3] = clear_rgba[3];
  clear_desc->color = sceGnmCreateConstBuffer(color_values, sizeof(float) * 4u);
  sceGnmDrawCmdSetPointerUserData(&cmd, GNM_STAGE_PS, 0, clear_desc);

  set_viewport_canonical_2d(&cmd, 0, 0, width, height);
  sceGnmDrawCmdSetRenderTarget(&cmd, 0, rt);
  sceGnmDrawCmdSetRenderTargetMask(&cmd, 0xf);
  sceGnmDrawCmdSetPrimitiveType(&cmd, GNM_PT_RECTLIST);
  sceGnmDrawCmdDrawIndexAuto(&cmd, 3);

  // ---- Barrier: EOP label, WAIT_REG_MEM, ACQUIRE_MEM -------------------
  // Seed the label with a value other than 1 so the wait cannot match a stale
  // write from a previous frame; the EOP event overwrites it with 1.
  auto* label = static_cast<uint64_t*>(label_gpu_addr64);
  *label = 9;
  const uint64_t label_addr = static_cast<uint64_t>(reinterpret_cast<uintptr_t>(label_gpu_addr64));
  sceGnmDrawCmdEventWriteEop(&cmd, GNM_CACHE_FLUSH_AND_INV_TS_EVENT, label_addr,
                             GNM_DATA_SEL_SEND_DATA64, 1);
  sceGnmDrawCmdWaitMem(&cmd, GNM_WAIT_REG_MEM_FUNC_EQUAL, label_addr, 1, 0xffffffffu);
  sceGnmDrawCmdWaitGraphicsWrite(&cmd, GNM_ACQUIRE_TARGET_CB0);

  // ---- Pass 2: textured, alpha-blended 2D triangles --------------------
  GnmBlendControl blend;
  std::memset(&blend, 0, sizeof(blend));
  blend.blendenabled = true;
  blend.colorfunc = GNM_COMB_DST_PLUS_SRC;
  blend.colorsrcmult = GNM_BLEND_SRC_ALPHA;
  blend.colordstmult = GNM_BLEND_ONE_MINUS_SRC_ALPHA;
  blend.alphafunc = GNM_COMB_DST_PLUS_SRC;
  blend.alphasrcmult = GNM_BLEND_ONE;
  blend.alphadstmult = GNM_BLEND_ONE_MINUS_SRC_ALPHA;
  blend.separatealphaenable = true;
  sceGnmDrawCmdSetPrimitiveSetup(&cmd, &prim);
  sceGnmDrawCmdSetBlendControl(&cmd, 0, &blend);
  set_no_depth(&cmd);

  sceGnmDrawCmdSetVsShader(&cmd, &sprite_vs->registers, 0);
  sceGnmDrawCmdSetPsShader(&cmd, &sprite_ps->registers);
  sceGnmDrawCmdSetPsInputUsage(
      &cmd, sceGnmVsShaderExportSemanticTable(sprite_vs), sprite_vs->numexportsemantics,
      sceGnmPsShaderInputSemanticTable(sprite_ps), sprite_ps->numinputsemantics);
  // VS user-data slot 0 = fetch shader; VS slot 2 = vertex buffer table.
  sceGnmDrawCmdSetPointerUserData(&cmd, GNM_STAGE_VS, 0, const_cast<void*>(fetch_shader));

  const uint32_t vertex_bytes = vertex_count * static_cast<uint32_t>(sizeof(Vertex2D));
  auto* gpu_vertices = static_cast<Vertex2D*>(sceGnmCmdAllocInside(&cmd, vertex_bytes, 16));
  auto* vertbufs = static_cast<GnmBuffer*>(
      sceGnmCmdAllocInside(&cmd, static_cast<uint32_t>(sizeof(GnmBuffer) * 3u), 16));
  auto* ps_desc = static_cast<Ps2DDescriptorSet*>(
      sceGnmCmdAllocInside(&cmd, static_cast<uint32_t>(sizeof(Ps2DDescriptorSet)), 16));
  if (gpu_vertices == nullptr || vertbufs == nullptr || ps_desc == nullptr) {
    return -3;
  }
  std::memcpy(gpu_vertices, vertices, vertex_bytes);
  auto* base = reinterpret_cast<uint8_t*>(gpu_vertices);
  vertbufs[0] = sceGnmCreateVertexBuffer(base + 0, GNM_FMT_R32G32_FLOAT, sizeof(Vertex2D),
                                         vertex_count);
  vertbufs[1] = sceGnmCreateVertexBuffer(base + 8, GNM_FMT_R32G32_FLOAT, sizeof(Vertex2D),
                                         vertex_count);
  vertbufs[2] = sceGnmCreateVertexBuffer(base + 16, GNM_FMT_R32G32B32A32_FLOAT,
                                         sizeof(Vertex2D), vertex_count);
  sceGnmDrawCmdSetPointerUserData(&cmd, GNM_STAGE_VS, 2, vertbufs);

  ps_desc->texture = *texture;
  ps_desc->sampler = *sampler;
  sceGnmDrawCmdSetPointerUserData(&cmd, GNM_STAGE_PS, 0, ps_desc);

  set_viewport_canonical_2d(&cmd, 0, 0, width, height);
  sceGnmDrawCmdSetRenderTarget(&cmd, 0, rt);
  sceGnmDrawCmdSetRenderTargetMask(&cmd, 0xf);
  sceGnmDrawCmdSetPrimitiveType(&cmd, GNM_PT_TRILIST);
  sceGnmDrawCmdDrawIndexAuto(&cmd, vertex_count);

  // ---- Submit + flip ----------------------------------------------------
  sceGnmFlushGarlic();
  void* dcb_address = cmd.beginptr;
  uint32_t dcb_size =
      static_cast<uint32_t>((cmd.cmdptr - cmd.beginptr) * sizeof(uint32_t));
  if (dcb_size == 0) {
    return -4;
  }
  const int32_t rc = sceGnmSubmitAndFlipCommandBuffers(
      1, &dcb_address, &dcb_size, nullptr, nullptr,
      static_cast<uint32_t>(videoout_handle), display_index,
      1 /* ORBIS_VIDEO_OUT_FLIP_VSYNC */, flip_arg);
  if (rc != 0) {
    return rc;
  }
  return sceGnmSubmitDone();
}

// Optional pre-submit check implemented by OpenGNM (not a firmware export).
// Returns GNM_ERROR_OK (0) or a validation error code.
extern "C" int dg_cookbook_gnm_validate_cmd(const GnmCommandBuffer* cmd,
                                            uint32_t* out_used_dwords,
                                            uint32_t* out_remaining_dwords) {
  if (cmd == nullptr) {
    return GNM_ERROR_INVALID_ARGS;
  }
  GnmCommandBufferValidationInfo info;
  std::memset(&info, 0, sizeof(info));
  const GnmError err = sceGnmCmdValidate(cmd, &info);
  if (out_used_dwords != nullptr) {
    *out_used_dwords = info.useddwords;
  }
  if (out_remaining_dwords != nullptr) {
    *out_remaining_dwords = info.remainingdwords;
  }
  return static_cast<int>(err);
}
