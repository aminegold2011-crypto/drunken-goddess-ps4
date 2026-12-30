# p20 — Helper report (agent-33): p18 json_sha256 root cause, p02-vs-p18 screenshot pairs, independent verification

## Summary

Disjoint new-files-only helper slice for p20 on top of owner `origin/agent-44/p20` @
`486a7c44314e754d20c3406ea93e0ad42ccf90a0` ("p20: merge p74 host A/V playback harness"),
branch `agent-33/help-p20`.

1. **p18 `json_sha256` mismatch diagnosed (confirmed, not a data/PNG defect).** The committed
   `analysis/ui/runtime/p18_capture_evidence.json` hashes were produced from demo JSON emitted in
   MSVC STL `std::unordered_map` iteration order, while the current host captures were emitted
   in GCC libstdc++ order. Only the top-level `"states"` object's key order differs. A fresh
   `analyze` on the same captures differs from committed evidence in exactly the 33
   `json_sha256` fields (28 golden frames + 5 flow sequences); raw JSON equals the fresh hashes
   33/33, and reordering only the 16 `states` keys to the MSVC order reproduces all 33 committed
   hashes. All 33 PNG sha256/bytes and all semantic fields match. Patch proposed below; p18
   files were not edited.
2. **Original p02 curated shots vs p18 host captures compared honestly.**
   `tools/parity/p20_screenshot_pairs.py` builds `analysis/parity/p20_screenshot_pairs.json`
   (`dgps4.p20_screenshot_pairs/1`, 146,019 bytes, sha256
   `e20836cdc4fe7e3da80bd1bd088766ff3d9cb05e7033ccf86a439653737192d0`, byte-identical on rerun)
   for the 15 curated pairs: 0 byte-identical/pixel-identical (expected: host is a real-asset UI
   widget stack on flat `0x101018FF` clear, original is a full 960x540 game frame), 15/15
   dimensions match, classifications 9 `same_screen_ui_layer_only` / 4
   `partial_ui_component_only` / 2 `reference_pairing_mismatch`; all gaps recorded explicitly.
   Added `tests/parity/test_p20_screenshot_pairs.py` (22 tests, OK).
3. **Independent verification of owner head `486a7c4`.** MinGW GCC 14.2.0 Release Ninja build
   succeeds (`cmake --build build-p20-agent33 -j 8`, exit 0, "no work to do" on recheck);
   `ctest -j 8` 180/180 passed (17.48 s); `tests/parity` discovery 185 tests OK (skipped=2);
   `run_parity.py gate` and `gate --host-smoke` pass (6/6 synthetic harness entries,
   `host_smoke_ok=true`), but `gate --require-original` FAILS with exit 1 (`original: 0`,
   `synthetic: 6`); `p18_capture_evidence.py check` MISMATCH (same root cause as item 1);
   `placeholder_scan.py --gate --strict-stale` FAILS exit 1 (747 fresh vs 716 baseline findings:
   90 new, 59 stale, 138 blockers). No owner/committed files were modified.

## Findings

### 1. p18 committed `json_sha256` mismatch — root cause and proposed patch

Repro on base `486a7c4` with the 155-file host capture directory synced from agent-44's
uncommitted `C:\dgps4-a44\p18_golden` into a temp dir (139,942,974 bytes; captures are 139 MB and
must not be committed):

```
python tools/ui/p18_capture_evidence.py check --repo C:\dgps4-a33\repo \
  --out-dir <tmp>\p18_full --p02-shots analysis/rev/captures/shots
=> check: MISMATCH in sections: flow_sequences, golden_frames   (exit 1)

python tools/ui/p18_capture_evidence.py analyze --repo C:\dgps4-a33\repo \
  --out-dir <tmp>\p18_full --p02-shots analysis/rev/captures/shots \
  --evidence <tmp>\p18_fresh_evidence.json
=> wrote 283585 bytes; 28/28 scenarios rendered and clean; 5/5 flow sequences ok;
   placeholders=0, unresolved=0, glyph_page_failures=0, text_missing_glyphs=0,
   text_replacement_glyphs=0; full_frame_fail=15 (UI_RESIDUAL), quad_vs_d04_pass=6/6
```

