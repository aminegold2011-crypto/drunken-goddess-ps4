# Pre-baked font glyph atlases for PS4 (x13)

Status: implemented by task `x13` (agent-33). This document specifies the
`dg.font-atlas/1` manifest, the `dg.asset-fragment/1` page fragment, the
codepoint corpus/coverage methodology, the deterministic baking rules, and
how the PS4 runtime consumes the atlas without loading sfnt fonts or running
FreeType/CFF rasterization at runtime.

## Artifacts and inputs

| Path | Committed | Role |
| --- | --- | --- |
| `tools/assets/bake_font_atlas.py` | yes | corpus builder, rasterizer, shelf packer, manifest/fragment/coverage writer (`--check` re-bakes in memory) |
| `tests/assets/test_bake_font_atlas.py` | yes | pure unit tests, synthetic TTF end-to-end/RGBA8/tamper tests, real-cache integration test |
| `analysis/fonts/font_atlas_corpus.json` | yes | compact derived codepoint corpus (15 languages, UI literals, ASCII, smoke, single-face sets) |
| `analysis/fonts/font_atlas_manifest.json` | yes | compact runtime metrics manifest (`dg.font-atlas/1`, 4,096,679 B) |
| `analysis/fonts/font_atlas_fragment.json` | yes | `dg.asset-fragment/1` fragment: 47 `texture` pages + 1 `data` entry (32,509 B) |
| `analysis/fonts/font_atlas_coverage.json` | yes | coverage report for 15 languages x 2 composite roles + 3 single roles (51,827 B) |
| `docs/ui/font_atlas.md` | yes | this document |
| `reports/tasks/x13.md` | yes | task report with commands, hashes and verification |
| `C:\dgps4-cache\analysis\fonts\atlas\font_atlas_000..046.r8` | **no** | 47 binary R8 pages (1,048,576 B each, 47.0 MiB total) |
| `C:\dgps4-cache\analysis\fonts\atlas\font_atlas_manifest.json` | **no** | byte-identical copy of the committed metrics manifest |

Binary pages and the manifest copy stay in the cache and are never committed.
The committed fragment's `source_root` is the fleet cache path
`C:/dgps4-cache/analysis/fonts`; relative sources are
`atlas/font_atlas_NNN.r8` and `atlas/font_atlas_manifest.json`. Use
`--fonts-root DIR` / `--pages-dir DIR` / `--source-root DIR` on other machines.

Inputs:

- `data/ui/font_manifest.json` (`dg.font-manifest/1`, 57,142 B, SHA-256
  `b5d3d6244db9f1866a293555e95b15df6dc62d181ca02d751fb67fd3aa2056f6`):
  17 selected faces, composite stacks for `main`/`heading` keyed by
  `default/en/ja/zh-Hans/zh-Hant`, 15 language entries, and single-face roles.
- e02 converted sfnt payloads under `C:\dgps4-cache\analysis\fonts\converted`
  (size and SHA-256 re-verified against `font_manifest.faces[*]` before use).
- Cache-only `C:\dgps4-cache\analysis\text\extracted\tmp_raw_tables.json`
  (1,367,981 B, SHA-256
  `1e85c3483e8e167e7eb9f0efebfd2062b05cb70d12ec02a6a7fdb3e3f96dfbcf`) for
  `--write-corpus`.
- `analysis/text/localization_map.json` (937,486 B, SHA-256
  `dd8b441cf019c900e478a63c702e0d80e757e2d041b15323a996356225d90429`)
  for language table-code mapping.
- `analysis/ui/layouts/**/*.json` (101 layout packages, excluding
  `index.json`/`screens.json`; canonical digest SHA-256
  `b37ac12641ac2bec40ad028b793f6481b2d380642d97f74bf65a97f55a6d7156`).

The normal bake reads only the committed font manifest, committed corpus and
cache sfnt payloads; only `--write-corpus` reads raw localization tables and
UI layouts. The corpus is:

- `analysis/fonts/font_atlas_corpus.json` (36,375 B, SHA-256
  `b434fd4be75bfebba8e46d2c9720a343b509f9d13294496e5b5494f62f84e28e`).
- 15 languages, 17 raw tables / 1,447 entries, 1,028 widgets (107 with
  literals), 279 `texts[]` rows (129 literal, 22 unmapped literal to
  composite), 22 nested `FText` literals, 201 composite UI literal
  codepoints.
