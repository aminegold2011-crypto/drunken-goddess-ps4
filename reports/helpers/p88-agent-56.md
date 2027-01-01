# p88 (helper agent-56) — Wire recovered WB_Setting / WB_LanguageSelect runtime content into the host flow scenario path

## Summary

Wired the recovered runtime-content composer (`src/ui/flow/ui_runtime_content.{h,cpp}`,
originally added by agent-8 in p18) into the host UI flow scenario path. `UiFlowRuntime::apply_scenario()`
now calls `apply_settings_content()` for every mounted `WB_Setting` layer and
`apply_language_select_content()` for every mounted `WB_LanguageSelect` layer after the scenario's
`initial`/`steps` ops, using a single recorded-default state derived from the committed original
960×540 captures (p49 `late_flow` / `boot_title` and p02 shots 010/012). The active `WB_Setting` tab
(Basic 0 / Sound 1 / Language 2) is derived from the scenario's own `set_switcher_index` op and the
content locale follows the flow language.

Result on the real bundle + font atlas:

- `settings_basic`, `settings_sound`, `settings_confirm` frames now draw the recovered original values
  instead of the stale binding values (`960×720` vs ASCII `960x720`, Camera Sensitivity `30` vs `1.0`,
  Exploration FOV `80` vs `90`, Movement Speed `100%` vs `100`, sound rows `100/100/100/100`); FNV-1a
  frame hashes changed for those three scenarios.
- `settings_language`, `language_select` and `boot` remain byte-identical (the existing bindings were
  already equivalent to the composer for those screens; the composer now regenerates the same pixels
  from a single state source, and `boot` has no settings/language target).
- `dg_ui_tests`: 119 passed, 0 failed, 0 skipped (3 new p88 tests). All checked offline Python suites
  pass unchanged.
- One real asset blocker surfaced: the composer emits the native `U+00D7` resolution separator, but the
  baked font atlas has `U+00D7` only in `promptfont` (sizes 112/120), not in any main-stack face. The
  host render therefore draws `960?720` (replacement `?`) and reports `text_missing_glyphs=1`,
  `text_replacement_glyphs=1` in `settings_basic` and `settings_confirm`. Every other error counter in
  those two frames is 0, and all 26 other scenarios have every error counter 0. Details and the exact
  atlas fix are in Findings / Handoff.

Branch: `agent-56/help-p88`, base `origin/agent-44/p20` @ `486a7c44`.
Not touched: `src/ui/runtime/ui_parse.cpp`, title scenario state/colour, `tools/ui/p88_parity.py`,
`analysis/rev/captures/**`, `reports/tasks/p88.md`, `main`, other agents' reports, `bin/**`, `TASK.md`,
`.agent/**`, `skills/**`, `board/tasks.json`.

## Findings

### 1. State at base `486a7c44`

`docs/ui/p18_real_flow.md` said the flow scenarios never called the composer, and it was true that
`apply_settings_content()` / `apply_language_select_content()` were only called from
`src/ui/tests/test_ui_runtime_content.cpp`. However `analysis/ui/runtime/p18_flow_bindings.json` at
this commit already carried manual `set_text` / `mount_child` ops for settings and language rows, so
the baseline frames were not literally showing `VALUE` / `50` defaults; their text was populated from
those bindings. The real content differences left in the baseline frames were:

| Row | Original capture | Baseline binding | Recovered composer output |
| --- | --- | --- | --- |
| Resolution | `960×720` (U+00D7) | `960x720` (ASCII x) | `960×720` (U+00D7) |
| Camera Sensitivity | `30` | `1.0` | `30` |
| Exploration FOV | `80` | `90` | `80` |
| Movement Speed | `100%` | `100` | `100%` |
| Display Settings | `BORDERLESS` | default value | `BORDERLESS` |
| Volumes (Master/BGM/SE/Voice) | `100/100/100/100` | partial/default | `100/100/100/100` |

The language grids (`settings_language`, `language_select`) were already textually correct in the
bindings (same 15 languages, English pink-selected), so their rendered hashes did not change when the
composer took over; the node counts (266 and 84) are identical before/after.

### 2. Wiring design

