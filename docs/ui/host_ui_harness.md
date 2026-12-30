# Host UI screen harness (task p69)

Status: implemented by task `p69` (agent-48). Owner of the host-only UI screen
harness that renders real UI screens from the original extracted UE5 widget
layouts, the original extracted UI textures and the original extracted font
payloads, and emits deterministic PNG/PPM frames plus a screen-tree JSON.

This is the **host** reference renderer for the real-asset UI path. PS4 GNM
rendering and on-console presentation remain with the console squads (`p22`
GNM renderer, `p18` host shell integration, `p53`/`p55` UI inventories). See
[`docs/ps4/real_port_plan.md`](../ps4/real_port_plan.md).

## What the harness renders

Eight screen presets covering the shipped UI flow, split into 44 frames (8
primary frames and 36 component frames):

| Screen preset | Frames | Primary layout | Composition / documented overrides |
| --- | --- | --- | --- |
| `title` | 5 | `WB_Title` | Primary hides `Root/VerticalBox_1/Overlay_Issue` and `Root/Box_StreamGuide` (Collapsed override); components `WB_Title_Logo`, `WB_Credits`, `WB_DifficultySelect`, `WB_DifficultyCard` |
| `menus` | 7 | `WB_GameMenu` | Components `WB_GameMenu_OpenButton`, `WB_GameMenu_QuitDialogue`, `WB_GameMenu_SoulButton`, `WB_TrickList`, `WB_TrickList_Card`, `WB_TrickList_RankPanel` |
| `settings` | 8 | `WB_Setting` | Components `WB_Setting_Confirm`, `WB_Setting_ChoiceButton`, `WB_Setting_ChoiceButtonLang`, `WB_Setting_OptionList`, `WB_Setting_OptionRow`, `WB_Setting_TabButton`, `WB_Setting_VolumeRow` |
| `pause` | 1 | `WB_GameMenu` | Documented alias of the game-menu layout; primary frame pixels are byte-identical to `menus` |
| `bar_hud` | 9 | `WB_MainGame` | Primary composes `WB_MainGame_Board` as a full-viewport child of `CanvasPanel_0`; components `WB_MainGame`, `WB_MainGame_Board`, `WB_MainGame_Board_Back`, `WB_MainGame_Board_Drink`, `WB_MainGame_Board_Score`, `WB_MainGame_CurrentFamRule`, `WB_MainGame_RountTurnCount`, `WB_Coin` |
| `search` | 7 | `WB_SearchMode` | Primary composes `WB_SearchLevelRoundBanner` and then `WB_InteractInputButton` (with `CanvasPanel_24/Overlay_31` Visible override). Components `WB_InteractInputButton`, `WB_SearchLevelRoundBanner`, `WB_ItemGet`, `WB_RewardAcceptDialogue`, `WB_SoulTrickHelpDialog`, `WB_GlassLabel` |
| `result` | 6 | `WB_SoulResult` | Components `WB_SoulTrickResult`, `WB_MainGame_DrinkResult`, `WB_MainGame_DrinkResult_Number`, `WB_CoinFlipResult`, `WB_SoulResult_SoulIcon` |
| `language_select` | 1 | `WB_LanguageSelect` | Primary only |

`--list-screens` and `--list-frames` print the deterministic catalog
(frame ids, roles, layouts). Primary frames use the screen id as `frame_id`;
component frames use `<screen>__<component>` (for example
`bar_hud__board`, `settings__volume_row`, `search__interact_input_button`).
Every frame records the `umg_animations_static_pose` residual-gap note: UMG
animation timelines are not evaluated and the static cooked pose is rendered.

## Inputs and provenance

The harness reads only committed layout/font metadata from the repo and the
original extracted payloads from the local cache (never committed):

