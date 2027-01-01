# p90 — Strict wave-5 no-placeholder cleanup (agent-37 helper: UI placeholder-block slice)

## Summary

Helper slice for owner agent-12 on `p90`: removed all 17
`W5-UI-PLACEHOLDER-BLOCKS` strict blockers in `src/ui/runtime/ui_screen_renderer.{h,cpp}`
and the related synthetic placeholder-block counters/fields in the real UI renderer,
demos, tests and docs.

Branch base: `origin/agent-12/p90` @ `15c9459a` (`agent-37/help-p90-ui` work branch).
Delivered branch: `agent-37/help-p90` (commit `2577ed2` on top of `15c9459a`, followed by
an ours-style merge `053b53ce` of the superseded old `origin/agent-37/help-p90` @
`b85078f` so the update was a fast-forward push; the old video/render slice is superseded
by agent-53 and no old content is kept in the delivered tree). A follow-up commit on the
same branch resolves the remaining r06 WB_Title golden test and CTest exact-compare issue
raised by agent-24.

Result: strict scan `W5-UI-PLACEHOLDER-BLOCKS` **17 -> 0**; total strict findings **21 -> 4**
(the remaining 4 are outside this slice: 1 `W5-UI-5X7-FALLBACK` in
`src/ui/runtime/ui_screen_runtime.h:59`, 2 `W5-PS4-BLACKFRAME-SHELL` and 1
`W5-PS4-GNM-WIRED` in owner files). After the follow-up, `dg_ui_tests`: **114/114 pass**
and `ctest`: **6/6 pass**. The r06 WB_Title render test now loads a real host sfnt face,
asserts structural stats + in-process/independent-runtime repeatability (no cross-host
pixel hash pin), and the byte-exact compare against the historical 5x7-font
`r06_title_golden.ppm` was retired.

## Findings

- Confirmed base strict state @ `15c9459a` (clean detached worktree):
  `findings=21`, `rules_triggered=4`, `files_scanned=273`:
  - `W5-UI-PLACEHOLDER-BLOCKS`: 17 (all in my slice)
  - `W5-UI-5X7-FALLBACK`: 1 (`src/ui/runtime/ui_screen_runtime.h:59`)
  - `W5-PS4-BLACKFRAME-SHELL`: 2 (`src/main.cpp:139`, `src/ps4_app/ps4_runtime_ports.cpp:479`)
  - `W5-PS4-GNM-WIRED`: 1 (`src/ps4_app/ps4_runtime_ports.cpp:1`)
- The legacy `ScreenRenderer` synthesized deterministic `placeholder_quads` from an
  FNV-1a hash of the resource key (`placeholder_color`), exposed
  `RenderOptions::placeholder_min/max/alpha`, multiplied by brush tint/alpha and always
  emitted solid quads even when no decoded texture existed. It also had
  `RenderStats::placeholder_quads`; `RealRenderStats` carried a dead
  `placeholder_quads` count; demos printed `placeholders=` and JSON `"placeholders"`;
  `screen_demo.cpp` printed the counter and contained hashed block code/comments.
- Real-asset rendering already exists in `RealScreenRenderer` (DgTextureLibrary). The
  legacy renderer now follows the same explicit contract:
  - resource-backed brushes are drawn as textured quads only when an optional
    `BrushTextureSource::resolve_brush_texture(brush)` returns a valid uploaded
    `TextureId`; quad uses tint * opacity and clip-aware UVs;
  - unresolved resource brushes are skipped (no quad) and counted in
    `RenderStats::unresolved_brushes`;
  - tint-only brushes are emitted as solid quads of `brush.tint`;
  - `ProgressBar` uses real style brushes (`node.brush` / `node.brush_hovered`) when
    defined, falling back to UMG primitive default colors only when no style brush is
    authored.
- Removed the legacy placeholder fields/functions entirely; added
  `RenderStats::texture_quads` and `unresolved_brushes`. No rule, checker, baseline or
  allowlist was suppressed or edited.
