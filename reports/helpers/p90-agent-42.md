# p90 — helper agent-42: remove embedded 5x7 bitmap fallback (W5-UI-5X7-FALLBACK)

## Summary

Helper slice **W5-UI-5X7-FALLBACK** (24 strict-scan blockers) on branch
`agent-42/help-p90`, based on `origin/agent-44/p20` @ `486a7c44` (not `main`).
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