| Input | Location | Role |
| --- | --- | --- |
| UI layout bundle | `analysis/ui/runtime/ui_layouts_bundle.json` | Extracted widget layouts (17 screens, 93 manifest textures, inline texts, slots, brushes) |
| Font manifest | `data/ui/font_manifest.json` | 17 original font faces, 5 composite roles (`main`, `heading`, `accent`, `prompt`, `emphasis`), 17 wrapper faces, ordered fallback stacks for 15 UI languages |
| Extracted textures | `C:\dgps4-cache\analysis\textures` (override `--texture-root`) | Converted original PNGs referenced by `assets.textures[*].source_converted_filename` |
| Extracted fonts | `C:\dgps4-cache\analysis\fonts` (override `--font-root`) | Converted original font payloads referenced by `faces[*].source_payload` |
| Shipping game | `C:\dgps4-cache\original` | Source of all extracted data; never copied into the repo |

At load time the harness verifies provenance before drawing:

- Each texture used must exist under `--texture-root`, decode to a valid RGBA
  image with the manifest width/height, and match the manifest `sha256`. A
  mismatch or missing file is an `error` issue (no placeholder drawing).
- Each font face loaded must exist under `--font-root` and match both
  `bytes` and `sha256` from `data/ui/font_manifest.json`. A mismatch or missing
  file is an `error` issue (no 5x7 bitmap fallback in asset mode).
- The screen-tree JSON lists `textures_used` and `fonts_used` with the
  manifest hashes, actual hashes, dimensions/bytes and the nodes that used
  them.

Local extraction commands used to populate the cache (outside the repo):

```powershell
# in C:\dgps4-a48
python bin\ps4-fetch.py ensure

# textures (Oodle DLL is downloaded/built by the tool; .NET 10 SDK required)
python tools\textures\extract_textures.py --ensure-deps
python tools\textures\extract_textures.py
python tools\textures\extract_textures.py --verify-only

# fonts (freetype-py 2.5.1 + fonttools 4.69.1)
python -m pip install freetype-py fonttools
python tools\fonts\font_inventory.py `
  --oodle-dll C:\dgps4-cache\tools\oodle\oodle-data-shared.dll `
  --out-dir C:\dgps4-cache\analysis\fonts `
  --inventory C:\Users\RDP\AppData\Local\Temp\opencode\font_inventory_p69.json
```

Observed extraction results (p69 run):

- Textures: `textures=1138 extracted=1128 skipped=10 failed=0 png_files=4264
  bytes=379519616`; Oodle DLL sha256
  `cba19529d0a3b5ec9c630e95652af01e123ae29a34a8a5f7507f5bcf23d9e82b`.
  Note: the tool copies a full-run inventory over
  `analysis/textures/texture_inventory.json`; p69 deliberately left that
  tracked file unmodified (restored after extraction).
- Fonts (`font_inventory.py` exit 0; inventory written outside the repo to
  `C:\Users\RDP\AppData\Local\Temp\opencode\font_inventory_p69.json`,
  860,379 bytes, sha256
  `15283fe01c799b0b3587a65b26d197c473e1e0bb85039a5b2063d7b317a8b4f4`):
  48 font files (32 pak `.ufont`, 15 pak `.ttf/.otf`, 1 loose), 32/32
  `.ufont` wrappers valid, fontTools parse 48/48, FreeType load 48/48,
  render 48/48, 0 IoStore or loose-file embedded sfnt candidates; 32 converted
  files under `C:\dgps4-cache\analysis\fonts\converted`. All 17 manifest
  faces in `data/ui/font_manifest.json` exist in that converted tree and
  their sha256 and byte lengths match (17/17).

## Build

Standalone host build (Ninja + MinGW g++ 14.2.0, CMake 3.31.6, no d04
renderer dependency):

```powershell
cmake -S src/ui -B build/ui-host -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_CXX_COMPILER=g++ -DDG_UI_WITH_D04_RENDERER=OFF
cmake --build build/ui-host -j 8
```

Artifacts: `build/ui-host/bin/dg_ui_host_harness.exe` and
`build/ui-host/bin/dg_ui_tests.exe`.

## CLI usage

```text
dg_ui_host_harness [--repo <dir>] [--out-dir <dir>] [--format png|ppm]
       [--width <px>] [--height <px>] [--lang <locale>]
       [--texture-root <dir>] [--font-root <dir>]
       [--screen <id>[,<id>...]] [--screens a,b,c] [--no-components]
       [--manifest <file>] [--list-screens] [--list-frames] [--allow-errors]
