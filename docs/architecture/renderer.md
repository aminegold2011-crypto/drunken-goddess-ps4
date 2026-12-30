# Renderer API, host backends and PS4 backend

Status: host implementation complete and verified on GCC 14.2 and Clang 20.1
(Windows). Since task `s06`, `BackendKind::Ps4Gcm` is backed by the real
OpenGNM/OpenOrbis GNM implementation (`Ps4GnmBackend` + `Ps4GnmDevice`); its
shared logic is host-tested with a fake device, and PS4-target compilation +
ELF linking were verified with clang 20.1.8 and OpenOrbis v0.5.4. It has not
been executed on PS4 hardware yet (PSBC `.sb` generation also pending). The
Vulkan backend (`BackendKind::Ps4Vulkan`) remains a hook stub returning
`nullptr`.

## 1. Scope and design goals

`src/render/` provides the clean-room rendering interface for the PS4 port and
two host-testable backends:

- **`renderer.h`** - backend-neutral 2D rendering API: textures, pipelines,
  draw triangle/quads/rects, frame lifecycle, resize, framebuffer capture,
  PPM/PNG screenshots and statistics.
- **`null` backend** - headless device that validates API usage, tracks
  draw calls / geometry / resources / frame counts and supports resize.
- **`software` backend** - deterministic CPU rasterizer writing an RGBA8
  framebuffer, used by host tests and offline frame verification.
- **PS4 hooks** - `RenderBackend` is the single extension point; host builds
  link stubs for `createPs4GcmBackend()` / `createPs4VulkanBackend()` that
  return `nullptr` and produce an actionable error from `Renderer::initialize`.

The API is intentionally 2D-first (painter's order, no depth buffer, no 3D
shader language). It covers textured/colored quads and triangles needed by UI,
sprites, video frame blits and lightweight 2D scenes; 3D geometry can be added
later without changing the handle/lifecycle model.

## 2. Files

| Path | Purpose |
| --- | --- |
| `src/render/renderer.h` | Public API types + `Renderer` facade |
| `src/render/backend.h` | `RenderBackend` contract + factories + PS4 hook declarations |
| `src/render/renderer.cpp` | Facade forwarding, validation, backend dispatch |
| `src/render/null_backend.cpp` | Null tracking backend |
| `src/render/software_backend.cpp` | CPU rasterizer backend |
| `src/render/image_io.h/.cpp` | PPM P6 and minimal RGBA8 PNG encoders |
| `src/render/ps4/ps4_gcm_hooks.h/.cpp` | PS4 GNM/GCM hook contract + host stub (host builds only) |
| `src/render/ps4/ps4_vulkan_hooks.h/.cpp` | PS4 Vulkan hook contract + host stub |
| `src/render/ps4/ps4_gnm_device.h` | Host-compilable `Ps4GnmDevice` boundary, upload/draw structs, pure mapping/packing helpers |
| `src/render/ps4/ps4_gnm_backend.h/.cpp` | `Ps4GnmBackend : RenderBackend` (full contract, handles, stats, NDC transform, upload prep); defines PS4 `createPs4GcmBackend()` under `DG_PS4_GNM` |
| `src/render/ps4/ps4_gnm_device_ps4.h/.cpp` | Real OpenGNM/OpenOrbis GNM device (`DG_PS4_GNM=1`), nullptr stub on host |
| `src/render/ps4/gnm_videoout_ps4.cpp` | VideoOut open/tiled buffers/flip-event shim (PS4 build only) |
| `src/render/ps4/ps4_firstlight_main.cpp` | `dg_ps4_firstlight` clear + triangle frame driver (PS4 build only) |
| `src/render/ps4/shaders/dg_2d.{vert,frag}.glsl` | GNM 2D shader pair (NDC position/UV/colour -> sampled texture * vertex colour) |
| `src/render/CMakeLists.txt` | `dg_render` static library target, host/PS4 source selection |
| `tests/render/test_renderer.cpp` | Host unit/integration tests + golden frame tests |
| `tests/render/test_ps4_gnm_backend.cpp` | Fake-device host tests for the PS4 GNM backend (408 checks) |
| `tests/render/golden/*.ppm` | Golden reference frames (synthetic P6 screenshots) |
| `scripts/build_render_host.ps1/.sh` | Configure + build + CTest helpers |

## 3. Public API (`src/render/renderer.h`)