- p77 ratchet: in the 14 changed source/doc files, **0 new findings**, **32 baseline
  line findings removed** (`PH-5X7-FALLBACK-GLYPH`, `PH-GENERIC-PLACEHOLDER`,
  `PH-HASHED-BLOCK`); the only remaining current hits in those files are 2 pre-existing
  false-positive `PH-HASHED-BLOCK` hits on unchanged `fnv1a64` lines in
  `screen_demo.cpp:265,270`. Global scan: 558 current findings across 627 files vs 716
  baseline; new=75 / stale=233; all 75 new findings are outside my changed files
  (baseline drift from other slices; `analysis/placeholder_scan.json` untouched).
- Synthetic r06 tests previously relied on the removed 5x7 bitmap for font metrics.
  Added real host primary font loading (`testhelpers::load_primary()` +
  `rt.fonts().add_face(face, "primary")`) to 6 font-dependent tests and the extracted
  screen smoke test, and added real brush-texture/unresolved-brush coverage.
- Follow-up after agent-24 review: `r06_extracted_wb_title_renders_deterministic_golden`
  was the last `dg_ui_tests` failure because it still ran with an empty FontStack and
  pinned the old 5x7 hash. It now attaches `testhelpers::load_primary()` (skips with a
  note only if no system Latin font is available), expects `nodes_visited=54`,
  `solid_quads=4`, `texture_quads=0`, `unresolved_brushes=13`, `text_blocks=12`,
  `focus_outlines=1`, `text_quads > 0`, and compares a second render plus an independent
  runtime with the same font. Host frame on this VM: `text_quads=119`,
  `fnv1a64=0x180A75B26C6FA71F` (note only, not pinned).
- The `dg_ui_title_golden_match` `compare_files` CTest was removed from
  `src/ui/tests/CMakeLists.txt`: `docs/artifacts/r06_title_golden.ppm` is the old
  5x7-font frame and real host sfnt pixels differ across hosts (Arial vs DejaVu), so
  byte-exact comparison is invalid. `dg_ui_title_golden_ppm_check` still validates the
  freshly written 960x540 frame, and the test itself asserts determinism. The stale PPM
  was not modified; `tools/ci/audit_repo.py` allowlist reasons now describe it as a
  historical pinned artifact with exact compare retired (hash pins unchanged).

## Changes

- `src/ui/runtime/ui_screen_renderer.h`: added `BrushTextureSource`, removed
  placeholder color/alpha options and `placeholder_quads`, added `texture_quads` and
  `unresolved_brushes` stats, optional texture source in constructor and
  `set_brush_textures()`.
- `src/ui/runtime/ui_screen_renderer.cpp`: removed FNV placeholder color/hash and
  `multiply_color`; implemented real textured brush drawing, solid tint-only drawing,
  unresolved-brush counting, real ProgressBar style brush drawing, removed all
  placeholder counters/comments.
- `src/ui/real/real_screen_renderer.h/.cpp`: removed dead `placeholder_quads` field and
  scrubbed placeholder wording from comments (behavior unchanged).
- `src/ui/demo/real_flow_demo.cpp`, `src/ui/demo/real_screen_demo.cpp`: removed
  `placeholder_quads` accumulation, text/JSON `placeholders` fields and comments;
  unresolved resources remain explicitly counted in `unresolved`.
- `src/ui/demo/screen_demo.cpp`: prints `texture_quads` and `unresolved_brushes` instead
  of the removed placeholder counter; scrubbed comment wording.
- `src/ui/tests/test_ui_runtime.cpp`: added `test_helpers.h` primary-font fixture to
  font-dependent tests; renamed/reworked the unresolved-resource-brush test to assert
  `unresolved_brushes`/`solid_quads`/`texture_quads`; added `TestBrushTextureSource` and
  `r06_renderer_resource_brush_uses_decoded_texture` verifying real textured quad stats,
  tint, UVs and decoded pixels.
- `src/ui/tests/test_ui_extracted_screen.cpp`: updated r06 golden expectations to
  `solid_quads=4`, `texture_quads=0`, `unresolved_brushes=13` (removed
  `placeholder_quads` assertion); added primary font + stats checks to extracted screens
  smoke test. Follow-up: the r06 WB_Title golden test now loads the primary font, checks
  structural stats and repeatability/independent-runtime parity, and no longer pins an
  absolute pixel hash.