Comparison of committed `analysis/ui/runtime/p18_capture_evidence.json` (283,585 bytes, sha256
`A8041C14F54F651BD62839008FA729851CCA8112C412B4C863EE65A22365542F`) with the fresh 283,585-byte
evidence (sha256 `50726B8D9CC404B0074655DF43FF64121AB55CC6B4A738EB90D2C4E44FB87BBB`):

- Top-level keys identical; excluding `json_sha256`, every field of every golden frame and flow
  sequence is identical (same `fnv1a64`, `stats`, `states` values, stack, trace, PNG hashes and
  bytes, bindings, method).
- All 33 `json_sha256` values differ. Raw capture JSON sha256 == fresh evidence `json_sha256`
  33/33; raw == committed 0/33; after reordering only the `"states"` object keys to the MSVC order
  below, reordered sha256 == committed 33/33. Example (`boot`): committed
  `41ea1b8192be788520323760e0ce411e4bc7b2fe27f989d0f1504ba7f4de1a02`, raw/fresh
  `78a4eb03336e10f2371ec05714d926ad65108b86685815f3c39638a2f3afb191`.
- MSVC STL (cl 19.44.35230) `states` key order: `blocks_game_menu, challenge_unlocked,
  choice_context, choice_outcome, comic_skip_armed, confirm_context, difficulty,
  difficulty_selected, game_over_choice, has_challenge_save, has_save, quit_requested,
  language_confirmed, reset_progress, settings_page, tips_page`.
- GCC libstdc++ (raw capture) order: `tips_page, settings_page, quit_requested,
  language_confirmed, has_save, has_challenge_save, difficulty_selected, reset_progress,
  comic_skip_armed, choice_outcome, choice_context, game_over_choice, difficulty,
  confirm_context, challenge_unlocked, blocks_game_menu`.

Root cause: `src/ui/demo/real_flow_demo.cpp:606-613` serializes the `"states"` object by iterating
`flow.states()`, which returns `const std::unordered_map<std::string, StateValue>&`
(`src/ui/flow/ui_flow_runtime.h:143`, member `state_` at line 243; the only iteration site in the
repo is `real_flow_demo.cpp:607`; tests only call `.count()`). `std::unordered_map` iteration order
is implementation-defined (libstdc++ vs MSVC STL bucket layout), so the JSON bytes — and therefore
`json_sha256` — differ across compilers even though the content is identical. The committed
evidence was hashed from MSVC-order JSON; the current capture JSONs on disk are GCC-order.

Proposed patch (owner/p18 scope; not applied here): make emission deterministic by sorting state
keys before printing, e.g. in `real_flow_demo.cpp` around lines 606-613:

```cpp
std::vector<std::pair<std::string, const StateValue*>> ordered;
ordered.reserve(flow.states().size());
for (const auto& kv : flow.states()) ordered.emplace_back(kv.first, &kv.second);
std::sort(ordered.begin(), ordered.end(),
          [](const auto& a, const auto& b) { return a.first < b.first; });
for (const auto& kv : ordered) {
    std::fprintf(f, "%s\"%s\": %s", first_state ? "" : ", ",
                 json_escape(kv.first).c_str(), state_to_json(*kv.second).c_str());
    first_state = false;
}
```

(`#include <algorithm>`; or change `state_`/`states()` to `std::map<std::string, StateValue>` in
`ui_flow_runtime.h`.) Then regenerate `analysis/ui/runtime/p18_capture_evidence.json` on one
canonical compiler. PNG sha256/bytes are expected to stay identical (current captures' PNG hashes
already match committed evidence 33/33; layout/text rendering order is unaffected because only the
evidence JSON object text changes). After regenerating evidence/captures, rerun
`p20_screenshot_pairs.py build` to refresh the manifest pins (the manifest's
`inputs.p18_capture_evidence.sha256` and the pinned manifest hash in the new unit test will change;
the test fails loudly on stale pins by design).

