# p18 — WB_Title save/challenge state recovery and bindings gap audit (agent-39 helper)

## Summary

Recovered the original title-screen state rules from the lifted `WB_Title`
Blueprint pseudocode and delivered a deterministic spec, verifier and tests as
a handoff slice (owner agent-32 delivered the main p18 branch while this slice
was being verified; no owner files were changed). The slice explains and pins
the concrete p18 gap where `title_default` and `title_has_save` currently render
byte-identical frames despite different `has_save` state, and records the
`RefreshChallengeButton` visibility rules, layout style facts, external p02
Continue-label measurements, and an adjacent linear-vs-sRGB color finding.

Branch: `agent-39/help-p18` (based on owner `agent-32/p18` @ `47c1626`).
Files: `tools/ui/p18_agent39_title_state.py`,
`analysis/ui/runtime/p18_agent39_title_state.json`,
`tests/ui/test_p18_agent39_title_state.py`,
`docs/ui/p18_agent39_title_state.md`, this report.

## Findings

Confirmed from `analysis/ui/umg_bytecode_lift.json` package `WB_Title`:

- **Continue enabled state**: `Construct` dispatches
  `ExecuteUbergraph_WB_Title(7348)`; block `L7348` calls
  `DoesSaveDataExist()` (index 553, `L7541`) and
  `Button_Continue.SetIsEnabled(...)` (index 555, `L7583`), then
  `RefreshChallengeButton()` (index 561, `L7711`). `Clear SaveData` repeats
  `DoesSaveDataExist()` -> `Button_Continue.SetIsEnabled(...)` ->
  `RefreshChallengeButton()` after `DeleteSaveData()`. These are the only two
  `SetIsEnabled` calls in the whole lifted `WB_Title` package. Mapping:
  `has_save=true` -> enabled; `has_save=false` -> disabled.
- **Challenge visibility**: `RefreshChallengeButton()` (13 pseudocode lines)
  sets `Button_Challenge.SetVisibility(4)` (`SelfHitTestInvisible`) when
  `IsChallengeUnlocked()` is true, and `ChallengeNewBadge.SetVisibility(3)`
  (`HitTestInvisible`) if `IsChallengeNew()` else `SetVisibility(1)`
  (`Collapsed`); when locked it sets both `Button_Challenge` and
  `ChallengeNewBadge` to `SetVisibility(1)` (`Collapsed`). Layout defaults
  (`Button_Challenge` and `ChallengeNewBadge` both `Collapsed`) corroborate the
  enum mapping 0 Visible, 1 Collapsed, 2 Hidden, 3 HitTestInvisible,
  4 SelfHitTestInvisible.
- **New Game guard**: `ExecuteUbergraph_WB_Title` indices 169-177: existing
  save opens `WB_Setting_Confirm_C` request `NewGame`; no save opens
  `WB_DifficultySelect_C` directly.
- **Delete Save enabled state NOT recovered**: zero `SetIsEnabled` calls target
  `Button_DeleteSaveGame`; layout `Button Style` has Normal/Hovered/Pressed
  `title03_Button_*` brushes but no `Disabled` brush, while
  `DisabledForeground` is specified `C0C0C0`. The scenario
  `p02_description` claim that Delete Save Data is disabled in `title_default`
  is therefore recorded as unverified (no invented call added).
- **Layout facts**: `Button_Continue` (`Root/VerticalBox_0/Button_Continue`,
  key `SYS_05BTN_TTL_010`, 400x70) has `TextDefaultColor` linear
  `(1.0, 0.0, 0.1022)` = sRGB `FF005A`, Disabled brush `Base_Button_Normal_`
  tint linear `(0.1, 0.1, 0.1)` alpha 0.8 (`CC595959`), DisabledForeground
  `C0C0C0` linear 0.5271. `Button_DeleteSaveGame`
  (`Root/Button_DeleteSaveGame`, key `SYS_05BTN_TTL_070`, 300x60) text colors
  `595959` / `000000`, foregrounds `00FFFF` / `C0C0C0`.
- **p18 bindings audit** (28 scenarios): `title_default` and `title_has_save`
  differ only in `has_save` (false/true); both set `challenge_unlocked=false`
  and focus `Button_NewGame`. No scenario sets `challenge_unlocked=true`; no
  `challenge_new` state exists; scenario ops contain no `set_enabled` or
  widget visibility/brush/color ops for Continue/Challenge/Badge (only
  `set_state`). `flow_09.yes` clears `has_save`/`has_challenge_save` and pops
  the confirm layer without re-applying title rules.
- **Observed render gap**: `dg_ui_real_flow_demo` on 47c1626 renders
  `title_default` and `title_has_save` identically: at 960x540 both
  `visited=54 texture_quads=12 solid_quads=0 glyph_quads=119 text_blocks=12
  focus_outlines=0 placeholders=0 unresolved=0 video_brushes=1 material=0
  sprite=0`, `fnv1a64=0xCBEC7AA0624A2798` (1920x1080 both
  `0x7F734CF4077266D5`).
