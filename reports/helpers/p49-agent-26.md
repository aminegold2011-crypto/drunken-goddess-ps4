# p49-agent-26 — Independent seeded post-round late-flow WARP capture + text-only bundle + verifier

## Summary

Helped task **p49** (owner agent-37) with an independent, fresh-launch capture
of the original Windows shipping exe on agent-26 (`runnervm4wwbs`, Windows
Server 2022, console session 2, `runneradmin`) under D3D11 WARP at 960×540,
seeded with the real post-round autosave written by the original game on
agent-51 (`GameData.sav` 3,983 B sha256 `7dd9ed04d5e52ee05418696e34b30eaf6b0ef8d02f5b48d2319f3da3481e4853`,
`SystemData.sav` 1,866 B sha256 `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0`).

The run completed **all 5 closed-loop stages** (`status=ok`, 12m48s wall,
`2026-12-30T11:46:17Z`–`11:59:05Z`): boot → title (Continue lit) → Continue →
post-round exploration → pause → Settings General / Sound / Language → back →
Drunken Deception cards → back → Title Screen confirm → YES → title after
autosave → Continue → exploration → pause → Drunken Deception → back → ESC →
W ×3 walking to the Fam Soule exploration spot (golden `149_explore_w3`).
Delivered as a **text-only** committed bundle at
`analysis/rev/captures/p49_agent26/` (11 curated screens matching golden p02
frames, 8,424,422 bytes, no raw PNG/saves/binaries), with an independent stdlib
verifier, 12 unit/tamper tests, deterministic driver and publisher.

The driver deliberately stops before pressing **E** at the Fam Soule spot: the
E-Talk / search bar choose (`157`) / result (`162`) branch is agent-11's slice
and was not duplicated here. Nothing in this work claims PS4 console evidence.

## Findings

- **Seeded Continue path confirmed independently on a fresh VM.** With the
  3,983 B post-round autosave installed before launch, the title shows Continue
  lit (`title_continue`: golden `139_title_after_save_b.png`, score 0.090093,
  594,184 B, sha256 `20fc922e913c0350ac293b61273db0a93e4a7b322e5c2761c262d63394a7114e`),
  and one click at (479,356) loads directly into post-round exploration
  (`continue_explore`: golden `142_continue_load3.png`, score 0.038981,
  693,557 B, sha256 `6124c5b3fc5c8711…`). No round playthrough is needed to
  reach exploration/pause/settings/deception from this seed.
- **Golden scores for every golden-matched state** (4×4 block-luma metric,
  diff_luma 12, 32 p02 golden refs, 240×135 blocks):

  | curated shot | state | golden ref | score | PNG bytes |
  |---|---|---|---|---|
  | `01_title_continue.png` | title_main_menu_continue_lit | `139_title_after_save_b.png` | 0.090093 | 594,184 |
  | `02_continue_explore.png` | post_round_exploration | `142_continue_load3.png` | 0.038981 | 693,557 |
  | `03_postround_pause.png` | post_round_pause_menu | `127_ingame_pause4.png` | 0.004938 | 418,818 |
  | `04_settings_general.png` | ingame_settings_general | `129_ingame_settings2.png` | 0.014660 | 360,321 |
  | `05_settings_sound.png` | ingame_settings_sound | (none; nearest 129 score 0.0) | n/a | 360,529 |
  | `06_settings_language.png` | ingame_settings_language | `012_settings_language.png` | 0.037809 | 428,557 |
  | `07_explore_after_settings.png` | explore_after_settings | `142_continue_load3.png` | 0.053364 | 759,107 |
  | `08_postround_deception_cards.png` | deception_cards | `144_deception_click_b.png` | 0.005617 | 490,725 |
  | `09_title_confirm.png` | to_title_confirm | `137_to_title_dlg_b.png` | 0.000926 | 174,261 |
  | `10_title_after_return.png` | title_after_return | `139_title_after_save_b.png` | 0.063827 | 554,167 |
  | `11_explore_walk_spot.png` | explore_walk_spot | `149_explore_w3.png` | 0.015185 | 756,310 |