### Coordinates and conventions

- Pixel coordinates: origin at the top-left, `+x` right, `+y` down.
- Pixel centers are at `(x + 0.5, y + 0.5)`.
- Texture coordinates are normalized `[0,1]`, `(0,0)` = top-left texel.
- Colors are 8-bit **straight (non-premultiplied) RGBA**; vertex colors are
  normalized floats and multiply texel values.
- `TextureId` / `PipelineId` are monotonic `uint32_t` handles starting at 1.
  `0` (`kInvalidTexture` / `kInvalidPipeline`) means "none": drawing with
  `kInvalidTexture` is valid and means untextured (vertex color only).
- Handles are backend-owned; destroyed handles are never reused, so stale
  handles fail validation instead of silently addressing a new resource.

### Types

- `Color`: `r,g,b,a` bytes, `Color::black()/white()/transparent()`,
  `from_normalized(r,g,b,a)`.
- `Vertex`: `x,y`, `u,v`, `r,g,b,a`; helpers `make_vertex(x,y,color)` and
  `make_textured_vertex(x,y,u,v,tint)`.
- `Rect {x,y,width,height}`, `UvRect {u0,v0,u1,v1}` with `UvRect::full()`.
- `TextureFormat`: `RGBA8` (4 bpp) and `RGB8` (3 bpp, expanded to opaque RGBA8
  on upload). Max dimension `kMaxTextureDimension = 16384`.
- `TextureDesc`: `width,height,format,pixels,pixels_size`. If `pixels` is null
  the texture is zero-filled (transparent black). `pixels_size` must cover
  `width*height*bytes_per_pixel(format)`.
- `PipelineDesc`: `topology` (`TriangleList` only), `blend` (`None`, `Alpha`),
  `filter` (`Nearest`, `Linear`), `wrap` (`Clamp`, `Repeat`).
- `RendererConfig`: `backend` (`Null`, `Software`, `Ps4Gcm`, `Ps4Vulkan`),
  `width,height` (`1..16384`), `msaa_samples` (`1..8`, ignored by host
  backends, PS4 hook may map to render-target MSAA), `vsync`, `title`.
- `BackendCapabilities`: `supports_capture`, `supports_textures`,
  `supports_resize`, `max_texture_dimension`.
- `RenderStats`: cumulative counters since `initialize()`:
  `frame_index` (completed frames), `frames_begun`, `draw_calls`, `triangles`,
  `vertices`, `fragments` (software shaded fragments; 0 elsewhere),
  `texture_creates/destroys`, `pipeline_creates/destroys`, `resizes`,
  `rejected_commands`, `live_textures`, `live_pipelines`, current `width/height`,
  `in_frame`, `last_clear_color`.
- `ImageFormat`: `Auto` (from `.ppm`/`.png` extension, case-insensitive), `Ppm`, `Png`.

### `Renderer` facade

```cpp
bool initialize(const RendererConfig&, std::string* error = nullptr);
void shutdown();
bool isInitialized() const;

BackendKind backendKind() const;
const char* backendName() const;
BackendCapabilities capabilities() const;
std::uint32_t width() const;
std::uint32_t height() const;

bool resize(std::uint32_t width, std::uint32_t height, std::string* error = nullptr);

bool beginFrame(Color clear_color = Color::black(), std::string* error = nullptr);
bool endFrame(std::string* error = nullptr);
bool inFrame() const;

TextureId createTexture(const TextureDesc&, std::string* error = nullptr);
bool updateTexture(TextureId, const void* pixels, std::size_t bytes, std::string* error = nullptr);
bool destroyTexture(TextureId, std::string* error = nullptr);

PipelineId createPipeline(const PipelineDesc&, std::string* error = nullptr);
bool destroyPipeline(PipelineId, std::string* error = nullptr);

bool drawTriangles(PipelineId, TextureId, const Vertex*, std::size_t count, std::string* error = nullptr);
bool drawTriangle(PipelineId, TextureId, const Vertex& a, const Vertex& b, const Vertex& c, std::string* error = nullptr);
bool drawQuad(PipelineId, TextureId, const Vertex& tl, const Vertex& tr, const Vertex& br, const Vertex& bl, std::string* error = nullptr);
bool drawRect(PipelineId, TextureId, const Rect& dst, Color tint = Color::white(),
              const UvRect& uv = UvRect::full(), std::string* error = nullptr);

bool captureFrame(std::vector<std::uint8_t>& rgba_out, std::string* error = nullptr) const;
bool saveScreenshot(const std::string& path, ImageFormat format = ImageFormat::Auto,
                    std::string* error = nullptr) const;
RenderStats stats() const;
```

