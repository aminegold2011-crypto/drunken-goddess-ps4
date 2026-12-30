// Host-compilable device boundary for the PS4 GNM RenderBackend (task s06).
//
// The backend translation unit (ps4_gnm_backend.cpp) owns all RenderBackend
// validation, handle mapping, statistics and CPU-side data preparation. It
// talks to a Ps4GnmDevice implementation, which is either:
//   * the real PS4 device (ps4_gnm_device_ps4.cpp, OpenGNM + OpenOrbis), or
//   * a fake recording device in host unit tests (tests/render).
//
// This header deliberately does not include OpenGNM/OpenOrbis headers so the
// shared logic compiles and is unit-tested on every host.
//
// Coordinate contract: pixels have origin top-left, +x right, +y down, pixel
// centers at (x + 0.5, y + 0.5). Vertices are transformed on the CPU to the
// canonical Vulkan-style NDC used by the PS4 device: x in [-1, 1] left->right,
// y in [-1, 1] top->bottom (y = -1 is the first scanline with the device's
// positive viewport scale.y). UVs are passed through unchanged, (0,0) = top-left.
#pragma once

#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "render/ps4/ps4_gnm_texture.h"
#include "render/renderer.h"

namespace dg::render {

// Default runtime directory for the PSBC .sb shader binaries on PS4.
inline constexpr const char* kDefaultPs4ShaderDir = "/app0/assets/shaders";

// Fallback 1x1 opaque white texture bound by the device for untextured draws
// (its handle is 0; real textures use handles >= 1).
inline constexpr std::uint64_t kGnmFallbackTextureHandle = 0;

// ---------------------------------------------------------------------------
// Pure pipeline-state mapping (host-testable; mirrored 1:1 onto GNM enums by
// ps4_gnm_device_ps4.cpp).
// ---------------------------------------------------------------------------

enum class GnmFilterMode : std::uint8_t {
  Point = 0,     // GNM_FILTER_POINT
  Bilinear = 1,  // GNM_FILTER_BILINEAR
};

enum class GnmWrapMode : std::uint8_t {
  ClampLastTexel = 0,  // GNM_TEX_CLAMP_CLAMP_LAST_TEXEL
  Repeat = 1,          // GNM_TEX_CLAMP_WRAP
};

enum class GnmBlendFactorMode : std::uint8_t {
  Zero = 0,               // GNM_BLEND_ZERO
  One = 1,                // GNM_BLEND_ONE
  SrcAlpha = 2,           // GNM_BLEND_SRC_ALPHA
  OneMinusSrcAlpha = 3,   // GNM_BLEND_ONE_MINUS_SRC_ALPHA
};

enum class GnmBlendCombine : std::uint8_t {
  Add = 0,  // GNM_COMB_DST_PLUS_SRC (dst + src)
};

struct GnmSamplerState {
  GnmFilterMode xy_min_filter = GnmFilterMode::Point;
  GnmFilterMode xy_mag_filter = GnmFilterMode::Point;
  GnmWrapMode wrap_x = GnmWrapMode::ClampLastTexel;
  GnmWrapMode wrap_y = GnmWrapMode::ClampLastTexel;

  friend constexpr bool operator==(const GnmSamplerState& a, const GnmSamplerState& b) {
    return a.xy_min_filter == b.xy_min_filter && a.xy_mag_filter == b.xy_mag_filter &&
           a.wrap_x == b.wrap_x && a.wrap_y == b.wrap_y;
  }
  friend constexpr bool operator!=(const GnmSamplerState& a, const GnmSamplerState& b) {
    return !(a == b);
  }
};

// Explicit blend factors so the mapping is testable on the host and the device
// translates each field one-to-one into GnmBlendControl fields.
struct GnmBlendState {
  bool enabled = false;
  GnmBlendCombine color_func = GnmBlendCombine::Add;
  GnmBlendFactorMode color_src = GnmBlendFactorMode::One;
  GnmBlendFactorMode color_dst = GnmBlendFactorMode::Zero;
  bool separate_alpha = false;
  GnmBlendCombine alpha_func = GnmBlendCombine::Add;
  GnmBlendFactorMode alpha_src = GnmBlendFactorMode::One;
  GnmBlendFactorMode alpha_dst = GnmBlendFactorMode::Zero;

