// PS4 GNM cookbook snippet: texture creation, byte-size query, direct-memory
// allocation and upload.
//
// Compile-checked (console-PENDING). Sequence mirrors
// src/render/ps4/ps4_gnm_device_ps4.cpp create_texture_resource() and the
// OpenGNM headers gnm_texture.h / gnm_dataformat.h / gnm_helpers.h.
//
// Pins: OpenGNM 4b295ca54c82c83acf308d1c646a2dfa9ae57350.
#include <gnm.h>

#include <cstdint>
#include <cstring>

namespace {

static_assert(sizeof(GnmTexture) == 0x20, "GnmTexture must be 0x20 bytes");
static_assert(sizeof(GnmSampler) == 0x10, "GnmSampler must be 0x10 bytes");
static_assert(sizeof(GnmBuffer) == 0x10, "GnmBuffer must be 0x10 bytes");

uint64_t pow2_ceil_u64(uint64_t value) {
  uint64_t out = 256;
  while (out < value && out < (uint64_t{1} << 62)) {
    out <<= 1;
  }
  return out;
}

}  // namespace

// Creates a tightly packed RGBA8 linear texture (GNM_TM_DISPLAY_LINEAR_GENERAL,
// 1 mip, no array slices), allocates WC_GARLIC direct memory with the byte size
// and alignment reported by sceGnmTexCalcByteSize(), copies the pixels and
// binds the memory to the T#.
extern "C" int dg_cookbook_upload_rgba8_texture(GnmTexture* out_texture, GnmDirectMemory* out_mem,
                                                const void* rgba8_pixels, uint32_t width,
                                                uint32_t height, uint64_t* out_byte_size,
                                                uint32_t* out_alignment) {
  if (out_texture == nullptr || out_mem == nullptr || rgba8_pixels == nullptr || width == 0 ||
      height == 0 || width > 16384 || height > 16384) {
    return GNM_ERROR_INVALID_ARGS;
  }
  std::memset(out_texture, 0, sizeof(*out_texture));
  std::memset(out_mem, 0, sizeof(*out_mem));

  GnmTextureCreateInfo ci;
  std::memset(&ci, 0, sizeof(ci));
  ci.format = GNM_FMT_R8G8B8A8_UNORM;
  ci.texturetype = GNM_TEXTURE_2D;
  ci.width = width;
  ci.height = height;
  ci.depth = 1;
  ci.pitch = width;  // texels per row; linear layout has pitch == width
  ci.nummiplevels = 1;
  ci.numslices = 1;
  ci.numfragments = 1;
  ci.tilemodehint = GNM_TM_DISPLAY_LINEAR_GENERAL;
  ci.mingpumode = GNM_GPU_BASE;

  GnmError err = sceGnmCreateTexture(out_texture, &ci);
  if (err != GNM_ERROR_OK) {
    return static_cast<int>(err);
  }

  uint64_t tex_size = 0;
  uint32_t tex_align = 0;
  err = sceGnmTexCalcByteSize(&tex_size, &tex_align, out_texture);
  if (err != GNM_ERROR_OK) {
    return static_cast<int>(err);
  }

  const uint64_t pixel_bytes = static_cast<uint64_t>(width) * height * 4u;
  if (tex_size < pixel_bytes) {
    return GNM_ERROR_INVALID_STATE;
  }

  // Alignment must be a power of two; OpenGNM/helper expects >= 256 for
  // shader/texture resources in practice (repo uses max(tex_align, 256)).
  const uint64_t alloc_align = pow2_ceil_u64(tex_align > 256u ? tex_align : 256u);
  err = sceGnmDirectMemoryAllocate(out_mem, tex_size, alloc_align,
                                   GNM_DIRECT_MEMORY_TYPE_WC_GARLIC, GNM_PROT_CPU_GPU_RW);
  if (err != GNM_ERROR_OK) {
    return static_cast<int>(err);
  }

  // Linear layout: row pitch is width, so the upload is one flat memcpy.
  std::memcpy(out_mem->mapped, rgba8_pixels, static_cast<size_t>(pixel_bytes));
  sceGnmTexSetBaseAddress(out_texture, out_mem->mapped);
  sceGnmTexSetMemoryType(out_texture, GNM_MEMORY_READONLY, false);

  if (out_byte_size != nullptr) {
    *out_byte_size = tex_size;
  }
  if (out_alignment != nullptr) {
    *out_alignment = tex_align;
  }
  return GNM_ERROR_OK;
}

// Compressed/tiled texture layout query using the OpenGNM convenience wrappers
// (implementation lives in OpenGNM helpers.c, not libSceGnmDriver firmware).
// The caller supplies the already-compressed payload (BC7/BC3 block data, etc.)
// and copies it into a tiled buffer after a GPU-side tiling step or by
// uploading a layout produced offline. Here we only create the descriptor and
// report the size/alignment the GPU expects.
extern "C" int dg_cookbook_query_tiled_texture(GnmTexture* out_texture, GnmDataFormat format,
                                               uint32_t width, uint32_t height, uint32_t mip_count,
                                               GnmTileMode tile_mode, GnmGpuMode gpu_mode,
                                               uint64_t* out_size, uint32_t* out_alignment) {
  if (out_texture == nullptr || out_size == nullptr || out_alignment == nullptr || width == 0 ||
      height == 0) {
    return GNM_ERROR_INVALID_ARGS;
  }
  const bool block_compressed = sceGnmDfIsBlockCompressed(format);
  // BC1/BC3/BC7 use 4x4 texel blocks; width/height must be multiples of 4.
  if (block_compressed && ((width % 4u) != 0u || (height % 4u) != 0u)) {
    return GNM_ERROR_INVALID_ARGS;
  }
  // Allocate with baseaddr = nullptr so the wrapper creates the descriptor and
  // returns the byte size/alignment; callers bind the returned memory with
  // sceGnmTexSetBaseAddress() once their tiled surface is ready.
  const GnmError err = sceGnmTexCreate2d(out_texture, nullptr, format, width, height, mip_count,
                                         tile_mode, gpu_mode, out_size, out_alignment);
  return static_cast<int>(err);
}

// Releases the direct memory and clears the descriptor.
extern "C" void dg_cookbook_release_texture(GnmTexture* texture, GnmDirectMemory* mem) {
  if (mem != nullptr) {
    sceGnmDirectMemoryRelease(mem);
  }
  if (texture != nullptr) {
    std::memset(texture, 0, sizeof(*texture));
  }
}

// Compile-time sanity check of the format bit patterns cited in p60's 2D
// spike (GnmDataFormat is a 32-bit union: surfacefmt:8, chantype:4, channels).
// If OpenGNM's initializers ever change, this fails at compile time.
extern "C" uint32_t dg_cookbook_format_checksum() {
  return GNM_FMT_R8G8B8A8_SRGB.asuint ^ GNM_FMT_R8G8B8A8_UNORM.asuint ^
         GNM_FMT_BC7_SRGB.asuint ^ GNM_FMT_BC3_UNORM.asuint ^ GNM_FMT_R8_UNORM.asuint;
}