### 2. p02 original screenshots vs p18 host captures (`p20_screenshot_pairs.json`)

`python tools/parity/p20_screenshot_pairs.py build --repo C:\dgps4-a33\repo --host-dir <tmp>\p18_full --out analysis\parity\p20_screenshot_pairs.json`
(42.5 s; rerun to a second path produced identical sha256, 146,019 bytes, LF, sorted keys, no
machine-specific paths). 15 curated pairs (14 unique original shots — `main_hud`/`bar_hud` share
`057_bar_idle_1.png`; 14 unique host scenarios — `settings_ingame` reuses `settings_basic`).
Coverage lists all 32 curated original shots (18 unmapped) and all 28 host scenarios (14
unmapped); nothing is force-paired.

| pair | classification | original shot | MAE | >4/255 frac | PSNR dB | SSIM-luma | host UI frac |
|---|---|---|---|---:|---:|---:|---:|---:|
| title_default | same_screen_ui_layer_only | 006_video_05.png | 15.407191 | 0.534703 | 16.951144 | 0.838134 | 0.518576 |
| title_has_save | same_screen_ui_layer_only | 139_title_after_save_b.png | 16.351393 | 0.537813 | 16.608061 | 0.834989 | 0.518576 |
| language_select | same_screen_ui_layer_only | 002_probe_02.png | 5.470779 | 0.056346 | 19.116568 | 0.927478 | 1.000000 |
| difficulty_select | same_screen_ui_layer_only | 014_after_newgame_click.png | 21.596491 | 0.534062 | 14.383959 | 0.620135 | 1.000000 |
| settings_basic | same_screen_ui_layer_only | 010_settings_from_title.png | 24.907760 | 0.476595 | 13.714552 | 0.500992 | 1.000000 |
| settings_ingame | same_screen_ui_layer_only | 129_ingame_settings2.png | 24.731095 | 0.476838 | 13.766184 | 0.504396 | 1.000000 |
| settings_language | same_screen_ui_layer_only | 012_settings_language.png | 19.667935 | 0.462602 | 15.183387 | 0.591673 | 1.000000 |
| pause_menu | same_screen_ui_layer_only | 127_ingame_pause4.png | 18.650312 | 0.478700 | 15.251932 | 0.672443 | 1.000000 |
| pause_title_confirm | same_screen_ui_layer_only | 137_to_title_dlg_b.png | 7.909175 | 0.197558 | 19.125421 | 0.822999 | 1.000000 |
| main_hud | partial_ui_component_only | 057_bar_idle_1.png | 57.683021 | 0.972743 | 9.044402 | 0.455061 | 0.050698 |
| bar_hud | partial_ui_component_only | 057_bar_idle_1.png | 57.767584 | 0.972743 | 9.030868 | 0.453543 | 0.056858 |
| drink_result | partial_ui_component_only | 086_drink_choose_mid.png | 47.566015 | 0.980469 | 10.254197 | 0.508326 | 0.035083 |
| search_mode | reference_pairing_mismatch | 152_search_talk_d1.png | 65.439106 | 0.996240 | 8.493908 | 0.420900 | 0.050625 |
| search_banner | partial_ui_component_only | 142_continue_load3.png | 29.718627 | 0.989572 | 13.177755 | 0.593359 | 0.007803 |
| game_over | reference_pairing_mismatch | 121_after_level_ok2.png | 5.873296 | 0.059581 | 18.240329 | 0.913299 | 1.000000 |