  friend constexpr bool operator==(const GnmBlendState& a, const GnmBlendState& b) {
    return a.enabled == b.enabled && a.color_func == b.color_func &&
           a.color_src == b.color_src && a.color_dst == b.color_dst &&
           a.separate_alpha == b.separate_alpha && a.alpha_func == b.alpha_func &&
           a.alpha_src == b.alpha_src && a.alpha_dst == b.alpha_dst;
  }
  friend constexpr bool operator!=(const GnmBlendState& a, const GnmBlendState& b) {
    return !(a == b);
  }
};

struct GnmPipelineState {
  GnmBlendState blend;
  GnmSamplerState sampler;

  friend constexpr bool operator==(const GnmPipelineState& a, const GnmPipelineState& b) {
    return a.blend == b.blend && a.sampler == b.sampler;
  }
  friend constexpr bool operator!=(const GnmPipelineState& a, const GnmPipelineState& b) {
    return !(a == b);
  }
};

// Maps the validated pipeline descriptor to GNM-level blend/sampler state.
//   BlendMode::None  -> blending disabled, Replace semantics.
//   BlendMode::Alpha -> colour: src.rgb*src.a + dst.rgb*(1-src.a) (factors
//                       SRC_ALPHA / ONE_MINUS_SRC_ALPHA, dst+src combine),
//                       alpha: 1*src.a + dst.a*(1-src.a) (separate alpha ONE /
//                       ONE_MINUS_SRC_ALPHA) to match the software reference.
//   FilterMode       -> POINT / BILINEAR for both min and mag filters.
//   WrapMode         -> CLAMP_LAST_TEXEL / WRAP on U and V.
GnmBlendState map_gnm_blend_state(BlendMode mode);
GnmSamplerState map_gnm_sampler_state(FilterMode filter, WrapMode wrap);
GnmPipelineState map_gnm_pipeline_state(const PipelineDesc& desc);

// ---------------------------------------------------------------------------
// Pure vertex packing (32-byte GNM 2D vertex: float2 NDC pos, float2 uv,
// float4 rgba -> GNM_FMT_R32G32_FLOAT / R32G32_FLOAT / R32G32B32A32_FLOAT at
// offsets 0/8/16 with stride 32; identical layout to freegnm pass_ui's
// FontVertex).
// ---------------------------------------------------------------------------

struct Gnm2DVertex {
  float x = 0.0f;  // NDC x: -1 left, +1 right
  float y = 0.0f;  // NDC y: -1 top, +1 bottom
  float u = 0.0f;
  float v = 0.0f;
  float r = 1.0f;
  float g = 1.0f;
  float b = 1.0f;
  float a = 1.0f;
};
static_assert(sizeof(Gnm2DVertex) == 32, "GNM 2D vertex must be 32 bytes");

// Pixel -> canonical NDC. Returns false for zero width/height.
bool pixel_to_ndc(float pixel_x, float pixel_y, std::uint32_t width, std::uint32_t height,
                  float* out_x, float* out_y);

// Packs one API vertex using the given framebuffer size. If width or height is
// zero the NDC position falls back to (0, 0); callers validate dimensions.
Gnm2DVertex pack_gnm_2d_vertex(const Vertex& v, std::uint32_t width, std::uint32_t height);

// Packs `count` vertices. `out` must have room for `count` entries. If width or
// height is zero, positions are packed as (0, 0) but attributes are preserved.
void pack_gnm_2d_vertices(const Vertex* vertices, std::size_t count, std::uint32_t width,
                          std::uint32_t height, Gnm2DVertex* out);

// ---------------------------------------------------------------------------
// Pure texture upload helpers.
// ---------------------------------------------------------------------------

// width * height * bytes_per_pixel(format), as 64-bit (callers range-check dims).
std::uint64_t gnm_required_texture_bytes(std::uint32_t width, std::uint32_t height,
                                         TextureFormat format);

// Expands `texel_count` RGB8 texels to RGBA8 with opaque alpha (255).
void expand_rgb8_to_rgba8(const std::uint8_t* rgb, std::size_t texel_count, std::uint8_t* rgba);

// Produces the RGBA8 upload buffer the GNM device consumes: copies RGBA8 data
// directly or expands RGB8. `source` must provide
// gnm_required_texture_bytes(width, height, format) bytes. When `source` is
// null the destination is filled with zeroes (transparent black RGBA8).
// `out` is resized to width*height*4.
void build_gnm_rgba8_upload(std::uint32_t width, std::uint32_t height, TextureFormat format,
                            const void* source, std::vector<std::uint8_t>* out);

// ---------------------------------------------------------------------------
// Triple-buffered flip queue bookkeeping (task s10).
//
// Host-testable state machine shared with ps4_gnm_device_ps4.cpp. The GNM
// device owns `buffer_count` render targets (3 on PS4) and submits each frame
// with sceGnmSubmitAndFlipCommandBuffers. A flip submitted for buffer B may
// still be pending scanout when the CPU reaches B again `buffer_count` frames
// later, so the device waits for a flip completion only when pending flips
// exceed `max_pending_flips` (2 for 3 buffers), i.e. when the buffer about to
// be reused could still be in flight. Until then flips stay asynchronous and
// rendering runs at movie/display fps without blocking on every vsync.
// ---------------------------------------------------------------------------
struct GnmFlipQueueState {
  std::uint32_t buffer_count = 3;
  std::uint32_t max_pending_flips = 2;
  std::uint64_t submitted = 0;  // flips submitted (used as flipArg)
  std::uint64_t completed = 0;  // flip events consumed/completed
  std::uint32_t current_buffer = 0;  // render target for the next frame

