# p18 — helper agent-29: UI-only p02 parity residual analysis

## Summary

Built and ran a reproducible UI-only parity residual harness for the host
real-asset UI renderer against the curated p02 screenshots, per the owner's
assignment ("p02 parity residual analysis — build/extend region/UI-only
comparison against p02 shots, 3D/movie background excluded & documented,
quantify per-screen residuals vs owner frames").

The harness renders each unique candidate frame three times (default clear
`0x101018FF`, black `0x000000FF`, white `0xFFFFFFFF`). Because source-over
compositing is affine in the clear colour, `white - black = (1 - alpha)*255`
gives an exact per-pixel coverage matte of the real UI layer without touching
renderer internals. Pixels are split into `none` (background/scene only,
excluded), `opaque` (fully covered UI, background-independent, compared
against the p02 reference) and `translucent` (partially transparent UI; its
composite over the absent background cannot be reproduced, reported for
context only). The 13 pairs are p22's 10 baseline pairs (identical
candidate/reference mapping, directly comparable) plus 3 supplementary aligned
pairs. Full-frame p52 comparison is reproduced alongside for every pair.

Headline result: full-frame parity is **FAIL 13/13** at the p52 default
profile (same as p22; 10/10 baseline metrics identical to p22). On the opaque
UI mask only 3 pairs pass the calibrated triage thresholds
(`UI_NEAR_MATCH`): `title` (MAE 2.68), `result_level` (4.89) and
`title_default` (3.33). All other aligned pairs are `UI_RESIDUAL`, and three
p22 baseline pairs (`settings_language`, `result_gauge`, `search_talk`) are
semantic pairing errors in p22 (reference is a different screen), not
renderer regressions. Residual causes are documented per screen from the
demo JSON stats, measured geometry and visual inspection (settings, pause,
language select, result, title tone, gameplay roots, unrendered
video/material/sprite brushes, runtime-populated content).

## Findings

Evidence file: `analysis/ui/runtime/p18_agent29_parity.json` (116327 B,
sha256 `b6231b97b942dfe7cf262f7cbea43e911fac256bb3c7ed29a867baf8f613e82d`,
schema `dgps4.p18_agent29_parity/1`).

1. **Matte math holds for all frames**: for every pair
   `alpha_channel_spread_gt2_pixels = 0` (per-channel `W-B` deltas agree
   within 2 levels), confirming the linear source-over model. Every frame
   rendered with `placeholders=0`, `unresolved=0`, `upload_failures=0`,
   `glyph_page_failures=0`, `text_missing_glyphs=0`, `lookup_misses=0`.
2. **Determinism / cross-check**: default-clear captures are sha256-identical
   to p22 committed evidence for 10/10 baseline candidates; full-frame p52
   metrics match p22 10/10; a fresh `run` into a clean directory reproduced
   the committed evidence **byte-identically** (116327 B both).
3. **p22 pairing mismatches** (baseline pairs kept for comparability but
   flagged `mapping=mismatch`):
   - `settings_language`: `WB_LanguageSelect` vs `012_settings_language.png`
     (that shot is the Settings → Language Settings tab, not the language
     select modal). Correct replacement: `language_select` vs `002_probe_02.png`.
   - `result_gauge`: `WB_GameOver` vs `121_after_level_ok2.png` (level-up
     result, not game over). 121 is already correctly paired with
     `WB_SoulResult` as `result_level`.
   - `search_talk`: `WB_SearchLevelRoundBanner` vs `152_search_talk_d1.png`
     (search dialogue scene; banner covers only 0.7% of the frame).
