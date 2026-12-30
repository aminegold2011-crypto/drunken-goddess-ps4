# WB_Title save/challenge state recovery (p18, agent-39 helper)

This slice recovers the original title-screen state rules from the lifted
`WB_Title` Blueprint pseudocode and records why the current p18 flow renderer
produces the same frame for `title_default` and `title_has_save`. It is a
data/tool/test/docs slice: no owner runtime file or committed screenshot is
modified.

## Artifacts

| Artifact | Purpose |
| --- | --- |
| `tools/ui/p18_agent39_title_state.py` | Deterministic extractor/validator for the WB_Title state rules, layout facts and bindings audit (`--write`, `--check`, optional `--pixels-dir`). |
| `analysis/ui/runtime/p18_agent39_title_state.json` | Machine-readable spec (42,685 bytes, sha256 `8618abfbc46c8d6ffcff2b9258ba69937261ce63839e279d0548e2ed71d494d5`, 18 checks). |
| `tests/ui/test_p18_agent39_title_state.py` | 14 unit tests: pinned artifact, rebuild determinism, rule/layout/binding assertions, optional re-measure of p02 captures via `DG_P02_SHOTS_DIR`. |

Input provenance is pinned in the JSON (sha256 of `analysis/ui/umg_bytecode_lift.json`,
`WB_Title.json` layout and `p18_flow_bindings.json`). The external p02 captures are
not committed; only derived measurements and their file sha256 are recorded.

## Recovered WB_Title rules

### 1. Continue button enabled state (confirmed)

`Construct` dispatches `WB_Title_C.ExecuteUbergraph_WB_Title(7348)`. In that
block (`L7348`, pseudocode index 540):

- index 551: `GetGameInstanceSubsystem(self, Class'BCS_PlayerProgressSubsystem')`
- index 553 (`L7541`): `DoesSaveDataExist()`
- index 555 (`L7583`): `Button_Continue.SetIsEnabled(CallFunc_DoesSaveDataExist_ReturnValue_1)`
- index 561 (`L7711`): `RefreshChallengeButton()`

`Clear SaveData` (indices 3-5) repeats the same rule after `DeleteSaveData()`:
`DoesSaveDataExist()` -> `Button_Continue.SetIsEnabled(...)` ->
`RefreshChallengeButton()`. The title's Delete Save Data button opens
`WB_Setting_Confirm_C` with request id `DeleteSaveData` (index 515); the
confirmed `DeleteSaveData` branch (around index 183) also calls
`DeleteSavedLanguage()` and `Clear SaveData()`.

Mapping: `has_save=true` -> enabled; `has_save=false` -> disabled.
These are the only two `SetIsEnabled` calls in the entire lifted `WB_Title`
package.

### 2. Challenge button / new badge (confirmed)

`RefreshChallengeButton()` (13 pseudocode lines, called from the construct
block and `Clear SaveData()`):

- `IsChallengeUnlocked()==true`:
  - `Button_Challenge.SetVisibility(4)` (`SelfHitTestInvisible`)
  - `IsChallengeNew()==true` -> `ChallengeNewBadge.SetVisibility(3)` (`HitTestInvisible`)
  - `IsChallengeNew()==false` -> `ChallengeNewBadge.SetVisibility(1)` (`Collapsed`)
- `IsChallengeUnlocked()==false`:
  - `Button_Challenge.SetVisibility(1)` (`Collapsed`)
  - `ChallengeNewBadge.SetVisibility(1)` (`Collapsed`)

The layout corroborates this: both `Button_Challenge` and `ChallengeNewBadge`
default to `ESlateVisibility::Collapsed`. Enum values follow `ESlateVisibility`
order: 0 Visible, 1 Collapsed, 2 Hidden, 3 HitTestInvisible,
4 SelfHitTestInvisible.

### 3. New Game confirmation guard (confirmed)

`ExecuteUbergraph_WB_Title` indices 169-177: `DoesSaveDataExist()` true opens
`WB_Setting_Confirm_C` with request id `NewGame` (`NewGameConfirmMessage`) and
returns; false opens `WB_DifficultySelect_C` directly.

### 4. Delete Save Data enabled state (NOT recovered)

