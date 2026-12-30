# 2D UI text, TrueType rasterizer and glyph atlas (d05)

Status: host implementation complete and verified on Windows with MinGW GCC
14.2 and Clang 20.1 (including `-Werror`) and with MSVC, both standalone and
wired into the root CMake project (C++17 and C++20), with the d04 renderer
adapter enabled (d04 is merged on `main`, commit `d4d4033`). PS4 execution is
**not** verified (no PS4 toolchain/hardware on this host); PS4 notes and open
items are listed in section 12. Task p35 (wave 5) replaced the old embedded 5x7
bitmap fallback with the original composite-font replacement policy and added
the recovered `BCS_FitTextBlock` solver (see `docs/text/fit_textblock.md`).

## 1. Scope

`src/ui/` provides the host-tested 2D text pipeline for the PS4 port:

- strict UTF-8 decoding/encoding (invalid input becomes U+FFFD);
- TrueType/OpenType/TTC face loading and glyph rasterization via the vendored
  public-domain/MIT `stb_truetype.h` v1.28 (`third_party/stb/`);
- an ordered font fallback stack implementing the original composite-font
  missing-glyph policy (per-face replacement codepoint or `.notdef` missing
  box); there is no synthetic 5x7 bitmap fallback font;
- a dynamically packed, alpha8 glyph atlas with size quantization;
- Unicode-aware line layout (paragraphs, tabs, letter spacing, kerning, word
  wrapping, CJK per-glyph breaking, combining-mark clustering, alignment);
- a minimal `RenderSink` seam consumed by `TextRenderer`, with two host
  implementations: the reference `SoftwareQuadSink` and the d04 renderer
  adapter `D04RenderSink` (`render/renderer.h`, target `dg_render`);
- a host sample renderer producing a PPM (or PNG through d04) frame, plus
  unit/integration tests and Unicode coverage reporting.

No original game fonts or other game assets are committed. Host tests, the
demo and the golden frames use deterministic synthetic test-only TrueType
fixture faces generated at build time by `tools/text/gen_test_fixture_font.py`
(`dg_fixture_primary.ttf`, `dg_fixture_question.ttf`,
`dg_fixture_notdef.ttf` under `${CMAKE_CURRENT_BINARY_DIR}/dg_fixture_fonts`,
exposed as `DG_UI_FIXTURE_FONT_DIR`; only
`tests/fixtures/fonts/manifest.json` is committed). Host system fonts remain
available through `system_fonts.cpp`, env overrides and the demo's
`--font-system` option. An empty `FontStack` renders no glyphs; it does not
fall back to a synthetic font.

## 2. Files

| Path | Purpose |
| --- | --- |
| `src/ui/utf8.{h,cpp}` | Strict UTF-8 decode/encode, U+FFFD replacement, progress guarantee |
| `src/ui/font_face.{h,cpp}` | `FontFace` (stb_truetype wrapper, TTF/OTF/TTC from memory/file, metrics, rasterize by codepoint or glyph index incl. `.notdef`, kerning) |
| `src/ui/font_stack.{h,cpp}` | `FontStack` ordered fallback chain, per-face `FontReplacementPolicy`, primary metrics, same-face kerning |
| `src/ui/glyph_atlas.{h,cpp}` | Shelf packer, step-1/4 px size quantization, glyph cache, replacement/`.notdef` slots, page revisions/epoch |
| `src/ui/text_renderer.{h,cpp}` | Layout, measurement, quad emission, texture sync/release |
| `src/ui/runtime/fit_text_block.{h,cpp}` | Recovered `BCS_FitTextBlock` three-pass scale-to-box solver |
| `src/ui/render_sink.h` | `RenderSink` / `TextQuad` seam to the rendering layer |
| `src/ui/software_quad_sink.{h,cpp}` | Reference RGBA8 CPU sink, alpha textures, PPM writer, FNV-1a 64 |
| `src/ui/d04_render_sink.{h,cpp}` | `RenderSink` adapter over `dg::render::Renderer` (built when d04 is present) |
| `src/ui/system_fonts.{h,cpp}` | Host-only OS font discovery (env overrides, Windows/Linux/macOS paths); excluded from PS4 builds |
| `src/ui/demo/text_demo.cpp` | Sample scene renderer (`--backend software|d04|auto`, `--font-system`, `--out`, `--list-fonts`) |
| `src/ui/tests/*` | 63 host test cases (+ d04 integration tests when `dg_render` is linked), CTest wrappers |
| `src/ui/CMakeLists.txt` | Standalone/`add_subdirectory` CMake build for `dg_ui`, build-time fixture font generation (`dg_ui_fixture_fonts`) |
| `tools/text/gen_test_fixture_font.py` | Deterministic generator/checker for the synthetic fixture faces and manifest |
| `tools/text/probe_fit_textblock.py` | Recovered `BCS_FitTextBlock` evidence probe and `--check` validator |
| `third_party/stb/stb_truetype.h` | Vendored v1.28, SHA-256 `428cfe93...b67ec5f` (see `third_party/stb/README.md`) |

