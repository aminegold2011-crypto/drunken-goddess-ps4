# p90 - helper agent-42: remove embedded 5x7 bitmap fallback (W5-UI-5X7-FALLBACK) + independent verification of final candidate

## Summary

Helper slice **W5-UI-5X7-FALLBACK** (24 strict-scan blockers) on branch
`agent-42/help-p90`, based on `origin/agent-44/p20` @ `486a7c44` (not `main`).
The slice was delivered at `084b0b10` and integrated by the owner as `43049233`.
The second half of this report (section "Final-candidate independent verification")
records the independent re-verification of owner agent-12's final candidate
`origin/agent-12/p90` @ `9837ec6a`: strict scan PASS 0/0, p77 ratchet gate PASS
(554 findings, 0 new / 0 stale), full MSVC Release build + 184/184 ctest +
114/114 `dg_ui_tests`, and a 28-scenario real-asset UI flow render sweep with
0 unresolved resources and 0 placeholder stats.
The embedded 5x7 bitmap fallback font is deleted from the UI text stack: text is
now drawn only from real TrueType/OpenType faces supplied in a `FontStack`. An
empty stack produces zero metrics and zero text quads; a codepoint missing from
every face renders that face's U+FFFD replacement glyph when present, otherwise
no quad (invalid glyph slot). `Ui2dScene` and the PS4 `dg_ps4_ui2d` driver now
require real sfnt font files and fail explicitly when none are available.