- `UiFlowRuntime::apply_runtime_content(int settings_tab, std::string* error)` (new public method in
  `src/ui/flow/ui_flow_runtime.{h,cpp}`) walks the mounted layer stack. For each layer whose asset is
  `WB_Setting` (`kSettingScreenAsset`) it calls `apply_settings_content()` with
  `recorded_settings_content_state(normalize_content_language(language_), settings_tab)`; for each
  `WB_LanguageSelect` layer it calls `apply_language_select_content()` with tab 0. If no matching
  layer is mounted it is a no-op returning true.
- `apply_scenario()` calls `apply_runtime_content()` after applying its `initial` and `steps` ops,
  deriving `settings_tab` by scanning those ops for `set_switcher_index` on the
  `Root/PanelOverlay/Content/UINavSwitcher` path. `settings_basic`/`settings_confirm` → tab 0,
  `settings_sound` → tab 1, `settings_language` → tab 2. Composer failures propagate as scenario apply
  failures (`failed to apply scenario ...: ... runtime content: ...`).
- `recorded_settings_content_state(text_language = "en", active_tab = 0)` (new helper in
  `src/ui/flow/ui_runtime_content.{h,cpp}`) holds the captured defaults:
  quality 0 (`LOW`), window mode 2 (`BORDERLESS`), resolution pair {960,720} selected 0 (`960×720`),
  frame rate 0 (`30FPS`), special screen effect 1 (`On`), text speed 1 (`Normal`), camera sensitivity
  30, invert camera 0 (`Off`), FOV 80, move speed 100 (`100%`), keyboard layout 0 (`QWERTY`),
  language 0 (`English`); volumes Master/BGM/SE/Voice 100/100/100/100; quality level count 3;
  `resolution_mode_default` and `resolution_mode_two` both `{{960,720}}` (the captured BORDERLESS
  mode reads the `+0x120` list in native `GetOptionTexts(2)`, and 960×720 is the only display mode
  recorded in the captures).
- Composer append/clear bookkeeping works over the binding-mounted nodes: for settings screens the
  15 language buttons live on the hidden `PageLanguage`, so `WB_Setting` grows from 191 expanded nodes
  to 266 (15 × 5 appended nodes, `Lang_000..Lang_140`); for `settings_language` the bindings' trailing
  `Lang_00..Lang_14` are removed by `apply_settings_content()` and the composer's 15 buttons are
  re-appended, keeping 266. `WB_LanguageSelect` grows from 9 to 84 nodes (15 × 5 appended). Re-applying
  the same scenario is idempotent (covered by the new test).
- `boot` mounts `WB_Boot`, which is not a settings/language target, so `apply_runtime_content()` is a
  no-op for it and its frame/hash is unchanged.

### 3. Font-atlas `U+00D7` gap (real blocker surfaced by faithful content)

- Native `GetOptionTexts(2)` formats resolution with `"%d×%d"` (`U+00D7`; see
  `docs/ui/p18_agent8_content.md` line 68 and `src/ui/flow/ui_runtime_content.cpp:424-431`). The
  composer therefore produces `960×720`, matching the original captures (crop of p49 late_flow
  `082_settings_general.png` shows `960×720` with the multiplication sign).
- The committed baked atlas `analysis/fonts/font_atlas_manifest.json` contains codepoint 215
  (`U+00D7`) only in `promptfont` at sizes 112 and 120; none of the `main` stack faces
  (`oswald_medium`, `min_sans_semibold`, `mi_sans_thai_demibold`, `noto_sans_symbols`, `noto_emoji`,
  `noto_serif_tibetan`, `noto_serif_sc_black`, `shippori_antique_b1_regular`, `mi_sans_demibold`,
  `mi_sans_tc_demibold`) has it baked. `FontAtlasRuntime::shape_glyph()` falls back to the replacement
  codepoint (`?` for `oswald_medium`), so the host frame draws `960?720`.
- Measured stats: `settings_basic` and `settings_confirm` have `text_missing_glyphs=1`,
  `text_replacement_glyphs=1`, `text_missing_boxes=0`; every other counter
  (`placeholders`, `unresolved`, `upload_failures`, `glyph_page_failures`, `glyph_quads_skipped`,
  `last_errors`) is 0. Baseline had `text_missing_glyphs=0` only because the binding used ASCII `x`.