4. **Per-pair UI-only results (opaque mask)**:

   | id | mapping | opaque% | MAE | changed% | content chg% | verdict |
   | --- | --- | --- | --- | --- | --- | --- |
   | title | aligned | 48.3 | 2.68 | 4.4 | 5.4 | UI_NEAR_MATCH |
   | title_default | aligned | 48.3 | 3.33 | 5.9 | 7.4 | UI_NEAR_MATCH |
   | result_level | aligned | 38.5 | 4.89 | 3.7 | 5.4 | UI_NEAR_MATCH |
   | settings | aligned | 75.9 | 39.37 | 50.6 | 74.1 | UI_RESIDUAL |
   | settings_ingame | aligned | 75.9 | 39.38 | 51.7 | 74.1 | UI_RESIDUAL |
   | pause_menu | aligned | 78.8 | 18.39 | 25.5 | 27.2 | UI_RESIDUAL |
   | language_select | aligned | 100.0 | 9.58 | 8.8 | 90.4 | UI_RESIDUAL |
   | bar_idle | aligned_partial | 3.1 | 90.26 | 84.6 | 88.5 | UI_RESIDUAL |
   | search_bar | aligned_partial | 0.5 | 178.67 | 99.8 | 99.8 | UI_RESIDUAL |
   | drink_choose | aligned_partial | 0.5 | 125.75 | 95.7 | 95.7 | UI_RESIDUAL |
   | settings_language | mismatch | 100.0 | 43.45 | 80.8 | 100.0 | UI_RESIDUAL |
   | result_gauge | mismatch | 100.0 | 5.64 | 4.9 | 16.0 | UI_RESIDUAL |
   | search_talk | mismatch | 0.7 | 120.78 | 100.0 | 100.0 | UI_RESIDUAL |

   Thresholds (`opaque MAE <= 8.0`, `changed <= 6%`, `content changed <= 10%`)
   were calibrated on this snapshot as triage labels, not an acceptance gate;
   calibration table is in `docs/ui/p18_agent29_parity.md` §2.
5. **Key residual findings (each backed in docs §5)**:
   - **title/title_default**: geometry aligned (logo magenta rows 147–238 in
     candidate and both refs); dominant residual is logo tone — 7667 changed
     px, mean candidate (60.1,20.0,41.9) vs reference (78.0,24.1,53.7), same
     for both references; plus state labels/buttons ("DEMO" vs "Ver.1.0.2",
     Continue enabled in 139 / grey disabled in 006 vs candidate dark/red,
     Delete Save Data label). `M_EventScript` video brush unrendered; 48.1%
     of frame is `none` (candle background excluded).
   - **result_level**: near-match carried by the aligned frame; inner content
     cell r1c1 MAE 106.4 / 98% changed — stat rows ~20–26 px higher, OK
     button 43 px higher and 54 px wider, row order differs, values default
     `0 (+0)`; missing cup/progress bar/`LEVEL 1/20`/help composite.
   - **settings / settings_ingame** (same numbers from title and in-game
     references): values show static default `VALUE`/`50` instead of
     `LOW/BORDERLESS/960×720/30FPS/On/Normal/QWERTY/80/100%`; missing
     `Camera Sensitivity`/`Invert Camera` rows and `SETTINGS` banner/description
     `Change general settings.`/`Default` button; middle tab pink blob
     without label; description `Just the wa` ~35 px too high; no focus
     outline (`focus_outlines=0`); Confirm button 84 px tall vs 29 px in ref;
     Back button misplaced.
   - **pause_menu**: default CDO values (155 vs 84, LEVEL 10 vs 1/20, Max Hand
     Size 12 vs 2), overlapping/missing stat rows, missing `Settings` button,
     missing cup icon/progress bar (`T_GLASS_A_TYPEA_LOOP_0001_Sprite` in
     `sprite_brush_resources`, undrawn), missing `Lost in thought?`/`Level 1
     Round 2`, candidate-only Japanese tutorial text visible; worst cells
     r1c1 35.9 / r0c1 30.5.
   - **language_select**: candidate renders only Confirm + opaque black
     backdrop (9/9 nodes, 1 tex, 1 solid, 7 glyphs); 15 language buttons are
     runtime-generated and missing; mascot `MI_Boot_Fam_ChromaKey` material
     brush undrawn; Confirm pink core 88 px tall vs 29 px in ref, same width,
     centred 14 px lower.
   - **Hypothesis for owner/59**: Confirm/Back buttons in overlay slots
     auto-size ~3x too tall from the button brush image size; needs the real
     WidgetStyle desired-size rules (observed in settings + language_select).
   - **Gameplay roots** (`bar_idle`, `search_bar`, `drink_choose`):
     96.7–99.3% of the frame is `none` (3D scene/mascot/art absent); the tiny
     opaque HUD region still shows default/unpopulated state. These pairs
     cannot get a meaningful UI-only verdict until a runtime-composed frame
     or region-restricted comparison exists.
   - Exploratory frames also showed `WB_MainGame_DrinkResult` and
     `WB_SearchMode` draw 0 calls standalone (runtime-bound composites).
