# r06 — Data-driven UI screen/layout runtime

Status: implemented on `agent-57/r06` (host-verified). Source lives in
`src/ui/runtime/` and compiles into the existing `dg_ui` static library, so it
is available to the host `SoftwareQuadSink`/text demos today and to a future PS4
`RenderSink` backend without changing the model, layout, focus or input code.

## Components

| File(s) | Responsibility |
| --- | --- |
| `ui_json.h/.cpp` | Small self-contained JSON parser (UTF-8 BOM, `\uXXXX` surrogate pairs, depth limit) with no third-party dependency. |
| `ui_types.h`, `ui_parse.h/.cpp` | Value types (`UIRect`, `Color`, `Brush`, `SlotData`, `TextSpec`, `VisibilityBinding`, `WidgetKind`) and tolerant parsers for UE-style FText, brushes, slots, margins and enums. |
| `ui_model.h/.cpp` | Flat pre-order `ScreenModel` of `WidgetNode`s with stable paths, plus the synthetic `dgps4.ui_screen/1` JSON loader. |
| `ui_layout_engine.h/.cpp` | Deterministic design-space layout engine and `ViewTransform` (`Fit` letterbox / `Stretch`). |
| `ui_screen_runtime.h/.cpp` | Stateful runtime: visibility/state bindings, layout refresh, paint order, focus/hover/press, geometric + override navigation, hit testing, pointer click bubbling, runtime text/switcher overrides. |
| `ui_screen_renderer.h/.cpp` | Draws a runtime through `RenderSink::draw_textured_quad`; text via d05 `TextRenderer`; solid/placeholder brush quads; focus outline; `RenderStats`. |
| `ui_catalog.h/.cpp` | `WidgetCatalog` over committed e06 data (`analysis/ui/layouts/index.json`, `screens.json`, `widgets/**`) and b06 inventory (`analysis/ui/widget_inventory.json`), plus `LocalizationStore` over `analysis/gameplay/extracted/text/DA_LocalizeTextData_{UI,System}.json`. |
| `ui_extracted.cpp` | Instantiates an extracted layout as a `ScreenModel`, expands embedded `UserWidget` classes from their own extracted documents, merges inherited properties and resolves FText. |
| `src/ui/demo/screen_demo.cpp` | `dg_ui_screen_demo` CLI: loads any extracted screen/asset, prints node tree/stats, writes a PPM. |
| `src/ui/tests/test_ui_runtime.cpp` | 10 synthetic screen tests (JSON, schema errors, layout, bindings, focus, pointer, text measure/wrap, renderer pixels/placeholders). |
| `src/ui/tests/test_ui_extracted_screen.cpp` | 4 catalog/extracted-screen tests including WB_Title structure, localization, focus/pointer and deterministic golden render. |

No original game binaries, textures, fonts or audio are read or committed; the
runtime consumes only the derived JSON already committed by b06/e06 and the
API of the d05 `RenderSink`/`TextRenderer`.

## Synthetic screen format (`dgps4.ui_screen/1`)

```json
{
  "schema": "dgps4.ui_screen/1",
  "name": "menu",
  "design_size": [1920, 1080],
  "state": {"music_volume": 0.5},
  "root": {
    "type": "CanvasPanel",
    "name": "Root",
    "visibility": "SelfHitTestInvisible",
    "children": [
      {
        "type": "Button", "name": "Play", "focusable": true,
        "on_click": "start_game",
        "nav": {"down": "Root/Options"},
        "slot": {"class": "CanvasPanelSlot",
                 "anchors": [0, 0, 0, 0], "offsets": [760, 580, 400, 70],
                 "alignment": [0, 0]},
        "children": [
          {"type": "TextBlock", "name": "Label", "text": "Play",
           "font_size": 24, "justify": "center",
           "slot": {"class": "ButtonSlot", "horizontal_alignment": "Center",
                    "vertical_alignment": "Center"}}
        ]
      }
    ]
  }
}
```

