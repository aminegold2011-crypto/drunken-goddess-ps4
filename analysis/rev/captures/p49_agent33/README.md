# p49 agent-33 helper evidence — seeded-save "Continue" deep capture (original exe under WARP)

This folder is a **text-only derived evidence bundle** for the agent-33 helper
slice of task `p49` ("Original runtime capture automation for menus, bar,
search, result, settings"). Raw screenshots (112 real 960x540 PNGs for `run1`)
stay in the local work directory (`C:\dgps4-a33\work\p49a33\run1\out`) and are
**not** committed because they are original game frames. Every committed file
here is JSON / JSONL / SHA-256 text / Markdown.

## What was captured

* **Original exe:** `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  (151,393,064 bytes, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`)
  launched fresh as
  `-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash`
  under D3D11 WARP.
* **Seed saves** (real in-game autosave at Level 1 Round 1 Turn 1, installed
  into `%USERPROFILE%\AppData\LocalLow\AllianceArts\PUKEY_GODDESS_SHOT_TRICK`):
  * `GameData.sav` — 2,190 bytes, sha256
    `03258026aa95d6279052c046d9e54fd169d243c592f564df1a4900935fae9193`
  * `SystemData.sav` — 1,866 bytes, sha256
    `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0`
  Save files themselves are **not** committed.
* **Driver / tools** (committed under `tools/rev/capture/`):
  * `p49_agent33_continue.py` — standalone stdlib-only driver, host scheduled
    task launcher, `--inner` worker, independent `--verify <out>` replay of
    raw PNGs + trace, and `--self-test`.
  * `p49_agent33_bundle.py` — independently re-reads every raw PNG, checks
    trace sha256, recomputes 4x4 block-luma signatures and anchor scores, and
    writes this bundle (`trace.jsonl`, `env.json`, `ctl_steps.json`,
    `shots.sha256`, `summary.json`).
  * `p49_agent33_manifest.py` — deterministic manifest of this folder.
* **Golden references:** `refs_p02_4x4.json` holds the 32 p02 golden 4x4
  block-luma signatures (240x135 = 32,400 bytes each, zlib+base64, sha256
  verified), originally derived from `analysis/rev/captures/shots/*.png`.
  No raw golden PNG is in this bundle.

## Run 1 (p02 interactive harness, complete)

`run1/` summarises a complete seeded-save **Continue** session recorded with
the p02 interactive capture harness (`dgps4.capture_trace/1`):

* 112 real 960x540 PNG screenshots (max 879,890 bytes <= 1 MiB limit; total
  64,470,525 raw bytes), 881 trace records, 72 SendInput inputs
  (61 clicks, 8 key events, 3 W-key holds; `mode=sendinput` for all).
* Duration 3,220,516 ms. Env: host `runnervm4wwbs`, Windows-2022Server,
  Python 3.12.10, screen 1024x768.
* Screen path reached (all sig-gated, no human override):
  health notice -> splash -> title (Continue lit) -> Continue ->
  bar Level 1 Round 1 Turn 1 -> in-round pause -> settings General / Sound /
  Language -> back -> Round 1 hand/deck/Change/Panel/Lock In -> 3-glass
  Choose (View Status, Back) -> middle glass chosen -> Turn 2 board ->
  View Hand (Drunken Deception: Double-Fist Lv.1) -> Back -> Lock In x2 ->
  Pick-a-Shot card -> Turn 2 drink -> puke/dialogue -> LEVEL tutorial popup
  ("Autosave Complete") -> LEVEL stats screen -> post-round exploration
  autosave -> post-round pause -> Drunken Deception grid -> Title confirm ->
  title after autosave -> Continue -> exploration -> pause -> Drunken
  Deception -> W walk x3 -> E Talk loading fade -> talk bar choose/toast
  sequence -> merchant ("Choose") bar screen -> final exploration.
* **17/17 required semantic anchors pass**, matching **14 distinct golden
  p02 references**:

