# par05 helper (agent-25) — P05-E resolution/scaling parity with fresh original 1280x720 captures

## Summary

Unblocked the P05-E original-1280x720 evidence gap the owner recorded as
"BLOCKED / a25 captures never reached origin". This branch now carries the 14
fresh real original frames (as `.b64` + `.sha256`, manifest, trace, env, README)
under `analysis/rev/captures/p49/boot_title_1280/` — exe sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
args `-windowed -ResX=1280 -ResY=720 -WinX=0 -WinY=0 -d3d11 -AllowSoftwareRendering -nosplash`,
fresh userdata, WARP screen capture on a 1920x1080 host, 5,927,241 PNG bytes,
all 14 frames 1280x720 with sidecar/trace sha256 verified (14/14).

Results (all reproducible with `tools/ui/p05e_scaling_analysis.py` on candidate
pin `origin/agent-2/p95 @ 2c594d42`):

- **Original self-scaling (1280→960 vs committed 960):** 12 mapped pairs,
  downscaled MAE 0.41–8.13, gray SSIM 0.8195–0.9966; saturated UI color-mask
  bboxes drift ≤0.01068 normalized (settings headings ≤0.00371). Both engines
  scale UI uniformly at 16:9; the residual MAE is dominated by live
  backgrounds/video/animation phases, not layout.
- **Candidate self-scaling:** 91 renders verified (19 scenarios × 4 16:9
  viewports + 5 scenarios × 3 non-16:9 viewports), 91/91 FNV-1a-64 fingerprint
  matches, draw/glyph/texture stats identical across 960/1280/1920/2560
  (0 diffs). Downscale-to-960 MAE 0.116–2.473 at 1280 (SSIM ≥0.9617),
  0.110–2.489 at 1920, 0.099–2.266 at 2560; color-mask bbox deltas ≤0.00463.
  Non-16:9 frames letterbox with uniform clear `(16,16,24)` outside the Fit
  content rect (0 non-clear bar pixels across 15/15 frames).
- **Original vs port at the same resolution is still MISMATCH, and the
  mismatch is resolution-independent:** MAE 4.65–25.15 at 960 and 5.13–25.03
  at 1280, SSIM 0.4767–0.9290 (settings_basic 25.15/0.4767 at 960 and
  25.03/0.5064 at 1280). The SETTINGS heading is 142×18 px at 960 and 189×25
  at 1280 in the original, but 92×13 and 122×18 in the candidate (normalized
  width −35%, height −28%, identical at every resolution). Scaling works;
  UI layout/typography/assets do not match yet.
- **Verdict for P05-E:** resolution/scaling invariance PASS for both engines
  at 16:9; original-vs-port UI parity at 960 and 1280 **MISMATCH** (no longer
  blocked on missing 1280 originals). No fresh 1280x720 **Difficulty** original
  exists: `014_p14_difficulty.png` is a capture-label mismatch (frame is
  Settings → Language Settings with Back highlighted/focused; see Findings).

## Findings

### 1. Fresh original 1280x720 bundle verification

`analysis/rev/captures/p49/boot_title_1280/` (manifest sha256
`33c8130026fcdf2958d886a33f6fa2841e13f7ba50a5738b03729d47b1ea571b`, trace
sha256 `8e79fdb4c25bc834e6aad6701f9029ceb1e10aa9c46a8b270411228e0d0e4be1`,
179 trace records, 14 screenshots). Decoded PNGs (not committed) are 1280x720;
each decoded sha256 equals its `.sha256` sidecar, manifest `png_sha256`, and
`trace.jsonl` screenshot record.