Supported node keys: `type` (or `class`), `name`, `slot`, `visibility`,
`opacity`, `clip`, `text`, `font_size`, `color`, `justify`, `wrap`, `wrap_at`,
`line_height`, `brush`/`background`, `tint`, `image_size`, `padding`,
`width_override`, `height_override`, `size` (Spacer), `user_scale`, `stretch`,
`stretch_direction` (ScaleBox), `active_index` (WidgetSwitcher), `percent`
(ProgressBar), `value`/`bar_color`/`handle_color` (Slider), `slot_padding`
(UniformGridPanel), `blur`/`strength`/`blur_strength` (BackgroundBlur),
`focusable`, `nav`, `on_click`, `brushes` (`normal`/`background`, `hovered`/
`fill`, `pressed`, `disabled` or a direct brush), `style`, `text_colors`
(`default`/`navigated`), `visible_when`, `children`. Unknown synthetic types,
malformed `children`, non-numeric `opacity`, bad `tint`/`justify` and unknown
`visible_when` objects fail the load and leave the previous runtime intact.

`slot.class` selects the slot rule: `CanvasPanelSlot` (`layout_data` or direct
`anchors` array/object, `offsets` array/object, `alignment`, `auto_size`,
`z_order`), box slots (`size` = `{rule:"Fill", value:n}` or number,
`horizontal_alignment`/`vertical_alignment`, `padding`), `GridSlot`
(`row`/`column`/`layer`), `UniformGridSlot`, `OverlaySlot`, `ScaleBoxSlot`,
`SizeBoxSlot`, `BorderSlot`, `WidgetSwitcherSlot`. Missing slots default to
Fill on boxes and Center on Buttons.

`visible_when` accepts `"var"` (true test), `"!var"` (false test) or
`{"var": "...", "eq": bool|number|string|null}`. State is supplied via
`set_state(name, StateValue)`, seeded from the screen-level `state` map.

## Extracted screen pipeline

`WidgetCatalog::load_repo(repo_root)` reads the e06 index/screens, the b06
inventory and the UI/System localization tables. Confirmed counts in this
tree: **101 packages**, **16 screen groups**, **1,028 widget nodes** across
**58 distinct source classes**, localization tables **UI = 172 entries** and
**System = 33 entries**.

`instantiate_extracted_widget(catalog, asset, options, &model, &err)`:

1. Reads the cached widget JSON (`analysis/ui/layouts/widgets/...`) and creates
   flat `WidgetNode`s with paths derived from the widget tree.
2. Maps native classes to `WidgetKind` (see coverage below). Buttons default to
   `focusable = true`.
3. Parses slots, visibility (`ESlateVisibility::*`), opacity, render transform
   (stored, not applied), text/FText, font, style/border/button brushes,
   padding, SizeBox overrides, ScaleBox stretch, progress/slider values and
   `BackgroundBlur` strength from the serialized properties.
4. Expands nested `UserWidget` classes (`*_C`, `WB_*`) by loading the embedded
   document recursively (depth limit 8, node limit 2048). The merged node keeps
   the outer instance's path/name/class/slot/visibility, combines outer and
   inner visibility (`Collapsed > Hidden > HitTestInvisible >
   SelfHitTestInvisible > Visible`), multiplies opacity, inherits `on_click`,
   `visible_when` and nav overrides, and applies outer SizeBox overrides and
   button brushes; an outer FText is moved onto the first text-less TextBlock.
5. Resolves FText through `LocalizationStore` (`table`, `key`, `language`,
   fallback `en`), then `source_string`, `text`, `localized_string`,
   `culture_invariant_string`, `key`.

The only source class in the entire 101-package corpus that remains
`WidgetKind::Unknown` is `NiagaraUIWidget` (1 instance in `WB_CardBurnFX`); it
loads as a non-drawing node and leaves a layout warning only when left
unexpanded.

## Layout model

