# p18 helper (agent-8): runtime-generated Settings / Language Select content

This document records the recovered native behaviour, the committed evidence,
and the host API delivered by the agent-8 helper slice for task `p18`.

The extracted layouts `WB_Setting` and `WB_LanguageSelect` are **templates**:
their `UniformGridPanel` language grids (`LanguageButtonPanel` /
`LanguageButtonBox`) have **zero** children in the cooked assets, and the
option/volume rows carry no value text. The values, labels, tab selection and
15 language buttons are generated at runtime by the original game from
`BCS_ViewModel_Setting`. Before this slice the host renderer showed those
screens with static class-default text (for example `VALUE/50`, empty grids and
missing camera sensitivity / invert rows). This slice implements that runtime
composition from the real layouts, the real localization table and the
recovered native rules.

## Files

| File | Role |
| --- | --- |
| `src/ui/flow/ui_runtime_content.h` / `.cpp` | Data-driven composer: item metadata, 15-language table, `GetOptionTexts` / `GetValueText` equivalents, `apply_settings_content`, `apply_language_select_content`. |
| `src/ui/tests/test_ui_runtime_content.cpp` | 4 host tests that mount the real extracted layouts through `WidgetCatalog` + `ScreenRuntime` and assert labels, values, tabs, selection, appended nodes and grid geometry. |
| `tools/ui/p18_agent8_content_extract.py` | Deterministic extractor/verifier (`--check`): independently re-expands embedded templates, validates every consumed path/key, and emits the evidence JSON (444 checks). |
| `analysis/ui/runtime/p18_agent8_content.json` | Generated evidence artifact, schema `dgps4.ui_runtime_content/1`, 177,494 bytes, sha256 `f45e917e63c37c280375a8266091167926fc9bfa2968a413a1abbb25fb751647`. |
| `tests/ui/test_p18_agent8_content.py` | 10 stdlib tests pinning the artifact hash, schema, counts, localization coverage, hashes of the 14 inputs and the native evidence/conflict records. |
| `src/ui/CMakeLists.txt`, `src/ui/tests/CMakeLists.txt` | One added source line each (`flow/ui_runtime_content.cpp`, `test_ui_runtime_content.cpp`). |

No owner flow files (`ui_flow_runtime.*`, `real_flow_demo.cpp`,
`p18_capture_evidence.py`), renderer files or other helper files were edited.
No game binaries, textures, fonts or media are committed; the tool reads only
committed derived JSON.

## Evidence chain

### Native functions (shipping exe, image base `0x140000000`)

`analysis/ui/inputs/p44/ui_functions.json` is the committed source for the
class inventory (26 `BCS_ViewModel_Setting` methods, 3 `BCS_SettingVolumeRow`,
9 `BCS_SettingMenuWidget`, 2 `BCS_SettingChoiceButton`). The methods this slice
mirrors:

| Function | VA | Size | Used for |
| --- | --- | --- | --- |
| `BCS_ViewModel_Setting::GetOptionTexts` | `0x144e96200` | 1696 | Per-item option list (14-entry jump table at `0x144e96a38`; item > 13 returns empty). |
| `BCS_ViewModel_Setting::GetSelectedIndex` | `0x144e96bf0` | 172 | Per-item selected index / numeric value semantics. |
| `BCS_ViewModel_Setting::GetValueText` | `0x144e96f30` | 426 | Value string for rows (discrete vs numeric branches, `"%d%%"` at `0x14793f808`). |
| range helper | `0x144e96ce0` | 320 | `{min,max,step}` for items 5-8, 10, 14, 15; called by GetValueText, SetSelectedIndex (`0x144e97dd0`) and StepSelectedIndex (`0x144e98050`). |
| `BCS_ViewModel_Setting::GetTextSpeedOptions` | `0x144e96e20` | 265 | 4 literal entries Slow / Normal / Fast / MAX. |
| `BCS_ViewModel_Setting::GetScreenResolutionOptions` | `0x144e96a70` | 379 | 7 literal `WxH` entries. |
| `BCS_ViewModel_Setting::GetFramerateOptions` | `0x144e960a0` | 161 | 2 literal entries 30FPS / 60FPS. |
| `BCS_ViewModel_Setting::GetWindowModeOptions` | `0x144e970e0` | 227 | 3 literal entries WINDOWED / BORDERLESS / FULLSCREEN. |