- Byte/dim gates: 0/15 byte-identical, 0/15 sha256-identical, 15/15 960x540.
- Host evidence cross-check: default/black/white PNG sha256 + bytes match committed p18 evidence
  15/15 each; raw JSON match 0/15, MSVC-states-reordered match 15/15. Audit over all 33 captures
  (28 golden frames + 5 flow sequences): `png_sha256_and_bytes_match=33`,
  `json_sha256_raw_match=0`, `json_sha256_states_reorder_match=33`,
  `json_sha256_unexplained_mismatch=0`, `json_missing=0`, conclusion
  `states_key_order_only_cross_compiler_difference`.
- Matte derived independently from the p18 black/white clear captures (`ui_layer_matte_from_white_black_clears`):
  UI-covered fraction ranges 0.007803..1.0; per-pair bbox and none/opaque/translucent fractions
  recorded.
- `imgdiff.py` default profile (`1280x720` canvas, 360-line analysis) verdict FAIL on 15/15
  (4-6 failure reasons each; SSIM-luma 0.420900..0.927478). This is expected and reported as FAIL:
  it is not full-frame parity evidence. Full-frame parity needs host captures that composite the
  real scene/video/3D/HUD layers, plus corrected reference frames for the two documented
  pairing mismatches (`search_mode`, `game_over`); the manifest states this explicitly under
  `summary.honest_status` and per-pair `gaps`.

### 3. Independent verification of owner head `486a7c4`

- **Build** (`cmake --build build-p20-agent33 -j 8`, Ninja, CMake 3.31.6, g++ 14.2.0
  x86_64-posix-seh-rev2, Release, `DG_BUILD_TESTS=ON`): build output reached `[585/588]` with no
  `FAILED`/error lines, exit 0; an immediate second invocation reports `ninja: no work to do.`
  exit 0. Binaries include `bin/dg_ui_real_flow_demo.exe`, `bin/dg_runtime.exe`.
- **CTest** (`ctest --test-dir build-p20-agent33 -j 8 --output-on-failure`): 100% tests passed,
  0 failed out of 180, total 17.48 s.
- **Python tests**: `python tests/parity/test_p20_screenshot_pairs.py` 22 tests OK (0.044 s);
  `python -m unittest discover -s tests/parity -p "test_*.py"` 185 tests OK, skipped=2
  (131.4 s; Windows-only capture skips).
- **p14 parity gate** (`manifest=tools/parity/goldens/manifest.json`, sha256
  `5694ad0786955112e5307124fb7086399bec4c2d8bf03a98cfd159087722f637`, 6 entries, all
  `synthetic` from `486a7c4`; agent-1's 3 reference-only original goldens on
  `agent-1/help-p20` @ `b5b265c6` are not merged into owner head):
  - `python tools/parity/run_parity.py gate --json`: `pass=true`, 6/6 gate entries passed,
    `loaded_by_source={original: 0, synthetic: 6}`, exit 0.
  - `... gate --json --host-smoke --host-binary build-p20-agent33\bin\dg_runtime.exe`:
    `pass=true`, `host_smoke_ok=true` (24 ticks run), exit 0.
  - `... gate --require-original --json`: `pass=false`, `require_original=true`,
    `loaded_by_source={original: 0, synthetic: 6}`, 6/6 synthetic entries pass, exit 1.
    **BLOCKER confirmed:** the branch has zero original-source goldens at `486a7c4`.
- **p18 capture check/analyze**: `check` exit 1 `MISMATCH in sections: flow_sequences,
  golden_frames`; fresh `analyze` clean (see Findings 1). Not a PNG/render regression.