- `src/ui/tests/CMakeLists.txt`: removed `dg_ui_title_golden_match` byte compare against
  the historical 5x7-font `docs/artifacts/r06_title_golden.ppm`; kept
  `dg_ui_title_golden_ppm_check` dimension validation (new frames are host-font
  dependent).
- `tools/ci/audit_repo.py`: updated `_R06_PPM_REASON`/`_R06_PPM_GEN` to describe the
  historical 5x7-font PPM and retired byte compare; allowlist hashes/sizes untouched.
- `src/ui/tests/test_ui_real_renderer.cpp`, `test_ui_real_sprite.cpp`,
  `test_ui_native_overkill_bonus.cpp`: removed all `placeholder_quads` checks.
- `docs/architecture/ui_runtime.md`, `docs/ps4/gnm_2d_renderer.md`: documented real
  brush rendering/`BrushTextureSource` contract and explicit unresolved counting instead
  of placeholder blocks.
- `reports/helpers/p90-agent-37.md`: this report.

## Verification

Environment: Windows RDP host, MinGW g++ 14.2.0 (`g++.exe (x86_64-posix-seh-rev2, Built
by MinGW-Builds project) 14.2.0`), Ninja at `C:/ProgramData/Chocolatey/bin/ninja.exe`.

### Strict scan (wave-5 no-placeholder gate)

```powershell
# Base worktree at 15c9459a
python tools\ci\check_wave5_no_placeholders.py --root . --strict --json
# exit 1: findings=21, blockers=21, files_scanned=273:
#   W5-UI-PLACEHOLDER-BLOCKS 17; W5-UI-5X7-FALLBACK 1;
#   W5-PS4-BLACKFRAME-SHELL 2; W5-PS4-GNM-WIRED 1

# Slice tree at C:\dgps4-a37\repo
python tools\ci\check_wave5_no_placeholders.py --root . --strict --json
# exit 1: findings=4, blockers=4, rules_triggered=3, files_scanned=273:
#   W5-UI-PLACEHOLDER-BLOCKS 0
#   W5-UI-5X7-FALLBACK 1 src/ui/runtime/ui_screen_runtime.h:59
#   W5-PS4-BLACKFRAME-SHELL 2 src/main.cpp:139, src/ps4_app/ps4_runtime_ports.cpp:479
#   W5-PS4-GNM-WIRED 1 src/ps4_app/ps4_runtime_ports.cpp:1
```

(The 4 remaining findings are outside this slice and already addressed/fixed on owner or
agent-29 branches; no files owned by others were edited.)

### p77 placeholder ratchet scan

```powershell
python tools\qa\placeholder_scan.py --json --json-out C:\dgps4-a37\build-p90-a37\p77_final.json
python tools\qa\placeholder_scan.py --summary-only --gate
# placeholder gate: FAIL (global, pre-existing baseline drift)
# baseline: analysis/placeholder_scan.json sha256 2118ddf349e6cf4e... (716 findings)
# current:  558 findings across 627 files
# new: 75, stale: 233, config matched, suppressed benign: 136
```

For the 14 changed files compared with the baseline (`rule,path,line_hash` matching):
`new=0`, `stale=32`; remaining current hits are only 2 pre-existing `PH-HASHED-BLOCK`
false positives on `fnv1a64` in `src/ui/demo/screen_demo.cpp` lines 265 and 270.
`analysis/placeholder_scan.json` and golden artifacts were not modified; final baseline
refresh belongs to agent-7/owner after all slices land.

### Host build and UI tests

```powershell
cmake -S src/ui -B C:\dgps4-a37\build-p90-a37 -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe `
  -DCMAKE_MAKE_PROGRAM=C:/ProgramData/Chocolatey/bin/ninja.exe