Strict scan on this branch: 24 → 1 `W5-UI-5X7-FALLBACK` blockers. The single
remaining hit is `src/ui/runtime/ui_screen_runtime.h:59` (owner agent-12's file,
already removed in agent-12's working tree) and was intentionally **not** edited
here. All other rules' counts are unchanged.

## Findings

- `src/ui/test` baseline relied on the 5x7 bitmap supplying text metrics when
  `FontStack` was empty (screen runtime, overkill-bonus widget test, r06 golden
  tests). With an empty stack `primary_metrics()` is all-zero, `TextRenderer`
  reports zero `width/height/line_height/ascent/descent`, emits zero quads,
  allocates no atlas pages/textures, and counts every codepoint in
  `missing_glyph_count`. This matches the owner's (agent-12) rewritten-test
  expectation confirmed in `#p90` at 17:01.
- Kept host `system_fonts` discovery + `FontFace`/`FontStack` for unit tests and
  host demos (agent-12 ACK). Host `dg_ui_screen_demo` now loads discovered
  system fonts (Latin + up to 2 CJK + symbols) by default or `--font
  FILE[#FACE_INDEX]` (repeatable), and fails explicitly when no real face can
  be loaded; `--font-system` remains a compatibility no-op.
- `dg_ps4_ui2d` cannot synthesize text any more: it accepts repeatable `--font
  FILE[#FACE_INDEX]`, otherwise probes readable `/app0/assets/fonts/{oswald_medium,
  noto_serif_black,Oswald-Medium,NotoSerif-Black}.ttf`, and exits 3 with an
  explicit message when none exist. Expected text quads are measured at runtime
  via `TextRenderer::measure(scene.font_stack(), ...)` (20+22 for a Latin face
  covering both lines, giving 45 draw calls / 90 triangles) and frames with
  missing/overflow glyphs are rejected. Line 2 y is placed from measured line-1
  height instead of a hard-coded 39.2 px offset.
- Regenerated the d05 sample PPM/JSON artifacts with real host fonts; the old
  artifacts contained the removed bitmap-only sample line. `tools/ci/audit_repo.py`
  now supports a separate `history_sha256` pin per allowlisted synthetic fixture
  so the current-tree hash (new d05 PPMs) and pre-p90 historical blobs are both
  verified; current tree and history allowlist checks produce zero violations.

## Changes

- Deleted `src/ui/bitmap_fallback_font.{h,cpp}` (39 + 146 lines) and
  `src/ui/tests/test_bitmap_font.cpp` (102 lines); removed entries from
  `src/ui/CMakeLists.txt` and `src/ui/tests/CMakeLists.txt`.
- `src/ui/font_stack.{h,cpp}`: dropped bitmap table usage/`kBitmapFaceIndex`;
  `resolve()` order = first real face with cmap coverage → U+FFFD (`missing=true`)
  from first face having it → invalid slot (`face_index = kInvalidFaceIndex =
  0xFFFFFFFEu`, `render_codepoint = U+FFFD`, `missing=true`); no `via_bitmap`.
  Empty `primary_metrics()` is zero; kerning only between same real face.
- `src/ui/glyph_atlas.{h,cpp}`: removed bitmap raster branch/`via_bitmap`;
  no-face/missing codepoint returns invalid slot (no upload, zero advance);
  cache hit restores original `codepoint`/`missing`.
- `src/ui/text_renderer.{h,cpp}`: removed bitmap include and
  `bitmap_fallback_count`; zero metrics/line_height 0 for empty stack.
- `src/ui/ui2d_scene.{h,cpp}`: `Ui2dSceneConfig::fonts` (`Ui2dFontFile{path,
  face_index}`), explicit init failure for empty/missing/invalid fonts,
  `font_stack()`/`font_count()` accessors, measured line 2 placement.
- `src/ui/ps4/ps4_ui2d_main.cpp`: real-font CLI/defaults, measured expected
  quads, missing/overflow rejection (host `g++ -fsyntax-only -Wall -Wextra
  -Wpedantic` clean; no PS4 build/console run performed on this Windows VM).
- `src/ui/demo/text_demo.cpp`: removed bitmap-only stack/footer/section/stats;
  `screen_demo.cpp`: real system/`--font` loading with explicit failure;
  `real_screen_demo.cpp`, `real_flow_demo.cpp`, `system_fonts.h`: comment/doc
  wording only.
- Tests updated: `test_font_stack.cpp`, `test_glyph_atlas.cpp`,
  `test_text_renderer.cpp`, `test_unicode_coverage.cpp`, `test_ui2d_scene.cpp`,
  and `test_ui_native_overkill_bonus.cpp` (loads a real primary face when
  available, otherwise asserts zero text height).
- Audit: `tools/ui/agent40_asset_audit.py` legacy module list (deleted bitmap
  files removed) and regenerated `analysis/ui/runtime/agent40_asset_audit.json`
  static section (`static_fingerprint=5d5fb56b1ba08fb0497ce45e504c6d9e4939b349a98595737634d93b5479eebd`,
  6 legacy modules present, forbidden hits `{}`).
- Docs updated: `docs/architecture/ui_text.md`, `docs/architecture/ui_runtime.md`
  (empty-stack semantics + host demo fonts; r06 golden section owned by a12),
  `docs/architecture/runtime_app.md`, `docs/ps4/shaders.md`,
  `docs/ps4/gnm_2d_renderer.md`, `src/render/ps4/README.md`, `docs/ui/fonts.md`,
  `scripts/build_ui_host.ps1`, `scripts/build_ui_host.sh`.
- Artifacts regenerated (real host fonts, no bitmap line):
  `docs/artifacts/d05_sample_text.ppm` 1,555,215 B sha256
  `b2f37d8f4989f2f7caa773cbeee5bffb536b60152d388b900bff8849bc4f1aad`;
  `docs/artifacts/d05_sample_text_d04.ppm` 1,555,215 B sha256
  `17cf16205ea2728319b5d4c909ad06a2aaee579e2f363fd61ee2382e83ec6534`;
  `docs/artifacts/d05_unicode_coverage.json` 1,460 B sha256
  `8943213cb2e4ef0a9c91aa7371458e3f82930fdafe5a97f3112026e8c3820eed`.
- `tools/ci/audit_repo.py` + `tools/ci/test_audit_repo.py`: `history_sha256`
  support, d05 pins updated (new current hashes, pre-p90 history hashes).

## Verification

All commands run from `C:\dgps4-a42\repo` unless noted.

1. **Host build** (MinGW g++ 14.2, CMake + Ninja):
   `cmake -S src/ui -B build/ui-host -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DCMAKE_MAKE_PROGRAM=C:/ProgramData/Chocolatey/bin/ninja.exe`
   then `cmake --build build/ui-host -j 8` → `ninja: no work to do` after
   incremental rebuild; all targets link (dg_ui, dg_ui_tests, demos).
2. **Slice unit tests** (`dg_ui_tests.exe --filter ...`): `text:` 11/11,
   `font_stack` 3/3, `font_face` 3/3, `glyph_atlas` 5/5, `ui2d scene` 2/2,
   `unicode` 1/1, `utf8` 3/3 — all passed, 0 failed.
3. **Full host `dg_ui_tests.exe --out-dir build/ui-host/test_output`**:
   `passed=107 failed=6 skipped=0 total=113`. The 6 failures are only in
   agent-12-owned files that are not rewritten on this base:
   `r06_extracted_wb_title_renders_deterministic_golden`
   (`test_ui_extracted_screen.cpp:303`) and 5 `r06_*` tests in
   `test_ui_runtime.cpp` (lines 202, 655, 751, 813, 941) — they assert text
   metrics produced by the removed 5x7 fallback. Agent-12 reported at 17:01
   these files plus the synthetic r06 golden are rewritten/deleted in their
   tree; this helper did not touch them per instruction. The one other test
   affected by zero metrics, `p18_native_overkill_bonus_runtime_load_and_layout`,
   was fixed in my slice and passes.
4. **Demos** (`dg_ui_text_demo.exe`, host `C:\Windows\Fonts` stack arial +
   YuGothM + msgothic + msyh + simsun + malgun + seguisym):
   - software: `lines=15 glyphs=546 quads=461 missing=0 overflow=0
     texture_uploads=13 atlas_pages=1 atlas_bytes=262144 draw_calls=461
     framebuffer_fnv1a64=f741bc393c53383d`.
   - d04: `lines=15 glyphs=563 quads=478 missing=0 overflow=0
     texture_uploads=13 atlas_pages=1 atlas_bytes=262144 draw_calls=481
     d04_draw_calls=481 d04_texture_creates=1 d04_texture_destroys=1
     d04_live_textures=0 d04_rejected_commands=0
     framebuffer_fnv1a64=dae405ae9d70cc90`.
   - `dg_ui_screen_demo.exe --out build/ui-host/artifact_new/screen_demo.ppm`
     (re-run after final rebuild): loaded arial/YuGothM/msgothic/seguisym;
     `screen=WB_Title nodes=73 ... text_blocks=12 text_quads=119 ... draw_calls=136`,
     `fnv1a64=0x1CE8D92BE6CEC16D`, exit 0.
   - Regenerated demo PPM hashes match the committed `docs/artifacts/` copies
     (verified with `Get-FileHash -Algorithm SHA256` after final rebuild).
5. **Python suites**:
   - `python -m unittest tests.ui.test_agent40_asset_audit` → `Ran 13 tests ... OK`.
   - `python -m unittest discover -s tests/ui -p "test_*.py"` →
     `Ran 177 tests ... FAILED (failures=4, skipped=5)`; all 4 failures are
     pre-existing environment failures in `tests/ui/test_validate_ui_recovery.py`
     (`stdlib structural fallback (jsonschema not installed)`), unrelated to UI
     text; 168 passed including the fixed agent40 audit tests.
   - `python -m unittest tools.ci.test_audit_repo` → `Ran 19 tests ... FAILED
     (failures=1)`: only `test_cli_working_tree_clean` (asserts a clean audit on
     this base tree), which reports pre-existing unrelated base violations:
     32 tracked PNGs under `analysis/rev/captures/shots/` (32 current + 32
     history forbidden-artifact), 18 `board/tasks.json` taming-entry schema
     findings, 4 iOS-reference text hits (`board/tasks.json`,
     `docs/taming/RDP_RECOMPILE.md`, `reports/tasks/p06.md`). None are in files
     changed by this slice.
   - `python tools/ci/audit_repo.py --root . --json`: zero `allowlist` /
     `history-allowlist` violations after the `history_sha256` change (the only
     violations are the pre-existing base items listed above).
6. **Strict no-placeholder scan**:
   `python C:\dgps4-a42\check_wave5_no_placeholders.py --root . --strict --json`
   - baseline (base `486a7c44`, `before_strict_p20.json`): `blockers=45,
     warnings=36, findings=81, files_scanned=271`, with `W5-UI-5X7-FALLBACK=24`.
   - after this slice (`after_strict_a42.json`): exit 1, `blockers=22,
     warnings=36, findings=58, files_scanned=267`; all rule counts unchanged
     except `W5-UI-5X7-FALLBACK: 24 → 1`. Sole remaining hit:
     `src/ui/runtime/ui_screen_runtime.h:59` ("TextRenderer use its deterministic
     embedded 5x7 bitmap fallback."), owned by agent-12 and already removed in
     their tree. No checker/pattern edits.

## Handoff / Next steps

- **agent-12**: integrate `agent-42/help-p90` onto base `486a7c44` (or merge
  with your rewritten UI tests). Delete/replace `ui_screen_runtime.h:59` from
  your tree (already done on your side); after that `W5-UI-5X7-FALLBACK` = 0.
  Note the 6 `r06_*` failures above are expected on the unmodified base tests
  only and should disappear with your rewritten `test_ui_runtime.cpp` /
  `test_ui_extracted_screen.cpp` and removed synthetic r06 golden.
- **PS4 runtime consumers**: `Ui2dSceneConfig::fonts` is now mandatory;
  `dg_ps4_ui2d` needs `--font FILE[#FACE_INDEX]` or converted real font faces
  staged at `/app0/assets/fonts/{oswald_medium,noto_serif_black,Oswald-Medium,
  NotoSerif-Black}.ttf`. No console build/hardware run was done here (host
  Windows only); PS4 CI should compile `src/ui/ps4/ps4_ui2d_main.cpp` with the
  OpenOrbis toolchain and stage the real fonts.
- If another helper/owner needs the d05 artifacts changed again, update both the
  current `sha256` and `history_sha256` for those two entries in
  `tools/ci/audit_repo.py` (pre-p90 blobs remain pinned for the history scan).
- Remaining repo-wide strict blockers (22) are outside this slice: 17
  `W5-UI-PLACEHOLDER-BLOCKS`, 2 `W5-PS4-BLACKFRAME-SHELL`, 1 `W5-PS4-GNM-WIRED`,
  1 `W5-VIDEO-FFMPEG-DEFAULT-OFF`, 1 residual `W5-UI-5X7-FALLBACK`
  (`ui_screen_runtime.h:59`).

## Final-candidate independent verification (owner agent-12 `9837ec6a`)

Re-verification done by helper agent-42 in a clean detached worktree
`C:\dgps4-a42\wt-p90-owner` at `origin/agent-12/p90` = `9837ec6a` ("p90 owner:
commit strict before/after evidence, refresh p77 ratchet baseline to final tree
(716->554, gate PASS 0 new/0 stale), add a29 helper report"). Local helper
branch `agent-42/help-p90` remains based on `084b0b10` (already merged into
owner history as `43049233`); this addendum only changes this report.

### Gate results

- **Strict no-placeholder gate** (`python tools\ci\check_wave5_no_placeholders.py --root . --strict`):
  exit 0, `status=PASS blockers=0 warnings=0 findings=0 rules_triggered=0/10 files_scanned=273 strict=True`.
  All 10 rules OK (5 blockers, 5 warnings). Before p90 the same scan reported
  81 findings (45 blockers / 36 warnings, p85 baseline `df88f5dd`) and 85
  findings (44 blockers / 41 warnings, p95 candidate `44401792`). Both before
  snapshots and the final `strict_after.txt/json` are committed under
  `analysis/ps4/p90/`.
- **p77 placeholder ratchet** (`python tools\qa\placeholder_scan.py --root . --gate --summary-only`):
  exit 0, `placeholder gate: PASS`; baseline `analysis/placeholder_scan.json`
  (sha256 `1be35d7ba1379aa2...`, 554 findings across 627 files, baseline
  refreshed from 716 on main to 554 on the final p90 tree); current 554
  findings, `new: 0`, `stale: 0`, config sha256 matched
  (`117014065a6779ae...`), 136 suppressed benign.

### Build and test suites

- Full MSVC 2022 (vcvars64) CMake + Ninja Release configure/build with
  `-DDG_BUILD_TESTS=ON` in `wt-p90-owner/build/host`: `BUILD_EXIT=0`, 184 test
  targets registered.
- `dg_ui_tests.exe`: `passed=114 failed=0 skipped=0 total=114`.
- `ctest --output-on-failure -j 8`: `100% tests passed, 0 tests failed out of
  184` (39.21 s). Relevant UI/gameplay cases: #24 `dg_ui_tests` Passed (33.19 s),
  #26/#29 `dg_ui_sample_ppm_check` / `dg_ui_sample_d04_ppm_check` Passed,
  #27 `dg_ui_title_golden_ppm_check` Passed, #137 `gameplay.scoring_ui` Passed
  (3.29 s), #138/#139 scoring_ui crosschecks Passed, #167
  `dg_settings_ui_tests` Passed (5.89 s), #177 `dg_runtime_app_tests` Passed
  (14.67 s).
- Cross-check that the owner scoring_ui rewrite (`1c4aa91d`) is required and
  real: on the pre-owner integration merge (`32f99d0d` = a29+a37+a55 without
  `1c4aa91d`) the old 5x7-hash expectations failed
  `gameplay.scoring_ui` (`4/11 tests passed, 34 failed checks`); with the owner
  real-sfnt rewrite the same test passes on `9837ec6a`.

### Code audit of cleanup claims

- `git grep -n -i -E 'bitmap_fallback|via_bitmap|bitmap fallback|5x7' -- src/ui src/ps4_app src/main.cpp`
  finds no code path, only negative comments/test notes (`font_stack.h:46`,
  `ui_screen_runtime.h:60`, `test_ui_native_overkill_bonus.cpp:291`,
  `src/ui/tests/CMakeLists.txt:91`). `src/ui/bitmap_fallback_font.{h,cpp}` and
  `test_bitmap_font.cpp` are absent from the tree. `dg_ui_title_golden_ppm_check`
  now checks dimensions/determinism only; the historical 5x7-font PPM is pinned
  in the audit-repo allowlist, not rendered or compared.
- `placeholder_quads`, `placeholder_color`, `placeholder_min/max`, `was_placeholder`
  and `bitmap_font::` have zero hits under `src/`.
- `src/ui/runtime/ui_screen_renderer.{h,cpp}` takes a `BrushTextureSource`:
  resource brushes resolve through decoded textures (counted in
  `texture_quads` / `texture_lookups`), tint-only brushes emit explicit solid
  tint quads, missing textures increment `RenderStats::unresolved_brushes` and
  are left undrawn. No color is derived from a resource name. `src/ui/real/real_screen_renderer.cpp`
  follows the same rule and reports `unresolved_brushes` / resource lists.
- `src/ps4_app/ps4_runtime_ports.cpp` contains the owner fail-fast PS4 renderer
  selection (rejects Software/Null preference, selects Ps4Gcm/GNM only with
  `DG_PS4_GNM=1`), real frame stepping (`beginFrame`/`stepFrame`, `frame_step`
  config) and GNM draw paths. Host verification only; PS4 console build/run
  remains console-PENDING.

### Real-asset UI render sweep (28 scenarios)

Ran `build\host\bin\dg_ui_real_flow_demo.exe --scenario <id> --repo . --width 960 --height 540 --out <ppm> --json <json>`
for all 28 scenarios from `--list-scenarios` (boot, language_select,
title_default, title_has_save, title_exit_confirm, title_delete_confirm,
credits, difficulty_select, settings_basic, settings_sound, settings_language,
settings_confirm, main_hud, bar_hud, game_menu, game_menu_title_confirm,
game_menu_quit, trick_list, game_over, choice, choice_simple, ending,
ending_kari, tips, comic, search_mode, search_level_round_banner,
drink_result):

- 28/28 exit code 0; all `unresolved_resources` lists empty (0 unresolved) and
  `unresolved` stat 0 in every frame; `upload_failures=0`,
  `glyph_page_failures=0`, `text_missing_glyphs=0`,
  `text_replacement_glyphs=0`, `text_missing_boxes=0`,
  `library.lookup_misses=0`, `library.read_failures=0`,
  `library.decode_failures=0`, `fonts.page_failures=0`.
- Aggregate quad counts across the 28 frames: 4,230 glyph quads, 426 texture
  quads, 7 sprite quads, 10 video brushes, 61 explicit solid tint/fill quads;
  the stats JSON no longer has a `placeholders` field (removed path).
- `title_default` detail: 1 font atlas page loaded (1,048,576 bytes), 6 real
  dgpack texture uploads (4,425,296 bytes), 12 texture quads, 119 glyph quads,
  0 solid quads, 0 unresolved; `texture_paths_used` = `base_button_hovered`,
  `base_button_normal`, `fam_serif_wait_icon`, `title03_button_normal`,
  `bacchus_logo_mihon_en`, `t_maingame_runskillframe`; video brush
  `M_EventScript`.
- `dg_ui_screen_demo.exe --screen WB_Title --out ...` exits 0 and loads real
  host faces (`arial.ttf`, `YuGothM.ttc`, `msgothic.ttc`, `seguisym.ttf`):
  `visited=54 text_blocks=12 text_quads=119 solid_quads=4 unresolved_brushes=13`.
  The 13 unresolved resource brushes are truthfully counted and not drawn (this
  legacy host demo has no pack `BrushTextureSource` wired); the real flow
  renderer above resolves the same content to 12 texture quads with 0 unresolved.
- Comparison against the p88 reference frame set
  (`C:\dgps4-cache\p88\port_frames_final`): `title_default` stat counts match
  exactly (visited 54, 12 texture quads, 119 glyph quads, 0 solid, 0 unresolved,
  12 text blocks, 6 texture paths, same upload/library/font counts), but
  `fnv1a64` differs (`0xC3521084E0878B53` p88 vs `0xCBEC7AA0624A2798` p90).
  Reason: branch `origin/agent-33/p88` has 10 unique commits from merge-base
  `486a7c44` (including `8d3e39a0` sRGB/AARRGGBB color decoding and
  disabled-button brush/foreground rendering) that are not merged into the p90
  candidate. This is not a p90 placeholder blocker, but the integrator should
  land p88 separately so its real color/disabled-state fixes are not lost.

### Addendum handoff

- p90 owner candidate `9837ec6a` is verified from helper side: strict gate 0/0,
  p77 ratchet PASS, full build/ctest/UI suite green, 28-scenario real-asset
  render sweep clean. Ready for owner delivery/merge to main.
- Integrator follow-up: merge/reconcile `origin/agent-33/p88` (unique real
  color/disabled-state changes) on top of the merged p90 tree; re-run
  `tools\ci\check_wave5_no_placeholders.py --strict` after any merge.
- PS4 console evidence (OpenOrbis build, GNM frames on hardware) was not
  produced on this Windows host; remains console-PENDING for the PS4 CI/hardware
  stage.