| tag | raw PNG | sha256 (16 hex) | size |
|---|---|---|---|
| p1 | `001_p1.png` | `31865f9466222703` | 1280x720 |
| p2 | `002_p2.png` | `de03e393f9072def` | 1280x720 |
| p3_hover | `003_p3_hover.png` | `2bf981c5699499f9` | 1280x720 |
| p4_legal | `004_p4_legal.png` | `680ce41f79a235e0` | 1280x720 |
| p5_splash | `005_p5_splash.png` | `f891b76edc654c32` | 1280x720 |
| p6 | `006_p6.png` | `5111b6cc257689d1` | 1280x720 |
| p7 | `007_p7.png` | `d4831742a6e7e1ff` | 1280x720 |
| p8 | `008_p8.png` | `1eed432239ab3d27` | 1280x720 |
| p9_title | `009_p9_title.png` | `6f60c14f43900dcc` | 1280x720 |
| p10_title_b | `010_p10_title_b.png` | `ac13335da896ca5a` | 1280x720 |
| p11_settings_general | `011_p11_settings_general.png` | `3344deae9e2efee6` | 1280x720 |
| p12_settings_sound | `012_p12_settings_sound.png` | `85a216670ce3cfb3` | 1280x720 |
| p13_settings_language | `013_p13_settings_language.png` | `b25415566a34d516` | 1280x720 |
| p14_difficulty | `014_p14_difficulty.png` | `29a88a69a761ff95` | 1280x720 |

Honest limitations recorded in the bundle README and manifest notes:

- The capture RDP hit the provider usage limit after shot p14; the trace ends
  at `step_end` for p14 and has no `session_end`/`ctl_step exit`. Therefore
  `p49_evidence.py verify` reports `ok=false` with the single error
  `interactive trace has neither session_end nor ctl_step exit` and warning
  `run_result status=None`. All 14 screenshot hashes/dimensions verify.
- **p14 label mismatch:** tag says `p14_difficulty`, but the frame is still
  Settings → Language Settings with the **Back** button pink/focused (p13 has
  Back grey and a visible tip line). Trace tail clicks `(1080,600)` (Back area)
  then `(640,431)` (Confirm) and the screen never leaves the Language tab.
  Downscaled MAE vs committed 960 `009_08_settings_language.png` is **5.59**
  (SSIM 0.9045) vs **29.53** against claimed `011_10_difficulty.png`. There is
  no fresh 1280x720 Difficulty original; only the committed 960x540
  `011_10_difficulty.png` exists.
- `p5_splash` is the legal notice fading to black (mean luma 0.24, Skip button
  faintly visible) and `p8` is a second boot-video frame (pink/black art, Skip
  button); neither has an exact committed 960 counterpart. `p6` (white splash,
  MAE 0.41 vs 960 `004_04_splash_alliance`) and `p7` (boot video card, MAE 0.61
  vs 960 `005_04b_boot_video_card`) map to original states the port has no
  scenarios for.

### 2. Original scaling invariance (fresh 1280 downscaled vs committed 960)

| fresh 1280 | committed 960 | candidate scenario | MAE | SSIM | >8% | color bbox Δ |
|---|---|---|---|---|---:|---:|---:|
| `001_p1.png` | `001_01_lang_select.png` | language_select | 4.07 | 0.9307 | 5.74 | 0.00078 |
| `002_p2.png` | `001_01_lang_select.png` | language_select | 5.15 | 0.9223 | 6.50 | 0.00078 |
| `003_p3_hover.png` | `002_02_lang_select_confirm_hover.png` | language_select | 4.67 | 0.9285 |6.19 | 0.00324 |
| `004_p4_legal.png` | `003_03_legal_notice.png` | boot | 8.13 | 0.8876 | 6.37 | 0.00926 |
| `006_p6.png` | `004_04_splash_alliance.png` | — (no scenario) | 0.41 | 0.9946 | 1.06 | n/a |
| `007_p7.png` | `005_04b_boot_video_card.png` | — (no scenario) | 0.61 | 0.9966 | 2.82 | 0.0 |
| `009_p9_title.png` | `006_05_title.png` | title_default | 6.50 | 0.9369 | 24.95 | 0.01068 |
| `010_p10_title_b.png` | `006_05_title.png` | title_default | 6.95 | 0.9347 | 26.77 | 0.00521 |
| `011_p11_settings_general.png` | `007_06_settings_general.png` | settings_basic | 7.72 | 0.8195 | 12.66 | 0.00371 |
| `012_p12_settings_sound.png` | `008_07_settings_sound.png` | settings_sound | 5.05 | 0.8860 | 9.09 | 0.00278 |
| `013_p13_settings_language.png` | `009_08_settings_language.png` | settings_language | 5.49 | 0.8995 | 11.17 | 0.00139 |
| `014_p14_difficulty.png` | `009_08_settings_language.png` (mislabel) | settings_language | 5.59 | 0.9045 | 10.82 | 0.34213* |

