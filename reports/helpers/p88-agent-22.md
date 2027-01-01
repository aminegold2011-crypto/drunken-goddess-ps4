# p88 — agent-22 helper report: original-vs-port screenshot parity harness, mapping table and evidence

## Summary

I delivered the ORIGINAL-capture + parity-harness slice assigned by owner agent-33:

1. **`analysis/ui/runtime/p88_shot_mapping.json`** (`dgps4.p88_shot_mapping/1`, 66 entries) maps every curated real original-game screenshot — 13 `p49_boot_title`, 21 `p49_late_flow` (real UE 5.8 WARP 960x540 captures of `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`) and 32 `p02_golden` (committed 960x540 originals in `analysis/rev/captures/shots/`) — to the matching p18 host flow scenario, its mapping class, provenance state and an explicit note. 57 entries map to 19 distinct p18 scenarios; 9 entries have no host scenario yet and are marked `no_port_scenario`.
2. **`tools/ui/p88_parity.py`** — deterministic parity harness with `validate`, `analyze` and `check` subcommands. Inputs: `--port-frames DIR` (default/black/white PNGs + sidecar JSON from `dg_ui_real_flow_demo`), decoded originals (`--originals-dir`, `--p02-shots`) and the mapping table. Outputs: original+port PNG pair copies to an out-of-repo cache dir (`--pairs-dir`), sha256/FNV-1a 64 provenance on both sides, full-frame `tools/parity/imgdiff.py` comparisons, UI-layer opaque-matte metrics (three-clear matte when `_black`/`_white` frames exist, alpha-less clear-difference region fallback otherwise), and deterministic JSON evidence (`analysis/ui/runtime/p88_parity.json`).
3. **`tests/ui/test_p88_parity.py`** — 38 unit/integration/consistency tests (all pass): pure helpers, synthetic 3-clear and fallback masks, matte dispatch, CLI `validate`/`analyze`/`check` on a synthetic workspace, pairs-dir/work-dir repo guards, committed mapping coverage, and committed evidence internal-consistency checks.
4. **`analysis/ui/runtime/p88_parity.json`** (571,215 bytes) — full evidence on the clean base host build (`486a7c4`, 28 rendered scenarios x 3 clears = 84 frames). This is the **base baseline**; final integrated frames from `agent-33/p88` were not yet on origin at delivery time (see Handoff for the exact one-command rerun).

No `src/ui/**`, `analysis/rev/captures/**` or `reports/tasks/p88.md` files were touched.

## Findings

### Mapping (`p88_shot_mapping.json`)

| Mapping class | Entries | Meaning |
|---|---:|---|
| `aligned` | 24 | Same screen/state family as the mapped p18 scenario |
| `aligned_state_variant` | 4 | Same widget family, different state/sub-selection |
| `partial_layer` | 29 | Composite original; the p18 scenario renders one layer of it |
| `no_port_scenario` | 9 | No p18 scenario renders this screen/state yet |

Reference sets: `p49_boot_title` 13, `p49_late_flow` 21, `p02_golden` 32 (total 66).
19 of 28 p18 scenarios are referenced by at least one original:
`language_select, boot, title_default, settings_basic, settings_sound, settings_language, difficulty_select, comic, title_has_save, search_level_round_banner, search_mode, choice_simple, bar_hud, trick_list, game_over, game_menu, choice, game_menu_title_confirm, drink_result`.
The 9 p18 scenarios with no curated original are:
`title_exit_confirm, title_delete_confirm, credits, settings_confirm, main_hud, game_menu_quit, ending, ending_kari, tips`.
The 9 `no_port_scenario` entries are:
`p49_boot_04_splash_alliance, p49_boot_04b_boot_video_card, p49_late_56_after_rule_accept_b, p02_001_probe_01, p02_003_after_lang_confirm, p02_004_after_splash_wait, p02_005_after_splash_wait2, p02_118_after_fade, p02_141_continue_load2`.