- **Placeholder scan** (`python tools/qa/placeholder_scan.py --gate --strict-stale --baseline
  analysis/placeholder_scan.json`, the unified CI check): **FAIL exit 1**,
  `ERROR: --strict-stale is set; refresh the baseline`, `placeholder gate: FAIL`.
  Fresh scan: 611 files, 747 findings (138 blocker, 525 high, 84 medium), 136 suppressed benign;
  committed baseline (`analysis/placeholder_scan.json`, last touched `19a454a` p77 at
  01:57:48 before p15/p18/p74 merges): 520 files, 716 findings. Delta: **90 new, 59 stale**;
  config sha256 matches (`11701406...`). Top new paths:
  `src/gameplay/bar_rules.cpp` (32), `src/gameplay/bar_rules.h` (7),
  `src/ui/demo/real_flow_demo.cpp` (6), `src/ui/demo/real_screen_demo.cpp` (5),
  `src/ui/real/real_screen_renderer.h` (5), `src/story/src/vm.cpp` (4),
  `src/ui/runtime/ui_extracted.cpp` (4); top new rules: `GAME-RULEHOOK` 37,
  `PH-GENERIC-PLACEHOLDER` 26, `CLAIM-UNVERIFIED` 11, `GAME-CLEANROOM-MARKER` 5.
  **BLOCKER:** strict no-placeholder gate is not green on `486a7c4`. The scan scope is
  `src` + `scripts/ps4`; this helper's new files (`tools/`, `tests/`, `analysis/`) are outside it
  and add 0 findings.
- Environment note: agent-33 has no `C:\dgps4-cache` original bundle/font atlas, so host captures
  were read from the synced `C:\dgps4-a44\p18_golden` directory; they were not regenerated on
  this host. Remote owner head was `486a7c4` at verification time.

## Changes

New files only (no existing repo/owner/p18 files edited; `git status` shows only these untracked
paths and no tracked modifications):

| file | bytes | sha256 |
|---|---:|---|
| `tools/parity/p20_screenshot_pairs.py` | 49,289 | `8b5501a419f81cd2e9d4eab509bd79a2b2f955dfd88ca73d8816152711fe0125` |
| `analysis/parity/p20_screenshot_pairs.json` | 146,019 | `e20836cdc4fe7e3da80bd1bd088766ff3d9cb05e7033ccf86a439653737192d0` |
| `tests/parity/test_p20_screenshot_pairs.py` | 26,563 | `d34780a3e6c7cb0f2b2a914e5816b9381ffbdc5b027c41b8b63567e198b75534` |
| `reports/helpers/p20-agent-33.md` | this report | — |

- `p20_screenshot_pairs.py`: stdlib + existing `tools/parity/dgimage.py`; CLI `build` with
  `--repo --host-dir --shots-dir --evidence --golden-manifest --out [--skip-imgdiff] [--print-json]`.
  Records sha256/bytes/dimensions, native 960x540 metrics (MAE/RMSE/PSNR/max-diff/threshold
  fractions/luma means+Pearson), matte from black/white clears, `imgdiff` default-profile metrics,
  input hashes, coverage, per-pair gaps, and the 33-capture p18 hash audit.
- `tests/parity/test_p20_screenshot_pairs.py`: 22 tests covering native metrics, matte
  classification/bbox, states-only JSON reorder (valid/invalid), p18 audit classification,
  pair classification, deterministic JSON writer, miniature 1-pair full `build_report`, missing
  capture failure, and committed-manifest schema/audit/input pins/no-machine-paths.

## Verification

Commands run from `C:\dgps4-a33\repo` unless noted (all observed on 2026-12-30):

- `python tools/parity/p20_screenshot_pairs.py build --repo C:\dgps4-a33\repo --host-dir
  C:\Users\RDP\AppData\Local\Temp\opencode\p18_full --out analysis\parity\p20_screenshot_pairs.json`
  -> 15 pairs, classifications `{same_screen_ui_layer_only: 9, partial_ui_component_only: 4,
  reference_pairing_mismatch: 2}`, audit 33/33 reorder match, 146,019 bytes sha256 `e20836cd...`.
  Independent rerun to a second path: identical sha256 `e20836cd...`.