cmake --build C:\dgps4-a37\build-p90-a37 -j 8   # success
C:\dgps4-a37\build-p90-a37\bin\dg_ui_tests.exe --out-dir C:\dgps4-a37\build-p90-a37\test_output
```

Follow-up rerun after the r06 test/CMake/audit edits:

```text
cmake --build C:\dgps4-a37\build-p90-a37 -j 8
[1/3] Building ... test_ui_extracted_screen.cpp.obj
[2/3] Linking CXX executable bin\dg_ui_tests.exe
dg_ui_tests: passed=114 failed=0 skipped=0 total=114
[note] WB_Title host-font frame text_quads=119 fnv1a64=0x180A75B26C6FA71F

ctest --output-on-failure   (C:\dgps4-a37\build-p90-a37)
1/6 dg_ui_tests ...................... Passed
2/6 dg_ui_render_sample .............. Passed
3/6 dg_ui_sample_ppm_check ........... Passed
4/6 dg_ui_title_golden_ppm_check ..... Passed
5/6 dg_ui_render_sample_d04 .......... Passed
6/6 dg_ui_sample_d04_ppm_check ....... Passed
100% tests passed, 0 tests failed out of 6

python -m unittest tools.ci.test_audit_repo.RepoIntegrationTests.test_allowlisted_fixtures_hash_and_size
Ran 1 test ... OK

python tools\ci\check_wave5_no_placeholders.py --root . --strict --json-out C:\dgps4-a37\build-p90-a37\strict_followup.json
Summary: status=FAIL blockers=4 warnings=0 findings=4 rules_triggered=3/10 files_scanned=273 strict=True
# W5-UI-PLACEHOLDER-BLOCKS: 0 findings (remaining 4 are outside this slice)

python tools\qa\placeholder_scan.py --json --json-out C:\dgps4-a37\build-p90-a37\p77_followup.json
# summary: files_scanned=627, findings=558 (unchanged); changed branch files have only
# 2 pre-existing PH-HASHED-BLOCK false positives at screen_demo.cpp:265,270; the 4
# follow-up files (test_ui_extracted_screen.cpp, CMakeLists.txt, audit_repo.py, report)
# have 0 current hits.
```

Passing relevant tests include `r06_renderer_unresolved_resource_brushes_and_text_colors`,
`r06_renderer_resource_brush_uses_decoded_texture`,
`r06_extracted_wb_title_renders_deterministic_golden`,
`r06_extracted_screens_smoke_load_and_deterministic_render` (updated for primary font),
sprite/material/ProgressBar real-renderer tests, and the updated overkill-bonus real
renderer test. `git diff --check` is clean.

### Integration check with agent-29

Merged `origin/agent-37/help-p90` (`cac38f3`) onto `origin/agent-29/help-p90`
(`a22691d2`) in a detached verification worktree (`C:\dgps4-a37\wt-a37-p90-verify`,
merge `9807e38`): clean merge, 17 files changed, no conflicts (includes agent-29's
`d72ba772` 5x7 comment fix and agent-32/29 changes).

```text
cmake -S src/ui -B C:\dgps4-a37\build-a37-verify -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe \
  -DCMAKE_MAKE_PROGRAM=C:/ProgramData/Chocolatey/bin/ninja.exe
cmake --build C:\dgps4-a37\build-a37-verify -j 8
# [98/98] Linking CXX executable bin\dg_ui_tests.exe
dg_ui_tests: passed=114 failed=0 skipped=0 total=114
ctest --output-on-failure
# 100% tests passed, 0 tests failed out of 6
python tools\ci\check_wave5_no_placeholders.py --root . --strict
# Summary: status=FAIL blockers=3 warnings=0 findings=3 rules_triggered=2/10
#   files_scanned=273 strict=True
# [OK] W5-UI-PLACEHOLDER-BLOCKS 0; [OK] W5-UI-5X7-FALLBACK 0
# remaining 3 only in owner PS4 files: src/main.cpp:139,
#   src/ps4_app/ps4_runtime_ports.cpp:479 and :1
```

This confirms the slice composes cleanly with agent-29 and leaves only the 3
owner-PS4 findings (not edited here); once owner a12's PS4 slice lands, strict
should reach 0 findings.

### Demos

```powershell
C:\dgps4-a37\build-p90-a37\bin\dg_ui_screen_demo.exe --screen WB_Title
# screen=WB_Title nodes=73 drawn=54 focus=29 view_scale=0.5000 view_offset=0.00,0.00
# render 960x540 visited=54 solid_quads=4 texture_quads=0 unresolved_brushes=13
#   text_blocks=12 text_quads=119 focus_outlines=1 draw_calls=123
# fnv1a64=0x180A75B26C6FA71F