- Root fix (out of this slice): add `0x00D7` to the composite UI corpus (the runtime-formatted
  `%d×%d` literal is not in any layout/localization string, so `bake_font_atlas.py --write-corpus`
  cannot discover it) and rebake (`tools/assets/bake_font_atlas.py`). That changes
  `analysis/fonts/font_atlas_manifest.json` / fragments / coverage and every atlas-page hash, which are
  pinned by the p18 agent-17 font/text parity evidence and p18 agent-36 flow golden evidence, so it
  must be done as an x13/p18 atlas update, not silently inside this helper branch. Agent-22 (p88
  parity helper) agreed in `#p88` to keep native `U+00D7` and report `text_missing_glyphs=1` honestly
  rather than revert the value to unfaithful ASCII `x`.

### 4. Residual visual/layout differences observed (not fixed here)

- The host `settings_basic` / `settings_sound` / `settings_confirm` frames still draw a large
  ornamental panel/frame widget at top-centre that covers the three tab buttons, the description line
  and the first two right-column rows (Camera Sensitivity / Invert Camera), and the language grid's
  first two rows on `settings_language`. The original captures show the tabs/description/rows fully
  visible. This is a layout/render issue (`WB_Setting` embedded `WB_MainGame_DialogueText` / panel
  frame geometry or visibility), outside the content-composer slice.
- `Default` renders as a pink filled button, `Quit Game` (title layer) bleeds through faint red at the
  bottom-left of the settings frames, and `Confirm`/`Back` are flat grey vs the original outlined
  style. These were present before this change and are also outside this slice.
- `Invert Camera` value text is runtime-correct (`Off`) but renders visually like `ON` at 18 px; this
  is unchanged from baseline (`Off` in both) and is a separate glyph/rendering question.
- Event-driven tab/page changes (for example replaying a click on `TabSound` via `--events`) do not
  automatically re-run the composer; callers can invoke the exposed `apply_runtime_content(tab)` after
  changing the active page. All committed scenarios go through `apply_scenario()` and need no extra
  call.

## Changes

| File | Change |
| --- | --- |
| `src/ui/flow/ui_runtime_content.h` / `.cpp` | Added `recorded_settings_content_state(text_language, active_tab)` with the captured original defaults and resolution pair lists; comment records the capture sources. |
| `src/ui/flow/ui_flow_runtime.h` / `.cpp` | Included `ui_runtime_content.h`; added `UiFlowRuntime::apply_runtime_content(settings_tab, error)` and invoked it at the end of `apply_scenario()` with the tab derived from the scenario `set_switcher_index` op and locale from `language_`. |
| `src/ui/tests/test_ui_p88_runtime_content.cpp` (new) | Three host tests: recorded-default values vs original capture strings; scenario composition for `settings_basic`, `settings_sound`, `settings_language`, `settings_confirm`, `language_select`, `boot` (texts, tab state, heading/description/Confirm/Back, focus, 266/84 node counts, 15 language roots, no `VALUE`/`50`, re-apply idempotency); flow-language localization (`ja`) with numeric/option values staying recorded. |
| `src/ui/tests/CMakeLists.txt` | Added `test_ui_p88_runtime_content.cpp` to `DG_UI_TEST_SOURCES`. |
| `analysis/ui/runtime/p88_agent56_runtime_content.json` (new, 24,329 bytes, sha256 `d00b4161d020bb95d03d250d77c298b060c1cabb3c467c55c23f0a33ca4b2c99`) | Derived evidence: recorded defaults, per-scenario before/after FNV-1a + PNG sha256 + node counts + error counters for the 6 rendered scenarios, and all 28 scenarios' fixed hashes/counters. |

No binding JSON, layout JSON, atlas manifest, localization table, `ui_parse.cpp`, parity script or
capture file was modified.

## Verification

### Build

Windows VM `a56`, MSVC 2022 Enterprise `cl` 19.44.35230 (x64), CMake 3.31.6, Ninja 1.13.2, Python
3.12.10. Build executed through `C:\dgps4-cache\p88\build2.cmd`:

```bat
call "C:\Program Files\Microsoft Visual Studio\2022\Enterprise\VC\Auxiliary\Build\vcvars64.bat" >nul
cd /d C:\dgps4-a56\repo
cmake -S . -B build\host -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON
ninja -C build\host dg_ui_tests dg_ui_real_flow_demo
```