```

Defaults: `--repo` = build repo root, `--out-dir` =
`C:/dgps4-cache/analysis/ui_harness`, `--format png`, `--width 960`,
`--height 540`, `--lang en`, `--texture-root C:/dgps4-cache/analysis/textures`,
`--font-root C:/dgps4-cache/analysis/fonts`. `--screen` and `--screens` both
accept a comma-separated screen id list (`--screen` may be repeated). Use
`--no-components` to render primary frames only. `--allow-errors` lets a run
produce output and still exit 0 when error issues exist (the manifest `pass`
flags and issue counts still report the failures); without it any error
issue makes the run exit non-zero.

For each frame the harness writes:

- `<frame_id>.png` (default) or `<frame_id>.ppm` (P6 binary RGB, header
  `P6\n<w> <h>\n255\n`) — the 960x540 PNG is 2,074,375 bytes, the PPM is
  1,555,215 bytes;
- `<frame_id>.tree.json` — deterministic screen-tree JSON;
- `manifest.json` (or the path given with `--manifest`) — deterministic run
  manifest `dgps4.host_ui_harness.manifest/1`.

Typical runs:

```powershell
# default 44-frame PNG run
.\build\ui-host\bin\dg_ui_host_harness.exe --repo . `
  --out-dir C:\Users\RDP\AppData\Local\Temp\opencode\p69_run

# primary-only PPM set committed under docs/artifacts/ui_harness
.\build\ui-host\bin\dg_ui_host_harness.exe --repo . `
  --out-dir docs\artifacts\ui_harness --format ppm --no-components `
  --screens title,menus,settings,pause,bar_hud,search,result,language_select
```

## Architecture

| Path | Role |
| --- | --- |
| `src/ui/runtime/ui_sha256.h` | Self-contained SHA-256 + file reader used for texture/font hash verification |
| `src/ui/png_writer.cpp/.h` | Deterministic RGBA8 PNG writer (zlib stored deflate blocks, CRC32/Adler32, no external dependencies) |
| `src/ui/software_quad_sink.cpp/.h` | Host `SoftwareQuadSink` implementing `RenderSink`: RGBA texture upload, bilinear sampling, tint/alpha blending, PPM writer |
| `src/ui/render_sink.h` | Added RGBA texture creation/upload extension (`create_rgba_texture`) kept non-pure/default so existing sinks stay compatible |
| `src/ui/runtime/ui_assets.cpp/.h` | `UiAssetLibrary`: committed texture manifest load, UE path normalization, brush resource resolution (Texture2D / PaperSprite→related Texture2D / Unsupported), PNG decode, dimension+sha256 verification, per-path texture cache |
| `src/ui/runtime/ui_fonts.cpp/.h` | `UiFontLibrary`: committed font manifest load, `FName`/typeface + language → ordered `FontStack`, sha256-verified face loading, per-stack `TextRenderer`/atlas, wrapper/composite/fallback resolution |
| `src/ui/runtime/ui_screen_runtime.cpp/.h` | `set_font_library()` text measurement/rendering through real stacks, `append_template_child(..., fill_root_slot)` full-screen composition, visibility overrides |
| `src/ui/runtime/ui_screen_renderer.cpp/.h` | Asset mode behind `RenderOptions::assets`: textured quads, tint-only fills, real font glyphs, BackgroundBlur no-op recording, PaperSprite/slider approximations, unsupported brush skipping, strict issue/stat accounting |
| `src/ui/runtime/ui_screen_tree.cpp/.h` | Deterministic screen-tree JSON (`dgps4.host_ui_harness.screen_tree/1`): layout model, per-node rects/visibility/brushes/text/fonts, texture/font provenance, render stats/issues, FNV-1a frame hash |
| `src/ui/runtime/ui_harness.cpp/.h` | Screen/frame preset catalog, visibility overrides, composition specs, per-frame pipeline, manifest JSON, residual-gap notes |
| `src/ui/demo/host_ui_harness.cpp` | CLI executable `dg_ui_host_harness` |
| `src/ui/tests/test_ui_harness.cpp` | 13 p69 unit tests registered in `dg_ui_tests` |
| `tools/ci/audit_repo.py` | Allowlist entries (pinned sha256/size) for the 8 committed PPM sample frames |
| `docs/artifacts/ui_harness/` | Committed primary-only 960x540 PPM sample set + `.tree.json` + `manifest.json` |