Direct read-only confirmation was made on the shipping executable
(`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 bytes, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`) with
`objdump -D -b binary -m i386:x86-64 --adjust-vma=0x144e951e0` over the
`0x3040`-byte slice `0x144e951e0..0x144e98220` plus UTF-16LE literal reads.
That probe is recorded in `native_exe_probe` in the JSON (provenance and raw
slice addresses included); it is **recorded evidence**, not re-run by
`--check`, because the shipping exe is not present on every agent VM.

### `GetOptionTexts(item)` (0x144e96200) — per-item behaviour

| Item | Source of options | Host result |
| --- | --- | --- |
| 0 Quality | count from `source_object+0x40`; `<=0` -> empty; `==3` -> key table `0x14874f7a0` (`SYS_05BTN_SET_075/076/077`); otherwise formatted literal `"LEVEL %d"` for 1..count | `quality_level_count` (default 3) |
| 1 WindowMode | keys `SYS_05BTN_SET_078`, `079`, `080` (WINDOWED, FULLSCREEN, BORDERLESS) | `settings_item_options` |
| 2 Resolution | runtime int pairs at `this+0x110`, or `this+0x120` when the window-mode selector `this+0xd0 == 2`; element is `(int32 w, int32 h)`; format literal `0x147940958` = UTF-16 `"%d×%d"` (U+00D7) | caller-supplied `resolution_mode_default` / `resolution_mode_two` |
| 3 FrameRate | keys `081`, `082`, `083` (30FPS, 60FPS, V-Sync) | `settings_item_options` |
| 4 TextSpeed | keys `084`, `085`, `086`, `087` (Slow, Normal, Fast, MAX) | `settings_item_options` |
| 5-8, 10 | empty option list (numeric rows) | value via `GetValueText` |
| 9 Language | pointer `source_object+0x208`, count `+0x210`, 0x30-byte entries | 15 supported languages (below) |
| 11 LookInvert | keys `038` (Off), `037` (On) | `settings_item_options` |
| 12 KeyboardLayout | pointer `source_object+0x128`, count `+0x130`, 0x58-byte entries; `entry+0x20 > 1` localizes the key, else raw text | `keyboard_layout_options` if supplied, otherwise enum-order fallback |
| 13 SpecialScreenEffect | keys `038` (Off), `037` (On) | `settings_item_options` |
| 14, 15 | default empty option list (numeric rows) | value via `GetValueText` |

### `GetValueText(item)` (0x144e96f30)

* **Numeric items** (5-8, 10, 14): calls helper `0x1411f1e40` with the selected
  integer; the host renders invariant decimal digits (`std::to_string`).
  Item 15 (SearchMoveSpeed) formats the literal `"%d%%"`.
* **Discrete items**: `GetOptionTexts(item)` then `GetSelectedIndex(item)`;
  copies the option at the index when in range, otherwise empty text (host
  returns an empty string for out-of-range indices).

### Range helper (0x144e96ce0)

| Items | Result |
| --- | --- |
| 5, 6, 7, 8 (volumes) | `{min 0, max 100, step 1}` constants |
| 10 (LookSensitivity) | `{min 10, max 100, step 10}` constants |
| 14 (SearchFieldOfView) | reads `+0x100/+0x104/+0x108`; `step=max(1,step)`, `max=min+max(1,(max-min)/step)*step` |
| 15 (SearchMoveSpeed) | reads `+0x114/+0x118/+0x11c`; same normalisation |
| others | returns false |

The extracted row properties confirm the defaults: `Row_SearchFieldOfView`
`MinValue 70 / MaxValue 110` with **no** `Interval` property; `Row_SearchMoveSpeed`
`MinValue 50 / MaxValue 130 / Interval 10`. `SettingItemSpec` exposes
`NativeConstant` vs `ExtractedRowDefault` so callers can tell static natives
from defaults that the live `BCS_GameUserSettings` object overrides.

## Settings item map (16 `EBCS_SettingItem` values, 15 rows)

`WB_Setting` expands its 44 serialized widgets to **191** nodes and contains
**15 rows** (item 9, Language, has no row; it is the `PageLanguage` button
grid). Labels are `SYS_05BTN_SET_*` keys resolved per requested language.

