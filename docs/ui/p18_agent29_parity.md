# p18 helper (agent-29) — UI-only p02 parity residual analysis

Task: `p18` (real UI screen/widget flow). Helper slice:
`tools/ui/p18_agent29_parity.py`, `analysis/ui/runtime/p18_agent29_parity.json`,
`tests/ui/test_p18_agent29_parity.py`, this document and
`reports/helpers/p18-agent-29.md`.

Scope of this slice: **measure and explain** the residual between the host
real-asset UI renders and the curated p02 reference screenshots with the live
3D scene / movie background excluded and documented. It does not change
renderer or flow code (owned by agent-32, agent-59, agent-7) and does not
replace the owner's p02 parity report or golden-capture tool; it is an
independent, reproducible measurement harness and evidence file.

## 1. Evidence files and determinism

| File | sha256 | Bytes |
| --- | --- | --- |
| `tools/ui/p18_agent29_parity.py` | `62f91678b443d277386f5dc82e8bcc1aedf1a73ad5a019c32be5ad0902007e71` | 45623 |
| `tests/ui/test_p18_agent29_parity.py` | `9544adc2a7477735f73116660c865f277a1cd5a5b236bcad743be36d35715d72` | 20955 |
| `analysis/ui/runtime/p18_agent29_parity.json` | `b6231b97b942dfe7cf262f7cbea43e911fac256bb3c7ed29a867baf8f613e82d` | 116327 |

The evidence JSON contains no machine-specific paths (asserted by the unit
tests). It was produced with the real bundle and font atlas on a29:

* `C:\dgps4-cache\bundle` (ui/fonts/data/core/textures `.dgpack` + manifests,
  copied from agent-32; `ui_texture_index.json` 91 entries, 93/93 resolved).
* `C:\dgps4-cache\analysis\fonts\atlas` (48 files, 47 baked pages + manifest,
  copied from agent-32).
* `C:\dgps4-cache\p02\analysis\rev\captures\shots` (32 curated p02 PNGs
  extracted from `origin/agent-6/p02`; every reference sha256 used here
  matches `analysis/rev/captures/golden_manifest.json`).
* Candidate frames rendered by `build\host\bin\dg_ui_real_demo.exe`
  (`--backend quad`, 960x540) from the owner checkpoint `ce45240` merged into
  the helper branch (local merge `8188cd7`).

Independent reproduction checks (all run on a29):

1. `python tools/ui/p18_agent29_parity.py run ...` (fresh capture directory,
   fresh evidence path) and `analyze` against the existing capture directory
   produced **byte-identical** evidence JSON:
   sha256 `b6231b97b942dfe7cf262f7cbea43e911fac256bb3c7ed29a867baf8f613e82d`.
2. `python tools/ui/p18_agent29_parity.py check ...` reports
   `check: OK - p18_agent29_parity.json matches fresh analysis (116327 bytes, 13 pairs)`.
3. The default-clear 960x540 captures (`title_quad_960`, `settings_quad_960`,
   `WB_LanguageSelect_960`, `WB_GameMenu_960`, `WB_GameOver_960`,
   `WB_SoulResult_960`, `WB_MainGame_960`, `WB_MainGame_Board_960`,
   `WB_SearchLevelRoundBanner_960`) are sha256-identical to the committed
   p22 evidence (`analysis/ui/runtime/p22_capture_evidence.json`):
   **10/10 capture sha256 matched**.
4. For the 10 owner baseline pairs the full-frame p52 comparator result
   (verdict, ssim_luma, mae_rgb, psnr_db, changed_pixel_fraction,
   failing_tiles, hard_fail_tiles) is **10/10 identical** to the committed p22
   evidence.
5. `python tests/ui/test_p18_agent29_parity.py -v`: **28 tests OK**
   (pair table vs p22 `PARITY_PAIRS`, golden manifest, layout catalog, matte
   math, metric math, verdict thresholds, synthetic frame analysis, committed
   evidence consistency, no machine paths).

Owner `tools/ui/p18_capture_evidence.py` / owner golden frames and agent-17's
independent replay branch were not yet published on origin when this evidence
was generated (`git ls-remote`: `agent-32/p18` at `ce45240`,
`helpers/p18/agent-17` still the empty orphan snapshot). The tool takes
`--out-dir` and `--p02-shots`, so it can be rerun unchanged on the owner's
canonical capture directory once pushed.

## 2. Method — separating the UI layer from the absent background

`dg_ui_real_demo` draws only the UMG widget tree of a screen over a solid
clear colour using source-over compositing. The original p02 screenshots show
that UI composited over live 3D scenes, candles, character art, movies and
animated backdrops. A raw full-frame diff therefore fails mostly because the
background is absent, not because the UI is wrong (that is already the p22
conclusion: 10/10 full-frame FAIL at the default p52 profile).

This harness extracts the real UI layer's coverage matte without touching
renderer internals. Each unique candidate frame is rendered three times:

| Render | `--clear` | Pixel stored (RGB) |
| --- | --- | --- |
| default | `0x101018FF` | identical to the p22 golden frame |
| black | `0x000000FF` | `B(x,y) = premultiplied UI colour` |
| white | `0xFFFFFFFF` | `W(x,y) = B(x,y) + (1 - alpha(x,y)) * 255` |

Because source-over is affine in the clear colour, per pixel and per channel
`W - B = (1 - alpha) * 255`, so `alpha = 1 - mean_c(W_c - B_c) / 255`.
Pixels are classified as:

* **none** — `mean_c(W-B) >= 254` (`alpha < 1/255`): no candidate UI coverage;
  the pixel is entirely original background/scene, excluded.
* **opaque** — `mean_c(W-B) <= 2` (`alpha > 253/255`): fully covered by the
  candidate UI layer; the UI colour is background-independent and is compared
  against the reference RGB. `B` is the UI premultiplied colour over black
  (equal to the UI colour for opaque pixels).
* **translucent** — otherwise (`1/255 < alpha < 253/255`): the candidate UI is
  semi-transparent; the p02 composite mixes the UI with the original
  background behind it, which a UI-only frame cannot reproduce. Measured and
  reported for context only, **excluded from the UI-only verdict**.

Sanity: for all 13 pairs `alpha_channel_spread_gt2_pixels == 0` — every pixel's
three channel deltas `(W-B)` agree within 2 levels, confirming the linear
source-over model of the software quad sink (no per-channel anomaly).

### UI-only metrics (opaque mask)

* `mae_rgb` — mean absolute channel difference over 3 channels and all opaque
  pixels; `rmse_rgb` — root mean squared channel difference; `psnr_db` —
  `20*log10(255/rmse)` (null when RMSE is 0 — stored as `null` in JSON).
* `changed_pixels` / `changed_pixel_fraction` — pixels with max channel
  |Δ| > 16.
* `exact_match_pixels` / `exact_match_fraction` — pixels with max channel
  |Δ| <= 2.
* `max_abs_diff`, `luma_correlation` (Pearson on BT.601 luma; reported only —
  sharp ornament/AA at 3–16 level deltas can decorrelate luma without being a
  content mismatch).
* **content pixels / content-changed**: pixels inside the mask where the
  reference luma or the candidate (UI-over-black) luma exceeds `24/255`.
  `content_changed_fraction` = changed (>16) content pixels / content pixels;
  `content_only_reference_pixels` and `content_only_candidate_pixels` expose
  screens that share a decorative frame while showing different content.
* `regions_opaque` — 3x3 grid of the frame with per-cell opaque pixel count,
  MAE and changed fraction; `opaque_bbox_xyxy` — bounding box of the opaque
  mask.
* `changed_decomposition` — the full-frame changed pixels (>16) split by mask
  class (`none`, `opaque`, `translucent`) using the default-clear frame; this
  shows how much of the full-frame failure lies outside the candidate UI.
* `full_frame` — the p52 comparator (`tools/parity/imgdiff.py compare
  --no-heatmap`, default tolerance profile) on reference vs default-clear
  candidate, reproducing the official full-frame verdict.
* `capture` — summary of the demo JSON: asset/screen, nodes, drawn nodes, draw
  calls, texture/solid/glyph/shadow-glyph quads, text blocks, focus outlines,
  video/material/sprite brush counts, transformed nodes/quads, placeholders,
  unresolved, upload/glyph failures, library/font counters, resource lists and
  the default-clear PNG sha256/fnv1a64.

### UI-only triage verdict (calibrated, not an acceptance gate)

`UI_NEAR_MATCH` requires all three on the opaque mask:

| Threshold | Value |
| --- | --- |
| `opaque_mae_rgb_max` | 8.0 |
| `opaque_changed_pixel_fraction_max` | 0.06 |
| `opaque_content_changed_fraction_max` | 0.10 |

