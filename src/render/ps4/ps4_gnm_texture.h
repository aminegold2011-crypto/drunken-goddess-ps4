// PS4 GNM texture planning, tiling/swizzle and memory accounting (task p24).
//
// This is the shared, host-testable definition of the PS4 texture upload path
// for every x01 runtime texture format (rgba8, bgra8, r8, bc1, bc3, bc4, bc5,
// bc7). It deliberately does not include OpenGNM or OpenOrbis headers so the
// same code compiles on Windows/Linux hosts and inside the Orbis build.
//
// Layout contract (verified byte-exact against a patched OpenGNM 4b295ca
// gpuaddr/Surface library; see docs/ps4/textures_upload.md):
//   * Tile mode: GNM_TM_THIN_1D_THIN (tiling index 0x0d), micro-tiled.
//   * One "element" is a pixel for uncompressed formats or a 4x4 block for
//     BCn formats. Element bytes: 1 (r8), 4 (rgba8/bgra8), 8 (bc1/bc4),
//     16 (bc3/bc5/bc7).
//   * A micro tile is 8x8 elements:
//       r8       -> 8x8 pixels  (64 B)
//       rgba8    -> 8x8 pixels  (256 B)
//       bgra8    -> 8x8 pixels  (256 B)
//       bc1/bc4  -> 32x32 pixels (512 B)
//       bc3/5/7  -> 32x32 pixels (1024 B)
//   * Mip 0 pitch/height are padded to 8 elements. With >1 mip
//     (GnmTexture::pow2pad = 1) every mip's element dimensions are rounded up
//     to a power of two, then to 8 elements, then to a power of two again
//     (exactly OpenGNM sceGpaComputeSurfaceInfo); mip m>0 takes its width from
//     (mip0 pixel pitch >> m) and its height from (base height >> m).
//   * Mips are stored back-to-back (no extra per-mip alignment) and each mip
//     is swizzled independently with micro-tile index
//         ((y>>3) * tiles_x + (x>>3)) * 64 * elem_bytes
//       plus element index inside the 8x8 tile
//         (x0) | (y0<<1) | (x1<<2) | (y1<<3) | (x2<<4) | (y2<<5).
//     Untouched padding bytes are zero.
//   * GnmTexture descriptor fields are built directly from the plan (the
//     pinned OpenGNM sceGnmCreateTexture/sceGnmTexCalcByteSize has a BCn
//     geometry bug: block expansion is disabled, pitch is not restored and
//     bitsperfrag is not propagated to the surface context).
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