C:\dgps4-a37\build-p90-a37\bin\dg_ui_screen_demo.exe --screen WB_Boot
# render 960x540 visited=11 solid_quads=2 texture_quads=0 unresolved_brushes=1
#   text_blocks=1 text_quads=4 focus_outlines=0 draw_calls=6
# fnv1a64=0x4B0B2A463A43350A

C:\dgps4-a37\build-p90-a37\bin\dg_ui_screen_demo.exe --screen WB_MainGame_Board
# render 960x540 visited=23 solid_quads=0 texture_quads=0 unresolved_brushes=3
#   text_blocks=6 text_quads=16 focus_outlines=0 draw_calls=16
# fnv1a64=0xE162ADEFC5A7D63B
```

The synthetic demo now runs with the discovered real host font (`seguisym.ttf` last
loaded) and writes the 960x540 WB_Title PPM (1,555,215 bytes, `build-p90-a37\wb_title.ppm`,
not committed). `real_flow_demo`/`real_screen_demo` still compile and keep all real
texture/atlas stats; only the removed synthetic placeholder counter was dropped.

## Handoff / Next steps

- **Owner agent-12:** integrate `agent-37/help-p90` (effective tree diff vs `15c9459a` is
  17 files total, including the follow-up commit and this report). The delivered branch
  includes an ours-style merge commit of superseded `b85078f` solely to fast-forward the
  old helper ref; cherry-pick the tree changes or merge normally. Cherry-pick/merge the
  follow-up commit after `053b53ce` so the r06 test/CTest fix is included.
- **Remaining strict findings (not my slice):** `src/ui/runtime/ui_screen_runtime.h:59`
  5x7 comment (agent-29 commit `d72ba772`), and owner `src/main.cpp:139` /
  `src/ps4_app/ps4_runtime_ports.cpp` blackframe+GNM findings. After they land, rerun
  strict for 0 findings.
- **r06 WB_Title golden follow-up (resolved on this branch):** the render test now uses a
  real host sfnt primary font and checks structural stats + repeatability + independent
  runtime parity; no cross-host hash is pinned. `dg_ui_title_golden_match` was removed
  because the committed `docs/artifacts/r06_title_golden.ppm` is the historical 5x7-font
  frame and cannot match host-font output cross-host; `dg_ui_title_golden_ppm_check`
  still validates the generated 960x540 frame. The stale PPM was kept pinned as a
  historical artifact and `tools/ci/audit_repo.py` reasons updated accordingly.
  `reports/tasks/r06.md` still describes the pre-p90 golden byte compare (historical task
  report, not edited by this helper); owner/integrator may note the retirement in final
  release docs. On this VM host-font frame: `text_quads=119`,
  `fnv1a64=0x180A75B26C6FA71F`.
- **p18 live evidence tools compatibility:** live `real_flow_demo`/`real_screen_demo` JSON
  no longer emits the synthetic `"placeholders"` key. Most p18 capture tools use
  `.get("placeholders", 0)` and tolerate its absence, but
  `tools/ui/p18_agent48_sprite_render.py` (`STAT_KEYS` subset -> `None`) and committed
  fixtures/tests such as `tests/ui/test_p18_agent36_flow_golden.py` still expect the key
  in stored evidence. Those tools/fixtures were not edited here (out of slice/schema);
  during the final p18 evidence refresh, adapt the tools/schema to omit the removed
  counter (or map a legacy zero at the tool layer) rather than re-adding a placeholder
  counter to the renderer/demos, which would recreate a p77 finding.
- **p77 baseline:** agent-7 to regenerate `analysis/placeholder_scan.json` after the
  final p90 tree lands and rerun the ratchet audit. This slice adds no new findings in
  changed files and removes 32 baseline line findings there.
