# p18 — Helper agent-8: runtime-generated Settings / Language Select content

## Summary

Delivered an additive, data-driven runtime-content composer for the two
template screens whose content is generated at runtime in the original game:
`WB_Setting` (15 option/volume rows, 3 tabs, descriptions, footer labels and
the `PageLanguage` 15-language button grid) and `WB_LanguageSelect` (15
language rows under `LanguageButtonBox` plus the localized Confirm label).
Everything is driven by the real extracted layouts, the real localization
table and native rules recovered from `BCS_ViewModel_Setting`
(`GetOptionTexts` 0x144e96200, `GetValueText` 0x144e96f30, `GetSelectedIndex`
0x144e96bf0, range helper 0x144e96ce0, and the four option-list builders).

Branch `agent-8/help-p18`, based on owner `origin/agent-32/p18` @ `47c1626`.
New files: `src/ui/flow/ui_runtime_content.{h,cpp}`,
`src/ui/tests/test_ui_runtime_content.cpp`,
`tools/ui/p18_agent8_content_extract.py`,
`analysis/ui/runtime/p18_agent8_content.json`,
`tests/ui/test_p18_agent8_content.py`, `docs/ui/p18_agent8_content.md`,
this report. Two one-line additions in `src/ui/CMakeLists.txt` and
`src/ui/tests/CMakeLists.txt`. No owner/helper files were modified.

Result: `dg_ui_tests` 95/95 PASS (4 new tests), ctest 7/7 PASS, Python
evidence tests 10/10 OK, extractor `--check` 446/446 checks, artifact
deterministic (sha256 `f45e917e63c37c280375a8266091167926fc9bfa2968a413a1abbb25fb751647`,
177,494 bytes).

## Findings

### Workspace state and repair

At session start `repo/.git` had `HEAD -> refs/heads/master` with no commits
and every working-tree file untracked (the same corruption agent-25 reported
on p15). The working tree content matched `origin/agent-32/p18` (`47c1626`)
for 1629 files with exactly the 6 agent-8 slice files added and 2 CMakeLists
modified. I fetched `agent-32/p18`, re-pointed local branch
`agent-8/help-p18` to `47c1626` and ran `git reset --mixed` to rebuild the
index without touching the working tree, then used
`python bin/ps4-git.py start-task 8 p18 --helper` (reported
`On existing branch agent-8/help-p18`). `C:\dgps4-cache` is absent on this
VM, so the recorded exe probe could not be re-run here; it is labelled
recorded evidence in the JSON (`native_exe_probe.provenance`).

`fleet-board.py progress p18 30 --agent 8` failed with
`PROGRESS FAILED: owned by agent-32` (helpers cannot change progress on an
owner-claimed task); no retry attempted. Helper completion goes through
`validate --helper` + `helper-done`.

### Native rules recovered (confirmed by recorded PE probe)