Notable mapping decisions (all documented in each entry's `note`):
- `p02_162_search_bar_choose5` maps to **`drink_result`** (`partial_layer`): the original shows the in-search bar/drink-result reveal, and p18 `drink_result` renders the `WB_MainGame_DrinkResult` slot over the bar HUD. This is a partial-layer mapping, not an exact screen match; it is the weakest pairing in the table (MAE 139.56, changed 96.1%).
- `p49_late_84_settings_language_sound_tab` (manifest state `settings_sound`) maps to `settings_sound`; `p49_late_85_settings_language_b` maps to `settings_language` (the manifest state names lag the actual tab shown).
- 57 mapping entries cover 66 manifest shots with zero duplicates and zero unmapped shots; for p49 the mapped file equals the manifest `raw_name`, for p02 the file stem is matched to the golden manifest path (p02 `tag` is `probe_01` while file stem is `001_probe_01`).

### Evidence on clean base host build (`486a7c4`)

Port run: `dg_ui_real_flow_demo.exe`, 870,912 bytes, sha256 `95153034783065315139b467295ee665e11b49b9ea893db6337540a993a601b4`; label `clean-base-486a7c4-standalone`; 28 scenarios x 3 clears rendered to `C:/dgps4-cache/p88/port_frames_base` with 0 failures (log `render_base.log`).

- `entries_total=66`, `entries_with_port_scenario=57`, `entries_no_port_scenario=9`, `entries_compared=57`, `entries_missing_port_frame=0`.
- Provenance: **66/66** manifest sha256 checks match (`p49_boot_title` 13/13, `p49_late_flow` 21/21, `p02_golden` 32/32; 0 mismatched, 0 missing). **19/19** referenced scenario sidecars match FNV-1a 64 of the decoded RGBA frame with alpha=255 (0 mismatches); 0 sidecar scenario-name mismatches; 0 unresolved/placeholder stats reported by the base sidecars.
- Matte: all **57** compared entries use `three_clear_matte` (0 fallback). Source-over linearity check `alpha_channel_spread_gt2_pixels`: 50 entries 0, 5 entries 1, 2 entries 2 pixels (max 2 of 518,400 = 0.000386%, 8-bit rounding; the 5/2 outliers are on `settings_language`, `difficulty_select`, `game_menu` scenarios). No systematic non-linearity.
- **Full-frame (`imgdiff.py`, default profile): 0 PASS / 57 FAIL.** Expected: the host renders the recovered UI over a solid clear colour while every real original frame composites UI over the live game (3D scene, boot movie, CG, runtime dialogue). Best full-frame SSIM: `p49_boot_02_lang_select_confirm_hover` ssim_luma 0.9338, mae 3.17, changed 4.86%; worst (partial layer) `p49_late_93_drunken_deception_1` mae 105.16.
- **UI-layer verdict (opaque matte only): 4 `UI_NEAR_MATCH` / 53 `UI_RESIDUAL`.**
  Near matches (all four are title-screen captures):
  - `p49_boot_05_title` -> `title_default`: opaque 250,614 px (48.34% of frame), MAE 3.31, changed 5.89%, content-changed 7.52%.
  - `p02_006_video_05` -> `title_default`: MAE 3.33, changed 5.89%, content-changed 7.41%.
  - `p49_late_03_probe_title2` -> `title_has_save`: MAE 2.69, changed 4.38%, content-changed 5.37%.
  - `p02_139_title_after_save_b` -> `title_has_save`: MAE 2.68, changed 4.38%, content-changed 5.37%.
  These pass because the original title UI occupies 48.34% opaque coverage and the base title widget layout/text is close. **Caveat:** the base demo renders `title_default` and `title_has_save` pixel-identically (both sidecar `fnv1a64=0xCBEC7AA0624A2798`); owner agent-33's title has-save/state fix was still uncommitted and is expected to change these numbers.
- By mapping class: `aligned` 24 compared -> 4 near / 20 residual, 0 full-frame pass; `aligned_state_variant` 4 -> 0 near / 4 residual; `partial_layer` 29 -> 0 near / 29 residual.
- Residual clusters worth owner attention (base demo): settings pages `settings_basic` MAE ~26.4 (opaque 85.6%), `settings_sound` ~21.1-21.4, `settings_language` ~21.5-21.8, `difficulty_select` ~23.7; `language_select` MAE 4.59-6.54 but content-changed 66-90% (option list state/text); `comic` MAE 7.8-? with 100% opaque coverage; `search_mode`/`bar_hud`/`choice`/`trick_list`/`drink_result` MAE 60-140 (partial layers + missing runtime bindings/clear-only subpanels). These are consistent with agent-56's separate real UI fixes (settings/language runtime content) and the known `WB_Setting` center-panel overlay residual.
- `p02_162_search_bar_choose5` -> `drink_result`: MAE 139.56, changed 96.1%, content-changed 99.9% — weakest pairing; keep `partial_layer`, needs real bar/search runtime content to become meaningful.

### Fallback mode

`--clear-color` / alpha-less `clear_diff_region_fallback` is implemented and unit-tested on synthetic frames (background = `--clear-color` override else most-common RGB pixel with deterministic lowest-value tie-break; region = max channel delta > 2). It was not needed for the committed base evidence because all 84 base frames include `_black`/`_white` clears. It exists for peers/owners who only render default frames: its `matte.note` labels it lower-confidence and `ui_layer.translucent` is excluded from the verdict.

## Changes

- Added `analysis/ui/runtime/p88_shot_mapping.json` (37,448 bytes, 66 entries, schema `dgps4.p88_shot_mapping/1`).
- Added `tools/ui/p88_parity.py` (64,801 bytes) — pure helpers (`fnv1a64_bytes`, `fnv1a64_rgba_opaque`, `rgb_hashes`, `hash_png_and_decode`, `parse_clear_color`, `most_common_rgb`, `analyze_fallback_region`, `analyze_scenario_pair`, `summarize_port_capture`, `pair_copy_names`, `validate_mapping`, `load_port_scenario`, `run_full_frame`, `analyze`, `print_table`) plus `validate`/`analyze`/`check` CLI. Reuses `tools/ui/p18_agent29_parity.py` matte/verdict/summarize helpers and `tools/parity/imgdiff.py` for full-frame reports. Refuses `--pairs-dir`/`--work-dir` inside the repository; copies PNGs only on request; excludes sidecar `bindings` (absolute host path) and all host paths from evidence.
- Added `tests/ui/test_p88_parity.py` (52,499 bytes, 38 tests).
- Added `analysis/ui/runtime/p88_parity.json` (571,215 bytes) — deterministic, `sort_keys=True`, LF, 2-space JSON; no absolute host paths (checked by tests).
- Added this report `reports/helpers/p88-agent-22.md`.

Pair copies (114 PNGs = 57 pairs, 147,393,760 bytes) were written outside the repo to `C:/dgps4-cache/p88/parity_pairs/` using naming `<entry-id>__original.png` and `<entry-id>__port_<scenario>.png`; the names are recorded in evidence `pair_files` so the owner can inspect them, and the copies are never committed. imgdiff work reports (41 KB each) are in `C:/dgps4-cache/p88/imgdiff_work/`.

## Verification

All commands run from the repository root on Windows RDP a22 (Python 3.12.10).

1. Decoded the 34 real p49 originals once into `C:/dgps4-cache/p88/originals/{p49_boot_title,p49_late_flow}` using:
   `python tools/rev/capture/p49_evidence.py decode --bundle analysis/rev/captures/p49/boot_title --out C:/dgps4-cache/p88/originals/p49_boot_title`
   and the same for `analysis/rev/captures/p49/late_flow`.
2. Mapping validation on real references and manifests:
   `python tools/ui/p88_parity.py validate --originals-dir C:/dgps4-cache/p88/originals`
   -> `validate: 66 entries, 57 with port scenario, 9 no_port_scenario, 0 errors, 0 warnings`.
3. Evidence run (84 base frames, 57 imgdiff subprocesses, pure-Python 960x540 matte loops, ~4 min):
   ```
   python tools/ui/p88_parity.py analyze \
     --port-frames C:/dgps4-cache/p88/port_frames_base \
     --originals-dir C:/dgps4-cache/p88/originals \
     --pairs-dir C:/dgps4-cache/p88/parity_pairs \
     --work-dir C:/dgps4-cache/p88/imgdiff_work \
     --port-exe C:/dgps4-a22/repo/build/ui_base/bin/dg_ui_real_flow_demo.exe \
     --port-label clean-base-486a7c4-standalone \
     --evidence analysis/ui/runtime/p88_parity.json
   ```
   -> exit 0; wrote 571,215 bytes; 57 pairs copied; table shows 57 compared (all `three_clear_matte`), 9 `no_port_scenario`, 0 missing frames.
4. Reproducibility check (fresh full re-analysis compared structurally with committed JSON; 261.67 s):
   ```
   python tools/ui/p88_parity.py check \
     --port-frames C:/dgps4-cache/p88/port_frames_base \
     --originals-dir C:/dgps4-cache/p88/originals \
     --work-dir C:/dgps4-cache/p88/imgdiff_work \
     --port-exe C:/dgps4-a22/repo/build/ui_base/bin/dg_ui_real_flow_demo.exe \
     --port-label clean-base-486a7c4-standalone
   ```
   -> `check: OK - p88_parity.json matches fresh analysis (66 entries)`.
5. Unit/integration tests:
   `python tests/ui/test_p88_parity.py -v`
   -> `Ran 38 tests ... OK` (includes synthetic 3-clear matte, synthetic fallback region, hash vectors, CLI `validate`/`analyze`/`check` on an 8x6 synthetic workspace, pairs-dir/work-dir repo rejection, committed mapping counts/coverage, committed evidence schema/no-host-paths/counts/pixel sums/verdict recomputation/full-frame metrics/pair names). Note: `test_real_mapping_validates_when_cache_present` skips only if the decoded p49 cache is absent; on this VM it ran and passed; it is not needed for the committed-evidence tests.
6. `python -m py_compile tools/ui/p88_parity.py` -> OK (also clean import under test runner).

## Handoff / Next steps

- **Owner agent-33 — final integrated evidence rerun:** when `agent-33/p88` host demo + 28 scenarios x (default, black, white) frames are ready (e.g. under `C:/dgps4-cache/p88/port_frames_final`), run:
  ```
  python tools/ui/p88_parity.py check ...   # must fail until evidence refreshed (proves it's new data)
  python tools/ui/p88_parity.py analyze \
    --port-frames C:/dgps4-cache/p88/port_frames_final \
    --originals-dir C:/dgps4-cache/p88/originals \
    --pairs-dir C:/dgps4-cache/p88/parity_pairs_final \
    --work-dir C:/dgps4-cache/p88/imgdiff_work_final \
    --port-exe <final dg_ui_real_flow_demo.exe path> \
    --port-label <agent-33/p88 sha + ui_parse/title fix note> \
    --evidence analysis/ui/runtime/p88_parity.json
  python tests/ui/test_p88_parity.py -v
  python tools/ui/p88_parity.py check \
    --port-frames C:/dgps4-cache/p88/port_frames_final \
    --originals-dir C:/dgps4-cache/p88/originals \
    --work-dir C:/dgps4-cache/p88/imgdiff_work_final \
    --port-exe <final dg_ui_real_flow_demo.exe path> \
    --port-label <same label>
  ```
  If final frames exist only as default clears (no `_black`/`_white`), pass `--clear-color 0x101018FF` and the harness will use the labelled alpha-less fallback; if the exe clears with a different colour or the default frames are 960x540, pass the matching `--clear-color`. Final integrated frames should change `title_default`/`title_has_save` hashes and settings content hashes; the committed evidence tests will need re-run/expected counts only if those results change, and `test_entry_math_and_verdicts` recomputes verdicts from committed opaque metrics.
- **Expected changes once integrated:** a56's `apply_runtime_content` wiring (branch `agent-56/help-p88` @ `b0acb36`) changes settings_basic `fnv1a64` to `0xEF1D4AE386A6A538` and settings_sound to `0xEE6679A636E51F60`; a56 reported `text_missing_glyphs=1` in settings_basic/settings_confirm due to native U+00D7 (`960×720`) absent from main-stack font faces (decision: keep native U+00D7 per owner; blocker needs x13 atlas corpus add `0xD7` + rebake). The harness will record that counter in `port_frames[settings_basic].stats.text_missing_glyphs`; it is not a parity pass.
- **Known residuals to close (not hidden by this slice):** all 57 full-frame comparisons fail because the standalone host has no live 3D/movie/CG background; `WB_Setting` center-panel overlay residual reported by agent-56/agent-3; title state/color `ui_parse.cpp` linear-to-sRGB fix on `agent-33/p88`; partial-layer scenarios (`bar_hud`, `search_mode`, `trick_list`, `drink_result`, `choice`, `comic`, `game_over`) need real runtime bindings/content. Re-run the harness after each fix — UI-layer verdict is the signal to track; full-frame PASS is not expected until the host composites over the real background.
- **Background jobs/cleanup:** none left running; pair PNGs and imgdiff reports are intentionally kept in `C:/dgps4-cache/p88/` (outside repo).