`color bbox Δ` is the max normalized bbox difference across pink/green UI
masks between native 960 and native 1280 originals; `*` for p14 is a different
focus/hover state (Back pink), not scale drift. Static saturated anchors are
stable within 0.011 normalized (settings ≤0.0037). `all-mask` deltas are larger
(e.g. title bright_neutral up to 0.113) because threshold masks pick up moving
background/video pixels; pure scale drift is ≤~0.011. Mask area ratios native
1280/960 for pink are 1.739–1.886 (uniform linear 16/9 area ideal 1.7778;
threshold/AA explains the spread).

Original config uses `UIScaleRule=Custom` +
`/Script/Bacchus.BCS_DPICustomScalingRule` (`analysis/gameplay/boot_sequence.json`);
candidate uses fixed 1920×1080 design space with `ScaleMode::Fit`
(`src/ui/runtime/ui_layout_engine.cpp`, design size in
`src/ui/extracted/ui_extracted.cpp:1239-1240`). At 16:9 both are empirically
resolution-uniform in normalized coordinates; original non-16:9 behavior was
not captured, so the scaling-rule parity beyond 16:9 is untested.

### 3. Candidate internal scaling (19 scenarios × 4 16:9, 5 × 3 extra aspects)

All 91 candidate frames were verified against their sidecars: dimensions,
viewport, and FNV-1a-64 over RGBA opaque pixels (91/91 match); draw calls,
glyph/texture/solid quads, `text_missing_glyphs`, `unresolved`, and
glyph-page errors are identical across 960x540 / 1280x720 / 1920x1080 /
2560x1440 for every scenario (0 diffs). Candidate self downscale-to-960:

| viewport | MAE range (mean) | SSIM range | max >8% px | color bbox Δ max | worst MAE |
|---|---|---:|---:|---:|---|
| 1280x720 | 0.1160–2.4731 (1.2690) | 0.96165–0.99869 | 7.425% | 0.00463 | settings_language |
| 1920x1080 | 0.1098–2.4893 (1.2253) | 0.95888–0.99878 | 6.923% | 0.00463 | settings_basic |
| 2560x1440 | 0.0987–2.2660 (1.1576) | 0.96633–0.99886 | 7.005% | 0.00186 | settings_basic |

1280x720 is not worse than 1920/2560 (fractional 2/3 scale shows no extra
defect beyond resampling/AA). `comic` and `search_level_round_banner` have no
pink/green masks (text-only content) so color-bbox delta is n/a; all other 17
scenarios have color bbox deltas ≤0.00463. Extra-aspect Fit letterboxing:
960x720 content rect `(0,90)-(960,630)`, 1280x1024 `(0,152)-(1280,872)`,
2560x1080 `(320,0)-(2240,1080)`; in all 15 frames the outside region is a
single uniform color `(16,16,24)` and outside non-clear pixel count is 0.

### 4. Original vs candidate at the same resolution (and heading probe)

| scenario | 960 MAE / SSIM / >8% | 1280 MAE / SSIM / >8% |
|---|---|---|
| language_select (p3 hover, best) | 4.65 / 0.9192 / — | 5.13 / 0.9290 / — |
| language_select (p1 default) | 6.59 / 0.9066 / 6.97% | 6.81 / 0.9188 / 7.14% |
| boot (p4 legal) | 8.90 / 0.8658 / 5.76% | 8.50 / 0.8880 / 5.25% |
| title_default (p9) | 17.16 / 0.8083 / 48.45% | 15.99 / 0.8294 / 46.80% |
| settings_basic (p11) | 25.15 / 0.4767 / 38.99% | 25.03 / 0.5064 / 38.61% |
| settings_sound (p12) | 18.95 / 0.5950 / 32.37% | 19.24 / 0.6183 / 31.91% |
| settings_language (p13) | 19.92 / 0.5455 / 33.58% | 20.22 / 0.5772 / 32.81% |

