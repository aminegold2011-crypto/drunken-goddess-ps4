# p88-agent-42 — Independent host UI parity verification and placeholder/5x7 audit

## Summary

Helper slice for p88 owner agent-33 (`origin/agent-33/p88` @ `b9c4a242`):
independent rebuild + 84-frame re-render, independent original-vs-port parity
reproduction, and a real placeholder/5x7-fallback audit of the host UI path.

- Rebuilt `b9c4a242` on a clean a42 VM with MSVC 19.44.35230.0 + CMake 3.31.6 +
  Ninja 1.13.2 (Release, `DG_BUILD_TESTS=ON`). `dg_ui_tests` 124/124,
  targeted CTest 3/3, parity/harness offline suites 38+37 OK.
- Rendered all 28 scenarios x 3 clears (84 frames) with the local build on the
  real converted bundle + real baked atlas: **84/84 PNG sha256, 84/84 sidecar
  FNV-1a64, 84/84 stats and 84/84 sidecars (after stripping the host-specific
  absolute `bindings` path) are identical to owner a33's
  `C:/dgps4-cache/p88/port_frames_final`**.
- `python tools/ui/p88_parity.py check` against committed
  `analysis/ui/runtime/p88_parity.json` with owner exe + frames:
  `check: OK - p88_parity.json matches fresh analysis (66 entries)`. The local
  build's independent analyze reproduces the exact same summary: 66 entries,
  57 compared, **4 `UI_NEAR_MATCH` / 53 `UI_RESIDUAL`**, **0/57 full-frame
  PASS**, 57/57 `three_clear_matte`, 66/66 manifest SHA, 19/19 sidecar FNV.
- **Placeholder/5x7 verdict:** the real host UI path is placeholder-free. New
  deterministic audit tool `tools/ui/p88_placeholder_audit.py` finds 0
  placeholder blocks, 0 unresolved resources, 0 upload/glyph-page failures and
  0 skipped glyph quads across all 84 frames; the 21 real-path renderer/flow
  source files never reference the legacy embedded 5x7 bitmap font, and
  `RealScreenRenderer::Stats::placeholder_quads` is declared `= 0` and never
  written. The only nonzero font counter is the known real-atlas residual:
  6 frames (`settings_basic`, `settings_confirm` x default/black/white) draw
  the baked face's replacement `?` for native `U+00D7` (`960×720`); it is
  counted (`text_missing_glyphs=1`, `text_replacement_glyphs=1`,
  `text_missing_boxes=0`), not a 5x7 placeholder, and remains owned by a56/a54.
- Legacy 5x7 files (`src/ui/bitmap_fallback_font.*`, `font_stack.cpp`,
  `glyph_atlas.cpp`) still exist in the tree for the old clean-room path
  (task p90 / owner a12 scope) but are not reachable from the real renderer;
  the audit tool inventories them and fails if a real-path file ever
  references them.

## Findings

### 1. Independent rebuild and frame reproduction

| Item | Value |
| --- | --- |
| Base tree | `origin/agent-33/p88` @ `b9c4a242` (owner final tree; `src/` identical to `8d3e39a0`) |
| Local build | `dg_ui_real_flow_demo.exe` 923,648 B, sha256 `749e535ff52457a7eef5b206b6f1483a4c58ea33b7e5a7a7ee7a3ea169cc3088` |
| Owner exe (copied from a33) | 923,648 B, sha256 `f949d6c95d5f22fed85b1df6da763616ca15ee40f5651ce80964362361fa45d4` (matches `reports/tasks/p88.md`) |
| Local 84 frames | `C:/dgps4-cache/p88/port_frames_a42_final` (out of repo) |
| Comparison vs owner frames | `png count 84 png diffs 0 fnv diffs 0 stat diffs 0`; 84/84 sidecars equal except `bindings` (`C:/dgps4-a42/repo/...` vs `C:/dgps4-a33/repo/...`) |
| Tests | `dg_ui_tests: passed=124 failed=0 skipped=0 total=124`; CTest `dg_ui_tests|dg_ui_title_golden` 3/3; `test_p88_parity.py` Ran 38 OK; `test_p88_capture_harness.py` Ran 37 OK; `test_p88_placeholder_audit.py` Ran 14 OK |
| Offline suites re-run | agent8 content 10 OK, agent36 flow golden 18 OK (skip 1), capture evidence 5 OK, agent29 parity 28 OK, agent49 audit 17 OK, recovered flow 24 OK, agent17 font parity 16 OK (skip 2); `build_p18_flow_bindings.py --check` OK (294,157 B, sha256 `33400a83c4982088ff95917b4bec00e843b061e33ecf8e16cd6e59bedaa8adb4`) |