Output tail (`C:\dgps4-cache\p88\host_build5.log`): configure done (1.4 s), generate done (0.5 s),
`[1/3] Building CXX object src\ui\tests\CMakeFiles\dg_ui_tests.dir\test_ui_p88_runtime_content.cpp.obj`,
`[2/3] Linking CXX executable bin\dg_ui_tests.exe`. Built binaries:
`build/host/bin/dg_ui_tests.exe` (2,817,024 bytes) and `build/host/bin/dg_ui_real_flow_demo.exe`
(911,360 bytes).

### C++ tests

Command:

```powershell
build\host\bin\dg_ui_tests.exe --out-dir C:\dgps4-cache\p88\ui_test_output
```

Result: `dg_ui_tests: passed=119 failed=0 skipped=0 total=119` (verified on three consecutive runs;
the output directory must already exist because several pre-existing artifact tests write PPM/report
files into it). New tests passing:
`p88_recorded_settings_content_state_matches_original_captures`,
`p88_flow_scenarios_compose_real_settings_and_language_content`,
`p88_flow_runtime_content_follows_flow_language`.
Written artifact `C:\dgps4-cache\p88\ui_test_output\p88_runtime_content_wiring.txt`:

```text
p88 runtime content wiring (recorded original defaults)
settings_basic: nodes=266 tab=0 quality=LOW window=BORDERLESS resolution=960x720 fps=30FPS effect=On text=Normal sensitivity=30 invert=Off fov=80 speed=100% keyboard=QWERTY
settings_sound: nodes=266 tab=1 master=100 bgm=100 se=100 voice=100
settings_language: nodes=266 tab=2 languages=15 selected=English
settings_confirm: settings layer nodes=266 resolution=960x720 sensitivity=30 speed=100% dialog=Apply settings?
language_select: nodes=84 languages=15 selected=English decide=Confirm
boot: asset=WB_Boot layers=1 (no settings/language content target)
errors=0
```

(The `resolution=960x720` in the text artifact is the terminal's cp1252 rendering of the UTF-8
`960×720` string; the test asserts the U+00D7 bytes `"960\xC3\x97" "720"`.)

### Offline Python suites (all unchanged inputs/outputs)

| Command (cwd `repo`) | Result |
| --- | --- |
| `python tools/ui/build_p18_flow_bindings.py --check` | OK, bindings 294,157 bytes, sha256 `33400a83c4982088ff95917b4bec00e843b061e33ecf8e16cd6e59bedaa8adb4` |
| `python tests/ui/test_p18_agent8_content.py` | Ran 10 tests, OK |
| `python tests/ui/test_p18_agent36_flow_golden.py` | Ran 18 tests, OK (skipped=1 live) |
| `python tests/ui/test_p18_capture_evidence.py` | Ran 5 tests, OK |
| `python tests/ui/test_p18_agent29_parity.py` | Ran 28 tests, OK |
| `python tests/ui/test_p18_agent49_audit.py` | Ran 17 tests, OK |
| `python tests/ui/test_recovered_ui_flow.py` | Ran 24 tests, OK |
| `python tests/ui/test_p18_agent17_font_text_parity.py` | Ran 16 tests, OK (skipped=2 cache-dependent) |

### Host frame renders (real bundle + real atlas, 960×540, `--clear 0x101018FF`, quad backend)

Command pattern (run for all 28 scenario ids from `dg_ui_real_flow_demo.exe --list-scenarios`):

```powershell
build\host\bin\dg_ui_real_flow_demo.exe --scenario <id> --repo C:/dgps4-a56/repo `
  --pack-dir C:/dgps4-cache/bundle --pages-dir C:/dgps4-cache/analysis/fonts/atlas `
  --width 960 --height 540 --clear 0x101018FF `
  --out C:/dgps4-cache/p88/fixed_all/<id>.png --json C:/dgps4-cache/p88/fixed_all/<id>.json
