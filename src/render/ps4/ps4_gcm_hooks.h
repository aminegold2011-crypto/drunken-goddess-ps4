// PS4 GNM/GCM backend hook for dg::render.
//
// HOST BUILDS: ps4_gcm_hooks.cpp returns nullptr, so Renderer::initialize()
// with BackendKind::Ps4Gcm fails with a clear "not available in this host
// build" error. The rest of the engine is unaffected.
//
// PS4 BUILDS: either replace ps4_gcm_hooks.cpp with a real GNM backend or
// compile a platform translation unit that defines createPs4GcmBackend() and
// link it instead of the host stub. The implementation must provide a
// RenderBackend subclass with the following mapping:
//
//   RenderBackend method   PS4 GNM/GCM mapping (OpenOrbis/OpenGNM SDK)
//   ---------------------  --------------------------------------------------
//   initialize()           Create GnmCommandBuffer + GnmRenderTarget(s) sized
//                          to config.width/height in RGBA8_UNORM (or BGRA8),
//                          create a 1x1 white fallback texture, load/compile
//                          the 2D vertex + fragment shader pair.
//   capabilities()         supports_capture=true when readback is available,
//                          supports_textures=true, supports_resize=true.
//   resize()               Recreate render targets / display buffers between
//                          frames; keep depth-free 2D targets.
//   createPipeline()       Map BlendMode/Filter/Wrap to GnmBlendState and
//                          GnmSampler; only TriangleList is required. Vertex
//                          layout: float2 pos, float2 uv, float4 rgba.
//   createTexture()        Allocate GnmTexture with RGBA8Unorm (RGB8 expanded
//                          on upload on CPU) and upload initial texels.
//   updateTexture()        Stage through a GnmTransferBuffer / DMA copy and
//                          emit a sync barrier before the next draw.
//   destroyTexture/Pipeline Release GNM resource handles; ids are monotonic
//                          uint32_t handles owned by the backend.
//   beginFrame()           Acquire next display buffer, clear render target
//                          with clear_color (GnmDrawClear), begin command buf.
//   endFrame()             End command buffer, submit, flip/present, advance
//                          the frame fence (vblank flip via video out).
//   drawTriangles()        Validate handles/frame state, build transient
//                          vertex data (256-byte aligned), set
//                          GnmPrimitiveSetup(TriangleList), bind shader +
//                          texture/sampler, issue draw. One call = one draw call.
//   captureFrame()         Read back the current render target / display
//                          buffer into linear RGBA8 (debug only; slow path).
//   stats()                Fill RenderStats (draw calls, triangles, vertices,
//                          rejected commands, live resources, frame index).
//
// Threading: all RenderBackend calls are expected to be made from the render
// thread; PS4 backend may internally own the GNM command buffer and a single
// GPU sync point. See docs/architecture/renderer.md for the full plan.
#pragma once

#include <memory>

#include "render/renderer.h"

namespace dg::render {

class RenderBackend;

// Returns nullptr in host builds (stub); real PS4 builds return a
// GNM/GCM-backed RenderBackend.
std::unique_ptr<RenderBackend> createPs4GcmBackend();

}  // namespace dg::render