### Asset mode vs legacy mode

`RenderOptions::assets == nullptr` keeps the original r06 legacy rendering
path byte-identical (placeholder blocks and embedded 5x7 bitmap glyphs when
no font stack is loaded). `r06_title_golden.ppm` and its ctest comparisons
still pass unchanged.

`RenderOptions::assets != nullptr` (used by the harness and its tests)
enables asset mode:

- Brushes with a resolved Texture2D/PaperSprite texture draw the decoded
  original pixels; brushes with a tint but no resource draw a tint-only
  solid fill.
- Text draws through the real `UiFontLibrary` `FontStack`/`TextRenderer`
  for the node's `FName`/typeface and the requested `--lang`.
- Placeholder blocks are never drawn and the 5x7 bitmap fallback is never
  used. Missing textures, decode/hash failures, font load failures, missing
  glyphs and unsupported sinks are `error` issues and counted in
  `RenderStats` (`missing_texture_quads`, `font_errors`,
  `missing_glyph_count`, `bitmap_fallback_glyphs`, ...).
- Unconverted brush resource classes (`Material`, `MaterialInstanceConstant`,
  unresolved `PaperSprite`) are left undrawn and recorded as `unsupported`
  issues with the node path and resource path, never replaced by a
  placeholder.
- Documented approximations (`BackgroundBlur` no-op, slider solid primitive,
  PaperSprite via related Texture2D, DrawAs=Box stretched) are recorded as
  `approximation` issues and counted in `approximated_quads` /
  `background_blur_nodes`.
- A frame `pass`es when it rendered (`ok`), has zero `error` issues, zero
  placeholder quads and zero bitmap fallback glyphs. `unsupported` and
  `approximation` issues are declared residual gaps, not silent failures.

The strict-mode unit test drives the harness with a missing cache root and
verifies the failure is explicit: `text_blocks == 0`, `missing_texture_quads
> 0`, `font_errors > 0`, `unsupported_brush_quads > 0`, error issues recorded,
and no placeholder/fallback glyphs.

## Screen-tree JSON (`dgps4.host_ui_harness.screen_tree/1`)

Top-level keys: `schema`, `harness`, `screen`, `state`, `viewport`, `model`,
`manifests`, `textures_used`, `fonts_used`, `render`, `frame`, `focus`,
`nodes`.

- `screen`: `id`, `title`, `frame_id`, `frame_role`, `preset`,
  `layout_asset`, `composed_assets`, `language`, `notes`, `residual_gaps`
  (array of `{code, detail}`).
- `state`: `applied_overrides` (documented visibility overrides) and focus
  state.
- `viewport`: `width`, `height`, `scale_mode`, `design_width`,
  `design_height`, `scale`, `scale_x`, `scale_y`, `offset_x`, `offset_y`
  (default 1920x1080 design canvas fitted to the 960x540 viewport at scale
  0.5).
