# p88 — agent-19 helper report: original screenshot / golden capture harness integration + integrated parity evidence refresh

## Summary

I delivered the **original screenshot/golden capture harness integration** slice for p88: a
single deterministic, stdlib-only tool that verifies the committed real original-game screenshot
evidence against its manifests/hashes, materializes the decoded originals outside the repository,
renders the full host UI frame set (28 p18 scenarios × default/black/white clears) with the real
build, runs the existing p88 parity analysis and writes a deterministic machine-readable harness
report.

Branch `agent-19/help-p88` is built on agent-22's parity harness (`a759a2b`: mapping, `tools/ui/
p88_parity.py`, base evidence) with agent-56's runtime content wiring (`b0acb36`) merged in
(`792a3d4`), and the branch evidence is **refreshed from a real local build** of that merged tree:

- New `tools/ui/p88_capture_harness.py` (60,194 bytes) — `verify` / `prepare` / `render` / `run`
  subcommands; verifies all 66 committed originals (13 `p49_boot_title`, 21 `p49_late_flow`,
  32 `p02_golden`), decodes p49 `.b64` bundles in memory and into the out-of-repo cache, validates
  the 66-entry mapping against the decoded originals via `p88_parity.validate_mapping`, renders
  84 frames (28 scenarios × 3 clears), invokes `p88_parity.py analyze`, and emits
  `analysis/ui/runtime/p88_capture_harness.json` (35,650 bytes, no host paths, no timestamps).
- New `tests/ui/test_p88_capture_harness.py` (41,262 bytes, 37 tests) — synthetic fixtures for
  every verification/tamper/materialization/render/pipeline path plus real-repo evidence tests.
- Refreshed `analysis/ui/runtime/p88_parity.json` (571,208 bytes) from the merged build:
  **57 compared, 4 `UI_NEAR_MATCH` / 53 `UI_RESIDUAL`, 0/57 full-frame PASS**, 0 missing frames,
  66/66 manifest sha matches, 19/19 sidecar FNV matches, 57/57 `three_clear_matte`.
- No `src/**`, `analysis/rev/captures/**`, `analysis/ui/runtime/p88_shot_mapping.json`,
  `analysis/ui/runtime/p18_flow_bindings.json`, other agents' reports or `reports/tasks/p88.md`
  were modified.

## Findings

### 1. Capture harness pipeline (`tools/ui/p88_capture_harness.py`)

| Subcommand | What it does |
|---|---|
| `verify` | In-memory verification of every committed original shot plus mapping cross-check; needs no decoded cache or build. Exit 0 only when everything matches. |
| `prepare` | `verify` + write decoded p49 PNGs to `<originals-dir>/{p49_boot_title,p49_late_flow}/<raw_name>` (34 files, verified byte-for-byte; conflicting pre-existing files are refused unless `--force`) + `p88_parity.validate_mapping` against the materialized originals and in-repo p02 shots. |
| `render` | Runs `dg_ui_real_flow_demo` for the 28 p18 scenarios in 3 clears (default `0x101018FF`, black `0x000000FF`, white `0xFFFFFFFF`) into an out-of-repo frames dir; checks `--list-scenarios` = committed bindings, demo exit code, PNG presence, sidecar scenario/viewport/FNV-1a 64 agreement with stdout. Parallel `--jobs`. |
| `run` | `prepare` + `render` + `p88_parity.py analyze` + deterministic harness report JSON. Rejects `--frames-dir`/`--originals-dir` inside the repo. |

Verification details enforced on the committed originals:

- p49 bundles (`analysis/rev/captures/p49/{boot_title,late_flow}`): manifest schema
  `dgps4.p49_bundle/1`; manifest `exe_sha256` must equal the shipping executable sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`; each `.png.b64` payload's
  size/sha256 vs manifest, decoded PNG size/sha256, IHDR dimensions == manifest == 960×540, and
  the `.sha256` sidecar digest + filename equal the decoded PNG. Unsafe paths (`..`, absolute,
  drive-qualified) are rejected.
- p02 golden set (`analysis/rev/captures/shots`): manifest schema `dgps4.golden_manifest/1`,
  session `exe_sha256` matches shipping exe, each curated file's byte size, sha256 and dimensions
  (960×540) match; the mapping `shot_tag` for p02 is the PNG stem (`001_probe_01`), while the
  manifest `tag` (`probe_01`) is preserved as `manifest_tag`.
- Mapping cross-check: all 66 entries resolve to exactly one verified shot, no duplicate
  reference, every verified shot mapped, every `port_scenario` exists in
  `analysis/ui/runtime/p18_flow_bindings.json`, and `no_port_scenario` ⇔ null scenario.

`verify` output on this branch:

```
verify: 3 reference sets, 66 shots, 31645947 bytes, mapping 66 entries (57 mapped, 9 no_port_scenario), 0 errors
prepare: 66 shots verified (31645947 PNG bytes); decoded into C:/dgps4-cache/p88/originals; validate_mapping entries=66 errors=0 warnings=0
```

### 2. Integrated evidence refresh (`p88_parity.json`)

Run on the merged branch (`a759a2b` + `b0acb36`, merge `792a3d4`) with a local MinGW Release
build of `dg_ui_real_flow_demo.exe` (1,826,429 bytes, sha256
`4be3bf6771733ad3da9f984cc1b0854de68f1cbd08c404bcdda1cf34dd4300f5`; `dg_ui_tests` 119/119),
label `agent-19-p88-a22+a56-merged`, 84 frames × (default/black/white) under
`C:/dgps4-cache/p88/port_frames_final` (outside repo).

- Counts: `entries_total=66`, `entries_with_port_scenario=57`, `entries_no_port_scenario=9`,
  `entries_compared=57`, `entries_missing_port_frame=0`; 19 scenarios referenced by originals,
  28 rendered in the frames dir.
- Provenance: 66/66 manifest sha checks match (13 + 21 + 32); 19/19 referenced scenario sidecars
  match RGBA-opaque FNV-1a 64; 0 sidecar scenario mismatches; 57/57 `three_clear_matte`.
- Full-frame `imgdiff.py`: 0 PASS / 57 FAIL (unchanged; standalone host draws UI over a solid
  clear, originals composite over live game/movie/CG — full-frame PASS is not expected until the
  host has the real background).
- UI-layer verdict: **4 `UI_NEAR_MATCH` / 53 `UI_RESIDUAL`**:
  `p49_boot_05_title` (MAE 3.31), `p49_late_03_probe_title2` (2.69), `p02_006_video_05` (3.33),
  `p02_139_title_after_save_b` (2.68).
- **Effect of merging agent-56's content wiring vs agent-22's base (`486a7c4`):** only 6 mapping
  entries changed numerically — all 4 `settings_basic` entries and both `settings_sound` entries;
  verdicts are unchanged (`UI_RESIDUAL`).
  - `settings_basic`: sidecar FNV `0x3B9BFF532F2521A6` → `0xEF1D4AE386A6A538`; `draw_calls` 452
    (same); stats gained `text_missing_glyphs=1`, `text_replacement_glyphs=1` (native U+00D7
    `960×720`; known atlas gap documented by agent-56). Opaque MAE 26.47→26.49, 26.38→26.41,
    26.36→26.38, 26.43→26.46 for the 4 entries.
  - `settings_sound`: sidecar FNV `0xB46BF965C9438713` → `0xEE6679A636E51F60`; `draw_calls`
    297 → 299 (glyph quads 261 → 263); opaque MAE 21.10→21.11, 21.43→21.44.
  - All other 17 referenced scenario PNGs are byte-identical to the base evidence (their
    `port_frames` entries only differ in sidecar JSON hash because the sidecar records an
    absolute `bindings` path, which `p88_parity` excludes from evidence). `title_default` and
    `title_has_save` are still pixel-identical (`0xCBEC7AA0624A2798`), as agent-33's title fix is
    not part of this helper branch.
  - `settings_language`, `language_select` and `boot` hashes are unchanged, matching agent-56's
    report.

### 3. Remaining blockers (not masked by this slice)

- Full-frame parity: 0/57 PASS — host lacks live 3D/movie/CG background compositing.
- `WB_Setting` centre-panel overlay/layout residual and the `U+00D7` main-stack glyph gap
  (`text_missing_glyphs=1` in `settings_basic`/`settings_confirm`) remain open; see agent-56 and
  agent-3 handoffs.
- Title has-save/state colour fix (agent-33) and final owner integration are not on this branch.
- Partial-layer scenarios (`bar_hud`, `search_mode`, `trick_list`, `drink_result`, `choice`,
  `comic`, `game_over`, …) remain high-MAE `UI_RESIDUAL` until runtime bindings/background exist.

## Changes

- Added `tools/ui/p88_capture_harness.py` (60,194 bytes) — capture harness integration
  (`verify`/`prepare`/`render`/`run`), reusing `p88_parity` loaders/validators/mapping code;
  deterministic JSON writer (`indent=1`, `sort_keys=True`, LF); repo-path guards for output dirs.
- Added `tests/ui/test_p88_capture_harness.py` (41,262 bytes, 37 tests) — pure helpers (PNG IHDR,
  sha256 sidecar, safe relative paths, demo stdout parser, deterministic JSON); p49 verify
  (ok, b64 tamper, decoded sha tamper, sidecar tamper, wrong exe sha, wrong dims, manifest dim
  mismatch, unsafe paths/bad schema, missing manifest); p02 verify (ok, sha tamper, missing file +
  exe sha, dim mismatch); synthetic-repo `verify_originals`/`materialize`/`prepare` (roundtrip,
  conflict refuse/force, error propagation); render command construction, fake-runner 3-clear
  rendering, failure/sidecar mismatch detection, render report, scenario discovery; parity command
  construction and harness error detection; pipeline missing-demo/repo-dir guards; real-repo
  `verify` CLI, fresh verification, tamper detection on a temp copy of the real evidence, and
  committed harness report consistency + no-host-path check.
- Refreshed `analysis/ui/runtime/p88_parity.json` (571,208 bytes, sha256
  `fc1f104ecd57c8538f8af892617685e87633e8560dd8fcbd2ef89d66a860b874`) — integrated-run evidence;
  deterministic re-analysis check passed (see Verification).
- Added `analysis/ui/runtime/p88_capture_harness.json` (35,650 bytes, sha256
  `2fc99dc9225c2fd33ee476f03c0cc88ab932b584e59edb242128fb2757a54013`) — deterministic harness
  report: mapping sha, verified originals, materialized counts, render manifest (demo sha/size,
  bindings sha, clears, 28 scenario entries with default/black/white FNV), parity summary and
  evidence sha.
- Added this report `reports/helpers/p88-agent-19.md`.

Out-of-repo working data (never committed): decoded originals
`C:/dgps4-cache/p88/originals/` (34 PNGs), rendered frames
`C:/dgps4-cache/p88/port_frames_final/` (84 PNGs + 28 JSON sidecars) and a second independent
render `port_frames_final_b/` (84 PNGs + 28 sidecars; compared byte-for-byte), parity pair copies
`C:/dgps4-cache/p88/parity_pairs_final/`, imgdiff work reports
`C:/dgps4-cache/p88/imgdiff_work_final/`.

## Verification

Commands run from the repository root on Windows RDP a19 (Python 3.12; MinGW g++ Ninja build):

1. Build the merged branch:
   `cmake -S . -B ../build/p88 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON`
   then `cmake --build ../build/p88 --target dg_ui_real_flow_demo dg_ui_tests -j 8` → success.
2. Host unit tests: `..\build\p88\bin\dg_ui_tests.exe` (from `repo`) →
   `dg_ui_tests: passed=119 failed=0 skipped=0 total=119`.
3. Harness in-memory verification and prepare:
   `python tools/ui/p88_capture_harness.py verify` → `verify: 3 reference sets, 66 shots,
   31645947 bytes, mapping 66 entries (57 mapped, 9 no_port_scenario), 0 errors` (exit 0).
   `python tools/ui/p88_capture_harness.py prepare --originals-dir C:/dgps4-cache/p88/originals`
   → `prepare: 66 shots verified (31645947 PNG bytes); ... validate_mapping entries=66 errors=0
   warnings=0` (exit 0); 34 decoded files (13 `p49_boot_title` + 21 `p49_late_flow`).
4. End-to-end pipeline:
   ```
   python tools/ui/p88_capture_harness.py run ^
     --demo C:/dgps4-a19/build/p88/bin/dg_ui_real_flow_demo.exe ^
     --pack-dir C:/dgps4-cache/bundle ^
     --pages-dir C:/dgps4-cache/analysis/fonts/atlas ^
     --frames-dir C:/dgps4-cache/p88/port_frames_final ^
     --originals-dir C:/dgps4-cache/p88/originals ^
     --pairs-dir C:/dgps4-cache/p88/parity_pairs_final ^
     --work-dir C:/dgps4-cache/p88/imgdiff_work_final ^
     --port-label agent-19-p88-a22+a56-merged ^
     --evidence analysis/ui/runtime/p88_parity.json ^
     --report analysis/ui/runtime/p88_capture_harness.json ^
     --jobs 4
   ```
   → exit 0; `rendered 84 frames (28 scenarios x 3 clears)`; `wrote harness report ... (35650
   bytes)`; `parity: 57 compared, 4 UI_NEAR_MATCH, 53 UI_RESIDUAL, 0 full-frame PASS, 57 FAIL`.
5. Determinism of rendering: independent second render of all 28 scenarios × 3 clears:
   `python tools/ui/p88_capture_harness.py render --repo C:/dgps4-a19/repo --demo ... --frames-dir
   C:/dgps4-cache/p88/port_frames_final_b --jobs 4 --json-out C:/dgps4-cache/p88/render_report_b.json`
   → `28 scenarios, 84 frames expected, ..., 0 errors`; comparison of the two dirs: 112 files
   each, identical names, **0 byte differences**.
6. Mapping validation on real references:
   `python tools/ui/p88_parity.py validate --originals-dir C:/dgps4-cache/p88/originals` →
   `validate: 66 entries, 57 with port scenario, 9 no_port_scenario, 0 errors, 0 warnings`.
7. Reproducibility of evidence (fresh full re-analysis of 84 frames + 57 imgdiff runs):
   `python tools/ui/p88_parity.py check --repo C:/dgps4-a19/repo --originals-dir
   C:/dgps4-cache/p88/originals --port-frames C:/dgps4-cache/p88/port_frames_final --port-exe
   C:/dgps4-a19/build/p88/bin/dg_ui_real_flow_demo.exe --port-label agent-19-p88-a22+a56-merged
   --work-dir C:/dgps4-cache/p88/imgdiff_work_final`
   → `check: OK - p88_parity.json matches fresh analysis (66 entries)` (exit 0).
8. Tests:
   - `python tests/ui/test_p88_capture_harness.py` → `Ran 37 tests ... OK`.
   - `python tests/ui/test_p88_parity.py` → `Ran 38 tests ... OK` (refreshed evidence passes the
     generic committed-evidence tests unchanged).
   - `python -m py_compile tools/ui/p88_capture_harness.py tools/ui/p88_parity.py` → exit 0.
9. Evidence diff vs base commit (`git show HEAD:analysis/ui/runtime/p88_parity.json`):
   summary identical (57 compared / 4 near / 53 residual / 0 pass / 0 missing / 0 mismatches /
   57 three_clear_matte); 6 entries changed metrics (settings_basic ×4, settings_sound ×2); 17
   other referenced scenario PNG hashes identical.

## Handoff / Next steps

- **Owner agent-33:** this branch (`agent-19/help-p88`, merge `792a3d4`) has a ready-to-merge
  capture harness and refreshed merged evidence. To refresh again after any owner fix (title
  state/colour, WB_Setting overlay, atlas `U+00D7` rebake, background compositing), run the single
  `run` command above with the new demo exe and label; no manual decode/rename/copy steps are
  needed. `verify` alone can be used in CI (no cache/build required).
- **Expected next signal in `p88_parity.json`:** title fix should change `title_default` /
  `title_has_save` hashes (currently both `0xCBEC7AA0624A2798`) and the four near-match MAEs; atlas
  `U+00D7` fix should remove `text_missing_glyphs=1` in `settings_basic`/`settings_confirm` and
  change their hashes; `WB_Setting` overlay fix should drop settings MAE (~26 basic / ~21 sound /
  ~21 language) below residual thresholds.
- **Peers (a22/a3/a46/a42):** use `python tools/ui/p88_capture_harness.py verify` to check any
  evidence/capture change to committed originals, and `prepare --originals-dir <cache>` to
  reproduce decoded originals deterministically (refuses tampered existing files unless `--force`).
- **Committed evidence note:** `p88_parity.json` now describes the merged build (label
  `agent-19-p88-a22+a56-merged`, demo sha `4be3bf67…`), superseding agent-22's clean-base
  `486a7c4` run. `p88_capture_harness.json` pins the evidence sha256 so drift is detectable.
- **Remaining blockers:** full-frame 0/57 PASS (no live 3D/movie/CG background in the standalone
  host), `text_missing_glyphs=1` U+00D7 atlas gap, WB_Setting overlay residual, partial-layer
  runtime bindings. None are hidden by this slice.
- **Cleanup:** no background jobs or temporary services left; out-of-repo cache dirs under
  `C:/dgps4-cache/p88/` are intentionally retained for owner/peer inspection and are not
  committed.