  std::uint32_t pending_flips() const noexcept {
    return static_cast<std::uint32_t>(submitted - completed);
  }

  // True once `submitted - completed > max_pending_flips`: the next frame
  // could target a buffer whose previous flip has not retired yet.
  bool needs_flip_wait() const noexcept {
    return pending_flips() > max_pending_flips;
  }

  // Call after a successful submit; advances to the next render target.
  void record_submit() noexcept {
    ++submitted;
    if (buffer_count > 0) {
      current_buffer = (current_buffer + 1u) % buffer_count;
    }
  }

  // Call once per completed flip event (never beyond `submitted`).
  void record_flip_completed(std::uint32_t count = 1) noexcept {
    completed += count;
    if (completed > submitted) {
      completed = submitted;
    }
  }

  void reset() noexcept {
    submitted = 0;
    completed = 0;
    current_buffer = 0;
  }
};

// ---------------------------------------------------------------------------
// Device boundary.
// ---------------------------------------------------------------------------

struct GnmDeviceConfig {
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  std::uint32_t msaa_samples = 1;
  bool vsync = false;
  std::string title;
  std::string shader_dir;  // directory containing clear.frag.sb, dg_2d.*.sb
  // Maximum number of submitted flips allowed outstanding before the device
  // waits for one scanout completion before reusing a render target. Must be
  // in 1..(kGnmMaxPresentationBuffers - 1); 2 pairs with 3 tiled targets.
  std::uint32_t max_pending_flips = 2;
};

inline constexpr std::uint32_t kGnmMaxPresentationBuffers = 3;

struct GnmTextureUpload {
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  // Legacy tightly packed top-row-first RGBA8 (mip 0 only), width*height*4
  // bytes. Still filled by the public RenderBackend RGBA8/RGB8 path; only
  // valid for the duration of the createTexture/updateTexture call.
  const std::uint8_t* rgba8 = nullptr;
  std::size_t size = 0;
  // Extended x01/GNM upload description covering all 8 GnmTextureFormat
  // values. `pixels` points at the tightly packed mip chain (mip 0 followed by
  // mip 1..mip_count-1, exactly plan.tight_size bytes; only valid for the
  // duration of the call). When `pixels` is null, a 1-mip Rgba8 upload may
  // instead provide the legacy `rgba8`/`size` fields.
  ps4::GnmTextureFormat format = ps4::GnmTextureFormat::Rgba8;
  bool srgb = false;
  std::uint32_t mip_count = 1;
  const std::uint8_t* pixels = nullptr;
  std::size_t pixels_size = 0;
};

// Validates a GnmTextureUpload (format/sRGB/dimensions/mip count and tight
// payload size) and builds its GnmTexturePlan. On success `out_pixels` and
// `out_pixels_size` receive the resolved tight mip-chain pointer and length
// (equal to plan.tight_size). Shared by the backend and the PS4 device.
bool validate_gnm_texture_upload(const GnmTextureUpload& upload,
                                 ps4::GnmTexturePlan* out_plan,
                                 const std::uint8_t** out_pixels = nullptr,
                                 std::size_t* out_pixels_size = nullptr,
                                 std::string* error = nullptr);

struct GnmDrawBatch {
  // Tightly packed Gnm2DVertex array; only valid for the duration of draw()
  // (the device must copy it into GPU-visible memory before returning).
  const Gnm2DVertex* vertices = nullptr;
  std::size_t vertex_count = 0;
  GnmPipelineState state{};
  // Device texture handle from createTexture; kGnmFallbackTextureHandle (0)
  // selects the device-owned 1x1 opaque white texture (untextured draw).
  std::uint64_t texture_handle = kGnmFallbackTextureHandle;
};

// Abstract GNM device. All methods are called on the render thread.
class Ps4GnmDevice {
 public:
  virtual ~Ps4GnmDevice() = default;