The two exe binaries have the same size but different SHA-256 (local rebuild
on a42 vs a33 build), yet every rendered PNG and every sidecar counter is
byte-identical: frame output is deterministic and independent of the build
path/host.

### 2. Parity evidence reproduction and host-path caveat

`python tools/ui/p88_parity.py check --port-frames C:/dgps4-cache/p88/port_frames_final
--originals-dir C:/dgps4-cache/p88/originals --port-exe C:/dgps4-cache/p88/a33_exe/dg_ui_real_flow_demo.exe
--port-label agent-33/p88-8d3e39a0-srgb-title-a56-content --evidence analysis/ui/runtime/p88_parity.json`
exits 0: committed `p88_parity.json` (571,117 B) is reproducible bit-for-bit
from the owner executable + frames + verified originals.

My local-build analyze (`C:/dgps4-cache/p88/evidence_a42_a33final.json`) has
`summary` identical to the committed evidence:

- 66 entries total, 57 compared, 9 `no_port_scenario`, 0 missing port frames;
  mapping classes 24 aligned + 4 aligned_state_variant + 29 partial_layer + 9 no_port.
- 4 `UI_NEAR_MATCH`: `p49_boot_05_title`, `p02_006_video_05` (`title_default`),
  `p49_late_03_probe_title2`, `p02_139_title_after_save_b` (`title_has_save`).
- 53 `UI_RESIDUAL`; 0/57 full-frame PASS (no live 3D/movie/CG background).
- 66/66 manifest SHA (13 `p49_boot_title` + 21 `p49_late_flow` + 32 `p02_golden`),
  19/19 referenced-scenario sidecar FNV matches, 57/57 `three_clear_matte`
  (0 `clear_diff_region_fallback`).
- All 57 compared port PNG sha256 values equal the committed evidence's values.

Caveat observed (not a pixel/verdict difference): the 38 default-variant
`sidecar_json_sha256` values depend on the absolute `bindings` path embedded in
the raw sidecar JSON (`analysis/ui/runtime/p18_flow_bindings.json`), so a
different checkout path changes that raw-file hash even when PNGs, FNV and all
stats are identical. `p88_parity.py` strips host paths from the public entry
but hashes the raw sidecar bytes. Cross-host reproducibility therefore needs
either owner's raw frames or a host-normalized sidecar manifest; my audit
evidence provides the latter (canonical sidecar manifest sha256
`16dbe91e1f4ee5a570a8507a025b8a01d4f6665dbad39c9a9ad3c88c3889e4b7`,
PNG manifest sha256 `1e0d4ae9557e8e03ba2754cb9a045f99840bc416a319a953695d39fbaa79a161`,
identical for owner frames and local frames).

### 3. Placeholder / 5x7 audit results (frame sidecars)

`python tools/ui/p88_placeholder_audit.py --frames C:/dgps4-cache/p88/port_frames_a42_final
--require-triplets --evidence analysis/ui/runtime/p88_agent42_placeholder_audit.json`

```
frames: 84 sidecars, 28 scenarios (28 triplets complete), 0 violations, 0 warnings
zero-required: placeholders=0 unresolved=0 upload_failures=0 glyph_page_failures=0 glyph_quads_skipped=0 unresolved_sprite_brushes=0
font atlas residuals: text_missing_glyphs=6 text_replacement_glyphs=6 text_missing_boxes=0 in 6 frame(s) (settings_basic, settings_confirm)
brushes counted: video=30 material=12 sprite=21 (unresolved sprite=0 requirement above)
source: 21 real-path files scanned, legacy refs=0, legacy includes=0, placeholder_quads writes=0, clean=True
verdict: PASS_WITH_MISSING_GLYPH_RESIDUAL
```

- All 84 frames: viewport 960x540, `last_errors=[]`,
  `unresolved_resources=[]`, `unresolved_sprite_brushes=0`,
  `library.{decode,read,upload}_failures=0`, `fonts.page_failures=0`.