- Single-role literal sizes observed exactly: `amarante_regular` 16 literal
  codepoints / 9 sizes, `mi_sans_demibold` 8 / 3 sizes, `promptfont` 10 / 2
  sizes. `promptfont` uses its full sfnt cmap (1,339 codepoints >= U+0020,
  excluding U+007F); other single faces add printable ASCII `0x20..0x7E` to
  their literal set (95 required codepoints each).

## Required codepoints and stack resolution

For each language the required set is the union of: all printable
codepoints in that language's extracted localization strings, all UI
composite literal codepoints (201), printable ASCII `0x20..0x7E` (95), and
that language's `font_manifest.languages[].smoke_text` codepoints. For each
of `main` and `heading`, every required codepoint is resolved to the first
face in `font_manifest.stacks[role][stack_key]` whose sfnt cmap contains it.
A codepoint that misses every face in the stack is an unresolved miss; a
resolved codepoint that lacks a baked glyph at any active face size is a
baked-glyph miss. The committed coverage report has **0 unresolved and 0
baked misses** across all 30 language/role pairs (16,064 / 16,064 required
resolutions) and 0 misses for the three single-face roles.

### Language coverage and page working sets

`required` = unique codepoints per language (localization union UI composite
union ASCII union smoke). Pages are the union of all atlas pages of the faces
used by that language/role (the face page ranges in the manifest include all
sizes/roles a shared face carries, so these working sets are conservative
upper bounds, not a per-codepoint page subset). `composite` = `main` union
`heading` pages; `with single` adds all pages of the three baked single faces
(`amarante_regular`, `mi_sans_demibold`, `promptfont`).

| Language | Table | Stack | Loc cps | Required | Main resolved (pages) | Heading resolved (pages) | Working set composite | Working set + single |
| --- | --- | --- | ---: | ---: | --- | --- | ---: | ---: |
| `en` | `en` | `en` | 115 | 279 | 279/279 (14) | 279/279 (10) | 16 MiB (16) | 28 MiB (28) |
| `ja` | `ja` | `ja` | 944 | 988 | 988/988 (20) | 988/988 (12) | 24 MiB (24) | 36 MiB (36) |
| `zh-Hans` | `zh-hans` | `zh-Hans` | 1,313 | 1,454 | 1,454/1,454 (19) | 1,454/1,454 (10) | 27 MiB (27) | 28 MiB (28) |
| `zh-Hant` | `zh-hant` | `zh-Hant` | 1,244 | 1,370 | 1,370/1,370 (17) | 1,370/1,370 (13) | 28 MiB (28) | 39 MiB (39) |
| `ko` | `ko` | `default` | 792 | 958 | 958/958 (14) | 958/958 (10) | 16 MiB (16) | 28 MiB (28) |
| `ru` | `ru` | `default` | 167 | 337 | 337/337 (14) | 337/337 (10) | 16 MiB (16) | 28 MiB (28) |
| `fr` | `fr` | `default` | 132 | 294 | 294/294 (14) | 294/294 (10) | 16 MiB (16) | 28 MiB (28) |
| `de` | `de` | `default` | 122 | 283 | 283/283 (14) | 283/283 (10) | 16 MiB (16) | 28 MiB (28) |
| `es-ES` | `es` | `default` | 128 | 287 | 287/287 (14) | 287/287 (10) | 16 MiB (16) | 28 MiB (28) |
| `es-419` | `es-419` | `default` | 132 | 290 | 290/290 (14) | 290/290 (10) | 16 MiB (16) | 28 MiB (28) |
| `it` | `it` | `default` | 124 | 286 | 286/286 (14) | 286/286 (10) | 16 MiB (16) | 28 MiB (28) |
| `pt-BR` | `pt-br` | `default` | 135 | 295 | 295/295 (14) | 295/295 (10) | 16 MiB (16) | 28 MiB (28) |
| `pl` | `pl` | `default` | 130 | 292 | 292/292 (14) | 292/292 (10) | 16 MiB (16) | 28 MiB (28) |
| `tr` | `tr` | `default` | 126 | 286 | 286/286 (14) | 286/286 (10) | 16 MiB (16) | 28 MiB (28) |
| `th` | `th` | `default` | 165 | 333 | 333/333 (14) | 333/333 (10) | 16 MiB (16) | 28 MiB (28) |