- Design space is the screen's `design_size` (default **1920x1080**).
- The screen root is laid out at `(0,0,design_w,design_h)`; its slot is ignored.
- Visibility bindings resolve first: false ⇒ treated as `Collapsed`. Layout
  flags are recomputed per node (`arranged`, `drawn`, `hit-testable`),
  including effective opacity and inherited clip rects.
- `Collapsed` excludes the subtree from layout; `Hidden` arranges the subtree
  but blocks drawing/hits; `HitTestInvisible` draws but blocks hits for self
  and children; `SelfHitTestInvisible` draws and permits child hits only;
  `Visible` draws and hits.
- `WidgetSwitcher` arranges/draws only the active child (`active_index`, or a
  runtime override via `set_switcher_index`).
- Container rules:
  - `CanvasPanel`: anchors `[min,max]`, offsets `[l,t,r,b]`, alignment, z-order
    sort; non-stretch axes use right/bottom as size unless `auto_size`.
  - `Overlay`: children fill the overlay rect, aligned per slot.
  - `VerticalBox`/`HorizontalBox`: sequential stacking with padding, Auto/Fill
    children.
  - `SizeBox`: explicit width/height overrides else desired child size, aligned.
  - `ScaleBox`: user scale/stretch mode/direction inside the slot rect.
  - `Border`: content padding applied to the child (default Fill/Fill).
  - `GridPanel`: per-column/row max desired cell sizes, span/layer slots.
  - `UniformGridPanel`: `cols = ceil(sqrt(n))`, rows = ceil(n/cols), fills the
    slot with equal cells and grid/slot padding.
  - `ScrollBox`: stacks children vertically and clips to the scroll rect
    (no scrolling offset yet).
  - Desired text size comes from `TextRenderer::measure` using the runtime
    `FontStack`; an empty `FontStack` measures zero glyphs/no quads (there is
    no synthetic 5x7 fallback font). Font sizes from UMG points are converted
    with `px = pt * 4/3`.
  - After the final widget rect is known, `BCS_FitTextBlock` nodes solve the
    recovered three-pass `BCS_FitTextBlock` scale-to-box grid
    (`src/ui/runtime/fit_text_block.*`, `docs/text/fit_textblock.md`) using the
    active culture (`ScreenRuntime::set_language`, initialized from
    `InstantiateOptions::language`) for `NoWrapPreferredLanguages` matching.
    Results are exposed in `LayoutResult::fits`.

`ViewTransform` maps design space to the viewport: `Fit` uses uniform
`scale = min(vw/dw, vh/dh)` centered with letterbox offsets; `Stretch` uses
independent `scale_x`/`scale_y`. Hit testing inverts the same transform.

## State, focus and input

- `set_state`, `clear_state`, `set_text`, `clear_text`, `set_switcher_index`
  and `refresh` recompute flags, layout, paint order and drop invalid transient
  focus/hover/press state.
- `focus_first()` picks the first focusable + hit-testable node in tree order.
  `move_focus(dir)` honors explicit `nav.{up,down,left,right}` paths first and
  otherwise picks the best candidate by geometric score
  `primary_distance + 2 * perpendicular_distance`, with deterministic tie
  breaks (perpendicular, primary, tree order). `activate()` clicks the focused
  node.
- Pointer APIs take viewport coordinates: `pointer_move` updates hover,
  `pointer_down` sets pressed/focus when focusable, `pointer_up` emits a click
  only when the same resolved node and button match. `hit_test` returns the
  topmost drawn/hit-testable node under the point, preferring visual/interactive
  nodes over layout-only panels (`CanvasPanel`, `Overlay`, boxes, `SizeBox`,
  `ScaleBox`, `GridPanel`, `UniformGridPanel`, `WidgetSwitcher`, `ScrollBox`,
  `Spacer`) so an empty full-screen overlay root does not mask buttons beneath
  it. Hits on child text/images bubble to the nearest ancestor that is
  focusable or has `on_click`.