Validation failures never throw: they return `false` (or `kInvalid*`) and fill
`error` when provided. `drawQuad` submits 2 triangles / 6 vertices as **one**
draw call. `drawRect` rejects non-positive width/height. `drawTriangle(s)`,
`drawQuad`, `drawRect` are only valid between `beginFrame` and `endFrame`.
`resize` is only valid between frames and zero-fills the new framebuffer.
`beginFrame` clears to `clear_color`; `endFrame` completes the frame and
increments `frame_index`. Backend-rejected calls increment `rejected_commands`.

## 4. Frame lifecycle

```text
Renderer::initialize(config)   -> creates backend, allocates target
Renderer::createPipeline(...)  -> PipelineId
Renderer::createTexture(...)   -> TextureId
loop:
  beginFrame(clear_color)      -> clears target, in_frame = true
    drawTriangles / drawTriangle / drawQuad / drawRect
    updateTexture / create/destroy resources (allowed while in frame)
  endFrame()                   -> in_frame = false, frame_index += 1
  captureFrame / saveScreenshot (software backend)
  resize(w,h) between frames   -> reallocates target, counters.resizes += 1
Renderer::shutdown()           -> releases all backend resources
```

## 5. Null backend

- Validates initialization, dimensions, texture sizes/formats/upload sizes,
  pipeline enums, handle validity, frame nesting and draw argument rules.
- Tracks all statistics exactly (draw calls, triangles, vertices, resource
  lifecycles, resizes, rejected commands, last clear color) with zero pixel
  allocation.
- `capabilities().supports_capture == false`; `captureFrame` and
  `saveScreenshot` return `false` with `"null backend does not store pixels..."`.
- Useful for engine tests, modal headless CI and draw-call regression checks.

## 6. Software backend

Deterministic, dependency-free CPU rasterizer into a top-left-origin RGBA8
`std::vector<uint8_t>` framebuffer.

### Rasterization rules

- Each triangle edge function is evaluated in `double` precision at pixel
  centers `(x+0.5, y+0.5)`:
  `E(a,b,p) = (b.x-a.x)*(p.y-a.y) - (b.y-a.y)*(p.x-a.x)`.
- Degenerate / non-finite triangles are submitted (counted in geometry stats)
  but shade zero fragments. Negative-area triangles are normalized by swapping
  two vertices, so both windings render identically (no back-face culling).
- **Top-left fill rule**: in y-down screen coordinates with positive area,
  inclusive edges are those with `dy < 0` (pointing up) or
  `dy == 0 && dx > 0` (horizontal pointing right). Every shared edge between
  two triangles belongs to exactly one of them, so there are no cracks and no
  double blending along quad diagonals.
- Barycentric weights are `w/area` (division, not multiplication by reciprocal,
  to keep exact half-integer weights exact). Color/UV values are interpolated
  without perspective correction (2D orthographic rendering).
- Colors are clamped to `[0,1]` and quantized with
  `floor(clamp(v)*255 + 0.5)` (NaN maps to 0). Texture texels are normalized
  `byte/255`.

### Blending

- `BlendMode::None`: destination texel is overwritten, including alpha.
- `BlendMode::Alpha`: straight alpha, separate alpha blend:
  - `out.rgb = src.rgb * src.a + dst.rgb * (1 - src.a)`
  - `out.a   = src.a + dst.a * (1 - src.a)`
  where `src.a = src_byte_a / 255` in `double`; each output channel is rounded
  with `floor(v + 0.5)` to `0..255`.

### Textures and sampling

- Stored internally as expanded RGBA8 (`RGB8` uploads get alpha 255).
- `Nearest`: texel `floor(u*width)` clamped to `[0,w-1]` (`Clamp`) or wrapped
  modulo width after `u - floor(u)` (`Repeat`).
- `Linear`: bilinear filtering with texel centers at `i+0.5`; for `Repeat`,
  coordinates are wrapped into `[0,1)` first so taps across the seam blend
  with the opposite edge; for `Clamp`, sample indices clamp to edge texels.
