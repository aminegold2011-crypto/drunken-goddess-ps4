// Host-testable PS4 GNM 3D scene plan + emission layer (task p23).
//
// The CPU reference rasterizer (src/render/scene3d/software_renderer.cpp) and
// the real PS4 GNM sink (src/render/ps4/gnm_scene3d_ps4.cpp) consume the same
// ResolvedDraw / OverlayDraw list built from the recovered bar scene manifest
// and the converted x08/x09 assets. This header defines:
//
//   1. GNM-level pipeline state (blend / depth / cull / sampler / shader flag)
//      mapped 1:1 from the scene material blend modes, with no OpenGNM or
//      OpenOrbis dependency so it compiles and is unit-tested on the host.
//   2. A deterministic render plan (ordered draws, unique mesh/texture upload
//      descriptors, 160-byte constant blocks, overlay quads, memory/draw stats)
//      that mirrors the CPU renderer's pass order exactly.
//   3. GnmScene3DSink: the minimal command interface implemented by the real
//      OpenGNM device and by a recording fake in host tests.
//
// Geometry ABI: the 64-byte Gnm3DVertex from scene3d.h is uploaded as six
// interleaved vertex streams (POSITION f32x3 @0, NORMAL f32x3 @12,
// TEXCOORD_0 f32x2 @24, TANGENT f32x4 @32, COLOR_0 unorm8x4 @48,
// TEXCOORD_1 f32x2 @52). Shaders: src/render/ps4/shaders/dg_scene3d.*.glsl.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

#include "render/scene3d/scene3d.h"

namespace dg::render::scene3d {

// ---------------------------------------------------------------------------
// Constant block shared by dg_scene3d.vert.glsl (binding 0) and
// dg_scene3d.frag.glsl (binding 12). Matrices are stored column-major for
// GLSL; use pack_gnm3d_mat4() to convert the CPU row-major Mat4.
// ---------------------------------------------------------------------------
struct Gnm3DConstants {
  float mvp[16];    // view_projection * model, column-major
  float model[16];  // actor model matrix, column-major
  float tint[4];    // rgb, a (material tint, or 1,1,1,1 when has_tint=false)
  float params[4];  // x = alpha cutoff, y = masked flag (1.0 masked), z/w = 0
};
static_assert(sizeof(Gnm3DConstants) == 160, "GNM 3D constant block is 160 bytes");
static_assert(alignof(Gnm3DConstants) == 4, "GNM 3D constant block is float-aligned");

// Converts a CPU row-major Mat4 to the column-major float[16] GLSL expects
// (out[col*4 + row] = m[row][col]) so `mat4 * vec4` equals mat4_mul_vec4().
void pack_gnm3d_mat4(const Mat4& m, float out[16]);

// ---------------------------------------------------------------------------
// GNM-level pipeline state.
// ---------------------------------------------------------------------------
enum class Gnm3DFilterMode : std::uint8_t {
  Point = 0,     // GNM_FILTER_POINT
  Bilinear = 1,  // GNM_FILTER_BILINEAR
};

enum class Gnm3DWrapMode : std::uint8_t {
  ClampLastTexel = 0,  // GNM_TEX_CLAMP_CLAMP_LAST_TEXEL
  Repeat = 1,          // GNM_TEX_CLAMP_WRAP
};

enum class Gnm3DBlendFactor : std::uint8_t {
  Zero = 0,               // GNM_BLEND_ZERO
  One = 1,                // GNM_BLEND_ONE
  SrcAlpha = 2,           // GNM_BLEND_SRC_ALPHA
  OneMinusSrcAlpha = 3,   // GNM_BLEND_ONE_MINUS_SRC_ALPHA
};

enum class Gnm3DBlendFunc : std::uint8_t {
  Add = 0,  // GNM_COMB_DST_PLUS_SRC (dst + src)
};

struct Gnm3DBlendState {
  bool enabled = false;
  Gnm3DBlendFunc color_func = Gnm3DBlendFunc::Add;
  Gnm3DBlendFactor color_src = Gnm3DBlendFactor::One;
  Gnm3DBlendFactor color_dst = Gnm3DBlendFactor::Zero;
  bool separate_alpha = false;
  Gnm3DBlendFunc alpha_func = Gnm3DBlendFunc::Add;
  Gnm3DBlendFactor alpha_src = Gnm3DBlendFactor::One;
  Gnm3DBlendFactor alpha_dst = Gnm3DBlendFactor::Zero;

  friend constexpr bool operator==(const Gnm3DBlendState& a, const Gnm3DBlendState& b) {
    return a.enabled == b.enabled && a.color_func == b.color_func &&
           a.color_src == b.color_src && a.color_dst == b.color_dst &&
           a.separate_alpha == b.separate_alpha && a.alpha_func == b.alpha_func &&
           a.alpha_src == b.alpha_src && a.alpha_dst == b.alpha_dst;
  }
  friend constexpr bool operator!=(const Gnm3DBlendState& a, const Gnm3DBlendState& b) {
    return !(a == b);
  }
};

struct Gnm3DSamplerState {
  Gnm3DFilterMode min_filter = Gnm3DFilterMode::Bilinear;
  Gnm3DFilterMode mag_filter = Gnm3DFilterMode::Bilinear;
  Gnm3DWrapMode wrap_x = Gnm3DWrapMode::Repeat;
  Gnm3DWrapMode wrap_y = Gnm3DWrapMode::Repeat;