| # | Name | Tab | Row path suffix under `.../UINavSwitcher/` | Label key (en) | Value mode | Range |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | Quality | 0 Basic | `PageBasic/ColBasicLeft/Row_Quality` | `SYS_05BTN_SET_030` (Graphics Quality) | OptionTexts | - |
| 1 | WindowMode | 0 | `PageBasic/ColBasicLeft/Row_WindowMode` | `..._031` (Display Settings) | OptionTexts | - |
| 2 | Resolution | 0 | `PageBasic/ColBasicLeft/Row_Resolution` | `..._032` (Resolution) | ResolutionTexts | - |
| 3 | FrameRate | 0 | `PageBasic/ColBasicLeft/Row_FrameRate` | `..._033` (Frame Rate) | OptionTexts | - |
| 4 | TextSpeed | 0 | `PageBasic/ColBasicLeft/Row_TextSpeed` | `..._034` (Text Speed) | OptionTexts | - |
| 5 | VolumeMaster | 1 Sound | `PageSound/ColSoundLeft/Row_VolumeMaster` | `..._040` (Master Volume) | NumericPlain | 0..100 step 1 (native) |
| 6 | VolumeBGM | 1 | `PageSound/ColSoundLeft/Row_VolumeBGM` | `..._041` (Music) | NumericPlain | 0..100 step 1 (native) |
| 7 | VolumeSE | 1 | `PageSound/ColSoundRight/Row_VolumeSE` | `..._042` (Sound Effects) | NumericPlain | 0..100 step 1 (native) |
| 8 | VolumeVoice | 1 | `PageSound/ColSoundRight/Row_VolumeVoice` | `..._043` (Voice) | NumericPlain | 0..100 step 1 (native) |
| 9 | Language | 2 Language | (no row; `PageLanguage/SizeBox_0/LanguageButtonPanel`) | - | LanguageTexts | - |
| 10 | LookSensitivity | 0 | `PageBasic/ColBasicRight/Row_LookSensitivity` | `..._035` (Camera Sensitivity) | NumericPlain | 10..100 step 10 (native) |
| 11 | LookInvert | 0 | `PageBasic/ColBasicRight/Row_LookInvert` | `..._036` (Invert Camera) | OptionTexts | - |
| 12 | KeyboardLayout | 0 | `PageBasic/ColBasicRight/Row_KeyboardLayout` | `..._070` (Keyboard) | KeyboardLayouts | - |
| 13 | SpecialScreenEffect | 0 | `PageBasic/ColBasicLeft/Row_SpecialScreenEffect` | `..._ADD_000` (Special Effects) | OptionTexts | - |
| 14 | SearchFieldOfView | 0 | `PageBasic/ColBasicRight/Row_SearchFieldOfView` | `..._ADD_010` (Exploration FOV) | NumericPlain | default 70..110 (no extracted step) |
| 15 | SearchMoveSpeed | 0 | `PageBasic/ColBasicRight/Row_SearchMoveSpeed` | `..._ADD_020` (Movement Speed) | NumericPercent | default 50..130 step 10 |

Value node paths are `Row_.../NavButton/HBox/ValueText` for option rows and
`Row_.../Overlay_Root/HBox/NavText` for volume rows; label nodes are
`NavButton/HBox/NavText` (option) and `Overlay_Root/HBox/Label` (volume).
Volume rows also bind their real `.../Overlay_Root/HBox/Slider` node.

### Tabs, heading and footer

Three tabs (`TabBasic`/`PageBasic`, `TabSound`/`PageSound`,
`TabLanguage`/`PageLanguage`) with labels `SYS_05BTN_SET_010/011/012` and
class-default descriptions `SYS_05BTN_SET_020/021/022`. Applying a state
sets every tab label, makes exactly one `SelectedImage` visible, sets
`DescriptionText` to the active tab description, sets `HeadingTextBlock` to
`SYS_05BTN_SET_000` (SETTINGS), `DecideButton/NavButton/NavText` to
`SYS_05BTN_SET_051` (Confirm) and `BackButton/NavButton/NavText` to
`SYS_05BTN_SET_052` (Back), and selects the page in the real
`UINavSwitcher` (`set_switcher_index`).

## Language table (15 languages)

Order comes from `DefaultGame.ini` lines 533-547 as recorded in
`analysis/gameplay/save_schema.json`. Display names come from the
`SYS_05BTN_LNG_*` keys and are identical across all 15 localization locales.