## 3. Data flow

```text
UTF-8 string
  -> utf8_to_codepoints()                  (invalid bytes -> U+FFFD)
  -> TextRenderer::build_layout()
       -> FontStack::resolve(cp)           fallback chain (section 5)
       -> GlyphAtlas::ensure(stack, cp, pixel_size)
            -> quantize size to 1/4 px     (section 6)
            -> rasterize via stb_truetype (direct, replacement or .notdef glyph 0)
            -> shelf-pack coverage into alpha8 pages
       -> cluster -> line layout -> alignment offsets
  -> TextRenderer::sync_textures(sink)     create/update GPU pages for changed revisions
  -> sink.draw_textured_quad(TextQuad)     one 0xRRGGBBAA-tinted quad per visible glyph
```

`TextRenderer::measure()` runs the same layout and rasterizes/packs glyphs so
later `draw()` calls hit the atlas cache, but it never touches `RenderSink` or
GPU textures. `TextRenderer::draw()` performs layout, syncs textures, and emits
quads. One `TextRenderer` owns one `GlyphAtlas` and its per-page texture
handles; it is not thread-safe and should not alternate between different
sinks without `release_textures()` first.

## 4. UTF-8 and Unicode input handling

- Decoding rejects overlong sequences, surrogates, values above U+10FFFF, bad
  continuation bytes and truncated sequences. Each invalid byte produces
  U+FFFD and consumes exactly one byte, so decoding always makes progress.
- Layout skips U+FEFF (BOM), U+200B..U+200D (zero-width space/joiners) and
  variation selectors U+FE00..U+FE0F.