namespace dg::render::ps4 {

enum class GnmTextureFormat : std::uint8_t {
  Rgba8 = 0,
  Bgra8 = 1,
  R8 = 2,
  Bc1 = 3,
  Bc3 = 4,
  Bc4 = 5,
  Bc5 = 6,
  Bc7 = 7,
  Count = 8,
};

inline constexpr std::uint32_t kGnmTextureFormatCount = 8;
inline constexpr std::uint32_t kGnmMaxTextureDimension = 16384;
inline constexpr std::uint32_t kGnmMaxTextureMips = 16;  // GnmTexture::lastlevel is 4 bits
inline constexpr std::uint32_t kGnmTextureMicroTileWidth = 8;
inline constexpr std::uint32_t kGnmTextureMicroTileHeight = 8;
inline constexpr std::uint32_t kGnmTextureMicroTileElements = 64;
inline constexpr std::uint32_t kGnmTextureBaseAlign = 256;
inline constexpr std::uint32_t kGnmTexture2DType = 0x9;      // GNM_TEXTURE_2D
inline constexpr std::uint32_t kGnmTexturePerfModMax = 0x7;  // GNM_TEX_PERFMOD_MAX
inline constexpr std::uint8_t kGnmTextureTileModeThin1DThin = 0x0d;  // GNM_TM_THIN_1D_THIN

// GNM_TM_THIN_1D_THIN resolves to GNM_ARRAY_1D_TILED_THIN1 (micro-tiled);
// tiling index stored in GnmTexture is 0x0d.
inline constexpr std::uint8_t kGnmTextureTilingIndexThin1DThin = 0x0d;

// GNM channel selectors (GnmChannel enum values).
inline constexpr std::uint8_t kGnmChanConstant0 = 0;
inline constexpr std::uint8_t kGnmChanConstant1 = 1;
inline constexpr std::uint8_t kGnmChanX = 4;
inline constexpr std::uint8_t kGnmChanY = 5;
inline constexpr std::uint8_t kGnmChanZ = 6;
inline constexpr std::uint8_t kGnmChanW = 7;

// GNM surface data formats (GnmImageFormat enum values).
inline constexpr std::uint8_t kGnmSurface8 = 0x01;
inline constexpr std::uint8_t kGnmSurface8888 = 0x0a;
inline constexpr std::uint8_t kGnmSurfaceBc1 = 0x23;
inline constexpr std::uint8_t kGnmSurfaceBc3 = 0x25;
inline constexpr std::uint8_t kGnmSurfaceBc4 = 0x26;
inline constexpr std::uint8_t kGnmSurfaceBc5 = 0x27;
inline constexpr std::uint8_t kGnmSurfaceBc7 = 0x29;

// GnmImgNumFormat values used by textures.
inline constexpr std::uint8_t kGnmNumFormatUnorm = 0x0;
inline constexpr std::uint8_t kGnmNumFormatSrgb = 0x9;

// Format table entry. `element_bytes` is bytes per pixel (uncompressed) or per
// 4x4 block (BCn); `element_bits` is GNM's bits per element (8/32/64/128),
// i.e. the value that drives micro-tile geometry and swizzle.
struct GnmTextureFormatInfo {
  GnmTextureFormat format = GnmTextureFormat::Rgba8;
  const char* name = "";
  bool block_compressed = false;
  std::uint8_t block_width = 1;   // pixels per element along x (1 or 4)
  std::uint8_t block_height = 1;  // pixels per element along y (1 or 4)
  std::uint8_t element_bytes = 4; // bytes per pixel/block
  std::uint8_t element_bits = 32; // GNM bits per element
  std::uint8_t gnm_surface_format = kGnmSurface8888;
  std::uint8_t channel_x = kGnmChanX;
  std::uint8_t channel_y = kGnmChanY;
  std::uint8_t channel_z = kGnmChanZ;
  std::uint8_t channel_w = kGnmChanW;
  bool supports_srgb = true;
  std::uint32_t dataformat_unorm = 0;
  std::uint32_t dataformat_srgb = 0;
};

const GnmTextureFormatInfo& gnm_texture_format_info(GnmTextureFormat format);
const GnmTextureFormatInfo* find_gnm_texture_format(const char* name);
bool parse_gnm_texture_format(const char* name, GnmTextureFormat* out);
const char* gnm_texture_format_name(GnmTextureFormat format);

// GnmDataFormat.asuint = surfacefmt | (numformat<<8) | (x<<12) | (y<<15) |
// (z<<18) | (w<<21); srgb selects GNM_IMG_NUM_FORMAT_SRGB when supported.
std::uint32_t gnm_texture_dataformat(GnmTextureFormat format, bool srgb);

// Full mip chain length: floor(log2(max(width, height))) + 1 (1..15 for
// dimensions <= 16384). The x01 converter clamps metadata mip_count to this.
std::uint32_t gnm_texture_full_mip_count(std::uint32_t width, std::uint32_t height);

struct GnmTextureMipPlan {
  std::uint32_t level = 0;
  // Logical mip dimensions (max(1, base >> level)).
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  // Tight payload geometry: blocks for BCn, pixels otherwise.
  std::uint32_t elements_width = 0;
  std::uint32_t elements_height = 0;
  // Tiled geometry in elements (pitch/height padded to the micro-tile grid).
  std::uint32_t pitch_elements = 0;
  std::uint32_t height_elements = 0;
  // Tiled pitch/height in pixels (pitch is the value stored in GnmTexture).
  std::uint32_t pitch_pixels = 0;
  std::uint32_t height_pixels = 0;
  std::uint32_t micro_tiles_x = 0;
  std::uint32_t micro_tiles_y = 0;
  std::uint64_t tight_size = 0;  // bytes in the tight x01 payload
  std::uint64_t offset = 0;      // byte offset in the tiled allocation
  std::uint64_t tiled_size = 0;  // bytes occupied in the tiled allocation
};

struct GnmTexturePlan {
  GnmTextureFormat format = GnmTextureFormat::Rgba8;
  bool srgb = false;
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  std::uint32_t mip_count = 0;
  std::uint8_t tiling_index = kGnmTextureTilingIndexThin1DThin;
  std::uint32_t dataformat = 0;
  std::uint32_t pitch_pixels = 0;  // mip 0 GNM pitch in pixels
  std::uint32_t pitch_elements = 0;
  std::uint32_t height_elements = 0;
  std::uint32_t base_align = kGnmTextureBaseAlign;
  bool pow2pad = false;
  std::uint64_t tight_size = 0;   // sum of tight mip bytes (x01 raw_size)
  std::uint64_t tiled_size = 0;   // bytes to allocate
  std::uint64_t padding_bytes = 0;
  // 8-word GnmTexture descriptor (little-endian) as produced by
  // sceGnmCreateTexture with THIN_1D_THIN and base address 0 (mtype0 = 0,
  // initial mtype2 = 1; gnm_texture_descriptor_with_base applies the base
  // address and readonly memory-type fields).
  std::uint32_t desc_words[8] = {};
  std::vector<GnmTextureMipPlan> mips;
};

// Builds the plan for a texture. Returns false with `error` for unknown
// format, unsupported sRGB combination, zero/oversized dimensions, or a mip
// count outside 1..min(full_chain, 16).
bool plan_gnm_texture(GnmTextureFormat format, bool srgb, std::uint32_t width,
                      std::uint32_t height, std::uint32_t mip_count,
                      GnmTexturePlan* out, std::string* error = nullptr);
bool plan_gnm_texture(const char* format_name, bool srgb, std::uint32_t width,
                      std::uint32_t height, std::uint32_t mip_count,
                      GnmTexturePlan* out, std::string* error = nullptr);

// Descriptor helpers. The base address must be 256-byte aligned (asserted by
// the device); bits [39:8] go to baseaddress/baseaddresshi (256B units).
// `readonly` mirrors sceGnmTexSetMemoryType(tex, GNM_MEMORY_READONLY, false):
// mtype_l2=0, mtype0=1, mtype2=1.
void gnm_texture_descriptor_with_base(const GnmTexturePlan& plan,
                                      std::uintptr_t base_address, bool readonly,
                                      std::uint32_t out_words[8]);
void gnm_texture_descriptor_with_memory_type(const std::uint32_t in_words[8],
                                             std::uintptr_t base_address, bool readonly,
                                             std::uint32_t out_words[8]);

// Tight payload byte size for a dimension/mip set (0 on invalid input).
std::uint64_t gnm_texture_tight_size(GnmTextureFormat format, std::uint32_t width,
                                     std::uint32_t height, std::uint32_t mip_count);

// Swizzle the whole tight mip chain into a tiled allocation of plan.tiled_size
// bytes. `tiled` is zero-filled first; padding bytes remain zero. All size
// arguments must be at least the sizes required by the plan.
bool swizzle_gnm_texture(const GnmTexturePlan& plan, const std::uint8_t* tight,
                         std::size_t tight_size, std::uint8_t* tiled,
                         std::size_t tiled_size, std::string* error = nullptr);
// Inverse of swizzle_gnm_texture: reconstructs the exact tight mip chain.
bool unswizzle_gnm_texture(const GnmTexturePlan& plan, const std::uint8_t* tiled,
                           std::size_t tiled_size, std::uint8_t* tight,
                           std::size_t tight_size, std::string* error = nullptr);

// Per-mip variants. `tiled` points at the whole tiled allocation (size
// plan.tiled_size); the helpers touch only [mip.offset, mip.offset +
// mip.tiled_size). `tight_mip` is the tight source/result for that mip.
bool swizzle_gnm_texture_mip(const GnmTexturePlan& plan, std::uint32_t level,
                             const std::uint8_t* tight_mip, std::size_t tight_mip_size,
                             std::uint8_t* tiled, std::size_t tiled_size,
                             std::string* error = nullptr);
bool unswizzle_gnm_texture_mip(const GnmTexturePlan& plan, std::uint32_t level,
                               const std::uint8_t* tiled, std::size_t tiled_size,
                               std::uint8_t* tight_mip, std::size_t tight_mip_size,
                               std::string* error = nullptr);

// FNV-1a 64-bit used by golden fixtures and tooling.
std::uint64_t gnm_fnv1a64(const std::uint8_t* data, std::size_t size);

// Budget constants from docs/rendering/texture_pipeline.md (bytes).
inline constexpr std::uint64_t kGnmTextureUiBudgetTargetBytes = 128ull * 1024 * 1024;
inline constexpr std::uint64_t kGnmTextureUiBudgetCapBytes = 192ull * 1024 * 1024;
inline constexpr std::uint64_t kGnmTextureRuntimeBudgetTargetBytes = 768ull * 1024 * 1024;
inline constexpr std::uint64_t kGnmTextureRuntimeBudgetCapBytes = 1024ull * 1024 * 1024;
inline constexpr std::uint64_t kGnmTexturePerEntryCapBytes = 1024ull * 1024 * 1024;
inline constexpr std::uint64_t kGnmTextureProjectBudgetBytes = 2560ull * 1024 * 1024;

enum class GnmTextureBudgetVerdict : std::uint8_t {
  WithinTarget = 0,  // bytes <= target
  WithinCap = 1,     // target < bytes <= cap
  OverCap = 2,       // bytes > cap
};

GnmTextureBudgetVerdict evaluate_gnm_texture_budget(std::uint64_t bytes,
                                                    std::uint64_t target_bytes,
                                                    std::uint64_t cap_bytes);

// Accumulates deterministic upload/tiling memory accounting for a set of
// texture plans (used by backend statistics, tests and tools).
struct GnmTextureMemoryAccount {
  std::uint64_t texture_count = 0;
  std::uint64_t mip_count = 0;
  std::uint64_t tight_bytes = 0;
  std::uint64_t tiled_bytes = 0;
  std::uint64_t padding_bytes = 0;
  std::uint64_t max_texture_tiled_bytes = 0;

  void add(const GnmTexturePlan& plan);
};

}  // namespace dg::render::ps4