6. **Owner frames / agent-17**: `git ls-remote origin` at evidence time showed
   `agent-32/p18` still at `ce45240` and `helpers/p18/agent-17` still the
   empty orphan snapshot (`ffdb94f`); no canonical owner capture directory or
   independent replay hashes were available to cross-check against yet. The
   harness is written to rerun on any `--out-dir` (owner frames use the same
   `p22_capture_evidence.py` candidate names), so `analyze`/`check` can be
   pointed at the owner's canonical frames once pushed.

## Changes

New helper-prefixed files only (no owner/helper files touched; owner-reserved
paths `src/ui/flow/ui_flow_runtime.*`, `tools/ui/build_p18_flow_bindings.py`,
`src/ui/demo/real_flow_demo.cpp`, `tools/ui/p18_capture_evidence.py`,
`analysis/ui/runtime/p18_*`, `docs/ui/p18_*.md`, `reports/tasks/p18.md` and
all golden PNGs untouched):

- `tools/ui/p18_agent29_parity.py` (45623 B, sha256
  `62f91678b443d277386f5dc82e8bcc1aedf1a73ad5a019c32be5ad0902007e71`):
  stdlib-only CLI with `run` (capture default/black/white + analyze),
  `analyze` (existing frames) and `check` (fresh analysis vs committed
  evidence). Reuses committed `tools/parity/dgimage.py`; invokes
  `tools/parity/imgdiff.py` for full-frame verdicts. Emits matte, UI-only
  metrics (MAE/RMSE/PSNR/changed/exact/luma correlation/content-changed/
  content-only counts), 3x3 region grid, bbox, changed decomposition, capture
  stats, p22 cross-check.
- `analysis/ui/runtime/p18_agent29_parity.json` (116327 B, sha256
  `b6231b97b942dfe7cf262f7cbea43e911fac256bb3c7ed29a867baf8f613e82d`):
  deterministic evidence, no machine-specific paths.
- `tests/ui/test_p18_agent29_parity.py` (20955 B, sha256
  `9544adc2a7477735f73116660c865f277a1cd5a5b236bcad743be36d35715d72`):
  28 stdlib tests (pair table vs p22 `PARITY_PAIRS`, golden manifest, layout
  catalog, matte classification thresholds, spread counter, metric/content
  math, verdict thresholds, synthetic 3x3 frame analysis, summary helpers,
  committed evidence schema/consistency/no-paths/expected verdicts).
- `docs/ui/p18_agent29_parity.md`: method, dual-clear math, metrics and
  threshold calibration, pair table with mapping notes, full result tables
  (UI-only, full-frame, changed decomposition, worst cells, capture stats),
  per-screen residual findings with confirmed vs hypothesis labels, blockers
  and next steps, reproduce commands.
- `reports/helpers/p18-agent-29.md`: this report.

Branch `agent-29/help-p18` contains merge commit `8188cd7` bringing in owner
checkpoint `ce45240` (needed for the real-asset demo build) on top of the
helper base `8befb13`, plus these new files.

## Verification

Run on a29 (Windows, Python 3.12.10, MinGW g++ 14.2.0 host build at
`build\host\bin\dg_ui_real_demo.exe`; caches: `C:\dgps4-cache\bundle`,
`C:\dgps4-cache\analysis\fonts\atlas`, `C:\dgps4-cache\p02\analysis\rev\captures\shots`):