  virtual bool initialize(const GnmDeviceConfig& config, std::string* error) = 0;
  virtual void shutdown() = 0;
  virtual bool isInitialized() const = 0;

  // Recreates the display-sized render targets and VideoOut buffers. Only
  // called between frames. Existing textures stay valid.
  virtual bool resize(std::uint32_t width, std::uint32_t height, std::string* error) = 0;

  // Creates/updates a 2D texture in GPU-visible memory. Every upload format
  // (rgba8, bgra8, r8, bc1, bc3, bc4, bc5, bc7) is planned by
  // ps4_gnm_texture and uploaded micro-tiled (GNM_TM_THIN_1D_THIN). On success
  // createTexture writes a non-zero device handle (>= 1).
  virtual bool createTexture(const GnmTextureUpload& upload, std::uint64_t* out_handle,
                             std::string* error) = 0;
  virtual bool updateTexture(std::uint64_t handle, const GnmTextureUpload& upload,
                             std::string* error) = 0;
  virtual void destroyTexture(std::uint64_t handle) = 0;

  // beginFrame resets the command buffer, emits default hardware state and the
  // clear recipe for `clear_color` into the current render target.
  virtual bool beginFrame(Color clear_color, std::string* error) = 0;
  // draw copies vertices to GPU-visible memory and emits the textured/coloured
  // triangle draw with the given blend/sampler state.
  virtual bool draw(const GnmDrawBatch& batch, std::string* error) = 0;
  // endFrame submits the command buffer, flips the current buffer and
  // completes the GPU submit. It always consumes the frame. With three tiled
  // render targets the PS4 device keeps up to max_pending_flips (2) flips in
  // flight and only waits for a scanout completion (bounded timeout) when the
  // next buffer could still be in use, so presentation is asynchronous at
  // movie fps instead of blocking on every flip.
  virtual bool endFrame(std::string* error) = 0;

  // Optional readback hook (tiled render targets need sceGpa detiling; the
  // M2 device returns false with an actionable error).
  virtual bool captureFrame(std::vector<std::uint8_t>& rgba_out, std::string* error) const = 0;
};

}  // namespace dg::render
