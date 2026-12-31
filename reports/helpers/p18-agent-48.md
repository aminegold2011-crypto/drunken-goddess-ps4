# p18 — Real PaperSprite brush rendering (helper agent-48)

## Summary

Implemented real rendering of `PaperSprite` brush resources in the wave-5
real-asset UI renderer (`RealScreenRenderer`). The three visible `Image`
widgets that use the shared
`T_GLASS_A_TYPEA_LOOP_0001_Sprite` PaperSprite (`WB_GameMenu` GlassIcon,
`WB_GameOver_Gauge` Icon and Icon_Outline, which `WB_GameOver` embeds) now
resolve to their linked `T_GLASS_A_TYPEA_LOOP_0001` Texture2D — a 1200x1200 BC3
texture in `textures.dgpack` — and draw as real textured quads with the brush
tint, opacity, transform and clipping, instead of being counted and dropped.

Delivered on branch `agent-48/help-p18` (base `ce45240`): renderer change,
demo stats/JSON fields, 3 new C++ tests, an evidence/resolution tool with 13
Python tests, a compact committed evidence JSON (no images), and docs.

## Findings

- **Confirmed asset evidence.** All three sprite `Image` widgets reference
  `/Game/Bacchus/Art/Prop/Glass/Texture/T_GLASS_A_TYPEA_LOOP/T_GLASS_A_TYPEA_LOOP_0001_Sprite.T_GLASS_A_TYPEA_LOOP_0001_Sprite`
  (class `PaperSprite`). Layout sites from `analysis/ui/widget_assets_map.json`:
  `widget:Root/PanelOverlay/Content/GlassIcon.Brush.ResourceObject`,
  `widget:Overlay_3/Overlay_Icon/Icon.Brush.ResourceObject`,
  `widget:Overlay_3/Overlay_Icon/Icon_Outline.Brush.ResourceObject`.
  The source package is `T_GLASS_A_TYPEA_LOOP_0001_Sprite.uasset`, 1,136 bytes,
  sha256 `b8591983d99e85787b6d144e69e0f96bca9014569ff147bbf23706894b2bda19`
  (from `analysis/ui/widget_assets_map.json`, matching
  `analysis/extraction/manifest.part-000.jsonl`).
- **Confirmed pipeline convention.** `tools/assets/compile_ui_layouts.py` and
  `docs/formats/ui_runtime_bundle.md` register the underlying Texture2D of a
  `<name>_Sprite` PaperSprite as `<name>` with role `paper_sprite_texture`.
  `analysis/ui/runtime/ui_texture_index.json` (sha256
  `4da351c239d851a8e5c0b574eda3d0730b66601150a1477c3f67760a4d674694`)
  has key `t_glass_a_typea_loop_0001`: name `T_GLASS_A_TYPEA_LOOP_0001`,
  runtime path
  `textures/ui/art/prop/glass/texture/t_glass_a_typea_loop/t_glass_a_typea_loop_0001`,
  pack `textures`, pack path
  `textures/art/prop/glass/texture/t_glass_a_typea_loop/t_glass_a_typea_loop_0001`,
  BC3 1200x1200, 1,440,000 stored bytes, sha256
  `e0ec35ca55f8206d18b752cc25807a4cedc4f76bae513933f18912602c004f8a`,
  resolved_by `ui_art_to_art`.
- **Confirmed baseline gap on `ce45240`.** `dg_ui_real_demo --screen game_menu`
  reported `sprite_brushes=1` but drew no sprite (`texture_quads=18`,
  `texture_paths=13`, fnv1a64 `0x4573EC3C5D6158B9`); `game_over` reported
  `sprite_brushes=2`, `texture_quads=4`, `texture_paths=4`, fnv1a64
  `0x042751822D44E5AC`. Material and video brushes were already tracked
  separately and are untouched by this slice.