| i | CultureName | localization key | Steam language | LNG key | Display (en) |
| --- | --- | --- | --- | --- | --- |
| 0 | `en` | `en` | english | `SYS_05BTN_LNG_000` | English |
| 1 | `ja` | `ja` | japanese | `SYS_05BTN_LNG_010` | 日本語 |
| 2 | `zh-Hans` | `zh-Hans` | schinese | `SYS_05BTN_LNG_020` | 简体中文 |
| 3 | `zh-Hant` | `zh-Hant` | tchinese | `SYS_05BTN_LNG_030` | 繁體中文 |
| 4 | `ko` | `ko` | koreana | `SYS_05BTN_LNG_040` | 한국어 |
| 5 | `ru` | `ru` | russian | `SYS_05BTN_LNG_050` | Русский |
| 6 | `fr` | `fr` | french | `SYS_05BTN_LNG_060` | Français |
| 7 | `de` | `de` | german | `SYS_05BTN_LNG_070` | Deutsch |
| 8 | `es-ES` | `es` | spanish | `SYS_05BTN_LNG_080` | Español (España) |
| 9 | `es-419` | `es-419` | latam | `SYS_05BTN_LNG_090` | Español (Latinoamérica) |
| 10 | `it` | `it` | italian | `SYS_05BTN_LNG_100` | Italiano |
| 11 | `pt-BR` | `pt-BR` | brazilian,portuguese | `SYS_05BTN_LNG_110` | Português (Brasil) |
| 12 | `pl` | `pl` | polish | `SYS_05BTN_LNG_120` | Polski |
| 13 | `tr` | `tr` | turkish | `SYS_05BTN_LNG_130` | Türkçe |
| 14 | `th` | `th` | thai | `SYS_05BTN_LNG_140` | ไทย |

`normalize_content_language` lower-cases the locale, maps `_` to `-`, maps
`es-ES` -> `es`, and treats empty as `en`. The `es-419`, `pt-BR`, `zh-Hans`
and `zh-Hant` codes stay as-is for the `LocalizationStore` lookup.

The keyboard-layout fallback uses the confirmed `EBCS_KeyboardLayout` order
QWERTY (`071`), COLEMAK (`072`), DVORAK (`073`), ZQSD (literal `ZQSD`, no
distinct key exists), AZERTY (`074`). It is only a fallback; callers that
know the live subsystem list set `SettingsContentState::keyboard_layout_options`.

## Appended language buttons and grid layout

`WB_LanguageSelect` expands its 7 widgets to **9** nodes (the two extra nodes
are the embedded `WB_UINavButton_Text` template inside `DecideButton`). Both
screens are real `UniformGridPanel`s with **0 layout children**, a parent
`SizeBox` override of **1500 x 350** and **10 px** slot padding on all sides.

For each of the 15 languages the composer appends one instance of the real
`WB_Setting_ChoiceButtonLang` template (5 nodes: `SizeBox_Root`,
`Overlay_Root`, `Overlay_Root/NavButton`, `Overlay_Root/NavButton/NavText`,
`Overlay_Root/SelectedImage`) as child `Lang_000`, `Lang_010`, ... `Lang_140`
(the suffix is the `SYS_05BTN_LNG_XXX` number step 10). The root keeps its
extracted `WidthOverride 300`, `HeightOverride 56`, `MinDesiredWidth 300`; the
`SelectedImage` (brush `Base_Button_Hovered_`, default Collapsed) is made
Visible only on the selected index. Each child sets `NavText` to the localized
display name from the language table. Total node counts: `WB_Setting`
191 -> **266** (75 appended), `WB_LanguageSelect` 9 -> **84** (75 appended).

Re-applying clears previously appended children first (`clear_appended_children`),
so node counts are stable and no `_1` suffix collisions occur. All target
paths are validated before the runtime is mutated; invalid tab indices, a
non-`UniformGridPanel` panel, or a runtime without the expected template fail
without changing the node count.

Arranged geometry asserted in `test_ui_runtime_content.cpp`
(design-space 1920x1080 coordinates; captured in test output artifacts
`p18_agent8_settings_grid_layout.txt` / `p18_agent8_language_select_grid_layout.txt`):

| Screen | Panel rect (x, y, w, h) | Cell (4x4) | Button rect (w x h) |
| --- | --- | --- | --- |
| `WB_Setting` `LanguageButtonPanel` | 210.0, 476.9, 1500.0, 304.0 | 375 x 76 | 355 x 56, x = 220/595/970/1345, y = 486.9 + row*76 |
| `WB_LanguageSelect` `LanguageButtonBox` | 210.0, 245.0, 1500.0, 350.0 | 375 x 87.5 | 355 x 67.5, x = 220/595/970/1345, y = 255 + row*87.5 |