- Clicks are recorded in `clicks()` (`ClickEvent{node, path, action, button}`)
  and `actions()` (`on_click` if present, otherwise the node path).

## Rendering

`ScreenRenderer` creates a 1x1 white texture in its constructor and destroys it
in its destructor. The caller clears the target before `render()` (RenderSink
has no clear command; `SoftwareQuadSink::clear` is host-only). It walks the
runtime paint order, respects per-node opacity and inherited clips, and draws:

- solid brush quads for Image/Border/Button backgrounds (Button uses
  Pressed/Hovered/Focused or Normal state);
- deterministic placeholder blocks for brushes with an image resource but no
  decoded texture: FNV-1a 64 of the resource path/name maps RGB into
  `[placeholder_min=0.25, placeholder_max=0.80]`, multiplied by brush tint,
  with alpha multiplied by `placeholder_alpha=0.35`;
- `ProgressBar` (dark background + fill by `percent`), `Slider` (bar + handle
  by `value`), `BackgroundBlur` (translucent black scrim of
  `clamp(strength/40, 0, 0.5)`);
- text through `TextRenderer::draw` with optional shadow, horizontal
  justification, wrapping (`wrap_at` or widget width for auto-wrap), FitTextBlock
  solved size/wrap/vertical alignment, line height, and Button
  default/navigated colors;
- focus outline as four edge quads in `0xFFD040FF`, thickness
  `max(1, 2 * max(scale_x, scale_y))`;
- `Unknown` nodes draw nothing.

`RenderStats` reports `nodes_visited`, `solid_quads`, `text_blocks`,
`text_quads`, `placeholder_quads` and `focus_outlines`.

Host font note: `ScreenRuntime::fonts()` starts empty and there is no
synthetic fallback font, so callers must load real sfnt faces. Tests and the
`dg_ui_screen_demo` default load the deterministic synthetic fixture face
`dg_fixture_primary.ttf` generated at build time by
`tools/text/gen_test_fixture_font.py` (used for the golden frame); the demo's
`--font-system` option loads a host system Latin font for visual inspection
instead.

`BCS_FitTextBlock` rendering uses the solved `scale_px` and wrap flag from
`LayoutResult::fits`: wrap passes wrap at `max(rect.w - 1, 0)`, pass 0/2
decisions follow the recovered solver, and vertical alignment maps the default
`FitVerticalAlignment = 2` to middle and `VAlign_Top` override to top (enum
mapping beyond the observed override is a documented hypothesis). If no
candidate fits, the renderer keeps the base font size wrapped to the box width
as a documented fallback hypothesis.

## Widget coverage vs gaps

Implemented kinds (18) and the extracted classes they cover:

| Kind | Extracted classes | Layout | Draw | Status / gaps |
| --- | --- | --- | --- | --- |
| CanvasPanel | `CanvasPanel` | anchors/offsets/alignment/z-order | no | complete for extracted layouts |
| Overlay | `Overlay` | fill + slot alignment | no | complete |
| HorizontalBox / VerticalBox | `HorizontalBox`, `VerticalBox` | Auto/Fill slots + padding | no | complete; no wrap panel |
| SizeBox | `SizeBox` | width/height override | no | complete |
| ScaleBox | `ScaleBox` | user scale / fit-fill / direction | no | complete |
| Border | `Border` | content padding | solid brush | no 9-slice/rounded brush |
| WidgetSwitcher | `WidgetSwitcher` | active child only | no | complete; runtime override supported |
| Button | `Button`, `UINavButtonBase`, embedded `WB_UINavButton_*` | single child slot | normal/hovered/pressed/disabled brush + text colors | click bindings not extracted (no `OnClicked` names in e06 JSON) |
| GridPanel | `GridPanel` | row/column spans | no | complete basic rules |
| UniformGridPanel | `UniformGridPanel` | cols/rows + padding | no | complete |
| ScrollBox | `ScrollBox` | stacks children + clip | no | no scroll offset/drag/wheel input |
| Image | `Image` | slot | brush/placeholder | textures are placeholders, not decoded images |
| TextBlock | `TextBlock`, `BCS_FitTextBlock`, `BCS_ButtonGuideGlyph` | measure/wrap; FitTextBlock three-pass scale-to-box | d05 text renderer | FitTextBlock uses recovered solver + properties (`docs/text/fit_textblock.md`); synthetic fixture fonts on host, no shipped game fonts loaded yet |
| Spacer | `Spacer` | explicit size or Fill | no | complete |
| ProgressBar | `ProgressBar` | slot | flat bar | percent parsed, extracted style percent not animated |
| Slider | `Slider` | slot | bar + handle | approximate look; value not driven by pointer drag |
| BackgroundBlur | `BackgroundBlur` | slot | translucent black scrim | not a real Gaussian blur |
| Unknown | `NiagaraUIWidget` (1 instance, `WB_CardBurnFX`) | slot only | no | needs a native/VFX fallback or explicit skip |

