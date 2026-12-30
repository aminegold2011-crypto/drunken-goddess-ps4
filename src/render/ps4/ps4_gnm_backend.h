// PS4 GNM RenderBackend (task s06, milestones M1/M2 of docs/ps4/renderer_plan.md;
// full 8-format texture upload path task p24).
//
// The backend implements the full dg::render::RenderBackend contract from
// src/render/backend.h on top of a Ps4GnmDevice. Host builds compile and test
// the shared backend logic with a fake device; PS4 builds (DG_PS4_GNM=1) also
// compile ps4_gnm_device_ps4.cpp and define createPs4GcmBackend() here instead
// of linking the host stub ps4_gcm_hooks.cpp.
//
// The public RenderBackend texture API only knows RGBA8/RGB8 (expanded on the
// CPU to RGBA8). Converted x01 textures arrive as tightly packed bc1/bc3/bc4/
// bc5/bc7/bgra8/r8/rgba8 mip chains; those use the extended Ps4GnmTextureBackend
// interface implemented by the same backend object.
#pragma once

#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>

#include "render/backend.h"
#include "render/ps4/ps4_gnm_device.h"
#include "render/ps4/ps4_gnm_texture.h"

namespace dg::render {

// Creates the GNM backend around a caller-supplied device (used by unit tests
// and by the PS4 factory). `device` must be non-null.
std::unique_ptr<RenderBackend> createPs4GnmBackendWithDevice(std::unique_ptr<Ps4GnmDevice> device);

// Directory containing the PSBC .sb shader binaries: $DG_PS4_SHADER_DIR when
// set and non-empty, else DG_PS4_DEFAULT_SHADER_DIR (compile-time override),
// else kDefaultPs4ShaderDir ("/app0/assets/shaders").
std::string default_ps4_shader_dir();

// Native PS4 GNM texture description (all 8 GNM formats, mip chains, sRGB).
struct GnmTextureDesc {
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  ps4::GnmTextureFormat format = ps4::GnmTextureFormat::Rgba8;
  bool srgb = false;
  std::uint32_t mip_count = 1;
  // Optional tightly packed mip chain (mip 0 first, then mip 1..; exactly
  // plan.tight_size bytes, i.e. x01 raw_size). When null the texture is
  // created zero-filled.
  const std::uint8_t* pixels = nullptr;
  std::size_t pixels_size = 0;
};

// Extended texture interface for the PS4 GNM backend. Obtain it with
// dynamic_cast<Ps4GnmTextureBackend*>(backend.get()); the object is the same
// Ps4GnmBackend that implements RenderBackend.
class Ps4GnmTextureBackend {
 public:
  virtual ~Ps4GnmTextureBackend() = default;

  // Creates a texture in any of the 8 GNM formats (rgba8, bgra8, r8, bc1,
  // bc3, bc4, bc5, bc7), with 1..min(full_chain, 16) mips and sRGB sampling
  // where the format supports it. The returned TextureId works with
  // drawTriangles/destroyTexture on the RenderBackend interface.
  virtual TextureId createGnmTexture(const GnmTextureDesc& desc,
                                     std::string* error = nullptr) = 0;

  // Replaces the full tight mip chain of an existing texture. `bytes` must
  // equal the plan.tight_size of the texture's format/dimensions/mips.
  virtual bool updateGnmTexture(TextureId texture, const void* pixels, std::size_t bytes,
                                std::string* error = nullptr) = 0;

  // Deterministic live memory accounting over all live textures (public
  // RGBA8/RGB8 textures are accounted as 1-mip Rgba8 plans; RGB8 expands to
  // RGBA8 before upload).
  virtual ps4::GnmTextureMemoryAccount gnmTextureMemory() const = 0;

  // Plan of a live texture (invalid/zeroed plan for unknown ids).
  virtual ps4::GnmTexturePlan gnmTexturePlan(TextureId texture) const = 0;
};

}  // namespace dg::render