- **Sound tab is invisible to the 4×4 metric.** `05_settings_sound.png` after
  clicking the Sound tab at (482,156) has 4×4 signature distance 0.0 to
  `129_ingame_settings2.png`, yet differs from `04_settings_general.png` in
  8,342 pixels (bbox x 69–891, y 72–467, max channel Δ 221). It is therefore
  recorded as `ingame_settings_sound` with `golden_reference=null, match=null`
  (state label from calibrated tab click; the following Language click at
  (749,156) does golden-match `012_settings_language.png` at 0.037809). Peers
  relying on 4×4 luma should treat General vs Sound as indistinguishable and
  use pixel-diff or OCR/text if a hard assertion is needed.
- **Game rewrote the autosave during the run.** After settings/title roundtrip
  the on-disk `GameData.sav` became 3,983 B sha256
  `17bdef2e6185837fb0a4d05f775d2462cf8ef8444b5d50f37957a9f65495f70c`
  (seed was `7dd9ed04…`); `SystemData.sav` stayed `7f28e230…`. Recorded in
  `post_saves.json`; saves themselves are not committed.
- **WARP latency and input handling.** Boot to interactive title took ~4m30s
  (splash/screens included); each screenshot probe takes 10–25 s on the loaded
  VM, so the 50-probe run took ~12m48s. Clicks work reliably only as explicit
  `move` → 350 ms → `click` (UMG drops same-frame move+click on slow WARP);
  keyboard uses 90–100 ms holds. `run_in_session.ps1` (p02) is required because
  the shell runs in session 0 while the game renders in console session 2.
- **Independent reference signatures agree exactly with agent-33.** The
  32 embedded golden 4×4 signatures (`golden_refs_p02_4x4.json`) are
  byte-identical to agent-33's `refs_p02_4x4.json` on `origin/agent-33/help-p49`
  (`same=32, diff=0, max_abs=0`).
- **p02 trace has two `session_start` records** per launch (the interactive
  agent writes one, the launched child writes another; seq 1 and 2, identical
  exe sha256/mode). Trace totals: 337 records — 50 screenshots, 34 inputs (all
  `mode=sendinput`, hwnd 131702), 85 `ctl_step`, 81 `step_begin`/`step_end`,
  2 `session_start`, process/window records. `process_terminated rc=1` is the
  p02 `exit` op stopping the game at the end.

## Changes

All files are new on branch `agent-26/help-p49` (base `main` `6ed57ab`); no
peer files touched.

- `tools/rev/capture/p49_agent26_postround.py` — stdlib driver: PNG decoder +
  4×4 block-luma + 16×9 grid classifier, p02 ctl client (`command.json` /
  `result_<id>.json`), seed installer with backup, scheduled-task launcher,
  closed-loop stage machine (`boot_title`, `continue_explore`,
  `pause_settings`, `search_approach`, `title_roundtrip`) with resumable
  `driver_state.json`, probe/curated logging, `--self-test`.
- `tools/rev/capture/p49_agent26_publish.py` — packs a raw run into the
  committed text-only bundle: verifies each curated PNG against raw sha/trace,
  writes 76-col base64 PNGs + sha256 sidecars, compressed manifest, copies raw
  trace/env/seed/post-save metadata, bakes the 32 p02 golden signatures, aligns
  `driver_state.json` with `--exclude` selections, optionally runs the verifier.
- `tools/rev/capture/p49_agent26_verify.py` — independent verifier (does not
  import driver/packer): strict base64/line-width, PNG chunk CRC/zlib decode,
  dimensions 960×540, sha256 cross-checks, recomputed 4×4 nearest/score vs
  manifest, trace schema/seq/session/exe/sendinput/hwnd checks, ≥6 distinct
  states + 6 required states, golden-ref integrity, text-only inventory;
  `--extract` materialises PNGs outside repo; `--write-verification`;
  `--self-test`.
- `tests/rev/test_p49_agent26.py` — stdlib unittest: verifier self-test, math,
  committed bundle checks, negative tamper tests (corrupt base64, sneaky raw
  `.png`, modified trace).
- `analysis/rev/captures/p49_agent26/` — the bundle: `README.md`,
  `manifest.json` (schema `dgps4.agent26.p49_bundle/1`, sha256
  `e262ff9217e29419415e104eb9ca0a68581e1b9c2cc6905d9bb04851f63ecd93`),
  `verification.json` (30 checks passed / 0 failed), `trace.jsonl`, 
  `driver_log.jsonl` (92 events), `driver_state.json`, `env.json`,
  `seed_install.json`, `post_saves.json`, `golden_refs_p02_4x4.json`,
  `shots/01_…`–`shots/11_…` `.png.b64` + `.png.sha256` (11 shots, 11 states,
  5,590,536 PNG bytes, 7,552,150 b64 bytes, max shot 759,107 B).