`font_atlas_coverage.json` additionally records per-language `faces_used`,
exact page index lists, codepoint counts by source (localization/ui_composite/
ascii/smoke), per-face role slot verification, and the 8 boolean checks (all
`true`). The 15-language smoke text is covered by construction.

## Pixel sizes, tiers and snapping

Sizes are stored as quarter pixels `size_q4 = round_half_up(px * 4)`; metrics
are 1/64 framebuffer pixels (`q6`). Composite roles bake fixed tier ladders:

| Role | Tiers (px) | Tiers (`size_q4`) |
| --- | --- | --- |
| `main` | 12, 14, 16, 18, 20, 22, 24, 28, 32, 36, 40, 48, 68 (13) | 48, 56, 64, 72, 80, 88, 96, 112, 128, 144, 160, 192, 272 |
| `heading` | 16, 24, 28, 32, 40, 48 (6) | 64, 96, 112, 128, 160, 192 (subset of `main`) |

Single faces bake only their exact UI literal sizes (all q4):

| Face | Role | Sizes (px) | Sizes (`size_q4`) |
| --- | --- | --- | --- |
| `amarante_regular` | `accent` | 33, 34, 40.5, 42, 48, 67.5, 75, 82.5, 112.5 (9) | 132, 136, 162, 168, 192, 270, 300, 330, 450 |
| `mi_sans_demibold` | `emphasis` | 16, 18, 28 (3) | 64, 72, 112 |
| `promptfont` | `prompt` | 28, 30 (2) | 112, 120 |

`mi_sans_demibold` is also a composite `main` subtype face, so it is baked
at all 13 `main` tiers; its single-role codepoints are included at every
main tier so any snapped request resolves. Two emphasis widget rows have
`Size: None`; the 27 composite `main` rows with `Size: None` are not in the
size histograms and must snap to a baked tier when the runtime supplies the
effective style pixel size.

Runtime request snapping for composite roles: convert requested pixel size
to `size_q4` (half up), pick the nearest baked tier, and **prefer the smaller
tier on an exact-distance tie** (`abs(tier - q4)`, then tier value). Observed
literal sizes in the 101 layout files:

- `main`: 18 distinct sizes over 39 rows; max absolute snap error 7.94%
  (63.0 px -> 68 px), mean 2.17%.
- `heading`: 7 distinct sizes over 9 rows; max absolute error 9.09%
  (44.0 px -> 40 px), mean 4.14%.
- single faces: every observed literal size is an exact baked tier (0%
  error).

Full per-size snapping rows are in `font_atlas_coverage.json`
(`ui_literal_size_snapping`). A runtime request with `Size: None` uses the
style's effective pixel size; if that is unavailable it should pick the
default body tier (12 px main / 16 px heading).

## Rasterization, metrics and packing

For each baked `(face, size_q4)`:

1. `char_height_64 = round_half_away(size_q4 * units_per_em * 16 /
   (hhea.ascent - hhea.descent))`; `FreeType.set_char_size(0, char_height_64,
   72, 72)`. This makes FreeType's EM scale `(size_q4 / 4) /
   (ascent - descent)` font units, equivalent to d05's
   `stbtt_ScaleForPixelHeight` where `pixel_size = ascent - descent` in
   framebuffer pixels. Glyphs are loaded with
   `FT_LOAD_RENDER | FT_LOAD_NO_HINTING` (unhinted grayscale; 1-bit mono
   bitmaps widened to 0/255). `bearing_x` is FreeType `bitmap_left`,
   `bearing_y` is `bitmap_top`.
2. `advance_q6`, `lsb_q6` come from `hmtx`; line metrics come from `hhea`
   (`ascent`, `descent` negative, `line_gap`, and
   `line_height = ascent - descent + line_gap`; if non-positive it falls back
   to `size_q4 * 16`). All scale with
   `round_half_away(units * size_q4 * 16 / (hhea.ascent - hhea.descent))`
   (half away from zero for negative values). `line` is
   `[ascent_q6, descent_q6, line_gap_q6, line_height_q6]`.
3. Empty bitmaps (whitespace) keep advance/lsb and have `page = -1`,
   `w = h = 0`, `bearing = 0`. Every baked `(face, size)` also rasterizes
   glyph 0 (`.notdef`) as the `missing` box.
4. Every baked face reserves one replacement codepoint: U+FFFD if the cmap
   contains it, else U+003F (`?`) if present, else `null`. Replacement glyphs
   are baked at every size the face carries. Observed map: `noto_serif_black`
   and `shippori_antique_b1_regular` use U+FFFD; `mi_sans_thai_demibold` is
   `null`; the other 12 baked faces use U+003F.
5. Kerning: GPOS lookups referenced by a `kern` feature are scanned for
   PairPos format 1 and 2 (including Extension lookup type 9), summing
   `Value1.XAdvance` deltas in font units for glyph-id pairs where both gids
   are used by baked glyphs of the face. Output is per-face `kerning` list
   `[[left_gid, right_gid, delta_units]]` sorted by pair; Value2, mark,
   cursive, contextual and other GPOS/GSUB features are not extracted.
6. Packing: faces in `font_manifest.faces` insertion order; within a face
   non-empty items sorted by `(-height, -width, size_q4, codepoint)` with
   `.notdef` using codepoint `-1`; deterministic next-fit shelf packing on
   sequential 1024x1024 pages with 1 px padding starting at `(1, 1)` (gutters
   on all four sides, including page edges). Earlier pages are never
   backfilled. Faces can share a boundary page with the next face.

### Pixel formats and budgets

- Default/committed format: `r8`, 1024x1024, 1 byte/pixel, `srgb: false`,
  single mip level (`mip_count: 1`), row-major top-to-bottom, top-left origin
  rects. R8 is single-channel glyph coverage (alpha8 semantics; 0 = no
  coverage, 255 = full coverage). Gutters are zero.
- Optional `--pixel-format rgba8`: 4 bytes/pixel; inside each glyph rect
  R=G=B=255 and A=coverage (including A=0 pixels of the rect); gutters stay
  transparent black. Same page count/layout, 4x page bytes.
- Committed R8 atlas: **47 pages x 1,048,576 B = 49,283,072 B = 47.0 MiB**,
  comfortably under the 96 MiB runtime font-cache budget in
  `docs/ps4/asset_pipeline.md` even if all pages are resident. Glyph rects +
  missing boxes occupy 42,643,498 B = 86.53% of page area (rest is padding/
  shelf slack). Per-language composite working sets are 16-28 MiB, 28-39 MiB
  including the single faces.
- RGBA8 would be 188.0 MiB for all 47 pages and 64-156 MiB per-language
  working set, so RGBA8 does not fit the 96 MiB pool all-resident; use R8 for
  the PS4 budget and treat RGBA8 only as an engine compatibility option when
  pages are streamed/subset or the budget is raised.

### Faces, pages and summary

| Face | Roles | Sizes | Glyph records / non-empty | Kern pairs | Replacement | Pages |
| --- | --- | ---: | ---: | ---: | --- | --- |
| `amarante_regular` | single | 9 | 855 / 846 | 0 | `0x3F` | 0 (1) |
| `mi_sans_demibold` | main, single | 13 | 18,564 / 18,538 | 1,266 | `0x3F` | 0-10 (11) |
| `mi_sans_tc_demibold` | main | 13 | 16,185 / 16,172 | 0 | `0x3F` | 10-19 (10) |
| `mi_sans_thai_demibold` | main | 13 | 845 / 845 | 523 | `null` | 19 (1) |
| `min_sans_semibold` | main | 13 | 10,920 / 10,907 | 256 | `0x3F` | 19-25 (7) |
| `noto_sans_symbols` | main | 13 | 78 / 78 | 0 | `0x3F` | 25 (1) |
| `noto_serif_black` | heading | 6 | 1,458 / 1,446 | 1,410 | `0xFFFD` | 25 (1) |
| `noto_serif_jp_black` | heading | 6 | 5,220 / 5,214 | 2,879 | `0x3F` | 25-28 (4) |
| `noto_serif_kr_black` | heading | 6 | 5,034 / 5,028 | 638 | `0x3F` | 28-30 (3) |
| `noto_serif_sc_black` | main, heading | 13 | 8,058 / 8,052 | 682 | `0x3F` | 30-35 (6) |
| `noto_serif_tc_black` | heading | 6 | 7,488 / 7,482 | 550 | `0x3F` | 35-39 (5) |
| `noto_serif_thai_black` | heading | 6 | 396 / 396 | 2 | `0x3F` | 39 (1) |
| `oswald_medium` | main | 13 | 3,120 / 3,094 | 3,389 | `0x3F` | 39 (1) |
| `promptfont` | single | 2 | 2,678 / 2,668 | 0 | `0x3F` | 39-40 (2) |
| `shippori_antique_b1_regular` | main | 13 | 11,258 / 11,245 | 0 | `0xFFFD` | 41-46 (6) |

Totals: 17 selected faces, **15 baked**, **2 unbaked**, 145 size records,
92,157 glyph records (92,011 non-empty; includes replacement glyphs, excludes
separate missing boxes), 11,595 kerning pairs, 47 pages, 49,283,072 B (47.0
MiB). Unbaked faces are `noto_emoji` and `noto_serif_tibetan`, both with
reason `no_required_codepoints` (no corpus/localization/UI codepoint resolves
to them). They remain in `font_manifest.json` for stack completeness; if
dynamic text needs them later they must be added to the corpus and re-baked
(or handled by a runtime fallback).

`noto_serif_sc_black` carries both roles: its `main` role covers 5 codepoints
at all 13 main tiers, its `heading` role covers 1,335 codepoints at the 6
heading tiers (which are a subset of main tiers, hence 13 size records).
Coverage's per-role slot checks confirm every required `(face, role, cp)` is
present at every tier of that role.

## Manifest schema `dg.font-atlas/1`

`analysis/fonts/font_atlas_manifest.json` is compact ASCII JSON (sorted keys,
no spaces, UTF-8, LF, one trailing newline). It contains no timestamps or
toolchain version strings so a fresh bake from the same inputs and pages is
byte-identical across machines. Top-level fields:

| Field | Meaning |
| --- | --- |
| `schema` | `"dg.font-atlas/1"` |
| `generator` | `"x13-bake-font-atlas/1.0"` |
| `inputs` | `{font_manifest, corpus}` refs with `path`, `bytes`, `sha256` |
| `conventions` | human-readable tuple/unit/pixel-format/scaling/kerning rules (mirrors this document) |
| `pixel_format` | `"r8"` (committed) or `"rgba8"` |
| `srgb`, `page_width`, `page_height`, `padding` | `false`, `1024`, `1024`, `1` |
| `page_count`, `total_page_bytes` | `47`, `49283072` |
| `pages` | 47 entries: `index`, `path` (`textures/ui/font_atlas/font_atlas_NNN`), `file` (`font_atlas_NNN.r8`), `width`, `height`, `pixel_format`, `srgb`, `mip_count`, `bytes`, `sha256` |
| `tiers` | `main_q4` (13), `heading_q4` (6), `single_q4` map face -> exact q4 sizes |
| `replacement_policy` | missing cp -> look up face replacement at snapped size; if `null` draw the size's missing box |
| `replacement_codepoints` | map of all 15 baked faces -> `63`, `65533`, or `null` |
| `unbaked_faces` | `{face: "no_required_codepoints"}` for `noto_emoji`, `noto_serif_tibetan` |
| `summary` | counts/bytes mirror: `faces_selected`, `faces_baked`, `faces_unbaked`, `size_records`, `glyph_records`, `nonempty_glyphs`, `kerning_pairs`, `pages`, `total_page_bytes`, `atlas_mib` |
| `faces` | map face id -> face record |

Each `faces[face]` record:

- `stem`, `source_payload` (cache-root-relative sfnt path), `source_bytes`,
  `source_sha256`, `units_per_em`, `hhea: {ascent, descent, line_gap}`.
- `roles`: sorted list of baked role names (`main`, `heading`, `single`).
- `replacement_codepoint`: `63`, `65533` or `null`.
- `kerning`: list of `[left_gid, right_gid, delta_font_units]`; apply
  `delta_q6 = round_half_away(delta * size_q4 * 16 /
  (hhea.ascent - hhea.descent))` to the left glyph's advance when the
  adjacency matches. Because metrics are scaled at runtime, kerning is stored
  once per face in font units rather than per size.
- `sizes`: map `str(size_q4)` -> `{"glyphs": [...], "line": [...],
  "missing": [...]}`. There is no per-size face header; the caller knows the
  face id and size key it requested.

Glyph tuple (11 ints, sorted by codepoint):
`[codepoint, glyph_index, page, x, y, w, h, advance_q6, lsb_q6, bearing_x,
bearing_y]`. `page == -1` marks an empty/whitespace bitmap with `w=h=0` and
zero bearings. `rect` is top-left origin pixels on `pages[page]`; rows are
top-to-bottom. `glyph_index` is the sfnt gid (used for kerning lookups).
Note `bearing_x` is `bitmap_left` and `bearing_y` is `bitmap_top`, matching
d05's `RasterGlyph` semantics (baseline-relative, y-up offset from baseline
to bitmap top).

Missing tuple (9 ints for glyph index 0 / `.notdef`):
`[page, x, y, w, h, advance_q6, lsb_q6, bearing_x, bearing_y]`. Every baked
`(face, size)` has a non-empty missing box; when no replacement glyph exists
the runtime draws this box using the same baseline math as a normal glyph.

Line tuple (4 ints): `[ascent_q6, descent_q6, line_gap_q6, line_height_q6]`;
descent is negative, ascent positive. In framebuffer pixels divide by 64.

## Asset fragment and pack validation

`analysis/fonts/font_atlas_fragment.json` (`dg.asset-fragment/1`, producer
`x13-bake-font-atlas/1.0`, `source_root`
`C:/dgps4-cache/analysis/fonts`) has 48 entries:

- 47 `type: "texture"` entries at `textures/ui/font_atlas/font_atlas_NNN`,
  source `atlas/font_atlas_NNN.r8`, `format: "r8"`, `residency: "preload"`,
  `priority: 32`, `align: 256`, `gpu_direct: true`, `codec: "zlib"`,
  `raw_size: 1048576`, page `sha256`, and
  `meta: {width: 1024, height: 1024, pixel_format: "r8", srgb: false,
  mip_count: 1, pitch_bytes: 1024}` (optionally `--texture-codec none` omits
  `codec`).
- 1 `type: "data"` entry at `data/ui/font_atlas`, source
  `atlas/font_atlas_manifest.json`, `format: "json"`, `residency: "preload"`,
  `priority: 32`, `codec: "auto"`, `raw_size: 4096679`, manifest `sha256`,
  and `meta: {dataset: "font_atlas_manifest", encoding: "utf-8",
  schema: "dg.font-atlas/1"}`.

The page `zlib` request satisfies `tools/assets/build_manifest.py`'s >=10%
saving rule (pages compress to a 0.3814 ratio). Verified builder output
(fixed `--generated-utc 2026-12-29T00:00:00Z`): `verified: true`, 48
fragment entries, 0 duplicates, 0 loose entries, 2 packs: `ui.dgpack`
18,806,322 B (47 entries, 47 zlib, SHA-256
`65c47ecaadcb9d5af529b52528598e8c7a4e37f511d968d3f2e8ffdbe0a71ac1`) and
`data.dgpack` 1,071,581 B (1 entry, 1 zlib, SHA-256
`4870e3ea696c104e0015840346ef8cfdbf6e93b1efcacfd482e48094d5566a0b`),
total pack bytes 19,877,903; output asset manifest 20,785 B, SHA-256
`86708a5020a44712ee32ccfebd0387c1e6db88051838186f9eae5441074b387a`.

## Runtime consumption guide

The runtime does not load sfnt files or call FreeType for baked text. It
looks up the atlas manifest data entry (`data/ui/font_atlas`) and atlas pages
(`textures/ui/font_atlas/font_atlas_NNN`); both are `preload`, zlib-compressed
in the packs and uncompressed to raw R8 pages (`pitch_bytes = 1024`,
`mip_count = 1`, `srgb = false`) before GPU upload (or uploaded directly via
the pack loader if it supports the declared codec). Binary page bytes are
exactly the manifest's `pages[i].file` bytes; the manifest copy beside them
in the cache equals the committed manifest byte-for-byte.

1. **Load**: parse the `dg.font-atlas/1` JSON; keep `pages` index -> texture
   handle and the `faces` records. Verify `page_count`/`total_page_bytes`
   against loaded pages if desired. All page textures share size/format so a
   single sampler (clamp-to-edge, linear filtering, no mips) works.
2. **Pick face and size**: get the language/role face order from
   `font_manifest.stacks[role][stack_key]` (or directly select a single-face
   role's default face). For composite text convert the requested pixel size
   to `size_q4 = floor(px * 4 + 0.5)`, then snap to the nearest baked tier
   (`tiers.main_q4` or `tiers.heading_q4`; ties prefer smaller). For single
   faces use the exact baked literal size (`tiers.single_q4[face]`) or nearest
   baked size. `mi_sans_demibold` also accepts the 13 `main` tiers because it
   is a composite subtype face. If the style has `Size: None` use its
   effective pixel size; fall back to 12 px main / 16 px heading.
3. **Glyph lookup**: build a per-`(face, size_q4)` map from
   `faces[face].sizes[str(size_q4)].glyphs` (codepoint -> tuple; records are
   already sorted by codepoint, so binary search is valid). For composite
   roles, resolve codepoints through the active stack as `font_manifest`
   prescribes; for the shipped corpus the first covering face is precomputed
   in `font_atlas_coverage.json`, so no fallback is needed for those
   codepoints. For dynamic text outside the corpus, if a face has no baked
   record for a codepoint, the conservative path is: try the replacement
   codepoint in the **same** `(face, size)` record, else draw `missing`
   (`.notdef` box). If runtime sfnt fallback remains available, it can be
   used for codepoints absent from the atlas corpus, but must not be required
   for the shipped 15-language corpus/UI.
4. **Glyph metrics and placement**: convert q6 values with `/ 64.0` to
   framebuffer pixels. A glyph with `page == -1` advances only (no quad).
   Otherwise place the quad with the same convention as d05's
   `src/ui/text_renderer.cpp`:
   `qx = pen_x + bearing_x`, `qy = baseline_y - bearing_y`, `w/h = rect.w/h`.
   Sample `pages[page]` at `(x, y, w, h)`; for R8 use the byte as coverage
   alpha, for RGBA8 use `.a` (RGB is white). Multiply by text tint and blend.
   Advance the pen by `advance_q6 / 64.0` (+ kerning below) before/after
   letter spacing as d05 does. Whitespace gets its stored advance with no
   quad.
5. **Line layout**: use the face's `line` tuple (`/ 64.0` pixels) for ascent,
   negative descent, line gap and line height (line height is already
   ascent-descent+gap; use it for baseline stepping). The q6 metrics match
   d05's `stbtt_ScaleForPixelHeight` convention where `pixel_size` is
   `ascent - descent` in framebuffer pixels and glyphs are rendered at
   `size_px = size_q4 / 4.0`. Glyphs are pre-baked unhinted, so runtime
   subpixel positioning is not re-rasterized; snap quads/pen positions at
   draw time as d05 does.
6. **Kerning**: look up `faces[face].kerning` by `(left_gid, right_gid)` of
   adjacent glyph records (including replacement glyph gids). Add
   `round_half_away(delta_units * size_q4 * 16 / (ascent - descent)) / 64.0`
   pixels to the left glyph's advance. Pairs are sorted and dense for common
   Latin faces (e.g. Oswald 3,389 pairs); store them in a small per-face
   `unordered_map<uint32_t, int16_t>` or sorted vector. No GSUB ligatures,
   mark positioning, cursive attachment or bidi reordering is baked; the
   atlas matches d05's existing limitations (no shaping engine).
7. **Failure/fallback policy**: missing codepoint in the selected face ->
   use `replacement_codepoints[face]` at the same snapped size (U+FFFD for
   `noto_serif_black`/`shippori_antique_b1_regular`, `?` for the 12 others);
   if `null` (`mi_sans_thai_demibold`) draw the size's `missing` box. Note
   this is an atlas-specific adaptation of d05's fallback order (d05 first
   walks the stack, then the first face with U+FFFD, then its built-in `?`
   bitmap); because the baked corpus resolves each required codepoint to the
   first covering face and bakes replacement glyphs into every face, the
   atlas needs no runtime FreeType lookup. A codepoint the face covers in its
   cmap but that is not in the baked corpus has no baked glyph; treat it as
   missing/replacement (or route it to an optional runtime fallback).

## Reproduce and verify

Run from the repository root (`C:\dgps4-a33\repo`) with the e02 converted
fonts in `C:\dgps4-cache\analysis\fonts` and raw localization tables in
`C:\dgps4-cache\analysis\text\extracted\tmp_raw_tables.json`:

```powershell
# 1. Regenerate the committed corpus (only when inputs/layouts change).
python tools\assets\bake_font_atlas.py --write-corpus --json