| anchor | best ref | score | threshold | best shot tag |
|---|---|---|---|---|
| title_continue | 139_title_after_save_b.png | 0.043117 | 0.15 | title_after_save_b |
| bar_round1_turn1 | 057_bar_idle_1.png | 0.033364 | 0.22 | bar_change_click |
| pause_menu | 127_ingame_pause4.png | 0.005648 | 0.12 | post_pause2 |
| settings_general | 129_ingame_settings2.png | 0.034660 | 0.12 | settings_general |
| settings_language | 012_settings_language.png | 0.052346 | 0.12 | settings_language_b |
| drink_select | 086_drink_choose_mid.png | 0.061204 | 0.18 | drink_back |
| level_popup | 118_after_fade.png | 0.000000 | 0.06 | after_fade2b |
| level_stats_screen | 121_after_level_ok2.png | 0.001204 | 0.06 | after_level_ok1 |
| post_round_explore | 149_explore_w3.png | 0.009660 | 0.18 | explore_w2 |
| deception_cards | 144_deception_click_b.png | 0.000000 | 0.06 | deception_click_b |
| to_title_confirm | 137_to_title_dlg_b.png | 0.000463 | 0.06 | to_title_dlg |
| title_after_autosave | 139_title_after_save_b.png | 0.043117 | 0.15 | title_after_save_b |
| continue_explore | 142_continue_load3.png | 0.016883 | 0.12 | continue_load3 |
| explore_walk | 149_explore_w3.png | 0.009660 | 0.15 | explore_w2 |
| search_talk | 152_search_talk_d1.png | 0.074074 | 0.15 | search_talk_c2 |
| search_talk_c4 | 157_search_talk_c4.png | 0.012685 | 0.10 | search_talk_c4 |
| final_explore | 149_explore_w3.png | 0.009660 | 0.18 | explore_w2 |

`run1/summary.json` carries all 112 per-shot scores against every anchor,
the anchor table, and the compressed 4x4 block-luma signatures of the 14
chosen anchor shots (`anchor_shot_sigs`), so every anchor score can be
recomputed offline without the raw PNGs. `run1/shots.sha256` pins every raw
PNG's sha256 and byte count. `run1/ctl_steps.json` reconstructs the 233
interactive `ctl_step` operations from the trace. `run1/trace.jsonl` is the
real trace with LF line endings normalised for git (the raw CRLF file's
sha256/bytes are recorded in `summary.json` as `source_trace_raw_sha256`).

## Known gaps / honest limitations

* **Search-bar "Choose" menu not pixel-matched.** In run 1 the sequence after
  the E-Talk scene reaches a merchant/bar screen and returns to exploration
  (shots 107-109 `search_bar_choose1..3` then 110-112), but those frames
  score closest to `152_search_talk_d1.png` (0.084-0.090) rather than the
  golden `162_search_bar_choose5.png`, and no golden `162_search_bar_choose5`
  anchor matched anywhere in the run. The search-bar Choose UI therefore
  remains a semantic gap with next probe: capture the merchant bar Choose
  screen with an explicit layout/sig reference and add it to `ANCHOR_SPECS`.
* **WARP timing is not deterministic.** The standalone driver's adaptive
  click logic differs from the interactive run; see `run2/` notes if present
  and `reports/helpers/p49-agent-33.md` for the latest outcome.
* Console/PS4 execution is out of scope for this host capture slice.

## Reproduce / verify offline

```powershell
# unit/evidence tests (no original files required)
cd repo
python -m unittest discover -s tests/rev -v

# deterministic manifest check + pure-Python self-test
python tools/rev/capture/p49_agent33_manifest.py --bundle analysis/rev/captures/p49_agent33 --check
python tools/rev/capture/p49_agent33_continue.py --self-test

# raw run verification on the capture host (needs the raw PNGs outside git):
# run1 was produced by the p02 interactive harness, not the standalone driver,
# so its verification is the unittest suite + bundle recomputation:
python tools/rev/capture/p49_agent33_bundle.py summarize \
  --run C:\dgps4-a33\work\p49a33\run1\out \
  --bundle <tmpdir> --prefix run1 \
  --refs analysis/rev/captures/p49_agent33/refs_p02_4x4.json
# the standalone-driver verifier applies to standalone run dirs (run2):
python tools/rev/capture/p49_agent33_continue.py --verify <standalone run out>
```

`manifest.json` lists every file in this folder with byte size and sha256.