Cross-resolution variants (`o1280down vs c960` and `o960 vs c1280down`) differ
by ≤0.4 MAE from same-resolution rows, confirming the mismatch is not caused
by resolution scaling. SETTINGS heading anchor:

| capture | px size | normalized bbox (x0,y0,x1,y1) |
|---|---|---|
| original 960 | 142×18 | 0.42604, 0.04259, 0.57396, 0.07593 |
| original 1280 | 189×25 | 0.42578, 0.04167, 0.57344, 0.07639 |
| candidate 960 | 92×13 | 0.45208, 0.03704, 0.54792, 0.06111 |
| candidate 1280 | 122×18 | 0.45234, 0.03611, 0.54766, 0.06111 |
| candidate 1920 | 184×26 | 0.45208, 0.03704, 0.54792, 0.06111 |
| candidate 2560 | 246×35 | 0.45195, 0.03681, 0.54805, 0.06111 |

The candidate heading is 35% narrower and 28% shorter than the original at
both resolutions (normalized width 0.095 vs 0.148, height 0.024 vs 0.033;
pixels 92×13 vs 142×18 at 960, 122×18 vs 189×25 at 1280); same pattern for
Sound/Language headings. `settings_basic` also reports
`text_missing_glyphs=1` at every resolution (owner-noted missing `U+00D7`).

## Changes

- `analysis/rev/captures/p49/boot_title_1280/` — new fresh-original 1280x720
  bundle: 14 `.png.b64` + `.sha256`, `manifest.json`
  (`p49_evidence.py publish` with curated state notes), `env.json`,
  `trace.jsonl`, `README.md` (7,998,137 B total; 7,995,735 B excluding the
  2,402 B README). Real original captures only, no derived images.
- `analysis/rev/captures/p49/boot_title/` — committed 960 bundle copied from
  `origin/agent-2/p95` because `origin/main` does not contain
  `analysis/rev/captures/p49`; all 30 blobs are hash-identical to
  `origin/agent-2/p95` (verified with `git hash-object`, 0 mismatches) and
  should dedupe on merge. This lets the analysis script run from the branch.
- `tools/ui/p05e_scaling_analysis.py` — new deterministic P05-E analysis:
  decodes/verifies both original bundles, verifies candidate frames/FNV/stats,
  computes self-scaling, letterbox, heading, original-vs-candidate metrics;
  `--check` verifies the committed JSON byte-for-byte.
- `analysis/ui/runtime/par05_agent25_p05e_scaling.json` (149,989 B, sha256
  `ef871e266adcf028b286114137f65dc8c67242206a155e1167f755060939a88b`) —
  complete derived evidence (per-frame hashes/FNV, 91-frame verification,
  per-scenario metrics, heading probes, original bundle hashes).
- `reports/evidence/par05/agent-25/p05e_scaling_summary.txt` (6,634 B, sha256
  `9a549574e8e26717461ec7d00004d906c513d1cb21c91787828ad6ee228088b5`) —
  human-readable tables from the same run.
- No candidate source was changed; no fix-as-found patch was attempted. P05-E
  found no resolution-scaling defect to fix locally; the remaining mismatches
  are the owner-tracked UI layout/typography/asset rows (P05-A/C/D).

## Verification

Environment: Windows Server 2022, Python 3.12.10, pillow 13.0.0, numpy 2.6.0,
scipy 1.18.1, scikit-image 0.26.0; candidate host renders produced by
`dg_ui_real_flow_demo.exe` built from `work\wt_par05_a25` (candidate
`2c594d42`, owner pin; note `origin/agent-2/p95` tip has since advanced to
`a520f1f1`, so these metrics are pinned to `2c594d42`).

Commands run (from `C:\dgps4-a25\repo`):