Under the host layout engine's `UniformGridPanel` rule (smallest `cols` with
`cols^2 >= count`), 15 children use 4 columns, 4 rows, occupancy
`[4, 4, 4, 3]`. Formula per index `i`: `x = panel.x + (i%4)*cell_w + 10`,
`y = panel.y + (i/4)*cell_h + 10`, `w = cell_w - 20`, `h = cell_h - 20`.
Every button is inside the panel and no two buttons overlap (asserted).

## Localization coverage

`data/localization/localization.json` has 47 `SYS_05BTN_SET` entries and 15
`SYS_05BTN_LNG` entries. This slice consumes 38 SET keys and all 15 LNG keys.
All 38 SET keys and all 15 LNG keys are **directly present in all 15 locales**
(`localization_coverage.used_set_keys_direct_in_all_15_locales = 38`,
`used_lng_keys_direct_in_all_15_locales = 15`, both fallback lists empty);
the mixed-case locale keys `pt-BR`, `zh-Hans` and `zh-Hant` are matched after
the same lower-case normalisation that `LocalizationStore` applies on load.
The 44 expected English strings are asserted against the table by the
extractor. Both the extractor (`localization.locale.<code>.all_keys_resolve`)
and the C++ test (all 15 supported locales of the screen model) check that no
label resolves empty.

The English values of the language rows are identical in all 15 locales
(`languages.<N>.all_locales_identical`), so the language grid always shows
native names (日本語, 한국어, ...) regardless of the active UI language.

## Conflicts, inferences and unresolved items

Recorded in `conflicts_and_unresolved` in the evidence JSON:

1. **Window-mode order conflict** (`conflict_documented`): UI-facing
   `GetOptionTexts(1)` returns WINDOWED, FULLSCREEN, BORDERLESS
   (`078/079/080`), while `GetWindowModeOptions` (`0x144e970e0`) builds
   WINDOWED, BORDERLESS, FULLSCREEN. The composer follows `GetOptionTexts` for
   the row value and treats index 2 as BORDERLESS. Mapping the resolution
   selector `this+0xd0 == 2` to the same selected index is inferred from the
   `GetSelectedIndex` field offsets.
2. **Frame-rate option count** (`conflict_documented`): `GetOptionTexts(3)`
   exposes 3 keys (`081/082/083`, 30FPS, 60FPS, V-Sync);
   `GetFramerateOptions` (`0x144e960a0`) builds only 2 literals (30FPS, 60FPS).
   The row follows `GetOptionTexts`, which is what the value text uses.
3. **Text-speed option count** (`confirmed_consistent`): 4 entries
   (Slow, Normal, Fast, MAX) confirmed in both `GetOptionTexts(4)` and
   `GetTextSpeedOptions`; p44's auto summary and `recovered_ui_flow.json` list
   only 3 and are corrected by the probe.
4. **Resolution lists** (`runtime_dependent`): `GetOptionTexts(2)` formats
   runtime pair arrays (`+0x110`, `+0x120`), so the host takes pairs from
   `SettingsContentState` (empty by default -> empty option list). The separate
   `GetScreenResolutionOptions` literal list is 7 fixed entries
   854x480, 1024x576, 1280x720, 1600x900, 1920x1080, 2560x1440, 3840x2160 with
   ASCII `x`; `recovered_ui_flow.json` has 3200x1800 instead of 1024x576 and
   p44's strings agree with the probe. `GetOptionTexts(2)` uses U+00D7
   (`%d×%d`), unlike `GetCurrentScreenResolution`'s ASCII `%dx%d`.
5. **Row_Quality / Row_VolumeMaster item property** (inferred): the serialized
   layouts omit the `Item` property on these two rows; they are mapped to
   enum values 0 and 5 from their row class and label keys
   (`SYS_05BTN_SET_030`, `SYS_05BTN_SET_040`). This cannot be read from the
   layout alone.
6. **Quality count** (`runtime_dependent`): count is read from subsystem
   `+0x40`; default is 3 because only `075/076/077` exist. Other positive
   counts produce `LEVEL 1..N`; `<= 0` produces no options.
7. **Keyboard layout list** (`partially_verified`): the native list at
   `+0x128` has 0x58-byte entries and is runtime-populated; the fallback order
   and keys come from `save_schema.json`, with literal `ZQSD`. Callers can
   override.