# 2. Bake pages into C:\dgps4-cache\analysis\fonts\atlas and write the
#    committed manifest, fragment and coverage report.
python tools\assets\bake_font_atlas.py --json

# 3. Deterministic check: re-bake in memory and compare manifest, fragment,
#    coverage, all 47 cache pages, cache manifest copy; flags extra pages.
python tools\assets\bake_font_atlas.py --check --json

# 4. Validate the fragment and build packs (packs written beside --out).
python tools\assets\build_manifest.py `
  --fragment analysis\fonts\font_atlas_fragment.json `
  --out "$env:TEMP\x13_build\manifest.json" `
  --generated-utc 2026-12-29T00:00:00Z --verify --json

# 5. Unit + synthetic end-to-end + real-cache integration tests.
python tests\assets\test_bake_font_atlas.py -v

# Optional RGBA8 variant into a temp/cache directory (binary kept out of git).
python tools\assets\bake_font_atlas.py --pixel-format rgba8 `
  --pages-dir "$env:TEMP\x13_rgba8\pages" --source-root "$env:TEMP\x13_rgba8" `
  --manifest-out "$env:TEMP\x13_rgba8\manifest.json" `
  --fragment-out "$env:TEMP\x13_rgba8\fragment.json" `
  --coverage-out "$env:TEMP\x13_rgba8\coverage.json" --json
```