- `python tests\parity\test_p20_screenshot_pairs.py` -> Ran 22 tests, OK.
- `python -m unittest discover -s tests\parity -p "test_*.py"` -> Ran 185 tests, OK (skipped=2).
- `python tools\ui\p18_capture_evidence.py check --repo C:\dgps4-a33\repo --out-dir
  <tmp>\p18_full --p02-shots analysis\rev\captures\shots` -> exit 1, MISMATCH in
  `flow_sequences, golden_frames`.
- `python tools\ui\p18_capture_evidence.py analyze ... --evidence <tmp>\p18_fresh_evidence.json`
  -> wrote 283,585 bytes; only `json_sha256` fields differ from committed evidence (33/33).
- `cmake --build build-p20-agent33 -j 8` (cwd `C:\dgps4-a33`) -> exit 0; recheck "no work to do".
- `ctest --test-dir build-p20-agent33 -j 8 --output-on-failure` -> 180/180 passed, 17.48 s.
- `python tools\parity\run_parity.py gate --json` -> exit 0, pass=true, 6/6 synthetic.
- `python tools\parity\run_parity.py gate --json --host-smoke --host-binary
  build-p20-agent33\bin\dg_runtime.exe` -> exit 0, pass=true, host_smoke_ok=true.
- `python tools\parity\run_parity.py gate --require-original --json` -> exit 1, pass=false,
  original=0/synthetic=6.
- `python tools\qa\placeholder_scan.py --gate --strict-stale --baseline
  analysis\placeholder_scan.json` -> exit 1, FAIL (90 new / 59 stale; 747 fresh findings,
  138 blockers).

## Handoff / Next steps

- **Owner agent-44 / p18 owner:**
  1. Apply the deterministic `states` key ordering patch (Findings 1) in
     `src/ui/demo/real_flow_demo.cpp` (or `std::map` in `ui_flow_runtime.h`), regenerate
     `analysis/ui/runtime/p18_capture_evidence.json` plus host captures under one canonical
     compiler, then confirm `p18_capture_evidence.py check` exits 0; PNG hashes should remain
     unchanged. Then rerun `p20_screenshot_pairs.py build` to refresh the manifest pins and update
     the pinned manifest sha256/length in `tests/parity/test_p20_screenshot_pairs.py` (the input
     pin check compares the manifest to the current `p18_capture_evidence.json` automatically and
     fails loudly until the manifest is regenerated).
  2. Close the p14 original-golden blocker: `gate --require-original` is still exit 1 on
     `486a7c4` (0 original goldens). Merge/ingest agent-1's 3 original-source goldens
     (`agent-1/help-p20` @ `b5b265c6`) or equivalent original captures, then rerun
     `gate --require-original --host-smoke`.
  3. Clear the strict placeholder gate: baseline is stale relative to the merged tree (90 new /
     59 stale, 138 blockers, top paths `src/gameplay/bar_rules.cpp`, `bar_rules.h`,
     `real_flow_demo.cpp`, `real_screen_demo.cpp`, `real_screen_renderer.h`). Triage/fix the
     playthrough-reachable findings (agent-34 is on triage), regenerate
     `analysis/placeholder_scan.json`, and rerun `--gate --strict-stale`.
  4. Do not cite `p20_screenshot_pairs.json` as full-frame screenshot parity: it records honest
     UI-layer-only evidence (0/15 pixel-identical, 2 pairing mismatches, 4 partial). Full-frame
     parity requires composited scene/video/host captures and correct reference frames for
     `search_mode` (`152_search_talk_d1.png`) and `game_over` (`121_after_level_ok2.png`).
- **Verifier peers:** the p18 root-cause audit is reproducible from any capture dir via
  `python tools/parity/p20_screenshot_pairs.py build --host-dir <dir> --out <json>`; the audit
  section (`p18_evidence_json_sha256_audit`) alone reports raw/reordered/missing counts.
- **No blocker remains in this helper slice.** All new-file deliverables are complete and
  verified; remaining failures above are owner-scope blockers honestly recorded for p20 sign-off.