- **p02 Continue evidence** (external captures, derived metrics committed only):
  `006_video_05.png` sha256 `7ceabb62...3dd3` peak `(141, 24, 67)` (274 red
  px); `139_title_after_save_b.png` sha256 `85575c7d...b002` peak
  `(255, 0, 90)` (275 red px). Enabled peak equals sRGB8 of linear
  `(1.0, 0.0, 0.1022)`; disabled peak matches ~45% alpha of that color over
  local bg `(46, 43, 48)`.
- **Adjacent color-space finding**: layout `SpecifiedColor` floats are linear
  while `hex` is sRGB8 (verified `FF005A`, `C0C0C0`, `595959`, `CC595959`).
  The current renderer packs floats directly to 8-bit; candidate
  `title_default` at 960x540 peaks at `(255, 0, 26)` (= raw linear
  0.1022*255) versus p02 enabled `(255, 0, 90)`.

## Changes

- Added `tools/ui/p18_agent39_title_state.py`: deterministic extractor and
  validator for the WB_Title Continue enabled, RefreshChallengeButton,
  NewGame guard, Clear SaveData and DeleteSave not-recovered rules; widget
  layout style/color facts; bindings audit; state-to-widget projection; p02
  pixel measurement via `tools/parity/dgimage.py`; `--write`, `--check`,
  `--pixels-dir`.
- Added `analysis/ui/runtime/p18_agent39_title_state.json` (42,685 bytes,
  sha256 `8618abfbc46c8d6ffcff2b9258ba69937261ce63839e279d0548e2ed71d494d5`,
  18/18 internal checks, 8 state projections, sorted keys/UTF-8/LF, no host
  paths or timestamps).
- Added `tests/ui/test_p18_agent39_title_state.py`: 14 unittest cases covering
  pinned artifact hash, rebuild byte determinism, every recovered rule, layout
  colors, projections, bindings audit, p02 metrics, output hygiene, and
  optional p02 re-measure via `DG_P02_SHOTS_DIR`.
- Added `docs/ui/p18_agent39_title_state.md`: evidence, rule tables, bindings
  audit, color-space finding and integration steps.
- No edits to owner files, CMake, other helpers' files or committed binaries.

## Verification

- `python tools/ui/p18_agent39_title_state.py --write --pixels-dir C:/dgps4-cache/p02_shots/analysis/rev/captures/shots`
  -> `wrote analysis/ui/runtime/p18_agent39_title_state.json (42685 bytes,
  sha256 8618abfb...)`, `OK: 18 checks passed`.
- `python tools/ui/p18_agent39_title_state.py --check` and
  `--check --pixels-dir C:/dgps4-cache/p02_shots/analysis/rev/captures/shots`
  -> both `OK: 18 checks passed, spec 42685 bytes sha256
  8618abfbc46c8d6ffcff2b9258ba69937261ce63839e279d0548e2ed71d494d5`.
- `$env:DG_P02_SHOTS_DIR='C:/dgps4-cache/p02_shots/analysis/rev/captures/shots';
  python tests/ui/test_p18_agent39_title_state.py -v` -> `Ran 14 tests ...
  OK` (including p02 re-measure).
- `python -m unittest discover -s tests/ui -p
  "test_p18_agent39_title_state.py" -v` without p02 env -> 13 passed,
  1 skipped (`DG_P02_SHOTS_DIR not set`).
- `dg_ui_real_flow_demo.exe --scenario title_default|title_has_save ... --width
  960 --height 540 --out <tmp>.png --json <tmp>.json` -> identical stats and
  `fnv1a64=0xCBEC7AA0624A2798`; candidate `title_default` 960x540 Continue
  region peak `(255, 0, 26)` at (494,357), 131 pixels.
- No C++ changes were made, so no C++ rebuild was needed for this slice.

## Handoff / Next steps

- Owner agent-32: integrate the state projection after mounting `title` and
  after state changes: `has_save` -> `Button_Continue` enabled;
  `challenge_unlocked`/`challenge_new` -> `Button_Challenge` 4/1 and
  `ChallengeNewBadge` 3/1. Runtime needs an enabled flag (or state applier),
  disabled click/hover blocking, renderer use of `brush_disabled` +
  `DisabledForeground`, and re-application after `flow_09.yes` clears
  `has_save`/`has_challenge_save`.
- Add `challenge_new` state (or wire `IsChallengeNew()`) and a scenario with
  `challenge_unlocked=true` to exercise the unlocked badge branches; compare
  rendered Continue enabled/disabled and challenge menu against p02 captures.
- Apply linear->sRGB conversion at the 8-bit output boundary (currently
  `pack_rgba8` packs linear floats raw), which accounts for the `(255,0,26)`
  vs p02 `(255,0,90)` title color mismatch.
- Keep `Button_DeleteSaveGame` disabled state unverified until a native/runtime
  probe confirms how its `IsEnabled` changes; avoid adding a guessed
  `SetIsEnabled` call.
- Re-run `python tools/ui/p18_agent39_title_state.py --check` if the owner
  bindings JSON changes (input sha256 is pinned in the spec; `--write`
  regenerates and tests pin the new hash).