Recorded outputs (2026-12-29, Python 3.12.10, freetype-py 2.13.2 / FreeType
2.13.2, fontTools 4.69.1; Pillow/numpy not used by the baker):

| Output | Bytes | SHA-256 |
| --- | ---: | --- |
| `analysis/fonts/font_atlas_corpus.json` | 36,375 | `b434fd4be75bfebba8e46d2c9720a343b509f9d13294496e5b5494f62f84e28e` |
| `analysis/fonts/font_atlas_manifest.json` | 4,096,679 | `85f200d7a74f738e80521fa01b5c737e90313b645600d1e8cbf8f94a0a818a7f` |
| `analysis/fonts/font_atlas_fragment.json` | 32,509 | `6790d7488b66bc095031d5c0ebeacb352ae0d770aaae9a91664694d0da7d9aa8` |
| `analysis/fonts/font_atlas_coverage.json` | 51,827 | `be1c8e82bc13f62fe4b24d144737957aa2ecc756b9d547c41917e9e662be45aa` |
| cache manifest copy | 4,096,679 | `85f200d7a74f738e80521fa01b5c737e90313b645600d1e8cbf8f94a0a818a7f` |

`--check --json` result: `ok: true`, `compared_files: 51` (3 committed JSON
outputs + 47 pages + cache manifest copy), `mismatch_count: 0`, all 8
coverage checks true, `unexplained_misses: 0`. Page SHA-256 values are in the
manifest `pages[]` table; page 0 is
`0ace7bae973a706059e715779be3a7d9b3f8938dee08f1f7a6f8e95dc41bcfb6` and page
46 is `4be2ede663d5c4b9e0634224c542e1a8c8f3af341ce2a0a86aacdd146732db78`.
`tests\assets\test_bake_font_atlas.py -v` passes 13 tests (5 pure unit, 7
synthetic end-to-end/RGBA8/tamper/fragment tests, 1 real-cache integration
test). Builder hashes above are from `build_manifest.py --verify` with the
fixed timestamp.

