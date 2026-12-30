// Host-testable 3D scene runtime shared by the CPU reference renderer and the
// PS4 GNM 3D backend (task p23, wave 5).
//
// Data sources (derived caches, never committed game bytes):
//   * converted GLB meshes + material JSONs from x08
//     (<assets-root>/models/static/*.glb, data/models/materials/*.json)
//   * x09 flipbook manifest + raw RGBA8 atlas pages
//   * analysis/rendering/scene_manifest.json (bar scene actors + camera)
//
// The vertex layout matches the PS4 GNM 3D vertex buffer ABI (64 bytes):
//   offset  0 POSITION     f32x3
//   offset 12 NORMAL       f32x3
//   offset 24 TEXCOORD_0   f32x2
//   offset 32 TANGENT      f32x4
//   offset 48 COLOR_0      unorm8x4  (from glTF _UE_COLOR_0)
//   offset 52 TEXCOORD_1   f32x2
//   offset 60 padding      u32
#pragma once

#include <cstddef>
#include <cstdint>
#include <map>
#include <string>
#include <utility>
#include <vector>

#include "render/scene3d/json_lite.h"

namespace dg::render::scene3d {

// ---------------------------------------------------------------------------
// Math (row-major 4x4, right-handed Y-up render space, units = meters)
// ---------------------------------------------------------------------------
struct Vec2 {
  float x = 0.0f;
  float y = 0.0f;
};
struct Vec3 {
  float x = 0.0f;
  float y = 0.0f;
  float z = 0.0f;
};
struct Vec4 {
  float x = 0.0f;
  float y = 0.0f;
  float z = 0.0f;
  float w = 1.0f;
};
struct Mat4 {
  float m[4][4];
};

Mat4 mat4_identity();
Mat4 mat4_mul(const Mat4& a, const Mat4& b);
Vec4 mat4_mul_vec4(const Mat4& m, const Vec4& v);
Mat4 mat4_translate(const Vec3& t);
Mat4 mat4_scale(const Vec3& s);
// UE FRotator (pitch, yaw, roll in degrees, left-handed Z-up) -> render
// rotation matrix (right-handed Y-up) via P = swap(Y,Z): R_render = P R_ue P.
Mat4 mat4_rotation_from_ue_euler(float pitch_deg, float yaw_deg, float roll_deg);
// Full UE actor placement (location cm, rotator deg, scale) -> render-space
// model matrix (meters): T(P*loc*0.01) * (P R_ue P) * S.
Mat4 mat4_from_ue_actor(const Vec3& location_cm, const Vec3& pitch_yaw_roll_deg,
                        const Vec3& scale);
// Converts a full UE world matrix (column-vector convention, row-major 4x4,
// centimetres) directly to render space: P * (M * 0.01) * P with P swapping
// Y/Z. Preferred for scene actors recovered through AttachParent chains.
Mat4 mat4_from_ue_matrix(const Mat4& ue_world_cm);

// ---------------------------------------------------------------------------
// Vertex / material / mesh
// ---------------------------------------------------------------------------
struct Gnm3DVertex {
  float pos[3];         // offset 0
  float normal[3];      // offset 12
  float uv0[2];         // offset 24
  float tangent[4];     // offset 32
  std::uint8_t color[4];  // offset 48 (unorm8x4)
  float uv1[2];         // offset 52
  std::uint32_t pad;    // offset 60
};
static_assert(sizeof(Gnm3DVertex) == 64, "GNM 3D vertex stride must be 64 bytes");
static_assert(offsetof(Gnm3DVertex, pos) == 0, "POSITION offset");
static_assert(offsetof(Gnm3DVertex, normal) == 12, "NORMAL offset");
static_assert(offsetof(Gnm3DVertex, uv0) == 24, "TEXCOORD_0 offset");
static_assert(offsetof(Gnm3DVertex, tangent) == 32, "TANGENT offset");
static_assert(offsetof(Gnm3DVertex, color) == 48, "COLOR_0 offset");
static_assert(offsetof(Gnm3DVertex, uv1) == 52, "TEXCOORD_1 offset");

enum class BlendMode : std::uint8_t {
  Opaque = 0,
  Masked = 1,
  Translucent = 2,
  Additive = 3,
};

const char* blend_mode_name(BlendMode mode);

struct MaterialDesc {
  std::string name;
  BlendMode blend = BlendMode::Opaque;
  bool two_sided = false;
  float alpha_cutoff = 0.3333f;
  Vec4 tint{1.0f, 1.0f, 1.0f, 1.0f};
  bool has_tint = false;
  int source_blend_code = 0;
};

struct MaterialLibrary {
  std::map<std::string, MaterialDesc> by_name;
  std::size_t loaded_json_files = 0;
  std::size_t failed_json_files = 0;