Other known gaps / evidence needed:

- **RenderTransform**: parsed and stored, not applied (rotation/scale/shear
  ignored until an animation/transform pass exists).
- **Animations**: e06 extracted 77 WidgetAnimations across 33 packages; they
  are not evaluated (state is explicit via `set_state`/API calls).
- **Textures/fonts**: no uasset/PNG decoding in this runtime; `Image` uses
  hash-colored placeholders and text uses `FontStack` (host synthetic fixture
  or system font; an empty stack draws no glyphs — there is no 5x7 fallback).
  Shipped font faces are a separate asset-pipeline task.
- **Button events/data binding**: e06 layout JSON omits bound function names;
  extracted buttons emit click events with empty `action` unless the game layer
  maps paths/state itself. `visible_when` bindings are runtime state, not UMG
  property bindings.
- **Scrolling/mouse capture/focus scopes**: ScrollBox offset, pointer drag,
  modal focus traps, gamepad repeat/timers and multi-touch are not implemented.
- **PS4 GPU path**: rendering goes through the abstract `RenderSink`; the PS4
  backend needs a concrete RenderSink implementation (d04 adapter exists for
  host `SoftwareQuadSink` checks). `BackgroundBlur`/`Slider`/`ProgressBar` are
  clean-room approximations pending original shader/look evidence.

## Tests, demo and golden frame

Host build/test (standalone `dg_ui`):

```powershell
pwsh scripts/build_ui_host.ps1 -BuildDir build/ui-host
ctest --test-dir build/ui-host --output-on-failure
```

The build compiles with 0 warnings under `-Wall -Wextra -Wpedantic`;
`dg_ui_tests` runs 63 cases (including the p35 `fit_text_block` and FitTextBlock
runtime/extracted tests) and CTest includes golden PPM dimension and byte-match
checks.

Screen demo:

```powershell
.\build\ui-host\bin\dg_ui_screen_demo.exe --screen WB_Title --print-nodes `
    --out build\ui-host\test_output\r06_title_check.ppm
.\build\ui-host\bin\dg_ui_screen_demo.exe --screen WB_Setting --lang ja
```

Golden artifact: `docs/artifacts/r06_title_golden.ppm` is the focused
`WB_Title` render at 960x540 with the deterministic synthetic fixture face
`dg_fixture_primary.ttf` (generated at build time; no 5x7 fallback).

- File: 1,555,215 bytes, P6 `960 540 255`
- Pixel buffer FNV-1a 64: `0xA95CEB0B0FC132B3`
- File bytes FNV-1a 64: `0x54D35454682F9D8D`
- SHA-256: `2e1625354b65037d7b965cd30ef47d909128097251b9762942c32a6dbeb3c433`
- Render stats: visited 54, solid_quads 17, text_blocks 12, text_quads 119,
  placeholders 14, focus_outlines 1, draw_calls 136