- Rendered real content totals across 84 frames: 12,708 glyph quads, 1,281
  textured quads, 183 solid quads, 1,518 text blocks, 6,582 visited nodes.
  72 `default_texts_skipped` are the intentional UMG class-default
  `TextBlockDefaultValue` ("Text Block") template placeholder skips
  (`real_screen_renderer.cpp:529`), not drawn placeholders.
- Font-atlas residual (confirmed): `settings_basic` and `settings_confirm`
  each report `text_missing_glyphs=1`, `text_replacement_glyphs=1`,
  `text_missing_boxes=0` for default/black/white (6 frames). `UiFlowRuntime`
  applies a56's recovered settings content after scenario ops, so resolution
  renders from native `GetOptionTexts(2)` format `%d×%d` (U+00D7, codepoint
  215); main-stack baked faces lack U+00D7 and use the real atlas replacement
  policy `replacement_codepoints[face]=63` (`?`), not the embedded 5x7 font.
  Fixing it needs the U+00D7 atlas corpus add + rebake owned by a56/a54.
- Skipped-brush accounting (counted, not drawn, not counted as unresolved):
  30 `video_brushes` in 10 scenarios (`M_EventScript` movie brush in
  `choice_simple`, `credits`, `settings_basic`, `settings_confirm`,
  `settings_language`, `settings_sound`, `title_default`,
  `title_delete_confirm`, `title_exit_confirm`, `title_has_save`); 12
  `material_brushes` in 3 scenarios (`boot`, `choice`, `language_select`;
  `BaseM_T2DArrayAnimation`, `MI_Boot_Fam_ChromaKey`); 21 `sprite_brushes` in
  5 scenarios (`difficulty_select`, `game_menu`, `game_menu_quit`,
  `game_menu_title_confirm`, `game_over`), all resolved to real texture
  `T_GLASS_A_TYPEA_LOOP_0001_Sprite` and drawn as 21 sprite quads. This is
  consistent with the owner's "no live 3D/movie/material background" residual.

### 4. Source audit of the real host UI path

- 21 files scanned: `src/ui/demo/real_flow_demo.cpp`, 10
  `src/ui/flow/*.{cpp,h}` files, 10 `src/ui/real/*.{cpp,h}` files.
- 0 matches for `bitmap_fallback_font`, `bitmap_font`, `via_bitmap`, legacy
  `FontStack` (excluding `RealFontStack`), `GlyphAtlas`, or includes of
  `ui/font_stack.h`, `ui/glyph_atlas.h`, `ui/bitmap_fallback_font.h`.
- `src/ui/real/real_screen_renderer.h:48`:
  `uint32_t placeholder_quads = 0;     // always 0 (kept for legacy comparison)`;
  no writes to `placeholder_quads` in `src/ui/real/*`. (The demo aggregator
  `real_flow_demo.cpp:160` only sums `s.placeholder_quads` into its totals
  struct and prints the sidecar field.)
- Legacy files present but not on the real path: `src/ui/bitmap_fallback_font.h`
  (0 direct tokens), `bitmap_fallback_font.cpp` (1), `font_stack.cpp` (10 refs
  to `bitmap_font::`), `glyph_atlas.cpp` (11 refs). These belong to the old
  clean-room legacy renderer and to task p90 (owner a12) placeholder cleanup;
  no overlap with this slice.

## Changes

- `tools/ui/p88_placeholder_audit.py` (new): deterministic audit CLI scanning
  frame sidecars + PNGs (zero-required counters, missing-glyph residual rows,
  brush resource inventory, canonical host-independent sidecar/PNG manifests)
  and source-auditing the 21 real-path files (legacy 5x7 symbol/include
  guard, `placeholder_quads = 0` invariant). Exit 0 for `PASS` /
  `PASS_WITH_MISSING_GLYPH_RESIDUAL`, 1 for `FAIL`; `--require-triplets`,
  `--forbid-missing-glyphs`, `--evidence`, `--repo`, `--quiet`. No host paths
  in output.
- `tests/ui/test_p88_placeholder_audit.py` (new): 14 unittest cases covering
  clean pass + deterministic bytes, bindings-path normalization across hosts,
  PNG manifest sensitivity, missing-glyph residual + `--forbid-missing-glyphs`,
  each zero-required counter violation, unresolved resources/last_errors,
  missing clear variants, name/viewport/library mismatches, brush inventory
  + missing-PNG warning, legacy symbol/include/`placeholder_quads` write
  violations, missing declaration, real-repo source audit, and committed
  evidence invariants.