  // Loads <assets_root>/data/models/materials/index.json and every linked
  // normalized material JSON. Returns false only when the index itself is
  // missing/unparseable.
  bool load_runtime_root(const std::string& assets_root, std::string* error);
  const MaterialDesc* find(const std::string& name) const;
};

struct Texture {
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  std::vector<std::uint8_t> rgba;  // straight alpha RGBA8
  bool valid() const {
    return width > 0 && height > 0 &&
           rgba.size() == static_cast<std::size_t>(width) * height * 4;
  }
};

struct Primitive {
  std::uint32_t first_index = 0;
  std::uint32_t index_count = 0;
  std::uint32_t vertex_count = 0;
  int material_slot = -1;  // index into Mesh::materials
  Vec3 aabb_min;
  Vec3 aabb_max;
};

struct MeshMaterial {
  std::string name;  // GLB / UE material name
  MaterialDesc desc;
  int texture_index = -1;  // index into Mesh::textures, -1 = untextured
  int glb_material_index = -1;
};

struct Mesh {
  std::string name;
  std::string source_path;
  std::vector<Gnm3DVertex> vertices;
  std::vector<std::uint32_t> indices;  // mesh-local indices
  std::vector<Primitive> primitives;
  std::vector<MeshMaterial> materials;
  std::vector<Texture> textures;  // decoded embedded base-colour PNGs
  std::vector<std::string> image_names;
  std::string generator;
  int embedded_png_count = 0;
  std::size_t embedded_png_bytes = 0;
  std::size_t vertex_bytes() const { return vertices.size() * sizeof(Gnm3DVertex); }
  std::size_t index_bytes() const { return indices.size() * sizeof(std::uint32_t); }
};

// Decodes one self-contained binary glTF 2.0 (.glb) file. Embedded PNG base
// colour textures referenced by material.pbrMetallicRoughness.baseColorTexture
// are decoded into RGBA8. Unsupported features fail with an explicit error.
bool load_glb_file(const std::string& path, const MaterialLibrary& materials, Mesh* out,
                   std::string* error);

// ---------------------------------------------------------------------------
// Camera
// ---------------------------------------------------------------------------
struct Camera {
  std::string name;
  Vec3 ue_location_cm;
  Vec3 ue_rotation_pitch_yaw_roll;
  float hfov_deg = 90.0f;
  float near_cm = 5.0f;
  float far_cm = 20000.0f;
  Vec3 position;  // render space (m)
  Vec3 forward;   // render space unit
  Vec3 up;        // render space unit
  Mat4 view;      // row-major look-at
  Mat4 proj;      // row-major OpenGL-style perspective (z in -w..w)
  Mat4 view_proj();
  void build(float aspect);
};

// ---------------------------------------------------------------------------
// Scene manifest (analysis/rendering/scene_manifest.json)
// ---------------------------------------------------------------------------
struct SceneActor {
  std::string id;
  std::string source_map;
  std::string component;
  std::string mesh;  // StaticMesh asset name
  std::string glb_relpath;  // relative to assets root (runtime x08 path)
  bool has_static_mesh = false;
  Vec3 location_cm;
  Vec3 rotation_pitch_yaw_roll;
  Vec3 scale{1.0f, 1.0f, 1.0f};
  std::vector<std::string> material_overrides;
  Mat4 model;
};

struct SceneManifest {
  std::string schema;
  std::string generator;
  Camera camera;
  std::vector<std::string> source_maps;
  std::vector<SceneActor> actors;
};

bool load_scene_manifest(const std::string& path, SceneManifest* out, std::string* error);

// ---------------------------------------------------------------------------
// Flipbooks (x09 manifest + raw RGBA8 atlas pages)
// ---------------------------------------------------------------------------
struct FlipbookPage {
  int page = 0;
  std::string path;  // logical page path, e.g. textures/anim/<slug>/p0
  std::uint32_t width = 0;
  std::uint32_t height = 0;
};

struct FlipbookFrame {
  int slot = 0;
  int page = 0;
  std::uint32_t x = 0;
  std::uint32_t y = 0;
  std::uint32_t width = 0;
  std::uint32_t height = 0;
};

struct Flipbook {
  std::string id;
  std::string asset_path;
  std::string category;
  std::uint32_t canvas_width = 0;
  std::uint32_t canvas_height = 0;
  std::uint32_t content_x = 0;
  std::uint32_t content_y = 0;
  std::uint32_t content_width = 0;
  std::uint32_t content_height = 0;
  int fps_num = 0;
  int fps_den = 0;
  std::uint32_t frame_count = 0;
  bool loop = false;
  std::vector<FlipbookPage> pages;
  std::vector<FlipbookFrame> frames;   // unique frame slots (frames[].slot 0..n-1)
  std::vector<int> keyframes;          // playback frame -> unique frame slot
};

struct FlipbookLibrary {
  std::map<std::string, Flipbook> by_id;
  bool load_manifest(const std::string& path, std::string* error);
  const Flipbook* find(const std::string& id) const;
};

// Resolves a requested playback frame through the x09 keyframe table:
// frame indices wrap modulo frame_count when the flipbook loops and clamp to the
// last playback frame otherwise; negative requests map to frame 0. Returns the
// resolved playback frame and the index into fb.frames for the mapped slot.
bool resolve_flipbook_frame(const Flipbook& fb, int frame, int* playback_frame,
                            int* frame_index);

// Loads a raw RGBA8 page file (exact size width*height*4).
bool load_raw_rgba8(const std::string& path, std::uint32_t width, std::uint32_t height,
                    Texture* out, std::string* error);

struct AtlasCache {
  std::string payload_root;
  std::map<std::string, Texture> pages;
  const Texture* get(const Flipbook& flipbook, int page_index, std::string* error);
};

// ---------------------------------------------------------------------------
// Overlays (flipbook sprites and full-screen cut-in frames)
// ---------------------------------------------------------------------------
struct OverlayDraw {
  enum class Kind : std::uint8_t { Flipbook, CutInFrame };
  Kind kind = Kind::Flipbook;
  std::string id;      // flipbook id or cut-in movie name
  int frame = 0;       // flipbook playback frame (clamped to frame_count-1)
  // Normalized destination rect within the viewport (0..1, origin top-left).
  float dst_x = 0.0f;
  float dst_y = 0.0f;
  float dst_w = 1.0f;
  float dst_h = 1.0f;
  // Resolved source.
  const Texture* texture = nullptr;
  float u0 = 0.0f;
  float v0 = 0.0f;
  float u1 = 1.0f;
  float v1 = 1.0f;
  bool alpha_blend = true;
};

// Resolves one flipbook frame into an overlay: fetches/decodes the raw RGBA8
// atlas page (cached) and computes the destination rect using the x09 canvas
// contain mapping (uniform scale + centring of the 1920x1080 canvas).
bool make_flipbook_overlay(const Flipbook& fb, int frame, std::uint32_t viewport_w,
                           std::uint32_t viewport_h, AtlasCache* cache, OverlayDraw* out,
                           std::string* error);

// Builds the default overlay list for the recovered bar scene:
//   * when add_fam is true, the two Fam standby layers bound to
//     PF_FAM_STANDBY_A_TYPEC_02 (back first, then front) at playback frame
//     fam_frame;
//   * then every explicit (flipbook id, frame) binding in order.
// Clears *out first; returns false on the first missing flipbook/atlas error.
bool build_scene_overlays(const FlipbookLibrary& flipbooks, bool add_fam, int fam_frame,
                          const std::vector<std::pair<std::string, int>>& explicit_overlays,
                          std::uint32_t viewport_w, std::uint32_t viewport_h,
                          AtlasCache* cache, std::vector<OverlayDraw>* out,
                          std::string* error);

// ---------------------------------------------------------------------------
// Rendering
// ---------------------------------------------------------------------------
struct ProbeHit {
  float z_ndc01 = 0.0f;
  BlendMode blend = BlendMode::Opaque;
  std::string actor_id;
  int primitive = -1;
  std::string material;
  bool drew_primary = false;
};

struct RenderOptions {
  std::uint32_t width = 1280;
  std::uint32_t height = 720;
  float clear_rgba[4] = {0.0f, 0.0f, 0.0f, 1.0f};
  bool cull_backface = true;
  bool depth_test = true;
  float depth_bias_scale = 1.0f;
  // Optional debug probe pixel: every fragment that passes depth/mask writes
  // a ProbeHit into RenderStats::probe_hits (in submission order).
  int probe_x = -1;
  int probe_y = -1;
};

struct RenderStats {
  std::uint64_t draw_calls = 0;
  std::uint64_t instances_skipped = 0;
  std::uint64_t triangles_submitted = 0;
  std::uint64_t triangles_culled = 0;
  std::uint64_t triangles_clipped = 0;
  std::uint64_t triangles_rasterized = 0;
  std::uint64_t pixels_shaded = 0;
  std::uint64_t pixels_discarded_masked = 0;
  std::uint64_t overlay_draws = 0;
  std::uint64_t overlay_pixels = 0;
  std::vector<ProbeHit> probe_hits;
  double scene_build_ms = 0.0;
  double render_ms = 0.0;
};

// One resolved draw submitted to either the CPU rasterizer or the GNM
// backend. Vertex/index data live in the referenced Mesh.
struct ResolvedDraw {
  const Mesh* mesh = nullptr;
  std::uint32_t primitive_index = 0;
  int material_slot = -1;
  BlendMode blend = BlendMode::Opaque;
  MaterialDesc material;            // resolved descriptor (GLB + overrides)
  Mat4 model;
  const Texture* texture = nullptr;  // base-colour texture (CPU side)
  std::string actor_id;
  Vec3 world_center;  // model-space AABB centre transformed to render space
  float sort_depth = 0.0f;
};

// Deterministic CPU reference rasterizer implementing the same draw list,
// material blend modes and overlays as the PS4 GNM 3D path.
bool software_render(const std::vector<ResolvedDraw>& draws,
                     const std::vector<OverlayDraw>& overlays, const Camera& camera,
                     const RenderOptions& options, std::uint8_t* rgba_out,
                     RenderStats* stats, std::string* error);

// Writes an RGBA8 buffer to a PNG file (stb_image_write, zlib compressed).
bool write_png_file(const std::string& path, std::uint32_t width, std::uint32_t height,
                    const std::uint8_t* rgba, std::string* error);
// Loads any stb_image-supported image (PNG/JPEG/WebP/...) as straight RGBA8.
bool load_image_file(const std::string& path, Texture* out, std::string* error);
bool write_text_file(const std::string& path, const std::string& text, std::string* error);

}  // namespace dg::render::scene3d