- **Confirmed after the change.** Sprite quads are drawn with real texels from
  the bundle: the synthetic 240x240 glass render has 7,027 covered pixels
  (`alpha=255`, the texture's coverage mask is binary) and more than 64 distinct
  RGB colours, so the result is the real glass texture rather than a flat tint
  or placeholder. Unknown `_Sprite` resources resolve to nothing, draw nothing,
  and increment `unresolved_sprite_brushes` (never `unresolved_brushes` and never
  a placeholder).
- **Limitation (honest).** The 1,136-byte PaperSprite package geometry
  (`SourceUV`/`SourceDimension`) is not decoded by the committed converters;
  `widget_assets_map.json` records artifact note "PaperSprite package payload
  (sprite geometry/flipbook) is not decoded here; the linked texture
  ... is recovered as a paper_sprite_texture in the UI bundle." The renderer
  therefore maps the full linked texture 0..1 across the widget rect, which
  reproduces the glass icon because the texture carries its own transparent
  border. A future UI sprite with a sub-rect source box would require
  converter-side geometry support.
- **Out of scope / still open on base.** Material/MaterialInstanceConstant
  brushes remain counted and undrawn (their shader graphs are not in the
  converted bundle); the owner's flow runtime evidence files were not present
  on `origin/agent-32/p18` (head still `ce45240`) while this helper slice ran.

## Changes

- `src/ui/real/real_screen_renderer.h`
  - Added `sprite_quads` and `unresolved_sprite_brushes` to `RealRenderStats`
    and documented the PaperSprite semantics of `sprite_brushes`.
  - Declared `resolve_sprite_texture(const UiTextureIndex&, std::string_view,
    std::string_view)`; added `<string_view>`.
- `src/ui/real/real_screen_renderer.cpp`
  - Added `strip_sprite_suffix` and `resolve_sprite_texture` (`_Sprite`
    stripping case-insensitively; tries resource name, path leaf without
    `.Object`, path leaf, then full path; looks up via
    `UiTextureIndex::find_by_asset_key`).
  - `draw_brush` PaperSprite branch now resolves the linked texture entry,
    uploads it through `DgTextureLibrary`, records its runtime path, emits the
    textured quad with brush tint/opacity and transform/clip, and increments
    `texture_quads` + `sprite_quads`. Misses and upload failures increment
    `unresolved_sprite_brushes` (upload failures also
    `texture_upload_failures`).
- `src/ui/demo/real_screen_demo.cpp`
  - Added `sprite_quads` and `unresolved_sprite_brushes` to stdout and the
    `dg.ui-real-render/1` JSON stats block.
- `src/ui/tests/test_ui_real_sprite.cpp` (new) + `src/ui/tests/CMakeLists.txt`
  - Registered in `DG_UI_TEST_SOURCES`.
  - Test 1: resolver rules on a synthetic index; real index resolves the glass
    sprite and rejects the non-sprite texture name.
  - Test 2: synthetic PaperSprite screen draws 7,027 covered pixels / >64
    colours for the glass texture; unknown `T_NOT_IN_BUNDLE_Sprite` draws
    nothing, yields `sprite_quads=0`, `unresolved_sprite_brushes=1`.
  - Test 3: real-bundle renders of `WB_GameMenu` (1 sprite quad,
    `texture_quads=19`, 14 texture paths), `WB_GameOver` (2 sprite quads,
    `texture_quads=6`, 5 paths, 2 transformed quads) and standalone
    `WB_GameOver_Gauge` (2 sprite quads, `texture_quads=5`, 4 paths).
- `tools/ui/p18_agent48_sprite_render.py` (new): `selftest` / `render` /
  `check`; validates the sprite link against the index and asset map, renders 7
  frames through `dg_ui_real_demo`, records stats, texture paths, fnv1a64 and
  (optionally) before/after pixel diffs with a stdlib PNG reader.
- `analysis/ui/runtime/p18_agent48_sprite_render.json` (new): compact rendered
  evidence (no images, no machine-specific paths).
- `tests/ui/test_p18_agent48_sprite_render.py` (new): 13 stdlib unittest cases
  covering the `_Sprite` rule, link metadata, evidence invariants/hashes,
  synthetic PNG diff, and a live `check` against the built demo when available.
- `docs/ui/p18_agent48_sprite_render.md` (new): asset link, implementation,
  frame table, before/after diffs, limitations, tools.

## Verification

Environment: Windows RDP `a48`, GCC 14.2.0 (`C:\mingw64\bin\g++.exe`), CMake
3.31.6, Ninja, Python 3.12. Configured with
`cmake -S repo -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
-DCMAKE_CXX_COMPILER=g++` (`dg_ui` real-asset renderer + d04 enabled). Real
assets from `C:\dgps4-cache\bundle` (5 packs) and
`C:\dgps4-cache\analysis\fonts\atlas` (48 pages).

1. **Build**: `cmake --build build --target dg_ui_tests dg_ui_real_demo -j 8`
   then full `cmake --build build -j 8` — clean, no warnings/errors.
2. **C++ tests**: `build\bin\dg_ui_tests.exe` ->
   `dg_ui_tests: passed=73 failed=0 skipped=0 total=73` (baseline on `ce45240`
   was 70; +3 new sprite tests, existing `test_ui_real_renderer.cpp`
   `sprite_brushes`/`sprite_brush_resources` assertions pass unchanged).
   New passes:
   - `sprite_brush: PaperSprite resolves to its linked Texture2D in the index`
   - `sprite_brush: synthetic PaperSprite image draws real glass pixels,
     unknown sprite is a counted gap` (`nonzero=7027 opaque=7027 partial=0`,
     `>64` distinct colours)
   - `sprite_brush: WB_GameMenu and WB_GameOver draw their glass PaperSprite
     icons`
3. **CTest**: `ctest --test-dir build -R "^dg_ui" --output-on-failure` ->
   `100% tests passed, 0 tests failed out of 7` (dg_ui_tests, render sample,
   sample PPM check, title golden PPM check, title golden match, d04 sample,
   d04 PPM check).
4. **Evidence tool**:
   - `python repo\tools\ui\p18_agent48_sprite_render.py selftest --repo repo`
     -> `SELFTEST OK: T_GLASS_A_TYPEA_LOOP_0001_Sprite ->
     T_GLASS_A_TYPEA_LOOP_0001 (bc3 1200x1200, 1440000 B, sha256
     e0ec35ca55f8..., 3 layout sites); evidence frames=7`
   - `... render --repo repo --demo build\bin\dg_ui_real_demo.exe
     --frames-dir C:\dgps4-a48\scratch\agent48_frames
     --before-dir C:\dgps4-a48\scratch\agent48_before` -> wrote
     `analysis/ui/runtime/p18_agent48_sprite_render.json` (20,687 bytes,
     sha256 `401d5f09e8c8a5852717743f368f0807b51572e187ee42171577763965f5ff7d`),
     all 7 frames `checks=OK`, invariants PASS.
   - `... check --repo repo --demo build\bin\dg_ui_real_demo.exe
     --frames-dir C:\dgps4-a48\scratch\agent48_check` ->
     `CHECK OK: 7 frames, sprite link and invariants identical to
     p18_agent48_sprite_render.json` (re-rendered PNG sha256s, fnv1a64s and
     stats match the committed JSON byte-for-byte).
5. **Python tests**: `python repo\tests\ui\test_p18_agent48_sprite_render.py`
   -> `Ran 13 tests in 4.495s ... OK` (includes `LiveCheckTests`, which skips
   only when demo/bundle/atlas are absent; it ran and passed here).
6. **Rendered deltas (1920x1080, default focus, quad backend)**:

   | frame | sprite_quads | texture_quads before -> after | texture_paths before -> after | fnv1a64 after |
   | --- | --- | --- | --- | --- |
   | `game_menu` | 1 | 18 -> 19 | 13 -> 14 | `0x22E2400989336CE0` |
   | `game_over` | 2 | 4 -> 6 | 4 -> 5 | `0xB5087CD0DCF0DE16` |
   | `game_over_gauge` | 2 | 5 | 4 | `0xF9F13B764A97FFA0` |
   | `boot` | 0 | 0 | 0 | `0x070013A00B8B5937` (unchanged) |
   | `title` | 0 | 12 | 6 | `0x7F734CF4077266D5` |
   | `settings` | 0 | 20 | 8 | `0x28C644AB426122E3` |
   | `language_select` | 0 | 1 | 1 | `0xE1F5A13E2474C399` |

   All frames: `placeholders=0`, `unresolved=0`,
   `unresolved_sprite_brushes=0`, `upload_failures=0`; the glass runtime path
   is loaded exactly when `sprite_quads > 0`.
7. **Before/after pixel diffs** (`--before-dir` holds baseline PNG+JSON from
   `ce45240` before the renderer edit):
   - `game_menu`: 5,935 changed pixels, inclusive bbox x 264..335, y 357..458,
     one contiguous y range `[[357, 458]]` (102 rows); fnv1a64
     `0x4573EC3C5D6158B9` -> `0x22E2400989336CE0`.
   - `game_over`: 4,797 changed pixels, inclusive bbox x 929..990, y 320..417,
     one contiguous y range `[[320, 417]]` (98 rows); fnv1a64
     `0x042751822D44E5AC` -> `0xB5087CD0DCF0DE16`.
   - `boot`: 0 changed pixels, identical fnv1a64 `0x070013A00B8B5937`.
   Changes are confined to the two sprite icon regions; no regression in the
   non-sprite frames.
8. **d04 backend smoke** (no focus): `dg_ui_real_demo --screen game_menu
   --backend d04 --no-focus` -> `sprite_brushes=1 sprite_quads=1
   unresolved_sprite_brushes=0`, library `lookups=19 misses=0 uploads=13` (same
   quads/stats as quad backend).

Not run: PS4/Orbis console build or GNM rendering (host-only evidence); no
original game files or PNGs committed.

## Handoff / Next steps

- **Integrator/owner merge notes**: changes are additive.
  `RealRenderStats` gets `sprite_quads` / `unresolved_sprite_brushes`, and
  `dg_ui_real_demo` JSON adds the same two keys under `stats` (`dg.ui-real-render/1`
  is unchanged otherwise). Existing `sprite_brushes` / `sprite_brush_resources`
  semantics are unchanged, so the base `test_ui_real_renderer.cpp` expectations
  still hold. Likely conflict surface with agent-59 or the owner is limited to
  `src/ui/real/real_screen_renderer.{h,cpp}` (`RealRenderStats` / `draw_brush`).
- **To reproduce**: build `dg_ui_tests` and `dg_ui_real_demo`, then run
  `build\bin\dg_ui_tests.exe`, `python tools\ui\p18_agent48_sprite_render.py
  selftest`, `render --frames-dir <scratch>` and `python
  tests\ui\test_p18_agent48_sprite_render.py`. `check` re-renders and compares
  against the committed JSON.
- **Remaining gaps related to sprites**: PaperSprite `SourceUV`/
  `SourceDimension` geometry is still undecoded (only relevant for sprites with
  sub-rect source boxes; the shared glass sprite uses the full texture). If a
  later UI layout adds a different PaperSprite whose stripped texture is not in
  `ui_texture_index.json`, extend the asset converter/index; the renderer will
  resolve it automatically by name, and unknown ones are visible as
  `unresolved_sprite_brushes` in the demo stats.
- **Other non-texture brushes**: material/MI brushes still need shader
  parameter recovery before they can render (out of this helper slice);
  video brush handling is unchanged.
- Owner `agent-32`: the flow runtime/bindings/capture work referenced in the
  p18 brief was not yet on `origin/agent-32/p18` when this helper slice
  finished; this branch can be cherry-picked or merged once reviewed.