- Untextured draws (`texture == kInvalidTexture`) use vertex color only.
- Textured draws multiply interpolated vertex color and sampled texel
  (including alpha) before quantization and blending.

### Clear, resize, capture

- `beginFrame(clear_color)` writes the clear color to every pixel (including
  alpha byte verbatim) and marks the frame active.
- `resize(w,h)` between frames reallocates the framebuffer zero-filled
  (transparent black).
- `captureFrame` copies the RGBA8 framebuffer (`width*height*4` bytes, row-major,
  top-left origin). `capabilities().supports_capture == true`.

### Screenshot encoders (`image_io.cpp`)

- **PPM P6**: header `"P6\n<w> <h>\n255\n"` + RGB8 bytes (alpha dropped).
- **PNG**: 8-bit RGBA (color type 6), filter byte 0 per scanline, zlib stream
  `0x78 0x01` with stored (uncompressed, BTYPE=00) deflate blocks and
  big-endian Adler-32, PNG chunks `IHDR`/`IDAT`/`IEND` with CRC-32 over
  type+data. No external compression library; bytes are fully deterministic.
- `ImageFormat::Auto` matches `.ppm` / `.png` case-insensitively; unknown
  extensions fail with a clear error unless an explicit format is passed.

## 7. Tests and verification

Build and run from the repository root:

```sh
cmake -S . -B build/render-host -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/render-host
ctest --test-dir build/render-host --output-on-failure
# or: scripts/build_render_host.ps1 / scripts/build_render_host.sh
```

`dg_render_tests` runs 468 checks across:

1. Null backend resource/draw/frame tracking and rejection counters.
2. PS4 hook failures (`Ps4Gcm`/`Ps4Vulkan` return nullptr and actionable errors).
3. Config/API validation: dimensions, MSAA range, invalid pipelines/textures,
   draw-outside-frame, bad vertex counts, resize-in-frame.
4. Frame lifecycle and clear color (including semi-transparent clear).
5. Colored triangle scene (32x32, per-vertex RGB) - key pixels + stats + PNG decode.
6. Colored quad scene (64x48, 4-color gradient) - 1024 fragments, exact diagonal
   pixel, 1 draw call / 2 triangles / 6 vertices.
7. Textured quad scene (32x32, 2x2 RGBA texture).
8. Alpha blending, top-left rule (no double blend on diagonal), winding
   normalization, degenerate triangle, oversized/partial clipping, BlendMode::None.
9. Texture upload, RGB8 expansion, updateTexture, nearest/bilinear,
   clamp/repeat, tint multiplication, alpha texture blending.
10. Resize behavior (zero-fill, dimensions, stats, rendering at new size).
11. PPM/PNG encoding, independent stored-block PNG decoder (CRC32, Adler-32),
    `saveScreenshot` Auto/explicit formats and error paths, and byte-exact
    comparison against the three committed golden PPM fixtures.

`dg_ps4_gnm_tests` (CTest `ps4_gnm_backend_host`) runs 408 checks against
`Ps4GnmBackend` using a fake recording `Ps4GnmDevice` with failure injection:
pure helpers (blend/sampler/pipeline mapping, pixel→NDC, vertex packing, RGBA8
upload prep), factory/capabilities/init/shutdown/reinit, texture
create/update/destroy (zero-fill, RGB8 expansion, validation, device failure),
pipeline validation, frame begin/end/device-failure handling, draw
validation/NDC packing/fallback texture, capture delegation, and resize
(same-size, real, failure/teardown). Both GCC 14.2 and Clang 20.1 builds pass
all 32 CTest tests.

Golden fixtures (synthetic, derived from these tests; regenerate with
`dg_render_tests --emit-golden tests/render/golden` only when the rasterizer
contract intentionally changes):

| Fixture | Size | SHA-256 |
| --- | --- | --- |
| `tests/render/golden/triangle_32x32.ppm` | 3,085 B | `e007cdc510b66062401128f4b7fe2d43ad31c69108ccce538d71872a5959a824` |
| `tests/render/golden/quad_64x48.ppm` | 9,229 B | `d31755841c8ab7d93a9f9984ace1dd4ed38f324ddb431c56e86f936bcbee46a2` |
| `tests/render/golden/textured_32x32.ppm` | 3,085 B | `b51f89cbdde1b04a5c6bd3d843a5c43d800036d8ef963df10f41b48539a262f7` |