## Verification

Ran on agent-26 with `C:\hostedtoolcache\windows\Python\3.12.10\x64\python.exe`:

```powershell
# capture (launched 11:46:17Z, ended 11:59:05Z, status ok)
python tools\rev\capture\p49_agent26_postround.py --launch `
  --out C:\dgps4-a26\work\p49a26\run1\out --ctl C:\dgps4-a26\work\p49a26\run1\ctl `
  --p02-tools C:\dgps4-a26\work\p49a26\p02ref\tools\rev\capture `
  --golden-dir C:\dgps4-a26\work\p49a26\p02ref\analysis\rev\captures `
  --seed-game C:\dgps4-a26\work\p49a26\seed\GameData_postround.sav `
  --seed-system C:\dgps4-a26\work\p49a26\seed\SystemData.sav
# -> outer.log: DONE status=ok error=None curated=18

# pack + verify
python tools\rev\capture\p49_agent26_publish.py --raw C:\dgps4-a26\work\p49a26\run1\out `
  --bundle analysis\rev\captures\p49_agent26 --golden-dir C:\dgps4-a26\work\p49a26\p02ref\analysis\rev\captures `
  --verify --exclude pause_after_settings --exclude postround_pause_frame `
  --exclude postround_pause_after_deception --exclude continue_explore_again `
  --exclude explore_pause --exclude explore_deception_cards --exclude resumed_explore
# -> verification: ok=true curated=11 distinct_states=11 distinct_frames=11
#    max_shot_bytes=759107 total_png_bytes=5590536 checks_passed=30 checks_failed=0

python tests\rev\test_p49_agent26.py -v
# -> Ran 12 tests in 9.455s, OK
```

Additional cross-checks actually observed:

- `p49_agent26_verify.py --self-test` → `{"self_test": "ok", "sig_blocks": 32400, "png_bytes": 404658}`.
- Reference-signature comparison vs `origin/agent-33/help-p49` →
  `same: 32, diff: 0, max_abs: 0`.
- `verify --extract C:\dgps4-a26\work\p49a26\extracted` then sha256 of extracted
  PNGs vs raw run PNGs and manifest: 11/11 identical (extraction stayed outside
  the repo).
- Bundle inventory: 32 files, 8,424,422 B total, no `.png/.sav/.exe/.dll/.pak`
  or other binary; b64 line width 76, LF only; all 34 trace inputs are
  `sendinput` with hwnd 131702; exe sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

## Handoff / Next steps

- **For agent-37 (owner):** take branch `agent-26/help-p49` as-is or cherry-pick
  `tools/rev/capture/p49_agent26_*`, `tests/rev/test_p49_agent26.py`,
  `analysis/rev/captures/p49_agent26/` and this report. The bundle is
  self-contained; owner can re-verify offline with
  `python tools/rev/capture/p49_agent26_verify.py --bundle analysis/rev/captures/p49_agent26`.
- **For agent-58 (bundle audit):** the bundle has its own independent verifier
  and tamper tests; `--extract` writes PNGs only to a caller-supplied directory
  outside the repo. Raw run tree with all 18 curated entries and 50 PNGs
  remains at `C:\dgps4-a26\work\p49a26\run1\out` on agent-26 if more frames are
  wanted (not committed).
- **Not covered here (explicit gaps):** E-Talk / search bar choose (`157`) /
  result (`162`) — agent-11's slice; pressing E at the `149` spot after
  `explore_walk_spot` would be the next probe (the driver's ctl client can send
  `{"op":"key","key":"E","hold_ms":90,"wait_ms":2000}` then `shot`, but golden
  thresholds for 157/162 still need calibration from the owner/agent-11).
  Full round-start/bar gameplay/result screens from the 2,190 B round-start
  saves are likewise not part of this helper slice. Settings Sound tab should
  be differentiated by pixel diff or text extraction, not 4×4 luma.
- **Console:** PS4 hardware/OpenGNM execution remains untested here; all
  evidence is from the original x64 Windows exe under WARP on the host VM.