```

All 28 scenarios exited 0 with empty `last_errors`; 26/28 have every error counter 0. Before/after for
the six content scenarios (`baseline` = built at base `486a7c44` before edits, `fixed` = this commit):

| Scenario | Baseline FNV-1a | Fixed FNV-1a | Nodes (base → fixed) | Counters (fixed) |
| --- | --- | --- | --- | --- |
| `boot` | `0x0A3C3402444A4290` | `0x0A3C3402444A4290` (unchanged) | `[12]` → `[12]` | all 0 |
| `language_select` | `0xFD49106CA8BAF339` | `0xFD49106CA8BAF339` (unchanged) | `[84]` → `[84]` | all 0 |
| `settings_language` | `0x4851542C66038118` | `0x4851542C66038118` (unchanged) | `[73,266]` → `[73,266]` | all 0 |
| `settings_basic` | `0x3B9BFF532F2521A6` | `0xEF1D4AE386A6A538` (changed) | `[73,191]` → `[73,266]` | `text_missing_glyphs=1`, `text_replacement_glyphs=1`, all others 0 |
| `settings_sound` | `0xB46BF965C9438713` | `0xEE6679A636E51F60` (changed) | `[73,191]` → `[73,266]` | all 0 |
| `settings_confirm` | `0x707F00962835EE6E` | `0xD638DF3F3152833A` (changed) | `[73,191,12]` → `[73,266,12]` | `text_missing_glyphs=1`, `text_replacement_glyphs=1`, all others 0 |

Fixed PNG sha256 (full values in `p88_agent56_runtime_content.json`): `settings_basic`
`8036ae63b6b81129…`, `settings_sound` `70122dea360d3435…`, `settings_confirm`
`4eaa1eed1eaed396…`; unchanged `boot` `53d88d1d19763d4e…`, `language_select`
`28a09e1ab2b2468c…`, `settings_language` `cec2b423d30f4892…`. Baseline and fixed JSON/PNG outputs
remain cached at `C:\dgps4-cache\p88\{baseline,fixed,fixed_all}\` (not committed).

Visual checks of the rendered PNGs confirm the runtime/frame text state: `settings_basic` has
`Graphics Quality LOW`, `Display Settings BORDERLESS`, `Resolution 960?720` (native `960×720`
with U+00D7 drawn as the replacement `?`), `Frame Rate 30FPS`, `Special Effects On`, `Text Speed Normal`,
`Frame Rate 30FPS`, `Special Effects On`, `Text Speed Normal`, `Exploration FOV 80`, `Movement Speed
100%`, `Keyboard QWERTY`, `Camera Sensitivity 30` (the tabs/description and the first two right-column
rows, including BORDERLESS/Camera Sensitivity, are covered by the residual panel overlay in the
pixels); `settings_sound` shows `Master Volume 100` and `Music 100` (SE/Voice hidden by the overlay);
`settings_confirm` shows the populated settings layer under the `Apply settings? Yes/No` dialog.

## Handoff / Next steps

1. **Owner merge + evidence refresh**: merge `agent-56/help-p88` (base `486a7c44`). Existing
   `analysis/ui/runtime/p18_agent36_flow_golden.json` still records the old `fnv1a64` hashes for
   `settings_basic`, `settings_sound`, `settings_confirm`; its offline unit suite passes, but a live
   golden recapture and the p88 parity run should use the new hashes from
   `analysis/ui/runtime/p88_agent56_runtime_content.json` (rendered PNGs/JSONs are in
   `C:\dgps4-cache\p88\fixed_all\` on VM `a56`, 28 frames; agent-22's parity harness can scp them or
   regenerate on `a33` once the branch is merged).
2. **Atlas `U+00D7` coverage (x13/p18 follow-up)**: add `0x00D7` to the composite UI codepoint corpus
   used by `tools/assets/bake_font_atlas.py` (it is a runtime-formatted literal, so neither layouts nor
   localization tables supply it), rebake the atlas, and refresh the pinned atlas hashes/fragments in
   the p18 agent-17/agent-36 evidence. Then `960×720` will render directly and
   `text_missing_glyphs`/`text_replacement_glyphs` drop to 0 for `settings_basic`/`settings_confirm`.
   Until then the p88 owner should report those two frames with the 1 missing-glyph counter and the
   `960?720` pixel diff honestly.
3. **Residual WB_Setting layout/render work (owner/other slice)**: remove or fix the top-centre
   ornamental panel frame covering tabs/description/rows 1-2 (and the language grid rows 1-2), fix tab
   /Default/Confirm/Back styling and title-layer bleed, and investigate the `Off` glyph rendering.
4. **Events**: if event replay switches settings tabs/pages (`TabSound`/`TabLanguage` clicks), call
   `UiFlowRuntime::apply_runtime_content(tab)` after the event until the navigation handler invokes it.