The same frames are also encoded as PNG during the test run; GCC and Clang
builds produced byte-identical PPM and PNG outputs.

## 8. PS4 GCM and Vulkan hook plan

### Current state

- `RenderBackend` (`src/render/backend.h`) is the complete backend surface: 17
  virtual methods covering lifecycle, resize, textures, pipelines, frames,
  draws, capture and stats. The null, software and PS4 GNM backends implement
  exactly this surface.
- **PS4 GNM (task `s06`):** `Ps4GnmBackend` (`src/render/ps4/ps4_gnm_backend.cpp`)
  implements the full contract behind `BackendKind::Ps4Gcm` on top of the
  `Ps4GnmDevice` boundary (`src/render/ps4/ps4_gnm_device.h`). Host builds
  compile the shared backend + nullptr device stub and keep
  `createPs4GcmBackend()` in `ps4_gcm_hooks.cpp` returning `nullptr`. PS4 builds
  (`DG_TARGET_PS4` or `CMAKE_SYSTEM_NAME == Orbis`, with `DG_RENDER_PS4_GNM=ON`
  by default) omit `ps4_gcm_hooks.cpp`, define `DG_PS4_GNM=1`, compile
  `ps4_gnm_device_ps4.cpp` + `gnm_videoout_ps4.cpp`, define
  `createPs4GcmBackend()` in `ps4_gnm_backend.cpp`, link OpenGNM +
  `SceGnmDriver` + `SceVideoOut`, and add the `dg_ps4_firstlight` executable.
- `createPs4VulkanBackend()` (`src/render/ps4/ps4_vulkan_hooks.cpp`) remains a
  stub returning `nullptr` on all builds; `Ps4Vulkan` initialization fails with
  the hook error naming that file. Each hook header documents the expected
  API-to-GPU mapping.
- **Verified vs pending:** shared PS4 GNM logic is host-tested (408 checks);
  PS4-target compile, ELF link and `create-fself` packaging passed with clang
  20.1.8 + OpenOrbis v0.5.4 + OpenGNM `orbis`; 9/9 shaders compile to SPIR-V.
  Task p21 completed PSBC `.sb` generation, validation and staging under
  `/app0/assets/shaders`; `build-ps4-runtime.sh` and
  `build-ps4-full-package.sh` default `DG_RENDER_PS4_GNM=ON` and link the
  OpenGNM backend into the runtime ELF. Still pending: hosted CI re-run and
  on-console execution/visual confirmation (no PS4 hardware available). The
  RADV Vulkan path (M3) stays future work. Exact commands, hashes and the
  `sce*` API/import list are in `src/render/ps4/README.md`,
  `docs/ps4/gnm_activation.md` and `reports/tasks/p21.md`.

### Integration mechanics (compile-time selection)

1. Keep the neutral API and `Renderer` unchanged.
2. Add PS4 translation units, e.g. `src/render/ps4/ps4_gcm_backend_ps4.cpp` or
   `src/render/ps4/ps4_vulkan_backend_ps4.cpp`, that define a
   `RenderBackend` subclass and the matching factory function.
3. In `src/render/CMakeLists.txt`, select the real platform source instead of
   the host stub when a PS4 toolchain/build option is active (for example
   `DG_RENDER_BACKEND_PS4_GCM` / `DG_RENDER_BACKEND_PS4_VULKAN`, or simply omit
   the stub files and link the PS4 unit).
4. Optionally add a `DG_PLATFORM_PS4` compile definition from the unified
   toolchain file owned by `c01`/`d01`; no facade code needs to change.
5. Because `Renderer::initialize` dispatches on `RendererConfig::backend`,
   host tests can continue to run the null/software backends while PS4 builds
   default the game to `BackendKind::Ps4Gcm` or `BackendKind::Ps4Vulkan`.

### Mapping: PS4 GNM/GCM (OpenOrbis / OpenGNM per `c01`/`c02`)