- `model`: layout model name, source asset, role/tier and node count.
- `textures_used`: per texture `runtime_path`, `ue_path`, `asset_name`,
  `asset_role`, `sha256`, `width`, `height`, `converted_bytes`, `source_file`
  (relative, no absolute paths), `decoded`, `hash_verified`, `decode_error`,
  `nodes` (paths that used it).
- `fonts_used`: per stack `stack_id`, `resolved_kind`, `resolved_role`,
  `requested_font_name`, `requested_typeface`, `requested_language`,
  `stack_key`, flags, `error`, `nodes`, and `slots` with `face_id`,
  `origin`, `load`, `loaded`, `hash_verified`, `source_payload`, `format`,
  `family`, `style`, `sha256_manifest`, `sha256_actual`, `bytes_manifest`,
  `bytes_actual`, `error`.
- `render`: `stats` (all `RenderStats` counters), `issue_counts`
  (`error`/`unsupported`/`approximation`) and `issues` (`severity`, `code`,
  `path`, `detail`, `brush_class`, `brush_ue_path`, `runtime_path`).
- `frame`: `file`, `format`, `width`, `height`, `bytes`, `fnv1a64`
  (FNV-1a 64-bit of the RGBA framebuffer), `draw_calls`.
- `nodes`: per node `index`, `path`, `name`, `class`, `kind`,
  `expanded_from`, `parent`, `depth`, `children`, `visibility`, `arranged`,
  `drawn`, `hit_testable`, `focused`, `rect_design`, `rect_screen`,
  `desired_size`, `effective_opacity`, `slot`, `brushes` (per-slot brush
  resolution status/reason/runtime path/hash), `font` (stack resolution) and
  `text` (cooked text, font size, alignment).

No timestamps, hostnames or absolute machine paths are written, so both PNG
and tree JSON are byte-identical across repeated runs and machines using the
same extracted payloads.

## Manifest JSON (`dgps4.host_ui_harness.manifest/1`)

Top-level: `schema`, `tool` (`dg_ui_host_harness`), `format`, `width`,
`height`, `language`, `frame_count`, `frames`. Each frame entry has
`frame_id`, `screen_id`, `frame_role`, `layout_asset`, `file`, `tree`, `ok`,
`pass`, `nodes`, `drawn`, `bytes`, `fnv1a64`, `draw_calls`, `stats` and
`issue_counts`.

## Committed sample frames and repo hygiene

A primary-only 960x540 PPM set (8 frames, 44-frame coverage exercised by the
tests at runtime with PNG) is committed under `docs/artifacts/ui_harness/`
with `<screen>.ppm`, `<screen>.tree.json` and `manifest.json` (17 files,
13,632,699 bytes). The PNG default output is verified at test/runtime level
but `.png` files are forbidden by the repo delivery/hygiene rules, so the
committed byte-exact sample captures use PPM (`.gitattributes` marks `*.ppm
-text`; `.gitignore` ignores `*.ppm` so the files are force-added).

Repository hygiene: the 8 PPM files are allowlisted by exact sha256 and size
in `tools/ci/audit_repo.py` (`ALLOWED_FIXTURES`, with reason and generator
command); `tools/ci/test_audit_repo.py` expects 36 current allowlisted
fixtures. `python tools/ci/audit_repo.py --root . --skip-history` passes
(`RESULT: PASS (exit 0)`, 0 forbidden artifacts, 0 hash failures, 37
allowlist entries).

The test `p69 committed sample frames match regenerated primary frames`
regenerates all 8 primary frames from the extracted cache and requires
byte-identical PPM frames, LF-normalized tree JSON and manifest statistics;
it skips with a note only when the local texture/font cache is absent.