- `analysis/ui/runtime/p88_agent42_placeholder_audit.json` (new, 111,290 B,
  sha256 `5c4744a7e5077edf2274371ecbc089ca05b3c956cc196fdeda006509b37185a5`):
  derived evidence from the 84 local frames, `verdict.status =
  PASS_WITH_MISSING_GLYPH_RESIDUAL`, `source_audit.clean = true`, canonical
  sidecar manifest sha256 `16dbe91e...` and PNG manifest sha256 `1e0d4ae9...`.
  Contains only derived counters/hashes/logical `/Game/...` keys (no originals,
  PNGs, host paths).
- `reports/helpers/p88-agent-42.md` (this report).
- Not modified: owner source/tools/evidence (`src/**`, `analysis/ui/runtime/
  p88_parity.json`, `p88_capture_harness.json`, reports/tasks/p88.md), other
  agents' reports, `bin/**`, `TASK.md`, `.agent/**`, `skills/**`,
  `board/tasks.json`, `main`.

## Verification

Tooling: Windows RDP a42, MSVC 19.44.35230.0 (VS 2022 Enterprise 14.44.35207),
CMake 3.31.6, Ninja 1.13.2, Python 3.12.10. Real assets copied read-only from
a33 to out-of-repo cache: `C:/dgps4-cache/bundle` (dgpack bundle),
`C:/dgps4-cache/analysis/fonts/atlas` (48 files), `C:/dgps4-cache/p88/originals`
(decoded p49 originals), `C:/dgps4-cache/p88/port_frames_final` (owner frames).
Git bundle of `agent-33/p88` fetched into repo, then owner branch pushed to
origin and re-fetched at `b9c4a242`; helper branch `agent-42/help-p88` reset to
`origin/agent-33/p88` and new files committed on top.

Commands run (from `C:\dgps4-a42\repo` unless noted):

```powershell
cmd /c C:\dgps4-cache\p88\build42.cmd
# cmake -S . -B build\host -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON
# ninja -C build\host dg_ui_tests dg_ui_real_flow_demo  -> exit 0 (94 steps)

.\build\host\bin\dg_ui_tests.exe
# dg_ui_tests: passed=124 failed=0 skipped=0 total=124
ctest --test-dir build\host -R "dg_ui_tests|dg_ui_title_golden" --output-on-failure
# 1/3 dg_ui_tests Passed, 2/3 dg_ui_title_golden_ppm_check Passed,
# 3/3 dg_ui_title_golden_match Passed -> 100% tests passed, 0 failed out of 3

python C:\dgps4-cache\p88\render_all_a42.py C:\dgps4-cache\p88\port_frames_a42_final
# scenarios 28 frames 84 fails 0
# per-frame: dg_ui_real_flow_demo.exe --scenario <id> --width 960 --height 540
#   --clear <0x101018FF|0x000000FF|0xFFFFFFFF> --out <png> --json <json>

python tools\ui\p88_parity.py check --port-frames C:/dgps4-cache/p88/port_frames_final ^
  --originals-dir C:/dgps4-cache/p88/originals ^
  --pairs-dir C:/dgps4-cache/p88/pairs_check --work-dir C:/dgps4-cache/p88/imgdiff_check ^
  --port-exe C:/dgps4-cache/p88/a33_exe/dg_ui_real_flow_demo.exe ^
  --port-label agent-33/p88-8d3e39a0-srgb-title-a56-content ^
  --evidence analysis/ui/runtime/p88_parity.json
# exit=0; check: OK - p88_parity.json matches fresh analysis (66 entries)

python tools\ui\p88_parity.py validate --originals-dir C:/dgps4-cache/p88/originals
# validate: 66 entries, 57 with port scenario, 9 no_port_scenario, 0 errors, 0 warnings
python tools\ui\p88_capture_harness.py verify
# verify: 3 reference sets, 66 shots, 31645947 bytes, mapping 66 entries (57 mapped, 9 no_port_scenario), 0 errors

python tests\ui\test_p88_parity.py                 # Ran 38 tests OK
python tests\ui\test_p88_capture_harness.py        # Ran 37 tests OK
python tests\ui\test_p88_placeholder_audit.py      # Ran 14 tests OK

python tools\ui\p88_placeholder_audit.py --frames C:/dgps4-cache/p88/port_frames_a42_final ^
  --require-triplets --evidence analysis/ui/runtime/p88_agent42_placeholder_audit.json
# exit=0; verdict: PASS_WITH_MISSING_GLYPH_RESIDUAL; wrote 111290 bytes
# same tool on C:/dgps4-cache/p88/port_frames_final -> frames/verdict/source sections identical

python tools\ui\build_p18_flow_bindings.py --check
# OK C:\dgps4-a42\repo\analysis\ui\runtime\p18_flow_bindings.json 294157 bytes sha256=33400a83...8adb4
python tests\ui\test_p18_agent8_content.py        # Ran 10 tests OK
python tests\ui\test_p18_agent36_flow_golden.py   # Ran 18 tests OK (skipped=1)
python tests\ui\test_p18_capture_evidence.py      # Ran 5 tests OK
python tests\ui\test_p18_agent29_parity.py        # Ran 28 tests OK
python tests\ui\test_p18_agent49_audit.py         # Ran 17 tests OK
python tests\ui\test_recovered_ui_flow.py         # Ran 24 tests OK
python tests\ui\test_p18_agent17_font_text_parity.py  # Ran 16 tests OK (skipped=2)
```

