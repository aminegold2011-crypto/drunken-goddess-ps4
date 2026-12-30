// DGSM v1 runtime container reader shared by the host reference and PS4 code.
// Layout is documented in convert_asset.py and docs/ps4/gnm_3d_spike.md.
#pragma once

#include <cstddef>
#include <cstdint>
#include <cstring>

namespace dg {
namespace skin {

constexpr uint32_t kDgsmVersion = 1;
constexpr uint32_t kDgsmVertexStride = 64;
constexpr uint32_t kDgsmNumBones = 8;
constexpr uint32_t kDgsmFileHeaderSize = 32;
constexpr uint32_t kDgsmPrimRecordSize = 40;
constexpr uint32_t kDgsmMaxPrimitives = 16;

struct DgsmFileHeader {
  char magic[4];
  uint32_t version;
  uint32_t num_primitives;
  uint32_t vertex_stride;
  uint32_t num_bones;
  uint32_t header_size;
  uint32_t reserved0;
  uint32_t reserved1;
};
static_assert(sizeof(DgsmFileHeader) == kDgsmFileHeaderSize, "DGSM header size");

struct DgsmPrimRecord {
  uint32_t vertex_count;
  uint32_t index_count;
  uint32_t tex_width;
  uint32_t tex_height;
  uint32_t material_index;
  uint32_t vertex_offset;
  uint32_t index_offset;
  uint32_t texture_offset;
  uint32_t texture_bytes;
  uint32_t reserved;
};
static_assert(sizeof(DgsmPrimRecord) == kDgsmPrimRecordSize, "DGSM prim record size");

struct DgsmPrimView {
  const uint8_t* vertices = nullptr;
  const uint32_t* indices = nullptr;
  const uint8_t* texture = nullptr;
  uint32_t vertex_count = 0;
  uint32_t index_count = 0;
  uint32_t tex_width = 0;
  uint32_t tex_height = 0;
  uint32_t material_index = 0;
  uint32_t vertex_offset = 0;
  uint32_t index_offset = 0;
  uint32_t texture_offset = 0;
};

struct DgsmView {
  const uint8_t* base = nullptr;
  size_t size = 0;
  uint32_t num_primitives = 0;
  DgsmPrimView prims[kDgsmMaxPrimitives]{};
};

inline uint32_t dgsm_u32(const uint8_t* p) {
  uint32_t v = 0;
  std::memcpy(&v, p, sizeof(v));
  return v;
}

inline bool dgsm_parse(const uint8_t* base, size_t size, DgsmView* out) {
  if (base == nullptr || out == nullptr || size < kDgsmFileHeaderSize) {
    return false;
  }
  std::memset(out, 0, sizeof(*out));
  if (std::memcmp(base, "DGSM", 4) != 0) {
    return false;
  }
  const uint32_t version = dgsm_u32(base + 4);
  const uint32_t nprims = dgsm_u32(base + 8);
  const uint32_t stride = dgsm_u32(base + 12);
  const uint32_t nbones = dgsm_u32(base + 16);
  const uint32_t header_size = dgsm_u32(base + 20);
  if (version != kDgsmVersion || stride != kDgsmVertexStride || nbones != kDgsmNumBones ||
      nprims == 0 || nprims > kDgsmMaxPrimitives ||
      header_size < kDgsmFileHeaderSize + nprims * kDgsmPrimRecordSize ||
      header_size > size) {
    return false;
  }
  out->base = base;
  out->size = size;
  out->num_primitives = nprims;
  for (uint32_t i = 0; i < nprims; ++i) {
    const uint8_t* rec = base + kDgsmFileHeaderSize + i * kDgsmPrimRecordSize;
    DgsmPrimView& p = out->prims[i];
    p.vertex_count = dgsm_u32(rec + 0);
    p.index_count = dgsm_u32(rec + 4);
    p.tex_width = dgsm_u32(rec + 8);
    p.tex_height = dgsm_u32(rec + 12);
    p.material_index = dgsm_u32(rec + 16);
    p.vertex_offset = dgsm_u32(rec + 20);
    p.index_offset = dgsm_u32(rec + 24);
    p.texture_offset = dgsm_u32(rec + 28);
    const uint32_t texture_bytes = dgsm_u32(rec + 32);
    if (p.vertex_count == 0 || p.index_count == 0 || (p.index_count % 3) != 0 ||
        p.tex_width == 0 || p.tex_height == 0 ||
        texture_bytes != p.tex_width * p.tex_height * 4u) {
      return false;
    }
    const uint64_t vertex_bytes = static_cast<uint64_t>(p.vertex_count) * kDgsmVertexStride;
    const uint64_t index_bytes = static_cast<uint64_t>(p.index_count) * 4u;
    if ((p.vertex_offset & 15u) != 0 || p.vertex_offset > size ||
        vertex_bytes > size - p.vertex_offset || p.index_offset > size ||
        index_bytes > size - p.index_offset || p.texture_offset > size ||
        texture_bytes > size - p.texture_offset) {
      return false;
    }
    // Explicit little-endian alias-safe read of indices is done with memcpy in
    // the host; PS4 GNM consumes the raw uint32 index memory directly.
    p.vertices = base + p.vertex_offset;
    p.indices = reinterpret_cast<const uint32_t*>(base + p.index_offset);
    p.texture = base + p.texture_offset;
    // Validate the last index (indices are little-endian on x86-64/Orbis).
    uint32_t max_index = 0;
    for (uint32_t k = 0; k < p.index_count; ++k) {
      uint32_t idx = 0;
      std::memcpy(&idx, base + p.index_offset + k * 4u, 4);
      if (idx >= p.vertex_count) {
        return false;
      }
      if (idx > max_index) max_index = idx;
    }
    (void)max_index;
  }
  return true;
}

}  // namespace skin
}  // namespace dg