| Screen | Layout | Nodes | Drawn | Draw calls | Textured quads | Tint quads | Text blocks | Text quads | Issues unsup/approx | RGBA FNV-1a64 | PPM sha256 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `title` | `WB_Title` | 73 | 43 | 100 | 10 | 1 | 10 | 90 | 1 / 0 | `0xDD396A6F2EC6D6A8` | `8cbe04a695def091c8e77463669b87e481d7a96d2bfa40d6f536904dde74813c` |
| `menus` | `WB_GameMenu` | 112 | 100 | 433 | 18 | 3 | 28 | 246 | 0 / 2 | `0x62E654A48D7A59B3` | `ea1f36188928ec0da9f1e9b617fc8ca0d1e195553d900d7ed8a55b0083b73f95` |
| `settings` | `WB_Setting` | 191 | 126 | 255 | 20 | 7 | 44 | 228 | 0 / 4 | `0x5A6B031B11D59877` | `9d1e89b076a5ef3afac53b935b2fea23b16fc0c4ba34f655c8b9e28404f84a2a` |
| `pause` | `WB_GameMenu` | 112 | 100 | 433 | 18 | 3 | 28 | 246 | 0 / 2 | `0x62E654A48D7A59B3` | `ea1f36188928ec0da9f1e9b617fc8ca0d1e195553d900d7ed8a55b0083b73f95` |
| `bar_hud` | `WB_MainGame` | 88 | 58 | 62 | 10 | 0 | 10 | 52 | 0 / 0 | `0xF0B72E27D5F99E6F` | `5ba93d809814c38e197082c8958794862664bff2e80e469004a1bcf939b64cdb` |
| `search` | `WB_SearchMode` | 36 | 20 | 32 | 4 | 0 | 4 | 28 | 0 / 0 | `0x9DB61D2F369283DA` | `2f0abd725ca900871a583a1006a3101ac3e4235cbdd335894abe314cdcc2c582` |
| `result` | `WB_SoulResult` | 63 | 49 | 89 | 6 | 1 | 12 | 82 | 0 / 1 | `0xC3A93144E91518A9` | `928b59daf17bb3196271f5faeae69248b02624d220e7deca2e63bfe651a2467d` |
| `language_select` | `WB_LanguageSelect` | 9 | 9 | 9 | 1 | 1 | 1 | 7 | 1 / 0 | `0x4C6B952FB04464F3` | `6c728365847fdaa012e183c5c13d576ea5b9a1efd1aeb4cbd5f2813f7d6f822f` |

All 8 primary frames: `placeholder_quads=0`, `bitmap_fallback_glyphs=0`,
`missing_glyph_count=0`, `missing_texture_quads=0`, `font_errors=0`, 0
`error` issues. `pause.ppm` is byte-identical to `menus.ppm` (documented
alias).

Full 44-frame run totals (PNG, 960x540, `en`): 44/44 frames `pass=1`; 33
unique decoded textures used (all `hash_verified=true`); 17 unique font faces
loaded (all `hash_verified=true`, 5 resolved stacks:
`role:main:en`, `role:heading:en`, `wrapper:Amarante-Regular_Font`,
`wrapper:MiSans-Demibold_Font`, `wrapper:promptfont_Font`); aggregate stats
`nodes_visited=944`, `textured_quads=168`, `tint_only_quads=34`,
`solid_quads=29`, `text_blocks=223`, `text_quads=1656`,
`unsupported_brush_quads=2`, `approximated_quads=5`,
`background_blur_nodes=8`, `placeholder_quads=0`,
`missing_texture_quads=0`, `bitmap_fallback_glyphs=0`, `font_errors=0`; 89
output files (44 frames + 44 trees + manifest), 0 differing files across two
runs.

## Verification

Commands and observed results (from `C:\dgps4-a48\repo`):

```powershell
cmake --build build/ui-host -j 8
.\build\ui-host\bin\dg_ui_tests.exe --out-dir <tmp>\ui_tests
# dg_ui_tests: passed=67 failed=0 skipped=0 total=67 (13 are p69 tests)

ctest --test-dir build/ui-host -C Release --output-on-failure
# 5/5 passed: dg_ui_tests, dg_ui_render_sample, dg_ui_sample_ppm_check,
# dg_ui_title_golden_ppm_check, dg_ui_title_golden_match

.\build\ui-host\bin\dg_ui_host_harness.exe --repo . --out-dir <tmp>\p69_final_run
# frames=44 manifest=...\manifest.json passed=1, elapsed ~3.7s
```