Cross-checks: 84/84 PNG sha256 match between owner frames and local frames;
84/84 `fnv1a64` and `stats` equal; all 84 sidecars equal after popping
`bindings`; older helper parity analyze reused as an additional local-build
reproduction (`summary` identical to committed evidence; 57/57 port PNG
sha256 equal). No placeholder was accepted as parity and no synthetic frame
was produced.

## Handoff / Next steps

- **Commit this helper slice:** branch `agent-42/help-p88` is based on owner
  final tree `b9c4a242`; all four files are new (no edits to owner files), so
  it merges/cherry-picks cleanly into `agent-33/p88` or any integration
  branch.
- **U+00D7 atlas gap (a56/a54):** add codepoint 215 to the main-stack
  composite corpus and rebake the affected atlas pages with the real font
  pipeline; then re-run `python tools/ui/p88_placeholder_audit.py --frames
  <new frames> --require-triplets --forbid-missing-glyphs` — it will return
  `PASS` only when all zero-required counters stay 0 and
  `text_missing_glyphs` reaches 0. Update pinned atlas/font-parity hashes and
  the parity evidence afterwards.
- **Refresh stale downstream goldens after the atlas/overlay fixes:** owner
  noted `analysis/ui/runtime/p18_agent36_flow_golden.json` still pins pre-fix
  `title_default`/`title_has_save` FNV `0xCBEC7AA0624A2798` and expects
  `text_missing_glyphs=0` (it would now fail its zero-missing-glyph invariant
  on settings_basic/settings_confirm due to U+00D7); `agent40_asset_audit.json`
  and `p18_agent29_parity.json` also embed the pre-fix title hash. Regenerate
  them from the final tree once the U+00D7 fix lands and keep the p90/r22
  pinned hashes in sync.
- **WB_Setting overlay/layout (a3/a56):** `WB_Common_Frame` + `PanelOverlay/
  BackgroundImage` overlay still hides settings tabs/rows 1–2; this drives the
  settings MAE (21–27) and is the largest aligned-scenario residual.
- **Title residuals:** disabled `Continue` dimmed-pink (~0.45 alpha `FF005A`)
  vs opaque `C0C0C0` disabled foreground, and `Ver.1.0.2` vs `DEMO` version
  label need native exe evidence before changing (do not infer constants).
- **Legacy 5x7 files:** `src/ui/bitmap_fallback_font.*`, `font_stack.cpp`,
  `glyph_atlas.cpp` remain in p88 tree (unused by real renderer); p90 owner a12
  handles their removal. The new audit tool guards the real path meanwhile.
- **Parity hash caveat for integrators:** if `p88_parity.py check` is run on a
  different checkout path than `C:/dgps4-a33/repo`, expect
  `sidecar_json_sha256` mismatches on default-variant sidecars only (absolute
  `bindings` path); compare `frames.canonical_sidecar_manifest_sha256` /
  `png_manifest_sha256` from `p88_agent42_placeholder_audit.json` for
  host-independent frame identity.