| API / data | PS4 GNM/GCM mapping |
| --- | --- |
| `initialize` | Create Gnm/GCM context, command buffer, RGBA8 render target(s) sized `config.width/height`, 1x1 white fallback texture, load/compile the 2D vertex+fragment shader pair; honor `config.msaa_samples` by choosing a matching GnmRenderTarget sample count if supported. |
| Vertex layout | 32-byte stride: `float2 pos, float2 uv, float4 rgba` (matches `Vertex`). Build transient vertex buffers in 256-byte-aligned garland memory. |
| `createPipeline` | Select/cache shader pair + `GnmBlendState` (`None`=disabled, `Alpha`=src alpha/one-minus-src-alpha, separate alpha one/one-minus-src-alpha) + `GnmSampler` (point/linear, clamp/repeat). Topology `GnmPrimitiveTriangleList`. |
| `createTexture` / `updateTexture` | Allocate `GnmTexture` RGBA8Unorm (RGB8 expanded on CPU), upload texels via transfer buffer / async DMA, insert wait/sync before sampling. |
| `destroyTexture/Pipeline` | Release GNM resource pointers and erase handle map entry. |
| `beginFrame` | Acquire next display buffer, set render target, clear with `GnmDrawClear` using `clear_color` (RGBA8), begin command buffer. |
| `endFrame` | End command buffer, submit, flip/present via video-out display buffers at vblank (or vsync-off immediate), advance frame index. |
| `drawTriangles` | Validate frame/handles, stage `vertex_count` vertices, set primitive setup and viewport, bind shader/texture/sampler, issue one draw command per call. `drawQuad` arrives as 6 vertices / 2 triangles in one call. |
| `resize` | Recreate display/render targets between frames; 2D targets need no depth. |
| `captureFrame` | Debug readback of render target/display buffer into linear RGBA8 (GPU wait + transfer); `supports_capture=true` only if readback is enabled in the backend. |
| `stats` | Fill `RenderStats` from backend counters; `fragments` may remain 0 (GPU does not report shaded fragments). |

**As implemented in `s06`** (`src/render/ps4/ps4_gnm_backend.cpp` +
`ps4_gnm_device_ps4.cpp`), notable details relative to the planning table
above:

* Render targets are two tiled `R8G8B8A8_SRGB` color targets (double-buffered)
  allocated via `sceGnmRtCreateColorTarget` + `sceGnmDirectMemoryAllocate`
  (surface chosen by `sceGpaFindOptimalSurface`), scanned out through VideoOut
  as tiled `A8B8G8R8_SRGB`; the clear is an embedded fullscreen VS +
  `clear.frag.sb` + 16-byte PS constant buffer at PS user data slot 0.
* Textures are `GnmTexture` with `GNM_FMT_R8G8B8A8_UNORM` (texels already in
  the canonical RGBA8 value space; no CPU-side sRGB conversion), created via
  `sceGnmCreateTexture` + direct memory. `RGB8` is expanded to opaque RGBA8 on
  the CPU; handle 0 maps to a device 1×1 white fallback texture.
* Vertex positions are transformed to canonical NDC on the CPU
  (`x = 2x/w-1`, `y = 2y/h-1`, `y = -1` top, positive viewport `scale.y`);
  the 2D VS has no constant buffer. Batches are 32-byte `Gnm2DVertex`
  (`pos.xy, uv.xy, rgba`) uploaded to 3 vertex buffers
  (`R32G32_FLOAT`@0, `R32G32_FLOAT`@8, `R32G32B32A32_FLOAT`@16), with a
  fetch shader generated via `sceGnmFetchShaderCalcSize` /
  `sceGnmCreateFetchShader` from the `.sb` input semantic tables.
* `createPipeline` maps `BlendMode`/`FilterMode`/`WrapMode` to GNM blend
  control (`Alpha` = `DST_PLUS_SRC`/`SRC_ALPHA`/`ONE_MINUS_SRC_ALPHA`, separate
  alpha `ONE`/`ONE_MINUS_SRC_ALPHA`), sampler state (point/bilinear,
  clamp-last-texel/wrap) and primitive setup; draw submissions use
  `sceGnmDrawCmdDrawIndexAuto(3)` in one command buffer per frame, submitted
  with `sceGnmSubmitAndFlipCommandBuffers` + flip-event wait +
  `sceGnmSubmitDone`.
* `captureFrame` remains unsupported (`supports_capture=false`, returns false).
  `resize` recreates targets/display buffers between frames; `initialize`
  rejects `msaa_samples != 1` (MSAA render targets not implemented); VideoOut
  flip rate is set to 60 Hz (`sceVideoOutSetFlipRate(handle, 0)`).