8. **Search FOV step** (`runtime_dependent`): `Row_SearchFieldOfView` has no
   `Interval` property. `SettingsContentState::search_fov_step` defaults to 1
   as a caller default, not extracted from the game; the live range comes from
   `+0x100..+0x108`. SearchMoveSpeed's step 10 is extracted (`Interval`).
9. **Numeric text helper** (`unresolved_symbol`): helper `0x1411f1e40` used by
   `GetValueText` for non-percent numeric items is not symbol-resolved; host
   output is invariant ASCII decimal digits.
10. **Language list** (`verified_inventory_runtime_order`): native order comes
    from `+0x208` entries; this slice uses the 15-entry `DefaultGame.ini` order
    (LNG keys `000..140`), whose texts are locale-invariant.
11. **Unwired slider percent**: the composer writes row labels, values,
    visibility and page/selection state only. Setting the `Slider` percent
    from `BCS_SettingVolumeRow::HandleValueChanged` / `SetSelectedIndex` is not
    included because no native percent binding has been evidenced for these
    rows; `SettingItemSpec` carries the range metadata for a follow-up.

## Host API

```cpp
namespace dg::ui::flow {
SettingsContentState state;          // selected[16], active_tab, quality_level_count,
                                      // text_language, keyboard_layout_options,
                                      // resolution pair lists, search range defaults
SettingsBindingReport report;
std::string error;
bool ok = apply_settings_content(runtime, catalog, state, &report, &error);
// or for WB_LanguageSelect:
LanguageSelectBindingReport select_report;
ok = apply_language_select_content(runtime, catalog, state, &select_report, &error);
}
```

Preconditions: the runtime was loaded from the extracted `WB_Setting` /
`WB_LanguageSelect` layout via `ScreenRuntime::load_extracted`, and
`WidgetCatalog::load_repo` loaded `data/localization/localization.json` plus
the `WB_Setting_ChoiceButtonLang` package. Helper functions
`setting_item_specs()`, `find_setting_item()`, `supported_languages()`,
`settings_item_options()` and `settings_item_value_text()` are pure and can
be tested or called by other flow code without a loaded runtime.

## Verification commands and results

Run from `repo/` (host build directory `C:/dgps4-a8/build/ui-host`, MinGW g++,
Ninja, Release):

```powershell
cmake --build C:/dgps4-a8/build/ui-host
# -> 91 targets built (libdg_ui.a, dg_ui_tests.exe, demos)
C:/dgps4-a8/build/ui-host/bin/dg_ui_tests.exe
# -> dg_ui_tests: passed=95 failed=0 skipped=0 total=95
#    includes the 4 new p18_agent8_* tests (45/31/44/39 ms)
ctest --test-dir C:/dgps4-a8/build/ui-host --output-on-failure
# -> 7/7 tests passed (dg_ui_tests, render samples, title golden, d04 samples)
python tools/ui/p18_agent8_content_extract.py --root . --check
# -> OK: .../p18_agent8_content.json matches ... (446 checks, 177494 bytes)
python tests/ui/test_p18_agent8_content.py -v
# -> Ran 10 tests ... OK
```

Determinism: regenerating the artifact to a temporary path
(`p18_agent8_content_extract.py --root . --out <tmp> --quiet`) produced byte
identical output, sha256
`f45e917e63c37c280375a8266091167926fc9bfa2968a413a1abbb25fb751647`.
The extractor's 446 checks have 0 failures across 62 layout targets (all
found), 9 layout packages, 65 localization checks, 117 item checks and 5
recorded exe-probe checks.

## Residual limits of this slice

* Host x86-64 only; no console/PS4 path is added or claimed here (console
  rendering is owned by the p18 owner and PS4 CI).
* `ui_runtime_content` is an additive module and is **not** wired into the
  owner's `ui_flow_runtime` scenario table / `real_flow_demo` by this helper
  branch (owner files are untouched). The owner can call the two `apply_*`
  functions after mounting `WB_Setting` (Language tab) or `WB_LanguageSelect`.
* Slider knob/bar percent values are not written (see item 11 above).
* Runtime-supplied data (resolution pairs, quality count, keyboard layout
  list, live FOV/move-speed ranges, numeric formatting helper) is modelled by
  documented `SettingsContentState` fields rather than read from a live
  `BCS_GameUserSettings` object; defaults and caller-supplied values are
  separated in the API.
* This slice produces text/JSON evidence and C++ assertions, not new golden
  PNG frames; frame capture and p02 comparison remain with the owner and the
  parity helpers.
