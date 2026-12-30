# p88 — Independent verification of host UI / real original screenshot parity (agent-46 helper)

## Summary

Independent verification of the owner delivery `agent-33/p88` @
`b9c4a2427139fa1deb8a254f97e8cb8e217a3a86` on a separate VM (`C:\dgps4-a46`,
clean rebuild from `origin/agent-33/p88`) using the real converted bundle
(`1,104,574,270 B`, 5 dgpack files copied read-only from agent-33's cache into
this VM's out-of-repo `C:\dgps4-cache\bundle`) and the real baked font atlas
(`53,379,751 B` in `C:/dgps4-cache/analysis/fonts/atlas`).

**Confirmed:** the p88 owner evidence reproduces exactly on an independently
built host demo:

- Rebuilt `dg_ui_real_flow_demo.exe` (923,648 B, sha256
  `c3e8f8363161893b99ed785139e0c36335a4e7e056990f36d588efbdfc7ea2f9`) on
  MSVC 19.44.35230 / CMake 3.31.6 / Ninja 1.13.2 (Python 3.12.10).
- Fresh full pipeline (`p88_capture_harness.py run`) verified 66 originals
  (31,645,947 PNG bytes), rendered all 84 frames (28 scenarios × default/black/
  white clears), and produced the same verdicts: **57 compared, 4
  `UI_NEAR_MATCH` / 53 `UI_RESIDUAL`, 0/57 full-frame PASS (57 FAIL)**.
- `tools/ui/p88_agent46_verify.py` (new helper tool) compared the fresh output
  with the committed evidence: **0 summary diffs, 0 entry diffs across all 66
  entries**, **84/84 frame hashes match** the committed
  `p88_capture_harness.json`, **0 port-frame metadata mismatches** across the
  19 referenced scenarios (recomputed PNG/RGB hashes, sidecar FNV, matte inputs,
  stats/states).
- `dg_ui_tests`: **124/124 passed** (twice, complete asset cache and an existing
  `--out-dir`); offline suites `test_p88_parity.py` 38 OK, 
  `test_p88_capture_harness.py` 37 OK, new `test_p88_agent46_verify.py` 12 OK.
- No fake pass, no synthetic evidence, no code/UI change was needed to
  reproduce the result; the remaining blockers are real and remain open.

## Findings

1. **Owner evidence hashes match the committed report.** Committed
   `analysis/ui/runtime/p88_parity.json` sha256 =
   `9ad5c993273db9b525a8222a8e83d445d64f4a7cd7af13e99a9309f65b7c543e`
   (571,117 B) and `p88_capture_harness.json` sha256 =
   `68d8044a3babb07064c61fb7420700d648216d7567656c1340b1f45d69e8b38f`
   (35,666 B) — both exactly as stated in `reports/tasks/p88.md`.
2. **Rebuild is functionally identical though the exe file hash is
   build-path dependent.** Owner exe sha256 `f949d6c95d5f22fed85b1df6da763616ca15ee40f5651ce80964362361fa45d4`
   (923,648 B) vs rebuilt `c3e8f836...` (923,648 B): the two binaries differ in
   only **42 bytes in 8 ranges** — PE timestamp at `0xf8..0xf9`, the embedded
   repo path at `0xba4d2..0xba4d3` (`C:/dgps4-a33/repo` vs
   `C:/dgps4-a46/repo`), and 6 ranges of compiler anonymous-namespace/manifest
   hashes (`0xc5924`, `0xd92fb`, `0xd94bb`, `0xd9972`, `0xd9e6c`, `0xd9eb0`).
   All 84 rendered frame hashes are identical. Caveat for p89/p95 gates: the
   demo exe sha pinned in evidence is **not** reproducible from a different
   build directory; gate on rendered frame/evidence hashes, not on the demo exe
   sha alone.
3. **Enabled Continue colour fix confirmed against real originals.** In the
   Continue-label region `x455..505, y349..361` (labels are region-scoped;
   frame-wide counts also include other `FF005A` elements in the frame):
   - Original `006_video_05.png` (no save): 94 dimmed-pink pixels
     (`(139,22,66)` range), 0 exact `FF005A`, 0 `C0C0C0`.
   - Original `139_title_after_save_b.png` (has save): 74 exact `FF005A`
     pixels, 0 dimmed-pink, 0 `C0C0C0`.
   - Port `title_default` (`has_save=false`): 75 `C0C0C0` pixels, 0 `FF005A`,
     0 dimmed-pink in that region.
   - Port `title_has_save` (`has_save=true`): 75 exact `FF005A` pixels, 0
     `C0C0C0`, 0 dimmed-pink in that region. `title_default` and
     `title_has_save` PNG hashes differ (`title_default` sidecar FNV
     `0xC3521084E0878B53` vs `title_has_save` `0x27E00E9446DA95E8`, both
     matching the committed owner evidence), so the a12/a33 title-state +
     sRGB fix is real.
   - The disabled-label residual (`C0C0C0` opaque grey vs original dimmed
     pink `FF005A` ≈0.45 alpha over fill) is confirmed and remains open.
4. **Report imprecision on the disabled button fill.** The owner report's
   "(45,43,46) original vs (46,43,48) port" is not a flat-fill match: the
   button face is a textured/gradient fill, and those exact colours occur on
   only 14 px (original 006) and 1 px (port `title_default`) in the whole
   frame. The main fill tones in the button region are comparable but not
   identical: original `(47,43,48)` (78 px in region x440..520/y338..368) vs
   port `(47,46,49)` (133 px) and `(43,42,45)` (121 px). The meaningful
   confirmed facts are the exact `FF005A` enabled label and the disabled-label
   colour residual above; do not cite the `(45,43,46)`/`(46,43,48)` sample as
   a flat colour match in release claims.
5. **Matte linearity audit (all 28 scenarios, 14,515,200 pixels).** 6 pixels
   total have per-channel `white-black` delta spread > 2, all with spread
   exactly 3 and max delta 4 levels: 5 in `settings_language` (`(746,254)`
   deltas `[1,4,1]`, `(188,270)` `[3,0,2]`, `(768,296)` `[0,3,0]`,
   `(339,336)` `[4,1,4]`, `(360,337)` `[1,4,1]`) and 1 in `game_menu`
   (`(206,263)` `[4,1,4]`). These are isolated low-coverage anti-alias edge
   pixels (e.g. `(339,336)` black `(74,74,74)` → white `(78,75,78)`), not
   systematic non-linearity. Note the owner report only mentions the 5
   `settings_language` pixels; the `game_menu` pixel is present in the
   committed evidence too (entries with spread 1: `p49_late_79_post_d1` and
   `p02_127_ingame_pause4`; entries with spread 5: `p49_boot_08_settings_language`,
   `p49_late_85_settings_language_b`, `p02_012_settings_language`). Commit
   `299dfbd` relaxes the test bound `<=4` → `<=8` (with explanatory comment)
   and refreshes `analysis/ui/runtime/p88_capture_harness.json`; it does not
   alter any parity verdict or metric in `p88_parity.json`. Actual max is 5
   per scenario render, so the relaxation is justified but should be recorded
   as a test-tolerance change in any gate audit.
6. **Sidecar health independently re-summed from fresh sidecars.** Across all
   28 scenarios: `placeholders=0`, `unresolved=0`, `upload_failures=0`,
   `last_errors=[]` for all. `text_missing_glyphs=1` /
   `text_replacement_glyphs=1` only in `settings_basic` and
   `settings_confirm` (native `U+00D7`; 2 scenarios), all other glyph counters
   0. This confirms the remaining atlas blocker and confirms no placeholders
   are being rendered in the host flow demo.
7. **Path-dependent fields are the only differences vs committed evidence.**
   `p88_parity.py check` against committed evidence on a fresh VM reports
   `MISMATCH in sections: entries, port_frames, port_run` solely because
   sidecar JSON files embed the absolute `bindings` path (`C:\dgps4-a46\repo`
   vs `C:\dgps4-a33\repo`), the port label and the build-path-dependent demo
   exe sha differ. Excluding only `*json_sha256` fields, every metric, verdict,
   scenario hash, sidecar FNV, matte class count and summary field in all 66
   entries is identical (0 diffs, numeric tolerance 1e-6).

## Changes

New helper-verification files only (no p88 owner files, no `src/` edits, no
other agents' reports, no original assets committed):

- `tools/ui/p88_agent46_verify.py` — deterministic independent verifier:
  recomputes default/black/white PNG and RGB hashes and sidecar FNV from fresh
  frames, compares all 84 frame hashes against the committed harness report,
  compares all 66 evidence entries and summary against the owner evidence
  (ignoring only path-dependent `json_sha256`), audits matte linearity over all
  scenarios, measures Continue-label/colour pixels vs original captures, sums
  sidecar health counters, and optionally diffs the rebuilt exe bytes.
- `tests/ui/test_p88_agent46_verify.py` — 12 unit tests for FNV-1a, matte spread
  threshold, colour counting/region classification, evidence comparison
  tolerance/path handling, binary diff and flattening.
- `analysis/ui/runtime/p88_agent46_verify.json` — 9,042 B evidence, sha256
  `1fb48de3e75c7ff5585e387fa3494922d0c57a91b9e59adec9cce828f0ad2818`.
- `reports/helpers/p88-agent-46.md` — this report.

## Verification

Environment: Windows RDP agent-46, VS 2022 Enterprise MSVC 19.44.35230,
CMake 3.31.6, Ninja 1.13.2, Python 3.12.10. Source tree `C:\dgps4-a46\repo` at
`b9c4a2427139fa1deb8a254f97e8cb8e217a3a86` (branch `agent-46/help-p88` reset to
`origin/agent-33/p88`), clean working tree before adding helper files.

```powershell
# clean build (from repo root, vcvars64 environment)
cmake -S . -B build\host -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON
ninja -C build\host dg_ui_tests dg_ui_real_flow_demo

# real-asset host test suite (out-dir must exist; complete atlas cache present)
build\host\bin\dg_ui_tests.exe --out-dir C:\dgps4-cache\a46\ui_test_1
# -> dg_ui_tests: passed=124 failed=0 skipped=0 total=124  (run twice, same result)

# independent full capture + parity pipeline (out-of-repo outputs)
python tools\ui\p88_capture_harness.py verify
# -> verify: 3 reference sets, 66 shots, 31645947 bytes, mapping 66 entries (57 mapped, 9 no_port_scenario), 0 errors
python tools\ui\p88_capture_harness.py run `
  --demo build\host\bin\dg_ui_real_flow_demo.exe `
  --pack-dir C:/dgps4-cache/bundle --pages-dir C:/dgps4-cache/analysis/fonts/atlas `
  --frames-dir C:/dgps4-cache/a46/p88/frames `
  --originals-dir C:/dgps4-cache/a46/p88/originals `
  --pairs-dir C:/dgps4-cache/a46/p88/pairs --work-dir C:/dgps4-cache/a46/p88/work `
  --evidence C:/dgps4-cache/a46/p88/p88_parity.json `
  --report C:/dgps4-cache/a46/p88/p88_capture_harness.json `
  --port-label agent-46-independent-verify-b9c4a242 --jobs 8
# -> 66 shots verified (31645947 PNG bytes), mapping validated (66 entries)
# -> rendered 84 frames (28 scenarios x 3 clears)
# -> 57 compared, 4 UI_NEAR_MATCH, 53 UI_RESIDUAL, 0 full-frame PASS, 57 FAIL
# -> harness report 35638 bytes (committed 35666; diff is path/exe metadata only)

python tools\ui\p88_agent46_verify.py --repo . `
  --frames-dir C:/dgps4-cache/a46/p88/frames `
  --independent-evidence C:/dgps4-cache/a46/p88/p88_parity.json `
  --out analysis/ui/runtime/p88_agent46_verify.json `
  --tree-sha b9c4a2427139fa1deb8a254f97e8cb8e217a3a86 `
  --exe-a C:/dgps4-cache/a46/a33_dg_ui_real_flow_demo.exe `
  --exe-b C:/dgps4-a46/repo/build/host/bin/dg_ui_real_flow_demo.exe
# -> p88 agent46 verify: frames=28 harness_scenarios=28 port_frame_mismatches=0
#    harness_mismatches=0 summary_diffs=0 entry_diffs=0 matte_outliers=6
#    missing_glyph_scenarios=2 ok=True

python tests\ui\test_p88_parity.py            # Ran 38 tests ... OK (skipped=1)
python tests\ui\test_p88_capture_harness.py  # Ran 37 tests ... OK
python tests\ui\test_p88_agent46_verify.py   # Ran 12 tests ... OK
```

Failures observed during the run (honest log, not code defects):

- First `dg_ui_tests` run while the 53 MB font atlas was still being copied in
  the background: `passed=117 failed=7 total=124` (font/atlas-dependent tests);
  after the copy completed: `124/124` twice.
- Runs pointing `--out-dir` at a non-existent directory: `passed=120 failed=4`
  (`write_ppm`/`out.good()` failures). Re-run with the directory created:
  `124/124`. The owner used an existing `C:/dgps4-cache/p88/ui_test_output`.
- `p88_parity.py check` with the committed evidence against fresh frames on a
  different repo path: `check: MISMATCH in sections: entries, port_frames,
  port_run` — explained entirely by path-dependent `json_sha256`, label and
  build-path-dependent exe sha; normalized comparison in
  `p88_agent46_verify.json` shows 0 diffs.

## Handoff / Next steps

- **Independent verification verdict: VALID / REPRODUCED.** The p88 owner
  evidence at `b9c4a242` is genuine, derived from the committed original
  captures and real bundle/atlas assets, and independently reproducible. No
  synthetic-only claims found. `p88_agent46_verify.json` is the machine-
  readable evidence for p89/p95/integrator gates.
- **Remaining real UI blockers (not closed by this verification, unchanged
  from owner report):** `U+00D7` absent from the main-stack atlas (2 scenarios
  `text_missing_glyphs=1`), `WB_Setting` center-panel overlay hiding
  tabs/rows 1–2, disabled `Continue` label styling (`C0C0C0` vs dimmed pink
  `FF005A` ≈0.45 alpha; native rule still needs exe evidence), title
  `DEMO` vs `Ver.1.0.2` and `DeleteSaveGame` enabled state, no live
  3D/movie/CG backgrounds in standalone frames (0/57 full-frame PASS), and
  stale downstream golden/parity JSONs (`p18_agent36_flow_golden.json` etc.)
  still pinning pre-fix hashes.
- **Gate recommendation:** do not pin the demo executable sha across build
  hosts; pin committed frame/evidence hashes instead (owner exe `f949d6c9...`
  vs independent rebuild `c3e8f836...` differs only in 42 path/timestamp/
  mangling bytes and renders byte-identical frames). Record the `test_p88_parity`
  matte bound relaxation `4 -> 8` (commit `299dfbd`, actual max 5 outliers in
  `settings_language` + 1 in `game_menu`) explicitly in p95 evidence.
- Coordinator note: p88 board task was already recorded DONE at 18:31 UTC
  (`agent-33/p88` @ `b9c4a242`); fleet chat reassigned agent-46 to p20 helper
  at 18:39 UTC. This report closes the p88 independent verification slice on
  `agent-46/help-p88`; no p20 work is included here.