* `endFrame` always closes the active frame even if the device submit fails;
  `stats().frame_index` advances only on success.

### Mapping: PS4 Vulkan (ps4-kit / RADV route per `c01`/`c06`)

| API / data | Vulkan mapping |
| --- | --- |
| `initialize` | `VkInstance`/`VkDevice`/queue, swapchain (`VK_KHR_swapchain`) or offscreen `VkImage`, RGBA8UNORM render pass + framebuffer, descriptor pool, per-frame command buffers (fences for `MAX_FRAMES_IN_FLIGHT`). |
| `createPipeline` | Vertex input 2x `VEC2` + `VEC4` (stride 32), triangle list, dynamic viewport/scissor, blend state from `BlendMode`, sampler from `FilterMode`/`WrapMode`. Shaders can be precompiled SPIR-V for the 2D vertex/fragment pair. |
| `createTexture` / `updateTexture` | `VkImage` + `VkDeviceMemory` + `VkImageView`; stage through host-visible `VkBuffer` and `vkCmdCopyBufferToImage` with pipeline barrier before sampling; RGB8 expanded on CPU. |
| `beginFrame` | `vkAcquireNextImageKHR`, begin command buffer + render pass, record clear with `clear_color`, bind viewport. |
| `endFrame` | End render pass/command buffer, submit with semaphores, `vkQueuePresentKHR` (or blit/copy for offscreen capture), advance fence. |
| `drawTriangles` | Write vertices to mapped per-frame vertex buffer, bind pipeline/descriptor set (texture + sampler), `vkCmdDraw(vertex_count, 1, 0, 0)`; one call = one draw call. |
| `resize` | Recreate swapchain/offscreen images + views/framebuffers between frames. |
| `captureFrame` | Copy current image to host-visible staging buffer and return tightly packed RGBA8 rows (`vkCmdCopyImageToBuffer` + fence wait). |
| `stats` | Fill `RenderStats`; optional `VK_EXT`/timestamp counters not required. |

### Risks / open items for the PS4 backend owner

- Confirm target API from `c01`/`c02`/`c06`: OpenOrbis + Mesa RADV Vulkan via
  `ps4-kit` versus native GNM/GCM via OpenGNM. The neutral API supports either
  without changes; only one backend needs to ship first.
- Shader compilation/toolchain: the 2D vertex/fragment pair must be compiled
  for PS4 (GNM shader binaries or PS4-compatible SPIR-V) in Linux CI; the
  host build intentionally ships no shaders.
- Screenshot/readback on PS4 is a debug-only slow path; capture can report
  `supports_capture=false` if readback is not implemented without affecting
  frame rendering.
- Synchronization: texture uploads and `captureFrame` need explicit
  GPU waits/barriers; the host API is synchronous, so the PS4 backend must
  block or defer safely before returning.
- `vsync`/`msaa_samples` in `RendererConfig` are advisory on host; PS4 backend
  should document which values it honors.
- Future API growth (scissor/clip rects, render-to-texture, additional blend
  modes, 3D depth/vertex z, GPU timers) should extend `PipelineDesc` /
  `TextureDesc` / `RenderBackend` in backward-compatible ways; current tests
  pin the existing behavior.

## 9. Integration with other core tasks

- **`d01` project skeleton**: this branch adds a minimal root `CMakeLists.txt`
  and `tests/render/CMakeLists.txt`. When merging with `d01`, keep
  `add_subdirectory(src/render)`, `enable_testing()`, and
  `add_subdirectory(tests/render)` in the unified root CMake, and keep the
  `dg_render` target name / `src` include root (`#include "render/renderer.h"`).
- **`d02` platform layer**: window/context creation is outside the renderer;
  the PS4 backend will own its GPU context/display buffers, and host window
  backends (if added) can implement `RenderBackend` behind the same facade.
- **`d05` 2D UI/font renderer**: use dynamic `createTexture`/`updateTexture`
  for font atlas glyph pages, `drawRect`/`drawQuad` with `BlendMode::Alpha` for
  UI quads and text, and `drawTriangles` for custom tessellation.
- **Video/audio tasks**: decoded video frames can be uploaded as RGBA8/RGB8
  textures and presented with `drawRect` in one draw call per frame.
- Host build artifacts (`build/`) are git-ignored; golden PPM fixtures are
  small synthetic test data and are committed.