  friend constexpr bool operator==(const Gnm3DSamplerState& a,
                                   const Gnm3DSamplerState& b) {
    return a.min_filter == b.min_filter && a.mag_filter == b.mag_filter &&
           a.wrap_x == b.wrap_x && a.wrap_y == b.wrap_y;
  }
  friend constexpr bool operator!=(const Gnm3DSamplerState& a,
                                   const Gnm3DSamplerState& b) {
    return !(a == b);
  }
};

enum class Gnm3DDepthCompare : std::uint8_t {
  Never = 0,   // GNM_DEPTH_COMPARE_NEVER
  Less = 1,    // GNM_DEPTH_COMPARE_LESS (CPU: fragment kept when z < depth)
  Always = 2,  // GNM_DEPTH_COMPARE_ALWAYS
};

enum class Gnm3DCullMode : std::uint8_t {
  None = 0,   // GNM_CULL_NONE
  Back = 1,   // GNM_CULL_BACK
  Front = 2,  // GNM_CULL_FRONT
};

struct Gnm3DPipelineState {
  Gnm3DBlendState blend;
  bool depth_test = true;
  bool depth_write = true;
  Gnm3DDepthCompare depth_compare = Gnm3DDepthCompare::Less;
  Gnm3DCullMode cull = Gnm3DCullMode::None;
  bool frontface_ccw = true;  // GNM_FACE_CCW (glTF / OpenGL winding)
  bool masked_alpha_test = false;  // PS discards alpha < params.x
  Gnm3DSamplerState sampler;
};

// Maps material blend mode + two-sided/cull flags to GNM state:
//   Opaque:      blend off, depth test/write, compare Less.
//   Masked:      Opaque + masked_alpha_test (PS discard; depth written).
//   Translucent: blend src.a / 1-src.a on colour, 1 / 1-src.a on alpha
//                (separate alpha), depth test on, depth write OFF.
//   Additive:    blend src.a / one on colour and alpha, depth test on,
//                depth write OFF.
// cull_backface=false or two_sided=true selects Gnm3DCullMode::None.
Gnm3DPipelineState gnm3d_pipeline_for(BlendMode blend, bool two_sided,
                                      bool cull_backface, bool depth_test);

// Overlay pipeline: straight alpha blend, depth test/write off, no culling,
// bilinear clamp sampler (matches render_overlay in software_renderer.cpp).
Gnm3DPipelineState gnm3d_overlay_pipeline();

const char* gnm3d_blend_factor_name(Gnm3DBlendFactor f);
const char* gnm3d_cull_name(Gnm3DCullMode c);
const char* gnm3d_depth_compare_name(Gnm3DDepthCompare c);

// ---------------------------------------------------------------------------
// Plan resources and items.
// ---------------------------------------------------------------------------
inline constexpr std::uint32_t kGnm3DFallbackTextureId = 0;

struct Gnm3DMeshResource {
  std::uint32_t id = 0;  // 0-based, first-use order
  const Mesh* mesh = nullptr;
  std::uint32_t vertex_count = 0;
  std::uint32_t index_count = 0;
  std::uint32_t vertex_stride = 64;
  std::uint64_t vertex_bytes = 0;
  std::uint64_t index_bytes = 0;
  const Gnm3DVertex* vertices = nullptr;
  const std::uint32_t* indices = nullptr;
};

struct Gnm3DTextureResource {
  std::uint32_t id = 0;  // 0 is the 1x1 opaque white fallback
  const Texture* texture = nullptr;  // null for the fallback
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  std::uint64_t bytes = 0;
  bool fallback_white = false;
  bool overlay = false;
  std::string label;  // diagnostics only (mesh material / overlay id)
};

struct Gnm3DFrame {
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  float clear_rgba[4] = {0.0f, 0.0f, 0.0f, 1.0f};
  float depth_clear = 1.0f;
  Mat4 view{};
  Mat4 proj{};
  Mat4 view_proj{};
};

struct Gnm3DDrawItem {
  std::uint32_t mesh_id = 0;
  std::uint32_t texture_id = kGnm3DFallbackTextureId;
  std::uint32_t primitive_index = 0;
  std::uint32_t index_offset = 0;  // prim.first_index inside mesh index buffer
  std::uint32_t index_count = 0;
  std::uint32_t vertex_count = 0;
  Gnm3DPipelineState pipeline;
  Gnm3DConstants constants;
  bool second_pass = false;  // translucent/additive back-to-front pass
  BlendMode blend = BlendMode::Opaque;
  std::string actor_id;
  std::string material_name;
};

// Screen-space overlay quad in the canonical 2D NDC used by dg_2d.vert.glsl
// (x -1 left..+1 right, y -1 top..+1 bottom), 32-byte Gnm2DVertex layout.
struct Gnm3DOverlayVertex {
  float x = 0.0f;
  float y = 0.0f;
  float u = 0.0f;
  float v = 0.0f;
  float r = 1.0f;
  float g = 1.0f;
  float b = 1.0f;
  float a = 1.0f;
};
static_assert(sizeof(Gnm3DOverlayVertex) == 32, "overlay vertex matches Gnm2DVertex");

struct Gnm3DOverlayItem {
  std::uint32_t texture_id = kGnm3DFallbackTextureId;
  Gnm3DOverlayVertex vertices[6];
  bool alpha_blend = true;
  std::string id;
};

struct Gnm3DPlanStats {
  std::size_t draws = 0;
  std::size_t draws_opaque = 0;
  std::size_t draws_masked = 0;
  std::size_t draws_translucent = 0;
  std::size_t draws_additive = 0;
  std::size_t first_pass_draws = 0;
  std::size_t second_pass_draws = 0;
  std::size_t overlay_draws = 0;
  std::size_t instances_skipped = 0;
  std::size_t unique_meshes = 0;
  std::size_t unique_textures = 0;
  std::size_t fallback_texture_draws = 0;
  std::size_t draws_with_depth_write = 0;
  std::size_t draws_with_blend = 0;
  std::size_t draws_culled_back = 0;
  std::size_t draws_two_sided = 0;
  std::uint64_t triangles = 0;
  std::uint64_t vertices_referenced = 0;
  std::uint64_t index_bytes_drawn = 0;
  std::uint64_t mesh_vertex_bytes = 0;   // unique uploaded vertex buffers
  std::uint64_t mesh_index_bytes = 0;    // unique uploaded index buffers
  std::uint64_t texture_bytes = 0;       // unique non-fallback mesh/overlay textures
  std::uint64_t fallback_texture_bytes = 0;
  std::uint64_t logical_gpu_bytes = 0;   // mesh vertex+index+texture bytes
  std::uint64_t constants_bytes_per_draw = sizeof(Gnm3DConstants);
  std::uint64_t constants_bytes_total = 0;
  std::uint64_t descriptor_bytes_total = 0;
};

struct Gnm3DPlanOptions {
  std::uint32_t width = 1280;
  std::uint32_t height = 720;
  float clear_rgba[4] = {0.0f, 0.0f, 0.0f, 1.0f};
  float depth_clear = 1.0f;
  bool cull_backface = true;
  bool depth_test = true;
};

struct Gnm3DPlan {
  Gnm3DFrame frame;
  std::vector<Gnm3DMeshResource> meshes;
  std::vector<Gnm3DTextureResource> textures;
  std::vector<Gnm3DDrawItem> draws;      // GNM queue submission order
  std::vector<Gnm3DOverlayItem> overlays;
  Gnm3DPlanStats stats;
};

// Builds the deterministic GNM 3D plan from the shared scene draw list.
// Ordering matches software_render(): opaque+masked in input order first,
// then translucent+additive stable-sorted back-to-front by sort_depth, then
// valid alpha-blended overlays in input order. Mesh/texture ids are assigned
// by first use. The plan references caller-owned Mesh/Texture objects.
bool build_gnm_scene3d_plan(const std::vector<ResolvedDraw>& draws,
                            const std::vector<OverlayDraw>& overlays,
                            const Camera& camera, const Gnm3DPlanOptions& options,
                            Gnm3DPlan* out, std::string* error);

// ---------------------------------------------------------------------------
// Command sink executed by the real OpenGNM device or a host fake.
// ---------------------------------------------------------------------------
class GnmScene3DSink {
 public:
  virtual ~GnmScene3DSink() = default;
  // Resets the command buffer, clears colour + depth on the current target.
  virtual bool begin_frame(const Gnm3DFrame& frame, std::string* error) = 0;
  // Makes the mesh's vertex + index buffers resident (id-keyed cache).
  virtual bool ensure_mesh(const Gnm3DMeshResource& mesh, std::string* error) = 0;
  // Makes the texture resident; id 0 is the device-owned 1x1 white fallback.
  virtual bool ensure_texture(const Gnm3DTextureResource& texture,
                              std::string* error) = 0;
  // Sets pipeline/constants/descriptors and issues one indexed trilist draw.
  virtual bool draw_indexed(const Gnm3DDrawItem& draw, std::string* error) = 0;
  // Draws one alpha-blended screen-space quad through the dg_2d pipeline
  // with depth test/write disabled.
  virtual bool draw_overlay(const Gnm3DOverlayItem& overlay, std::string* error) = 0;
  // Submits the command buffer and flips the current scanout buffer.
  virtual bool end_frame(std::string* error) = 0;
};

// Emits one full frame: begin_frame -> ensure_mesh(es) -> ensure_texture(s)
// -> draw_indexed(s) -> draw_overlay(s) -> end_frame. Stops at the first
// failure and prefixes the sink error with the failing stage.
bool execute_gnm_scene3d_plan(GnmScene3DSink& sink, const Gnm3DPlan& plan,
                              std::string* error);

}  // namespace dg::render::scene3d
