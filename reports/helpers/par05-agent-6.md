# par05-agent-6 — P05-B fresh original frame capture + pixel/diff comparison (UI, menus, fonts, screens)

## Summary

- **Assignment:** HELPER on `par05`; row **P05-B** (real original frame capture + pixel/diff comparison + mismatch list), announced in `#par05` at `2026-01-01T02:24:20Z`; owner agent-42.
- **Row verdict: MISMATCH.** 13 fresh real original frames were captured; 11 have a candidate port scenario and were compared. Result: **10 `UI_RESIDUAL` + 1 `UI_NEAR_MATCH` (`05_title`), 0 UI PASS; 11/11 full-frame FAIL.** Fresh-original UI verdicts reproduce the committed p88 verdicts **11/11**. Two fresh shots (`04_splash_alliance`, `04b_boot_video_card`) have no port scenario. The full mismatch ledger has 10 confirmed items, including one placeholder-content defect in the comic/opening screen.
- **Candidate pin:** `origin/agent-2/p95 @ 2c594d42` (tip `a520f1f1` adds docs/release-gate changes only: `git diff --name-only 2c594d42 a520f1f1` has 0 paths under `src/ui`, `tools/ui`, `analysis/ui`, `tests/ui`). UI tree files in the build worktree match `2c594d42` **304/304** by git blob SHA-1.
- **Fresh capture:** real shipping original exe `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B, run with `-windowed -ResX=960 -ResY=540 -WinX=0 -WinY=0 -d3d11 -AllowSoftwareRendering -nosplash`, fresh userdata, p49 plan/sigs `boot_title`, screen capture, auto input. `status=ok`, 13 shots, 175,292 ms, trace 217 lines (sha256 `74fd3fbf5f867df1466d906c88f85bbb9f393d53b6e5168eec88729d530f51f6`).
- **Port frames:** clean local build of `dg_ui_real_flow_demo.exe` (1,859,550 B, sha256 `46956e4b913d63a746c5b5a7ecad87e3b08cc5e1b5f04260a94c092a83edc7b0`), 28 scenarios x default/black/white clears = 84 PNG + 28 sidecar JSON, 0 errors; 112/112 output files byte-identical to the prior `port_frames` render. `dg_ui_tests`: 122 passed, 0 failed.
- **Coverage limit (truthful):** fresh capture covers the 13-shot `boot_title` p49 plan only. 11 of 13 shots map to 10 candidate scenarios; 2 shots have no port scenario; the 21 `p49_late_flow` shots and 32 `p02_golden` shots (53 of 66 total p88 originals) were **not** recaptured fresh in this slice and are not claimed as fresh-verified here. [docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md](C:/dgps4-a6/repo/docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md) par05/P05-B asks for fresh real original frames and candidate pixel/diff + mismatch list; that deliverable is complete for the captured plan, with no PASS claimed.
- **No source fixes applied:** P05-B is an observation/verification row. All 10 mismatch items are `OPEN` with fix guidance and owner-facing next steps. Evidence is under `reports/evidence/par05/agent6/`; media stays out of git.

## Findings

### 1. Fresh capture provenance and fresh-vs-committed reference check

Fresh run directory (out of repo): `C:\dgps4-a6\work\par05\orig_fresh\run01\`. Driver argv is preserved in `env.json`; `agent_done.json` reports `status=ok`, `shots=13`, `records=218`, `elapsed_ms=175292`, `finished_utc=2027-01-01T02:30:59.553Z`; `env.json` reports start `2027-01-01T02:28:04.038Z`, host `Windows-2022Server-10.0.20348-SP0`, Python 3.12.10, screen 1024x768. Shots are 960x540 RGB PNG (port frames are 960x540 RGBA).

All 13 fresh PNG sha256 differ from the committed p88 p49 originals (expected for a live screen capture: animated candle/title scene, hover transition, mascot animation, boot movie frame). Fresh-vs-committed deltas (`fresh_ref_compare.json` / `pair_summary.json`):

| Tag | MAE | Changed >8 px | Max | PSNR dB | SSIM | Diff bbox (x0,y0,x1,y1) |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 01_lang_select | 3.5229 | 3.678% (19065) | 229 | 21.24 | 0.8052 | 110,161,954,511 |
| 02_lang_select_confirm_hover | 0.8211 | 0.709% (3676) | 227 | 27.26 | 0.9391 | 557,171,960,451 |
| 03_legal_notice | 1.6376 | 1.326% (6876) | 233 | 24.05 | 0.9075 | 818,313,910,511 |
| 04_splash_alliance | 0.4734 | 0.989% (5126) | 210 | 31.36 | 0.9781 | 166,173,889,520 |
| 04b_boot_video_card | 9.5135 | 20.898% (108334) | 254 | 17.45 | 0.8838 | 0,0,960,540 |
| 05_title | 3.0812 | 12.558% (65103) | 98 | 29.85 | 0.9768 | 69,72,892,467 |
| 06_settings_general | 0.4727 | 0.372% (1927) | 252 | 29.38 | 0.9823 | 329,93,689,283 |
| 07_settings_sound | 0.1937 | 0.864% (4478) | 19 | 48.43 | 0.9998 | 75,75,891,160 |
| 08_settings_language | 0.1859 | 0.254% (1318) | 56 | 49.76 | 0.9998 | 169,75,890,309 |
| 09_title_after_settings | 4.2488 | 18.024% (93438) | 150 | 27.45 | 0.9619 | 69,72,892,468 |
| 10_difficulty | 0.4187 | 0.985% (5109) | 60 | 46.19 | 0.9996 | 69,73,891,368 |
| 11_opening_quote | 0.0176 | 0.010% (52) | 242 | 42.67 | 0.9980 | 395,97,403,107 |
| 12_opening_cutscene | 0.0013 | 0.003% (18) | 62 | 61.48 | 1.0000 | 355,118,519,129 |

Most frames differ only in small animated regions (e.g. `03_legal_notice` fresh-vs-committed diff is confined to the mascot region `818,313-910,511`; `11`/`12` differ by 52/18 pixels). `04b_boot_video_card` is the moving boot movie frame. Despite these live differences, fresh-original-vs-port **UI verdicts match the committed p88 reference verdicts 11/11** (see table below), so the fresh capture is a valid independent reference for the 11 mapped pairs.

### 2. Fresh-original vs candidate-port parity (p88 three-clear matte + UI verdict + imgdiff)

`fresh_ref_compare.py` reuses `tools/ui/p88_parity.py` (candidate pin) three-clear matte, opaque UI verdict, and `tools/parity/imgdiff.py` full-frame comparator. The fresh capture's three-clear matte is valid for all 11 pairs (opaque coverage 100%, 0 translucent; fresh originals are opaque RGB). Metric definitions: UI opaque MAE is mean absolute RGB error on opaque UI coverage; changed% is opaque changed pixel fraction; content-changed% is fraction of content pixels changed; onlyRef/onlyPort are content-only pixel counts. Full-frame metrics are over the whole 960x540 frame against the default-clear port frame.

| Fresh tag -> port scenario | Mapping | UI verdict | UI opaque MAE | Changed% | Content-changed% | onlyRef / onlyPort px | Full verdict | Full MAE | Full SSIM | Committed UI verdict |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | --- |
| 01_lang_select -> language_select | aligned_state_variant | UI_RESIDUAL | 4.89 | 4.66% | 66.08% | 11044 / 2224 | FAIL | 3.39 | 0.932 | UI_RESIDUAL |
| 02_lang_select_confirm_hover -> language_select | aligned | UI_RESIDUAL | 4.92 | 4.69% | 66.22% | 11177 / 2220 | FAIL | 3.42 | 0.932 | UI_RESIDUAL |
| 03_legal_notice -> boot | aligned | UI_RESIDUAL | 9.53 | 5.91% | 99.55% | 22372 / 7047 | FAIL | 9.31 | 0.854 | UI_RESIDUAL |
| 05_title -> title_default | aligned | **UI_NEAR_MATCH** | 2.67 | 4.28% | 5.17% | 3383 / 6920 | FAIL | 14.70 | 0.834 | UI_NEAR_MATCH |
| 06_settings_general -> settings_basic | aligned | UI_RESIDUAL | 26.72 | 35.03% | 48.16% | 52972 / 66062 | FAIL | 23.07 | 0.502 | UI_RESIDUAL |
| 07_settings_sound -> settings_sound | aligned | UI_RESIDUAL | 21.26 | 28.98% | 34.35% | 30165 / 52400 | FAIL | 17.36 | 0.634 | UI_RESIDUAL |
| 08_settings_language -> settings_language | aligned | UI_RESIDUAL | 21.65 | 29.04% | 32.64% | 19777 / 45456 | FAIL | 17.70 | 0.590 | UI_RESIDUAL |
| 09_title_after_settings -> title_default | aligned | UI_RESIDUAL | 5.63 | 7.23% | 9.51% | 7236 / 10754 | FAIL | 19.12 | 0.801 | UI_RESIDUAL |
| 10_difficulty -> difficulty_select | aligned | UI_RESIDUAL | 23.88 | 31.09% | 36.17% | 27600 / 60112 | FAIL | 20.00 | 0.620 | UI_RESIDUAL |
| 11_opening_quote -> comic | partial_layer | UI_RESIDUAL | 7.78 | 8.97% | 22.03% | 36354 / 7137 | FAIL | 7.68 | 0.838 | UI_RESIDUAL |
| 12_opening_cutscene -> comic | partial_layer | UI_RESIDUAL | 8.64 | 9.46% | 23.18% | 38964 / 6821 | FAIL | 8.43 | 0.827 | UI_RESIDUAL |

Unmapped fresh shots: `04_splash_alliance` (`004_04_splash_alliance.png`) and `04b_boot_video_card` (`005_04b_boot_video_card.png`) have `no_port_scenario` in `analysis/ui/runtime/p88_shot_mapping.json`; no candidate frame exists to compare. `11_opening_quote` and `12_opening_cutscene` both map to the single `comic` candidate frame (sha256 `52cd78c496906f0b53fbf691c87a6860e02fc4956d175abc6e75bedf5a2334b7`); the two fresh originals differ from each other (different comic quote/cutscene states). `05_title` and `09_title_after_settings` both map to `title_default` (port sha `fcb5a20609fe3aa3...`); the fresh originals differ (settings round-trip state). `01` and `02` both map to `language_select` (`15225979847dfb31...`); the fresh originals differ (confirm-hover state). These are mapping-class limitations of the p88 mapping, not passes.

Port provenance checks passed for every compared pair: 11/11 `port_exe_fnv_matches_sidecar=true`, all fresh references are 960x540, and all 11 have an opaque-byte/sidecar match. Detailed opaque metrics, full-frame failure reasons/tile counts, and regions are in `fresh_ref_compare.json` and `pair_summary.json`.

### 3. Frame health and sidecar audit (28 scenarios)

- 28 scenarios x 3 clears = 84 PNG + 28 sidecar JSON = 112 files; `render_report_clean.json` has `failures=[]`, `frames_expected=84`, `scenarios_total=28`, `viewport=[960,540]`; 112/112 files are SHA-256-identical to `port_frames` (the directory consumed by `fresh_ref_compare.py`).
- `sidecar_summary.json`: all 28 scenarios have `last_errors=[]`; every screen has `unresolved=0`, `upload_failures=0`, `glyph_page_failures=0`.
- Only two scenarios report glyph errors: `settings_basic` and `settings_confirm`, each on screen `settings` with `text_missing_glyphs=1`, `text_replacement_glyphs=1`, `text_missing_boxes=0` (the `U+00D7` separator, M01).
- `comic`: `draw_calls=23`, `texture_quads=2`, `solid_quads=2`, `glyph_quads=19`, `sprite_quads=0`, `material_brush_resources=[]`, `sprite_brush_resources=[]`, `video_brush_resources=[]`, `text_missing_glyphs=0`; `language=en`; FNV-1a 64 `0x20123173C1355AD5`.
- `settings_basic` (FNV `0x2120D0E89DFF8E83`): stack screens `["title","settings"]`, stack assets `["WB_Title","WB_Setting"]`; title drawn 54 nodes, settings drawn 131 nodes; focus path `Root/PanelOverlay/Content/HeaderOverlay/DefaultButton/NavButton`; settings stats include `texture_quads=21`, `solid_quads=8`, `glyph_quads=292`, `default_texts_skipped=1`, `focus_outlines=0`, missing/replacement=1/1. `settings_sound` FNV `0x95294B1E46BA33BA`, `settings_language` FNV `0xCACFBA6FF1F7A371`.
- `difficulty_select` (FNV `0xEB1E74E2D3DCF0DA`): states include `difficulty_selected=true`; focus `Card_Normal/Overlay_Root/NavButton`; 127 glyph quads, 23 texture quads, 2 sprite quads.
- `title_default`/`title_has_save`: FNV `0xC3521084E0878B53` / `0x27E00E9446DA95E8` (states distinct; the title mismatch is visual/asset/state text, not identical hashes).

### 4. Mismatch ledger (expected/original vs observed/port)

All statuses are **OPEN** — no fixes were attempted in this P05-B slice. Evidence references: original frames `C:/dgps4-a6/work/par05/orig_fresh/run01/shots/*.png`; port frames `C:/dgps4-a6/work/par05/port_frames_clean/*.png`; sidecars same path; `visual_checks.json`; candidate layouts/bindings in `C:/dgps4-a6/work/wt_par05` @ `2c594d42`. Exact fix estimates need exe/native-behavior verification; where a native constant is not recovered it is marked as such.

**M01 — `U+00D7` resolution separator missing from main-stack atlas (placeholder replacement glyph).**
- Original `007_06_settings_general` Resolution row renders `960×720`; candidate `settings_basic` renders `960?720`. Candidate sidecars `settings_basic` and `settings_confirm` both report `text_missing_glyphs=1`, `text_replacement_glyphs=1` on the `settings` screen (all other 26 scenarios report 0/0).
- Candidate p88 report (`reports/tasks/p88.md` @ `2c594d42`) documents native `GetOptionTexts(2)` formatting `%dx%d` and that the committed atlas has codepoint 215 only in `promptfont` (sizes 112/120), absent from all main-stack faces.
- Root cause: real font/atlas asset gap. Fix: add `U+00D7` to the main-stack composite font corpus and rebake the affected atlas pages with the real font pipeline, then refresh pinned atlas/parity/golden hashes. Severity: high (replacement glyph on a core settings row).

**M02 — `WB_Common_Frame` + `DialogueBox_sub` center overlay covers settings/difficulty content.**
- Original `006`/`007`/`008`/`011` show one outer settings/difficulty frame, top heading frame, fully visible tabs/rows/cards. Candidate `settings_basic`, `settings_sound`, `settings_language`, `difficulty_select` draw a huge central dark panel with scrollwork frame at approximately `x293-668, y35-283`, hiding the Sound Settings tab, right-column labels/sliders, subtitle/description text, difficulty card headings/descriptions, and difficulty progress/stat details.
- Candidate layout `WB_Setting.json` @ `2c594d42` declares `Root/PanelOverlay/BackgroundImage` (`DialogueBox_sub`, OverlaySlot order 1, HAlign_Fill/VAlign_Center, top padding 40) and `Root/PanelOverlay/WB_Common_Frame` (`WB_Common_Frame_C`, OverlaySlot order 3, fill, Visible); `WB_Common_Frame.json` draws `Overlay_0/Frame` with `T_MainGame_RunSkillFrame` fill via `OverlaySlot_0` (HAlign_Fill/VAlign_Fill); `WB_DifficultySelect.json` also contains `Root/PanelOverlay/WB_Common_Frame` Visible. Candidate sidecar `settings_basic` draws textures including `dialoguebox_sub` and `t_maingame_runskillframe`; p88 reports helper a3 isolated this overlay as the largest aligned-scenario residual.
- Root cause: mismatch in native `BCS_CommonFrameWidget`/overlay visibility, slot sizing, or z-order for the host renderer; p88 reports helper a3's overlay branch was not merged. Fix: compare `WB_Setting`/`WB_DifficultySelect`/`BCS_CommonFrameWidget` runtime layout against original/native slot behavior and hide/size the center frame; add a regression capture check that tabs/rows/cards are unobstructed. Severity: critical for UI parity (drives MAE 21-27 on settings, 23.88 on difficulty).

**M03 — title-screen widgets leak into the settings modal; wrong default focus / Default button state; missing subtitle/description.**
- Candidate `settings_basic`/`settings_sound`/`settings_language` stack is `title` + `settings` and draws both screens (title 54 nodes, settings 131 nodes). Port crops show faint `DEMO` at ~`x76-95,y78-87`, outline `Delete Save Data` at ~`x730-879,y85-114`, faint red `Quit Game` behind the Confirm button, and faint lower-left `CREDITS`; original settings frames show only the dark blurred backdrop in those regions (`crops/orig_set_topleft.png`, `orig_set_topright.png`, `orig_set_botcenter.png` vs `port_set_*.png`).
- Candidate scenario steps explicitly focus `Root/PanelOverlay/Content/HeaderOverlay/DefaultButton`; sidecar `focus_path=Root/PanelOverlay/Content/HeaderOverlay/DefaultButton/NavButton`; frame shows a filled pink `Default` button at right and `focus_outlines=0`. Original `007`/`008` focus the first content row instead: original 007 has hot-pink pixels in the rows-only region `(60,210)-(900,440)` = 1450 px, bbox `[75,227,469,255]` (outline around Graphics Quality), while port has 0 hot-pink pixels in that rows region; original Default button is a grey outline, not pink filled. Original `007`/`008` also show subtitle `Just the way yo` (original string) and `Change general settings.`/`Change sound settings.`; these are absent/hidden in the port frame.
- Root cause: modal stack occlusion/background blur not hiding title controls + p18 scenario focus/default-state binding mismatch or unrecovered DefaultButton disabled rule. Fix: reproduce original settings modal composition (occlude/blur title widgets) and inspect original focus/default state; adjust `build_p18_flow_bindings.py` settings scenarios to focus the original first row and render Default disabled-outline unless changed per original. Severity: high.

**M04 — disabled `Continue` label styling: opaque `#C0C0C0` vs original dimmed pink.**
- Fresh original `006_05_title` has 175 pink pixels in Continue label region `(390,340)-(570,375)`, bbox `[457,350,502,359]`, top/mean color `#8B1742` (mean RGB 128.56,24.78,63.79); `010_09_title_after_settings` has 275 pink pixels, top `#8C1743`. Candidate `title_default` has **0** pink pixels there and a bright label of 124 px, bbox `[466,351,494,358]`, top `#C0C0C0` (75 px; mean 179.22,179.11,179.36). p88 documents original dimmed pink as `FF005A` blended (~0.45 alpha) over the disabled fill (`(45,43,46)` original vs `(46,43,48)` port).
- Root cause: host renderer selects layout `DisabledForeground` `C0C0C0`; native disabled-content opacity/colour rule is not recovered (p88 explicitly says do not invent the 0.45 factor without exe evidence). Fix: recover the native UINavButton disabled-content rule from exe/xrefs and reproduce it; add a pixel regression. Severity: medium-high (title is the `UI_NEAR_MATCH` pair; this + live background separate the remaining gap).

**M05 — title version string `DEMO` instead of `Ver.1.0.2`.**
- Fresh original `006_05_title` top-left near-white text (region `(64,72)-(140,100)`, min channel >=180, spread <=25 to exclude the orange candle flame): 136 px, bbox `[72,80,117,96]`, top `#E7E7E7`, reads `Ver.1.0.2`. Candidate `title_default` in the same region: 59 px, bbox `[76,78,92,84]`, top `#E8E8E8`, reads `DEMO`. p88 documents host uses `SYS_VERSION_DEMO_000`; the state-dependent version label rule is not recovered. Fix: recover version-label selection from exe/data and wire real version string; check `Delete Save Data` enabled/disabled state at the same time (p88 unresolved). Severity: medium (text/state mismatch; also affects settings title leak).

**M06 — legal notice (`boot`) typography, wrapping, missing pink mascot, extra Japanese `スキップ` in English mode.**
- Original `003_03_legal_notice`: pink title 1971 px, bbox `[155,112,396,135]` (top `#D01961`, height 24 px); white body text (region `(100,180)-(780,480)` excluding the right-side mascot; near-white min channel >=170, spread <=45) 7225 px, bbox `[156,225,707,426]`, bold/larger, wraps `With real alcohol, however, please follow the law and enjoy it in moderation, at your / own pace and within your limits.`; pink mascot graphic at right `x~820-920,y~350-490`; no bright bottom-right skip label (0 px >=120 in `(700,480)-(960,535)`).
- Candidate `boot`: bold/smaller pink title 916 px, bbox `[156,172,313,187]` (down ~60 px, height 16 px); white body 4438 px, bbox `[155,212,636,366]`, single-line unwrapped up to x636; no mascot; bottom-right Japanese `スキップ` 89 px, bbox `[858,509,897,517]`, even though sidecar `language=en`. Source `boot` sidecar has `texture_paths_used=[]`.
- Root cause: host boot layout/font sizing and missing mascot asset/brush/texture; unexpected skip label key/locale and/or original layout hides skip at this state. Fix: match original boot typography/wrap and asset placement; add the mascot image brush/layout; gate skip label to original timing/locale (`Skip` or none as original; never Japanese under `en`). Severity: medium-high (99.55% content changed; localization defect).

**M07 — language-select missing right-side mascot graphic and visibly smaller/thinner typography.**
- Fresh original `001_01_lang_select` right-side mascot region `(780,300)-(960,540)` (below the language buttons) has 3593 non-clear pixels (>=25) with bbox `[840,313,891,507]`, top color `#D07F92`, mean RGB `185.73,121.73,133.25` (pink mascot/hand graphic with dark outline); candidate `language_select` has **0** pixels in that region (no mascot; only language-button text above it at y~250-281). Visual comparison shows original labels are heavier/bolder while candidate labels are smaller/thinner.
- Quantitative pair confirmation: `01_lang_select` onlyRef 11,044 vs onlyPort 2,224 (content changed 66.08%, opaque MAE 4.89); `02_lang_select_confirm_hover` onlyRef 11,177 vs onlyPort 2,220. Candidate `language_select` uses 2 textures (`title03_button_normal`, `base_button_hovered`); no mascot texture in its sidecar `texture_paths_used`.
- Root cause: missing mascot asset/brush in language-select composition + font face/weight mismatch. Fix: restore original mascot texture/layout and font selection in the language-select widget; add pixel check of the right region. Severity: medium-high.

**M08 — difficulty-select stats values wrong in scenario bindings, LEVEL bar mis-sized/clipped, Confirm/Back merged, cards obscured.**
- Fresh original `011_10_difficulty` shows `Max Intoxication 15`, `Lives (number of candles) 0`, `Starting Hand Size 0`, `Max Hand Size 2`, `100`, `LEVEL 1/20` with progress bar labeled `0/30`, checked `[Straight]` card with description, unchecked grey `[Strong]` card, and separate `Confirm`/`Back` buttons.
- Candidate `difficulty_select` frame shows `Lives (number of candles) 3`, `Starting Hand Size 4`, `Max Hand Size 6`; a large teal `LEVEL` progress block clipping the LEVEL/numbers; card text strips clipped/obscured by the M02 center overlay; one merged wide grey button bar containing `Confirm` and `Back`. Sidecar states `difficulty_selected=true` and focus `Card_Normal/Overlay_Root/NavButton`.
- Binding defect: `analysis/ui/runtime/p18_flow_bindings.json` @ `2c594d42`, scenario `difficulty_select`, `steps` explicitly set `Text_LP="3"`, `Text_InitialHandCount="4"`, `Text_HandLimit="6"`, while the same scenario's `p02_description` records the original captured values `Lives 0, Starting Hand Size 0, Max Hand Size 2` (also matching fresh original `011`). Thus the candidate frame is being asked to render non-original values by the scenario itself, in addition to layout defects.
- Root cause: stale/wrong flow-binding text values (3/4/6 vs 0/0/2), plus difficulty layout/overlay/bar sizing/Confirm-Back button-group issues. Fix: correct `build_p18_flow_bindings.py` difficulty_select values to 0/0/2 (and regenerate bindings/goldens), then fix difficulty layout/overlay/button slots against original; verify `LEVEL 1/20`, `0/30` bar, and cards legible. Severity: high.

**M09 — comic/opening quote: design-time preview placeholder `WWWW...` rendered, missing comic panel art, Skip button missing border and localized to Japanese under `en`.**
- Fresh original `012_11_opening_quote` shows white italic dialogue text `Oh, I'm` at top (284 bright px, bbox `[349,93,390,108]`), a central comic panel with rich art (40,340 non-black px >=24 in `(260,195)-(700,400)`, bbox `[282,198,685,395]`), and a bordered English `Skip` button (pixels >=100: 455 px, bbox `[755,425,864,454]`; label `Skip` >=180: 91 px, bbox `[796,435,822,449]`).
- Candidate `comic` frame: center panel non-black pixels = **0**; top bright 559 px, bbox `[431,103,513,124]`, visually reads **`WWWWWWWWWWW` / `WWWW`** — the design-time preview value of `WB_MainGame_DialogueText.PreviewDialogueText` in `WB_ComicEvent.json` (`"WWWWWWWWWWW\r\nWWWW"`, 15 glyphs); bottom-right has only Japanese `スキップ` (95 px >=100, bbox `[790,436,829,444]`; >=180: 67 px) with no button outline/background, despite sidecar `language=en`. Sidecar `glyph_quads=19` = 15 `W` glyphs + 4 katakana glyphs; `texture_quads=2`, `sprite_quads=0`, no video/material brushes; `WB_ComicEvent.json` has `CanvasPanel_0/WB_MainGame_DialogueText` Visible, `ScaleBox_34/.../Image` (`T_EVENT_000_095`) and `ScaleBox_0/ImageFull` (`T_EVENT_000_120`) Collapsed, and a nested `SkipButton` (`WB_Common_SkipButton_C`); its animation list includes `ChangeImage_INST`; candidate scenario only samples `FadeIn` at 0.5 s.
- `12_opening_cutscene` maps to the same candidate `comic` frame; the fresh original `013_12_opening_cutscene` is a different cutscene state, so this pair also fails (UI MAE 8.64).
- Root cause: the host renders the widget blueprint's stored preview text instead of runtime comic dialogue; comic panel image widgets are Collapsed/not driven by `ChangeImage`/event state (missing textures/media); nested `WB_Common_SkipButton` layout/brush is not composed; skip string is not localized for `en`. Fix: never draw design-time `PreviewDialogueText` at runtime; wire real event/dialogue text (matching original `Oh, I'm` partial/typewriter state) and comic panel texture/animation; instantiate the real Skip button layout and localize its label (`Skip` under `en` or hide per original timing). **Severity: P0 placeholder/content defect** (the host currently displays `WWWW` preview text as game content; also explains missing `ChangeImage`/asset evidence). `comic` full-frame UI MAE 7.78/8.64 and 22-23% content changed.

**M10 — live 3D/movie/comic backgrounds absent in standalone host frames (0/11 full-frame PASS).**
- Candidate standalone frames render flat clear `#101018` interior (`title_default` interior background; port pixel at `(480,270)` is `[16,16,16]` on comic etc.; no title 3D candle scene, no blurred tavern/settings backdrop, no comic panel art, no boot movie frame). Original frames contain the live shipping render (candle-lit title scene and logo lighting `006`/`010`; blurred backdrop in `007`/`008`; comic art in `012`; etc.).
- Consequence: 11/11 full-frame FAIL; e.g. `05_title` UI opaque MAE 2.67 but full MAE 14.70, SSIM 0.834; `09_title_after_settings` UI 5.63 vs full 19.12, SSIM 0.801; `06_settings_general` full 23.07/SSIM 0.502; `10_difficulty` full 20.00/SSIM 0.620. This matches p88's committed 0/57 full-frame PASS finding and is a renderer/background-composition gap, not a p88 UI metric failure by itself. Fix: composite real game 3D/movie/comic/video content under UI frames (GNM/UE scene or captured/composited backgrounds for host comparisons); until then full-frame parity cannot pass. Severity: critical for full-frame parity; UI-layer verdicts are the usable parity signal.

### 5. Coverage limitations and non-claims

- Fresh capture is the p49 `boot_title` plan (13 shots). 11 shots have candidate scenarios; 2 (`04_splash_alliance`, `04b_boot_video_card`) do not. `p49_late_flow` (21 shots) and `p02_golden` (32 shots) were not freshly recaptured; their committed p88/p90 results remain the only reference in this slice, and owner a42's P05-A/C/D work covers them. Do not read this report as fresh verification of those 53 shots.
- `tools/ui/p88_parity.py validate --originals-dir <fresh>` fails by design against the committed manifest with 13 reference-sha mismatches (`parity_freshref.log`), because committed p49 `.png.b64` references are fixed captures while fresh frames are live screen captures. `fresh_ref_compare.py` therefore records fresh sha256 per file, validates the capture manifest/trace, and uses the same p88 matte/UI-verdict/imgdiff functions on the fresh frames. This is not a mapping or manifest corruption; committed p88 provenance is unchanged.
- Fresh capture args include `-AllowSoftwareRendering` on the real shipping exe (software D3D11 path); `env.json` does not record an adapter name, so this report does not claim a specific GPU/WARP adapter string beyond the captured args.
- `04b_boot_video_card` fresh-vs-committed delta (MAE 9.51, 20.9% changed, full-frame diff) is consistent with a moving boot movie frame; since no candidate scenario exists, it does not affect the 11-pair verdict table.

## Changes

- Added `reports/helpers/par05-agent-6.md` (this report).
- Added `reports/evidence/par05/agent6/` (small derived JSON/scripts/docs only; no original images, binaries, or secrets):
  - `README.md` — material index, candidate pin, reproduction commands.
  - `fresh_capture_manifest.json` (sha256 `d2820b4c7c6e3c051e4477387ff7ef5762a9292bc0d6cdaa4ac8cc4f6c78868f`).
  - `port_frames_manifest.json` (`a039a0bb091a22a1585e30739443aa1e484d79c6416a3493da1a3187339ecd52`).
  - `fresh_ref_compare.json` (`8114f86f446fd9fa1654d48cc55873f06a11cb03373aa5ddc4c9be76d0a1fdaf`), `fresh_ref_compare.py` (`4c08d14797b4e79152aefaf31afc9f46bfd6e0cfcdee273ec26e471b8f044539`). The run log `C:\dgps4-a6\work\par05\fresh_ref_compare.log` (4,595 B, sha256 `c63f214b253564c525e12b821477c7911efb3315dfee3528bd518457a1d7285b`) stays out of git because `.gitignore:179` ignores `*.log`.
  - `pair_summary.json` (`151c8b14cb930741ef47bac821b09cfa3dde029371c26fcde0d7f22115a6c464`), `sidecar_summary.json` (`24e09de2d1804f53d42d519928b48159a7fe2ee702d0341edea3c299e1077683`).
  - `visual_checks.json` (`59aeff6ecf2c19062dc6e9365a3dca5de7167b9178ca87eae8119402dca22d08`), `visual_checks.py` (`5cc53c40a12bb68277540562bc4e0930bc23d89b36ba0bb4e7ad2163790a78d2`).
- **No changes** to `src/`, `tools/`, `analysis/`, `tests/`, `docs/`, board files, or other agents' reports. No fixes were applied for M01-M10; all are OPEN in this P05-B observation slice.
- Out-of-repo work retained on this RDP: `C:\dgps4-a6\work\par05\orig_fresh\run01\`, `originals_fresh\`, `port_frames_clean\`, `build\bin\dg_ui_real_flow_demo.exe`, `crops\`, `evidence_out\`, `parity_freshref.log`, `check_tree.py`, `render_report_clean.json`.

## Verification

Commands actually run in this task (PowerShell; previous season of this same task built/rendered, this session re-ran tests and re-verified all outputs/comparisons):

```powershell
# Candidate UI tree check against 2c594d42 (git blob SHA-1) and tip diff check
cd C:\dgps4-a6\repo
git diff --name-only 2c594d42 a520f1f1   # 0 paths under src/ui, tools/ui, analysis/ui, tests/ui
python C:\dgps4-a6\work\par05\check_tree.py
# -> commit 2c594d42 ui-tree blobs 304 same 304 diff 0 missing 0

# Clean candidate build (Ninja/Mingw64 Release, worktree @ 2c594d42)
cmake -S C:\dgps4-a6\work\wt_par05 -B C:\dgps4-a6\work\par05\build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe -DDG_UI_WITH_D04_RENDERER=ON -DDG_BUILD_TESTS=ON -DDG_UI_BUILD_TESTS=ON -DDG_WARNINGS_AS_ERRORS=OFF
cd C:\dgps4-a6\work\par05\build; & ninja dg_ui_real_flow_demo dg_ui_tests
# -> [93/94] Linking CXX executable bin\dg_ui_real_flow_demo.exe; 94 steps succeeded
& C:\dgps4-a6\work\par05\build\bin\dg_ui_tests.exe
# -> dg_ui_tests: passed=122 failed=0 skipped=0 total=122 (exit=0)

# Fresh original capture (argv recorded in orig_fresh\run01\env.json)
python C:\dgps4-a6\work\wt_par05\tools\rev\capture\p49_capture.py --mode plan --out C:\dgps4-a6\work\par05\orig_fresh\run01 --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe --args "-windowed -ResX=960 -ResY=540 -WinX=0 -WinY=0 -d3d11 -AllowSoftwareRendering -nosplash" --capture-method screen --input-mode auto --plan C:\dgps4-a6\work\wt_par05\tools\rev\capture\scenarios\boot_title.json --sigs C:\dgps4-a6\work\wt_par05\tools\rev\capture\sigs\boot_title.json --fresh-userdata
# -> agent_done.json: status=ok, shots=13, records=218, elapsed_ms=175292, finished 2027-01-01T02:30:59.553Z

# Clean candidate render (28 scenarios x 3 clears)
cd C:\dgps4-a6\work\wt_par05
python tools\ui\p88_capture_harness.py render --demo C:\dgps4-a6\work\par05\build\bin\dg_ui_real_flow_demo.exe --pack-dir C:/dgps4-cache/bundle --pages-dir C:/dgps4-cache/analysis/fonts/atlas --frames-dir C:\dgps4-a6\work\par05\port_frames_clean --jobs 8 --json-out C:\dgps4-a6\work\par05\render_report_clean.json
# -> render: 28 scenarios, 84 frames expected, 0 errors; failures=[]

# Fresh-original vs candidate comparison (deterministic; re-run hash unchanged)
cd C:\dgps4-a6\work\par05
python fresh_ref_compare.py
# -> wrote fresh_ref_compare.json sha256 8114f86f446fd9fa1654d48cc55873f06a11cb03373aa5ddc4c9be76d0a1fdaf
# -> 13 entries: 11 compared (10 UI_RESIDUAL, 1 UI_NEAR_MATCH, 0 UI_PASS; 11 full FAIL), 2 no_port_scenario
python visual_checks.py
# -> wrote visual_checks.json (region measurements quoted in Findings)
```

Verification results:

- Fresh capture trace: 13 shots, 217 non-empty trace lines, sha256 `74fd3fbf5f867df1466d906c88f85bbb9f393d53b6e5168eec88729d530f51f6`; `status=ok`; exe sha256 matches the canonical shipping exe `9c657b78...aa082`; fresh userdata reset recorded in trace (`userdata_reset`, dirs absent before).
- Port render: `failures=[]`, `frames_expected=84`, 28 scenarios, viewport 960x540, backend quad; `render_report_clean.json` sha256 `a039a0bb...` component; exe sha256 `46956e4b...c7b0`; 112/112 files byte-identical between `port_frames_clean` and `port_frames`.
- Pair comparison: `fresh_reference_sha256` recorded for all 11 fresh frames; 11/11 `port_exe_fnv_matches_sidecar=true`; 11/11 UI verdicts equal committed p88 verdicts (`UI_RESIDUAL` x10, `UI_NEAR_MATCH` x1); 0/11 full-frame PASS; `05_title` UI MAE 2.67 vs full MAE 14.70; `01` onlyRef 11044 vs onlyPort 2224; `11` onlyRef 36354 vs onlyPort 7137; `06` UI MAE 26.72; `10` UI MAE 23.88.
- Visual checks (`visual_checks.json`, sha256 `59aeff6e...ca22d08`): M04 original pink 175 px bbox `[457,350,502,359]` top `#8B1742` vs port 0 pink / 124 px `#C0C0C0` label; M05 original near-white 136 px `[72,80,117,96]` vs port 59 px `[76,78,92,84]`; M06 original title 1971 px vs port 916 px, body near-white 7225 vs 4438 px, bottom-right 0 vs 89 px; M07 right-side mascot region 3593 vs 0 px; M09 center panel 40340 vs 0 px, original Skip button area 455 px vs port glyph-only 95 px, quote 284 vs 559 px; M02 hot-pink rows-only 1450 vs 0 px.
- Sidecar audit: 28/28 scenarios `last_errors=[]`; 0 unresolved/upload/page failures; missing/replacement glyph counters only on `settings_basic` and `settings_confirm` (1/1 each); `comic` glyph_quads 19 and no sprite/material/video brushes.
- Negative check recorded truthfully: running `p88_parity.py validate` against fresh originals failed with 13 reference sha256 mismatches (`parity_freshref.log`); this is expected because the committed manifest pins committed b64 originals. The actual comparison uses the dedicated fresh-reference driver documented above, with deterministic JSON output (hash unchanged across rerun).

## Handoff / Next steps

- **Owner a42:** treat P05-B as **MISMATCH** with 10 OPEN items M01-M10; attach `reports/helpers/par05-agent-6.md` and `reports/evidence/par05/agent6/` to `reports/tasks/par05.md` consolidation. Fresh capture and comparison are complete for the `boot_title` plan; no fresh coverage is claimed for late_flow/p02.
- **Fix priority for a follow-up UI fix task (fix01-fix11 on main has no dedicated UI row):**
  1. **M09 (P0 placeholder):** stop rendering `WB_MainGame_DialogueText.PreviewDialogueText` (`WWWW...`) in `comic`; wire real event/comic dialogue text, reference `T_EVENT_000_095`/`T_EVENT_000_120` via `ChangeImage`, compose `WB_Common_SkipButton` layout/brush, and localize skip to English (`Skip` or hide per original state). Verify `11_opening_quote`/`12_opening_cutscene` with new captures.
  2. **M08:** fix `difficulty_select` binding text values to original `0/0/2` (currently `3/4/6` in `build_p18_flow_bindings.py`), regenerate bindings/goldens; fix LEVEL bar sizing/clipping, Confirm/Back grouping, and card visibility.
  3. **M02/M03:** fix `WB_Common_Frame`/`DialogueBox_sub` overlay sizing/visibility/z-order and settings modal occlusion of title widgets; align settings focus/default state and restore description/subtitle; add original-frame regression checks.
  4. **M01:** real atlas rebake with `U+00D7` in main-stack composite font corpus; refresh pinned font/parity/golden hashes (p88 helper a56 follow-up).
  5. **M04/M05:** recover native disabled-content opacity/colour and version-label rule from exe/xrefs/data (do not hardcode unverified factor); wire `Ver.1.0.2`.
  6. **M06/M07:** restore missing mascot textures/layouts, match boot legal-notice font/wrap and remove/prevent Japanese skip under `en`; match language-select font weight.
  7. **M10:** background composition (3D/movie/CG/comic) needed before any full-frame PASS; keep UI-layer matte verdicts as the current parity signal.
- **Additional fresh coverage (optional next helper):** run the same `p49_capture.py --mode plan` driver on the `p49_late_flow` (21 shots) and `p02_golden` (32 shots) plans, then rerun `fresh_ref_compare.py` adapted to those reference directories; expect live-capture deltas from committed b64 and compare UI verdicts against owner a42's P05-A/C/D numbers. Keep media out of git and record manifests/hashes the same way.
- **Owner/helper coordination:** P05-C (menu/flow states), P05-D (synthetic/reference-only audit) and P05-E (resolution/scaling, agent-25) remain outside this report; P05-B evidence is complete for the claimed boot_title plan and ready for consolidation.
