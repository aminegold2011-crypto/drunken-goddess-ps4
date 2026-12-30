// PS4 GNM texture planning, tiling/swizzle and memory accounting (task p24).
// See ps4_gnm_texture.h for the layout contract.
#include "render/ps4/ps4_gnm_texture.h"

#include <cstring>
#include <limits>

namespace dg::render::ps4 {
namespace {

std::uint32_t next_pow2(std::uint32_t value) {
  if (value <= 1) {
    return 1;
  }
  std::uint32_t out = 1;
  while (out < value) {
    out <<= 1;
  }
  return out;
}

std::uint32_t align_up(std::uint32_t value, std::uint32_t alignment) {
  return ((value + alignment - 1) / alignment) * alignment;
}

std::uint32_t div_ceil(std::uint32_t value, std::uint32_t divisor) {
  return (value + divisor - 1) / divisor;
}

std::uint32_t bit_length(std::uint32_t value) {
  std::uint32_t bits = 0;
  while (value != 0) {
    ++bits;
    value >>= 1;
  }
  return bits;
}

void set_error(std::string* error, std::string message) {
  if (error != nullptr) {
    *error = std::move(message);
  }
}

const GnmTextureFormatInfo kFormatTable[kGnmTextureFormatCount] = {
    // name     block  bw bh bytes bits surface            x y z w  srgb  unorm        srgb
    {GnmTextureFormat::Rgba8, "rgba8", false, 1, 1, 4, 32, kGnmSurface8888,
     kGnmChanX, kGnmChanY, kGnmChanZ, kGnmChanW, true, 0x00fac00au, 0x00fac90au},
    {GnmTextureFormat::Bgra8, "bgra8", false, 1, 1, 4, 32, kGnmSurface8888,
     kGnmChanZ, kGnmChanY, kGnmChanX, kGnmChanW, true, 0x00f2e00au, 0x00f2e90au},
    {GnmTextureFormat::R8, "r8", false, 1, 1, 1, 8, kGnmSurface8, kGnmChanX,
     kGnmChanConstant0, kGnmChanConstant0, kGnmChanConstant1, false, 0x00204001u,
     0x00000000u},
    {GnmTextureFormat::Bc1, "bc1", true, 4, 4, 8, 64, kGnmSurfaceBc1, kGnmChanX,
     kGnmChanY, kGnmChanZ, kGnmChanW, true, 0x00fac023u, 0x00fac923u},
    {GnmTextureFormat::Bc3, "bc3", true, 4, 4, 16, 128, kGnmSurfaceBc3, kGnmChanX,
     kGnmChanY, kGnmChanZ, kGnmChanW, true, 0x00fac025u, 0x00fac925u},
    {GnmTextureFormat::Bc4, "bc4", true, 4, 4, 8, 64, kGnmSurfaceBc4, kGnmChanX,
     kGnmChanConstant0, kGnmChanConstant0, kGnmChanConstant1, false, 0x00204026u,
     0x00000000u},
    {GnmTextureFormat::Bc5, "bc5", true, 4, 4, 16, 128, kGnmSurfaceBc5, kGnmChanX,
     kGnmChanY, kGnmChanConstant0, kGnmChanConstant1, false, 0x0022c027u,
     0x00000000u},
    {GnmTextureFormat::Bc7, "bc7", true, 4, 4, 16, 128, kGnmSurfaceBc7, kGnmChanX,
     kGnmChanY, kGnmChanZ, kGnmChanW, true, 0x00fac029u, 0x00fac929u},
};

bool valid_format(GnmTextureFormat format) {
  return static_cast<std::uint32_t>(format) < kGnmTextureFormatCount;
}

}  // namespace

const GnmTextureFormatInfo& gnm_texture_format_info(GnmTextureFormat format) {
  if (!valid_format(format)) {
    return kFormatTable[0];
  }
  return kFormatTable[static_cast<std::uint32_t>(format)];
}

const GnmTextureFormatInfo* find_gnm_texture_format(const char* name) {
  if (name == nullptr) {
    return nullptr;
  }
  for (const GnmTextureFormatInfo& info : kFormatTable) {
    if (std::strcmp(info.name, name) == 0) {
      return &info;
    }
  }
  return nullptr;
}

bool parse_gnm_texture_format(const char* name, GnmTextureFormat* out) {
  const GnmTextureFormatInfo* info = find_gnm_texture_format(name);
  if (info == nullptr) {
    return false;
  }
  if (out != nullptr) {
    *out = info->format;
  }
  return true;
}

const char* gnm_texture_format_name(GnmTextureFormat format) {
  if (!valid_format(format)) {
    return "invalid";
  }
  return kFormatTable[static_cast<std::uint32_t>(format)].name;
}

std::uint32_t gnm_texture_dataformat(GnmTextureFormat format, bool srgb) {
  if (!valid_format(format)) {
    return 0;
  }
  const GnmTextureFormatInfo& info = kFormatTable[static_cast<std::uint32_t>(format)];
  if (srgb) {
    if (!info.supports_srgb) {
      return 0;
    }
    return info.dataformat_srgb;
  }
  return info.dataformat_unorm;
}

std::uint32_t gnm_texture_full_mip_count(std::uint32_t width, std::uint32_t height) {
  const std::uint32_t largest = width > height ? width : height;
  return largest == 0 ? 0 : bit_length(largest);
}

bool plan_gnm_texture(GnmTextureFormat format, bool srgb, std::uint32_t width,
                      std::uint32_t height, std::uint32_t mip_count,
                      GnmTexturePlan* out, std::string* error) {
  if (out == nullptr) {
    set_error(error, "ps4 gnm texture: null plan output");
    return false;
  }
  *out = GnmTexturePlan{};
  if (!valid_format(format)) {
    set_error(error, "ps4 gnm texture: unknown texture format");
    return false;
  }
  const GnmTextureFormatInfo& info = kFormatTable[static_cast<std::uint32_t>(format)];
  if (srgb && !info.supports_srgb) {
    set_error(error, std::string("ps4 gnm texture: format ") + info.name +
                         " does not support sRGB sampling");
    return false;
  }
  if (width == 0 || height == 0 || width > kGnmMaxTextureDimension ||
      height > kGnmMaxTextureDimension) {
    set_error(error, "ps4 gnm texture: dimensions must be in 1..16384");
    return false;
  }
  const std::uint32_t full_chain = gnm_texture_full_mip_count(width, height);
  if (mip_count == 0 || mip_count > full_chain || mip_count > kGnmMaxTextureMips) {
    set_error(error, "ps4 gnm texture: mip_count must be in 1..min(full_chain, 16)");
    return false;
  }

  GnmTexturePlan plan;
  plan.format = format;
  plan.srgb = srgb;
  plan.width = width;
  plan.height = height;
  plan.mip_count = mip_count;
  plan.tiling_index = kGnmTextureTilingIndexThin1DThin;
  plan.dataformat = gnm_texture_dataformat(format, srgb);
  plan.base_align = kGnmTextureBaseAlign;
  plan.pow2pad = mip_count > 1;
  plan.mips.reserve(mip_count);

  const std::uint32_t block_w = info.block_width;
  const std::uint32_t block_h = info.block_height;
  const std::uint32_t element_bytes = info.element_bytes;

  // Mip 0 padded element geometry: power-of-two pad (multi-mip), micro-tile
  // alignment (8 elements), then the post-expansion power-of-two pad that
  // OpenGNM sceGpaComputeSurfaceInfo applies when surfaceflags.pow2pad is set.
  const std::uint32_t mip0_ew = div_ceil(width, block_w);
  const std::uint32_t mip0_eh = div_ceil(height, block_h);
  std::uint32_t pitch_elements = mip0_ew;
  std::uint32_t height_elements = mip0_eh;
  if (plan.pow2pad) {
    pitch_elements = next_pow2(pitch_elements);
    height_elements = next_pow2(height_elements);
  }
  pitch_elements = align_up(pitch_elements, kGnmTextureMicroTileWidth);
  height_elements = align_up(height_elements, kGnmTextureMicroTileHeight);
  if (plan.pow2pad) {
    pitch_elements = next_pow2(pitch_elements);
    height_elements = next_pow2(height_elements);
  }
  const std::uint32_t base_pixel_pitch = pitch_elements * block_w;

  std::uint64_t offset = 0;
  for (std::uint32_t level = 0; level < mip_count; ++level) {
    GnmTextureMipPlan mip;
    mip.level = level;
    mip.width = (width >> level) == 0 ? 1u : (width >> level);
    mip.height = (height >> level) == 0 ? 1u : (height >> level);
    mip.elements_width = div_ceil(mip.width, block_w);
    mip.elements_height = div_ceil(mip.height, block_h);

    if (level == 0) {
      mip.pitch_elements = pitch_elements;
      mip.height_elements = height_elements;
    } else {
      // OpenGNM ComputeMipLevel: width follows the mip-0 pixel pitch shifted
      // by the mip level; height follows the base height shifted by the level.
      const std::uint32_t width_px = (base_pixel_pitch >> level) == 0
                                         ? 1u
                                         : (base_pixel_pitch >> level);
      const std::uint32_t height_px = mip.height;
      std::uint32_t ew = div_ceil(width_px, block_w);
      std::uint32_t eh = div_ceil(height_px, block_h);
      if (plan.pow2pad) {
        ew = next_pow2(ew);
        eh = next_pow2(eh);
      }
      ew = align_up(ew, kGnmTextureMicroTileWidth);
      eh = align_up(eh, kGnmTextureMicroTileHeight);
      if (plan.pow2pad) {
        ew = next_pow2(ew);
        eh = next_pow2(eh);
      }
      mip.pitch_elements = ew;
      mip.height_elements = eh;
    }

    mip.pitch_pixels = mip.pitch_elements * block_w;
    mip.height_pixels = mip.height_elements * block_h;
    mip.micro_tiles_x = mip.pitch_elements / kGnmTextureMicroTileWidth;
    mip.micro_tiles_y = mip.height_elements / kGnmTextureMicroTileHeight;
    mip.tight_size = static_cast<std::uint64_t>(mip.elements_width) *
                     mip.elements_height * element_bytes;
    mip.offset = offset;
    mip.tiled_size = static_cast<std::uint64_t>(mip.pitch_elements) *
                     mip.height_elements * element_bytes;
    offset += mip.tiled_size;
    plan.tight_size += mip.tight_size;
    plan.pitch_elements = level == 0 ? mip.pitch_elements : plan.pitch_elements;
    plan.height_elements = level == 0 ? mip.height_elements : plan.height_elements;
    plan.mips.push_back(mip);
  }

  const GnmTextureMipPlan& mip0 = plan.mips.front();
  plan.pitch_pixels = mip0.pitch_pixels;
  plan.tiled_size = offset;
  plan.padding_bytes = plan.tiled_size - plan.tight_size;

  // GnmTexture descriptor words (little-endian layout of OpenGNM GnmTexture).
  const std::uint32_t numformat = srgb ? kGnmNumFormatSrgb : kGnmNumFormatUnorm;
  plan.desc_words[0] = 0;  // baseaddress
  plan.desc_words[1] = (static_cast<std::uint32_t>(info.gnm_surface_format & 0x3fu) << 20) |
                       ((numformat & 0x0fu) << 26);
  plan.desc_words[2] = (width - 1u) | ((height - 1u) << 14) |
                       ((kGnmTexturePerfModMax & 0x7u) << 28);
  plan.desc_words[3] = static_cast<std::uint32_t>(info.channel_x & 0x7u) |
                       (static_cast<std::uint32_t>(info.channel_y & 0x7u) << 3) |
                       (static_cast<std::uint32_t>(info.channel_z & 0x7u) << 6) |
                       (static_cast<std::uint32_t>(info.channel_w & 0x7u) << 9) |
                       ((mip_count - 1u) << 16) |
                       (static_cast<std::uint32_t>(plan.tiling_index & 0x1fu) << 20) |
                       (plan.pow2pad ? (1u << 25) : 0u) | (1u << 26) |  // mtype2 = 1
                       ((kGnmTexture2DType & 0x0fu) << 28);
  plan.desc_words[4] = ((plan.pitch_pixels - 1u) & 0x3fffu) << 13;  // depth-1 = 0
  plan.desc_words[5] = 1u << 13;  // basearray = 0, lastarray = 1 slice
  plan.desc_words[6] = 0;
  plan.desc_words[7] = 0;

  *out = std::move(plan);
  return true;
}

bool plan_gnm_texture(const char* format_name, bool srgb, std::uint32_t width,
                      std::uint32_t height, std::uint32_t mip_count,
                      GnmTexturePlan* out, std::string* error) {
  GnmTextureFormat format = GnmTextureFormat::Rgba8;
  if (!parse_gnm_texture_format(format_name, &format)) {
    *out = GnmTexturePlan{};
    set_error(error, "ps4 gnm texture: unsupported texture format");
    return false;
  }
  return plan_gnm_texture(format, srgb, width, height, mip_count, out, error);
}

void gnm_texture_descriptor_with_memory_type(const std::uint32_t in_words[8],
                                             std::uintptr_t base_address, bool readonly,
                                             std::uint32_t out_words[8]) {
  std::uint32_t words[8] = {};
  for (int i = 0; i < 8; ++i) {
    words[i] = in_words[i];
  }
  const std::uint64_t addr8 = static_cast<std::uint64_t>(base_address) >> 8;
  words[0] = static_cast<std::uint32_t>(addr8 & 0xffffffffu);
  words[1] = (words[1] & ~0x3fu) | (static_cast<std::uint32_t>(addr8 >> 32) & 0x3fu);
  // mtype_l2 bits [7:6] of word1 = (memtype & 3); GNM_MEMORY_READONLY low bits
  // are zero and l1cachebypass=false keeps mtype0 = 1 (bits [31:30]).
  words[1] = (words[1] & ~(0x3u << 6)) | (readonly ? (1u << 30) : 0u);
  if (readonly) {
    words[3] |= (1u << 26);  // mtype2 = (memtype & GNM_MEMORY_READONLY) != 0
  } else {
    words[3] &= ~(1u << 26);
  }
  for (int i = 0; i < 8; ++i) {
    out_words[i] = words[i];
  }
}

void gnm_texture_descriptor_with_base(const GnmTexturePlan& plan,
                                      std::uintptr_t base_address, bool readonly,
                                      std::uint32_t out_words[8]) {
  gnm_texture_descriptor_with_memory_type(plan.desc_words, base_address, readonly,
                                          out_words);
}

std::uint64_t gnm_texture_tight_size(GnmTextureFormat format, std::uint32_t width,
                                     std::uint32_t height, std::uint32_t mip_count) {
  GnmTexturePlan plan;
  if (!plan_gnm_texture(format, false, width, height, mip_count, &plan)) {
    return 0;
  }
  return plan.tight_size;
}

bool swizzle_gnm_texture_mip(const GnmTexturePlan& plan, std::uint32_t level,
                             const std::uint8_t* tight_mip, std::size_t tight_mip_size,
                             std::uint8_t* tiled, std::size_t tiled_size,
                             std::string* error) {
  if (level >= plan.mips.size()) {
    set_error(error, "ps4 gnm texture: mip level out of range");
    return false;
  }
  const GnmTextureMipPlan& mip = plan.mips[level];
  if (tight_mip == nullptr || tiled == nullptr) {
    set_error(error, "ps4 gnm texture: null swizzle buffer");
    return false;
  }
  if (static_cast<std::uint64_t>(tight_mip_size) < mip.tight_size) {
    set_error(error, "ps4 gnm texture: tight mip buffer is smaller than planned size");
    return false;
  }
  if (static_cast<std::uint64_t>(tiled_size) < mip.offset + mip.tiled_size) {
    set_error(error, "ps4 gnm texture: tiled buffer is smaller than planned size");
    return false;
  }
  const std::uint32_t element_bytes = gnm_texture_format_info(plan.format).element_bytes;
  const std::uint64_t tile_bytes =
      static_cast<std::uint64_t>(kGnmTextureMicroTileElements) * element_bytes;
  std::uint8_t* dst_base = tiled + mip.offset;
  std::memset(dst_base, 0, static_cast<std::size_t>(mip.tiled_size));
  for (std::uint32_t ey = 0; ey < mip.elements_height; ++ey) {
    const std::uint32_t ty = ey >> 3;
    const std::uint32_t ly = ey & 7u;
    const std::uint64_t row = static_cast<std::uint64_t>(ey) * mip.elements_width;
    for (std::uint32_t ex = 0; ex < mip.elements_width; ++ex) {
      const std::uint32_t tx = ex >> 3;
      const std::uint32_t lx = ex & 7u;
      const std::uint32_t index = (lx & 1u) | ((ly & 1u) << 1) |
                                  (((lx >> 1) & 1u) << 2) | (((ly >> 1) & 1u) << 3) |
                                  (((lx >> 2) & 1u) << 4) | (((ly >> 2) & 1u) << 5);
      const std::uint64_t tile_index =
          static_cast<std::uint64_t>(ty) * mip.micro_tiles_x + tx;
      std::uint8_t* dst = dst_base + tile_index * tile_bytes +
                          static_cast<std::uint64_t>(index) * element_bytes;
      const std::uint8_t* src =
          tight_mip + (row + ex) * static_cast<std::uint64_t>(element_bytes);
      std::memcpy(dst, src, element_bytes);
    }
  }
  return true;
}

bool unswizzle_gnm_texture_mip(const GnmTexturePlan& plan, std::uint32_t level,
                               const std::uint8_t* tiled, std::size_t tiled_size,
                               std::uint8_t* tight_mip, std::size_t tight_mip_size,
                               std::string* error) {
  if (level >= plan.mips.size()) {
    set_error(error, "ps4 gnm texture: mip level out of range");
    return false;
  }
  const GnmTextureMipPlan& mip = plan.mips[level];
  if (tight_mip == nullptr || tiled == nullptr) {
    set_error(error, "ps4 gnm texture: null unswizzle buffer");
    return false;
  }
  if (static_cast<std::uint64_t>(tight_mip_size) < mip.tight_size) {
    set_error(error, "ps4 gnm texture: tight mip buffer is smaller than planned size");
    return false;
  }
  if (static_cast<std::uint64_t>(tiled_size) < mip.offset + mip.tiled_size) {
    set_error(error, "ps4 gnm texture: tiled buffer is smaller than planned size");
    return false;
  }
  const std::uint32_t element_bytes = gnm_texture_format_info(plan.format).element_bytes;
  const std::uint64_t tile_bytes =
      static_cast<std::uint64_t>(kGnmTextureMicroTileElements) * element_bytes;
  const std::uint8_t* src_base = tiled + mip.offset;
  for (std::uint32_t ey = 0; ey < mip.elements_height; ++ey) {
    const std::uint32_t ty = ey >> 3;
    const std::uint32_t ly = ey & 7u;
    const std::uint64_t row = static_cast<std::uint64_t>(ey) * mip.elements_width;
    for (std::uint32_t ex = 0; ex < mip.elements_width; ++ex) {
      const std::uint32_t tx = ex >> 3;
      const std::uint32_t lx = ex & 7u;
      const std::uint32_t index = (lx & 1u) | ((ly & 1u) << 1) |
                                  (((lx >> 1) & 1u) << 2) | (((ly >> 1) & 1u) << 3) |
                                  (((lx >> 2) & 1u) << 4) | (((ly >> 2) & 1u) << 5);
      const std::uint64_t tile_index =
          static_cast<std::uint64_t>(ty) * mip.micro_tiles_x + tx;
      const std::uint8_t* src = src_base + tile_index * tile_bytes +
                                static_cast<std::uint64_t>(index) * element_bytes;
      std::uint8_t* dst =
          tight_mip + (row + ex) * static_cast<std::uint64_t>(element_bytes);
      std::memcpy(dst, src, element_bytes);
    }
  }
  return true;
}

bool swizzle_gnm_texture(const GnmTexturePlan& plan, const std::uint8_t* tight,
                         std::size_t tight_size, std::uint8_t* tiled,
                         std::size_t tiled_size, std::string* error) {
  if (tight == nullptr || tiled == nullptr) {
    set_error(error, "ps4 gnm texture: null swizzle buffer");
    return false;
  }
  if (static_cast<std::uint64_t>(tight_size) < plan.tight_size) {
    set_error(error, "ps4 gnm texture: tight buffer is smaller than planned size");
    return false;
  }
  if (static_cast<std::uint64_t>(tiled_size) < plan.tiled_size) {
    set_error(error, "ps4 gnm texture: tiled buffer is smaller than planned size");
    return false;
  }
  std::memset(tiled, 0, static_cast<std::size_t>(plan.tiled_size));
  // Tight mip chain is stored back-to-back; track its own running offset.
  std::uint64_t tight_offset = 0;
  for (std::uint32_t level = 0; level < plan.mips.size(); ++level) {
    const GnmTextureMipPlan& mip = plan.mips[level];
    if (!swizzle_gnm_texture_mip(plan, level, tight + tight_offset,
                                 static_cast<std::size_t>(mip.tight_size), tiled,
                                 tiled_size, error)) {
      return false;
    }
    tight_offset += mip.tight_size;
  }
  return true;
}

bool unswizzle_gnm_texture(const GnmTexturePlan& plan, const std::uint8_t* tiled,
                           std::size_t tiled_size, std::uint8_t* tight,
                           std::size_t tight_size, std::string* error) {
  if (tight == nullptr || tiled == nullptr) {
    set_error(error, "ps4 gnm texture: null unswizzle buffer");
    return false;
  }
  if (static_cast<std::uint64_t>(tight_size) < plan.tight_size) {
    set_error(error, "ps4 gnm texture: tight buffer is smaller than planned size");
    return false;
  }
  if (static_cast<std::uint64_t>(tiled_size) < plan.tiled_size) {
    set_error(error, "ps4 gnm texture: tiled buffer is smaller than planned size");
    return false;
  }
  std::uint64_t tight_offset = 0;
  for (std::uint32_t level = 0; level < plan.mips.size(); ++level) {
    const GnmTextureMipPlan& mip = plan.mips[level];
    if (!unswizzle_gnm_texture_mip(plan, level, tiled, tiled_size,
                                   tight + tight_offset,
                                   static_cast<std::size_t>(mip.tight_size), error)) {
      return false;
    }
    tight_offset += mip.tight_size;
  }
  return true;
}

std::uint64_t gnm_fnv1a64(const std::uint8_t* data, std::size_t size) {
  std::uint64_t hash = 1469598103934665603ull;
  for (std::size_t i = 0; i < size; ++i) {
    hash ^= data[i];
    hash *= 1099511628211ull;
  }
  return hash;
}

GnmTextureBudgetVerdict evaluate_gnm_texture_budget(std::uint64_t bytes,
                                                    std::uint64_t target_bytes,
                                                    std::uint64_t cap_bytes) {
  if (bytes <= target_bytes) {
    return GnmTextureBudgetVerdict::WithinTarget;
  }
  if (bytes <= cap_bytes) {
    return GnmTextureBudgetVerdict::WithinCap;
  }
  return GnmTextureBudgetVerdict::OverCap;
}

void GnmTextureMemoryAccount::add(const GnmTexturePlan& plan) {
  ++texture_count;
  mip_count += plan.mips.size();
  tight_bytes += plan.tight_size;
  tiled_bytes += plan.tiled_size;
  padding_bytes += plan.padding_bytes;
  if (plan.tiled_size > max_texture_tiled_bytes) {
    max_texture_tiled_bytes = plan.tiled_size;
  }
}

}  // namespace dg::render::ps4