No lifted `WB_Title` function calls `SetIsEnabled` on `Button_DeleteSaveGame`.
The layout's `Button Style` defines only Normal/Hovered/Pressed brushes
(`title03_Button_*`, no Disabled brush); `DisabledForeground` is specified
(`C0C0C0`, linear 0.5271), `TextDefaultColor` is `595959` (linear 0.1) and
`TextNavigatedColor` is `000000`. Therefore the `p02_description` claim that
Delete Save Data is disabled in `title_default` is not proven by the lifted
bytecode/layout and must stay explicitly unresolved until a native/runtime
probe (subsystem state or button enabled inspection) confirms it.

## Layout / style facts

- `Button_Continue` (`Root/VerticalBox_0/Button_Continue`, class
  `WB_UINavButton_UseImage_C`): `ComponentText` key `SYS_05BTN_TTL_010`,
  400x70 overrides, `bUseTextColor=true`, `TextDefaultColor` linear
  `(1.0, 0.0, 0.1022)` (= sRGB `FF005A`), `TextNavigatedColor` `FFFFFF`.
  Normal brush `Base_Button_Normal_`, Hovered `Base_Button_Hovered_`, Pressed
  `Base_Button_Pressed_`, Disabled `Base_Button_Normal_` with tint linear
  `(0.1, 0.1, 0.1)`, alpha 0.8 (`CC595959`). Foregrounds: Normal/Hovered/Pressed
  `FFFFFF`, Disabled `C0C0C0` (linear 0.5271).
- `Button_Challenge` (`Root/VerticalBox_0/Overlay_Challenge/Button_Challenge`):
  default `Collapsed`; same button style family as Continue.
- `ChallengeNewBadge` (`Root/VerticalBox_0/Overlay_Challenge/ChallengeNewBadge`,
  `TextBlock`): default `Collapsed`, text key `SYS_05BTN_MNU_030`, Font_Main
  Default 18.
- `Button_DeleteSaveGame` (`Root/Button_DeleteSaveGame`, class
  `WB_UINavButton_UseImage_C`): default `Visible`, text key `SYS_05BTN_TTL_070`,
  300x60 overrides, `title03_Button_*` brushes, foregrounds `00FFFF` /
  `C0C0C0`.

## p18 bindings audit and observed render gap

Committed `analysis/ui/runtime/p18_flow_bindings.json` has 28 scenarios:

- `title_default` and `title_has_save` differ only in `has_save` (`false` vs
  `true`); both set `challenge_unlocked=false` and focus `Button_NewGame`.
  The spec projects:
  - `title_default`: `set_enabled(Button_Continue, false)`,
    `set_visibility(Button_Challenge, 1)`,
    `set_visibility(ChallengeNewBadge, 1)`
  - `title_has_save`: `set_enabled(Button_Continue, true)`,
    `set_visibility(Button_Challenge, 1)`,
    `set_visibility(ChallengeNewBadge, 1)`
- No scenario sets `challenge_unlocked=true`; the unlocked branch of
  `RefreshChallengeButton` is never exercised.
- No `challenge_new` state exists in `initial_state` or scenarios, so the
  `IsChallengeNew()` branch (badge 3 vs 1) cannot be driven.
- Scenario steps contain no state-effect ops (`set_enabled`, visibility, brush
  or color) targeting `Button_Continue`, `Button_Challenge` or
  `ChallengeNewBadge`; `set_state` only stores values. The current runtime
  `apply_op` vocabulary has no `set_enabled` and `WidgetNode` has no enabled
  flag; the renderer never selects `brush_disabled`.
- `flow_09.yes` (settings confirm yes for delete_save) clears `has_save` and
  `has_challenge_save` and pops the confirm layer, but nothing re-applies the
  title's Continue enabled / challenge visibility rules afterwards.

Measured with the built `dg_ui_real_flow_demo` on 47c1626 (real bundle + font
atlas from the shared asset cache):

```
dg_ui_real_flow_demo --scenario title_default|title_has_save --repo C:/dgps4-a39/repo \
  --pack-dir C:/dgps4-cache/bundle --pages-dir C:/dgps4-cache/analysis/fonts/atlas \
  --width 960 --height 540 --out <tmp>.png --json <tmp>.json
```