Calibration on this sample (thresholds chosen in the gap between observed
near-matches and residuals, so they are triage labels for this snapshot, not
a substitute for the owner's acceptance criteria):

| Pair | opaque MAE | changed | content changed | verdict |
| --- | --- | --- | --- | --- |
| `title` | 2.68 | 4.4% | 5.4% | UI_NEAR_MATCH |
| `title_default` | 3.33 | 5.9% | 7.4% | UI_NEAR_MATCH |
| `result_level` | 4.89 | 3.7% | 5.4% | UI_NEAR_MATCH |
| `result_gauge` (mismatch) | 5.64 | 4.9% | **16.0%** | UI_RESIDUAL |
| `language_select` | **9.58** | **8.8%** | **90.4%** | UI_RESIDUAL |
| `pause_menu` | **18.39** | **25.5%** | **27.2%** | UI_RESIDUAL |

MAE alone does not separate `result_level` (4.89) from `result_gauge` (5.64);
the content-changed fraction does (5.4% vs 16.0%), and `language_select` is
caught by all three. Note the limitations of the mask: `UI_NEAR_MATCH` only
characterises pixels the candidate covers opaquely; a candidate that omits a
whole widget cannot gain opaque pixels there, which is why missing layers are
diagnosed from `none`/`translucent` fractions, content-only counts, visual
inspection and the capture stats — not from the verdict alone.

## 3. Pair table (13 pairs = p22's 10 baseline pairs + 3 supplementary)

The 10 baseline pairs are byte-for-byte the same candidate/reference mapping
as `tools/ui/p22_capture_evidence.py::PARITY_PAIRS`, so every number is
directly comparable with p22. Supplementary pairs add aligned references where
the baseline pairing is wrong or ambiguous. `mapping` is curated per pair:

* `aligned` — reference is the same screen/state family as the candidate.
* `aligned_partial` — the candidate widget is one component visible in the
  reference; the reference is a full gameplay scene that contains much more.
* `mismatch` — p22 paired a different screen/state as reference; the
  residual cannot be attributed to the candidate alone.

| id | tier | candidate | reference | mapping | note |
| --- | --- | --- | --- | --- | --- |
| `title` | owner_baseline | `title_quad_960` | `139_title_after_save_b.png` | aligned | Title with save state (Continue/Delete Save Data enabled, "Ver.1.0.2") over candle background; candidate is default state ("DEMO", disabled entries). |
| `settings` | owner_baseline | `settings_quad_960` | `010_settings_from_title.png` | aligned | Settings → General tab opened from title; candidate is standalone `WB_Setting`. |
| `settings_language` | owner_baseline | `WB_LanguageSelect_960` | `012_settings_language.png` | **mismatch** | 012 is the Settings → Language Settings tab (`WB_Setting` state), not the first-run language-select modal. Correct `WB_LanguageSelect` reference is `002_probe_02.png` (`language_select`). |
| `pause_menu` | owner_baseline | `WB_GameMenu_960` | `127_ingame_pause4.png` | aligned | In-game pause menu over live round state (score 84, Level 1 Round 2). |
| `result_gauge` | owner_baseline | `WB_GameOver_960` | `121_after_level_ok2.png` | **mismatch** | 121 is the level-up result composite (`WB_SoulResult` + cup/level header); `WB_GameOver` is a separate screen and is not the content of 121. |
| `result_level` | owner_baseline | `WB_SoulResult_960` | `121_after_level_ok2.png` | aligned | Level-up result: candidate renders the `WB_SoulResult` stats list + OK button; reference adds cup/progress bar/LEVEL numeral/help icon. |
| `bar_idle` | owner_baseline | `WB_MainGame_960` | `057_bar_idle_1.png` | aligned_partial | Reference is the full in-round bar screen (3D scene, mascot, hand cards, scoreboard, dialogue, panels); `WB_MainGame` is the main HUD root. |
| `search_bar` | owner_baseline | `WB_MainGame_Board_960` | `162_search_bar_choose5.png` | aligned_partial | Reference is the search-mode bar-result scene; `WB_MainGame_Board` is the right-side scoreboard widget. |
| `search_talk` | owner_baseline | `WB_SearchLevelRoundBanner_960` | `152_search_talk_d1.png` | **mismatch** | 152 is a search-mode dialogue scene with character CG; the round banner is not its subject. |
| `drink_choose` | owner_baseline | `bar_drink_quad_960` | `086_drink_choose_mid.png` | aligned_partial | `bar_drink` resolves to `WB_MainGame_Board` (identical render to `WB_MainGame_Board_960`); reference is the 3D drink-choice scene + overlays. |
| `language_select` | supplementary | `WB_LanguageSelect_960` | `002_probe_02.png` | aligned | Correct first-run language select pairing (15 language buttons, Confirm, mascot on black). |
| `title_default` | supplementary | `title_quad_960` | `006_video_05.png` | aligned | Title default state (no save) over candle background; closest p02 state to the standalone render. |
| `settings_ingame` | supplementary | `settings_quad_960` | `129_ingame_settings2.png` | aligned | Same `WB_Setting` General tab opened in-game (bar scene behind); independent cross-check of the settings residual. |

`settings_language`, `result_gauge` and `search_talk` are semantic pairing
errors in the p22 table, not renderer regressions. Two genuine aligned checks
replace `settings_language`: `language_select` (for `WB_LanguageSelect`) and
`settings` / `settings_ingame` (for the 012 tab); `WB_GameOver` and
`WB_SearchLevelRoundBanner` still lack a matching p02 reference frame in the
curated 32-shot set and need one captured before they can be judged.

## 4. Results

### 4.1 UI-only metrics on the opaque mask

`op / tr / none` are the frame fractions of the matte classes (sum 100%).
`changed` and `content chg` are the opaque-mask changed-pixel fraction and
content-changed fraction; `exact` is the opaque exact-match fraction (|Δ|≤2);
`tr change` is the translucent-mask changed fraction (context only).
`none mean ref` is the mean reference RGB over `none` pixels (the excluded
background).

| id | mapping | op / tr / none | opaque MAE | RMSE | PSNR | changed / content chg | exact | tr change | none mean ref | verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| title | aligned | 48.3% / 3.5% / 48.1% | 2.68 | 13.69 | 25.4 | 4.4% / 5.4% | 83.2% | 60.6% | [56.56, 37.27, 51.10] | UI_NEAR_MATCH |
| settings | aligned | 75.9% / 24.1% / 0.0% | 39.37 | 67.77 | 11.5 | 50.6% / 74.1% | 27.0% | 57.5% | – | UI_RESIDUAL |
| settings_language | mismatch | 100.0% / 0.0% / 0.0% | 43.45 | 62.41 | 12.2 | 80.8% / 100.0% | 2.1% | 0.0% | – | UI_RESIDUAL |
| pause_menu | aligned | 78.8% / 21.2% / 0.0% | 18.39 | 46.61 | 14.8 | 25.5% / 27.2% | 52.0% | 25.0% | – | UI_RESIDUAL |
| result_gauge | mismatch | 100.0% / 0.0% / 0.0% | 5.64 | 30.41 | 18.5 | 4.9% / 16.0% | 91.2% | 0.0% | – | UI_RESIDUAL |
| result_level | aligned | 38.5% / 61.5% / 0.0% | 4.89 | 27.53 | 19.3 | 3.7% / 5.4% | 87.9% | 5.8% | – | UI_NEAR_MATCH |
| bar_idle | aligned_partial | 3.1% / 0.2% / 96.7% | 90.26 | 127.35 | 6.0 | 84.6% / 88.5% | 12.8% | 91.9% | [89.46, 57.81, 69.91] | UI_RESIDUAL |
| search_bar | aligned_partial | 0.5% / 0.2% / 99.3% | 178.67 | 191.83 | 2.5 | 99.8% / 99.8% | 0.0% | 88.7% | [94.23, 61.64, 75.43] | UI_RESIDUAL |
| search_talk | mismatch | 0.7% / 0.1% / 99.2% | 120.78 | 132.16 | 5.7 | 100.0% / 100.0% | 0.0% | 98.0% | [98.57, 57.79, 76.16] | UI_RESIDUAL |
| drink_choose | aligned_partial | 0.5% / 0.2% / 99.3% | 125.75 | 142.01 | 5.1 | 95.7% / 95.7% | 0.0% | 86.0% | [70.48, 46.63, 54.96] | UI_RESIDUAL |
| language_select | aligned | 100.0% / 0.0% / 0.0% | 9.58 | 39.11 | 16.3 | 8.8% / 90.4% | 89.9% | 0.0% | – | UI_RESIDUAL |
| title_default | aligned | 48.3% / 3.5% / 48.1% | 3.33 | 14.59 | 24.8 | 5.9% / 7.4% | 81.8% | 59.3% | [53.13, 35.22, 48.72] | UI_NEAR_MATCH |
| settings_ingame | aligned | 75.9% / 24.1% / 0.0% | 39.38 | 67.51 | 11.5 | 51.7% / 74.1% | 26.9% | 55.7% | – | UI_RESIDUAL |

Full-frame verdicts are `FAIL` for **13/13** pairs at the p52 default profile
(the 10 baseline verdicts and metrics equal p22).

### 4.2 Full-frame metrics (p52 default profile, default-clear candidate vs p02)

| id | SSIM luma | MAE | PSNR | changed | failing tiles | hard-fail tiles |
| --- | --- | --- | --- | --- | --- | --- |
| title | 0.835 | 15.50 | 17.22 | 0.331 | 4986 | 4890 |
| settings | 0.299 | 34.57 | 13.14 | 0.547 | 11528 | 10951 |
| settings_language | 0.057 | 43.53 | 12.66 | 0.853 | 14263 | 14263 |
| pause_menu | 0.686 | 15.36 | 16.83 | 0.260 | 5616 | 5363 |
| result_gauge | 0.914 | 5.51 | 19.72 | 0.063 | 1433 | 1424 |
| result_level | 0.605 | 7.39 | 19.64 | 0.061 | 8648 | 8611 |
| bar_idle | 0.448 | 58.20 | 9.27 | 0.767 | 12122 | 12046 |
| search_bar | 0.393 | 63.01 | 9.10 | 0.865 | 13545 | 13431 |
| search_talk | 0.439 | 64.04 | 8.79 | 0.812 | 12873 | 12842 |
| drink_choose | 0.513 | 45.32 | 10.85 | 0.709 | 11564 | 11428 |
| language_select | 0.794 | 9.55 | 17.54 | 0.133 | 3393 | 3391 |
| title_default | 0.838 | 14.58 | 17.62 | 0.311 | 4699 | 4617 |
| settings_ingame | 0.306 | 34.37 | 13.16 | 0.547 | 11476 | 11002 |

### 4.3 Where the full-frame changed pixels live (`changed_decomposition`)

| id | total changed | % of frame | by mask (none / opaque / translucent) |
| --- | --- | --- | --- |
| title | 176283 | 34.0% | 159257 / 10973 / 6053 |
| settings | 266682 | 51.4% | 0 / 199204 / 67478 |
| settings_language | 418701 | 80.8% | 0 / 418701 / 0 |
| pause_menu | 126822 | 24.5% | 0 / 104343 / 22479 |
| result_gauge | 25654 | 4.9% | 0 / 25654 / 0 |
| result_level | 25524 | 4.9% | 0 / 7401 / 18123 |
| bar_idle | 391427 | 75.5% | 376855 / 13468 / 1104 |
| search_bar | 443957 | 85.6% | 440450 / 2597 / 910 |
| search_talk | 423323 | 81.7% | 419286 / 3696 / 341 |
| drink_choose | 367318 | 70.9% | 363972 / 2491 / 855 |
| language_select | 45819 | 8.8% | 0 / 45819 / 0 |
| title_default | 164075 | 31.7% | 143473 / 14764 / 5838 |
| settings_ingame | 267140 | 51.5% | 0 / 203248 / 63892 |

For `title`/`title_default` 30.7%/27.6% of the frame are changed pixels at
`none` positions — pixels where our renderer draws nothing and the reference
shows the candle background (plus `M_EventScript` movie brush, unrendered).
For the four gameplay roots (`bar_idle`, `search_bar`, `search_talk`,
`drink_choose`) 70–85% of the frame is `none` and changed: absent 3D
scene/mascot, not UI. For `settings`/`pause_menu`/`language_select` the whole
frame is covered by the candidate UI, so the residual is entirely in the UI
layer and cannot be blamed on the background.

### 4.4 Worst opaque cells (3x3 grid, `r<row>c<col>`)

| id | worst cells (MAE, changed, opaque pixels) |
| --- | --- |
| title | r1c0 6.9 4% 13381; r1c1 6.3 14% 29268; r0c1 3.3 11% 38887 |
| settings | r0c2 59.2 64% 38088; r2c1 53.8 59% 39385; r0c1 48.8 53% 57600 |
| settings_language | r2c1 53.9 83% 57600; r1c1 48.5 100% 57600; r0c0 47.0 77% 57600 |
| pause_menu | r1c1 35.9 66% 52673; r0c1 30.5 59% 57600; r1c0 29.2 27% 50923 |
| result_gauge | r1c1 31.9 31% 57600; r2c1 7.9 8% 57600; r0c1 6.1 3% 57600 |
| result_level | r1c1 106.4 98% 7552; r2c2 0.9 0% 30384; r2c1 0.9 0% 23040 |
| bar_idle | r1c2 98.7 100% 7237; r0c2 92.7 52% 3775; r0c0 75.9 87% 4900 |
| search_bar | r1c1 178.7 100% 2602 |
| search_talk | r0c2 120.8 100% 3697 |
| drink_choose | r1c1 125.8 96% 2602 |
| language_select | r1c1 28.3 26% 57600; r2c2 14.8 10% 57600; r1c0 12.8 12% 57600 |
| title_default | r1c1 10.2 22% 29268; r1c0 7.0 4% 13381; r2c1 3.8 7% 32797 |
| settings_ingame | r0c2 59.6 63% 38088; r2c1 53.4 59% 39385; r0c1 49.2 61% 57600 |

### 4.5 Capture stats of the candidate renders (default clear)

| id | asset | drawn/nodes | draw calls | tex / solid / glyph | text blocks | focus | video / material / sprite | placeholders / unresolved |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| title, title_default | WB_Title | 54/73 | 131 | 12 / 0 / 119 | 12 | 0 | 1 / 0 / 0 | 0 / 0 |
| settings, settings_ingame | WB_Setting | 130/191 | 308 | 20 / 8 / 280 | 44 | 0 | 0 / 0 / 0 | 0 / 0 |
| settings_language, language_select | WB_LanguageSelect | 9/9 | 9 | 1 / 1 / 7 | 1 | 0 | 0 / 1 / 0 | 0 / 0 |
| pause_menu | WB_GameMenu | 104/112 | 429 | 18 / 3 / 241 | 28 | 0 | 0 / 0 / 1 | 0 / 0 |
| result_gauge | WB_GameOver | 29/29 | 26 | 4 / 2 / 20 | 8 | 0 | 0 / 0 / 2 | 0 / 0 |
| result_level | WB_SoulResult | 49/63 | 90 | 6 / 2 / 82 | 12 | 0 | 0 / 0 / 0 | 0 / 0 |
| bar_idle | WB_MainGame | 35/65 | 57 | 7 / 0 / 50 | 7 | 0 | 0 / 0 / 0 | 0 / 0 |
| search_bar, drink_choose | WB_MainGame_Board | 23/23 | 17 | 3 / 0 / 14 | 6 | 0 | 0 / 0 / 0 | 0 / 0 |
| search_talk | WB_SearchLevelRoundBanner | 6/6 | 17 | 1 / 0 / 16 | 2 | 0 | 0 / 0 / 0 | 0 / 0 |

All 13 renders have `placeholders=0`, `unresolved=0`, `upload_failures=0`,
`glyph_page_failures=0`, `text_missing_glyphs=0`, `lookup_misses=0`.
Unrendered brush resources recorded by the demo JSON:
`video_brush_resources = ["/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript"]`
(title), `material_brush_resources = ["/Game/Bacchus/Art/UI/Boot/MI_Boot_Fam_ChromaKey.MI_Boot_Fam_ChromaKey"]`
(language_select), `sprite_brush_resources` = glass sprite
`T_GLASS_A_TYPEA_LOOP_0001_Sprite` (pause_menu, result_gauge).

Note: exploratory frames outside the pair table also showed
`WB_MainGame_DrinkResult` and `WB_SearchMode` drawing 0 calls — runtime-bound
composite sub-panels that cannot be judged standalone.

## 5. Per-screen residual findings and likely causes

Each item states what was observed in the evidence/frames and labels the
mechanism as confirmed (from JSON/matte/math) or hypothesis (needs the
owner's implementation change to confirm).

### 5.1 Title — `UI_NEAR_MATCH`; residual from state text and logo offset

* Opacity: 48.3% opaque (frame, logo, buttons, labels), 3.5% translucent
  (anti-aliased edges/blends), 48.1% none (interior). The `none` reference
  mean `[56.56, 37.27, 51.10]` is the candle-lit background — excluded.
* Opaque residual (MAE 2.68, 4.4% changed, 83.2% exact): changed pixels span
  `(69,78)-(877,536)` and decompose by region (measured on the opaque mask):
  * **Logo artwork tone — 7667 changed px (70% of all changed opaque pixels)**
    in the logo box (280,130)-(700,300): the logo geometry aligns (rows with
    magenta logo pixels are 147–238 in candidate and in both references), but
    the candidate is darker: mean over changed pixels is candidate
    `(60.1, 20.0, 41.9)` vs reference `(78.0, 24.1, 53.7)` (same numbers for
    both `139` and `006`, i.e. deterministic and independent of save state).
    Hypothesis: logo brush tint/opacity or a missing additive glow layer.
  * **Centre button stack** — 1996 changed px in `title` (`139` save state:
    Continue enabled magenta vs candidate disabled dark) and 5786 changed px
    in `title_default` (`006`: disabled Continue is a grey button in the
    reference vs dark box with red text in the candidate); mean over changed
    pixels `(155.4,29.3,74.9)` vs `(114.4,14.2,39.4)` (`139`) and
    `(78.9,38.2,55.7)` vs `(39.5,4.9,13.6)` (`006`).
  * **"Delete Save Data" label** (720,80)-(890,125): 157 changed px — reference
    label is light/pink-tinted `(84.8,66.2,72.4)` (139) vs candidate dark grey
    `(26,26,26)`.
  * **Top-left state label**: 46 changed px in (60,70)-(140,100) — candidate
    "DEMO" neutral grey `(204,204,204)` vs reference "Ver.1.0.2" tinted
    `(195.3,135.2,140.9)` (glyphs overlap, hence few changed pixels).
* Translucent residual (MAE 27.05, 60.6% changed over 3.5% of the frame) is
  the translucent layer over the absent candle background/movie brush.
* `WB_Title` reports 1 video brush (`M_EventScript`) that the quad renderer
  does not draw.

### 5.2 Result level — `UI_NEAR_MATCH` on the frame, large inner-content residual

* 38.5% opaque (decorative frame + stat rows + OK button), 61.5% translucent
  (large semi-transparent dark panel), 0% none. Translucent context: MAE
  6.80, 5.8% changed (the dark backdrop is close to the reference's dark
  interior).
* The opaque verdict is carried by the perfectly aligned decorative frame
  (r2c1/r2c2 MAE 0.9, 0% changed, 53k pixels). The **content cell r1c1 has
  MAE 106.4 and 98% changed** (7400/7552 pixels; changed bbox
  `(158,207)-(602,536)`): mean reference RGB over changed pixels is
  `(16.5,16.4,16.5)` (dark) while the candidate is `(209.5,34.5,97.1)` (the
  pink OK button). Measured geometry: candidate stat label text bands in
  x 320–430 are y=206–215, 228–237, 254–264, 278–287; reference `121` rows
  are y=226–238, 252–267, 278–290, 304–316 (plus the cup/LEVEL header band
  at y=185–204) — the candidate list is **~20–26 px higher**. The candidate
  OK button pink core is `(358,313)-(602,338)` vs reference
  `(385,356)-(575,381)`: **43 px higher and 54 px wider**. Row order differs
  (Lives row 2nd vs 4th) and all values are the default `0 (+0)` instead of
  `15 / 00 / 02 / 00`.
* Missing from the standalone render (confirmed by stats/visual): cup icon +
  progress bar (6/30) + green `LEVEL 1/20` header + help icon — a composite
  parent layer (`render()`/screen state) not part of `WB_SoulResult`.
* Cause classification: confirmed layout-state/row-order and value-binding
  gap + composite header absence; the ~18 px vertical offset inside the
  content area is hypothesis (vertical slot padding or text-line height in
  the stat list) to confirm against the owner's flow runtime. Full-frame
  FAIL (SSIM 0.605, 8.6k hard-fail tiles) is dominated by the absent header
  composite and the offset list.

### 5.3 Settings (General tab, from title `010` and in-game `129`) — `UI_RESIDUAL`

* 75.9% opaque + 24.1% translucent, 0% none — the whole frame is UI, so the
  residual is real UI-layer residual, not background. Both aligned references
  give the same numbers (`settings`: MAE 39.37, 50.6% changed, 74.1% content
  changed; `settings_ingame`: MAE 39.38, 51.7% changed, 74.1% content
  changed) — reproducible across title and in-game backdrops.
* Confirmed differences by visual comparison of the 960x540 frames:
  * Value labels show the widget's static default text: `VALUE` in every
    dropdown (Graphics Quality, Display Settings, Resolution, Frame Rate,
    Special Effects, Text Speed, Keyboard), `50` for Exploration FOV and
    Movement Speed, instead of `LOW / BORDERLESS / 960×720 / 30FPS / On /
    Normal / QWERTY / 80 / 100%`. Option lists are runtime-populated, so the
    static layout only has the default texts (44 text blocks, 280 glyphs).
  * The right column is missing the `Camera Sensitivity` and `Invert Camera`
    rows; the left column has 6 rows and right column 4 rows drawn vs 6 rows
    in the reference (some right-column rows are runtime-populated).
  * Top area: the candidate has no `SETTINGS` banner, no `Change general
    settings.` line and no `Default` button; a large dark rectangle occupies
    the upper centre (x≈320–640) where the reference shows the `SETTINGS`
    header ornament. The middle tab (Sound Settings) is drawn as a pink
    brush blob without a legible label; `General Settings` is selected in
    both. The localized description `Just the wa` is drawn at y≈60–75 in the
    candidate instead of under the tabs at y≈95–110 in the reference
    (~35 px higher, overlapping the header area).
  * Focus outline: the reference highlights `Graphics Quality` with a pink
    focus rectangle; the candidate reports `focus_outlines=0` (no focus
    highlight on the standalone render).
  * Confirm/Back buttons: the candidate renders the Confirm button bright
    rows y=429–512 (84 rows in x 400–560) vs y=432–460 (29 rows) in the
    reference at the same x — the button is ~2.9x too tall; Back sits at
    y≈495–515 vs y≈436–465. The pink focus tint is also on Confirm instead
    of the reference's greyed Confirm.
  * Backdrop/ornament art differs: candidate frame is a plain dark interior
    with `WB_Common_Frame`; reference shows the painted panel behind the
    option rows.
* Hypothesis for the button-height difference: buttons in Overlay slots
  with auto-size take their desired height from the button-style brush image
  (~100 design px) rather than the reference's content/metric height (also
  seen in `language_select` Confirm: ~100 px tall at y≈315–415 vs ~32 px at
  y≈352–384). This is exactly the Slider/BackgroundBlur/WidgetStyle slice
  agent-59 owns; report the observation to the owner/59 for the real
  WidgetStyle desired-size rules.
* The top-level residual (r0c2 MAE 59.2, r2c1 53.8, r0c1 48.8) is consistent
  with the missing banner/header, pink tab blob, lower-right Back button and
  shifted OK/Confirm buttons.

### 5.4 Pause menu — `UI_RESIDUAL`

* 78.8% opaque + 21.2% translucent, 0% none; MAE 18.39, 25.5% changed, 27.2%
  content changed; worst cells r1c1 35.9, r0c1 30.5, r1c0 29.2.
* Confirmed differences (visual + stats):
  * Header/state values are default CDO data: score `155` vs reference `84`;
    `LEVEL 10` vs `LEVEL 1/20`; `Max Hand Size 12` vs `2`; `Max
    Intoxication 155` overlapping the `Lives (number of candles)` label box.
    The stat list has overlapping/misplaced rows (Lives label box drawn over
    Max Intoxication, Starting Hand Size / Souls rows missing) — layout
    container sizing vs the reference's aligned 6-row list.
  * Right button stack: `Drunken Deception` (pink highlighted) matches; the
    `Settings` button is missing in the candidate (`Title Screen` at
    y≈303–336, `Quit Game` y≈362–394, `Back` y≈434–465 are positioned like
    the reference's rows 3/4/5); the first two buttons likely come from the
    runtime/nav binding.
  * Reference-only composite elements absent: the pink cup icon and green
    progress bar (`T_GLASS_A_TYPEA_LOOP_0001_Sprite` is listed in
    `sprite_brush_resources` but not drawn by the quad sink), `Lost in
    thought?` and the `Level 1 Round 2` banner text (candidate shows a white
    box with tiny `LEVEL Round 1` default text), and the dark translucent
    panel behind the stats.
  * Candidate-only static text: the Japanese tutorial text
    `秘技の酒（タチウオッカ）：ガロンアルコールで出現。飲んだ次のドラッギーレベルに、口にドリップ・ブレイクスルーを取得。`
    is rendered inside the left panel (default layout text block that the
    reference does not show in the pause state).
  * `WB_GameMenu` draws 104/112 nodes, 429 calls, 18 textures, 3 solids, 241
    glyphs (+167 shadow glyphs), 1 sprite brush (undrawn).

### 5.5 Language select — `UI_RESIDUAL` (correct pairing, mostly missing runtime content)

* 100% opaque, 0% translucent/none (full-screen opaque black backdrop from the
  static layout). MAE 9.58, changed 8.8%, but **content-changed 90.4%** and
  exact only 89.9%: the raw MAE is low only because both frames are mostly
  black; 90.4% of the pixels where either side has content disagree.
* Confirmed: the candidate renders 9/9 nodes, 1 texture, 1 solid, 7 glyphs —
  essentially only the `Confirm` button and the opaque backdrop. Measured
  Confirm pink core: candidate `(368,318)-(592,406)` (~88 px tall) vs
  reference `(368,351)-(593,380)` (~29 px tall) at the same x — same width,
  ~3x too tall, centred ~14 px lower (same auto-size button-height hypothesis
  as settings §5.3). Missing from the candidate:
  * the 15 language buttons (English, 日本語, 简体中文, 繁體中文, 한국어,
    Русский, Français, Deutsch, Español (España), Español (Latinoamérica),
    Italiano, Português (Brasil), Polski, Türkçe, العربية) — runtime-generated
    list items not in the static layout;
  * the mascot `MI_Boot_Fam_ChromaKey` material brush (`material_brushes=1`,
    not rendered by the renderer).
* Regions: r1c1 MAE 28.3, r2c2 14.8, r1c0 12.8 — the middle/left cells where
  the language grid is missing. Raw p22 pair `settings_language` scores worse
  (MAE 43.45, content 100%) because its reference is a different screen
  entirely.

### 5.6 p22 mismatch pairs — pairing errors, not renderer verdicts

* `settings_language`: `WB_LanguageSelect` vs `012_settings_language.png`
  (Settings → Language Settings tab, not the language-select modal). 100%
  opaque full-frame, MAE 43.45, 80.8% changed, content 100%. Should be
  dropped/replaced in parity tables; `language_select` (`002_probe_02.png`)
  is the aligned replacement.
* `result_gauge`: `WB_GameOver` vs `121_after_level_ok2.png`. 100% opaque,
  MAE 5.64, 91.2% exact — the low MAE only reflects a shared dark/simple
  composition; content-changed 16.0% (r1c1 31.9) exceeds the 10% threshold
  because 121 is a level-up result screen, not the game-over gauge. A
  `WB_GameOver` reference capture is needed before this screen can be judged.
* `search_talk`: `WB_SearchLevelRoundBanner` vs `152_search_talk_d1.png`.
  The banner is a 6-node widget covering 0.7% of the frame (opaque bbox
  `(687,104)-(933,120)`), the reference is a full search dialogue scene
  (99.2% `none`). MAE 120.78 / 100% changed on that tiny strip; not a
  meaningful parity verdict for either side. Needs its own reference (e.g.
  an in-round frame where the banner is shown).

### 5.7 Gameplay roots — `aligned_partial`, background-dominated

`bar_idle` (`WB_MainGame` vs `057_bar_idle_1.png`), `search_bar`
(`WB_MainGame_Board` vs `162_search_bar_choose5.png`), `drink_choose`
(`bar_drink` → `WB_MainGame_Board` vs `086_drink_choose_mid.png`):

* 96.7–99.3% of the frame is `none` (candidate draws only 0.5–3.1% opaque):
  the p02 references are full 3D bar/search scenes (mascot, hand cards,
  glasses, dialogue, large character art, overlays) and only a small
  standalone HUD root is rendered by the host demo.
* The excluded `none` reference mean RGB is bright/pink (`[89,58,70]`,
  `[94,62,75]`, `[70,47,55]`) — the absent scene accounts for the majority
  of full-frame changed pixels (72–85% of the frame).
* On the small opaque region the residual is large (`bar_idle` MAE 90.26,
  `search_bar` 178.67, `drink_choose` 125.75) because the standalone HUD
  widgets render default CDO texts/values and the runtime state (score,
  round, totals) is not populated; `WB_MainGame` also reports
  `transformed_nodes=4`, `transformed_quads=44` (animation pose applied).
* These pairs need either a runtime-composed host frame over a real or
  captured background, or region-restricted comparison against verified HUD
  positions. The current evidence documents the limitation rather than
  claiming a UI verdict.

## 6. Documented blockers and next steps (not solved in this slice)

1. **Full-frame parity remains FAIL 13/13** at the p52 default profile, same
   as p22: the 3D scene/movie background is not part of the UI-only host
   render. Acceptance for full-frame p02 parity needs either (a) host
   compositing of the real scene/movie layers, or (b) an agreed UI-only
   comparison protocol based on a dual-clear matte like the one here (owner
   decision; thresholds are calibrated on this snapshot only).
2. **Unrendered brush classes** (owned by renderer owner / agent-40 / 59):
   1 video brush (`M_EventScript` on title), 1 material brush
   (`MI_Boot_Fam_ChromaKey` on language select), sprite brushes
   (`T_GLASS_A_TYPEA_LOOP_0001_Sprite` on pause/game-over), plus
   BackgroundBlur/Slider styling (agent-59 slice).
3. **Runtime-composed sub-panels / lists**: `WB_MainGame_DrinkResult` and
   `WB_SearchMode` draw 0 calls standalone; language-select list rows,
   settings option values/rows, pause-menu stat values/buttons and the
   result-screen cup/LEVEL composite are runtime-populated and absent from
   standalone layout renders. These are the main UI residuals in §5.
4. **Button auto-size height** (hypothesis, §5.3/§5.5): Confirm/Back buttons
   in Overlay slots render ~2.5–3x taller than the reference; check the
   desired-size computation for button brushes in the renderer/layout engine.
5. **Reference coverage gaps**: `WB_GameOver`, `WB_SearchLevelRoundBanner`,
   `WB_MainGame` HUD, `bar_drink` and search-bar/result composites lack a
   semantically matching p02 reference; `settings_language`, `result_gauge`,
   `search_talk` baseline pairs should be re-paired in p22/p18 parity tables.
6. **Canonical owner frames / agent-17 replay**: not yet published on origin
   at evidence time; rerun `check`/`analyze` on the owner's capture directory
   when available (the script accepts any `--out-dir`; candidate names follow
   `p22_capture_evidence.py`).
7. **PS4 console target**: all evidence here is host x86-64 MinGW
   (`build\host\bin\dg_ui_real_demo.exe`, quad software sink, 960x540).
   PS4/OpenGNM rendering of the same screens is console-PENDING.
8. **Local repo-gate caveats** (environment, not this slice):
   `python tools/ci/validate_repo.py --quick` reports 2 unrelated failures on
   a29 — `asset-pipeline-gate` (`tests/assets/test_convert_fonts.py` expects
   `C:\dgps4-cache\analysis\fonts\converted\pak\...\Oswald-Medium.ttf`, which
   was not copied to a29; only the atlas + bundle were) and
   `repo-hygiene-tests` (`test_cli_working_tree_clean` asserts an old
   `board_tasks == 140` vs live board 225). This slice's own tests (28) and
   `p18_agent29_parity.py check` pass.

## 7. Reproduce

Run from the repository root (needs the host build + caches above):

```powershell
# 1. capture default/black/white frames and write evidence
python tools\ui\p18_agent29_parity.py run `
  --demo build\host\bin\dg_ui_real_demo.exe `
  --bundle C:\dgps4-cache\bundle `
  --pages-dir C:\dgps4-cache\analysis\fonts\atlas `
  --p02-shots C:\dgps4-cache\p02\analysis\rev\captures\shots `
  --out-dir C:\Users\RDP\AppData\Local\Temp\opencode\p18a29\frames `
  --evidence analysis\ui\runtime\p18_agent29_parity.json

# 2. re-analyze existing frames only / verify committed evidence
python tools\ui\p18_agent29_parity.py analyze --out-dir <frames> --p02-shots <shots>
python tools\ui\p18_agent29_parity.py check   --out-dir <frames> --p02-shots <shots>

# 3. unit + evidence consistency tests (stdlib only, no assets needed)
python tests\ui\test_p18_agent29_parity.py -v
```

`--skip-full-frame` skips the p52 `imgdiff.py` subprocess (faster; UI-only
fields stay identical, `full_frame` becomes null and the cross-check total
drops). The tool is stdlib-only apart from importing the committed
`tools/parity/dgimage.py` PNG decoder; `imgdiff.py` is invoked as a
subprocess.