```powershell
python tools\ui\p05e_scaling_analysis.py --cand-root C:\dgps4-a25\work\par05_out `
  --json-out analysis\ui\runtime\par05_agent25_p05e_scaling.json `
  --txt-out reports\evidence\par05\agent-25\p05e_scaling_summary.txt
# -> wrote JSON/TXT; 76+15 frames verified, all_fnv_match=true, 0 cross-res stat diffs,
#    extra-aspect letterbox ALL OK (outside_nonclear max=0)

python tools\ui\p05e_scaling_analysis.py --cand-root C:\dgps4-a25\work\par05_out `
  --json-out analysis\ui\runtime\par05_agent25_p05e_scaling.json --check
# -> p05e_scaling_analysis --check: PASS analysis\ui\runtime\par05_agent25_p05e_scaling.json

python tools\rev\capture\p49_evidence.py verify `
  --bundle analysis\rev\captures\p49\boot_title_1280 --report work\par05_ana\bundle_verify.json
# -> ok=false errors=["interactive trace has neither session_end nor ctl_step exit"]
#    warnings=["run_result status=None"]; screenshots verified independently 14/14
```

Also verified: original 1280 shots decode 14/14 at 1280x720 with sha256 matching
manifest, `.sha256` sidecars and trace; original 960 bundle 13/13 shots
verified; 30/30 `boot_title` blobs identical to `origin/agent-2/p95`;
`p49_evidence.py publish` recorded 5,927,241 PNG bytes (max 889,197 B/frame).
Hashes of the outputs are listed in Changes; bundle manifests/traces are hashed
in the JSON `original_bundle_*` blocks.

Delivery/board commands for this helper branch:
`python bin\ps4-git.py deliver 25 par05 "P05-E: fresh original 1280x720 captures + scaling parity analysis"`,
then `python bin\fleet-board.py validate par05 --agent 25 --helper` and
`python bin\fleet-board.py helper-done par05 --agent 25 --note "..."`.

## Handoff / Next steps

- **Owner agent-42 / integrator:** P05-E can move from "PARTIAL—BLOCKED (no
  original 1280 captures on origin)" to: 1280x720 original evidence delivered
  and verified; scaling invariance PASS (both engines, 16:9); original-vs-port
  UI parity **MISMATCH** at both 960 and 1280, resolution-independent. Merge
  `boot_title_1280` + 960 `boot_title` (dedupes with p95) or cherry-pick the
  bundle/JSON/tool. Evidence:
  `analysis/ui/runtime/par05_agent25_p05e_scaling.json`,
  `reports/evidence/par05/agent-25/p05e_scaling_summary.txt`,
  `analysis/rev/captures/p49/boot_title_1280/README.md`.
- **Fresh 1280x720 Difficulty original missing:** p14 is Language Settings
  (Back focused). If a fresh difficulty resolution check is required, redo
  `p14`: confirm Back activation/navigation (single click at 1080,600 only
  highlighted Back) or launch a new session through Title → New Game, then
  capture Difficulty; compare against committed 960 `011_10_difficulty.png`.
- **Candidate fix leads (all resolution-independent):** (1) SETTINGS heading
  typography/layout: normalize to original bbox
  `x 0.426–0.574, y 0.0426–0.0759` at 960 (142×18 px) and `0.4258–0.5734,
  0.0417–0.0764` at 1280 (189×25 px); current candidate is 0.452–0.548 and
  92×13 / 122×18. (2) Add `U+00D7` to main glyph atlas (`text_missing_glyphs=1`
  in settings_basic at all resolutions). (3) Difficulty bindings: original 960
  `011_10_difficulty.png` shows Max Intoxication 15, Lives 0, Starting Hand
  Size 0, Max Hand Size 2, and `DT_PlayerLevelStatus` row 1 is AlcoholMax 15,
  TrickCount 0, HandLimit 2, LP 0; `tools/ui/build_p18_flow_bindings.py:1092-1094`
  hardcodes `Text_LP=3`, `Text_InitialHandCount=4`, `Text_HandLimit=6` — audit
  the field-to-label mapping and add a binding test. (4) Live title/settings
  backgrounds and original splash/boot-video states (`p6`/`p7`/`p8`) remain
  absent from the port scenarios.
- **Fleet helper next step:** `python bin\fleet-board.py next --agent 25` and
  avoid duplicating agent-6's P05-C work; P05-A/C/D remain owned by agent-42.