Both scenarios report `visited=54 texture_quads=12 solid_quads=0
glyph_quads=119 text_blocks=12 focus_outlines=0 placeholders=0 unresolved=0
video_brushes=1 material=0 sprite=0` and the identical frame hash
`fnv1a64=0xCBEC7AA0624A2798` at 960x540 (identical `0x7F734CF4077266D5` at the
default 1920x1080). This is the concrete regression the recovered rules explain.

## p02 pixel evidence (Continue label)

Measured on the two external p02 captures referenced by the bindings (region
x 440-524, y 344-366, red-ish pixels `r > g + 25 and r > 70`):

| Capture | sha256 | red px | peak RGB | peak xy |
| --- | --- | --- | --- | --- |
| `006_video_05.png` (no save) | `7ceabb62...3dd3` | 274 | `(141, 24, 67)` | (477, 351) |
| `139_title_after_save_b.png` (has save) | `85575c7d...b002` | 275 | `(255, 0, 90)` | (501, 359) |

The enabled peak `(255, 0, 90)` is exactly sRGB8 of the stored linear
`(1.0, 0.0, 0.1022)` (`FF005A`). The disabled peak `(141, 24, 67)` is
consistent with roughly 45% alpha of that color over a local background around
`(46, 43, 48)` (e.g. `46 + 0.45*(255-46) = 140`, `43 + 0.45*(0-43) = 24`,
`48 + 0.45*(90-48) = 67`), confirming the original visibly dims Continue when
there is no save. The exact disabled rendering mechanism (Disabled brush +
DisabledForeground versus text alpha/opacity) is not resolved by lifted
pseudocode alone; the layout provides both a Disabled brush and
DisabledForeground for Continue.

## Adjacent color-space finding

`WB_Title.json` stores `SpecifiedColor` floats in linear space while its `hex`
field is the sRGB8 encoding (verified across `FF005A`, `C0C0C0` 0.5271->192,
`595959` 0.1->89, `CC595959`). The current host renderer packs layout floats
directly to 8-bit without linear->sRGB encoding (`pack_rgba8` in
`src/ui/runtime/ui_types.h`). Consequently the candidate `title_default` at
960x540 peaks at `(255, 0, 26)` = raw linear `0.1022*255`, not the p02 enabled
`(255, 0, 90)`. This affects all layout text/tint/solid colors and should be
handled separately from the state-application gap.

## Integration steps for the owner

1. Apply the recovered state projection after mounting `title`/after state
   changes: `has_save` drives `Button_Continue` enabled; `challenge_unlocked`
   + `challenge_new` drive `Button_Challenge` (4/1) and `ChallengeNewBadge`
   (3/1). Add an enabled flag (or state applier) to `ScreenRuntime`/`WidgetNode`,
   block click/hover handling while disabled, and have `RealScreenRenderer`
   select `brush_disabled` + `DisabledForeground` for disabled buttons.
2. Re-run the projection after `flow_09.yes` clears `has_save`/
   `has_challenge_save`, and after `Clear SaveData` semantics in flow dispatch.
3. Add scenarios/data for `challenge_unlocked=true` and `challenge_new`
   (true/false) so the unlocked badge branches are covered; verify screenshots
   against p02 captures for Continue enabled/disabled and challenge menu state.
4. Add linear->sRGB conversion at the 8-bit output boundary and refresh title
   parity captures; keep internal blending in linear space.
5. Keep `Button_DeleteSaveGame` disabled state explicitly unverified until a
   native/runtime probe confirms how `IsEnabled` is set; do not add invented
   calls.

## Commands

```powershell
python tools/ui/p18_agent39_title_state.py --check
python tools/ui/p18_agent39_title_state.py --write
python tools/ui/p18_agent39_title_state.py --check --pixels-dir C:/dgps4-cache/p02_shots/analysis/rev/captures/shots
python tests/ui/test_p18_agent39_title_state.py -v
$env:DG_P02_SHOTS_DIR='C:/dgps4-cache/p02_shots/analysis/rev/captures/shots'; python tests/ui/test_p18_agent39_title_state.py -v
```