```text
python tools\ui\p18_agent29_parity.py run \
  --demo build\host\bin\dg_ui_real_demo.exe --bundle C:\dgps4-cache\bundle \
  --pages-dir C:\dgps4-cache\analysis\fonts\atlas \
  --p02-shots C:\dgps4-cache\p02\analysis\rev\captures\shots \
  --out-dir C:\Users\RDP\AppData\Local\Temp\opencode\p18a29\run_fresh2 \
  --evidence C:\Users\RDP\AppData\Local\Temp\opencode\p18a29\run_fresh2_evidence.json
-> wrote run_fresh2_evidence.json 116327 bytes; fresh_run_bytes_equal True
   vs analysis/ui/runtime/p18_agent29_parity.json

python tools\ui\p18_agent29_parity.py analyze --out-dir <frames> --p02-shots <shots> \
  --evidence analysis\ui\runtime\p18_agent29_parity.json
-> wrote 116327 bytes; summary: pairs_total 13, owner_baseline 10,
   supplementary 3, full_frame_pass 0, full_frame_fail 13,
   ui_near_match_pairs [title, result_level, title_default],
   p22_cross_check capture_sha256 10/10 matched (0 mismatches),
   full_frame_metrics 10/10 matched

python tools\ui\p18_agent29_parity.py check --out-dir <frames> --p02-shots <shots> \
  --evidence analysis\ui\runtime\p18_agent29_parity.json
-> check: OK - p18_agent29_parity.json matches fresh analysis (116327 bytes, 13 pairs)

python tests\ui\test_p18_agent29_parity.py -v
-> Ran 28 tests ... OK
```

Raw `dg_ui_real_demo` captures (24 frames = 12 unique candidates × 3 clears;
`WB_LanguageSelect_960` and `title_quad_960` reused across pairs) were
generated by the script's `run` mode; capture PNGs/JSONs stay outside the repo
in `C:\Users\RDP\AppData\Local\Temp\opencode\p18a29\frames\`.

Local repo gate caveats (unrelated to this slice, pre-existing environment):
`python tools\ci\validate_repo.py --quick` on a29 ended `24 passed, 2 failed,
10 skipped`:
(a) `asset-pipeline-gate` — `tests/assets/test_convert_fonts.py` expects
`C:\dgps4-cache\analysis\fonts\converted\pak\...\Oswald-Medium.ttf`, which is
not present on a29 (only the atlas + bundle were copied from agent-32);
(b) `repo-hygiene-tests` — `test_cli_working_tree_clean` asserts
`board_tasks == 140` vs the live board's 225. Both failures are outside the
files changed here; this slice's tests and `check` pass.

## Handoff / Next steps

- **Owner agent-32**: adopt or reconcile the UI-only triage view with
  `tools/ui/p18_capture_evidence.py`; rerun
  `python tools\ui\p18_agent29_parity.py analyze --out-dir <owner frames dir>
  --p02-shots <p02 shots> --evidence <path>` on the canonical owner frames
  once pushed (candidate names assumed identical to p22). Decide whether
  `settings_language`, `result_gauge`, `search_talk` should be re-paired in
  p22/p18 tables; consider adding `language_select`, `title_default`,
  `settings_ingame` (or equivalents) to the official parity set.
- **For renderer owners (agent-32/59)**: (1) button auto-size height ~3x
  (Confirm in settings/language_select, hypothesis: button brush desired
  size); (2) title logo darker than original (mean over changed 60/20/42 vs
  78/24/54) — check logo brush tint/opacity or missing glow; (3) settings
  header/description/default/focus rendering and middle tab brush;
  (4) video/material/sprite brushes still undrawn (`M_EventScript`,
  `MI_Boot_Fam_ChromaKey`, `T_GLASS_A_TYPEA_LOOP_0001_Sprite`); (5) confirm
  overlay focus outline rendering (0 focus outlines on settings/pause).
- **For flow/runtime owners**: runtime-populated values/lists/panels
  (settings option values + right-column rows, pause stats/buttons/header,
  result stat values/row order/header composite, language list items,
  0-call `WB_MainGame_DrinkResult`/`WB_SearchMode`).
- **For agent-17**: when the independent replay produces frames, run
  `p18_agent29_parity.py check` or compare the default-clear sha256/fnv1a64
  against the 10 baseline captures recorded in
  `p18_agent29_parity.json` (matched p22 10/10 here).
- **Reference gaps**: capture p02 screen-matching references for
  `WB_GameOver`, `WB_SearchLevelRoundBanner`, a gameplay HUD/full composite
  (`WB_MainGame`/`bar_drink`/search result) before claiming parity for them.
- **PS4**: all evidence is host x86-64 quad software rendering (960x540);
  PS4/OpenGNM equivalence remains console-PENDING.