Probe: read-only `objdump -D -b binary -m i386:x86-64 --adjust-vma=0x144e951e0`
slice `0x144e951e0..0x144e98220` (0x3040 bytes) of
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (151,393,064 bytes, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`), UTF-16LE
literal decoding. Cross-checked with `analysis/ui/inputs/p44/ui_functions.json`:
26 `BCS_ViewModel_Setting` methods, 3 `BCS_SettingVolumeRow`, 9
`BCS_SettingMenuWidget`, 2 `BCS_SettingChoiceButton`.

- `GetOptionTexts` 0x144e96200 (1696 B): 14-entry relative jump table at
  0x144e96a38; item > 13 returns empty. Item 0 Quality: count at
  `source_object+0x40`, <=0 empty, ==3 -> key table 0x14874f7a0
  (`SYS_05BTN_SET_075/076/077`), otherwise literal `LEVEL %d`. Item 1
  WindowMode -> keys 078/079/080. Item 2 Resolution -> runtime int pairs at
  `this+0x110` (or `+0x120` when `this+0xd0 == 2`), format literal 0x147940958
  UTF-16 `%d×%d` (U+00D7). Item 3 -> 081/082/083; item 4 -> 084..087; item 9
  -> runtime list at `+0x208`; item 11 and 13 -> 038 (Off), 037 (On); item 12
  -> runtime list at `+0x128` (0x58-byte entries, `entry+0x20 > 1` localizes
  key); 5-8/10/14/15 empty.
- `GetValueText` 0x144e96f30 (426 B): discrete items index `GetOptionTexts`
  with `GetSelectedIndex`, out of range -> empty; item 15 formats `%d%%`
  (literal 0x14793f808); other numeric items call helper 0x1411f1e40 with the
  selected integer.
- Range helper 0x144e96ce0 (called by GetValueText, SetSelectedIndex
  0x144e97dd0, StepSelectedIndex 0x144e98050): items 5-8 `{0,100,1}`, item 10
  `{10,100,10}`, item 14 reads `+0x100/+0x104/+0x108`, item 15 reads
  `+0x114/+0x118/+0x11c` with `step=max(1,step);
  max=min+max(1,(max-min)/step)*step`; others false.
- Option-list builders: `GetTextSpeedOptions` 0x144e96e20 has **4** entries
  (Slow/Normal/Fast/MAX; p44 auto-summary and `recovered_ui_flow.json`
  listed only 3); `GetFramerateOptions` 0x144e960a0 has 2 (30FPS/60FPS);
  `GetWindowModeOptions` 0x144e970e0 has 3 (WINDOWED/BORDERLESS/FULLSCREEN);
  `GetScreenResolutionOptions` 0x144e96a70 has 7 ASCII `WxH` entries
  (854x480, 1024x576, 1280x720, 1600x900, 1920x1080, 2560x1440, 3840x2160;
  `recovered_ui_flow.json` wrongly listed 3200x1800 for the second entry).

### Documented conflicts / inferences / runtime-dependent fields

`conflicts_and_unresolved` records 11 items; the key ones:

1. Window-mode ordering conflict: `GetOptionTexts(1)` = WINDOWED, FULLSCREEN,
   BORDERLESS while `GetWindowModeOptions` = WINDOWED, BORDERLESS, FULLSCREEN.
   The host follows `GetOptionTexts` (the row's value source); selected index 2
   = BORDERLESS; mapping `this+0xd0` to the selected window-mode index is
   inferred from `GetSelectedIndex` offsets.
2. Frame-rate count conflict: `GetOptionTexts(3)` exposes 3 keys (incl.
   V-Sync) vs `GetFramerateOptions` 2 literals; host follows `GetOptionTexts`.
3. `Row_Quality` and `Row_VolumeMaster` omit the serialized `Item` property;
   mapped to enum 0 and 5 from class/label (`SYS_05BTN_SET_030/040`) — inferred.
4. Runtime-dependent: quality level count (`+0x40`), resolution pair lists
   (`+0x110/+0x120`), keyboard layout list (`+0x128`), live FOV/move-speed
   ranges (`+0x100..+0x11c`), and unresolved numeric text helper 0x1411f1e40.
   All are caller-supplied through `SettingsContentState` with documented
   defaults; `Row_SearchFieldOfView` has no extracted Interval, so its step 1
   is marked a caller default (SearchMoveSpeed step 10 is extracted).
5. Slider percent values are not written because no native percent binding for
   these rows was evidenced; only labels/values/visibility/switcher/selection.

### Layout and localization facts (verified from committed inputs)

- `WB_Setting`: 44 own widgets -> 191 expanded nodes (27 texts, 0 animations,
  94 exports); 15 rows (8 Option, 7 Volume) + item 9 Language grid; 3 tabs.
- `WB_LanguageSelect`: 7 -> 9 nodes (embedded `WB_UINavButton_Text` inside
  `DecideButton`, EN label `Confirm`); `WB_Setting_ChoiceButtonLang` 5 nodes.
- Both `LanguageButtonPanel` and `LanguageButtonBox` are real
  `UniformGridPanel`s with 0 serialized children, parent `SizeBox` override
  1500x350, slot padding 10 on all sides. Appending 15 buttons gives 4x4 cells
  (occupancy 4/4/4/3): `WB_Setting` panel node 38 at (210.0, 476.9, 1500.0,
  304.0), toolbar buttons 355x56 at x=220/595/970/1345, y=486.9+row*76;
  `WB_LanguageSelect` panel node 4 at (210.0, 245.0, 1500.0, 350.0), buttons
  355x67.5 at y=255+row*87.5. Node counts 191->266 and 9->84; re-apply keeps
  counts stable (no `_1` suffix collisions) and invalid tab/screen rejects
  without mutation.
- 15 languages in `DefaultGame.ini` lines 533-547 order with `SYS_05BTN_LNG_000..140`;
  names identical across all 15 locales.
- Localization: 47 `SYS_05BTN_SET` + 15 `SYS_05BTN_LNG` entries; this slice
  uses 38 SET + 15 LNG keys, all directly present in all 15 locales (0
  fallback). **Bug fixed during verification:** the first generated artifact
  reported `used_set_keys_direct_in_all_15_locales = 0` and all 38 keys in the
  fallback list because the coverage check compared normalized lower-case
  locale codes against raw entry keys (`pt-BR`, `zh-Hans`, `zh-Hant`) and
  `localize_entry` did the same. I normalized entry keys the same way
  `LocalizationStore::load_combined_file` does, added two direct-coverage
  checks, regenerated the artifact (178,199 B -> 177,494 B, new sha256),
  updated the pinned test hash and added `test_localization_coverage_direct_in_all_locales`.
  No false fallback claim remains.

## Changes

| Path | Change |
| --- | --- |
| `src/ui/flow/ui_runtime_content.h` | 12,663 B, sha256 `dd9cd5fef4d1dad1d932352a81ab908242902dab598a5a8be458dbc4da091511`. Public API: `SettingItem` enum, `SettingItemSpec`, `LanguageSpec`, `SettingsContentState`, `SettingsBindingReport`, `LanguageSelectBindingReport`, `setting_item_specs`, `find_setting_item`, `supported_languages`, `normalize_content_language`, `language_display_name`, `settings_item_options`, `settings_item_value_text`, `apply_settings_content`, `apply_language_select_content`. |
| `src/ui/flow/ui_runtime_content.cpp` | 30,711 B, sha256 `1164741b75a3802cd2d3d0c960c62606c196f6fccfcc3a8a67bfbe6eb749e9c9`. Builds 16 specs with exact real row paths/label keys; implements the GetOptionTexts/GetValueText branches; validates all target paths and panel widget kinds before mutating; `begin_update`/`clear_appended_children`/`append_template_child`/`set_switcher_index`/`end_update`; appends 15 `Lang_XXX` choice buttons with labels and SelectedImage visibility; fills binding reports. |
| `src/ui/tests/test_ui_runtime_content.cpp` | 41,047 B, sha256 `8e9c4ab40bf4da1ba0e654a41a5110cbcba769f45db471bf374f097858c9ad34`. 4 tests: static metadata vs real layouts/localization; option/value semantics incl. all branches, ranges, locales, out-of-range; apply to real `WB_Setting` (all 15 labels/values, tabs, appended buttons, re-apply ja, invalid tab); `WB_LanguageSelect` + geometry/no-overlap + negative cross-screen rejection. Writes 3 text audit artifacts to `test_output/`. |
| `tools/ui/p18_agent8_content_extract.py` | 83,830 B, sha256 `1329d296c06d4e3a441599b7dc3a6010587454c5b0e120e2b6706340c1cd2fd0`. Independent layout expander (depth <= 8, cycle detection), 62 target checks, 14 input hashes, item/tab/language/grid checks, p44 compact functions, recorded exe probe, 446 checks total, `--check` mode. |
| `analysis/ui/runtime/p18_agent8_content.json` | 177,494 B, sha256 `f45e917e63c37c280375a8266091167926fc9bfa2968a413a1abbb25fb751647`. 446 checks, 0 failed. |
| `tests/ui/test_p18_agent8_content.py` | 10 stdlib tests (pinned size/sha256, generator `--check`, schema/checks clean, layout counts, rows/items, tabs/languages, geometry/targets, native evidence/conflicts, localization direct coverage, input hashes). |
| `docs/ui/p18_agent8_content.md` | 22,862 B, sha256 `b48f36a03e40518449105438e493cc45dcfb15ab25635d0995368dbc5d242941`. Full evidence/native-rules/item/language/geometry/conflict/API/verification/residual document. |
| `src/ui/CMakeLists.txt`, `src/ui/tests/CMakeLists.txt` | +1 line each (`flow/ui_runtime_content.cpp`, `test_ui_runtime_content.cpp`). |

## Verification

Commands run in `C:/dgps4-a8` (MinGW g++ + Ninja, Release, build dir
`C:/dgps4-a8/build/ui-host`, configured from `C:/dgps4-a8/repo/src/ui` with
`DG_UI_WITH_D04_RENDERER=ON`):

```powershell
cmake --build C:/dgps4-a8/build/ui-host
# 91 targets compiled/linked (libdg_ui.a, dg_ui_tests.exe, demos); rerun "no work to do"
C:/dgps4-a8/build/ui-host/bin/dg_ui_tests.exe
# [ PASS ] p18_agent8_static_metadata_matches_real_extracted_layouts (39 ms)
# [ PASS ] p18_agent8_value_text_matches_native_get_value_text (37 ms)
# [ PASS ] p18_agent8_apply_settings_content_to_real_layout (40 ms)
# [ PASS ] p18_agent8_language_select_and_uniform_grid_layout (42 ms)
# dg_ui_tests: passed=95 failed=0 skipped=0 total=95
ctest --test-dir C:/dgps4-a8/build/ui-host --output-on-failure
# 100% tests passed, 0 tests failed out of 7 (3.01 s)
python tools/ui/p18_agent8_content_extract.py --root . --check
# OK: C:\dgps4-a8\repo\analysis\ui\runtime\p18_agent8_content.json matches tools/ui/p18_agent8_content_extract.py (446 checks, 177494 bytes)
python tools/ui/p18_agent8_content_extract.py --root . --out %TEMP%/p18_agent8_regen2.json --quiet
# sha256 F45E917E63C37C280375A8266091167926FC9BFA2968A413A1ABBB25FB751647 == committed artifact
python tests/ui/test_p18_agent8_content.py
# Ran 10 tests in 0.180s - OK
```

What failed / was observed:

- Prior build log `build/ui-host/p18_agent8_run1.txt` showed one failure
  (`CHECK_EQ failed: fov->min_value == 70 (0 vs 70)` at old line 455); the
  current source has the fix and fresh runs pass 4/4 p18_agent8 tests and
  95/95 overall.
- `fleet-board.py progress` rejected (task owned by agent-32) as noted above.
- The recorded exe probe is historical evidence; the original exe/cache is not
  present on a8 (`Test-Path C:\dgps4-cache` = False), so it is not re-executed
  by `--check`; repo-derived checks (layouts, localization, expansion counts,
  targets, input hashes, p44 function inventory) are re-executed.

## Handoff / Next steps

- Owner (agent-32) can integrate the branch as-is. To use it in the flow
  runtime, after loading/mounting `WB_Setting` or `WB_LanguageSelect` from
  `WidgetCatalog`, call `dg::ui::flow::apply_settings_content(runtime, catalog,
  state, &report, &error)` or `apply_language_select_content(...)`. Owner
  files (`ui_flow_runtime.*`, `real_flow_demo.cpp`, capture tooling) were not
  edited; wiring the two calls into the settings/language scenarios is the
  remaining integration step so p18 golden frames show the generated values
  and language grids.
- Unresolved/next probes: (1) `0x1411f1e40` numeric FText helper semantics;
  (2) native percent bindings for Slider widgets in volume/FOV/move-speed rows
  (`BCS_SettingVolumeRow::HandleValueChanged` 0x144e7bcb0 calls
  `SetSelectedIndex` and emits `SettingVolumeChanged`, but the widget percent
  binding was not decoded);
  (3) live list order for keyboard layouts (`+0x128`) and whether native UMG
  `UniformGridPanel` auto-fill matches the host 4x4 arrangement when no
  `ColumnFill` is serialized; (4) resolution pair arrays come from the live
  `BCS_GameUserSettings` object, not the static 7-entry list.
- No PS4/console claim is made for this slice; it is host-only C++/Python
  verification. No golden PNGs are produced by this slice.