## Limitations and next steps

- The atlas is a **closed corpus** for the 15 shipped languages and the 101
  extracted UI layout packages. Runtime-generated strings outside that corpus
  (player names, network text, new patches, arbitrary Unicode) are not baked;
  they fall back to replacement/missing boxes unless a separate runtime
  rasterizer or an expanded corpus re-bake is kept as a fallback. If the
  corpus expands, rerun `--write-corpus`, bake, and `--check`.
- No runtime shaping: only GPOS `kern` PairPos XAdvance is baked; GSUB
  ligatures/substitutions, mark-to-base/mark-to-mark positioning, cursive,
  contextual GPOS, bidi mirroring/reordering, and variable-font axes are not
  applied (same scope as d05).
- `noto_emoji` and `noto_serif_tibetan` are baked only if future required
  codepoints resolve to them; today they have 0 required codepoints and are
  listed in `unbaked_faces`.
- RGBA8 is supported by the baker and tests but exceeds the 96 MiB cache pool
  if all pages are resident; R8 is the committed PS4 format.
- Host verification only; no PS4 GPU upload or runtime timing was measured in
  this task. Exact GPU texture format selection (`R8_UNORM`/alpha8 vs
  `RGBA8_UNORM`) and upload path belong to the renderer/loader integration.
- Reproducibility across machines depends on the same sfnt inputs and
  FreeType/fontTools raster/output versions; toolchain versions are
  intentionally not embedded in the manifest (so `--check` compares output
  bytes only) and are recorded here and in the task report.