Cross-checks performed on the run output:

- Independent Python PNG parser (chunk CRC32 + zlib inflate) decoded all 8
  primary PNGs at 960x540 RGBA8; every pixel is opaque; the RGB channels are
  byte-identical to the matching PPM (`png==ppm` for all 8 screens).
- Two full 44-frame PNG runs produced 89 files with 0 differing files
  (byte-identical PNGs, trees and manifests).
- `dg_ui_host_harness --list-screens` reports 8 screens / 44 frames.
- `python tools\ci\audit_repo.py --root . --skip-history` → `RESULT: PASS
  (exit 0)`.
- `python -m unittest tools.ci.test_audit_repo`: 18/19 tests pass, including
  `test_allowlisted_fixtures_hash_and_size` (36 current fixtures). The single
  failure is the pre-existing `test_cli_working_tree_clean`, which asserts
  `board_tasks == 140` while the shared board now has 225 tasks; it is
  unrelated to p69 and was left untouched.

p69 tests in `src/ui/tests/test_ui_harness.cpp`:

1. `p69 harness presets cover the eight listed screens deterministically`
2. `p69 screen tree number formatting is deterministic and trimmed`
3. `p69 asset library loads texture manifest and resolves brush classes`
4. `p69 asset library verifies texture sha256 and missing files`
5. `p69 font library resolves FName typeface and language stacks`
6. `p69 software quad sink uploads and bilinearly samples RGBA textures`
7. `p69 png writer encodes deterministic valid RGBA frames` (chunk CRCs,
   Adler32, 3x2 RGBA pixels, write/read roundtrip through `UiAssetLibrary`'s
   independent stb_image decode with sha256 verification)
8. `p69 harness renders title with real assets PNG and screen-tree JSON`
9. `p69 harness strict asset mode fails without placeholders when cache is
   missing`
10. `p69 harness renders every primary screen deterministically from real
    assets`
11. `p69 harness component frames render with documented approximations`
12. `p69 committed sample frames match regenerated primary frames`
13. `p69 harness manifest JSON is schema-stable and deterministic`

## Residual gaps and unsupported resources

The harness deliberately reports unresolved real-engine features instead of
inventing substitutes. Issues observed in the 44-frame set (all frames still
`pass=1`, zero `error` issues):

| Severity / code | Count (frames) | Nodes | Status / evidence |
| --- | --- | --- | --- |
| `unsupported` / `material_not_converted` | 1 (1) | `title`: `Root/Movie` | Brush `M_EventScript` is an unconverted Material (video/source brush). Node is visible and painted, brush left undrawn; no placeholder. The title movie is `T_PRERENDER_TITLE.mp4` per p22/p44 evidence; video playback is out of scope for this host harness |
| `unsupported` / `material_instance_not_converted` | 1 (1) | `language_select`: `Root/Fam` | Brush `MI_Boot_Fam_ChromaKey` is an unconverted MaterialInstanceConstant; left undrawn |
| `approximation` / `background_blur_not_simulated` | 8 (8) | `menus`, `pause`, `settings`, `result`, `menus__trick_list`, `result__soul_trick`, `title__credits`, `title__difficulty_select` (`BackgroundBlur` nodes) | Recorded as no-op; blur is not simulated by `SoftwareQuadSink` |
| `approximation` / `paper_sprite_related_texture` | 4 (3) | `menus`/`pause`: `Root/PanelOverlay/Content/GlassIcon`; `title__difficulty_select`: `WB_GameOver_Gauge/Overlay_Icon/Icon` and `Icon_Outline` | Unconverted PaperSprite drawn through its related converted Texture2D (`role=paper_sprite_texture`) |
| `approximation` / `slider_solid_primitive` | 5 (3) | `settings`: `Row_LookSensitivity`, `Row_SearchFieldOfView`, `Row_SearchMoveSpeed` sliders; `settings__volume_row`: `Slider`; `title__credits`: `ScrollBar` | Drawn as the documented solid slider primitive |
| `approximation` / `brush_draw_as_stretched` | 0 in the current 44-frame set | Any brush with `DrawAs=Box`/`Border` | When present, drawn stretched to the widget rect without 9-slice margins and recorded as an approximation; not triggered by the current 44 frames |