- Combining marks (U+0300..036F, U+1AB0..1AFF, U+1DC0..1DFF, U+20D0..20FF,
  U+FE20..FE2F, U+3099..309A) are appended to the previous cluster and share
  the pen position (the font's own advance for the mark applies); there is no
  GPOS anchor positioning.
- No bidi reordering, Arabic/Indic shaping, ligature substitution or vertical
  layout is implemented. Text is laid out left-to-right in logical order.
- C0 controls other than `\n`, `\r`, `\t` are not filtered specially; if a font
  has no glyph for them they go through the missing-glyph path.

## 5. Font faces and fallback chain

`FontFace` loads the whole TTF/OTF/TTC into memory and stores a
`stbtt_fontinfo`. For TTC files, `face_index` selects a face (out-of-range
indices clamp to face 0; `face_index()` reports the actual face). `FontStack`
tries faces in insertion order (`index 0` is primary). Each `FontStackEntry`
also carries a per-face `FontReplacementPolicy` (`explicit_policy`,
`has_replacement`, `replacement_codepoint`).

Resolution order for a codepoint `cp` (`FontStack::resolve`), matching the
original composite-font policy:

1. **First face in the stack whose cmap contains `cp`** (in insertion order).
   Rendering uses that face's glyph at the quantized pixel size
   (`missing = false`).
2. **Fallback face**: the first stack face whose cmap contains `cp` (matching
   the baked planner, where a cmap-present codepoint may lack a baked glyph
   record), otherwise the first stack face. That face draws:
   - its **replacement codepoint** when available: an explicit policy from the
     original atlas manifest (`replacement_policy` in
     `analysis/fonts/font_atlas_manifest.json`; `null`/`false` means the face
     has no replacement), or, when no explicit policy was supplied, the bake
     candidate order U+FFFD then ASCII `?`;
   - otherwise its **`.notdef` missing box** (glyph index 0, rasterized through
     `FontFace::rasterize_glyph(0, ...)`).
   The result reports `missing = true` plus `replacement = true` or
   `notdef = true` respectively.
3. **Empty stack**: no glyph is available (`face_index = kInvalidFaceIndex`,
   `missing = true`); measurement/layout emits no quads and zero metrics.

There is no synthetic/bitmap fallback font; every drawn quad comes from a real
sfnt face in the stack.

Important behaviors:

- `missing` reports whether the **original** codepoint had no direct glyph in
  the stack, while `render_codepoint` is the glyph actually drawn (the
  replacement codepoint, or 0 for `.notdef`). `TextRenderer` counts missing
  codepoints in `missing_glyph_count`, missing codepoints drawn with the face
  replacement in `replacement_glyph_count`, and those drawn with `.notdef` in
  `notdef_glyph_count`.
- Whitespace glyphs (`space`, no bitmap) get advance but no atlas rect/quad.
- Kerning (`stbtt_GetGlyphKernAdvance`, legacy `kern` table) is applied only
  when consecutive atoms resolve to the same TrueType face. Cross-face pairs
  use zero kerning. `style.kerning = false` disables it.
- `FontStack::primary_metrics()` returns the primary (index 0) face's metrics,
  or zero metrics when the stack is empty. Line height therefore comes from
  the primary font, not from fallback fonts.

Production font mapping (not bundled): `analysis/pak/pak_entries.tsv` lists
47 font entries in the original pak (32 `.ufont`, 15 `.ttf`), including game
fonts `Amarante-Regular`, `MiSans*` (including TC and Thai variants),
`MinSans-SemiBold`, `NotoEmoji`, `NotoSansSymbols`, `NotoSerif*`
(JP/SC/TC/KR/Thai/Tibetan), `Oswald-Medium`, `ShipporiAntiqueB1`,
`promptfont`, `Jupiteroid*`, plus engine fonts `DroidSansFallback`,
`DroidSansMono`, `Roboto*`, `NotoSansThai-Regular` and
`NotoNaskhArabicUI-Regular`. The asset pipeline (e02/asset manifest) must
extract/convert these into loadable TTF/OTF files (or pre-baked atlases for
`.ufont` entries) and feed them to `FontStack`; nothing from the original game
is read by `src/ui/` itself.

## 6. Font sizes and metrics

- `TextStyle::pixel_size` is the em height in **framebuffer pixels** at the
  current UI scale (matching `stbtt_ScaleForPixelHeight`, i.e. the scale for
  ascent - descent = `pixel_size`). Callers multiply their logical UI size by
  the canvas/DPI scale before passing it in.
- `GlyphAtlas::quantize_size_q4(size)` clamps to `[1, 512]` px and rounds to
  1/4 px: `size_q4 = clamp(round(size * 4), 4, 2048)`. The effective size is
  `size_q4 / 4.0`. Rasterization, advances, bearings and layout all use this
  effective size, so fractional or animated scales collapse into a bounded
  number of cache entries.
- `FontFace::metrics(pixel_size)` returns `ascent` (positive), `descent`
  (negative), `line_gap`, `line_height = ascent - descent + line_gap` (fallback
  `pixel_size` if non-positive), and `units_per_em` read from the `head` table
  (offset 18, uint16 big-endian).
- Layout line height is `max(1, primary.line_height * line_height_scale)` where
  `line_height_scale <= 0` is treated as `1`. `TextMetrics.ascent/descent`
  expose the primary face metrics at the effective size.
- With an empty stack, `primary_metrics()` is all zeros; `TextRenderer`
  clamps the layout line height to at least 1 px and draws no glyphs.
- `snap_to_pixels` (default true) rounds each quad's top-left to whole pixels
  after layout; advances/metrics remain fractional. Disable for subpixel
  positioning or non-integer scale animations.

## 7. Glyph atlas

- **Format:** each page is a single-channel alpha8 (`uint8_t`) grid, `0` =
  transparent, `255` = full coverage. Defaults: `512x512`, `padding = 1`,
  `max_pages = 8` (8 MiB of alpha at defaults). Config values below 16 px for
  width/height, padding below 1, and `max_pages == 0` are clamped.
- **Packer:** shelf/skyline rows. A glyph of `w x h` reserves
  `(w + padding) x (h + padding)` starting at `(padding, padding)` on the first
  shelf, leaving transparent gutters on all four sides (including page edges).
  The first page with room is reused; otherwise a new page is appended up to
  `max_pages`. Placement is deterministic in request order.
- **Cache key:** `(face_index, size_q4, render_codepoint)`; `.notdef` slots use
  the sentinel key codepoint `0xFFFFFFFF` so glyph 0 cannot collide with a
  direct U+0000 glyph. Repeated requests hit the cache and return a copy of the
  slot with `from_cache = true` (the caller's original `codepoint`/`missing`
  and `replacement`/`notdef` flags are refreshed so fallback representations
  resolve correctly). If a replacement codepoint fails to rasterize, the slot
  falls back to `.notdef` glyph 0.
- **UVs:** normalized `u0 = rect.x / page_width`, etc., top-left UV origin, V
  increasing downward.
- **Oversized/overflow glyphs:** if a glyph does not fit on an empty page or
  all `max_pages` are full, the slot is returned with `overflow = true`,
  `has_bitmap = false`, and no quad is emitted (`TextMetrics.overflow_count`).
- **Revisions/epoch:** every page mutation increments the page `revision` and
  the atlas `revision`; `reset()` clears pages/cache and increments `epoch`.
  `TextRenderer::sync_textures()` destroys/recreates textures on epoch changes
  (or page size changes) and re-uploads only pages whose revision changed.
- **Whitespace/empty glyphs:** advance-only slots (no rect), cached normally.
- **Thread safety:** none; the atlas belongs to one `TextRenderer`.

## 8. Layout algorithm

1. Decode UTF-8, split into paragraphs on `\r\n`, `\n` or lone `\r`. A trailing
   newline yields a final empty paragraph; an empty input string yields zero
   lines. Empty paragraphs still contribute line height.
2. Build clusters per paragraph:
   - spaces become single space clusters (trailing spaces are trimmed from line
     width/measurement);
   - `\t` expands to the next tab stop (`tab_width`, default 4, in space
     columns) using space-cluster widths; glyph_count counts the tab once;
   - combining marks attach to the current word/preceding cluster;
   - CJK/ideographic codepoints (U+2E80..2FFF, 3000..303F, 3040..30FF,
     31F0..31FF, 3400..4DBF, 4E00..9FFF, AC00..D7AF, F900..FAFF, FF01..FF60,
     20000..2FA1F) form one-glyph breakable clusters;
   - other runs form word clusters.
3. When `TextLayoutOptions.max_width > 0`, words wider than `max_width` are
   split into per-glyph clusters; greedy wrapping emits a line before the
   cluster that would exceed `max_width` (spaces at line starts are dropped).
   Kerning is applied within a cluster and across adjacent clusters on the same
   line when both resolve to the same face.
4. Line width is the sum of advances, kerning and `letter_spacing` added after
   every glyph (including trailing glyphs of a line before trailing spaces are
   trimmed for width). Baseline for line `i` is
   `ascent + i * line_height`.
5. `TextMetrics`: `width` = widest line, `height = line_count * line_height`,
   `quad_count` = visible glyph bitmaps, `glyph_count` = codepoints laid out,
   missing/replacement/notdef/overflow/upload counters.
6. `draw()` computes quad positions:
   `qx = box.x + h_offset + pen_x + bearing_x`, `qy = block_y + baseline_y -
   bearing_y`, `w/h = slot.rect.w/h`, tint `style.rgba`. Horizontal alignment
   (`Left`/`Center`/`Right`) uses `box.w` when positive (otherwise the measured
   block width). Vertical alignment (`Top`/`Middle`/`Bottom`) uses `box.h` when
   positive. Optional pixel snapping rounds `qx`/`qy`.

## 9. Rendering seam and sinks

`RenderSink` is the only interface between text layout and the renderer:

```cpp
virtual TextureId create_alpha_texture(uint32_t w, uint32_t h, const uint8_t* alpha);
virtual void update_alpha_texture(TextureId id, uint32_t w, uint32_t h, const uint8_t* alpha);
virtual void destroy_texture(TextureId id);
virtual void draw_textured_quad(const TextQuad& quad);
```

`TextQuad` carries top-left pixel position/size, normalized `(u0,v0)..(u1,v1)`
with V down, `rgba` tint in `0xRRGGBBAA` straight alpha, and a 1-based texture
handle (`0` = invalid).

### `SoftwareQuadSink` (reference host sink)

RGBA8 framebuffer (default clear `0x101018FF`), alpha8 textures, nearest
sampling clamped to the texture, source-over blending with rounding, axis-
aligned `fill_rect` for demo chrome, `write_ppm` (`P6\n<w> <h>\n255\n` + RGB8),
and `fnv1a64()` over the RGBA8 framebuffer. Used by unit tests and the default
sample image; it has no dependency on d04.

### `D04RenderSink` (d04 adapter)

Implements `RenderSink` on top of `dg::render::Renderer` (`src/render/renderer.h`,
d04). Built when the CMake target `dg_render` exists, or for standalone builds
when `${DG_UI_D04_SOURCE_DIR}` (default `../render`) contains `renderer.h`.
`DG_UI_HAVE_D04_RENDERER=1` is defined publicly when enabled.

Mapping:

| RenderSink | d04 call |
| --- | --- |
| Pipeline | `createPipeline({TriangleList, BlendMode::Alpha, FilterMode::Nearest, WrapMode::Clamp})` in constructor |
| `create_alpha_texture` | expand alpha8 to RGBA8 `(255,255,255,alpha)`, `Renderer::createTexture(RGBA8)` |
| `update_alpha_texture` | same expansion, `Renderer::updateTexture(id, rgba, w*h*4)` (dimension must match) |
| `destroy_texture` | `Renderer::destroyTexture(id)` |
| `draw_textured_quad` | `Renderer::drawRect(pipeline, texture, {x,y,w,h}, Color(r,g,b,a), {u0,v0,u1,v1})` |

d04 has no single-channel texture format, so pages are uploaded as white RGBA
with alpha coverage; the vertex tint multiplies the texel to
`(tint.rgb, tint.a * coverage)`, which is equivalent to sampling an alpha8 page
in source-over blending. The adapter expects an initialized renderer, draws
only inside `beginFrame()`/`endFrame()`, and reclaims its pipeline and any
still-live textures in its destructor (if the renderer is still initialized).
`TextRenderer::release_textures(sink)` destroys page textures before
`Renderer::shutdown()`.

CMake integration:

- Parent project: `add_subdirectory(src/render)` **before**
  `add_subdirectory(src/ui)`; `dg_ui` links `PUBLIC dg_render`.
- Standalone with d04 sources elsewhere:
  `cmake -S src/ui -B build/ui -DDG_UI_D04_SOURCE_DIR=<path>/src/render`.
- Without d04, `dg_ui` builds fully and exposes the software sink only;
  `--backend d04` in the demo exits with a clear error.

## 10. Host font discovery (tests and demo)

`src/ui/system_fonts.cpp` (host-only, uses `std::filesystem`, excluded from PS4
builds) returns candidate lists for `latin`, `bold`, `cjk`, `symbols`:

- Environment overrides checked first: `DG_UI_FONT_PRIMARY`, `DG_UI_FONT_BOLD`,
  `DG_UI_FONT_CJK`, `DG_UI_FONT_SYMBOLS` (face index 0).
- Windows: `%WINDIR%\Fonts\` candidates (Arial/Segoe UI/Tahoma/Verdana/Calibri/
  Consolas; Arial Bold etc.; YuGothM.ttc/MS Gothic/msyh.ttc/SimSun/malgun.ttf/
  Meiryo; Segoe UI Symbol).
- Linux/macOS: DejaVu, Liberation, Noto Sans, Noto CJK, DroidSansFallback, WQY,
  MS Gothic, UnDots, VL Gothic, plus a bounded recursive scan of
  `/usr/share/fonts` and `/usr/local/share/fonts` (<= 4000 entries) for
  missing Latin/CJK candidates.
- If no system font is found, the stack stays empty and nothing is drawn; there
  is no synthetic fallback font.

Deterministic fixtures: `tools/text/gen_test_fixture_font.py` synthesizes the
three test-only faces (`dg_fixture_primary.ttf`: ASCII + U+FFFD replacement;
`dg_fixture_question.ttf`: ASCII + `?`; `dg_fixture_notdef.ttf`: ASCII except
`?`, no replacement so missing codepoints use `.notdef`). The root and
standalone CMake builds run `--write` into the build directory through the
`dg_ui_fixture_fonts` target and define `DG_UI_FIXTURE_FONT_DIR` publicly for
`dg_ui` and its consumers. Tests and the default demo/`ScreenRuntime` stacks
load these faces; `python tools/text/gen_test_fixture_font.py --check` verifies
the committed manifest and any generated files.

## 11. Tests and sample rendering

Test executables (CTest targets): `dg_ui_tests`, `dg_ui_render_sample`,
`dg_ui_sample_ppm_check`, plus `dg_ui_render_sample_d04` and
`dg_ui_sample_d04_ppm_check` when d04 is enabled.

Coverage:

- UTF-8 valid/invalid decoding, encoder round trips;
- `FontFace` error paths, fixture/system font metrics/scaling/rasterization,
  `rasterize_glyph` by glyph index, TTC face indices, memory round trip;
- `FontStack` fallback chain (direct -> replacement / `.notdef`), per-face
  `FontReplacementPolicy` (explicit replacement, explicit none, default U+FFFD
  then `?`), empty stack, primary metrics, same-face kerning;
- atlas packing bounds/padding/UVs/no-overlap/determinism, cache hits and
  quantization, multi-page packing, overflow, reset, replacement and `.notdef`
  slot caching;
- layout: single/multi-line, CRLF/trailing newlines, letter spacing, tabs,
  pixel snapping, wrapping (spaces, long words, CJK per-glyph), alignment,
  tint blending/counters (`missing`/`replacement`/`notdef`), texture lifecycle
  (create/update/release/reset);
- deterministic fixture-font frame with golden FNV-1a64
  (`0x299d90edd95f47f2`), mixed-script replacement frame (`3` missing
  CJK codepoints drawn as replacements), PPM artifacts and sizes;
- Unicode script coverage report (JSON written to the test output directory);
- `BCS_FitTextBlock` reference vectors (three-pass grid, mode 0/1/2, wrap flag,
  invalid bounds/font, cache remeasure elision) and culture matching
  (`ja`/`zh` preferred languages);
- `D04RenderSink`: validation/error paths, alpha-to-RGBA upload, `updateTexture`,
  exact pixel checks through d04's software backend, texture destroy/reclaim,
  full `TextRenderer` draw + release + re-create determinism, d04 screenshot.

Sample renderer:

```powershell
dg_ui_text_demo --out d05_sample_text.ppm            # SoftwareQuadSink
dg_ui_text_demo --backend d04 --out d05_sample_text_d04.ppm  # d04 enabled builds
dg_ui_text_demo --list-fonts
```

The 960x540 sample layout contains a title, subtitle, Latin/Greek/Cyrillic/
Japanese/Chinese/Korean/symbol lines, left/center/right aligned labels, wrapped
text, a real-sfnt atlas line, and a footer. By default it uses the synthetic
fixture face (`dg_fixture_primary.ttf`); `--font-system` selects host system
fonts instead. The d05 sample differs from the pre-p35 5x7 golden: the fresh
run uses real TrueType outlines and the synthetic fixture's `?` replacement
(reported as `missing=76 replacement=76 notdef=0`); only the footer label text
differs between the software and d04 backends.

Verified Unicode coverage on this host (24 px, fixture stack
`dg_fixture_primary.ttf`, `dg_fixture_question.ttf`,
`dg_fixture_notdef.ttf`; fixture coverage is intentionally ASCII-only so the
missing/replacement paths are exercised):

| Sample | Codepoints | Glyphs | Quads | Missing | Replacement | `.notdef` | Full coverage |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Latin basic | 54 | 54 | 45 | 0 | 0 | 0 | yes |
| Latin-1 | 37 | 37 | 32 | 12 | 12 | 0 | no |
| Greek | 33 | 33 | 32 | 32 | 32 | 0 | no |
| Cyrillic | 24 | 24 | 21 | 21 | 21 | 0 | no |
| Japanese | 22 | 22 | 18 | 18 | 18 | 0 | no |
| Chinese Simplified | 15 | 15 | 13 | 13 | 13 | 0 | no |
| Chinese Traditional | 13 | 13 | 11 | 11 | 11 | 0 | no |
| Korean | 17 | 17 | 13 | 13 | 13 | 0 | no |
| Symbols / math | 18 | 18 | 18 | 18 | 18 | 0 | no |

Committed sample artifacts (`docs/artifacts/`), regenerated on Windows with
MinGW GCC 14.2 (Release) for task p35 using the fixture stack above:

| Artifact | Bytes | SHA-256 | Notes |
| --- | ---: | --- | --- |
| `d05_sample_text.ppm` | 1,555,215 | `bc8ef38c2e70770d0f70f53f46893f56413403f21c26bc6a8b41ff8befa650a4` | 960x540 P6, `SoftwareQuadSink`, `framebuffer_fnv1a64=b83477caa9c6495b` |
| `d05_sample_text_d04.ppm` | 1,555,215 | `2b4dd7e0ea6745d10e1ccca66b2c7516493d33c94b5f2da3bc0c52efc06fc6b8` | 960x540 P6, `D04RenderSink` + d04 software backend, `framebuffer_fnv1a64=240fb5a7d6d6ec82` |
| `d05_unicode_coverage.json` | 1,632 | `39d6af0a05e249ea2dc2435849ec15a7ebef7bc3b464277eb5284411dd9999f5` | Machine-readable coverage table written by the test run |

Earlier pre-p35 hashes and the original system-font run are recorded in
`reports/tasks/d05.md`; the p35 report (`reports/tasks/p35.md`) records the
regenerated artifacts. Linux was not re-run for p35.

### Host build helper scripts

```powershell
# Windows (PowerShell 5.1+): standalone src/ui configure + build + ctest
pwsh scripts/build_ui_host.ps1 -Compiler g++ -RunDemo -Backend d04
# d04 sources from another location (pre-merge tree):
pwsh scripts/build_ui_host.ps1 -D04SourceDir C:\path\to\src\render
```

```sh
# Linux / macOS / Git Bash
scripts/build_ui_host.sh --run-demo --backend d04
scripts/build_ui_host.sh --d04-source /path/to/src/render --run-demo
```

Both scripts default to `build/ui-host` inside the repo (git-ignored) and pass
straight through to `cmake`/`ctest`. With `src/render/renderer.h` present (it is
on `main`), the standalone build enables the d04 adapter automatically.

Root-project build (the root `CMakeLists.txt` adds `src/render` then `src/ui`;
d05 tests appear as CTest cases 11-15 in the host build):

```powershell
cmake -S . -B build/host -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++
cmake --build build/host --target dg_ui dg_ui_tests dg_ui_text_demo
ctest --test-dir build/host -R dg_ui --output-on-failure
# artifacts land in build/host/ui_test_output/
```

## 12. PS4 considerations and open items

- **No OS dependencies in the core runtime:** `utf8`, `font_face`, `font_stack`,
  `glyph_atlas`, `text_renderer`, `fit_text_block`, `software_quad_sink` and
  `d04_render_sink` are plain C++17 with no OS font APIs, FreeType, fontconfig,
  exceptions or RTTI requirements beyond the standard library.
  `system_fonts.cpp` is host-only and omitted on `CMAKE_SYSTEM_NAME == Orbis` /
  `DG_TARGET_PS4`; PS4 builds must load font bytes from the shipped asset
  pipeline (e.g., via dgpack/manifest or converted `.ufont` files) and pass
  them to `FontFace::from_memory`/`from_file` or insert faces into `FontStack`.
  No synthetic fixture font is embedded or generated for PS4; `Ui2dScene`
  requires installed font paths via `Ui2dSceneConfig::font_paths`.
- **Tests/demo are host-only:** `DG_UI_BUILD_TESTS` defaults to OFF for PS4
  targets and host tests use the build-time synthetic fixture faces (plus a
  host system TTC for the TTC-face test when present); none of that is linked
  into the PS4 binary. PS4-target compilation of `dg_ui`/`dg_ps4_ui2d` is
  verified in CI, but hardware execution was not observed on this host.
- **Cross-compilation:** `stb_truetype.h` is portable C/C++ and the vendored
  header is compiled once in `font_face.cpp`. Keep `/utf-8` (MSVC) or ASCII
  sources (GCC/Clang) for the test files that contain UTF-8 literals.
- **Atlas texture format and memory:** d04 currently supports RGBA8/RGB8 only,
  so `D04RenderSink` expands alpha8 pages 4x (512x512 page = 1 MiB RGBA8;
  defaults allow up to 8 pages = 8 MiB). For PS4, adding a single-channel `R8`
  texture format to d04's backend/pipeline (shader swizzle to `(1,1,1,r)`) would
  cut atlas memory and upload bandwidth 4x. Keep the `max_pages` budget and
  page size configurable per platform; a PS4 UI atlas may prefer 1024x1024
  pages or a tighter page count.
- **Upload strategy:** `sync_textures` re-uploads a full page whenever its
  revision changes, and it happens inside `TextRenderer::draw()` when a frame
  is already open. On PS4 GCM/Vulkan, the backend must stage this upload and
  insert the proper wait/barrier before any draw samples the page (or defer to
  a safe point between frames). Loading/warming the UI font atlas on a loading
  screen (the original game had a `BCS_FontWarmupEntry`/`FontFacesLoaded`
  warmup path) avoids first-frame rasterization/upload hitches. Dirty-rect
  uploads or atlas baking at asset-build time are natural optimizations.
- **R8/RGBA8 and filtering:** quads are pixel-aligned and textured with nearest
  filtering and clamp wrapping; integer glyph rects and 1 px transparent
  gutters avoid bleeding. If linear filtering is added later, keep the gutter.
- **Font source on PS4:** bundle the extracted/converted original fonts via the
  asset manifest (`analysis/fonts/font_manifest.json`, see the font names in
  section 5) and build a `FontStack` for the game's main and heading UI styles
  with fallback entries for CJK/symbols. `LocUiRuntime::build_ui_font_stack`
  passes each face's `replacement_policy` from the atlas manifest into
  `FontStack::add_file`. `.ufont` entries cannot be read by stb_truetype
  directly; convert them to TTF/OTF (or bake their atlases) in the asset
  pipeline. Font files must be loaded once and shared via
  `std::shared_ptr<FontFace>`; each face keeps its file bytes in memory, so
  budget for the chosen CJK fonts (full CJK faces are multi-MB). The PS4 UI
  smoke driver reads installed `/app0/assets/fonts/*.ttf` paths
  (`--font PATH`, default `/app0/assets/fonts/promptfont.ttf`).
- **Color emoji and complex scripts:** stb_truetype renders monochrome outline
  glyphs only; CBDT/sbix/COLR color emoji and bitmap-only fonts are not
  supported. Monochrome symbols (arrows, stars, math) work via symbol fonts.
  Arabic/Indic shaping, bidi, ligatures, GPOS kerning/anchors and vertical text
  are not implemented; Japanese/Chinese/Korean horizontal text works with the
  font fallback chain and CJK line breaking.
- **Threading:** `FontFace` rasterization is read-only over font tables, but
  `GlyphAtlas`/`TextRenderer` are single-threaded. Keep UI text on the render
  thread or give each thread its own atlas.
- **HDR/linear output:** tint and coverage blending are currently sRGB-space
  straight alpha in d04; if the PS4 composite moves to linear space, blend in
  the renderer backend without changing `src/ui/`.

## 13. Integration notes

- **d01 project skeleton / root CMake:** the root `CMakeLists.txt` adds
  `add_subdirectory(src/render)` before `add_subdirectory(src/ui)`, so `dg_ui`
  links `dg_render` and `DG_UI_HAVE_D04_RENDERER=1` is set automatically.
  `src/ui/CMakeLists.txt` remains usable standalone (`cmake -S src/ui`), and
  inside the root project follows `DG_BUILD_TESTS` and shares `dg_warnings`
  (when present). Root builds with `DG_BUILD_TESTS=OFF` skip the UI tests and
  demo; PS4 targets (`DG_TARGET_PS4` / `CMAKE_SYSTEM_NAME=Orbis`) skip tests
  and omit host-only `system_fonts.cpp`.
- **d04 renderer:** d04 was merged into `main` at commit `d4d4033` (verified
  against `origin/main` `e69ae67`). No UI source changes were needed beyond
  the pre-merge adapter; `dg_render` is detected via `TARGET dg_render` in the
  root build and via `src/render/renderer.h` in standalone builds. The d04
  handoff asks for `createTexture`/`updateTexture` for atlas pages and
  `drawRect` with `BlendMode::Alpha` for glyph quads, which is exactly what
  `D04RenderSink` uses.
- **Asset pipeline (e02/d02 and font manifest owner):** provide converted
  TrueType/OpenType font files (and/or pre-baked atlases for `.ufont` entries)
  plus the main/heading UI style definitions (font stacks with CJK/symbol
  fallbacks) to populate `FontStack`. The atlas manifest's per-face
  `replacement_policy` feeds `FontReplacementPolicy`; faces with `null` draw
  their own `.notdef` missing box, matching the original game.
- **UI runtime (p35):** `ScreenRuntime` parses and applies the recovered
  `BCS_FitTextBlock` properties (`bFitToBox`, `MinScale`, `NoWrapMinScale`,
  `NoWrapPreferredLanguages`, `FitVerticalAlignment`) and solves the three-pass
  scale grid after layout (see `docs/text/fit_textblock.md`). Final visual
  parity against original runtime captures remains open for the Slate wrap
  shaping and render-transform application.
- **PS4 backend owner:** consider an R8 coverage texture format, a safe upload
  sync path and font warmup during loading; test on hardware/emulator when the
  toolchain is available. The `dg_ps4_ui2d` package must include the installed
  font file(s) referenced by `--font`/defaults so text quads and the driver's
  non-zero quad/missing checks can pass.
