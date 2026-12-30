// PS4 GNM cookbook snippet: tiled colour render target, depth target,
// depth clear pass and 3D depth-tested draw setup.
//
// Compile-checked (console-PENDING). Sequences transcribed from
//   - src/render/ps4/ps4_gnm_device_ps4.cpp create_targets()
//   - freegnm-examples shared/src/misc.c initcolortarget/initdepthtarget/
//     cleardepthtarget/setupviewport and cube/src/main.c main loop
//   - OpenGNM include/gnm_depthrendertarget.h / gnm_rendertarget.h /
//     gpuaddr.h / gnm_drawcommandbuffer.h
//
// Pins: OpenGNM 4b295ca54c82c83acf308d1c646a2dfa9ae57350,
//       freegnm-examples ffd055563e5b849ebef1b276ba29e730199670f8.
#include <gnm.h>

#include <cstdint>
#include <cstring>

namespace {

uint64_t pow2_ceil_b256(uint64_t value) {
  uint64_t out = 256;
  while (out < value && out < (uint64_t{1} << 62)) {
    out <<= 1;
  }
  return out;
}

}  // namespace

// Creates a 1280x720-class tiled colour target for VideoOut scanout:
//   sceGnmGpuMode() -> sceGpaFindOptimalSurface(GPA_SURFACE_COLORDISPLAY, 32bpp)
//   -> sceGnmRtCreateColorTarget(GNM_FMT_R8G8B8A8_SRGB, tilemode from GPA)
//   -> direct memory -> sceGnmRtSetBaseAddr.
// Register the same base pointer with sceVideoOutRegisterBuffers using
// pitch = sceGnmRtGetPitch(rt) (in pixels, rounded up by the hardware).
extern "C" int dg_cookbook_create_color_target(GnmRenderTarget* out_rt,
                                                GnmDirectMemory* out_mem,
                                                uint32_t width, uint32_t height,
                                                uint32_t* out_pitch,
                                                uint64_t* out_size,
                                                uint32_t* out_align) {
  if (out_rt == nullptr || out_mem == nullptr || width == 0 || height == 0 ||
      width > 4096 || height > 4096) {
    return GNM_ERROR_INVALID_ARGS;
  }
  std::memset(out_rt, 0, sizeof(*out_rt));
  std::memset(out_mem, 0, sizeof(*out_mem));

  const GnmGpuMode gpu = sceGnmGpuMode();
  GpaSurfaceProperties props;
  std::memset(&props, 0, sizeof(props));
  // RGBA8 = 32 bits per element, 1 fragment per pixel (no MSAA), not mipmapped.
  const GpaError gerr =
      sceGpaFindOptimalSurface(&props, GPA_SURFACE_COLORDISPLAY, 32, 1, false, gpu);
  if (gerr != GPA_ERR_OK) {
    return static_cast<int>(gerr);
  }

  uint64_t size = 0;
  uint32_t align = 0;
  GnmError err = sceGnmRtCreateColorTarget(out_rt, nullptr, GNM_FMT_R8G8B8A8_SRGB, width,
                                           height, 1, 1, 1, props.tilemode, gpu, &size, &align);
  if (err != GNM_ERROR_OK) {
    return static_cast<int>(err);
  }
  if (size == 0) {
    return GNM_ERROR_INVALID_STATE;
  }
  err = sceGnmDirectMemoryAllocate(out_mem, size, align > 256u ? align : 256u,
                                   GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
  if (err != GNM_ERROR_OK) {
    return static_cast<int>(err);
  }
  sceGnmRtSetBaseAddr(out_rt, out_mem->mapped);
  if (out_pitch != nullptr) {
    *out_pitch = sceGnmRtGetPitch(out_rt);
  }
  if (out_size != nullptr) {
    *out_size = size;
  }
  if (out_align != nullptr) {
    *out_align = align;
  }
  return GNM_ERROR_OK;
}

// Creates a Z32 float depth target (no stencil, no MSAA), allocates WC_GARLIC
// memory and binds both read and write addresses. Stencil variant: use
// ci.stencilfmt = GNM_STENCIL_8, pass stencilfmt != GNM_STENCIL_INVALID to
// sceGpaFindOptimalSurface as GPA_SURFACE_DEPTHSTENCIL, then bind
// sceGnmDrtSetStencilReadAddress/WriteAddress to base + offset returned by
// sceGnmDrtCalcStencilByteOffset().
extern "C" int dg_cookbook_create_depth_target(GnmDepthRenderTarget* out_drt,
                                                GnmDirectMemory* out_mem,
                                                uint32_t width, uint32_t height,
                                                uint32_t num_slices, uint32_t num_frags,
                                                uint64_t* out_size, uint32_t* out_align) {
  if (out_drt == nullptr || out_mem == nullptr || width == 0 || height == 0 ||
      num_slices == 0 || num_frags == 0) {
    return GNM_ERROR_INVALID_ARGS;
  }
  std::memset(out_drt, 0, sizeof(*out_drt));
  std::memset(out_mem, 0, sizeof(*out_mem));

  const GnmGpuMode gpu = sceGnmGpuMode();
  // Z32 float = 32 bits per element.
  GpaSurfaceProperties props;
  std::memset(&props, 0, sizeof(props));
  const GpaError gerr =
      sceGpaFindOptimalSurface(&props, GPA_SURFACE_DEPTH, 32, num_frags, false, gpu);
  if (gerr != GPA_ERR_OK) {
    return static_cast<int>(gerr);
  }

  GnmDepthRenderTargetCreateInfo ci;
  std::memset(&ci, 0, sizeof(ci));
  ci.width = width;
  ci.height = height;
  ci.pitch = 0;  // let GNM compute the tiled pitch
  ci.numslices = num_slices;
  ci.zfmt = GNM_Z_32_FLOAT;
  ci.stencilfmt = GNM_STENCIL_INVALID;
  ci.tilemodehint = props.tilemode;
  ci.mingpumode = gpu;
  ci.numfragments = num_frags;

  GnmError err = sceGnmCreateDepthRenderTarget(out_drt, &ci);
  if (err != GNM_ERROR_OK) {
    return static_cast<int>(err);
  }

  uint64_t size = 0;
  uint32_t align = 0;
  err = sceGnmDrtCalcByteSize(&size, &align, out_drt);
  if (err != GNM_ERROR_OK) {
    return static_cast<int>(err);
  }
  if (size == 0) {
    return GNM_ERROR_INVALID_STATE;
  }
  err = sceGnmDirectMemoryAllocate(out_mem, size, pow2_ceil_b256(align),
                                   GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
  if (err != GNM_ERROR_OK) {
    return static_cast<int>(err);
  }
  err = sceGnmDrtSetZReadAddress(out_drt, out_mem->mapped);
  if (err != GNM_ERROR_OK) {
    return static_cast<int>(err);
  }
  err = sceGnmDrtSetZWriteAddress(out_drt, out_mem->mapped);
  if (err != GNM_ERROR_OK) {
    return static_cast<int>(err);
  }
  if (out_size != nullptr) {
    *out_size = size;
  }
  if (out_align != nullptr) {
    *out_align = align;
  }
  return GNM_ERROR_OK;
}

// Clears only the depth target to clear_depth (1.0f = far plane). Transcribed
// from freegnm cleardepthtarget(): depthclearenable=true, zwrite=true,
// zfunc=ALWAYS, depthenable=true, RenderTargetMask=0 so no colour is written,
// embedded fullscreen VS + clear PS, PS user-data slot 0 = vec4 const buffer.
extern "C" int dg_cookbook_clear_depth(GnmCommandBuffer* cmd,
                                       const GnmDepthRenderTarget* drt,
                                       const GnmPsShader* clear_ps, float clear_depth) {
  if (cmd == nullptr || drt == nullptr || clear_ps == nullptr) {
    return GNM_ERROR_INVALID_ARGS;
  }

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
  sceGnmDrawCmdSetDbRenderControl(cmd, &db);
  sceGnmDrawCmdSetDepthStencilControl(cmd, &ds);
  sceGnmDrawCmdSetDepthClearValue(cmd, clear_depth);
  sceGnmDrawCmdSetRenderTargetMask(cmd, 0);

  sceGnmDrawCmdSetEmbeddedVsShader(cmd, GNM_EMBEDDED_VSH_FULLSCREEN, 0);
  sceGnmDrawCmdSetPsShader(cmd, &clear_ps->registers);

  // PS user-data slot 0 expects one 16-byte GnmBuffer (vec4). The clear PS
  // ignores colour when no colour RT is bound, but the descriptor must exist.
  auto* color = static_cast<float*>(
      sceGnmCmdAllocInside(cmd, static_cast<uint32_t>(sizeof(float) * 4u), 16));
  auto* desc = static_cast<GnmBuffer*>(
      sceGnmCmdAllocInside(cmd, static_cast<uint32_t>(sizeof(GnmBuffer)), 16));
  if (color == nullptr || desc == nullptr) {
    return GNM_ERROR_INVALID_STATE;
  }
  color[0] = color[1] = color[2] = color[3] = 0.0f;
  *desc = sceGnmCreateConstBuffer(color, sizeof(float) * 4u);
  sceGnmDrawCmdSetPointerUserData(cmd, GNM_STAGE_PS, 0, desc);

  const uint32_t width = sceGnmDrtGetWidth(drt);
  const uint32_t height = sceGnmDrtGetHeight(drt);
  GnmSetViewportInfo vp;
  std::memset(&vp, 0, sizeof(vp));
  vp.dmin = 0.0f;
  vp.dmax = 1.0f;
  vp.scale[0] = static_cast<float>(width) * 0.5f;
  vp.scale[1] = static_cast<float>(height) * 0.5f;
  vp.scale[2] = 0.5f;
  vp.offset[0] = static_cast<float>(width) * 0.5f;
  vp.offset[1] = static_cast<float>(height) * 0.5f;
  vp.offset[2] = 0.5f;
  sceGnmDrawCmdSetViewport(cmd, 0, &vp);
  GnmViewportTransformControl vt;
  std::memset(&vt, 0, sizeof(vt));
  vt.scalex = vt.offsetx = vt.scaley = vt.offsety = vt.scalez = vt.offsetz = true;
  vt.invertw = true;
  sceGnmDrawCmdSetViewportTransformControl(cmd, &vt);

  sceGnmDrawCmdSetDepthRenderTarget(cmd, drt);
  sceGnmDrawCmdSetPrimitiveType(cmd, GNM_PT_RECTLIST);
  sceGnmDrawCmdDrawIndexAuto(cmd, 3);
  return GNM_ERROR_OK;
}

// Binds a colour target + depth target for a perspective 3D pass with
// depth test/write (LESSEQUAL, zwrite=true). The viewport uses a NEGATIVE
// scale.y (freegnm setupviewport convention) so GL-style NDC +y maps to the
// top of the screen; the repo 2D path uses +scale.y because its 2D vertex
// shader already maps pixel y-down to NDC.
extern "C" int dg_cookbook_setup_3d_pass(GnmCommandBuffer* cmd,
                                         const GnmRenderTarget* rt,
                                         const GnmDepthRenderTarget* drt,
                                         uint32_t width, uint32_t height) {
  if (cmd == nullptr || rt == nullptr || drt == nullptr || width == 0 || height == 0) {
    return GNM_ERROR_INVALID_ARGS;
  }

  GnmPrimitiveSetup prim;
  std::memset(&prim, 0, sizeof(prim));
  prim.cullmode = GNM_CULL_BACK;
  prim.frontface = GNM_FACE_CCW;
  prim.frontmode = GNM_FILL_SOLID;
  prim.backmode = GNM_FILL_SOLID;
  prim.provokemode = GNM_PROVOKINGVTX_FIRST;
  prim.perspectivecorrectiondisable = false;
  sceGnmDrawCmdSetPrimitiveSetup(cmd, &prim);

  GnmBlendControl blend;
  std::memset(&blend, 0, sizeof(blend));
  blend.blendenabled = false;
  sceGnmDrawCmdSetBlendControl(cmd, 0, &blend);

  GnmDbRenderControl db;
  std::memset(&db, 0, sizeof(db));
  db.depthclearenable = false;
  sceGnmDrawCmdSetDbRenderControl(cmd, &db);

  GnmDepthStencilControl ds;
  std::memset(&ds, 0, sizeof(ds));
  ds.zwrite = true;
  ds.zfunc = GNM_DEPTH_COMPARE_LESSEQUAL;
  ds.stencilfunc = GNM_DEPTH_COMPARE_NEVER;
  ds.stencilbackfunc = GNM_DEPTH_COMPARE_NEVER;
  ds.depthenable = true;
  ds.stencilenable = false;
  sceGnmDrawCmdSetDepthStencilControl(cmd, &ds);

  sceGnmDrawCmdSetRenderTarget(cmd, 0, rt);
  sceGnmDrawCmdSetRenderTargetMask(cmd, 0xf);
  sceGnmDrawCmdSetDepthRenderTarget(cmd, drt);

  // Standard perspective projection with [0,1] depth (D3D/PS4 convention).
  GnmSetViewportInfo vp;
  std::memset(&vp, 0, sizeof(vp));
  vp.dmin = 0.0f;
  vp.dmax = 1.0f;
  vp.scale[0] = static_cast<float>(width) * 0.5f;
  vp.scale[1] = -static_cast<float>(height) * 0.5f;
  vp.scale[2] = 0.5f;
  vp.offset[0] = static_cast<float>(width) * 0.5f;
  vp.offset[1] = static_cast<float>(height) * 0.5f;
  vp.offset[2] = 0.5f;
  sceGnmDrawCmdSetViewport(cmd, 0, &vp);

  GnmViewportTransformControl vt;
  std::memset(&vt, 0, sizeof(vt));
  vt.scalex = vt.offsetx = vt.scaley = vt.offsety = vt.scalez = vt.offsetz = true;
  // Persp divide is DISABLED in the hardware viewport transform; the vertex
  // shader performs the w divide/projection itself before clip space (same
  // convention as freegnm setupviewport and the repo 2D backend).
  vt.perspectivedividexy = false;
  vt.perspectivedividez = false;
  vt.invertw = true;
  sceGnmDrawCmdSetViewportTransformControl(cmd, &vt);
  sceGnmDrawCmdSetScreenScissor(cmd, 0, 0, static_cast<int32_t>(width),
                                static_cast<int32_t>(height));
  return GNM_ERROR_OK;
}

// Indexed 3D draw helper: the VS user-data slot 2 points at an array of
// GnmBuffer (one per vertex attribute) built with sceGnmCreateVertexBuffer();
// PS/VS constant/descriptor sets go in their own user-data slots (VS slot 6 /
// PS slot 0 in freegnm gltf; the slot numbers must match the shader's user
// data declarations). Index buffer is a pointer to uint16_t or uint32_t data;
// index_size selects GNM_INDEX_16 or GNM_INDEX_32.
extern "C" int dg_cookbook_draw_indexed_3d(GnmCommandBuffer* cmd,
                                            const GnmVsShader* vs,
                                            const GnmPsShader* ps,
                                            const void* fetch_shader,
                                            const GnmBuffer* vertex_buffers,
                                            uint32_t num_vertex_buffers,
                                            const void* index_data, uint32_t index_count,
                                            GnmIndexSize index_size) {
  if (cmd == nullptr || vs == nullptr || ps == nullptr || fetch_shader == nullptr ||
      vertex_buffers == nullptr || num_vertex_buffers == 0 || index_data == nullptr ||
      index_count == 0) {
    return GNM_ERROR_INVALID_ARGS;
  }
  sceGnmDrawCmdSetVsShader(cmd, &vs->registers, 0);
  sceGnmDrawCmdSetPsShader(cmd, &ps->registers);
  sceGnmDrawCmdSetPsInputUsage(cmd, sceGnmVsShaderExportSemanticTable(vs),
                               vs->numexportsemantics,
                               sceGnmPsShaderInputSemanticTable(ps),
                               ps->numinputsemantics);
  sceGnmDrawCmdSetPointerUserData(cmd, GNM_STAGE_VS, 0, const_cast<void*>(fetch_shader));

  // Descriptor table in command memory: VS user-data slot 2 (v# table).
  // OpenGNM's GnmShaderMetadata.inputusageslots describes how the compiled
  // shader declares its user-data slots; the values 0/2/6 here match the
  // repo and freegnm's shader sources.
  auto* vb_table = static_cast<GnmBuffer*>(sceGnmCmdAllocInside(
      cmd, static_cast<uint32_t>(sizeof(GnmBuffer) * num_vertex_buffers), 16));
  if (vb_table == nullptr) {
    return GNM_ERROR_INVALID_STATE;
  }
  std::memcpy(vb_table, vertex_buffers, sizeof(GnmBuffer) * num_vertex_buffers);
  sceGnmDrawCmdSetPointerUserData(cmd, GNM_STAGE_VS, 2, vb_table);

  sceGnmDrawCmdSetPrimitiveType(cmd, GNM_PT_TRILIST);
  sceGnmDrawCmdSetIndexSize(cmd, index_size, GNM_POLICY_LRU);
  sceGnmDrawCmdDrawIndex(cmd, index_count, index_data);
  return GNM_ERROR_OK;
}