Other documented residual gaps (recorded in screen-tree `residual_gaps`):

- `umg_animations_static_pose` (all frames): UMG animation timelines are not
  played; the static cooked pose is rendered.
- `bar_hud_runtime_values`: round/turn, level/XP, fam rule, coin and drink
  board scores are runtime-bound (`BCS_MainGameSubsystem` / `DrinkData`);
  cooked defaults are rendered.
- `bar_hud_layout_autosize_clipping`: the r06 layout engine measures the
  auto-size `CanvasPanelSlot` of the expanded custom widget
  `WB_MainGame_RountTurnCount` at 1000 px wide; anchored at `x=1.0` with
  `offset.left=-50` its design rect spans `x=1870..2870` and the right-
  anchored round/turn text is clipped at the 1920 px design edge (tree node
  `CanvasPanel_0/RoundTurnCount`, `rect_design=[1870,180,1000,164]`). Layout
  measurement fidelity belongs to the r06 layout runtime; the harness renders
  the runtime layout as-is.
- `result__drink` / `WB_MainGame_DrinkResult`: cooked default brush is empty
  and the runtime assigns `SetBrushFromTexture(Drinks[dim].Icon)` per p44
  evidence, so the component frame draws text only (11/43 nodes, 0 draw
  calls). Primary `result` (`WB_SoulResult`) is unaffected.
- `WB_SearchMode` children are cooked `Collapsed` (p44 evidence: spawned by
  `BP_Player_Search` with `WB_Coin` and `WB_MainGame_DialogueText` collapsed).
  The harness applies documented `Visible` overrides: `search` primary shows
  composed `WB_SearchLevelRoundBanner` and `WB_InteractInputButton` with
  `CanvasPanel_24/Overlay_31=Visible`; `search__interact_input_button` shows
  `CanvasPanel_24/Overlay_31=Visible`; `WB_MainGame_DialogueText` remains
  `Collapsed`.
- `title` primary overrides `Root/VerticalBox_1/Overlay_Issue` and
  `Root/Box_StreamGuide` to `Collapsed` (documented harness state; recorded
  in `state.applied_overrides`).
- `menus__quit_dialogue`, `search__glass_label` and `result__drink` have
  zero draw calls because their cooked state is Collapsed/empty; they are
  valid cooked component states, not failures.
- Screens not in the 8 presets (boot, story/dialogue, choice, game over,
  engine common, etc. in the 17-screen layout bundle) are covered by the
  layout inventory/runtime tests but not exposed as harness presets yet.

## PS4 and integration notes

- This harness is host-only CPU rendering (`SoftwareQuadSink`). It does not
  claim PS4 console output; GNM/Orbis rendering is `p22`'s scope, and the
  screen-tree JSON/stat/issue contract is the input for console parity
  checks.
- Only the 8 primary screens are committed as sample artifacts; the 36
  component frames are rendered and validated at runtime (unit tests run all
  44 frames at a small viewport and the 8 primaries at 960x540), keeping the
  delivery under the 20 MB branch budget.
- Sample frames were rendered with `--lang en`; the font library resolves
  all 15 manifest languages and its stack/fallback behavior is unit-tested,
  but non-`en` localized frames have not been captured yet.
- For screenshot parity tooling (`tools/parity/imgdiff.py`, p52/agent-29)
  the harness can emit 1280x720 PNG frames with `--width 1280 --height 720
  --format png`.
